# Live Processes và phân tích tiến trình sử dụng tài nguyên

Khi một host tăng CPU hoặc một container gần hết bộ nhớ, biểu đồ tổng chỉ cho biết nơi đang chịu áp lực. Live Processes giúp đi tiếp đến câu hỏi: tiến trình nào sử dụng tài nguyên, thuộc workload nào, bắt đầu từ lúc nào và thay đổi ra sao khi hệ thống chậm hoặc lỗi?

Trong bài này, bạn sẽ bật thu thập process theo môi trường, thu hẹp phạm vi điều tra, đọc CPU và bộ nhớ đúng ngữ cảnh, rồi liên kết với container, logs và traces. Mục tiêu là tạo bằng chứng cho quyết định vận hành, thay vì xử lý tiến trình chỉ vì nó đang đứng đầu danh sách.

## 1. Đặt Live Processes vào đúng lớp quan sát

Một dịch vụ có thể chạy nhiều tiến trình trên nhiều host hoặc container. Mỗi lớp trả lời một câu hỏi khác nhau:

| Lớp quan sát | Câu hỏi chính | Ví dụ |
|---|---|---|
| Host | Máy có đang thiếu tài nguyên chung không? | CPU bận, RAM khả dụng giảm |
| Container hoặc pod | Workload bị giới hạn hoặc chia tài nguyên thế nào? | Memory limit, CPU throttling |
| Process | Tiến trình nào đang dùng tài nguyên? | JVM, worker, sidecar |
| Runtime | Tài nguyên được dùng bên trong runtime ra sao? | Heap, GC, threads |
| Trace | Yêu cầu cụ thể mất thời gian ở đâu? | Gọi dependency chậm |
| Profile | Hàm hoặc stack nào tiêu tốn tài nguyên? | CPU hotspot, allocation |
| Log | Sự kiện hoặc lỗi gì xảy ra? | Retry, timeout, exception |

Live Processes không tự thay thế profiler hay runtime metrics. Nó giúp tìm đúng tiến trình và bối cảnh để chọn công cụ tiếp theo.

Ví dụ, host chạy checkout, tác vụ backup và Agent. Host CPU tăng không đồng nghĩa checkout dùng CPU nhiều. Nếu backup chiếm phần tăng thêm, hướng điều tra khác với trường hợp JVM checkout đang xử lý GC liên tục.

### Nhận diện một tiến trình

Ghi ít nhất những thông tin quan sát được:

- Host hoặc node.
- Container/pod nếu có.
- PID.
- Thời điểm khởi động.
- Command hoặc executable.
- User và tags sẵn có.
- Thời gian quan sát.

PID có thể được tái sử dụng. Hai ảnh chụp cách nhau nhiều giờ cùng PID chưa đủ chứng minh đó là cùng một vòng đời tiến trình.

Trong container, PID nhìn từ namespace của container có thể khác PID nhìn từ host. Đối chiếu thêm container, executable và thời gian bắt đầu trước khi kết luận dữ liệu trùng hoặc sai.

## 2. Điều kiện thu thập và quyền xem

Cần có Agent hoạt động, tính năng phù hợp với tài khoản, quyền xem dữ liệu và cấu hình cho phép thu thập process trong môi trường triển khai.

Trước khi cấu hình, xác định:

| Điều kiện | Cách xác nhận |
|---|---|
| Agent đúng host/node | Hostname và tags khớp workload |
| Thu thập process được bật | Cấu hình hiệu lực và Agent status |
| Agent nhìn thấy phạm vi process cần thiết | Môi trường host/container và quyền tương ứng |
| Dữ liệu gửi thành công | Chẩn đoán endpoint, lỗi gửi và queue |
| Tài khoản xem được tính năng | Quyền và khả năng sản phẩm trong organization |
| Metadata đủ để lọc | Tags thực tế xuất hiện trong dữ liệu |

Cấu hình Agent còn phụ thuộc infrastructure mode và phiên bản. Việc chọn mode kiểm soát hành vi Agent, không tự thay đổi quyền sử dụng sản phẩm của organization. [Configure Agent infrastructure modes](https://docs.datadoghq.com/agent/configuration/infrastructure-modes/).

Không dùng việc “đã thấy host metrics” làm bằng chứng process collection đã bật. Đây là các phần thu thập cần kiểm tra riêng.

## 3. Bật thu thập theo cách Agent được triển khai

### Agent trên Linux hoặc Windows

Trong cấu hình chính của Agent, phần bật thu thập có dạng:

```yaml
process_config:
  process_collection:
    enabled: true
```

Sau thay đổi, khởi động lại Agent theo cơ chế quản lý dịch vụ đang dùng. Biến môi trường có thể ghi đè file cấu hình. [Cấu hình Live Processes](https://docs.datadoghq.com/infrastructure/process/).

Đây là đoạn cấu hình để hợp nhất vào file hiện có, không phải toàn bộ file `datadog.yaml`. Không tạo hai khóa `process_config` cạnh tranh trong cùng cấu hình.

### Datadog Operator trên Kubernetes

Nếu Agent được Operator quản lý, cập nhật cấu hình tại nguồn quản lý thay vì sửa trực tiếp file trong Pod:

```yaml
spec:
  features:
    liveProcessCollection:
      enabled: true
```

Operator cũng có các lựa chọn xử lý process arguments. Đối chiếu schema của phiên bản đang triển khai. [Configure the Datadog Operator](https://docs.datadoghq.com/containers/datadog_operator/configuration/).

Đoạn trên chỉ minh họa phần cần hợp nhất vào tài nguyên hiện có. Credentials và các cấu hình Agent khác tiếp tục được quản lý theo triển khai thực tế.

### Helm, Docker và các môi trường khác

Dùng hướng dẫn đúng loại triển khai. Một cấu hình Helm không thể đặt nguyên vào `datadog.yaml`; biến môi trường của container cũng phải được đưa đến đúng container Agent.

Với Agent chạy trong container, cần xác định những gì Agent thực sự nhìn thấy. Nếu chỉ quan sát được namespace hoặc metadata hạn chế, bật một cờ thu thập chưa đủ để có đầy đủ dữ liệu host.

### Đọc trạng thái trên Agent mới

Trên Linux, từ Agent 7.65.0, thu thập container/process mặc định có thể chạy trong core Agent. Hãy kiểm tra phần `Process Component`; không chỉ tìm một tiến trình `process-agent` riêng. [Optimized process collection footprint](https://docs.datadoghq.com/infrastructure/process/#optimized-process-collection-footprint).

Khi kiểm tra status, chú ý thời gian thu thập gần nhất, số process, queue và lỗi gửi nếu các trường đó xuất hiện trong phiên bản đang dùng.

Một kiểm chứng kỹ thuật đủ rõ là: cấu hình hiệu lực đã bật, collector đang chạy, dữ liệu cập nhật và có thể tìm đúng một tiến trình thử. Chỉ thấy một dòng `enabled: true` trong file chưa đáp ứng cả chuỗi đó.

## 4. Bắt đầu tìm kiếm bằng một câu hỏi cụ thể

Ví dụ câu hỏi điều tra:

> Trong khoảng checkout tăng độ trễ, tiến trình nào trên các instance bị ảnh hưởng tăng CPU hoặc RSS khác với nhóm còn lại?

Chọn đúng khoảng thời gian và phạm vi trước khi sắp xếp. Nếu để toàn bộ organization, một tiến trình lớn không liên quan có thể luôn đứng đầu.

Có thể dùng tag filters và text search. Các truy vấn sau là ví dụ, chỉ có ý nghĩa khi dữ liệu thực tế có những tags tương ứng:

```text
env:production service:checkout
host:app-node-07
kube_namespace:payments kube_deployment:checkout
command:java
```

Tên service không phải lúc nào cũng bằng tên executable. Nhiều dịch vụ khác nhau đều có command `java` hoặc `python`. Kết hợp metadata workload để tránh gom nhầm.

Text search của Live Processes là tìm gần đúng trên command/path, không phải ngôn ngữ regex tùy ý. [Truy vấn Live Processes](https://docs.datadoghq.com/infrastructure/process/#queries).

### Thu hẹp theo từng bước

1. Chọn môi trường và thời gian sự cố.
2. Chọn dịch vụ hoặc workload.
3. Thu hẹp về host, pod hoặc container bị ảnh hưởng.
4. Xem các process tương ứng.
5. Sắp xếp theo tài nguyên đang điều tra.
6. Mở chi tiết tiến trình, đối chiếu vòng đời và đồ thị.

Nếu kết quả trống, nới từng filter để tìm điều kiện loại bỏ dữ liệu. Không bật thêm đặc quyền ngay khi chưa biết filter, thời gian hay thu thập là nguyên nhân.

### Tìm theo command chưa đủ cho vận hành lâu dài

Truy vấn `java` có thể tìm được tiến trình cần điều tra hôm nay, nhưng một monitor dựa vào đó có thể gom mọi JVM trên host ngày mai. Dùng tags ổn định khi có thể; xem danh sách khớp trước khi lưu truy vấn hoặc tạo cảnh báo.

## 5. Đọc CPU với mẫu số và thời gian rõ ràng

CPU utilization được suy ra từ CPU time trong một khoảng. Một mô hình số học hữu ích:

```text
Số lõi CPU tương đương
  = phần CPU time tăng thêm / thời gian thực trôi qua
```

Ví dụ một process dùng tổng 6 CPU-giây trong 2 giây thời gian thực:

```text
6 / 2 = 3 lõi tương đương
```

Trên host có 8 CPU logic, đó tương đương 37,5% tổng năng lực 8 CPU nếu chuẩn hóa theo host. Theo cách biểu diễn lấy 100% cho một lõi, cùng lượng sử dụng có thể được biểu diễn là 300%.

Đây là ví dụ để hiểu quy ước, không khẳng định mọi cột Datadog dùng cùng phép chuẩn hóa. Đọc tên, đơn vị và mô tả của trường đang xem trước khi so với công cụ hệ điều hành.

### Bốn câu cần trả lời khi thấy CPU cao

| Câu hỏi | Vì sao cần |
|---|---|
| Mức CPU đã chuẩn hóa theo gì? | Một lõi, toàn host hay một giới hạn khác |
| Giá trị thuộc khoảng nào? | Snapshot, trung bình hay một cửa sổ lớn |
| Process có bao nhiêu công việc? | Tải tăng có thể giải thích CPU tăng |
| Có ảnh hưởng tới dịch vụ không? | Độ trễ, lỗi, queue và throughput |

Một worker có CPU cao nhưng hoàn thành batch đúng hạn có thể đang hoạt động hiệu quả. Một API có CPU chỉ tăng vừa phải nhưng đã chạm quota container có thể đang chịu áp lực nghiêm trọng.

### Tách user CPU và system CPU khi dữ liệu có sẵn

- User CPU gợi ý thời gian chạy mã ở user space.
- System CPU gợi ý thời gian kernel thực hiện công việc thay tiến trình.
- Tổng CPU cao chưa cho biết hàm cụ thể nào là hotspot.

Nếu user CPU tăng cùng throughput, kiểm tra chi phí xử lý trên mỗi công việc. Nếu system CPU tăng bất thường, xem thêm I/O, network, syscall hoặc context switching phù hợp với workload.

Những gợi ý này giúp chọn phép kiểm chứng tiếp theo. Chúng chưa đủ để khẳng định nguyên nhân.

## 6. Phân tích bộ nhớ: RSS, virtual memory và heap

Trên Linux, RSS liên quan đến các phần bộ nhớ resident của process; virtual memory mô tả không gian địa chỉ. Tài liệu kernel cũng lưu ý một số thống kê RSS có thể không chính xác tuyệt đối tại từng thời điểm. [Linux /proc filesystem](https://www.kernel.org/doc/html/latest/filesystems/proc.html).

| Đại lượng | Cách sử dụng khi điều tra | Không nên suy ra trực tiếp |
|---|---|---|
| RSS | Theo dõi footprint resident và xu hướng | Toàn bộ là heap ứng dụng |
| Virtual memory | Hiểu không gian địa chỉ đã sử dụng/ánh xạ | Đây là lượng RAM vật lý đang bị chiếm |
| Heap used | Phân tích phần heap runtime | Tổng footprint của tiến trình |
| Container memory | Xem mức sử dụng trong phạm vi cgroup/container | Luôn bằng tổng RSS các process |
| Host memory available | Đánh giá áp lực toàn host | Một process riêng đã gây ra mọi áp lực |

Một JVM có RSS lớn hơn heap used vì còn stack, code, vùng native và các thành phần khác. Giảm heap không tự chứng minh sẽ giải quyết phần tăng RSS.

Cộng RSS của nhiều tiến trình có thể tính lặp các trang dùng chung. Vì vậy không lấy tổng đó làm phép cân đối tuyệt đối với RAM host.

### Với Windows

Tên metric và khái niệm bộ nhớ cần đối chiếu với working set, private bytes, commit và virtual size. Windows có thể thiếu bộ nhớ do áp lực RAM hoặc do chạm commit limit; hai tình huống cần quan sát khác nhau. [Windows memory metrics in Datadog](https://docs.datadoghq.com/metrics/guide/windows-memory-metrics-in-datadog/).

Không chuyển nguyên cách diễn giải bộ nhớ Linux sang Windows chỉ vì cả hai bảng đều có cột mang chữ RSS hoặc virtual.

### Quan sát xu hướng thay vì kết luận từ một đỉnh

Giả sử RSS của worker tăng từ 400 MiB lên 600 MiB trong 40 phút dưới tải tương đối ổn định:

```text
Mức tăng trung bình = (600 - 400) / 40 = 5 MiB/phút
```

Dữ liệu này cho thấy xu hướng cần điều tra. Nó chưa chứng minh memory leak. Cần phân biệt:

- Warm-up hoặc cache đạt trạng thái ổn định.
- Số công việc đang xử lý tăng.
- Bản phát hành mới thay đổi nhu cầu bộ nhớ.
- Heap tăng rồi giảm theo GC.
- Native memory tăng khi heap tương đối ổn định.
- Vòng đời process thay đổi do restart.

Nếu process restart giữa khoảng, không nối hai vòng đời thành một đường tăng liên tục rồi suy luận tốc độ rò rỉ.

## 7. Đọc tài nguyên process trong ranh giới container

Container có giới hạn tài nguyên khác với host. Trên Linux cgroup v2, CPU có thể bị giới hạn bằng quota/period; memory accounting bao gồm phạm vi rộng hơn một RSS process đơn lẻ. [Linux cgroup v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html).

Ví dụ host có 16 CPU logic, container được giới hạn tương đương 1 CPU. Process dùng gần hết 1 CPU có thể đã chạm khả năng được cấp dù host còn nhiều CPU trống.

Do đó, khi API chậm, đối chiếu:

| Lớp | Dữ liệu cần xem |
|---|---|
| Host | CPU, memory pressure, tài nguyên còn lại |
| Container | Usage, limits, throttling, restart |
| Pod/workload | Replica count, rollout, phân bố trên node |
| Process | CPU, RSS, vòng đời, số lượng |
| Dịch vụ | Latency, errors, throughput |

Đừng tăng số worker chỉ vì host còn CPU nếu container vẫn bị quota và memory limit giới hạn. Tăng đồng thời số worker có thể làm contention hoặc áp lực bộ nhớ tăng thêm.

### Main process và sidecar

Một pod có thể chứa application, proxy, log forwarder và helper. Process dùng nhiều tài nguyên nhất chưa chắc là main application.

Đối chiếu process với đúng container. Nếu proxy tăng CPU cùng lưu lượng network, hãy kiểm tra hành vi proxy trước khi điều chỉnh JVM. Nếu log forwarder tăng bộ nhớ khi log backlog tăng, nguồn áp lực cũng khác với heap leak của ứng dụng.

Container hoặc pod restart là một sự kiện vòng đời quan trọng. Khi “process biến mất”, xem trạng thái workload và sự kiện restart trước khi suy rằng process collection mất dữ liệu.

## 8. I/O, threads và open files mở rộng giả thuyết

Các trường có sẵn tùy hệ điều hành, Agent, quyền và cấu hình. Không coi cột trống là số 0.

I/O và open-files statistics của Live Processes có thể cần system-probe với process module được bật:

```yaml
system_probe_config:
  process_config:
    enabled: true
```

Đây là cấu hình thuộc `system-probe.yaml`, khác cờ process collection trong cấu hình chính. [Live Processes I/O stats](https://docs.datadoghq.com/infrastructure/process/#io-stats).

Chỉ áp dụng theo môi trường được hỗ trợ và cơ chế triển khai đã xác định. Không chép cấu hình vào sai file hoặc giả định bật process collection đã tự có toàn bộ I/O statistics.

### Cách đặt câu hỏi theo từng tín hiệu

| Tín hiệu | Giả thuyết có thể kiểm tra tiếp |
|---|---|
| Read/write tăng | Backup, flush, batch hoặc truy cập dữ liệu tăng |
| Open files tăng đều | Nguồn file/socket chưa đóng hoặc mức đồng thời tăng |
| Threads tăng | Thread pool, tải hoặc lỗi tạo thread |
| CPU thấp nhưng latency cao | Chờ I/O, lock, network hoặc thiếu tài nguyên khác |
| Context switches tăng | Nhiều runnable work hoặc cạnh tranh lập lịch |

Các tín hiệu trên có nhiều nguyên nhân. Ví dụ open files tăng khi lưu lượng tăng rồi giảm khi tải hạ có thể là hành vi bình thường. Threads tăng chưa chứng minh thread leak nếu pool đang mở rộng trong phạm vi thiết kế.

Đọc đơn vị để phân biệt tổng byte tích lũy với byte mỗi giây. Nếu là counter, việc tính rate cần xét reset khi tiến trình khởi động lại.

## 9. So sánh theo nhóm để tìm outlier

Danh sách “top CPU” hữu ích nhưng chưa đủ. Hai câu hỏi khác nhau cần hai cách tổng hợp:

| Mục tiêu | Cách nhìn phù hợp |
|---|---|
| Workload nào dùng tổng nhiều tài nguyên? | Tổng theo nhóm có ý nghĩa |
| Instance nào khác các instance còn lại? | Phân bố và outlier giữa các instance |
| Một process lớn bất thường? | Giá trị của từng process |
| Đa số process cùng tăng? | Trung bình, percentile và số lượng |
| Tổng tăng do scale-out hay mỗi process tăng? | Đối chiếu tổng, trung bình và process count |

Ví dụ:

| Thời điểm | Số worker | RSS trung bình mỗi worker | Tổng RSS minh họa |
|---|---:|---:|---:|
| Trước scale | 4 | 300 MiB | 1.200 MiB |
| Sau scale | 8 | 300 MiB | 2.400 MiB |

Tổng tăng gấp đôi vì số process tăng. Chưa có dấu hiệu footprint mỗi worker tăng.

Một ví dụ khác có 9 process dùng 200 MiB và 1 process dùng 1.200 MiB. Trung bình là 300 MiB, có thể che một outlier rất lớn. Cần xem từng process hoặc phân bố.

### Dùng CPU và RSS cùng nhau

Live Processes có scatter plot để so hai đại lượng; cần kiểm tra group và aggregation đang chọn. [Scatter plot của Live Processes](https://docs.datadoghq.com/infrastructure/process/#scatter-plot).

Một cách diễn giải minh họa:

- CPU cao, RSS tương đối ổn định: ưu tiên xem tải và CPU profile.
- RSS tăng, CPU ổn định: ưu tiên xem bộ nhớ và vòng đời công việc.
- Cả hai tăng: xem workload tăng, cache, GC hoặc thay đổi phiên bản.
- Cả hai thấp nhưng dịch vụ chậm: tìm chờ đợi và dependency.

Những vùng này chỉ phân loại hướng điều tra. Chúng không phải quy tắc chẩn đoán tự động.

## 10. Quy trình điều tra một sự cố

### Bước 1: ghi nhận ảnh hưởng

Bắt đầu từ triệu chứng dịch vụ: tăng p95 latency, lỗi, queue depth hoặc batch trễ. Chọn khoảng trước, trong và sau sự cố.

Ghi rõ múi giờ và thời điểm deploy, scale hoặc cấu hình thay đổi. Khi so dữ liệu, giữ cùng khoảng thời gian.

### Bước 2: xác định phạm vi

Sự cố xảy ra trên một host, một pod, một availability zone hay toàn dịch vụ? Lọc đúng phạm vi trước khi xem process.

Nếu chỉ một node bị ảnh hưởng, so thêm các process khác trên node đó. Nếu mọi instance cùng tăng tài nguyên sau deploy, ưu tiên so phiên bản và hành vi ứng dụng.

### Bước 3: tìm process đóng góp thay đổi

Xem CPU, RSS và các trường liên quan. Ghi nhận command, start time, container và user nếu có.

Không chỉ ghi process lớn nhất; tìm process có mức thay đổi phù hợp với thời gian sự cố.

### Bước 4: đưa ra giả thuyết có thể bác bỏ

Ví dụ:

```text
Giả thuyết:
Tác vụ nén dữ liệu chạy cùng node làm giảm CPU sẵn có cho checkout.

Bằng chứng cần:
- Tác vụ bắt đầu trước khi checkout chậm.
- CPU tác vụ tăng trong đúng khoảng.
- Node bị ảnh hưởng khác node không chạy tác vụ.
- Khi tác vụ kết thúc, triệu chứng checkout giảm trong điều kiện tải tương đương.
```

Nếu các bằng chứng không khớp, chuyển giả thuyết. Hai đường tăng cùng lúc chưa đủ kết luận quan hệ nhân quả.

### Bước 5: dùng tín hiệu bổ sung

Từ process, tiếp tục sang host/container metrics, logs, traces hoặc profile. Tìm bằng chứng giải thích cơ chế gây chậm.

### Bước 6: chọn hành động và đo lại

Hành động có thể là điều chỉnh lịch batch, giới hạn concurrency, sửa retry, tối ưu đoạn mã hoặc xử lý cấu hình tài nguyên. Chọn theo nguyên nhân đã xác định.

Sau thay đổi, đo lại cả triệu chứng dịch vụ và tài nguyên. CPU giảm nhưng throughput giảm mạnh chưa chắc là kết quả tốt.

## 11. Liên kết với traces, logs và profiles

Trong Trace View, process liên quan được gắn với host hoặc pod của service tại thời điểm request. Đây là ngữ cảnh hạ tầng, không tự chứng minh mọi CPU của process do span đó gây ra. Tính năng related processes không áp dụng cho browser và serverless traces. [Datadog Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Ví dụ điều tra checkout:

```mermaid
flowchart TD
    L[Checkout tăng latency] --> T[Trace request chậm]
    T --> P[Host/pod và process liên quan]
    P --> C[CPU, RSS và vòng đời]
    C --> A[Profile hoặc runtime metrics]
    T --> G[Logs trong cùng thời gian và context]
    A --> H[Giả thuyết về nguyên nhân]
    G --> H
```

### Trường hợp CPU tăng

Tìm profile cùng service, version và khoảng thời gian nếu đã thu profiling. So với mốc bình thường dưới tải tương đương. Profile giúp đi từ “JVM dùng CPU” đến “stack nào chiếm CPU”.

### Trường hợp bộ nhớ tăng

Đối chiếu RSS với heap used, GC, native memory nếu có, process age và số công việc đồng thời. Một biểu đồ RSS không cho biết object nào giữ bộ nhớ.

### Trường hợp CPU thấp nhưng request chậm

Xem trace có đang chờ database, HTTP dependency hoặc queue hay không. Thêm network metrics và logs timeout khi cần.

### Trường hợp tiến trình restart

Xem log trước thời điểm restart, container termination reason và sự kiện liên quan. Nếu chỉ xem tiến trình mới đang khỏe, có thể bỏ mất vòng đời gây sự cố.

Khi lưu bằng chứng, dùng liên kết truy vấn có thời gian cố định và metadata đã che thông tin nhạy cảm. Một ảnh chụp danh sách không có thời gian hoặc phạm vi rất khó dùng lại.

## 12. Hiểu độ phân giải và dữ liệu bị thiếu

Theo tài liệu hiện hành, process thường được thu ở độ phân giải 10 giây; khi thao tác trên Live Processes có thể hiển thị dữ liệu 2 giây. Dữ liệu lịch sử vẫn theo độ phân giải thông thường; chế độ realtime dừng sau 30 phút. [Real-time process monitoring](https://docs.datadoghq.com/infrastructure/process/#real-time-monitoring).

Hệ quả khi phân tích:

- Một spike rất ngắn có thể bị làm mờ khi tổng hợp.
- Process chạy ngắn có thể không xuất hiện trong snapshot.
- Một process biến mất có thể đã kết thúc, restart hoặc nằm ngoài phạm vi thu thập.
- Dữ liệu trễ hoặc thiếu không tương đương process dùng 0 CPU.

### Thứ tự kiểm tra khi không thấy dữ liệu

| Kiểm tra | Câu hỏi |
|---|---|
| Thời gian | Có đang xem đúng lúc process tồn tại không? |
| Filter | Tag hoặc text nào đã loại process? |
| Vòng đời | Workload có restart hoặc kết thúc không? |
| Agent | Collector có cập nhật, có lỗi gửi không? |
| Phạm vi | Agent có nhìn thấy namespace/process cần thiết không? |
| Quyền | Có trường bị hạn chế do quyền hệ điều hành không? |
| Tính năng | Tài khoản và cấu hình có đáp ứng không? |

Process count bằng 0 và không có dữ liệu cần được xử lý khác nhau trong cảnh báo. Một hệ thống monitoring mất đường gửi không phải bằng chứng ứng dụng đã dừng.

## 13. Phân biệt Live Processes với Process Check

Datadog còn có Processes integration, thường gọi Process Check. Nó thu metrics cho nhóm process được cấu hình, có thể dùng service checks để theo dõi số instance. Đây là cơ chế khác với bật Live Processes. [Processes integration](https://docs.datadoghq.com/integrations/process/).

| Nội dung | Live Processes | Process Check |
|---|---|---|
| Cách dùng chính | Khám phá và điều tra process | Theo dõi process được cấu hình |
| Chọn phạm vi | Query và tags trong dữ liệu process | Cấu hình instance và matching |
| Đầu ra | Trải nghiệm process và dữ liệu liên quan | Metrics/service checks của integration |
| Kiểm chứng cấu hình | Process collection và dữ liệu thực tế | Check `process` trong Agent status |
| Trùng tên “process” | Không đủ để suy cùng tính năng | Cần đọc đúng loại dữ liệu |

Không bật Process Check rồi mặc định Live Processes sẽ có dữ liệu, hoặc tìm metric `system.processes.*` rồi coi đó là bản sao nguyên trạng của mọi cột Live Processes.

Nếu một công cụ có giá trị khác công cụ kia, trước hết đối chiếu scope, đơn vị, interval, aggregation và matching. Hai nhóm process khác nhau có thể cho hai số đúng nhưng không so trực tiếp được.

## 14. Giữ xu hướng dài hạn bằng process-based metrics

Theo tài liệu hiện hành, dữ liệu Live Processes được giữ 36 giờ; process-based metrics có thể phục vụ phân tích dài hạn với thời gian giữ 15 tháng. Các metric này là custom metrics. Trước khi tạo, chọn phạm vi và dimensions có giới hạn. [Increase Process Retention](https://docs.datadoghq.com/infrastructure/process/increase_process_retention/).

Một thiết kế minh họa:

```text
Mục tiêu:
Theo dõi RSS của nhóm checkout workers trước và sau triển khai.

Filter:
Tags xác định đúng nhóm workload.

Measure:
RSS theo trường và đơn vị đã kiểm chứng.

Group by:
Environment, service, version nếu có và có ý nghĩa.

Không mặc định group by:
PID, toàn bộ command line hoặc định danh thay đổi liên tục.
```

Định nghĩa metric dựa trên tag filters được hỗ trợ; không giả định mọi fuzzy text query trong Live Processes đều chuyển nguyên sang cấu hình metric. Tags của metric cần được chọn rõ ràng. [Tạo process-based metrics](https://docs.datadoghq.com/infrastructure/process/increase_process_retention/).

### Chọn phép tổng hợp theo câu hỏi

| Câu hỏi | Đầu vào cần giữ |
|---|---|
| Tổng footprint workload | Tổng theo nhóm cùng ý nghĩa |
| Một process điển hình dùng bao nhiêu? | Phân bố hoặc trung bình kèm count |
| Có outlier bộ nhớ không? | Max hoặc percentile phù hợp |
| Sau scale tổng tăng do đâu? | Count cùng số liệu mỗi process |
| Bản phát hành thay đổi footprint không? | Nhóm version có dữ liệu so sánh tương đương |

Không dùng p99 của RSS giữa các process để mô tả p99 latency của request. Đây là hai quần thể và hai đại lượng khác nhau.

Metric tổng hợp cũng không phục hồi toàn bộ metadata process đã hết thời gian lưu. Nếu cần biên bản sự cố, lưu kết luận và liên kết bằng chứng phù hợp trong lúc điều tra.

## 15. Tạo cảnh báo đúng mục đích

Live Process Monitor đánh giá số process khớp phạm vi; nó không phải monitor CPU tự động. Datadog khuyến nghị dùng cho process sống lâu, và lưu ý process dưới 20 giây có thể làm monitor không ổn định. [Live Process Monitor](https://docs.datadoghq.com/monitors/types/process/).

### Cảnh báo về số process

Ví dụ một daemon không container hóa cần có ít nhất một instance trên từng host được chọn.

Thiết kế cần xác định:

- Process nào được khớp.
- Host nào thực sự phải chạy daemon.
- Grouping theo host hay tổng toàn nhóm.
- Cửa sổ đánh giá.
- Hành vi khi không có dữ liệu.
- Thời gian deploy hoặc bảo trì.

Nếu chỉ cảnh báo tổng số process toàn fleet, một host chạy thừa có thể che host khác thiếu. Grouping phải phản ánh yêu cầu vận hành.

### Cảnh báo về tài nguyên

Nếu mục tiêu là CPU hoặc RSS tăng kéo dài, dùng metric phù hợp và monitor trên metric đó. Đối chiếu thêm lỗi hoặc latency nếu cảnh báo cần phản ánh ảnh hưởng dịch vụ.

Một ngưỡng CPU cố định không phù hợp mọi workload. Batch worker, API ít tải và proxy network có mốc bình thường khác nhau. Đặt ngưỡng dựa trên số đo, khả năng được cấp và điều kiện có thể hành động.

Thông điệp cảnh báo nên kèm service, host/container, phạm vi thời gian và liên kết điều tra. Không đưa toàn command line vào thông báo vì có thể chứa tham số không nên chia sẻ.

## 16. Bảo vệ command arguments và metadata

Process arguments có thể chứa token, đường dẫn hoặc định danh. Scrubbing mặc định của Agent là một lớp bảo vệ, không bảo đảm nhận diện mọi bí mật theo tên tham số riêng của ứng dụng.

Với cấu hình chính, có thể bổ sung từ khóa hoặc bỏ toàn arguments khi phù hợp:

```yaml
process_config:
  process_collection:
    enabled: true
  scrub_args: true
  custom_sensitive_words:
    - partner_token
    - signing_secret
  strip_proc_arguments: true
```

Trong ví dụ này, `strip_proc_arguments: true` chọn bỏ arguments; danh sách từ khóa hữu ích khi chính sách cho phép giữ arguments đã scrub. Đây là các lựa chọn cần quyết định theo nhu cầu quan sát. [Process arguments scrubbing](https://docs.datadoghq.com/infrastructure/process/#process-arguments-scrubbing).

Trước khi triển khai rộng, kiểm chứng bằng một process thử có giá trị giả và tham số đại diện. Xem dữ liệu sau thu thập có đúng chính sách không.

Không truyền secret trên command line chỉ vì đã bật scrubbing. Dùng cơ chế quản lý secret của ứng dụng. Khi tag process theo command, chỉ trích xuất giá trị hữu hạn và không nhạy cảm.

### Quan sát footprint của chính Agent

Datadog nêu một số nguyên nhân Agent dùng nhiều tài nguyên như lượng metrics/logs lớn hoặc quá nhiều check instances. Có thể dùng Live Processes cùng Agent status để xác định thành phần liên quan. [High CPU or Memory Consumption](https://docs.datadoghq.com/agent/troubleshooting/high_memory_usage/).

Không tắt toàn bộ monitoring ngay khi thấy Agent đứng trong nhóm dùng CPU. Đo mức dùng, lượng dữ liệu và ảnh hưởng thực tế; sau đó điều chỉnh phần thu thập có nguyên nhân rõ.

## 17. Case study: checkout chậm khi batch chạy cùng node

Một dịch vụ checkout có p95 tăng từ 180 ms lên 700 ms lúc 02:00. Số request tương đối ổn định, lỗi chưa tăng. Host CPU tăng, nhưng biểu đồ toàn dịch vụ không cho biết tiến trình nào gây thay đổi.

### Quan sát ban đầu

| Dữ liệu | Quan sát giả định |
|---|---|
| Phạm vi | Hai node trong cùng nhóm workload |
| Process checkout | CPU gần mức bình thường |
| Process batch | Bắt đầu lúc 01:59, CPU tăng mạnh |
| RSS checkout | Không có xu hướng tăng đáng kể |
| Trace | Thời gian chờ xử lý tăng |
| Node khác | Không chạy batch, latency ít thay đổi |

Đây là dữ liệu bài tập, không phải kết quả đo của một hệ thống thực.

### Hình thành giả thuyết

Batch tạo cạnh tranh CPU trên các node dùng chung. Nhóm cần kiểm chứng cấu hình giới hạn, mức runnable work và tương quan với lịch chạy. Chỉ thấy batch có CPU cao chưa đủ để kết luận.

### Kiểm chứng

Ở một lần thử có kiểm soát, nhóm chuyển lịch hoặc vị trí batch theo phương án đã xác định, giữ tải checkout tương đương và so latency cùng CPU. Đồng thời xác nhận batch vẫn hoàn thành đúng hạn.

Nếu checkout cải thiện và bằng chứng khác phù hợp, giả thuyết được củng cố. Nếu không, tiếp tục tìm dependency hoặc giới hạn container.

### Kết quả cần báo cáo

Báo cáo nên nêu tiến trình, phạm vi, thời gian, ảnh hưởng dịch vụ, hành động đã thử và kết quả đối chiếu. Tránh kết luận chung “CPU cao nên restart”, vì restart có thể làm mất bằng chứng và không giải quyết cơ chế cạnh tranh.

## 18. Bài tập thực hành

Thực hiện trên môi trường học hoặc staging có quyền quản lý:

1. Xác nhận Agent đang thu process và tìm một tiến trình thử.
2. Ghi identity gồm host/container, PID, start time và command an toàn.
3. Tạo tải CPU có thời hạn bằng công cụ được môi trường cho phép.
4. Quan sát process, container và host trong cùng khoảng.
5. Tạo một batch cấp phát bộ nhớ có giới hạn hoặc dùng workload mẫu.
6. Đối chiếu RSS với metric runtime nếu có.
7. Chọn một request chậm và kiểm tra traces/logs cùng thời gian.
8. Ghi lại những trường thiếu và lý do đã xác minh.
9. Thiết kế một metric dài hạn với dimensions hữu hạn.
10. Thiết kế một monitor count hoặc tài nguyên theo đúng mục tiêu.

Không cần đẩy workload đến OOM hoặc làm gián đoạn dịch vụ để hoàn thành bài. Dùng tải có giới hạn và kết thúc theo vòng đời đã định trước.

Kết quả cần có là một bảng bằng chứng:

| Nội dung | Ghi nhận của người học |
|---|---|
| Câu hỏi điều tra | Tài nguyên nào tăng, ảnh hưởng gì |
| Phạm vi và thời gian | Host/workload, mốc quan sát |
| Identity process | PID đi cùng vòng đời và môi trường |
| Quy ước CPU/memory | Đơn vị, mẫu số, aggregation |
| Bằng chứng liên quan | Container, trace, log hoặc profile |
| Giả thuyết | Có thể kiểm chứng hoặc bác bỏ |
| Hành động tiếp theo | Có lý do và điều kiện đánh giá |
| Giới hạn dữ liệu | Độ phân giải, thiếu trường, retention |
| Kiểm soát thu thập | Arguments, tags và chi phí metric |

Một lần phân tích tốt kết nối được triệu chứng dịch vụ với đúng process và ranh giới tài nguyên, đồng thời phân biệt rõ điều đã quan sát, điều đang suy luận và phép kiểm chứng cần làm tiếp.