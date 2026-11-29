# So sánh Redis với Memcached và cơ sở dữ liệu quan hệ

Redis, Memcached và cơ sở dữ liệu quan hệ đều có thể xuất hiện trong một hệ thống cần đọc, ghi dữ liệu nhanh. Tuy vậy, chúng phục vụ những mục tiêu khác nhau: **Memcached tập trung vào cache phân tán đơn giản**, **Redis là kho dữ liệu khóa–giá trị trong bộ nhớ với nhiều cấu trúc và khả năng lưu bền tùy cấu hình**, còn **cơ sở dữ liệu quan hệ (RDBMS)** như PostgreSQL hoặc MySQL tập trung vào dữ liệu có cấu trúc, giao dịch và truy vấn quan hệ. Lựa chọn công nghệ cần bắt đầu từ yêu cầu nghiệp vụ và mô hình truy cập dữ liệu, thay vì chỉ nhìn vào tốc độ của một lệnh `GET`.

Bài học thuộc phần **Tổng quan Redis** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Trọng tâm là hiểu vì sao các ứng dụng Java thường dùng Redis cho cache, phiên làm việc, bộ đếm, bảng xếp hạng hoặc luồng sự kiện; khi nào Memcached đủ dùng; và khi nào phải giữ cơ sở dữ liệu quan hệ làm nguồn dữ liệu chính. Các chủ đề như thiết kế khóa, TTL, lưu bền, giao dịch, replication, clustering và hiệu năng sẽ được đặt trong cùng một bức tranh kiến trúc.

## 1. Ba hệ thống khác nhau từ mục đích thiết kế

### 1.1. Memcached: bộ nhớ đệm khóa–giá trị đơn giản

Memcached là một hệ thống cache phân tán giữ các mục dữ liệu trong RAM. Ứng dụng cung cấp khóa, giá trị và thời hạn lưu; Memcached trả lại giá trị nếu mục đó còn tồn tại. Nó thường được dùng để cache kết quả truy vấn, HTML fragment, dữ liệu phiên có thể tái tạo hoặc đối tượng đã tuần tự hóa.

Memcached có các thao tác như `get`, `set`, `delete`, tăng/giảm bộ đếm và **CAS** (*compare-and-swap*) để cập nhật có điều kiện dựa trên phiên bản mục cache. Tuy nhiên, Memcached không có các kiểu Set, Sorted Set hoặc Stream và những phép toán tương ứng như Redis. Trong mô hình sử dụng thông thường, nó không có cơ chế persistence hay replication tích hợp để phục hồi dữ liệu cache sau khi node mất trạng thái. Ứng dụng phải chấp nhận cache miss và nạp lại từ nguồn dữ liệu khác.

### 1.2. Redis: kho key–value với cấu trúc dữ liệu và thao tác trên server

Redis lưu dữ liệu làm việc chủ yếu trong RAM. Giá trị dưới một khóa có thể là String, Hash, List, Set, Sorted Set, Stream và một số kiểu/cấu trúc chuyên biệt khác. Thay vì lấy toàn bộ dữ liệu về ứng dụng để xử lý, client có thể yêu cầu Redis tăng bộ đếm (`INCR`), thêm phần tử vào tập (`SADD`) hoặc lấy nhóm có điểm cao nhất (`ZREVRANGE`).

Redis hỗ trợ TTL, các thao tác nguyên tử theo lệnh, giao dịch bằng `MULTI`/`EXEC`, scripting/functions, cơ chế lưu bền **RDB snapshot** và **AOF**, replication, Sentinel và Redis Cluster. Những tính năng này giúp Redis phục vụ nhiều bài toán hơn một cache thông thường. Đổi lại, mô hình lưu bền, nhất quán khi failover, chi phí RAM và cách phân vùng khóa cần được thiết kế rõ ràng.

### 1.3. Cơ sở dữ liệu quan hệ: dữ liệu nghiệp vụ có ràng buộc

RDBMS lưu dữ liệu dưới dạng bảng, hàng, cột và quan hệ giữa các bảng; hỗ trợ SQL, chỉ mục, `JOIN`, giao dịch và các ràng buộc như `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`. PostgreSQL và MySQL/InnoDB thường duy trì dữ liệu lâu dài trên đĩa, đồng thời sử dụng bộ nhớ đệm để tăng tốc truy cập.

Ví dụ, việc tạo đơn hàng đòi hỏi kiểm tra tồn kho, ghi đơn, ghi chi tiết đơn và cập nhật số lượng tồn trong một giao dịch có khả năng rollback nếu lỗi. Đây là trường hợp RDBMS thường phù hợp làm **nguồn dữ liệu có thẩm quyền** (*source of truth*). Redis vẫn có thể hỗ trợ cache hoặc các thao tác ngắn hạn bên cạnh RDBMS.

## 2. Bảng so sánh theo những tiêu chí quan trọng

| Tiêu chí | Redis | Memcached | RDBMS (PostgreSQL/MySQL, điển hình) |
| --- | --- | --- | --- |
| Mô hình dữ liệu | Key–value với nhiều cấu trúc: String, Hash, Set, Sorted Set, Stream… | Key–value đơn giản; giá trị do client tuần tự hóa | Bảng, hàng, cột, quan hệ và schema |
| Cách truy cập | Lệnh theo khóa và kiểu dữ liệu; một số tính năng tìm kiếm bổ sung tùy triển khai | Chủ yếu đọc/ghi/xóa theo khóa | SQL, bộ lọc, `JOIN`, `GROUP BY`, chỉ mục, truy vấn linh hoạt |
| Lưu trữ làm việc | Chủ yếu RAM | RAM | Dữ liệu lâu dài trên đĩa, cache/buffer pool trong RAM |
| Lưu bền sau khởi động lại | Có thể cấu hình RDB/AOF hoặc không lưu bền | Không có cơ chế lưu bền tích hợp cho mục cache | Thường có nhật ký giao dịch, recovery và backup phục vụ dữ liệu lâu dài |
| Hết hạn dữ liệu | TTL trên khóa, expiration và eviction tùy cấu hình | Expiration trên mục cache, eviction khi cần bộ nhớ | Thường cần cột thời hạn và truy vấn/job dọn dẹp hoặc tính năng riêng của DB |
| Tính nguyên tử/giao dịch | Lệnh đơn thường nguyên tử; `MULTI`/`EXEC`, `WATCH`, script/function | Lệnh theo mục và CAS; không có giao dịch quan hệ đa mục | Giao dịch ACID, rollback, nhiều mức isolation và ràng buộc |
| Mở rộng | Replication, Sentinel cho failover; Redis Cluster phân vùng khóa | Nhiều node cache, client thường chịu trách nhiệm phân bố khóa | Replication, partitioning, sharding và HA tùy hệ quản trị/triển khai |
| Khả năng thao tác tại server | Đếm, tập hợp, xếp hạng, hàng đợi, stream… | Tác vụ cache cơ bản | Truy vấn, tính toán và cập nhật quan hệ bằng SQL |
| Khi mất dữ liệu của một node | Có thể phục hồi một phần/theo cấu hình lưu bền và replica; vẫn có cửa sổ mất dữ liệu | Các mục cache trên node đó mất, cần nạp lại | Recovery/failover tùy cơ chế ghi log, replication và backup |
| Vai trò điển hình | Cache + trạng thái ngắn hạn + cấu trúc dữ liệu dùng chung | Cache có thể tái tạo | Dữ liệu nghiệp vụ chính, giao dịch, truy vấn quan hệ |

Những mô tả này là đặc điểm chung, không phải cam kết tuyệt đối cho mọi phiên bản hoặc cấu hình. Chẳng hạn, RDBMS cũng có những tối ưu trong bộ nhớ; Redis cũng có các khả năng tìm kiếm mở rộng. Trong thực tế, **mức độ bền vững và nhất quán phụ thuộc vào cấu hình cụ thể**, còn hiệu năng phụ thuộc vào workload.

## 3. Khác biệt về mô hình dữ liệu và truy vấn

Xét một hệ thống học trực tuyến cần quản lý học viên, khóa học, lượt xem và bảng xếp hạng.

**Nếu dùng cơ sở dữ liệu quan hệ**, dữ liệu có thể nằm trong các bảng `students`, `courses`, `enrollments`, `scores`. Các bảng liên kết bằng khóa ngoại; ứng dụng có thể hỏi “học viên tham gia khóa nào và điểm cao nhất thuộc về ai?” bằng truy vấn SQL có `JOIN`, `WHERE`, `GROUP BY` hoặc `ORDER BY`.

```sql
-- Ví dụ cấu trúc dữ liệu nghiệp vụ trong RDBMS
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (student_id, course_id)
    -- Có thể bổ sung FOREIGN KEY tới bảng students và courses.
);

SELECT course_id, COUNT(*) AS learner_count
FROM enrollments
GROUP BY course_id;
```

**Nếu dùng Redis**, dữ liệu được tổ chức theo những cách ứng dụng sẽ truy cập. Mỗi cấu trúc phục vụ một câu hỏi thường gặp:

```redis
# Đếm lượt xem của một khóa học
INCR course:42:view-count

# Những học viên thuộc khóa học 42
SADD course:42:students student:7 student:8
SISMEMBER course:42:students student:7

# Bảng xếp hạng theo điểm (member là ID duy nhất)
ZADD leaderboard:course:42 94 student:7 87 student:8
ZREVRANGE leaderboard:course:42 0 9 WITHSCORES

# Cache dữ liệu khóa học với TTL 5 phút
SET cache:course:42 '{"id":42,"title":"Redis"}' EX 300
```

Các ví dụ CLI ở trên độc lập và có thể nhập vào `redis-cli` khi server đã chạy. Redis thao tác trên tập hoặc bảng xếp hạng rất thuận tiện nếu khóa đã được thiết kế đúng. Tuy nhiên, muốn tìm mọi học viên theo điều kiện bất kỳ trên nhiều thực thể, ứng dụng thường phải duy trì thêm cấu trúc tra cứu, dùng một tính năng tìm kiếm phù hợp hoặc thực hiện truy vấn tại RDBMS. Redis không cung cấp `JOIN` và mô hình khóa ngoại SQL tổng quát như RDBMS.

**Nếu dùng Memcached**, ứng dụng có thể lưu toàn bộ kết quả `course:42:top10` đã tính sẵn từ database, đọc lại khi cần và xóa/cập nhật khi bảng điểm đổi. Memcached không có lệnh tương đương `ZADD`/`ZREVRANGE` để duy trì bảng xếp hạng tại server. Điều này không gây vấn đề nếu ứng dụng chỉ cần cache kết quả, nhưng trở thành hạn chế khi muốn thực hiện thường xuyên phép xếp hạng hoặc tập hợp trên dữ liệu đang thay đổi.

## 4. TTL, eviction và persistence: hiểu đúng vòng đời dữ liệu

### TTL và eviction là hai khái niệm khác nhau

- **TTL/expiration** quy định thời điểm một khóa hoặc mục cache hết hạn. Trong Redis, `SET key value EX 300` đặt TTL 300 giây; `TTL key` kiểm tra thời gian còn lại. Trong Memcached, mỗi mục có thể có thời hạn expiration khi ghi.
- **Eviction** là loại dữ liệu khi hệ thống chịu áp lực bộ nhớ. Memcached được thiết kế để loại bỏ mục cache khi cần chỗ; Redis có nhiều `maxmemory-policy`, trong đó có những chính sách loại bỏ khóa và chính sách `noeviction` có thể làm lệnh ghi trả lỗi khi chạm giới hạn.
- **Persistence** giúp phục hồi dữ liệu sau sự cố/khởi động lại. TTL không phải persistence và persistence cũng không bảo đảm khóa sẽ được giữ mãi: khóa vẫn có thể hết hạn hoặc bị loại bỏ theo chính sách.

Một cache đúng nghĩa phải hoạt động được khi mục dữ liệu mất. Nếu thiết kế giả định mọi giá trị trong Memcached chắc chắn tồn tại, thì mô hình đã sử dụng sai mục tiêu của Memcached. Với Redis, việc bật persistence không xóa bỏ nhu cầu xử lý lỗi, backup hoặc trường hợp ghi chưa được lưu/nhân bản trước khi có sự cố.

### Redis lưu bền như thế nào?

Redis hỗ trợ hai cơ chế phổ biến:

1. **RDB**: tạo snapshot của tập dữ liệu tại những thời điểm nhất định. Sau sự cố, các thay đổi kể từ snapshot gần nhất có thể chưa được khôi phục.
2. **AOF**: ghi lại các thao tác thay đổi dữ liệu để phát lại khi phục hồi. Khả năng mất các ghi gần nhất phụ thuộc cấu hình đồng bộ xuống đĩa, ví dụ chính sách `appendfsync`; AOF không tự động đồng nghĩa với không thể mất dữ liệu.

Có thể kết hợp các cơ chế tùy yêu cầu. **Replication bất đồng bộ không thay thế cho bảo đảm lưu bền mạnh**: một ghi đã được primary xác nhận vẫn có thể chưa đến replica trước khi xảy ra failover. Vì vậy, khi dữ liệu có giá trị tài chính hoặc bắt buộc toàn vẹn qua nhiều bảng, cần cân nhắc RDBMS và cơ chế giao dịch, backup, recovery của nó.

## 5. Giao dịch, đồng thời và tính nhất quán

Một khác biệt quan trọng nằm ở **phạm vi bất biến nghiệp vụ** mà hệ thống cần duy trì.

| Yêu cầu | Công cụ thường phù hợp | Lý do |
| --- | --- | --- |
| Tăng một bộ đếm dùng chung giữa các instance | Redis `INCR` hoặc Memcached increment | Tránh tự thực hiện vòng đọc–sửa–ghi có tranh chấp ở nhiều tiến trình |
| Cập nhật một mục cache nếu chưa bị ai thay đổi | Memcached CAS; Redis `WATCH` hoặc script | Kiểm soát cập nhật cạnh tranh ở phạm vi mục/khóa |
| Thực hiện nhiều lệnh Redis mà client khác không xen giữa | Redis `MULTI`/`EXEC` hoặc script | Các lệnh trong `EXEC` được thực thi theo thứ tự, không bị lệnh client khác chen vào |
| Chuyển tiền giữa hai tài khoản, bảo toàn số dư | Giao dịch RDBMS và ràng buộc thích hợp | Cần rollback, xử lý đồng thời và bất biến dữ liệu qua nhiều bản ghi |
| Liệt kê thông tin kết hợp từ nhiều bảng với bộ lọc mới | RDBMS/SQL | Truy vấn quan hệ là chức năng cốt lõi |

**Không đánh đồng `MULTI`/`EXEC` với giao dịch SQL ACID.** Redis thực thi các lệnh đã xếp hàng bằng `EXEC`, nhưng không tự rollback toàn bộ những lệnh đã chạy khi một lệnh phát sinh lỗi lúc thực thi. `WATCH` hỗ trợ kiểm soát lạc quan nếu các khóa liên quan thay đổi trước `EXEC`; scripting hoặc Functions phù hợp khi cần gói logic nguyên tử phía server. Trong Redis Cluster, lệnh nhiều khóa còn chịu ràng buộc về việc những khóa đó phải nằm cùng hash slot đối với các thao tác yêu cầu cùng slot.

**Memcached CAS không biến Memcached thành RDBMS.** CAS cho phép một client tránh ghi đè mục đã thay đổi, nhưng không cung cấp giao dịch nhiều mục hay ràng buộc khóa ngoại. Đồng thời, RDBMS cần chọn mức isolation và cách khóa/phối hợp giao dịch thích hợp; gọi “ACID” không có nghĩa mọi câu lệnh ghép vào nhau đều tránh được mọi race condition.

## 6. Khả năng mở rộng, tính sẵn sàng và hiệu năng

### Mở rộng không chỉ là thêm RAM

- **Memcached:** thường dùng nhiều node độc lập. Client hoặc proxy quyết định phân phối khóa giữa các node, chẳng hạn qua consistent hashing. Khi một node rời cụm, một phần cache không còn truy cập được; ứng dụng nạp lại từ nguồn dữ liệu chính. Memcached không tự cung cấp một hệ thống replication/failover dữ liệu như Redis Sentinel hoặc Cluster.
- **Redis:** có thể dùng replica để mở rộng một số nhu cầu đọc và hỗ trợ phục hồi; Sentinel giám sát và hỗ trợ failover cho triển khai replication. Redis Cluster chia các khóa vào hash slot trên nhiều primary, cho phép phân vùng dữ liệu và mở rộng dung lượng, nhưng thêm độ phức tạp về đa khóa, hot key, resharding và client hỗ trợ cluster.
- **RDBMS:** có thể sử dụng index, read replica, partitioning, connection pool và sharding tùy hệ thống. Ghi xuyên nhiều phân vùng và giao dịch phức tạp làm bài toán mở rộng khó hơn, nhưng cơ sở dữ liệu vẫn là nơi phù hợp để bảo vệ ràng buộc nghiệp vụ khi được triển khai đúng.

### Đừng mặc định Redis luôn nhanh hơn Memcached

Cả Redis và Memcached đều có thể đáp ứng truy cập cache với độ trễ thấp. Memcached tập trung vào thao tác cache đơn giản và có kiến trúc đa luồng; Redis có mô hình thực thi lệnh chủ yếu qua event loop, đồng thời sử dụng các cơ chế xử lý I/O và công việc nền tùy phiên bản/cấu hình. Công nghệ nào cho throughput cao hơn tùy tỷ lệ đọc/ghi, kích thước giá trị, số kết nối, mạng, số node, phân bố khóa, lệnh sử dụng và cách client triển khai.

Một bài benchmark chỉ đo `GET` của giá trị nhỏ không chứng minh hệ thống đó phù hợp cho pipeline Stream hay giao dịch nghiệp vụ. Khi đo thực tế, cần quan sát độ trễ **p95/p99**, throughput, cache-hit ratio, tỷ lệ eviction, kích thước bộ nhớ, số kết nối, timeout, mức sử dụng CPU và ảnh hưởng khi cache miss hàng loạt. Đặc biệt với Redis, lệnh xử lý toàn bộ tập lớn hoặc script chạy lâu có thể ảnh hưởng độ trễ các client khác.

## 7. Ví dụ kiến trúc: dịch vụ bán hàng Java

Một dịch vụ bán hàng cần hiển thị thông tin sản phẩm, ghi đơn và đếm lượt xem. Cách phân vai thường hợp lý là:

```mermaid
flowchart LR
    U[Trình duyệt / Mobile] --> A[Java API]
    A -->|GET / SET EX cho dữ liệu thường đọc| C[(Redis hoặc Memcached)]
    A -->|SQL: giao dịch và ràng buộc| D[(PostgreSQL / MySQL)]
    A -->|INCR lượt xem, ZADD xếp hạng| R[(Redis)]
    D -->|Dữ liệu nguồn khi cache miss| A
```

Trong sơ đồ, hai nhãn Redis là **hai vai trò logic**; tùy quy mô có thể sử dụng chung một cụm hoặc tách thành các triển khai khác nhau. Các quyết định quan trọng:

1. **Giá sản phẩm và tồn kho:** lưu trong RDBMS làm dữ liệu có thẩm quyền. Kiểm tra tồn kho và ghi đơn trong giao dịch phù hợp; không nên chỉ dựa trên một giá trị cache có thể hết hạn hoặc sai lệch.
2. **Thông tin sản phẩm hiển thị thường xuyên:** cache trong Redis hoặc Memcached với TTL và cơ chế vô hiệu hóa khi cập nhật.
3. **Lượt xem và bảng xếp hạng:** Redis cung cấp `INCR` và Sorted Set để cập nhật nhanh giữa nhiều instance Java; xác định rõ dữ liệu nào cần đồng bộ/lưu về nguồn bền vững.
4. **Thông báo sự kiện:** nếu cần consumer group và cơ chế xác nhận, xem xét Redis Streams cùng chính sách xử lý lại, retention, persistence và idempotency; Memcached không cung cấp Stream.

### Luồng cache-aside: cả Redis và Memcached đều dùng được

```text
readProduct(productId):
    key = "cache:product:" + productId
    cached = cache.get(key)          # Redis GET hoặc Memcached get
    if cached exists:
        return deserialize(cached)

    product = database.queryById(productId)
    if product exists:
        cache.set(key, serialize(product), ttl=300)
    return product

updateProduct(productId, changes):
    database.transaction:
        database.update(productId, changes)
    cache.delete("cache:product:" + productId)
```

Đây là **mã giả** theo tinh thần Java service, không phải API chung có thể chạy nguyên xi với Lettuce, Jedis hoặc một client Memcached. Trong một triển khai thực tế, các request đồng thời có thể tạo race giữa nạp cache và xóa cache; cần chiến lược kiểm soát nhất quán phù hợp (chẳng hạn versioning), timeout khi cache lỗi và tránh nhiều request cùng nạp một khóa (*cache stampede*).

Nếu yêu cầu chỉ là “đọc lại kết quả truy vấn đắt đỏ trong vài phút”, Memcached có thể là lựa chọn đủ gọn. Nếu cần bổ sung bộ đếm, tập hợp, xếp hạng, TTL và xử lý sự kiện trong cùng hệ thống, Redis đem lại các cấu trúc tiện dụng. Còn giao dịch đặt hàng vẫn nên dựa vào database phù hợp để bảo vệ dữ liệu quan trọng.

## 8. Chọn công nghệ bằng các câu hỏi cụ thể

Trước khi chọn, hãy tự trả lời các câu hỏi sau:

| Câu hỏi | Khi câu trả lời là… | Ưu tiên cân nhắc |
| --- | --- | --- |
| Nếu mất toàn bộ dữ liệu, có nạp lại từ nguồn khác được không? | Có, cache thuần túy | Memcached hoặc Redis làm cache |
| Chỉ cần `get`/`set`/`delete` và TTL? | Có, không dùng cấu trúc khác | Memcached có thể đủ; Redis cũng đáp ứng |
| Cần tăng bộ đếm, kiểm tra tập thành viên, duy trì thứ hạng? | Có, cần phép toán trực tiếp trên server | Redis |
| Cần join, truy vấn nhiều điều kiện, khóa ngoại, giao dịch nhiều bản ghi? | Có | RDBMS |
| Dữ liệu phải phục hồi sau restart? | Có | RDBMS hoặc Redis được thiết kế persistence phù hợp, tùy yêu cầu mất dữ liệu |
| Cần stream có nhóm consumer và xác nhận? | Có | Đánh giá Redis Streams cùng yêu cầu vận hành và độ bền; so sánh thêm broker chuyên dụng khi cần |
| Nhiều ứng dụng/nhiều node cùng truy cập? | Có | Cả ba đều hỗ trợ ở những mức khác nhau; kiểm tra clustering, replication, kết nối và failover |

### Ba ví dụ chọn sai thường gặp

**Tình huống A — lưu số dư ví điện tử chỉ trong Memcached.** Cache có thể bị loại bỏ và không có giao dịch đa mục. Khi mất dữ liệu hoặc cập nhật cạnh tranh, số dư sai lệch. Nên giữ sổ cái và các cập nhật giao dịch trong hệ thống lưu trữ có ràng buộc, dùng cache nếu cần phục vụ đọc nhanh.

**Tình huống B — dùng Redis như bảng SQL rồi cần truy vấn ad hoc mọi thuộc tính.** Ứng dụng phải xây nhiều khóa/chỉ mục phụ, duy trì đồng bộ các khóa và viết logic tra cứu phức tạp. Khi trọng tâm là truy vấn quan hệ đa dạng, RDBMS thường là thiết kế tự nhiên hơn.

**Tình huống C — đưa Redis vào chỉ vì nghĩ Redis luôn nhanh hơn Memcached.** Nếu workload chỉ là cache các blob theo khóa, lựa chọn nên dựa trên benchmark thực tế, yêu cầu vận hành, TTL/eviction, chi phí và hệ sinh thái client. Không có kết luận tốc độ tổng quát đúng cho mọi workload.

## 9. Kiểm tra hiểu bài

1. Một khóa cache chứa JSON sản phẩm bị mất sau khi node khởi động lại. Nếu database vẫn có dữ liệu, đây là sự cố cần xử lý ra sao? Vì sao Redis và Memcached đều có thể làm cache trong trường hợp này?
2. Ứng dụng muốn duy trì bảng xếp hạng top 10 được cập nhật mỗi giây. Redis có lợi thế gì so với Memcached? Khi nào cần lưu điểm ở database chính?
3. Redis có `MULTI`/`EXEC` và AOF. Vì sao vẫn không nên coi nó tương đương PostgreSQL/MySQL trong nghiệp vụ chuyển tiền?
4. Nếu Redis Cluster mất một primary ngay sau khi ghi, vì sao replication không bảo đảm mọi ghi đã xác nhận đều được giữ lại?
5. Những chỉ số nào cần đo trước khi khẳng định một triển khai Redis hoặc Memcached làm cache hiệu quả hơn?

**Ghi nhớ:** Dùng **Memcached** khi cần lớp cache đơn giản, có thể nạp lại; dùng **Redis** khi cần key–value độ trễ thấp kèm cấu trúc dữ liệu, thao tác nguyên tử và các khả năng như TTL, replication, Stream hoặc persistence; dùng **RDBMS** khi dữ liệu cần quan hệ, truy vấn SQL và bảo toàn bất biến nghiệp vụ bằng giao dịch. Ba hệ thống thường **bổ trợ nhau** trong một kiến trúc, với trách nhiệm rõ ràng cho từng loại dữ liệu.
