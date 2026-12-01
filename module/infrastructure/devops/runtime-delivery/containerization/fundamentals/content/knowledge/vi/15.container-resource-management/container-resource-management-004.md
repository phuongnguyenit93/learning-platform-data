# CPU affinity với cpuset và cân nhắc khi gắn ứng dụng vào CPU cụ thể

CPU affinity là khả năng giới hạn những CPU logic mà một tiến trình hoặc nhóm tiến trình được phép chạy. Trong container, Docker có thể áp dụng giới hạn này bằng tùy chọn cpuset, qua đó yêu cầu kernel chỉ lập lịch các tiến trình thuộc container trên một tập CPU được chọn. Cấu hình này hữu ích khi cần cô lập workload theo lõi CPU, giữ một ứng dụng gần với vùng cache hoặc NUMA node nhất định, hay dành một nhóm CPU cho tác vụ có yêu cầu độ trễ.

Gắn container vào một CPU cụ thể không đồng nghĩa container được sở hữu độc quyền CPU đó. Các tiến trình khác trên host hoặc container khác vẫn có thể chạy trên cùng CPU nếu chúng không bị ràng buộc bởi chính sách tương ứng. CPU affinity cũng khác với giới hạn quota: cpuset quyết định tiến trình được phép chạy ở đâu, còn quota quyết định lượng thời gian CPU mà nhóm tiến trình có thể sử dụng trong một chu kỳ. Chọn sai CPU hoặc đặt cpuset quá hẹp có thể làm giảm hiệu năng, tăng tranh chấp và gây mất cân bằng tải.

Trong chương **Giới hạn tài nguyên và đọc hành vi của cgroups**, người học tìm hiểu cách kernel phân phối và giới hạn CPU, bộ nhớ cùng các tài nguyên khác cho container. Nội dung thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

## 1. CPU affinity và cpuset là gì?

Một máy Linux có thể có nhiều CPU logic. CPU logic là đơn vị mà kernel lập lịch tiến trình; nó thường tương ứng với một hardware thread do CPU vật lý cung cấp. Một lõi vật lý có thể cung cấp nhiều CPU logic nếu bật SMT/Hyper-Threading.

CPU affinity mô tả tập CPU mà một thread được phép chạy trên đó. Linux cung cấp cơ chế affinity ở cấp thread thông qua các system call như sched_setaffinity và sched_getaffinity. Kernel không lập lịch thread ra ngoài tập CPU được phép, trừ khi cấu hình affinity thay đổi hoặc CPU được điều chỉnh theo các điều kiện hệ thống.

Cpuset là controller của cgroups dùng để giới hạn tập CPU và, trên hệ thống NUMA, tập memory node mà các tiến trình trong cgroup có thể sử dụng. Khi Docker áp dụng cpuset cho container, runtime cấu hình cgroup tương ứng để giới hạn phạm vi CPU của các tiến trình thuộc container.

Hai khái niệm liên quan nhưng không đồng nhất:

- **Thread affinity:** tập CPU được phép của một thread cụ thể.
- **Cgroup cpuset:** tập CPU được phép cho toàn bộ nhóm tiến trình trong cgroup.
- **CPU quota:** lượng thời gian CPU tối đa mà cgroup được dùng trong một khoảng thời gian.
- **CPU shares/weight:** trọng số tương đối khi nhiều nhóm cạnh tranh CPU trong cùng phạm vi.

Nếu cgroup chỉ cho phép CPU 2 và 3, thread bên trong container không thể dùng CPU 0 hoặc 1, ngay cả khi affinity riêng của thread yêu cầu một tập rộng hơn. Ngược lại, affinity riêng của thread có thể thu hẹp tập CPU được phép thêm nữa.

## 2. CPU logic, lõi vật lý và NUMA

Trước khi chọn CPU, cần hiểu cách host đánh số và bố trí CPU. Một máy có thể có nhiều socket, mỗi socket có nhiều lõi vật lý và mỗi lõi có một hoặc nhiều CPU logic. Với hệ thống NUMA, bộ nhớ được chia thành các node gắn với một nhóm CPU; truy cập bộ nhớ local node thường có độ trễ thấp hơn truy cập bộ nhớ ở node khác.

Sơ đồ khái quát:

~~~text
Host
├── NUMA node 0
│   ├── CPU 0
│   ├── CPU 1
│   ├── CPU 2
│   └── CPU 3
└── NUMA node 1
    ├── CPU 4
    ├── CPU 5
    ├── CPU 6
    └── CPU 7
~~~

Đây chỉ là ví dụ minh họa. Không thể giả định CPU 0 và CPU 1 luôn là hai lõi vật lý riêng, hoặc CPU 0-3 luôn thuộc NUMA node 0. Thứ tự CPU logic phụ thuộc firmware, kernel và topology của máy.

### 2.1. Xem topology trên Linux

Một số lệnh hữu ích:

~~~bash
lscpu
lscpu -e
~~~

Lệnh lscpu hiển thị socket, core, thread, NUMA node và các đặc tính CPU. Lệnh lscpu -e hiển thị bảng CPU logic, core, socket và node tương ứng.

Có thể xem danh sách CPU online:

~~~bash
cat /sys/devices/system/cpu/online
~~~

Xem quan hệ CPU với NUMA node:

~~~bash
for f in /sys/devices/system/node/node*/cpulist; do
  printf '%s: ' "$f"
  cat "$f"
done
~~~

Đường dẫn và nội dung phụ thuộc kernel, topology và việc hệ thống có NUMA hay không. Trên máy không có nhiều NUMA node, việc gắn cpuset-mems thường không mang lại lợi ích đáng kể.

### 2.2. SMT và CPU sibling

Với SMT, hai CPU logic có thể chia sẻ tài nguyên của cùng một lõi vật lý. Gắn hai workload nặng vào hai logical CPU sibling không tương đương với việc cấp hai lõi vật lý độc lập. Chúng có thể cạnh tranh execution unit, cache và băng thông nội bộ của lõi.

Nếu mục tiêu là giảm tranh chấp giữa workload, hãy kiểm tra topology sibling trước khi chọn CPU. Trên Linux có thể xem:

~~~bash
cat /sys/devices/system/cpu/cpu0/topology/thread_siblings_list
~~~

Danh sách trả về các CPU logic cùng chia sẻ một lõi vật lý với CPU được chỉ định. Không nên xây dựng cấu hình cpuset dựa trên số CPU logic đơn thuần khi yêu cầu thực tế là số lõi vật lý.

## 3. Phân biệt cpuset với quota và shares

Docker cung cấp nhiều cơ chế kiểm soát CPU. Chúng giải quyết các vấn đề khác nhau:

| Cơ chế | Docker option | Tác dụng |
|---|---|---|
| CPU affinity/cpuset | --cpuset-cpus | Giới hạn CPU logic mà container được phép chạy |
| Memory node affinity | --cpuset-mems | Giới hạn NUMA memory node mà container được phép sử dụng |
| CPU quota | --cpus hoặc --cpu-quota/--cpu-period | Giới hạn tổng thời gian CPU trong chu kỳ |
| CPU shares | --cpu-shares | Trọng số tương đối khi các nhóm cạnh tranh CPU |

Ví dụ:

~~~bash
docker run -d \
  --name api \
  --cpuset-cpus="2-3" \
  --cpus="1.5" \
  example/orders-api:1.0
~~~

Container chỉ được chạy trên CPU logic 2 và 3, đồng thời bị giới hạn tổng thời gian CPU tương đương khoảng 1,5 CPU trong dài hạn theo quota. Nó có thể chạy song song trên hai CPU trong một phần chu kỳ, nhưng tổng thời gian bị quota giới hạn.

Nếu chỉ đặt cpuset-cpus=2-3 mà không đặt quota, container có thể sử dụng tối đa các CPU được phép tùy tải và chính sách cạnh tranh. Nếu chỉ đặt quota 1.5 mà không đặt cpuset, scheduler có thể chạy container trên nhiều CPU khác nhau miễn tổng thời gian không vượt quota.

### 3.1. Cpuset không dành riêng CPU độc quyền

Đặt cpuset-cpus=2 không có nghĩa CPU 2 chỉ dành cho container. Tiến trình host và container khác vẫn có thể chạy trên CPU 2 nếu affinity/cgroup của chúng cho phép. Cpuset chỉ giới hạn tập CPU hợp lệ của nhóm được cấu hình.

Nếu cần CPU độc quyền hoặc giảm nhiễu cho workload nhạy độ trễ, phải phối hợp với cấu hình scheduler, CPU isolation, IRQ affinity, housekeeping CPU và chính sách của host. Không suy luận rằng cpuset đơn lẻ tạo ra CPU reservation độc quyền.

### 3.2. Shares không phải tỷ lệ cố định khi CPU rảnh

CPU shares là trọng số tương đối trong cạnh tranh, không phải giới hạn cứng hoặc phân vùng CPU. Khi không có nhóm khác cạnh tranh, container có thể dùng nhiều CPU hơn tỷ lệ shares của nó. Khi có tranh chấp, scheduler dùng trọng số để phân phối thời gian tương đối.

Cpuset lại quyết định nơi workload có thể chạy. Một container có shares cao nhưng cpuset chỉ có một CPU vẫn bị giới hạn vào CPU đó. Một container có cpuset rộng nhưng quota thấp vẫn bị quota giới hạn tổng thời gian.

## 4. Cấu hình cpuset bằng Docker CLI

Tùy chọn --cpuset-cpus nhận danh sách CPU logic hoặc dải CPU. Ví dụ:

~~~bash
# Chỉ dùng CPU logic 2
docker run --rm --cpuset-cpus="2" example/worker:1.0

# Dùng CPU 2 và 3
docker run --rm --cpuset-cpus="2,3" example/worker:1.0

# Dùng các CPU từ 2 đến 5
docker run --rm --cpuset-cpus="2-5" example/worker:1.0

# Kết hợp dải và CPU riêng
docker run --rm --cpuset-cpus="0-2,6" example/worker:1.0
~~~

Danh sách phải nằm trong tập CPU được host cho phép và online. Nếu chỉ định CPU không hợp lệ hoặc không được cgroup cha cho phép, thao tác tạo container có thể thất bại.

### 4.1. Giới hạn NUMA memory node bằng cpuset-mems

Trên máy NUMA, --cpuset-mems có thể giới hạn memory node mà tiến trình được phép cấp phát:

~~~bash
docker run -d \
  --name analytics \
  --cpuset-cpus="0-3" \
  --cpuset-mems="0" \
  example/analytics:1.0
~~~

Ví dụ chọn CPU logic 0-3 và memory node 0. Cần xác nhận các CPU đó thực sự thuộc node 0 và host hỗ trợ NUMA. Nếu CPU và memory node không được chọn phù hợp, ứng dụng có thể truy cập bộ nhớ từ xa hoặc bị giới hạn khả năng cấp phát.

### 4.2. Cập nhật cpuset của container đang chạy

Docker hỗ trợ cập nhật một số giới hạn tài nguyên của container bằng docker update:

~~~bash
docker update --cpuset-cpus="4-5" analytics
~~~

Khả năng cập nhật và điều kiện áp dụng phụ thuộc Docker Engine, kernel và cgroup driver. Trước khi thay đổi trên workload production, xác minh CPU đích đang online và nằm trong cpuset cha. Theo dõi ứng dụng sau cập nhật để phát hiện thay đổi latency hoặc hiệu năng.

Không nên đổi cpuset liên tục như một cách cân bằng tải thủ công nếu chưa đo lường. Việc di chuyển thread giữa CPU có thể làm mất locality của cache và gây dao động latency.

## 5. Cấu hình cpuset trong Docker Compose

Compose service hỗ trợ thuộc tính cpuset để chỉ định CPU logic:

~~~yaml
services:
  api:
    image: example/orders-api:1.0
    cpuset: "2-3"
~~~

Có thể kết hợp với quota:

~~~yaml
services:
  api:
    image: example/orders-api:1.0
    cpuset: "2-5"
    cpus: 2.0
~~~

Trong ví dụ, service được phép chạy trên CPU logic 2-5 và có giới hạn CPU tương đương 2 CPU. Cần phân biệt cpuset là tập CPU hợp lệ và cpus là giới hạn thời gian CPU.

Compose file có thể được dùng trên nhiều máy có topology khác nhau. Nếu máy A có CPU 0-7 còn máy B chỉ có CPU 0-3, cấu hình cpuset 4-5 có thể chạy trên A nhưng thất bại trên B. Không nên dùng cùng một cpuset cứng cho các host không đồng nhất nếu chưa kiểm tra topology.

### 5.1. Chọn cpuset theo môi trường

Có thể duy trì file Compose override hoặc biến cấu hình riêng theo từng nhóm host. Tuy nhiên, cpuset không phải lúc nào cũng là thuộc tính nội suy phù hợp với mọi mô hình triển khai. Nên quản lý cấu hình theo profile phần cứng hoặc template đã kiểm chứng và xác nhận kết quả bằng docker compose config trước khi tạo container.

### 5.2. Kiểm tra Compose đã áp dụng cấu hình

Xem mô hình Compose:

~~~bash
docker compose config
~~~

Sau khi container được tạo, kiểm tra giá trị runtime bằng:

~~~bash
docker inspect -f '{{.HostConfig.CpusetCpus}}' ten-container
docker inspect -f '{{.HostConfig.CpusetMems}}' ten-container
~~~

Inspect cho biết cấu hình Docker đã lưu cho container. Để xác minh kernel thực sự áp dụng giới hạn, cần kiểm tra cgroup của tiến trình và affinity hiệu lực.

## 6. Cpuset trong cgroups v1 và v2

Docker sử dụng cgroups để áp dụng giới hạn tài nguyên. Cách thể hiện cpuset trên filesystem cgroup khác nhau giữa cgroups v1 và v2.

### 6.1. Cgroups v1

Trong cgroups v1, cpuset là một controller riêng. Các file thường gặp:

- cpuset.cpus: danh sách CPU được phép.
- cpuset.mems: danh sách NUMA memory node được phép.
- cpuset.effective_cpus hoặc thông tin tương ứng tùy kernel: tập CPU thực tế được phép sau khi xét ràng buộc cha.

Đường dẫn cgroup cụ thể phụ thuộc systemd, cgroup driver, Docker và mount layout. Có thể dùng findmnt để xem controller được mount ở đâu và đọc /proc/self/cgroup để xác định cgroup của tiến trình.

### 6.2. Cgroups v2

Trong cgroups v2, các controller được hợp nhất trong một hierarchy. Cpuset có các file như:

- cpuset.cpus: tập CPU được yêu cầu cho cgroup.
- cpuset.cpus.effective: tập CPU thực tế được cấp sau khi xét giới hạn của các cgroup cha và CPU online.
- cpuset.mems: tập NUMA memory node được yêu cầu.
- cpuset.mems.effective: tập memory node thực tế có hiệu lực.

Trên cgroup v2, controller phải được bật ở cgroup cha và cgroup phải có cấu hình hợp lệ theo quy tắc kernel. Docker/runtime thường thiết lập những điều kiện này khi tạo container. Không tự ghi trực tiếp vào file cgroup của container đang chạy để thay thế Docker; thay đổi thủ công có thể xung đột với runtime hoặc systemd.

### 6.3. Xác định cgroup version

Trên Linux host:

~~~bash
stat -fc %T /sys/fs/cgroup
~~~

Kết quả thường là cgroup2fs khi dùng cgroups v2. Với cgroups v1, các controller có thể được mount ở những hierarchy riêng. Có thể xem thêm:

~~~bash
cat /proc/self/cgroup
findmnt -t cgroup,cgroup2
~~~

Kết quả phụ thuộc môi trường host và cgroup namespace. Container có thể chỉ nhìn thấy một phần hierarchy hoặc một mount cgroup đã được giới hạn.

## 7. Xác minh CPU được phép của container

Nên xác minh ở nhiều lớp:

1. Docker metadata cho biết cấu hình đã yêu cầu.
2. Cgroup file cho biết cpuset mà kernel áp dụng cho nhóm.
3. Thread affinity cho biết tập CPU cụ thể của tiến trình.
4. Quan sát runtime cho biết workload thực sự chạy trên CPU nào theo thời gian.

### 7.1. Kiểm tra cấu hình Docker

~~~bash
docker inspect -f 'cpuset={{.HostConfig.CpusetCpus}} mems={{.HostConfig.CpusetMems}}' ten-container
~~~

Giá trị rỗng thường có nghĩa không đặt giới hạn cpuset tường minh ở cấu hình container; tiến trình vẫn chịu giới hạn của cgroup cha hoặc affinity khác.

### 7.2. Kiểm tra cgroup từ bên trong container

Trên cgroups v2, nếu cgroup mount và file được hiển thị trong container:

~~~bash
cat /sys/fs/cgroup/cpuset.cpus
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpuset.mems.effective
~~~

Đường dẫn có thể khác nếu cgroup namespace hoặc mount layout khác. Nếu container không thấy file, hãy kiểm tra trên host bằng cách xác định cgroup path của container từ /proc hoặc Docker metadata, rồi đọc file tương ứng trên host.

Không lấy cpuset.cpus đơn lẻ làm bằng chứng cuối cùng. Tập effective phản ánh các ràng buộc từ cgroup cha và trạng thái CPU online.

### 7.3. Kiểm tra affinity của tiến trình

Nếu container có util-linux taskset:

~~~bash
taskset -pc 1
~~~

Lệnh trên hiển thị affinity của PID 1 trong namespace tiến trình hiện tại. Với ứng dụng đa luồng, cần kiểm tra từng thread vì affinity có thể được thay đổi riêng theo thread:

~~~bash
grep Cpus_allowed_list /proc/1/status
~~~

Trên host, có thể xem các thread của tiến trình container và trường Cpus_allowed_list tương ứng trong /proc. Không phải mọi image đều chứa taskset; không nên cài thêm công cụ quản trị vào production image chỉ để kiểm tra nếu có thể dùng host hoặc công cụ quan sát chuyên dụng.

### 7.4. Quan sát CPU thực tế

Các lệnh như top, htop, pidstat hoặc ps có thể giúp quan sát tải CPU. Trong htop, bật hiển thị CPU riêng lẻ để xem workload đang chạy trên CPU logic nào. Kết quả tức thời không đủ để đánh giá locality hoặc mức độ tranh chấp; nên thu thập theo khoảng thời gian và tải đại diện.

## 8. Lợi ích khi gắn ứng dụng vào CPU cụ thể

CPU affinity có thể hữu ích trong một số trường hợp:

- **Giảm dao động vị trí chạy:** thread ít di chuyển giữa các CPU hơn, có thể cải thiện cache locality trong workload phù hợp.
- **NUMA locality:** gắn CPU và memory node tương ứng có thể giảm truy cập bộ nhớ từ xa.
- **Tách workload:** phân chia tập CPU cho nhóm ứng dụng để giảm cạnh tranh giữa các nhóm.
- **Đáp ứng latency:** workload nhạy độ trễ có thể hưởng lợi khi được bố trí trên CPU đã đo và kiểm soát.
- **Benchmark ổn định hơn:** giới hạn tập CPU giúp kiểm soát biến số vị trí chạy trong một số phép đo.
- **Thiết kế real-time hoặc gần real-time:** affinity có thể là một thành phần trong cấu hình scheduler và CPU isolation rộng hơn.

Những lợi ích này không tự động xuất hiện chỉ vì đặt cpuset. Hiệu quả phụ thuộc tải, topology, scheduler, IRQ, SMT, cache, memory locality và các workload khác trên host. Cần benchmark trước và sau trong điều kiện tương đương.

## 9. Rủi ro khi pin vào CPU cụ thể

### 9.1. Giảm khả năng cân bằng tải

Linux scheduler có thể di chuyển thread giữa các CPU để cân bằng tải. Khi cpuset quá hẹp, scheduler có ít lựa chọn hơn. Nếu CPU được chọn đang bận bởi tiến trình khác, container có thể bị chờ dù CPU khác trong host đang rảnh.

Một container bị giới hạn vào CPU 2 không thể tự chuyển sang CPU 3 khi CPU 2 quá tải. Nếu mục tiêu chỉ là giới hạn tổng CPU, quota hoặc shares có thể phù hợp hơn pin cứng.

### 9.2. Cache locality có thể tốt hơn hoặc tệ hơn

Giữ thread trên một CPU có thể tăng khả năng tái sử dụng cache cục bộ. Tuy nhiên, nếu nhiều thread cùng bị ép lên một CPU hoặc các CPU sibling cùng lõi, tranh chấp có thể tăng. Thread cũng có thể cần dữ liệu đang nằm trong cache của CPU khác; pin cứng có thể làm tăng cache miss.

### 9.3. CPU hotplug và thay đổi topology

CPU có thể offline/online do bảo trì, power management hoặc thay đổi cấu hình host. Tập CPU cấu hình có thể không còn hợp lệ hoặc effective cpuset thay đổi. Cần giám sát CPU online và kiểm tra sau reboot hoặc thay đổi phần cứng.

### 9.4. IRQ và kernel housekeeping

CPU chạy workload ứng dụng vẫn có thể xử lý interrupt, softirq và tác vụ kernel. Pin container vào CPU không tự chuyển IRQ ra khỏi CPU đó. Với workload latency-sensitive, cần phối hợp IRQ affinity, RPS/XPS, housekeeping CPU và chính sách kernel theo thiết kế của host.

### 9.5. Tăng độ phức tạp vận hành

Cấu hình cpuset gắn chặt với topology từng máy. Khi chuyển workload sang host khác, nâng cấp instance type hoặc thay đổi số CPU, cấu hình có thể không còn phù hợp. Một cấu hình cpuset duy trì lâu dài cần inventory phần cứng và quy trình cập nhật.

## 10. Chọn CPU theo mục tiêu workload

Không nên bắt đầu bằng việc chọn một số CPU tùy ý. Trước tiên xác định mục tiêu:

| Mục tiêu | Hướng cấu hình nên xem xét |
|---|---|
| Chỉ muốn giới hạn tổng CPU | Dùng --cpus hoặc quota |
| Muốn chia trọng số khi tranh chấp | Dùng CPU shares/weight |
| Muốn workload chỉ chạy trên một nhóm CPU | Dùng cpuset-cpus |
| Muốn gắn với vùng NUMA gần bộ nhớ | Kết hợp cpuset-cpus và cpuset-mems sau khi xem topology |
| Muốn CPU độc quyền, giảm nhiễu | Cần CPU isolation và cấu hình host rộng hơn, không chỉ cpuset |
| Muốn pin từng thread khác nhau | Dùng thread affinity trong ứng dụng hoặc công cụ quản trị, đồng thời tuân thủ cgroup cpuset |

### 10.1. Dành nhóm CPU cho workload

Giả sử host có CPU logic 0-7. Sau khi kiểm tra topology, nhóm vận hành quyết định dành CPU 2-3 cho workload API và CPU 4-5 cho worker batch:

~~~bash
docker run -d --name api --cpuset-cpus="2-3" example/api:1.0
docker run -d --name batch --cpuset-cpus="4-5" example/batch:1.0
~~~

Hai container có tập CPU được phép riêng, nhưng CPU 2-5 không mặc nhiên là độc quyền. Host service hoặc container khác vẫn có thể chạy trên những CPU này nếu không được cấu hình giới hạn tương ứng. Nếu muốn giảm tranh chấp, phải phân bổ cả workload host và IRQ theo chính sách hệ thống.

### 10.2. NUMA-aware placement

Giả sử topology cho thấy CPU 0-3 thuộc NUMA node 0 và CPU 4-7 thuộc node 1. Một workload cần bộ nhớ lớn có thể được cấu hình:

~~~bash
docker run -d \
  --name analytics \
  --cpuset-cpus="4-7" \
  --cpuset-mems="1" \
  example/analytics:1.0
~~~

Mục tiêu là chạy CPU và cấp phát memory gần cùng NUMA node. Tuy nhiên, ứng dụng vẫn có thể có truy cập remote memory qua các cơ chế khác, và memory policy cùng hành vi cấp phát cần được kiểm tra. Không sao chép cấu hình này sang host có topology khác mà chưa xác minh.

## 11. CPU affinity ở cấp ứng dụng

Một ứng dụng có thể tự thiết lập affinity cho thread bằng API hệ điều hành hoặc thư viện. Ví dụ trên Linux, sched_setaffinity cho phép đặt tập CPU cho một thread. Công cụ taskset có thể kiểm tra hoặc thay đổi affinity của process/thread.

Ví dụ kiểm tra PID:

~~~bash
taskset -pc 1234
~~~

Ví dụ đặt process vào CPU 2 và 3:

~~~bash
taskset -pc 2,3 1234
~~~

Thao tác này chỉ có hiệu lực trong tập CPU mà cgroup và các ràng buộc cha cho phép. Nếu cgroup cpuset chỉ cho phép CPU 2, việc đặt affinity process thành 2,3 sẽ không mở rộng quyền chạy sang CPU 3 nếu CPU 3 nằm ngoài tập được phép; kernel áp dụng giao của các giới hạn.

Với ứng dụng đa luồng, affinity có thể được đặt riêng cho từng thread. Pin toàn bộ process và pin từng thread là hai chiến lược khác nhau. Trước khi áp dụng trong code, cần kiểm tra thư viện runtime, thread pool và khả năng thay đổi số thread.

### 11.1. Không pin từng thread một cách tùy tiện

Một thread pool có thể tạo hoặc hủy thread theo tải. Nếu ứng dụng chỉ pin những thread tồn tại lúc khởi động, các thread mới có thể nhận affinity mặc định từ thread cha hoặc từ cgroup, tùy cách tạo. Nếu pin sai, một số thread có thể dồn vào cùng CPU trong khi CPU khác không được dùng.

Nên:

- Đo số thread và mức sử dụng CPU theo workload thực tế.
- Xác định thread quan trọng về latency hoặc throughput.
- Ưu tiên để scheduler tự cân bằng nếu chưa có bằng chứng cần pin.
- Kiểm tra affinity của tất cả thread sau khi ứng dụng ổn định.
- Kiểm tra lại sau khi thay đổi runtime, thread pool hoặc số replica.

## 12. Tương tác với các giới hạn CPU khác

Cpuset có thể kết hợp với quota, shares và memory limits. Cần tránh cấu hình chồng chéo làm workload bị giới hạn quá mức.

Ví dụ:

~~~bash
docker run -d \
  --name worker \
  --cpuset-cpus="2-5" \
  --cpus="2" \
  --memory="2g" \
  --pids-limit=256 \
  example/worker:1.0
~~~

Container chỉ được chạy trên CPU 2-5, có quota tương đương 2 CPU, giới hạn memory 2 GiB và giới hạn số process. Nếu workload cần nhiều thread nhưng quota thấp, nhiều thread có thể cùng cạnh tranh thời gian CPU trong chu kỳ quota.

Theo dõi throttling:

- Cgroups v2: xem cpu.stat, đặc biệt các trường nr_periods, nr_throttled và throttled_usec.
- Cgroups v1: xem cpu.stat trong hierarchy CPU controller và các file quota tương ứng.

Throttling tăng có thể là dấu hiệu quota quá thấp, nhưng cần xem cùng throughput, latency và mức sử dụng CPU. Cpuset quá hẹp có thể làm CPU được chọn luôn bận, trong khi quota vẫn chưa đạt mức mong muốn.

## 13. Chẩn đoán vấn đề hiệu năng do cpuset

Khi một container chạy chậm sau khi pin CPU, kiểm tra theo trình tự:

1. Xác nhận Docker thực sự áp dụng cpuset nào.
2. Xác định CPU logic đó thuộc core, socket và NUMA node nào.
3. Kiểm tra CPU có online và có nằm trong cpuset effective không.
4. Kiểm tra thread affinity thực tế của ứng dụng.
5. Đo mức sử dụng từng CPU và tải từ tiến trình host khác.
6. Kiểm tra quota throttling và shares/weight.
7. Kiểm tra SMT sibling, cache locality và NUMA remote memory.
8. Kiểm tra IRQ/softirq và các tác vụ kernel trên CPU được chọn.
9. So sánh latency, throughput và CPU usage với cấu hình không pin.

Các công cụ như lscpu, taskset, pidstat, mpstat, perf và htop có thể hỗ trợ điều tra. Một số công cụ yêu cầu package hoặc quyền bổ sung; không cấp privileged cho container chỉ để chạy công cụ quan sát. Thường có thể quan sát từ host với quyền quản trị phù hợp.

### 13.1. Triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Container không khởi động với cpuset đã chọn | CPU không tồn tại, offline hoặc ngoài cpuset cha | Kiểm tra CPU online và cgroup hierarchy |
| Container chỉ dùng một CPU dù cpuset có nhiều CPU | Thread affinity hẹp, ứng dụng ít thread hoặc bottleneck khác | Kiểm tra Cpus_allowed_list và mức song song |
| CPU được pin luôn 100% trong khi host còn CPU rảnh | Cpuset quá hẹp hoặc workload khác cùng chạy trên CPU đó | Mở rộng tập CPU hoặc phân bổ lại workload |
| Latency tăng sau khi pin | Cache locality xấu, SMT contention hoặc IRQ trên CPU đó | Đo topology, cache miss và IRQ |
| NUMA memory tăng truy cập remote | CPU và memory node không tương ứng | Kiểm tra cpuset.mems và NUMA placement |
| Throttling dù nhiều CPU trong cpuset | CPU quota thấp hơn nhu cầu | Kiểm tra cpu.stat và quota |
| Hiệu năng thay đổi sau reboot | CPU numbering hoặc topology/online state thay đổi | Kiểm tra lscpu và effective cpuset |

## 14. Quy trình áp dụng cpuset có kiểm soát

1. Đo baseline của ứng dụng khi không pin CPU.
2. Xác định mục tiêu: locality, phân vùng workload, NUMA hay latency.
3. Kiểm tra topology bằng lscpu và sysfs.
4. Kiểm tra CPU online, cpuset cha và controller cgroup.
5. Chọn tập CPU đủ rộng cho mức song song của ứng dụng.
6. Nếu dùng NUMA, chọn memory node tương ứng và đo truy cập bộ nhớ.
7. Cấu hình --cpuset-cpus hoặc thuộc tính cpuset trong Compose.
8. Kết hợp quota/shares chỉ khi có yêu cầu giới hạn hoặc chia trọng số.
9. Xác minh bằng docker inspect, cgroup effective cpuset và thread affinity.
10. Benchmark dưới tải đại diện, so sánh latency, throughput, throttling và CPU utilization.
11. Kiểm tra host workload, IRQ và container khác có cùng sử dụng CPU hay không.
12. Ghi lại cấu hình theo nhóm phần cứng và kiểm tra lại sau thay đổi host.

## 15. Checklist trước khi phát hành

- Đã xác định mục tiêu của CPU affinity.
- Đã phân biệt cpuset với quota và CPU shares.
- Đã kiểm tra CPU logic, core, socket, SMT sibling và NUMA topology.
- CPU được chọn đang online và nằm trong giới hạn cgroup cha.
- Tập CPU đủ rộng cho số thread và mức song song của ứng dụng.
- Đã xem xét workload host, container khác và IRQ trên CPU được chọn.
- Nếu dùng NUMA, CPU và memory node được chọn theo topology thực tế.
- Đã xác minh cấu hình Docker và effective cpuset của kernel.
- Đã kiểm tra affinity ở cấp thread nếu ứng dụng tự pin.
- Đã benchmark trước/sau dưới tải tương đương.
- Đã kiểm tra CPU throttling, latency, throughput và mức sử dụng từng CPU.
- Có quy trình cập nhật khi topology hoặc số CPU host thay đổi.

## 16. Nguyên tắc kết luận

CPU affinity giới hạn nơi thread được phép chạy; cpuset áp dụng giới hạn đó cho một nhóm tiến trình trong cgroup. Docker cung cấp --cpuset-cpus và --cpuset-mems để cấu hình tập CPU logic và NUMA memory node cho container. Đây là công cụ kiểm soát placement, khác với quota giới hạn thời gian CPU và shares điều chỉnh trọng số khi tranh chấp.

Pin CPU có thể cải thiện locality hoặc giảm nhiễu trong workload phù hợp, nhưng cũng làm giảm khả năng cân bằng tải và gắn cấu hình với topology cụ thể của host. Cpuset không dành riêng CPU độc quyền, không tự di chuyển IRQ và không bảo đảm hiệu năng tốt hơn. Hãy kiểm tra topology, chọn tập CPU có lý do, xác minh cgroup effective state và benchmark trước khi đưa cấu hình vào production.
