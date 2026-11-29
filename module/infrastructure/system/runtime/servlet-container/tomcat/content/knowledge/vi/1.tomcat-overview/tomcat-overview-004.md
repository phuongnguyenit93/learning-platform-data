# Catalina, Coyote và Jasper trong bức tranh tổng thể

Apache Tomcat được xây dựng từ nhiều thành phần phối hợp với nhau để tiếp nhận kết nối mạng, định tuyến yêu cầu đến ứng dụng Java và thực thi nội dung web. Ba tên thường gặp nhất trong kiến trúc lõi là **Coyote**, **Catalina** và **Jasper**:

- **Coyote** đảm nhiệm tầng kết nối và giao thức. Nó nhận dữ liệu từ socket, xử lý giao thức như HTTP và chuyển yêu cầu vào servlet container.
- **Catalina** là servlet container. Nó quản lý ứng dụng web, ánh xạ URL đến servlet, điều khiển vòng đời thành phần web và thực thi chuỗi xử lý của Servlet.
- **Jasper** là bộ máy JSP. Nó dịch và biên dịch trang JSP thành servlet Java để trang JSP có thể chạy trong Catalina.

Ba thành phần này không phải ba máy chủ độc lập. Chúng là các phần của cùng một tiến trình Tomcat và có ranh giới trách nhiệm rõ ràng. Một ứng dụng chỉ dùng servlet hoặc REST API vẫn cần Coyote và Catalina; Jasper tham gia khi ứng dụng sử dụng JSP.

## 1. Vị trí của ba thành phần trong Tomcat

Có thể nhìn Tomcat theo ba lớp trách nhiệm:

| Thành phần | Lớp trách nhiệm | Câu hỏi mà thành phần giải quyết |
|---|---|---|
| Coyote | Kết nối và giao thức | Làm thế nào nhận byte từ mạng, hiểu HTTP và gửi phản hồi? |
| Catalina | Servlet container và ứng dụng web | Yêu cầu thuộc ứng dụng nào, servlet nào phải xử lý và vòng đời ứng dụng được quản lý ra sao? |
| Jasper | JSP | Làm thế nào biến một trang JSP thành mã thực thi tương thích với Servlet? |

Luồng tổng quát bắt đầu từ kết nối mạng. Coyote tiếp nhận và phân tích giao thức, sau đó chuyển yêu cầu qua bộ chuyển tiếp đến Catalina. Catalina tìm đúng ứng dụng và servlet. Nếu servlet được ánh xạ là **JspServlet**, Jasper xử lý trang JSP tương ứng. Kết quả cuối cùng được trả qua Catalina và Coyote để gửi về máy khách.

Sơ đồ sau mô tả quan hệ này ở mức khái niệm:

~~~mermaid
flowchart LR
    Client["Trình duyệt hoặc HTTP client"] --> Network["Kết nối TCP / TLS"]
    Network --> Coyote["Coyote<br/>Connector và xử lý giao thức"]
    Coyote --> Adapter["CoyoteAdapter"]
    Adapter --> Mapper["Catalina Mapper"]
    Mapper --> Containers["Engine → Host → Context → Wrapper"]
    Containers --> Pipeline["Pipeline / Valve"]
    Pipeline --> Filters["Filter chain"]
    Filters --> Choice{"Servlet được ánh xạ"}
    Choice -->|"Servlet / REST"| Servlet["Servlet của ứng dụng"]
    Choice -->|"JSP"| Jasper["Jasper / JspServlet"]
    Jasper --> Generated["Servlet được sinh từ JSP"]
    Servlet --> Response["Tạo phản hồi"]
    Generated --> Response
    Response --> Back["Coyote tuần tự hóa phản hồi HTTP"]
    Back --> Client
~~~

Sơ đồ không thể hiện mọi chi tiết nội bộ hoặc mọi nhánh xử lý lỗi. Nó nhấn mạnh điểm phối hợp: Coyote làm việc với giao thức, Catalina làm việc với mô hình Servlet, còn Jasper cung cấp khả năng thực thi JSP bên trong mô hình đó.

## 2. Coyote: tiếp nhận kết nối và xử lý giao thức

Coyote là tầng connector của Tomcat. Nó làm việc ở ranh giới giữa mạng và servlet container. Máy khách gửi byte qua kết nối TCP; Coyote chịu trách nhiệm tiếp nhận dữ liệu, diễn giải giao thức và tạo biểu diễn yêu cầu/phản hồi mà phần còn lại của Tomcat có thể xử lý.

### 2.1. Connector và các thành phần xử lý

Trong cấu hình Tomcat, một phần tử **Connector** xác định cổng và giao thức mà máy chủ tiếp nhận. Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

Với cấu hình trên, Tomcat mở cổng HTTP 8080. Giá trị **protocol** chọn bộ xử lý giao thức phù hợp; trong trường hợp này là HTTP/1.1. Cấu hình TLS cũng gắn với connector, vì quá trình bắt tay TLS và xử lý kết nối bảo mật nằm ở tầng giao tiếp này.

Bên trong, có thể hiểu Coyote qua các vai trò sau:

- **Connector** là điểm cấu hình và tích hợp connector với Tomcat.
- **Protocol handler** điều phối việc xử lý một giao thức cụ thể, chẳng hạn HTTP/1.1.
- **Endpoint** quản lý việc chấp nhận kết nối và cơ chế I/O. Tùy cấu hình và phiên bản, Tomcat có thể sử dụng các cơ chế như NIO hoặc NIO2.
- **Processor** phân tích dữ liệu giao thức và xây dựng thông tin request/response ở mức Coyote.
- **Adapter** nối mô hình request/response của Coyote với mô hình request/response của Catalina. Trong Tomcat, lớp tích hợp này được triển khai bởi **CoyoteAdapter**.

Đây là cách phân chia trách nhiệm để hiểu kiến trúc; chi tiết triển khai và tên lớp có thể thay đổi theo phiên bản Tomcat hoặc loại protocol handler.

### 2.2. Những việc thuộc về Coyote

Coyote xử lý các vấn đề gắn với kết nối và giao thức, bao gồm:

- Mở và quản lý cổng lắng nghe, chấp nhận kết nối từ máy khách.
- Đọc dữ liệu HTTP, phân tích request line, header và phần thân request.
- Xử lý các đặc điểm giao thức được cấu hình, ví dụ HTTP/1.1, HTTP/2 hoặc AJP khi phiên bản và cấu hình hỗ trợ.
- Thực hiện hoặc phối hợp xử lý TLS trên connector HTTPS.
- Quản lý việc ghi dữ liệu phản hồi theo giao thức và đóng hoặc tái sử dụng kết nối theo quy tắc tương ứng.

Coyote không quyết định URL thuộc servlet nào và không quản lý vòng đời servlet. Sau khi yêu cầu được chuyển sang Catalina, việc định tuyến và thực thi ứng dụng thuộc trách nhiệm của servlet container.

### 2.3. Ví dụ khi Coyote gặp sự cố

Giả sử ứng dụng không truy cập được tại **http://localhost:8080/orders**. Nếu Tomcat chưa mở cổng 8080, tiến trình không bind được cổng hoặc kết nối bị từ chối, cần kiểm tra connector và tầng mạng trước. Nếu trình duyệt báo lỗi bắt tay TLS, cần kiểm tra cấu hình HTTPS, chứng thư và connector tương ứng.

Ngược lại, nếu kết nối HTTP đã thành công và Tomcat trả về trang 404, Coyote thường đã hoàn thành phần tiếp nhận giao thức. Khi đó cần kiểm tra cách Catalina ánh xạ đường dẫn đến ứng dụng và servlet.

## 3. Catalina: servlet container và vòng đời ứng dụng web

Catalina là lõi thực thi Servlet của Tomcat. Nó tiếp nhận yêu cầu đã được chuyển đổi sang mô hình Servlet, tìm đúng thành phần ứng dụng và điều khiển quá trình xử lý. Catalina cũng quản lý vòng đời ứng dụng web và các dịch vụ mà ứng dụng cần trong thời gian chạy.

### 3.1. Cấu trúc container phân cấp

Catalina tổ chức việc định tuyến và quản lý ứng dụng bằng một cây container. Bốn cấp thường được nhắc đến là:

| Container | Vai trò |
|---|---|
| **Engine** | Đại diện cho servlet engine xử lý yêu cầu trong một **Service**. |
| **Host** | Đại diện cho một máy chủ ảo, thường được chọn dựa trên hostname trong yêu cầu. |
| **Context** | Đại diện cho một ứng dụng web được triển khai, thường tương ứng với một WAR hoặc thư mục ứng dụng. |
| **Wrapper** | Đại diện cho một servlet cụ thể bên trong ứng dụng web. |

Quan hệ thường gặp là:

**Engine → Host → Context → Wrapper**

Ví dụ, một Tomcat có thể có **Engine** tên **Catalina**, một **Host** tên **localhost**, một **Context** có context path **/orders** và một **Wrapper** đại diện cho servlet xử lý **/api/orders**.

Các cấp này có ý nghĩa khác nhau:

- **Engine** là điểm vào của hệ thống container.
- **Host** cho phép một Tomcat phục vụ nhiều hostname.
- **Context** cô lập cấu hình, tài nguyên, class loader và vòng đời của từng ứng dụng web.
- **Wrapper** quản lý cấu hình và vòng đời servlet cụ thể, bao gồm khởi tạo servlet khi cần.

### 3.2. Catalina ánh xạ yêu cầu đến servlet

Sau khi nhận yêu cầu từ Coyote, Catalina cần xác định yêu cầu đó thuộc về đâu. Bộ ánh xạ của Catalina sử dụng thông tin hostname, context path và URL pattern để tìm container phù hợp:

1. Xác định **Host** phù hợp với hostname của yêu cầu.
2. Xác định **Context** dựa trên context path của ứng dụng.
3. Xác định **Wrapper** dựa trên servlet mapping trong ứng dụng.
4. Đưa yêu cầu vào pipeline xử lý của container và ứng dụng.

Ví dụ, ứng dụng **orders** được triển khai với context path **/orders** và có servlet mapping **/api/\***. Yêu cầu **GET /orders/api/items** có thể được định tuyến đến servlet được ánh xạ với **/api/\*** trong ứng dụng đó.

Việc chọn servlet tuân theo quy tắc ánh xạ của Servlet specification. Vì vậy, khi một URL trả về 404 hoặc đi vào servlet không mong muốn, cần kiểm tra context path, cấu hình triển khai và các servlet mapping trong ứng dụng.

### 3.3. Pipeline, Valve và Filter

Catalina cung cấp **Pipeline** và **Valve** để xử lý yêu cầu ở các cấp container. Một **Valve** có thể thực hiện công việc trước hoặc sau thành phần tiếp theo trong pipeline, chẳng hạn ghi log truy cập, kiểm tra điều kiện hoặc áp dụng logic tích hợp ở cấp container.

**Filter** thuộc mô hình Servlet và được khai báo trong ứng dụng web. Filter thường dùng để xử lý các mối quan tâm xuyên suốt như xác thực, kiểm tra quyền, CORS hoặc ghi nhận thông tin request trước khi yêu cầu đến servlet.

Hai cơ chế này có vị trí và phạm vi khác nhau:

- **Valve** gắn với pipeline của các container Tomcat như Engine, Host, Context hoặc Wrapper.
- **Filter** thuộc ứng dụng web và chạy theo filter mapping của Servlet.

Không nên xem Valve và Filter là hai tên gọi cho cùng một cơ chế. Khi phân tích thứ tự xử lý, cần xét cả pipeline của Catalina và filter chain của ứng dụng.

### 3.4. Vòng đời ứng dụng, class loader và session

Ngoài định tuyến, Catalina quản lý các thành phần quan trọng trong vòng đời ứng dụng:

- Triển khai, khởi động, dừng và gỡ bỏ ứng dụng web.
- Tạo môi trường thực thi và class loader riêng cho từng ứng dụng theo mô hình của Tomcat.
- Khởi tạo servlet, gọi các phương thức vòng đời như **init**, **service** và **destroy** theo quy tắc của Servlet.
- Quản lý session thông qua cơ chế **Manager** của ứng dụng web.
- Tích hợp xác thực và phân quyền theo cấu hình bảo mật, Realm và các cơ chế liên quan.
- Quản lý tài nguyên và các thành phần cấu hình thuộc phạm vi **Context**.

Ví dụ, khi một người dùng đăng nhập, ứng dụng có thể lưu trạng thái trong **HttpSession**. Catalina quản lý session ở phía máy chủ. Cookie như **JSESSIONID** được trao đổi trong request/response HTTP; việc truyền cookie qua mạng đi qua Coyote, còn đối tượng session và vòng đời của nó thuộc servlet container.

Sự phân chia này giúp xác định đúng nơi cần kiểm tra: lỗi kết nối cookie hoặc header thuộc tầng HTTP; lỗi tạo, tìm hoặc hết hạn session thường cần kiểm tra Catalina và logic ứng dụng.

## 4. Jasper: bộ máy dịch và thực thi JSP

JSP (Jakarta Server Pages ở các dòng Tomcat mới, trước đây thường gọi là JavaServer Pages) cho phép viết trang web với nội dung HTML và các cấu trúc động được xử lý ở phía máy chủ. Tomcat không thực thi tệp JSP như một tài liệu HTML tĩnh. Jasper chuyển JSP thành mã Java tương ứng, biên dịch thành lớp servlet rồi để servlet container thực thi.

### 4.1. JSP được chuyển thành servlet như thế nào?

Quy trình khái quát gồm các bước:

1. Máy khách yêu cầu một URL được ánh xạ đến trang JSP, ví dụ **/reports/monthly.jsp**.
2. Catalina định tuyến yêu cầu đến servlet xử lý JSP, thường là **JspServlet** do Jasper cung cấp.
3. Jasper đọc nội dung JSP và dịch nó thành mã nguồn Java.
4. Mã Java được biên dịch thành bytecode của một lớp servlet.
5. Lớp servlet được nạp và thực thi trong ngữ cảnh ứng dụng web.
6. Servlet sinh ra nội dung phản hồi; kết quả được trả qua Catalina và Coyote.

Do đó, sau khi JSP đã được biên dịch, các lần truy cập tiếp theo có thể sử dụng servlet đã sinh ra. Khi tệp JSP thay đổi và cơ chế kiểm tra thay đổi được bật, Jasper có thể biên dịch lại. Hành vi kiểm tra và biên dịch lại phụ thuộc cấu hình triển khai.

### 4.2. Jasper chịu trách nhiệm những gì?

Các nhiệm vụ chính của Jasper gồm:

- Phân tích cú pháp và dịch JSP thành mã nguồn Java.
- Biên dịch mã nguồn được sinh ra thành servlet.
- Hỗ trợ các cấu trúc JSP, Expression Language (EL) và tag library theo phiên bản đặc tả mà Tomcat hỗ trợ.
- Quản lý lớp servlet được sinh ra và phối hợp với class loader của ứng dụng.
- Báo lỗi dịch hoặc biên dịch khi JSP có cú pháp sai, thiếu thư viện tag hoặc tham chiếu kiểu không hợp lệ.

Jasper tập trung vào JSP. Nó không phải thành phần nhận kết nối HTTP và cũng không thay thế servlet container. Một ứng dụng chỉ dùng servlet, REST controller hoặc một công nghệ view khác có thể không cần xử lý JSP trong quá trình chạy.

### 4.3. Biên dịch JSP trước khi triển khai

Trong môi trường phát triển, Jasper thường có thể dịch và biên dịch JSP khi trang được truy cập lần đầu hoặc khi phát hiện nội dung cần biên dịch lại. Cách này thuận tiện khi chỉnh sửa giao diện.

Trong môi trường triển khai cần kiểm soát chặt, nhóm phát triển có thể biên dịch JSP trước bằng công cụ **JspC** trong quy trình build/deploy. Biên dịch trước giúp phát hiện sớm lỗi JSP và giảm công việc biên dịch ở lần truy cập đầu tiên. Dù dùng cách nào, servlet được tạo từ JSP vẫn chạy trong môi trường Catalina và phản hồi vẫn đi qua Coyote.

## 5. Một yêu cầu HTTP đi qua ba thành phần ra sao?

Xét yêu cầu:

**GET http://localhost:8080/orders/reports/monthly.jsp**

Giả sử Tomcat có connector HTTP trên cổng 8080, ứng dụng **orders** được triển khai với context path **/orders**, và trang **reports/monthly.jsp** tồn tại.

### Bước 1: Coyote nhận kết nối

Trình duyệt mở kết nối đến **localhost:8080** và gửi request HTTP. Coyote tiếp nhận kết nối, phân tích phương thức **GET**, đường dẫn, header và các thông tin giao thức cần thiết.

### Bước 2: Coyote chuyển yêu cầu vào Catalina

CoyoteAdapter chuyển biểu diễn request/response của Coyote sang biểu diễn mà Catalina sử dụng. Từ đây, yêu cầu được xử lý theo mô hình container và Servlet.

### Bước 3: Catalina chọn ứng dụng và servlet

Catalina xác định **Host** tương ứng với **localhost**, chọn **Context** có context path **/orders**, sau đó ánh xạ phần đường dẫn còn lại đến servlet xử lý JSP. Pipeline và các cơ chế xử lý liên quan được thực thi theo cấu hình.

### Bước 4: Jasper xử lý JSP

Yêu cầu được chuyển đến **JspServlet**. Nếu trang chưa có servlet đã biên dịch hợp lệ, Jasper dịch và biên dịch JSP. Servlet được sinh ra sau đó xử lý yêu cầu và tạo nội dung HTML.

### Bước 5: Catalina và Coyote trả phản hồi

Servlet trả kết quả về Catalina. Coyote nhận phản hồi thông qua adapter, mã hóa header và nội dung theo giao thức HTTP rồi gửi dữ liệu về trình duyệt.

Có thể tóm tắt trách nhiệm trong tình huống này như sau:

| Công việc | Thành phần chính |
|---|---|
| Lắng nghe cổng 8080 và nhận request HTTP | Coyote |
| Chuyển request vào mô hình Servlet | CoyoteAdapter |
| Chọn Host, Context và servlet | Catalina |
| Quản lý vòng đời servlet và ứng dụng **orders** | Catalina |
| Dịch/biên dịch **monthly.jsp** thành servlet | Jasper |
| Quản lý việc thực thi servlet được sinh ra | Catalina |
| Gửi response HTTP về trình duyệt | Coyote |

## 6. Cấu hình cho thấy mối quan hệ giữa Coyote và Catalina

Một cấu hình rút gọn trong **server.xml** có thể trông như sau:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <!-- Coyote Connector: tiếp nhận HTTP trên cổng 8080 -->
        <Connector
            port="8080"
            protocol="HTTP/1.1"
            connectionTimeout="20000"
            redirectPort="8443" />

        <!-- Catalina Engine: xử lý yêu cầu từ các Connector -->
        <Engine name="Catalina" defaultHost="localhost">
            <Host
                name="localhost"
                appBase="webapps"
                unpackWARs="true"
                autoDeploy="true" />
        </Engine>
    </Service>
</Server>
~~~

Cấu trúc này thể hiện một số điểm quan trọng:

- **Service** nhóm một hoặc nhiều **Connector** với một **Engine**.
- **Connector** là điểm cấu hình giao tiếp mạng, kết nối protocol handler của Coyote với Catalina.
- **Engine** và **Host** thuộc cây container do Catalina quản lý.
- Một **Engine** có thể nhận yêu cầu từ nhiều connector trong cùng **Service**.
- Ứng dụng web được triển khai trong **Host**; mỗi ứng dụng tạo một **Context** tương ứng.

Jasper thường không xuất hiện như một phần tử cấu hình ngang hàng với **Connector** hoặc **Engine** trong đoạn cấu hình này. Khả năng JSP được tích hợp qua servlet xử lý JSP và cấu hình của ứng dụng/Tomcat.

## 7. Phân biệt trách nhiệm khi xử lý sự cố

Khi Tomcat gặp lỗi, xác định tầng phát sinh giúp thu hẹp phạm vi điều tra:

| Dấu hiệu | Nơi nên kiểm tra trước | Lý do |
|---|---|---|
| Không kết nối được đến cổng Tomcat | Coyote và hệ điều hành | Connector có thể chưa khởi động, bind sai cổng hoặc không chấp nhận kết nối. |
| Lỗi bắt tay HTTPS hoặc chứng thư | Cấu hình TLS của Connector/Coyote | TLS được xử lý ở tầng kết nối và giao thức. |
| Request HTTP lỗi định dạng hoặc header bất thường | Coyote | Đây là tầng phân tích giao thức. |
| Trả về 404 hoặc vào nhầm ứng dụng | Catalina và cấu hình triển khai | Cần kiểm tra Host, Context path và servlet mapping. |
| Servlet không khởi tạo hoặc filter không chạy như dự kiến | Catalina và ứng dụng | Liên quan vòng đời servlet, pipeline và filter chain. |
| Session không được tìm thấy hoặc hết hạn bất thường | Catalina và ứng dụng | Cần kiểm tra Manager, cấu hình session và logic ứng dụng. |
| JSP báo lỗi dịch hoặc biên dịch | Jasper | Cần kiểm tra cú pháp JSP, EL, tag library và các kiểu được tham chiếu. |
| JSP biên dịch được nhưng lỗi khi thực thi | Servlet được Jasper sinh ra, Catalina và ứng dụng | Lỗi có thể nằm trong mã Java sinh ra hoặc logic được gọi từ JSP. |

Bảng trên chỉ ra nơi bắt đầu điều tra, không khẳng định mọi lỗi có một nguyên nhân duy nhất. Ví dụ, lỗi 500 có thể phát sinh từ servlet thông thường, từ mã Java được sinh ra bởi Jasper hoặc từ một Valve/Filter.

Một cách điều tra thực tế là lần theo request theo thứ tự:

1. Xác nhận tiến trình Tomcat và connector đang lắng nghe đúng địa chỉ, cổng.
2. Kiểm tra giao thức, TLS và log connector nếu request chưa vào được ứng dụng.
3. Kiểm tra hostname, context path, WAR và servlet mapping nếu đã nhận HTTP nhưng định tuyến sai.
4. Kiểm tra log ứng dụng, vòng đời servlet, Filter, Valve và session nếu lỗi xảy ra trong quá trình xử lý.
5. Kiểm tra thông báo dịch/biên dịch JSP và lớp servlet được sinh ra nếu lỗi chỉ xuất hiện với trang JSP.

## 8. Những nhầm lẫn thường gặp

**Coyote và Catalina có phải hai máy chủ riêng không?**  
Không. Chúng là hai nhóm chức năng trong cùng một Tomcat. Coyote xử lý kết nối/giao thức và chuyển yêu cầu vào Catalina; Catalina xử lý theo mô hình Servlet.

**Catalina có phải là một servlet cụ thể không?**  
Không. Catalina là servlet container. Servlet là thành phần ứng dụng được container quản lý và gọi để xử lý request.

**Jasper có xử lý mọi trang HTML không?**  
Không. HTML tĩnh có thể được phục vụ như tài nguyên web tĩnh. Jasper chỉ tham gia khi yêu cầu được định tuyến đến cơ chế xử lý JSP.

**JSP được chạy trực tiếp như một tệp văn bản trong mỗi request?**  
Không. Jasper dịch JSP thành mã Java và biên dịch thành servlet. Servlet đó được nạp và thực thi trong container.

**Session thuộc về Coyote vì session ID được gửi bằng cookie?**  
Không. Coyote xử lý việc truyền HTTP header và cookie. Catalina quản lý session phía máy chủ thông qua cơ chế session của ứng dụng web.

**Jasper có thay thế Catalina khi ứng dụng dùng JSP?**  
Không. Jasper tạo và cung cấp servlet xử lý JSP. Catalina vẫn quản lý định tuyến, vòng đời và thực thi servlet đó.

## 9. Ghi nhớ kiến trúc

Khi nhìn một request trong Tomcat, hãy phân chia câu hỏi theo trách nhiệm:

- Nếu câu hỏi liên quan đến **kết nối, cổng, HTTP, HTTPS, TLS hoặc dữ liệu giao thức**, hãy nghĩ đến **Coyote**.
- Nếu câu hỏi liên quan đến **ứng dụng web, context path, servlet mapping, filter, session, class loader hoặc vòng đời servlet**, hãy nghĩ đến **Catalina**.
- Nếu câu hỏi liên quan đến **JSP, dịch JSP, biên dịch JSP, EL hoặc tag library**, hãy nghĩ đến **Jasper**.

Ba thành phần phối hợp thành một đường xử lý thống nhất: Coyote đưa request từ mạng vào Tomcat, Catalina định tuyến và quản lý việc thực thi ứng dụng, Jasper chuyển JSP thành servlet khi cần, rồi Coyote gửi response về máy khách. Nắm được ranh giới này giúp đọc cấu hình Tomcat, hiểu luồng request và khoanh vùng sự cố production chính xác hơn.

