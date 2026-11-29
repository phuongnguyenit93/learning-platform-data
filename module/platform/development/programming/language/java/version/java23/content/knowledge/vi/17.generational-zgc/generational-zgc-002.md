# Không đồng nhất ZGC mặc định phân thế hệ với bộ GC mặc định của JVM

> Cập nhật ngày 29-11-2026, theo tài liệu Oracle JDK 27. Trong HotSpot JDK 27, nếu không chỉ định garbage collector, JVM chọn G1. Khi ứng dụng chủ động chọn ZGC bằng `-XX:+UseZGC`, ZGC chạy ở chế độ phân thế hệ; từ JDK 24, chế độ không phân thế hệ đã bị loại bỏ. Hai khái niệm “mặc định của ZGC” và “bộ GC mặc định của JVM” mô tả hai quyết định khác nhau.

Tên gọi *Generational ZGC* dễ gây nhầm rằng từ Java 23 JVM đã tự chuyển sang ZGC làm bộ thu gom rác mặc định. Thực tế, thay đổi ở Java 23 chỉ nói về chế độ hoạt động mặc định **khi đã chọn ZGC**. Bộ GC mặc định của HotSpot JDK 27 vẫn là G1.

Để chọn ZGC, ứng dụng phải chỉ định `-XX:+UseZGC`. Trên JDK 24 trở lên, không cần thêm `-XX:+ZGenerational`: ZGC chỉ còn chế độ phân thế hệ và tùy chọn điều khiển chế độ này đã bị loại bỏ.

## 1. Hai câu hỏi khác nhau về “mặc định”

Khi đọc tài liệu về GC, hãy tách riêng hai câu hỏi:

1. **JVM chọn bộ GC nào nếu ứng dụng không truyền tùy chọn?** Đây là lựa chọn collector mặc định của JVM. Với HotSpot JDK 27, câu trả lời là G1.
2. **Nếu ứng dụng đã chọn ZGC thì ZGC dùng thuật toán nào?** Với JDK 24 trở lên, ZGC luôn là generational ZGC.

| Cấu hình chạy HotSpot JDK 27 | Bộ GC được chọn | Chế độ phân thế hệ |
| --- | --- | --- |
| Không truyền tùy chọn chọn GC | G1 | G1 cũng quản lý heap theo young/old generations |
| `-XX:+UseG1GC` | G1 | G1 |
| `-XX:+UseZGC` | ZGC | Generational ZGC |

G1 vốn là một collector phân thế hệ. Vì vậy, từ “generational” không đồng nghĩa với “ZGC”, và việc Generational ZGC trở thành chế độ ZGC mặc định không làm thay đổi lựa chọn G1 mặc định của JVM.

## 2. Generational ZGC là gì?

Generational ZGC chia heap thành hai thế hệ: **young generation** và **old generation**. Cách tổ chức này tận dụng một quan sát phổ biến trong ứng dụng: nhiều object chỉ sống trong thời gian ngắn, trong khi một phần nhỏ object tồn tại lâu hơn.

- **Young generation** chứa các object mới được cấp phát. Phần lớn object ngắn hạn có thể được thu hồi tại đây mà không cần quét toàn bộ heap.
- **Old generation** chứa các object sống đủ lâu và được giữ lại sau các lần thu gom ở young generation. Chúng thường được thu gom ít thường xuyên hơn.

ZGC thực hiện phần lớn công việc nặng đồng thời với các thread ứng dụng. Phân thế hệ cho phép collector tập trung công việc vào nhóm object có khả năng chết cao, giảm lượng dữ liệu phải xử lý trong một số chu kỳ và giúp ZGC thích ứng với tốc độ cấp phát của ứng dụng.

JDK tự điều chỉnh kích thước các thế hệ, số GC thread và ngưỡng promotion theo workload. Generational ZGC không yêu cầu lập trình viên tự chia heap thành hai vùng hoặc tự quản lý vòng đời object.

## 3. Lịch sử thay đổi và các tùy chọn đã bị loại bỏ

| JDK | JEP | Thay đổi |
| --- | --- | --- |
| 21 | [JEP 439](https://openjdk.org/jeps/439) | Giới thiệu Generational ZGC dưới dạng tùy chọn; phải bật bằng `-XX:+UseZGC -XX:+ZGenerational` |
| 23 | [JEP 474](https://openjdk.org/jeps/474) | Đặt Generational ZGC làm chế độ mặc định của ZGC; chế độ không phân thế hệ bị deprecated |
| 24 | [JEP 490](https://openjdk.org/jeps/490) | Loại bỏ chế độ ZGC không phân thế hệ và tùy chọn `ZGenerational` |
| 25–27 | — | ZGC tiếp tục chỉ có chế độ phân thế hệ; G1 vẫn là GC mặc định của HotSpot |

Các ví dụ cũ thường dùng:

```bash
# Cú pháp từ JDK 21 đến JDK 22 để bật Generational ZGC
java -XX:+UseZGC -XX:+ZGenerational -jar app.jar
```

Đây là cú pháp lịch sử, không nên dùng cho JDK 24 trở lên. Từ JDK 24, tùy chọn `ZGenerational` đã bị loại bỏ cùng chế độ ZGC không phân thế hệ. Cấu hình hiện hành chỉ cần:

```bash
java -XX:+UseZGC -jar app.jar
```

Không cần thêm `-XX:-ZGenerational` để tắt phân thế hệ; chế độ cũ không còn tồn tại trong các JDK hiện hành.

## 4. G1 vẫn là GC mặc định của HotSpot JDK 27

Tài liệu GC Tuning Guide của Oracle JDK 27 xác nhận rằng khi không chỉ định collector trên command line, JVM chọn G1, bất kể số bộ xử lý và dung lượng bộ nhớ vật lý khả dụng. Có thể chọn G1 tường minh bằng `-XX:+UseG1GC`, nhưng thông thường không cần truyền tùy chọn này.

G1 hướng đến sự cân bằng giữa throughput và thời gian tạm dừng. Nó thu gom heap theo region, xử lý young generation thường xuyên và thu hồi old generation theo từng đợt. G1 cũng là collector phân thế hệ, nhưng cơ chế quản lý region và mục tiêu vận hành của nó khác ZGC.

Vì vậy, các phát biểu sau cần được hiểu chính xác:

- “G1 là GC mặc định” nghĩa là HotSpot chọn G1 khi ứng dụng không chỉ định collector.
- “Generational ZGC là chế độ ZGC mặc định” nghĩa là khi ứng dụng chọn ZGC, collector sử dụng mô hình young/old generations.
- “ZGC đã là generational từ JDK 24” không có nghĩa JVM tự chuyển từ G1 sang ZGC.

## 5. Chọn ZGC một cách tường minh

Nếu ứng dụng có yêu cầu độ trễ nghiêm ngặt, có thể thử ZGC bằng cách chọn nó rõ ràng trong lệnh khởi chạy:

```bash
java -XX:+UseZGC -Xms4g -Xmx4g -Xlog:gc -jar app.jar
```

Trong đó:

- `-XX:+UseZGC` chọn ZGC thay cho collector mặc định.
- `-Xms4g` đặt heap ban đầu/tối thiểu là 4 GB.
- `-Xmx4g` đặt heap tối đa là 4 GB.
- `-Xlog:gc` ghi log GC để quan sát collector và các chu kỳ thu gom.

Kích thước 4 GB chỉ là giá trị minh họa. Hãy chọn heap theo live set, tốc độ cấp phát, bộ nhớ giới hạn của container hoặc máy chủ và phần headroom mà GC cần trong khi xử lý đồng thời.

Nếu không muốn khóa heap ở một kích thước cố định, có thể chỉ đặt giới hạn tối đa:

```bash
java -XX:+UseZGC -Xmx8g -Xlog:gc -jar app.jar
```

JVM vẫn tự điều chỉnh mức heap sử dụng trong giới hạn được cấu hình. Không nên thêm `-XX:+ZGenerational` vào cấu hình JDK 24 trở lên.

## 6. Kiểm tra collector thực sự đang chạy

Không nên suy luận collector chỉ từ phiên bản Java hoặc từ việc một tùy chọn nào đó có mặt trong file cấu hình. Hãy xem log khởi động của đúng tiến trình ứng dụng:

```bash
# Không chỉ định GC: HotSpot JDK 27 chọn G1
java -Xlog:gc -jar app.jar

# Chọn ZGC một cách tường minh
java -XX:+UseZGC -Xlog:gc -jar app.jar
```

Ở đầu log, JVM ghi tên collector được khởi tạo, ví dụ `Using G1` hoặc `Using The Z Garbage Collector`. Dòng log này xác nhận collector của tiến trình thực tế.

Với ứng dụng đang chạy, có thể dùng `jcmd` để kiểm tra các VM flag và cấu hình runtime:

```bash
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
```

Thay `<pid>` bằng process ID của JVM cần kiểm tra. Khi chạy trong container hoặc qua service wrapper, cần xem đúng PID của JVM và kiểm tra cả tùy chọn được truyền từ script khởi chạy hoặc biến môi trường như `JDK_JAVA_OPTIONS`.

## 7. Khác biệt thực tế giữa G1 và ZGC

G1 và ZGC đều là collector phân thế hệ trong các JDK hiện đại, nhưng chúng phục vụ các ưu tiên vận hành khác nhau:

| Tiêu chí | G1 | Generational ZGC |
| --- | --- | --- |
| Vị trí mặc định | GC mặc định của HotSpot JDK 27 | Chỉ được dùng khi chọn ZGC bằng `-XX:+UseZGC` |
| Mục tiêu chính | Cân bằng throughput, footprint và pause time | Độ trễ rất thấp, các pha GC nặng chạy đồng thời |
| Cách quản lý heap | Chia heap thành các region; thu hồi old generation theo từng đợt | Young và old generations được điều chỉnh thích nghi |
| Tài nguyên CPU | Có chi phí xử lý GC đồng thời và các pause | Cần CPU để chạy công việc GC đồng thời; có thể ảnh hưởng throughput |
| Khi nên thử | Ứng dụng tổng quát, chưa có yêu cầu latency đặc biệt | Dịch vụ có tail latency nhạy cảm, heap lớn hoặc pause GC gây ảnh hưởng rõ rệt |

Oracle mô tả ZGC là collector độ trễ thấp, với các pha dừng ứng dụng rất ngắn và phần lớn công việc nặng chạy đồng thời. Tuy nhiên, không nên xem mức pause được quảng bá là cam kết thời gian thực cho mọi workload. CPU, tốc độ cấp phát, live set, hệ điều hành, cấu hình bộ nhớ và các điểm dừng khác của JVM vẫn ảnh hưởng độ trễ quan sát được.

ZGC cũng có thể tiêu thụ thêm CPU để duy trì công việc đồng thời. Nếu ứng dụng đang ưu tiên throughput tối đa và pause của G1 đã đáp ứng SLO, đổi sang ZGC có thể không đem lại lợi ích.

## 8. Những tham số cần hiểu khi vận hành ZGC

ZGC được thiết kế để tự thích nghi và thường không cần điều chỉnh nhiều tham số nội bộ. Nên bắt đầu bằng việc đo workload và điều chỉnh heap trước.

### Kích thước heap

`-Xmx` là tham số quan trọng nhất. Heap cần đủ chứa live set và có headroom để ứng dụng tiếp tục cấp phát trong lúc ZGC đang thu gom đồng thời. Nếu heap quá nhỏ so với live set và allocation rate, ứng dụng có thể phải chờ GC hoặc gặp áp lực bộ nhớ.

`-XX:SoftMaxHeapSize` đặt một giới hạn mềm cho heuristic kích thước heap. ZGC cố gắng không vượt giới hạn này nhưng vẫn có thể tăng heap vượt soft limit đến `-Xmx` nếu cần để tránh ứng dụng bị đình trệ chờ thu gom.

```bash
java -XX:+UseZGC -Xmx8g -XX:SoftMaxHeapSize=6g -jar app.jar
```

Trong ví dụ, ZGC cố gắng giữ heap quanh 6 GB nhưng vẫn có thể dùng đến 8 GB khi cần.

### Trả bộ nhớ không sử dụng về hệ điều hành

ZGC mặc định có thể uncommit vùng heap không còn sử dụng để trả bộ nhớ cho hệ điều hành. `-XX:+ZUncommit` bật cơ chế này; đây là mặc định. `-XX:ZUncommitDelay` quy định thời gian vùng heap phải không được sử dụng trước khi đủ điều kiện uncommit; mặc định là 300 giây.

Việc commit/uncommit bộ nhớ khi ứng dụng đang chạy có thể ảnh hưởng latency. Nếu ưu tiên pause và latency ổn định ở mức rất thấp, có thể cố định `-Xms` bằng `-Xmx` và cân nhắc `-XX:+AlwaysPreTouch` để nạp các trang heap trước khi ứng dụng bắt đầu:

```bash
java -XX:+UseZGC -Xms8g -Xmx8g -XX:+AlwaysPreTouch -jar app.jar
```

Đổi lại, tiến trình cần cam kết trước lượng bộ nhớ lớn hơn ngay từ lúc khởi động. Chỉ dùng cấu hình này khi giới hạn RAM của máy/container cho phép và benchmark xác nhận lợi ích.

## 9. Đánh giá trước khi chuyển từ G1 sang ZGC

Việc chọn collector nên dựa trên số liệu production-like, không chỉ dựa vào tên gọi “low latency”. Một quy trình thử nghiệm có thể gồm:

1. Ghi nhận baseline với G1: throughput, p50/p95/p99 latency, CPU, heap occupancy, allocation rate, thời gian và tần suất GC pause.
2. Chạy cùng workload và giới hạn tài nguyên với `-XX:+UseZGC`.
3. So sánh tail latency, throughput, CPU và footprint bộ nhớ, không chỉ so sánh thời gian pause GC.
4. Kiểm tra log GC để tìm allocation stall, chu kỳ GC dày, heap thiếu headroom hoặc thời gian commit/uncommit.
5. Lặp lại thử nghiệm ở tải đỉnh, tải thấp và tình huống tăng đột biến allocation; xác nhận SLO trước khi triển khai.

Nếu ZGC giảm pause nhưng làm CPU tăng hoặc throughput giảm vượt ngân sách, cần cân nhắc lại cấu hình hoặc tiếp tục dùng G1. Nếu G1 đã đáp ứng yêu cầu, không cần đổi collector chỉ vì ZGC có pause thấp hơn.

## 10. Các ngộ nhận cần tránh

- **“Generational ZGC là GC mặc định của Java 23 trở đi.”** Sai. G1 vẫn là collector mặc định của HotSpot JDK 27; Generational ZGC chỉ là chế độ mặc định bên trong ZGC.
- **“Phải bật `-XX:+ZGenerational` để dùng ZGC hiện nay.”** Sai. Tùy chọn này đã bị loại bỏ từ JDK 24; `-XX:+UseZGC` là đủ.
- **“Có thể quay lại ZGC không phân thế hệ bằng `-XX:-ZGenerational`.”** Đây là cấu hình cũ trước JDK 24. Non-generational ZGC đã bị loại bỏ.
- **“G1 là collector không phân thế hệ.”** Sai. G1 cũng chia heap thành young và old generations.
- **“ZGC pause thấp nên chắc chắn ứng dụng nhanh hơn.”** Sai. ZGC tối ưu latency nhưng có chi phí CPU và có thể ảnh hưởng throughput; cần benchmark workload thực tế.
- **“Java SE quy định mọi JVM phải dùng G1 mặc định.”** Không chính xác. Lựa chọn G1 được nêu ở đây là mặc định của HotSpot/Oracle JDK 27; các JVM implementation khác có thể có lựa chọn riêng.

## Tài liệu tham khảo

- [JEP 439 — Generational ZGC (JDK 21)](https://openjdk.org/jeps/439)
- [JEP 474 — ZGC: Generational Mode (JDK 23)](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode (JDK 24)](https://openjdk.org/jeps/490)
- [Oracle JDK 27 — Available Garbage Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html)
- [Oracle JDK 27 — Ergonomics and default collector selection](https://docs.oracle.com/en/java/javase/27/gctuning/ergonomics.html)
- [Oracle JDK 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html)
- [Oracle JDK 27 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [Oracle JDK 27 — `java` command and ZGC options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
