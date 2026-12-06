# Xác định đúng PID, phiên bản JVM và tiến trình cần quan sát

## 1. Vì sao phải xác định đúng tiến trình trước khi chẩn đoán?

Một máy chủ có thể chạy nhiều JVM cùng lúc: API server, worker, scheduler, công cụ build, agent giám sát hoặc tiến trình Java phụ trợ. Mỗi JVM có heap, thread, class loader, GC và cấu hình riêng. Nếu lấy thread dump, heap dump hoặc JFR từ nhầm PID, toàn bộ kết luận sau đó có thể sai.

Trước khi chạy một lệnh chẩn đoán, cần xác nhận ít nhất:

1. **PID** của tiến trình hệ điều hành cần quan sát.
2. **Danh tính tiến trình**: command/executable, ứng dụng, arguments và thời điểm khởi chạy.
3. **Phiên bản JVM thực tế** của tiến trình đích, không chỉ phiên bản `java` trong terminal hiện tại.
4. **Runtime và môi trường**: vendor, đường dẫn Java, flags, container/PID namespace và quyền attach.
5. **Tính nhất quán của mục tiêu**: PID vẫn thuộc cùng tiến trình khi bắt đầu thu thập dữ liệu.

PID là số định danh trong một phạm vi hệ điều hành. PID có thể được tái sử dụng sau khi tiến trình kết thúc và có thể khác giữa host với container. Vì vậy, chỉ sao chép một con số PID từ log cũ là chưa đủ.

## 2. Quy trình xác định mục tiêu an toàn

Một quy trình thực tế có thể đi theo thứ tự:

```mermaid
flowchart TD
    A[Xac dinh ung dung va moi truong] --> B[Tim JVM processes]
    B --> C[Chon PID ung vien]
    C --> D[Doi chieu command va executable]
    D --> E[Doc version, flags va properties cua target]
    E --> F{Dung ung dung va dung JVM?}
    F -->|Khong| B
    F -->|Co| G[Kiem tra quyen va attach]
    G --> H[Chay lenh diagnostic read-only phu hop]
    H --> I[Luu PID, timestamp va context cung artifact]
```

Đừng bắt đầu bằng lệnh tạo heap dump hoặc thay đổi runtime. Trước tiên hãy xác minh danh tính tiến trình bằng các lệnh đọc thông tin; sau đó mới chọn công cụ và thao tác phù hợp.

## 3. Tìm các JVM đang chạy bằng `jcmd`

`jcmd` là công cụ JDK để gửi diagnostic command đến một JVM đang chạy. Lệnh liệt kê thường dùng:

```bash
jcmd -l
```

Ví dụ đầu ra giả định:

```text
18420 com.example.orders.OrderService
19108 com.example.billing.BillingWorker
20544 jdk.jcmd/sun.tools.jcmd.JCmd -l
```

Trong ví dụ, PID `18420` có vẻ là OrderService, còn `19108` là BillingWorker. Tuy nhiên, tên lớp main hoặc chuỗi command không phải bằng chứng duy nhất. Hãy xác minh thêm executable, arguments và thông tin JVM đích.

### 3.1. `jcmd -l` có giới hạn gì?

- Nó liệt kê JVM mà công cụ có thể phát hiện trong phạm vi hệ thống/namespace hiện tại.
- Tiến trình có thể không xuất hiện nếu chạy ở container hoặc PID namespace khác.
- Quyền người dùng, cơ chế attach, cấu hình JVM và trạng thái tiến trình có thể ảnh hưởng khả năng phát hiện.
- JVM đã thoát hoặc đang khởi động/kết thúc có thể không còn là mục tiêu hợp lệ.
- Bản JRE tối giản có thể không chứa `jcmd`; công cụ thường nằm trong JDK.

Nếu không thấy tiến trình, không nên kết luận ứng dụng không chạy. Hãy kiểm tra namespace, container, user và công cụ JDK được dùng.

## 4. Dùng `jps` để liệt kê JVM

`jps` là công cụ khác trong JDK để liệt kê các JVM có thể quan sát:

```bash
jps -lv
```

Các tùy chọn thường dùng:

- `-l`: hiển thị tên lớp main đầy đủ hoặc JAR.
- `-v`: hiển thị arguments truyền cho JVM.
- `-m`: hiển thị arguments truyền cho `main()`.

Ví dụ:

```text
18420 com.example.orders.OrderService -Xms512m -Xmx2g
19108 com.example.billing.BillingWorker -Xmx768m
```

`jps` hữu ích khi cần rà soát nhanh nhiều JVM. Nó không thay thế việc kiểm tra tiến trình ở góc nhìn OS và cũng có giới hạn phát hiện tương tự `jcmd`.

Trong nhiều tình huống, `jcmd -l` là điểm bắt đầu tốt vì sau khi tìm được PID, có thể dùng ngay các diagnostic command của chính `jcmd`.

## 5. Xác minh PID ở góc nhìn hệ điều hành

### 5.1. Linux

Liệt kê tiến trình Java:

```bash
ps -eo pid,ppid,user,lstart,etime,args | grep '[j]ava'
```

Kiểm tra một PID cụ thể:

```bash
ps -fp 18420
```

Đọc executable và command line của tiến trình:

```bash
readlink -f /proc/18420/exe
tr '\0' ' ' < /proc/18420/cmdline
cat /proc/18420/status
```

Các thông tin hữu ích:

- `exe`: executable thực tế mà process đang dùng.
- `cmdline`: command line khi process được khởi chạy; arguments có thể chứa dữ liệu nhạy cảm.
- `status`: UID/GID, thread count và các thông tin trạng thái khác.
- `PPid`: tiến trình cha, hữu ích khi JVM được supervisor/container runtime khởi chạy.

Không đưa toàn bộ command line hoặc environment vào ticket/log công khai nếu chúng có thể chứa token, password hoặc secret.

### 5.2. Windows PowerShell

Liệt kê tiến trình Java:

```powershell
Get-CimInstance Win32_Process -Filter "Name = 'java.exe'" |
    Select-Object ProcessId, ParentProcessId, ExecutablePath, CommandLine
```

Kiểm tra một PID:

```powershell
Get-CimInstance Win32_Process -Filter "ProcessId = 18420" |
    Format-List ProcessId, ParentProcessId, CreationDate, ExecutablePath, CommandLine
```

Có thể dùng Task Manager, Process Explorer hoặc `tasklist` để tìm PID, nhưng PowerShell/CIM thường cung cấp thêm executable và command line để xác minh.

### 5.3. macOS

Có thể dùng:

```bash
ps -axo pid,ppid,user,lstart,etime,command | grep '[j]ava'
```

Đường dẫn executable và chi tiết process có thể khác Linux. Dùng `ps`, `jcmd` và thông tin launch của service để đối chiếu.

## 6. PID trong container và PID namespace

Container thường có PID namespace riêng. Một tiến trình có thể có PID `1` bên trong container nhưng có PID khác trên host. Lệnh chạy ở host có thể không nhìn thấy JVM theo cùng PID mà ứng dụng hiển thị bên trong container.

Ví dụ khái niệm:

```text
Host PID namespace                  Container PID namespace
PID 28741  java OrderService  <----> PID 1  java OrderService
```

Nếu đang dùng Kubernetes hoặc Docker:

- Xác định đúng pod/container đang chạy ứng dụng.
- Chạy `jcmd -l` trong cùng container hoặc PID namespace với JVM khi có thể.
- Nếu attach từ host, xác nhận PID host tương ứng với PID trong container.
- Kiểm tra user và quyền trong container; root trong container không nhất thiết có mọi quyền trên host.
- Dùng đúng JDK/tooling có thể attach đến JVM đích.

Một số ví dụ thao tác:

```bash
docker exec -it orders-container sh
jcmd -l
```

Với Kubernetes:

```bash
kubectl exec -it orders-pod -c orders -- sh
jcmd -l
```

Tên container, pod và container name ở trên chỉ là ví dụ. Trong pod nhiều container, phải chọn đúng container đang chạy JVM cần quan sát.

### 6.1. PID có thể bị tái sử dụng

Sau khi process kết thúc, hệ điều hành có thể cấp lại PID đó cho process khác. Nếu một automation lưu PID quá lâu rồi chạy lệnh chẩn đoán, nó có thể tác động nhầm tiến trình mới.

Để giảm rủi ro, ghi kèm:

- PID và PID namespace.
- Thời điểm process được tạo/start time.
- Executable path và command identity.
- Container/pod hoặc service identity.
- JVM version và command line đã xác minh.

Nếu dùng script, hãy xác minh lại process identity ngay trước lệnh diagnostic có tác động lớn.

## 7. Xác định phiên bản JVM thực tế của tiến trình đích

Một lỗi thường gặp là chạy:

```bash
java -version
```

Lệnh này chỉ hiển thị Java executable được tìm thấy qua `PATH` trong terminal hiện tại. Nó không chứng minh JVM của ứng dụng đang chạy cùng phiên bản hoặc cùng vendor.

Để hỏi JVM đích, dùng:

```bash
jcmd 18420 VM.version
```

Lệnh này yêu cầu tiến trình có PID `18420` cung cấp thông tin phiên bản runtime đang chạy. Nó thường hiển thị version/build của VM và thông tin vendor.

Có thể kiểm tra thêm:

```bash
jcmd 18420 VM.info
```

`VM.info` cung cấp thông tin runtime tổng quát hơn, tùy JDK. Nếu diagnostic command không được hỗ trợ, kiểm tra `jcmd 18420 help` và dùng nguồn thông tin khác phù hợp.

### 7.1. Đối chiếu executable của target

Trên Linux:

```bash
readlink -f /proc/18420/exe
```

Đường dẫn này giúp xác định binary đang chạy. So sánh với:

```bash
which java
java -version
```

Hai đường dẫn có thể khác nhau do service dùng absolute path, wrapper, symlink hoặc runtime riêng. Với Windows, kiểm tra `ExecutablePath` bằng CIM/Process Explorer.

### 7.2. Vendor và build cũng quan trọng

Hai JVM cùng báo Java 21 vẫn có thể khác vendor, build, patch level hoặc flags. Khi tái hiện sự cố, hãy ghi nhận đầy đủ output `VM.version`, vendor/build và OS architecture thay vì chỉ ghi “Java 21”.

## 8. Đọc command line và JVM flags của target

### 8.1. `VM.command_line`

```bash
jcmd 18420 VM.command_line
```

Lệnh này giúp xem command line mà JVM đích được khởi chạy với. Nó hữu ích để xác định:

- `-Xms`, `-Xmx`, `-Xss`.
- GC selection flags.
- System properties truyền bằng `-D`.
- Agent, module options và các cờ runtime khác.
- Main class hoặc JAR.

Command line có thể chứa secret. Chỉ chia sẻ phần cần thiết và che credential trước khi đưa vào log/ticket.

### 8.2. `VM.flags`

```bash
jcmd 18420 VM.flags
jcmd 18420 VM.flags -all
```

`VM.flags` hiển thị cờ JVM đang dùng. `-all` có thể hiển thị nhiều flag hơn, bao gồm giá trị và trạng thái theo runtime. Đây là cách kiểm tra hiệu quả khi cần xác minh GC, heap, JIT, diagnostic hoặc container-related flags.

### 8.3. `VM.system_properties`

```bash
jcmd 18420 VM.system_properties
```

Lệnh này hiển thị system properties của tiến trình đích, chẳng hạn `java.version`, `java.vendor`, `java.home`, `os.arch`, `user.dir` và properties do ứng dụng truyền vào.

System properties có thể chứa endpoint, đường dẫn hoặc secret tùy ứng dụng. Không chia sẻ output đầy đủ khi chưa rà soát dữ liệu nhạy cảm.

### 8.4. Xác minh các diagnostic command được hỗ trợ

```bash
jcmd 18420 help
jcmd 18420 help VM.version
```

Danh sách lệnh có thể khác theo JDK vendor, version và loại JVM. Một số command cần quyền cao hơn hoặc có thể gây pause/tác động. Đọc help của target trước khi chạy.

## 9. Chọn đúng JDK tools để attach

`jcmd`, `jstack`, `jmap`, `jps` là công cụ đi kèm JDK. Để tránh lỗi không tương thích:

- Dùng tool từ JDK tương thích với phiên bản JVM đích; tốt nhất dùng JDK tương ứng hoặc được vendor hỗ trợ.
- Đảm bảo tool chạy trên cùng host/PID namespace hoặc có cơ chế attach hợp lệ.
- Chạy bằng user phù hợp với user sở hữu JVM.
- Xác nhận filesystem/temporary directory và attach socket có thể truy cập.
- Không giả định JRE tối giản hoặc container image production có sẵn mọi diagnostic tool.

Nếu có nhiều JDK cài trên máy, `jcmd` trong `PATH` có thể đến từ JDK khác với JVM đích. Có thể gọi bằng absolute path:

```bash
/opt/jdk-21/bin/jcmd 18420 VM.version
```

Trên Windows:

```powershell
& 'C:\Java\jdk-21\bin\jcmd.exe' 18420 VM.version
```

Điều chỉnh đường dẫn theo môi trường thật. Gọi đúng tool binary giúp giảm nhầm lẫn về phiên bản và quyền.

## 10. Quyền attach và các nguyên nhân không kết nối được

HotSpot sử dụng cơ chế attach để diagnostic tool gửi lệnh đến JVM đang chạy. Attach có thể bị giới hạn bởi:

- User/permission: tool chạy dưới user khác với JVM hoặc không có quyền truy cập cần thiết.
- Namespace/container: tool không nhìn thấy PID hoặc attach endpoint của target.
- JVM flag `-XX:+DisableAttachMechanism`: vô hiệu hóa cơ chế attach trong các runtime hỗ trợ flag này.
- JVM đang khởi động, shutdown, crash hoặc không phản hồi.
- JDK tool không tương thích hoặc không cùng môi trường.
- Temporary directory, filesystem permission hoặc cơ chế bảo vệ hệ điều hành.

Không nên bật attach bằng cách thay đổi flags trên production mà không có kế hoạch restart và đánh giá bảo mật. Nếu attach bị tắt từ lúc khởi động, có thể phải dùng các nguồn telemetry đã cấu hình sẵn như JFR continuous recording, GC logs, metrics hoặc restart có kiểm soát để bật diagnostic phù hợp.

### 10.1. Một số lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| `jcmd -l` không thấy JVM | Khác namespace/container, user hoặc attach không khả dụng | Chạy trong container, kiểm tra PID và user |
| `AttachNotSupportedException` | Attach endpoint không sẵn sàng hoặc runtime không hỗ trợ | Xem JVM version, flags, temp directory và trạng thái process |
| `Operation not permitted` | Thiếu quyền OS hoặc security policy | Kiểm tra user, namespace, container security context |
| `No such process` | PID sai, process đã kết thúc hoặc PID bị tái sử dụng | Xác minh lại process identity và start time |
| `Unknown diagnostic command` | Lệnh không có ở JVM/version đó | Dùng `jcmd PID help` |
| `java -version` khác `VM.version` | Terminal và service dùng Java binary khác nhau | Kiểm tra executable path của process |
| PID trong container khác PID host | PID namespace | Chạy tool trong đúng namespace hoặc map PID |

## 11. Ví dụ quy trình xác minh hoàn chỉnh

Giả sử cần chẩn đoán một service tên OrderService trên Linux.

**Bước 1: tìm ứng viên**

```bash
jcmd -l
ps -eo pid,ppid,user,lstart,etime,args | grep '[j]ava'
```

Giả sử tìm thấy PID `18420` với main class `com.example.orders.OrderService`.

**Bước 2: xác minh process identity**

```bash
ps -fp 18420
readlink -f /proc/18420/exe
```

Đối chiếu user, parent PID, executable và command line với service đang điều tra.

**Bước 3: hỏi phiên bản target**

```bash
jcmd 18420 VM.version
jcmd 18420 VM.info
```

Ghi lại vendor, version, build và kiến trúc.

**Bước 4: ghi nhận cấu hình**

```bash
jcmd 18420 VM.command_line
jcmd 18420 VM.flags
```

Che các property hoặc argument nhạy cảm trước khi chia sẻ output.

**Bước 5: xác minh công cụ và quyền**

```bash
jcmd 18420 help
```

Nếu các lệnh đọc thông tin cơ bản thành công, có thể chọn tiếp thread dump, JFR hoặc GC diagnostics tùy mục tiêu. Trước một thao tác tạo artifact lớn hoặc có thể gây pause, hãy đọc mô tả command và đánh giá tác động.

## 12. Ghi nhận context cùng artifact chẩn đoán

Một thread dump hoặc heap dump riêng lẻ có thể mất nhiều ý nghĩa nếu thiếu thông tin về tiến trình. Khi lưu artifact, ghi kèm metadata:

| Trường | Ví dụ |
|---|---|
| Service | `orders-api` |
| Environment | `production`, `staging` |
| Host/container | node hoặc container identity |
| PID namespace/PID | container PID và host PID nếu khác |
| Process start time | thời điểm process được tạo |
| Main class/JAR | `com.example.orders.OrderService` |
| Java executable | đường dẫn binary của target |
| JVM vendor/version/build | output từ `VM.version` |
| JVM flags | output đã lọc từ `VM.flags` |
| Timestamp | thời điểm artifact được tạo, kèm timezone |
| Diagnostic command | command và tùy chọn đã dùng |

Không đưa secret, access token, password hoặc dữ liệu cá nhân từ command line/system properties vào metadata công khai. Heap dump và thread dump cũng có thể chứa dữ liệu nhạy cảm; lưu trữ và chia sẻ theo chính sách bảo mật của tổ chức.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `java -version` cho biết version của ứng dụng đang chạy | Nó chỉ cho biết Java executable trong shell hiện tại; hỏi target bằng `jcmd PID VM.version` |
| PID là duy nhất vĩnh viễn | PID có thể được tái sử dụng sau khi process kết thúc |
| PID trong container bằng PID trên host | PID namespace có thể ánh xạ một process thành các PID khác nhau |
| `jcmd -l` thấy mọi JVM trên máy | Phạm vi quan sát phụ thuộc namespace, user, attach và runtime |
| Chọn process chỉ dựa vào tên `java` | Cần đối chiếu main class, executable, arguments, user và start time |
| Bất kỳ JDK `jcmd` nào cũng attach được mọi JVM | Phiên bản, vendor, OS, namespace và quyền có thể ảnh hưởng |
| Không thấy JVM trong `jps` nghĩa là service đã chết | Có thể do container, namespace, user hoặc tooling |
| `VM.command_line` và system properties luôn an toàn để chia sẻ | Chúng có thể chứa credential hoặc thông tin nhạy cảm |
| Attach thất bại luôn do PID sai | Có thể do DisableAttachMechanism, permission, temp directory hoặc target không phản hồi |
| Có PID là đủ để lưu artifact | Cần thêm process identity, start time, JVM version, namespace và timestamp |

## 14. Tự kiểm tra kiến thức

1. Vì sao phải xác minh đúng PID trước khi lấy thread dump hoặc heap dump?
2. `jcmd -l` và `jps -lv` giúp tìm JVM như thế nào?
3. Vì sao `java -version` không chứng minh phiên bản JVM của service đang chạy?
4. Dùng lệnh nào để hỏi version, flags và command line của target JVM?
5. PID namespace làm thay đổi cách xác định process trong container ra sao?
6. PID reuse có thể khiến automation chẩn đoán nhầm tiến trình như thế nào?
7. Những nguyên nhân nào khiến attach thất bại dù PID vẫn tồn tại?
8. Vì sao nên dùng JDK tool tương thích với target JVM?
9. Khi lưu heap dump/thread dump, cần ghi lại metadata nào để kết quả có thể diễn giải?
10. Những thông tin nào trong command line hoặc system properties cần được che trước khi chia sẻ?

## 15. Ghi nhớ

Trước mọi thao tác chẩn đoán JVM, hãy xác định đúng tiến trình bằng PID, command identity, executable, user, start time và PID namespace. `jcmd -l` hoặc `jps -lv` giúp tìm JVM; `ps`, `/proc` hoặc CIM giúp xác minh ở góc nhìn hệ điều hành. `java -version` chỉ mô tả Java trong shell, còn `jcmd PID VM.version`, `VM.command_line`, `VM.flags` và `VM.system_properties` cung cấp thông tin của JVM đích. Attach phụ thuộc phiên bản tooling, user, namespace, filesystem và cấu hình như `DisableAttachMechanism`. Ghi lại process context cùng timestamp cho mỗi artifact và che dữ liệu nhạy cảm trước khi chia sẻ.
