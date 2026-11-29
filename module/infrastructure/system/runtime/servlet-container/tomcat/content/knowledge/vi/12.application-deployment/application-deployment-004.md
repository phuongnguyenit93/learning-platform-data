# unpackWARs và quản lý bản giải nén

Khi triển khai một ứng dụng Java web lên Apache Tomcat, ta thường đặt một file `shop.war` trong thư mục triển khai rồi thấy xuất hiện thêm thư mục `shop/`. Hai mục này liên quan trực tiếp nhưng có vai trò khác nhau: WAR là **gói ứng dụng được phát hành**, còn thư mục cùng tên thường là **bản Tomcat giải nén để phục vụ ứng dụng**. Nếu chỉnh sửa trực tiếp thư mục giải nén, xóa nhầm file hoặc thay WAR trong lúc Tomcat đang quét triển khai, hệ thống có thể chạy code không nhất quán, tự khởi động lại ứng dụng hoặc mất các thay đổi thủ công.

Thuộc tính `unpackWARs` của `Host` điều khiển liệu Tomcat có giải nén WAR thành thư mục trên đĩa khi triển khai hay không. Thuộc tính này tương tác với `appBase`, `deployOnStartup`, `autoDeploy`, Context descriptor và cơ chế theo dõi thay đổi. Nắm rõ các tương tác đó giúp vận hành WAR ổn định, quản lý bản giải nén như dữ liệu phát sinh, kiểm tra cấu trúc triển khai, thiết kế rollback và tránh gián đoạn không mong muốn trong production.

## 1. WAR, bản giải nén và Context

Một WAR (Web Application Archive) là file ZIP theo quy ước của Servlet specification, chứa class, thư viện, cấu hình và tài nguyên web của ứng dụng. Ví dụ:

~~~text
shop.war
├── index.html
├── assets/
│   └── app.css
├── META-INF/
│   └── MANIFEST.MF
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/shop/OrderServlet.class
    └── lib/
        └── jackson-databind-2.x.jar
~~~

Khi `unpackWARs="true"`, Tomcat có thể tạo một thư mục chứa các file được lấy ra từ WAR:

~~~text
$CATALINA_BASE/
└── webapps/
    ├── shop.war               # Artifact triển khai
    └── shop/                  # Bản đã giải nén
        ├── META-INF/
        │   └── war-tracker
        ├── WEB-INF/
        │   ├── web.xml
        │   ├── classes/
        │   └── lib/
        └── assets/
~~~

Trong Tomcat hiện đại, khi tự giải nén WAR, container thêm file `META-INF/war-tracker` để nhận biết sự thay đổi của WAR trong lúc Tomcat không chạy. File này là metadata do container quản lý, có thể không xuất hiện nếu thư mục là một ứng dụng exploded được triển khai độc lập thay vì do Tomcat giải nén từ WAR.

**Context** là đối tượng đại diện cho một web application trong Catalina. Cùng một ứng dụng có thể được triển khai từ WAR nén hoặc từ thư mục exploded. Không nên hiểu “có thư mục giải nén” là “có hai ứng dụng đang chạy”; thông thường WAR và thư mục cùng tên là hai artifact liên quan đến **một** Context, nếu chúng tuân theo quy ước triển khai của Tomcat.

### Luồng triển khai tổng quát

~~~mermaid
flowchart TD
    A["WAR trong appBase"] --> B{"Host.unpackWARs?"}
    B -->|"true"| C["Tomcat tạo bản giải nén"]
    B -->|"false"| D["Tomcat sử dụng nội dung từ WAR"]
    C --> E["Tạo và khởi động Context"]
    D --> E
    E --> F["Servlet, Filter, JSP, tài nguyên web"]
    G["Thay WAR khi autoDeploy bật"] --> H["Tomcat phát hiện thay đổi"]
    H --> I["Cập nhật deployment theo loại artifact"]
    I --> B
~~~

Sơ đồ là mô hình khái quát. Thứ tự và kết quả thực tế có thể khác nhau khi tồn tại Context XML, `docBase` bên ngoài `appBase`, bản exploded độc lập hoặc cấu hình riêng cho Context.

## 2. Cấu hình unpackWARs trong Host

`Host` nằm trong `CATALINA_BASE/conf/server.xml`, thường bên trong một `Engine`. Ví dụ cấu hình một Host phục vụ WAR từ thư mục `webapps`:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Host name="localhost"
          appBase="webapps"
          unpackWARs="true"
          autoDeploy="true"
          deployOnStartup="true">
    </Host>
</Engine>
~~~

Theo tài liệu Tomcat 11, `unpackWARs` mặc định là `true`. `appBase` mặc định là `webapps`, được phân giải tương đối với `CATALINA_BASE` nếu không chỉ định đường dẫn tuyệt đối. Các thuộc tính `autoDeploy` và `deployOnStartup` cũng mặc định là `true`, nhưng chúng quyết định **khi nào** Tomcat tự nhận biết và triển khai artifact, còn `unpackWARs` quyết định **có giải nén WAR hay không**.

| Thuộc tính Host | Mục đích | Mặc định trong Tomcat 11 |
|---|---|---|
| `appBase` | Thư mục chứa WAR hoặc ứng dụng exploded để tự triển khai | `webapps` |
| `unpackWARs` | Cho phép giải nén WAR vào cấu trúc thư mục tương ứng | `true` |
| `deployOnStartup` | Quét và triển khai ứng dụng từ `appBase` khi Tomcat khởi động | `true` |
| `autoDeploy` | Theo dõi artifact mới/thay đổi khi Tomcat đang chạy | `true` |
| `xmlBase` | Thư mục Context descriptor XML của Host | `conf/<engine>/<host>` |
| `deployXML` | Cho phép dùng `META-INF/context.xml` nhúng trong ứng dụng | `true` |
| `copyXML` | Cho phép sao chép Context XML nhúng ra `xmlBase` | `false` |

Hai cờ deployment độc lập:

- `deployOnStartup=true`: xử lý artifact đã có lúc Tomcat khởi động.
- `autoDeploy=true`: định kỳ quét thay đổi khi JVM vẫn đang chạy.

Nếu cả hai là `false`, việc chép một WAR vào `appBase` không tự biến nó thành ứng dụng đang chạy. Khi đó phải có cơ chế deploy được quản lý riêng, chẳng hạn Context cấu hình tĩnh hoặc Tomcat Manager phù hợp với kiến trúc.

## 3. Hai chế độ: giải nén và chạy từ WAR

### Chế độ unpackWARs=true

Đây là chế độ mặc định. Khi một WAR mới được Tomcat nhận diện và deploy, Tomcat tạo thư mục cùng base name để truy cập nội dung ứng dụng theo cấu trúc file:

~~~text
webapps/
├── catalog.war
└── catalog/
    ├── index.jsp
    └── WEB-INF/
        ├── classes/
        └── lib/
~~~

Ưu điểm thường gặp:

- Phần lớn tài nguyên ứng dụng được truy cập từ cấu trúc thư mục trên filesystem.
- Thuận tiện quan sát nội dung đã triển khai và chẩn đoán lỗi thiếu file, class hoặc JAR.
- Tránh một số chi phí đọc và quét tài nguyên trực tiếp từ archive.
- Một số thư viện hoặc công cụ cũ vốn kỳ vọng tài nguyên là file trên đĩa có thể hoạt động thuận tiện hơn.

Nhược điểm:

- Cần thêm dung lượng lưu trữ cho WAR **và** bản giải nén.
- Quy trình giải nén tiêu tốn thời gian khởi động, I/O và inode.
- Quyền ghi vào `appBase` và dung lượng đĩa trở thành điều kiện để deploy thành công.
- Người vận hành có thể vô tình sửa thư mục phát sinh rồi mất thay đổi khi Tomcat cập nhật WAR.

### Chế độ unpackWARs=false

Ví dụ:

~~~xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="false"
      autoDeploy="false"
      deployOnStartup="true" />
~~~

Với chế độ này, Tomcat có thể phục vụ web application trực tiếp từ archive WAR mà không tạo bản exploded tương ứng. Cấu trúc `WEB-INF/classes` và `WEB-INF/lib` vẫn là cấu trúc logic của ứng dụng bên trong WAR, chứ không biến mất.

Điểm cần hiểu:

- `unpackWARs=false` không có nghĩa là Tomcat tuyệt đối không bao giờ tạo file tạm; JSP compilation, temporary files và các thành phần khác vẫn có thể dùng `workDir`/`tempdir`.
- Một thư mục exploded được triển khai **độc lập** vẫn là một dạng deployment hợp lệ; `unpackWARs` điều khiển việc mở rộng WAR, không cấm mọi deployment từ directory.
- Chạy trực tiếp từ WAR có thể làm tăng chi phí đọc/quét tài nguyên. Tài liệu Tomcat cảnh báo ảnh hưởng hiệu năng, đặc biệt với quá trình quét class và cơ chế Servlet pluggability; có thể cân nhắc cấu hình scanner hoặc `ExtractingRoot` khi có bằng chứng hiệu năng.
- Đừng đổi sang `false` chỉ nhằm tiết kiệm vài trăm MB rồi bỏ qua thời gian khởi động, yêu cầu framework và hành vi I/O thực tế.

| Tiêu chí | unpackWARs=true | unpackWARs=false |
|---|---|---|
| WAR gốc | Giữ trong appBase | Giữ trong appBase |
| Thư mục exploded do Tomcat tạo | Có | Không |
| Dung lượng đĩa | WAR + nội dung giải nén | Chủ yếu WAR, cộng dữ liệu tạm khác |
| Khả năng duyệt file đã giải nén | Dễ | Cần xem nội dung archive |
| Class/resource scanning | Thường thuận tiện hơn | Có thể chịu chi phí lớn hơn |
| Rủi ro sửa nhầm bản exploded | Có | Giảm, vì không tạo bản exploded |
| Cơ chế tự phát hiện WAR mới | Do autoDeploy/deployOnStartup điều khiển | Do autoDeploy/deployOnStartup điều khiển |

## 4. Có thể ghi đè unpackWARs cho một Context không?

Tomcat 11 cung cấp thuộc tính `unpackWAR` trên `Context` (tên số ít). Nếu đặt `unpackWAR="false"`, Context đó không mở rộng WAR ngay cả khi Host cho phép giải nén. Nếu đặt `unpackWAR="true"` hoặc không khai báo, giá trị `unpackWARs` của Host tiếp tục quyết định.

Ví dụ ở một Context descriptor do quản trị viên tạo:

~~~xml
<Context unpackWAR="false" />
~~~

Nếu Host mặc định `unpackWARs=true`, Context này sẽ dùng WAR nén. Với Host `unpackWARs=false`, việc đặt `unpackWAR=true` **không ép** Tomcat giải nén WAR vì quyết định của Host vẫn chi phối.

Phân biệt chính xác tên thuộc tính:

| Vị trí | Tên thuộc tính | Quy tắc |
|---|---|---|
| `<Host>` trong `server.xml` | `unpackWARs` | Chính sách chung của Host |
| `<Context>` trong descriptor | `unpackWAR` | `false` có thể chặn giải nén cho Context |

Không thêm tùy tiện `<Context>` vào `server.xml`. Tomcat khuyến nghị dùng Context descriptor riêng, ví dụ `CATALINA_BASE/conf/Catalina/localhost/shop.xml`, để giảm rủi ro cấu hình trùng và thuận tiện quản lý. Cần tuân thủ các quy tắc `docBase` và `appBase` ở phần sau.

## 5. appBase, docBase và tên thư mục được giải nén

Với Host mặc định, các ứng dụng tự triển khai được tìm trong:

~~~text
$CATALINA_BASE/webapps/
~~~

`appBase` là thư mục tìm artifact ở cấp Host. `docBase` là nguồn nội dung thực tế của một Context, có thể là WAR hoặc thư mục. Hai khái niệm này có liên hệ nhưng không đồng nghĩa.

Ví dụ tên artifact:

| Artifact trong appBase | Context path | Thư mục giải nén nếu có |
|---|---|---|
| `ROOT.war` | `/` (root context) | `ROOT/` |
| `shop.war` | `/shop` | `shop/` |
| `shop#api.war` | `/shop/api` | `shop#api/` |
| `shop##002.war` | `/shop` phiên bản `002` | `shop##002/` |
| `ROOT##20261128.war` | `/` phiên bản `20261128` | `ROOT##20261128/` |

Tomcat dùng tên file để xác định Context khi triển khai tự động. Quy tắc dùng dấu `#` thay cho dấu `/` ở context path lồng nhau, và `##` để biểu thị phiên bản cho parallel deployment.

### Khi dùng Context XML ở ngoài WAR

Một Context descriptor có thể đặt tại:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/shop.xml
~~~

Ví dụ tham chiếu một WAR nằm ngoài `appBase`:

~~~xml
<Context docBase="/srv/releases/shop/shop-20261128.war" />
~~~

Nếu muốn đặt `docBase` khác với tên chuẩn và vẫn bật tự triển khai, nên để nguồn WAR/directory **ngoài** `appBase`. Nếu vừa có Context descriptor trỏ tới nội dung bên trong `appBase` vừa để Tomcat tự phát hiện cùng nội dung như một artifact độc lập, có nguy cơ deploy hai lần hoặc gặp xung đột cấu hình.

Khi có nhiều artifact liên quan đến cùng ứng dụng, tên base của Context XML, WAR và exploded directory phải theo quy ước nhất quán. Tomcat ưu tiên nhận diện Context descriptor, tiếp đến WAR, rồi mới đến directory chưa được nhận diện.

## 6. Điều gì xảy ra khi Tomcat khởi động?

Khi `deployOnStartup=true`, Tomcat thực hiện tự triển khai các ứng dụng đã có. Tài liệu deployment mô tả thứ tự tổng quát:

1. Triển khai Context descriptor trước.
2. Triển khai những exploded directory không được Context descriptor tham chiếu.
3. Triển khai các WAR chưa được nhận diện trong các bước trên.

Nếu một exploded directory có WAR cùng tên trong `appBase` và WAR mới hơn theo cơ chế theo dõi của Tomcat, container có thể xóa bản giải nén rồi triển khai lại từ WAR.

### Vai trò của META-INF/war-tracker

Khi Tomcat tự giải nén WAR, nó ghi file `META-INF/war-tracker` vào thư mục exploded. Mục đích là nhận ra WAR đã thay đổi trong lúc Tomcat **không chạy**. Trong lần khởi động sau, Tomcat có thể nhận biết bản giải nén cũ và xóa nó để mở rộng WAR cập nhật.

Ví dụ trạng thái trước cập nhật:

~~~text
webapps/
├── shop.war                   # Bản phát hành A
└── shop/
    ├── META-INF/war-tracker   # Tomcat tạo
    └── WEB-INF/
~~~

Người vận hành tắt Tomcat, thay `shop.war` bằng bản phát hành B, rồi khởi động lại. Tomcat phát hiện WAR đã đổi và tái tạo `shop/` từ bản B theo cơ chế deployment. Nếu có sửa tay `shop/WEB-INF/classes/config.properties` nhưng không đưa sửa đổi đó vào WAR, thay đổi có thể biến mất.

**Không sửa, xóa hoặc tự tạo `war-tracker` để điều khiển deployment.** Đây là metadata nội bộ, không phải cờ công khai để ép Tomcat dùng một bản khác. Dùng quy trình phát hành artifact, Context/Host configuration và công cụ deploy chính thức.

### Không đồng nhất mtime với phiên bản ứng dụng

Tomcat có sử dụng thông tin thay đổi của tài nguyên để quyết định update/redeploy. Tuy nhiên, timestamp filesystem không thể thay cho version và checksum của artifact. Hai file cùng tên nhưng khác nội dung có thể gây khó chẩn đoán nếu công cụ copy giữ nguyên timestamp hoặc nếu deployment xảy ra trong lúc file còn đang được ghi. Quản trị viên nên lưu checksum/SHA-256 của WAR phát hành và sử dụng quy trình copy hoàn tất trước khi đưa vào `appBase`.

## 7. Điều gì xảy ra khi Tomcat đang chạy?

Nếu `autoDeploy=true` và background processing hoạt động, Tomcat định kỳ kiểm tra artifact mới, đổi hoặc xóa. Các tình huống chính:

| Hành động trong appBase | Hành vi thường gặp khi autoDeploy bật |
|---|---|
| Thêm `shop.war` mới | Tomcat nhận diện và deploy Context `/shop` |
| Thêm exploded directory độc lập `shop/` | Tomcat có thể deploy directory như một ứng dụng |
| Thay WAR đã triển khai | Tomcat xử lý cập nhật; bản exploded do WAR tạo có thể bị xóa và giải nén lại |
| Đổi `WEB-INF/web.xml` hoặc `WatchedResource` của Context | Có thể kích hoạt reload |
| Đổi Context descriptor | Có thể kích hoạt redeploy |
| Xóa WAR hoặc directory được theo dõi | Có thể undeploy hoặc thay đổi nguồn đang dùng tùy artifact còn lại |
| Thêm directory cùng tên khi WAR đã có và `unpackWARs=false` | Directory có thể bị bỏ qua và Tomcat ghi cảnh báo |

Hành vi chính xác phụ thuộc tổ hợp các file Context XML, WAR, directory, cờ `deployXML`/`copyXML`/`unpackWARs` và vị trí `docBase`. Tomcat công bố một bảng use-case đầy đủ trong trang **Automatic Deployment**, nên không thể áp dụng cùng một công thức cho mọi trường hợp.

### Reload khác redeploy thế nào?

**Reload** dừng rồi khởi động lại Context hiện có, nạp lại cấu hình/web.xml và class. **Redeploy** hủy Context cũ rồi tạo Context mới. Cả hai đều có thể ảnh hưởng request đang xử lý và session; không nên coi chúng là zero-downtime deployment.

Trong một số đường đi, Tomcat có thể lưu/khôi phục session qua reload tùy Session Manager và thiết lập; tài liệu use-case cũng ghi các trường hợp session của Standard Manager không được lưu. Vì vậy, không khẳng định rằng session luôn tồn tại sau reload hoặc redeploy. Hãy thử nghiệm đúng cấu hình session của ứng dụng và lên kế hoạch drain request ở phía load balancer khi thay bản phát hành.

### Vì sao không sửa trực tiếp exploded directory?

Khi `shop/` là bản được Tomcat giải nén từ `shop.war`, thư mục này nên xem là **dữ liệu phát sinh**. Sửa file ở đó gây các rủi ro:

- Một số class/resource có thể được cache; thay đổi trên đĩa không bảo đảm có hiệu lực ngay.
- Tác động có thể khác giữa class, JSP, static file và file cấu hình.
- Có thể kích hoạt reload hoặc gây trạng thái đọc file chưa hoàn tất.
- Khi WAR được cập nhật hoặc Tomcat tạo lại directory, các thay đổi mất đi.
- Bản WAR lưu trong release repository không còn đại diện cho đúng nội dung đang chạy.

Nếu cần cập nhật source hoặc dependency, sửa ở repository ứng dụng, build WAR mới, kiểm thử rồi triển khai artifact đó. Nếu muốn dùng exploded directory như nguồn deploy chính, hãy quản lý nó rõ ràng như artifact độc lập và tránh đặt WAR cùng tên.

## 8. Thư mục exploded không phải workDir hoặc tempdir

Tomcat có nhiều loại thư mục khác nhau:

| Thư mục | Công dụng | Có phải source of truth? |
|---|---|---|
| `appBase/shop.war` | WAR được triển khai | Có, nếu phát hành bằng WAR |
| `appBase/shop/` | Bản exploded từ WAR hoặc directory deploy độc lập | Không, nếu do Tomcat giải nén WAR |
| `CATALINA_BASE/work/...` | Dữ liệu làm việc, ví dụ class JSP được biên dịch và cache | Không |
| `CATALINA_BASE/temp` | Thư mục tạm của instance, tùy startup/runtime | Không |
| `CATALINA_BASE/logs` | Log container và ứng dụng tùy cấu hình | Không |
| `CATALINA_BASE/conf/.../*.xml` | Context descriptor do quản trị viên quản lý | Có, đối với cấu hình Context |

Tomcat cung cấp `jakarta.servlet.context.tempdir` để ứng dụng truy cập thư mục tạm cho Context. Thuộc tính `workDir` của Context/Host điều khiển nơi cấp thư mục scratch tương ứng; không đồng nghĩa với thư mục WAR được giải nén.

**Không lưu ảnh upload, hóa đơn, dữ liệu người dùng hoặc session state bền vững bên trong directory exploded.** Dữ liệu đó có thể bị xóa trong lần redeploy. Hãy dùng object storage, database hoặc volume dữ liệu được quản lý bên ngoài artifact, với chính sách backup riêng.

Ví dụ không nên làm:

~~~text
webapps/shop/uploads/customer-photo.png
~~~

Ví dụ thiết kế hợp lý hơn:

~~~text
/srv/app-data/shop/uploads/customer-photo.png
~~~

Nếu ứng dụng chạy trong container, dùng persistent volume hoặc dịch vụ lưu trữ bên ngoài tùy yêu cầu. Đường dẫn dữ liệu phải được cấu hình qua biến môi trường hoặc file cấu hình riêng, không hardcode gắn với thư mục exploded.

## 9. Context descriptor và copyXML: tác động đến bản giải nén

WAR có thể chứa `META-INF/context.xml`. Tomcat đọc hoặc sao chép descriptor này theo các cờ Host:

- `deployXML=true`: Tomcat có thể sử dụng Context XML được nhúng trong WAR.
- `deployXML=false`: Tomcat không dùng descriptor nhúng; các trường hợp phụ thuộc cấu hình bảo mật trong đó có thể thất bại khi khởi động nếu không có external descriptor hợp lệ.
- `copyXML=true` cùng `deployXML=true`: descriptor nhúng có thể được copy ra `xmlBase`.
- Khi một Context XML đã được copy ra `xmlBase`, nó có thể được ưu tiên so với descriptor mới nằm trong WAR ở lần khởi động sau.

Đây là lý do thay WAR nhưng cấu hình Context cũ vẫn được dùng. Nếu cần thay đổi JNDI Resource, DataSource, security Valve hoặc Context attribute, xác định rõ **file XML nào đang có hiệu lực**, không chỉ nhìn `META-INF/context.xml` bên trong WAR mới.

Trong production, nên để đội vận hành sở hữu external Context descriptor nếu ứng dụng cần tài nguyên hoặc chính sách đặc thù môi trường. Đừng đưa secret của production vào WAR hoặc vào một file XML có khả năng bị sao chép, commit hoặc chia sẻ rộng.

## 10. Quy trình triển khai WAR có kiểm soát

Một quy trình khả thi cho hệ thống có cửa sổ bảo trì:

1. Build WAR trong CI bằng toolchain cố định, không lấy bản exploded đang chạy làm đầu vào.
2. Kiểm tra artifact có đủ `WEB-INF/classes`, `WEB-INF/lib`, descriptor và tài nguyên cần thiết.
3. Ghi lại version, checksum SHA-256 và Java/Tomcat target.
4. Chuyển WAR đến vùng staging **ngoài `appBase`** để tránh Tomcat nhìn thấy file chưa sao chép xong.
5. Sao lưu WAR đang chạy cùng cấu hình môi trường liên quan; giữ bản sao bất biến ở release repository.
6. Đưa node khỏi load balancer hoặc ngừng nhận request theo kế hoạch; chờ các request quan trọng hoàn tất.
7. Đưa artifact hoàn chỉnh vào vị trí triển khai theo cơ chế của môi trường: quản lý qua Tomcat Manager, đổi tên/di chuyển atomically trên cùng filesystem nếu hỗ trợ, hoặc triển khai khi Tomcat dừng.
8. Theo dõi log Catalina/Host và xác minh Context mới khởi động thành công.
9. Kiểm tra health endpoint, một request thật, JSP, tài nguyên static và tài nguyên JNDI nếu có.
10. Đưa node trở lại load balancer rồi tiếp tục với node khác.

Khi `autoDeploy=true`, hạn chế copy trực tiếp một WAR dung lượng lớn vào đúng tên final trong `appBase` khi Tomcat đang chạy. Nếu auto deployer quét trong lúc file đang được ghi, Tomcat có thể thấy file chưa hoàn chỉnh và báo lỗi mở archive.

Không dùng một tên có đuôi `.war` làm file staging trong `appBase`, vì Tomcat có thể nhận diện nó như một ứng dụng khác. Việc đổi tên atomically chỉ được bảo đảm khi filesystem và quy trình copy/move thực sự hỗ trợ; phải kiểm tra môi trường cụ thể.

### Kiểm tra WAR trước deploy

Trên máy có JDK:

~~~bash
jar tf shop.war
~~~

Nếu dùng Linux/macOS, có thể tính checksum:

~~~bash
sha256sum shop.war
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash -LiteralPath .\shop.war -Algorithm SHA256
~~~

Checksum dùng để so sánh artifact nhận được với artifact CI phát hành, tránh deploy nhầm bản hoặc bản sao bị hỏng. Nó không thay thế cơ chế chữ ký/supply chain verification nếu tổ chức yêu cầu xác thực nguồn phát hành.

### Khi tắt autoDeploy

Nếu production chọn `autoDeploy=false`, những thay đổi file trong appBase sẽ không tự được Tomcat quét và triển khai khi đang chạy. Khi đó phải có quy trình được chọn rõ: khởi động lại để `deployOnStartup` chạy, dùng Manager deploy với quyền phù hợp, hoặc cơ chế orchestration quản lý vòng đời instance.

Không giả định việc đổi một file trên đĩa tương đương đã hoàn thành deploy. Luôn kiểm tra Context được Tomcat thực sự khởi động và trùng với checksum/version mong muốn.

## 11. Rollback và phát hành nhiều phiên bản

### Rollback bản WAR truyền thống

Đối với `shop.war`, rollback là triển khai lại WAR đã được kiểm thử trước đó. Các bước vận hành tương tự triển khai bản mới:

1. Xác định bản phát hành trước đang được giữ trong release repository.
2. Kiểm tra checksum, dependency external và khả năng tương thích schema database.
3. Drain request hoặc dừng instance theo kế hoạch.
4. Triển khai lại WAR cũ qua cơ chế đã chọn.
5. Để Tomcat xử lý bản exploded theo cơ chế deployment, tránh sửa tay directory cũ.
6. Kiểm tra health, hành vi ứng dụng và log; khôi phục traffic.

Rollback ứng dụng không tự rollback database migration, message đã phát hoặc trạng thái tích lũy. Nếu schema mới không tương thích ngược, cần thiết kế expand/contract migration hoặc kế hoạch rollback dữ liệu riêng.

### Parallel deployment

Tomcat hỗ trợ nhiều phiên bản của cùng Context path. Ví dụ:

~~~text
webapps/
├── shop##20261120.war
└── shop##20261128.war
~~~

Cả hai thuộc context path `/shop` nhưng có version khác nhau. Khi request không có session tương ứng, Tomcat thường chọn version mới nhất; khi tìm được session trong một version cũ, request có thể tiếp tục đi đến version đó.

Tomcat so sánh version dưới dạng **chuỗi**, vì vậy tên `shop##11.war` và `shop##2.war` không được sắp xếp theo ý nghĩa số học. Nếu dùng version dạng số, cần zero-pad, ví dụ `shop##002.war` và `shop##011.war`.

Host có thuộc tính `undeployOldVersions` để xem xét gỡ các version cũ không còn dùng khi `autoDeploy=true`. Giá trị mặc định là `false`. Không bật tự gỡ version cũ nếu yêu cầu rollback/session chưa được kiểm tra.

Parallel deployment hỗ trợ chuyển phiên bản có kiểm soát nhưng không tự bảo đảm zero downtime: request có session, background task, JDBC transaction, bộ nhớ và tương thích dữ liệu giữa các version vẫn cần được thiết kế.

## 12. Dung lượng, hiệu năng và quyền file

### Dung lượng đĩa

Nếu WAR nặng 120 MB và sau giải nén cần 260 MB, một instance có thể cần ít nhất 380 MB chỉ cho hai artifact đó, chưa kể `work`, `temp`, log, cache, phiên bản cũ và không gian cho lần cập nhật tiếp theo. Trong quá trình deploy, dung lượng cần thiết có thể tăng tạm thời.

Do đó, capacity planning phải tính cả:

- tổng dung lượng WAR và các directory exploded;
- nhiều Context và nhiều phiên bản được giữ lại;
- file tạm của quá trình giải nén/cập nhật;
- lượng file nhỏ, inode và metadata;
- nội dung sinh ra trong `work` và log;
- vùng backup hoặc staging.

### Hiệu năng

Không có quy tắc rằng `unpackWARs=false` luôn nhanh hơn vì bỏ qua bước giải nén. Tomcat cảnh báo chế độ chạy trực tiếp từ WAR có thể chịu penalty đáng kể trong một số workload, nhất là class scanning lúc startup. Đo các chỉ số:

| Chỉ số | Mục đích |
|---|---|
| Thời gian startup/deploy | Thấy chi phí giải nén và khởi tạo context |
| Số JAR, kích thước WAR | Ước tính khối lượng resource scanning |
| File I/O và CPU | Phát hiện bottleneck đọc archive hoặc đĩa |
| Số file/inode | Phát hiện filesystem hết inode |
| Latency request đầu tiên | Phát hiện lazy initialization, JSP compilation |
| Lỗi giải nén/read resource | Xác định archive hỏng, thiếu quyền hoặc hết dung lượng |

Nếu thực sự cần chạy từ WAR nén, có thể nghiên cứu `ExtractingRoot` resource implementation và tối ưu JarScanner theo tài liệu Tomcat đúng nhánh. Chỉ tắt scanning khi hiểu chính xác ứng dụng có dùng Servlet annotations, web-fragment, SCI, TLD hoặc cơ chế pluggability nào.

### Quyền file

Tài khoản service chạy Tomcat cần đủ quyền đọc WAR và, nếu `unpackWARs=true`, quyền tạo/ghi directory exploded tại vị trí được cấu hình. Không nên cấp quyền ghi không cần thiết cho tài khoản người dùng thông thường hoặc mở rộng quyền hệ thống chỉ để giải quyết lỗi deploy.

Một quy trình production an toàn thường tách:

- người/process build và ký artifact;
- người/process chịu trách nhiệm đưa artifact vào nơi triển khai;
- tài khoản chạy Tomcat với quyền tối thiểu;
- vùng dữ liệu ghi lâu dài tách khỏi thư mục ứng dụng.

Đừng cho phép upload của người dùng ghi trực tiếp vào `WEB-INF/classes`, `WEB-INF/lib`, JSP hoặc bất kỳ đường dẫn code có thể thực thi trong web application.

## 13. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và xử lý |
|---|---|---|
| Có `shop.war` nhưng không có `shop/` | `unpackWARs=false` hoặc Context `unpackWAR=false`; cũng có thể deployment chưa thành công | Xem Host/Context configuration và startup log |
| Có `shop/` nhưng WAR mới chưa chạy | Tomcat chưa nhận thay đổi, `autoDeploy=false`, Context XML ưu tiên nguồn khác | Kiểm tra log deployment, `docBase` và checksum |
| Thư mục exploded bị xóa sau restart | Tomcat nhận WAR thay đổi và tạo lại directory | Kiểm tra WAR, `war-tracker`, thời điểm cập nhật |
| Đã sửa file trong `shop/` nhưng lần deploy sau mất | Directory là bản phát sinh từ WAR | Đưa sửa đổi vào source/build rồi deploy WAR mới |
| Ứng dụng không deploy khi copy WAR lúc runtime | `autoDeploy=false` hoặc background processing không hoạt động | Kiểm tra Host flags và phương thức deployment |
| WAR chưa copy xong đã bị Tomcat đọc | Copy trực tiếp vào final path trong appBase | Staging ngoài appBase, đưa artifact hoàn chỉnh vào |
| Có hai Context hoặc tên path sai | Context XML/docBase xung đột với artifact trong appBase | Kiểm tra quy ước tên và nguồn deployment |
| Deploy báo ZIP/JAR lỗi | WAR hỏng, copy thiếu hoặc thiếu quyền đọc | Kiểm tra checksum, `jar tf` và log |
| Giải nén thất bại | Hết dung lượng/inode, permission, filesystem read-only | Kiểm tra `appBase`, quota, OS logs |
| JSP lỗi sau cập nhật | Class JSP/cache cũ, deploy chưa hoàn chỉnh hoặc dependency mismatch | Xem log Jasper, `workDir` và artifact |
| WAR hoạt động ở dev nhưng lỗi production | Thư viện provided thiếu, quyền file hoặc cấu hình môi trường khác | Kiểm tra `WEB-INF/lib`, classloader, JNDI và config |
| Session bị mất sau redeploy | Context được thay thế, Session Manager không khôi phục dữ liệu | Xem chính sách session và chiến lược deploy |
| Thay `META-INF/context.xml` nhưng không có hiệu lực | Descriptor đã copy ra `xmlBase` được dùng ưu tiên | Kiểm tra `copyXML`, external XML và log |
| Còn thư mục cũ sau khi bật unpackWARs=false | Có directory tồn tại độc lập hoặc artifact để lại từ deployment trước | Xác định nguồn deploy thực tế; không xóa khi Tomcat còn dùng |

Khi điều tra, ưu tiên log có timestamp và đường dẫn Context thực tế, thay vì nhìn mỗi tên thư mục. Nếu Tomcat chạy nhiều Host, mỗi Host có thể có `appBase` và `xmlBase` khác nhau.

## 14. Thực hành: quan sát vòng đời bản giải nén

Thực hành trên một Tomcat thử nghiệm độc lập, với WAR `demo.war` đơn giản. Không thử trực tiếp trên production.

### Phần A: chế độ giải nén

1. Kiểm tra `CATALINA_BASE` và xác nhận Host dùng `appBase="webapps"`, `unpackWARs="true"`.
2. Đặt `demo.war` hoàn chỉnh vào `webapps` khi Tomcat đang dừng.
3. Khởi động Tomcat, xem log triển khai và truy cập URL `/demo/`.
4. Quan sát `webapps/demo/`, `WEB-INF/classes`, `WEB-INF/lib` và `META-INF/war-tracker` nếu bản giải nén do Tomcat tạo.
5. Ghi lại checksum WAR và thời điểm deploy.

Ví dụ kiểm tra bằng PowerShell:

~~~powershell
Get-ChildItem -LiteralPath .\webapps -Name
Get-ChildItem -LiteralPath .\webapps\demo -Name
Get-FileHash -LiteralPath .\webapps\demo.war -Algorithm SHA256
~~~

### Phần B: cập nhật WAR

1. Tạo WAR phiên bản B có dấu hiệu nhận biết như endpoint `/version` trả một build ID mới.
2. Dừng Tomcat.
3. Lưu bản WAR A vào nơi backup ngoài `appBase`.
4. Thay `demo.war` bằng WAR B đã kiểm tra checksum.
5. Khởi động Tomcat và quan sát log; xác minh ứng dụng trả build ID B.
6. Kiểm tra nội dung exploded directory có khớp bản B hay không.

Không chỉnh sửa trực tiếp `webapps/demo/` rồi kết luận nó sẽ tồn tại lâu dài.

### Phần C: chạy từ WAR nén

1. Dừng Tomcat và dùng một instance thử nghiệm mới hoặc dọn artifact theo quy trình có kiểm soát.
2. Cấu hình `unpackWARs="false"`.
3. Deploy WAR hoàn chỉnh; xác minh URL và log.
4. Quan sát Tomcat không tạo bản exploded từ WAR trong điều kiện kiểm thử phù hợp.
5. So sánh startup time, số file, filesystem I/O với phần A.

Nếu đổi cờ trên instance đã có directory exploded cũ, cần xác định rõ nó đang là deployment resource nào trước khi diễn giải kết quả. Một directory để lại từ lần deploy trước không chứng minh Tomcat vừa giải nén WAR khi `unpackWARs=false`.

## 15. Checklist quản lý bản giải nén

- [ ] Đã xác định đúng `CATALINA_BASE`, Host và `appBase` của instance.
- [ ] Đã chọn `unpackWARs` dựa trên yêu cầu vận hành, filesystem và hiệu năng.
- [ ] Đã kiểm tra có Context nào đặt `unpackWAR=false` hay không.
- [ ] Đã xác định cơ chế triển khai: startup, autoDeploy, Manager hoặc orchestration.
- [ ] Đã dùng một nguồn artifact rõ ràng cho mỗi Context và tránh cấu hình `docBase` trùng với `appBase`.
- [ ] Đã thống nhất quy tắc tên `ROOT`, `#` và `##version`.
- [ ] Đã giữ WAR gốc bất biến, có version và checksum được lưu.
- [ ] Đã tách dữ liệu ứng dụng cần lưu lâu dài khỏi `webapps`, `work` và `temp`.
- [ ] Đã xác minh quyền đọc/ghi và dung lượng/inode đủ cho việc giải nén.
- [ ] Đã tránh copy file WAR chưa hoàn tất trực tiếp vào final path khi autoDeploy bật.
- [ ] Đã xác minh Context thực sự nạp artifact mong muốn bằng log, health check và build ID.
- [ ] Đã có kế hoạch xử lý request/session trong reload/redeploy.
- [ ] Đã có bản WAR trước và kế hoạch rollback cả phần dữ liệu/schema liên quan.
- [ ] Đã kiểm tra vị trí Context XML hiệu lực nếu dùng `deployXML` hoặc `copyXML`.
- [ ] Đã ghi nhận chính sách cleanup phiên bản cũ, backup và retention.
- [ ] Đã không sửa hoặc xóa thủ công bản exploded đang được Tomcat quản lý.

## Kết luận

`unpackWARs` quyết định Tomcat có mở rộng WAR thành thư mục ứng dụng trên đĩa hay không. Khi bằng `true`, thư mục giải nén do Tomcat tạo là dữ liệu phát sinh có thể được xóa và dựng lại từ WAR; file `META-INF/war-tracker` hỗ trợ phát hiện WAR thay đổi khi Tomcat không chạy. Khi bằng `false`, Tomcat có thể phục vụ trực tiếp từ WAR nhưng vẫn dùng vùng làm việc tạm và có thể phát sinh chi phí đọc/quét archive.

Để triển khai ổn định, hãy coi WAR đã kiểm tra và version hóa là artifact phát hành, không sửa trực tiếp bản giải nén, hiểu rõ `autoDeploy`/`deployOnStartup` cùng Context XML, và luôn xác minh bản đang chạy bằng log, checksum và health check. Bảo vệ dữ liệu cần lưu bền vững ở vị trí tách khỏi vòng đời triển khai ứng dụng.

## Tài liệu tham khảo

- [Apache Tomcat 11 — The Host Container: unpackWARs và Automatic Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Tomcat Web Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — Automatic Deployment: Use cases](https://tomcat.apache.org/tomcat-11.0-doc/config/automatic-deployment.html)
- [Apache Tomcat 11 — The Context Container: unpackWAR và docBase](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Manager App How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
