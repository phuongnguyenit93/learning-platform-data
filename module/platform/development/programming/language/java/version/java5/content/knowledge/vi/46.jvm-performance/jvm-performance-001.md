# Class Data Sharing và chia sẻ siêu dữ liệu lớp

## 1. Bối cảnh và mục tiêu

Class Data Sharing (CDS) là cơ chế của HotSpot JVM giúp giảm chi phí khởi động và một phần footprint bộ nhớ bằng cách chuẩn bị trước dữ liệu lớp vào archive. Khi JVM khởi động, nó có thể ánh xạ archive vào bộ nhớ và sử dụng phần siêu dữ liệu lớp đã được chuẩn bị thay vì lặp lại toàn bộ công việc nạp, phân tích và tạo cấu trúc runtime cho các lớp đó.

CDS được đưa vào HotSpot từ Java 5. Bản đầu tiên có phạm vi rất hẹp: chỉ hỗ trợ HotSpot Client VM và Serial GC trên các nền tảng được hỗ trợ lúc đó. Các giới hạn lịch sử này không phải cách sử dụng CDS trên JDK hiện đại.

CDS được mở rộng qua nhiều phiên bản:

- **AppCDS (JDK 10):** mở rộng archive để bao gồm lớp của ứng dụng và thư viện.
- **Dynamic CDS Archives (JDK 13):** tạo archive từ các lớp thực sự được nạp trong một lần chạy, giảm các bước chuẩn bị thủ công.
- **Default CDS archive (JDK 12 trên các bản dựng 64-bit phù hợp):** JDK cung cấp sẵn archive nền và bật CDS mặc định trên nhiều bản phân phối hiện đại.
- **AutoCreateSharedArchive (JDK 19):** tự tạo hoặc làm mới dynamic archive theo cấu hình khi cần.

CDS hiện vẫn là một tính năng hữu ích của HotSpot. Nó không phải API Java SE portable mà là khả năng của JVM và các tùy chọn launcher cụ thể. Vì vậy, cần kiểm tra JDK/vendor thực tế trước khi đưa cờ CDS vào cấu hình triển khai.

Sau bài học, bạn có thể:

- Giải thích archive CDS chứa dữ liệu gì và vì sao có thể giảm startup cost.
- Phân biệt CDS nền, AppCDS, dynamic archive và AOT cache.
- Hiểu khác biệt giữa CDS Java 5 và cách dùng trên JDK hiện đại.
- Sử dụng default archive và các tùy chọn `-Xshare`.
- Tạo, nạp và xác minh dynamic AppCDS archive.
- Chọn class workload đại diện để đưa vào archive.
- Nhận diện điều kiện làm archive không tương thích.
- Đo lợi ích startup và footprint bằng số liệu phù hợp.
- Bảo vệ archive và xử lý trường hợp JVM bỏ qua archive.

## 2. CDS lưu trữ và chia sẻ điều gì?

Khi JVM khởi động, nó cần nạp các lớp nền tảng và tạo nhiều cấu trúc metadata để quản lý lớp, method, constant pool và các thông tin liên quan. Phần công việc này có tính lặp lại giữa các lần chạy ứng dụng.

CDS chuẩn bị trước một tập dữ liệu lớp vào archive. Trong runtime, HotSpot có thể ánh xạ phần archive phù hợp vào bộ nhớ ở chế độ read-only. Trên cùng máy, nhiều JVM tương thích có thể ánh xạ và chia sẻ các trang dữ liệu read-only đó.

~~~text
                  CDS archive trên đĩa
                           |
              +------------+------------+
              |                         |
              v                         v
         JVM process A              JVM process B
              |                         |
              +-----------+-------------+
                          |
                          v
              Read-only mapped pages
              dùng chung trên cùng host
                          |
              +-----------+-----------+
              |                       |
              v                       v
       Runtime state A         Runtime state B
       heap/thread riêng       heap/thread riêng
~~~

Phần được chia sẻ là dữ liệu archive phù hợp, không phải toàn bộ trạng thái runtime của ứng dụng. Mỗi JVM vẫn có heap, thread, object mutable, connection, session và trạng thái nghiệp vụ riêng.

CDS có thể đem lại hai lợi ích:

1. **Startup:** JVM sử dụng dữ liệu lớp đã chuẩn bị, giảm một phần công việc nạp và xử lý class metadata.
2. **Footprint trên cùng host:** các trang archive read-only có thể được nhiều JVM cùng ánh xạ, giảm việc nhân bản một phần metadata trong RAM vật lý.

Không hiểu CDS là snapshot toàn bộ ứng dụng. Nó không lưu trạng thái request, dữ liệu người dùng, transaction đang chạy hoặc toàn bộ heap của một process để khôi phục ở lần chạy tiếp theo.

## 3. CDS không phải cache bytecode JIT thông thường

CDS tập trung vào class metadata và dữ liệu liên quan được JVM hỗ trợ lưu trong archive. Nó không đơn giản là cache các method đã JIT compile để lần chạy sau không cần biên dịch nữa.

Phân biệt các khái niệm:

| Cơ chế | Mục đích chính |
| --- | --- |
| CDS | Chia sẻ và tái sử dụng dữ liệu lớp đã chuẩn bị, giảm startup cost và một phần footprint. |
| AppCDS | Mở rộng CDS để lưu các lớp ứng dụng/thư viện phù hợp. |
| Dynamic CDS archive | Thu thập các lớp đã nạp trong một lần chạy và tạo archive bổ sung. |
| JIT compilation | Biên dịch bytecode thành mã máy trong runtime để cải thiện tốc độ thực thi. |
| AOT cache (JDK 24+) | Cache các artifact tối ưu hóa ahead-of-time; phạm vi có thể rộng hơn CDS và phụ thuộc phiên bản JDK. |

CDS có thể hỗ trợ các tối ưu hóa khởi động khác của JVM, nhưng không nên đánh đồng một archive CDS với cache mã máy đã biên dịch hoặc cache toàn bộ object graph.

## 4. Lịch sử và ranh giới phiên bản

Tên CDS xuất hiện từ Java 5, nhưng phạm vi triển khai đã thay đổi đáng kể:

| Phiên bản | Mốc phát triển | Ý nghĩa thực tế |
| --- | --- | --- |
| Java 5 | CDS ban đầu trong HotSpot | Hỗ trợ hẹp, chỉ HotSpot Client VM và Serial GC trên nền tảng được hỗ trợ. Đây là bối cảnh lịch sử, không phải cấu hình triển khai hiện nay. |
| Java 10 | AppCDS được mở rộng cho ứng dụng (JEP 310) | Có thể archive lớp ứng dụng và thư viện, không chỉ lớp nền tảng. |
| Java 12 | Default CDS archive trên các bản dựng 64-bit phù hợp | Nhiều JDK cung cấp archive nền sẵn và bật CDS tự động. |
| Java 13 | Dynamic CDS Archives (JEP 350) | Có thể tạo archive từ các lớp đã nạp khi ứng dụng kết thúc. |
| Java 19 | AutoCreateSharedArchive | Tự tạo hoặc thay archive không phù hợp theo quy tắc của runtime. |
| Java 24 | AOT cache | Có thêm cơ chế cache AOT riêng; không đồng nhất với CDS archive truyền thống. |

CDS là tính năng của HotSpot và các tùy chọn như `-XX:SharedArchiveFile` không phải cam kết rằng mọi JVM implementation đều hỗ trợ. JDK khác vendor, kiến trúc hoặc bản dựng có thể có hành vi và mức hỗ trợ khác nhau.

Khi đọc tài liệu cũ về Java 5, cần tránh áp dụng nguyên trạng các giới hạn Client VM/Serial GC, vị trí archive, class list hoặc quy trình tạo archive của thời kỳ đó cho JDK hiện đại.

## 5. Default CDS archive trên JDK hiện đại

Trên nhiều bản phân phối JDK hiện đại, archive CDS nền được cung cấp sẵn cùng JDK và được bật tự động nếu không tắt. Với Oracle JDK 25, tài liệu mô tả default archive được đóng gói sẵn và được sử dụng mặc định.

Ví dụ chạy ứng dụng theo cấu hình tự động:

~~~text
java -Xshare:auto -jar service.jar
~~~

`-Xshare:auto` cho phép JVM dùng archive nếu archive phù hợp và có thể tải. Đây là chế độ mặc định trên nhiều JDK hiện đại; ghi rõ tùy chọn có thể hữu ích trong script vận hành để người đọc hiểu ý định.

Đường dẫn archive mặc định thường nằm dưới thư mục JDK, ví dụ:

~~~text
$JAVA_HOME/lib/server/classes.jsa
~~~

Trên Windows, một vị trí thường gặp là:

~~~text
%JAVA_HOME%\bin\server\classes.jsa
~~~

Không hard-code đường dẫn này vào ứng dụng. Vị trí thực tế phụ thuộc bản phân phối, nền tảng, kiến trúc và cách đóng gói runtime.

Default archive thường chứa tập lớp nền tảng được chọn để phục vụ phần lớn ứng dụng. Nếu ứng dụng có nhiều lớp framework và thư viện riêng, archive mặc định không nhất thiết bao phủ phần lớn chi phí nạp lớp của ứng dụng đó. AppCDS giải quyết phần mở rộng này.

## 6. Ý nghĩa các tùy chọn -Xshare

Các giá trị thường gặp:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `-Xshare:auto` | Dùng CDS khi archive phù hợp và có thể tải; nếu không, JVM có thể tiếp tục nạp lớp theo cách bình thường. |
| `-Xshare:on` | Yêu cầu CDS phải được bật; JVM có thể dừng khởi động nếu archive không dùng được. |
| `-Xshare:off` | Tắt CDS cho lần chạy đó. |
| `-Xshare:dump` | Tạo static archive theo quy trình dump và class list của HotSpot. |

Ví dụ tắt CDS để làm baseline so sánh:

~~~text
java -Xshare:off -jar service.jar
~~~

`-Xshare:on` hữu ích cho kiểm thử xác nhận archive có thực sự tải được hay không. Tài liệu JDK hiện hành cảnh báo không nên dùng nó làm cấu hình production thông thường, vì một thay đổi JDK/VM option hoặc archive không tương thích có thể làm JVM thoát ngay lúc startup.

Trong production, giữ hành vi fallback an toàn của `-Xshare:auto` trừ khi có lý do rõ ràng và đã kiểm chứng cho một chính sách khác.

## 7. AppCDS: mở rộng archive cho lớp ứng dụng

AppCDS mở rộng CDS để bao gồm các lớp ngoài tập lớp nền tảng của JDK, chẳng hạn:

- Lớp trong thư viện framework.
- Lớp ứng dụng nằm trong JAR.
- Lớp trên runtime image hoặc module path khi đáp ứng điều kiện.
- Một số lớp được nạp bởi custom class loader nếu loader và lớp đáp ứng quy tắc archive của JVM.

AppCDS có thể hữu ích với service có nhiều dependency, framework lớn hoặc ứng dụng được khởi chạy thành nhiều JVM giống nhau trên cùng host.

Không phải mọi class đều có thể archive. Khả năng archive phụ thuộc class loader, nguồn class, cấu hình module/class path, loại lớp và các điều kiện của HotSpot. Lớp không phù hợp vẫn được JVM nạp theo quy trình bình thường.

### 7.1. Tại sao cần workload đại diện?

Archive chỉ có thể chứa những lớp được phát hiện hoặc lựa chọn trong quá trình tạo archive. Với dynamic archive, JVM ghi nhận các lớp thực sự được nạp trong lần chạy tạo archive.

Nếu chỉ chạy ứng dụng ở chế độ health check mà không đi qua luồng khởi tạo framework, route, serializer hoặc plugin, archive có thể bỏ sót lớp được dùng trong workload thật.

Quy trình tạo archive nên bao gồm:

1. Khởi động ứng dụng với cấu hình production tương đương.
2. Chạy các luồng khởi tạo quan trọng.
3. Kích hoạt các tính năng và module thường dùng.
4. Chạy một tập request đại diện nếu việc đó giúp nạp lớp cần thiết.
5. Kết thúc ứng dụng có kiểm soát để JVM hoàn tất tạo archive.

Không cần cố đưa mọi lớp có thể tồn tại vào archive. Chọn tập lớp thực sự có ích giúp archive nhỏ hơn và giảm chi phí tạo, lưu trữ, triển khai.

## 8. Tạo dynamic CDS archive bằng ArchiveClassesAtExit

Dynamic CDS là cách bắt đầu đơn giản cho nhiều ứng dụng. JVM ghi archive khi ứng dụng kết thúc bình thường.

Ví dụ tạo archive:

~~~text
java -XX:ArchiveClassesAtExit=service.jsa -jar service.jar
~~~

Trong lần chạy này, JVM sử dụng archive CDS nền nếu có và ghi thêm một dynamic archive chứa các lớp phù hợp đã được nạp nhưng chưa có trong archive nền.

Sau khi archive được tạo, chạy ứng dụng với archive:

~~~text
java -XX:SharedArchiveFile=service.jsa -jar service.jar
~~~

Dynamic archive lưu thông tin về archive nền mà nó dựa vào. Trong trường hợp thông thường, chỉ định dynamic archive là đủ để HotSpot tìm archive nền tương ứng. Khi cần dùng một static archive cụ thể làm base, có thể chỉ định cả hai archive theo cú pháp của JDK.

Trên Windows, dấu phân cách giữa static và dynamic archive trong giá trị `-XX:SharedArchiveFile` là dấu chấm phẩy (`;`), không phải dấu hai chấm (`:`).

### 8.1. Archive được tạo khi JVM thoát

`-XX:ArchiveClassesAtExit` không tạo archive ngay khi ứng dụng vừa khởi động. JVM tạo archive trong quá trình kết thúc. Nếu process bị kill cưỡng bức, crash hoặc không đi qua đường shutdown phù hợp, không nên giả định archive đã được ghi hoàn chỉnh.

Việc tạo archive có thể làm tăng chi phí trong giai đoạn khởi động và kết thúc. Vì vậy:

- Không bật tạo archive ở mọi lần khởi động production nếu không có kế hoạch rõ ràng.
- Tạo archive trong một lượt build/training hoặc môi trường staging có workload đại diện.
- Chỉ đưa archive đã hoàn tất và được kiểm chứng vào image/deployment.
- Không để nhiều process đồng thời ghi cùng một file archive.

## 9. Tự động tạo archive với AutoCreateSharedArchive

Từ JDK 19, HotSpot có tùy chọn `-XX:+AutoCreateSharedArchive` để tự động hóa quy trình tạo và sử dụng dynamic archive.

Ví dụ:

~~~text
java -XX:+AutoCreateSharedArchive -XX:SharedArchiveFile=service.jsa -jar service.jar
~~~

Khi file archive chưa tồn tại hoặc không hợp lệ theo quy tắc của JDK hỗ trợ tùy chọn này, JVM có thể tạo archive khi thoát. Nếu archive được tạo bởi một bản dựng JDK khác, runtime có thể bỏ qua và tạo lại theo quy tắc phiên bản.

Archive CDS gắn với build JDK cụ thể. Không xem một file `.jsa` là artifact dùng chung cho mọi JDK, mọi vendor hoặc mọi kiến trúc CPU. Khi đổi JDK build, cần để cơ chế tự tạo lại hoặc tạo archive mới trong pipeline tương ứng.

Lưu ý tương thích: theo tài liệu JDK 25, archive được tạo trước JDK 19 có thể bị `AutoCreateSharedArchive` bỏ qua mà không tự nạp hoặc thay thế. Khi dùng tùy chọn tự động này với archive có sẵn, cần kiểm tra nguồn gốc và phiên bản archive.

## 10. Tạo static AppCDS archive bằng class list

Dynamic archive thường đơn giản hơn, nhưng static archive vẫn hữu ích khi muốn chủ động kiểm soát tập lớp hoặc dùng một archive chung cho nhiều ứng dụng có class path phù hợp.

Quy trình tổng quát:

1. Chạy ứng dụng với CDS tắt để ghi lại các lớp đã nạp.
2. Dùng class list tạo static archive.
3. Chạy ứng dụng với archive vừa tạo.
4. Kiểm tra log để xác nhận lớp được nạp từ shared archive.

Ví dụ tạo class list:

~~~text
java -Xshare:off -XX:DumpLoadedClassList=service.classlist -cp service.jar com.example.Main
~~~

Tạo static archive:

~~~text
java -Xshare:dump -XX:SharedArchiveFile=service-static.jsa -XX:SharedClassListFile=service.classlist -cp service.jar
~~~

Sử dụng:

~~~text
java -XX:SharedArchiveFile=service-static.jsa -cp service.jar com.example.Main
~~~

Các ví dụ này minh họa quy trình HotSpot hiện đại; option, classpath và khả năng hỗ trợ phải được kiểm tra trên đúng JDK mục tiêu. Tài liệu JDK 25 mô tả classpath cho bước dump chỉ gồm JAR phù hợp. Với ứng dụng module, cần tuân thủ các điều kiện riêng của module path.

Static archive có thể chứa tập lớp nền và ứng dụng theo cách khác dynamic archive. Chỉ chọn static archive khi có nhu cầu vận hành cụ thể; không nên tăng độ phức tạp pipeline nếu dynamic archive đã đáp ứng.

## 11. Xác minh lớp có được nạp từ archive

Tạo file archive thành công không chứng minh mọi lớp mong muốn đều được sử dụng từ archive. Cần xác minh bằng log class loading hoặc log CDS.

Trên JDK hiện đại, có thể dùng unified logging:

~~~text
java -Xlog:class+load=info -XX:SharedArchiveFile=service.jsa -jar service.jar
~~~

Trong output, lớp được nạp từ archive thường có nguồn hiển thị tương tự `shared objects file`. Log CDS có thể giúp xác định archive có được nạp và lớp nào được archive chấp nhận:

~~~text
java -Xlog:cds=info -XX:SharedArchiveFile=service.jsa -jar service.jar
~~~

`-Xlog` thuộc hệ thống logging của các JDK mới hơn, không phải cú pháp Java 5. Với runtime cũ hơn, cách quan sát có thể dùng `-verbose:class`, nhưng định dạng log và mức chi tiết khác nhau theo phiên bản.

Không bật log chi tiết class loading lâu dài trên production nếu overhead và lượng log không cần thiết. Dùng trong thử nghiệm, staging hoặc một cửa sổ chẩn đoán có kiểm soát.

## 12. Điều kiện tương thích của archive

Archive CDS không phải file độc lập có thể mang tùy ý sang runtime khác. Một số điều kiện quan trọng theo JDK 25:

| Điều kiện | Ảnh hưởng |
| --- | --- |
| JDK build khác | Archive có thể không được nạp; nội dung archive phụ thuộc build JDK. |
| OS/CPU architecture khác | Archive có thể không tương thích với nền tảng đích. |
| JAR trên class path hoặc module path bị thay đổi | Archive có thể bị từ chối. |
| Class path lúc tạo khác class path runtime | Class path tạo archive cần trùng hoặc là prefix của class path runtime theo quy tắc hiện hành. |
| Class path hoặc module path chứa thư mục không rỗng | Không đáp ứng điều kiện CDS của JDK 25; archive có thể không được tạo hoặc không được nạp. |
| Module path dùng exploded module | JDK 25 yêu cầu modular JAR cho module path được archive. |
| Module options thay đổi | Một phần hoặc toàn bộ archive/module graph có thể không được dùng. |
| Dùng `--patch-module`, `--upgrade-module-path` hoặc `--limit-modules` | Theo tài liệu JDK 25, CDS bị vô hiệu hóa trong các trường hợp này. |

Đây là các quy tắc của runtime hiện đại được tham chiếu trong bài, không phải hợp đồng áp dụng cho mọi phiên bản Java từ 5. Hãy đọc đúng tài liệu launcher của JDK đang triển khai vì các điều kiện đã thay đổi theo thời gian.

### 12.1. Gắn archive với artifact và JDK build

Một pipeline triển khai nên coi archive là artifact phụ thuộc vào:

- JDK vendor và version/build.
- Hệ điều hành và kiến trúc CPU.
- Phiên bản ứng dụng.
- Bộ JAR dependency.
- Class path/module path và các option liên quan.
- Workload dùng trong giai đoạn tạo archive.

Khi một thành phần thay đổi, cần đánh giá archive có còn hợp lệ hay phải tạo lại. Không tái sử dụng archive cũ chỉ vì tên file vẫn tồn tại.

## 13. Custom class loader và lớp không archive được

AppCDS có thể hỗ trợ lớp do custom class loader nạp trong các điều kiện mà HotSpot cho phép. Tuy nhiên, không phải mọi class loader hoặc mọi class đều tự động được archive.

Các yếu tố có thể ảnh hưởng:

- Cách class loader tìm và định nghĩa lớp.
- Nguồn bytecode và tính ổn định của nguồn đó.
- Quan hệ delegation giữa các loader.
- Lớp được tạo động hoặc bytecode được sinh ở runtime.
- Module, package, protection domain và các ràng buộc của JVM.

Lớp được sinh bằng proxy, bytecode generation hoặc plugin runtime có thể không phù hợp với archive tĩnh nếu nó không tồn tại hoặc không được nạp trong giai đoạn tạo archive. Khi đó JVM tiếp tục dùng class loading bình thường.

Không thay đổi class loader chỉ để ép mọi lớp vào archive. Trước hết đo startup, xác định phần lớp chiếm chi phí đáng kể và kiểm tra hỗ trợ của HotSpot cho đúng loại loader.

## 14. Lợi ích và giới hạn hiệu năng

CDS có thể cải thiện startup đáng kể với ứng dụng nhỏ hoặc ứng dụng có tỷ lệ chi phí khởi tạo lớp nền lớn so với tổng thời gian chạy. Với ứng dụng lớn, startup bị chi phối bởi I/O, dependency injection, kết nối dịch vụ, migration hoặc công việc nghiệp vụ, lợi ích tương đối có thể nhỏ hơn.

Không giả định CDS luôn làm giảm RSS hiển thị của từng process. Các trang archive được memory-map có thể xuất hiện trong số liệu bộ nhớ của từng process dù chúng được chia sẻ vật lý. Khi phân tích footprint, phân biệt:

- RSS (resident set size) của từng process.
- PSS (proportional set size) hoặc metric tương đương để phân bổ phần trang dùng chung.
- Tổng bộ nhớ vật lý thực sự của các JVM trên host.
- Heap committed/used, metaspace và native memory.

CDS không thay thế tối ưu heap, GC, thread, classpath hoặc thời gian khởi tạo framework. Nó tối ưu một phần chi phí liên quan đến lớp và dữ liệu JVM có thể archive.

### 14.1. Đo đúng mục tiêu

Để đánh giá CDS, nên đo:

1. Startup time từ lúc tạo process đến readiness thực tế.
2. Thời gian đến request đầu tiên đạt latency mục tiêu.
3. CPU time trong giai đoạn startup.
4. RSS/PSS và tổng memory trên host khi chạy nhiều JVM.
5. Tỷ lệ lớp mong muốn thực sự được nạp từ archive.
6. Thời gian và chi phí tạo archive.

So sánh nhiều lần chạy, giữ cấu hình/JDK/workload tương đương và phân biệt cold start với warm filesystem cache. Không kết luận chỉ từ một lần chạy hoặc một con số Hello World.

## 15. Bảo vệ và quản lý archive

Archive CDS là đầu vào của JVM. Người có thể thay thế archive có thể tác động đến dữ liệu mà runtime sử dụng khi nạp lớp. Vì vậy:

- Chỉ cho pipeline/build identity được phép tạo và thay archive.
- Đặt archive trong thư mục có quyền ghi hạn chế.
- Không tải archive không rõ nguồn gốc từ người dùng hoặc nguồn không tin cậy.
- Kiểm tra tính toàn vẹn khi lưu trữ/truyền tải theo cơ chế của tổ chức.
- Triển khai archive cùng phiên bản JDK và artifact đã tạo ra nó.
- Không cho nhiều job cùng ghi một archive path.

Tùy chọn `-XX:+VerifySharedSpaces` có thể kiểm tra CRC32 để phát hiện hư hỏng ngoài ý muốn trong archive. CRC32 không phải chữ ký số và không xác thực nguồn gốc archive; quyền truy cập và quy trình supply chain vẫn cần được bảo vệ.

## 16. Quy trình triển khai thực tế

~~~text
Chọn JDK build và artifact ứng dụng
                 |
                 v
       Chạy workload đại diện
                 |
                 v
      Tạo dynamic CDS archive
                 |
                 v
     Kiểm tra archive được tạo
                 |
                 v
   Chạy lại với SharedArchiveFile
                 |
                 v
 Xác minh class loading và log CDS
                 |
                 v
 Đo startup / latency / PSS / CPU
                 |
          +------+------+
          |             |
          v             v
      Có lợi ích     Không có lợi ích
          |             |
          v             v
 Đưa vào deployment  Bỏ archive hoặc
 và version hóa       thử cấu hình khác
~~~

Trong CI/CD, archive nên được tạo từ cùng JDK image và bộ dependency sẽ triển khai. Có thể lưu archive cùng artifact ứng dụng hoặc tạo trong image build tùy kiến trúc đóng gói. Không tạo archive bằng JDK khác rồi giả định runtime sẽ chấp nhận.

Nếu workload thay đổi lớn, ví dụ thêm module hoặc bật plugin mới, hãy tạo lại archive để lớp cần thiết được thu thập. Theo dõi tỷ lệ lớp được archive sử dụng và chi phí tạo archive theo từng phiên bản.

## 17. Khi nào nên dùng CDS/AppCDS?

CDS đáng thử khi:

- Ứng dụng khởi động thường xuyên hoặc scale out nhiều process.
- Startup latency ảnh hưởng trực tiếp thời gian phục vụ.
- Có nhiều JVM giống nhau chạy trên cùng host.
- Ứng dụng dùng framework/dependency lớn và có tập lớp ổn định.
- Có pipeline tạo archive gắn với JDK và dependency version.

CDS có thể ít lợi ích khi:

- Process chạy lâu và startup không phải vấn đề.
- Ứng dụng chủ yếu chờ dịch vụ ngoài hoặc công việc I/O trong startup.
- Class path thay đổi liên tục khiến archive phải tạo lại thường xuyên.
- Phần lớn lớp được sinh động và không phù hợp archive.
- Chi phí tạo, lưu trữ và kiểm chứng archive lớn hơn lợi ích đo được.

Đừng bật các tùy chọn CDS nâng cao chỉ vì chúng tồn tại. Bắt đầu với default CDS, sau đó đo xem AppCDS có cải thiện ứng dụng cụ thể hay không.

## 18. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| CDS lưu toàn bộ heap của ứng dụng. | CDS tập trung vào class metadata và dữ liệu liên quan được hỗ trợ; không phải snapshot toàn bộ trạng thái ứng dụng. |
| CDS là API Java SE portable. | Các archive và cờ như `-XX:SharedArchiveFile` là tính năng/tùy chọn JVM cụ thể, chủ yếu của HotSpot. |
| Giới hạn Java 5 áp dụng cho JDK mới. | Java 5 CDS chỉ hỗ trợ rất hẹp; AppCDS và dynamic archive được mở rộng ở các bản JDK sau. |
| Default archive chứa mọi lớp ứng dụng. | Archive nền chủ yếu chứa tập lớp nền tảng; AppCDS bổ sung lớp ứng dụng phù hợp. |
| Mọi lớp đều được archive. | Class loader, nguồn lớp, module và điều kiện runtime có thể khiến lớp không được archive. |
| Archive dùng được trên mọi JDK. | Archive phụ thuộc build JDK, nền tảng và cấu hình class/module path. |
| Tạo dynamic archive không cần workload. | Archive chỉ thu thập lớp đã nạp; workload thiếu sẽ bỏ sót lớp quan trọng. |
| `ArchiveClassesAtExit` ghi archive ngay khi startup. | JVM tạo archive khi kết thúc; process crash có thể không tạo archive hoàn chỉnh. |
| `-Xshare:on` là lựa chọn production an toàn nhất. | Cờ này có thể làm JVM thoát nếu archive không dùng được; dùng để kiểm thử. |
| `-Xshare:auto` luôn làm ứng dụng nhanh hơn. | Lợi ích phụ thuộc workload; phải đo startup, CPU và memory. |
| RSS từng process tăng nghĩa CDS làm tăng memory thực. | Trang memory-map dùng chung có thể bị tính vào RSS của nhiều process; cần xem PSS/tổng host. |
| CRC32 xác thực archive đến từ nguồn tin cậy. | CRC32 chỉ phát hiện một số hư hỏng; không thay chữ ký hoặc kiểm soát nguồn gốc. |
| Archive cũ vẫn dùng sau khi đổi JDK hoặc JAR. | Archive có thể bị từ chối hoặc mất hiệu lực; tạo lại theo artifact/JDK mới. |

## 19. Bài tập tự kiểm tra

**Câu 1.** CDS giải quyết vấn đề gì?

**Đáp án:** Giảm một phần chi phí startup bằng archive dữ liệu lớp đã chuẩn bị và có thể chia sẻ các trang read-only giữa JVM tương thích trên cùng host.

**Câu 2.** AppCDS khác CDS nền ở điểm nào?

**Đáp án:** AppCDS mở rộng archive để chứa các lớp ứng dụng và thư viện phù hợp, không chỉ tập lớp nền tảng của JDK.

**Câu 3.** Dynamic CDS archive được tạo ở giai đoạn nào?

**Đáp án:** Với `-XX:ArchiveClassesAtExit`, JVM tạo archive khi ứng dụng kết thúc.

**Câu 4.** Vì sao cần workload đại diện khi tạo archive?

**Đáp án:** Dynamic archive dựa trên các lớp thực sự được nạp trong lần chạy; workload thiếu sẽ không ghi nhận các lớp quan trọng.

**Câu 5.** `-Xshare:auto` và `-Xshare:on` khác nhau thế nào?

**Đáp án:** `auto` cho phép fallback khi archive không dùng được; `on` yêu cầu CDS và có thể làm JVM thoát nếu archive không hợp lệ.

**Câu 6.** Vì sao không thể dùng một archive cho mọi JDK?

**Đáp án:** Archive phụ thuộc build JDK, nền tảng, class path/module path và các tùy chọn tạo archive.

**Câu 7.** Vì sao RSS từng process có thể gây hiểu nhầm khi đo CDS?

**Đáp án:** Nhiều process có thể cùng ánh xạ trang read-only; RSS có thể tính trang đó vào từng process dù bộ nhớ vật lý được chia sẻ.

**Câu 8.** CDS có thay thế JIT compilation không?

**Đáp án:** Không. CDS chuẩn bị và chia sẻ dữ liệu lớp; JIT compile bytecode thành mã máy trong runtime để tăng tốc thực thi.

## Ghi nhớ

CDS là cơ chế HotSpot dùng archive dữ liệu lớp đã chuẩn bị để giảm startup cost và chia sẻ một phần metadata read-only giữa các JVM tương thích trên cùng host. Java 5 chỉ có CDS rất hạn chế; AppCDS xuất hiện từ JDK 10, dynamic archive từ JDK 13 và default archive được bật sẵn trên nhiều JDK hiện đại. Bắt đầu với `-Xshare:auto`; dùng AppCDS khi startup của lớp ứng dụng là chi phí đáng kể. Dynamic archive cần workload đại diện và được tạo khi JVM thoát. Archive phụ thuộc JDK build, OS/CPU, JAR và class/module path; phải xác minh class loading, đo startup/PSS/CPU và bảo vệ quyền ghi archive trước khi đưa vào production.

### Tài liệu tham khảo

- [OpenJDK — JEP 310: Application Class-Data Sharing](https://openjdk.org/jeps/310): mở rộng CDS cho lớp ứng dụng từ JDK 10.
- [OpenJDK — JEP 350: Dynamic CDS Archives](https://openjdk.org/jeps/350): tạo archive động khi ứng dụng kết thúc.
- [Dev.java — CDS and AppCDS in HotSpot](https://dev.java/learn/jvm/other-tools/cds-appcds/): lịch sử, tạo archive, xác minh và xử lý sự cố.
- [Oracle JDK 25 — Class Data Sharing](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html): default archive, AppCDS và điều khiển CDS.
- [Oracle JDK 25 — java command: Using CDS Archives](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): dynamic/static archive, AutoCreateSharedArchive và các điều kiện tương thích.
