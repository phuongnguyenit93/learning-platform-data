# cgroup: kế toán, giới hạn CPU, bộ nhớ và I/O

Trong module **Computer Science System Foundations**, container giúp đóng gói ứng dụng và các phụ thuộc để chạy nhất quán trên nhiều môi trường. Một container vẫn dùng chung kernel Linux với các tiến trình khác trên máy. Vì vậy, hệ thống cần cơ chế theo dõi và kiểm soát lượng tài nguyên mà từng nhóm tiến trình sử dụng. **Control groups (cgroup)** là cơ chế của Linux để tổ chức tiến trình thành các nhóm phân cấp, kế toán mức sử dụng và áp dụng giới hạn hoặc phân phối tài nguyên.

cgroup là nền tảng quan trọng phía dưới nhiều runtime container và nền tảng điều phối như Docker, containerd và Kubernetes. cgroup có thể theo dõi CPU time, bộ nhớ và I/O của một nhóm tiến trình; đồng thời có thể giới hạn lượng CPU, bộ nhớ hoặc băng thông I/O mà nhóm được sử dụng. Hiểu sự khác nhau giữa kế toán (*accounting*), phân phối tương đối (*weight*) và giới hạn cứng (*limit*) giúp giải thích vì sao một container bị throttling CPU, bị OOM kill hoặc ghi đĩa chậm khi tải tăng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cgroup là gì và vì sao container cần cơ chế quản lý tài nguyên theo nhóm.
- Phân biệt kế toán tài nguyên, giới hạn cứng và phân phối tương đối.
- Mô tả cấu trúc phân cấp của cgroup và vai trò của controller.
- Phân biệt cgroup v1 với cgroup v2 ở mức kiến trúc và tên các giao diện chính.
- Đọc các chỉ số CPU như `cpu.stat`, `cpu.max` và `cpu.weight`.
- Giải thích `memory.current`, `memory.high`, `memory.max`, `memory.events` và giới hạn swap.
- Mô tả cách `io.stat`, `io.weight` và `io.max` phản ánh hoặc kiểm soát I/O.
- Phân tích hiện tượng CPU throttling, memory pressure, OOM và I/O bottleneck.
- Đọc các tệp cgroup trên Linux và liên hệ chúng với cấu hình container.

## 1. Vì sao cần cgroup?

Một máy chủ có thể chạy nhiều dịch vụ cùng lúc. Nếu một dịch vụ tạo quá nhiều luồng, cấp phát quá nhiều bộ nhớ hoặc ghi đĩa liên tục, nó có thể ảnh hưởng đến các dịch vụ khác. Chỉ giới hạn số tiến trình không đủ để quản lý những tài nguyên dùng chung như CPU, RAM và thiết bị lưu trữ.

cgroup cho phép kernel nhóm các tiến trình và áp dụng chính sách tài nguyên cho từng nhóm. Ví dụ:

- Một container web được giới hạn tối đa 1,5 CPU tương đương.
- Một tiến trình xử lý ảnh chỉ được dùng tối đa 1 GiB bộ nhớ.
- Một dịch vụ nền được phân phối ít CPU hơn dịch vụ tương tác khi hai nhóm cùng tranh chấp CPU.
- Một container ghi dữ liệu lớn bị giới hạn tốc độ ghi vào một thiết bị block cụ thể.
- Một nhóm tiến trình được theo dõi tổng CPU time và số byte I/O đã sử dụng.

cgroup giải quyết vấn đề quản lý tài nguyên ở cấp kernel. Nó không tự đóng gói filesystem, không tạo địa chỉ mạng riêng và không thay thế cơ chế cô lập tiến trình. Những chức năng đó thường được kết hợp với namespaces, filesystem riêng, capabilities, seccomp và các cơ chế bảo mật khác.

### cgroup và container

Container là cách triển khai ứng dụng dựa trên nhiều tính năng của kernel. Runtime thường tạo một cgroup cho container hoặc cho một nhóm workload, đưa tiến trình vào nhóm đó rồi cấu hình các controller tương ứng.

```mermaid
flowchart TD
    HOST[Linux kernel] --> CG[cgroup hierarchy]
    CG --> A[cgroup của container A]
    CG --> B[cgroup của container B]
    A --> A1[Tiến trình ứng dụng và tiến trình con]
    B --> B1[Tiến trình ứng dụng và tiến trình con]
    A --> AC[CPU / memory / I/O controllers]
    B --> BC[CPU / memory / I/O controllers]
```

Các tiến trình trong cùng cgroup chịu chính sách tài nguyên của nhóm. Nhóm con có thể có chính sách riêng, nhưng vẫn bị ràng buộc bởi giới hạn của nhóm cha. Điều này cho phép quản lý theo nhiều cấp: toàn máy, nhóm dịch vụ, container và các nhóm tiến trình con.

## 2. Kế toán và kiểm soát tài nguyên

Hai chức năng chính của cgroup cần được phân biệt:

- **Kế toán tài nguyên (accounting):** ghi nhận nhóm đã dùng bao nhiêu CPU time, bộ nhớ hoặc I/O.
- **Kiểm soát tài nguyên (control):** đặt giới hạn hoặc trọng số để kernel điều tiết việc sử dụng tài nguyên.

Một tệp kế toán thường cho biết điều đã xảy ra; một tệp điều khiển thường nhận giá trị cấu hình mà kernel dùng để quyết định hành vi tiếp theo. Đọc `cpu.stat` cho biết nhóm đã tiêu thụ CPU bao nhiêu, còn ghi `cpu.max` đặt giới hạn băng thông CPU cho nhóm.

Không phải mọi controller đều kiểm soát theo cùng cách:

| Cơ chế | Ý nghĩa | Ví dụ |
|---|---|---|
| Accounting | Đo mức sử dụng đã xảy ra | CPU time, memory current, số byte I/O |
| Relative weight | Chia tài nguyên tương đối khi có tranh chấp | `cpu.weight`, `io.weight` |
| Hard limit / quota | Giới hạn lượng tài nguyên nhóm có thể dùng | `cpu.max`, `memory.max`, `io.max` |
| Protection / pressure threshold | Bảo vệ một mức tài nguyên hoặc kích hoạt hành vi khi vượt ngưỡng | `memory.min`, `memory.low`, `memory.high` |

Một nhóm có thể có accounting mà không có giới hạn cứng. Ví dụ, hệ thống chỉ theo dõi CPU time để phân tích mà không đặt `cpu.max`. Ngược lại, một giới hạn có thể được áp dụng nhưng cần đọc thêm các chỉ số để biết nhóm có thường xuyên chạm giới hạn hay không.

## 3. Cấu trúc phân cấp và controller

cgroup được tổ chức thành một cây phân cấp. Mỗi nhóm có thể chứa tiến trình và nhóm con. Chính sách tài nguyên của nhóm cha có thể giới hạn tổng tài nguyên mà các nhóm con sử dụng.

Ví dụ một máy chủ có cây nhóm:

```text
/
└── system.slice
    ├── database.service
    │   ├── worker-a
    │   └── worker-b
    └── web.service
        ├── frontend
        └── background-jobs
```

Tên nhóm thực tế phụ thuộc systemd, runtime và cấu hình hệ thống. Sơ đồ chỉ minh họa quan hệ cha-con. Nếu `system.slice` bị giới hạn tổng CPU, các dịch vụ con không thể cộng lại để vượt quá ngân sách CPU của nhóm cha, dù từng dịch vụ có giới hạn riêng rộng hơn.

**Controller** là thành phần kernel cung cấp chức năng kế toán hoặc kiểm soát một loại tài nguyên. Các controller phổ biến trong cgroup v2 gồm:

- `cpu`: kế toán CPU time và phân phối/giới hạn băng thông CPU.
- `memory`: kế toán và kiểm soát bộ nhớ, swap và áp lực bộ nhớ.
- `io`: kế toán và giới hạn I/O của thiết bị block.
- `cpuset`: giới hạn CPU hoặc NUMA node mà tiến trình được phép sử dụng.
- `pids`: giới hạn số lượng tiến trình/task trong nhóm.

Controller phải được kernel hỗ trợ và được bật trong cây cgroup phù hợp. Vì thế, một hệ thống có thể không hiển thị mọi tệp controller ở mọi thư mục. Quyền quản trị và cách runtime/systemd tổ chức cây cũng ảnh hưởng đến việc có thể thay đổi cấu hình hay không.

## 4. cgroup v1 và cgroup v2

Linux đã có hai thế hệ giao diện cgroup phổ biến:

| Đặc điểm | cgroup v1 | cgroup v2 |
|---|---|---|
| Tổ chức | Nhiều hierarchy riêng; controller có thể gắn vào các cây khác nhau | Một unified hierarchy thống nhất |
| Giao diện | Tên tệp và ngữ nghĩa khác nhau theo controller | Giao diện thống nhất hơn, ví dụ `cpu.max`, `memory.max`, `io.max` |
| CPU | Thường gặp `cpu.shares`, `cpu.cfs_quota_us`, `cpuacct.usage` | Thường gặp `cpu.weight`, `cpu.max`, `cpu.stat` |
| Memory | `memory.limit_in_bytes`, `memory.usage_in_bytes`, `memory.stat` | `memory.max`, `memory.current`, `memory.stat`, `memory.events` |
| Block I/O | Controller `blkio`, các tệp `blkio.*` | Controller `io`, các tệp `io.*` |
| Phân cấp | Có thể có các cây controller độc lập | Controller được quản lý trong cây hợp nhất và tuân thủ quy tắc phân cấp chặt chẽ hơn |

cgroup v2 là mô hình thống nhất được khuyến nghị trên các hệ thống Linux hiện đại. Tuy vậy, nhiều máy chủ và hệ thống cũ vẫn có thể dùng v1 hoặc chế độ hybrid. Trước khi đọc hoặc thay đổi tệp, cần xác định phiên bản đang được mount; không nên áp dụng tên tệp v2 lên một hệ thống v1.

Trên nhiều bản phân phối Linux, có thể kiểm tra mount cgroup bằng:

```bash
mount | grep cgroup
```

Với cgroup v2, cây unified thường được mount tại `/sys/fs/cgroup`. Sự hiện diện của tệp `cgroup.controllers` ở root là dấu hiệu thường gặp của v2. Cấu hình cụ thể vẫn phụ thuộc bản phân phối và cách khởi động hệ thống.

## 5. CPU: kế toán, weight và quota

Controller `cpu` trong cgroup v2 cung cấp thông tin sử dụng CPU và cơ chế phân phối CPU khi các nhóm tranh chấp. Hai cơ chế điều khiển quan trọng là **weight** và **quota**.

### CPU accounting

Tệp `cpu.stat` thường chứa các trường như:

| Trường | Ý nghĩa |
|---|---|
| `usage_usec` | Tổng thời gian CPU mà các tiến trình trong nhóm đã sử dụng, tính bằng microsecond |
| `user_usec` | Thời gian CPU ở user mode |
| `system_usec` | Thời gian CPU ở kernel mode |
| `nr_periods` | Số chu kỳ quota đã trôi qua khi cơ chế giới hạn được áp dụng |
| `nr_throttled` | Số chu kỳ mà nhóm bị throttling |
| `throttled_usec` | Tổng thời gian nhóm bị throttling, nếu kernel cung cấp trường này |

CPU time là tổng thời gian các luồng thực sự chạy trên CPU, không phải thời gian đồng hồ thực (*wall-clock time*). Một chương trình chờ mạng 2 giây có thể chỉ tiêu thụ vài mili giây CPU. Ngược lại, một nhóm có nhiều luồng chạy song song có thể tích lũy hơn một giây CPU trong một giây thời gian thực.

### CPU weight: phân phối tương đối

`cpu.weight` đặt trọng số tương đối của một cgroup so với các nhóm cùng cấp khi chúng cùng tranh chấp CPU. Trong cgroup v2, giá trị thường nằm trong khoảng 1 đến 10000, mặc định 100.

Weight không phải phần trăm CPU cố định và không bảo đảm một nhóm luôn nhận được một tỷ lệ CPU nhất định. Nếu các nhóm khác không dùng CPU, một nhóm có weight thấp vẫn có thể dùng CPU nhàn rỗi. Khi có tranh chấp, scheduler phân phối thời gian CPU theo trọng số và các yếu tố khác của hệ thống.

### CPU max: giới hạn băng thông CPU

`cpu.max` đặt quota CPU trong một chu kỳ. Cú pháp gồm hai giá trị:

```text
MAX PERIOD
```

Hai giá trị tính bằng microsecond. `MAX` là tổng lượng CPU time nhóm được phép dùng trong một chu kỳ `PERIOD`; giá trị `max` ở vị trí đầu biểu thị không đặt quota.

Ví dụ:

```text
50000 100000
```

Nhóm được dùng tối đa 50.000 microsecond CPU trong mỗi chu kỳ 100.000 microsecond. Tỷ lệ quota tương đương:

\[
\text{CPU quota} = \frac{50.000}{100.000} = 0{,}5\ \text{CPU}
\]

Giá trị này tương đương nửa năng lực của một CPU logic trong dài hạn. Nếu nhóm có nhiều luồng chạy song song, chúng có thể tiêu thụ quota nhanh hơn trong một phần chu kỳ rồi bị throttling cho đến chu kỳ tiếp theo. Quota không ghim nhóm vào một lõi cụ thể.

### Weight khác quota như thế nào?

| Cơ chế | Điều khiển | Hành vi khi tài nguyên nhàn rỗi |
|---|---|---|
| `cpu.weight` | Tỷ lệ tương đối khi tranh chấp | Nhóm có thể dùng CPU nhàn rỗi dù weight thấp |
| `cpu.max` | Ngân sách CPU time trong mỗi chu kỳ | Nhóm vẫn bị giới hạn bởi quota, dù CPU khác đang rảnh |
| `cpuset.cpus` | Tập CPU mà nhóm được phép chạy | Nhóm không chạy ngoài tập CPU đã chỉ định |

Ba cơ chế giải quyết ba vấn đề khác nhau: chia sẻ tương đối, giới hạn tổng lượng CPU và giới hạn nơi được phép chạy. Chúng có thể được kết hợp nhưng không thay thế cho nhau.

### CPU throttling

Khi nhóm tiêu thụ hết quota trước khi chu kỳ kết thúc, scheduler có thể tạm ngừng các task thuộc nhóm. Đây là **CPU throttling**. Tác động thường thấy là latency tăng, đặc biệt khi ứng dụng có đợt tải ngắn nhưng cần phản hồi nhanh.

Khi chẩn đoán, không nên chỉ nhìn phần trăm CPU hiện tại. Hãy xem `cpu.stat`, đặc biệt `nr_throttled` và `throttled_usec`, đồng thời đối chiếu với latency và tốc độ yêu cầu. Một container có thể không dùng hết một lõi trung bình nhưng vẫn bị throttling trong các đợt burst do quota theo chu kỳ.

## 6. Bộ nhớ: current, high, max và swap

Controller `memory` kế toán và kiểm soát lượng bộ nhớ được tính cho một cgroup. Khác CPU, giới hạn bộ nhớ có thể dẫn đến thu hồi trang nhớ, từ chối cấp phát hoặc OOM kill nếu nhóm không thể giảm mức sử dụng đủ nhanh.

### Các tệp bộ nhớ thường gặp trong cgroup v2

| Tệp | Ý nghĩa |
|---|---|
| `memory.current` | Lượng bộ nhớ hiện đang được tính cho cgroup và các nhóm con |
| `memory.peak` | Mức sử dụng đỉnh, nếu kernel hỗ trợ |
| `memory.max` | Giới hạn cứng bộ nhớ; `max` nghĩa là không đặt giới hạn ở cấp này |
| `memory.high` | Ngưỡng áp lực; vượt ngưỡng khiến tiến trình chịu reclaim/throttling mạnh hơn |
| `memory.low` | Mức bảo vệ mềm, best-effort khi reclaim bộ nhớ |
| `memory.min` | Mức bảo vệ mạnh hơn cho bộ nhớ được tính, trong giới hạn bảo vệ của cấp cha |
| `memory.swap.current` | Lượng swap hiện dùng bởi cgroup |
| `memory.swap.max` | Giới hạn swap của cgroup |
| `memory.events` | Bộ đếm sự kiện như `high`, `max`, `oom` và `oom_kill` |
| `memory.stat` | Phân rã bộ nhớ theo loại như anonymous, file/page cache và kernel memory |

`memory.current` không chỉ là kích thước heap của ứng dụng. Nó có thể bao gồm anonymous memory, page cache và một số loại bộ nhớ kernel được tính cho cgroup. Cần đọc `memory.stat` để hiểu thành phần nào đang chiếm bộ nhớ; chi tiết accounting có thể thay đổi theo kernel.

### memory.high: ngưỡng gây áp lực

`memory.high` là ngưỡng mà khi vượt qua, các tiến trình trong cgroup có thể phải chịu reclaim trực tiếp và bị làm chậm để giảm mức sử dụng bộ nhớ. Nó thường được dùng để tạo áp lực trước khi chạm giới hạn cứng. Vượt `memory.high` không tự động có nghĩa kernel sẽ OOM kill tiến trình.

Ví dụ, đặt `memory.high` ở 768 MiB có thể khiến nhóm bị reclaim mạnh khi sử dụng vượt mức đó. Nếu workload có working set lớn hơn nhiều, thời gian reclaim có thể làm latency tăng.

### memory.max: giới hạn cứng

`memory.max` đặt giới hạn cứng cho tổng lượng bộ nhớ được tính vào cgroup. Khi vượt ngưỡng, kernel cố gắng thu hồi bộ nhớ. Nếu không thể thu hồi đủ, một tiến trình trong cgroup có thể bị chọn để OOM kill. Chính sách và phạm vi xử lý OOM phụ thuộc cấu hình kernel và cgroup, nhưng giới hạn này có thể làm ứng dụng nhận lỗi cấp phát hoặc bị kết thúc.

Ví dụ, `memory.max` bằng 1 GiB có nghĩa nhóm và các nhóm con bị giới hạn trong ngân sách đó. Nếu container chạy nhiều tiến trình, tất cả cùng tiêu thụ ngân sách của nhóm; không phải mỗi tiến trình đều có 1 GiB riêng.

### memory.low và memory.min

`memory.low` và `memory.min` thể hiện mức bộ nhớ được bảo vệ khỏi reclaim trong điều kiện thiếu bộ nhớ. `memory.low` là bảo vệ mềm, kernel có thể reclaim khi cần; `memory.min` cung cấp bảo vệ mạnh hơn nhưng vẫn bị ràng buộc bởi mức bảo vệ được cấp từ nhóm cha và tổng ngân sách hệ thống. Chúng không phải cam kết cấp phát trước hoặc reservation vật lý độc lập.

### Swap và sự kiện OOM

`memory.swap.max` giới hạn lượng swap cgroup có thể dùng. Đặt bằng `0` có thể ngăn nhóm sử dụng swap, nhưng không làm RAM tăng lên; nếu working set vượt khả năng chứa trong RAM, áp lực reclaim hoặc OOM có thể đến sớm hơn.

`memory.events` giúp phân biệt nhóm đã chạm ngưỡng high, max hay gặp OOM. Khi thấy `oom_kill` tăng, cần đối chiếu log kernel và trạng thái container để xác định tiến trình nào bị kết thúc. Không nên chỉ dựa vào thông báo ứng dụng thoát bất thường để kết luận nguyên nhân là thiếu bộ nhớ.

## 7. I/O: kế toán và giới hạn thiết bị block

Controller `io` trong cgroup v2 theo dõi và điều tiết I/O đến các thiết bị block như SSD hoặc HDD. Nó có thể đặt trọng số tương đối hoặc giới hạn tốc độ và số thao tác I/O theo từng thiết bị.

### io.stat: kế toán I/O

`io.stat` thường có một dòng cho mỗi thiết bị, định danh bằng major:minor. Các trường phổ biến gồm:

| Trường | Ý nghĩa |
|---|---|
| `rbytes` | Số byte đọc được tính cho cgroup |
| `wbytes` | Số byte ghi được tính cho cgroup |
| `rios` | Số thao tác đọc |
| `wios` | Số thao tác ghi |
| `dbytes`, `dios` | Byte và số thao tác discard nếu được hỗ trợ |

Các bộ đếm này là số liệu kế toán của block I/O. Chúng không nhất thiết bằng số byte mà ứng dụng yêu cầu ở API cấp cao, vì cache, gom lô, metadata và writeback có thể làm thay đổi lượng I/O thực tế đến thiết bị.

### io.weight: phân phối tương đối

`io.weight` đặt trọng số I/O tương đối giữa các cgroup cùng cấp khi chúng cùng truy cập một thiết bị. Trong cgroup v2, giá trị thường nằm trong khoảng 1 đến 10000, mặc định 100. Cơ chế này hữu ích khi nhiều nhóm cùng tranh chấp thiết bị, nhưng hiệu lực cụ thể phụ thuộc loại thiết bị và bộ lập lịch I/O.

Weight không phải giới hạn byte/giây cố định. Nếu thiết bị không bị tranh chấp, nhóm có weight thấp vẫn có thể sử dụng phần năng lực còn rảnh.

### io.max: giới hạn băng thông và IOPS

`io.max` đặt giới hạn theo từng thiết bị block. Mỗi dòng dùng major:minor và các tham số như `rbps`, `wbps`, `riops`, `wiops`.

Ví dụ minh họa:

```text
8:0 rbps=10485760 wbps=5242880 riops=max wiops=max
```

Với thiết bị `8:0`, giới hạn đọc là 10 MiB/s và ghi là 5 MiB/s; số thao tác đọc/ghi mỗi giây không bị giới hạn bởi các trường `riops` và `wiops` trong ví dụ. `max` nghĩa là không đặt giới hạn cho trường tương ứng.

Giới hạn I/O được áp dụng ở đường block I/O và phụ thuộc khả năng của thiết bị, driver và kernel. Đọc dữ liệu đã nằm trong page cache có thể không tạo I/O đọc tương ứng xuống thiết bị; ghi buffered có thể được writeback sau đó. Vì vậy, `io.max` không đồng nghĩa giới hạn trực tiếp mọi lời gọi `read()` hoặc `write()` ở tầng ứng dụng.

### I/O weight khác I/O max

| Cơ chế | Ý nghĩa | Khi phù hợp |
|---|---|---|
| `io.weight` | Chia sẻ tương đối khi có tranh chấp I/O | Ưu tiên dịch vụ quan trọng hơn workload nền |
| `io.max` | Giới hạn byte/giây hoặc IOPS trên thiết bị | Ngăn một nhóm chiếm quá nhiều năng lực thiết bị |
| `io.stat` | Đo lượng I/O đã được tính cho nhóm | Quan sát và phân tích workload |

Một container có thể không chạm giới hạn I/O nhưng vẫn chậm do thiết bị bận, hàng đợi sâu, độ trễ flash, filesystem hoặc network storage. Cần đối chiếu số liệu cgroup với metric của thiết bị và latency ứng dụng.

## 8. Ví dụ đọc các chỉ số cgroup v2

Trên hệ thống Linux dùng cgroup v2, cây unified thường nằm dưới `/sys/fs/cgroup`. Đường dẫn cgroup của một tiến trình có thể được xem trong `/proc/<pid>/cgroup`. Ví dụ:

```bash
cat /proc/1234/cgroup
```

Trong cgroup v2, dòng thường có dạng `0::/đường/dẫn/cgroup`. Sau khi xác định đúng thư mục nhóm, có thể đọc các tệp kế toán:

```bash
cat /sys/fs/cgroup/<group>/cpu.stat
cat /sys/fs/cgroup/<group>/memory.current
cat /sys/fs/cgroup/<group>/memory.events
cat /sys/fs/cgroup/<group>/io.stat
```

Đường dẫn `<group>` chỉ là chỗ giữ chỗ; cần thay bằng đường dẫn thực tế lấy từ `/proc/<pid>/cgroup` hoặc công cụ quản lý container. Với systemd, đường dẫn thường nằm trong các nhánh như `system.slice` hoặc `user.slice`; runtime container có thể tạo tên nhóm riêng.

Các giá trị điều khiển thường được biểu diễn bằng nội dung tệp:

```text
cpu.max       -> 50000 100000
cpu.weight    -> 200
memory.high   -> 805306368
memory.max    -> 1073741824
memory.swap.max -> 0
io.max        -> 8:0 rbps=10485760 wbps=5242880
```

Đây là ví dụ cấu hình, không phải lệnh ghi tự động. Thay đổi tệp cgroup thường cần quyền quản trị và phải tuân thủ quy tắc phân cấp, controller đã bật và cách runtime/systemd quản lý nhóm. Không nên sửa trực tiếp cgroup do runtime sở hữu khi container đang chạy nếu không hiểu tác động đến bộ điều phối.

## 9. Ví dụ tính và phân tích giới hạn CPU

Giả sử một nhóm có `cpu.max` là:

```text
150000 100000
```

Tỷ lệ quota tương đương:

\[
\frac{150.000}{100.000} = 1{,}5\ \text{CPU}
\]

Nhóm có thể tiêu thụ tổng cộng 150 ms CPU trong mỗi chu kỳ 100 ms. Điều này cho phép nhóm sử dụng tương đương 1,5 CPU trong dài hạn. Nếu có bốn luồng cùng chạy trên bốn lõi, nhóm có thể tiêu thụ quota nhanh và bị throttling trước khi chu kỳ kết thúc.

Giả sử `cpu.stat` cho thấy `nr_periods` tăng 1.000, `nr_throttled` tăng 700 và `throttled_usec` tăng đáng kể. Đây là dấu hiệu nhóm thường xuyên chạm quota. Nếu latency ứng dụng cũng tăng trong cùng thời gian, giới hạn CPU có thể là một nguyên nhân. Tuy nhiên, cần kiểm tra thêm CPU usage thực tế, runnable queue và các giới hạn của nhóm cha.

Nếu chỉ tăng `cpu.weight`, nhóm có thể nhận phần CPU lớn hơn khi tranh chấp nhưng vẫn bị giới hạn bởi `cpu.max` nếu quota còn hiệu lực. Để xử lý throttling, cần xem xét quota, burst behavior, số luồng và workload thay vì chỉ thay đổi weight.

## 10. Ví dụ phân tích áp lực bộ nhớ

Giả sử một container có:

```text
memory.high = 768 MiB
memory.max  = 1 GiB
memory.swap.max = 0
```

Khi `memory.current` tăng vượt 768 MiB, kernel có thể buộc các tiến trình trong nhóm thực hiện reclaim mạnh hơn. Nếu working set vẫn tiếp tục tăng và không thể thu hồi đủ trước khi đạt 1 GiB, cấp phát có thể thất bại hoặc cgroup có thể gặp OOM.

Khi điều tra, cần đọc cùng lúc:

- `memory.current` để biết mức sử dụng hiện tại.
- `memory.stat` để xem anonymous memory, file cache và các thành phần khác.
- `memory.events` để biết số lần chạm high/max và OOM.
- Log kernel hoặc trạng thái runtime để xác định có tiến trình bị OOM kill hay không.

Nếu `memory.current` chủ yếu là page cache, một phần bộ nhớ có thể được reclaim khi hệ thống cần. Nếu chủ yếu là anonymous memory đang hoạt động, khả năng reclaim có thể thấp hơn và OOM dễ xảy ra hơn. Cần xem workload và trạng thái thực tế thay vì coi toàn bộ memory.current là heap không thể thu hồi.

## 11. cgroup trong Docker và Kubernetes

Runtime container thường tạo và cấu hình cgroup để thực thi các giới hạn được khai báo ở tầng quản lý cao hơn.

### Docker

Docker có thể đặt giới hạn CPU, memory và I/O cho container. Các tùy chọn như `--cpus`, `--memory` hoặc `--device-read-bps` được runtime ánh xạ xuống controller cgroup phù hợp, tùy phiên bản Docker, kernel và chế độ cgroup v1/v2.

Ví dụ minh họa:

```bash
docker run --cpus="1.5" --memory="1g" --name demo my-image
```

Lệnh đặt giới hạn CPU và bộ nhớ cho container theo cấu hình Docker. Nó không có nghĩa container được cấp sẵn 1,5 lõi vật lý hoặc 1 GiB RAM riêng; đây là giới hạn sử dụng được kernel thực thi thông qua cgroup.

### Kubernetes

Trong Kubernetes, CPU và memory requests/limits có ý nghĩa ở tầng scheduler và runtime:

- **Request** là lượng tài nguyên được dùng khi scheduler đặt Pod lên node và có thể ảnh hưởng trọng số chia sẻ CPU.
- **Limit** là ngưỡng runtime thực thi cho container; CPU limit thường ánh xạ thành quota, còn memory limit thường ánh xạ thành giới hạn bộ nhớ.

Container vượt CPU limit thường bị throttling thay vì bị kết thúc ngay. Container vượt memory limit có thể bị OOM kill khi kernel không thể duy trì giới hạn. Hành vi chi tiết phụ thuộc cgroup version, kernel, QoS class, runtime và cấu hình node.

Các công cụ như `docker stats`, `kubectl top` hoặc metric từ hệ thống giám sát cung cấp góc nhìn thuận tiện, nhưng cách tổng hợp và độ trễ cập nhật có thể khác các tệp cgroup thô. Khi cần điều tra sâu, nên đối chiếu metric cấp runtime với `cpu.stat`, `memory.events` và `io.stat`.

## 12. cgroup không thay thế namespaces và cơ chế bảo mật

cgroup và namespaces giải quyết hai khía cạnh khác nhau của container:

| Cơ chế | Vai trò chính | Ví dụ |
|---|---|---|
| cgroup | Kế toán và kiểm soát tài nguyên theo nhóm | CPU quota, memory limit, I/O throttle |
| PID namespace | Cô lập cách nhìn về PID | Tiến trình trong container thấy PID namespace riêng |
| Mount namespace | Cô lập danh sách mount | Filesystem view riêng |
| Network namespace | Cô lập giao diện, route và network stack | Container có interface và địa chỉ mạng riêng |
| User namespace | Ánh xạ user/group ID giữa namespace | Root trong container có thể được ánh xạ thành user không đặc quyền trên host |
| Seccomp/capabilities | Giảm quyền và giới hạn system call | Chặn syscall hoặc loại bỏ quyền kernel không cần thiết |

Một cgroup giới hạn CPU không tự làm tiến trình không thể nhìn thấy tiến trình khác. Ngược lại, PID namespace không giới hạn CPU mà tiến trình được sử dụng. Container an toàn cần phối hợp nhiều cơ chế, cùng với cấu hình quyền và filesystem phù hợp.

## 13. Những nhầm lẫn thường gặp

**Cho rằng `cpu.weight=100` nghĩa là dùng tối đa 100% CPU.** Weight là trọng số tương đối khi tranh chấp, không phải quota hoặc phần trăm cố định.

**Cho rằng `cpu.max` ghim tiến trình vào một lõi.** `cpu.max` giới hạn tổng CPU time theo chu kỳ. Muốn giới hạn tập CPU được phép chạy, cần xem controller `cpuset`.

**Cho rằng CPU time bằng thời gian thực.** CPU time cộng dồn thời gian thực thi trên CPU của các luồng. Thời gian chờ I/O không được tính như CPU time.

**Cho rằng `memory.high` và `memory.max` giống nhau.** `memory.high` tạo áp lực reclaim/throttling; `memory.max` là giới hạn cứng có thể dẫn đến OOM.

**Cho rằng memory.current chỉ là heap ứng dụng.** Bộ nhớ được tính có thể bao gồm page cache và các thành phần kernel khác. Hãy xem `memory.stat` để hiểu cơ cấu.

**Cho rằng giới hạn I/O áp dụng cho mọi thao tác đọc/ghi ở tầng ứng dụng.** `io.max` điều tiết block I/O; cache và writeback có thể làm khác biệt giữa byte ứng dụng yêu cầu và byte đi đến thiết bị.

**Cho rằng cgroup v1 và v2 dùng cùng tên tệp.** Tên và ngữ nghĩa controller khác nhau. Phải xác định phiên bản trước khi đọc hoặc cấu hình.

**Cho rằng cgroup là toàn bộ cơ chế container.** cgroup quản lý tài nguyên; namespaces và các cơ chế khác cung cấp những dạng cô lập khác.

## 14. Quy trình chẩn đoán container bị giới hạn tài nguyên

Khi container chậm, bị kill hoặc không đạt throughput mong đợi, hãy phân tích theo trình tự:

1. **Xác định cgroup:** tìm PID của tiến trình và đọc `/proc/<pid>/cgroup` để xác định nhóm đang áp dụng.
2. **Xác định phiên bản:** kiểm tra hệ thống đang dùng cgroup v1, v2 hay hybrid để chọn đúng giao diện.
3. **Kiểm tra controller và giới hạn:** đọc `cpu.max`, `cpu.weight`, `memory.high`, `memory.max`, `memory.swap.max`, `io.max` nếu các tệp tồn tại.
4. **Đọc accounting:** xem `cpu.stat`, `memory.current`, `memory.stat`, `memory.events` và `io.stat`.
5. **Đối chiếu triệu chứng:** CPU throttling với latency; memory events với OOM/restart; I/O bytes và queue với độ trễ lưu trữ.
6. **Kiểm tra cấp cha:** giới hạn của cgroup cha có thể làm nhóm con bị hạn chế dù giới hạn trực tiếp của nhóm con còn rộng.
7. **Kiểm tra tài nguyên host:** CPU toàn máy, áp lực bộ nhớ, swap, thiết bị block và workload khác có thể ảnh hưởng.
8. **Điều chỉnh có kiểm soát:** thay đổi một giới hạn hoặc weight, đo lại cùng workload và theo dõi ảnh hưởng đến các nhóm khác.

Một giới hạn tài nguyên có thể là chính sách đúng để bảo vệ node. Mục tiêu điều tra là xác định giới hạn nào đang tác động, liệu nó có phù hợp với nhu cầu dịch vụ hay không và thay đổi nào tạo ra đánh đổi tốt nhất giữa độ trễ, thông lượng và mức cô lập.

## Ghi nhớ

cgroup là cơ chế Linux để nhóm tiến trình theo cấu trúc phân cấp, kế toán và kiểm soát tài nguyên. Accounting cho biết nhóm đã dùng bao nhiêu; weight phân phối tương đối khi có tranh chấp; quota hoặc max đặt giới hạn. Trong cgroup v2, `cpu.stat`, `cpu.weight` và `cpu.max` giúp phân tích CPU; `memory.current`, `memory.high`, `memory.max`, `memory.events` và các tệp swap giúp phân tích bộ nhớ; `io.stat`, `io.weight` và `io.max` giúp theo dõi và điều tiết block I/O. Giới hạn của nhóm con còn chịu ảnh hưởng từ nhóm cha. Runtime container và Kubernetes thường ánh xạ cấu hình tài nguyên xuống cgroup, trong khi namespaces và các cơ chế khác đảm nhiệm những khía cạnh cô lập riêng. Khi chẩn đoán, cần đọc đúng phiên bản cgroup, kết hợp accounting với giới hạn và đối chiếu triệu chứng ứng dụng cùng trạng thái host.
