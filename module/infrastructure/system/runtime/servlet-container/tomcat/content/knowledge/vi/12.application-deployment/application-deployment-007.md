# Parallel deployment và request thuộc các phiên bản khác nhau

Khi triển khai phiên bản mới của một ứng dụng web Java trên Apache Tomcat, việc thay thế ngay WAR cũ có thể làm mất session của người dùng hoặc ngắt các luồng công việc đang thực hiện. **Parallel deployment** là cơ chế Tomcat cho phép nhiều phiên bản của cùng một ứng dụng tồn tại đồng thời trong **một Host, cùng context path**, trong khi các HTTP request được chọn vào phiên bản phù hợp dựa trên thông tin session.

Điểm dễ nhầm là phiên bản mới được triển khai không có nghĩa mọi request lập tức chuyển sang phiên bản mới. Người dùng còn session hợp lệ ở bản cũ có thể tiếp tục được bản cũ phục vụ; người dùng mới hoặc request không có session phù hợp sẽ vào bản mới nhất. Vì vậy, trong một khoảng thời gian, hai người truy cập cùng URL vẫn có thể chạy hai phiên bản mã ứng dụng khác nhau. Bài học này trình bày cách Tomcat đặt tên phiên bản, chọn Context cho từng request, giữ session, kiểm tra kết quả và loại bỏ bản cũ mà không làm gián đoạn người dùng ngoài ý muốn.

## 1. Parallel deployment nằm ở đâu trong kiến trúc Tomcat?

### 1.1. Context path và Context version là hai khái niệm khác nhau

Trong kiến trúc Catalina, Tomcat chọn Host theo tên máy chủ, chọn Context theo context path của request rồi chọn Servlet theo mapping bên trong ứng dụng. Khi dùng parallel deployment, một Host có thể có nhiều Context có **cùng context path** nhưng **context name khác nhau vì có version suffix**.

Ví dụ, hai WAR:

```text
$CATALINA_BASE/webapps/
├── orders##001.war
└── orders##002.war
```

đại diện cho hai Context có cùng URL công khai:

```text
https://shop.example.test/orders/checkout
```

Trong Tomcat, có thể hình dung:

| Thuộc tính | Phiên bản cũ | Phiên bản mới |
|---|---|---|
| File WAR | `orders##001.war` | `orders##002.war` |
| Context path | `/orders` | `/orders` |
| Context version | `001` | `002` |
| Context name | `/orders##001` | `/orders##002` |
| Servlet/filter/listener | Được tạo riêng | Được tạo riêng |
| Session manager | Thuộc Context `001` | Thuộc Context `002` |
| Đường URL của client | `/orders/...` | `/orders/...` |

Client **không truy cập** `/orders##002/checkout` để chọn bản mới. Phần `##002` là định danh nội bộ của Context, được Tomcat dùng để nhận diện phiên bản. URL ứng dụng vẫn là `/orders/checkout`.

### 1.2. Cùng một JVM nhưng nhiều ứng dụng đang hoạt động

Hai Context tồn tại cùng lúc có:

- Instance Servlet và Filter, `ServletContext`, listener và lifecycle riêng.
- Web application classloader riêng theo cơ chế class loading của Tomcat.
- Session manager và tập session thuộc từng phiên bản.
- Cấu hình Context/JNDI resource có thể khác nhau theo từng bản.

Nhưng chúng cũng **chia sẻ** Tomcat process, Java runtime, Connector, tài nguyên máy chủ và có thể cùng truy cập database, cache, queue, file storage hoặc GlobalNamingResources.

Parallel deployment trong một Tomcat instance không phải blue-green với hai JVM độc lập. Nếu JVM crash, cả hai phiên bản cùng ngừng hoạt động. Nếu hai phiên bản dùng chung một database schema không tương thích, sự cố vẫn có thể xuất hiện dù classloader của chúng tách biệt.

### 1.3. Cơ chế nào quyết định request thuộc phiên bản nào?

Tomcat định tuyến theo hai bước chính:

1. Chọn **context path** phù hợp với request URI, ví dụ `/orders`.
2. Trong nhóm các Context có cùng path, chọn **context version** theo session hiện diện và thứ tự phiên bản.

Đây là quyết định của Tomcat ở cấp request. Cùng một TCP keep-alive connection có thể mang nhiều request; mỗi request lại được chọn Context dựa trên thông tin session của chính request đó. Việc kết nối TCP vẫn mở không tự khóa client vào một phiên bản ứng dụng.

## 2. Đặt tên WAR để Tomcat nhận diện nhiều phiên bản

### 2.1. Quy tắc `##`

Tomcat suy ra tên Context, context path và context version từ tên WAR, thư mục hoặc Context descriptor khi Host tự triển khai ứng dụng.

| File/descriptor | Context path | Context version |
|---|---|---|
| `orders.war` | `/orders` | Chuỗi rỗng |
| `orders##001.war` | `/orders` | `001` |
| `orders##002.war` | `/orders` | `002` |
| `shop#api##002.war` | `/shop/api` | `002` |
| `ROOT##002.war` | Context gốc `/` | `002` |
| `orders##002.xml` | `/orders` | `002` |

Dấu `#` đơn thể hiện dấu `/` trong nested context path. Hai dấu `##` tách context path khỏi version identifier. `ROOT` là tên đặc biệt của ứng dụng ở root context.

Ví dụ, muốn hai bản của `/shop/api`, file phải theo quy tắc:

```text
shop#api##001.war
shop#api##002.war
```

Không đặt tên tùy ý như `orders-2.0.war` với kỳ vọng Tomcat tự coi đó là version `2.0` của `/orders`. Theo quy tắc tên file, tên đó có thể tạo context path `/orders-2.0`.

### 2.2. Tomcat so sánh version như chuỗi

Tomcat không tự hiểu Semantic Versioning hay số nguyên khi xếp thứ tự Context version. Nó sử dụng so sánh `String`. Vì vậy:

```text
orders##11.war
orders##2.war
```

có thể được xếp `2` **mới hơn** `11` theo thứ tự từ điển. Nếu dùng số phiên bản thuần số, cần zero-pad đến cùng độ dài:

```text
orders##0002.war
orders##0011.war
```

Đối với phiên bản dạng ngày tháng, dùng chuỗi có thể sắp xếp như `20261128-001` và `20261205-001`. Mọi bản phát hành cần tuân theo một quy ước nhất quán.

Phiên bản không có suffix được coi như chuỗi rỗng, tức thường được xếp trước phiên bản có suffix. Vì vậy, khi chuyển từ `orders.war` sang `orders##001.war`, kiểm tra cả quy tắc mapping và lịch sử session của bản không có version.

### 2.3. App version và Tomcat version là hai thứ riêng biệt

`orders##002.war` là **phiên bản của ứng dụng**. Nó không nói rằng Tomcat đang chạy nhánh `10.1`, `11.0` hay bản vá nào. Hai version của một WAR đang chạy song song trong một Tomcat phải cùng tương thích với Java runtime và Servlet API mà server đó cung cấp.

Ví dụ, Tomcat 11 dùng Jakarta Servlet 6.1 và namespace `jakarta.servlet`. Không thể đặt trực tiếp một WAR xây cho `javax.servlet` của Tomcat 9 cạnh một WAR Jakarta rồi kỳ vọng chúng cùng hoạt động bình thường chỉ vì tên file có `##`.

## 3. Ba quy tắc chọn phiên bản cho mỗi request

Tài liệu Apache Tomcat về Context Container quy định ba trường hợp:

1. **Request không mang thông tin session:** chọn phiên bản mới nhất.
2. **Request mang thông tin session và Tomcat tìm thấy session đó trong session manager của một phiên bản:** chọn phiên bản sở hữu session.
3. **Request mang thông tin session nhưng không session manager nào tìm thấy session phù hợp:** chọn phiên bản mới nhất.

Nội dung này xác định chính xác hành vi của parallel deployment. Tomcat không chọn ngẫu nhiên, cũng không chia traffic 50/50 giữa hai version theo mặc định.

### 3.1. Bảng quyết định với hai bản `001` và `002`

Giả sử `002` là version mới nhất và cả hai đang chạy:

| Request | Trạng thái session trong Tomcat | Context được chọn |
|---|---|---|
| Browser mới, không gửi `JSESSIONID` | Không có session được cung cấp | `002` |
| API client không dùng session | Không có session được cung cấp | `002` |
| Browser gửi ID của session đang tồn tại ở `001` | Session khớp trong manager `001` | `001` |
| Browser gửi ID của session đang tồn tại ở `002` | Session khớp trong manager `002` | `002` |
| Browser gửi ID cũ đã hết hạn hoặc bị invalidated ở mọi version | Không tìm thấy session phù hợp | `002` |
| Browser gửi một session ID không hợp lệ/không tồn tại | Không tìm thấy session phù hợp | `002` |

Lưu ý: chọn Context mới nhất khi session không khớp **không có nghĩa Tomcat tự tạo session mới**. Việc tạo session thường chỉ diễn ra khi code/framework yêu cầu, chẳng hạn `request.getSession(true)`.

### 3.2. Cây quyết định routing

```mermaid
flowchart TD
    A[HTTP request tới /orders/...] --> B[Tomcat tìm nhóm Context path /orders]
    B --> C{Request có thông tin session?}
    C -->|Không| D[Chọn Context có version mới nhất]
    C -->|Có| E[Kiểm tra Session Manager của các version]
    E --> F{Tìm thấy session tương ứng?}
    F -->|Có| G[Chọn Context sở hữu session]
    F -->|Không| D
    D --> H[Dispatch Filter / Servlet]
    G --> H
```

Cây này áp dụng trong phạm vi Host và instance Tomcat nhận request. Nó không tự quyết định một load balancer phải gửi request tới **node nào** trong cụm nhiều JVM.

### 3.3. Tại sao request của cùng một URL có thể chạy code khác nhau?

Ví dụ người dùng A đã đăng nhập khi chỉ có `001`. Cookie của A tham chiếu tới session do `001` quản lý. Sau khi `002` được deploy, Tomcat vẫn tìm thấy session A ở `001` và đưa A tới code cũ. Trong khi đó người dùng B mở trình duyệt mới, không có session; B đi vào `002`.

Cùng URL `/orders/checkout` nhưng:

- A có thể nhìn thấy giao diện và logic checkout của `001`.
- B có thể nhìn thấy giao diện và logic checkout của `002`.
- Tài nguyên tĩnh, JavaScript, HTML, API contract và session state của hai bản có thể khác nhau.

Đây là **hành vi thiết kế** của parallel deployment. Cần chủ động quản lý tương thích API, dữ liệu và trải nghiệm người dùng trong thời gian chuyển tiếp.

## 4. Một timeline triển khai có người dùng cũ và mới

Giả sử ứng dụng bán hàng chạy trên Tomcat standalone với Context `/orders`.

| Thời điểm | Sự kiện | Kết quả |
|---|---|---|
| T0 | Chỉ deploy `orders##001.war` | Mọi request hợp lệ vào `001` |
| T1 | A đăng nhập, nhận session `S-A` từ `001` | Session `S-A` thuộc `001` |
| T2 | Deploy thêm `orders##002.war` | Cả `001` và `002` cùng chạy |
| T3 | A gọi `GET /orders/cart` với `S-A` | Request vào `001` |
| T4 | B truy cập lần đầu, không có cookie session | Request vào `002` |
| T5 | B đăng nhập, nhận session `S-B` của `002` | Các request sau của B vào `002` |
| T6 | Session `S-A` hết hạn ở `001` | Request tiếp theo của A không còn khớp session cũ |
| T7 | A gửi cookie cũ và gọi lại `/orders` | Tomcat chọn `002`; ứng dụng có thể yêu cầu đăng nhập lại |

Sơ đồ sequence:

```mermaid
sequenceDiagram
    participant A as Browser A (session 001)
    participant B as Browser B (mới)
    participant T as Tomcat Host
    participant V1 as Context /orders##001
    participant V2 as Context /orders##002

    Note over T: Hai phiên bản đã được triển khai
    A->>T: GET /orders/cart, cookie S-A
    T->>V1: Tìm thấy S-A trong manager 001
    V1-->>A: Response từ 001
    B->>T: GET /orders/cart, không cookie
    T->>V2: Không có session, chọn mới nhất
    V2-->>B: Response từ 002
    B->>T: POST /orders/login
    T->>V2: Tạo session S-B
    V2-->>B: Set-Cookie JSESSIONID=S-B
    A->>T: GET /orders/cart, S-A đã hết hạn
    T->>V2: Không tìm thấy S-A, chọn mới nhất
    V2-->>A: Response từ 002
```

Sơ đồ chỉ hiển thị thông tin phiên bản để giải thích. Trong HTTP response bình thường, không cần công khai phiên bản hay session ID cho client. Khi kiểm thử, có thể dùng một endpoint chẩn đoán được giới hạn quyền để xác định Context xử lý request.

### 4.1. Request đã bắt đầu có chuyển phiên bản giữa chừng không?

Khi một request đã được dispatch vào Servlet của `001`, việc deploy `002` không tự thay code đang chạy của request đó. Request vẫn tiếp tục trong phiên bản được chọn ban đầu, miễn Context đó còn hoạt động.

Nếu người vận hành stop/undeploy `001` trong khi request đang chạy, Tomcat và ứng dụng có thể cần dừng request theo lifecycle; không nên dựa vào parallel deployment để bảo đảm mọi request dài luôn hoàn tất. Drain, timeout và cleanup vẫn phải được thiết kế.

### 4.2. Session ID có thể đến từ đâu?

Servlet container thường nhận session tracking information qua cookie, mặc định thường là `JSESSIONID`; nếu URL rewriting được bật và dùng, session ID có thể xuất hiện trong đường dẫn dưới dạng `;jsessionid=...`.

Với hệ thống web hiện đại, nên ưu tiên cookie có cấu hình bảo mật phù hợp. Tránh đưa session ID vào URL công khai, log hoặc link chia sẻ vì có nguy cơ rò rỉ và session fixation. Tomcat định tuyến dựa trên thông tin session mà nó nhận được, không dựa vào tên người dùng hay JWT một cách tự động.

### 4.3. Ứng dụng stateless khác gì?

Một endpoint xác thực hoàn toàn bằng bearer token, không sử dụng Tomcat HTTP session, không tự gắn request vào bản cũ. Những request stateless như vậy thường vào phiên bản mới nhất sau khi `002` đã deploy.

Do đó parallel deployment **không phải cơ chế canary chia traffic theo phần trăm**. Nếu muốn 5% người dùng chạy bản mới và 95% chạy bản cũ, cần thiết kế routing tại load balancer/API gateway hoặc cơ chế điều hướng riêng, đồng thời quản lý session phù hợp.

## 5. Session manager và vòng đời session giữa các phiên bản

### 5.1. Session thuộc về Context version nào?

Mỗi Context có session manager của nó. Khi tạo session trong `001`, session đó nằm trong phạm vi quản lý của `001`. Khi tạo session trong `002`, session thuộc `002`.

Parallel deployment không tự copy toàn bộ `HttpSession` của `001` sang `002`. Nó giữ request có session cũ tiếp tục ở đúng phiên bản có thể hiểu dữ liệu session đó.

Điều này đặc biệt hữu ích khi class lưu trong session thay đổi giữa hai release, ví dụ `CartV1` và `CartV2` có cấu trúc khác nhau. Tomcat có thể tránh việc chuyển một người dùng cũ sang bản mới quá sớm, nhưng bạn vẫn phải đánh giá tương thích khi session hết hạn hoặc người dùng bắt đầu session mới.

### 5.2. Mất, hết hạn hoặc invalidate session

Một session có thể không còn hợp lệ khi:

- Session timeout theo cấu hình của Context.
- Ứng dụng gọi `session.invalidate()`, ví dụ khi logout.
- Context cũ bị stop/undeploy và session không còn được quản lý.
- Tomcat instance restart mà session không được khôi phục theo cơ chế đã cấu hình.
- Load balancer chuyển request sang node không có session đó.
- Cookie bị xóa, thay đổi path/domain hoặc client không gửi cookie.

Khi Tomcat không tìm thấy session trong tất cả version của Host, nó chọn phiên bản mới nhất. Nếu ứng dụng dựa vào session để xác thực, người dùng có thể phải đăng nhập lại. Đây không phải sự cố routing nếu session cũ đã hết hạn đúng thiết kế.

### 5.3. Session timeout dài có thể giữ phiên bản cũ lâu

Một user có session sống 8 giờ có thể tiếp tục chạy `001` nhiều giờ sau khi `002` đã deploy. Nếu cấu hình session tồn tại vô hạn hoặc session được refresh thường xuyên, phiên bản cũ có thể không tự biến mất theo thời gian mong muốn.

Trước rollout, cần biết:

- Session timeout của từng Context.
- Tỷ lệ session còn active ở bản cũ.
- Có bao nhiêu session có hoạt động kéo dài.
- Có cơ chế logout/invalidate hoặc thông báo chuyển phiên bản hay không.
- Có thể chờ hết session hay cần kế hoạch kết thúc phiên bản cũ theo hạn vận hành.

Không đặt session timeout quá ngắn chỉ để ép người dùng sang bản mới nếu điều đó làm mất nghiệp vụ đang thực hiện. Cần cân bằng trải nghiệm, bảo mật và chi phí giữ nhiều version đồng thời.

### 5.4. Session replication, persistence và shared store

Trong một Tomcat instance, Tomcat có thể kiểm tra các session manager của những version mà instance đó biết. Trong cụm nhiều JVM, session có thể được lưu trong bộ nhớ của từng node, được replicate hoặc đặt ở một kho dùng chung tùy kiến trúc.

Cần hiểu phạm vi thực tế:

- **Local in-memory sessions:** mỗi node chỉ biết session đang có trên node đó.
- **Sticky routing:** load balancer cố gắng gửi request của client về cùng node, nhưng session vẫn có thể mất khi node hỏng.
- **Replicated/distributed sessions:** yêu cầu cấu hình tương thích và có thể phát sinh chi phí serialization, network, consistency.
- **Shared session store:** framework hoặc session manager bên ngoài có thể quản lý state riêng; phải kiểm tra cách nó tạo và tìm session theo version.

Không suy ra rằng hai Context version chia sẻ state chỉ vì dùng chung Redis hoặc cluster. Nếu dùng cùng session key namespace mà dữ liệu/serialization khác nhau, phiên bản cũ và mới có thể đọc nhầm hoặc ghi đè trạng thái. Thiết kế key namespace và tương thích dữ liệu phải được kiểm thử.

## 6. Kiểm tra Context version trong mã Servlet

Tomcat cung cấp ServletContext attribute `org.apache.catalina.webappVersion` để truy xuất version identifier của web application đang xử lý request.

Ví dụ Servlet chẩn đoán cho Tomcat 10+/Jakarta Servlet:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.io.PrintWriter;

@WebServlet("/diag/version")
public class VersionProbeServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        // Chỉ dùng query flag này trong môi trường kiểm thử.
        boolean createSession =
                "true".equals(request.getParameter("createSession"));

        HttpSession session = createSession
                ? request.getSession(true)
                : request.getSession(false);

        String version = (String) getServletContext()
                .getAttribute("org.apache.catalina.webappVersion");

        response.setContentType("text/plain; charset=UTF-8");

        try (PrintWriter writer = response.getWriter()) {
            writer.println("contextPath=" + request.getContextPath());
            writer.println("version=" + version);
            writer.println("hasSession=" + (session != null));
            writer.println("requestedSessionIdValid="
                    + request.isRequestedSessionIdValid());
        }
    }
}
```

Endpoint có thể trả:

```text
contextPath=/orders
version=001
hasSession=true
requestedSessionIdValid=true
```

hoặc:

```text
contextPath=/orders
version=002
hasSession=false
requestedSessionIdValid=false
```

**Lưu ý:** Servlet này chỉ để kiểm thử trong staging hoặc môi trường được bảo vệ. Không để endpoint tạo session tùy ý, tiết lộ metadata chi tiết hoặc phát sinh tải không cần thiết trên production. Không trả raw session ID, cookie xác thực hoặc dữ liệu cá nhân trong response. Với Tomcat 9, đổi import từ `jakarta.servlet.*` sang `javax.servlet.*` cho API Servlet tương ứng.

### 6.1. Vì sao không đọc version từ URL?

Cùng URL `/orders/diag/version` có thể trả version khác nhau tùy session. Nếu cố suy luận từ request URI, kết quả sẽ sai vì version suffix không xuất hiện trong URL công khai.

Nên lấy Context version từ attribute do Tomcat cung cấp và có thể gắn version ở log nội bộ, trace hoặc metric. Đồng thời cần ghi artifact digest/build ID riêng vì `001` có thể chỉ là định danh phân luồng của một release.

### 6.2. Session không được tạo chỉ để làm health check

Health/readiness endpoint thường không nên tự gọi `getSession(true)`. Nếu health check tạo session, mỗi lần probe có thể tạo session không cần thiết và làm sai số liệu session của phiên bản.

Với probe chỉ quan sát, dùng `getSession(false)` hoặc hoàn toàn không truy cập session. Nếu cần kiểm thử session routing, hãy dùng endpoint kiểm thử chuyên biệt và cookie jar riêng.

## 7. Cấu hình Host và triển khai hai WAR

### 7.1. Ví dụ cấu hình Host

Một Host có thể bật auto deployment như sau:

```xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="true"
      autoDeploy="true"
      deployOnStartup="true"
      undeployOldVersions="false">
    <!-- Các Valve và cấu hình Host khác -->
</Host>
```

Ý nghĩa:

| Thuộc tính | Ý nghĩa |
|---|---|
| `appBase` | Thư mục Tomcat tìm WAR hoặc ứng dụng đã giải nén |
| `deployOnStartup` | Tự triển khai ứng dụng khi Host khởi động |
| `autoDeploy` | Kiểm tra ứng dụng mới/thay đổi khi Tomcat đang chạy |
| `unpackWARs` | Cho phép giải nén WAR |
| `undeployOldVersions` | Cho phép tự gỡ phiên bản cũ không còn được dùng trong điều kiện tài liệu quy định |

Ví dụ để giải thích cấu hình, không phải khuyến nghị cho mọi môi trường production. Cần cân nhắc quản lý artifact và lịch triển khai khi dùng `autoDeploy`.

### 7.2. Chuẩn bị các artifact versioned

Một pipeline triển khai có thể tạo:

```text
release/
├── orders-2.8.4.war       # Artifact build của release N
└── orders-2.8.5.war       # Artifact build của release N+1

Tomcat appBase/
├── orders##001.war        # Bản nội dung tương ứng 2.8.4
└── orders##002.war        # Bản nội dung tương ứng 2.8.5
```

Trong ví dụ, số `001`/`002` là version dùng cho Tomcat routing; số `2.8.4`/`2.8.5` là application release version. Pipeline phải lưu mapping giữa hai tên để phục vụ rollback và kiểm toán.

Không build lại WAR hoặc sửa thư viện sau khi đổi tên. Quy trình nên xác minh checksum của bytes gốc và bytes đã đưa tới máy triển khai.

### 7.3. Không chép WAR dở vào thư mục Tomcat đang theo dõi

Khi `autoDeploy=true`, việc chép một WAR đang upload dở dưới tên cuối cùng vào `appBase` có thể khiến Tomcat quan sát artifact chưa hoàn chỉnh. Nên:

1. Tải artifact vào thư mục staging **nằm ngoài** `appBase`.
2. Xác minh kích thước, checksum và chữ ký nếu có.
3. Chuẩn bị tên WAR versioned theo quy ước.
4. Đưa file đã hoàn chỉnh vào `appBase` bằng thao tác triển khai có kiểm soát; nếu dùng rename nguyên tử, thao tác phải trên cùng filesystem và được kiểm thử.
5. Theo dõi log triển khai, Context startup, health check và số phiên bản đang phục vụ.

Không cập nhật nội dung của `orders##001.war` để biến nó thành release mới. Thao tác đó là thay artifact tại chỗ, có thể kích hoạt redeploy bản cũ và làm gián đoạn chính các session được giữ ở `001`. Hãy tạo một version identifier mới.

### 7.4. Deployment bằng Tomcat Manager

Tomcat Manager có Text API để liệt kê ứng dụng và thao tác theo path/version:

```text
/manager/text/list
/manager/text/deploy?path=/orders&version=002
/manager/text/undeploy?path=/orders&version=001
```

Trong parallel deployment, các lệnh Manager cần xác định **cặp `path` và `version`** nếu thao tác với một Context cụ thể. Khi không chỉ định `path`, quy tắc suy ra path/version từ tên artifact có thể được dùng theo tài liệu Manager.

Ví dụ chỉ đọc trạng thái qua Manager đã được bảo vệ:

```bash
curl --fail --silent --show-error \
  --netrc-file /run/secrets/tomcat-manager-netrc \
  "http://127.0.0.1:8080/manager/text/list"
```

Đầu ra có thể giống:

```text
OK - Listed applications for virtual host localhost
/orders:running:4:orders##001
/orders:running:2:orders##002
```

Con số trong cột session là số session active tại thời điểm lấy thống kê. Cột cuối thể hiện tên Context đã deploy. Tài khoản Manager cần role phù hợp như `manager-script` và phải bị giới hạn truy cập ở mạng quản trị. Ví dụ giả định file `.netrc` đã được cấu hình cho host tương ứng với quyền file an toàn; không đưa password vào command line hoặc tài liệu.

**Cẩn trọng:** Manager `/undeploy` có thể xóa WAR, thư mục ứng dụng và Context XML nằm trong các vị trí do Tomcat quản lý. Không gọi thao tác này trên bản cũ trước khi xác minh session, request dài và chính sách rollback.

## 8. Tự động và thủ công gỡ phiên bản cũ

### 8.1. `undeployOldVersions` có tác dụng gì?

Tomcat Host có thuộc tính `undeployOldVersions` để kiểm tra và gỡ các phiên bản cũ không còn được sử dụng theo quy tắc parallel deployment.

Theo tài liệu Tomcat 11:

- Mặc định `undeployOldVersions=false`.
- Cơ chế này chỉ áp dụng khi `autoDeploy=true`.
- Việc gỡ bản cũ diễn ra trong quá trình auto deployment; không phải bảo đảm gỡ ngay tức thì khi vừa deploy bản mới.
- Bản cũ còn session hoạt động có thể cần được giữ lại.

Ví dụ khi muốn sử dụng chính sách dọn version tự động, phải hiểu điều kiện vận hành:

```xml
<Host name="localhost"
      appBase="webapps"
      autoDeploy="true"
      deployOnStartup="true"
      undeployOldVersions="true" />
```

Không nên bật tùy chọn chỉ vì muốn giảm số WAR trong thư mục. Cần xác minh cách Tomcat nhận biết phiên bản nào không còn được dùng và cơ chế session của ứng dụng.

### 8.2. Khi nào nên gỡ một version thủ công?

Có thể cân nhắc gỡ `001` khi:

1. `002` đã ổn định và đang phục vụ request mới.
2. Session active ở `001` đã về 0 hoặc đội vận hành đã quyết định xử lý phần session còn lại.
3. Không còn request dài, WebSocket, async request hoặc task nền cần hoàn tất tại `001`.
4. Dữ liệu, database schema, message contract và session storage không bị ảnh hưởng bởi việc gỡ.
5. Artifact cũ còn được lưu trong kho và có kế hoạch rollback nếu cần.
6. Các metric và log xác nhận không còn luồng nghiệp vụ phụ thuộc vào `001`.

Không chỉ dựa vào số session bằng 0. Một ứng dụng stateless vẫn có thể đang xử lý request dài; ứng dụng khác có thể dùng WebSocket hoặc background worker mà không dùng HttpSession.

### 8.3. Stop, undeploy và xóa file không giống nhau

- **Stop Context:** dừng instance ứng dụng nhưng vẫn giữ bản deploy để có thể start lại.
- **Undeploy Context:** gỡ ứng dụng khỏi Tomcat và có thể xóa các artifact do Tomcat quản lý.
- **Xóa trực tiếp WAR:** có thể khiến cơ chế autoDeploy gỡ/redeploy tùy cấu hình, nhưng không có cùng tính rõ ràng và khả năng kiểm soát như quy trình Manager/release automation.

Để vận hành an toàn, ghi rõ chính xác `path + version` trước khi thao tác. Không dùng một lệnh `undeploy` thiếu version trong hệ thống đang có nhiều Context cùng path nếu chưa hiểu chính xác mục tiêu.

## 9. Parallel deployment khi có nhiều Tomcat node

### 9.1. Tomcat định tuyến version trong từng instance

Giả sử load balancer gửi request tới ba instance Tomcat:

```text
                  Load balancer
                /       |       \
           Tomcat A  Tomcat B  Tomcat C
           001,002   001,002   001,002
```

Mỗi Tomcat instance có các Context và session manager riêng. Quy tắc session-aware version routing áp dụng sau khi request đã tới instance đó. Load balancer phải quyết định **node nào** nhận request trước.

Nếu A có session local `S-A` của version `001` nhưng request bị chuyển sang B mà B không có session đó, B có thể không tìm được session và chọn version mới nhất `002`. Điều này khác hoàn toàn với việc Tomcat tìm đúng session trên A.

### 9.2. Sticky session và phân tán session

Các lựa chọn phổ biến:

| Mô hình | Lợi ích | Giới hạn |
|---|---|---|
| Sticky session ở load balancer | Dễ giữ người dùng trên node có local session | Node hỏng có thể làm mất session; cân bằng tải không đều |
| Session replication/cluster manager | Có thể khôi phục session ở node khác nếu cấu hình đúng | Serialization, network, consistency và tương thích version |
| Shared session store | Nhiều node có thể truy cập state theo cơ chế chung | Phải quản lý key namespace, schema, timeout và cô lập giữa version |
| Stateless authentication | Không phụ thuộc Tomcat HttpSession cho xác thực | Request không session thường đi vào latest; không giữ phiên bản cũ tự động |

Không cấu hình sticky session của load balancer rồi cho rằng đã giải quyết mọi vấn đề phiên bản. Một node có thể nhận cùng cookie session nhưng không có session trong manager của Context tương ứng nếu session bị invalidated hoặc chưa được replicate.

### 9.3. Rolling deploy ở cấp node và parallel deploy ở cấp Context

Hai kỹ thuật có thể kết hợp:

- **Rolling deployment:** lần lượt cập nhật các Tomcat node sau khi drain traffic.
- **Parallel deployment:** trên mỗi node, nhiều Context version cùng tồn tại và Tomcat định tuyến theo session.

Trong giai đoạn rolling, có thể xảy ra tình trạng node A đã có `002`, node B vẫn chỉ có `001`. Khi đó những request không session đến A vào `002` nhưng đến B vào `001`. Vì thế phải kiểm soát lịch rollout và routing của load balancer; parallel deployment không bảo đảm toàn cụm chỉ dùng một version cho mọi request mới.

### 9.4. Không dùng parallel deployment thay cho canary theo phần trăm

Nếu ứng dụng dùng session, lưu lượng ở bản cũ phụ thuộc tuổi thọ session. Khi session dài và người dùng hoạt động thường xuyên, bản cũ có thể giữ phần lớn traffic lâu hơn dự kiến. Ngược lại, với API stateless, hầu như mọi request có thể chuyển sang bản mới ngay khi node đã deploy nó.

Canary yêu cầu phân bổ theo tỷ lệ hoặc nhóm đối tượng có chủ đích. Hãy dùng điều khiển traffic ở gateway/load balancer và kiểm thử cookie/session nếu muốn canary, không kỳ vọng `##` cung cấp tỷ lệ routing.

## 10. Hai phiên bản cùng chạy phải tương thích với tài nguyên dùng chung

### 10.1. Database schema và migration

Bản `001` và `002` có thể cùng truy vấn database. Nếu `002` thay đổi schema theo cách phá tương thích, `001` có thể bắt đầu lỗi ngay khi migration chạy, dù vẫn được giữ lại để phục vụ session cũ.

Nên dùng mô hình **expand-and-contract**:

1. Mở rộng schema trước: thêm cột/bảng mới mà không xóa cấu trúc cũ.
2. Phát hành code mới vẫn đọc/ghi tương thích với schema cũ.
3. Chuyển đổi dữ liệu hoặc dual-write khi cần.
4. Xác minh không còn Context cũ phụ thuộc cấu trúc cũ.
5. Chỉ contract/xóa cấu trúc cũ trong một release tiếp theo.

Không chạy migration phá hủy đồng thời với việc duy trì session trên bản cũ.

### 10.2. Cache và cấu trúc dữ liệu

Hai version có thể dùng chung Redis, object storage hoặc shared filesystem. Nếu `002` thay đổi format JSON hoặc cache key, `001` vẫn có thể đọc giá trị mới và thất bại.

Các cách xử lý:

- Version hóa cache key, ví dụ `orders:cache:v1` và `orders:cache:v2`.
- Thực hiện dual-read/dual-write khi cần chuyển đổi dữ liệu.
- Không dùng chung namespace session giữa version nếu serialization khác nhau mà chưa thiết kế tương thích.
- Tránh xóa toàn bộ cache đột ngột nếu có thể tạo tải lớn lên database.

### 10.3. Message consumer, cron job và background task

Hai Context version đều có thể chạy `ServletContextListener`, scheduler và consumer riêng. Nếu cả `001` và `002` cùng lên lịch gửi email hoặc tổng hợp đơn hàng, có thể tạo tác vụ trùng lặp.

Cần xác định rõ:

- Task chạy một lần toàn cụm hay một lần mỗi Context?
- Có consumer group, distributed lock hoặc leader election không?
- Message schema có tương thích với cả hai version không?
- Handler có idempotency để tránh xử lý trùng không?
- Khi undeploy, consumer và executor có cleanup đúng không?

Không coi classloader tách biệt là bằng chứng rằng side effect nghiệp vụ cũng tách biệt.

### 10.4. JNDI, pool và giới hạn tài nguyên

Mỗi Context có thể khai báo DataSource riêng hoặc link tới resource chung. Khi chạy song song, tổng số connection của tất cả pool có thể tăng. Ví dụ mỗi phiên bản giữ pool tối đa 30 connection thì hai bản có thể cần tổng 60 connection cho cùng database nếu đều sử dụng pool riêng.

Cần theo dõi:

- Tổng connection pool và thread của cả hai version.
- Heap và metaspace vì class và resource được nạp hai lần.
- CPU, GC và số thread background.
- JMX MBean name, scheduler name, file lock hoặc port mà hai bản có thể tranh chấp.

Các thành phần dùng tên toàn JVM phải có namespace theo ứng dụng/version hoặc cơ chế đăng ký an toàn để tránh xung đột.

### 10.5. HTTP API contract và tài nguyên frontend

Nếu bản `001` trả HTML/JavaScript tham chiếu một API hoặc static asset đã bị đổi trong `002`, người dùng cũ có thể gặp lỗi. Khi hai bản cùng chạy, hãy bảo đảm:

- API path và payload còn tương thích trong giai đoạn chuyển tiếp.
- Static asset được version hóa và cache policy phù hợp.
- Cookie name/path/domain và security flags nhất quán nếu thiết kế dựa trên session.
- Các browser tab cũ không bị buộc tải script mới không tương thích với HTML cũ.
- Event/message schema tương thích với consumer cũ.

## 11. Async request, WebSocket và các luồng không có session

### 11.1. Long-running request

Một request đồng bộ hoặc Servlet async có thể tiếp tục chạy trong Context `001` khi `002` đã được deploy. Vì vậy, số session bằng 0 không chứng minh rằng không còn request active.

Khi chuẩn bị undeploy bản cũ, theo dõi request đang chạy, async task, thread pool và timeout. Dùng drain hợp lý và giới hạn thời gian đóng Context.

### 11.2. WebSocket và SSE

WebSocket là kết nối dài; endpoint đã được khởi tạo từ Context nào sẽ gắn với version/code của Context đó trong thời gian kết nối còn hoạt động, miễn Context còn chạy. Server-Sent Events hoặc streaming response cũng có thể giữ công việc đang chạy lâu hơn một HTTP request bình thường.

Parallel deployment không tự di chuyển một kết nối WebSocket đang mở từ `001` sang `002`. Khi cần loại bỏ Context cũ, ứng dụng nên có cơ chế thông báo reconnect, đóng có kiểm soát và phục hồi subscription/state ở phiên bản mới.

### 11.3. Không có HttpSession không có nghĩa không có state

Một API stateless theo góc nhìn Tomcat vẫn có thể có state ở cơ sở dữ liệu, queue, client hoặc hệ thống ngoài. Chọn latest version chỉ dựa trên việc không có session không đảm bảo nghiệp vụ giữa hai bản tương thích.

Cần có idempotency key, transaction boundary và cơ chế tránh xử lý trùng cho các thao tác ghi dữ liệu, đặc biệt khi retry sau timeout hoặc khi client chuyển từ bản cũ sang bản mới.

## 12. Rollback và xử lý khi phiên bản mới có lỗi

### 12.1. Vấn đề của rollback trong parallel deployment

Giả sử `002` đã được deploy và một số người dùng có session ở `002`. Phát hiện lỗi, đội vận hành muốn quay về code của `001`.

Chỉ deploy lại `001` dưới tên cũ có thể không làm request mới chuyển sang `001`, bởi `002` vẫn có version cao hơn. Nếu gỡ `002` ngay, các session đang ở `002` có thể mất và request đang chạy có thể bị ngắt.

### 12.2. Hai lựa chọn rollback thường gặp

**Lựa chọn A — Dừng/gỡ `002` có kiểm soát.**

Drain traffic, đánh giá session và request đang ở `002`, bảo đảm artifact `001` còn hoạt động, sau đó stop/undeploy `002` theo quy trình. Cách này có thể buộc người dùng của `002` đăng nhập lại hoặc thử lại giao dịch, nên cần đánh giá tác động.

**Lựa chọn B — Phát hành code tốt dưới một version mới hơn.**

Ví dụ tạo `orders##003.war` chứa code đã xác minh tương ứng release ổn định. Request mới không có session phù hợp sẽ vào `003`. Tuy nhiên, người dùng vẫn có session hợp lệ ở `002` có thể tiếp tục chạy code lỗi của `002` cho tới khi session hết hạn hoặc bản đó được dừng.

Vì vậy lựa chọn B chỉ giải quyết routing cho request mới; muốn loại bỏ lỗi cho tất cả người dùng vẫn cần xử lý các session đang ở `002`.

### 12.3. Không rollback database theo cách phá dữ liệu

Rollback WAR không tự rollback database migration hoặc các giao dịch đã commit. Nếu schema được mở rộng tương thích, phiên bản cũ có thể tiếp tục chạy. Nếu schema đã bị xóa hoặc dữ liệu thay đổi không thể đảo ngược, cần kế hoạch riêng cho migration và phục hồi dữ liệu.

Trước phát hành, nên có release manifest ghi build ID, artifact digest, Tomcat context version, config revision và migration version. Khi rollback, xác nhận cả các thành phần phụ thuộc, không chỉ trạng thái HTTP 200.

## 13. Theo dõi phiên bản thực sự phục vụ request

### 13.1. Metric cần tách theo Context version

Trong giai đoạn song song, tổng HTTP 5xx hoặc latency toàn Tomcat có thể che giấu lỗi chỉ xảy ra ở `002`. Nên tách tối thiểu:

- Request rate theo Context version.
- Status code và error rate theo Context version.
- Latency p50/p95/p99 theo Context version.
- Session active và session creation/expiration theo Context version.
- Async request, WebSocket connection và background task theo version nếu có.
- Thread, JDBC pool và resource usage của từng Context.
- Tỷ lệ traffic từ request không session đi vào bản mới.

Không dùng session count làm chỉ số duy nhất. Nó không phản ánh request stateless hoặc WebSocket không dùng HTTP session.

### 13.2. Access log, APM và correlation ID

Có thể bổ sung version trong log/trace bằng metadata của Context. Ví dụ mỗi Servlet có thể lấy `org.apache.catalina.webappVersion` để gắn tag version vào MDC hoặc span attribute trong phạm vi request rồi xóa MDC trong `finally`.

Không ghi raw `JSESSIONID`, access token hoặc cookie vào log. Chỉ cần correlation ID và version identifier không nhạy cảm để xác định request đã chạy ở code nào.

### 13.3. Quan sát bằng Tomcat Manager

Text Manager `/list` trả Context, trạng thái và số session active. Trong parallel deployment có thể thấy hai hàng cùng context path nhưng có tên Context khác nhau:

```text
/orders:running:37:orders##001
/orders:running:12:orders##002
```

Có thể dùng thống kê này cùng metric ứng dụng để quyết định thời điểm gỡ bản cũ. Không expose Manager hoặc JMX ra mạng công cộng. Hạn chế tài khoản, mạng và audit các thao tác quản trị.

### 13.4. Những điều cần xác minh trước khi tuyên bố rollout thành công

Một bản mới đã deploy thành công chỉ mới xác nhận Context khởi động. Cần xác minh thêm:

1. Request mới không session thực sự vào version mới nhất.
2. Session cũ còn hợp lệ tiếp tục vào version cũ.
3. Session tạo sau rollout thuộc version mới.
4. Session cũ hết hạn được xử lý phù hợp khi request vào version mới.
5. Database và API hoạt động đúng khi hai version đồng thời chạy.
6. Không có xung đột scheduler, JNDI, cache, port hoặc MBean.
7. Session, request và background task của bản cũ giảm theo kế hoạch.
8. Có phương án xử lý nếu phiên bản mới bị lỗi.

## 14. Thực hành kiểm thử session-aware routing

### 14.1. Chuẩn bị môi trường

Dùng Tomcat staging, một ứng dụng `orders` có endpoint chẩn đoán từ mục 6 và hai WAR được build từ hai release khác nhau:

```text
orders##001.war
orders##002.war
```

Giả định Host cho phép triển khai song song qua `appBase` hoặc deployment automation. Tài khoản quản trị phải có quyền phù hợp. Không dùng session production của người dùng thật.

### 14.2. Tạo session ở version `001`

Khi mới chỉ có `001`, dùng cookie jar để lưu session:

```bash
curl -i -c old-user.cookies \
  "http://localhost:8080/orders/diag/version?createSession=true"
```

Kết quả kỳ vọng:

```text
version=001
hasSession=true
```

Cookie jar có thể chứa token session và phải được bảo vệ như dữ liệu nhạy cảm. Dùng file này trong môi trường thử nghiệm, không commit vào Git hay chia sẻ qua ticket.

### 14.3. Triển khai `002` và kiểm tra client cũ

Deploy thêm `orders##002.war` và xác minh cả hai Context đều running. Sau đó dùng cookie jar cũ:

```bash
curl -i -b old-user.cookies \
  "http://localhost:8080/orders/diag/version"
```

Kết quả kỳ vọng nếu session `001` vẫn còn:

```text
version=001
hasSession=true
requestedSessionIdValid=true
```

Request được route về bản cũ dù bản mới đã có mặt.

### 14.4. Kiểm tra client mới không có session

Không gửi cookie jar:

```bash
curl -i "http://localhost:8080/orders/diag/version"
```

Kết quả kỳ vọng:

```text
version=002
hasSession=false
```

Nếu tạo session mới:

```bash
curl -i -c new-user.cookies \
  "http://localhost:8080/orders/diag/version?createSession=true"
```

Kết quả:

```text
version=002
hasSession=true
```

### 14.5. Kiểm tra session cũ đã hết hạn

Đợi session của `001` hết hạn theo chính sách staging hoặc dùng chức năng logout/invalidate được thiết kế riêng cho môi trường thử nghiệm. Gửi lại cookie jar cũ:

```bash
curl -i -b old-user.cookies \
  "http://localhost:8080/orders/diag/version"
```

Nếu session không còn trong bất kỳ manager nào, kỳ vọng là `version=002`. Ứng dụng có thể yêu cầu đăng nhập lại, tùy luồng xác thực.

### 14.6. Kịch bản kiểm thử nâng cao

Nên mở rộng bài tập với các trường hợp:

| Kịch bản | Điều cần quan sát |
|---|---|
| Session cũ hợp lệ | Route về version cũ |
| Session mới | Route về latest version |
| Cookie session ngẫu nhiên không tồn tại | Latest version, không tự khôi phục session |
| JWT-only request | Không có HttpSession thì thường vào latest |
| Async request đang chạy khi deploy version mới | Request hiện hữu không bị tự chuyển sang code mới |
| Gỡ bản cũ khi còn session | Ảnh hưởng tới session/request, cần xử lý có kế hoạch |
| Hai node không replicate session | Một node có thể không tìm thấy session do node khác tạo |
| Tăng session timeout | Version cũ có thể phải tồn tại lâu hơn |
| Rollback version mới | Kiểm tra cả người dùng đã có session ở bản lỗi |
| Parallel deploy với DB migration | Cả hai code path phải tương thích schema mới |

Khi thử nghiệm, ghi lại timestamp, version identifier, session active, response status, thời gian xử lý và kết quả của từng kịch bản để phân biệt lỗi ứng dụng với quy tắc routing.

## 15. Các nhầm lẫn và sự cố thường gặp

| Nhầm lẫn hoặc triệu chứng | Giải thích | Cách xử lý |
|---|---|---|
| Đổi tên thành `orders-002.war` để deploy song song | Đây có thể trở thành context path khác | Dùng `orders##002.war` đúng convention |
| Cho rằng URL `/orders##002` chọn bản 002 | Version suffix thuộc Context name, không phải public URL | Giữ URL `/orders`; kiểm tra bằng Context version attribute |
| Tưởng tất cả request chuyển sang bản mới | Session hợp lệ được giữ ở version sở hữu | Kiểm tra cookie/session và thống kê từng Context |
| Tưởng Tomcat chia traffic 50/50 | Quy tắc routing dựa trên session, không theo tỷ lệ | Dùng gateway/LB nếu cần canary |
| Tên `##10` bị xếp cũ hơn `##2` | Tomcat so sánh version dạng chuỗi | Zero-pad số version |
| Client có JWT vẫn ở bản cũ | JWT không phải Tomcat HttpSession | Dùng routing ngoài nếu cần stickiness cho API stateless |
| Session cũ đi vào latest trên node khác | Node đó có thể không có session local | Kiểm tra sticky routing và replication |
| Auto cleanup không chạy | `undeployOldVersions` mặc định false, cần autoDeploy true | Kiểm tra Host config và session count |
| Bản cũ còn session mãi | Session timeout dài hoặc liên tục được refresh | Đặt chính sách kết thúc version cũ |
| Session count bằng 0 nhưng vẫn có traffic | Stateless request hoặc long-running request không cần session | Xem request metrics, async, WebSocket và task |
| Hai version chạy hai cron job | Mỗi Context có lifecycle riêng | Dùng leader election, distributed lock hoặc scheduler riêng |
| Rollback code không hiệu quả | Version lỗi còn session hợp lệ hoặc version suffix vẫn cao hơn | Xử lý phiên bản lỗi và session theo kế hoạch |
| Hai version dùng shared session/cache key | Có thể không tương thích serialization | Namespace/version dữ liệu và kiểm thử |
| Gỡ bản cũ làm mất dữ liệu | File upload/state đặt trong WAR hoặc thư mục giải nén | Chuyển dữ liệu bền vững ra ngoài artifact |
| Chỉ test URL trả 200 | Có thể không biết request đã chạy version nào | Dùng version tag, cookie jar và test table |

## 16. Checklist vận hành parallel deployment

### Trước triển khai

- [ ] WAR cũ/mới có version suffix đúng, thứ tự so sánh không bị sai.
- [ ] Artifact được build một lần, định danh và lưu checksum.
- [ ] Hai release tương thích cùng Tomcat/JDK/Servlet API.
- [ ] Database schema hỗ trợ hai phiên bản cùng lúc.
- [ ] Cache, queue, session store và background job tương thích.
- [ ] Session timeout và cách drain người dùng cũ được xác định.
- [ ] Host `autoDeploy`, `deployOnStartup` và `undeployOldVersions` được hiểu rõ.
- [ ] Có metric theo Context version và kịch bản rollback.

### Trong triển khai

- [ ] WAR mới được stage hoàn chỉnh và xác minh trước khi deploy.
- [ ] Không sửa WAR cũ đang chạy.
- [ ] Context mới khởi động, health check đạt.
- [ ] Client mới không session vào latest version.
- [ ] Client có session cũ vẫn vào version sở hữu session.
- [ ] Không phát sinh xung đột scheduler, pool, port, MBean hoặc JNDI.
- [ ] Không để Manager hoặc endpoint chẩn đoán bị truy cập công khai.

### Sau triển khai

- [ ] Theo dõi session count, request rate, lỗi và latency của từng version.
- [ ] Xác minh async request, WebSocket và background task của bản cũ.
- [ ] Chỉ gỡ bản cũ khi đạt tiêu chí session/request và chính sách người dùng.
- [ ] Giữ artifact cũ và metadata để rollback.
- [ ] Ghi release manifest, version routing, thời gian deploy và kết quả test.
- [ ] Thử quy trình hết hạn session, gỡ version và rollback trên staging.

## 17. Những điểm cần nhớ

- Tomcat parallel deployment cho phép nhiều Context version của cùng một ứng dụng có **cùng context path** trong một Host.
- Tên `orders##002.war` tạo version `002` của `/orders`; URL client vẫn là `/orders`.
- Version suffix được so sánh như **String**; cần zero-pad nếu dùng số thuần.
- **Không có session:** Tomcat chọn version mới nhất.
- **Session tồn tại ở một version:** Tomcat chọn version sở hữu session.
- **Có session ID nhưng không tìm thấy session:** Tomcat chọn version mới nhất; không tự tạo session nếu ứng dụng không yêu cầu.
- Session thuộc manager của Context tương ứng; Tomcat không tự migrate toàn bộ session từ bản cũ sang bản mới.
- Cơ chế chọn version là của từng Tomcat instance; load balancer, sticky routing và session replication phải được thiết kế riêng cho cụm.
- Stateless request thường đi vào latest; parallel deployment không mặc định phân chia traffic theo phần trăm.
- Hai version chia sẻ nhiều dependency và tài nguyên: schema, cache, queue, scheduler và pool phải tương thích trong giai đoạn song song.
- `undeployOldVersions` mặc định tắt và chỉ hoạt động cùng `autoDeploy`; cần kiểm tra session/request trước khi gỡ.
- Rollback cần xử lý cả phiên bản đang lỗi **và** session của người dùng đã được tạo trong phiên bản đó.
- Trước khi kết thúc rollout, kiểm thử định tuyến bằng cookie jar và xác minh metric theo version.

## Tài liệu tham chiếu chính thức

Nội dung quy tắc routing, tên Context, thứ tự phiên bản và Host cleanup được đối chiếu với tài liệu Apache Tomcat 11.0.29 ngày **28/11/2026**. Khi triển khai trên nhánh khác, đọc Configuration Reference của đúng phiên bản Tomcat.

- [Apache Tomcat 11 — Context Container: Parallel deployment và Naming](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html#Parallel_deployment)
- [Apache Tomcat 11 — Context Container: Naming](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html#Naming)
- [Apache Tomcat 11 — Host Container: autoDeploy và undeployOldVersions](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Manager App: Common Parameters, List, Deploy, Undeploy](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Tomcat Web Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 — Clustering/Session Replication](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/)
