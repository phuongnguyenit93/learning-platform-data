# Rà soát tham số GC và các tùy chọn JVM không còn hợp lệ

Một cấu hình JVM được dùng ổn định trên JDK cũ chưa chắc còn hợp lệ hoặc còn giữ nguyên ý nghĩa trên JDK mới. Trong giai đoạn JDK 23–27, một số tùy chọn GC và launcher đã bị loại bỏ; một số được đánh dấu deprecated nhưng vẫn có tác dụng; một số khác trở thành obsolete, được chấp nhận nhưng bị bỏ qua. Ngoài ra, có những cờ vẫn hợp lệ nhưng mặc định hoặc cách diễn giải đã thay đổi.

Bài này lấy **JDK 27** làm mốc kiểm tra hiện hành và rà các thay đổi quan trọng từ JDK 23 đến JDK 27. Các tùy chọn bắt đầu bằng `-XX` và phần lớn `-X` là tùy chọn riêng của HotSpot, không phải Java API và không được bảo đảm giống nhau giữa mọi JVM hoặc nhà cung cấp. Vì vậy, phải xác minh trên đúng binary, vendor, build và nền tảng đang triển khai.

## 1. Phân loại trạng thái của một JVM flag

Không nên gom mọi cảnh báo thành một loại. JDK phân biệt rõ ba trạng thái trong tài liệu lệnh `java`:

| Trạng thái | JVM xử lý thế nào? | Hành động khi rà soát |
|---|---|---|
| Supported | Nhận và áp dụng tùy chọn theo tài liệu hiện tại | Giữ nếu có lý do và đã đo hiệu quả |
| Deprecated | Vẫn được nhận và có tác dụng, nhưng phát cảnh báo; có thể bị loại bỏ ở bản sau | Lập kế hoạch thay thế, tránh thêm vào cấu hình mới |
| Obsolete | Vẫn được nhận nhưng bị bỏ qua; phát cảnh báo | Xóa khỏi cấu hình vì không còn tạo hiệu ứng mong đợi |
| Removed | Không còn được nhận; JVM thường báo Unrecognized VM option và dừng khởi động | Xóa hoặc chuyển sang tùy chọn thay thế được công bố |
| Unsupported / vendor-specific | Không được bảo đảm có mặt trên mọi JVM hoặc mọi bản build | Kiểm tra tài liệu của đúng vendor và chạy thử trên đúng binary |

~~~mermaid
flowchart TD
    A["Một JVM option trong cấu hình"] --> B{"Có trong tài liệu của đúng JDK/vendor?"}
    B -->|"Không"| C["Kiểm tra runtime thực tế"]
    B -->|"Có"| D{"Trạng thái"}
    D -->|"Supported"| E["Giữ nếu có lý do và đo kiểm"]
    D -->|"Deprecated"| F["Lập kế hoạch thay thế"]
    D -->|"Obsolete"| G["Bỏ khỏi cấu hình"]
    D -->|"Removed"| H["Xóa hoặc dùng replacement"]
    C --> I["Đối chiếu java -version, flags và cảnh báo"]
~~~

### Deprecated không có nghĩa là đã vô hiệu

Một flag deprecated vẫn có thể điều khiển JVM. Nếu chỉ nhìn thấy cảnh báo rồi cho rằng JVM đã bỏ qua tùy chọn, kết luận sẽ sai. Ngược lại, flag obsolete có thể khiến ứng dụng khởi động thành công nhưng không còn tác động như cấu hình cũ kỳ vọng.

Ví dụ trên JDK 27:

- `-Xloggc:gc.log` vẫn được nhận và vẫn cấu hình GC log, nhưng deprecated; thay bằng Unified Logging.
- `-XX:+AggressiveHeap` được liệt kê là obsolete: JVM chấp nhận nhưng bỏ qua và phát cảnh báo.
- `-XX:+UseCompressedClassPointers` đã obsolete trên JDK 27; JVM bỏ qua và luôn dùng compressed class pointers.
- Các tùy chọn đã removed như `-noverify` hoặc `-XX:-ZGenerational` gây lỗi khởi động thay vì âm thầm bị bỏ qua.

## 2. Các mốc thay đổi quan trọng từ JDK 23 đến JDK 27

| Phiên bản | Thay đổi | Ý nghĩa khi rà soát |
|---|---|---|
| JDK 23 | Non-generational ZGC bị deprecated for removal; generational mode trở thành mặc định | Tìm cấu hình cố tình quay về ZGC non-generational |
| JDK 24 | Non-generational ZGC bị loại bỏ | Không còn chế độ cũ hoặc cờ chọn chế độ đó |
| JDK 24 | Security Manager bị vô hiệu hóa vĩnh viễn | Tùy chọn khởi động nhằm bật Security Manager gây lỗi; policy file và các property liên quan không còn tác dụng |
| JDK 24 | Một số tùy chọn launcher/heap cũ bị loại bỏ; một nhóm khác deprecated for removal | Cập nhật script khởi động và cờ heap |
| JDK 25 | UseCompressedClassPointers bị deprecated | Không dựa vào cờ này để chọn compressed/uncompressed class pointers trên JDK mới |
| JDK 26 | Một số cờ JVM như AggressiveHeap, MaxRAM, Xmaxjitcodesize và các cờ server-class bị deprecated for removal | Loại bỏ tuning recipe cũ, kiểm tra cảnh báo trên build đích |
| JDK 27 | G1 đổi tên InitiatingHeapOccupancyPercent thành G1IHOP; alias cũ deprecated | Dùng tên mới và hiểu đúng Adaptive IHOP |
| JDK 27 | UseCompressedClassPointers trở thành obsolete | Cờ bị bỏ qua; class pointers luôn được nén |
| JDK 27 | Compact Object Headers được bật mặc định | Không cần bật tường minh; cờ tắt vẫn còn nhưng được dự kiến deprecated và removed trong tương lai |
| JDK 27 | Một số launcher/verification flags bị loại bỏ | Cập nhật các script còn dùng noverify, verifyremote hoặc noclassgc |
| JDK 27 | JVM Compiler Interface (JVMCI) bị loại bỏ khỏi HotSpot | Không dùng các JVMCI flags hoặc UseGraalJIT trên HotSpot JDK 27 |

Đây là các thay đổi có tác động thực tế tới cấu hình GC/JVM trong khoảng phiên bản này. Không nên suy ra một tùy chọn đã bị xóa chỉ vì nó deprecated ở phiên bản trước; phải đọc trạng thái của phiên bản đích.

## 3. ZGC: bỏ hoàn toàn chế độ non-generational từ JDK 24

Generational ZGC được giới thiệu trước giai đoạn này và trở thành chế độ mặc định trong JDK 23. Ở JDK 23, non-generational mode đã deprecated for removal, nhưng vẫn có thể được bật bằng cách tắt cờ generational.

Ví dụ cấu hình cũ trên JDK 23:

~~~shell
java -XX:+UseZGC -XX:-ZGenerational -Xmx8g -jar app.jar
~~~

Cấu hình trên yêu cầu ZGC chạy non-generational. Đây là lựa chọn legacy trong JDK 23, không phải tuning recipe để mang sang JDK mới.

Từ **JDK 24**, non-generational mode đã bị loại bỏ theo JEP 490. Trên JDK 24–27, ZGC chỉ còn generational mode. Cấu hình hiện hành chỉ cần:

~~~shell
java -XX:+UseZGC -Xmx8g -jar app.jar
~~~

Không thêm `-XX:-ZGenerational` hoặc `-XX:+ZGenerational` vào lệnh chạy JDK 24 trở lên. Cờ chọn generation đã bị loại bỏ cùng chế độ non-generational. Nếu script còn chứa cờ đó, hãy xóa thay vì tìm một cờ mới để mô phỏng hành vi cũ.

### Kiểm tra ZGC và heap trước khi tuning

JDK 27 hỗ trợ `-XX:+UseZGC`. ZGC là collector có pause ngắn, thực hiện phần lớn công việc đồng thời và cần đủ heap headroom để phục vụ allocation trong khi GC chạy.

Trước khi thay đổi các tham số ZGC:

1. Xác nhận collector thực sự được chọn.
2. Đo live set sau GC và allocation rate.
3. Kiểm tra heap headroom trong thời điểm tải cao.
4. Đối chiếu pause, concurrent GC CPU và application latency.
5. Chỉ thay đổi `-Xmx` hoặc các tham số liên quan khi số liệu cho thấy thiếu dung lượng hoặc có vấn đề cụ thể.

Không mang nguyên các cờ tuning ZGC từ JDK 21–23 sang JDK 27 mà không kiểm tra lại tài liệu. Một số ví dụ cũ còn chứa cờ bật generational hoặc cờ tắt generation đã không còn hợp lệ.

## 4. Security Manager: vô hiệu hóa từ JDK 24, API chưa bị xóa trong JDK 27

Security Manager đã được deprecated for removal từ JDK 17. Từ **JDK 24**, Security Manager bị vô hiệu hóa vĩnh viễn theo JEP 486.

Các cách khởi động nhằm bật Security Manager đều gây lỗi và JVM thoát:

~~~shell
java -Djava.security.manager -jar app.jar
java -Djava.security.manager=allow -jar app.jar
java -Djava.security.manager=default -jar app.jar
java -Djava.security.manager=com.example.CustomSecurityManager -jar app.jar
~~~

Thông báo có thể tương tự:

~~~text
Error occurred during initialization of VM
A command line option has attempted to allow or enable the Security Manager.
Enabling a Security Manager is not supported.
~~~

Cần phân biệt các giá trị cố gắng bật Security Manager với `-Djava.security.manager=disallow`. Giá trị `disallow` từng được dùng trên JDK 17–23 để phát hiện code cố cài Security Manager. Trên JDK 24 trở lên, Security Manager đã luôn bị vô hiệu hóa nên cấu hình kiểm tra này không còn cần thiết.

### Điều gì còn tồn tại trong JDK 27?

Không nên mô tả rằng toàn bộ Security Manager API đã bị xóa ở JDK 24. Theo tài liệu JDK 27:

- Không thể bật Security Manager lúc khởi động.
- `System.setSecurityManager(...)` ném `UnsupportedOperationException`.
- `System.getSecurityManager()` luôn trả về `null`.
- Các method `AccessController.doPrivileged` thực thi action ngay, như khi Security Manager không được bật.
- Một số method kiểm tra quyền luôn ném `SecurityException` hoặc `AccessControlException`.
- Các system/security properties riêng của Security Manager bị bỏ qua.
- File policy mặc định `$JAVA_HOME/conf/security/java.policy` đã bị loại bỏ.
- Security Manager API dự kiến được xóa trong một JDK tương lai; JDK 27 vẫn còn API nhưng đã vô hiệu hóa.

Do đó, nếu một ứng dụng dùng policy file, permission check hoặc cài Security Manager để sandbox plugin, hãy thiết kế lại ranh giới bảo mật. Không thể khôi phục cơ chế cũ bằng một JVM flag khác. Dùng process/container isolation, quyền hệ điều hành, sandbox riêng hoặc giới hạn tài nguyên ở tầng triển khai tùy mô hình đe dọa.

## 5. Các launcher và verification options bị loại bỏ trong JDK 27

JDK 24 đã deprecated for removal một số launcher options cũ. JDK 27 loại bỏ một phần các tùy chọn đó:

| Tùy chọn cũ | Trạng thái JDK 27 | Thay thế |
|---|---|---|
| `-noclassgc` | Removed | `-Xnoclassgc` nếu thực sự cần giữ class đã nạp |
| `-verifyremote` | Removed | `-Xverify:remote` |
| `-noverify` | Removed | Không có replacement; không tắt bytecode verification |
| `-Xverify:none` | Removed | Không có replacement; không tắt bytecode verification |

Không nhầm `-noverify` với `-verifyremote`. JDK 27 công bố replacement cho `-verifyremote`, nhưng không có replacement cho tùy chọn tắt verification. Việc tắt bytecode verification không nên là một bước tuning hiệu năng.

JDK 24 cũng loại bỏ một số launcher options cũ như `-t`, `-tm`, `-Xfuture`, `-checksource`, `-cs` và `-noasyncgc`. Nếu một script cũ vẫn dùng chúng, JVM có thể báo `Unrecognized VM option`. Với `-Xfuture`, tài liệu JDK 24 hướng người dùng tới `-Xverify:all` cho mục đích kiểm tra class file nghiêm ngặt.

## 6. Những heap sizing flags cũ đã bị loại bỏ

JDK 24 loại bỏ một số tham số heap dùng phân số của giới hạn RAM:

| Tùy chọn cũ | Trạng thái | Thay thế hiện hành |
|---|---|---|
| `-XX:InitialRAMFraction` | Removed | `-XX:InitialRAMPercentage` |
| `-XX:MaxRAMFraction` | Removed | `-XX:MaxRAMPercentage` |
| `-XX:MinRAMFraction` | Removed | `-XX:MinRAMPercentage` |

Ví dụ cũ:

~~~shell
java -XX:MaxRAMFraction=4 -jar app.jar
~~~

Dùng percentage option trên JDK hiện hành:

~~~shell
java -XX:MaxRAMPercentage=25 -jar app.jar
~~~

Giá trị phần trăm phải được chọn dựa trên memory limit thực tế, native memory, thread stacks, metaspace, direct buffers và các thành phần khác của tiến trình. Không thay thế máy móc một giá trị fraction bằng một percentage nếu chưa xác nhận ý nghĩa và kết quả heap mong muốn.

JDK 24 cũng loại bỏ `-XX:+ScavengeBeforeFullGC`. Tùy chọn này từng bật young collection trước mỗi Full GC và mặc định đã bật. Không cần tìm một flag mới để tái tạo hành vi mặc định cũ.

## 7. G1: dùng tên G1IHOP thay cho alias cũ

Trong JDK 27, tùy chọn `-XX:InitiatingHeapOccupancyPercent` được đổi tên thành `-XX:G1IHOP` để thể hiện rõ đây là tham số của G1.

Tên cũ vẫn được giữ để tương thích ngược, nhưng đã deprecated:

~~~shell
# Tên cũ: vẫn được nhận trên JDK 27 nhưng deprecated
java -XX:InitiatingHeapOccupancyPercent=45 -jar app.jar

# Tên hiện hành
java -XX:G1IHOP=45 -jar app.jar
~~~

`G1IHOP` là phần trăm occupancy của old generation dùng để khởi động các concurrent marking cycle đầu tiên. Khi Adaptive IHOP bật mặc định, giá trị này đóng vai trò giá trị ban đầu cho đến khi G1 có đủ dữ liệu để tự điều chỉnh ngưỡng. Nếu tắt Adaptive IHOP, `G1IHOP` tiếp tục quyết định ngưỡng khởi động.

Không dùng `G1IHOP` như một tham số chung cho mọi collector. Đây là cờ riêng của G1. Nếu ứng dụng không dùng G1, tham số này không có ý nghĩa tuning cho collector khác.

### Thay đổi mặc định MinHeapFreeRatio và MaxHeapFreeRatio

JDK 27 thay đổi mặc định của G1:

| Flag | Mặc định trước thay đổi | Mặc định JDK 27 |
|---|---:|---:|
| `-XX:MinHeapFreeRatio` | 40 | 0 |
| `-XX:MaxHeapFreeRatio` | 70 | 100 |

Với mặc định mới, việc resize heap do hai ngưỡng free-ratio này gần như bị vô hiệu hóa. Thay đổi nhằm tránh heap tăng/giảm không cần thiết sau Full GC, nhất là ứng dụng thường xuyên gọi `System.gc()`.

Nếu cấu hình đã đặt tường minh hai flag này, hành vi resize theo giá trị đã cấu hình vẫn được giữ. Khi rà soát một tuning recipe cũ, cần phân biệt giá trị mặc định của JDK 27 với giá trị được đặt trong command line, environment variable hoặc argument file.

Không tiếp tục giả định mọi bản JDK đều dùng mặc định 40/70. Nếu mục tiêu là giảm footprint, đo heap used/committed, live set và latency trước khi đặt ratio.

## 8. UseCompressedClassPointers: obsolete trên JDK 27

`UseCompressedClassPointers` bị deprecated trong JDK 25 và trở thành **obsolete trong JDK 27**.

Trên JDK 27:

- JVM chấp nhận tên tùy chọn nhưng phát cảnh báo rằng tùy chọn bị bỏ qua.
- Cả dạng bật và tắt đều không còn dùng để chọn chế độ.
- HotSpot luôn nén class pointers trong Java objects.

Ví dụ cấu hình cũ:

~~~shell
java -XX:-UseCompressedClassPointers -jar app.jar
~~~

Trên JDK 27, tùy chọn này không tắt compressed class pointers. Không dùng nó để ước lượng hoặc điều khiển object layout.

Cần phân biệt `UseCompressedClassPointers` với `UseCompressedOops`. Đây là hai cơ chế khác nhau. Việc một cờ trở thành obsolete không có nghĩa mọi compressed pointer options đều đã bị xóa cùng lúc.

## 9. AggressiveHeap và các server-class flags không còn là tuning recipe

JDK 26 deprecated for removal một số HotSpot flags cũ như `AggressiveHeap`, `AlwaysActAsServerClassMachine`, `NeverActAsServerClassMachine`, `MaxRAM` và `Xmaxjitcodesize`.

Trong tài liệu lệnh JDK 27:

- `-XX:+AggressiveHeap` là obsolete: được nhận nhưng bị bỏ qua.
- `-XX:+NeverActAsServerClassMachine` là obsolete: chế độ giả lập Client VM cũ không còn được kích hoạt.
- Các server-class flags đã deprecated for removal; không dùng chúng làm cách ép JVM chọn collector, JIT hoặc heap behavior.

`AggressiveHeap` từng yêu cầu JVM tự đặt một nhóm heap/runtime values theo RAM và CPU của máy. Đây là một tuning recipe tổng hợp dựa trên giả định phần cứng cũ. Trên JDK 27, việc truyền cờ này không làm JVM áp dụng nhóm tối ưu đó. Với `MaxRAM`, hãy xác định lại ý định: dùng `-Xmx` nếu cần giới hạn heap tối đa cụ thể, hoặc `-XX:MaxRAMPercentage` nếu muốn JVM tính heap theo tỷ lệ của RAM khả dụng; hai cách này không hoàn toàn tương đương trong mọi môi trường.

JDK 27 bật Compact Object Headers mặc định. Cờ `-XX:-UseCompactObjectHeaders` hiện vẫn có thể tắt tính năng này, nhưng JDK 27 release notes cho biết cờ tắt được dự kiến deprecated và removed trong một JDK tương lai. Chỉ giữ cấu hình tắt nếu có yêu cầu tương thích đã được xác minh trên đúng workload; không thêm cờ bật tường minh nếu chỉ muốn dùng mặc định.

Thay vì dùng một flag tổng hợp:

1. Xác định giới hạn RAM thực tế của tiến trình/container.
2. Xác định heap budget bằng `-Xms`, `-Xmx` hoặc percentage options còn hỗ trợ.
3. Xác định latency/throughput objective.
4. Chọn collector dựa trên workload và đo thực nghiệm.
5. Chỉ chỉnh các flag cụ thể đã được tài liệu JDK 27 xác nhận.

## 10. JVMCI và UseGraalJIT bị loại bỏ trong JDK 27

JDK 27 loại bỏ experimental JVM Compiler Interface (JVMCI) khỏi HotSpot. Thay đổi bao gồm:

- JVMCI implementation trong HotSpot.
- Các module `jdk.internal.vm.ci`, `jdk.graal.compiler` và `jdk.graal.compiler.management`.
- Các JVMCI-specific JIT compilation policies.
- Các configure feature-selection flags liên quan.
- Tất cả flags có chuỗi `JVMCI` và `-XX:+UseGraalJIT`.

Nếu cấu hình JDK 27 vẫn chứa `-XX:+UseGraalJIT` hoặc `-XX:+UseJVMCICompiler`, hãy xóa và đánh giá lại lựa chọn runtime/compiler. Không giả định cài một HotSpot JDK bất kỳ là đã có Graal JIT tích hợp.

GraalVM hoặc một vendor runtime có thể cung cấp compiler/runtime riêng theo sản phẩm và phiên bản. Khi cần Graal compiler, hãy dùng tài liệu của đúng GraalVM distribution thay vì mang flags của một HotSpot build cũ sang JDK 27.

## 11. Unified Logging: thay thế GC logging flags cũ

GC logging hiện hành sử dụng Unified JVM Logging qua `-Xlog`. JDK 27 vẫn liệt kê `-Xloggc:filename` là deprecated; tùy chọn này vẫn được nhận và có tác dụng nhưng phát cảnh báo. Thay bằng `-Xlog`.

| Cấu hình cũ | Cấu hình Unified Logging |
|---|---|
| `-XX:+PrintGC` | `-Xlog:gc` |
| `-XX:+PrintGCDetails` | `-Xlog:gc*` |
| `-Xloggc:gc.log` | `-Xlog:gc:file=gc.log` |
| `-XX:+PrintHeapAtGC` | `-Xlog:gc+heap=trace` |
| `-XX:+PrintReferenceGC` | `-Xlog:gc+ref*=debug` |
| `-XX:+PrintTenuringDistribution` | `-Xlog:gc+age*=debug` |
| `-XX:+PrintGCApplicationStoppedTime` | `-Xlog:safepoint` |
| `-XX:+PrintAdaptiveSizePolicy` | `-Xlog:gc+ergo*=debug` |

Một cấu hình log thực tế:

~~~shell
java -XX:+UseG1GC ^
  -Xlog:gc*=info,safepoint*=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M ^
  -jar app.jar
~~~

Ví dụ trên dùng dấu nối dòng của Windows Command Prompt. Trong PowerShell hoặc shell Unix, viết lệnh trên một dòng hoặc dùng cú pháp nối dòng của shell đó.

Để xem tag và level có sẵn trong đúng build:

~~~shell
java -Xlog:help
~~~

Unified Logging cho phép cấu hình output, timestamp, uptime, level, tags và file rotation. Không tiếp tục cấu hình các cờ cũ như `UseGCLogFileRotation`, `GCLogFileSize` và `NumberOfGCLogFiles` để quản lý file; cơ chế rotation được xử lý bởi logging framework.

Không phải mọi cờ GC cũ đều có replacement một-một. Một số thông tin như GC ID, cause hoặc timestamp đã được log tự động; một số cờ cũ không có cấu hình riêng vì logging framework đã thay thế cách tổ chức dữ liệu. Đọc mapping trong JDK 27 java command docs trước khi dịch một bộ cờ cũ.

## 12. Kiểm kê flags bằng PrintFlagsFinal

`-XX` là tùy chọn riêng của HotSpot. Trên Oracle JDK/HotSpot và các bản OpenJDK HotSpot tương ứng, có thể dùng `PrintFlagsFinal` để xem giá trị cuối cùng của các VM flags sau khi JVM áp dụng default, ergonomics và command-line arguments.

Lệnh kiểm tra:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Lọc một số flag liên quan GC/JVM trên Windows:

~~~shell
java -XX:+PrintFlagsFinal -version 2>&1 | findstr /I "UseG1GC UseZGC ZGenerational G1IHOP UseCompressedClassPointers MaxHeapSize"
~~~

Trên Linux/macOS:

~~~shell
java -XX:+PrintFlagsFinal -version 2>&1 | grep -E "UseG1GC|UseZGC|ZGenerational|G1IHOP|UseCompressedClassPointers|MaxHeapSize"
~~~

Kết quả giúp trả lời:

- Flag có tồn tại trong build hiện tại không?
- Giá trị cuối cùng là gì?
- Giá trị đến từ default, ergonomics hay command line?
- Một flag có bị loại khỏi danh sách hoặc bị đánh dấu obsolete/deprecated không?

Nếu một flag không xuất hiện, không nên kết luận duy nhất rằng flag đã removed. Nó có thể không tồn tại trong vendor build, không được mở khóa, hoặc không áp dụng cho collector/platform hiện tại. Đối chiếu thêm tài liệu đúng vendor và thử lệnh khởi động với flag đó trên một tiến trình kiểm tra.

### Kiểm tra một JVM đang chạy bằng jcmd

Với tiến trình đã chạy, dùng:

~~~shell
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
~~~

- `VM.version` cho biết phiên bản JVM đang chạy.
- `VM.command_line` hiển thị command line mà tiến trình nhận.
- `VM.flags` hiển thị các flags được dùng cho VM.

Các diagnostic commands có thể khác nhau tùy JVM. Dùng `jcmd <pid> help` để xem command khả dụng trên tiến trình đích. jcmd cần chạy trên cùng máy và cùng effective user/group với tiến trình JVM.

### PrintFlagsFinal không thay thế thử nghiệm khởi động

PrintFlagsFinal là công cụ kiểm kê, không phải cam kết rằng một flag có cùng semantics trên mọi vendor hoặc mọi release. Với các flag quan trọng:

1. Kiểm tra tài liệu của phiên bản đích.
2. Chạy một JVM ngắn với đúng flag và `-version` trong môi trường kiểm tra.
3. Ghi lại warning/error và exit code.
4. Xác minh giá trị hiệu lực bằng PrintFlagsFinal hoặc jcmd.
5. Chạy ứng dụng với workload đại diện và đo kết quả.

Không thử cờ lạ trực tiếp trên production command line. Một cờ removed có thể khiến JVM không khởi động; một cờ obsolete có thể làm JVM khởi động nhưng bỏ qua cấu hình mà người vận hành nghĩ rằng đã được áp dụng.

## 13. Xác minh đúng vendor và đúng build

Không phải mọi JVM đều là HotSpot. Tài liệu JDK 27 chỉ xác nhận flags cho implementation tương ứng. Các tùy chọn `-XX` là HotSpot-specific và có thể thay đổi giữa release.

Trước khi audit:

~~~shell
java -version
java -XshowSettings:vm -version
~~~

Ghi lại:

- Vendor và tên distribution.
- Full version string/build number.
- Runtime architecture và operating system.
- Collector thực tế.
- Container/VM memory limit và CPU quota.
- Nguồn các options: command line, environment variables, service wrapper, container manifest hoặc argument file.

Các biến môi trường có thể bổ sung flags ngoài script đang nhìn thấy, ví dụ `JDK_JAVA_OPTIONS` và `JAVA_TOOL_OPTIONS`. Một số HotSpot build còn nhận `_JAVA_OPTIONS`; đây không phải cơ chế portable, vì vậy chỉ đưa nó vào audit nếu vendor/runtime đang dùng hỗ trợ. Phải rà cả cấu hình service, Docker/Kubernetes, systemd, application server và startup scripts.

### Phân biệt HotSpot với vendor JVM khác

- Oracle JDK và OpenJDK HotSpot có chung nền tảng HotSpot nhưng có thể khác bản build, cấu hình và hỗ trợ thương mại.
- Một số vendor phân phối HotSpot với patch hoặc tùy chọn riêng.
- GraalVM có runtime/compiler options theo distribution và release riêng.
- OpenJ9 không dùng toàn bộ HotSpot `-XX` flags và có hệ thống tùy chọn riêng.

Nếu flag không được nhận trên một vendor, không nên kết luận flag đó đã bị xóa khỏi mọi Java runtime. Ghi nhận phạm vi theo đúng implementation đã kiểm tra.

## 14. Quy trình audit GC/JVM flags trong dự án

Có thể thực hiện một lượt audit có thể lặp lại như sau:

1. **Thu thập mọi nguồn cấu hình:** startup script, container, service unit, environment variables, build/deployment manifest và argument files.
2. **Ghi nhận runtime:** vendor, version, build, OS, architecture, collector và memory/CPU limits.
3. **Tách nhóm options:** GC selection, heap sizing, GC logging, verification, Security Manager, JIT/JVMCI và các flags khác.
4. **Đối chiếu release history:** xác định phiên bản bắt đầu deprecated, obsolete hoặc removed.
5. **Kiểm tra trên đúng binary:** dùng `java -version`, `-XX:+PrintFlagsFinal` và `jcmd VM.flags`.
6. **Phân loại kết quả:** supported, deprecated-but-active, obsolete-ignored, removed/error hoặc vendor-specific.
7. **Chọn replacement:** dùng tên mới hoặc Unified Logging khi có replacement được tài liệu công bố.
8. **Xóa cờ vô hiệu:** không giữ flag obsolete chỉ vì JVM vẫn khởi động.
9. **Chạy kiểm tra tương thích:** dùng một tiến trình thử với cấu hình cuối và xác nhận startup log không có warning/error ngoài dự kiến.
10. **Benchmark lại:** đo latency, throughput, allocation, heap, pause và CPU trên workload đại diện.
11. **Lưu dấu vết:** ghi JDK build, command line cuối, flags hiệu lực và kết quả đo vào tài liệu triển khai.

Bảng audit nên có dạng:

| Flag / option | Nguồn cấu hình | Trạng thái trên JDK đích | Giá trị thực tế | Replacement | Quyết định |
|---|---|---|---|---|---|
| UseZGC | JVM args | Supported | Enabled/Disabled | Không cần nếu không chọn ZGC | Giữ nếu workload cần |
| ZGenerational | JVM args | Removed từ JDK 24 | Không áp dụng | Chỉ dùng UseZGC | Xóa |
| Xloggc | JVM args | Deprecated, còn tác dụng | File path | Xlog | Chuyển |
| InitiatingHeapOccupancyPercent | JVM args | Alias deprecated trên JDK 27 | G1IHOP value | G1IHOP | Đổi tên |
| UseCompressedClassPointers | JVM args | Obsolete trên JDK 27 | Bị bỏ qua | Không có cờ điều khiển | Xóa |
| java.security.manager=allow | JVM args | Bật Security Manager gây startup error từ JDK 24 | Không áp dụng | Không có replacement | Xóa và thiết kế lại sandbox |
| UseGraalJIT | JVM args | JVMCI/flag removed khỏi HotSpot JDK 27 | Không áp dụng | Vendor runtime riêng nếu cần | Chọn runtime có hỗ trợ |

## 15. Những tuning recipe không nên mang nguyên sang JDK 27

- **ZGC non-generational:** đã bị loại bỏ; không dùng `-XX:-ZGenerational`.
- **Security Manager policy sandbox:** không thể bật lại bằng system property hoặc startup flag trên JDK 27.
- **AggressiveHeap:** obsolete và bị bỏ qua; cấu hình heap cụ thể dựa trên workload và memory budget.
- **UseCompressedClassPointers:** obsolete; JVM luôn nén class pointers.
- **InitiatingHeapOccupancyPercent:** alias cũ đã deprecated; dùng `G1IHOP` nếu thực sự cần điều chỉnh G1.
- **MinHeapFreeRatio=40 và MaxHeapFreeRatio=70:** không còn là default của G1 trên JDK 27; default mới là 0 và 100.
- **PrintGCDetails, PrintGC, Xloggc:** chuyển sang Unified Logging.
- **UseGraalJIT/JVMCI flags:** không còn trên HotSpot JDK 27.
- **noverify/Xverify:none:** đã removed; không có replacement để bỏ bytecode verification.

CMS đã bị loại bỏ từ JDK 14. Nếu cấu hình rất cũ vẫn chứa `-XX:+UseConcMarkSweepGC` hoặc `-XX:+UseParNewGC`, đó là dấu vết từ trước giai đoạn JDK 23–27 và phải được loại bỏ; không có lý do để đưa chúng trở lại trong một tuning recipe hiện đại.

## 16. Checklist trước khi phát hành cấu hình JVM

- [ ] Ghi đúng vendor, distribution, version và build của JVM.
- [ ] Kiểm tra tất cả nguồn flags, gồm command line, environment variables và argument files.
- [ ] Không dùng ZGC non-generational flags trên JDK 24 trở lên.
- [ ] Không cố bật Security Manager trên JDK 24 trở lên.
- [ ] Xóa các launcher options đã removed trong JDK 27.
- [ ] Chuyển các heap fraction options đã removed sang percentage options còn hỗ trợ.
- [ ] Dùng G1IHOP thay cho InitiatingHeapOccupancyPercent.
- [ ] Xóa UseCompressedClassPointers khỏi cấu hình JDK 27.
- [ ] Kiểm tra JVMCI/Graal flags theo đúng runtime distribution.
- [ ] Chuyển GC logging sang Unified Logging.
- [ ] Dùng PrintFlagsFinal và jcmd để xác nhận giá trị thực tế.
- [ ] Kiểm tra warning/error và exit code trên đúng binary.
- [ ] Benchmark lại thay đổi GC/heap flags bằng cùng workload và giới hạn tài nguyên.
- [ ] Lưu lại command line cuối cùng và kết quả audit.

## Tài liệu tham khảo

- [JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [JDK 27 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html)
- [JDK 27 Release Notes — GC and JVM changes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [JDK 27 — Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html)
- [JDK 27 — Diagnostic Tools and jcmd](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [JDK 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [JDK 27 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html)
- [JDK 24 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-components.html)
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490)
- [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486)

