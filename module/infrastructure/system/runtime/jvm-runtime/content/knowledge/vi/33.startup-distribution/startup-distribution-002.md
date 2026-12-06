# Class Data Sharing và mục đích chia sẻ metadata đã chuẩn bị

## 1. Class Data Sharing giải quyết vấn đề gì?

Khi một JVM khởi động, nó phải nạp nhiều lớp nền tảng của JDK và lớp của ứng dụng. Với mỗi class, JVM đọc bytecode, tạo cấu trúc runtime, thực hiện các bước kiểm tra/liên kết cần thiết và chuẩn bị metadata để code có thể sử dụng lớp đó.

Một số nhóm lớp giống nhau được dùng trong nhiều process Java trên cùng máy. Nếu mỗi process đều phải xử lý và giữ một bản metadata riêng, startup có thể tốn thời gian và các process có thể tiêu thụ bộ nhớ trùng lặp.

**Class Data Sharing (CDS)** cho phép JVM tạo một archive chứa dữ liệu lớp đã được chuẩn bị trước. Khi khởi động, JVM có thể map archive vào không gian địa chỉ của process và dùng các vùng dữ liệu có thể chia sẻ. Hệ điều hành có thể dùng chung các physical memory pages tương ứng giữa nhiều process, giảm việc nạp và lưu trữ lặp lại.

CDS hướng tới hai lợi ích chính:

- **Giảm thời gian khởi động:** một phần công việc xử lý class data đã được thực hiện khi tạo archive.
- **Giảm footprint bộ nhớ giữa nhiều JVM:** các vùng archive có thể được map và chia sẻ qua page cache/page mapping của hệ điều hành thay vì mỗi process giữ một bản private đầy đủ.

AppCDS mở rộng cơ chế này để có thể chia sẻ thêm class của ứng dụng và dependency. Dynamic CDS archive còn cho phép ghi nhận class đã được nạp trong một lần chạy để tái sử dụng ở lần chạy sau.

CDS không làm cho mọi hoạt động khởi động biến mất. Ứng dụng vẫn phải thực hiện initialization, tạo object runtime, mở kết nối, nạp cấu hình và thực hiện các công việc nghiệp vụ cần thiết.

## 2. Metadata của class là gì?

Khi JVM nạp một class, nó cần biểu diễn nhiều thông tin runtime, chẳng hạn:

- Tên lớp, superclass và interface.
- Field, method, access flags và descriptor.
- Runtime constant pool và symbolic references.
- Thông tin phục vụ verification và linking.
- Annotation, generic signature và các metadata liên quan.
- Cấu trúc nội bộ để JVM thực thi bytecode, reflection và dispatch method.

Trong HotSpot, phần lớn class metadata được quản lý trong Metaspace. Cách bố trí nội bộ cụ thể là chi tiết implementation và có thể thay đổi theo JDK.

CDS archive lưu một biểu diễn đã chuẩn bị của những class đủ điều kiện. Khi JVM dùng archive, nó có thể map dữ liệu này thay vì phải tạo lại toàn bộ class metadata từ class file trong mỗi process.

### 2.1. Metadata khác object nghiệp vụ trên heap

Không nên hiểu CDS là snapshot toàn bộ heap của ứng dụng.

| Thành phần | Ví dụ | CDS xử lý thế nào? |
|---|---|---|
| Class metadata | Method, field, constant pool, class structure | Là trọng tâm của CDS |
| Class loader information | Quan hệ định nghĩa và điều kiện chia sẻ class | Phải phù hợp với quy tắc archive và runtime |
| Object nghiệp vụ | Order, Customer, cache entry | Không được chia sẻ hàng loạt chỉ vì bật CDS |
| Static mutable state | Map, counter hoặc singleton có trạng thái thay đổi | Không trở thành trạng thái mutable dùng chung giữa các JVM |
| Một số archived heap objects | Một số object đặc biệt như interned strings hoặc class mirrors trong cấu hình hỗ trợ | Có thể được lưu ở vùng archive riêng; không đồng nghĩa chia sẻ mọi object |

Một số phiên bản HotSpot hỗ trợ archived Java heap objects cho một số dữ liệu đặc biệt. Đây là khả năng có giới hạn và phụ thuộc runtime; không được suy ra rằng object nghiệp vụ bất kỳ sẽ tự động nằm trong archive.

### 2.2. Metadata đã chuẩn bị không có nghĩa class đã được initialize

CDS có thể giảm công việc cần làm để nạp và chuẩn bị class data. Nhưng trạng thái initialization của class vẫn phải tuân theo quy tắc JVM trong process hiện tại.

Static initializer có side effect vẫn phải được thực thi khi class cần initialization trong process đó. Ví dụ, CDS không thể thay thế việc:

- Đọc cấu hình riêng của instance.
- Tạo connection pool.
- Đọc secret hoặc dữ liệu runtime.
- Gọi database hay remote service.
- Khởi tạo cache mutable theo tenant.

Đây là lý do CDS có thể giảm class-loading work nhưng không tự giải quyết application initialization chậm.

## 3. Archive được dùng như thế nào?

CDS archive là file được tạo trước và được JVM đọc khi khởi động. Trong HotSpot, archive thường chứa các vùng dữ liệu có thể được map vào address space của process. Những vùng read-only phù hợp có thể được nhiều process chia sẻ cùng physical pages.

~~~mermaid
flowchart TD
    A[Class files cua JDK va ung dung] --> B[Archive generation]
    B --> C[CDS archive]
    C --> D[JVM process A map archive]
    C --> E[JVM process B map archive]
    D --> F[Shared read-only pages]
    E --> F
    D --> G[Private runtime state cua A]
    E --> H[Private runtime state cua B]
~~~

Hình này minh họa nguyên lý chia sẻ. JVM process A và B có runtime state riêng, nhưng có thể dùng chung một số memory pages của archive. Những dữ liệu cần thay đổi riêng cho process không được biến thành một vùng mutable state dùng chung.

### 3.1. Memory mapping và copy-on-write

Khi archive được map, hệ điều hành quản lý việc ánh xạ file vào không gian địa chỉ của process. Các vùng có thể chia sẻ được map theo cách cho phép nhiều process tham chiếu cùng physical pages.

Một số vùng archive là read-only; vùng có đặc tính cần ghi hoặc relocate có thể được xử lý theo quy tắc khác. Nếu một page cần thay đổi theo process, cơ chế memory mapping/copy-on-write có thể tạo bản riêng thay vì sửa nội dung dùng chung.

Do đó, lợi ích memory sharing phụ thuộc:

- Archive có được map thành công hay không.
- Những vùng nào có thể được chia sẻ.
- Các process có dùng cùng archive tương thích hay không.
- Hệ điều hành và runtime hỗ trợ cách mapping đó ra sao.
- Số process cùng sử dụng archive.

Không nên tính tổng RSS của các JVM rồi kết luận toàn bộ archive đã bị nhân lên theo số process. RSS có thể tính các trang shared vào từng process; PSS hoặc công cụ phân tích shared/private pages có thể cho góc nhìn phân bổ hợp lý hơn.

## 4. CDS tích hợp sẵn và AppCDS

### 4.1. CDS cho class nền tảng

JDK có thể cung cấp một archive mặc định chứa dữ liệu của các class nền tảng thường dùng. Trên nhiều bản HotSpot hiện đại, CDS được bật tự động theo chế độ phù hợp.

Điều này giúp các ứng dụng Java dùng chung phần dữ liệu class nền tảng mà không phải tự tạo archive ứng dụng.

### 4.2. AppCDS cho class của ứng dụng

Application Class-Data Sharing (AppCDS) mở rộng cơ chế archive cho class từ application classpath/module path và một số class loader được hỗ trợ.

AppCDS hữu ích khi nhiều instance khởi động cùng một ứng dụng hoặc cùng bộ dependency. Ví dụ:

- Nhiều replica của một service trong Kubernetes.
- Nhiều worker JVM chạy cùng một batch application.
- Nhiều process chạy cùng bộ thư viện framework.
- Các lần restart thường xuyên trong môi trường autoscaling.

Nếu mỗi instance có classpath khác nhau hoặc load class từ các nguồn động khác nhau, mức tái sử dụng archive có thể thấp hơn.

### 4.3. Static archive và dynamic archive

Có hai cách tạo archive thường gặp:

- **Static CDS/AppCDS archive:** tạo trước bằng quy trình dump dựa trên class list và cấu hình classpath/module path.
- **Dynamic CDS archive:** tạo từ các class đã được nạp trong một lần chạy ứng dụng, thường lưu archive khi process kết thúc bình thường.

Dynamic archive thường được sử dụng cùng base archive của JDK. Cách tạo và điều kiện tương thích phụ thuộc JDK version.

## 5. Tạo dynamic AppCDS archive

Với JDK hỗ trợ dynamic archiving, có thể yêu cầu JVM lưu các class phù hợp khi ứng dụng thoát:

~~~bash
java -XX:ArchiveClassesAtExit=app-cds.jsa -jar app.jar
~~~

Chạy ứng dụng theo một startup path đại diện, đợi các class quan trọng được nạp, sau đó kết thúc process bình thường để archive được ghi.

Lần chạy sau, dùng archive:

~~~bash
java -XX:SharedArchiveFile=app-cds.jsa -jar app.jar
~~~

Đây là ví dụ khái niệm. Hãy kiểm tra tài liệu của JDK đang dùng về dynamic archive, base archive, đường dẫn archive và điều kiện tạo archive. Một số phiên bản hoặc cách đóng gói cần thêm flags hoặc classpath cụ thể.

### 5.1. Chọn lần chạy tạo archive

Archive chỉ có thể chứa các class đã được nạp và đủ điều kiện chia sẻ trong lần tạo archive. Vì vậy:

- Chạy startup path đại diện cho production.
- Kích hoạt các tính năng và module thường dùng nếu muốn class của chúng được ghi nhận.
- Tránh chạy workload có dữ liệu nhạy cảm hoặc side effect ngoài dự kiến chỉ để tạo archive.
- Ghi lại JDK build, classpath, module path và flags dùng khi tạo.
- Kiểm tra archive có được tạo và dùng thành công ở lần chạy tiếp theo.

Nếu lần training chỉ đi qua một nhánh nhỏ, các class được dùng ở nhánh khác có thể không có trong archive. Ứng dụng vẫn có thể nạp các class đó theo cách thông thường.

### 5.2. Archive generation không phải benchmark

Lần chạy dùng để tạo archive có thể có overhead và không đại diện hiệu năng production. Đo startup phải so sánh các lần chạy riêng:

1. Baseline không dùng AppCDS.
2. Lần chạy có dùng archive.
3. Cùng JDK, artifact, classpath, container limits và workload.
4. Nhiều lần lặp để giảm ảnh hưởng cold filesystem cache hoặc nhiễu hệ thống.

## 6. Tạo static AppCDS archive bằng class list

Một quy trình tổng quát trên các JDK hỗ trợ class-list workflow:

### Bước 1: ghi danh sách class đã nạp

~~~bash
java -Xshare:off \
     -XX:DumpLoadedClassList=app.classlist \
     -jar app.jar
~~~

Chạy một startup path đại diện. JVM ghi danh sách class đã nạp vào file class list.

### Bước 2: tạo archive

~~~bash
java -Xshare:dump \
     -XX:SharedClassListFile=app.classlist \
     -XX:SharedArchiveFile=app-cds.jsa \
     -cp app.jar
~~~

### Bước 3: chạy ứng dụng với archive

~~~bash
java -Xshare:on \
     -XX:SharedArchiveFile=app-cds.jsa \
     -cp app.jar \
     com.example.Main
~~~

Các ví dụ trên minh họa mô hình lệnh. Cú pháp, classpath, cách kết hợp base archive và app archive có thể khác giữa JDK/vendor. Hãy kiểm tra java -X, java -XX:+PrintFlagsFinal hoặc tài liệu đúng phiên bản trước khi dùng trong build pipeline.

### 6.1. Class list có giới hạn

Class list phản ánh những lớp được nạp trong lần ghi. Nó không tự phát hiện mọi code path có thể chạy trong production. Nếu class loader hoặc classpath khác khi tạo và sử dụng archive, một số class có thể không được chia sẻ.

Một archive thiếu class không nhất thiết làm ứng dụng không chạy; JVM thường có thể nạp class theo con đường thông thường nếu classpath/runtime vẫn hợp lệ. Tuy nhiên, lợi ích CDS sẽ thấp hơn dự kiến.

## 7. Điều kiện tương thích của archive

CDS archive gắn với runtime và điều kiện tạo archive. Không nên sao chép archive tùy ý giữa các môi trường khác nhau.

Các yếu tố quan trọng:

- JDK vendor, version, build và kiến trúc.
- Base archive và dynamic archive được tạo từ runtime tương thích.
- Classpath/module path và thứ tự entry.
- Class loader identity và loại class loader.
- Các JVM flags có ảnh hưởng tới archive hoặc class layout.
- OS, CPU architecture và một số đặc tính runtime.

### 7.1. JDK update hoặc vendor khác nhau

Archive được tạo bởi một JDK build có thể không dùng được với build khác. Ngay cả khi cùng major version, khác update/vendor/build vẫn có thể làm archive không tương thích.

Quy trình build nên tạo archive bằng đúng runtime image sẽ chạy ứng dụng. Khi nâng JDK, cần tạo lại archive và kiểm tra startup.

### 7.2. Classpath thay đổi

Nếu dependency được thêm, bỏ, đổi phiên bản hoặc thay thứ tự, điều kiện chia sẻ có thể thay đổi. JVM có thể từ chối archive, chỉ dùng được một phần hoặc nạp các class còn lại theo cách thông thường tùy tình huống.

Không nên dùng archive cũ sau khi thay đổi artifact mà không kiểm tra. Archive là artifact build có version và cần được quản lý cùng application image.

### 7.3. Custom class loader

AppCDS có thể hỗ trợ một số class loader ngoài application loader theo điều kiện cụ thể, nhưng không phải mọi custom loader đều tự động tương thích. Loader cần tuân thủ cơ chế chia sẻ và runtime phải nhận diện được điều kiện class loading phù hợp.

Framework/plugin dùng child-first loader, tải class từ network hoặc tạo bytecode động có thể hạn chế khả năng chia sẻ. Hãy kiểm tra log CDS và tài liệu của JDK cho class loader đang dùng.

## 8. Chọn chế độ CDS khi khởi động

Các tùy chọn thường gặp trong HotSpot:

| Flag | Ý nghĩa |
|---|---|
| -Xshare:auto | JVM tự dùng archive nếu có và tương thích; nếu không, có thể tiếp tục theo chế độ không chia sẻ |
| -Xshare:on | Yêu cầu dùng CDS; JVM báo lỗi nếu không thể bật theo điều kiện runtime |
| -Xshare:off | Tắt CDS |
| -XX:SharedArchiveFile=path | Chỉ định archive file trong cấu hình hỗ trợ |
| -XX:ArchiveClassesAtExit=path | Yêu cầu ghi dynamic archive khi ứng dụng kết thúc bình thường, trên JDK hỗ trợ |

Chế độ auto thường phù hợp khi archive là tối ưu hóa tùy chọn và ứng dụng vẫn có thể chạy nếu archive không dùng được.

Chế độ on phù hợp khi muốn phát hiện sớm việc archive không tương thích thay vì âm thầm chạy không có CDS. Dùng trong kiểm thử/release validation trước khi áp dụng.

## 9. Xác minh JVM có dùng CDS không

Không nên chỉ nhìn thấy file archive rồi kết luận JVM đã dùng nó. Cần xác minh từ runtime.

### 9.1. Bật unified logging cho CDS

Trên HotSpot hỗ trợ unified logging:

~~~bash
java -Xlog:cds=info -Xlog:class+path=info \
     -XX:SharedArchiveFile=app-cds.jsa \
     -jar app.jar
~~~

Log CDS có thể cho biết archive được mở, map, kiểm tra và sử dụng ra sao. Nội dung cụ thể phụ thuộc JDK. Nếu archive bị từ chối, log có thể cung cấp lý do hoặc manh mối tương thích.

Để điều tra sâu hơn, có thể tăng log level nếu tag hỗ trợ:

~~~bash
java -Xlog:cds=debug -XX:SharedArchiveFile=app-cds.jsa -jar app.jar
~~~

Không bật trace/debug logging lâu dài nếu không cần vì lượng log có thể lớn.

### 9.2. Kiểm tra flags và VM info

~~~bash
jcmd 18420 VM.version
jcmd 18420 VM.command_line
jcmd 18420 VM.flags -all
jcmd 18420 VM.info
~~~

Các lệnh giúp ghi lại JDK build, command line, flags và thông tin runtime. Không phải mọi phiên bản đều in cùng mức chi tiết về CDS trong VM.info.

### 9.3. So sánh class loading và startup markers

Kết hợp:

- Startup marker của process, main, readiness và first request.
- Class load logging hoặc JFR class-loading events.
- CDS log xác nhận archive có được map/dùng.
- Process memory và PSS/RSS.
- Nhiều lần benchmark cold start và warm start.

Chỉ so sánh khi workload, JDK, artifact và môi trường tương đương.

## 10. Lợi ích về startup time

CDS có thể giảm một phần công việc class loading và linking/metadata preparation cho những class được chia sẻ. Mức cải thiện phụ thuộc ứng dụng.

Các trường hợp có khả năng hưởng lợi:

- Ứng dụng có nhiều class nền tảng và dependency dùng lặp lại.
- Nhiều JVM process cùng dùng một bộ class.
- Service thường xuyên scale-out hoặc restart.
- Startup bị chi phối đáng kể bởi class loading.

Các trường hợp lợi ích có thể nhỏ:

- Startup chủ yếu chờ database hoặc remote service.
- Application initialization và static initializer chiếm phần lớn thời gian.
- Classpath thay đổi thường xuyên hoặc class loader không tương thích.
- Ứng dụng nhỏ, thời gian nạp class vốn không đáng kể.

CDS không bảo đảm một tỷ lệ tăng tốc cố định. Phải đo trên workload và JDK cụ thể.

## 11. Lợi ích về memory footprint

Khi nhiều JVM dùng cùng archive, các vùng có thể chia sẻ giúp giảm phần metadata bị nhân bản. Lợi ích thường rõ hơn khi có nhiều process cùng chạy trên một host và dùng cùng JDK/archive.

### 11.1. RSS, PSS và shared pages

RSS (Resident Set Size) là lượng memory resident được map vào process; cách tính có thể tính cả shared pages trong mỗi process. Nếu cộng RSS của nhiều JVM, shared pages có thể bị đếm lặp.

PSS (Proportional Set Size) phân bổ một phần shared page cho mỗi process theo số process chia sẻ. PSS thường hữu ích hơn khi ước lượng tổng memory cost của nhiều process cùng dùng archive.

Hãy dùng công cụ OS phù hợp như smaps/smaps_rollup trên Linux hoặc công cụ memory mapping tương đương để phân biệt shared/private pages. Không đánh giá CDS chỉ bằng heap used.

### 11.2. CDS không làm heap ứng dụng nhỏ đi một cách tự động

CDS chủ yếu tác động đến class metadata và các vùng archive liên quan. Heap object do ứng dụng tạo vẫn cần heap space; direct buffer, thread stack và native library memory vẫn cần ngân sách riêng.

Nếu ứng dụng có memory leak trong static map hoặc cache, CDS không sửa được đường reference giữ object.

## 12. Những thành phần không được CDS loại bỏ

CDS không tự loại bỏ:

- Application object allocation.
- Static initializer và class initialization side effect.
- Database connection, HTTP client hoặc TLS handshake.
- Component scan và dependency injection work không được archive hóa.
- Runtime-generated proxy/bytecode không có trong archive.
- JIT compilation của method nóng.
- GC work do heap allocation và live set.
- Native memory do JNI/FFM hoặc thư viện bên thứ ba.

Một số class được archive có thể giúp giảm chi phí nạp, nhưng các công việc cần dữ liệu runtime hoặc trạng thái riêng của process vẫn phải thực hiện.

## 13. Những nguyên nhân archive không được dùng hoặc lợi ích thấp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| JVM báo archive incompatible | Khác JDK build, base archive, OS/architecture hoặc flags | CDS log, VM.version, command line |
| Một số class không được chia sẻ | Classpath khác, loader không hỗ trợ hoặc class không đủ điều kiện | Class loading log, CDS log, class loader |
| Startup gần như không đổi | Bottleneck nằm ở I/O, framework initialization hoặc remote dependency | Startup markers, JFR, class load timeline |
| RSS vẫn cao | Heap, native memory, stacks, mappings hoặc page cache chiếm phần lớn | PSS/RSS, NMT, heap metrics, OS mappings |
| Archive không được tạo | Process không thoát bình thường, path không ghi được hoặc JDK không hỗ trợ flag | Exit status, file permission, JVM error/log |
| Archive dùng được ở local nhưng không ở container | Image/runtime khác, path/classpath khác hoặc quyền truy cập | Container JDK, command line, filesystem và CDS log |

Nếu dùng -Xshare:auto, JVM có thể tiếp tục chạy mà không dùng archive khi điều kiện không phù hợp. Điều này giúp compatibility nhưng có thể khiến lợi ích bị mất mà không làm ứng dụng fail. Trong pipeline kiểm thử, có thể dùng chế độ yêu cầu CDS để phát hiện vấn đề sớm.

## 14. CDS trong pipeline build và deploy

Archive cần được quản lý như một artifact phụ thuộc JDK và application build.

Một quy trình gợi ý:

1. Chọn đúng JDK vendor/version/build dùng trong runtime image.
2. Build application artifact và xác định classpath/module path cuối cùng.
3. Tạo class list hoặc dynamic archive bằng workload đại diện.
4. Lưu archive cùng version ứng dụng và runtime image tương thích.
5. Khởi động thử với chế độ xác nhận CDS được bật.
6. Kiểm tra log CDS, class loading và startup markers.
7. Benchmark startup, first request, steady state và memory footprint.
8. Khi nâng JDK hoặc thay dependency, tái tạo và kiểm tra archive.
9. Nếu archive không dùng được, có fallback có chủ đích hoặc fail build theo chính sách.

Không nên tạo archive một lần rồi dùng vô thời hạn qua nhiều lần nâng JDK/dependency. Archive phải được tái tạo và kiểm chứng như một phần của release.

### 14.1. Ví dụ Docker image

Giả sử build pipeline tạo archive trong cùng JDK runtime image:

~~~dockerfile
FROM eclipse-temurin:21-jdk AS cds-build
WORKDIR /app
COPY app.jar /app/app.jar
RUN java -XX:ArchiveClassesAtExit=/app/app-cds.jsa \
    -jar /app/app.jar

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=cds-build /app/app.jar /app/app.jar
COPY --from=cds-build /app/app-cds.jsa /app/app-cds.jsa
ENTRYPOINT ["java", "-XX:SharedArchiveFile=/app/app-cds.jsa", "-jar", "/app/app.jar"]
~~~

Đây là minh họa ý tưởng, không phải Dockerfile dùng nguyên trạng cho mọi ứng dụng. Lệnh build phải chạy startup path an toàn, có thể cần điều kiện để thoát bình thường, và base/dynamic archive phải tương thích với runtime image cuối. Không để build step gọi nhầm production dependency hoặc tạo side effect thật.

## 15. Đo lợi ích CDS một cách công bằng

Một benchmark tối thiểu nên đo:

| Chỉ số | Ý nghĩa |
|---|---|
| Process start đến readiness | Thời gian instance có thể nhận traffic |
| JVM/main startup | Phần thời gian trước và trong main |
| Class loading duration/count | Mức công việc class loading |
| First request latency | Chi phí lazy init/JIT/cold cache sau readiness |
| CPU time startup | Năng lực CPU tiêu thụ trong startup |
| RSS/PSS | Footprint process và phần memory sharing |
| Number of concurrent JVMs | Mức lợi ích chia sẻ khi nhiều process cùng chạy |

Thực hiện nhiều lần:

1. Baseline với CDS tắt hoặc cấu hình mặc định đã ghi nhận.
2. CDS base archive.
3. AppCDS static hoặc dynamic archive.
4. Cùng workload, CPU/memory limit và JDK.
5. So sánh median và phân vị cao của startup duration.
6. Kiểm tra first request và steady state để phát hiện chi phí bị chuyển chỗ.

Phân biệt cold filesystem cache và warm filesystem cache. Archive có thể đã nằm trong page cache ở lần chạy sau; nếu không kiểm soát điều kiện, có thể nhầm lợi ích page cache với lợi ích CDS.

## 16. Bảo mật và vận hành archive

CDS archive chứa dữ liệu class đã chuẩn bị. Nó thường không chứa secret runtime theo mục đích thiết kế, nhưng vẫn là artifact nội bộ và có thể tiết lộ thông tin về class/dependency của ứng dụng.

Áp dụng các nguyên tắc:

- Chỉ tạo archive từ artifact tin cậy.
- Lưu archive trong registry/artifact store có quyền truy cập phù hợp.
- Không dùng archive được tạo từ nguồn class không đáng tin.
- Đồng bộ version archive với JDK và application artifact.
- Không sửa archive bằng công cụ không được hỗ trợ.
- Kiểm tra quyền đọc và integrity khi phân phối.

Nếu dynamic archive được tạo từ một lần chạy production, cần cân nhắc tính đại diện và nguồn class được nạp. Build pipeline kiểm soát thường dễ tái lập và audit hơn.

## 17. Quy trình điều tra khi CDS không cải thiện startup

1. Xác nhận mục tiêu là startup, memory footprint hay cả hai.
2. Xác minh JVM có thực sự mở và dùng archive qua CDS logging.
3. Kiểm tra JDK build, archive version, classpath và class loader.
4. So sánh số class được chia sẻ và class phải nạp thông thường.
5. Dùng class load log/JFR xác định class loading có nằm trên critical path không.
6. Đối chiếu application startup markers để tìm I/O, dependency initialization và static initializer.
7. Đo RSS/PSS và shared/private mappings nếu mục tiêu là memory.
8. Chạy benchmark nhiều lần trong cùng container/host conditions.
9. Tái tạo archive sau thay đổi JDK hoặc dependency.
10. Giữ CDS chỉ khi lợi ích đo được đáp ứng mục tiêu vận hành.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| CDS chia sẻ toàn bộ heap giữa các JVM | CDS chủ yếu chia sẻ class data/metadata và một số archived objects đặc biệt; heap nghiệp vụ vẫn riêng |
| Archive nghĩa là class đã initialize | Archive chuẩn bị class data; initialization và static side effects vẫn theo từng process |
| Bật CDS làm mọi ứng dụng khởi động nhanh | Lợi ích phụ thuộc tỷ trọng class loading trong critical path |
| AppCDS tự chứa mọi class ứng dụng | Archive chỉ có class đủ điều kiện và được ghi nhận trong điều kiện tạo archive |
| Dynamic archive không cần tương thích JDK | Archive phụ thuộc runtime/build và điều kiện classpath/loader |
| Hai JVM dùng archive thì RSS tổng giảm đúng một nửa | RSS có thể đếm shared pages nhiều lần; cần xem PSS/shared mappings |
| CDS giải quyết heap leak | CDS không sửa object graph bị giữ bởi static reference, cache hoặc ThreadLocal |
| CDS loại bỏ JIT compilation | Method nóng vẫn có thể cần JIT compile trong runtime |
| Không thấy lợi ích nghĩa là CDS bị lỗi | Bottleneck có thể nằm ở I/O, framework, connection pool hoặc remote dependency |
| Archive tạo ở local luôn dùng được trong container | JDK, classpath, architecture, flags và filesystem có thể khác |

## 19. Tự kiểm tra kiến thức

1. CDS là gì và nó giải quyết hai chi phí chính nào?
2. Class metadata khác application object trên heap như thế nào?
3. Vì sao archive metadata không đồng nghĩa class đã được initialize?
4. Memory mapping giúp nhiều JVM chia sẻ physical pages ra sao?
5. RSS và PSS khác nhau thế nào khi đánh giá CDS?
6. CDS tích hợp sẵn khác AppCDS ở phạm vi class được chia sẻ như thế nào?
7. Phân biệt static archive và dynamic archive.
8. Dynamic AppCDS archive được tạo và dùng lại theo quy trình nào?
9. Vì sao class list cần workload đại diện?
10. Những điều kiện nào có thể khiến archive không tương thích?
11. Dùng unified logging nào để xác minh CDS?
12. Vì sao CDS không loại bỏ application initialization, JIT và native memory?
13. Thiết kế pipeline tạo archive cùng JDK/runtime image như thế nào?
14. Xây dựng benchmark phân biệt lợi ích startup và memory sharing.

## 20. Ghi nhớ

Class Data Sharing lưu class data đã chuẩn bị trong archive để JVM có thể map và dùng lại, giảm một phần chi phí class loading và chia sẻ một số memory pages giữa các process. AppCDS mở rộng phạm vi tới class ứng dụng; static và dynamic archive có quy trình tạo khác nhau. Archive phụ thuộc JDK build, classpath/module path, class loader và môi trường runtime, nên cần tạo lại khi nâng JDK hoặc thay dependency. CDS không chia sẻ toàn bộ heap, không làm static initializer biến mất, không loại bỏ JIT hoặc application initialization. Xác minh archive bằng CDS logging, đối chiếu class loading và startup markers, rồi đo startup, first request, RSS/PSS trong điều kiện tương đương trước khi quyết định đưa archive vào pipeline deploy.
