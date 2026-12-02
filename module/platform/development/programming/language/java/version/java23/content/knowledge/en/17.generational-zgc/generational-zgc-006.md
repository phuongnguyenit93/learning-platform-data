# Chọn ZGC bằng `-XX:+UseZGC` theo JDK hỗ trợ

## Mục tiêu

Sau bài này, bạn có thể:

- Chọn rõ ZGC khi khởi chạy JVM bằng `-XX:+UseZGC`.
- Hiểu collector mặc định của JDK 27 khi không chỉ định tùy chọn GC.
- Phân biệt mốc Generational ZGC được giới thiệu, trở thành mặc định và loại bỏ chế độ không phân thế hệ.
- Tránh dùng `-XX:+ZGenerational` hoặc `-XX:-ZGenerational` như cấu hình hiện hành.
- Kiểm tra collector và các cờ JVM thực sự có hiệu lực bằng `jcmd`.
- Bật Unified GC Logging để xác nhận collector lúc khởi động và theo dõi hoạt động thu gom.
- Chọn collector dựa trên mục tiêu latency, throughput, CPU, bộ nhớ và kết quả benchmark.

## Trạng thái ZGC trong JDK hiện hành

ZGC là garbage collector độ trễ thấp của HotSpot. Phần lớn công việc tốn kém như đánh dấu object còn sống và di chuyển object được thực hiện đồng thời với các luồng ứng dụng. Thiết kế này hướng đến pause ngắn, đổi lại GC sử dụng CPU và có thể làm giảm throughput so với một số collector khác.

Trên JDK 27, **G1 là collector mặc định trong mọi môi trường** nếu ứng dụng không chỉ định collector khác. Thay đổi này được hoàn tất qua JEP 523: trước JDK 27, HotSpot có thể chọn Serial GC trong một số môi trường bị giới hạn tài nguyên; từ JDK 27, G1 được chọn mặc định nhất quán.

Muốn sử dụng ZGC, hãy chọn tường minh bằng:

```bash
-XX:+UseZGC
```

Không có chuyện JVM tự chọn ZGC chỉ vì ứng dụng có heap lớn hoặc cần latency thấp. Nếu không có tùy chọn chọn collector khác, JDK 27 sử dụng G1.

## Chọn collector rõ ràng khi khởi chạy

Ví dụ khởi chạy ứng dụng với ZGC:

```bash
java -XX:+UseZGC -Xms2g -Xmx6g -jar application.jar
```

Ý nghĩa các tùy chọn:

- `-XX:+UseZGC`: yêu cầu HotSpot sử dụng ZGC.
- `-Xms2g`: đặt heap ban đầu là 2 GB.
- `-Xmx6g`: đặt giới hạn heap tối đa là 6 GB.
- `-jar application.jar`: chạy ứng dụng từ file JAR.

Các giá trị heap chỉ là ví dụ. Chọn heap theo live set, tốc độ cấp phát, giới hạn bộ nhớ của container hoặc máy chủ và khoảng dự phòng cần thiết khi GC chạy đồng thời. ZGC không tự làm cho ứng dụng dùng ít bộ nhớ hơn; nếu ứng dụng giữ một live set lớn, heap vẫn phải đủ để chứa dữ liệu đó.

Nếu không chỉ định collector:

```bash
java -Xms2g -Xmx6g -jar application.jar
```

Trên JDK 27, HotSpot chọn G1 theo mặc định. Hai lệnh có thể chạy cùng một ứng dụng nhưng dùng collector khác nhau, do đó cần đo hiệu năng trong môi trường gần với production trước khi quyết định.

Không nên truyền đồng thời nhiều cờ chọn collector như `-XX:+UseZGC` và `-XX:+UseG1GC`. Hãy chọn một collector rõ ràng để tránh cấu hình mâu thuẫn và dễ xác minh hành vi lúc chạy.

## Lịch sử Generational ZGC và những cờ đã bị loại bỏ

Generational ZGC là chế độ ZGC chia heap thành young generation và old generation. Chế độ này tận dụng giả thuyết rằng nhiều object được cấp phát sẽ trở thành rác sớm, trong khi một tập nhỏ hơn tồn tại lâu.

| Phiên bản | Thay đổi | Cách hiểu khi cấu hình |
|---|---|---|
| JDK 21 | JEP 439 giới thiệu Generational ZGC. | Có thể chọn ZGC và bật chế độ generational bằng tùy chọn của giai đoạn đó. |
| JDK 23 | JEP 474 chuyển Generational ZGC thành chế độ mặc định khi chọn ZGC; chế độ không phân thế hệ bị deprecated for removal. | Chỉ cần chọn ZGC; generational mode đã là mặc định. |
| JDK 24 | JEP 490 loại bỏ chế độ không phân thế hệ và tùy chọn `ZGenerational`. | Không còn chế độ ZGC không phân thế hệ để chuyển đổi. |
| JDK 27 | ZGC chỉ còn Generational ZGC. | Dùng `-XX:+UseZGC`; không thêm cờ `ZGenerational`. |

Các cờ sau thuộc giai đoạn chuyển tiếp và không còn là cấu hình hợp lệ của ZGC hiện hành:

```text
-XX:+ZGenerational
-XX:-ZGenerational
```

Không đưa chúng vào script khởi chạy mới. Trên JDK 24 trở lên, chế độ không phân thế hệ đã bị loại bỏ; `-XX:+UseZGC` là tùy chọn cần thiết để chọn collector.

## Khi nào nên cân nhắc ZGC?

Oracle mô tả ZGC là collector độ trễ thấp, với pause ở mức rất ngắn và ít phụ thuộc vào kích thước heap. Điều đó làm ZGC đáng cân nhắc cho các hệ thống mà thời gian phản hồi là ưu tiên cao, chẳng hạn:

- API hoặc dịch vụ tương tác cần kiểm soát p95/p99 latency.
- Hệ thống xử lý dữ liệu lớn, có heap lớn và yêu cầu hạn chế pause.
- Dịch vụ có tải cấp phát cao, trong đó pause dài gây ảnh hưởng đến deadline hoặc trải nghiệm người dùng.

ZGC không phải lựa chọn tối ưu cho mọi workload. Nó thực hiện nhiều công việc đồng thời nên cần CPU và băng thông bộ nhớ. Một workload ưu tiên throughput tối đa có thể phù hợp với Parallel GC hoặc G1 hơn; workload thông thường nên bắt đầu từ G1 mặc định rồi đo trước khi đổi collector.

| Ưu tiên chính | Điểm bắt đầu để đánh giá |
|---|---|
| Collector mặc định, cân bằng giữa throughput và latency | G1 trên JDK 27. |
| Latency rất quan trọng, cần pause thấp | ZGC qua `-XX:+UseZGC`. |
| Throughput là ưu tiên chính, pause dài chấp nhận được | Đánh giá Parallel GC bằng `-XX:+UseParallelGC`. |
| Ứng dụng nhỏ hoặc môi trường đặc biệt phù hợp với collector đơn giản | Có thể benchmark Serial GC bằng `-XX:+UseSerialGC`. |

Đây là điểm bắt đầu để benchmark, không phải quy tắc chọn collector chỉ dựa trên kích thước heap. Hãy đo workload thực tế, vì live set, allocation rate, CPU, giới hạn bộ nhớ và đặc tính request đều ảnh hưởng kết quả.

## Xác minh collector đang chạy bằng `jcmd`

Đọc cấu hình dự kiến từ file cấu hình hoặc manifest chưa đủ để chứng minh JVM đã dùng collector nào. Cần kiểm tra chính tiến trình đang chạy.

### 1. Tìm PID của tiến trình Java

```bash
jcmd -l
```

Lệnh liệt kê các tiến trình JVM mà `jcmd` có thể nhìn thấy cùng main class và thông tin khởi chạy.

### 2. Xem command line của JVM

```bash
jcmd <pid> VM.command_line
```

Lệnh này in command line được dùng để khởi chạy tiến trình. Kiểm tra xem có `-XX:+UseZGC` hay không. Đây là bằng chứng về tùy chọn khởi chạy, nhưng khi cần xác nhận trạng thái hiện tại vẫn nên kiểm tra giá trị flag trong JVM.

### 3. Xem giá trị flag hiện tại

```bash
jcmd <pid> VM.flags -all
```

`VM.flags -all` in các flag được VM hỗ trợ cùng giá trị hiện tại. Có thể lọc các flag chọn collector để kiểm tra:

```bash
jcmd <pid> VM.flags -all | findstr /i "UseZGC UseG1GC UseParallelGC UseSerialGC"
```

Trên Windows, `findstr` giúp lọc kết quả. Trên Linux hoặc macOS, có thể dùng `grep`:

```bash
jcmd <pid> VM.flags -all | grep -E "UseZGC|UseG1GC|UseParallelGC|UseSerialGC"
```

Khi ZGC được chọn, `UseZGC` phải có giá trị `true`. Khi G1 được chọn, `UseG1GC` phải có giá trị `true`. Đọc cả command line lẫn giá trị flag để phân biệt tùy chọn người vận hành đã truyền với trạng thái thực tế của JVM.

`jcmd` cần chạy trên cùng máy hoặc môi trường process namespace có thể nhìn thấy JVM, với effective user/group phù hợp với tiến trình đích. Trong container, PID nhìn từ host và PID bên trong container có thể khác nhau; nếu không thấy tiến trình, chạy công cụ trong đúng container hoặc namespace.

## Xác nhận collector qua Unified GC Logging

Có thể bật log ngay khi khởi chạy để nhận biết collector và theo dõi các chu kỳ GC.

Log cơ bản:

```bash
java -XX:+UseZGC -Xlog:gc -jar application.jar
```

Log chi tiết hơn, bao gồm các tag GC:

```bash
java -XX:+UseZGC -Xlog:gc* -jar application.jar
```

Khi JVM khởi động, GC log có dòng thông báo collector đang được sử dụng, ví dụ `Using The Z Garbage Collector`. Nếu log cho thấy G1, hãy kiểm tra lại command line, biến môi trường như `JAVA_TOOL_OPTIONS`, script khởi chạy và cấu hình của container hoặc application server.

### Ghi log ra file và xoay vòng

Trong môi trường chạy lâu dài, nên ghi log ra file và cấu hình rotation:

```bash
java -XX:+UseZGC \
  -Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=10M \
  -jar application.jar
```

Giải thích:

- `gc*=info`: ghi các log có tag bắt đầu bằng `gc` ở mức `info`.
- `safepoint=info`: ghi thông tin safepoint để đối chiếu thời gian đồng bộ.
- `file=gc.log`: ghi log vào file.
- `time,uptime,level,tags`: thêm thời gian, uptime, mức log và tag vào từng dòng.
- `filecount=5,filesize=10M`: giữ tối đa năm file luân phiên với kích thước mục tiêu khoảng 10 MB mỗi file.

Nếu cần nhiều chi tiết hơn khi điều tra, có thể nâng mức log của tag liên quan lên `debug` hoặc `trace`. Không nên bật log quá chi tiết liên tục trong production nếu chưa đánh giá dung lượng log và overhead.

### Đọc log để xác nhận và chẩn đoán

Khi xem log, chú ý:

1. Dòng khởi động cho biết collector được chọn.
2. Các sự kiện `GC(...)` cho biết thời điểm, nguyên nhân và kết quả của chu kỳ thu gom.
3. Các pha `Pause ...` cho biết thời gian ứng dụng bị dừng tại điểm đồng bộ.
4. Các pha `Concurrent ...` cho biết thời gian GC làm việc trong khi ứng dụng vẫn chạy.
5. Heap before/after và mức heap sử dụng giúp đánh giá khả năng thu hồi bộ nhớ.
6. Safepoint log giúp phân biệt thời gian chờ thread đến safepoint và thời gian thực hiện thao tác tại safepoint.

Không cộng thời gian concurrent vào pause time. GC cycle có thể kéo dài trong khi ứng dụng vẫn tiến triển. Cũng không kết luận collector đang hoạt động tốt chỉ từ một dòng log; hãy đối chiếu p95/p99 latency, throughput, CPU, allocation rate và heap headroom.

## Unified Logging thay cho các cờ GC logging cũ

JDK hiện hành dùng JVM Unified Logging qua `-Xlog`. Khi viết cấu hình mới, ưu tiên:

```bash
-Xlog:gc
-Xlog:gc*
-Xlog:gc*,safepoint
```

Không xây dựng cấu hình mới dựa trên các cách ghi log cũ như `-Xloggc`, `-verbose:gc` hoặc `-XX:+PrintGCDetails`. `-Xloggc` đã deprecated và được thay bằng cú pháp Unified Logging; các cờ GC logging cũ có ánh xạ tương ứng trong tài liệu `java` của JDK 27.

Có thể xem cú pháp và tag được JVM hỗ trợ bằng:

```bash
java -Xlog:help
```

Việc này hữu ích khi cần chọn tag và level cụ thể cho đúng build JDK đang triển khai.

## Quy trình triển khai an toàn

Khi chuyển một ứng dụng từ G1 sang ZGC, nên thực hiện theo các bước:

1. Ghi lại JDK, command line, collector hiện tại, heap sizing và giới hạn CPU/bộ nhớ.
2. Đo baseline với G1: throughput, p95/p99 latency, GC pause, CPU, heap committed và allocation stalls.
3. Thêm `-XX:+UseZGC` vào môi trường thử nghiệm; giữ nguyên workload, giới hạn tài nguyên và các cấu hình không liên quan để so sánh công bằng.
4. Bật `-Xlog:gc*` trong giai đoạn đánh giá và xác nhận startup log hiển thị ZGC.
5. Dùng `jcmd <pid> VM.flags -all` để xác nhận `UseZGC` có giá trị `true`.
6. Chạy tải đại diện đủ lâu, bao gồm giai đoạn khởi động và tải cao điểm.
7. So sánh latency, throughput, CPU và bộ nhớ; không chỉ so sánh pause time.
8. Chỉ triển khai rộng sau khi kết quả đáp ứng SLO và giới hạn tài nguyên của môi trường.

Nếu ZGC làm giảm pause nhưng tăng CPU đến mức throughput hoặc chi phí hạ tầng không đạt mục tiêu, cần đánh giá lại heap, allocation rate, live set và collector. Không có collector nào tốt nhất cho mọi workload.

## Lỗi thường gặp

- **Nghĩ ZGC tự được chọn khi heap lớn:** trên JDK 27, G1 là mặc định; phải truyền `-XX:+UseZGC` để chọn ZGC.
- **Chỉ kiểm tra file cấu hình:** biến môi trường, script, container hoặc application server có thể bổ sung tùy chọn khác. Kiểm tra JVM đang chạy bằng `jcmd`.
- **Chỉ nhìn command line:** `VM.command_line` cho biết đối số khởi chạy; `VM.flags -all` giúp xác nhận giá trị flag hiện tại.
- **Dùng `-XX:+ZGenerational` trên JDK mới:** tùy chọn đã bị loại bỏ từ JDK 24. ZGC hiện hành chỉ còn chế độ generational.
- **Cho rằng G1 không còn tồn tại khi dùng ZGC:** G1 vẫn là collector mặc định và vẫn được hỗ trợ; `-XX:+UseZGC` chỉ chọn ZGC cho tiến trình được cấu hình.
- **Nhầm pause time với tổng thời gian GC:** các pha concurrent không phải thời gian ứng dụng bị dừng, nhưng vẫn tiêu thụ CPU và băng thông bộ nhớ.
- **Dùng cờ logging cũ:** ưu tiên Unified Logging qua `-Xlog` thay cho `-Xloggc` và các cờ PrintGC cũ.
- **Đánh giá chỉ bằng pause:** cần đo cả latency đầu cuối, throughput, CPU, live set, allocation rate và heap headroom.
- **Không kiểm tra đúng process trong container:** PID và quyền truy cập có thể khác giữa host và container; chạy `jcmd` trong đúng môi trường.

## Kết luận

Trên JDK 27, G1 là collector mặc định nếu ứng dụng không chỉ định thuật toán GC. Muốn chọn ZGC, hãy truyền rõ `-XX:+UseZGC`. Từ JDK 24, ZGC chỉ còn chế độ generational nên không cần và không được dùng `-XX:+ZGenerational` hoặc `-XX:-ZGenerational`. Xác minh tiến trình bằng `jcmd <pid> VM.command_line` và `jcmd <pid> VM.flags -all`, sau đó dùng Unified Logging (`-Xlog:gc*`) để xác nhận collector và theo dõi hoạt động thực tế. Việc chọn ZGC nên dựa trên yêu cầu latency và benchmark có kiểm soát, vì pause thấp đi kèm chi phí CPU, bộ nhớ và có thể ảnh hưởng throughput.

## Tài liệu tham khảo

- [Oracle Java SE 27 — Available Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html) — G1 là mặc định, cách chọn ZGC bằng `-XX:+UseZGC` và hướng dẫn lựa chọn collector.
- [Oracle Java SE 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — đặc tính, heap sizing và các tùy chọn hiện hành của ZGC.
- [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:+UseZGC`, tùy chọn GC và cú pháp Unified Logging.
- [Oracle Java SE 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — `VM.command_line`, `VM.flags -all`, `VM.log` và cách gửi lệnh chẩn đoán đến JVM đang chạy.
- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — giới thiệu Generational ZGC trong JDK 21.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — đặt Generational ZGC làm chế độ mặc định khi chọn ZGC trong JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — loại bỏ chế độ không phân thế hệ và tùy chọn `ZGenerational` từ JDK 24.
- [JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — chọn G1 làm collector mặc định trong mọi môi trường từ JDK 27.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — các thay đổi runtime và GC trong JDK 27.
