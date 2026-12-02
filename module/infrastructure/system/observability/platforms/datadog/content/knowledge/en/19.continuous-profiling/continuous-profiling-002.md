# Điều kiện hỗ trợ theo ngôn ngữ, nền tảng và phiên bản

Trước khi bật Continuous Profiler cho một service, cần trả lời chính xác: **tổ hợp runtime, SDK, hệ điều hành, kiến trúc CPU và loại profile đang cần có được hỗ trợ không?** Biết rằng “Datadog hỗ trợ Java” hoặc “ứng dụng đã có APM” chưa đủ để kết luận.

Bài học thuộc chương **Profiling liên tục** của module Datadog. Mục tiêu là đánh giá khả năng sử dụng profiler trước khi triển khai, phân biệt giới hạn nền tảng với lỗi cấu hình và tạo một bản ghi hỗ trợ có thể kiểm chứng.

Các mốc sản phẩm trong bài được đối chiếu với tài liệu chính thức tại thời điểm biên soạn **29/11/2026**. Chúng là điểm xuất phát để tra cứu; khi thay runtime, base image, SDK hoặc nền tảng triển khai, cần kiểm tra lại ma trận tương ứng.

## 1. “Được hỗ trợ” là giao của nhiều điều kiện

Một mô hình đánh giá hữu ích:

```text
Có thể dùng tính năng profiling mong muốn
    =
Ngôn ngữ/runtime phù hợp
    ∩ Phiên bản runtime phù hợp
    ∩ Phiên bản SDK/profiler phù hợp
    ∩ OS + CPU + native dependencies phù hợp
    ∩ Kiểu deployment và tài nguyên phù hợp
    ∩ Loại profile được hỗ trợ
    ∩ Đường gửi dữ liệu hoạt động
```

Nếu một điều kiện chưa được xác nhận, ghi là **chưa xác minh**, không tự chuyển thành “được hỗ trợ”.

Ví dụ giả định:

- Một service Java có CPU profile nhưng không có wall-time profile trên nền tảng đang dùng.
- Một service Node.js chạy bình thường nhưng không nạp được native module của profiler trong image mới.
- Một ứng dụng Python dùng runtime quá cũ cho SDK đang cài.
- Một container .NET có tracer hoạt động nhưng chưa thỏa điều kiện tài nguyên để profiler chạy.

Các trường hợp này cần cách xử lý khác nhau. Tăng sampling của tracing không sửa được một binary sai kiến trúc; đổi time range không bổ sung một profile type vốn không có trên nền tảng đó.

## 2. Phân biệt bốn lớp phiên bản

| Lớp | Ví dụ cần ghi | Vì sao cần |
| --- | --- | --- |
| Runtime | JDK vendor + patch, CPython, Node, .NET runtime | Tính năng và ABI phụ thuộc runtime cụ thể |
| SDK/profiler | Java tracer, ddtrace, dd-trace, ddprof | Bản SDK quyết định tính năng và compatibility |
| Agent/collector | Agent version và đường gửi profiles | SDK mới có thể có điều kiện Agent riêng |
| OS/image/kernel | Distribution, libc, CPU, kernel | Native loader và cơ chế lấy mẫu phụ thuộc môi trường |

Tài liệu profiler phân biệt **minimum versions** với **feature-complete versions**. Mức tối thiểu chỉ mở được ít nhất một tính năng; không đồng nghĩa có toàn bộ profile types hoặc integrations. [Nguồn: Language and Library Versions for Profiler Features](https://docs.datadoghq.com/profiler/enabling/supported_versions/).

Cũng cần phân biệt compatibility với vòng đời hỗ trợ. Một runtime có thể từng chạy với một SDK cũ nhưng SDK đó đã hết vòng đời bảo trì. Không nên đọc một ngưỡng tối thiểu lịch sử như đề xuất runtime cho triển khai mới.

Trong bản ghi vận hành, tránh các giá trị như `Java 17`, `Linux` hoặc `latest` đứng riêng. Chúng chưa đủ để tái hiện môi trường đã kiểm tra. Ghi patch, vendor, package version và image digest hoặc mã phát hành khi có.

## 3. Ma trận định hướng theo runtime

Bảng dưới dùng để chọn đúng nhánh tài liệu, không thay cho việc kiểm tra tổ hợp cụ thể:

| Nhóm | Mốc định hướng trong tài liệu | Điều cần xác minh thêm |
| --- | --- | --- |
| Java/JVM | Bảng tổng hợp có JDK 8+; nhiều tính năng cần JDK mới hơn | Vendor, patch, engine và OS |
| Python | Phải khớp runtime với nhánh ddtrace đang dùng | CPython version, wheel/native dependencies và profile type |
| Go | Một trong hai bản major mới nhất được Go hỗ trợ | Phiên bản thư viện và tích hợp trace–profile |
| Ruby | Bảng profiler nêu Ruby 2.5+; runtime mới hơn có thêm tính năng | Loại Ruby VM, native extension và nền tảng |
| Node.js | Ngưỡng profiler nêu Node.js 18+ | Nhánh dd-trace, ABI và native build |
| .NET | Có điều kiện riêng cho .NET Framework và .NET hiện đại | OS, x64, runtime, SDK và tài nguyên container |
| PHP | Ngưỡng tổng quát PHP 7.1+ | Linux 64-bit, build mode và libc |
| C/C++/Rust | Đường native profiler ddprof | Linux, kiến trúc, kernel/perf và symbols |

Các ngưỡng tổng quát cần đọc cùng ma trận tính năng và hướng dẫn của từng ngôn ngữ. Không dùng bảng này để kết luận một runtime cũ cài được SDK hiện tại. [Nguồn: bảng phiên bản profiler](https://docs.datadoghq.com/profiler/enabling/supported_versions/), [hướng dẫn bật profiler](https://docs.datadoghq.com/profiler/enabling/).

Với ứng dụng đa ngôn ngữ, đánh giá từng process/runtime. Một process JVM có Kotlin và Java không phải hai bộ profiler độc lập; một hệ thống có JVM và Node.js lại có những điều kiện native loader khác nhau.

## 4. Java: vendor, patch và profiling engine đều quan trọng

Đối với Java, không chỉ kiểm tra số major. Hướng dẫn có các ngưỡng patch theo JDK distribution; ví dụ nhánh Linux/OpenJDK nêu 8u352+, 11.0.17+ và 17.0.5+ cho các dòng tương ứng. [Nguồn: Java profiler requirements](https://docs.datadoghq.com/profiler/enabling/?prog_lang=java#requirements).

Câu “đang chạy JDK 17” vì thế cần được mở rộng thành vendor, patch và build thực tế. Một image vẫn mang tag tương tự có thể đã thay patch hoặc distribution.

Java profiler còn có hai engine:

| Engine | Nền tảng trong tài liệu | Hệ quả khi đánh giá |
| --- | --- | --- |
| Datadog Profiler | Linux | Có bộ profile types riêng, gồm wallclock |
| Java Flight Recorder | Windows, macOS và Linux fallback | Có thể ít profile types hơn |

Tài liệu Java troubleshooting mô tả wallclock engine của Datadog Profiler không có trên Windows. Vì vậy, có CPU profile trên Windows không tự chứng minh có thể bật cùng khả năng phân tích wallclock như trên Linux. [Nguồn: Java profiler engines](https://docs.datadoghq.com/profiler/profiler_troubleshooting/java/).

Một bản kiểm tra Java nên ghi:

```text
Runtime family: JVM
JDK vendor:
JDK full version:
OS / CPU:
dd-java-agent version:
Engine thực tế được nạp:
Profile types cần:
Profile types đã thấy:
```

Khi engine fallback, ghi rõ đó là hành vi đang quan sát. Một profile ít loại dữ liệu hơn chưa chắc là lỗi upload; có thể đang dùng engine khác với giả định ban đầu.

## 5. JVM và native image là hai trường hợp khác nhau

Ứng dụng viết bằng Java hoặc Kotlin có thể chạy trên JVM, hoặc được build thành native image. Không suy điều kiện hỗ trợ của native image từ một thử nghiệm thành công với JVM.

Tài liệu hiện tại ghi hỗ trợ GraalVM native-image của profiler ở trạng thái Preview, sử dụng JFR-based profiling và không có wallclock/live heap trong nhánh này. [Nguồn: GraalVM Native Image profiler](https://docs.datadoghq.com/profiler/enabling/?prog_lang=java#limitations).

Trong một kế hoạch chuyển JVM sang native image, hãy đặt hai cột riêng:

| Khả năng cần giữ | JVM hiện tại | Native image dự kiến |
| --- | --- | --- |
| CPU profile | Ghi bằng chứng | Kiểm tra tổ hợp build/runtime |
| Allocations | Ghi bằng chứng | Kiểm tra profile type và cấu hình |
| Wall-time investigation | Ghi bằng chứng | Đối chiếu giới hạn đã công bố |
| Live heap | Ghi bằng chứng | Đối chiếu giới hạn đã công bố |
| Trace–profile correlation | Ghi bằng chứng | Kiểm tra riêng với phiên bản cụ thể |

Không điền “giống JVM” cho cột native image nếu chưa có bằng chứng. Với Preview, bản ghi cần giữ trạng thái đó và kết quả đánh giá trên workload của chính ứng dụng.

## 6. Python: ưu tiên ma trận SDK đang sử dụng

Một ví dụ quan trọng về giao điều kiện là Python. Trang compatibility hiện tại của Datadog ghi nhánh `ddtrace >=4,<5` với CPython 3.9+ và Agent tối thiểu 7.63.0. Đây là điều kiện của nhánh SDK đó, cần áp dụng cùng yêu cầu profile type. [Nguồn: Python Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/python/).

Do đó, thấy một ngưỡng Python cũ trong bảng profiler tổng hợp không đủ để kết luận có thể cài ddtrace mới nhất vào runtime đó.

Quy trình đánh giá nên là:

1. Xác định Python implementation và phiên bản thực tế.
2. Xác định nhánh, phiên bản ddtrace đang dùng.
3. Kiểm tra cặp runtime–SDK và Agent.
4. Kiểm tra profile type cần có.
5. Kiểm tra package native phù hợp với OS/CPU/image.

Các khả năng profiling cũng có điều kiện riêng. Tài liệu Profile Types phân biệt CPU, wall time, allocations và live heap; một số loại cần runtime/nền tảng khác nhau. [Nguồn: Profile Types](https://docs.datadoghq.com/profiler/profile_types/?tab=python).

Nếu profiles không xuất hiện, dữ liệu chẩn đoán tối thiểu cần có OS, runtime type/version/vendor và debug evidence thích hợp. [Nguồn: Python Profiler Troubleshooting](https://docs.datadoghq.com/profiler/profiler_troubleshooting/python/).

Đừng coi một lần import thư viện thành công là đã xác nhận profiler. Cần kiểm tra sampler/collector được nạp và một profile của process đã tới đúng service trong Datadog.

## 7. Node.js: kiểm tra ABI và native artifact

Ngoài major version của Node.js, profiler còn phụ thuộc native component phù hợp với platform, CPU architecture và Node ABI.

Tài liệu troubleshooting nêu hai nhóm lỗi khác nhau:

| Nhóm lỗi | Dấu hiệu điển hình | Hướng xác minh |
| --- | --- | --- |
| Không tìm thấy native build | Không có binary phù hợp runtime/ABI/platform/arch | Kiểm tra package và ABI thực tế |
| Tìm thấy nhưng không load được | Dynamic loader hoặc symbol không phù hợp | Kiểm tra libc/native dependencies/image |

Bundler cũng có yêu cầu riêng đối với SDK và profiler. Đưa package vào dependency tree chưa bảo đảm native artifact được đóng gói và có mặt trong image cuối. [Nguồn: Node.js Profiler Troubleshooting](https://docs.datadoghq.com/profiler/profiler_troubleshooting/nodejs/).

Một tình huống giả định: build dependencies trên một máy phát triển x64 rồi chép nguyên `node_modules` vào image ARM64. Việc source JavaScript không đổi không đủ chứng minh native profiler còn tương thích.

Trong bản ghi, lưu:

```text
Node version:
Node ABI:
dd-trace version:
OS + libc:
CPU architecture:
Bundler và cách giữ native assets:
Image thực tế đã thử:
```

Không giải quyết một lỗi ABI bằng cách đổi tên file binary. Cần dùng bộ artifact đúng cho tổ hợp được hỗ trợ.

## 8. Ruby và PHP: build mode và native extension

Với Ruby, cần phân biệt Ruby VM. Hướng dẫn profiler không hỗ trợ JRuby hoặc TruffleRuby trong nhánh Ruby profiler được mô tả; các nền tảng Linux được liệt kê gồm GNU libc và musl trên x86-64/aarch64. [Nguồn: Ruby profiler requirements](https://docs.datadoghq.com/profiler/enabling/?prog_lang=ruby#requirements).

Việc cài gem có thể bao gồm biên dịch native extension. Trong môi trường build tối giản, cần kiểm tra extension thực sự được build và nạp, thay vì chỉ kiểm tra gem có trong lockfile.

Ruby troubleshooting còn nêu các tình huống liên quan compiler, native gems, signals và worker ngắn hạn. Chúng cho thấy “đúng phiên bản Ruby” mới chỉ là một phần của compatibility. [Nguồn: Ruby Profiler Troubleshooting](https://docs.datadoghq.com/profiler/profiler_troubleshooting/ruby/).

Với PHP, hướng dẫn nêu Linux 64-bit; ZTS có điều kiện SDK riêng và debug build không được hỗ trợ. [Nguồn: PHP profiler requirements](https://docs.datadoghq.com/profiler/enabling/?prog_lang=php#requirements).

Một bản kiểm tra PHP nên ghi thêm SAPI và nơi extension được nạp. PHP CLI và PHP-FPM có thể đọc cấu hình khác nhau; việc extension xuất hiện trong CLI không tự chứng minh worker của web application đã nạp nó.

Đối với cả Ruby và PHP, giữ thông tin build image và runtime image. Native extension được biên dịch ở một môi trường không mặc nhiên dùng được ở môi trường còn lại.

## 9. Go: cửa sổ runtime và phiên bản tích hợp tính năng

Go profiler cần được đánh giá theo cửa sổ phiên bản đang được hỗ trợ, không giữ nguyên một danh sách major đã cũ. Hướng dẫn hiện tại yêu cầu một trong hai bản major Go mới nhất; tích hợp Trace to Profiling và Endpoint Profiling có ngưỡng thư viện riêng. [Nguồn: Go profiler requirements](https://docs.datadoghq.com/profiler/enabling/?prog_lang=go#requirements).

Đối với ứng dụng Go, hãy kiểm tra:

- Go version dùng để build.
- Phiên bản thư viện profiling/tracing.
- GOOS/GOARCH của binary cuối.
- Các profile types được bật.
- Khả năng nối profile với traces/endpoints nếu đó là nhu cầu.

Một profile CPU tải lên thành công chưa đủ xác nhận endpoint attribution hoặc code hotspots trong trace đã hoạt động.

Nếu service là worker hoặc batch job, cần kiểm tra thời gian sống, chu kỳ ghi và lúc shutdown. Một process kết thúc trước khi có profile hữu ích cần được đánh giá theo vòng đời ứng dụng, không tự xếp thành lỗi runtime unsupported.

Bản kiểm tra nên được làm với binary build như production, không chỉ với `go run` hoặc một ví dụ trên máy phát triển.

## 10. .NET: runtime, kiến trúc và tài nguyên container

Trong nhánh .NET, cần phân biệt .NET Framework trên Windows với .NET hiện đại và các nền tảng tương ứng. Hướng dẫn profiler hiện tại mô tả ứng dụng 64-bit và không hỗ trợ ARM64 cho Continuous Profiler này. [Nguồn: .NET profiler requirements](https://docs.datadoghq.com/profiler/enabling/?prog_lang=dot_net#requirements).

Không suy profiler hỗ trợ ARM64 chỉ vì ứng dụng .NET hoặc APM chạy trên ARM64.

Ngoài việc nạp native profiler đúng, container còn có điều kiện tài nguyên. Tài liệu troubleshooting mô tả cơ chế tránh bật profiler trong container quá ít CPU và những ngưỡng/cấu hình liên quan. Cần kiểm tra quota thực tế, không chỉ số core của node. [Nguồn: .NET Profiler — Linux Containers](https://docs.datadoghq.com/profiler/profiler_troubleshooting/dotnet/#linux-containers).

Phiên bản tính năng cũng khác nhau. Live heap, allocation, lock contention và trace–profile integration không nhất thiết cùng xuất hiện ở một ngưỡng SDK/runtime.

Một đánh giá .NET nên có:

| Trường | Bằng chứng cần giữ |
| --- | --- |
| Runtime | Framework hay .NET hiện đại, full version |
| Process | 64-bit và kiến trúc thực tế |
| Hosting | IIS, service, container hoặc loại khác |
| SDK/native profiler | Phiên bản và đường nạp thực tế |
| Resource | CPU quota, memory và số process được profile |
| Feature | Loại profile và correlation cần dùng |

Nếu profiler không khởi động do điều kiện tài nguyên, đừng chỉ vượt ngưỡng bằng một cờ rồi gọi là hỗ trợ hoàn tất. Cần đo lại overhead và khả năng vận hành trên workload mục tiêu.

## 11. C/C++/Rust: native profiler là một nhánh riêng

Đối với ứng dụng native, Datadog có `ddprof`, được mô tả là native profiler cho Linux. [Nguồn: DataDog/ddprof](https://github.com/DataDog/ddprof).

Nhánh này cần xem xét binary, OS/CPU, quyền/cơ chế lấy mẫu và thông tin symbols. Không có runtime như JVM hoặc CLR để suy điều kiện theo cùng cách với Java/.NET.

Hướng dẫn hiện tại ghi ddprof ở trạng thái Preview, trên Linux glibc hoặc musl với amd64/arm64. Nó sử dụng cơ chế hệ điều hành và có điều kiện về kernel perf. [Nguồn: native profiler requirements](https://docs.datadoghq.com/profiler/enabling/?prog_lang=rust#requirements).

Hai mức kết quả cần phân biệt:

- Có thu và gửi CPU samples.
- Có giải mã được samples thành tên hàm/stack đủ hữu ích để điều tra.

Binary đã stripped symbols có thể khiến dữ liệu khó đọc dù đường upload hoạt động. Vì vậy, ghi lại cách giữ hoặc cung cấp symbols cho đúng build, cùng mã version/build ID.

Không thay đổi kernel settings hoặc capability toàn cụm chỉ từ một lỗi chung “không thấy profile”. Trước hết xác định đúng yêu cầu của profiler, cơ chế đang bị chặn và phạm vi thay đổi cần thiết.

## 12. Container, Kubernetes và serverless không phải một nhóm hỗ trợ chung

Container chỉ đóng gói process; nó không loại bỏ các ràng buộc của host kernel, CPU architecture, libc hoặc resource limits.

Ví dụ những thay đổi cần đánh giá lại:

| Thay đổi deployment | Vì sao có thể ảnh hưởng profiler |
| --- | --- |
| Debian-based → Alpine-based | glibc/musl và native dependencies khác |
| amd64 → arm64 | Cần artifact và tính năng tương ứng |
| VM dài hạn → worker ngắn hạn | Khác thời gian sống và cơ hội upload |
| Một process → nhiều workers | Mỗi process có lifecycle và chi phí riêng |
| Kubernetes node → serverless mode | Có thể không có cơ chế host/process cần thiết |

Không kết luận mọi serverless đều unsupported hoặc đều supported. Tài liệu hiện tại nêu Preview cho một số nền tảng Python/Node.js, trong khi nhiều nhánh ngôn ngữ khác có giới hạn serverless riêng. Phải tra đúng ngôn ngữ và dịch vụ, kể cả chế độ triển khai. [Nguồn: các yêu cầu theo ngôn ngữ](https://docs.datadoghq.com/profiler/enabling/).

Trạng thái Preview cũng không đồng nghĩa mọi tính năng APM/profiler đều đầy đủ. Bản ghi cần chỉ rõ tính năng nào đang được đánh giá và nguồn xác nhận.

Đối với managed containers hoặc nền tảng PaaS, kiểm tra cách SDK được nạp và ứng dụng có được phép truy cập cơ chế hệ thống cần thiết không. Tên “Linux” trong thông tin nền tảng chưa đủ để quyết định.

## 13. Full-Host Profiler không thay thế ma trận của SDK profiler

Datadog còn có Full-Host Profiler, hiện ở Preview, thu CPU profiles các process trên host bằng công nghệ eBPF. Trang hướng dẫn hiện tại yêu cầu Kubernetes/Linux, kernel 5.10+, amd64/arm64 và host-level DaemonSet. Một số chế độ serverless hoặc Kubernetes không cho chạy loại DaemonSet đó không được hỗ trợ trong Preview này. [Nguồn: Enabling the Full-Host Profiler](https://docs.datadoghq.com/profiler/enabling/full_host/).

Đây là một đường triển khai khác với bật profiler trong SDK của từng ứng dụng.

So sánh khi lập kế hoạch:

| Câu hỏi | SDK/application profiler | Full-host approach |
| --- | --- | --- |
| Phạm vi | Process/runtime được cấu hình | Host/process trong môi trường hỗ trợ |
| Điều kiện chính | Runtime, SDK, native component, feature | Kernel, kiến trúc, quyền và kiểu triển khai host |
| Tính năng cần xác nhận | CPU, allocations, heap, wall time, correlation | Bộ tính năng công bố cho full-host |
| Kết luận không nên suy | APM chạy thì profiler đầy đủ | Thấy CPU mọi process thì có mọi profile type |

Nếu nhu cầu là live heap của một runtime cụ thể, không chọn full-host chỉ vì nó hỗ trợ nhiều ngôn ngữ ở cấp CPU. Hãy bắt đầu từ câu hỏi điều tra rồi kiểm tra tính năng của đường thu tương ứng.

## 14. Chọn loại profile trước khi đánh giá đủ điều kiện

Một số câu hỏi điều tra và loại dữ liệu thường cần:

| Câu hỏi | Dữ liệu cần kiểm tra |
| --- | --- |
| Hàm nào tiêu thụ CPU? | CPU profile |
| Thời gian chờ nằm ở đâu? | Wall-time, block hoặc lock data phù hợp |
| Đoạn code nào tạo nhiều đối tượng? | Allocations/allocated memory |
| Đối tượng nào còn sống? | Live heap hoặc cơ chế memory investigation |
| Endpoint nào gây tốn tài nguyên? | Endpoint profiling/correlation |
| Request chậm liên quan hotspot nào? | Trace–profile integration |

Các profile types có ý nghĩa khác nhau: CPU time không bao gồm mọi thời gian chờ; allocations không đồng nghĩa bộ nhớ còn sống; wall time bao gồm cả chạy và chờ theo cơ chế tương ứng. [Nguồn: Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

Đừng dùng tiêu chí “có một flame graph” để xác nhận mọi yêu cầu. Hãy ghi rõ profile type, unit và filter đang xem.

Một ví dụ giả định: đội Java cần điều tra latency do chờ I/O trên Windows. Có CPU profile là bằng chứng tốt về khả năng thu CPU, nhưng chưa đáp ứng câu hỏi ban đầu. Kết luận đúng là khả năng cần dùng còn giới hạn hoặc cần một phương pháp quan sát bổ sung.

## 15. Lập hồ sơ compatibility cho một service

Dùng mẫu dưới đây trước khi bật trên diện rộng:

```text
Service:
Environment:
Application version/build:
Ngày đối chiếu tài liệu:

Ngôn ngữ/runtime:
Runtime implementation/vendor:
Full runtime version:
SDK/profiler version:
Agent/collector version:

OS/base image:
libc và version nếu liên quan:
CPU architecture:
Kernel nếu liên quan:
Process/container resource limits:
Deployment mode:

Profiler/engine dự kiến:
Profile types cần:
Trace/endpoint correlation cần:
Trạng thái GA/Preview/giới hạn:

Nguồn xác nhận:
Điều kiện đã thỏa:
Điều kiện chưa xác minh:
Bằng chứng profile thực tế:
Người phụ trách:
Điểm cần kiểm tra lại khi nâng cấp:
```

Không cần điền các trường không liên quan bằng suy đoán. Ví dụ, với một trường hợp dùng JFR, điều kiện kernel perf của ddprof native không phải yêu cầu chung để áp vào mọi process.

Một cách phân loại kết quả:

| Kết quả | Ý nghĩa |
| --- | --- |
| Đủ điều kiện và đã kiểm chứng | Ma trận phù hợp, profiler nạp và có dữ liệu mong muốn |
| Đủ điều kiện theo tài liệu, chưa thử | Cần phép thử trên môi trường thực tế |
| Có giới hạn tính năng | Một phần mục tiêu đạt, phần còn lại chưa được hỗ trợ |
| Preview cần đánh giá | Tính năng đang ở trạng thái Preview và cần ghi rõ phạm vi |
| Không phù hợp tổ hợp hiện tại | Có điều kiện cụ thể chưa được hỗ trợ |

Trạng thái này giúp đội vận hành ra quyết định mà không đánh đồng “không có dữ liệu” với “sản phẩm không hỗ trợ ngôn ngữ”.

## 16. Phép thử xác nhận tối thiểu

Chỉ thử trong phạm vi môi trường được phép thay đổi. Bài này tập trung vào compatibility, không thay thế hướng dẫn cài đặt chi tiết của từng ngôn ngữ.

### Bước 1 — Chụp thông tin đúng process

Dùng công cụ phù hợp trong chính image hoặc máy chạy ứng dụng. Ví dụ các lệnh đọc thông tin:

```text
java -version
dotnet --info
node -p "JSON.stringify({version:process.version,arch:process.arch,platform:process.platform,abi:process.versions.modules})"
ruby -v
php -v
go version
```

Chọn lệnh của runtime đang đánh giá. Thông tin từ laptop phát triển không thay thế được thông tin process triển khai.

### Bước 2 — Xác nhận package và native component

Kiểm tra version SDK đã được nạp, không chỉ version khai báo trong dependency file. Với binary native, kiểm tra artifact có trong image cuối và đúng kiến trúc.

### Bước 3 — Bật đúng loại profiler cho một service

Áp dụng cấu hình từ hướng dẫn của runtime đã chọn. Ghi rõ service/env/version, engine và profile types. Không dùng cùng một tập biến môi trường cho mọi ngôn ngữ mà chưa đối chiếu.

### Bước 4 — Tạo workload có thể nhận diện

Dùng một workload lab đủ lâu để có cơ hội ghi và gửi profiles. Tạo hoạt động phù hợp với loại profile cần kiểm tra: CPU work cho CPU profile, allocation cho allocations, hoặc thao tác chờ cho dữ liệu off-CPU được hỗ trợ.

Một process gần như không hoạt động có thể không tạo bằng chứng hữu ích cho câu hỏi đang thử. Không tăng sampling một cách tùy ý trước khi xác nhận workload thực sự chạy.

### Bước 5 — Phân biệt nạp, thu và gửi

Ghi bằng chứng ở ba ranh giới:

| Ranh giới | Câu hỏi |
| --- | --- |
| Nạp profiler | Native/library/engine có được khởi tạo không? |
| Thu dữ liệu | Có profile type và samples cần kiểm tra không? |
| Gửi dữ liệu | Có tới đúng service/env/version trong Datadog không? |

Một request HTTP gửi profile thành công chưa xác nhận symbols đẹp hoặc đủ mọi profile types. Một lỗi upload cũng chưa chứng minh runtime không được hỗ trợ.

### Bước 6 — Đánh giá tác động và lưu kết quả

So sánh CPU, memory, latency và lỗi ứng dụng trong cùng điều kiện trước/sau. Giới hạn overhead phù hợp phải do workload và đội vận hành xác định; không áp một phần trăm chung cho mọi runtime.

Lưu profile ví dụ, thời gian, cấu hình và các điều kiện còn chưa kiểm chứng. Khôi phục cấu hình lab sau thử nghiệm nếu đó là trạng thái đã dự kiến.

## 17. Chẩn đoán theo tầng điều kiện bị thiếu

| Triệu chứng | Điều cần kiểm tra trước |
| --- | --- |
| Tracer hoạt động, profiler không có | Profiler đã bật và tính năng có trên tổ hợp này không? |
| Không nạp được native module | CPU, ABI, libc, artifact và bundling |
| Có CPU nhưng thiếu wall time | Profile type và engine/OS |
| Có profile nhưng tên hàm khó đọc | Symbols/source mapping cho đúng build |
| Chỉ có dữ liệu ở máy phát triển | Image/runtime/deployment có khác không? |
| Worker ngắn hạn không có profile | Vòng đời, shutdown và chu kỳ gửi |
| Container .NET không bật profiler | CPU quota và điều kiện khởi động |
| Sau nâng runtime profiler mất | Cặp SDK–runtime, ABI và release support |
| Có profile nhưng không nối trace | Ngưỡng và điều kiện trace–profile integration |
| Không thấy trong giao diện | Upload, site, service/env/version và khoảng thời gian |

Một báo cáo hữu ích nên nêu điều kiện cụ thể, chẳng hạn: “native module không khớp ABI của Node trong image mới”, thay vì “Node.js profiler không hỗ trợ container”.

Khi tài liệu tổng hợp và hướng dẫn chi tiết có vẻ khác nhau, ưu tiên kiểm tra nhánh runtime/SDK/feature cụ thể và ghi lại điểm chưa rõ. Không chọn một ngưỡng thấp hơn chỉ vì nó giúp hồ sơ trông đạt yêu cầu.

## 18. Tự đánh giá qua ba tình huống

**Tình huống A:** Một service Python có runtime đáp ứng dòng tối thiểu cũ trong bảng profiler nhưng không phù hợp ddtrace đang cài. Kết luận cần nêu cặp runtime–SDK chưa phù hợp, cùng điều kiện Agent của nhánh SDK; không chỉ ghi “Python được hỗ trợ”.

**Tình huống B:** Một service Java có CPU profile trên Windows nhưng đội cần wallclock engine như môi trường Linux. Kết luận cần tách khả năng đã kiểm chứng khỏi khả năng cần bổ sung.

**Tình huống C:** Một ứng dụng native chạy trên Linux/ARM64 và gửi profile thành công nhưng binary bị stripped nên thiếu tên hàm. Đường nạp/gửi đã có bằng chứng, còn chất lượng symbolization cần xử lý.

Bạn đã đạt mục tiêu bài học khi có thể biến câu hỏi “có hỗ trợ profiler không?” thành một kết luận cụ thể về runtime, SDK, nền tảng, tính năng và bằng chứng. Kết luận ấy là cơ sở để triển khai Continuous Profiling có kiểm soát và dùng dữ liệu thu được để điều tra hiệu năng thực tế.