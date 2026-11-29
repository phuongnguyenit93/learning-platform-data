# Chạy nhiều instance với cổng và thư mục độc lập

## 1. Khi nào cần chạy nhiều Tomcat instance?

Một máy chủ có thể chạy nhiều Tomcat instance khi cần tách các ứng dụng theo môi trường, nhóm dịch vụ, lịch bảo trì hoặc cấu hình tài nguyên. Ví dụ, cùng một máy Linux có thể chạy một instance cho ứng dụng bán hàng và một instance cho API nội bộ. Mỗi instance có cấu hình, cổng lắng nghe, log, thư mục triển khai và vòng đời tiến trình riêng.

Trong Tomcat, cần phân biệt hai cách tổ chức:

- **Nhiều Host trong một instance:** các virtual host và ứng dụng cùng chạy trong một JVM, dùng chung Connector và phần lớn tài nguyên tiến trình.
- **Nhiều instance:** mỗi instance là một tiến trình Tomcat/JVM riêng, có `CATALINA_BASE`, cấu hình và cổng riêng. Các instance có thể dùng chung bộ cài Tomcat thông qua `CATALINA_HOME`.

Nhiều instance giúp tách vòng đời khởi động, dừng, triển khai và giới hạn tài nguyên. Tuy nhiên, chúng vẫn chia sẻ CPU, RAM, ổ đĩa, kernel và card mạng của máy vật lý/ảo. Nếu một instance tiêu thụ quá nhiều CPU hoặc bộ nhớ, instance khác vẫn có thể bị ảnh hưởng. Tách `CATALINA_BASE` cũng không tự tạo ra ranh giới bảo mật như container hoặc máy ảo.

## 2. Phân biệt CATALINA_HOME và CATALINA_BASE

Tomcat hỗ trợ mô hình một bộ cài dùng cho nhiều instance thông qua hai biến môi trường:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| `CATALINA_HOME` | Thư mục cài đặt Tomcat, chứa script khởi động, thư viện và các file thực thi dùng chung. | `/opt/apache-tomcat` |
| `CATALINA_BASE` | Thư mục dữ liệu và cấu hình của một instance cụ thể. | `/srv/tomcat/instance-a` |

Nếu không đặt `CATALINA_BASE`, script Tomcat thường mặc định dùng `CATALINA_HOME` làm base. Khi chạy nhiều instance, phải đặt `CATALINA_BASE` riêng cho từng tiến trình. Không đặt tất cả instance dùng chung một base vì chúng sẽ tranh chấp file cấu hình, log, thư mục làm việc, PID và dữ liệu triển khai.

Một `CATALINA_HOME` có thể phục vụ nhiều `CATALINA_BASE` nếu các instance dùng cùng phiên bản Tomcat và cùng bộ thư viện cài đặt. Khi cần chạy các phiên bản Tomcat khác nhau, nên dùng `CATALINA_HOME` riêng cho từng phiên bản để tránh xung đột binary và thư viện dùng chung.

## 3. Cấu trúc thư mục của nhiều instance

Giả sử máy chủ cài Tomcat tại `/opt/apache-tomcat`, ta tạo hai instance:

```text
/opt/apache-tomcat/                 # CATALINA_HOME dùng chung
├── bin/
├── lib/
└── ...

/srv/tomcat/
├── instance-a/                     # CATALINA_BASE của instance A
│   ├── bin/                        # setenv.sh tùy chọn
│   ├── conf/                       # server.xml, web.xml, context...
│   ├── lib/                        # thư viện riêng của instance (nếu cần)
│   ├── logs/                       # log riêng
│   ├── temp/                       # file tạm và PID nếu cấu hình
│   ├── webapps/                    # WAR và ứng dụng triển khai
│   └── work/                       # dữ liệu làm việc/biên dịch JSP
└── instance-b/                     # CATALINA_BASE của instance B
    ├── bin/
    ├── conf/
    ├── lib/
    ├── logs/
    ├── temp/
    ├── webapps/
    └── work/
```

Các thư mục `conf`, `logs`, `temp`, `webapps` và `work` cần tách theo từng instance. `lib` trong `CATALINA_BASE` có thể được dùng cho thư viện bổ sung riêng; thư viện dùng chung nằm trong `CATALINA_HOME/lib`. Thư mục `bin` của base có thể chứa `setenv.sh` hoặc `setenv.bat` để đặt biến môi trường riêng cho instance. Không cần sao chép toàn bộ `CATALINA_HOME` vào từng base.

Việc tách thư mục giúp tránh ghi đè cấu hình và log giữa các tiến trình, đồng thời cho phép backup hoặc triển khai từng instance độc lập. Nó không có nghĩa tất cả file đều tự động được bảo vệ khỏi tài khoản khác: quyền truy cập hệ điều hành vẫn phải được cấu hình đúng.

## 4. Chuẩn bị CATALINA_BASE

Ví dụ tạo hai base trên Linux. Thực hiện bằng tài khoản quản trị phù hợp, sau đó cấp quyền cho tài khoản chạy Tomcat:

```bash
export CATALINA_HOME=/opt/apache-tomcat

for INSTANCE in instance-a instance-b; do
    BASE="/srv/tomcat/${INSTANCE}"
    install -d "${BASE}"
    cp -a "${CATALINA_HOME}/conf" "${BASE}/"
    install -d "${BASE}/bin" "${BASE}/lib" "${BASE}/logs" \
        "${BASE}/temp" "${BASE}/webapps" "${BASE}/work"
done

chown -R tomcat:tomcat /srv/tomcat/instance-a /srv/tomcat/instance-b
```

Lệnh `cp` giả định mỗi base chưa có thư mục `conf`. Nếu base đã được khởi tạo, không sao chép đè một cách mù quáng vì có thể làm mất cấu hình instance đang vận hành. Hãy backup và hợp nhất thay đổi có kiểm soát.

Sau khi sao chép, mỗi base có bản `conf/server.xml` riêng. Cấu hình trong `CATALINA_BASE/conf` được dùng cho instance đó. Hãy kiểm tra các đường dẫn tương đối trong cấu hình, chẳng hạn `appBase`, `keystoreFile`, `Valve` log và tài nguyên khác, vì chúng có thể được phân giải theo base hoặc theo quy tắc của thành phần tương ứng.

## 5. Phân bổ cổng riêng cho từng instance

Các instance chạy trên cùng một địa chỉ IP không thể cùng lắng nghe một cặp địa chỉ/cổng/giao thức giống nhau. Cần lập bảng cổng trước khi khởi động:

| Loại cổng | Instance A | Instance B | Mục đích |
|---|---:|---:|---|
| Shutdown | 8005 | 8006 | Nhận lệnh shutdown của Tomcat; nên chỉ bind loopback. |
| HTTP | 8080 | 8081 | Nhận request HTTP. |
| HTTPS (nếu bật) | 8443 | 8444 | Nhận request HTTPS trực tiếp tại Tomcat. |
| AJP (nếu bật) | 8009 | 8010 | Kết nối AJP từ reverse proxy được tin cậy. |
| JMX/RMI (nếu bật) | Cổng riêng | Cổng riêng | Quản trị/giám sát từ xa; cần cấu hình cả registry và server port nếu dùng RMI. |

Đây là bảng minh họa, không phải yêu cầu phải bật mọi giao thức. Nếu không sử dụng AJP, hãy bỏ hoặc vô hiệu hóa Connector AJP thay vì mở cổng không cần thiết. Nếu TLS được kết thúc ở reverse proxy và proxy kết nối backend bằng HTTP, instance có thể chỉ cần cổng HTTP nội bộ.

Các cổng `redirectPort` trong HTTP Connector cũng cần được điều chỉnh cho đúng instance. `redirectPort` chỉ chỉ ra cổng đích khi Tomcat cần chuyển hướng một request yêu cầu bảo mật; bản thân thuộc tính này **không tạo ra HTTPS Connector**. Nếu cần HTTPS trực tiếp, phải cấu hình Connector TLS tương ứng.

Xung đột cổng còn phụ thuộc địa chỉ bind. Hai tiến trình có thể dùng cùng số cổng trên hai địa chỉ IP cục bộ khác nhau nếu cấu hình bind và hệ điều hành cho phép, nhưng mô hình đơn giản và dễ vận hành nhất là cấp số cổng khác nhau cho các instance trên cùng IP. Cũng cần kiểm tra các tiến trình khác đang chiếm cổng trước khi triển khai.

## 6. Cấu hình server.xml cho từng instance

Trong `CATALINA_BASE` của mỗi instance, mở `conf/server.xml` và chỉnh cổng ở phần tử `Server` cùng các Connector. Ví dụ cho instance A:

```xml
<Server port="8005" address="127.0.0.1" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector
            port="8080"
            address="127.0.0.1"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            connectionTimeout="20000"
            redirectPort="8443" />

        <!-- Thêm HTTPS Connector ở đây nếu instance kết thúc TLS. -->
        <!-- Chỉ cấu hình AJP nếu có nhu cầu và giới hạn nguồn truy cập. -->

        <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost" appBase="webapps"
                  unpackWARs="true" autoDeploy="false" />
        </Engine>
    </Service>
</Server>
```

Instance B dùng cấu trúc tương tự nhưng phải có cổng shutdown `8006`, HTTP `8081` và `redirectPort="8444"` nếu HTTPS được cấu hình trên `8444`. Nếu có HTTPS Connector, cổng thực tế của Connector B cũng phải là `8444` và chứng thư/keystore phải được cấu hình theo chính sách của instance đó.

`address="127.0.0.1"` trong ví dụ giới hạn cổng shutdown và HTTP vào loopback. Cách này phù hợp khi reverse proxy chạy cùng máy. Nếu proxy ở máy khác, hãy bind HTTP Connector vào địa chỉ mạng riêng phù hợp và giới hạn firewall theo IP nguồn của proxy. Không bind backend ra mọi giao diện mạng nếu không cần.

Cổng shutdown của phần tử `Server` là cổng điều khiển, không phải cổng HTTP. Nó nhận chuỗi shutdown được cấu hình và có thể dừng instance. Mặc định Tomcat thường dùng loopback nếu không khai báo địa chỉ; nên giữ cổng này ngoài mạng công cộng và không xem chuỗi shutdown là cơ chế xác thực an toàn. Nếu đặt `port="-1"`, cổng shutdown TCP bị vô hiệu hóa; khi đó phải dừng tiến trình qua service manager hoặc cơ chế quản lý tiến trình phù hợp.

Nếu bật AJP, mỗi instance cần cổng riêng, chỉ cho phép proxy đáng tin cậy kết nối và cấu hình secret theo phiên bản Tomcat. Không mở AJP trực tiếp ra Internet. Với JMX/RMI từ xa, cần cấu hình cổng cố định, xác thực, mã hóa và firewall; tránh mở JMX không bảo vệ trên địa chỉ công khai.

## 7. Khởi động và dừng nhiều instance trên Linux

Mỗi lần gọi script cần truyền `CATALINA_HOME` chung và `CATALINA_BASE` riêng. Có thể chạy foreground để xem log trực tiếp khi kiểm tra:

```bash
export CATALINA_HOME=/opt/apache-tomcat

# Instance A
export CATALINA_BASE=/srv/tomcat/instance-a
export CATALINA_PID="${CATALINA_BASE}/temp/tomcat.pid"
export CATALINA_OPTS="-Xms512m -Xmx1024m"
"${CATALINA_HOME}/bin/catalina.sh" run
```

Mở terminal hoặc service riêng cho instance B:

```bash
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE=/srv/tomcat/instance-b
export CATALINA_PID="${CATALINA_BASE}/temp/tomcat.pid"
export CATALINA_OPTS="-Xms512m -Xmx1024m"
"${CATALINA_HOME}/bin/catalina.sh" run
```

Mỗi tiến trình nhận môi trường riêng khi khởi động. Không đổi `CATALINA_BASE` trong cùng một môi trường service đang quản lý nhiều tiến trình mà không bảo đảm từng tiến trình đã nhận đúng giá trị. Nếu chạy nền bằng `catalina.sh start`, hãy giữ `CATALINA_BASE` và `CATALINA_PID` tương ứng khi dừng bằng `catalina.sh stop`.

Trong production, nên quản lý mỗi instance bằng một service systemd riêng hoặc một template unit có tham số instance. Ví dụ template đơn giản `/etc/systemd/system/tomcat@.service`:

```ini
[Unit]
Description=Apache Tomcat instance %i
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
Environment=CATALINA_HOME=/opt/apache-tomcat
Environment=CATALINA_BASE=/srv/tomcat/%i
Environment=CATALINA_PID=/srv/tomcat/%i/temp/tomcat.pid
ExecStart=/opt/apache-tomcat/bin/catalina.sh run
ExecStop=/opt/apache-tomcat/bin/catalina.sh stop
SuccessExitStatus=143
Restart=on-failure
TimeoutStopSec=60
UMask=0027

[Install]
WantedBy=multi-user.target
```

Với cấu trúc thư mục đã chuẩn bị, có thể quản lý hai service độc lập:

```bash
systemctl daemon-reload
systemctl enable --now tomcat@instance-a
systemctl enable --now tomcat@instance-b

systemctl status tomcat@instance-a
systemctl status tomcat@instance-b
```

Khi cần dừng hoặc khởi động lại, thao tác đúng service instance tương ứng. Nếu yêu cầu cô lập quyền ở mức hệ điều hành, hãy tạo user/group riêng cho từng instance và điều chỉnh unit cùng quyền thư mục theo mô hình đó; ví dụ template ở trên dùng chung user `tomcat` để đơn giản hóa quản lý tiến trình.

## 8. Chạy nhiều instance trên Windows

Trên Windows, nguyên tắc vẫn giống Linux: mỗi tiến trình hoặc Windows service phải nhận `CATALINA_HOME` chung và `CATALINA_BASE` riêng. Có thể mở hai cửa sổ Command Prompt:

```bat
set "CATALINA_HOME=C:\apache-tomcat"
set "CATALINA_BASE=D:\tomcat\instance-a"
call "%CATALINA_HOME%\bin\catalina.bat" run
```

Trong cửa sổ thứ hai:

```bat
set "CATALINA_HOME=C:\apache-tomcat"
set "CATALINA_BASE=D:\tomcat\instance-b"
call "%CATALINA_HOME%\bin\catalina.bat" run
```

Hai base phải có `conf/server.xml` riêng và cổng khác nhau. Khi chạy dưới dạng Windows Service, mỗi instance cần một tên service duy nhất và cấu hình service wrapper (Procrun) trỏ đến đúng `CATALINA_HOME`, `CATALINA_BASE`, Java runtime và tham số JVM. Không cài hai service cùng tên hoặc để cả hai service trỏ đến cùng một base. Cú pháp cài đặt/cập nhật service phụ thuộc bản phân phối Tomcat và phiên bản Procrun đi kèm; hãy dùng `service.bat` và tài liệu đúng phiên bản thay vì sao chép tham số từ một máy chủ khác.

## 9. Cấu hình tài nguyên JVM riêng

Mỗi Tomcat instance là một JVM riêng, do đó có thể đặt heap và các tùy chọn JVM khác nhau. Ví dụ instance A có thể dùng `-Xms512m -Xmx1024m`, còn instance B có thể dùng `-Xms256m -Xmx768m`, tùy tải và dung lượng RAM thực tế.

Các tùy chọn thường được đặt qua `CATALINA_OPTS` hoặc file `setenv.sh`/`setenv.bat` riêng trong `CATALINA_BASE/bin`. `CATALINA_OPTS` dành cho JVM chạy Tomcat; `JAVA_OPTS` được script sử dụng rộng hơn, bao gồm cả một số lệnh quản trị. Cần tránh khai báo cùng một tùy chọn ở nhiều nơi dẫn đến giá trị bị ghi đè hoặc khó xác định.

Ví dụ `setenv.sh` trong base của instance A:

```bash
#!/bin/sh
CATALINA_OPTS="${CATALINA_OPTS} -Xms512m -Xmx1024m"
export CATALINA_OPTS
```

File tương ứng của instance B có thể đặt heap khác. Đảm bảo file có quyền thực thi nếu môi trường/script yêu cầu. Khi dùng systemd, có thể quản lý biến môi trường qua unit hoặc file environment riêng thay vì chỉnh script dùng chung trong `CATALINA_HOME/bin`.

Không cấp tổng `-Xmx` của các instance vượt quá khả năng RAM của máy. Cần dành bộ nhớ cho hệ điều hành, page cache, reverse proxy, agent giám sát và các tiến trình khác. Ngoài heap, mỗi JVM còn sử dụng metaspace, thread stack, direct buffer và bộ nhớ native. Theo dõi RSS và mức sử dụng bộ nhớ thực tế thay vì chỉ cộng `-Xmx`.

Các giới hạn khác cũng cần tính riêng: `maxThreads`, `maxConnections`, giới hạn file descriptor, số thread của ứng dụng, connection pool đến database và giới hạn I/O. Hai instance độc lập về cấu hình nhưng vẫn cạnh tranh tài nguyên vật lý.

## 10. Triển khai ứng dụng và dữ liệu riêng từng instance

Ứng dụng được đặt trong `webapps` hoặc `appBase` đã cấu hình của từng Host. Ví dụ:

```text
/srv/tomcat/instance-a/webapps/
├── ROOT.war
└── orders.war

/srv/tomcat/instance-b/webapps/
├── ROOT.war
└── reporting.war
```

`ROOT.war` của instance A và B là hai ứng dụng độc lập. Mỗi instance có `conf/server.xml`, Context descriptor, log, thư mục `work` và `temp` riêng. Nếu hai ứng dụng cần cùng một thư viện cấu hình, hãy quyết định rõ thư viện đó nằm trong `CATALINA_HOME/lib` dùng chung hay `CATALINA_BASE/lib` riêng cho từng instance.

Không đặt cùng một thư mục `appBase`, `work`, `temp` hoặc `logs` cho hai instance đang chạy. Dùng chung những thư mục này có thể gây xung đột khi giải nén WAR, biên dịch JSP, tạo file tạm, ghi log hoặc reload ứng dụng. Nếu dữ liệu nghiệp vụ cần được chia sẻ, hãy dùng cơ chế lưu trữ bên ngoài được thiết kế cho mục đích đó như database hoặc object storage; không chia sẻ thư mục nội bộ của Tomcat để thay thế cơ chế đồng bộ dữ liệu.

## 11. Kiểm tra instance sau khi khởi động

Sau khi khởi động, xác minh từng tiến trình đang dùng đúng base và lắng nghe đúng cổng. Trên Linux có thể kiểm tra service và socket:

```bash
systemctl status tomcat@instance-a
systemctl status tomcat@instance-b

ss -ltnp | grep -E ':(8080|8081|8443|8444|8005|8006)\b'
```

Kiểm tra log riêng:

```bash
tail -n 100 /srv/tomcat/instance-a/logs/catalina.out
tail -n 100 /srv/tomcat/instance-b/logs/catalina.out
```

Thử request đến từng cổng backend:

```bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8081/
```

Nếu ứng dụng định tuyến theo Host header, thử gửi tên miền dự kiến:

```bash
curl -i -H "Host: shop.example.com" http://127.0.0.1:8080/
curl -i -H "Host: api.example.com" http://127.0.0.1:8081/
```

Trên Windows, dùng `Get-NetTCPConnection -State Listen` hoặc `netstat -ano` để kiểm tra cổng và PID; đối chiếu PID với tiến trình Java/service tương ứng. Có thể kiểm tra log trong thư mục `logs` của từng base.

Khi kiểm tra, đừng chỉ dựa vào việc cổng mở. Hãy xác nhận response đến từ đúng instance và đúng ứng dụng, log được ghi vào đúng base, service có thể dừng/khởi động độc lập và không làm ảnh hưởng instance còn lại.

## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Instance thứ hai không khởi động, báo address already in use | Trùng cổng HTTP, HTTPS, shutdown, AJP hoặc JMX. | Đối chiếu tất cả cổng trong `server.xml`, kiểm tra PID đang listen và cấp cổng riêng. |
| Instance dùng nhầm cấu hình hoặc ghi log vào thư mục khác | `CATALINA_BASE` không được truyền hoặc bị đặt sai trong service. | Kiểm tra môi trường của đúng tiến trình/service và đường dẫn `conf`, `logs`, `temp`, `work`. |
| Một instance dừng làm instance khác bị ảnh hưởng | Hai service dùng chung `CATALINA_BASE`, PID file hoặc script điều khiển không đúng base. | Tách base, PID và service name; kiểm tra lệnh stop đang trỏ đến đúng instance. |
| Ứng dụng xuất hiện ở cả hai instance | WAR được copy vào cả hai appBase hoặc proxy định tuyến đến nhầm backend. | Kiểm tra appBase, artifact và upstream của proxy. |
| Không ghi được log hoặc giải nén WAR | Quyền sở hữu/quyền ghi thư mục base không phù hợp. | Cấp quyền tối thiểu cho user chạy đúng instance; kiểm tra disk space và mount. |
| Một instance thường xuyên OOM hoặc máy bị thiếu RAM | Tổng heap và bộ nhớ native vượt ngân sách máy. | Giảm heap, giới hạn thread/pool, kiểm tra heap dump và RSS; cân nhắc tách máy. |
| Dừng service nhưng Java process vẫn còn | Shutdown port sai/vô hiệu hóa, lệnh stop dùng nhầm base hoặc ứng dụng không dừng đúng hạn. | Kiểm tra `Server port`, `CATALINA_BASE`, log shutdown và chính sách timeout của service manager. |
| Request qua proxy đến nhầm instance | Upstream, port hoặc Host header cấu hình sai. | Kiểm tra proxy access log, backend port, Host header và thử request trực tiếp từng cổng. |

Khi gặp lỗi cổng, hãy kiểm tra toàn bộ cổng quản trị và giao thức tùy chọn, không chỉ HTTP. Khi gặp lỗi base, kiểm tra biến môi trường của chính tiến trình đang chạy; giá trị trong terminal hiện tại không chứng minh service đã nhận cùng giá trị.

## 13. Nguyên tắc bảo mật và vận hành

- Chạy mỗi instance bằng tài khoản hệ điều hành có quyền tối thiểu; cân nhắc user riêng khi cần cô lập quyền truy cập file.
- Chỉ cấp quyền đọc/ghi cần thiết cho đúng `CATALINA_BASE`; không cho ứng dụng quyền sửa binary dùng chung trong `CATALINA_HOME`.
- Bind cổng backend vào loopback hoặc interface riêng; firewall chỉ cho phép nguồn cần thiết truy cập.
- Giữ shutdown port ở loopback hoặc vô hiệu hóa khi dùng cơ chế quản lý tiến trình khác; không công khai cổng điều khiển.
- Không bật AJP/JMX nếu không cần; nếu bật, giới hạn nguồn truy cập và cấu hình bảo vệ theo phiên bản.
- Đặt heap, thread và connection pool cho từng instance theo ngân sách tổng của máy.
- Backup riêng `conf`, artifact triển khai và dữ liệu cần thiết của từng base; không coi log hoặc thư mục `work` là bản backup ứng dụng.
- Theo dõi log, dung lượng đĩa, số kết nối, thread bận, heap, GC và trạng thái service cho từng instance.
- Khi nâng cấp `CATALINA_HOME` dùng chung, lập kế hoạch kiểm tra và restart tất cả instance phụ thuộc; thử nghiệm tương thích trước khi triển khai production.
- Nếu cần nâng cấp từng instance độc lập hoặc chạy phiên bản Tomcat khác nhau, dùng `CATALINA_HOME` riêng cho từng nhóm phiên bản.

## 14. Checklist tạo instance mới

1. Chọn `CATALINA_HOME` và xác nhận phiên bản Tomcat/Java phù hợp.
2. Tạo một `CATALINA_BASE` tuyệt đối, riêng cho instance mới.
3. Khởi tạo `conf` từ bộ cài tương ứng và tạo `logs`, `temp`, `webapps`, `work`, `lib`, `bin` khi cần.
4. Cấp quyền thư mục cho user chạy instance.
5. Đặt cổng shutdown, HTTP, HTTPS, AJP và JMX riêng; tắt giao thức không sử dụng.
6. Kiểm tra `redirectPort`, bind address, keystore và đường dẫn tương đối trong cấu hình.
7. Cấu hình heap, JVM options, PID và service name riêng.
8. Đặt WAR/Context descriptor vào đúng appBase và xác nhận context path.
9. Khởi động instance, kiểm tra socket, log và request đến đúng ứng dụng.
10. Thử dừng/khởi động lại instance mới và xác nhận các instance khác vẫn hoạt động.

Mô hình nhiều instance giúp một máy chủ chạy nhiều tiến trình Tomcat với cấu hình và vòng đời độc lập. Để vận hành ổn định, mỗi tiến trình cần `CATALINA_BASE`, bộ cổng, PID, service, thư mục ứng dụng và ngân sách tài nguyên riêng; `CATALINA_HOME` chỉ nên được chia sẻ khi các instance thực sự dùng chung phiên bản Tomcat.
