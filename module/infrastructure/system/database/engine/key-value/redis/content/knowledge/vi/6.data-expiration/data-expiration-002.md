# EXPIRE, PEXPIRE, EXPIREAT và PEXPIREAT trong Redis

## 1. Mục tiêu và bối cảnh

Redis là hệ thống lưu trữ khóa–giá trị thường được dùng cho cache, session, bộ đếm giới hạn tốc độ, trạng thái tạm thời và các dữ liệu có vòng đời ngắn. Đối với các trường hợp này, **thời hạn tồn tại** (*expiration*) của key quan trọng không kém giá trị mà key đang chứa: cache phải được làm mới, session phải hết hạn, bộ đếm giới hạn tốc độ phải được giải phóng đúng thời điểm.

Trong chương **Thời hạn dữ liệu**, bốn lệnh sau là các cách trực tiếp để thiết lập thời điểm hết hạn cho **một key đang tồn tại**:

- `EXPIRE`: đặt thời gian sống tương đối, đơn vị **giây**.
- `PEXPIRE`: đặt thời gian sống tương đối, đơn vị **mili giây**.
- `EXPIREAT`: đặt mốc hết hạn tuyệt đối, **Unix timestamp tính bằng giây**.
- `PEXPIREAT`: đặt mốc hết hạn tuyệt đối, **Unix timestamp tính bằng mili giây**.

Sau bài học, người đọc có thể lựa chọn đúng lệnh theo bài toán, kiểm tra TTL bằng `TTL` và `PTTL`, dùng các điều kiện `NX`/`XX`/`GT`/`LT` khi được hỗ trợ, và tránh lỗi do đơn vị thời gian, đặt lại TTL hoặc tranh chấp giữa nhiều client.

> **Điểm cốt lõi:** Bốn lệnh thay đổi thời điểm hết hạn của **toàn bộ key**, bất kể key đó đang chứa String, Hash, Set, Sorted Set, List hay Stream. Chúng không thiết lập TTL riêng cho từng field của Hash, từng phần tử Set hay từng entry của Stream.

## 2. Redis hiểu thời hạn dữ liệu như thế nào?

Một key có thể ở một trong ba trạng thái xét theo expiration:

| Trạng thái | Ý nghĩa | Kết quả `TTL key` / `PTTL key` |
| --- | --- | --- |
| Không tồn tại | Key chưa được tạo, đã bị xóa hoặc đã hết hạn | `-2` |
| Đang tồn tại, không có hạn sử dụng | Key sẽ không tự hết hạn theo TTL; vẫn có thể bị xóa hoặc eviction | `-1` |
| Đang tồn tại, có hạn sử dụng | Redis lưu thời điểm hết hạn của key | Số giây / mili giây còn lại |

TTL là viết tắt của *time to live*. Redis biểu diễn thời điểm hết hạn nội bộ theo mốc thời gian tuyệt đối với độ chính xác mili giây. Khi dùng `EXPIRE key 60`, Redis tính một thời điểm hết hạn từ lúc xử lý lệnh; khi dùng `EXPIREAT key timestamp`, ứng dụng cung cấp trực tiếp mốc thời gian đó.

```text
Thời điểm Redis xử lý lệnh
          |
          |----- 60 giây -----|         EXPIRE key 60
          |
          |-------------------|         EXPIREAT key <mốc Unix tương ứng>
                              |
                        Key hết hạn
```

Redis sử dụng kết hợp cơ chế **kiểm tra khi truy cập** (*passive/lazy expiration*) và **kiểm tra chủ động theo chu kỳ** (*active expiration*) để loại bỏ key hết hạn. Một key đã quá hạn được xem là không còn hợp lệ khi được truy cập, dù việc thu hồi toàn bộ bộ nhớ có thể không diễn ra chính xác ngay tại mili giây hết hạn. Vì vậy, không nên dùng thời điểm thu hồi bộ nhớ như một đồng hồ nghiệp vụ.

Độ chính xác của expiration cũng phụ thuộc đồng hồ hệ thống Redis. Nếu đồng hồ máy chủ bị điều chỉnh hoặc các máy có thời gian lệch đáng kể, thời điểm hết hạn thực tế có thể thay đổi. Với thời hạn tuyệt đối, các máy cung cấp timestamp và máy Redis cần thống nhất cách tính theo Unix time.

## 3. So sánh nhanh bốn lệnh

| Lệnh | Cú pháp cơ bản | Loại thời gian | Ví dụ | Diễn giải |
| --- | --- | --- | --- | --- |
| `EXPIRE` | `EXPIRE key seconds` | Tương đối, giây | `EXPIRE cart:u42 900` | Hết hạn sau 15 phút tính từ lúc Redis xử lý lệnh |
| `PEXPIRE` | `PEXPIRE key milliseconds` | Tương đối, mili giây | `PEXPIRE lock:o77 1500` | Hết hạn sau khoảng 1,5 giây |
| `EXPIREAT` | `EXPIREAT key unix-time-seconds` | Tuyệt đối, giây | `EXPIREAT report:q1 1893456000` | Hết hạn tại 00:00:00 UTC, ngày 01/01/2030 |
| `PEXPIREAT` | `PEXPIREAT key unix-time-milliseconds` | Tuyệt đối, mili giây | `PEXPIREAT report:q1 1893456000000` | Cũng là 00:00:00 UTC, ngày 01/01/2030 |

Các mốc 2030 trong bảng chỉ minh họa ý nghĩa timestamp; khi chạy thử phải dùng thời điểm còn ở tương lai. Đặc biệt, `1893456000` và `1893456000000` biểu diễn cùng một thời điểm nhưng khác nhau **1.000 lần về giá trị số**. Việc chọn sai đơn vị có thể khiến key bị xóa ngay hoặc sống lâu ngoài dự kiến.

**Phương án chọn lệnh:** nếu quy tắc là “sống thêm N giây” thì dùng `EXPIRE`; nếu cần độ phân giải dưới một giây thì dùng `PEXPIRE`. Nếu quy tắc là “hết hạn tại một thời điểm xác định”, chẳng hạn cuối kỳ báo cáo hoặc giờ chốt ưu đãi, dùng `EXPIREAT` hoặc `PEXPIREAT` theo độ phân giải cần thiết.

## 4. EXPIRE: thời gian sống tương đối theo giây

### 4.1. Cú pháp và kết quả trả về

```redis
EXPIRE key seconds [NX | XX | GT | LT]
```

`seconds` là khoảng thời gian tính bằng giây (số nguyên). Khi không có tùy chọn điều kiện, Redis sẽ **thiết lập hoặc thay thế** thời hạn hiện có trên key.

```redis
SET demo:session:u42 "logged-in"
EXPIRE demo:session:u42 1800
TTL demo:session:u42
```

Sau `EXPIRE ... 1800`, key có thời hạn xấp xỉ 30 phút. Vì thời gian tiếp tục trôi giữa các lệnh, `TTL` có thể trả về một số nhỏ hơn `1800`. Không nên viết kiểm tra tự động đòi hỏi TTL luôn bằng chính xác giá trị vừa đặt.

Các lệnh đặt expiration trả về **số nguyên**:

- `1`: thao tác đặt thời hạn đã được áp dụng (hoặc key được xóa ngay vì thời hạn không còn dương).
- `0`: key không tồn tại, hoặc điều kiện tùy chọn không được thỏa mãn.

Ví dụ, chạy `EXPIRE missing:key 10` trả về `0`; lệnh **không tạo key mới**. Nếu có key nhưng số giây không dương, ví dụ `EXPIRE demo:key 0`, Redis xóa key ngay.

### 4.2. Gia hạn và rút ngắn

```redis
SET demo:cache:product:p104 "cached"
EXPIRE demo:cache:product:p104 600
EXPIRE demo:cache:product:p104 120
TTL demo:cache:product:p104
```

Lệnh `EXPIRE` thứ hai **thay thế** thời hạn 600 giây bằng 120 giây tính từ lúc lệnh thứ hai được xử lý. Tương tự, `EXPIRE ... 900` sẽ gia hạn key đến một thời điểm muộn hơn nếu chưa hết hạn.

Điểm này đặc biệt quan trọng với các chức năng được nhiều tác vụ cập nhật đồng thời: một yêu cầu đặt TTL ngắn có thể vô tình rút ngắn thời hạn do yêu cầu khác vừa thiết lập. Các tùy chọn `GT` và `LT` giúp kiểm soát việc tăng/giảm TTL một cách nguyên tử khi phiên bản Redis hỗ trợ.

### 4.3. Khi nào dùng?

`EXPIRE` phù hợp khi độ chính xác theo giây là đủ, chẳng hạn cache sản phẩm 5 phút, mã tạm 60 giây, session nhàn rỗi 30 phút hoặc bộ đếm trong cửa sổ 1 phút. Khi **tạo key mới cùng lúc đặt TTL**, hãy cân nhắc lệnh ghi có tùy chọn expiration như:

```redis
SET demo:cache:product:p104 "cached-value" EX 300
```

Cách này thiết lập giá trị và thời hạn trong **một lệnh**, tránh khoảng trống giữa `SET` và `EXPIRE` nếu client bị ngắt kết nối sau khi ghi giá trị.

## 5. PEXPIRE: thời gian sống tương đối theo mili giây

### 5.1. Cú pháp và ý nghĩa

```redis
PEXPIRE key milliseconds [NX | XX | GT | LT]
```

Một giây bằng 1.000 mili giây. `PEXPIRE key 1500` nghĩa là thời gian sống 1,5 giây; `PEXPIRE key 300000` là 5 phút.

```redis
SET demo:short-lived "temporary"
PEXPIRE demo:short-lived 1500
PTTL demo:short-lived
```

`PTTL` cho biết thời gian sống còn lại theo **mili giây**. Nếu dùng `TTL` trong ví dụ này, kết quả có độ phân giải giây nên mất thông tin phần lẻ; giá trị có thể thay đổi nhanh khi đếm ngược.

Giống `EXPIRE`, `PEXPIRE`:

- Chỉ áp dụng cho key đang tồn tại.
- Ghi đè thời hạn hiện có khi không có điều kiện bổ sung.
- Trả về `1` khi áp dụng thành công và `0` khi không thể áp dụng.
- Khi nhận thời hạn bằng `0` hoặc âm, xóa key ngay thay vì chờ đến chu kỳ dọn dẹp.

### 5.2. Độ phân giải khác với cam kết thời gian thực

`PEXPIRE` cho phép biểu đạt thời hạn ở mức mili giây, **không có nghĩa Redis hoặc ứng dụng bảo đảm thực thi mọi hành động chính xác tại mili giây đó**. Độ trễ mạng, hàng đợi yêu cầu, lịch CPU, sự dịch chuyển đồng hồ và cách Redis loại bỏ key đều ảnh hưởng đến việc quan sát.

Đối với khóa phân tán hoặc lease, chỉ đặt `PEXPIRE lock:key 1500` là chưa đủ để bảo đảm tính đúng đắn. Cần thiết kế quyền sở hữu bằng token, cơ chế gia hạn/giải phóng an toàn và bảo vệ thao tác với tài nguyên phía sau; ứng dụng không được suy luận rằng “đã đặt TTL nên không thể có hai chủ sở hữu cùng tác động”.

Nếu tạo giá trị mới với độ chính xác mili giây, có thể dùng:

```redis
SET demo:short-lived "temporary" PX 1500
```

## 6. EXPIREAT: hết hạn tại Unix timestamp theo giây

### 6.1. Cú pháp

```redis
EXPIREAT key unix-time-seconds [NX | XX | GT | LT]
```

`unix-time-seconds` là số giây tính từ **00:00:00 UTC ngày 01/01/1970** (Unix epoch). Timestamp là một mốc thời gian tuyệt đối; nó không thay đổi chỉ vì người dùng ở múi giờ khác.

Ví dụ, tại 00:00:00 UTC ngày 01/01/2030:

```text
Unix timestamp (giây): 1893456000
ISO 8601 (UTC):         2030-01-01T00:00:00Z
```

Để minh họa khi thời điểm này **chưa đến**, ta có thể tạo key rồi đặt mốc:

```redis
SET demo:campaign:2030 "active"
EXPIREAT demo:campaign:2030 1893456000
TTL demo:campaign:2030
```

Nếu chạy ví dụ vào hoặc sau thời điểm 01/01/2030 UTC, key sẽ bị xóa ngay. Mục đích của ví dụ là thể hiện cách diễn giải timestamp, không phải đề xuất một ngày hết hạn cố định cho mọi môi trường.

### 6.2. Tình huống phù hợp

`EXPIREAT` hữu ích khi một nhóm key phải có **chung mốc đóng hiệu lực**:

- Cache thông tin của một đợt khuyến mãi kết thúc vào một mốc UTC đã xác định.
- Dữ liệu kỳ báo cáo cần hết hạn sau giờ chốt.
- Trạng thái chỉ có giá trị đến thời điểm kết thúc phiên hoặc lịch trình nghiệp vụ.

Ví dụ, nếu tất cả key của một chiến dịch cùng hết hạn lúc 00:00 UTC, việc tính `EXPIRE key remainingSeconds` ở các client khác nhau có thể dẫn đến chênh lệch do cách lấy thời gian và độ trễ. Cùng một `EXPIREAT key deadline` giúp các key có cùng thời điểm hết hạn được ghi nhận tại Redis, miễn các client thống nhất timestamp.

**Cẩn thận với múi giờ:** yêu cầu “hết hạn lúc 23:59 ngày 31/12 tại Việt Nam” phải được chuyển thành một thời điểm UTC bằng thư viện ngày giờ có hỗ trợ múi giờ, sau đó mới lấy Unix timestamp. Không ghép số ngày/tháng/giờ thủ công rồi giả định đó là UTC.

## 7. PEXPIREAT: hết hạn tại Unix timestamp theo mili giây

### 7.1. Cú pháp

```redis
PEXPIREAT key unix-time-milliseconds [NX | XX | GT | LT]
```

`unix-time-milliseconds` là số mili giây kể từ Unix epoch. Chẳng hạn:

```text
2030-01-01T00:00:00Z
EXPIREAT:   1893456000
PEXPIREAT:  1893456000000
```

Nếu thời hạn là 00:00:00.250 UTC cùng ngày, có thể biểu diễn bằng `1893456000250` với `PEXPIREAT`, trong khi `EXPIREAT` chỉ nhận độ phân giải giây.

```redis
SET demo:window:2030 "value"
PEXPIREAT demo:window:2030 1893456000250
PTTL demo:window:2030
```

`PEXPIREAT` phù hợp khi deadline đã được tính bằng `Instant`, thời điểm từ hệ thống ngoài có độ chính xác mili giây, hoặc một ứng dụng cần lưu mốc tuyệt đối có phần lẻ giây.

### 7.2. Tránh nhầm kiểu giá trị

Sai lầm phổ biến là lấy kết quả `System.currentTimeMillis()` của Java rồi truyền vào `EXPIREAT`. Redis sẽ hiểu số mili giây đó là **giây**, khiến hạn sử dụng lệch rất xa. Sai lầm ngược lại là truyền Unix seconds vào `PEXPIREAT`; giá trị này chỉ tương ứng thời điểm đầu năm 1970 và key có thể bị xóa ngay.

Tên biến nên thể hiện đơn vị, ví dụ `expiresAtEpochSeconds` và `expiresAtEpochMillis`, thay vì `expiration` chung chung.

## 8. Tùy chọn NX, XX, GT, LT

Từ **Redis 7.0**, cả bốn lệnh đặt thời hạn nêu trên hỗ trợ các tùy chọn điều kiện:

| Tùy chọn | Chỉ áp dụng khi | Tác dụng điển hình |
| --- | --- | --- |
| `NX` | Key **chưa có expiration** | Chỉ gán thời hạn lần đầu, không thay TTL đã tồn tại |
| `XX` | Key **đã có expiration** | Chỉ sửa thời hạn của key vốn đã có TTL |
| `GT` | Thời điểm hết hạn mới **muộn hơn** thời điểm hiện tại đang lưu | Chỉ cho phép kéo dài thời hạn |
| `LT` | Thời điểm hết hạn mới **sớm hơn** thời điểm hiện tại đang lưu | Chỉ cho phép rút ngắn thời hạn |

`GT` và `LT` so sánh **thời điểm hết hạn mới** với thời điểm cũ, không đơn thuần so sánh số giây được truyền vào hai câu lệnh cách nhau trong thời gian. Với key chưa có expiration, Redis xem TTL cũ như **vô hạn** khi đánh giá `GT`/`LT`. Vì vậy `GT` không thể đặt TTL lần đầu trên một key còn tồn tại vĩnh viễn; `LT` có thể.

### 8.1. Ví dụ NX: đặt hạn duy nhất một lần

```redis
SET demo:counter:login:u42 1
EXPIRE demo:counter:login:u42 60 NX
EXPIRE demo:counter:login:u42 60 NX
TTL demo:counter:login:u42
```

Lệnh `EXPIRE ... NX` đầu tiên có thể trả về `1`; lệnh thứ hai thường trả về `0` vì key đã có expiration. Cách này hữu ích khi không muốn mỗi lần cập nhật counter lại khởi động cửa sổ 60 giây từ đầu.

### 8.2. Ví dụ XX: chỉ gia hạn key đã có TTL

```redis
SET demo:session:u42 "active"
EXPIRE demo:session:u42 900
EXPIRE demo:session:u42 1800 XX
```

`XX` từ chối thao tác nếu key không có TTL. Điều này giúp tránh vô tình biến một key lưu lâu dài thành key có hạn, nhưng không phải cơ chế bảo vệ hoàn chỉnh nếu thiết kế session đã sai từ đầu.

### 8.3. Ví dụ GT và LT: chỉ thay đổi theo một chiều

```redis
SET demo:lease:item "owner"
EXPIRE demo:lease:item 60
EXPIRE demo:lease:item 120 GT
EXPIRE demo:lease:item 30 GT
EXPIRE demo:lease:item 30 LT
```

Lệnh `GT` với 120 giây có thể gia hạn thời hạn; lệnh `GT` với 30 giây không rút ngắn key; lệnh `LT` cuối cùng có thể rút ngắn. Kết quả còn phụ thuộc thời gian trôi qua và trạng thái key thực tế.

**Lưu ý kết hợp tùy chọn:** `NX`, `GT` và `LT` không được kết hợp tùy tiện với nhau; các tùy chọn điều kiện có quy tắc tương thích theo phiên bản Redis. Khi viết code, kiểm tra tài liệu của phiên bản Redis và client đang sử dụng. Nếu hệ thống chạy Redis trước 7.0, cú pháp với các tùy chọn này không khả dụng; cần thiết kế cách xử lý khác.

Một ưu điểm của điều kiện được thực hiện trực tiếp trong lệnh expiration là Redis đánh giá điều kiện và cập nhật thời hạn như **một thao tác lệnh đơn**. Mô hình “đọc `TTL` rồi quyết định gọi `EXPIRE`” từ hai request riêng có nguy cơ gặp tranh chấp khi client khác thay đổi TTL ở giữa.

## 9. Kiểm tra thời gian còn lại với TTL và PTTL

```redis
SET demo:cache:a "v"
EXPIRE demo:cache:a 120
TTL demo:cache:a
PTTL demo:cache:a
PERSIST demo:cache:a
TTL demo:cache:a
DEL demo:cache:a
TTL demo:cache:a
```

Diễn giải mong đợi:

1. Sau `EXPIRE`, `TTL` là số giây còn lại (xấp xỉ 120), `PTTL` là số mili giây còn lại (xấp xỉ 120.000).
2. `PERSIST` xóa **chỉ expiration**, giữ nguyên key và giá trị của nó. Nếu xóa TTL thành công, lệnh trả về `1`.
3. Sau `PERSIST`, `TTL` trả về `-1` nếu key vẫn tồn tại.
4. Sau `DEL`, `TTL` trả về `-2` vì key không còn tồn tại.

`TTL` và `PTTL` trả về `-2` khi key không tồn tại và `-1` khi key tồn tại nhưng không có expiration. Đây là hai trạng thái khác nhau; ứng dụng không nên coi cả hai đều là “key còn sống vô thời hạn”.

**Ví dụ kiểm tra trước khi truy cập:**

```text
PTTL == -2  -> key đã không còn; cần xử lý cache miss hoặc trạng thái hết hạn
PTTL == -1  -> key vẫn còn nhưng thiếu thời hạn; kiểm tra xem có đúng thiết kế không
PTTL >= 0   -> key có thời hạn; giá trị trả về tiếp tục giảm theo thời gian
```

Trong đoạn code chạy đồng thời, kết quả `PTTL` chỉ là ảnh chụp tại thời điểm thực thi lệnh. Key vẫn có thể hết hạn hoặc bị xóa trước khi lệnh đọc/ghi tiếp theo diễn ra. Không dùng `PTTL` làm khóa đồng bộ hay thay thế kiểm tra tồn tại/ủy quyền.

## 10. Tác động của các lệnh cập nhật dữ liệu đến TTL

Một nguồn lỗi lớn là giả định mọi thao tác ghi đều giữ nguyên TTL.

| Thao tác | TTL hiện có |
| --- | --- |
| `HSET` thêm/sửa field của Hash | Giữ TTL của key |
| `INCR` tăng String số | Giữ TTL của key |
| `LPUSH` thêm phần tử List | Giữ TTL của key |
| `EXPIRE` / `PEXPIRE` / `EXPIREAT` / `PEXPIREAT` | Gán lại thời điểm hết hạn nếu điều kiện thỏa mãn |
| `SET key value` thông thường | Thay thế giá trị và **xóa TTL cũ** nếu không dùng tùy chọn giữ/đặt expiration |
| `SET key value KEEPTTL` | Giữ TTL đang có (nếu phiên bản Redis hỗ trợ) |
| `PERSIST key` | Bỏ TTL, giữ nguyên dữ liệu |
| `DEL key` | Xóa cả key và expiration |

Ví dụ dễ sai:

```redis
SET demo:otp:u42 "code-1" EX 60
SET demo:otp:u42 "code-2"
TTL demo:otp:u42
```

Lệnh `SET` thứ hai thông thường làm mất expiration; `TTL` có thể trả về `-1`. Nếu nghiệp vụ yêu cầu mã OTP hết hạn sau 60 giây, lần ghi thứ hai cần quy tắc rõ ràng: đặt lại thời hạn mới, giữ deadline cũ hoặc không cho ghi đè.

```redis
SET demo:otp:u42 "code-3" KEEPTTL
```

Lệnh với `KEEPTTL` chỉ có ý nghĩa nếu key vốn có TTL; nếu TTL đã bị xóa ở bước trước, nó không tự tạo lại thời hạn.

## 11. Áp dụng vào cache, session và rate limit

### 11.1. Cache sản phẩm: thời hạn trượt hay cố định?

Nếu cache sản phẩm cần sống 5 phút **từ lần ghi gần nhất**:

```redis
SET shop:cache:product:p104 '{"id":"p104"}' EX 300
```

Nếu chỉ muốn kéo dài TTL của một key cache **vẫn còn tồn tại**, có thể dùng:

```redis
EXPIRE shop:cache:product:p104 300 XX
```

Tuy nhiên, gia hạn mỗi lần đọc tạo ra cache dạng *sliding expiration*, có thể giữ một giá trị cũ rất lâu nếu nó liên tục được truy cập. Khi cần giới hạn tuổi dữ liệu tối đa, sử dụng deadline tuyệt đối hoặc kiểm soát thời điểm nguồn dữ liệu được làm mới; không mặc định gia hạn mọi lần đọc.

### 11.2. Session: hết hạn do không hoạt động

Một session có thể dùng TTL theo thời gian không hoạt động:

```redis
SET shop:session:s_8fa "authenticated" EX 1800
EXPIRE shop:session:s_8fa 1800 XX
```

Mỗi lần hoạt động hợp lệ, ứng dụng có thể gia hạn TTL. Nhưng xác thực và thu hồi quyền vẫn phải được áp dụng: key còn tồn tại không tự chứng minh rằng request hiện tại được phép. Khi yêu cầu thời hạn tuyệt đối (ví dụ phiên tối đa tám giờ), đặt và kiểm tra thêm mốc đó trong chính sách, không cho việc gia hạn vượt qua thời điểm chốt.

### 11.3. Rate limit: tránh reset cửa sổ mỗi request

Giả sử bộ đếm số lần đăng nhập không thành công cần kết thúc 60 giây sau **lần thử đầu tiên**:

```redis
INCR shop:rate-limit:login:actor:a91c
EXPIRE shop:rate-limit:login:actor:a91c 60 NX
```

Với Redis 7.0+, `NX` giúp những lần sau không đặt lại hạn khi key đã có TTL. Tuy nhiên **hai lệnh trên không nguyên tử với nhau** nếu gửi riêng lẻ: nếu ứng dụng chết sau `INCR` và trước `EXPIRE`, counter có thể bị bỏ lại không hạn sử dụng.

Khi cần bảo đảm đồng bộ việc tăng counter và gán TTL, có thể dùng Lua script chạy nguyên tử trên Redis hỗ trợ `EXPIRE ... NX`:

```lua
-- KEYS[1]: ten counter
-- ARGV[1]: thoi gian cua so (giay), vi du 60
local count = redis.call('INCR', KEYS[1])
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]), 'NX')
return count
```

Ứng dụng truyền `KEYS[1]` và `ARGV[1]` khi thực thi script. Đây chỉ là minh họa cách gắn TTL nguyên tử cho **một key**; giới hạn tốc độ chính xác còn cần chính sách cửa sổ, giới hạn số lần, xử lý failover và thiết kế chống lạm dụng phù hợp. Nếu Redis cũ hơn 7.0, cần thay đổi cách khởi tạo TTL trong script.

### 11.4. Deadline dùng chung: đợt khuyến mãi

Nếu nhiều key đều phải hết hạn tại một mốc đã được xác định:

```redis
EXPIREAT shop:promo:campaign:c21:detail 1893456000
EXPIREAT shop:promo:campaign:c21:stock 1893456000
```

Hai key có cùng deadline dù lệnh được gửi vào thời điểm hơi khác nhau. Nếu một key chưa tồn tại, `EXPIREAT` không tạo nó; ứng dụng phải tạo key trước hoặc ghi giá trị với expiration thích hợp.

## 12. Sử dụng thời gian chính xác trong Java

Trong module Redis, các ứng dụng Java thường xác định expiration từ `Duration` hoặc `Instant`. Nên chuyển đổi đơn vị một cách tường minh:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class RedisExpirationTimes {
    public static void main(String[] args) {
        // TTL tuong doi
        Duration cacheTtl = Duration.ofMinutes(5);
        long ttlSeconds = cacheTtl.getSeconds(); // EXPIRE: 300
        long ttlMillis = cacheTtl.toMillis();    // PEXPIRE: 300_000

        // Deadline tuyet doi
        Instant deadline = Instant.parse("2030-01-01T00:00:00Z");
        long epochSeconds = deadline.getEpochSecond(); // EXPIREAT
        long epochMillis = deadline.toEpochMilli();     // PEXPIREAT

        // Nghiep vu theo gio dia phuong Viet Nam
        ZonedDateTime localDeadline =
            ZonedDateTime.of(2029, 12, 31, 23, 59, 0, 0,
                             ZoneId.of("Asia/Ho_Chi_Minh"));
        long localToUnixSeconds = localDeadline.toEpochSecond();

        System.out.println(ttlSeconds);
        System.out.println(ttlMillis);
        System.out.println(epochSeconds);
        System.out.println(epochMillis);
        System.out.println(localToUnixSeconds);
    }
}
```

Trong client Redis (Lettuce, Jedis hoặc Spring Data Redis), dùng phương thức tương ứng với `expire`, `pexpire`, `expireAt` hoặc `pexpireAt` tùy API. **Không tự ép mili giây thành giây** bằng cách truyền nguyên số vào phương thức sai đơn vị; tên phương thức và kiểu tham số của thư viện cần được xác nhận theo phiên bản đang dùng.

Nếu chương trình cần tính “TTL còn lại đến cuối ngày”, có thể dùng `Duration.between(Instant.now(), deadline)`, sau đó kiểm tra kết quả dương trước khi đặt TTL. Với nhiều key cùng một deadline, truyền thẳng epoch timestamp qua `EXPIREAT`/`PEXPIREAT` thường dễ giữ tính nhất quán hơn.

## 13. Những lỗi thường gặp và cách khắc phục

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Truyền milliseconds vào `EXPIREAT` | Key có deadline xa bất thường | Dùng `getEpochSecond()` cho `EXPIREAT`, `toEpochMilli()` cho `PEXPIREAT` |
| Truyền Unix seconds vào `PEXPIREAT` | Key có thể bị xóa ngay vì timestamp thuộc quá khứ | Ghi rõ tên biến và kiểm tra mốc ISO 8601 |
| Đặt `EXPIRE` sau `SET` trong hai request độc lập | Nếu client lỗi giữa hai lệnh, key có thể tồn tại không TTL | Khi tạo key, ưu tiên `SET ... EX` hoặc `SET ... PX` |
| Gọi `EXPIRE` mỗi lần truy cập cache | Cache có thể được gia hạn mãi, dữ liệu cũ kéo dài | Chọn TTL cố định hoặc deadline cứng theo nghiệp vụ |
| Dùng `EXPIRE ... GT` với key chưa có TTL | Không được áp dụng vì TTL cũ được coi là vô hạn | Khởi tạo TTL trước; chọn điều kiện đúng |
| Dùng `EXPIRE ... XX` với key không TTL | Lệnh trả về `0`; dữ liệu vẫn tồn tại vĩnh viễn | Xác định trạng thái key và đường khởi tạo |
| Đổi `SET` mà không để ý TTL | TTL cũ bị xóa | `SET ... KEEPTTL` hoặc đặt lại thời hạn |
| Xem `-1` và `-2` là cùng một trạng thái | Che giấu key thiếu TTL hoặc cache miss | Phân biệt rõ “không TTL” và “không tồn tại” |
| Tin rằng TTL loại bỏ key đúng mili giây tuyệt đối | Logic nghiệp vụ phụ thuộc vào thời điểm dọn bộ nhớ | Kiểm tra deadline ở nơi cần tính đúng đắn |
| Dùng TTL làm cơ chế giới hạn truy cập/bảo mật duy nhất | Có thể tồn tại race condition hoặc điều kiện logic thiếu | Kết hợp xác thực, kiểm tra quyền và thao tác nguyên tử |

**Lưu ý vận hành:** số lượng key bị **expire** theo TTL khác với số key bị **evict** khi Redis cần giải phóng bộ nhớ theo cấu hình `maxmemory`. Khi phân tích dữ liệu mất sớm hoặc quá nhiều key tồn tại lâu, nên kiểm tra cả TTL, chính sách ghi đè và chỉ số thống kê tương ứng; không quy mọi lần biến mất của key cho EXPIRE.

## 14. Bài thực hành kiểm chứng bốn lệnh

Sử dụng một Redis môi trường học tập. Chỉ thao tác trên các key có prefix `demo:expiry:` để tránh ảnh hưởng dữ liệu khác.

### Bước 1: kiểm chứng EXPIRE và TTL

```redis
SET demo:expiry:seconds "A"
EXPIRE demo:expiry:seconds 120
TTL demo:expiry:seconds
```

Kỳ vọng: `EXPIRE` trả về `1`; `TTL` hiển thị số giây còn lại dương, xấp xỉ 120.

### Bước 2: kiểm chứng PEXPIRE và PTTL

```redis
SET demo:expiry:millis "B"
PEXPIRE demo:expiry:millis 45000
PTTL demo:expiry:millis
```

Kỳ vọng: TTL còn lại xấp xỉ 45.000 mili giây. Hãy diễn giải vì sao `TTL` cho cùng key không cung cấp phần lẻ mili giây.

### Bước 3: kiểm chứng EXPIREAT và PEXPIREAT

Vì các timestamp mẫu cố định có thể đã qua trong tương lai, hãy **tính hai timestamp còn ở tương lai** từ ngày hiện tại: một theo giây và một theo mili giây. Thay các placeholder bằng số nguyên của bạn:

```redis
SET demo:expiry:absolute-sec "C"
EXPIREAT demo:expiry:absolute-sec <future_epoch_seconds>
SET demo:expiry:absolute-ms "D"
PEXPIREAT demo:expiry:absolute-ms <future_epoch_millis>
TTL demo:expiry:absolute-sec
PTTL demo:expiry:absolute-ms
```

Placeholder chỉ để minh họa, không được gửi nguyên dấu `<`, `>` vào Redis CLI. So sánh hai kết quả; lý giải vì sao hai key có thể được gán cùng deadline nhưng TTL quan sát được chênh nhau do thời gian thực thi lệnh.

### Bước 4: kiểm chứng điều kiện (Redis 7.0 trở lên)

```redis
SET demo:expiry:conditional "E"
EXPIRE demo:expiry:conditional 60 NX
EXPIRE demo:expiry:conditional 120 NX
EXPIRE demo:expiry:conditional 120 GT
EXPIRE demo:expiry:conditional 30 LT
PTTL demo:expiry:conditional
```

Kỳ vọng: `NX` thứ hai không được áp dụng; `GT` có thể gia hạn; `LT` có thể rút ngắn. Quan sát mã trả về `1`/`0` và biến động `PTTL` thay vì chỉ dựa vào suy luận từ câu lệnh.

### Bước 5: kiểm chứng expiration không tồn tại và xóa ngay

```redis
EXPIRE demo:expiry:missing 10
SET demo:expiry:delete-now "F"
PEXPIRE demo:expiry:delete-now 0
EXISTS demo:expiry:delete-now
```

Kỳ vọng: `EXPIRE` trên key không tồn tại trả về `0`; `PEXPIRE` với thời hạn 0 làm key bị xóa; `EXISTS` sau đó trả về `0`.

## 15. Câu hỏi tự đánh giá và ghi nhớ

1. Nếu cần session sống thêm 30 phút từ **lần hoạt động hợp lệ**, dùng lệnh nào và có cần điều kiện gì để tránh vô tình tác động lên key không TTL?
2. Nếu tất cả key của đợt khuyến mãi phải hết hạn tại đúng một deadline theo giờ Việt Nam, làm sao chuyển thời điểm đó thành tham số cho `EXPIREAT`?
3. Vì sao `EXPIRE key 60 NX` không tương đương với `EXPIRE key 60` gọi lại sau mỗi request?
4. Khi `PTTL` trả về `-1`, có chắc key đã biến mất không?
5. Vì sao việc chỉ gọi `PEXPIRE` trên một lock không bảo đảm an toàn cho thao tác cập nhật dữ liệu dùng chung?
6. Khi `SET` cập nhật lại một key đã có TTL, cần làm gì để giữ deadline cũ?

**Kết luận áp dụng:** Hãy phân biệt rõ **khoảng thời gian** với **mốc thời điểm** và **giây** với **mili giây** trước khi chọn một trong bốn lệnh. Luôn xác định key có thực sự cần TTL hay không, thời hạn có được gia hạn không, các thao tác cập nhật có làm mất TTL không, và liệu cần điều kiện nguyên tử để tránh tranh chấp. Việc thiết kế thời hạn đúng giúp Redis vận hành cache, session, bộ đếm và dữ liệu tạm thời theo vòng đời dự kiến.
