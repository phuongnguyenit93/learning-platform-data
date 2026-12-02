# CPU ảo, bộ nhớ cấp phát và tác động của việc phân bổ vượt mức

Một máy ảo có thể được cấu hình 8 CPU ảo và 16 GiB RAM, nhưng điều đó không có nghĩa hypervisor dành riêng ngay 8 lõi vật lý và 16 GiB RAM riêng biệt cho máy ảo. CPU ảo (vCPU) là tài nguyên xử lý mà guest operating system nhìn thấy; hypervisor lập lịch các vCPU lên CPU logic của host. Bộ nhớ guest được ánh xạ qua nhiều lớp địa chỉ; hypervisor và kernel host quản lý việc cấp trang RAM vật lý, thu hồi, chia sẻ hoặc hoán đổi trang theo cấu hình và áp lực tài nguyên.

**Phân bổ vượt mức (overcommit/oversubscription)** xảy ra khi tổng tài nguyên ảo đã cấp hoặc cam kết cho các máy ảo lớn hơn phần tài nguyên vật lý sẵn có. Với CPU, nhiều vCPU có thể chia sẻ thời gian chạy trên ít CPU logic của host hơn. Với RAM, tổng dung lượng bộ nhớ guest được cấu hình có thể lớn hơn RAM vật lý dành cho máy ảo; hệ thống dựa vào working set thực tế, cấp phát theo nhu cầu, ballooning, page sharing, reclaim hoặc swap để quản lý chênh lệch.

Overcommit giúp tăng mức sử dụng phần cứng khi nhiều máy ảo không dùng tài nguyên đồng thời. Nhưng tỷ lệ overcommit không tự chứng minh hệ thống an toàn. Nếu nhiều guest cùng đạt đỉnh CPU hoặc working set RAM cùng tăng, vCPU phải chờ scheduler, guest có thể chịu áp lực bộ nhớ, host có thể swap hoặc OOM. Bài học này phân biệt tài nguyên được cấu hình, tài nguyên được bảo đảm và tài nguyên thực sự đang dùng; giải thích cách hypervisor lập lịch CPU, ánh xạ bộ nhớ, xử lý overcommit và quan sát dấu hiệu tranh chấp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vCPU, pCPU/CPU logic của host, core vật lý và hardware thread.
2. Giải thích cách hypervisor lập lịch vCPU lên CPU host và vì sao vCPU không phải một lõi vật lý riêng.
3. Tính và diễn giải tỷ lệ vCPU/pCPU với mẫu số được xác định rõ.
4. Phân biệt CPU reservation, limit/cap và shares/weight ở mức khái niệm.
5. Mô tả guest virtual address, guest physical address và host physical address.
6. Giải thích nested paging như EPT/NPT và vai trò của TLB trong dịch địa chỉ.
7. Phân biệt bộ nhớ guest được cấu hình, bộ nhớ host đã cấp, resident memory và working set.
8. Giải thích ballooning, page sharing/KSM, reclaim, host swap và guest swap.
9. Tính tỷ lệ memory overcommit và nhận diện rủi ro khi working set đồng thời đạt đỉnh.
10. Phân biệt overcommit tài nguyên của hypervisor với Linux kernel memory commit accounting.
11. Giải thích tác động của NUMA, vCPU pinning và huge pages.
12. Dùng công cụ Linux/KVM/libvirt để quan sát CPU, bộ nhớ và dấu hiệu tranh chấp.
13. Xây dựng quy trình capacity planning và xử lý khi VM bị chậm hoặc OOM.

## 1. Tài nguyên ảo và tài nguyên vật lý

### 1.1. Guest nhìn thấy tài nguyên ảo

Máy ảo (VM) chạy một hệ điều hành khách (guest OS). Guest OS nhìn thấy một tập tài nguyên được hypervisor trình bày:

- Một hoặc nhiều CPU ảo (vCPU).
- Một dung lượng RAM guest.
- Thiết bị lưu trữ ảo.
- Card mạng ảo.
- Bộ điều khiển và thiết bị ảo khác.

Guest OS lập lịch các tiến trình và luồng của nó trên vCPU như thể đó là CPU của máy tính. Nó quản lý bộ nhớ guest như thể có RAM vật lý riêng. Nhưng phía dưới, hypervisor phải ánh xạ và chia sẻ tài nguyên host giữa nhiều VM.

~~~text
Ứng dụng trong VM
       │
       ▼
Guest OS scheduler / memory manager
       │
       ▼
vCPU + guest physical memory
       │
       ▼
Hypervisor / host kernel
       │
       ├── lập lịch vCPU lên CPU host
       └── ánh xạ trang guest vào RAM host
       │
       ▼
CPU và RAM vật lý
~~~

### 1.2. Tài nguyên cấu hình, reservation, limit và usage

Cần tách các khái niệm:

- **Configured/provisioned:** dung lượng CPU/RAM được khai báo cho VM.
- **Reservation/guarantee:** phần tài nguyên host được bảo đảm hoặc dành riêng theo cơ chế của hypervisor.
- **Limit/cap:** mức tối đa VM được phép sử dụng.
- **Shares/weight:** trọng số ưu tiên tương đối khi nhiều VM cạnh tranh tài nguyên.
- **Current usage/resident:** tài nguyên host thực tế đang được sử dụng tại thời điểm đo.
- **Working set:** phần bộ nhớ hoặc tập dữ liệu đang được workload truy cập tích cực trong một khoảng thời gian.

Tên gọi và semantics chi tiết khác nhau giữa VMware, Hyper-V, KVM/libvirt và nền tảng cloud. Đọc tài liệu của hypervisor cụ thể trước khi diễn giải các trường cấu hình.

### 1.3. Vì sao overcommit có thể hữu ích?

Nhiều VM thường có tải không đồng bộ:

- Máy phát triển có thể nhàn rỗi ngoài giờ làm việc.
- Máy chủ báo cáo chỉ dùng CPU mạnh vào một số khung giờ.
- Dịch vụ web có lưu lượng theo mùa hoặc theo đợt.
- Một số guest cấp phát RAM lớn nhưng không chạm toàn bộ vùng đó.

Nếu mọi VM đều phải được dành riêng toàn bộ tài nguyên cấu hình ngay từ đầu, host có thể bỏ phí CPU và RAM trong thời gian guest nhàn rỗi. Overcommit cho phép nhà vận hành lập kế hoạch dựa trên xác suất và đặc điểm tải thực tế.

Đổi lại, hệ thống chấp nhận rủi ro rằng nhiều VM có thể cùng cần tài nguyên tại một thời điểm. Capacity planning phải dựa trên workload đỉnh, độ quan trọng dịch vụ và mức dự phòng, không chỉ tổng cấu hình danh nghĩa.

## 2. CPU ảo và lập lịch vCPU

### 2.1. vCPU là gì?

**vCPU (virtual CPU)** là CPU mà guest OS nhìn thấy. Trong một số hypervisor, mỗi vCPU được hiện thực bằng một thread hoặc execution context của host; hypervisor phối hợp với host scheduler để chạy thread đó trên CPU logic vật lý.

Khi vCPU đang chạy, guest có thể thực thi lệnh như bình thường. Khi vCPU không được scheduler cấp CPU, VM không tiến triển trên vCPU đó dù guest có luồng runnable đang chờ.

vCPU không đồng nghĩa với một core vật lý được dành riêng. Một VM có 8 vCPU có thể được lập lịch trên các CPU host khác nhau theo thời gian, trừ khi có pinning hoặc chính sách placement cụ thể.

### 2.2. pCPU, core và hardware thread

Khi nói tỷ lệ vCPU/pCPU, cần định nghĩa pCPU:

- **Physical core:** lõi thực thi vật lý trong CPU package.
- **Hardware thread/logical CPU:** một ngữ cảnh thực thi mà hệ điều hành host nhìn thấy; SMT/Hyper-Threading có thể cung cấp nhiều logical CPU trên một core.
- **Host CPU/pCPU trong công cụ hypervisor:** thường là CPU logic mà vCPU thread có thể được lập lịch lên, nhưng thuật ngữ tùy nền tảng.

Một core có hai hardware thread không có nghĩa năng lực xử lý tăng gấp đôi. Hai thread chia sẻ một số tài nguyên thực thi và cache của core. Vì vậy, tỷ lệ 2 vCPU trên một logical CPU khác với 2 vCPU trên một physical core; phải ghi rõ mẫu số khi so sánh.

### 2.3. vCPU scheduler

Hypervisor/host scheduler phân phối thời gian CPU cho các vCPU thread. Một vCPU có thể ở các trạng thái khái quát:

- Running: đang được chạy trên một CPU host.
- Runnable/ready: có thể chạy nhưng đang chờ CPU.
- Blocked: đang chờ I/O, timer, lock hoặc sự kiện khác.
- Halted/idle: guest không có công việc cần thực thi trên vCPU đó.

Nếu nhiều vCPU runnable hơn số CPU host có thể phục vụ đồng thời, một số vCPU phải chờ. Scheduler có thể luân phiên chạy chúng theo chính sách fairness, weight, quota, affinity và ưu tiên.

~~~text
VM A: vCPU0 ─┐
VM A: vCPU1 ─┤
VM B: vCPU0 ─┼──> Host scheduler ──> CPU logic 0..N
VM B: vCPU1 ─┤
VM C: vCPU0 ─┘

Nhiều vCPU runnable có thể phải chia sẻ thời gian CPU host.
~~~

### 2.4. CPU overcommit ratio

Một cách tính đơn giản:

\[
\text{CPU overcommit ratio}
=
\frac{\text{Tổng vCPU đã cấp}}{\text{Số CPU host được chọn làm mẫu số}}
\]

Ví dụ host có 32 CPU logic có thể dùng cho VM và tổng cộng cấp 64 vCPU:

\[
64 / 32 = 2:1
\]

Tỷ lệ này nói rằng trung bình có hai vCPU được cấp trên mỗi CPU logic host. Nó không cho biết hai vCPU đó có cùng bận hay không, cũng không cho biết hiệu năng thực tế của SMT, tần số CPU, NUMA hoặc workload.

Một host có 2:1 với VM nhàn rỗi có thể hoạt động tốt. Một host 1:1 nhưng tất cả workload liên tục tranh cùng cache, memory bandwidth hoặc I/O vẫn có thể chậm.

### 2.5. CPU burst và tải đồng thời

Overcommit phù hợp hơn khi workload có tính burst và không đồng thời đạt đỉnh. Ví dụ VM A dùng CPU mạnh vào buổi sáng, VM B vào ban đêm. Nếu hai tải không trùng nhau, host có thể chia sẻ CPU hiệu quả.

Rủi ro tăng khi:

- Nhiều VM cùng chạy batch job hoặc build.
- Nhiều guest có tải CPU liên tục.
- VM có vCPU count quá lớn so với số core host.
- Host còn chạy workload riêng như storage, network, monitoring.
- Interrupt, emulator thread và I/O thread cũng cần CPU.
- Một workload tạo nhiều lock contention hoặc cache/memory bandwidth pressure.

CPU overcommit có thể gây tăng latency dù tổng CPU utilization nhìn chưa đạt 100%, bởi một số vCPU thread có thể bị trì hoãn do affinity, quota, NUMA hoặc contention cục bộ.

## 3. CPU ready, steal time và dấu hiệu tranh chấp

### 3.1. CPU ready time

Trong một số nền tảng, **CPU ready time** mô tả thời gian vCPU sẵn sàng chạy nhưng chưa được cấp CPU host. Chỉ số và cách đặt tên phụ thuộc hypervisor.

Ready time tăng kéo dài cho thấy VM muốn chạy nhưng phải chờ scheduler. Đây là dấu hiệu quan trọng hơn chỉ nhìn tỷ lệ vCPU/pCPU.

### 3.2. Steal time trong Linux guest

Linux guest có thể báo **steal time**: thời gian vCPU lẽ ra có thể chạy nhưng hypervisor đã cấp CPU host cho công việc khác. Trong top, trường %st có thể phản ánh phần thời gian bị steal trên hệ thống hỗ trợ.

Steal time thấp không chứng minh VM không bị giới hạn ở mọi tầng; cách báo cáo phụ thuộc hypervisor và guest. Cần kết hợp latency, run queue, CPU utilization và số liệu host.

### 3.3. Phân biệt guest CPU usage và host CPU contention

Guest có thể hiển thị CPU usage thấp vì vCPU không được chạy đủ thời gian để thực thi. Nếu chỉ nhìn %CPU trong guest, có thể nhầm rằng ứng dụng không cần CPU.

Cần so sánh:

- Guest CPU utilization.
- Guest run queue và load.
- Guest steal time.
- Host CPU utilization theo từng CPU.
- CPU time và run queue của vCPU thread.
- Ready/wait metrics do hypervisor cung cấp.
- CPU quota/cgroup và affinity.

### 3.4. Dấu hiệu CPU overcommit quá mức

- p95/p99 latency tăng khi nhiều VM cùng tải.
- Guest steal time hoặc CPU ready time tăng.
- Run queue trong guest kéo dài.
- Host CPU logic bận không đều, một số CPU bị quá tải do pinning.
- Tăng context switch và scheduler wait.
- Batch job kéo dài dù tổng vCPU cấu hình lớn.

Không nên tăng vCPU cho VM một cách tự động khi VM chậm. Thêm vCPU có thể tăng số thread runnable và làm scheduler contention nặng hơn, nhất là khi workload không song song hóa tốt.

## 4. CPU reservation, limit, shares và pinning

### 4.1. Reservation/guarantee

CPU reservation trong hypervisor thường biểu thị mức tài nguyên tối thiểu được bảo đảm cho VM khi có contention, theo cách nền tảng định nghĩa. Reservation giúp bảo vệ workload quan trọng nhưng làm giảm phần CPU còn có thể phân bổ linh hoạt cho VM khác.

### 4.2. Limit/cap

CPU limit giới hạn mức CPU tối đa VM có thể dùng. Một VM có thể còn vCPU runnable nhưng bị throttled vì chạm cap. Guest có thể thấy CPU thiếu dù host còn CPU nhàn rỗi, tùy cách cấu hình.

### 4.3. Shares/weight

Shares hoặc weight quy định tỷ lệ ưu tiên tương đối khi các VM cùng tranh CPU. Weight cao hơn có thể được cấp nhiều thời gian hơn khi contention, nhưng không nhất thiết là bảo đảm số GHz cố định.

### 4.4. vCPU pinning

Pinning gắn vCPU hoặc vCPU thread với một tập CPU host. Nó có thể giảm di chuyển giữa CPU, cải thiện locality và làm hiệu năng dễ dự đoán hơn cho workload phù hợp.

Nhưng pinning cứng có thể:

- Làm một số CPU host quá tải trong khi CPU khác rảnh.
- Giảm khả năng scheduler cân bằng tải.
- Tạo xung đột giữa VM với host service/interrupt.
- Làm mất locality nếu pin vCPU và memory không cùng NUMA node.

Pinning nên dựa trên đo đạc, topology CPU, SMT, NUMA và nhu cầu latency. Không nên pin mọi vCPU một cách máy móc.

### 4.5. Ví dụ cấu hình KVM/libvirt

Một phần XML minh họa:

~~~xml
<vcpu placement='static'>4</vcpu>
<cputune>
  <vcpupin vcpu='0' cpuset='2'/>
  <vcpupin vcpu='1' cpuset='3'/>
  <vcpupin vcpu='2' cpuset='4'/>
  <vcpupin vcpu='3' cpuset='5'/>
</cputune>
~~~

Đây là ví dụ cấu hình pinning bốn vCPU vào CPU logic host 2, 3, 4, 5. Số CPU hợp lệ và mapping NUMA/SMT phải được kiểm tra trên host. Cấu hình thật có thể cần dành CPU cho emulator thread, I/O thread và tác vụ kernel.

## 5. Bộ nhớ trong máy ảo: ba lớp địa chỉ

### 5.1. Guest virtual address

Ứng dụng trong guest dùng địa chỉ ảo. Guest OS quản lý page table của các tiến trình và dịch guest virtual address sang guest physical address.

### 5.2. Guest physical address

Guest OS nhìn thấy một không gian địa chỉ vật lý riêng gọi là guest physical address (GPA). Guest nghĩ rằng đây là RAM vật lý của máy, nhưng hypervisor còn phải ánh xạ GPA sang RAM vật lý của host.

### 5.3. Host physical address

Host physical address (HPA) xác định vị trí trang RAM vật lý trên máy chủ. Hypervisor và phần cứng phối hợp để dịch địa chỉ qua nhiều tầng.

~~~text
Ứng dụng trong guest
       │
       ▼
Guest Virtual Address (GVA)
       │ guest page table
       ▼
Guest Physical Address (GPA)
       │ second-level translation
       │ EPT (Intel) / NPT (AMD)
       ▼
Host Physical Address (HPA)
       │
       ▼
RAM vật lý host
~~~

Đây là mô hình khái niệm phổ biến với nested paging. Chi tiết page walk, TLB và quyền truy cập phụ thuộc CPU và hypervisor.

### 5.4. EPT/NPT và nested paging

Intel Extended Page Tables (EPT) và AMD Nested Page Tables (NPT), còn gọi là second-level address translation, cho phép phần cứng hỗ trợ dịch GPA sang HPA. Guest vẫn quản lý page table riêng cho tiến trình; phần cứng kết hợp hai tầng dịch khi truy cập bộ nhớ.

TLB có thể cache kết quả dịch phù hợp để giảm chi phí. Nếu TLB miss, page walk có thể cần nhiều bước hơn so với dịch địa chỉ trong hệ điều hành không ảo hóa. CPU hiện đại tối ưu các thao tác này bằng TLB và page-walk cache.

### 5.5. Vì sao dịch hai tầng quan trọng?

Ảo hóa bộ nhớ cần bảo đảm guest không thể truy cập tùy ý RAM của VM khác hoặc host. Hypervisor kiểm soát ánh xạ GPA → HPA và quyền truy cập. Guest OS chỉ quản lý các mapping bên trong không gian mà hypervisor cấp cho nó.

Khi có page fault trong guest, guest OS có thể xử lý nếu đó là lỗi mapping ở tầng guest. Nếu vấn đề thuộc mapping GPA → HPA hoặc tài nguyên host, hypervisor/host có thể phải xử lý. Phần mềm guest không nhất thiết nhìn thấy toàn bộ nguyên nhân ở tầng host.

## 6. Bộ nhớ cấu hình và bộ nhớ thực tế

### 6.1. Configured memory

Khi VM được cấu hình 16 GiB RAM, guest OS thường nhìn thấy dung lượng guest physical memory tương ứng. Nhưng số liệu này không tự nói host đã dành riêng 16 GiB RAM vật lý chỉ cho VM.

Tùy hypervisor và cấu hình, host có thể cấp phát backing pages theo nhu cầu, đặt reservation, dùng huge pages, chia sẻ trang giống nhau hoặc hỗ trợ ballooning.

### 6.2. Resident memory của VM

Resident memory là lượng RAM host hiện đang backing cho các trang của VM theo cách công cụ hypervisor/kernel kế toán. Nó có thể khác dung lượng guest cấu hình.

Các nguyên nhân:

- Guest chưa chạm tới toàn bộ RAM cấu hình.
- Một số trang chưa được cấp vật lý do demand allocation.
- Trang zero hoặc identical pages có thể được chia sẻ nếu cơ chế hỗ trợ.
- Balloon driver trả lại một phần trang cho host.
- Host có thể swap một phần trang của tiến trình QEMU/VM.
- Memory reservation hoặc hugepage backing có thể giữ nhiều RAM hơn working set hiện tại.

Cần xem định nghĩa metric của hypervisor: resident, consumed, committed, active và guest-used có thể đo các khái niệm khác nhau.

### 6.3. Working set

**Working set** là phần bộ nhớ workload đang truy cập tích cực trong một khoảng thời gian. Guest có thể được cấu hình 16 GiB nhưng ứng dụng chỉ thường xuyên truy cập 5 GiB. Nếu nhiều VM có working set nhỏ và không trùng thời điểm, host có thể overcommit dựa trên thống kê tải.

Tuy nhiên, working set có thể tăng đột ngột khi backup, cache warm-up, batch, deploy hoặc truy vấn dữ liệu lớn. Capacity planning cần xem peak và mức đồng thời, không chỉ mức trung bình.

### 6.4. Reservation và guarantee bộ nhớ

Một số hypervisor hỗ trợ memory reservation hoặc guarantee. Phần RAM được reservation thường được bảo đảm theo chính sách nền tảng và không thể tự do cấp cho VM khác.

Reservation giúp workload quan trọng có khả năng chạy ổn định khi host chịu áp lực. Đổi lại, reservation giảm mức overcommit có thể đạt được. Cần phân biệt reservation với configured maximum và current resident usage.

## 7. Memory overcommit

### 7.1. Định nghĩa và tỷ lệ

Memory overcommit xảy ra khi tổng dung lượng RAM ảo được cấp hoặc cam kết cho VM lớn hơn phần RAM vật lý có thể dành cho các VM đó.

Một cách tính đơn giản:

\[
\text{Memory overcommit ratio}
=
\frac{\text{Tổng RAM cấu hình/cam kết cho VM}}
{\text{RAM vật lý khả dụng cho VM sau khi trừ phần dự phòng}}
\]

Mẫu số phải được định nghĩa rõ: có thể là RAM host, RAM còn lại sau hypervisor/host reserve, hoặc pool RAM được phép phân bổ. Không so sánh các tỷ lệ nếu dùng mẫu số khác nhau.

### 7.2. Ví dụ tính overcommit

Giả sử host có 128 GiB RAM:

- 12 GiB dành cho host OS, hypervisor và dịch vụ nền.
- 16 GiB giữ làm headroom an toàn.
- 100 GiB còn lại được xem là pool có thể phân bổ cho VM.

Tổng RAM cấu hình cho các VM là 160 GiB:

\[
160 / 100 = 1.6:1
\]

Tỷ lệ 1.6:1 cho biết cấu hình guest vượt pool vật lý khả dụng 60%. Nếu working set đồng thời chỉ 70 GiB, host có thể hoạt động ổn định. Nếu nhiều VM cùng tăng working set lên 115 GiB, host phải reclaim, balloon, swap hoặc từ chối cấp phát; độ trễ có thể tăng và OOM có thể xảy ra.

### 7.3. Vì sao memory overcommit rủi ro hơn CPU overcommit?

CPU có thể được time-share: vCPU chờ một lát rồi chạy tiếp. Điều này làm tăng latency và giảm throughput, nhưng tài nguyên xử lý có thể được phân phối theo thời gian.

RAM của working set đang hoạt động cần được resident để truy cập nhanh. Nếu thiếu RAM, hệ thống phải thu hồi cache, đẩy trang ra swap hoặc tái nạp dữ liệu. Nếu workload liên tục truy cập trang bị thu hồi, hệ thống có thể thrashing: thời gian bị tiêu tốn cho reclaim và I/O thay vì công việc hữu ích.

Vì vậy, memory overcommit cần headroom và dự báo peak cẩn thận. Không nên coi tỷ lệ CPU và tỷ lệ RAM là hai con số có rủi ro tương đương.

### 7.4. Các cơ chế hỗ trợ memory overcommit

Tùy hypervisor, hệ thống có thể dùng:

- Demand allocation: chỉ backing trang khi cần.
- Ballooning: yêu cầu guest trả lại các trang không cần thiết.
- Page sharing/deduplication: chia sẻ trang giống nhau.
- Memory compression: nén một số trang để giảm RAM vật lý cần dùng.
- Host swapping: chuyển một số trang guest backing ra storage.
- Reclaim page cache hoặc vùng reclaimable của host.
- Memory hotplug/hot-unplug trong các cấu hình hỗ trợ.

Các cơ chế này không miễn phí. Chúng có thể làm tăng CPU, latency, I/O hoặc khiến guest thiếu bộ nhớ.

## 8. Ballooning và virtio-balloon

### 8.1. Balloon driver hoạt động thế nào?

Ballooning là cơ chế phối hợp giữa hypervisor và guest OS. Guest có driver balloon. Khi hypervisor muốn thu hồi RAM host, nó yêu cầu driver tăng kích thước balloon. Driver cấp phát và giữ các trang bên trong guest, rồi thông báo các trang tương ứng để hypervisor có thể thu hồi backing pages ở host.

~~~text
Trước ballooning:
Host RAM ── backing ──> Guest RAM 16 GiB
                         ├── working set
                         └── guest free pages

Hypervisor yêu cầu reclaim:
Guest balloon driver chiếm một phần guest free pages
       │
       ▼
Guest nhìn thấy RAM khả dụng giảm
       │
       ▼
Hypervisor có thể thu hồi backing pages tương ứng
~~~

Tên “inflate” thường chỉ việc balloon tăng kích thước và chiếm các trang guest; “deflate” giải phóng các trang balloon để guest dùng lại. Cách điều khiển cụ thể tùy driver và hypervisor.

### 8.2. Ballooning giúp gì?

- Host có thể thu hồi trang guest chưa dùng tích cực.
- Giảm nhu cầu swap toàn bộ tiến trình VM ở host.
- Cho phép điều chỉnh lượng RAM host backing theo nhu cầu.
- Guest OS tự quyết định reclaim cache hoặc swap theo chính sách của mình.

Ballooning thường hiệu quả hơn việc host tự swap trang guest mà không biết semantics bên trong guest, vì guest OS có hiểu biết về trang cache, anonymous memory và working set của ứng dụng.

### 8.3. Ballooning có thể làm guest chậm

Nếu guest còn nhiều free memory, balloon có thể chiếm các trang đó với tác động nhỏ. Nếu guest đã thiếu RAM, balloon buộc guest reclaim cache hoặc swap anonymous pages. Khi guest tiếp tục cần những trang này, page fault và I/O tăng.

Dấu hiệu có thể gồm:

- Guest MemAvailable giảm.
- Guest swap-in/swap-out tăng.
- Major page fault tăng.
- Ứng dụng trong guest tăng latency.
- Balloon target tăng đồng thời với workload peak.

Ballooning không tạo thêm RAM vật lý; nó phân phối lại áp lực giữa guest và host.

### 8.4. Virtio-balloon trong KVM

Với KVM/QEMU, virtio-balloon là thiết bị ảo và driver guest trao đổi thông tin với hypervisor. Một đoạn libvirt XML minh họa:

~~~xml
<devices>
  <memballoon model='virtio'/>
</devices>
~~~

Driver phải được cài và hoạt động trong guest. Nếu guest không có driver tương thích hoặc balloon bị tắt, hypervisor không thể sử dụng cơ chế này theo cách mong muốn.

### 8.5. Ballooning khác memory hotplug

Ballooning thay đổi số trang guest bị giữ bởi balloon driver trong khi thiết bị RAM ảo và topology guest có thể vẫn giữ nguyên. Memory hotplug/hot-unplug thay đổi cấu hình RAM mà guest OS nhìn thấy qua cơ chế hotplug. Hai kỹ thuật có thể phối hợp nhưng không đồng nghĩa.

## 9. Page sharing, KSM và huge pages

### 9.1. Page sharing

Nếu nhiều VM có các trang RAM chứa nội dung giống hệt nhau, một số hypervisor có thể chia sẻ một bản vật lý thay vì giữ nhiều bản sao. Khi một guest ghi vào trang chia sẻ, hệ thống có thể dùng copy-on-write để tạo bản riêng.

Page sharing có thể tiết kiệm RAM với VM có hệ điều hành hoặc dữ liệu giống nhau. Nhưng việc quét và so sánh trang có CPU overhead; khi guest ghi, copy-on-write có thể tạo latency.

### 9.2. KSM trên Linux

Kernel Samepage Merging (KSM) của Linux có thể tìm các trang anonymous đủ điều kiện (được đánh dấu mergeable) giống nhau và hợp nhất chúng thành một trang dùng chung theo cơ chế copy-on-write. KSM thường được bật qua cấu hình kernel và được quản lý bằng các tham số dưới /sys/kernel/mm/ksm; không phải mọi trang anonymous đều tự động được quét và hợp nhất.

Một số trường có thể quan sát khi KSM hoạt động:

~~~sh
cat /sys/kernel/mm/ksm/pages_shared
cat /sys/kernel/mm/ksm/pages_sharing
cat /sys/kernel/mm/ksm/pages_unshared
~~~

KSM không bảo đảm mọi trang giống nhau đều được hợp nhất ngay. Nó có chi phí scan và lợi ích phụ thuộc workload. Một số triển khai hạn chế hoặc tắt KSM vì cân nhắc bảo mật side-channel, độ trễ hoặc chi phí CPU.

### 9.3. Huge pages

Huge pages dùng trang có kích thước lớn hơn trang cơ sở thông thường. Chúng có thể giảm số lượng page-table entry và TLB pressure, có lợi cho VM có working set lớn hoặc workload memory-intensive.

Đổi lại:

- Cần vùng RAM phù hợp và alignment.
- Có thể khó cấp phát nếu RAM bị phân mảnh.
- Giảm tính linh hoạt của reclaim/overcommit trong một số cấu hình.
- Memory reservation hoặc pinning huge pages có thể làm RAM bị giữ cố định.
- Cần cân nhắc NUMA placement.

Huge pages không tự làm mọi workload nhanh hơn. Đo TLB miss, page fault, memory latency và khả năng cấp phát trước khi bật.

## 10. Swap ở host và swap trong guest

### 10.1. Guest swap

Guest OS có thể dùng swap device/file của chính nó để đẩy các trang guest anonymous ra khỏi guest RAM. Guest quản lý việc chọn trang theo hiểu biết về tiến trình và working set của nó.

### 10.2. Host swap

Host OS có thể swap các trang của tiến trình QEMU hoặc memory backing của VM ra storage. Điều này có thể khiến guest nghĩ rằng RAM của nó vẫn resident, nhưng mỗi lần guest truy cập một trang bị host swap, host phải nạp trang trở lại.

### 10.3. Double paging

Nếu guest swap và host swap cùng xảy ra, đường truy cập có thể phức tạp:

~~~text
Ứng dụng guest truy cập trang
       │
       ▼
Guest page table / guest swap
       │
       ▼
Host backing page
       │
       ├── resident: truy cập tiếp
       │
       └── host-swapped: phải đọc lại từ storage
~~~

Guest có thể phải đọc từ virtual disk để lấy trang guest-swapped; host lại có thể cần đọc trang backing của VM trước khi guest tiếp tục. Sự kết hợp này có thể tạo I/O và latency rất lớn.

### 10.4. Tránh dùng host swap làm kế hoạch capacity chính

Host swap có thể giúp hệ thống sống sót trong một số tình huống, nhưng swap nặng trên trang RAM của VM thường làm latency khó dự đoán. Với workload nhạy latency, nên có memory headroom, reservation phù hợp và theo dõi balloon/reclaim trước khi host rơi vào swap storm.

Không phải mọi hypervisor đều xử lý host swap giống nhau; một số nền tảng khuyến nghị hoặc cấm một số cấu hình swapping. Tuân theo hướng dẫn vận hành của nền tảng.

## 11. NUMA, vNUMA và locality

### 11.1. NUMA trên host

Máy chủ nhiều socket thường có nhiều NUMA node. Mỗi node có CPU và vùng RAM local. Truy cập RAM local thường có latency thấp hơn và băng thông tốt hơn so với truy cập RAM remote qua interconnect.

### 11.2. vNUMA trong guest

Hypervisor có thể trình bày topology vNUMA cho guest để guest OS lập lịch CPU và cấp phát memory theo node. Nếu topology guest không khớp host placement, guest có thể chọn CPU và memory không tối ưu.

### 11.3. vCPU pinning và memory placement

Khi pin vCPU vào một NUMA node nhưng backing memory nằm ở node khác, truy cập có thể đi qua NUMA interconnect. Điều này làm tăng latency và giảm băng thông.

Cần xem cùng lúc:

- CPU topology và SMT.
- Số vCPU trên từng vNUMA node.
- Memory backing theo host NUMA node.
- CPU pinning và emulator/I/O threads.
- Workload memory access pattern.

### 11.4. NUMA imbalance

Một VM có thể chậm dù host còn RAM tổng thể vì node local của nó đã thiếu RAM, trong khi node khác còn nhiều. Overcommit theo tổng dung lượng không phản ánh đầy đủ khả năng cấp phát local. Cần theo dõi per-node memory và placement.

## 12. Tách overcommit CPU và memory trong capacity planning

### 12.1. CPU planning

Khi tính CPU pool:

1. Xác định số CPU logic host thực sự dành cho VM.
2. Dành CPU cho host kernel, storage/network IRQ, emulator và management.
3. Xem workload peak và mức đồng thời.
4. Xác định số vCPU theo nhu cầu song song thực tế của từng VM.
5. Đặt reservation/weight/limit cho workload quan trọng.
6. Theo dõi ready/steal time và tail latency.

Không chỉ cộng vCPU rồi chia cho core. Một VM 16 vCPU nhưng ứng dụng chỉ có hai luồng CPU-bound có thể không cần 16 vCPU; VM có nhiều luồng đồng thời lại cần nhiều hơn.

### 12.2. Memory planning

Một mô hình đơn giản:

\[
\text{VM memory pool}
=
\text{Host RAM}
-
\text{Host reserve}
-
\text{Safety headroom}
\]

Sau đó so sánh:

\[
\text{Peak concurrent working set}
\leq
\text{VM memory pool}
\]

Đây là mô hình capacity planning khái quát, chưa tính chi tiết overhead hypervisor, metadata, huge pages, device memory, kernel memory và reservation của nền tảng. Cần thêm headroom theo loại workload và khả năng reclaim thực tế.

### 12.3. Không lấy average làm giới hạn duy nhất

Nếu 20 VM mỗi VM dùng trung bình 2 GiB nhưng peak đồng thời có thể là 8 GiB, capacity dựa trên trung bình 2 GiB sẽ đánh giá thấp rủi ro.

Nên xem phân phối theo thời gian, peak đồng thời, tương quan workload và kịch bản sự cố. Một batch job đồng loạt sau backup có thể làm nhiều VM tăng working set cùng lúc.

### 12.4. Ví dụ kết hợp CPU và RAM

Một host có 32 CPU logic và 128 GiB RAM. Pool VM dùng 28 CPU logic sau khi dành CPU cho host; RAM pool có thể phân bổ là 100 GiB sau khi trừ reserve/headroom.

- Tổng vCPU cấp cho VM: 56 → tỷ lệ 2:1 theo 28 CPU logic.
- Tổng RAM cấu hình: 150 GiB → tỷ lệ 1.5:1 theo pool 100 GiB.
- CPU peak đồng thời: 20 vCPU chạy CPU-bound → còn trong khả năng xử lý danh nghĩa, nhưng vẫn cần kiểm tra memory bandwidth và contention.
- Working set RAM peak đồng thời: 115 GiB → vượt pool 15 GiB, cần reclaim/balloon/swap hoặc giảm tải.

Hai tỷ lệ không thể thay thế cho nhau. CPU có thể time-share; memory pressure có thể tạo reclaim và I/O đắt đỏ.

## 13. Quan sát CPU và memory trên KVM/Linux

### 13.1. Xem topology host

~~~sh
lscpu
numactl --hardware
~~~

lscpu hiển thị socket, core, thread và logical CPU theo cách hệ thống báo cáo. numactl --hardware cho biết NUMA node và dung lượng memory theo node nếu công cụ được cài.

### 13.2. Quan sát CPU host

~~~sh
mpstat -P ALL 1
vmstat 1
top
~~~

Các dấu hiệu:

- CPU utilization cao kéo dài.
- Run queue host tăng.
- Một số CPU bị bão hòa do pinning.
- Guest steal time tăng.
- Latency ứng dụng tăng cùng thời điểm nhiều VM chạy.

mpstat và vmstat giúp quan sát host, nhưng không thay thế metric riêng của hypervisor.

### 13.3. Quan sát guest

Trong Linux guest:

~~~sh
top
mpstat 1
vmstat 1
cat /proc/stat
~~~

Xem CPU usage, run queue, steal time nếu được báo, swap activity và page fault. Trong top, cột st có thể biểu diễn steal time trên nền tảng hỗ trợ.

### 13.4. Quan sát libvirt

Một số lệnh thường dùng:

~~~sh
virsh domstats vm-name --vcpu --balloon --cpu-total
virsh dommemstat vm-name
virsh vcpupin vm-name
virsh vcpuinfo vm-name
~~~

Các trường và mức độ hỗ trợ phụ thuộc phiên bản libvirt, QEMU, driver và balloon driver trong guest. dommemstat có thể thiếu hoặc không cập nhật một số trường nếu guest agent/balloon không hỗ trợ.

### 13.5. Quan sát tiến trình QEMU

Có thể tìm PID QEMU và xem thread:

~~~sh
ps -eLo pid,tid,psr,pcpu,comm | grep qemu
pidstat -t -p 1234 1
cat /proc/1234/status
cat /proc/1234/smaps_rollup
~~~

Thay 1234 bằng PID thực tế. Mỗi vCPU thread có thể có CPU usage khác nhau. smaps_rollup giúp xem RSS/PSS của tiến trình QEMU, nhưng số liệu process không tự thay thế metric guest memory hoặc cgroup accounting.

### 13.6. Quan sát host memory pressure

~~~sh
free -h
cat /proc/meminfo
vmstat 1
journalctl -k
~~~

Theo dõi MemAvailable, SwapFree, swap-in/swap-out, page fault, dirty/writeback và OOM log. Nếu host MemAvailable thấp và swap activity tăng, cần xem có VM nào làm working set tăng bất thường hay ballooning không hiệu quả.

### 13.7. Cgroup của QEMU

Trên host dùng cgroup v2, QEMU có thể nằm trong một cgroup quản lý resource. Các file như memory.current, memory.max, memory.events, cpu.stat và cpu.max có thể cho biết usage, limit, OOM event và throttling.

Đường dẫn thực tế phụ thuộc systemd/libvirt và cấu hình. Xác định cgroup của PID qua /proc/PID/cgroup trước khi đọc các file tương ứng. Không giả định mọi QEMU process nằm ở /sys/fs/cgroup root.

## 14. Linux memory commit accounting không đồng nhất với VM overcommit

### 14.1. Hai khái niệm cùng tên nhưng khác tầng

Linux có cơ chế **memory overcommit accounting** để quyết định có chấp nhận một số yêu cầu cấp phát virtual memory/commit hay không. Đây là cơ chế của kernel host đối với tiến trình, khác với việc hypervisor cấp tổng RAM guest lớn hơn RAM vật lý.

Trên Linux, có thể xem:

~~~sh
cat /proc/sys/vm/overcommit_memory
cat /proc/meminfo | grep -E 'CommitLimit|Committed_AS'
~~~

### 14.2. overcommit_memory

Giá trị thường gặp:

- 0: heuristic overcommit; kernel ước lượng có chấp nhận yêu cầu hay không.
- 1: luôn cho phép overcommit theo chính sách này.
- 2: strict accounting; giới hạn commit được kiểm soát theo CommitLimit.

Chi tiết công thức và ngoại lệ phụ thuộc kernel, swap và cấu hình. Đây không phải phép đo trực tiếp số RAM vật lý đã resident.

### 14.3. CommitLimit và Committed_AS

- **CommitLimit:** giới hạn commit được kernel tính theo chính sách và cấu hình.
- **Committed_AS:** tổng lượng bộ nhớ được kernel tính là đã commit theo accounting.

Committed_AS không đồng nghĩa RSS hoặc working set. Một vùng virtual memory đã được commit có thể chưa được chạm và chưa resident trong RAM.

Đặc biệt, không dùng CommitLimit/Committed_AS thay cho metric memory overcommit của hypervisor. Chúng giúp hiểu hành vi cấp phát của tiến trình QEMU/host, không mô tả toàn bộ backing và reservation của VM.

## 15. Xử lý khi VM bị chậm hoặc OOM

### 15.1. Phân biệt guest OOM, host OOM và cgroup OOM

- **Guest OOM:** guest OS thiếu memory trong phạm vi RAM guest mà nó nhìn thấy.
- **Host OOM:** kernel host không thể đáp ứng nhu cầu bộ nhớ toàn máy và có thể chọn tiến trình để kill.
- **Cgroup OOM:** nhóm tiến trình hoặc VM bị giới hạn bởi memory.max và chạm giới hạn cgroup.

Một VM có thể bị guest OOM dù host còn RAM, hoặc QEMU có thể bị host/cgroup OOM dù guest không chủ động dùng hết RAM theo cách guest nhìn thấy.

### 15.2. Quy trình điều tra CPU contention

1. Kiểm tra latency và thời điểm bắt đầu chậm.
2. Xem guest CPU usage, run queue và steal time.
3. Xem CPU host theo từng logical CPU.
4. Xem CPU ready/ready wait metrics của hypervisor nếu có.
5. Kiểm tra vCPU count, pinning, shares/weight và CPU limit.
6. Kiểm tra emulator/I/O threads và workload host.
7. Đánh giá vCPU count có vượt mức song song hữu ích của ứng dụng không.
8. Thử giảm contention hoặc điều chỉnh placement rồi đo lại.

### 15.3. Quy trình điều tra memory pressure

1. Xác định lỗi xuất hiện trong guest, host hay cgroup.
2. Xem MemAvailable và swap activity ở phạm vi tương ứng.
3. Xem guest working set và ứng dụng có tăng heap/cache/queue không.
4. Xem balloon target và memory stats của hypervisor.
5. Kiểm tra host swap, reclaim, OOM logs.
6. Xem cgroup memory.current/max/events nếu có.
7. Kiểm tra NUMA placement, huge pages và reservation.
8. Giảm overcommit, tăng headroom hoặc giới hạn workload nếu cần.
9. Chạy lại workload peak và theo dõi latency, page fault, swap và OOM events.

### 15.4. Tránh xử lý triệu chứng bằng cách tăng vCPU/RAM tùy tiện

Tăng vCPU có thể tăng scheduler contention hoặc không giúp nếu ứng dụng không song song hóa. Tăng RAM cấu hình cho guest có thể không giúp nếu host không có backing memory hoặc cgroup đang giới hạn QEMU. Trước khi thay đổi, xác định đúng tầng đang nghẽn và bảo đảm host có tài nguyên thực tế.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| 8 vCPU nghĩa là có 8 core riêng | vCPU được scheduler ánh xạ lên CPU host; chỉ pin/reservation mới có thể tạo bảo đảm cụ thể theo nền tảng |
| 2:1 CPU overcommit luôn an toàn | Phụ thuộc workload đồng thời, ready time, latency, topology và CPU pool |
| 2 hardware threads bằng 2 physical cores | SMT chia sẻ tài nguyên của một core, không tăng gấp đôi năng lực |
| Guest cấu hình 16 GiB nghĩa host đã reserve đủ 16 GiB | Configured memory, reservation và resident backing là các khái niệm khác nhau |
| Ballooning tạo thêm RAM | Ballooning trả lại hoặc phân phối lại backing pages, không tạo RAM vật lý |
| Host còn RAM nên guest không thể OOM | Guest có thể thiếu RAM trong giới hạn riêng; cgroup cũng có thể chạm memory.max |
| Swap used luôn là sự cố | Cần xem swap-in/out hiện tại và latency, không chỉ tổng swap đã dùng |
| Memory overcommit 1.5:1 nghĩa mọi VM dùng 1.5 lần RAM | Đây là tỷ lệ tổng cấu hình/cam kết so với pool; không mô tả working set |
| KSM luôn tiết kiệm RAM miễn phí | KSM có CPU overhead, COW cost và cân nhắc bảo mật |
| Huge pages luôn nhanh hơn | Lợi ích phụ thuộc TLB, locality, allocation và reclaim flexibility |
| Committed_AS là RAM đã dùng | Đây là host kernel commit accounting, không phải RSS/resident memory |
| Tăng vCPU luôn làm VM nhanh hơn | Workload có thể không song song hóa; nhiều vCPU làm tăng contention |

## 17. Bài tập tự kiểm tra

### Bài 1: CPU overcommit ratio

Một host có 24 CPU logic dành cho VM và đã cấp 48 vCPU. Tỷ lệ CPU overcommit theo mẫu số này là bao nhiêu?

**Gợi ý:** 48 / 24 = 2:1. Cần ghi rõ 24 là CPU logic, không tự gọi đó là 24 physical core.

### Bài 2: vCPU và core

Một VM có 8 vCPU. Có thể kết luận VM có thể chạy 8 luồng CPU-bound đồng thời trên 8 core vật lý không?

**Gợi ý:** Không. Cần xem số CPU host, scheduler, pinning, reservation, SMT và contention.

### Bài 3: CPU ready và steal

Guest có CPU usage 35% nhưng steal time cao và ứng dụng chậm. Một giả thuyết hợp lý là gì?

**Gợi ý:** vCPU muốn chạy nhưng bị host scheduler trì hoãn; guest CPU usage thấp không chứng minh host còn CPU dành cho VM.

### Bài 4: Memory overcommit ratio

Host có 96 GiB RAM pool dành cho VM sau khi trừ reserve. Tổng RAM guest cấu hình là 144 GiB. Tỷ lệ overcommit là bao nhiêu?

**Gợi ý:** 144 / 96 = 1.5:1.

### Bài 5: Working set peak

Tổng RAM guest cấu hình là 144 GiB nhưng peak concurrent working set là 70 GiB trên pool 96 GiB. Điều đó có chứng minh hệ thống an toàn trong mọi trường hợp không?

**Gợi ý:** Không. Cần headroom cho host/hypervisor, overhead, workload burst, tương quan peak và các reservation; nhưng số liệu cho thấy mức working set hiện đo thấp hơn pool.

### Bài 6: Ballooning

Hypervisor tăng balloon target trong khi guest đang thiếu RAM. Điều gì có thể xảy ra?

**Gợi ý:** Guest phải reclaim cache hoặc swap; page fault và I/O có thể tăng, làm ứng dụng chậm.

### Bài 7: Double paging

Vì sao guest swap và host swap cùng xảy ra có thể gây latency rất lớn?

**Gợi ý:** Một lần truy cập có thể cần nạp trang từ guest virtual disk và/hoặc nạp lại trang backing của QEMU từ host storage.

### Bài 8: KSM

Ba VM có một số trang anonymous giống nhau. KSM hợp nhất các trang này thành một bản dùng chung. Điều gì xảy ra khi một VM ghi vào trang đó?

**Gợi ý:** Copy-on-write tạo bản riêng cho VM ghi; việc này có thể làm tăng RAM và tạo chi phí CPU/latency.

### Bài 9: NUMA placement

vCPU của VM được pin vào NUMA node 0 nhưng phần lớn RAM backing nằm ở node 1. Có thể có vấn đề gì?

**Gợi ý:** Truy cập remote memory qua interconnect làm tăng latency và giảm băng thông; cần cân nhắc vNUMA và memory placement.

### Bài 10: Phân biệt commit accounting

Committed_AS trên host tăng mạnh. Có thể kết luận RAM resident của các VM tăng cùng mức không?

**Gợi ý:** Không. Committed_AS là kernel commit accounting; nó không đồng nghĩa RSS hoặc resident backing của VM.

## 18. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **VM** | Máy ảo chạy guest OS trên hypervisor |
| **vCPU** | CPU ảo mà guest OS nhìn thấy |
| **pCPU / logical CPU** | CPU logic của host có thể được scheduler sử dụng |
| **Physical core** | Lõi thực thi vật lý trong CPU |
| **Hardware thread / SMT** | Ngữ cảnh thực thi logic chia sẻ tài nguyên core |
| **CPU overcommit** | Cấp tổng vCPU lớn hơn số CPU host được chọn làm mẫu số |
| **CPU ready time** | Thời gian vCPU runnable nhưng chờ host cấp CPU |
| **Steal time** | Thời gian guest vCPU bị hypervisor lấy mất cơ hội chạy |
| **Reservation** | Tài nguyên được bảo đảm/dành trước theo hypervisor |
| **Limit/cap** | Mức sử dụng tối đa được phép |
| **Shares/weight** | Trọng số tương đối khi tranh chấp tài nguyên |
| **CPU pinning** | Gắn vCPU thread với CPU host cụ thể/tập CPU |
| **GVA** | Địa chỉ ảo của tiến trình trong guest |
| **GPA** | Địa chỉ vật lý mà guest OS nhìn thấy |
| **HPA** | Địa chỉ RAM vật lý của host |
| **EPT/NPT** | Cơ chế dịch địa chỉ tầng hai hỗ trợ ảo hóa bộ nhớ |
| **Nested paging** | Dịch địa chỉ qua guest page table và second-level mapping |
| **Memory overcommit** | Tổng RAM guest cấu hình/cam kết vượt pool RAM vật lý khả dụng |
| **Working set** | Phần bộ nhớ workload đang truy cập tích cực |
| **Ballooning** | Cơ chế guest driver trả lại một phần backing pages cho host |
| **Virtio-balloon** | Thiết bị/driver balloon trong hệ KVM/QEMU |
| **Page sharing / KSM** | Chia sẻ các trang có nội dung giống nhau |
| **Copy-on-write** | Tạo bản riêng khi một bên ghi vào trang đang chia sẻ |
| **Huge pages** | Trang bộ nhớ lớn hơn trang cơ sở |
| **NUMA / vNUMA** | Kiến trúc bộ nhớ không đồng nhất / topology NUMA được trình bày cho guest |
| **Host swap** | Swap trang của host hoặc tiến trình VM ra storage |
| **Guest swap** | Swap do guest OS quản lý bên trong VM |
| **Memory pressure** | Áp lực nhu cầu bộ nhớ gây reclaim, swap hoặc OOM |
| **Committed_AS** | Lượng bộ nhớ được host Linux tính vào commit accounting |
| **CommitLimit** | Giới hạn commit theo chính sách kernel Linux |

Ảo hóa cho phép nhiều VM chia sẻ CPU và RAM host, nhưng tài nguyên ảo không phải tài nguyên vật lý riêng. vCPU cần được host scheduler cấp thời gian chạy; guest RAM cần được ánh xạ và backing bởi RAM host. Overcommit giúp tận dụng phần tài nguyên nhàn rỗi khi workload không đạt đỉnh cùng lúc, nhưng rủi ro xuất hiện khi CPU ready time tăng, working set vượt pool, ballooning buộc guest swap hoặc host phải reclaim/swap mạnh. **Hãy xác định rõ mẫu số của tỷ lệ overcommit, đo peak đồng thời và giữ headroom cho host**; với CPU theo dõi ready/steal và latency, với RAM theo dõi working set, MemAvailable, balloon, swap, NUMA và OOM ở đúng tầng host, guest hoặc cgroup.
