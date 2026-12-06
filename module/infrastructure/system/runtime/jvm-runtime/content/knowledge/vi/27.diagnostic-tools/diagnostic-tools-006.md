# Unified Logging và lựa chọn tag cho class loading, GC, safepoint

Unified Logging là hệ thống ghi log thống nhất của HotSpot từ JDK 9. Thay vì ghép nhiều cờ logging riêng cho từng subsystem, người vận hành có thể chọn nhóm log bằng tag, đặt mức chi tiết, chọn đích output, thêm decorator và cấu hình rotation qua cú pháp `-Xlog`. Cách này đặc biệt hữu ích khi điều tra class loading, garbage collection và safepoint vì ba nhóm hoạt động này thường cần được đặt trên cùng một timeline.

Chất lượng log phụ thuộc vào việc chọn đúng tag set và level. `class+load=info` giúp quan sát class được nạp; `class+unload=info` cho biết class được unload; `gc*=info` thu thập nhóm log GC; `gc+heap=debug` bổ sung chi tiết heap; `safepoint=info` ghi nhận các lần JVM đi vào safepoint. Khi cần chi tiết hơn, có thể tăng level có mục tiêu thay vì bật toàn bộ log ở mức trace.

Bài học này giải thích cấu trúc cú pháp Unified Logging, ý nghĩa tag và level, cách thiết kế cấu hình cho class loading, GC và safepoint, cách ghi log ra file có rotation, cách thay đổi cấu hình lúc JVM đang chạy và cách đọc log mà không tạo thêm nhiễu hoặc overhead không cần thiết.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của Unified Logging trong HotSpot từ JDK 9.
2. Đọc và xây dựng selector theo tag set, wildcard và level.
3. Phân biệt các level error, warning, info, debug, trace và off.
4. Chọn tag cho class load, class unload và hoạt động liên quan class.
5. Chọn tag cho GC event, heap, phase và ergonomics.
6. Bật safepoint logging và hiểu giới hạn của thông tin được ghi.
7. Chọn decorator để liên kết log với timeline và process/thread.
8. Ghi log ra stdout, stderr hoặc file có rotation.
9. Thay đổi hoặc kiểm tra cấu hình logging bằng công cụ runtime được hỗ trợ.
10. Đọc log để phân biệt class loading, GC pause và safepoint delay.
11. Tránh bật log quá chi tiết trong thời gian dài.
12. Thiết kế cấu hình chẩn đoán có thể tái lập và phù hợp production.

## 1. Unified Logging là gì?

### 1.1. Hệ thống logging thống nhất

Unified Logging gom cách cấu hình log của nhiều thành phần HotSpot vào một giao diện. Một cấu hình có thể chỉ định:

- **What:** nhóm log cần thu thập, xác định bằng tag selector.
- **Level:** mức độ chi tiết của thông điệp.
- **Output:** nơi ghi log như stdout, stderr hoặc file.
- **Decorators:** metadata đi kèm mỗi dòng log.
- **Output options:** tùy chọn cho đích output, ví dụ rotation của file.

Cấu hình thường được truyền qua JVM option `-Xlog` khi khởi động. Với một số runtime, có thể thay đổi cấu hình trong lúc process đang chạy bằng diagnostic command; khả năng và cú pháp phải được xác nhận trên JVM đích.

### 1.2. Phạm vi phiên bản

Unified Logging được giới thiệu trong HotSpot từ JDK 9. Các ví dụ `-Xlog` trong bài áp dụng cho JDK 9 trở lên, nhưng tag set, thông điệp, mức hỗ trợ và hành vi chi tiết có thể thay đổi giữa các phiên bản hoặc vendor build.

Với JDK 8, các cờ logging cũ như `-verbose:class` và `-XX:+PrintGCDetails` thường được dùng. Không sao chép nguyên cú pháp `-Xlog` sang JDK 8.

### 1.3. Unified Logging không phải application logging

Unified Logging ghi thông tin từ JVM và các subsystem runtime. Nó không tự động ghi:

- Request ID của ứng dụng.
- Business event.
- Nội dung request/response.
- Log nghiệp vụ do framework/application tạo.
- Toàn bộ trace/span của distributed tracing.

Để liên kết log JVM với request, cần timestamp đồng bộ và application observability phù hợp. Không giả định mỗi dòng JVM log có correlation ID.

### 1.4. Tại sao ba nhóm class loading, GC và safepoint quan trọng?

Ba nhóm này giúp giải thích các vấn đề runtime khác nhau:

- Class loading: class được tìm và nạp từ đâu, class load/unload có tăng bất thường không, startup hoặc redeploy có tốn thời gian không.
- GC: collection xảy ra khi nào, pause dài bao lâu, heap trước/sau ra sao, phase nào chiếm thời gian.
- Safepoint: JVM yêu cầu thread dừng để thực hiện VM operation như thế nào, thời gian đi tới safepoint và thời gian ở safepoint có bất thường không.

Khi ghi cùng timeline, có thể kiểm tra class loading hoặc GC có trùng startup/latency spike không, và pause đến từ safepoint coordination hay công việc GC thực tế.

## 2. Cấu trúc cú pháp -Xlog

### 2.1. Cấu trúc tổng quát

Dạng tổng quát:

~~~text
-Xlog[:what][:output][:decorators][:output-options]
~~~

Các phần có thể được lược bỏ theo cú pháp của JVM. Một ví dụ đầy đủ:

~~~bash
-Xlog:gc*,safepoint=info:file=gc-safepoint.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Trong ví dụ:

- `gc*` chọn các tag set có tag `gc`.
- `safepoint=info` chọn safepoint ở mức info.
- `file=gc-safepoint.log` ghi vào file.
- `time,uptime,level,tags` thêm decorator.
- `filecount=5,filesize=20M` cấu hình rotation theo giới hạn được runtime hỗ trợ.

Đọc cú pháp theo từng phần. Dấu hai chấm phân tách các nhóm cấu hình; dấu phẩy có thể phân tách nhiều selector hoặc decorator trong cùng phần.

### 2.2. What selector

Phần `what` mô tả tag set và level. Ví dụ:

~~~bash
-Xlog:class+load=info
-Xlog:gc*=info
-Xlog:safepoint=debug
~~~

Có thể chỉ định nhiều selector:

~~~bash
-Xlog:class+load=info,class+unload=info,gc*=info,safepoint=info
~~~

Mỗi selector được phân tách bằng dấu phẩy. Hãy kiểm tra quoting của shell khi cấu hình có ký tự đặc biệt hoặc khoảng trắng.

### 2.3. Output

Các đích thường gặp:

- `stdout`: standard output.
- `stderr`: standard error.
- `file=path`: file được chỉ định.

Ví dụ:

~~~bash
-Xlog:gc*:stdout
-Xlog:class+load=info:stderr
-Xlog:gc*:file=gc.log
~~~

Nếu không chỉ định output, JVM dùng đích mặc định theo quy tắc của Unified Logging. Khi cần kiểm soát lưu trữ, nên chỉ định rõ đích thay vì phụ thuộc mặc định.

### 2.4. Decorators

Decorator bổ sung metadata cho mỗi record, ví dụ timestamp, uptime, level và tags:

~~~bash
-Xlog:gc*:file=gc.log:time,uptime,level,tags
~~~

Decorator hữu ích để:

- Sắp xếp và liên kết log theo thời gian.
- Phân biệt log của process/thread.
- Xác định level và tag set đã phát thông điệp.
- So sánh log với application metrics hoặc JFR.

### 2.5. Output options

Output options cấu hình cách đích output hoạt động. Với file, các option thường gặp gồm:

- `filecount`: số file log rotation được giữ.
- `filesize`: ngưỡng kích thước để xoay file.
- `foldmultilines`: cách xử lý record nhiều dòng nếu runtime hỗ trợ.

Ví dụ:

~~~bash
-Xlog:gc*:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Cú pháp và giá trị hợp lệ phải được xác nhận bằng tài liệu đúng JDK. Rotation không thay thế retention policy của hệ thống lưu trữ.

## 3. Tag set và selector

### 3.1. Tag là nhãn của log source

Một log message có thể gắn một hoặc nhiều tag. Tag giúp phân loại subsystem và loại hoạt động. Một tag set là tập tag kết hợp với nhau.

Ví dụ:

- `class+load`: log liên quan đến class loading.
- `class+unload`: log liên quan đến class unloading.
- `gc`: nhóm log garbage collection.
- `gc+heap`: chi tiết heap liên quan GC.
- `gc+phases`: chi tiết các phase GC.
- `safepoint`: log về safepoint.

Tag cụ thể phụ thuộc JVM build. Ví dụ trong bài là các tag set phổ biến của HotSpot; xác minh trên runtime đang chạy trước khi xây cấu hình dài hạn.

### 3.2. Dấu cộng kết hợp tag

Dấu `+` trong selector kết hợp các tag của một tag set:

~~~bash
-Xlog:class+load=info
-Xlog:gc+heap=debug
-Xlog:safepoint+stats=debug
~~~

Selector có nhiều tag thường hẹp hơn selector wildcard cho cả subsystem. Ví dụ `gc+heap` tập trung vào thông tin heap trong nhóm GC thay vì mọi log có tag `gc`.

### 3.3. Wildcard *

Dấu `*` dùng để chọn nhiều tag set phù hợp với tag được chỉ định. Ví dụ:

~~~bash
-Xlog:gc*=info
~~~

Cấu hình này hữu ích khi cần nhóm GC rộng, gồm các tag set có liên quan đến tag `gc`. Nó thường tạo nhiều dữ liệu hơn một selector cụ thể như `gc+heap=info`.

Không nhầm wildcard với việc bật mọi log của JVM. Nếu muốn chọn mọi tag set, selector đặc biệt `all` có thể được dùng, nhưng phải cân nhắc kỹ lượng log tạo ra.

### 3.4. Nhiều selector trong cùng cấu hình

Ví dụ:

~~~bash
-Xlog:class+load=info,class+unload=info,gc*=info,safepoint=info
~~~

Cấu hình này ghi class load/unload, nhóm GC và safepoint ở mức info. Có thể gửi tất cả vào cùng một file bằng phần output:

~~~bash
-Xlog:class+load=info,class+unload=info,gc*=info,safepoint=info:file=runtime.log:time,uptime,level,tags
~~~

Khi log volume lớn, tách file theo mục đích có thể giúp phân tích và retention dễ hơn.

### 3.5. Selector trùng và cấu hình nhiều lần

Một JVM có thể nhận nhiều cấu hình `-Xlog`. Các selector có thể bổ sung hoặc ghi đè cấu hình theo quy tắc của Unified Logging. Để tránh bất ngờ, không ghép nhiều selector chồng lấn mà không hiểu precedence.

Khi có nhiều nguồn cấu hình (startup script, environment, container args), kiểm tra JVM command line và cấu hình logging thực tế. Trên runtime hỗ trợ, dùng `jcmd <pid> VM.log list` để xem output configuration đang hoạt động.

## 4. Level và mức chi tiết

### 4.1. Các level thường gặp

Các level của Unified Logging, từ ít chi tiết tới chi tiết hơn:

| Level | Ý nghĩa tổng quát | Cách dùng |
|---|---|---|
| `off` | Tắt selector | Loại bỏ log thuộc selector |
| `error` | Lỗi | Sự kiện lỗi cần chú ý |
| `warning` | Cảnh báo | Điều kiện bất thường hoặc đáng lưu ý |
| `info` | Thông tin vận hành | Baseline thường dùng |
| `debug` | Chi tiết chẩn đoán | Điều tra có mục tiêu |
| `trace` | Rất chi tiết | Điều tra ngắn, có kiểm soát |
| `develop` | Thông tin phục vụ phát triển | Có thể chỉ có trong build đặc biệt/non-product |

Level khả dụng và nội dung ở từng level phụ thuộc build. Với production, thường bắt đầu ở info rồi tăng chi tiết theo selector cần điều tra.

### 4.2. Level là ngưỡng chi tiết

Nếu selector được đặt ở `debug`, JVM ghi các message có level phù hợp từ mức debug trở xuống theo quy tắc level của Unified Logging. Level càng chi tiết thường càng có nhiều output.

Không nên đặt toàn bộ `all=trace` trong production kéo dài. Nó có thể tạo log volume lớn, tăng I/O và gây khó khăn khi lưu trữ/phân tích.

### 4.3. Dùng level khác nhau cho từng subsystem

Ví dụ:

~~~bash
-Xlog:class+load=info,gc*=info,gc+heap=debug,safepoint=info
~~~

Ở đây class load và nhóm GC ở mức info, heap detail ở mức debug, safepoint ở mức info. Khi cần điều tra heap behavior sâu hơn, có thể tăng riêng `gc+heap` mà không tăng level cho toàn bộ logging.

### 4.4. Tăng level có mục tiêu

Một quy trình hợp lý:

1. Bắt đầu với selector hẹp ở info.
2. Xác định log chưa trả lời được câu hỏi nào.
3. Tăng level cho đúng tag set đó.
4. Thu trong khoảng thời gian đủ ngắn.
5. Đọc output và giảm/tắt cấu hình chi tiết sau điều tra.

Cách này giảm dữ liệu nhiễu và overhead so với bật trace cho toàn JVM.

## 5. Chọn tag cho class loading

### 5.1. class+load

Selector phổ biến:

~~~bash
-Xlog:class+load=info
~~~

Log class loading có thể cho biết class được nạp, class loader và nguồn class tùy level/runtime. Hữu ích khi điều tra:

- Startup chậm do class loading.
- Dependency hoặc classpath không đúng.
- Class được nạp từ JAR/path bất ngờ.
- Plugin/module load.
- Khác biệt class loader giữa các deployment.
- Class count tăng trong quá trình vận hành.

Chi tiết field và format có thể khác giữa JDK. Không giả định mọi class load record luôn chứa đủ class loader/source information ở mọi level.

### 5.2. class+unload

Selector:

~~~bash
-Xlog:class+unload=info
~~~

Class unloading cho biết class metadata được giải phóng khi class loader đủ điều kiện và JVM thực hiện quá trình unloading. Đây là thông tin hữu ích khi điều tra Metaspace hoặc vòng đời plugin/redeploy.

Không thấy class unload log không tự chứng minh memory leak. Class unloading phụ thuộc reachability của class loader, collector, điều kiện collection và cấu hình runtime.

### 5.3. Class loading và class loader lifecycle

Class được nạp bởi class loader cụ thể. Nếu ứng dụng tạo class loader mới cho plugin/redeploy nhưng vẫn còn reference tới loader cũ, class và metadata có thể không được unload.

Kết hợp:

- `class+load` và `class+unload` logs.
- Class loader statistics nếu runtime hỗ trợ.
- Metaspace/GC metrics.
- Heap dump và path to GC roots khi cần.

Log load/unload cho biết sự kiện; heap dump mới giúp tìm object/reference đang giữ loader.

### 5.4. Class loading có thể tạo log volume lớn

Ứng dụng lớn có thể nạp hàng nghìn class khi startup hoặc khi framework scan. Bật class load ở info trong thời gian dài có thể tạo file lớn.

Cân nhắc:

- Chỉ bật trong startup window.
- Dùng file riêng.
- Đặt rotation.
- Thu thập một lần trên staging để ước lượng volume.
- Tắt hoặc giảm log sau khi xác nhận classpath/dependency.

### 5.5. Ví dụ startup class loading log

~~~bash
java -Xlog:class+load=info,class+unload=info:file=class-loading.log:time,uptime,level,tags -jar app.jar
~~~

Sau khi ứng dụng ổn định, có thể xem class load theo nguồn và thời điểm. Nếu cần phân tích chi tiết hơn, kiểm tra tag/level cụ thể trên đúng JDK trước khi tăng debug/trace.

## 6. Chọn tag cho garbage collection

### 6.1. gc*

Selector rộng:

~~~bash
-Xlog:gc*=info
~~~

Nó thu thập nhiều nhóm log liên quan GC. Hữu ích cho baseline khi cần quan sát:

- Collection start/end.
- Loại collector hoặc loại collection.
- Pause duration.
- Heap occupancy.
- Concurrent cycle.
- Thông tin phase ở mức mà level cho phép.

Wildcard có thể tạo nhiều dữ liệu hơn selector cụ thể; chọn output file và rotation phù hợp.

### 6.2. gc+heap

Selector:

~~~bash
-Xlog:gc+heap=debug
~~~

Cung cấp chi tiết liên quan heap, chẳng hạn occupancy/capacity trước hoặc sau collection tùy collector và build.

Dùng khi cần biết heap thay đổi ra sao sau GC, nhưng không nhầm heap used với live object count chính xác. Garbage chưa được thu gom hoặc cách collector báo cáo region/pool có thể ảnh hưởng cách diễn giải.

### 6.3. gc+phases

Selector:

~~~bash
-Xlog:gc+phases=debug
~~~

Hữu ích để xem thời gian hoặc hoạt động của các phase GC. Có thể dùng để xác định pause chủ yếu nằm ở evacuation, marking-related phase, reference processing hoặc phase khác tùy collector.

Tên phase và cấu trúc output khác nhau giữa Serial, Parallel, G1, ZGC, Shenandoah và các phiên bản. Không áp dụng một cách đọc log G1 cho collector khác.

### 6.4. gc+ergo

Selector:

~~~bash
-Xlog:gc+ergo=debug
~~~

Có thể cung cấp thông tin về quyết định ergonomics của GC, chẳng hạn lý do chọn cấu hình hoặc hành vi điều chỉnh. Hữu ích khi cần hiểu JVM quyết định kích thước/chiến lược collection như thế nào.

Các message chi tiết phụ thuộc collector/JDK. Dùng level cao hơn trong khoảng điều tra ngắn nếu info chưa đủ.

### 6.5. gc+ref và gc+metaspace

Một số tag set chuyên biệt có thể hữu ích:

~~~bash
-Xlog:gc+ref=debug
-Xlog:gc+metaspace=info
~~~

- `gc+ref` hỗ trợ quan sát xử lý reference nếu runtime cung cấp tag set này.
- `gc+metaspace` hỗ trợ quan sát thông tin liên quan Metaspace trong các build có tag phù hợp.

Không mặc định mọi tag set đều có trên mọi JDK. Kiểm tra selector hợp lệ và output trước khi đưa vào runbook.

### 6.6. Ví dụ GC logging cho production baseline

~~~bash
-Xlog:gc*=info:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Cấu hình này tạo GC log ở mức info, thêm timestamp/uptime/level/tags và giới hạn số file/size theo rotation. Điều chỉnh path, dung lượng và retention theo môi trường.

## 7. Chọn tag cho safepoint

### 7.1. safepoint

Selector cơ bản:

~~~bash
-Xlog:safepoint=info
~~~

Safepoint là trạng thái mà các thread liên quan đã đạt điểm an toàn để JVM thực hiện một số VM operation. Một số operation yêu cầu dừng application thread trong một khoảng thời gian.

Safepoint log giúp xác định thời điểm JVM thực hiện safepoint và duration/operation metadata mà runtime cung cấp.

### 7.2. Safepoint không đồng nghĩa GC

GC có thể yêu cầu safepoint, nhưng không phải mọi safepoint đều là GC. Một số VM operation khác cũng cần thread đạt trạng thái an toàn.

Khi thấy safepoint dài, đọc operation/reason trong log trước khi quy nguyên nhân cho collector. Nếu operation không phải GC, tuning heap hoặc đổi collector có thể không giải quyết vấn đề.

### 7.3. safepoint+stats

Một số HotSpot build cung cấp tag set liên quan thống kê safepoint, thường được dùng với selector dạng:

~~~bash
-Xlog:safepoint+stats=debug
~~~

Tag set cụ thể và field output phụ thuộc build. Khi được hỗ trợ, thông tin có thể giúp phân tích các thành phần thời gian đi tới safepoint và thống kê thread. Nếu selector không hợp lệ, kiểm tra tag set được runtime công bố thay vì giả định option tồn tại.

### 7.4. TTSP và time-at-safepoint

Khi phân tích pause, phân biệt:

- Time-to-safepoint (TTSP): thời gian từ lúc JVM yêu cầu tới khi các thread cần thiết đạt safepoint.
- Time-at-safepoint: thời gian VM operation thực hiện khi thread đã dừng.

Nếu TTSP lớn, có thể có thread mất thời gian để tới poll/safepoint, scheduling delay hoặc tác động từ native/critical region. Nếu time-at-safepoint lớn, phân tích operation thực hiện bên trong safepoint.

Tên trường và độ chi tiết có thể khác theo JDK. Không suy ra breakdown đầy đủ nếu log chỉ cung cấp tổng duration.

### 7.5. Ví dụ safepoint logging

~~~bash
-Xlog:safepoint=info:file=safepoint.log:time,uptime,level,tags:filecount=3,filesize=10M
~~~

Nếu cần điều tra sâu, có thể thử selector stats/debug sau khi xác nhận hỗ trợ:

~~~bash
-Xlog:safepoint*=debug:file=safepoint-detail.log:time,uptime,level,tags
~~~

Wildcard có thể tăng log volume. Dùng trong cửa sổ điều tra có giới hạn.

## 8. Decorator và cách đọc từng dòng log

### 8.1. Decorator phổ biến

| Decorator | Ý nghĩa |
|---|---|
| `time` | Timestamp theo thời gian lịch |
| `utctime` | Timestamp UTC |
| `uptime` | Thời gian từ lúc JVM khởi động, thường dạng giây |
| `timemillis` | Timestamp dạng millisecond |
| `uptimemillis` | Uptime dạng millisecond |
| `pid` | Process ID |
| `tid` | Thread ID |
| `level` | Level của message |
| `tags` | Tag set của message |
| `none` | Không thêm decorator |

Decorator hữu ích tùy câu hỏi. Với correlation giữa process và log, `time` hoặc `utctime` cùng `uptime` thường có ích. Với log cần phân biệt thread, thêm `tid` nếu runtime cung cấp.

### 8.2. Ví dụ record

Một dòng log minh họa:

~~~text
[2026-12-05T10:15:30.123+07:00][12.345s][info][gc] GC(42) Pause Young ...
~~~

Có thể diễn giải:

- Timestamp cho biết thời gian lịch.
- Uptime 12.345 giây kể từ JVM start.
- Level info.
- Tag gc.
- Message mô tả một GC event/pause.

Format cụ thể phụ thuộc decorator, JDK và log output. Ví dụ chỉ minh họa cấu trúc, không phải output cố định.

### 8.3. time hay utctime?

- Dùng `time` nếu cần timestamp theo timezone của process/môi trường.
- Dùng `utctime` nếu cần chuẩn hóa log giữa nhiều host.
- Ghi nhận timezone và đồng bộ clock khi correlate với application logs.
- Không so sánh timestamp lịch từ hai host mà bỏ qua clock skew.

### 8.4. Uptime hữu ích cho startup

Uptime giúp xác định event xảy ra bao lâu sau khi JVM start. Nó hữu ích khi phân tích class loading, JIT warm-up, startup GC và readiness.

Nếu process restart, uptime bắt đầu lại. Kết hợp PID/instance ID và timestamp để phân biệt nhiều lần chạy.

## 9. Output, file và rotation

### 9.1. stdout và stderr

Ghi ra stdout/stderr phù hợp khi môi trường triển khai đã thu thập console output và quản lý rotation bên ngoài, ví dụ container logging driver.

Tuy nhiên, log volume lớn có thể gây backpressure hoặc làm tăng chi phí log ingestion. Kiểm tra giới hạn của runtime container và hệ thống thu thập log.

### 9.2. Ghi trực tiếp ra file

Ví dụ:

~~~bash
-Xlog:gc*=info:file=/var/log/app/gc.log:time,uptime,level,tags
~~~

Ưu điểm là path và file retention có thể được quản lý rõ. Nhược điểm là process cần quyền ghi, disk đủ dung lượng và cơ chế rotation/collection phù hợp.

### 9.3. Rotation theo kích thước

Ví dụ:

~~~bash
-Xlog:gc*=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Ý nghĩa thường gặp:

- Giữ tối đa số file rotation được cấu hình.
- Xoay file khi đạt ngưỡng kích thước.
- File hiện tại và file archive cần được tính trong disk budget.

Kiểm tra hành vi chính xác của runtime, đặc biệt khi dùng nhiều output hoặc log framework bên ngoài.

### 9.4. Rotation theo thời gian

Unified Logging có output options riêng tùy JDK; không nên giả định mọi build hỗ trợ rotation theo thời gian trực tiếp qua `-Xlog`. Nếu cần rotation theo ngày/giờ, có thể dùng log collector hoặc cơ chế hệ điều hành phù hợp, đồng thời bảo đảm JVM không tiếp tục ghi vào file đã được rename mà không có cơ chế reopen.

### 9.5. Disk và retention

Tính dung lượng dựa trên:

- Log rate.
- Level/tag set.
- Thời lượng lưu.
- Số file rotation.
- Số process/instance.
- Tần suất startup/restart.
- Chính sách thu thập log tập trung.

Đặt cảnh báo disk usage và retention. Không để GC log hoặc class loading log làm đầy filesystem chứa dữ liệu ứng dụng.

## 10. Cấu hình thực tế cho class loading, GC và safepoint

### 10.1. Baseline vận hành: GC và safepoint

~~~bash
-Xlog:gc*=info,safepoint=info:file=runtime-gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Phù hợp để quan sát GC và safepoint ở mức thông tin tổng quát. Dùng làm baseline khi cần correlate pause với latency.

### 10.2. Điều tra class loading/unloading

~~~bash
-Xlog:class+load=info,class+unload=info:file=class-lifecycle.log:time,uptime,level,tags:filecount=3,filesize=10M
~~~

Hữu ích khi điều tra startup, dependency source, plugin lifecycle hoặc class unloading. Chỉ bật trong khoảng cần thiết nếu log volume cao.

### 10.3. Điều tra heap và GC phase

~~~bash
-Xlog:gc*=info,gc+heap=debug,gc+phases=debug:file=gc-detail.log:time,uptime,level,tags:filecount=5,filesize=30M
~~~

Selector này tăng detail cho heap và phase trong khi giữ nhóm GC ở info. Xác nhận tag set và output volume trên JDK cụ thể.

### 10.4. Điều tra safepoint chi tiết

~~~bash
-Xlog:safepoint=debug:file=safepoint-detail.log:time,uptime,level,tags
~~~

Nếu cần thống kê chi tiết hơn và tag được hỗ trợ:

~~~bash
-Xlog:safepoint+stats=debug:file=safepoint-stats.log:time,uptime,level,tags
~~~

Không bật cả hai mức chi tiết trên toàn bộ production fleet nếu chưa đo log rate và overhead.

### 10.5. Kết hợp ba nhóm trong một file

~~~bash
-Xlog:class+load=info,class+unload=info,gc*=info,safepoint=info:file=jvm-runtime.log:time,uptime,level,tags:filecount=5,filesize=25M
~~~

Một file thống nhất giúp timeline dễ đối chiếu, nhưng log class load có thể làm GC/safepoint message bị chìm trong lượng record lớn. Khi volume cao, tách file theo subsystem thường dễ vận hành hơn.

## 11. Thay đổi cấu hình lúc JVM đang chạy

### 11.1. Kiểm tra command VM.log

Một số HotSpot JDK cho phép thay đổi Unified Logging qua diagnostic command `VM.log`. Trước tiên, xác nhận command trên process đích:

~~~bash
jcmd <pid> help VM.log
~~~

Không giả định mọi JDK/vendor hỗ trợ cùng option hoặc cú pháp. Nếu command không được liệt kê, dùng startup configuration hoặc cơ chế diagnostics mà runtime hỗ trợ.

### 11.2. Liệt kê cấu hình hiện tại

Một cú pháp thường gặp:

~~~bash
jcmd <pid> VM.log list
~~~

Kết quả có thể cho biết output, selector, level và decorator đang hoạt động. Đọc output để tránh thêm selector chồng lấn hoặc ghi cùng file theo cách không mong muốn.

### 11.3. Thêm log tạm thời

Ví dụ dạng command thường gặp trên HotSpot:

~~~bash
jcmd <pid> VM.log output=stdout what="class+load=info"
~~~

Hoặc:

~~~bash
jcmd <pid> VM.log output=stderr what="safepoint=debug"
~~~

Đây là mẫu minh họa. Dùng `help VM.log` để xác nhận tên tham số, cách quote và output options của target. Chạy từ đúng user/namespace có quyền attach.

### 11.4. Tắt hoặc điều chỉnh cấu hình

Một số runtime cho phép cập nhật selector hoặc disable output qua `VM.log`. Cú pháp phụ thuộc build. Trước khi thay đổi, lưu lại cấu hình hiện tại bằng lệnh list và chỉ nhắm đúng output/selector cần thay.

Không tắt toàn bộ logging nếu một cấu hình observability khác đang dùng cùng process. Nếu không chắc cách disable selector, hãy để cấu hình tạm kết thúc theo quy trình restart/configuration thay vì đoán command.

### 11.5. Thay đổi runtime không nhất thiết tồn tại sau restart

Cấu hình thay đổi qua diagnostic command thường là cấu hình của process đang chạy. Khi JVM restart, startup options hoặc cấu hình triển khai quyết định logging mới.

Nếu cấu hình đã được chứng minh hữu ích và cần duy trì, cập nhật startup configuration qua quy trình triển khai có kiểm soát. Không xem thay đổi runtime là thay đổi cấu hình bền vững.

### 11.6. Ghi nhận thay đổi

Ghi lại:

- PID/service instance.
- Người thực hiện.
- Thời điểm.
- Command và selector.
- Output path.
- Thời điểm bật/tắt.
- Log volume/impact.
- Kết quả điều tra.

Điều này giúp biết vì sao một process có log detail khác các instance còn lại.

## 12. Đọc class loading log

### 12.1. Tìm thời điểm load

Đọc timestamp/uptime và tên class. Gom nhóm theo giai đoạn startup hoặc workload. Xem class load event có tập trung ở một package/framework hay không.

### 12.2. Kiểm tra nguồn class

Nếu message có source/loader information, xác định class được nạp từ JAR, module hoặc classpath nào. Điều này hữu ích khi có dependency conflict hoặc classpath không như mong đợi.

Không phải mọi log level đều cung cấp mọi field. Tăng level có mục tiêu khi cần thêm thông tin.

### 12.3. Phân biệt class load với class initialization

Class loading, linking và initialization là các giai đoạn khác nhau trong lifecycle class. Log `class+load` cho biết hoạt động load theo semantics của runtime; nó không chứng minh static initializer đã chạy hoặc mọi method của class đã được thực thi.

Nếu cần chẩn đoán initialization, xem log/tag khác nếu runtime cung cấp, hoặc instrumentation ở application layer.

### 12.4. Class unload và Metaspace

Class unload phụ thuộc class loader không còn reachable và điều kiện GC/runtime. Nếu Metaspace tăng, nhưng không thấy unload, cần kiểm tra class loader retention, redeploy lifecycle và GC behavior.

Log load/unload là bằng chứng về event, không thay thế heap dump để tìm reference giữ class loader.

## 13. Đọc GC log

### 13.1. Xác định collector và collection type

Bắt đầu bằng message initialization và event collection. Xác định collector, loại collection và cause nếu output cung cấp.

Đừng áp dụng cách đọc event G1 cho ZGC hoặc Shenandoah. Mỗi collector có phase, metric và cách biểu diễn khác nhau.

### 13.2. Pause duration

Tìm message pause start/end hoặc event có duration. Đối chiếu với p95/p99 request latency và timestamp ứng dụng.

Một pause có thể xảy ra mà không ảnh hưởng đáng kể request nếu không có request in-flight; ngược lại, pause ngắn cũng có thể ảnh hưởng một số deadline nhạy cảm.

### 13.3. Heap trước và sau collection

Dùng `gc+heap` ở level phù hợp để xem occupancy/capacity. Phân biệt:

- Heap committed/capacity.
- Heap used.
- Live set sau collection.
- Heap max.
- Native memory ngoài heap.

Không kết luận leak từ một dòng heap used cao. Quan sát post-GC baseline qua nhiều chu kỳ.

### 13.4. Phase duration

Dùng `gc+phases` khi cần xác định phase nào chiếm thời gian. Nếu pause dài, tìm xem phần lớn thời gian nằm ở evacuation, reference processing, cleanup hoặc phase cụ thể của collector.

Tên phase và mức độ detail phụ thuộc JDK/collector.

### 13.5. GC log và JFR

GC log thường phù hợp cho timeline collection/pause và heap summary. JFR có thể bổ sung CPU, thread, allocation và runtime context. Dùng cả hai khi cần giải thích vì sao pause xảy ra và request nào bị ảnh hưởng.

## 14. Đọc safepoint log

### 14.1. Xác định operation

Safepoint log có thể cho biết VM operation hoặc lý do JVM yêu cầu thread đạt safepoint. Xác định operation trước khi kết luận GC là nguyên nhân.

### 14.2. Đo tổng thời gian

Tổng thời gian liên quan safepoint có thể bao gồm thời gian đi tới safepoint và thời gian thực hiện operation. Cách biểu diễn chi tiết tùy level/JDK.

Nếu log chỉ có một duration tổng, không tự suy ra phần TTSP và phần at-safepoint.

### 14.3. TTSP cao

Khi TTSP cao, xem xét:

- CPU scheduling delay hoặc CPU throttling.
- Thread đang chạy native/critical path.
- Thread chưa tới safepoint poll.
- Số lượng thread và hoạt động của process.
- Những yếu tố đặc thù của runtime/JDK.

Không mặc định đổi collector sẽ giảm TTSP.

### 14.4. Time-at-safepoint cao

Nếu thời gian operation khi đã dừng thread cao, xác định operation cụ thể. Nếu là GC, phân tích GC phase/heap; nếu không phải GC, điều tra subsystem tương ứng.

### 14.5. Correlate với application latency

Đặt safepoint interval cạnh request interval. Xác định overlap và phạm vi request bị ảnh hưởng. Tương quan thời gian là bằng chứng ban đầu; cần kiểm tra critical path và pattern lặp lại trước khi kết luận nhân quả.

## 15. Quy trình chẩn đoán theo tình huống

### 15.1. Startup chậm

1. Bật `class+load=info` và timestamp/uptime.
2. Đo thời gian từ process start tới readiness.
3. Xác định giai đoạn class load dày.
4. Kiểm tra dependency/classpath/source bất thường.
5. Đối chiếu JFR CPU/compilation và application startup spans.
6. Giảm log hoặc tắt sau khi đã thu đủ bằng chứng.

### 15.2. Metaspace tăng sau redeploy

1. Bật `class+load` và `class+unload`.
2. Theo dõi class loader stats nếu runtime hỗ trợ.
3. Đối chiếu Metaspace/GC logs.
4. Kiểm tra class unloading sau collection.
5. Nếu baseline vẫn tăng, lấy heap dump trong điều kiện phù hợp để tìm loader reference.
6. Không kết luận leak chỉ từ việc class load count cao.

### 15.3. p99 tăng nghi do GC

1. Bật `gc*=info` và `safepoint=info`.
2. Thêm `gc+heap=debug` nếu cần heap detail.
3. Đồng bộ timestamp với request metrics.
4. Xác định pause có overlap request không.
5. Nếu pause dài, tăng detail cho `gc+phases`.
6. Nếu TTSP lớn, tăng detail safepoint và kiểm tra CPU/scheduling.
7. Dùng JFR để bổ sung allocation/CPU/thread context.

### 15.4. JVM có pause nhưng không thấy GC

1. Kiểm tra safepoint log và VM operation.
2. Xác nhận GC selector có bao phủ đúng tag/level.
3. Kiểm tra event khác như deoptimization/class redefinition nếu runtime cung cấp.
4. Đối chiếu JFR và application metrics.
5. Không quy mọi safepoint cho GC.

### 15.5. Log volume quá lớn

1. Xác định selector nào tạo nhiều record.
2. Giảm wildcard xuống tag set cụ thể.
3. Hạ level trace/debug về info khi không còn cần.
4. Đặt rotation và retention.
5. Tách file theo subsystem.
6. Tắt cấu hình tạm sau khi kết thúc điều tra.

## 16. Các lỗi cấu hình thường gặp

### 16.1. Invalid tag set

Một selector có thể sai vì tag không tồn tại trên build đó hoặc kết hợp tag không hợp lệ. Đọc thông báo JVM, kiểm tra tag set và thử selector hẹp trên môi trường tương đương.

Không tự đổi tên tag theo suy đoán.

### 16.2. Không thấy log mong đợi

Kiểm tra:

- Selector có đúng tag set không?
- Level có đủ chi tiết không?
- Output có trỏ đúng file/stream không?
- File có quyền ghi không?
- Process có nhận đúng startup option không?
- Runtime có hỗ trợ tag/feature đó không?
- Log có bị rotation sang file khác không?

### 16.3. File không được tạo

Kiểm tra path, quyền ghi, filesystem read-only, disk space, quoting và option syntax. Trên container, path phải tồn tại trong filesystem namespace của process.

### 16.4. Log bị cắt hoặc thiếu dòng

Xem rotation, collector stdout, log shipping, disk pressure và process restart. Nếu ghi stdout/stderr, hệ thống thu thập bên ngoài có thể có giới hạn hoặc drop policy riêng.

### 16.5. Selector wildcard tạo quá nhiều log

Thay `gc*` bằng các selector cụ thể cần thiết như `gc+heap` hoặc `gc+phases`. Giữ info cho baseline và tăng debug trong cửa sổ ngắn.

### 16.6. Decorator khó tương quan

Nếu log không có timestamp hoặc uptime, khó đặt cạnh application logs. Bổ sung decorator phù hợp trong lần chạy tiếp theo hoặc dùng dữ liệu khác có timestamp rõ ràng. Không thể tái tạo chính xác timestamp đã không được ghi.

### 16.7. Runtime command không hỗ trợ

Nếu `jcmd <pid> VM.log` không khả dụng, xác nhận target JDK/vendor và dùng startup `-Xlog` trong lần triển khai phù hợp. Không giả định mọi process có dynamic logging configuration.

## 17. Chuyển từ cờ logging cũ

### 17.1. Class loading

Cờ cũ thường gặp:

~~~bash
-verbose:class
~~~

Có thể chuyển sang:

~~~bash
-Xlog:class+load=info,class+unload=info
~~~

Unified Logging cho phép chọn level, output, decorator và rotation rõ hơn.

### 17.2. GC

Một số cờ cũ:

~~~bash
-XX:+PrintGC
-XX:+PrintGCDetails
-XX:+PrintGCDateStamps
~~~

Cấu hình unified logging thường dùng:

~~~bash
-Xlog:gc*
~~~

Có thể thêm output và decorator:

~~~bash
-Xlog:gc*:file=gc.log:time,uptime,level,tags
~~~

Cờ cũ có thể vẫn được hỗ trợ như compatibility option ở một số JDK, nhưng không nên giả định chúng có mặt hoặc có semantics giống nhau ở mọi bản. Với JDK 9+, ưu tiên Unified Logging và kiểm tra tài liệu phiên bản đang dùng.

### 17.3. Safepoint

Một số runtime cũ dùng cờ thống kê safepoint riêng. Với JDK hỗ trợ Unified Logging, bắt đầu bằng:

~~~bash
-Xlog:safepoint=info
~~~

Nếu cần detail, tra tag set và level được hỗ trợ thay vì sao chép option cũ không còn phù hợp.

## 18. Thiết kế logging profile có thể vận hành

### 18.1. Baseline nhẹ

Một baseline có thể ghi GC và safepoint ở info:

~~~bash
-Xlog:gc*=info,safepoint=info:file=runtime.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Dùng làm điểm khởi đầu nếu volume và disk budget đã được kiểm tra.

### 18.2. Profile class loading cho startup

Bật class load/unload trong một lần khởi động có kiểm soát:

~~~bash
-Xlog:class+load=info,class+unload=info:file=class-lifecycle.log:time,uptime,level,tags:filecount=3,filesize=10M
~~~

Không nhất thiết giữ class load logging ở mọi instance trong toàn bộ vòng đời service.

### 18.3. Profile điều tra GC

~~~bash
-Xlog:gc*=info,gc+heap=debug,gc+phases=debug,safepoint=info:file=gc-investigation.log:time,uptime,level,tags:filecount=5,filesize=30M
~~~

Đây là profile chi tiết hơn. Đo log rate và overhead trên staging hoặc một instance canary trước khi mở rộng.

### 18.4. Tách baseline và temporary diagnostics

- Baseline: selector hẹp, info, rotation và retention ổn định.
- Temporary diagnostics: debug/trace có mục tiêu, duration ngắn, output riêng.
- Sau điều tra: khôi phục baseline và ghi lại thời điểm thay đổi.

### 18.5. Quản lý qua deployment config

Nếu log config cần duy trì qua restart, lưu startup option trong cấu hình triển khai được version control. Review thay đổi như một phần vận hành JVM; không chỉ thay trực tiếp trên một process rồi quên cập nhật các instance khác.

## 19. Checklist trước khi bật Unified Logging

- [ ] Đã xác nhận JDK vendor/version và Unified Logging support.
- [ ] Đã xác định câu hỏi chẩn đoán.
- [ ] Đã chọn tag set hẹp nhất có thể.
- [ ] Đã chọn level phù hợp.
- [ ] Đã chọn decorator có timestamp/uptime cần thiết.
- [ ] Đã chọn output destination rõ ràng.
- [ ] File path có quyền ghi và dung lượng phù hợp.
- [ ] Rotation/retention đã được cấu hình.
- [ ] Đã xem xét log volume và overhead.
- [ ] Đã kiểm tra selector trên JDK/build tương ứng.
- [ ] Đã xác định cách kiểm tra cấu hình thực tế.
- [ ] Có kế hoạch giảm/tắt temporary logging sau điều tra.
- [ ] Có timestamp để correlate với metrics/JFR/application logs.
- [ ] Log output được bảo vệ theo policy dữ liệu.

## 20. Những nhầm lẫn cần tránh

1. **Cho rằng Unified Logging có từ mọi JDK.** Cú pháp `-Xlog` áp dụng cho HotSpot từ JDK 9; JDK 8 dùng cơ chế cũ.
2. **Cho rằng tag là tên file hoặc subsystem duy nhất.** Một tag set có thể kết hợp nhiều tag.
3. **Cho rằng dấu cộng nghĩa là OR.** Selector `a+b` kết hợp tag trong cùng tag set.
4. **Cho rằng wildcard gc* chỉ bật một dòng GC tổng hợp.** Nó có thể chọn nhiều tag set liên quan GC và tạo log volume lớn.
5. **Cho rằng bật gc*=info sẽ tự động có mọi detail.** Level info có thể không đủ cho phase/heap detail.
6. **Cho rằng debug/trace luôn an toàn để bật lâu dài.** Log volume, I/O và overhead có thể tăng đáng kể.
7. **Cho rằng mọi tag set đều tồn tại trên mọi vendor/build.** Xác minh selector trên runtime đích.
8. **Cho rằng class load log chứng minh class initialization đã chạy.** Loading và initialization là giai đoạn khác nhau.
9. **Cho rằng không có class unload log chứng minh leak.** Unloading phụ thuộc class loader reachability và điều kiện GC.
10. **Cho rằng mọi safepoint đều là GC.** VM operation khác cũng có thể yêu cầu safepoint.
11. **Cho rằng safepoint duration chỉ là GC work.** Cần phân biệt TTSP và time-at-safepoint khi có dữ liệu.
12. **Cho rằng GC log heap used bằng live set chính xác.** Cách báo cáo và thời điểm collection ảnh hưởng diễn giải.
13. **Cho rằng timestamp decorator tự đồng bộ clock giữa các host.** Clock skew vẫn có thể tồn tại.
14. **Cho rằng uptime có thể so trực tiếp giữa hai process.** Uptime bắt đầu lại khi process restart.
15. **Cho rằng ghi stdout luôn miễn phí.** Log collector/backpressure có thể gây I/O và ingestion cost.
16. **Cho rằng rotation là retention đầy đủ.** Cần tính file archive, central logging và backup.
17. **Cho rằng VM.log thay đổi cấu hình sẽ tồn tại sau restart.** Runtime change thường chỉ áp dụng cho process hiện tại.
18. **Cho rằng dynamic logging command có trên mọi JVM.** Kiểm tra `jcmd <pid> help VM.log`.
19. **Cho rằng một file log có thể chứa mọi subsystem mà không gây nhiễu.** Tách file có thể giúp quản lý volume và phân tích.
20. **Cho rằng log gần thời điểm incident chứng minh nguyên nhân.** Cần correlate với request metrics, JFR và thread/runtime evidence.

## Kết luận

Unified Logging cung cấp một cách thống nhất để chọn log bằng tag, đặt level, thêm decorator và định tuyến output. Với class loading, bắt đầu bằng `class+load=info` và `class+unload=info`; với GC, dùng `gc*=info` làm baseline rồi tăng detail có mục tiêu bằng `gc+heap` hoặc `gc+phases`; với safepoint, bắt đầu bằng `safepoint=info` và tăng detail nếu cần phân tích TTSP hoặc operation.

Một cấu hình tốt phải cân bằng độ chi tiết với log volume, overhead, disk và khả năng phân tích. Chọn tag set hẹp, timestamp/uptime phù hợp, output có rotation và retention; xác minh tag/cú pháp trên đúng JDK. Khi cần thay đổi lúc runtime, tra `VM.log` trên process đích và ghi nhận thay đổi. Đặt class loading, GC và safepoint trên cùng timeline, rồi đối chiếu với JFR và application metrics để giải thích hành vi JVM bằng bằng chứng thay vì suy đoán từ một dòng log riêng lẻ.
