# Đánh giá chi phí thu thập và ảnh hưởng đến ứng dụng

Continuous Profiler giúp tìm những đoạn code tiêu thụ CPU, cấp phát bộ nhớ hoặc gây chờ. Để dùng lâu dài trong vận hành, đội kỹ thuật cần biết dữ liệu đó tốn gì và ảnh hưởng thế nào đến ứng dụng đang phục vụ người dùng.

“Chi phí” có ít nhất ba phần: phí dịch vụ Datadog, tài nguyên dùng để thu/gửi profiles và tác động lên latency, throughput hoặc độ ổn định. Ba phần này liên quan nhưng không có cùng đơn vị đo.

Bài học thuộc chương **Profiling liên tục** của module Datadog. Bạn sẽ thiết kế phép đo overhead, ước lượng lượng dữ liệu thu thập, đọc các yếu tố chi phí và quyết định phạm vi profiling dựa trên bằng chứng.

## 1. Tách các nhóm chi phí trước khi đo

| Nhóm | Thành phần cần xem | Ví dụ câu hỏi |
| --- | --- | --- |
| Phí dịch vụ | Gói sản phẩm, đơn vị metering, usage và hợp đồng | Bật thêm phạm vi này làm thay đổi đơn vị tính phí nào? |
| Tài nguyên ứng dụng | CPU, bộ nhớ, threads, hoạt động runtime | Profiler dùng thêm bao nhiêu tài nguyên trên process? |
| Tài nguyên collection | Agent/collector, network, buffer, retry | Đường gửi dữ liệu có tạo tải hoặc lỗi không? |
| Tác động người dùng | p95/p99, errors, throughput, saturation | Service có còn đáp ứng SLO không? |
| Chi phí vận hành | Triển khai, nâng SDK, phân tích, lưu bằng chứng | Dữ liệu có đủ giá trị để đội thực sự dùng không? |

Datadog mô tả Continuous Profiler là công cụ có tác động thấp cho môi trường production, nhưng điều đó không thay thế phép đo trên workload của service. [Nguồn: Continuous Profiler](https://docs.datadoghq.com/profiler/).

Không dùng một con số overhead chung làm cam kết cho mọi runtime, kiểu profile và deployment. Một service có hàng trăm threads, một worker có nhiều process và một container nhỏ có thể có đặc điểm rất khác nhau.

## 2. Đo overhead tăng thêm của profiler, không trộn với APM

Muốn đánh giá phần tăng thêm do profiling, baseline và target nên giữ nguyên những thành phần khác:

```text
A — baseline:
Ứng dụng + cùng SDK/tracer + cùng tracing config
Profiler tắt

B — target:
Ứng dụng + cùng SDK/tracer + cùng tracing config
Profiler bật với bộ profile types đã ghi
```

Nếu A không có tracer còn B vừa thêm tracer vừa bật profiler, kết quả là tác động tổng hợp của nhiều thay đổi. Không gọi toàn bộ chênh lệch đó là profiler overhead.

Các yếu tố nên giữ tương đương:

- Cùng mã ứng dụng, runtime và SDK version.
- Cùng resource limits và loại instance.
- Cùng request mix, payload size và tốc độ tải.
- Cùng tracing/logging/sampling ngoài phần đang thử.
- Cùng trạng thái warm-up, cache và hoạt động nền.
- Cùng phạm vi process/instances khi đọc metrics.

Một phép đo tốt ghi rõ điều gì đã được giữ giống nhau và điều gì chưa kiểm soát được. Không cần làm thí nghiệm hoàn hảo mới bắt đầu; cần biết giới hạn của kết quả.

## 3. Những hoạt động tạo overhead

Một mô hình để suy luận:

```text
Tài nguyên profiling
≈ phần cố định theo process
  + hoạt động lấy samples
  + thu/giải mã stacks và metadata
  + tổng hợp, encode và nén
  + buffer và gửi dữ liệu
```

Đây là mô hình đánh giá, không phải công thức nội bộ bảo đảm của Datadog.

Những yếu tố thường cần kiểm tra gồm số process, số threads, độ sâu stack, loại profile, mức allocations/exceptions và lượng dữ liệu được ghi nhận.

Tài liệu .NET profiler nêu chi phí CPU/memory cố định theo ứng dụng và lưu ý ảnh hưởng tương đối lớn hơn ở container nhỏ. Bật profiler ở nhiều process trên cùng host làm tổng tài nguyên tăng theo phạm vi đó. [Nguồn: .NET Profiler — Reduce overhead](https://docs.datadoghq.com/profiler/profiler_troubleshooting/dotnet/#reduce-overhead-when-using-the-profiler).

Vì vậy, đếm “số service” chưa đủ để ước lượng. Một service có 40 worker processes có thể khác rất nhiều một service chỉ có một process, dù cùng được gắn một service tag.

## 4. Xác định ngân sách tác động trước khi chạy thử

Đội vận hành nên đặt tiêu chí dựa trên SLO và headroom của chính service:

| Đại lượng | Cách đặt tiêu chí |
| --- | --- |
| CPU | Mức tăng tuyệt đối và mức tăng trên mỗi đơn vị công việc |
| Bộ nhớ | RSS/working set, native memory, peak và khoảng cách tới limit |
| Latency | p95/p99 theo endpoint quan trọng |
| Errors | Không tạo nhóm lỗi hoặc restart mới |
| Throughput | Không giảm khả năng hoàn tất tải mục tiêu |
| Collection | Không có lỗi upload kéo dài hoặc collector quá tải |
| Giá trị dữ liệu | Có profile đọc được cho câu hỏi điều tra |

Ví dụ một đội có thể đặt giới hạn riêng cho thử nghiệm, nhưng các giá trị đó cần được ghi là **ngân sách của đội**, không phải chuẩn chung của Datadog.

Không chỉ kiểm tra trung bình toàn service. Một endpoint hiếm nhưng quan trọng có thể tăng tail latency dù average latency gần như giữ nguyên.

Cũng cần xét headroom. Tăng thêm 0,04 core trên process đang dùng 0,20 core khác với tăng 0,04 core trên process đã gần quota 1 core. Khả năng chạm giới hạn và ảnh hưởng lên queueing có thể khác nhau.

## 5. Tính CPU overhead bằng cả số tuyệt đối và tương đối

Với hai lần đo cùng workload:

```text
CPU tăng tuyệt đối = CPU_B - CPU_A

CPU overhead tương đối
= (CPU_B - CPU_A) / CPU_A × 100%
```

Ví dụ giả định:

| Đại lượng | A | B |
| --- | ---: | ---: |
| CPU trung bình | 0,80 core | 0,88 core |
| CPU quota | 1 core | 1 core |

Kết quả:

```text
Tăng tuyệt đối: 0,08 core
Tăng tương đối so với baseline: 10%

Theo quota 1 core:
A dùng 80%, B dùng 88%
Chênh lệch là 8 điểm phần trăm của quota
```

“10% CPU overhead” và “tăng 8 điểm phần trăm quota” là hai cách mô tả khác nhau. Không viết chúng như cùng một số.

Với service gần như idle:

```text
A: 0,002 core
B: 0,006 core

Tăng tương đối: 200%
Tăng tuyệt đối: 0,004 core
```

Con số tương đối rất lớn nhưng lượng CPU thêm nhỏ. Vì vậy, luôn giữ cả hai cách đo và trạng thái workload.

Khi workload không bằng nhau, bổ sung chỉ số phù hợp:

```text
CPU-seconds trên mỗi request hoàn tất
= tổng CPU-seconds của tập process / số request tương ứng
```

Đảm bảo tử số và mẫu số cùng phạm vi. Nếu B hoàn tất ít request hơn, CPU trung bình thấp hơn không tự chứng minh profiler ít ảnh hưởng.

## 6. Bộ nhớ, GC và tail latency cần đo riêng

Một bảng quan sát giả định:

| Chỉ số | A | B | Điều cần diễn giải |
| --- | ---: | ---: | --- |
| RSS trung bình | 300 MiB | 330 MiB | Tăng 30 MiB, không chỉ heap |
| RSS peak | 380 MiB | 440 MiB | Có thể quan trọng hơn trung bình khi gần limit |
| p95 | 120 ms | 126 ms | Tăng 5% trong mô hình |
| p99 | Ghi thực tế | Ghi thực tế | Cần đủ requests và phép đo phù hợp |
| Errors/restarts | Ghi thực tế | Ghi thực tế | Kiểm tra độ ổn định |

Nếu chỉ theo dõi managed heap, có thể bỏ sót native memory hoặc buffers. Nếu chỉ theo dõi RSS, lại khó biết phần tăng đến từ runtime, workload hay profiler.

Nên xem cùng thời gian:

- Heap/native memory hoặc working set phù hợp runtime.
- GC frequency và pause time nếu có.
- Threads/goroutines/process count.
- CPU throttling hoặc dấu hiệu saturation.
- Latency và số request hoàn tất.
- Restart/OOM hoặc lỗi mới.

Một correlation thời gian chưa đủ kết luận nhân quả. Ví dụ, bật profiler cùng lúc với một đợt traffic tăng sẽ làm cả memory và latency thay đổi; cần đối chứng hoặc lặp lại.

Cũng không dùng một percentile được tính từ quá ít requests để khẳng định p99 ổn định. Ghi số quan sát, request mix và độ biến động của các lần thử.

## 7. Một chỉ số tăng chưa chắc là công việc tăng

Với Node.js, tài liệu Datadog giải thích profiler có thể đánh thức event loop đang idle để lấy samples. Điều này làm Event Loop Utilization nhìn cao hơn trong khi CPU vẫn thấp; cần kiểm tra cùng latency và workload thay vì kết luận chỉ từ ELU. [Nguồn: Node.js Profiler — Event loop usage](https://docs.datadoghq.com/profiler/profiler_troubleshooting/nodejs/#high-event-loop-usage-observed-after-enabling-nodejs-profiler).

Từ ví dụ đó, áp dụng một nguyên tắc chung: trước khi đánh giá thay đổi, hiểu chỉ số đang đo gì và profiler tác động thế nào tới cách quan sát.

Hai tình huống khác nhau:

| Quan sát | Cách tiếp cận |
| --- | --- |
| Chỉ một chỉ số runtime đổi, CPU/latency ổn định | Kiểm tra ý nghĩa đo và cơ chế lấy mẫu |
| CPU, throttling và tail latency cùng tăng | Ưu tiên đo thêm và thử giảm đúng phần profiling |

Không dùng lời giải thích cho Node.js để bỏ qua mọi dấu hiệu tăng overhead ở runtime khác. Cần bằng chứng của process và SDK đang dùng.

Nếu phải tạm tắt một feature để chẩn đoán, giữ nguyên các feature còn lại và ghi rõ dữ liệu điều tra nào bị mất trong lần thử đó.

## 8. Loại profile và mức chi tiết là những nút điều chỉnh khác nhau

Không phải profile type nào cũng có cùng chi phí hoặc cùng giá trị điều tra.

| Nhu cầu | Dữ liệu muốn giữ | Điều cần cân nhắc |
| --- | --- | --- |
| Tìm CPU hotspots | CPU profile | Độ ổn định và độ phủ samples |
| Điều tra chờ | Wall time/lock/block phù hợp | Số threads, cơ chế runtime và overhead riêng |
| Tìm allocation churn | Allocation data | Mức cấp phát của workload |
| Điều tra exception-heavy code | Exception data | Số exception và mức lấy mẫu |
| Nối request tới code | Timeline/endpoint/hotspots integration | Chi phí và giá trị correlation |

Tài liệu Profile Types có các lưu ý theo runtime, chẳng hạn block profiling trong Go có thể tạo overhead đáng chú ý ở workload production. Vì vậy, bộ profile types cần được lựa chọn có mục đích. [Nguồn: Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

Tăng sampling distance thường làm ít samples hơn và giảm độ chi tiết; thay upload interval lại tác động vào nhịp tổng hợp/gửi. Không mặc định kéo dài chu kỳ upload sẽ giảm tương ứng công việc lấy mẫu.

Các tùy chọn cụ thể khác nhau theo SDK. Trước khi thay, ghi tên setting, đơn vị, phạm vi và version; không chuyển nguyên một biến của .NET hoặc PHP sang Java rồi coi nó có hiệu lực.

## 9. Ví dụ điều chỉnh có mục đích theo runtime

PHP profiler có các tùy chọn bật/tắt allocation, exception và timeline data, cùng sampling distance cho allocations/exceptions. Tài liệu nêu tăng distance có thể giảm hoạt động thu thập nhưng cũng giảm granularity. [Nguồn: PHP Profiler — Reduce overhead](https://docs.datadoghq.com/profiler/profiler_troubleshooting/php/).

Một thí nghiệm hợp lý cho workload PHP allocation-heavy:

1. Đo baseline với cấu hình profiling hiện tại.
2. Chỉ thay sampling distance của allocation.
3. Chạy lại cùng workload.
4. Đo CPU/memory/latency.
5. Kiểm tra profile còn chỉ ra được allocation hotspot cần tìm không.

Nếu chi phí giảm nhưng profile không còn đủ thông tin để trả lời câu hỏi, đó là một trade-off cần ghi rõ.

Với .NET, có thể giới hạn process được profile và đánh giá riêng wall-time profiling theo hướng dẫn runtime. Với Node.js, hướng dẫn có cách tạm tắt các thành phần nâng cao để khoanh vùng nguồn overhead. [Nguồn: .NET profiling overhead](https://docs.datadoghq.com/profiler/profiler_troubleshooting/dotnet/), [Node.js profiling features](https://docs.datadoghq.com/profiler/profiler_troubleshooting/nodejs/).

Không bắt đầu bằng cách tắt mọi profile types rồi kết luận overhead đã tốt. Mục tiêu là giữ tập dữ liệu đủ hữu ích với chi phí phù hợp.

## 10. Ước lượng lượng dữ liệu gửi

Một mô hình đơn giản cho network volume:

```text
Volume trong một khoảng
≈ số process được profile
  × số lần upload mỗi process
  × payload trung bình thực gửi
```

Ví dụ hoàn toàn giả định:

- 10 process hoạt động suốt ngày.
- Mỗi process gửi một payload mỗi phút.
- Payload sau nén trung bình 400 KiB.
- Chưa tính retry và protocol overhead.

Kết quả:

```text
Số uploads/process/ngày = 24 × 60 = 1.440

Volume/process/ngày
= 1.440 × 400 KiB
= 576.000 KiB
= 562,5 MiB

10 process:
5.625 MiB/ngày ≈ 5,49 GiB/ngày
```

Đây là phép ước lượng network của mô hình, không phải định mức payload Datadog hay công thức tính phí dịch vụ.

Để thay số giả bằng số đo:

- Xác định payload trên wire hay file chưa nén.
- Xác định exporter của app hay Agent đang gửi.
- Tính thêm retry/failed upload khi có.
- Ghi process count và thời gian sống thực tế.
- Tránh cộng hai lần cùng dữ liệu khi đo ở cả app và Agent.

Dữ liệu truyền ít không chứng minh chi phí CPU thấp; profiler vẫn có thể đang lấy mẫu và tổng hợp trước khi nén.

## 11. Đếm process, containers và hosts riêng

Tài nguyên runtime thường chịu ảnh hưởng theo số process và workload, trong khi phí dịch vụ có thể được meter theo những đơn vị khác.

Ví dụ:

```text
Một host
  -> bốn containers
     -> mỗi container có nhiều worker processes
```

Số process không bằng số containers, và số containers không bằng số hosts. Không dùng một con số để thay tất cả đơn vị trong bảng chi phí.

Tài liệu billing hiện tại trình bày Continuous Profiler trong APM Enterprise; trang pricing cũng mô tả metering cho Continuous Profiler theo host/container tùy sản phẩm và điều khoản áp dụng. Cần đối chiếu đúng gói và hợp đồng của tổ chức. [Nguồn: APM Billing](https://docs.datadoghq.com/account_management/billing/apm_tracing_profiler/), [Pricing — Continuous Profiler](https://docs.datadoghq.com/account_management/billing/pricing/#continuous-profiler).

Một bản kiểm tra billing cần ghi:

| Trường | Nội dung cần xác nhận |
| --- | --- |
| SKU/gói | Profiling nằm trong entitlement nào? |
| Đơn vị metering | Host, container hoặc đơn vị thực tế của hợp đồng |
| Phạm vi bật | Nhóm ứng dụng/nền tảng nào bắt đầu được profile? |
| Cách tổng hợp usage | Theo cách tính của plan đang dùng |
| Commit/allowance | Phần đã bao gồm và phần phát sinh |
| Đơn giá | Theo hợp đồng/site/chu kỳ thanh toán hiện tại |

Không suy “giảm payload 30% thì hóa đơn giảm 30%”. Nếu đơn vị tính phí là host/container coverage, giảm bytes có thể giảm network nhưng chưa thay đổi đơn vị billable.

Bài học không chốt một mức giá niêm yết; phép tính tiền thực tế phải sử dụng usage và điều khoản đã xác nhận.

## 12. Tác động lên capacity có thể không tuyến tính

Một tăng nhỏ về tài nguyên có thể làm thay đổi số replicas cần dùng khi service gần giới hạn.

Mô hình giả định:

| Đại lượng | Không profiling | Có profiling |
| --- | ---: | ---: |
| Capacity/replica ở điều kiện SLO đã thử | 120 request/s | 110 request/s |
| Tải cần phục vụ | 480 request/s | 480 request/s |

Phép tính đơn giản:

```text
Không profiling: ceil(480 / 120) = 4 replicas
Có profiling:   ceil(480 / 110) = 5 replicas
```

Trong mô hình, capacity/replica giảm khoảng 8,3% nhưng số replicas tăng từ 4 lên 5, tức 25%. Đây là hệ quả của ngưỡng và làm tròn; không phải dự báo cho mọi hệ thống.

Thực tế còn có headroom, autoscaling policy, traffic bursts và phân bố request. Vì vậy, cần xem cùng capacity/SLO thay vì chỉ chuyển phần trăm CPU overhead thành phần trăm hạ tầng.

Ngược lại, nếu hệ thống còn nhiều headroom, phần CPU tăng nhỏ có thể chưa làm thay đổi số instances. Giá trị đó vẫn cần ghi trong đánh giá tài nguyên dù chưa tạo thêm máy.

## 13. Thiết kế phép đo A/B và rollout theo bằng chứng

Một quy trình có thể dùng cho service:

### Bước 1 — Ghi cấu hình và xác nhận profiler hoạt động

Lưu SDK/runtime, engine, profile types, resource limits và đường gửi. Trong B, xác nhận có profiles đúng service/env/version; nếu profiler không thực sự chạy, số overhead thấp không có ý nghĩa.

### Bước 2 — Chạy baseline đủ ổn định

Giữ tracing và metrics cần đo hoạt động. Chạy sau warm-up với request mix đã biết. Ghi cả tải gửi vào và số request hoàn tất.

### Bước 3 — Chạy target cùng điều kiện

Bật đúng bộ profiling đã chọn. Không đồng thời nâng runtime, đổi cache hoặc thêm một nhóm logs debug ngoài mục đích phép thử.

### Bước 4 — Lặp lại có kiểm soát

Nếu chênh lệch nhỏ so với biến động tự nhiên, cần thêm bằng chứng. Có thể lặp các cửa sổ A/B hoặc dùng nhóm đối chứng phù hợp.

Ghi rõ sự kiện nền như deploy, GC lớn, autoscaling hoặc dependency chậm. Không chỉ chọn một cửa sổ thuận lợi để báo cáo.

### Bước 5 — Đo collector và độ hữu ích của dữ liệu

Kiểm tra Agent/collector CPU, memory, upload failures, network và profile readability. Đo ứng dụng mà bỏ qua collection có thể bỏ sót chi phí chuyển sang process khác.

### Bước 6 — Mở rộng canary theo tiêu chí đã đặt

Chọn một phạm vi đại diện, theo dõi cả giờ tải cao và trạng thái ít tải. Ghi quyết định giữ, giảm feature, tăng tài nguyên hoặc quay lại cấu hình trước.

Không coi canary rất nhỏ là đại diện cho mọi service/runtime. Các worker nhiều process hoặc container rất nhỏ có thể cần một phép đánh giá riêng.

## 14. Bảng ghi kết quả và quyết định

| Chỉ số | A | B | Chênh lệch | Giới hạn/ghi chú |
| --- | --- | --- | --- | --- |
| Request rate gửi vào | Điền thực tế | Điền thực tế | Điền thực tế | Request mix |
| Throughput hoàn tất | Điền thực tế | Điền thực tế | Điền thực tế | Errors/retries |
| CPU tuyệt đối | Điền thực tế | Điền thực tế | Điền thực tế | Process coverage |
| CPU/work unit | Điền thực tế | Điền thực tế | Điền thực tế | Mẫu số |
| RSS/working set | Điền thực tế | Điền thực tế | Điền thực tế | Peak và limit |
| p95/p99 | Điền thực tế | Điền thực tế | Điền thực tế | Số quan sát |
| GC/throttling | Điền thực tế | Điền thực tế | Điền thực tế | Phạm vi runtime |
| Agent/collector | Điền thực tế | Điền thực tế | Điền thực tế | Tải toàn host |
| Upload volume/errors | Điền thực tế | Điền thực tế | Điền thực tế | Retry |
| Profile hữu ích | Không áp dụng | Điền thực tế | Không áp dụng | Câu hỏi trả lời được |
| Billable coverage | Điền thực tế | Điền thực tế | Điền thực tế | Đơn vị hợp đồng |

Phần kết luận nên trả lời:

```text
Cấu hình profiling được đánh giá:
Phạm vi workload:
Ngân sách tác động:
Kết quả đã xác nhận:
Giá trị điều tra thu được:
Điều còn chưa chắc chắn:
Quyết định và phạm vi rollout:
Điều kiện dừng/quay lại:
Người chịu trách nhiệm và ngày xem lại:
```

Một kết quả hợp lệ có thể là “CPU profile đạt mục tiêu, allocation profiling cần thử sampling distance khác”. Không bắt buộc mọi feature cùng có chung quyết định.

## 15. Tách overhead đo được với lợi ích tối ưu code

Profiler có thể giúp tìm một lỗi hiệu năng rồi giảm tài nguyên ứng dụng, nhưng cần tách hai phép đánh giá:

1. Profiler tự thêm bao nhiêu chi phí?
2. Thay đổi code được profiler gợi ý tiết kiệm bao nhiêu?

Ví dụ giả định theo cùng một workload:

| Trạng thái | Chi phí CPU tương đối trong mô hình |
| --- | ---: |
| Code cũ, không profiling | 100 |
| Code cũ, có profiling | 108 |
| Code mới, không profiling | 80 |
| Code mới, có profiling | 86,4 |

Mô hình giả định profiling tăng 8% tương đối trên cả hai phiên bản. Code mới có profiling dùng ít CPU hơn code cũ không profiling:

```text
(86,4 - 100) / 100 = -13,6%
```

Điều đó không làm overhead của profiler bằng 0; chi phí thu vẫn tồn tại, trong khi lợi ích từ sửa code lớn hơn trong mô hình.

Không ghi khoản tiết kiệm dự kiến thành kết quả đã đạt. Lợi ích cần được đo sau thay đổi trên workload tương ứng, cùng latency, correctness và capacity.

Giá trị còn có thể nằm ở thời gian điều tra giảm hoặc tìm được nguyên nhân của một sự cố hiếm. Nếu đội muốn tính lợi ích vận hành, ghi rõ cách đo thay vì chỉ dùng một lời khẳng định chung “profiler giúp tiết kiệm”.

## 16. Bài thực hành và tự đánh giá

Chọn một service lab đã có tracing và một workload có thể lặp lại.

1. Ghi bộ profile types và mục tiêu điều tra.
2. Đặt ngân sách tác động cho CPU, memory và SLO của bài thử.
3. Chạy A với profiler tắt, giữ tracing như cũ.
4. Chạy B với profiler bật và xác nhận profiles đã tới.
5. Đo cùng các chỉ số, cùng phạm vi thời gian/process.
6. Lặp lại nếu chênh lệch còn nằm trong biến động tự nhiên.
7. Thử một điều chỉnh profiling có mục đích nếu cần.
8. Kết luận bằng số đo và phần dữ liệu còn đủ để điều tra.

Hãy giải thích các tình huống sau:

- CPU tăng 200% ở service idle nhưng chỉ tăng 0,004 core: cần xem thêm gì?
- Payload giảm một nửa nhưng billable hosts không đổi: vì sao hai kết quả có thể cùng đúng?
- Profile không được nạp và overhead gần 0: vì sao phép thử chưa đạt?
- Số process tăng gấp nhiều lần trong một container: vì sao phải đo lại?
- p95 giữ nguyên nhưng p99 và restart tăng: có đủ cơ sở rollout không?
- Tắt một profile type làm tài nguyên giảm nhưng mất dữ liệu cần điều tra: quyết định nên ghi thế nào?

Bạn đã đạt mục tiêu khi có thể trình bày riêng phí dịch vụ, chi phí tài nguyên và ảnh hưởng tới người dùng, rồi nối chúng với giá trị điều tra thực tế. Cách đánh giá đó giúp triển khai Continuous Profiling trong phạm vi phù hợp, giữ dữ liệu hữu ích và kiểm soát tác động lên ứng dụng.