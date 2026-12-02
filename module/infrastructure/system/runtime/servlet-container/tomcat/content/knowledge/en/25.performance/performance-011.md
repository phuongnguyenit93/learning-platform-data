# HTTP/2 và hiệu năng cần kiểm chứng theo tình huống

## 1. Vấn đề: bật HTTP/2 có chắc ứng dụng Java nhanh hơn?

Apache Tomcat là servlet container cho các ứng dụng Java web. Khi tối ưu hiệu năng, đội vận hành thường thấy một gợi ý: “Bật HTTP/2 để tải trang nhanh hơn và dùng ít kết nối hơn”. Nhận định này **có điều kiện đúng**, nhưng không thể biến thành quy tắc chung cho mọi ứng dụng, client và topology.

Giả sử có hai hệ thống:

- **Hệ thống A:** một trang web trả hàng chục tài nguyên nhỏ, browser đi qua mạng có RTT cao, mọi tài nguyên cùng origin, backend đủ năng lực.
- **Hệ thống B:** API thực hiện một truy vấn database kéo dài 1,5 giây, mỗi client gửi một request tuần tự, database đang gần giới hạn.

HTTP/2 có thể giảm một số chi phí kết nối và giúp tận dụng multiplexing ở hệ thống A. Ở hệ thống B, đổi HTTP/1.1 sang HTTP/2 **không tự làm database xử lý SQL nhanh hơn**. Nếu triển khai không kiểm soát số stream, nó thậm chí có thể khiến nhiều tác vụ đổ vào backend cùng lúc và tăng tail latency.

Bài học trong chương **Hiệu năng** này xây dựng phương pháp đánh giá HTTP/2 trên Tomcat:

1. Hiểu cơ chế và giới hạn của HTTP/2 ở tầng wire protocol.
2. Xác định HTTP/2 có thực sự chạy tới Tomcat hay chỉ tới reverse proxy.
3. Chọn tình huống phù hợp để thử: nhiều tài nguyên nhỏ, API đồng thời, mạng RTT cao, streaming, tải nặng CPU/DB.
4. Thiết kế phép đo đối chứng HTTP/1.1 và HTTP/2, tránh kết luận do cache, TLS hoặc client khác biệt.
5. Giám sát stream, connection, worker threads, flow control, lỗi và khả năng khôi phục trong production.

**Mục tiêu:** biết khi nào HTTP/2 đáng triển khai, cần kiểm chứng điều gì và khi nào điểm nghẽn nằm ngoài giao thức.

## 2. HTTP/1.1 và HTTP/2 khác nhau ở lớp truyền tải HTTP

HTTP/1.1 truyền request/response dưới dạng message text và thường cần nhiều connections để có nhiều request đang xử lý song song trên một origin. HTTP/2 sử dụng **binary framing** và nhiều **stream logic** trên cùng một connection.

~~~text
HTTP/1.1 (minh họa không dùng pipelining):
  TCP connection A -> request #1 -> response #1
  TCP connection B -> request #2 -> response #2
  TCP connection C -> request #3 -> response #3

HTTP/2:
  One TCP connection
      |
      +-- Stream 1: request #1 <-> response #1
      +-- Stream 3: request #2 <-> response #2
      +-- Stream 5: request #3 <-> response #3
~~~

Các thành phần của HTTP/2:

- **Connection:** một kết nối transport, thường là TCP được bảo vệ bằng TLS khi phục vụ browser qua `https://`.
- **Stream:** chuỗi frame hai chiều dành cho một trao đổi request/response hoặc một luồng dữ liệu theo giao thức.
- **Frame:** đơn vị giao tiếp như `HEADERS`, `DATA`, `SETTINGS`, `WINDOW_UPDATE`, `RST_STREAM`, `PING`, `GOAWAY`.
- **Multiplexing:** các frame của nhiều stream có thể xen kẽ trên một connection, không phải chờ gửi xong toàn bộ response trước mới gửi response khác.
- **Flow control:** cơ chế giới hạn lượng `DATA` được gửi khi phía nhận chưa cấp thêm cửa sổ nhận.

Về mặt ứng dụng, Servlet vẫn nhận `HttpServletRequest` và trả `HttpServletResponse`, hoặc dùng cơ chế async tương ứng. Việc client nói HTTP/2 không yêu cầu viết lại toàn bộ Servlet theo một API mới.

## 3. HTTP/2 không chỉ là “nhiều request trên một socket”

Một giao tiếp HTTP/2 có các ID stream và thứ tự frame, nên cần phân biệt **song song logic** với **song song CPU thực tế**.

~~~text
Client                          Tomcat
  |                                |
  |-- HEADERS stream 1 ----------> |
  |-- HEADERS stream 3 ----------> |
  |-- HEADERS stream 5 ----------> |
  |                                |
  | <--- DATA stream 3 ----------- |
  | <--- DATA stream 1 ----------- |
  | <--- DATA stream 5 ----------- |
  | <--- DATA stream 1 ----------- |
  |                                |
~~~

Response của stream 3 có thể hoàn tất trước stream 1 dù request 1 được gửi trước. Điều này hữu ích khi một tài nguyên chậm không cần chặn hoàn toàn tài nguyên khác ở **mức HTTP framing**.

Tuy nhiên:

- Tomcat vẫn có giới hạn worker/Executor và khả năng thực thi Servlet.
- Nếu mọi stream đồng thời cần JDBC connection, chúng vẫn tranh pool chung.
- Stream gửi qua cùng một TCP connection có thể chịu ảnh hưởng chung khi mạng mất packet.
- Một connection duy nhất không bảo đảm không bị nghẽn bởi người gửi/nhận chậm hoặc flow control.
- Response có body rất lớn vẫn có thể tiêu thụ bandwidth, socket buffers và heap.

Khi đo, cần cả **số concurrent streams** lẫn **số TCP connections**, tránh dùng số socket làm đại diện trực tiếp cho lượng request đang diễn ra.

## 4. TLS, ALPN và h2c: phải biết đã thương lượng giao thức nào

Với browser truy cập HTTPS, HTTP/2 thường được thương lượng qua **ALPN** trong TLS handshake. ALPN cho phép client và server chọn protocol như `h2` hoặc `http/1.1` nếu được hỗ trợ.

~~~text
Browser                TLS terminator
   | ClientHello + ALPN: h2, http/1.1 |
   | --------------------------------> |
   | <----- TLS negotiation selects h2 |
   |                                   |
   | ===== HTTP/2 frames over TLS ==== |
~~~

Những khái niệm cần nhớ:

- `h2`: định danh HTTP/2 qua TLS theo ALPN.
- `h2c`: HTTP/2 trên cleartext TCP, có các cơ chế thiết lập phù hợp trong một số client/server stack.
- `HTTP/1.1 Upgrade: h2c`: một cách nâng cấp từ HTTP/1.1 sang HTTP/2 cleartext khi các đầu hỗ trợ.
- **HTTP/2 over TLS** và **HTTP/2 cleartext** có mô hình bảo mật khác nhau; không đem một port h2c công khai ra Internet chỉ để thử tốc độ.

Bật class HTTP/2 protocol handler trong Tomcat **chưa đủ** nếu TLS/ALPN, client, proxy hoặc version JDK không thương lượng `h2`. Kết quả thực tế có thể vẫn là HTTP/1.1 và hoàn toàn không có tác động HTTP/2.

Trên môi trường hiện đại, khả năng ALPN thường đến từ TLS stack của JDK hoặc tích hợp native được Tomcat hỗ trợ theo phiên bản. Khi kiểm chứng, xem **giao thức đã chọn trên kết nối thực**, không dựa vào việc một dòng cấu hình xuất hiện trong `server.xml`.

## 5. Nhiều chặng proxy: HTTP/2 ở edge chưa chắc có ở Tomcat

Đây là một nguyên nhân rất phổ biến khiến kết quả thử nghiệm bị diễn giải sai:

~~~text
                  HTTP/2 (h2)           HTTP/1.1
Browser --------------------------------> Proxy --------------> Tomcat
                    TLS edge                 backend TCP
~~~

Browser được lợi từ multiplexing trên kết nối tới proxy, nhưng Tomcat có thể chỉ nhận HTTP/1.1. Đây là kiến trúc hợp lệ; proxy có thể gom hoặc tách connections, cache nội dung, điều phối request và áp giới hạn upstream.

Một topology khác:

~~~text
                  HTTP/2 (h2)        HTTP/2 (h2 over TLS)
Browser ----------------------------> Proxy --------------------> Tomcat
~~~

Hoặc:

~~~text
Browser -------------- HTTP/2 TLS --------------> Tomcat
                         trực tiếp
~~~

Cần ghi rõ cho **từng chặng**: protocol, TLS termination, ALPN, connection pooling, retries, keep-alive, timeout và giới hạn concurrency.

Nếu chỉ muốn tối ưu trình duyệt, HTTP/2 ở edge có thể đủ. Nếu muốn giảm số upstream connections hoặc thử stream multiplexing trong Tomcat, phải xác nhận proxy hỗ trợ và đã bật HTTP/2 ở backend — điều mà không phải reverse proxy nào cũng hỗ trợ trong mọi chế độ.

**Không mặc định Nginx, HAProxy, Apache HTTP Server và load balancer cloud đều dùng HTTP/2 khi nói chuyện với upstream Tomcat.**

## 6. Những lợi ích có thể quan sát được

Một số tình huống HTTP/2 có thể đem lại lợi ích:

| Tình huống | Vì sao có khả năng cải thiện |
|---|---|
| Trang có nhiều CSS/JS/image nhỏ cùng origin | Multiplexing giảm nhu cầu nhiều TCP connections và giảm chờ ở lớp HTTP |
| Mạng có RTT cao | Tận dụng kết nối đã mở, tránh chi phí thiết lập nhiều connections |
| Nhiều request API độc lập được gửi gần như đồng thời | Cho phép nhiều streams trên một connection |
| Repeated headers lớn nhưng tương tự nhau | HPACK có thể giảm số byte header truyền tải |
| Client có số connection bị giới hạn bởi tài nguyên | Một HTTP/2 connection có thể phục vụ nhiều exchange |
| Backend có hiệu năng tốt nhưng phải chịu nhiều TCP handshakes | Kết nối dùng lại có thể giảm một phần overhead |

Đây là **khả năng**, không phải mức tăng hiệu năng được cam kết. Nếu mạng rất tốt và ứng dụng chỉ có một request đang chờ, chi phí HTTP/2 framing và điều phối stream có thể không tạo lợi ích đáng kể.

Lợi ích ở browser có thể đã đến từ TLS session resumption, cache/CDN, content compression hoặc số connections thay đổi; phải tách chúng trong benchmark.

## 7. HPACK: nén header, không nén body

HTTP/2 dùng **HPACK** để biểu diễn và nén HTTP header fields. Các header giống nhau giữa nhiều request có thể sử dụng bảng động và cách mã hóa gọn hơn, giúp giảm số byte phải gửi.

Ví dụ một browser liên tục gửi:

~~~http
:method: GET
:scheme: https
:authority: shop.example.com
:path: /api/catalog
accept: application/json
user-agent: ExampleClient
cookie: session=REDACTED
~~~

Các dòng bắt đầu bằng dấu `:` là **pseudo-header fields** của HTTP/2, không phải các dòng header HTTP/1.1 thông thường. Chúng phải tuân thủ quy tắc thứ tự và encoding của HTTP/2.

HPACK có thể giúp khi request chứa nhiều header có tính lặp, nhưng:

- Nó **không nén JSON, ảnh, video hoặc HTML body**. Muốn nén response body cần cơ chế content encoding riêng như gzip/Brotli phù hợp.
- HPACK có CPU và bộ nhớ cho encode/decode, cùng giới hạn dynamic table.
- Header/cookie quá lớn vẫn có thể tạo áp lực tài nguyên và bảo mật.
- Dữ liệu bí mật trong headers cần được xử lý theo quy tắc không indexed phù hợp và đánh giá rủi ro side channel.

Đừng đo tốc độ tải ảnh rồi quy toàn bộ thay đổi cho HPACK; cần biết phần header chiếm bao nhiêu trên tổng lượng dữ liệu.

## 8. Flow control: multiplexing vẫn có giới hạn gửi dữ liệu

HTTP/2 có flow control dựa trên cửa sổ ở **stream level** và **connection level** cho `DATA` frames. Phía nhận cấp thêm window khi sẵn sàng tiêu thụ dữ liệu.

~~~text
Tomcat sends DATA frames
       |
       v
Per-stream window? ----- no --> wait for WINDOW_UPDATE
       |
      yes
       |
Connection window? ------ no --> wait for WINDOW_UPDATE
       |
      yes
       |
Transmit within window and peer capacity
~~~

Một client đọc chậm có thể làm cửa sổ stream thu hẹp. Nếu tổng connection window bị chiếm, các stream khác có thể bị ảnh hưởng trong cùng connection. Đây là lý do quan trọng để theo dõi backpressure và response streaming.

Nếu ứng dụng Java gọi API ghi đồng bộ nhiều dữ liệu mà client không đọc kịp, worker hoặc output buffer có thể chịu áp lực. Servlet non-blocking I/O có thể giúp quản lý trường hợp này, nhưng không tự làm network nhanh hơn.

Các tùy chọn window size và concurrent streams của HTTP/2 cần được kiểm tra theo phiên bản Tomcat/stack, không tăng vô hạn. Window quá lớn có thể làm bộ nhớ/buffer tăng; quá nhỏ có thể hạn chế throughput trên đường truyền bandwidth-delay product cao.

## 9. HTTP/2 không loại bỏ TCP head-of-line blocking

HTTP/2 giải quyết hạn chế chờ theo thứ tự ở **HTTP framing** của một số mô hình HTTP/1.1, nhưng nhiều streams vẫn chia sẻ một **TCP byte stream**.

~~~text
TCP packets:
  segment A -> arrives
  segment B -> LOST
  segment C -> arrives (cannot be delivered in order yet)
                 |
           wait for B retransmission
                 |
  multiple HTTP/2 streams may stall
~~~

Khi một segment TCP bị mất, TCP phải khôi phục thứ tự bytes; quá trình này có thể trì hoãn dữ liệu của nhiều HTTP/2 streams cùng lúc. Đây là **transport-level head-of-line blocking**.

Vì thế trên mạng packet loss cao, một HTTP/2 connection gộp nhiều streams đôi khi kém hơn nhiều HTTP/1.1 connections ở một số workload. Kết quả phụ thuộc congestion control, packet loss, RTT, số request và kích thước response.

HTTP/3 sử dụng QUIC để xử lý multiplexing ở transport theo cách khác, giúp giảm kiểu head-of-line blocking giữa các streams do một TCP connection duy nhất. **HTTP/3 là giao thức khác, không phải bật thêm một thuộc tính nhỏ trong Tomcat HTTP/2 Connector.**

## 10. Prioritization và server push không phải “tăng tốc mặc định”

HTTP/2 có các cơ chế liên quan tới ưu tiên streams và từng có server push, nhưng hiệu quả trong triển khai thực tế phụ thuộc client, proxy và chính sách sản phẩm.

- **Prioritization:** cách biểu đạt mức độ ưu tiên có thay đổi qua các RFC và các implementation; không giả định tất cả browser/proxy tuân theo cùng một cây ưu tiên.
- **Server push:** từng được xem là cách gửi tài nguyên sớm, nhưng nhiều browser/stack hiện đại hạn chế hoặc không hỗ trợ; push sai có thể tốn bandwidth cho dữ liệu đã có trong cache.
- **Preload, preconnect, cache-control:** vẫn có thể hữu ích ở lớp ứng dụng/frontend trong những tình huống riêng; không phụ thuộc bắt buộc vào server push.
- **Request scheduling:** cần được đo ở end-user timeline, không chỉ xem backend xử lý được bao nhiêu streams.

Đừng thiết kế một chiến lược hiệu năng phụ thuộc server push khi chưa kiểm tra **browser, CDN, proxy và Tomcat version thực đang dùng**.

## 11. Bật HTTP/2 trong Tomcat: minh họa cấu hình

Một Connector HTTPS Tomcat có thể khai báo `UpgradeProtocol` cho HTTP/2. Fragment minh họa cấu trúc:

~~~xml
<Service name="Catalina">
    <Connector port="8443"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               SSLEnabled="true">
        <UpgradeProtocol
            className="org.apache.coyote.http2.Http2Protocol" />
        <!-- SSLHostConfig/Certificate phải được cấu hình
             riêng, đúng chứng thư và TLS policy của instance. -->
    </Connector>
    <!-- Engine/Host cấu hình riêng trong server.xml. -->
</Service>
~~~

**Không copy fragment này thành server.xml hoàn chỉnh.** TLS HostConfig/Certificate, đường dẫn và quyền private key, bảo mật cổng, Service/Engine/Host, client authentication (nếu yêu cầu), timeout và giám sát đều cần cấu hình đầy đủ trước khi chạy.

Một ví dụ ý tưởng cho Connector cleartext backend:

~~~xml
<Connector port="8080"
           address="127.0.0.1"
           protocol="org.apache.coyote.http11.Http11NioProtocol">
    <UpgradeProtocol
        className="org.apache.coyote.http2.Http2Protocol" />
</Connector>
~~~

Điều này có thể cho phép cơ chế thiết lập HTTP/2 cleartext được bản Tomcat/client hỗ trợ, nhưng **không biến port 8080 thành HTTPS**. Nếu backend chạy ở host khác, bind `127.0.0.1` cũng khiến proxy từ xa không kết nối được. Chọn địa chỉ backend theo topology, bảo vệ bằng firewall/TLS tương ứng.

Với một số cấu hình, việc dùng HTTP/2 còn phụ thuộc ALPN, JDK/TLS stack và TLS protocol/cipher negotiation. Cần xác minh trong log và phép thử thực tế, không suy từ XML.

## 12. Xác minh giao thức đang được sử dụng

Ví dụ với một server HTTPS staging thuộc quyền kiểm thử:

~~~bash
curl -V
curl -v --http2 https://staging.example.com/orders/health
curl -v --http1.1 https://staging.example.com/orders/health
~~~

- `curl -V` cho biết bản curl/libcurl có hỗ trợ HTTP/2 hay không; nếu không, cờ `--http2` không đem lại phép thử hợp lệ.
- `curl -v` giúp kiểm tra TLS ALPN và phiên bản HTTP được thương lượng.
- `--http2` yêu cầu/ưu tiên HTTP/2 khi có thể, nhưng **không phải bằng chứng server đã chọn h2**; phải xem output `HTTP/2`/ALPN.
- `--http1.1` là đường đối chứng chỉ dùng HTTP/1.1.

Khi đi qua proxy, kết quả curl chỉ chứng minh **chặng client → proxy** đã nói HTTP/2. Nó không chứng minh proxy → Tomcat cũng dùng HTTP/2.

Có thể dùng `curl --http2-prior-knowledge` trong các bài thử h2c phù hợp, nhưng chỉ khi client/server thực sự hỗ trợ cơ chế prior knowledge và chạy trong mạng test. Không coi h2c là một giao thức public thay thế TLS.

Với Java client hoặc browser, DevTools Network panel có thể hiển thị cột protocol (h2/http1.1), song cần quan sát đúng request và tránh bị cache/service worker làm sai phép đo.

## 13. Xác minh giao thức ở ngay Servlet và Tomcat

Khi có proxy, một bằng chứng thực dụng là ghi nhận protocol mà Tomcat thực sự nhìn thấy. Trong một Servlet test nội bộ:

~~~java
package com.example.ops;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/protocol")
public class ProtocolServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(request.getProtocol());
    }
}
~~~

`getProtocol()` phản ánh protocol mà request được Tomcat tiếp nhận, không nhất thiết là protocol browser đã dùng trước proxy. Trong triển khai phù hợp, có thể thấy giá trị như `HTTP/2.0` hoặc `HTTP/1.1`.

**Bảo mật:** Endpoint này chỉ dành cho lab/diagnostics nội bộ, không nhất thiết cần công khai version/protocol của backend cho mọi client. Một cách khác là cấu hình access log chỉ ghi protocol bằng token tương ứng được phiên bản Tomcat hỗ trợ, sau đó phân tích thống kê tổng hợp.

Không tự thêm một header response như `X-Backend-Protocol` vào toàn bộ public API nếu chính sách hạn chế lộ thông tin hạ tầng. Với môi trường production, có thể dùng metric gắn label protocol đã được chuẩn hóa hoặc log bảo vệ.

## 14. Bảng giả thuyết theo tình huống

Không chỉ hỏi “HTTP/2 nhanh hơn bao nhiêu phần trăm?”. Hãy phát biểu giả thuyết có thể kiểm chứng:

| Tình huống | Giả thuyết | Chỉ số quyết định |
|---|---|---|
| Trang có 40 file nhỏ cùng origin | HTTP/2 giảm connect overhead/chờ resources | Page load p75/p95, waterfalls, TLS connects |
| API gồm 8 GET độc lập song song | HTTP/2 giữ throughput với ít sockets hơn | Batch completion p95, connections, CPU |
| Một POST JSON 2 KB + SQL 2 giây | Giao thức ít ảnh hưởng | End-to-end p95, DB query time |
| Stream response 100 MB | Flow control, packet loss và bandwidth quyết định nhiều | Transfer time, memory, backpressure |
| Mobile RTT 150 ms và packet loss 1% | HTTP/2 có thể lợi hoặc hại tùy multiplex/HOL | p95/p99, retransmits, success rate |
| Proxy edge nói h2, Tomcat nói h1 | Cải thiện browser chưa chắc đổi server threads | Edge waterfall và Tomcat metrics riêng |
| 10.000 WebSocket connections | WebSocket không tự nhanh hơn vì bật h2 | Handshake support, FD/memory, reconnect |
| Database pool tối đa 30 connections | Concurrent HTTP streams không làm DB pool tự tăng | Pool wait, SQL latency, error rate |

Một giả thuyết tốt có **đại lượng đầu ra**, **điều kiện tải**, **tầng đo** và **tiêu chuẩn chấp nhận**. Nếu CPU tăng 20% mà p95 chỉ giảm 1% trong phạm vi nhiễu, có thể HTTP/2 không đem lại hiệu quả kinh tế cho workload đó.

## 15. Thiết kế benchmark công bằng: apples to apples

So sánh HTTP/1.1 và HTTP/2 dễ bị sai nếu thay nhiều thứ cùng lúc. Cần giữ ổn định:

1. **Artifact:** cùng WAR, cùng code và dependency version.
2. **Tomcat/JDK:** cùng binary, JVM flags và giới hạn resource.
3. **Topology:** cùng proxy/LB, cùng vùng mạng, TLS termination và backend pool.
4. **Payload:** cùng URL, status, body bytes, compression và header/cookie profile.
5. **Caching:** cùng warm/cold cache, CDN, browser cache, JVM/JIT và DB buffer state.
6. **Concurrency và offered load:** định nghĩa rõ clients/connections/streams, không chỉ cùng một con số `-c`.
7. **Network:** RTT, bandwidth, packet loss hoặc giữ chúng tương đương.
8. **Measurement window:** có warm-up, steady-state và cooldown; không so sánh một lần request duy nhất.
9. **Observation:** thu RPS, p50/p95/p99, errors, CPU, GC, connections, workers, queue và DB waits.
10. **Statistical confidence:** chạy nhiều lượt theo thứ tự luân phiên, ghi biến động và khoảng tin cậy khi có thể.

Điểm khó nhất là **concurrency parity**. Một client `-c 50` với HTTP/1.1 có thể tạo 50 sockets, còn HTTP/2 có 50 connections × nhiều streams. Đó không phải cùng số request đang bay. Phải điều chỉnh client để cố định **target in-flight requests hoặc arrival rate**, rồi mới so sánh resource cost.

Không trộn “HTTP/2 có thể đẩy 1000 request/s” với “HTTP/1.1 chỉ được thử 100 request/s”. Đó là so sánh tải khác nhau, không phải hiệu quả protocol.

## 16. Warm-up, measurement và thời gian quan sát

Tomcat/JVM có JIT compilation, class loading, connection pool initialization và nhiều lớp cache. Vì vậy, một phép thử lạnh có thể đo startup nhiều hơn protocol.

~~~text
Deploy and verify
      |
Warm-up:
  JIT, classloading, TLS session cache,
  JDBC pool, app and DB caches
      |
Steady-state measurement:
  throughput, p95/p99, errors, resource use
      |
Cool-down:
  inspect logs, GC, connections, leaks
      |
Repeat with the other protocol
~~~

Với benchmark A/B, nên luân phiên thứ tự nhiều lần (ví dụ h1 → h2 → h2 → h1) để giảm tác động của drift theo thời gian. Trên môi trường nhiều tenant, ghi lại CPU contention, deployment, maintenance và database load ngoại lai.

Có thể đo riêng **cold-start experience** (first connection/first page load), nhưng không gộp kết quả với steady-state benchmark. Cold TLS handshake, HTTP connection reuse và cache ảnh hưởng mạnh đến first request latency.

Nếu chỉ báo một giá trị trung bình của một lần test kéo dài 10 giây, chưa đủ cơ sở kết luận thay đổi protocol cho production.

## 17. Dùng h2load cho bài test đồng thời

Một công cụ thuộc hệ sinh thái nghttp2 là `h2load`, có thể tạo tải HTTP/2 với số lượng connection và concurrent streams xác định. Ví dụ trên **staging thuộc quyền quản trị**, với ngân sách tải đã được phê duyệt:

~~~bash
h2load -n 2000 -c 20 -m 10 \
  https://staging.example.com/orders/catalog
~~~

Trong các phiên bản h2load hỗ trợ những cờ này:

- `-n 2000`: tổng request mục tiêu cho bài thử.
- `-c 20`: số connection đồng thời mục tiêu.
- `-m 10`: số stream/request đồng thời tối đa trên mỗi HTTP/2 connection theo cấu hình client.

Số request đồng thời lý thuyết có thể tới 20 × 10 = 200, nhưng thực tế còn phụ thuộc negotiated stream limits, response duration, client scheduling và version công cụ.

Để đối chứng HTTP/1.1, dùng chức năng/cờ phù hợp của chính version h2load đang cài hoặc một client khác hỗ trợ rõ ràng HTTP/1.1; **không tự giả định cùng -c/-m tạo ra concurrency ngang nhau giữa hai protocol**.

Không dùng phép thử này trực tiếp trên production khi chưa có authorization, rate limit, monitoring và điều kiện dừng. Không “benchmark” bằng endpoint tạo đơn hàng hoặc gửi email thật vì test có thể phát sinh side effects.

## 18. Kiểm soát kiểu tải: closed-loop và open-loop

Hai cách điều khiển tải có thể dẫn đến kết luận khác nhau:

**Closed-loop:** client duy trì một lượng concurrency cố định. Khi server chậm, mỗi virtual user đợi lâu trước request tiếp, nên arrival rate tự giảm. Cách này có thể làm hệ thống trông ít lỗi hơn khi overload.

**Open-loop:** client gửi request theo lịch arrival rate được định sẵn, độc lập hơn với response time. Nếu server chậm, queue có thể tăng, giúp quan sát tail latency và overload sát thực tế của một số luồng traffic.

~~~text
Closed-loop:
  send -> wait -> receive -> send next

Open-loop:
  send at t0
  send at t1
  send at t2
  even when earlier requests still running
~~~

Không nhất thiết cách nào luôn tốt hơn. Cần biết user traffic thật thuộc mô hình nào, xác định tổng lượng công việc đang bay, timeout, retry và các giới hạn an toàn.

Một benchmark “HTTP/2 nhanh hơn 50%” có thể chỉ vì load generator HTTP/2 tạo nhiều concurrency hơn. Thường nên chạy cả **fixed arrival rate** và **fixed concurrency**, rồi phân tích điểm bão hòa.

## 19. Chọn metric đúng ranh giới hệ thống

| Nhóm metric | Ví dụ | Đọc được điều gì? |
|---|---|---|
| Client/browser | LCP, p75/p95 navigation timings, waterfalls | Người dùng cảm nhận thay đổi không |
| Load generator | Achieved RPS, latency histogram, timeout/connection errors | Server đáp ứng tải đề ra không |
| Reverse proxy | Downstream/upstream connections, queue, 5xx, retries | Lợi ích h2 ở edge hay backend |
| Tomcat Connector | requestCount, errorCount, processingTime, threads | HTTP workload đến Tomcat |
| HTTP/2 protocol | Active streams, limits, resets/GOAWAY nếu instrumented | Multiplex/concurrency/flow-control |
| JVM/OS | CPU, heap, GC, native memory, FD, TCP retransmits | Overhead tài nguyên và chất lượng mạng |
| Application | DB pool wait, SQL latency, downstream time | Điểm nghẽn không thuộc protocol |

**Chú ý:** không phải Tomcat version nào cũng expose trực tiếp mọi chỉ số HTTP/2 stream/flow control qua JMX. Nếu metric không có, đừng đoán một tên MBean; dùng access logs, tracing, proxy metrics và instrumentation đã xác thực.

Với mỗi histogram cần biết percentile được đo ở **client, proxy hay Servlet**. P95 của Servlet không bao gồm mọi thời gian thiết lập TCP/TLS hay queue bên ngoài container.

## 20. Concurrency trong HTTP/2 và giới hạn Tomcat

Một HTTP/2 connection có thể chứa nhiều streams, nhưng Tomcat vẫn phải quản lý số stream được phép và mức xử lý đồng thời. Một số phiên bản HTTP/2 protocol handler có các thuộc tính như `maxConcurrentStreams` và `maxConcurrentStreamExecution` với ý nghĩa khác nhau.

Về mặt nguyên lý:

- **Concurrent streams allowed:** số stream đồng thời peer được phép mở trên một connection.
- **Concurrent stream execution:** mức tác vụ stream được Tomcat cho phép thực thi đồng thời theo mô hình handler.
- **Executor capacity:** số worker threads hoặc concurrency thực tế sẵn có của Tomcat/Service.
- **JDBC/outbound pool:** số thao tác downstream có thể thực hiện song song.

Các giới hạn này **không phải cùng một số**:

~~~text
HTTP/2 connection: 100 streams offered
                  |
       Tomcat stream admission
                  |
        Stream execution limit
                  |
          Shared Executor
                  |
        JDBC pool / remote API
~~~

Nếu 100 streams cùng cần database nhưng JDBC pool chỉ có 20 connections, worker/pending requests có thể bị nghẽn ở pool. Tăng concurrent streams có thể tăng queue và p99 mà không cải thiện RPS.

Không copy một `maxConcurrentStreams` quá cao từ benchmark khác rồi coi đó là tuning tối ưu. Kiểm tra tên thuộc tính, default và semantics đúng **version Tomcat đang dùng**, cùng giới hạn phía client và proxy.

## 21. Worker threads và stream multiplexing không tỷ lệ 1:1

Trong Tomcat NIO, socket idle không cần chiếm worker thread liên tục; đồng thời một HTTP/2 connection có thể phát sinh nhiều tasks xử lý stream. Vì vậy:

- Một connection không đồng nghĩa một worker.
- Một HTTP/2 connection có thể chứa nhiều HTTP requests đồng thời.
- Worker bận có thể đang chờ database, không phải xử lý binary frames.
- Servlet async có thể giữ request mở trong khi không chiếm thread liên tục.
- Executor chung có thể phục vụ HTTP/1.1 và HTTP/2 traffic trên nhiều Connector.

Với dashboard, đừng dùng công thức `open_connections / maxThreads` làm utilization. Hãy đo đúng **busy threads/effective max**, **active streams khi có**, **in-flight requests**, **RPS**, **queue và latency**.

Nếu thử HTTP/2 làm socket count giảm nhưng busy workers tăng, có thể multiplexing đã đưa nhiều requests đồng thời vào backend hơn. Đây có thể là lợi ích throughput khi downstream còn headroom, hoặc là nguyên nhân overload khi dependency đã gần giới hạn.

## 22. Slow client, flow control và bộ nhớ

Một client nhận dữ liệu chậm có thể làm Tomcat hoặc proxy phải giữ dữ liệu trong output buffers. Với HTTP/2, các stream và connection windows ảnh hưởng tới việc gửi `DATA`.

Rủi ro:

- Nhiều response lớn cùng stream có thể chiếm buffer.
- Một client slow-read có thể giữ connection/stream resources lâu hơn.
- Window quá lớn tạo thêm memory exposure; window quá nhỏ có thể hạn chế throughput trên mạng xa.
- Một connection bị kẹt có thể làm nhiều streams trên cùng connection cùng chậm.
- Ghi response đồng bộ không có giới hạn có thể khiến worker chờ lâu.

Để giảm rủi ro:

1. Giới hạn kích thước request/response khi hợp đồng cho phép.
2. Dùng timeout và backpressure phù hợp.
3. Với streaming, cân nhắc Servlet async/non-blocking và queue hữu hạn.
4. Đo outbound buffer/native memory, GC, socket write delay và client receive time.
5. Test trên mạng có bandwidth thấp và client cố tình đọc chậm trong môi trường an toàn.

Không tăng window settings chỉ vì một benchmark bandwidth thấp; cần kiểm tra packet loss, TCP congestion và memory footprint trước.

## 23. Đường truyền RTT cao và mất gói tin

Một bộ thử nghiệm có thể giữ payload và concurrency cố định, thay đổi điều kiện mạng một cách có kiểm soát:

| Điều kiện | Câu hỏi |
|---|---|
| RTT thấp, loss gần 0 | HTTP/2 framing overhead có đáng kể? |
| RTT 100–200 ms, loss gần 0 | Multiplexing giúp bao nhiêu với nhiều request nhỏ? |
| RTT cao, loss 0,5–1% | Shared TCP stream có bị stalls ảnh hưởng p99? |
| Bandwidth thấp | Header compression hay response body quyết định? |
| Mobile jitter | Reconnect và timeout xảy ra thế nào? |

Con số RTT/loss chỉ là ví dụ để xây môi trường mô phỏng, không phải SLA tiêu chuẩn. Chỉ áp dụng traffic shaping trên mạng **lab đã được phép**; không thay qdisc của shared production node để thử.

Với mạng loss cao, một HTTP/2 TCP connection bị mất segment có thể trì hoãn dữ liệu của nhiều streams; đôi khi HTTP/1.1 với nhiều connections lại có kết quả tốt hơn. Cần kiểm tra retransmission counters, stream latency, CPU và tỷ lệ errors, không chỉ throughput trung bình.

## 24. TLS và connection reuse phải được so sánh công bằng

HTTP/2 thường được dùng qua HTTPS, nhưng nếu test HTTP/1.1 không dùng TLS còn HTTP/2 dùng TLS, chênh lệch latency/CPU có thể do mã hóa chứ không do HTTP/2.

Điều cần cố định:

- Cùng TLS version, certificate, cipher policy và endpoint.
- Cùng điều kiện session resumption và warm/cold handshake.
- Cùng số lượt request và kích thước payload.
- Cùng điểm TLS termination: edge proxy hay Tomcat.
- Cùng CPU resource budget và network path.

So sánh hai chế độ **h1 over TLS** và **h2 over TLS** ở cùng endpoint có thể giúp cô lập ảnh hưởng protocol tốt hơn. Tuy vậy, số connections giữa hai trường hợp có thể khác theo thiết kế; nên đo cả bytes/handshakes/CPU, không cố ép chúng bằng nhau nếu mục tiêu nghiên cứu chính là chi phí kết nối.

HTTP/2 không thay thế TLS hardening. Nếu backend h2c cleartext được sử dụng, cần phân đoạn mạng và đánh giá ranh giới tin cậy riêng; giảm vài ms không phải lý do để làm yếu chính sách mã hóa.

## 25. Caching, CDN và payload có thể lấn át lợi ích protocol

Một browser có cache hoặc CDN có thể không gửi request đến Tomcat. Trong trường hợp đó, bật HTTP/2 trên Connector backend có thể không tác động tới các tài nguyên đã được phục vụ tại edge.

Tương tự:

- Response 2 MB có thể bị chi phối bởi bandwidth và compression.
- Một API gọi 10 truy vấn DB có thể bị chi phối bởi SQL/query plan.
- Một trang tải JavaScript quá nhiều có thể bị chi phối bởi main-thread execution.
- Một response tĩnh nhỏ có thể được giải quyết phần lớn bởi cache-control/preload.
- Nhiều user nối từ cùng vùng địa lý có thể bị chi phối bởi khoảng cách tới CDN hơn là protocol backend.

Benchmark nên ghi cache hit ratio, payload size, content encoding, bytes transferred và ứng dụng có thực sự nhận request. Nếu một thay đổi làm CDN hit ratio tăng, đừng quy thành hiệu quả HTTP/2 Connector.

Một tối ưu đúng ưu tiên **điểm nghẽn đang chiếm tỷ lệ thời gian lớn nhất**, không tối ưu protocol vì tên công nghệ nghe hiện đại.

## 26. Kiểm tra bằng Java HttpClient

Trên Java 11+ có API `java.net.http.HttpClient` hỗ trợ yêu cầu HTTP/2. Một phép thử nội bộ có thể in protocol được sử dụng trên **chặng từ Java client tới endpoint nó kết nối**:

~~~java
package com.example.lab;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ProtocolProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(3))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://staging.example.com/orders/health"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("status=" + response.statusCode());
        System.out.println("protocol=" + response.version());
    }
}
~~~

Lưu ý:

- `HttpClient.Version.HTTP_2` là **preference**; client có thể fallback về HTTP/1.1 khi điều kiện kết nối cho phép.
- Cần xem `response.version()` để xác nhận giao thức thật.
- Nếu URL đi qua reverse proxy, kết quả là giao thức client–proxy.
- Cấu hình default truststore vẫn phải xác minh chứng thư TLS; **không bỏ certificate verification** để làm test dễ hơn.
- Timeout, exception type và HTTP status cần được ghi lại, không coi response 200 đồng nghĩa HTTP/2.

Một request duy nhất không chứng minh lợi ích multiplexing. Muốn benchmark phải dùng client có khả năng tạo nhiều requests đồng thời trên cùng HTTP/2 connection và thu thập measurement được định nghĩa rõ.

## 27. Phép thử browser phải đo trải nghiệm thực

Ứng dụng web thường có mục tiêu khác benchmark API đơn lẻ. Nên xác định:

- **Page navigation:** FCP, LCP, INP và p75/p95 theo chính sách đo của tổ chức khi phù hợp.
- **Resource waterfall:** số tài nguyên, độ lớn, cache hit, protocol và thứ tự tải.
- **Connection setup:** DNS, TCP, TLS, reuse và ALPN negotiation.
- **JavaScript execution:** thời gian parse/execute và long tasks ở main thread.
- **API UX:** khoảng thời gian người dùng nhận được thông tin hữu ích, không chỉ TTFB của một request.
- **Thiết bị/mạng:** laptop mạnh vs smartphone yếu, Wi-Fi tốt vs mobile RTT cao.

Một trang có HTTP/2 load nhanh hơn ở tầng network nhưng JavaScript main thread vẫn tốn 5 giây sẽ chưa cải thiện rõ cảm nhận của người dùng. Cũng có thể page nhanh hơn do minify/code splitting hoặc cache trong lần thử thứ hai.

Không đo browser với DevTools cache nóng ở chế độ h2 rồi so với h1 cold cache. Dùng kịch bản tái lập được, cùng cookie/auth và trạng thái cache, ghi rõ nếu test cold navigation và warm navigation.

## 28. HTTP/2 stream reset, lỗi và ý nghĩa với ứng dụng

Một stream có thể được đóng bằng `RST_STREAM` trong khi các stream khác trên connection vẫn tiếp tục; một lỗi ở mức connection có thể ảnh hưởng tất cả streams đang tồn tại.

Các tín hiệu cần phân biệt:

| Sự kiện | Phạm vi chính | Tác động có thể xảy ra |
|---|---|---|
| `RST_STREAM` | Một stream cụ thể | Request/response đó không hoàn tất |
| `GOAWAY` | Connection và việc tạo stream mới | Ngừng cấp streams mới trên connection đang được drain |
| TCP reset / TLS connection failure | Toàn connection | Các streams liên quan có thể cùng lỗi |
| `SETTINGS` concurrency limit | Connection/peer | Số streams đồng thời được phép thay đổi |
| Flow-control blocking | Stream và/hoặc connection | Truyền DATA bị chờ |
| `PING` timeout/idle behavior | Connection | Có thể phát hiện vấn đề liên lạc giữa peers |

Các HTTP/2 error codes như `REFUSED_STREAM`, `CANCEL`, `PROTOCOL_ERROR` hoặc `ENHANCE_YOUR_CALM` có semantics riêng. Không gom mọi lỗi thành “Servlet đã trả HTTP 500”; một stream có thể bị reset trước khi HTTP response hoàn chỉnh được gửi.

Nếu chỉ nhìn Tomcat requestCount/errorCount, có thể bỏ sót lỗi xảy ra tại proxy, TLS hoặc framing. Khi có lỗi hàng loạt, cần kết hợp client logs, proxy HTTP/2 metrics, Tomcat Catalina logs và network counters.

Không bật log chi tiết frame payload trên production vô thời hạn: header, cookie và body có thể chứa dữ liệu nhạy cảm.

## 29. GOAWAY và graceful drain khi redeploy

HTTP/2 định nghĩa `GOAWAY` để peer báo rằng connection sắp ngừng nhận stream mới. Nó giúp quá trình đóng/dịch chuyển traffic có trật tự hơn, nhưng **không biến request đang chạy thành dữ liệu bất biến hoặc tự động chuyển nó sang node khác**.

~~~text
Client                   Proxy/Tomcat
  |                           |
  |-- stream 1 --------------> |
  |-- stream 3 --------------> |
  | <--- GOAWAY ------------- |
  |     no new streams here    |
  |                           |
  |-- use new connection ----> |  (backend khác nếu cần)
  |                           |
  |  in-flight streams drain   |
  |                           |
  |       connection closes    |
~~~

`GOAWAY` mang thông tin về stream ID cao nhất mà sender có thể đã xử lý. Điều đó giúp xác định một số streams chắc chắn chưa được xử lý, nhưng **không chứng minh mọi request đang bay đã hoàn tất hoặc an toàn để lặp lại**.

Trong rolling deployment:

1. Đưa backend về trạng thái draining theo orchestrator/LB.
2. Ngừng cấp traffic/streams mới ở routing layer.
3. Cho in-flight requests hoàn tất trong deadline.
4. Đóng HTTP/2 connections theo khả năng của proxy/container đang dùng.
5. Thử client reconnect và retry theo hợp đồng idempotency.
6. Chỉ ngừng Tomcat sau khi quá trình drain đã đạt ngưỡng hoặc hết ngân sách hữu hạn.

Không mặc định chỉnh `connectionTimeout` sẽ tự tạo graceful GOAWAY cho mọi client. Phải kiểm tra hành vi shutdown của đúng Tomcat và proxy implementation.

## 30. Retry: stream thất bại không có nghĩa request chưa thực hiện

Ví dụ một client gửi:

~~~http
POST /orders HTTP/2
content-type: application/json

{"productId":"p42","quantity":1}
~~~

Giả sử connection bị reset trước khi client nhận response. Server có thể đã tạo đơn hàng và commit DB, cũng có thể chưa. **Client không thể suy ra kết quả nghiệp vụ chỉ từ việc transport bị đóng**.

Để retry an toàn:

- GET và các thao tác được thiết kế idempotent có thể retry theo policy và timeout phù hợp.
- POST có side effect cần idempotency key, transaction/unique constraint hoặc cơ chế tra trạng thái nghiệp vụ trước khi lặp.
- Đọc chính sách retry của load balancer/proxy, vì proxy có thể retry độc lập với SDK.
- Không retry vô hạn; dùng backoff, jitter và request deadline.
- Theo dõi duplicate events/transactions và timeout upstream.

HTTP/2 multiplexing có thể khiến nhiều streams cùng bị ảnh hưởng khi một TCP connection chết. Nếu client đồng loạt retry mọi stream ngay lập tức, có thể tạo retry storm khiến backend mới bão hòa.

Một thay đổi protocol chỉ được đánh giá thành công nếu tính đúng đắn nghiệp vụ sau lỗi vẫn được giữ, không chỉ p95 tốt hơn trong benchmark bình thường.

## 31. Upload/download lớn là workload khác request nhỏ

Một ứng dụng upload file 500 MB hoặc download report lớn có hành vi khác hẳn API JSON 2 KB. Với HTTP/2:

- DATA frames chịu flow control và congestion control của TCP.
- Nhiều streams lớn có thể tranh bandwidth của cùng connection.
- Server/client slow-reader tạo backpressure và giữ tài nguyên.
- Proxy có thể buffer request/response body hoặc áp timeout riêng.
- Một stream bị reset không đồng nghĩa mọi dữ liệu đã commit ở ứng dụng đều rollback.

Cần đo:

| Đại lượng | Vì sao |
|---|---|
| Goodput thực (bytes/s tới client) | Đánh giá truyền dữ liệu hữu ích |
| p95/p99 thời gian hoàn tất toàn bộ file | TTFB không đủ |
| Memory/native buffers/GC | Nhiều streams có thể tăng buffer |
| Timeout và stream resets | Xem reliability dưới tải |
| Packet loss/retransmission | Phân biệt mạng và ứng dụng |
| Servlet/file I/O/DB processing time | Xác định bottleneck ngoài HTTP |

Nếu yêu cầu resumable upload/download, thiết kế ở tầng ứng dụng hoặc giao thức upload; HTTP/2 tự nó không bảo đảm resume ở đúng offset sau khi kết nối chết.

## 32. WebSocket, SSE, long polling và gRPC: đừng suy diễn

Một số workload real-time có yêu cầu riêng:

- **SSE:** streaming trên HTTP response; có thể vận hành qua HTTP/2 khi client/proxy/server hỗ trợ, nhưng cần kiểm tra buffering, flow control, timeout và reconnect.
- **Long polling:** nhiều request chờ lâu, multiplexing có thể thay đổi connection usage; backend worker/async processing vẫn quan trọng.
- **WebSocket:** handshake HTTP/1.1 Upgrade phổ biến; HTTP/2 có cơ chế extended CONNECT trong một số stack, nhưng không mặc định mọi Tomcat/proxy/browser hỗ trợ cùng cách. Bật h2 trên Connector không tự chuyển mọi WebSocket thành streams h2.
- **gRPC:** thường sử dụng HTTP/2 và quy định framing/metadata riêng. **Bật HTTP/2 trong Tomcat không tự biến một Servlet REST thông thường thành gRPC service**, cũng không bảo đảm proxy HTTP/2 end-to-end phù hợp cho gRPC.

Với từng kiểu, cần kiểm thử thật trên toàn bộ đường browser/client → proxy → Tomcat: protocol, session/identity, streaming semantics, cancellation, timeout, backpressure và đóng kết nối khi rollout.

Nếu HTTP/2 gây khó cho một loại client legacy, có thể cần duy trì hỗ trợ HTTP/1.1 song song theo policy, thay vì chặn toàn bộ client không có ALPN h2.

## 33. Security: HTTP/2 có bề mặt tấn công cần giới hạn

HTTP/2 không phải chỉ là một tùy chọn hiệu năng. Nó có các cơ chế multiplexed streams, header compression và frame handling đòi hỏi kiểm soát tài nguyên.

Những rủi ro cần xem xét:

1. **Quá nhiều concurrent streams:** mỗi stream có thể giữ state, buffer hoặc kích hoạt xử lý application.
2. **Header quá lớn hoặc quá nhiều:** tốn CPU/heap khi decode HPACK và quản lý request.
3. **Nhiều reset/cancel:** patterns bất thường có thể tiêu thụ công xử lý dù request không hoàn tất.
4. **Slow-reader/flow control abuse:** client giữ streams và buffers lâu.
5. **Downgrade h2 → h1 tại proxy:** parser/header normalization khác nhau có thể mở ra lỗi mơ hồ khi forward requests.
6. **Backend h2c không được bảo vệ:** client bỏ qua TLS/WAF ở edge nếu gọi trực tiếp port nội bộ bị mở.
7. **Header nhạy cảm:** cookie/token trong telemetry hoặc compression context có thể gây rò rỉ nếu debug sai.

Cách phòng vệ:

- Cập nhật Tomcat, JDK, proxy và HTTP/2 libraries theo security advisory phù hợp.
- Đặt giới hạn streams/headers/requests/buffers và timeouts có cơ sở.
- Giới hạn mạng backend, TLS, authentication và rate limits.
- Quan sát stream resets, connection errors và CPU không tương xứng RPS.
- Kiểm tra rõ hành vi proxy khi chuyển HTTP/2 sang HTTP/1.1, tránh header ambiguities và request smuggling.
- Không tăng các giới hạn resource vô hạn để làm benchmark thành công.

Không mặc định một request bị RST_STREAM nghĩa là tấn công. Client thật cũng có thể cancel khi chuyển trang, timeout hoặc ngắt mạng; cần phân tích tỷ lệ và mẫu hành vi.

## 34. Tối ưu backend trước khi quy lỗi cho HTTP/2

Một ví dụ: sau khi bật HTTP/2, client có thể gửi 20 API requests trên một connection trong thời gian ngắn, trong khi trước đây browser có số connections giới hạn hơn. Nếu mỗi request làm một truy vấn DB chậm, bộ hồ sơ sẽ cho thấy busy threads, JDBC waiters và p99 tăng.

Vấn đề ở đây có thể là **concurrency được giải phóng ở tầng transport đã làm lộ giới hạn downstream**.

Các hướng xử lý thực tế:

- Giảm số API calls không cần thiết, batch/coalesce khi hợp đồng cho phép.
- Dùng cache đúng chỗ và cải thiện SQL/index/query plan.
- Có concurrency limits và bounded queues ở application/dependency.
- Chọn pool sizing theo tổng replicas và database connection capacity.
- Dùng timeout, circuit breaker và retry budgets để tránh cascading failure.
- Với response streaming lớn, đo backpressure và memory trước khi tăng window.
- Nếu CPU cao vì protocol/crypto, kiểm tra JDK/TLS và TLS termination tại proxy.

Không chọn h1 hay h2 chỉ theo đường CPU tổng: phải đối chiếu cùng throughput, latency, errors và resource cost tính theo một request thành công.

## 35. Kịch bản thực hành đầy đủ: HTTP/1.1 so với HTTP/2

**Mục tiêu:** xác định tình huống HTTP/2 có lợi/hại trong một môi trường Tomcat staging mà người thực hành có quyền quản trị.

### Bước 1 — Khóa cấu hình nền

Ghi lại:

~~~text
Tomcat version:
JDK version:
App WAR digest:
Connector/Executor:
TLS termination:
Proxy version:
Backend protocol:
CPU/memory/container limits:
JDBC pool max/active:
Cache state:
Network RTT/loss profile:
~~~

Không chứa secret/cookie trong bản ghi phép đo.

### Bước 2 — Xác minh h1 và h2 thực tế

~~~bash
curl -V
curl -v --http1.1 https://staging.example.com/orders/catalog
curl -v --http2   https://staging.example.com/orders/catalog
~~~

Ghi kết quả ALPN, response protocol, status và bytes. Đồng thời xác minh ở Tomcat (Servlet `getProtocol()` hoặc access log bảo vệ) xem backend đang là h1 hay h2.

### Bước 3 — Chạy bốn workload

| Workload | Tải | Giả thuyết |
|---|---|---|
| W1 | 20 tài nguyên nhỏ cùng origin | h2 cải thiện batch completion trên RTT cao |
| W2 | Một API GET có DB chậm | Lợi ích protocol nhỏ |
| W3 | 8–20 API GET độc lập song song | h2 giảm sockets; xem worker/DB capacity |
| W4 | Một stream/download lớn cạnh API nhỏ | Kiểm tra flow control, fairness và p99 |

Dùng số request và arrival rate có kiểm soát, tăng tải theo từng nấc; không thử các endpoint gây thanh toán hoặc ghi dữ liệu thật.

### Bước 4 — Đo và đối chứng

| Trường đo | HTTP/1.1 | HTTP/2 | Ghi chú |
|---|---|---|---|
| Negotiated protocol | Xác minh | Xác minh | Đúng chặng |
| Offered/achieved RPS | Đo | Đo | So cùng target load |
| p50/p95/p99 client latency | Đo | Đo | Phân phối latency |
| Error/timeout/stream reset rate | Đo | Đo | Reliability |
| TCP/TLS connections | Đo | Đo | Resource cost |
| CPU/GC/heap/FD | Đo | Đo | Tomcat và proxy |
| Busy threads/Executor queue | Đo | Đo | Cùng pool |
| JDBC/remote dependency wait | Đo | Đo | Điểm nghẽn ngoài protocol |
| Total bytes transferred | Đo | Đo | HPACK/body compression |
| Network retransmits | Đo | Đo | TCP HoL |

### Bước 5 — Kết luận theo workload

Nếu W1 tốt hơn nhưng W2 không đổi, đó là một kết luận có giá trị: **HTTP/2 giúp một mô hình nhiều request nhỏ, không tối ưu được truy vấn DB**. Nếu W4 p99 xấu hơn trên mạng packet loss, cần điều tra TCP retransmission/flow control/stream fairness thay vì khẳng định h2 luôn nhanh hơn.

Lưu script/cấu hình benchmark trong quy trình kiểm thử của nhóm theo policy, nhưng bài STEP 4 này không yêu cầu tạo file phụ hay chạy tải thực tế.

## 36. Đặt tiêu chuẩn chấp nhận theo SLO và chi phí

Một thay đổi HTTP/2 đáng được chấp nhận khi lợi ích có ý nghĩa và không làm giảm độ tin cậy.

Ví dụ tiêu chí do **một đội giả định** đặt ra:

- p95 batch completion của workload mục tiêu giảm đáng kể so với biến động tự nhiên của benchmark.
- p99 latency không tăng quá ngân sách đã đặt.
- Tỷ lệ timeout/reset không tăng.
- CPU và native memory tính trên mỗi request thành công không tăng ngoài ngân sách.
- Proxy 5xx, Tomcat errors và dependency saturation không tăng.
- Client quan trọng vẫn kết nối được hoặc có fallback HTTP/1.1 hợp lệ.
- Rolling restart, GOAWAY và retry của client hoạt động đúng với yêu cầu nghiệp vụ.

Không có ngưỡng “HTTP/2 phải nhanh hơn ít nhất 10%” áp dụng cho mọi tổ chức. Cần lấy user-facing SLO, cost per request, network profile và workload mix thực làm chuẩn.

Một phép đo nhỏ hơn độ biến thiên giữa các lần chạy không đủ để tuyên bố cải thiện. Nếu không thấy lợi ích rõ, vẫn có thể giữ HTTP/2 vì interoperability/architecture, nhưng phải nói đúng **lý do** và chi phí.

## 37. Triển khai production theo canary và kiểm chứng

Quy trình đề xuất:

1. **Kiểm kê:** Tomcat/Java/proxy versions, TLS/ALPN support, các client quan trọng, SLO và network topology.
2. **Staging:** thử h1/h2 trên cùng WAR/config với các workload thực, gồm streaming và lỗi mạng.
3. **Bảo mật:** giới hạn streams/headers/buffers, cập nhật patches, rà soát h2↔h1 proxy forwarding và backend exposure.
4. **Canary:** bật h2 trên một phần traffic hoặc một pool riêng theo khả năng gateway.
5. **Quan sát:** so p95/p99, RPS, CPU/GC, FD, stream resets, GOAWAY và backend JDBC waits.
6. **Xác thực giao thức:** xác nhận client/edge/backend thực sự dùng protocol đã định; phân biệt h2 tại edge với h2 tại Tomcat.
7. **Failover test:** thử rolling restart và tình huống client/proxy reconnect, đặc biệt POST có side effects.
8. **Mở rộng:** tăng traffic theo từng nấc, theo dõi từng client version/network class.
9. **Rollback:** có cách trả lại h1 hoặc bỏ `UpgradeProtocol` tại đúng tầng mà không làm mất TLS/ứng dụng khác.
10. **Hậu kiểm:** xác định lợi ích theo workload, cập nhật baseline và capacity plan.

Không thay đồng thời Tomcat major version, JDK, TLS certificate, proxy và HTTP/2 nếu có thể tách. Nếu nhiều yếu tố đổi một lúc, khi p99 tăng rất khó biết nguyên nhân.

## 38. Bảng xử lý sự cố HTTP/2

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Curl `--http2` nhưng trả HTTP/1.1 | ALPN/client/proxy/server không thương lượng h2 | `curl -V`, verbose TLS, Connector config |
| Browser dùng h2 nhưng Tomcat thấy h1 | Proxy terminate và forward HTTP/1.1 | Kiểm tra chặng upstream, `getProtocol()` |
| Bật UpgradeProtocol nhưng TLS lỗi | SSLHostConfig/keystore/cipher/ALPN sai | Catalina logs, TLS handshake, JDK |
| HTTP/2 có ít sockets hơn nhưng CPU cao hơn | Framing/HPACK/TLS, concurrency cao | CPU profile, RPS, bytes, stream count |
| p99 xấu trên mạng loss | Shared TCP head-of-line, retransmits | RTT/loss test, TCP stats, stream latency |
| Stream bị reset ngẫu nhiên | Client cancel, timeout, proxy hoặc protocol limits | RST_STREAM code, timeline, proxy logs |
| Một response lớn làm API nhỏ chậm | Bandwidth/flow control, slow consumer | Stream fairness, windows, buffers |
| Khi burst, Tomcat busy/max tăng | Concurrent streams làm lộ pool/DB bottleneck | Executor, JDBC wait, SQL latency |
| Đổi h2 nhưng page load không đổi | Cache/CDN, JS main thread, DB dominate | Browser waterfall, app trace |
| GOAWAY rồi client gửi lỗi | Client/proxy không xử lý drain hoặc retry đúng | Connection lifecycle, last-stream ID |
| POST bị thực hiện hai lần sau retry | Retry không có idempotency | Request IDs, DB transaction audit |
| H2 backend hoạt động nhưng edge 502 | Proxy upstream protocol/config sai | Backend health, TLS/ALPN, gateway logs |
| Client legacy không kết nối được | Không hỗ trợ h2/fallback/cipher | ALPN negotiation và compatibility |
| Memory tăng sau nâng h2 | Buffer/stream/header limits, connections | Heap/native memory, stream concurrency |
| RST_STREAM tăng đột biến, CPU cao | Reset storms hoặc lỗi client/proxy | Patch status, rate, limits, logs |
| Test h2 nhanh hơn quá mức bất thường | Tải/concurrency/cache không tương đương | Benchmark harness và run order |

Trình tự điều tra: **client protocol → ALPN/TLS → edge proxy → backend protocol → HTTP/2 frames/stream policy → Tomcat Executor → Servlet/dependencies → client timing**.

## 39. Những hiểu lầm thường gặp

**“Bật HTTP/2 thì mọi API đều nhanh hơn.”** Sai. Nếu xử lý bị chi phối bởi DB hoặc CPU, protocol có thể ít ảnh hưởng.

**“Một connection HTTP/2 chỉ tạo một request tại một thời điểm.”** Sai. Multiplexing cho nhiều streams đồng thời.

**“Một HTTP/2 connection chỉ dùng một Java worker.”** Sai. Mỗi stream/request có thể tạo tác vụ; giới hạn workers và dependency vẫn có hiệu lực.

**“HTTP/2 đã loại bỏ mọi head-of-line blocking.”** Sai. HTTP framing có cải tiến nhưng các streams chia sẻ TCP nên mất gói có thể ảnh hưởng nhiều streams.

**“HPACK nén toàn bộ HTTP body.”** Sai. Nó nén header representation, không phải ảnh/JSON response body.

**“Bật h2 trên Nginx đồng nghĩa Tomcat cũng nhận h2.”** Sai. Proxy có thể nói HTTP/1.1 với backend.

**“Curl --http2 nghĩa là server chắc chắn dùng HTTP/2.”** Không; phải xem negotiated protocol.

**“Server push luôn tăng tốc website.”** Không; cần kiểm chứng support và cache, nhiều client không dùng server push.

**“GOAWAY bảo đảm POST chưa được thực hiện và an toàn retry.”** Không. Phải thiết kế idempotency và hiểu stream ID semantics.

**“Càng nhiều concurrent streams càng tốt.”** Không nếu worker, DB, memory hoặc flow control đang nghẽn.

**“HTTP/2 có thể thay thế TLS hoặc mở backend h2c công khai.”** Không. Giao thức HTTP không thay thế network controls và authentication.

## 40. Checklist trước khi công bố hiệu quả

**Xác minh giao thức và topology**

- Biết HTTP/2 chạy ở client–edge, edge–Tomcat hay cả hai.
- Kiểm tra TLS/ALPN và protocol thực qua curl/browser/Servlet.
- Ghi Tomcat/JDK/proxy versions, Connector và Executor thực.
- Xác nhận cleartext backend không bypass security controls.

**Thiết kế thử nghiệm**

- Cùng WAR, payload, cache, TLS, proxy, network và limits.
- Ghi rõ fixed in-flight requests hay arrival rate; tránh so sai `-c`.
- Thử nhiều tài nguyên nhỏ, API một request, concurrency cao, streaming.
- Thử RTT cao, packet loss, slow client và rolling restart.
- Có warm-up, nhiều lượt đo và baseline noise.
- Không tạo side effects thật hoặc gây tải ngoài phạm vi được phép.

**Thu thập và đánh giá**

- Client/browser latency p50/p95/p99 và request success rate.
- Edge/upstream protocol, connections, queue, 5xx.
- Tomcat request/worker/Executor metrics và active streams nếu có.
- CPU, memory, GC, FD, retransmissions, bytes transferred.
- JDBC wait/SQL latency để nhận biết bottleneck ứng dụng.
- RST_STREAM/GOAWAY và retry/idempotency correctness.
- Lợi ích so với SLO và resource cost, không chỉ RPS tối đa.

**Vận hành an toàn**

- Có stream/header/buffer limits và cập nhật bảo mật.
- Không công khai JMX, Manager hoặc HTTP/2 debug traces chứa dữ liệu nhạy cảm.
- Dùng canary, theo dõi client compatibility và fallback.
- Có rollback ở đúng Connector/proxy, không làm hỏng TLS.
- Tài liệu hóa trường hợp HTTP/2 không cải thiện hoặc làm p99 xấu hơn.

## 41. Kết luận

**HTTP/2 là công cụ tối ưu hóa tầng giao thức, không phải bảo đảm hiệu năng cho mọi ứng dụng Java chạy trên Tomcat.** Binary framing, multiplexing và HPACK có thể giảm chi phí truyền tải đối với workload nhiều request nhỏ, đồng thời thay đổi tỷ lệ connections/requests. Nhưng HTTP/2 vẫn chịu giới hạn TCP, flow control, worker threads, memory, reverse proxy và các dependency như database.

Cần kiểm chứng **đúng tình huống**: biết mỗi chặng đang nói giao thức gì, phát biểu giả thuyết có thể đo, so HTTP/1.1 với HTTP/2 dưới cùng điều kiện và thu thập p95/p99, throughput, errors, resource usage cùng stream/connection behavior. Cuối cùng, triển khai canary với chính sách bảo mật, retry/idempotency, GOAWAY/draining và rollback rõ ràng. Quyết định dùng HTTP/2 là hợp lý khi **lợi ích được chứng minh trên workload thực và không làm giảm tính đúng đắn hay khả năng vận hành production**.
