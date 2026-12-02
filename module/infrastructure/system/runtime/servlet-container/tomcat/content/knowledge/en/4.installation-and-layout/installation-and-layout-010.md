# Chạy foreground để kiểm chứng lần khởi động đầu

Lần khởi động đầu tiên của Apache Tomcat nên được thực hiện ở chế độ foreground để người vận hành quan sát trực tiếp quá trình khởi tạo. Khi chạy bằng lệnh `run`, tiến trình Tomcat gắn với terminal hiện tại; thông báo khởi động, cảnh báo và lỗi có thể xuất hiện ngay trên màn hình. Cách chạy này giúp kiểm tra JDK, cấu hình, cổng mạng, quyền truy cập và khả năng nạp ứng dụng trước khi chuyển sang chạy nền hoặc giao cho system service quản lý.

Trong module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, thao tác khởi động được đặt trong bối cảnh vận hành một servlet container thực tế: cấu hình connector, vòng đời servlet, classloader, triển khai WAR, session, JNDI, TLS, logging, giám sát và xử lý sự cố production. Bài này tập trung vào một lần khởi động có kiểm soát, cách đọc kết quả và cách khoanh vùng lỗi khi Tomcat chưa sẵn sàng.

## 1. Vì sao lần đầu nên chạy foreground?

Chạy foreground giữ tiến trình trong terminal để người vận hành thấy được thứ tự khởi tạo. Khi Tomcat khởi động, JVM được tạo, cấu hình Server được đọc, các Service và Connector được khởi tạo, rồi Engine, Host, Context và ứng dụng web được nạp. Nếu một bước thất bại, thông báo thường xuất hiện gần thời điểm xảy ra lỗi.

Chế độ foreground có một số lợi ích thực tế:

- **Quan sát ngay:** thấy thông tin phiên bản Tomcat, JVM, hệ điều hành và các Connector bắt đầu lắng nghe.
- **Phát hiện lỗi cấu hình:** lỗi XML, thuộc tính không hợp lệ hoặc thành phần không thể khởi tạo được hiển thị trong quá trình start.
- **Phát hiện xung đột cổng:** lỗi bind thường chỉ rõ địa chỉ và cổng không thể sử dụng.
- **Kiểm tra ứng dụng:** có thể thấy quá trình deploy WAR, khởi tạo Context, listener và servlet.
- **Dừng có kiểm soát:** có thể gửi tín hiệu ngắt từ terminal và quan sát quá trình shutdown.

Lệnh `start` thường đưa Tomcat chạy nền và trả quyền điều khiển về terminal. Mô hình đó phù hợp với một số quy trình vận hành, nhưng khó quan sát hơn khi đang xác minh cài đặt lần đầu. Vì vậy, hãy dùng `run` cho bước kiểm chứng ban đầu; sau khi đạt yêu cầu mới cấu hình cơ chế chạy lâu dài.

## 2. Hiểu các thư mục và biến môi trường trước khi chạy

Một bản cài Tomcat thông thường có cấu trúc tương tự:

```text
apache-tomcat/
├── bin/       # Script khởi động, dừng và tiện ích quản trị
├── conf/      # server.xml, web.xml, logging.properties và cấu hình khác
├── lib/       # Thư viện dùng chung của Tomcat
├── logs/      # Log của container và ứng dụng theo cấu hình
├── temp/      # File tạm
├── webapps/   # Các web application/WAR được triển khai
└── work/      # File sinh ra trong quá trình chạy, ví dụ JSP đã biên dịch
```

Hai biến môi trường quan trọng nhất khi chạy Tomcat là `CATALINA_HOME` và `CATALINA_BASE`.

| Biến | Ý nghĩa |
|---|---|
| `CATALINA_HOME` | Thư mục chứa bản phân phối Tomcat, gồm `bin`, thư viện và các file runtime |
| `CATALINA_BASE` | Thư mục cấu hình và dữ liệu của một instance: `conf`, `logs`, `temp`, `webapps`, `work` |
| `JAVA_HOME` | Thư mục cài JDK mà Tomcat sẽ dùng để chạy JVM |
| `JRE_HOME` | Có thể được dùng để chỉ runtime Java nếu cách cài đặt và script hỗ trợ; trong môi trường quản trị nên khai báo JDK rõ ràng bằng `JAVA_HOME` |

Với lần chạy đơn giản, `CATALINA_BASE` có thể trùng `CATALINA_HOME`. Khi cần nhiều instance dùng chung một bộ binary, mỗi instance có thể có `CATALINA_BASE` riêng để tách cấu hình, log, ứng dụng và dữ liệu runtime. Nếu đã tách hai thư mục, phải chắc chắn `CATALINA_BASE` có cấu trúc và file cấu hình cần thiết; đừng mặc định script sẽ lấy `server.xml` từ `CATALINA_HOME/conf` khi `CATALINA_BASE` đã được đặt.

Tomcat không nên được khởi động bằng một JDK bất kỳ chỉ vì lệnh `java` có thể chạy. Phiên bản JDK phải nằm trong ma trận hỗ trợ của nhánh Tomcat đang dùng và tương thích với ứng dụng. Đặt `JAVA_HOME` rõ ràng giúp tránh việc terminal, service và pipeline chọn các Java runtime khác nhau.

## 3. Preflight trước lần khởi động đầu

Trước khi gọi script, hãy xác minh các điều kiện cơ bản. Làm các bước này giúp phân biệt lỗi môi trường với lỗi cấu hình Tomcat.

### 3.1. Kiểm tra Java

Trên Linux hoặc macOS:

```bash
echo "$JAVA_HOME"
"$JAVA_HOME/bin/java" -version
```

Trên Windows PowerShell:

```powershell
$env:JAVA_HOME
& "$env:JAVA_HOME\bin\java.exe" -version
```

Nếu `JAVA_HOME` rỗng, trỏ đến thư mục không tồn tại hoặc là phiên bản Java không được Tomcat hỗ trợ, hãy sửa môi trường trước khi start. Nếu dùng nhiều terminal hoặc nhiều user hệ điều hành, kiểm tra đúng user sẽ chạy Tomcat; biến môi trường của tài khoản đăng nhập có thể khác biến của service account.

### 3.2. Kiểm tra đường dẫn Tomcat

Trên Linux hoặc macOS:

```bash
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE="$CATALINA_HOME"
test -x "$CATALINA_HOME/bin/catalina.sh" && echo "Tomcat script: OK"
test -f "$CATALINA_BASE/conf/server.xml" && echo "server.xml: OK"
```

Thay `/opt/apache-tomcat` bằng đường dẫn cài đặt thật. Nếu script không có quyền thực thi sau khi giải nén hoặc sao chép, có thể cần cấp quyền execute cho script theo chính sách hệ điều hành.

Trên Windows PowerShell:

```powershell
$env:CATALINA_HOME = 'C:\tools\apache-tomcat'
$env:CATALINA_BASE = $env:CATALINA_HOME
Test-Path "$env:CATALINA_HOME\bin\catalina.bat"
Test-Path "$env:CATALINA_BASE\conf\server.xml"
```

Kết quả `True` xác nhận file tồn tại. Nếu dùng đường dẫn có dấu cách, luôn đặt đường dẫn trong dấu nháy khi gọi script.

### 3.3. Kiểm tra cổng dự kiến

Đọc Connector trong `server.xml` để xác định cổng và địa chỉ bind thực tế. Bản cấu hình mặc định thường có HTTP Connector trên `8080`, nhưng không nên giả định mọi môi trường đều giữ cổng này. Có thể có thêm HTTPS Connector, AJP hoặc Connector tùy chỉnh.

Trên Linux:

```bash
ss -ltnp
```

Trên Windows PowerShell, thay `8080` bằng cổng trong cấu hình:

```powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue
```

Nếu cổng đã có tiến trình khác lắng nghe, cần xác định chủ sở hữu và quyết định dùng cổng khác hay dừng dịch vụ xung đột theo quy trình quản trị. Không dừng tiến trình lạ chỉ để làm Tomcat start được.

### 3.4. Kiểm tra quyền ghi

User chạy Tomcat cần đọc được file cấu hình, thư viện, WAR và tài nguyên ứng dụng; đồng thời cần quyền ghi vào những thư mục runtime được cấu hình, thường gồm `logs`, `temp` và `work`. Không nên chạy Tomcat bằng `root` hoặc tài khoản Administrator chỉ để vượt qua lỗi permission. Hãy cấp đúng quyền sở hữu và quyền truy cập tối thiểu cho user dịch vụ.

## 4. Kiểm tra phiên bản và cấu hình trước khi start

Script `catalina` cung cấp các lệnh tiện ích để xem phiên bản và kiểm tra cấu hình. Chạy các lệnh từ terminal có cùng biến môi trường dự kiến dùng khi khởi động.

### 4.1. Xem phiên bản Tomcat và JVM

Linux hoặc macOS:

```bash
"$CATALINA_HOME/bin/catalina.sh" version
```

Windows PowerShell:

```powershell
& "$env:CATALINA_HOME\bin\catalina.bat" version
```

Đối chiếu kết quả với bản Tomcat đã tải và JDK dự kiến. Nếu output hiển thị một Java runtime khác với `JAVA_HOME`, hãy kiểm tra cách script chọn `JAVA_HOME`/`JRE_HOME`, file `setenv` và môi trường shell.

### 4.2. Kiểm tra cấu hình

Nếu phiên bản Tomcat cung cấp lệnh `configtest`, chạy:

```bash
"$CATALINA_HOME/bin/catalina.sh" configtest
```

Hoặc trên Windows:

```powershell
& "$env:CATALINA_HOME\bin\catalina.bat" configtest
```

Lệnh này giúp phát hiện một số lỗi đọc và khởi tạo cấu hình, đặc biệt là lỗi trong `server.xml`. Nó không thay thế lần chạy thật: cổng vẫn có thể bị chiếm sau thời điểm kiểm tra, chứng thư hoặc tài nguyên ngoài có thể không truy cập được, và ứng dụng có thể lỗi khi deploy.

Nếu dùng `setenv.sh` hoặc `setenv.bat` để đặt heap, system property hay JVM option, hãy kiểm tra file đó nằm trong `CATALINA_BASE/bin` (hoặc vị trí được script hỗ trợ) và được nạp đúng. Chỉ thêm các tham số JVM mà ứng dụng cần; tránh sao chép nguyên một bộ tham số từ môi trường khác.

## 5. Khởi động Tomcat ở chế độ foreground

### 5.1. Linux hoặc macOS

Từ terminal:

```bash
"$CATALINA_HOME/bin/catalina.sh" run
```

Nếu chạy trực tiếp trong thư mục cài đặt và biến môi trường chưa được export, có thể gọi script bằng đường dẫn tương đối:

```bash
cd /opt/apache-tomcat
bin/catalina.sh run
```

Lệnh `run` giữ Tomcat gắn với terminal. Terminal sẽ không trả prompt cho đến khi tiến trình kết thúc. Không đóng cửa sổ terminal trong lúc đang quan sát lần khởi động đầu.

### 5.2. Windows PowerShell

```powershell
& "$env:CATALINA_HOME\bin\catalina.bat" run
```

Hoặc mở Command Prompt, chuyển đến thư mục Tomcat và chạy:

```bat
cd /d C:\tools\apache-tomcat
bin\catalina.bat run
```

Trong PowerShell, toán tử `&` dùng để gọi file thực thi theo đường dẫn đã đặt trong chuỗi. Nếu đường dẫn chứa dấu cách, không bỏ dấu nháy.

### 5.3. Quan sát trình tự khởi động

Trong quá trình start, hãy quan sát các nhóm thông tin sau:

1. **Thông tin môi trường:** phiên bản Tomcat, thời điểm build, phiên bản JVM, hệ điều hành và kiến trúc.
2. **Khởi tạo Server và Service:** cấu hình được đọc, các thành phần cấp instance bắt đầu khởi tạo.
3. **Khởi tạo Connector:** mỗi Connector được bind vào địa chỉ/cổng và protocol handler tương ứng được khởi động.
4. **Khởi tạo Container:** Engine, Host và Context được khởi tạo theo cấu hình.
5. **Deploy ứng dụng:** WAR hoặc thư mục ứng dụng được phát hiện; listener, filter và servlet được khởi tạo theo nhu cầu.
6. **Thông báo sẵn sàng:** Tomcat ghi thông báo khởi động Server hoàn tất, thường có dạng `Server startup in [n] milliseconds`.

Thông báo hoàn tất khởi động cho biết vòng khởi tạo của Tomcat đã đi qua điểm start thành công. Nó chưa chứng minh mọi endpoint nghiệp vụ hoạt động đúng hoặc mọi dependency bên ngoài đã sẵn sàng. Cần thực hiện thêm HTTP smoke test và kiểm tra ứng dụng.

```mermaid
flowchart TD
    A[Chạy catalina run] --> B[Đọc Java và cấu hình]
    B --> C[Khởi tạo Server và Service]
    C --> D[Bind các Connector]
    D --> E[Khởi tạo Engine, Host, Context]
    E --> F[Deploy ứng dụng]
    F --> G{Server startup thành công?}
    G -->|Có| H[HTTP smoke test và kiểm tra log]
    G -->|Không| I[Đọc lỗi đầu tiên và khoanh vùng]
    H --> J{Ứng dụng đáp ứng yêu cầu?}
    J -->|Có| K[Dừng foreground có kiểm soát]
    J -->|Không| I
```

### 5.4. Phân biệt cảnh báo với lỗi làm hỏng startup

Không phải mọi dòng `WARNING` đều làm Tomcat không khởi động được. Cần đọc thông báo theo ngữ cảnh và tìm lỗi gốc:

- `INFO` thường mô tả tiến trình bình thường.
- `WARNING` cho biết cấu hình hoặc tình huống cần chú ý; cần đánh giá tác động.
- `SEVERE` thường báo lỗi nghiêm trọng ở một thành phần, nhưng cần xác định nó có chặn Server, Connector hay chỉ một Context.
- Stack trace thường chứa nguyên nhân sâu hơn ở các dòng `Caused by`.

Nếu một web application lỗi deploy, Tomcat process và một Connector vẫn có thể hoạt động. Vì vậy, hãy xác định rõ kết quả đang đánh giá là tiến trình Tomcat, Connector, Context hay endpoint nghiệp vụ.

## 6. Kiểm chứng sau khi Tomcat báo khởi động thành công

Sau khi thấy thông báo startup hoàn tất, mở một terminal khác để kiểm tra kết nối trong khi terminal đầu vẫn giữ foreground process.

### 6.1. Kiểm tra HTTP

Nếu cấu hình HTTP Connector đang lắng nghe ở `8080`, thử:

```bash
curl -i http://127.0.0.1:8080/
```

Nếu ứng dụng được triển khai tại context path `/sample`, kiểm tra đúng đường dẫn:

```bash
curl -i http://127.0.0.1:8080/sample/
```

Trên Windows có thể dùng `curl.exe` nếu có sẵn, hoặc:

```powershell
Invoke-WebRequest -Uri 'http://127.0.0.1:8080/' -UseBasicParsing
```

Đọc status code và response body. `200` cho thấy endpoint trả nội dung thành công theo ứng dụng đang được gọi. `302` có thể là redirect hợp lệ. `401` hoặc `403` có thể cho thấy endpoint đã tới ứng dụng nhưng yêu cầu xác thực hoặc bị từ chối. `404` ở `/` không nhất thiết là Tomcat chưa chạy: có thể không có ROOT application hoặc ứng dụng nằm ở context path khác. Cần thử đúng URL đã deploy và kiểm tra log Context.

### 6.2. Kiểm tra Connector đang lắng nghe

Linux:

```bash
ss -ltnp
```

Windows PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen
```

Kết quả cần chỉ ra đúng cổng và địa chỉ bind. Nếu Tomcat chỉ bind vào `127.0.0.1`, client ở máy khác sẽ không kết nối trực tiếp được; đó có thể là chủ ý bảo mật khi Tomcat đứng sau reverse proxy.

### 6.3. Kiểm tra log

Tomcat dùng JULI để quản lý logging. Đích log phụ thuộc cấu hình trong `conf/logging.properties` của `CATALINA_BASE` và cấu hình ứng dụng. Với cấu hình mặc định thường gặp, có thể kiểm tra thư mục `logs` để tìm log của Catalina, Host hoặc access log nếu AccessLogValve được bật.

Trong chế độ `run`, stdout và stderr được giữ trên terminal, vì vậy không cần tìm `catalina.out` như điều kiện duy nhất để kết luận. `catalina.out` thường liên quan đến cách script chạy nền chuyển hướng output trên Unix; sự tồn tại và nội dung file phụ thuộc cách khởi chạy và cấu hình.

Để xác minh lần đầu, hãy đối chiếu timestamp giữa console và log file, tìm lỗi `SEVERE`, stack trace, lỗi deploy Context và thông báo khởi tạo Connector. Không chia sẻ log nguyên bản ra ngoài nếu chúng có thể chứa đường dẫn nội bộ, thông tin tài khoản, token hoặc dữ liệu request.

### 6.4. Kiểm tra ứng dụng và dependency

Một Tomcat process đang chạy không có nghĩa ứng dụng đã sẵn sàng. Với từng ứng dụng, kiểm tra:

- WAR hoặc thư mục ứng dụng có được phát hiện và deploy không?
- Context path có đúng với URL kiểm thử không?
- Servlet, listener, filter và framework có khởi tạo thành công không?
- DataSource/JNDI, database, cache và dịch vụ ngoài có kết nối được không?
- Endpoint health hoặc trang kiểm tra có trả kết quả mong đợi không?
- Log ứng dụng có exception lặp lại hoặc lỗi cấu hình không?

Nên có health endpoint thể hiện trạng thái ứng dụng và dependency cần thiết. Không nên dùng một trang tĩnh của Tomcat làm bằng chứng duy nhất cho sức khỏe của toàn bộ hệ thống.

## 7. Dừng foreground process có kiểm soát

Khi kiểm tra xong, quay lại terminal đang chạy Tomcat và gửi tổ hợp ngắt phù hợp với hệ điều hành:

- Linux/macOS: nhấn `Ctrl+C`.
- Windows terminal: nhấn `Ctrl+C`; nếu môi trường terminal xử lý tín hiệu khác nhau, quan sát prompt xác nhận và log shutdown.

Chờ Tomcat thực hiện shutdown hook, dừng các thành phần và giải phóng tài nguyên. Không đóng terminal hoặc dùng `kill -9`/End Task ngay khi chưa cần thiết, vì cách đó có thể bỏ qua quá trình dừng ứng dụng và đóng tài nguyên.

Sau khi process kết thúc, kiểm tra:

- Terminal đã trả prompt và tiến trình Java tương ứng đã dừng.
- Log có thông báo dừng Server, Service hoặc Context.
- Cổng Connector không còn ở trạng thái LISTEN do tiến trình Tomcat vừa chạy giữ.
- Không có tiến trình Java cũ còn sót do lần chạy trước.

Nếu `Ctrl+C` không dừng được process, tìm hiểu thread đang chặn shutdown, hook của ứng dụng hoặc terminal/supervisor đang giữ process. Chỉ dùng biện pháp kết thúc cưỡng bức theo quy trình xử lý sự cố khi đã đánh giá ảnh hưởng.

## 8. Những lỗi thường gặp trong lần khởi động đầu

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không tìm thấy Java hoặc không chạy được JVM | `JAVA_HOME` sai, Java không cài hoặc thiếu quyền thực thi | Kiểm tra `JAVA_HOME`, gọi trực tiếp `java -version`, kiểm tra JDK hỗ trợ |
| Tomcat báo phiên bản Java không được hỗ trợ | JDK cũ hoặc mới ngoài phạm vi hỗ trợ của nhánh Tomcat | Đối chiếu ma trận tương thích và chọn JDK phù hợp |
| `Address already in use` hoặc `BindException` | Cổng đã được tiến trình khác sử dụng | Xác định PID đang nghe cổng; đổi cổng hoặc xử lý dịch vụ xung đột có chủ đích |
| Không đọc được `server.xml` | XML sai cú pháp, cấu hình không hợp lệ hoặc `CATALINA_BASE` trỏ nhầm | Chạy `configtest`, kiểm tra đúng file `CATALINA_BASE/conf/server.xml` |
| Không ghi được log, temp hoặc work | User chạy Tomcat thiếu quyền ghi | Kiểm tra owner/ACL và cấp quyền tối thiểu cho user dịch vụ |
| Connector không khởi động | Port/address sai, protocol handler không hợp lệ hoặc cấu hình TLS sai | Tìm lỗi đầu tiên trong console và log Catalina; kiểm tra Connector tương ứng |
| HTTPS không bắt tay được | Keystore, private key, certificate chain, protocol hoặc cipher không phù hợp | Kiểm tra SSLHostConfig, đường dẫn và quyền đọc chứng thư, thời hạn certificate |
| Tomcat start nhưng ứng dụng không truy cập được | Context không deploy, sai context path, Host header hoặc ứng dụng lỗi | Kiểm tra log deploy, Host/Context và gọi đúng URL |
| HTTP trả 404 ở `/` | Không có ROOT application hoặc tài nguyên root không tồn tại | Thử context path của ứng dụng; kiểm tra trạng thái deploy |
| Ứng dụng start nhưng lỗi database | JNDI/DataSource sai, secret sai hoặc database không sẵn sàng | Kiểm tra cấu hình resource, kết nối mạng và log ứng dụng |

Khi có stack trace, đọc từ thông báo lỗi đầu tiên đến các dòng `Caused by` sâu nhất. Dòng cuối không phải lúc nào cũng là nguyên nhân gốc; lỗi có thể bắt đầu từ một file cấu hình hoặc dependency xuất hiện trước đó.

## 9. Ví dụ một lần kiểm chứng hoàn chỉnh

Giả sử Tomcat được giải nén ở `/opt/apache-tomcat`, ứng dụng `inventory.war` được triển khai với context path `/inventory`, và HTTP Connector dùng cổng `8080`.

Trình tự kiểm tra trên Linux có thể là:

```bash
# 1. Khai báo môi trường cho terminal hiện tại.
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE="$CATALINA_HOME"
export JAVA_HOME=/usr/lib/jvm/jdk-17

# 2. Kiểm tra Java và Tomcat.
"$JAVA_HOME/bin/java" -version
"$CATALINA_HOME/bin/catalina.sh" version

# 3. Kiểm tra cấu hình.
"$CATALINA_HOME/bin/catalina.sh" configtest

# 4. Chạy foreground.
"$CATALINA_HOME/bin/catalina.sh" run
```

Giữ terminal này mở. Khi Tomcat báo startup hoàn tất, mở terminal thứ hai:

```bash
# Kiểm tra cổng lắng nghe.
ss -ltnp | grep ':8080'

# Kiểm tra ứng dụng theo context path.
curl -i http://127.0.0.1:8080/inventory/
```

Nếu nhận được response theo hợp đồng của ứng dụng và log không có lỗi khởi tạo quan trọng, lần kiểm chứng cơ bản đạt yêu cầu. Quay lại terminal đầu, nhấn `Ctrl+C`, chờ shutdown hoàn tất rồi xác nhận cổng đã được giải phóng.

Ví dụ trên giả định JDK 17 tương thích với nhánh Tomcat đang dùng; hãy thay phiên bản và đường dẫn theo môi trường thực tế. Không dùng một con số JDK cố định cho mọi nhánh Tomcat.

## 10. Tiêu chí hoàn tất lần khởi động đầu

Không nên đánh dấu cài đặt thành công chỉ vì lệnh `run` không trả lỗi ngay lập tức. Một lần kiểm chứng cơ bản đạt yêu cầu khi có bằng chứng cho các điểm sau:

1. Script chọn đúng JDK và hiển thị phiên bản Tomcat mong muốn.
2. Cấu hình được đọc thành công; không có lỗi khiến Server không thể khởi tạo.
3. Các Connector cần dùng đã bind đúng địa chỉ và cổng.
4. Server phát thông báo startup hoàn tất.
5. HTTP/HTTPS smoke test đi đến đúng endpoint hoặc trả lỗi có thể giải thích được như 401/403/404 theo cấu hình ứng dụng.
6. Ứng dụng cần kiểm tra đã deploy và các dependency bắt buộc đã sẵn sàng.
7. Log được ghi vào đích dự kiến và không có lỗi khởi tạo chưa được xử lý.
8. Tomcat dừng graceful khi người vận hành gửi tín hiệu ngắt.

Ghi lại phiên bản Tomcat, JDK, `CATALINA_BASE`, cổng, kết quả smoke test và đường dẫn log cùng thời điểm kiểm tra. Thông tin này tạo baseline để so sánh khi triển khai WAR mới hoặc thay đổi cấu hình.

## 11. Chuyển từ kiểm chứng sang vận hành lâu dài

Sau khi lần chạy foreground đạt yêu cầu, tổ chức có thể chọn một cách quản lý process phù hợp:

- systemd hoặc service manager trên máy chủ Linux;
- Windows Service hoặc công cụ quản lý dịch vụ tương ứng trên Windows;
- container runtime hoặc Kubernetes khi Tomcat được đóng gói thành container image.

Trong các mô hình này, tiến trình Java thường vẫn chạy foreground bên trong supervisor/container; supervisor chịu trách nhiệm khởi động lại, gửi tín hiệu dừng, giới hạn tài nguyên và quản lý vòng đời. Hãy dùng cấu hình service riêng, user không đặc quyền, log tập trung, health check và chính sách restart rõ ràng. Tránh để nhiều supervisor cùng quản lý một instance Tomcat.

Không chuyển thẳng từ terminal thử nghiệm sang production chỉ bằng cách thêm `startup.sh` vào cron hoặc tạo một lệnh chạy nền không có giám sát. Cần chuẩn hóa biến môi trường, `CATALINA_BASE`, quyền truy cập, log rotation, TLS/secret, giới hạn heap và quy trình cập nhật trước khi vận hành lâu dài.

## 12. Checklist thực hành

Trước khi kết thúc bài thực hành, hãy tự xác nhận:

- [ ] Đã xác định đúng `CATALINA_HOME` và `CATALINA_BASE`.
- [ ] `JAVA_HOME` trỏ đến JDK được nhánh Tomcat hỗ trợ.
- [ ] Đã xem phiên bản Tomcat và JVM bằng lệnh `version`.
- [ ] Đã kiểm tra cấu hình bằng `configtest` nếu phiên bản hỗ trợ.
- [ ] Đã xác định các Connector và kiểm tra cổng có bị chiếm hay không.
- [ ] Đã chạy `catalina.sh run` hoặc `catalina.bat run` trong terminal.
- [ ] Đã quan sát quá trình khởi tạo Server, Service, Connector và ứng dụng.
- [ ] Đã xác nhận thông báo startup hoàn tất.
- [ ] Đã gọi đúng URL bằng `curl` hoặc công cụ HTTP tương đương.
- [ ] Đã đọc console/log và giải thích được mọi lỗi hoặc cảnh báo quan trọng.
- [ ] Đã dừng Tomcat bằng `Ctrl+C` và xác nhận process/cổng được giải phóng.

Chạy foreground tạo ra một lần kiểm chứng có thể quan sát và lặp lại. Khi hiểu được Java runtime, cấu hình, Connector, log và kết quả HTTP trong lần start đầu, người vận hành có nền tảng để chuyển sang triển khai WAR, cấu hình TLS, quản lý session và đưa Tomcat vào service manager hoặc container một cách có kiểm soát.
