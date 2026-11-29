# Security constraint trong web.xml

Một ứng dụng web Java thường có cả tài nguyên công khai và những URL chỉ dành cho người dùng đã xác thực hoặc có vai trò phù hợp. Nếu chỉ kiểm tra quyền trong từng servlet, lập trình viên rất dễ bỏ sót một endpoint, một HTTP method, một JSP hoặc một đường dẫn mới được bổ sung. **Security constraint** trong WEB-INF/web.xml cho phép khai báo chính sách bảo vệ URL ở tầng Servlet container: Tomcat xem xét URL, HTTP method, yêu cầu xác thực, vai trò và mức bảo vệ kết nối trước khi chuyển request vào ứng dụng.

Security constraint là cơ chế **declarative security** trong Jakarta Servlet, không phải một thư viện phân quyền riêng của Tomcat. Tomcat triển khai các quy tắc đó và liên kết chúng với cơ chế xác thực do login-config chỉ định, cùng Realm cung cấp thông tin tài khoản/vai trò. Quy tắc có thể áp dụng cho servlet, JSP, tài nguyên tĩnh hoặc endpoint được định tuyến qua một servlet chung; điều quan trọng là URL pattern và method thực sự khớp request.

Bài học thuộc chương **Xác thực và phân quyền** của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Trong phạm vi vận hành Apache Tomcat như servlet container Java, người học cần nối kiến thức về Context, connector, vòng đời Servlet, WAR, classloader và TLS với thiết kế bảo vệ tài nguyên, logging, triển khai và xử lý sự cố production.

Mục tiêu sau bài học: đọc và viết security-constraint đúng cấu trúc; phân biệt yêu cầu xác thực, kiểm tra vai trò và yêu cầu HTTPS; tránh HTTP method chưa được bảo vệ; hiểu mối liên hệ với Tomcat Realm; kiểm thử quyền truy cập một cách có hệ thống.

## 1. Security constraint nằm ở đâu trong kiến trúc?

Một URL như /inventory/admin/reports có thể được xử lý theo chuỗi:

~~~text
Client
  |
  | HTTP(S)
  v
Reverse proxy / Load balancer (nếu có)
  |
  v
Tomcat Connector
  |
  v
Engine -> Host -> Context /inventory
  |
  v
Security constraints của Context
  |-- URL pattern + HTTP method có được bảo vệ không?
  |-- Transport có đáp ứng yêu cầu không?
  |-- Người dùng đã xác thực chưa?
  |-- Principal có role phù hợp không?
  |
  v
Filter chain -> Servlet / JSP / static resource
  |
  v
HTTP response
~~~

Sơ đồ mang tính khái niệm: quá trình nhận dạng tài nguyên, xác thực, điều hướng sang HTTPS và các callback của container có thể khác về chi tiết theo loại authentication/connector. Điểm cốt lõi là security constraint do container thực thi, không phụ thuộc vào việc mỗi servlet tự gọi một hàm kiểm tra role.

Các thành phần liên quan:

| Thành phần | Trách nhiệm |
|---|---|
| WEB-INF/web.xml | Khai báo URL pattern, HTTP method, vai trò, transport guarantee và login-config |
| Security constraint | Liên kết tài nguyên với chính sách truy cập |
| Authenticator của Tomcat | Thực hiện cơ chế xác thực BASIC, FORM, CLIENT-CERT hoặc cơ chế được hỗ trợ |
| Realm | Xác nhận identity và ánh xạ người dùng đến role phù hợp |
| Connector/TLS | Tiếp nhận HTTP hoặc HTTPS; có thể chuyển hướng sang secure connector |
| Ứng dụng/Filter | Thực hiện logic nghiệp vụ, kiểm tra quyền chi tiết đến từng đối tượng và các bảo vệ bổ sung |

Security constraint không tạo tài khoản người dùng, không lưu password và không tự cấp role. Nó định nghĩa chính sách mà Tomcat dùng khi đánh giá một request.

## 2. Cấu trúc security-constraint trong web.xml

Một security-constraint gồm những thành phần chính:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Protected resources</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>

    <auth-constraint>
        <role-name>ADMIN</role-name>
    </auth-constraint>

    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>
~~~

| Phần tử | Chức năng | Bắt buộc trong mỗi constraint? |
|---|---|---|
| security-constraint | Khối gắn chính sách với tài nguyên | Có |
| web-resource-collection | Chọn URL và HTTP method cần áp dụng | Có ít nhất một collection |
| web-resource-name | Tên mô tả tập tài nguyên | Có trong collection |
| url-pattern | Đường dẫn tương đối với Context cần bảo vệ | Có ít nhất một pattern trong collection |
| http-method / http-method-omission | Lọc theo phương thức HTTP | Không; bỏ cả hai thì áp dụng mọi method |
| auth-constraint | Yêu cầu quyền truy cập theo role hoặc chặn hoàn toàn | Không; bỏ đi nghĩa là không áp điều kiện xác thực/role từ constraint đó |
| user-data-constraint | Yêu cầu transport NONE, INTEGRAL hoặc CONFIDENTIAL | Không; bỏ đi nghĩa là không áp bảo đảm transport từ constraint đó |

Trong một security-constraint có thể có nhiều web-resource-collection. Tuy nhiên, khi chính sách khác nhau cho nhiều URL, nên tách khối constraint thành những khối dễ hiểu và dễ kiểm thử hơn.

### 2.1. Ví dụ đầy đủ: chỉ ADMIN truy cập /admin/*

Với Tomcat 10.1 (Jakarta Servlet 6.0), một WEB-INF/web.xml tối giản:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/jakartaee
        https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Admin area</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
        </web-resource-collection>

        <auth-constraint>
            <role-name>ADMIN</role-name>
        </auth-constraint>

        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Inventory Admin</realm-name>
    </login-config>

    <security-role>
        <role-name>ADMIN</role-name>
    </security-role>
</web-app>
~~~

Trong ví dụ này, request đến /inventory/admin/reports được Tomcat bảo vệ nếu WAR có context path /inventory:

- Mọi HTTP method khớp /admin/* đều chịu constraint vì không khai báo http-method.
- Người dùng phải được xác thực và có role ADMIN.
- Kết nối phải đáp ứng yêu cầu CONFIDENTIAL.
- BASIC là cơ chế challenge/đăng nhập qua HTTP.
- Role ADMIN phải được gán cho principal qua Realm hoặc cơ chế xác thực tương ứng.

**Lưu ý:** realm-name trong login-config là tên realm hiển thị hoặc tên miền xác thực theo cơ chế HTTP; nó **không** trực tiếp chỉ định tên class hoặc vị trí cấu hình Tomcat Realm. Realm thực tế được cấu hình ở tầng Engine/Host/Context theo kiến trúc hệ thống.

### 2.2. Phạm vi của một web.xml

WEB-INF/web.xml nằm trong một web application. Nó không tự bảo vệ các URL thuộc ứng dụng khác trên cùng Tomcat instance.

Ví dụ:

~~~text
Tomcat
├── Context /inventory
│   └── WEB-INF/web.xml  -> bảo vệ /admin/*
└── Context /portal
    └── WEB-INF/web.xml  -> chính sách độc lập
~~~

URL pattern /admin/* trong web.xml của Inventory ứng với /inventory/admin/* trên HTTP, không phải /admin/* tại root server và cũng không phải /portal/admin/*. Không thêm context path /inventory vào url-pattern trừ khi đó thực sự là một phần đường dẫn bên trong ứng dụng.

## 3. web-resource-collection: URL nào được bảo vệ?

web-resource-collection mô tả tập tài nguyên HTTP chịu constraint. Container đối chiếu URL pattern và HTTP method để xác định request có thuộc tập đó không.

Các dạng URL pattern quen thuộc:

| Pattern | Ý nghĩa thường dùng | Ví dụ |
|---|---|---|
| /admin/* | Nhánh URL bắt đầu từ /admin theo quy tắc path-prefix mapping | /admin/reports, /admin/users |
| /reports/export | Một đường dẫn chính xác | /reports/export |
| *.jsp | Các URL có phần mở rộng .jsp theo quy tắc extension mapping | /views/status.jsp |
| /* | Phạm vi rộng của ứng dụng | /, /api/orders, /admin |

Pattern cần tuân theo ngữ nghĩa URL mapping của Servlet, **không phải biểu thức chính quy**. Một pattern kiểu /admin/** hoặc /admin/[0-9]+ không tự có nghĩa như Ant matcher hoặc regex trong một framework.

### 3.1. Context path, path parameter và URL normalization

Tomcat áp security constraint lên URL theo quy tắc mapping/normalization của Servlet container. Reverse proxy có thể xử lý URL khác Tomcat, đặc biệt với encoded path, path parameter hoặc ký tự bất thường. Nếu proxy có rule chặn URL riêng nhưng Tomcat hiểu một đường dẫn tương đương khác, có thể phát sinh policy mismatch.

Với ứng dụng nhạy cảm:

- Đặt constraint trong Tomcat cho tài nguyên nội bộ thay vì chỉ dựa vào rule của proxy.
- Đồng nhất cách proxy và Tomcat chuyển tiếp đường dẫn, path parameter và encoding.
- Kiểm thử path dễ nhầm: slash, dấu chấm, encoded segment và pathInfo.
- Không cho phép upload hoặc static file path tùy ý vượt ra ngoài tập URL đã thiết kế.

### 3.2. URL pattern không thay thế phân quyền dữ liệu

Constraint /api/orders/* có thể yêu cầu role USER, nhưng không xác nhận người dùng A có quyền xem đơn hàng của người B. Quyền theo object/tenant/resource ID vẫn phải được kiểm tra trong tầng nghiệp vụ hoặc một policy engine đáng tin cậy.

Khai báo role ở URL là một lớp bảo vệ, không giải quyết toàn bộ vấn đề IDOR hoặc multi-tenant authorization.

## 4. Auth-constraint: ba trạng thái không được nhầm

Một lỗi cấu hình nghiêm trọng là coi bỏ auth-constraint và khai báo auth-constraint rỗng là cùng một hành vi.

| Cấu hình | Ý nghĩa |
|---|---|
| Không có auth-constraint | Constraint này không yêu cầu xác thực/role; có thể chỉ yêu cầu transport |
| Có auth-constraint nhưng không chứa role-name | Không cho ai truy cập tài nguyên tương ứng; access precluded |
| Có auth-constraint chứa role-name | Chỉ cho principal có role phù hợp (hoặc theo special role) truy cập |

### 4.1. Không có auth-constraint

Ví dụ chỉ bắt buộc HTTPS:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Public HTTPS</web-resource-name>
        <url-pattern>/public/*</url-pattern>
    </web-resource-collection>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>
~~~

Đây **không** phải chính sách yêu cầu đăng nhập. Tài nguyên vẫn có thể truy cập không cần xác thực, miễn đáp ứng yêu cầu transport.

### 4.2. Auth-constraint rỗng: chặn mọi truy cập

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Internal only</web-resource-name>
        <url-pattern>/internal/*</url-pattern>
    </web-resource-collection>
    <auth-constraint />
</security-constraint>
~~~

Theo Servlet specification, auth-constraint không chứa role-name có nghĩa không một người dùng nào được phép truy cập những request thuộc constraint đó. Kết quả điển hình là HTTP 403, kể cả khi client đã xác thực thành công và có các role khác.

Đây có thể là cách khóa một nhánh URL hoàn toàn, nhưng đừng dùng khi mục đích là “mọi người đã đăng nhập được truy cập”.

### 4.3. Auth-constraint có role-name

~~~xml
<auth-constraint>
    <role-name>ADMIN</role-name>
    <role-name>SUPPORT</role-name>
</auth-constraint>
~~~

Principal chỉ cần có ít nhất một trong các role được phép. Một tài khoản không có ADMIN hoặc SUPPORT bị từ chối dù username/password đúng.

### 4.4. Ý nghĩa đặc biệt của * và **

Servlet specification quy định hai role-name đặc biệt:

- **\***: đại diện tập các security role được khai báo trong ứng dụng. Không có nghĩa “mọi người trên Internet”, và theo cấu hình mặc định tuân chuẩn của Tomcat không đơn giản là mọi tài khoản đã đăng nhập.
- **\*\***: đại diện cho **mọi người dùng đã xác thực**, không phụ thuộc role, theo quy tắc của Servlet specification.

Ví dụ chỉ cần xác thực:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Authenticated API</web-resource-name>
        <url-pattern>/account/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>**</role-name>
    </auth-constraint>
</security-constraint>
~~~

Không cố ý khai báo application security-role có tên ** nếu muốn dùng ngữ nghĩa đặc biệt “any authenticated user”; trường hợp khai báo một role thực sự mang tên đó có các quy tắc riêng. Khi kiểm thử, phân biệt anonymous, authenticated no-role và authenticated with-role.

Tomcat Realm có thuộc tính mở rộng như allRolesMode cho việc diễn giải wildcard *, nhưng thay đổi đó là quyết định đặc thù của Tomcat. Muốn cấu hình có thể mang sang container khác, nên tuân theo ngữ nghĩa trong Servlet specification.

## 5. HTTP method: tránh lộ những đường đi chưa được bảo vệ

Một security-constraint bảo vệ cặp **URL pattern + HTTP method**. Nếu không khai báo http-method hay http-method-omission trong web-resource-collection, constraint áp dụng cho **mọi HTTP method**, kể cả những method mở rộng mà container có thể nhận diện.

Đây thường là lựa chọn an toàn và dễ hiểu nhất nếu toàn bộ nhánh URL có cùng chính sách:

~~~xml
<web-resource-collection>
    <web-resource-name>Private API</web-resource-name>
    <url-pattern>/api/private/*</url-pattern>
</web-resource-collection>
~~~

### 5.1. Chỉ liệt kê GET là một lỗi phổ biến

Ví dụ:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Reports GET</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
        <http-method>GET</http-method>
    </web-resource-collection>
    <auth-constraint>
        <role-name>REPORTER</role-name>
    </auth-constraint>
</security-constraint>
~~~

Constraint này **chỉ bảo vệ GET** ở pattern đã nêu. Nếu không có constraint khác, các phương thức POST, PUT, DELETE, HEAD, OPTIONS hoặc method mở rộng có thể trở thành **uncovered HTTP methods**.

Không dựa vào giả định “servlet chỉ viết doGet nên HEAD chắc chắn cũng được bảo vệ”: đối chiếu security constraint theo HTTP method là một bước riêng, còn HttpServlet có thể hỗ trợ HEAD theo cơ chế xử lý doGet. Việc không bảo vệ HEAD có thể tạo hành vi khác dự kiến.

### 5.2. http-method-omission là gì?

http-method-omission có nghĩa là constraint áp dụng cho tất cả phương thức **ngoại trừ** method được nêu.

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Block writes</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
        <http-method-omission>GET</http-method-omission>
    </web-resource-collection>
    <auth-constraint />
</security-constraint>
~~~

Ví dụ trên chặn mọi method khác GET, nhưng **GET không được constraint này bảo vệ**. Nếu GET cần xác thực, phải có constraint khác áp dụng cho GET. Tránh trộn http-method và http-method-omission trong cùng web-resource-collection; hãy chia các collection/constraint theo ngữ nghĩa mà schema hỗ trợ.

### 5.3. deny-uncovered-http-methods

Servlet specification hỗ trợ phần tử cấp web-app:

~~~xml
<deny-uncovered-http-methods />
~~~

Khi cờ này được đặt, những method không được bảo vệ bởi các constraint kết hợp tại một URL pattern đã bị constrain sẽ bị container từ chối với HTTP 403.

**Quan trọng:** cờ này không biến mọi URL công khai của ứng dụng thành URL cần xác thực. Nó chỉ giúp từ chối các method bị bỏ trống trong chính sách của các URL pattern có constraint. Không coi nó là giải pháp thay cho việc thiết kế chính sách rõ ràng.

Ví dụ mong muốn cho /reports/*:

| Method | Chính sách dự kiến |
|---|---|
| GET | Role REPORTER |
| HEAD | Role REPORTER hoặc policy riêng nhất quán |
| POST | Chặn nếu không hỗ trợ |
| PUT / PATCH / DELETE | Chặn nếu không hỗ trợ |
| OPTIONS | Đánh giá xử lý CORS/preflight và chính sách rõ ràng |
| Method khác | Chặn nếu không được thiết kế hỗ trợ |

Cách đơn giản hơn trong nhiều hệ thống là bảo vệ **mọi method** của nhánh /reports/* theo role, rồi để servlet/filter/router từ chối phương thức không hỗ trợ. Nếu cần policy khác nhau theo method, hãy khai báo đầy đủ các trường hợp và thử nghiệm với method thật.

### 5.4. Những gì cần kiểm thử

- GET có bị yêu cầu đăng nhập khi chưa có principal không?
- HEAD có cùng chính sách mà ứng dụng mong muốn không?
- POST/PUT/PATCH/DELETE có bị chặn khi không có role phù hợp không?
- OPTIONS có bị ảnh hưởng đến CORS preflight không?
- Các method không hỗ trợ trả kết quả phù hợp 403/405/501 tùy rule và tầng xử lý không?

Không dùng 405 (Method Not Allowed) như bằng chứng rằng security-constraint đã hoạt động. 405 có thể chỉ là servlet/router không có handler cho method đó; nếu sau này có handler mới, phương thức vốn uncovered có thể bị lộ.

## 6. Nhiều constraint trùng URL: quy tắc kết hợp

Một web application có thể định nghĩa nhiều security-constraint chồng lấn. Đặc tả Servlet có quy tắc **combining constraints** cho một cặp URL pattern và HTTP method. Đừng giả định container đơn giản chọn block cuối trong web.xml.

Những điểm cần nhớ khi nhiều constraint áp dụng cho cùng pattern/method:

- Các role được phép từ những auth-constraint chứa role thường được **hợp** với nhau.
- Nếu một constraint không có auth-constraint, tổ hợp trong tình huống được đặc tả có thể cho phép truy cập **không xác thực**; đừng nghĩ thêm role ở block khác luôn thu hẹp được.
- Nếu có auth-constraint **rỗng** áp dụng, nó có thể áp đặt nghĩa deny-all trong tổ hợp.
- Role đặc biệt ** có thể làm điều kiện role trở thành “bất kỳ người dùng đã xác thực”.
- User-data-constraint cũng được kết hợp theo quy tắc của Servlet specification, không phải luôn “constraint nghiêm ngặt nhất thắng”.
- Khi nhiều URL pattern khác nhau cùng có vẻ khớp một request, phải xét quy tắc URL pattern **best match** trước khi đánh giá policy của pattern đó.

Ví dụ hai constraint độc lập trên cùng /reports/*:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Reports for auditors</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>AUDITOR</role-name>
    </auth-constraint>
</security-constraint>

<security-constraint>
    <web-resource-collection>
        <web-resource-name>Reports for admins</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>ADMIN</role-name>
    </auth-constraint>
</security-constraint>
~~~

Với pattern và method cùng áp dụng, tập role được phép gồm AUDITOR **hoặc** ADMIN, không phải yêu cầu đồng thời cả hai role.

Nếu chính sách thực sự cần điều kiện AND của nhiều quyền, ownership, tenant hoặc trạng thái nghiệp vụ, phải thực hiện ở tầng phân quyền ứng dụng phù hợp. web.xml chỉ biểu diễn những constraint mà Servlet specification hỗ trợ.

Một cấu hình có nhiều pattern chồng lấn cần được kiểm tra cả case “best match” và case method coverage. Thực tế production nên giảm sự chồng lấn không cần thiết để người vận hành đọc cấu hình và dự đoán quyền truy cập dễ hơn.

## 7. User-data-constraint: bảo vệ đường truyền

user-data-constraint không quyết định ai được phép truy cập. Nó mô tả mức bảo đảm cho **kênh truyền dữ liệu**.

~~~xml
<user-data-constraint>
    <transport-guarantee>CONFIDENTIAL</transport-guarantee>
</user-data-constraint>
~~~

Ba giá trị:

| Giá trị | Ý nghĩa đặc tả | Cách hiểu khi vận hành Tomcat |
|---|---|---|
| NONE | Không yêu cầu bảo đảm transport đặc biệt | Có thể chấp nhận HTTP thường |
| INTEGRAL | Yêu cầu bảo đảm tính toàn vẹn trong truyền tải | Thường cần secure transport theo triển khai |
| CONFIDENTIAL | Yêu cầu bảo mật nội dung khi truyền tải | Thường yêu cầu HTTPS/TLS |

INTEGRAL và CONFIDENTIAL không thay thế xác thực người dùng hoặc kiểm tra role. Một URL công khai cũng có thể bắt buộc HTTPS để bảo vệ cookie và dữ liệu truyền tải.

### 7.1. Chuyển hướng từ HTTP sang HTTPS

Với Tomcat trực tiếp nhận HTTP và HTTPS, có thể cấu hình hai connector theo topology thực tế:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    redirectPort="8443" />

<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig>
        <Certificate
            certificateFile="conf/server.crt"
            certificateKeyFile="conf/server.key"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

Ví dụ chỉ thể hiện vị trí các thuộc tính liên quan; certificate, private key, TLS protocol, cipher và quyền file phải được cấu hình thực tế theo hướng dẫn TLS của Tomcat. Không đưa private key vào repository.

Khi request tới HTTP Connector khớp một security-constraint yêu cầu secure transport, Tomcat có thể chuyển hướng sang port redirectPort. Nếu cổng HTTPS không hoạt động hoặc DNS/proxy mapping sai, client sẽ không truy cập được. Đừng coi redirectPort là cách “bật HTTPS”: nó chỉ chỉ định cổng đích cho điều hướng trong trường hợp tương ứng.

### 7.2. TLS kết thúc tại reverse proxy

Một topology phổ biến:

~~~text
Browser -- HTTPS --> Reverse proxy -- HTTP nội bộ --> Tomcat
~~~

Trong mô hình này, Tomcat có thể nhìn request upstream là HTTP mặc dù browser đã kết nối HTTPS tới proxy. Nếu Tomcat vẫn đánh giá request là không secure, constraint CONFIDENTIAL có thể tạo redirect loop hoặc redirect về cổng/hostname sai.

Hãy thiết kế rõ cách truyền thông tin scheme/host gốc từ **proxy đáng tin cậy** đến Tomcat. Các cơ chế có thể liên quan đến connector proxy settings, RemoteIpValve hoặc việc tách connector nhận traffic secure/insecure. Chỉ tin forwarded headers từ địa chỉ proxy được phép; đừng để client Internet tự giả mạo X-Forwarded-Proto và khiến Tomcat coi một request thường là secure.

Bên cạnh đó:

- Kênh proxy–Tomcat phải được giới hạn mạng hoặc bảo vệ TLS/mTLS theo yêu cầu.
- Backend Connector không nên bị truy cập trực tiếp từ Internet để bỏ qua lớp proxy.
- Các redirect phải được kiểm tra bằng hostname public, không chỉ localhost.
- Cookie session phải có thuộc tính Secure/HttpOnly phù hợp và được xử lý nhất quán với TLS termination.
- Rule ở reverse proxy và constraint ở Tomcat cần có cùng cách hiểu URL/normalization.

### 7.3. CONFIDENTIAL không thay thế những biện pháp khác

HTTPS bảo vệ dữ liệu khi truyền, nhưng không ngăn người dùng đã xác thực truy cập dữ liệu của người khác, không tự chống CSRF/XSS và không thay thế cấu hình session cookie an toàn. Cần kết hợp phân quyền nghiệp vụ, validation, CSRF protection, session management và logging.

## 8. login-config: Tomcat xác thực người dùng bằng cách nào?

login-config chỉ định cơ chế **authentication** cho container-managed security của ứng dụng. Các cơ chế tiêu biểu:

| auth-method | Đặc điểm | Lưu ý |
|---|---|---|
| BASIC | HTTP Authorization header và challenge WWW-Authenticate | Chỉ sử dụng qua HTTPS trên mạng không tin cậy; client có thể gửi credential mỗi request |
| FORM | Form HTML với action j_security_check và session | Cần thiết kế trang đăng nhập/lỗi, cookie và CSRF protection cho hành động nghiệp vụ |
| CLIENT-CERT | Xác thực bằng chứng thư client qua TLS | Cần cấu hình client certificate validation và ánh xạ principal/role |
| DIGEST | HTTP Digest authentication | Khả năng hỗ trợ/client và mức độ an toàn cần được cân nhắc; không ưu tiên cho thiết kế mới |

Tomcat có thể hỗ trợ các cách xác thực khác qua Valve/Authenticator/SSO hoặc framework bên ngoài. Những cơ chế đó không đồng nghĩa web.xml tự xử lý OAuth2/OIDC bearer token; cần có giải pháp integration riêng.

### 8.1. BASIC authentication

~~~xml
<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Inventory Protected Area</realm-name>
</login-config>
~~~

Khi truy cập URL được bảo vệ mà chưa có credential, container thường trả HTTP 401 cùng WWW-Authenticate challenge. Người dùng đã xác thực nhưng thiếu role cần thiết thường nhận HTTP 403. Dùng HTTPS vì BASIC mã hóa credential theo định dạng vận chuyển, không mã hóa bí mật thay cho TLS.

### 8.2. FORM authentication

Trong web.xml:

~~~xml
<login-config>
    <auth-method>FORM</auth-method>
    <form-login-config>
        <form-login-page>/login.jsp</form-login-page>
        <form-error-page>/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>
~~~

Một trang login.jsp tối giản đặt tại **root của Context**:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<!DOCTYPE html>
<html lang="vi">
<head><meta charset="UTF-8"><title>Đăng nhập</title></head>
<body>
  <form method="post" action="j_security_check">
    <label>Tài khoản
      <input type="text" name="j_username" autocomplete="username">
    </label>
    <label>Mật khẩu
      <input type="password" name="j_password"
             autocomplete="current-password">
    </label>
    <button type="submit">Đăng nhập</button>
  </form>
</body>
</html>
~~~

Form sử dụng các tên trường j_username và j_password mà container mong đợi. Với trang login.jsp đặt ở root, action tương đối j_security_check giải quyết trong Context tương ứng; nếu đổi vị trí trang, hãy xây dựng URL submit theo context path chính xác. Form ví dụ chỉ minh họa cơ chế đăng nhập, không phải mẫu giao diện production hoàn chỉnh.

**Tránh bảo vệ trang login và error page bằng cùng constraint bắt buộc đăng nhập**, gây vòng lặp. Hai trang này cần có thể phục vụ khi người dùng chưa xác thực. Tuy vậy, không được cho phép trang login ghi thông tin nhạy cảm ra log hoặc đi qua HTTP thường.

Với FORM auth, status/redirect tùy bước đăng nhập và trạng thái session có thể khác BASIC: không áp tiêu chí “mọi request chưa login phải trả 401” cho FORM. Hãy kiểm tra chuyển hướng tới login page, submit credential, quay lại URL đã yêu cầu và trạng thái 403 cho người thiếu quyền.

## 9. security-role và Tomcat Realm

security-role khai báo **vai trò logic của ứng dụng**:

~~~xml
<security-role>
    <description>Người quản trị Inventory</description>
    <role-name>ADMIN</role-name>
</security-role>

<security-role>
    <description>Người xem báo cáo</description>
    <role-name>REPORTER</role-name>
</security-role>
~~~

Nó **không** tạo ra tài khoản ADMIN hoặc REPORTER. Tomcat cần một Realm hoặc cơ chế tương đương để xác thực identity và ánh xạ các role.

### 9.1. Realm là gì?

Realm trong Tomcat là thành phần tích hợp với nguồn danh tính/vai trò, chẳng hạn user database, JDBC/DataSource, LDAP/JNDI hoặc cơ chế tùy chỉnh. Realm có thể đặt ở phạm vi Engine, Host hoặc Context tùy nhu cầu chia sẻ và cô lập.

Ví dụ mang tính cấu trúc:

~~~xml
<Realm className="org.apache.catalina.realm.UserDatabaseRealm"
       resourceName="UserDatabase" />
~~~

Ví dụ này chỉ minh họa loại Realm; UserDatabase Resource phải tồn tại và được cấu hình đúng trong Tomcat nếu sử dụng. Với production, thường cần hệ thống danh tính có chính sách mật khẩu, rotation, phân quyền và audit được quản lý tập trung.

Không coi file tomcat-users.xml chứa tài khoản mẫu là cơ sở xác thực production mặc định. Không ghi credential thật vào lesson, log, source repository hoặc command line khi kiểm thử.

### 9.2. Role phải khớp chính xác

Nếu security-constraint yêu cầu ADMIN nhưng Realm chỉ cấp role admin hoặc MANAGER, người dùng có thể xác thực thành công mà vẫn bị từ chối 403. Role name cần thống nhất theo hợp đồng ứng dụng, đồng thời mapping principal-to-role phải được kiểm tra ở runtime.

Khi debug, kiểm tra:

1. Request có principal đã xác thực hay chưa?
2. Principal thuộc Realm/identity provider nào?
3. Realm gán những role nào cho principal?
4. Role-name trong web.xml có khớp không?
5. Có mapping group-to-role hoặc security-role-ref làm thay đổi tên gọi không?

### 9.3. security-role-ref và isUserInRole

Trong servlet code, có thể kiểm tra:

~~~java
Principal user = request.getUserPrincipal();
boolean allowed = request.isUserInRole("REPORT_VIEWER");
~~~

Để ánh xạ role alias REPORT_VIEWER của một servlet sang application role REPORTER, khai báo trong phần tử servlet:

~~~xml
<servlet>
    <servlet-name>ReportServlet</servlet-name>
    <servlet-class>com.example.inventory.ReportServlet</servlet-class>
    <security-role-ref>
        <role-name>REPORT_VIEWER</role-name>
        <role-link>REPORTER</role-link>
    </security-role-ref>
</servlet>
~~~

Role reference được dùng để liên kết role mà mã servlet gọi với role logic được triển khai. Nó không phải cơ chế tự động biến một người dùng không có quyền thành ADMIN. Với kiểm tra ở lớp nghiệp vụ hoặc framework khác, phải hiểu rõ context và mapping role mà framework áp dụng.

## 10. Security constraint và @ServletSecurity

Servlet API cũng hỗ trợ bảo mật khai báo bằng annotation @ServletSecurity hoặc cấu hình programmatic ServletRegistration.setServletSecurity. Những cách này có quan hệ với security-constraint trong web.xml.

Ví dụ:

~~~java
import jakarta.servlet.annotation.HttpConstraint;
import jakarta.servlet.annotation.ServletSecurity;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/reports/export")
@ServletSecurity(
    @HttpConstraint(rolesAllowed = {"REPORTER"})
)
public class ExportReportServlet extends HttpServlet {
    // Implement HTTP handlers.
}
~~~

Điểm cần lưu ý:

- Annotation không thay thế ngữ nghĩa của URL pattern và HTTP method.
- Constraint trong deployment descriptor có quyền ưu tiên đối với các pattern được mô tả chính xác theo quy tắc của Servlet specification; không suy luận rằng annotation luôn ghi đè web.xml.
- Nếu có security constraint thuộc cả web.xml, annotation và framework, phải xác định policy hiệu lực chứ không chỉ nhìn một file.
- Annotation có thể gắn với servlet mapping cụ thể; policy bảo vệ thêm đường dẫn khác cần được khai báo đầy đủ.

Trong môi trường nhiều framework, nên chọn rõ nơi sở hữu chính sách truy cập cấp URL. Đừng tạo ba bộ rule trùng nhau nhưng không nhất quán rồi giả định chúng sẽ tự hợp nhất theo cách an toàn.

## 11. Container-managed security và Spring Security/API gateway

Ứng dụng Spring MVC, Jakarta Faces hoặc REST framework có thể thêm lớp authentication/authorization ở Filter hoặc security middleware riêng. Mối quan hệ với web.xml cần được thiết kế có chủ đích.

### 11.1. Khi nào ưu tiên security-constraint?

Security-constraint phù hợp khi:

- Ứng dụng sử dụng container-managed BASIC/FORM/CLIENT-CERT.
- Muốn có policy URL/role khai báo tại Servlet deployment descriptor.
- Phần lớn endpoint cần quy tắc role đơn giản và thống nhất.
- JSP/servlet cũ dùng Realm và request.isUserInRole.
- Muốn thêm một lớp bảo vệ ở container cho những đường dẫn không nên phơi bày.

### 11.2. Khi nào cần cơ chế ứng dụng?

Các tình huống thường đòi hỏi giải pháp khác hoặc bổ sung:

- OAuth2/OIDC, JWT bearer token hoặc API key do framework xử lý.
- Quyền động theo đơn hàng, tenant, project hoặc trạng thái dữ liệu.
- Attribute-based access control và policy theo domain.
- Xác thực đa yếu tố, risk-based access hoặc session federation.
- API có quy tắc authorization riêng cho từng thao tác nghiệp vụ.

**Không giả định** Realm của Tomcat tự nhận JWT hợp lệ chỉ vì Spring Security đã kiểm tra bearer token. Container security và framework security có thể sử dụng hai nguồn principal/role khác nhau. Nếu cần phối hợp, phải thiết kế và kiểm thử cách chuyển identity giữa các lớp đó.

### 11.3. Defense in depth nhưng không mâu thuẫn

Một kiến trúc có thể có:

~~~text
CDN / Reverse proxy: TLS, WAF, rate limit
        |
Tomcat: Container-managed constraints
        |
Application security filter: API authentication
        |
Business service: kiểm tra ownership/tenant/action
~~~

Các lớp này nên bổ sung cho nhau. Nếu Tomcat yêu cầu BASIC nhưng ứng dụng chỉ phát JWT, client có thể bị container từ chối trước khi đến filter JWT. Nếu proxy chỉ bảo vệ /admin mà Tomcat thực tế có thêm đường dẫn tương đương do path normalization, chính sách có thể bị bỏ qua.

Hãy viết sơ đồ trách nhiệm và test xuyên suốt đường request thay vì giả định các lớp security luôn tự động tương thích.

## 12. Kết quả HTTP thường gặp

Khi request thuộc constraint, các tình huống chính:

| Tình huống | Kết quả thường gặp với BASIC | Giải thích |
|---|---|---|
| URL không có constraint yêu cầu auth | Request có thể được xử lý như tài nguyên public | Không mặc định cần đăng nhập |
| URL cần role nhưng client chưa xác thực | 401 và WWW-Authenticate | Container yêu cầu xác thực |
| Credential sai | 401 hoặc challenge lại | Không xác thực được principal |
| Credential đúng, thiếu role | 403 | Đã xác thực nhưng không đủ quyền |
| Auth-constraint rỗng | 403 | Access precluded |
| Đủ role, đúng transport | Request tới servlet/JSP | Kết quả cuối phụ thuộc nghiệp vụ |
| HTTP nhưng yêu cầu CONFIDENTIAL | Redirect tới HTTPS hoặc từ chối nếu không đáp ứng được | Phụ thuộc connector/proxy/topology |
| URL/method không khớp constraint | Không bị constraint đó bảo vệ | Có thể có rule khác hoặc app logic |

Với FORM authentication, container thường chuyển hướng đến login page và duy trì thông tin request gốc theo cơ chế FORM. Không yêu cầu mọi request chưa đăng nhập trả 401 như BASIC. Với CLIENT-CERT, kết quả còn phụ thuộc TLS handshake, chain validation và ánh xạ chứng thư tới principal.

Một response HTTP 403 không xác định duy nhất nguồn lỗi: nó có thể do auth-constraint rỗng, principal thiếu role, deny-uncovered-http-methods, ứng dụng, reverse proxy hoặc WAF. Phải đối chiếu tầng trả response và log.

## 13. Kiểm thử security-constraint có hệ thống

Không chỉ thử một request đăng nhập thành công. Cần bao phủ cả request **không có credential**, **credential sai**, **người dùng đã xác thực nhưng không có role**, **người dùng đủ role**, HTTP method khác và kết nối HTTP/HTTPS.

### 13.1. Ma trận test cho /admin/*

Giả sử security-constraint yêu cầu ADMIN và CONFIDENTIAL, login-config là BASIC:

| Kịch bản | URL/method | Identity | Kỳ vọng |
|---|---|---|---|
| Anonymous | HTTPS GET /admin/reports | Chưa xác thực | 401 challenge |
| Sai credential | HTTPS GET /admin/reports | Không hợp lệ | 401 |
| Đủ xác thực, thiếu role | HTTPS GET /admin/reports | REPORTER | 403 |
| Đủ quyền | HTTPS GET /admin/reports | ADMIN | Đi qua bảo vệ container; response do ứng dụng quyết định |
| Method khác | HTTPS POST /admin/reports | Anonymous | Vẫn phải bị ràng buộc bởi constraint |
| Method khác, đủ quyền | HTTPS HEAD /admin/reports | ADMIN | Không vượt qua policy; status cụ thể tùy handler |
| Transport chưa đủ | HTTP GET /admin/reports | Bất kỳ | Chuyển tới HTTPS hoặc bị từ chối theo cấu hình |
| Public | HTTPS GET /public/info | Anonymous | Không bị constraint /admin/* yêu cầu auth |
| Bị khóa hoàn toàn | HTTPS GET /internal/keys | ADMIN | 403 nếu /internal/* có auth-constraint rỗng |

Ma trận này nên được triển khai thành integration test trên chính WAR, Tomcat và Realm ở môi trường staging. Dùng account/role test, không dùng credential production.

### 13.2. Thử bằng curl

Giả sử Context là /inventory và HTTPS Connector trực tiếp dùng cổng 8443:

~~~bash
# Kiểm tra anonymous: BASIC thường trả 401 + WWW-Authenticate.
curl -i https://localhost:8443/inventory/admin/reports

# Kiểm tra tài khoản thử nghiệm; curl nhắc nhập password.
curl -i --user admin-test \
  https://localhost:8443/inventory/admin/reports

# Kiểm tra HTTP -> HTTPS theo cấu hình connector.
curl -i http://localhost:8080/inventory/admin/reports

# Kiểm tra riêng HTTP HEAD; không dùng HEAD làm proxy cho GET.
curl -I https://localhost:8443/inventory/admin/reports
~~~

Với certificate nội bộ, phải cung cấp CA trust phù hợp cho curl và client. Không dùng tùy chọn bỏ xác minh TLS như một cấu hình vận hành chính thức chỉ để test qua được.

Nếu thử qua reverse proxy, dùng hostname public và cổng thực tế thay localhost. So sánh response trực tiếp từ Tomcat trong mạng quản trị với response qua proxy để tìm chênh lệch về redirect, Host header, scheme và role.

**Thận trọng khi test method thay đổi trạng thái:** chỉ dùng endpoint và dữ liệu staging. Không gửi POST/DELETE vào endpoint production chỉ để thử security constraint nếu có khả năng làm thay đổi dữ liệu.

### 13.3. Test từng HTTP method

Với URL có constraint chỉ liệt kê GET, bổ sung test HEAD/POST/OPTIONS/PUT để tìm lỗ hổng uncovered method. Nếu bật deny-uncovered-http-methods, thử ít nhất một method không được liệt kê và xác minh nó thực sự bị từ chối tại URL pattern tương ứng.

Với CORS, browser có thể gửi OPTIONS preflight trước khi request thật. Nếu security constraint chặn OPTIONS mà hạ tầng không có cách xử lý preflight phù hợp, trình duyệt có thể báo lỗi CORS. Không giải quyết bằng cách mở toàn bộ /api/* vô điều kiện; hãy thiết kế rule cho OPTIONS một cách rõ ràng, nhất quán với Origin/method/header được phép.

### 13.4. Test các biến thể URL

Kiểm tra cả:

- /admin và /admin/ (theo mapping thực tế).
- /admin/users và /admin/users/123.
- Context path có prefix proxy hoặc rewrite.
- Encoded URL, path parameter, duplicate slash và URL normalization.
- JSP được forward/include và static resources dưới các nhánh nhạy cảm.
- Các servlet mapping khác nhau cùng xử lý một nhóm endpoint.

Không dựa vào assumption rằng internal forward hoặc mã nghiệp vụ gọi tài nguyên theo cách nội bộ sẽ luôn kích hoạt lại constraint như một HTTP request mới từ client. Ràng buộc bảo mật vẫn phải được thiết kế ở đúng lớp, đặc biệt khi một endpoint công khai có thể truy cập logic đặc quyền.

## 14. Troubleshooting khi cấu hình không đạt kỳ vọng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Truy cập /admin không cần đăng nhập | URL pattern không khớp, method uncovered hoặc policy không được nạp | Kiểm tra Context path, web.xml đã deploy, method và mapping |
| Tất cả tài khoản đều nhận 403 | auth-constraint rỗng, role không khớp hoặc Realm không cấp role | Đọc XML, security-role và Realm mapping |
| Anonymous nhận 401 là đúng, nhưng người dùng hợp lệ vẫn 401 | Credential/provider/Realm xác thực lỗi | Kiểm tra auth-method, Realm, user store và log |
| Người dùng xác thực nhưng bị 403 | Principal không có role được khai báo | Kiểm tra role thực tế, chữ hoa/thường, group mapping |
| Sau chuyển sang HTTPS bị redirect loop | Tomcat không thấy scheme gốc của request qua proxy | Kiểm tra TLS termination, trusted proxy, redirectPort |
| Redirect sang cổng hoặc hostname nội bộ | Cấu hình Connector/proxy không phản ánh URL public | Kiểm tra host/scheme/port và response Location |
| FORM login lặp lại hoặc không trở về URL | Login page bị constrain, cookie/session không được duy trì | Kiểm tra path login, session cookie và redirect |
| BASIC hoạt động nhưng framework JWT request bị 401 | Container yêu cầu BASIC trước khi filter framework xử lý token | Xác định lớp sở hữu authentication |
| HEAD/POST truy cập được dù GET bị bảo vệ | web-resource-collection liệt kê thiếu method | Xem http-method/omission và deny-uncovered |
| Có rule cho /api/* nhưng endpoint con vẫn lộ | URL normalization/mapping khác, request ở Context khác | Kiểm tra Host/Context/URL best match và proxy rewrite |
| Sau thêm một constraint URL công khai bị đổi trạng thái | Quy tắc combining constraints hoặc pattern trùng nhau | Kiểm tra tất cả constraint trên URL/method |
| CORS preflight thất bại | OPTIONS bị container yêu cầu credential hoặc từ chối | Thiết kế riêng policy CORS và security cho preflight |
| UserDatabaseRealm hoạt động local nhưng không production | Resource/Realm chưa được cấu hình hoặc cấp role sai | Kiểm tra scope Engine/Host/Context và nguồn danh tính |

### 14.1. Xác nhận đúng WAR và web.xml

Trong Tomcat, nhiều instance có thể dùng CATALINA_BASE khác nhau. Xác nhận file web.xml mà ứng dụng thực sự đang chạy:

~~~text
$CATALINA_BASE/webapps/inventory/WEB-INF/web.xml
~~~

Nếu deploy từ WAR, hãy kiểm tra nội dung của artifact đã phát hành, không chỉ file trong thư mục source. Một WAR đã giải nén có thể là bản cũ hoặc được Tomcat tái tạo sau redeploy.

Trong quá trình điều tra, so sánh checksum WAR, thời điểm deploy, log Context và instance/pod đang nhận traffic. Không xóa work/temp hoặc sửa file đang chạy trước khi thu thập bằng chứng.

### 14.2. Xác định tầng trả 401/403/redirect

Phân biệt response phát sinh từ:

- Reverse proxy hoặc WAF.
- Tomcat Authenticator/Realm.
- Filter của framework.
- Servlet/controller nghiệp vụ.

Dùng access log, application log, correlation ID và log của proxy. Không log Authorization header, password, session cookie hoặc token. Một response 403 từ proxy không chứng minh role mapping trong Tomcat sai; ngược lại, 403 từ Tomcat không nói được quy tắc WAF đã hoạt động.

### 14.3. Khi Tomcat còn chạy nhưng Context không start

XML web.xml không hợp lệ, deployment descriptor sai namespace/schema, filter/servlet/listener khởi tạo lỗi hoặc Realm không sẵn sàng có thể khiến Context lỗi. Tomcat process và Connector vẫn có thể đang lắng nghe.

Hãy tìm exception gốc trong log localhost/catalina và log ứng dụng. Nếu web.xml không parse được, sửa đúng cấu trúc deployment descriptor và deploy lại; không kết luận chỉ từ thông báo “Server startup” của toàn instance.

## 15. Case study: bảo vệ API báo cáo Inventory

Yêu cầu giả định:

- /public/* được truy cập không cần đăng nhập nhưng phải dùng HTTPS.
- /reports/* chỉ dành cho REPORTER và ADMIN.
- /admin/* chỉ dành cho ADMIN.
- /internal/* không được truy cập qua HTTP client.
- Không để method uncovered trên những URL có security constraint.

WEB-INF/web.xml tham khảo (rút gọn phần khai báo namespace):

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

    <!-- Public nhưng phải dùng TLS. -->
    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Public HTTPS</web-resource-name>
            <url-pattern>/public/*</url-pattern>
        </web-resource-collection>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <!-- Role REPORTER hoặc ADMIN. -->
    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Reports</web-resource-name>
            <url-pattern>/reports/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>REPORTER</role-name>
            <role-name>ADMIN</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <!-- Chỉ ADMIN. -->
    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Administration</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>ADMIN</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <!-- Không client nào được phép truy cập. -->
    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Internal blocked</web-resource-name>
            <url-pattern>/internal/*</url-pattern>
        </web-resource-collection>
        <auth-constraint />
    </security-constraint>

    <deny-uncovered-http-methods />

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Inventory</realm-name>
    </login-config>

    <security-role>
        <role-name>ADMIN</role-name>
    </security-role>
    <security-role>
        <role-name>REPORTER</role-name>
    </security-role>
</web-app>
~~~

Mỗi collection không liệt kê method nên policy áp dụng cho mọi method tại pattern liên quan; deny-uncovered-http-methods được giữ như một guardrail cho trường hợp sau này có rule method-specific. Với tài nguyên ở nhánh /internal/*, container chặn truy cập, nhưng nếu ứng dụng có chức năng đặc quyền tương tự qua endpoint công khai khác, vẫn phải bảo vệ ở tầng nghiệp vụ.

Kết quả mong đợi sau khi chạy với Realm đúng:

| Request | Anonymous | REPORTER | ADMIN |
|---|---|---|---|
| HTTPS /public/info | Cho tới application | Cho tới application | Cho tới application |
| HTTPS /reports/monthly | Yêu cầu login | Cho tới application | Cho tới application |
| HTTPS /admin/config | Yêu cầu login | 403 | Cho tới application |
| HTTPS /internal/debug | 403 | 403 | 403 |

“Cho tới application” không có nghĩa HTTP 200 được bảo đảm: endpoint có thể trả 404, 405 hoặc lỗi nghiệp vụ. Đây chỉ là kết quả của tầng authorization.

Ví dụ cũng chưa giải quyết quyền xem báo cáo theo tenant, giới hạn xuất dữ liệu, CSRF đối với các thao tác thay đổi state, rate limiting, hay token/API authentication. Những yêu cầu đó cần thiết kế và kiểm thử riêng.

## 16. Những lỗi cấu hình cần tránh

**Nhầm auth-constraint rỗng với cho phép mọi người:** đây là deny-all, không phải allow-all.

**Dùng wildcard * cho anonymous:** * liên quan các role được khai báo, không có nghĩa “mọi Internet user”.

**Bảo vệ GET nhưng bỏ HEAD/POST/OPTIONS:** một constraint có http-method GET không tự bảo vệ các method khác.

**Chỉ đặt CONFIDENTIAL mà cho rằng người dùng đã đăng nhập:** transport guarantee không xác thực người dùng.

**Khai báo security-role nhưng không cấu hình Realm:** role logic không tự tạo tài khoản hoặc gán membership.

**Thêm context path vào url-pattern trong web.xml:** dễ khiến rule không khớp vì URL pattern được định nghĩa tương đối với Context.

**Dựa vào tên file hoặc thư mục thay vì URL hiệu lực:** reverse proxy rewrite, servlet mapping hoặc Context deployment có thể làm đường dẫn thực tế khác dự đoán.

**Quên nguyên tắc combining:** nhiều constraint trùng nhau không hoạt động như các câu lệnh if chạy tuần tự.

**Dùng chỉ security constraint cho quyền theo đối tượng:** role USER chưa nói người đó sở hữu một order, report hay tenant nào.

**Chỉ kiểm tra bằng tài khoản ADMIN:** tài khoản quyền cao có thể che lấp lỗi phân quyền của REPORTER hoặc anonymous.

**Coi login-config tự cấu hình Tomcat Realm:** authentication mechanism và user store/role mapping là hai phần khác nhau.

**Tin tất cả forwarded headers:** một client có thể giả mạo thông tin scheme hoặc IP nếu proxy trust không được cấu hình chặt.

## 17. Checklist trước khi triển khai production

- [ ] Xác định đúng WAR, WEB-INF/web.xml, Tomcat instance, CATALINA_BASE và Context path.
- [ ] Từng URL pattern đã được kiểm tra theo quy tắc Servlet, không coi là regex.
- [ ] Từng HTTP method được bảo vệ; không có uncovered method ngoài chủ đích.
- [ ] Đã cân nhắc deny-uncovered-http-methods như guardrail.
- [ ] Phân biệt đúng thiếu auth-constraint, auth-constraint rỗng và auth-constraint có role.
- [ ] Wildcard * và ** được dùng đúng ngữ nghĩa và đã được thử với user không có role.
- [ ] Những constraint trùng URL/method đã được đánh giá theo combining rules.
- [ ] Role được khai báo rõ và gán qua Realm/identity provider phù hợp.
- [ ] login-config phù hợp client (BASIC, FORM, CLIENT-CERT hoặc cách được hỗ trợ).
- [ ] Trang login/error của FORM không tự gây redirect loop.
- [ ] Các tài nguyên cần CONFIDENTIAL thực sự sử dụng HTTPS/TLS.
- [ ] Đã thử redirectPort, TLS termination và proxy Host/scheme trong topology thật.
- [ ] Không có đường truy cập backend trực tiếp để bỏ qua các biện pháp proxy.
- [ ] Test anonymous, credential sai, đúng nhưng thiếu role, đủ role.
- [ ] Test GET, HEAD, POST, OPTIONS, các method được ứng dụng hỗ trợ và URL biến thể.
- [ ] JSP, static files, forward/include và controller nghiệp vụ được đánh giá trong threat model.
- [ ] Kiểm tra ownership/tenant/object permission vẫn thực hiện ở tầng business logic.
- [ ] Session cookie, CSRF, logging, rate limit và secret được bảo vệ theo chính sách.
- [ ] Có automated integration test, canary/rollback và bằng chứng log không lộ credential.

## 18. Tài liệu tham khảo chính thức

- [Jakarta Servlet 6.0 Specification - Chương 13 Security](https://jakarta.ee/specifications/servlet/6.0/jakarta-servlet-spec-6.0.html): role, declarative security, combining constraints, transport, HTTP method coverage và deny-uncovered-http-methods.
- [Jakarta Servlet 6.0 Specification (PDF)](https://jakarta.ee/specifications/servlet/6.0/jakarta-servlet-spec-6.0.pdf): đặc tả nền tảng và các ví dụ kết hợp constraint.
- [Apache Tomcat 10.1 - Realm Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/realm-howto.html): container-managed authentication và user/role store.
- [Apache Tomcat 10.1 - Realm Component](https://tomcat.apache.org/tomcat-10.1-doc/config/realm.html): thuộc tính Realm và cách ánh xạ vai trò.
- [Apache Tomcat 10.1 - Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): bảo vệ ứng dụng, session và proxy/Tomcat security.
- [Apache Tomcat 10.1 - HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): redirectPort, scheme và secure.
- [Apache Tomcat 10.1 - SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): TLS connector và redirect cho secure resources.

Các cấu hình trong bài lấy Tomcat 10.1 và Jakarta Servlet 6.0 làm ví dụ. Với Tomcat 9, deployment descriptor dùng thế hệ Java EE/Servlet và namespace tương ứng; với Tomcat 11, cần đối chiếu Servlet specification và schema đúng phiên bản. Không chép nguyên web.xml của một nhánh sang nhánh khác rồi bỏ qua kiểm tra tương thích.

**Kết luận:** Security constraint trong web.xml là cơ chế khai báo bảo vệ URL/method ở tầng Servlet container. Nó kết hợp web-resource-collection, auth-constraint và user-data-constraint với login-config và Realm để thực thi chính sách. Thiết kế an toàn đòi hỏi hiểu rõ sự khác biệt giữa anonymous, authenticated và authorized; tránh method không được bảo vệ; kiểm tra transport khi dùng reverse proxy; và bổ sung phân quyền dữ liệu ở tầng nghiệp vụ. Một cấu hình chỉ được coi là đúng khi đã kiểm thử cả trường hợp **phải được cho phép** và **bắt buộc bị từ chối**.
