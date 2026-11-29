# Rà soát cờ JVM bị loại bỏ, obsolete hoặc thay đổi mặc định

> **Chương:** Nâng cấp ứng dụng lên Java 24 — **JAVA_VERSION_JAVA24**. Bài học cung cấp quy trình rà soát **JVM startup options**, xử lý các cờ **removed**, **obsolete**, **deprecated** và các **giá trị mặc định đã đổi** khi chuyển ứng dụng từ JDK cũ lên Java 24, đồng thời chuẩn bị tương thích với các JDK hiện hành đến **JDK 27 (tháng 11/2026)**. Mục tiêu không phải sao chép nguyên bộ JVM tuning flags cũ, mà là giữ những cấu hình còn giá trị, kiểm tra tác động thực tế và xây dựng quy trình nâng cấp có thể lặp lại.

**Tình trạng cập nhật:** Java 24 loại bỏ các launcher options `-t`, `-tm`, `-checksource`, `-cs`, `-noasyncgc` và `-Xfuture`; **ZGC chỉ còn chế độ generational (JEP 490)**; **Security Manager không thể bật lại (JEP 486)**. Một nhóm tùy chọn khác chỉ **deprecated**, vẫn hoạt động trong JDK 24. Đến JDK 27, một số tùy chọn trong nhóm này đã bị xóa, `UseCompressedClassPointers` trở thành **obsolete** (được nhận diện nhưng bị bỏ qua), **G1** trở thành default GC trong mọi môi trường (JEP 523) và **Compact Object Headers** được bật mặc định (JEP 534). Các kết luận dưới đây dựa vào tài liệu Oracle/OpenJDK theo **đúng phiên bản**, không áp dụng một cách máy móc cho mọi nhà cung cấp JVM.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **removed**, **obsolete**, **deprecated**, **deprecated for removal**, **experimental** và **default changed**.
2. Rà soát **toàn bộ nguồn tạo dòng lệnh JVM**: startup script, `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS`, `@argument-file`, container, test runner, IDE và Java child processes.
3. Xác định những cờ được loại bỏ trong **JDK 24**, thay thế các launcher aliases đã deprecated và không nhầm **cảnh báo** với **lỗi startup**.
4. Nhận diện những thay đổi bổ sung của **JDK 25–27**, đặc biệt `UseCompressedClassPointers`, cờ class verification và JVMCI.
5. Hiểu các default changes liên quan **ZGC**, **G1**, **object headers**, **locking** và **Security Manager**.
6. Dùng `java -XX:+PrintFlagsFinal -version`, `-XX:+PrintCommandLineFlags`, `jcmd ... VM.flags` và `VM.command_line` để kiểm tra JVM thực sự dùng cấu hình nào.
7. Viết một chương trình Java đọc một số VM flags để xác minh, thay vì tin rằng tùy chọn trên giấy đã được áp dụng.
8. Thiết kế CI smoke test, thử nghiệm A/B và kế hoạch rollback khi nâng một dịch vụ từ JDK 21/23 lên JDK 24 hoặc mới hơn.
9. Tránh che giấu sai cấu hình bằng `-XX:+IgnoreUnrecognizedVMOptions` hoặc bật các cờ thử nghiệm tràn lan.
10. Lập được bảng kiểm các flags cần xóa, thay thế, đo lại hoặc theo dõi trong những bản cập nhật sau.

**Yêu cầu:** Nắm `java` launcher và `-XX` options căn bản, có JDK 24 hoặc mới hơn. Các ví dụ là **lệnh minh họa để chạy trên môi trường thử nghiệm của bạn**, không phải số liệu đo sẵn; thay `app.jar`, `<PID>` và đường dẫn tùy hệ thống. Không cần công cụ ngoài JDK để học phần cốt lõi.

## 2. Sáu trạng thái của JVM option: không được nhập làm một

Oracle phân biệt rõ:

| Trạng thái | JVM khi nhận cờ | Rủi ro khi nâng JDK | Hành động |
|---|---|---|---|
| **Supported** | Nhận và thực thi cấu hình | Vẫn có thể đổi **default** hoặc hiệu quả | Giữ nếu có lý do và phép đo |
| **Deprecated** | Thường vẫn nhận/thực thi, có warning | Có thể mất trong bản sau | Lên kế hoạch thay |
| **Deprecated for removal** | Vẫn tồn tại ở bản đang xét nhưng đã nhắm loại bỏ | Có thể trở thành lỗi startup ở một bản tương lai | Ưu tiên bỏ sớm |
| **Obsolete** | **Được chấp nhận nhưng bị bỏ qua**, thường có warning | Ứng dụng có thể chạy **khác kỳ vọng** | Xóa cờ; không coi nó đang có hiệu lực |
| **Removed** | Thường báo **Unrecognized option/VM option** và process không khởi động | Mất tính sẵn sàng | Xóa hoặc thay bằng tùy chọn còn được hỗ trợ |
| **Default changed** | Dòng lệnh không đổi, JVM **vẫn khởi động**, nhưng chọn chính sách khác | Thay đổi GC, heap footprint, CPU/latency, bảo mật | Đo baseline, xác minh giá trị đã chọn |

**Điểm quan trọng:** Một option **obsolete** nguy hiểm theo cách khác với option **removed**. Removed gây lỗi dễ nhận biết tại startup; obsolete có thể **âm thầm vô hiệu hóa ý định tuning** nếu người vận hành chỉ xem process chạy được.

~~~mermaid
flowchart TD
    A["JVM nhận startup options"] --> B{"Tên option còn được công nhận?"}
    B -->|"Không: removed/unknown"| C["Launcher/VM error → exit nonzero"]
    B -->|"Có"| D{"Option obsolete?"}
    D -->|"Có"| E["Cảnh báo và bỏ qua<br/>hành vi không như kỳ vọng cũ"]
    D -->|"Không"| F{"Deprecated?"}
    F -->|"Có"| G["Có thể vẫn thực thi + warning<br/>lên kế hoạch loại bỏ"]
    F -->|"Không"| H["Thực thi option còn hỗ trợ"]
    E --> I["Kiểm chứng flags/defaults thực tế"]
    G --> I
    H --> I
~~~

Còn có những **system properties** bắt đầu bằng `-D`, **module options** như `--add-opens` và **GC-specific switches**. Một số thay đổi (ví dụ `-Djava.security.manager=allow` trong JDK 24) gây **VM initialization error** mặc dù cú pháp `-D` hợp lệ. Vì vậy, không chỉ dò danh sách `-XX`.

### Câu hỏi kiểm chứng cho mỗi flag

Trước khi giữ một flag, hỏi:

- Nó điều khiển tính năng **nào**, còn hiệu lực trên JDK đích không?
- Bản JDK **vendor/build** nào nhận nó?
- Default hiện tại đã đáp ứng nhu cầu chưa?
- Nếu bỏ flag, **kết quả chức năng**, GC pauses, throughput, RSS, startup có thay đổi không?
- Flag có thêm rủi ro vận hành/bảo mật hoặc làm ứng dụng mất khả năng nâng JDK không?
- Có **owner và thời hạn** loại bỏ nếu chỉ là tùy chọn tạm?

**Không đánh đồng “JVM không báo lỗi” với “flag thực sự được áp dụng”.**

## 3. Kiểm kê chính xác dòng lệnh JVM từ đâu đến

Một ứng dụng có thể nhận cờ từ **nhiều nơi**, không chỉ lệnh `java` mà bạn thấy trong README hoặc shell.

| Nguồn | Ví dụ | Điều cần kiểm |
|---|---|---|
| Direct launcher | `java -Xmx512m -jar app.jar` | JVM options nằm **trước** `-jar app.jar` |
| Environment JVM | `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS` | Tùy chọn được chèn ngay cả khi lệnh không hiển thị |
| Shell/service wrapper | `JAVA_OPTS`, `CATALINA_OPTS`, `ExecStart` | Script thực sự dùng biến nào |
| Argument file | `java @jvm-options.txt -jar app.jar` | Mọi dòng/giá trị trong file được mở rộng |
| Build/test | Maven Surefire `argLine`, Gradle `jvmArgs` | Test JVM và worker JVM có flags riêng |
| Container/orchestrator | Docker `ENTRYPOINT`, Compose, Kubernetes `command/args`, Helm | Image/runtime thực có thể khác laptop |
| Runtime image | `jlink` modules / JVM distribution | Collector hoặc management module có thể không hiện diện |
| Child JVM | Job runner, compiler daemon, forked process | Mỗi JVM process cần kiểm tra riêng |

**Lưu ý vị trí:** `java -XX:+UseG1GC -jar app.jar` chọn collector. `java -jar app.jar -XX:+UseG1GC` thường chỉ truyền chuỗi đó cho `main(String[] args)`, **không phải** VM flag.

**Lưu ý biến môi trường:** `JAVA_OPTS` chỉ có tác dụng nếu launcher script tự đọc nó; `JDK_JAVA_OPTIONS` và `JAVA_TOOL_OPTIONS` có cơ chế JVM/launcher nhận trực tiếp. Không suy ra thứ tự ưu tiên giữa nhiều giá trị trùng lặp nếu chưa kiểm tra command line thực và output của JVM đích.

### Lệnh kiểm tra môi trường

~~~shell
java --version
javac --version
java -XshowSettings:properties -version
java -XshowSettings:system -version
~~~

`-XshowSettings:system` có thể hữu ích khi chạy container/CPU quota; đầu ra hỗ trợ phụ thuộc OS/runtime. Trên Windows dùng PowerShell để xem các biến:

~~~powershell
Write-Output "JDK_JAVA_OPTIONS=$env:JDK_JAVA_OPTIONS"
Write-Output "JAVA_TOOL_OPTIONS=$env:JAVA_TOOL_OPTIONS"
Write-Output "JAVA_OPTS=$env:JAVA_OPTS"
~~~

Trên Bash:

~~~bash
printf 'JDK_JAVA_OPTIONS=%s\n' "$JDK_JAVA_OPTIONS"
printf 'JAVA_TOOL_OPTIONS=%s\n' "$JAVA_TOOL_OPTIONS"
printf 'JAVA_OPTS=%s\n' "$JAVA_OPTS"
~~~

**Không ghi toàn bộ environment hoặc runtime arguments vào log công khai** nếu có password, token, secrets hoặc đường dẫn nhạy cảm. Thu thập cấu hình có **redaction**, quyền truy cập và thời hạn lưu phù hợp.

## 4. Những launcher options bị loại bỏ trong JDK 24

Oracle JDK 24 release notes ghi rõ các **launcher aliases sau không còn được `java` chấp nhận**:

| Flag đã bị loại bỏ trong **JDK 24** | Ý nghĩa lịch sử | Hướng xử lý |
|---|---|---|
| `-t` | Tùy chọn tracing/debug lịch sử | **Xóa**, chuyển sang công cụ chẩn đoán hiện hành |
| `-tm` | Tùy chọn tracing/debug lịch sử | **Xóa**, dùng `-Xlog`/JFR/JDK tools tùy vấn đề |
| `-checksource` | Kiểm tra nguồn theo cơ chế launcher rất cũ | **Xóa**; sử dụng build/`javac`/tests hiện hành |
| `-cs` | Alias của `-checksource` | **Xóa** |
| `-noasyncgc` | Tùy chọn về GC từ JVM đời cũ | **Xóa**; chọn collector được hỗ trợ và đo |
| `-Xfuture` | Tùy chọn tăng cường class verification cũ | **Xóa**; nếu cần mức xác minh rõ ràng, có thể dùng `-Xverify:all` |

Những tên này **không nên giữ trong startup scripts** dù code ứng dụng đã nâng lên Java 24. Khi `java` từ chối option, ứng dụng **không có cơ hội vào `main`** để tự xử lý lỗi.

### Các tùy chọn đã bị loại bỏ trước đó nhưng hay còn trong tài liệu cũ

Phần **Removed Java Options** của `java` manual JDK 24 còn liệt kê:

| Flag không còn được hỗ trợ trên JDK 24 | Hướng thay thế |
|---|---|
| `-XX:InitialRAMFraction=N` | `-XX:InitialRAMPercentage=P` khi thật sự cần |
| `-XX:MaxRAMFraction=N` | `-XX:MaxRAMPercentage=P` |
| `-XX:MinRAMFraction=N` | `-XX:MinRAMPercentage=P` |
| `-XX:+ScavengeBeforeFullGC` | Bỏ tùy chọn cũ và đánh giá hành vi collector hiện tại |

**Không chuyển “Fraction=N” thành “Percentage=N” theo cách thay chuỗi**: hai tùy chọn có **đơn vị khác nhau**. Ví dụ ratio `4` tương ứng tỷ lệ `1/4` = **25%** chứ không phải `4%`. Tuy vậy, sizing heap hiện nay còn chịu tác động của container limit, `-Xmx`, ergonomics, compressed references và bản HotSpot; phải **đo lại heap thực**, không tự chốt `25%` nếu chưa hiểu workload.

### Hành vi chạy thử

~~~shell
# Negative test trên Java 24+; kỳ vọng JVM từ chối:
java -Xfuture -version

# Dạng hợp lệ khi chủ động yêu cầu verify toàn bộ:
java -Xverify:all -version
~~~

Khi chạy **negative test**, hãy ghi **exit code và stderr**. Thông báo có thể là `Unrecognized option` hoặc `Unrecognized VM option` theo loại cờ/bản JDK. Không dựa vào đúng một câu chữ thông báo để phân loại tất cả flags.

## 5. Những launcher aliases deprecated trong JDK 24

Không phải tất cả cờ “cũ” đều đã bị loại. **JDK 24 deprecated for removal** bảy launcher aliases dưới đây, nhưng **vẫn nhận** chúng tại phiên bản đó.

| Alias deprecated từ JDK 24 | Tùy chọn thay thế | Ghi chú |
|---|---|---|
| `-verbosegc` | `-verbose:gc`; thường ưu tiên `-Xlog:gc*` | Unified Logging linh hoạt hơn |
| `-noclassgc` | `-Xnoclassgc` | Vẫn nên hỏi có cần vô hiệu hóa class unloading không |
| `-verify` | `-Xverify:all` | Không phải cách bật preview |
| `-verifyremote` | `-Xverify:remote` | **Alias cũ bị xóa trong JDK 27** |
| `-ss1m` | `-Xss1m` | Kích thước stack một Java thread |
| `-ms256m` | `-Xms256m` | Heap ban đầu |
| `-mx2g` | `-Xmx2g` | Heap tối đa |

**Ví dụ đổi cấu hình startup:**

~~~text
Cũ:
java -ms256m -mx2g -verbosegc -jar app.jar

Mới:
java -Xms256m -Xmx2g -Xlog:gc*=info -jar app.jar
~~~

**Không nhân bản option cũ và mới trong cùng lệnh**; việc hai cờ xung đột có thể dẫn tới giá trị không mong muốn. Với `-Xlog`, hãy xác minh cú pháp output/file rotation/format đúng phiên bản JDK. Nếu không muốn giữ GC logs ở mức chi tiết rộng, sử dụng mức log vừa đủ thay vì `gc*` cho mọi môi trường.

### Deprecated không phải removed

Trên **JDK 24–26**, `-noclassgc`/`-verifyremote` thường vẫn được nhận cùng warning. **JDK 27** xóa chính hai aliases này. Do đó một công việc migration nhắm JDK 24 nhưng đã biết sẽ chuyển lên 27 nên **thay chúng ngay**, tránh sửa lại hai lần.

### LockingMode trong JDK 24

JDK 24 cũng deprecate `-XX:LockingMode` cùng các mode **LM_LEGACY=1** và **LM_MONITOR=0**. HotSpot đã đổi **default sang LM_LIGHTWEIGHT=2 từ JDK 23**. Đây là chi tiết VM synchronization, không phải thuộc tính bảo đảm cho ứng dụng Java.

~~~text
Không nên giữ lâu dài:
-XX:LockingMode=0
-XX:LockingMode=1
~~~

Nếu từng ép một mode để né lỗi/performance regression, phải test lại `synchronized`, contention, virtual threads và GC trên JDK mới. **Đừng mặc định khóa Java đã thay đổi ngữ nghĩa**: các cam kết của Java monitor và Java Memory Model vẫn phải được VM bảo toàn.

## 6. Tùy chọn obsolete: JVM chấp nhận nhưng không làm điều bạn muốn

Một số option **obsolete** trong `java` manual JDK 24:

| Option | Tình trạng | Vì sao nên xóa |
|---|---|---|
| `--illegal-access=permit` / `=warn` / `=deny` | **Obsolete từ JDK 17** | Không còn bật relaxed strong encapsulation; phải dùng API public/module-specific remedy |
| Nhóm `-XX:RTM*` và `-XX:+UseRTMLocking` | Được liệt kê là **obsolete** trong manual JDK 24 | RTM locking cũ không còn là cơ chế hữu ích/được đảm bảo; các cờ này bị loại bỏ trong bản tiếp theo |

Ví dụ:

~~~shell
# Ví dụ rà soát cờ cũ; không giữ trong cấu hình mới:
java --illegal-access=permit -version
~~~

Nếu JVM chỉ cảnh báo và bỏ qua, **đó không phải thành công của cơ chế mở quyền truy cập**. Với thư viện reflection cần truy cập package nội bộ, hướng đúng là cập nhật thư viện, sử dụng APIs được hỗ trợ hoặc mở **một package/module cụ thể** bằng `--add-opens` như một biện pháp tương thích có giới hạn và được đánh giá.

**Đừng đổi sang `jdk.internal.*` chỉ để né flag obsolete.** Điều đó tạo nợ kỹ thuật và có thể làm hỏng ứng dụng ở JDK sau.

## 7. JDK 24: ZGC chuyển hẳn sang generational

**JEP 490** loại bỏ **non-generational ZGC** trong JDK 24. Điều này ảnh hưởng cả **cờ lựa chọn mode** và **hành vi mặc định của collector**.

~~~text
Trước Java 24:
-XX:+UseZGC
-XX:+ZGenerational
-XX:-ZGenerational  (để chọn non-generational mode ở những JDK cũ)

Java 24+:
-XX:+UseZGC
# ZGC chỉ còn generational mode; không cần/còn ZGenerational option.
~~~

| Kịch bản | JDK 24+ |
|---|---|
| Chọn ZGC bằng `-XX:+UseZGC` | **Được hỗ trợ** trên build/nền tảng có ZGC |
| Muốn non-generational bằng `-XX:-ZGenerational` | **Không thể**, mode này đã bị loại |
| Cứ thêm `-XX:+ZGenerational` như config cũ | **Không nên**: cờ đã bị loại bỏ |
| Muốn đánh giá hiệu năng | Giữ collector ZGC, đo CPU, heap headroom, throughput, p95/p99 và GC logs |

**Không coi ZGC là default collector của mọi JDK.** Nó chỉ được chọn khi môi trường/JVM options yêu cầu hoặc theo cấu hình cụ thể của runtime. Chuyển mode của ZGC không đồng nghĩa chuyển default của **toàn JVM** từ G1 sang ZGC.

### Cách xác minh collector thực

~~~shell
java -XX:+UseZGC -Xlog:gc=info -version
java -XX:+UseG1GC -Xlog:gc=info -version
~~~

Lệnh `-version` kiểm tra JVM nhận collector, **không tạo workload đủ để so pause/throughput**. Muốn đánh giá tác động, chạy **cùng ứng dụng và cùng tải** với GC logs/JFR.

## 8. Security Manager: không phải một flag obsolete có thể bỏ qua

**JEP 486** từ JDK 24 khiến Security Manager **bị vô hiệu hóa vĩnh viễn**. Cấu hình:

~~~shell
# Negative test trên JDK 24+: làm JVM dừng trước main().
java -Djava.security.manager=allow -version
~~~

Những cách như `-Djava.security.manager` không giá trị, `=allow`, `=default` hoặc class name custom **đều có thể gây VM initialization error**. **`=disallow`** vẫn được phép nhưng **không bật bất kỳ sandbox nào**, và không cần giữ vì chức năng đã bị tắt.

| Cấu hình | Kết quả từ JDK 24 |
|---|---|
| Không đặt `java.security.manager` | JVM chạy, không có Security Manager |
| `-Djava.security.manager=disallow` | JVM chạy, vẫn không có Security Manager |
| `-Djava.security.manager=allow` | **Fail lúc VM initialization** |
| `-Djava.security.manager=default` | **Fail trước main** |
| `-Djava.security.manager` (rỗng) | **Fail trước main** |
| `-Djava.security.policy=...` | Không phục hồi Security Manager; policy cũ không còn sandbox |

**Không chỉ xóa flag và tự coi sản phẩm đã an toàn.** Nếu ứng dụng từng dựa vào Security Manager để cô lập plugin, phải thiết kế lại bằng **process isolation, quyền hệ điều hành, container sandbox và business authorization** phù hợp. `--add-opens`, `--enable-preview` và thêm policy file **không khôi phục** Security Manager.

## 9. Dòng thời gian sau Java 24: JDK 25, 26, 27

Từ góc nhìn “cờ JVM còn dùng được?”, các mốc sau quan trọng khi lập kế hoạch nâng cấp dài hạn.

| Bản JDK | Thay đổi có ảnh hưởng flags hoặc defaults | Hành động |
|---|---|---|
| **24** | Xóa các launcher options cổ; ZGC chỉ generational; Security Manager disabled; launcher aliases cũ deprecated; Compact Object Headers **experimental, off** | Xóa cờ bị loại, thử startup, kiểm tra collector |
| **25** | `-XX:[+/-]UseCompressedClassPointers` **deprecated**; Compact Object Headers trở thành product feature nhưng **tắt mặc định** | Không thiết kế dựa trên uncompressed class pointers |
| **26** | Tiếp tục các cơ chế compact headers/product và các thay đổi GC/runtime của bản phát hành | So flags/defaults theo đúng build |
| **27** | `UseCompressedClassPointers` **obsolete**; xóa một nhóm launcher/verification flags; G1 default **mọi môi trường**; Compact Object Headers **bật mặc định**; JVMCI bị loại | Loại bỏ flags bỏ qua/không nhận, chạy A/B về heap/GC/startup |

### 9.1. JDK 27 xóa thêm các tùy chọn cũ

Theo Oracle release notes JDK 27:

| Cờ bị xóa trong JDK 27 | Phương án |
|---|---|
| `-noclassgc` | `-Xnoclassgc` nếu vẫn có nhu cầu (cân nhắc kỹ việc tắt class unloading) |
| `-verifyremote` | `-Xverify:remote` |
| `-noverify` | **Không có cách thay thế** để tiếp tục tắt verification như trước |
| `-Xverify:none` | **Không có cách thay thế** để tắt toàn bộ verification |

Việc xóa `-noverify`/`-Xverify:none` hướng tới giữ xác minh class file. **Không** cố tìm một flag “mới hơn” làm VM bỏ qua kiểm tra an toàn tương đương.

### 9.2. JDK 27: UseCompressedClassPointers obsolete

Ở **JDK 25**, `-XX:+UseCompressedClassPointers` hoặc `-XX:-UseCompressedClassPointers` bị **deprecated**. Trong **JDK 27**, cả hai dạng đều **obsolete và bị bỏ qua**, với cảnh báo theo release notes; HotSpot dùng **compressed class pointers**.

~~~text
Nên bỏ khỏi bộ flags cho JDK 27:
-XX:+UseCompressedClassPointers
-XX:-UseCompressedClassPointers
~~~

**Không dùng `-XX:-UseCompressedClassPointers` để “đưa object headers về bố cục cũ” trong JDK 27.** Flag đó không còn tác dụng. Nếu đang thực hiện A/B Compact Object Headers trong JDK 27, dùng `-XX:-UseCompactObjectHeaders` **chỉ ở bản hiện còn cho phép**, vì tùy chọn tắt này dự kiến sẽ bị deprecated/loại bỏ sau JDK 27.

### 9.3. JDK 27: đổi tên một cờ của G1

`-XX:InitiatingHeapOccupancyPercent` đã được **đổi tên thành `-XX:G1IHOP`** vì nó thuộc G1. Trên **JDK 27**, tên cũ **vẫn được nhận nhưng đã deprecated**, nên có thể chuyển:

~~~text
Cũ: -XX:InitiatingHeapOccupancyPercent=45
Mới: -XX:G1IHOP=45
~~~

Dữ liệu `45` ở đây chỉ **minh họa cú pháp**, **không phải giá trị tuning được khuyến nghị** cho mọi hệ thống. Trước khi giữ một IHOP override, phải hỏi G1 adaptive heuristics hiện tại có phù hợp hơn không.

### 9.4. JDK 27: JVMCI và UseGraalJIT không còn

JDK 27 loại bỏ **experimental JVM Compiler Interface (JVMCI)** khỏi HotSpot, gồm các module/cờ liên quan và `-XX:+UseGraalJIT`. Nếu hệ thống sử dụng tính năng JIT thông qua JVMCI hoặc cờ chứa `JVMCI`, đây là một **blocker nâng cấp cần giải quyết theo vendor/compiler architecture**, không chỉ “đổi tên flag”.

**Không suy ra Java JIT bình thường đã bị xóa**: HotSpot vẫn có JIT compiler được hỗ trợ. Tính năng bị xóa là **JVMCI experimental interface** cùng cơ chế dựa trên nó trong build được đề cập, không phải mọi tối ưu hóa runtime.

## 10. Default thay đổi: ứng dụng có thể chạy nhưng khác trước

Một ứng dụng có **cùng file JAR** và **cùng câu lệnh** vẫn có thể thay đổi hiệu năng, dung lượng hoặc hành vi khi nâng từ JDK 21/23 lên 24/27.

### 10.1. Default GC khi không chỉ định -XX:+Use...GC

**JEP 523** khiến **JDK 27 chọn G1 mặc định trong mọi môi trường**, bao gồm container/máy hạn chế CPU/RAM. Trước đó, HotSpot thường chọn **G1** ở môi trường phổ biến, nhưng có thể chọn **Serial GC** khi chỉ có một CPU hoặc dung lượng bộ nhớ thấp.

**Không nhầm:** JEP 523 **không xóa Serial GC**. Bạn vẫn có thể chọn `-XX:+UseSerialGC` nếu workload đo được tốt hơn với Serial. Nếu ứng dụng đã chọn collector rõ ràng, thay đổi **default** không tự thay collector.

~~~shell
# Quan sát collector được HotSpot chọn tự động:
java -Xlog:gc=info -version

# Thử lựa chọn rõ ràng trên môi trường thử nghiệm:
java -XX:+UseSerialGC -Xlog:gc=info -version
java -XX:+UseG1GC    -Xlog:gc=info -version
~~~

**Không suy đoán default của toàn bộ JVM chỉ từ `-Xmx`**. Container CPU quota, memory limit và distribution cũng có thể ảnh hưởng lựa chọn và sizing.

### 10.2. Compact Object Headers thay đổi default trong JDK 27

- **JDK 24 — JEP 450:** experimental, tắt mặc định; muốn thử phải dùng `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`.
- **JDK 25/26 — JEP 519:** product feature nhưng **tắt mặc định**; bật bằng `-XX:+UseCompactObjectHeaders`.
- **JDK 27 — JEP 534:** **bật mặc định**; có thể **tạm** tắt bằng `-XX:-UseCompactObjectHeaders` để so sánh, với lưu ý flag tắt có thể bị loại trong tương lai.

Header nhỏ hơn có thể làm **footprint object nhỏ giảm**, nhưng hiệu quả với từng class còn phụ thuộc alignment/field layout. Không khẳng định toàn bộ heap/RSS giảm theo một tỷ lệ cố định, và cần kiểm tra serialization/native agents/JNI nếu thư viện giả định bố cục HotSpot nội bộ.

~~~shell
# Trên JDK 27: so sánh thử nghiệm cùng một JVM/build và workload.
java -Xlog:gc=info -jar app.jar
java -XX:-UseCompactObjectHeaders -Xlog:gc=info -jar app.jar
~~~

### 10.3. Lightweight locking và các chế độ cũ

Từ **JDK 23**, default `LockingMode` là lightweight. JDK 24 deprecate modes cũ (`0`/`1`). Nên kiểm thử monitor contention, `synchronized` và virtual threads thay vì ép flag chỉ để tái tạo bố cục/khóa legacy.

### 10.4. Trạng thái tính năng theo phiên bản không đồng nhất với default

| Tính năng | JDK 24 | JDK 25–26 | JDK 27 |
|---|---|---|---|
| **Generational Shenandoah** | **Experimental** — cần `UnlockExperimentalVMOptions`, build có Shenandoah | **Product**, vẫn chọn tường minh | **Product**, vẫn chọn tường minh; default mode của Shenandoah vẫn `satb` |
| **Compact headers** | Experimental, off | Product, off | Product, **on** |
| **ZGC generational** | **Bắt buộc** (non-generational bị loại) | Tiếp tục | Tiếp tục |
| **G1 GC default toàn JVM** | Thường G1, ngoại lệ môi trường nhỏ có thể Serial | Theo môi trường | **G1 mọi môi trường** |
| **Security Manager** | Không thể bật | Không thể bật | Không thể bật |

Không lấy các hướng dẫn cho JDK 28 hoặc JEP chưa phát hành để nói default của JDK 27 đã đổi. Với tính năng thử nghiệm, luôn kiểm tra **cờ unlock và khả năng thực sự của bản phân phối**.

## 11. Kiểm tra flags đang được áp dụng bằng chính JVM

### 11.1. PrintFlagsFinal và PrintCommandLineFlags

~~~shell
java -XX:+PrintCommandLineFlags -version
java -XX:+PrintFlagsFinal -version
~~~

`PrintCommandLineFlags` cho biết một số VM options xuất hiện trên dòng lệnh hoặc được chọn/thiết lập. `PrintFlagsFinal` in **danh sách rất dài** các HotSpot flags và giá trị **đang có hiệu lực**, cùng metadata như default/command-line/ergonomic tùy phiên bản.

Tìm flag quan trọng trên Bash:

~~~bash
java -XX:+PrintFlagsFinal -version 2>&1 |
    grep -E 'UseG1GC|UseSerialGC|UseZGC|UseCompactObjectHeaders|MaxRAMPercentage'
~~~

Trong PowerShell:

~~~powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String 'UseG1GC|UseSerialGC|UseZGC|UseCompactObjectHeaders|MaxRAMPercentage'
~~~

**Lưu ý:**

- Một flag **không còn tồn tại hoặc đã obsolete** có thể **không xuất hiện** trong `PrintFlagsFinal`. Đừng diễn giải sự vắng mặt là `false`.
- Flag experimental hoặc diagnostic có thể cần unlock tương ứng trước khi được nhìn thấy.
- Giá trị default có thể đã thay đổi vì **vendor, CPU architecture, heap sizing, container** hoặc VM ergonomics.
- Lệnh `-version` không đại diện đầy đủ hành vi của **ứng dụng dưới tải**; nó chỉ kiểm tra startup và giá trị cấu hình.

### 11.2. jcmd trên JVM đang chạy

~~~shell
jcmd -l
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
jcmd <PID> VM.flags -all
~~~

Thay `<PID>` bằng process ID thực tế. `jcmd` phải được phép attach vào process đích; trên container có thể chịu hạn chế namespace, user và runtime image. `VM.command_line` hiển thị command line thực, còn `VM.flags` hiển thị các tùy chọn và giá trị hiện hành; kết hợp hai nguồn để phân biệt điều **được yêu cầu** với điều **được JVM áp dụng**.

**Không gửi nguyên output `VM.command_line` ra hệ thống log không tin cậy**: command line có thể chứa thông tin cấu hình nhạy cảm. Dùng quyền truy cập hạn chế, redaction, và bảo vệ artifacts từ CI.

### 11.3. Đọc HotSpot flags qua Java MXBean

Tạo file **`JVMFlagProbe.java`**:

~~~java
import java.lang.management.ManagementFactory;
import java.util.List;

import com.sun.management.HotSpotDiagnosticMXBean;
import com.sun.management.VMOption;

public final class JVMFlagProbe {

    public static void main(String[] args) {
        System.out.println("Java: "
                + System.getProperty("java.runtime.version"));
        System.out.println("VM: "
                + System.getProperty("java.vm.name"));
        System.out.println("CPU available: "
                + Runtime.getRuntime().availableProcessors());

        HotSpotDiagnosticMXBean bean =
                ManagementFactory.getPlatformMXBean(
                        HotSpotDiagnosticMXBean.class);

        if (bean == null) {
            System.out.println("HotSpotDiagnosticMXBean unavailable");
            return;
        }

        List<String> options = List.of(
                "UseG1GC",
                "UseSerialGC",
                "UseZGC",
                "UseCompactObjectHeaders",
                "UseCompressedClassPointers",
                "MaxRAMPercentage",
                "LockingMode",
                "G1IHOP"
        );

        for (String name : options) {
            try {
                VMOption option = bean.getVMOption(name);
                System.out.printf("%s=%s (origin=%s)%n",
                        name, option.getValue(), option.getOrigin());
            } catch (IllegalArgumentException ex) {
                // Một flag có thể không tồn tại/không lộ diện ở JVM này.
                System.out.println(name + "=<not available>");
            }
        }
    }
}
~~~

Chạy trên **JDK 24+** HotSpot có module `jdk.management`:

~~~shell
javac JVMFlagProbe.java
java JVMFlagProbe
java -XX:+UseG1GC JVMFlagProbe
~~~

Nếu ứng dụng là **named module**, thêm `requires jdk.management;` trong `module-info.java` (và cần đúng runtime có module này). Đây là **ví dụ quan sát**, không thể diễn giải kết quả `<not available>` như một giá trị mặc định. Một số flags đã obsolete ở JDK 27 như `UseCompressedClassPointers` sẽ không còn được trình bày như flags có hiệu lực.

**Không hard-code expected output của `PrintFlagsFinal` hoặc `getVMOption`**: các giá trị thay đổi theo JDK, máy và runtime options. Test kiểm tra loại dữ liệu, nguồn configuration và hành vi nghiệp vụ phù hợp.

## 12. Cách xử lý khi JVM báo lỗi startup

Ví dụ một service thất bại ngay sau khi đổi base image từ Java 21 sang 24:

~~~text
Unrecognized option: -Xfuture
Error: Could not create the Java Virtual Machine.
~~~

Cách điều tra:

1. **Chụp lại JDK chính xác**: vendor, full version/build, Java home, OS/arch.
2. **Lấy dòng lệnh thực tế** do wrapper và môi trường kết hợp, không chỉ chuỗi trong README.
3. **Phân loại option** bằng Oracle `java` manual và release notes **đúng JDK đích**.
4. **Xóa hoặc thay đúng option gây lỗi**; không xóa toàn bộ memory/GC tuning một cách ngẫu nhiên.
5. Chạy lại **startup smoke test** và xem có **warning deprecated/obsolete khác** xuất hiện tiếp không.
6. Sau khi process chạy, kiểm tra **flags thực**, readiness, GC logs và application behavior.
7. Chỉ khi đạt smoke tests mới thực hiện benchmark/performance/security regression tests.

### Không sử dụng IgnoreUnrecognizedVMOptions để che lỗi

~~~shell
# KHÔNG khuyến nghị như cách migration:
java -XX:+IgnoreUnrecognizedVMOptions -Xfuture -jar app.jar
~~~

`-XX:+IgnoreUnrecognizedVMOptions` có thể khiến một số VM options không nhận dạng được bị **bỏ qua**, nhưng nó **không sửa ý nghĩa** cấu hình cũ; lại có thể che các lỗi đánh máy ở `-Xmx`, GC flags hoặc cấu hình quan trọng. **Không bảo đảm** nó sẽ khiến mọi launcher error/property error trở thành hợp lệ (ví dụ Security Manager). Trong production nên **fail fast với flag sai** để lỗi không ẩn sau một hệ thống tưởng đang được giới hạn/tối ưu.

### Phân biệt ba tín hiệu

| Log / kết quả | Nghĩa | Điều cần làm |
|---|---|---|
| `Unrecognized option / VM option`, exit nonzero | Option removed/unknown | Đối chiếu manual, xóa/thay |
| `Ignoring option ... support was removed` | Option obsolete, thường JVM vẫn chạy | Xóa cờ và kiểm tra tác động |
| `Option ... is deprecated` | Tùy chọn có thể còn thực thi nhưng sắp bị bỏ | Thay bằng API/flag còn hỗ trợ, không coi là lỗi fatal ngay |
| Không warning, JVM chạy nhưng hiệu năng khác | Default/ergonomics changed, workload hoặc config thay | So `PrintFlagsFinal`/GC logs, đo A/B |

## 13. Cách thử một bộ JVM flags trước khi chạy ứng dụng

### Bash/Linux/macOS

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Chỉ minh họa: chọn flags còn hiệu lực trên JDK đích.
java -Xms256m -Xmx1g -Xlog:gc=info -version

# Chỉ chạy app khi bước preflight trước đó thành công.
java -Xms256m -Xmx1g -Xlog:gc=info -jar app.jar
~~~

`app.jar` là tên file minh họa: thay bằng artifact đã xây dựng. `set -euo pipefail` khiến script dừng khi lệnh preflight trả nonzero trong ngữ cảnh đơn giản này; với script thật còn cần xử lý signals, logging và child process ownership.

### PowerShell

~~~powershell
java -Xms256m -Xmx1g '-Xlog:gc=info' -version
if ($LASTEXITCODE -ne 0) {
    throw "JVM option preflight failed"
}

java -Xms256m -Xmx1g '-Xlog:gc=info' -jar app.jar
if ($LASTEXITCODE -ne 0) {
    throw "Application exited with an error"
}
~~~

Lệnh `-version` chứng minh một phần cú pháp startup **được JVM chấp nhận**; nó **không** kiểm tra classpath, agents, CDS/AOT archive, service dependencies hoặc quyền truy cập. Phải chạy **toàn bộ bộ flags cuối cùng** trong smoke test gần production, rồi thực hiện readiness/integration tests.

### Cờ cần quan sát nhưng không nên mặc định ép

**Không cần đưa một rừng `-XX` flags vào mọi Java service**. Nhiều giá trị HotSpot được tính bằng ergonomics và đã thay đổi cùng workload. Khởi đầu từ ít cờ, ví dụ `-Xmx` theo memory budget, GC logging hợp lý và collector nếu có yêu cầu rõ. Chỉ giữ các tuning overrides có **benchmark hợp lệ**.

## 14. So sánh hai JDK công bằng: tách phiên bản và flag

**Lỗi đánh giá phổ biến:** Chạy bản cũ với 20 tuning flags và bản mới với default, thấy throughput chênh lệch rồi kết luận toàn bộ thay đổi do một flag.

Thay vào đó thiết kế **hai phép so sánh riêng**:

1. **Tính tương thích:** Cùng app artifact và workload, kiểm tra JDK đích với **bộ flags hợp lệ**, so behavior/functional correctness.
2. **Tuning trong một JDK:** Giữ **một JDK/build**, cùng host/CPU quota/heap/GC, chỉ đổi một flag để biết tác động riêng của nó.

~~~mermaid
flowchart TD
    A["Inventory app + vendor + flags"] --> B["Bỏ removed/obsolete và sửa deprecated"]
    B --> C["Startup smoke test + PrintFlagsFinal"]
    C --> D["Functional/security/integration tests"]
    D --> E["Baseline trên JDK đích với defaults"]
    E --> F["A/B từng override trên cùng JDK"]
    F --> G["Quan sát heap/GC/CPU/latency/throughput"]
    G --> H{"Đạt mục tiêu?"}
    H -->|"Không"| I["Giữ default hoặc rollback flag"]
    H -->|"Có"| J["Canary + theo dõi + document"]
~~~

### Các chỉ số nên so

| Chỉ số | Vì sao cần |
|---|---|
| **Startup/ready-to-serve** | Cờ CDS/AOT/JIT hoặc GC có thể đổi thời gian khởi động |
| **Heap used/live set** | Collector và compact headers thay footprint |
| **RSS/native memory** | `-Xmx` không phải giới hạn toàn bộ process memory |
| **GC pause p95/p99 và count** | Default collector/mode thay hành vi GC |
| **Throughput và latency p95/p99** | Đánh giá ảnh hưởng trực tiếp đến người dùng |
| **CPU throttling / CPU time** | Container quota/GC/JIT có thể đổi mức tiêu thụ |
| **Error rate, OOM, startup failure** | Phân biệt hiệu năng với sự cố chức năng |
| **Số class, thread và memory pressure** | Tìm ảnh hưởng không thể thấy chỉ ở heap |
| **JVM warnings và actual flags** | Không được giữ obsolete options vô tác dụng |

**Không bịa kết quả benchmark.** Tất cả giá trị số trong bảng dưới đây phải đến từ CI/load test đã chạy thật trên môi trường xác định.

## 15. Bảng audit flags có thể dùng trong dự án

| Cờ trong script cũ | Trạng thái JDK 24 | Trạng thái JDK 27 | Hành động |
|---|---|---|---|
| `-Xfuture` | Removed | Removed | Bỏ; khi cần dùng `-Xverify:all` |
| `-t`, `-tm`, `-cs` | Removed | Removed | Bỏ |
| `-noasyncgc` | Removed | Removed | Bỏ |
| `-verbosegc` | Deprecated | Không nên dùng lâu dài | Dùng `-Xlog:gc` |
| `-noclassgc` | Deprecated | **Removed** | Chỉ khi cần: `-Xnoclassgc` |
| `-verifyremote` | Deprecated | **Removed** | `-Xverify:remote` |
| `-noverify`, `-Xverify:none` | Legacy/đang tiến tới removal | **Removed** | Bỏ, không có bản thay thế tương đương |
| `-ms`, `-mx`, `-ss` | Deprecated aliases | Tránh alias | `-Xms`, `-Xmx`, `-Xss` |
| `--illegal-access=permit` | **Obsolete** | Không là giải pháp | Bỏ; sửa thư viện/module access |
| `-XX:-ZGenerational` | Không còn hỗ trợ | Không còn hỗ trợ | Bỏ; ZGC chỉ generational |
| `-Djava.security.manager=allow` | **Startup error** | **Startup error** | Bỏ, thay kiến trúc security |
| `-XX:LockingMode=0/1` | Deprecated | Không dựa vào mode cũ | Bỏ override, test concurrency |
| `-XX:-UseCompressedClassPointers` | Cần xem đúng build | **Obsolete, ignored** | Bỏ; không dùng để đổi header |
| `-XX:InitiatingHeapOccupancyPercent=N` | Flag G1 cũ có hiệu lực | Deprecated alias | Ưu tiên `-XX:G1IHOP=N` nếu cần |
| `-XX:+UseGraalJIT`/`JVMCI` flags | Tính năng experimental phụ thuộc build | **Removed JVMCI** | Phân tích compiler strategy/vendor |
| Không chỉ định GC | HotSpot có thể chọn Serial ở môi trường nhỏ | **G1 mặc định mọi môi trường** | A/B hoặc chọn GC rõ ràng nếu cần |
| Không chỉ định compact headers | **Off** | **On** | Benchmark và rà native agents |

**Bảng này không phải danh mục đầy đủ mọi flag từng tồn tại.** Những flags còn lại phải được kiểm theo **Oracle `java` manual và release notes đúng phiên bản**, cùng behavior thực tế của JDK vendor/distribution.

## 16. Checklist triển khai và rollback

### Trước khi nâng JDK

- [ ] Ghi **JDK vendor, full build, architecture**, container image digest và khả năng hỗ trợ của runtime.
- [ ] Thu thập **tất cả** JVM startup flags từ CLI, môi trường, `@argfile`, test/worker JVMs và deployment manifests.
- [ ] Phân loại từng cờ thành supported/deprecated/obsolete/removed/default-sensitive.
- [ ] Xóa **removed/obsolete**; thay các alias deprecated có replacement còn hiệu lực.
- [ ] Đánh giá cấu hình **ZGC**, **Security Manager**, **reflection/module access**, **LockingMode**, **JVMCI** nếu hiện diện.
- [ ] Ghi lại các default-sensitive flags về GC, heap/compact headers, container/CPU quotas.
- [ ] Không sử dụng `-XX:+IgnoreUnrecognizedVMOptions` để “chữa” lỗi startup.

### Khi kiểm thử

- [ ] Chạy `java --version`, `-XX:+PrintFlagsFinal -version` và smoke test **bộ flags cuối cùng**.
- [ ] Chạy main app, kiểm tra **readiness**, logs, exit status và integrations.
- [ ] Thu `jcmd ... VM.command_line`/`VM.flags` nếu có quyền và runtime hỗ trợ.
- [ ] Test **functional correctness**, security, serialization, native agents/JNI, GC và concurrency.
- [ ] Chạy benchmark dưới workload đại diện với memory/CPU limit thực.
- [ ] Xác định và document ngưỡng chấp nhận về latency, throughput, RSS, GC pauses.

### Khi rollout

- [ ] Canary trên môi trường phù hợp; không nâng JDK, GC, heap và collector flags cùng một thời điểm nếu có thể tách.
- [ ] Theo dõi **startup failures**, warnings, OOM, GC metrics, latency/throughput và CPU throttling.
- [ ] Giữ **JDK/container image + bộ flags cũ đã kiểm thử** để rollback có kiểm soát.
- [ ] Sau khi ổn định, **xóa hẳn các flags tạm** và cập nhật documentation/CI.
- [ ] Định kỳ kiểm tra release notes mỗi khi nâng JDK update/minor/major mới.

**Điều kiện dừng rollout:** Có startup error, một flag quan trọng bị ignored, thiếu test coverage cho thay đổi security/GC, hoặc các chỉ số sản phẩm vượt ngưỡng đã chấp nhận.

## 17. Troubleshooting thường gặp

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `Unrecognized option: -Xfuture` | Flag bị xóa trong JDK 24 | Bỏ; dùng `-Xverify:all` nếu cần kiểm tra bytecode |
| `-noclassgc` dùng được trên JDK 24 nhưng lỗi JDK 27 | Deprecated rồi **removed** | Bỏ hoặc đổi `-Xnoclassgc` nếu vẫn thật sự cần |
| `-Xverify:none` không khởi động JDK 27 | Đã bị xóa | Bỏ; không có cờ tắt verification tương đương |
| Log `Ignoring option UseCompressedClassPointers` | Flag obsolete từ JDK 27 | Xóa; JVM luôn dùng compressed class pointers |
| `-XX:-ZGenerational` không được nhận | Non-generational ZGC đã bị loại JDK 24 | Xóa flag, đo lại generational ZGC |
| VM báo `Enabling a Security Manager is not supported` | `java.security.manager` cố bật/cho phép | Bỏ property; thiết kế security khác |
| GC thay đổi dù không thêm flags | Default GC thay khi nâng JDK, nhất là JDK 27 container nhỏ | Xem `-Xlog:gc`, `PrintFlagsFinal`; benchmark G1/Serial |
| Heap footprint thay khi lên JDK 27 | Compact headers được bật mặc định | Đo object histogram, heap/RSS; test agent assumptions |
| Lỗi `UseGraalJIT` hoặc JVMCI flags trên 27 | JVMCI đã bị loại | Bỏ flags và đánh giá JIT thay thế phù hợp |
| `PrintFlagsFinal` không có flag muốn tìm | Flag removed/obsolete, diagnostic/experimental bị khóa, khác JVM | Kiểm tra manual/vendor, thử startup cụ thể |
| JVM chạy nhưng RSS cao hơn | Heap, native memory, GC, thread stacks, metaspace thay | Đo NMT/JFR/OS/container metrics; đừng quy ngay cho một flag |
| Lỗi chỉ xảy ra ở container | Image, CPU quota, memory limit hoặc env vars khác | So runtime thực, command line, `XshowSettings:system` |
| CI qua nhưng production fail | Test JVM thiếu flags/agents của production | Smoke test **cấu hình hợp nhất cuối cùng** và nested JVMs |
| Không thấy warning dù có option lỗi thời | Có thể bị ignored, option chỉ chạy ở process khác hoặc output bị redirect | Dò stderr, exit status, effective flags |
| Bật `IgnoreUnrecognizedVMOptions` khiến lỗi “biến mất” | Flag sai có thể bị âm thầm bỏ qua | Xóa masking, sửa root cause, thêm preflight gate |

## 18. Bài tập thực hành

1. **Phân loại:** Giải thích khác nhau giữa **deprecated**, **obsolete**, **removed** và **default changed** bằng một ví dụ JVM cho mỗi loại.
2. **JDK 24 removed:** Cho một script chứa `-Xfuture -t -noasyncgc`. Sửa thành lệnh hợp lệ, nêu vì sao không có replacement 1:1 cho mọi flag.
3. **Heap sizing:** Vì sao `-XX:MaxRAMFraction=4` không được thay máy móc bằng `-XX:MaxRAMPercentage=4`? Khi nào nên chọn `-Xmx` cố định?
4. **Deprecated aliases:** Đổi `-ms256m -mx2g -ss1m -verbosegc` sang dạng chuẩn, giải thích mức logging phù hợp.
5. **JDK 27 validation:** Một container image còn `-noclassgc -verifyremote -Xverify:none`. Cờ nào có replacement, cờ nào phải bỏ?
6. **Obsolete:** Giải thích tại sao `-XX:-UseCompressedClassPointers` bị ignored ở JDK 27 nguy hiểm nếu người vận hành tưởng nó đã tắt compression.
7. **ZGC:** So sánh cấu hình ZGC trước và sau JDK 24; vì sao `ZGenerational` không còn là công tắc mode?
8. **Security Manager:** Một service dùng `-Djava.security.manager=allow`. Vì sao VM fail trước main? Bạn cần kiểm tra ranh giới bảo mật gì trước khi bỏ?
9. **GC default:** Vì sao cùng app không đặt GC có thể chạy Serial trên container JDK 24 nhưng G1 trên JDK 27?
10. **Compact headers:** Hãy lập thử nghiệm A/B trên **cùng JDK 27** để đánh giá `-XX:-UseCompactObjectHeaders` thay vì so giữa hai máy/phiên bản khác nhau.
11. **PrintFlagsFinal:** Chạy `JVMFlagProbe` và `PrintFlagsFinal` trên runtime hiện có; đối chiếu `UseG1GC`, `UseCompactObjectHeaders`, `MaxRAMPercentage`.
12. **Nguồn ẩn:** Vì sao lệnh `java -jar app.jar` có thể thất bại bởi một flag không xuất hiện trong shell command? Lập danh sách nơi kiểm `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS` và `@argfile`.
13. **Module internals:** Một thư viện cần `--illegal-access=permit` để chạy. Tại sao cờ obsolete không sửa được lỗi reflective access? Đề xuất phương án đúng.
14. **JVMCI:** Dự án dùng `-XX:+UseGraalJIT` khi nâng JDK 27. Vì sao chỉ bỏ flag không đủ để khẳng định hiệu năng vẫn tương đương?
15. **Tuning A/B:** Viết checklist giữ cố định JDK, CPU, memory, collector, load khi chỉ thử thay một flag G1.
16. **CI gate:** Thiết kế job kiểm tra startup JVM flags và fail khi có warning obsolete, lỗi removed hoặc sự thay đổi default chưa được phê duyệt.
17. **Incident:** Một service chạy được trên JDK 27 nhưng `VM.flags` không còn `UseCompressedClassPointers`. Hãy điều tra theo đúng nghĩa obsolete và đề xuất cách sửa cấu hình.
18. **Rollback:** Nếu việc bật compact headers mặc định làm native agent lỗi, làm sao cô lập nguyên nhân và rollback có thời hạn thay vì duy trì `-XX:-UseCompactObjectHeaders` vĩnh viễn?

**Tiêu chí hoàn thành:** Bạn có thể rà soát startup flags của một Java service, phân loại rõ **removed/obsolete/deprecated/default change**, loại bỏ cấu hình không còn hiệu lực trên **JDK 24–27**, xác minh bằng runtime tools và thực hiện A/B test có kiểm soát thay vì sao chép nguyên danh sách flags từ một JDK cũ.

## 19. Tài liệu tham khảo chính thức

1. Oracle, [JDK 24 Migration Guide — Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-and-components.html) — danh sách thay đổi và launcher options JDK 24.
2. Oracle, [`java` Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — **Deprecated / Obsolete / Removed Java Options**, `PrintFlagsFinal` và Unified Logging.
3. Oracle, [Consolidated JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) — launcher aliases deprecated, `LockingMode` và các thay đổi thực tế.
4. Oracle, [Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — ZGC, Security Manager và các rủi ro migration.
5. OpenJDK, [JEP 490: ZGC — Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — ZGC chỉ còn generational trên JDK 24+.
6. Oracle, [The Z Garbage Collector — JDK 24](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) — `ZGenerational` bị loại bỏ.
7. OpenJDK, [JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — `-Djava.security.manager` không thể kích hoạt manager từ JDK 24.
8. Oracle, [JDK 27 Migration Guide — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html) — các cờ bị xóa trong JDK 27.
9. Oracle, [Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — obsolete `UseCompressedClassPointers`, removed verification options, JVMCI, compact headers mặc định.
10. Inside Java, [JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/) — `G1IHOP` rename, deprecated/removed JVM flags và default implications.
11. OpenJDK, [JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — JDK 27 chọn G1 mặc định kể cả môi trường nhỏ.
12. OpenJDK, [JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534) — bật compact headers mặc định từ JDK 27.
13. OpenJDK, [JEP 450: Compact Object Headers (Experimental)](https://openjdk.org/jeps/450) — experimental trên JDK 24.
14. OpenJDK, [JEP 519: Compact Object Headers](https://openjdk.org/jeps/519) — product feature trên JDK 25.
15. Oracle, [`jcmd` Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html) — `VM.flags` và `VM.command_line`.
16. Oracle, [`HotSpotDiagnosticMXBean` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.management/com/sun/management/HotSpotDiagnosticMXBean.html) — đọc và quản lý HotSpot VM options.
17. Oracle, [Preparing for Migration — JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/preparing-migration.html) — thử chạy trên JDK đích, nâng libraries và quét các tùy chọn obsolete.
18. Oracle, [`java` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — xác nhận các cú pháp và nhóm options của bản đích.

> **Ghi nhớ:** Đừng giữ JVM options chỉ vì “chúng từng giúp Java 8/11/17 chạy nhanh”. **Removed** có thể khiến JVM không khởi động; **obsolete** bị bỏ qua; **deprecated** còn hoạt động nhưng không an toàn về tương thích lâu dài; **default changed** có thể đổi hành vi mà không tạo warning. Cần kiểm tra **toàn bộ lệnh JVM thực, runtime flags và workload**. Trên Java 24, đặc biệt chú ý launcher aliases bị xóa, **ZGC generational-only** và **Security Manager disabled**. Khi lên Java 27, kiểm tra **flags verification bị xóa, compressed class pointers obsolete, G1 default và compact headers mặc định bật**.
