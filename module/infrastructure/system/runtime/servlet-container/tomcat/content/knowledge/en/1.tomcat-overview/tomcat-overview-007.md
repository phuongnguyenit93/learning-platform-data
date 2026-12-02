# Một Tomcat phục vụ nhiều ứng dụng và một ứng dụng chạy nhiều instance

Apache Tomcat có thể triển khai nhiều ứng dụng web trong cùng một tiến trình, đồng thời một ứng dụng cũng có thể được triển khai thành nhiều instance Tomcat độc lập. Hai cách tổ chức này giải quyết những nhu cầu khác nhau: cách thứ nhất gom nhiều ứng dụng vào một runtime; cách thứ hai nhân bản runtime của cùng một ứng dụng để tăng khả năng phục vụ, cô lập lỗi và triển khai theo từng nút.

Muốn chọn đúng mô hình, cần phân biệt ba khái niệm: **Tomcat installation** là bộ cài Tomcat, **Tomcat instance** là một runtime đang chạy với cấu hình và tài nguyên riêng, còn **web application** là một ứng dụng được Tomcat quản lý dưới dạng một `Context`. Một instance Tomcat có thể chứa nhiều `Context`; ngược lại, cùng một ứng dụng có thể xuất hiện trong nhiều instance Tomcat.

## 1. Cấu trúc triển khai trong Tomcat

Tomcat nhận kết nối qua `Connector`, chuyển yêu cầu qua `Engine` và `Host`, rồi định tuyến đến `Context` tương ứng. Có thể hình dung cấu trúc thường gặp như sau:

```text
Server
└── Service
    ├── Connector (HTTP/HTTPS)
    └── Engine
        └── Host (ví dụ: localhost hoặc app.example.com)
            ├── Context /catalog
            ├── Context /orders
            └── Context /admin
```

- `Server` là đối tượng gốc quản lý toàn bộ runtime Tomcat.
- `Service` kết nối một nhóm `Connector` với một `Engine`.
- `Connector` lắng nghe cổng mạng và tiếp nhận giao thức như HTTP hoặc HTTPS.
- `Engine` xử lý yêu cầu; bên trong Engine có thể có một hoặc nhiều `Host`.
- `Host` đại diện cho một virtual host, thường được chọn theo tên máy chủ trong HTTP request.
- `Context` đại diện cho một ứng dụng web. Context có đường dẫn riêng, vòng đời riêng và môi trường web riêng.

Trong một `Host`, mỗi Context cần có một context path duy nhất. Ví dụ `/catalog` và `/orders` có thể cùng tồn tại, nhưng hai ứng dụng không thể đồng thời chiếm cùng đường dẫn `/orders` trong cùng Host. Ứng dụng ROOT sử dụng context path rỗng và thường được truy cập tại `/`.

## 2. Một Tomcat phục vụ nhiều ứng dụng

Đây là mô hình triển khai nhiều WAR trong cùng một Tomcat instance. Ví dụ, một máy chủ có thể chạy `catalog.war`, `orders.war` và `admin.war` trong cùng thư mục `webapps`:

```text
$CATALINA_BASE/
├── conf/
│   └── server.xml
├── webapps/
│   ├── catalog.war  -> Context /catalog
│   ├── orders.war   -> Context /orders
│   └── admin.war    -> Context /admin
├── logs/
├── temp/
└── work/
```

Khi cơ chế triển khai tự động được bật, Tomcat có thể phát hiện WAR trong `appBase` (mặc định thường là `webapps`) và tạo Context dựa trên tên ứng dụng. Chẳng hạn, `orders.war` thường được triển khai tại `/orders`. Có thể cấu hình Context bằng descriptor riêng trong `conf/<Engine>/<Host>/`, nhưng nên thống nhất một cách quản lý deployment để tránh cấu hình trùng lặp hoặc khó truy vết.

Khi request `GET /orders/123` đến cổng HTTP, Connector tiếp nhận request, Engine chọn Host, sau đó Tomcat tìm Context `/orders` và chuyển request đến pipeline của ứng dụng đó. Servlet mapping bên trong ứng dụng tiếp tục chọn servlet phù hợp. Ứng dụng `/catalog` và `/admin` được định tuyến theo cùng cơ chế.

Mỗi Context có `ServletContext`, cấu hình, listener, servlet, session manager và web application classloader riêng. Vì vậy, các ứng dụng có thể có thư viện trong `WEB-INF/lib` và cấu hình riêng mà không phải gom tất cả vào một WAR. JNDI cũng có thể được dùng để cấp DataSource hoặc tài nguyên cho từng ứng dụng theo cấu hình Context.

Tuy nhiên, các ứng dụng vẫn dùng chung tiến trình JVM của Tomcat. Chúng chia sẻ heap, garbage collector, CPU, hệ điều hành, Connector, thread pool và nhiều tài nguyên ở cấp server. Nếu một ứng dụng tạo quá nhiều thread, tiêu thụ bộ nhớ lớn hoặc gây áp lực lên database, các ứng dụng còn lại có thể bị ảnh hưởng. Lỗi làm sập JVM cũng khiến tất cả ứng dụng trong instance dừng cùng lúc.

Classloader riêng giúp giảm xung đột thư viện giữa các web application, nhưng không tạo ra ranh giới bảo mật mạnh. Các ứng dụng vẫn ở trong cùng một JVM và cùng quyền của tiến trình hệ điều hành. Không nên coi việc đặt hai tenant hoặc hai ứng dụng không tin cậy vào hai Context là biện pháp cô lập an toàn.

**Khi nào nên dùng:** các ứng dụng có cùng mức độ tin cậy, có nhu cầu vận hành gần nhau, tải vừa phải và chấp nhận dùng chung vòng đời của Tomcat. Mô hình này đơn giản khi quản lý một runtime, một bộ Connector và một điểm giám sát.

## 3. Một ứng dụng chạy nhiều Tomcat instance

Khi cần phục vụ nhiều request hơn, tăng tính sẵn sàng hoặc giới hạn ảnh hưởng khi một nút gặp sự cố, có thể triển khai cùng một phiên bản ứng dụng trên nhiều Tomcat instance. Mỗi instance chạy trong tiến trình JVM riêng, có cấu hình và tài nguyên runtime riêng. Một load balancer hoặc reverse proxy phân phối request đến các nút:

```mermaid
flowchart TB
    U[Client] --> LB[Load balancer / Reverse proxy]
    LB --> T1[Tomcat instance A<br/>Ứng dụng /orders]
    LB --> T2[Tomcat instance B<br/>Ứng dụng /orders]
    LB --> T3[Tomcat instance C<br/>Ứng dụng /orders]
    T1 --> DB[(Database dùng chung)]
    T2 --> DB
    T3 --> DB
    T1 --> S[(Session store / shared storage)]
    T2 --> S
    T3 --> S
```

Các instance thường chạy cùng artifact và cùng phiên bản cấu hình ứng dụng. Ví dụ, ba nút đều triển khai `orders.war` với context path `/orders`. Từ phía client, ứng dụng vẫn có một địa chỉ dịch vụ; load balancer chọn một backend phù hợp cho từng request.

Mỗi instance có JVM, heap, garbage collector, classloader, thread pool, Connector và vòng đời ứng dụng riêng. Nếu JVM của instance A dừng, instance B và C vẫn có thể tiếp tục phục vụ nếu load balancer loại A khỏi nhóm backend. Cách triển khai này cũng hỗ trợ rolling deployment: lần lượt rút từng nút khỏi lưu lượng, cập nhật ứng dụng, kiểm tra health rồi đưa nút trở lại.

### 3.1. Nhiều instance không tự động chia sẻ trạng thái

Các instance độc lập không tự động dùng chung HTTP session, bộ nhớ cache, file tải lên hoặc dữ liệu lưu trên ổ đĩa cục bộ. Một request có thể đến instance A, request kế tiếp đến instance B. Nếu ứng dụng chỉ lưu trạng thái đăng nhập hoặc giỏ hàng trong bộ nhớ của A, B có thể không biết trạng thái đó.

Có một số cách xử lý:

- **Thiết kế stateless:** mỗi request mang đủ thông tin cần thiết; trạng thái nghiệp vụ được lưu ở database hoặc dịch vụ dùng chung. Đây thường là hướng dễ mở rộng nhất.
- **Dùng session store chung:** lưu session ở một hệ thống bên ngoài mà mọi instance đều truy cập được. Cần kiểm tra tính nhất quán, thời hạn session và khả năng chịu lỗi của kho lưu trữ.
- **Session replication của Tomcat:** cấu hình cluster để truyền session giữa các nút. Cách này cần thiết kế mạng, cấu hình cluster và kiểm tra khả năng serialize các thuộc tính session; không tự xuất hiện chỉ vì chạy nhiều Tomcat.
- **Sticky session:** load balancer cố gắng gửi một client về cùng backend. Cách này có thể giảm nhu cầu đồng bộ session, nhưng không thay thế lưu trữ bền vững. Khi nút lỗi hoặc client chuyển backend, session cục bộ có thể mất.

File upload cũng cần được lưu ở vị trí dùng chung như object storage hoặc shared filesystem nếu request sau đó có thể đến nút khác. Cache cục bộ vẫn hữu ích cho hiệu năng, nhưng phải chấp nhận mỗi instance có bản cache riêng và có chiến lược hết hạn hoặc làm mới dữ liệu.

### 3.2. Tính toán tài nguyên theo số instance

Nhân số instance cũng nhân một số giới hạn cấu hình. Nếu mỗi instance có connection pool database tối đa 40 kết nối và triển khai 4 instance, tổng số kết nối tối đa có thể lên đến khoảng 160, chưa tính các ứng dụng hoặc tiến trình khác. Cần tính tổng pool theo toàn bộ backend để không làm database quá tải.

Tương tự, mỗi JVM cần heap và bộ nhớ native riêng; mỗi instance có thread pool và log riêng. Tăng số instance có thể cải thiện khả năng xử lý song song khi máy còn tài nguyên, nhưng cũng có thể làm tăng context switching, áp lực bộ nhớ, số kết nối và chi phí vận hành. Hãy đo tải thực tế và kiểm tra giới hạn CPU, RAM, file descriptor, thread và database trước khi tăng số nút.

## 4. Chạy nhiều Tomcat instance trên cùng một máy

Nhiều instance không nhất thiết phải nằm trên nhiều máy vật lý. Có thể dùng chung bộ cài Tomcat nhưng tạo nhiều `CATALINA_BASE`. Đây là cách tách cấu hình và dữ liệu runtime của từng instance.

- `CATALINA_HOME` trỏ đến thư mục cài đặt chứa binary và thư viện Tomcat dùng chung.
- `CATALINA_BASE` trỏ đến thư mục cấu hình và dữ liệu của một instance cụ thể, thường gồm `conf`, `logs`, `temp`, `webapps`, `work` và có thể có `bin/setenv.sh` hoặc `lib` riêng.

Ví dụ bố trí hai instance cho cùng ứng dụng:

```text
/opt/apache-tomcat/          # CATALINA_HOME dùng chung
├── bin/
├── lib/
└── ...

/srv/tomcat/orders-a/        # CATALINA_BASE của instance A
├── conf/server.xml
├── webapps/orders.war
├── logs/
├── temp/
└── work/

/srv/tomcat/orders-b/        # CATALINA_BASE của instance B
├── conf/server.xml
├── webapps/orders.war
├── logs/
├── temp/
└── work/
```

Có thể khởi động lần lượt như sau trên Linux:

```bash
export CATALINA_HOME=/opt/apache-tomcat

export CATALINA_BASE=/srv/tomcat/orders-a
"$CATALINA_HOME/bin/startup.sh"

export CATALINA_BASE=/srv/tomcat/orders-b
"$CATALINA_HOME/bin/startup.sh"
```

Mỗi `CATALINA_BASE` cần có cấu hình riêng. Nếu hai instance chạy trên cùng máy, các cổng đang lắng nghe phải khác nhau. Ví dụ:

| Cấu hình | Instance A | Instance B |
|---|---:|---:|
| Shutdown port (`Server port`) | 8005 | 8006 |
| HTTP Connector | 8080 | 8081 |
| HTTPS Connector (nếu bật) | 8443 | 8444 |
| AJP Connector (nếu bật) | 8009 | 8010 |

`redirectPort` của HTTP Connector cần trỏ đến cổng HTTPS tương ứng của chính instance đó. Cổng AJP chỉ cần cấu hình nếu kiến trúc thực sự sử dụng AJP; không nên mở thêm giao thức hoặc cổng không cần thiết. Ngoài cổng, cần tách log, thư mục tạm, thư mục work, file PID hoặc cơ chế quản lý tiến trình để các instance không ghi đè lên nhau.

Ví dụ trên tạo hai tiến trình Tomcat trên cùng một máy. Chúng có cấu hình và JVM riêng nhưng vẫn chia sẻ CPU, RAM, đĩa và mạng của máy chủ. Vì vậy, cách này hữu ích để tách vòng đời hoặc cấu hình, nhưng không tạo khả năng chịu lỗi khi cả máy chủ gặp sự cố. Muốn có dự phòng ở cấp máy, cần đặt instance trên các host hoặc vùng lỗi khác nhau.

## 5. Cùng một ứng dụng ở nhiều Context trong một Tomcat

Có một trường hợp dễ nhầm với scale-out: triển khai cùng mã nguồn ứng dụng thành nhiều Context trong cùng một Tomcat, chẳng hạn `orders-a.war` tại `/orders-a` và `orders-b.war` tại `/orders-b`.

Mỗi Context có session, cấu hình web và classloader riêng, nên có thể dùng để kiểm thử hai cấu hình hoặc phục vụ các nhóm người dùng có đường dẫn riêng. Tuy nhiên, cả hai Context vẫn chạy trong cùng JVM, dùng chung Connector và thread pool. Nếu tiến trình Tomcat dừng hoặc JVM cạn bộ nhớ, cả hai đều bị ảnh hưởng. Mô hình này không mang lại mức cô lập tiến trình và khả năng scale-out như hai Tomcat instance độc lập.

Khi triển khai kiểu này, phải bảo đảm context path khác nhau và cấu hình tài nguyên phù hợp cho từng Context. Nếu hai Context cùng kết nối đến một database, cần tính tổng số connection pool của cả hai. Nếu chúng cùng dùng một tài nguyên bên ngoài, cần xem xét xung đột dữ liệu và quyền truy cập.

## 6. So sánh hai mô hình

| Tiêu chí | Nhiều ứng dụng trong một Tomcat | Một ứng dụng trên nhiều Tomcat instance |
|---|---|---|
| Đơn vị triển khai | Nhiều Context/WAR | Nhiều runtime, mỗi runtime triển khai ứng dụng |
| Tiến trình JVM | Thường dùng chung một JVM | Mỗi instance có JVM riêng |
| Connector và thread pool | Dùng chung ở cấp Tomcat | Mỗi instance có cấu hình riêng |
| Session | Riêng theo Context | Không tự chia sẻ giữa các instance |
| Mở rộng tải | Bị giới hạn bởi một runtime | Có thể thêm backend và phân phối request |
| Ảnh hưởng khi JVM dừng | Các ứng dụng trong instance cùng dừng | Có thể tiếp tục trên các instance còn khỏe |
| Vận hành | Ít runtime cần quản lý | Cần load balancer, health check và đồng bộ cấu hình |
| Phù hợp | Ứng dụng tin cậy lẫn nhau, tải vừa phải | Cần scale-out, rolling deployment hoặc cô lập tiến trình |

## 7. Quy trình chọn và vận hành mô hình

Trước khi triển khai, hãy trả lời các câu hỏi sau:

1. Các ứng dụng có cùng mức độ tin cậy và có thể chia sẻ một JVM hay không? Nếu không, hãy tách tiến trình hoặc container.
2. Chúng có cần được nâng cấp, khởi động lại và mở rộng độc lập không? Nếu có, nên tách instance hoặc ít nhất tách đơn vị triển khai.
3. Ứng dụng có lưu session, cache hoặc file trên bộ nhớ và ổ đĩa cục bộ không? Nếu chạy nhiều instance, hãy xác định cách chia sẻ hoặc chấp nhận mất trạng thái khi đổi backend.
4. Tổng connection pool, heap, thread và giới hạn file descriptor có phù hợp với số instance dự kiến không?
5. Load balancer có health check, timeout, giới hạn kết nối và cơ chế loại backend lỗi không? Quy trình triển khai có rút nút khỏi lưu lượng trước khi restart không?

Trong production, nên giám sát cả từng instance và toàn dịch vụ: số request, độ trễ, tỷ lệ lỗi, số thread bận, queue, CPU, heap, garbage collection, kết nối database, session và dung lượng log. Log của mỗi instance cần nhận diện được host, instance và phiên bản ứng dụng để có thể đối chiếu khi request đi qua load balancer.

Khi triển khai nhiều ứng dụng trên một Tomcat, theo dõi tài nguyên ở cấp JVM và từng Context nếu có công cụ hỗ trợ; đặt giới hạn tài nguyên cho ứng dụng và tránh để một ứng dụng chiếm hết thread hoặc heap. Khi chạy nhiều instance, kiểm tra health check sau khi khởi động, thử tình huống một backend dừng, xác nhận request vẫn được phục vụ và kiểm tra session trong lúc chuyển backend.

## 8. Những nhầm lẫn thường gặp

- **Nhiều WAR đồng nghĩa nhiều Tomcat:** không đúng. Nhiều WAR trong cùng `webapps` thường là nhiều Context trong một Tomcat instance và cùng JVM.
- **Mỗi Context là một ranh giới bảo mật:** không đúng. Classloader và cấu hình web riêng không thay thế cô lập ở cấp tiến trình hoặc hệ điều hành.
- **Chạy cùng WAR trên nhiều instance thì session tự đồng bộ:** không đúng. Cần stateless design, session store, cluster replication hoặc sticky session tùy yêu cầu.
- **Dùng nhiều `CATALINA_BASE` là đã có dự phòng máy chủ:** chưa đủ. Các instance trên cùng host vẫn phụ thuộc cùng phần cứng và hệ điều hành.
- **Tăng instance luôn làm hệ thống nhanh hơn:** không đúng nếu nút nghẽn nằm ở database, bộ nhớ, I/O hoặc dịch vụ dùng chung. Cần đo và tính tổng tài nguyên trước khi mở rộng.
- **Có thể dùng chung thư mục runtime cho nhiều instance:** không nên. Mỗi instance cần vùng cấu hình, log, temp, work và appBase riêng; nếu không, các tiến trình có thể xung đột hoặc ghi đè dữ liệu.

## Kết luận

Một Tomcat instance phù hợp để phục vụ nhiều ứng dụng khi chúng có thể chia sẻ JVM, Connector và vòng đời vận hành. Nhiều Tomcat instance phù hợp khi cần nhân bản cùng một ứng dụng để phân phối tải, triển khai cuốn chiếu và giảm ảnh hưởng khi một tiến trình gặp lỗi. Quyết định quan trọng nằm ở ranh giới cô lập, trạng thái ứng dụng, giới hạn tài nguyên và cách vận hành; số lượng WAR hoặc số lượng thư mục triển khai tự nó không cho biết hệ thống đang có bao nhiêu runtime độc lập.
