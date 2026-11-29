# Kiểm thử session, timeout và đăng nhập đồng thời trên Apache Tomcat

## 1. Mục tiêu của bài học

Trong module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, ta học kiến trúc và vận hành Apache Tomcat như một servlet container cho ứng dụng web Java: từ connector, vòng đời servlet, classloader, triển khai WAR đến session và JNDI; đồng thời thực hành TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Bài thuộc chương **Kiểm thử** này tập trung vào một vấn đề xuyên suốt: một phiên HTTP được tạo, sử dụng, hết hạn và vô hiệu hóa đúng theo hợp đồng của ứng dụng hay chưa, nhất là khi cùng một tài khoản đăng nhập ở nhiều nơi.

Sau bài học, người học có thể:

- Giải thích mối quan hệ giữa cookie `JSESSIONID`, `HttpSession` và trạng thái đăng nhập.
- Thiết lập và kiểm chứng timeout theo thời gian **không hoạt động**; phân biệt timeout với thời gian sống tuyệt đối.
- Thiết kế phép thử cho tạo session, tái sử dụng, logout, session fixation và nhiều client đăng nhập đồng thời.
- Dùng hai cookie jar độc lập để tái hiện hành vi thay cho suy đoán từ hai tab trong một trình duyệt.
- Xác định lỗi do ứng dụng, cấu hình Tomcat, proxy, nhiều node hoặc bộ lưu session; quan sát hệ thống mà không ghi lộ session ID.

**Giới hạn quan trọng:** Tomcat cung cấp cơ chế quản lý HTTP session; chính sách “một tài khoản chỉ được có một phiên đăng nhập” thường do ứng dụng hoặc framework bảo mật thực hiện. Vì vậy bài kiểm thử phải bắt đầu bằng việc xác định chính sách mong đợi, không mặc định Tomcat tự cấm đăng nhập đồng thời.

## 2. Mô hình session cần nắm trước khi kiểm thử

HTTP không có trạng thái giữa các request. Với ứng dụng servlet chạy trên Tomcat, luồng thông dụng là:

~~~text
Client A                            Apache Tomcat                       Ứng dụng
   | GET /app ... (chưa có cookie)       |                                 |
   |----------------------------------->| tạo/tra cứu HttpSession         |
   |                                    |-------------------------------->|
   |<--- Set-Cookie: JSESSIONID=... -----|                                 |
   | GET /app ...; Cookie: JSESSIONID=.. |                                 |
   |----------------------------------->| tìm session theo ID             |
   |                                    |-------------------------------->|
   |<-----------------------------------|<--------------------------------|
~~~

Cookie `JSESSIONID` thường chỉ mang **định danh phiên**, còn dữ liệu session được lưu phía máy chủ hoặc trong kho session tích hợp. Trạng thái “đã đăng nhập” là một điều kiện bổ sung do container-managed authentication, ứng dụng hoặc framework bảo mật quản lý. Một session đang tồn tại **không đồng nghĩa** người dùng đã được xác thực.

| Khái niệm | Ý nghĩa kiểm thử |
| --- | --- |
| `request.getSession(true)` hoặc `getSession()` | Lấy session hiện có; có thể tạo session mới. Việc chỉ gọi endpoint này có thể làm phát sinh cookie và gây sai kết quả khi thử logout. |
| `request.getSession(false)` | Chỉ lấy session hiện có; trả `null` nếu không có session hợp lệ, không tự tạo mới. |
| `session.getId()` | Định danh phiên; là thông tin nhạy cảm, không xuất vào log công khai hoặc URL. |
| `session.getMaxInactiveInterval()` | Ngưỡng không hoạt động, tính bằng **giây**. |
| `session.getLastAccessedTime()` | Mốc lần gần nhất container ghi nhận client request gắn với session, tính bằng mili giây từ epoch; không phải thời điểm đọc/ghi một attribute. |
| `session.invalidate()` | Vô hiệu hóa session tại server; mọi quyền truy cập dựa trên phiên cũ phải bị từ chối. |
| `request.changeSessionId()` | Đổi ID của session hiện có, hữu ích khi chuyển từ chưa xác thực sang đã xác thực để chống session fixation. |

Một request hợp lệ có thể gia hạn thời gian không hoạt động của session. Vì vậy, endpoint polling, request nền, kiểm tra sức khỏe có gắn cookie hoặc chính bài test đang gọi `/me` có thể khiến session chưa hết hạn như dự kiến. Chỉ tính các request thực sự gắn với session đang thử.

Cũng cần phân biệt:

- **Idle timeout:** session hết hiệu lực sau một khoảng không có request sử dụng session. Đây là cơ chế chuẩn được `HttpSession` hỗ trợ.
- **Absolute timeout:** buộc đăng nhập lại sau tổng thời gian kể từ lúc đăng nhập, dù vẫn hoạt động. Đây là chính sách cần thêm logic ứng dụng/framework; chỉ đặt `session-timeout` không đảm bảo yêu cầu này.
- **Logout:** người dùng chủ động kết thúc phiên và ứng dụng hủy trạng thái xác thực, thường kèm `invalidate()`.
- **Concurrent login:** hai phiên độc lập cùng đăng nhập một tài khoản; kết quả phụ thuộc vào chính sách do sản phẩm quy định.

## 3. Xác định hợp đồng trước khi chạy test

Nhóm phát triển, kiểm thử và vận hành cần thống nhất một hợp đồng có thể quan sát được. Ví dụ trong môi trường thử nghiệm:

| Hành vi | Hợp đồng minh họa |
| --- | --- |
| Truy cập endpoint cần xác thực khi chưa đăng nhập | Trả HTTP `401` cho API; ứng dụng web có thể chuyển hướng `302` đến trang đăng nhập. |
| Đăng nhập thành công | Client nhận session đã xác thực và truy cập được tài nguyên được bảo vệ. |
| Hết idle timeout | Request kế tiếp không còn được quyền như phiên cũ; API trả `401` hoặc giao diện chuyển hướng. |
| Logout | Session cũ bị hủy; phát lại cookie cũ không khôi phục được quyền. |
| Đăng nhập đồng thời | Chọn rõ: cho phép nhiều phiên; từ chối phiên mới; hoặc chấp nhận phiên mới và thu hồi phiên cũ. |
| Đăng nhập trên node khác / khởi động lại | Xác định riêng theo kiến trúc: sticky session, replication, kho session chung và chính sách khôi phục phiên. |

Các đường dẫn `/login`, `/api/me`, `/logout` xuất hiện trong bài là **hợp đồng minh họa**. Khi thực hành phải ánh xạ sang endpoint thực của WAR. Một API có thể trả JSON, trong khi ứng dụng FORM authentication sử dụng redirect; hãy kiểm tra **quyền thực tế** thay vì buộc mọi ứng dụng trả cùng một mã HTTP.

Cần chuẩn bị ít nhất hai client A và B độc lập (hai trình duyệt với profile riêng, cửa sổ thường và private, hoặc hai cookie jar). Hai tab trong cùng profile thường chia sẻ cookie, nên không đủ để mô phỏng hai session đăng nhập khác nhau.

## 4. Cấu hình timeout và một endpoint quan sát dùng trong môi trường test

### 4.1. Cấu hình ở mức ứng dụng

Với một WAR dùng Jakarta Servlet trên Tomcat 10.1+, có thể cấu hình timeout trong `WEB-INF/web.xml`:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">
    <session-config>
        <!-- Đơn vị: phút; đặt 1 chỉ cho môi trường kiểm thử -->
        <session-timeout>1</session-timeout>
    </session-config>
</web-app>
~~~

Giá trị trên là **1 phút**, không phải 1 giây. Cấu hình trong ứng dụng và việc gọi `setMaxInactiveInterval` có thể làm thay đổi thời hạn hiệu lực của session; hãy kiểm tra giá trị thực tế của session đang thử. Nếu ứng dụng không đặt riêng, Tomcat có thể dùng cấu hình mặc định trong cấu hình web chung của server. Không dựa vào giả định “mặc định luôn 30 phút” khi kiểm tra môi trường cụ thể.

Để chạy test nhanh, chỉ trong môi trường thử nghiệm có thể đặt:

~~~java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(5); // 5 giây cho riêng session này
~~~

Giá trị âm (và giá trị 0 theo quy ước Servlet) có thể làm session không tự hết hạn theo idle timeout; không dùng các giá trị này để thử cơ chế hết hạn. Ở production, đặt timeout theo chính sách bảo mật và trải nghiệm người dùng, không giữ timeout cực ngắn từ bài lab.

### 4.2. Servlet kiểm chứng session

Đoạn servlet sau tạo một session nếu chưa có, tăng bộ đếm request gắn với session đó và in ngưỡng idle timeout. Triển khai **chỉ trong môi trường học tập/kiểm thử** rồi gỡ khỏi WAR phát hành.

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/lab/session")
public class SessionProbeServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(true);

        if ("true".equals(request.getParameter("short"))) {
            session.setMaxInactiveInterval(5);
        }

        Integer previous = (Integer) session.getAttribute("lab.count");
        int count = previous == null ? 1 : previous + 1;
        session.setAttribute("lab.count", count);

        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().printf(
            "count=%d%nmaxIdleSeconds=%d%n",
            count, session.getMaxInactiveInterval()
        );
    }
}
~~~

Ví dụ dùng namespace `jakarta.servlet.*` phù hợp Tomcat 10+. Với ứng dụng chạy Tomcat 9, API tương ứng nằm trong namespace `javax.servlet.*`; cần dùng dependency Servlet API đúng phiên bản, không trộn hai namespace.

Endpoint này chứng minh **phiên sống/chết qua giá trị đếm**. Nó không chứng minh một người có còn được đăng nhập hay không; để kiểm tra xác thực phải gọi tài nguyên được bảo vệ của ứng dụng. Một session mới có thể được tạo ngay ở request sau khi phiên cũ hết hạn.

## 5. Kịch bản thủ công: hai cookie jar, timeout và tái sử dụng session

Ví dụ PowerShell dưới đây dùng `curl.exe` (phân biệt với alias `curl` trên một số phiên bản PowerShell) và TLS đã được hệ thống tin cậy. Thay `/myapp` bằng context path của WAR:

~~~powershell
$base = "https://localhost:8443/myapp"

# Client A: tạo session, đặt idle timeout là 5 giây trong lab.
curl.exe -sS -i -c .\tomcat-a.cookies "$base/lab/session?short=true"

# A: gửi lại cookie, bộ đếm dự kiến tăng từ 1 lên 2.
curl.exe -sS -i -b .\tomcat-a.cookies -c .\tomcat-a.cookies "$base/lab/session"

# Client B: KHÔNG gửi cookie của A; nhận một session độc lập.
curl.exe -sS -i -c .\tomcat-b.cookies "$base/lab/session"

# Không tạo request nào khác bằng cookie của A trong hơn 5 giây.
Start-Sleep -Seconds 7

# A: cookie cũ không còn trỏ tới session hợp lệ; bộ đếm về 1.
curl.exe -sS -i -b .\tomcat-a.cookies -c .\tomcat-a.cookies "$base/lab/session"
~~~

Tạo hai file cookie mới cho mỗi lần chạy để tránh mang trạng thái của bài test trước. Dấu hiệu mong đợi cho A là `count=1`, tiếp theo `count=2`, rồi `count=1` sau khi để yên quá hạn. B có `count=1` riêng. Khi đọc header, quan sát `Set-Cookie` ở request tạo session, và `Cookie` ở request gửi lại (có thể dùng chế độ xem request của công cụ thử nghiệm). Không yêu cầu server phải gửi `Set-Cookie` trên **mọi** response.

Chú ý: `Start-Sleep` chỉ là cách thử thủ công. Thời điểm dọn session ở Tomcat có thể chạy nền hoặc xảy ra khi phiên được truy cập lại, vì vậy kiểm thử phải khẳng định **quyền truy cập và trạng thái sau ngưỡng**; không kết luận lỗi chỉ vì callback hủy session hoặc chỉ số JMX chưa đổi đúng ngay mili giây thứ năm.

### 5.1. Kiểm thử hoạt động kéo dài phiên

Tạo session A với ngưỡng 5 giây, sau 3 giây gọi endpoint lab bằng cookie A, sau 3 giây nữa gọi lại. Nếu các request đều gắn với cùng session, bộ đếm tăng tiếp: idle timeout được tính lại theo hoạt động. Ngược lại, gọi `Start-Sleep -Seconds 7` mà không có request nào với cookie A rồi kiểm tra lại phải tạo session mới.

Bài thử này giúp phát hiện polling nền đã vô tình gia hạn session. Tốt nhất tắt tự làm mới, WebSocket/heartbeat hoặc những request tự động gắn cùng cookie khi thử trường hợp “không hoạt động”.

### 5.2. Kiểm thử logout và cookie cũ

Thao tác với ứng dụng thực có chức năng đăng nhập:

1. Đăng nhập qua client A; truy cập `/api/me` hoặc trang cần xác thực và ghi nhận quyền truy cập thành công.
2. Lưu cookie A của session thử nghiệm, sau đó gọi chức năng logout đúng phương thức mà ứng dụng quy định (thường là `POST` có bảo vệ CSRF).
3. Dùng lại cookie A trước khi logout để gửi request đến cùng tài nguyên được bảo vệ.
4. Khẳng định request bị từ chối theo hợp đồng. Nếu cần, xác minh logout cũng xóa hoặc hết hạn cookie ở trình duyệt.

**Không coi việc cookie biến mất là tiêu chí duy nhất.** Server có thể đã hủy session trong khi client vẫn còn cookie cũ; ngược lại, client xóa cookie nhưng session phía server còn sống cho tới khi bị hủy/hết hạn. Kiểm thử đạt khi session cũ không còn cấp quyền truy cập.

## 6. Ma trận kiểm thử session và timeout

| Mã | Điều kiện / thao tác | Kỳ vọng cần khẳng định |
| --- | --- | --- |
| S01 | Client mới không gửi cookie, truy cập luồng tạo session | Server tạo session theo nhu cầu; client có định danh để quay lại. |
| S02 | Gửi nhiều request liên tiếp với cùng cookie | State (ví dụ bộ đếm) được giữ cho cùng session. |
| S03 | Hai cookie jar A/B cùng truy cập | State độc lập; dữ liệu của A không lẫn sang B. |
| S04 | Không có request gắn với A lâu hơn idle timeout | Trạng thái A không còn hợp lệ; tài nguyên bảo vệ từ chối truy cập. |
| S05 | A có request hợp lệ trước mỗi ngưỡng idle | Session được gia hạn theo chính sách; không hết hạn sớm. |
| S06 | A logout rồi phát lại cookie cũ | Không lấy lại được trạng thái xác thực. |
| S07 | Session không xác thực tồn tại trước login; sau login đổi ID | ID trước xác thực không dùng để chiếm phiên đã xác thực. |
| S08 | Client gửi `JSESSIONID` giả hoặc đã hết hạn | Không được gắn vào phiên của người khác; có thể được cấp phiên mới. |
| S09 | Ứng dụng dùng nhiều WAR/context | Cookie path và phạm vi session đúng thiết kế, không rò trạng thái qua context. |
| S10 | Nhiều request gần thời điểm hết hạn | Không request nào tiếp tục dùng quyền của session đã bị vô hiệu hóa trái hợp đồng. |

Ở S07, với luồng có session trước đăng nhập, hãy ghi nhận ID trước/sau bằng công cụ kiểm thử được kiểm soát; **không** đưa ID thực vào báo cáo, issue công khai hoặc log. Có thể kiểm chứng trực tiếp rằng cookie trước đăng nhập không truy cập được tài nguyên bảo vệ. Nếu framework tự đổi ID khi xác thực, dùng hành vi thực tế ấy làm tiêu chí. Một ID mới sau **mọi** request không phải mục tiêu: làm vậy có thể phá quản lý phiên.

Ở S09, đặc biệt kiểm tra thuộc tính `Path` của cookie nếu các WAR cùng domain. Hai cookie cùng tên nhưng khác path, hoặc cân bằng tải xử lý route không nhất quán, thường dẫn tới lỗi “lúc đăng nhập được, lúc bị logout”.

## 7. Kiểm thử đăng nhập đồng thời đúng chính sách

### 7.1. Xác định chính sách trước khi chạy

Ba chính sách phổ biến:

| Chính sách | B đăng nhập cùng tài khoản sau A | Điều kiện đạt |
| --- | --- | --- |
| Cho phép nhiều phiên | Cả A và B tiếp tục dùng được | Hai session độc lập, dữ liệu không lẫn nhau; logout A chỉ tác động B nếu sản phẩm quy định logout toàn thiết bị. |
| Chỉ một phiên; từ chối login sau | B nhận thông báo hoặc kết quả từ chối theo hợp đồng | A còn quyền; B không đạt quyền xác thực. |
| Chỉ một phiên; phiên mới thay thế phiên cũ | B đăng nhập thành công, A bị thu hồi | Lần truy cập tài nguyên bảo vệ tiếp theo bằng cookie A bị từ chối; B còn quyền. |

Không có cấu hình `session-timeout` nào tự biến Tomcat thành bộ giới hạn một tài khoản/một phiên. Với Spring Security hoặc cơ chế đăng nhập tùy biến, cần kiểm tra cấu hình session registry, cách chọn “từ chối mới” hay “đá cũ”, cơ chế lưu trạng thái và phạm vi giữa các node.

### 7.2. Quy trình thử với hai client độc lập

1. Mở A và B ở hai profile hoặc hai cookie jar riêng. Cùng dùng **một tài khoản thử nghiệm** với dữ liệu không nhạy cảm.
2. Đăng nhập trên A. Xác nhận gọi tài nguyên bảo vệ từ A thành công.
3. Đăng nhập cùng tài khoản trên B. Ghi nhận kết quả của B và mọi thông báo “đăng nhập nơi khác”.
4. Truy cập lại tài nguyên bảo vệ từ **cả A và B**, dùng session/cookie riêng.
5. So sánh kết quả với đúng chính sách ở bảng trên. Không suy diễn chỉ từ thông báo hiển thị hoặc sự kiện login.
6. Nếu cho phép nhiều phiên, logout A rồi kiểm tra B. Nếu có tính năng “đăng xuất mọi thiết bị”, kiểm tra cả A/B đều bị thu hồi.
7. Thử lại khi đảo thứ tự login, trên thiết bị/browser khác, và khi A đang mở request dài.

Hai tab cùng profile thường gửi một `JSESSIONID`; đăng nhập trên tab B có thể ghi đè trạng thái xác thực của A ngay trong **cùng session**. Điều này khác hẳn hai session độc lập của cùng tài khoản. Tách riêng hai dạng thử để không kết luận sai về giới hạn đăng nhập đồng thời.

### 7.3. Thử race condition và nhiều node

Với chính sách chỉ một phiên, cần thêm bài test song song:

- Chuẩn bị ít nhất hai client độc lập chưa đăng nhập, dùng cùng tài khoản thử.
- Dùng công cụ tải như JMeter để gửi hai hoặc nhiều yêu cầu login gần như đồng thời; mỗi virtual user có cookie riêng, không chia sẻ cookie manager giữa các client.
- Khi các login đã trả kết quả, truy cập tài nguyên bảo vệ với **mọi** session được cấp; khẳng định số session thực sự còn quyền không vượt quá giới hạn đã định.
- Lặp lại khi request đi qua load balancer tới các node Tomcat khác nhau. Nếu registry lưu cục bộ từng JVM mà chính sách đòi giới hạn toàn cụm, hai node có thể cùng cho đăng nhập; cần kho trạng thái chung và thao tác cập nhật có tính nguyên tử.

Không kiểm chứng race condition chỉ bằng việc đọc một bản ghi “last login” trong cơ sở dữ liệu: có thể đã có hai request cùng vượt qua phép kiểm tra rồi mới cập nhật bản ghi. Tiêu chí cuối cùng là **các session còn truy cập được**. Không dựa vào thứ tự hoàn thành request để mặc định A luôn bị thu hồi trước B; hãy so với chính sách xử lý tranh chấp đã công bố.

## 8. Kiểm thử bảo mật của session

### 8.1. Session fixation và đổi ID khi đăng nhập

Session fixation xảy ra khi kẻ tấn công có thể khiến nạn nhân sử dụng một ID session đã biết từ trước xác thực. Một biện pháp phổ biến là đổi session ID sau đăng nhập thành công:

~~~java
// Đặt trong luồng login thành công sau khi đã xác thực người dùng.
// Chỉ là đoạn minh họa: tích hợp đúng với auth framework đang sử dụng.
HttpSession session = request.getSession(true);
request.changeSessionId();
session.setAttribute("authenticatedUserId", userId);
~~~

Đoạn code không thay thế việc xác thực mật khẩu, MFA, quản lý security context hoặc kiểm soát quyền. Nếu Spring Security hay cơ chế container-managed authentication đã có biện pháp chống fixation, kiểm tra cấu hình và hành vi của cơ chế đó; tránh tự đổi ID nhiều lần trong cùng luồng.

Phép thử: nhận session chưa xác thực, login, kiểm tra ID trước đăng nhập không còn cho phép truy cập như phiên đã xác thực; ID sau đăng nhập hoạt động. Nếu ID trước login không tồn tại vì app chưa tạo session, điều chỉnh thiết lập bài thử để tạo một session hợp lệ trước khi login.

### 8.2. Cookie, TLS và đường truyền

Quan sát header `Set-Cookie` của session:

- `HttpOnly` giúp JavaScript ở trang web không đọc trực tiếp cookie; vẫn cần chống XSS vì XSS có thể gửi request thay người dùng.
- `Secure` yêu cầu cookie chỉ được gửi qua HTTPS. Kiểm tra cả HTTPS tại trình duyệt và cấu hình proxy/Tomcat khi TLS kết thúc ở reverse proxy.
- `SameSite` (`Lax`, `Strict` hoặc `None`) phải phù hợp chức năng, SSO và yêu cầu trình duyệt; `SameSite=None` thường đòi `Secure` trên trình duyệt hiện đại.
- `Path` và `Domain` phải giới hạn phạm vi cần thiết; không vô tình gửi session cookie sang ứng dụng khác.
- Nếu ứng dụng hỗ trợ truyền session ID trong URL như `;jsessionid=...`, kiểm tra chính sách loại bỏ hoặc hạn chế kỹ thuật này vì ID có thể đi vào history, Referer và log.

Cookie flag thường được cấu hình tại ứng dụng hoặc Tomcat (`web.xml`, cookie configuration, CookieProcessor tùy phiên bản). Dùng header và request thực tế để xác nhận; đừng chỉ tin vào cấu hình trong repository. Khi kiểm thử bảo mật, dùng tài khoản và session thử nghiệm được phép, không sao chép cookie người dùng thật.

### 8.3. Timeout, logout và CSRF

Kiểm thử thêm các ranh giới quan trọng:

- Gửi request được bảo vệ sau timeout; không thể tái sử dụng thông tin xác thực chỉ nhờ cookie cũ.
- Logout phải thu hồi session/server-side authentication state; nếu có remember-me token hoặc access token độc lập, kiểm tra chính sách thu hồi riêng cho những token đó.
- Nếu ứng dụng dùng cookie để xác thực, endpoint thay đổi trạng thái như logout/login có thể cần CSRF protection; kiểm thử đúng phương thức HTTP và token theo cấu hình ứng dụng.
- Cache trình duyệt có thể hiển thị trang cũ sau logout. Dùng một request thực sự tới tài nguyên bảo vệ để phân biệt cache với quyền truy cập server.

## 9. Tự động hóa và chống test sai

Một bộ test tốt chia thành ba mức, mỗi mức trả lời một câu hỏi khác nhau:

| Mức | Công cụ hoặc cách làm | Điều kiểm chứng |
| --- | --- | --- |
| Unit / component | Mock servlet request/session hoặc test service quản lý phiên | Logic đổi trạng thái, tính hạn, quy tắc thu hồi phiên theo account. |
| Integration với Tomcat thật | WAR test + HTTP client giữ cookie jar | `JSESSIONID`, hiệu lực session, cookie flags, logout, callback của container. |
| End-to-end / load | Browser automation, JMeter, k6 với client độc lập | Login đồng thời, race condition, load balancer, nhiều node, UX khi phiên bị thu hồi. |

Mock session không thay thế kiểm thử expire thực tế trong container. Với các test phụ thuộc thời gian, cấu hình timeout ngắn **cho riêng bài test**, tránh giả lập thời gian bằng việc chỉnh đồng hồ hệ điều hành. Chừa một biên độ nhỏ khi chạy qua mạng, nhưng tuyệt đối không khẳng định phiên sống hay chết bằng một `sleep` duy nhất mà thiếu request xác minh kết quả.

Ví dụ thuật toán test integration:

~~~text
Tạo client A với cookie jar riêng.
GET /lab/session?short=true -> assert count=1, maxIdleSeconds=5.
GET /lab/session bằng A      -> assert count=2.
Không phát request gắn cookie A trong hơn 5 giây.
GET /lab/session bằng A      -> assert count=1 (session mới).

Đăng nhập tài khoản thử bằng A và B (cookie jar độc lập).
GET tài nguyên bảo vệ từ A/B.
Assert kết quả theo chính sách đăng nhập đồng thời.
Logout hoặc thu hồi session; phát lại cookie cũ; assert không còn quyền.
~~~

Nếu dùng JMeter, cấu hình HTTP Cookie Manager để mỗi thread có trạng thái cookie riêng. Với bài kiểm thử nhiều tài khoản, cấp dữ liệu thử phù hợp; với bài “cùng tài khoản”, chủ ý để các thread dùng chung một username và **không** dùng chung cookie jar. Thu thập status, redirect, response time và tỉ lệ bị từ chối; không lưu password hoặc toàn bộ header chứa cookie vào artifact báo cáo.

## 10. Quan sát trên Tomcat và xử lý lỗi

Trong vận hành, nên kết hợp ba lớp quan sát:

1. **Ở ứng dụng:** ghi sự kiện login thành công/thất bại, logout, session bị thu hồi, lý do hết hạn và correlation ID. Không ghi nguyên văn `JSESSIONID` hoặc secret; nếu cần liên kết sự kiện, dùng định danh được băm hoặc mã nội bộ phi nhạy cảm.
2. **Ở Tomcat:** theo dõi bộ quản lý session của context (ví dụ các chỉ số JMX như `activeSessions`, `sessionCounter`, `expiredSessions`, tùy Manager/phiên bản), kiểm tra cấu hình timeout của ứng dụng và hoạt động khi reload/restart.
3. **Ở hạ tầng:** xem access log đã ẩn thông tin nhạy cảm, reverse proxy, sticky route, health check, TLS và kho session phân tán nếu sử dụng.

Các vấn đề phổ biến và hướng chẩn đoán:

| Triệu chứng | Giả thuyết cần kiểm chứng | Bài test cô lập |
| --- | --- | --- |
| Session không hết hạn | Request nền gia hạn session; timeout cấu hình khác dự kiến; session bị đặt không hết hạn | Dùng client `curl.exe` không có polling, in `maxIdleSeconds`, thử khoảng idle đủ dài. |
| Vừa login lại mất quyền | Cookie `Secure` không được gửi trên HTTP; path/domain sai; reverse proxy làm sai scheme; node khác không có session | Theo dõi `Set-Cookie` và `Cookie`, thử dính một node rồi qua load balancer. |
| Session “mất” ngẫu nhiên | Deploy/reload, restart, mất dữ liệu in-memory, route không ổn định | Đánh dấu mốc từng node và kiểm tra hành vi theo thiết kế lưu session. |
| Hai login cùng vượt giới hạn | Registry phiên lưu cục bộ hoặc thao tác kiểm tra/cấp quyền thiếu nguyên tử | Chạy login song song và test trên nhiều node; kiểm tra mọi session còn quyền. |
| Logout xong vẫn vào được | Chỉ xóa cookie phía client, cache hiển thị cũ, hoặc token khác vẫn hợp lệ | Gửi request mới với cookie cũ và kiểm tra server authorization. |
| Kiểm thử timeout lúc pass lúc fail | Sai đơn vị phút/giây; sleep sát ngưỡng; request kiểm tra tự gia hạn | Dùng `setMaxInactiveInterval` trong lab, chờ quá ngưỡng có biên độ, xác minh bằng request cuối. |

Với `HttpSessionListener.sessionDestroyed`, việc nhận sự kiện do timeout có thể không trùng chính xác thời điểm cấu hình: Tomcat có thể phát hiện session hết hạn trong quá trình quét nền hoặc khi truy cập. Kết luận dựa trên việc session cũ **còn cấp quyền hay không**, rồi dùng sự kiện và JMX để chẩn đoán nguyên nhân.

Đối với cụm nhiều Tomcat, xác định rõ có dùng session replication, sticky session hoặc kho lưu session dùng chung. Một `HttpSession` mặc định được quản lý theo context/JVM không tự đảm bảo sống qua mọi lần restart hay chuyển node. Không dùng bài test single-node để kết luận hệ thống nhiều node đã đúng.

## 11. Bài thực hành và tiêu chí hoàn thành

**Bối cảnh:** Một WAR chạy trên Tomcat cần idle timeout 60 giây. Sản phẩm quy định phiên mới cùng tài khoản được phép đăng nhập và sẽ thu hồi phiên cũ. Ứng dụng có trang yêu cầu xác thực và chạy sau reverse proxy HTTPS.

Thực hiện theo thứ tự:

1. Cấu hình timeout 1 phút ở môi trường test, tạo hai client A/B độc lập và kiểm tra S01–S05.
2. Đăng nhập bằng A, sau đó B; với **cùng** tài khoản thử, xác nhận B còn quyền và request tiếp theo từ A bị từ chối.
3. Chạy hai login gần như đồng thời, xác nhận sau khi các thao tác hoàn tất chỉ còn tối đa một phiên có quyền.
4. Đăng nhập, logout và phát lại cookie cũ; xác nhận không thể truy cập tài nguyên bảo vệ.
5. Kiểm tra `Secure`, `HttpOnly`, `SameSite`, `Path`, đổi ID sau login và đường đi qua reverse proxy; đánh dấu kết quả nào thuộc framework thay vì Tomcat.
6. Kiểm tra cùng bộ thử khi request đi qua hai node nếu môi trường có nhiều Tomcat; ghi rõ cơ chế chia sẻ hoặc gắn route session.

Báo cáo kiểm thử nên có: phiên bản Tomcat và Servlet API, context path, endpoint kiểm tra, timeout thực, loại client và số cookie jar, chính sách concurrent login, số node, mã HTTP hoặc kết quả quyền truy cập, thời gian từng hành động, kết quả mong đợi/thực tế, mã tương quan an toàn và cách tái hiện lỗi. Không lưu session ID hoặc mật khẩu trong ảnh chụp và bản ghi chia sẻ.

Một bài kiểm thử **đạt** khi nó chứng minh được session độc lập giữa các client, hết hạn đúng cơ chế idle timeout, không khôi phục quyền bằng cookie đã logout/hết hạn, bảo vệ trước việc cố định ID và thực thi chính xác chính sách đăng nhập đồng thời trong kiến trúc triển khai thực tế.
