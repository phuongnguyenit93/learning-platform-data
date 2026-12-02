# Phân biệt hết hạn, thu hồi do thiếu bộ nhớ và xóa chủ động trong Redis

Khi đọc một khóa Redis và nhận kết quả không tồn tại, ứng dụng thường chỉ biết rằng **dữ liệu không còn truy cập được**. Tuy nhiên, có ít nhất ba nguyên nhân quan trọng: khóa **hết hạn (expiration)** vì TTL, khóa bị **thu hồi (eviction)** để giải phóng bộ nhớ, hoặc khóa bị **xóa chủ động (explicit deletion)** bởi lệnh của ứng dụng hay người vận hành.

Ba cơ chế này khác nhau về **điều kiện kích hoạt, quyền kiểm soát, thời điểm xử lý, tác dụng với TTL, thống kê và cách khôi phục**. Phân biệt đúng đặc biệt quan trọng khi dùng Redis làm cache, lưu session, mã OTP, bộ đếm, dữ liệu String/Hash/Set/Sorted Set, hàng đợi hoặc trạng thái xử lý Streams. Một thao tác GET trả nil **không tự cho biết tại sao khóa đã biến mất**.

Bài thuộc chương **Thời hạn dữ liệu** của module Redis, nhằm giúp thiết kế và vận hành chính sách vòng đời khóa phù hợp với ứng dụng Java, Redis persistence, replication và giới hạn bộ nhớ.

## 1. Bức tranh tổng quan

| Cơ chế | Điều kiện kích hoạt | Ai quyết định? | Có cần TTL? | Quan sát nổi bật |
| --- | --- | --- | --- | --- |
| **Expiration — hết hạn** | Khóa đã qua thời điểm hết hạn được thiết lập | Quy tắc TTL và đồng hồ của Redis | **Có** (trên khóa đó) | Bộ đếm **expired_keys** có thể tăng; sự kiện **expired** nếu bật keyspace notifications |
| **Eviction — thu hồi** | Redis cần giải phóng bộ nhớ do giới hạn **maxmemory**, theo **maxmemory-policy** | Chính sách quản lý bộ nhớ của Redis | **Tùy chính sách** | **evicted_keys** tăng; sự kiện **evicted** nếu bật |
| **Explicit deletion — xóa chủ động** | Client hoặc thao tác quản trị gửi lệnh xóa/thay thế phù hợp | Ứng dụng, job, quản trị viên hoặc quy trình vận hành | **Không** | Kết quả của **DEL**, **UNLINK**, log nghiệp vụ; các sự kiện tương ứng nếu bật |

~~~mermaid
flowchart TD
    A["Khóa Redis không còn tồn tại"] --> B{"Tại sao?"}
    B --> C["Expiration: TTL đã hết"]
    B --> D["Eviction: áp lực maxmemory"]
    B --> E["Explicit deletion: ứng dụng hoặc quản trị"]
    C --> F["TTL/đồng hồ; passive + active expiration"]
    D --> G["maxmemory-policy; evicted_keys"]
    E --> H["DEL, UNLINK, GETDEL, đổi hoặc thay khóa"]
    F --> I["GET/EXISTS có thể thấy khóa đã biến mất"]
    G --> I
    H --> I
~~~

**Nguyên tắc thiết kế:** TTL chỉ là hạn tồn tại tối đa khi khóa không bị tác động bởi các cơ chế khác. Một khóa có TTL 30 phút vẫn **có thể biến mất sớm hơn** vì bị eviction, lệnh DEL, thay thế dữ liệu hoặc sự cố vận hành.

## 2. Hết hạn (expiration): vòng đời dựa trên thời gian

### 2.1. Gắn TTL hoặc thời điểm hết hạn

Các cách thường dùng:

~~~redis
SET cache:product:42 '{"name":"Keyboard"}' EX 300
EXPIRE session:42 1800
PEXPIRE temp:job:17 1500
EXPIREAT legacy:42 1900000000
~~~

- **SET ... EX 300**: đặt String với thời gian sống 300 giây.
- **EXPIRE key 1800**: thiết lập thời gian sống 1.800 giây cho khóa đã tồn tại.
- **PEXPIRE key 1500**: đặt thời gian sống 1.500 mili giây.
- **EXPIREAT key timestamp**: đặt thời điểm hết hạn tuyệt đối theo Unix timestamp tính bằng **giây**; **PEXPIREAT** dùng mili giây.

Nếu đặt thời điểm hết hạn đã qua hoặc cho EXPIRE/PEXPIRE một khoảng không dương, Redis có thể xóa khóa ngay. Lệnh EXPIRE tương ứng thường trả **1** nếu thiết lập được thời hạn cho khóa đang tồn tại, **0** nếu không có khóa để thiết lập.

Đọc thời gian sống còn lại:

~~~bash
redis-cli TTL cache:product:42
redis-cli PTTL cache:product:42
redis-cli EXPIRETIME cache:product:42
~~~

**EXPIRETIME** trả thời điểm hết hạn Unix tính bằng giây (được hỗ trợ từ Redis 7.0); với phiên bản cũ hơn có thể dùng **TTL/PTTL**. Các số đo TTL thay đổi theo thời gian thực nên không kỳ vọng hai lần đọc trả cùng một số.

| Kết quả TTL/PTTL | Ý nghĩa |
| --- | --- |
| Số nguyên không âm | Thời gian còn lại: TTL bằng giây, PTTL bằng mili giây |
| **-1** | Khóa tồn tại nhưng không có thời hạn hết hạn |
| **-2** | Khóa không tồn tại tại thời điểm kiểm tra |

### 2.2. Khóa hết hạn lúc nào?

Redis lưu thời điểm hết hạn, không cần một bộ hẹn giờ riêng cho từng khóa. Có hai cơ chế chính:

1. **Passive/lazy expiration**: khi một lệnh truy cập khóa, Redis kiểm tra xem khóa đã hết hạn chưa. Nếu đã hết, khóa được coi như không tồn tại và có thể được xóa lúc đó.
2. **Active expiration**: Redis định kỳ kiểm tra mẫu khóa có thời hạn để loại bỏ những khóa đã quá hạn ngay cả khi không có client truy cập.

Ví dụ, khóa có TTL 5 giây và không ai đọc suốt 20 giây: từ góc nhìn truy cập sau 20 giây, khóa **đã hết hạn**. Tuy nhiên, Redis có thể chưa giải phóng toàn bộ bộ nhớ của khóa ngay đúng giây thứ năm nếu quá trình active expiration chưa xử lý tới. Một lần GET cũng có thể kích hoạt cơ chế passive expiration.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Redis as Redis
    App->>Redis: SET demo:otp 123456 EX 5
    Redis-->>App: OK
    Note over Redis: Thời điểm hết hạn được lưu
    Note over Redis: Sau hơn 5 giây
    App->>Redis: GET demo:otp
    Redis->>Redis: Kiểm tra hạn đã qua
    Redis-->>App: nil (khóa đã hết hạn)
~~~

**Đừng nhầm thời điểm hết hạn về mặt logic với thời điểm thu hồi bộ nhớ vật lý.** TTL đạt mốc 0 không bảo đảm bộ nhớ RSS của tiến trình giảm ngay lập tức.

### 2.3. TTL thay đổi khi cập nhật khóa

Một số thao tác cập nhật giá trị **giữ nguyên TTL**, số khác **thay thế hoặc xóa TTL**. Đây là nguồn lỗi hay gặp khi xây dựng cache.

~~~bash
redis-cli SET lab:expire:counter "1" EX 120
redis-cli INCR lab:expire:counter
redis-cli TTL lab:expire:counter
# TTL vẫn đang giảm từ khoảng 120 giây
~~~

**INCR** thay đổi giá trị của khóa hiện có mà không xóa hạn hết hạn. Các thao tác chỉnh sửa tại chỗ như **HSET** trên Hash hiện có cũng thường giữ TTL ở cấp khóa.

Ngược lại:

~~~bash
redis-cli SET lab:expire:counter "new-value"
redis-cli TTL lab:expire:counter
# (integer) -1
~~~

**SET** ghi đè giá trị sẽ bỏ TTL hiện có theo mặc định. Nếu muốn giữ TTL khi SET trên phiên bản Redis hỗ trợ, sử dụng:

~~~redis
SET lab:expire:counter "new-value" KEEPTTL
~~~

Với lệnh **PERSIST**, Redis chủ động **xóa thời hạn hết hạn** nhưng **không xóa khóa**:

~~~bash
redis-cli PERSIST lab:expire:counter
redis-cli TTL lab:expire:counter
# -1 nếu khóa vẫn tồn tại
~~~

**PERSIST không phải xóa dữ liệu.** Nó làm khóa trở thành không có TTL.

### 2.4. Những giới hạn của expiration

- Expiration dựa trên thời gian, không phụ thuộc việc Redis có thiếu RAM hay không.
- **maxmemory-policy noeviction** không ngăn khóa đã quá TTL hết hạn.
- TTL có thể thay đổi do thao tác SET, RENAME, COPY, EXPIRE/PEXPIRE hoặc chính sách nghiệp vụ.
- Thời điểm hết hạn được lưu dưới dạng mốc thời gian, nên đồng hồ hệ thống có thể ảnh hưởng đến hành vi expiration, đặc biệt khi điều chỉnh thời gian máy chủ.
- Dùng TTL cho session, OTP hoặc quyền truy cập phải đi kèm kiểm tra quyền ở tầng nghiệp vụ, thay vì giả định khóa chắc chắn tồn tại đến hết toàn bộ TTL.

## 3. Eviction: thu hồi khóa khi bộ nhớ bị giới hạn

### 3.1. maxmemory và maxmemory-policy

Eviction liên quan đến giới hạn bộ nhớ mà Redis được cấu hình cho tập dữ liệu của nó:

~~~conf
maxmemory 1gb
maxmemory-policy allkeys-lru
~~~

- **maxmemory**: ngưỡng Redis dùng để quyết định áp dụng chính sách bộ nhớ.
- **maxmemory-policy**: cách Redis phản ứng khi việc sử dụng bộ nhớ chạm ngưỡng; có thể loại bỏ khóa theo một thuật toán hoặc từ chối thao tác cần thêm bộ nhớ.

Ví dụ, Redis có **maxmemory 1gb** và policy **allkeys-lru**. Khi cần giải phóng bộ nhớ để tiếp tục xử lý một lệnh ghi, Redis có thể chọn những khóa ít được truy cập gần đây theo xấp xỉ LRU và loại bỏ chúng. Khóa được evict có thể đang còn TTL rất dài hoặc **không có TTL**.

Một điểm quan trọng: **maxmemory không phải giới hạn cứng của toàn bộ RAM tiến trình hoặc hệ điều hành**. Các vùng bộ nhớ dùng cho bộ đệm replication, AOF, client buffer, overhead và việc cấp phát/giải phóng bộ nhớ có các đặc điểm riêng. Cần theo dõi Redis **INFO memory** và bộ nhớ thực tế của host/container; không cấp maxmemory bằng toàn bộ RAM sẵn có.

### 3.2. Các chính sách phổ biến

| Chính sách | Nhóm khóa đủ điều kiện | Nguyên tắc lựa chọn |
| --- | --- | --- |
| **noeviction** | Không chủ động evict khóa để tạo chỗ | Khi hết khả năng thêm bộ nhớ, một số lệnh ghi có thể bị từ chối với lỗi OOM. |
| **allkeys-lru** | Tất cả khóa | Ưu tiên xấp xỉ các khóa ít được sử dụng gần đây. |
| **allkeys-lfu** | Tất cả khóa | Ưu tiên xấp xỉ các khóa ít được truy cập theo tần suất. |
| **allkeys-random** | Tất cả khóa | Chọn ngẫu nhiên. |
| **volatile-lru** | Chỉ khóa có đặt TTL | LRU xấp xỉ trong nhóm có TTL. |
| **volatile-lfu** | Chỉ khóa có đặt TTL | LFU xấp xỉ trong nhóm có TTL. |
| **volatile-random** | Chỉ khóa có đặt TTL | Chọn ngẫu nhiên trong nhóm có TTL. |
| **volatile-ttl** | Chỉ khóa có đặt TTL | Ưu tiên gần đến hạn hết hạn, theo thuật toán xấp xỉ. |

Các chính sách **allkeys** có thể thu hồi cả khóa **không có TTL**. Các chính sách **volatile** chỉ có thể chọn khóa có thời hạn hết hạn; nếu không có đủ khóa phù hợp, lệnh cần thêm bộ nhớ có thể gặp lỗi **OOM**.

**volatile-ttl không đồng nghĩa expiration**. Dù khóa còn 5 phút nữa mới hết hạn, Redis vẫn có thể **evict sớm** để giải phóng RAM.

### 3.3. Hệ quả với dữ liệu ứng dụng

Xét ba khóa:

~~~text
cache:product:42  -> TTL 10 phút
session:abc       -> TTL 30 phút
settings:current  -> không có TTL
~~~

Với **allkeys-lru**, cả ba khóa đều có thể được chọn khi Redis cần evict. Không có bảo đảm rằng **settings:current** được giữ lại chỉ vì không có TTL.

Với **volatile-lru**, chỉ hai khóa có TTL là ứng viên eviction. Điều đó **không bảo đảm an toàn cho session**, vì session cũng mang TTL và có thể bị evict trước 30 phút.

Với **noeviction**, Redis không chọn khóa theo eviction để nhường RAM, nhưng vẫn thực thi expiration khi TTL đến hạn và vẫn cho phép các lệnh xóa chủ động. Ngược lại, lệnh ghi cần thêm bộ nhớ có thể gặp lỗi khi vượt giới hạn.

### 3.4. Tại sao tăng maxmemory không giải quyết mọi vấn đề?

Nếu Redis trở thành nơi lưu dữ liệu có tính quyết định (ví dụ số dư, trạng thái hoàn tất đơn hàng, bộ đếm không thể tái tạo) mà vẫn cấu hình **allkeys-lru**, hệ thống có nguy cơ mất dữ liệu bất ngờ theo nghĩa nghiệp vụ. Tăng maxmemory chỉ giảm xác suất trong một khoảng tải nhất định, không thay đổi ngữ nghĩa eviction.

Cần phân loại dữ liệu:

- **Cache có thể xây dựng lại**: có thể chọn allkeys-lru/lfu, kết hợp TTL và cơ chế cache miss.
- **Dữ liệu nghiệp vụ cần tồn tại ổn định**: cân nhắc noeviction cùng kiểm soát dung lượng và độ bền dữ liệu; có thể cần một data store bền vững làm nguồn sự thật.
- **Dữ liệu hỗn hợp**: cân nhắc tách Redis deployment hoặc tổ chức kiến trúc sao cho chính sách eviction không ảnh hưởng lẫn nhau.

Không dùng TTL như cơ chế bảo vệ khỏi eviction; hai cơ chế có thể cùng tác động trên một khóa.

## 4. Xóa chủ động: DEL, UNLINK và các thao tác liên quan

### 4.1. DEL: xóa ngay ở mức logic

~~~redis
DEL key [key ...]
~~~

**DEL** xóa một hoặc nhiều khóa hiện có. Giá trị trả về là **số khóa đã được xóa**, không phải số khóa đã truyền vào.

~~~bash
redis-cli SET lab:delete:a alpha EX 300
redis-cli SET lab:delete:b beta

redis-cli DEL lab:delete:a lab:delete:b lab:delete:missing
# (integer) 2

redis-cli EXISTS lab:delete:a
# (integer) 0
~~~

DEL không cần TTL và không cần Redis bị áp lực bộ nhớ. Người dùng, ứng dụng hoặc công cụ quản trị trực tiếp quyết định thời điểm xóa.

Một lệnh DEL thực hiện xóa khóa về mặt logic một cách nguyên tử trong Redis. Việc giải phóng đối tượng dữ liệu lớn có thể tốn thời gian; chi tiết phụ thuộc cấu hình lazy freeing và kiểu dữ liệu.

### 4.2. UNLINK: xóa khỏi keyspace, giải phóng bộ nhớ theo nền

~~~redis
UNLINK key [key ...]
~~~

**UNLINK** gỡ tham chiếu khóa khỏi keyspace ngay, đồng thời cho phép Redis giải phóng bộ nhớ của giá trị ở luồng nền nếu phù hợp. Lệnh trả về số khóa đã unlink.

~~~bash
redis-cli HSET lab:delete:hash field1 value1 field2 value2
redis-cli UNLINK lab:delete:hash
# (integer) 1

redis-cli EXISTS lab:delete:hash
# (integer) 0
~~~

Từ góc nhìn ứng dụng, khóa đã biến mất sau UNLINK thành công, nhưng bộ nhớ vật lý có thể chưa được thu hồi ngay. Điều này hữu ích khi muốn loại bỏ List/Hash/Set/Sorted Set lớn mà hạn chế thời gian dọn dữ liệu trên luồng xử lý chính.

**UNLINK không đồng nghĩa eviction**: nó là xóa chủ động được yêu cầu bởi client, không dựa trên thuật toán maxmemory.

### 4.3. GETDEL và thao tác xóa như tác dụng phụ

Từ Redis 6.2, **GETDEL** lấy giá trị String rồi xóa khóa trong một thao tác nguyên tử:

~~~bash
redis-cli SET lab:delete:one-time "secret-once" EX 60
redis-cli GETDEL lab:delete:one-time
# "secret-once"

redis-cli GET lab:delete:one-time
# (nil)
~~~

GETDEL chỉ áp dụng trực tiếp cho **String**; gọi trên kiểu dữ liệu không phù hợp có thể báo WRONGTYPE. Nó hữu ích khi cần tiêu thụ một mã hay giá trị dùng một lần, nhưng phải xử lý kết quả timeout: ứng dụng có thể không nhận được phản hồi dù mã đã bị xóa.

Các thao tác khác cũng có thể khiến một tên khóa biến mất hoặc giá trị cũ bị thay thế:

- **RENAME source destination**: nguồn biến mất, đích bị thay thế nếu đã tồn tại; đây là **đổi tên** và có thể ghi đè, không nên diễn giải tất cả sự kiện đó như DEL của ứng dụng.
- **SET key new-value**: ghi đè giá trị; nếu không dùng tùy chọn giữ TTL thì thường xóa TTL cũ, nhưng **khóa không biến mất**.
- **FLUSHDB/FLUSHALL**: xóa hàng loạt theo phạm vi database/toàn bộ database; đặc biệt nguy hiểm trên môi trường dùng chung.
- **XDEL**, **HDEL**, **SREM**, **ZREM**: xóa thành phần ở trong cấu trúc dữ liệu; không nhất thiết xóa toàn bộ khóa. Một số lệnh có thể làm khóa biến mất khi cấu trúc trở thành rỗng, tùy loại dữ liệu và lệnh.

Khi điều tra, phân biệt **xóa cả key** với **xóa một field/member/message** vì chúng tạo hệ quả nghiệp vụ khác nhau.

## 5. So sánh theo thời gian và bộ nhớ

Giả sử tại thời điểm ban đầu có ba khóa:

~~~text
A = cache:user:42, TTL 60 giây, kích thước nhỏ
B = cache:feed, TTL 600 giây, kích thước lớn
C = config:theme, không có TTL
~~~

Ba tình huống độc lập:

**Tình huống 1 — expiration:** Redis không chịu áp lực RAM, không có client xóa khóa. Sau hơn 60 giây, GET A trả nil do A hết hạn. B và C có thể vẫn tồn tại. Bộ nhớ A có thể được thu hồi bởi active expiration hoặc khi truy cập.

**Tình huống 2 — eviction:** Redis đặt maxmemory và allkeys-lru, áp lực RAM tăng sau 10 giây. B hoặc C **có thể bị evict trước khi TTL của B hết hạn**; A cũng có thể được chọn. Thuật toán và trạng thái truy cập quyết định khóa nào bị loại, không chỉ TTL.

**Tình huống 3 — explicit deletion:** Ứng dụng gửi DEL C ngay ở giây thứ 5. C biến mất mặc dù không có TTL và chưa thiếu RAM. Không có lý do gán việc này cho expiration hay eviction.

| Thuộc tính | Hết hạn | Eviction | Xóa chủ động |
| --- | --- | --- | --- |
| Thời điểm có thể xảy ra | Sau hạn của khóa | Khi Redis áp dụng chính sách maxmemory | Khi lệnh xóa/thay thế được thực thi |
| Có thể xảy ra trước TTL không? | Không theo điều kiện TTL hiện hành | **Có** | **Có** |
| Có thể xóa khóa không có TTL không? | Không, trừ khi TTL được đặt sau đó | **Có**, với allkeys policies | **Có** |
| Trả lại nguyên nhân qua GET nil? | Không | Không | Không |
| Bộ đếm server trực tiếp hữu ích | **expired_keys** | **evicted_keys** | Không có một bộ đếm INFO tổng quát tương đương cho mọi thao tác xóa của ứng dụng |
| Có khôi phục tự động từ TTL không? | Không | Không | Không |

Một key miss có thể xảy ra do nhiều nguyên nhân khác nữa: khóa chưa từng tồn tại, database sai, namespace sai, lỗi khởi tạo dữ liệu, failover với thay đổi dữ liệu chưa được sao chép đầy đủ, hay chính ứng dụng đọc nhầm key. Không nên gán nguyên nhân chỉ từ một lần GET.

## 6. Đọc chỉ số để phân biệt expiration và eviction

Các lệnh thường dùng:

~~~bash
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO keyspace
redis-cli TTL cache:product:42
redis-cli EXISTS cache:product:42
~~~

Một số trường đáng chú ý trong **INFO stats**:

| Trường | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| **expired_keys** | Số khóa Redis đã loại bỏ do expiration trong vòng đời bộ đếm | Theo dõi **mức tăng theo thời gian** khi một lượng khóa có TTL hết hạn. |
| **evicted_keys** | Số khóa bị thu hồi theo chính sách bộ nhớ | Nếu tăng, tìm áp lực RAM và maxmemory-policy. |
| **keyspace_hits** | Số lần tra cứu khóa thành công theo định nghĩa metric của Redis | Theo dõi xu hướng cache hit. |
| **keyspace_misses** | Số lần tra cứu không thấy khóa theo định nghĩa metric của Redis | Không suy ra ngay miss đến từ TTL, eviction hay DEL. |
| **total_commands_processed** | Tổng số lệnh đã xử lý | Bổ sung bối cảnh tải. |

Trong **INFO memory**, dùng **used_memory**, **used_memory_peak**, **maxmemory**, **maxmemory_policy**, cùng các chỉ số overhead và RSS liên quan để đánh giá sức ép bộ nhớ. Trong **INFO keyspace**, các thống kê như số keys, số keys có expires và avg_ttl là thông tin tổng hợp theo database, không phải nhật ký từng khóa.

Ví dụ:

~~~text
expired_keys:120000
evicted_keys:350
keyspace_misses:45000
~~~

Các số trên là **bộ đếm tích lũy**, không khẳng định 350 khóa đã bị evict trong phút vừa rồi hoặc rằng mọi miss đều đến từ các khóa này. Cần lấy chênh lệch giữa các mốc đo, chú ý việc bộ đếm có thể được khởi tạo lại khi Redis restart.

### 6.1. Diễn giải chênh lệch metric

Giả sử trong 5 phút:

~~~text
expired_keys: 120000 -> 120900  (tăng 900)
evicted_keys:    350 ->    350  (không tăng)
~~~

Đây là dấu hiệu có hoạt động expiration rõ rệt trong cửa sổ đó, **chưa có dấu hiệu eviction mới qua bộ đếm**. Nếu một khóa cụ thể biến mất, vẫn chưa thể chứng minh nguyên nhân của chính khóa đó chỉ bằng metric toàn server.

Ngược lại:

~~~text
expired_keys: 120900 -> 120920  (tăng 20)
evicted_keys:    350 ->   1680  (tăng 1330)
~~~

Eviction đang diễn ra đáng kể; cần xem maxmemory, lưu lượng ghi, loại khóa và chính sách bộ nhớ. Một số key miss có thể vẫn do expiration hoặc explicit deletion.

## 7. Theo dõi sự kiện bằng keyspace notifications

Redis hỗ trợ **keyspace notifications** để phát thông báo khi các sự kiện nhất định xảy ra. Các sự kiện có thể giúp phân biệt expiration, eviction và một số thao tác xóa chủ động.

Ví dụ trên **Redis local/staging**, bật sự kiện dạng keyevent:

~~~bash
redis-cli CONFIG SET notify-keyspace-events Egxe
~~~

Trong chuỗi **Egxe**:

- **E**: bật nhóm keyevent channel.
- **g**: sự kiện lệnh chung như một số thao tác xóa.
- **x**: sự kiện expiration.
- **e**: sự kiện eviction.

Mở một kết nối đăng ký:

~~~bash
redis-cli PSUBSCRIBE '__keyevent@0__:*'
~~~

Ở kết nối khác, thử:

~~~bash
redis-cli SET lab:event:ttl expire-me EX 2
redis-cli SET lab:event:delete delete-me
redis-cli DEL lab:event:delete
~~~

Sau khi TTL của **lab:event:ttl** hết, Redis có thể phát sự kiện **expired** khi cơ chế expiration thực sự phát hiện và xử lý khóa. Lệnh DEL phát sự kiện xóa tương ứng nếu nhóm notification hỗ trợ và được bật.

**Giới hạn rất quan trọng:**

1. Notification dựa trên Pub/Sub theo thời gian thực; **không phải nhật ký bền vững**. Subscriber mất kết nối có thể bỏ lỡ sự kiện.
2. Sự kiện **expired** có thể phát **muộn hơn thời điểm TTL về 0** vì phụ thuộc lúc Redis thực sự xóa khóa.
3. Với managed Redis, quyền **CONFIG SET** hoặc keyspace notifications có thể bị hạn chế.
4. Bật notification có chi phí xử lý; chỉ đăng ký những nhóm cần thiết và thử tải trước.
5. Tên khóa trong event có thể mang thông tin nhạy cảm; giới hạn quyền subscriber và tránh log không kiểm soát.

Vì vậy, **không xây dựng quy trình nghiệp vụ bắt buộc dựa duy nhất vào sự kiện expired/evicted/del**. Nếu cần xử lý có bảo đảm, cân nhắc ghi event nghiệp vụ vào Redis Streams hoặc một hàng đợi bền vững theo thiết kế phù hợp, với cơ chế xác nhận và phục hồi.

## 8. TTL và eviction trong thiết kế cache

### 8.1. TTL là chính sách làm mới, eviction là chính sách dung lượng

Một cache sản phẩm có thể đặt:

~~~redis
SET cache:product:42 '{"price":199000}' EX 300
~~~

TTL 300 giây giúp hạn chế độ cũ của dữ liệu. Khi khóa hết hạn, ứng dụng đọc lại từ nguồn sự thật (ví dụ database) và tái tạo cache. Nếu Redis dùng allkeys-lru, khóa vẫn có thể bị evict **ngay sau 20 giây** vì thiếu RAM.

Sơ đồ đọc cache:

~~~mermaid
flowchart TD
    A["Ứng dụng GET cache:product:42"] --> B{"Có giá trị?"}
    B -->|Có| C["Trả dữ liệu cache"]
    B -->|Không| D["Đọc từ database nguồn"]
    D --> E{"Có dữ liệu?"}
    E -->|Có| F["Ghi lại cache với TTL phù hợp"]
    E -->|Không| G["Trả không tìm thấy / cache âm có kiểm soát"]
    F --> H["Trả dữ liệu cho client"]
~~~

Ứng dụng nên xử lý cache miss hợp lệ bất kể do expiration, eviction hay explicit deletion. Nếu nhiều request cùng gặp miss ở một key nóng, cần xem xét **cache stampede**, single-flight, TTL jitter hoặc khóa phối hợp phù hợp để tránh dồn truy vấn vào database.

### 8.2. Chọn maxmemory-policy dựa vào vai trò Redis

- **Redis chỉ dành cho cache có thể xây dựng lại**: allkeys-lru/allkeys-lfu thường là lựa chọn đáng xem xét tùy mẫu truy cập.
- **Redis giữ trạng thái không thể tái tạo dễ dàng**: cần xem xét noeviction hoặc một kiến trúc lưu dữ liệu bền vững, theo dõi dung lượng và lỗi ghi.
- **Redis vừa cache vừa lưu trạng thái quan trọng**: nếu chung một instance có một eviction policy, cần cân nhắc tách workload; một chính sách khó đáp ứng cả hai nhu cầu.

Chọn **volatile-lru** không tự động giải quyết vấn đề khi ứng dụng gắn TTL cho cả cache và session quan trọng: cả hai vẫn đủ điều kiện bị evict.

### 8.3. TTL jitter và thời điểm hết hạn tập trung

Nếu hàng triệu khóa được tạo cùng lúc với TTL giống nhau, chúng có thể hết hạn tập trung, gây lượng lớn cache miss và tăng tải lên database phía sau. Có thể thêm độ lệch TTL hợp lý theo nghiệp vụ, ví dụ TTL mục tiêu 300 giây ± 30 giây cho cache sản phẩm.

Đừng thêm jitter vào TTL của **OTP**, token bảo mật hay dữ liệu có deadline bắt buộc nếu điều đó làm vi phạm thời hạn nghiệp vụ. TTL ở đây phải mang nghĩa chính xác.

## 9. Dữ liệu session, khóa phối hợp và các rủi ro sớm mất dữ liệu

### 9.1. Session có TTL không bảo đảm tồn tại tới cuối TTL

Ví dụ:

~~~redis
SET session:abc '{"userId":42}' EX 1800
~~~

Ứng dụng có thể mong đợi phiên sống tối đa 30 phút. Nhưng nếu Redis dùng allkeys-lru hoặc volatile-lru, session có thể bị evict trước 30 phút khi chịu áp lực RAM. Với session có yêu cầu tồn tại đáng tin cậy, không nên chỉ dựa vào TTL để cam kết luôn sống đủ 30 phút; cần đánh giá chính sách eviction, tính sẵn sàng và nguồn xác thực.

Ngược lại, khi đăng xuất và gửi:

~~~redis
DEL session:abc
~~~

đây là **thu hồi phiên có chủ đích**, không phải chờ TTL. Xóa chủ động là cần thiết khi quyền truy cập phải bị vô hiệu hóa ngay; các hệ thống phân tán còn cần xem cách thông tin thu hồi lan tới mọi thành phần xác thực.

### 9.2. Khóa phân tán và nguy cơ xóa khóa của client khác

Khóa phối hợp thường dùng lệnh:

~~~redis
SET lock:order:42 request-A NX PX 30000
~~~

TTL 30 giây giúp khóa tự giải phóng khi chủ khóa ngừng hoạt động. Tuy nhiên nếu tác vụ A chạy quá 30 giây, khóa có thể hết hạn; B tạo khóa mới với token B. Nếu A sau đó gọi **DEL lock:order:42** vô điều kiện, A có thể xóa nhầm khóa đang thuộc B.

Để giảm rủi ro, việc xóa phải **so sánh token sở hữu** trên Redis trong cùng thao tác nguyên tử, ví dụ Lua:

~~~lua
-- KEYS[1]: tên khóa
-- ARGV[1]: token ngẫu nhiên do client tạo cho lần giữ khóa này
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Script chỉ xóa nếu token hiện tại đúng với token của tác vụ yêu cầu. Đây mới là một phần của thiết kế khóa phân tán: cần xử lý TTL hết trong lúc tác vụ đang chạy, fencing token nếu tài nguyên bên ngoài cần chống writer cũ, và các yếu tố về failover.

Một khóa phân tán cũng không nên sống trong môi trường có chính sách eviction có thể tự ý loại bỏ khóa. **Eviction có thể khiến hai worker cùng nghĩ rằng mình đã giành được khóa** khi cơ chế phối hợp dựa hoàn toàn vào sự tồn tại của key.

### 9.3. Streams và dữ liệu quan trọng

Nếu sử dụng Redis Streams để lưu hàng đợi sự kiện, cần phân biệt **xóa key Stream**, **xóa một entry bằng XDEL**, và **trim entry bằng XTRIM**. Việc mất entry do thao tác trim chủ động không giống việc toàn bộ key hết hạn. Nếu instance có allkeys-lru, key Stream cũng có thể bị evict theo chính sách bộ nhớ, gây mất dữ liệu mà consumer groups không tự khôi phục được.

Vì vậy, workload có dữ liệu quan trọng cần chính sách bộ nhớ, persistence, replication và backup phù hợp, thay vì chỉ dựa vào quy trình đọc bằng XREADGROUP/XACK.

## 10. Redis replication, persistence và failover liên quan thế nào?

Expiration, eviction và deletion là những thay đổi đối với keyspace Redis. Khi primary xử lý xóa, hiệu ứng đó được lan truyền sang replica và cơ chế persistence theo ngữ nghĩa phiên bản/cấu hình tương ứng.

### 10.1. Expiration và replica

Redis primary thường đóng vai trò điều phối việc hết hạn: khi khóa được xác định đã hết hạn và bị xóa, thay đổi đó được truyền sang replica. Replica có thể nhận biết hạn của khóa cho mục đích đọc và quản lý trạng thái, nhưng không nên giả định mỗi replica tự phát sinh chính xác cùng một thời điểm và cùng một event expiration như primary.

Điều này quan trọng khi theo dõi notification hoặc metric ở các node khác nhau: các bộ đếm và thời điểm phát sự kiện không nhất thiết khớp từng mili giây giữa primary và replica.

### 10.2. Persistence không phải lý do để nhầm các cơ chế

- **RDB/AOF** giúp phục hồi dữ liệu theo mức độ bền vững được cấu hình, nhưng không có nghĩa một khóa đã bị DEL/eviction/expiration sẽ tự xuất hiện lại khi restart bình thường.
- **Replication** giúp tạo bản sao phục vụ sẵn sàng, nhưng replication cũng phản ánh thao tác xóa được xác nhận.
- **Failover và việc chưa đồng bộ đầy đủ** có thể khiến ứng dụng quan sát trạng thái không như mong đợi; không thể quy mọi trường hợp mất khóa cho TTL hoặc eviction.

Đối với dữ liệu cần audit hoặc khôi phục, cần có cơ sở dữ liệu nguồn, backup và cơ chế đối soát riêng. Cache miss và lệnh xóa ở Redis không phải nhật ký nghiệp vụ đầy đủ.

## 11. Tránh kết luận sai khi chẩn đoán dữ liệu biến mất

Một quy trình điều tra hữu ích:

1. **Xác định key thực tế và Redis node/database đích**. Kiểm tra namespace, hash tag, deployment, đường kết nối và code phiên bản đang chạy.
2. **Kiểm tra trạng thái tại thời điểm quan sát** bằng EXISTS/TYPE/PTTL. Nếu key đã mất, TTL trả **-2**; không suy ra nguyên nhân trong quá khứ.
3. **Xem biến động INFO stats**: expired_keys và evicted_keys trong cửa sổ xảy ra lỗi. Đây là metric toàn instance, không phải truy vết từng key.
4. **Đối chiếu INFO memory và CONFIG GET maxmemory/maxmemory-policy**. Nếu evicted_keys tăng cùng áp lực RAM, eviction là hướng điều tra đáng ưu tiên.
5. **Kiểm tra đường xóa chủ động**: logout, invalidation cache, job cleanup, DEL/UNLINK, rename, flush hoặc thao tác theo điều kiện.
6. **Đọc log ứng dụng và lịch deploy/failover**: kiểm tra retry, timeout, cron job, migration và các thay đổi chính sách TTL.
7. **Nếu cần phân biệt theo từng key**, bổ sung dấu vết nghiệp vụ (request ID, nguồn xóa, thời điểm dự kiến hết hạn) hoặc một event log bền vững được thiết kế từ đầu.

Ví dụ ba tình huống:

| Hiện tượng | Điều có thể suy luận | Điều chưa thể khẳng định |
| --- | --- | --- |
| GET trả nil, TTL trả -2, expired_keys tăng nhiều | Có hoạt động expiration trên instance | Khóa cụ thể chắc chắn bị expiration |
| GET trả nil, evicted_keys tăng nhanh, used_memory gần giới hạn | Có sức ép eviction | Key cụ thể bị evict nếu chưa có log trực tiếp |
| Sau logout, session biến mất, hệ thống ghi log DEL thành công | Xóa chủ động là nguyên nhân hợp lý | Không cần giả định Redis gặp áp lực bộ nhớ |
| Key không có TTL nhưng mất, policy allkeys-lru | Eviction có thể xảy ra | Expiration khi key chưa từng được gắn TTL |
| TTL còn 120 giây, ít phút sau key mất | Có thể bị xóa hoặc evict, hoặc TTL bị đổi | TTL ban đầu là cam kết tồn tại tuyệt đối |

**Lưu ý về thời điểm:** nếu ứng dụng lấy PTTL tại T1 rồi key mất tại T2, một client khác có thể đã đổi TTL, ghi đè, chuyển tên hoặc xóa key giữa T1 và T2. Không nên lấy snapshot trạng thái ở T1 làm chân lý bất biến.

## 12. Ví dụ cho ứng dụng Java: xử lý cache miss đúng nghĩa

Một ứng dụng Spring Boot với Spring Data Redis có thể dùng TTL khi ghi cache. Tuy nhiên, nó phải xử lý key không tồn tại mà không cần biết ngay chính xác nguyên nhân.

Ví dụ minh họa bằng **StringRedisTemplate**:

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;
import java.time.Duration;
import java.util.function.Supplier;

public final class ProductCache {
    private final StringRedisTemplate redis;

    public ProductCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public String getOrLoad(long productId, Supplier<String> databaseLoader) {
        String key = "cache:product:" + productId;
        String cached = redis.opsForValue().get(key);

        if (cached != null) {
            return cached;
        }

        // Miss có thể do chưa từng cache, expiration, eviction hoặc DEL.
        String loaded = databaseLoader.get();

        if (loaded != null) {
            redis.opsForValue().set(key, loaded, Duration.ofMinutes(5));
        }

        return loaded;
    }

    public void invalidate(long productId) {
        redis.delete("cache:product:" + productId);
    }
}
~~~

Trong ví dụ:

- **getOrLoad** coi key miss là kết quả bình thường và đọc lại từ nguồn dữ liệu.
- Khi nạp thành công, **set(..., Duration.ofMinutes(5))** gắn TTL cho cache.
- **invalidate** xóa chủ động khi nghiệp vụ biết dữ liệu sản phẩm đã thay đổi.

**Giới hạn của ví dụ:** nhiều request cùng miss có thể cùng truy vấn database và ghi đè cache theo thứ tự không mong muốn; bản triển khai production có thể cần chống cache stampede, quản lý version hoặc atomicity theo nghiệp vụ. Không dùng mẫu tải lại này với một dữ liệu Redis vốn là **nguồn sự thật duy nhất** vì khi key mất không thể tái tạo từ database.

### 12.1. Ghi log hành động xóa mà không lộ dữ liệu

Khi có thao tác invalidation, log có thể chứa request ID, loại tài nguyên, nguyên nhân nghiệp vụ, thời điểm và kết quả lệnh xóa. Tránh log toàn bộ session token, OTP, chuỗi kết nối hoặc payload nhạy cảm.

Với DEL trả 0, không kết luận ngay rằng ứng dụng xóa lỗi: key có thể đã hết hạn, bị evict hoặc bị một worker khác xóa trước đó. Thiết kế API invalidation thường nên idempotent: xóa key đã không tồn tại cũng có thể được coi là hoàn tất mục tiêu “đảm bảo key không còn”.

## 13. Thực hành có kiểm soát trên Redis local

Các bước dưới đây dành cho một Redis **local hoặc staging riêng biệt**. Không thay đổi maxmemory, eviction policy hoặc keyspace notifications trên production chỉ để thử nghiệm.

### Bước 1 — Quan sát expiration

~~~bash
redis-cli SET lab:expire:short value EX 3
redis-cli TTL lab:expire:short
redis-cli GET lab:expire:short
~~~

Đợi hơn 3 giây rồi chạy:

~~~bash
redis-cli GET lab:expire:short
redis-cli PTTL lab:expire:short
redis-cli INFO stats
~~~

Dự kiến GET trả nil, PTTL trả -2 và bộ đếm expired_keys có thể tăng khi Redis phát hiện và loại bỏ khóa hết hạn. Không đòi hỏi bộ nhớ vật lý giảm ngay đúng lúc TTL chạm 0.

### Bước 2 — Quan sát DEL và UNLINK

~~~bash
redis-cli SET lab:delete:one 1
redis-cli SET lab:delete:two 2

redis-cli DEL lab:delete:one lab:delete:missing
# Thông thường trả 1 nếu chỉ key one tồn tại.

redis-cli UNLINK lab:delete:two
# Thông thường trả 1.

redis-cli EXISTS lab:delete:one lab:delete:two
# 0 khi cả hai đã biến mất.
~~~

Giải thích tại sao khóa không cần TTL vẫn bị xóa và tại sao UNLINK có thể giải phóng bộ nhớ sau thời điểm khóa biến mất khỏi keyspace.

### Bước 3 — So sánh noeviction và allkeys-lru bằng mô hình

Giả sử một instance có **maxmemory 100 MB** và **maxmemory-policy noeviction**. Khi ghi dữ liệu làm vượt khả năng chứa, lệnh ghi cần thêm bộ nhớ có thể trả OOM; các khóa vẫn có thể tự hết TTL.

Nếu đổi sang **allkeys-lru** trên một instance cô lập, Redis có thể evict key theo LRU xấp xỉ để tạo chỗ. Tạo một bảng mô tả điều gì có thể xảy ra cho:

~~~text
lab:cache:a      TTL = 60 giây
lab:cache:b      TTL = 600 giây
lab:config       TTL = -1
~~~

Thảo luận: trong hai policy, khóa nào đủ điều kiện bị evict? Khóa nào còn có thể hết hạn? Vì sao TTL=-1 không phải bảo đảm không bị eviction?

Nếu muốn **thử nghiệm thật**, tạo instance Redis test riêng và tải dữ liệu ở mức an toàn; ghi lại **INFO memory**, **INFO stats**, thời điểm áp lực RAM và số lượng key trước/sau. Không ép Redis production tràn bộ nhớ.

### Bước 4 — Theo dõi sự kiện

Trên Redis test, bật notification **Egxe**, mở subscriber bằng PSUBSCRIBE và thực hiện DEL cùng một lần expiration. Ghi nhận event thấy được và giải thích vì sao subscriber kết nối muộn không đọc lại được event đã phát.

### Bước 5 — Tình huống vận hành

Một API nhận được lỗi “session not found”, dù khi tạo session đã đặt TTL 30 phút. Redis đang dùng **volatile-lru** và trong thời gian sự cố **evicted_keys** tăng mạnh.

Hãy trả lời:

1. Tại sao session có TTL 30 phút vẫn có thể biến mất chỉ sau 5 phút?
2. **TTL=-2** cho session hiện tại cho biết điều gì và không cho biết điều gì?
3. Cần kiểm tra thêm metric và log nào để phân biệt eviction với logout/DEL?
4. Nên thay đổi kiến trúc hoặc policy thế nào nếu session phải được bảo vệ khỏi eviction?
5. Khi chuyển policy sang noeviction, ứng dụng cần chuẩn bị cho loại lỗi nào khi bộ nhớ đầy?

### Câu hỏi tự đánh giá

1. Redis được cấu hình **noeviction** có còn xóa khóa khi TTL hết không? Giải thích.
2. Khác nhau giữa **expired_keys** và **evicted_keys** là gì?
3. Nếu GET trả nil, có thể suy ra khóa chắc chắn đã hết TTL không?
4. **DEL** và **UNLINK** khác nhau về thời điểm khóa biến mất và thời điểm giải phóng bộ nhớ thế nào?
5. Vì sao **allkeys-lru** có thể xóa một khóa không có TTL?
6. Vì sao **volatile-ttl** có thể làm khóa mất sớm hơn TTL dự kiến?
7. Một lệnh **SET key value** thông thường có thể làm TTL của key thay đổi ra sao?
8. Tại sao keyspace notification không đủ làm hệ thống audit sự kiện bắt buộc?
9. Khi xóa distributed lock, vì sao không nên gọi DEL vô điều kiện nếu khóa có thể đã hết hạn?
10. Nếu expired_keys tăng, có thể kết luận mọi cache miss gần đó đều do expiration không?

**Điểm cần nhớ:** **Expiration** là việc loại bỏ dữ liệu vì hết hạn thời gian, **eviction** là việc Redis chọn loại bỏ khóa theo chính sách thiếu bộ nhớ, còn **explicit deletion** là tác động từ lệnh chủ động. Các cơ chế này có thể cùng tồn tại và tạo ra cùng một kết quả GET nil. Khi thiết kế Redis cho cache, session, dữ liệu giao dịch và ứng dụng Java, hãy chọn TTL và maxmemory-policy theo vai trò dữ liệu, viết mã xử lý key miss, đồng thời theo dõi metric và dấu vết nghiệp vụ đủ để giải thích vì sao khóa biến mất.
