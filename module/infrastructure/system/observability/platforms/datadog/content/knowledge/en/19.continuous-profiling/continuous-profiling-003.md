# Bật profiling trong ứng dụng Java

Continuous Profiling bổ sung bằng chứng ở mức call stack cho ứng dụng Java: code đang dùng CPU ở đâu, cấp phát bộ nhớ từ những đường gọi nào và các dạng chờ nào có thể quan sát được theo runtime cùng profiler engine đang dùng. Khi đặt cạnh APM traces và runtime metrics, profile giúp đi từ một request chậm tới những phương thức đáng điều tra.

Bài học này hướng dẫn bật profiling cho ứng dụng Java/Spring Boot chạy trên JVM bằng Datadog Java SDK. Mô hình chính là `dd-java-agent.jar` trong JVM gửi dữ liệu qua Datadog Agent đã được cấu hình. Các lệnh dùng service `orders-api`, môi trường `dev` và application version `1.4.0` làm ví dụ.

## 1. Xác định phạm vi bật trước khi sửa cấu hình

Trước khi triển khai, trả lời bốn câu hỏi:

| Câu hỏi | Ví dụ đầu ra cần có |
| --- | --- |
| Profiling phục vụ điều tra gì? | Tìm đường gọi dùng nhiều CPU hoặc nơi tạo nhiều đối tượng |
| Bật cho tiến trình nào? | JVM của `orders-api`, không phải JVM build hoặc công cụ quản trị |
| Xác minh bằng tải nào? | Một luồng request thử có code nghiệp vụ nhận diện được |
| Giới hạn vận hành là gì? | Có baseline CPU/memory/latency và cách khôi phục |

Bật profiler không đồng nghĩa ứng dụng cần thêm một HTTP endpoint công khai hoặc một port quản trị mới. Trong mô hình của bài, mục tiêu là cấu hình instrumentation bên trong tiến trình và đường gửi tới Agent.

Nếu ứng dụng đã được nền tảng tự inject Java agent, xác định cơ chế đó đang quản lý SDK và cấu hình ở đâu. Không thêm một `-javaagent` thủ công thứ hai chỉ vì chưa thấy profile trên giao diện.

## 2. Phân biệt các thành phần trong đường dữ liệu

```text
Ứng dụng Java/Spring Boot
    └─ Datadog Java SDK trong JVM
          ├─ Automatic tracing
          ├─ Runtime metrics theo cấu hình
          └─ Continuous Profiler được bật
                   ↓
             Datadog Agent
                   ↓
             Datadog Profiles / APM
```

Profiler được phân phối trong Datadog SDK. Nếu ứng dụng đã dùng Java SDK cho APM, bước chính là bật profiling trên SDK đó; không cần tải thêm một agent khác chỉ để có tính năng cơ bản này. [Tài liệu Enabling the Profiler](https://docs.datadoghq.com/profiler/enabling/).

Trong mô hình qua Agent, API key và site được quản lý tại Agent. Không chép API key vào command line của ứng dụng chỉ để bật `DD_PROFILING_ENABLED`.

Dù cùng SDK, trace và profile vẫn là các loại dữ liệu khác nhau. Trace có thể đến được trong khi profile gặp lỗi khởi tạo hoặc upload; có profile cũng chưa chứng minh mọi request đều có trace được giữ để mở lại.

## 3. Kiểm tra compatibility của môi trường thật

Không chỉ ghi “Java 17” hoặc “Java 21”. Với profiling, cần biết cả patch version, JVM distribution, hệ điều hành, kiến trúc và tracer version.

Danh sách cần ghi:

```text
Application artifact và version
Java executable thực tế
JDK distribution + đầy đủ version
OS + kiến trúc máy/container
Datadog Java SDK version
Datadog Agent version
Cách truyền JVM options và biến môi trường
Cơ chế cấp tài nguyên CPU/memory
```

Các profile types và chức năng có yêu cầu phiên bản khác nhau. Bản hỗ trợ một tính năng cơ bản chưa chắc hỗ trợ đầy đủ allocation, live heap hoặc trace correlation. Đối chiếu ma trận theo môi trường thay vì áp một số phiên bản tối thiểu chung cho mọi tính năng. [Tài liệu Language and Library Versions for Profiler Features](https://docs.datadoghq.com/profiler/enabling/supported_versions/).

Chạy lệnh kiểm tra trong đúng môi trường của ứng dụng:

```bash
java -version
```

Terminal của người phát triển, service chạy nền và image container có thể dùng các Java executable khác nhau. Một runtime image được cắt bằng `jlink` cũng cần các module mà SDK/profiler yêu cầu; việc application JAR chạy được chưa chứng minh image đó đủ cho profiling.

GraalVM native image là một đường build/run riêng với yêu cầu riêng. Bài học này dùng ứng dụng chạy bằng JVM và không áp nguyên các bước đó cho native executable.

## 4. Chọn và quản lý artifact Java SDK

Nếu chưa có Java agent, chuẩn bị `dd-java-agent.jar` từ kênh phân phối chính thức theo hướng dẫn setup Java. Đặt ở đường dẫn mà user chạy ứng dụng đọc được, chẳng hạn:

```text
/opt/datadog/dd-java-agent.jar
```

Hoặc:

```text
C:\Observability\dd-java-agent.jar
```

Tên file không thể hiện phiên bản. Lưu tracer version cùng định danh artifact trong thông tin triển khai để tái lập và khôi phục.

Trong quy trình triển khai, ưu tiên artifact đã chốt phiên bản và đã kiểm tra trong môi trường phù hợp. Không để mỗi lần startup tự tải bản latest, vì việc đó gộp thay đổi SDK với thay đổi ứng dụng mà không có mốc kiểm soát rõ ràng.

Nếu đã có APM, xác nhận đang dùng đúng agent JAR đó và sửa cấu hình theo cơ chế hiện có. Không thêm dependency runtime `dd-java-agent` vào application classpath để thay cho option nạp agent của JVM. [Hướng dẫn Tracing Java Applications](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/).

## 5. Cấu hình tối thiểu bằng biến môi trường

Ví dụ Bash khi JVM và Agent có thể liên lạc qua loopback cùng host:

```bash
DD_SERVICE=orders-api \
DD_ENV=dev \
DD_VERSION=1.4.0 \
DD_PROFILING_ENABLED=true \
DD_TRACE_AGENT_URL=http://127.0.0.1:8126 \
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -jar /opt/orders/orders-api.jar
```

Các biến được đặt cho lần chạy trong ví dụ. Chúng có vai trò:

| Biến | Mục đích |
| --- | --- |
| `DD_SERVICE` | Danh tính logic của service |
| `DD_ENV` | Môi trường để lọc dữ liệu |
| `DD_VERSION` | Phiên bản ứng dụng đang chạy |
| `DD_PROFILING_ENABLED` | Yêu cầu bật profiler |
| `DD_TRACE_AGENT_URL` | Endpoint Agent theo mô hình kết nối đã chọn |

`DD_VERSION` là application version, không phải tracer version. Không dùng pod ID hoặc timestamp startup làm tên service, vì sẽ làm mỗi lần chạy xuất hiện như một service khác.

Địa chỉ `127.0.0.1` chỉ là ví dụ. Trong container ứng dụng riêng, loopback không tự trỏ tới container Agent hoặc host. Dùng endpoint thực sự có thể truy cập từ JVM và bảo đảm Agent được cấu hình nhận dữ liệu phù hợp.

Nếu có cấu hình profiling/upload riêng từ trước, đối chiếu giá trị hiệu lực với tài liệu của SDK đang dùng. Không giả định một biến vừa thêm luôn ghi đè tất cả nguồn cấu hình khác.

## 6. Cấu hình tương đương bằng JVM system properties

Có thể dùng system properties:

```bash
java \
  -javaagent:/opt/datadog/dd-java-agent.jar \
  -Ddd.service=orders-api \
  -Ddd.env=dev \
  -Ddd.version=1.4.0 \
  -Ddd.profiling.enabled=true \
  -Ddd.trace.agent.url=http://127.0.0.1:8126 \
  -jar /opt/orders/orders-api.jar \
  --server.port=8080
```

`-javaagent` và `-Ddd.*` là JVM options, nên nằm trước `-jar`. `--server.port=8080` trong ví dụ là Spring Boot argument, nên ở sau application JAR.

Khi cùng key có cả system property và biến môi trường, Java SDK ưu tiên system property. Ví dụ script còn `-Ddd.profiling.enabled=false` thì chỉ đặt `DD_PROFILING_ENABLED=true` ở một lớp ngoài có thể không đạt ý định. [Tài liệu Configuring the Java SDK](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

Chọn một nơi quản lý chính cho mỗi cấu hình. Ghi rõ ai sở hữu JVM command, ai cấp biến môi trường và nền tảng có inject option hay không. Điều này giúp tránh trạng thái “file cấu hình ghi true nhưng JVM thực tế đang chạy false”.

## 7. Ví dụ PowerShell

Với ứng dụng Windows chạy bằng JVM phù hợp và Agent trên cùng host:

```powershell
$jvmArguments = @(
    '-javaagent:C:\Observability\dd-java-agent.jar'
    '-Ddd.service=orders-api'
    '-Ddd.env=dev'
    '-Ddd.version=1.4.0'
    '-Ddd.profiling.enabled=true'
    '-Ddd.trace.agent.url=http://127.0.0.1:8126'
    '-jar'
    'C:\Apps\orders-api\orders-api.jar'
)

& java @jvmArguments
```

Mảng arguments giúp giữ ranh giới từng option và đường dẫn có dấu cách. Nếu ứng dụng chạy qua Windows service wrapper, cấu hình JVM options và môi trường trong đúng service wrapper; sửa session PowerShell không tự sửa tiến trình service đang chạy.

Lệnh bật có thể giống nhau về ý định, nhưng không nên kỳ vọng mọi profile type hoặc tích hợp trace có trên mọi OS. Datadog sử dụng các engine khác nhau tùy nền tảng và runtime; kiểm tra profile types thực sự được hỗ trợ cho máy đang chạy.

Không thấy một loại profile không đồng nghĩa profiler hoàn toàn không hoạt động. Trước tiên phân biệt “không có profile nào” với “có profile cơ bản nhưng thiếu loại cần dùng”.

## 8. IDE, startup script và container

### IDE

Đặt `-javaagent` và system properties vào VM options của cấu hình chạy ứng dụng. Các biến môi trường đặt trong cùng cấu hình. Không đặt chúng vào Program arguments rồi kỳ vọng JVM nạp agent.

Nếu IDE chạy bằng Maven/Gradle, xác định JVM nào thật sự chạy Spring Boot. Option đặt cho JVM build chưa chắc đã đến JVM ứng dụng được fork. Xác nhận command và log khởi tạo của ứng dụng.

### Startup script hoặc service manager

Đưa cấu hình vào nơi quản lý tiến trình hiện có và restart/rollout theo quy trình. `JAVA_OPTS` chỉ có tác dụng nếu launcher đọc nó; nó không phải cam kết rằng `java -jar` thuần sẽ tự dùng biến này.

Nếu dùng `JAVA_TOOL_OPTIONS` để nạp agent, kiểm tra agent đã xuất hiện ở command hoặc nền tảng inject hay chưa. Không nạp hai lần. Giới hạn biến vào đúng service để tránh profiler chạy ngoài ý định trong JVM con hoặc công cụ build.

### Container

Artifact phải tồn tại trong filesystem của container ứng dụng. Ví dụ đoạn Dockerfile:

```dockerfile
ARG JAVA_RUNTIME_IMAGE
FROM ${JAVA_RUNTIME_IMAGE}

WORKDIR /app
COPY target/orders-api.jar /app/orders-api.jar
COPY observability/dd-java-agent.jar /opt/datadog/dd-java-agent.jar

ENTRYPOINT ["java", "-javaagent:/opt/datadog/dd-java-agent.jar", "-jar", "/app/orders-api.jar"]
```

Truyền base image Java đã được duyệt qua `JAVA_RUNTIME_IMAGE` khi build. `observability/dd-java-agent.jar` là artifact đã chốt trong build context. User runtime cần đọc được cả hai JAR và có các quyền/thư mục runtime mà profiler sử dụng.

Khi triển khai, cấp `DD_PROFILING_ENABLED=true`, service/env/version và endpoint Agent từ cấu hình runtime. Với exec-form `ENTRYPOINT`, không giả định `$JAVA_OPTS` trong một phần tử JSON tự được shell nội suy.

## 9. Hiểu profiler engine mà không bật mọi cờ nâng cao

Cờ `DD_PROFILING_ENABLED=true` là điểm khởi đầu. Sau đó SDK chọn cơ chế thu phù hợp theo phiên bản và nền tảng. Datadog có engine profiler riêng và đường thu dựa trên JFR, với khả năng khác nhau.

Các yếu tố có thể ảnh hưởng dữ liệu thu được:

| Yếu tố | Cần xem gì |
| --- | --- |
| JDK distribution và patch | Profile type và tính ổn định được hỗ trợ |
| OS/kiến trúc | Native engine có khả dụng không |
| Collector và runtime behavior | Dữ liệu allocation/live heap và cách diễn giải |
| Chính sách container/host | Native library, cơ chế sampling và thư mục runtime |
| Tracer version | Engine, mặc định và các thay đổi đã phát hành |

Tài liệu troubleshooting Java mô tả engine, fallback và các tùy chọn thu chi tiết. Không bật tất cả allocation events hoặc cấu hình comprehensive trước khi kiểm chứng cấu hình cơ bản; mức chi tiết cao hơn có thể tăng overhead và kích thước dữ liệu. [Tài liệu Troubleshooting the Java Profiler](https://docs.datadoghq.com/profiler/profiler_troubleshooting/java/).

Nếu có cảnh báo engine không dùng được một cơ chế sampling, đọc thông điệp để biết ảnh hưởng là mất toàn bộ profiler, fallback hay giảm chất lượng một loại profile. Không đổi cấu hình kernel hoặc cấp quyền rộng cho mọi container chỉ vì thấy một cảnh báo chưa được phân loại.

## 10. Kiểm tra bốn tầng sau khi bật

### Tầng 1: Cấu hình đã tới đúng JVM

Xác nhận tiến trình ứng dụng thực sự có Java agent, application identity và cờ profiling hiệu lực. Ghi tracer version từ nguồn runtime đáng tin cậy, không chỉ từ tên file.

Một biến được đặt trong manifest hoặc terminal là cấu hình mong muốn. Bằng chứng runtime phải cho thấy JVM đang chạy đúng bản triển khai đã nhận cấu hình.

### Tầng 2: Profiler khởi tạo được

Quan sát startup log và các cảnh báo liên quan profiler. Câu chữ log thay đổi theo SDK, nên không dùng một dòng log duy nhất làm tiêu chí cho mọi phiên bản.

Nếu ứng dụng không khởi động, kiểm tra artifact, JVM compatibility và native/runtime prerequisites trước. Nếu ứng dụng chạy nhưng profiler không khởi tạo, tách lỗi này khỏi HTTP/JDBC instrumentation.

### Tầng 3: Có hoạt động để profile và gửi dữ liệu

Chạy một luồng thử an toàn đã có trong ứng dụng. Giữ tiến trình sống đủ lâu để vượt giai đoạn khởi tạo, thu mẫu và upload. Một process chạy rất ngắn rồi thoát có thể chưa tạo ra dữ liệu mà người học đang kỳ vọng.

Không cần gây CPU 100% hoặc tạo memory leak để kiểm tra profiler. Tải đại diện, có giới hạn và có mốc thời gian rõ sẽ hữu ích hơn một vòng lặp không kiểm soát.

### Tầng 4: Tìm được profile trên Datadog

Chọn đúng site, thời gian, service, môi trường và version. Giao diện Profiles cho phép tìm dữ liệu theo các chiều này và xem profile cụ thể. [Tài liệu Profile Visualizations](https://docs.datadoghq.com/profiler/profile_visualizations/).

Mở profile, kiểm tra metadata tương ứng với tiến trình thử và tìm một stack thuộc ứng dụng. “Có một profile cùng tên service” chưa chứng minh chính instance mới triển khai đã upload thành công nếu còn các instance khác.

## 11. Tạo workload xác minh có thể giải thích

Giả sử ứng dụng đã có một endpoint đọc dữ liệu demo không gây thay đổi trạng thái:

```bash
curl --fail http://127.0.0.1:8080/api/catalog/demo
```

Endpoint trên là ví dụ, phải thay bằng route thật của môi trường học tập. Gọi một số lần có kiểm soát hoặc dùng công cụ tạo tải đã được nhóm chọn, ghi lại cửa sổ chạy.

Một kế hoạch xác minh đơn giản:

| Giai đoạn | Mục đích |
| --- | --- |
| Khởi động và chờ sẵn sàng | Phân biệt startup với steady state |
| Tải nhẹ nền | Xác nhận ứng dụng hoạt động và profile về |
| Luồng nghiệp vụ đại diện | Tìm stack có ý nghĩa trong profile |
| Ngừng tải thử | So sánh phần có và không có hoạt động |

Chọn khoảng thử đủ để thu mẫu. Một phương thức rất ngắn, chỉ chạy một lần, có thể không nổi bật trong profile sampling. Việc không thấy riêng phương thức đó chưa chứng minh profiler hỏng.

Nếu muốn xác minh đường cấp phát bộ nhớ, trước hết biết runtime đang hỗ trợ profile type tương ứng. Đừng viết kịch bản allocation nặng rồi kết luận mất dữ liệu khi nền tảng chưa thu loại profile đó.

## 12. Đọc profile đầu tiên ở mức đủ để xác nhận

Sau khi profile xuất hiện, chưa cần tối ưu ngay. Hãy xác nhận:

- Service/env/version và host/container/process đúng với lần triển khai.
- Khoảng thời gian có giao với workload đã chạy.
- Có profile type được môi trường hỗ trợ.
- Stack có thể giải thích theo code hoặc thư viện thật.
- Không có dấu hiệu dữ liệu chỉ đến từ startup hoặc một process khác.

Các loại dữ liệu trả lời những câu hỏi khác nhau:

| Loại profile | Câu hỏi minh họa |
| --- | --- |
| CPU | Những đường gọi nào chiếm tài nguyên CPU được thu mẫu? |
| Allocation/allocated memory | Code nào tạo đối tượng/bộ nhớ trong cửa sổ quan sát? |
| Live heap khi được hỗ trợ | Những đối tượng được theo dõi nào còn sống sau thu gom? |
| Wall time khi được hỗ trợ | Những đường gọi nào hiện diện trong thời gian chạy/chờ của thao tác? |

Allocation không đồng nghĩa retained heap; cấp phát nhiều chưa chứng minh leak. CPU profile cũng không mô tả đầy đủ thời gian chờ I/O của một request. Kiểm tra định nghĩa loại profile đang chọn trước khi đọc độ rộng frame. [Tài liệu Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

Flame graph profile gộp các stack tương tự, không phải timeline chạy từ trái sang phải. Vì vậy, vị trí ngang không chứng minh phương thức A chạy trước B. [Hướng dẫn đọc profile đầu tiên](https://docs.datadoghq.com/getting_started/profiler/).

## 13. Nối profile với APM traces khi được hỗ trợ

Bật profiling cùng APM trên cùng tiến trình tạo cơ sở để đi từ span chậm tới dữ liệu code của tiến trình. Tuy nhiên, hỗ trợ correlation phụ thuộc nền tảng, engine, JDK và tracer.

Một ca kiểm tra:

1. Gọi endpoint thử trong cửa sổ đã có profile.
2. Tìm request tương ứng trong APM.
3. Mở phần profiling của span nếu tính năng được hỗ trợ.
4. Xác nhận profile/process cùng service và đúng khoảng thời gian.
5. Phân biệt dữ liệu chỉ của span với profile toàn tiến trình hoặc toàn khoảng thời gian được chọn.

Datadog mô tả các scope như span, span cùng children, khoảng thời gian span và full profile; chúng không có cùng phạm vi. Một phương thức có trong full profile có thể thuộc request khác chạy đồng thời. [Tài liệu Investigate Slow Traces or Endpoints](https://docs.datadoghq.com/profiler/connect_traces_and_profiles/).

Với custom span, cần scope activation/context đúng để profiler có thể gắn hoạt động với span theo cơ chế tích hợp. Một span chỉ được tạo rồi end mà không được activate trong khối công việc có thể thiếu quan hệ mong muốn.

Không bảo đảm Windows hoặc một engine fallback có cùng trace-to-profile workflow như Linux với engine phù hợp. Có profile cơ bản và có correlation sâu là hai tiêu chí cần xác minh riêng.

## 14. Đánh giá overhead bằng baseline và nhóm thử

Continuous Profiling được thiết kế để dùng liên tục trong môi trường được hỗ trợ, nhưng overhead thực tế phụ thuộc workload, runtime, engine và mức thu. Đo trên ứng dụng thay vì coi một tỷ lệ quảng bá là cam kết cho mọi hệ thống.

Trước khi bật rộng, ghi baseline:

| Nhóm số liệu | Ví dụ |
| --- | --- |
| Ứng dụng | Request rate, latency, error/timeout |
| CPU | Process/container CPU và throttling |
| Bộ nhớ | Heap, RSS/container memory và GC |
| Startup | Thời gian sẵn sàng, lỗi hoặc restart |
| Dữ liệu | Profile có về đều và đáp ứng câu hỏi điều tra không |

So sánh trong điều kiện traffic tương đương và sau warmup phù hợp. Nếu nhóm được bật profiler nhận nhiều request hơn nhóm đối chứng, CPU cao hơn không tự chứng minh profiler tạo ra toàn bộ chênh lệch.

Một phép chuẩn hóa có thể dùng trong ca thử:

```text
CPU time trên request = CPU time của phạm vi đo / request count tương ứng
```

Chỉ dùng khi nguồn CPU và request cùng phạm vi, cửa sổ cùng được thu đủ và đơn vị đã xác nhận. Vẫn giữ cả số tuyệt đối, vì tài nguyên tổng thể quyết định giới hạn vận hành.

Điều kiện mở rộng cần gồm hai phần: tác động ứng dụng chấp nhận được và profile có bằng chứng hữu ích. Một cấu hình ít overhead nhưng không có stack hoặc loại dữ liệu cần điều tra chưa đáp ứng mục tiêu.

## 15. Chẩn đoán khi chưa thấy profile

| Dấu hiệu | Điều nên kiểm tra |
| --- | --- |
| Không có trace lẫn profile | Agent JAR, JVM options, endpoint và trạng thái Agent |
| Có trace nhưng không có profile | Cờ profiling hiệu lực, compatibility, lỗi khởi tạo/upload |
| Profile xuất hiện dưới service/env khác | Các nguồn identity và system property ghi đè env |
| Chỉ một số instance có profile | Rollout, image, JDK, artifact và cấu hình theo từng nhóm |
| Có profile nhưng thiếu allocation/live heap/wall time | Profile type và engine có hỗ trợ trong môi trường đó không |
| Có profile cơ bản nhưng không liên kết trace | Prerequisites của correlation và context activation |
| Profile rất ít dữ liệu ứng dụng | Workload quá ngắn, process không nhận traffic hoặc filter thời gian sai |
| Lỗi native library/runtime file | Quyền, đường dẫn runtime, mount policy và khả năng engine |
| Cảnh báo perf/sampling trên Linux | Ảnh hưởng cụ thể, cơ chế fallback và chất lượng loại profile |
| Ứng dụng tăng overhead ngoài dự kiến | Event/template tùy chỉnh, workload và phiên bản SDK |

Nếu cần debug, bật trong phạm vi và khoảng thời gian đủ để lấy thông tin lỗi, rồi trở lại mức log vận hành. Không bật debug dài hạn trên mọi instance để thay cho việc khoanh vùng.

Chỉ thay một nhóm cấu hình mỗi lần khi có thể. Đổi JDK, tracer, profiler engine và toàn bộ event settings cùng lúc làm khó xác định nguyên nhân thành công hoặc thất bại.

## 16. Quản lý dữ liệu và cấu hình nâng cao

Profile có thể chứa tên phương thức, lớp, thread, metadata runtime và các thông tin khác tùy engine/event. Xem xét metadata mà ứng dụng đưa vào tên thread, system properties hoặc exception trước khi triển khai rộng.

Khi có yêu cầu giảm dữ liệu cụ thể, dùng cấu hình được hỗ trợ cho loại dữ liệu đó và xác minh profile sau thay đổi. Không coi tắt một event JFR là đã loại mọi metadata tương tự từ mọi engine.

Giữ bản cấu hình tối thiểu dễ hiểu:

```text
Bật/tắt profiling
Identity service/env/version
Artifact SDK đã chốt
Topology gửi tới Agent
Các override có lý do và chủ sở hữu
Phạm vi rollout và tiêu chí khôi phục
```

Tránh sao chép một template comprehensive từ ví dụ khác vào mọi ứng dụng. Bắt đầu từ cấu hình chuẩn phù hợp SDK, chỉ tăng mức chi tiết khi câu hỏi điều tra thực sự cần và có kiểm tra tác động.

## 17. Triển khai dần và khôi phục

Một quy trình thực tế:

1. Xác nhận compatibility và cấu hình trên môi trường thử.
2. Bật trên một nhóm instance có traffic đại diện.
3. Chứng minh profile về đúng process và đọc được stack nghiệp vụ.
4. Đo baseline/overhead, kiểm tra startup và lỗi ứng dụng.
5. Xác nhận trace correlation hoặc profile type chuyên biệt nếu chúng là mục tiêu.
6. Mở rộng từng nhóm và quan sát qua chu kỳ tải quan trọng.
7. Lưu artifact, cấu hình cùng bằng chứng để phục vụ lần nâng cấp tiếp theo.

Nếu cần tắt trong mô hình startup của bài, đổi `DD_PROFILING_ENABLED=false` hoặc system property tương ứng tại nguồn cấu hình có hiệu lực rồi restart/rollout theo quy trình. Giữ Java agent nếu vẫn cần tracing; tắt profiler và bỏ toàn bộ Java agent là hai thay đổi có phạm vi khác nhau.

Sau khôi phục, xác nhận ứng dụng và APM còn hoạt động đúng, profile mới không tiếp tục phát sinh ngoài ý định. Profile lịch sử vẫn có thể xuất hiện trong cửa sổ tìm kiếm, nên dùng thời điểm process mới chạy để phân biệt dữ liệu cũ với dữ liệu mới.

## 18. Bài thực hành

Chuẩn bị một Spring Boot application JAR đã chạy được với Datadog Java agent và một Agent có đường kết nối phù hợp.

Thực hiện:

1. Ghi đầy đủ JDK distribution/patch, OS/kiến trúc, tracer và Agent version.
2. Chọn một profile type cần xác minh và kiểm tra compatibility.
3. Bật profiler bằng env hoặc system property, cùng service/env/version rõ ràng.
4. Khởi động lại đúng JVM, xác nhận cấu hình và trạng thái khởi tạo.
5. Tạo workload có giới hạn từ một route nghiệp vụ thử đã có.
6. Tìm profile theo đúng process, thời gian và danh tính ứng dụng.
7. Nhận diện một stack thuộc code hoặc thư viện của luồng thử.
8. Nếu môi trường hỗ trợ, đi từ một span APM tới profile và giải thích phạm vi đang xem.
9. So sánh CPU/memory/latency với baseline, ghi giới hạn của phép thử.
10. Thực hành tắt profiling theo nguồn cấu hình đã chọn và xác nhận tracing vẫn hoạt động nếu được giữ lại.

Hoàn thành bài khi có thể chứng minh profiler đã được bật trong đúng tiến trình, dữ liệu tới Datadog đúng danh tính, profile có ích cho một câu hỏi cụ thể và tác động vận hành đã được đo trong phạm vi thử.