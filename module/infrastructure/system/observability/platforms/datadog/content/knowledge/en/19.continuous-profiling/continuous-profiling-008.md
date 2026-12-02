# Phân biệt Datadog Profiler và JFR theo nền tảng

Một ứng dụng Java có thể bật cùng `DD_PROFILING_ENABLED=true` trên hai máy nhưng nhận được các loại profile hoặc khả năng liên kết trace khác nhau. Nguyên nhân không nhất thiết là cấu hình bị sai: Java SDK có nhiều cơ chế thu, còn lựa chọn và tính năng phụ thuộc hệ điều hành, JDK, phiên bản SDK cùng điều kiện runtime.

Bài học này phân biệt Datadog Profiler engine với Java Flight Recorder, đặt chúng trong sản phẩm Continuous Profiler và hướng dẫn kiểm tra theo nền tảng. Phạm vi chính là ứng dụng chạy trên JVM với `dd-java-agent.jar`; native image cần quy trình tương thích riêng.

## 1. Ba tên gọi nằm ở ba mức khác nhau

| Tên | Đang nói về gì? | Câu hỏi điển hình |
| --- | --- | --- |
| Datadog Continuous Profiler | Sản phẩm và luồng thu, gửi, tìm, phân tích profile | Profile có xuất hiện đúng service và thời gian không? |
| Datadog Profiler engine, thường gặp tên `ddprof` | Một engine thu dữ liệu bên trong Java SDK | Engine có nạp được và thu loại mẫu cần dùng không? |
| Java Flight Recorder, JFR | Cơ chế recording/events của JVM; cũng được SDK dùng làm đường thu | JVM có sự kiện và recording phù hợp không? |
| JDK Mission Control, JMC | Công cụ đọc và phân tích dữ liệu JVM/recording | Những event nào có trong recording và chúng nói gì? |

Trong giao tiếp, từ “profiler” có thể chỉ sản phẩm hoặc engine. Khi báo lỗi, nên ghi rõ “Continuous Profiler không có dữ liệu” hay “Datadog native engine không khởi tạo, đang kiểm tra fallback”. Hai phát biểu dẫn tới hai hướng điều tra khác nhau.

JFR là framework ghi dữ liệu chẩn đoán/profiling trong JVM; JMC và công cụ JDK có thể đọc dữ liệu đó. Một recording JFR tự tạo tại máy không tự trở thành profile đã upload lên Datadog. [Tài liệu công cụ chẩn đoán Java của Oracle](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html).

## 2. Đường dữ liệu chung và vị trí engine

Mô hình qua Datadog Agent:

```text
Ứng dụng Java chạy trên JVM
    ↓
Datadog Java SDK
    ├─ Engine thu phù hợp với nền tảng/runtime
    │    ├─ Datadog Profiler engine khi được hỗ trợ
    │    └─ JFR cho đường thu tương ứng/fallback
    ├─ Metadata service, env, version và context phù hợp
    └─ Uploader theo cấu hình
             ↓
        Datadog Agent
             ↓
        Continuous Profiler trên Datadog
```

Lựa chọn engine và lựa chọn nơi gửi dữ liệu là hai quyết định khác nhau. Đổi từ native CPU sampling sang JFR CPU sampling không tự chuyển ứng dụng sang agentless hoặc OTLP.

Cũng không nên hình dung mỗi JVM luôn dùng duy nhất một nguồn sự kiện cho tất cả loại dữ liệu. SDK có thể dùng cơ chế khác nhau theo profile type và runtime. Cần xác minh từng loại profile quan trọng, thay vì chỉ ghi một nhãn engine cho toàn bộ mọi dữ liệu.

Trong quy trình vận hành, giữ riêng:

```text
Cờ bật profiling
Engine/nguồn thu từng profile type
Cấu hình event hoặc threshold
Transport/upload
Khả năng phân tích và liên kết trên giao diện
```

## 3. Ma trận engine theo hệ điều hành

Theo tài liệu Java profiler hiện tại của Datadog:

| Hệ điều hành của JVM | Đường engine cần hiểu | Cách tiếp cận khi kiểm tra |
| --- | --- | --- |
| Linux | Datadog Profiler là engine mặc định trong môi trường phù hợp; JFR là đường fallback | Xác nhận engine đã dùng và lý do fallback nếu có |
| Windows | JFR là đường thu được liệt kê cho Java profiler | Kiểm tra profile types hỗ trợ thay vì ép bật native engine Linux |
| macOS | JFR là đường thu được liệt kê | Đối chiếu khả năng của đúng JDK/SDK, không suy toàn bộ từ Linux |

Datadog mô tả engine riêng trên Linux và JFR trên Windows, macOS cùng Linux fallback. Đây là ma trận sản phẩm cần kiểm tra lại khi nâng cấp, không phải quy luật bất biến của mọi profiler Java. [Tài liệu Profiler engines của Datadog](https://docs.datadoghq.com/profiler/profiler_troubleshooting/java/).

“Nền tảng” ở đây là môi trường của JVM đang được profile. Laptop Windows hoặc macOS chạy Docker với Linux containers không làm JVM trong container trở thành JVM Windows/macOS. Cần ghi OS, kernel/kiến trúc và runtime của container/VM thực tế.

Ngược lại, một JVM chạy trực tiếp trên Windows không có tính năng Linux chỉ vì ứng dụng cũng được deploy lên Linux ở production. Cùng source code không đồng nghĩa cùng khả năng profiling.

## 4. Đừng rút gọn compatibility thành một số Java major

Những chiều cần biết:

| Chiều | Vì sao cần ghi |
| --- | --- |
| OS và kiến trúc | Native components và cơ chế sampling có điều kiện riêng |
| JDK distribution | Các bản JVM có thể khác khả năng và mức support |
| JDK major cùng patch | Một profile type có thể yêu cầu patch cụ thể |
| Datadog Java SDK version | Engine, mặc định và tính năng thay đổi theo release |
| GC/runtime configuration | Một số loại dữ liệu có giới hạn theo collector/cấu hình |
| Image/module set | Custom runtime có thể thiếu thành phần JVM cần thiết |
| Container/host policy | Cơ chế kernel, native library và thư mục runtime có thể bị giới hạn |

Datadog phân biệt mức runtime tối thiểu với các yêu cầu profile types và tính năng. Có CPU profile không chứng minh allocation, live heap hoặc tích hợp trace đều sẵn sàng. [Tài liệu Supported Language and Tracer Versions](https://docs.datadoghq.com/profiler/enabling/supported_versions/).

Một bản ghi hữu ích:

```text
Java: đầy đủ distribution + major.minor.patch/build
SDK: phiên bản dd-trace-java thực sự nạp
Platform: OS + architecture của process
Runtime image: base image hoặc nguồn runtime đã chốt
Engine evidence: log/runtime metadata và event/profile quan sát được
```

Nếu chỉ lưu “Java 17, profiling true”, nhóm sẽ khó giải thích vì sao cùng cấu hình danh nghĩa lại cho kết quả khác.

## 5. So sánh theo câu hỏi điều tra

Thay vì hỏi “engine nào tốt hơn trong mọi trường hợp”, hãy hỏi engine hiện có có đáp ứng câu hỏi vận hành không:

| Nhu cầu | Điều phải xác minh |
| --- | --- |
| Tìm code dùng nhiều CPU | CPU source, chất lượng stack và workload đại diện |
| Tìm phần chậm do chạy/chờ | Wallclock/timeline và loại sự kiện hỗ trợ |
| Tìm nơi tạo nhiều đối tượng | Allocation support, đơn vị và kiểu lấy mẫu |
| Tìm đối tượng sống lâu | Live heap/retained-data support cùng giới hạn |
| Phân tích theo endpoint | Cơ chế endpoint context và engine có hỗ trợ không |
| Đi từ span tới code | Trace-to-profile prerequisites và scope thực tế |
| Phân tích JVM events chi tiết | Recording chứa những event nào và công cụ đọc tương ứng |

Trong Java, tài liệu setup liệt kê các profile types khả dụng theo nền tảng và JDK. Ví dụ danh sách Windows không nên được xem là bản sao của danh sách Linux; các yêu cầu cụ thể cần đối chiếu trước khi đặt tiêu chí nghiệm thu. [Tài liệu bật profiler theo nền tảng](https://docs.datadoghq.com/profiler/enabling/).

Điều này giúp tránh một lỗi phổ biến: coi thiếu wallclock hoặc live heap trên một môi trường không hỗ trợ là lỗi upload toàn bộ profiling.

## 6. CPU profiling: cùng câu hỏi, khác nguồn mẫu

Cả hai đường thu có thể cung cấp thông tin giúp tìm code sử dụng CPU, nhưng cơ chế sampling và event có thể khác. Với engine Linux, điều kiện của cơ chế kernel và fallback ảnh hưởng chất lượng dữ liệu; với JFR, kết quả gắn với khả năng/events của JVM cùng cấu hình recording.

Khi so sánh:

- Giữ cùng profile type và phạm vi process/workload.
- Kiểm tra sample weight/đơn vị mà giao diện biểu diễn.
- Phân biệt self với inclusive cost.
- Đối chiếu CPU process/container để biết tổng mức sử dụng.
- Ghi việc đổi engine như một thay đổi của phép đo.

Ví dụ một stack giảm từ 40% xuống 25% sau khi đổi engine chưa đủ chứng minh code đã nhanh hơn. Có thể thay đổi nguồn mẫu, coverage hoặc cách phân bố stack. Cần so sánh giá trị tuyệt đối và request performance trong điều kiện tương đương.

Không coi profile là một bộ đếm chính xác số lần gọi mọi method. Một đường gọi ngắn có thể có ít mẫu; thiếu frame cần được xem cùng lượng dữ liệu và điều kiện thu.

## 7. Wallclock và JFR duration events không phải một phép đo duy nhất

Wallclock profile giúp xem đường gọi trong thời gian thực thi/chờ theo cơ chế được hỗ trợ. JFR cũng có nhiều duration events cho hoạt động JVM hoặc thư viện. Sự tồn tại của duration events không tự làm chúng tương đương một wallclock profile có cùng coverage và context.

Ví dụ:

```text
Request 900 ms
├─ CPU thực thi logic
├─ Chờ connection
├─ Chờ network/database
└─ Hoạt động runtime khác
```

Muốn điều tra 900 ms, cần biết nguồn hiện tại quan sát được phần nào và có liên kết tới request nào. Một CPU profile có thể không nổi bật ở phần chờ; một event chờ có threshold có thể bỏ qua những đoạn ngắn; một profile toàn process có thể chứa công việc của request khác.

Không thấy một loại event không có nghĩa thời gian tương ứng bằng 0. Ghi giới hạn nguồn dữ liệu trước khi dùng nó để loại trừ giả thuyết.

## 8. Allocation, live heap và GC phải được phân biệt

Ba khái niệm:

| Loại dữ liệu | Câu hỏi |
| --- | --- |
| Allocation/allocated memory | Code đã tạo bao nhiêu đối tượng hoặc bytes trong khoảng quan sát? |
| Live heap theo cơ chế profiling | Đối tượng được theo dõi nào vẫn còn sống theo phép đo? |
| GC/runtime metrics/events | JVM thu gom bộ nhớ như thế nào và có áp lực gì? |

Một đường allocation dựa trên native events và một đường dựa trên JFR events có thể khác về support, mặc định, weighting và metadata. Không dùng cùng tên biểu đồ để suy rằng số raw events của hai bên có ý nghĩa tương đương.

Định nghĩa allocated memory bao gồm đối tượng có thể đã được thu hồi. Live heap không phải tổng allocation, và một profile heap sampling không phải heap dump đầy đủ. [Tài liệu Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

Khi thiếu một loại memory profile:

1. Xác nhận JDK patch và SDK support.
2. Xác nhận profile type có được bật hoặc tự vô hiệu hóa do giới hạn runtime không.
3. Kiểm tra engine/fallback của riêng loại đó.
4. Đối chiếu runtime metrics để tránh nhầm “không có profile” với “không có áp lực memory”.

Không ép bật những sự kiện đã bị vô hiệu hóa vì giới hạn tương thích chỉ để làm bảng tính năng giống máy khác. Nâng cấp hoặc chọn đường thu phù hợp phải đi cùng kiểm chứng vận hành.

## 9. Tách endpoint profiling và trace correlation khỏi profile cơ bản

Có CPU/allocations trên giao diện là một mức khả năng. Phân nhóm theo endpoint hoặc đi từ một span cụ thể tới code là mức khác, cần context cùng support của engine.

Datadog có prerequisites riêng cho tích hợp tracing/profiling. Endpoint profiling của Java được tài liệu mô tả là cần Datadog profiler engine, không hỗ trợ bằng JFR theo cùng cách đó. Kiểm tra mục tính năng cụ thể thay vì suy từ việc dữ liệu đã upload. [Tài liệu Investigate Slow Traces or Endpoints](https://docs.datadoghq.com/profiler/connect_traces_and_profiles/).

Vì vậy, ba tiêu chí nên được ghi riêng:

```text
Profile cơ bản có về đúng process không?
Có phân tích theo endpoint được không?
Có liên kết từ span/trace theo phạm vi cần dùng không?
```

Một profile toàn process đúng thời gian có thể chứa nhiều request và background tasks. Khi mở từ trace, xác nhận đang xem dữ liệu giới hạn cho span, span cùng children hay toàn khoảng thời gian/process; đừng mặc định mọi frame đều do request đó tạo ra.

Với custom spans, quản lý scope/context đúng vẫn cần thiết. Đổi engine không sửa được lỗi propagation khiến công việc thực tế không gắn với span mong muốn.

## 10. Bật profiling chung trước, chỉ override engine khi có lý do

Cấu hình khởi đầu trong mô hình qua Agent:

```bash
DD_SERVICE=orders-api \
DD_ENV=dev \
DD_VERSION=1.4.0 \
DD_PROFILING_ENABLED=true \
DD_TRACE_AGENT_URL=http://127.0.0.1:8126 \
java -javaagent:/opt/datadog/dd-java-agent.jar \
  -jar /opt/orders/orders-api.jar
```

Endpoint loopback giả định JVM truy cập được Agent tại đó. Trong container hoặc môi trường từ xa, dùng topology thực tế. Lệnh vẫn cần được đối chiếu compatibility trước khi chạy.

Cờ tổng `DD_PROFILING_ENABLED` và các cờ `DD_PROFILING_DDPROF_*` không cùng cấp ý nghĩa:

| Nhóm cấu hình | Ý định |
| --- | --- |
| Bật profiler tổng | Cho phép luồng Continuous Profiling hoạt động |
| Bật/tắt native engine | Điều khiển đường thu Datadog engine trong môi trường hỗ trợ |
| Bật/tắt CPU/wall/allocation của native engine | Điều khiển một loại thu cụ thể |
| Event/template JFR | Điều chỉnh các sự kiện ở đường JFR tương ứng |
| Upload URL/transport | Điều khiển nơi gửi dữ liệu, không phải loại mẫu |

Một cờ engine không thể tạo support native engine trên OS chưa được hỗ trợ. Một cờ tắt native implementation cũng không đồng nghĩa đã tắt mọi nguồn dữ liệu cùng chủ đề nếu còn fallback.

Chọn cấu hình theo tài liệu của phiên bản SDK đang triển khai. Không sao chép tất cả các cờ engine từ một bài troubleshooting rồi coi đó là cấu hình tối thiểu.

## 11. Ví dụ đổi riêng nguồn CPU để chẩn đoán trên Linux

Trong một môi trường Linux/SDK hỗ trợ tùy chọn, có thể thử đường CPU JFR bằng system property được Datadog mô tả:

```bash
java \
  -javaagent:/opt/datadog/dd-java-agent.jar \
  -Ddd.service=orders-api \
  -Ddd.env=profiling-lab \
  -Ddd.version=1.4.0 \
  -Ddd.profiling.enabled=true \
  -Ddd.profiling.ddprof.cpu.enabled=false \
  -jar /opt/orders/orders-api.jar
```

Đây là phép thử có mục đích, không phải khuyến nghị cấu hình cho mọi Linux JVM. Ý định là thay đường CPU native trong cấu hình được hỗ trợ; không tuyên bố toàn bộ profiler đã tắt hoặc tất cả profile types đều chuyển nguồn giống nhau.

Trước và sau thử, ghi:

```text
SDK/JDK không đổi
Workload cùng loại và cùng mức
Thời điểm restart/hiệu lực cấu hình
Bằng chứng nguồn CPU đang sử dụng
Profile types còn lại
CPU/memory/latency và lỗi ứng dụng
```

Nếu chỉ đổi cờ rồi xem profile tổng hợp gộp cả trước/sau, sẽ khó xác nhận dữ liệu nào thuộc lần chạy nào. Chọn cửa sổ hoặc process identity của từng lần chạy rõ ràng.

Các tên cờ và phạm vi engine được mô tả trong phần cấu hình/troubleshooting Java profiler; kiểm tra support trước khi dùng chúng để thử nghiệm. [Tham chiếu cấu hình Java SDK](https://docs.datadoghq.com/tracing/trace_collection/library_config/java/).

## 12. Phân biệt JFR engine với file recording và JMC

Một file `.jfr` là artifact recording; nó không tự chứng minh mọi dữ liệu trong đó đều do engine JFR CPU sampling tạo ra. Trong hệ sinh thái profiler, recording có thể chứa các loại event khác nhau, bao gồm event có namespace của Datadog khi được ghi bằng đường tương ứng.

Ví dụ các tên event cần phân biệt khi kiểm tra nguồn:

```text
jdk.ExecutionSample
Datadog-specific events trong recording khi được hỗ trợ
Các sự kiện JVM khác được bật bởi cấu hình recording
```

Không chỉ nhìn phần mở rộng file rồi kết luận engine. Dùng metadata, event types và cấu hình runtime cùng nhau.

JFR standalone cũng có thể ghi bằng công cụ JDK hoặc API, rồi được phân tích trong JMC. Nó có lifecycle và settings riêng. Cấu hình recording của JDK như `default.jfc` và `profile.jfc` kiểm soát event thu; tên “profile” ở đây không phải cờ bật Continuous Profiler của Datadog. [Tài liệu Flight Recorder Configurations](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-configurations.html).

Không mở thêm nhiều recording với event settings nặng trong lúc Continuous Profiler đang chạy mà không đánh giá tác động. Mục tiêu chẩn đoán có thể cần một recording bổ sung, nhưng phải biết nó thêm gì, chạy bao lâu và lưu ở đâu.

## 13. Xác minh engine bằng một chuỗi bằng chứng

Đừng dựa vào một dấu hiệu duy nhất như biến env, tên file hoặc việc thấy flame graph.

| Bằng chứng | Chứng minh được gì? | Chưa chứng minh được gì? |
| --- | --- | --- |
| Cấu hình mong muốn | Nhóm định bật hoặc chọn đường nào | JVM đã nhận đúng và khởi tạo thành công |
| Runtime/startup log | SDK thấy cấu hình và báo trạng thái tương ứng | Upload và mọi profile type đều hoạt động |
| Profile metadata | Dữ liệu đến từ process/version/time nào | Nguồn của mọi event nếu metadata không chứa thông tin đó |
| Event/profile types | Có các tín hiệu tương ứng trong dữ liệu | Mọi tính năng chuyên sâu đều khả dụng |
| Kiểm thử workload | Có stack/code mong đợi và loại dữ liệu hữu ích | Đại diện cho mọi traffic production |

Một bản ghi kiểm chứng tốt gồm cấu hình đã áp dụng, thông tin runtime, thời gian chạy và profile cụ thể. Nếu phải báo fallback, ghi loại profile chịu ảnh hưởng và thay đổi coverage/chất lượng đã thấy.

Trong môi trường có nhiều instance, kiểm tra theo nhóm OS/JDK/SDK. Một profile thành công của instance Linux không thay cho xác minh một instance Windows cùng service.

## 14. Các khác biệt triển khai dễ bị bỏ sót

### Linux container trên máy phát triển khác OS

Xác định JVM chạy trong Linux VM/container nào, CPU/memory limit và filesystem/runtime policy của nó. Không dùng OS của giao diện desktop để chọn ma trận engine.

### Native library và thư mục runtime

Cơ chế engine có thể cần tạo/đọc native library hoặc file runtime ở nơi phù hợp. Nếu bị chặn, xác định đường dẫn, user và policy cụ thể. Không cấp quyền rộng toàn máy hoặc tắt chính sách host chỉ để bỏ một cảnh báo chưa được hiểu.

### Kernel sampling và fallback

Một hạn chế của cơ chế CPU sampling có thể làm đổi chất lượng hoặc cơ chế thu. Phải đọc ảnh hưởng cụ thể, không gộp mọi cảnh báo thành “không có profiling”.

### Runtime image bị cắt module

Ứng dụng có thể chạy bình thường nhưng thiếu thành phần cần cho đường JFR hoặc SDK. So sánh image/JDK thực tế thay vì chỉ so application JAR.

### Nâng cấp JDK hoặc SDK

Mặc định và đường engine có thể thay đổi. Ghi upgrade như một thay đổi đo lường, tái xác nhận profile types và thiết lập baseline mới nếu cần.

## 15. So sánh dữ liệu giữa các nền tảng có giới hạn rõ

Không nên đánh giá một bản code nhanh hơn chỉ vì profile từ laptop có ít allocation samples hơn production. Các khác biệt có thể gồm:

- Workload và kích thước dữ liệu.
- Engine và kiểu sampling.
- CPU architecture, core/limit và scheduler.
- JDK patch, GC, warmup/JIT.
- Event settings, threshold và thời gian recording.

Khi có thể, kiểm chứng performance trên môi trường gần nơi triển khai với cùng loại profile. Nếu cần so sánh chéo engine, dùng kết quả như bằng chứng định hướng và bổ sung metrics ứng dụng/host đã chuẩn hóa.

Ví dụ cùng một thao tác tính giá có thể hiện stack tương tự ở hai nền tảng. Điều đó giúp khoanh vùng code để đọc. Nhưng tỷ trọng 30% và 45% không tự là bằng chứng thao tác đã tốn thêm 50% CPU, vì mẫu số và phép đo có thể khác.

Báo cáo nên viết: “Cả hai môi trường đều chỉ ra đường tính giá đáng điều tra; mức chênh tài nguyên cần được xác nhận bằng workload và nguồn đo tương đương.”

## 16. Chọn đường thu từ yêu cầu vận hành

| Bối cảnh | Quyết định cần xem xét |
| --- | --- |
| Linux service cần phân tích endpoint/latency sâu | Xác minh Datadog engine và prerequisites cho tính năng mục tiêu |
| Windows hoặc macOS development | Dùng đường được hỗ trợ, chấp nhận ma trận profile types tương ứng |
| Linux có native-engine issue | Kiểm tra fallback và thử có kiểm soát để cô lập vấn đề |
| Điều tra một JVM event cụ thể | Xem recording/event settings và công cụ JDK phù hợp |
| Quy định yêu cầu dữ liệu cục bộ | Thiết kế workflow recording riêng; không mặc định đã upload |
| Di chuyển production sang platform khác | Đánh giá lại khả năng profiling như một phần migration |

Không thay cả pipeline chỉ vì thiếu một chức năng trên máy phát triển nếu chức năng đó đã có đường hợp lệ ở môi trường triển khai. Ngược lại, không xem một giới hạn nền tảng là chuyện nhỏ nếu quy trình trực sự cố đang phụ thuộc trực tiếp vào tính năng đó.

Phân biệt “đủ để phát triển”, “đủ để điều tra sự cố” và “đạt yêu cầu vận hành production” bằng các ca kiểm chứng, thay vì bằng tên engine.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| Continuous Profiler và JFR luôn là hai sản phẩm loại trừ nhau | SDK có thể dùng JFR trong luồng profiling của Datadog |
| Có `.jfr` nghĩa chắc chắn chỉ dùng JFR CPU engine | File format và nguồn event là hai góc khác nhau |
| Profiling true nghĩa native engine đã chạy | Cờ tổng cần được đối chiếu runtime/engine evidence |
| Linux, Windows và macOS có cùng profile types | Kiểm tra ma trận theo OS/JDK/SDK |
| Laptop Windows chạy container thì JVM luôn là Windows | Xem OS của môi trường JVM thực tế |
| Bật cờ native engine sẽ tạo support trên mọi OS | Cấu hình không thay được giới hạn nền tảng |
| Đổi CPU engine là tắt mọi profiling | Cần xem từng loại thu và fallback |
| Tắt một native live-heap implementation là tắt mọi live heap | Phân biệt cờ loại dữ liệu tổng với cờ engine riêng |
| JFR event chờ giống hoàn toàn wallclock profile | Coverage, threshold và context có thể khác |
| CPU profile có nghĩa endpoint profiling cũng dùng được | Tính năng có prerequisites riêng |
| Không có profile chuyên biệt là upload hỏng | Có thể chỉ thiếu support của loại đó |
| So sánh phần trăm giữa hai engine là đo tốc độ code | Cần cùng workload và nguồn đo tương đương |

## 18. Bài thực hành

Chọn một Java service thử nghiệm có thể chạy trên một nền tảng thực tế. Nếu có hai nền tảng, dùng cùng một luồng nghiệp vụ để so sánh; nếu chỉ có một, tập trung chứng minh đường thu của môi trường đó.

Thực hiện:

1. Ghi OS/architecture của JVM, JDK đầy đủ, SDK và Agent version.
2. Tra ma trận engine cùng profile types cho tổ hợp này.
3. Bật profiling bằng cấu hình chung và chạy workload có giới hạn.
4. Thu runtime/log evidence rồi tìm profile đúng process và cửa sổ thử.
5. Ghi profile types thực sự có và những tính năng chưa được chứng minh.
6. Thử đi từ một span tới profile hoặc phân tích endpoint nếu môi trường hỗ trợ.
7. Nếu có lý do chẩn đoán trên Linux, đổi riêng đường CPU theo tùy chọn được hỗ trợ, restart và xác minh lại.
8. So sánh profile cùng metrics ứng dụng, ghi mọi khác biệt về nguồn đo.
9. Giải thích một trường hợp fallback và một trường hợp thiếu tính năng theo platform.
10. Viết tiêu chí chọn đường thu cho môi trường triển khai của nhóm.

Bài thực hành đạt mục tiêu khi có thể nói rõ sản phẩm nào nhận dữ liệu, engine/nguồn nào tạo tín hiệu đang xem, nền tảng đặt giới hạn gì và những kết luận nào có thể rút ra từ profile đó.