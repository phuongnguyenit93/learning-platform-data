# Độ trễ mạng cùng yêu cầu của kiến trúc được hỗ trợ

## Mục tiêu và phạm vi

Keycloak có thể chạy nhiều instance, nhiều availability zone hoặc theo các mô hình nhiều cluster. Tuy nhiên, khoảng cách địa lý và số lượng node không tự tạo HA. Những kiến trúc có thao tác đồng bộ cần mạng đủ nhanh, ổn định và phù hợp các yêu cầu của release đang triển khai.

Bài học thuộc chương **HA và hiệu năng**, giúp bạn:

- Phân biệt RTT, độ trễ một chiều, jitter, packet loss và thời gian commit database.
- Chỉ ra các đường mạng ảnh hưởng login, refresh và phục hồi sự cố.
- Đối chiếu topology với yêu cầu được công bố, thay vì chỉ kiểm tra kết nối thành công.
- Giải thích vì sao độ trễ nhỏ có thể bị khuếch đại thành timeout và queue lớn.
- Lập kế hoạch đo, thử lỗi và quyết định kiến trúc theo bằng chứng.

Ví dụ dùng Keycloak cho nền tảng học tập có nhiều ứng dụng OIDC/SAML và nguồn danh tính bên ngoài. Nội dung tập trung hạ tầng bảo mật chung, không phụ thuộc ngôn ngữ/framework ứng dụng. Các phép tính minh họa không phải benchmark hoặc bảo đảm hiệu năng sản phẩm.

## 1. “Mạng nhanh” phải được định nghĩa bằng phép đo

### 1.1. Các đại lượng khác nhau

| Đại lượng | Ý nghĩa | Vì sao cần phân biệt? |
|---|---|---|
| Độ trễ một chiều | Thời gian đi từ A tới B | Đo chính xác cần đồng bộ thời gian/công cụ phù hợp |
| RTT | Thời gian đi-về của một trao đổi | Không phải toàn bộ thời gian xử lý request |
| Jitter | Mức biến động độ trễ | Những đỉnh ngắn có thể gây timeout dù trung bình thấp |
| Packet loss | Gói bị mất trên đường | Gây truyền lại/chờ và ảnh hưởng độ trễ đuôi |
| Bandwidth/throughput | Khả năng truyền dữ liệu theo thời gian | Băng thông lớn không xóa được RTT cao |
| Connection establishment | DNS, TCP, TLS và các bước tạo kết nối | Quan trọng khi pool lạnh, reconnect hoặc failover |
| Database commit latency | Thời gian hoàn tất commit theo cơ chế DB | Có thể gồm lưu bền và chờ replica, không chỉ truyền mạng |
| Response time | Thời gian client quan sát cho một thao tác | Gồm network, queue và xử lý tại nhiều thành phần |

Một đường truyền 10 Gbit/s vẫn có thể có RTT cao. Một mạng ping trung bình thấp vẫn có thể có đỉnh trễ, mất gói hoặc lỗi chỉ xuất hiện với payload và giao thức thực.

### 1.2. Đo theo phân phối

Cần theo dõi p50, p95/p99, tỷ lệ lỗi và thời gian xuất hiện spike, thay vì chỉ một số trung bình. Đo trong cả trạng thái yên tĩnh lẫn lúc có tải, backup, rolling update hoặc failover.

Một spike hiếm có thể ảnh hưởng nhiều người nếu nó làm nghẽn một phụ thuộc chung. Nếu request đã vào hàng đợi, tác động có thể kéo dài sau khi đường mạng trở lại bình thường.

### 1.3. Mỗi phép đo có vị trí và phạm vi

Luôn ghi:

```text
Nguồn và đích, kể cả zone/site
Giao thức, port và đường proxy/mesh
Kết nối mới hay kết nối đã có
Payload và tải đồng thời
Khoảng thời gian và phân vị
Có retry, timeout hoặc lỗi bị loại khỏi thống kê không
```

Một kết quả từ laptop người vận hành không thay thế kết quả từ network namespace của workload Keycloak.

## 2. Vẽ mọi đường phụ thuộc trong request

```mermaid
flowchart LR
    B[Browser / Ứng dụng] --> E[Edge / Load balancer]
    E --> K1[Keycloak zone A]
    E --> K2[Keycloak zone B]
    K1 <-->|Cluster traffic nếu topology dùng| K2
    K1 --> D[Database writer]
    K2 --> D
    D -->|Replication theo thiết kế| R[Database replica]
    K1 --> I[IdP / LDAP / SMTP]
    K2 --> I
```

Tùy flow, một request có thể đi qua một số hoặc nhiều đường trong sơ đồ.

| Đường | Ảnh hưởng thường gặp |
|---|---|
| Browser → edge/Keycloak | Tải trang, form, redirect và trải nghiệm người dùng |
| Edge → instance | TLS, health check, routing và thời gian chuyển backend |
| Instance → database | Đọc/ghi phiên, người dùng, cấu hình và transaction |
| Database → replica | Điều kiện commit/khả năng failover theo cấu hình |
| Instance ↔ instance/cache | Trạng thái phân tán, invalidation và phát hiện thành viên |
| Instance → IdP/LDAP | Xác thực nguồn ngoài, callback/backchannel và truy vấn |
| Instance → SMTP | Gửi email trong các luồng cần thiết |
| Workload → DNS/nguồn secret | Tạo kết nối, khởi động và áp dụng thay đổi |

Không áp một ngân sách mạng chung cho tất cả đường. RTT trình duyệt có thể cao hơn nhiều RTT được yêu cầu cho các thao tác đồng bộ nội bộ, nhưng vẫn cần đạt mục tiêu trải nghiệm riêng.

## 3. Yêu cầu kiến trúc được hỗ trợ có phạm vi cụ thể

### 3.1. Dùng tài liệu của đúng release và topology

Điểm bắt đầu là [High availability overview của Keycloak](https://www.keycloak.org/high-availability/introduction). Tên kiến trúc, feature flag, trạng thái hỗ trợ và blueprint có thể thay đổi theo phiên bản.

Khi chốt thiết kế, ghi rõ:

- Bản phân phối và release Keycloak.
- Single-cluster hay mô hình multi-cluster cụ thể.
- Cách lưu session/state và thành phần cache liên quan.
- Database engine/version và replication.
- Yêu cầu transparent networking, load balancer và đồng bộ đồng hồ.
- Phạm vi tải/failure đã được tài liệu hoặc bằng chứng triển khai bao phủ.

Không lấy một thông báo preview hoặc một thử nghiệm cộng đồng làm bằng chứng rằng mọi cấu hình tương tự đã được hỗ trợ production.

### 3.2. Ví dụ ngưỡng của hướng dẫn single-cluster

Hướng dẫn building blocks cho single-cluster nêu kết nối liên zone cần độ trễ thấp để phục vụ replication đồng bộ của database và clustering. Tài liệu gợi ý RTT **dưới 5 ms** và yêu cầu **dưới 10 ms**, cùng mạng tin cậy. Xem [Building blocks single-cluster deployments](https://www.keycloak.org/high-availability/single-cluster/building-blocks).

Đây là điều kiện của kiến trúc được mô tả, không phải cam kết rằng RTT 9 ms sẽ cho mọi request dưới một thời gian nhất định. Tải, số tương tác, khả năng xử lý và spike vẫn phải được đánh giá.

Không diễn giải “dưới 10 ms” thành “10 ms trung bình là đủ”, cũng không tự áp nó thành giới hạn bắt buộc cho mọi người dùng Internet trên toàn cầu.

### 3.3. Ví dụ yêu cầu database của multi-cluster v2

Hướng dẫn multi-cluster v2 hiện hành nêu database HA có replication đồng bộ, độ trễ đọc/ghi/commit thấp và đồng bộ đồng hồ. Riêng commit latency được gợi ý **dưới 5 ms**, yêu cầu **dưới 10 ms**. Xem [Multi-cluster deployments (v2)](https://www.keycloak.org/high-availability/multi-cluster-v2/introduction).

Không thay phép đo commit bằng ping. Một network RTT thấp vẫn có thể đi cùng commit chậm vì storage, replication hoặc tải database. Cũng không suy rằng hai cluster không cần kết nối trực tiếp với nhau thì có thể đặt database đồng bộ qua bất kỳ WAN nào.

Trước khi áp dụng, xác nhận release/bản phân phối của bạn hỗ trợ đúng mô hình, trạng thái tính năng và mọi điều kiện kèm theo. Các yêu cầu của v1, v2 và single-cluster không được trộn thành một cấu hình tự phát.

### 3.4. Availability zone, site và region không thay cho phép đo

Hai zone trong cùng region có thể là ứng viên phù hợp, nhưng tên vùng không chứng minh RTT, packet loss hoặc commit latency đã đạt. Hai datacenter “gần nhau” cũng có thể đi qua đường vòng, firewall hoặc tunnel làm tăng độ trễ.

Ngược lại, việc tài liệu cho phép một topology tương đương có nghĩa bạn cần chứng minh các đặc tính tương đương, không chỉ đổi nhãn tên hệ thống.

## 4. Vì sao độ trễ bị khuếch đại?

### 4.1. Các tương tác nối tiếp cộng vào đường găng

Mô hình đơn giản:

```text
Thời gian request
≈ xử lý cục bộ
+ chờ tài nguyên/hàng đợi
+ tổng thời gian các thao tác từ xa nằm nối tiếp trên đường găng
```

Với mỗi thao tác từ xa, thời gian có thể gồm mạng và xử lý tại hệ thống đích. Những bước chạy song song không được cộng như thể chúng luôn nối tiếp.

Ví dụ học tập: một thao tác có 4 tương tác database nối tiếp mà phần RTT mỗi tương tác tăng từ 2 ms lên 20 ms. Riêng phần mạng tăng thêm gần:

```text
4 × (20 - 2) = 72 ms
```

Con số này chưa gồm queue, xử lý SQL, commit, cluster traffic hoặc IdP. Nó không khẳng định mọi login của Keycloak luôn có 4 lần gọi database.

### 4.2. Commit đồng bộ làm mạng giữa database tham gia request

Khi commit phải chờ điều kiện ở replica, thời gian mạng và xử lý replication có thể nằm trên đường găng. Đặt Keycloak gần primary không tự loại tác động của replica ở xa.

Nếu dùng các span/metric đo thời gian DB call đã bao gồm commit phía server, đừng cộng lại toàn bộ replication latency lần nữa. Xác định ranh giới phép đo để tránh double counting.

Không tắt replication đồng bộ chỉ để benchmark đẹp hơn nếu kiến trúc và RPO đã yêu cầu nó. Đó là thay đổi mô hình nhất quán/độ bền, phải được đánh giá lại như một quyết định kiến trúc.

### 4.3. Độ trễ giữ tài nguyên lâu hơn

Khi một request chờ DB/cache/IdP, nó có thể giữ connection, slot xử lý hoặc trạng thái đang chạy lâu hơn. Với cùng tốc độ tới, số request đang tồn tại tăng, khiến người đến sau phải chờ.

Ví dụ, nếu 100 request/giây có thời gian tồn tại trung bình tăng từ 0,1 lên 0,4 giây trong một trạng thái ổn định đơn giản, số request đồng thời trung bình tương ứng có thể tăng từ khoảng 10 lên khoảng 40. Đây là mô hình hàng đợi khái niệm, không phải sizing rule đầy đủ cho Keycloak.

Tăng pool hoặc số thread không xóa được thời gian chờ mạng. Nó có thể chỉ làm nhiều request cùng đợi một phụ thuộc đã chậm.

## 5. Jitter, mất gói và mạng không đối xứng

### 5.1. Spike quan trọng dù RTT trung bình thấp

Một đường có p50 2 ms nhưng thường xuyên spike hàng trăm mili giây có thể gây timeout dây chuyền. Sau timeout, reconnect/retry đồng loạt có thể làm database và node còn lại quá tải.

Cần theo dõi thời gian spike, tần suất, mức đồng thời và tác động đến login/refresh. Một biểu đồ trung bình theo 5 phút có thể làm các đợt ngắn biến mất.

### 5.2. Mất gói không chỉ là giảm throughput

Mất gói có thể gây truyền lại và chờ ở tầng transport, đặc biệt ảnh hưởng tail latency. Với TLS, MTU hoặc đường tunnel sai, có trường hợp bắt tay nhỏ được nhưng request/payload lớn bị treo.

Không kết luận mạng tốt chỉ vì TCP connect thành công. Thử payload, kết nối và tải thực của topology. Không tắt TLS để né một lỗi MTU hoặc chứng thư.

### 5.3. Hai chiều và các đường đi khác nhau

A→B tốt không chứng minh B→A có cùng đường. Một sidecar, firewall, NAT hoặc policy có thể gây khác biệt theo hướng, port và loại kết nối.

Trong cluster cần giao tiếp giữa thành viên, phải kiểm tra đúng các đường mà cơ chế clustering/failure detection yêu cầu. Database discovery thành công không tự chứng minh node-to-node transport đã hoạt động đúng.

### 5.4. Đồng bộ đồng hồ khác độ trễ mạng

Đồng hồ sai có thể ảnh hưởng token time, timeout và cơ chế dùng timestamp của kiến trúc. Ping thấp không chứng minh clock skew nhỏ.

Duy trì đồng bộ thời gian theo hướng dẫn topology. Không tăng clock skew của bộ xác minh token thành một giá trị lớn để che lỗi đồng hồ hoặc lỗi mạng; đó là nới cửa sổ chấp nhận chứng thực.

## 6. Chọn topology phù hợp với đường mạng thật

### 6.1. Single-cluster cần mạng trong suốt theo thiết kế

Nếu các instance thuộc cùng một cluster, chúng cần discovery, transport và khả năng liên lạc phù hợp. Một Kubernetes cluster, VPC hoặc VPN không tự bảo đảm mọi đặc tính đó.

Đánh giá firewall, NAT, địa chỉ quảng bá, DNS, MTU và đường giữa các failure domain. Dùng cấu hình clustering được hỗ trợ, không tự kéo dài timeout vô hạn để ép cluster hoạt động qua một mạng ngoài giả định.

### 6.2. Multi-cluster có yêu cầu riêng

Mô hình nhiều cluster có thể giải quyết một số ranh giới hạ tầng/mạng, nhưng không xóa yêu cầu nhất quán và độ trễ của datastore dùng chung/replication.

Một kiến trúc bỏ thành phần cache ngoài có thể chuyển thêm state và tải sang database. Cần đánh giá lại connection pool, CPU/IOPS và commit latency theo guide tương ứng, không chỉ xóa một hop khỏi sơ đồ rồi giữ nguyên sizing.

### 6.3. Trải nhiều region không phải mở rộng tự nhiên của multi-zone

Nếu RTT giữa các nơi vượt giới hạn kiến trúc, không nên gọi hệ thống là “HA theo blueprint” chỉ vì nó khởi động được. Cần chọn lại failure domain, vị trí database hoặc một kiến trúc khác có phạm vi hỗ trợ và mục tiêu RPO/RTO rõ.

Yêu cầu “người dùng toàn cầu” và “một cụm nhất quán đồng bộ trên toàn cầu” là hai vấn đề khác nhau. Có thể phục vụ người dùng ở xa qua endpoint ổn định trong khi các thành phần đồng bộ nằm trong mạng đáp ứng yêu cầu. Vẫn phải đo trải nghiệm login và những phụ thuộc ngoài.

Không tự thay bằng replication bất đồng bộ rồi giữ nguyên tuyên bố không mất dữ liệu hoặc thu hồi quyền tức thời. Độ trễ sao chép có thể ảnh hưởng cấu hình, phiên và quyết định truy cập.

### 6.4. DB và cache không đặt theo tiện ích riêng lẻ

Một lựa chọn chi phí thấp cho database ở vùng xa có thể làm mọi thao tác đắt hơn. Một proxy trung gian có thể giúp vận hành nhưng cũng thêm timeout, TLS và một failure domain mới.

Đánh giá tổng đường request và recovery, không tối ưu từng thành phần mà không nhìn tương tác. Ghi rõ nơi primary/writer, replica và node Keycloak thực sự chạy, không chỉ tên logical endpoint.

## 7. Đo bằng nhiều lớp bằng chứng

### 7.1. Đo mạng nền

Công cụ mạng có thể giúp tìm RTT, packet loss và đường đi. Tuy nhiên, ICMP có thể được xử lý khác lưu lượng database hoặc cluster; một kết quả ping tốt là tín hiệu, không phải chứng nhận kiến trúc.

Đo theo từng cặp zone/site và giao thức liên quan. Bao phủ đường qua firewall, service mesh, proxy và VPN thực tế. Thực hiện đủ lâu để thấy tải định kỳ, không chỉ vài gói khi hệ thống rảnh.

### 7.2. Đo database thật

Theo dõi latency đọc/ghi/commit, replication, số kết nối, lock và storage ở tải đại diện. Nếu có failover, đo từ thời điểm writer thay đổi tới lúc node mở được kết nối mới và các luồng phục hồi.

Một kết nối pool đã tồn tại có thể che DNS/TLS/setup latency. Cần thử cả warm pool, cold start và reconnect. Không dùng riêng một truy vấn rẻ để đại diện toàn bộ transaction của Keycloak.

### 7.3. Đo các luồng Keycloak

| Luồng | Vì sao cần thử riêng? |
|---|---|
| Login local mới | Có chi phí credential và tạo trạng thái |
| Login qua LDAP/IdP | Thêm phụ thuộc và hop ngoài |
| SSO tới client khác | Khác đường với nhập password mới |
| Refresh | Tần suất cao, nhạy với pool và retry |
| Offline refresh | Có vòng đời và trạng thái khác |
| Logout/revocation | Cần xem hiệu lực ở các client/API liên quan |
| Quản trị/cập nhật hồ sơ | Ghi dữ liệu, invalidation và có thể transaction khác |
| Cold cache/node mới | Tăng truy cập nguồn bền và state transfer theo chế độ |

Giữ hỗn hợp tải, dữ liệu và cấu hình đại diện. Không tắt MFA, TLS hoặc kiểm tra token chỉ để số đo nhanh hơn mà vẫn gọi đó là benchmark production.

### 7.4. Đo end-to-end và server-side riêng

Độ trễ người dùng có thể gồm nhiều redirect và thời gian họ nhập dữ liệu. Server response time không bao gồm mọi thành phần đó. Ngược lại, tổng thời gian flow không cho biết nút thắt nằm ở DB hay IdP.

Kết hợp số liệu ở edge, node, DB và phụ thuộc bằng mã tương quan an toàn. Không ghi token, cookie, authorization code hoặc credential đầy đủ vào trace.

## 8. Thử lỗi mạng có kiểm soát

### 8.1. Các kịch bản cần phân biệt

| Kịch bản | Câu hỏi kiểm chứng |
|---|---|
| Tăng RTT ổn định trên một đường | Latency/throughput tăng thế nào, có còn trong giới hạn kiến trúc? |
| Jitter ngắn lặp lại | p99, queue và retry có khuếch đại không? |
| Mất gói ít nhưng kéo dài | Có timeout/reconnect hoặc thành viên bị loại sai không? |
| Mất kết nối hoàn toàn một node | Load balancer và cluster phục hồi trong bao lâu? |
| Một zone bị cô lập một phần | Thành phần nào còn đọc/ghi được, có trạng thái không nhất quán không? |
| Database replication chậm | Commit latency và request bị ảnh hưởng ra sao? |
| IdP/LDAP chậm | Chỉ flow liên quan hay toàn bộ workload bị kéo chậm? |
| Node phục hồi/cold cache | Có reconnect storm hoặc đỉnh DB load không? |

Phạm vi phải được cho phép, ưu tiên môi trường thử và tải hữu hạn. Ghi điểm dừng, khả năng khôi phục đường mạng và người theo dõi. Không thử partition production tùy ý chỉ vì có nhiều instance.

### 8.2. Giữ nguyên thuộc tính an ninh trong thử nghiệm

Trong lỗi mạng, hệ thống không được tự chuyển sang issuer môi trường thấp, bỏ kiểm tra chứng thư, chấp nhận token chưa xác minh hoặc bỏ state/nonce để flow “qua được”.

Nếu một phụ thuộc không truy cập được, hành vi từ chối/khôi phục phải theo thiết kế. “Có response thành công” không phải thành công nếu cơ chế xác thực đã bị bỏ qua.

### 8.3. Quan sát cả lúc lỗi đã hết

Sau khi gỡ fault injection, đo thời gian queue giảm, pool ổn định, cluster/state trở về hoạt động và người dùng hoàn tất flow. Không chỉ dừng đo khi ping trở lại bình thường.

Một lỗi ngắn có thể để lại nhiều request retry, node chưa ready hoặc trạng thái giao thức phải bắt đầu lại. Đánh giá recovery như một phần của SLO.

## 9. Timeout và retry không thay yêu cầu topology

### 9.1. Tăng timeout chỉ đổi cách chờ

Timeout quá thấp có thể từ chối request hợp lệ khi có biến động. Timeout quá cao giữ tài nguyên lâu và kéo dài thời gian phát hiện lỗi. Chọn theo phân phối đo được và mục tiêu end-to-end, không tăng vô hạn để che mạng không đáp ứng guide.

Có nhiều lớp: connect timeout, read/socket timeout, transaction timeout, queue wait, proxy timeout và timeout phía client. Nếu chúng mâu thuẫn, client có thể bỏ cuộc trong khi server tiếp tục làm việc.

### 9.2. Retry có thể khuếch đại sự cố

Một request đi qua nhiều lớp có retry có thể tạo nhiều lần gọi tới phụ thuộc hơn dự kiến. Cần số lần thử hữu hạn, backoff/jitter và một ngân sách tổng.

Không retry vô điều kiện việc trao đổi authorization code, refresh có rotation hoặc thao tác thay đổi dữ liệu khi không biết lần trước đã hoàn tất hay chưa. Mất response không chứng minh server chưa xử lý.

### 9.3. Bảo vệ queue và capacity

Giữ hàng đợi hữu hạn và từ chối sớm theo cấu hình hỗ trợ. Load shedding giúp phục hồi khi tài nguyên không đủ, nhưng không làm một topology có RTT vượt yêu cầu trở thành được hỗ trợ.

Tương tự, thêm instance không sửa được database commit chậm. Nó có thể tạo thêm kết nối và làm datastore chịu tải cao hơn. Cần tìm đúng đường găng trước khi scale.

## 10. Cách ra quyết định theo bằng chứng

### 10.1. Ma trận chấp nhận

| Hạng mục | Bằng chứng cần có |
|---|---|
| Release/topology | Guide đúng phiên bản và phạm vi hỗ trợ |
| Network giữa failure domain | RTT/phân vị/loss/đường đi và thử nghiệm ổn định |
| Database | Commit/read/write latency, replication và failover |
| Cluster connectivity | Discovery, transport, membership và recovery đúng kiến trúc |
| End-to-end | Login/refresh/SSO/IdP đạt mục tiêu trong tải đại diện |
| Failure | Kịch bản lỗi, RTO/RPO đo được và giới hạn |
| Security | TLS, issuer, state/nonce/quyền vẫn được kiểm tra |
| Capacity | Headroom khi mất node/zone và khi reconnect/cold cache |
| Observability | Metric/trace/cảnh báo nhận diện được nguồn chậm |

Không đổi một kiểm tra chức năng thành một chứng nhận hỗ trợ. “Tạo được realm và login được” là một bước nhỏ trong ma trận này.

### 10.2. Ghi rõ điều kiện xem xét lại

Đánh giá lại khi:

- Chuyển zone/region hoặc đổi nhà cung cấp mạng.
- Thêm proxy, mesh, tunnel hoặc TLS inspection.
- Thay database/topology replication hoặc endpoint failover.
- Nâng Keycloak, đổi chế độ lưu state/cache hoặc dùng tính năng khác.
- Tăng đáng kể tải, số client hoặc lưu lượng đồng bộ.
- Thấy latency tail/retry/queue xấu đi dù trung bình chưa đổi.

Không dựa vào kết quả benchmark nhiều tháng trước khi đường mạng và kiến trúc đã thay đổi.

## 11. Bài tập tình huống

Một nhóm đặt hai cụm Keycloak ở hai nơi khác nhau. Họ đo ping trung bình 8 ms, cho rằng đã đạt yêu cầu “dưới 10 ms”, rồi dùng database có replica ở nơi xa hơn. Quan sát sau triển khai:

- p99 network có spike 120 ms.
- Commit database thường 18 ms.
- Login qua IdP thêm độ trễ lớn.
- Khi mất một node, reconnect làm queue tăng và nhiều client retry cùng lúc.

**Yêu cầu:** xác định vì sao kết luận kiến trúc đạt chưa có cơ sở và cần làm gì tiếp.

**Hướng phân tích:**

1. Phải xác định đúng release/topology và phép đo mà guide yêu cầu; ping trung bình một đường không bao phủ mọi điều kiện.
2. Cần đo phân phối và độ tin cậy liên tục. Spike 120 ms có thể ảnh hưởng tail latency/failure detection dù trung bình 8 ms.
3. Commit latency 18 ms không thể được thay thế bằng số ping 8 ms khi kiến trúc có yêu cầu commit riêng.
4. IdP là phụ thuộc khác; ngân sách nội bộ đạt cũng chưa đủ cho end-to-end login.
5. Reconnect/queue/retry cần được thử trong failure scenario với capacity còn lại, không chỉ khi hệ thống khỏe.
6. Hướng xử lý có thể là thay vị trí/thành phần mạng hoặc database, chọn topology phù hợp, giảm lỗi phân phối tải và chỉnh retry/queue dựa trên bằng chứng. Không chỉ tăng timeout rồi giữ nguyên tuyên bố HA.

Mẫu hồ sơ đường mạng:

```text
Release và topology được đối chiếu:
Nguồn/đích và failure domain:
Mục đích giao tiếp, giao thức và các lớp trung gian:
Yêu cầu guide áp dụng cho đường này:
RTT p50/p95/p99, loss, jitter và thời gian đo:
Read/write/commit latency nếu liên quan DB:
Load và phương pháp kiểm thử:
Kết quả spike/partition/recovery:
Tác động login/refresh/SSO và kiểm tra an ninh:
Ngoại lệ còn lại, chủ sở hữu và hạn xử lý:
```

Độ trễ mạng trong HA là một điều kiện kiến trúc có thể kiểm chứng, không chỉ là một thông số tiện ích. Cần đối chiếu đúng phạm vi yêu cầu, đo toàn bộ đường phụ thuộc và thử cả lúc lỗi lẫn lúc phục hồi để biết hệ thống duy trì được tính liên tục và tính đúng đắn của xác thực đến mức nào.