# Gián đoạn đăng nhập hoặc cấp token trên diện rộng

## 1. Mục tiêu ứng phó

Khi nhiều ứng dụng cùng không đăng nhập được hoặc không lấy được token, Keycloak trở thành một điểm ảnh hưởng lớn tới hoạt động của tổ chức. Tuy nhiên, lỗi có thể xuất phát từ DNS, chứng chỉ, proxy, database, directory, một thay đổi client hoặc retry của chính các ứng dụng. Restart toàn bộ cụm trước khi phân loại có thể làm mất bằng chứng và tăng tải lên những phụ thuộc đang quá tải.

Bài học xây dựng quy trình nhận diện, hạn chế tác động, khoanh vùng và phục hồi cho gián đoạn diện rộng. Nội dung áp dụng cho nền tảng Keycloak nói chung, độc lập với ngôn ngữ hoặc framework của các ứng dụng tích hợp.

Sau bài học, người học có thể:

- Xác định phạm vi ảnh hưởng theo realm, client, grant, vùng mạng và nhóm người dùng.
- Phân biệt lỗi đăng nhập, cấp token và xác minh token ở API.
- Đọc đúng health check, metrics, log và kết quả thử đầu cuối.
- Hạn chế retry storm, hàng đợi và tác vụ cạnh tranh tài nguyên.
- Chọn biện pháp phục hồi dựa trên nguyên nhân và kiểm chứng trước khi mở lại tải.

Không có một bộ timeout, số replica hoặc pool size đúng cho mọi hệ thống. Các quyết định phải dựa trên topology, phiên bản, khả năng phụ thuộc và baseline đã đo. Ví dụ trong bài là mô hình phân tích, không phải lệnh thay đổi production tự động.

## 2. Định nghĩa đúng “diện rộng”

Trước khi coi toàn bộ Keycloak đã ngừng hoạt động, lập ma trận ảnh hưởng:

| Chiều phân loại | Câu hỏi |
| --- | --- |
| Realm | Tất cả realm hay một realm? |
| Client | Mọi ứng dụng hay nhóm client vừa thay cấu hình? |
| Luồng | Login mới, refresh, client credentials hay token exchange? |
| Người dùng | User cục bộ, LDAP, broker hay một nhóm tài khoản? |
| Vị trí | Mọi vùng mạng, một datacenter hay một nhà cung cấp đường truyền? |
| Node | Mọi replica hay một số node? |
| Thời điểm | Lỗi liên tục, theo chu kỳ hay chỉ tại đỉnh tải? |
| Đường truy cập | URL công khai, backend nội bộ hay một ingress cụ thể? |

Các kết quả phân loại có ý nghĩa khác nhau:

- User cục bộ login được nhưng LDAP user không được: tập trung vào federation và phụ thuộc liên quan.
- Client credentials hoạt động nhưng Authorization Code lỗi ở callback: chưa có cơ sở kết luận toàn bộ token service ngừng hoạt động.
- Token endpoint cấp thành công nhưng API trả `401`: cần kiểm tra issuer, audience, chữ ký, JWKS và cấu hình API.
- Chỉ client vừa triển khai nhận `invalid_client`: kiểm tra credentials và cấu hình ứng dụng trước khi restart Keycloak.
- Lỗi từ nhiều client/realm đồng thời kèm database latency tăng: khả năng một phụ thuộc chung cao hơn.

Phạm vi phải được cập nhật khi có bằng chứng mới. Đừng để nhãn sự cố ban đầu giới hạn điều tra.

## 3. Chia luồng thành các chặng quan sát được

```mermaid
flowchart LR
    U[Người dùng hoặc client] --> D[DNS và TLS]
    D --> P[Proxy / WAF / Load balancer]
    P --> K[Keycloak]
    K --> B[Database]
    K --> C[Cluster và cache]
    K --> L[LDAP / IdP / SMTP khi luồng cần]
    K --> T[Token hoặc assertion]
    T --> A[Ứng dụng / API xác minh]
```

Các điểm kiểm tra điển hình:

```text
Discovery
    -> authorization request
        -> xác thực người dùng và MFA/required actions
            -> callback
                -> token request
                    -> ứng dụng tạo phiên
                        -> API chấp nhận token
```

Refresh và client credentials có đường ngắn hơn nhưng vẫn phụ thuộc các thành phần chung. Một probe discovery thành công chỉ chứng minh endpoint đó trả lời, không chứng minh mọi chặng login hoặc grant đều hoàn tất.

OIDC endpoints và metadata được Keycloak công bố theo realm. Đối chiếu endpoint thực tế với issuer và context path của môi trường. [Các endpoint OIDC của Keycloak](https://www.keycloak.org/securing-apps/oidc-layers)

## 4. Phản ứng ban đầu và giữ ổn định hệ thống

Những việc nên tiến hành ngay khi có gián đoạn đáng kể:

1. Chỉ định người điều phối và kênh trao đổi vận hành.
2. Ghi thời điểm bắt đầu ảnh hưởng, phạm vi đã biết và thay đổi gần nhất.
3. Tạm dừng các triển khai/cấu hình không cần thiết để giảm biến động.
4. Giữ log, metrics và trạng thái các node trước khi thực hiện thay đổi lớn.
5. Xác định đường quản trị và quan sát còn sử dụng được.
6. Giảm tải không thiết yếu hoặc retry bất thường nếu có bằng chứng.
7. Dùng một tập probe nhỏ để xác minh và theo dõi kết quả.

Nếu có dấu hiệu tấn công hoặc thay đổi trái phép, mở thêm nhánh điều tra an ninh. Không mặc định mọi đỉnh tải là tấn công; một đợt triển khai client hoặc lịch refresh đồng bộ cũng có thể tạo biểu hiện tương tự.

Không nới MFA, kiểm tra chữ ký, audience hay TLS để làm dashboard xanh. Phục hồi khả dụng cần giữ các ràng buộc danh tính; chế độ “chấp nhận mọi token khi Keycloak lỗi” có thể biến gián đoạn thành mất kiểm soát truy cập.

## 5. Thu thập một bộ bằng chứng tối thiểu

| Bằng chứng | Mục đích |
| --- | --- |
| Timestamp kèm timezone | Liên kết các nguồn log |
| Realm, client và grant | Phân biệt nhánh giao thức |
| Endpoint và HTTP method | Xác định chặng thất bại |
| HTTP status và mã lỗi OAuth đã làm sạch | Phân loại phản hồi |
| Proxy upstream status, timeout và thời gian xử lý | Biết proxy hay backend phát lỗi |
| Node/replica và version | Tìm sai lệch hoặc thay đổi triển khai |
| Tải request, độ trễ và số request đang chờ | Nhận diện quá tải |
| Database và phụ thuộc liên quan | Tìm nút thắt dùng chung |
| Thay đổi gần nhất | Tạo giả thuyết có thể kiểm chứng |

Không cần thu access token, refresh token, authorization code, client secret hoặc mật khẩu người dùng để lập bộ dữ liệu ban đầu. Khi chia sẻ HAR/trace, loại bỏ cả query, header và body nhạy cảm; che một ô password trên ảnh không làm sạch toàn bộ trace.

Đọc lỗi ở đúng nguồn. `502` do proxy, timeout từ client và JSON `invalid_grant` từ token endpoint là các bằng chứng khác nhau dù người dùng đều thấy “login thất bại”.

## 6. Đọc health check đúng mục đích

### 6.1. Startup, liveness và readiness

Keycloak có các endpoint health khi được bật, gồm `/health/started`, `/health/live`, `/health/ready` và tổng hợp `/health`. Management port mặc định trong hướng dẫn hiện hành là `9000`, nhưng deployment có thể thay đổi port, path và TLS. [Health checks của Keycloak](https://www.keycloak.org/observability/health)

| Loại kiểm tra | Câu hỏi chính |
| --- | --- |
| Startup | Tiến trình đã đạt trạng thái khởi động theo probe chưa? |
| Liveness | Tiến trình có đang sống theo tiêu chí kiểm tra không? |
| Readiness | Instance có nên nhận request mới không? |
| Thử đầu cuối | Luồng nghiệp vụ cụ thể có hoàn tất được không? |

Không dùng readiness thất bại làm lý do restart mọi instance theo cùng một vòng lặp. Một database chậm có thể làm nhiều node không sẵn sàng; restart chúng đồng thời không làm database khỏe hơn và có thể gây thêm kết nối/cold cache.

Một port đã mở cũng chưa chứng minh server đã hoàn tất khởi tạo. Kiểm tra readiness và trạng thái initialization thay vì chỉ thử TCP.

### 6.2. Ví dụ kiểm tra chỉ đọc

Từ nguồn giám sát nội bộ được phép, với URL và TLS đúng của môi trường:

```bash
curl --head --fail --max-time 5 \
  'https://keycloak-management.internal:9000/health/ready'
```

Đây là ví dụ, không phải URL mặc định phải có trong hệ thống. Container Keycloak có thể không chứa sẵn công cụ HTTP; chạy probe từ môi trường giám sát phù hợp thay vì cài thêm công cụ vào mọi container đang xử lý sự cố.

Không công khai management endpoints chỉ để việc kiểm tra thuận tiện hơn. Giữ network policy và xác thực mTLS/TLS theo thiết kế.

### 6.3. Health xanh chưa bao phủ mọi phụ thuộc

Xem danh sách check thực sự có trong response và cấu hình bật của phiên bản. Một trạng thái `UP` không tự chứng minh LDAP, SMTP, IdP bên ngoài và mọi flow/client đều hoạt động.

Cần có synthetic transaction riêng cho những luồng quan trọng. Health của từng node và tỷ lệ login thành công là hai góc nhìn bổ sung, không thay thế nhau.

## 7. Phân loại lỗi HTTP và OAuth

| Dấu hiệu | Hướng kiểm tra ban đầu |
| --- | --- |
| Không phân giải DNS | DNS record, resolver, thay đổi domain và phạm vi mạng |
| TLS handshake/certificate lỗi | Hạn certificate, chain, hostname, trust và TLS termination |
| `502`/`504` từ proxy | Upstream reachability, timeout và trạng thái backend |
| `503` | Node không ready, overload/load shedding hoặc thành phần trung gian |
| `429` | Rate limit ở lớp phát sinh phản hồi |
| `invalid_client` | Client ID, realm, client authentication và credentials |
| `unauthorized_client` | Grant/flow không được phép theo cấu hình |
| `invalid_grant` | Code/refresh, PKCE, phiên, thời hạn và replay theo giao dịch |
| Redirect loop | Hostname, callback, cookie, proxy hoặc phiên ứng dụng |
| Token được cấp nhưng API từ chối | Xác minh token và hợp đồng issuer/audience/khóa/quyền tại API |

Không coi toàn bộ `4xx` là lỗi hạ tầng, cũng không loại bỏ toàn bộ `4xx` khỏi đánh giá ảnh hưởng. Một thay đổi cấu hình sai trên hàng trăm client có thể tạo nhiều `invalid_client`; người dùng vẫn bị gián đoạn dù HTTP server đang phục vụ được.

Theo dõi đồng thời lỗi kỹ thuật của nền tảng và tỷ lệ hoàn tất hành trình người dùng. Phân loại lỗi giúp chọn hành động, không làm giảm mức nghiêm trọng bằng cách đổi mẫu số thống kê.

## 8. Khoanh vùng nguyên nhân theo nhóm

### 8.1. DNS, TLS, proxy và hostname

Kiểm tra từ nhiều vị trí đại diện và đối chiếu frontend URL với đường backend. Một URL nội bộ trả lời không chứng minh đường công khai hoạt động; một lỗi chỉ ngoài internet có thể nằm trước Keycloak.

Kiểm tra các thay đổi certificate, forwarding headers, context path, routing và WAF. Proxy phải xử lý đúng TLS termination và các header mà Keycloak tin cậy. Không bỏ xác minh certificate hoặc chấp nhận header bên ngoài tùy ý để giải quyết nhanh. [Reverse proxy của Keycloak](https://www.keycloak.org/server/reverseproxy)

Nếu request chưa xuất hiện tại Keycloak, ưu tiên lớp trước nó. Nếu proxy trả timeout nhưng backend hoàn tất muộn, cần xem latency/hàng đợi và khả năng client đã retry.

### 8.2. Database

Database là phụ thuộc chung cho dữ liệu user, client, realm và trạng thái theo chế độ triển khai. Xem độ trễ, lỗi kết nối, số kết nối dùng/chờ, transaction/lock, tài nguyên và trạng thái primary/failover.

Đặt câu hỏi cụ thể:

- Keycloak không mở được kết nối hay mở được nhưng truy vấn chậm?
- Có thay đổi database endpoint, TLS hoặc credentials không?
- Có tác vụ backup, migration, báo cáo hoặc sync cạnh tranh không?
- Có giới hạn kết nối bị chạm khi thêm replica không?
- Database failover đã hoàn tất và các bên dùng đã đi tới endpoint đúng chưa?

Cấu hình pool phải phù hợp khả năng database, không chỉ khả năng mỗi node Keycloak. [Cấu hình database của Keycloak](https://www.keycloak.org/server/db)

Một cách kiểm tra ngân sách kết nối:

```text
Số replica × giới hạn pool mỗi replica
+ kết nối của tác vụ khác
+ phần dự phòng vận hành
<= ngân sách kết nối database đã được thiết kế
```

Đây là kiểm tra năng lực, không thay cho số liệu kết nối đang dùng. Scale thêm Keycloak có thể làm tăng cạnh tranh ở database nếu nút thắt nằm ở đó.

### 8.3. Cluster, cache và phiên

Nếu lỗi thay đổi theo node hoặc xảy ra giữa các bước login, kiểm tra membership, kết nối liên node, cấu hình triển khai và mô hình lưu phiên của phiên bản.

Keycloak có lớp cache và trạng thái được dùng trong môi trường nhiều node; cách dùng database/cache phụ thuộc tính năng và phiên bản. Không đổi transport, chế độ session hoặc chuyển sang cấu hình dành cho development như một thao tác thử tùy tiện giữa sự cố. [Distributed caches của Keycloak](https://www.keycloak.org/server/caching)

Trước khi xóa cache hoặc restart diện rộng, xác định trạng thái nào nằm ở đâu và tác động tới authentication sessions, phiên user, action tokens và tải database. Cache lạnh có thể làm phụ thuộc phải phục vụ nhiều đọc hơn trong lúc đã suy yếu.

### 8.4. LDAP, IdP bên ngoài, SMTP và yếu tố xác thực

So sánh một user cục bộ thử nghiệm với user thuộc nguồn bị ảnh hưởng. Kiểm tra latency, TLS, bind/authentication, giới hạn và lỗi tại nguồn đó.

SMTP thường ảnh hưởng các luồng cần email như verify/reset hơn là mọi lần cấp token. LDAP hoặc broker có thể ảnh hưởng nhóm user cụ thể. Phân loại theo nguồn giúp tránh tác động toàn bộ realm khi chỉ một phụ thuộc bị lỗi.

Không tự chuyển user sang mật khẩu cục bộ hoặc bỏ MFA để “đi vòng” phụ thuộc nếu mô hình đó chưa được thiết kế. Một phương án khẩn cấp phải giữ rõ danh tính, quyền và audit.

### 8.5. Thay đổi cấu hình hoặc phiên bản

Đối chiếu thời điểm bắt đầu lỗi với deployment, import cấu hình, client secret rotation, flow binding, key/certificate, thay đổi TTL hoặc policy.

Nếu có node mới/cũ cùng hoạt động, xác định chúng có được phép tương thích trong kiểu rolling update của phiên bản đó không. Không giả định cùng major version thì mọi tổ hợp đều an toàn.

Rollback binary sau migration database có thể không được hỗ trợ. Đọc upgrading guide và đánh giá trạng thái/schema/backup trước khi chọn phương án quay lui. [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html)

## 9. Nhận diện và chặn retry storm

### 9.1. Tải logic khác số lần gửi request

Giả sử có 1.000 thao tác logic mỗi giây và trung bình mỗi thao tác tạo bốn lần thử. Hệ thống phải xử lý khoảng 4.000 request mỗi giây, chưa tính nhiều lớp cùng retry hoặc luồng phát sinh phụ.

```text
Lưu lượng thực tế
≈ thao tác logic × số lần thử trung bình
```

Nếu client, gateway và service phía sau đều retry độc lập, số lần thử có thể khuếch đại mạnh hơn dự kiến. Timeout dài giữ request cũ còn chờ trong khi request mới đã tới.

Dấu hiệu:

- Request rate tăng sau khi latency tăng, dù số người dùng không tăng tương ứng.
- Nhiều request giống nhau từ cùng client trong khoảng ngắn.
- Refresh đồng bộ theo chu kỳ hoặc ngay sau một đợt restart ứng dụng.
- Backend tiếp tục làm việc cho request mà client đã timeout.

### 9.2. Retry theo loại thao tác và lỗi

| Tình huống | Nguyên tắc |
| --- | --- |
| Lỗi tạm thời được nhận diện | Có thể retry hữu hạn với backoff và jitter theo chính sách |
| `invalid_client`/`unauthorized_client` | Sửa cấu hình; retry cùng dữ liệu thường không giúp |
| Authorization code đã gửi nhưng không rõ kết quả | Không retry mù vì code có vòng đời một lần |
| Refresh token rotation | Phải xét việc token cũ đã được tiêu thụ và response có bị mất không |
| Luồng người dùng | Tránh vòng redirect/login vô hạn |
| Quá tải | Giảm offered load; retry tức thời chỉ làm tải cao hơn |

Bật retry không phải một thay đổi vô hại. Cần giới hạn tổng số lần, thời gian và lớp chịu trách nhiệm retry. Với dữ liệu dùng một lần, thiết kế cách phục hồi giao dịch phù hợp thay vì coi mọi POST là thao tác lặp an toàn.

### 9.3. Hạn chế tác động

Có thể giảm các tác vụ nền không thiết yếu, điều chỉnh rate limit có phạm vi, yêu cầu client ngừng retry lỗi cấu hình và phân tán thời điểm refresh theo thiết kế được hỗ trợ.

Không giảm lỗi bằng cách tạo token giả, kéo dài chấp nhận token hết hạn hoặc bỏ kiểm tra trạng thái cần thiết tại API. Nếu một API đang dùng token hợp lệ với xác minh cục bộ, hành vi tiếp tục phục vụ theo hợp đồng hiện có khác với việc thay đổi chính sách để chấp nhận token không hợp lệ.

## 10. Load shedding và hàng đợi

Keycloak có tùy chọn `http-max-queued-requests` để giới hạn request đang chờ; request vượt giới hạn nhận `503` theo hướng dẫn hiện hành. Lớp cân bằng tải cũng cần cơ chế bảo vệ phù hợp. [Load shedding trong cấu hình production](https://www.keycloak.org/server/configuration-production)

Giới hạn cần được chọn từ latency và năng lực đo được. Hàng đợi rất dài không tạo thêm năng lực xử lý; nó có thể khiến nhiều request hết hạn trước khi được phục vụ.

Ví dụ phân tích đơn giản:

```text
Nếu một node xử lý ổn định khoảng 200 request/giây,
1.000 request đang chờ đã tương ứng khoảng 5 giây xử lý,
chưa tính thời gian phục vụ riêng và biến động tải.
```

Đây là ước lượng để hiểu hàng đợi, không phải giá trị cấu hình khuyến nghị. Tải có nhiều loại request và chi phí không đồng đều.

Phản hồi sớm cho tải vượt khả năng có thể giúp hệ thống phục hồi tốt hơn giữ vô hạn mọi request. Tuy nhiên, `503` do load shedding vẫn là tác động tới người dùng; phải theo dõi tỷ lệ từ chối và giảm nguyên nhân gây quá tải, không chỉ làm queue ngắn lại.

## 11. Metrics và quan sát phục vụ quyết định

Keycloak có metrics trên management interface khi được bật. Tên metric, label và histogram cần được đối chiếu theo phiên bản, không chép dashboard cũ rồi giả định mọi truy vấn vẫn đúng. [Cấu hình metrics của Keycloak](https://www.keycloak.org/observability/configuration-metrics)

Nhóm tín hiệu hữu ích:

| Nhóm | Cần xem |
| --- | --- |
| Hành trình | Login mới, refresh và machine token hoàn tất bao nhiêu? |
| HTTP | Request rate, status, độ trễ theo endpoint và node |
| Tài nguyên | CPU, bộ nhớ, giới hạn container và số lần restart |
| Database | Kết nối, chờ pool, latency và lỗi |
| Cluster/cache | Membership, lỗi liên node, cache miss/eviction phù hợp topology |
| Phụ thuộc | LDAP/IdP/SMTP latency, timeout và lỗi |
| Client | Tỷ lệ lỗi theo client/grant nhưng tránh label quá nhiều hoặc lộ dữ liệu |
| Phục hồi | Offered load, queue và tỷ lệ thành công khi mở tải lại |

Không chỉ nhìn CPU. Một node CPU thấp nhưng chờ database hoặc LDAP vẫn có thể khiến người dùng timeout. CPU cao cũng chưa chỉ ra nguyên nhân nếu retry đang tạo tải gấp nhiều lần nhu cầu thực.

Trong sự cố, tăng log có mục tiêu và thời hạn. TRACE toàn hệ thống dưới tải cao có thể tăng chi phí và làm lộ dữ liệu. Giữ correlation ID và metadata đã được làm sạch thay vì credentials.

## 12. Chọn biện pháp phục hồi theo bằng chứng

| Nguyên nhân đã có bằng chứng | Biện pháp cần đánh giá | Điều phải kiểm chứng |
| --- | --- | --- |
| Proxy/routing sai sau thay đổi | Sửa hoặc quay lui cấu hình mạng có phạm vi | Public path, TLS, callback và upstream đúng |
| Một replica lỗi/cấu hình lệch | Drain node, sửa rồi đưa lại theo giai đoạn | Các node còn lại đủ sức và node sửa có readiness/luồng đúng |
| Database quá tải | Giảm tải không thiết yếu, xử lý truy vấn/khóa/năng lực theo đội DB | Pool và latency phục hồi, không tạo connection storm |
| LDAP/IdP chậm | Giới hạn retry, xử lý phụ thuộc và thông báo phạm vi user | Login của nguồn đó hoạt động lại |
| Client credentials sai hàng loạt | Sửa secret reference/cấu hình hiệu lực | Mọi replica client nạp đúng dữ liệu |
| Quá tải do retry | Hạn chế retry, backoff/jitter và load shedding phù hợp | Offered load và queue giảm bền vững |
| Thay đổi flow/policy sai | Khôi phục cấu hình đã xác minh | Không bỏ MFA/required actions ngoài chủ định |
| Nâng cấp không thành công | Thực hiện recovery/quay lui được hỗ trợ theo trạng thái DB | Schema, dữ liệu, phiên và client tương thích |

Thay đổi một nguyên nhân chính mỗi lần khi điều kiện cho phép và ghi kết quả trước/sau. Nếu tình huống buộc phải thực hiện nhiều biện pháp đồng thời để ngăn tác động, ghi rõ khả năng kết luận nguyên nhân còn bị hạn chế.

Không restart tất cả node theo thói quen. Nếu cần restart, dùng kế hoạch giữ capacity, readiness và thứ tự phù hợp topology; chờ bằng chứng node đã ổn định trước khi tiếp tục. Không áp dụng rolling restart như một bảo đảm mặc định khi database hoặc cấu hình dùng chung đang hỏng.

## 13. Kiểm chứng phục hồi bằng nhiều luồng

### 13.1. Bộ smoke test có phạm vi

| Phép thử | Điều chứng minh |
| --- | --- |
| Discovery từ vị trí người dùng | DNS/TLS/public endpoint đúng |
| Login mới user cục bộ | Browser flow và token exchange cơ bản hoạt động |
| Login có MFA | Bước bổ sung vẫn được thực thi |
| User LDAP/broker nếu dùng | Phụ thuộc danh tính liên quan đã phục hồi |
| Refresh từ phiên hợp lệ | Luồng duy trì phiên hoạt động theo chính sách |
| Client credentials thử nghiệm | Machine-to-machine issuance hoạt động |
| API nhận token mới | Cấp token và xác minh phía tiêu thụ liên thông |
| Logout phù hợp | Phiên và đường điều hướng không bị hỏng sau sửa |
| Từ chối credentials/token sai | Biện pháp phục hồi không làm yếu kiểm tra bảo mật |

Dùng dữ liệu và tài khoản thử nghiệm với tần suất nhỏ. Smoke test không phải bài load test giữa lúc hệ thống đang hồi phục.

### 13.2. Kiểm tra theo node và phạm vi ảnh hưởng

Lấy mẫu trên các node/vùng/realm/client đại diện, qua đường truy cập thật. Một lần login thành công trên máy quản trị nội bộ không chứng minh người dùng ngoài internet hoặc client ở vùng khác đã phục hồi.

Theo dõi trong một khoảng phù hợp với chu kỳ đã gây lỗi: đỉnh refresh, idle connection, lịch sync hoặc tác vụ nền. Không kết thúc sự cố ngay sau một mẫu xanh nếu triệu chứng ban đầu có tính chu kỳ.

### 13.3. Mở tải dần

Khi tăng traffic hoặc mở lại tác vụ, quan sát queue, latency, lỗi và database. Nếu dấu hiệu xấu xuất hiện, có tiêu chí dừng/giảm tải rõ ràng.

Không đưa toàn bộ client vào một lần retry đồng bộ ngay khi dịch vụ trở lại. Quá trình phục hồi cũng có thể gây đỉnh tải mới nếu backlog cùng dồn tới.

## 14. Quay lui, dữ liệu và phiên

Một thay đổi cấu hình có thể quay lui riêng, nhưng một bản nâng cấp có migration database cần quy trình khác. Xác định rõ đang quay lui artifact, cấu hình, schema hay dữ liệu.

Khôi phục backup có thể làm mất thay đổi hợp lệ phát sinh sau mốc backup, bao gồm credentials, role, client và phiên theo mô hình lưu trữ. Cần đánh giá RPO, tính toàn vẹn và những bí mật đã bị thay sau mốc đó; không vô tình đưa secret/khóa không còn tin cậy trở lại.

Với nhiều site/cluster, chỉ dùng phương án failover đã được thiết kế và thử nghiệm cho phiên bản/topology đó. Không ghép tạm hai cụm vào cùng dữ liệu hoặc đổi cluster identity giữa sự cố để tìm cách “có node chạy”.

Ghi lại những phiên/giao dịch có thể không tiếp tục được và trải nghiệm yêu cầu người dùng bắt đầu lại. Hướng dẫn bắt đầu giao dịch mới có kiểm soát tốt hơn lặp token request với authorization code đã không rõ trạng thái.

## 15. Thông tin cho các bên sử dụng dịch vụ

Thông báo vận hành cần trả lời:

- Luồng và nhóm người dùng/client nào đang bị ảnh hưởng?
- Người dùng nên làm gì hoặc tránh làm gì để không gây lặp vô hạn?
- Các ứng dụng cần giảm retry hoặc tạm dừng tác vụ nào?
- Biện pháp containment có tác động đăng nhập lại hoặc giới hạn chức năng nào?
- Trạng thái nào đã được kiểm chứng và phạm vi nào còn đang điều tra?

Không yêu cầu người dùng gửi mật khẩu, OTP, token hay toàn bộ callback URL có code để hỗ trợ. Cung cấp mã sự cố hoặc correlation ID không nhạy cảm.

Mỗi lần cập nhật nên nêu thay đổi có ý nghĩa: phạm vi mới, nguyên nhân được chứng minh, biện pháp có hiệu lực hoặc kết quả phục hồi. Tránh thay đổi hướng xử lý chỉ để có thêm hoạt động báo cáo.

## 16. Timeline và cải tiến sau sự cố

Một timeline hữu ích gồm:

```text
T0: bắt đầu ảnh hưởng theo bằng chứng
T1: phát hiện/cảnh báo
T2: phân loại phạm vi đầu tiên
T3: containment làm giảm tác động
T4: nguyên nhân có bằng chứng
T5: biện pháp phục hồi có hiệu lực
T6: smoke test và phạm vi đại diện đạt
T7: tải trở lại ổn định
```

Phân biệt nguyên nhân khởi phát và yếu tố khuếch đại. Ví dụ, database latency tăng là khởi phát, còn retry không giới hạn khiến lưu lượng gấp bốn lần là yếu tố kéo dài gián đoạn.

Hành động cải tiến cần cụ thể:

| Khoảng trống | Hành động có thể kiểm chứng |
| --- | --- |
| Chỉ có liveness | Bổ sung readiness và synthetic transaction đúng phạm vi |
| Không phân biệt grant/client | Thêm quan sát đã kiểm soát cardinality và dữ liệu |
| Retry vô hạn | Đặt budget/backoff và test lỗi tạm thời/lỗi vĩnh viễn |
| DB pool không có ngân sách chung | Tính capacity theo số replica và kiểm chứng tải |
| Không thử failover | Diễn tập có phạm vi và tiêu chí dừng |
| Rollback chưa rõ schema | Tài liệu hóa và thử quy trình được hỗ trợ |
| Chưa biết tác động user | Đo tỷ lệ hoàn tất hành trình ngoài HTTP availability |

Mỗi hành động có chủ sở hữu, tiêu chí hoàn thành và phép kiểm chứng. Việc “tăng số replica” không đủ là biện pháp phòng ngừa nếu nút thắt và thử tải chưa được xác định.

## 17. Bài thực hành

Trên môi trường thử nghiệm, chọn một trong ba kịch bản: database chậm có kiểm soát, một replica cấu hình sai hoặc client retry quá mức khi token endpoint trả lỗi tạm thời. Không dùng dữ liệu và tải sản xuất.

Thực hiện:

1. Lập baseline login, refresh và một grant máy-máy được sử dụng trong lab.
2. Tạo một sự cố có phạm vi và thời hạn, ghi thời điểm cùng điều kiện dừng.
3. Phân loại ảnh hưởng theo realm/client/grant/node thay vì chỉ nhìn trang login.
4. Đối chiếu health, metrics, log proxy và bằng chứng phụ thuộc.
5. Chọn containment giữ nguyên kiểm tra danh tính và giới hạn retry.
6. Thực hiện một biện pháp phục hồi phù hợp nguyên nhân đã chứng minh.
7. Chạy smoke test gồm MFA và từ chối credentials sai, rồi mở tải lại dần.
8. Viết timeline, tác động, nguyên nhân và một hành động phòng ngừa có thể kiểm chứng.

Bài thực hành đạt yêu cầu khi người học xác định được chặng hỏng, bằng chứng chọn biện pháp và điều kiện cho phép tuyên bố phục hồi. Kết quả cần nêu giới hạn, chẳng hạn chưa kiểm chứng multi-site hoặc nguồn danh tính bên ngoài, thay vì khẳng định toàn bộ nền tảng đã được kiểm thử.
