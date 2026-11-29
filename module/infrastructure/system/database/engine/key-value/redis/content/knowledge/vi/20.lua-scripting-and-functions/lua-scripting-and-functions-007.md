# Nạp, gọi và quản lý thư viện bằng Redis Functions

## 1. Vì sao cần Redis Functions thay vì ghép nhiều lệnh từ Java?

Redis hỗ trợ nhiều thao tác nguyên tử như `INCR`, `HINCRBY`, `SET ... NX`, `ZINCRBY`. Tuy nhiên, một quy trình nghiệp vụ gồm nhiều bước có thể phát sinh race condition nếu ứng dụng đọc rồi quyết định ở client:

```text
Java A                           Redis                       Java B
  | GET stock:42 -> "1"            |                           |
  |                                |            GET -> "1" <----|
  | Điều kiện còn hàng: đúng       |                           |
  |                                |       Điều kiện: đúng      |
  | SET stock:42 0 --------------->|                           |
  |                                |<------------- SET ... 0   |
  | Cả A và B đều báo thành công   |                           |
```

Từng lệnh `GET` hoặc `SET` là nguyên tử, nhưng **toàn bộ bước kiểm tra rồi ghi** không nguyên tử. Một cách giải quyết là chuyển phần logic ngắn, xác định rõ đầu vào và thao tác trên Redis về phía server. Redis Functions cho phép **đăng ký hàm vào một thư viện**, nạp thư viện lên Redis, gọi hàm bằng `FCALL` hoặc `FCALL_RO` và quản lý vòng đời mã.

Redis Functions có từ **Redis 7.0**. Chúng khác việc lưu một đoạn Lua tùy ý trong Java: mã được **đăng ký với tên hàm**, tổ chức theo thư viện và là một phần của trạng thái Redis được quản lý qua các lệnh `FUNCTION.*`. Các hàm vẫn cần thiết kế đúng về hiệu năng, tính nguyên tử, quyền truy cập và tương thích phiên bản.

**Sau bài này, người học có thể:**

1. Viết một thư viện `#!lua name=...` và đăng ký nhiều hàm bằng `redis.register_function`.
2. Nạp thư viện với `FUNCTION LOAD`, gọi hàm với `FCALL`/`FCALL_RO`.
3. Xem và quản lý thư viện qua `FUNCTION LIST`, `FUNCTION STATS`, `FUNCTION DELETE`, `FUNCTION DUMP`, `FUNCTION RESTORE`.
4. Hiểu `KEYS`, `ARGV`, `numkeys`, cờ `no-writes`, Redis Cluster và ACL.
5. Triển khai versioning, thay thế, backup, kiểm thử và rollback thư viện an toàn.
6. Tích hợp Java client mà không tạo xung đột với logic ghi dữ liệu đang chạy.

## 2. Ba lớp cần phân biệt: thư viện, hàm và lời gọi

```text
Tệp mã Lua (library source)
  #!lua name=inventory_v1
  redis.register_function('reserve_stock_v1', callback)
  redis.register_function({function_name='read_stock_v1', ...})
           |
           | FUNCTION LOAD <library-source>
           v
Redis Function library: inventory_v1
           |
           +-- Function: reserve_stock_v1
           |      Gọi: FCALL reserve_stock_v1 1 stock:key 2
           |
           +-- Function: read_stock_v1 [no-writes]
                  Gọi: FCALL_RO read_stock_v1 1 stock:key
```

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Engine** | Môi trường chạy mã thư viện. Redis 7+ hỗ trợ engine Lua cho Functions. | `lua` |
| **Library** | Đơn vị chứa nguồn mã và các hàm được đăng ký. | `inventory_v1` |
| **Function** | Tên toàn cục của callback có thể gọi từ client. | `reserve_stock_v1` |
| **KEYS** | Danh sách những key được caller khai báo cho lời gọi. | `stock:42` |
| **ARGV** | Các giá trị tham số không phải key. | `2` (số lượng) |
| **FCALL** | Gọi Function có thể thực hiện ghi. | `FCALL reserve_stock_v1 1 stock:42 2` |
| **FCALL_RO** | Gọi Function được khai báo chỉ đọc, theo ràng buộc lệnh. | `FCALL_RO read_stock_v1 1 stock:42` |

Tên **hàm** được đăng ký không chỉ có phạm vi trong thư viện: cần tránh trùng tên với các hàm của thư viện khác. Khi tổ chức nhiều đội hoặc nhiều bản triển khai, đặt tên đủ cụ thể, chẳng hạn `inventory_reserve_v1` hoặc `orders_get_status_v2`, để tránh xung đột và dễ nhận diện.

**Đơn vị nạp/quản lý là library; đơn vị gọi là function.** `FCALL` nhận tên hàm, **không** nhận cặp `library.function` theo cách chấm như nhiều ngôn ngữ hướng đối tượng.

## 3. Điều kiện tiên quyết: phiên bản và quyền

Không phải mọi Redis server đều hỗ trợ Redis Functions. Kiểm tra trước trên môi trường thử nghiệm:

```redis
INFO server
COMMAND INFO FUNCTION FCALL FCALL_RO
COMMAND INFO FUNCTION LOAD
```

Nếu server trả lệnh không tồn tại, cần xác nhận phiên bản/distribution và quyền truy cập của endpoint. Redis Functions được giới thiệu từ Redis 7; phiên bản rất cũ chỉ hỗ trợ cơ chế Lua `EVAL`/`EVALSHA`. Không coi việc Java client kết nối thành công hoặc `EVAL` chạy được là bằng chứng Functions đã sẵn sàng.

Các tác vụ quản trị thư viện có thể yêu cầu quyền ACL riêng và không nên được cấp cho tài khoản web request thông thường. Phân tách tài khoản:

- **Deployment/provisioning identity:** có quyền nạp, xem và thay thế thư viện theo quy trình được phê duyệt.
- **Application identity:** chỉ cần gọi các function được phép và truy cập những key được ủy quyền.
- **Operations identity:** dùng để quan sát, backup và thực hiện thao tác cứu hộ có kiểm soát.

Khả năng và quy tắc ACL cụ thể cần kiểm tra trên deployment thực tế. **Một function chạy phía server không có nghĩa logic của nó được phép bỏ qua phân quyền tenant hoặc giới hạn key của ứng dụng.** Kiểm tra authorization trước khi tạo key và gọi hàm.

## 4. Viết thư viện Lua đầu tiên

Tạo nội dung thư viện `inventory_v1.lua` dưới dạng sau (đây là **mẫu mã trong tài liệu**, không cần tạo tệp ngoài phạm vi bài học để hiểu ví dụ):

```lua
#!lua name=inventory_v1

-- Một callback đọc tồn kho.
-- keys[1] = key chứa số lượng
redis.register_function{
    function_name = 'inventory_read_v1',
    callback = function(keys, args)
        local value = redis.call('GET', keys[1])
        return value or '0'
    end,
    flags = { 'no-writes' },
    description = 'Read a stock counter without modifying Redis'
}

-- Một callback đặt trước hàng bằng thao tác kiểm tra và giảm.
-- keys[1] = key chứa số lượng
-- args[1] = số lượng muốn đặt trước (nguyên dương)
redis.register_function('inventory_reserve_v1', function(keys, args)
    if #keys ~= 1 or #args ~= 1 then
        return redis.error_reply('ERR expected one key and one amount')
    end

    local amount = tonumber(args[1])
    if not amount or amount <= 0 or amount % 1 ~= 0 then
        return redis.error_reply('ERR amount must be a positive integer')
    end

    local currentText = redis.call('GET', keys[1])
    local current = tonumber(currentText or '0')
    if not current or current < 0 or current % 1 ~= 0 then
        return redis.error_reply('ERR stock is not a non-negative integer')
    end

    if current < amount then
        return 0  -- Không đủ hàng, không thực hiện cập nhật.
    end

    return redis.call('DECRBY', keys[1], amount)
end)
```

**Ý nghĩa của ví dụ:**

- Dòng đầu phải là **shebang engine** với tên thư viện: `#!lua name=inventory_v1`. Đây là metadata để `FUNCTION LOAD` nhận diện engine và library, không phải một lệnh Lua thông thường.
- `redis.register_function` đăng ký callback với tên có thể gọi từ client.
- `keys[1]` trong Lua là key thứ nhất được caller khai báo. Lua đánh chỉ số mảng từ **1**, còn cú pháp `FCALL` đếm số key qua `numkeys`.
- `args[1]` là tham số số lượng, được truyền từ Redis dưới dạng chuỗi; cần kiểm tra rồi chuyển kiểu.
- `redis.call` gửi lệnh Redis từ function. Lỗi của `redis.call` được ném ra; không tự động rollback những lệnh Redis đã thực hiện trước đó trong cùng function.
- `inventory_read_v1` được khai báo `no-writes`, còn `inventory_reserve_v1` có khả năng ghi.
- `DECRBY` chỉ được gọi **sau khi** kiểm tra đủ hàng, nên hai request cạnh tranh không thể cùng giảm dựa vào cùng một giá trị cũ theo cách GET/SET từ Java.

Ví dụ chỉ minh họa counter tồn kho trên **một Redis key**. Nó **không** tạo giao dịch với SQL, không phát sự kiện đơn hàng, không bảo đảm đặt hàng exactly-once và không tự chống retry trùng một request. Tên function có hậu tố `v1` để minh họa chiến lược versioning, không bắt buộc theo Redis.

## 5. FUNCTION LOAD: nạp mã thành thư viện

Cú pháp:

```redis
FUNCTION LOAD [REPLACE] function-code
```

Giá trị `function-code` là **toàn bộ nguồn thư viện**, bao gồm dòng `#!lua name=...`, các callback và lời đăng ký. Redis parse/biên dịch và nạp thư viện; nếu thành công, thường trả tên library.

Ở môi trường dùng shell POSIX và có sẵn tệp nguồn:

```bash
redis-cli -x FUNCTION LOAD < inventory_v1.lua
```

Tùy chọn `-x` của `redis-cli` đọc nội dung standard input và truyền nó làm tham số cuối của lệnh. Ví dụ này dùng chuyển hướng đầu vào kiểu POSIX; với PowerShell hoặc Java, hãy sử dụng cách truyền **nguyên nội dung UTF-8** theo API/CLI đang có. Không đưa đường dẫn `inventory_v1.lua` làm tham số của `FUNCTION LOAD`, vì Redis **không tự đọc tệp trên máy client**.

Nếu không muốn tạo tệp vật lý, application/deployment tool có thể gửi một String UTF-8 chứa toàn bộ nguồn:

```text
FUNCTION LOAD "<source with first line #!lua name=inventory_v1>"
```

Dòng trên là mô tả giao thức; placeholder không chạy trực tiếp. Trong Redis CLI, khác biệt escape dấu nháy/xuống dòng giữa hệ điều hành có thể làm mã bị sai. Truyền nguyên nội dung qua API client hoặc stdin là lựa chọn an toàn hơn cho thư viện nhiều dòng.

### Điều gì xảy ra khi nạp?

1. Redis nhận mã và dòng khai báo engine/library.
2. Nguồn được biên dịch và các callback được đăng ký bằng `redis.register_function`.
3. Tên thư viện và tên function phải không xung đột với trạng thái đã có, trừ trường hợp thay thế có kiểm soát được phép.
4. Sau khi nạp thành công, caller có thể dùng `FCALL`/ `FCALL_RO` theo tên function.

**Nạp không phải gọi.** `FUNCTION LOAD` không tự thực thi một request `inventory_reserve_v1` để giảm tồn kho; callback chỉ được thực hiện khi có lời gọi. Tuy nhiên, code library vẫn được server xử lý lúc nạp, nên chỉ triển khai **mã tin cậy**, đã được review và kiểm thử.

## 6. FCALL: truyền KEYS và ARGV theo hợp đồng

Cú pháp:

```redis
FCALL function numkeys [key ...] [arg ...]
```

`numkeys` xác định bao nhiêu tham số ngay sau nó thuộc danh sách **key**. Những tham số còn lại thuộc **ARGV**, không phải key.

Ví dụ chuẩn bị trên Redis thử nghiệm, sau khi library đã được nạp:

```redis
SET lab:inventory:42 8
FCALL inventory_reserve_v1 1 lab:inventory:42 3
GET lab:inventory:42
FCALL inventory_reserve_v1 1 lab:inventory:42 6
GET lab:inventory:42
```

Kết quả dự kiến:

| Lệnh | Kết quả | Giải thích |
| --- | --- | --- |
| `SET ... 8` | `OK` | Bắt đầu còn 8 sản phẩm. |
| `FCALL ... 3` | `5` | Đủ hàng, giảm 3 và trả số còn lại. |
| `GET ...` | `"5"` | Giá trị Redis đang giữ. |
| `FCALL ... 6` | `0` | Không đủ hàng, callback trả 0 và không giảm. |
| `GET ...` | `"5"` | Không đổi sau lần bị từ chối. |

### Phải công bố key, không giấu key trong ARGV

```redis
FCALL inventory_reserve_v1 1 lab:inventory:42 3
```

`keys[1]` nhận `lab:inventory:42`; `args[1]` nhận `3`.

Không thiết kế function nhận tên key trong `args[1]` rồi tự dùng `redis.call('GET', args[1])` để tránh khai báo `numkeys`. Redis cần danh sách key **được khai báo rõ** nhằm kiểm tra định tuyến, ACL và xử lý Redis Cluster. Những function có nhiều key phải tính cả điều kiện cùng hash slot khi cần.

### Dữ liệu đầu vào phải được kiểm tra

Tham số từ client có thể là:

```text
"-1"     -> giảm số âm, nếu không chặn có thể tăng hàng
"0"      -> không có ý nghĩa giữ chỗ
"abc"    -> không chuyển thành số
"3.5"    -> giá trị không nguyên
"999999999999999999999" -> có nguy cơ vượt miền số
```

Trước khi phát triển production, bổ sung kiểm tra **giới hạn trên**, miền số an toàn, overflow và định dạng số nguyên dạng chuỗi. Lua dùng number với giới hạn biểu diễn nhất định; `tonumber` không đủ để xác thực mọi ID/giá trị nguyên lớn. Với các giá trị tài chính hoặc quota cực lớn, tránh dùng phép toán số thực Lua khi yêu cầu độ chính xác nguyên tuyệt đối.

## 7. FCALL_RO và cờ no-writes

Đối với logic chỉ đọc, Redis Functions cho phép khai báo hàm bằng cờ:

```lua
redis.register_function{
    function_name = 'inventory_read_v1',
    callback = function(keys, args)
        return redis.call('GET', keys[1]) or '0'
    end,
    flags = { 'no-writes' }
}
```

Sau khi đã nạp library chứa hàm đó:

```redis
FCALL_RO inventory_read_v1 1 lab:inventory:42
```

`FCALL_RO` chỉ được dùng với function **được khai báo không ghi**, theo quy tắc thực thi của Redis; nó không phải tên gọi khác của `FCALL` dành cho bất kỳ function nào. Cờ `no-writes` giúp Redis kiểm soát các thao tác ghi bị cấm và hỗ trợ các tình huống đọc trên replica/đường kết nối read-only phù hợp.

**Không được**:

- Gọi `inventory_reserve_v1` qua `FCALL_RO`: function này có thao tác `DECRBY`.
- Khai báo `no-writes` nhưng cố ghi bằng `redis.call('SET', ...)` rồi kỳ vọng ghi thành công.
- Xem một function không ghi là hoàn toàn “miễn phí”: nó vẫn dùng CPU Redis và có thể đọc lượng dữ liệu lớn, làm tăng latency.

Một function đọc có thể gọi qua `FCALL` trên primary nếu quyền cho phép, nhưng khi muốn bảo đảm đường thực thi chỉ đọc và tương thích replica, dùng `FCALL_RO` cho đúng hợp đồng.

## 8. FUNCTION LIST: xem thư viện và mã đã nạp

Cú pháp thông dụng:

```redis
FUNCTION LIST
FUNCTION LIST WITHCODE
FUNCTION LIST LIBRARYNAME inventory_v1
FUNCTION LIST LIBRARYNAME inventory_v1 WITHCODE
```

`FUNCTION LIST` cung cấp thông tin về các library/function đã nạp; `WITHCODE` yêu cầu trả thêm nguồn mã thư viện. Tùy phiên bản Redis, cú pháp và cấu trúc phản hồi có thể thay đổi chi tiết; cần parse theo API client và phiên bản thực tế.

**Tại sao cần lệnh này?**

1. Xác nhận deployment thực sự chứa đúng library.
2. Xác định tên các function có thể gọi; tránh lỗi “function not found”.
3. Phục vụ đối chiếu source/version sau rollout.
4. Phát hiện thư viện hoặc function không còn được sử dụng.

### Không dùng tên thư viện như một bản kiểm kê đủ tin cậy

`inventory_v1` chỉ là tên. Người triển khai có thể nạp lại mã **khác** dưới cùng tên qua `REPLACE`. Để quản lý phiên bản nghiêm túc, giữ source, commit hash, release ID hoặc checksum trong hệ thống triển khai; có thể so sánh source lấy qua `FUNCTION LIST WITHCODE` với bản đã phê duyệt.

Không nhúng password, access token hoặc dữ liệu bí mật vào Lua source: quyền xem mã từ `WITHCODE`, backup và logging có thể làm lộ chúng. Những cấu hình nhạy cảm phải được quản lý theo cơ chế bảo mật phù hợp, không hardcode vào function.

## 9. FUNCTION STATS: nhận biết engine và function đang chạy

```redis
FUNCTION STATS
```

Đây là lệnh quan sát trạng thái hệ thống Functions, chẳng hạn engine đang có, số lượng library/function và thông tin function đang chạy (nếu có), theo cấu trúc trả về của Redis. Không nên giả định mọi deployment trả một JSON object giống nhau; `redis-cli` và Java client có thể hiển thị reply dưới các dạng cấu trúc khác.

Đối với ứng dụng có latency yêu cầu thấp, kết hợp số liệu Functions với:

```redis
INFO commandstats
INFO memory
SLOWLOG GET 10
```

`SLOWLOG` hữu ích khi function hoặc lệnh server chạy chậm, nhưng không thay thế tracing đầu cuối từ Java, số lần gọi `FCALL`, p95/p99 và tần suất lỗi/timeout. Phân quyền truy vấn giám sát nên giới hạn phù hợp.

**Điểm cốt lõi:** một function chứa vòng lặp lớn, duyệt nhiều key hoặc thao tác dữ liệu quá nặng có thể chặn Redis trong lúc thực thi. Không dùng Redis Functions như môi trường chạy batch CPU nặng hoặc gọi API mạng tùy ý.

## 10. FUNCTION LOAD REPLACE: thay thế thư viện và rủi ro tương thích

Khi thư viện đã tồn tại, `FUNCTION LOAD` với cùng tên library thường báo lỗi. Redis cung cấp:

```redis
FUNCTION LOAD REPLACE function-code
```

`REPLACE` thay thế thư viện có cùng tên theo cơ chế hỗ trợ của Redis. Điều này hữu ích để cập nhật logic, nhưng **không tự bảo đảm backward compatibility** cho những Java instance vẫn gọi tên function cũ.

### Điều có thể sai khi thay nóng

```text
Java instance v1     FCALL inventory_reserve_v1
                         |
                         v
Redis library inventory_v1 được REPLACE
                         |
                         +-- callback cũ bị đổi ngữ nghĩa
                         +-- callback cũ bị xóa
                         +-- callback mới đòi thêm ARGV

Java v1 vẫn đang chạy -> lỗi hoặc diễn giải reply sai
```

Một thay đổi từ “trả số tồn kho mới” sang “trả mã trạng thái 0/1/2” dưới cùng tên `inventory_reserve_v1` có thể gây lỗi logic nghiêm trọng ở client cũ, ngay cả khi Redis nạp mã thành công.

### Chiến lược an toàn hơn

- **Giữ nguyên hợp đồng** của function đang được các client cũ sử dụng.
- Khi thay đổi không tương thích, tạo **library/function mới**, chẳng hạn `inventory_v2`, `inventory_reserve_v2`.
- Đảm bảo function names giữa các library **không trùng**.
- Triển khai library mới trước, kiểm tra `FUNCTION LIST` và smoke test, sau đó chuyển Java traffic theo tỷ lệ.
- Giữ v1 trong thời gian rollback; chỉ `FUNCTION DELETE inventory_v1` khi không còn consumer.

Không dùng `REPLACE` như một cách mặc định cho mọi lần release. Nếu library có nhiều hàm, thay thế library tác động đến **toàn bộ các hàm thuộc library**, không chỉ một callback.

## 11. FUNCTION DELETE và FUNCTION FLUSH: giới hạn phạm vi thao tác

Để gỡ **một thư viện**:

```redis
FUNCTION DELETE inventory_v1
```

Lệnh này xóa library và các function do library đó đăng ký. Sau khi xóa, mọi caller còn gọi `inventory_reserve_v1` hay `inventory_read_v1` sẽ nhận lỗi không tìm thấy function.

Để xóa **tất cả thư viện Functions**:

```redis
FUNCTION FLUSH
```

`FUNCTION FLUSH` là thao tác phá hủy trên phạm vi **toàn bộ Functions đang được nạp trên Redis server**, không phải “xóa cache của một function”. Một số phiên bản hỗ trợ các tùy chọn `ASYNC`/`SYNC`. Không chạy nó trên shared Redis production chỉ để cập nhật một library hoặc giải quyết lỗi thông thường.

**Quy trình trước khi xóa:**

1. Kiểm kê client/worker/job còn tham chiếu đến function.
2. Xác nhận rollout phiên bản mới và khả năng rollback.
3. Có bản backup source và kế hoạch khôi phục.
4. Đảm bảo không còn lời gọi đang chạy hoặc sẽ gọi tên function cũ theo lịch.
5. Chỉ dùng `FUNCTION DELETE` cho đúng library đã được phép gỡ.

Trong bài thực hành, hãy sử dụng tên thư viện `lab_...` riêng trên Redis thử nghiệm; không xóa những library thuộc ứng dụng hoặc worker khác.

## 12. FUNCTION DUMP và FUNCTION RESTORE: backup và di chuyển thư viện

Redis cung cấp cơ chế xuất/nhập trạng thái Functions:

```redis
FUNCTION DUMP
FUNCTION RESTORE serialized-value [FLUSH | APPEND | REPLACE]
```

`FUNCTION DUMP` trả một **payload nhị phân** mô tả các library Functions được nạp, không phải văn bản Lua thuần hay riêng một function. Dùng client **binary-safe** để lưu payload, không dùng cách copy/paste text đã bị chuyển mã.

`FUNCTION RESTORE` nhận lại blob đó và có những chính sách xử lý library đã tồn tại:

| Chế độ restore | Ý nghĩa vận hành |
| --- | --- |
| `APPEND` | Thêm library từ payload; xung đột tên với library đang có có thể làm restore thất bại. |
| `REPLACE` | Cho phép thay thế các library trùng tên theo ngữ nghĩa lệnh. |
| `FLUSH` | Dọn các library hiện tại trước khi khôi phục từ payload. **Rất rủi ro trên server dùng chung.** |

Các lựa chọn/default và tính tương thích payload cần được kiểm tra theo phiên bản Redis. Chỉ dùng `FLUSH` khi chủ đích khôi phục toàn bộ trạng thái Functions, đã chấp nhận xóa các library không thuộc payload.

### DUMP không phải một bản backup ứng dụng hoàn chỉnh

- Nó không thay thế RDB/AOF backup của **dữ liệu Redis**.
- Nếu function tham chiếu key như `stock:42`, backup thư viện **không chứa** giá trị tồn kho.
- Backup chỉ hữu ích khi có cả nguồn library trong quản lý phiên bản, metadata release, checksum và quy trình khôi phục đã kiểm thử.
- Restore trên môi trường có khác biệt engine/version/quyền có thể thất bại; phải thử restore ở môi trường tương thích trước.

**Không** dùng đầu ra `FUNCTION DUMP` như một chuỗi UTF-8 rồi ghi qua serializer JSON mà không encode bytes phù hợp (ví dụ Base64 khi thật sự cần lưu trong JSON). Có thể dùng kết nối trả `byte[]`, lưu file nhị phân, xác minh checksum và khôi phục trên môi trường thử nghiệm.

## 13. Functions so với EVAL và EVALSHA

Redis hỗ trợ Lua script qua `EVAL`/`EVALSHA` từ trước Redis Functions. Hai mô hình cùng có khả năng chạy logic server-side, nhưng khác nhau về vòng đời:

| Tiêu chí | EVAL / EVALSHA | Redis Functions |
| --- | --- | --- |
| Đơn vị triển khai | Lua script được gửi hoặc tham chiếu qua SHA. | **Library** có tên và các callback đã đăng ký. |
| Cách gọi | `EVAL script numkeys ...` hoặc `EVALSHA sha ...`. | `FCALL function numkeys ...`; chỉ đọc dùng `FCALL_RO`. |
| Quản lý phiên bản | Ứng dụng thường quản lý nội dung/hash và cache scripts. | Có tên library/function; triển khai/replace/delete/backup. |
| Khả năng còn sau restart | Script cache không nên được xem là kho mã bền vững; client có thể cần tải lại. | Function libraries là một phần trạng thái Redis, được persistence/replication theo cấu hình phù hợp. |
| Nhiều function chung mã phụ trợ | Thường phải đóng gói script hoặc quản lý cache riêng. | Một library đăng ký nhiều hàm, có thể dùng helper trong nguồn. |
| Tương thích | Hữu ích với Redis cũ chưa có Functions. | Cần Redis 7+ có Functions. |
| Chi phí CPU/blocking | Có thể chặn Redis nếu script quá nặng. | Cũng có thể chặn Redis nếu function quá nặng. |

**Không kết luận Functions luôn nhanh hơn EVAL** trong mọi benchmark. Cả hai cùng chạy logic server-side; lợi ích nổi bật của Functions là **quản lý mã/lifecycle**. Chọn theo khả năng server, nhu cầu deployment và quy tắc vận hành, sau đó đo latency thật.

## 14. Tính nguyên tử không đồng nghĩa rollback

Một function là một đơn vị thực thi Redis không có lệnh của client khác chen vào giữa các lệnh nó đang chạy theo mô hình thực thi chuẩn. Đây là lợi ích lớn khi cần kiểm tra dữ liệu rồi ghi.

Nhưng **Redis Functions không cung cấp rollback tự động** nếu callback đã chạy một số lệnh ghi rồi gặp lỗi runtime.

Ví dụ function **không nên dùng**:

```lua
redis.register_function('bad_transfer_v1', function(keys, args)
    redis.call('DECRBY', keys[1], 10)  -- Đã thay đổi dữ liệu.
    redis.call('LPUSH', keys[2], 'event')  -- Có thể WRONGTYPE.
    return 1
end)
```

Nếu `LPUSH` lỗi vì key thứ hai đang là String, phần `DECRBY` trước đó **không tự đảo ngược**. Redis script/function có tính nguyên tử về **thứ tự thực thi và tính xen kẽ**, không phải giao dịch ACID có rollback từng thay đổi như SQL.

Thiết kế đúng:

1. Kiểm tra số lượng tham số và kiểu dữ liệu **trước khi ghi**.
2. Xác minh quyền/điều kiện nghiệp vụ và trạng thái tồn tại cần thiết.
3. Thực hiện các bước ghi theo thứ tự giảm rủi ro lỗi.
4. Nếu một invariant đòi rollback nhiều nguồn dữ liệu, chuyển sang thiết kế transaction/source-of-truth/outbox phù hợp.
5. Không gọi `redis.pcall` để che mọi lỗi rồi báo thành công; nó chỉ giúp xử lý reply lỗi có kiểm soát, không hoàn tác lệnh trước.

Khi function hoạt động với nhiều key, cần tính đến Redis Cluster, khả năng key thay đổi do expire giữa các request, và hậu quả của timeout của client.

## 15. Thời gian chạy, FUNCTION KILL và xử lý timeout

Function chạy quá lâu có thể làm Redis chậm hoặc tạm thời không đáp ứng các lệnh khác. Giới hạn thực thi của Lua và cơ chế xử lý busy/timeout được Redis cấu hình theo phiên bản và triển khai.

```redis
FUNCTION STATS
FUNCTION KILL
```

`FUNCTION KILL` được thiết kế để dừng một function đang chạy trong **những điều kiện an toàn**: nếu function đã thực hiện thao tác ghi, Redis thường **không cho dừng** theo cách có thể để lại trạng thái đã ghi một phần. Vì vậy, không nên dựa vào `FUNCTION KILL` như một “công tắc rollback”.

### Ba loại timeout cần phân biệt

| Timeout | Tác dụng | Không được suy diễn |
| --- | --- | --- |
| **Java command timeout** | Client dừng chờ phản hồi. | Không chứng minh Redis chưa thực hiện `FCALL`. |
| **Server script/function time limit** | Phát hiện quá thời gian/busy theo cấu hình. | Không tương đương rollback của các lệnh đã chạy. |
| **Deadline nghiệp vụ** | Giới hạn toàn bộ workflow, gồm retry, network và các tác vụ khác. | Không được cộng dồn retry vô hạn vì còn function trên server. |

Ví dụ, nếu `FCALL inventory_reserve_v1 ... 3` đã giảm kho nhưng Java mất kết nối trước khi nhận reply, gửi lại nguyên `FCALL` sẽ **có thể giảm kho lần thứ hai**. Function nguyên tử **không tự idempotent**. Với nghiệp vụ quan trọng, cần `operationId`, receipt/dedup được cập nhật trong một thiết kế nguyên tử, hoặc một nguồn dữ liệu chính có ràng buộc duy nhất và quy trình đối soát.

Không giữ logic vòng lặp vô hạn, quét toàn keyspace, parse payload khổng lồ hoặc tính toán mô hình AI trong Redis Function. Ưu tiên hàm **ngắn, có giới hạn công việc rõ ràng** và kiểm soát kích thước input.

## 16. Redis Cluster và quy tắc khai báo key

Redis Cluster định tuyến theo **hash slot của key**. Với `FCALL` nhiều key, các key cần tuân thủ quy tắc slot của deployment; trong trường hợp Redis Cluster tiêu chuẩn, các key dùng trong cùng function nhiều key nên thuộc **cùng hash slot**, trừ khi một khả năng/flag được hỗ trợ có quy tắc riêng đã được kiểm tra.

Ví dụ:

```text
inventory:{sku42}:stock
inventory:{sku42}:receipt:req-abc
```

Cả hai key có hash tag `{sku42}` nên cùng slot. Một function được thiết kế xử lý tồn kho và receipt có thể nhận:

```redis
FCALL inventory_reserve_with_receipt_v2 2 inventory:{sku42}:stock inventory:{sku42}:receipt:req-abc 3
```

**Lưu ý:** `inventory_reserve_with_receipt_v2` trong ví dụ chỉ là một **tên thiết kế giả định**, không được đăng ký trong library `inventory_v1` ở mục 4; lệnh này chỉ dùng để giải thích cấu trúc key và `numkeys=2`, không thể chạy trước khi triển khai function v2 tương ứng.

Không tạo key mới bằng cách ghép tenant/user ID không kiểm soát trong Lua rồi chỉ khai báo một key ở `FCALL`. Danh sách key phải được cung cấp rõ từ caller; ứng dụng cần chuẩn hóa namespace và kiểm tra quyền tenant.

**Đánh đổi của hash tag:** nếu gom mọi item vào `{all}`, toàn bộ key rơi vào một slot, có thể tạo hot shard. Thiết kế tag theo đơn vị nghiệp vụ thực sự phải được cập nhật nguyên tử, không phải theo cách “cho tiện gọi function” mà phá phân phối tải.

Không coi khả năng replication/cluster-awareness của Functions là bằng chứng mọi function đều chạy được trên mọi node. Dùng client cluster-aware, kiểm tra slot, ACL, role primary/replica và trạng thái function libraries trên các node sau deploy/failover.

## 17. Java: gọi FCALL với Jedis theo contract

Ví dụ sử dụng Jedis ở phiên bản có API `fcall`. **Giả định library `inventory_v1` đã được nạp bởi bước triển khai**; application không nên `FUNCTION LOAD` ở mọi request.

```java
import redis.clients.jedis.Jedis;
import java.util.List;

public class RedisFunctionsInventoryExample {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            String key = "lab:inventory:java-demo";
            jedis.set(key, "8"); // Chuẩn bị dữ liệu thử nghiệm.

            Object stockBefore = jedis.fcall(
                    "inventory_read_v1",
                    List.of(key),
                    List.of()
            );

            Object afterReserve = jedis.fcall(
                    "inventory_reserve_v1",
                    List.of(key),
                    List.of("3")
            );

            Object stockAfter = jedis.fcall(
                    "inventory_read_v1",
                    List.of(key),
                    List.of()
            );

            System.out.println("before=" + stockBefore);
            System.out.println("result=" + afterReserve);
            System.out.println("after=" + stockAfter);
        }
    }
}
```

**Giải thích:**

- Danh sách keys từ `List.of(key)` tương ứng `numkeys = 1`; danh sách args là số lượng hoặc rỗng.
- `inventory_read_v1` được khai báo `no-writes` nhưng ví dụ gọi bằng `fcall` cho API phổ biến; khi client hỗ trợ `FCALL_RO`, nên dùng biến thể chỉ đọc cho truy vấn này.
- Reply của `inventory_reserve_v1` là giá trị số kho còn lại hoặc `0` khi không đủ hàng theo hợp đồng ví dụ. Java phải phân biệt kiểu reply thực tế của client và không đoán theo chuỗi JSON.
- Nếu library chưa được nạp, `fcall` báo lỗi; client **không** tự tải mã từ classpath.

API Jedis, chữ ký phương thức và cơ chế read-only có thể thay đổi theo phiên bản; đối chiếu dependency được khóa của dự án. Với Lettuce cũng vậy, chọn API Functions phù hợp với phiên bản; không tự tưởng tượng một phương thức `functionLoad` hoặc `fcallReadonly` có cùng tên và chữ ký trên mọi release.

### Quy trình ứng dụng production

- Tái sử dụng client/pool theo cấu hình, không tạo kết nối mới cho mỗi HTTP request.
- Cấp quyền app để `FCALL` và chỉ những key cần thiết; tách quyền deploy `FUNCTION LOAD/DELETE`.
- Đặt command timeout, deadline tổng và retry có điều kiện. **Không retry mù** lệnh ghi có kết quả chưa rõ.
- Ghi metrics theo `functionName`, `libraryVersion`, thời gian gọi, loại lỗi; tránh log payload/ID nhạy cảm.
- Khi rollout, đảm bảo function/library được nạp **trước khi** Java bắt đầu gọi bản mới; chuẩn bị cách rollback.

## 18. Quy trình phát hành, kiểm tra và rollback thư viện

Một quy trình tiêu chuẩn có thể gồm những bước sau.

### Bước 1 — Định nghĩa hợp đồng

Với mỗi function, ghi rõ:

| Thuộc tính | Ví dụ `inventory_reserve_v1` |
| --- | --- |
| Function name | `inventory_reserve_v1` |
| Library name | `inventory_v1` |
| Số key | 1 |
| Ý nghĩa KEYS | `KEYS[1]`: tồn kho của một SKU |
| Ý nghĩa ARGV | `ARGV[1]`: số nguyên dương cần giữ chỗ |
| Kết quả | Số còn lại; `0` khi không đủ hàng |
| Điều kiện lỗi | Sai tham số, key kiểu sai, số kho không hợp lệ |
| Read/write | Có ghi nếu đủ hàng |
| Idempotency | Chưa có; không retry mù sau timeout |
| Redis tối thiểu | Redis 7+ có Functions |

### Bước 2 — Kiểm thử trước triển khai

- Parse/validate source và chạy smoke test trên Redis thử nghiệm tương thích.
- Thử args thiếu/thừa, số 0/âm, số không hợp lệ, key không tồn tại, WRONGTYPE.
- Gọi đồng thời để xác minh invariant không bị vi phạm khi nhiều client cạnh tranh.
- Kiểm tra không có bước ghi trước lỗi có thể tránh; xem giới hạn và thời gian thực thi.
- Kiểm tra quyền `FCALL` của app và việc app **không** có quyền quản trị library khi không cần.

### Bước 3 — Nạp và xác nhận

```redis
FUNCTION LIST LIBRARYNAME inventory_v2
```

Nếu v2 chưa tồn tại, nạp source v2 đã review bằng `FUNCTION LOAD`; sau đó:

```redis
FUNCTION LIST LIBRARYNAME inventory_v2 WITHCODE
FUNCTION STATS
```

Không tự động `FUNCTION LOAD REPLACE` nếu đang có v2 trong môi trường và chưa xác định release ID. Với library cần rollback nhanh, giữ v1 đang hoạt động và có thể gọi được.

### Bước 4 — Chuyển lưu lượng theo phiên bản

```text
Deploy library inventory_v2
         |
         v
Smoke test FCALL trên key test
         |
         v
Java 1% -> 10% -> 50% -> 100% gọi function v2
         |
         v
Theo dõi error, p95/p99, keys, retry, bất biến dữ liệu
         |
         +-- Vi phạm ngưỡng: dừng rollout, quay lại v1
         |
         +-- Ổn định: giữ thời gian rollback, rồi gỡ v1 có kiểm soát
```

Đừng coi thành công của một lần `FUNCTION LOAD` là đủ: function mới có thể gọi được nhưng **trả dữ liệu khác hợp đồng Java**. Cần kiểm tra cả reply, trạng thái key sau gọi, TTL và logic điều kiện nghiệp vụ.

### Bước 5 — Rollback, dọn dẹp

Rollback chỉ an toàn khi dữ liệu do function v2 ghi còn tương thích với function/client v1. Nếu v2 thay đổi schema hoặc tạo key mới, rollback có thể cần migration ngược, dual-read hoặc kế hoạch chuyển trạng thái riêng.

Sau khi chắc mọi client cũ đã rời:

```redis
FUNCTION DELETE inventory_v1
```

Không gỡ library dựa trên giả định “không thấy call vài phút”: job nền, scheduler hoặc ứng dụng ở region khác có thể còn dùng. Xem metrics, dependency inventory và thời gian giữ khả năng rollback.

## 19. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `unknown command FUNCTION` | Server cũ/không hỗ trợ Functions. | Kiểm tra `INFO server` và capability. |
| `FUNCTION LOAD` thất bại khi mã hợp lệ Lua thông thường. | Thiếu shebang `#!lua name=...` hoặc callback chưa đăng ký đúng. | Kiểm tra đầu source và `redis.register_function`. |
| Nạp báo library đã tồn tại. | Đã load cùng tên. | Dùng library version mới hoặc `REPLACE` được phép, không xóa bừa. |
| Nạp báo function trùng tên. | Tên function mang phạm vi toàn cục. | Đặt tên hàm duy nhất theo sản phẩm/phiên bản. |
| `FCALL` báo không tìm thấy function. | Library chưa nạp ở deployment hiện tại hoặc đã bị xóa/thay. | `FUNCTION LIST`, kiểm tra rollout/endpoint. |
| Function nhận sai key/args. | `numkeys` bị đếm sai. | Kiểm tra hợp đồng KEYS/ARGV và số tham số. |
| `FCALL_RO` từ chối function. | Function có ghi hoặc chưa khai báo `no-writes`. | Phân loại callback rõ; không lách cơ chế read-only. |
| `FCALL` bị `CROSSSLOT`. | Key dùng cùng function nằm ở các slot khác nhau. | Thiết kế hash tag có chủ đích. |
| Function trả lỗi sau khi đã giảm số. | Lệnh ghi trước đó chạy, lỗi runtime không rollback. | Validate trước khi ghi, kiểm tra và đối soát dữ liệu. |
| Java timeout nhưng số kho đã thay đổi. | Lệnh được chạy, reply bị mất/trễ. | Không retry mù; cần idempotency và trạng thái đối soát. |
| `FUNCTION LIST WITHCODE` hiển thị phiên bản mã không mong đợi. | `REPLACE` hoặc deploy thủ công đã thay library. | So sánh source checksum với release được duyệt. |
| `FUNCTION DUMP` bị hỏng khi lưu qua text. | Payload là nhị phân. | Dùng byte-safe client/file và checksum. |
| `FUNCTION RESTORE FLUSH` làm mất library khác. | Chế độ FLUSH xóa toàn bộ thư viện hiện tại. | Không dùng trong shared production nếu chưa có kế hoạch restore đầy đủ. |
| `FUNCTION DELETE` làm app lỗi sau deploy. | Client cũ còn gọi tên function thuộc library đã gỡ. | Expand–migrate–contract cho library và callers. |
| Function chạy lâu khiến Redis trả BUSY. | Logic không giới hạn, vòng lặp/tác vụ CPU nặng. | Giới hạn công việc, xem `FUNCTION STATS`, cảnh báo latency. |
| Replica không phục vụ `FCALL_RO`. | Chưa có thư viện/cấu hình/ACL/định tuyến phù hợp. | Kiểm tra replication, role, flags và khả năng read-only. |

## 20. Bài thực hành trên Redis thử nghiệm

Không chạy `FUNCTION FLUSH` trên server dùng chung. Tạo thư viện có tên riêng `lab_inventory_v1` nếu môi trường đã có các library của ứng dụng khác; khi đổi tên library trong mã, giữ tên function phù hợp và duy nhất.

### Bài A — Nạp và gọi library

1. Viết thư viện như mục 4 nhưng đổi tên library thành `lab_inventory_v1`, tên hàm thành `lab_inventory_read_v1` và `lab_inventory_reserve_v1` để tránh trùng.
2. Nạp source bằng `FUNCTION LOAD` trên Redis thử nghiệm.
3. Gọi `FUNCTION LIST LIBRARYNAME lab_inventory_v1 WITHCODE` để xác minh.
4. `SET lab:stock:42 10`; gọi `FCALL lab_inventory_reserve_v1 1 lab:stock:42 4`.
5. Kiểm tra `GET lab:stock:42`; kỳ vọng `6`.
6. Thử đặt 8 khi còn 6; kỳ vọng bị từ chối và tồn kho **không đổi**.

### Bài B — Kiểm tra key/args và no-writes

Với library mẫu đã nạp, thử:

```redis
FCALL_RO lab_inventory_read_v1 1 lab:stock:42
FCALL lab_inventory_reserve_v1 1 lab:stock:42 -1
FCALL lab_inventory_reserve_v1 0 lab:stock:42 1
```

Giải thích vì sao lệnh đầu thuộc nhóm đọc; lệnh thứ hai bị từ chối vì amount âm; lệnh thứ ba **không khai báo key** và callback có thể trả lỗi khi xử lý KEYS. Tên key không được chuyển sang ARGV nhằm né ràng buộc định tuyến.

### Bài C — Triển khai library phiên bản mới

Tạo library `lab_inventory_v2` với tên function khác `lab_inventory_reserve_v2`, bổ sung tham số `operationId` trên hợp đồng mới. Viết bảng contract cho cả v1/v2; thiết kế cách nạp v2 trước, chuyển caller, đo lỗi và rollback. Không tự tuyên bố đã đạt exactly-once chỉ vì v2 nhận được `operationId`: cần chứng minh receipt/dedup và thao tác giảm hàng được phối hợp an toàn.

### Bài D — DUMP/RESTORE trên môi trường cách ly

1. Gọi `FUNCTION DUMP` bằng client binary-safe; lưu blob và checksum.
2. Trên **Redis thử nghiệm khác, không có dữ liệu cần giữ**, restore payload theo chế độ được phép.
3. Kiểm tra `FUNCTION LIST` và smoke test `FCALL`.
4. Giải thích vì sao restore function source không khôi phục `lab:stock:42` nếu dữ liệu key chưa được backup riêng.
5. Phân biệt `APPEND`, `REPLACE`, `FLUSH`; chỉ ra chế độ nào có thể xóa library khác.

### Bài E — Lỗi runtime, timeout và Redis Cluster

Cho một function giả định gọi `DECRBY` trên key kho rồi `LPUSH` vào key đang là String:

1. Vì sao lệnh thứ hai lỗi nhưng thay đổi tồn kho trước đó không tự rollback?
2. Nếu Java timeout khi `FCALL`, có an toàn khi gửi lại lời gọi không?
3. Chọn hash tag nào cho key tồn kho và receipt của cùng SKU?
4. Vì sao không nên đặt tất cả SKU vào một hash tag `{all}`?
5. Nêu biện pháp quan sát `FCALL` latency, BUSY, tỉ lệ lỗi và version mismatch.

### Câu hỏi tự đánh giá

1. Redis Functions xuất hiện từ phiên bản Redis nào?
2. Library và function khác nhau về vòng đời, tên gọi và cách gọi như thế nào?
3. Dòng `#!lua name=inventory_v1` có tác dụng gì?
4. Vì sao `redis.register_function` phải được thực hiện khi nạp library?
5. `FCALL func 2 keyA keyB arg1` ánh xạ KEYS và ARGV ra sao?
6. Vì sao không nên giấu key trong ARGV?
7. Cờ `no-writes` và `FCALL_RO` có quan hệ gì?
8. `FUNCTION LIST WITHCODE` giúp kiểm tra điều gì, có rủi ro gì nếu mã chứa bí mật?
9. Khi nào cần `FUNCTION LOAD REPLACE`, và vì sao đổi contract của callback cũ là nguy hiểm?
10. `FUNCTION DELETE` và `FUNCTION FLUSH` khác nhau như thế nào?
11. Payload `FUNCTION DUMP` có phải file Lua dạng text không? Nó có chứa dữ liệu của các key ứng dụng không?
12. Vì sao Redis Functions thường giúp triển khai ổn định hơn việc dựa hoàn toàn vào script cache của `EVALSHA`?
13. Function gặp runtime error sau một lệnh ghi có tự rollback lệnh đó không?
14. Vì sao command timeout của Java không chứng minh `FCALL` đã thất bại về mặt ghi?
15. Điều kiện hash slot quan trọng thế nào khi `FCALL` dùng nhiều key?
16. Tại sao idempotency vẫn cần thiết cho function có hiệu ứng ghi?
17. Khi nào library v1 có thể được gỡ sau khi v2 đã deploy?

## 21. Tổng kết

**Redis Functions** biến logic server-side từ những đoạn Lua gọi theo script thành **các library được đặt tên, có hàm đăng ký và vòng đời quản lý**. Viết nguồn với `#!lua name=...`, đăng ký bằng `redis.register_function`, nạp qua `FUNCTION LOAD`, gọi qua `FCALL` hoặc `FCALL_RO`, quan sát bằng `FUNCTION LIST`/`FUNCTION STATS`. Khi cần backup hoặc di chuyển, có `FUNCTION DUMP`/`FUNCTION RESTORE`; khi cần cập nhật hoặc gỡ, dùng versioned library, `REPLACE` hoặc `FUNCTION DELETE` theo quy trình kiểm soát.

Lợi ích nổi bật là giảm race condition cho những thao tác kiểm tra–rồi–ghi và **quản lý mã có tên ổn định**. Tuy nhiên, một function chạy nguyên tử **không tự bảo đảm rollback, idempotency, durability tuyệt đối hoặc giao dịch xuyên SQL/Kafka**. Đối với ứng dụng Java dùng Redis Cluster, hãy khai báo KEYS rõ, giữ các key liên quan trong slot phù hợp, kiểm tra ACL, giữ function ngắn, kiểm thử timeout/unknown outcome và triển khai library theo cách tương thích với callers đang chạy.

### Tài liệu tham khảo

- Redis Docs — [Redis Functions](https://redis.io/docs/latest/develop/programmability/functions-intro/).
- Redis command reference — [FUNCTION LOAD](https://redis.io/docs/latest/commands/function-load/), [FUNCTION LIST](https://redis.io/docs/latest/commands/function-list/), [FUNCTION DELETE](https://redis.io/docs/latest/commands/function-delete/).
- Redis command reference — [FCALL](https://redis.io/docs/latest/commands/fcall/), [FCALL_RO](https://redis.io/docs/latest/commands/fcall_ro/), [FUNCTION STATS](https://redis.io/docs/latest/commands/function-stats/).
- Redis command reference — [FUNCTION DUMP](https://redis.io/docs/latest/commands/function-dump/), [FUNCTION RESTORE](https://redis.io/docs/latest/commands/function-restore/), [FUNCTION KILL](https://redis.io/docs/latest/commands/function-kill/).
