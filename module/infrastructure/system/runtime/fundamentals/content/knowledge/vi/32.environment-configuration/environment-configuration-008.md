# Phát hiện CPU, bộ nhớ và giới hạn thực tế của môi trường

## 1. Vì sao không thể chỉ nhìn cấu hình máy chủ?

Một chương trình chạy trên máy có 32 CPU logic và 128 GB RAM chưa chắc được phép sử dụng toàn bộ năng lực đó. Nó có thể chạy trong container chỉ được cấp 2 CPU và 4 GB bộ nhớ, trong một máy ảo có 4 vCPU, hoặc trong một tiến trình bị giới hạn bởi job, quota hay chính sách của hệ điều hành.

Nếu runtime chỉ đọc thông tin phần cứng của host rồi tạo worker theo số CPU host, nó có thể tạo quá nhiều luồng so với quota thực tế. Nếu runtime nhìn thấy RAM vật lý của máy chủ rồi dùng phần lớn dung lượng đó làm heap, container có thể bị hệ thống kết thúc vì vượt giới hạn bộ nhớ. Ngược lại, nếu runtime dùng giới hạn quá thấp, nó bỏ phí năng lực mà môi trường thực sự cho phép.

Vì vậy, chương trình cần phân biệt **tài nguyên host nhìn thấy**, **tài nguyên được cấp**, **giới hạn bị áp đặt** và **tài nguyên hiện còn khả dụng**. Đây là các con số khác nhau và có thể thay đổi trong lúc chương trình đang chạy.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này tập trung vào cách chương trình, runtime và hệ điều hành phát hiện CPU, bộ nhớ cùng các giới hạn thực tế trong máy vật lý, máy ảo, container và tiến trình bị quản lý tài nguyên.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tài nguyên vật lý, tài nguyên ảo, quota, affinity và phần tài nguyên hiện khả dụng.
2. Hiểu vì sao số CPU host không đồng nghĩa với năng lực CPU của tiến trình.
3. Phân biệt CPU core, logical processor, vCPU và CPU quota.
4. Phân biệt RAM vật lý, bộ nhớ ảo, RSS/working set, memory limit và memory pressure.
5. Phát hiện giới hạn theo container, VM, job hoặc tiến trình.
6. Tính ngân sách CPU/bộ nhớ thận trọng để cấu hình worker, pool và heap.
7. Xử lý trường hợp giới hạn thay đổi hoặc không thể phát hiện.
8. Theo dõi throttling, paging, OOM và các dấu hiệu thiếu tài nguyên.

## 2. Các lớp tài nguyên mà chương trình có thể nhìn thấy

Một máy chủ có thể có nhiều lớp quản lý tài nguyên:

~~~text
Phần cứng vật lý
      |
      v
Firmware / Hypervisor / Host OS
      |
      v
Container / Job / Resource group
      |
      v
Process / Runtime
      |
      v
Worker, thread, heap, buffer và connection
~~~

Mỗi lớp có thể áp đặt một giới hạn hoặc thay đổi cách tài nguyên được biểu diễn.

### 2.1. Host capacity

Host capacity là năng lực tổng thể mà hệ điều hành host nhìn thấy, chẳng hạn số CPU logic và dung lượng RAM vật lý. Đây là thông tin hữu ích để hiểu máy chủ, nhưng chưa đủ để cấu hình một tiến trình cụ thể.

### 2.2. Allocated/assigned resources

Đây là tài nguyên được gán cho một môi trường ảo hoặc workload, ví dụ số vCPU và RAM cấu hình cho VM. Tài nguyên được gán vẫn có thể phải chia sẻ với workload khác trên host.

### 2.3. Enforced limits

Enforced limit là giới hạn mà hệ thống thực sự áp dụng: CPU quota, cpuset, memory limit, job limit, process limit hoặc quota lưu trữ. Vượt giới hạn có thể dẫn tới throttling, allocation failure, từ chối tài nguyên hoặc OOM termination.

### 2.4. Current availability

Current availability là phần tài nguyên còn có thể sử dụng tại thời điểm đo. Nó thay đổi theo workload khác, cache, tiến trình khác, áp lực bộ nhớ và hoạt động của hệ điều hành.

### 2.5. Effective capacity

Effective capacity là năng lực thực tế mà workload có thể sử dụng sau khi xét các giới hạn áp dụng và trạng thái hiện tại. Đây thường là thông tin quan trọng nhất để runtime chọn concurrency, buffer và ngân sách bộ nhớ.

## 3. CPU: core, logical processor và vCPU

Các thuật ngữ CPU thường bị dùng thay thế nhau nhưng không hoàn toàn giống nhau:

- **Physical core:** lõi xử lý vật lý trong CPU package.
- **Logical processor:** đơn vị thực thi logic mà hệ điều hành lập lịch; một core có thể cung cấp nhiều logical processor nhờ SMT/Hyper-Threading.
- **vCPU:** CPU logic được một hypervisor trình bày cho guest VM.
- **CPU quota:** ngân sách thời gian CPU mà workload được phép tiêu thụ trong một khoảng đo.
- **CPU affinity/cpuset:** tập CPU mà tiến trình hoặc workload được phép chạy trên đó.

### 3.1. Logical processor không tương đương một core vật lý

Một CPU có 8 core vật lý và SMT hai luồng mỗi core có thể hiển thị 16 logical processor. Hai logical processor trên cùng core chia sẻ một phần tài nguyên thực thi và cache. Hiệu năng không nhất thiết gấp đôi khi tăng số worker từ 8 lên 16.

### 3.2. vCPU không phải core được dành riêng

VM có thể được cấu hình 8 vCPU nhưng hypervisor lập lịch chúng lên một tập CPU vật lý dùng chung. Nếu host quá tải, guest có thể có vCPU runnable nhưng phải chờ được cấp CPU.

### 3.3. CPU count chỉ là một phần của năng lực

Hai môi trường cùng nhìn thấy 4 logical processor có thể có hiệu năng khác nhau do:

- Core vật lý và SMT khác nhau.
- CPU generation hoặc xung nhịp khác nhau.
- Heterogeneous core có năng lực khác nhau.
- CPU quota và mức contention khác nhau.
- NUMA placement và memory locality.
- Nhiệt độ, power management và throttling.

Không nên dùng số processor như một dự báo hiệu năng tuyệt đối.

## 4. Vì sao số CPU host có thể gây hiểu nhầm?

Một API liệt kê processor có thể trả về số CPU logic mà hệ điều hành hoặc host công bố. Trong container hoặc job có quota, con số đó đôi khi lớn hơn năng lực mà tiến trình được phép tiêu thụ.

Ví dụ:

| Thông tin | Giá trị minh họa |
| --- | ---: |
| CPU logic host | 32 |
| CPU nằm trong cpuset của workload | 8 |
| CPU quota tương đương | 2.5 core |
| Năng lực CPU tối đa theo quota | Khoảng 2.5 core-equivalents |

Trong ví dụ này, runtime không nên mặc định tạo 32 worker CPU-bound. Cpuset cho biết nơi workload có thể chạy; quota giới hạn tổng thời gian CPU. Nếu quota là giới hạn chặt, năng lực tiêu thụ dài hạn có thể thấp hơn số CPU được phép chạy trên.

### 4.1. API đếm CPU có thể trả lời câu hỏi khác

Một API có thể trả số processor của máy, số processor đang online, số processor được tiến trình nhìn thấy hoặc một giá trị ước lượng. Cần đọc đúng hợp đồng API và kiểm tra xem nó có tính đến container/job quota hay không.

### 4.2. CPU quota và CPU weight khác nhau

Quota thường đặt một mức CPU tối đa trong một chu kỳ. Weight/share thường quyết định tỷ lệ chia CPU tương đối khi có tranh chấp, không nhất thiết tạo một mức trần cố định.

### 4.3. Affinity không phải quota

Affinity giới hạn nơi một thread có thể chạy. Nó không nhất thiết giới hạn tổng thời gian CPU nếu có nhiều CPU trong tập affinity. Ngược lại, quota có thể giới hạn tổng thời gian dù workload được phép chạy trên nhiều CPU.

## 5. CPU quota và năng lực tính theo core-equivalent

Trong một số hệ thống quản lý tài nguyên, quota được biểu diễn bằng thời gian CPU cho phép trong một period.

Với quota \(Q\) và period \(P\), năng lực CPU tương đương theo số core là:

\[
C_{quota} = \frac{Q}{P}
\]

Nếu quota và period cùng dùng đơn vị microsecond, tỷ lệ này cho biết workload có thể tiêu thụ bao nhiêu core-equivalents trong dài hạn.

Ví dụ:

~~~text
quota = 150000 microseconds
period = 100000 microseconds

cpu_capacity = quota / period
             = 1.5 core-equivalents
~~~

### 5.1. Cgroup v2 trên Linux

Trong môi trường Linux dùng cgroup v2, một số thông tin CPU thường được cung cấp qua các file điều khiển trong cgroup:

| Thông tin | Ý nghĩa khái quát |
| --- | --- |
| **cpu.max** | Quota và period; giá trị max biểu thị không đặt quota ở cấp đó |
| **cpuset.cpus.effective** | Tập CPU thực tế được phép sử dụng |
| **cpu.stat** | Thống kê sử dụng CPU và throttling |
| **cpu.weight** | Trọng số chia sẻ CPU tương đối khi tranh chấp |

Đường dẫn cgroup phải được xác định từ thông tin mount và membership của tiến trình. Không nên giả định mọi hệ thống đều gắn cgroup tại một đường dẫn cố định.

### 5.2. Giới hạn theo cấp cha

Workload có thể nằm trong cgroup con nhưng bị giới hạn thêm bởi cgroup cha. Một cgroup con khai báo không có quota riêng không có nghĩa toàn bộ cây cgroup không có giới hạn.

### 5.3. Cpuset và quota cùng có hiệu lực

Cpuset xác định tập CPU được phép chạy; quota giới hạn tổng thời gian. Khi ước lượng năng lực, phải xét cả hai và các giới hạn cấp cha. Không thể chỉ lấy số CPU trong cpuset rồi bỏ qua quota.

### 5.4. Quota có thể tạo burst rồi throttling

Workload có thể sử dụng nhanh quota đầu chu kỳ rồi bị throttling cho tới chu kỳ kế tiếp. Điều này tạo latency dao động dù CPU host chưa bão hòa.

### 5.5. Quota không mô tả toàn bộ hiệu năng

Hai workload cùng quota 2 core-equivalents có thể có throughput khác nhau do CPU generation, cache, SMT, memory bandwidth và mức contention.

## 6. CPU affinity và cpuset

CPU affinity giới hạn processor mà một tiến trình hoặc thread được phép chạy. Cpuset là cơ chế quản lý tập CPU cho một nhóm workload.

### 6.1. Vì sao cần affinity?

- Giữ thread gần vùng nhớ NUMA mà nó sử dụng.
- Giảm di chuyển thread giữa CPU trong một workload nhạy latency.
- Cô lập một số tác vụ khỏi CPU dành cho tác vụ khác.
- Tuân thủ chính sách CPU được cấp cho container hoặc VM.

### 6.2. Affinity của thread có thể hẹp hơn cpuset

Một container được phép dùng CPU 0-7 nhưng một thread có affinity chỉ CPU 2-3. Khi đó thread đó chỉ chạy được trên tập giao nhau giữa affinity và cpuset.

### 6.3. CPU hotplug và thay đổi tập CPU

CPU có thể được đưa offline/online hoặc cpuset thay đổi. Runtime không nên xem kết quả phát hiện lúc startup là bất biến nếu nền tảng cho phép thay đổi trong lúc chạy.

### 6.4. Không tự đặt affinity chỉ dựa trên số lượng

Đặt affinity sai có thể làm giảm fairness hoặc locality. Chỉ nên pin thread khi có lý do đo đạc được và hiểu rõ topology.

## 7. CPU throttling, ready time và steal time

Một workload có thể chạy chậm dù không thấy CPU host đạt 100%.

- **Throttling:** workload bị giới hạn vì đã dùng hết quota trong chu kỳ.
- **CPU ready/wait time:** vCPU hoặc thread có việc nhưng chờ host scheduler cấp CPU.
- **Steal time:** trong một số môi trường guest, thời gian CPU mà guest muốn chạy nhưng hypervisor chưa cấp.
- **Contention:** nhiều workload tranh chấp cùng CPU hoặc tài nguyên CPU khác.

### 7.1. Throttling

Nếu container bị giới hạn 1 CPU-equivalent nhưng tạo nhiều worker CPU-bound, chúng có thể chạy dồn dập rồi cùng bị throttled. Tăng worker không làm tăng quota; nó có thể tăng context switching và tail latency.

### 7.2. CPU ready trong VM

Guest có thể báo vCPU runnable nhưng chưa được chạy vì host đang phục vụ VM khác. Cần đối chiếu metric guest với metric hypervisor/host.

### 7.3. Steal time

Steal time giúp nhận biết một phần thời gian guest không được cấp CPU như mong muốn. Cách đo và tên metric phụ thuộc hệ điều hành/virtualization platform.

### 7.4. CPU pressure

Ngoài utilization, cần theo dõi run queue, thời gian chờ được lập lịch, throttled time và latency của tác vụ. Một CPU không đạt 100% vẫn có thể là nút thắt đối với workload có giới hạn affinity hoặc quota.

## 8. NUMA và vị trí CPU/bộ nhớ

Máy chủ nhiều socket hoặc nhiều node NUMA có thể có độ trễ truy cập bộ nhớ khác nhau tùy CPU và node chứa trang nhớ.

### 8.1. NUMA locality

Một thread chạy trên CPU thuộc node A nhưng thường truy cập bộ nhớ ở node B có thể chịu chi phí truy cập remote memory. Hiệu năng phụ thuộc locality chứ không chỉ tổng số CPU và RAM.

### 8.2. VM và container có thể bị giới hạn NUMA

Hypervisor hoặc hệ điều hành có thể đặt vCPU và bộ nhớ trên một số node. Cấu hình không phù hợp có thể gây truy cập remote memory hoặc cạnh tranh băng thông.

### 8.3. Khi nào runtime cần quan tâm?

Ứng dụng có workload lớn, giữ dữ liệu lâu và nhạy memory latency có thể cần quan sát NUMA topology. Với ứng dụng nhỏ, tự pin CPU hoặc phân bổ NUMA thủ công có thể tăng độ phức tạp mà không đem lại lợi ích.

### 8.4. Không cộng số node để suy ra năng lực

NUMA node là cách tổ chức tài nguyên, không phải một đơn vị CPU hay RAM bổ sung độc lập. Cần xem CPU và memory được cấp thực tế trên từng node.

## 9. Bộ nhớ: nhiều con số trả lời nhiều câu hỏi

Khi nói “máy có bao nhiêu RAM”, cần xác định đang hỏi tổng RAM, RAM còn khả dụng, bộ nhớ tiến trình đang cư trú hay giới hạn bộ nhớ của workload.

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Physical memory** | RAM vật lý được hệ điều hành quản lý |
| **Available memory** | Ước lượng bộ nhớ hệ thống còn có thể cấp mà không gây áp lực nghiêm trọng |
| **Virtual address space** | Không gian địa chỉ ảo mà tiến trình có thể ánh xạ |
| **Committed memory** | Bộ nhớ mà hệ thống đã cam kết backing theo cơ chế nền tảng |
| **RSS/resident set** | Các trang của tiến trình hiện đang cư trú trong RAM |
| **Working set** | Tập trang đang cư trú được hệ điều hành tính cho tiến trình theo định nghĩa nền tảng |
| **Private memory** | Phần bộ nhớ riêng của tiến trình theo cách accounting của hệ điều hành |
| **Memory limit** | Giới hạn áp dụng cho tiến trình, job, container hoặc VM |
| **Memory pressure** | Mức độ hệ thống đang chịu sức ép cấp phát/thu hồi bộ nhớ |

### 9.1. Virtual address space không phải RAM đang dùng

Tiến trình có thể reserve một vùng địa chỉ lớn mà chưa commit hoặc chưa chạm tới mọi trang. Vì vậy, virtual size lớn không nhất thiết có nghĩa tiến trình đang chiếm lượng RAM vật lý tương ứng.

### 9.2. RSS không phải toàn bộ chi phí bộ nhớ duy nhất

RSS đo trang đang cư trú nhưng có thể tính cả trang dùng chung theo cách không phản ánh chính xác phần sở hữu riêng. Một số bộ nhớ được ánh xạ, shared memory, kernel buffer hoặc tài nguyên ngoài heap có thể không xuất hiện trong chỉ số heap của runtime.

### 9.3. Heap không phải toàn bộ memory footprint

Tiến trình còn có stack, code, shared libraries, memory mapping, native allocation, buffer I/O, cache và metadata runtime. Chỉ theo dõi heap có thể bỏ sót phần tăng bộ nhớ đáng kể.

### 9.4. Available khác với free

Hệ điều hành có thể dùng RAM trống làm cache có thể thu hồi. Available memory thường có ý nghĩa thực tế hơn free memory, nhưng cách ước lượng phụ thuộc nền tảng.

## 10. Bộ nhớ tiến trình và bộ nhớ được cấp cho workload

Trong môi trường bị giới hạn, cần xem cả bộ nhớ tiến trình lẫn giới hạn của nhóm chứa nó.

### 10.1. Process memory

Các metric tiến trình có thể gồm:

- Virtual size hoặc address space.
- RSS/working set.
- Private bytes hoặc private working set.
- Committed bytes.
- Heap/runtime-managed memory.
- Native memory và memory mapping.

Tên và cách tính khác nhau giữa hệ điều hành; không nên so sánh hai metric khác tên hoặc khác semantics như thể chúng tương đương.

### 10.2. Container memory

Container có thể bị giới hạn bởi cgroup hoặc cơ chế tương tự. Bộ nhớ dùng bởi process, page cache và các khoản khác có thể được tính vào limit theo quy tắc của hệ thống.

### 10.3. VM memory

Guest nhìn thấy lượng RAM được cấu hình cho VM, nhưng host vẫn quản lý RAM vật lý và có thể overcommit hoặc reclaim. Guest available memory không cho biết host còn bao nhiêu RAM.

### 10.4. Job/process limit

Một hệ điều hành có thể đặt giới hạn bộ nhớ cho process hoặc job. Tiến trình cần đọc giới hạn ở đúng phạm vi áp dụng, không chỉ tổng RAM máy.

## 11. Phát hiện memory limit trong container

Trên Linux dùng cgroup v2, một số thông tin thường gặp:

| Thông tin | Ý nghĩa khái quát |
| --- | --- |
| **memory.max** | Giới hạn bộ nhớ cứng ở cgroup hiện tại; max biểu thị không đặt trần tại cấp đó |
| **memory.current** | Lượng bộ nhớ hiện được tính cho cgroup |
| **memory.high** | Ngưỡng áp lực/reclaim cao, có thể gây throttling/reclaim trước hard limit |
| **memory.events** | Bộ đếm sự kiện như high, max, oom hoặc oom_kill tùy phiên bản |
| **memory.swap.max** | Giới hạn swap riêng nếu được cấu hình |

Đường dẫn và quyền đọc phụ thuộc cgroup mount, namespace và cấu hình runtime container. Không nên hard-code một đường dẫn mà không xác định membership và mount tương ứng.

### 11.1. Cgroup v1

Một số hệ thống cũ dùng cgroup v1 với tên file và cách tổ chức khác, chẳng hạn memory limit và usage được biểu diễn qua các file thuộc memory controller. Runtime cần nhận diện phiên bản/cấu trúc thay vì giả định chỉ có v2.

### 11.2. Giới hạn cha và con

Nếu cgroup con không có hard limit riêng, cgroup cha vẫn có thể giới hạn tổng bộ nhớ của cả nhóm. Giới hạn thực tế phải xét các ancestor liên quan.

### 11.3. memory.max không phải available memory

Nếu hard limit là 4 GB và cgroup đã dùng 3.5 GB, phần còn lại theo accounting chỉ khoảng 0.5 GB trước khi chạm trần, nhưng áp lực và khả năng cấp phát còn phụ thuộc cache có thể thu hồi, kernel memory, swap và các giới hạn khác.

### 11.4. Memory high và memory max có vai trò khác nhau

Ngưỡng high có thể khiến reclaim/throttling xảy ra trước khi chạm hard limit. Hard limit là ranh giới nghiêm ngặt hơn; vượt nó có thể dẫn tới OOM handling theo chính sách hệ thống.

## 12. Tính memory budget thực tế

Runtime không nên cấp toàn bộ memory limit cho heap hoặc một loại buffer. Cần dành ngân sách cho những thành phần khác và một khoảng an toàn.

Một mô hình đơn giản:

\[
M_{budget} = M_{effective\_limit} - M_{baseline} - M_{reserve}
\]

Trong đó:

- \(M_{effective\_limit}\) là giới hạn thực tế áp dụng.
- \(M_{baseline}\) là phần bộ nhớ nền của tiến trình và runtime.
- \(M_{reserve}\) là phần dự phòng cho biến động, native allocation, cache và hoạt động hệ thống.
- \(M_{budget}\) là ngân sách có thể phân bổ cho workload mục tiêu.

### 12.1. Ví dụ

Giả sử container có hard limit 4 GB, tiến trình và runtime cần khoảng 1 GB, dự phòng 0.5 GB. Ngân sách còn lại cho heap/buffer/workload mục tiêu xấp xỉ:

\[
4 - 1 - 0.5 = 2.5\ \text{GB}
\]

Đây là ước lượng thiết kế, không phải cam kết rằng 2.5 GB luôn cấp phát được. Cần xác minh bằng đo đạc dưới tải thực tế.

### 12.2. Ngân sách cho worker

Nếu mỗi worker giữ trung bình \(m\) byte và phần ngân sách dành cho worker là \(B\), giới hạn worker theo bộ nhớ có thể ước lượng:

\[
N_{memory} = \left\lfloor \frac{B}{m} \right\rfloor
\]

Nên dùng giá trị bảo thủ cho worker có kích thước biến động và tính cả buffer, stack, context cùng tài nguyên phụ.

### 12.3. Kết hợp giới hạn CPU và memory

Concurrency nên chịu giới hạn của nhiều tài nguyên cùng lúc. Worker CPU-bound cần xét CPU capacity; worker giữ payload lớn cần xét memory budget; worker gọi database cần xét connection capacity.

### 12.4. Không cấp phát hết ngân sách dự kiến

Runtime cần headroom để xử lý burst, fragmentation, thay đổi profile và hoạt động cleanup. Cấu hình chạm sát hard limit có thể làm hệ thống mất ổn định khi workload thay đổi nhẹ.

## 13. Memory pressure, reclaim và paging

Memory pressure xảy ra khi hệ thống phải nỗ lực nhiều hơn để đáp ứng nhu cầu bộ nhớ.

Các dấu hiệu có thể gồm:

- Available memory giảm.
- Reclaim hoặc page scan tăng.
- Page fault tăng.
- Swap-in/swap-out tăng.
- Allocation latency tăng.
- Runtime dành nhiều thời gian cho garbage collection.
- OOM event xuất hiện.

### 13.1. Reclaim

Hệ điều hành có thể thu hồi cache hoặc trang có thể tái tạo để tạo chỗ cho nhu cầu mới. Reclaim tiêu tốn CPU và I/O, có thể làm tăng latency.

### 13.2. Paging và swap

Trang ít được dùng có thể được chuyển ra storage hoặc được nạp lại khi truy cập. Swap có thể giúp hệ thống tiếp tục hoạt động khi thiếu RAM, nhưng latency storage cao hơn RAM nhiều bậc và có thể tạo swap storm.

### 13.3. Page fault không phải lúc nào cũng là lỗi

Page fault có thể là cơ chế bình thường để nạp trang lần đầu hoặc thực hiện copy-on-write. Cần phân biệt minor fault, major fault và fault bất thường theo hệ điều hành.

### 13.4. Memory pressure có thể làm CPU tăng

Reclaim, paging, GC và xử lý allocation thất bại có thể tiêu tốn CPU. Vì vậy, một sự cố ban đầu do thiếu RAM có thể biểu hiện thành CPU cao và throughput giảm.

## 14. Overcommit, allocation failure và OOM

Một lần cấp phát thành công không phải lúc nào cũng chứng minh toàn bộ bộ nhớ đã có backing vật lý ngay lúc đó. Hệ điều hành có thể dùng cơ chế overcommit hoặc cấp phát theo nhu cầu trang.

### 14.1. Overcommit

Overcommit cho phép tổng bộ nhớ được hứa hoặc ánh xạ vượt lượng RAM vật lý hiện có, dựa trên giả định không phải mọi tiến trình đều chạm tới toàn bộ vùng đã reserve/commit cùng lúc. Chính sách cụ thể tùy hệ điều hành.

### 14.2. Allocation success chưa chắc bảo đảm truy cập sau này

Một tiến trình có thể reserve hoặc nhận vùng nhớ rồi chỉ khi chạm trang mới phát sinh nhu cầu backing thực tế. Nếu hệ thống không thể đáp ứng tại thời điểm đó, lỗi có thể xuất hiện muộn hơn bước cấp phát ban đầu.

### 14.3. OOM killer hoặc job termination

Khi vượt giới hạn hoặc host thiếu bộ nhớ nghiêm trọng, hệ thống có thể chọn tiến trình để kết thúc hoặc từ chối cấp phát. Trong container, workload có thể bị OOM-kill khi chạm giới hạn cgroup dù host vẫn còn RAM cho workload khác.

### 14.4. Không nên dựa vào OOM để điều chỉnh heap

Runtime nên đặt giới hạn và dự phòng trước khi hệ thống phải kết thúc tiến trình. OOM là dấu hiệu cần điều tra ngân sách, leak, concurrency và giới hạn môi trường.

## 15. Bộ nhớ do runtime quản lý và bộ nhớ ngoài runtime

Một runtime có thể quản lý heap riêng, nhưng tổng bộ nhớ tiến trình còn có nhiều nguồn:

- Heap hoặc object store.
- Stack của thread/worker.
- Native allocation từ thư viện.
- Buffer I/O và network.
- Shared memory và memory mapping.
- Code cache và metadata.
- Cache ứng dụng.
- Bộ nhớ driver hoặc thiết bị được ánh xạ.

### 15.1. Heap nhỏ không có nghĩa tiến trình dùng ít RAM

Nếu thư viện native hoặc buffer tăng, RSS có thể tăng dù heap runtime ổn định. Cần quan sát cả memory do runtime quản lý lẫn process/container accounting.

### 15.2. Heap limit không phải process memory limit

Giới hạn heap chỉ kiểm soát một vùng do runtime quản lý. Nó không nhất thiết bao gồm stack, native memory, code cache hoặc memory mapping.

### 15.3. Fragmentation

Bộ nhớ có thể còn tổng dung lượng nhưng không có vùng phù hợp cho allocation cụ thể, tùy allocator và loại yêu cầu. Fragmentation có thể làm footprint tăng hoặc allocation thất bại.

### 15.4. Shared memory và attribution

Trang dùng chung có thể được tính khác nhau trong RSS/private memory của từng tiến trình. Khi phân tích tổng mức dùng của một nhóm, cần tránh cộng RSS của mọi process rồi kết luận đó là lượng RAM vật lý duy nhất đã dùng.

## 16. Giới hạn theo hệ điều hành và tiến trình

Container và VM không phải cách duy nhất giới hạn tài nguyên. Hệ điều hành có thể áp dụng quota ở cấp process, job, user hoặc service.

### 16.1. Linux resource limits

Linux có các resource limit ở cấp tiến trình/user, thường được quản lý qua rlimit. Ví dụ, giới hạn số file descriptor hoặc kích thước một số loại tài nguyên. Những giới hạn này độc lập với CPU quota hoặc memory cgroup.

### 16.2. Windows Job Objects

Windows Job Objects có thể nhóm tiến trình và áp dụng chính sách tài nguyên, chẳng hạn giới hạn CPU hoặc memory theo cấu hình job. Process nằm trong job có thể chịu giới hạn dù máy host còn tài nguyên.

### 16.3. Processor groups và affinity

Trên hệ thống có nhiều logical processor, API đếm và affinity có thể phụ thuộc processor group hoặc phạm vi tiến trình. Runtime cần dùng API phù hợp với phiên bản nền tảng và phạm vi thực thi.

### 16.4. Các giới hạn khác

Ngoài CPU và memory, workload có thể bị giới hạn bởi:

- Số process/thread.
- File descriptor hoặc handle.
- Số socket và connection.
- Dung lượng file tạm hoặc storage quota.
- IOPS và bandwidth.
- Shared memory.
- Số lượng thiết bị hoặc accelerator.

Một chương trình chỉ phát hiện CPU và RAM nhưng bỏ qua các quota khác vẫn có thể thất bại khi tạo socket, thread hoặc file mới.

## 17. Máy ảo và tài nguyên guest

Guest OS nhìn thấy một cấu hình phần cứng ảo do hypervisor trình bày. Số vCPU và RAM guest thấy là tài nguyên được gán ở tầng ảo, không nhất thiết là năng lực vật lý được dành riêng.

### 17.1. Guest CPU

Guest có thể thấy 4 vCPU nhưng host đang overcommit CPU. Khi host contention tăng, guest có thể thấy steal/ready time hoặc latency tăng.

### 17.2. Guest memory

Guest có thể thấy 8 GB RAM nhưng host dùng ballooning, reclaim hoặc overcommit. Guest available memory không cho biết host còn bao nhiêu RAM vật lý.

### 17.3. VM quota và container trong VM

Một container trong guest có thể chịu giới hạn cgroup thấp hơn cấu hình VM. Effective resource của process phải xét cả container và giới hạn guest; host/hypervisor lại có thể áp thêm giới hạn bên ngoài.

### 17.4. Nested limits

Một workload có thể nằm trong nhiều lớp: process limit, container limit, VM allocation và host policy. Giới hạn thực tế bị chi phối bởi các ràng buộc có hiệu lực ở mọi lớp liên quan.

## 18. Tính effective CPU và memory một cách thận trọng

Không phải lúc nào cũng có một API trả về duy nhất con số đúng cho mọi loại tài nguyên. Runtime có thể tổng hợp các quan sát và biểu diễn cả giá trị lẫn nguồn gốc.

### 18.1. CPU capacity

Một ước lượng khái niệm:

\[
C_{effective} \leq \min(C_{eligible}, C_{quota}, C_{parent})
\]

Trong đó:

- \(C_{eligible}\) là số CPU-equivalent trong giao của cpuset và affinity.
- \(C_{quota}\) là quota quy đổi thành core-equivalents nếu có hard quota.
- \(C_{parent}\) là giới hạn hiệu lực ở các cấp cha.

Đây là cận cấu hình đơn giản. CPU weight, contention, SMT, NUMA, heterogeneous core và throttling còn ảnh hưởng throughput thực tế.

### 18.2. Memory limit

Một ước lượng khái niệm:

\[
M_{effective\_limit} = \min(M_{process}, M_{container}, M_{parent}, M_{job})
\]

Chỉ đưa vào phép tính những giới hạn thực sự tồn tại và cùng semantics. Nếu một giới hạn không được biết, biểu diễn là unknown; không tự coi unknown là unlimited.

### 18.3. Current headroom

Headroom gần đúng có thể tính từ effective limit trừ current usage, nhưng cần tính đến reserve, reclaimable cache, swap policy, kernel accounting và memory pressure. Một con số headroom đơn lẻ không bảo đảm allocation thành công.

### 18.4. Giá trị, nguồn và độ tin cậy

Khi runtime tổng hợp resource information, nên lưu:

- Giá trị quan sát được.
- Đơn vị.
- Nguồn cung cấp.
- Phạm vi áp dụng.
- Thời điểm lấy mẫu.
- Trạng thái: finite, unlimited hoặc unknown.
- Độ tin cậy và các giả định.

## 19. Phát hiện tài nguyên khi startup và trong lúc chạy

Một lần phát hiện lúc startup giúp cấu hình ban đầu, nhưng không đủ nếu môi trường có thể thay đổi.

### 19.1. Startup detection

Khi khởi động, runtime có thể:

1. Nhận diện nền tảng, VM/container và phạm vi process/job.
2. Đọc CPU topology và processor count.
3. Đọc affinity/cpuset và quota.
4. Đọc memory limit và current usage.
5. Đọc các giới hạn tiến trình quan trọng.
6. Tính ngân sách ban đầu cho worker, pool và heap.
7. Ghi log nguồn và kết quả phát hiện.

### 19.2. Runtime refresh

Giới hạn có thể thay đổi do container được điều chỉnh, CPU online/offline, VM resize hoặc chính sách job. Runtime có thể refresh theo sự kiện nền tảng, chu kỳ phù hợp hoặc khi phát hiện throttling/allocation failure.

### 19.3. Không đọc file cấu hình liên tục trên đường nóng

Resource detection có thể tốn chi phí và kết quả có thể không nhất quán nếu đọc từng trường ở các thời điểm khác nhau. Nên lấy mẫu theo chu kỳ hoặc sự kiện, tạo snapshot cấu hình và cập nhật có kiểm soát.

### 19.4. Giới hạn giảm đột ngột

Nếu memory limit giảm trong khi tiến trình đang dùng nhiều hơn mức mới, hệ thống có thể tạo pressure hoặc OOM. Runtime cần giảm admission/concurrency, thu hồi cache có thể tái tạo và tránh tăng thêm footprint.

### 19.5. Không phải mọi thay đổi đều có thể xử lý tức thời

Một số runtime chỉ đọc resource limit lúc startup. Nếu môi trường có thể thay đổi động nhưng runtime không hỗ trợ refresh, cần cấu hình bảo thủ và vận hành theo giới hạn thấp nhất đã cam kết.

## 20. Cấu hình ứng dụng kết hợp với giới hạn môi trường

Ứng dụng có thể có cấu hình riêng như số worker, kích thước heap, queue capacity hoặc connection pool. Cấu hình này không được vượt qua giới hạn thực tế của môi trường.

Một nguyên tắc:

~~~text
effective_limit = detected_enforced_limit
configured_limit = application_setting

usable_limit = min(
    effective_limit,
    configured_limit
)
~~~

Nếu không có configured limit, runtime có thể dùng policy mặc định dựa trên effective capacity và headroom.

### 20.1. Cấu hình ứng dụng có thể chủ động thấp hơn

Quản trị viên có thể đặt worker thấp hơn số CPU được cấp để giữ headroom cho tác vụ khác. Runtime nên tôn trọng giới hạn cấu hình thấp hơn.

### 20.2. Không nâng trần vượt môi trường

Nếu app config yêu cầu 16 GB heap nhưng container chỉ có 4 GB memory limit, runtime cần từ chối hoặc điều chỉnh theo policy rõ ràng. Không được coi app config là quyền vượt qua cgroup/job limit.

### 20.3. Ưu tiên cấu hình phải minh bạch

Nên ghi rõ giá trị nào đến từ mặc định, cấu hình ứng dụng, giới hạn OS, container hoặc VM. Khi giá trị cuối khác yêu cầu cấu hình, log cần giải thích lý do.

### 20.4. Unknown và unlimited

Unknown nghĩa là runtime không xác định được giới hạn. Unlimited nghĩa là nguồn có thẩm quyền cho biết không đặt giới hạn tại phạm vi đó. Hai trạng thái không được gộp làm một.

## 21. Điều chỉnh worker và concurrency theo CPU

Số worker phù hợp phụ thuộc loại công việc và effective CPU capacity.

### 21.1. CPU-bound workload

Với công việc chủ yếu tính toán, số worker đồng thời thường nên gần với năng lực CPU thực tế, sau đó đo và điều chỉnh. Nếu quota là 2 core-equivalents, tạo hàng chục worker CPU-bound thường làm tăng tranh chấp hơn là throughput.

### 21.2. I/O-bound workload

Worker I/O-bound có thể chờ mạng, disk hoặc database nên concurrency có thể lớn hơn số CPU. Nhưng phải giới hạn theo connection pool, memory per task và năng lực dependency.

### 21.3. Mixed workload

Có thể tách pool CPU-bound và I/O-bound để một nhóm không chiếm hết worker của nhóm kia. Tổng concurrency vẫn phải nằm trong ngân sách CPU, memory và dependency.

### 21.4. Không dùng một công thức cho mọi workload

Số worker là quyết định dựa trên loại công việc, latency, quota, thời gian chờ, memory footprint và fairness. Công thức chỉ cung cấp điểm bắt đầu; benchmark dưới tải thực tế mới xác nhận được.

## 22. Điều chỉnh heap, cache và buffer theo memory limit

Heap hoặc cache quá lớn có thể làm runtime chạm hard limit; quá nhỏ có thể làm tăng GC, cache miss hoặc I/O.

### 22.1. Heap sizing

Nếu runtime có heap riêng, cần để lại bộ nhớ cho native allocation, stack, code, shared library, buffer và kernel accounting. Không nên gán toàn bộ container memory limit cho heap.

### 22.2. Cache sizing

Cache có thể được thu nhỏ khi memory pressure tăng nếu dữ liệu có thể tái tạo. Cần tránh eviction quá mạnh làm tăng tải lên database hoặc storage, tạo một vòng phản hồi mới.

### 22.3. Buffer sizing

Buffer lớn giúp giảm số lần I/O nhưng làm tăng memory per request. Với nhiều request đồng thời, tổng bộ nhớ có thể tăng nhanh. Giới hạn cả kích thước từng buffer và số buffer đang hoạt động.

### 22.4. Admission dựa trên memory headroom

Nếu mỗi tác vụ cần một lượng bộ nhớ đáng kể, runtime có thể giới hạn số tác vụ đang hoạt động dựa trên ngân sách còn lại. Cần dùng ước lượng bảo thủ và tránh cấp phát cùng lúc vượt dự kiến.

## 23. Phát hiện thất bại và xử lý khi không biết giới hạn

Resource detection có thể thất bại do quyền, nền tảng cũ, namespace hoặc API không cung cấp thông tin.

### 23.1. Unknown không phải unlimited

Nếu runtime không đọc được memory limit, không nên tự kết luận rằng tiến trình có toàn bộ RAM host. Có thể dùng fallback bảo thủ hoặc yêu cầu cấu hình rõ ràng.

### 23.2. Fallback theo tầng

Một policy có thể:

1. Dùng API cung cấp effective resources của process/container nếu có.
2. Kiểm tra giới hạn OS/job/cgroup ở phạm vi được phép.
3. Dùng thông tin host làm cận trên tham khảo, không xem là quota.
4. Áp dụng cấu hình ứng dụng hoặc mặc định bảo thủ.
5. Ghi rõ nguồn và mức độ chắc chắn.

### 23.3. Không đoán quota từ CPU utilization

CPU utilization thấp tại một thời điểm không chứng minh workload được cấp nhiều CPU; có thể workload đang chờ I/O hoặc vừa bị throttled. Quota và capacity cần được phát hiện từ cơ chế quản lý có thẩm quyền.

### 23.4. Không giả định memory headroom từ một lần đọc

Memory available thay đổi liên tục. Nên dùng safety margin, giới hạn concurrency và xử lý allocation failure thay vì dựa vào một snapshot duy nhất.

## 24. Các giới hạn bổ sung cần phát hiện

CPU và memory thường là hai giới hạn lớn, nhưng không phải tất cả.

| Giới hạn | Hệ quả khi chạm trần |
| --- | --- |
| Process/thread count | Không tạo được process hoặc thread mới |
| File descriptors/handles | Không mở được file, pipe hoặc socket |
| Socket/connection quota | Không tạo được kết nối mới |
| Disk quota/ephemeral storage | Không ghi được log, cache hoặc file tạm |
| IOPS/bandwidth | I/O latency tăng và queue dài |
| Shared memory | Không tạo hoặc attach được vùng chia sẻ |
| Device/accelerator quota | Không cấp được GPU hoặc thiết bị cần thiết |
| Lock/resource limit | Công việc chờ lâu hoặc không lấy được tài nguyên |

### 24.1. Resource limit có thể nằm ngoài process

Một tiến trình có thể không có giới hạn riêng nhưng bị giới hạn bởi container, job, user hoặc service manager. Cần xác định đúng phạm vi quản lý.

### 24.2. Capacity khác với permission

Tài nguyên có thể còn nhưng tiến trình không có quyền sử dụng. Lỗi permission không nên bị diễn giải thành hết tài nguyên.

### 24.3. Quota khác với availability

Quota là mức tối đa được phép dùng; availability là phần còn có thể dùng tại thời điểm đo. Cả hai cần được theo dõi.

## 25. Quan sát và chẩn đoán effective resources

Một báo cáo tài nguyên hữu ích nên thể hiện cả giá trị và nguồn:

| Trường | Ví dụ |
| --- | --- |
| Host logical CPUs | 32 |
| Process affinity CPUs | 0-7 |
| Effective cpuset | 0-7 |
| CPU quota | 250000 / 100000 |
| Effective CPU estimate | 2.5 core-equivalents |
| Host physical memory | 128 GiB |
| Process/container memory limit | 4 GiB |
| Current cgroup usage | 3.1 GiB |
| Memory high threshold | 3.5 GiB |
| Swap limit | Theo cấu hình môi trường |
| Resource source | OS/cgroup/job/VM/application config |

Các metric nên theo dõi:

- CPU utilization, quota, throttled time và run queue.
- vCPU ready/steal time trong VM nếu có.
- Memory current, limit, high events và OOM events.
- RSS/working set, private memory, heap và native allocation.
- Page fault, reclaim, swap in/out và allocation latency.
- Worker count, queue depth, concurrency và memory per task.
- Số lần resource detection thay đổi hoặc thất bại.

### 25.1. Ghi log nguồn phát hiện

Khi runtime chọn 2.5 CPU-equivalents hoặc 3 GB memory budget, cần biết con số đến từ quota, cpuset, config hay fallback. Điều này giúp giải thích vì sao hai môi trường cùng binary có cấu hình khác nhau.

### 25.2. Phân biệt limit event với usage event

Usage tăng chưa chắc đã chạm limit. Ngược lại, throttling hoặc reclaim có thể xảy ra trước khi metric usage chạm một giá trị trần dễ nhìn. Cần quan sát event và latency cùng lúc.

### 25.3. Cảnh báo theo xu hướng

Cảnh báo khi memory headroom giảm liên tục, CPU throttling tăng hoặc queue age tăng có thể phát hiện vấn đề trước OOM hoặc request timeout.

## 26. Ví dụ tổng hợp: cấu hình runtime trong container

Giả sử một dịch vụ chạy trong container:

~~~text
Host:
    32 logical CPUs
    128 GiB RAM

Container:
    cpuset: 4 CPUs
    CPU quota: 2.0 core-equivalents
    memory.max: 4 GiB
    memory.current: 1.2 GiB

Application config:
    workerCount: auto
    memoryBudget: auto
~~~

### 26.1. Tính CPU

Cpuset cho phép chạy trên 4 CPU, nhưng quota chỉ cho phép trung bình 2 core-equivalents. Runtime có thể bắt đầu với concurrency CPU-bound gần 2, rồi benchmark và điều chỉnh theo workload.

### 26.2. Tính memory

Memory limit là 4 GiB, usage hiện tại 1.2 GiB. Runtime không nên lấy 2.8 GiB còn lại làm heap ngay lập tức; cần dự phòng cho native memory, stack, buffer, page cache accounting và biến động tải.

### 26.3. Cấu hình pool

Worker CPU-bound có thể được giới hạn gần ngân sách CPU. Worker I/O-bound có thể nhiều hơn nhưng phải xét memory per request, database pool và deadline.

### 26.4. Khi quota giảm

Nếu operator giảm CPU quota từ 2 xuống 1 core-equivalent, runtime nên giảm admission hoặc concurrency khi có thể, theo dõi throttling và tránh tiếp tục tạo worker theo số CPU host.

### 26.5. Khi memory pressure tăng

Runtime có thể giảm cache có thể tái tạo, giới hạn request mới hoặc giảm batch. Nếu memory usage vẫn vượt hard limit, hệ thống có thể từ chối cấp phát hoặc kết thúc workload.

## 27. Ví dụ tổng hợp: tiến trình chạy trong VM và container

Một tiến trình nằm trong container bên trong guest VM:

~~~text
Physical host
  |
  +-- Hypervisor: VM allocation
        |
        +-- Guest OS: 4 vCPU, 8 GiB RAM
              |
              +-- Container: 2 CPU quota, 3 GiB memory limit
                    |
                    +-- Process: app-specific worker/heap limits
~~~

### 27.1. CPU

Tiến trình chịu giới hạn container, guest và host/hypervisor. Container quota 2 CPU-equivalents không bảo đảm guest luôn nhận đủ 2 CPU-equivalents nếu host đang contention hoặc VM bị giới hạn thêm.

### 27.2. Memory

Container có thể có hard limit 3 GiB dù guest nhìn thấy 8 GiB. Host có thể còn ít RAM hơn dự kiến hoặc đang reclaim VM memory. Runtime trong process cần tôn trọng giới hạn gần nhất và quan sát áp lực từ các tầng bên ngoài nếu có thể.

### 27.3. Chẩn đoán nhiều tầng

Nếu process bị chậm, cần phân biệt cgroup throttling, guest CPU ready/steal, host contention và workload bên trong process. Một metric đơn lẻ không đủ để xác định tầng gây nghẽn.

## 28. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Số CPU mà API trả về là số CPU tiến trình được dùng.”**  
API có thể trả số CPU host hoặc số processor nhìn thấy; quota và affinity có thể thấp hơn.

**Nhầm lẫn 2 — “Một logical processor tương đương một core vật lý.”**  
SMT cho phép một core có nhiều logical processor nhưng chúng chia sẻ tài nguyên.

**Nhầm lẫn 3 — “vCPU là core vật lý được dành riêng.”**  
vCPU thường là ngữ cảnh được hypervisor lập lịch trên CPU host.

**Nhầm lẫn 4 — “Cpuset và quota là cùng một giới hạn.”**  
Cpuset giới hạn nơi chạy; quota giới hạn tổng thời gian CPU.

**Nhầm lẫn 5 — “CPU weight là hard CPU cap.”**  
Weight thường điều chỉnh tỷ lệ chia sẻ khi tranh chấp, khác với quota đặt trần.

**Nhầm lẫn 6 — “Host còn RAM thì container luôn cấp phát được.”**  
Container có thể chạm memory limit riêng và bị OOM-kill dù host còn RAM.

**Nhầm lẫn 7 — “RSS bằng lượng heap đang dùng.”**  
RSS gồm nhiều vùng cư trú, còn heap chỉ là một phần của footprint.

**Nhầm lẫn 8 — “Virtual memory size là RAM vật lý đã dùng.”**  
Vùng địa chỉ có thể được reserve hoặc map mà chưa có toàn bộ trang vật lý backing.

**Nhầm lẫn 9 — “Memory limit trừ usage là số byte chắc chắn cấp phát được.”**  
Accounting, reserve, pressure, reclaim và các giới hạn khác khiến headroom chỉ là ước lượng.

**Nhầm lẫn 10 — “Không đọc được limit nghĩa là unlimited.”**  
Unknown và unlimited là hai trạng thái khác nhau; cần fallback bảo thủ.

**Nhầm lẫn 11 — “Chỉ cần phát hiện tài nguyên lúc startup.”**  
Quota, cpuset, VM allocation và memory pressure có thể thay đổi khi chương trình đang chạy.

**Nhầm lẫn 12 — “Tăng worker luôn tận dụng CPU tốt hơn.”**  
Nếu quota thấp hoặc worker giữ nhiều bộ nhớ, tăng concurrency có thể làm throttling, queue và memory pressure nặng hơn.

## 29. Tự kiểm tra kiến thức

### Tình huống A: CPU host và container

Host có 32 logical CPU; container có quota tương đương 2.5 core và cpuset gồm 8 CPU. Nên dùng số nào làm điểm bắt đầu cho worker CPU-bound?

**Gợi ý:** dùng quota 2.5 core-equivalents làm cận năng lực dài hạn, đồng thời xét cpuset, workload và benchmark. Không tạo 32 worker chỉ vì host có 32 CPU logic.

### Tình huống B: CPU weight

Một workload có CPU weight thấp nhưng không có quota cứng. Có thể kết luận nó bị giới hạn tối đa ở một số core cố định không?

**Gợi ý:** không. Weight chủ yếu quyết định tỷ lệ chia CPU khi tranh chấp; cần xem quota/cpuset và tải cạnh tranh.

### Tình huống C: memory limit

Host có 128 GiB RAM nhưng container có memory limit 4 GiB. Runtime nên dùng con số nào để đặt giới hạn heap?

**Gợi ý:** dùng memory limit hiệu lực của container làm cận trên, trừ baseline và reserve; không dùng toàn bộ RAM host.

### Tình huống D: RSS tăng nhưng heap không tăng

Điều gì có thể giải thích hiện tượng này?

**Gợi ý:** native allocation, stack, memory mapping, shared library, buffer hoặc code cache tăng. Cần xem process/container memory chứ không chỉ heap.

### Tình huống E: container bị OOM dù host còn RAM

Vì sao có thể xảy ra?

**Gợi ý:** workload đã chạm hard limit riêng của cgroup/container. Host memory còn không làm mất hiệu lực giới hạn đó.

### Tình huống F: quota giảm khi đang chạy

Một container bị giảm CPU quota một nửa. Điều gì có thể xảy ra nếu runtime giữ nguyên worker count lớn?

**Gợi ý:** throttling tăng, queue và tail latency có thể tăng. Runtime cần giảm admission/concurrency nếu policy hỗ trợ.

### Tình huống G: memory headroom

Memory limit là 4 GiB, usage là 3.5 GiB. Có nên cấp thêm một buffer 0.5 GiB?

**Gợi ý:** không nên coi phép trừ là bảo đảm. Cần reserve, accounting khác, pressure và mức biến động; buffer có thể làm chạm hard limit.

### Tình huống H: VM lồng container

Guest thấy 4 vCPU và 8 GiB RAM; container có quota 1 CPU và memory limit 2 GiB. Giới hạn nào cần dùng cho process?

**Gợi ý:** process phải tôn trọng container limit cùng các giới hạn guest/host bên ngoài. Tầng gần process không được vượt giới hạn cứng của container.

## 30. Ghi nhớ cốt lõi

**Tài nguyên mà chương trình có thể sử dụng được quyết định bởi các giới hạn hiệu lực ở mọi lớp, không chỉ bởi phần cứng host.**

- Phân biệt host capacity, tài nguyên được gán, enforced limit và current availability.
- Physical core, logical processor, vCPU, quota và affinity có ý nghĩa khác nhau.
- CPU quota có thể quy đổi thành core-equivalents; cpuset/affinity giới hạn tập CPU được phép chạy.
- CPU weight/share khác quota; throttling, ready time và steal time giải thích vì sao workload có thể chậm dù host chưa bão hòa.
- NUMA locality và CPU topology ảnh hưởng hiệu năng ngoài số lượng processor.
- Physical memory, available memory, virtual address space, RSS/working set, heap và memory limit không đồng nghĩa.
- Container có thể bị OOM ở hard limit riêng dù host còn RAM.
- Memory pressure, reclaim, paging, swap và overcommit có thể làm latency tăng trước khi allocation thất bại.
- Effective limit phải xét cả giới hạn cha, container, job và process; unknown không được xem là unlimited.
- Heap, worker, cache, buffer và pool cần ngân sách cùng safety margin.
- Phát hiện tài nguyên lúc startup hữu ích nhưng cần refresh hoặc phản ứng khi giới hạn thay đổi.
- Quan sát cả usage, limit, throttling, pressure, queue và allocation events để chẩn đoán đúng tầng.

Runtime đáng tin cậy cần cấu hình theo **năng lực thực tế mà workload được phép sử dụng**, giữ headroom và điều chỉnh concurrency khi môi trường thay đổi. Đây là nguyên tắc của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
