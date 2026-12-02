# Pipeline, Valve và chuỗi xử lý của container

Apache Tomcat tổ chức việc xử lý request bằng hệ thống Container phân cấp và một chuỗi xử lý gọi là Pipeline tại mỗi cấp. Mỗi Pipeline chứa các Valve, tức những thành phần mở rộng cho phép kiểm tra, biến đổi hoặc chặn request trước khi chuyển nó sang bước kế tiếp. Ở cuối chuỗi có một Basic Valve đảm nhiệm công việc cốt lõi của Container đó, chẳng hạn chuyển request từ Engine xuống Host hoặc từ Context đến Servlet.

Hiểu Pipeline và Valve giúp người vận hành biết một request đi qua những thành phần nào, vì sao một request có thể bị từ chối trước khi đến ứng dụng, và nên đặt logging, xử lý địa chỉ proxy hoặc kiểm soát truy cập ở cấp nào.

## 1. Container trong kiến trúc Catalina

Tomcat chia máy chủ thành các Container lồng nhau. Cấu trúc phổ biến có bốn cấp:

| Container | Phạm vi | Vai trò |
|---|---|---|
| Engine | Một Service | Tiếp nhận request đã được Connector chuyển vào và điều phối đến Host |
| Host | Một máy chủ ảo | Chọn web application theo hostname |
| Context | Một web application | Quản lý ứng dụng được triển khai, cấu hình và vòng đời của ứng dụng |
| Wrapper | Một Servlet | Quản lý việc khởi tạo và gọi Servlet cụ thể |

Một Engine có thể chứa nhiều Host; một Host có thể chứa nhiều Context; một Context có thể chứa nhiều Wrapper. Mỗi cấp có thể có Pipeline riêng, vì vậy một request có thể đi qua nhiều Valve ở các phạm vi khác nhau trước khi đến Servlet.

```mermaid
flowchart TB
    SERVICE["Service"]
    CONNECTOR["Connector<br/>HTTP / HTTPS"]
    ENGINE["Engine Pipeline<br/>Engine Valves → Basic Valve"]
    HOST["Host Pipeline<br/>Host Valves → Basic Valve"]
    CONTEXT["Context Pipeline<br/>Context Valves → Basic Valve"]
    WRAPPER["Wrapper Pipeline<br/>Wrapper Valves → Basic Valve"]
    FILTER["Servlet Filter Chain"]
    SERVLET["Servlet"]
    SERVICE --> CONNECTOR
    SERVICE --> ENGINE
    CONNECTOR --> ENGINE
    ENGINE --> HOST
    HOST --> CONTEXT
    CONTEXT --> WRAPPER
    WRAPPER --> FILTER
    FILTER --> SERVLET
```

Connector thuộc Service và đảm nhiệm kết nối mạng, giao thức HTTP và chuyển request vào Catalina. Engine, Host, Context và Wrapper là các Container trong Catalina. Pipeline là cơ chế mở rộng của từng Container; nó không thay thế Connector và cũng không phải Servlet Filter Chain.

Trong quá trình định tuyến, Tomcat phân tích thông tin request và xác định Host, Context, Wrapper phù hợp. Sau đó chuỗi Container xử lý request theo thứ tự. Việc ánh xạ đường dẫn Servlet và việc thực thi các Valve là hai công việc liên quan nhưng có vai trò khác nhau: Mapper xác định đích đến, còn Pipeline thực thi các bước xử lý tại từng Container.

## 2. Pipeline và Valve hoạt động như thế nào?

Pipeline là chuỗi các Valve gắn với một Container. Mỗi Valve có thể thực hiện công việc trước khi gọi Valve tiếp theo, sau khi Valve tiếp theo trả về, hoặc kết thúc xử lý ngay tại vị trí của nó.

Một Pipeline có hai thành phần quan trọng:

- **Valve chain:** danh sách Valve được nối theo thứ tự xử lý.
- **Basic Valve:** Valve cuối chuỗi, thực hiện hành vi mặc định của Container tương ứng.

Khi Pipeline bắt đầu xử lý, Valve đầu tiên nhận request và response. Nếu cần tiếp tục, Valve gọi Valve kế tiếp thông qua liên kết getNext(). Valve cuối cùng trong chuỗi là Basic Valve. Nếu một Valve không gọi Valve tiếp theo, request không đi xa hơn trong Pipeline đó; đây là cách Valve có thể từ chối request hoặc trả response sớm.

```mermaid
flowchart LR
    REQ["Request / Response"]
    V1["Valve A"]
    V2["Valve B"]
    V3["Valve C"]
    BASIC["Basic Valve"]
    NEXT["Container kế tiếp<br/>hoặc Servlet"]
    REQ --> V1
    V1 -->|"invoke next"| V2
    V2 -->|"invoke next"| V3
    V3 -->|"invoke next"| BASIC
    BASIC --> NEXT
```

Một Valve thường có thể thực hiện các bước sau:

1. Đọc thông tin request, chẳng hạn method, URI, địa chỉ client hoặc header.
2. Kiểm tra điều kiện hoặc ghi nhận số liệu.
3. Nếu request được phép tiếp tục, gọi Valve kế tiếp.
4. Sau khi Valve kế tiếp trả về, đọc status hoặc thông tin response nếu cần.
5. Giải phóng tài nguyên hoặc ghi nhận thời gian trong khối finally.

Thứ tự gọi có ý nghĩa. Nếu Valve A ghi thời điểm bắt đầu rồi gọi Valve B, khi B hoàn tất thì A mới tiếp tục phần hậu xử lý. Vì vậy một Valve ở phía ngoài có thể đo thời gian của toàn bộ phần xử lý phía sau nó trong cùng Pipeline.

### Basic Valve là gì?

Basic Valve là điểm kết thúc chuỗi Valve của một Container và thực hiện nhiệm vụ mặc định để request tiếp tục đi xuống cấp phù hợp. Ví dụ:

- Basic Valve của Engine chọn Host đã được ánh xạ và gọi Pipeline của Host.
- Basic Valve của Host chuyển request đến Context tương ứng.
- Basic Valve của Context chuyển request đến Wrapper tương ứng.
- Basic Valve của Wrapper thực thi Servlet Filter Chain và gọi Servlet.

Basic Valve không phải một Valve dùng chung cho toàn Tomcat. Mỗi loại Container có Basic Valve phù hợp với nhiệm vụ của cấp đó.

## 3. Một request đi qua các Pipeline ra sao?

Giả sử client gửi request:

```http
GET /orders/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

Tomcat xử lý request theo luồng khái quát:

1. Connector nhận kết nối và phân tích HTTP.
2. Adapter chuyển request từ tầng Coyote sang Catalina.
3. Mapper sử dụng thông tin host và URI để xác định Host, Context và Wrapper tương ứng.
4. Request được đưa vào Pipeline của Engine.
5. Các Engine Valve chạy theo thứ tự; Engine Basic Valve chuyển request đến Pipeline của Host.
6. Host Valve chạy; Host Basic Valve chuyển request đến Pipeline của Context.
7. Context Valve chạy; Context Basic Valve chuyển request đến Pipeline của Wrapper.
8. Wrapper Valve chạy; Wrapper Basic Valve thực thi Filter Chain và Servlet.
9. Response quay trở lại các lớp xử lý trước đó rồi được Connector ghi về client.

```mermaid
sequenceDiagram
    participant C as Client
    participant CO as Connector / Coyote
    participant M as Mapper
    participant E as Engine Pipeline
    participant H as Host Pipeline
    participant X as Context Pipeline
    participant W as Wrapper Pipeline
    participant F as Filter Chain
    participant S as Servlet
    C->>CO: HTTP request
    CO->>M: Request host + URI
    M-->>CO: Engine / Host / Context / Wrapper mapping
    CO->>E: Invoke Engine Pipeline
    E->>H: Engine Basic Valve
    H->>X: Host Basic Valve
    X->>W: Context Basic Valve
    W->>F: Wrapper Basic Valve
    F->>S: Invoke Servlet
    S-->>F: Application response
    F-->>W: Return
    W-->>X: Return
    X-->>H: Return
    H-->>E: Return
    E-->>CO: Return
    CO-->>C: HTTP response
```

Sơ đồ mô tả luồng thông thường để hiểu cấu trúc Container. Một số nhánh như request không tìm thấy Context, không tìm thấy Servlet, lỗi trong quá trình deploy hoặc xử lý error page có thể kết thúc ở một cấp khác. Khi một Valve từ chối request, các Pipeline phía dưới nó và Servlet có thể không được gọi.

Ví dụ, nếu một Valve ở Engine trả về HTTP 403 mà không gọi Valve tiếp theo, request sẽ không đi đến Host, Context, Filter hoặc Servlet. Nếu lỗi xảy ra ở Servlet, các Valve bên ngoài đã được gọi trước đó vẫn có cơ hội quan sát response sau khi lời gọi phía trong trả về.

## 4. Nhiệm vụ của Valve tại từng cấp

Đặt Valve ở đúng cấp giúp phạm vi tác động dễ dự đoán hơn.

| Vị trí | Phạm vi ảnh hưởng | Ví dụ sử dụng |
|---|---|---|
| Engine | Toàn bộ Host và ứng dụng thuộc Engine | Chính sách hoặc ghi nhận request áp dụng toàn máy chủ |
| Host | Mọi ứng dụng trên một virtual host | Access log theo hostname, xử lý thông tin proxy cho Host |
| Context | Một web application | Ghi nhận hoặc áp dụng quy tắc riêng cho ứng dụng |
| Wrapper | Một Servlet cụ thể | Hành vi gắn với một endpoint hoặc Servlet cụ thể |

Ví dụ, nếu cần ghi access log riêng cho từng virtual host, đặt Valve ở Host thường phù hợp. Nếu cần một chính sách quan sát chung cho tất cả Host, có thể cân nhắc Engine. Nếu chỉ một ứng dụng cần xử lý đặc biệt, đặt ở Context giúp tránh ảnh hưởng đến các ứng dụng khác.

Việc chọn vị trí còn phụ thuộc thông tin cần dùng. Một Valve ở Engine có thể quan sát request trước khi đi vào Host, trong khi Valve ở Context có ngữ cảnh ứng dụng cụ thể hơn. Hãy cân nhắc phạm vi, khả năng bảo trì và thứ tự gọi khi quyết định vị trí.

## 5. Valve khác Filter và Servlet Interceptor như thế nào?

Valve và Filter đều có thể thực hiện công việc trước/sau phần xử lý tiếp theo, nhưng chúng nằm ở các lớp kiến trúc khác nhau.

| Tiêu chí | Tomcat Valve | Servlet Filter | Interceptor của framework |
|---|---|---|---|
| Thuộc lớp | Catalina / Tomcat | Servlet API | Framework ứng dụng |
| Phạm vi | Engine, Host, Context, Wrapper | Web application và URL mapping | Theo cấu hình framework |
| Phụ thuộc Tomcat | Có | Không, theo chuẩn Servlet container | Phụ thuộc framework |
| Có thể chặn xử lý tiếp theo | Có, bằng cách không gọi Valve kế tiếp | Có, bằng cách không gọi chain.doFilter() | Tùy framework |
| Ví dụ | Access log, Remote IP, Rewrite | Authentication, CORS, request wrapping | Kiểm tra quyền, ghi nhận nghiệp vụ |

**Valve** hữu ích khi cần can thiệp ở tầng container, trước khi request đến Servlet hoặc ở phạm vi nhiều ứng dụng. Valve thuộc API riêng của Tomcat nên có thể giảm tính di động nếu chuyển sang một Servlet container khác.

**Filter** là thành phần chuẩn của Servlet API. Filter thường được ứng dụng đăng ký qua annotation hoặc deployment descriptor và có thể thao tác với Servlet request/response thông qua wrapper. Filter phù hợp với logic web application như xác thực, CORS, encoding hoặc logging theo endpoint.

**Interceptor** thường nằm sâu hơn trong framework, chẳng hạn quanh lời gọi controller hoặc handler. Nó có thể hiểu metadata của framework và logic nghiệp vụ, nhưng không thay thế được khả năng can thiệp ở cấp Engine/Host của Valve.

Không nên đưa toàn bộ logic nghiệp vụ vào Valve chỉ vì nó có thể chặn request. Quy tắc nghiệp vụ thường nên nằm trong ứng dụng; Valve phù hợp hơn với các chính sách và quan sát ở tầng Tomcat.

## 6. Cấu hình Valve trong server.xml

Valve được khai báo bên trong phần tử Container mà nó thuộc về. Cấu hình sau minh họa một Engine có một Valve và một Host có access log riêng:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <!-- Valve ở cấp Engine -->
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto" />

    <Host name="localhost"
          appBase="webapps"
          unpackWARs="true"
          autoDeploy="true">

        <!-- Valve ở cấp Host -->
        <Valve className="org.apache.catalina.valves.AccessLogValve"
               directory="logs"
               prefix="localhost_access_log"
               suffix=".txt"
               pattern="%h %l %u %t &quot;%r&quot; %s %b" />
    </Host>
</Engine>
```

Đây là ví dụ cấu hình để giải thích vị trí. Trước khi áp dụng, cần xác minh class và thuộc tính có trong phiên bản Tomcat đang chạy, bảo đảm file cấu hình hợp lệ và kiểm tra log sau khi khởi động.

Các điểm cần nhớ:

- className chỉ định lớp Valve mà Tomcat sẽ khởi tạo.
- Valve nằm trực tiếp trong Engine, Host hoặc Context sẽ thuộc Pipeline của Container đó.
- Thứ tự khai báo các Valve ảnh hưởng đến thứ tự xử lý trong chuỗi.
- Basic Valve do Container quản lý và nằm ở cuối Pipeline; không cần tự khai báo Basic Valve trong cấu hình thông thường.
- Một số Valve có thuộc tính riêng để giới hạn phạm vi, định dạng log hoặc cấu hình hành vi.

Khi sửa server.xml, nên lưu bản cấu hình trước thay đổi, kiểm tra XML, khởi động lại hoặc reload theo yêu cầu của thành phần, sau đó xác minh log và request thực tế. Cấu hình sai có thể khiến Tomcat không khởi động hoặc làm thay đổi hành vi của nhiều ứng dụng cùng lúc.

## 7. Một số Valve tích hợp thường gặp

Tomcat cung cấp các Valve phục vụ logging, điều chỉnh thông tin request và các nhu cầu vận hành khác. Danh sách cụ thể và thuộc tính có thể thay đổi theo phiên bản.

### AccessLogValve

AccessLogValve ghi lại request theo định dạng cấu hình. Log thường chứa địa chỉ client, thời gian, request line, status code và số byte response.

Ví dụ:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access_log"
       suffix=".txt"
       pattern="%h %t &quot;%r&quot; %s %b %D" />
```

Các trường như %h, %t, %r, %s, %b và %D biểu diễn các thông tin access log theo cú pháp pattern của Tomcat. Hãy kiểm tra tài liệu phiên bản đang dùng trước khi xây dựng parser hoặc dashboard phụ thuộc vào pattern.

Access log hữu ích để tìm endpoint lỗi, request chậm và thay đổi lưu lượng. Tuy nhiên, access log không thay thế application log, trace hoặc metrics: nó không giải thích đầy đủ vì sao code bên trong Servlet bị chậm.

### RemoteIpValve

Khi Tomcat nằm sau reverse proxy hoặc load balancer, địa chỉ kết nối mà Tomcat nhìn thấy có thể là địa chỉ của proxy. RemoteIpValve có thể diễn giải các header chuyển tiếp như X-Forwarded-For và X-Forwarded-Proto để cập nhật thông tin client/protocol mà ứng dụng nhìn thấy.

Cần giới hạn proxy nào được tin cậy. Nếu Tomcat nhận header từ client bất kỳ và coi đó là thông tin đáng tin, client có thể giả mạo địa chỉ IP hoặc giao thức. Cấu hình phải phù hợp với topology thực tế, dải IP của proxy và việc proxy có ghi đè header đầu vào hay không.

### RewriteValve

RewriteValve cho phép áp dụng quy tắc viết lại URL tại tầng Tomcat theo cấu hình rewrite. Nó có thể hữu ích khi cần chuyển hướng hoặc điều chỉnh URI trước khi ứng dụng xử lý. Quy tắc rewrite ảnh hưởng đến định tuyến và cần được kiểm thử với URL hợp lệ, URL biên, query string và phương thức HTTP.

Không nên dùng rewrite để che giấu một cấu hình routing sai hoặc tạo ra chuỗi chuyển hướng không giới hạn. Hãy kiểm tra cả status code và Location header của response.

### StuckThreadDetectionValve

StuckThreadDetectionValve theo dõi các request có thời gian xử lý vượt ngưỡng được cấu hình và ghi nhận thông tin về thread bị mắc kẹt lâu. Valve này giúp phát hiện request kéo dài bất thường, nhưng không tự giải quyết deadlock hoặc dừng request đang chạy.

Khi phát hiện request kéo dài, cần kết hợp thread dump, log ứng dụng và thời gian chờ dependency để tìm nguyên nhân. Một request chậm có thể do database, dịch vụ ngoài, lock hoặc xử lý CPU nặng.

## 8. Viết một Custom Valve

Khi các Valve tích hợp không đáp ứng yêu cầu, có thể phát triển một Valve riêng bằng API Catalina. Valve tùy chỉnh thường được triển khai dưới dạng Java class, đóng gói vào vị trí classloader mà Tomcat có thể nạp, sau đó khai báo trong cấu hình Container.

Một Valve đơn giản có thể đo thời gian xử lý của các Valve phía sau:

```java
package com.example.tomcat;

import java.io.IOException;

import jakarta.servlet.ServletException;

import org.apache.catalina.Valve;
import org.apache.catalina.connector.Request;
import org.apache.catalina.connector.Response;
import org.apache.catalina.valves.ValveBase;

public class TimingValve extends ValveBase {

    @Override
    public void invoke(Request request, Response response)
            throws IOException, ServletException {

        long startedAt = System.nanoTime();

        try {
            Valve next = getNext();
            if (next != null) {
                next.invoke(request, response);
            }
        } finally {
            long elapsedNanos = System.nanoTime() - startedAt;

            // Gửi elapsedNanos đến metrics/logging đã cấu hình.
            // Tránh ghi log đồng bộ quá nặng trên request thread.
        }
    }
}
```

Ví dụ này minh họa cấu trúc của Valve. Phần ghi metrics cần được triển khai theo thư viện quan sát mà hệ thống sử dụng. Nếu Valve không có Valve kế tiếp, ví dụ kết thúc mà không thực hiện công việc; trong Pipeline thông thường, Basic Valve là thành phần cuối chuỗi.

Khai báo Valve tùy chỉnh trong Engine hoặc Host:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Valve className="com.example.tomcat.TimingValve" />
    <Host name="localhost" appBase="webapps" />
</Engine>
```

Khi phát triển Custom Valve, cần chú ý:

- Biên dịch với API Tomcat tương ứng và giữ tương thích phiên bản.
- Đặt class ở nơi classloader của Tomcat có thể nạp, không đóng gói trùng lặp API container vào WAR một cách tùy tiện.
- Không lưu trạng thái request vào field dùng chung nếu chưa có thiết kế thread-safe; cùng một Valve instance có thể xử lý nhiều request đồng thời.
- Không giữ tham chiếu đến request/response sau khi xử lý xong.
- Luôn xử lý exception và giải phóng tài nguyên phù hợp.
- Không gọi Valve kế tiếp nhiều lần và không vô tình bỏ qua nó.
- Đo chi phí của Valve; logging đồng bộ hoặc truy cập mạng trong Valve có thể làm tăng latency của mọi request trong phạm vi Pipeline.

Các lớp Catalina là API đặc thù của Tomcat. Khi nâng cấp Tomcat, cần kiểm tra lại binary compatibility, package Servlet API (javax.servlet hoặc jakarta.servlet) và cách triển khai class tùy chỉnh theo phiên bản.

## 9. Thứ tự Valve, short-circuit và xử lý response

Thứ tự Valve quyết định request được quan sát và thay đổi ở giai đoạn nào. Ví dụ, một Valve ghi log request trước khi gọi Valve tiếp theo có thể nhìn thấy request ngay cả khi một Valve phía trong từ chối. Nếu nó ghi log sau khi lời gọi tiếp theo trả về, nó có thể ghi nhận status cuối cùng do phần xử lý phía trong tạo ra.

Mẫu xử lý phổ biến:

```java
public void invoke(Request request, Response response)
        throws IOException, ServletException {

    // Phần trước: kiểm tra hoặc ghi nhận request.

    if (shouldReject(request)) {
        response.sendError(403);
        return;
    }

    try {
        getNext().invoke(request, response);
    } finally {
        // Phần sau: ghi nhận status, latency hoặc giải phóng tài nguyên.
    }
}
```

Trong ví dụ, return kết thúc xử lý tại Valve hiện tại, nên Valve phía sau không được gọi. Đây là hành vi có chủ đích khi từ chối request. Nếu chỉ muốn quan sát request và cho phép xử lý bình thường, Valve phải gọi Valve kế tiếp.

Một số lỗi thiết kế thường gặp:

- Không gọi Valve kế tiếp khiến request không đến được Container hoặc ứng dụng.
- Gọi Valve kế tiếp hai lần có thể dẫn đến xử lý trùng, response đã commit hoặc lỗi trạng thái.
- Ghi response sau khi response đã commit có thể gây lỗi hoặc không còn tác dụng.
- Ném exception mà không hiểu cơ chế xử lý lỗi của Container có thể tạo response 500 ngoài ý muốn.
- Chỉ ghi log trước khi gọi next sẽ không có status cuối cùng hoặc thời gian hoàn tất.
- Chỉ ghi log sau khi gọi next có thể bỏ qua trường hợp lỗi phát sinh trước khi vào đoạn hậu xử lý nếu không dùng finally.

Không phải mọi Valve đều nên có quyền thay đổi request hoặc response. Hãy xác định rõ trách nhiệm, thứ tự và phạm vi của từng Valve để tránh hai thành phần cùng sửa một header hoặc cùng áp dụng một chính sách.

## 10. Quan sát và xử lý sự cố Pipeline

Khi một request không đến được Servlet, hãy xác định nó đã dừng ở cấp nào. Cấu trúc Pipeline cho phép khoanh vùng theo thứ tự từ Engine xuống Wrapper.

| Triệu chứng | Nơi cần kiểm tra |
|---|---|
| Request bị từ chối trước khi vào ứng dụng | Engine/Host Valve, proxy metadata, chính sách chặn request |
| Host hoặc ứng dụng được chọn sai | Host header, Mapper, cấu hình virtual host và Context path |
| Access log thiếu hoặc ghi sai địa chỉ client | Vị trí AccessLogValve, pattern và cấu hình RemoteIpValve |
| URI chuyển hướng hoặc thay đổi ngoài dự kiến | RewriteValve, thứ tự Valve và reverse proxy |
| Request không đến Filter/Servlet | Valve short-circuit, Basic Valve, mapping và trạng thái deploy |
| Request chậm trên nhiều ứng dụng cùng Host | Engine/Host Valve, thread pool và tài nguyên dùng chung |
| Chỉ một ứng dụng gặp vấn đề | Context/Wrapper Valve, Filter, Servlet và dependency của ứng dụng |
| Tomcat không khởi động sau khi thêm Valve | Class không tìm thấy, lỗi khởi tạo, thuộc tính cấu hình sai hoặc binary không tương thích |

Một quy trình điều tra thực tế:

1. Ghi nhận request cụ thể: thời điểm, hostname, URI, method, client IP và correlation ID nếu có.
2. Kiểm tra access log và log Tomcat để biết request đã được nhận và response status nào được trả.
3. Xác minh request đã được ánh xạ đến đúng Host, Context và Servlet.
4. Kiểm tra các Valve ở Engine, Host, Context và Wrapper theo đúng thứ tự khai báo.
5. Tạm thời thu hẹp phạm vi quan sát bằng log/metrics phù hợp, tránh bật logging quá chi tiết trên toàn bộ lưu lượng production.
6. Nếu request bị chậm, lấy thread dump và đối chiếu thời gian ở từng lớp với database hoặc dịch vụ phụ thuộc.
7. Sau khi sửa cấu hình, kiểm tra lại một request thành công, một request bị từ chối và một request lỗi để xác nhận thứ tự xử lý mong muốn.

Không nên kết luận một Valve gây lỗi chỉ vì lỗi xuất hiện sau khi thêm Valve. Hãy xác minh class được nạp, vị trí khai báo, thứ tự gọi và log trước/sau lời gọi kế tiếp. Với Valve tùy chỉnh, có thể thêm metric thời gian và bộ đếm số lần short-circuit để biết nó có thực sự tham gia vào request đang điều tra hay không.

## 11. Nguyên tắc thiết kế Pipeline dễ vận hành

Một Pipeline tốt nên có trách nhiệm rõ ràng và chi phí xử lý có thể đo được.

- Đặt Valve ở cấp nhỏ nhất đáp ứng phạm vi cần xử lý; chỉ đặt ở Engine khi thực sự cần áp dụng toàn Service.
- Giữ Valve ngắn gọn, tránh truy cập database hoặc gọi dịch vụ mạng đồng bộ trên mỗi request.
- Dùng metrics có cardinality hợp lý; không dùng URI tùy ý hoặc user ID làm nhãn metric không giới hạn.
- Không ghi dữ liệu nhạy cảm như token, cookie hoặc thông tin xác thực vào access log.
- Cấu hình RemoteIpValve chỉ tin cậy proxy đã xác minh và bảo đảm proxy chuẩn hóa các header chuyển tiếp.
- Kiểm thử thứ tự Valve, nhánh short-circuit, status code và response header.
- Theo dõi thời gian xử lý và lỗi của Valve tùy chỉnh qua tải thực tế.
- Đọc tài liệu đúng phiên bản Tomcat trước khi dùng thuộc tính hoặc Valve mới.

Pipeline và Valve là cơ chế mở rộng mạnh ở tầng Catalina. Pipeline xác định chuỗi xử lý của từng Container; Valve thực hiện công việc tại một mắt xích; Basic Valve chuyển request xuống Container con hoặc đến Servlet. Khi kết hợp đúng vị trí với logging và metrics, người vận hành có thể quan sát request xuyên suốt Engine, Host, Context và Wrapper, đồng thời tìm ra chính xác nơi request bị thay đổi, từ chối hoặc xử lý chậm.
