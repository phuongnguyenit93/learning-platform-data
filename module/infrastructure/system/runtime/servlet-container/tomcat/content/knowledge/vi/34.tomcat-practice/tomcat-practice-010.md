# Cấu hình session rồi kiểm thử nhiều instance

Trong một ứng dụng web Java, người dùng thường gửi nhiều HTTP request nhưng vẫn mong hệ thống nhận ra họ đang tiếp tục cùng một phiên làm việc. Apache Tomcat thực hiện điều đó bằng **HttpSession**: trình duyệt giữ session identifier trong cookie, còn dữ liệu session được quản lý ở phía server. Khi ứng dụng chạy trên nhiều Tomcat instance, việc định tuyến request và lưu giữ dữ liệu session trở thành một phần của thiết kế triển khai.

Bài thực hành này hướng dẫn tạo hai Tomcat instance độc lập, triển khai cùng một ứng dụng kiểm tra session, cấu hình thời hạn và cookie, sau đó thử ba cách xử lý session phổ biến: sticky session, replication giữa các node và lưu session ở một kho dùng chung của ứng dụng. Bạn sẽ kiểm tra được request đi qua node nào, session có được duy trì khi đổi node hay không và điều gì xảy ra khi một node dừng đột ngột.

## 1. Hiểu vòng đời HTTP session

HTTP là giao thức không lưu trạng thái giữa các request. Mỗi request độc lập; server không tự biết hai request liên tiếp có đến từ cùng một người dùng hay không. Ứng dụng có thể tạo một **HttpSession** để lưu trạng thái cần thiết giữa các request, ví dụ giỏ hàng, bước đang thực hiện trong quy trình hoặc thông tin phiên đăng nhập.

Khi ứng dụng gọi **request.getSession(true)** hoặc **request.getSession()**, container tìm session tương ứng với session identifier được gửi từ client. Nếu không tìm thấy session hợp lệ, Tomcat tạo session mới. Với cấu hình cookie mặc định, trình duyệt nhận cookie **JSESSIONID** và gửi lại cookie đó trong các request tiếp theo thuộc phạm vi cookie.

Cookie chỉ chứa định danh phiên, không phải toàn bộ đối tượng HttpSession. Dữ liệu session nằm trong bộ nhớ hoặc cơ chế lưu trữ do container hay ứng dụng quản lý. Vì vậy, việc chuyển một request sang instance khác có thể làm mất trạng thái nếu instance đó không có bản sao hoặc không truy cập được cùng kho session.

Các thao tác quan trọng trong vòng đời session:

- **Tạo:** request.getSession(true) tạo session khi request chưa gắn với session hợp lệ.
- **Đọc và cập nhật:** getAttribute, setAttribute và removeAttribute truy cập các thuộc tính session.
- **Hết hạn:** session bị loại bỏ sau khoảng không hoạt động được cấu hình, trừ khi ứng dụng hoặc container có chính sách khác.
- **Đăng xuất:** ứng dụng thường gọi session.invalidate() để kết thúc phiên hiện tại.
- **Đổi định danh:** sau khi xác thực thành công, ứng dụng có thể gọi request.changeSessionId() để giảm nguy cơ session fixation.

Session timeout được tính theo thời gian không có request truy cập session, không phải thời gian tuyệt đối kể từ lúc đăng nhập. Nếu cần giới hạn thời gian đăng nhập tuyệt đối, ứng dụng phải tự lưu thời điểm hết hạn và kiểm tra trong luồng xác thực.

## 2. Chọn cách chia sẻ session giữa nhiều instance

Có ba cách triển khai thường gặp. Chúng giải quyết những yêu cầu khác nhau và có đặc tính vận hành khác nhau.

| Cách triển khai | Cách hoạt động | Khi một node ngừng hoạt động |
|---|---|---|
| Sticky session | Load balancer giữ các request của một session trên cùng node, thường dựa vào route gắn trong session cookie | Session có thể mất nếu node đang giữ session hỏng và không có bản sao ở nơi khác |
| Tomcat session replication | Các Tomcat node trong cluster truyền trạng thái session cho nhau | Node còn sống có thể tiếp tục session đã được replication, tùy thời điểm và cấu hình đồng bộ |
| Kho session dùng chung | Ứng dụng lưu session trong dịch vụ dùng chung, chẳng hạn Redis thông qua Spring Session | Node khác có thể đọc cùng trạng thái nếu kho lưu trữ còn hoạt động |

Sticky session giảm việc truyền trạng thái giữa các node và thường dễ triển khai. Tuy nhiên, nó chỉ giữ tính liên tục khi request quay lại đúng node. Sticky session tự nó không cung cấp khả năng khôi phục session khi node bị mất.

Tomcat có cơ chế clustering và replication session. Với **DeltaManager**, các thay đổi session được phân phối tới các node trong cluster; đây là cách dễ hiểu để thực hành với một nhóm nhỏ. **BackupManager** hướng đến mô hình có node dự phòng cho từng session và có thể giảm lượng replication trong cluster lớn. Cả hai đều cần cấu hình cluster, ứng dụng có thể phân phối và các thuộc tính session đáp ứng yêu cầu serialization.

Với kho session dùng chung, ứng dụng hoặc framework chịu trách nhiệm lưu và đọc trạng thái. Cách này phù hợp khi cần tách vòng đời session khỏi vòng đời Tomcat, nhưng bổ sung một dịch vụ quan trọng cần giám sát, bảo mật, sao lưu và lập kế hoạch dung lượng.

Không nên coi ba cơ chế này là những lựa chọn loại trừ tuyệt đối. Một hệ thống có thể dùng sticky routing để giảm truy cập chéo node đồng thời có replication hoặc kho session chung để hỗ trợ failover. Cần xác định rõ cơ chế nào bảo đảm dữ liệu session và cơ chế nào chỉ quyết định định tuyến.

## 3. Chuẩn bị topology thực hành

Ta tạo hai instance Tomcat trên cùng máy để quan sát hành vi dễ dàng. Cả hai dùng cùng phiên bản Tomcat và cùng WAR, nhưng có CATALINA_BASE, cổng HTTP, cổng shutdown, thư mục log và cổng nhận replication riêng.

| Thành phần | Node 1 | Node 2 |
|---|---|---|
| CATALINA_HOME | /opt/apache-tomcat | /opt/apache-tomcat |
| CATALINA_BASE | /srv/tomcat-node1 | /srv/tomcat-node2 |
| HTTP connector | 18081 | 18082 |
| Shutdown port | 18005 | 18006 |
| Replication receiver | 4100 | 4200 |
| JVM node ID | node1 | node2 |
| Context path | /session-lab | /session-lab |

Trong ví dụ, cả hai instance chạy trên 127.0.0.1. Khi triển khai trên hai máy, thay địa chỉ loopback bằng địa chỉ mạng riêng của từng node và chỉ mở các cổng cần thiết giữa các thành viên cluster. Không mở cổng replication hoặc shutdown ra Internet.

Sơ đồ luồng request:

~~~mermaid
flowchart LR
    B[Browser hoặc curl] --> LB[Load balancer]
    LB -->|route node1| N1[Tomcat node1 :18081]
    LB -->|route node2| N2[Tomcat node2 :18082]
    N1 <-->|session replication| N2
    N1 --> A[(Ứng dụng session-lab)]
    N2 --> A
~~~

Sơ đồ minh họa một cluster replication. Khi thực hành sticky session thuần túy, bỏ đường replication giữa hai node. Khi dùng kho session ngoài, thay đường replication bằng kết nối từ cả hai node tới cùng kho session do ứng dụng quản lý.

Trước khi bắt đầu, chuẩn bị JDK được phiên bản Tomcat đích hỗ trợ, gói Tomcat đã xác minh, quyền ghi vào các thư mục instance và một công cụ HTTP như curl. Nếu chạy load balancer trên cùng máy, chọn thêm một cổng riêng, ví dụ 18080.

## 4. Tạo hai CATALINA_BASE độc lập

Giả sử gói Tomcat đã được giải nén ở /opt/apache-tomcat. Tạo cấu trúc thư mục cho hai instance:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat

for node in node1 node2; do
  base="/srv/tomcat-$node"
  install -d "$base"/{bin,conf,logs,temp,webapps,work}
  cp -a "$CATALINA_HOME/conf/." "$base/conf/"
done
~~~

Mỗi CATALINA_BASE có cấu hình và dữ liệu vận hành riêng. Không dùng chung thư mục conf, logs, temp, work hoặc webapps giữa hai node. Cùng một CATALINA_HOME có thể phục vụ nhiều instance cùng phiên bản, nhưng mỗi instance phải được khởi động với CATALINA_BASE tương ứng.

Đặt tùy chọn JVM và node ID riêng trong bin/setenv.sh của từng instance:

~~~bash
# /srv/tomcat-node1/bin/setenv.sh
export CATALINA_OPTS="$CATALINA_OPTS -Dnode.id=node1 -Xms512m -Xmx512m"
~~~

~~~bash
# /srv/tomcat-node2/bin/setenv.sh
export CATALINA_OPTS="$CATALINA_OPTS -Dnode.id=node2 -Xms512m -Xmx512m"
~~~

Đảm bảo file script có quyền thực thi nếu cách khởi động của hệ điều hành yêu cầu. Trong môi trường production, lựa chọn heap phải dựa trên tổng ngân sách bộ nhớ của máy/container và số instance cùng chạy, không sao chép nguyên giá trị minh họa.

Trên Windows, có thể tạo setenv.bat trong CATALINA_BASE\bin và đặt lệnh set CATALINA_OPTS=%CATALINA_OPTS% -Dnode.id=node1 hoặc node2 tương ứng. Đường dẫn và script khởi động cần dùng đúng cú pháp của hệ điều hành.

## 5. Cấu hình connector và Engine cho từng node

Mở conf/server.xml trong từng CATALINA_BASE. Đổi cổng shutdown và cổng HTTP để hai instance không tranh chấp. Ví dụ phần đầu file của node 1:

~~~xml
<Server port="18005" shutdown="SHUTDOWN">
  <Service name="Catalina">
    <Connector port="18081"
               protocol="HTTP/1.1"
               connectionTimeout="20000"
               redirectPort="18443" />

    <Engine name="Catalina" defaultHost="localhost" jvmRoute="node1">
      <Host name="localhost" appBase="webapps"
            unpackWARs="true" autoDeploy="true">
      </Host>
    </Engine>
  </Service>
</Server>
~~~

Node 2 dùng cấu hình tương ứng với port="18006", HTTP connector port="18082" và jvmRoute="node2". Giữ lại các thành phần mặc định cần thiết của file server.xml do bản phân phối tạo ra; đoạn trên chỉ minh họa các giá trị cần phân biệt giữa hai node.

jvmRoute là route được thêm vào session ID khi Tomcat phát hành session cookie. Load balancer có thể dùng route này để đưa các request tiếp theo về đúng node. Nó không bật replication và cũng không tự tạo bản sao session.

Trong cluster có dùng sticky routing, JvmRouteBinderValve hỗ trợ cập nhật route trong session ID khi request được chuyển sang node còn sống sau failover. Valve này giúp các request tiếp theo có thể bám vào node mới; nó vẫn cần session được replication hoặc được lấy từ kho dùng chung để giữ dữ liệu phiên.

Nếu bật HTTPS trực tiếp ở từng node, cấu hình connector TLS với keystore, chứng thư, protocol và cipher phù hợp. Trong bài lab có thể kết thúc TLS ở reverse proxy, nhưng phải kiểm thử thuộc tính cookie Secure theo đúng đường đi thực tế. Không đặt secure=true rồi chỉ kiểm thử bằng HTTP thuần, vì trình duyệt sẽ không gửi cookie Secure qua kết nối HTTP.

## 6. Tạo ứng dụng nhỏ để quan sát session

Ta cần một endpoint có thể chứng minh ba thông tin: request đang đến node nào, session đang lưu giá trị gì và session có mới hay không. Ví dụ sau dùng jakarta.servlet. Nếu dự án chạy trên Tomcat 9, dùng namespace javax.servlet và phiên bản Servlet API tương ứng; không trộn hai namespace trong cùng artifact.

~~~java
package lab;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

@WebServlet("/session")
public class SessionProbeServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(true);
        Integer count = (Integer) session.getAttribute("count");
        if (count == null) {
            count = 0;
        }
        count++;
        session.setAttribute("count", count);

        String node = System.getProperty("node.id", "unknown");
        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.setHeader("X-Tomcat-Node", node);
        response.getWriter().printf(
                "node=%s%ncount=%d%nnewSession=%s%n",
                node, count, session.isNew());
    }
}
~~~

Thuộc tính count là Integer, một kiểu có thể serialize. Đây là điểm cần thiết khi thử replication. Endpoint không trả session ID ra response và không ghi session ID vào log. Trong ứng dụng thực tế, không nên đưa dữ liệu nhạy cảm hoặc đối tượng lớn vào session.

Đặt Servlet API ở scope provided khi build WAR để container cung cấp API lúc chạy. Triển khai cùng một file WAR vào cả hai node, cùng context path /session-lab. Kiểm tra log khởi động để chắc chắn annotation scanning tìm thấy servlet và không có lỗi nạp lớp.

Để kiểm thử logout, thêm endpoint POST riêng. Trong ứng dụng thật, endpoint này cần được bảo vệ bằng cơ chế CSRF và quy tắc xác thực phù hợp:

~~~java
package lab;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

@WebServlet("/logout")
public class LogoutServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
~~~

## 7. Cấu hình timeout và cookie trong ứng dụng

Trong WEB-INF/web.xml, khai báo session timeout theo phút và các thuộc tính cookie cần thiết. Đoạn sau là phần tử cấu hình cần đặt bên trong web-app; schema và phiên bản khai báo phải phù hợp với Servlet API của nhánh Tomcat đang chạy:

~~~xml
<session-config>
  <session-timeout>20</session-timeout>
  <cookie-config>
    <http-only>true</http-only>
    <secure>true</secure>
  </cookie-config>
</session-config>
~~~

HttpOnly ngăn JavaScript đọc cookie qua API trình duyệt thông thường. Secure yêu cầu trình duyệt chỉ gửi cookie qua HTTPS. Khi thực hành trực tiếp bằng HTTP trên loopback, hãy bỏ phần tử secure trong profile lab HTTP hoặc bật HTTPS để kiểm tra đúng hành vi. Khi chạy production qua proxy kết thúc TLS, phải bảo đảm đường truy cập bên ngoài là HTTPS và cấu hình ứng dụng/container phát hành cookie Secure đúng cách.

Nếu dùng Tomcat CookieProcessor để đặt SameSite, có thể cấu hình trong META-INF/context.xml của ứng dụng hoặc context tương ứng, tùy cách quản lý cấu hình:

~~~xml
<Context>
  <CookieProcessor sameSiteCookies="lax" />
</Context>
~~~

Giá trị SameSite cần phù hợp với luồng đăng nhập và tích hợp của ứng dụng. Lax thường phù hợp cho nhiều ứng dụng web thông thường; luồng cross-site đặc biệt có thể cần None cùng Secure. Hãy kiểm thử cả redirect từ nhà cung cấp định danh nếu ứng dụng dùng OAuth hoặc SSO.

Thời gian timeout cũng có thể được đặt ở cấp ứng dụng bằng session.setMaxInactiveInterval(seconds). Giá trị này tính bằng giây và áp dụng cho session tương ứng. Tránh đặt timeout khác nhau trên hai node nếu muốn hành vi session nhất quán.

## 8. Bật Tomcat session replication

Để kiểm thử replication, khai báo ứng dụng có thể phân phối bằng phần tử <distributable/> trong WEB-INF/web.xml:

~~~xml
<distributable />
~~~

Phần tử này là cam kết của ứng dụng rằng session có thể được phân phối theo yêu cầu của Servlet specification. Các thuộc tính session cần đáp ứng khả năng serialization; tránh lưu HttpServletRequest, HttpServletResponse, connection JDBC, thread, stream, đối tượng framework không serialize được hoặc tham chiếu tới tài nguyên cục bộ.

Trong server.xml, đặt phần tử Cluster bên trong Engine của cả hai node. Ví dụ cấu hình cluster cơ bản dùng multicast membership:

~~~xml
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster"
         channelSendOptions="8">
  <Manager className="org.apache.catalina.ha.session.DeltaManager"
           expireSessionsOnShutdown="false"
           notifyListenersOnReplication="true" />
  <Channel className="org.apache.catalina.tribes.group.GroupChannel">
    <Membership className="org.apache.catalina.tribes.membership.McastService"
                address="228.0.0.4"
                port="45564"
                frequency="500"
                dropTime="3000" />
    <Receiver className="org.apache.catalina.tribes.transport.nio.NioReceiver"
              address="127.0.0.1"
              port="4100"
              autoBind="0"
              selectorTimeout="5000"
              maxThreads="6" />
    <Sender className="org.apache.catalina.tribes.transport.ReplicationTransmitter">
      <Transport className="org.apache.catalina.tribes.transport.nio.PooledParallelSender" />
    </Sender>
    <Interceptor className="org.apache.catalina.tribes.group.interceptors.TcpFailureDetector" />
    <Interceptor className="org.apache.catalina.tribes.group.interceptors.MessageDispatchInterceptor" />
  </Channel>
  <Valve className="org.apache.catalina.ha.tcp.ReplicationValve" />
  <Valve className="org.apache.catalina.ha.session.JvmRouteBinderValve" />
  <ClusterListener className="org.apache.catalina.ha.session.ClusterSessionListener" />
</Cluster>
~~~

Trong cấu hình node 2, thay receiver port thành 4200. Cấu hình membership phải giống nhau giữa các node trong cùng cluster; receiver port phải khác nhau trên cùng máy. Ví dụ dùng multicast nên chỉ hoạt động khi hệ điều hành, mạng ảo và firewall cho phép multicast. Trong cloud hoặc các mạng đã tắt multicast, cần cấu hình membership tĩnh theo tài liệu Tribes của đúng phiên bản Tomcat. Không triển khai ví dụ multicast này mà chưa xác nhận môi trường mạng hỗ trợ nó.

Các node cần cùng cluster name/membership, cùng ứng dụng và cấu hình session tương thích. Bảo đảm cổng TCP replication có thể kết nối hai chiều giữa các node. Khi triển khai trên nhiều máy, đổi address của receiver thành địa chỉ interface riêng của node, không dùng 127.0.0.1. Không để receiver bind vào interface công cộng nếu không có firewall và chính sách mạng phù hợp.

DeltaManager phát tán thay đổi session tới các thành viên cluster. Cấu hình này thuận tiện cho cluster nhỏ, nhưng lượng trao đổi tăng theo số node. Với cluster lớn hoặc yêu cầu chỉ duy trì một bản dự phòng, hãy đánh giá BackupManager và topology phù hợp. Không đổi manager giữa các node trong cùng bài thử nghiệm.

## 9. Cấu hình sticky session ở load balancer

Để thử sticky session, có thể dùng Apache HTTP Server với các module proxy balancer đã được bật. Ví dụ cấu hình minh họa:

Cần bật các module phù hợp của Apache HTTP Server, thường gồm mod_proxy, mod_proxy_http, mod_proxy_balancer và mod_lbmethod_byrequests. Cách bật module phụ thuộc bản phân phối và hệ điều hành.

~~~apache
Listen 18080

<VirtualHost *:18080>
    ProxyPreserveHost On

    <Proxy "balancer://tomcatcluster">
        BalancerMember "http://127.0.0.1:18081" route=node1
        BalancerMember "http://127.0.0.1:18082" route=node2
    </Proxy>

    ProxyPass        "/session-lab" "balancer://tomcatcluster/session-lab" stickysession=JSESSIONID|jsessionid
    ProxyPassReverse "/session-lab" "balancer://tomcatcluster/session-lab"
</VirtualHost>
~~~

Cú pháp và tên module cần được đối chiếu với phiên bản Apache HTTP Server đang dùng. Cả hai backend phải phục vụ cùng context path. Tomcat node 1 đặt jvmRoute="node1", node 2 đặt jvmRoute="node2"; route trong BalancerMember phải khớp với các giá trị này.

Khi client chưa có cookie, load balancer chọn một backend theo thuật toán cân bằng tải. Khi Tomcat phát hành cookie có route, load balancer cố gắng đưa các request sau về node đó. Kiểm tra response header Set-Cookie và cookie jar để xác nhận route; không ghi giá trị session ID vào báo cáo hoặc log chia sẻ.

Sticky session có thể giúp request liên tục quay về node đang giữ session, nhưng nó không bảo đảm phiên sống sót sau khi node đó hỏng. Muốn kiểm thử failover giữ được session, cần bật replication hoặc dùng kho session dùng chung.

## 10. Khởi động hai instance và triển khai WAR

Khởi động từng instance với đúng cặp CATALINA_HOME và CATALINA_BASE. Ví dụ Linux:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat

CATALINA_BASE=/srv/tomcat-node1 "$CATALINA_HOME/bin/catalina.sh" start
CATALINA_BASE=/srv/tomcat-node2 "$CATALINA_HOME/bin/catalina.sh" start
~~~

Lệnh trên giả định mỗi instance có thể nạp đúng setenv.sh và file cấu hình riêng. Nếu môi trường yêu cầu biến môi trường tồn tại xuyên suốt tiến trình shell, hãy dùng service unit hoặc script khởi động riêng cho từng node. Không khởi động hai lần với cùng CATALINA_BASE.

Triển khai cùng WAR vào webapps của mỗi node hoặc dùng cơ chế triển khai chuẩn của nhóm. Kiểm tra rằng checksum WAR giống nhau. Xác nhận hai context khởi động thành công bằng log Catalina và gọi health endpoint riêng của từng cổng.

Ví dụ kiểm tra trực tiếp:

~~~bash
curl -i http://127.0.0.1:18081/session-lab/session
curl -i http://127.0.0.1:18082/session-lab/session
~~~

Response cần có X-Tomcat-Node tương ứng. Nếu cả hai đều trả unknown, kiểm tra tùy chọn -Dnode.id trong JVM và file setenv.sh. Nếu một node không phản hồi, đọc log khởi động và kiểm tra cổng trước khi kiểm thử session.

## 11. Kiểm thử session bằng cookie jar

Dùng cookie jar để mô phỏng một client giữ session qua nhiều request. Tạo một file riêng cho từng client:

~~~bash
curl -i -c client-a.cookies -b client-a.cookies \
  http://127.0.0.1:18081/session-lab/session

curl -i -c client-a.cookies -b client-a.cookies \
  http://127.0.0.1:18081/session-lab/session

curl -i -c client-a.cookies -b client-a.cookies \
  http://127.0.0.1:18081/session-lab/session
~~~

Giá trị count kỳ vọng tăng lần lượt từ 1 lên 2 rồi 3. Header Set-Cookie thường chỉ xuất hiện khi cần phát hành hoặc cập nhật cookie. Cookie jar giữ cookie cho request sau, vì vậy không cần tự sao chép session ID bằng tay.

Tiếp theo, gửi cùng cookie jar sang node 2:

~~~bash
curl -i -c client-a.cookies -b client-a.cookies \
  http://127.0.0.1:18082/session-lab/session
~~~

Kiểm tra logout bằng POST rồi gửi lại request với cookie jar cũ:

~~~bash
curl -i -X POST -b client-a.cookies -c client-a.cookies \
  http://127.0.0.1:18081/session-lab/logout

curl -i -b client-a.cookies -c client-a.cookies \
  http://127.0.0.1:18081/session-lab/session
~~~

Request sau logout phải tạo một session mới; bộ đếm trở về giá trị khởi đầu. Không dùng GET để thực hiện logout vì GET có thể bị gọi ngoài ý muốn bởi prefetch, crawler hoặc liên kết nhúng.

Kết quả giúp phân biệt cấu hình:

- Nếu không bật replication và không có kho session dùng chung, node 2 thường tạo session mới; bộ đếm bắt đầu lại.
- Nếu cluster replication hoạt động và thay đổi đã được truyền, node 2 đọc được bộ đếm hiện tại rồi tăng thêm một.
- Nếu ứng dụng dùng kho session ngoài, node 2 đọc cùng trạng thái từ kho đó, miễn là cả hai node cấu hình cùng namespace và cùng khóa truy cập.

Khi thử replication, hãy đợi request cập nhật ở node 1 hoàn tất rồi mới gửi request sang node 2. Ghi lại thời điểm, node nguồn, node đích và giá trị quan sát được. Nếu kết quả không nhất quán, kiểm tra cluster membership, log Tribes, cấu hình manager, serialization và kết nối receiver trước khi kết luận cơ chế không hoạt động.

Để kiểm tra sticky routing qua load balancer, gửi nhiều request bằng cùng cookie jar tới URL proxy, ví dụ http://127.0.0.1:18080/session-lab/session. Với sticky session, X-Tomcat-Node cần giữ nguyên qua các request liên tiếp của cùng cookie jar, trừ khi node đó không còn sẵn sàng hoặc route không thể được giữ.

Tạo cookie jar thứ hai và chạy song song để quan sát load balancer phân phối các session mới. Không yêu cầu mọi request mới phải luân phiên node theo một thứ tự cố định; thuật toán cân bằng tải và trạng thái backend quyết định lựa chọn thực tế.

## 12. Kiểm thử failover và vòng đời node

Khi đã xác nhận session được tạo và cập nhật, hãy kiểm thử hành vi khi node đang giữ session bị dừng. Trước tiên xác định session đang ở node nào qua header response. Sau đó dừng đúng instance trong môi trường lab và gửi request tiếp theo bằng cookie jar cũ qua load balancer.

Với sticky session thuần túy, load balancer có thể chuyển request sang node còn sống nhưng node mới không có session cũ. Ứng dụng có thể yêu cầu đăng nhập lại hoặc tạo session mới. Đây là kết quả dự kiến nếu không có replication hay kho session dùng chung.

Với Tomcat replication, node còn sống có thể tiếp tục session nếu bản cập nhật đã được truyền thành công trước khi node nguồn hỏng. Thử cả dừng graceful và kill đột ngột trong môi trường riêng để hiểu khác biệt. Không giả định mọi cập nhật đang diễn ra đều được bảo toàn khi tiến trình bị kill hoặc mạng bị phân đoạn.

Với kho session dùng chung, node còn sống đọc session từ cùng kho dữ liệu. Khi kho session bị lỗi, cả hai node có thể cùng mất khả năng đọc/ghi session; cần kiểm thử timeout, circuit breaker, chính sách fail closed/fail open và cách ứng dụng yêu cầu xác thực lại.

Kiểm tra thêm các tình huống:

1. Dừng node khi client đang gửi request; quan sát retry và lỗi trả về.
2. Khởi động lại node và xác nhận node có thể tham gia cluster trở lại.
3. Triển khai lại WAR hoặc reload context; quan sát session có bị mất hay không.
4. Để session không hoạt động quá timeout rồi gửi request lại.
5. Gọi logout, sau đó dùng cookie jar cũ để xác nhận session đã invalidated.
6. Mất kết nối replication hoặc kho session trong thời gian ngắn rồi phục hồi.
7. Gửi nhiều request đồng thời cùng cập nhật một thuộc tính để kiểm tra race condition.

Replication không thay thế thiết kế xử lý đồng thời. Hai request của cùng một session có thể đến gần như đồng thời; thao tác đọc-sửa-ghi một thuộc tính không tự động trở thành giao dịch nguyên tử. Tránh dùng session làm nơi lưu dữ liệu nghiệp vụ cần tính nhất quán cao. Dữ liệu quan trọng nên nằm trong database hoặc dịch vụ có cơ chế giao dịch phù hợp.

## 13. Kiểm tra serialization và thiết kế thuộc tính session

Khi dùng Tomcat replication, session attributes cần serialize được. Kiểu dữ liệu đơn giản như String, Integer, Long, Boolean và các DTO triển khai java.io.Serializable thường phù hợp. Cần xem xét cả đối tượng lồng bên trong DTO: toàn bộ object graph phải có thể serialize.

Ví dụ DTO:

~~~java
import java.io.Serializable;

public class CartSummary implements Serializable {
    private static final long serialVersionUID = 1L;

    private final int itemCount;
    private final long totalCents;

    public CartSummary(int itemCount, long totalCents) {
        this.itemCount = itemCount;
        this.totalCents = totalCents;
    }

    public int getItemCount() {
        return itemCount;
    }

    public long getTotalCents() {
        return totalCents;
    }
}
~~~

Không lưu connection JDBC, thread, socket, stream, request/response, file handle hoặc đối tượng gắn với một node. Những đối tượng này không có ý nghĩa khi chuyển sang node khác và thường không serialize được. Với các đối tượng lớn hoặc thay đổi thường xuyên, replication có thể tạo nhiều traffic và độ trễ; chỉ lưu dữ liệu session thực sự cần thiết.

Một số lưu ý về cách cập nhật:

- Ưu tiên thay thế attribute bằng một đối tượng mới sau khi cập nhật trạng thái, giúp container nhận biết thay đổi rõ ràng.
- Không dựa vào giả định rằng mọi thay đổi sâu bên trong object graph đều được phát hiện trong mọi cấu hình manager.
- Không lưu dữ liệu có thể tính lại từ database nếu việc tính lại đơn giản và an toàn.
- Dùng version hoặc timestamp nếu cần phát hiện cập nhật cũ; không dùng replication như một cơ chế giải quyết xung đột nghiệp vụ.
- Đặt giới hạn kích thước session và theo dõi số lượng session đang hoạt động.

Nếu gặp NotSerializableException, đọc tên class trong stack trace để tìm thuộc tính gây lỗi. Có thể thêm kiểm thử serialization cho DTO hoặc kiểm thử tích hợp thực sự qua hai node; một unit test đơn giản không chứng minh toàn bộ session có thể replication.

## 14. Session timeout, restart và redeploy

Timeout trong web.xml thường được khai báo theo phút. Có thể đặt session-timeout bằng 20 để session hết hạn sau 20 phút không hoạt động. Khi cần kiểm thử nhanh, đặt giá trị nhỏ trong profile lab rồi gửi request sau khi chờ đủ thời gian. Không thay timeout production chỉ để làm bài thử nghiệm.

Tomcat có thể ghi session ra đĩa khi dừng tùy cấu hình manager và context. Hành vi này khác với replication giữa các node. Đừng nhầm việc session tồn tại sau restart cùng một instance với việc session có thể được chuyển sang một instance khác. Kiểm thử riêng từng cơ chế và ghi rõ manager nào đang sử dụng.

Khi redeploy hoặc reload ứng dụng, classloader của web application có thể bị thay thế và session có thể bị loại bỏ hoặc không còn tương thích với class mới. Nếu DTO trong session thay đổi cấu trúc giữa hai phiên bản WAR, serialization/deserialization có thể thất bại. Với rolling deployment, cần thiết kế tương thích ngược cho session data hoặc chấp nhận yêu cầu người dùng đăng nhập lại theo kế hoạch.

Trong môi trường nhiều phiên bản ứng dụng chạy song song, tránh đổi tên class, xóa field hoặc thay đổi kiểu dữ liệu session mà chưa có chiến lược migration. Có thể dùng DTO phiên bản hóa, giữ các field tương thích trong một khoảng chuyển tiếp hoặc lưu trạng thái nghiệp vụ ở database thay vì session.

## 15. Bảo mật session trong môi trường nhiều node

Session ID là bearer token: người có được giá trị hợp lệ có thể mạo danh phiên của người dùng cho đến khi session hết hạn hoặc bị thu hồi. Cần bảo vệ session cookie và dữ liệu replication như dữ liệu nhạy cảm.

- Chỉ truyền cookie session qua HTTPS ở môi trường production; đặt thuộc tính Secure.
- Đặt HttpOnly để giảm khả năng JavaScript đọc cookie; chọn SameSite phù hợp với luồng ứng dụng.
- Đổi session ID sau khi đăng nhập hoặc thay đổi quyền bằng changeSessionId().
- Gọi invalidate() khi logout và xử lý việc xóa cookie ở client.
- Không ghi session ID, access token hoặc dữ liệu bí mật vào log, metric label hay response debug.
- Giới hạn quyền truy cập cổng shutdown và cổng replication trong mạng riêng.
- Chỉ cho các node tin cậy tham gia cluster; kiểm soát membership, firewall và quyền truy cập máy chủ.
- Dùng dữ liệu session tối thiểu; không coi replication là mã hóa hoặc bảo vệ dữ liệu.
- Đặt timeout phù hợp với độ nhạy của ứng dụng và chính sách xác thực.

Nếu TLS kết thúc tại reverse proxy, bảo đảm proxy-to-Tomcat được bảo vệ theo yêu cầu mạng. Cấu hình forwarded headers chỉ tin proxy được quản lý; không để client gửi header giả mạo làm ứng dụng hiểu nhầm request là HTTPS hoặc nhầm địa chỉ người dùng.

## 16. Quan sát session và cluster

Kiểm thử nhiều node cần quan sát cả trạng thái ứng dụng lẫn trạng thái cluster. Chỉ nhìn vào trang web phản hồi thành công sẽ không phát hiện được membership chập chờn, replication chậm hoặc session tăng bất thường.

Nên theo dõi:

| Chỉ số hoặc log | Điều cần tìm |
|---|---|
| Số session đang hoạt động trên mỗi node | Tăng bất thường, không giảm sau timeout hoặc phân bố lệch kéo dài |
| Session tạo mới và session hết hạn | Tỷ lệ tạo mới tăng đột ngột có thể là dấu hiệu mất cookie hoặc mất session |
| Request theo node | Sticky routing có giữ request đúng node hay không |
| Cluster membership | Node tham gia/rời cluster lặp lại, membership timeout |
| Replication error | Lỗi serialization, lỗi gửi/nhận, kết nối TCP thất bại |
| Heap và GC | Session lớn hoặc quá nhiều session làm tăng heap và thời gian GC |
| Độ trễ request | Replication hoặc kho session ngoài làm tăng latency |
| Connection tới kho session | Pool cạn, timeout, reconnect hoặc lỗi xác thực |

Bật access log để quan sát status code, thời gian xử lý và node xử lý request. Có thể đưa node ID vào log pattern hoặc response header ở môi trường lab. Không thêm session ID thô vào log. Với Tomcat cluster, đọc log Catalina của từng node để đối chiếu membership và replication; log level chi tiết chỉ bật trong khoảng điều tra cần thiết vì có thể tạo lượng log lớn.

Nếu dùng JMX, giới hạn truy cập qua mạng quản trị và xác thực phù hợp. Metric nên dùng nhãn có cardinality thấp như node, ứng dụng và trạng thái; không dùng session ID làm label.

## 17. Ma trận kiểm thử đề xuất

Dùng ma trận sau làm điểm bắt đầu. Bổ sung kết quả thực tế và liên kết tới log hoặc báo cáo test.

| ID | Điều kiện | Thao tác | Kết quả cần xác nhận |
|---|---|---|---|
| S01 | Một node | Gửi request đầu tiên không có cookie | Tạo session, count=1, nhận JSESSIONID |
| S02 | Một node | Gửi request tiếp theo cùng cookie | Cùng session, count tăng lên 2 |
| S03 | Một node | Dùng cookie jar khác | Tạo session độc lập |
| S04 | Hai node, không replication | Tạo session ở node 1 rồi gọi node 2 bằng cookie cũ | Node 2 không có trạng thái cũ |
| S05 | Hai node, replication | Tạo session ở node 1 rồi gọi node 2 | Node 2 đọc được thuộc tính đã replication |
| S06 | Sticky session | Gửi nhiều request cùng cookie qua proxy | Các request quay lại node theo route |
| S07 | Sticky session, node lỗi | Dừng node đang giữ session | Ghi nhận session mất nếu không có cơ chế chia sẻ |
| S08 | Replication | Dừng node nguồn sau khi request hoàn tất | Node còn lại tiếp tục session đã nhận |
| S09 | Replication | Gửi request rồi kill node ngay lập tức | Ghi nhận cửa sổ mất dữ liệu có thể xảy ra |
| S10 | Timeout | Để session idle quá timeout | Session cũ hết hạn và request sau tạo phiên mới |
| S11 | Logout | Gọi endpoint logout và dùng cookie cũ | Session invalidated, không còn truy cập trạng thái cũ |
| S12 | Redeploy | Redeploy WAR có thay đổi DTO | Hành vi tương thích hoặc lỗi migration được ghi nhận |
| S13 | Serialization | Đưa object không serialize được vào session | Test phát hiện lỗi và chỉ ra class gây lỗi |
| S14 | Cluster network | Chặn tạm cổng replication | Có cảnh báo/lỗi, hành vi mất kết nối được ghi nhận |
| S15 | Concurrent request | Gửi nhiều request đồng thời cùng session | Không có giả định sai về tính nguyên tử của cập nhật |
| S16 | Security | Thử cookie qua HTTP, logout và session fixation | Cookie và vòng đời xác thực đáp ứng chính sách |

Với từng test, lưu phiên bản Tomcat/JDK, checksum WAR, cấu hình node, thời điểm chạy, request, response đã loại bỏ dữ liệu nhạy cảm và log liên quan. Đánh dấu rõ test chạy trên sticky session, replication hay kho session ngoài; không gộp kết quả của ba mô hình vào cùng một kết luận.

## 18. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Mỗi request đều có session mới | Cookie không được lưu/gửi, domain/path sai, cookie Secure trên HTTP, context path thay đổi | Dùng cookie jar, xem header Set-Cookie và request Cookie, kiểm tra HTTPS và path |
| Request đổi node làm count về 1 | Chỉ bật sticky hoặc cluster chưa hoạt động | Kiểm tra node ID, membership, log replication và distributable |
| Node không xuất hiện trong cluster | Multicast bị chặn, receiver bind sai interface, cổng firewall đóng | Kiểm tra membership, receiver port, địa chỉ node và firewall |
| Replication báo lỗi serialization | Có session attribute không serialize được | Đọc NotSerializableException, kiểm tra toàn bộ object graph |
| Failover có lúc giữ session, có lúc mất | Request đang ghi session chưa replication xong, network partition hoặc node chết đột ngột | Lặp lại có kiểm soát, so sánh graceful stop với kill và lưu thời điểm |
| Sticky session không giữ node | Route trong cookie không khớp jvmRoute, cấu hình balancer sai hoặc cookie bị viết lại | Đối chiếu route, backend route và cấu hình sticky |
| Session mất sau redeploy | Context reload/redeploy làm thay classloader hoặc manager loại bỏ session | Kiểm tra log deploy, manager và thay đổi WAR |
| Heap tăng khi bật replication | Session quá lớn, số lượng session cao hoặc replication tạo nhiều bản sao | Đo kích thước session, heap, GC và số node |
| Cluster hoạt động trên máy dev nhưng lỗi ở cloud | Multicast không được hỗ trợ hoặc network policy chặn traffic | Dùng membership tĩnh theo tài liệu, kiểm tra đường TCP hai chiều |

Không xử lý lỗi bằng cách tăng timeout hoặc heap ngay lập tức. Trước tiên xác định session bị mất ở client, load balancer, container hay kho lưu trữ. Một session ID mới do cookie không được gửi có nguyên nhân khác hoàn toàn với session ID cũ nhưng node đích không có dữ liệu.

## 19. Bài thực hành tổng hợp

Thực hiện lần lượt các giai đoạn sau trong môi trường thử nghiệm riêng:

1. Tạo hai CATALINA_BASE và cấu hình hai cổng HTTP, shutdown cùng node ID khác nhau.
2. Build ứng dụng SessionProbeServlet, triển khai cùng WAR vào hai node và xác nhận header X-Tomcat-Node phân biệt được chúng.
3. Chạy test cookie jar trên node 1 để chứng minh session giữ count qua nhiều request.
4. Gọi node 2 bằng cùng cookie jar khi chưa bật replication; ghi nhận trạng thái session.
5. Bật sticky routing ở load balancer và chứng minh cùng cookie jar được đưa về một node.
6. Bật Tomcat cluster, khai báo distributable và kiểm tra membership hai node.
7. Gọi node 1 rồi node 2 bằng cùng cookie jar; xác nhận thuộc tính count được chia sẻ sau replication.
8. Dừng node đang xử lý session và kiểm tra failover qua proxy.
9. Thử timeout, logout, redeploy và một lỗi serialization có kiểm soát.
10. Tổng hợp kết quả theo ma trận kiểm thử, nêu rõ cơ chế nào đang bảo đảm session và các giới hạn đã quan sát.

Sau bài thực hành, có thể mở rộng bằng cách thay Tomcat replication bằng Spring Session với Redis. Khi đó hãy giữ nguyên ứng dụng kiểm thử, đổi lớp quản lý session theo cấu hình framework và xác nhận hai node dùng cùng Redis namespace, cùng TTL và cùng chính sách bảo mật. Kiểm thử riêng sự cố Redis để xác định ứng dụng phản ứng ra sao khi kho session không sẵn sàng.

## 20. Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi bạn có thể:

- Giải thích được cookie JSESSIONID liên kết request với session ở phía server.
- Tạo hai Tomcat instance có cấu hình, cổng và thư mục dữ liệu riêng.
- Triển khai cùng một WAR và xác nhận request đến đúng node.
- Cấu hình timeout, HttpOnly, Secure và SameSite phù hợp với môi trường.
- Phân biệt sticky routing với session replication và kho session dùng chung.
- Dùng cookie jar để chứng minh session được giữ, mất hoặc chia sẻ khi request đổi node.
- Kiểm tra failover, restart, timeout, logout và redeploy.
- Phát hiện lỗi serialization và hiểu giới hạn nhất quán khi nhiều request cập nhật cùng session.
- Thu thập log và chỉ số cần thiết mà không làm lộ session ID.

## Tài liệu tham khảo

- Apache Tomcat Clustering/Session Replication How-To: https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html
- Apache Tomcat Cluster Configuration Reference: https://tomcat.apache.org/tomcat-10.1-doc/config/cluster.html
- Apache Tomcat Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Jakarta Servlet Specification: https://jakarta.ee/specifications/servlet/
- Apache HTTP Server mod_proxy_balancer: https://httpd.apache.org/docs/2.4/mod/mod_proxy_balancer.html
- Spring Session Reference: https://docs.spring.io/spring-session/reference/

