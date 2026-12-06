# Giới hạn số lần thử và tổng thời gian thử lại

## 1. Mục tiêu và bài toán về tính khả dụng

Trong chương **Khả dụng và thử lại** của module **NETWORK_PROXY_NGINX**, Nginx thường được dùng làm reverse proxy phía trước một nhóm backend. Một backend có thể tạm thời không kết nối được, phản hồi quá chậm hoặc trả mã lỗi HTTP. Nếu nhóm `upstream` có nhiều máy chủ, Nginx có thể **thử chuyển request sang máy chủ khác** theo các điều kiện đã cấu hình.

Tuy nhiên, thử lại vô hạn không làm hệ thống đáng tin cậy hơn. Một request đi qua nhiều backend lỗi có thể làm tăng độ trễ, nhân tải và gây hành vi nguy hiểm đối với thao tác ghi dữ liệu. Do đó, cần giới hạn cả **số lần thử** lẫn **khoảng thời gian cho phép thử sang upstream khác**.

Ba chỉ thị cốt lõi trong bài:

```nginx
proxy_next_upstream         error timeout http_503;
proxy_next_upstream_tries   2;
proxy_next_upstream_timeout 3s;
```

- `proxy_next_upstream` xác định **trong những trường hợp nào** Nginx có thể chuyển request sang upstream khác.
- `proxy_next_upstream_tries` giới hạn **tổng số lần thử upstream**, **bao gồm lần thử đầu tiên**.
- `proxy_next_upstream_timeout` giới hạn **khoảng thời gian mà Nginx được tiếp tục chuyển request sang server kế tiếp**, chứ không phải deadline tuyệt đối của toàn bộ request.

**Kết quả mong đợi:** Người học có thể đọc cấu hình retry, giải thích `tries=1` và `tries=0`, phân biệt timeout retry với timeout kết nối/đọc/ghi, đánh giá an toàn của retry với POST, tái hiện failover bằng lab và kiểm tra chuỗi upstream đã thử qua log.

Bài học liên hệ trực tiếp với `proxy_pass`, `upstream`, cân bằng tải, TLS/HTTPS, giới hạn kết nối, cache, streaming, WebSocket, gRPC, logging và chẩn đoán lỗi. Những giao thức khác như FastCGI, uWSGI và gRPC có các chỉ thị thử lại tương ứng nhưng **không tự động dùng bộ `proxy_next_upstream_*` của HTTP proxy**.

## 2. Một request có thể đi qua nhiều upstream attempt

Xét một nhóm có hai backend HTTP:

```text
                      Client
                        |
                   GET /catalog
                        |
                        v
                    NGINX
                        |
                 attempt #1
                        |
                        v
                 Backend A: 503
                        |
            Có được retry không?
                        |
                  có, đủ budget
                        |
                 attempt #2
                        |
                        v
                 Backend B: 200
                        |
                        v
                Client nhận 200
```

Trong một request từ client, Nginx có thể thực hiện **hai kết nối/trao đổi upstream khác nhau**. Client vẫn chỉ gửi một request HTTP đến Nginx; retry là hành vi bên trong reverse proxy.

Những điều cần phân biệt:

| Khái niệm | Định nghĩa |
| --- | --- |
| **Client request** | Yêu cầu ban đầu từ trình duyệt hoặc curl đến Nginx |
| **Upstream attempt** | Một lần Nginx thử gửi request tới một upstream peer |
| **Retry/failover** | Thử một peer khác khi điều kiện cho phép và chưa hết giới hạn |
| **Final response** | Phản hồi cuối cùng Nginx trả cho client sau chuỗi thử |
| **Unsuccessful attempt** | Khái niệm Nginx dùng để tính thất bại của peer theo những điều kiện xác định |
| **Retry budget** | Giới hạn số attempt và cửa sổ thời gian cho phép thử lại |

Có thể backend A đã bắt đầu xử lý trước khi mất kết nối. Vì vậy, việc Nginx thử backend B không bảo đảm yêu cầu được thực thi **đúng một lần** trong hệ thống phân tán. Đây là rủi ro phải nhận biết ngay cả khi Nginx báo lỗi mạng thay vì nhận được response HTTP.

## 3. Chỉ thị proxy_next_upstream: khi nào được thử lại?

Cú pháp rút gọn:

```nginx
proxy_next_upstream error timeout invalid_header http_500 http_502 http_503 http_504 http_403 http_404 http_429 non_idempotent off;
```

Đây là **danh sách các tham số có thể chọn**, không phải cấu hình khuyến nghị bật tất cả. Ví dụ hợp lý cho một API đọc:

```nginx
proxy_next_upstream error timeout http_502 http_503 http_504;
```

Giá trị mặc định thông dụng của chỉ thị này trong Nginx là:

```nginx
proxy_next_upstream error timeout;
```

Các tham số đáng nhớ:

| Tham số | Ý nghĩa |
| --- | --- |
| `error` | Lỗi trong khi thiết lập kết nối, gửi request hoặc đọc response header từ upstream |
| `timeout` | Timeout ở các giai đoạn kết nối, gửi request hoặc đọc response header |
| `invalid_header` | Upstream trả response header rỗng hoặc không hợp lệ theo cách Nginx nhận diện |
| `http_500` | Backend trả HTTP 500 |
| `http_502` | Backend trả HTTP 502 |
| `http_503` | Backend trả HTTP 503 |
| `http_504` | Backend trả HTTP 504 |
| `http_429` | Backend trả HTTP 429 Too Many Requests |
| `http_403` | Backend trả HTTP 403; **hiếm khi nên retry mù quáng** |
| `http_404` | Backend trả HTTP 404; **hiếm khi nên retry mù quáng** |
| `non_idempotent` | Cho phép retry một số method không idempotent sau khi request đã được gửi đến upstream |
| `off` | Tắt việc chuyển request sang upstream kế tiếp |

**Không phải HTTP 5xx nào cũng tự động được thử lại.** Ví dụ `http_503` chỉ khiến retry theo status nếu bạn khai báo nó. Mặc định `error timeout` thiên về lỗi kết nối/truyền dữ liệu, không mặc nhiên xem mọi response 503 là lý do chuyển peer.

Cũng cần phân biệt “được phép thử lại khi gặp status X” với “attempt tính là thất bại trong passive health tracking”. Theo quy tắc của module:

- `error`, `timeout` và `invalid_header` luôn được coi là unsuccessful attempt cho cơ chế thất bại upstream, kể cả khi không liệt kê để retry.
- `http_500`, `http_502`, `http_503`, `http_504` và `http_429` chỉ được coi là unsuccessful attempt trong cơ chế đó **nếu được chỉ định**.
- `http_403` và `http_404` **không** bị coi là unsuccessful attempt cho cơ chế đó, ngay cả khi bạn cấu hình thử peer khác theo những mã này.

Đây là hai chính sách liên quan nhưng không đồng nhất. Nếu A trả 404 vì dữ liệu không tồn tại, việc thử B có thể tốn tài nguyên mà không tăng tính đúng đắn, hoặc gây kết quả khác nhau khi dữ liệu giữa các replica chưa đồng bộ.

## 4. proxy_next_upstream_tries: đếm cả lần thử đầu

Cú pháp:

```nginx
proxy_next_upstream_tries 2;
```

Giá trị này giới hạn **số upstream attempts tối đa cho một client request**, **bao gồm attempt đầu tiên**.

| Giá trị | Cách hiểu |
| --- | --- |
| `proxy_next_upstream_tries 1;` | Tối đa **1 attempt**: không còn lượt để chuyển sang peer khác |
| `proxy_next_upstream_tries 2;` | Tối đa **2 attempts**: một lần đầu và tối đa một lần thử tiếp |
| `proxy_next_upstream_tries 3;` | Tối đa **3 attempts**: lần đầu và tối đa hai lần thử tiếp |
| `proxy_next_upstream_tries 0;` | Không đặt giới hạn bằng **chỉ thị tries**; vẫn chịu giới hạn từ peer khả dụng, điều kiện retry và timeout khác |

Giá trị mặc định là **0**, nghĩa là bản thân `proxy_next_upstream_tries` không áp giới hạn số attempts. Điều đó **không** đồng nghĩa Nginx gửi request mãi không dừng: số peer/điều kiện chọn, phản hồi đã bắt đầu gửi client, cửa sổ thời gian và các quy tắc retry khác vẫn hạn chế.

Ví dụ:

```nginx
location /catalog/ {
    proxy_pass http://catalog_pool;
    proxy_next_upstream error timeout http_503;
    proxy_next_upstream_tries 2;
}
```

Khi peer đầu trả 503, Nginx **có thể** thử peer thứ hai. Nhưng nếu hai peer đều trả 503, không còn lượt thứ ba. Kết quả cuối cùng có thể là response 503 tương ứng với attempt cuối.

**Sai lầm thường gặp:** “`tries=2` nghĩa thử lại thêm hai lần”. Không đúng; ở đây Nginx được phép **hai attempt tổng cộng**.

### 4.1. Trường hợp chỉ có một backend

Nếu nhóm upstream chỉ có một peer, `tries=3` không tự tạo ra hai peer mới để thử. Khả năng chọn peer khác và các chính sách khác quyết định hành vi; không nên thiết kế failover chỉ bằng cách tăng `tries` khi thực tế không có backend thay thế.

Ngoài ra, với nhóm chỉ một server, một số tham số passive health như `max_fails` và `fail_timeout` có hành vi đặc biệt; đừng dùng một-peer lab để kết luận về chính sách đánh dấu peer lỗi trong nhóm có nhiều server.

## 5. proxy_next_upstream_timeout: cửa sổ thời gian retry

Cú pháp:

```nginx
proxy_next_upstream_timeout 3s;
```

Chỉ thị này giới hạn **khoảng thời gian mà Nginx có thể tiếp tục chuyển request sang server kế tiếp**. Giá trị mặc định **0** nghĩa là không đặt giới hạn bằng chỉ thị này.

Ví dụ:

```nginx
proxy_next_upstream         error timeout http_503;
proxy_next_upstream_tries   3;
proxy_next_upstream_timeout 2s;
```

Dù được cho phép tối đa ba attempts, nếu lần thử đầu quá chậm và cửa sổ cho phép retry đã hết, Nginx có thể **không bắt đầu** attempt tiếp theo.

**Rất quan trọng:** `proxy_next_upstream_timeout 2s` **không phải một deadline tuyệt đối khiến toàn bộ request chắc chắn kết thúc trước 2 giây**. Một attempt đang xử lý, các thao tác đọc/ghi, việc truyền response cho client và các lớp proxy khác vẫn có quy tắc thời gian riêng.

Điều này khác với:

| Chỉ thị | Điều gì bị giới hạn? |
| --- | --- |
| `proxy_connect_timeout` | Thời gian chờ thiết lập kết nối đến một upstream |
| `proxy_send_timeout` | Khoảng chờ giữa các thao tác ghi request vào upstream |
| `proxy_read_timeout` | Khoảng chờ giữa các thao tác đọc response từ upstream |
| `proxy_next_upstream_timeout` | Cửa sổ thời gian **được chuyển sang peer kế tiếp** |
| `proxy_next_upstream_tries` | Số attempts tối đa |
| Client timeout | Quy tắc chờ ở phía client, độc lập với retry policy của Nginx |

Các `proxy_*_timeout` cho việc gửi/đọc thường không đo toàn bộ thời lượng request mà đo **khoảng không có tiến triển I/O giữa những thao tác liên tiếp**. Một upstream gửi dữ liệu đều có thể kéo dài response lâu hơn giá trị read timeout. Nginx không tự tạo “tổng deadline request” chỉ vì đã khai báo ba timeout này.

### 5.1. Quy tắc kết hợp tries và timeout

Để Nginx bắt đầu một attempt tiếp theo, cần cùng lúc có:

1. Một điều kiện retry hợp lệ theo `proxy_next_upstream`.
2. Chưa gửi phần response khiến việc đổi upstream không còn khả thi.
3. Chưa vượt số attempts cho phép theo `proxy_next_upstream_tries`.
4. Chưa hết cửa sổ thời gian cho phép chuyển peer theo `proxy_next_upstream_timeout`.
5. Có peer khác **đủ điều kiện** để Nginx chọn.

Có thể nghĩ theo hai ngân sách:

```text
               RETRY BUDGET
       +--------------------------+
       | attempts <= tries        |
       | thời gian retry <= limit |
       +--------------------------+
                 |
        điều kiện retry phù hợp?
                 |
        peer khác còn khả dụng?
                 |
           retry mới bắt đầu
```

Nếu một điều kiện không đạt, Nginx không thể tiếp tục retry theo chính sách đang xét. Giới hạn số và giới hạn thời gian đều là **trần**, không phải số lần bắt buộc phải thực hiện.

## 6. Retry không luôn an toàn: method và dữ liệu ghi

Nginx không thể biết chắc một ứng dụng đã thực hiện side effect hay chưa chỉ từ việc socket bị đóng. Ví dụ:

1. Client gửi `POST /payments`.
2. Backend A ghi giao dịch thành công vào database.
3. Kết nối A → Nginx bị ngắt trước khi Nginx nhận response hợp lệ.
4. Nginx thử B, B lại tạo giao dịch mới.

Nếu không có thiết kế chống xử lý trùng, retry có thể tạo **hai giao dịch** dù client chỉ gửi một request.

### 6.1. Hành vi mặc định với method không idempotent

Trong Nginx, các method như **POST, LOCK và PATCH** thường không được chuyển thử sang upstream kế tiếp **sau khi request đã gửi tới upstream đầu**, trừ khi bật cờ `non_idempotent`. Đây là một bảo vệ quan trọng nhưng **không** thay thế idempotency ở tầng ứng dụng.

Ví dụ không bật `non_idempotent`:

```nginx
proxy_next_upstream error timeout http_503;
proxy_next_upstream_tries 2;
```

Nếu POST đã được gửi tới backend A và A trả 503, Nginx thường **không** thử POST đó ở B. Ngược lại, nếu lỗi xảy ra trước khi request được gửi, việc chuyển peer có thể vẫn hợp lệ theo các điều kiện kỹ thuật.

Một số HTTP method được định nghĩa là idempotent về mặt chuẩn (như GET, HEAD, PUT và DELETE theo semantics) nhưng **hệ thống thực tế vẫn phải bảo đảm triển khai đúng ngữ nghĩa**. Không dựa vào tên method để giả định mọi thao tác đều an toàn khi lặp lại.

### 6.2. Vì sao không bật non_idempotent bừa bãi?

Cấu hình:

```nginx
proxy_next_upstream error timeout http_503 non_idempotent;
```

cho phép Nginx xem xét retry các request không idempotent trong một số tình huống mà bình thường sẽ bị chặn. Đây là quyết định có rủi ro cao đối với thanh toán, tạo đơn, gửi email, thay đổi tài khoản hoặc cập nhật có side effect.

Chỉ cân nhắc khi đã có những bảo đảm cần thiết, chẳng hạn **idempotency key**, lưu dấu kết quả xử lý theo mã yêu cầu, transaction và cơ chế chống thực thi trùng. Các bảo đảm đó phải nằm ở ứng dụng và dữ liệu, không thể thay bằng một tham số proxy.

### 6.3. Khi response đã bắt đầu gửi tới client

Nginx chỉ có thể đổi sang upstream khác **nếu chưa gửi dữ liệu response khiến client đã bắt đầu nhận response đó**. Nếu lỗi xảy ra giữa lúc truyền body từ backend A tới client, Nginx không thể thu hồi những byte đã gửi rồi âm thầm ghép body của backend B vào như một response hoàn chỉnh.

Với SSE, WebSocket/tunnel hoặc response streaming, đặc điểm “đã gửi một phần” càng quan trọng. Cấu hình retry cho request đọc thông thường không thể tự động bảo đảm phục hồi một stream đã bắt đầu. Client hoặc ứng dụng có thể cần cơ chế nối lại riêng.

### 6.4. Ảnh hưởng của request buffering

Với request body lớn hoặc streaming upload, `proxy_request_buffering off` có thể làm Nginx gửi body trực tiếp tới upstream khi nhận từ client. Sau khi đã bắt đầu truyền body đi, retry sang server khác có thể không còn thực hiện được. Muốn đánh giá retry của upload, cần xem cả `proxy_request_buffering`, cách đọc body, giao thức phía client và thời điểm dữ liệu đã được gửi.

**Tóm tắt:** giới hạn tries và timeout không giải quyết được vấn đề **exactly-once execution**. Chính sách retry phải dựa trên loại tác vụ và khả năng chống trùng ở backend.

## 7. Phân biệt retry policy với health và cân bằng tải

Giả sử nhóm upstream:

```nginx
upstream orders_pool {
    zone orders_pool 64k;

    server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
}
```

Các tham số hoạt động ở hai tầng khác nhau:

| Cơ chế | Quyết định |
| --- | --- |
| `proxy_next_upstream` | Loại lỗi/status nào cho phép thử peer kế tiếp của **request hiện tại** |
| `proxy_next_upstream_tries` | Số attempts tối đa của **request hiện tại** |
| `proxy_next_upstream_timeout` | Khoảng thời gian tiếp tục thử peer khác của **request hiện tại** |
| `max_fails` | Số unsuccessful attempts được tính theo cơ chế đánh giá peer |
| `fail_timeout` | Cửa sổ tính thất bại và khoảng thời gian peer có thể bị xem là không khả dụng theo passive health |
| `weight` / `least_conn` | Cách chọn peer khi cân bằng tải |
| `max_conns` | Giới hạn số kết nối upstream đang hoạt động tới một peer |

Không đồng nhất `proxy_next_upstream_tries=2` với `max_fails=2`. Một cái giới hạn số attempt **trong một request**; cái còn lại ảnh hưởng trạng thái lựa chọn peer giữa các request.

Nếu server A đang được coi là không khả dụng vì passive health, request mới có thể đi thẳng đến B, dù client chưa từng quan sát retry. Nếu mọi peer đều không đủ điều kiện, việc tăng `tries` không tự tạo thêm capacity.

### 7.1. Không nhầm retry với circuit breaker và queue

Nginx có thể tạm thời tránh một peer sau các lần thất bại theo passive health, nhưng điều đó không tương đương một circuit breaker ứng dụng đầy đủ với rolling error budget, half-open probes hoặc chính sách shedding tinh vi.

Tương tự, không có chỉ thị `proxy_next_upstream_tries` nào tự tạo hàng đợi request khi mọi backend bận. Những tính năng queue phụ thuộc phiên bản/sản phẩm, cấu hình và kiến trúc. Nếu upstream hết khả năng phục vụ, request có thể thất bại chứ không tự động chờ cho đến khi có chỗ.

## 8. Lab có hai backend để kiểm thử retry

### 8.1. Mô hình và điều kiện

Dùng một máy có Nginx, Node.js và curl. Tất cả listener được bind vào `127.0.0.1` để giảm nguy cơ tác động hệ thống thật:

- Nginx: `127.0.0.1:18084`.
- Backend A (primary): `127.0.0.1:3101`.
- Backend B (backup): `127.0.0.1:3102`.
- Hostname thử nghiệm: `retry.lab.test`.

Để dễ diễn giải, backend A chủ động trả 503 hoặc chậm, trong khi backend B trả 200. Nginx dùng peer `backup` để tạo chuỗi ưu tiên A trước B trong điều kiện A sẵn sàng.

### 8.2. Tạo backend thử nghiệm

Tạo file `backends.js` **trong thư mục lab riêng**, không phải trong thư mục dữ liệu module của khóa học:

```javascript
const http = require("node:http");

function createBackend(name, port) {
  const server = http.createServer((req, res) => {
    const chunks = [];

    req.on("data", (chunk) => chunks.push(chunk));
    req.on("end", () => {
      const url = new URL(req.url, "http://localhost");
      const body = Buffer.concat(chunks).toString("utf8");

      console.log(
        name + " " + req.method + " " + url.pathname +
        " bodyBytes=" + Buffer.byteLength(body)
      );

      function respond(status) {
        if (res.destroyed) return;

        res.writeHead(status, {
          "Content-Type": "application/json; charset=utf-8",
          "X-Backend-ID": name
        });
        res.end(JSON.stringify({
          backend: name,
          method: req.method,
          path: url.pathname + url.search,
          status: status,
          body: body
        }));
      }

      // Backend A lỗi theo status, B luôn thành công.
      if (name === "A" && url.pathname === "/unstable") {
        respond(503);
        return;
      }

      // Backend A chậm hơn proxy_read_timeout trong lab.
      if (name === "A" && url.pathname === "/slow") {
        setTimeout(() => respond(200), 2500);
        return;
      }

      // A đóng kết nối khi chưa gửi response header.
      if (name === "A" && url.pathname === "/disconnect") {
        req.socket.destroy();
        return;
      }

      respond(200);
    });
  });

  server.listen(port, "127.0.0.1", () => {
    console.log(name + " listening on 127.0.0.1:" + port);
  });
}

createBackend("A", 3101);
createBackend("B", 3102);
```

Chạy:

```bash
node backends.js
```

Trong terminal khác, kiểm tra trực tiếp:

```bash
curl --noproxy '*' -i 'http://127.0.0.1:3101/health'
curl --noproxy '*' -i 'http://127.0.0.1:3102/health'
curl --noproxy '*' -i 'http://127.0.0.1:3101/unstable'
```

Kết quả mong đợi:

- A `/health`: 200, JSON chứa `backend: A`.
- B `/health`: 200, JSON chứa `backend: B`.
- A `/unstable`: **503** có chủ đích.

Backend mẫu không có xác thực, giới hạn request body hay điều kiện bảo mật production; chỉ chạy loopback cho lab.

### 8.3. Cấu hình Nginx cho hai lượt thử

Xác minh đường dẫn include bằng `sudo nginx -T`. Nếu `/etc/nginx/conf.d/*.conf` được include bên trong `http`, tạo một file lab trong đường dẫn này với hai khối dưới đây; **không** bọc thêm `http { ... }`.

```nginx
upstream retry_lab_pool {
    zone retry_lab_pool 64k;

    # Tắt passive failure counting trong lab để A không bị
    # đánh dấu tạm thời unavailable giữa các phép thử.
    server 127.0.0.1:3101 max_fails=0;
    server 127.0.0.1:3102 backup;
}

server {
    listen 127.0.0.1:18084 default_server;
    server_name retry.lab.test;

    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx ready\n";
    }

    location / {
        proxy_pass http://retry_lab_pool;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "close";

        proxy_request_buffering on;

        proxy_connect_timeout 1s;
        proxy_send_timeout 3s;
        proxy_read_timeout 1s;

        proxy_next_upstream error timeout http_503;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 3s;

        # Chỉ để quan sát trong lab:
        add_header X-Lab-Upstream-Addr $upstream_addr always;
        add_header X-Lab-Upstream-Status $upstream_status always;
    }
}
```

**Tại sao dùng `max_fails=0`?** Backend A cố tình trả 503 trong nhiều lần thử. Việc tắt đếm passive failures tại A trong lab giúp tránh trường hợp A bị tạm thời loại khỏi lựa chọn sau một phép thử và request sau đi thẳng B; lúc đó rất khó phân biệt retry với việc đổi peer ban đầu. Production thường cần đánh giá và bật cơ chế theo dõi lỗi phù hợp, không mặc định dùng `max_fails=0`.

Lưu ý về `backup`: peer B được dùng khi peer primary không thể phục vụ theo quá trình lựa chọn upstream, chẳng hạn khi request đã thử A và gặp điều kiện retry phù hợp. Hành vi cụ thể vẫn chịu phiên bản Nginx và các quy tắc chọn peer.

Vì log/header lab có thể lộ địa chỉ upstream nội bộ, **không đưa các header `X-Lab-Upstream-*` ra Internet trên production**.

Kiểm tra và nạp cấu hình:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

Nếu máy không dùng systemd, dùng `sudo nginx -s reload` khi Nginx đang chạy và có PID/config phù hợp. Không reload khi `nginx -t` báo lỗi.

## 9. Thực nghiệm 1: GET với upstream HTTP 503

### 9.1. Cho phép 2 attempts

Gọi Nginx, không cần DNS công khai:

```bash
curl --noproxy '*' -i \
  --resolve 'retry.lab.test:18084:127.0.0.1' \
  'http://retry.lab.test:18084/unstable'
```

Với cấu hình lab, trình tự dự kiến:

1. Nginx chọn A và gửi `GET /unstable`.
2. A trả 503; vì cấu hình có `http_503`, Nginx được phép thử peer khác.
3. Còn lượt thứ hai và chưa hết 3 giây, Nginx thử B.
4. B trả HTTP 200; Nginx gửi 200 về client.

Phản hồi có thể chứa:

```http
HTTP/1.1 200 OK
X-Backend-ID: B
X-Lab-Upstream-Addr: 127.0.0.1:3101, 127.0.0.1:3102
X-Lab-Upstream-Status: 503, 200
```

Dấu phân tách và việc thể hiện giá trị phụ thuộc tình huống, nên đọc output thật. **Đây là một request từ client nhưng có hai upstream attempts**.

Nếu endpoint GET thực hiện side effect dù tên method là GET, kết luận về an toàn retry vẫn phải xét logic ứng dụng. HTTP chỉ định semantics cho method, nhưng không thể chứng minh backend của bạn không tạo side effect chỉ bằng nhìn cấu hình.

### 9.2. Bỏ http_503 khỏi điều kiện

Đổi dòng thành:

```nginx
proxy_next_upstream error timeout;
```

Chỉ thay dòng này **trong cấu hình lab**, chạy `nginx -t`, reload rồi gọi lại `/unstable`.

Dự kiến lần thử đầu nhận 503 từ A và Nginx **không** retry chỉ vì status 503. Client sẽ thấy 503; B không được thử theo lý do này. Sau đó khôi phục `http_503` để làm các thực nghiệm tiếp theo.

Điều này chứng minh có `tries=2` **không tự biến mọi HTTP error thành điều kiện retry**.

## 10. Thực nghiệm 2: giảm số attempts xuống một

Trong location Nginx của lab, giữ:

```nginx
proxy_next_upstream error timeout http_503;
proxy_next_upstream_timeout 3s;
```

Nhưng thay:

```nginx
proxy_next_upstream_tries 1;
```

Chạy `nginx -t` và reload, sau đó:

```bash
curl --noproxy '*' -i \
  --resolve 'retry.lab.test:18084:127.0.0.1' \
  'http://retry.lab.test:18084/unstable'
```

Dự kiến Nginx dừng sau A và client nhận 503. Dù status 503 phù hợp để retry, **đã dùng hết một attempt**. Nếu ai đó hiểu `tries=1` là “thử lại thêm một lần”, đây là phép thử phản chứng trực tiếp.

Khôi phục:

```nginx
proxy_next_upstream_tries 2;
```

và xác minh `nginx -t` rồi reload trước khi tiếp tục.

## 11. Thực nghiệm 3: timeout ở upstream và thời gian retry

### 11.1. Timeout đọc response lần đầu

A chờ 2,5 giây tại `/slow`, trong khi Nginx cấu hình:

```nginx
proxy_read_timeout 1s;
proxy_next_upstream error timeout http_503;
proxy_next_upstream_tries 2;
proxy_next_upstream_timeout 3s;
```

Gọi:

```bash
curl --noproxy '*' -i \
  --resolve 'retry.lab.test:18084:127.0.0.1' \
  'http://retry.lab.test:18084/slow'
```

Dự kiến Nginx chờ A khoảng 1 giây rồi xảy ra timeout đọc response header. Do đã bật điều kiện `timeout` và vẫn còn ngân sách, Nginx thử B, nhận 200 và gửi về client. Header `X-Lab-Upstream-Status` có thể phản ánh một attempt timeout rồi 200, thường tương ứng `504, 200`.

Lưu ý, A có thể vẫn hoàn thành công việc của nó sau khi Nginx đóng kết nối chờ. Trong lab A chỉ ghi JSON không có side effect; trong ứng dụng thật đây là một nguồn rủi ro xử lý trùng.

### 11.2. Cửa sổ retry ngắn hơn attempt đầu

Bây giờ đổi riêng:

```nginx
proxy_next_upstream_timeout 500ms;
```

và giữ `proxy_read_timeout 1s;`. A mất khoảng một giây mới timeout; đến lúc có thể bắt đầu B, cửa sổ cho phép retry có thể đã hết.

Sau `nginx -t` và reload, thử lại `/slow`. Dự kiến không có attempt thứ hai và client có thể nhận **504 Gateway Timeout** từ lỗi upstream đầu. Đây là ví dụ thực tế cho thấy:

- `tries=2` không bắt buộc Nginx thực hiện đúng hai attempts.
- `proxy_next_upstream_timeout` có thể chặn **việc thử thêm peer** sau khi attempt đầu chậm.
- Thời gian response thực tế không bị cắt cứng tại 500 ms chỉ bởi timeout retry.

Đối chiếu error log và chuỗi `$upstream_addr` để biết có thực sự chuyển sang B hay không. Khôi phục `proxy_next_upstream_timeout 3s;` khi xong.

## 12. Thực nghiệm 4: POST và giới hạn retry vì idempotency

Backend mẫu nhận đầy đủ request body rồi mới trả response. Gửi POST đến endpoint A cố tình trả 503:

```bash
curl --noproxy '*' -i \
  --resolve 'retry.lab.test:18084:127.0.0.1' \
  -H 'Content-Type: application/json' \
  --data '{"order":"LAB-001"}' \
  'http://retry.lab.test:18084/unstable'
```

Với `proxy_next_upstream error timeout http_503;` nhưng **không bật `non_idempotent`**, sau khi POST đã gửi tới A, Nginx thường dừng ở 503 thay vì tự thử lại tại B. Đây là hành vi an toàn hơn cho một request có khả năng tạo side effect.

**Không làm thử nghiệm này với hệ thanh toán hoặc endpoint ghi dữ liệu thật.** Backend lab chỉ phản hồi JSON và không ghi database.

Nếu người học muốn khảo sát `non_idempotent`, chỉ bật trong lab:

```nginx
proxy_next_upstream error timeout http_503 non_idempotent;
```

Sau `nginx -t` và reload, thực hiện lại POST. Nginx có thể thử B; backend log có thể cho thấy cùng request body được gửi qua hai peer. Hãy ghi nhận đó là **một nguy cơ cần quản lý**, không phải một đề xuất cấu hình production.

Khôi phục cấu hình **không có `non_idempotent`** sau thử nghiệm.

## 13. Thực nghiệm 5: lỗi kết nối hoặc header từ upstream

Trong backend lab, A có endpoint `/disconnect` đóng kết nối mà không gửi response header. Kiểm thử:

```bash
curl --noproxy '*' -i \
  --resolve 'retry.lab.test:18084:127.0.0.1' \
  'http://retry.lab.test:18084/disconnect'
```

Nginx có thể ghi thông báo tương tự `upstream prematurely closed connection while reading response header from upstream`. Với điều kiện `error`, Nginx có thể thử B nếu còn budget và chưa gửi response tới client.

Tình huống này khác với response 503 hợp lệ:

- A trả 503: Nginx đã đọc được **response HTTP có mã trạng thái**.
- A đóng socket không gửi header: Nginx gặp **lỗi truyền/đọc response header**.

Hai loại đều có thể retry, nhưng theo **điều kiện khác nhau** trong `proxy_next_upstream`. Vì vậy khi vận hành phải đọc error log, không phân loại mọi 502 là “backend trả 502”.

Nếu cần tạo lỗi kết nối bị từ chối, có thể dừng A trong lab; khi đó B có thể được chọn lại tùy trạng thái upstream và các điều kiện hiện hành. Nhớ khởi động lại backend sau thử nghiệm.

## 14. Ma trận kiểm thử cần ghi nhận

| ID | Điều kiện / cấu hình | Request | Hành vi mong đợi |
| --- | --- | --- | --- |
| T1 | `http_503`, `tries=2`, `timeout=3s` | `GET /unstable` | A 503, thử B và có thể nhận 200 |
| T2 | Không liệt kê `http_503` | `GET /unstable` | A 503, không retry chỉ vì mã này |
| T3 | `http_503`, `tries=1` | `GET /unstable` | Dừng ở A vì hết budget attempts |
| T4 | `read_timeout=1s`, retry window 3s | `GET /slow` | A chậm, thử B nếu điều kiện còn cho phép |
| T5 | `read_timeout=1s`, retry window 500ms | `GET /slow` | Có thể không thử B vì cửa sổ đã hết |
| T6 | Không bật `non_idempotent` | `POST /unstable` | Sau khi gửi tới A, thường không retry POST |
| T7 | Bật `non_idempotent` chỉ trong lab | `POST /unstable` | Có thể retry và làm lặp request ở backend |
| T8 | Có `error` trong điều kiện | `GET /disconnect` | A đóng kết nối, có thể thử B |
| T9 | `proxy_next_upstream off;` | `GET /disconnect` | Không chuyển sang B |
| T10 | Chỉ còn một peer khả dụng | `GET /unstable` | Không tự sinh thêm peer, dù đặt tries lớn |

Trong các phép thử này, từ “có thể” quan trọng vì kết quả còn phụ thuộc trạng thái upstream, phản hồi đã gửi client, cấu hình giữa các lần thử, phiên bản Nginx và thời điểm thực tế.

Với curl, nên **không** thêm `-L` vì `-L` có nghĩa theo **HTTP redirect 3xx từ client**, khác hoàn toàn với retry nội bộ của Nginx. Đừng nhầm trace có hai response 3xx/200 do curl theo Location với hai upstream attempts phía server mà client không nhìn thấy như hai request riêng.

## 15. Đọc log để thấy số lần đã thử thực tế

### 15.1. Format access log dành cho lab

Đặt `log_format` ở ngữ cảnh `http`:

```nginx
log_format retry_lab
    'request="$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time="$request_time"';
```

Trong `server` lab:

```nginx
access_log /var/log/nginx/retry-lab-access.log retry_lab;
```

Giải thích:

| Biến | Ý nghĩa |
| --- | --- |
| `$upstream_addr` | Một hoặc nhiều địa chỉ upstream được Nginx thử |
| `$upstream_status` | Một hoặc nhiều mã trạng thái liên quan tới các upstream attempts |
| `$upstream_connect_time` | Thời gian kết nối tới từng upstream |
| `$upstream_response_time` | Thời gian nhận response từ upstream |
| `$request_time` | Tổng thời gian xử lý client request tại Nginx |
| `$status` | Mã cuối cùng Nginx gửi client |

Khi có nhiều attempts, các biến upstream có thể chứa nhiều giá trị, thường phân cách bằng dấu phẩy cho những attempt trong một nhóm, và có quy tắc biểu diễn khác khi chuyển nhóm. **Không** luôn ép chúng thành đúng một con số.

Một log minh họa:

```text
request="GET /unstable HTTP/1.1" status=200
upstream_addr="127.0.0.1:3101, 127.0.0.1:3102"
upstream_status="503, 200"
```

Nó khác với:

```text
request="POST /unstable HTTP/1.1" status=503
upstream_addr="127.0.0.1:3101"
upstream_status="503"
```

Tuy nhiên, output thực tế luôn là cơ sở xác minh; đây chỉ là ví dụ định dạng.

### 15.2. Error log và thông báo có ích

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/retry-lab-access.log
```

Tìm các thông báo như:

- `connect() failed ... while connecting to upstream`: thất bại khi tạo kết nối.
- `upstream timed out ... while reading response header from upstream`: timeout khi chờ header.
- `upstream prematurely closed connection ...`: phía upstream đóng kết nối sớm.
- `no live upstreams`: nhóm không có peer được Nginx coi là khả dụng tại thời điểm chọn.

Đường dẫn log có thể khác theo gói hoặc container. `nginx -T` in cấu hình đã include và có thể chứa địa chỉ nội bộ hoặc thông tin nhạy cảm; chỉ chia sẻ phần đã loại bỏ bí mật.

### 15.3. Chú ý retry bị che bởi mã cuối cùng

Nếu upstream A trả 503 rồi B trả 200, phía client chỉ thấy **200**. Nếu chỉ theo dõi tỷ lệ 5xx ở client, hệ thống có thể trông ổn dù nội bộ đang retry nhiều, dẫn đến tăng latency và tải.

Nên giám sát cả:

- Số attempt trên mỗi client request.
- Tỷ lệ failover, lỗi kết nối và timeout.
- Độ trễ `$request_time` so với thời gian ở từng upstream.
- Backend nào trả lỗi và backend nào nhận retry.
- Tác động lên DB, message queue, transaction hoặc các thao tác có side effect.

Một tỷ lệ retry tăng nhanh có thể là dấu hiệu backend đang suy giảm trước khi tỷ lệ lỗi cuối cùng lộ ra ở phía client.

## 16. Chọn retry budget theo mục tiêu hệ thống

### 16.1. API đọc, latency thấp

Giả sử API đọc thông thường cần p95 thấp. Có thể bắt đầu từ một chính sách bảo thủ:

```nginx
location /read-api/ {
    proxy_pass http://read_pool;

    proxy_connect_timeout 1s;
    proxy_read_timeout 2s;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 2s;
}
```

Đây là **ví dụ khởi đầu cho lab/đánh giá tải**, không phải cấu hình đảm bảo SLA 2 giây. Chọn timeout thực theo dữ liệu lịch sử, thời gian xử lý bình thường, service-level objective và khả năng phục hồi backend.

Retry có thể giảm lỗi tạm thời nhưng cũng có thể tăng tải ở peer còn sống. Nếu toàn bộ cluster đang quá tải, càng retry nhiều có thể càng làm tình trạng xấu đi.

### 16.2. API ghi dữ liệu

Đối với thanh toán, tạo đơn, gửi email hoặc thay đổi hồ sơ:

- Không mặc nhiên bật `non_idempotent`.
- Xây dựng idempotency key hoặc cơ chế deduplication ở backend.
- Xem xét client timeout và khả năng request đã thực thi dù không nhận response.
- Kiểm thử lỗi giữa chừng, sau commit và lúc response đã được gửi một phần.
- Nếu cần retry ứng dụng, xác định rõ khi nào được retry, tối đa bao nhiêu lần và cách chống thực thi trùng.

Một reverse proxy không thể tự suy ra “request chắc chắn chưa thành công” khi TCP connection thất bại.

### 16.3. Response streaming

Với Server-Sent Events hoặc file tải lớn:

- Retry khi chưa gửi byte response về client đôi khi vẫn có ích.
- Sau khi response đã bắt đầu truyền, Nginx không thể chuyển peer để ghép nối body một cách trong suốt.
- Cơ chế resume của SSE, tải file theo Range hoặc xử lý stream phải do giao thức/ứng dụng hỗ trợ.
- Đừng dùng `proxy_next_upstream_timeout` như một deadline cho một kết nối streaming kéo dài.

### 16.4. Nhiều lớp cùng retry

Sơ đồ sau có thể gây bùng nổ attempts:

```text
Client SDK: tối đa 3 lần gửi request
        |
API Gateway: tối đa 2 upstream attempts
        |
Service A: tối đa 3 lần gọi Service B
        |
Database / dependency
```

Trong kịch bản xấu, một thao tác gốc có thể dẫn đến nhiều lượt gọi ở các tầng bên dưới. Không nhất thiết chính xác `3 × 2 × 3` ở mọi hệ thống, nhưng phép nhân này cho thấy **retry amplification** khi mỗi tầng độc lập thử lại.

Cần thiết kế ngân sách retry end-to-end, timeout ở mỗi tầng, cơ chế backoff và giới hạn tải phù hợp. Trong những hệ thống quan trọng, dùng request ID/trace để theo dõi các attempts và tránh retry trùng lặp không cần thiết.

## 17. Những nhầm lẫn cần tránh

| Nhầm lẫn | Sự thật |
| --- | --- |
| `tries=2` nghĩa retry **thêm** hai lần | Sai: tổng cộng tối đa hai attempts |
| `tries=0` nghĩa không retry | Sai: nó bỏ giới hạn bằng tries; `off` mới là lựa chọn tắt chuyển peer |
| `timeout=2s` bảo đảm request kết thúc trong 2 giây | Sai: nó giới hạn thời gian cho phép chuyển upstream khác |
| Có `tries=3` thì Nginx luôn thử đủ ba server | Sai: chỉ thử thêm khi có lý do, budget và peer phù hợp |
| Mặc định Nginx retry mọi 500/503 | Sai: các status này phải được liệt kê nếu muốn retry theo status |
| HTTP 404 luôn nghĩa upstream chết | Sai: 404 thường là kết quả nghiệp vụ bình thường |
| HTTP 503 từ một backend và timeout đọc header là cùng một lỗi | Sai: một cái là response status, cái kia là lỗi chờ/truyền |
| Retry POST luôn an toàn vì request đã qua proxy | Sai: backend có thể đã thực hiện side effect |
| `max_fails` là giới hạn số lần thử trong một request | Sai: đó là tham số passive health của peer |
| Retry HTTP sẽ nối lại được response streaming đang dở | Sai: Nginx không thu hồi được byte đã gửi client |
| Backend A 503 rồi B 200 nghĩa hệ thống không có lỗi | Sai: lỗi nội bộ có thể bị che bởi response cuối 200 |
| Nhiều lớp retry tự động giúp hệ thống ổn định hơn | Chưa chắc; có thể gây nhân tải, làm quá tải nặng hơn |

## 18. Bài tập vận dụng

### Bài 1 — Đếm attempts

Với ba backend A, B, C và:

```nginx
proxy_next_upstream error timeout http_503;
proxy_next_upstream_tries 2;
```

A trả 503, B trả 503, C đang khỏe. Hãy giải thích số attempts tối đa, backend nào có thể được thử và vì sao request không nhất thiết tới được C.

### Bài 2 — Thời gian retry

Cho:

```nginx
proxy_connect_timeout 1s;
proxy_read_timeout 1s;
proxy_next_upstream_tries 3;
proxy_next_upstream_timeout 500ms;
```

A không gửi response header trong 1 giây. Tại sao dù `tries=3`, Nginx có thể không chọn B? Giải thích vì sao không nên coi 500 ms là deadline tổng cho client request.

### Bài 3 — So sánh HTTP status và lỗi kết nối

Chạy `GET /unstable` và `GET /disconnect` trong lab. Ghi lại:

- Status response cuối phía client.
- Header chẩn đoán upstream attempts.
- Log của backend A/B.
- Thông báo error log nếu có.

Giải thích vì sao `http_503` và `error` là hai điều kiện khác nhau.

### Bài 4 — POST và dữ liệu không được xử lý trùng

Dùng backend lab gửi POST có body đến `/unstable` trong hai cấu hình: không có `non_idempotent` và có `non_idempotent` (chỉ lab). Ghi backend nào nhận request, rồi giải thích tại sao cùng logic không phù hợp để thử ngay trên hệ thanh toán thực.

### Bài 5 — Trạng thái peer và max_fails

Đổi từ `max_fails=0` của lab sang một giá trị dương khi có đủ backend. Tạo vài lần lỗi A và quan sát khi nào request mới có thể đi thẳng B. Phân biệt **failover trong request hiện tại** với **chọn peer ban đầu khác vì peer A đã bị đánh dấu unavailable**.

### Bài 6 — Thiết kế chính sách cho ba workload

Đề xuất chính sách retry cho:

1. Endpoint GET đọc catalog, ưu tiên độ trễ thấp.
2. POST tạo đơn hàng có idempotency key và lưu kết quả theo key.
3. SSE gửi event trong nhiều phút.

Với mỗi workload, nêu điều kiện retry, tries, khoảng thời gian cho retry, mức độ an toàn khi response đã gửi, dữ liệu cần log và rủi ro retry amplification.

### Tiêu chí nghiệm thu

- Phân biệt được `proxy_next_upstream`, `proxy_next_upstream_tries` và `proxy_next_upstream_timeout`.
- Biết `tries=1` nghĩa không còn lượt để chuyển peer, `tries=0` không tự tắt retry.
- Hiểu `proxy_next_upstream_timeout` không phải SLA/deadline tổng.
- Biết vì sao Nginx không retry mọi status mặc định, đặc biệt 503/404.
- Giải thích đúng giới hạn của POST/non-idempotent và response đã gửi một phần.
- Dùng `curl`, log upstream và log backend để xác minh số attempts.
- Phân biệt giới hạn retry với `max_fails`, `fail_timeout`, `max_conns` và load balancing.
- Đề xuất chính sách retry dựa trên mục tiêu latency, năng lực backend và rủi ro side effect.

## 19. Tài liệu tham khảo chính thức

- [NGINX ngx_http_proxy_module — proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream): điều kiện chuyển sang upstream kế tiếp và giới hạn retry cho request.
- [NGINX ngx_http_proxy_module — proxy_next_upstream_tries](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream_tries): giới hạn số attempts.
- [NGINX ngx_http_proxy_module — proxy_next_upstream_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream_timeout): cửa sổ thời gian chuyển peer.
- [NGINX ngx_http_proxy_module — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout): timeout đọc response từ upstream.
- [NGINX ngx_http_proxy_module — proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering): ảnh hưởng của request streaming tới retry.
- [NGINX ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): `upstream`, `server`, `backup`, `max_fails` và `fail_timeout`.
- [NGINX ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): ghi log để theo dõi attempts và kết quả.
- [curl manual](https://curl.se/docs/manpage.html): `-i`, `-v`, `--data`, `--resolve` để tái hiện request.
