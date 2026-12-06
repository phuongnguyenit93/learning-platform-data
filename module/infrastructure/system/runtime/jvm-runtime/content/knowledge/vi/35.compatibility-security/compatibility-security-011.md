# Lập kế hoạch chuyển đổi, quay lui và kiểm chứng sau triển khai

Nâng cấp JDK, thay đổi thư viện, bật cấu hình TLS mới hoặc chuyển một dịch vụ sang môi trường runtime khác đều có thể tạo ra khác biệt chỉ xuất hiện khi chạy production. Build thành công và unit test pass là điều kiện cần, nhưng chưa đủ để chứng minh hệ thống tương thích, an toàn và có thể phục hồi.

Một kế hoạch chuyển đổi tốt phải trả lời được bốn câu hỏi: hệ thống hiện đang phụ thuộc vào điều gì; thay đổi có thể ảnh hưởng những hợp đồng nào; làm sao triển khai theo từng bước với phạm vi rủi ro nhỏ; và nếu có lỗi thì quay lui hoặc tiến tới bản sửa an toàn bằng cách nào. Kiểm chứng sau triển khai phải đo cả kỹ thuật lẫn nghiệp vụ, vì một process khởi động thành công vẫn có thể lỗi TLS, sai encoding, không đọc được dữ liệu cũ, xử lý chậm hoặc tạo ra kết quả sai.

Đặc biệt, rollback không đơn giản là đưa binary cũ trở lại. Binary cũ phải tương thích với schema, message, cache, session, file và cấu hình mà phiên bản mới đã tạo ra. Nếu migration dữ liệu không tương thích ngược, việc rollback ứng dụng có thể làm sự cố nghiêm trọng hơn. Vì vậy, cần thiết kế khả năng tương thích giữa phiên bản cũ và mới trước khi triển khai, dùng chiến lược expand-contract cho thay đổi dữ liệu, và chỉ loại bỏ hợp đồng cũ sau khi không còn consumer nào phụ thuộc.

Bài học thuộc chương **Tương thích và bảo mật** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Lập inventory các thành phần và hợp đồng có thể bị ảnh hưởng khi chuyển đổi.
- Phân biệt source compatibility, binary compatibility, behavioral compatibility và operational compatibility.
- Đánh giá thay đổi JDK, class-file version, API, module system, dependency và native library.
- Kiểm tra TLS, certificate, provider, thuật toán mật mã và secret configuration.
- Thiết kế test matrix theo JDK, OS, architecture, container và dependency.
- Lập kế hoạch expand-contract cho database, message schema và API.
- Chọn rolling, canary hoặc blue-green rollout theo đặc tính hệ thống.
- Xác định điều kiện rollback và giới hạn của rollback sau migration dữ liệu.
- Kiểm chứng startup, readiness, business correctness, security và performance sau deploy.
- Dùng metric, log, JFR, GC log và trace để quyết định tiếp tục, dừng hoặc quay lui.
- Ghi lại runbook và bằng chứng để có thể tái lập quyết định triển khai.

## 1. Chuyển đổi là thay đổi một hệ thống, không chỉ thay một binary

Một dịch vụ JVM chạy trong một môi trường gồm nhiều lớp:

~~~text
Traffic / Clients
       |
       v
API, protocol and data contracts
       |
       v
Application code
       |
       v
Frameworks and dependencies
       |
       v
JDK / JVM / GC / Security providers
       |
       v
OS / Container / CPU architecture
       |
       v
Database, queues, certificates and external services
~~~

Thay đổi ở một lớp có thể ảnh hưởng lớp khác. Ví dụ:

- Nâng JDK có thể thay đổi API, verifier, default charset, TLS behavior hoặc garbage collector.
- Nâng framework có thể kéo theo dependency transitive và thay đổi logging, serialization hoặc connection pool.
- Đổi container base image có thể thay CA certificates, libc, timezone database hoặc native library.
- Thay certificate hoặc security policy có thể khiến client cũ không bắt tay TLS được.
- Thay message schema có thể làm consumer cũ không đọc được message do producer mới phát ra.

### Xác định phạm vi trước khi chọn cách rollout

Hãy viết rõ:

- Thành phần nào thay đổi.
- Thành phần nào giữ nguyên.
- Consumer và producer nào tương tác với phiên bản mới.
- Dữ liệu nào được đọc, ghi hoặc migrate.
- Có thay đổi network, TLS, identity hoặc secret không.
- Có thay đổi resource limit, CPU architecture hoặc container runtime không.
- Thành phần nào có thể rollback độc lập.

Không nên bắt đầu bằng việc chọn rolling hay blue-green khi chưa biết thay đổi có tương thích giữa các phiên bản hay không.

## 2. Phân biệt các loại tương thích

Từ “compatible” thường được dùng chung, nhưng có nhiều khía cạnh khác nhau.

| Loại tương thích | Câu hỏi |
|---|---|
| Source compatibility | Source code có biên dịch được với compiler/JDK mới không? |
| Binary compatibility | Class/JAR đã biên dịch có thể liên kết và chạy với runtime mới không? |
| Behavioral compatibility | Chương trình có giữ hành vi mà caller đang dựa vào không? |
| Data compatibility | Phiên bản cũ và mới có đọc/ghi cùng schema hoặc dữ liệu không? |
| Protocol/API compatibility | Client và server có tiếp tục trao đổi đúng hợp đồng không? |
| Operational compatibility | Logging, monitoring, startup, shutdown, probes và deployment có hoạt động không? |
| Security compatibility | TLS, certificate, cipher, provider và policy có tương thích mà vẫn an toàn không? |
| Performance compatibility | Latency, throughput và resource use có nằm trong budget không? |

Một ứng dụng có thể binary-compatible nhưng behavioral-incompatible. Ví dụ, method vẫn tồn tại nhưng default behavior thay đổi. Nó cũng có thể chạy được trên JDK mới nhưng thất bại khi kết nối một server chỉ hỗ trợ TLS policy cũ.

### Tương thích là quan hệ giữa hai phía

API server mới không chỉ cần chạy được. Nó cần tương tác với client đang được triển khai, có thể gồm nhiều version cùng tồn tại trong một thời gian. Tương tự, producer mới cần tạo message mà consumer cũ còn có thể xử lý nếu rollout không đồng thời.

## 3. Lập inventory trước khi chuyển đổi

Trước khi thay JDK hoặc runtime, thu thập một baseline có thể kiểm tra.

### Application và build

- Source code, artifact version và commit.
- Java source level và target/release.
- Build tool và plugin.
- Annotation processor, compiler plugin và code generation.
- Test framework và test agent.
- Shading, relocation và packaging.
- Startup command, JVM flags và environment variables.

### Runtime và dependency

- JDK vendor, version, build và architecture.
- Collector, heap settings và diagnostic flags.
- Framework, thư viện trực tiếp và transitive dependencies.
- Java agents, APM, profiler và security agent.
- JNI/JNA, native library và executable phụ trợ.
- Class loader, plugin, ServiceLoader và reflection.
- Java modules và internal API usage.

### Data và integration

- Database engine/version, driver và schema.
- Message broker, topic, schema registry và consumer group.
- REST/gRPC protocol và client versions.
- Cache format, session store và serialized objects.
- File format, object storage và scheduled jobs.
- TLS certificate, truststore, keystore và secret source.

### Operations và security

- Container image, OS package và CA bundle.
- CPU/memory/PID limits.
- DNS, proxy, firewall và network policy.
- Logging, metrics, tracing và alert.
- IAM/service account, secret rotation và key management.
- Backup, restore, migration và rollback runbook.

### Tạo bảng phụ thuộc

| Thành phần | Phiên bản hiện tại | Phiên bản đích | Owner | Kiểm tra |
|---|---|---|---|---|
| JDK/JVM | Ghi thực tế | Ghi đích | Runtime team | Startup, flags, GC |
| Framework | Ghi thực tế | Ghi đích | Application team | Integration tests |
| JDBC driver | Ghi thực tế | Ghi đích | Data team | Query/transaction |
| TLS certificate | Ghi hạn và chain | Ghi đích | Security/Platform | Handshake và trust |
| Native library | Ghi ABI/arch | Ghi đích | Component owner | Load và runtime test |
| Container image | Digest hiện tại | Digest đích | Platform team | Startup/load/security |

Không điền giá trị bằng suy đoán. Nếu không biết dependency hoặc owner, hãy biến đó thành một mục cần xác minh trước khi rollout.

## 4. Kiểm tra JDK, compiler và class-file compatibility

Nâng JDK runtime không đồng nghĩa mọi artifact Java đều tự động tương thích.

### Source và target/release

Java compiler có các tùy chọn xác định source language level và target bytecode. Với JDK hiện đại, tùy chọn **--release** thường là cách rõ ràng để biên dịch theo một release cụ thể vì nó ràng buộc cả ngôn ngữ, bytecode và tập API nền tảng được phép sử dụng cho release đó.

Ví dụ:

~~~bash
javac --release 17 -d out src/main/java/example/App.java
~~~

Lệnh minh họa biên dịch source theo API/bytecode release 17 bằng compiler hỗ trợ --release. Nó không làm cho thư viện native hoặc dependency bên ngoài tự tương thích với mọi runtime.

### Class-file version

JVM chỉ nạp class file có version mà runtime hỗ trợ. Nếu dependency được biên dịch bằng JDK mới hơn runtime đích, có thể gặp lỗi như UnsupportedClassVersionError.

Kiểm tra bytecode:

~~~bash
javap -verbose -classpath app.jar example.App
~~~

Trong output, xem major version của class file. Đối chiếu với JDK runtime mục tiêu.

### Kiểm tra API đã deprecated hoặc bị loại bỏ

Nâng JDK có thể làm source không biên dịch, binary không liên kết hoặc reflective access thất bại. Các API deprecated không nhất thiết bị loại ngay, nhưng cần lập kế hoạch thay thế.

Công cụ có thể hỗ trợ inventory:

~~~bash
jdeprscan --release 17 app.jar
jdeps --jdk-internals app.jar
jdeps --multi-release 17 --recursive app.jar
~~~

Tùy JDK, tùy chọn và output có thể khác. Đọc tài liệu của đúng tool version; các công cụ này hỗ trợ phát hiện một số vấn đề, không thay thế runtime testing.

### Multi-release JAR

Một dependency có thể chứa nhiều class implementation cho các Java release khác nhau. Runtime chọn entry phù hợp với phiên bản của nó. Kiểm tra manifest và nội dung JAR nếu ứng dụng dựa vào multi-release behavior.

## 5. Kiểm tra module system, reflection và internal APIs

Từ khi Java Platform Module System được đưa vào, việc truy cập package nội bộ và reflective access có thể chịu ràng buộc khác với các JDK cũ.

Các vấn đề thường gặp:

- Thư viện truy cập sun.* hoặc internal JDK API.
- Framework dùng reflection sâu vào field private của JDK hoặc dependency.
- Cấu hình --add-opens/--add-exports còn sót từ migration trước.
- ServiceLoader hoặc module descriptor khai báo provider không đúng.
- Classpath và module path được trộn theo cách không dự kiến.

### Tìm internal API usage

~~~bash
jdeps --jdk-internals app.jar
~~~

Kết quả giúp tìm một số phụ thuộc vào internal API. Hãy kiểm tra cả dependency transitive và shaded JAR.

### Kiểm tra reflective access

Chạy integration test với đúng JDK đích và quan sát warning/error khi framework khởi tạo. Một ứng dụng có thể compile thành công nhưng fail ở runtime khi framework truy cập field hoặc constructor.

### Xử lý --add-opens có kiểm soát

--add-opens có thể là giải pháp tương thích tạm thời cho một package/module access cụ thể, nhưng không nên mở rộng vô hạn. Ghi rõ:

- Module nguồn và package được mở.
- Module nhận quyền truy cập.
- Dependency nào cần quyền đó.
- Version nào dự kiến loại bỏ workaround.
- Test nào xác nhận có thể gỡ flag.

Ưu tiên nâng dependency hoặc thay API public thay vì mở internal package lâu dài.

## 6. Dependency, framework và native library

Ứng dụng thường không chỉ phụ thuộc JDK mà còn phụ thuộc một đồ thị thư viện.

### Dependency transitive

Một thư viện trực tiếp có thể kéo theo phiên bản khác của logging, Netty, Jackson, XML parser hoặc crypto provider. Nâng một dependency có thể thay đổi nhiều thành phần khác.

Dùng build tool để kiểm tra dependency graph:

~~~bash
mvn dependency:tree
~~~

Hoặc với Gradle:

~~~bash
gradle dependencies
~~~

Đây là ví dụ lệnh phổ biến; configuration/variant cần chọn theo build của dự án.

### Kiểm tra framework support matrix

Xác minh phiên bản framework hỗ trợ JDK đích và dependency nền. Không suy ra compatibility chỉ vì framework có thể được compile bằng JDK mới.

Kiểm tra release notes, minimum runtime, removed API, proxy/reflection behavior và hỗ trợ module system.

### Native library và architecture

JNI/JNA hoặc thư viện native có thể phụ thuộc:

- CPU architecture (x86_64, AArch64).
- ABI và libc.
- OS version.
- Dynamic linker và shared library dependencies.
- JDK vendor/build.
- Container base image.

Một JAR có thể portable nhưng file .so, .dll hoặc .dylib đi kèm thì không. Kiểm tra architecture của artifact và image thực tế.

### Java agents

APM, profiler, bytecode instrumentation và security agent có thể phụ thuộc internal JVM API hoặc bytecode behavior. Kiểm tra agent version, startup flags và compatibility với JDK mới. Một agent không tương thích có thể làm JVM startup fail hoặc tạo overhead/rủi ro runtime.

## 7. Runtime flags, GC và container compatibility

JVM flags có thể bị deprecated, đổi default, đổi semantics hoặc bị loại bỏ qua các release.

### Inventory toàn bộ flags

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Trong process đang chạy, nếu được hỗ trợ:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
jcmd <pid> VM.info
~~~

So sánh flags hiện tại với JDK đích. Không copy nguyên bộ tuning từ JDK cũ sang JDK mới.

### Kiểm tra collector

Collector mặc định và hành vi heap có thể thay đổi theo JDK, platform và cấu hình. Xác minh collector thực tế, GC logging, pause distribution, throughput và memory headroom trên JDK đích.

### Container awareness

JVM hiện đại có thể đọc một số container limits để điều chỉnh ergonomics, nhưng cần xác minh phiên bản và cgroup environment thực tế. CPU quota, memory limit và PID limit ảnh hưởng tới:

- Số GC thread và compilation thread.
- Heap sizing.
- Native memory headroom.
- Số platform thread có thể tạo.
- CPU throttling và tail latency.

Không đặt -Xmx gần bằng toàn bộ container memory limit mà bỏ qua metaspace, code cache, direct buffers, thread stacks và native allocations.

### Startup và shutdown

Kiểm tra launcher, environment, signal handling, shutdown hook, termination grace period và readiness. Một JDK mới có thể làm startup duration, JIT warm-up hoặc GC behavior thay đổi dù ứng dụng compile được.

## 8. Bảo mật tương thích: TLS, certificate và cipher

Nâng JDK hoặc security provider có thể thay đổi TLS handshake do protocol version, cipher suite, signature algorithm, certificate validation hoặc disabled-algorithm policy.

### Kiểm tra cả hai đầu kết nối

- Client JVM có hỗ trợ protocol/cipher mà server yêu cầu không?
- Server có còn hỗ trợ protocol/cipher an toàn mà client sử dụng không?
- Certificate chain có đầy đủ intermediate certificate không?
- Truststore có CA cần thiết và còn hiệu lực không?
- Hostname verification có đúng không?
- Certificate có SAN phù hợp hostname không?
- Đồng hồ hệ thống có chính xác để kiểm tra validity period không?

### Không hạ security để khắc phục nhanh

Nếu handshake thất bại vì server dùng thuật toán yếu hoặc certificate sai, không nên tắt hostname verification hoặc bật cipher yếu để làm cho chạy. Hãy xác định chính xác handshake failure và sửa endpoint/certificate/protocol theo baseline bảo mật được chấp nhận.

### Kiểm thử TLS thực tế

Thực hiện integration test từ đúng image/JDK của ứng dụng tới các endpoint thực tế hoặc môi trường staging tương đương. Kiểm tra cả outbound client và inbound server nếu ứng dụng terminate TLS.

Có thể dùng công cụ chẩn đoán TLS của JDK:

~~~bash
-Djavax.net.debug=ssl,handshake
~~~

Đây là chế độ debug có thể tạo log chi tiết và chứa thông tin nhạy cảm về kết nối. Chỉ bật trong thời gian ngắn, giới hạn quyền truy cập log và tắt sau điều tra.

## 9. Certificate, keystore, truststore và secret rotation

Một deployment có thể thành công nhưng kết nối thất bại khi certificate hết hạn hoặc secret mount không đúng.

### Kiểm tra certificate

- Subject/SAN có đúng hostname không.
- NotBefore/NotAfter có hợp lệ không.
- Chain có đầy đủ không.
- CA có nằm trong truststore không.
- Key algorithm và key size có được policy chấp nhận không.
- Keystore password/key password có được inject đúng không.
- File permission và mount path có đúng không.

### Rotation không nên là một bước đổi khóa đột ngột

Khi rotate certificate hoặc key:

1. Nạp trust anchor/certificate mới vào các consumer trước nếu cần.
2. Cho phép giai đoạn overlap giữa credential cũ và mới.
3. Chuyển producer/server sang credential mới.
4. Xác minh handshake và traffic.
5. Loại credential cũ sau khi consumer đã chuyển xong.
6. Kiểm tra log để xác nhận không còn client sử dụng credential cũ.

Thứ tự chính xác phụ thuộc mô hình PKI và hướng trust. Mục tiêu là tránh khoảng thời gian mà producer đã đổi key nhưng consumer chưa tin certificate mới.

### Quản lý secret

Không hardcode secret trong source, Docker image, command line hoặc log. Dùng secret manager hoặc cơ chế inject được quản lý. Khi thay đổi JDK/container, xác minh permission, environment variable, mounted secret và reload behavior.

## 10. Security provider, crypto algorithm và serialization

JDK có thể thay đổi danh sách provider, thuật toán được hỗ trợ hoặc policy về thuật toán bị vô hiệu hóa.

### Security provider

Ứng dụng có thể dùng provider mặc định hoặc cài provider bổ sung cho crypto, keystore, TLS hay signature. Kiểm tra:

- Provider có được load đúng thứ tự không.
- Provider version có hỗ trợ JDK đích không.
- Native library của provider có đúng architecture không.
- FIPS hoặc compliance mode có thay đổi không.
- Key format và certificate algorithm có tương thích không.

### Disabled algorithms

Security policy có thể từ chối thuật toán hoặc key strength yếu. Một ứng dụng cũ dựa vào thuật toán đã bị loại khỏi policy có thể thất bại khi ký, xác minh hoặc bắt tay TLS.

Không giải quyết bằng cách bật lại thuật toán yếu trong production nếu chưa có đánh giá rủi ro và phê duyệt bảo mật. Ưu tiên nâng cấp dữ liệu, certificate và peer system.

### Java serialization

Java native serialization phụ thuộc class name, serialVersionUID, field và class evolution. Khi rollout nhiều version cùng lúc, cần xác định:

- Object serialized bởi version mới có được version cũ đọc không.
- Session/cache/message có tồn tại qua deploy không.
- serialVersionUID có được quản lý rõ ràng không.
- Có deserialization từ nguồn không tin cậy không.

Không deserialize dữ liệu không tin cậy bằng Java native serialization nếu không có biện pháp bảo vệ chặt chẽ. Với dữ liệu trao đổi lâu dài, schema format có version rõ ràng thường dễ kiểm soát hơn.

## 11. Hợp đồng API, message và dữ liệu

Một trong những nguyên nhân rollback thất bại là phiên bản mới đã ghi dữ liệu mà phiên bản cũ không hiểu.

### Backward và forward compatibility

- **Backward compatibility:** consumer mới đọc được dữ liệu/contract cũ.
- **Forward compatibility:** consumer cũ có thể bỏ qua hoặc xử lý an toàn phần mở rộng do producer mới tạo ra.
- **Full compatibility:** cả hai hướng được hỗ trợ trong phạm vi schema/version đã xác định.

Các định nghĩa cụ thể phụ thuộc format và schema registry, nhưng cần ghi rõ hướng tương thích trong kế hoạch.

### API versioning

Thay đổi request/response cần cân nhắc:

- Thêm field optional có default an toàn.
- Không đổi ý nghĩa field đang tồn tại.
- Không đổi kiểu hoặc đơn vị dữ liệu một cách âm thầm.
- Client có thể bỏ qua field mới không?
- Server có chấp nhận request từ client cũ không?
- Có versioning hoặc deprecation window không?

### Message schema

Với queue/event stream, producer và consumer có thể được deploy ở thời điểm khác nhau. Hãy kiểm tra schema evolution, required field, default, enum expansion và serialization format. Không xóa field đang được consumer cũ sử dụng cho tới khi toàn bộ consumer đã chuyển.

### Session và cache

Nếu session hoặc cache chứa serialized object, rolling deploy có thể tạo tình huống version mới ghi dữ liệu mà version cũ không đọc được. Hãy quyết định cache có thể flush hay phải giữ, và session có cần versioned format hay không.

## 12. Database migration theo chiến lược expand-contract

Schema database thường tồn tại lâu hơn một phiên bản ứng dụng. Thay đổi schema cần hỗ trợ giai đoạn phiên bản cũ và mới cùng chạy.

### Expand

Thêm cấu trúc mới theo cách tương thích:

- Thêm cột nullable hoặc có default phù hợp.
- Thêm bảng mới.
- Thêm index theo cách giảm lock/impact nếu database hỗ trợ.
- Giữ cột hoặc contract cũ.
- Deploy code có thể đọc/ghi theo cách tương thích.

### Migrate

Backfill dữ liệu theo batch, có checkpoint và khả năng tiếp tục. Theo dõi lock, replication lag, query latency và lỗi dữ liệu.

### Switch

Chuyển ứng dụng sang đọc/ghi schema mới. Trong giai đoạn chuyển tiếp, có thể cần dual-read hoặc dual-write, nhưng dual-write phải có cách xử lý consistency và partial failure rõ ràng.

### Contract

Chỉ sau khi không còn phiên bản cũ hoặc consumer cũ, mới xóa cột, bảng, index hoặc code compatibility cũ.

~~~text
Release A: old code + old schema
          |
          v
Expand schema (old code still works)
          |
          v
Release B: code supports old and new schema
          |
          v
Backfill / verify / switch reads
          |
          v
All instances and consumers use new contract
          |
          v
Contract: remove old schema and compatibility code
~~~

### Vì sao contract không nên nằm trong cùng deploy đầu tiên?

Nếu deploy mới vừa đổi schema không tương thích vừa thay binary, rollback có thể không còn đường quay lại. Tách expand và contract tạo khoảng an toàn để kiểm chứng và phục hồi.

## 13. Kiểm thử migration dữ liệu và tính toàn vẹn

Không chỉ kiểm tra migration script chạy exit code 0. Hãy xác minh dữ liệu sau migration.

### Các kiểm tra cần có

- Row count trước/sau theo bảng hoặc partition.
- Nullability và default.
- Uniqueness và foreign key.
- Tổng số tiền, số lượng hoặc checksum theo domain.
- Dữ liệu duplicate hoặc missing.
- Encoding, timezone và precision.
- Index/query plan và latency.
- Replication lag và lock duration.
- Backfill progress và khả năng resume.
- Compatibility với phiên bản ứng dụng cũ/mới.

### Dry run và rehearsal

Thử migration trên bản sao dữ liệu có kích thước và phân bố gần production. Đo thời gian, disk growth, lock và impact tới query. Rehearsal giúp xác định cửa sổ triển khai và điều kiện dừng.

### Idempotency

Migration có thể chạy lại sau partial failure mà không làm hỏng dữ liệu. Dùng migration version, checkpoint và transaction phù hợp. Không giả định một batch lớn có thể rollback nguyên tử nếu database không hỗ trợ hoặc thời gian transaction quá dài.

## 14. Chọn chiến lược rollout

Chiến lược phù hợp phụ thuộc khả năng tương thích, thời gian deploy, capacity và cách quản lý traffic.

| Chiến lược | Cách làm | Ưu điểm | Rủi ro/cần kiểm soát |
|---|---|---|---|
| Rolling | Thay từng instance | Ít cần capacity gấp đôi | Nhiều version cùng tồn tại |
| Canary | Chuyển một phần traffic trước | Phát hiện lỗi với blast radius nhỏ | Cần traffic phân phối công bằng |
| Blue-green | Chạy hai môi trường, chuyển traffic | Chuyển đổi/rollback traffic nhanh | Tốn capacity, state/data vẫn dùng chung |
| Big-bang | Thay toàn bộ trong một cửa sổ | Đơn giản cho hệ thống nhỏ/offline | Blast radius lớn, rollback khó |
| Shadow | Gửi bản sao traffic tới candidate, không dùng kết quả để ghi side effect | Kiểm tra behavior và performance | Phải ngăn side effect và bảo vệ dữ liệu |

### Rolling deployment

Trong thời gian rollout, phiên bản cũ và mới cùng hoạt động. Điều này yêu cầu API, message, session, cache và schema tương thích trong giai đoạn overlap.

### Canary deployment

Chọn một phần nhỏ instance hoặc traffic. Đặt tiêu chí dừng trước khi bắt đầu. Canary cần đủ traffic và thời gian để phát hiện lỗi hiếm; một canary quá nhỏ hoặc quá ngắn có thể tạo cảm giác an toàn giả.

### Blue-green deployment

Blue và green thường chia sẻ database hoặc external services. Chuyển traffic nhanh không giải quyết được schema migration không tương thích. Hãy kiểm tra data contract và background worker trước khi chuyển.

### Shadow traffic

Candidate xử lý bản sao request nhưng không được tạo side effect thật, trừ khi đã thiết kế isolation. Kiểm tra PII, credential và dữ liệu nhạy cảm trước khi nhân bản traffic.

## 15. Lập kế hoạch rollback trước khi deploy

Rollback là một khả năng được thiết kế và thử trước, không phải câu lệnh chỉ nghĩ tới khi incident xảy ra.

### Xác định rollback unit

Có thể cần quay lui:

- Application artifact.
- JDK/runtime image.
- Container image.
- JVM flags/config.
- Feature flag.
- Database schema/data migration.
- Certificate/secret/provider configuration.
- Traffic routing.

Không phải mọi unit đều rollback độc lập. Ví dụ, code cũ có thể không chạy trên JDK mới hoặc không hiểu schema mới.

### Điều kiện rollback

Định nghĩa trước các ngưỡng:

- Error rate tăng vượt threshold.
- p95/p99 vượt SLA trong cửa sổ xác định.
- Startup/readiness fail.
- OOME, crash loop hoặc GC pressure bất thường.
- TLS handshake hoặc authentication failure tăng.
- Business invariant/data reconciliation fail.
- Queue backlog hoặc consumer lag tăng liên tục.
- Security control bị suy yếu hoặc audit event bất thường.

### Rollback không phải lúc nào cũng an toàn

Nếu migration đã xóa cột hoặc ghi format mới mà code cũ không đọc được, rollback binary có thể khiến service fail. Nếu đã gửi message schema mới tới consumer cũ, không thể “thu hồi” message đã được xử lý.

Trong trường hợp không thể quay lui dữ liệu, có thể cần **forward-fix**: triển khai bản sửa tương thích, khôi phục từ backup hoặc chạy migration bù. Kế hoạch phải phân biệt rõ rollback ứng dụng và rollback dữ liệu.

## 16. Thiết kế forward/backward compatibility để giữ đường lui

Để phiên bản cũ và mới cùng tồn tại:

- Thêm field trước, xóa field sau.
- Duy trì API cũ trong thời gian deprecation.
- Producer chỉ phát field mới sau khi consumer có khả năng đọc.
- Consumer bỏ qua field không biết nếu schema cho phép.
- Dùng default có ý nghĩa khi field mới vắng mặt.
- Không đổi đơn vị/semantics của field cũ.
- Version hóa cache/session/message format khi cần.
- Dùng feature flag để bật hành vi mới sau khi binary đã deploy.
- Tách deploy code khỏi bước bật feature.
- Không đổi key/algorithm/credential mà chưa có overlap trust.

### Dual-write có rủi ro

Dual-write có thể giúp chuyển dữ liệu dần nhưng tạo nguy cơ một write thành công, write còn lại thất bại. Cần thiết kế transaction, outbox, reconciliation hoặc source-of-truth rõ ràng.

Nếu không thể bảo đảm consistency, cân nhắc một chiều migration có checkpoint thay vì dual-write không kiểm soát.

### Feature flag và rollback

Feature flag có thể tắt logic mới mà không phải thay binary, nhưng không tự hoàn tác side effect đã ghi. Ghi rõ flag scope, owner, default, expiry và cách kiểm tra trạng thái.

## 17. Kế hoạch triển khai theo giai đoạn

Một kế hoạch có thể dùng các giai đoạn sau:

### Giai đoạn A — Discovery

- Inventory JDK, dependencies, flags, agents, native libraries.
- Xác định contract và data flows.
- Ghi baseline metric và lỗi hiện tại.
- Đánh giá security posture.
- Xác định compatibility gap và owner.

### Giai đoạn B — Build và test

- Biên dịch với JDK đích.
- Chạy static checks và dependency checks.
- Chạy unit, integration, contract, security và performance tests.
- Test startup/shutdown và container limits.
- Rehearse database/message migration.

### Giai đoạn C — Prepare

- Tạo artifact/image bất biến.
- Xác minh digest, signature và provenance nếu có.
- Chuẩn bị config, secret, certificate và truststore.
- Chạy expand migration.
- Kiểm tra backup/restore và rollback path.
- Chuẩn bị dashboard, alert và runbook.

### Giai đoạn D — Canary

- Deploy nhóm nhỏ.
- Chờ readiness.
- Chuyển traffic có giới hạn.
- Quan sát technical/business/security metrics.
- So sánh với control.
- Dừng hoặc rollback nếu guardrail fail.

### Giai đoạn E — Rollout

- Tăng tỷ lệ instance/traffic từng bước.
- Theo dõi mixed-version compatibility.
- Kiểm tra consumer/worker/background job.
- Không thực hiện contract migration quá sớm.

### Giai đoạn F — Verify and contract

- Chạy smoke và business verification.
- Đối soát dữ liệu.
- Xác nhận không còn consumer cũ.
- Chỉ sau đó mới contract schema hoặc bỏ compatibility code.
- Lưu kết quả và đóng change record.

## 18. Kiểm chứng ngay sau triển khai

Verification cần kiểm tra cả process, protocol, business behavior và security.

### Runtime checks

- Process chạy đúng JDK vendor/version/build.
- Command line và JVM flags đúng.
- Collector và heap settings đúng.
- Class loading không có lỗi.
- Agent/native library load thành công.
- Startup duration và warm-up nằm trong ngưỡng.

### Health checks

- Startup probe thành công.
- Readiness phản ánh khả năng nhận traffic.
- Liveness chỉ kiểm tra tình trạng process cần restart.
- Dependency thiết yếu kết nối được.
- Thread pool, queue và scheduler hoạt động.

### Functional checks

- Smoke test trên endpoint chính.
- Login/authentication và authorization.
- Read/write database.
- Publish/consume message.
- File/object storage.
- Scheduled job và background processing.
- Data reconciliation và business invariants.

### Security checks

- TLS handshake và hostname verification.
- Certificate chain và expiry.
- Authentication/authorization.
- Secret mount và rotation.
- Security provider/algorithm.
- Audit log và access control.
- Không có debug flag hoặc insecure fallback bị bật nhầm.

### Performance checks

- p50/p95/p99 latency.
- Throughput và error rate.
- CPU, throttling và memory.
- Allocation, GC pause và GC CPU.
- Thread count, queue depth và lock contention.
- Direct memory/native memory.
- Startup/warm-up và cache hit.

## 19. Quan sát sau deploy và phát hiện regression

Một smoke test thành công chỉ chứng minh một vài đường đi hoạt động tại thời điểm kiểm tra. Cần có cửa sổ quan sát đủ dài cho workload và chu kỳ nghiệp vụ.

### Technical metrics

- Request rate, error rate và latency percentiles.
- CPU/memory và container throttling.
- Heap used/committed, allocation rate và GC pause.
- Thread count, deadlock, executor queue.
- Connection pool usage và timeout.
- JFR event, GC log và code cache khi liên quan.

### Business metrics

- Transaction success rate.
- Payment/order completion.
- Message processing lag.
- Data reconciliation count.
- User login/conversion.
- Scheduled job completion.
- Duplicate/missing event.

### Security signals

- Authentication failure.
- TLS handshake failure.
- Authorization denial bất thường.
- Certificate/key expiry.
- Audit event và secret access anomaly.
- Dependency vulnerability/SBOM alert.

### So sánh đúng nhóm

So sánh candidate với baseline/control có cùng traffic mix, tenant, region, host class và thời gian. Một regression ở một tenant hoặc một loại payload có thể bị trung bình tổng che khuất.

## 20. Thu thập bằng chứng khi chuyển đổi có vấn đề

Khi có regression, giữ bằng chứng trước khi thay đổi tiếp.

| Artifact | Hỗ trợ trả lời |
|---|---|
| Application log | Lỗi theo request, version, correlation ID |
| GC log | Pause, collection cause, heap behavior |
| JFR | CPU, allocation, lock, compilation và runtime events |
| Thread dump | Thread state, deadlock, lock wait |
| Heap dump | Retained objects và path to GC roots |
| hs_err_pid log | Fatal JVM/native crash |
| NMT output | Một phần native memory usage do HotSpot theo dõi |
| Container/OS events | OOM kill, restart, CPU/PID limit |
| TLS debug log | Handshake/protocol/certificate diagnosis |
| Deployment record | Artifact, config, secret version và rollout time |

Không thu thập heap dump hoặc TLS debug log tùy tiện. Chúng có thể chứa dữ liệu nhạy cảm, request payload, credential metadata hoặc thông tin nội bộ. Giới hạn quyền truy cập, mã hóa và thời gian lưu.

## 21. Rollback runbook mẫu

Một runbook rollback nên đủ cụ thể để người trực có thể làm theo mà không phải suy đoán.

### Trước khi rollback

1. Xác nhận alert/regression và thời điểm bắt đầu.
2. Xác định candidate version, instance và traffic scope.
3. Kiểm tra dữ liệu/message/schema đã thay đổi chưa.
4. Xác định rollback unit nào còn an toàn.
5. Giữ log/metric/trace/JFR cần thiết.
6. Thông báo owner theo incident procedure của tổ chức.

### Thực hiện rollback

1. Ngừng tăng traffic candidate.
2. Tắt feature flag nếu hành vi mới có thể tắt an toàn.
3. Rút candidate khỏi traffic và drain.
4. Chuyển routing về phiên bản ổn định nếu data contract cho phép.
5. Rollback artifact/JDK/config theo thứ tự đã thử.
6. Không rollback schema destructive nếu chưa có kế hoạch phục hồi dữ liệu.
7. Khôi phục consumer/producer compatibility và kiểm tra queue backlog.

### Sau rollback

1. Xác nhận instance cũ đạt readiness.
2. Chạy smoke/business tests.
3. Kiểm tra data consistency và duplicate processing.
4. Theo dõi error rate, latency, GC, CPU và dependency.
5. Ghi nhận rollback duration và tác động.
6. Giữ nguyên evidence và mở follow-up để xử lý nguyên nhân.

### Nếu rollback không an toàn

Dừng thao tác destructive. Cô lập component, dùng forward-fix hoặc restore/reconcile theo kế hoạch đã phê duyệt. Không ép binary cũ đọc schema mới nếu chưa xác minh compatibility.

## 22. Security và supply-chain checks trong pipeline

Compatibility không nên đánh đổi bằng cách bỏ qua security checks.

Trước deploy, kiểm tra:

- Dependency tree và vulnerability scan.
- SBOM cho artifact/container.
- Artifact signature/provenance nếu quy trình yêu cầu.
- Base image và OS package patch level.
- Secret không bị đóng gói trong image hoặc repository.
- TLS/certificate configuration.
- Permission và least privilege.
- Java agent/native binary provenance.
- Build reproducibility và artifact digest.
- License/policy checks theo tổ chức.

### Pin version và digest

Dùng version cụ thể cho dependency và image khi cần tái lập. Với container, lưu image digest để biết chính xác image đã deploy. Tránh tag mutable như latest làm khó truy vết.

### Security exception phải có thời hạn

Nếu phải giữ một dependency hoặc protocol cũ vì compatibility, ghi rõ phạm vi, owner, rủi ro, biện pháp giảm thiểu và deadline loại bỏ. Không biến exception tạm thời thành cấu hình vĩnh viễn.

## 23. Những sai lầm thường gặp khi chuyển đổi

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Chỉ xác nhận build thành công | Lỗi xuất hiện khi runtime load/reflection/TLS | Test trên JDK/image đích |
| Chỉ rollback binary | Binary cũ không đọc schema hoặc message mới | Thiết kế expand-contract và version compatibility |
| Nâng JDK cùng lúc với nhiều dependency lớn | Khó xác định nguyên nhân regression | Chia thay đổi thành các bước có thể đo |
| Copy toàn bộ JVM flags cũ | Flag bị loại bỏ hoặc tuning sai collector | Inventory và xác minh từng flag |
| Tắt TLS verification để sửa handshake | Mất xác thực server và tạo lỗ hổng | Sửa certificate, trust chain hoặc protocol an toàn |
| Đổi certificate cùng lúc không overlap | Client cũ không còn trust server | Rotation có giai đoạn overlap |
| Contract database ngay trong rollout đầu | Không còn đường rollback app | Expand trước, contract sau |
| Dual-write không có consistency plan | Hai bản dữ liệu lệch nhau | Transaction/outbox/reconciliation |
| Canary quá nhỏ hoặc quá ngắn | Không phát hiện lỗi hiếm | Đặt traffic/time/sample đủ đại diện |
| Chỉ kiểm tra technical health | Business workflow có thể sai | Business smoke test và reconciliation |
| Dựa vào một metric tổng | Regression cục bộ bị che | Segment theo endpoint, tenant, region và version |
| Không lưu artifact/config digest | Không tái lập được phiên bản đã chạy | Lưu deployment record |
| Restart/rollback liên tục không backoff | Làm tăng tải và mất bằng chứng | Incident control và runbook |
| Không rehearsal rollback | Phát hiện thiếu quyền hoặc thiếu artifact trong incident | Thử rollback trước production |

## 24. Checklist chuyển đổi và kiểm chứng sau triển khai

### Trước chuyển đổi

- [ ] Inventory JDK, flags, dependency, agent, native library và container image.
- [ ] Xác định source/binary/behavior/data/protocol/security compatibility.
- [ ] Đọc release notes và migration guide của JDK/framework.
- [ ] Kiểm tra class-file version, deprecated API và internal API.
- [ ] Kiểm tra TLS, certificate, provider, keystore và truststore.
- [ ] Xác định schema/message/session/cache compatibility.
- [ ] Ghi baseline latency, throughput, error, CPU, memory và GC.
- [ ] Rehearse build, migration, backup/restore và rollback.
- [ ] Định nghĩa canary, guardrail, owner và stop criteria.

### Trong rollout

- [ ] Deploy artifact/image có digest đã xác minh.
- [ ] Chạy expand migration trước khi code phụ thuộc schema mới.
- [ ] Giữ old/new version tương thích trong giai đoạn overlap.
- [ ] Chờ startup/readiness trước khi chuyển traffic.
- [ ] Theo dõi technical, business và security metrics.
- [ ] Tăng traffic từng bước.
- [ ] Dừng rollout khi guardrail fail.
- [ ] Không chạy contract migration quá sớm.

### Sau triển khai

- [ ] Xác nhận JDK, flags, collector và dependency version.
- [ ] Chạy smoke test và business workflow.
- [ ] Xác minh TLS, certificate, authentication và authorization.
- [ ] Đối soát dữ liệu, message và background jobs.
- [ ] Kiểm tra latency percentiles, throughput và error rate.
- [ ] Kiểm tra CPU, heap, native memory, GC và thread.
- [ ] Theo dõi trong cửa sổ quan sát đã định.
- [ ] Chỉ contract schema khi không còn consumer cũ.
- [ ] Lưu evidence, deployment record và kết quả quyết định.

## 25. Bài tập tự kiểm tra

### Bài 1: Nâng JDK nhưng build vẫn pass

Ứng dụng compile được với JDK mới nhưng runtime báo lỗi reflective access khi framework khởi tạo.

**Câu hỏi:** Những loại tương thích nào chưa được kiểm tra? Bạn sẽ dùng công cụ và integration test nào?

**Gợi ý:** Binary/source compatibility không bảo đảm runtime behavior; kiểm tra module access, dependency và reflection.

### Bài 2: Rollback sau database migration

Phiên bản mới thêm cột và bắt đầu ghi dữ liệu mới. Sau đó cần rollback ứng dụng.

**Câu hỏi:** Điều kiện nào giúp binary cũ vẫn chạy? Khi nào cần forward-fix thay vì rollback schema?

**Gợi ý:** Expand-contract, dual-version compatibility và không xóa contract cũ quá sớm.

### Bài 3: TLS handshake fail sau nâng JDK

Client mới từ chối certificate hoặc cipher của server cũ.

**Câu hỏi:** Cần kiểm tra những thành phần nào? Vì sao tắt hostname verification không phải cách sửa phù hợp?

**Gợi ý:** Protocol, cipher, certificate chain, SAN, truststore và disabled algorithms.

### Bài 4: Rolling deployment với message schema mới

Producer mới thêm field bắt buộc trong message; consumer cũ vẫn đang chạy.

**Câu hỏi:** Vì sao rollout có thể làm consumer cũ lỗi? Hãy thiết kế thứ tự deploy và schema evolution.

**Gợi ý:** Consumer-first hoặc expand schema với field optional/default trước khi producer phát dữ liệu mới.

### Bài 5: Canary có latency tốt nhưng business error tăng

Candidate có p99 tốt hơn control nhưng tỷ lệ transaction hoàn tất giảm.

**Câu hỏi:** Vì sao không thể kết luận rollout thành công? Hãy xác định guardrail và hành động.

**Gợi ý:** Correctness/business metrics là điều kiện bắt buộc bên cạnh performance.

### Bài 6: Certificate rotation

Server đổi certificate trước khi tất cả client cập nhật truststore.

**Câu hỏi:** Rủi ro là gì? Hãy thiết kế overlap và thứ tự rotation.

**Gợi ý:** Cập nhật trust trước, chuyển certificate, xác minh rồi mới loại trust cũ theo mô hình PKI.

### Bài 7: Rollback không thể đảo dữ liệu

Migration đã xóa cột cũ và code mới ghi schema không tương thích.

**Câu hỏi:** Vì sao rollback binary có thể làm hỏng service? Cần chọn forward-fix, restore hay reconciliation theo tiêu chí nào?

**Gợi ý:** Phân biệt rollback code với rollback data; đánh giá source of truth, backup và tính nhất quán.

## 26. Ghi nhớ khi lập kế hoạch chuyển đổi

Một kế hoạch chuyển đổi đáng tin cậy phải trả lời năm câu hỏi:

1. **Điều gì thay đổi và ai phụ thuộc vào nó?** Inventory JDK, API, dependency, native library, data contract, TLS và deployment environment.
2. **Phiên bản cũ và mới có thể cùng tồn tại không?** Kiểm tra binary, behavior, protocol, message, session và schema compatibility.
3. **Triển khai theo thứ tự nào?** Expand schema, deploy code tương thích, canary, rollout và chỉ contract sau khi không còn consumer cũ.
4. **Khi nào dừng hoặc quay lui?** Đặt guardrail kỹ thuật/nghiệp vụ/bảo mật và xác định rollback unit cùng giới hạn dữ liệu.
5. **Bằng chứng nào xác nhận thành công?** Kiểm tra readiness, business workflow, TLS, data reconciliation, latency, throughput, GC, memory và security signals.

Không coi build pass hoặc process startup là bằng chứng đủ cho một migration. Hãy kiểm tra các hợp đồng giữa phiên bản, thiết kế đường lui trước khi ghi dữ liệu không tương thích, rollout theo phạm vi nhỏ và xác nhận bằng metric cùng business outcome. Khi rollback dữ liệu không còn an toàn, chọn forward-fix hoặc phục hồi có kiểm soát thay vì ép phiên bản cũ chạy trên trạng thái mà nó không hiểu.
