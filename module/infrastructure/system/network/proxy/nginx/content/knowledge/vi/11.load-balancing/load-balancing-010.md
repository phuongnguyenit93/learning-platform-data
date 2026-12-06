# Phiên người dùng, sticky session và thiết kế ứng dụng không lưu phiên cục bộ

## 1. Bài toán khi Nginx cân bằng tải cho ứng dụng có đăng nhập

Một ứng dụng web có thể chạy trên nhiều backend giống nhau, trong khi người dùng luôn truy cập qua một tên miền duy nhất:

```text
Trình duyệt
    │
    │ HTTPS + Cookie: session_id=...
    ▼
Nginx reverse proxy
    │
    ├── Request 1 ──> Backend A
    ├── Request 2 ──> Backend B
    └── Request 3 ──> Backend A
                         │
                         └── Dữ liệu phiên có ở đâu?
```

Nếu backend A giữ thông tin đăng nhập hoặc giỏ hàng chỉ trong **bộ nhớ tiến trình của A**, nhưng request tiếp theo đi tới backend B, B có thể không nhận ra người dùng. Người dùng sẽ gặp những hiện tượng khó hiểu: đăng nhập rồi bị đăng xuất, giỏ hàng “mất”, bước tiếp theo của quy trình không tìm thấy dữ liệu hoặc lỗi chỉ xảy ra thỉnh thoảng.

Để giải quyết, có hai hướng cần phân biệt:

1. **Sticky session / session affinity:** cố gắng đưa các request có chung một khóa (địa chỉ IP, cookie hoặc định danh phiên) về cùng backend trong một khoảng điều kiện.
2. **Thiết kế backend không giữ phiên cục bộ (stateless application instances):** mọi backend đều có thể xử lý request hợp lệ vì thông tin cần thiết nằm trong token được xác minh hoặc một kho trạng thái dùng chung.

Hai hướng không loại trừ nhau, nhưng chúng giải quyết **những vấn đề khác nhau**. Sticky session là một chiến lược **định tuyến**. Thiết kế không phụ thuộc phiên cục bộ là một chiến lược **quản lý trạng thái ứng dụng**.

Bài thuộc chương **Cân bằng tải** của module `NETWORK_PROXY_NGINX`. Module hướng tới cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Chủ đề này đặc biệt quan trọng khi ứng dụng cần mở rộng số instance, triển khai rolling update hoặc phục hồi sau sự cố.

**Sau bài học, bạn có thể:**

1. Phân biệt HTTP connection, browser session, server-side session và session affinity.
2. Giải thích vì sao round-robin làm lộ lỗi khi ứng dụng giữ trạng thái riêng trên từng backend.
3. Cấu hình `ip_hash` và `hash` theo cookie trong Nginx HTTP upstream, biết giới hạn của từng lựa chọn.
4. Phân biệt cơ chế có sẵn trong Nginx open-source với một số tính năng sticky nâng cao cần NGINX Plus hoặc module khác.
5. Thiết kế session store dùng chung hoặc token có thể xác minh ở mọi backend.
6. Dự đoán hành vi khi backend lỗi, đổi số node, client đổi IP hoặc cookie không tồn tại.
7. Thực hành kiểm chứng với hai backend dùng bộ đếm riêng, Nginx và `curl`.
8. Đánh giá rủi ro bảo mật và vận hành của phiên, cookie và chiến lược định tuyến.

## 2. Phân biệt HTTP connection, phiên người dùng và nơi lưu trạng thái

Từ “session” được sử dụng trong nhiều tầng hệ thống và dễ gây nhầm lẫn.

| Khái niệm | Bản chất | Có tự bảo đảm về cùng backend? |
|---|---|---|
| TCP/TLS connection | Kết nối mạng giữa hai đầu của một chặng | Không; Nginx có thể sử dụng kết nối upstream khác |
| HTTP/1.1 keep-alive | Tái sử dụng một kết nối HTTP cho nhiều request | Không |
| HTTP/2 connection/stream | Nhiều HTTP request có thể chia sẻ một connection ở phía client | Không |
| Browser session | Trạng thái người dùng theo ngữ nghĩa trình duyệt/ứng dụng | Không |
| Session cookie | Cookie lưu một ID/token để nhận diện phiên | Không, bản thân cookie không chọn backend |
| Server-side session | Dữ liệu đăng nhập/giỏ hàng/trạng thái phía server | Phụ thuộc lưu ở RAM node hay kho dùng chung |
| Sticky session | Quy tắc đưa các request cùng khóa tới cùng backend | Có xu hướng, trong điều kiện mapping/backend ổn định |

Giả sử client thiết lập một kết nối keep-alive tới Nginx. Điều đó **không** đồng nghĩa Nginx sẽ dùng đúng một kết nối tới đúng một backend cho tất cả request của client. Nginx quản lý hai phía độc lập: client → proxy và proxy → upstream.

Tương tự, HTTPS hoặc TLS session resumption chỉ liên quan bảo mật/hiệu năng của kết nối, không tự làm cho một HTTP session được “dính” với backend A.

### Cookie không phải toàn bộ session

Một ứng dụng thường trả:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax

```

Trình duyệt gửi lại:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: sid=RANDOM_OPAQUE_VALUE

```

Có hai cách triển khai:

- **Session ID tham chiếu:** cookie mang ID khó đoán; backend tìm dữ liệu phiên trong kho server-side.
- **Token tự chứa thông tin:** cookie hoặc header mang token được ký/xác minh, chứa claims phù hợp; backend có thể kiểm tra mà không cần tra cứu session store cho mọi request.

Trong cả hai trường hợp, cookie là dữ liệu client mang theo; **phải xác minh** nó ở phía ứng dụng. Nginx dùng cookie làm khóa hash không làm cookie trở thành bằng chứng đăng nhập.

## 3. Khi lưu session trong RAM của mỗi backend gây lỗi

Giả sử ứng dụng có hai instance và mỗi instance dùng một `Map` hoặc in-memory session store riêng:

```text
                              Nginx
                                │
                ┌───────────────┴───────────────┐
                ▼                               ▼
           Backend A                       Backend B
         session["alice"]                 session["alice"]
          = đã đăng nhập                   = KHÔNG CÓ
```

Người dùng đăng nhập qua A; A lưu session. Request tiếp theo được round-robin chuyển sang B; B không có session đó.

| Request | Backend được chọn | Kết quả khi session chỉ ở A |
|---|---|---|
| POST /login | A | A tạo session, trả cookie |
| GET /profile | B | B không thấy session, có thể trả 401 hoặc chuyển về login |
| GET /cart | A | A tìm lại session, có thể thành công |
| GET /checkout | B | B lại không thấy dữ liệu |

Đây là **giả định về ứng dụng**, không phải Nginx ngẫu nhiên xóa cookie. Nginx thường chuyển header `Cookie` theo quy tắc proxy. Vấn đề là **dữ liệu được tra bằng cookie không có ở B**.

Một ứng dụng có thể chỉ hỏng với đường dẫn đòi phiên, trong khi `/healthz` hoặc tài nguyên tĩnh vẫn trả 200. Vì vậy, “Nginx đang phân phối tải tốt” và “chức năng đăng nhập đang đúng” là hai phép kiểm thử khác nhau.

### Tại sao lỗi chỉ xuất hiện sau khi mở rộng hệ thống?

Khi chỉ có một backend, mọi request đều đến cùng bộ nhớ tiến trình. Lỗi thiết kế chưa lộ. Khi tăng thành hai instance, rolling deployment thay pod, restart worker hoặc autoscaling, dữ liệu cục bộ biến mất hoặc không có ở instance mới.

Phương án “chỉ chạy một instance để tránh mất session” có thể che lỗi tạm thời nhưng đánh mất mục tiêu mở rộng và chịu lỗi của nhóm `upstream`.

## 4. Sticky session / session affinity thực chất làm gì?

**Session affinity** là việc chọn backend dựa trên một khóa tương đối ổn định của client hoặc phiên, thay vì phân phối độc lập mỗi request.

```text
Client Alice -- key "alice" --> Nginx hash --> Backend A
Client Alice -- key "alice" --> Nginx hash --> Backend A
Client Bob   -- key "bob"   --> Nginx hash --> Backend B
```

Nếu A có dữ liệu phiên của Alice, routing ổn định giúp những request tiếp theo thường tới lại A. Nhưng một số điều kiện có thể phá vỡ mapping:

- A lỗi, bị đánh dấu `down` hoặc không còn đủ điều kiện.
- Nhóm backend thêm/bớt thành viên hoặc thay thứ tự/trọng số làm kết quả chọn thay đổi.
- Khóa affinity đổi: IP client thay đổi, cookie chưa tồn tại, hết hạn hoặc được rotate.
- Một proxy khác ở phía trước đổi peer address mà Nginx nhìn thấy.
- Có nhiều lớp cân bằng tải áp dụng chiến lược khác nhau.
- Request không thực sự đi qua location/upstream có cấu hình affinity.

Sticky session **không tự sao chép** session từ A sang B, không làm A luôn sống và không phải cơ chế xác thực.

### “Sticky” không nhất thiết là cùng socket

Một người dùng có thể tạo nhiều HTTP connection qua thời gian; với affinity, request của họ vẫn có thể được chọn cùng backend theo khóa. Ngược lại, một connection Nginx–backend có thể được tái sử dụng cho các người dùng khác nhau. **Khóa được dùng khi chọn peer** mới là điều quyết định, không phải giả định “socket đã mở thì gắn với user”.

### Khi nào affinity còn hữu ích?

- Ứng dụng cũ chưa kịp chuyển session ra kho dùng chung.
- Một ứng dụng có cache nóng theo người dùng trên mỗi backend và muốn giảm cache miss.
- Một số luồng tương tác/kết nối dài cần giữ backend trong thời gian hoạt động.
- Triển khai chuyển tiếp có kế hoạch trong lúc cải tiến kiến trúc trạng thái.

Nó có thể là một **giải pháp chuyển tiếp thực dụng**, nhưng không thay thế kế hoạch phục hồi sau khi backend lưu session bị mất.

## 5. ip_hash trong Nginx: affinity theo IP

Trong Nginx HTTP upstream, `ip_hash` là một phương thức chọn server dựa trên địa chỉ IP của client mà Nginx sử dụng:

```nginx
# Trong http:
upstream app_pool {
    ip_hash;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}

server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://app_pool;
        proxy_set_header Host $host;
    }
}
```

Trong điều kiện nhóm không thay đổi và peer khỏe, các request cùng khóa IP thường về cùng backend. Không cần ứng dụng phát cookie route chuyên biệt để dùng `ip_hash`.

### Các điểm yếu của IP affinity

1. **NAT và mạng tập trung:** nhiều người có chung địa chỉ public (mạng công ty, trường học, CGNAT). Họ có thể cùng bị ánh xạ về một backend, gây lệch tải.
2. **IP thay đổi:** thiết bị chuyển Wi-Fi sang di động hoặc qua VPN có thể đổi khóa và đi sang backend khác.
3. **Nginx đứng sau CDN/LB:** Nginx có thể chỉ thấy IP của proxy phía trước; mọi người dùng có thể bị dồn vào một vài node.
4. **Địa chỉ không là danh tính:** IP không xác nhận người dùng đã đăng nhập và có thể đại diện nhiều người.
5. **Node lỗi:** khi backend gắn với IP không khả dụng, request vẫn phải chuyển nơi khác hoặc lỗi; trạng thái RAM không đi theo.

Trong cấu hình `ip_hash` của Nginx, quy tắc xử lý IPv4/IPv6 có chi tiết riêng theo tài liệu upstream; không nên tự cho rằng phép hash luôn dùng toàn bộ IP IPv4 theo một hàm đơn giản của bạn.

### Real IP và ranh giới tin cậy

Nếu Nginx nằm sau một proxy đáng tin, module Real IP có thể thay địa chỉ client Nginx xem là `$remote_addr`:

```nginx
# Chỉ ví dụ nếu 10.0.0.5 thực sự là proxy được tin:
set_real_ip_from 10.0.0.5;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

**Không tin mọi IP** bằng `set_real_ip_from 0.0.0.0/0;` hoặc tin `X-Forwarded-For` tự do từ Internet. Nếu dùng IP để phân phối tải, để giới hạn request hoặc để kiểm soát truy cập, lỗi cấu hình trust còn có thể trở thành vấn đề bảo mật.

Khi backend đã được thiết kế không giữ trạng thái cục bộ, hệ thống thường **không cần `ip_hash` chỉ để giữ đăng nhập**, và có thể cân bằng tải linh hoạt hơn.

## 6. Hash theo cookie: affinity gắn với phiên ứng dụng

Nginx HTTP upstream hỗ trợ chỉ thị **`hash`** để chọn peer dựa trên một khóa, có thể kết hợp với **biến cookie**:

```nginx
# Trong http:
upstream app_pool {
    hash $cookie_demo_sid consistent;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}
```

`$cookie_demo_sid` lấy giá trị cookie có tên `demo_sid` mà client gửi. Nếu request có:

```http
Cookie: demo_sid=alice-session-key
```

thì cùng giá trị khóa thường ánh xạ về cùng backend khi danh sách peer và tình trạng khả dụng ổn định.

**Đây là ứng dụng của `hash` trong Nginx open-source, không phải directive sticky-cookie đặc biệt.** Nginx không tự tạo, ký, xác thực hoặc quay vòng cookie bằng cấu hình hash trên. Cookie cần có cơ chế tạo/kiểm tra ở ứng dụng nếu nó thực sự đại diện một session được xác thực.

### 6.1. Cần xử lý cookie chưa có

Đầu tiên, browser thường chưa có session cookie. Nếu hash chỉ theo `$cookie_demo_sid` thì tất cả request không có cookie đều có **cùng khóa rỗng**, dễ đi vào một backend và gây điểm nóng.

Có thể tạo khóa dự phòng theo request khi không có cookie:

```nginx
# Trong http:
map $cookie_demo_sid $affinity_key {
    ""      $request_id;
    default $cookie_demo_sid;
}

upstream app_pool {
    hash $affinity_key consistent;

    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}
```

Giải thích:

- Request có cookie `demo_sid` sẽ dùng khóa cookie, có xu hướng affinity.
- Request thiếu cookie sẽ dùng `$request_id` riêng cho request đó, tránh dồn tất cả vào một khóa trống.
- `map` tạo biến dựa trên giá trị đầu vào, thường đánh giá khi biến được tham chiếu.
- `consistent` chọn cơ chế consistent hashing để giảm số khóa bị remap khi thành phần nhóm thay đổi, chứ không bảo đảm không bao giờ remap.

**Giới hạn của ví dụ:** một request đầu tiên trước khi có cookie có thể vào backend A; lần sau sau khi được cấp cookie có thể hash sang B. Nếu A tạo session **chỉ trong RAM của A**, B chưa có dữ liệu session dù affinity đã được thiết lập cho các request về sau. Đây là một lý do quan trọng để không dùng “hash cookie” như giải pháp đầy đủ cho lưu session cục bộ.

### 6.2. Cookie hash không phải xác thực

Nếu client tự thay `demo_sid`, Nginx có thể chọn peer khác. Vì vậy:

- Không dùng cookie routing làm bằng chứng quyền hạn.
- Không dựa vào tên/backend đã được chọn để cấp quyền truy cập dữ liệu người dùng.
- Session ID thật phải khó đoán, được tạo và kiểm tra đúng cách; không dùng username đơn thuần làm token xác thực.
- Không ghi cookie session thật vào access log hoặc URL.
- Phải giải quyết đồng thời CSRF, session fixation, hết hạn và hủy phiên theo nhu cầu ứng dụng.

Hash không cho phép client truyền host upstream tùy ý; Nginx vẫn chọn trong **nhóm backend đã khai báo**. Tuy nhiên, dữ liệu khóa không đáng tin có thể làm thay đổi phân phối tải, vì vậy không để người dùng tự quyết định affinity theo cách gây điểm nóng hoặc bypass chính sách.

### 6.3. NGINX Plus và các tính năng sticky nâng cao

Một số tài liệu NGINX mô tả directive như:

```nginx
# Chỉ là minh họa ý tưởng tính năng session persistence
# ở bản NGINX có hỗ trợ phù hợp (ví dụ NGINX Plus).
# KHÔNG sao chép vào Nginx open-source mặc định:
#
# upstream app_pool {
#     server 10.0.0.11:3000;
#     server 10.0.0.12:3000;
#     sticky cookie srv_id expires=1h path=/;
# }
```

Cơ chế `sticky cookie` có thể do chính proxy phát cookie affinity và quản lý ánh xạ; **không phải mặc định có sẵn trong mọi bản Nginx open-source**. NGINX Plus hoặc module bên thứ ba có tính năng và điều kiện dùng khác nhau, tùy phiên bản. Nếu cấu hình không được hỗ trợ, `nginx -t` có thể báo `unknown directive "sticky"`.

Bài này dùng `ip_hash` và `hash` cho các ví dụ có thể áp dụng trong Nginx HTTP upstream thông dụng. Trước khi chọn cách sticky nâng cao, hãy kiểm tra bản Nginx đang chạy, module được build và tài liệu đúng phiên bản.

## 7. Round-robin, ip_hash và cookie hash: nên chọn gì?

| Tiêu chí | Round-robin mặc định | `ip_hash` | `hash` theo cookie |
|---|---|---|---|
| Khóa chọn backend | Trọng số/cơ chế phân phối | IP client Nginx biết | Giá trị cookie/biến chỉ định |
| Cùng user có chắc về một node? | Không | Không chắc nếu IP thay đổi/NAT/proxy | Có xu hướng nếu cookie ổn định và peer khỏe |
| Cần session store chung? | Rất nên có nếu ứng dụng stateful | Vẫn nên có để chịu lỗi | Vẫn nên có để chịu lỗi |
| Client mới chưa có cookie | Phân phối bình thường | Theo IP | Phải có fallback khi khóa cookie trống |
| Ảnh hưởng khi thêm/bớt node | Có thể đổi peer | Có thể đổi mapping | Consistent hash giảm remap, không triệt tiêu |
| Nguy cơ lệch tải | Theo trọng số/workload | NAT/CDN tạo điểm nóng | Một khóa có traffic lớn tạo điểm nóng |
| Chẩn đoán | Quan sát nhiều request | So IP thực và phân phối | So cookie có/không và luật hash, không log token thật |

Không có thuật toán nào biến một ứng dụng lưu dữ liệu trong RAM node thành ứng dụng tự động chịu được mất node. Nếu nghiệp vụ yêu cầu độ tin cậy cao, cần thiết kế trạng thái và failover phù hợp.

### Một phân biệt quan trọng về hiệu năng

Cân bằng đều **số request** khác cân bằng **mức sử dụng tài nguyên**. Một user có nhiều request nặng và khóa cookie ổn định có thể chiếm phần lớn công suất một backend trong khi backend khác gần như nhàn rỗi. Session affinity làm giảm quyền tự do của bộ cân bằng tải; hãy đo CPU, RAM, thời gian xử lý và lỗi theo peer trước khi dùng rộng.

## 8. Backend không lưu phiên cục bộ: ý nghĩa đúng của “stateless”

Trong kiến trúc web, **stateless application instance** nghĩa là một request có thể được xử lý trên bất kỳ instance hợp lệ nào mà không cần dựa vào dữ liệu phiên chỉ tồn tại trong RAM/đĩa riêng của instance trước.

Điều này **không có nghĩa toàn hệ thống không có trạng thái**. Đơn hàng, giỏ hàng, tài khoản và session vẫn có thể tồn tại, nhưng ở một nguồn dữ liệu mà nhiều backend truy cập được hoặc dưới dạng thông tin có thể xác minh an toàn.

```text
                         Nginx
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
          Backend A                  Backend B
       Không giữ session           Không giữ session
          trong RAM                  trong RAM
              │                         │
              └────────────┬────────────┘
                           ▼
               Shared session store
                  / Database / Cache
                           │
                       Session của
                       người dùng
```

Trong mô hình này, người dùng đăng nhập ở A, sau đó request có thể vào B; B đọc/kiểm tra cùng trạng thái chung nên vẫn xử lý được.

Có hai hướng lớn:

1. **Session server-side dùng chung:** cookie giữ ID; backend truy vấn session store chung (ví dụ Redis/database) và lưu trạng thái/các claim cần thiết theo chính sách.
2. **Token được xác minh độc lập:** backend có khóa/cơ chế xác thực phù hợp để kiểm tra token ở mỗi request; chỉ cần truy vấn state chung khi nghiệp vụ đòi hỏi.

Ứng dụng có thể kết hợp hai hướng: ví dụ access token tự chứa với thời hạn ngắn, còn refresh token hoặc quyền thu hồi được lưu trong kho dùng chung.

## 9. Session store dùng chung: cách hoạt động và đánh đổi

Một quy trình ví dụ:

```text
POST /login
Client ──> Nginx ──> Backend A
                         │
                         ├─ Xác thực
                         ├─ Tạo session ID ngẫu nhiên
                         └─ Lưu session vào Redis/DB
Client <── Set-Cookie: sid=...; Secure; HttpOnly; SameSite=Lax

GET /profile
Client ──> Nginx ──> Backend B
                         │
                         ├─ Đọc sid trong Cookie
                         ├─ Tra session store dùng chung
                         └─ Xác minh TTL, user và quyền
Client <── Response
```

Khi backend A bị restart, backend B vẫn có thể xử lý request nếu session store còn dữ liệu và được truy cập an toàn. Khả năng phục hồi khi mất A không phụ thuộc cookie phải route về A.

### 9.1. Thông tin nên lưu trong session store

Tùy ứng dụng, session có thể chứa:

- Session ID ánh xạ tới user ID.
- Thời điểm tạo, thời điểm hết hạn, thời điểm truy cập gần nhất khi cần.
- Thông tin xác thực đã kiểm tra hoặc phiên bản quyền nếu thiết kế yêu cầu.
- Trạng thái tạm thời nhỏ, có lifecycle rõ ràng.

Không nên biến session store thành nơi giữ mọi đối tượng nghiệp vụ không có giới hạn, blob upload lớn hoặc dữ liệu cần giao dịch phức tạp nếu một database phù hợp hơn. Giỏ hàng có thể nằm trong DB dùng chung và được truy cập bằng user/session ID, thay vì lưu hoàn toàn trong RAM của một instance.

### 9.2. TTL, thu hồi và đăng xuất

Session có thể cần thời hạn sống (TTL) và cơ chế hết hạn khi không hoạt động. Khi người dùng logout hoặc đổi mật khẩu, hệ thống có thể cần hủy hoặc vô hiệu hóa session. Nếu lưu trong kho chung, backend có thể kiểm tra phiên bản/trạng thái đó nhất quán hơn giữa các node.

Nhưng phải phân biệt **xóa cookie trên trình duyệt** với **thu hồi session phía server**. Để đăng xuất có hiệu lực ngay, cần thiết kế cách backend xác minh session đã bị thu hồi, không chỉ dựa vào việc client tự ngừng gửi cookie.

### 9.3. Shared store cũng có thể là điểm lỗi

Nếu cả A và B phụ thuộc Redis/DB chung, store mất kết nối có thể khiến cả hai backend không xử lý được request cần session. Vì vậy cần cân nhắc:

- Replication/failover, backup và thời gian phục hồi của kho.
- TTL và memory eviction policy để không làm mất session bất ngờ.
- Kết nối an toàn, xác thực với store và phạm vi mạng truy cập.
- Độ trễ thêm của việc đọc session và chiến lược cache hợp lý.
- Xử lý tình trạng store chậm/lỗi theo nguyên tắc **fail closed** cho các thao tác yêu cầu xác thực.

**Stateless backend làm giảm phụ thuộc vào từng instance**, không loại bỏ toàn bộ phụ thuộc dữ liệu chung của hệ thống.

## 10. Token tự chứa và JWT: không có session store có đủ an toàn không?

Một ứng dụng có thể cung cấp token được ký và cho các backend tự xác minh chữ ký, thời hạn và claims.

```text
Client mang access token
          │
          ▼
       Nginx
          │
     Backend A / B
          │
          ├─ Xác minh chữ ký
          ├─ Kiểm tra exp, iss, aud và quyền
          └─ Xử lý request
```

Với access token được thiết kế đúng, backend A/B không cần đọc một session object trong RAM của node cũ. Đây là một cách giảm state theo request. Tuy nhiên:

- **JWT không tự mã hóa nội dung**; payload thông thường có thể bị đọc bởi người cầm token. Không đặt bí mật không cần thiết vào claims.
- Phải xác minh thuật toán ký, khóa tin cậy, `exp`, `nbf`, issuer, audience và claims quyền theo chính sách.
- Token bị đánh cắp vẫn có thể được sử dụng tới khi hết hạn hoặc bị thu hồi theo cơ chế được thiết kế.
- Logout ngay lập tức, thu hồi token, refresh-token rotation hoặc thay đổi quyền có thể **cần shared state**.
- Token mang quá nhiều thông tin có thể bị lỗi thời trước khi hết hạn.
- Không ghi access token vào URL, access log hoặc chỗ có thể bị rò rỉ.

**JWT không phải cách mặc định tốt hơn session ID**. Việc dùng server-side session ID hay token phải dựa trên yêu cầu thu hồi, bảo mật, độ trễ, cách tích hợp ứng dụng và vận hành.

### Cookie bảo mật không phụ thuộc sticky hay stateless

Với cookie xác thực, cần cân nhắc:

| Thuộc tính/cơ chế | Mục đích |
|---|---|
| `Secure` | Chỉ gửi cookie qua kết nối bảo mật phù hợp |
| `HttpOnly` | Hạn chế truy cập cookie từ JavaScript phía trình duyệt |
| `SameSite` | Kiểm soát một phần tình huống gửi cookie cross-site; không tự thay mọi bảo vệ CSRF |
| `Path`, `Domain` | Giới hạn phạm vi gửi cookie |
| Expiration/Max-Age | Giới hạn thời hạn cookie trình duyệt |
| Rotation sau đăng nhập | Giảm nguy cơ session fixation |
| TTL và revoke phía backend | Điều khiển vòng đời session thật |
| CSRF token/chính sách origin | Bảo vệ thao tác thay đổi dữ liệu theo mô hình ứng dụng |

Một cookie session có tên giống nhau không đảm bảo nội dung hợp lệ. Nginx định tuyến theo giá trị cookie không có khả năng xác minh chữ ký hoặc quyền của ứng dụng trừ khi có lớp/module xác thực được thiết kế riêng.

## 11. Sticky session khi backend lỗi, restart hoặc được mở rộng

Xét trạng thái ban đầu:

```text
Session của Alice nằm trong RAM Backend A
Alice -> Nginx affinity -> A
```

Nếu A dừng đột ngột:

```text
Alice -> Nginx -> A (lỗi)
                └─ Có thể thử B nếu điều kiện proxy cho phép

Backend B: không có session của Alice
```

Ngay cả khi Nginx chuyển request thành công tới B, ứng dụng có thể trả 401/403 hoặc tạo phiên mới vì B không có dữ liệu. Điều này cho thấy **failover kết nối thành công** và **phục hồi trải nghiệm người dùng** không phải cùng một điều.

### 11.1. Consistent hash chỉ giảm số khóa đổi backend

`hash $cookie_demo_sid consistent;` hữu ích để giảm số khóa bị ánh xạ lại khi thêm/bớt peer, nhưng:

- Những khóa bị remap vẫn có thể mất session trong RAM node cũ.
- Nếu node chủ sở hữu khóa không khả dụng, mapping có thể chuyển sang node khác.
- Khi node cũ trở lại, mapping có thể lại đổi.
- Một node mới không tự tải session từ node cũ.

Không nên gọi consistent hashing là replication hoặc backup.

### 11.2. Rolling deployment và autoscaling

Trong môi trường container/Kubernetes, instance có thể được thay thế thường xuyên:

- Deployment tạo pod mới, rồi hạ pod cũ.
- Autoscaler bổ sung/bớt số replica.
- Một node host gặp lỗi; pod được chạy ở nơi khác.

Nếu session lưu RAM, các thao tác này có thể làm người dùng mất phiên ngay cả khi liveness/readiness check không thấy lỗi logic. Cần:

1. Lưu session ngoài vòng đời từng pod/instance hoặc dùng token kiểm chứng được trên mọi node.
2. Cho backend hoàn tất request đang chạy khi shutdown nếu có thể.
3. Điều phối readiness và drain hợp lý, không gửi request mới tới instance không sẵn sàng.
4. Kiểm chứng trải nghiệm đăng nhập/giỏ hàng qua một đợt rollout, không chỉ kiểm tra `/healthz`.

### 11.3. Connection dài là một vấn đề khác

WebSocket hoặc HTTP streaming có thể giữ một **kết nối/stream** gắn với backend cụ thể trong thời gian dài. Sticky ở bước chọn peer không tự đồng bộ các trạng thái chat, subscription hoặc message giữa nhiều backend.

Để gửi tin nhắn tới người dùng bất kể họ đang nối với node nào, hệ thống thường cần message broker/pub-sub hoặc lớp trạng thái chung. Việc Nginx cân bằng kết nối không bảo đảm mọi node đều biết room membership hoặc message của node khác.

## 12. Lab: nhìn thấy bộ đếm phiên cục bộ bị phân tán

Lab dưới đây dùng **hai backend Node.js** giữ bộ đếm riêng trong RAM và một Nginx đứng trước. Mục tiêu không phải tạo hệ thống session an toàn; nó chỉ tái hiện lỗi thường gặp khi **thông tin phiên có trên một node nhưng không có ở node khác**.

Mô hình:

```text
curl (Cookie: demo_sid=alice)
          │
          ▼
 Nginx 127.0.0.1:18080
          │
          ├─ /rr/      -> upstream lab_rr      -> A hoặc B
          └─ /sticky/  -> upstream lab_affinity -> hash theo cookie
                                                   │
                                        ┌──────────┴──────────┐
                                        ▼                     ▼
                                  Node A :19001         Node B :19002
                                  RAM counters          RAM counters
```

Các địa chỉ loopback và cổng chỉ là ví dụ. Nếu dùng Nginx trong container, `127.0.0.1` trong container **không tự trỏ đến host**; cần đổi địa chỉ theo mạng thực tế. Lab này giả định backend và Nginx chạy trong cùng network namespace.

### 12.1. Khởi chạy backend A và B

Mở hai terminal trong môi trường Linux có Node.js. Chạy **cùng một chương trình**, thay biến môi trường khi khởi động.

Terminal A:

```bash
BACKEND_ID=A PORT=19001 node -e '
const http = require("http");
const id = process.env.BACKEND_ID;
const port = Number(process.env.PORT);
const counts = new Map();

http.createServer((req, res) => {
  const cookie = req.headers.cookie || "";
  const match = /(?:^|;\s*)demo_sid=([^;]*)/.exec(cookie);
  const sid = match ? match[1] : "(missing)";
  const key = req.url.split("?")[0] + "|" + sid;
  const next = (counts.get(key) || 0) + 1;
  counts.set(key, next);

  res.writeHead(200, { "Content-Type": "application/json" });
  res.end(JSON.stringify({
    backend: id, path: req.url, sid: sid, localCount: next
  }) + "\n");
}).listen(port, "127.0.0.1", () => {
  console.log(id + " listening on " + port);
});
'
```

Terminal B chạy chương trình giống hệt nhưng đổi hai biến:

```bash
BACKEND_ID=B PORT=19002 node -e '
const http = require("http");
const id = process.env.BACKEND_ID;
const port = Number(process.env.PORT);
const counts = new Map();

http.createServer((req, res) => {
  const cookie = req.headers.cookie || "";
  const match = /(?:^|;\s*)demo_sid=([^;]*)/.exec(cookie);
  const sid = match ? match[1] : "(missing)";
  const key = req.url.split("?")[0] + "|" + sid;
  const next = (counts.get(key) || 0) + 1;
  counts.set(key, next);

  res.writeHead(200, { "Content-Type": "application/json" });
  res.end(JSON.stringify({
    backend: id, path: req.url, sid: sid, localCount: next
  }) + "\n");
}).listen(port, "127.0.0.1", () => {
  console.log(id + " listening on " + port);
});
'
```

Giải thích:

- Mỗi tiến trình có một `Map` **nằm trong RAM riêng**, không chia sẻ với tiến trình còn lại.
- Khóa bộ đếm gồm **đường dẫn URI** và giá trị cookie `demo_sid`.
- Khi request tới A, chỉ bộ đếm A tăng. Khi request tới B, chỉ bộ đếm B tăng.
- Nếu dừng/restart A, toàn bộ bộ đếm A mất.
- Cookie `demo_sid=alice` là **nhãn giả lập** do client tự gửi, không phải session ID xác thực, không dùng trong production.

Có thể kiểm tra từng backend trực tiếp:

```bash
curl -sS -H 'Cookie: demo_sid=alice' \
  http://127.0.0.1:19001/rr/counter

curl -sS -H 'Cookie: demo_sid=alice' \
  http://127.0.0.1:19002/rr/counter
```

Hai bộ đếm độc lập. Để quan sát từ giá trị khởi đầu rõ ràng, bạn có thể restart cả hai tiến trình trước phần thử nghiệm qua Nginx. Không cần lưu chương trình vào một file riêng cho bài tập này.

### 12.2. Cấu hình Nginx cho hai chiến lược

Đặt các khối `map`, `upstream` và `server` sau **trong ngữ cảnh `http`** của Nginx. Nếu file cấu hình của bạn đã được include từ `http` (ví dụ một file trong `/etc/nginx/conf.d/`), không lồng thêm một khối `http` khác.

```nginx
# Khách chưa có cookie dùng khóa riêng cho từng request.
map $cookie_demo_sid $affinity_key {
    ""      $request_id;
    default $cookie_demo_sid;
}

# Luồng mặc định dùng weighted round-robin trọng số 1:1.
upstream lab_rr {
    server 127.0.0.1:19001;
    server 127.0.0.1:19002;
}

# Luồng có affinity dùng khóa cookie.
upstream lab_affinity {
    hash $affinity_key consistent;

    server 127.0.0.1:19001;
    server 127.0.0.1:19002;
}

server {
    listen 127.0.0.1:18080;
    server_name session.test;

    location /rr/ {
        proxy_pass http://lab_rr;
        proxy_set_header Host $host;
    }

    location /sticky/ {
        proxy_pass http://lab_affinity;
        proxy_set_header Host $host;
    }
}
```

Cả hai upstream đều dùng các backend giống nhau. Điểm khác biệt **chỉ là cơ chế chọn peer**: `lab_rr` dùng mặc định, còn `lab_affinity` dùng `hash` theo `$affinity_key`.

`proxy_pass` **không có phần URI phía sau tên upstream**, nên backend nhận đường dẫn `/rr/counter` hoặc `/sticky/counter` như client gửi trong trường hợp không có rewrite. Backend trong lab xử lý cả hai vì nó không phụ thuộc một route cố định.

Kiểm tra cấu hình và listener:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19001|:19002'
```

**Chỉ reload nếu `nginx -t` thành công**. Nếu các cổng đã được sử dụng, thay chúng đồng bộ ở Node và Nginx. Không thử ghi đè cấu hình Nginx production.

### 12.3. Đối chứng: round-robin với cùng cookie

```bash
for i in $(seq 1 10); do
  curl -sS -H 'Host: session.test' \
    -H 'Cookie: demo_sid=alice' \
    'http://127.0.0.1:18080/rr/counter'
done
```

Response ví dụ:

```json
{"backend":"A","path":"/rr/counter","sid":"alice","localCount":1}
```

hoặc:

```json
{"backend":"B","path":"/rr/counter","sid":"alice","localCount":1}
```

Ở round-robin, nhiều request với **cùng một cookie** có thể được phân phối đến A và B. Bộ đếm `localCount` tăng **riêng trên từng node**, nên có thể thấy “đếm lại từ 1” khi chuyển backend. Đây là một mô phỏng đơn giản của lỗi session cục bộ.

**Không kỳ vọng A/B luân phiên chính xác ở từng request.** Nginx có thể có nhiều worker, retry và tình trạng peer, nên kết quả cần xem ở mức thống kê đủ số request.

### 12.4. Thử hash theo cookie

```bash
for i in $(seq 1 10); do
  curl -sS -H 'Host: session.test' \
    -H 'Cookie: demo_sid=alice' \
    'http://127.0.0.1:18080/sticky/counter'
done
```

Với cùng khóa cookie, backend đang khỏe và danh sách upstream không đổi, các response **thường có cùng backend**; `localCount` của `/sticky/counter` tăng theo số lượt đến node đó.

Thử cookie khác:

```bash
for sid in alice bob carol dave erin; do
  curl -sS -H 'Host: session.test' \
    -H "Cookie: demo_sid=$sid" \
    'http://127.0.0.1:18080/sticky/counter'
done
```

Một số khóa có thể hash vào cùng backend. **Không bảo đảm** năm giá trị cookie khác nhau sẽ chia đều 50/50. Hash giữ tính quyết định theo khóa, không tạo một lời hứa tỷ lệ chính xác trong tập ít khóa.

### 12.5. Request không mang cookie

```bash
for i in $(seq 1 10); do
  curl -sS -H 'Host: session.test' \
    'http://127.0.0.1:18080/sticky/counter'
done
```

Do `map` dùng `$request_id` khi không có `demo_sid`, những request thiếu cookie không dùng chung khóa rỗng. Chúng có thể được phân phối tới các backend khác nhau, dù không có nghĩa cân bằng tuyệt đối.

Lưu ý: backend sẽ trả `sid="(missing)"` vì không có cookie. Đừng diễn giải hành vi demo đó thành session hợp lệ hay khả năng xác thực ẩn danh.

### 12.6. Khi backend bị dừng

Trong môi trường lab, có thể dừng tiến trình backend A hoặc B bằng `Ctrl+C` tại terminal tương ứng rồi gửi lại các request. Tùy peer nào sở hữu khóa, cấu hình retry, tình trạng mạng và cơ chế phát hiện lỗi thụ động, bạn có thể thấy một số request lỗi hoặc được chuyển sang peer còn sống.

Khi một khóa buộc chuyển sang backend khác, bộ đếm tại peer mới **không có trạng thái RAM của peer cũ**. Restart backend cũ sẽ làm bộ đếm riêng của nó bắt đầu lại.

Quan sát này quan trọng hơn việc cố ép một chuỗi lựa chọn cố định: **sticky routing không đồng nghĩa session HA**.

Sau lab, dừng các tiến trình Node bằng `Ctrl+C` và gỡ riêng cấu hình thử nghiệm theo quy trình quản lý môi trường. Không chạy thử phá hỏng backend production.

## 13. Thiết kế lại lab thành backend không giữ session cục bộ

Trong lab trước, mỗi backend lưu `counts` trong `Map` riêng. Để chuyển thành mô hình không phụ thuộc instance, hãy thay nơi lưu:

```text
Trước:
Backend A -> Map A
Backend B -> Map B

Sau:
Backend A ──┐
            ├──> Session store / Database chung
Backend B ──┘
```

Khi đó thuật toán round-robin có thể hoạt động mà người dùng không mất state giữa A và B, giả sử cả hai backend truy cập được store và mọi phiên được xác minh giống nhau.

### 13.1. Pseudocode khái niệm

```text
function handleRequest(request):
    sid = readCookie(request, "sid")
    session = sharedStore.get("session:" + sid)

    if session is missing or expired:
        return HTTP 401

    authorize(session.user, request.action)

    result = performOperationUsingSharedData(session.user, request)
    return HTTP 200 with result
```

Pseudocode cố tình giản lược các bước tạo/xác minh session ID, quản lý mật mã và chống tấn công. Trong ứng dụng thật:

- Không tin một `sid` tự chọn mà chưa xác minh.
- Không cho phép truy cập không xác thực chỉ vì khóa tồn tại với định dạng hợp lệ.
- Kiểm soát hết hạn, session rotation, thu hồi và phân quyền.
- Tránh race condition khi hai request đồng thời cập nhật cùng một giỏ hàng hoặc bộ đếm; dùng giao dịch/atomic operations khi cần.

### 13.2. Trạng thái nào nên dùng chung?

| Loại dữ liệu | Hướng lưu phù hợp thường gặp |
|---|---|
| Session đăng nhập | Shared session store hoặc token xác minh được ở mọi backend |
| Giỏ hàng/đơn hàng | Database dùng chung với giao dịch đúng |
| File upload cần tồn tại sau restart | Object storage/dịch vụ lưu trữ chia sẻ hoặc luồng ghi bền vững |
| Cache có thể mất | Cache riêng node hoặc cache chung tùy chiến lược |
| Request ID, tracing | Metadata theo request được tạo/truyền có kiểm soát |
| Cấu hình/secret | Cơ chế phân phối cấu hình và secret được quản lý |
| Trạng thái WebSocket room | Pub/sub hoặc kho trạng thái/message bus chia sẻ khi cần |

Không phải **mọi biến trong tiến trình đều bị cấm** khi gọi backend stateless. Bộ nhớ cache tạm hoặc kết nối pool cục bộ vẫn hợp lý, miễn mất dữ liệu cục bộ **không làm sai nghiệp vụ hoặc làm phiên không thể phục hồi**.

## 14. Quy trình chuyển ứng dụng stateful sang stateless

Một lộ trình chuyển đổi thực dụng có thể gồm:

1. **Kiểm kê trạng thái phiên:** tìm nơi ứng dụng lưu login, giỏ hàng, dữ liệu wizard nhiều bước, CSRF state, WebSocket subscription và các cache ảnh hưởng tính đúng đắn.
2. **Phân loại trạng thái:** dữ liệu nào có thể tính lại, dữ liệu nào cần bền vững và dữ liệu nào chỉ dùng trong một request.
3. **Chọn nguồn chung:** ví dụ database/shared session store có yêu cầu về TTL, bảo mật, độ trễ và khả năng phục hồi rõ ràng.
4. **Đồng bộ triển khai:** mọi backend sử dụng cùng schema/cách đọc cookie/token và cùng chính sách session.
5. **Xử lý cập nhật đồng thời:** dùng transaction, compare-and-set hoặc atomic operation khi nhiều backend cùng cập nhật dữ liệu người dùng.
6. **Kiểm thử từ nhiều backend:** cố tình gửi các request của cùng user luân phiên qua A/B, xác nhận dữ liệu vẫn đúng.
7. **Thử failure:** restart một node trong lúc người dùng đang đăng nhập; xác nhận phiên vẫn dùng được hoặc trả lỗi có kiểm soát.
8. **Giảm dần sticky:** nếu trước đó bắt buộc sticky vì RAM cục bộ, chuyển về round-robin/least_conn khi đã chứng minh tất cả backend tương đương.
9. **Giám sát:** đo latency của store, lỗi xác thực, session miss, retry và mức sử dụng tài nguyên.

Chỉ đổi `ip_hash` thành round-robin **không đủ** để gọi việc chuyển đổi thành công. Phải sửa nguồn dữ liệu và kiểm thử nghiệp vụ thật.

### Phương án chuyển tiếp không cần cắt ngay tất cả affinity

Nếu ứng dụng có nhiều thành phần stateful, có thể giữ affinity như lớp giảm rủi ro trong giai đoạn chuyển đổi, đồng thời đưa dần session ra kho chung. Nhưng cần tránh cảm giác an toàn giả: khi node lỗi đột ngột, người dùng vẫn có thể mất dữ liệu chưa chuyển.

Cần đặt mốc đánh giá rõ: phần nào còn phụ thuộc RAM, phần nào đã có thử nghiệm cross-node, và khi nào có thể bỏ sticky.

## 15. Cân bằng tải, cache, rate limit và bảo mật theo user

### 15.1. Proxy cache có thể làm sai phạm vi người dùng

Nginx có `proxy_cache` để giảm request tới backend. Nếu một response **cá nhân hóa** bị cache bằng một khóa chung chỉ dựa trên URI, người dùng khác có nguy cơ nhìn thấy dữ liệu không thuộc về mình.

Bất kể dùng sticky hay stateless, phải thiết kế cache đúng mức cá nhân hóa và header chính sách (ví dụ `Cache-Control: private`/`no-store` khi phù hợp). **Sticky không biến một cache response công khai thành cache an toàn cho dữ liệu người dùng.**

### 15.2. Giới hạn lưu lượng theo IP hay theo phiên?

`limit_req` có thể dùng khóa IP như `$binary_remote_addr`. Nhưng đằng sau CDN/proxy/NAT, nhiều user có thể chia sẻ địa chỉ, hoặc Nginx chỉ thấy IP peer của proxy nếu Real IP chưa được cấu hình tin cậy.

Giới hạn theo user/session ở lớp ứng dụng cần dựa vào **danh tính đã xác thực**, không phải cookie tùy ý do client tự chọn. Nginx không tự xác thực một cookie chỉ vì đưa nó vào khóa `hash`.

### 15.3. HTTPS và cookie Secure

Một kiến trúc phổ biến:

```text
Client --HTTPS--> Nginx --HTTP nội bộ--> Backend A/B
```

Cookie `Secure` cần được đặt để trình duyệt chỉ gửi qua kết nối bảo mật theo quy tắc. Backend cần biết scheme public nếu sinh redirect hoặc cookie dựa trên HTTPS; khi TLS termination ở Nginx hoặc CDN, phải thiết kế `X-Forwarded-Proto`/`Forwarded` và trusted proxies nhất quán.

Nginx cũng có thể proxy HTTPS tới backend. Mức bảo mật của từng hop cần được thiết kế riêng; phân phối tải không tự bảo vệ cookie khỏi mọi hình thức nghe lén nếu đường truyền nội bộ không được kiểm soát.

### 15.4. Không ghi session ID thật vào log

Access log phục vụ điều tra backend nào nhận request. Không cần ghi nguyên `Cookie`, `Authorization` hoặc session token.

Ví dụ log format **không lộ session ID**:

```nginx
# Trong http:
log_format affinity_diag
    '$remote_addr "$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';
```

Trong `server`:

```nginx
access_log /var/log/nginx/affinity_diag.log affinity_diag;
```

Nếu cần chẩn đoán một trường hợp cụ thể, có thể tạo ID tương quan ngẫu nhiên cho request và liên kết hai phía bằng tracing/log đã được kiểm soát. Không vì tiện debug mà lưu token xác thực nhạy cảm vào log tập trung.

## 16. Chẩn đoán mất phiên và lệch tải

Khi người dùng nói “cứ vài lần bấm lại bị đăng xuất”, hãy điều tra từng lớp thay vì chỉ nhìn status 401.

| Hiện tượng | Khả năng | Kiểm tra có ích |
|---|---|---|
| Đăng nhập thành công rồi request sau trả 401 | Session chỉ có ở backend nhận login | So backend A/B, nơi lưu session và cookie |
| Chỉ lỗi khi chạy nhiều replica | Trạng thái cục bộ không chia sẻ | Kiểm thử direct A/B cùng một session |
| Cùng cookie lúc vào A lúc vào B | Round-robin hoặc khóa sticky thay đổi | `nginx -T`, location/upstream, cookie có/không |
| Tất cả user bị dồn vào một backend | `ip_hash` sau NAT/CDN, khóa cookie rỗng hoặc hash khóa cố định | IP Nginx thấy, phân phối khóa, log upstream |
| Khi A chết, request chuyển B nhưng người dùng mất phiên | Sticky không sao chép state | Shared session store/token, thử failover |
| Restart backend làm mất giỏ hàng | Lưu dữ liệu trong RAM/đĩa instance | Database/object storage dùng chung |
| Một số người dùng lỗi sau rollout | Mapping thay do số pod/backend đổi | Thời điểm rollout, affinity, session store |
| Session cookie không được gửi | `Secure`/`SameSite`/`Domain`/`Path`, CORS hoặc khác scheme | Devtools client, header Cookie và Set-Cookie |
| Cùng ID nhưng app báo phiên hết hạn | TTL, clock skew, rotation, revoke hoặc store eviction | Session store metrics, log ứng dụng |
| HTTP 502/504 xen kẽ | Một backend không khỏe hoặc lỗi mạng | `$upstream_addr`, error log, status upstream |
| WebSocket disconnect khi deploy | Kết nối gắn với node bị dừng | Graceful shutdown, reconnect, shared messaging |

### Quy trình kỹ thuật theo thứ tự

**Bước 1 — Xác nhận request đi qua đúng cấu hình.** Dùng:

```bash
sudo nginx -t
sudo nginx -T
```

Tìm đúng `server`/`location`/`proxy_pass` và tên upstream. Một regex location được chọn thay prefix thông thường có thể dùng upstream không có sticky dù route bạn đang đọc đã cấu hình affinity.

**Bước 2 — Xác nhận phiên tại client.** Cookie có xuất hiện trên request sau login không? Attribute `Secure`, `SameSite`, `Path`, `Domain` có phù hợp scheme, hostname và route thực tế không?

**Bước 3 — Xem backend nào đã xử lý từng request.** Log `$upstream_addr` và `$upstream_status`, kết hợp request ID tương quan, tránh log token session thật.

**Bước 4 — Kiểm tra nơi lưu trạng thái.** Backend A/B có session store chung không? Có một bản dữ liệu cục bộ chỉ A biết không? TTL và dữ liệu có nhất quán không?

**Bước 5 — Kiểm tra ranh giới trust.** Nếu dùng `ip_hash`, Nginx có thấy IP client hay IP proxy? Nếu dùng cookie hash, cookie có bị thiếu, đổi hoặc bị client thao túng không?

**Bước 6 — Thử failure và scale.** Dừng một backend trong môi trường test; thêm/bớt peer; quan sát người dùng có mất session hay không. Không cần phá backend production để chứng minh giả thuyết.

### Cảnh giác với retry

Nginx có thể dùng `proxy_next_upstream` để thử peer khác trong một số điều kiện. Một request chuyển sang backend khỏe khác **không bảo đảm session cục bộ sẽ có sẵn** ở đó. Với `POST` có tác dụng phụ, retry còn phải xét nguy cơ thực hiện nghiệp vụ hai lần và tính idempotency.

## 17. Bài tập tự kiểm tra

### Bài 1 — Session và connection

Một trình duyệt gửi năm request qua một TCP keepalive connection đến Nginx. Có chắc cả năm request cùng đến backend A không?

**Đáp án:** không. Client connection đến Nginx và upstream connection là hai chặng độc lập; Nginx chọn peer theo upstream và thuật toán phù hợp cho từng request cần proxy.

### Bài 2 — Lỗi login khi dùng round-robin

A giữ session của Alice trong RAM; B không có. A trả cookie session cho Alice sau login. Nginx chọn B cho `GET /profile`.

**Đáp án:** B có thể không tìm thấy session và trả 401/chuyển login. Cookie vẫn được gửi nhưng session tương ứng không có ở B. Giải pháp bền vững là shared session store/token xác minh trên mọi backend, không chỉ đổi thuật toán.

### Bài 3 — ip_hash sau CDN

Nginx thấy 10.000 user đến qua một IP của CDN. Khi dùng `ip_hash`, hệ quả nào dễ xuất hiện?

**Đáp án:** nhiều request có thể hash về cùng backend vì Nginx dùng IP của proxy phía trước. Cần cấu hình trusted proxy/Real IP đúng hoặc chọn chiến lược khác.

### Bài 4 — Cookie thiếu trong hash

Có:

```nginx
upstream pool {
    hash $cookie_demo_sid consistent;
    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}
```

Nếu nhiều request **không có** cookie `demo_sid`, chuyện gì dễ xảy ra?

**Đáp án:** chúng cùng có khóa rỗng, nên có thể bị dồn vào một peer. Cần thiết kế fallback cho request chưa có cookie, ví dụ dùng `map` kết hợp một khóa theo request.

### Bài 5 — Consistent hash có giữ session khi node lỗi?

A có session cục bộ, client hash về A. A chết. Consistent hashing sẽ tự copy session sang B không?

**Đáp án:** không. Nó chỉ giúp quyết định ánh xạ khóa sang peer, không lưu hay replicate dữ liệu phiên.

### Bài 6 — Store dùng chung và logout

Ứng dụng dùng cookie chứa session ID, A và B tra cùng một store. Người dùng đăng xuất và session bị thu hồi trong store. Vì sao B cũng có thể từ chối session đó?

**Đáp án:** vì cả A/B dùng chung nguồn xác minh session và nhận được trạng thái đã hết hạn/thu hồi. Cần triển khai TTL/revoke đúng cách; xóa cookie ở browser đơn thuần không thay mọi logic backend.

### Bài 7 — JWT có phải luôn không cần trạng thái?

Một backend xác minh JWT access token cục bộ. Người dùng đổi mật khẩu và muốn mọi token cũ hết hiệu lực ngay. Có thể vẫn cần shared state không?

**Đáp án:** có. Thu hồi ngay, token version hoặc denylist có thể cần kho trạng thái chung. JWT tự chứa không tự cung cấp cơ chế revoke tức thì.

### Bài 8 — Lệch tải theo user

Một user có 80% traffic và cookie hash cố định tới A; nhiều user khác rải sang B. Dù số user trên A ít hơn, A có thể quá tải không?

**Đáp án:** có. Affinity theo khóa không bảo đảm chia đều CPU hoặc chi phí xử lý. Cần quan sát tải và cân nhắc stateless backend để phân phối linh hoạt hơn.

### Bài 9 — Session và WebSocket

Một client WebSocket đã được gắn với A. A bị restart; Nginx sẽ tự chuyển một WebSocket connection đang mở sang B mà không gián đoạn không?

**Đáp án:** không. Kết nối đang mở thường bị gián đoạn; client cần cơ chế reconnect và ứng dụng cần shared state/message bus nếu dữ liệu phải tiếp tục xuyên node.

### Bài 10 — Chọn chiến lược triển khai

Ứng dụng mới có hai backend và dùng shared session store, mọi instance có cùng logic xác thực. Có cần sticky session chỉ để người dùng không bị mất đăng nhập không?

**Đáp án:** thường không cần. Nếu session store hoạt động đúng, mỗi backend có thể xác minh request; round-robin hoặc least_conn có thể là lựa chọn đơn giản và linh hoạt hơn. Vẫn phải kiểm tra dữ liệu nghiệp vụ khác có phụ thuộc một node không.

## 18. Checklist thiết kế và tổng kết

Khi chuẩn bị chạy nhiều backend sau Nginx, hãy tự kiểm tra:

- **Dữ liệu phiên:** user/session/cart có nằm trong RAM từng backend không? Nếu node restart, dữ liệu nào mất?
- **Khả năng thay thế:** A và B có xử lý được cùng request với cùng kết quả nghiệp vụ không?
- **Thuật toán:** cần round-robin, least_conn hay affinity theo khóa? Khóa có ổn định và phân phối tốt không?
- **Ranh giới tin cậy:** IP từ Real IP có đúng nguồn không? Cookie có được ứng dụng xác minh không?
- **Failover:** nếu peer bị lỗi, liệu request đến peer khác còn session và dữ liệu cần thiết không?
- **Mở rộng/rollout:** thêm/bớt instance có ảnh hưởng mapping, đăng nhập hoặc kết nối dài không?
- **Tính an toàn:** session cookie có `Secure`, `HttpOnly`, `SameSite` phù hợp? Có TTL, rotation, revoke và bảo vệ CSRF?
- **Quan sát:** có log upstream, metric session miss và theo dõi lỗi theo peer mà không lộ token?
- **Đường dữ liệu chung:** session store có HA, TTL, giám sát, bảo mật và xử lý race condition phù hợp không?

**Kết luận quan trọng:**

1. Sticky session là **cơ chế chọn backend**, không phải nơi lưu session.
2. `ip_hash` sử dụng IP client Nginx xác định; `hash` có thể dùng cookie, nhưng cần xử lý cookie thiếu và rủi ro lệch tải.
3. Consistent hashing giúp giảm lượng khóa bị đổi peer khi topology thay đổi, **không sao chép session**.
4. Backend không giữ session cục bộ giúp request có thể đi tới bất kỳ instance khỏe nào; trạng thái nghiệp vụ có thể vẫn nằm trong database/store chung.
5. Một ứng dụng chịu lỗi cần quản lý **session, cookie, data consistency, failover và rolling deployment** cùng nhau, không chỉ chỉnh một dòng trong upstream.

Tài liệu chính thức và tài liệu giao thức nên đối chiếu khi triển khai:

- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): `upstream`, `ip_hash`, `hash`, `weight` và nhóm backend.
- [Nginx — HTTP load balancing](https://nginx.org/en/docs/http/load_balancing.html): các thuật toán phân phối request.
- [Nginx — ngx_http_map_module](https://nginx.org/en/docs/http/ngx_http_map_module.html): dùng `map` để tạo khóa route theo cookie.
- [Nginx — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): cách khôi phục IP client từ proxy được tin cậy.
- [NGINX Plus — HTTP load balancing/session persistence](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-load-balancer/): các khả năng session persistence theo phiên bản và sản phẩm.
- [MDN — HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): vòng đời cookie và các thuộc tính bảo vệ.

Khi ứng dụng có nhiều instance, câu hỏi quan trọng nhất không phải “làm sao luôn đưa Alice về A”, mà là **“nếu A mất ngay lúc này, B có đủ thông tin và quyền truy cập để tiếp tục phục vụ Alice đúng cách hay không?”**. Trả lời được câu hỏi đó mới tạo nền tảng cân bằng tải ổn định và khả năng mở rộng thực sự.
