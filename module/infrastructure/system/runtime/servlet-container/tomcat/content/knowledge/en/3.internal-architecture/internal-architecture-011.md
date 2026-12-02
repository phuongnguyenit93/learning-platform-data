# Filter khác Valve ở phạm vi và vòng đời

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

- Phân biệt Servlet Filter và Tomcat Valve theo vị trí trong luồng xử lý request, phạm vi tác động và API được sử dụng.
- Giải thích cách Filter chain và Valve pipeline chuyển tiếp request, cũng như cách mỗi thành phần có thể dừng hoặc bao quanh quá trình xử lý.
- So sánh cách cấu hình, thứ tự thực thi, vòng đời và cách triển khai Filter với Valve.
- Chọn đúng extension point cho một yêu cầu cụ thể, chẳng hạn kiểm tra quyền trong ứng dụng, ghi access log toàn Host hoặc xử lý thông tin proxy.
- Nhận biết các lỗi thường gặp khi dùng sai phạm vi, chia sẻ trạng thái không an toàn hoặc để tài nguyên tồn tại sau khi ứng dụng được redeploy.

## 2. Hai extension point ở hai lớp khác nhau

**Filter** là thành phần của Servlet API. Nó nằm trong web application và can thiệp vào request/response trước hoặc sau Servlet đích. Filter phù hợp với logic gắn với ứng dụng web như kiểm tra quyền, chuẩn hóa request, thêm header, ghi nhận request ID hoặc bọc request/response.

**Valve** là extension point riêng của Apache Tomcat trong kiến trúc Catalina. Valve được gắn vào Pipeline của một Container như Engine, Host, Context hoặc Wrapper. Nó can thiệp vào request ở lớp container, trước khi luồng xử lý đi tiếp đến thành phần kế tiếp trong cây Catalina.

Hai thành phần có thể cùng xuất hiện trong một request. Chúng không phải hai cách viết khác nhau của cùng một API:

- Filter thuộc Servlet API, được ứng dụng khai báo và container gọi theo mapping.
- Valve thuộc API nội bộ mở rộng của Tomcat, được cấu hình vào Pipeline của Catalina.

Khác biệt này quyết định phạm vi, khả năng di chuyển giữa các servlet container, cách cấu hình và vòng đời của chúng.

## 3. Vị trí trong luồng xử lý request

Một request HTTP đi vào Tomcat qua Connector của Coyote. Catalina sau đó định tuyến request qua cây Container. Mỗi cấp Container có thể có một Pipeline riêng chứa các Valve. Khi request tới Context và Wrapper phù hợp, Tomcat xây dựng Filter chain theo mapping của ứng dụng rồi gọi Servlet.

~~~mermaid
flowchart TD
    C[Client] --> CO[Coyote Connector]
    CO --> EP[Engine Pipeline: Engine Valves]
    EP --> HP[Host Pipeline: Host Valves]
    HP --> CP[Context Pipeline: Context Valves]
    CP --> WP[Wrapper Pipeline: Wrapper Valves]
    WP --> FC[Servlet Filter Chain]
    FC --> S[Target Servlet]
    S --> FC
    FC --> WP
    WP --> CP
    CP --> HP
    HP --> EP
    EP --> CO
    CO --> C
~~~

Sơ đồ thể hiện các lớp chính để so sánh. Pipeline có thể được rút gọn hoặc mở rộng tùy cấu hình và loại Container. Filter chain chỉ được tạo khi request đã được định tuyến đến web application và Servlet mapping tương ứng.

### 3.1. Valve chạy trong Catalina Pipeline

Tomcat tổ chức Catalina theo cây Server, Service, Engine, Host, Context và Wrapper. Trong các Container có Pipeline, Valve được nối thành chuỗi. Mỗi Valve nhận đối tượng Request và Response của Tomcat, thực hiện công việc của mình rồi thường gọi Valve kế tiếp.

Ví dụ, một Valve gắn ở Host có thể ghi nhận request của mọi web application thuộc Host đó. Một Valve gắn ở Context chỉ tác động đến một web application. Valve gắn ở Engine có phạm vi rộng hơn, bao phủ các Host phía dưới Engine.

Các Valve chuẩn ở cuối Pipeline, thường được gọi là basic Valve, tiếp tục điều phối request xuống Container con hoặc đến Servlet processing tương ứng. Valve bổ sung được thực thi theo thứ tự trong Pipeline trước basic Valve.

### 3.2. Filter chạy trong Servlet Filter chain

Filter được chọn dựa trên cấu hình mapping của web application. Mapping có thể dựa trên URL pattern hoặc tên Servlet và có thể giới hạn theo dispatcher type như REQUEST, FORWARD, INCLUDE, ERROR hoặc ASYNC.

Filter nhận ServletRequest, ServletResponse và FilterChain. Nó có thể:

- Đọc hoặc thay đổi thông tin request trước khi chuyển tiếp.
- Bọc request/response bằng HttpServletRequestWrapper hoặc HttpServletResponseWrapper.
- Gọi chain.doFilter để chuyển sang Filter tiếp theo hoặc Servlet đích.
- Không gọi chain.doFilter để kết thúc request sớm, ví dụ trả về 401 hoặc 403.
- Thực hiện công việc sau khi Filter/Servlet phía sau hoàn tất.

~~~mermaid
sequenceDiagram
    participant Client
    participant ValveA as Host / Context Valve
    participant ValveB as Wrapper Valve
    participant F1 as Authentication Filter
    participant F2 as Trace Filter
    participant Servlet
    Client->>ValveA: Request
    ValveA->>ValveB: invoke(next)
    ValveB->>F1: Filter chain
    F1->>F2: chain.doFilter()
    F2->>Servlet: chain.doFilter()
    Servlet-->>F2: Response
    F2-->>F1: Response
    F1-->>ValveB: Response
    ValveB-->>ValveA: Response
    ValveA-->>Client: Response
~~~

Trong thực tế, các Valve có thể được đặt ở nhiều cấp khác nhau; sơ đồ chỉ minh họa quan hệ bao quanh giữa lớp Valve và Filter chain. Nếu một Valve không gọi Valve kế tiếp hoặc một Filter không gọi chain.doFilter, request sẽ không tiếp tục theo đường xử lý bình thường.

## 4. So sánh phạm vi tác động

Phạm vi là khác biệt quan trọng nhất khi quyết định dùng Filter hay Valve.

| Vị trí cấu hình | Phạm vi điển hình |
|---|---|
| Filter trong một web application | Những request của ứng dụng khớp URL/Servlet mapping và dispatcher type |
| Valve tại Wrapper | Request đi qua Wrapper/Servlet tương ứng |
| Valve tại Context | Các request thuộc một web application |
| Valve tại Host | Các request thuộc những ứng dụng trên virtual host đó |
| Valve tại Engine | Các request đi qua Engine, thường bao phủ nhiều Host |

Một Filter khai báo trong ứng dụng A không tự động áp dụng cho ứng dụng B. Muốn dùng lại Filter ở nhiều ứng dụng, cần đóng gói thư viện và khai báo cấu hình ở từng ứng dụng hoặc tạo cơ chế triển khai phù hợp.

Ngược lại, một Valve gắn ở Host hoặc Engine có thể áp dụng cho nhiều ứng dụng mà không cần chỉnh từng WAR. Đây là lý do Valve thường được dùng cho chính sách hoặc chức năng ở lớp Tomcat. Tuy nhiên, phạm vi rộng cũng làm tăng ảnh hưởng của một lỗi cấu hình hoặc lỗi triển khai Valve.

### 4.1. Ví dụ chọn phạm vi

Giả sử một Tomcat có hai ứng dụng:

- /shop chạy trên Host shop.example.com.
- /admin chạy trên cùng Host đó.

Nếu chỉ muốn kiểm tra quyền truy cập các URL quản trị của ứng dụng admin, Filter trong ứng dụng admin là lựa chọn tự nhiên. Nếu muốn ghi access log cho mọi ứng dụng trên Host, AccessLogValve ở cấp Host phù hợp hơn. Nếu muốn chuẩn hóa địa chỉ client từ một reverse proxy tin cậy cho nhiều Host, có thể cân nhắc RemoteIpValve ở cấp phù hợp với kiến trúc triển khai.

## 5. So sánh API và dữ liệu request/response

| Tiêu chí | Servlet Filter | Tomcat Valve |
|---|---|---|
| API | Servlet API, thuộc nền tảng Jakarta Servlet hoặc Java EE cũ | API riêng của Tomcat, thuộc Catalina |
| Kiểu request/response | ServletRequest/ServletResponse; thường dùng HttpServletRequest/HttpServletResponse | org.apache.catalina.connector.Request và Response |
| Cách chuyển tiếp | FilterChain.doFilter(request, response) | Valve kế tiếp qua getNext().invoke(request, response) |
| Bọc request/response | Có Servlet wrapper chuẩn | Làm việc trực tiếp với đối tượng request/response của Tomcat; không dùng Servlet Filter wrapper như cơ chế chính |
| Mapping | URL pattern, Servlet name và dispatcher type | Vị trí Valve trong Pipeline của Container |
| Tính di động | Có thể dùng trên các servlet container tuân thủ cùng phiên bản Servlet API | Gắn với Tomcat và phiên bản API nội bộ tương ứng |
| Mục đích thường gặp | Logic ở tầng web application | Logic ở tầng container/server |

Filter dùng kiểu API chuẩn của Servlet nên mã thường dễ mang sang một servlet container khác nếu ứng dụng không phụ thuộc API riêng của Tomcat. Valve có thể truy cập khả năng đặc thù của Catalina, nhưng đổi lại mã nguồn và binary phụ thuộc vào Tomcat.

Một Filter thường nhận đối tượng request/response theo abstraction của Servlet API. Valve làm việc với đối tượng của Tomcat, vì vậy có thể truy cập một số thông tin và khả năng ở tầng connector/container mà Servlet API không chuẩn hóa. Khi dùng các API nội bộ đó, cần kiểm tra tương thích khi nâng phiên bản Tomcat.

## 6. Cấu hình và thứ tự thực thi

### 6.1. Khai báo Filter

Filter có thể được khai báo bằng annotation, deployment descriptor web.xml hoặc đăng ký động qua ServletContext. Ví dụ dùng annotation:

~~~java
import jakarta.servlet.DispatcherType;
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.FilterConfig;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;

@WebFilter(
    urlPatterns = "/*",
    dispatcherTypes = DispatcherType.REQUEST
)
public class RequestIdFilter implements Filter {

    @Override
    public void init(FilterConfig config) throws ServletException {
        // Đọc cấu hình hoặc chuẩn bị tài nguyên ở phạm vi ứng dụng.
    }

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {
        String requestId = UUID.randomUUID().toString();
        request.setAttribute("requestId", requestId);

        if (response instanceof HttpServletResponse) {
            ((HttpServletResponse) response)
                    .setHeader("X-Request-Id", requestId);
        }

        chain.doFilter(request, response);
    }

    @Override
    public void destroy() {
        // Giải phóng tài nguyên do Filter sở hữu.
    }
}
~~~

Ví dụ tạo request ID mới cho mỗi dispatch kiểu REQUEST. Trong hệ thống thực tế, nếu cần giữ cùng một ID xuyên qua nhiều dịch vụ, ứng dụng phải xác định cách tiếp nhận và xác thực ID do upstream gửi đến; không nên tin một header tùy ý từ client mà không có quy tắc kiểm soát.

Khi khai báo Filter trong web.xml, thứ tự các khai báo và mapping ảnh hưởng thứ tự Filter được áp dụng. Filter có thể được ánh xạ theo URL pattern, Servlet name và dispatcher type. Với đăng ký động, ứng dụng cũng có thể chỉ định mapping và thứ tự đăng ký theo quy tắc của Servlet API.

### 6.2. Khai báo Valve

Valve được khai báo trong cấu hình Tomcat tại Container sở hữu Pipeline. Ví dụ, AccessLogValve có thể được đặt bên trong Host để ghi access log cho các ứng dụng thuộc Host:

~~~xml
<Host
    name="shop.example.com"
    appBase="webapps"
    unpackWARs="true"
    autoDeploy="true">

    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="shop_access"
        suffix=".txt"
        pattern="common" />
</Host>
~~~

Đây là đoạn cấu hình minh họa trong cấu trúc server.xml; khi áp dụng cần đặt Valve vào đúng Host đã khai báo và kiểm tra các thuộc tính theo phiên bản Tomcat đang chạy. Valve khác có thể được cấu hình ở Engine, Host hoặc Context tùy chức năng và phạm vi mong muốn.

Với Valve tùy chỉnh, lớp triển khai thường mở rộng ValveBase và cài đặt phương thức invoke. Lớp đó phải nằm ở vị trí classloader mà Tomcat có thể nạp khi khởi tạo cấu hình, đồng thời phải tương thích với API của phiên bản Tomcat đang dùng.

~~~java
import jakarta.servlet.ServletException;
import java.io.IOException;
import org.apache.catalina.connector.Request;
import org.apache.catalina.connector.Response;
import org.apache.catalina.valves.ValveBase;

public class RequestTimingValve extends ValveBase {

    @Override
    public void invoke(Request request, Response response)
            throws IOException, ServletException {
        long startedAt = System.nanoTime();
        try {
            getNext().invoke(request, response);
        } finally {
            long elapsedNanos = System.nanoTime() - startedAt;
            getContainer().getLogger().info(
                "Request processing time (ns): " + elapsedNanos
            );
        }
    }
}
~~~

Đoạn mã minh họa cách Valve bao quanh lời gọi kế tiếp. Khi triển khai thực tế, cần hoàn thiện định dạng log, xử lý trường hợp không có Valve kế tiếp nếu cấu trúc Pipeline cho phép, tránh ghi dữ liệu nhạy cảm và bảo đảm logging không tạo thêm nút thắt hiệu năng.

### 6.3. Thứ tự và khả năng dừng request

Với Filter, thứ tự chạy được quyết định bởi mapping và quy tắc của Servlet container. Filter đầu tiên có thể gọi Filter tiếp theo bằng chain.doFilter. Khi lời gọi này quay về, Filter có thể thực hiện xử lý hậu kỳ trước khi response hoàn tất.

Với Valve, thứ tự được quyết định bởi Pipeline của Container. Valve gọi Valve kế tiếp bằng invoke. Valve có thể thực hiện công việc trước lời gọi tiếp theo và trong khối finally thực hiện công việc sau khi request đã đi qua phần còn lại của Pipeline.

Cả hai đều có thể dừng luồng xử lý:

- Filter có thể không gọi chain.doFilter, đặt status và ghi response.
- Valve có thể không gọi Valve kế tiếp, đặt trạng thái response hoặc xử lý lỗi theo chính sách container.

Việc dừng request cần được thực hiện có chủ đích. Nếu Filter hoặc Valve quên chuyển tiếp request trong nhánh xử lý bình thường, ứng dụng có thể trả về response rỗng hoặc trạng thái không mong muốn.

## 7. Vòng đời và quản lý tài nguyên

Filter và Valve đều là đối tượng được dùng lại để phục vụ nhiều request. Chúng không được tạo mới cho từng request. Vì nhiều thread có thể gọi cùng một instance đồng thời, trạng thái mutable đặt trong field cần được bảo vệ hoặc thiết kế thread-safe.

### 7.1. Vòng đời Filter

Vòng đời Filter gắn với web application:

1. Tomcat đọc cấu hình Filter và tạo instance khi khởi tạo ứng dụng hoặc khi Filter được cần đến theo cấu hình.
2. Container gọi init(FilterConfig) một lần cho instance để truyền cấu hình và ServletContext liên quan.
3. Container gọi doFilter cho các request/dispatch khớp mapping.
4. Khi web application dừng hoặc được reload, container gọi destroy để Filter giải phóng tài nguyên.

Filter có thể đọc init parameter, truy cập ServletContext và sử dụng các abstraction của Servlet API. Khi ứng dụng redeploy, Filter instance của ứng dụng cũ được hủy và instance mới được tạo theo cấu hình mới.

Nếu Filter tạo thread nền, timer, connection hoặc đăng ký listener toàn cục, nó phải dừng hoặc hủy các tài nguyên đó trong destroy. Nếu không, tài nguyên có thể giữ classloader cũ và gây rò rỉ bộ nhớ qua nhiều lần redeploy.

### 7.2. Vòng đời Valve

Vòng đời Valve gắn với Catalina Container và Pipeline nơi Valve được lắp vào. Valve thường được Tomcat tạo từ cấu hình khi khởi tạo cấu trúc Container; lifecycle của Valve được quản lý cùng quá trình khởi động, dừng hoặc hủy Container/Pipeline tương ứng.

ValveBase tham gia lifecycle của Tomcat và cung cấp các hook nội bộ như khởi tạo, bắt đầu, dừng và hủy. Lớp Valve tùy chỉnh thường tập trung triển khai invoke; nếu cần cấp phát tài nguyên dài hạn, phải dùng đúng hook lifecycle và giải phóng chúng khi Valve dừng hoặc bị hủy.

Phạm vi cấu hình ảnh hưởng thời gian sống thực tế:

- Valve ở Engine hoặc Host thường tồn tại cùng Container cấp đó, có thể tiếp tục tồn tại khi một web application con được redeploy.
- Valve ở Context gắn với vòng đời của Context ứng dụng.
- Valve ở Wrapper gắn với Container quản lý Servlet tương ứng.

Do đó, không nên giả định rằng mọi lần redeploy một WAR đều tạo lại Valve ở Engine hoặc Host. Ngược lại, một Valve đặt trong Context có thể bị dừng và tạo lại khi Context được reload.

### 7.3. So sánh vòng đời

| Khía cạnh | Filter | Valve |
|---|---|---|
| Chủ sở hữu | Web application | Catalina Container/Pipeline |
| Khởi tạo | Container tạo instance và gọi init(FilterConfig) | Tomcat tạo từ cấu hình và quản lý lifecycle của Valve |
| Xử lý request | doFilter theo mapping và dispatcher type | invoke khi request đi qua Pipeline có Valve |
| Kết thúc | destroy khi ứng dụng dừng/reload | lifecycle stop/destroy theo Container/Pipeline |
| Cấu hình runtime | Servlet mapping, init parameter, ServletContext | Thuộc tính Valve và cấu hình Container |
| Phạm vi redeploy | Theo web application chứa Filter | Phụ thuộc cấp Container đặt Valve |

Với cả hai, việc giải phóng tài nguyên phải tương ứng với nơi sở hữu tài nguyên. Không giữ request, response hoặc dữ liệu người dùng trong field của instance sau khi request kết thúc.

## 8. Nên dùng Filter hay Valve?

| Yêu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Kiểm tra quyền dựa trên user, role hoặc session của ứng dụng | Filter | Có ServletContext, HttpServletRequest và mapping theo URL |
| Thêm header hoặc request ID cho một ứng dụng | Filter | Logic thuộc ứng dụng và dùng API chuẩn |
| Bọc request để đọc body hoặc chuẩn hóa dữ liệu cho Servlet | Filter | Servlet wrapper được thiết kế cho mục đích này |
| Ghi access log chung cho nhiều ứng dụng của một Host | AccessLogValve | Đặt ở Host để áp dụng tập trung |
| Chuẩn hóa thông tin IP/scheme từ reverse proxy tin cậy | RemoteIpValve | Xử lý thông tin request ở lớp Tomcat trước khi ứng dụng đọc |
| Áp dụng một chính sách container cho nhiều web application | Valve ở cấp phù hợp | Phạm vi có thể là Context, Host hoặc Engine |
| Cần mã chạy trên nhiều servlet container | Filter | API thuộc Servlet specification |
| Cần truy cập API đặc thù Catalina | Valve | Valve được tích hợp trực tiếp vào Tomcat Pipeline |

Quy tắc lựa chọn thực tế:

1. Nếu yêu cầu gắn với nghiệp vụ, user, session hoặc URL của một ứng dụng, bắt đầu với Filter.
2. Nếu yêu cầu thuộc vận hành Tomcat và cần áp dụng trước khi đi vào ứng dụng hoặc trên nhiều ứng dụng, xem xét Valve.
3. Nếu cần triển khai trên nhiều servlet container, ưu tiên Filter và Servlet API chuẩn.
4. Nếu dùng Valve tùy chỉnh, chấp nhận phụ thuộc phiên bản Tomcat và kiểm thử khi nâng cấp.
5. Đặt extension point ở phạm vi hẹp nhất đáp ứng yêu cầu để giới hạn ảnh hưởng khi có lỗi.

Filter và Valve có thể bổ sung cho nhau. Ví dụ, RemoteIpValve chuẩn hóa địa chỉ client ở lớp Tomcat; Filter trong ứng dụng sau đó dùng thông tin request đã được container xử lý để ghi trace hoặc áp dụng quy tắc nghiệp vụ.

## 9. Những lỗi thiết kế thường gặp

### 9.1. Dùng Valve cho logic nghiệp vụ của một ứng dụng

Một Valve đặt ở Engine hoặc Host có thể ảnh hưởng nhiều ứng dụng. Nếu logic phụ thuộc role, session hoặc cấu hình nghiệp vụ riêng của một WAR, đưa nó vào Valve toàn cục làm tăng liên kết giữa cấu hình server và ứng dụng. Filter thường phù hợp hơn vì có Servlet API và mapping rõ ràng.

### 9.2. Dùng Filter để thay đổi cấu hình connector

Filter chỉ được gọi sau khi request đã đi vào web application. Nó không phải điểm mở rộng phù hợp để thay đổi cách Connector tiếp nhận kết nối, chuẩn hóa thông tin proxy ở lớp server hoặc cấu hình listener/cổng. Những việc này thuộc cấu hình Tomcat hoặc Valve phù hợp.

### 9.3. Đặt Valve ở phạm vi quá rộng

Một Valve lỗi tại Engine có thể làm gián đoạn request của nhiều Host và ứng dụng. Trước khi triển khai, xác định chính xác Container sở hữu Pipeline, kiểm thử trên môi trường staging và có cách rollback cấu hình.

### 9.4. Không xử lý đồng thời an toàn

Một instance Filter hoặc Valve có thể xử lý nhiều request cùng lúc. Không lưu request ID, user hiện tại, start time hoặc đối tượng request trong field dùng chung. Hãy dùng biến cục bộ, request attribute hoặc cấu trúc đồng bộ phù hợp.

### 9.5. Quên giải phóng tài nguyên

Thread nền, executor, timer, file handle hoặc connection do Filter/Valve tạo ra phải được đóng theo lifecycle của chính thành phần đó. Nếu tài nguyên thuộc ứng dụng, giải phóng khi Filter destroy hoặc ứng dụng dừng. Nếu tài nguyên thuộc Valve, giải phóng khi Valve dừng/hủy theo lifecycle của Container.

### 9.6. Tin forwarded header từ mọi client

RemoteIpValve và các cơ chế xử lý forwarded header chỉ an toàn khi Tomcat xác định đúng proxy đáng tin cậy. Nếu client có thể tự gửi X-Forwarded-For hoặc X-Forwarded-Proto và Tomcat tin các giá trị đó, log, redirect, URL tuyệt đối hoặc kiểm soát truy cập dựa trên IP có thể bị sai lệch.

## 10. Ví dụ luồng xử lý kết hợp

Giả sử Tomcat chạy hai ứng dụng trên cùng Host. Host có AccessLogValve; Context của ứng dụng shop có một Valve đo thời gian; ứng dụng shop đăng ký RequestIdFilter và AuthenticationFilter.

~~~mermaid
flowchart TD
    R[HTTP request] --> H[Host AccessLogValve]
    H --> C[Shop Context Pipeline]
    C --> V[Context Timing Valve]
    V --> W[Wrapper Pipeline]
    W --> F1[RequestIdFilter]
    F1 --> F2[AuthenticationFilter]
    F2 --> S[Shop Servlet]
    S --> F2
    F2 --> F1
    F1 --> W
    W --> V
    V --> C
    C --> H
    H --> O[HTTP response]
~~~

Trong luồng này:

1. AccessLogValve ghi nhận request ở phạm vi Host, nên có thể ghi cả request của ứng dụng khác cùng Host.
2. Context Timing Valve chỉ đo request đi qua Context của shop.
3. RequestIdFilter tạo hoặc xác lập request ID ở phạm vi ứng dụng.
4. AuthenticationFilter kiểm tra phiên đăng nhập hoặc quyền truy cập theo chính sách của shop.
5. Servlet thực hiện nghiệp vụ và tạo response.
6. Các Filter và Valve thực hiện phần hậu xử lý sau khi lời gọi tiếp theo hoàn tất.

Nếu AuthenticationFilter từ chối request và không gọi chain.doFilter, Servlet không được gọi. Tuy nhiên, các Valve bao quanh Context vẫn có thể hoàn tất phần hậu xử lý và AccessLogValve vẫn có thể ghi kết quả nếu request đã đi qua vị trí của nó.

## 11. Quy trình triển khai an toàn

Trước khi triển khai Filter hoặc Valve, hãy xác định yêu cầu, phạm vi và chủ sở hữu tài nguyên.

- Viết rõ request nào phải đi qua extension point và request nào không cần.
- Chọn Filter cho logic ở tầng ứng dụng; chọn Valve cho logic ở tầng Tomcat.
- Đặt Filter mapping hoặc Valve vào đúng URL, Servlet, dispatcher type hoặc Container.
- Xác định thứ tự thực thi và hành vi khi thành phần từ chối hoặc lỗi.
- Kiểm tra tính thread-safe vì một instance có thể được nhiều request sử dụng đồng thời.
- Kiểm tra logging không ghi token, cookie, session ID hoặc dữ liệu nhạy cảm.
- Đóng tài nguyên trong đúng lifecycle hook.
- Kiểm thử request bình thường, request lỗi, forward/include/error dispatch và async nếu ứng dụng sử dụng.
- Khi dùng Valve tùy chỉnh, kiểm tra classloader và tương thích API của phiên bản Tomcat đích.
- Triển khai trên môi trường thử nghiệm, kiểm tra log/metric và chuẩn bị rollback.

## 12. Kết luận

Filter và Valve đều có thể quan sát, thay đổi hoặc chặn một request trước khi request đến Servlet, đồng thời có thể thực hiện công việc hậu xử lý khi response quay trở lại. Sự khác biệt cốt lõi nằm ở lớp kiến trúc mà chúng thuộc về: Filter là extension point chuẩn của Servlet trong một web application; Valve là extension point riêng của Tomcat trong Pipeline của Catalina.

Filter phù hợp với logic ứng dụng cần Servlet API, URL mapping, session và khả năng di chuyển giữa các servlet container. Valve phù hợp với chức năng ở lớp Tomcat cần phạm vi từ một Context đến Host hoặc Engine, hoặc cần khả năng đặc thù của Catalina. Chọn đúng phạm vi và gắn việc cấp phát/giải phóng tài nguyên với đúng vòng đời sẽ giúp hệ thống dễ vận hành, kiểm thử và nâng cấp hơn.
