# Cấu hình hiện hành: không dựa vào chế độ không phân thế hệ đã bị bỏ

Từ JDK 24, Z Garbage Collector (ZGC) chỉ còn chế độ phân thế hệ (*Generational ZGC*). Trên JDK 27, để bật ZGC chỉ cần dùng `-XX:+UseZGC`; không cần thêm cờ để bật generational mode. Cờ `-XX:+ZGenerational` và `-XX:-ZGenerational` đã bị loại bỏ từ JDK 24, vì vậy các cấu hình cũ còn chứa cờ này sẽ làm JVM từ chối khởi động.

ZGC tự điều chỉnh kích thước các thế hệ, số GC thread và ngưỡng thăng cấp đối tượng. Tài liệu JDK 27 khuyến nghị bắt đầu bằng việc cấp đủ heap tối đa cho live set và khoảng trống cần thiết trong lúc GC chạy. Hãy chỉ thêm các tuning flags khác khi có số liệu đo cho thấy chúng giải quyết đúng vấn đề.

## Trạng thái và thay đổi qua các phiên bản

Generational ZGC được phát triển qua các giai đoạn sau:

| Phiên bản Java | Thay đổi | Ý nghĩa cấu hình |
|---|---|---|
| Java 21–22 | Generational ZGC được giới thiệu dưới dạng experimental và là chế độ opt-in | Bật bằng `-XX:+UseZGC -XX:+ZGenerational`; chỉ dùng cú pháp lịch sử này khi bảo trì đúng các JDK cũ |
| Java 23 | JEP 474 đặt generational mode làm mặc định; non-generational mode bị deprecated for removal | `-XX:+UseZGC` đã chọn generational; `-XX:-ZGenerational` vẫn có thể yêu cầu chế độ cũ nhưng không nên dùng |
| Java 24 | JEP 490 loại bỏ non-generational ZGC | Generational trở thành chế độ duy nhất; cờ `ZGenerational` bị loại bỏ |
| Java 25–27 | Tiếp tục dùng generational-only ZGC | `-XX:+UseZGC` là cờ chọn collector; không có cờ chuyển về non-generational mode |

Tại ngày 29-11-2026, JDK 27 là bản GA mới nhất. JDK 27 không có thay đổi để khôi phục non-generational mode. Tài liệu ZGC của JDK 27 xác nhận rõ rằng `ZGenerational` đã bị loại bỏ từ JDK 24.

## Cấu hình tối thiểu trên JDK 27

Để chạy ứng dụng bằng ZGC:

```bash
java -XX:+UseZGC -jar app.jar
```

`-XX:+UseZGC` chọn ZGC làm garbage collector. Trên JDK 27, collector này tự động chạy ở chế độ generational. Không thêm `-XX:+ZGenerational` và cũng không thêm `-XX:-ZGenerational`.

Nếu muốn đặt giới hạn heap rõ ràng, có thể cấu hình `-Xms` và `-Xmx`:

```bash
java -XX:+UseZGC -Xms2g -Xmx8g -jar app.jar
```

- `-Xms2g`: kích thước heap tối thiểu/ban đầu là 2 GB.
- `-Xmx8g`: giới hạn heap tối đa là 8 GB.
- ZGC điều chỉnh heap trong phạm vi được phép dựa trên live set và tốc độ cấp phát.

Các giá trị trên chỉ minh họa cú pháp. Hãy tính đến RAM của máy hoặc container, memory dành cho metaspace, thread stack, direct buffer, native library và các tiến trình khác. Không đặt `-Xmx` bằng toàn bộ RAM mà ứng dụng nhìn thấy.

## Chọn `-Xmx`, `-Xms` và `SoftMaxHeapSize`

Với ZGC, `-Xmx` là tuning knob quan trọng nhất. ZGC chạy đồng thời với ứng dụng, nên heap phải đủ chứa live set và còn headroom để đáp ứng allocation trong khi GC đang thu gom. Nếu heap quá nhỏ so với tốc độ cấp phát, ứng dụng có thể phải chờ GC thu hồi bộ nhớ.

`-XX:SoftMaxHeapSize` đặt một giới hạn mềm thấp hơn hoặc bằng `-Xmx`. ZGC cố gắng giữ heap dưới giới hạn mềm, nhưng vẫn có thể vượt qua nó đến `-Xmx` nếu cần để tránh ứng dụng bị đình trệ do thiếu chỗ cấp phát.

Ví dụ:

```bash
java -XX:+UseZGC \
     -Xms2g -Xmx8g \
     -XX:SoftMaxHeapSize=6g \
     -jar app.jar
```

Trong ví dụ này, 6 GB là mục tiêu mềm cho heap; 8 GB vẫn là giới hạn cứng. `SoftMaxHeapSize` không thay thế `-Xmx` và không bảo đảm heap luôn ở dưới mức mềm.

### Khi ưu tiên độ trễ ổn định

Nếu môi trường có đủ RAM và muốn tránh việc commit/uncommit heap trong lúc ứng dụng chạy, có thể đặt `-Xms` bằng `-Xmx` và bật `AlwaysPreTouch`:

```bash
java -XX:+UseZGC \
     -Xms8g -Xmx8g \
     -XX:+AlwaysPreTouch \
     -jar app.jar
```

`-Xms` bằng `-Xmx` khiến ZGC không uncommit heap xuống thấp hơn mức heap tối thiểu; `AlwaysPreTouch` yêu cầu JVM chạm các trang bộ nhớ trước khi đưa heap vào sử dụng. Cách này có thể giảm biến động độ trễ do commit memory lúc chạy, nhưng làm tăng lượng RAM giữ trước và thời gian khởi động. Chỉ áp dụng khi ngân sách bộ nhớ cho phép.

## Những cờ ZGC còn dùng được trên JDK 27

JDK 27 vẫn tài liệu hóa một số tùy chọn tinh chỉnh ZGC. Phần lớn ứng dụng nên bắt đầu bằng `-XX:+UseZGC` và điều chỉnh heap trước; các cờ dưới đây chỉ nên thay đổi khi có dữ liệu GC log hoặc benchmark chứng minh cần thiết.

| Cờ | Ý nghĩa | Mặc định theo tài liệu JDK 27 |
|---|---|---|
| `-XX:+UseZGC` | Chọn ZGC | Tắt nếu không được chọn |
| `-XX:ZAllocationSpikeTolerance=<factor>` | Mức allocation spike mà ZGC dự phòng | `2.0` |
| `-XX:ZCollectionInterval=<seconds>` | Khoảng thời gian tối đa giữa hai GC cycle; `0` là tắt giới hạn theo interval | `0` |
| `-XX:ZFragmentationLimit=<percent>` | Ngưỡng fragmentation heap chấp nhận được | `25` |
| `-XX:+ZProactive` | Cho phép ZGC chủ động chạy cycle khi dự đoán tác động nhỏ | Bật |
| `-XX:+ZUncommit` | Cho phép trả heap memory không dùng về hệ điều hành | Bật |
| `-XX:ZUncommitDelay=<seconds>` | Thời gian vùng nhớ phải không được dùng trước khi có thể uncommit | `300` giây |

`ZUncommit` vẫn là cờ hợp lệ trong JDK 27; nó không phải cờ đã bị loại bỏ cùng `ZGenerational`. Có thể tắt việc uncommit bằng `-XX:-ZUncommit`, nhưng khi đó JVM có thể giữ lại nhiều memory đã commit hơn sau khi tải giảm. Nếu `-Xms` bằng `-Xmx`, ZGC vốn không thu nhỏ heap thấp hơn mức tối thiểu đó.

## Cấu hình cũ phải loại bỏ

Trước JDK 24, `ZGenerational` là cờ dùng để chọn generational mode hoặc quay lại non-generational mode. JEP 490 đã loại bỏ non-generational mode và xóa chính cờ này khỏi JVM.

| Cấu hình cũ | Trạng thái trên JDK 27 | Hành động |
|---|---|---|
| `-XX:+UseZGC -XX:+ZGenerational` | `ZGenerational` không còn được nhận diện | Xóa `-XX:+ZGenerational`; giữ `-XX:+UseZGC` |
| `-XX:+UseZGC -XX:-ZGenerational` | Cờ không còn được nhận diện; không thể yêu cầu non-generational mode | Xóa `-XX:-ZGenerational`; ZGC luôn generational |
| Chỉ `-XX:+UseZGC` để mong chạy non-generational trên JDK mới | Không còn ý nghĩa đó từ JDK 24 | Hiểu đây là cách bật generational-only ZGC hiện hành |

Cả hai dạng `+ZGenerational` và `-ZGenerational` đều không hợp lệ trên JDK 27 vì option đã bị xóa, không chỉ vì giá trị `true` hay `false` không được hỗ trợ. Khi còn sót cờ này trong script, biến môi trường hoặc cấu hình triển khai, JVM dừng lúc khởi động với thông báo `Unrecognized VM option`.

Không nhầm `ZGenerational` với các cờ vẫn tồn tại như `ZUncommit`, `ZUncommitDelay`, `ZProactive` hoặc `ZAllocationSpikeTolerance`. Hãy đối chiếu tài liệu của đúng phiên bản JDK thay vì sao chép nguyên một bộ flags từ cấu hình cũ.

## Kiểm tra JDK thực tế và flags được chấp nhận

Trước khi kiểm tra flags, xác định đúng binary `java` mà ứng dụng đang dùng. Máy có thể cài nhiều JDK; kết quả từ một `java.exe` khác không chứng minh cấu hình production đang dùng đúng runtime.

```bash
java -version
```

Trên Windows PowerShell, dùng `where.exe java`; trên Linux/macOS, dùng `which java` để xem đường dẫn executable.

### In giá trị flag sau khi JVM xử lý cấu hình

`-XX:+PrintFlagsFinal` in các giá trị flag sau khi xử lý tham số dòng lệnh và lựa chọn tự động của JVM. Trên Windows PowerShell:

```powershell
java -XX:+UseZGC -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String 'UseZGC|ZGenerational|SoftMaxHeapSize|ZUncommit'
```

Trên Linux/macOS:

```bash
java -XX:+UseZGC -XX:+PrintFlagsFinal -version 2>&1 \
    | grep -E 'UseZGC|ZGenerational|SoftMaxHeapSize|ZUncommit'
```

Trong output, cần thấy `UseZGC` có giá trị `true`. Các flag hiện hành như `SoftMaxHeapSize` và `ZUncommit` cũng có thể xuất hiện. `ZGenerational` không xuất hiện vì flag đó không còn tồn tại trong JDK 27.

`PrintFlagsFinal` hữu ích để xem giá trị cuối cùng của các flag được JVM nhận diện; nó không thay thế bước khởi chạy ứng dụng với đúng command line. Khi kiểm tra một option cụ thể, hãy thử trên một tiến trình kiểm tra độc lập, không chèn cờ thử nghiệm vào lệnh production.

### Thử một flag đã bị loại bỏ

Để xác nhận cấu hình cũ không còn được runtime chấp nhận, có thể thử riêng:

```bash
java -XX:+UseZGC -XX:-ZGenerational -version
```

Trên JDK 27, lệnh này phải thất bại với thông báo tương tự:

```text
Unrecognized VM option 'ZGenerational'
Error: Could not create the Java Virtual Machine.
```

`-XX:+ZGenerational` cũng bị từ chối vì cùng tên option đã bị loại bỏ. Đây là phép thử tương thích có chủ đích; không dùng lệnh chứa flag cũ để khởi chạy ứng dụng thật.

### Xác nhận collector đang chạy

Một flag được chấp nhận không tự chứng minh ứng dụng đang dùng đúng collector nếu command line thực tế có thêm cấu hình khác. Bật unified GC logging để kiểm tra lúc JVM khởi động:

```bash
java -XX:+UseZGC -Xlog:gc -jar app.jar
```

Trong log khởi động, tìm dòng xác nhận ZGC, thường có nội dung `Using The Z Garbage Collector`. Có thể ghi log chi tiết ra file:

```bash
java -XX:+UseZGC \
     -Xlog:gc*:file=gc.log:time,uptime,level,tags \
     -jar app.jar
```

Hãy kiểm tra log của chính ứng dụng đang chạy và đối chiếu với lệnh khởi động thực tế. Đừng chỉ dựa vào cấu hình trong IDE nếu production được khởi chạy bằng service, container hoặc script khác.

## Phân biệt flag bị deprecated, obsolete và removed

Không phải mọi flag cũ đều có cùng hành vi:

| Trạng thái | Hành vi của JVM | Cách xử lý |
|---|---|---|
| Deprecated | Vẫn được chấp nhận và thực thi, nhưng phát cảnh báo | Lên kế hoạch chuyển sang tên/API thay thế |
| Obsolete | Vẫn được chấp nhận nhưng bị bỏ qua, thường kèm cảnh báo | Xóa khỏi cấu hình vì nó không còn tác dụng |
| Removed | Không còn được nhận diện; JVM báo lỗi khi khởi động | Xóa flag hoặc thay bằng cấu hình hiện hành được tài liệu chỉ định |

`ZGenerational` thuộc trường hợp removed từ JDK 24. JDK 27 cũng có thể có các flag khác bị deprecated hoặc obsolete vì lý do không liên quan đến ZGC; không nên suy luận trạng thái của một flag chỉ từ tiền tố `-XX`.

## Quy trình cập nhật cấu hình ZGC lên JDK 27

1. Xác nhận binary runtime bằng `java -version` và đường dẫn `where java`/`which java`.
2. Tìm `ZGenerational` trong startup script, Dockerfile, manifest, service config, `JAVA_TOOL_OPTIONS` và `JDK_JAVA_OPTIONS`.
3. Xóa cả `-XX:+ZGenerational` lẫn `-XX:-ZGenerational` khỏi cấu hình.
4. Giữ `-XX:+UseZGC` để bật ZGC; không thêm cờ chọn generational mode.
5. Đặt `-Xmx` theo live set, allocation rate và headroom; chỉ đặt `-Xms` hoặc `SoftMaxHeapSize` khi có mục tiêu vận hành cụ thể.
6. Chạy `PrintFlagsFinal` để xem giá trị flag và `-Xlog:gc` để xác nhận collector thực tế.
7. Đo throughput, pause time, allocation stall và memory footprint bằng workload đại diện trước khi thay đổi tuning flags khác.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Giữ `-XX:-ZGenerational` để tắt generational mode | JVM 27 từ chối khởi động | Xóa flag; ZGC chỉ còn generational |
| Giữ `-XX:+ZGenerational` vì nghĩ phải bật chế độ mới | JVM 27 từ chối khởi động | Chỉ dùng `-XX:+UseZGC` |
| Cho rằng `ZUncommit` cũng đã bị loại bỏ | Vô tình xóa một flag còn hợp lệ | Kiểm tra JDK 27 docs; `ZUncommit` vẫn được hỗ trợ |
| Đặt `-Xmx` sát live set mà không có allocation headroom | Ứng dụng có thể phải chờ GC thu hồi bộ nhớ | Cấp đủ heap theo workload và giới hạn tài nguyên |
| Dùng `SoftMaxHeapSize` như giới hạn cứng | Heap vẫn có thể tăng vượt soft limit | Dùng `-Xmx` làm giới hạn tối đa |
| Chỉ kiểm tra `java` mặc định trên PATH | Ứng dụng có thể đang chạy bằng JDK khác | Kiểm tra executable trong script/service/container thật |
| Chỉ thấy JVM khởi động nên kết luận đã dùng ZGC | Collector thực tế có thể khác nếu command line khác | Kiểm tra `UseZGC` và GC startup log |
| Sao chép nhiều tuning flags mà không đo | Tăng độ phức tạp hoặc làm xấu latency/throughput | Bắt đầu với `UseZGC`, heap sizing và benchmark |

## Tài liệu tham khảo

- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — giới thiệu generational mode dưới dạng opt-in trong Java 21.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — đặt generational mode làm mặc định trong Java 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — loại bỏ non-generational mode và cờ `ZGenerational` từ Java 24.
- [The Z Garbage Collector — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — generational-only ZGC, heap sizing, `SoftMaxHeapSize`, uncommit và large pages.
- [The `java` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:+UseZGC`, các ZGC flags còn được hỗ trợ, cách phân biệt deprecated/obsolete/removed và xác thực JVM flag arguments.
- [Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — xác nhận ZGC mặc định chạy generational và non-generational mode bị loại bỏ.
