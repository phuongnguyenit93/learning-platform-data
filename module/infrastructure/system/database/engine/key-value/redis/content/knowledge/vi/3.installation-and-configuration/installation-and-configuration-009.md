# Nạp dữ liệu mẫu và đặt lại môi trường thực hành Redis

Khi học Redis, một bộ dữ liệu nhỏ nhưng có cấu trúc giúp kiểm tra lệnh, so sánh các kiểu dữ liệu và quan sát TTL, bộ nhớ, persistence hay hành vi của Java client. Tuy nhiên, dữ liệu do lần thực hành trước để lại rất dễ làm sai kết quả: bộ đếm đã bị tăng, Set chứa thành viên cũ, Stream có nhiều sự kiện hơn dự kiến hoặc khóa cache đã hết hạn. Vì thế, **nạp dữ liệu mẫu (seeding)** và **đặt lại môi trường (reset)** phải là những thao tác có phạm vi rõ ràng, có thể lặp lại và kiểm chứng được.

Bài học thuộc chương **Cài đặt và cấu hình** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Bộ dữ liệu mẫu sẽ đi qua String, Hash, List, Set, Sorted Set, Streams và TTL; cách tổ chức này cũng chuẩn bị cho những bài sau về cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng. Toàn bộ ví dụ sử dụng Redis riêng cho lab. Không dùng các thao tác xóa toàn bộ cơ sở dữ liệu trên một Redis đang phục vụ ứng dụng.

## 1. Xác định mục tiêu và mức độ đặt lại

Trong tài liệu này, một **fixture** là tập khóa cùng giá trị đã biết trước, có thể nạp lại để tái hiện một tình huống. Ví dụ, nếu trong bảng xếp hạng chỉ có hai học viên với điểm 95 và 80, người học có thể biết ngay câu lệnh trả về ai đứng đầu.

Có ba mức reset khác nhau:

| Mức | Thao tác | Dữ liệu bị ảnh hưởng | Khi nên dùng |
| --- | --- | --- | --- |
| **Reset fixture** | Xóa đúng các khóa của bộ dữ liệu mẫu rồi nạp lại | Chỉ những khóa được liệt kê trong fixture | Lặp lại bài tập, không làm mất dữ liệu khác |
| **Reset namespace** | Xác định và xóa những khóa có cùng tiền tố, sau đó nạp lại | Mọi khóa thuộc tiền tố đó | Khi bài tập có phát sinh thêm khóa; cần kiểm soát phạm vi cẩn thận |
| **Tạo lại Redis lab riêng** | Dừng container dùng `--rm` và tạo container mới, không gắn volume dữ liệu | Trạng thái của container lab đó | Khi muốn bắt đầu hoàn toàn sạch để kiểm tra từ đầu |

Một khóa Redis được định danh bằng toàn bộ tên khóa, chẳng hạn `lab:seed:v1:course:42`. Dấu `:` chỉ là quy ước đặt tên; Redis không tạo thư mục hoặc tự cấp quyền theo tiền tố. Chúng ta dùng `lab:seed:v1:` để phân biệt fixture với khóa của ứng dụng khác.

**Đầu ra mong đợi:** sau khi chạy các lệnh nạp, người học kiểm tra được kiểu, giá trị và số phần tử của từng khóa; sau khi reset và nạp lại, các giá trị kiểm tra có thể lặp lại. ID do Stream tự sinh sẽ khác nhau giữa các lần nạp vì chứa thông tin về thứ tự/thời điểm tạo sự kiện.

## 2. Tạo một Redis cô lập cho bài thực hành

Cần Docker Engine/Docker Desktop đang hoạt động và quyền tải image Redis. Ví dụ chọn `redis:7.4` để các lệnh nhất quán trong lab; trong dự án thật hãy dùng phiên bản được hệ thống hỗ trợ và pin image phù hợp.

Chạy các lệnh sau trong **terminal của máy host** (PowerShell hoặc Bash):

```bash
docker pull redis:7.4
docker run --name redis-seed-lab --rm -d -p 127.0.0.1:6389:6379 redis:7.4
docker exec redis-seed-lab redis-cli PING
```

Kết quả của `PING` là `PONG` khi server đã sẵn sàng. Cổng **6389 trên host** được nối với cổng **6379 trong container**, và việc publish chỉ giới hạn trên `127.0.0.1` của máy host. Redis lab này không dùng tài khoản/mật khẩu mẫu, nên chỉ dành cho thực hành cục bộ và không được mở cổng Redis ra mạng công cộng.

Vào Redis CLI tương tác:

```bash
docker exec -it redis-seed-lab redis-cli
```

Tất cả các khối lệnh có nhãn `redis` ở phần tiếp theo được nhập **bên trong phiên `redis-cli`** này. Không cần tự thêm `docker exec` trước từng lệnh. Khi xong, gõ `exit` để quay về terminal host.

> Nếu tên `redis-seed-lab` đã tồn tại, hãy xác định đó có phải container lab của mình không trước khi dừng hoặc xóa. Không tự động xóa một container chỉ vì trùng tên.

### Kiểm tra đang kết nối đúng server

```redis
PING
INFO server
DBSIZE
```

`DBSIZE` cho biết số khóa trong database hiện chọn, **không chỉ khóa của fixture**. Với container mới tạo và chưa có dữ liệu, thường là 0. Không dựa vào kết quả này để kết luận một Redis dùng chung đã sạch. Nếu kết nối qua host bằng một `redis-cli` cài sẵn, cổng là `6389`; lệnh `redis-cli` chạy **trong container** sử dụng cổng nội bộ `6379`.

## 3. Thiết kế bộ dữ liệu mẫu có thể kiểm chứng

Giả sử nền tảng học trực tuyến có một khóa học Redis, hai học viên, ba bài học gần đây, bảng xếp hạng và một luồng sự kiện. Tất cả khóa dùng tiền tố `lab:seed:v1:`:

| Khóa | Kiểu | Vai trò | Giá trị chính kỳ vọng |
| --- | --- | --- | --- |
| `lab:seed:v1:course:42:title` | String | Tên khóa học | `Redis Basics` |
| `lab:seed:v1:course:42:details` | Hash | Thuộc tính khóa học | `price_vnd=390000` |
| `lab:seed:v1:learner:7` | Hash | Hồ sơ học viên thứ nhất | `name=An` |
| `lab:seed:v1:learner:8` | Hash | Hồ sơ học viên thứ hai | `name=Binh` |
| `lab:seed:v1:course:42:learners` | Set | Các học viên tham gia | 2 phần tử duy nhất |
| `lab:seed:v1:course:42:recent-lessons` | List | Danh sách bài học theo thứ tự | 3 phần tử |
| `lab:seed:v1:course:42:leaderboard` | Sorted Set | Xếp hạng theo điểm | `learner:7` có 95 điểm |
| `lab:seed:v1:course:42:events` | Stream | Hai sự kiện học tập | 2 bản ghi |
| `lab:seed:v1:course:42:views` | String số nguyên | Bộ đếm lượt xem | `12` |
| `lab:seed:v1:cache:course:42` | String có TTL | Bản cache JSON | TTL ban đầu 300 giây |

Những giá trị này là **dữ liệu giả lập**, không đại diện cho người dùng hoặc đơn hàng thật. Sử dụng ID ổn định giúp lệnh kiểm tra dễ dự đoán; riêng ID của Stream và TTL là các giá trị thay đổi theo thời gian.

## 4. Nạp fixture bằng redis-cli

### Bước 1 — Xóa chính xác những khóa thuộc fixture

Trước khi nạp, loại bỏ các giá trị cũ của **10 khóa đã liệt kê**, để không tăng số phần tử hoặc tích lũy Stream qua mỗi lần chạy:

```redis
UNLINK lab:seed:v1:course:42:title lab:seed:v1:course:42:details lab:seed:v1:learner:7 lab:seed:v1:learner:8 lab:seed:v1:course:42:learners lab:seed:v1:course:42:recent-lessons lab:seed:v1:course:42:leaderboard lab:seed:v1:course:42:events lab:seed:v1:course:42:views lab:seed:v1:cache:course:42
```

`UNLINK` gỡ khóa khỏi keyspace và giải phóng phần lớn bộ nhớ bất đồng bộ; `DEL` cũng xóa khóa nhưng có thể tốn thời gian hơn khi giải phóng cấu trúc lớn. Kết quả trả về là **số khóa thực sự được gỡ**, không nhất thiết bằng 10 nếu đây là lần đầu nạp hoặc cache đã hết hạn. Sau lệnh, các khóa nêu trên không còn truy cập được.

Việc xóa trước khi nạp có chủ đích: `SADD` không thêm trùng phần tử, nhưng `RPUSH` vẫn nối thêm phần tử vào List, còn `XADD` luôn thêm sự kiện mới. Không xóa Stream trước lần nạp thứ hai thì `XLEN` sẽ lớn hơn kỳ vọng.

### Bước 2 — Tạo String và Hash

```redis
SET lab:seed:v1:course:42:title "Redis Basics"
HSET lab:seed:v1:course:42:details title "Redis Basics" level "beginner" price_vnd "390000"
HSET lab:seed:v1:learner:7 name "An" level "beginner"
HSET lab:seed:v1:learner:8 name "Binh" level "intermediate"
SET lab:seed:v1:course:42:views 12
```

`HSET` lưu một tập field–value dưới cùng một khóa Hash. Giá trị `390000` được lưu như chuỗi; nếu cần tính tiền chính xác và giao dịch nghiệp vụ, việc thiết kế nguồn dữ liệu chính thuộc về database và ứng dụng, không thể suy ra Redis sẽ tự bảo đảm mọi ràng buộc tài chính.

### Bước 3 — Tạo Set, List và Sorted Set

```redis
SADD lab:seed:v1:course:42:learners learner:7 learner:8 learner:7
RPUSH lab:seed:v1:course:42:recent-lessons lesson:01 lesson:02 lesson:03
ZADD lab:seed:v1:course:42:leaderboard 95 learner:7 80 learner:8
```

- `SADD` sẽ không lưu `learner:7` hai lần; Set có **2 phần tử**.
- `RPUSH` thêm lần lượt vào cuối List; `LRANGE 0 -1` hiển thị `lesson:01`, `lesson:02`, `lesson:03` theo thứ tự đó.
- `ZADD` gắn điểm cho từng thành viên; `ZREVRANGE` lấy thành viên theo điểm **giảm dần**.

### Bước 4 — Thêm hai bản ghi vào Stream

```redis
XADD lab:seed:v1:course:42:events * event enrolled learner_id 7 course_id 42
XADD lab:seed:v1:course:42:events * event lesson_completed learner_id 7 lesson_id 01
```

Ký hiệu `*` yêu cầu Redis tự sinh ID bản ghi. Mỗi lần nạp lại, ID có thể khác; khi kiểm tra phải so sánh **số bản ghi, thứ tự và field**, không so khớp cứng một ID. Stream cho phép đọc lại lịch sử còn được lưu, khác với Pub/Sub vốn không giữ thông báo để subscriber vắng mặt đọc lại.

### Bước 5 — Nạp một khóa cache có TTL

```redis
SET lab:seed:v1:cache:course:42 "{\"id\":42,\"title\":\"Redis Basics\"}" EX 300
TTL lab:seed:v1:cache:course:42
```

`EX 300` đặt thời hạn 300 giây. Redis lưu chuỗi JSON như một **String**, không tự chuyển thành Hash. Vì khóa đang đếm ngược tới hạn hết hạn, `TTL` thường trả về số nguyên dương nhỏ hơn hoặc bằng 300. Sau khi hết hạn, khóa trở thành không tồn tại đối với lệnh đọc và `TTL` trả về `-2`. Nếu khóa có tồn tại nhưng không gắn thời hạn, `TTL` trả về `-1`.

**Bộ fixture sau khi nạp:** 9 khóa không đặt TTL và một khóa cache có TTL. Khi người học kiểm tra muộn hơn 5 phút, việc khóa cache biến mất là hành vi bình thường, không phải lỗi nạp.

## 5. Xác minh dữ liệu mẫu trước khi làm bài

Vẫn trong Redis CLI, thực hiện các lệnh đọc dưới đây:

```redis
GET lab:seed:v1:course:42:title
TYPE lab:seed:v1:course:42:details
HGET lab:seed:v1:course:42:details price_vnd
HGET lab:seed:v1:learner:7 name
SCARD lab:seed:v1:course:42:learners
SISMEMBER lab:seed:v1:course:42:learners learner:7
LLEN lab:seed:v1:course:42:recent-lessons
LRANGE lab:seed:v1:course:42:recent-lessons 0 -1
ZCARD lab:seed:v1:course:42:leaderboard
ZREVRANGE lab:seed:v1:course:42:leaderboard 0 -1 WITHSCORES
XLEN lab:seed:v1:course:42:events
XRANGE lab:seed:v1:course:42:events - + COUNT 10
GET lab:seed:v1:course:42:views
TYPE lab:seed:v1:cache:course:42
TTL lab:seed:v1:cache:course:42
```

| Kiểm tra | Kết quả kỳ vọng ngay sau nạp | Diễn giải |
| --- | --- | --- |
| `GET ...:title` | `Redis Basics` | String được ghi đúng |
| `TYPE ...:details` | `hash` | Kiểu dữ liệu không phải JSON String |
| `HGET ... price_vnd` | `390000` | Truy cập trực tiếp một field |
| `HGET ...learner:7 name` | `An` | Hồ sơ học viên |
| `SCARD ...:learners` | `2` | Phần tử trùng trong Set không được lưu thêm |
| `SISMEMBER ... learner:7` | `1` | Học viên thuộc tập |
| `LLEN ...:recent-lessons` | `3` | List có ba phần tử |
| `LRANGE ... 0 -1` | `lesson:01` → `lesson:03` | Danh sách theo thứ tự đã thêm |
| `ZCARD ...:leaderboard` | `2` | Hai học viên trên bảng xếp hạng |
| `ZREVRANGE ... WITHSCORES` | `learner:7` / 95 trước `learner:8` / 80 | Sắp xếp giảm theo điểm |
| `XLEN ...:events` | `2` | Hai sự kiện trong Stream |
| `GET ...:views` | `12` | Bộ đếm bắt đầu ở giá trị xác định |
| `TYPE ...:cache:course:42` | `string`, hoặc `none` nếu đã hết hạn | JSON được lưu dưới dạng String |
| `TTL ...:cache:course:42` | Ban đầu trong khoảng 0–300; sau hạn là `-2` | TTL có thay đổi theo thời gian |

Redis không cam kết thứ tự phần tử mà `SMEMBERS` trả về; tương tự, khi đọc toàn bộ Hash bằng `HGETALL`, không nên dựa vào thứ tự hiển thị các field. Những bài kiểm thử phải so sánh **tập phần tử hoặc field–value** thay vì thứ tự không được bảo đảm.

Để xem những khóa thuộc fixture, từ **terminal host** có thể chạy:

```bash
docker exec redis-seed-lab redis-cli --scan --pattern "lab:seed:v1:*"
```

Lệnh `--scan` dùng cách duyệt tăng dần với `SCAN`; thứ tự in ra không ổn định. Nếu vừa xóa hoặc tạo khóa trong lúc duyệt, kết quả còn phụ thuộc thay đổi đồng thời. Trong CLI tương tác, `SCAN 0 MATCH lab:seed:v1:* COUNT 50` chỉ trả về **một lượt** và con trỏ tiếp theo; nếu con trỏ khác 0, phải tiếp tục để duyệt hết. Tránh dùng `KEYS *` trên Redis có nhiều khóa vì lệnh quét toàn bộ keyspace trong một lượt có thể gây chậm server.

## 6. Thử thay đổi dữ liệu rồi reset fixture

Đầu tiên, thực hiện ba thao tác nhỏ để tạo sai khác so với dữ liệu ban đầu:

```redis
INCR lab:seed:v1:course:42:views
SADD lab:seed:v1:course:42:learners learner:9
XADD lab:seed:v1:course:42:events * event reviewed learner_id 8 course_id 42
GET lab:seed:v1:course:42:views
SCARD lab:seed:v1:course:42:learners
XLEN lab:seed:v1:course:42:events
```

Ba số cuối dự kiến lần lượt là **13**, **3** và **3** nếu fixture ban đầu chưa bị chỉnh sửa theo cách khác. Khi bạn cần bắt đầu bài mới, hãy:

1. Thực hiện lại `UNLINK` với **đúng 10 khóa** ở bước 1, phần 4.
2. Chạy lại các lệnh tạo dữ liệu ở bước 2–5 của phần 4.
3. Chạy lại các phép kiểm tra ở phần 5; `views` trở về 12, `SCARD` trở về 2 và `XLEN` trở về 2.

Vì lệnh reset chỉ nêu tên các khóa đã biết, nó không xóa những khóa khác mà học viên hoặc một ứng dụng khác có thể tạo trong cùng Redis. Cách này dễ review và an toàn hơn việc xóa một database đang được chia sẻ.

### Nếu bài tập tạo thêm các khóa mới trong namespace

Một số bài về Java, cache và concurrency có thể tạo thêm khóa như `lab:seed:v1:lock:*` hoặc `lab:seed:v1:request:*`. Khi đó, `UNLINK` danh sách 10 khóa không loại bỏ những khóa mới. Cách xử lý:

- **Trên Redis lab riêng:** tạo lại container theo phần 7 để xóa toàn bộ trạng thái của lab.
- **Trên Redis dùng chung:** chỉ xóa thêm các khóa có chủ sở hữu và mục đích đã xác nhận; liệt kê bằng `SCAN` hoặc `redis-cli --scan --pattern "lab:seed:v1:*"`, kiểm tra danh sách trước rồi dùng `UNLINK` với **các tên khóa cụ thể**.

Không coi tiền tố là hàng rào bảo mật: nhiều ứng dụng có thể vô tình dùng cùng tiền tố. Nếu chưa chắc namespace được dành riêng, không xóa theo mẫu hàng loạt. Cũng không dùng `FLUSHALL` hoặc `FLUSHDB` để “dọn nhanh” một Redis đang dùng chung: `FLUSHDB` xóa tất cả khóa trong database hiện tại; `FLUSHALL` xóa các khóa của mọi database trên instance đó. Việc chọn database khác bằng `SELECT` cũng không thay thế cô lập triển khai và không phải lựa chọn trên Redis Cluster (Cluster chỉ hỗ trợ database 0).

## 7. Đặt lại hoàn toàn Redis container dùng cho lab

Khi cần khởi đầu sạch, ví dụ để kiểm tra chênh lệch trạng thái trước/sau restart, việc **tạo lại Redis container riêng** là phương án dễ xác nhận nhất. Lab ở phần 2 sử dụng `--rm` và **không gắn volume dữ liệu** do người học quản lý.

Trước tiên gõ `exit` để rời Redis CLI. Tiếp đó, ở terminal host:

```bash
docker stop redis-seed-lab
docker run --name redis-seed-lab --rm -d -p 127.0.0.1:6389:6379 redis:7.4
docker exec redis-seed-lab redis-cli PING
docker exec redis-seed-lab redis-cli GET lab:seed:v1:course:42:title
docker exec redis-seed-lab redis-cli DBSIZE
```

Khi container cũ dừng, Docker loại bỏ container vì có `--rm`; container mới bắt đầu với môi trường dữ liệu sạch nếu không có volume/bind mount chung. Do đó `GET ...:title` trả về nil và `DBSIZE` thông thường bằng 0. Sau đó hãy vào `docker exec -it redis-seed-lab redis-cli` để nạp lại fixture theo phần 4.

**Phân biệt restart và tạo lại:** `docker restart redis-seed-lab` khởi động lại **cùng container**, có thể sử dụng dữ liệu persistence còn nằm trong filesystem/volume của container nếu được cấu hình. Lệnh `docker stop` rồi `docker run` ở trên tạo ra container mới và không sử dụng lại nơi lưu dữ liệu của phiên lab cũ. Nếu môi trường được cấu hình với Docker named volume, bind mount hoặc hệ thống lưu trữ bền, việc tạo lại container **không tự động xóa dữ liệu trong volume đó**.

### Khi thực hành với volume và persistence

Nếu chuyển sang bài thử AOF/RDB và gắn một volume vào `/data`, nên giữ lại dữ liệu qua nhiều lần tạo container để kiểm tra phục hồi. Muốn reset thật sự phải xử lý dữ liệu trong **volume lab đã được xác định chính xác**, sau khi chắc chắn không có workload nào khác sử dụng. Đừng xóa volume chỉ để làm biến mất một lỗi: có thể mất luôn bằng chứng để chẩn đoán persistence hoặc những khóa còn cần cho bài kiểm tra.

Việc Redis có snapshot hoặc AOF không làm thay đổi quy tắc reset: **phải xác định đúng nguồn dữ liệu đang được mount**. Bài lab này dùng container không có volume tái sử dụng nhằm tách biệt thao tác nạp dữ liệu mẫu với bài thực hành lưu bền ở phần sau của mô-đun.

## 8. Tích hợp việc nạp dữ liệu với ứng dụng Java và bài kiểm thử

Khi chuyển từ CLI sang Jedis, Lettuce hoặc Spring Data Redis, nên giữ cùng quy ước tên khóa và dữ liệu kiểm tra. Ví dụ, ứng dụng Java có thể đọc `lab:seed:v1:course:42:details` bằng API Hash, kiểm tra `SCARD` hoặc thực hiện `INCR` trên `...:views`.

Một quy trình kiểm thử tích hợp có thể thực hiện theo thứ tự:

```mermaid
flowchart TD
    A[Tạo Redis lab riêng] --> B[Xóa đúng khóa fixture]
    B --> C[Nạp String/Hash/Set/List/ZSet/Stream và TTL]
    C --> D[Kiểm tra giá trị và số phần tử]
    D --> E[Chạy ứng dụng Java và bài kiểm thử]
    E --> F[Đọc lại khóa, ghi nhận khác biệt]
    F --> B
```

Để giảm tình huống kiểm thử lúc đỗ lúc trượt (*flaky test*):

- Mỗi test nên biết **trạng thái đầu vào** và những khóa nó được phép thay đổi. Nếu các test chạy song song, dùng namespace riêng theo test hoặc một Redis/container riêng, không để hai test cùng xóa fixture của nhau.
- Đừng so sánh cố định ID do `XADD *` sinh ra hoặc giá trị `TTL` đúng bằng 300 sau một khoảng thời gian không xác định.
- Kiểm tra `TYPE` trước khi dùng lệnh của kiểu dữ liệu khác. Nếu khóa String được truy cập bằng `HGET`, Redis sẽ trả lỗi `WRONGTYPE`.
- Nếu test dùng cache-aside, dữ liệu được ghi vào Redis có thể hết hạn. Hãy khởi tạo lại fixture trước từng nhóm test phụ thuộc vào cache.
- Không để test chỉ thành công khi toàn bộ dữ liệu Redis cũ vẫn còn. Một bài kiểm thử tốt cần chạy được sau khi dựng lab mới hoàn toàn.

Khi cần nạp hàng chục nghìn bản ghi, tránh gửi một khối lệnh `XADD`/`HSET` dài không kiểm soát hoặc dùng `KEYS *` để dọn dữ liệu. Redis client hỗ trợ **pipelining** để giảm số lượt mạng; có thể nạp theo lô có kích thước giới hạn và xác minh số bản ghi. Chế độ `redis-cli --pipe` dùng luồng giao thức Redis phù hợp để import; không nên giả định nó tự hiểu mọi tệp văn bản chứa các dòng lệnh CLI như tương tác. Với bài nhập môn này, số lượng lệnh nhỏ nên nạp thủ công giúp nhìn rõ kết quả.

## 9. Xử lý sự cố thường gặp khi seed và reset

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra hoặc khắc phục |
| --- | --- | --- |
| `docker run` báo tên container đã tồn tại | Tên `redis-seed-lab` đã được dùng | Kiểm tra `docker ps -a`, chỉ dừng đúng container lab khi chắc chắn |
| Host port `6389` bị chiếm | Một dịch vụ khác đang lắng nghe | Chọn cổng host khác; không dừng dịch vụ không thuộc lab |
| `PING` báo không kết nối được | Container chưa chạy hoặc Redis chưa sẵn sàng | Kiểm tra `docker ps`, `docker logs redis-seed-lab` và thử lại sau khi server sẵn sàng |
| `WRONGTYPE` | Khóa đã có kiểu khác | Kiểm tra `TYPE <ten-khoa>` rồi reset đúng khóa trước khi seed |
| `XLEN` lớn hơn 2 | Đã chạy `XADD` lại mà chưa xóa Stream cũ | `UNLINK` khóa Stream của fixture và nạp lại hai sự kiện |
| `SCARD` lớn hơn 2 | Bài tập đã thêm thành viên thứ ba | Reset fixture hoặc xóa đúng phần tử do test thêm |
| `TTL` trả `-2` | Khóa cache đã hết hạn hoặc bị xóa | Nạp lại cache; xác minh `EX 300` được áp dụng |
| `TTL` trả `-1` | Khóa còn tồn tại nhưng không có TTL | Kiểm tra lệnh `SET ... EX 300`; có thể đặt lại `EXPIRE` khi đúng mục đích |
| `GET` trả nil sau khi tạo lại container | Đã reset hoàn toàn lab dùng `--rm` | Nạp lại fixture; đây là kết quả mong đợi khi không dùng volume |
| Lệnh ghi trả lỗi `READONLY` hoặc `OOM` | Đang kết nối replica, hoặc chạm chính sách bộ nhớ | Kiểm tra `INFO replication`, `INFO memory` và cấu hình trước khi thử lại |
| Một số khóa không xuất hiện trong `SCAN` một lượt | Chưa đi hết con trỏ hoặc dữ liệu đang thay đổi | Duyệt đến khi con trỏ quay lại 0; tránh kiểm tra trong lúc có ghi liên tục |

Các lỗi `NOAUTH` hoặc `NOPERM` trên môi trường có ACL cho biết client chưa xác thực hoặc không được phép chạy lệnh tương ứng. Không tắt xác thực hay cấp quyền quản trị rộng cho ứng dụng chỉ để chạy fixture; việc seed nên dùng một môi trường và tài khoản được cấp quyền phù hợp.

## 10. Bài tập tự kiểm tra

1. **Kiểm tra tính lặp lại:** nạp fixture, xác minh `SCARD=2`, `XLEN=2`, `views=12`; thực hiện một lần tăng và thêm sự kiện; reset và nạp lại. Hãy giải thích tại sao các số đếm quay về giá trị ban đầu nhưng ID của Stream có thể khác.
2. **Kiểm tra TTL:** nạp cache `EX 300`, xem `TTL`, sau đó dùng `EXPIRE lab:seed:v1:cache:course:42 5` để giảm thời hạn phục vụ thử nghiệm. Đợi khóa hết hạn rồi kiểm tra `GET` và `TTL`. Nêu sự khác biệt giữa `-1` và `-2`.
3. **Kiểm tra phạm vi xóa:** tạo thêm một khóa `lab:other:keep-me` và một khóa `lab:seed:v1:temporary`. Khi dùng `UNLINK` đúng 10 khóa fixture, khóa nào vẫn còn? Cần làm gì để reset cả namespace an toàn?
4. **Kiểm tra môi trường:** so sánh `docker restart redis-seed-lab` với dừng rồi tạo container mới. Dữ liệu nào có khả năng xuất hiện trở lại nếu cấu hình persistence và volume khác nhau?
5. **Chuẩn bị Java client:** viết một test đọc Hash của khóa học và Sorted Set xếp hạng, sau đó chạy test lần thứ hai. Làm thế nào để test không phụ thuộc trạng thái của lần chạy trước?

**Ghi nhớ:** Một môi trường Redis thực hành đáng tin cậy bắt đầu bằng **Redis được cô lập**, fixture có **tiền tố và dữ liệu kỳ vọng rõ ràng**, lệnh nạp **có thể lặp lại**, kiểm tra sau nạp và quy trình reset theo phạm vi xác định. Khi cần xóa dữ liệu, ưu tiên khóa cụ thể của fixture hoặc tạo lại container lab; bảo vệ các database, volume và Redis instance không thuộc bài học. Cách tổ chức này giúp các bài về TTL, cache, Streams, Java client, persistence và chẩn đoán lỗi có kết quả dễ tái hiện.
