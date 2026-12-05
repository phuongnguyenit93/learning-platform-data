# Đánh đổi giữa throughput, độ trễ và dung lượng heap

## 1. Ba mục tiêu cần cân bằng

Garbage collector (GC) thu hồi các object trên heap không còn reachable, giúp ứng dụng tái sử dụng bộ nhớ mà không phải tự giải phóng từng object Java. Tuy nhiên, GC cũng tiêu thụ CPU, sử dụng bộ nhớ phụ trợ và có thể làm các thread ứng dụng tạm dừng hoặc bị chậm lại. Cách cấu hình heap và chọn collector vì vậy ảnh hưởng đồng thời đến năng lực xử lý, độ trễ và mức sử dụng bộ nhớ của tiến trình.

Ba mục tiêu thường được quan tâm:

- **Throughput:** số request hoặc đơn vị công việc hoàn tất trong một đơn vị thời gian. Trong GC tuning, thuật ngữ này cũng có thể chỉ tỷ lệ thời gian JVM dành cho công việc ứng dụng so với tổng thời gian ứng dụng và GC; cần nói rõ đang dùng nghĩa nào.
- **Latency:** thời gian request hoặc tác vụ hoàn tất, đặc biệt là các percentile p95/p99 và các khoảng pause dài.
- **Memory footprint:** dung lượng heap và bộ nhớ ngoài heap mà JVM/container sử dụng, cùng phần dự phòng cần thiết để tránh OOM.

Không có một cấu hình GC tối ưu cho mọi workload. Một dịch vụ batch có thể chấp nhận pause dài hơn để đạt throughput cao. Một API tương tác có thể ưu tiên p99 thấp, kể cả khi collector dùng thêm CPU cho các pha concurrent. Một container có memory limit chặt phải giữ đủ headroom cho native memory, thread stack và direct buffer thay vì dành toàn bộ giới hạn cho heap.

Mục tiêu là chọn một điểm cân bằng dựa trên SLO, workload, giới hạn container và số liệu đo. Chỉ nhìn vào thời gian pause trung bình hoặc phần trăm heap đã dùng sẽ không đủ để đưa ra quyết định.

## 2. GC tác động đến hiệu năng như thế nào?

### 2.1. Chi phí GC và throughput

GC cần CPU để xác định object còn sống, theo dõi tham chiếu, di chuyển object hoặc tái sử dụng vùng nhớ. Một số pha có thể chạy đồng thời với ứng dụng; một số pha cần dừng các mutator thread trong một khoảng thời gian (stop-the-world, STW).

Khi GC tiêu thụ nhiều CPU, phần CPU còn lại cho request giảm. Nếu CPU quota của container đã gần bão hòa, các pha concurrent có thể cạnh tranh CPU với application thread, làm throughput giảm hoặc latency tăng dù pause STW ngắn.

Throughput của ứng dụng cũng bị ảnh hưởng bởi allocation rate. Nếu ứng dụng tạo object tạm liên tục, collector phải xử lý lượng object lớn. Một số object chết rất nhanh và được thu hồi hiệu quả ở young collection; nhưng allocation quá cao vẫn làm GC xảy ra thường xuyên và tiêu thụ CPU.

### 2.2. Pause và tail latency

STW pause làm các thread ứng dụng dừng trong thời gian GC thực hiện một số công việc cần tính nhất quán. Một pause dài có thể đẩy latency của các request đang chạy lên cao, tạo hàng đợi ở phía client hoặc server và làm p99 tăng mạnh.

Không phải mọi độ trễ cao đều đến từ STW pause. Pha concurrent có thể chiếm CPU, request có thể chờ scheduler, lock, I/O hoặc connection pool. Vì vậy cần đối chiếu GC pause với request latency, CPU throttling, queue depth và thời gian xử lý dependency.

Một collector có pause ngắn hơn không nhất thiết làm mọi request nhanh hơn. Nếu nó dùng nhiều CPU concurrent hơn, ứng dụng có thể bị tranh chấp CPU kéo dài. Ngược lại, collector có throughput tốt trong batch có thể không phù hợp với yêu cầu p99 nghiêm ngặt.

### 2.3. Heap và footprint

Heap lớn hơn có thể tạo thêm khoảng trống giữa các lần thu gom, giúp ứng dụng tránh GC quá thường xuyên khi live set và allocation rate ổn định. Nhưng heap lớn cũng có thể làm tăng chi phí quản lý vùng nhớ và kích thước một số pha thu gom tùy collector, nhất là khi live set tăng; nó cũng có thể làm tăng bộ nhớ tiến trình cần giữ.

Heap nhỏ hơn có thể giảm footprint và khiến một số pha GC xử lý ít vùng nhớ hơn, nhưng nếu không đủ chỗ cho live set và allocation burst, GC có thể xảy ra dày hơn, promotion thất bại hoặc tiến trình gặp `OutOfMemoryError`.

`-Xmx` chỉ đặt giới hạn tối đa cho Java heap. Nó không giới hạn toàn bộ bộ nhớ tiến trình. Metaspace, code cache, thread stack, direct buffer, thư viện native, memory mapping, GC data structure và các agent cũng tiêu thụ bộ nhớ ngoài heap.

## 3. Hiểu các đại lượng bộ nhớ trước khi sizing

### 3.1. Heap committed, used và max

Các số liệu heap thường có ý nghĩa khác nhau:

- **Heap used:** phần heap đang được object sử dụng tại thời điểm đo.
- **Heap committed:** phần heap JVM đã cam kết với hệ điều hành để có thể dùng, dù không phải tất cả đều chứa object đang sống.
- **Heap max:** giới hạn heap tối đa JVM được phép sử dụng, thường chịu ảnh hưởng của `-Xmx` và cách JVM nhận diện giới hạn môi trường.

Không nên coi `used / max` là tỷ lệ sử dụng bộ nhớ container. Đây chỉ là tỷ lệ dùng heap so với giới hạn heap. Một tiến trình có heap used thấp vẫn có thể gần memory limit do direct memory, metaspace, thread stack hoặc native allocation.

Heap used ngay trước GC có thể cao nhưng giảm mạnh sau collection. Để ước lượng live set, hãy quan sát mức used sau các chu kỳ GC tương đương, thường là sau old/mixed collection phù hợp với collector. Một snapshot đơn lẻ không thể hiện xu hướng live set.

### 3.2. Allocation rate và live set

**Allocation rate** là tốc độ ứng dụng cấp phát object, thường đo bằng MB/s hoặc bytes/operation. **Live set** là lượng object còn reachable và cần được giữ sau khi GC thu gom các object chết.

Hai ứng dụng có cùng heap max có thể có hành vi GC rất khác:

- Ứng dụng A cấp phát 1 GB/s nhưng phần lớn object sống vài mili giây. Young collection có thể thu hồi phần lớn object.
- Ứng dụng B cấp phát 100 MB/s nhưng object được giữ lâu trong cache hoặc session. Live set có thể tăng dần và chiếm phần lớn heap.

Ứng dụng A có thể tạo nhiều GC cycle vì allocation rate cao; ứng dụng B có thể gây áp lực lên old generation vì object sống lâu. Cả hai cần cách xử lý khác nhau: giảm object tạm hoặc batch allocation ở A; kiểm soát cache, retention và vòng đời tham chiếu ở B.

### 3.3. Bộ nhớ ngoài heap

Khi lập ngân sách container, cần tính đến:

- Metaspace lưu metadata class và cấu trúc liên quan.
- Code cache lưu mã máy được JIT biên dịch.
- Thread stack, đặc biệt khi có nhiều platform thread.
- Direct buffer và bộ nhớ native do thư viện hoặc JNI cấp phát.
- GC metadata, bảng tham chiếu, cấu trúc nội bộ của JVM.
- Memory mapping, thư viện native và vùng nhớ của agent/profiler.
- Bộ nhớ của tiến trình phụ khác nếu cùng nằm trong cgroup/container.

Thread stack cần được phân biệt giữa vùng địa chỉ được reserve và phần thực tế được commit/resident. Không nên lấy `-Xss × số thread` rồi coi toàn bộ kết quả là RSS chắc chắn; nhưng đây vẫn là ước lượng hữu ích để nhận diện rủi ro khi số platform thread tăng cao.

## 4. Lập ngân sách heap trong container

### 4.1. Không dành toàn bộ memory limit cho `-Xmx`

Giả sử container có memory limit 4 GiB. Heap max 4 GiB sẽ để lại không gian gần như không có cho metaspace, code cache, thread stack, direct memory, native allocation và các vùng phụ trợ. Khi tiến trình chạm giới hạn cgroup, kernel có thể OOM kill container dù heap chưa chạm `-Xmx`.

Một bảng ngân sách minh họa có thể như sau:

| Thành phần | Ngân sách ví dụ |
|---|---:|
| Java heap max | 2,5 GiB |
| Metaspace và code cache | 0,25 GiB |
| Thread stack resident và cấu trúc thread | 0,35 GiB |
| Direct/native buffer và thư viện | 0,45 GiB |
| GC/JVM native data và memory mapping | 0,20 GiB |
| Headroom cho dao động và thành phần phụ | 0,25 GiB |
| **Tổng** | **4,0 GiB** |

Các số trên chỉ minh họa cách chia ngân sách, không phải khuyến nghị mặc định. Hãy đo RSS/working set, native memory và cgroup memory thực tế trên workload đại diện. Một thành phần có thể tăng theo tải, số thread, số class được nạp hoặc kích thước buffer nên cần có headroom đủ lớn.

### 4.2. Phân biệt heap max với RSS

`-Xmx` giới hạn heap tối đa, còn RSS phản ánh các trang bộ nhớ tiến trình hiện đang resident theo cách hệ điều hành báo cáo. Heap committed và RSS không luôn bằng nhau; trang heap có thể chưa được chạm hoặc có thể bị hệ điều hành reclaim theo cơ chế riêng. RSS cũng bao gồm các trang resident ngoài heap.

Không cộng RSS với heap used vì heap đã nằm trong RSS ở phần trang đang resident; làm vậy sẽ đếm trùng. Khi lập ngân sách, dùng các chỉ số thành phần để giải thích RSS, đồng thời dùng cgroup memory để xác nhận mức tiêu thụ mà container bị tính.

### 4.3. Headroom và giới hạn an toàn

Headroom là phần bộ nhớ dự phòng cho dao động tải, allocation burst, class loading, thread tăng, direct buffer và hoạt động vận hành. Nếu heap max được đặt quá sát memory limit, một đợt tăng native memory có thể làm container bị kill trước khi GC có cơ hội thu hồi heap.

Nên xác định một ngưỡng cảnh báo thấp hơn memory limit và quan sát xu hướng tăng. Khi RSS hoặc cgroup memory tiến gần ngưỡng, kiểm tra heap, direct memory, thread count, metaspace và native allocation để xác định thành phần tăng. Không tăng `-Xmx` chỉ vì heap used cao nếu container không còn headroom.

## 5. Các nhóm collector và đánh đổi điển hình

Các collector có mục tiêu và cách thực hiện khác nhau. Hành vi thực tế còn phụ thuộc phiên bản JDK, cấu hình, heap size, CPU, workload và nền tảng.

| Collector | Định hướng thường gặp | Đánh đổi cần xem xét |
|---|---|---|
| Serial GC | Đơn giản, phù hợp heap nhỏ hoặc ứng dụng ít thread | Collection STW có thể kéo dài khi heap/live set lớn; không tận dụng nhiều worker song song |
| Parallel GC | Tối đa hóa throughput bằng các pha thu gom song song | Có thể có pause dài hơn; phù hợp batch khi ưu tiên năng lực xử lý hơn tail latency |
| G1 GC | Cân bằng throughput và pause bằng cách chia heap thành region, thu gom theo vùng | Có thể có pause biến động; concurrent marking và mixed collection cần CPU và headroom |
| ZGC | Collector độ trễ thấp với các pha concurrent, tùy phiên bản JDK | Cần CPU cho concurrent work và có thể có chi phí bộ nhớ phụ; phải kiểm tra hỗ trợ, cấu hình và hành vi trên JDK cụ thể |
| Shenandoah | Collector độ trễ thấp với nhiều công việc concurrent | Cần CPU và bộ nhớ phụ cho concurrent evacuation; khả năng có sẵn phụ thuộc bản phân phối JDK |

Không nên chọn collector chỉ dựa trên tên “low latency” hoặc một benchmark công khai. Chạy workload của ứng dụng trên đúng JDK, đúng container limit và cùng mục tiêu SLO. Các collector có thể khác nhau về mặc định, khả năng hỗ trợ và tùy chọn giữa các bản JDK.

## 6. Đánh đổi giữa throughput, latency và heap size

### 6.1. Heap lớn hơn

Ưu điểm có thể có:

- Tạo thêm khoảng trống cho allocation trước khi cần GC.
- Giảm tần suất một số loại collection nếu live set và allocation rate không đổi.
- Tạo headroom cho burst ngắn và object tạm.

Chi phí và rủi ro:

- Tăng memory committed hoặc khả năng tiến trình giữ nhiều trang resident.
- Có thể tăng thời gian hoặc công việc cần thiết cho các pha xử lý vùng nhớ lớn.
- Có thể che giấu memory leak hoặc cache không giới hạn trong thời gian dài hơn.
- Giảm headroom cho native memory trong container có giới hạn cố định.

Heap lớn không tự động làm GC chậm hơn trong mọi trường hợp; kết quả phụ thuộc collector và cấu trúc heap. Hãy đo pause, concurrent CPU, live set và footprint thay vì suy ra từ heap max.

### 6.2. Heap nhỏ hơn

Ưu điểm có thể có:

- Giảm giới hạn bộ nhớ heap và dành thêm headroom cho native memory.
- Có thể rút ngắn một số pha xử lý nếu collector làm ít công việc hơn trên heap nhỏ.
- Phát hiện sớm hơn các cache hoặc cấu trúc dữ liệu tăng quá mức.

Chi phí và rủi ro:

- GC có thể xảy ra thường xuyên hơn.
- Allocation burst có thể làm young collection dày hoặc promotion pressure tăng.
- Live set gần heap max có thể khiến old collection lặp lại và tăng nguy cơ `OutOfMemoryError`.
- Concurrent collector có thể thiếu vùng dự phòng để hoàn tất công việc khi allocation tiếp tục.

Heap nhỏ không đồng nghĩa footprint tiến trình luôn giảm theo cùng tỷ lệ. JVM vẫn cần memory ngoài heap và một số vùng committed có thể không co lại ngay sau GC.

### 6.3. Pause goal thấp hơn

Một pause goal thấp hơn có thể khiến collector ưu tiên hoàn thành ít công việc hơn trong mỗi pause hoặc chuyển nhiều công việc sang pha concurrent. Điều này có thể giảm một số pause nhưng làm tăng số lần collection, CPU concurrent hoặc tổng thời gian runtime dành cho GC.

Pause goal là mục tiêu điều khiển của collector, không phải cam kết mọi pause đều không vượt ngưỡng. Nếu workload tạo allocation quá cao hoặc live set quá lớn, collector có thể không đạt mục tiêu. Cần xem phân phối pause thực tế và các cảnh báo như concurrent cycle không theo kịp allocation.

## 7. Đọc số liệu GC và bộ nhớ

### 7.1. Các chỉ số nên theo dõi

| Nhóm | Chỉ số | Câu hỏi cần trả lời |
|---|---|---|
| Heap | Used, committed, max | Heap còn bao nhiêu khoảng trống? Mức used sau GC có tăng theo thời gian không? |
| Allocation | Bytes/s, bytes/request | Ứng dụng tạo object nhanh đến mức nào? Nhóm request nào tạo nhiều object? |
| Live set | Used sau GC, retained heap | Object nào vẫn còn reachable và chiếm bộ nhớ? |
| GC | Số lần, thời gian, loại collection | GC xảy ra thường xuyên hay có pause dài? |
| Pause | p50/p95/p99, max pause | Tail latency có trùng với pause không? |
| CPU | GC CPU, application CPU, throttling | GC có cạnh tranh CPU với request không? |
| Native | RSS, direct memory, metaspace, thread count | Bộ nhớ ngoài heap tăng ở đâu? |
| Container | Cgroup memory, OOM event | Tiến trình còn headroom trước memory limit không? |

Không gộp mọi collection thành một con số duy nhất. Young/minor collection, old/mixed collection và full GC có chi phí và ý nghĩa khác nhau tùy collector. Đọc GC log theo đúng định dạng của JDK và collector đang chạy.

### 7.2. Bật GC logging

Trên các JDK hiện đại, unified logging có thể bật bằng tùy chọn tương tự:

```bash
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
```

Định dạng và tag có thể khác giữa các phiên bản; kiểm tra tài liệu của JDK cụ thể. GC log giúp xem loại collection, thời gian pause, heap trước/sau và một số thông tin concurrent cycle. Đừng bật log quá chi tiết mà không kiểm soát dung lượng file và chính sách rotation.

Khi phân tích, liên kết timestamp GC log với request latency, CPU throttling và deployment event. Một pause 200 ms chỉ đáng xem là nguyên nhân của latency nếu nó trùng với thời gian request bị ảnh hưởng hoặc có bằng chứng queue tích lũy trong khoảng đó.

### 7.3. Phân biệt heap pressure với memory leak

Heap used cao không tự động có nghĩa là memory leak. Nếu heap used tăng rồi giảm sau GC và mức sau GC ổn định, đó có thể là allocation bình thường. Nếu mức live set sau các chu kỳ GC tương đương tăng đều qua thời gian trong khi workload tương đương, cần điều tra object retention.

Các nguyên nhân thường gặp gồm cache không giới hạn, map giữ key lâu, listener không được gỡ, session tồn tại quá lâu, `ThreadLocal` bị giữ trên worker thread, queue backlog và task chưa hoàn tất. Heap dump và dominator tree giúp xác định object nào giữ phần lớn retained heap.

Nếu heap ổn định nhưng RSS tăng, hãy điều tra direct/native memory, thread stack, metaspace, memory mapping và thư viện native. Không cố xử lý mọi vấn đề RSS bằng cách giảm heap max.

## 8. Chọn cấu hình theo loại workload

### 8.1. Batch hoặc xử lý dữ liệu lớn

Batch thường ưu tiên throughput và có thể chấp nhận một số pause dài nếu không ảnh hưởng deadline tổng thể. Parallel GC có thể là lựa chọn đáng thử cho workload phù hợp, nhưng phải so sánh với collector mặc định của JDK và các collector khác.

Các điểm cần đo:

- Thời gian hoàn tất batch và records/second.
- CPU-seconds/record.
- Tổng thời gian GC và pause dài nhất.
- Peak heap, live set và RSS.
- Thời gian hoàn tất dưới memory limit.

Nếu batch chạy trên container, cần giữ headroom cho native memory và tránh đặt heap max sát cgroup limit. Một batch chạy nhanh hơn nhưng có nguy cơ OOM ở dữ liệu lớn hơn không phải cấu hình ổn định.

### 8.2. API tương tác cần tail latency thấp

API có SLO p99 nghiêm ngặt thường quan tâm đến pause dài, CPU contention và queueing. G1, ZGC hoặc Shenandoah có thể đáng thử tùy JDK và nền tảng. Cần đo cả pause STW lẫn CPU concurrent vì một collector giảm pause nhưng chiếm nhiều CPU có thể vẫn làm request chậm.

Các điểm cần đo:

- p50/p95/p99 và số request vượt SLO.
- GC pause distribution, max pause và safepoint time.
- CPU application so với CPU GC/concurrent.
- Allocation bytes/request và queue wait time.
- Error, timeout và memory headroom.

Đừng tối ưu riêng p99 bằng cách tăng heap đến mức container gần OOM. Hãy kiểm tra memory limit, peak RSS và tình huống tải đỉnh.

### 8.3. Dịch vụ có heap nhỏ hoặc memory limit chặt

Với container nhỏ, ưu tiên kiểm soát live set, allocation burst và bộ nhớ ngoài heap. Kiểm tra số thread, `-Xss`, direct buffer, metaspace và agent trước khi điều chỉnh collector. Giảm allocation và giới hạn cache có thể hiệu quả hơn việc đổi GC.

Nếu dùng `-XX:MaxRAMPercentage` hoặc các tùy chọn nhận diện container, hãy xác minh JVM đang tính heap max dựa trên giới hạn nào. Không giả định JVM luôn nhận đúng memory limit trong mọi môi trường cũ hoặc cấu hình cgroup đặc biệt.

## 9. Quy trình thử nghiệm heap và collector

Không đổi nhiều tham số cùng lúc. Một quy trình có kiểm soát giúp xác định thay đổi nào tạo ra kết quả.

1. **Xác định SLO và giới hạn:** throughput tối thiểu, p95/p99 tối đa, error rate, memory limit và headroom bắt buộc.
2. **Đo baseline:** ghi JDK, collector, `-Xms`/`-Xmx`, CPU quota, memory limit, workload, warm-up, GC log và application metrics.
3. **Đo workload:** xác định allocation rate, live set sau GC, thời gian giữ object, tỷ lệ request và burst.
4. **Đưa ra giả thuyết:** ví dụ tăng heap sẽ giảm GC frequency nhưng có thể giảm headroom; hoặc đổi collector sẽ giảm pause nhưng tăng concurrent CPU.
5. **Thay đổi một yếu tố:** thay heap size hoặc collector trong một lần thử; không thay đồng thời heap, thread pool và request rate.
6. **Chạy lại cùng tải:** dùng cùng dữ liệu, offered load, thời gian warm-up và thời gian đo.
7. **So sánh:** throughput, latency percentiles, GC pause, CPU GC, allocation, live set, RSS và cgroup memory.
8. **Kiểm tra tải đỉnh và lỗi:** chạy burst, dependency chậm và workload có live set lớn để kiểm tra headroom.
9. **Chọn cấu hình:** chỉ chấp nhận khi cải thiện chỉ số mục tiêu và giữ các guardrail trong giới hạn.

Nếu kết quả thay đổi ít hơn độ dao động tự nhiên của phép đo, hãy lặp lại nhiều lần hoặc cải thiện điều kiện đo. Không chọn cấu hình chỉ vì một lần chạy có pause thấp nhất.

## 10. Ví dụ so sánh cấu hình

Giả sử một dịch vụ API chạy trên container 6 GiB, cùng workload 800 request/giây. Ba cấu hình giả định được đo sau warm-up:

| Chỉ số | Cấu hình A | Cấu hình B | Cấu hình C |
|---|---:|---:|---:|
| Collector | G1 | G1 | ZGC |
| Heap max | 3 GiB | 4 GiB | 3 GiB |
| Throughput | 800 req/s | 800 req/s | 800 req/s |
| Latency p99 | 240 ms | 190 ms | 145 ms |
| Tổng thời gian pause trong cửa sổ | 8,0 s | 5,5 s | 0,8 s |
| CPU trung bình | 2,4 core | 2,5 core | 2,9 core |
| Peak container memory | 4,6 GiB | 5,5 GiB | 4,9 GiB |

Trong ví dụ, C có p99 và pause thấp hơn nhưng dùng nhiều CPU hơn. B cải thiện p99 so với A nhưng peak container memory tiến gần limit 6 GiB, làm headroom giảm. C có thể là ứng viên tốt nếu CPU quota còn đủ và peak memory có khoảng dự phòng an toàn. Nếu CPU quota của container chỉ tương đương 3 core, C cần được kiểm thử kỹ vì concurrent GC có thể làm ứng dụng bị throttling.

Các số trên chỉ minh họa cách đọc trade-off, không phải benchmark phổ quát cho G1 hoặc ZGC. Kết luận phải dựa trên số liệu của ứng dụng, JDK, CPU và workload thực tế.

## 11. Các lỗi cấu hình và diễn giải thường gặp

- **Đặt `-Xmx` bằng memory limit:** không còn chỗ cho native memory và thread stack. Lập ngân sách cho toàn bộ tiến trình và headroom.
- **Tăng heap khi live set đang tăng:** heap lớn chỉ trì hoãn vấn đề retention. Dùng heap dump để tìm object bị giữ.
- **Chọn collector theo pause trung bình:** p99/max pause hoặc CPU concurrent có thể xấu. Xem phân phối và application latency.
- **Cho rằng GC pause là toàn bộ GC cost:** concurrent work tiêu thụ CPU mà không nằm trong STW pause. Theo dõi GC CPU và throttling.
- **So sánh hai collector với workload khác nhau:** allocation, live set và request mix thay đổi làm phép so sánh sai. Giữ workload tương đương.
- **Dùng `System.gc()` để xử lý memory pressure:** đây không phải cơ chế thu hồi xác định và có thể gây full collection không cần thiết.
- **Đọc heap used mà bỏ qua committed/max:** các số đo trả lời những câu hỏi khác nhau. Xem cả ba và đối chiếu RSS/cgroup.
- **Coi RSS bằng heap used:** RSS bao gồm native và các trang resident khác; heap used không đại diện toàn bộ tiến trình.
- **Bỏ qua CPU quota:** concurrent GC có thể tranh chấp với application thread và bị throttling. Đo trong đúng giới hạn container.
- **Thay nhiều cờ JVM cùng lúc:** không xác định được tác động của từng thay đổi. Thay từng yếu tố và lưu cấu hình.

## 12. Checklist chọn heap và GC

- SLO throughput, p95/p99 và error rate đã rõ chưa?
- Đã đo allocation rate và live set sau GC chưa?
- Heap used, committed và max có được phân biệt không?
- Đã lập ngân sách metaspace, code cache, thread stack, direct/native memory và headroom chưa?
- RSS và cgroup memory có còn cách memory limit một khoảng an toàn không?
- Đã đo GC pause distribution, concurrent CPU và GC frequency chưa?
- Đã đối chiếu GC event với request latency và CPU throttling chưa?
- Collector được chọn có hỗ trợ trong đúng JDK và bản phân phối đang chạy không?
- Workload, warm-up và môi trường trước/sau có tương đương không?
- Đã kiểm thử peak load, burst và live set lớn chưa?
- Cấu hình mới có cải thiện mục tiêu mà không vi phạm guardrail không?

## 13. Kết luận

Throughput, latency và dung lượng heap có quan hệ đánh đổi thông qua allocation rate, live set, chi phí GC, CPU concurrent và các pha stop-the-world. Heap lớn có thể giảm tần suất collection nhưng chiếm thêm headroom; heap nhỏ có thể giảm footprint nhưng làm GC thường xuyên hơn; collector hướng latency thấp có thể giảm pause nhưng cần CPU và bộ nhớ phụ cho công việc concurrent.

Hãy bắt đầu từ SLO và memory limit, đo allocation cùng live set, lập ngân sách cho toàn bộ bộ nhớ JVM/container rồi thử từng cấu hình trên workload đại diện. Đánh giá đồng thời throughput, p95/p99, GC pause, CPU GC, RSS và cgroup memory. Cấu hình phù hợp là cấu hình đáp ứng SLO ổn định, có headroom cho tải đỉnh và không đánh đổi an toàn bộ nhớ để lấy một chỉ số đẹp trong một lần đo.
