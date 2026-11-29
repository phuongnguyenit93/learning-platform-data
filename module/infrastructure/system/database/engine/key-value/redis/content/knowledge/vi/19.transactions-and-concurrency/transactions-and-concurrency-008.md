# Giới hạn nhiều khóa và hash slot trong Redis Cluster

## 1. Mục tiêu bài học

Trong một ứng dụng Java sử dụng Redis, việc đọc một key bằng `GET` thường khá đơn giản. Nhưng khi ứng dụng chuyển từ **Redis standalone** sang **Redis Cluster**, một số đoạn code từng chạy bình thường có thể bất ngờ báo:

```text
CROSSSLOT Keys in request don't hash to the same slot
```

Ví dụ: một service muốn cập nhật trạng thái đơn hàng và số dư dự trữ trong **một transaction**, hoặc đọc nhiều key cùng lúc bằng `MGET`. Trên Redis Cluster chuẩn, các key được phân tán theo **hash slot**; một thao tác nhiều key chỉ có thể thực hiện theo quy tắc phân phối mà Cluster hỗ trợ.

Bài thuộc chương **Giao dịch và đồng thời** của module Redis, tập trung vào giới hạn nhiều khóa trong **Redis Open Source Cluster theo giao thức cluster chuẩn**. Một số sản phẩm Redis Cloud/Enterprise có cơ chế điều phối khác hoặc ngoại lệ cho một số lệnh; không mặc định áp dụng những ngoại lệ đó cho Redis Cluster OSS.

Sau bài học, bạn có thể:

1. Giải thích vì sao Redis chia không gian key thành **16.384 hash slot** và cách tính slot bằng CRC16.
2. Dùng `CLUSTER KEYSLOT` xác định slot của từng key, hiểu `CROSSSLOT` khác `MOVED`, `ASK` và `TRYAGAIN` ra sao.
3. Thiết kế **hash tag** trong tên key để những key thực sự cần thao tác cùng nhau được đặt vào cùng slot.
4. Xác định giới hạn của `MGET`, `MSET`, `DEL` nhiều key, các phép tập hợp, `RENAME`, `MULTI/EXEC`, `WATCH` và Lua script.
5. Phân biệt tính nguyên tử trong **một slot** với việc gom nhiều thao tác trên **nhiều slot** ở tầng ứng dụng.
6. Tổ chức code Java/Jedis Cluster an toàn, xử lý redirect, retry, kiểm thử cùng slot và rủi ro hot key.

> **Thông điệp chính:** Redis Cluster không phải một transaction coordinator phân tán cho toàn bộ keyspace. **Cùng hash slot** là điều kiện nền tảng cho hầu hết thao tác nhiều khóa có ngữ nghĩa nguyên tử trong Cluster OSS. **Cùng node nhưng khác slot vẫn không đủ.**

## 2. Nhắc lại mô hình Redis Cluster

Redis Cluster phân phối key lên nhiều primary node. Thay vì chọn node trực tiếp bằng tên key, Redis trước hết ánh xạ key vào một **slot nguyên từ 0 đến 16.383**, rồi mỗi primary chịu trách nhiệm phục vụ một tập slot.

```text
                   Redis Cluster
               16.384 hash slots

          0                           16383
          +-------------------------------+
          |       Toàn bộ keyspace        |
          +-------------------------------+
                |           |          |
                v           v          v
           Primary A    Primary B  Primary C
           slots ...     slots ...  slots ...
                |           |          |
             Replica     Replica    Replica

  Key -> thuật toán hash -> hash slot -> primary sở hữu slot
```

Khi cluster ổn định, **mỗi slot** có một primary đang chịu trách nhiệm. Nhiều slot có thể nằm trên cùng một primary, nhưng Redis vẫn phân biệt chúng về mặt quy tắc thực thi thao tác nhiều key.

Ví dụ giả định:

| Key | Slot | Node đang phục vụ |
| --- | ---: | --- |
| `cart:42` | 3000 | Primary A |
| `profile:42` | 7100 | Primary A |
| `inventory:sku-9` | 12000 | Primary C |

Hai key đầu **cùng Primary A nhưng khác slot**. Một lệnh `MGET cart:42 profile:42` không tự trở thành hợp lệ chỉ vì hiện tại chúng đang do cùng một process Redis phục vụ.

Các số slot trong bảng **chỉ minh họa**. Phải chạy `CLUSTER KEYSLOT` để biết số thực của key cụ thể.

### 2.1. Redis standalone và Redis Cluster

| Đặc điểm | Standalone | Redis Cluster chuẩn |
| --- | --- | --- |
| Phân phối key | Một instance phục vụ keyspace | Key được phân phối theo 16.384 slot |
| `GET` một key | Hoạt động trên instance | Client phải tới node giữ slot |
| `MGET` nhiều key | Có thể đọc nhiều key trong một lệnh | Thông thường tất cả key phải cùng slot |
| `MULTI/EXEC` nhiều key | Có thể giao dịch trên key trong instance | Key của transaction phải cùng slot |
| Lua nhiều key | Có thể gọi nhiều key trong cùng instance | Các key mà script truy cập phải cùng slot, khai báo rõ |
| Phối hợp xuyên các node | Không đặt vấn đề trong một instance | Không có transaction toàn Cluster mặc định |
| Redis database index | Có thể dùng nhiều DB tùy cấu hình | Redis Cluster sử dụng database 0, không hỗ trợ `SELECT` DB độc lập như standalone |

Redis Cluster tăng khả năng mở rộng và phân tán dữ liệu, nhưng đánh đổi bằng những ràng buộc về **data locality** và xử lý nhiều key.

## 3. Hash slot được tính như thế nào?

Khi key **không có hash tag hợp lệ**, công thức cơ bản:

\[
\operatorname{slot}(key)=\operatorname{CRC16}_{\mathrm{XMODEM}}(key)\bmod 16384
\]

CRC16 dùng ở đây là biến thể **XMODEM** với polynomial `0x1021`, giá trị khởi tạo `0x0000` và không đảo thứ tự bit đầu vào/đầu ra. Tính trên **byte của tên key**, không dựa trên kiểu dữ liệu/value của key.

Ví dụ một key được lưu bằng String, Hash hay Sorted Set không ảnh hưởng slot nếu **tên key giống nhau**; loại dữ liệu không đi vào hàm băm phân phối.

### 3.1. Một số thuộc tính cần ghi nhớ

- Số slot cố định là **16.384**, được đánh số từ `0` đến `16383`.
- Hai key khác nhau **có thể tình cờ trùng slot** do hash collision; không nhất thiết phải có hash tag mới cùng slot.
- Hai key có tên gần giống nhau **không được bảo đảm** cùng slot.
- Một slot có thể chứa **nhiều key**, thuộc nhiều cấu trúc dữ liệu.
- Một primary thường phục vụ **nhiều slot**; số node không phải số slot.
- Di chuyển slot giữa node **không đổi kết quả hàm băm của key**.

### 3.2. Kiểm tra slot thay vì đoán

Kết nối đến một Redis Cluster để chạy:

```redis
CLUSTER KEYSLOT user:1
CLUSTER KEYSLOT user:2
CLUSTER KEYSLOT order:42:state
CLUSTER KEYSLOT order:42:total
```

`CLUSTER KEYSLOT key` trả một số nguyên trong `0..16383`. Không suy rằng hai key ở cùng tenant hoặc cùng prefix sẽ tự có cùng slot; cần đo hoặc thiết kế hash tag.

Trong Redis CLI, sử dụng chế độ nhận biết Cluster nếu cần chuyển hướng giữa các node:

```bash
redis-cli -c -h 127.0.0.1 -p 7000
```

Địa chỉ/port trên là **ví dụ môi trường thực hành**. Cần thay bằng endpoint của Cluster bạn được phép truy cập; lệnh này không khởi tạo một Cluster mới.

### 3.3. Tên key và kết quả theo byte

Redis không chuẩn hóa Unicode trong tên key trước khi hash. Hai chuỗi nhìn tương tự nhưng dùng các dãy byte UTF-8 khác nhau có thể nhận **slot khác nhau**. Trong hệ thống Java, nên chuẩn hóa cách tạo ID/key theo quy ước ổn định, ví dụ dùng ASCII cho mã nội bộ, và không tự ý đổi cách serialize tên key giữa các service.

## 4. Hash tag: buộc các key liên quan vào cùng slot

Redis Cluster hỗ trợ **hash tag**: khi tên key có cặp ngoặc nhọn hợp lệ với nội dung không rỗng, Redis chỉ hash phần nằm giữa dấu `{` và `}` hợp lệ đầu tiên theo quy tắc của Cluster.

Ví dụ:

```text
shop:order:{42}:state
shop:order:{42}:total
shop:order:{42}:events
             ^^
   Cùng hash tag = "42"
```

Ba key trên có **cùng slot**, mặc dù phần prefix và suffix có thể khác nhau.

### 4.1. Xác minh bằng CLUSTER KEYSLOT

```redis
CLUSTER KEYSLOT demo:cluster:{order42}:state
CLUSTER KEYSLOT demo:cluster:{order42}:total
CLUSTER KEYSLOT demo:cluster:{order42}:audit
```

Cả ba sẽ trả cùng số slot, vì phần được hash đều là `order42`.

Đổi tag:

```redis
CLUSTER KEYSLOT demo:cluster:{order43}:state
```

Key tag `order43` **không được bảo đảm** cùng slot với tag `order42`. Chúng có thể tình cờ trùng slot theo CRC16, nhưng không nên dựa vào sự trùng hợp đó trong thiết kế.

### 4.2. Quy tắc nhận dạng hash tag không phải “mọi cặp ngoặc”

Redis xét từ dấu `{` đầu tiên và dấu `}` đầu tiên xuất hiện sau đó:

| Tên key | Phần được hash |
| --- | --- |
| `foo{user42}bar` | `user42` |
| `a{cart42}:items` | `cart42` |
| `b{cart42}:total` | `cart42` |
| `foo{}{bar}` | **Toàn bộ tên key**, vì cặp đầu có nội dung rỗng |
| `foo{{bar}}zap` | `{bar`, vì đó là nội dung giữa `{` đầu tiên và `}` đầu tiên |
| `foo{a}{b}` | `a`, cặp đầu tiên hợp lệ được chọn |
| `foo{unclosed` | **Toàn bộ tên key**, vì không có dấu `}` hợp lệ phía sau |

Vì thế không nên đặt tên key gồm nhiều dấu ngoặc tùy tiện rồi tin rằng Redis tự chọn cặp “đúng ý nghiệp vụ”. Đối với code tạo key, hãy dùng một template đơn giản và test bằng `CLUSTER KEYSLOT`.

### 4.3. “Cùng slot” khác “cùng prefix”

Hai key:

```text
shop:order:42:state
shop:order:42:total
```

cùng prefix `shop:order:42:` nhưng Redis hash **toàn bộ tên** nếu không có tag, nên có thể khác slot.

Ngược lại:

```text
shop:order:{42}:state
shop:order:{42}:total
```

có cùng phần hash `42`, nên **chắc chắn cùng slot**.

**Không phải chỉ có hash tag mới đưa được hai key vào một slot**; nhưng đây là cách chủ động và ổn định nhất để nhóm key liên quan.

## 5. CROSSSLOT: tại sao một lệnh nhiều key bị từ chối?

Thông báo điển hình:

```text
(error) CROSSSLOT Keys in request don't hash to the same slot
```

Nó có nghĩa là một lệnh đang yêu cầu Redis thao tác trên **nhiều key thuộc các slot khác nhau**, trong khi lệnh đó yêu cầu single-slot trong Redis Cluster chuẩn. Đây là lỗi **vi phạm phân phối key**, không phải chỉ đơn giản “chưa đúng node”.

Ví dụ các key độc lập:

```redis
CLUSTER KEYSLOT user:1
CLUSTER KEYSLOT user:2
MGET user:1 user:2
```

Trong Redis Cluster, hai key `user:1` và `user:2` có slot khác nhau, nên `MGET` thông thường bị từ chối với `CROSSSLOT`.

### 5.1. Một lệnh nhiều key hợp lệ

```redis
MSET demo:cluster:{u42}:name "An" demo:cluster:{u42}:city "Da Nang"
MGET demo:cluster:{u42}:name demo:cluster:{u42}:city
```

Hai key cùng tag `u42` nên cùng slot. `MSET` có thể ghi cả hai và `MGET` có thể đọc cả hai **trong một lệnh server**.

Với cùng ví dụ, dùng tag khác:

```redis
MGET demo:cluster:{u42}:name demo:cluster:{u43}:name
```

Không được mặc định sẽ thành công, vì `u42` và `u43` thường khác slot. Trước khi thử trên production, kiểm tra slot và phạm vi dữ liệu được phép truy cập.

### 5.2. Vì sao client cluster-aware không “chữa” CROSSSLOT?

Jedis Cluster, Lettuce Cluster và `redis-cli -c` có khả năng định tuyến lệnh sang node thích hợp. Nhưng:

- Một lệnh nhiều key như `MGET` vẫn là **một lệnh logic cần xử lý** theo quy tắc của Redis.
- Nếu các key ở nhiều slot, chuyển lệnh sang node A hay node B đều **không biến nó thành transaction xuyên slot**.
- Một số client có API **tự phân tách** thao tác đọc/ghi thành nhiều lệnh per-key hoặc per-slot. Khi đó kết quả có thể “trông như MGET đa slot”, nhưng **không còn tính nguyên tử hay snapshot cùng thời điểm**.

Không đánh đồng **client tự chia batch** với **server hỗ trợ một lệnh nguyên tử đa slot**.

## 6. Những lệnh nhiều key thường chịu giới hạn cùng slot

| Nhóm lệnh | Ví dụ | Điều kiện trong Redis Cluster chuẩn |
| --- | --- | --- |
| Đọc/ghi nhiều key | `MGET`, `MSET`, `MSETNX` | Key trong một lệnh phải cùng slot |
| Xóa nhiều key | `DEL k1 k2`, `UNLINK k1 k2` | Khi xử lý như một lệnh đa key, các key phải cùng slot |
| Đổi tên/copy | `RENAME source dest`, `RENAMENX`, `COPY` | Source và destination phải cùng slot |
| Phép tập hợp | `SUNION`, `SINTER`, `SDIFF`, `SINTERSTORE` | Các key tham gia phải cùng slot |
| Tập hợp có điểm | `ZUNION`, `ZINTER`, `ZDIFF` và biến thể `STORE` | Các key tham gia phải cùng slot |
| Di chuyển giữa list | `LMOVE source dest ...`, `BLMOVE` | Các key tham gia phải cùng slot |
| Bitwise | `BITOP operation dest key [key ...]` | Destination và source phải cùng slot |
| Đọc nhiều Streams | `XREAD STREAMS k1 k2 id1 id2` | Các stream key phải cùng slot |
| Giao dịch | `WATCH` / `MULTI` / `EXEC` | Tập key bị theo dõi và sử dụng phải cùng slot |
| Lua/Redis Functions | `EVAL`/`EVALSHA`/`FCALL` nhiều key | Key được truy cập phải khai báo và cùng slot |

**Quan trọng:** một số lệnh như `HGETALL`, `HMGET key field1 field2`, `MSET`… có chữ “multi” theo những nghĩa khác nhau. `HMGET` đọc **nhiều field của một Hash key** nên thực chất là **single-key**, không cần hash tag giữa các field. Tương tự, `ZADD key score member ...` có nhiều member nhưng chỉ đụng **một key**.

### 6.1. Ví dụ Hash: một key chứa nhiều field

Thay vì lưu hai key:

```text
shop:order:42:status
shop:order:42:amount
```

Bạn có thể lưu chúng vào **một Redis Hash**:

```redis
HSET demo:cluster:order42 status "CREATED" amountVnd "250000"
HMGET demo:cluster:order42 status amountVnd
```

`HMGET` ở đây là thao tác **một key**, nên không gặp bài toán cross-slot. Nhưng các field cùng Hash có chung TTL key, quota bộ nhớ và chính sách phân quyền ở cấp key; cần cân nhắc khi chọn mô hình.

### 6.2. Trong Cluster chuẩn: cùng node vẫn phải cùng slot

Một số câu hỏi phỏng vấn hỏi: “Nếu hai key ở hai slot khác nhau nhưng hiện cùng primary, `MGET` có được không?”.

**Không nên dựa vào vị trí node.** Redis Cluster giữ quy tắc single-slot cho lệnh tương ứng; việc slot được gán lại do resharding có thể xảy ra bất cứ lúc nào. Data locality của transaction dựa vào **slot**, không phải “tình cờ cùng địa chỉ IP”.

### 6.3. Ngoại lệ theo sản phẩm không phá quy tắc thiết kế chung

Redis Cloud/Enterprise hoặc Active-Active có thể cung cấp cơ chế xử lý cross-slot đặc biệt cho **một số lệnh đọc hoặc cấu hình**. Do đó, hãy xác định rõ deployment trước khi áp dụng bảng quy tắc ở trên. Trong bài này, tất cả lệnh minh họa hướng tới **Redis Open Source Cluster** theo cluster specification.

## 7. Thiết kế hash tag theo ranh giới giao dịch

Không phải mọi key trong ứng dụng cần cùng slot. Hash tag nên phản ánh **ranh giới nhỏ nhất của các thao tác cần nguyên tử**, ví dụ một order, một cart, một account hoặc một job.

### 7.1. Một order gồm nhiều key liên quan

Ví dụ:

```text
prod:shop:order:{order42}:status
prod:shop:order:{order42}:total
prod:shop:order:{order42}:audit

prod:shop:order:{order43}:status
prod:shop:order:{order43}:total
```

Nhóm `order42` cùng slot; nhóm `order43` có thể nằm ở slot khác. Các thao tác chỉ liên quan một đơn hàng có thể thực hiện trong một giao dịch Redis.

### 7.2. Một tenant có rất nhiều key: không nên gom hết

Ví dụ gây rủi ro:

```text
prod:shop:{tenantA}:order:1
prod:shop:{tenantA}:order:2
prod:shop:{tenantA}:order:3
...
prod:shop:{tenantA}:order:1000000
```

Tất cả key tenant A bị ép vào **một slot**, tức về cơ bản **một primary** tại một thời điểm. Nếu tenant lớn, có thể tạo hot slot, hot shard, giới hạn thông lượng và phân phối dữ liệu lệch.

**Quy tắc:** hash tag phải chứa đúng **đơn vị cần thao tác chung**, không nhất thiết là đơn vị tổ chức rộng nhất.

### 7.3. Phân vùng theo order, không theo toàn bộ tenant

Ví dụ:

```text
prod:shop:{tenantA:order42}:status
prod:shop:{tenantA:order42}:total
prod:shop:{tenantA:order43}:status
prod:shop:{tenantA:order43}:total
```

Một order có các key liên quan cùng slot, nhưng nhiều order thuộc tenant A không bị ép tất cả vào cùng slot. Nếu nghiệp vụ **bắt buộc** thực hiện transaction giữa hai order, cần đánh giá lại mô hình vì hai order khác tag có thể ở hai slot.

### 7.4. Không cho người dùng tự tạo tag không kiểm soát

Nên chuẩn hóa các ký tự trong tag và đảm bảo ID không chứa `{`/`}` tùy ý. Một ID do người dùng nhập có ngoặc có thể làm thay đổi cách Redis tìm hash tag.

Đặt tên key theo quy ước ứng dụng là vấn đề **đúng đắn**, không tự là cơ chế bảo mật. Vẫn phải cấu hình Redis ACL và phân quyền nghiệp vụ phù hợp.

## 8. MULTI/EXEC trong Cluster: phạm vi nguyên tử

Redis transaction có các lệnh `MULTI`, `EXEC` và `DISCARD`. Các lệnh được đưa vào hàng đợi sau `MULTI`; khi `EXEC` chạy, Redis thực thi chúng **liên tiếp, không cho client khác xen vào giữa**.

Trong Redis Cluster chuẩn, giao dịch này phải sử dụng key thuộc **cùng hash slot**.

### 8.1. Ví dụ thành công trong cùng slot

```redis
MULTI
SET demo:cluster:{order42}:status "PAID"
INCRBY demo:cluster:{order42}:payments 1
EXEC
```

Kết quả:

```text
MULTI  -> OK
SET    -> QUEUED
INCRBY -> QUEUED
EXEC   -> kết quả từng lệnh, thực thi liên tiếp
```

Hai key `demo:cluster:{order42}:status` và `demo:cluster:{order42}:payments` cùng slot nhờ tag `order42`. Trong môi trường thử nghiệm sạch, đây là ví dụ hợp lệ.

**Lưu ý:** nếu key `payments` trước đó chứa chuỗi không phải số, `INCRBY` sẽ lỗi tại thời điểm thực thi; Redis transaction **không tự rollback** các lệnh trước như database quan hệ.

### 8.2. Ví dụ transaction xuyên slot không hợp lệ

```redis
MULTI
SET demo:cluster:{order42}:status "PAID"
SET demo:cluster:{order43}:status "PAID"
EXEC
```

Trong Redis Cluster, nhóm key của hai order không được bảo đảm cùng slot; nếu slot khác, transaction bị từ chối theo quy tắc Cluster. Thông báo lỗi cụ thể có thể xuất hiện khi client queue command hoặc khi giao dịch được đánh giá, tùy phiên bản và client.

**Không dùng ví dụ này trên production**: chạy trên key demo, và sau bất kỳ lỗi queue nào hãy dùng `DISCARD` hoặc để client quản lý/đóng context transaction thích hợp.

### 8.3. MULTI/EXEC không phải rollback khi lỗi runtime

Khác với nhiều database ACID, Redis không làm rollback tự động nếu một command bên trong `EXEC` lỗi runtime. Ví dụ logic:

```redis
MULTI
SET demo:cluster:{order42}:status "PAID"
LPUSH demo:cluster:{order42}:status "wrong-type"
EXEC
```

`SET` làm key thành String, `LPUSH` tiếp theo dùng cùng key nhưng đòi List và báo `WRONGTYPE` trong kết quả giao dịch. Lệnh `SET` trước đó **không tự được hoàn tác**. Cần validate kiểu dữ liệu/đầu vào trước giao dịch và thiết kế cơ chế khắc phục side effect nếu có lỗi.

### 8.4. Không cố “bẻ” quy tắc bằng nhiều MULTI riêng

Nếu ứng dụng thực hiện:

```text
Transaction A: ghi slot 1000 -> thành công
Transaction B: ghi slot 7000 -> thất bại
```

thì không có cơ chế Redis Cluster mặc định tự hoàn tác transaction A. Hai transaction riêng **không tương đương một transaction nguyên tử xuyên slot**.

## 9. WATCH và cạnh tranh đồng thời trong một slot

`WATCH` cung cấp cơ chế **optimistic locking** kiểu check-and-set (CAS): nếu một key đã WATCH bị thay đổi trước `EXEC`, transaction sẽ **abort** thay vì thực thi các command đã queue.

Trong Redis Cluster chuẩn, tất cả key được WATCH và được sử dụng trong transaction phải thuộc cùng slot.

### 9.1. Ví dụ đặt chỗ từ số lượng tồn kho

Giả sử hai key cùng tag:

```text
demo:cluster:{sku42}:available
demo:cluster:{sku42}:reserved
```

Chuẩn bị dữ liệu:

```redis
SET demo:cluster:{sku42}:available 5
SET demo:cluster:{sku42}:reserved 0
```

Một client muốn đặt trước 2 đơn vị:

```redis
WATCH demo:cluster:{sku42}:available demo:cluster:{sku42}:reserved
GET demo:cluster:{sku42}:available
GET demo:cluster:{sku42}:reserved
MULTI
DECRBY demo:cluster:{sku42}:available 2
INCRBY demo:cluster:{sku42}:reserved 2
EXEC
```

Đoạn CLI minh họa **chỉ an toàn về nghiệp vụ nếu tầng ứng dụng đã kiểm tra** số lượng khả dụng đọc được có đủ 2 và kiểu dữ liệu hợp lệ **trước khi MULTI**. Nếu kiểm tra thấy không đủ, cần `UNWATCH` và không thực thi các lệnh trừ kho.

Nếu client khác sửa một key đang WATCH giữa bước `WATCH` và `EXEC`, kết quả `EXEC` có thể là **nil/null**: cần đọc lại và thử lại theo giới hạn retry, không coi nil là “đặt chỗ thành công”.

### 9.2. WATCH không tự làm phép kiểm tra nghiệp vụ

`WATCH` chỉ phát hiện **thay đổi trên key**. Nó không tự kiểm tra số lượng kho có đủ, tài khoản có quyền chuyển tiền hay một giao dịch đơn hàng đã được xác nhận hay chưa. Những điều kiện này phải nằm trong logic ứng dụng/script và được thiết kế cùng cơ chế concurrency.

### 9.3. WATCH và TTL

Nếu key đang WATCH bị sửa, bị xóa, hoặc hết hạn/evict trong khoảng theo dõi, Redis phiên bản hiện đại có thể khiến `EXEC` abort. Chi tiết có thay đổi lịch sử ở Redis **trước 6.0.9**; tránh phụ thuộc vào hành vi cũ nếu kiểm thử.

Key cùng tag vẫn có TTL **riêng từng key**. Hash tag chỉ quyết định slot, không đồng bộ hạn dùng hay vòng đời của chúng.

## 10. Lua script và Redis Functions: giới hạn slot

Lua cho phép đọc/ghi nhiều key bằng một lần gọi `EVAL` và chạy như một thao tác nguyên tử về mặt **khả năng xen lệnh**. Nhưng trong Redis Cluster chuẩn, script phải tuân thủ:

1. **Tất cả tên key được script truy cập phải khai báo rõ** trong danh sách `KEYS[]` khi gọi script.
2. Những key script truy cập phải cùng hash slot.
3. Không tự dựng tên key mới trong script từ dữ liệu, `ARGV` hoặc giá trị đọc từ Redis rồi truy cập chúng tùy tiện.
4. Các tham số không phải tên key phải đi trong `ARGV[]`.

### 10.1. Script đặt chỗ nguyên tử trong cùng slot

Ví dụ Lua:

```lua
-- KEYS[1] = available inventory
-- KEYS[2] = reserved inventory
-- ARGV[1] = quantity (integer > 0), validated by the application

local qty = tonumber(ARGV[1])
if not qty or qty <= 0 or qty % 1 ~= 0 then
    return redis.error_reply("invalid quantity")
end

local available = tonumber(redis.call("GET", KEYS[1]) or "0")
if not available then
    return redis.error_reply("invalid available stock")
end

if available < qty then
    return 0
end

redis.call("DECRBY", KEYS[1], qty)
redis.call("INCRBY", KEYS[2], qty)
return 1
```

Trong môi trường lab, cú pháp gọi có thể là:

```redis
EVAL "local q=tonumber(ARGV[1]); if not q or q<=0 or q%1~=0 then return redis.error_reply('invalid qty') end; local a=tonumber(redis.call('GET',KEYS[1]) or '0'); if not a then return redis.error_reply('bad stock') end; if a<q then return 0 end; redis.call('DECRBY',KEYS[1],q); redis.call('INCRBY',KEYS[2],q); return 1" 2 demo:cluster:{sku42}:available demo:cluster:{sku42}:reserved 2
```

Hai key cùng tag `sku42`, vì vậy phù hợp yêu cầu Cluster. Script trả `1` khi dự trữ thành công, `0` khi thiếu hàng; ứng dụng vẫn cần xử lý các lỗi khác như sai kiểu của `reserved`.

**Quan trọng:** script Redis được thực thi không bị lệnh khác xen vào, nhưng **không có rollback tự động** nếu script đã ghi vào một key rồi gặp lỗi runtime khi ghi key tiếp theo. Để bài toán có bảo đảm dữ liệu mạnh hơn, hãy validate các điều kiện có thể lỗi trước mọi thao tác ghi và thiết kế trạng thái/kiểu dữ liệu rõ ràng.

### 10.2. Ví dụ sai: key nằm trong ARGV

```redis
EVAL "return redis.call('GET', ARGV[1])" 0 demo:cluster:{sku42}:available
```

Trên Redis Cluster, cách truyền một key như đối số thường `ARGV` và để script tự quyết định truy cập key đó vi phạm quy tắc khai báo key; không dùng mẫu này trong production.

Cú pháp đúng:

```redis
EVAL "return redis.call('GET', KEYS[1])" 1 demo:cluster:{sku42}:available
```

Không cố dùng `EVAL` hoặc Redis Functions để “đi vòng” giới hạn nhiều slot. Functions cũng phải tuân thủ quy tắc key access của Cluster.

### 10.3. Luồng dài hay side effect ngoài Redis

Một script chạy lâu có thể chiếm thời gian xử lý trên server và tăng latency. Script cũng không thể hoàn tác email đã gửi, thanh toán đã xử lý hoặc database ngoài Redis đã được cập nhật. Redis atomicity không tương đương atomicity xuyên mọi hệ thống trong nghiệp vụ.

## 11. RENAME, COPY, LMOVE và các thao tác chuyển dữ liệu

Các lệnh thao tác hai key cũng chịu ràng buộc slot.

Ví dụ hợp lệ:

```redis
SET demo:cluster:{order42}:draft "CREATED"
RENAME demo:cluster:{order42}:draft demo:cluster:{order42}:status
GET demo:cluster:{order42}:status
```

Source và destination cùng slot nhờ tag `order42`. Trái lại:

```redis
RENAME demo:cluster:{order42}:status demo:cluster:{order43}:status
```

thường bị `CROSSSLOT` vì hai tag khác slot.

### 11.1. Không coi GET + SET + DEL là RENAME nguyên tử

Một giải pháp tự chế:

```text
GET oldKey
SET newKey value
DEL oldKey
```

có thể di chuyển dữ liệu **theo từng bước**, nhưng:

- Client khác có thể đọc thấy trạng thái trung gian.
- Client có thể mất kết nối sau `SET` nhưng trước `DEL`.
- TTL, kiểu dữ liệu và các metadata không tự được bảo toàn nếu bạn chỉ di chuyển chuỗi giá trị.
- Xử lý trùng và xung đột phải được định nghĩa.

Vì vậy, khi dữ liệu chuyển qua các slot, cần thiết kế **migration/saga** với tính nhất quán chấp nhận được, không giả định ba lệnh tương đương `RENAME`.

### 11.2. Các lệnh collection cũng cần thiết kế layout

Ví dụ giao việc giữa hai List:

```redis
LPUSH demo:cluster:{queue42}:waiting jobA jobB
LMOVE demo:cluster:{queue42}:waiting demo:cluster:{queue42}:processing RIGHT LEFT
```

Hai List trong ví dụ cùng slot. Nếu đổi destination thành một key có tag khác, `LMOVE` không còn hợp lệ trong Redis Cluster chuẩn. Đây là lý do mô hình reliable queue với nhiều List nên **đặt tag theo hàng đợi** thay vì theo worker bất kỳ.

## 12. MOVED, ASK và TRYAGAIN khác CROSSSLOT thế nào?

Trong vận hành Cluster, các lỗi sau có bản chất khác nhau:

| Thông báo | Ý nghĩa | Phản ứng thông thường |
| --- | --- | --- |
| `CROSSSLOT` | Một lệnh đang đụng các key thuộc **slot khác nhau** | Thiết kế lại key/hash tag hoặc chia thao tác; không retry y nguyên |
| `MOVED slot host:port` | Slot thuộc **node khác** so với node nhận lệnh | Cluster-aware client cập nhật slot map và định tuyến lại |
| `ASK slot host:port` | Slot **đang di chuyển**; thao tác cần chuyển tạm tới node đích | Cluster-aware client làm redirect tạm theo `ASKING`, không coi là ownership cố định |
| `TRYAGAIN` | Thao tác tạm thời không thể hoàn tất, ví dụ multi-key trong lúc di chuyển slot | Retry có giới hạn/backoff, sau khi xác minh tính an toàn |
| `CLUSTERDOWN` | Cluster không thể phục vụ một số yêu cầu do tình trạng cluster | Kiểm tra sức khỏe cluster, slot coverage, failover |

### 12.1. MOVED không phải CROSSSLOT

Giả sử:

```text
Client gửi GET cart:{42}:status đến Primary A
Slot của key đã thuộc Primary B
Primary A trả MOVED slot B
```

Đây là **một key hợp lệ** được gửi sai node; client có thể chuyển đến node sở hữu slot.

Ngược lại, nếu `MGET k1 k2` đòi hai slot khác nhau, **không có một node chuyển hướng đơn giản** nào khiến cùng một lệnh trở thành transaction single-slot.

### 12.2. ASK trong giai đoạn resharding

Khi đang chuyển một slot giữa các node, Redis có thể trả `ASK` tới node đích cho một lệnh. Khác với `MOVED`, `ASK` **không có nghĩa quyền sở hữu slot đã đổi hẳn**; client phải xử lý redirect tạm và gửi `ASKING` trong giao thức phù hợp.

Đừng tự bắt mọi lỗi và thay toàn bộ bằng retry vô hạn. Một cluster-aware client có xử lý redirect và giới hạn số lần thử sẽ đáng tin cậy hơn cách tự parse địa chỉ node rải rác trong ứng dụng.

### 12.3. TRYAGAIN dù mọi key cùng slot

Một điều dễ bỏ qua: dù hai key có cùng tag, trong lúc **resharding** có thể có key đã ở node đích và key khác vẫn ở node nguồn. Lệnh nhiều key có thể tạm thời trả `TRYAGAIN` cho đến khi slot được chuyển xong.

Điều đó **không phủ nhận** điều kiện cùng slot; nó cho thấy cùng slot là điều kiện cần cho multi-key operation, nhưng chưa phải bảo đảm tuyệt đối về khả dụng khi hệ thống đang di chuyển slot.

## 13. Retry và tính đúng đắn khi xảy ra lỗi mạng

Một lệnh `INCRBY` hoặc `ZINCRBY` là thao tác **không idempotent** nếu gửi lặp. Ví dụ:

```text
Client gửi INCRBY key 1
Redis đã cộng 1 thành công
Response bị mất do mạng
Client retry cùng lệnh
Redis cộng thêm 1 lần nữa
```

Chỉ từ một timeout, ứng dụng **không biết chắc** lệnh đầu đã thực thi hay chưa.

### 13.1. Phân loại lỗi trước khi retry

- **CROSSSLOT:** sai mô hình key trong một lệnh; retry y nguyên thường vẫn sai.
- **MOVED/ASK:** thử lại sau khi routing đúng theo cơ chế cluster-aware client.
- **TRYAGAIN:** có thể tạm thời; retry có backoff, giới hạn số lần và giám sát.
- **Timeout/connection reset:** trạng thái thực thi không chắc chắn; yêu cầu **idempotency** trước khi gửi lại các command có side effect.
- **WRONGTYPE/validation error:** sửa dữ liệu hoặc logic, không retry vô điều kiện.

### 13.2. Thiết kế idempotency cho một nghiệp vụ

Trong hệ thống đơn hàng, có thể dùng `requestId`/`eventId` duy nhất để ghi nhận đã xử lý. Nếu nhiều key cần cập nhật trong một slot, một script có thể kiểm tra một marker idempotency và cập nhật dữ liệu trong **một thao tác** (marker phải có cùng tag). Nhưng cần thiết kế TTL, thứ tự kiểm tra và hậu quả nếu script lỗi runtime.

Nếu nghiệp vụ có side effect ở database hoặc dịch vụ thanh toán, Redis không tự cấp một giao dịch phân tán xuyên hệ thống. Cân nhắc transactional outbox, Saga hoặc mô hình bảo đảm khác phù hợp.

## 14. Khi key nằm ở nhiều slot: ba hướng thiết kế

### 14.1. Hướng A — Gom key thật sự cần transaction vào cùng slot

Sử dụng hash tag:

```text
prod:shop:{order42}:status
prod:shop:{order42}:total
prod:shop:{order42}:retryCount
```

Phù hợp khi một nghiệp vụ chủ yếu thao tác trên **một order**, không phải mọi order của toàn hệ thống.

Ưu điểm: cho phép `MGET`, `MSET`, `WATCH`/`MULTI`, script nhiều key trong cùng slot. Nhược điểm: nhóm quá lớn có thể thành hot slot.

### 14.2. Hướng B — Lưu các thuộc tính cần nguyên tử trong một key

Ví dụ dùng Hash:

```redis
HSET prod:shop:order42 status "CREATED" amountVnd "250000" retryCount "0"
HINCRBY prod:shop:order42 retryCount 1
HMGET prod:shop:order42 status amountVnd retryCount
```

Đây là thao tác **một Redis key**. Với yêu cầu chuyển trạng thái phức tạp, bạn vẫn cần kiểm soát race condition hoặc script phù hợp trên key đó, nhưng tránh được giới hạn nhiều key.

Ưu điểm: đơn giản về slot và namespace. Nhược điểm: mọi field chia sẻ TTL và vòng đời; cấu trúc có thể không phù hợp khi dữ liệu tăng lớn hoặc cần lưu trữ độc lập.

### 14.3. Hướng C — Chia thành nhiều thao tác và chấp nhận eventual consistency

Ví dụ đọc trạng thái hai user khác slot:

```text
GET user:{42}:profile    -> slot X
GET user:{43}:profile    -> slot Y
Ứng dụng Java tổng hợp hai kết quả
```

Đây là cách hợp lý cho dashboard hoặc API đọc tổng hợp, **nếu chấp nhận dữ liệu được đọc ở hai thời điểm khác nhau**.

Nếu cần ghi nhiều slot với ràng buộc nghiệp vụ mạnh:

- Thiết kế **orchestrator/Saga** và trạng thái trung gian.
- Dùng event log/outbox để đồng bộ các bước.
- Định nghĩa retry, idempotency, bước bù (*compensation*) và cách khôi phục sau lỗi.
- Không quảng cáo đây là một transaction Redis nguyên tử xuyên slot.

### 14.4. Đọc cross-slot theo client không phải snapshot toàn Cluster

Một client có thể tự nhóm key theo slot rồi gửi nhiều `GET`, `MGET` nhóm nhỏ hoặc pipeline. Điều này giảm round-trip, nhưng:

```text
T1: GET keyA (slot A) -> valueA_old
T2: writer cập nhật keyA và keyB
T3: GET keyB (slot B) -> valueB_new
```

Ứng dụng có thể thấy kết hợp **giá trị cũ và mới**. Nếu cần snapshot nghiệp vụ nhất quán, phải thiết kế version/timestamp hoặc nguồn dữ liệu khác có bảo đảm phù hợp.

## 15. Java và Jedis Cluster: tạo key theo tag

Jedis có API cluster-aware. Trong dòng Jedis mới, Redis khuyến nghị `RedisClusterClient`; các dự án Jedis cũ hơn có thể đang dùng `JedisCluster`. Ví dụ dưới đây minh họa theo Jedis có `RedisClusterClient` và chỉ chạy trên **Redis Cluster thử nghiệm**.

### 15.1. Tạo key có hash tag ổn định

```java
public final class OrderRedisKeys {
    private OrderRedisKeys() {}

    private static String tag(String orderId) {
        if (orderId == null || !orderId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        return "{order:" + orderId + "}";
    }

    public static String status(String orderId) {
        return "prod:shop:" + tag(orderId) + ":status";
    }

    public static String total(String orderId) {
        return "prod:shop:" + tag(orderId) + ":total";
    }

    public static String retries(String orderId) {
        return "prod:shop:" + tag(orderId) + ":retries";
    }
}
```

Với `orderId = "42"`, ba key đều chứa tag `{order:42}`. Biểu thức kiểm tra ID bảo đảm key builder không đưa ngoặc nhọn tùy ý vào tag và giúp giữ nguyên quy ước giữa các service.

### 15.2. Đọc nhiều key cùng slot với Jedis

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.RedisClusterClient;

public class OrderClusterReadDemo {
    public static void main(String[] args) {
        Set<HostAndPort> seeds = new HashSet<>();
        seeds.add(new HostAndPort("127.0.0.1", 7000));
        seeds.add(new HostAndPort("127.0.0.1", 7001));

        String status = OrderRedisKeys.status("42");
        String total = OrderRedisKeys.total("42");

        try (RedisClusterClient redis = RedisClusterClient.create(seeds)) {
            redis.set(status, "CREATED");
            redis.set(total, "250000");

            // Hai key co cung hash tag, nen co cung slot.
            List<String> values = redis.mget(status, total);
            System.out.println(values); // [CREATED, 250000]
        }
    }
}
```

Ví dụ giả định Redis Cluster hoạt động ở các endpoint demo và phiên bản Jedis có API `RedisClusterClient.create(Set<HostAndPort>)`, `mget`. Hãy kiểm tra dependency/API thực tế và cấu hình bảo mật/TLS khi triển khai.

**Không nên sử dụng** `redis.mget(OrderRedisKeys.status("42"), OrderRedisKeys.status("43"))` rồi kỳ vọng server xử lý như một lệnh nguyên tử: hai ID khác nhau tạo hai tag khác nhau, slot không được bảo đảm trùng.

### 15.3. Java phải nhận biết ranh giới của transaction

Không phải phiên bản Jedis nào cũng cung cấp cùng API transaction khi làm việc với Cluster. Ngay cả khi client có API `multi`, ứng dụng phải bảo đảm:

- Các key được WATCH/đọc/ghi trong transaction cùng slot.
- Các lệnh trong transaction chạy trên **một context connection hợp lệ** của node phục vụ slot.
- Client xử lý redirect/resharding đúng; không tự chuyển connection giữa chừng.
- Có xử lý `EXEC` bị abort, lỗi runtime, timeout và lần retry không chắc chắn.

**Đừng dùng** một `Jedis` kết nối standalone vào node bất kỳ để giả lập cluster transaction rồi tự phát lệnh xuyên node. Hãy chọn driver cluster-aware và API transaction được hỗ trợ rõ ràng bởi phiên bản đang dùng.

### 15.4. Không kiểm tra slot bằng cách cắt tên key thủ công

Hash tag có quy tắc xác định riêng; không nên so sánh hai key bằng cách lấy substring từ dấu `{` cuối cùng. Với những key bất thường như `foo{}{bar}`, logic đó có thể sai so với Redis.

Hãy kiểm tra bằng `CLUSTER KEYSLOT` trong integration test hoặc sử dụng hàm hash-slot chính thức của client.

## 16. Ví dụ Java độc lập: tính slot theo CRC16 XMODEM

Để hiểu cơ chế và kiểm tra key builder ngay cả khi không truy cập server, có thể viết một helper Java tối giản. Ví dụ này minh họa đúng ý tưởng **lấy byte của hash tag hợp lệ, nếu không thì lấy toàn bộ tên key**, sau đó tính CRC16 XMODEM.

```java
import java.nio.charset.StandardCharsets;

public final class RedisClusterSlot {
    private RedisClusterSlot() {}

    public static int slot(String key) {
        if (key == null) {
            throw new IllegalArgumentException("key is null");
        }
        int left = key.indexOf('{');
        String toHash = key;
        if (left >= 0) {
            int right = key.indexOf('}', left + 1);
            if (right > left + 1) {
                toHash = key.substring(left + 1, right);
            }
        }

        byte[] bytes = toHash.getBytes(StandardCharsets.UTF_8);
        int crc = 0x0000;
        for (byte b : bytes) {
            crc ^= (b & 0xff) << 8;
            for (int bit = 0; bit < 8; bit++) {
                if ((crc & 0x8000) != 0) {
                    crc = ((crc << 1) ^ 0x1021) & 0xffff;
                } else {
                    crc = (crc << 1) & 0xffff;
                }
            }
        }
        return crc & 0x3fff;  // 16384 slots = 2^14
    }

    public static void main(String[] args) {
        String a = "shop:{order42}:status";
        String b = "shop:{order42}:total";
        String c = "shop:{order43}:status";

        System.out.println("slot A=" + slot(a));
        System.out.println("slot B=" + slot(b));
        System.out.println("slot C=" + slot(c));
        System.out.println(slot(a) == slot(b)); // true
    }
}
```

**Giới hạn helper:** đoạn code minh họa dùng Java `String` và UTF-8 cho tên key. Redis key thực chất là **dãy byte**, client có thể gửi tên key dạng binary; nếu ứng dụng sử dụng binary key, cần tính CRC16 trực tiếp trên đúng byte mà client gửi. Không thay hàm hash-slot đã được thư viện Redis bảo trì bằng code tự viết trong production nếu không có lý do rõ ràng.

## 17. Resharding và khả dụng của thao tác multi-key

Giả sử slot 5000 đang được di chuyển từ Primary A sang Primary B:

```text
Trước reshard:
  Primary A -> slot 5000 -> key1, key2

Đang reshard:
  Primary A -> slot 5000 -> key2
  Primary B -> slot 5000 -> key1

Sau reshard:
  Primary B -> slot 5000 -> key1, key2
```

**Slot của key1 và key2 không thay đổi**: cả hai vẫn thuộc slot 5000. Nhưng trong khoảng chuyển dữ liệu, một thao tác dùng cả hai key có thể chưa thực hiện được tại một node duy nhất và Redis trả `TRYAGAIN`.

### 17.1. Tác động tới ứng dụng

- Lệnh một key thường có thể được chuyển hướng với `MOVED` hoặc `ASK`.
- Lệnh nhiều key cùng slot có thể tạm báo `TRYAGAIN` trong giai đoạn di chuyển.
- Các client cần giới hạn retry, làm mới slot map và báo lỗi nếu retry không thành công.
- Tốc độ request/latency có thể biến động khi cluster thay đổi topology.

### 17.2. Không biến TRYAGAIN thành retry vô hạn

Nếu client liên tục nhận `TRYAGAIN`:

1. Kiểm tra cluster đang có thao tác reshard không.
2. Kiểm tra cluster-aware client có làm mới slot map và xử lý redirect đúng.
3. Áp dụng retry có backoff và giới hạn số lần.
4. Giám sát slot bị kẹt migration và trạng thái cluster.
5. Chỉ khi xác định an toàn mới retry thao tác **không idempotent**.

## 18. Hiệu năng, hot slot và cân bằng dữ liệu

Hash tag không miễn phí về kiến trúc. Bắt mọi key “liên quan” vào cùng slot có thể dễ viết transaction nhưng triệt tiêu khả năng phân tán.

### 18.1. Hot slot do tag quá rộng

```text
prod:shop:{all-orders}:order:1
prod:shop:{all-orders}:order:2
...
prod:shop:{all-orders}:order:1000000
```

Tất cả key dùng `all-orders` làm hash tag sẽ được phân vào **một slot**. Không thể tự trải một slot lên nhiều primary để tăng thông lượng từng key chỉ bằng việc thêm node.

### 18.2. Phân vùng theo entity hoặc bucket

Ví dụ:

```text
prod:shop:{order:42}:status
prod:shop:{order:42}:items
prod:shop:{order:43}:status
prod:shop:{order:43}:items

prod:shop:{queue:2026w48:part00}:pending
prod:shop:{queue:2026w48:part00}:processing
prod:shop:{queue:2026w48:part01}:pending
prod:shop:{queue:2026w48:part01}:processing
```

Ở ví dụ queue, mỗi partition có cặp pending/processing cùng slot để có thể thực hiện `LMOVE`; các partition khác nhau được phép phân tán.

Đổi lại, ứng dụng phải có chiến lược chọn partition, phục hồi và tổng hợp số liệu. Không có một đáp án duy nhất; ranh giới slot phải phục vụ **yêu cầu nguyên tử và tải thực tế**.

### 18.3. Pipeline không phải transaction

Pipeline gửi nhiều lệnh nhanh hơn bằng cách giảm số lần truyền mạng. Với cluster-aware pipeline, client có thể định tuyến lệnh độc lập tới nhiều node. Nhưng:

```text
SET keyA valueA
SET keyB valueB
```

gửi trong cùng pipeline **không** bảo đảm hai lệnh được thực thi đồng thời hoặc rollback cùng nhau. Lệnh A có thể thành công, lệnh B thất bại.

Vì thế, trong Java, **không dùng pipeline thay cho MULTI/EXEC** để khẳng định tính nguyên tử xuyên slot.

## 19. Thực hành Redis CLI: hash slot và multi-key

Các bài sau chỉ dùng key có prefix `demo:cluster:` và nên chạy trên **Redis Cluster thử nghiệm**. Với Redis standalone không bật cluster mode, `CLUSTER KEYSLOT` và các tình huống `CROSSSLOT` không có cùng môi trường kiểm chứng.

### Bài 1 — Kiểm tra 16.384 slot

```redis
CLUSTER KEYSLOT user:1
CLUSTER KEYSLOT user:2
```

**Kỳ vọng:** mỗi lệnh trả số từ 0 đến 16383. Với quy tắc hash Redis, hai key này có slot khác nhau. Hãy ghi lại hai số và giải thích tại sao không thể giả định prefix `user:` khiến chúng cùng slot.

### Bài 2 — Tạo cùng hash tag

```redis
CLUSTER KEYSLOT demo:cluster:{u42}:name
CLUSTER KEYSLOT demo:cluster:{u42}:city
CLUSTER KEYSLOT demo:cluster:{u42}:cart
```

**Kỳ vọng:** ba lệnh trả cùng slot vì hash tag giống nhau.

### Bài 3 — MSET và MGET hợp lệ

```redis
MSET demo:cluster:{u42}:name "An" demo:cluster:{u42}:city "Da Nang"
MGET demo:cluster:{u42}:name demo:cluster:{u42}:city
```

**Kỳ vọng:** `MSET` trả `OK`; `MGET` trả tên và thành phố theo thứ tự key yêu cầu.

### Bài 4 — MGET giữa hai slot

```redis
SET user:1 "one"
SET user:2 "two"
MGET user:1 user:2
```

**Kỳ vọng:** trong Redis Cluster OSS, `MGET` trên hai slot khác nhau trả `CROSSSLOT`, dù hai lệnh `SET` riêng lẻ có thể thành công nhờ routing đúng.

### Bài 5 — Một Hash với nhiều field

```redis
HSET demo:cluster:order42 status "CREATED" amountVnd "250000"
HMGET demo:cluster:order42 status amountVnd
```

**Kỳ vọng:** lệnh `HMGET` thành công vì chỉ truy cập một Redis key; nhiều field không phải nhiều key.

### Bài 6 — Transaction cùng slot

```redis
MULTI
SET demo:cluster:{order42}:status "PAID"
INCRBY demo:cluster:{order42}:payments 1
EXEC
```

**Kỳ vọng:** hai lệnh được queue rồi thực thi liên tiếp. Chạy lại có thể khiến `payments` tăng thêm 1; transaction **không tự idempotent**.

### Bài 7 — WATCH theo một nhóm key

```redis
SET demo:cluster:{sku42}:available 5
SET demo:cluster:{sku42}:reserved 0
WATCH demo:cluster:{sku42}:available demo:cluster:{sku42}:reserved
GET demo:cluster:{sku42}:available
MULTI
DECRBY demo:cluster:{sku42}:available 2
INCRBY demo:cluster:{sku42}:reserved 2
EXEC
```

**Kỳ vọng:** nếu không có client khác sửa key, transaction có thể thành công. Để quan sát abort, dùng một terminal khác sửa `available` sau `WATCH` nhưng trước `EXEC`; khi đó `EXEC` trả nil/null và các lệnh queue không được thực thi.

### Bài 8 — RENAME trong cùng slot

```redis
SET demo:cluster:{order42}:draft "CREATED"
RENAME demo:cluster:{order42}:draft demo:cluster:{order42}:status
GET demo:cluster:{order42}:status
```

**Kỳ vọng:** RENAME thành công. So sánh với RENAME giữa `{order42}` và `{order43}` sau khi xác minh khác slot; không làm thay đổi dữ liệu production.

### Bài 9 — Lua cùng slot

```redis
SET demo:cluster:{sku42}:available 5
SET demo:cluster:{sku42}:reserved 0
EVAL "local n=tonumber(ARGV[1]); local a=tonumber(redis.call('GET',KEYS[1])); if a<n then return 0 end; redis.call('DECRBY',KEYS[1],n); redis.call('INCRBY',KEYS[2],n); return 1" 2 demo:cluster:{sku42}:available demo:cluster:{sku42}:reserved 2
MGET demo:cluster:{sku42}:available demo:cluster:{sku42}:reserved
```

**Kỳ vọng:** script trả `1` nếu dữ liệu thử hợp lệ; hai giá trị sau đó lần lượt là `3` và `2`. Script minh họa được chạy **sau khi chuẩn bị dữ liệu đúng kiểu** và chỉ trên key demo.

### Bài 10 — Nguyên tử khác batch

Giả sử hai key `user:1` và `user:2` khác slot. Hãy chạy hai lệnh `SET` riêng và giải thích:

- Vì sao chúng có thể thành công dù `MSET` giữa hai key bị từ chối?
- Nếu ứng dụng chết sau lệnh đầu, trạng thái nào có thể quan sát được?
- Vì sao pipeline không giải quyết được việc rollback giữa hai slot?

### Bài 11 — Cặp List của một queue

```redis
DEL demo:cluster:{queue42}:waiting demo:cluster:{queue42}:processing
LPUSH demo:cluster:{queue42}:waiting jobA jobB
LMOVE demo:cluster:{queue42}:waiting demo:cluster:{queue42}:processing RIGHT LEFT
LRANGE demo:cluster:{queue42}:processing 0 -1
```

**Kỳ vọng:** `LMOVE` chuyển một phần tử từ List nguồn sang List đích trong cùng slot, tránh cần hai lệnh `RPOP` rồi `LPUSH` riêng lẻ.

## 20. Tình huống thiết kế: đặt hàng, tồn kho và ví tiền

Một đơn hàng có thể tác động tới:

```text
order:{order42}:status
stock:{sku42}:available
wallet:{user42}:balance
```

Ba nhóm dữ liệu có **rộng khác nhau**: một order, một SKU và một user. Không có cách dùng hash tag “thần kỳ” vừa phân tán tốt hàng triệu order, SKU, user, vừa đảm bảo mọi tổ hợp ba key đều cùng slot cho mọi đơn hàng.

### 20.1. Lựa chọn A — Đưa tất cả vào cùng tag của một đơn hàng

Ưu điểm: một vài trạng thái riêng của đơn hàng có thể cập nhật cùng slot. Nhược điểm: tồn kho SKU và ví user lại được dùng chung bởi **nhiều đơn hàng**. Không thể tạo nhiều bản sao dữ liệu nguồn tại các tag order rồi kỳ vọng số dư tổng thể tự nhất quán.

### 20.2. Lựa chọn B — Dùng ranh giới giao dịch của từng domain

- Inventory service sở hữu số lượng SKU và điều chỉnh nguyên tử **trong slot của SKU**.
- Wallet/payment service sở hữu số dư/tài khoản và giao dịch nguyên tử **trong slot của user**.
- Order service quản lý trạng thái đơn hàng **trong slot của order**.
- Một orchestrator phối hợp theo Saga/outbox, retry idempotent, bù trừ và trạng thái trung gian.

Như vậy không ép một Redis Cluster thành database giao dịch phân tán không được thiết kế cho nhiệm vụ đó.

### 20.3. Trường hợp yêu cầu giao dịch thật sự xuyên thực thể

Nếu nghiệp vụ cần **tính nguyên tử mạnh xuyên nhiều account hoặc dữ liệu tài chính**, hãy xem xét hệ quản trị dữ liệu có transaction được bảo đảm phù hợp hoặc đổi mô hình partition. Redis Cluster có thể vẫn là cache, index, queue hay bộ đếm cục bộ, nhưng không tự giải quyết giao dịch phân tán xuyên slot.

## 21. Bảng lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Cùng prefix nghĩa là cùng slot | `CROSSSLOT` bất ngờ | Dùng `CLUSTER KEYSLOT` hoặc hash tag |
| Cùng node nghĩa là multi-key được | Vẫn có thể `CROSSSLOT` | Điều kiện là **cùng slot** |
| Cho mọi key tenant vào một tag | Hot slot, phân phối dữ liệu lệch | Chọn tag theo đơn vị giao dịch nhỏ |
| Dùng `MGET` trên nhiều slot và nghĩ client sẽ tự làm | Lỗi hoặc kết quả không nguyên tử nếu client tự split | Phân biệt server command với client scatter/gather |
| Dùng `HMGET` như thể nhiều key | Phán đoán sai giới hạn | `HMGET` là nhiều field của **một key** |
| Dùng `MULTI/EXEC` trên slot khác nhau | Transaction bị từ chối | Thiết kế chung slot hoặc phân tán nghiệp vụ có bù |
| Tưởng `EXEC` rollback khi command lỗi runtime | Dữ liệu có thể cập nhật một phần | Validate trước và thiết kế khôi phục |
| Dùng `WATCH` rồi không kiểm tra điều kiện nghiệp vụ | Vẫn trừ kho âm nếu code sai | Đọc/validate, kiểm tra nil EXEC, retry có giới hạn |
| Lua tự sinh tên key từ `ARGV` | Vi phạm key access của Cluster | Truyền key qua `KEYS[]`, cùng slot |
| Coi script là giao dịch xuyên DB ngoài Redis | Side effect không rollback cùng Redis | Saga/outbox hoặc transaction chuyên dụng |
| Tưởng `MOVED` là `CROSSSLOT` | Retry/thiết kế sai | MOVED là định tuyến; CROSSSLOT là ranh giới command |
| Tưởng hash tag bảo đảm không có TRYAGAIN | Lỗi khi resharding | Có retry phù hợp và quan sát migration |
| Retry `INCRBY` vô điều kiện khi timeout | Có thể cộng trùng | Idempotency, request ID và kiểm tra trạng thái |
| Coi pipeline là transaction | Lệnh khác slot có thể thành công/thất bại độc lập | Dùng transaction cùng slot hoặc orchestration |
| Coi hash tag chung đồng nghĩa TTL chung | Key hết hạn khác thời điểm | Quản lý TTL từng key |
| Dùng tên key có ngoặc tùy ý | Quy tắc chọn tag khác mong đợi | Chuẩn hóa builder và integration test slot |

## 22. Câu hỏi tự đánh giá

1. Redis Cluster có bao nhiêu hash slot và dùng thuật toán nào để tính slot?
2. Hai key cùng primary nhưng khác slot có thể cùng nằm trong `MGET` trên Redis Cluster OSS không?
3. Vì sao `user:42:name` và `user:42:cart` không chắc cùng slot, còn `user:{42}:name` và `user:{42}:cart` thì có?
4. Với tên key `foo{}{bar}`, Redis hash `bar` hay toàn bộ tên key?
5. `HMGET key f1 f2` có phải một lệnh nhiều Redis key không?
6. `CROSSSLOT`, `MOVED`, `ASK` và `TRYAGAIN` khác nhau như thế nào?
7. Vì sao `MULTI/EXEC` không tạo transaction nguyên tử xuyên các slot?
8. Tại sao Redis transaction có thể có trạng thái cập nhật một phần khi command lỗi runtime?
9. `WATCH` giúp giải quyết race condition nào và không tự kiểm tra điều kiện nghiệp vụ gì?
10. Trong Redis Cluster, tại sao tên key của script phải được cung cấp qua `KEYS[]`?
11. Vì sao hai key cùng slot vẫn có thể tạm báo `TRYAGAIN` khi reshard?
12. Vì sao gom mọi key của một tenant vào tag `{tenant}` có thể làm mất lợi ích phân tán?
13. Một cluster-aware pipeline gửi lệnh qua hai node có bảo đảm snapshot/rollback không?
14. Nếu `INCRBY` timeout sau khi Redis đã thực thi, điều gì xảy ra nếu client retry trực tiếp?
15. Khi nào bạn nên dùng Saga/outbox thay vì cố áp một transaction Redis?

## 23. Checklist khi triển khai Redis Cluster

1. **Xác định deployment:** đang dùng Redis Cluster OSS chuẩn hay sản phẩm có ngoại lệ multi-key đặc biệt?
2. **Thiết kế ranh giới dữ liệu:** xác định nhóm key cần nguyên tử, không gom bừa cả tenant/cả hệ thống.
3. **Dùng hash tag có chủ đích:** template đơn giản, tag không rỗng, kiểm soát ký tự ngoặc.
4. **Xác minh slot:** unit/integration test với `CLUSTER KEYSLOT` hoặc hàm hash-slot của client.
5. **Kiểm tra mọi key trong multi-key command:** nguồn, đích, key phụ, output của phép STORE, Stream key.
6. **Kiểm tra WATCH/MULTI/EXEC:** cùng slot, cùng context connection, xử lý abort và lỗi runtime.
7. **Kiểm tra script/functions:** khai báo key rõ, không sinh key từ ARGV hoặc dữ liệu ngoài.
8. **Không nhầm cùng node với cùng slot:** ràng buộc được quyết định bởi số slot.
9. **Dùng cluster-aware client:** xử lý `MOVED`, `ASK`, slot map và resharding.
10. **Phân loại retry:** `CROSSSLOT` là lỗi thiết kế, `TRYAGAIN` có thể tạm thời, timeout đòi idempotency.
11. **Không dùng pipeline như transaction:** batch qua node khác nhau không có bảo đảm rollback.
12. **Theo dõi hot slot:** key có tag quá rộng, hot shard, độ trễ và lệch memory.
13. **Quản lý TTL/persistence:** tag không chia sẻ TTL; replica/failover không thay thế giao dịch phân tán.
14. **Xây dựng kiểm thử nhiều client:** WATCH conflict, mất kết nối, lỗi giữa các bước, reshard thử nghiệm.
15. **Chuẩn bị kế hoạch dữ liệu xuyên slot:** nguồn sự thật, idempotency, bù trừ và observability nghiệp vụ.

## 24. Tài liệu tham khảo

- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): 16.384 slot, CRC16 XMODEM, hash tag, MOVED và resharding.
- Redis — [Scale with Redis Cluster](https://redis.io/docs/latest/management/scaling/): mô hình Cluster và giới hạn thao tác nhiều key.
- Redis — [CROSSSLOT error](https://redis.io/docs/latest/develop/reference/errors/common/crossslot/): nguyên nhân và hướng xử lý cùng slot.
- Redis — [CLUSTER KEYSLOT](https://redis.io/docs/latest/commands/cluster-keyslot/): kiểm tra slot thực tế của key.
- Redis — [Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/): MULTI, EXEC, WATCH, không tự rollback khi lỗi runtime.
- Redis — [Scripting with Lua](https://redis.io/docs/latest/develop/interact/programmability/eval-intro/): truyền tên key qua KEYS và giới hạn script.
- Redis — [Jedis: Connect to the server](https://redis.io/docs/latest/develop/clients/jedis/connect/): RedisClusterClient và cách định tuyến trong Java.
- Redis — [MOVED](https://redis.io/docs/latest/develop/reference/errors/common/moved/), [ASK](https://redis.io/docs/latest/develop/reference/errors/common/ask/), [TRYAGAIN](https://redis.io/docs/latest/develop/reference/errors/common/tryagain/): phân biệt các lỗi Cluster.

**Kết luận:** Giới hạn nhiều khóa trong Redis Cluster được quyết định bởi **hash slot**, không chỉ bởi địa chỉ node hoặc tên prefix. Hash tag cho phép nhóm những key cần thao tác chung, nhưng phải đặt theo **ranh giới giao dịch vừa đủ nhỏ** để tránh hot slot. `MULTI/EXEC`, `WATCH` và Lua chỉ mang lại tính nguyên tử trong phạm vi key/slot được Cluster hỗ trợ; khi yêu cầu xuyên nhiều slot hoặc nhiều hệ thống, cần kiến trúc orchestration, idempotency và chính sách bù trừ thích hợp. Hiểu và kiểm thử các nguyên tắc này giúp ứng dụng Java khai thác Redis Cluster mà không vô tình đánh đổi tính đúng đắn của dữ liệu.
