# Kiểm tra hỗ trợ JDK, framework và thư viện Java

Một ứng dụng Spring Boot khởi động được với Datadog Java tracer chưa chứng minh mọi request, truy vấn hoặc công việc bất đồng bộ đã được quan sát đúng. JDK có thể phù hợp nhưng một HTTP client chưa nằm trong phạm vi instrumentation; framework được hỗ trợ nhưng ứng dụng dùng một cách gọi đặc biệt; tracer mới hơn lại có điều kiện khác cho một tính năng runtime.

Kiểm tra hỗ trợ là kiểm tra **một tổ hợp triển khai cụ thể**: runtime Java, hệ điều hành và kiến trúc, phiên bản tracer, Spring Boot cùng framework thực sự được dùng, các thư viện và những khả năng Datadog cần bật.

Bài học cung cấp quy trình thu thập thông tin, đối chiếu yêu cầu và xác nhận bằng một ứng dụng lab. Nó không đưa ma trận phiên bản hiện thời vì phạm vi hỗ trợ thay đổi theo bản phát hành. Khi triển khai, dùng tài liệu tương thích cùng ghi chú phát hành chính thức của đúng sản phẩm và ghi ngày kiểm tra.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tương thích runtime, hỗ trợ instrumentation và mức sẵn sàng một tính năng.
- Lấy phiên bản từ tiến trình hoặc artefact thực tế thay vì chỉ file build.
- Lập inventory JDK, tracer, Spring Boot, framework và dependency quan trọng.
- Đối chiếu đúng integration HTTP, JDBC, messaging và async.
- Nhận diện khác biệt servlet/reactive, namespace API cùng mô hình runtime đặc thù.
- Thiết kế một phép thử xác nhận dữ liệu đầu cuối cùng hành vi ứng dụng.
- Ghi kết luận hỗ trợ có phạm vi và quản lý khi nâng cấp.

Bạn nên biết Java chạy trong JVM, Spring Boot quản lý nhiều dependency và Java agent được nạp vào tiến trình theo cơ chế tương ứng.

## 2. Ba nghĩa khác nhau của “hỗ trợ”

| Lớp | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| Runtime | Tracer có thể hoạt động trong tổ hợp JVM, hệ điều hành và kiến trúc này không? | Ma trận tương thích và yêu cầu của phiên bản tracer |
| Integration | Framework hoặc thư viện có được instrument cho thao tác cần dùng không? | Mục integration, version range và giới hạn theo cách sử dụng |
| Tính năng | Khả năng bổ sung cần dùng có hỗ trợ tổ hợp đó không? | Yêu cầu riêng của tính năng và phép thử đại diện |

Một JVM nạp được agent chỉ xác nhận một phần runtime. Một controller có server span không tự chứng minh JDBC client, queue consumer hoặc coroutine/async của ứng dụng cũng được bao phủ.

Tương tự, hỗ trợ APM không tự là hỗ trợ mọi tính năng bổ sung như profiling hoặc một cơ chế tự động hóa triển khai. Mỗi tính năng có điều kiện cần được kiểm tra riêng.

### “Chạy được trong lab” và “được hỗ trợ” bổ sung cho nhau

Một tổ hợp ngoài phạm vi hỗ trợ có thể vẫn khởi động hoặc tạo một ít spans. Điều đó không biến nó thành cấu hình được cam kết hỗ trợ.

Một tổ hợp nằm trong ma trận vẫn cần được thử với cách ứng dụng sử dụng thư viện, dữ liệu cùng tải đại diện. Ma trận không kiểm chứng thay cho code và cấu hình cụ thể của dự án.

## 3. Xác định mục tiêu quan sát trước khi lập danh sách

Viết những khả năng thật sự cần:

```text
Quan sát HTTP request đầu vào.
Thấy route template cùng trạng thái phản hồi.
Thấy lời gọi HTTP đi ra.
Thấy thao tác JDBC hoặc nguồn dữ liệu liên quan.
Nối context qua executor hoặc framework async.
Quan sát producer/consumer nếu dùng messaging.
Kết nối logs với trace nếu thuộc nhu cầu.
Quan sát runtime hoặc profiling nếu được chọn.
```

Không kiểm “Java được hỗ trợ” rồi coi mọi mục đều hoàn tất. Mỗi dòng cần một nguồn yêu cầu và một kịch bản chứng minh.

Nếu nhu cầu chỉ là traces HTTP đầu tiên, không bắt buộc bật tất cả tính năng khác. Thu hẹp mục tiêu giúp thử có kết quả rõ và kiểm soát dữ liệu cùng overhead.

## 4. Lập inventory của môi trường thực tế

Một bản ghi tối thiểu:

```text
Ứng dụng và môi trường.
JVM vendor, tên runtime và phiên bản đầy đủ.
Kiến trúc CPU cùng hệ điều hành.
Cách đóng gói: JAR, WAR, container hoặc mô hình khác.
Phiên bản dd-java-agent và nguồn artefact.
Spring Boot cùng Spring Framework được resolve.
Web stack: servlet, reactive hoặc cách khác.
HTTP server/client, database driver, pool, messaging client.
Cách dùng async hoặc những tính năng Java đặc thù.
Các agent/SDK khác cùng nạp.
Agent hoặc bộ thu nhận APM và đường gửi.
```

Giữ patch/update của Java, không chỉ major version. Khi điều tra vấn đề, hai JVM cùng major nhưng khác vendor hoặc update có thể có điều kiện khác cần đối chiếu.

### Build JDK có thể khác runtime JDK

Máy CI có thể biên dịch bằng một JDK, container chạy bằng runtime khác. Toolchain cùng cấu hình target bytecode cũng không tự chứng minh runtime thật đang dùng là gì.

Đối chiếu artefact và tiến trình triển khai. Không chỉ lấy `java -version` ở laptop rồi điền vào hồ sơ production.

## 5. Xác nhận Java đang được tiến trình sử dụng

Một kiểm tra cơ bản tại môi trường liên quan:

```powershell
java -version
```

Kết quả mô tả executable `java` mà shell hiện tại tìm được. Service, IDE hoặc container có thể dùng executable khác.

Nếu biết runtime được cấu hình cho ứng dụng, gọi đúng đường dẫn trong phạm vi được phép, chẳng hạn:

```powershell
& 'C:\path-to-runtime\bin\java.exe' -version
```

Đường dẫn là placeholder. Không có một vị trí Java cố định đúng cho mọi máy.

Trong container, có thể kiểm phiên bản từ đúng container ứng dụng bằng công cụ triển khai. Chọn đúng container nếu pod có nhiều thành phần.

### JDK và JRE khác nhu cầu công cụ

Một runtime có thể chạy ứng dụng nhưng không chứa mọi công cụ chẩn đoán hoặc biên dịch. Nhu cầu chạy tracer, dùng tính năng bổ sung và thực hiện một thao tác chẩn đoán là những yêu cầu khác nhau.

Không cài thêm toàn bộ toolchain lên production chỉ vì một lệnh kiểm tra không có. Xác định đúng công cụ cần thiết cùng phương án được nền tảng hỗ trợ.

### Image tag không thay bằng chứng runtime

Một tag image có thể thay đổi theo thời gian nếu không cố định nội dung. Ghi image digest hoặc thông tin artefact triển khai khi cần tái hiện, đồng thời kiểm phiên bản runtime thật.

Không dùng tên `latest` hoặc tên một image chung như bằng chứng phiên bản.

## 6. Kiểm tra tracer như một artefact riêng

Ghi:

- Phiên bản Java tracer được chọn.
- Nguồn phát hành chính thức và cách phân phối nội bộ.
- Checksum hoặc cơ chế xác minh artefact phù hợp.
- Đường dẫn JAR trong môi trường chạy.
- Cách nó được nạp vào JVM.
- Cấu hình những tính năng được bật.

Một file tên `dd-java-agent.jar` có thể chứa những phiên bản khác nhau ở hai máy. Tên file không đủ nhận diện nội dung.

### Cách nạp và thứ tự JVM

Một hình dạng lệnh minh họa:

```text
java -javaagent:/opt/observability/dd-java-agent.jar -jar app.jar
```

`-javaagent` phải được JVM nhận như tùy chọn, trước `-jar` cùng tên artefact hoặc trước main class theo cách chạy. Nếu đặt sai vị trí, nó có thể không được hiểu như tùy chọn nạp agent.

Đường dẫn và file phải tồn tại trong filesystem của tiến trình. Một JAR trên host không tự có trong container nếu chưa được cung cấp theo triển khai.

### Không dùng “mới nhất” làm kết luận tương thích

Tracer mới có thể chứa bản sửa cần thiết hoặc hỗ trợ bổ sung, nhưng lựa chọn phải dựa trên yêu cầu runtime cùng release notes. Runtime cũ cũng có thể cần đường nâng cấp riêng theo chính sách hỗ trợ.

Chọn phiên bản cụ thể cho phép thử và ghi mốc. Nếu nâng cấp, đánh giá lại những integration cùng hành vi liên quan.

## 7. Spring Boot là bộ tổ hợp dependency

Spring Boot cung cấp cơ chế cấu hình và quản lý phiên bản dependency. Tracer thường tương tác với những thành phần thực thi bên trong: Spring Framework, web server, client, driver hoặc framework async.

Vì vậy, một dòng trong file build chưa đủ:

```text
Spring Boot version X.
```

Cần biết các phiên bản đã được resolve và cách ứng dụng chạy.

### Override có thể thay tổ hợp mặc định

Một dự án có thể dùng Boot dependency management nhưng override Tomcat, Netty, HTTP client hoặc một driver. Khi đó, không suy ra toàn bộ dependency giống một ứng dụng Boot mặc định cùng version.

Kiểm tra dependency tree và artefact được đóng gói. Những thư viện runtime được đưa vào qua cơ chế khác cũng cần được xem xét.

### Servlet và reactive là những đường khác nhau

| Web stack | Thành phần cần xác nhận theo ứng dụng |
| --- | --- |
| Servlet | Framework web, servlet API, embedded hoặc external container và handler flow |
| Reactive | Framework reactive, server/client tương ứng, scheduler cùng cách context đi qua pipeline |
| Kết hợp hoặc tùy chỉnh | Đường request thực tế, những adapter và ranh giới không mặc định |

Một test servlet controller thành công không đại diện một reactive route nếu production dùng stack khác.

## 8. Đọc dependencies đã resolve

Với một dự án Maven có wrapper, một ví dụ lệnh xem dependency tree trong môi trường phát triển/lab là:

```powershell
.\mvnw.cmd dependency:tree
```

Lệnh có thể cần tải plugin hoặc dependency theo môi trường. Nó là thao tác kiểm dự án, không phải lệnh bắt buộc chạy trên máy production.

Nếu dùng Gradle hoặc hệ build khác, dùng công cụ báo dependency cùng configuration runtime tương ứng. Điều quan trọng là tập thư viện thực sự có mặt và cách chọn phiên bản, không phải tên công cụ.

### Artefact chạy có thể khác workspace

Một JAR Spring Boot thường chứa những thư viện được đóng gói theo cơ chế của nó. Với JDK có công cụ `jar`, có thể xem danh sách nội dung artefact trong môi trường kiểm tra:

```powershell
jar tf .\app.jar | Select-String 'BOOT-INF/lib/'
```

Tên `app.jar` là ví dụ. WAR, layered image hoặc mô hình đóng gói khác có cấu trúc riêng; đừng kết luận thiếu thư viện chỉ vì không có cùng đường `BOOT-INF/lib`.

Dependency tree mô tả build đang kiểm tra. Artefact cùng digest triển khai giúp nối nó với bản thực chạy. Cần biết cả hai khi giải quyết khác biệt giữa local và môi trường đích.

### Không cần đưa mọi output vào báo cáo

Trích những dependency liên quan mục tiêu cùng phiên bản, ghi nguồn bằng chứng. Kiểm tra thông tin nội bộ trước khi chia sẻ toàn bộ danh sách.

## 9. Đối chiếu đúng tài liệu cùng thời điểm

Với mỗi thành phần, tìm trong những nguồn chính thức áp dụng cho Java tracer:

- Yêu cầu runtime Java cùng hệ điều hành/kiến trúc.
- Danh sách framework và thư viện được instrument.
- Khoảng phiên bản hỗ trợ.
- Những giới hạn theo cách dùng hoặc tính năng.
- Release notes liên quan phiên bản tracer đã chọn.
- Yêu cầu riêng của khả năng bổ sung.

Ghi ngày cùng phạm vi kiểm tra. Một trang giới thiệu nói “hỗ trợ Java” không thay ma trận cho tổ hợp cụ thể.

### Đừng chỉ tìm một ô có chữ supported

Đọc những ghi chú đi kèm. Chúng có thể nói về phiên bản tối thiểu, integration cần bật, một mô hình chưa bao phủ hoặc điều kiện hệ điều hành riêng.

Không tự suy rằng version range có một đầu nghĩa là mọi bản trong tương lai đều đã được kiểm chứng. Nếu nguồn chưa rõ phiên bản đang dùng, ghi chưa xác nhận và tìm bằng chứng phù hợp.

### Chính sách hỗ trợ và kết quả thử cần ghi riêng

Có thể lập hai cột:

```text
Phạm vi hỗ trợ theo nguồn chính thức.
Kết quả thử của ứng dụng cụ thể.
```

Nhờ đó, một trace lab có dữ liệu không bị dùng để phủ nhận một giới hạn hỗ trợ đã biết, và một ô trong ma trận không bị dùng để bỏ qua lỗi cụ thể của ứng dụng.

## 10. Namespace API và thay đổi major cần được kiểm tra

Những thay đổi nền tảng như chuyển các API từ namespace `javax` sang `jakarta`, đổi major của framework hoặc server có thể ảnh hưởng cách instrumentation nhận diện lớp và ranh giới.

Không kết luận chỉ từ tên sản phẩm vẫn là Spring Boot hoặc Tomcat rằng integration tương đương giữa mọi major.

Kiểm tra:

- Framework cùng servlet API đang được dùng.
- Thư viện tương thích giữa những thành phần.
- Tracer hỗ trợ tổ hợp đó từ phiên bản nào theo nguồn đã xác nhận.
- Tên operation/resource hoặc thuộc tính có đổi theo instrumentation không.
- Các agent khác có hook cùng những lớp không.

### Ứng dụng cũng phải tương thích tự thân

Nếu dependency của ứng dụng đã xung đột trước khi thêm tracer, không xem mọi lỗi khởi động sau đó là do APM.

Giữ baseline không có thay đổi instrumentation trong môi trường thử phù hợp để phân biệt lỗi ứng dụng, cấu hình cùng tương tác agent.

Baseline đó là một phép kiểm soát có mục đích, không phải yêu cầu tắt quan sát trên production để thử.

## 11. Kiểm theo từng thư viện quan trọng

### HTTP server

Cần có server span đúng phạm vi, route template, method và kết quả theo integration. Route có tham số cần được chuẩn hóa để không tạo một resource cho mỗi entity.

### HTTP client

Kiểm tra thư viện thật cùng cách khởi tạo. Một wrapper, client tùy chỉnh hoặc cơ chế gọi khác có thể cần kiểm chứng riêng về spans và propagation.

### JDBC và connection pool

Driver, data access framework cùng pool là những lớp khác nhau. Một database span có thể đo những ranh giới cụ thể; không mặc định mọi thời gian acquire connection nằm trong nó.

Tính năng quan sát cơ sở dữ liệu sâu hơn, nếu cần, có yêu cầu khác với tracing lời gọi JDBC cơ bản.

### Messaging

Kiểm producer, consumer, client version, batching và context qua message theo mô hình hỗ trợ. API chấp nhận công việc không tự đo thời gian job hoàn tất.

### Async

Executor, future, reactive pipeline và cơ chế song song khác cần context đúng. Có spans HTTP chưa chứng minh scope không bị mất hoặc lẫn khi chuyển thread.

Một ma trận tổng hợp cần có những dòng này theo mục tiêu, không chỉ một dòng Spring Boot.

## 12. Runtime đặc thù cần câu hỏi riêng

Các mô hình như native image, AOT, custom runtime image, application server riêng hoặc những tính năng concurrency mới không nên được gộp với một JVM thông thường chỉ vì mã nguồn viết bằng Java.

Cần xác nhận:

```text
Cơ chế triển khai này có nạp Java agent theo cùng cách không?
Tính năng cùng phiên bản nào được hỗ trợ thực tế?
Có giới hạn đối với instrumentation hoặc profiling không?
Công cụ chẩn đoán cùng runtime metadata nào còn có?
Context đi qua mô hình concurrency này ra sao?
```

Không tuyên bố mọi mô hình đó được hỗ trợ hoặc không được hỗ trợ chỉ từ một kết quả nhớ cũ. Chọn tài liệu của đúng khả năng cùng phiên bản.

### Kiến trúc và môi trường hệ điều hành

Một tính năng dùng thành phần native có thể có điều kiện riêng về kiến trúc CPU, hệ điều hành hoặc thư viện nền. Hỗ trợ bytecode instrumentation không tự chứng minh những thành phần bổ sung có cùng ma trận.

Ghi rõ khi chỉ APM core được xác nhận còn một tính năng khác chưa có bằng chứng.

## 13. Nhiều Java agents hoặc SDK cần kiểm tra tương tác

Một JVM có thể đã nạp agent bảo mật, profiler, công cụ coverage hoặc một SDK tracing khác. Chúng có thể cùng tác động tới lớp, class loading, context hoặc export theo cơ chế riêng.

Cần ghi danh sách và thứ tự nạp theo cấu hình thực tế. Không coi thứ tự bất kỳ là tương đương trong mọi tổ hợp.

Những dấu hiệu cần kiểm tra:

- Span trùng cho cùng một HTTP thao tác.
- Nhiều root traces cho cùng công việc do context không thống nhất.
- Exception khi nạp hoặc transform lớp.
- Tăng overhead rõ so với baseline đại diện.
- Hai exporter gửi cùng dữ liệu ngoài thiết kế.

Nếu muốn dùng API OpenTelemetry cùng Datadog tracer hoặc một bridge, xác nhận mô hình tương tác được hỗ trợ. Không bật thêm toàn bộ một Java auto-instrumentation agent khác chỉ vì cần gọi vài API thủ công.

Giữ việc thay đổi từng phần có thể kiểm chứng để phân biệt nguồn vấn đề.

## 14. Lập ma trận tương thích có thể sử dụng

| Thành phần | Phiên bản thực tế | Khả năng cần dùng | Nguồn hỗ trợ/ngày kiểm | Kết quả lab |
| --- | --- | --- | --- | --- |
| JDK và vendor | Điền đầy đủ | Nạp tracer và chạy ứng dụng | Điền bằng chứng | Khởi động cùng chức năng nền |
| OS/architecture | Điền thực tế | APM và khả năng bổ sung đã chọn | Điền bằng chứng riêng | Kiểm chức năng tương ứng |
| Java tracer | Phiên bản artefact cụ thể | Bộ integration cần dùng | Release notes cùng yêu cầu | Không lỗi khởi tạo |
| Spring Boot/Framework | Phiên bản resolve | Handler và lifecycle | Mục framework phù hợp | Server spans đúng |
| Web server | Phiên bản thực tế | Request, route và lỗi | Mục integration | Request thử có dữ liệu |
| HTTP client | Phiên bản thực tế | Client span và propagation | Mục integration | Nối tới dịch vụ lab |
| JDBC/driver/pool | Phiên bản thực tế | Thao tác dữ liệu cần quan sát | Những yêu cầu liên quan | Spans và lỗi theo hợp đồng |
| Async/messaging | Phiên bản và cách dùng | Context cùng mốc hoàn tất | Mục hỗ trợ phù hợp | Thử chuyển luồng/message |

Không điền PASS chỉ vì chưa thấy lỗi. Phải ghi đã kiểm chứng khả năng nào.

### Kết luận nên có trạng thái rõ

- **Đã xác nhận:** có bằng chứng hỗ trợ và phép thử phù hợp mục tiêu.
- **Có điều kiện:** cần bật cấu hình, dùng phiên bản hoặc hoàn tất một yêu cầu cụ thể.
- **Chưa xác nhận:** thiếu bằng chứng về phạm vi hỗ trợ hoặc chưa thử đủ.
- **Không thuộc phạm vi hỗ trợ đã tra:** cần lựa chọn khác hoặc xác nhận chính thức phù hợp trước khi dựa vào nó.

Các trạng thái là cách ghi nhận nội bộ của bài học, không phải mã trạng thái sản phẩm Datadog.

## 15. Thiết kế ứng dụng thử đại diện

Chọn ứng dụng nhỏ nhưng có đúng những ranh giới quan trọng của hệ thực tế:

```text
Một HTTP route chuẩn.
Một route có tham số.
Một lời gọi HTTP tới dịch vụ lab khác nếu cần propagation.
Một thao tác database lab nếu thuộc mục tiêu.
Một nhánh exception hoặc kết quả lỗi có kiểm soát.
Một thao tác async nếu production dùng nó.
```

Không cần đưa toàn bộ production data vào lab. Dùng dữ liệu giả, dependency riêng và số request nhỏ trước khi đo tải đại diện.

### Các kết quả cần đối chiếu

| Phép thử | Bằng chứng |
| --- | --- |
| Khởi động | JVM nạp đúng tracer, không có lỗi ảnh hưởng chức năng |
| HTTP thành công | Server span đúng service/env/resource |
| HTTP lỗi | Error/status theo hợp đồng instrumentation |
| Route có ID | Resource không đổi theo từng ID ngoài ý định |
| Client→server | Context cùng quan hệ đúng giữa hai phía |
| Database | Span thao tác phù hợp và không lộ dữ liệu không cần thiết |
| Async | Parent/scope cùng thời điểm kết thúc đúng, không rò context |
| Song song | Những request độc lập không bị gộp trace ngoài ý định |

Không chỉ mở được trang service rồi coi ma trận mọi library đã hoàn tất.

## 16. Kiểm chứng đường dữ liệu riêng với compatibility

Sau khi tracer nạp đúng, vẫn cần:

```text
Ứng dụng tạo spans.
Tracer gửi tới đúng bộ thu nhận.
Agent nhận và chuyển tiếp.
Site cùng organization đúng.
Sampling và retention cho phép quan sát phần lab cần thử.
Người dùng tìm trong đúng env/service/time.
```

Nếu tracer báo không kết nối được Agent, đó có thể là địa chỉ, cổng hoặc topology, chưa phải JDK không hỗ trợ.

Nếu Agent nhận nhưng tìm lịch sử không có, kiểm tra ingestion cùng retention theo đúng chặng. Không nâng framework chỉ để sửa một query sai env.

### Container và localhost

Ứng dụng trong một container riêng không mặc định thấy Agent ở `localhost`. Cần địa chỉ hoặc socket theo mô hình triển khai.

Một request test từ host cũng chưa xác nhận JVM container có cùng DNS, mạng và trust. Kiểm tra từ đúng nơi tiến trình chạy.

Không công khai cổng APM rộng hơn cần thiết hoặc tắt xác minh TLS để làm phép thử có dữ liệu.

## 17. Overhead và chức năng ứng dụng phải cùng được đo

Một tổ hợp được hỗ trợ vẫn cần ngân sách phù hợp với workload. Đánh giá trên môi trường đại diện:

- Thời gian khởi động và khả năng nạp lớp.
- Latency, throughput cùng lỗi ứng dụng.
- CPU và bộ nhớ tiến trình.
- Queue/export hoặc lỗi instrumentation.
- Số spans cùng các thuộc tính phát sinh.
- Tài nguyên Agent và dữ liệu gửi.

Không đưa một tỷ lệ overhead chung như cam kết cho mọi ứng dụng. Chọn điều kiện đo và giữ workload tương đương trước/sau.

Nếu dữ liệu ít đi vì tracer không instrument một phần, mức tài nguyên thấp không tự là tối ưu thành công. Nếu nhiều spans do instrumentation trùng, tài nguyên tăng có thể là lỗi thiết kế tương tác thay vì giới hạn JDK.

Sampling có thể giảm xuất dữ liệu nhưng không bảo đảm mọi chi phí tạo span giảm cùng tỷ lệ. Kiểm từng mục tiêu riêng.

## 18. Khi gặp lỗi: phân loại trước khi đổi phiên bản

| Hiện tượng | Hướng kiểm tra ban đầu |
| --- | --- |
| JVM không mở được Java agent JAR | Đường dẫn, mount, quyền đọc, artefact và lệnh JVM |
| Tracer chưa có thông tin khởi tạo | Có thực sự được nạp vào đúng tiến trình không? |
| Lỗi transform hoặc class loading | Tương thích, dependency, nhiều agents và release notes |
| HTTP span có nhưng JDBC không có | Driver, thư viện truy cập, cách gọi cùng integration JDBC |
| Servlet lab đúng nhưng reactive flow thiếu | Web stack, integration reactive và context async |
| Trace tách ở thread pool | Context propagation cùng cách sử dụng executor |
| Cây có spans HTTP trùng | Nhiều cơ chế auto/manual instrumentation hoặc SDK chồng |
| Có spans nhưng Datadog không tìm được | Agent, site, organization, sampling, retention và query |
| Chỉ một số replica có dữ liệu | Runtime, artefact, cấu hình cùng rollout từng instance |

Không thay cùng lúc JDK, Boot, driver và tracer rồi kết luận một thành phần cụ thể đã sửa lỗi. Khi có thể, cô lập thay đổi trong lab cùng giữ bằng chứng trước/sau.

Nếu nguồn chính thức chưa xác nhận tổ hợp, ghi rõ trạng thái và điều cần xác minh thay vì dùng một lần khởi động thành công để xóa giới hạn đó.

## 19. Nâng cấp cần quản lý như thay đổi hợp đồng quan sát

Khi nâng JDK, Spring Boot, thư viện hoặc tracer:

1. Ghi tổ hợp hiện tại cùng những khả năng đang dùng.
2. Đối chiếu yêu cầu và release notes của tổ hợp mới.
3. Cập nhật inventory dependency resolve và artefact.
4. Chạy lại các kịch bản ranh giới quan trọng trong lab.
5. So service, operation, resource, lỗi và context trước/sau.
6. Đo chức năng cùng tài nguyên trong điều kiện đại diện.
7. Triển khai phạm vi nhỏ theo quy trình của tổ chức.
8. Xác nhận những replica đã nhận artefact cùng cấu hình.
9. Theo dõi dữ liệu và các tài sản phụ thuộc.

Một tracer mới có thể đổi tên hoặc ngữ nghĩa span theo integration. Dashboard cùng monitor dựa vào tên cũ có thể mất dữ liệu dù ứng dụng vẫn hoạt động.

Ghi mốc thay đổi để giải thích lịch sử. Những spans của thao tác trước đây chưa được instrument không tự xuất hiện lại sau khi nâng cấp.

## 20. Mẫu hồ sơ tương thích Java

```text
Ứng dụng / môi trường / owner:
Mục tiêu APM và tính năng bổ sung:

Runtime thực tế:
- Vendor và phiên bản Java đầy đủ
- OS và kiến trúc
- Image hoặc artefact cùng digest nếu có
- Cách khởi chạy

Tracer:
- Phiên bản, nguồn và xác minh artefact
- Cách nạp, cấu hình có hiệu lực
- Các Java agents hoặc SDK cùng tồn tại

Framework/dependencies:
- Spring Boot và Spring Framework resolve
- Servlet/reactive/server
- HTTP client
- Driver, data access và pool
- Messaging, async cùng runtime đặc thù

Nguồn hỗ trợ và ngày kiểm tra:
Giới hạn hoặc điều kiện đã biết:
Kịch bản lab cùng kết quả:
Bằng chứng trace đầu cuối:
Overhead và chức năng đã đo:
Query / dashboard / monitor phụ thuộc:
Kết luận theo từng khả năng:
Mốc cần đánh giá lại:
```

Mẫu không chứa API key, mật khẩu hoặc payload người dùng. Chỉ giữ những dữ liệu cần để tái hiện tổ hợp và kiểm tra kết luận.

## 21. Bài tập thực hành tư duy

Một dự án dùng Boot dependency management nhưng override HTTP client và database driver. CI dùng một JDK, image runtime dùng bản khác. Developer chạy servlet lab trên laptop thành công rồi kết luận production reactive được hỗ trợ đầy đủ. Trên production còn có một Java tracing agent khác.

Hãy trả lời:

1. Những phiên bản thực tế nào còn cần thu thập?
2. Vì sao Boot version không mô tả đủ dependency runtime?
3. Kết quả servlet lab chưa chứng minh những phần nào của reactive production?
4. Nhiều agents cần được kiểm tra những tương tác gì?
5. Cần đối chiếu tài liệu theo tracer cùng tính năng nào?
6. Những kịch bản lab đại diện nào xác nhận HTTP, database và async?
7. Nếu tracer nạp nhưng không kết nối Agent, có đủ cơ sở nói JDK không hỗ trợ không?
8. Ma trận nên ghi trạng thái nào cho một khả năng chưa có bằng chứng?

Bài làm đạt yêu cầu khi kiểm tổ hợp thực chạy, tách coverage với đường gửi và không dùng một phép khởi động làm bằng chứng mọi thư viện.

## 22. Tự kiểm tra

1. Runtime compatibility, integration support và khả năng tính năng khác nhau như thế nào?
2. Vì sao cần phiên bản Java đầy đủ cùng vendor, OS và kiến trúc?
3. `java -version` trong shell chưa tự mô tả tiến trình nào khác?
4. Dependency resolve và artefact deploy bổ sung bằng chứng cho nhau ra sao?
5. Những thay đổi servlet/reactive hoặc namespace API cần được kiểm riêng thế nào?
6. Runtime đặc thù và thành phần native có thể có điều kiện khác APM core ra sao?
7. Nhiều agents hoặc SDK có thể tạo lỗi coverage và context nào?
8. Một kết luận hỗ trợ cần có cả nguồn chính thức cùng phép thử ứng dụng ra sao?
9. Nâng cấp có thể ảnh hưởng tên spans và các downstream nào dù ứng dụng vẫn phục vụ được request?

Hãy trả lời bằng một tổ hợp runtime, tracer, framework và thư viện cụ thể. Kiểm tra tương thích có giá trị khi nó xác định rõ khả năng nào đã có bằng chứng, điều kiện nào còn phải đáp ứng và cách phát hiện thay đổi khi hệ Java được nâng cấp.
