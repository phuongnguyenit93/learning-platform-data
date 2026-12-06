# AppCDS, lưu trữ lớp và điều kiện tương thích của archive

## 1. AppCDS là gì?

Application Class-Data Sharing (AppCDS) mở rộng Class Data Sharing (CDS) để JVM có thể lưu trữ và tái sử dụng dữ liệu đã chuẩn bị của các lớp ứng dụng và dependency, bên cạnh các lớp nền tảng của JDK.

Khi khởi động, JVM thường phải tìm class file, đọc bytecode, kiểm tra cấu trúc, chuẩn bị metadata và tạo các cấu trúc runtime để lớp có thể được sử dụng. Nếu nhiều process Java chạy cùng ứng dụng, chúng thường lặp lại một phần công việc này.

AppCDS cho phép tạo một archive từ các lớp đủ điều kiện. Khi process khác khởi động với archive tương thích, JVM có thể map dữ liệu lớp đã chuẩn bị vào không gian địa chỉ và dùng lại các trang bộ nhớ có thể chia sẻ.

AppCDS hướng đến hai lợi ích:

- Giảm một phần chi phí class loading và preparation trong startup.
- Giảm phần metadata bị nhân bản khi nhiều JVM cùng dùng một archive trên cùng host.

AppCDS đặc biệt hữu ích với service có nhiều replica, ứng dụng thường xuyên restart/scale-out hoặc workload mà class loading chiếm tỷ trọng đáng kể trong startup.

AppCDS không lưu snapshot toàn bộ trạng thái ứng dụng. Các object nghiệp vụ, connection, cache mutable, secret và static initialization có side effect vẫn cần được tạo hoặc thực hiện theo vòng đời của từng process.

## 2. AppCDS lưu những gì?

Khi một class được nạp, JVM cần các thông tin như:

- Tên lớp, superclass, interface và access flags.
- Field, method, descriptor và runtime constant pool.
- Metadata phục vụ verification, linking và method dispatch.
- Thông tin annotation, generic signature và các cấu trúc liên quan.
- Một số cấu trúc runtime do VM tạo ra để biểu diễn class.

Trong HotSpot, phần lớn class metadata được quản lý trong Metaspace. AppCDS có thể lưu một biểu diễn đã chuẩn bị của những class đủ điều kiện trong archive để JVM dùng lại.

### 2.1. Archive không phải heap dump

| Thành phần | Ví dụ | Có được chia sẻ qua AppCDS? |
|---|---|---|
| Class metadata | Method, field, constant pool, class structure | Đây là mục tiêu chính |
| Application object | Order, Customer, request DTO | Không tự động được chia sẻ |
| Mutable static state | Map, counter, singleton thay đổi theo process | Không trở thành trạng thái mutable dùng chung |
| Runtime configuration | Environment variable, secret, endpoint | Vẫn được đọc theo từng process |
| Một số archived heap object | Một số object đặc biệt được JDK hỗ trợ archive | Có giới hạn và phụ thuộc phiên bản/cấu hình |

Một số HotSpot build hỗ trợ archived Java heap objects cho một số dữ liệu đặc biệt. Điều đó không có nghĩa AppCDS chia sẻ mọi object trên Java heap. Khi phân tích memory footprint, vẫn phải đo heap, Metaspace, direct buffer, native memory và shared archive riêng.

### 2.2. Class được archive không có nghĩa đã được initialize

Archive có thể giúp JVM tái sử dụng class data, nhưng trạng thái khởi tạo class vẫn tuân theo quy tắc JVM trong từng process.

Ví dụ:

~~~java
public final class TenantRegistry {
    static final Map<String, Tenant> TENANTS = loadTenants();

    private static Map<String, Tenant> loadTenants() {
        // Đọc cấu hình hoặc dữ liệu runtime của instance hiện tại.
        return new ConcurrentHashMap<>();
    }
}
~~~

AppCDS không lưu kết quả gọi loadTenants() để chia sẻ một map mutable giữa nhiều JVM. Static initializer vẫn được thực thi theo quy tắc initialization của process.

## 3. Static archive và dynamic archive

AppCDS thường được triển khai qua hai cách tạo archive:

| Loại archive | Cách tạo | Khi phù hợp |
|---|---|---|
| Static AppCDS archive | Ghi class list, sau đó chạy chế độ dump để tạo archive | Muốn quy trình build có bước tạo archive rõ ràng, tái lập |
| Dynamic CDS archive | Chạy ứng dụng với tùy chọn lưu các class đủ điều kiện khi process kết thúc bình thường | Muốn thu class từ một lần chạy đại diện mà không tự xây dựng class list |

Dynamic archive thường được tạo trên một base archive của JDK. Chi tiết kết hợp base archive và dynamic archive phụ thuộc JDK. Hãy dùng cú pháp của đúng runtime và lưu thông tin base archive cùng artifact.

## 4. Tạo static AppCDS archive bằng class list

Quy trình phổ biến gồm ba bước. Các lệnh dưới đây minh họa HotSpot trên môi trường hỗ trợ các tùy chọn tương ứng.

### Bước 1: chạy ứng dụng và ghi danh sách class

~~~bash
java -Xshare:off -XX:DumpLoadedClassList=app.classlist -cp app.jar com.example.Main
~~~

JVM chạy ứng dụng và ghi tên các class đã được nạp vào file app.classlist. Nên chạy một startup path đại diện, bao gồm các thành phần mà ứng dụng thường dùng.

### Bước 2: tạo archive từ class list

~~~bash
java -Xshare:dump -XX:SharedClassListFile=app.classlist -XX:SharedArchiveFile=app-cds.jsa -cp app.jar
~~~

JVM đọc class list và tạo archive. Classpath, JDK và các điều kiện tạo archive cần phù hợp với môi trường chạy sau này.

### Bước 3: khởi động ứng dụng với archive

~~~bash
java -Xshare:on -XX:SharedArchiveFile=app-cds.jsa -cp app.jar com.example.Main
~~~

Chế độ on yêu cầu JVM dùng CDS. Nếu archive không thể được sử dụng theo điều kiện runtime, quá trình khởi động có thể thất bại. Đây là chế độ hữu ích trong kiểm thử để phát hiện archive không tương thích.

Các tùy chọn, cách kết hợp base archive và classpath có thể khác theo JDK/vendor. Trước khi đưa lệnh vào pipeline, xác nhận cú pháp bằng tài liệu hoặc help/flags của đúng Java executable.

### 4.1. Class list phản ánh workload đã chạy

Class list chỉ ghi nhận các lớp đã được nạp trong lần training. Nếu lần chạy không đi qua một tính năng, class chỉ được dùng bởi tính năng đó có thể không xuất hiện.

Điều này không nhất thiết làm ứng dụng lỗi. Nếu class vẫn có trên classpath/module path, JVM có thể nạp nó theo đường thông thường khi cần. Tuy nhiên, class đó không nhận được lợi ích chia sẻ từ archive.

Vì vậy, class list cần được tạo bằng workload đại diện:

- Khởi tạo các module quan trọng.
- Đi qua các đường startup thường dùng.
- Nạp các provider hoặc plugin dự kiến sử dụng.
- Tránh chạy các tác vụ có side effect production không cần thiết.

Không cần cố nạp mọi class có thể tồn tại trong hệ thống nếu chúng hiếm khi được sử dụng và làm archive phức tạp hơn.

## 5. Tạo dynamic archive

Trên các JDK hỗ trợ dynamic CDS archive, có thể yêu cầu JVM lưu các class đủ điều kiện khi ứng dụng kết thúc bình thường:

~~~bash
java -XX:ArchiveClassesAtExit=app-dynamic.jsa -jar app.jar
~~~

Chạy ứng dụng qua startup path đại diện, chờ các class cần thiết được nạp, sau đó kết thúc process bình thường để JVM tạo archive.

Lần chạy tiếp theo có thể dùng archive:

~~~bash
java -XX:SharedArchiveFile=app-dynamic.jsa -jar app.jar
~~~

Dynamic archive được giới thiệu trong dòng JDK hỗ trợ JEP 350. Tùy chọn và cách tham chiếu base archive phụ thuộc phiên bản. Khi dùng archive tùy chỉnh của JDK làm base, cần cấu hình đúng thứ tự/path separator theo hệ điều hành và hướng dẫn của runtime.

### 5.1. Dynamic archive cần process kết thúc đúng cách

ArchiveClassesAtExit yêu cầu JVM có cơ hội thực hiện thao tác ghi archive khi thoát. Nếu process bị SIGKILL, OOM killer, container runtime kill hoặc crash native, archive có thể không được tạo.

Vì vậy, dynamic archive nên được tạo trong build/training environment có lifecycle kiểm soát, không dựa vào việc một production instance bất kỳ sẽ kết thúc bình thường.

### 5.2. Base archive và dynamic archive

Một dynamic archive thường phụ thuộc vào base archive mà nó được tạo cùng. Khi triển khai, phải bảo đảm runtime sử dụng đúng base archive tương ứng.

Không nên chỉ sao chép dynamic archive sang một JDK image khác rồi giả định archive sẽ hoạt động. Ghi lại:

- JDK vendor/version/build.
- Base archive được sử dụng.
- Application artifact và dependency versions.
- Classpath/module path.
- Flags và cách tạo archive.

## 6. Điều kiện để class được chia sẻ

Không phải mọi class đều có thể đưa vào archive. JVM cần bảo đảm class được nạp trong điều kiện tương thích và dữ liệu đã chuẩn bị có thể sử dụng an toàn.

Những yếu tố quan trọng:

1. Class đã được nạp trong quá trình tạo class list hoặc dynamic archive.
2. Class đến từ nguồn và class loader phù hợp với cơ chế sharing của JDK.
3. Classpath/module path và nội dung dependency phù hợp khi sử dụng archive.
4. Archive tương thích với JDK, base archive và môi trường runtime.
5. Class không phụ thuộc vào điều kiện runtime khiến việc chia sẻ không hợp lệ.

Một số class được tạo động, proxy runtime hoặc class từ custom loader có thể không đủ điều kiện. Không nên giả định mọi class do framework nạp đều được archive.

### 6.1. Application class loader

AppCDS hỗ trợ chia sẻ các class ứng dụng được nạp bởi application class loader trong những điều kiện được JDK hỗ trợ.

Các class từ JAR trên classpath là ứng viên phổ biến. Tuy nhiên, việc archive thành công còn phụ thuộc classpath, thứ tự entry, nội dung archive và runtime.

### 6.2. Custom class loader

Framework/plugin có thể tạo custom class loader với chính sách parent-first hoặc child-first, tải bytecode từ nguồn động hoặc tạo class trong runtime.

Một số custom loader có thể được hỗ trợ theo cơ chế và điều kiện cụ thể của AppCDS, nhưng không phải mọi custom loader đều tự động tương thích. Hãy kiểm tra tài liệu JDK về custom loader sharing và CDS logs.

Các yếu tố cần rà soát:

- Loại class loader và cách định nghĩa class.
- Class có nguồn bytecode ổn định hay được generate theo runtime.
- Loader có được tạo khác nhau giữa training và production không.
- Plugin có version hoặc classpath riêng không.
- Class có bị nạp từ network hoặc nguồn thay đổi giữa các lần chạy không.

Nếu loader không đủ điều kiện, JVM vẫn có thể nạp class thông thường; lợi ích AppCDS cho nhóm class đó sẽ không có.

### 6.3. Class được generate lúc chạy

Proxy, lambda implementation, bytecode enhancement hoặc class được sinh bởi framework có thể phụ thuộc vào runtime state. Không phải tất cả các class này đều có thể archive hoặc tái sử dụng giữa các lần chạy.

Hãy phân biệt:

- Class file ổn định có trong artifact.
- Class được sinh từ annotation processing ở build time.
- Class được sinh động trong startup.
- Class được sinh theo request hoặc dữ liệu runtime.

AppCDS thường dễ áp dụng hơn với nhóm class ổn định trong artifact.

## 7. Điều kiện tương thích của archive

Archive phải được tạo và sử dụng trong một runtime context tương thích. Những điều kiện cần quản lý gồm:

| Yếu tố | Vì sao quan trọng |
|---|---|
| JDK vendor và build | Cấu trúc archive phụ thuộc implementation và runtime build |
| JDK update/version | Metadata layout hoặc archive format có thể thay đổi |
| Base CDS archive | Dynamic archive có thể phụ thuộc base archive cụ thể |
| OS và CPU architecture | Archive có thể chứa dữ liệu phụ thuộc nền tảng |
| Classpath và thứ tự entry | Ảnh hưởng nguồn class và điều kiện xác định class |
| Module path | Ảnh hưởng module resolution và class loading |
| Class loader | Class identity bao gồm defining loader |
| JVM flags | Một số flags làm thay đổi điều kiện layout hoặc sharing |
| Agent/instrumentation | Có thể thay đổi class loading, bytecode hoặc điều kiện archive |

### 7.1. JDK vendor/build phải được kiểm soát

Archive được tạo bằng một JDK build có thể không dùng được với build khác. Cùng major version không đồng nghĩa archive luôn tương thích.

Ví dụ, archive được tạo bằng một bản JDK 21 vendor A không nên được giả định có thể dùng nguyên trạng với JDK 21 vendor B hoặc một build khác. Khi nâng JDK, đổi vendor hoặc thay runtime image, hãy tạo lại archive và kiểm tra.

### 7.2. Classpath cần khớp

Với AppCDS, classpath khi tạo archive và classpath khi chạy phải đáp ứng quy tắc tương thích của JDK. Thứ tự entry, đường dẫn, nội dung JAR và dependency version có thể ảnh hưởng việc sử dụng class archive.

Các thay đổi dễ làm archive mất hiệu lực hoặc giảm hiệu quả:

- Thêm hoặc bỏ JAR.
- Đổi version dependency.
- Đổi thứ tự classpath entry.
- Thay JAR nhưng giữ nguyên tên file.
- Đổi đường dẫn hoặc cách đóng gói artifact.
- Thay nested JAR loader hoặc launcher.

Không nên dùng một archive cũ sau khi thay dependency mà không xác minh bằng log. Trong pipeline, archive nên được version cùng application artifact.

### 7.3. Module path và module configuration

Ứng dụng dùng module path cần tạo và sử dụng archive với cấu hình module phù hợp. Module resolution, module path và runtime image phải được giữ nhất quán.

Nếu đổi module, thêm module hoặc thay runtime image bằng jlink, hãy tái tạo archive trong chính runtime image sẽ triển khai.

### 7.4. Agent và instrumentation

Java agent có thể instrument class khi load hoặc transform bytecode. Điều này có thể ảnh hưởng class sharing hoặc làm class không còn khớp với archive.

Khi dùng APM agent, coverage agent, profiler agent hoặc framework instrumentation:

- Kiểm tra thứ tự khởi động agent.
- Xác minh CDS log khi agent bật.
- So sánh startup có/không agent.
- Kiểm tra hướng dẫn tương thích của agent và JDK.
- Không giả định archive tạo khi không có agent sẽ cho kết quả giống khi chạy production với agent.

## 8. Chọn chế độ sử dụng archive

HotSpot có các tùy chọn thường gặp:

| Tùy chọn | Ý nghĩa |
|---|---|
| -Xshare:auto | Tự dùng archive nếu có và tương thích; có thể tiếp tục mà không dùng archive nếu không phù hợp |
| -Xshare:on | Yêu cầu bật sharing; hữu ích để phát hiện lỗi tương thích trong kiểm thử |
| -Xshare:off | Tắt class data sharing |
| -XX:SharedArchiveFile=path | Chỉ định archive file theo cú pháp của JDK |
| -XX:ArchiveClassesAtExit=path | Tạo dynamic archive khi JVM kết thúc bình thường, trên JDK hỗ trợ |
| -XX:DumpLoadedClassList=path | Ghi danh sách class đã nạp |
| -XX:SharedClassListFile=path | Dùng class list trong quá trình dump archive |

Trong development/CI, dùng chế độ on có thể làm lỗi archive lộ rõ. Trong môi trường mà CDS chỉ là tối ưu hóa tùy chọn, auto có thể phù hợp hơn nếu fallback không dùng archive được chấp nhận.

Nếu yêu cầu hiệu năng phụ thuộc vào AppCDS, không nên âm thầm chấp nhận fallback. Hãy kiểm tra log và đặt tiêu chí release để xác nhận archive đã được sử dụng.

## 9. Xác minh archive có được dùng

Có file archive trên filesystem chưa đủ chứng minh JVM đã map và dùng archive.

### 9.1. Unified logging

Trên HotSpot hỗ trợ unified logging:

~~~bash
java -Xlog:cds=info,class+path=info -XX:SharedArchiveFile=app-cds.jsa -cp app.jar com.example.Main
~~~

Log có thể cho biết archive được mở, kiểm tra, map và sử dụng như thế nào. Khi cần chẩn đoán sâu hơn:

~~~bash
java -Xlog:cds=debug -XX:SharedArchiveFile=app-cds.jsa -cp app.jar com.example.Main
~~~

Tên tag và chi tiết log phụ thuộc JDK. Không bật debug/trace lâu dài nếu lượng log ảnh hưởng startup hoặc gây quá nhiều dữ liệu.

### 9.2. Class loading log

~~~bash
java -Xlog:class+load=info:file=class-load.log:time,uptime,level,tags -XX:SharedArchiveFile=app-cds.jsa -cp app.jar com.example.Main
~~~

Class loading log giúp đối chiếu lớp nào được nạp từ archive hoặc theo đường thông thường theo thông tin mà JDK cung cấp.

### 9.3. Kiểm tra runtime và command line

~~~bash
jcmd 18420 VM.version
jcmd 18420 VM.command_line
jcmd 18420 VM.flags -all
jcmd 18420 VM.info
~~~

Lưu lại JDK build, flags và command line của process đích. Nội dung VM.info có thể khác giữa phiên bản và vendor; CDS log vẫn là bằng chứng trực tiếp hơn về archive loading.

## 10. Quản lý archive trong build và deployment

AppCDS archive nên được coi là artifact build gắn với:

- JDK runtime image.
- Application JAR hoặc image digest.
- Dependency versions.
- Classpath/module path.
- Flags và quy trình tạo archive.

Một pipeline gợi ý:

1. Chọn JDK runtime image cuối cùng.
2. Build ứng dụng và khóa dependency versions.
3. Chạy training workload đại diện hoặc static class-list workflow.
4. Tạo archive trong cùng môi trường JDK/OS/architecture phù hợp.
5. Chạy smoke test với archive ở chế độ yêu cầu sharing.
6. Xác nhận CDS logs cho thấy archive được dùng.
7. Benchmark startup và memory footprint.
8. Đóng gói archive cùng application artifact.
9. Khi JDK hoặc dependency thay đổi, tái tạo archive.
10. Có fallback rõ ràng nếu archive không dùng được.

### 10.1. Ví dụ Docker multi-stage

Ví dụ dưới đây minh họa tạo dynamic archive trong build stage:

~~~dockerfile
FROM eclipse-temurin:21-jdk AS archive-build
WORKDIR /app
COPY app.jar /app/app.jar

# Chạy training path đã được thiết kế để kết thúc bình thường.
RUN java -XX:ArchiveClassesAtExit=/app/app-cds.jsa -jar /app/app.jar

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=archive-build /app/app.jar /app/app.jar
COPY --from=archive-build /app/app-cds.jsa /app/app-cds.jsa
ENTRYPOINT ["java", "-Xshare:auto", "-XX:SharedArchiveFile=/app/app-cds.jsa", "-jar", "/app/app.jar"]
~~~

Đây là cấu trúc minh họa, không phải Dockerfile có thể dùng nguyên trạng cho mọi service. Build step cần một chế độ training an toàn và kết thúc bình thường; nếu ứng dụng chạy server vô hạn, cần entry point hoặc profile phù hợp để training rồi thoát. Archive phải tương thích với JDK runtime image cuối.

Không để bước training gọi nhầm production database, gửi email thật hoặc tạo dữ liệu nghiệp vụ. Dùng dependency giả lập hoặc môi trường build cô lập khi cần.

### 10.2. Cache layer và archive

Nếu archive được tạo trong Docker build, nên đặt các bước copy dependency và application artifact hợp lý để tận dụng build cache. Tuy nhiên, khi classpath hoặc JDK thay đổi, archive phải được tạo lại.

Không giữ archive cũ chỉ để tăng cache hit nếu dependency đã thay đổi. Tính đúng đắn và tương thích runtime quan trọng hơn việc tái sử dụng archive không còn phù hợp.

## 11. Đo hiệu quả AppCDS

Đánh giá AppCDS bằng cả startup và memory footprint. Một số chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| Process start đến readiness | Thời gian instance sẵn sàng nhận traffic |
| Class loading duration | Phần thời gian dành cho class loading |
| Số class được archive | Mức độ workload training bao phủ |
| CDS hit/share information | Archive thực sự được sử dụng đến đâu theo log/runtime |
| RSS | Bộ nhớ resident của từng process; shared pages có thể bị tính lặp |
| PSS | Phân bổ proportional của shared pages giữa process |
| Private dirty memory | Phần memory riêng có thể thay đổi |
| First-request latency | Phát hiện chi phí lazy initialization bị chuyển sang request đầu |

### 11.1. RSS và PSS

RSS tính các trang resident được map vào process, bao gồm cả một số trang shared. Khi cộng RSS của nhiều JVM, shared archive pages có thể bị đếm nhiều lần.

PSS phân bổ một phần của shared page cho từng process theo số process chia sẻ. Trên Linux, có thể xem smaps hoặc smaps_rollup để phân tích shared/private memory.

Không nên kết luận AppCDS không có lợi chỉ vì RSS của từng JVM không giảm rõ. Hãy xem PSS, shared clean pages và tổng memory của nhóm process.

### 11.2. Benchmark có kiểm soát

So sánh các cấu hình:

1. CDS mặc định của JDK.
2. AppCDS static archive.
3. AppCDS dynamic archive.
4. Có/không có agent nếu production dùng agent.

Giữ giống nhau:

- JDK vendor/build.
- Application artifact và dependency.
- CPU/memory limits.
- Classpath/module path.
- Environment và startup profile.
- Cold/warm filesystem cache conditions.

Chạy nhiều lần và so sánh median cùng p95/p99 startup. Đồng thời đo first request và steady state để tránh chỉ chuyển chi phí từ startup sang runtime.

## 12. Vì sao archive có thể bị từ chối?

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Archive incompatible | Khác JDK build, architecture hoặc base archive | VM.version, CDS log, runtime image |
| Classpath mismatch | Thêm/bỏ/đổi thứ tự JAR hoặc thay nội dung dependency | Command line, classpath và build manifest |
| Một số class không được shared | Class không đủ điều kiện, chưa được training hoặc custom loader không hỗ trợ | CDS log, class loading log, loader behavior |
| Dynamic archive không được tạo | Process không thoát bình thường, không có quyền ghi hoặc hết dung lượng | Exit status, filesystem permissions, JVM log |
| Local dùng được nhưng container không dùng | JDK image khác, path sai, file không đọc được hoặc architecture khác | Container image, archive path, UID/GID, CDS log |
| AppCDS không cải thiện startup | Bottleneck là I/O, framework initialization, remote dependency hoặc JIT | Startup markers, JFR, class load timeline |
| RSS không giảm | Heap/native memory chiếm phần lớn hoặc shared pages bị tính lặp | PSS, smaps, NMT, heap/direct buffer metrics |

Với chế độ auto, JVM có thể fallback sang không dùng archive. Vì vậy, ứng dụng vẫn khởi động nhưng lợi ích tối ưu hóa biến mất. CI nên có bài kiểm tra riêng để xác nhận archive được sử dụng khi đó là yêu cầu release.

## 13. Bảo mật và vòng đời archive

Archive chứa dữ liệu class đã chuẩn bị và thông tin cấu trúc ứng dụng. Nó không được xem là secret store, nhưng vẫn là artifact nội bộ có thể tiết lộ class/dependency và kiến trúc ứng dụng.

Thực hành tốt:

- Chỉ tạo archive từ artifact và class loader đáng tin cậy.
- Phân phối archive qua artifact registry có kiểm soát quyền.
- Đồng bộ version archive với JDK và application build.
- Kiểm tra integrity và quyền đọc trong container.
- Không sửa file archive bằng công cụ không được hỗ trợ.
- Không chia sẻ archive giữa môi trường có JDK hoặc dependency khác nhau khi chưa xác minh.
- Xóa archive cũ theo chính sách artifact retention.

## 14. Quy trình điều tra AppCDS không hoạt động như kỳ vọng

1. Xác minh đúng process, JDK vendor/version/build và command line.
2. Xác nhận file archive tồn tại, có quyền đọc và đúng đường dẫn.
3. Bật CDS logging để xem archive được mở, map hay bị từ chối.
4. So sánh JDK/base archive của lúc tạo và lúc sử dụng.
5. Kiểm tra classpath/module path, thứ tự JAR và dependency checksum.
6. Kiểm tra agent, custom class loader và class generate động.
7. Xác nhận class training có được nạp trong workload đại diện.
8. Dùng class load log/JFR để xem phần class loading còn lại.
9. Đo PSS/shared pages nếu mục tiêu là memory footprint.
10. Tạo lại archive trong runtime image cuối và chạy smoke test.
11. Benchmark nhiều lần với cùng container limits.
12. Chỉ giữ cấu hình AppCDS khi có lợi ích đo được và fallback rõ ràng.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| AppCDS lưu toàn bộ heap của ứng dụng | AppCDS chủ yếu archive class data; object nghiệp vụ vẫn thuộc runtime state riêng |
| Class được archive đã chạy static initializer | Initialization vẫn xảy ra theo quy tắc từng process |
| Mọi class ứng dụng đều được archive | Chỉ class đủ điều kiện và được ghi nhận trong điều kiện tạo archive |
| Class list chứa mọi class có thể dùng | Nó chỉ phản ánh các class đã nạp trong lần training |
| Archive tạo trên một JDK dùng được với mọi JDK cùng major | Archive phụ thuộc vendor/build, base archive và môi trường |
| Chỉ cần giữ tên JAR giống nhau là classpath tương thích | Nội dung, thứ tự và đường dẫn dependency cũng có thể ảnh hưởng |
| Custom class loader luôn được AppCDS hỗ trợ | Cần thỏa điều kiện loader/runtime cụ thể |
| Dynamic archive vẫn được ghi khi process bị SIGKILL | JVM cần cơ hội chạy thao tác archive khi thoát bình thường |
| -Xshare:auto chứng minh archive đã dùng | Auto có thể fallback; cần kiểm tra CDS log |
| RSS không giảm nghĩa AppCDS không chia sẻ | Shared pages có thể bị tính vào RSS của từng process; xem PSS |
| AppCDS loại bỏ JIT và application initialization | JIT, object allocation, I/O và bootstrap nghiệp vụ vẫn xảy ra |

## 16. Tự kiểm tra kiến thức

1. AppCDS mở rộng CDS ở điểm nào?
2. Phân biệt class metadata và application heap object.
3. Vì sao archive class data không đồng nghĩa class đã initialize?
4. Static AppCDS archive và dynamic archive được tạo khác nhau thế nào?
5. Class list phản ánh điều gì và có giới hạn nào?
6. Vì sao dynamic archive cần process kết thúc bình thường?
7. Những điều kiện nào quyết định class có đủ điều kiện chia sẻ?
8. Classpath, module path và class loader ảnh hưởng tương thích archive ra sao?
9. Vì sao cần tạo lại archive khi nâng JDK hoặc thay dependency?
10. -Xshare:auto khác -Xshare:on trong kiểm thử tương thích như thế nào?
11. Dùng CDS logging để xác minh archive ra sao?
12. Vì sao RSS và PSS cho kết quả khác khi nhiều JVM dùng chung archive?
13. Thiết kế pipeline tạo AppCDS archive an toàn trong Docker như thế nào?
14. Xây dựng benchmark để chứng minh lợi ích startup và memory footprint.

## 17. Ghi nhớ

AppCDS mở rộng CDS để lưu và tái sử dụng class data của ứng dụng/dependency đủ điều kiện. Archive có thể được tạo theo static class-list workflow hoặc dynamic archive từ một lần chạy đại diện. Việc chia sẻ phụ thuộc JDK build, base archive, classpath/module path, class loader, agent và môi trường triển khai. Class list không bao phủ các class chưa được nạp; dynamic archive cần JVM kết thúc bình thường. Archive không chia sẻ toàn bộ heap và không thay thế class initialization, JIT hay application bootstrap. Hãy quản lý archive cùng JDK và application artifact, xác minh bằng CDS logs, kiểm tra tương thích trong CI, đo startup cùng RSS/PSS và tái tạo archive sau mỗi thay đổi runtime/dependency quan trọng.
