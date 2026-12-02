# Sticky session và đánh đổi trong định tuyến

Sticky session, hay session affinity, là chính sách ưu tiên đưa các request có liên quan về cùng một backend. Trong hệ thống danh tính, nó có thể giúp giảm việc di chuyển hoặc đọc trạng thái qua mạng, nhưng cũng có thể làm tải lệch và kéo dài phụ thuộc vào một node đang chậm. Chính sách định tuyến cần được đánh giá cùng phiên bản Keycloak, cách lưu session, loại request và cơ chế failover.

Trong chương **HA và hiệu năng**, bài này giải thích sticky session trong Keycloak và những đánh đổi khi chọn định tuyến. Nội dung áp dụng cho OIDC/SAML, đăng nhập nhiều bước, refresh token và vận hành cụm nói chung; không phụ thuộc vào Java hay Spring.

## 1. Mục tiêu và lưu ý theo phiên bản

Sau bài học, người học có thể:

- Phân biệt session affinity với xác thực, lưu session và đồng bộ cache.
- Nhận diện request nào mang cookie trình duyệt và request nào thường không mang.
- Giải thích cơ chế route cookie từng được dùng trong Keycloak.
- So sánh cookie affinity, source IP affinity và phân tải không ghim session.
- Thiết kế fallback, readiness và drain để affinity không làm mất khả năng chịu lỗi.
- Đo lợi ích thực tế trước khi thêm hoặc giữ một chính sách sticky.

Một điểm quan trọng là khuyến nghị đã thay đổi theo phiên bản. Tài liệu reverse proxy hiện hành nêu rằng sau các tối ưu từ Keycloak 26.6, sticky session không còn đem lại lợi ích đáng kể tương xứng với cấu hình proxy phức tạp, và khuyến nghị ưu tiên phân tải đều. Các tùy chọn gắn route vào cookie được đánh dấu deprecated từ 26.8. [Keycloak — Sticky sessions](https://www.keycloak.org/server/reverseproxy#_sticky_sessions).

Vì vậy, không coi sticky session là yêu cầu bắt buộc cho mọi cụm Keycloak. Với hệ thống cũ hoặc topology cụ thể, vẫn cần hiểu cơ chế và đo đạc trước khi thay chính sách đang vận hành.

## 2. Affinity quyết định đích request, không quyết định danh tính

Một load balancer có thể tạo liên kết:

```text
Khóa định tuyến của client → backend ưu tiên
```

Khóa có thể là cookie do load balancer tạo, một route trong cookie ứng dụng, source IP hoặc giá trị khác được thiết kế. Liên kết đó chỉ giúp chọn backend; Keycloak vẫn phải kiểm tra request và credential theo giao thức.

| Khái niệm | Vai trò |
|---|---|
| Affinity | Ưu tiên chọn cùng backend cho nhóm request |
| Session storage | Lưu trạng thái xác thực/phiên ở cache hoặc database theo kiến trúc |
| Cache replication/distribution | Làm trạng thái có thể được phục vụ qua các node theo cơ chế cache |
| Authentication | Xác minh người dùng hoặc client |
| Authorization | Kiểm tra quyền thực hiện thao tác |
| Health-aware routing | Chỉ gửi traffic đến backend đủ điều kiện phục vụ |

Cookie chỉ đường không được trở thành bằng chứng người dùng đã đăng nhập. Người có thể sửa route không vì thế có quyền đọc dữ liệu của node đó hoặc được bỏ qua kiểm tra token.

Sticky session cũng không phải backup. Nếu trạng thái chỉ còn trên một node rồi node đó mất, cookie trỏ về node ấy không khôi phục được dữ liệu.

## 3. Không phải mọi luồng Keycloak đều có cùng kiểu định tuyến

Một phiên đăng nhập OIDC thường gồm request từ trình duyệt và request từ backend ứng dụng:

```text
Trình duyệt
    → authorization endpoint / các bước đăng nhập / callback IdP

Backend ứng dụng
    → token endpoint để đổi code hoặc refresh token
```

Cookie trình duyệt không tự được backend ứng dụng gửi kèm mỗi request token. Cùng một người dùng có thể liên quan nhiều request nhưng không có một affinity key chung ở mọi đoạn.

| Loại request | Đặc điểm liên quan affinity |
|---|---|
| Trang đăng nhập, OTP, một số bước xác thực | Trình duyệt có thể gửi cookie theo domain/path/policy |
| Callback từ IdP qua trình duyệt | Phụ thuộc cả cookie và ngữ cảnh redirect/binding |
| Đổi authorization code | Thường là request backchannel của ứng dụng |
| Refresh token | Thường không có cookie trình duyệt của Keycloak |
| Client Credentials | Request client-to-server, không có phiên trình duyệt |
| Introspection hoặc token exchange | Theo client và giao thức, không mặc định dùng cookie đăng nhập |
| Backchannel logout | Request giữa các server theo luồng liên quan |

Tài liệu Keycloak lưu ý nhiều backchannel call và token refresh không dùng cookie và vẫn được phân phối giữa các node. [Keycloak — Routing and current sticky-session guidance](https://www.keycloak.org/server/reverseproxy#_sticky_sessions).

Nếu phần lớn tải là refresh hoặc request máy-máy, thêm sticky cookie cho trình duyệt có thể chỉ tác động một phần nhỏ tổng tải. Cần đo tỷ lệ request thực sự mang affinity key.

## 4. Vì sao sticky session từng hữu ích với cache?

Trong các mô hình trước đây, authentication session được phân phối cho owner trong cache. Khi request đến node không thuận lợi cho entry cần dùng, node đó phải thực hiện truy cập remote hoặc di chuyển trạng thái.

Ví dụ khái niệm:

```text
Request 1 → node A → trạng thái có owner trên node B
Request 2 → node C → lại cần lấy/cập nhật trạng thái qua mạng

Nếu định tuyến phù hợp về node B:
Request tiếp theo → node B → giảm đường truy cập remote tương ứng
```

Lợi ích có thể là giảm round-trip nội cụm, CPU xử lý phân phối và traffic state transfer. Tuy nhiên, owner và cách đặt trạng thái phụ thuộc phiên bản/cache; không nên suy ra node nhận request đầu tiên luôn là owner cố định suốt vòng đời.

### Route trong `AUTH_SESSION_ID`

Keycloak từng gắn route của node vào cookie `AUTH_SESSION_ID`, với dạng minh họa như:

```text
<session-identifier>.<node-route>
```

Proxy có thể đọc route và ánh xạ sang backend. Đây là mô tả cơ chế cũ cần nhận biết khi kiểm tra một deployment đang tồn tại, không phải định dạng nên tự xây tích hợp mới mà không kiểm tra phiên bản.

Trong các bản hiện hành có tối ưu placement và xử lý authentication session, chi phí chuyển node đã giảm. Một cấu hình affinity phức tạp chỉ để diễn giải suffix cookie có thể mang nhiều chi phí vận hành hơn lợi ích đạt được.

Không tự parse session identifier để làm khóa nghiệp vụ, ghi toàn cookie vào log hoặc dựa vào cấu trúc nội bộ như một API ổn định.

## 5. So sánh các cách định tuyến

| Cách | Điểm thuận lợi | Đánh đổi |
|---|---|---|
| Phân tải không ghim, như round-robin/least-connections theo khả năng proxy | Tận dụng node mới và giảm phụ thuộc session vào một node | Cần cluster/session architecture xử lý việc đổi node đúng |
| Cookie riêng của load balancer | Tách khỏi định dạng cookie nội bộ của Keycloak | Thêm cookie, vòng đời binding và hành vi khi backend mất |
| Đọc route từ cookie ứng dụng | Có thể bám placement mà cơ chế cũ công bố | Phụ thuộc phiên bản, mapping node và định dạng đã thay đổi/deprecated |
| Source IP affinity | Không cần sửa HTTP cookie | Dễ lệch do NAT/proxy, đổi IP và sai lớp quan sát IP |
| Consistent hashing theo một khóa được chọn | Giảm mức remap trong một số thay đổi tập backend | Không tự hiểu mức tải hoặc sức khỏe của từng session |

Không có thuật toán nào tự giải quyết tất cả điều kiện. Least-connections cũng chỉ nhìn số kết nối theo cách triển khai, không phải chi phí CPU của một lần kiểm tra mật khẩu. Một request refresh nhanh và một bước xác thực nặng không có cùng chi phí.

### Source IP cần xem xét đặc biệt

Hàng nghìn người dùng sau NAT có thể cùng một IP và bị đưa vào một node. Người dùng di động hoặc VPN có thể đổi IP giữa luồng. Nếu load balancer đứng sau ingress hoặc proxy khác, IP mà nó nhìn thấy có thể là một hop trung gian.

Kubernetes Service có `sessionAffinity: ClientIP`, nhưng đó là cơ chế của Service theo địa chỉ nguồn mà lớp đó thấy; không đồng nghĩa affinity theo người dùng Keycloak. [Kubernetes — Service session affinity](https://kubernetes.io/docs/reference/networking/virtual-ips/#session-affinity).

Không bật ClientIP ở nhiều tầng rồi suy ra chúng đang chọn cùng khóa. Một tầng có thể ghim theo proxy, tầng khác ghim theo cookie của từng trình duyệt.

## 6. Lợi ích locality có thể đổi lấy tải lệch

Affinity thường cố định một tập request vào backend đã chọn. Nếu session có tải khác nhau, số session bằng nhau không có nghĩa số request hoặc CPU bằng nhau.

Ví dụ giả định một hệ thống có tổng 1.000 request/giây và bốn node:

| Node | Phân bố minh họa khi sticky bị lệch |
|---|---:|
| A | 450 request/giây |
| B | 230 request/giây |
| C | 180 request/giây |
| D | 140 request/giây |

Nếu A quá tải trong khi D còn dư, affinity có thể làm người dùng gắn với A tiếp tục gặp độ trễ cao. Tổng dung lượng cụm chưa được dùng hết không bảo đảm mọi người dùng được phục vụ tốt.

Đây là ví dụ lập luận, không phải benchmark Keycloak. Mức lệch thực tế phụ thuộc loại request, thuật toán gán ban đầu, thời gian sống cookie, tải từng session và fallback policy.

### Scale-out không tự chia lại session đã ghim

Thêm node E có thể chỉ nhận session mới, còn lượng lớn binding cũ vẫn ở A–D. Một chính sách sticky kéo dài có thể làm node mới nhàn rỗi trong khi node cũ tiếp tục quá tải.

Nếu chủ động remap nhiều session để cân tải, hệ thống có thể phải di chuyển hoặc nạp state nhiều hơn trong thời gian ngắn. Cần đo cả hai phía: mức phân bố tải và chi phí chuyển node.

### Sticky không giảm tải database một cách mặc định

Affinity có thể thay đổi locality, nhưng nhiều thao tác vẫn cần database hoặc IdP. Nếu nút thắt nằm ở database dùng chung, ghim trình duyệt không làm khả năng xử lý database tăng lên. Cũng không thể suy ra tăng affinity sẽ giảm mọi lượt đọc khi session caching đang tắt hoặc kiến trúc đã thay đổi.

## 7. Health và fallback phải ưu tiên hơn binding

Một cookie còn trỏ đến backend không đủ điều kiện phục vụ phải được xử lý. Không để người dùng bị ghim vô hạn vào node chết chỉ vì binding chưa hết hạn.

Luồng logic minh họa cho một proxy có dùng affinity:

```text
Nhận request
    → lấy tập backend hiện được phép phục vụ
    → đọc binding nếu có
    → kiểm tra binding ánh xạ tới backend hợp lệ và đủ điều kiện
        ├─ hợp lệ: có thể chọn backend ưu tiên theo chính sách
        └─ không hợp lệ: chọn backend khác trong tập được phép
    → cập nhật binding nếu cơ chế yêu cầu
```

Đây là mã giả về hợp đồng định tuyến, không phải cấu hình của một sản phẩm cụ thể. Cần xác nhận proxy thực sự làm gì khi cookie sai, backend bị xóa, readiness thất bại hoặc hết thời gian drain.

| Sự kiện | Hành vi cần xác định |
|---|---|
| Cookie trỏ node đã bị xóa | Bỏ binding cũ và chọn đích hợp lệ |
| Node còn TCP nhưng chưa ready | Không tiếp tục ưu tiên node chỉ vì affinity |
| Mọi backend không sẵn sàng | Trả lỗi có kiểm soát theo thiết kế; không mặc định gửi lại vào node lỗi |
| Cookie bị sửa hoặc không parse được | Từ chối hoặc bỏ qua an toàn, không chọn đích tùy ý |
| Node quay lại | Có được nhận traffic ngay, cần warm-up hay weight tăng dần? |

Fallback chỉ đổi nơi nhận request. Khả năng tiếp tục luồng còn phụ thuộc dữ liệu: session có trong database, owner còn tồn tại hay authentication state tạm đã mất.

## 8. Session storage quyết định khả năng tiếp tục sau đổi node

Với persistent sessions, user/client session được lưu trong database và có thể được cache theo cấu hình. Authentication session đang tiến hành hoặc dữ liệu khác có thể có đường lưu khác tùy phiên bản và feature. [Keycloak — Session caching and persistence](https://www.keycloak.org/server/caching#_user_session_caching).

Do đó cần phân biệt:

- Người dùng đã có SSO session và đang truy cập ứng dụng khác.
- Trình duyệt đang ở giữa luồng đăng nhập nhiều bước.
- Backend ứng dụng đang dùng refresh token.
- Luồng cần token dùng một lần hoặc trạng thái tạm.

Một luồng có thể tiếp tục ở node khác trong khi luồng khác cần bắt đầu lại. Không dùng kết quả của một refresh request để cam kết không mất mọi bước OTP khi một owner bị mất.

Sticky session không sửa cluster bị chia cắt mạng. Nếu A và B không trao đổi state/invalidation đúng, affinity có thể che biểu hiện cho một số người dùng nhưng không tạo tính nhất quán.

Tương tự, bật `cache=local` trên nhiều instance rồi dùng sticky không tạo một cụm HA tương đương cấu hình được hỗ trợ. Khi phải failover, những trạng thái chỉ có ở node cũ có thể không tồn tại ở node mới.

## 9. Drain và rolling update cần chính sách riêng

Khi bảo trì, có thể cần ngừng gán traffic mới tới node, chờ request đang xử lý hoàn tất, rồi dừng node. Hợp đồng cụ thể giữa readiness, drain và affinity phải được thiết kế rõ.

Một trình tự khái niệm:

```text
Đánh dấu node vào kế hoạch rút
    → ngừng tạo binding/traffic mới theo khả năng proxy
    → cho phép giai đoạn drain có giới hạn nếu kiến trúc hỗ trợ
    → rút khỏi tập backend phục vụ khi đến điều kiện đã định
    → dừng graceful
    → xác nhận cluster và các node còn lại ổn định
```

Nếu readiness đã báo node không còn phục vụ, không để cookie ghi đè quyết định đó. Nếu muốn giai đoạn chỉ phục vụ request/binding hiện có, proxy phải có trạng thái drain riêng được hiểu đúng, không tự đồng nhất nó với mọi trạng thái health.

Keycloak hướng dẫn load balancer tuân theo readiness khi rút traffic và bảo đảm graceful shutdown trong rolling updates. Khả năng chạy xen kẽ phiên bản còn phải được kiểm tra riêng; sticky session không làm hai phiên bản không tương thích trở thành tương thích. [Keycloak Operator — Rolling update prerequisites](https://www.keycloak.org/operator/rolling-updates).

Không chờ cookie phiên trình duyệt hết hạn mới hoàn tất bảo trì nếu thời gian đó quá dài. Đặt giới hạn drain dựa trên request đang xử lý, hành vi luồng và mục tiêu vận hành đã kiểm chứng.

## 10. Nhiều tầng proxy và mô hình TLS

Một đường vào có thể gồm CDN/WAF, load balancer, ingress, Service và sidecar. Cần chỉ rõ tầng nào sở hữu affinity, dùng khóa nào và chọn trực tiếp node hay chỉ chọn một proxy trung gian.

```text
Client → edge LB → ingress → Service → Keycloak Pod
```

Nếu edge LB ghim vào ingress nhưng ingress lại phân tán mỗi request tới Pod khác, affinity ở edge không đồng nghĩa ghim tới Keycloak node. Ngược lại, thêm ClientIP tại Service có thể gom tất cả request từ một ingress vào một Pod.

### TLS termination hoặc re-encrypt

Proxy HTTP kết thúc TLS có thể đọc hoặc thêm cookie theo khả năng sản phẩm. Nó cũng phải thiết lập forwarded headers đúng, bảo vệ backend và xử lý hostname/path nhất quán.

### TLS passthrough

Một proxy TCP chuyển xuyên TLS không đọc được HTTP cookie bên trong. Không cấu hình cookie affinity ở tầng này rồi kỳ vọng nó diễn giải `AUTH_SESSION_ID`. Nếu cần affinity ở mức kết nối/IP, phải đánh giá đúng đặc tính đó và những hạn chế tương ứng. [Keycloak — TLS proxy modes](https://www.keycloak.org/server/reverseproxy#_tls_termination_modes).

Không kết hợp các tầng bằng suy đoán. Với mỗi request thử, xác định đường đi và backend cuối; đây là căn cứ để biết chính sách thực sự có hiệu lực ở đâu.

## 11. Cookie định tuyến cần được quản lý an toàn

Cookie do load balancer tạo có vòng đời riêng, khác session cookie của Keycloak. Cần xác định tên, domain, path, thời hạn và hành vi khi backend thay đổi.

| Thuộc tính/chính sách | Điều cần đánh giá |
|---|---|
| Tên cookie | Tránh xung đột hoặc ghi đè cookie của Keycloak/ứng dụng |
| Domain và path | Chỉ gửi trong phạm vi cần dùng, đúng hostname/prefix public |
| Secure | Phù hợp đường HTTPS công khai |
| HttpOnly | Có cần chặn truy cập từ script theo mô hình sử dụng không? |
| SameSite | Tương thích redirect/binding thực tế và chính sách trình duyệt |
| TTL | Không kéo dài binding ngoài nhu cầu hoặc tạo phụ thuộc khó bảo trì |
| Giá trị và mapping | Chỉ tham chiếu backend đã đăng ký, không được biến thành URL đích tùy ý |

Không giảm bảo vệ của cookie Keycloak chỉ để một thử nghiệm sticky bắt đầu hoạt động. Nếu callback bị mất cookie, kiểm tra domain, path, scheme, forwarded headers và browser policy trước.

Cookie route không được dùng trực tiếp để xây hostname/IP upstream tùy ý. Proxy nên ánh xạ route vào tập backend đã quản trị và kiểm tra health; dữ liệu client gửi không có quyền mở một kết nối đến mọi đích.

Không log nguyên `Cookie` hoặc `Set-Cookie`. Khi cần quan sát, ghi backend ID, lý do chọn route và request ID theo mức dữ liệu được phép. Cookie có session identifier phải được xử lý như dữ liệu nhạy cảm.

## 12. Đánh giá bằng workload và mục tiêu cụ thể

Trước khi chọn affinity, viết giả thuyết rõ ràng, ví dụ: một deployment cũ có nhiều bước xác thực đang tạo traffic remote cache đáng kể; thử affinity để xem có giảm p95 mà vẫn cân tải và failover đúng không.

Với deployment hiện hành ưu tiên phân tải đều, kiểm chứng baseline đó trước. Không thêm sticky chỉ vì một template ingress cũ có sẵn annotation.

Các chỉ số nên so sánh:

| Nhóm | Ví dụ phép đo |
|---|---|
| Chất lượng luồng | Đăng nhập thành công, lỗi callback, lỗi session hết hạn ngoài dự kiến |
| Độ trễ | p50/p95/p99 theo login, refresh và luồng máy-máy |
| Phân bố tải | Request, CPU, queue và pool wait theo node |
| Nội cụm | Remote access, state movement, network traffic và lỗi transport |
| Hạ tầng chung | Database activity, IdP latency và giới hạn tài nguyên |
| Chịu lỗi | Thời gian phát hiện, request lỗi và thời gian phục hồi khi mất node |
| Vận hành | Thời gian scale-out, drain và mức phức tạp cấu hình |

Số phiên trên mỗi node không đủ đại diện tải. Một node có ít session nhưng nhiều bước xác thực tốn CPU có thể bận hơn node có nhiều session nhàn.

Giữ cùng phiên bản, dữ liệu, tài nguyên và workload khi so sánh chính sách. Không đổi đồng thời cache mode, số replica và affinity rồi gán mọi khác biệt cho sticky session.

## 13. Chuyển chính sách định tuyến có kiểm soát

Nếu đang có sticky và muốn bỏ hoặc thay, cần hiểu binding hiện tại trước:

- Nó do Keycloak, ingress hay load balancer tạo?
- Cookie có tồn tại ở browser lâu hơn thời gian dự kiến không?
- Backend ID có thay đổi khi Pod restart không?
- Có nhiều tầng cùng thực hiện affinity không?
- Luồng nào hiện phụ thuộc vào nó vì cluster đang cấu hình chưa đúng?

Một quy trình chuyển đổi có thể gồm:

1. Xác nhận version và mô hình session/cache.
2. Kiểm tra cluster hoạt động đúng mà không dựa vào ghim request để che lỗi.
3. Đo baseline cùng tỷ lệ request mang affinity key.
4. Thử chính sách mới ở môi trường đại diện.
5. Kiểm tra login, callback, refresh, logout và failover.
6. Áp dụng có giới hạn trong phạm vi kiến trúc cho phép.
7. Theo dõi theo node và xử lý cookie/binding cũ theo kế hoạch.

Với các tùy chọn route đã deprecated, kiểm tra hướng dẫn nâng cấp và loại bỏ cấu hình phụ thuộc theo lộ trình phù hợp. Đừng thêm một parser cookie mới vào hệ thống chỉ để giữ một cơ chế nội bộ sắp được loại bỏ.

Hoàn tác chính sách routing thường dễ hơn hoàn tác dữ liệu, nhưng vẫn có thể làm người dùng đổi node hoặc phải khởi động lại luồng. Cần có ngưỡng dừng và cơ chế quay lại cấu hình proxy trước nếu kết quả không đạt.

## 14. Ma trận thực hành

Dùng tài khoản tổng hợp và môi trường thử có khả năng định tuyến/quan sát từng node. Không in cookie hoặc token thật vào báo cáo.

| Tình huống | Kết quả cần kiểm chứng |
|---|---|
| Nhiều bước login với cookie | Biết request đến node nào; luồng hoàn tất đúng |
| Token/refresh không mang cookie | Được phân tải và xử lý đúng mà không dựa vào sticky browser |
| Cookie thiếu, hết hạn hoặc bị sửa | Fallback có kiểm soát, không chọn upstream tùy ý |
| Node đích mất | Binding không giữ người dùng ở node lỗi vô hạn |
| Node chưa ready | Không nhận traffic chỉ vì cookie còn trỏ tới nó |
| Scale thêm node | Dung lượng mới được sử dụng theo kỳ vọng, không lệch kéo dài ngoài kế hoạch |
| Drain một node | Không tạo request mới ngoài chủ đích; kết thúc bảo trì có giới hạn |
| Nhiều người dùng sau cùng NAT | Phát hiện mức gom tải nếu có source IP affinity |
| Callback IdP/SAML tương ứng | Cookie và routing tương thích với browser policy thực tế |
| Proxy nhiều tầng | Backend cuối phù hợp chính sách, không chỉ hop trung gian |
| TLS passthrough | Không kỳ vọng proxy TCP đọc được cookie mã hóa |

Đo cả trạng thái bình thường và trạng thái mất một node. Một cấu hình nhanh trong điều kiện đủ node nhưng làm failover chậm hoặc ghim vào node quá tải chưa đáp ứng mục tiêu HA.

## 15. Chẩn đoán và tiêu chí chọn

| Hiện tượng | Điều cần điều tra |
|---|---|
| Một node bận, node mới gần như nhàn | Binding kéo dài, IP affinity gom tải hoặc tầng proxy chọn sai |
| Đã bật sticky nhưng request vẫn đổi Pod | Cookie không được gửi, mapping không đúng hoặc có thêm tầng cân bằng |
| Người dùng ghim vào node không ready | Thứ tự ưu tiên health và affinity của proxy |
| Mất phiên khi node đổi | Kiểm tra state/cache/persistence; không kết luận chỉ thiếu sticky |
| Trình duyệt tốt nhưng refresh vẫn lỗi | Backchannel không có cùng cookie hoặc phụ thuộc chung gặp vấn đề |
| Chỉ lỗi sau scale/rollout | Backend ID cũ, route không còn ánh xạ, drain hoặc rebalance chưa phù hợp |
| Cookie bị mất ở callback | Domain/path/scheme/SameSite và forwarded headers |

Quyết định cần ghi rõ phiên bản Keycloak, thuật toán cân bằng, tầng sở hữu affinity nếu có, khóa định tuyến, TTL, health override, fallback và cách drain. Gắn quyết định với số liệu thay vì coi cookie sticky là một tiêu chí hoàn thành HA.

Trong Keycloak hiện hành, ưu tiên bắt đầu từ phân tải đều theo hướng dẫn của phiên bản và kiểm chứng toàn bộ luồng. Chỉ giữ hoặc thêm affinity khi có lợi ích đo được và hành vi failover rõ ràng; khả năng tiếp tục session vẫn phải dựa trên kiến trúc lưu trạng thái và cluster đúng.
