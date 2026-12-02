# CRC16, hash tag và thiết kế khóa cùng slot trong Redis Cluster

**Redis Cluster** phân phối dữ liệu qua nhiều primary bằng cách chia không gian khóa thành **16.384 hash slots**, đánh số từ **0 đến 16.383**. Mỗi key thuộc đúng một slot, còn mỗi primary được phân công quản lý một tập slot. Redis dùng **CRC16/XMODEM** để tính slot từ key; có thể dùng **hash tag** trong dấu ngoặc nhọn **{...}** để buộc nhiều key khác tên nhận cùng slot.

Cơ chế nghe đơn giản nhưng quyết định rất nhiều thứ: **MGET/MSET**, **WATCH/MULTI/EXEC**, **Lua/Redis Functions**, truy vấn đa key, định tuyến từ Java client, resharding, hot keys và chi phí mở rộng. Một ứng dụng có thể chạy tốt trên Redis standalone nhưng gặp **CROSSSLOT** khi chuyển sang Cluster nếu đã thiết kế các key cần thao tác cùng nhau ở những slot khác nhau.

Bài thuộc chương **Redis Cluster** của module Redis, tập trung vào toán học phân slot, cú pháp hash tag, cách thiết kế nhóm key theo ranh giới nhất quán, kiểm thử bằng **CLUSTER KEYSLOT** và thực hành Java/Lettuce. Không có một công thức hash tag tối ưu cho tất cả hệ thống: phải cân bằng **tính đúng của thao tác đa key** với **khả năng phân tán tải**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nêu lý do Redis Cluster dùng **16.384 hash slots** thay vì ánh xạ trực tiếp từng key vào từng server.
2. Giải thích công thức **CRC16(XMODEM) % 16384** và cách Redis xử lý **bytes của key**.
3. Mô tả cách Redis tìm **hash tag hợp lệ đầu tiên** trong key.
4. Dự đoán trường hợp có tag rỗng, thiếu ngoặc, nhiều cặp ngoặc hoặc ngoặc lồng.
5. Dùng **CLUSTER KEYSLOT** để xác minh các key có cùng slot.
6. Giải thích tại sao **cùng primary không đồng nghĩa cùng slot**.
7. Phân biệt **CROSSSLOT** với **MOVED**, **ASK** và **TRYAGAIN**.
8. Thiết kế key cho cùng người dùng, giỏ hàng, đơn hàng hoặc một aggregate có thao tác đa key.
9. Nhận biết hot slot, hot shard và rủi ro dồn toàn bộ tenant vào một tag.
10. Viết Java utility tính slot hoặc kiểm tra slot qua client Cluster.
11. Thiết kế transaction/script với key được khai báo và nằm đúng slot.
12. Lập kế hoạch đổi tên key, reshard, backup và quan sát phân bổ key mà không phá dữ liệu đang phục vụ.

## 2. Hash slot giải quyết vấn đề gì?

Nếu có ba primary và hàng triệu key, Redis cần cơ chế quyết định key nào thuộc node nào. Hash slots cung cấp tầng trung gian:

~~~mermaid
flowchart TD
    K["Redis key"] --> H["CRC16 hoặc CRC16 của hash tag"]
    H --> S["slot = CRC16 mod 16384"]
    S --> M["Bảng ánh xạ slot → primary"]
    M --> A["Primary A"]
    M --> B["Primary B"]
    M --> C["Primary C"]
~~~

Ví dụ sơ đồ phân công **chỉ để minh họa**:

| Primary | Các slot quản lý |
| --- | --- |
| Node A | 0–5460 |
| Node B | 5461–10922 |
| Node C | 10923–16383 |

Redis Cluster có thể phân chia slot **không liên tiếp**; ví dụ trên chỉ giúp hình dung. Khi thêm hoặc bớt primary, Cluster có thể chuyển quyền sở hữu một phần slot thay vì phải thay đổi công thức hash tất cả key.

### 2.1. Slot là đơn vị định tuyến và di chuyển

Client Cluster-aware biết slot của key, từ đó tìm primary đang phụ trách slot. Khi resharding, Redis di chuyển các key của slot liên quan sang node khác rồi cập nhật bản đồ sở hữu slot.

**Key không tự đổi số slot vì node thay đổi.** Công thức CRC16 và hash tag vẫn như cũ; chỉ node quản lý slot có thể thay đổi.

### 2.2. Slot không phải một database độc lập

Slot không có schema, TTL riêng hoặc transaction log riêng. Nó là nhãn định tuyến. Một slot có thể chứa nhiều key thuộc nhiều namespace; một key dù lớn hay nhỏ vẫn chỉ thuộc một slot.

### 2.3. Redis Cluster thường chỉ hỗ trợ database 0

Không dựa vào SELECT 1, SELECT 2 như mô hình nhiều logical databases của Redis standalone. Sử dụng **key namespaces** để phân biệt ứng dụng, tenant và loại dữ liệu.

## 3. Thuật toán CRC16/XMODEM

Nếu key **không có hash tag hợp lệ**, Redis tính:

\[
\operatorname{slot}(key)=\operatorname{CRC16\_XMODEM}(\operatorname{bytes}(key)) \bmod 16384
\]

Thông số cốt lõi của CRC16/XMODEM:

| Thuộc tính | Giá trị |
| --- | --- |
| Độ dài CRC | 16 bit |
| Polynomial | **0x1021** |
| Initial value | **0x0000** |
| Input reflected | Không |
| Output reflected | Không |
| XOR output | **0x0000** |
| Phạm vi slot | **0–16383** |

Đây là thuật toán CRC16 cụ thể theo Redis Cluster; **CRC16/IBM, MODBUS, CCITT-FALSE hoặc CRC32** không thay thế được chỉ vì có tên gần giống.

### 3.1. Phép kiểm tra CRC quen thuộc

Với ASCII bytes của chuỗi **123456789**, CRC16/XMODEM là **0x31C3**, tương đương 12739 hệ thập phân. Vì 12739 nhỏ hơn 16384, một key không có ngoặc nhọn có nội dung đúng **123456789** có slot **12739**.

Có thể kiểm chứng trên Redis Cluster:

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 123456789
~~~

Kết quả kỳ vọng:

~~~text
(integer) 12739
~~~

Đây là phép kiểm tra tính toán, không phải lời hứa rằng primary ở cổng 7000 đang sở hữu slot 12739; **CLUSTER KEYSLOT** tính slot và không yêu cầu key đã tồn tại.

### 3.2. Redis hash bytes, không hash chữ hiển thị sau chuẩn hóa

Ví dụ hai cách biểu diễn Unicode có thể nhìn giống nhau nhưng gồm **những chuỗi byte UTF-8 khác nhau**. Nếu không chuẩn hóa theo một hợp đồng chung ở application, chúng có thể vào các slot khác nhau.

Trong Java, phải tính CRC trên đúng bytes mà serializer dùng để gửi Redis, thường là **UTF-8** cho String keys. Không dùng hashCode của Java, locale-sensitive transform hoặc số thứ tự ký tự Unicode để thay CRC.

### 3.3. Modulo 16.384 không thay cho Redis node lookup

Slot 12739 không phải node 12739. Để định tuyến, client phải có **bản đồ slot ownership** từ Cluster và xử lý thay đổi topology. Kết quả slot là ổn định theo key, nhưng **địa chỉ primary có thể thay đổi khi reshard/failover**.

## 4. Hash tag: cú pháp và tác dụng

Hash tag là phần nằm giữa một dấu **{** và dấu **}** hợp lệ đầu tiên theo quy tắc của Redis. Khi tag hợp lệ, Redis tính CRC16 chỉ trên phần bytes đó, **không trên toàn bộ tên key**.

Ví dụ:

~~~text
user:{42}:profile
user:{42}:sessions
audit:{42}:recent
~~~

Cả ba có tag **42**, do đó:

\[
slot(user:\{42\}:profile)=
slot(user:\{42\}:sessions)=
slot(audit:\{42\}:recent)
\]

Tên trước/sau cặp ngoặc vẫn khác nhau, nên **không ghi đè cùng key**. Hash tag chỉ thay đổi cách phân slot, không thay đổi key identity.

### 4.1. Cách Redis tìm tag

Redis tìm dấu **{** đầu tiên. Sau đó tìm dấu **}** đầu tiên nằm phía phải dấu mở đó.

- Có dấu đóng và **ít nhất một byte ở giữa** → hash đúng phần giữa.
- Không có dấu đóng → hash toàn bộ key.
- Dấu đóng nằm sát dấu mở, tạo **{}** rỗng → hash toàn bộ key.
- Không tìm tiếp cặp ngoặc khác khi cặp đầu không hợp lệ.

Đây là quy tắc cần nhớ; không dùng parser regex tham lam tự tìm cặp “đẹp nhất”.

### 4.2. Các trường hợp đặc biệt

| Key | Chuỗi được đưa vào CRC16 | Giải thích |
| --- | --- | --- |
| **user:42:profile** | Toàn bộ key | Không có tag |
| **user:{42}:profile** | **42** | Tag hợp lệ |
| **cart:{42}:items** | **42** | Cùng tag với profile |
| **foo{bar}baz** | **bar** | Phần trước/sau không ảnh hưởng slot |
| **{bar}** | **bar** | Tag chiếm toàn bộ key |
| **foo{bar}{zap}** | **bar** | Lấy cặp hợp lệ đầu tiên |
| **foo{}{bar}** | Toàn bộ key | Cặp đầu rỗng; không nhảy sang bar |
| **foo{bar** | Toàn bộ key | Thiếu dấu đóng |
| **foo{{bar}}zap** | **{bar** | Dấu mở đầu tiên, dấu đóng đầu tiên |
| **foo}bar{zap}** | **zap** | Dấu } đứng trước không ngăn tìm { |

Khi tạo key thực tế, tránh cấu trúc ngoặc lồng hoặc cặp rỗng. Chúng hợp lệ về tên key nhưng dễ gây nhầm **slot dự định** và **slot thật**.

### 4.3. Tag là chính xác theo bytes

Hai tag **user:42** và **42** không giống nhau; hai tag **User:42** và **user:42** cũng khác. Redis không tự normalize chữ hoa/thường hoặc cắt dấu cách.

~~~text
profile:{user:42}
settings:{user:42}
profile:{42}
profile:{User:42}
~~~

Chỉ hai key đầu **được bảo đảm** cùng slot nhờ có cùng tag. Các tag khác có thể tình cờ cho cùng slot do CRC collision nhưng không tạo một hợp đồng thiết kế đáng tin cậy.

## 5. Xác minh bằng CLUSTER KEYSLOT

Trên Redis Cluster test, dùng:

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'user:{42}:profile'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'session:{42}:token'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'user:{99}:profile'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'user:42:profile'
~~~

Hai kết quả đầu **phải giống nhau** vì cùng tag 42. Hai kết quả còn lại **không được mặc định giống hoặc khác** vì CRC16 có thể va chạm slot giữa những input khác nhau.

### 5.1. Không cần key tồn tại

CLUSTER KEYSLOT chỉ tính theo tên key. Có thể gọi cho key chưa tạo; đây là cách kiểm tra thiết kế **trước khi ghi dữ liệu thật**.

### 5.2. Không nhầm slot với số node

Sau khi tính slot, có thể quan sát topology:

~~~bash
redis-cli -c -p 7000 CLUSTER SHARDS
redis-cli -c -p 7000 CLUSTER SLOTS
redis-cli -c -p 7000 CLUSTER INFO
~~~

**CLUSTER SHARDS** được hỗ trợ ở những phiên bản Redis mới (Redis 7.0+); **CLUSTER SLOTS** có ở những phiên bản cũ hơn. Trên managed Redis, quyền và khả năng xem topology phụ thuộc provider.

### 5.3. Không dùng KEYS trên production để tìm slot

Khi muốn biết slot của **một key**, gọi CLUSTER KEYSLOT. Khi muốn quan sát phân bổ keys theo slot, dùng telemetry/metadata hoặc thao tác có kiểm soát trên slot, không quét toàn bộ cluster bằng KEYS * trên giờ cao điểm.

## 6. Cùng slot, cùng primary và cùng key khác nhau như thế nào?

| Quan hệ | Có bảo đảm cùng slot? | Có đủ điều kiện cho một server-side multi-key command? |
| --- | --- | --- |
| Hai tên key giống hệt | Có | Có về slot, nhưng semantics còn tùy command |
| Hai key khác tên có tag giống hệt | Có | Thường đáp ứng ràng buộc slot |
| Hai key khác tag, CRC collision tình cờ | Có thể | Nếu thực sự cùng slot, server xem chúng là cùng slot |
| Hai key thuộc cùng primary nhưng slot khác | **Không** | **Không** với command multi-key yêu cầu cùng slot |
| Hai key thuộc hai primary khác nhau | Không thể cùng slot ở trạng thái ownership ổn định | Không cho server-side multi-key atomic operation |
| Một key thuộc slot đang migrating | Slot vẫn là số cũ | Cần xét trạng thái migration/redirection |

### 6.1. Một primary có nhiều slot

Ví dụ Node A giữ slot 100 và 101. Hai key có slot 100 và 101 **không tự được MGET/MSET trong một command Cluster** chỉ vì cả hai cùng nằm trên Node A.

Redis Cluster kiểm tra **slot equality**, không chỉ kiểm tra hiện tại ai đang quản lý node.

### 6.2. Hash collision khác thiết kế hash tag

Do chỉ có 16.384 slots, nhiều key có thể chung slot dù không có tag giống nhau. Nhưng một nhà thiết kế nên dựa vào **tag rõ ràng**, không dựa vào kết quả CRC vô tình hôm nay để lập nhóm aggregate.

### 6.3. Một slot không phải một transaction mặc định

Các key cùng slot chỉ đủ điều kiện được thực thi bằng những primitive hỗ trợ multi-key. Hai lần SET riêng biệt vẫn không tự nguyên tử; cần MSET, MULTI/EXEC, Lua/Redis Function hoặc cơ chế transaction phù hợp.

## 7. CROSSSLOT: lỗi thường gặp khi chạy từ standalone sang Cluster

Thử:

~~~redis
MGET user:42:profile user:42:settings
~~~

Trên standalone, Redis có thể thực hiện command vì không có ràng buộc phân slot. Trên Cluster, hai key tên gần giống nhau **không đồng nghĩa cùng slot**. Nếu slot khác, server có thể trả:

~~~text
(error) CROSSSLOT Keys in request don't hash to the same slot
~~~

Sửa thiết kế:

~~~redis
MGET user:{42}:profile user:{42}:settings
~~~

Hai key cùng hash tag, nên không có lỗi CROSSSLOT do hai key khác slot. Tuy nhiên command vẫn phải được gửi tới node đúng và dữ liệu phải đúng kiểu.

### 7.1. redis-cli -c không sửa CROSSSLOT

Tham số **-c** của redis-cli giúp đi theo các redirection thích hợp trong Cluster. Nó **không tự đổi tên key**, không gộp những slot khác nhau vào một transaction và không làm MGET cross-slot hợp lệ.

### 7.2. Một số thư viện có thể mô phỏng scatter–gather

Client Cluster-aware có thể tự chia một operation logic thành nhiều lệnh tới những node khác nhau rồi ghép kết quả, tùy API và phiên bản. Khi ấy đó là **nhiều server commands**, không nhất thiết có atomicity hay snapshot nhất quán như một Redis command đa key.

Không dựa vào khả năng giả lập của một driver khi nghiệp vụ cần transaction thực sự; kiểm tra documentation và integration test của driver đang dùng.

## 8. Những thao tác phải xem xét same-slot

| Lệnh / tính năng | Cần xem xét slot của những key nào? | Ghi chú |
| --- | --- | --- |
| **MGET, MSET** | Toàn bộ keys trong một command | Same slot trên Cluster |
| **RENAME, RENAMENX** | Source và destination | Đổi tên cross-slot không được phép |
| **COPY** | Source và destination | Multi-key/routing constraints |
| **SUNION, SINTER, SDIFF** | Các Set source | Same slot |
| **SUNIONSTORE, SINTERSTORE** | Các sources và destination | Same slot |
| **ZUNION, ZINTER, ZDIFF** | Những Sorted Sets liên quan | Same slot |
| **ZUNIONSTORE, ZINTERSTORE** | Inputs và destination | Same slot |
| **LMOVE** | Source/destination List | Same slot |
| **BLMOVE** | Source/destination List | Same slot |
| **BLPOP / BRPOP** | Các keys trong cùng một command | Chọn các key cùng slot |
| **XREAD / XREADGROUP** | Các Streams được đọc cùng một command | Same slot nếu có nhiều Streams |
| **WATCH + MULTI/EXEC** | Những keys cần giao dịch | Thiết kế cùng slot |
| **EVAL / EVALSHA / FCALL** | Tất cả keys script/function truy cập | Khai báo KEYS và giữ cùng slot |

Bảng mô tả các ràng buộc phổ biến; các lệnh mới và cách client hỗ trợ có thể khác theo phiên bản. Hãy kiểm tra command metadata và thử bằng **CLUSTER KEYSLOT** trước khi dùng transaction đa key trong production.

### 8.1. Đọc/ghi độc lập có thể phân tán nhiều slot

~~~redis
GET user:42:profile
GET user:99:profile
~~~

Đây là **hai single-key commands**, có thể được Cluster-aware client gửi tới các primary khác nhau. Không cần ép các key của hai người dùng vào chung slot chỉ để Java có thể GET lần lượt.

### 8.2. Cùng slot là điều kiện cần, chưa chắc đủ

Ngay cả khi các key cùng slot, transaction/script có thể bị từ chối hoặc lỗi vì:

- Sai kiểu dữ liệu.
- Trường hợp slot đang được di chuyển (resharding).
- Script truy cập key không khai báo.
- ACL không cho command/key.
- Redis node đang read-only, loading hoặc không sở hữu slot.
- Cấu hình driver và timeout không phù hợp.

Đừng coi một lần CLUSTER KEYSLOT trả hai số giống nhau là bằng chứng mọi thao tác đều chắc chắn thành công.

## 9. Đặt tên key theo aggregate, không theo kiểu dữ liệu đơn thuần

Một thiết kế key tốt thường có ba phần:

~~~text
<prefix ứng dụng>:<loại dữ liệu>:{<aggregate-id>}:<thành phần>
~~~

Ví dụ:

~~~text
shop:cart:{cart:1001}:items
shop:cart:{cart:1001}:coupon
shop:cart:{cart:1001}:version
shop:cart:{cart:1001}:lock
~~~

Các thành phần khác nhau có thể được xử lý bằng nhiều command trên cùng slot. Những giỏ hàng khác nhau có tag khác, tạo cơ hội phân tán tải.

### 9.1. Chọn aggregate ID đúng ngữ nghĩa

**Aggregate** là một nhóm dữ liệu cần giữ những invariant trong cùng một ranh giới nhất quán. Các lựa chọn hay gặp:

| Nghiệp vụ | Tag đề xuất | Vì sao |
| --- | --- | --- |
| Một giỏ hàng | **{cart:1001}** | Các key liên quan giỏ hàng cần cập nhật cùng nhau |
| Một người dùng | **{user:42}** | Profile, session index, phiên bản cache |
| Một đơn hàng | **{order:9281}** | Trạng thái, index nhỏ, dấu vết idempotency |
| Một sản phẩm | **{sku:AB12}** | Tồn kho hoặc metadata trên một SKU |
| Một tenant nhỏ | **{tenant:alpha}** nếu có lý do rõ | Giao dịch cùng tenant, nhưng cần đánh giá hot shard |
| Một logical partition | **{event:bucket-07}** | Chia tải có chủ đích, đánh đổi multi-key xuyên bucket |

Không có lý do gì mọi key trong Redis phải dùng cùng tag chỉ để dễ MGET.

### 9.2. Tag ổn định qua mọi service

Nếu OrderService dùng tag **{order:9281}** còn BillingService lại dùng **{9281}**, hai key **không được bảo đảm** cùng slot dù cùng đại diện order 9281.

Hãy định nghĩa key-building contract dùng chung giữa các service: format, namespace, cách normalize ID, cách escape dấu ngoặc và version migration.

### 9.3. Namespace ở ngoài hash tag

~~~text
shop:prod:cart:{cart:1001}:items
shop:test:cart:{cart:1001}:items
~~~

Hai key **khác tên nhưng cùng slot** vì tag giống nhau. Nếu cần tách môi trường bằng Cluster/instance riêng thì nên tách ở hạ tầng. Nếu buộc dùng chung Cluster, cần cân nhắc đặt tên môi trường **trong tag** để không ép hai môi trường vào cùng slot:

~~~text
shop:prod:cart:{prod:cart:1001}:items
shop:test:cart:{test:cart:1001}:items
~~~

Không thay đổi cách đặt tên key tùy hứng vì việc thay tag cũng **thay slot**.

## 10. Ví dụ: nhóm key giỏ hàng cùng slot

Giả sử một API cập nhật giỏ hàng và coupon:

~~~text
cart:{cart:1001}:items     (Hash)
cart:{cart:1001}:coupon    (String)
cart:{cart:1001}:version   (String integer)
~~~

Kiểm tra:

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{cart:1001}:items'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{cart:1001}:coupon'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'cart:{cart:1001}:version'
~~~

Cả ba có cùng hash tag **cart:1001**.

### 10.1. Cập nhật nhiều key bằng một transaction

Trong Redis CLI kết nối tới đúng primary sở hữu slot tương ứng, minh họa:

~~~redis
MULTI
HSET cart:{cart:1001}:items sku-7 2
SET cart:{cart:1001}:coupon SPRING10
INCR cart:{cart:1001}:version
EXEC
~~~

Bộ lệnh có thể đi qua một transaction Redis Cluster vì tất cả keys thuộc cùng slot. Chú ý:

- Các command bên trong MULTI trả **QUEUED** cho tới EXEC.
- Một runtime error trong EXEC **không rollback** các lệnh thành công khác.
- Mất reply EXEC vẫn tạo **kết quả bất định**; không retry mù tác vụ non-idempotent.
- Hash tag không thay thế kiểm tra business invariant, quyền truy cập hoặc idempotency.

### 10.2. Một Hash có thể còn đơn giản hơn

Thay vì ba key, nếu dữ liệu có thể biểu diễn hợp lý, ứng dụng có thể dùng một Hash:

~~~text
cart:{cart:1001}:state
  coupon  -> SPRING10
  version -> 5
  item:sku-7 -> 2
~~~

Một key tự thuộc một slot, giảm số vấn đề multi-key, nhưng cần cân nhắc:

- TTL áp dụng cho cả key hoặc theo khả năng field TTL của phiên bản.
- Field count/kích thước Hash.
- Mức độ cần cập nhật độc lập.
- Quyền và logic nghiệp vụ khi sửa một số field.
- Kích thước reply khi dùng HGETALL.
- Hot key nếu một giỏ hàng được ghi rất nhiều.

**Hash tag là công cụ**, không phải lý do bắt buộc phải chia dữ liệu thành nhiều key.

## 11. Ví dụ: session, profile và cache version theo user

Một service Java có thể quản lý:

~~~text
account:{user:42}:profile
account:{user:42}:session-list
account:{user:42}:cache-version
account:{user:99}:profile
account:{user:99}:session-list
account:{user:99}:cache-version
~~~

Ba key của user 42 cùng slot, ba key của user 99 cùng một slot khác **về mặt chủ đích thiết kế**. Tuy nhiên cũng có thể tình cờ va chạm slot giữa user 42 và user 99; Redis chỉ có 16.384 slots nên không thể đòi mỗi user một slot riêng.

### 11.1. Những trường hợp cần đồng vị trí

- Khi cần dùng WATCH trên profile và cache-version.
- Khi transaction đồng thời cập nhật session index và session metadata.
- Khi script kiểm tra version rồi thay đổi nhiều key.
- Khi có MGET/MSET nhiều String keys của một user.

### 11.2. Trường hợp không cần đồng vị trí

Nếu profile là một String key và các session được xử lý độc lập, nhiều thao tác GET/SET đơn key có thể dùng các slot khác nhau mà vẫn đúng.

**Không group quá rộng** chỉ vì key cùng user nếu một user lớn tạo hot slot hoặc khối dữ liệu có lifecycle khác biệt.

### 11.3. TTL và data lifecycle

Redis TTL gắn với từng key. Cùng slot **không đồng nghĩa chung TTL**. Nếu xóa toàn bộ account, ứng dụng cần quy trình đúng cho danh sách keys liên quan, không giả định DEL một key có thể tự xóa các key cùng tag.

## 12. Ví dụ: tồn kho và giữ chỗ cho một SKU

Giả sử cần kiểm tra inventory của SKU và ghi một reservation idempotency marker:

~~~text
stock:{sku:AB12}:available
stock:{sku:AB12}:reservations
stock:{sku:AB12}:request-ids
~~~

Các key cùng slot nên một script hoặc transaction có thể thao tác chúng trong cùng primary.

### 12.1. Giữ invariant cho một sản phẩm

Khi một request muốn giữ 2 đơn vị tồn kho, logic cần kiểm tra available >= 2 rồi giảm available và ghi reservation trong cùng một thao tác đồng bộ có kiểm soát.

Một Lua script hoặc Redis Function phù hợp có thể làm phần kiểm tra/cập nhật trên các **KEYS khai báo cùng slot**.

### 12.2. Đánh đổi khi một SKU cực hot

Nếu một SKU được ghi hàng chục nghìn lần/giây, toàn bộ thao tác của SKU đó phải đi tới cùng slot/primary để giữ tính nhất quán nguyên tử.

Dùng **{sku:AB12}** là hợp lý về semantics nhưng có thể tạo hot key/hot slot. Chia SKU ra nhiều bucket có thể tăng throughput nhưng đánh đổi invariant tổng tồn kho: cần kiến trúc reservation phân đoạn, quota allocation, database transaction hoặc reconciliation.

### 12.3. Không kéo cả danh mục vào một tag

Sai lầm:

~~~text
stock:{all-skus}:AB12
stock:{all-skus}:XY98
stock:{all-skus}:MN77
~~~

Mọi SKU bị ép vào một slot; thêm primary không thể chia riêng slot đó. Tốt hơn, thường tách **theo SKU hoặc một partition có chủ đích**.

## 13. Cross-aggregate transactions: giới hạn phải nói rõ

Ví dụ chuyển 10 điểm giữa hai account:

~~~text
wallet:{user:42}:balance
wallet:{user:99}:balance
~~~

Đây là hai aggregate khác nhau. Không có bảo đảm hai key cùng slot nên không thể tự xem một MULTI/EXEC qua hai account là transaction hợp lệ trên Redis Cluster.

### 13.1. Phương án sai: ép cả hệ thống vào một tag

~~~text
wallet:{global}:user42
wallet:{global}:user99
wallet:{global}:user100
~~~

Nó giúp một số multi-key commands qua cùng slot, nhưng **toàn bộ ví** nằm trên một slot. Khi số tài khoản tăng, nó làm giảm đáng kể khả năng mở rộng ngang và tạo một điểm nóng.

### 13.2. Phương án đúng phụ thuộc yêu cầu

- Dùng database giao dịch/sổ cái với unique operation ID nếu cần invariant tài chính và khôi phục.
- Dùng outbox, saga hoặc compensation khi workflow qua nhiều aggregate.
- Tách operation thành các thao tác idempotent, có trạng thái và reconciliation.
- Chỉ dùng Redis Cluster như cache/projection nếu nguồn sự thật cần transaction mạnh hơn.

**Cùng slot không làm Redis có ACID transaction xuyên SQL hoặc mọi shard.** Redis MULTI/EXEC còn không rollback runtime error như một SQL transaction có rollback.

### 13.3. Chọn ranh giới aggregate trước khi chọn tag

Một câu hỏi hiệu quả: “Những key nào bắt buộc được xử lý cùng nhau trong **một Redis command/transaction**?” Sau đó mới chọn hash tag tối thiểu bao trùm những key đó.

## 14. Thiết kế hash tag tránh hot slot và hot shard

**Hot key** là key có tải vượt khả năng xử lý mong muốn. **Hot slot** là một slot có tổng tải hoặc khối lượng dữ liệu rất lớn. **Hot shard** là primary đang chịu quá nhiều tải của một hoặc nhiều slots.

Không phải mọi hot shard do hash tag; việc phân bổ slots không cân bằng, key kích thước lớn hoặc một command nặng cũng có thể là nguyên nhân.

### 14.1. Các mẫu gây dồn tải

~~~text
cache:{shared}:user:1
cache:{shared}:user:2
cache:{shared}:user:3
...
cache:{shared}:user:1000000
~~~

Vì cùng tag **shared**, một triệu key đều thuộc một slot. Thêm primary hoặc resharding **không thể chia slot shared ra nhiều primary**. Chuyển cả slot sang node khác chỉ di chuyển nguyên điểm nóng.

Một trường hợp tương tự:

~~~text
tenant:{tenant:largest-customer}:order:1001
tenant:{tenant:largest-customer}:order:1002
...
~~~

Tag theo tenant có thể ổn với tenant nhỏ nhưng tạo nghẽn nếu một tenant lớn chiếm đa số lưu lượng.

### 14.2. Tag theo thực thể nhỏ nhất đủ tính nhất quán

~~~text
order:{tenantA:order1001}:state
order:{tenantA:order1001}:items

order:{tenantA:order1002}:state
order:{tenantA:order1002}:items
~~~

Các key của mỗi order cùng slot; nhiều order có thể phân tán qua Cluster.

### 14.3. Bucket hóa có kiểm soát

Nếu một workload có thể xử lý độc lập theo bucket:

~~~text
analytics:{campaign42:b00}:counters
analytics:{campaign42:b01}:counters
analytics:{campaign42:b02}:counters
...
~~~

Mỗi bucket có thể nhận slot khác; ứng dụng tổng hợp kết quả từ nhiều keys qua nhiều command.

**Đánh đổi:** không thể thực thi một transaction Redis Cluster thông thường để cập nhật nguyên tử tất cả buckets khi chúng khác slot. Aggregate xuyên bucket phải chấp nhận eventual consistency hoặc dùng nguồn sự thật/thiết kế khác.

### 14.4. Không giả định các tag khác nhau luôn tạo slot khác

Số tag có thể lớn hơn 16.384 rất nhiều, nên collision là bình thường. Hash tag khác nhau **thường giúp phân tán**, không cung cấp phân phối một-một giữa thực thể và slot.

## 15. Kiểm tra phân phối dữ liệu trước khi ra production

Một ứng dụng có thể dùng công thức đúng nhưng thiết kế key dồn tải vào một primary.

### 15.1. Ba câu hỏi capacity

1. **Key count**: Có bao nhiêu key trên mỗi slot và mỗi primary?
2. **Memory size**: Key có kích thước dữ liệu chênh lệch lớn không?
3. **Operations/sec**: Slot nào có write/hot command tập trung?

Số key phân bố đều **không bảo đảm** throughput và memory đều: một key chứa Sorted Set hàng triệu members nặng hơn hàng nghìn String nhỏ.

### 15.2. Quan sát slot trên Cluster

Một số lệnh quản trị/quan sát hữu ích:

~~~bash
redis-cli -c -p 7000 CLUSTER SHARDS
redis-cli -c -p 7000 CLUSTER INFO
redis-cli -c -p 7000 CLUSTER COUNTKEYSINSLOT 12000
~~~

**CLUSTER COUNTKEYSINSLOT** trả số key trên slot cụ thể của node đang được hỏi, theo ngữ nghĩa Cluster. Không suy ra toàn bộ tải từ một con số. Cần hỏi node phù hợp, và trong migration phải xét trạng thái slot.

### 15.3. Đo nóng bằng ứng dụng và hệ thống monitoring

Thu thập:

- Số request theo prefix/aggregate type.
- Command rate và latency theo primary.
- Redis CPU, network egress, used memory.
- Hot key analysis bằng công cụ an toàn/phù hợp.
- Tỷ lệ CROSSSLOT/MOVED/ASK/TRYAGAIN.
- Thời gian reshard/failover và retry.
- Độ lớn Hash/Set/ZSet/Stream theo những nhóm quan trọng.

Không dùng **KEYS \*** trên Cluster đang tải cao để quét toàn dataset phục vụ việc đếm slot.

## 16. Hash tag không phải cơ chế phân quyền

Redis kiểm tra hash tag để **định tuyến key**, không để xác thực người dùng hoặc quyền tenant.

### 16.1. Tên key có thể làm lộ thông tin

Nếu tag chứa email, số điện thoại, token hoặc số định danh nhạy cảm, tên key có thể xuất hiện trong logs, metrics, trace, lệnh kiểm tra hoặc công cụ backup.

Nên dùng opaque IDs có ý nghĩa trong nội bộ hoặc ID không nhạy cảm; thông tin bí mật thuộc storage và authorization layer riêng.

### 16.2. Chống key injection và trùng tag ngoài ý muốn

Nếu nhận trực tiếp userId không kiểm soát để ghép:

~~~text
prefix:{userId}:profile
~~~

một đầu vào có chứa **}**, **{** hoặc dấu phân cách có thể khiến Redis parse tag khác với dự kiến.

Cần validate/encode userId theo bộ ký tự cho phép, sinh keys qua một key builder nhất quán và không cho client tự chọn tên key có thể truy cập dữ liệu của tenant khác.

### 16.3. Tính đúng nghiệp vụ nằm ngoài hash slot

Hai key cùng slot không có nghĩa một API được phép đọc cả hai. Redis ACL hỗ trợ pattern key permissions, nhưng ứng dụng vẫn phải kiểm tra subject, tenant ownership và giới hạn truy cập theo request.

## 17. Resharding: hash tag không khóa key vào một primary mãi mãi

Khi tăng/giảm số primary, Cluster có thể chuyển một slot sang node khác.

~~~mermaid
flowchart LR
    A["Key cart:{cart:1001}:items"] --> S["Slot 9000 (ví dụ)"]
    S -->|"Trước reshard"| P1["Primary A"]
    S -->|"Sau reshard"| P2["Primary B"]
~~~

Đừng hardcode node host theo hash tag hoặc số slot. Client Cluster-aware phải cập nhật topology khi nhận redirection.

### 17.1. Hai key cùng tag vẫn được di chuyển trong phạm vi một slot

Vì cùng slot, những key đó được phân bổ theo cùng slot ownership. Nhưng **di chuyển key vật lý không nhất thiết tức thì hoặc nguyên tử theo toàn bộ slot**: trong migration có thể có keys ở source và destination khác nhau tạm thời.

Các multi-key operations có thể gặp lỗi chuyển tiếp khi Redis không thể thỏa mãn điều kiện phân bố tạm thời. Từ đó dẫn tới **ASK** hoặc **TRYAGAIN**.

### 17.2. Không coi slot đang migrating là trạng thái ổn định

Trước khi chạy một transaction quan trọng, client phải có chính sách retries/bounded backoff và nhận diện kết quả bất định. Khi có timeout sau write, không retry vô điều kiện các lệnh non-idempotent.

### 17.3. Không sửa tên tag để “tự di chuyển” dữ liệu

Đổi **{cart:1001}** thành **{cart:1001:v2}** là đổi **tên key và slot có thể khác**, không phải một lệnh resharding Cluster.

Nếu cần migration schema, phải chuyển dữ liệu, TTL, pointer/index và traffic đọc/ghi theo kế hoạch; không chỉ thay key builder rồi hy vọng Redis tự đọc key cũ.

## 18. MOVED, ASK, TRYAGAIN và CROSSSLOT: bốn nhóm lỗi khác nhau

Những phản hồi này đều có thể xuất hiện quanh Redis Cluster, nhưng **không được xử lý như một lỗi chung**.

| Phản hồi | Ý nghĩa thường gặp | Hành động |
| --- | --- | --- |
| **CROSSSLOT** | Một command dùng các keys thuộc các slot khác nhau | Sửa key design hoặc chia command; không retry y nguyên mãi |
| **MOVED** | Slot thuộc node khác theo topology hiện tại | Cập nhật routing table, gửi command tới owner mới |
| **ASK** | Slot/key đang trong quá trình migration và cần redirect tạm thời | Gửi ASKING đến destination rồi gửi command; không coi là topology ownership vĩnh viễn |
| **TRYAGAIN** | Tình huống tạm thời, thường liên quan migration/multi-key | Retry có giới hạn, backoff và tôn trọng idempotency |
| **CLUSTERDOWN** | Cluster không thể phục vụ một số request theo trạng thái/config | Chẩn đoán cluster health, slot coverage và node availability |

### 18.1. MOVED: cập nhật routing

Ví dụ lỗi chỉ để minh họa:

~~~text
-MOVED 3999 127.0.0.1:7001
~~~

Client nên tìm node đang sở hữu slot 3999. Một Cluster-aware driver có thể làm việc này tự động; nhưng ứng dụng vẫn cần hiểu retry và timeout.

### 18.2. ASK: redirection tạm thời

Một phản hồi ví dụ:

~~~text
-ASK 3999 127.0.0.1:7002
~~~

Client hỗ trợ Cluster thực hiện logic tương đương:

~~~text
1. Nhận ASK.
2. Mở hoặc dùng connection tới destination.
3. Gửi ASKING cho connection đó.
4. Gửi command đã bị redirect tới destination.
5. Không cập nhật toàn bộ slot ownership như MOVED.
~~~

Không gửi ASKING tới một node bất kỳ mà không có ngữ cảnh ASK.

### 18.3. TRYAGAIN khi multi-key gặp migrating slot

Ngay cả khi hai keys có cùng tag, trong lúc reshard Redis có thể báo thử lại nếu những keys cần cho command đang phân bố tạm thời theo cách không thể xử lý an toàn. Retry cần **bounded backoff**; không hứa một transaction có thể hoàn tất không gián đoạn trong toàn bộ resharding window.

### 18.4. CROSSSLOT là lỗi thiết kế khác loại

Nếu hai key có các slot khác nhau, **đợi 10 giây hoặc tăng timeout không khiến chúng trở thành cùng slot**. Cần sửa thao tác hoặc key namespace, trừ khi client có một API scatter-gather rõ ràng và không đòi atomicity.

### 18.5. Retry write non-idempotent phải có operation ID

Nếu client đã gửi EXEC/EVAL/INCRBY nhưng mất reply, đừng kết luận server chưa xử lý. MOVED/ASK là tín hiệu routing khi có phản hồi rõ ràng; timeout sau khi gửi command có thể tạo **kết quả không xác định**.

Cần operation ID, dedup idempotent, transaction log hoặc reconciliation cho workflow quan trọng. Driver retry không được thay thế chính sách nghiệp vụ.

## 19. Java: tự tính CRC16/XMODEM và parse hash tag

Ứng dụng thường dùng driver Cluster-aware thay vì tự triển khai topology. Tuy nhiên một utility **tính slot thuần túy** rất hữu ích để kiểm tra key-building contract trong unit test.

Ví dụ Java 17+ dưới đây tính CRC16/XMODEM trên **UTF-8 bytes**, chọn tag theo đúng quy tắc **dấu { đầu tiên và dấu } đầu tiên phía sau**.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Objects;

public final class RedisClusterSlot {
    private static final int SLOT_COUNT = 16384;

    private RedisClusterSlot() { }

    public static int keySlot(String key) {
        Objects.requireNonNull(key, "key");
        byte[] keyBytes = key.getBytes(StandardCharsets.UTF_8);
        byte[] hashInput = selectHashInput(keyBytes);
        int crc = crc16Xmodem(hashInput);
        return crc % SLOT_COUNT;
    }

    private static byte[] selectHashInput(byte[] key) {
        int open = -1;

        for (int i = 0; i < key.length; i++) {
            if (key[i] == (byte) '{') {
                open = i;
                break;
            }
        }

        if (open == -1) {
            return key;
        }

        for (int close = open + 1; close < key.length; close++) {
            if (key[close] == (byte) '}') {
                // {} rỗng nghĩa là hash toàn bộ key.
                if (close == open + 1) {
                    return key;
                }
                return Arrays.copyOfRange(key, open + 1, close);
            }
        }

        // Thiếu dấu đóng -> hash toàn bộ key.
        return key;
    }

    public static int crc16Xmodem(byte[] bytes) {
        int crc = 0x0000;

        for (byte value : bytes) {
            crc ^= (value & 0xFF) << 8;

            for (int i = 0; i < 8; i++) {
                if ((crc & 0x8000) != 0) {
                    crc = ((crc << 1) ^ 0x1021) & 0xFFFF;
                } else {
                    crc = (crc << 1) & 0xFFFF;
                }
            }
        }

        return crc;
    }

    public static void main(String[] args) {
        String a = "cart:{cart:1001}:items";
        String b = "cart:{cart:1001}:version";
        String c = "cart:{cart:1002}:items";

        System.out.println(keySlot(a));
        System.out.println(keySlot(b));
        System.out.println(keySlot(c));

        if (keySlot(a) != keySlot(b)) {
            throw new AssertionError("Hash tags must share a slot");
        }

        int testVector = crc16Xmodem(
            "123456789".getBytes(StandardCharsets.US_ASCII)
        );
        if (testVector != 0x31C3) {
            throw new AssertionError("CRC16/XMODEM mismatch");
        }
    }
}
~~~

### 19.1. Tại sao dùng bytes, không dùng String.hashCode?

Redis hash **bytes nhận được làm tên key**. Java String.hashCode có thuật toán khác. Đặc biệt ký tự Unicode có thể được mã hóa nhiều byte UTF-8; utility ở trên phải dùng đúng serializer thực tế của ứng dụng để phản ánh slot trên server.

### 19.2. Utility không thay thế client Cluster-aware

Hàm keySlot tính **số slot**, không biết slot đang thuộc primary nào, node có failover không, hay có migration hay không. Ứng dụng production cần driver cập nhật topology và xử lý MOVED/ASK.

### 19.3. Test nhiều trường hợp dễ sai

Có thể viết unit tests:

~~~java
assert RedisClusterSlot.keySlot("cart:{x}:items")
    == RedisClusterSlot.keySlot("cart:{x}:version");

assert RedisClusterSlot.keySlot("foo{bar}baz")
    == RedisClusterSlot.keySlot("{bar}");

assert RedisClusterSlot.keySlot("foo{bar}{zap}")
    == RedisClusterSlot.keySlot("{bar}");

assert RedisClusterSlot.keySlot("123456789") == 12739;
~~~

**Không viết assert rằng hai tag khác nhau chắc chắn có slot khác nhau.** Vì CRC16 modulo 16.384 có collisions, điều đó không phải invariant của Redis.

### 19.4. Không dùng tiện ích để phát hiện key có tồn tại

keySlot chỉ tính toán tên. Nó không gọi Redis để kiểm tra existence, TTL hoặc kiểu dữ liệu.

## 20. Java: key builder an toàn và nhất quán

Khi nhiều dịch vụ cùng truy cập Redis Cluster, một key builder chung tránh tình trạng mỗi nơi ghép prefix/tag theo một cách.

Ví dụ Java:

~~~java
import java.util.Objects;

public final class CartKeys {

    private CartKeys() { }

    private static String checkedId(String cartId) {
        Objects.requireNonNull(cartId, "cartId");

        // Chỉ chấp nhận ID đơn giản, tránh dấu ngoặc và phân tách.
        if (!cartId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid cartId");
        }
        return cartId;
    }

    private static String tag(String cartId) {
        return "{cart:" + checkedId(cartId) + "}";
    }

    public static String items(String cartId) {
        return "shop:cart:" + tag(cartId) + ":items";
    }

    public static String coupon(String cartId) {
        return "shop:cart:" + tag(cartId) + ":coupon";
    }

    public static String version(String cartId) {
        return "shop:cart:" + tag(cartId) + ":version";
    }
}
~~~

Sử dụng:

~~~java
String a = CartKeys.items("1001");
String b = CartKeys.coupon("1001");
String c = CartKeys.version("1001");

if (RedisClusterSlot.keySlot(a) != RedisClusterSlot.keySlot(b)
        || RedisClusterSlot.keySlot(b) != RedisClusterSlot.keySlot(c)) {
    throw new IllegalStateException("Cart keys are not colocated");
}
~~~

### 20.1. Validate ID, không chỉ escape dấu ngoặc

Ví dụ này chỉ chấp nhận cartId có ký tự ASCII đơn giản. Hệ thống thật có thể dùng UUID, ULID hoặc opaque IDs với bộ ký tự hợp lệ xác định. Không lấy nguyên input có thể chứa ngoặc nhọn do client gửi để biến thành hash tag và tin Redis tự bảo vệ quyền dữ liệu.

### 20.2. Tag cần mang domain và ID rõ ràng

Tag **{cart:1001}** thường dễ bảo trì hơn **{1001}**, vì ID 1001 có thể tồn tại trong order, user, invoice hoặc campaign.

Giữ namespace phân biệt rõ giúp tránh việc những domain không liên quan vô tình bị ép vào cùng slot.

### 20.3. Key version và schema migration

Nếu key format có version:

~~~text
shop:v1:cart:{cart:1001}:items
shop:v2:cart:{cart:1001}:items
~~~

Cả hai key vẫn cùng slot do tag giữ nguyên. Điều này có thể tạo thuận lợi cho migration theo từng aggregate nếu cần thao tác hai key bằng một script/transaction.

Nếu thay **tag** cùng lúc thay schema, phải xét cả **slot migration dữ liệu**.

## 21. Lettuce RedisClusterClient: chọn đúng node theo slot

Với Redis Cluster, không nên kết nối thẳng tới một node bất kỳ rồi giả định nó sở hữu tất cả key. Một client cluster-aware giúp học topology và định tuyến theo slot.

Ví dụ Lettuce Java (API cụ thể cần đối chiếu phiên bản đang dùng):

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;

public final class ClusterCartReader {

    public void readExample() {
        RedisURI seed =
            RedisURI.create("redis://127.0.0.1:7000");

        RedisClusterClient client =
            RedisClusterClient.create(seed);

        try (StatefulRedisClusterConnection<String, String> connection =
                 client.connect()) {

            RedisAdvancedClusterCommands<String, String> cmd =
                connection.sync();

            String items = CartKeys.items("1001");
            String coupon = CartKeys.coupon("1001");

            System.out.println("items: " + cmd.hgetall(items));
            System.out.println("coupon: " + cmd.get(coupon));
        } finally {
            client.shutdown();
        }
    }
}
~~~

### 21.1. Đường seed không nhất thiết là node cuối

Cluster client có thể bắt đầu từ một seed endpoint rồi khám phá topology. Sau reshard/failover, node đang giữ slot có thể thay đổi. Không cache thủ công kết quả key → hostname vô thời hạn.

### 21.2. Không coi các GET rời rạc là snapshot

Ví dụ trên gọi **HGETALL** rồi **GET** thành hai commands; chúng có thể quan sát hai thời điểm khác nhau, và client khác có thể cập nhật coupon giữa hai lần đọc.

Muốn bảo đảm một snapshot/invariant, cần thiết kế thao tác phù hợp trong cùng slot, như script hoặc transaction được điều phối đúng cách.

### 21.3. Bảo mật trong production

Mã dùng localhost để minh họa, chưa có TLS, ACL, timeouts và topology seed redundancy. Production cần cấu hình authentication/authorization, connection lifecycle, metrics, retry và driver version phù hợp.

Không hardcode mật khẩu trong RedisURI được log hoặc commit vào git.

## 22. Spring Data Redis: những điều phải kiểm tra

Spring Data Redis có thể làm việc với Redis Cluster thông qua driver như Lettuce. Nhưng **cùng một RedisTemplate API không có nghĩa mọi multi-key operation sẽ hoạt động giống Redis standalone**.

### 22.1. Tình huống dễ bị CROSSSLOT

~~~java
String key1 = "user:42:profile";
String key2 = "user:42:settings";

// Trong Cluster, hai key không có tag có thể khác slot.
// Một MGET server-side có thể bị từ chối nếu khác slot.
~~~

Việc Spring/Lettuce chia lệnh, route hay mô phỏng multi-key phụ thuộc API và driver. Cần integration test dựa trên một Redis Cluster thật, không chỉ mock RedisTemplate hoặc kiểm tra bằng Redis standalone.

### 22.2. Dùng key builder cho mọi multi-key workflow

~~~java
String profile = "user:{user:42}:profile";
String settings = "user:{user:42}:settings";
~~~

Tạo key bằng cùng một thư viện/hợp đồng. Khi dùng RedisTemplate có serializer không mặc định là String, phải bảo đảm chuỗi bytes Redis nhận thực sự chứa phần hash tag dự kiến.

### 22.3. SessionCallback và transaction

WATCH/MULTI/EXEC phải gắn đúng Redis connection. SessionCallback là một cơ chế Spring Data Redis hỗ trợ binding connection trong một block, nhưng Cluster routing và key slots vẫn phải hợp lệ.

**Không giả định SessionCallback có thể tạo transaction xuyên nhiều hash slots.** Nó chỉ tổ chức các command trên client/connection; không loại bỏ giới hạn server.

### 22.4. Readiness và cluster topology refresh

Ứng dụng nên xử lý:

- MOVED/ASK do reshard.
- Primary failover và reconnect.
- Timeout riêng cho đọc, ghi và operation dài.
- Những slot chưa có owner trong lúc Cluster lỗi.
- Retry có giới hạn và idempotency.
- Health checks theo khả năng phục vụ, không chỉ một TCP socket PING.

## 23. Lua và Redis Functions: KEYS phải cùng slot

Giả sử cần tăng version giỏ hàng chỉ khi coupon hợp lệ và đồng thời cập nhật coupon. Redis Lua có thể kiểm tra dữ liệu và thực thi nhiều thao tác trong một lần trên primary sở hữu slot.

Ví dụ test:

~~~lua
-- KEYS[1] = cart:{cart:1001}:coupon
-- KEYS[2] = cart:{cart:1001}:version
-- ARGV[1] = coupon mới

local versionType = redis.call('TYPE', KEYS[2]).ok
if versionType ~= 'none' and versionType ~= 'string' then
    return redis.error_reply('version must be a string integer')
end

local versionValue = redis.call('GET', KEYS[2])
if versionValue and not string.match(versionValue, '^%d+$') then
    return redis.error_reply('version must be nonnegative integer')
end

redis.call('SET', KEYS[1], ARGV[1])
local nextVersion = redis.call('INCR', KEYS[2])
return nextVersion
~~~

Ví dụ ở mức minh họa; trước khi triển khai production còn phải validate input, integer overflow, bộ nhớ, quyền truy cập và semantics lỗi khi script đã ghi được một phần.

### 23.1. Khai báo KEYS cho script

Trong Cluster, scripts/functions cần khai báo keys đúng qua tham số keys của EVAL/FCALL, và **mọi key script truy cập phải nằm trong một slot**. Không sinh tên key trong script từ ARGV rồi hy vọng server tự định tuyến tới primary khác.

### 23.2. Lua atomic không đồng nghĩa rollback

Redis không tự rollback những ghi thành công trước khi một lệnh script về sau báo lỗi runtime. Nếu cần bảo vệ invariant, nên validate toàn bộ điều kiện có thể biết trước trước khi ghi và thiết kế recovery cho lỗi còn lại.

### 23.3. Script trên hot slot cũng gây điểm nghẽn

Một script chạy lâu trên slot nóng có thể tăng latency của cả primary, không chỉ những key trong tag. Nếu workload thực sự cần multi-shard computation, cân nhắc thiết kế lại ranh giới dữ liệu hoặc dùng hệ thống phù hợp thay vì script quá lớn.

## 24. Pipeline trong Redis Cluster: cùng slot không phải yêu cầu của mọi GET

Pipelining giúp giảm chờ RTT bằng cách gửi nhiều commands trước khi await từng reply. Trong Cluster:

~~~text
GET user:{user:42}:profile
GET user:{user:99}:profile
GET user:{user:123}:profile
~~~

Đây là ba **single-key commands** và có thể thuộc các slots khác nhau. Một cluster-aware driver có thể gửi các commands tới những nodes tương ứng.

### 24.1. Pipeline không tạo transaction xuyên slot

Một pipeline 100 SET không trở thành MSET nguyên tử. Nếu lệnh trên shard A thành công nhưng shard B lỗi, kết quả batch có thể chỉ thành công một phần.

### 24.2. MGET một command khác pipeline 100 GET

Nếu 100 keys có cùng tag, MGET server-side có thể sử dụng một command. Nếu keys ở nhiều slots, một driver có thể dùng scatter–gather, nhưng các reply không có cùng snapshot nguyên tử.

Không quyết định chọn pipeline hay MGET chỉ từ tốc độ; cần xét atomicity, latency p99, payload size và failover.

### 24.3. Hạn chế số lệnh và bytes đang pending

Một cluster-wide pipeline có thể tạo nhiều groups/queues per node. Đặt giới hạn batch size, in-flight commands, memory và timeout; không gửi hàng triệu lệnh rồi mới đọc reply vì áp lực output buffers và trạng thái timeout không xác định.

## 25. WATCH, MULTI/EXEC và idempotency trong Cluster

Một transaction có nhiều keys cùng slot có thể được Redis thực thi trên node sở hữu slot. Ví dụ:

~~~redis
WATCH cart:{cart:1001}:version
GET cart:{cart:1001}:version
MULTI
SET cart:{cart:1001}:coupon SPRING10
INCR cart:{cart:1001}:version
EXEC
~~~

Trong ứng dụng thật:

1. Giữ cùng physical connection và đúng node/slot cho WATCH, MULTI, EXEC.
2. Đọc version và tính điều kiện trước MULTI.
3. Nếu WATCH conflict, đọc lại và tính lại.
4. Nếu EXEC trả kết quả đầy đủ, kiểm tra từng phần tử.
5. Nếu đã cố gửi EXEC nhưng reply bị mất, đánh dấu **UNKNOWN** và đối soát bằng operation ID trước khi retry tác vụ non-idempotent.
6. Khi reshard/failover, không giả định WATCH trên connection cũ còn hiệu lực.

### 25.1. Điều gì không được giải quyết bằng cùng slot?

- Transaction qua SQL và Redis.
- Retry exactly-once khi connection mất reply.
- Durability tuyệt đối qua failover bất đồng bộ.
- Tính nhất quán nhiều aggregate nằm ở slots khác.
- Đảm bảo mọi command runtime không lỗi.

Slot placement **chỉ giải quyết điều kiện phân bố keys**, còn correctness đòi thiết kế transaction, recovery, idempotency và nguồn sự thật riêng.

## 26. Đổi cấu trúc key đang chạy: migration không chỉ là thay chuỗi

Giả sử hệ thống ban đầu dùng:

~~~text
cart:1001:items
cart:1001:coupon
~~~

Sau khi chuyển sang Cluster, nhóm phát triển muốn dùng:

~~~text
cart:{cart:1001}:items
cart:{cart:1001}:coupon
~~~

Cách tính slot của key mới có thể khác key cũ. **Redis không tự đổi tên, di chuyển hay hợp nhất key cũ chỉ vì ứng dụng thay key builder.**

### 26.1. RENAME/COPY có thể gặp CROSSSLOT

Một ý tưởng đơn giản:

~~~redis
RENAME cart:1001:items cart:{cart:1001}:items
~~~

Trên Cluster, source và destination có thể thuộc **hai slot khác nhau**, nên RENAME server-side không hợp lệ. COPY cũng không mặc nhiên giải quyết việc đổi slot.

Các thao tác như DUMP/RESTORE hoặc migration tooling có thể hỗ trợ chuyển nội dung, nhưng phải tuân thủ routing, quyền, TTL, tính nguyên tử và race với writes đang diễn ra.

### 26.2. Phương án migration theo giai đoạn

1. **Lập inventory key format hiện hành** và những thao tác đa key cần hỗ trợ.
2. **Định nghĩa key builder mới** với hash tag theo aggregate, thêm unit tests.
3. **Chạy kiểm tra slot** cho các key thuộc cùng workflow.
4. **Chọn chiến lược backfill** từ key cũ sang key mới.
5. **Giữ TTL, kiểu dữ liệu, counters, Stream IDs và metadata** theo yêu cầu.
6. **Có kế hoạch cho concurrent writes**, như tạm dừng ghi tại aggregate hoặc dual-write idempotent có đối soát.
7. **Thực hiện canary read** từ key mới, so sánh nguồn sự thật.
8. **Chuyển read traffic** theo nhóm tenant/aggregate có khả năng rollback.
9. **Ngừng ghi key cũ** khi đã xác minh đủ điều kiện.
10. **Dọn key cũ theo chính sách**, có backup và retention.

### 26.3. TTL là một phần dữ liệu

Nếu key cũ còn TTL 30 giây nhưng key mới được RESTORE/SET không có TTL, migration đã thay đổi nghiệp vụ. Ngược lại, dùng TTL cố định có thể gia hạn key và làm tăng số session còn sống.

Xét các trạng thái: key không tồn tại, key không TTL, TTL dương, key sắp hết hạn. Đừng copy thời hạn mà quên thời gian đã trôi qua giữa lúc đọc và ghi.

### 26.4. Không coi dual-write xuyên slot là atomic

Ghi key cũ trên node A và key mới trên node B là hai thao tác có thể thành công/thất bại khác nhau. Nếu có lỗi mạng, cần đối soát bằng version/operation ID hoặc nguồn sự thật.

Tránh mã dạng “SET cũ, SET mới, nếu một lỗi thì retry cả hai mãi” khi có lệnh non-idempotent như INCR/XADD.

### 26.5. Xóa key cũ có kiểm soát

Không dùng KEYS * và DEL hàng loạt trên production đang tải cao. Quét theo namespace có giới hạn, xác minh key ownership và có cơ chế dừng khi dữ liệu khác kỳ vọng.

## 27. Runbook chẩn đoán CROSSSLOT và phân phối tải

### Bước 1 — Xác nhận lỗi gốc

Ghi nhận nguyên thông báo và command:

~~~text
CROSSSLOT Keys in request don't hash to the same slot
~~~

Không trộn lỗi này với MOVED, ASK, TRYAGAIN hoặc timeout.

### Bước 2 — Liệt kê tất cả key arguments

Một command như ZUNIONSTORE có cả **destination và sources**. Với script, xem tất cả KEYS, không chỉ key đầu tiên.

Ví dụ:

~~~redis
ZUNIONSTORE analytics:{campaign:42}:combined 2 analytics:{campaign:42}:a analytics:{campaign:99}:b
~~~

Source thứ hai có tag khác. Chỉ sửa destination tag không giải quyết yêu cầu cùng slot.

### Bước 3 — Kiểm tra slot từng key

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'analytics:{campaign:42}:combined'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'analytics:{campaign:42}:a'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'analytics:{campaign:99}:b'
~~~

Nếu khác slot, xác định cần sửa tag theo aggregate, tách thao tác độc lập, hoặc dùng nguồn dữ liệu khác cho invariant cross-aggregate.

### Bước 4 — Kiểm tra serializer và bytes thật

Một Java RedisTemplate có thể dùng JDK serializer hoặc biến đổi key trước khi truyền. CLUSTER KEYSLOT trên chuỗi text developer nhìn thấy chưa đủ nếu bytes trên wire khác.

Kiểm tra serializer, normalization, prefix framework và cách driver tính slot trên bytes thật.

### Bước 5 — Kiểm tra routing nếu slot đã đúng

~~~bash
redis-cli -c -p 7000 CLUSTER INFO
redis-cli -c -p 7000 CLUSTER SHARDS
~~~

Xem trạng thái slot, migrating/importing theo công cụ có quyền, log MOVED/ASK/TRYAGAIN và failover.

### Bước 6 — Điều tra hot slot

Nếu không có CROSSSLOT nhưng primary quá tải, hãy đo memory/key count theo slot, request rate, p95/p99, commandstats và những tag quá rộng. Phân biệt hot slot với slow command hoặc hot key.

### Bước 7 — Kiểm chứng sau thay đổi

- Multi-key commands cần cùng slot đã được test.
- CROSSSLOT do key design không còn trong integration tests.
- Driver xử lý MOVED/ASK.
- Không mất TTL/nhầm tenant khi migration.
- Operations/sec, memory và p99 trên primary đạt mục tiêu.
- Không dồn nhiều aggregate vào một hot slot mới.

## 28. Case study: từ Redis standalone sang Cluster

Ứng dụng bán hàng đang dùng:

~~~text
cart:<cartId>:items
cart:<cartId>:coupon
cart:<cartId>:version

stock:<sku>:available
stock:<sku>:reservations

user:<userId>:profile
user:<userId>:sessions
~~~

Một số workflow gọi MGET hoặc Lua trên nhiều keys; khi chuyển sang Redis Cluster xuất hiện CROSSSLOT.

### 28.1. Xác định ranh giới nguyên tử

| Workflow | Key cần thao tác cùng nhau | Aggregate hợp lý |
| --- | --- | --- |
| Sửa coupon và version giỏ hàng | items/coupon/version | Cart ID |
| Giữ tồn kho SKU | available/reservations/request marker | SKU |
| Sửa session index | session index và metadata | User ID |
| Đặt hàng nhiều SKU | Nhiều stock aggregates | Không một slot duy nhất |
| Chuyển điểm giữa hai user | Hai wallet aggregates | Không một slot duy nhất |

### 28.2. Đổi key format

~~~text
cart:{cart:1001}:items
cart:{cart:1001}:coupon
cart:{cart:1001}:version

stock:{sku:AB12}:available
stock:{sku:AB12}:reservations

user:{user:42}:profile
user:{user:42}:sessions
~~~

Mỗi nhóm cùng aggregate có thể dùng primitives multi-key. Những aggregate khác nhau có thể phân tán qua nhiều slots.

### 28.3. Đơn hàng đa SKU cần kiến trúc khác

Giữ hàng của ba SKU trên ba slots không thể có một Redis MULTI/EXEC bao phủ tất cả. Có thể dùng reservation từng SKU với operation ID và compensation, hoặc database transaction cho invariants cần bảo đảm mạnh.

**Không ép mọi SKU vào tag {inventory}** nếu sẽ làm nghẽn khả năng mở rộng.

### 28.4. SKU hot vẫn có thể gây điểm nghẽn

Một SKU bán rất chạy có thể tạo hot slot ngay cả khi các SKU khác phân tán tốt. Cần cân nhắc quota pre-allocation, reservation buckets có reconciliation hoặc database nguồn sự thật.

### 28.5. Kiểm thử migration

Canary cần so sánh: số item/quantity của giỏ hàng, coupon/version/TTL, tồn kho không âm, request ID không trùng, data parity key cũ/mới, retry sau MOVED/ASK/TRYAGAIN và p99 Java API.

## 29. Bài thực hành Redis Cluster

Chỉ dùng **Redis Cluster local hoặc staging** đã chuẩn bị sẵn, với prefix **lab:cluster:**. Không tự thực hiện reshard/failover hoặc đổi cấu hình Cluster production để làm bài. Những cổng **7000** chỉ là ví dụ của môi trường lab.

### Bài 1 — CRC16/XMODEM kiểm tra chuẩn

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 123456789
~~~

Kỳ vọng slot **12739**. So với CRC16/XMODEM **0x31C3** để phân biệt CRC16 và phép modulo.

### Bài 2 — Cùng tag, khác key

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'lab:cluster:cart:{1001}:items'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'lab:cluster:cart:{1001}:coupon'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'lab:cluster:cart:{1002}:items'
~~~

Xác minh hai key đầu cùng slot. Không đòi key thứ ba **chắc chắn** khác slot vì CRC collision có thể xảy ra.

### Bài 3 — Các trường hợp ngoặc đặc biệt

Dự đoán hash input rồi xác minh:

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT 'foo{bar}baz'
redis-cli -c -p 7000 CLUSTER KEYSLOT '{bar}'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'foo{}{bar}'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'foo{{bar}}zap'
redis-cli -c -p 7000 CLUSTER KEYSLOT 'foo{bar}{zap}'
~~~

Giải thích vì sao cặp **{}** rỗng khiến Redis hash toàn key và vì sao ngoặc lồng cho hash input **{bar**.

### Bài 4 — MGET same-slot

~~~bash
redis-cli -c -p 7000 MSET \
  'lab:cluster:{cart:1001}:coupon' SPRING10 \
  'lab:cluster:{cart:1001}:version' 1

redis-cli -c -p 7000 MGET \
  'lab:cluster:{cart:1001}:coupon' \
  'lab:cluster:{cart:1001}:version'
~~~

MGET thực thi được khi hai String keys cùng tag.

### Bài 5 — CROSSSLOT có kiểm chứng

Chọn hai keys, dùng CLUSTER KEYSLOT xác nhận chúng **thực sự khác slot**, rồi gọi một MGET server-side với hai keys. Quan sát CROSSSLOT.

Thử thêm redis-cli -c; giải thích vì sao nó không đổi phép hash hoặc khiến command cross-slot trở nên atomic.

### Bài 6 — Cùng primary nhưng khác slot

Dựa vào CLUSTER SHARDS hoặc CLUSTER SLOTS, chọn hai slot khác nhau thuộc cùng primary. Tìm hai keys có slots đó bằng keySlot utility hoặc CLUSTER KEYSLOT.

Giải thích vì sao **MGET server-side vẫn yêu cầu cùng slot**, dù hai slot có thể đang thuộc một node.

### Bài 7 — Giỏ hàng với MULTI/EXEC

Sử dụng:

~~~text
lab:cluster:cart:{cart:1001}:items
lab:cluster:cart:{cart:1001}:coupon
lab:cluster:cart:{cart:1001}:version
~~~

Chạy MULTI/HSET/SET/INCR/EXEC trên connection đến đúng primary. Ghi lại QUEUED và EXEC replies, phân biệt atomic execution với rollback khi runtime error.

### Bài 8 — Một Hash thay nhiều keys

~~~redis
HSET lab:cluster:cart:{cart:1001}:state coupon SPRING10 version 1 item:sku7 2
HGETALL lab:cluster:cart:{cart:1001}:state
~~~

So sánh memory, TTL, quyền cập nhật, số command và logic cần thiết với ba key của bài 7.

### Bài 9 — Java CRC16

Triển khai utility mục 19 trong Java 17+. Viết unit tests cho test vector **123456789**, hai key cùng tag, thiếu dấu đóng, tag rỗng, ngoặc lồng và CRC collision có thể xảy ra.

So sánh utility với CLUSTER KEYSLOT trên Cluster test.

### Bài 10 — Java key builder

Dùng CartKeys ở mục 20, thử truyền ID chứa **}** hoặc **{**. Xác nhận builder từ chối trước khi tạo key. Nêu lý do tất cả microservices nên dùng một contract chung.

### Bài 11 — Cluster routing

~~~bash
redis-cli -c -p 7000 CLUSTER SHARDS
redis-cli -c -p 7000 CLUSTER INFO
~~~

Từ một key mẫu, tính slot rồi tìm owner node. Giải thích vì sao sau failover/reshard, owner có thể thay đổi nhưng slot của key vẫn giữ nguyên.

### Bài 12 — Hash tag cho user, stock, order

Cho ba workflows:

1. Một user có profile, session index, cache version.
2. Một SKU có available và reservation markers.
3. Một đơn hàng cần giữ hàng của ba SKU khác nhau.

Đề xuất tag và primitive Redis phù hợp; chỉ ra workflow nào **không thể** đảm bảo atomicity toàn bộ bằng một transaction Redis Cluster thông thường.

### Bài 13 — Dự toán hot slot

Một tenant chiếm 70% write traffic. So sánh tag **{tenant:largest}** cho mọi key với tag **{tenant:largest:order:orderId}** theo từng đơn hàng.

Phân tích throughput, số slot dùng được, invariant cần bảo vệ và việc query xuyên nhiều order.

### Bài 14 — Migration từ key cũ

Đề xuất kế hoạch chuyển:

~~~text
lab:cluster:old:cart:1001:items
~~~

sang:

~~~text
lab:cluster:cart:{cart:1001}:items
~~~

Nêu các bước backfill, bảo toàn TTL, kiểm soát concurrent writes, cutover, rollback và cleanup. Vì sao không thể chỉ dùng RENAME nếu khác slot?

### Bài 15 — Fault injection trên staging

Nếu có lab hỗ trợ, thực hiện reshard trong môi trường được quản trị và quan sát MOVED/ASK/TRYAGAIN. Không làm trên production.

Với write non-idempotent, mô tả operation ID và reconciliation sau timeout thay vì retry vô điều kiện.

## 30. Câu hỏi tự đánh giá

1. Redis Cluster có bao nhiêu hash slots và cách đánh số?
2. Tại sao Cluster đặt slot giữa key và primary?
3. Công thức CRC16/XMODEM modulo 16.384 nghĩa là gì?
4. CRC16/XMODEM khác String.hashCode hoặc CRC32 ra sao?
5. Redis CRC16 hash bytes hay Unicode code points?
6. Khi nào Redis hash toàn bộ key?
7. Khi nào Redis chỉ hash phần bên trong dấu ngoặc nhọn?
8. Key foo{}{bar} được Redis xử lý thế nào?
9. Key foo{{bar}}zap được Redis xử lý thế nào?
10. Khi có hai cặp hash tag, Redis chọn cặp nào?
11. Hai key có tag giống nhau có cùng slot không?
12. Hai tag khác nhau có chắc chắn cho hai slot khác nhau không?
13. Cùng slot có đồng nghĩa cùng tên key không?
14. Cùng primary có đủ cho MGET keys khác slot không?
15. CLUSTER KEYSLOT có cần key tồn tại không?
16. CLUSTER SHARDS dùng để xem thông tin gì?
17. CROSSSLOT khác MOVED/ASK thế nào?
18. redis-cli -c có giúp MGET cross-slot hợp lệ không?
19. Scatter–gather ở driver có giữ atomicity một MGET server-side không?
20. Những keys nào của ZUNIONSTORE cần cùng slot?
21. WATCH/MULTI/EXEC trong Cluster yêu cầu gì?
22. Lua script có được tự tạo key từ ARGV rồi truy cập node khác không?
23. Script Redis có tự rollback mọi ghi nếu một lệnh sau báo lỗi không?
24. Vì sao nên chọn hash tag theo aggregate?
25. Tag theo tenant có thể tạo hot slot trong trường hợp nào?
26. Resharding có thay đổi số slot của key không?
27. Khi resharding, vì sao lệnh cùng slot có thể gặp TRYAGAIN?
28. ASK khác MOVED ở cách client cập nhật topology?
29. Vì sao không hardcode hostname theo hash tag?
30. Thay tag trong key builder có thể đòi migration những dữ liệu nào?
31. RENAME có hỗ trợ source/destination khác slot không?
32. Làm sao giữ TTL khi đổi key format?
33. Khi nào một Hash đơn giản hơn nhiều key cùng tag?
34. SKU cực hot có thể làm nghẽn primary như thế nào?
35. Vì sao không nên ép mọi wallet vào một tag global?
36. Vì sao key builder cần kiểm tra brace injection?
37. Nếu serializer không dùng UTF-8 String, công thức tính slot client cần gì?
38. Vì sao client Cluster-aware vẫn cần xử lý failover và timeout?
39. Những metric nào phát hiện hot shard ngoài key count?
40. Khi nào cần database/outbox/reconciliation thay vì Redis transaction cross-aggregate?

## 31. Tổng kết và checklist thiết kế

Một cách thiết kế Redis Cluster có thể kiểm chứng:

1. **Xác định ranh giới nguyên tử:** nhóm đúng những key cần multi-key commands, WATCH/MULTI/EXEC hoặc script.
2. **Đặt hash tag rõ ràng:** dùng domain/aggregate ID ổn định, validate input và tránh dấu ngoặc sai.
3. **Kiểm tra slot:** dùng CLUSTER KEYSLOT và unit/integration tests; key prefix giống nhau chưa đủ.
4. **Tránh dồn tải:** không dùng một tag global hay tenant tag quá lớn; bucket khi nghiệp vụ cho phép.
5. **Phân biệt routing với semantics:** CROSSSLOT yêu cầu sửa thiết kế, MOVED/ASK cần routing, TRYAGAIN cần bounded retry.
6. **Lập kế hoạch migration:** đổi tag có thể đổi slot; cần bảo toàn TTL, key types và xử lý đồng thời.
7. **Bảo toàn tính đúng:** same-slot không bảo đảm rollback, exactly-once hoặc transaction xuyên shards/SQL.

**Điểm cần nhớ:** Redis Cluster chọn hash slot bằng **CRC16/XMODEM modulo 16.384**. Nếu key có **hash tag {...} hợp lệ**, Redis tính trên nội dung tag thay vì toàn bộ tên key. Các key cần một thao tác đa key phía server phải **cùng slot**, nhưng gắn mọi key vào một tag có thể tạo **hot slot không thể chia nhỏ chỉ bằng cách thêm primary**. Hãy chọn tag theo aggregate, kiểm tra bằng CLUSTER KEYSLOT, dùng Java key builder và Cluster-aware client, đồng thời thiết kế migration, retry và idempotency để bảo vệ tính đúng khi mở rộng.

Tài liệu tham khảo chính thức: [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/), [Redis Cluster tutorial](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/), [CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/) và [Redis scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/).
