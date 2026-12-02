# Điều kiện NX, XX, GT và LT khi đặt thời hạn

## 1. Đặt TTL có điều kiện giải quyết vấn đề gì?

Redis là hệ thống dữ liệu khóa–giá trị được dùng cho cache, phiên đăng nhập, bộ đếm, hàng đợi và nhiều trạng thái có vòng đời ngắn. Với các cấu trúc String, Hash, Set, Sorted Set và Streams, Redis cho phép gắn **thời điểm hết hạn** với một khóa. Khi thời điểm đó đã qua, khóa không còn được xem là hợp lệ và Redis có thể xóa khóa thông qua cơ chế hết hạn thụ động hoặc chủ động.

Đặt TTL đơn giản bằng `EXPIRE key seconds` dễ hiểu, nhưng có tình huống ứng dụng **chỉ muốn đặt TTL nếu chưa có**, **chỉ muốn thay TTL hiện có**, **chỉ gia hạn** hoặc **chỉ rút ngắn**. Nếu bỏ qua điều kiện, một lệnh đến muộn có thể vô tình thay đổi chính sách vòng đời của khóa.

Ví dụ: hai service cùng xử lý một phiên đăng nhập. Service A muốn tăng thời hạn hoạt động còn 20 phút; service B nhận tín hiệu khóa phiên và muốn rút thời hạn xuống 30 giây. Nếu cả hai chỉ gọi `EXPIRE` vô điều kiện, kết quả có thể phụ thuộc lệnh nào đến sau. Redis cung cấp các tùy chọn điều kiện để ứng dụng diễn đạt đúng quy tắc cập nhật thời hạn ngay trong **một lệnh nguyên tử trên server**.

Các tùy chọn trọng tâm:

| Tùy chọn | Ý nghĩa ngắn gọn | Câu hỏi cần trả lời |
|---|---|---|
| `NX` | Chỉ đặt thời hạn nếu khóa **chưa có thời hạn hết hạn** | Khóa đang tồn tại mà chưa có TTL phải không? |
| `XX` | Chỉ đặt thời hạn nếu khóa **đã có thời hạn hết hạn** | Khóa hiện có expiry phải không? |
| `GT` | Chỉ đặt nếu thời điểm hết hạn mới **muộn hơn** thời điểm hiện tại | Có thực sự gia hạn không? |
| `LT` | Chỉ đặt nếu thời điểm hết hạn mới **sớm hơn** thời điểm hiện tại | Có thực sự rút ngắn không? |

**Điểm dễ nhầm:** `NX` của `EXPIRE` **không** có nghĩa “chỉ khi khóa chưa tồn tại”. Nó có nghĩa “chỉ khi khóa **đã tồn tại nhưng chưa có expiry**”. Đây là sự khác biệt với `NX` của lệnh `SET`.

Bài này tập trung vào ngữ nghĩa và cách dùng bốn điều kiện khi đặt thời hạn. Những vấn đề liên quan như tính nguyên tử, đặt TTL lúc tạo khóa, Java client, replication và Redis Cluster được đề cập tại những nơi ảnh hưởng trực tiếp đến lựa chọn điều kiện.

## 2. Trạng thái TTL cần biết trước khi dùng NX, XX, GT, LT

Trên Redis, trạng thái thời hạn của một khóa có thể chia thành ba trường hợp:

~~~text
                 Khóa đang được tra cứu
                         |
                +--------+--------+
                |                 |
           Không tồn tại       Đang tồn tại
                |                 |
             TTL = -2       +-----+-----+
                            |           |
                        Có expiry   Không expiry
                            |           |
                        TTL >= 0     TTL = -1
~~~

Sử dụng các lệnh:

~~~redis
EXISTS key
TTL key
PTTL key
~~~

- `EXISTS` cho biết khóa có tồn tại tại thời điểm kiểm tra không.
- `TTL` trả thời gian còn lại tính bằng giây.
- `PTTL` trả thời gian còn lại tính bằng mili giây.
- `TTL`/`PTTL` trả `-1` nếu khóa tồn tại nhưng không có expiry.
- `TTL`/`PTTL` trả `-2` nếu khóa không tồn tại.

Khi Redis lưu TTL, về bản chất nó quản lý **mốc thời gian hết hạn tuyệt đối**, với độ phân giải mili giây trên các phiên bản hiện đại. `EXPIRE key 60` nghĩa là đặt một mốc hết hạn xấp xỉ 60 giây sau thời điểm Redis thực thi lệnh, không phải tạo một bộ đếm riêng ở ứng dụng.

### Tạo ba trạng thái trong redis-cli

Các ví dụ sau dành cho Redis thử nghiệm:

~~~redis
SET lab:expiry:persistent "A"
SET lab:expiry:volatile "B" EX 120

TTL lab:expiry:persistent
# (integer) -1

TTL lab:expiry:volatile
# Một số giây còn lại, gần 120

TTL lab:expiry:missing
# (integer) -2 nếu khóa chưa được tạo
~~~

Một số kết quả TTL thay đổi ngay khi chạy vì thời gian trôi qua. Khi cần so sánh chính xác theo mili giây, dùng `PTTL` và tránh kỳ vọng thời hạn luôn giữ nguyên giữa hai phép đo.

## 3. Cú pháp và phạm vi hỗ trợ phiên bản

Từ Redis **7.0**, các lệnh đặt thời hạn thông dụng hỗ trợ tùy chọn điều kiện:

~~~text
EXPIRE key seconds [NX | XX | GT | LT]
PEXPIRE key milliseconds [NX | XX | GT | LT]
EXPIREAT key unix-time-seconds [NX | XX | GT | LT]
PEXPIREAT key unix-time-milliseconds [NX | XX | GT | LT]
~~~

Trong đó:

- `EXPIRE` và `PEXPIRE` đặt thời hạn tương đối tính từ lúc lệnh được xử lý.
- `EXPIREAT` và `PEXPIREAT` đặt thời điểm hết hạn tuyệt đối theo Unix timestamp.
- `NX`, `XX`, `GT`, `LT` kiểm tra điều kiện trên **trạng thái expiry hiện có** trước khi thay đổi.
- Giá trị trả về thường là `1` nếu thao tác đặt thời hạn được thực hiện, `0` nếu không thực hiện được vì khóa không tồn tại hoặc không thỏa điều kiện.

Ví dụ:

~~~redis
EXPIRE lab:expiry:persistent 300 NX
PEXPIRE lab:expiry:volatile 120000 GT
~~~

Đối với Redis trước 7.0, các tùy chọn này không có sẵn dưới cùng cú pháp. Cần xác nhận phiên bản server; nếu nghiệp vụ thực sự cần cập nhật TTL có điều kiện trên phiên bản cũ, có thể dùng Lua script để kiểm tra và cập nhật trên server trong cùng một lần thực thi.

### Những tổ hợp tùy chọn hợp lệ

Trong Redis hỗ trợ các tùy chọn này, `NX` không kết hợp với `GT` hoặc `LT`; `GT` và `LT` cũng đối nghịch nhau nên không dùng chung. `XX` có thể kết hợp với `GT` hoặc `LT` khi muốn yêu cầu khóa **đã có expiry** trước khi so sánh mốc thời gian, ví dụ:

~~~redis
EXPIRE key 300 XX GT
EXPIRE key 30 XX LT
~~~

Không nên truyền đồng thời những điều kiện mâu thuẫn rồi hy vọng Redis tự chọn một ý nghĩa. Cú pháp và khả năng hỗ trợ của thư viện Java cũng phải khớp phiên bản Redis đang chạy.

## 4. NX: chỉ đặt thời hạn cho khóa chưa có expiry

**`EXPIRE key seconds NX`** thành công khi khóa **đã tồn tại và chưa có thời gian hết hạn**. Nếu khóa đã có TTL, nó giữ nguyên expiry cũ. Nếu khóa không tồn tại, Redis không tạo khóa mới.

~~~redis
SET lab:nx:profile "user-42"
TTL lab:nx:profile
# (integer) -1

EXPIRE lab:nx:profile 600 NX
# (integer) 1

TTL lab:nx:profile
# Gần 600

EXPIRE lab:nx:profile 60 NX
# (integer) 0

TTL lab:nx:profile
# Vẫn gần thời hạn trước; không bị đổi về 60
~~~

Thử với khóa không tồn tại:

~~~redis
EXPIRE lab:nx:missing 600 NX
# (integer) 0

EXISTS lab:nx:missing
# (integer) 0
~~~

Tình huống sử dụng: một khóa ban đầu được tạo qua lệnh khác, sau đó ứng dụng muốn **gắn TTL một lần** mà không vô tình kéo dài thời gian sống ở các lần xử lý tiếp theo.

### NX của EXPIRE khác NX của SET

| Lệnh | “NX” kiểm tra điều gì? | Khi nào dùng? |
|---|---|---|
| `SET key value NX EX 60` | **Khóa chưa tồn tại** | Chỉ tạo khóa mới và đặt TTL cùng lúc |
| `EXPIRE key 60 NX` | **Khóa tồn tại nhưng chưa có expiry** | Gắn TTL cho khóa hiện hữu chưa có hạn |

Ví dụ:

~~~redis
SET lab:nx:job "pending" NX EX 60
~~~

Nếu khóa chưa tồn tại, thao tác tạo giá trị **và** đặt TTL là một lệnh nguyên tử. Với bài toán “chỉ tạo khi chưa có”, dùng một lệnh `SET ... NX EX` phù hợp hơn chuỗi `EXISTS`, `SET`, `EXPIRE NX`.

**Không dùng `EXPIRE NX` để bảo vệ việc tạo khóa**: nó không làm cho lệnh tạo giá trị trước đó trở nên nguyên tử cùng thao tác TTL.

## 5. XX: chỉ thay thời hạn nếu khóa đã có expiry

**`EXPIRE key seconds XX`** thành công khi khóa tồn tại và **đã có thời hạn hết hạn**. Điều kiện này không so sánh hạn mới dài hơn hay ngắn hơn; nếu khóa đã có expiry, hạn mới có thể kéo dài hoặc rút ngắn.

~~~redis
SET lab:xx:session "active" EX 300

EXPIRE lab:xx:session 600 XX
# (integer) 1
# Phiên có thời hạn gần 600 giây kể từ lần gọi này

EXPIRE lab:xx:session 30 XX
# (integer) 1
# Phiên bị rút xuống gần 30 giây
~~~

Với khóa đang tồn tại nhưng không có TTL:

~~~redis
SET lab:xx:persistent "data"
TTL lab:xx:persistent
# (integer) -1

EXPIRE lab:xx:persistent 60 XX
# (integer) 0

TTL lab:xx:persistent
# (integer) -1
~~~

`XX` phù hợp khi ứng dụng chỉ muốn cập nhật các khóa đã thuộc chế độ “có hạn”, tránh vô tình đặt TTL cho dữ liệu được thiết kế tồn tại không giới hạn.

Tuy nhiên, `XX` **không bảo đảm chỉ gia hạn**. Hai tiến trình đều gọi `EXPIRE ... XX` với các thời lượng khác nhau vẫn có thể ghi đè thời hạn của nhau. Nếu chính sách yêu cầu “chỉ kéo dài”, phải dùng thêm điều kiện `GT` phù hợp.

## 6. GT: chỉ chấp nhận thời điểm hết hạn muộn hơn

**`EXPIRE key seconds GT`** cập nhật expiry khi mốc hết hạn mới **lớn hơn** mốc đang có. Mục tiêu là tránh lệnh đặt thời hạn ngắn làm rút ngắn một hạn dài hơn đã được thiết lập.

~~~redis
SET lab:gt:cache "value" EX 60

EXPIRE lab:gt:cache 180 GT
# (integer) 1
# Hạn mới muộn hơn hạn gần 60 giây trước đó

EXPIRE lab:gt:cache 30 GT
# (integer) 0
# Không được rút ngắn hạn về 30 giây
~~~

### Trường hợp đặc biệt: khóa không có expiry

Redis coi khóa **không có thời hạn hết hạn** như có thời hạn **vô hạn** khi xét `GT` và `LT`:

~~~redis
SET lab:gt:persistent "value"
TTL lab:gt:persistent
# (integer) -1

EXPIRE lab:gt:persistent 600 GT
# (integer) 0

TTL lab:gt:persistent
# (integer) -1
~~~

Vì một hạn hữu hạn không thể **muộn hơn vô hạn**, `GT` không thể đặt TTL lần đầu cho khóa đang không có expiry. Đây là lỗi thiết kế thường gặp khi code giả định “GT sẽ đặt thời hạn nếu khóa mới chưa có TTL”.

Nếu mong muốn “chỉ gia hạn khi khóa đang có hạn”, có thể viết rõ ý định bằng `EXPIRE key seconds XX GT` trên phiên bản hỗ trợ. `GT` riêng đã không gia hạn được khóa có expiry vô hạn; kết hợp `XX` có tác dụng làm rõ chính sách cho người đọc.

### So sánh thời điểm tuyệt đối, không chỉ so hai con số seconds

Ví dụ hai lệnh được thực thi ở hai thời điểm khác nhau:

~~~text
10:00:00   EXPIRE key 120  -> hạn khoảng 10:02:00
10:01:00   EXPIRE key 90 GT -> hạn khoảng 10:02:30; được chấp nhận
~~~

Mặc dù `90` nhỏ hơn `120`, **mốc hết hạn mới** vẫn muộn hơn vì lệnh sau được gọi trễ hơn một phút. Vì vậy, không được mô tả `GT` đơn giản là “seconds mới phải lớn hơn seconds từng truyền trước đó”.

Nếu nghiệp vụ có deadline tuyệt đối, dùng `EXPIREAT`/`PEXPIREAT` có thể làm quy tắc so sánh dễ diễn đạt và tránh việc mỗi client tự tính khoảng thời gian còn lại bằng đồng hồ riêng.

## 7. LT: chỉ chấp nhận thời điểm hết hạn sớm hơn

**`EXPIRE key seconds LT`** cập nhật expiry nếu mốc hết hạn mới **nhỏ hơn** mốc hiện có. Nó hữu ích khi muốn giảm thời gian giữ dữ liệu, ví dụ hạ hạn sống của một phiên có dấu hiệu rủi ro.

~~~redis
SET lab:lt:session "active" EX 600

EXPIRE lab:lt:session 60 LT
# (integer) 1
# Rút ngắn thời hạn

EXPIRE lab:lt:session 300 LT
# (integer) 0
# Không được gia hạn trở lại 300 giây
~~~

### LT trên khóa không có expiry

Vì khóa không có expiry được coi là có hạn **vô hạn**, một hạn hữu hạn là **sớm hơn**:

~~~redis
SET lab:lt:persistent "value"
TTL lab:lt:persistent
# (integer) -1

EXPIRE lab:lt:persistent 90 LT
# (integer) 1

TTL lab:lt:persistent
# Gần 90
~~~

Đây là khác biệt quan trọng với `XX`. Nếu quy tắc nghiệp vụ là **“chỉ rút ngắn TTL của khóa vốn đã có expiry; tuyệt đối không biến dữ liệu lâu dài thành dữ liệu sắp hết hạn”**, dùng:

~~~redis
EXPIRE lab:lt:persistent 30 XX LT
~~~

Lệnh này chỉ hợp lệ khi khóa đã có expiry; vì thế sau khi thử `SET` lại khóa không có TTL, nó sẽ trả `0`.

`LT` cũng phải so sánh theo **mốc thời gian hết hạn**, không phải đơn thuần “seconds mới có nhỏ hơn số giây đã truyền trước đó hay không”.

## 8. Ma trận kết quả: lựa chọn nào tác động lên trạng thái nào?

Giả sử muốn đặt một **hạn mới hữu hạn** và mốc đó hợp lệ. Các trường hợp điển hình:

| Trạng thái khóa trước lệnh | NX | XX | GT | LT |
|---|---:|---:|---:|---:|
| Không tồn tại | 0 | 0 | 0 | 0 |
| Tồn tại, **không có expiry** | 1 | 0 | 0 | 1 |
| Có expiry, hạn mới **muộn hơn** | 0 | 1 | 1 | 0 |
| Có expiry, hạn mới **sớm hơn** | 0 | 1 | 0 | 1 |
| Có expiry, hạn mới **bằng** hạn cũ | 0 | 1 | 0 | 0 |

`1` nghĩa là Redis chấp nhận áp dụng expiry; `0` là không áp dụng. Dòng “bằng” chủ yếu minh họa ngữ nghĩa so sánh nghiêm ngặt của `GT` và `LT`. Với `EXPIRE` tương đối, hai lệnh được gọi ở thời điểm khác nhau nên không thể dễ dàng tạo ra cùng một timestamp chính xác; `EXPIREAT` phù hợp hơn để thử trường hợp này.

Ba quy tắc cần nhớ:

1. **NX/XX** so sánh **có expiry hay không**.
2. **GT/LT** so sánh **mốc expiry mới với mốc expiry cũ**.
3. **Không có expiry được xem là vô hạn** khi xét GT/LT; do đó GT thất bại, LT có thể thành công trên khóa persistent.

### Cây quyết định ngắn

~~~mermaid
flowchart TD
    A["Khóa tồn tại?"] -->|Không| X["Không cập nhật: 0"]
    A -->|Có| B{"Đang có expiry?"}
    B -->|Không| C["NX: 1 • XX: 0 • GT: 0 • LT: 1"]
    B -->|Có| D{"So deadline mới với cũ"}
    D -->|Muộn hơn| E["GT: 1 • LT: 0"]
    D -->|Sớm hơn| F["GT: 0 • LT: 1"]
    D -->|Bằng nhau| G["GT: 0 • LT: 0"]
    D --> H["XX: 1 • NX: 0"]
~~~

Mọi kết quả trong sơ đồ giả định tham số hợp lệ, Redis hỗ trợ option, và không có lệnh khác can thiệp **trong chính một lệnh đặt expiry**. Giữa hai lần kiểm tra độc lập, trạng thái vẫn có thể thay đổi.

## 9. Thực hành kiểm tra từng điều kiện một cách có thể lặp lại

Nên dùng khóa riêng và khởi tạo lại ở đầu mỗi trường hợp, tránh thứ tự chạy các ví dụ làm thay đổi kết quả ngoài ý muốn.

### A. NX chỉ gắn TTL lần đầu

~~~redis
DEL lab:rule:nx
SET lab:rule:nx "v"
EXPIRE lab:rule:nx 300 NX
# (integer) 1
EXPIRE lab:rule:nx 30 NX
# (integer) 0
TTL lab:rule:nx
# Số giây còn lại gần 300, không phải gần 30
~~~

### B. XX chỉ áp dụng khi đã có expiry

~~~redis
DEL lab:rule:xx
SET lab:rule:xx "v"
EXPIRE lab:rule:xx 300 XX
# (integer) 0
EXPIRE lab:rule:xx 120
# (integer) 1
EXPIRE lab:rule:xx 300 XX
# (integer) 1
~~~

### C. GT chỉ gia hạn

~~~redis
DEL lab:rule:gt
SET lab:rule:gt "v" EX 60
EXPIRE lab:rule:gt 300 GT
# (integer) 1
EXPIRE lab:rule:gt 10 GT
# (integer) 0
~~~

### D. LT chỉ rút ngắn

~~~redis
DEL lab:rule:lt
SET lab:rule:lt "v" EX 300
EXPIRE lab:rule:lt 60 LT
# (integer) 1
EXPIRE lab:rule:lt 180 LT
# (integer) 0
~~~

### E. So sánh với mốc tuyệt đối

Một mốc Unix timestamp **trong tương lai** được truyền vào `EXPIREAT`:

~~~text
EXPIREAT lab:rule:deadline <deadline-A>
EXPIREAT lab:rule:deadline <deadline-B> GT
EXPIREAT lab:rule:deadline <deadline-C> LT
~~~

Trong đó:

- `deadline-B` phải muộn hơn `deadline-A` để `GT` chấp nhận.
- `deadline-C` phải sớm hơn hạn hiện có tại thời điểm gọi để `LT` chấp nhận.
- Không nên dùng timestamp mẫu đã nằm trong quá khứ, vì Redis có thể xóa khóa ngay.

Khi kiểm thử tự động, lấy thời gian từ nguồn đáng tin cậy hoặc dùng lệnh `TIME` trên server làm tham chiếu, rồi tính deadline tương lai. Nếu cần xác minh hai deadline **bằng nhau**, dùng cùng timestamp tương lai với `EXPIREAT`; `GT` và `LT` đều phải từ chối.

## 10. Ứng dụng thực tế: chính sách gia hạn phiên

Một phiên người dùng có thể được lưu dưới dạng String JSON hoặc Hash trong Redis:

~~~redis
SET session:user:42 "active" EX 900
~~~

Giả sử hoạt động hợp lệ của người dùng được phép kéo dài thời hạn, nhưng tuyệt đối không làm thời hạn **ngắn đi** do một request sử dụng cấu hình cũ. Khi đã có TTL, có thể dùng:

~~~redis
EXPIRE session:user:42 900 XX GT
~~~

Nếu thời hạn hiện có ngắn hơn mốc “900 giây kể từ hiện tại”, Redis sẽ gia hạn; nếu hạn hiện tại muộn hơn, Redis từ chối rút ngắn. Kết quả trả về có thể là `0` khi hạn được bảo toàn; **`0` không nhất thiết là lỗi**.

Tuy nhiên, chính sách này **không tự giới hạn tuổi thọ tuyệt đối** của phiên. Mỗi hoạt động có thể gia hạn tiếp. Với nghiệp vụ yêu cầu “tối đa 24 giờ kể từ lúc đăng nhập”, cần lưu **absolute deadline** và không cho gia hạn vượt deadline đó. Có thể tính mốc giới hạn ở phía server hoặc triển khai logic kiểm tra và cập nhật nguyên tử trong Lua/Redis Function.

Ngoài ra, một lệnh `EXPIRE ... GT` không kiểm tra danh tính người dùng hay token phiên. Nếu một phiên đã bị khóa vì lý do bảo mật, chính sách gia hạn không được dựa chỉ vào TTL; ứng dụng phải xác thực điều kiện nghiệp vụ tại cùng thời điểm cập nhật.

### Trường hợp thu hồi hoặc giới hạn phiên

Giả sử đội bảo mật muốn hạ hạn sống phiên từ 15 phút xuống tối đa 30 giây:

~~~redis
EXPIRE session:user:42 30 XX LT
~~~

`XX LT` chỉ rút ngắn khi khóa đang có expiry. Nhưng một request khác có thể tiếp tục dùng `GT` và gia hạn lại sau đó. Nếu mục tiêu là **thu hồi chắc chắn**, cần đặt trạng thái revoked hoặc xóa khóa bằng cơ chế nghiệp vụ phù hợp, đồng thời ngăn những request khác tái tạo/gia hạn phiên. Chỉ dùng `LT` chưa phải cơ chế revoke hoàn chỉnh.

## 11. Ứng dụng thực tế: cache, TTL cố định và TTL trượt

Chọn quy tắc TTL dựa vào mục tiêu của cache:

| Mô hình | Kỳ vọng vòng đời | Cách đặt thời hạn |
|---|---|---|
| Cache cố định từ lúc tạo | TTL không kéo dài khi có lần đọc mới | `SET key value EX seconds` khi tạo; hạn chế ghi đè TTL |
| Cache có gia hạn hoạt động | Truy cập/cập nhật hợp lệ có thể kéo dài | `EXPIRE ... GT` hoặc `XX GT` nếu khóa đang có expiry |
| Cache có thời hạn tối đa | Không vượt mốc tuyệt đối | Lưu deadline và giới hạn khi cập nhật, không chỉ dựa vào `GT` |
| Cache cần rút ngắn để làm mới sớm | Deadline mới phải sớm hơn | `EXPIRE ... LT` hoặc `XX LT` |
| Dữ liệu có thể cần xóa TTL | Tồn tại cho đến khi xóa chủ động | `PERSIST key`, sau khi kiểm tra quyền và mục tiêu nghiệp vụ |

### Không dùng GT/LT để sửa vấn đề mất TTL do SET

~~~redis
SET cache:product:42 "{\"price\":15000}" EX 300
SET cache:product:42 "{\"price\":16000}"
TTL cache:product:42
# (integer) -1
EXPIRE cache:product:42 300 GT
# (integer) 0 vì khóa không có expiry được coi là vô hạn
~~~

Mặc định `SET` ghi đè làm mất expiry trước đó. Nếu muốn giữ TTL cũ trên phiên bản Redis hỗ trợ, cân nhắc:

~~~redis
SET cache:product:42 "{\"price\":16000}" KEEPTTL
~~~

Hoặc đặt thời hạn mới trực tiếp bằng `SET ... EX/PX` nếu đó là chính sách cache. `HSET`, `HINCRBY` và các thao tác thay đổi cấu trúc dữ liệu tại chỗ thường giữ expiry hiện có, trong khi một số lệnh thay thế giá trị có ngữ nghĩa khác. Cần hiểu lệnh ghi đang dùng trước khi trông cậy vào GT/LT.

### Một TTL cho cả key, không phải từng field

Với Hash chứa một giỏ hàng:

~~~redis
HSET cart:user:42 sku:1 2 sku:2 3
EXPIRE cart:user:42 1800 NX
~~~

Ở ví dụ này, expiry áp dụng cho **toàn bộ khóa Hash**, không tự đặt TTL riêng cho từng field `sku:1` và `sku:2`. Các kiểu Set, Sorted Set và Streams cũng có vòng đời cấp khóa tương tự; chính sách retention bên trong Stream (trim/delete entry) là một vấn đề khác với TTL của cả Stream.

## 12. Ứng dụng thực tế: rate limiting và chỉ đặt TTL khi tạo cửa sổ

Một bộ đếm yêu cầu đơn giản dùng Redis:

~~~redis
INCR rate:user:42
EXPIRE rate:user:42 60 NX
~~~

Mục tiêu là giữ thời điểm hết hạn đầu tiên trong một cửa sổ cố định: những request sau tăng bộ đếm nhưng `EXPIRE ... NX` sẽ không kéo dài hạn đã có.

**Ranh giới quan trọng:** hai lệnh trên vẫn là **hai lệnh riêng biệt**. Nếu tiến trình chết sau `INCR` nhưng trước `EXPIRE ... NX`, khóa có thể bị bỏ lại không có TTL. `NX` bảo đảm có điều kiện **riêng thao tác đặt TTL**, không làm nguyên tử hóa cả cặp lệnh.

Với nghiệp vụ đòi hỏi bộ đếm và expiry được cập nhật trong một thao tác, có thể chạy Lua trên một Redis server:

~~~redis
EVAL "
local count = redis.call('INCR', KEYS[1])
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]), 'NX')
return count
" 1 rate:user:42 60
~~~

Script minh họa cho **Redis 7+**. Redis xử lý các lệnh trong Lua script liên tiếp mà không cho client khác xen vào giữa. Trên phiên bản cũ, có thể thay phần đặt expiry có điều kiện bằng logic phù hợp với phiên bản server.

Script này chỉ mô phỏng việc tăng bộ đếm và đặt TTL một lần. Một bộ rate limiter hoàn chỉnh còn cần kiểm tra ngưỡng, trả trạng thái cho request, xử lý burst, đồng hồ thời gian và số lần thử phù hợp. Với Redis Cluster, thao tác trong một script phải tuân theo giới hạn slot của những khóa được truy cập.

## 13. Tính nguyên tử: EXPIRE có điều kiện bảo đảm điều gì?

Mỗi lệnh `EXPIRE key seconds NX/XX/GT/LT` được Redis đánh giá và áp dụng trên server như một **đơn vị nguyên tử**. Nếu hai client cùng cập nhật expiry của một khóa, Redis xử lý từng lệnh theo thứ tự thực tế trên server; mỗi lệnh nhìn thấy trạng thái sau những lệnh đã chạy trước.

Ví dụ:

~~~text
Ban đầu: key có TTL khoảng 30 giây

Client A: EXPIRE key 120 GT
Client B: EXPIRE key 60 GT

Nếu A trước: A gia hạn lên 120; B không được rút xuống 60.
Nếu B trước: B gia hạn lên 60; A tiếp tục gia hạn lên 120.
~~~

Các lệnh `GT` đơn thuần làm deadline chỉ đi theo chiều **muộn hơn**, nếu không có tác nhân khác ghi đè/xóa khóa. Tương tự, `LT` chỉ thay deadline theo chiều **sớm hơn**. Điều này hữu ích trong hệ thống nhiều instance Java cùng cập nhật một khóa.

Tuy nhiên, điều kiện TTL **không tạo giao dịch nhiều lệnh**. Ví dụ:

~~~text
Client A: GET session:user:42  -> "active"
Client B: DEL session:user:42
Client C: SET session:user:42 "revoked" EX 60
Client A: EXPIRE session:user:42 900 GT
~~~

Client A có thể cập nhật TTL của **khóa đã được tái tạo** sau khi nó đọc trạng thái cũ. `GT` không kiểm tra giá trị hay người sở hữu khóa. Nếu cần “chỉ gia hạn khi giá trị vẫn là phiên hợp lệ với token X”, phải đặt so sánh giá trị cùng việc thay đổi TTL trong **một script hoặc thao tác nguyên tử phù hợp**.

### Cách gia hạn có kiểm tra token bằng Lua

~~~redis
EVAL "
local token = redis.call('GET', KEYS[1])
if token ~= ARGV[1] then
    return 0
end
return redis.call('EXPIRE', KEYS[1], tonumber(ARGV[2]), 'GT')
" 1 session:token:abc "expected-token" 900
~~~

Đoạn này giả định khóa là String và Redis 7+; trong ứng dụng thật, token phải đến từ logic xác thực đáng tin cậy. Script còn cần giới hạn deadline nghiệp vụ và xử lý trường hợp khóa hết hạn hoặc đã bị thay kiểu. Lua không tự rollback những thay đổi đã được thực hiện trước khi xảy ra lỗi runtime; hãy xác thực dữ liệu đầu vào trước các thao tác có thể thất bại.

## 14. Phân biệt với EXISTS, SET NX và PERSIST

Những tên tùy chọn giống nhau rất dễ gây hiểu nhầm:

| Công cụ | Câu hỏi/Thao tác | Có thay đổi giá trị? |
|---|---|---|
| `EXISTS key` | Khóa có tồn tại ngay lúc kiểm tra không? | Không |
| `TTL key` / `PTTL key` | Khóa còn bao lâu hoặc có expiry không? | Không |
| `EXPIRE key 60 NX` | Khóa có tồn tại **và chưa có expiry** để đặt hạn lần đầu không? | Không thay giá trị; có thể thay expiry |
| `EXPIRE key 60 XX` | Khóa đã có expiry để thay hạn không? | Không thay giá trị; có thể thay expiry |
| `EXPIRE key 60 GT` | Deadline mới có muộn hơn hạn hiện có không? | Không thay giá trị; có thể thay expiry |
| `EXPIRE key 60 LT` | Deadline mới có sớm hơn hạn hiện có không? | Không thay giá trị; có thể thay expiry |
| `SET key value NX EX 60` | Có thể tạo **khóa mới** cùng TTL không? | Có, nếu chưa tồn tại |
| `PERSIST key` | Có thể xóa expiry của khóa đang có hạn không? | Giữ giá trị, bỏ expiry |

Ví dụ sử dụng `PERSIST`:

~~~redis
SET lab:persist "v" EX 120
PERSIST lab:persist
# (integer) 1
TTL lab:persist
# (integer) -1

PERSIST lab:persist
# (integer) 0 vì không còn expiry để xóa
~~~

`PERSIST` cũng là một thay đổi vòng đời khóa. Trên dữ liệu quan trọng, bỏ expiry có thể khiến dữ liệu tồn tại dài hơn chính sách cho phép; không nên đưa lệnh này vào luồng tự sửa lỗi TTL mà không biết mục đích nghiệp vụ.

## 15. Kết quả 0 không đủ để biết chính xác lý do

Một lệnh như:

~~~redis
EXPIRE cache:item:42 300 GT
# (integer) 0
~~~

có nhiều nguyên nhân hợp lệ:

- Khóa không tồn tại.
- Khóa tồn tại nhưng không có expiry; Redis xem hạn hiện tại là vô hạn.
- Khóa đã có một deadline muộn hơn hoặc bằng deadline mới.
- Có thao tác khác đổi trạng thái khóa trước khi lệnh này được xử lý.

Đối với `XX`, `0` có thể nghĩa là khóa không tồn tại **hoặc** khóa đang persistent. Đối với `NX`, `0` có thể là khóa đã có expiry **hoặc** khóa không tồn tại. `EXPIRE` không trả kèm một mã lý do chi tiết.

Để chẩn đoán:

~~~redis
TYPE cache:item:42
EXISTS cache:item:42
PTTL cache:item:42
~~~

Nhưng lưu ý ba lệnh kiểm tra là **ba thời điểm khác nhau**, nên kết quả có thể thay đổi giữa các lệnh khi nhiều client cùng sửa khóa. Không dùng kết quả chẩn đoán đó thay cho một bước điều kiện nguyên tử trong luồng cập nhật quan trọng.

## 16. Deadline tuyệt đối với EXPIREAT và PEXPIREAT

Khi nghiệp vụ nói “phiên hết hạn đúng vào 23:59:59 UTC” hoặc “không bao giờ vượt quá thời điểm đóng chiến dịch”, một timestamp tuyệt đối thường trực quan hơn TTL tương đối.

~~~redis
EXPIREAT key <unix-seconds> GT
PEXPIREAT key <unix-milliseconds> LT
~~~

Ví dụ:

~~~text
Chiến dịch đóng tại deadline D.
  - Service ghi nhận sự kiện mới muốn gia hạn đến E:
      EXPIREAT campaign:42 E GT
  - Bộ phận quản trị cần rút hạn về D nếu sớm hơn:
      EXPIREAT campaign:42 D LT
~~~

Tương tự `EXPIRE`, điều kiện GT/LT ở đây so **mốc hết hạn tuyệt đối**. Với thời gian tuyệt đối, cần kiểm soát giá trị Unix timestamp và múi giờ ở tầng ứng dụng: Redis nhận mốc Unix time, không nhận một chuỗi ngày giờ ở múi giờ địa phương trong đối số lệnh.

### Cẩn trọng với mốc thời gian trong quá khứ

Gán expiry về thời điểm đã qua hoặc thời lượng không dương có thể khiến Redis xóa khóa ngay. Việc này khác với chờ TTL đếm dần đến 0.

Do đó, trước khi gửi lệnh:

1. Xác thực deadline được tính đúng đơn vị **giây hoặc mili giây**.
2. Kiểm tra deadline thuộc tương lai nếu mục tiêu là giữ khóa đến lúc đó.
3. Không lấy timestamp ví dụ cố định từ một tài liệu cũ rồi sử dụng thẳng trong môi trường thực.
4. Nếu có điều kiện nghiệp vụ quan trọng, thực hiện kiểm tra cùng thao tác cập nhật trong cơ chế nguyên tử.

**GT/LT không tự thay thế việc kiểm tra deadline hợp lệ.** Redis chỉ so sánh các mốc thời gian theo quy tắc được giao.

## 17. Java client: diễn đạt chính sách TTL rõ ràng

Một ứng dụng Java có thể dùng Lettuce để làm việc với Redis. Với Redis 7+, nếu thư viện client hỗ trợ các tùy chọn expiry, ưu tiên API được thư viện cung cấp để diễn đạt `NX`/`XX`/`GT`/`LT`. Tên lớp/phương thức tùy phiên bản Lettuce; nên kiểm tra dependency thật sự của dự án.

Để minh họa việc gửi một lệnh kiểm tra TTL có điều kiện mà không phụ thuộc tên builder của từng phiên bản, có thể sử dụng Lua script chạy phía server:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class ConditionalExpiryDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "lab:java:session";

            // Khởi tạo khóa có TTL cho bài thử Redis 7+.
            redis.setex(key, 60, "active");

            String script =
                "return redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]), ARGV[2])";

            Long extended = redis.eval(
                script,
                ScriptOutputType.INTEGER,
                new String[] {key},
                "300", "GT"
            );

            System.out.println("Extended? " + (extended == 1L));
            System.out.println("Remaining seconds: " + redis.ttl(key));
        } finally {
            client.shutdown();
        }
    }
}
~~~

Ví dụ giả định Redis lab cục bộ, không yêu cầu xác thực. Trong production, cần cấu hình ACL, TLS, chọn đúng Redis standalone/Cluster và quản lý vòng đời client. Với Redis Cluster, script chỉ được thao tác những khóa đáp ứng ràng buộc slot của cluster.

**Điểm quan trọng:** Java không nên triển khai quy tắc “đọc TTL rồi so sánh, sau đó đặt TTL” thành những lời gọi độc lập khi nhiều instance cùng sửa khóa:

~~~text
PTTL key
if requestedTtl > oldTtl:
    PEXPIRE key requestedTtl
~~~

Một client khác có thể thay TTL ở khoảng giữa. Dùng `PEXPIRE key requestedTtl GT` (Redis 7+) hoặc Lua tương thích để Redis đánh giá điều kiện và cập nhật cùng một lượt.

## 18. Cấu hình, hoạt động hệ thống và giới hạn của TTL

### TTL khác eviction

TTL làm khóa hết hạn theo thời gian. **Eviction** có thể loại bỏ khóa do áp lực bộ nhớ tùy chính sách `maxmemory-policy`, kể cả khi TTL chưa hết. Khi khóa biến mất, không thể chỉ nhìn `TTL -2` rồi kết luận “đã hết hạn tự nhiên”.

### Thời điểm xóa và keyspace notification

Redis có thể phát sự kiện về khóa hết hạn nếu cấu hình keyspace notifications. Nhưng event expired được phát khi Redis **xóa khóa đã hết hạn**, không có bảo đảm phát đúng mili giây khi deadline vừa tới. Keyspace notifications dùng Pub/Sub nên subscriber có thể bỏ lỡ sự kiện khi offline. Đừng dùng sự kiện hết hạn làm nguồn duy nhất kích hoạt một công việc không được phép mất.

### Persistence, replication và failover

Expiry metadata gắn với dữ liệu Redis và được xử lý theo các cơ chế persistence/replication tương ứng. Tuy nhiên, kết quả trả về `1` của `EXPIRE` chỉ xác nhận server xử lý lệnh, **không** bảo đảm mọi replica đã nhận thay đổi hay dữ liệu đã fsync xuống đĩa. Sau crash/failover, trạng thái có thể phụ thuộc thời điểm ghi được đồng bộ và chính sách lưu bền.

### Redis Cluster và một khóa

Lệnh đặt expiry cho một khóa không cần nhóm nhiều slot; client Cluster cần gửi đến node sở hữu slot của khóa. Nếu một Lua script phối hợp expiry với nhiều khóa, phải tuân theo giới hạn multi-key/slot. Dùng nhiều logical database để tách TTL theo ứng dụng cũng không phù hợp với Redis Cluster, vì Cluster chỉ hỗ trợ DB `0`.

### Chính sách nghiệp vụ không được suy từ TTL đơn thuần

TTL hữu ích cho cache và các tài nguyên có thời hạn, nhưng không được dùng như toàn bộ cơ chế xác thực, thu hồi token, khóa phân tán hay lịch xử lý đáng tin cậy. Các bài toán này còn cần kiểm tra quyền, trạng thái nghiệp vụ, idempotency, retry, đồng bộ với nguồn dữ liệu chính hoặc scheduler phù hợp.

## 19. Các lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `EXPIRE ... NX` trả `0` dù khóa tồn tại | Khóa **đã có expiry** | Kiểm tra `TTL`; nếu muốn cập nhật hạn hiện có, chọn `XX`/`GT`/`LT` phù hợp |
| `EXPIRE ... NX` không tạo được khóa | NX của EXPIRE không dùng để tạo khóa | Dùng `SET ... NX EX` khi muốn tạo khóa mới cùng hạn |
| `EXPIRE ... GT` trả `0` trên khóa persistent | Hạn không có expiry được coi là vô hạn | Dùng `NX` hoặc `EXPIRE` không điều kiện để đặt TTL lần đầu, nếu nghiệp vụ cho phép |
| `EXPIRE ... LT` bất ngờ đặt TTL cho dữ liệu lâu dài | Với GT/LT, hạn vô hạn lớn hơn mọi hạn hữu hạn | Dùng `XX LT` để chỉ rút ngắn khóa đã có expiry |
| `EXPIRE ... XX` có thể rút ngắn hạn | XX kiểm tra **có expiry**, không kiểm tra chiều thay đổi | Chọn `XX GT` nếu chỉ cho gia hạn |
| `EXPIRE ... GT` bị từ chối dù số seconds mới lớn hơn lần cũ | Hai lệnh chạy ở thời điểm khác nhau; deadline đang có thể đã muộn hơn | So sánh mốc hết hạn và thời gian gọi, dùng `EXPIREAT` khi cần deadline tuyệt đối |
| Lệnh với NX/XX/GT/LT báo sai cú pháp | Redis server trước 7.0 hoặc client không tương thích | Kiểm tra `INFO server`, dùng phiên bản phù hợp hoặc Lua |
| Khóa cache mất TTL sau cập nhật | `SET` mặc định xóa expiry cũ | Dùng `SET ... EX` hoặc `KEEPTTL` khi phù hợp |
| Đặt TTL thành công nhưng khóa vẫn biến mất sớm | Bị `DEL`, eviction, ghi đè, restart/failover hoặc rút hạn bởi client khác | Xem log ứng dụng, `INFO stats`, cấu hình persistence, luồng ghi/xóa |
| Khóa phiên vẫn được gia hạn sau khi “thu hồi” | Một client còn quyền thực thi `GT` hoặc tái tạo phiên | Dùng trạng thái revoke/token và thao tác kiểm tra nguyên tử, không chỉ rút TTL |
| Đọc TTL rồi đặt lại bằng Java vẫn có race | Hai lệnh không nguyên tử cùng nhau | Dùng `EXPIRE ... GT/LT` hoặc script phía server |

## 20. Bài tập áp dụng và câu hỏi tự kiểm tra

### Bài 1 — Điền kết quả

Giả sử Redis 7+, không có client khác cùng sửa các khóa thử:

~~~redis
SET lab:quiz:a "a"
EXPIRE lab:quiz:a 100 GT
EXPIRE lab:quiz:a 100 LT
TTL lab:quiz:a
~~~

**Hỏi:** hai lệnh `EXPIRE` trả gì, TTL cuối như thế nào?

**Đáp án:** `GT` trả `0` vì khóa chưa có expiry và được xem có hạn vô hạn; `LT` trả `1` vì một hạn hữu hạn sớm hơn vô hạn. TTL cuối gần 100 giây.

### Bài 2 — Chỉ gia hạn, không rút ngắn

~~~redis
SET lab:quiz:b "b" EX 180
EXPIRE lab:quiz:b 60 GT
EXPIRE lab:quiz:b 300 GT
~~~

**Đáp án:** lệnh đặt 60 giây trả `0`; lệnh đặt 300 giây trả `1`. Cần hiểu kết quả theo deadline tại thời điểm thực thi; trong trường hợp thử ngay như trên, hạn 300 giây chắc chắn muộn hơn hạn gần 180 giây.

### Bài 3 — Tránh biến khóa persistent thành volatile

Yêu cầu: “Chỉ giảm TTL của những khóa đang có expiry. Với khóa không có expiry, không thay đổi”.

**Chọn lệnh:**

~~~redis
EXPIRE lab:quiz:c 30 XX LT
~~~

Vì sao `LT` một mình chưa đủ? Vì khóa persistent được xem có deadline vô hạn và có thể bị gán 30 giây.

### Bài 4 — Xử lý khi phiên đang được hai service gia hạn

Service A muốn 300 giây, service B muốn 600 giây; mọi thao tác hợp lệ phải **không làm giảm** hạn đã có.

**Gợi ý:** sử dụng `EXPIRE key 300 GT` và `EXPIRE key 600 GT` hoặc phối hợp `XX GT` khi policy yêu cầu khóa đã có expiry. Giải thích vì sao điều kiện trên server an toàn hơn hai bước đọc `TTL` rồi gửi `EXPIRE` từ Java.

### Bài 5 — Phát hiện lỗi rate limiting

~~~redis
INCR rate:user:42
EXPIRE rate:user:42 60 NX
~~~

**Hỏi:** tại sao vẫn có thể tồn tại khóa không có TTL nếu client chết? Cách khắc phục là gì?

**Đáp án:** `INCR` và `EXPIRE` là hai lệnh độc lập. Client có thể dừng trước khi đặt expiry. Dùng Lua script/Redis Function để kết hợp cập nhật và đặt TTL trong một lần thực thi trên server.

### Bài 6 — Phân biệt EXPIRE với SET

~~~redis
SET lab:quiz:f "A" EX 60
SET lab:quiz:f "B"
EXPIRE lab:quiz:f 300 GT
TTL lab:quiz:f
~~~

**Kỳ vọng:** `SET` thứ hai làm mất TTL; `GT` trả `0`; `TTL` trả `-1`. Điều cần sửa là cách ghi cập nhật String hoặc cách khởi tạo expiry, không phải thay giá trị seconds của `GT`.

## 21. Checklist thiết kế trước khi đặt expiry có điều kiện

- [ ] Đã xác định Redis server và client có hỗ trợ các tùy chọn từ Redis 7.0 chưa?
- [ ] Khóa đang **không tồn tại**, **persistent** hay **volatile**? Logic có chấp nhận cả ba trường hợp không?
- [ ] Mục tiêu là đặt TTL lần đầu (`NX`), chỉ sửa TTL có sẵn (`XX`), chỉ gia hạn (`GT`) hay chỉ rút ngắn (`LT`)?
- [ ] Với `GT`/`LT`, đã xét đúng quy tắc **không có expiry = vô hạn** chưa?
- [ ] Có cần `XX LT` để tránh vô tình thêm TTL cho dữ liệu lâu dài không?
- [ ] Các service cùng sửa khóa có tuân thủ cùng một chính sách không?
- [ ] Có thao tác `SET`/`RENAME`/`DEL`, TTL khác hoặc eviction làm thay đổi vòng đời khóa ngoài luồng đang xét không?
- [ ] Nếu có điều kiện theo giá trị (token, phiên bản, người sở hữu), đã đặt điều kiện cùng thao tác cập nhật vào một đơn vị nguyên tử chưa?
- [ ] Nếu client chết giữa hai lệnh, khóa còn trạng thái hợp lệ không? Có cần Lua/Redis Function không?
- [ ] Nếu Redis restart/failover, yêu cầu về độ bền TTL và dữ liệu đã được xác định chưa?

## 22. Tổng kết

Các tùy chọn **`NX`, `XX`, `GT` và `LT`** giúp Redis kiểm tra điều kiện ngay khi đặt thời hạn cho một khóa: `NX` chỉ thêm expiry lần đầu, `XX` chỉ sửa khi expiry đã tồn tại, `GT` chỉ chuyển hạn sang thời điểm muộn hơn, còn `LT` chỉ chuyển hạn sang thời điểm sớm hơn. Quy tắc tinh tế nhất là **khóa không có expiry được xem có hạn vô hạn trong phép so sánh GT/LT**.

Khi thiết kế TTL cho cache, phiên đăng nhập, bộ đếm, rate limiter hoặc trạng thái dùng trong Java, cần xác định rõ dữ liệu được tạo khi nào, hạn có thể đổi theo chiều nào, ai được phép thay đổi và cách hệ thống phản ứng nếu khóa mất hoặc bị tái tạo. Điều kiện expiry trong **một lệnh** giúp giảm race condition khi nhiều client cùng cập nhật thời hạn, nhưng không tự thay thế giao dịch đa lệnh, kiểm tra quyền, lưu bền, replication hay các ràng buộc nghiệp vụ phức tạp.
