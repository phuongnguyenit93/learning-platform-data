# Kiểm soát tùy chọn không hợp lệ, đã đổi tên hoặc bị loại bỏ

Một ứng dụng Java có thể chạy ổn định trên một JDK nhưng không khởi động được sau khi nâng cấp JDK, đổi nhà cung cấp JVM hoặc chuyển sang môi trường container. Một nguyên nhân thường gặp là script khởi động vẫn truyền các tùy chọn JVM cũ, sai cú pháp hoặc không còn được phiên bản mới hỗ trợ. Một số tùy chọn bị từ chối ngay khi tạo máy ảo; một số khác chỉ phát cảnh báo, bị bỏ qua hoặc đã đổi ý nghĩa.

Để xử lý đúng, trước tiên cần xác định **JVM thực sự đang chạy là bản nào**, **tùy chọn được truyền từ đâu**, và **phiên bản đó phân loại tùy chọn ra sao**. Sau đó mới quyết định sửa cú pháp, thay bằng tùy chọn mới, bỏ cấu hình đã hết tác dụng hay điều chỉnh mục tiêu vận hành. Không nên xóa hàng loạt các flag chỉ vì chúng xuất hiện trong cảnh báo: có flag điều khiển heap, GC, module access hoặc chẩn đoán, và việc bỏ chúng có thể làm thay đổi hành vi hoặc hiệu năng.

Bài học này thuộc chương **Khởi động và cấu hình** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cách nhận diện, kiểm tra và di trú tùy chọn JVM qua các phiên bản Java, với ví dụ chủ yếu từ HotSpot. Tên flag và trạng thái hỗ trợ có thể khác giữa các bản JDK và nhà cung cấp; luôn xác minh trên đúng runtime đích.

Sau bài học, bạn có thể:

- Phân biệt tùy chọn của Java launcher, JVM, ứng dụng và công cụ build.
- Nhận diện lỗi do tên flag, giá trị, cú pháp hoặc vị trí tham số không hợp lệ.
- Phân biệt trạng thái supported, deprecated, obsolete, removed, renamed, experimental và diagnostic.
- Tìm nguồn cấu hình ẩn trong biến môi trường, script, service, container và build tool.
- Kiểm tra các flag đang có hiệu lực trên JVM chạy thực tế.
- Lập kế hoạch di trú cấu hình có kiểm soát và xác minh hành vi sau thay đổi.

## 1. Tùy chọn được xử lý ở đâu?

Khi chạy ứng dụng Java, dòng lệnh đi qua Java launcher rồi đến JVM. Ngoài các tùy chọn của launcher, một số tùy chọn được chuyển cho máy ảo để điều khiển heap, GC, JIT, module, logging hoặc chẩn đoán. Sau khi launcher bắt đầu ứng dụng, các đối số tiếp theo được chuyển cho phương thức `main`.

```mermaid
flowchart TD
    A[Lệnh khởi chạy] --> B[Java launcher]
    B --> C{Phân tích tham số}
    C -->|Launcher option| D[Thiết lập classpath, module, jar...]
    C -->|VM option| E[Khởi tạo JVM với flags]
    C -->|Application argument| F[Đối số truyền cho main]
    D --> E
    E --> G{Tạo JVM thành công?}
    G -->|Không| H[Thông báo lỗi hoặc cảnh báo startup]
    G -->|Có| I[Chạy ứng dụng]
    F --> I
```

Một lệnh điển hình:

```bash
java -Xms512m -Xmx2g -Dapp.profile=prod -jar service.jar --port 8080
```

Trong ví dụ:

- `-Xms512m` và `-Xmx2g` là tùy chọn VM của HotSpot để đặt heap ban đầu và giới hạn heap tối đa.
- `-Dapp.profile=prod` tạo system property mà ứng dụng có thể đọc bằng `System.getProperty("app.profile")`.
- `-jar service.jar` yêu cầu launcher chạy ứng dụng từ JAR.
- `--port 8080` là đối số của ứng dụng và được chuyển vào `main(String[] args)`.

**Vị trí tham số rất quan trọng.** Các tùy chọn JVM phải được đặt trước tên lớp chính hoặc `-jar`. Ví dụ:

```bash
# Đúng: -Xmx được xử lý như tùy chọn JVM
java -Xmx2g -jar service.jar

# Sai mục đích: -Xmx2g sau -jar là đối số của ứng dụng
java -jar service.jar -Xmx2g
```

Trong lệnh thứ hai, launcher đã chuyển sang phần đối số ứng dụng sau `-jar`; `-Xmx2g` không còn được dùng để cấu hình heap. Ứng dụng có thể nhận chuỗi đó như một tham số bình thường.

### 1.1. Các nhóm tùy chọn thường gặp

| Nhóm | Ví dụ | Vai trò |
|---|---|---|
| Tùy chọn launcher chuẩn | `-cp`, `--class-path`, `--module-path`, `-jar`, `--version` | Chọn classpath, module, entry point và hành vi của launcher. |
| Tùy chọn hệ thống | `-Dname=value` | Đặt system property cho ứng dụng hoặc thư viện. |
| Tùy chọn mở rộng của JVM | `-Xms`, `-Xmx`, `-Xss` | Điều khiển một số đặc tính runtime; ý nghĩa cụ thể phụ thuộc JVM. |
| Tùy chọn nâng cao | `-XX:+UseG1GC`, `-XX:MaxMetaspaceSize=...` | Điều khiển implementation-specific flags, thường gặp trong HotSpot. |
| Tùy chọn module | `--add-opens`, `--add-exports` | Điều chỉnh quyền truy cập module trong các tình huống tương thích hoặc tích hợp. |
| Tùy chọn ứng dụng | `--port`, `--profile` | Do chính ứng dụng định nghĩa, không phải flag JVM. |

Không phải mọi tùy chọn bắt đầu bằng `-` đều là JVM flag. Ví dụ `--add-opens` là tùy chọn launcher liên quan đến module system; `-D` là cú pháp đặt system property; `-XX` thường là nhóm flag riêng của một implementation JVM. Hãy tra đúng tài liệu của thành phần nhận tùy chọn đó.

### 1.2. Cú pháp flag

Một số dạng thường gặp trong HotSpot:

```bash
# Giá trị số hoặc kích thước
-Xms512m
-Xmx2g
-Xss1m
-XX:MaxMetaspaceSize=512m

# Cờ bật/tắt dạng boolean
-XX:+UseG1GC
-XX:-UseG1GC

# System property
-Duser.timezone=UTC
-Dapp.profile=production
```

Với flag boolean dạng `-XX`, dấu `+` thường bật và dấu `-` thường tắt. Với flag có giá trị, tên, dấu `=` và đơn vị phải đúng cú pháp mà JVM chấp nhận. Một số flag dùng kích thước, thời lượng hoặc danh sách giá trị; không được tự suy ra đơn vị chỉ từ ví dụ của một flag khác.

Một tên flag đúng vẫn có thể thất bại nếu giá trị sai, không tương thích với flag khác hoặc nằm ngoài miền hợp lệ. Ví dụ `-Xmxmany` không phải một kích thước hợp lệ. Tương tự, cấu hình heap ban đầu lớn hơn giới hạn heap tối đa có thể bị từ chối hoặc xử lý khác nhau tùy runtime và tùy chọn đi kèm; hãy kiểm tra thông báo lỗi thực tế.

## 2. Phân loại tùy chọn theo trạng thái hỗ trợ

Các từ “deprecated”, “obsolete” và “removed” không đồng nghĩa. Chúng thể hiện những giai đoạn khác nhau trong vòng đời của một tùy chọn. Tên gọi và cách cảnh báo có thể khác theo nhà cung cấp JVM, nên hãy xem tài liệu của đúng bản phát hành.

| Trạng thái | Ý nghĩa thường gặp | Cách xử lý |
|---|---|---|
| Supported | Flag được phiên bản đích hỗ trợ. | Giữ nếu còn cần thiết; xác minh giá trị và tác dụng. |
| Deprecated | Flag vẫn có thể được chấp nhận nhưng nhà cung cấp khuyến nghị chuyển sang cách khác; có thể phát cảnh báo. | Lập kế hoạch thay thế và kiểm tra release notes để biết lộ trình loại bỏ. |
| Obsolete | Flag đã lỗi thời trong implementation; có thể bị bỏ qua, phát cảnh báo hoặc không còn tác dụng như trước. | Xác minh flag có thực sự còn tác động; bỏ hoặc chuyển đổi theo mục tiêu cấu hình. |
| Removed | Flag đã bị loại khỏi phiên bản đích. | Tìm tùy chọn hoặc cơ chế thay thế; nếu không còn tương đương, thiết kế lại cấu hình theo mục tiêu. |
| Renamed / replaced | Tên flag hoặc cơ chế cấu hình được thay bằng tên/cách khác. | Tra mapping chính thức; kiểm tra cả giá trị mặc định và ngữ nghĩa mới. |
| Experimental | Flag thử nghiệm, thường cần mở khóa rõ ràng và có thể thay đổi hoặc biến mất. | Chỉ dùng khi có lý do, đúng phiên bản và có thử nghiệm/rollback. |
| Diagnostic | Flag phục vụ chẩn đoán hoặc quan sát nội bộ, có thể yêu cầu unlock. | Chỉ bật khi cần điều tra; đánh giá overhead và phạm vi hỗ trợ. |

Một flag được chấp nhận khi khởi động chưa chắc đã có tác dụng. JVM có thể phát cảnh báo rồi bỏ qua flag obsolete; wrapper có thể nuốt hoặc biến đổi đối số; một flag có thể không áp dụng cho collector hoặc chế độ đang chạy. Vì thế, tiêu chí kiểm tra không chỉ là “tiến trình đã lên”, mà còn là “JVM đã nhận đúng cấu hình và hành vi quan sát được phù hợp”.

### 2.1. Deprecated không có nghĩa là đã bị loại bỏ

Khi flag bị deprecated, nó có thể tiếp tục hoạt động trong một hoặc nhiều phiên bản. Cảnh báo thường là dấu hiệu cần lên kế hoạch migration. Không nên vội xóa flag nếu nó vẫn điều khiển một hành vi quan trọng mà chưa hiểu tùy chọn thay thế.

Hãy tìm trong tài liệu phát hành:

- Phiên bản đầu tiên đánh dấu deprecated.
- Flag còn được chấp nhận hay đã bị chuyển thành obsolete.
- Có cảnh báo khi khởi động hay không.
- Phiên bản dự kiến loại bỏ và cơ chế thay thế được khuyến nghị.
- Thay đổi mặc định có xảy ra kể cả khi không truyền flag hay không.

### 2.2. Obsolete có thể vẫn được parser nhận diện

Trong một số bản HotSpot, flag obsolete vẫn được nhận diện để tương thích nhưng bị bỏ qua hoặc phát cảnh báo. Điều này nguy hiểm vì script có thể khởi động thành công trong khi cấu hình mà người vận hành nghĩ là đang áp dụng thực tế không còn hiệu lực.

Hãy đọc toàn bộ stderr/stdout lúc khởi động, kiểm tra giá trị flag runtime và xác minh bằng chỉ số quan sát. Không xem việc không có lỗi fatal là bằng chứng flag còn tác dụng.

### 2.3. Removed thường khiến JVM từ chối khởi động

Khi một flag đã bị loại khỏi parser của phiên bản JVM, lỗi có thể xuất hiện như `Unrecognized VM option`, `Unrecognized option` hoặc thông báo tương đương. Tuy nhiên, thông báo chính xác tùy launcher và JVM. Một số wrapper còn có thể xử lý đối số trước khi chúng đến JVM.

Khi gặp lỗi này, hãy xác định flag thuộc nhóm nào, kiểm tra lịch sử thay đổi trong release notes và tìm cách cấu hình thay thế. Đừng thay bằng một flag có tên gần giống mà chưa kiểm tra ngữ nghĩa.

### 2.4. Renamed hoặc replaced cần so sánh ngữ nghĩa

Một tùy chọn mới có thể thay thế chức năng cũ nhưng không giữ nguyên giá trị mặc định, đơn vị, phạm vi hoặc thời điểm áp dụng. Khi đổi tên, hãy kiểm tra:

- Giá trị cũ được chuyển sang giá trị mới như thế nào.
- Flag mới áp dụng ở startup hay có thể thay đổi lúc runtime.
- Có điều kiện unlock hoặc yêu cầu module/collector cụ thể không.
- Tác động lên log, memory, CPU, latency và khả năng tương thích.

Không tồn tại quy tắc chung rằng mọi flag cũ đều có một flag mới tương đương một-một.

## 3. Các ví dụ thay đổi theo phiên bản JDK

Các ví dụ dưới đây giúp nhận diện loại migration thường gặp. Chúng chủ yếu mô tả HotSpot; hãy xác minh lại trên bản dựng và nhà cung cấp JVM đích.

### 3.1. PermGen được thay bằng Metaspace trong HotSpot

Trước Java 8, HotSpot có PermGen cho một số metadata lớp. Từ HotSpot Java 8, PermGen bị loại bỏ và Metaspace được dùng để lưu phần lớn class metadata trong native memory. Vì vậy, các flag cũ như `-XX:PermSize` và `-XX:MaxPermSize` không còn điều khiển vùng metadata theo cách của các bản JDK cũ.

Nếu mục tiêu cũ là giới hạn bộ nhớ metadata lớp, hãy xem xét `-XX:MaxMetaspaceSize` trên HotSpot tương ứng. `-XX:MetaspaceSize` điều khiển ngưỡng khởi đầu liên quan đến việc kích hoạt GC metadata, không phải một bản sao trực tiếp của `PermSize`. Không nên thay tên cơ học mà không hiểu mục tiêu ban đầu.

Ví dụ cấu hình mới cần được cân nhắc theo ứng dụng:

```bash
java -XX:MaxMetaspaceSize=512m -jar service.jar
```

Chỉ đặt giới hạn khi có dữ liệu và lý do vận hành. Giới hạn quá thấp có thể làm ứng dụng gặp `OutOfMemoryError: Metaspace`, đặc biệt khi có nhiều lớp, class loader tồn tại lâu hoặc sinh lớp động.

### 3.2. CMS bị loại bỏ khỏi HotSpot

Concurrent Mark Sweep (CMS) từng là một collector của HotSpot và được đánh dấu deprecated trong các bản JDK trước khi bị loại khỏi HotSpot từ JDK 14. Một cấu hình cũ có:

```bash
-XX:+UseConcMarkSweepGC
```

có thể không còn khởi động được trên HotSpot JDK 14 trở lên. Không có một thay thế duy nhất đúng cho mọi ứng dụng. G1 là collector mặc định trong nhiều bản HotSpot server hiện đại; ZGC hoặc Shenandoah có thể phù hợp với một số mục tiêu latency và điều kiện phiên bản. Việc chọn collector phải dựa trên yêu cầu pause, throughput, footprint, dung lượng heap và kết quả benchmark dưới tải tương đương.

### 3.3. Unified Logging thay đổi cách cấu hình GC log

Từ JDK 9, HotSpot đưa vào unified logging qua `-Xlog`. Các tùy chọn logging cũ có thể được đánh dấu deprecated hoặc có mapping tương thích tùy bản phát hành. Một dạng cấu hình unified logging phổ biến là:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar service.jar
```

Đây là ví dụ cho HotSpot hỗ trợ unified logging. Cần kiểm tra cú pháp selector, output, decorator và mức log trong tài liệu phiên bản đích. Nếu phải hỗ trợ đồng thời JDK cũ và mới, nên tạo cấu hình theo từng dòng phiên bản thay vì giả định một cú pháp logging chạy trên tất cả.

### 3.4. Flag có thể bị loại bỏ dù ứng dụng không đổi

Một ứng dụng có thể giữ nguyên mã nguồn nhưng script khởi động cũ vẫn chứa flag đã bị loại bỏ trong JDK mới. Khi nâng JDK, lỗi xuất hiện trước khi ứng dụng chạy; đây là vấn đề tương thích cấu hình runtime. Vì vậy, kiểm thử nâng JDK cần bao gồm bước khởi động với đúng tham số production, không chỉ biên dịch mã nguồn thành công.

## 4. Xác định JVM thực sự đang chạy

Trước khi tra cứu flag, cần xác nhận phiên bản và nhà cung cấp của JVM được tiến trình sử dụng. Máy có thể cài nhiều JDK; `java` trên PATH, runtime mà IDE dùng và runtime của service có thể khác nhau.

### 4.1. Kiểm tra từ terminal

```bash
java -version
java --version
javac -version
```

`java -version` hoạt động trên nhiều bản Java cũ và mới; `java --version` có ở các JDK hiện đại. Ghi nhận cả phiên bản, nhà cung cấp và thông tin build nếu được in ra. `javac -version` giúp nhận diện compiler nhưng không chứng minh ứng dụng production đang chạy cùng runtime đó.

Trên Windows PowerShell, có thể kiểm tra đường dẫn lệnh được phân giải:

```powershell
Get-Command java -All
where.exe java
```

Trên Linux/macOS:

```bash
command -v java
which java
```

Kiểm tra `JAVA_HOME`, PATH và cấu hình service/container. Đừng dựa vào kết quả từ terminal cá nhân nếu tiến trình thật được khởi chạy bởi systemd, Windows Service, IDE, Maven, Gradle hoặc một nền tảng điều phối container.

### 4.2. Kiểm tra tiến trình đang chạy

Với HotSpot, `jcmd` có thể truy vấn JVM đang chạy:

```bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
```

- `jcmd -l` liệt kê các tiến trình JVM có thể nhận diện.
- `VM.version` cho biết thông tin phiên bản runtime của tiến trình đích.
- `VM.command_line` cho biết command line mà JVM ghi nhận.
- `VM.flags -all` liệt kê các flag và giá trị hiện tại mà HotSpot cung cấp, thường kèm thông tin nguồn/loại flag.

Quyền truy cập, phiên bản JDK và môi trường có thể giới hạn khả năng truy vấn. `jcmd` nên được chạy với quyền phù hợp và từ một JDK tương thích. Không gửi lệnh thay đổi flag runtime khi mục tiêu chỉ là kiểm tra.

### 4.3. In các flag mà HotSpot hỗ trợ

Có thể xem danh sách flag cùng giá trị cuối cùng bằng:

```bash
java -XX:+PrintFlagsFinal -version
```

Để xem các flag được in ra theo cấu hình dòng lệnh và giá trị do JVM chọn theo ergonomics, có thể dùng:

```bash
java -XX:+PrintCommandLineFlags -version
```

Đây là công cụ của HotSpot, không phải giao diện chuẩn cho mọi JVM. Danh sách flag có thể dài; hãy lọc theo tên cần kiểm tra và giữ nguyên phần thông tin về giá trị/nguồn nếu đầu ra cung cấp. Một flag không xuất hiện hoặc không thể truy vấn chưa đủ để kết luận trạng thái hỗ trợ trên mọi nhà cung cấp.

## 5. Tìm nguồn của tùy chọn được truyền vào JVM

Flag có thể đến từ nhiều lớp cấu hình. Chỉ sửa command line nhìn thấy trong một script chưa chắc đã loại bỏ được flag lỗi.

Các nguồn thường gặp:

| Nguồn | Ví dụ | Cách kiểm tra |
|---|---|---|
| Script chạy ứng dụng | `run.sh`, `.bat`, PowerShell script | Tìm `java`, `-X`, `-XX`, `-D` và các biến được ghép vào command. |
| Biến môi trường chuẩn của launcher/JVM | `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS` | In giá trị môi trường trong đúng user/service/container context. |
| Biến môi trường riêng implementation | `_JAVA_OPTIONS` trong một số HotSpot build | Kiểm tra nếu log cho biết JVM đã nhận biến này; không xem đây là giao diện portable. |
| Biến của wrapper/build tool | `JAVA_OPTS`, `MAVEN_OPTS`, `GRADLE_OPTS` | Kiểm tra script hoặc cấu hình wrapper; tên và quy tắc phụ thuộc công cụ. |
| Service manager | systemd unit, Windows Service wrapper | Kiểm tra cấu hình khởi chạy, file environment và tham số service. |
| Container/orchestrator | Dockerfile, Compose, Kubernetes env/args | Kiểm tra image, entrypoint, command, args và env của workload thực tế. |
| IDE hoặc test runner | Run configuration, Gradle/Maven test task | Kiểm tra VM options của cấu hình chạy và cấu hình test riêng. |

### 5.1. `JDK_JAVA_OPTIONS` và `JAVA_TOOL_OPTIONS`

`JDK_JAVA_OPTIONS` là biến môi trường được Java launcher hiện đại đọc và thêm vào các đối số launcher. Nó hữu ích khi cần cấu hình tập trung cho lệnh `java`, nhưng có thể khiến một lệnh khởi chạy nhận thêm flag mà script không hiển thị trực tiếp.

`JAVA_TOOL_OPTIONS` được JVM đọc khi một VM được tạo, hữu ích trong các trường hợp JVM được khởi tạo qua JNI hoặc một launcher khác. Thông báo kiểu “Picked up JAVA_TOOL_OPTIONS” trong output là dấu hiệu cần kiểm tra biến này.

`_JAVA_OPTIONS` xuất hiện trong một số môi trường HotSpot nhưng không phải giao diện portable được Java chuẩn hóa. Không nên dựa vào nó cho cấu hình đa nhà cung cấp nếu chưa xác minh cụ thể.

`JAVA_OPTS`, `MAVEN_OPTS` và `GRADLE_OPTS` thường là quy ước của wrapper hoặc build tool, không phải biến chuẩn được mọi Java launcher tự đọc. Cần kiểm tra công cụ cụ thể để biết biến được dùng cho tiến trình nào: JVM chạy build tool, JVM chạy ứng dụng fork hay JVM chạy test.

### 5.2. Kiểm tra môi trường trên Windows và Unix

PowerShell:

```powershell
Get-ChildItem Env:JAVA_HOME,Env:JDK_JAVA_OPTIONS,Env:JAVA_TOOL_OPTIONS,Env:_JAVA_OPTIONS -ErrorAction SilentlyContinue
```

Linux/macOS:

```bash
printf '%s\n' "$JAVA_HOME" "$JDK_JAVA_OPTIONS" "$JAVA_TOOL_OPTIONS" "$_JAVA_OPTIONS"
```

Hãy thực hiện kiểm tra trong đúng tài khoản và môi trường khởi chạy service. Biến môi trường của phiên terminal tương tác có thể khác với biến của service hoặc container.

## 6. Quy trình xử lý lỗi startup option

Khi JVM không khởi động, hãy xử lý từ thông tin cụ thể nhất trong thông báo lỗi. Không thay nhiều flag cùng lúc vì sẽ khó xác định thay đổi nào giải quyết được vấn đề.

### Bước 1: Lưu thông báo lỗi nguyên vẹn

Ghi lại toàn bộ output từ lúc gọi launcher đến khi JVM thoát. Phân biệt thông báo do launcher, JVM hay wrapper tạo ra. Những lỗi thường gặp gồm:

| Thông báo khái quát | Khả năng cần kiểm tra |
|---|---|
| `Unrecognized option` | Tên tùy chọn không được launcher nhận diện hoặc đặt sai vị trí. |
| `Unrecognized VM option` | JVM không nhận ra tên flag hoặc flag không còn được hỗ trợ. |
| `Improperly specified VM option` / invalid value | Giá trị, đơn vị hoặc cú pháp của flag không hợp lệ. |
| `Could not create the Java Virtual Machine` | Quá trình tạo VM thất bại; đây thường là thông báo tổng quát đi kèm nguyên nhân cụ thể phía trên. |
| Cảnh báo flag deprecated/obsolete/ignored | JVM có thể vẫn khởi động nhưng flag cần được đánh giá lại về tác dụng và lộ trình thay thế. |

Thông điệp cụ thể thay đổi theo JDK, nhà cung cấp và nền tảng. Luôn đọc các dòng trước lỗi tổng quát; dòng đầu tiên thường chứa nguyên nhân hữu ích hơn.

### Bước 2: Xác định đúng tiến trình và runtime

Chạy `java -version`, kiểm tra đường dẫn executable và đối chiếu runtime của service. Nếu JVM đã khởi động, dùng `jcmd <pid> VM.version` và `VM.command_line` để xác nhận tiến trình thật.

### Bước 3: Tìm tất cả nguồn truyền flag

Kiểm tra script, biến môi trường, wrapper, service manager, container, IDE và build tool. Tìm cả biến được nối động như `${JAVA_OPTS}` hoặc `%JAVA_OPTS%`; flag lỗi có thể nằm trong file cấu hình được include từ nơi khác.

### Bước 4: Phân loại từng flag

Với mỗi flag, ghi tên, giá trị, mục đích ban đầu, nguồn cấu hình, trạng thái trên JDK cũ và trạng thái trên JDK đích. Đối chiếu tài liệu flag, release notes và tài liệu migration của đúng nhà cung cấp.

### Bước 5: Chọn cách xử lý

- **Sai chính tả hoặc cú pháp:** sửa đúng tên, dấu, giá trị và đơn vị.
- **Flag deprecated:** xác định cơ chế mới và lập kế hoạch thay thế trước khi flag bị loại bỏ.
- **Flag obsolete nhưng không còn tác dụng:** bỏ hoặc thay theo mục tiêu cấu hình; xác minh hành vi sau khi bỏ.
- **Flag removed:** tìm cơ chế thay thế có cùng mục tiêu, hoặc điều chỉnh thiết kế nếu không còn tương đương.
- **Flag renamed:** xác nhận tên mới và mapping giá trị; không thay chuỗi máy móc.
- **Flag experimental/diagnostic:** xác minh yêu cầu unlock và quyết định có thực sự cần bật trong môi trường đó không.

### Bước 6: Kiểm tra trên runtime đích

Khởi động bằng đúng JDK, đúng user, đúng container và gần nhất với cấu hình production. Kiểm tra output startup, flag runtime, GC log, heap usage, module access hoặc dữ liệu liên quan đến mục tiêu của flag.

### Bước 7: Ghi nhận và chuẩn bị rollback

Lưu cấu hình cũ, cấu hình mới, phiên bản JDK, kết quả kiểm tra và chỉ số trước/sau. Nếu thay đổi collector, heap hoặc module access, hãy có cách quay lại cấu hình trước khi triển khai rộng.

## 7. Ví dụ migration theo mục tiêu cấu hình

### Ví dụ A: Nâng JDK và gặp flag CMS cũ

Script cũ:

```bash
java -Xms2g -Xmx2g -XX:+UseConcMarkSweepGC -jar service.jar
```

Trên HotSpot JDK 14 trở lên, CMS đã bị loại bỏ. Hãy xác định vì sao CMS được chọn: mục tiêu pause, throughput, kinh nghiệm vận hành hay một cấu hình sao chép từ hệ thống cũ. Chạy benchmark trên collector được hỗ trợ, ví dụ G1 hoặc một collector khác phù hợp với JDK và mục tiêu, rồi so sánh pause, throughput, CPU và footprint. Việc xóa flag có thể khiến JVM dùng collector mặc định; điều đó có thể làm thay đổi hành vi dù ứng dụng vẫn khởi động.

### Ví dụ B: Cấu hình PermGen cũ

Script cũ:

```bash
java -XX:PermSize=128m -XX:MaxPermSize=512m -jar service.jar
```

Trên HotSpot Java 8 trở lên, PermGen đã được thay bằng Metaspace. Trước khi thêm `-XX:MaxMetaspaceSize`, hãy xác định mục đích ban đầu của giới hạn PermGen và đo class metadata trong ứng dụng. Nếu đặt giới hạn Metaspace quá thấp, có thể phát sinh lỗi metadata exhaustion. Nếu không có yêu cầu giới hạn rõ ràng, không nhất thiết phải thêm một giới hạn mới chỉ để thay thế cấu hình cũ.

### Ví dụ C: Chuyển cấu hình GC log sang unified logging

Một cấu hình cũ có thể dùng các flag logging trước JDK 9. Với HotSpot hỗ trợ unified logging, có thể chuyển sang:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar service.jar
```

Sau migration, kiểm tra file có được tạo, nội dung có các sự kiện cần thiết, timestamp có thể đối chiếu với log ứng dụng và rotation/retention có được quản lý hay không. Cú pháp output và selector cần được điều chỉnh theo nhu cầu cũng như phiên bản JDK.

## 8. Khi nào nên dùng `IgnoreUnrecognizedVMOptions`?

HotSpot cung cấp flag:

```bash
-XX:+IgnoreUnrecognizedVMOptions
```

Flag này yêu cầu JVM bỏ qua một số tùy chọn VM không nhận diện thay vì dừng vì lỗi. Nó có thể hữu ích trong một số script dùng chung cho nhiều phiên bản, khi đã chủ động xác định rằng một tùy chọn cụ thể không có trên một số runtime.

Tuy nhiên, nếu dùng rộng rãi, nó có thể che giấu lỗi đánh máy hoặc khiến một flag tuning quan trọng bị bỏ qua mà ứng dụng vẫn khởi động. Không dùng nó như cách sửa mặc định cho một migration chưa được kiểm chứng. Nếu thật sự cần hỗ trợ nhiều JDK, tốt hơn là phát hiện phiên bản runtime và chọn danh sách flag tương ứng; sau đó vẫn xác minh cấu hình hiệu lực.

Flag này cũng không biến một giá trị sai thành giá trị hợp lệ và không bảo đảm mọi lỗi khởi tạo JVM đều được bỏ qua. Hành vi cụ thể phải được kiểm tra trên HotSpot phiên bản đích.

## 9. Diagnostic và experimental flags

Một số flag nội bộ của HotSpot được phân loại diagnostic hoặc experimental. Để xem hoặc dùng một số flag thuộc nhóm này, JVM có thể yêu cầu mở khóa trước:

```bash
-XX:+UnlockDiagnosticVMOptions
-XX:+UnlockExperimentalVMOptions
```

Đây là hai nhóm khác nhau; không phải flag nào cũng cần cả hai. Nếu JVM báo flag cần unlock, hãy kiểm tra phân loại và tài liệu của đúng bản JDK. Đặt tùy chọn unlock trước flag cần mở khóa để cách phân tích tham số rõ ràng.

Không nên bật hàng loạt flag diagnostic hoặc experimental trong production chỉ để “xem thử”. Một số tùy chọn có thể làm tăng overhead, thay đổi đường thực thi, tạo lượng log lớn hoặc thay đổi giữa các bản phát hành. Hãy bật có mục đích, giới hạn thời gian nếu có thể và ghi nhận tác động.

## 10. Kiểm tra sau khi sửa cấu hình

Khởi động thành công mới chỉ là bước đầu. Cần kiểm tra flag đã được áp dụng và mục tiêu ban đầu còn đạt được.

| Mục tiêu của flag | Kiểm tra sau migration |
|---|---|
| Giới hạn heap | Xem flag hiệu lực, heap max và hành vi cấp phát dưới tải. |
| Chọn GC | Xác nhận collector đang chạy và so sánh pause, throughput, CPU, heap occupancy. |
| Cấu hình Metaspace | Theo dõi metadata usage, class unloading và nguy cơ `OutOfMemoryError: Metaspace`. |
| GC logging | Xác nhận log có được ghi, đủ sự kiện, timestamp và retention phù hợp. |
| Module access | Chạy luồng chức năng cần reflection/access; kiểm tra cảnh báo hoặc lỗi `InaccessibleObjectException`. |
| JIT/diagnostic | Xác nhận flag có hiệu lực và quan sát overhead, code cache hoặc dữ liệu ghi nhận. |
| Thread stack | Kiểm tra khả năng tạo luồng, độ sâu stack và mức tiêu thụ native memory trong tải thực tế. |

Với HotSpot, các lệnh sau hữu ích trong quá trình kiểm tra:

```bash
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> VM.version
```

Đối chiếu giá trị flag với command line và mục tiêu cấu hình. Nếu flag có thể thay đổi lúc runtime, hãy kiểm tra khả năng quản lý và giá trị hiện tại theo đúng tài liệu của flag; đừng giả định mọi `-XX` đều có thể đổi bằng `jcmd`.

## 11. Danh sách kiểm tra khi nâng cấp JDK

Trước khi chuyển một service sang JDK mới, hãy hoàn thành các việc sau:

1. Thu thập command line đầy đủ, bao gồm các biến môi trường và cấu hình wrapper.
2. Ghi nhận vendor, version, build và kiến trúc của JDK đang chạy.
3. Lập danh sách toàn bộ `-X`, `-XX`, `-D`, launcher và module options.
4. Tra trạng thái mỗi flag trên phiên bản đích: supported, deprecated, obsolete, removed, renamed, experimental hoặc diagnostic.
5. Đối chiếu release notes và migration guide của nhà cung cấp.
6. Xác định mục tiêu ban đầu của từng flag thay vì chỉ sao chép cấu hình cũ.
7. Tạo cấu hình riêng theo dòng JDK nếu cần hỗ trợ nhiều phiên bản.
8. Chạy startup test với đúng tham số và đúng môi trường production-like.
9. Kiểm tra flag hiệu lực và đo lại heap, GC, CPU, latency, native memory hoặc log tùy mục tiêu.
10. Lưu kết quả, phương án rollback và chủ sở hữu cấu hình.

## 12. Tự kiểm tra

**Tình huống 1:** Lệnh `java -jar app.jar -Xmx2g` chạy nhưng heap không tăng theo cấu hình mong muốn. Vì sao?

**Gợi ý:** `-Xmx2g` đứng sau `-jar` nên được chuyển cho ứng dụng như một argument; hãy đặt flag trước `-jar`.

**Tình huống 2:** JVM khởi động thành công nhưng in cảnh báo một flag đã obsolete. Có thể kết luận cấu hình vẫn được áp dụng không?

**Gợi ý:** Không. Flag có thể được nhận diện nhưng bỏ qua. Kiểm tra flag runtime và chỉ số thực tế liên quan.

**Tình huống 3:** Sau khi nâng JDK, JVM báo `Unrecognized VM option`. Nên làm gì trước?

**Gợi ý:** Lưu thông báo đầy đủ, xác nhận runtime thực tế, tìm nguồn truyền flag và tra release notes của phiên bản đích.

**Tình huống 4:** Có thể thay `-XX:MaxPermSize` bằng `-XX:MaxMetaspaceSize` rồi giữ nguyên con số cũ không?

**Gợi ý:** Không nên thay máy móc. PermGen và Metaspace khác nhau về cách quản lý; cần đo metadata usage và hiểu mục tiêu của giới hạn cũ.

**Tình huống 5:** Có nên bật `-XX:+IgnoreUnrecognizedVMOptions` trên mọi môi trường để ứng dụng chạy qua nhiều JDK không?

**Gợi ý:** Không nên dùng mặc định. Nó có thể che giấu flag sai hoặc cấu hình quan trọng bị bỏ qua. Hãy phân nhánh cấu hình theo phiên bản và xác minh flag hiệu lực.

## Kết luận

Tùy chọn JVM có vòng đời và phạm vi hỗ trợ riêng theo launcher, implementation và phiên bản JDK. Khi một flag không hợp lệ, đã đổi tên hoặc bị loại bỏ, cần xác định đúng runtime, tìm nguồn cấu hình, phân loại trạng thái và hiểu mục tiêu ban đầu trước khi thay thế. Sau migration, hãy xác minh cả giá trị flag lẫn hành vi runtime dưới tải phù hợp. Quy trình này giúp nâng cấp JDK có kiểm soát và tránh tình huống ứng dụng khởi động thành công nhưng âm thầm chạy với cấu hình khác dự kiến.
