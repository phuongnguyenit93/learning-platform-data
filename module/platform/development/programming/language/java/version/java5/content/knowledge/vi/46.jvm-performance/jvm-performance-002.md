# Lợi ích, giới hạn của CDS đối với thời gian khởi động và bộ nhớ

## 1. CDS giải quyết bài toán nào?

Class Data Sharing (CDS) là cơ chế của HotSpot JVM cho phép chuẩn bị trước dữ liệu liên quan đến class thành một archive để nhiều lần chạy JVM có thể nạp và dùng lại. Thay vì mỗi process phải thực hiện toàn bộ công việc xử lý metadata cho một tập class giống nhau, JVM có thể ánh xạ dữ liệu đã lưu trong archive vào không gian địa chỉ của process.

CDS hữu ích nhất khi một ứng dụng cần khởi động nhiều lần hoặc nhiều JVM chạy cùng host. Nó có thể giảm công việc nạp class lúc startup và giảm lượng metadata phải tạo riêng cho từng process.

CDS không làm ứng dụng tự động chạy nhanh hơn ở mọi giai đoạn. Đây là tối ưu cho class loading và sử dụng metadata; thời gian khởi tạo framework, kết nối database, đọc file cấu hình, JIT compilation và xử lý nghiệp vụ vẫn tồn tại.

## 2. CDS hoạt động ở mức nào?

Trong quá trình tạo archive, JVM ghi lại dữ liệu class phù hợp vào một hoặc nhiều vùng archive. Khi khởi động, JVM ánh xạ archive và dùng dữ liệu đã chuẩn bị thay cho một phần công việc xử lý class thông thường.

Một số trang archive có thể được nhiều JVM cùng ánh xạ và chia sẻ qua cơ chế bộ nhớ của hệ điều hành. Các trang chỉ đọc thuận lợi cho chia sẻ vật lý giữa process; dữ liệu thay đổi riêng theo process có thể cần copy-on-write hoặc vùng nhớ riêng.

Có thể hình dung:

~~~text
                 CDS archive trên đĩa
                         |
              memory-map khi JVM start
                         |
          +--------------+--------------+
          |                             |
       JVM process A                 JVM process B
          |                             |
   shared archive pages         shared archive pages
          |                             |
   private heap/metaspace       private heap/metaspace
   thread stacks/native         thread stacks/native
~~~

Sơ đồ mô tả ý tưởng chia sẻ trang archive. Heap ứng dụng, thread stack, trạng thái runtime và nhiều vùng nhớ khác vẫn thuộc từng process.

## 3. CDS có từ Java 5 và vẫn còn được dùng

CDS xuất hiện trong HotSpot từ Java 5, ban đầu tập trung vào class nền tảng của JDK. Các phiên bản sau mở rộng khả năng lưu trữ class ứng dụng và cách tạo archive.

Các mốc quan trọng:

| Phiên bản | Phát triển |
| --- | --- |
| Java 5 | CDS ban đầu cho một tập class nền tảng của JVM |
| JDK 10 | AppCDS được mở rộng để archive class ứng dụng và được đưa vào OpenJDK |
| JDK 12 | CDS archive mặc định được bật rộng rãi trong HotSpot |
| JDK 13 | Dynamic CDS archive cho phép ghi archive từ một lần chạy ứng dụng |

Các mốc này giải thích vì sao một khái niệm có từ Java 5 vẫn hữu ích trong JDK hiện đại. Cờ JVM và khả năng cụ thể có thể khác giữa các nhà cung cấp; nội dung ví dụ bên dưới dùng HotSpot/OpenJDK.

## 4. CDS archive chứa gì?

Archive lưu dữ liệu class đã được xử lý trước, gồm metadata và các cấu trúc liên quan mà JVM có thể chia sẻ. Tùy phiên bản, archive còn có thể chứa một số dữ liệu heap được chọn, chẳng hạn string literal đã được archive.

CDS không phải bản sao toàn bộ heap ứng dụng. Nó không lưu trạng thái request, object nghiệp vụ đang thay đổi, thread stack, socket, database connection hay mọi object được tạo lúc startup.

Cũng không nên nhầm CDS với JIT code cache. CDS chủ yếu giúp class loading và dữ liệu liên quan đến class; nó không thay thế quá trình JIT biên dịch method thành machine code trong lúc chạy.

## 5. Lợi ích đối với thời gian khởi động

Một phần startup của Java là tìm, đọc, kiểm tra và tạo runtime metadata cho class. Khi class phù hợp đã có trong archive, JVM có thể dùng lại dữ liệu chuẩn bị trước và giảm một phần công việc đó.

Lợi ích có thể rõ hơn với:

- Ứng dụng có nhiều class nền tảng hoặc class framework được dùng lặp lại.
- Dịch vụ tạo nhiều process mới trong ngày.
- CLI hoặc job ngắn hạn mà startup chiếm tỷ lệ lớn trong tổng thời gian.
- Nhiều instance cùng chạy trên một máy chủ hoặc node.
- Workload serverless/container thường xuyên tạo JVM mới, nếu archive được đóng gói và truy cập hiệu quả.

Mức cải thiện phụ thuộc số class đủ điều kiện được chia sẻ, tốc độ storage, CPU, page cache, classpath và phần thời gian startup còn lại.

## 6. Lợi ích đối với bộ nhớ

Khi nhiều JVM dùng cùng archive, các trang archive có thể được chia sẻ vật lý thay vì mỗi process giữ một bản metadata giống nhau. Điều này có thể giảm tổng bộ nhớ vật lý khi chạy nhiều instance cùng JDK và cùng ứng dụng.

CDS cũng có thể giảm một phần metadata phải tạo riêng trong vùng quản lý class. Tuy nhiên, heap riêng, object runtime, thread, buffer, native allocation và phần metadata không shareable vẫn cần bộ nhớ riêng.

Một JVM đơn lẻ thường có lợi ích memory nhỏ hơn trường hợp nhiều JVM cùng host. Giá trị lớn nhất thường đến từ việc chia sẻ dữ liệu bất biến giữa nhiều process.

## 7. Phân biệt RSS, PSS và bộ nhớ riêng

Khi đo memory, không chỉ nhìn RSS:

- RSS (Resident Set Size) tính các trang đang resident trong process; trang shared có thể được tính vào RSS của nhiều process.
- PSS (Proportional Set Size) chia tỷ lệ trang shared cho các process đang dùng trang đó.
- Private clean/dirty phản ánh trang chỉ thuộc process hoặc đã trở thành bản riêng.
- Heap committed/used và Metaspace là số liệu JVM, không đồng nhất với RSS/PSS của process.

Nếu hai JVM cùng map một archive, cộng RSS của hai process có thể đếm trang shared hai lần. Khi đánh giá tổng bộ nhớ vật lý, PSS hoặc công cụ hệ điều hành có thông tin shared page thường hữu ích hơn.

Trên Linux có thể kiểm tra `/proc/<pid>/smaps` hoặc công cụ như `smem`; trên hệ điều hành khác dùng công cụ tương đương. Đừng so sánh chỉ số khác định nghĩa giữa các môi trường.

## 8. CDS không bảo đảm tăng throughput

CDS chủ yếu ảnh hưởng startup và footprint metadata. Sau khi ứng dụng đã khởi động, throughput thường phụ thuộc workload, JIT, allocation, GC, lock contention, I/O và thiết kế ứng dụng.

Nếu startup chỉ chiếm 2% tổng thời gian chạy một service sống nhiều ngày, giảm một phần startup có thể không tạo khác biệt đáng kể về throughput dài hạn. Với CLI chạy vài giây, cùng mức tiết kiệm startup có thể có ý nghĩa lớn.

Đánh giá CDS theo mục tiêu cụ thể: startup latency, time-to-ready, memory per instance hoặc tổng memory trên host. Không dùng một chỉ số “performance” chung cho mọi trường hợp.

## 9. CDS mặc định, AppCDS và dynamic CDS

Ba khái niệm thường gặp:

| Loại | Nội dung |
| --- | --- |
| Default CDS | Archive do JDK cung cấp cho tập class nền tảng phù hợp |
| AppCDS | Archive bổ sung class ứng dụng được chọn từ classpath/module path phù hợp |
| Dynamic CDS | Archive được JVM tạo từ các class đã nạp trong một lần chạy ứng dụng |

Default CDS thường có sẵn trong các bản HotSpot hiện đại. AppCDS hữu ích khi muốn chia sẻ class của ứng dụng/framework. Dynamic CDS giảm công sức tạo class list thủ công vì JVM ghi archive khi process kết thúc.

Không phải mọi bản phân phối Java đều có cùng archive, flag hoặc hành vi. Xác nhận bằng đúng JDK vendor/version dùng trong production.

## 10. Chọn chế độ chia sẻ bằng -Xshare

HotSpot cung cấp các chế độ chính:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `-Xshare:auto` | Dùng archive nếu JVM có thể; nếu không, tiếp tục theo chế độ không chia sẻ phù hợp |
| `-Xshare:on` | Yêu cầu bật sharing; nếu archive không thể dùng, JVM có thể từ chối khởi động |
| `-Xshare:off` | Tắt CDS để đối chứng hoặc phục vụ chẩn đoán |

Trên nhiều JDK HotSpot hiện đại, `auto` là mặc định. Không dựa vào mặc định khi cần một benchmark có thể lặp lại; chỉ định rõ chế độ trong từng lần chạy.

`-Xshare:off` hữu ích để đo baseline, còn `-Xshare:on` hữu ích để xác minh cấu hình archive bắt buộc. Trong triển khai linh hoạt, `auto` giúp JVM tiếp tục chạy khi archive không khả dụng, nhưng cần log để biết sharing có thực sự được sử dụng hay không.

## 11. Tạo class list bằng một lần chạy đại diện

Với AppCDS dạng static archive, có thể ghi nhận class được nạp trong lần chạy đại diện bằng `-XX:DumpLoadedClassList`:

~~~text
java -XX:DumpLoadedClassList=app.classlist -cp app.jar com.example.Main
~~~

Lần chạy này cần thực hiện luồng khởi động đại diện. Nếu class chỉ được nạp trong một tính năng ít dùng, class đó có thể không xuất hiện trong list và không được archive.

Một ứng dụng có nhiều profile hoặc plugin có thể cần chạy các kịch bản đại diện khác nhau và hợp nhất class list theo hướng dẫn của JDK. Không đưa class tùy tiện vào danh sách mà không kiểm tra khả năng archive.

## 12. Tạo static AppCDS archive

Sau khi có class list, tạo archive bằng cùng JDK và classpath dự kiến sử dụng lúc chạy:

~~~text
java -Xshare:dump ^
  -XX:SharedClassListFile=app.classlist ^
  -XX:SharedArchiveFile=app.jsa ^
  -cp app.jar
~~~

Ví dụ dùng ký hiệu xuống dòng của Windows Command Prompt. Trong shell POSIX, dùng dấu gạch chéo ngược để nối dòng hoặc viết lệnh trên một dòng.

Lệnh `-Xshare:dump` yêu cầu JVM tạo archive, không chạy main của ứng dụng như một lần khởi động bình thường. Đóng gói archive cùng artifact ứng dụng và ghi nhận JDK build, classpath, module path và cấu hình đã dùng để tạo.

Không dùng class list/archive được tạo bởi một runtime không tương thích mà không kiểm tra. Nếu dump thất bại, đọc thông báo JVM; không coi file archive tồn tại là bằng chứng archive hợp lệ.

## 13. Chạy ứng dụng với AppCDS archive

Khi archive đã được tạo, chỉ định archive và giữ classpath tương ứng:

~~~text
java -Xshare:on ^
  -XX:SharedArchiveFile=app.jsa ^
  -cp app.jar com.example.Main
~~~

Dùng `-Xshare:on` khi muốn kiểm tra archive có thực sự được JVM chấp nhận. Nếu muốn chạy linh hoạt, dùng `-Xshare:auto` và xác minh log.

Archive không tự làm cho mọi class trong ứng dụng được chia sẻ. JVM chỉ dùng dữ liệu archive cho class đủ điều kiện và khớp với runtime/class loader/classpath liên quan.

## 14. Dynamic CDS archive

Từ JDK 13, HotSpot hỗ trợ tạo dynamic archive khi ứng dụng kết thúc bằng `-XX:ArchiveClassesAtExit`:

~~~text
java -XX:ArchiveClassesAtExit=app-dynamic.jsa ^
  -cp app.jar com.example.Main
~~~

Sau lần chạy tạo archive, dùng archive ở lần chạy sau:

~~~text
java -Xshare:on ^
  -XX:SharedArchiveFile=app-dynamic.jsa ^
  -cp app.jar com.example.Main
~~~

Dynamic archive thu thập class đủ điều kiện đã được nạp trong lần chạy ghi archive. Vì vậy, lần chạy huấn luyện cần đại diện cho các luồng khởi động quan trọng.

Nếu archive được tạo từ workload thiếu plugin hoặc tính năng thường dùng, lợi ích chia sẻ của các class đó sẽ không có. Tạo lại archive khi thay đổi JDK hoặc nội dung ứng dụng theo yêu cầu tương thích của runtime.

## 15. Điều kiện tương thích của archive

Archive gắn với môi trường JVM tạo ra nó. Các yếu tố cần giữ nhất quán hoặc xác minh gồm:

- JDK vendor, phiên bản và build.
- Kiến trúc CPU và nền tảng hệ điều hành.
- Classpath và thứ tự classpath entry.
- Module path và module configuration nếu archive liên quan.
- Các tùy chọn JVM ảnh hưởng đến layout hoặc chế độ sharing.
- Nội dung JAR/class thực tế tại đường dẫn được archive tham chiếu.

Đặc biệt với AppCDS, thay đổi classpath, thứ tự JAR hoặc nội dung artifact có thể làm class không còn khớp archive. Hãy tạo archive trong pipeline build/release cho đúng artifact cuối cùng thay vì dùng một archive chung không được kiểm soát.

## 16. Class loader và class đủ điều kiện

CDS không thể chia sẻ mọi class bất kể class loader. Khả năng archive phụ thuộc loader, nguồn class và điều kiện của implementation.

Các class nền tảng và class ứng dụng được nạp qua các built-in class loader là nhóm mục tiêu chính của CDS/AppCDS. Class do custom class loader, bytecode sinh động, framework proxy hoặc plugin loader tạo ra có thể không được archive theo cách mong muốn.

Không suy ra rằng class nằm trong JAR là chắc chắn shareable. Xác minh class load log và kết quả archive trên đúng JDK. Với hệ thống plugin hoặc custom loader, benchmark thực tế có thể cho thấy tỷ lệ chia sẻ thấp.

## 17. Tác động của Java agent và bytecode transformation

Java agent có thể biến đổi class bytes qua `ClassFileTransformer`. Khi class bị thay đổi trong quá trình load, khả năng dùng dữ liệu archive có thể bị ảnh hưởng tùy thứ tự và hành vi của JVM/provider.

Một số class không được share hoặc không thể dùng archive như mong đợi khi có transformer, class redefine/retransform hoặc instrumentation đặc thù. Bản thân agent cũng có thể tăng startup vì phải khởi tạo helper và xử lý class.

Nếu production dùng APM, coverage, tracing hoặc agent bảo mật, phải tạo archive và benchmark với đúng tập agent đó. Không benchmark CDS trong môi trường không agent rồi suy rộng kết quả cho production.

## 18. CDS không thay thế các tối ưu startup khác

CDS chỉ xử lý một phần chi phí khởi động. Các yếu tố khác vẫn có thể chiếm phần lớn:

- Khởi tạo dependency injection container và framework.
- Quét classpath, annotation hoặc resource.
- Đọc cấu hình, secret và file.
- Kết nối database, broker, DNS hoặc service discovery.
- JIT compilation và warm-up.
- Tạo thread, cache và object nghiệp vụ.
- I/O, CPU quota và contention của host.

Nếu startup chủ yếu bị chặn bởi kết nối mạng hoặc khởi tạo framework, CDS có thể chỉ cải thiện nhỏ. Đo thời gian từng pha trước khi đầu tư tạo và vận hành archive.

## 19. Xác minh class có được chia sẻ không

Không chỉ nhìn việc JVM khởi động thành công. Dùng unified logging trên JDK 9+:

~~~text
java -Xshare:on ^
  -XX:SharedArchiveFile=app.jsa ^
  -Xlog:cds=info,class+load=info ^
  -cp app.jar com.example.Main
~~~

Log class loading có thể cho biết nguồn nạp class, bao gồm shared archive khi class được lấy từ archive. Tag và nội dung log có thể khác giữa JDK build; kiểm tra tài liệu runtime cụ thể.

Nếu JVM fallback sang class loading thông thường, tìm lý do archive không dùng được: classpath không khớp, archive không tương thích, class không đủ điều kiện hoặc option cấu hình không hợp lệ.

## 20. Thiết kế benchmark startup công bằng

Benchmark CDS cần đo process startup thực, không chỉ đo một method trong JVM đang chạy. Một quy trình đáng tin cậy:

1. Chọn cùng JDK build, application artifact và cấu hình.
2. Chuẩn bị hai chế độ: CDS bật và CDS tắt.
3. Chạy nhiều process độc lập cho mỗi chế độ.
4. Đo từ lúc process bắt đầu đến readiness signal có ý nghĩa.
5. Dùng cùng dữ liệu, dependency và workload khởi động.
6. Ghi nhận cả cold-ish và warm page-cache condition nếu production có cả hai.
7. So sánh median, p90/p95 và phân bố, không chỉ một lần chạy.
8. Kiểm tra log để xác nhận archive thực sự được dùng.

Không lấy thời gian `java -version` làm đại diện cho startup của ứng dụng. Không dùng JMH như công cụ chính để đo process startup; JMH phù hợp benchmark code chạy trong JVM, còn startup cần harness tạo process mới.

## 21. Đo bộ nhớ đúng cách

Để đánh giá memory, chạy nhiều instance trên cùng host với cùng cấu hình heap và workload. Thu thập:

- RSS, PSS và shared/private pages ở hệ điều hành.
- Heap used/committed.
- Metaspace hoặc class metadata metrics phù hợp.
- Số JVM và thời điểm lấy mẫu.
- Mức tải và trạng thái warm-up.
- Bộ nhớ native, thread stack và direct buffer nếu liên quan.

So sánh tổng PSS của tất cả process và mức memory của từng instance. Nếu chỉ cộng RSS, shared archive pages có thể bị tính lặp.

Tách thời điểm startup khỏi steady state. Một archive có thể giảm footprint ban đầu nhưng heap hoặc cache ứng dụng tăng sau khi workload hoạt động.

## 22. Triển khai trong container và nhiều instance

CDS có thể hữu ích khi nhiều container/JVM chạy cùng node và dùng cùng JDK/application archive. Nếu archive nằm trong image hoặc volume, bảo đảm đường dẫn tồn tại, quyền đọc phù hợp và artifact khớp với image đang chạy.

Khả năng chia sẻ trang vật lý phụ thuộc cách archive được lưu/mount và page cache của host. Hai container dùng hai bản archive được copy riêng không nên mặc định sẽ có mức chia sẻ vật lý giống nhau.

Trong môi trường autoscaling, cân nhắc chi phí tạo archive, kích thước image, thời gian rollout và khả năng invalidation khi deploy. Archive phải được version cùng application artifact; không tái sử dụng archive cũ chỉ vì tên file không đổi.

## 23. Khi archive không dùng được

Các nguyên nhân phổ biến:

- JDK build hoặc kiến trúc không tương thích.
- Classpath/module path thay đổi.
- JAR được thay nội dung sau khi tạo archive.
- Archive bị thiếu, hỏng hoặc không có quyền đọc.
- Class loader hoặc class không đủ điều kiện.
- Option JVM làm thay đổi điều kiện sharing.
- Transformer/agent khiến một số class không thể dùng archive như mong đợi.

Với `-Xshare:auto`, JVM có thể tiếp tục bằng cách không dùng archive. Với `-Xshare:on`, startup có thể thất bại khi archive bắt buộc không sử dụng được. Cần chọn hành vi theo yêu cầu availability và quan sát log thay vì bỏ qua cảnh báo.

## 24. Giới hạn và trade-off vận hành

| Lợi ích tiềm năng | Giới hạn/trade-off |
| --- | --- |
| Giảm công việc class loading | Chỉ áp dụng cho class đủ điều kiện và có trong archive |
| Giảm metadata riêng | Heap, thread, native memory vẫn riêng |
| Chia sẻ trang archive giữa JVM | PSS/RSS cần đo đúng để thấy lợi ích |
| Giảm startup latency | Không giảm mọi pha khởi tạo ứng dụng |
| AppCDS chia sẻ class ứng dụng | Classpath, JDK và class loader có ràng buộc |
| Dynamic CDS giảm thao tác class list | Cần một lần chạy đại diện và chi phí ghi archive |
| Archive có thể đóng gói cùng release | Phải version, tái tạo và kiểm tra tương thích |
| Có thể dùng cùng agent | Transformer và agent có thể làm giảm tỷ lệ share hoặc tăng startup |

Không có tỷ lệ cải thiện chung cho mọi ứng dụng. Lợi ích cần được đo trên workload, JDK, host và deployment topology thực tế.

## 25. Quy trình áp dụng CDS trong dự án

Một quy trình triển khai có kiểm soát:

1. Đo baseline startup và memory khi CDS tắt.
2. Xác định JDK HotSpot/vendor và loại archive đang có.
3. Chọn AppCDS static hoặc dynamic CDS nếu class ứng dụng đáng kể.
4. Chạy workload đại diện để tạo class list/archive.
5. Đóng gói archive cùng đúng application artifact và JDK build.
6. Chạy với `-Xshare:on` trong test để phát hiện incompatibility.
7. Dùng log xác minh tỷ lệ class load từ archive.
8. Benchmark nhiều process và nhiều instance trên cùng host.
9. Kiểm tra với agent, plugin, module path và container giống production.
10. Theo dõi startup, PSS, fallback và lỗi archive sau rollout.

Nếu archive không mang lại cải thiện có ý nghĩa hoặc chi phí vận hành vượt lợi ích, có thể giữ default CDS hoặc không dùng AppCDS cho ứng dụng đó.

## 26. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi CDS là JIT cache | Kỳ vọng sai loại dữ liệu được chia sẻ | Phân biệt class metadata/archive với compiled code |
| Nghĩ CDS chia sẻ toàn bộ heap | Ước lượng memory sai | Heap và trạng thái ứng dụng vẫn riêng |
| Đo RSS rồi cộng nhiều JVM | Đếm trùng shared pages | Dùng PSS/shared-page metrics |
| Chỉ benchmark một lần | Kết quả nhiễu | Chạy nhiều process và báo phân bố |
| Dùng class list thiếu workload | Bỏ sót class cần archive | Huấn luyện bằng startup path đại diện |
| Thay JAR nhưng giữ archive cũ | Archive không khớp artifact | Tạo lại archive cho release mới |
| Bỏ qua class loader | Tỷ lệ share thấp hơn dự kiến | Xác minh loader và class load log |
| Benchmark không có agent | Không phản ánh production | Test với đúng tập agent |
| Cho rằng CDS tăng throughput | Chọn sai metric đánh giá | Đo startup, readiness và memory riêng |
| Dùng `-Xshare:auto` rồi không xem log | Không biết archive có được dùng | Kiểm tra unified logging |
| Coi archive file tồn tại là hợp lệ | JVM có thể fallback hoặc từ chối | Test bằng `-Xshare:on` trong CI |
| Không version archive | Deploy nhầm archive cũ | Gắn archive với JDK và application build |

## 27. Bài tập thực hành

**Bài tập 1 — Xác định CDS mặc định.** Chạy ứng dụng nhỏ với log CDS/class loading trên JDK mục tiêu. Ghi nhận class nào được load từ shared archive.

**Bài tập 2 — Baseline.** Chạy cùng ứng dụng với `-Xshare:off` và `-Xshare:on`. Đo process startup đến readiness qua nhiều lần chạy.

**Bài tập 3 — AppCDS class list.** Tạo class list bằng `-XX:DumpLoadedClassList`, sau đó tạo static archive với `-Xshare:dump`. Xác minh classpath và JDK được giữ nhất quán.

**Bài tập 4 — Dynamic CDS.** Tạo archive bằng `-XX:ArchiveClassesAtExit` trên JDK 13+. Khởi động lần tiếp theo với archive và xác minh log.

**Bài tập 5 — Workload đại diện.** So sánh archive được tạo từ startup tối thiểu với archive được tạo sau khi chạy các luồng khởi động quan trọng. Ghi nhận khác biệt class coverage.

**Bài tập 6 — Nhiều JVM.** Chạy nhiều process cùng archive trên một host. So sánh tổng RSS, PSS và shared pages để tránh đếm trùng.

**Bài tập 7 — Class loader.** Kiểm tra ứng dụng dùng plugin/custom class loader. Xác định class nào không được archive và lý do theo log/runtime.

**Bài tập 8 — Java agent.** Benchmark CDS có và không có APM/tracing agent. So sánh startup overhead và class sharing thực tế.

**Bài tập 9 — Tính tương thích.** Thay JDK build hoặc nội dung JAR, sau đó chạy với `-Xshare:on`. Ghi nhận lỗi archive và quy trình tạo lại.

**Bài tập 10 — Container rollout.** Đóng gói archive cùng image ứng dụng, chạy nhiều replica trên cùng node và đo PSS. Thử rollout phiên bản mới với archive mới.

## 28. Ghi nhớ

- CDS lưu dữ liệu class đã chuẩn bị trong archive để giảm một phần công việc class loading và có thể chia sẻ trang memory giữa JVM.
- CDS có từ Java 5; AppCDS mở rộng tới class ứng dụng ở JDK 10, default CDS được bật rộng rãi ở JDK 12 và dynamic CDS có từ JDK 13.
- Lợi ích chính là startup và footprint metadata, đặc biệt khi nhiều JVM cùng host; không mặc định tăng steady-state throughput.
- CDS không chia sẻ toàn bộ heap, thread stack, native allocation hay trạng thái ứng dụng.
- Phân biệt default CDS, AppCDS và dynamic CDS; chọn cách tạo archive phù hợp.
- Archive phụ thuộc JDK/runtime, classpath/module path, class loader và artifact; tạo lại khi release hoặc môi trường thay đổi.
- Class do custom loader, bytecode sinh động hoặc transformer xử lý có thể không được chia sẻ như mong muốn.
- Dùng `-Xshare:off` làm baseline, `-Xshare:on` để xác minh bắt buộc và `-Xshare:auto` cho chế độ linh hoạt.
- Xác minh class sharing bằng unified logging; file archive tồn tại không có nghĩa mọi class đã được chia sẻ.
- Đo startup tới readiness bằng nhiều process; đo memory bằng PSS/shared pages khi nhiều JVM dùng cùng archive.
- Benchmark với đúng JDK, agent, classpath, container và workload production.
- CDS là tối ưu có điều kiện; chỉ triển khai AppCDS/dynamic CDS khi lợi ích đo được lớn hơn chi phí tạo, version và vận hành archive.

