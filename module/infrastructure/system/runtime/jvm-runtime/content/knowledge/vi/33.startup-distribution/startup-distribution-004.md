# Đánh đổi giữa kích thước runtime, chi phí khởi động và hiệu năng ổn định

## 1. Vì sao ba mục tiêu này thường xung đột?

Khi đóng gói và vận hành một ứng dụng Java, nhóm phát triển thường muốn runtime image nhỏ, instance khởi động nhanh và ứng dụng đạt throughput/latency tốt khi chạy lâu dài. Ba mục tiêu này liên quan nhau nhưng không đồng nghĩa.

- **Kích thước runtime/distribution:** dung lượng JDK runtime, application artifact, dependency và container image cần phân phối.
- **Chi phí khởi động:** thời gian và tài nguyên từ lúc process được tạo đến khi ứng dụng sẵn sàng; cần tách riêng image pull, JVM startup, application initialization và request đầu tiên.
- **Hiệu năng ổn định (steady-state):** throughput, latency, CPU và memory sau khi workload đã chạy đủ lâu để class loading, cache và JIT warm-up tiến tới trạng thái ổn định.

Một runtime image nhỏ có thể giảm thời gian tải image nhưng không nhất thiết làm Java code chạy nhanh hơn. Cấu hình giúp JVM khởi động nhanh có thể giảm mức tối ưu hóa JIT hoặc chuyển chi phí sang request đầu tiên. Native executable có thể khởi động nhanh nhưng đòi hỏi cấu hình build và reflection/resource phức tạp hơn, đồng thời hiệu năng dài hạn phụ thuộc workload.

Không có một cách đóng gói tốt nhất cho mọi ứng dụng. Cần xác định mục tiêu quan trọng nhất, đo các chỉ số riêng và lựa chọn đánh đổi có chủ đích.

## 2. Phân biệt các lớp chi phí

Trước khi so sánh giải pháp, hãy chia tổng thời gian thành các khoảng:

| Chỉ số | Bắt đầu/kết thúc | Điều gì được đo? |
|---|---|---|
| Image distribution | Bắt đầu pull đến image sẵn sàng | Registry, network, layer và cache |
| Process startup | OS tạo process đến khi process chạy | Launcher, runtime loader và môi trường |
| JVM startup | JVM bắt đầu đến khi vào application entry point | VM initialization, class loading ban đầu |
| Application readiness | Main/entry point đến readiness | Framework, cấu hình, pool, cache và dependency |
| First-request latency | Request đầu tiên đến khi trả kết quả | Lazy initialization, JIT, cache miss và cold path |
| Steady-state performance | Sau warm-up dưới tải ổn định | Throughput, latency, CPU và memory dài hạn |

Không nên gộp tất cả thành một con số “startup time”. Ví dụ, image nhỏ có thể giúp pull nhanh hơn nhưng nếu ứng dụng chờ database 8 giây thì process-to-ready vẫn gần như không đổi.

### 2.1. Wall-clock, CPU time và critical path

Wall-clock duration là thời gian thực tế trôi qua. CPU time là tổng thời gian CPU được sử dụng. Một ứng dụng có thể khởi động chậm vì chờ I/O dù CPU utilization thấp; ngược lại, nhiều class verification hoặc JIT compilation có thể tiêu thụ CPU cao.

Critical path là chuỗi hoạt động mà nếu chậm thì readiness bị chậm. Hãy ưu tiên tìm critical path thay vì chỉ tối ưu hoạt động có tổng CPU time lớn nhưng không chặn readiness.

## 3. Runtime đầy đủ của JDK

### 3.1. Dùng runtime image đầy đủ

Một lựa chọn đơn giản là đóng gói ứng dụng với JDK/JRE runtime image đầy đủ của vendor. Runtime này có sẵn nhiều module và công cụ chuẩn, giúp giảm rủi ro thiếu module khi ứng dụng dùng reflection, ServiceLoader hoặc dependency động.

Ưu điểm:

- Tương thích rộng với ứng dụng Java thông thường.
- Dễ chẩn đoán vì có nhiều công cụ như `jcmd`, `jstack`, `jmap` hoặc các tiện ích JDK tương ứng.
- Ít công sức xác định module tối thiểu.
- Phù hợp môi trường cần attach diagnostics hoặc chạy nhiều loại workload.

Đánh đổi:

- Runtime image lớn hơn so với runtime tùy biến.
- Image pull và lưu trữ có thể tốn nhiều dung lượng hơn.
- Nhiều module không dùng vẫn nằm trong distribution.

JDK đầy đủ không nhất thiết làm ứng dụng chậm hơn khi chạy. Kích thước distribution và tốc độ thực thi bytecode là hai thuộc tính khác nhau.

### 3.2. Dùng JDK hay runtime image?

JDK thường bao gồm compiler và công cụ phát triển. Runtime image tạo bằng `jlink` có thể chỉ chứa các module cần thiết để chạy ứng dụng. Trong các JDK hiện đại, không nên dựa vào khái niệm JRE cài sẵn theo cách đóng gói cũ; runtime image có thể được tạo riêng cho ứng dụng.

Nếu production cần `jcmd` hoặc công cụ chẩn đoán khác, hãy xác định cách cung cấp chúng. Có thể dùng một diagnostics image hoặc công cụ attach tương thích thay vì giả định runtime image tối giản có đầy đủ tiện ích.

## 4. Tạo runtime image nhỏ bằng jlink

`jlink` kết hợp các module của JDK thành một runtime image tùy biến. Mục tiêu là chỉ đóng gói module cần thiết cho ứng dụng.

Ví dụ:

~~~bash
jlink --add-modules java.base,java.logging,java.sql \
      --strip-debug \
      --no-man-pages \
      --no-header-files \
      --compress=2 \
      --output runtime-image
~~~

Danh sách module trong ví dụ chỉ mang tính minh họa. Ứng dụng thực tế có thể cần `java.naming`, `java.management`, `java.instrument`, `jdk.crypto.ec` hoặc module khác tùy thư viện và cấu hình TLS, logging, management, JDBC.

### 4.1. Xác định module cần thiết

Có thể bắt đầu bằng `jdeps`:

~~~bash
jdeps --print-module-deps --ignore-missing-deps app.jar
~~~

Với ứng dụng modular, xem `module-info.java` và module path. Với ứng dụng classpath, `jdeps` phân tích static dependency có thể tìm được nhưng không luôn phát hiện mọi dependency được nạp động.

Các trường hợp dễ bị bỏ sót:

- Reflection theo tên class lấy từ cấu hình.
- `ServiceLoader` và provider chỉ được tìm lúc chạy.
- JDBC driver hoặc security provider được phát hiện qua service descriptor.
- JNI/FFM native library và module liên quan.
- Framework tạo proxy hoặc tải class động.
- Code path chỉ chạy trong production nhưng không có trong smoke test.

Hãy dùng `jdeps` làm điểm khởi đầu, sau đó chạy kiểm thử trên runtime image tối giản với các tính năng thật sự cần thiết.

### 4.2. Các tùy chọn jlink

| Tùy chọn | Tác dụng |
|---|---|
| `--add-modules` | Chọn root modules cần đưa vào image |
| `--bind-services` | Xem xét và liên kết service provider/module cần thiết theo service binding |
| `--strip-debug` | Bỏ thông tin debug không cần cho runtime thông thường |
| `--no-man-pages` | Không đóng gói man pages |
| `--no-header-files` | Không đóng gói header files |
| `--compress=2` | Nén tài nguyên trong runtime image theo mức hỗ trợ |
| `--output` | Thư mục runtime image được tạo |

`--bind-services` có thể làm tăng tập module được đưa vào để bảo đảm provider được liên kết. Hãy xem kết quả module list và kiểm thử behavior; không bật hoặc bỏ tùy chọn theo thói quen.

### 4.3. Runtime image nhỏ không đồng nghĩa RSS nhỏ theo cùng tỷ lệ

Loại bỏ module không dùng có thể giảm dung lượng image và một số tài nguyên runtime, nhưng không làm heap object, cache, thread stack hay direct buffer của ứng dụng giảm theo cùng tỷ lệ.

Phải đo riêng:

- Kích thước runtime image.
- Kích thước container image.
- Thời gian pull image.
- Process RSS/PSS.
- Heap và native memory.
- Startup/readiness.

## 5. Container image và cách phân phối

Kích thước container image phụ thuộc runtime, application artifact, dependency, OS base image, native library và layer cache.

### 5.1. Multi-stage build

Build stage có thể dùng JDK đầy đủ để compile, chạy `jdeps` và tạo runtime image. Final stage chỉ chứa runtime image cùng ứng dụng:

~~~dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY . .
RUN ./mvnw -q package
RUN jdeps --print-module-deps --ignore-missing-deps target/app.jar > modules.txt
RUN jlink --add-modules "$(cat modules.txt)" \
    --strip-debug --no-man-pages --no-header-files \
    --output /opt/runtime

FROM debian:bookworm-slim
WORKDIR /app
COPY --from=build /opt/runtime /opt/java
COPY --from=build /src/target/app.jar /app/app.jar
ENTRYPOINT ["/opt/java/bin/java", "-jar", "/app/app.jar"]
~~~

Đây là cấu trúc minh họa. Shell substitution và cú pháp command cần điều chỉnh theo build environment; module list do `jdeps` tạo phải được review và bổ sung dependency động. Cũng cần đưa native library cần thiết vào final image và chọn base OS tương thích.

### 5.2. Layer và cache

Đặt các bước ít thay đổi như base runtime và dependency trước các bước thường xuyên thay đổi như application classes để tăng khả năng tái sử dụng layer cache.

Tuy nhiên, cache không được làm runtime cũ hoặc archive không tương thích lọt vào image. Khi JDK, module list, native library hoặc dependency thay đổi, build phải tạo lại artifact phụ thuộc tương ứng.

### 5.3. Distroless và minimal base image

Base image tối giản có thể giảm dung lượng và bề mặt package hệ điều hành. Nhưng cần kiểm tra:

- Native library mà JVM và ứng dụng cần.
- CA certificates và TLS trust store.
- Timezone database nếu ứng dụng cần.
- Locale, font hoặc thư viện hệ thống.
- User/permission, temporary directory và signal handling.
- Công cụ quan sát/chẩn đoán có sẵn hay không.

Image nhỏ nhất không phải lúc nào cũng là image vận hành tốt nhất. Cần cân bằng footprint, khả năng chẩn đoán và tính tương thích.

## 6. CDS và AppCDS để giảm chi phí class loading

Class Data Sharing (CDS) và AppCDS cho phép JVM dùng archive chứa class data đã chuẩn bị. Khi nhiều process cùng dùng archive phù hợp, một số memory pages có thể được chia sẻ.

CDS/AppCDS có thể:

- Giảm một phần công việc nạp và chuẩn bị class.
- Giảm metadata bị nhân bản giữa các JVM trên cùng host.
- Hỗ trợ service thường xuyên scale-out hoặc restart.

CDS không:

- Loại bỏ static initialization có side effect.
- Tạo connection pool hoặc preload cache nghiệp vụ.
- Chia sẻ toàn bộ heap object.
- Loại bỏ JIT compilation của method nóng.
- Giải quyết I/O hoặc remote dependency chậm.

### 6.1. Dùng archive

Trên JDK hỗ trợ dynamic archive:

~~~bash
java -XX:ArchiveClassesAtExit=app-cds.jsa -jar app.jar
~~~

Sau khi chạy startup path đại diện và JVM kết thúc bình thường, lần chạy sau có thể dùng archive:

~~~bash
java -XX:SharedArchiveFile=app-cds.jsa -jar app.jar
~~~

Static archive có thể được tạo qua class list và `-Xshare:dump`. Cú pháp chi tiết phụ thuộc JDK. Archive cần tương thích với JDK build, base archive, classpath/module path, class loader và các điều kiện runtime.

### 6.2. Đo lợi ích thực tế

Kết hợp CDS log, class load log, startup markers và JFR để kiểm tra archive có được dùng và class loading có nằm trên critical path hay không.

Khi đánh giá memory, xem RSS/PSS và shared pages. Tổng RSS của nhiều process có thể đếm shared pages nhiều lần; PSS thường hữu ích hơn để phân bổ phần memory chia sẻ.

## 7. Chi phí JIT và warm-up

HotSpot thường bắt đầu thực thi method bằng interpreter và sử dụng tiered compilation để dần biên dịch các method nóng. Runtime thu thập profile như branch behavior, call frequency và type information để compiler tối ưu code.

### 7.1. Vì sao startup và steady-state khác nhau?

Trong giai đoạn đầu:

- Class có thể còn được nạp lazy.
- Framework có thể tạo proxy hoặc component lần đầu.
- Cache và connection pool có thể còn cold.
- Interpreter/C1 thực thi trước khi method nóng được tối ưu ở tier cao hơn.
- JIT compiler tiêu thụ CPU để biên dịch và tối ưu method.

Sau warm-up, một số method nóng có thể chạy nhanh hơn nhờ code đã được biên dịch tối ưu và profile đã ổn định.

Vì vậy, benchmark chỉ chạy vài giây có thể đo chủ yếu startup/warm-up thay vì steady-state. Ngược lại, benchmark chỉ đo sau warm-up sẽ bỏ qua chi phí scale-out và restart.

### 7.2. Tiered compilation

Trong HotSpot, tiered compilation kết hợp interpreter và các mức compiler. C1 có thể tạo code nhanh hơn để giảm thời gian chờ tối ưu hóa; C2 thường đầu tư nhiều hơn vào tối ưu cho method nóng.

Một số flags có thể ảnh hưởng quá trình này:

| Flag | Ý nghĩa khái quát |
|---|---|
| `-XX:+TieredCompilation` | Bật tiered compilation; thường là mặc định ở HotSpot server configurations |
| `-XX:TieredStopAtLevel=1` | Dừng ở mức compiler thấp hơn, có thể giảm chi phí compilation ban đầu nhưng hạn chế tối ưu hóa sâu |
| `-Xint` | Chạy ở interpreter mode, thường làm giảm hiệu năng thực thi lâu dài đáng kể |

Không dùng các flags này như công thức chung để tăng tốc. Hành vi phụ thuộc JDK, workload và collector/runtime configuration. Đo cả thời gian đến readiness, first-request latency, CPU warm-up và steady-state throughput trước khi quyết định.

### 7.3. Warm-up có mục tiêu

Nếu service cần hiệu năng tốt ngay sau readiness, có thể warm-up một tập đường code đại diện:

- Endpoint hoặc business path quan trọng.
- Serializer/parser thường dùng.
- Template hoặc expression engine.
- Query path và connection pool cần thiết.

Warm-up phải dùng dữ liệu an toàn, tránh side effect nghiệp vụ, có giới hạn thời gian và không tạo tải vượt quota. Nếu warm-up quá nặng, nó có thể làm rollout chậm hoặc gây CPU contention trên node.

## 8. Native Image và đánh đổi AOT

GraalVM Native Image biên dịch ứng dụng Java và các dependency được hỗ trợ thành executable native trước khi chạy. Thay vì dựa vào JIT trong process để tối ưu method nóng, phần lớn code được biên dịch trước theo cấu hình build.

Lợi ích có thể có:

- Thời gian khởi động rất ngắn.
- Không cần JVM JIT warm-up theo cách truyền thống.
- Memory footprint có thể thấp hơn với một số workload.
- Phù hợp một số CLI, function hoặc service cần scale-from-zero nhanh.

Đánh đổi:

- Build native có thể lâu và tiêu thụ nhiều CPU/RAM.
- Executable thường phụ thuộc OS/architecture và môi trường build.
- Reflection, dynamic proxy, resource loading và serialization có thể cần metadata/configuration bổ sung.
- Một số thư viện JNI/agent hoặc hành vi dynamic class loading không tương thích trực tiếp.
- Peak throughput và latency dài hạn có thể khác JVM JIT; cần benchmark workload thực.
- Debugging, profiling và update dependency có quy trình khác.

Native Image không phải “JVM nhỏ hơn”. Đây là mô hình build/runtime khác với các giới hạn tương thích và vận hành riêng.

### 8.1. Closed-world assumptions

Native Image cần biết phần lớn class, method, resource và reflection metadata có thể cần khi build. Nếu ứng dụng tải class hoặc resource động mà build không nhận diện, tính năng có thể thất bại lúc chạy.

Các điểm cần kiểm tra:

- Reflection và dynamic proxy.
- ServiceLoader/provider.
- Resource bundles, config và template.
- JNI/FFM/native libraries.
- Serialization frameworks.
- Agent/instrumentation.
- Dynamic class generation và scripting engine.

Framework hiện đại có thể cung cấp reachability metadata hoặc build-time integration để hỗ trợ Native Image. Cần kiểm tra dependency cụ thể.

### 8.2. Peak performance và profile

JIT có thể tối ưu dựa trên profile thực tế sau khi ứng dụng chạy. AOT compile phải quyết định nhiều thứ trước runtime, nên hiệu năng steady-state có thể khác.

Một số Native Image có thể dùng profile-guided optimization hoặc cơ chế tối ưu khác tùy toolchain, nhưng không nên mặc định chúng tương đương khả năng adaptive profiling của HotSpot trong mọi workload.

Đánh giá bằng throughput, p95/p99 latency, CPU, memory và thời gian build. Không chọn Native Image chỉ dựa vào startup time.

## 9. So sánh các phương án đóng gói/runtime

| Phương án | Kích thước distribution | Startup | Steady-state | Công sức/tương thích |
|---|---|---|---|---|
| Full JDK/runtime | Thường lớn hơn | Phụ thuộc app/JVM; không tự chậm hơn | HotSpot JIT đầy đủ | Tương thích rộng, dễ chẩn đoán |
| jlink runtime | Có thể nhỏ hơn | Có thể giảm image pull; JVM/app startup vẫn phụ thuộc workload | Gần như cùng HotSpot runtime nếu flags/module tương đương | Cần xác định module động và native dependency |
| CDS/AppCDS | Thêm archive artifact | Có thể giảm class-loading work | Không thay thế JIT; thường giữ mô hình JVM | Cần quản lý archive compatibility |
| HotSpot tuning/warm-up | Thay đổi nhỏ trong distribution | Có thể cải thiện readiness hoặc first request | Một số tuning có thể giảm tối ưu dài hạn | Phụ thuộc workload/JDK |
| GraalVM Native Image | Có thể tạo executable nhỏ/gọn hoặc image khác cấu trúc | Thường rất nhanh | Phụ thuộc workload; có thể khác JVM JIT | Build phức tạp, dynamic features cần cấu hình |

Các nhận xét trong bảng là xu hướng, không phải bảo đảm. Một ứng dụng lớn với framework nặng có thể không thấy startup giảm nhiều khi chỉ dùng jlink; một ứng dụng nhỏ có thể không cần AppCDS; Native Image có thể tăng build time đáng kể.

## 10. Chọn phương án theo kiểu workload

### 10.1. Backend service chạy lâu

Ưu tiên steady-state throughput, tail latency và khả năng quan sát. Full JDK hoặc jlink runtime cùng HotSpot JIT thường là lựa chọn thực tế. Có thể bổ sung CDS/AppCDS nếu class loading đáng kể hoặc nhiều replica dùng chung archive.

### 10.2. Serverless/function scale-from-zero

Startup và memory footprint có thể quan trọng hơn peak throughput. So sánh:

- HotSpot với CDS/AppCDS và warm-up có mục tiêu.
- Native Image nếu dependency và dynamic behavior tương thích.
- Runtime image nhỏ để giảm pull/startup overhead.

Đo cold start và thời gian xử lý request đầu tiên riêng.

### 10.3. CLI hoặc batch ngắn

Nếu process chạy trong thời gian ngắn, startup có thể chiếm phần lớn tổng thời gian. Runtime image gọn, CDS hoặc Native Image có thể có lợi. Nhưng hãy tính cả build time, portability, diagnostics và thời gian thực thi phần công việc chính.

### 10.4. Plugin, reflection và framework động

Nếu ứng dụng phụ thuộc nhiều vào custom class loader, reflection, bytecode generation hoặc runtime plugin, HotSpot có thể đơn giản hơn. jlink vẫn có thể dùng nếu module được xác định đúng; AppCDS cần kiểm tra class loader; Native Image cần metadata/configuration rộng hơn.

## 11. Đo lường công bằng

Không so sánh hai phương án nếu JDK, artifact, CPU limit, memory limit hoặc workload khác nhau mà không ghi rõ.

### 11.1. Bộ chỉ số tối thiểu

| Nhóm | Chỉ số |
|---|---|
| Distribution | Runtime size, application image size, compressed transfer size, image pull time |
| Startup | Process start, JVM main, readiness, first request |
| Warm-up | Thời gian đến throughput ổn định, JIT compilation CPU |
| Steady-state | Throughput, p50/p95/p99 latency, error rate |
| CPU | CPU time, utilization, throttling, compilation overhead |
| Memory | RSS/PSS, heap used/committed/max, Metaspace, direct/native memory |
| Build | Build duration, memory peak, cache hit, artifact reproducibility |
| Operations | Crash diagnostics, profiling, patching và JDK upgrade effort |

### 11.2. Thiết kế benchmark

1. Chọn workload đại diện và dữ liệu có phân bố giống production.
2. Dùng cùng host class, OS, JDK vendor/build và container limits khi so sánh HotSpot configurations.
3. Tách cold start khỏi warm start; ghi nhận filesystem/page cache condition.
4. Chạy đủ thời gian để steady-state đạt ổn định.
5. Đo first request trước và sau warm-up.
6. Lặp lại nhiều lần, báo median và phân vị cao.
7. Đo cả throughput lẫn latency; không chỉ nhìn requests/second.
8. Ghi CPU, throttling, heap, RSS/PSS và GC.
9. Với Native Image, ghi cả build time và chi phí cấu hình metadata.
10. Kiểm tra behavior dưới restart/scale-out và khi dependency chậm.

### 11.3. Dùng JFR và unified logging

Với HotSpot, JFR giúp quan sát execution samples, class loading, JIT compilation, allocation, GC, thread và I/O. Unified logging có thể ghi class loading, CDS và các hoạt động runtime phù hợp.

Ví dụ:

~~~bash
java -XX:StartFlightRecording=name=profile,settings=profile,duration=180s,filename=app.jfr -jar app.jar
~~~

Đọc summary:

~~~bash
jfr summary app.jfr
~~~

Ghi class loading log:

~~~bash
java -Xlog:class+load=info:file=class-load.log:time,uptime,level,tags -jar app.jar
~~~

JFR và unified logging có overhead tùy event/level. Dùng cùng cấu hình giữa các lần benchmark và chỉ bật chi tiết cần thiết.

Native Image cần dùng công cụ profiling phù hợp với executable và toolchain; không giả định mọi JFR/HotSpot event có cùng semantics trong native executable.

## 12. Tối ưu theo thứ tự bottleneck

### 12.1. Nếu image pull chiếm thời gian

- Giảm runtime/dependency không cần thiết.
- Dùng multi-stage build và layer cache hợp lý.
- Chọn base image phù hợp.
- Tránh copy build tool và source vào final image nếu không cần.
- Kiểm tra registry/network và compressed size.

### 12.2. Nếu class loading chiếm thời gian

- Loại dependency không dùng.
- Thu hẹp component scan/reflection.
- Xem xét CDS/AppCDS.
- Kiểm tra classpath và custom loader.
- Dùng jlink nếu module footprint đáng kể và có thể xác định đầy đủ.

### 12.3. Nếu application initialization chiếm thời gian

- Đo từng component/lifecycle step.
- Giảm I/O đồng bộ không cần thiết.
- Dùng timeout cho remote dependency.
- Chuyển công việc không thiết yếu sang background sau readiness.
- Cân nhắc lazy initialization nhưng đo first-use latency.

### 12.4. Nếu first request chậm

- Xác định lazy class/object initialization.
- Kiểm tra JIT compilation và cache cold.
- Warm-up một tập đường code nhỏ, an toàn và đại diện.
- Không báo readiness trước khi endpoint quan trọng hoạt động đúng.

### 12.5. Nếu steady-state chậm

- Dùng JFR/profiler tìm method nóng.
- Xem allocation rate, GC và lock contention.
- Benchmark algorithm và data structure.
- Kiểm tra CPU quota/throttling.
- Đừng giữ cấu hình chỉ tối ưu startup nếu throughput hoặc tail latency suy giảm quá mục tiêu.

## 13. Một ví dụ lựa chọn

Một API service chạy nhiều replica có các số đo giả định:

| Chỉ số | Full JDK | jlink + AppCDS |
|---|---:|---:|
| Container image | 410 MB | 235 MB |
| Image pull trong môi trường thử | 4,2 s | 2,4 s |
| Process đến readiness | 7,8 s | 6,9 s |
| First request p95 sau readiness | 180 ms | 176 ms |
| Steady throughput | 12.000 req/s | 11.950 req/s |
| Steady p99 | 42 ms | 43 ms |

Các con số chỉ minh họa. Trong trường hợp này, jlink + AppCDS giảm image size và pull time, cải thiện readiness một phần nhỏ, còn steady-state gần như giữ nguyên. Nếu đội vận hành cần nhiều công cụ debug trong container, cần quyết định cách cung cấp diagnostics tooling trước khi bỏ JDK tools.

Nếu thay bằng Native Image, cần benchmark lại build time, first request, steady-state throughput và khả năng tương thích của framework. Không thể suy ra kết quả từ bảng HotSpot.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Runtime image nhỏ hơn luôn làm Java code nhanh hơn | Kích thước distribution chủ yếu ảnh hưởng pull/storage; runtime execution cần đo riêng |
| jlink loại bỏ mọi dependency không cần thiết một cách an toàn | Reflection, ServiceLoader, JNI và dynamic loading có thể cần module không được static analysis phát hiện |
| JDK đầy đủ làm steady-state chậm hơn | Module dư không tự làm bytecode chạy chậm hơn theo tỷ lệ kích thước image |
| CDS loại bỏ application initialization | CDS chỉ giảm một phần class data loading/preparation |
| Startup nhanh đồng nghĩa request đầu tiên nhanh | Lazy init, JIT và cold cache có thể chuyển chi phí sang request đầu |
| Tắt JIT giúp ứng dụng nhanh hơn | `-Xint` thường làm giảm hiệu năng thực thi lâu dài |
| C1-only luôn là cấu hình server tốt nhất | Có thể giảm compilation overhead ban đầu nhưng hạn chế tối ưu steady-state |
| Native Image luôn nhỏ và nhanh hơn JVM | Kết quả phụ thuộc dependency, metadata, workload, build và platform |
| Benchmark vài giây đủ đo steady-state | Cần warm-up và thời gian chạy đủ dài để ổn định |
| Chỉ so sánh CPU utilization là đủ | Cần throughput, latency, throttling, memory và build/distribution cost |

## 15. Tự kiểm tra kiến thức

1. Phân biệt runtime image size, image pull time, JVM startup và application readiness.
2. jlink tạo runtime image như thế nào và `jdeps` có giới hạn gì?
3. Vì sao reflection và ServiceLoader có thể làm module analysis thiếu dependency?
4. CDS/AppCDS giảm chi phí nào và không giải quyết phần nào?
5. Vì sao startup và steady-state performance có thể khác nhau?
6. Tiered compilation cân bằng interpreter, C1 và C2 ra sao?
7. Khi nào `-XX:TieredStopAtLevel=1` có thể hữu ích và cần đo rủi ro gì?
8. Native Image khác HotSpot JIT ở điểm nào?
9. Closed-world assumptions ảnh hưởng reflection và resource loading ra sao?
10. Chọn runtime cho backend service, serverless và CLI dựa trên tiêu chí nào?
11. Thiết kế benchmark công bằng cho startup, first request và steady-state như thế nào?
12. Xây dựng quyết định trade-off dựa trên image size, latency, throughput, memory và build complexity.

## 16. Ghi nhớ

Kích thước runtime, startup và steady-state là ba mục tiêu cần đo riêng. Full JDK đơn giản và tương thích rộng; jlink giảm module footprint nhưng cần kiểm tra dependency động; CDS/AppCDS giảm một phần class-loading work; HotSpot JIT cần warm-up để tối ưu method nóng; Native Image đổi chi phí runtime lấy build-time compilation và yêu cầu tương thích khác. Startup nhanh có thể chuyển chi phí sang first request hoặc làm steady-state kém hơn nếu tối ưu sai. Hãy đo image size/pull, process-to-readiness, first-request latency, warm-up, throughput, p95/p99, CPU, RSS/PSS và build time trên cùng workload/môi trường. Chỉ chọn phương án khi lợi ích đo được đáp ứng mục tiêu vận hành và chi phí tương thích/chẩn đoán có thể quản lý.
