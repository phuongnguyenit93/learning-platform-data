# CATALINA_HOME và CATALINA_BASE

Khi cài Apache Tomcat, hai đường dẫn CATALINA_HOME và CATALINA_BASE quyết định Tomcat lấy bộ chương trình ở đâu, đọc cấu hình của instance nào và ghi dữ liệu vận hành vào đâu. Hiểu đúng hai khái niệm này giúp cài đặt Tomcat có cấu trúc, chạy nhiều instance trên cùng một máy, tách cấu hình giữa các môi trường và nâng cấp phiên bản an toàn hơn.

Trong vận hành ứng dụng web Java, Tomcat không chỉ là một thư mục chứa file thực thi. Mỗi instance còn có cấu hình connector, Host và Context, ứng dụng WAR, log, file tạm, JSP đã biên dịch và các dữ liệu runtime khác. CATALINA_HOME và CATALINA_BASE phân chia hai nhóm trách nhiệm này.

## 1. Hai khái niệm và vai trò của chúng

### 1.1. CATALINA_HOME: bộ cài đặt Tomcat

CATALINA_HOME trỏ tới thư mục cài đặt Tomcat, nơi chứa các thành phần chương trình dùng để khởi chạy và thực thi container. Đây là nơi lưu các script, thư viện lõi và thành phần của bản phân phối Tomcat.

Ví dụ:

~~~text
/opt/apache-tomcat-11.0.x
~~~

Thư mục này thường chứa:

- bin: script khởi động, dừng, kiểm tra và công cụ của Tomcat.
- lib: thư viện lõi của Tomcat như bootstrap, Catalina, Coyote, Jasper và các thư viện nền tảng đi kèm.
- LICENSE, NOTICE, RELEASE-NOTES và tài liệu của bản phân phối.

Có thể xem CATALINA_HOME là phần chương trình của một phiên bản Tomcat. Trong một máy chủ production, đội vận hành thường quản lý thư mục này như một bản cài đặt có phiên bản rõ ràng và hạn chế quyền ghi của tài khoản chạy dịch vụ.

### 1.2. CATALINA_BASE: dữ liệu và cấu hình của một instance

CATALINA_BASE trỏ tới thư mục chứa cấu hình và dữ liệu runtime của một instance Tomcat cụ thể.

Ví dụ:

~~~text
/srv/tomcat/shop-instance
~~~

Thư mục này thường chứa:

- conf: cấu hình riêng của instance, đặc biệt là server.xml.
- logs: log của instance.
- webapps: các ứng dụng web được triển khai.
- work: dữ liệu làm việc được tạo trong quá trình chạy, chẳng hạn JSP đã biên dịch.
- temp: file tạm của JVM và ứng dụng.
- lib: thư viện bổ sung dùng chung trong phạm vi instance.
- bin: script hoặc cấu hình khởi chạy riêng của instance, nếu cần.

CATALINA_BASE giúp tách cấu hình và dữ liệu vận hành khỏi bộ cài đặt Tomcat. Nhờ vậy, một bộ chương trình Tomcat có thể được dùng để khởi chạy nhiều instance với cấu hình, cổng, ứng dụng và log riêng.

### 1.3. Quan hệ giữa hai đường dẫn

| Thuộc tính | CATALINA_HOME | CATALINA_BASE |
|---|---|---|
| Vai trò | Bộ chương trình Tomcat | Cấu hình và dữ liệu của instance |
| Mức chia sẻ | Có thể dùng chung cho nhiều instance cùng phiên bản | Mỗi instance nên có một base riêng |
| Nội dung tiêu biểu | bin, lib lõi | conf, logs, webapps, work, temp |
| Thay đổi thường gặp | Cài phiên bản Tomcat mới | Cấu hình cổng, triển khai WAR, log |
| Quyền truy cập | Chủ yếu đọc khi chạy | Đọc cấu hình, ghi vào các vùng runtime cần thiết |

Nếu không thiết lập CATALINA_BASE riêng, Tomcat mặc định dùng CATALINA_HOME làm CATALINA_BASE. Khi đó, một thư mục vừa đóng vai trò bộ cài đặt, vừa chứa cấu hình và dữ liệu của instance. Đây là cách triển khai đơn giản thường gặp trong môi trường phát triển hoặc cài đặt một instance độc lập.

Khi CATALINA_BASE được đặt khác CATALINA_HOME, Tomcat lấy chương trình từ HOME và lấy cấu hình/dữ liệu instance từ BASE. Không nên giả định rằng chỉnh sửa file trong HOME/conf sẽ ảnh hưởng tới instance đang chạy với BASE riêng; cấu hình hoạt động của instance nằm trong BASE/conf.

## 2. Cấu trúc thư mục khi HOME và BASE tách biệt

Một bản phân phối Tomcat mới giải nén thường có nhiều thư mục, bao gồm cả conf, logs, temp và webapps. Tuy nhiên, khi chạy với CATALINA_BASE riêng, Tomcat sử dụng các thư mục instance tương ứng dưới BASE.

Ví dụ bố cục:

~~~text
/opt/
└── apache-tomcat-11.0.x/       # CATALINA_HOME
    ├── bin/
    ├── lib/
    ├── conf/                   # Cấu hình mẫu ban đầu của bản phân phối
    ├── logs/
    ├── temp/
    ├── webapps/
    └── work/

/srv/tomcat/
└── shop-instance/              # CATALINA_BASE
    ├── bin/                    # Script tùy biến, nếu có
    ├── conf/                   # Cấu hình đang dùng của instance
    │   ├── Catalina/
    │   ├── catalina.properties
    │   ├── context.xml
    │   ├── logging.properties
    │   ├── server.xml
    │   ├── tomcat-users.xml
    │   └── web.xml
    ├── lib/                    # Thư viện bổ sung cho instance
    ├── logs/                   # Log của instance
    ├── temp/                   # File tạm
    ├── webapps/                # WAR và ứng dụng đã triển khai
    └── work/                   # Dữ liệu làm việc/JSP đã biên dịch
~~~

Các thư mục có ý nghĩa như sau:

| Thư mục | Chức năng | Nơi được dùng khi tách BASE |
|---|---|---|
| bin | Script chạy Tomcat và script tùy biến | HOME/bin; BASE/bin có thể chứa script riêng |
| lib | Thư viện lõi và thư viện bổ sung | HOME/lib cho thư viện của bản cài; BASE/lib cho thư viện riêng của instance |
| conf | Cấu hình container, Host, Context và logging | BASE/conf |
| logs | Catalina log, localhost log, access log và log liên quan | BASE/logs |
| temp | File tạm trong quá trình chạy | BASE/temp |
| webapps | Ứng dụng WAR và thư mục ứng dụng | BASE/webapps theo appBase mặc định |
| work | File được sinh ra khi chạy, như servlet biên dịch từ JSP | BASE/work |

Một số đường dẫn có thể được thay đổi bằng cấu hình Tomcat, chẳng hạn appBase của Host hoặc vị trí log. Bảng trên mô tả bố cục mặc định thường dùng, không phải giới hạn cứng cho mọi cấu hình.

### 2.1. Vì sao BASE cần thư mục conf riêng?

File server.xml định nghĩa các thành phần quan trọng như Server, Service, Connector, Engine và Host. Hai instance có thể cần cổng HTTP khác nhau, virtual host khác nhau hoặc cấu hình TLS khác nhau. Nếu cả hai cùng đọc một server.xml thì chúng không thể được cấu hình độc lập theo cách thông thường.

Các file khác trong conf cũng có vai trò riêng:

- catalina.properties: thuộc tính và cấu hình class loader của Tomcat.
- web.xml: cấu hình mặc định cho ứng dụng web trong container.
- context.xml: cấu hình Context mặc định.
- logging.properties: cấu hình logging của Tomcat JULI.
- tomcat-users.xml: người dùng và role cho các chức năng quản trị được cấu hình sử dụng file Realm này.
- Catalina/localhost: có thể chứa context descriptor riêng cho ứng dụng.

Khi tạo BASE mới, cần khởi tạo cấu hình của instance từ bộ cấu hình tương thích với phiên bản Tomcat. Không nên để hai instance cùng sửa một bộ file conf.

### 2.2. BASE/lib và HOME/lib

HOME/lib chứa các thư viện của bản phân phối Tomcat. BASE/lib có thể chứa thư viện bổ sung dùng chung cho các ứng dụng trong một instance theo cấu hình class loader.

Cần phân biệt ba vị trí thường gặp:

| Vị trí | Phạm vi sử dụng thường gặp |
|---|---|
| CATALINA_HOME/lib | Thư viện gắn với bộ cài đặt; có thể được nhiều instance dùng chung |
| CATALINA_BASE/lib | Thư viện bổ sung trong phạm vi instance |
| WEB-INF/lib | Thư viện riêng của một ứng dụng web |

Không nên đưa mọi dependency của ứng dụng vào HOME/lib. Làm như vậy có thể khiến các ứng dụng hoặc instance dùng chung một phiên bản thư viện ngoài dự kiến, gây xung đột classloader hoặc làm việc nâng cấp khó kiểm soát. Thư viện chỉ phục vụ một ứng dụng nên được đóng gói trong WEB-INF/lib theo đúng cách triển khai của ứng dụng.

## 3. Cài đặt một instance với HOME và BASE riêng

Giả sử cài Tomcat tại /opt/apache-tomcat-11.0.x và muốn chạy ứng dụng shop trong một instance riêng tại /srv/tomcat/shop-instance.

### 3.1. Chuẩn bị bộ cài đặt

Giải nén bản phân phối Tomcat vào thư mục có phiên bản rõ ràng:

~~~text
/opt/apache-tomcat-11.0.x
~~~

Thư mục này trở thành CATALINA_HOME. Nên giữ nguyên cấu trúc của bản phân phối và không trộn file của nhiều phiên bản Tomcat trong cùng một HOME.

### 3.2. Tạo thư mục BASE

Trên Linux, ví dụ các lệnh chuẩn bị có thể là:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat-11.0.x
export CATALINA_BASE=/srv/tomcat/shop-instance

sudo install -d -o tomcat -g tomcat "$CATALINA_BASE"
sudo cp -a "$CATALINA_HOME/conf" "$CATALINA_BASE/"
sudo install -d -o tomcat -g tomcat \
  "$CATALINA_BASE/bin" \
  "$CATALINA_BASE/lib" \
  "$CATALINA_BASE/logs" \
  "$CATALINA_BASE/temp" \
  "$CATALINA_BASE/webapps" \
  "$CATALINA_BASE/work"

sudo chown -R tomcat:tomcat "$CATALINA_BASE"
~~~

Các lệnh này minh họa bước khởi tạo một BASE mới. Chỉ sao chép conf khi BASE chưa có cấu hình cần giữ. Nếu BASE đã được sử dụng, hãy sao lưu và hợp nhất cấu hình có chủ đích, tránh ghi đè server.xml hoặc các file cấu hình đang chạy.

Tài khoản tomcat là tài khoản dịch vụ ví dụ. Hãy tạo tài khoản hệ điều hành phù hợp với chính sách của máy chủ và cấp quyền ghi cho các thư mục runtime cần thiết.

### 3.3. Đặt biến môi trường và chạy

Trong một shell Linux:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat-11.0.x
export CATALINA_BASE=/srv/tomcat/shop-instance

"$CATALINA_HOME/bin/catalina.sh" run
~~~

Lệnh run giữ tiến trình Tomcat ở foreground, hữu ích khi chạy dưới systemd hoặc trong môi trường container. Khi cần dùng script khởi động nền, có thể sử dụng lệnh start của catalina.sh; cần bảo đảm biến môi trường được đặt đúng trong môi trường chạy dịch vụ.

Trên Windows Command Prompt, ví dụ:

~~~bat
set "CATALINA_HOME=C:\apps\apache-tomcat-11.0.x"
set "CATALINA_BASE=D:\tomcat-instances\shop-instance"

"%CATALINA_HOME%\bin\catalina.bat" run
~~~

Các lệnh set ở trên chỉ đặt biến trong cửa sổ Command Prompt hiện tại và các tiến trình con được khởi chạy từ đó. Nếu chạy Tomcat như Windows Service, cần cấu hình service instance và đường dẫn HOME/BASE tương ứng bằng công cụ cài đặt dịch vụ của Tomcat.

### 3.4. Kiểm tra Tomcat đang dùng đúng HOME và BASE

Có thể dùng script version để kiểm tra phiên bản và các đường dẫn mà script nhận diện:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" version
~~~

Trong tiến trình Java, Tomcat cũng thiết lập các system property:

~~~java
String home = System.getProperty("catalina.home");
String base = System.getProperty("catalina.base");

System.out.println("CATALINA_HOME = " + home);
System.out.println("CATALINA_BASE = " + base);
~~~

Tên biến môi trường CATALINA_HOME và CATALINA_BASE được script dùng để thiết lập môi trường chạy. Trong JVM, có thể kiểm tra các thuộc tính catalina.home và catalina.base.

Nếu một instance bất ngờ đọc sai server.xml hoặc ghi log sang một thư mục khác, hãy kiểm tra hai giá trị này trước khi sửa cấu hình.

## 4. Chạy nhiều instance từ một CATALINA_HOME

Một ưu điểm quan trọng của việc tách HOME và BASE là có thể dùng cùng một bộ cài đặt Tomcat để chạy nhiều instance trên cùng máy chủ.

Ví dụ:

~~~text
/opt/apache-tomcat-11.0.x/          # Một CATALINA_HOME
/srv/tomcat/
├── shop-instance/                  # CATALINA_BASE thứ nhất
│   ├── conf/
│   ├── logs/
│   ├── temp/
│   ├── webapps/
│   └── work/
└── admin-instance/                 # CATALINA_BASE thứ hai
    ├── conf/
    ├── logs/
    ├── temp/
    ├── webapps/
    └── work/
~~~

Cả hai instance dùng cùng thư viện lõi trong HOME nhưng có cấu hình, ứng dụng và vùng ghi dữ liệu riêng.

### 4.1. Cấu hình cổng riêng cho từng instance

Mỗi instance thường cần một bộ cổng riêng. Ví dụ:

| Thành phần | shop-instance | admin-instance |
|---|---:|---:|
| Shutdown port | 8005 | 8105 |
| HTTP Connector | 8080 | 8180 |
| HTTPS Connector nếu bật | 8443 | 8543 |
| AJP Connector nếu được cấu hình | 8009 | 8109 |

Các giá trị trên chỉ là ví dụ. Hãy kiểm tra các cổng đang được sử dụng và cấu hình các connector thực tế trong từng BASE/conf/server.xml. AJP không cần bật nếu kiến trúc không sử dụng nó.

Không chỉ cổng HTTP mới cần tránh xung đột. Shutdown port, HTTPS, AJP, JMX hoặc cổng quản trị riêng nếu có cũng phải được xem xét. Nếu hai instance cố bind cùng một cổng, một tiến trình có thể không khởi động được và log thường xuất hiện lỗi bind/address already in use.

### 4.2. Khởi chạy từng instance

Mỗi instance cần một môi trường tiến trình riêng. Ví dụ chạy shop-instance:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat-11.0.x
export CATALINA_BASE=/srv/tomcat/shop-instance
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Và trong một service hoặc shell khác chạy admin-instance:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat-11.0.x
export CATALINA_BASE=/srv/tomcat/admin-instance
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Hai tiến trình phải nhận CATALINA_BASE khác nhau. Không khởi chạy hai tiến trình Tomcat đồng thời với cùng một BASE vì chúng sẽ cùng ghi log, work, temp, deployment state và có thể cùng bind các cổng đã cấu hình.

Trong production, nên tạo một service manager unit riêng cho mỗi instance. Mỗi unit đặt cùng CATALINA_HOME nhưng đặt CATALINA_BASE khác nhau. Ví dụ một systemd service tối giản:

~~~ini
[Unit]
Description=Tomcat Shop Instance
After=network.target

[Service]
Type=simple
User=tomcat
Group=tomcat
Environment=CATALINA_HOME=/opt/apache-tomcat-11.0.x
Environment=CATALINA_BASE=/srv/tomcat/shop-instance
WorkingDirectory=/srv/tomcat/shop-instance
ExecStart=/opt/apache-tomcat-11.0.x/bin/catalina.sh run
Restart=on-failure
SuccessExitStatus=143

[Install]
WantedBy=multi-user.target
~~~

Instance thứ hai có thể dùng cùng nội dung service nhưng thay tên unit, CATALINA_BASE, WorkingDirectory và mô tả. Cần điều chỉnh user/group, giới hạn tài nguyên, biến môi trường Java và chính sách restart theo hệ điều hành thực tế.

### 4.3. Vì sao phải tách logs, temp, work và webapps?

Nếu nhiều instance dùng chung một thư mục runtime, chúng có thể ghi đè hoặc đọc nhầm dữ liệu của nhau:

- logs: log bị trộn, khó xác định instance gây lỗi và khó áp dụng retention riêng.
- temp: file tạm có thể bị xóa hoặc thay đổi khi instance khác đang sử dụng.
- work: JSP đã biên dịch và dữ liệu làm việc có thể xung đột.
- webapps: các instance có thể triển khai phiên bản ứng dụng khác nhau; dùng chung thư mục triển khai làm mất tính độc lập.
- conf: cấu hình connector và Host không thể được điều chỉnh riêng.

Tách BASE giúp mỗi instance có vòng đời triển khai và vận hành độc lập hơn. Dữ liệu mà các ứng dụng cần chia sẻ nên được đặt trong database, object storage hoặc dịch vụ phù hợp, không nên dùng chung các thư mục nội bộ của Tomcat để trao đổi trạng thái.

## 5. Phạm vi của cấu hình và thư viện

### 5.1. Cấu hình server.xml thuộc BASE

Khi chạy với BASE riêng, file cấu hình đang dùng là:

~~~text
$CATALINA_BASE/conf/server.xml
~~~

Ví dụ, Connector HTTP có thể được cấu hình trong server.xml của từng instance:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

Instance thứ hai có thể dùng port 8180 trong server.xml riêng. Không chỉnh HOME/conf/server.xml với kỳ vọng thay đổi cả hai instance nếu mỗi instance đang dùng BASE riêng.

### 5.2. Thư viện dùng chung và thư viện riêng

Quyết định đặt thư viện ở HOME/lib, BASE/lib hay WEB-INF/lib ảnh hưởng đến phạm vi class loader và khả năng nâng cấp.

- Thư viện lõi Tomcat thuộc HOME/lib, được cung cấp bởi bản phân phối.
- Thư viện bổ sung thực sự dùng chung cho các ứng dụng của một instance có thể được đặt trong BASE/lib nếu cấu hình class loader cho phép.
- Thư viện riêng của ứng dụng thường nằm trong WEB-INF/lib của WAR.

Tránh thay thế thư viện lõi của Tomcat bằng cách chép JAR khác phiên bản vào HOME/lib. Cũng cần tránh đặt nhiều phiên bản cùng một thư viện ở nhiều cấp khác nhau mà không hiểu thứ tự class loader. Khi gặp lỗi NoSuchMethodError, ClassCastException hoặc LinkageError, hãy kiểm tra dependency tree và vị trí JAR được nạp.

### 5.3. JVM options và cấu hình khởi chạy

Mỗi instance có thể cần cấu hình JVM khác nhau, chẳng hạn heap, GC logging, system property hoặc biến môi trường. Có thể cấu hình qua service manager hoặc script setenv tương ứng với cách khởi chạy Tomcat.

Một số biến thường gặp:

- JAVA_HOME: vị trí JDK/JRE mà script sử dụng.
- JAVA_OPTS: tùy chọn JVM được dùng cho các lệnh chạy của script, bao gồm cả một số lệnh không khởi động server.
- CATALINA_OPTS: tùy chọn dành cho tiến trình Tomcat khi start/run.
- CATALINA_HOME và CATALINA_BASE: xác định bộ cài đặt và instance.

Ví dụ:

~~~bash
export CATALINA_OPTS="-Xms1g -Xmx2g"
~~~

Trong môi trường nhiều instance, không nên dùng một biến cấu hình toàn cục không phân biệt instance nếu mỗi tiến trình cần heap hoặc GC policy khác nhau. Hãy đặt biến trong service unit, environment file hoặc setenv của từng BASE theo quy trình quản trị.

## 6. Nâng cấp Tomcat khi tách HOME và BASE

Việc tách HOME khỏi BASE hỗ trợ nâng cấp có kiểm soát. Có thể cài phiên bản Tomcat mới vào một HOME mới trong khi giữ BASE hiện tại làm nguồn cấu hình và dữ liệu instance. Tuy nhiên, cấu hình và thư viện không mặc nhiên tương thích giữa mọi phiên bản.

Ví dụ bố cục theo phiên bản:

~~~text
/opt/
├── apache-tomcat-10.1.x/
└── apache-tomcat-11.0.x/

/srv/tomcat/
└── shop-instance/
    ├── conf/
    ├── logs/
    ├── webapps/
    ├── temp/
    └── work/
~~~

Quy trình nâng cấp nên thực hiện theo các bước:

1. **Ghi nhận phiên bản hiện tại.** Lưu lại phiên bản Tomcat, Java, CATALINA_HOME, CATALINA_BASE, các biến JVM và cấu hình service.
2. **Sao lưu BASE.** Sao lưu conf, ứng dụng, file cấu hình ngoài và dữ liệu cần thiết. Log có thể lưu theo chính sách retention riêng.
3. **Cài HOME mới.** Giải nén bản Tomcat mới vào một thư mục versioned riêng, không chép đè lên HOME đang chạy.
4. **Đối chiếu cấu hình.** So sánh bộ conf mới với conf hiện tại; kiểm tra thay đổi của server.xml, web.xml, context.xml, catalina.properties và logging.properties.
5. **Kiểm tra tương thích.** Xác minh Java version, Servlet/Jakarta namespace, thư viện ứng dụng, JDBC driver, TLS và connector.
6. **Thử nghiệm bằng BASE riêng.** Tạo bản sao BASE hoặc môi trường staging để kiểm thử với HOME mới. Đổi cổng và các endpoint phụ trợ để tránh xung đột.
7. **Chuyển đổi có kiểm soát.** Dừng instance cũ, áp dụng cấu hình đã kiểm thử, rồi khởi động bằng HOME mới và BASE đã chọn.
8. **Xác minh sau nâng cấp.** Kiểm tra startup log, deployment, health endpoint, truy cập ứng dụng, database, session, TLS và log.

Một BASE có thể được tái sử dụng cho phiên bản mới sau khi đã rà soát tương thích, nhưng không nên chạy hai phiên bản Tomcat đồng thời trên cùng BASE. Nếu cần thử nghiệm song song hoặc rollback nhanh, tạo BASE riêng cho instance thử nghiệm.

Thư mục work và temp thường chứa dữ liệu có thể tái tạo. Khi xử lý lỗi sau nâng cấp, có thể cân nhắc làm sạch các thư mục này trong lúc instance đã dừng theo quy trình vận hành. Không xóa tùy tiện khi JVM đang chạy và không xóa dữ liệu ứng dụng mà hệ thống xem là bền vững.

## 7. Quyền truy cập và an toàn vận hành

Tách HOME và BASE cũng giúp giới hạn quyền truy cập:

- Tài khoản chạy Tomcat thường chỉ cần quyền đọc HOME và quyền ghi vào các thư mục runtime cần thiết trong BASE.
- Không nên cho tài khoản ứng dụng hoặc tài khoản dịch vụ có quyền sửa thư viện lõi trong HOME.
- Giới hạn quyền ghi vào BASE/conf; chỉ quản trị viên hoặc pipeline triển khai có kiểm soát mới nên thay đổi cấu hình.
- Không đặt mật khẩu, private key hoặc secret trong repository hay thư mục webapps công khai.
- Bảo vệ các endpoint quản trị và không mở cổng quản trị ra mạng không cần thiết.
- Áp dụng log rotation và giới hạn dung lượng để logs không lấp đầy filesystem.
- Giám sát dung lượng của logs, temp, work và webapps; có cảnh báo trước khi phân vùng đầy.
- Tránh dùng chung một BASE cho hai tiến trình, kể cả khi hai tiến trình chạy dưới hai tài khoản khác nhau.

Nếu HOME được cập nhật bởi quy trình cài đặt, hãy đảm bảo instance không bị thay đổi thư viện trong lúc JVM đang chạy. Nên triển khai bản HOME mới theo thư mục riêng rồi chuyển instance sau khi kiểm thử.

## 8. Những lỗi thường gặp khi cấu hình HOME và BASE

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Tomcat chạy nhầm phiên bản | CATALINA_HOME trỏ tới thư mục cũ hoặc script từ HOME khác | Kiểm tra catalina.sh version và process command line |
| Đọc nhầm server.xml | CATALINA_BASE không được đặt hoặc trỏ sai | Kiểm tra catalina.base và BASE/conf/server.xml |
| Log xuất hiện ở thư mục không mong muốn | BASE chưa được đặt hoặc logging path được cấu hình riêng | Kiểm tra catalina.base và logging.properties |
| Không ghi được log/work/temp | Tài khoản chạy Tomcat thiếu quyền ghi | Kiểm tra owner, group và permission của BASE |
| Port bind failed | Hai instance dùng trùng cổng | Kiểm tra các Connector và port trong từng server.xml |
| Không tìm thấy ứng dụng | WAR được đặt ở BASE khác hoặc appBase đã đổi | Kiểm tra Host appBase và deployment log |
| Lỗi class hoặc thư viện | JAR đặt sai phạm vi hoặc xung đột phiên bản | Kiểm tra HOME/lib, BASE/lib, WEB-INF/lib và class loader |
| Không khởi động khi đổi HOME | Java không tương thích hoặc BASE/conf không tương thích | Đọc startup log, kiểm tra Java và so sánh cấu hình |
| Hai instance ảnh hưởng nhau | Dùng chung BASE hoặc thư mục runtime có thể ghi | Xác minh mỗi tiến trình có catalina.base riêng |

### 8.1. Kiểm tra thuộc tính trong JVM

Nếu có quyền truy cập tiến trình Java, có thể dùng jcmd để xem system properties:

~~~bash
jcmd <PID> VM.system_properties | grep -E 'catalina.home|catalina.base|java.home'
~~~

Trên Windows có thể dùng jcmd từ thư mục bin của JDK và lọc kết quả bằng findstr:

~~~bat
jcmd <PID> VM.system_properties | findstr "catalina.home catalina.base java.home"
~~~

Thay PID bằng process ID của instance cần kiểm tra. Khi máy chủ có nhiều Tomcat, phải xác định đúng PID trước khi đọc hoặc gửi tín hiệu tới tiến trình.

### 8.2. Kiểm tra cấu hình trước khi khởi động

Có thể dùng lệnh configtest của catalina.sh để kiểm tra cấu hình với môi trường HOME/BASE đã đặt:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat-11.0.x
export CATALINA_BASE=/srv/tomcat/shop-instance
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

Lệnh này hữu ích để phát hiện lỗi cú pháp hoặc cấu hình cơ bản trước khi khởi động. Nó không thay thế việc kiểm thử ứng dụng, kết nối database, TLS hay các dependency bên ngoài.

## 9. Checklist thiết kế bố cục instance

Trước khi đưa Tomcat vào vận hành, hãy xác nhận:

1. CATALINA_HOME trỏ tới đúng bản phân phối Tomcat có phiên bản rõ ràng.
2. CATALINA_BASE trỏ tới thư mục riêng của instance.
3. BASE/conf có đầy đủ cấu hình cần thiết và đã được kiểm tra.
4. BASE/logs, BASE/temp, BASE/webapps và BASE/work tồn tại với quyền truy cập phù hợp.
5. Không có tiến trình khác dùng cùng BASE.
6. Mỗi instance có cổng HTTP/HTTPS, shutdown và các cổng phụ trợ riêng.
7. Thư viện được đặt đúng phạm vi HOME/lib, BASE/lib hoặc WEB-INF/lib.
8. JVM options và environment variables được đặt riêng theo instance khi cần.
9. Service manager khởi chạy đúng catalina.sh hoặc catalina.bat từ HOME đã chọn.
10. Log rotation, backup cấu hình và giám sát dung lượng đã được thiết lập.
11. Quy trình nâng cấp có HOME versioned và có môi trường thử nghiệm.
12. Các giá trị catalina.home và catalina.base đã được xác minh từ tiến trình thực tế.

## 10. Kết luận

CATALINA_HOME là bộ cài đặt chương trình Tomcat; CATALINA_BASE là vùng cấu hình và dữ liệu của một instance. Khi không thiết lập BASE riêng, Tomcat sử dụng HOME làm BASE. Khi tách hai đường dẫn, một HOME có thể phục vụ nhiều instance, mỗi instance có server.xml, ứng dụng, log, temp và work riêng.

Thiết kế này giúp tách quyền quản trị, triển khai nhiều ứng dụng độc lập và nâng cấp Tomcat theo phiên bản. Để vận hành ổn định, hãy bảo đảm mỗi tiến trình có BASE riêng, các cổng không xung đột, thư viện được đặt đúng phạm vi, cấu hình tương thích với phiên bản và các thư mục runtime có quyền truy cập phù hợp.

## Tài liệu tham khảo

- [Apache Tomcat 11 – Introduction](https://tomcat.apache.org/tomcat-11.0-doc/introduction.html): giới thiệu cấu trúc và các thành phần của Tomcat.
- [Apache Tomcat 11 – RUNNING.txt](https://tomcat.apache.org/tomcat-11.0-doc/RUNNING.txt): hướng dẫn cài đặt, thiết lập CATALINA_HOME, CATALINA_BASE và khởi chạy Tomcat.
- [Apache Tomcat 11 – Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/): tham chiếu cấu hình Server, Service, Connector, Engine, Host và Context.
- [Apache Tomcat 11 – Class Loader HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html): giải thích phạm vi và thứ tự class loader cùng vị trí thư viện.

