# Kiểm chứng phiên bản ứng dụng thực sự được phục vụ

Sao chép một file WAR mới lên máy chủ hoặc thấy pipeline CI/CD báo *deploy thành công* chưa chứng minh người dùng đang được phục vụ bởi phiên bản mới đó. Trên Apache Tomcat, request còn đi qua reverse proxy, load balancer, virtual host, Context, servlet và đôi khi cả CDN, browser cache hoặc service worker. Một cụm nhiều instance có thể đang chạy các bản khác nhau; thậm chí cùng một Tomcat có thể giữ nhiều phiên bản Context để phục vụ những session cũ.

Mục tiêu của bài học này là xây dựng **chuỗi bằng chứng từ artifact được build đến response mà client nhận được**. Người vận hành cần trả lời được: request cụ thể đã được instance nào xử lý, bởi ứng dụng/Context nào, mã nguồn và artifact nào, và nội dung có bị cache hoặc biến đổi ở lớp nào không?

Bài học thuộc chương **Triển khai ứng dụng** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Các kỹ thuật áp dụng cho WAR chạy trên Tomcat, đặc biệt hữu ích khi triển khai qua nhiều node, parallel deployment và reverse proxy. Ví dụ dùng ứng dụng giả định **orders**; các version, host và địa chỉ mạng chỉ nhằm minh họa.

## 1. Phiên bản đang chạy có nhiều nghĩa

Trước khi kiểm chứng, hãy định nghĩa rõ phiên bản cần biết:

| Khái niệm | Ví dụ | Chứng minh được gì? |
|---|---|---|
| Phiên bản sản phẩm | orders 2.8.0 | Tên phiên bản có ý nghĩa với người dùng; không đảm bảo artifact là duy nhất |
| Git commit | 3a6c921f... | Snapshot mã nguồn được chọn để build, chưa chứng minh cấu hình và artifact thực tế |
| Build ID | ci-4281 | Một lần thực hiện pipeline cụ thể |
| Digest artifact | SHA-256 của WAR cuối cùng | Danh tính byte của file WAR đó |
| Tomcat context path | /orders | URL mapping; không phải phiên bản code |
| Tomcat context version | /orders##00042 | Định danh dùng trong parallel deployment, không mặc nhiên bằng product version |
| Runtime instance | orders-node-b | JVM/Pod/VM thực sự phục vụ request |
| Response/asset version | ETag, asset hash, release marker | Nội dung HTTP mà client nhìn thấy; có thể được cache |

Một tag Git có thể trỏ tới cùng commit nhưng pipeline build bằng dependency hoặc cấu hình khác, cho ra WAR khác. Cùng WAR cũng có thể chạy với các feature flag hoặc cấu hình ngoài khác nhau, tạo hành vi khác nhau. Vì vậy nên phân biệt:

1. **Danh tính build:** version, full commit SHA, build ID, build time.
2. **Danh tính artifact:** SHA-256 của WAR đã được chốt sau khi đóng gói.
3. **Danh tính triển khai:** môi trường, Host, Context, node, thời điểm deploy.
4. **Danh tính response:** phiên bản thực tế sinh ra nội dung của request được quan sát.

Không lấy tên file orders.war, trang Tomcat đang chạy, hoặc chỉ số HTTP 200 OK làm bằng chứng đủ mạnh cho danh tính ứng dụng.

## 2. Đường đi request có thể che giấu phiên bản thực

~~~mermaid
flowchart TD
    C["Browser / API client"] --> K{"Browser cache / Service worker"}
    K -->|Hit| OLD["Nội dung đã lưu trên client"]
    K -->|Network| CDN["CDN / reverse proxy cache"]
    CDN -->|Hit| CACHED["Response cache tại edge"]
    CDN -->|Miss| LB["Load balancer / reverse proxy"]
    LB --> A["Tomcat node A"]
    LB --> B["Tomcat node B"]
    A --> CA["Host / Context / Servlet"]
    B --> CB["Host / Context / Servlet"]
    CA --> DA["Runtime build A"]
    CB --> DB["Runtime build B"]
~~~

Sơ đồ cho thấy ít nhất bốn lý do người dùng vẫn thấy giao diện cũ sau một lần deploy được báo thành công:

- Một node còn phục vụ build cũ hoặc vẫn đang nhận traffic vì chưa được thay thế trong rollout.
- Session affinity đưa một nhóm client về node hoặc Context version cũ.
- CDN, reverse proxy, browser cache hoặc service worker trả nội dung đã lưu.
- HTML mới được tải nhưng JavaScript/CSS asset cũ vẫn được giữ, hoặc ngược lại.

**Nguyên tắc điều tra:** lấy bằng chứng ở đường public mà người dùng thật đi qua, rồi đối chiếu với từng backend, deployment record và artifact. Kiểm tra riêng localhost trên một máy chỉ cho biết trạng thái của máy đó.

## 3. Thiết kế dấu vân tay phiên bản từ lúc build

Cách đáng tin cậy nhất là tạo metadata **bất biến** tại thời điểm build, đóng gói nó vào WAR và làm cho ứng dụng có thể cung cấp metadata đó qua một endpoint chẩn đoán có kiểm soát.

Ví dụ file được CI tạo trước khi đóng WAR:

~~~properties
# Được tạo từ pipeline, không chỉnh tay trong production
app.name=orders
app.version=2.8.0
git.commit=3a6c921f8b10f06142cf8895909a12d88d448202
build.id=ci-4281
build.time=2026-11-28T05:10:00Z
~~~

Pipeline đưa file này vào WEB-INF/classes/build-info.properties trong WAR. Nó nằm trên classpath ứng dụng và có thể được Servlet đọc qua classloader của web application.

**Quan trọng:** không cố gắng nhúng SHA-256 của *chính file WAR cuối cùng* vào bên trong WAR đó: thay đổi nội dung WAR để nhúng digest sẽ làm digest thay đổi. Thay vào đó, tính digest **sau khi đóng gói xong**, lưu trong artifact registry, deployment manifest hoặc bản ghi phát hành có chữ ký/kiểm soát truy cập. Nối build ID và commit SHA trong WAR với digest của artifact ở hồ sơ phát hành.

### Trường metadata nên duy trì

| Trường | Nguồn và thời điểm ghi | Dùng khi |
|---|---|---|
| app.version | Release process trước build | Đọc nhanh phiên bản chức năng |
| git.commit | CI checkout revision cụ thể | So sánh mã nguồn |
| build.id | CI tạo theo lần build | Truy hồi log, dependency và artifact |
| build.time | CI, chuẩn UTC ISO 8601 | Sắp xếp các lần build; không thay thế commit |
| war.sha256 | Tính sau khi WAR hoàn chỉnh, lưu bên ngoài WAR | Chứng thực đúng byte artifact |
| deployment.id | CD cấp cho mỗi rollout | Đối chiếu rollout và node |
| instance.id | Runtime cấp riêng cho node/pod | Phân biệt các backend đang phục vụ |
| context.version | Tomcat cấp cho parallel deployment | Phân biệt các bản cùng context path |

Không để hostname ngẫu nhiên hoặc timestamp hiện tại thay cho build ID: hai request cùng một build có thể đến hai node khác nhau, và thời gian trả response không nói lên lúc nào artifact được build.

## 4. Cung cấp endpoint kiểm chứng từ chính ứng dụng

Ứng dụng nên có endpoint nhẹ chẳng hạn GET /orders/internal/version, trả về build metadata đã được nhúng vào đúng WAR đang phục vụ request. Endpoint có thể trả JSON hoặc text; ví dụ đơn giản dưới đây trả text/plain, giúp dễ dùng bằng curl và tránh phải thêm dependency JSON.

Ví dụ cho **Tomcat 10.1/11 với namespace jakarta.servlet**:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

@WebServlet("/internal/version")
public class VersionServlet extends HttpServlet {
    private final Properties build = new Properties();

    @Override
    public void init() throws ServletException {
        try (InputStream in = getClass().getClassLoader()
                .getResourceAsStream("build-info.properties")) {
            if (in == null) {
                throw new ServletException("Missing build-info.properties");
            }
            build.load(in);
        } catch (IOException ex) {
            throw new ServletException("Unable to read build metadata", ex);
        }
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store, max-age=0");
        response.setHeader("Pragma", "no-cache");

        Object contextVersion = getServletContext()
                .getAttribute("org.apache.catalina.webappVersion");
        String instanceId = System.getProperty("app.instance.id", "unknown");

        var out = response.getWriter();
        out.println("app.name=" + build.getProperty("app.name", "unknown"));
        out.println("app.version=" + build.getProperty("app.version", "unknown"));
        out.println("git.commit=" + build.getProperty("git.commit", "unknown"));
        out.println("build.id=" + build.getProperty("build.id", "unknown"));
        out.println("context.version=" +
                (contextVersion == null ? "" : contextVersion));
        out.println("instance.id=" + instanceId);
    }
}
~~~

Đối với **Tomcat 9**, đổi các import Servlet sang javax.servlet.* và kiểm tra mức API tương ứng. Các trường trong ví dụ là metadata do pipeline sinh ra; không đưa secret, token, password, connection string hoặc giá trị environment nhạy cảm vào response.

org.apache.catalina.webappVersion là thuộc tính ServletContext mà Tomcat cung cấp cho version của web application khi dùng parallel deployment. Đây là phiên bản Context được Tomcat nhận diện, có thể khác app.version do nhóm phát triển gắn cho sản phẩm.

Endpoint phải được **giới hạn truy cập** bằng mạng nội bộ, authentication/authorization hoặc hệ thống quản trị phù hợp. no-store giúp tránh cache response nhưng không thay thế kiểm soát CDN/proxy và không phải cơ chế bảo mật. Nếu không muốn công khai metadata build, có thể ghi cùng dấu vân tay vào startup log và các structured log/trace nội bộ, sau đó đối chiếu bằng request ID.

### Response minh họa

~~~text
HTTP/1.1 200 OK
Content-Type: text/plain;charset=UTF-8
Cache-Control: no-store, max-age=0

app.name=orders
app.version=2.8.0
git.commit=3a6c921f8b10f06142cf8895909a12d88d448202
build.id=ci-4281
context.version=00042
instance.id=orders-node-b
~~~

Đây là bằng chứng **runtime response** từ code chạy trong Context tương ứng; mạnh hơn việc chỉ nhìn file WAR nằm trên đĩa. Tuy nhiên vẫn cần đối chiếu request đó đi đến đúng backend và không bị hệ thống cache/biến đổi câu trả lời.

## 5. Kiểm chứng artifact được build và chuyển giao

Trước khi deploy, chốt một artifact bất biến ở CI. Quy trình cơ bản:

1. Build từ commit SHA xác định; ghi rõ JDK, build tool và dependency lock/BOM quan trọng.
2. Đưa build-info.properties vào WAR trong giai đoạn packaging.
3. Đóng WAR và tính SHA-256 của file **sau cùng**.
4. Upload artifact lên kho theo version hoặc digest bất biến; tránh dùng tag có thể ghi đè làm nguồn chứng cứ duy nhất.
5. Ghi release record: app.version, commit, build ID, checksum, môi trường đích và thời gian triển khai.

Trên Linux, kiểm tra checksum:

~~~bash
sha256sum orders-2.8.0.war
~~~

Trên PowerShell:

~~~powershell
Get-FileHash -LiteralPath "C:\releases\orders-2.8.0.war" -Algorithm SHA256
~~~

Kiểm tra metadata đóng gói:

~~~bash
jar tf orders-2.8.0.war | grep 'WEB-INF/classes/build-info.properties'
~~~

Có thể trích file này từ WAR bằng jar xf trong một thư mục tạm của môi trường chẩn đoán, nhưng không ghi đè vào cây triển khai đang chạy. Việc có metadata bên trong WAR giúp phát hiện artifact khác với dự kiến, nhưng vẫn chưa chứng minh người dùng đang nhận response từ WAR này.

### So sánh artifact tại nơi triển khai

Đối chiếu checksum artifact đã tải về node với digest trong release record. Đặc biệt chú ý:

- File WAR trên node có cùng SHA-256 với file đã được duyệt không?
- Pipeline có thật sự deploy theo digest bất biến hay dùng tên latest có thể bị thay đổi?
- File mới có được copy vào đúng CATALINA_BASE của tiến trình đang chạy không?
- Ứng dụng đang chạy từ WAR này, từ thư mục exploded, hay từ docBase bên ngoài?
- Có cơ chế rollback, symlink hoặc volume mount trỏ đến artifact cũ không?

Khi dùng unpackWARs=true, Tomcat có thể mở rộng WAR thành thư mục ứng dụng. Việc nhìn thấy một WAR mới trên đĩa không đủ để suy ra thư mục exploded đã được cập nhật và Context đã redeploy thành công. Phải kiểm tra log deploy cùng phiên bản trả về từ runtime.

## 6. Xác định đúng Tomcat instance, Host và Context

Một server có thể cài nhiều Tomcat instance, dùng chung CATALINA_HOME nhưng có CATALINA_BASE khác nhau. Mỗi instance có server.xml, Host appBase, context descriptor và tập web application riêng. Cần xác định **đúng tiến trình Java nhận request**, sau đó lần theo cấu hình Host và Context của nó.

Các thông tin tối thiểu:

- PID, user chạy Tomcat và command line của JVM.
- CATALINA_BASE và CATALINA_HOME thực tế của tiến trình.
- Connector port, address, Engine name, Host name và defaultHost.
- Context path (ví dụ /orders), context version nếu parallel deployment.
- appBase, docBase, WAR hoặc exploded directory tương ứng.
- Thời gian startup/deploy trong log, trạng thái Context và endpoint kiểm chứng.

Trên Linux, các lệnh chỉ đọc tham khảo:

~~~bash
ps -efww | grep '[o]rg.apache.catalina.startup.Bootstrap'
ss -lntp
~~~

Nếu có quyền attach JVM:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.system_properties
~~~

Thay phần <pid> bằng PID thực tế. Lệnh xem system properties có thể lộ cấu hình nhạy cảm, nên chỉ dùng trong kênh quản trị có quyền phù hợp và tránh chia sẻ output nguyên vẹn. CATALINA_BASE có thể được cấu hình bằng thuộc tính catalina.base trên command line.

### Tomcat Manager cung cấp bằng chứng gì?

Nếu Manager đã được cài và bật cho virtual host tương ứng, giao diện text có thể liệt kê các Context đang triển khai:

~~~bash
curl --fail-with-body -u deployer \
  http://127.0.0.1:8080/manager/text/list
~~~

curl sẽ hỏi mật khẩu khi chỉ truyền username với -u. Dùng tài khoản có vai trò manager-script và giới hạn Manager ở mạng quản trị tin cậy; không đăng nhập bằng cách đặt password trực tiếp trong lệnh hoặc URL. Nếu bản curl cũ không hỗ trợ --fail-with-body, có thể dùng -f và đọc HTTP status riêng.

Kết quả minh họa:

~~~text
OK - Listed applications for virtual host localhost
/orders:running:12:orders##00042
/orders:running:3:orders##00041
/:running:0:ROOT
~~~

Danh sách này cho biết Context nào đang ở trạng thái running/stopped, số session hoạt động và context name. Nó **không tự chứng minh Git commit, digest WAR, endpoint version, hoặc tất cả node trong cụm**. Manager chỉ quan sát Tomcat instance/Host mà lời gọi đi tới. Nếu không cài Manager, dùng log triển khai, JMX, health/readiness và endpoint của ứng dụng theo cơ chế quản trị khác.

### Đọc deployment log

Tìm các log tương ứng với lúc Host deploy, reload hoặc redeploy WAR. Hãy phân biệt:

- **Deploy success:** Tomcat đã tạo và start Context; vẫn cần kiểm tra endpoint nghiệp vụ.
- **Deploy failed:** WAR có thể nằm trên đĩa nhưng ứng dụng chưa hoạt động.
- **Reload:** Context được stop/start để đọc lại một số thay đổi; không chứng minh artifact mới đã được deploy theo đúng release record.
- **Redeploy:** Context cũ được thay thế theo cơ chế triển khai; cần kiểm tra session, classloader và thời điểm nhận traffic.

Nếu ứng dụng dùng Context descriptor bên ngoài (ví dụ tại conf/Catalina/localhost), docBase có thể trỏ tới nơi khác với appBase mặc định. Không xác định nguồn artifact chỉ từ tên file trong webapps.

## 7. Kiểm chứng response ở đường public và từng backend

**Một request public** chứng minh phiên bản mà một lần định tuyến cụ thể trả về; chưa chứng minh tất cả node đều đồng nhất. Nên kiểm tra hai lớp:

1. Từ bên ngoài qua đúng domain, HTTPS, proxy/CDN và cookie của người dùng.
2. Trực tiếp từng backend từ mạng nội bộ được phép truy cập, vẫn giữ đúng Host và context path.

### Kiểm tra public

~~~bash
curl -i -H "Cache-Control: no-cache" \
  https://app.example.com/orders/internal/version
~~~

Ghi lại status, response body, Date, Cache-Control, Via, Age, X-Cache (nếu có), Request-ID hoặc Trace-ID. Header Cache-Control trong request chỉ là yêu cầu với cache trung gian, **không bảo đảm** browser, CDN hoặc service worker sẽ bỏ qua mọi bản đã lưu. Endpoint phải được bảo vệ; chạy lệnh với credentials được phép thông qua cơ chế an toàn, tránh đưa secret lên shell history.

Nếu cần buộc DNS trỏ tới một địa chỉ public cụ thể nhưng vẫn giữ TLS SNI và Host theo tên miền:

~~~bash
curl --resolve app.example.com:443:203.0.113.10 \
  https://app.example.com/orders/internal/version
~~~

Ví dụ này chọn địa chỉ public 203.0.113.10 (địa chỉ tài liệu), **không** bảo đảm bỏ qua load balancer/CDN tại địa chỉ đó. Để xác minh từng Tomcat node, cần gọi trực tiếp backend bằng đường mạng nội bộ.

### Kiểm tra từng backend Tomcat

~~~bash
curl -i --connect-timeout 3 --max-time 10 \
  -H "Host: app.example.com" \
  http://10.0.1.11:8080/orders/internal/version

curl -i --connect-timeout 3 --max-time 10 \
  -H "Host: app.example.com" \
  http://10.0.1.12:8080/orders/internal/version
~~~

Địa chỉ 10.0.1.11 và 10.0.1.12 chỉ là ví dụ nội bộ. Host header quan trọng vì Tomcat Engine chọn virtual Host theo tên host; thiếu hoặc sai Host có thể dẫn đến ứng dụng khác. Các lệnh này giả định Connector nội bộ dùng HTTP. Nếu backend dùng HTTPS và yêu cầu SNI/certificate, phải dùng HTTPS với Host/SNI hợp lệ, chẳng hạn curl --resolve trỏ vào đúng IP backend.

So sánh ít nhất bốn trường ở mỗi node: build ID, full commit SHA, context version và instance ID. Nếu đều giống nhau mà hành vi vẫn khác, kiểm tra artifact digest, cấu hình ngoài, feature flag, dependency hoặc dữ liệu/session.

### Vì sao cần nhiều lần request?

Trong cụm có load balancing, một lần gọi public có thể chỉ chạm một node. Chạy nhiều request trong một khoảng ngắn, có kiểm soát session/cookie, rồi đối chiếu request ID với access log của proxy để biết upstream nào thực sự được chọn. Không suy luận rằng kết quả lặp lại nhiều lần đã phủ hết node: thuật toán sticky session, weighted routing hoặc canary có thể liên tục chọn cùng backend.

Để có bằng chứng chắc chắn cho toàn cụm, lấy danh sách backend từ hệ thống điều phối/ingress đang sử dụng, kiểm tra từng instance, rồi xác nhận log routing public không còn gửi traffic đến instance ngoài danh sách đủ điều kiện.

## 8. Parallel deployment: cùng URL nhưng nhiều phiên bản Context

Tomcat hỗ trợ triển khai nhiều phiên bản web application với cùng context path theo tên có ký hiệu hai dấu thăng:

~~~text
orders##00041.war -> context path /orders, context version 00041
orders##00042.war -> context path /orders, context version 00042
ROOT##00042.war   -> context path rỗng /, context version 00042
~~~

Trong parallel deployment, **context path** và **context name** không giống nhau. Ví dụ orders##00042.war có context path /orders và context name /orders##00042; người dùng vẫn truy cập /orders. Tên file không cần xuất hiện trực tiếp trên URL.

Quy tắc chọn phiên bản Context trong Tomcat:

1. Request **không có session information** thường được đưa tới phiên bản mới nhất.
2. Request có session information và tìm thấy session tương ứng ở một Context version sẽ được đưa về đúng phiên bản đó.
3. Request có session information nhưng không có session khớp thường được đưa tới phiên bản mới nhất.

Vì vậy, **hai người dùng gọi cùng URL có thể chạy hai phiên bản ứng dụng khác nhau** nếu một người còn session của bản cũ. Browser mới có thể thấy bản mới ngay, trong khi người dùng đã đăng nhập vẫn được phục vụ bởi bản cũ.

Tomcat so sánh context version như chuỗi khi xác định bản mới nhất. Ví dụ tên 00042 sắp xếp đúng sau 00041; nhưng version 9 có thể sắp xếp sau 10 theo thứ tự chuỗi không mong đợi. Nên dùng tên version có padding đồng nhất hoặc một quy tắc chuỗi có thứ tự rõ ràng.

Để xác nhận đúng version trong request, kết hợp:

- Endpoint runtime có context.version từ ServletContext.
- Manager text/list trên đúng Host/instance.
- Thông tin session và route trong request, access log và deployment log.
- Danh sách artifact Context đang được Tomcat quản lý.

Không tự động xóa context version cũ chỉ vì Manager còn liệt kê hai bản. Trước khi dọn bản cũ, cần kiểm tra lượng session, chiến lược draining, rollback, thời hạn session và chính sách undeployOldVersions của Host.

## 9. Phân biệt phiên bản backend với nội dung bị cache

Một backend có thể chạy đúng build nhưng browser vẫn hiển thị giao diện cũ. Khi đó cần xác định **nội dung đến từ đâu** và response của request có thực sự được tạo bởi Tomcat hay không.

### HTTP cache và conditional request

Các thành phần có thể cache HTML, JSON, JavaScript, CSS, image hoặc response API. Khi debug, kiểm tra:

- **Cache-Control:** public/private, max-age, s-maxage, no-cache, no-store và immutable.
- **ETag / If-None-Match:** định danh đại diện của response; 304 nghĩa là client có thể tái sử dụng body đã lưu.
- **Last-Modified / If-Modified-Since:** cơ chế kiểm tra thay đổi theo thời gian, có độ chính xác và semantics riêng.
- **Age, Via, X-Cache, CF-Cache-Status hoặc header tương đương:** manh mối cho biết proxy/CDN đã dùng cache hay chưa, tùy nhà cung cấp.
- **Vary:** response cache được chia theo những request header nào.

**304 Not Modified không có response body mới.** Nếu client hiển thị code cũ sau một 304, cần kiểm tra object nào trong cache đang được tái sử dụng. ETag có thể được tính từ nội dung, timestamp hoặc quy ước của ứng dụng; ETag tự nó không bảo đảm trùng digest của WAR.

### Đặc thù ứng dụng web frontend

Với ứng dụng có SPA hoặc frontend bundle:

- HTML entrypoint nên có chiến lược cache giúp nhận bản cập nhật đúng lúc.
- JS/CSS có tên gắn content hash thường được phép cache lâu vì URL thay đổi khi nội dung thay đổi.
- Nếu HTML mới tham chiếu bundle cũ, hoặc browser giữ HTML cũ tham chiếu bundle đã bị xóa, UI có thể lỗi dù API backend đúng phiên bản.
- Một service worker có thể chủ động trả nội dung từ Cache Storage mà request không đi ra mạng.

Dùng DevTools Network kiểm tra cột Size/Transferred, nguồn ServiceWorker, status, response headers và tên asset. Với service worker, xem Application → Service Workers/Cache Storage và kiểm tra cơ chế update/activation. Không xóa cache người dùng production hàng loạt như cách sửa lỗi mặc định; cần giải quyết chính sách invalidation, revision asset và rollout.

### Endpoint phiên bản nên được bảo vệ khỏi cache

Trên endpoint chẩn đoán, backend đặt Cache-Control: no-store và cấu hình rõ CDN/proxy bypass cache với đường dẫn này. Một query parameter ngẫu nhiên có thể hữu ích để kiểm thử trong môi trường cho phép nhưng không phải giải pháp bảo đảm, vì cache có thể bỏ qua query, rewrite URL hoặc bị service worker can thiệp.

Khi cần đối chiếu, kiểm tra đồng thời:

1. Endpoint phiên bản từ từng backend.
2. Endpoint phiên bản qua public ingress.
3. HTML thực sự tải bởi browser.
4. Danh sách asset hash được HTML tham chiếu.
5. API response được frontend dùng để hiển thị dữ liệu.

Nếu endpoint version đúng mà UI vẫn cũ, hướng điều tra thường dịch sang frontend build, CDN, browser cache, service worker hoặc feature flag thay vì redeploy WAR vô điều kiện.

## 10. Đối chiếu release record với deployment đang hoạt động

Khi triển khai qua nhiều node, nên có một bản ghi nghiệm thu gắn với rollout và có thể truy vết:

| Thuộc tính | Giá trị ví dụ | Bằng chứng |
|---|---|---|
| Environment | staging | CI/CD environment, namespace |
| Expected app.version | 2.8.0 | Release record |
| Expected commit | 3a6c921f... | CI checkout |
| Expected build ID | ci-4281 | CI logs, build-info.properties |
| Expected WAR SHA-256 | sha256:... | Artifact registry và checksum file |
| Expected Context | /orders, version 00042 | Deployment manifest |
| Backend inventory | node-a, node-b, node-c | Load balancer/Kubernetes/CMDB |
| Runtime identity per backend | version, commit, build, instance | Protected version endpoint hoặc startup log |
| Public request proof | request ID, response, upstream | Ingress/proxy log và client capture |
| Acceptance | pass/fail với timestamp UTC | Release verification report |

Tất cả node đang nhận **traffic intended for the release** cần trả về bản dự kiến, ngoại trừ các node còn nằm trong canary/blue-green rollout hoặc các Context cũ cố ý giữ để phục vụ session. Khi còn sự khác biệt, phải nêu rõ đó là trạng thái rollout được dự kiến hay lỗi.

### Một bản ghi tối thiểu theo request

~~~text
utc_time=2026-11-28T06:12:31Z
request_id=req-742fe6
public_url=https://app.example.com/orders/internal/version
upstream=10.0.1.12:8080
instance.id=orders-node-b
app.version=2.8.0
git.commit=3a6c921f8b10f06142cf8895909a12d88d448202
build.id=ci-4281
context.version=00042
result=PASS
~~~

Không ghi credentials vào report. Các IP, request ID và instance ID trong production cũng là dữ liệu vận hành, cần giới hạn nơi chia sẻ phù hợp.

## 11. Triển khai theo giai đoạn: đừng đánh đồng mixed-version với lỗi

Trong rolling update hoặc canary, có thể đồng thời tồn tại bản cũ và bản mới trong một khoảng thời gian. Đó có thể là trạng thái **đúng theo kế hoạch**, miễn hệ thống ghi rõ mức traffic và tiêu chí chuyển giai đoạn.

Ví dụ kế hoạch:

1. Build WAR và lưu digest bất biến.
2. Deploy lên node thử nghiệm hoặc canary.
3. Gọi endpoint version trực tiếp vào canary, xác minh commit, build ID và context version.
4. Chạy smoke test và kiểm tra log, error rate, latency.
5. Đưa phần nhỏ traffic vào canary; xác minh request public được proxy chuyển đúng node.
6. Mở rộng dần rollout, theo dõi từng node.
7. Chỉ đánh dấu hoàn tất khi các backend dự kiến đã chạy đúng release và đáp ứng readiness.

Trong blue-green deployment, mục tiêu là chuyển route từ nhóm blue sang nhóm green. Vì vậy hai nhóm có thể cùng tồn tại; điều quan trọng là routing public đã chuyển sang nhóm nào. Kiểm tra một node green thành công không chứng minh ingress đã ngừng gửi traffic tới blue.

Trong parallel deployment của Tomcat, phiên bản cũ còn phục vụ session hiện hữu có thể là trạng thái chủ ý. Khi nghiệm thu, cần xác định điều kiện nào cho phép version cũ tồn tại và thời hạn dọn dẹp.

## 12. Tình huống thực tế: deploy báo thành công nhưng 1/3 request vẫn là bản cũ

Giả sử CI đã phát hành orders 2.8.0, deployer ghi thành công, nhưng 30% client vẫn nhìn thấy dữ liệu theo logic 2.7.9. Từng bước điều tra:

**Bước 1 — Ghi lại request public.** Gọi endpoint /orders/internal/version qua domain public với request ID và đối chiếu log ingress. Một số response cho build ci-4281; một số trả ci-4210.

**Bước 2 — Kiểm tra các backend.** Gọi trực tiếp từng node:

| Backend | Build ID | Kết quả |
|---|---|---|
| node-a | ci-4281 | Đúng bản mới |
| node-b | ci-4281 | Đúng bản mới |
| node-c | ci-4210 | Còn bản cũ |

**Bước 3 — Đối chiếu load balancer.** Proxy vẫn xem node-c là healthy và chuyển request đến nó; health check chỉ kiểm tra cổng hoặc endpoint liveness nên không phát hiện build sai.

**Bước 4 — Kiểm tra Tomcat trên node-c.** Xác định CATALINA_BASE của process, Host appBase, context descriptor và deployment log. Thấy pipeline chép WAR vào một thư mục khác với docBase mà Context thực tế sử dụng. Điều này giải thích vì sao bước copy file thành công nhưng ứng dụng không đổi.

**Bước 5 — Khắc phục và xác minh.** Sửa deployment target trong pipeline, triển khai lại đúng đường dẫn, chờ Context start/readiness, xác minh checksum và endpoint version trên node-c. Sau đó kiểm tra lại proxy routing và request public.

Nguyên nhân gốc ở đây là **đường dẫn deploy không khớp Context đang phục vụ**, không phải cache hay lỗi trình duyệt. Nếu ba node đều báo ci-4281 nhưng frontend vẫn cũ, hướng điều tra hợp lý chuyển sang CDN, browser cache, service worker và asset manifest.

## 13. Bảng triệu chứng và nguyên nhân cần loại trừ

| Triệu chứng | Khả năng cần kiểm tra | Bằng chứng ưu tiên |
|---|---|---|
| WAR mới nằm trên đĩa nhưng endpoint vẫn bản cũ | Sai CATALINA_BASE/appBase/docBase hoặc deploy chưa có hiệu lực | Process args, Host/Context config, deploy log, endpoint |
| Chỉ một node trả bản cũ | Rollout thiếu node hoặc backend cũ còn trong pool | Gọi trực tiếp từng backend, upstream log |
| Cùng URL nhưng user đăng nhập thấy bản cũ | Parallel deployment, session affinity hoặc sticky session | context.version, cookie/session, Manager list |
| Browser cũ nhưng curl trả bản mới | Browser cache, service worker hoặc frontend asset | DevTools, cache response, asset hashes |
| Curl public khác curl trực tiếp backend | CDN/proxy cache, rewrite, canary hoặc routing | Age/Via/X-Cache, proxy upstream, request ID |
| Version endpoint mới nhưng một API còn behavior cũ | Feature flag/config ngoài, API khác service, dữ liệu chưa migrate | Trace theo request, config release, deployment inventory |
| WAR hash khác build record | Copy nhầm artifact hoặc artifact bị thay đổi | SHA-256 tại CI, registry và node |
| Context running nhưng request lỗi 404 | Sai Host/context path/mapping hoặc proxy rewrite | Host header, Context path, Manager/list, access log |
| Tất cả node mới nhưng static bundle vẫn cũ | CDN cache, assets không content-hash, service worker | HTML reference, asset URL, cache headers |
| Deploy reload nhiều lần không đổi | Context chạy từ WAR không được redeploy đúng cách hoặc dùng external docBase | Log reload/redeploy, docBase, release record |

## 14. Thiết lập một phép kiểm tự động sau triển khai

Verification job nên chạy **sau khi deployment được hệ thống điều phối xác nhận** và trước khi mở rộng traffic. Một kiểm tra có ý nghĩa cần xác minh cả nội dung và nguồn, không chỉ HTTP 200.

Ví dụ Bash trong môi trường nội bộ, khi endpoint đã được phép truy cập:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

expected_build="ci-4281"
url="http://10.0.1.11:8080/orders/internal/version"

body="$(curl --fail --silent --show-error \
  --connect-timeout 3 --max-time 10 \
  -H "Host: app.example.com" \
  -H "Cache-Control: no-cache" "$url")"

printf '%s\n' "$body"
actual_build="$(printf '%s\n' "$body" |
  sed -n 's/^build\.id=//p' | head -n 1)"

if [ "$actual_build" != "$expected_build" ]; then
  echo "Unexpected build: $actual_build" >&2
  exit 1
fi

echo "Verified expected build $expected_build"
~~~

Đây là ví dụ cho một node; production cần lặp trên **danh sách backend thực tế** do control plane cung cấp, không dựa trên một danh sách IP hardcode đã cũ. Cũng nên xác minh commit SHA, instance ID, context version và một smoke test nghiệp vụ, đồng thời dùng retry có giới hạn để tránh kết luận fail trong lúc Context đang khởi động.

Nên kiểm tra response theo dạng dữ liệu có schema rõ ràng (ví dụ JSON có trường bắt buộc) nếu dùng lâu dài. Khi dùng text, mỗi trường phải có tên duy nhất và được validate. Không được coi việc có chuỗi version ở bất kỳ vị trí nào trong HTML hoặc error page là bằng chứng thành công.

## 15. Những sai lầm thường gặp khi nghiệm thu

**Chỉ nhìn phiên bản Tomcat.** Số phiên bản Tomcat là phiên bản servlet container, không phải phiên bản WAR. Hai ứng dụng khác nhau có thể cùng chạy trên Tomcat 10.1.x.

**Chỉ xem tên WAR.** Tên file là quy ước deploy; build metadata và artifact digest mới hỗ trợ truy vết chính xác. Một file orders.war có thể được ghi đè nhiều lần.

**Chỉ nhìn CI xanh.** Deploy thành công không đồng nghĩa đúng Host/Context và không đảm bảo mọi backend đã phục vụ bản mới.

**Chỉ kiểm tra một node.** Load balancer có thể gửi request đến nhiều instance; yêu cầu toàn cụm cần bằng chứng cho từng node.

**Bỏ qua session cũ.** Parallel deployment chủ động giữ Context version cũ cho session cũ; test không có cookie và test có cookie có thể cho kết quả khác nhau.

**Dùng cache-busting như bằng chứng duy nhất.** Thay query parameter không xác minh được đúng backend và không khắc phục mọi cache/service worker.

**Suy rằng HTTP 200 đồng nghĩa đúng release.** Một trang lỗi HTML do proxy cấu hình sai hoặc một response từ node cũ cũng có thể trả 200.

**Đặt build version bằng giá trị environment tùy ý.** Nếu endpoint chỉ đọc biến VERSION do deployer nhập, giá trị đó có thể mới trong khi code vẫn cũ. Ưu tiên metadata đóng gói vào artifact, rồi dùng thuộc tính runtime riêng để nhận diện node và deployment.

**Trộn version code với feature flags.** Người dùng có thể thấy hành vi khác giữa hai node chạy cùng commit do cấu hình hoặc cờ tính năng không đồng nhất. Cần bổ sung kiểm chứng cấu hình ở kênh nội bộ nếu tính năng phụ thuộc môi trường.

## 16. Checklist nghiệm thu release

1. Xác định expected app version, commit SHA đầy đủ, build ID và SHA-256 của WAR cuối cùng.
2. Xác nhận artifact được build từ đúng commit và metadata được nhúng vào đúng WAR.
3. Đối chiếu digest artifact trong registry với file được chuyển tới môi trường triển khai.
4. Xác định đúng JVM, CATALINA_BASE, Host, Context path và docBase của từng instance.
5. Đọc deployment log; xác minh Context đã start và readiness có ý nghĩa với ứng dụng.
6. Gọi endpoint version được bảo vệ trên từng backend; so sánh commit, build, instance, context version.
7. Gọi qua đường public; đối chiếu request ID với upstream để biết node trả response.
8. Nếu có parallel deployment, kiểm tra session cũ, Context version và chính sách dọn bản cũ.
9. Nếu là ứng dụng web frontend, kiểm tra HTML, asset hashes, CDN, browser cache và service worker.
10. Chạy smoke test đại diện, kiểm tra status, response body, latency và error rate.
11. Ghi bản nghiệm thu với timestamp UTC, backend inventory và các ngoại lệ được phép trong canary/rolling update.
12. Chỉ hoàn tất release hoặc tăng traffic khi các tiêu chí phiên bản và sức khỏe hệ thống đã đạt.

## 17. Tài liệu tham khảo chính thức

- Apache Tomcat, The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat, Manager App How-To: https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Apache Tomcat, Web Application Deployment: https://tomcat.apache.org/tomcat-10.1-doc/deployer-howto.html
- Apache Tomcat, Automatic Deployment: https://tomcat.apache.org/tomcat-10.1-doc/config/automatic-deployment.html

Các tài liệu Tomcat trên mô tả quy tắc context path, context version, parallel deployment, Manager và cơ chế deploy/redeploy. Khi vận hành bản Tomcat 9, 10.1 hoặc 11 cụ thể, cần đối chiếu tài liệu **đúng nhánh và bản vá đang sử dụng** trước khi áp dụng một thuộc tính cấu hình.

## Kết luận

Kiểm chứng phiên bản thực sự được phục vụ là bài toán nối bốn lớp: **build artifact → deployment của Tomcat → backend được chọn → response cuối cùng**. Release record và SHA-256 xác định WAR kỳ vọng; metadata được nhúng trong WAR xác nhận code đang chạy; Context version và Manager giúp hiểu cơ chế deployment; request ID cùng log proxy giúp biết backend nào đã phục vụ client; cache và frontend asset cần được kiểm tra riêng. Một lần deploy chỉ nên được nghiệm thu khi các bằng chứng này nhất quán với trạng thái rollout mong muốn.
