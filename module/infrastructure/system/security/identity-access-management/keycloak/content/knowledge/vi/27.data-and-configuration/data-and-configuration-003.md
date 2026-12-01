# Kết nối, pool, timeout và giới hạn tài nguyên

Một request đăng nhập hoặc cấp token có thể sử dụng nhiều nguồn lực: khả năng xử lý HTTP, kết nối database, CPU để kiểm tra credential, bộ nhớ phiên/cache và kết nối đến LDAP hoặc identity provider. Khi một nguồn lực bị giữ quá lâu, request mới phải chờ; khi hàng đợi tăng không giới hạn, một phụ thuộc chậm có thể làm cả hệ thống danh tính mất khả năng phục vụ.

Trong chương **Dữ liệu và cấu hình**, bài này trình bày cách thiết kế kết nối, pool, timeout và giới hạn tài nguyên cho Keycloak. Trọng tâm là liên hệ giữa cấu hình từng instance với ngân sách toàn cụm và khả năng chịu tải của hạ tầng. Nội dung áp dụng cho nền tảng quản lý danh tính tập trung nói chung, không đi vào lập trình Java hay Spring.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt kết nối đang mở, kết nối đang được sử dụng và request đang chờ pool.
- Tính ngân sách database connection khi scale, rollout hoặc chạy tác vụ phụ.
- Phân biệt connect timeout, pool wait, socket/read timeout và thời hạn toàn thao tác.
- Cấu hình pool và hàng đợi theo khả năng xử lý thực tế.
- Đọc các tín hiệu nghẽn để chọn đúng thay đổi.
- Kiểm thử tải, failover và phục hồi mà không chỉ đo một luồng đăng nhập.

Tên tùy chọn, giá trị mặc định và hành vi phụ thuộc phiên bản Keycloak, database và HTTP client đang dùng. Các con số trong ví dụ là dữ liệu minh họa để lập luận, không phải cấu hình tối ưu mặc định cho mọi hệ thống.

## 2. Bản đồ tài nguyên của một request

```text
Request đến proxy
    → hàng đợi / xử lý HTTP tại Keycloak
        ├─ CPU và bộ nhớ
        ├─ database connection pool → database
        ├─ cache / giao tiếp cluster
        ├─ HTTP client pool → IdP / JWKS / endpoint bên ngoài
        └─ kết nối LDAP, SMTP hoặc tích hợp khác khi luồng cần
```

Không phải request nào đi qua tất cả các nhánh. Một API tự xác minh access token cục bộ không nhất thiết gọi Keycloak ở mỗi request; một hệ thống dùng introspection thường xuyên lại tạo tải trực tiếp khác. Kiểu sử dụng quyết định nhu cầu nguồn lực.

| Luồng | Nguồn lực cần quan sát kỹ |
|---|---|
| Đăng nhập bằng mật khẩu | CPU kiểm tra credential, database, khả năng xử lý luồng |
| Refresh token | Đọc/ghi trạng thái phiên, database/cache theo kiến trúc |
| Đăng nhập qua IdP ngoài | HTTP pool, DNS, TLS và độ trễ IdP |
| LDAP federation | Kết nối LDAP, truy vấn, timeout và đồng bộ |
| Quản trị hàng loạt/import/sync | Database, transaction, CPU và cạnh tranh với lưu lượng người dùng |
| Tải JWKS hoặc backchannel | HTTP pool, cache khóa và giới hạn tải lại |

Vì vậy “mỗi giây bao nhiêu request” chưa đủ để chọn pool. Cần biết tỷ lệ từng luồng, thời gian giữ tài nguyên và các đợt tải đồng thời.

## 3. Database connection pool hoạt động thế nào?

Pool giữ một tập kết nối để tái sử dụng, giúp tránh tạo kết nối và xác thực lại ở mỗi thao tác. Khi cần làm việc với database, một thao tác lấy connection từ pool; khi hoàn tất phần sử dụng, connection được trả lại để thao tác khác dùng.

Các trạng thái cần phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| Open/total | Tổng kết nối mà pool đang giữ |
| Active/in use | Kết nối đang được thao tác mượn sử dụng |
| Idle/available | Kết nối mở nhưng sẵn sàng để mượn |
| Pending/waiting | Thao tác đang chờ lấy connection |
| Creation/validation/removal | Hoạt động mở, kiểm tra hoặc thay kết nối |

Tổng connection cao chưa chứng minh database đang bận. Ngược lại, pool chỉ có ít connection nhưng tất cả đều bị giữ lâu có thể tạo hàng đợi lớn.

Keycloak cung cấp các tùy chọn `db-pool-initial-size`, `db-pool-min-size` và `db-pool-max-size`. Chúng lần lượt mô tả kích thước ban đầu, mức tối thiểu và trần của pool. [Keycloak — Database configuration options](https://www.keycloak.org/server/all-config#category-database).

### Pool không làm database mạnh hơn

Tăng pool cho phép nhiều thao tác đồng thời hơn, nhưng database vẫn có giới hạn CPU, I/O, bộ nhớ, lock và khả năng xử lý transaction. Vượt điểm phù hợp có thể làm truy vấn chậm hơn, giữ connection lâu hơn và tăng số request chờ.

Một pool bị dùng hết có thể do pool quá nhỏ, nhưng cũng có thể do truy vấn chậm, transaction dài, lock contention, mạng lỗi hoặc database quá tải. Cần xác định nguyên nhân trước khi tăng trần.

## 4. Tính ngân sách kết nối trên toàn cụm

Pool thường được cấu hình theo instance. Database phải chịu tổng của mọi instance cùng những ứng dụng và tác vụ khác.

Một bất đẳng thức lập kế hoạch là:

```text
N_peak × P_max + C_jobs + C_other + C_reserved ≤ C_database_limit
```

Trong đó:

- `N_peak`: số instance Keycloak tối đa có thể đồng thời kết nối.
- `P_max`: trần pool của mỗi instance khi các instance dùng cùng cấu hình.
- `C_jobs`: ngân sách cho tác vụ như import, migration hoặc công cụ dùng kết nối riêng.
- `C_other`: kết nối của ứng dụng hoặc dịch vụ khác trên cùng database server.
- `C_reserved`: dự phòng cho vận hành, khôi phục và dao động.
- `C_database_limit`: giới hạn kết nối thực tế theo server, tài khoản, dịch vụ quản lý hoặc tầng proxy database.

Nếu có nhiều pool/datasource hoặc các instance không đồng nhất, dùng tổng từng pool thay cho phép nhân đơn giản.

### Ví dụ tính cho rollout

Giả sử database cho phép 300 kết nối và ngân sách như sau:

| Nhóm | Kết nối dự kiến |
|---|---:|
| Dự phòng vận hành | 30 |
| Ứng dụng khác | 50 |
| Tác vụ phụ | 20 |
| Còn lại cho các instance Keycloak | 200 |

Bình thường có 4 instance, nhưng khi rollout có thể tồn tại 6 instance cùng lúc. Nếu mỗi pool tối đa 30:

```text
6 × 30 + 20 + 50 + 30 = 280 ≤ 300
```

Còn 20 kết nối ngoài phần dự phòng đã tính. Đây chỉ là kiểm tra giới hạn connection, chưa chứng minh database xử lý tốt 180 thao tác đồng thời.

Nếu chỉ tính 4 instance rồi đặt mỗi pool 50, trạng thái bình thường có thể vừa đủ ngân sách, nhưng rollout hoặc autoscaling sẽ vượt giới hạn. Giới hạn replica tối đa cần được gắn với ngân sách database, không đặt độc lập.

### Đừng bỏ quên các thời điểm đặc biệt

Kiểm kê cả surge khi rolling, canary được hỗ trợ, node chưa đóng connection, tác vụ bảo trì và các tiến trình quản trị tạm. Trong failover database, khả năng kết nối của máy chủ mới cũng phải phù hợp; không chỉ tính trên primary bình thường.

## 5. Pool cố định, pool co giãn và thời gian giữ connection

Keycloak khuyến nghị trong hướng dẫn HA rằng initial, minimum và maximum pool size bằng nhau có thể tránh chi phí tạo connection đúng lúc request đến, đồng thời giảm đợt mở kết nối dồn dập. Điều này cần nằm trong ngân sách tổng đã được tính. [Keycloak — Concepts for database connection pools](https://www.keycloak.org/high-availability/concepts-database-connections).

Pool cố định có ưu điểm về độ ổn định nhưng giữ kết nối ngay cả lúc tải thấp. Với nhiều deployment hoặc tenant ít dùng, cần đánh giá chi phí đó thay vì nhân một pool lớn cho mọi nơi.

Pool co giãn có thể giảm kết nối nhàn rỗi, nhưng đợt tăng tải và khởi động đồng loạt có thể tạo nhiều kết nối mới cùng lúc. Nếu chọn cách này, kiểm thử tốc độ mở kết nối, thời gian warm-up và giới hạn database.

### Ước lượng số connection bận trung bình

Một ước lượng đơn giản ở trạng thái ổn định:

```text
Connection bận trung bình
    ≈ số lần mượn connection mỗi giây × thời gian giữ trung bình
```

Ví dụ một instance có 400 lần sử dụng connection mỗi giây, thời gian giữ trung bình 25 ms:

```text
400 × 0,025 = 10 connection bận trung bình
```

Không lấy 10 làm ngay kích thước pool. Đây là trung bình, chưa tính burst, phân phối độ trễ, thao tác giữ lâu và mức đồng thời an toàn của database. Một request cũng có thể mượn connection nhiều lần; cần đo đúng đơn vị thay vì coi mọi request bằng một transaction.

Giảm thời gian giữ connection thường có hiệu quả lớn. Nếu thời gian giữ tăng từ 25 ms lên 100 ms với cùng tốc độ, nhu cầu trung bình trong ví dụ tăng gấp bốn mà lưu lượng không đổi.

## 6. Phân biệt các loại timeout

| Timeout hoặc giới hạn thời gian | Giai đoạn được giới hạn | Không nên nhầm với |
|---|---|---|
| Chờ lấy connection từ pool | Pool chưa có connection rảnh | Thời gian mở kết nối mạng mới |
| Connect/login timeout database | Thiết lập và xác thực kết nối theo driver | Thời gian chạy toàn bộ truy vấn |
| Statement/query timeout | Một truy vấn theo cơ chế database/driver hỗ trợ | Thời hạn toàn request đăng nhập |
| Transaction timeout | Thời gian transaction theo cơ chế tương ứng | Tuổi thọ connection |
| HTTP pool wait | Chờ slot/kết nối cho HTTP request đi ra | Connect timeout tới IdP |
| HTTP connect timeout | Thiết lập kết nối ra ngoài | Thời gian đọc toàn bộ response |
| Socket/read inactivity timeout | Khoảng chờ dữ liệu theo ngữ nghĩa HTTP client | Thời hạn tổng nếu bên kia liên tục gửi dữ liệu nhỏ |
| Deadline của thao tác | Tổng ngân sách cho luồng được định nghĩa | Mỗi timeout riêng lẻ |
| Timeout proxy/client | Thời gian bên gọi còn chờ | Bằng chứng phía server đã dừng xử lý |

Không phải mọi dòng trong bảng đều có một tùy chọn Keycloak cùng tên. Cần xác định lớp thực thi và tùy chọn được hỗ trợ trên phiên bản hiện tại; không tự đặt một biến cấu hình chỉ vì tên nghe hợp lý.

Keycloak có `db-connect-timeout` để cấu hình connect/login timeout của driver database theo phạm vi được tài liệu hóa. Nó không phải tham số giới hạn tất cả truy vấn hay thời gian chờ pool. [Keycloak — Database connection and login timeout](https://www.keycloak.org/server/db).

### Timeout bên gọi không bảo đảm công việc bên trong đã dừng

Proxy có thể trả timeout trong khi Keycloak hoặc database vẫn xử lý. Nếu client thử lại ngay, hai thao tác có thể cùng tồn tại. Với code đổi một lần, refresh token hoặc thao tác ghi, kết quả retry còn phụ thuộc ngữ nghĩa giao thức và trạng thái đã được commit.

Vì vậy cần biết request có thể bị hủy ở lớp nào, transaction được rollback ra sao và lỗi nào được phép retry. Không dùng retry vô hạn để che một ngân sách thời gian không nhất quán.

## 7. Lập ngân sách thời gian theo một luồng cụ thể

Xét một luồng có các bước tuần tự cần thiết. Một bản thiết kế có thể ghi:

```text
Thời hạn bên gọi
    > ngân sách tại proxy
        > ngân sách xử lý phía dịch vụ
            gồm chờ + kết nối + xử lý + phản hồi + dự phòng
```

Đây là nguyên tắc phối hợp, không phải công thức thay thế mọi loại timeout. Một số proxy dùng inactivity timeout; một số bước chạy song song; thao tác người dùng qua trình duyệt gồm nhiều request khác nhau. Cần mô hình hóa đúng đoạn đang giới hạn.

Ví dụ **ngân sách thiết kế** cho một request tự động có thời hạn 10 giây:

| Khoản | Ngân sách minh họa |
|---|---:|
| Chờ xử lý và lấy tài nguyên | 0,5 giây |
| Xử lý database dự kiến | 1,0 giây |
| Một cuộc gọi IdP nếu luồng cần | 2,0 giây |
| Xử lý còn lại và truyền response | 1,0 giây |
| Dự phòng cho dao động và điều phối | Phần thời gian còn lại trong giới hạn đã thống nhất |

Các số này chưa phải giá trị để chép vào mọi flag. Connect timeout chỉ được dùng khi phải mở kết nối mới; pool đã có connection có hành vi khác. Nếu cho retry, ngân sách phải bao gồm toàn bộ số lần thử và khoảng backoff, không chỉ một lần gọi.

Không cộng các percentile từ nhiều metric rồi coi kết quả là percentile end-to-end chính xác. Dùng tracing hoặc phép đo toàn luồng để xác nhận tổng độ trễ thực tế.

## 8. Tuổi thọ connection và thiết bị trung gian

Database, firewall, NAT hoặc proxy database có thể đóng connection theo giới hạn idle hoặc giới hạn tuổi tuyệt đối. Nếu pool vẫn giữ một connection đã bị phía khác đóng, lần sử dụng sau có thể gặp lỗi và cần tạo lại.

Keycloak có `db-pool-max-lifetime`: giới hạn tuổi connection trong pool; khi đến hạn, connection được đóng khi trả lại và thay thế theo nhu cầu. Nó không có nghĩa truy vấn đang chạy bị cắt đúng thời điểm tuổi connection đạt giới hạn. [Keycloak — Pool lifetime option](https://www.keycloak.org/server/all-config#category-database).

Cần đối chiếu:

- Giới hạn tuổi/idle của database server.
- Giới hạn của proxy database hoặc dịch vụ database quản lý.
- Hành vi NAT/firewall trên đường truyền.
- Validation, thay connection và khả năng phục hồi của pool.
- Cách DNS/failover được nhận biết khi tạo connection mới.

Không đặt lifetime quá ngắn chỉ để tránh lỗi stale connection. Mở lại liên tục tạo chi phí TLS/xác thực và có thể làm giảm hiệu quả tái sử dụng. Cũng không giữ vô hạn khi thiết bị trung gian có giới hạn không tương thích.

Một giới hạn tuổi tuyệt đối và một idle timeout là hai điều kiện khác nhau. Chọn lifetime theo tài liệu của database và hạ tầng, rồi kiểm thử cả kết nối bận lẫn kết nối nhàn rỗi đủ lâu.

## 9. Ví dụ cấu hình database pool có ngân sách

Giả sử ngân sách ví dụ đã cho phép pool tối đa 30 trên mỗi instance và nhóm chọn pool cố định:

```properties
# Mảnh keycloak.conf minh họa
db=postgres
db-url-host=database.internal.example.net
db-url-port=5432
db-url-database=keycloak
db-username=keycloak_service
db-password=${KEYCLOAK_DATABASE_PASSWORD}

db-pool-initial-size=30
db-pool-min-size=30
db-pool-max-size=30
db-connect-timeout=5s
```

Mật khẩu phải được cấp từ nguồn được quản trị. TLS database, CA và cấu hình failover cần được thiết lập riêng theo engine và phiên bản; mảnh cấu hình này không mô tả đầy đủ những yêu cầu đó.

Giá trị connect timeout 5 giây là minh họa cho thời gian mở kết nối, không phải cam kết request hoàn tất trong 5 giây. Initial/min/max bằng 30 cũng không có nghĩa database sẽ luôn xử lý đồng thời 30 truy vấn ở hiệu suất tốt.

Không thêm một giá trị `db-pool-max-lifetime` chung vào ví dụ vì cần biết giới hạn của database và thiết bị trung gian trước. Tương tự, thời gian chờ acquisition hoặc query cần được cấu hình ở lớp và cơ chế được hỗ trợ thực tế, sau khi xác định hành vi mong muốn.

## 10. HTTP pool đi ra cần ngân sách riêng

Keycloak gọi IdP, JWKS, backchannel logout và các dịch vụ khác bằng HTTP client theo chức năng. Pool HTTP này không phải pool database.

Các tùy chọn được tài liệu hóa gồm tổng pool, giới hạn theo route, thời gian chờ lấy connection, connect timeout và socket timeout. [Keycloak — Outgoing HTTP requests](https://www.keycloak.org/server/outgoinghttp).

Ví dụ:

```bash
bin/kc.sh start \
  --spi-connections-http-client--default--connection-pool-size=64 \
  --spi-connections-http-client--default--max-pooled-per-route=16 \
  --spi-connections-http-client--default--connection-request-timeout-millis=1000 \
  --spi-connections-http-client--default--establish-connection-timeout-millis=3000 \
  --spi-connections-http-client--default--socket-timeout-millis=5000
```

Đây là các giá trị minh họa, không phải cấu hình phù hợp mặc định. Cần tính số instance vì một giới hạn 16 connection tới một route trên mỗi instance có thể tạo nhiều kết nối tổng đến cùng IdP.

### Tránh một phụ thuộc chậm chiếm hết tài nguyên

Giới hạn theo route có thể giúp kiểm soát mức đồng thời đến một đích, nhưng không tự tạo sự cách ly hoàn toàn giữa mọi tenant hoặc luồng. Nếu nhiều tính năng dùng chung pool, một nhóm đích chậm vẫn có thể làm tăng cạnh tranh tài nguyên chung.

Tăng tổng pool không thay được rate limit của nhà cung cấp, băng thông hay khả năng xử lý của IdP. Cần theo dõi pool wait, thời gian kết nối và lỗi theo đích đã chuẩn hóa, đồng thời giữ chính sách URL/egress và xác minh TLS.

Nếu cấu hình retry, tổng thời gian thử lại phải nằm trong thời gian bên gọi còn chờ và phù hợp với method/ngữ nghĩa nghiệp vụ. Retry đồng loạt khi IdP phục hồi có thể tạo một đợt tải mới; cần số lần thử hữu hạn, backoff và jitter theo khả năng được hỗ trợ.

## 11. HTTP workers và hàng đợi phải phù hợp với pool

Có thể có nhiều request được xử lý đồng thời hơn số connection database, vì không phải request nào cũng dùng database trong toàn bộ thời gian. Tuy nhiên, tăng số worker quá mức có thể chỉ tạo thêm request chờ pool, dùng thêm bộ nhớ và kéo dài độ trễ.

Keycloak cung cấp `http-pool-max-threads` để giới hạn thread pool xử lý theo mô hình của máy chủ. Việc điều chỉnh cần đi cùng CPU và những tài nguyên phụ thuộc, không sao chép một giá trị thread lớn từ hệ thống khác. [Keycloak — Thread pool concepts](https://www.keycloak.org/high-availability/single-cluster/concepts-threads).

### Giới hạn hàng đợi và load shedding

Hàng đợi giúp hấp thụ một burst ngắn, nhưng không làm tăng năng lực xử lý ổn định. Nếu lưu lượng đến lớn hơn năng lực hoàn tất trong thời gian dài, hàng đợi sẽ tiếp tục tăng nếu không có giới hạn.

Keycloak có `http-max-queued-requests`; request vượt giới hạn được từ chối bằng `503` theo cơ chế load shedding. Kiểm soát quá tải cũng cần có tại proxy/load balancer. [Keycloak — Limit queued requests](https://www.keycloak.org/server/configuration-production#_limit_the_number_of_queued_requests).

Ví dụ mảnh cấu hình cần được kiểm thử:

```properties
http-pool-max-threads=60
http-max-queued-requests=200
```

Hai giá trị không được suy ra tự động từ pool database 30 ở trên. Chúng phải dựa vào mix request, CPU, thời gian chờ và dung lượng thực tế.

Một ước lượng trực quan: nếu hệ thống thực sự hoàn tất khoảng 400 request/giây ở đoạn đang xét, 200 request chờ tương đương khoảng 0,5 giây khối lượng công việc ở tốc độ đó. Đây không phải giới hạn chờ chắc chắn; khi database chậm, tốc độ hoàn tất giảm và cùng một queue có thể mất lâu hơn nhiều để thoát.

Lỗi hạ tầng hoặc quá tải không nên được diễn giải thành người dùng nhập sai mật khẩu. Phân biệt `503`, lỗi phụ thuộc và lỗi credential trong quan sát và xử lý client.

## 12. Giới hạn CPU, bộ nhớ và tài nguyên hệ điều hành

| Nguồn lực | Hệ quả khi thiếu | Điều cần đo |
|---|---|---|
| CPU | Tăng thời gian xác thực/xử lý, timeout và queue | Mức sử dụng, throttling, độ trễ theo luồng |
| Bộ nhớ toàn tiến trình | Áp lực bộ nhớ, kill hoặc restart | Working set, peak, dung lượng cache và queue |
| File descriptor/socket | Lỗi mở kết nối hoặc tài nguyên mạng | Số đang dùng, trần và tốc độ thay đổi |
| Băng thông/TLS | Thời gian truyền và kết nối tăng | Throughput, lỗi handshake, kích thước request/response |
| Disk/log | Ghi log hoặc tác vụ cục bộ bị chậm | Dung lượng, I/O và tốc độ tăng |
| Database CPU/I/O/locks | Connection bị giữ lâu, pool đầy | Độ trễ truy vấn, lock wait, transaction dài |

Không cấp toàn bộ giới hạn RAM cho một vùng dữ liệu duy nhất. Tiến trình còn cần bộ nhớ cho các vùng xử lý khác, kết nối, buffer, cache và công việc đang chờ. Tăng queue hoặc số worker cũng tiêu thụ thêm bộ nhớ.

Trong Kubernetes, `requests` ảnh hưởng việc lên lịch, còn `limits` giới hạn sử dụng theo cơ chế tài nguyên tương ứng. CPU bị giới hạn chặt có thể làm request chậm dù node tổng thể vẫn còn CPU. Khi tăng replica, cũng phải bảo đảm node, database và hệ thống liên kết còn dung lượng.

Không giảm độ mạnh của password hashing hoặc bỏ kiểm tra bảo mật chỉ để đạt số throughput đẹp. Nếu luồng xác thực có chi phí CPU đáng kể, tính đúng nhu cầu và cấp tài nguyên hoặc điều phối tải phù hợp.

### Autoscaling cần có giới hạn phụ thuộc

Scale từ 4 lên 12 Pod không tự làm database mạnh gấp ba. Nó tăng số pool, kết nối cluster và tải đồng thời đến IdP. `maxReplicas` phải nằm trong ngân sách tổng và kịch bản failover/rollout.

Nếu pool cố định được làm nóng lúc startup, nhiều Pod khởi động cùng lúc tạo một đợt kết nối. Kiểm thử trường hợp scale và phục hồi cả cụm, không chỉ thêm một Pod khi database đang nhàn.

## 13. Quan sát để biết nghẽn ở đâu

Nên liên kết các tín hiệu theo instance, loại luồng và phụ thuộc, tránh gắn label với username, token hoặc URL tùy ý có cardinality cao.

| Tín hiệu kết hợp | Giả thuyết cần kiểm tra |
|---|---|
| Pool active chạm max, pending tăng, database còn dư | Pool có thể nhỏ hoặc connection bị giữ không phù hợp |
| Pool đầy, query latency/lock wait tăng, database bận | Database hoặc transaction là nút thắt; tăng pool có thể làm nặng hơn |
| CPU throttling cao, DB active chưa cao | Khả năng xử lý của instance hoặc giới hạn CPU |
| HTTP pool wait tăng chỉ khi broker login | IdP hoặc HTTP route/pool có thể chậm |
| Tổng connection tăng mạnh khi rollout | Ngân sách chưa tính số instance đồng thời hoặc startup mở dồn |
| Lỗi sau thời gian idle dài | Connection bị đóng bởi database/network nhưng chưa được thay hợp lý |
| Proxy timeout nhưng server vẫn xử lý lâu | Ngân sách thời gian và cơ chế hủy chưa thống nhất |
| Memory tăng cùng queue, throughput không tăng | Đang giữ công việc chờ thay vì xử lý được nhiều hơn |

Các metric cần có gồm số connection active/idle/pending, acquisition wait, thời gian giữ, timeout, tạo/đóng connection, độ trễ database và HTTP, queue, CPU và bộ nhớ. Tên metric cụ thể cần đối chiếu phiên bản và những check đã bật.

Health readiness có thể phản ánh vấn đề database, nhưng không thay các metric chẩn đoán. Liveness cũng không nên được đổi thành kiểm tra tổng hợp mọi phụ thuộc để restart tiến trình khi database chậm.

Slow query log và tracing có thể hữu ích, nhưng cần kiểm soát overhead và dữ liệu nhạy cảm. Không đưa password, token hoặc nội dung cá nhân vào log chỉ để điều tra độ trễ.

## 14. Thử nghiệm theo tải và trạng thái lỗi

Một kế hoạch kiểm chứng trong môi trường đại diện nên có:

1. **Baseline:** đo luồng hợp lệ với mix request gần thực tế, cả cache nóng và giai đoạn đầu.
2. **Ramp:** tăng tải dần để xác định điểm bắt đầu queue, pool wait và độ trễ tăng nhanh.
3. **Burst:** gửi đợt tải ngắn, quan sát giới hạn queue và khả năng trở về bình thường.
4. **Tải dài:** kiểm tra memory, connection churn, transaction dài và lỗi xuất hiện theo thời gian.
5. **Phụ thuộc chậm:** làm chậm database hoặc IdP trong lab; xác nhận timeout hữu hạn và tài nguyên được trả lại.
6. **Failover:** đổi primary hoặc gián đoạn mạng có kiểm soát; đo thời gian bỏ kết nối lỗi và kết nối lại.
7. **Scale/rollout:** xác nhận tổng connection vẫn trong ngân sách khi nhiều instance cùng tồn tại.
8. **Khôi phục:** sau khi giảm tải hoặc phụ thuộc phục hồi, hệ thống phải thoát queue mà không cần restart toàn cụm ngoài dự kiến.

Kiểm tra cả kết quả đúng của giao thức, không chỉ throughput. Một token endpoint trả lỗi nhanh cho phần lớn request không được xem là cải thiện hiệu năng nếu luồng hợp lệ trước đó hoạt động.

Mỗi lần chỉ thay một nhóm tham số có quan hệ rõ, ghi giả thuyết, kết quả và điều kiện hoàn tác. Khi đổi đồng thời pool, CPU, timeout và query behavior, rất khó biết thay đổi nào giúp hoặc gây lỗi.

## 15. Hồ sơ cấu hình cần lưu cùng deployment

Để cấu hình có thể vận hành và nâng cấp, ghi lại:

- Phiên bản Keycloak, database và thành phần trung gian liên quan.
- Số instance tối đa đồng thời, bao gồm rollout và failover.
- Ngân sách connection toàn cụm, phần dự phòng và chủ sở hữu database.
- Initial/min/max pool cùng lý do chọn.
- Các timeout, đơn vị, lớp thực thi và ngữ nghĩa thực tế.
- Lifetime/idle policy và giới hạn từ database/network.
- Giới hạn HTTP pool, worker, queue và tài nguyên tiến trình.
- Mix tải, baseline, kết quả thử lỗi và ngưỡng cảnh báo.
- Điều kiện phải tính lại: thêm tenant, đổi IdP, đổi database, tăng replica hoặc nâng phiên bản.

Thiết kế kết nối và tài nguyên tốt giữ mức đồng thời trong khả năng của cả chuỗi phụ thuộc, giới hạn thời gian chờ và từ chối tải vượt khả năng một cách quan sát được. Khi pool, timeout và giới hạn tài nguyên được điều chỉnh như một hệ thống, Keycloak có thể phục vụ ổn định và phục hồi rõ ràng hơn khi database hoặc nhà cung cấp bên ngoài gặp sự cố.
