# META-INF/context.xml và Context descriptor bên ngoài WAR

Tomcat dùng Context descriptor để cấu hình một web application ở cấp container. Descriptor này thường là một file XML có phần tử gốc Context, chứa các thiết lập riêng của Tomcat như JNDI Resource, session manager, Valve, resource link hoặc các thuộc tính điều khiển cách ứng dụng được nạp và vận hành. Có thể đóng gói descriptor bên trong ứng dụng tại META-INF/context.xml, hoặc để quản trị viên quản lý thành một file XML bên ngoài WAR trong thư mục cấu hình của virtual host.

Hai vị trí này giải quyết hai nhu cầu khác nhau. Descriptor bên trong ứng dụng đi cùng artifact và thuận tiện khi ứng dụng cần mang theo cấu hình Tomcat của chính nó. Descriptor bên ngoài cho phép đội vận hành kiểm soát cấu hình theo môi trường, giữ các thông tin hạ tầng ngoài WAR và quản lý quyền thay đổi độc lập với mã nguồn ứng dụng. Hiểu rõ cách Tomcat tìm và ưu tiên descriptor giúp tránh cấu hình bị bỏ qua, ứng dụng deploy sai context path hoặc một WAR vô tình tác động đến cấu hình container.

Trong module RUNTIME_SERVLET_CONTAINER_TOMCAT, nội dung này kết nối với các chủ đề triển khai WAR, classloader, JNDI, session, connector, TLS, logging và vận hành production. Bài viết tập trung vào cách chọn vị trí descriptor, quy tắc đặt tên, thứ tự ưu tiên, kiểm soát triển khai và cách chẩn đoán khi cấu hình không được áp dụng.

## 1. Context descriptor là gì?

Trong Catalina, Context đại diện cho một web application được chạy bên trong một Host. Khi nhận request, Tomcat chọn Context theo context path, sau đó mới chọn servlet theo mapping trong ứng dụng. Context descriptor là file cấu hình dành cho Context đó.

Không nên nhầm ba loại cấu hình sau:

| File hoặc thành phần | Phạm vi và mục đích |
|---|---|
| META-INF/context.xml | Cấu hình riêng của Tomcat được đóng gói cùng một web application |
| Context descriptor bên ngoài WAR, ví dụ inventory.xml | Cấu hình Tomcat do quản trị viên đặt trong thư mục cấu hình của Engine/Host |
| WEB-INF/web.xml | Deployment descriptor theo Servlet specification, khai báo servlet, filter, listener, security constraint và các thành phần web của ứng dụng |

META-INF/context.xml không thay thế WEB-INF/web.xml. Hai file có vai trò khác nhau và có thể cùng tồn tại trong một WAR. Một ứng dụng có thể dùng web.xml hoặc annotation để khai báo servlet/filter, đồng thời dùng Context descriptor để khai báo DataSource JNDI hoặc cấu hình container-specific.

Một Context descriptor thông thường có đúng một phần tử Context ở cấp gốc:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <!-- Tomcat-specific configuration for this web application -->
</Context>
~~~

Các phần tử con và thuộc tính cụ thể phụ thuộc phiên bản Tomcat. Không đặt nhiều phần tử Context ngang hàng trong cùng một descriptor.

## 2. META-INF/context.xml bên trong ứng dụng

Với ứng dụng được đóng gói thành WAR, descriptor nằm tại đường dẫn:

~~~text
inventory.war
└── META-INF/
    └── context.xml
~~~

Nếu ứng dụng được triển khai dưới dạng thư mục đã giải nén, vị trí tương ứng là:

~~~text
webapps/
└── inventory/
    └── META-INF/
        └── context.xml
~~~

Tomcat có thể đọc descriptor này trong quá trình triển khai nếu Host cho phép xử lý Context XML được đóng gói trong ứng dụng. Thiết lập Host deployXML điều khiển hành vi đó. Khi được chấp nhận, nội dung descriptor được dùng để cấu hình Context của ứng dụng tương ứng.

Ví dụ một META-INF/context.xml khai báo DataSource:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resource
        name="jdbc/InventoryDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/inventory"
        username="REPLACE_WITH_EXTERNALIZED_USERNAME"
        password="REPLACE_WITH_EXTERNALIZED_SECRET"
        maxActive="30"
        maxIdle="10"
        maxWait="10000" />
</Context>
~~~

Ví dụ chỉ minh họa cấu trúc Resource với Tomcat JDBC pool. Driver JDBC và thư viện pool phải sẵn có theo đúng classloader mà cấu hình yêu cầu. Trong môi trường thật, không đưa mật khẩu cơ sở dữ liệu vào WAR, Git hoặc artifact dùng chung giữa các môi trường. Hãy cấp secret qua cơ chế quản lý cấu hình an toàn phù hợp với cách triển khai và property source đang sử dụng.

### Khi nào nên dùng descriptor đóng gói?

Vị trí META-INF/context.xml hữu ích khi:

- Ứng dụng cần một số thiết lập Tomcat-specific đi kèm với artifact.
- Nhóm phát triển chịu trách nhiệm cả ứng dụng và cấu hình Context.
- Cấu hình có thể dùng giống nhau ở các môi trường và không chứa secret hoặc đường dẫn phụ thuộc môi trường.
- Quy trình build/release cần một WAR tự mô tả những yêu cầu container của ứng dụng.

Điểm cần cân nhắc là người có quyền triển khai WAR cũng có thể tác động đến những thiết lập mà Tomcat cho phép trong Context descriptor. Trong môi trường hosting nhiều tenant hoặc nơi artifact đến từ nhóm không hoàn toàn tin cậy, quyền này cần được kiểm soát chặt.

## 3. Context descriptor bên ngoài WAR

Quản trị viên có thể đặt một file XML riêng cho từng ứng dụng trong XML base của Host. Với cấu hình mặc định, đường dẫn là:

~~~text
$CATALINA_BASE/conf/[engine_name]/[host_name]/
~~~

Trong cài đặt mặc định thường gặp, Engine tên Catalina và Host tên localhost, vì vậy thư mục tương ứng là:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/
~~~

Ví dụ descriptor cho ứng dụng inventory:

~~~text
$CATALINA_BASE/
└── conf/
    └── Catalina/
        └── localhost/
            └── inventory.xml
~~~

Nội dung file inventory.xml:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resource
        name="jdbc/InventoryDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/inventory"
        username="REPLACE_WITH_EXTERNALIZED_USERNAME"
        password="REPLACE_WITH_EXTERNALIZED_SECRET"
        maxActive="30"
        maxIdle="10"
        maxWait="10000" />
</Context>
~~~

Nếu Host có appBase là webapps và WAR được đặt tại webapps/inventory.war, tên inventory.xml ánh xạ đến context path /inventory. Descriptor bên ngoài được Tomcat ưu tiên hơn META-INF/context.xml bên trong WAR. Đây là lựa chọn phù hợp khi quản trị viên muốn kiểm soát DataSource, đường dẫn tài nguyên, session manager hoặc các thiết lập container theo môi trường mà không phải build lại WAR.

Đường dẫn XML base có thể được thay đổi bằng cấu hình xmlBase của Host. Vì vậy, khi không tìm thấy descriptor, cần xác minh tên Engine, tên Host và xmlBase thực tế trong server.xml thay vì mặc định mọi instance đều dùng Catalina/localhost.

## 4. Quy tắc tên file và context path

Với cơ chế deploy tự động, Tomcat suy ra context path và context version từ tên file XML, WAR hoặc thư mục ứng dụng. Vì vậy, tên file descriptor bên ngoài là một phần của cấu hình định tuyến.

| Context path | Tên file descriptor |
|---|---|
| /inventory | inventory.xml |
| /admin/api | admin#api.xml |
| Ứng dụng mặc định tại root | ROOT.xml |
| /inventory với version 42 | inventory##42.xml |

Quy tắc chung:

- Context path rỗng (ứng dụng root) dùng tên ROOT viết hoa.
- Context path bắt đầu bằng dấu /; khi tạo tên file, bỏ dấu / đầu tiên.
- Các dấu / còn lại trong context path được thay bằng dấu #.
- Nếu dùng parallel deployment, phần version được nối bằng hai dấu # rồi đến version identifier.

Ví dụ /admin/api được biểu diễn bằng admin#api.xml. Đây là quy tắc đặt tên file; không cần và không nên thêm thuộc tính path vào một Context descriptor nằm trong META-INF hoặc trong XML base. Tomcat suy ra path từ tên file. Thuộc tính path chỉ dành cho một số trường hợp khai báo Context tĩnh trong server.xml theo điều kiện của Tomcat.

Ví dụ, file:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/admin#api.xml
~~~

sẽ xác định ứng dụng có context path /admin/api. Nếu file được đặt sai thư mục, sai tên Host hoặc dùng sai ký tự phân tách, Tomcat có thể không triển khai ứng dụng theo đường dẫn mong muốn.

## 5. Thứ tự ưu tiên khi cả hai descriptor cùng tồn tại

Một ứng dụng có thể chứa META-INF/context.xml trong WAR và đồng thời có descriptor bên ngoài trong XML base. Khi có file bên ngoài tương ứng, Tomcat dùng descriptor bên ngoài; file này luôn có quyền ưu tiên so với Context descriptor được đóng gói trong ứng dụng.

Ví dụ:

~~~text
CATALINA_BASE/
├── conf/Catalina/localhost/inventory.xml
└── webapps/inventory.war
    └── META-INF/context.xml
~~~

Trong trường hợp này, inventory.xml là cấu hình Context được dùng. Nếu nhóm phát triển thay đổi META-INF/context.xml rồi build WAR mới nhưng descriptor bên ngoài vẫn tồn tại, thay đổi đó có thể không có hiệu lực. Khi đó phải kiểm tra và cập nhật đúng file inventory.xml.

Ngoài descriptor riêng cho từng ứng dụng, Tomcat còn hỗ trợ Context mặc định:

| Vị trí | Phạm vi |
|---|---|
| $CATALINA_BASE/conf/context.xml | Áp dụng làm cấu hình mặc định cho tất cả web application |
| $CATALINA_BASE/conf/[engine_name]/[host_name]/context.xml.default | Áp dụng làm cấu hình mặc định cho các web application của Host tương ứng |
| Descriptor riêng của ứng dụng | Thiết lập cụ thể cho một Context |

Các cấu hình mặc định cung cấp giá trị nền cho nhiều ứng dụng. Thiết lập riêng của từng Context có thể ghi đè giá trị mặc định. Thuộc tính override của Context có thể được dùng để yêu cầu bỏ qua các thiết lập từ global hoặc Host default Context; hãy kiểm tra tài liệu phiên bản đang chạy trước khi sử dụng.

## 6. deployXML và copyXML: hai thuộc tính cần phân biệt

Hai thuộc tính này thường bị nhầm vì cùng liên quan đến META-INF/context.xml, nhưng chúng điều khiển hai hành vi khác nhau.

### 6.1. deployXML

deployXML là thuộc tính của Host. Nó quyết định Tomcat có phân tích Context descriptor được đóng gói bên trong WAR hoặc thư mục ứng dụng hay không.

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployXML="false">
</Host>
~~~

Khi deployXML=false, Tomcat bỏ qua META-INF/context.xml do ứng dụng cung cấp. Quản trị viên cần đặt cấu hình cần thiết trong descriptor bên ngoài ở XML base. Đây là biện pháp quan trọng trong môi trường có ứng dụng hoặc người triển khai không hoàn toàn tin cậy, vì nó ngăn WAR tự đưa các thiết lập container vào quá trình deploy.

Nếu ứng dụng phụ thuộc vào một thiết lập quan trọng nằm trong META-INF/context.xml, ví dụ một Valve kiểm soát địa chỉ truy cập, việc tắt deployXML mà không tạo cấu hình tương ứng ở bên ngoài có thể làm Context không khởi động hoặc không được bảo vệ như dự kiến. Vì vậy, trước khi bật chính sách này, hãy chuyển các thiết lập cần thiết sang descriptor do quản trị viên kiểm soát và kiểm tra log sau deploy.

Trong Standard Host, deployXML thường mặc định là true khi không có Security Manager; khi chạy với Security Manager, mặc định có thể là false. Không dựa vào mặc định của bản cài mẫu: hãy xác minh cấu hình Host thực tế.

### 6.2. copyXML

copyXML cũng là thuộc tính của Standard Host. Nó quyết định Tomcat có sao chép Context descriptor nhúng trong ứng dụng vào XML base khi deploy hay không.

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployXML="true"
    copyXML="true">
</Host>
~~~

copyXML mặc định là false. Khi bật true, descriptor được lấy từ META-INF/context.xml và sao chép vào XML base với tên file phù hợp context path. Từ các lần khởi động sau, file đã sao chép bên ngoài được ưu tiên sử dụng, kể cả khi descriptor bên trong WAR mới hơn.

Điều đó có nghĩa là sau khi copyXML đã tạo inventory.xml, thay đổi META-INF/context.xml trong WAR không nhất thiết cập nhật cấu hình đang chạy. Quản trị viên phải biết file nào đang là nguồn có hiệu lực và quản lý vòng đời file đó.

Nếu deployXML=false thì copyXML không có tác dụng vì Tomcat không phân tích descriptor được đóng gói trong ứng dụng để sao chép.

### 6.3. Bảng so sánh

| Thuộc tính | Câu hỏi nó trả lời | Khi bật |
|---|---|---|
| deployXML | Có đọc META-INF/context.xml trong ứng dụng không? | Tomcat chấp nhận cấu hình Context được đóng gói |
| copyXML | Có sao chép descriptor nhúng vào XML base không? | Tạo file descriptor bên ngoài; các lần sau file bên ngoài được ưu tiên |

Đối với môi trường production có yêu cầu kiểm soát chặt, cách làm thường gặp là quản trị viên duy trì descriptor bên ngoài và đặt deployXML=false để ứng dụng không thể tự thay đổi cấu hình container.

## 7. Ví dụ chọn vị trí descriptor theo môi trường

Giả sử ứng dụng Inventory được triển khai ở context path /inventory, nhưng mỗi môi trường kết nối tới một database khác nhau.

### Phương án A: Đóng gói cấu hình cùng WAR

~~~text
inventory.war
└── META-INF/context.xml
~~~

Chọn phương án này khi cấu hình Tomcat dùng chung giữa các môi trường và không chứa thông tin phụ thuộc môi trường. Nhóm phát triển có thể version hóa file cùng ứng dụng. Không đưa password, private key, địa chỉ hạ tầng riêng hoặc thông tin bí mật vào WAR.

### Phương án B: Mỗi môi trường có descriptor bên ngoài

~~~text
Environment: staging
$CATALINA_BASE/conf/Catalina/localhost/inventory.xml
    -> DataSource trỏ đến database staging

Environment: production
$CATALINA_BASE/conf/Catalina/localhost/inventory.xml
    -> DataSource trỏ đến database production
~~~

Hai môi trường dùng cùng một WAR nhưng có Context descriptor do quản trị viên triển khai riêng. Cách này giúp tách artifact khỏi cấu hình hạ tầng. Cần bảo đảm secret được quản lý an toàn và mỗi file descriptor chỉ có quyền đọc cần thiết.

### Phương án C: WAR nằm ngoài appBase

Khi WAR được lưu ngoài appBase, descriptor bên ngoài có thể chỉ định docBase:

~~~text
/srv/tomcat-apps/inventory.war
$CATALINA_BASE/conf/Catalina/localhost/inventory.xml
~~~

~~~xml
<Context docBase="/srv/tomcat-apps/inventory.war">
    <!-- Context-specific configuration -->
</Context>
~~~

Trong ví dụ này, tên inventory.xml xác định context path /inventory; docBase chỉ đến WAR nằm ngoài appBase. Nếu WAR đã nằm trong appBase và có tên khớp context path, thường không cần khai báo docBase trong descriptor bên ngoài.

Tránh đặt một WAR trong appBase rồi đồng thời khai báo docBase trỏ vào chính WAR đó trong một cách triển khai không phù hợp. Điều này có thể gây deploy trùng hoặc hành vi tự động deploy khó dự đoán. Nếu phải dùng docBase, hãy đặt ứng dụng ngoài appBase và kiểm tra quy tắc deployment của Host.

## 8. Vì sao không nên khai báo Context trực tiếp trong server.xml?

Tomcat vẫn hỗ trợ khai báo Context bên trong phần tử Host của server.xml, nhưng tài liệu Tomcat không khuyến nghị cách này cho cấu hình ứng dụng thông thường. Lý do là server.xml là file cấu hình cấp Server; thay đổi Context ở đó thường yêu cầu restart Tomcat để nạp lại cấu hình chính. Trong khi đó, Context descriptor bên ngoài cho phép quản lý riêng từng ứng dụng và phối hợp với cơ chế autoDeploy.

Khai báo tĩnh trong server.xml còn có thể tương tác với cấu hình Context mặc định và cơ chế tự động deploy. Nếu cùng một ứng dụng vừa được khai báo tĩnh vừa được phát hiện trong appBase, có nguy cơ triển khai trùng. Chỉ dùng cách này khi đã hiểu rõ các thuộc tính deployOnStartup, autoDeploy, path và docBase của Host/Context.

Với ứng dụng thông thường, ưu tiên:

1. Đặt WAR trong appBase với tên tương ứng context path nếu dùng quy tắc deploy tự động.
2. Đặt Context descriptor riêng ở XML base khi cần cấu hình do quản trị viên kiểm soát.
3. Dùng META-INF/context.xml khi chủ đích đóng gói cấu hình Tomcat-specific cùng ứng dụng và chính sách Host cho phép.

## 9. autoDeploy, deployOnStartup và tác động khi thay descriptor

Host có hai thuộc tính liên quan đến vòng đời triển khai:

- deployOnStartup quyết định Tomcat có triển khai ứng dụng tìm thấy trong appBase hoặc XML base khi khởi động hay không.
- autoDeploy quyết định Tomcat có kiểm tra định kỳ các file trong appBase và XML base khi đang chạy để phát hiện ứng dụng hoặc descriptor mới/thay đổi hay không.

Với Standard Host, cả hai thường được bật theo mặc định. Khi autoDeploy=true, thay đổi Context descriptor bên ngoài có thể kích hoạt reload web application. Tùy loại thay đổi và các file liên quan, Tomcat có thể reload hoặc redeploy. Redeploy có thể tạo Context mới và làm mất session đang giữ trong bộ nhớ nếu không có cơ chế lưu trữ/phục hồi phù hợp.

Vì vậy, không chỉnh sửa descriptor production tùy tiện trong giờ cao điểm. Hãy dùng quy trình release có kiểm soát:

1. Xác định chính xác XML base của Host và file descriptor đang có hiệu lực.
2. Sao lưu phiên bản descriptor hiện tại theo chính sách cấu hình.
3. Kiểm tra XML mới có đúng một phần tử Context, đúng thuộc tính và đường dẫn tài nguyên.
4. Triển khai thay đổi trong cửa sổ phù hợp hoặc qua quy trình rollout đã chuẩn hóa.
5. Đọc log Tomcat để xác nhận Context được reload/deploy thành công.
6. Kiểm tra endpoint, DataSource, session và các dependency liên quan.
7. Nếu có lỗi, phục hồi descriptor trước đó và thực hiện reload/redeploy theo cách vận hành của hệ thống.

Nếu tổ chức muốn chỉ triển khai khi restart hoặc qua công cụ release được phê duyệt, hãy đánh giá chính sách autoDeploy/deployOnStartup và công cụ quản trị đang dùng. Tắt autoDeploy không tự động thay thế toàn bộ quy trình triển khai; cần bảo đảm phương thức phát hành vẫn tạo được Context đúng lúc.

## 10. Bảo mật và quản lý quyền thay đổi

Context descriptor có thể khai báo tài nguyên, Valve, session manager và các thuộc tính ảnh hưởng đến cách container xử lý ứng dụng. Vì vậy, quyền ghi file descriptor là một phần của quyền quản trị Tomcat.

Các nguyên tắc nên áp dụng:

- Với môi trường hosting hoặc WAR không đáng tin cậy, cân nhắc đặt deployXML=false và duy trì cấu hình bên ngoài do quản trị viên sở hữu.
- Giới hạn quyền ghi vào $CATALINA_BASE/conf; tài khoản chạy ứng dụng không nên có quyền sửa descriptor.
- Không đưa password, token, private key hoặc thông tin bí mật vào WAR hay repository.
- Dùng secret store hoặc cơ chế property source phù hợp để cấp bí mật cho cấu hình runtime.
- Chỉ cấp quyền cần thiết cho các thư mục docBase, file chứng thư và tài nguyên mà Context phải đọc.
- Rà soát các thiết lập đặc quyền hoặc mở rộng phạm vi truy cập trước khi chấp nhận descriptor từ ứng dụng.
- Ghi nhận thay đổi descriptor trong hệ thống quản lý cấu hình và có người chịu trách nhiệm phê duyệt.

Đặt descriptor bên ngoài WAR không tự làm hệ thống an toàn. Nếu mọi người đều có quyền ghi thư mục conf, hoặc file chứa secret ở dạng văn bản mà nhiều tài khoản có thể đọc, rủi ro vẫn còn. Cần kết hợp phân quyền hệ điều hành, quản lý secret, quy trình triển khai và giám sát thay đổi.

## 11. Troubleshooting khi Context descriptor không có hiệu lực

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Ứng dụng deploy nhưng không dùng cấu hình trong META-INF/context.xml | deployXML=false hoặc có descriptor bên ngoài ưu tiên hơn | Kiểm tra thuộc tính Host và file trong XML base |
| Đã sửa META-INF/context.xml nhưng cấu hình cũ vẫn được dùng | inventory.xml bên ngoài tồn tại hoặc copyXML đã sao chép descriptor trước đó | Kiểm tra descriptor bên ngoài và cập nhật đúng nguồn có hiệu lực |
| Không tìm thấy Context descriptor bên ngoài | Sai CATALINA_BASE, tên Engine/Host hoặc xmlBase | Đối chiếu server.xml, cấu hình Host và đường dẫn thực tế |
| Ứng dụng được triển khai sai context path | Tên file XML không khớp quy tắc ROOT, # hoặc version | Kiểm tra base filename và context path dự kiến |
| Context không khởi động sau khi bật deployXML=false | Thiết lập bắt buộc chỉ có trong descriptor nhúng | Chuyển cấu hình cần thiết sang descriptor bên ngoài rồi deploy lại |
| Ứng dụng được deploy hai lần hoặc trùng Context | docBase nằm trong appBase, tên file không nhất quán hoặc khai báo tĩnh cùng autoDeploy | Kiểm tra appBase, docBase, XML base và cấu hình Host |
| DataSource JNDI không tồn tại | Resource không được nạp, tên JNDI sai hoặc thư viện/driver thiếu | Đọc log deploy, đối chiếu tên Resource và classloader chứa driver |
| Thay đổi descriptor làm ứng dụng reload ngoài dự kiến | autoDeploy đang theo dõi XML base | Kiểm tra autoDeploy và lịch sử sửa file |
| XML parse error | XML không well-formed, ký tự escape sai hoặc thuộc tính không hợp lệ | Đọc lỗi parser trong log và xác thực lại file XML |

Khi điều tra, hãy kiểm tra theo thứ tự: Context path và tên file; XML base thực tế; descriptor bên ngoài; deployXML/copyXML; nội dung XML; rồi mới đến tài nguyên như JNDI, file chứng thư hoặc docBase. Thứ tự này giúp xác định Tomcat có đang đọc đúng file trước khi điều tra lỗi ở bên trong cấu hình.

## 12. Checklist triển khai Context descriptor

Trước khi đưa thay đổi vào production, hãy xác nhận:

- [ ] Đã xác định đúng Host và XML base của instance.
- [ ] Đã chọn rõ cấu hình nằm trong META-INF/context.xml hay descriptor bên ngoài WAR.
- [ ] Tên descriptor bên ngoài phản ánh đúng context path, kể cả ROOT và dấu #.
- [ ] Không khai báo path trong descriptor tự động deploy; context path được suy ra từ tên file.
- [ ] Nếu dùng docBase, đường dẫn đã được kiểm tra và ứng dụng nằm ngoài appBase theo quy tắc triển khai phù hợp.
- [ ] Đã kiểm tra descriptor bên ngoài có đang ghi đè META-INF/context.xml hay không.
- [ ] deployXML và copyXML được đặt có chủ đích theo chính sách bảo mật và release.
- [ ] Không có secret thật trong WAR, Git hoặc file cấu hình mà người không có thẩm quyền đọc được.
- [ ] XML hợp lệ và có đúng một phần tử Context gốc.
- [ ] Đã đánh giá tác động reload/redeploy và session khi thay descriptor.
- [ ] Log xác nhận Context khởi động, Resource/JNDI được nạp và endpoint hoạt động.
- [ ] Có bản cấu hình trước đó và quy trình rollback.

## 13. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 - The Context Container](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): vị trí Context descriptor, quy tắc tên file, thuộc tính Context và thứ tự ưu tiên.
- [Apache Tomcat 10.1 - The Host Container](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): appBase, xmlBase, deployXML, copyXML, autoDeploy và deployOnStartup.
- [Apache Tomcat 10.1 - Automatic Application Deployment](https://tomcat.apache.org/tomcat-10.1-doc/config/automatic-deployment.html): hành vi khi WAR, thư mục ứng dụng và Context XML được thêm hoặc thay đổi.
- [Apache Tomcat 10.1 - Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): kiểm soát triển khai và rủi ro khi cho phép ứng dụng cung cấp Context descriptor.

Các ví dụ trong bài dùng cấu trúc Tomcat 10.1 làm cơ sở. Một số thuộc tính, mặc định hoặc hành vi có thể thay đổi theo nhánh Tomcat. Trước khi triển khai, hãy đối chiếu tài liệu cấu hình của đúng phiên bản đang vận hành.

Context descriptor giúp tách cấu hình container khỏi cấu hình ứng dụng theo cách có chủ đích. META-INF/context.xml phù hợp khi cấu hình Tomcat-specific có thể đi cùng artifact; descriptor bên ngoài phù hợp khi quản trị viên cần kiểm soát theo môi trường và giới hạn quyền của ứng dụng. Khi hiểu rõ tên file, XML base, thứ tự ưu tiên, deployXML và copyXML, đội phát triển và vận hành có thể triển khai WAR ổn định hơn, tránh cấu hình bị bỏ qua và giảm rủi ro khi thay đổi hệ thống production.
