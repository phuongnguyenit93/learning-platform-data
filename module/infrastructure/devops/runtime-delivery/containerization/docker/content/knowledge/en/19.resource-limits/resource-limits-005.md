# Phân biệt trọng số chia sẻ CPU với giới hạn cứng

## 1. Vấn đề: vì sao container có `--cpu-shares=512` vẫn dùng gần 100% một CPU?

Docker cho phép đặt giới hạn và trọng số sử dụng CPU để một container không làm ảnh hưởng quá mức đến workload khác. Tuy nhiên, **trọng số chia sẻ CPU** và **giới hạn CPU theo quota** giải quyết hai bài toán khác nhau.

Giả sử một host có bốn logical CPUs, chạy hai container thực hiện phép tính liên tục. Nếu một container được cấu hình:

```bash
docker run -d --name cpu-worker-demo \
  --cpu-shares 512 \
  alpine:3.20 sh -c 'while :; do :; done'
```

thì `512` **không có nghĩa được dùng tối đa 50% CPU** và càng không phải mức 512 MHz. Đây là một **trọng số tương đối** mà bộ lập lịch CPU xem xét khi các workload tranh chấp tài nguyên phù hợp trong cùng hệ thống cgroup.

Nếu có CPU rảnh, container đặt trọng số thấp vẫn có thể dùng hết một logical CPU cho vòng lặp một luồng. Ngược lại, nếu hai nhóm tác vụ cùng tranh một CPU và có trọng số khác nhau, hệ điều hành có xu hướng cấp cho chúng **tỷ phần CPU khác nhau** trong điều kiện đo tương đối ổn định.

Trong khi đó:

```bash
docker run -d --name cpu-capped-demo \
  --cpus 0.5 \
  alpine:3.20 sh -c 'while :; do :; done'
```

thiết lập **ngân sách thời gian CPU trung bình tương đương 0,5 logical CPU** theo cơ chế quota/period của kernel, bất kể các CPU khác đang rảnh hay không. Nếu workload liên tục đòi thêm thời gian CPU vượt quota, cgroup có thể bị **throttling** — tạm ngừng được chạy cho đến chu kỳ cấp quota tiếp theo.

Hai lệnh trên chỉ minh họa cấu hình. Chúng tạo workload bận CPU liên tục và chỉ nên chạy ở môi trường lab có quyền sử dụng tài nguyên; phần thực hành sau có hướng dẫn kiểm tra tên và dọn container.

### 1.1. Sơ đồ tư duy

```mermaid
flowchart TD
    A["Container muốn dùng CPU"] --> B{"Dùng cơ chế nào?"}
    B -->|"--cpu-shares"| C["Trọng số tương đối"]
    C --> D{"Có tranh chấp CPU?"}
    D -->|"Không"| E["Có thể dùng tài nguyên CPU rảnh"]
    D -->|"Có"| F["Scheduler phân chia theo trọng số và hierarchy"]
    B -->|"--cpus / quota + period"| G["Ngân sách thời gian CPU theo chu kỳ"]
    G --> H{"Đã dùng hết ngân sách?"}
    H -->|"Chưa"| I["Được chạy khi scheduler cho phép"]
    H -->|"Rồi"| J["Bị throttling đến khi được cấp quota mới"]
```

**Thông điệp chính:** `--cpu-shares` là *ưu tiên/tỷ trọng khi chia sẻ tài nguyên bị tranh chấp*, không phải hạn mức cứng. `--cpus` hoặc `--cpu-quota` kết hợp `--cpu-period` tạo *giới hạn sử dụng CPU theo thời gian*, không phải cam kết ứng dụng luôn được CPU tương ứng.

## 2. Bốn nhóm cơ chế CPU dễ bị nhầm

| Cấu hình Docker | Tác dụng chính | Có đặt trần CPU khi hệ thống còn rảnh? | Khi thường dùng |
|---|---|---|---|
| `--cpu-shares N` | Điều chỉnh **trọng số tương đối** của CPU scheduling | **Không**, nếu chỉ cấu hình shares | Ưu tiên workload này hơn workload khác khi tranh chấp CPU |
| `--cpus X` | Đặt **quota băng thông CPU** tương đương X logical CPUs trong một khoảng thời gian | **Có**, theo trung bình trong chu kỳ | Bảo vệ host khỏi một container sử dụng quá nhiều thời gian CPU |
| `--cpu-period` + `--cpu-quota` | Điều chỉnh trực tiếp **chu kỳ** và **quota** của CPU bandwidth controller | **Có**, khi quota hữu hạn | Trường hợp cần kiểm soát chu kỳ/quota tường minh |
| `--cpuset-cpus` | Chỉ định **những logical CPUs được phép chạy** | Giới hạn vị trí CPU, **không phải quota thời gian** | Ràng buộc CPU placement, locality hoặc thí nghiệm cạnh tranh |

Ngoài ra còn có giới hạn tài nguyên khác như `--memory`, `--pids-limit` và lựa chọn I/O. Những cơ chế này không tự thay thế CPU quota; một container có CPU thấp có thể đang đợi I/O, bị memory pressure hoặc bị throttling — cần quan sát trước khi kết luận.

### 2.1. Phân biệt “quyền được tranh CPU” với “băng thông CPU tối đa”

Hình dung một tài nguyên CPU như đường có giới hạn lưu lượng:

- **Shares/weight** giống quy tắc chia ưu tiên giữa các xe **cùng cần đi qua điểm nghẽn**. Nếu đường vắng, xe được trọng số thấp vẫn đi được.
- **Quota** giống ngân sách cho phép dùng đường trong mỗi chu kỳ; khi dùng hết, phải đợi lần cấp tiếp theo dù mặt đường có thể còn trống.
- **Cpuset** giống quy định chỉ được dùng **những làn đường cụ thể**; không tự bảo đảm tỷ lệ sử dụng của làn đó.

Đây chỉ là phép tương tự. Scheduler thực tế còn chịu ảnh hưởng của tiến trình, thread, CPU topology, cgroup hierarchy, kernel configuration, power management và tải từ các ứng dụng host.

## 3. `--cpu-shares`: trọng số tương đối, không phải phần trăm cố định

Docker CLI có tùy chọn:

```text
docker run --cpu-shares N IMAGE
```

Với mô hình sử dụng thông thường, giá trị mặc định quy ước của `cpu-shares` là **1024** trong giao diện Docker/cgroups v1; giá trị khác thể hiện trọng số cao hoặc thấp hơn. Tại cgroups v2, kernel dùng thuộc tính **`cpu.weight`** với thang giá trị khác, và Docker/runtime chuyển đổi cấu hình sang cơ chế kernel phù hợp. **Không so sánh trực tiếp số `cpu.weight` với số `cpu.shares` như cùng đơn vị.**

Ví dụ hai container cùng thực sự cạnh tranh một logical CPU:

```bash
docker run --cpu-shares 512  ...  # Workload A
docker run --cpu-shares 1024 ...  # Workload B
```

Nếu chúng ở các nhóm cgroup tương đương, có cùng cơ hội sử dụng CPU, đều luôn sẵn sàng chạy và không bị quota khác bó lại, kỳ vọng gần đúng là:

```text
A : B ≈ 512 : 1024 = 1 : 2

Khi một CPU được cả A và B tranh chấp:
  A có thể nhận khoảng 1/3 thời gian CPU
  B có thể nhận khoảng 2/3 thời gian CPU
```

**Đây là mô hình trực giác, không phải SLA 33,3%/66,7%.** Tỷ phần quan sát phụ thuộc tải, số process/thread, CPU affinity, cgroup hierarchy và bản đồ scheduling thực tế. Nếu B không có việc cần làm, A có thể dùng phần tài nguyên đang rảnh; `--cpu-shares 512` không tự chặn A ở 1/3 CPU.

### 3.1. Chỉ có tác dụng trong điều kiện tranh chấp phù hợp

Trên host nhiều cores, hai container mỗi container chạy **một busy loop** có thể được scheduler đặt trên **hai core khác nhau**. Khi ấy cả hai có thể gần như chiếm một core riêng và bạn **không nhìn thấy tỷ lệ 1:2**.

Để kiểm chứng shares, cần buộc cả hai workload thật sự **tranh cùng một tập CPU** (trong lab có thể dùng `--cpuset-cpus`) hoặc tạo đủ tải CPU thực. Không được nhìn một lần `docker stats` trên host còn nhiều core rảnh rồi kết luận shares không hoạt động.

### 3.2. Trọng số không đảm bảo CPU tối thiểu

`--cpu-shares 2048` không có nghĩa container chắc chắn được ít nhất hai core, hay luôn được chạy trước mọi tiến trình trên host. Khi CPU đang bị chiếm dụng, cgroup cha có quota, host có các tiến trình khác, hoặc container tự chờ I/O, phân bổ thực có thể thấp hơn kỳ vọng.

Các mức trọng số còn chịu ảnh hưởng **phân cấp cgroup**. Ví dụ workload thuộc hai nhánh cgroup có cha khác nhau sẽ chịu sự phân chia tài nguyên giữa các nhóm cha trước khi áp dụng trọng số giữa các nhóm con. Cộng tất cả các `cpu-shares` ở mọi container trên host và chia tỷ lệ thẳng là một cách hiểu quá đơn giản.

## 4. `--cpus`: hạn mức sử dụng CPU theo quota/period

`--cpus` là cách diễn đạt thân thiện hơn để đặt **CPU bandwidth limit**:

```bash
# Mỗi container bên dưới là ví dụ độc lập.
docker run --cpus 0.5 IMAGE
docker run --cpus 1.0 IMAGE
docker run --cpus 1.5 IMAGE
docker run --cpus 2.0 IMAGE
```

Khi cơ chế quota hoạt động, `--cpus 1.5` nghĩa là container có ngân sách tính toán tương đương **1,5 logical CPUs theo trung bình của chu kỳ quota**, không phải CPU vật lý được dành riêng, và cũng không có nghĩa container chỉ được chạy đúng trên 1,5 core.

Đơn vị ở đây là **thời gian xử lý CPU cộng dồn trên các logical CPUs**. Trong một khoảng ngắn, nhiều thread có thể chạy song song trên nhiều core và tiêu hết quota sớm; sau đó cgroup bị throttling cho đến khi chu kỳ mới bắt đầu.

### 4.1. Ví dụ tính quota

Với chu kỳ điển hình `100000` microseconds (**100 ms**):

\[
\text{quota CPU (µs)}=\text{số CPU mong muốn}\times\text{period (µs)}
\]

| `--cpus` | Period giả định | Quota tương ứng | Diễn giải trung bình |
|---|---:|---:|---|
| `0.25` | 100.000 µs | 25.000 µs | Tối đa khoảng 25% một logical CPU theo chu kỳ |
| `0.5` | 100.000 µs | 50.000 µs | Tối đa khoảng 50% một logical CPU theo chu kỳ |
| `1.0` | 100.000 µs | 100.000 µs | Tổng băng thông khoảng một logical CPU |
| `1.5` | 100.000 µs | 150.000 µs | Tổng băng thông khoảng 1,5 logical CPUs |
| `2.0` | 100.000 µs | 200.000 µs | Tổng băng thông khoảng hai logical CPUs |

Ví dụ với `--cpus 1.5`: một tiến trình chỉ chạy một thread có thể không dùng hết băng thông 1,5 CPU; một ứng dụng nhiều thread có thể đồng thời sử dụng hai logical CPUs trong một phần chu kỳ rồi bị tạm dừng khi hết ngân sách. Vì thế “giới hạn 1,5 CPU” là giới hạn **CPU time**, không phải ràng buộc cố định vào 1,5 lõi vật lý.

### 4.2. Hạn mức không phải tài nguyên bảo đảm

Một container có `--cpus 2` **không được cam kết** sẽ luôn có hai cores rảnh để dùng. Nếu host quá tải, workload đang bị block, scheduler ưu tiên các nhóm khác hoặc container cũng có shares thấp, mức CPU thực tế có thể thấp hơn giới hạn.

Ngược lại, một container với `--cpus 0.5` thường không thể dùng CPU bền vững vượt mức băng thông quota đã cấp, ngay cả khi host còn CPU rảnh. Đó là khác biệt căn bản so với shares.

### 4.3. CPU throttling và độ trễ

Khi container có quá nhiều runnable threads và sử dụng hết quota trong một chu kỳ, kernel có thể **throttle** cgroup. Hệ quả có thể bao gồm:

- Độ trễ phản hồi API tăng, đặc biệt là latency p95/p99.
- Worker/queue mất thời gian xử lý dù host vẫn còn cores rảnh.
- GC, background tasks hoặc ứng dụng nhiều thread bị ngắt quãng.
- Health checks có thể chậm hoặc thất bại nếu quota quá thấp so với tải.

**Không phải cứ CPU% thấp là container bị throttling.** CPU% thấp còn có thể do chờ network, disk, database, lock hoặc ứng dụng không tạo đủ runnable work. Cần xem `cpu.stat`, latency, throughput và tải thực tế.

## 5. `--cpu-period` và `--cpu-quota`: diễn đạt tường minh ngân sách

Docker còn cung cấp:

```text
--cpu-period MICROSECONDS
--cpu-quota MICROSECONDS
```

Ví dụ:

```bash
# Ví dụ tương đương giới hạn 1.5 logical CPUs với period 100 ms.
docker run --cpu-period 100000 --cpu-quota 150000 IMAGE
```

`--cpu-period` là khoảng thời gian cấp ngân sách; `--cpu-quota` là **tổng CPU time được phép dùng trong khoảng đó**. Với cgroups v1, kernel dùng các trường thường gặp là `cpu.cfs_period_us` và `cpu.cfs_quota_us`. Với cgroups v2, cơ chế tương ứng xuất hiện ở `cpu.max`.

Khi chỉ cần mức 0,5; 1; 2 CPUs theo trung bình, `--cpus` dễ đọc và khó nhầm đơn vị hơn. Chỉ chỉnh quota/period trực tiếp khi bạn biết mục tiêu latency, burst behavior, giới hạn hỗ trợ của kernel và khả năng tương thích của môi trường.

### 5.1. So sánh hai chu kỳ cho cùng quota trung bình

```text
Ví dụ A: period=100000 µs, quota=50000 µs
Ví dụ B: period=200000 µs, quota=100000 µs

Cả hai đều có quota/period = 0,5 CPU trung bình.
```

Tuy cùng tỷ lệ, cách phân bố thời gian và **độ dài chờ khi quota cạn** có thể khác. Một số workload nhạy độ trễ chịu ảnh hưởng bởi chu kỳ; đổi period không phải biện pháp tối ưu chung cho mọi ứng dụng.

Không kết hợp các flag cấu hình quota mang ý nghĩa trùng lặp một cách tùy tiện trong cùng lệnh rồi giả định mọi Docker Engine sẽ ưu tiên chúng theo cách giống nhau. Chọn một cách khai báo rõ ràng và kiểm tra cấu hình thực qua `docker inspect`.

## 6. `--cpuset-cpus`: giới hạn nơi được chạy, không phải trọng số hay quota

`--cpuset-cpus` quy định **những logical CPU indices** mà tiến trình container được phép sử dụng.

```bash
# Ví dụ: container chỉ được chạy trên logical CPUs 0 và 1 (nếu khả dụng).
docker run --cpuset-cpus 0-1 IMAGE

# Ví dụ: container chỉ được chạy trên CPU 0.
docker run --cpuset-cpus 0 IMAGE
```

Khác biệt:

- Với `--cpuset-cpus=0-1`, các thread được đặt trên CPU 0/1, nhưng có thể dùng hết tài nguyên hai cores đó khi không có quota khác.
- Với `--cpus=1`, container có ngân sách tổng tương đương một CPU, nhưng khi không bị giới hạn cpuset, các thread có thể được scheduler đặt trên nhiều logical CPUs.
- Với `--cpu-shares=512`, vị trí CPU không bị giới hạn chỉ vì đặt shares.

**CPU 0 không luôn được phép** trong mọi môi trường: host nested containers, CI runner, cgroup cha hoặc CPU affinity có thể chỉ cung cấp subset CPUs. Trước khi áp dụng cpuset, phải xác minh danh sách CPU index thực sự khả dụng ở Docker Engine đích.

### 6.1. Khi kết hợp cpuset, shares và quota

Ba thiết lập có thể cùng tồn tại:

```bash
docker run --cpuset-cpus 0-1 \
  --cpu-shares 512 \
  --cpus 1.0 \
  IMAGE
```

Ý nghĩa là: workload được phép chạy trên logical CPUs 0 và 1, có trọng số chia sẻ `512` khi tranh chấp ở phạm vi liên quan, và có quota tổng băng thông khoảng một CPU. Không nên hiểu tổ hợp này là “bảo đảm nửa CPU trên mỗi core”; scheduler và kernel áp dụng những cơ chế khác nhau.

## 7. Thực hành A: nhìn thấy shares chỉ khi có tranh chấp

Thí nghiệm này dùng image `alpine:3.20`, không viết Dockerfile và không cần gói bổ sung. Các vòng lặp dưới đây **tiêu thụ CPU liên tục**; chỉ thực hiện trên máy lab hoặc môi trường đã được cấp phép, không thực hiện trên host production.

Điều kiện:

1. Docker Engine đang hoạt động và hỗ trợ CPU cgroups.
2. Đã xác minh host/VM có ít nhất một logical CPU index mà bạn được phép đưa vào cpuset.
3. Các tên container `lab-cpu-low`, `lab-cpu-high` và `lab-cpu-hard` chưa được dịch vụ khác dùng.
4. Bạn có thể dừng và xóa chính các container lab này sau khi quan sát.

### 7.1. Bước 1 — Kiểm tra Docker context và CPU được phép

```bash
docker context show
docker info --format 'Engine={{.Name}} CPUs={{.NCPU}}'

# Trên Linux, nội dung sau cho biết danh sách CPU mà tiến trình
# trong container được kernel cho phép nhìn thấy.
docker run --rm alpine:3.20 \
  sh -c 'grep Cpus_allowed_list /proc/self/status'

# Kiểm tra tên trước khi tạo container.
docker ps -a --filter name=lab-cpu-
```

Chọn một index CPU nằm trong danh sách được phép. Ví dụ dưới đây dùng **CPU 0 chỉ để minh họa**. Nếu CPU 0 không khả dụng, thay bằng một index khác thực sự được phép trong môi trường Docker Engine của bạn. Nếu Docker daemon/rootless mode từ chối cpuset, không ép cấu hình host; xem phần giới hạn môi trường và bỏ qua thí nghiệm pin CPU.

### 7.2. Bước 2 — Chạy hai workload cùng tranh một logical CPU

```bash
# Dùng CPU 0 nếu index này được phép trên Engine đang chọn.
# Hai container chỉ dùng chung đúng một CPU để tạo tranh chấp có chủ ý.
docker run -d --name lab-cpu-low \
  --label lesson=cpu-shares-lab \
  --cpuset-cpus 0 \
  --cpu-shares 512 \
  alpine:3.20 sh -c 'while :; do :; done'

docker run -d --name lab-cpu-high \
  --label lesson=cpu-shares-lab \
  --cpuset-cpus 0 \
  --cpu-shares 1024 \
  alpine:3.20 sh -c 'while :; do :; done'
```

Cả hai lệnh cố ý tạo process CPU-bound, chạy trên cùng CPU logic và **không thêm `--cpus`**. Vì vậy không có trần CPU bandwidth do lệnh này khai báo; phân bổ khi tranh chấp được ảnh hưởng bởi trọng số shares và những điều kiện scheduling khác.

Quan sát trong một khoảng thời gian đủ dài:

```bash
docker stats lab-cpu-low lab-cpu-high

# Khi muốn lấy một ảnh chụp thay vì giao diện cập nhật liên tục:
docker stats --no-stream lab-cpu-low lab-cpu-high
```

Kỳ vọng định tính: `lab-cpu-high` có xu hướng nhận **nhiều CPU time hơn** `lab-cpu-low`, có thể quanh tỷ lệ 2:1 trong thí nghiệm tương đối sạch. Tỷ lệ thực tế **không bắt buộc chính xác**. Quá tải host, frequency scaling, giới hạn cgroup cha, CPU hotplug và scheduler có thể làm lệch phép đo.

### 7.3. Bước 3 — Tại sao không thể suy luận shares là cap?

Hãy chỉ **dừng và xóa container lab `lab-cpu-high`** sau khi đã quan sát:

```bash
docker stop lab-cpu-high
docker rm lab-cpu-high

docker stats --no-stream lab-cpu-low
```

Nếu CPU 0 rảnh và `lab-cpu-low` vẫn chạy busy loop, nó **có thể sử dụng gần toàn bộ CPU đó** dù chỉ được đặt `--cpu-shares 512`. Không có “trần 50%” từ shares.

Đây là kết quả quan trọng nhất của thí nghiệm: **cùng một cấu hình shares**, nhưng CPU% thay đổi theo **mức tranh chấp CPU**, không phải theo phép chia `512/1024` với một giá trị mặc định cố định.

### 7.4. Bước 4 — Đọc cấu hình bằng `docker inspect`

```bash
docker inspect lab-cpu-low \
  --format 'Shares={{.HostConfig.CpuShares}} Cpuset={{.HostConfig.CpusetCpus}}'

docker ps --filter label=lesson=cpu-shares-lab
```

`docker inspect` cho biết cấu hình Docker nhận; nó không chứng minh scheduler đã phân chia đúng tỷ lệ trong mọi mili-giây. Cần kết hợp với `docker stats` hoặc số liệu cgroup để quan sát thực tế.

## 8. Thực hành B: giới hạn cứng bằng `--cpus`

Sau khi kết thúc thí nghiệm shares, thử một workload **có quota**:

```bash
docker run -d --name lab-cpu-hard \
  --label lesson=cpu-shares-lab \
  --cpus 0.5 \
  alpine:3.20 sh -c 'while :; do :; done'
```

Quan sát:

```bash
docker stats --no-stream lab-cpu-hard

docker inspect lab-cpu-hard \
  --format 'NanoCpus={{.HostConfig.NanoCpus}} Quota={{.HostConfig.CpuQuota}} Period={{.HostConfig.CpuPeriod}}'
```

Với vòng lặp CPU-bound liên tục và quota được kernel áp dụng, Docker stats thường thể hiện CPU% **xấp xỉ 50% của một logical CPU** theo quy ước báo cáo CPU% của Docker, thay vì tăng tới mức một CPU đầy đủ khi host còn rảnh.

Giá trị `NanoCpus` có thể thể hiện mức yêu cầu `--cpus` trong API Docker, còn `CpuQuota` và `CpuPeriod` có thể không cùng hiển thị đầy đủ khi bạn khai báo qua `--cpus`. **Không suy luận quota không hoạt động chỉ vì một trường inspect bằng 0**; hãy đọc cấu hình tương ứng và cgroup của tiến trình thực.

### 8.1. Chỉ số CPU% của `docker stats`

Trên Docker Engine Linux, `docker stats` có thể hiển thị **hơn 100% CPU** cho workload nhiều thread chạy song song trên nhiều logical CPUs. Trong cách biểu diễn thường gặp:

```text
Khoảng 100% CPU  ≈ tổng mức sử dụng tương đương 1 logical CPU
Khoảng 200% CPU  ≈ tổng mức sử dụng tương đương 2 logical CPUs
Khoảng 50% CPU   ≈ tổng mức sử dụng tương đương 0,5 logical CPU
```

Giá trị là **đo sử dụng trong khoảng lấy mẫu**, không phải field giới hạn được Docker cấu hình. Kết quả còn tùy phiên bản Engine, hệ điều hành, trạng thái workload và cách công cụ thu thập dữ liệu. Khi container chưa tạo đủ CPU demand, CPU% thấp không chứng minh cgroup cap nghiêm ngặt.

### 8.2. Đọc throttling từ cgroups

Trên hệ thống **cgroups v2** hỗ trợ đường dẫn thông dụng:

```bash
docker exec lab-cpu-hard sh -c \
  'echo "cpu.max:"; cat /sys/fs/cgroup/cpu.max; echo "cpu.stat:"; cat /sys/fs/cgroup/cpu.stat'
```

Với `--cpus=0.5` và chu kỳ mặc định thường gặp 100 ms, `cpu.max` có thể hiển thị gần dạng:

```text
50000 100000
```

Nghĩa là quota 50.000 microseconds mỗi chu kỳ 100.000 microseconds. Một cgroup **không có quota hữu hạn** có thể hiển thị `max 100000` trong `cpu.max`.

`cpu.stat` trên cgroups v2 thường chứa các chỉ số như `usage_usec`, `nr_periods`, `nr_throttled` và `throttled_usec` khi CPU bandwidth controller cung cấp. Quan sát **mức tăng** của `nr_throttled` và `throttled_usec` trong lúc workload đang chạy sẽ hữu ích hơn chỉ nhìn một giá trị đơn lẻ.

Trên **cgroups v1**, đường dẫn/trường tương ứng có thể là:

```text
/sys/fs/cgroup/cpu/cpu.cfs_quota_us
/sys/fs/cgroup/cpu/cpu.cfs_period_us
/sys/fs/cgroup/cpu/cpu.stat
```

Không nên giả định các file v1 nằm ở cùng đường dẫn trên mọi image, distro hay cgroup mount layout. Nếu `cpu.max` không tồn tại, hãy kiểm tra Engine đang dùng cgroups v1 hay v2 và đường mount tương ứng.

### 8.3. Dọn chính các container lab

Sau khi đo xong:

```bash
# Xác minh trước khi dọn, chỉ chọn container được tạo trong bài này.
docker ps -a --filter label=lesson=cpu-shares-lab

docker stop lab-cpu-low lab-cpu-hard
docker rm lab-cpu-low lab-cpu-hard
```

`lab-cpu-high` đã bị xóa ở bước 7.3. Nếu bỏ qua bước đó và container vẫn còn, kiểm tra trạng thái rồi dừng/xóa **đúng container lab**; không dùng `docker container prune` hoặc `docker system prune` để dọn hàng loạt trên máy đang phục vụ ứng dụng khác.

Những ví dụ tạo workload CPU bận trên hệ thống không được cấp phép có thể ảnh hưởng dịch vụ khác. Khi chạy trong CI/shared host, giới hạn thời gian thực hành và dùng một môi trường dành riêng.

## 9. Tìm hiểu cgroups v1/v2 mà không nhầm hệ thống đo

Docker sử dụng cơ chế quản lý tài nguyên của Linux, thường gọi là **control groups (cgroups)**. Docker CLI cung cấp giao diện khai báo; container runtime và kernel áp dụng chính sách tương ứng.

| Ý định | cgroups v1 thường gặp | cgroups v2 thường gặp |
|---|---|---|
| Trọng số CPU | `cpu.shares` | `cpu.weight` |
| CPU bandwidth quota/period | `cpu.cfs_quota_us` và `cpu.cfs_period_us` | `cpu.max` |
| Throttling thống kê | `cpu.stat` | `cpu.stat` |
| CPU placement | Cpuset controller | Cpuset controller với thuộc tính hiệu lực theo hierarchy |

Các cơ chế cgroups này hoạt động trong **hierarchy**, chịu ảnh hưởng của cấu hình cgroup cha. Trên host có systemd, container có thể là một scope thuộc các slice; trên rootless Docker, quyền điều khiển cgroups còn phụ thuộc user manager và delegated controllers.

### 9.1. Docker Desktop và remote Engine

Trên Docker Desktop macOS/Windows, Linux containers được thực thi trong môi trường Linux/VM mà Desktop quản lý. Cấu hình CPU của Docker Engine chịu ảnh hưởng cả:

- Số logical CPUs/tài nguyên mà VM được cấp.
- Quota/shares/cpuset của từng container.
- Tải từ các container khác và tải của host vật lý.
- Backend ảo hóa, chính sách tài nguyên và các giới hạn của Docker Desktop.

`--cpus=2` **không tạo thêm hai CPUs cho VM** khi môi trường Linux chỉ được cấp tổng cộng một CPU. Tương tự, nếu Docker CLI trỏ tới daemon remote, việc đo tài nguyên phải dựa trên **host remote**, không phải cấu hình CPU của laptop.

Để kiểm tra:

```bash
docker context show
docker info --format 'Name={{.Name}} NCPU={{.NCPU}}'
docker info --format 'CgroupVersion={{.CgroupVersion}}'
```

Kết quả `CgroupVersion` và khả năng CPU controller có thể phụ thuộc phiên bản Engine, quyền rootless và kernel. Khi Docker báo một option không được hỗ trợ, phải kiểm tra nền tảng thực chứ không tự kết luận mọi Docker Engine có cùng hành vi.

## 10. Cấu hình trong Docker Compose

Với Compose hiện đại, có thể khai báo:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    cpu_shares: 512
    cpus: 0.75
```

Trong ví dụ:

- `cpu_shares: 512` quy định trọng số CPU tương đối.
- `cpus: 0.75` đặt quota trung bình khoảng 0,75 logical CPU.
- `sleep 3600` giữ container tồn tại mà **không tạo tải CPU đáng kể**, để quan sát cấu hình. Nó không chứng minh quota/throttling nếu không có workload CPU-bound.

Kiểm tra từ thư mục có `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps

# Thay TEN_CONTAINER bằng tên container thực lấy từ compose ps.
docker inspect TEN_CONTAINER \
  --format 'Shares={{.HostConfig.CpuShares}} NanoCpus={{.HostConfig.NanoCpus}}'

docker compose down
```

Compose cũng có các trường tương ứng như `cpu_quota`, `cpu_period`, `cpuset` trong những phiên bản/triển khai hỗ trợ. Khi dùng cả `cpus` ở cấp service và `deploy.resources.limits.cpus`, yêu cầu của Compose specification là các giá trị liên quan phải **nhất quán**; đừng tạo hai mức quota mâu thuẫn rồi đoán trường nào sẽ thắng.

`deploy.resources` còn gắn với semantics của môi trường triển khai/orchestrator. Hành vi giữa `docker compose up`, Swarm và các công cụ chuyển đổi Compose không nên được giả định hoàn toàn giống nhau. Luôn kiểm tra `docker compose config` và cấu hình container thực bằng `docker inspect`.

**Trong production:** quota phải dựa trên tải thực, không lấy bừa giá trị lab. Container chạy `sleep` có CPU usage thấp vì không có việc để làm, không phải vì shares hoặc quota đã đạt tối ưu.

## 11. Chọn shares, quota hay cpuset theo mục tiêu vận hành

| Yêu cầu | Thiết lập nên cân nhắc | Lý do |
|---|---|---|
| Một background worker được ưu tiên thấp khi CPU bận, nhưng tận dụng CPU rảnh | **Shares/weight thấp** | Điều chỉnh tỷ trọng khi tranh chấp mà không đặt trần cứng |
| API/worker không được tiêu thụ quá 0,5 CPU trung bình | **`--cpus=0.5`** | Đặt CPU bandwidth quota |
| Muốn giới hạn tài nguyên nhiều worker trên một host | **Quota + capacity planning** | Tránh tổng thời gian CPU sử dụng vượt thiết kế |
| Hai service cùng cần CPU và có độ ưu tiên khác nhau khi host bận | **Trọng số tương đối**; có thể kết hợp quota | Chia tỷ lệ khi tranh chấp và giới hạn mức tối đa riêng |
| Benchmark cần các workload thực sự tranh cùng một CPU | **Cpuset** trên CPU index hợp lệ, kết hợp shares | Tránh scheduler tách workload ra cores rảnh |
| Workload cần CPU affinity/locality vì yêu cầu đặc biệt | **Cpuset** sau khi đo kiến trúc máy | Hạn chế CPU placement, không phải CPU reservation |
| Ứng dụng nhạy latency, quota gây throttling | Đánh giá quota, scale/concurrency và latency | Không tăng quota chỉ vì thấy CPU% cao |
| Cần dành bảo đảm tài nguyên dưới orchestrator | Dùng scheduling/reservation cơ chế của nền tảng đó | Docker CPU shares không phải bảo đảm CPU tối thiểu |

### 11.1. Có nên đặt cả `--cpu-shares` và `--cpus`?

Có thể, khi yêu cầu thực sự cần cả **trần** và **chính sách chia sẻ**. Nhưng chúng hoạt động trên hai chiều khác nhau:

- Khi host còn CPU rảnh, quota vẫn giới hạn container; shares không thay thế quota.
- Khi host bị tranh chấp, shares có thể ảnh hưởng tỷ phần CPU tới khi chạm giới hạn quota/hierarchy.
- Nếu quota quá thấp, tăng shares có thể **không cải thiện throughput** vì container đã dùng hết quota.
- Nếu workload không có đủ runnable work, tăng cả shares lẫn quota cũng không làm nó nhanh hơn.

Không nên áp dụng đồng loạt một con số shares/quota cho mọi service. API độ trễ thấp, batch worker, công cụ build image, database và monitoring agent có mức ưu tiên, concurrency và kiểu tải CPU khác nhau.

### 11.2. Giới hạn cứng có thể làm hiệu năng kém dù host còn dư CPU

Đây là đánh đổi chính:

```text
Host còn nhiều logical CPUs rảnh
           |
API container được đặt --cpus=0.25
           |
CPU-bound request burst đến liên tục
           |
Container hết quota trong chu kỳ, bị throttle
           |
Latency tăng dù host có CPU rảnh
```

Trong một số workload, chỉ dùng shares hoặc quota cao hơn giúp tận dụng phần dư CPU tốt hơn. Trong workload multi-tenant cần kiểm soát chi phí/công bằng, quota có thể vẫn cần thiết. Phải quyết định từ SLO, độ ổn định host và phép đo thực tế.

## 12. Theo dõi và điều chỉnh trong vận hành

### 12.1. Bắt đầu từ số liệu đúng

Không nên tối ưu CPU chỉ dựa trên một ảnh chụp `docker stats`. Thu thập:

- **CPU usage:** tỷ lệ sử dụng, xu hướng theo thời gian, số thread đang hoạt động.
- **CPU throttling:** `nr_throttled`, `throttled_usec` và xu hướng qua nhiều chu kỳ, khi được cgroup controller hỗ trợ.
- **Latency/throughput:** p50, p95, p99; số request, queue length, thời gian chờ của worker.
- **Host pressure:** tổng tải CPU, run queue, load average, CPU steal trong VM khi phù hợp.
- **Workload characteristics:** CPU-bound, I/O-bound, concurrency, GC, thread pool, CPU affinity.
- **Cgroup hierarchy:** giới hạn của container và các cgroup cha, CPU được phép dùng.

Một mức `CPU% 100%` không tự kết luận host đã hết CPU nếu host có nhiều logical CPUs. Ngược lại, request latency cao khi CPU% 50% có thể liên quan quota 0,5 CPU và throttling nặng; cần xem cgroup stats để phân biệt.

### 12.2. Cập nhật cấu hình container đang chạy

Docker hỗ trợ lệnh `docker update` với một số CPU settings trong các môi trường có hỗ trợ:

```bash
# Chỉ minh họa; thay TEN_CONTAINER bằng container do bạn quản lý.
docker update --cpu-shares 1024 TEN_CONTAINER
docker update --cpus 1.0 TEN_CONTAINER
```

Thay đổi có thể ảnh hưởng workload đang chạy, latency và mức tài nguyên của các container khác. Với ứng dụng chịu tải thực, việc điều chỉnh cần có kế hoạch rollback, đánh giá của owner và xác minh sau thay đổi. Trong Compose/CI/CD, cập nhật manifest cấu hình nguồn để lần recreate sau không quay lại giới hạn cũ.

### 12.3. Điều không nên làm khi debug

- Không giả định `--cpu-shares=512` là `--cpus=0.5`.
- Không kết luận shares hỏng chỉ vì hai process chạy trên hai cores rảnh.
- Không coi `--cpuset-cpus=0-1` là bảo đảm một container được tối đa “hai CPUs theo quota” trong mọi khoảng thời gian.
- Không đặt quota thật thấp để “an toàn” khi chưa đo tác động tới latency hoặc readiness.
- Không quy mọi mức CPU% thấp cho throttling; có thể ứng dụng đang chờ I/O.
- Không tăng shares để chữa lỗi cgroup quota vốn đang giới hạn cứng.
- Không bỏ qua giới hạn CPU của host/VM/cgroup cha.
- Không thay đổi CPU affinity trên host sản xuất chỉ để có đồ thị đẹp như ví dụ lab.

## 13. Tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `--cpu-shares 512` nhưng một container vẫn dùng gần 100% CPU | Shares không phải hard cap; còn tài nguyên rảnh | Tạo tranh chấp có kiểm soát, xem `docker stats` |
| Hai container shares 512/1024 vẫn dùng ngang nhau | Chúng chạy trên các CPUs khác nhau, không tranh chấp thực | Xem workload, cpuset/affinity và số logical CPUs |
| Tăng shares không cải thiện tốc độ | Cgroup quota, parent limit hoặc ứng dụng không CPU-bound | Kiểm tra `--cpus`, `cpu.max`, `cpu.stat` và profiler |
| API CPU% chỉ quanh 50% và có latency cao | Đặt `--cpus 0.5`; CPU throttling khi có tải | Kiểm tra quota và số `nr_throttled` tăng |
| Container đặt `--cpus 2` nhưng chỉ dùng một CPU | Ứng dụng single-thread hoặc không tạo đủ parallel work | Xem process/thread và profiler |
| `--cpus 2` nhưng host 1 CPU, không thấy 200% | Host/VM chỉ có một CPU được cấp | `docker info`, cấu hình VM, parent cgroup |
| `--cpuset-cpus=0` bị từ chối | CPU 0 không được phép hoặc cpuset controller hạn chế | Đọc danh sách allowed CPUs và Docker cgroup support |
| `cpu.max` không tồn tại trong container | Dùng cgroups v1 hoặc mount layout khác | Xác minh `docker info ... CgroupVersion` và cgroup paths |
| `CpuQuota=0` trong inspect nhưng quota vẫn tồn tại | `--cpus` được lưu ở `NanoCpus`; cơ chế API/Engine khác | Đọc `NanoCpus`, cgroup `cpu.max` và stats |
| Cgroup thống kê không có `nr_throttled` | Controller/chế độ cgroup hoặc kernel hỗ trợ khác | Kiểm tra `cpu.stat` thực và cấu hình |
| CPU% cao nhưng latency vẫn bình thường | Workload sử dụng CPU hiệu quả và quota đủ | Theo dõi SLO, throughput trước khi giới hạn thêm |
| CPU% thấp nhưng latency cao | I/O, lock contention, network hoặc throttling | Profiler, traces, cgroup và host metrics |
| Docker Desktop cho CPU% khác Linux server | Số CPUs của VM, virtualization và giới hạn Engine khác | Kiểm tra VM resources, Docker context và workload |
| Rootless Docker báo thiếu CPU controller | Cgroup delegation/controller chưa được cấp | Kiểm tra rootless+systemd/cgroups và quyền host |
| Compose config có cpus nhưng inspect không đúng | Tooling/platform hỗ trợ khác hoặc config chưa recreate | `docker compose config`, `docker inspect`, cập nhật đúng service |
| Shares cao nhưng container vẫn đói CPU | Hierarchical cgroup hoặc host oversubscription | Xem cgroup parent, host load và ưu tiên thực |

## 14. Checklist cấu hình CPU trước khi phát hành

1. Ghi rõ **mục tiêu**: ưu tiên khi tranh chấp, giới hạn băng thông, hay cố định vị trí CPU?
2. Xác nhận Docker Engine, cgroups v1/v2, host/VM CPUs và rootless restrictions.
3. Nếu dùng shares, ghi lý do chọn trọng số và nhóm workload thực sự cạnh tranh.
4. Nếu dùng `--cpus`, xác nhận giá trị quota phù hợp peak load, concurrency và latency SLO.
5. Nếu dùng `--cpu-quota`/`--cpu-period`, tính đúng microseconds và kiểm tra tác động chu kỳ.
6. Nếu dùng cpuset, xác nhận CPU indices hợp lệ và CPU affinity mục tiêu.
7. Đọc lại cấu hình qua `docker inspect`/`docker compose config`.
8. Thử dưới tải thực/đại diện; thu CPU usage, throttling, tail latency và throughput.
9. Đánh giá tranh chấp với **các workload khác** trên cùng node và giới hạn cgroup cha.
10. Lưu cấu hình được duyệt trong IaC/Compose, có monitoring, alerting và rollback.

## 15. Câu hỏi tự kiểm tra

1. Tại sao `--cpu-shares 512` không có nghĩa giới hạn tối đa 50% CPU?
2. Hai container có shares 512 và 1024 đang dùng hai cores rảnh riêng biệt. Có bắt buộc thấy CPU tỷ lệ 1:2 không?
3. Khi chỉ còn một container CPU-bound sử dụng CPU 0, điều gì xảy ra với mức sử dụng của container đó dù shares vẫn bằng 512?
4. `--cpus 0.5` khác `--cpu-shares 512` như thế nào khi host còn CPU rảnh?
5. Với `--cpu-period 100000 --cpu-quota 150000`, hạn mức trung bình tương đương bao nhiêu logical CPUs?
6. Một container `--cpus 1.5` có thể chạy đồng thời trên hai cores trong một phần chu kỳ không? Vì sao?
7. `--cpuset-cpus 0-1` khác `--cpus 2` ở ý nghĩa nào?
8. Trong cgroups v2, `cpu.weight` và `cpu.max` lần lượt quản lý khía cạnh nào?
9. Vì sao không nên lấy `cpu.weight=100` và `--cpu-shares=1024` rồi coi chúng là cùng đơn vị số?
10. Khi `nr_throttled` tăng, điều gì có thể đang xảy ra, và vì sao cần xem đồng thời latency/throughput?
11. Vì sao một ứng dụng single-thread có `--cpus 4` vẫn có thể không dùng được 400% CPU theo Docker stats?
12. Nếu tăng shares mà CPU usage không tăng, cần kiểm tra những giới hạn và tình trạng workload nào?
13. Compose `cpu_shares`, `cpus` và `deploy.resources.limits.cpus` cần được xác minh bằng công cụ nào?
14. Vì sao container ở Docker Desktop có thể có trần thực tế khác một Linux server dù dùng cùng `--cpus`?
15. Trong môi trường production có API nhạy latency và background batch worker, khi nào ưu tiên dùng shares thay vì quota cứng?

### Gợi ý đối chiếu

- **Câu 1–4:** Shares là tỷ trọng khi tranh chấp, không tạo trần; quota giới hạn băng thông CPU theo thời gian ngay cả khi host rảnh.
- **Câu 5–7:** 150000/100000 = 1,5 CPUs trung bình; nhiều threads có thể chạy song song rồi bị throttle. Cpuset giới hạn nơi được chạy, không phải CPU time.
- **Câu 8–10:** Cgroups v2 dùng `cpu.weight` cho tỷ trọng và `cpu.max` cho quota/period; thang số khác v1. Throttling cần đo cùng hiệu năng ứng dụng.
- **Câu 11–12:** Không đủ parallel work/đang đợi I/O sẽ không dùng hết quota; quota/cgroup cha có thể chặn dù shares cao.
- **Câu 13–15:** Kiểm tra Compose config và Docker inspect, tính tới CPU budget của VM/host; chọn shares khi cần ưu tiên tương đối và muốn tận dụng CPU rảnh, quota khi cần bảo vệ hard budget.

**Kết luận:** Trọng số CPU và giới hạn CPU cứng không phải hai cách viết của cùng một con số. `--cpu-shares` cho scheduler biết cách **chia CPU khi có tranh chấp**; `--cpus`/`--cpu-quota` đặt **ngân sách CPU theo chu kỳ** và có thể gây throttling; `--cpuset-cpus` quy định **nơi workload được phép chạy**. Khi chọn đúng cơ chế theo mục tiêu và kiểm chứng bằng `docker stats`, metadata container, cgroup metrics cùng độ trễ thực tế, nhóm vận hành có thể tối ưu tài nguyên Docker mà không vô tình tạo nút thắt hiệu năng hoặc lãng phí năng lực CPU.
