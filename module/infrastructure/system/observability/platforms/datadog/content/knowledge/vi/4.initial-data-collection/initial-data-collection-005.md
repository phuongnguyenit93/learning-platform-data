# Gửi trace của một yêu cầu HTTP từ ứng dụng Java

Độ trễ tổng của một API cho biết người gọi phải đợi bao lâu, nhưng để quan sát thao tác xử lý bên trong JVM, ứng dụng cần tạo dữ liệu tracing. Trong một mô hình Datadog phổ biến, Java tracer gửi dữ liệu tới Trace Agent; Agent tiếp tục chuyển dữ liệu tới site và organization được cấu hình.

Bài học tạo một HTTP server Java nhỏ, nạp `dd-java-agent.jar` vào JVM và instrument phương thức xử lý request. Cách làm này giúp nhìn rõ một lần gọi HTTP tạo ra span như thế nào mà không cần dựng một framework web hoàn chỉnh.

Đây là lab quan sát một thao tác xử lý request. Với ứng dụng framework thực tế, cần sử dụng instrumentation tương thích để có ngữ nghĩa HTTP, tên route và truyền ngữ cảnh phân tán phù hợp. Việc instrument một phương thức không tự thay thế toàn bộ các khả năng đó.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau bài học, bạn có thể:

- Vẽ hai chặng ứng dụng Java tới Trace Agent và Agent tới Datadog.
- Nạp Java agent đúng vị trí trong lệnh khởi động JVM.
- Cấu hình `service`, `env`, `version` và địa chỉ Agent.
- Tạo request HTTP và tìm trace chứa thao tác xử lý tương ứng.
- So sánh một request bình thường với một request cố ý chậm.
- Phân biệt dữ liệu tracing với log và mã phản hồi HTTP.

Chuẩn bị:

- JDK 21 cho ví dụ mã trong bài, hoặc bộ công cụ tương thích đã được kiểm tra cho lab.
- Một bản `dd-java-agent.jar` từ kênh phát hành chính thức, đã chọn phiên bản hỗ trợ runtime đang dùng.
- Docker và Docker Compose nếu sử dụng Agent container theo ví dụ.
- Organization, site, API key và quyền xem dữ liệu APM phù hợp.
- Thư mục lab riêng và mức sử dụng dữ liệu đã được cho phép.

Ghi lại phiên bản JDK, Java tracer và Agent image. Khi cần tái hiện chính xác, dùng phiên bản hoặc digest đã được phê duyệt thay vì dựa vào một tag có thể thay đổi.

Không cần Maven hoặc Gradle cho ứng dụng này. API key chỉ được cung cấp cho Agent trong mô hình lab, không được đưa vào mã Java.

## 2. Đường đi của trace

```mermaid
flowchart LR
    C[HTTP client trên máy lab] --> J[JVM có dd-java-agent]
    J -->|Tracing HTTP tới bộ thu nhận| T[Trace Agent trong container]
    T -->|Kết nối ra site Datadog| D[Organization đích]
    D --> V[Tìm và xem trace]
```

Có hai HTTP endpoint khác nhau:

| Endpoint | Vai trò trong lab |
| --- | --- |
| `http://127.0.0.1:18081/hello` | API của ứng dụng Java để tạo công việc cần đo |
| `http://127.0.0.1:8126` | Đầu vào tracing của Agent được ánh xạ về loopback máy lab |

Ứng dụng trả HTTP 200 không chứng minh tracer gửi được dữ liệu. Tracer gửi được tới Agent cũng chưa chứng minh Agent gửi được tới organization đích. Cần kiểm tra từng chặng.

## 3. Chuẩn bị thư mục và cấu hình Agent

Cấu trúc lab:

```text
java-http-trace-lab/
├─ .env
├─ .gitignore
├─ compose.yaml
├─ dd-java-agent.jar
├─ src/
│  └─ lab/
│     └─ HttpLab.java
└─ out/
```

`out` sẽ được tạo khi biên dịch. Đặt JAR tracer đã xác nhận nguồn và phiên bản tại `dd-java-agent.jar`.

Tạo `.gitignore` trước khi điền secret:

```gitignore
.env
.env.*
out/
dd-java-agent.jar
```

Tạo `.env` theo thông tin được cấp cho lab:

```dotenv
DD_API_KEY=<api-key-cua-organization-lab>
DD_SITE=datadoghq.eu
LAB_HOSTNAME=java-http-trace-lab-01
DATADOG_AGENT_IMAGE=datadog/agent:7
```

Site EU trong ví dụ cần được thay nếu organization thuộc site khác. `DD_SITE` nhận tên site; không điền URL giao diện vào trường này.

File `.env` có thể chứa secret cục bộ. Bảo vệ quyền đọc và không đưa vào Git, ticket hoặc ảnh chụp. Nếu môi trường có cơ chế quản lý secret riêng, dùng cơ chế đó để cấp `DD_API_KEY` cho Agent.

Tạo `compose.yaml`:

```yaml
services:
  agent:
    image: '${DATADOG_AGENT_IMAGE:?Can_chon_Agent_image}'
    environment:
      DD_API_KEY: '${DD_API_KEY:?Can_cung_cap_API_key}'
      DD_SITE: '${DD_SITE:?Can_xac_nhan_site}'
      DD_HOSTNAME: '${LAB_HOSTNAME:?Can_dat_hostname_lab}'
      DD_ENV: lab
      DD_TAGS: "project:java-http-trace-lab purpose:training"
      DD_APM_ENABLED: "true"
      DD_APM_NON_LOCAL_TRAFFIC: "true"
      DD_LOGS_ENABLED: "false"
    ports:
      - "127.0.0.1:8126:8126"
```

JVM sẽ chạy trên host của máy lab và kết nối qua cổng ánh xạ tới container. `DD_APM_NON_LOCAL_TRAFFIC=true` phục vụ việc nhận kết nối đi vào container theo mô hình này. Cổng publish bị giới hạn ở loopback host.

Ví dụ không mount Docker socket hoặc dữ liệu production. Nó tập trung vào chặng nhận tracing, không cấu hình thu thập toàn bộ host.

Khởi động Agent từ thư mục lab:

```powershell
docker compose -p java-http-trace-lab config --quiet
docker compose -p java-http-trace-lab up -d
docker compose -p java-http-trace-lab exec agent agent status
```

Dùng chế độ kiểm tra cấu hình không in nội dung đã nội suy vì cấu hình đó có thể chứa API key. Xác nhận phần APM được bật và kiểm tra lỗi liên quan trước khi chạy ứng dụng.

## 4. Tạo HTTP server Java

Tạo `src/lab/HttpLab.java`:

```java
package lab;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class HttpLab {
    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 18081), 0
        );
        ExecutorService workers = Executors.newFixedThreadPool(4);
        server.setExecutor(workers);
        server.createContext("/", HttpLab::handleRequest);
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            server.stop(1);
            workers.shutdown();
        }));
        server.start();
        System.out.println("HTTP lab listening at http://127.0.0.1:18081");
    }

    private static void handleRequest(HttpExchange exchange) throws IOException {
        long started = System.nanoTime();
        String path = exchange.getRequestURI().getPath();
        String route;
        int status;

        if ("/hello".equals(path)) {
            route = "hello";
            status = 200;
        } else if ("/slow".equals(path)) {
            route = "slow";
            status = 200;
        } else {
            route = "not_found";
            status = 404;
        }

        try {
            if ("slow".equals(route)) {
                try {
                    Thread.sleep(400);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IOException("Lab request interrupted", interrupted);
                }
            }
            String payload = "{\"route\":\"" + route
                + "\",\"status\":" + status + "}";
            byte[] body = payload.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "application/json");
            exchange.sendResponseHeaders(status, body.length);
            exchange.getResponseBody().write(body);
        } finally {
            exchange.close();
            double elapsedMs = (System.nanoTime() - started) / 1_000_000.0;
            System.out.printf(
                Locale.ROOT,
                "{\"timestamp\":\"%s\",\"service\":\"java-http-lab\","
                    + "\"env\":\"lab\",\"route\":\"%s\","
                    + "\"status_code\":%d,\"duration_ms\":%.2f}%n",
                Instant.now(), route, status, elapsedMs
            );
        }
    }
}
```

Ứng dụng dùng HTTP server của JDK. Hai route giúp tạo dữ liệu dễ phân biệt:

- `/hello`: phản hồi bình thường.
- `/slow`: chờ khoảng 400 ms trước khi phản hồi.

Các đường dẫn khác trả 404. Thời gian chờ là dữ liệu mô phỏng để quan sát, không đại diện cho một nguyên nhân chậm thực tế.

Log chỉ dùng route chuẩn hóa và thông tin tối thiểu. Không ghi query string, header xác thực hoặc nội dung người dùng vào ví dụ.

Biên dịch tại thư mục lab:

```powershell
javac --add-modules jdk.httpserver -d out src/lab/HttpLab.java
```

Nếu biên dịch lỗi, xử lý JDK, module hoặc nội dung mã trước. Tracer chưa tham gia vào bước biên dịch này.

## 5. Chọn phương thức cần instrument

Trong lab, cấu hình Java tracer tạo span cho phương thức:

```text
lab.HttpLab[handleRequest]
```

Đây là giá trị cho `DD_TRACE_METHODS`, một cơ chế tracing phương thức được Java tracer hỗ trợ. Tên class có package và tên method phải khớp mã đã biên dịch.

Một lần HTTP request đi qua `handleRequest` sẽ tạo thao tác có thể quan sát khi cấu hình tracer có hiệu lực. Nếu đã có span cha từ instrumentation tương thích, span phương thức có thể nằm trong trace đó; nếu chưa có ngữ cảnh hoạt động, phương thức có thể mở đầu một trace.

### Giới hạn cần hiểu

Tracing phương thức không tự mô tả đầy đủ ngữ nghĩa web. Không mặc nhiên kỳ vọng span tùy chỉnh có tên route HTTP, mọi tag HTTP hoặc khả năng trích xuất trace context từ header như instrumentation web framework.

Trong ứng dụng thực tế, ưu tiên instrumentation tương thích với framework và thư viện đang dùng, rồi bổ sung tracing phương thức khi cần quan sát phần chưa được bao phủ. Tránh instrument quá nhiều phương thức vì có thể tăng overhead và lượng spans.

Bài này không yêu cầu sửa bytecode, thêm annotation hoặc thêm dependency Datadog vào mã nguồn. Java agent thực hiện instrumentation khi JVM nạp các class liên quan.

## 6. Khởi động JVM cùng dd-java-agent

Mở một phiên PowerShell tại thư mục lab và đặt cấu hình cho tiến trình Java sẽ được tạo:

```powershell
$env:DD_SERVICE = 'java-http-lab'
$env:DD_ENV = 'lab'
$env:DD_VERSION = '1.0.0'
$env:DD_AGENT_HOST = '127.0.0.1'
$env:DD_TRACE_AGENT_PORT = '8126'
$env:DD_TRACE_ENABLED = 'true'
$env:DD_TRACE_METHODS = 'lab.HttpLab[handleRequest]'

java --add-modules jdk.httpserver '-javaagent:./dd-java-agent.jar' -cp out lab.HttpLab
```

Giữ terminal này chạy để phục vụ HTTP. Mở terminal thứ hai để tạo request và xem trạng thái Agent.

### Những điểm dễ sai trong lệnh JVM

`-javaagent` phải là tùy chọn JVM, xuất hiện trước tên main class hoặc trước `-jar` khi chạy một ứng dụng đóng gói. Nếu đặt sau tên main class, nó có thể trở thành đối số ứng dụng thay vì tùy chọn nạp Java agent.

Đường dẫn JAR phải đúng và JVM phải đọc được file. Với đường dẫn có khoảng trắng, truyền toàn bộ đối số `-javaagent:...` trong dấu nháy phù hợp với shell.

Biến được đặt trong terminal này được tiến trình Java khởi tạo từ đây nhận theo cơ chế môi trường. Chúng không tự cập nhật một JVM đã chạy trước đó hoặc một service khởi động từ nơi khác.

### Cấu hình ứng dụng và cấu hình Agent khác nhau

| Giá trị | Đặt ở đâu trong lab? | Mục đích |
| --- | --- | --- |
| API key, site | Container Agent | Gửi tiếp dữ liệu tới Datadog |
| `DD_AGENT_HOST`, `DD_TRACE_AGENT_PORT` | Tiến trình Java | Tìm đầu vào tracing của Agent |
| `DD_SERVICE`, `DD_ENV`, `DD_VERSION` | Tiến trình Java | Mô tả dữ liệu tracing của ứng dụng |
| `DD_TRACE_METHODS` | Tiến trình Java | Chọn phương thức được instrument trong bài |

Đặt `DD_SERVICE` cho một tiến trình Agent không tự cấu hình mọi JVM trên máy. Ngược lại, đặt site ở một shell ứng dụng không tự sửa đích chuyển tiếp của Agent container.

Nếu môi trường đã có URL tracing riêng, chẳng hạn `DD_TRACE_AGENT_URL`, kiểm tra cấu hình có hiệu lực để tránh một đích riêng làm bạn hiểu nhầm tác dụng của host và port vừa đặt.

## 7. Tạo request HTTP và ghi khoảng thời gian

Trong terminal thứ hai:

```powershell
Get-Date -Format o
Invoke-RestMethod 'http://127.0.0.1:18081/hello'
Invoke-RestMethod 'http://127.0.0.1:18081/slow'
Get-Date -Format o
```

Kết quả HTTP mong đợi:

```json
{"route":"hello","status":200}
```

Và:

```json
{"route":"slow","status":200}
```

Ghi khoảng thời gian và múi giờ để tìm trace. Chỉ tạo một số ít request trong lab; không cần tạo tải lớn.

Ở terminal ứng dụng, tìm hai log tương ứng. Giá trị `duration_ms` của `slow` thường lớn hơn `hello` do độ trễ cố ý thêm vào. Thời gian thực tế còn phụ thuộc lập lịch và máy lab.

Log này xác nhận phương thức đã thực thi. Việc log có tên dịch vụ giống trace không tự tạo liên kết bằng trace ID; log correlation và gửi log lên Datadog cần cấu hình riêng khi học phần đó.

## 8. Xác nhận tracer đã được nạp

Đọc thông tin khởi động của JVM và tracer. Cần xác định:

- JVM đã nhận tùy chọn `-javaagent` và đọc được JAR.
- Phiên bản tracer phù hợp với runtime.
- Tên service, môi trường và đích Agent có đúng không.
- Có lỗi instrumentation hoặc lỗi gửi dữ liệu không.

Không chỉ dựa vào việc HTTP server đã in dòng “listening”. HTTP server có thể chạy bình thường khi tùy chọn Java agent bị bỏ quên.

Không mặc định mọi phiên bản tracer in cùng một dòng hoặc cùng trường cấu hình. Đọc theo ý nghĩa và tránh chia sẻ toàn bộ output nếu chứa thông tin môi trường không cần thiết.

Nếu thay biến tracing hoặc sửa danh sách phương thức, khởi động lại JVM theo quy trình lab để cấu hình được đọc đúng. Chỉ sửa biến trong một terminal khác không thay cấu hình tiến trình đang chạy.

## 9. Xác nhận Trace Agent nhận và chuyển tiếp

Sau khi có request, xem trạng thái Agent:

```powershell
docker compose -p java-http-trace-lab exec agent agent status
```

Tập trung vào phần tracing hoặc APM theo phiên bản:

- Đầu vào APM đã được bật chưa?
- Có dấu hiệu nhận dữ liệu từ ứng dụng sau lúc tạo request không?
- Có lỗi xử lý hoặc chuyển tiếp đang tiếp diễn không?
- Site và thông tin xác thực của Agent có đúng không?

Có thể xem phạm vi log Agent liên quan:

```powershell
docker compose -p java-http-trace-lab logs --tail=100 agent
```

Kiểm tra và che thông tin nhạy cảm trước khi chia sẻ. Không in toàn bộ môi trường container vì có API key.

### Khi JVM không tìm được Agent

Kiểm tra cổng ánh xạ, địa chỉ loopback và container đang chạy. Trong bài, Java chạy trên host nên `127.0.0.1:8126` trỏ tới cổng publish trên host.

Nếu chuyển Java vào container khác, `127.0.0.1` của container đó thường không phải Agent ở container riêng. Cần thay cấu hình theo mạng triển khai, chẳng hạn dùng tên service Agent trong mạng chung. Không sao chép địa chỉ của mô hình host sang mô hình container mà không kiểm tra topology.

## 10. Tìm trace trong Datadog

Mở đúng site và organization. Trong công cụ xem APM traces, chọn khoảng thời gian đã tạo request và tìm theo ngữ cảnh:

```text
service:java-http-lab
env:lab
version:1.0.0
```

Dùng những bộ lọc tương ứng mà giao diện cung cấp. Không cần dựa vào một vị trí menu cố định để hoàn thành bài.

Mở trace có thao tác tương ứng với phương thức `handleRequest`. Tên operation hoặc resource hiển thị phụ thuộc instrumentation và phiên bản. Với tracing phương thức, tên có thể thể hiện class hoặc method thay vì URL `/hello`.

Kiểm tra:

- Service có đúng `java-http-lab` không?
- Thời điểm có nằm trong lần chạy lab không?
- Có span cho phương thức được cấu hình không?
- Request chậm có thời lượng phù hợp với phần chờ cố ý thêm không?
- Có span cha hoặc span khác do instrumentation tương thích tạo ra không?

Một request có thể có nhiều span. Không đếm số span rồi coi đó là số request HTTP.

### Không tìm được trace chưa chứng minh request không xảy ra

Instrumentation, sampling, chính sách thu thập và lưu giữ đều ảnh hưởng đến dữ liệu có thể tìm. Ngoài ra còn có độ trễ xử lý hoặc bộ lọc sai.

Hãy kiểm tra lần lượt nguồn tạo span, chặng gửi tới Agent, chuyển tiếp, organization và phạm vi tìm kiếm. Nếu cần thay chính sách sampling cho một kiểm tra nhỏ, phải hiểu phạm vi và tác động; không tăng thu thập toàn bộ production để thử một vấn đề lab.

## 11. Diễn giải thời lượng đúng phạm vi

Span phương thức đo khoảng xử lý được instrumentation bao quanh. Thời gian mà HTTP client nhìn thấy còn có thể gồm thiết lập kết nối, truyền dữ liệu và xử lý ở phía client.

Do đó:

```text
Thời lượng span phương thức
không mặc nhiên bằng toàn bộ thời gian cảm nhận của người gọi.
```

Trong lab `/slow`, `Thread.sleep(400)` tạo khoảng chờ trong phương thức. Nó giúp thấy span dài hơn mà không cần CPU tăng cao.

Điều này cũng minh họa một nguyên tắc điều tra: độ trễ cao có thể đến từ chờ, không chỉ tính toán. Trong hệ thống thật, cần dữ liệu bổ sung để phân biệt chờ kết nối, I/O, khóa hoặc dịch vụ phụ thuộc.

Không lấy một trace lab làm bằng chứng về phân vị độ trễ toàn dịch vụ. Muốn đánh giá P95 cần dữ liệu và cách tổng hợp phù hợp trên tập request được xác định rõ.

## 12. Mã HTTP và trạng thái lỗi của span cần được hiểu riêng

Ứng dụng có thể trả một mã lỗi nhưng instrumentation phương thức chỉ quan sát việc method kết thúc bình thường. Ngược lại, một exception có thể được xử lý ở lớp khác trước khi người dùng nhận phản hồi.

Vì vậy, đừng giả định mọi span tùy chỉnh tự có trường HTTP status hoặc được đánh dấu lỗi chỉ từ mã bạn gửi qua `HttpExchange`.

Trong ứng dụng web thực tế, instrumentation framework phù hợp giúp gắn ngữ nghĩa HTTP. Với thao tác tùy chỉnh, việc thêm tag và thông tin lỗi cần theo API tracing được hỗ trợ cùng thiết kế của ứng dụng.

Bài này xác nhận trace của thao tác xử lý thành công và chậm. Quan sát lỗi đầy đủ cần một bài kiểm tra riêng có định nghĩa rõ về exception, phản hồi HTTP và kết quả nghiệp vụ.

## 13. Bảng khoanh vùng lỗi

| Hiện tượng | Câu hỏi nên kiểm tra |
| --- | --- |
| JVM báo không mở được JAR agent | File, đường dẫn, quyền đọc và tính toàn vẹn của artefact có đúng không? |
| HTTP chạy nhưng không có dấu hiệu tracer | `-javaagent` có nằm trong tùy chọn JVM trước main class không? |
| Không có span phương thức | Class/package/method có khớp `DD_TRACE_METHODS`, cấu hình đã vào đúng JVM chưa? |
| Tracer báo lỗi kết nối Agent | Agent có chạy, cổng 8126 được ánh xạ và địa chỉ có đúng với topology không? |
| Agent nhận dữ liệu nhưng không thấy trên Datadog | Site, API key, chuyển tiếp, quyền sản phẩm và organization có đúng không? |
| Tìm thấy service nhưng không thấy trace vừa tạo | Khoảng thời gian, bộ lọc, sampling và dữ liệu được giữ có phù hợp không? |
| Đổi biến nhưng hành vi không đổi | JVM hoặc Agent nào cần nhận lại cấu hình, có endpoint ghi đè không? |
| Span không có route HTTP mong đợi | Đang dùng tracing phương thức hay instrumentation HTTP có ngữ nghĩa tương ứng? |

Đổi API key không sửa lỗi Java gửi tới sai cổng. Đổi host Agent cũng không sửa được một phương thức chưa được instrument. Xác định đúng chặng trước khi thay cấu hình.

## 14. Tiêu chí hoàn thành và bằng chứng

Một báo cáo lab ngắn nên gồm:

```text
JDK / Java tracer / Agent image:
Organization và site:
Service / env / version:
Khoảng thời gian tạo request và múi giờ:

Request /hello: kết quả HTTP và log cục bộ
Request /slow: kết quả HTTP và log cục bộ

Bằng chứng Agent nhận dữ liệu:
Trace hoặc span đã tìm được:
Thời lượng quan sát và cách giải thích:
Giới hạn instrumentation còn tồn tại:
```

Có thể ghi mã tham chiếu trace hoặc liên kết nội bộ theo quyền truy cập của tổ chức. Không ghi API key hoặc cấu hình chứa secret.

Hoàn thành khi bạn tìm được span phương thức của lần gọi lab trong đúng service và môi trường, giải thích được khác biệt giữa hai request và chỉ ra hai chặng chuyển dữ liệu. Container còn chạy hoặc HTTP 200 đơn lẻ chưa đủ.

## 15. Dừng lab

Dừng ứng dụng bằng thao tác kết thúc phù hợp trong terminal đang chạy JVM. Cho ứng dụng và tracer cơ hội kết thúc theo cơ chế thông thường của chúng; tránh cưỡng bức kill ngay khi vừa tạo request nếu đang muốn quan sát việc gửi dữ liệu cuối.

Dừng Agent và mạng project từ đúng thư mục lab:

```powershell
docker compose -p java-http-trace-lab down
```

Dữ liệu đã gửi lên Datadog vẫn tuân theo chính sách lưu giữ của organization. Xử lý API key lab theo quy trình quản lý secret khi không còn cần dùng.

Các biến môi trường đặt trong terminal vẫn có thể còn ở phiên đó. Đóng phiên lab hoặc dọn cấu hình trước khi dùng terminal để khởi động ứng dụng khác, tránh vô tình gán service và môi trường của bài học cho một workload khác.

## 16. Tự kiểm tra

1. `-javaagent` phải nằm ở đâu trong lệnh chạy JVM và vì sao?
2. Vai trò của `DD_TRACE_METHODS` trong ứng dụng này là gì?
3. Tracing một phương thức khác instrumentation HTTP framework ở những điểm nào?
4. Vì sao ứng dụng Java không cần API key trong mô hình gửi qua Agent?
5. `127.0.0.1` thay đổi ý nghĩa như thế nào nếu đưa Java vào container riêng?
6. Khi Agent có nhận dữ liệu nhưng không thấy trace, cần kiểm tra tiếp những lớp nào?
7. Vì sao `/slow` có thể tạo span dài mà không cần CPU cao?
8. Vì sao một mã HTTP lỗi chưa tự bảo đảm span phương thức tùy chỉnh được đánh dấu lỗi?
9. Những bằng chứng nào giúp xác nhận đúng trace của lần thực hành?

Hãy trả lời theo đường đi từ HTTP request tới phương thức được instrument, từ JVM tới Agent và từ Agent tới Datadog. Cách nhìn này giúp mở rộng sang tracing các thư viện, dịch vụ phụ thuộc và luồng phân tán ở các bài tiếp theo.
