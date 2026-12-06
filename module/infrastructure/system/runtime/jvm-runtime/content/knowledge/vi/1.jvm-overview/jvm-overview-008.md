# Kiến thức cần có và thứ tự học từ thực thi đến chẩn đoán runtime

Để hiểu JVM và xử lý được sự cố khi một ứng dụng Java đang chạy, bạn cần xây dựng kiến thức theo một trình tự có liên kết. Trước hết phải hiểu chương trình Java được biến thành bytecode và đi vào JVM như thế nào. Tiếp theo là cách JVM nạp lớp, thực thi phương thức, tối ưu mã và quản lý bộ nhớ. Sau đó mới đi sâu vào luồng, đồng bộ hóa và vòng đời tài nguyên. Khi đã nắm được các cơ chế này, bạn có thể đọc GC log, thread dump, heap dump và Java Flight Recorder (JFR) để giải thích một vấn đề runtime dựa trên bằng chứng.

Lộ trình này thuộc module **RUNTIME_JVM_RUNTIME**: khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên. Mục tiêu không phải ghi nhớ tên thật nhiều thành phần JVM, mà là hiểu một yêu cầu của chương trình đi qua runtime ra sao, dữ liệu và luồng thực thi thay đổi thế nào, rồi chọn đúng công cụ để quan sát khi hành vi thực tế khác kỳ vọng.

Sau bài học, bạn có thể:

- Xác định kiến thức Java, hệ điều hành và cấu trúc chương trình cần có trước khi học JVM internals.
- Giải thích được thứ tự từ biên dịch, nạp lớp, liên kết, khởi tạo đến thực thi bytecode và JIT.
- Kết nối cách thực thi với stack, heap, vùng nhớ native và hoạt động GC.
- Hiểu vì sao mô hình bộ nhớ Java, luồng và quản lý tài nguyên quan trọng đối với hiệu năng và độ ổn định.
- Chọn GC log, thread dump, heap dump, JFR và các lệnh chẩn đoán phù hợp với từng triệu chứng.
- Xây dựng một quy trình điều tra có giả thuyết, dữ liệu quan sát và bước xác minh.

## 1. Bắt đầu từ mô hình chương trình Java đang chạy

Trước khi học các thành phần bên trong JVM, hãy nắm đường đi cơ bản của một chương trình:

```mermaid
flowchart TD
    A[Mã nguồn Java .java] --> B[Compiler javac]
    B --> C[Bytecode trong .class]
    C --> D[JVM khởi động và nạp lớp]
    D --> E[Liên kết và khởi tạo lớp]
    E --> F[Thực thi bytecode]
    F --> G[Interpreter và JIT]
    G --> H[CPU, bộ nhớ và hệ điều hành]
    H --> I[Quan sát bằng log, dump và JFR]
```

Mã nguồn Java thường được `javac` biên dịch thành bytecode trong file `.class`. Bytecode là định dạng trung gian có thể được JVM tương thích thực thi. Khi chạy ứng dụng, JVM nạp các lớp cần thiết, liên kết và khởi tạo chúng theo yêu cầu, sau đó thực thi các phương thức. Tùy JVM và trạng thái chạy, bytecode có thể được diễn giải hoặc biên dịch thành mã máy. Trong suốt quá trình đó, JVM sử dụng bộ nhớ, tạo và điều phối luồng, tương tác với hệ điều hành và quản lý các tài nguyên mà ứng dụng yêu cầu.

Đây là mô hình tổng quát. Không phải mọi lớp đều được nạp ngay khi tiến trình khởi động, và không phải mọi phương thức đều được JIT biên dịch. Một số hoạt động chỉ diễn ra khi ứng dụng chạm đến lớp, phương thức hoặc tính năng tương ứng.

### Phân biệt JDK, JVM và ứng dụng Java

- **JVM (Java Virtual Machine):** máy ảo thực thi bytecode và cung cấp các dịch vụ runtime như quản lý bộ nhớ, nạp lớp, thực thi và hỗ trợ luồng.
- **JDK (Java Development Kit):** bộ công cụ phát triển, gồm compiler và các công cụ phục vụ build, chạy, quan sát hoặc chẩn đoán Java. Một bản JDK thường đi kèm một JVM.
- **Ứng dụng Java:** mã chương trình và thư viện mà JVM nạp để thực thi.

JRE là thuật ngữ thường dùng cho môi trường cần thiết để chạy ứng dụng Java. Cách phân phối runtime đã thay đổi qua các phiên bản JDK; vì vậy, khi làm việc với một môi trường cụ thể, hãy kiểm tra cấu trúc bản phân phối và phiên bản đang dùng thay vì giả định mọi máy đều có một thư mục JRE riêng.

Một số lệnh cơ bản giúp xác định môi trường:

```bash
java -version
javac -version
jcmd -l
```

`java -version` cho biết runtime đang được gọi từ PATH; `javac -version` cho biết compiler; `jcmd -l` liệt kê các tiến trình JVM mà công cụ có thể nhận diện trong phạm vi quyền truy cập hiện tại.

## 2. Kiến thức nền cần có

Bạn không cần trở thành chuyên gia compiler hay hệ điều hành trước khi học JVM. Tuy nhiên, một số kiến thức nền giúp giải thích đúng những gì quan sát được.

### 2.1. Java ở mức ngôn ngữ

Hãy chắc chắn bạn hiểu:

- Kiểu nguyên thủy và kiểu tham chiếu; biến lưu giá trị hay tham chiếu đến đối tượng.
- Class, object, interface, inheritance, method dispatch và constructor.
- Phạm vi biến, vòng đời biến cục bộ, tham số, biến instance và biến `static`.
- Exception, `try`/`catch`/`finally`, try-with-resources và luồng điều khiển khi có lỗi.
- Generics, lambda, reflection và annotation ở mức biết chúng ảnh hưởng thế nào đến mã được biên dịch hoặc runtime.
- Collection, iterator, stream và các cấu trúc dữ liệu thường gặp để nhận ra mẫu cấp phát hoặc giữ tham chiếu.

Ví dụ, nếu chưa phân biệt biến tham chiếu với đối tượng, rất dễ kết luận sai rằng khi một phương thức kết thúc thì đối tượng mà phương thức từng dùng cũng biến mất. Nếu chưa hiểu exception propagation, sẽ khó giải thích vì sao nhiều frame bị gỡ khi một ngoại lệ lan truyền.

### 2.2. Biên dịch và cấu trúc file class

Nên biết quy trình `javac`, classpath/module path, package, dependency và cấu trúc cơ bản của file `.class`. Đặc biệt, hãy nhận diện được bytecode, method descriptor, constant pool, exception table và các thuộc tính của phương thức.

Bạn có thể bắt đầu bằng:

```bash
javac Demo.java
javap -c -p Demo
javap -v Demo
```

`javap -c` hiển thị bytecode; `-p` bao gồm thành viên không public; `-v` hiển thị thêm metadata như constant pool và thuộc tính của class file. Mục tiêu ban đầu không phải tự đọc toàn bộ class file, mà là liên hệ được một cấu trúc trong mã Java với bytecode tương ứng.

### 2.3. Nền tảng hệ điều hành

JVM chạy như một tiến trình của hệ điều hành. Vì thế, bạn cần hiểu các khái niệm:

- Process và thread; trạng thái chạy, chờ, bị chặn và kết thúc.
- Virtual memory, address space, stack, heap ở cấp tiến trình và tài nguyên native.
- CPU, context switch, mức sử dụng CPU và khác biệt giữa thời gian CPU với thời gian chờ.
- File descriptor/handle, socket, file, giới hạn tiến trình và giới hạn số luồng.
- Biến môi trường, command-line arguments, signal và quyền của người dùng khi quan sát tiến trình.

Các khái niệm này giúp phân biệt bộ nhớ heap do GC quản lý với native memory do JVM hoặc thư viện native sử dụng; đồng thời giải thích vì sao ứng dụng có thể không tạo thêm được luồng dù heap vẫn còn dung lượng.

### 2.4. Công cụ dòng lệnh và cách đọc số liệu

Bạn nên sử dụng được terminal, đọc mã thoát của lệnh, tìm file log, lọc văn bản và ghi lại thời điểm xảy ra sự cố. Khi xem số liệu, cần phân biệt đơn vị byte, KiB, MiB, GiB; phần trăm sử dụng; giá trị tức thời; và xu hướng theo thời gian.

Không nên so sánh hai lần đo nếu chúng được lấy ở thời điểm, tải hoặc cấu hình khác nhau mà không ghi nhận sự khác biệt đó. Một con số heap sau GC, một giá trị RSS của tiến trình và tổng dung lượng bộ nhớ máy là ba đại lượng khác nhau.

## 3. Thứ tự học đề xuất

Lộ trình gồm bảy chặng. Mỗi chặng tạo nền tảng cho chặng tiếp theo và kết thúc bằng một việc thực hành để kiểm tra mức độ hiểu.

1. **Đường đi từ mã Java đến bytecode:** hiểu compiler, class file, bytecode và các lệnh thực thi cơ bản.
2. **Nạp lớp, liên kết và khởi tạo:** hiểu class loader, namespace lớp, verification, preparation, resolution và initialization.
3. **Execution engine và JIT:** hiểu interpreter, profiling, biên dịch tối ưu, inline và deoptimization.
4. **Mô hình bộ nhớ và GC:** hiểu stack, heap, vùng nhớ native, object reachability, GC roots và collector.
5. **Luồng, đồng bộ hóa và tài nguyên:** hiểu Java Memory Model, monitor, executor, vòng đời luồng và đóng tài nguyên.
6. **Đọc dữ liệu chẩn đoán:** thực hành GC log, thread dump, heap dump và JFR.
7. **Điều tra sự cố theo giả thuyết:** kết hợp các nguồn bằng chứng, tìm nguyên nhân và xác minh hiệu quả thay đổi.

### Chặng 1: Từ mã Java đến bytecode

**Cần học:** compiler tạo file `.class`; bytecode là gì; operand stack và local variables; method invocation và return; exception table; constant pool.

**Câu hỏi cần trả lời:** Một biểu thức Java được chuyển thành các lệnh bytecode nào? Đối số được truyền vào phương thức ra sao? Giá trị trả về đi đâu? Một ngoại lệ được biểu diễn và xử lý thế nào?

**Thực hành:** Viết một lớp có phương thức instance, phương thức `static`, lời gọi lồng nhau, phép tính và `try`/`catch`. Biên dịch rồi dùng `javap -c -v` để tìm các lệnh `aload`, `iload`, `invokevirtual`, `invokestatic`, `ireturn`, `athrow` và exception table tương ứng. Đối chiếu bytecode với từng dòng mã nguồn.

**Hoàn thành chặng khi:** bạn có thể đọc một đoạn bytecode ngắn và giải thích dữ liệu đi qua operand stack, local variables và lời gọi phương thức.

### Chặng 2: Nạp lớp, liên kết và khởi tạo

**Cần học:** vòng đời class loading; bootstrap, platform và application class loader trong các môi trường Java hiện đại; delegation; class identity; linking gồm verification, preparation và resolution; initialization và thứ tự khởi tạo.

**Câu hỏi cần trả lời:** Lớp được nạp khi nào? Vì sao hai lớp cùng tên nhưng do hai class loader khác nhau nạp có thể là hai kiểu khác nhau? Khi nào khối `static` chạy? Lỗi `ClassNotFoundException`, `NoClassDefFoundError`, `ClassCastException` hoặc `LinkageError` gợi ý vấn đề gì?

**Thực hành:** Tạo hai lớp có khối `static` in thông điệp khi khởi tạo; quan sát thời điểm thông điệp xuất hiện. Dùng `-Xlog:class+load=info` trên HotSpot để quan sát việc nạp lớp. Nếu có tình huống xung đột dependency, ghi nhận class loader đã nạp từng lớp và kiểm tra classpath/module path.

**Hoàn thành chặng khi:** bạn phân biệt được nạp lớp với khởi tạo lớp, và giải thích được vì sao lỗi class loading có thể xuất hiện khi ứng dụng chạy chứ không chỉ lúc compile.

### Chặng 3: Execution engine và JIT

**Cần học:** interpreter thực thi bytecode; JIT compiler biên dịch các đoạn mã được xem là thường xuyên chạy; profiling và tiered compilation; inlining; tối ưu hóa dựa trên giả định; deoptimization; code cache.

**Câu hỏi cần trả lời:** Vì sao một phương thức có thể chạy nhanh hơn sau một thời gian? Vì sao kết quả benchmark thay đổi sau warm-up? Vì sao JIT có thể bỏ một số lời gọi bằng inlining? Khi giả định tối ưu không còn đúng, runtime làm gì để tiếp tục thực thi chính xác?

**Thực hành:** Viết một vòng lặp xử lý dữ liệu có thể lặp lại nhiều lần. Đo riêng thời gian warm-up và các lượt đo sau đó. Dùng JFR hoặc các tùy chọn logging của HotSpot phù hợp với phiên bản JDK để quan sát hoạt động biên dịch. So sánh kết quả với một lần chạy ngắn chưa warm-up.

**Hoàn thành chặng khi:** bạn không còn xem thời gian chạy của một lần gọi đầu tiên là đại diện đầy đủ cho hiệu năng ổn định, và có thể giải thích vai trò của interpreter, JIT và warm-up.

### Chặng 4: Mô hình bộ nhớ và GC

**Cần học:** JVM stack và stack frame; heap; object allocation; tham chiếu và reachability; GC roots; young/old hoặc các vùng/region theo collector; metaspace; code cache; direct buffer và native memory; safepoint; mục tiêu và đặc tính của collector.

**Câu hỏi cần trả lời:** Đối tượng được cấp phát và trở nên không còn truy cập được như thế nào? GC xác định đối tượng có thể thu gom bằng cách nào? Vì sao heap còn chỗ nhưng tiến trình vẫn tiêu thụ nhiều native memory? Pause time, throughput và footprint thể hiện những đánh đổi nào?

**Thực hành:** Tạo chương trình cấp phát nhiều đối tượng ngắn hạn và một cấu trúc giữ tham chiếu lâu dài. Bật GC logging, chạy với cùng dữ liệu đầu vào, ghi lại heap trước/sau GC, thời gian pause và tần suất thu gom. So sánh một collector được hỗ trợ trong JDK đang dùng. Không suy luận rằng mọi JVM hoặc collector đều chia heap theo cùng một sơ đồ.

**Hoàn thành chặng khi:** bạn phân biệt được heap occupancy với bộ nhớ tiến trình, hiểu reachability và có thể đọc được các thông tin chính trong một chu kỳ GC.

### Chặng 5: Luồng, đồng bộ hóa và quản lý tài nguyên

**Cần học:** platform thread và virtual thread (nếu phiên bản JDK hỗ trợ); Java Memory Model; happens-before; `synchronized`, `volatile`, lock và atomic; executor và thread pool; deadlock, contention; interrupt và cancellation; try-with-resources; vòng đời socket, file, buffer và kết nối.

**Câu hỏi cần trả lời:** Vì sao một luồng có thể nhìn thấy dữ liệu cũ? Điều gì tạo ra quan hệ happens-before? Vì sao số lượng luồng tăng có thể làm hệ thống cạn tài nguyên? Vì sao một đối tượng không được GC thu gom dù công việc đã kết thúc? Khi nào phải gọi `close()`?

**Thực hành:** Viết một chương trình có nhiều luồng cập nhật dữ liệu dùng chung, sau đó sửa bằng đồng bộ hóa phù hợp. Tạo một ví dụ có deadlock hoặc chờ monitor để đọc thread dump. Tạo một tác vụ dùng file/socket trong try-with-resources và kiểm tra đường đóng tài nguyên khi có ngoại lệ.

**Hoàn thành chặng khi:** bạn giải thích được khác biệt giữa data race, lock contention và deadlock; đồng thời xác định được ai sở hữu tài nguyên và lúc nào tài nguyên được đóng.

### Chặng 6: Đọc công cụ chẩn đoán

**Cần học:** GC log cho hoạt động thu gom rác; thread dump cho trạng thái và stack của luồng; heap dump cho đối tượng và đường tham chiếu; JFR cho sự kiện runtime và stack trace; `jcmd`, `jstack`, `jmap`, `jstat`, `jfr` và Java Mission Control trong phạm vi phiên bản hỗ trợ.

**Câu hỏi cần trả lời:** Triệu chứng nào cần loại dữ liệu nào? Một ảnh chụp có thể chứng minh điều gì và không chứng minh điều gì? Làm thế nào liên kết sự kiện với stack trace và mốc thời gian?

**Thực hành:** Chạy ứng dụng mẫu có một luồng chờ, một cấu trúc giữ đối tượng và một đoạn cấp phát lặp. Chụp thread dump, tạo heap dump khi cần, bật GC log và ghi JFR. Với từng file, ghi rõ thời điểm, PID, phiên bản JDK, cấu hình và triệu chứng cần kiểm tra.

**Hoàn thành chặng khi:** bạn chọn được công cụ phù hợp với câu hỏi điều tra và có thể nêu rõ giới hạn của dữ liệu thu được.

### Chặng 7: Điều tra và xác minh

**Cần học:** đặt giả thuyết từ triệu chứng; xác định chỉ số nền; tái hiện hoặc thu thập dữ liệu; so sánh trước/sau; phân biệt tương quan với nguyên nhân; kiểm tra tác dụng phụ sau thay đổi.

**Thực hành:** Chọn một tình huống như CPU cao, GC pause kéo dài, heap tăng liên tục, không tạo được luồng, deadlock hoặc phản hồi chậm. Ghi nhận triệu chứng và mốc thời gian; thu thập dữ liệu phù hợp; tìm đường gọi, đối tượng hoặc luồng liên quan; đề xuất một thay đổi nhỏ; đo lại dưới tải tương đương.

**Hoàn thành chặng khi:** bạn có thể viết một báo cáo điều tra ngắn gồm triệu chứng, giả thuyết, bằng chứng, nguyên nhân, thay đổi và kết quả xác minh.

## 4. Chọn công cụ theo câu hỏi cần trả lời

Không có một công cụ nào cho biết toàn bộ trạng thái của JVM. Hãy bắt đầu bằng câu hỏi, rồi chọn dữ liệu có thể trả lời câu hỏi đó.

| Câu hỏi hoặc triệu chứng | Dữ liệu nên xem trước | Điều cần tìm |
|---|---|---|
| GC pause tăng hoặc GC diễn ra quá thường xuyên | GC log | Tần suất GC, loại sự kiện, thời gian pause, lượng heap trước/sau và thay đổi theo thời gian. |
| Một luồng bị treo, chờ khóa hoặc deadlock | Thread dump | Trạng thái luồng, stack trace, monitor đang chờ/đang giữ và chuỗi khóa. |
| Heap tăng liên tục hoặc nghi ngờ memory leak | Heap dump | Dominator tree, retained size, histogram và đường tham chiếu từ GC root. |
| CPU cao hoặc một đường gọi tiêu tốn nhiều thời gian | JFR hoặc profiler | Execution samples, stack trace, allocation, lock contention và sự kiện theo thời gian. |
| Không tạo được luồng mới | Thread dump, thông tin tiến trình và native memory | Số luồng, stack size, giới hạn hệ điều hành, native memory và lỗi tạo thread. |
| Lỗi nạp lớp hoặc khởi tạo lớp | Log class loading, stack trace và cấu hình classpath/module path | Class loader, lớp thực tế được nạp, nguồn class và lỗi liên kết/khởi tạo. |
| Đối tượng tồn tại lâu hơn dự kiến | Heap dump và thông tin GC | Đường tham chiếu giữ đối tượng sống, collection giữ phần tử, cache hoặc listener chưa được giải phóng. |

### 4.1. GC log

GC log giúp xem các sự kiện thu gom rác, thời gian pause, lượng bộ nhớ trước và sau sự kiện, cùng một số thông tin về heap và collector. Trên HotSpot từ các phiên bản Java hiện đại, có thể bật unified logging bằng tùy chọn dạng:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
```

Đọc log theo chuỗi sự kiện thay vì chỉ nhìn một dòng. Hãy xác định thời gian ứng dụng bắt đầu chậm, đối chiếu với GC pause và kiểm tra heap sau GC có xu hướng tăng hay không. Một pause dài đơn lẻ chưa đủ để kết luận collector có vấn đề; cần xem tải, loại sự kiện, kích thước heap và xu hướng lặp lại.

### 4.2. Thread dump

Thread dump là ảnh chụp stack và trạng thái các luồng tại một thời điểm. Với một tiến trình Java đang chạy, có thể dùng:

```bash
jcmd <pid> Thread.print
```

hoặc:

```bash
jstack <pid>
```

Hãy tìm các luồng ở trạng thái `BLOCKED`, `WAITING`, `TIMED_WAITING` hoặc đang chạy lâu; đọc stack trace và thông tin monitor. Nếu nghi ngờ deadlock hoặc treo, chụp thêm dump sau một khoảng thời gian để kiểm tra trạng thái có thay đổi hay không. Một luồng `WAITING` không tự động có nghĩa là lỗi: chờ công việc trong executor hoặc chờ điều kiện có thể là hành vi bình thường.

### 4.3. Heap dump

Heap dump ghi lại các đối tượng heap và quan hệ tham chiếu tại thời điểm chụp. Có thể yêu cầu JVM tạo dump bằng:

```bash
jcmd <pid> GC.heap_dump heap.hprof
```

Sau đó mở file bằng một công cụ phân tích heap như Eclipse Memory Analyzer (MAT) hoặc công cụ tương thích. Tìm class có số lượng hoặc retained size lớn, dominator và đường tham chiếu từ GC root. Một object có kích thước nông (*shallow size*) nhỏ vẫn có thể giữ một đồ thị đối tượng lớn; vì thế retained size thường hữu ích khi tìm nguyên nhân giữ bộ nhớ.

Heap dump tập trung vào heap. Nó không phải bản ghi lịch sử cấp phát, không cho biết mọi lần gọi phương thức và không thay thế thread dump. Khi điều tra leak, cần tìm đường tham chiếu giữ đối tượng sống và xác định vì sao đường tham chiếu đó còn tồn tại.

### 4.4. Java Flight Recorder

JFR thu thập sự kiện runtime như execution sampling, allocation, monitor contention, thread activity và một số sự kiện GC. Cấu hình ghi quyết định sự kiện nào được thu thập và mức chi tiết. Có thể bắt đầu một bản ghi profile có thời lượng giới hạn bằng:

```bash
jcmd <pid> JFR.start name=runtime-check settings=profile duration=60s filename=runtime-check.jfr
```

Mở file `.jfr` bằng Java Mission Control để lọc sự kiện theo thời gian, thread, stack trace và loại sự kiện. JFR hữu ích khi cần nối một triệu chứng với đường gọi và thời điểm xảy ra. Execution sampling là lấy mẫu; nó không ghi lại chính xác mọi lệnh hoặc mọi lần gọi phương thức.

### 4.5. Công cụ bổ trợ

| Công cụ | Mục đích thường gặp |
|---|---|
| `jcmd` | Gửi lệnh chẩn đoán đến JVM đang chạy; thường là điểm bắt đầu linh hoạt. |
| `jstack` | Lấy thread dump. |
| `jmap` | Một số thao tác liên quan đến heap và heap dump; tùy chọn hỗ trợ phụ thuộc JDK. |
| `jstat` | Quan sát một số thống kê GC và class loading theo chu kỳ. |
| `jfr` | Kiểm tra và xử lý file ghi JFR từ dòng lệnh. |
| Java Mission Control | Phân tích file JFR bằng giao diện đồ họa. |
| Native Memory Tracking (NMT) | Theo dõi một số nhóm native memory do HotSpot quản lý khi được bật phù hợp. |

Các lệnh và tùy chọn có thể thay đổi giữa các phiên bản JDK và nhà cung cấp JVM. Trước khi dùng trong môi trường thực tế, hãy kiểm tra `jcmd <pid> help`, tài liệu của đúng phiên bản và quyền truy cập vào tiến trình đích.

## 5. Một quy trình điều tra runtime có thể lặp lại

Một quy trình tốt giúp tránh việc thu thập thật nhiều dump nhưng không trả lời được câu hỏi nào.

```mermaid
flowchart TD
    A[Nhận diện triệu chứng] --> B[Xác định thời điểm và phạm vi ảnh hưởng]
    B --> C[Đặt giả thuyết có thể kiểm chứng]
    C --> D[Chọn công cụ và dữ liệu phù hợp]
    D --> E[Thu thập dữ liệu có mốc thời gian]
    E --> F[Đối chiếu stack, object, GC và tải]
    F --> G{Bằng chứng ủng hộ giả thuyết?}
    G -- Chưa --> C
    G -- Có --> H[Đề xuất thay đổi nhỏ]
    H --> I[Đo lại dưới điều kiện tương đương]
    I --> J{Triệu chứng cải thiện?}
    J -- Chưa --> C
    J -- Có --> K[Ghi nhận nguyên nhân và kết quả]
```

Thực hiện theo các bước sau:

1. **Mô tả triệu chứng bằng dữ kiện.** Ghi nhận thời điểm, endpoint hoặc tác vụ bị ảnh hưởng, mức độ ảnh hưởng, phiên bản ứng dụng/JDK, cấu hình và tải tại thời điểm đó.
2. **Tách các giả thuyết.** Ví dụ, phản hồi chậm có thể do CPU bận, GC pause, chờ khóa, I/O chậm hoặc phụ thuộc bên ngoài. Không mặc định mọi hiện tượng chậm đều do GC.
3. **Chọn dữ liệu phù hợp.** CPU cao thường cần JFR/profiler; chờ khóa cần thread dump; heap tăng cần heap dump; pause GC cần GC log. Có thể cần nhiều nguồn nếu giả thuyết liên quan nhau.
4. **Gắn mốc thời gian và bối cảnh.** Ghi PID, hostname/môi trường, thời gian, múi giờ, phiên bản JDK, tham số JVM và tải. Nếu các đồng hồ không đồng bộ, cần ghi nhận sai lệch.
5. **Tìm bằng chứng hỗ trợ hoặc bác bỏ.** Một giả thuyết tốt phải dự đoán được điều sẽ xuất hiện trong dữ liệu. Nếu dữ liệu không phù hợp, điều chỉnh giả thuyết thay vì cố diễn giải để bảo vệ kết luận ban đầu.
6. **Thay đổi một yếu tố có kiểm soát.** Khi có thể, thay đổi một yếu tố tại một thời điểm để biết kết quả đến từ đâu.
7. **Đo lại và ghi kết quả.** Dùng tải và cách đo tương đương; so sánh chỉ số trước/sau, kiểm tra tác dụng phụ và lưu lại bằng chứng.

Một báo cáo điều tra ngắn nên có: triệu chứng, phạm vi, giả thuyết, dữ liệu đã thu thập, bằng chứng chính, nguyên nhân, thay đổi, kết quả xác minh và điều còn chưa chắc chắn.

## 6. Bài thực hành tổng hợp

Bạn có thể dùng một ứng dụng nhỏ để nối các chặng học thành một bài thực hành. Ứng dụng có ba hành vi: tạo nhiều đối tượng ngắn hạn, giữ một tập đối tượng lâu dài và chạy một tác vụ đồng thời có thể chờ khóa. Mỗi hành vi tạo ra một dấu hiệu runtime khác nhau để bạn quan sát.

### Phần A: Quan sát đường thực thi

1. Viết các phương thức tạo dữ liệu, xử lý dữ liệu và trả kết quả.
2. Biên dịch bằng `javac`, đọc bytecode bằng `javap -c -v`.
3. Đánh dấu lệnh gọi phương thức, lệnh return, thao tác trên local variables và operand stack.
4. Quan sát class loading bằng unified logging của HotSpot nếu môi trường hỗ trợ.

Kết quả mong đợi: một sơ đồ ngắn từ mã nguồn đến bytecode và các điểm runtime cần quan sát.

### Phần B: Quan sát bộ nhớ và GC

1. Chạy chương trình với dữ liệu có kích thước xác định.
2. Bật GC log và ghi lại cấu hình collector, heap ban đầu/tối đa cùng thời gian chạy.
3. Tăng lượng cấp phát ngắn hạn rồi so sánh tần suất GC và pause.
4. Giữ thêm tham chiếu đến một nhóm đối tượng và quan sát heap sau GC.

Kết quả mong đợi: giải thích được khác biệt giữa cấp phát nhiều đối tượng ngắn hạn và giữ đối tượng lâu dài. Không kết luận memory leak chỉ từ việc heap tăng trong một khoảng ngắn; hãy kiểm tra xu hướng sau nhiều chu kỳ GC và đường tham chiếu.

### Phần C: Quan sát luồng và tài nguyên

1. Tạo một tác vụ có nhiều luồng cùng truy cập tài nguyên dùng chung.
2. Tạo một tình huống chờ monitor có thể tái hiện được.
3. Chụp hai thread dump ở các thời điểm khác nhau.
4. Kiểm tra stack trace, trạng thái luồng và monitor liên quan.
5. Dùng try-with-resources cho tài nguyên có thể đóng và xác minh đường đóng khi tác vụ hoàn tất hoặc phát sinh ngoại lệ.

Kết quả mong đợi: xác định được luồng nào đang chạy, chờ hay bị chặn; giải thích được tài nguyên thuộc quyền sở hữu của thành phần nào và khi nào được giải phóng.

### Phần D: Kết hợp JFR và viết kết luận

1. Ghi JFR trong một khoảng chạy có tải ổn định.
2. Mở các execution sample, allocation và monitor contention phù hợp.
3. Liên hệ stack trace trong sự kiện với phương thức và hành vi đã quan sát ở các phần trước.
4. Viết báo cáo nêu giả thuyết ban đầu, bằng chứng ủng hộ/bác bỏ và bước xác minh tiếp theo.

Kết quả mong đợi: một kết luận có thể kiểm tra lại, không chỉ là nhận xét như “GC nhiều” hoặc “có vẻ bị khóa”.

## 7. Những sai lầm thường gặp khi học và chẩn đoán

| Sai lầm | Cách tiếp cận tốt hơn |
|---|---|
| Học từng thành phần JVM như các chủ đề rời rạc. | Theo dõi một lần thực thi từ class loading đến bytecode, JIT, bộ nhớ và công cụ quan sát. |
| Cho rằng mọi phương thức đều được JIT biên dịch. | Phân biệt interpreter, các mức biên dịch và trạng thái tối ưu hóa theo thời gian chạy. |
| Cho rằng heap là toàn bộ bộ nhớ của tiến trình Java. | Xem thêm thread stack, metaspace, code cache, direct buffer và native memory. |
| Cho rằng GC log giải thích mọi vấn đề bộ nhớ. | Kết hợp heap dump, thông tin tham chiếu và số liệu native memory tùy giả thuyết. |
| Cho rằng thread ở trạng thái chờ luôn là lỗi. | Xem stack trace, điều kiện chờ, thời gian chờ và trạng thái ở nhiều thời điểm. |
| Cho rằng heap dump cho biết lịch sử cấp phát. | Dùng JFR hoặc profiler có cấu hình allocation phù hợp khi cần thông tin theo thời gian. |
| Đổi nhiều tham số JVM cùng lúc. | Ghi baseline, thay đổi từng yếu tố và đo dưới tải tương đương. |
| Đọc kết quả mà không ghi phiên bản JDK và cấu hình. | Ghi rõ nhà cung cấp, phiên bản, collector, heap settings, flags và môi trường. |
| Kết luận từ một ảnh chụp duy nhất. | Kết hợp chuỗi thời gian, nhiều dump hoặc sự kiện và dấu hiệu từ ứng dụng. |

## 8. Cách dùng tài liệu và đặc tả khi học sâu

Khi đi từ khái niệm đến chi tiết, hãy phân biệt ba loại thông tin:

1. **Ngữ nghĩa được đặc tả:** hành vi Java và JVM mà chương trình có thể dựa vào, ví dụ quy tắc bytecode, class loading hoặc Java Memory Model.
2. **Chi tiết triển khai:** cách một JVM cụ thể tổ chức heap, chọn collector, biên dịch mã hoặc ghi log. HotSpot là một triển khai phổ biến nhưng không đại diện cho mọi JVM.
3. **Quan sát trong môi trường:** dữ liệu của ứng dụng, JDK, hệ điều hành, container và cấu hình thực tế đang chạy.

Khi một chi tiết phụ thuộc phiên bản, hãy ghi phiên bản JDK trước khi tìm tài liệu. Đặc tả JVM và Java Language Specification phù hợp để hiểu quy tắc nền tảng; tài liệu của nhà cung cấp JDK phù hợp để hiểu flag, collector và công cụ cụ thể. Kết quả đo trong môi trường của bạn là cơ sở để đánh giá hiệu năng và sự cố của chính ứng dụng đó.

## 9. Tự đánh giá mức độ sẵn sàng

Bạn đã sẵn sàng chuyển từ học khái niệm sang điều tra runtime khi có thể trả lời các câu hỏi sau mà không cần đoán:

- Tôi có thể giải thích đường đi từ `.java` đến bytecode và một phương thức được thực thi không?
- Tôi có thể phân biệt class loading, linking và initialization không?
- Tôi có thể mô tả vì sao interpreter và JIT cùng tham gia vào quá trình thực thi không?
- Tôi có thể phân biệt JVM stack, heap và native memory không?
- Tôi có thể giải thích reachability, GC roots và vì sao một đối tượng còn được giữ sống không?
- Tôi có thể giải thích một vấn đề đồng bộ hóa bằng happens-before, monitor hoặc trạng thái luồng không?
- Tôi có thể chọn GC log, thread dump, heap dump hoặc JFR dựa trên triệu chứng không?
- Tôi có thể nêu giới hạn của dữ liệu mình đang dùng và đề xuất cách xác minh kết luận không?

Nếu chưa trả lời được một câu hỏi, hãy quay lại chặng tương ứng và thực hiện lại bài thực hành. Không cần học tất cả chi tiết của một collector hoặc mọi cờ JVM trước khi bắt đầu chẩn đoán một vấn đề đơn giản. Hãy mở rộng kiến thức theo câu hỏi thực tế và kiểm tra từng kết luận bằng dữ liệu.

## Kết luận

Thứ tự học hiệu quả bắt đầu từ cách Java được biên dịch và thực thi, đi qua nạp lớp, execution engine, JIT, bộ nhớ, GC, luồng và quản lý tài nguyên, rồi mới chuyển sang đọc các dữ liệu chẩn đoán. Mỗi chặng cần gắn với một bài thực hành và một câu hỏi có thể kiểm chứng. Khi hiểu mối liên hệ giữa các cơ chế, bạn sẽ biết nên xem GC log, thread dump, heap dump hay JFR, đọc được giới hạn của từng nguồn và xây dựng kết luận runtime dựa trên bằng chứng.
