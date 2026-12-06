# Đọc unified GC log bằng `-Xlog` với tag, mức và thời gian

Garbage collection (GC) là hoạt động runtime có thể ảnh hưởng trực tiếp đến throughput, CPU usage và tail latency của ứng dụng Java. Khi một service xuất hiện pause dài, allocation pressure hoặc Full GC bất thường, GC log là một trong những nguồn bằng chứng đầu tiên cần thu thập. Từ JDK 9, HotSpot dùng **Unified JVM Logging** với tùy chọn `-Xlog`; GC và safepoint events được phân loại theo tag, mức log, output và decorators.

Đọc GC log không chỉ là tìm dòng có chữ `Pause`. Cần biết JVM đang chạy collector nào, selector đang thu những tag nào, mức log có đủ chi tiết không, timestamp dùng đồng hồ nào, file có bị rotate hoặc mất dữ liệu không, và một dòng log phản ánh pha nào của collection. Chọn log quá ít chi tiết có thể bỏ lỡ nguyên nhân; bật trace cho mọi tag có thể tạo lượng log lớn, tăng I/O và làm khó phân tích.

Bài học thuộc chương **Heap và cấu hình GC** của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi, mô hình bộ nhớ, GC đến luồng và quản lý tài nguyên; bài này tập trung vào cách cấu hình và diễn giải unified GC logging để xây dựng giả thuyết có thể kiểm chứng.

Sau bài học, bạn có thể:

- Giải thích cấu trúc selector của `-Xlog` và quan hệ giữa tag, tag set và level.
- Chọn tag/level phù hợp để theo dõi GC, heap, age, phases và safepoints.
- Chọn decorators để ghép log với timeline ứng dụng và các nguồn quan sát khác.
- Ghi log ra stdout, stderr hoặc file và cấu hình rotation.
- Phân biệt cấu hình lúc JVM khởi động với cấu hình động qua `jcmd`.
- Nhận diện khác biệt giữa unified logging từ JDK 9+ và GC logging kiểu cũ ở JDK 8.
- Đọc dòng GC log, heap before/after, pause duration và safepoint timing.
- Tránh các kết luận sai từ log thiếu tag, thiếu timestamp hoặc chỉ có một lần collection.
- Xây dựng quy trình thu thập, lưu trữ và phân tích GC log trong môi trường production.

## 1. Vì sao cần GC log?

GC log ghi lại những sự kiện và thông tin runtime liên quan garbage collection. Tùy collector, JDK và cấu hình, log có thể cho biết:

- Collection bắt đầu vì lý do nào.
- Loại collection: young, mixed, concurrent cycle, full hoặc tên tương ứng của collector.
- Heap usage trước và sau collection.
- Thời gian pause và thời gian từng pha.
- Eden, Survivor, Old hoặc region occupancy.
- Thông tin age/tenuring nếu collector hỗ trợ và tag được bật.
- Concurrent phases, allocation failure, evacuation failure hoặc humongous regions.
- Safepoint synchronization và VM operation timing.

GC log giúp trả lời các câu hỏi như:

1. Ứng dụng đang có bao nhiêu lần collection trong một phút?
2. Pause dài do thời gian đưa thread đến safepoint hay do GC operation?
3. Heap sau collection có giảm về mức ổn định không?
4. Old generation hoặc live set có tăng qua thời gian không?
5. Có allocation pressure, promotion pressure hoặc evacuation failure không?
6. Thay đổi collector/heap/ứng dụng có cải thiện latency và throughput không?

GC log không ghi lại mọi object allocation hoặc mọi reference. Nó là telemetry ở mức collection/phase/runtime, không phải heap dump. Để tìm object nào giữ memory, có thể cần heap histogram, heap dump, JFR allocation data hoặc công cụ chuyên biệt.

## 2. Unified JVM Logging và `-Xlog`

Unified JVM Logging được đưa vào HotSpot từ JDK 9. Nó gom nhiều nhóm log của JVM vào một hệ thống chung, có cấu trúc tag, level, output, decorators và output options.

Cú pháp tổng quát:

```text
-Xlog[:what[:output[:decorators[:output-options]]]]
```

Trong đó:

| Thành phần | Vai trò |
|---|---|
| `what` | Chọn tag/tag set và mức log cần ghi. |
| `output` | Chọn nơi ghi: stdout, stderr hoặc file. |
| `decorators` | Chọn metadata đính kèm mỗi record, ví dụ timestamp, level, tag và thread id. |
| `output-options` | Cấu hình output, ví dụ rotation theo kích thước và số file. |

Các thành phần sau `what` có thể bỏ qua để dùng cấu hình mặc định. Trong vận hành, nên ghi rõ output và decorators để log có thể được phân tích nhất quán giữa các lần chạy.

### 2.1. Xem cú pháp và tag được hỗ trợ trên JDK đang chạy

Đừng đoán tag từ tên collector hoặc copy selector từ một JDK khác. Dùng:

```bash
java -Xlog:help
```

Lệnh này hiển thị các tag có trên build, tag sets, mức log, decorators và cú pháp output. Tag và chi tiết log có thể thay đổi giữa các phiên bản JDK hoặc vendor build.

Với process đang chạy, xác nhận đúng runtime:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
```

Terminal `java` mặc định và process production có thể dùng JDK khác nhau. Hãy kiểm tra PID và JDK thực tế trước khi cấu hình.

## 3. Tag và tag set

Tag phân loại nhóm sự kiện JVM. Một record có thể mang một tag hoặc kết hợp nhiều tag. Một số tag thường hữu ích khi điều tra GC gồm:

| Tag | Nội dung thường gặp |
|---|---|
| `gc` | Sự kiện GC tổng quát, collection start/end và pause. |
| `heap` | Heap usage, vùng nhớ và trạng thái heap. |
| `age` | Age table và thông tin tuổi object nếu collector hỗ trợ. |
| `phases` | Các pha GC chi tiết. |
| `ergo` | Ergonomics: quyết định tự động của JVM/collector. |
| `ref` | Xử lý reference objects như Soft/Weak/Final/Phantom theo log của runtime. |
| `marking` | Các pha marking nếu collector có tag này. |
| `safepoint` | Global safepoint và thông tin đồng bộ liên quan. |

Danh sách này chỉ là điểm bắt đầu. Không phải mọi tag đều có trên mọi build; dùng `-Xlog:help` để xác nhận.

### 3.1. Selector cho một tag

```bash
java -Xlog:gc -jar app.jar
```

Selector này chọn tag set `gc` theo mức mặc định của selector. Để rõ ràng hơn, chỉ định level:

```bash
java -Xlog:gc=info -jar app.jar
```

### 3.2. Selector cho tổ hợp tag

```bash
java -Xlog:gc+heap=debug -jar app.jar
```

`gc+heap` chọn tag set có cả `gc` và `heap`. Đây là cách yêu cầu thông tin heap ở mức debug nếu tag set tồn tại trên runtime.

Ví dụ khác:

```bash
java -Xlog:gc+age=trace -jar app.jar
```

Selector này yêu cầu chi tiết age ở mức trace. Nếu collector/JDK không phát record cho tag set đó, file log có thể không có dòng tương ứng.

### 3.3. Wildcard `*`

Wildcard sau tag giúp chọn các tag sets có chứa tag được nêu:

```bash
java -Xlog:gc*=info -jar app.jar
```

`gc*` hữu ích khi cần nhiều nhóm log liên quan GC mà chưa muốn liệt kê từng tổ hợp tag. Nó có thể tạo nhiều record hơn `gc=info`.

### 3.4. Nhiều selector

Có thể phân cách nhiều selector bằng dấu phẩy:

```bash
java -Xlog:gc*=info,safepoint=info -jar app.jar
```

Ví dụ này bật GC tag sets và safepoint ở mức info. Mỗi selector có thể có level riêng.

### 3.5. Chọn mức cho tất cả tag

```bash
java -Xlog:all=warning -jar app.jar
```

Đây là cấu hình rộng, có thể hữu ích trong tình huống đặc biệt nhưng thường không phải lựa chọn đầu tiên để chẩn đoán GC. Hãy ưu tiên selector hẹp theo vấn đề cần điều tra.

## 4. Các mức log

Unified logging có các mức chính:

| Level | Ý nghĩa khái quát | Khi nào dùng |
|---|---|---|
| `off` | Tắt record ở selector đó. | Khi cần loại bỏ một nhóm log cụ thể. |
| `error` | Lỗi nghiêm trọng. | Chỉ cần lỗi runtime. |
| `warning` | Cảnh báo. | Theo dõi tín hiệu bất thường với lượng log thấp. |
| `info` | Sự kiện thông tin thường dùng. | Baseline GC log trong production. |
| `debug` | Chi tiết phục vụ điều tra. | Tìm hiểu heap, phase hoặc quyết định collector. |
| `trace` | Chi tiết rất sâu. | Điều tra có mục tiêu trong thời gian giới hạn. |
| `develop` | Thông tin phục vụ phát triển/debug JVM, nếu build hỗ trợ. | Thường không dùng trên production build thông thường. |

Level cao hơn về chi tiết bao gồm nhiều record hơn. Ví dụ, `debug` thường bao gồm thông tin ở `info` và `warning` cho selector tương ứng; `trace` có thể rất dày.

### 4.1. Chọn level theo câu hỏi

- Cần timeline collection và pause: bắt đầu với `gc*=info`.
- Cần heap region/heap usage: thêm `gc+heap=debug` nếu có.
- Cần age/tenuring: thử `gc+age=trace`.
- Cần phase breakdown: thử `gc+phases=debug` hoặc tag tương ứng được liệt kê trên runtime.
- Cần thời gian global safepoint: thêm `safepoint=info` hoặc mức chi tiết được hỗ trợ.

Không bật `trace` cho mọi tag trong thời gian dài nếu chưa đánh giá volume, disk và overhead. Hãy tăng độ chi tiết theo giả thuyết cần kiểm chứng.

## 5. Decorators: thời gian và metadata của record

Decorator là metadata được thêm vào mỗi record log. Các decorators thường hữu ích gồm:

| Decorator | Ý nghĩa |
|---|---|
| `time` | Thời gian theo đồng hồ ngày/giờ của hệ thống. |
| `uptime` | Thời gian đã trôi qua kể từ khi JVM khởi động. |
| `timemillis` | Timestamp dạng millisecond theo wall clock. |
| `uptimemillis` | Uptime dạng millisecond. |
| `timenanos` | Timestamp dạng nanosecond theo wall clock representation của runtime. |
| `uptimenanos` | Uptime dạng nanosecond. |
| `pid` | Process id. |
| `tid` | Thread id theo runtime/log format. |
| `level` | Mức log của record. |
| `tags` | Tag set gắn với record. |
| `none` | Không thêm decorators. |

Danh sách và format có thể khác theo JDK. Dùng `java -Xlog:help` để xác nhận decorators có trên runtime.

### 5.1. Wall-clock time và uptime

`time` giúp đối chiếu log với thời điểm deploy, request log, alert và metrics từ hệ thống khác. Tuy nhiên, wall clock có thể bị điều chỉnh bởi NTP hoặc thay đổi đồng hồ hệ thống.

`uptime` tăng theo thời gian từ lúc JVM khởi động và phù hợp để sắp xếp sự kiện trong cùng một process. Khi so sánh nhiều process, uptime không dùng chung mốc; cần kết hợp PID và wall-clock timestamp.

Trong production, thường nên ghi cả hai:

```bash
-Xlog:gc*=info:file=logs/gc.log:time,uptime,level,tags
```

### 5.2. Vì sao cần `pid`, `tid`, `level`, `tags`?

- `pid` giúp phân biệt log từ nhiều JVM/process.
- `tid` hỗ trợ nhận diện thread tạo record, đặc biệt khi xem concurrent GC phases hoặc runtime events.
- `level` cho biết độ chi tiết đã được phát.
- `tags` giúp hiểu record thuộc nhóm sự kiện nào.

Nếu file được thu thập từ nhiều container hoặc process, nên giữ cả metadata từ log collector như hostname, pod/container id và service instance.

## 6. Chọn output: stdout, stderr hoặc file

Unified logging có thể ghi ra các output khác nhau.

### 6.1. Ghi ra stdout

```bash
java -Xlog:gc*=info:stdout:time,uptime,level,tags -jar app.jar
```

Phù hợp với container platforms nơi runtime log collector thu stdout/stderr. Cần kiểm tra chính sách log driver, retention và giới hạn log ingestion.

### 6.2. Ghi ra stderr

```bash
java -Xlog:gc*=info:stderr:time,uptime,level,tags -jar app.jar
```

Có thể hữu ích khi môi trường triển khai phân luồng stdout và stderr. Hãy bảo đảm hệ thống log collector không bỏ qua stderr.

### 6.3. Ghi ra file

```bash
java -Xlog:gc*=info:file=gc.log:time,uptime,level,tags -jar app.jar
```

Thư mục chứa file cần tồn tại và process phải có quyền ghi. Trong production, đặt log ở volume có dung lượng/retention được quản lý; không ghi vào filesystem ephemeral nếu cần giữ log sau khi container bị thay thế.

## 7. Log rotation bằng output options

GC log có thể tăng liên tục. Nếu ghi một file không giới hạn, disk có thể đầy và ảnh hưởng ứng dụng. Unified logging hỗ trợ rotation theo kích thước và số file trên file output.

Ví dụ:

```bash
java \
  -Xlog:gc*=info:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

Trong ví dụ, JVM giữ một nhóm file log xoay vòng theo giới hạn cấu hình: tối đa năm file và ngưỡng kích thước 20 MB cho mỗi file theo cơ chế rotation của runtime. Khi đạt giới hạn, file cũ có thể bị thay thế theo vòng quay; đây không phải kho lưu trữ dài hạn.

### 7.1. Chọn kích thước và số file

Hãy ước lượng:

- Log volume mỗi phút/giờ với selector và level đã chọn.
- Thời gian cần lưu để điều tra sự cố.
- Disk quota của container/host.
- Số JVM instances đang ghi log.
- Cách log collector thu thập và lưu trữ file đã rotate.

Nếu log volume cao, giảm selector/level hoặc dùng external log rotation/collection theo kiến trúc vận hành. Không để nhiều cơ chế rotation cùng quản lý một file nếu chưa hiểu cách chúng tương tác.

### 7.2. Kiểm tra file sau khi rotate

Khi điều tra incident, cần thu đủ các file thuộc cùng một vòng log. File hiện tại có thể chỉ chứa phần mới; sự kiện mở đầu của chuỗi có thể nằm trong file đã rotate. Sắp xếp theo timestamp và uptime, đồng thời giữ tên file gốc để không đảo thứ tự.

## 8. Cấu hình GC log thường dùng

Các ví dụ sau dùng HotSpot JDK 9+; hãy kiểm tra tag/level bằng `-Xlog:help` trên JDK đích.

### 8.1. Baseline production

```bash
java \
  -Xms1g -Xmx1g \
  -Xlog:gc*=info:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

Mục tiêu là có timeline collection, pause và các record GC ở mức info. `-Xms`/`-Xmx` chỉ là ví dụ heap size, không phải giá trị khuyến nghị chung.

### 8.2. GC cùng safepoint

```bash
java \
  -Xlog:gc*=info,safepoint=info:file=logs/gc-safepoint.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

Kết hợp hai nhóm log để phân tích collection pause và global safepoint coordination trong cùng timeline. Một số chi tiết safepoint có thể yêu cầu mức debug hoặc tag khác tùy JDK.

### 8.3. Xem heap và phase chi tiết hơn

```bash
java -Xlog:gc*=info,gc+heap=debug,gc+phases=debug:file=logs/gc-detail.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
```

Chỉ bật phase detail khi cần tìm pha tốn thời gian. Kiểm tra `gc+phases` có trên runtime và đánh giá lượng log trước khi giữ cấu hình lâu dài.

### 8.4. Age/tenuring detail

```bash
java -Xlog:gc*=info,gc+age=trace:file=logs/gc-age.log:time,uptime,level,tags -jar app.jar
```

Phù hợp khi điều tra survivor occupancy, age distribution và promotion. Tag age có ý nghĩa khác nhau tùy collector; không phải collector nào cũng có Eden/Survivor theo mô hình cổ điển.

### 8.5. Debug tạm thời

```bash
java -Xlog:gc*=debug:file=logs/gc-debug.log:time,uptime,level,tags:filecount=3,filesize=50M -jar app.jar
```

Debug có thể tăng volume đáng kể. Hãy đặt thời gian thu thập, disk quota và người chịu trách nhiệm tắt/giảm mức sau khi điều tra.

## 9. Cấu hình động khi JVM đang chạy

Trong nhiều tình huống, không thể restart service chỉ để tăng GC logging. HotSpot cung cấp diagnostic command `VM.log` qua `jcmd` để liệt kê và thay đổi logging configuration ở runtime trong các phiên bản hỗ trợ.

Trước tiên xem đúng syntax của JDK đang chạy:

```bash
jcmd <pid> help VM.log
jcmd <pid> VM.log list
```

Ví dụ cấu hình thêm GC logging:

```bash
jcmd <pid> VM.log output=gc-dynamic.log what='gc*=debug' decorators='time,uptime,level,tags'
```

Cú pháp chi tiết của `VM.log` có thể khác theo JDK/vendor. Dùng phần `help VM.log` trên process mục tiêu trước khi chạy; xác nhận output và selector thực tế sau khi cấu hình bằng `VM.log list`.

### 9.1. Ưu điểm và giới hạn

Ưu điểm:

- Bật thêm log khi incident đang xảy ra mà không cần restart.
- Có thể giới hạn thời gian điều tra và thu thập thêm evidence.
- Có thể kiểm tra các logging outputs đang hoạt động.

Giới hạn:

- Không thể tái tạo những sự kiện đã xảy ra trước khi bật log.
- Mức debug/trace có thể tạo volume lớn trong lúc service đang chịu tải.
- Quyền attach và khả năng dùng `jcmd` phụ thuộc user/process/container permissions.
- Cấu hình động có thể không tồn tại sau khi JVM restart; cần ghi lại thay đổi nếu muốn cấu hình startup nhất quán.

### 9.2. Trả logging về mức phù hợp

Sau khi điều tra, xem lại:

```bash
jcmd <pid> VM.log list
jcmd <pid> help VM.log
```

Dùng cú pháp disable/selector được `help VM.log` của runtime cung cấp để tắt output hoặc giảm level đã thêm. Không đoán cú pháp disable vì các tùy chọn có thể khác theo JDK. Xác nhận lại bằng `VM.log list` và kiểm tra file log không tiếp tục tăng ngoài dự kiến.

## 10. JDK 8 và GC logging kiểu cũ

JDK 8 HotSpot chưa có unified logging `-Xlog` như JDK 9+. GC logging thường dùng các flags cũ, ví dụ:

```bash
java \
  -Xms1g -Xmx1g \
  -Xloggc:gc.log \
  -XX:+PrintGCDetails \
  -XX:+PrintGCDateStamps \
  -XX:+PrintGCTimeStamps \
  -XX:+UseGCLogFileRotation \
  -XX:NumberOfGCLogFiles=5 \
  -XX:GCLogFileSize=20M \
  -jar app.jar
```

Các flags legacy phụ thuộc HotSpot JDK 8 distribution/update. Hãy kiểm tra `java -XX:+PrintFlagsFinal -version` và tài liệu runtime đang triển khai.

Từ JDK 9, nên ưu tiên unified logging vì cú pháp tag/level/decorator thống nhất và khả năng cấu hình runtime tốt hơn. Một số legacy flags có thể còn được hỗ trợ như alias hoặc bị deprecated trong một số phiên bản; không dựa vào chúng làm cấu hình mới nếu đã có `-Xlog`.

## 11. Đọc một dòng GC log

Output thực tế phụ thuộc JDK, collector và selector. Một dòng minh họa có thể trông như:

```text
[2026-12-05T10:15:20.123+0700][12.345s][info][gc] GC(42) Pause Young (Normal) (G1 Evacuation Pause) 256M->96M(512M) 8.7ms
```

Đây là dòng giả lập để giải thích cấu trúc, không phải format được bảo đảm nguyên vẹn cho mọi phiên bản. Có thể đọc các thành phần:

| Thành phần | Ý nghĩa |
|---|---|
| `2026-12-05T...` | Wall-clock timestamp từ decorator `time`. |
| `12.345s` | Uptime từ lúc JVM khởi động. |
| `info` | Level của record. |
| `gc` | Tag set. |
| `GC(42)` | Identifier của collection event trong log. |
| `Pause Young` | Nhóm collection/pause theo collector. |
| `G1 Evacuation Pause` | Cause/loại pha theo G1 trong ví dụ. |
| `256M->96M(512M)` | Heap usage trước/sau và capacity được báo trong record. |
| `8.7ms` | Thời gian pause được record báo. |

Không suy ra rằng `96M` là live set chính xác sau full collection trong mọi trường hợp. Đây là heap usage theo record và collection phase cụ thể; để đánh giá retained live set, cần xem loại collection, thời điểm, heap summary và các nguồn bằng chứng khác.

### 11.1. Collection id

Các record có thể dùng cùng collection id như `GC(42)` để ghép nhiều dòng thuộc cùng một GC event. Khi lọc log, giữ các dòng cùng id thay vì chỉ giữ dòng pause đầu tiên; phase details có thể giải thích thời gian bị tiêu thụ.

### 11.2. Before/after không phải toàn bộ câu chuyện

Heap usage trước/sau cho biết mức sử dụng ở các mốc cụ thể. Để hiểu hiệu năng, cần thêm:

- Collection cause và loại collector phase.
- Pause duration và phase breakdown.
- Allocation rate trước collection.
- Old/region occupancy và promotion.
- Concurrent cycle activity.
- Application throughput và latency trong cùng thời gian.

## 12. Phân tích safepoint timing

GC pause và safepoint có liên quan nhưng không phải cùng một khái niệm. Một global safepoint yêu cầu Java threads đến trạng thái an toàn trước khi VM operation thực hiện công việc cần phối hợp toàn cục.

Khi bật:

```bash
-Xlog:safepoint=info
```

log có thể ghi thông tin về việc VM yêu cầu safepoint, thời gian đồng bộ các thread và thời gian ở safepoint. Chi tiết field/format thay đổi theo JDK.

Khi đọc, phân biệt:

- **Time to safepoint / synchronization:** thời gian chờ các thread tham gia trạng thái an toàn.
- **At-safepoint / VM operation:** thời gian VM thực hiện operation sau khi đạt điều kiện.
- **Cleanup/other timing:** các pha phụ trợ nếu log cung cấp.

Nếu tổng pause dài nhưng VM operation ngắn, có thể một thread mất nhiều thời gian để đến safepoint. Nếu synchronization ngắn nhưng operation dài, cần xem GC phase hoặc VM operation. Đừng mặc định mọi safepoint đều do GC; các VM operations khác cũng có thể yêu cầu global safepoint.

## 13. Từ log đến giả thuyết chẩn đoán

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng tiếp theo |
|---|---|---|
| Young GC thường xuyên, pause ngắn | Allocation rate cao hoặc young sizing chưa phù hợp. | Allocation profiling, young occupancy, workload rate. |
| Pause dài ở evacuation | Nhiều object sống sót, copy/scan work lớn hoặc memory pressure. | Phase logs, survivor/region occupancy, live set. |
| Old occupancy tăng sau collection | Object được giữ lâu, promotion cao hoặc cache/queue tăng. | Old region/heap summary, heap histogram/dump. |
| Full GC lặp lại | Heap pressure, allocation failure, fragmentation hoặc collector-specific issue. | Full GC cause, heap before/after, native/heap metrics. |
| Safepoint synchronization dài | Một hoặc nhiều thread đến safepoint chậm. | Safepoint log, thread dump, JFR execution/native samples. |
| VM operation dài | GC hoặc thao tác runtime tại safepoint tốn thời gian. | Phase breakdown và loại VM operation. |
| GC log file bị thiếu đoạn | Rotation, log collector, disk full hoặc selector không ghi đủ. | File list, rotation settings, disk/collector status. |
| Không có record age | Tag/level không phù hợp hoặc collector không phát record đó. | `-Xlog:help`, selector và collector. |

Các dấu hiệu này tạo giả thuyết, không phải kết luận. Ví dụ, heap usage sau young GC cao không tự chứng minh leak; object có thể còn reachable và sẽ được thu gom ở pha khác. Cần so sánh nhiều chu kỳ và live set.

## 14. Quy trình thu thập GC log trong production

Một cấu hình baseline nên trả lời được câu hỏi mà không tạo volume quá lớn.

1. **Xác nhận runtime:** JDK vendor/version, collector, PID, container và flags hiện tại.
2. **Chọn selector:** bắt đầu với `gc*=info`; thêm `safepoint=info` nếu cần phân tích global pause.
3. **Chọn decorators:** ghi `time,uptime,level,tags`; cân nhắc `pid,tid` nếu cần tương quan.
4. **Chọn output:** stdout/stderr cho centralized logging hoặc file có rotation và retention rõ ràng.
5. **Ước lượng volume:** chạy với workload đại diện, kiểm tra dung lượng và ingestion cost.
6. **Thu đồng bộ metrics:** throughput, p95/p99 latency, CPU, heap, request rate và downstream latency.
7. **Bảo toàn file:** thu tất cả rotated files, giữ thứ tự và metadata process.
8. **Tăng detail có mục tiêu:** thêm heap/phase/age debug hoặc trace khi baseline cho thấy câu hỏi cụ thể.
9. **Đánh dấu thay đổi:** ghi thời điểm bật/tắt log, selector và lý do để người phân tích hiểu timeline.
10. **Khôi phục cấu hình:** sau incident, giảm mức log hoặc trở về baseline; kiểm tra disk và log ingestion.

### 14.1. Ví dụ baseline đề xuất

```bash
java \
  -Xlog:gc*=info,safepoint=info:file=logs/gc.log:time,uptime,pid,tid,level,tags:filecount=5,filesize=20M \
  -jar app.jar
```

Đây là điểm khởi đầu để minh họa, không phải cấu hình tối ưu chung. Kiểm tra decorators có trên JDK, chọn path tồn tại, và điều chỉnh rotation theo log volume/retention thực tế.

## 15. Lọc và đọc log có hệ thống

Khi có file log, nên phân tích theo từng collection id và theo timeline thay vì đọc rời rạc.

Các bước:

1. Xác định JVM start time và khoảng thời gian incident.
2. Lọc các record `[gc]` và `[safepoint]` trong khoảng đó.
3. Gom các dòng theo `GC(n)` để giữ đủ phase details.
4. Tính tần suất collection và tổng pause time trong từng cửa sổ.
5. So sánh heap before/after và xu hướng occupancy.
6. Xem phase breakdown của các pause dài nhất.
7. Ghép safepoint synchronization với GC pause để phân biệt thời gian chờ và thời gian operation.
8. So với request latency, throughput, CPU và allocation metrics.
9. Tạo giả thuyết rồi kiểm chứng bằng JFR, heap analysis hoặc thay đổi có kiểm soát.

Ví dụ lệnh lọc trên Linux:

```bash
grep -E '\[gc|\[safepoint' gc.log
```

Tìm collection id hoặc chuỗi pause dài:

```bash
grep 'Pause' gc.log
grep 'GC(42)' gc.log
```

Các lệnh chỉ là cách lọc text đơn giản; log có thể được rotate, multiline hoặc format khác. Với production pipeline, nên dùng parser hỗ trợ unified logging thay vì dựa vào regex đơn giản cho mọi JDK.

## 16. Ghép GC log với JFR và metrics

GC log thường cho timeline GC/heap/pause; JFR cung cấp thêm góc nhìn runtime như allocation samples, thread activity, CPU samples, monitor contention và các GC events tùy profile.

Bắt JFR trong một cửa sổ có vấn đề:

```bash
jcmd <pid> JFR.start name=gc-investigation settings=profile duration=120s filename=gc-investigation.jfr
```

Đọc metadata và summary:

```bash
jfr summary gc-investigation.jfr
jfr metadata gc-investigation.jfr
```

Tên event, fields và mặc định phụ thuộc JDK/profile. Hãy dùng metadata để xác nhận trước khi lọc. JFR allocation events có thể là sampling; không mặc định mỗi allocation đều được ghi.

Một bảng đối chiếu hữu ích:

| Nguồn | Câu hỏi |
|---|---|
| GC log | Collection nào xảy ra, pause bao lâu, heap thay đổi ra sao? |
| Safepoint log | Thread synchronization hay VM operation chiếm thời gian? |
| JFR | Allocation/CPU/thread/lock activity nào trùng thời điểm? |
| Application metrics | Throughput và p95/p99 latency có bị ảnh hưởng? |
| OS/container metrics | CPU throttling, memory pressure hoặc I/O có xảy ra? |

Không quy mọi latency spike trùng với GC pause thành lỗi GC. Hãy so sánh thời gian, mức độ ảnh hưởng và các nguyên nhân cạnh tranh.

## 17. Các lỗi cấu hình thường gặp

| Cấu hình/lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng tag không có trên JDK | Không có record như mong đợi hoặc JVM báo cấu hình không hợp lệ tùy trường hợp. | Xem `java -Xlog:help`. |
| Bật `trace` cho quá nhiều tag | Log volume và I/O tăng mạnh. | Thu hẹp selector, giảm level, giới hạn thời gian. |
| Không ghi timestamp | Khó ghép với application logs/metrics. | Thêm `time` và `uptime`. |
| Chỉ ghi uptime nhưng cần đối chiếu nhiều process | Uptime không có chung mốc giữa JVMs. | Thêm wall-clock time và PID. |
| Ghi file không rotation | Disk có thể đầy. | Cấu hình `filecount`/`filesize` hoặc log pipeline phù hợp. |
| Rotation quá nhỏ | Incident dài có thể bị ghi đè trước khi thu thập. | Ước lượng volume và retention. |
| Không thu các file đã rotate | Timeline bị thiếu phần đầu. | Thu đủ file và sắp xếp theo timestamp/uptime. |
| Nhầm JDK 8 flags với JDK 17+ | JVM không hiểu flag hoặc cấu hình không hoạt động như dự kiến. | Kiểm tra runtime và dùng đúng logging syntax. |
| Chỉ xem một dòng `Pause` | Bỏ qua phase breakdown hoặc safepoint synchronization. | Gom theo collection id và xem toàn bộ timeline. |
| Cho rằng GC log là heap dump | Không thể biết object nào giữ reference chỉ từ GC log. | Dùng heap histogram/dump hoặc JFR khi cần. |

## 18. Bài thực hành: cấu hình và phân tích unified GC log

Mục tiêu là tạo một workload có allocation, thu GC log với các tag khác nhau và phân tích pause/heap timeline. Thực hành dùng HotSpot JDK 9+; nếu dùng JDK 8, thay bằng legacy GC logging và lưu ý format khác.

### 18.1. Tạo workload

```java
import java.util.ArrayList;
import java.util.List;

public class GcLogDemo {
    private static final List<byte[]> retained = new ArrayList<>();
    private static volatile byte[] sink;

    public static void main(String[] args) throws InterruptedException {
        for (int batch = 0; batch < 150; batch++) {
            for (int i = 0; i < 2_000; i++) {
                byte[] value = new byte[4 * 1024];
                value[0] = (byte) i;

                if (i % 200 == 0) {
                    retained.add(value);
                } else {
                    sink = value;
                }
            }

            System.out.println("batch=" + batch
                    + ", retained=" + retained.size());
            Thread.sleep(30);
        }
    }
}
```

Phần lớn array bị thay thế khỏi `sink` và có thể trở thành unreachable; một tỷ lệ nhỏ được giữ trong static list. Đây là workload quan sát GC, không phải benchmark hiệu năng.

### 18.2. Biên dịch và chạy với baseline log

```bash
javac GcLogDemo.java
mkdir -p logs
java -Xms128m -Xmx128m \
  -Xlog:gc*=info,safepoint=info:file=logs/gc.log:time,uptime,level,tags:filecount=3,filesize=10M \
  GcLogDemo
```

Trên Windows PowerShell, tạo thư mục trước bằng `New-Item -ItemType Directory -Force logs`; sau đó chạy lệnh `java` với cùng một đối số `-Xlog` trên một dòng. Dùng cú pháp path phù hợp với shell.

### 18.3. Chạy thêm một lần với detail

```bash
java -Xms128m -Xmx128m \
  -Xlog:gc*=info,gc+heap=debug,gc+phases=debug,gc+age=trace:file=logs/gc-detail.log:time,uptime,level,tags:filecount=3,filesize=10M \
  GcLogDemo
```

Nếu tag không tồn tại trên runtime, hãy sửa selector dựa trên `java -Xlog:help`. Không so sánh trực tiếp thời gian chạy hai lần nếu workload, môi trường và JIT warm-up không được kiểm soát.

### 18.4. Các câu hỏi phân tích

- Có bao nhiêu young collections trong mỗi lần chạy?
- Pause duration có ổn định không?
- Heap usage trước/sau collection thay đổi thế nào?
- Có thông tin Eden/Survivor/Old hoặc region occupancy không?
- Age table và tenuring threshold có xuất hiện không?
- Old occupancy có tăng theo số batch không?
- Safepoint synchronization có chiếm phần đáng kể trong pause không?
- Log volume khác nhau thế nào giữa baseline và detail configuration?

### 18.5. Ghi kết quả

| Chỉ số | Baseline | Detail |
|---|---:|---:|
| Số collection | Ghi từ log | Ghi từ log |
| Tổng pause time | Tính từ pause records | Tính từ pause records |
| Pause p95/max | Tính từ log | Tính từ log |
| Heap after collection | Ghi theo collection | Ghi theo collection |
| Promotion/Old growth | Ghi nếu log hỗ trợ | Ghi nếu log hỗ trợ |
| Kích thước log | Đo file thực tế | Đo file thực tế |
| Thời gian chạy | Đo cùng môi trường | Đo cùng môi trường |

Không kết luận detail logging làm GC chậm chỉ từ hai lần chạy đơn lẻ. Logging có overhead, nhưng workload variation, JIT warm-up, OS scheduling và GC ergonomics cũng có thể làm kết quả thay đổi.

## 19. Checklist trước khi đưa GC log vào production

1. JDK vendor/version và collector đã được xác nhận chưa?
2. Selector dùng tag thực sự có trên runtime chưa?
3. Level có đủ thông tin nhưng không quá chi tiết không?
4. Có cả wall-clock time và uptime không?
5. Có PID/tags/level để phân biệt process và record không?
6. Output có được thu thập ổn định từ stdout/stderr hoặc file không?
7. File rotation và disk quota có được cấu hình không?
8. Log collector có giữ đủ rotated files và thứ tự không?
9. Có correlation với request latency, throughput, CPU và memory metrics không?
10. Có quy trình bật debug/trace tạm thời và đưa về baseline không?
11. Có biết giới hạn của GC log và khi nào cần JFR/heap dump không?
12. Log có chứa thông tin môi trường nhạy cảm cần kiểm soát quyền truy cập/retention không?

## 20. Tự kiểm tra

**Tình huống 1:** `-Xlog:gc*=info` khác `-Xlog:gc=info` thế nào?

**Gợi ý:** Selector wildcard có thể chọn nhiều tag sets chứa tag `gc`; selector chính xác chỉ chọn tag set `gc`. Wildcard thường tạo nhiều record hơn.

**Tình huống 2:** Vì sao nên ghi cả `time` và `uptime`?

**Gợi ý:** `time` giúp ghép với hệ thống ngoài; `uptime` cho thứ tự thời gian ổn định trong cùng JVM.

**Tình huống 3:** Log có `Pause Young ... 256M->96M(512M) 8ms`. Có thể kết luận live set chính xác là 96 MB không?

**Gợi ý:** Không. Đây là heap usage tại mốc record/collection cụ thể; cần xem loại collection, collector semantics và các heap summary khác.

**Tình huống 4:** Vì sao cần gom các dòng có cùng `GC(n)`?

**Gợi ý:** Một collection có thể phát nhiều record phase/heap; chỉ xem dòng pause có thể bỏ lỡ nguyên nhân tốn thời gian.

**Tình huống 5:** Safepoint synchronization dài nhưng GC phase ngắn gợi ý điều gì?

**Gợi ý:** Có thể một thread đến safepoint chậm; cần kiểm tra safepoint log, thread dump và JFR.

**Tình huống 6:** Tại sao `-Xlog:all=trace` không phải cấu hình production mặc định?

**Gợi ý:** Log volume, I/O và chi phí quan sát có thể tăng mạnh; nên chọn tag/level theo giả thuyết.

**Tình huống 7:** JDK 8 không nhận `-Xlog:gc*`. Nên làm gì?

**Gợi ý:** Dùng legacy GC logging flags phù hợp JDK 8; không áp dụng unified logging syntax của JDK 9+.

**Tình huống 8:** Không thấy `gc+age` record có chứng minh không có object sống sót không?

**Gợi ý:** Không. Tag có thể không tồn tại/không được bật, collector không phát thông tin age theo cách đó hoặc level chưa đủ.

## Kết luận

Unified JVM Logging cung cấp một cách thống nhất để thu thập GC và safepoint evidence từ HotSpot JDK 9+. `-Xlog` cho phép chọn tag/tag set, mức log, output, decorators và rotation. Bắt đầu với selector hẹp ở mức info, ghi cả wall-clock time và uptime, lưu PID/tags/level, và quản lý file rotation. Khi cần điều tra sâu, thêm heap/phase/age detail có mục tiêu và chỉ trong thời gian phù hợp. Đọc log theo collection id, tách heap before/after, pause, phase và safepoint synchronization; sau đó đối chiếu JFR, application metrics và OS metrics. GC log giúp hình thành giả thuyết về runtime, nhưng không thay thế heap dump hoặc bằng chứng về object retention.
