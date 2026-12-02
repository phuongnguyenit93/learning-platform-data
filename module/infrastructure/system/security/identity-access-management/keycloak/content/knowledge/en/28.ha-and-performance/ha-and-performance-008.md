# Khả năng mở rộng của cơ sở dữ liệu, LDAP và IdP bên ngoài

Tăng số instance Keycloak chỉ tăng được một phần năng lực của đường danh tính. Nếu mỗi instance tiếp tục tạo thêm kết nối, truy vấn LDAP hoặc request tới identity provider đã gần giới hạn, scale-out có thể làm phụ thuộc quá tải nhanh hơn.

Muốn mở rộng có kiểm soát, cần biết từng loại flow gọi phụ thuộc nào, số lần gọi, thời gian giữ tài nguyên và hành vi khi phụ thuộc chậm. Năng lực của hệ thống được quyết định bởi toàn bộ đường xử lý, không chỉ CPU của các node Keycloak.

Bài học thuộc chương **HA và hiệu năng**, tập trung vào database, user federation qua LDAP và identity brokering tới IdP ngoài. Nội dung áp dụng cho các tích hợp OIDC/SAML và dịch vụ nền, không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Mỗi flow tạo một profile tải khác nhau

Không phải mọi request tới Keycloak đều có chi phí giống nhau.

| Nhóm hoạt động | Phụ thuộc có thể nổi bật | Điều cần phân biệt |
|---|---|---|
| Login local | Database, cache, xử lý credential | Chi phí kiểm tra mật khẩu và trạng thái tài khoản |
| Login LDAP | LDAP, database/cache theo cấu hình federation | Đọc hồ sơ và kiểm tra credential là những bước khác nhau |
| Login qua IdP | Endpoint/khóa của IdP, callback, dữ liệu local | Tương tác trình duyệt khác request server-to-server |
| Client credentials | Xác thực client, database/cache, ký token | Không có hành vi nhập credential người dùng |
| Refresh token | Trạng thái phiên/client và chính sách token | Không mặc định gọi lại LDAP/IdP như login mới |
| Đồng bộ người dùng | LDAP và ghi dữ liệu local | Tải theo lô khác với lưu lượng tương tác |
| Quản trị | Database, cache invalidation, provider theo thao tác | Có thể tạo tải lớn dù số request thấp |

Cần đo những flow thực sự đang sử dụng. Một benchmark chỉ lấy token máy-máy không chứng minh năng lực đăng nhập LDAP giờ cao điểm.

### Nhìn cả phần không đi qua phụ thuộc

Một phiên SSO hợp lệ có thể giúp người dùng vào ứng dụng mà không thực hiện lại mọi bước đăng nhập với IdP. Cache cũng có thể giảm một số lần đọc.

Nhưng không được suy rằng một cache hit hồ sơ người dùng sẽ loại bỏ việc kiểm tra mật khẩu ở LDAP. Mỗi loại dữ liệu và bước xác thực có hành vi riêng theo provider/cấu hình.

## 2. Mô hình khuếch đại tải

Với một phụ thuộc `D`, có thể lập kế hoạch bằng:

```text
Q_D = tổng theo từng flow i của (L_i × A_i,D)
```

Trong đó:

- `L_i`: số lần thực hiện flow loại i mỗi giây.
- `A_i,D`: số thao tác trung bình thực sự tới phụ thuộc D cho một flow, bao gồm tác động cache và retry đã đo.
- `Q_D`: tải dự kiến tới phụ thuộc, trong cùng đơn vị thao tác.

Không lấy một tỷ lệ cache hit chung rồi nhân cho mọi bước. Một request đọc thuộc tính có thể được cache, còn một thao tác xác thực credential vẫn phải đi tới nguồn.

Ví dụ, giờ cao điểm có 100 login LDAP/giây. Nếu phép đo cho thấy mỗi login tạo trung bình 1,6 thao tác LDAP trong profile đó, tải dự kiến là 160 thao tác/giây, trước những hoạt động đồng bộ khác chưa được tính.

`A_i,D` có thể thay đổi khi lỗi xuất hiện. Retry, cache miss hàng loạt hoặc node mới khởi động có thể làm tải phụ thuộc cao hơn lúc ổn định.

## 3. Khi phụ thuộc chậm, số tác vụ chờ tăng

Trong một hệ thống ổn định, có thể dùng quan hệ trung bình để hình dung:

```text
Số thao tác đang chờ/đang xử lý ≈ tốc độ thao tác × thời gian trung bình
```

Nếu 80 thao tác LDAP/giây mất trung bình 0,2 giây, riêng nhóm đó có khoảng 16 thao tác đồng thời theo mô hình trung bình. Nếu latency tăng lên 2 giây trong khi tốc độ đến không đổi, con số tương ứng tăng lên khoảng 160.

Đây không phải kích thước pool cần cấp ngay. Nó giúp thấy vì sao một phụ thuộc chậm có thể làm cạn connection, worker hoặc hàng đợi ngay cả khi lượng người dùng chưa tăng.

Cần quan sát thêm p95/p99, burst, giới hạn đồng thời và tải lỗi. Trung bình có thể che những đợt timeout dài gây ảnh hưởng lớn.

## 4. Database: dung lượng không chỉ là số kết nối

Database của Keycloak xử lý dữ liệu cấu hình, người dùng và những trạng thái lưu bền theo phiên bản/cấu hình. Tăng kết nối không làm CPU, I/O, lock hoặc transaction throughput tự tăng.

Các nhóm cần đo:

- Tỷ lệ giao dịch và latency của các thao tác đại diện.
- Thời gian chờ lấy connection và thời gian giữ connection.
- CPU, bộ nhớ, I/O và độ trễ storage.
- Lock, giao dịch kéo dài và query chậm.
- Dung lượng bảng/index và công việc bảo trì cần thiết.
- Tải do session, sự kiện, đồng bộ hoặc tác vụ quản trị theo cấu hình.

Một database còn nhiều dung lượng đĩa vẫn có thể đã bão hòa I/O hoặc lock. Một pool còn connection trống cũng không chứng minh thời gian xử lý database đang tốt.

### Tổng pool của cả cụm

```text
C_tổng = N_node_tối_đa × P_mỗi_node
       + C_job_vận_hành
       + C_ứng_dụng_khác
       + C_dự_phòng
```

Phải tính số node tối đa trong rollout/autoscaling, không chỉ số replica bình thường. Nếu các node cùng khởi động và mở nhiều connection, database có thể gặp burst trước khi phục vụ thêm người dùng.

### Tăng pool có thể làm latency xấu hơn

Khi database đã bão hòa, thêm kết nối có thể tăng cạnh tranh tài nguyên và hàng đợi bên trong. Cần xác định đang thiếu connection do pool quá nhỏ hay do mỗi connection bị giữ lâu vì phụ thuộc/giao dịch chậm.

Thay đổi từng biến có mục tiêu và đo lại profile thật, tránh tăng đồng thời pool, retry và số replica rồi không biết nguyên nhân kết quả.

## 5. Mở rộng database theo cách được hỗ trợ

Các hướng có thể gồm tăng tài nguyên phù hợp, tối ưu cấu hình/maintenance của database và giảm tải không cần thiết qua cơ chế Keycloak được hỗ trợ.

Không tự thêm read replica vào danh sách kết nối rồi phân request đọc/ghi của Keycloak nếu topology đó chưa được hỗ trợ và kiểm chứng. Tính nhất quán của dữ liệu danh tính quan trọng hơn một phép chia truy vấn tưởng đơn giản.

Cũng không tự sửa schema hoặc thêm/bỏ index trong production chỉ từ một đoạn gợi ý chung. Đối chiếu query thực tế, schema của phiên bản và quy trình vận hành/nâng cấp phù hợp.

### Những nguồn tải có thể điều chỉnh ở tầng sử dụng

- Client xin token mới quá thường xuyên dù token đang có còn dùng được theo thiết kế.
- Job đồng bộ chạy trùng giờ cao điểm.
- Tác vụ quản trị hoặc import lớn không được giới hạn.
- Chính sách lưu sự kiện/dữ liệu quá rộng so với yêu cầu.
- Cache hoặc replica mới tạo đợt đọc dồn dập.

Không giảm tải bằng cách bỏ audit hoặc kéo dài token vô điều kiện. Mỗi thay đổi phải giữ mục tiêu an ninh và khả năng điều tra.

## 6. LDAP: đọc hồ sơ khác với xác thực credential

Trong user federation, Keycloak có thể tra cứu người dùng, thuộc tính, group và kiểm tra credential theo cách provider được cấu hình.

Cần xác định riêng:

- Người dùng được import local hay truy cập theo mô hình khác.
- Thuộc tính nào lấy từ LDAP và khi nào được cập nhật.
- Credential được kiểm tra ở đâu.
- Mapper nào phát sinh truy vấn bổ sung.
- Chính sách cache, đồng bộ và chế độ cập nhật có ý nghĩa gì.

Import thông tin người dùng không đồng nghĩa đã sao chép mật khẩu từ LDAP vào Keycloak. Cache hồ sơ không phải một kho mật khẩu thay thế cho directory.

### Tối ưu truy vấn theo dữ liệu và mapper

Một mapper group hoặc thuộc tính có thể làm tăng số truy vấn cho mỗi login. Cấu trúc directory, filter, phạm vi tìm kiếm và index phía LDAP ảnh hưởng mạnh tới latency.

Đo số thao tác thực sự tới LDAP trong các tình huống đại diện: người dùng có nhiều group, người dùng mới, cache lạnh và tài khoản không tồn tại. Một phép thử chỉ dùng một tài khoản đơn giản có thể đánh giá thấp tải.

Phối hợp với đội directory để xem filter/index và giới hạn phía server. Không mở rộng quyền bind hoặc phạm vi tìm kiếm toàn directory chỉ để tránh phải hiểu một truy vấn đang chậm.

## 7. Pool, timeout và HA của LDAP

Nếu cấu hình/provider hỗ trợ connection pooling, cần kiểm tra giới hạn, tái sử dụng kết nối, idle timeout và hành vi với kết nối chết. Tên tùy chọn và phạm vi áp dụng phụ thuộc phiên bản/provider.

Các điểm cần làm rõ:

- Tổng số kết nối LDAP từ tất cả Keycloak instance.
- Giới hạn kết nối theo bind account hoặc IP nguồn.
- Timeout kết nối và timeout đọc.
- TLS, chứng thư và việc xác thực endpoint directory.
- Cách chọn endpoint khi một directory server lỗi.
- DNS/load balancer/replication của directory theo topology được hỗ trợ.

Nhiều LDAP replica không tự đồng nghĩa mọi request có thể đi tới bất kỳ replica nào mà không quan tâm replication lag hoặc chính sách directory.

### Không tạo đường xác thực yếu khi LDAP lỗi

Một lỗi timeout không nên tự biến thành việc bỏ qua kiểm tra credential hoặc chuyển sang một phương thức local ngoài thiết kế. Nếu có phương án thay thế, nó phải là một quan hệ xác thực được đánh giá rõ, có quyền và audit phù hợp.

Kiểm thử cả người dùng hợp lệ, sai mật khẩu, tài khoản bị khóa và provider không phản hồi. Phản ứng phải giữ ý nghĩa an ninh, không chỉ đạt một mã HTTP thành công.

## 8. Cache và đồng bộ LDAP có trade-off

Cache có thể giảm một số lần đọc nhưng tạo cửa sổ dữ liệu cũ. Cần biết loại dữ liệu nào được cache và cơ chế invalidation/expiration thực tế.

| Thay đổi tại LDAP | Câu hỏi cần kiểm chứng |
|---|---|
| Khóa tài khoản | Bao lâu và qua bước nào Keycloak biết thay đổi? |
| Đổi group/quyền nguồn | Mapper/cache/sync phản ánh lúc nào? |
| Đổi mật khẩu | Bước xác thực nào dùng nguồn thật? |
| Sửa thuộc tính | Cache/import và mode cập nhật xử lý ra sao? |
| Xóa tài khoản | Tài khoản local/phiên hiện có được xử lý thế nào? |

Không đặt thời gian cache rất dài chỉ để tăng benchmark mà không đánh giá tốc độ thu hồi quyền.

### Đồng bộ theo lô

Full sync hoặc changed-user sync có thể tạo tải LDAP và ghi database lớn. Lập lịch ngoài giờ cao điểm nếu phù hợp, kiểm soát phạm vi/batch theo khả năng được hỗ trợ và theo dõi tác động.

Khi một đợt sync thất bại, cần biết nó đã xử lý tới đâu và cách chạy lại. Không retry toàn bộ không giới hạn trong lúc directory/database đã chậm.

Một job sync cũng không tự thay thế kiểm tra credential hoặc bảo đảm mọi thay đổi được phản ánh ngay trong token đã phát hành.

## 9. Identity provider bên ngoài: đường trình duyệt và đường máy chủ

Với identity brokering, một phần flow đưa người dùng tới IdP qua trình duyệt; một phần khác có thể là request server-to-server, như đổi code lấy token, lấy thông tin người dùng hoặc tải khóa theo giao thức/cấu hình.

Cần đo riêng:

- Thời gian người dùng tương tác với IdP, gồm MFA nếu có.
- Latency của từng request máy chủ tới IdP.
- DNS, TLS, proxy egress và connection reuse.
- Quota/rate limit của IdP.
- Hành vi callback khi người dùng hoặc nhà cung cấp chậm.
- Cách cập nhật/cache khóa và metadata theo cơ chế được hỗ trợ.

Không dùng toàn bộ thời gian người dùng nhập MFA để suy rằng một HTTP connection từ Keycloak luôn bị giữ suốt thời gian đó. Đồng thời, không bỏ qua timeout của các request thực sự chờ response từ IdP.

## 10. Quota, egress và tải dồn tới IdP

Nhiều instance có thể cùng chia một quota theo tenant, client hoặc IP nguồn. Sau scale-out, số node tăng nhưng quota của IdP vẫn giữ nguyên.

Một NAT/egress IP chung cũng có thể tập trung giới hạn kết nối hoặc rate limit. Cần biết phạm vi quota thực tế, không chỉ quota hiển thị cho một node.

Các tình huống dễ gây burst:

- Ca học bắt đầu và nhiều người đăng nhập đồng thời.
- Nhiều node khởi động với cache metadata/khóa lạnh.
- Session hết hạn đồng loạt.
- IdP phục hồi sau gián đoạn và client cùng retry.
- Tự động hóa hoặc kiểm thử dùng tài khoản sai nhiều lần.

Phối hợp lịch, giới hạn đồng thời và retry theo khả năng hỗ trợ. Không tạo nhiều client/credential chỉ để lách giới hạn của nhà cung cấp mà chưa đánh giá quan hệ tin cậy và quyền.

### IdP lỗi không phải lý do bỏ xác thực

Không tự chấp nhận một identity assertion chưa được kiểm tra hoặc dùng dữ liệu callback thiếu ràng buộc chỉ để giữ login hoạt động. Nếu có IdP dự phòng, liên kết danh tính và chính sách xác thực phải được thiết kế rõ ràng để tránh gắn sai tài khoản.

## 11. Timeout, retry và giới hạn đồng thời

### Timeout theo ngân sách

Cần xác định thời gian tối đa cho một request/phase, rồi phân bổ hợp lý cho DNS, connect, TLS và response theo cơ chế có sẵn. Nhiều bước nối tiếp có thể làm tổng vượt timeout ở proxy ngoài.

Nếu proxy ngoài bỏ cuộc trước nhưng Keycloak vẫn tiếp tục giữ tài nguyên chờ phụ thuộc rất lâu, hệ thống có thể tích tụ công việc không còn người nhận.

### Retry có giới hạn

Retry chỉ hữu ích với lỗi và thao tác phù hợp. Authorization code, refresh token rotation hoặc thao tác thay đổi trạng thái có thể không an toàn để lặp tùy ý khi không biết lần trước đã được xử lý hay chưa.

Cần có số lần/điều kiện rõ ràng, khoảng cách phù hợp và tránh mọi node lặp cùng lúc. Tính cả retry vào tải phụ thuộc, không chỉ lưu lượng gốc.

### Giới hạn đồng thời và phân tách tài nguyên

Khi một nhóm phụ thuộc chậm, cần tránh nó chiếm hết tài nguyên phục vụ các flow khác. Các biện pháp có thể gồm giới hạn request, connection, hàng đợi hoặc phân tách workload theo khả năng nền tảng/sản phẩm.

Không giả định Keycloak có một tùy chọn chung để tạo mọi cơ chế ngắt mạch hoặc hàng đợi theo IdP. Chỉ triển khai cơ chế được hỗ trợ và kiểm tra nó không làm sai ngữ nghĩa giao thức.

## 12. Autoscaling phải nhìn cả dependency

CPU Keycloak thấp không có nghĩa hệ thống thiếu node. Request có thể đang chờ LDAP hoặc IdP, còn bottleneck nằm bên ngoài.

```mermaid
flowchart LR
    LOAD[Tải tăng] --> KC[Thêm Keycloak instance]
    KC --> CONN[Thêm pool và request đồng thời]
    CONN --> DEP[Database / LDAP / IdP]
    DEP --> SLOW[Latency tăng khi vượt năng lực]
    SLOW --> WAIT[Tác vụ chờ và retry tăng]
    WAIT --> DEP
```

Một vòng phản hồi như vậy có thể làm sự cố nặng hơn. Chính sách scale cần xét latency, lỗi, hàng đợi và tín hiệu phụ thuộc, không chỉ CPU hoặc số request.

Giới hạn số replica tối đa và tổng kết nối theo năng lực đã đo. Khi phụ thuộc là nút thắt, cần giảm khuếch đại, giới hạn tải hoặc nâng năng lực phụ thuộc phù hợp thay vì chỉ thêm node.

## 13. Thiết kế bài kiểm thử năng lực

Bài kiểm thử nên có những profile riêng:

1. Login local với các loại credential/flow quan trọng.
2. Login LDAP với người dùng và group đại diện.
3. Login qua từng IdP ngoài có vai trò quan trọng.
4. Refresh/client credentials theo tỷ trọng thực tế.
5. Tải đồng bộ hoặc quản trị có thể trùng với lưu lượng người dùng.

Mỗi profile cần thử cache ấm, cache lạnh, tăng tải dần và burst hợp lý. Với IdP/LDAP dùng chung, phối hợp phạm vi được phép và quota trước khi tạo tải lớn.

### Kiểm thử phụ thuộc chậm

Không chỉ đo khi mọi thứ khỏe. Thử các tình huống có kiểm soát:

| Tình huống | Điều cần quan sát |
|---|---|
| Database latency tăng | Pool wait, request latency, lock và retry |
| Một endpoint LDAP không phản hồi | Timeout, chọn endpoint khác và tài nguyên giữ lại |
| LDAP trả dữ liệu lớn/nhiều group | Số thao tác và chi phí mapper |
| IdP rate limit | Hành vi theo response, retry và lỗi người dùng |
| DNS/TLS lỗi | Phân biệt lỗi kết nối với từ chối xác thực |
| Đồng bộ trùng giờ cao điểm | Tác động tới login và ghi database |
| Nhiều node cùng khởi động | Burst pool, cache miss và discovery/khóa |
| Phụ thuộc phục hồi | Không có retry storm, tài nguyên trở về bình thường |

Ghi cả tỷ lệ thành công và tính đúng của xác thực. Một hệ thống nhanh hơn vì đã bỏ qua kiểm tra tài khoản bị khóa không phải kết quả tối ưu hợp lệ.

## 14. Bộ số liệu giúp ra quyết định

Nên liên kết các lớp đo:

| Lớp | Chỉ số/bằng chứng có ích |
|---|---|
| Keycloak | Độ trễ/tỷ lệ lỗi theo nhóm flow và client/realm ở mức phù hợp |
| Database | Pool wait, thời gian giữ connection, latency, lock, CPU/I/O |
| LDAP | Tốc độ thao tác, latency, số kết nối, lỗi theo loại và quota |
| IdP | Latency server-to-server, rate-limit, lỗi token/userinfo/khóa theo tích hợp |
| Egress | DNS, TLS, NAT/connection limit, mất gói và băng thông |
| Nền tảng | CPU/bộ nhớ, restart, throttling, hàng đợi và số replica |

Không đưa username, token, mật khẩu hoặc toàn bộ URL nhạy cảm thành nhãn metrics. Nó vừa có thể lộ dữ liệu vừa tạo cardinality quá lớn.

Correlation ID và log có chọn lọc có thể giúp ghép một flow với lỗi phụ thuộc. Không bật ghi toàn bộ request/response chứa credential chỉ để tìm một điểm chậm.

## 15. Chẩn đoán theo bằng chứng

### Login chậm, CPU Keycloak thấp

Kiểm tra thời gian chờ LDAP/IdP/database và pool. Thêm node có thể chỉ tạo thêm thao tác chờ ở cùng dependency.

### Thêm replica rồi database chậm hơn

So tổng connection, burst startup và mức cạnh tranh tài nguyên. Xác định có đang tăng quá nhiều công việc đồng thời so với năng lực database không.

### Cache hit cao nhưng LDAP vẫn tải lớn

Cache có thể chỉ phục vụ một số dữ liệu, trong khi credential validation hoặc mapper vẫn gọi directory. Đo theo loại thao tác, không dùng một tỷ lệ hit chung để kết luận.

### Chỉ IdP ngoài lỗi vào giờ cao điểm

Kiểm tra quota theo tenant/client/IP, egress chung và retry. Latency trình duyệt/MFA cũng cần phân biệt với latency request server-to-server.

### Login hoạt động nhưng đồng bộ làm nghẽn hệ thống

Đánh giá batch, lịch, phạm vi và quyền/tài nguyên của sync. Không mặc định vì job “nền” nên không ảnh hưởng request tương tác.

### Phụ thuộc đã phục hồi nhưng hệ thống vẫn chậm

Kiểm tra connection chết, hàng đợi còn tồn, retry tiếp diễn và node bị restart liên tục. Phục hồi cần được đo tới khi cả chuỗi trở về trạng thái ổn định.

## 16. Ví dụ nền tảng học tập

Một nền tảng có ba nhóm người dùng: tài khoản local, nhân viên đăng nhập LDAP và đối tác đăng nhập qua IdP. Trước giờ học, số login tăng mạnh; một job đồng bộ LDAP cũng chạy cùng thời điểm.

Ban đầu, đội vận hành tăng gấp đôi số instance. CPU từng node giảm nhưng database và LDAP có thêm kết nối, còn login nhân viên vẫn chậm.

Phép đo cho thấy:

- Login LDAP có số truy vấn cao hơn dự kiến do mapper group.
- Full sync tạo thêm tải đọc directory và ghi database.
- Tổng pool sau scale-out vượt ngân sách đã tính cho database.
- Một số request timeout bị retry nhiều tầng.

Kế hoạch cải thiện gồm chuyển lịch sync phù hợp, tối ưu truy vấn/mapper với đội directory, điều chỉnh tổng pool và giới hạn retry theo flow. Sau đó, nhóm kiểm thử lại cả tải bình thường lẫn LDAP chậm để xác nhận tài nguyên không bị giữ vô hạn.

Với IdP đối tác, nhóm có profile và quota riêng; không suy năng lực từ kết quả LDAP. Mỗi đường đăng nhập có SLO và giới hạn được ghi nhận theo phụ thuộc thực tế.

## 17. Tiêu chí hoàn thành đánh giá mở rộng

Một kế hoạch mở rộng có đủ cơ sở khi:

- Tỷ trọng flow và số thao tác tới từng phụ thuộc đã được đo.
- Pool và tổng kết nối khớp số replica tối đa cùng tải vận hành.
- Database được đánh giá theo latency/I/O/lock, không chỉ connection count.
- Cache/sync LDAP có trade-off dữ liệu cũ và credential validation rõ ràng.
- IdP quota, egress và request server-to-server đã được kiểm chứng.
- Timeout/retry/giới hạn đồng thời giữ đúng ngữ nghĩa xác thực.
- Autoscaling không khuếch đại nút thắt bên ngoài.
- Có bằng chứng khi phụ thuộc chậm, lỗi và phục hồi, không chỉ benchmark điều kiện tốt.

Khả năng mở rộng của Keycloak phụ thuộc vào lượng công việc mà mỗi flow tạo ra ở phía sau. Giảm công việc không cần thiết, giới hạn đồng thời phù hợp và mở rộng đúng nút thắt sẽ tạo một đường danh tính ổn định hơn việc chỉ tăng số instance.