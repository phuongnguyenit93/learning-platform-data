# Tách bộ cài dùng chung khỏi cấu hình từng instance

Apache Tomcat có thể chạy nhiều instance trên cùng một máy chủ. Mỗi instance là một tiến trình JVM độc lập, có cổng lắng nghe, cấu hình, ứng dụng, log và thư mục làm việc riêng. Các instance đó có thể dùng chung một bộ cài Tomcat thông qua hai khái niệm **CATALINA_HOME** và **CATALINA_BASE**.

CATALINA_HOME chứa binary và thư viện nền tảng của Tomcat. CATALINA_BASE chứa cấu hình và dữ liệu vận hành của một instance cụ thể. Tách hai thư mục này giúp triển khai nhiều ứng dụng hoặc nhiều môi trường trên cùng máy chủ, quản lý tài nguyên riêng, sao lưu cấu hình và nâng cấp có kế hoạch.

Bài học giải thích cách tổ chức hai lớp thư mục, cách khởi chạy từng instance, cách tránh xung đột cổng và dữ liệu, cùng quy trình vận hành và nâng cấp trong môi trường thực tế.

## 1. Vì sao cần tách bộ cài và instance?

Nếu chỉ chạy một Tomcat theo cách cài mặc định, CATALINA_HOME và CATALINA_BASE thường cùng trỏ đến một thư mục. Cách này đơn giản cho máy phát triển hoặc một ứng dụng nhỏ. Khi một máy chủ cần chạy nhiều Tomcat, việc để binary, cấu hình và dữ liệu của tất cả instance trong cùng một thư mục sẽ gây khó khăn:

- Các instance có thể ghi đè cấu hình hoặc dùng chung thư mục log, temp và work.
- Mỗi ứng dụng cần cổng, thread limit, heap, TLS và chính sách triển khai khác nhau.
- Khó khởi động, dừng, sao lưu hoặc khôi phục riêng một ứng dụng.
- Nâng cấp binary có thể ảnh hưởng đồng thời đến nhiều ứng dụng nếu không có kế hoạch.
- Khó phân quyền người vận hành theo từng instance.

Mô hình tách HOME và BASE giải quyết bài toán bằng cách dùng một bộ binary chung và nhiều thư mục instance riêng.

### 1.1. Phân biệt CATALINA_HOME và CATALINA_BASE

| Khái niệm | Ý nghĩa | Nội dung điển hình |
|---|---|---|
| **CATALINA_HOME** | Thư mục cài đặt bộ binary Tomcat | `bin/`, `lib/`, tài liệu và các thành phần phân phối |
| **CATALINA_BASE** | Thư mục dữ liệu và cấu hình của một instance | `conf/`, `logs/`, `temp/`, `webapps/`, `work/`, có thể có `lib/` và `bin/` riêng |

Có thể ghi nhớ:

- HOME trả lời câu hỏi: *đang dùng bộ chương trình Tomcat nào?*
- BASE trả lời câu hỏi: *instance này có cấu hình, ứng dụng và dữ liệu vận hành ở đâu?*

Khi không đặt CATALINA_BASE, các script Tomcat thường dùng CATALINA_HOME làm BASE mặc định. Vì vậy một bản cài đơn giản vẫn chạy được mà không cần tạo cấu trúc nhiều instance.

Khi cần nhiều instance, hãy đặt CATALINA_BASE khác nhau cho từng tiến trình và giữ CATALINA_HOME trỏ đến bộ cài dùng chung.

### 1.2. Một instance là một tiến trình độc lập

Mỗi instance Tomcat thường chạy trong một JVM riêng. Mỗi tiến trình có:

- Bộ nhớ heap và garbage collector riêng.
- Thread pool và các Connector riêng.
- Cây Server, Service, Engine, Host, Context và Wrapper riêng.
- Cấu hình, ứng dụng, session, log, temp và work riêng.
- Vòng đời khởi động, dừng và triển khai riêng.

Nhiều instance dùng chung binary trên đĩa không có nghĩa chúng dùng chung JVM hoặc session. Nếu muốn chia sẻ trạng thái giữa instance, phải thiết kế cơ chế riêng ở tầng ứng dụng hoặc hạ tầng.

~~~text
Máy chủ
│
├── CATALINA_HOME
│   ├── bin/       Script và công cụ Tomcat
│   └── lib/       Thư viện nền tảng
│
├── CATALINA_BASE/orders
│   ├── conf/      Cấu hình instance orders
│   ├── webapps/   Ứng dụng orders
│   ├── logs/      Log orders
│   ├── temp/      File tạm orders
│   └── work/      File sinh ra khi chạy orders
│
└── CATALINA_BASE/catalog
    ├── conf/      Cấu hình instance catalog
    ├── webapps/   Ứng dụng catalog
    ├── logs/      Log catalog
    ├── temp/      File tạm catalog
    └── work/      File sinh ra khi chạy catalog
~~~

Hai instance dùng chung CATALINA_HOME nhưng không dùng chung CATALINA_BASE.

## 2. Cấu trúc thư mục của hai lớp

### 2.1. Bộ cài dùng chung

Một bộ cài Tomcat giải nén có cấu trúc tiêu biểu:

~~~text
/opt/tomcat/apache-tomcat-10.1
├── bin/
│   ├── catalina.sh
│   ├── startup.sh
│   ├── shutdown.sh
│   ├── configtest.sh
│   └── version.sh
├── lib/
│   ├── catalina.jar
│   ├── servlet-api.jar
│   └── ...
├── LICENSE
├── NOTICE
└── RELEASE-NOTES
~~~

Thư mục `bin` chứa script khởi chạy, dừng, kiểm tra cấu hình và công cụ quản trị. `lib` chứa thư viện nền tảng của Tomcat. Đây là phần dùng chung giữa các instance cùng phiên bản cài đặt.

Không nên chỉnh sửa trực tiếp thư viện nền tảng trong HOME để phục vụ riêng một ứng dụng. Nếu một instance cần thư viện dùng chung trong phạm vi instance đó, hãy xem xét `CATALINA_BASE/lib` và cấu hình classloader phù hợp.

### 2.2. Thư mục riêng của mỗi instance

Ví dụ cấu trúc hai instance:

~~~text
/srv/tomcat/
├── instances/
│   ├── orders/
│   │   ├── bin/
│   │   │   └── setenv.sh
│   │   ├── conf/
│   │   │   ├── server.xml
│   │   │   ├── web.xml
│   │   │   ├── context.xml
│   │   │   ├── catalina.properties
│   │   │   ├── logging.properties
│   │   │   └── Catalina/
│   │   │       └── localhost/
│   │   │           └── orders.xml
│   │   ├── lib/
│   │   ├── logs/
│   │   ├── temp/
│   │   ├── webapps/
│   │   └── work/
│   │
│   └── catalog/
│       ├── bin/
│       │   └── setenv.sh
│       ├── conf/
│       │   ├── server.xml
│       │   ├── web.xml
│       │   ├── context.xml
│       │   ├── catalina.properties
│       │   └── logging.properties
│       ├── lib/
│       ├── logs/
│       ├── temp/
│       ├── webapps/
│       └── work/
~~~

Các thư mục `bin/` và `lib/` trong BASE có thể là tùy chọn, tùy cách tổ chức:

- `BASE/bin/setenv.sh` hoặc `setenv.bat` có thể chứa biến môi trường riêng cho instance, chẳng hạn heap và JVM option.
- `BASE/lib/` có thể chứa thư viện dùng chung trong phạm vi instance đó.
- Nếu không có `BASE/bin` hoặc `BASE/lib`, Tomcat sử dụng các thành phần tương ứng trong HOME theo cơ chế và cấu hình classloader của phiên bản đang chạy.

### 2.3. Vai trò các thư mục trong CATALINA_BASE

| Đường dẫn | Vai trò | Có cần tách giữa các instance? |
|---|---|---|
| `conf/` | `server.xml`, logging, Context descriptor và cấu hình container | Có |
| `webapps/` | appBase mặc định chứa WAR hoặc ứng dụng giải nén | Có |
| `logs/` | Catalina log, access log và log instance | Có |
| `temp/` | File tạm trong quá trình chạy | Có |
| `work/` | Nội dung được sinh ra, ví dụ class JSP đã biên dịch | Có |
| `lib/` | Thư viện bổ sung trong phạm vi instance | Tùy nhu cầu |
| `bin/` | Script hoặc `setenv` riêng | Tùy nhu cầu |

Việc tách `logs`, `temp` và `work` đặc biệt quan trọng. Nếu nhiều tiến trình cùng ghi vào một thư mục, có thể xảy ra trùng tên file, xóa nhầm file tạm, xung đột file sinh ra hoặc khó truy vết log.

## 3. Khai báo CATALINA_HOME và CATALINA_BASE

### 3.1. Trên Linux hoặc macOS

Giả sử bộ cài nằm ở `/opt/tomcat/apache-tomcat-10.1`, còn instance orders nằm ở `/srv/tomcat/instances/orders`.

Thiết lập môi trường trong một terminal:

~~~bash
export JAVA_HOME=/usr/lib/jvm/java-21
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1
export CATALINA_BASE=/srv/tomcat/instances/orders
export CATALINA_PID=/run/tomcat-orders.pid
~~~

Khởi chạy Tomcat ở foreground để quan sát log:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Muốn chạy instance catalog, đặt BASE và PID riêng:

~~~bash
export CATALINA_BASE=/srv/tomcat/instances/catalog
export CATALINA_PID=/run/tomcat-catalog.pid
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Mỗi terminal hoặc service cần có môi trường tương ứng. Không thay đổi CATALINA_BASE của một tiến trình đang chạy rồi kỳ vọng tiến trình đó tự chuyển sang instance khác; biến môi trường được đọc khi tiến trình khởi động.

Để chạy nền, có thể dùng script startup hoặc để systemd quản lý tiến trình. Trong môi trường production, cần chọn một cơ chế quản lý vòng đời thống nhất và theo dõi PID, exit status, log cùng health check.

### 3.2. Trên Windows PowerShell

Ví dụ bộ cài ở `C:\Tomcat\apache-tomcat-10.1` và BASE của instance orders ở `D:\Tomcat\instances\orders`:

~~~powershell
$env:JAVA_HOME = "C:\Java\jdk-21"
$env:CATALINA_HOME = "C:\Tomcat\apache-tomcat-10.1"
$env:CATALINA_BASE = "D:\Tomcat\instances\orders"

& "$env:CATALINA_HOME\bin\catalina.bat" run
~~~

Instance catalog dùng BASE riêng:

~~~powershell
$env:CATALINA_BASE = "D:\Tomcat\instances\catalog"
& "$env:CATALINA_HOME\bin\catalina.bat" run
~~~

Nếu chạy bằng Windows Service, mỗi service cần có cấu hình service name, JVM option, đường dẫn cấu hình và thư mục instance tương ứng. Cách đăng ký service phụ thuộc bộ cài và phiên bản Tomcat; cần xác minh service đang trỏ đến đúng HOME/BASE trước khi thay đổi hoặc nâng cấp.

### 3.3. CATALINA_BASE mặc định và lỗi thường gặp

Nếu CATALINA_BASE không được đặt, script thường dùng CATALINA_HOME. Đây là hành vi phù hợp cho một instance đơn giản.

Các lỗi phổ biến khi chuyển sang nhiều instance:

- Đặt CATALINA_BASE sai đường dẫn hoặc thư mục BASE chưa có `conf/server.xml`.
- Chạy hai instance với cùng CATALINA_BASE.
- Thiết lập biến ở terminal nhưng service chạy dưới một tài khoản hoặc môi trường khác.
- Cập nhật file `setenv` ở HOME trong khi instance đang ưu tiên file ở BASE.
- Chạy script từ một thư mục làm việc khác rồi dùng đường dẫn tương đối không đúng.
- Đặt CATALINA_PID dùng chung khiến thao tác dừng hoặc kiểm tra tiến trình nhầm instance.

Khi khởi động, hãy kiểm tra log và thông tin đường dẫn Tomcat ghi nhận để xác nhận đúng HOME và BASE.

## 4. Cấu hình riêng cho từng instance

Mỗi CATALINA_BASE có thư mục `conf` riêng. Vì vậy các instance có thể dùng cùng binary nhưng cấu hình khác nhau.

### 4.1. server.xml và các cổng

`conf/server.xml` mô tả cây Server, Service, Connector, Engine, Host và các cấu hình container của instance.

Ví dụ rút gọn cho instance orders:

~~~xml
<Server port="8105" shutdown="SHUTDOWN" address="127.0.0.1">
    <Service name="Catalina">
        <Connector
            port="8081"
            protocol="HTTP/1.1"
            connectionTimeout="20000"
            redirectPort="8444" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host
                name="localhost"
                appBase="webapps"
                unpackWARs="true"
                autoDeploy="true">
            </Host>
        </Engine>
    </Service>
</Server>
~~~

Ví dụ cho catalog có thể dùng các cổng khác:

~~~xml
<Server port="8205" shutdown="SHUTDOWN" address="127.0.0.1">
    <Service name="Catalina">
        <Connector
            port="8082"
            protocol="HTTP/1.1"
            connectionTimeout="20000"
            redirectPort="8445" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host
                name="localhost"
                appBase="webapps"
                unpackWARs="true"
                autoDeploy="true">
            </Host>
        </Engine>
    </Service>
</Server>
~~~

Các cổng trong ví dụ chỉ để minh họa:

- `Server port` là cổng nhận lệnh shutdown của instance.
- `Connector port` là cổng nhận kết nối HTTP.
- `redirectPort` là cổng HTTPS mà một số cấu hình bảo mật có thể dùng để chuyển hướng request.
- Nếu bật HTTPS Connector, AJP hoặc JMX remote, mỗi instance cũng cần cấu hình cổng phù hợp và tránh xung đột.

Có thể đặt `Server port="-1"` để tắt cổng shutdown khi kiến trúc quản lý dừng tiến trình bằng cơ chế hệ điều hành. Nếu giữ cổng shutdown, chỉ nên bind vào loopback hoặc mạng quản trị được kiểm soát; không công khai cổng này ra Internet.

### 4.2. appBase và Context descriptor

Mỗi Host có thể dùng `appBase` riêng. Nếu `appBase="webapps"`, đường dẫn thường được phân giải tương đối theo CATALINA_BASE. Vì vậy hai instance cùng có `webapps/` nhưng thực chất là hai thư mục khác nhau.

Context descriptor riêng thường được đặt dưới:

~~~text
CATALINA_BASE/conf/Catalina/localhost/
~~~

Ví dụ:

~~~text
orders/conf/Catalina/localhost/orders.xml
catalog/conf/Catalina/localhost/catalog.xml
~~~

Mỗi descriptor có thể cấu hình resource, docBase và các thuộc tính Context phù hợp. Không nên trỏ hai instance vào cùng một thư mục ứng dụng đang được triển khai nếu chưa thiết kế rõ quyền ghi, cơ chế deploy và trạng thái runtime.

### 4.3. Logging, temp và work

Cấu hình logging thường nằm ở `conf/logging.properties`; access log có thể được cấu hình bằng AccessLogValve trong cây container. Mỗi instance nên có file log và đường dẫn riêng để người vận hành phân biệt được:

- Startup và shutdown của instance nào.
- Request thuộc ứng dụng nào.
- Lỗi deploy của WAR nào.
- Log rotation và thời gian lưu giữ của instance nào.

Thư mục `temp` và `work` cũng cần riêng. `work` thường chứa nội dung sinh ra khi chạy như class JSP đã biên dịch. Không chia sẻ thư mục này giữa các BASE, và không xóa nội dung khi instance vẫn đang chạy nếu chưa hiểu tác động đến ứng dụng.

## 5. Tùy chỉnh JVM cho từng instance

Mỗi instance chạy trong một JVM riêng nên có thể đặt heap, garbage collector, system property và giới hạn tài nguyên khác nhau.

### 5.1. CATALINA_OPTS và JAVA_OPTS

Hai biến thường được dùng trong script Tomcat:

- `CATALINA_OPTS`: option dành cho JVM chạy Tomcat; thường dùng để đặt heap, GC và system property của server.
- `JAVA_OPTS`: option dùng cho các lệnh Java do script gọi, có thể ảnh hưởng cả lệnh quản trị hoặc lệnh kết thúc tiến trình tùy script.

Đối với cấu hình riêng của instance, nên đặt option trong `CATALINA_BASE/bin/setenv.sh` hoặc `setenv.bat` nếu dùng script chuẩn và phiên bản hỗ trợ. Mỗi instance có thể có một file riêng.

Ví dụ `setenv.sh` cho orders:

~~~bash
#!/bin/sh
CATALINA_OPTS="-Xms1g -Xmx2g -Dapp.instance=orders"
export CATALINA_OPTS
~~~

Ví dụ cho catalog:

~~~bash
#!/bin/sh
CATALINA_OPTS="-Xms512m -Xmx1g -Dapp.instance=catalog"
export CATALINA_OPTS
~~~

Các giá trị heap chỉ là ví dụ. Phải đo nhu cầu thực tế của ứng dụng, giới hạn RAM của máy chủ, số JVM đang chạy, native memory, thread stack và mức tải trước khi chọn thông số.

Không nên đặt một giá trị `-Xmx` lớn cho mọi instance mà không tính tổng bộ nhớ. Nếu hai JVM cùng có `-Xmx2g`, máy chủ cần thêm RAM cho metaspace, direct buffer, thread stack, OS cache và tiến trình khác.

### 5.2. Thư viện dùng chung và thư viện riêng

Tomcat có cơ chế classloader để nạp thư viện ở nhiều phạm vi. `CATALINA_HOME/lib` thường chứa thư viện nền tảng dùng chung; `CATALINA_BASE/lib` có thể chứa thư viện bổ sung cho một instance; `WEB-INF/lib` chứa thư viện riêng của một ứng dụng web.

| Vị trí | Phạm vi nhìn thấy | Trường hợp sử dụng |
|---|---|---|
| `CATALINA_HOME/lib` | Các instance dùng HOME đó, theo cấu hình loader | Thư viện nền tảng của Tomcat hoặc thư viện thực sự cần dùng chung |
| `CATALINA_BASE/lib` | Các ứng dụng trong instance tương ứng, theo cấu hình loader | Thư viện bổ sung dùng chung cho các ứng dụng trong một instance |
| `WEB-INF/lib` | Ứng dụng web chứa JAR | Dependency riêng của ứng dụng |

Không sao chép Servlet API hoặc thư viện nền tảng của Tomcat vào WAR như dependency runtime thông thường. Cần tránh đưa nhiều phiên bản của cùng một thư viện vào các cấp classloader khác nhau, vì có thể gây `ClassCastException`, `NoSuchMethodError` hoặc `LinkageError`.

## 6. Triển khai và vận hành nhiều instance

### 6.1. Mỗi instance có vòng đời riêng

Giả sử máy chủ có hai ứng dụng:

| Thuộc tính | orders | catalog |
|---|---|---|
| CATALINA_HOME | `/opt/tomcat/apache-tomcat-10.1` | `/opt/tomcat/apache-tomcat-10.1` |
| CATALINA_BASE | `/srv/tomcat/instances/orders` | `/srv/tomcat/instances/catalog` |
| HTTP port | 8081 | 8082 |
| Shutdown port | 8105 | 8205 |
| Log | BASE `orders/logs` | BASE `catalog/logs` |
| AppBase | BASE `orders/webapps` | BASE `catalog/webapps` |
| JVM heap minh họa | 1–2 GB | 512 MB–1 GB |

Có thể khởi động, dừng hoặc triển khai orders mà không thay đổi CATALINA_BASE của catalog. Tuy nhiên, nếu cả hai cùng dùng một HOME thì việc thay binary ở HOME ảnh hưởng đến lần khởi động tiếp theo của cả hai instance.

### 6.2. Đặt sau reverse proxy

Trong production, các instance có thể lắng nghe trên loopback hoặc một mạng nội bộ, còn reverse proxy nhận traffic bên ngoài:

~~~text
Client
  |
  v
Reverse proxy :443
  |
  +---- /orders/*  ----> 127.0.0.1:8081 (Tomcat orders)
  |
  +---- /catalog/* ----> 127.0.0.1:8082 (Tomcat catalog)
~~~

Cần xác định rõ proxy giữ nguyên hay loại bỏ prefix path, và ứng dụng nhận context path nào. Nếu TLS kết thúc tại proxy, cấu hình forwarded headers và trusted proxy phải phù hợp để ứng dụng nhận đúng scheme, host và địa chỉ client.

Không nên mở các Connector nội bộ hoặc cổng quản trị ra Internet chỉ vì reverse proxy cần truy cập. Chỉ cho phép luồng mạng cần thiết giữa proxy và backend.

### 6.3. Tài khoản và quyền truy cập

Có thể chạy các instance dưới cùng một tài khoản hệ điều hành hoặc tài khoản riêng tùy yêu cầu cô lập. Nếu dùng chung tài khoản, vẫn cần giới hạn quyền đọc/ghi theo thư mục và quy trình triển khai. Nếu dùng tài khoản riêng, bảo đảm mỗi tài khoản chỉ có quyền cần thiết với:

- CATALINA_HOME: quyền đọc và thực thi.
- CATALINA_BASE: quyền đọc cấu hình và quyền ghi vào logs, temp, work, cùng thư mục triển khai theo quy trình.
- File secret, keystore, truststore và credential: quyền đọc giới hạn.
- Thư mục backup: quyền truy cập theo vai trò vận hành.

Không chạy Tomcat bằng tài khoản quản trị hệ điều hành nếu ứng dụng không cần quyền đó. Tách quyền giúp giảm phạm vi ảnh hưởng khi một ứng dụng bị xâm nhập.

## 7. Quản lý nâng cấp khi nhiều instance dùng chung HOME

Tách HOME và BASE làm rõ phạm vi thay đổi:

- Thay `conf/server.xml` trong một BASE chỉ ảnh hưởng instance đó.
- Thay WAR trong `webapps` của một BASE chỉ ảnh hưởng ứng dụng trong BASE đó.
- Thay `setenv` trong BASE có thể thay đổi option JVM của instance tương ứng.
- Thay binary hoặc thư viện trong HOME có thể ảnh hưởng mọi instance dùng HOME đó sau khi restart.

### 7.1. Nâng cấp cùng một phiên bản Tomcat

Một quy trình nâng cấp nên gồm:

1. Ghi nhận phiên bản Tomcat, Java, CATALINA_HOME và CATALINA_BASE của từng instance.
2. Sao lưu cấu hình, Context descriptor, file môi trường và artifact ứng dụng.
3. Đọc release note và kiểm tra tương thích ứng dụng, Servlet/Jakarta API, Java và thư viện.
4. Chuẩn bị bộ HOME mới ở một thư mục riêng, không ghi đè bộ cài đang chạy.
5. Kiểm thử một instance đại diện với BASE thử nghiệm hoặc bản sao cấu hình đã được kiểm soát.
6. Chuyển từng instance sang HOME mới theo lịch, restart và xác minh health check.
7. Giữ bộ HOME cũ trong thời gian rollback đã định, cùng bản backup tương ứng.

### 7.2. Khi cần chạy nhiều phiên bản Tomcat

Nếu hai ứng dụng cần các phiên bản Tomcat khác nhau, hãy tạo hai CATALINA_HOME riêng:

~~~text
/opt/tomcat/
├── apache-tomcat-9.x/
└── apache-tomcat-10.1.x/

/srv/tomcat/instances/
├── legacy-app/
└── modern-app/
~~~

Ví dụ:

- `legacy-app` dùng HOME của Tomcat 9 và BASE riêng.
- `modern-app` dùng HOME của Tomcat 10.1 và BASE riêng.

Không nên cố dùng chung một HOME cho các instance yêu cầu binary hoặc API khác phiên bản. Cần kiểm tra namespace `javax.servlet` và `jakarta.servlet`, framework, dependency và cấu hình tương thích trước khi nâng cấp.

## 8. Quy trình khởi động, dừng và kiểm tra

### 8.1. Kiểm tra trước khi start

Với từng instance, xác nhận:

- CATALINA_HOME tồn tại và đúng phiên bản.
- CATALINA_BASE có cấu trúc `conf` hợp lệ.
- `server.xml` parse được và các cổng không bị tiến trình khác chiếm.
- Tài khoản chạy có quyền đọc cấu hình, ghi log/temp/work.
- JAVA_HOME trỏ đến JDK/JRE tương thích.
- JVM option và giới hạn bộ nhớ phù hợp.
- WAR và dependency đúng phiên bản.

Tomcat có script kiểm tra cấu hình như `configtest` trên các bản phân phối tiêu chuẩn. Ví dụ:

~~~bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1
export CATALINA_BASE=/srv/tomcat/instances/orders
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

Lệnh này giúp phát hiện một số lỗi cấu hình trước khi khởi động, nhưng không thay thế kiểm thử ứng dụng hoặc kiểm tra dependency bên ngoài.

### 8.2. Kiểm tra sau start

Sau khi khởi động:

1. Xác minh tiến trình JVM đúng instance và đúng BASE.
2. Đọc log startup để phát hiện lỗi Connector, Context hoặc servlet initialization.
3. Kiểm tra cổng lắng nghe.
4. Gọi health endpoint của ứng dụng.
5. Kiểm tra access log và application log.
6. Kiểm tra heap, thread, connection pool và CPU qua hệ thống monitoring.

Không kết luận instance khỏe chỉ dựa trên việc tiến trình JVM còn tồn tại. Ứng dụng có thể đã khởi động nhưng Context chưa deploy, servlet init thất bại hoặc database chưa sẵn sàng.

### 8.3. Dừng đúng instance

Khi dừng, phải xác định chính xác CATALINA_BASE và PID. Nếu dùng `catalina.sh stop`, hãy gọi với cùng HOME/BASE đã dùng khi start và PID file đúng instance. Nếu service manager quản lý tiến trình, hãy dùng đúng service name.

Không dùng chung PID file hoặc shutdown port cho nhiều instance. Nếu lệnh dừng không thành công, kiểm tra log và PID trước khi gửi tín hiệu cưỡng bức; kết thúc JVM đột ngột có thể làm mất dữ liệu đang ghi hoặc bỏ qua quy trình shutdown của ứng dụng.

## 9. Những lỗi thường gặp khi tách nhiều instance

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Instance thứ hai không start | Trùng HTTP/HTTPS/AJP/shutdown port | Kiểm tra `server.xml` và tiến trình đang listen |
| Cả hai ghi vào cùng log | Cùng CATALINA_BASE hoặc cấu hình logging trỏ cùng đường dẫn | Kiểm tra môi trường tiến trình và logging config |
| Instance chạy nhầm ứng dụng | CATALINA_BASE không được thiết lập trong service | Kiểm tra service environment và appBase |
| Dừng nhầm instance | PID file hoặc shutdown port dùng chung | Xác minh PID, BASE và service name |
| Thay cấu hình nhưng không có tác dụng | Sửa nhầm BASE hoặc service dùng đường dẫn khác | Đối chiếu command line, environment và log startup |
| Thiếu thư viện sau khi tách BASE | Thư viện trước đây nằm ở HOME hoặc BASE cũ | Kiểm tra `CATALINA_HOME/lib`, `CATALINA_BASE/lib`, `WEB-INF/lib` và classloader |
| Heap vượt giới hạn máy | Tổng `-Xmx` của nhiều JVM quá lớn | Đánh giá RAM, heap, metaspace, direct memory và thread stack |
| JSP hoặc file tạm lỗi | Nhiều instance dùng chung temp/work hoặc quyền ghi sai | Kiểm tra BASE, CATALINA_TMPDIR và quyền thư mục |
| Nâng cấp làm nhiều ứng dụng lỗi | Nhiều instance dùng chung HOME mới không tương thích | Kiểm tra release note, API, Java và kế hoạch rollback |

### 9.1. Checklist chẩn đoán nhanh

Khi một instance có vấn đề, đi theo thứ tự:

1. Xác định PID và command line của JVM.
2. Xác nhận CATALINA_HOME và CATALINA_BASE của tiến trình.
3. Xác nhận service manager đang truyền đúng biến môi trường.
4. Đọc log từ đúng BASE.
5. Kiểm tra port và quyền file.
6. Kiểm tra trạng thái deploy của Context và ứng dụng.
7. Kiểm tra JVM memory, thread và downstream.
8. So sánh cấu hình của instance lỗi với instance hoạt động tốt, chỉ thay đổi từng yếu tố đã xác định.

Đừng copy toàn bộ thư mục conf từ một instance khác để xử lý nhanh. Hai BASE có thể có cổng, Host, resource, credential và đường dẫn khác nhau.

## 10. Bài lab: chạy hai instance dùng chung một bộ cài

Mục tiêu là khởi chạy hai tiến trình Tomcat với cùng CATALINA_HOME nhưng có CATALINA_BASE riêng.

### Bước 1: Chuẩn bị thư mục

Tạo bộ cài dùng chung và hai thư mục instance:

~~~text
/opt/tomcat/apache-tomcat-10.1
/srv/tomcat/instances/orders
/srv/tomcat/instances/catalog
~~~

Có thể tạo hai BASE từ cấu trúc mẫu do bộ cài cung cấp, sau đó sao chép các thư mục cấu hình cần thiết vào từng BASE. Giữ `conf` riêng và tạo riêng `logs`, `temp`, `webapps`, `work`. Không dùng một thư mục BASE đồng thời cho hai tiến trình.

### Bước 2: Cấu hình cổng

Trong BASE orders, đặt HTTP port 8081 và shutdown port 8105. Trong BASE catalog, đặt HTTP port 8082 và shutdown port 8205. Nếu dùng HTTPS, AJP hoặc JMX remote, chọn cổng riêng tương ứng hoặc tắt dịch vụ không cần thiết.

### Bước 3: Kiểm tra cấu hình

Thiết lập HOME và BASE của orders rồi chạy configtest. Lặp lại với catalog. Xác minh log cấu hình không có lỗi và cổng không trùng.

### Bước 4: Khởi chạy hai instance

Mở hai terminal riêng. Ở terminal thứ nhất:

~~~bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1
export CATALINA_BASE=/srv/tomcat/instances/orders
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Ở terminal thứ hai:

~~~bash
export CATALINA_HOME=/opt/tomcat/apache-tomcat-10.1
export CATALINA_BASE=/srv/tomcat/instances/catalog
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Mỗi terminal giữ một tiến trình riêng. Không thay đổi biến môi trường trong terminal đang chạy để chuyển tiến trình đó sang BASE khác.

### Bước 5: Xác minh tính độc lập

- Truy cập `http://localhost:8081` và `http://localhost:8082`.
- Xác minh mỗi instance ghi log vào BASE tương ứng.
- Dừng orders và xác nhận catalog vẫn phục vụ request.
- Thay một cấu hình riêng trong BASE catalog, kiểm tra thay đổi không tác động BASE orders.
- Xác minh PID và cổng shutdown của hai instance không trùng.

### Bước 6: Thử một tình huống lỗi có kiểm soát

Trong môi trường lab, cố ý cấu hình trùng HTTP port rồi thử start instance thứ hai. Quan sát log bind error, xác định tiến trình đang chiếm cổng và sửa port trong đúng BASE. Sau đó khởi động lại và xác minh cả hai instance hoạt động.

Không thực hiện thử nghiệm gây xung đột cổng hoặc dừng tiến trình trên production.

## 11. Sao lưu và khôi phục theo từng instance

Tách BASE giúp backup có phạm vi rõ ràng. Với mỗi instance, cần xác định những gì cần sao lưu:

- `conf/`: cấu hình server, logging, Context descriptor và các thiết lập bảo mật.
- File `setenv` hoặc cấu hình service: JVM option, biến môi trường và tham số khởi động.
- WAR hoặc artifact phát hành: giữ đúng phiên bản ứng dụng đã triển khai.
- Keystore, truststore và secret: sao lưu theo chính sách bảo mật, mã hóa và kiểm soát quyền truy cập.
- Dữ liệu ngoài Tomcat: database, file upload, session store hoặc resource khác nếu ứng dụng có sử dụng.

`logs`, `temp` và `work` thường không cần đưa vào bản backup phục hồi cấu hình, nhưng log có thể cần lưu trữ riêng theo yêu cầu kiểm toán và điều tra. `work` là dữ liệu có thể sinh lại; không coi nó là nguồn duy nhất của ứng dụng.

Khi khôi phục:

1. Chuẩn bị đúng CATALINA_HOME và phiên bản Java tương thích.
2. Khôi phục CATALINA_BASE vào vị trí đúng.
3. Xác minh quyền sở hữu và quyền đọc/ghi.
4. Kiểm tra port không trùng với instance đang chạy.
5. Kiểm tra đường dẫn keystore, resource và secret.
6. Chạy configtest, khởi động, gọi health endpoint và kiểm tra log.

Không khôi phục đè lên BASE đang chạy mà chưa dừng tiến trình và có kế hoạch rollback.

## 12. Kết quả cần đạt sau bài học

Sau khi hoàn thành bài này, người học cần có thể:

- Giải thích được vai trò khác nhau của CATALINA_HOME và CATALINA_BASE.
- Tổ chức một bộ cài Tomcat dùng chung với nhiều BASE riêng.
- Khai báo biến môi trường và khởi chạy đúng instance trên Linux, macOS hoặc Windows.
- Tách cấu hình, ứng dụng, log, temp, work, thư viện và JVM option theo instance.
- Tránh xung đột port, PID, shutdown endpoint và quyền truy cập.
- Lập kế hoạch nâng cấp HOME, chạy nhiều phiên bản Tomcat và rollback.
- Sao lưu, khôi phục và chẩn đoán một instance mà không làm gián đoạn các instance khác ngoài phạm vi thay đổi.

Trong vận hành production, luôn ghi nhận quan hệ giữa bộ binary, phiên bản Java, CATALINA_HOME, từng CATALINA_BASE, service name, cổng và phiên bản artifact. Đây là bản đồ tối thiểu để biết một tiến trình đang chạy từ đâu, dùng cấu hình nào và cần thao tác ở phạm vi nào.

