# Cơ chế hết hạn chủ động và hết hạn khi truy cập trong Redis

## 1. Vì sao Redis cần hai cơ chế hết hạn?

Redis lưu dữ liệu dạng khóa–giá trị, hỗ trợ String, Hash, Set, Sorted Set, Streams và nhiều cấu trúc khác. Trong cache, session, mã xác thực một lần hay dữ liệu tạm, mỗi khóa có thể được gắn **TTL (time to live)** để giới hạn thời gian tồn tại. Nhưng TTL đặt ra hai vấn đề khác nhau:

1. **Tính đúng đắn khi truy cập:** một khóa đã quá thời hạn không được trả về như dữ liệu còn hiệu lực.
2. **Thu hồi tài nguyên:** bộ nhớ của khóa hết hạn cần được giải phóng kể cả khi không có người dùng nào đọc khóa đó nữa.

Redis giải quyết bằng hai cơ chế bổ sung cho nhau:

- **Hết hạn khi truy cập (passive expiration / lazy expiration):** khi một thao tác đụng tới khóa đã hết hạn, Redis phát hiện thời hạn đã qua và xử lý khóa như không còn tồn tại.
- **Hết hạn chủ động (active expiration):** Redis định kỳ kiểm tra những khóa có thời hạn và xóa các khóa hết hạn ngay cả khi không ai truy cập.

Vì hai cơ chế này hoạt động đồng thời, việc một lệnh `GET` trả về `nil` không cho biết chắc khóa đã bị xóa từ trước bởi vòng quét chủ động hay vừa bị phát hiện hết hạn lúc truy cập. Đây là điểm cần hiểu khi thiết kế cache, theo dõi bộ nhớ và chẩn đoán hiệu năng.

**Mục tiêu học tập**

- Phân biệt thời điểm khóa **hết hiệu lực về mặt logic** và thời điểm Redis **thu hồi bộ nhớ**.
- Giải thích cơ chế hết hạn khi truy cập và cách Redis quét chủ động các khóa có TTL.
- Thao tác với `EXPIRE`, `PEXPIRE`, `TTL`, `PTTL`, `PERSIST` và `SET ... EX/PX`.
- Đọc các chỉ số quan sát liên quan tới expiration, phân biệt expiration với eviction.
- Vận dụng TTL khi thiết kế cache, session, ứng dụng Java và Redis có replication.

## 2. TTL được lưu và hiểu như thế nào?

Redis không bắt buộc mọi khóa đều có TTL. Khóa không có thời hạn sẽ tồn tại cho tới khi ứng dụng xóa, ghi đè, cơ chế eviction lựa chọn hoặc máy chủ mất dữ liệu vì nguyên nhân khác.

Với khóa có thời hạn, Redis lưu một **mốc thời gian hết hạn tuyệt đối** (độ chính xác mili giây) bên cạnh thông tin giá trị. Các lệnh như `EXPIRE key seconds` và `PEXPIRE key milliseconds` chuyển thời lượng được yêu cầu thành thời điểm hết hạn. Redis so sánh mốc này với đồng hồ hệ thống để xác định khóa còn hiệu lực hay không.

Ví dụ về diễn tiến thời gian (đơn vị chỉ để minh họa):

```text
12:00:00.000   SET cache:product:42 "A" EX 10
               └── Hạn hết hiệu lực = 12:00:10.000

12:00:04.000   GET cache:product:42  -> "A" (còn hiệu lực)
12:00:10.000   Đã tới hạn TTL
12:00:10.200   Không có ai đọc; bộ nhớ có thể chưa được thu hồi
12:00:11.000   GET cache:product:42  -> nil
               └── Do vòng quét chủ động đã xóa trước đó,
                   hoặc do kiểm tra hết hạn lúc GET.
```

Sự phân biệt rất quan trọng:

| Khái niệm | Ý nghĩa | Có bảo đảm diễn ra đúng tại mốc TTL không? |
| --- | --- | --- |
| **Hết hiệu lực logic** | Đồng hồ đã vượt hạn; thao tác đọc bình thường không được coi khóa là còn sống. | Thời hạn được xác định theo đồng hồ, nhưng Redis không cung cấp một lịch chạy callback thời gian thực chính xác tuyệt đối. |
| **Phát hiện khi truy cập** | Redis kiểm tra hạn khi một thao tác liên quan tới khóa. | Xảy ra khi đường xử lý truy cập thực hiện kiểm tra; có thể khóa đã được xóa từ trước. |
| **Thu hồi chủ động** | Vòng xử lý nền của server chọn và xóa các khóa đã quá hạn. | Có độ trễ tùy tải, số khóa có TTL và ngân sách CPU. |
| **Giải phóng bộ nhớ thực tế** | Bộ nhớ sử dụng bởi khóa được giải phóng hoặc đưa vào cơ chế thu hồi tương ứng. | Phụ thuộc cách xóa, cấu trúc giá trị, cấp phát bộ nhớ và cấu hình lazy freeing. |

TTL **không phải thời gian được làm mới tự động sau mỗi lần đọc**. Một khóa đặt `EX 30` vẫn có cùng hạn sau `GET`, trừ khi ứng dụng chủ động gia hạn bằng lệnh thích hợp. Nếu yêu cầu *sliding expiration* (gia hạn khi người dùng hoạt động), phải thiết kế thao tác gia hạn riêng và chấp nhận những tình huống tranh chấp có thể xảy ra.

## 3. Hết hạn khi truy cập: passive expiration

Khi xử lý một thao tác tra cứu khóa, Redis có thể đối chiếu thời điểm hết hạn của khóa với đồng hồ hiện tại. Nếu hạn đã qua, server xem khóa là không còn hiệu lực; trên primary, Redis có thể xóa khóa ngay trong đường xử lý này và trả kết quả phù hợp với một khóa không tồn tại.

```mermaid
flowchart TD
    A[Ứng dụng truy cập khóa] --> B{Khóa có tồn tại trong DB?}
    B -->|Không| E[Trả kết quả cho khóa không tồn tại]
    B -->|Có| C{Có TTL và đã quá hạn?}
    C -->|Không| D[Xử lý khóa còn hiệu lực]
    C -->|Có| F[Áp dụng xử lý hết hạn]
    F --> E
```

Ví dụ, trên Redis standalone thử nghiệm:

```redis
SET lab:passive "hello" EX 3
GET lab:passive
TTL lab:passive
```

Sau hơn ba giây thực tế, chạy:

```redis
GET lab:passive
EXISTS lab:passive
TTL lab:passive
```

Kết quả thông thường là `nil` cho `GET`, `0` cho `EXISTS` và `-2` cho `TTL`. Tuy nhiên, ví dụ này **không cô lập riêng passive expiration**, vì vòng hết hạn chủ động có thể đã dọn khóa trước khi lệnh `GET` được gửi.

**Ưu điểm:** Redis không cần duyệt mọi khóa liên tục; việc đọc giá trị đã quá hạn vẫn nhận ngữ nghĩa của một khóa không tồn tại. **Giới hạn:** một khóa hết hạn nhưng không bao giờ được truy cập có thể tiếp tục chiếm bộ nhớ cho đến khi vòng chủ động xử lý.

Một số câu lệnh khác ngoài `GET` cũng phải xét tính tồn tại/hết hạn của khóa. Khi chẩn đoán, nên tập trung vào ngữ nghĩa cuối cùng của lệnh, không giả định chỉ riêng `GET` mới kích hoạt kiểm tra.

## 4. Hết hạn chủ động: active expiration

Nếu chỉ kiểm tra khi truy cập, một cache có hàng triệu khóa hết hạn nhưng không được đọc lại có thể giữ bộ nhớ vô ích rất lâu. Vì vậy Redis chạy các chu kỳ xử lý hết hạn **chủ động** như một phần công việc định kỳ của server.

Ở mức khái niệm, quá trình gồm:

1. Chọn các khóa **có metadata thời hạn** từ cấu trúc quản lý expiration; không duyệt toàn bộ dữ liệu trên mỗi vòng.
2. Kiểm tra các hạn được chọn so với thời gian hiện tại.
3. Xóa những khóa đã quá hạn, cập nhật thống kê và tiếp tục khi vẫn còn ngân sách xử lý.
4. Dừng hoặc điều chỉnh cường độ kiểm tra để tránh chiếm quá nhiều CPU và trì hoãn phục vụ lệnh.
5. Lặp lại ở những chu kỳ kế tiếp; khóa chưa được kiểm tra sẽ được xử lý ở lần khác hoặc khi có truy cập.

```mermaid
flowchart TD
    A[Chu kỳ xử lý hết hạn] --> B[Chọn mẫu khóa có TTL]
    B --> C{Khóa đã quá hạn?}
    C -->|Có| D[Xóa và cập nhật thống kê]
    C -->|Không| E[Giữ nguyên]
    D --> F{Còn ngân sách xử lý?}
    E --> F
    F -->|Có| B
    F -->|Không| G[Kết thúc chu kỳ]
    G --> H[Chu kỳ tiếp theo]
```

Sơ đồ là mô hình học thuật: Redis có thuật toán và các vòng xử lý nhanh/chậm được tối ưu theo phiên bản, không chỉ một vòng lặp cố định như minh họa.

### Vì sao Redis không duyệt toàn bộ khóa theo từng mili giây?

Quét toàn bộ keyspace khi số khóa lớn sẽ tốn CPU, làm tăng độ trễ các thao tác đọc/ghi và khó mở rộng. Redis thay vào đó giữ metadata TTL riêng, sử dụng cách lấy mẫu/ưu tiên để phát hiện khóa đã hết hạn. Những bản Redis hiện đại có thêm kỹ thuật cải thiện lựa chọn khóa sắp hết hạn; từ Redis 6, thuật toán active expiration đã được tăng cường bằng **radix tree làm gợi ý** để hạn chế thời gian giữ các khóa đã hết hạn nhưng chưa bị xóa.

Không nên suy ra rằng mọi khóa sẽ được xóa vật lý chính xác tại mili giây hết hạn. Tốc độ thu hồi phụ thuộc số lượng khóa có TTL, tỷ lệ đã hết hạn, tải hệ thống, phiên bản Redis và ngân sách công việc dành cho expiration.

### Cấu hình ảnh hưởng chi phí CPU

Trong những bản Redis có hỗ trợ, `active-expire-effort` điều chỉnh nỗ lực dành cho việc hết hạn chủ động; giá trị phổ biến nằm trong khoảng **1–10**, mặc định thường là `1`. Tăng nỗ lực có thể giảm số khóa hết hạn chưa được dọn nhưng làm Redis dành thêm CPU cho công việc này.

Khi có quyền và đang làm việc trên môi trường thử nghiệm:

```redis
CONFIG GET active-expire-effort
CONFIG GET hz
```

`hz` ảnh hưởng nhịp xử lý định kỳ của server, nhưng không nên hiểu là mỗi lần đúng `1/hz` giây Redis sẽ kiểm tra toàn bộ các khóa TTL. Các tham số và cách triển khai có thể thay đổi theo bản Redis và nhà cung cấp dịch vụ. Không tăng cấu hình chỉ vì nhìn thấy khóa chưa dọn; cần đo tình trạng thực tế và độ trễ trước.

## 5. Passive và active kết hợp ra sao?

Hai cơ chế phục vụ hai mục tiêu khác nhau và cùng hoạt động trên dữ liệu có thời hạn.

| Tiêu chí | Hết hạn khi truy cập (passive) | Hết hạn chủ động (active) |
| --- | --- | --- |
| Kích hoạt | Thao tác đụng đến khóa và kiểm tra thời hạn. | Công việc định kỳ do Redis server thực hiện. |
| Cần có client truy cập khóa? | Có, đối với cơ chế này. | Không. |
| Phạm vi | Những khóa được thao tác truy cập. | Những khóa có TTL được chọn để kiểm tra. |
| Mục đích nổi bật | Trả ngữ nghĩa đúng cho dữ liệu đã hết hiệu lực. | Thu hồi bộ nhớ của khóa không còn được truy cập. |
| Chi phí | Một phần chi phí nằm trên đường xử lý lệnh. | Tiêu tốn ngân sách CPU của các chu kỳ expiration. |
| Hạn chế | Không dọn được khóa không ai đụng tới. | Không bảo đảm xóa mọi khóa đúng tức thời tại deadline. |

Ví dụ một hệ thống dùng Redis để cache kết quả tìm kiếm:

- `cache:search:q1` được truy cập liên tục. Khi TTL hết, lượt truy cập tiếp theo sẽ không nhận kết quả cũ; khóa có thể bị xóa qua passive expiration nếu chưa được dọn.
- `cache:search:q2` có TTL 60 giây rồi không ai truy cập nữa. Active expiration giúp dọn khóa này để trả lại bộ nhớ.
- Nếu số lượng lớn khóa cùng hết hạn vào một thời điểm, vòng chủ động phải chia công việc theo ngân sách. Các khóa đã hết hạn có thể chưa được thu hồi hết ngay, nhưng không nên được trả về như dữ liệu còn hiệu lực qua truy cập Redis thông thường.

**Kết luận kỹ thuật cần phân biệt:** TTL là quy tắc về **tính hợp lệ của dữ liệu**; active expiration là cơ chế Redis dùng để **dọn dữ liệu quá hạn**. Không dựa vào thời điểm thu hồi vật lý để hẹn thực hiện chính xác một hành động nghiệp vụ.

## 6. Thực hành với các lệnh TTL

### Đặt thời hạn bằng một lệnh ghi

```redis
SET lab:token:1 "abc" EX 60
SET lab:token:2 "xyz" PX 1500
```

`EX` nhận thời lượng bằng giây, `PX` bằng mili giây. Đặt giá trị và TTL trong cùng lệnh giúp tránh tình trạng lệnh ghi thành công nhưng thao tác gán TTL riêng sau đó bị lỗi hoặc ứng dụng bị dừng.

Các lệnh đặt thời hạn cho khóa đã tồn tại:

```redis
SET lab:session:42 "active"
EXPIRE lab:session:42 30
PTTL lab:session:42
PEXPIRE lab:session:42 2500
TTL lab:session:42
```

Redis còn hỗ trợ đặt mốc tuyệt đối bằng `EXPIREAT` (giây theo Unix epoch) hoặc `PEXPIREAT` (mili giây theo Unix epoch). Đây vẫn là cơ chế hết hạn Redis, không phải lịch callback đảm bảo được phát tại thời điểm đó.

### Đọc kết quả `TTL` và `PTTL`

| Giá trị trả về | Diễn giải |
| --- | --- |
| Số không âm | Thời gian còn lại: `TTL` tính giây, `PTTL` tính mili giây. |
| `-1` | Khóa tồn tại nhưng không có thời hạn hết hạn. |
| `-2` | Khóa không tồn tại, bao gồm trường hợp đã quá hạn. |

```redis
SET lab:permanent "value"
TTL lab:permanent
EXPIRE lab:permanent 20
PTTL lab:permanent
PERSIST lab:permanent
TTL lab:permanent
```

`PERSIST` bỏ thời hạn hiện có nhưng giữ nguyên giá trị khóa; sau đó `TTL` trở về `-1` nếu khóa vẫn tồn tại. Thời gian đo được giảm theo đồng hồ, nên kết quả không nhất thiết bằng đúng giá trị ban đầu.

### Ghi đè và cập nhật có giữ TTL hay không?

Các thao tác chỉnh sửa giá trị mà không thay thế toàn bộ khóa, chẳng hạn `INCR` trên String số hoặc `HSET` trên Hash, thông thường **giữ TTL hiện có** của khóa. Ngược lại, thao tác `SET key value` thông thường **xóa TTL cũ** khi ghi đè giá trị, trừ khi sử dụng tùy chọn giữ thời hạn `KEEPTTL` trên bản Redis hỗ trợ.

```redis
SET lab:counter 10 EX 60
INCR lab:counter
TTL lab:counter
SET lab:counter 20
TTL lab:counter
SET lab:counter 30 EX 60
SET lab:counter 40 KEEPTTL
TTL lab:counter
```

Nếu yêu cầu mọi phiên đăng nhập phải hết hạn, cần thiết kế nhất quán các đường ghi và cập nhật để không vô tình biến một session có TTL thành khóa tồn tại vô thời hạn.

Một số lệnh `EXPIRE` hỗ trợ các điều kiện như `NX`, `XX`, `GT`, `LT` trên Redis 7.0 trở lên. Các điều kiện này giúp tránh việc gia hạn hoặc thu ngắn thời hạn trái với quy tắc nghiệp vụ; luôn kiểm tra phiên bản máy chủ trước khi sử dụng.

## 7. Hết hạn khác gì với loại bỏ do thiếu bộ nhớ (eviction)?

**Expiration** xảy ra vì thời hạn của khóa đã đến. **Eviction** là cơ chế Redis lựa chọn khóa để giải phóng bộ nhớ khi chịu áp lực giới hạn `maxmemory` theo chính sách cấu hình.

| Thuộc tính | Expiration | Eviction |
| --- | --- | --- |
| Lý do | Khóa đã quá thời điểm hết hạn. | Redis cần xử lý giới hạn bộ nhớ theo chính sách. |
| Khóa bắt buộc có TTL? | Có, muốn tự hết hạn theo thời gian. | Tùy chính sách: `allkeys-*` có thể chọn khóa không có TTL; `volatile-*` chỉ xét khóa có TTL. |
| Có thể xảy ra khi bộ nhớ còn nhiều? | Có. | Thường liên quan áp lực `maxmemory`. |
| Khóa có thể mất trước TTL? | Không do expiration thuần túy. | Có, nếu khóa là ứng viên eviction. |
| Chỉ số quan sát | `expired_keys`. | `evicted_keys`. |

Ví dụ, một khóa cache có `EX 300` không được đảm bảo sẽ tồn tại đủ 300 giây nếu Redis đang dùng chính sách eviction cho phép đẩy khóa đó ra sớm. Trái lại, ngay cả với chính sách `noeviction`, những khóa đã hết thời hạn vẫn tiếp tục được xử lý hết hạn.

```redis
INFO stats
INFO memory
CONFIG GET maxmemory-policy
```

`CONFIG GET` có thể bị giới hạn quyền trên dịch vụ Redis quản lý. Khi phân tích cache miss, hãy đối chiếu `expired_keys` với `evicted_keys`, thay vì quy mọi khóa biến mất cho TTL.

## 8. Replication, persistence và thời điểm hết hạn

### Primary và replica

Khi Redis chạy replication, primary giữ vai trò quyết định việc xóa khóa do hết hạn và **truyền sự kiện xóa tương ứng tới replica** để chúng đồng bộ trạng thái. Replica kết nối với primary thường không tự xóa khóa theo chu trình expiration độc lập giống primary; tuy vậy nó có thể kiểm tra thời hạn logic để không trả giá trị đã hết hiệu lực trong một số tình huống đọc.

Điều này giúp giảm nguy cơ primary và replica tự ý xóa khóa theo những lịch khác nhau. Khi một replica được nâng lên thành primary, nó tiếp quản trách nhiệm xử lý expiration. Không dùng replication như một lịch bảo đảm thông báo đúng lúc TTL bằng 0.

```text
Ứng dụng ── SET session:42 ... EX 60 ──> Primary
                                              │
                                              ├── Truyền ghi + metadata TTL
                                              v
                                           Replica

Hết hạn trên primary ── xóa khóa ──> Truyền thao tác xóa tới replica
```

### RDB, AOF và đồng hồ hệ thống

Redis lưu thông tin thời hạn để khóa không vô tình trở thành vĩnh viễn sau khi dữ liệu được nạp lại từ RDB/AOF. Hạn tồn tại dưới dạng mốc thời gian tuyệt đối; khi nạp dữ liệu, khóa đã hết hạn không nên được khôi phục thành dữ liệu còn hiệu lực. Điều này cũng có nghĩa **đồng hồ máy chủ rất quan trọng**: thay đổi thời gian hệ thống hoặc di chuyển file dữ liệu sang máy có đồng hồ sai có thể ảnh hưởng mạnh đến thời điểm hết hạn.

Khi thiết kế hệ thống, cần đồng bộ đồng hồ qua cơ chế vận hành phù hợp, xác định chính sách khôi phục và kiểm thử những dữ liệu có TTL ngắn. TTL của khóa không phải nguồn đáng tin cậy duy nhất để thực thi nghĩa vụ pháp lý hoặc các nghiệp vụ cần độ chính xác thời gian tuyệt đối.

## 9. Quan sát và chẩn đoán hiệu năng expiration

### Các chỉ số nên theo dõi

```redis
INFO stats
INFO keyspace
INFO memory
```

| Nhóm chỉ số | Cách đọc | Lưu ý khi diễn giải |
| --- | --- | --- |
| `expired_keys` trong `INFO stats` | Tổng số khóa bị loại bỏ do hết hạn trong thời gian thống kê. | Là bộ đếm tích lũy, không phải số khóa vừa hết hạn trong một giây; cần tính chênh lệch giữa hai lần đo. |
| `evicted_keys` trong `INFO stats` | Số khóa bị loại bỏ do cơ chế eviction. | Phân biệt với expiration; có thể tăng trong lúc TTL vẫn còn. |
| `dbN:keys`, `dbN:expires`, `dbN:avg_ttl` trong `INFO keyspace` | Ước lượng quy mô keyspace, số khóa có TTL và thời gian sống trung bình theo DB. | Thống kê có thể thay đổi giữa các thời điểm và không thể hiện danh sách từng khóa. |
| `used_memory` trong `INFO memory` | Bộ nhớ Redis đang dùng. | Bộ nhớ còn phụ thuộc cấu trúc dữ liệu, phân mảnh, replication và nhiều thành phần khác. |
| Độ trễ/CPU của server | Dùng công cụ giám sát và tính năng latency phù hợp. | Cần đối chiếu với lưu lượng lệnh và tải chung, không suy từ một chỉ số TTL. |

Ví dụ lấy mẫu `expired_keys` tại hai thời điểm:

```text
t0: expired_keys = 50,000
t1: expired_keys = 53,000
Khoảng đo = 60 giây
Tốc độ trung bình ≈ (53,000 - 50,000) / 60 = 50 khóa/giây
```

Đây chỉ là tốc độ khóa **đã được xóa do hết hạn** trong khoảng đo. Không thể từ đó suy ra chính xác có bao nhiêu khóa vừa vượt qua mốc TTL, bao nhiêu được xóa bởi active hay passive, hoặc CPU đã tiêu tốn bao nhiêu.

### Keyspace notifications có thay thế bộ hẹn giờ không?

Redis có thể phát *keyspace notifications* cho sự kiện `expired` nếu được cấu hình, ví dụ thông qua nhóm sự kiện `Ex` trong `notify-keyspace-events`. Một subscriber có thể thấy khóa bị xóa vì hết hạn, nhưng sự kiện được phát **khi Redis thực sự xóa khóa**, nên có thể đến sau thời hạn TTL; đôi khi active expiration đã xóa trước khi ứng dụng đọc.

Thông báo dựa trên Pub/Sub không có lưu bền cho subscriber vắng mặt, do đó **không phù hợp để thay thế hàng đợi công việc bền vững hoặc scheduler** trong các nghiệp vụ cần xử lý chính xác một lần hay bảo đảm không bỏ sót. Nếu cần chạy tác vụ vào thời điểm định trước, nên dùng scheduler/queue với cơ chế xử lý trễ, retry và idempotency riêng; TTL chỉ có nhiệm vụ quản lý tính hợp lệ của khóa.

## 10. Các sai lầm phổ biến

| Hiện tượng hoặc suy luận | Vấn đề | Cách xử lý |
| --- | --- | --- |
| “Không có ai `GET`, khóa sẽ không bao giờ tự xóa.” | Bỏ qua active expiration. | Redis có vòng xử lý chủ động, dù có thể không thu hồi tức thì tại deadline. |
| “TTL = 0 nghĩa là đã có callback chính xác tại giây đó.” | Nhầm hạn logic với sự kiện xóa và thông báo. | Đừng dùng TTL như timer nghiệp vụ thời gian thực. |
| “Đặt `EX 60` xong cứ `GET` là TTL tự làm mới.” | `GET` không tự gia hạn TTL. | Nếu cần sliding expiration, thiết kế thao tác gia hạn rõ ràng. |
| “`SET` lên khóa có TTL vẫn giữ hạn cũ.” | `SET` thông thường xóa TTL trước đó khi ghi đè. | Dùng `KEEPTTL` nếu hỗ trợ và phù hợp, hoặc đặt lại TTL có chủ đích. |
| “Bộ nhớ còn cao sau giờ hết hạn nghĩa là Redis không hoạt động.” | Thu hồi chủ động có độ trễ; bộ cấp phát và cấu trúc dữ liệu còn ảnh hưởng memory. | Theo dõi chỉ số theo khoảng thời gian, workload, phiên bản và cấu hình. |
| “Mọi cache miss đều do TTL.” | Eviction, xóa thủ công, sai key, chọn sai DB, failover cũng có thể gây miss. | So sánh `expired_keys`, `evicted_keys` và đường truy cập ứng dụng. |
| “Chỉ cần tăng `active-expire-effort` lên tối đa.” | Có thể đổi chi phí CPU lấy tốc độ dọn, làm tăng độ trễ. | Đo trước và sau trong môi trường phù hợp, cân bằng CPU/latency. |
| “Sự kiện `expired` là lịch phát thông báo chắc chắn.” | Thời điểm dọn có thể trễ, Pub/Sub không lưu sự kiện bị lỡ. | Dùng queue/scheduler bền vững cho công việc nghiệp vụ. |

## 11. Thiết kế thực tế cho cache và session trong ứng dụng Java

**Cache sản phẩm:** giả sử ứng dụng Java nạp thông tin sản phẩm từ hệ thống gốc và muốn cache tối đa 5 phút. Dùng một lệnh đặt giá trị cùng TTL:

```redis
SET catalog:product:42 "{\"id\":42,\"name\":\"Book\"}" EX 300
```

Lần truy cập sau deadline trả về cache miss; ứng dụng phải tải lại và ghi cache mới. Nếu cần hạn chế nhiều request cùng tải lại khi cùng miss (*cache stampede*), hãy thiết kế thêm cơ chế đồng bộ hoặc làm mới sớm phù hợp. TTL đơn thuần không giải quyết được tranh chấp này.

**Session:** khóa session có thể được đặt thời hạn 30 phút:

```redis
SET auth:session:123 "opaque-session-value" EX 1800
```

Nếu chính sách yêu cầu phiên hết hạn sau 30 phút **không hoạt động**, thao tác hợp lệ khi người dùng còn hoạt động cần gia hạn TTL; nếu yêu cầu kết thúc không muộn hơn một mốc tuyệt đối, không được gia hạn vượt mốc đó. Không dùng riêng việc nhận sự kiện `expired` để quyết định cho phép hay từ chối request; mỗi request phải tự kiểm tra tính hợp lệ của phiên.

**Jedis/Lettuce:** nhiều client Java hỗ trợ trực tiếp các tùy chọn hết hạn của `SET`. Ví dụ thao tác đồng bộ bằng Lettuce (Redis standalone hoặc endpoint Redis tương thích, khi thư viện và kết nối đã được cấu hình):

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;

public class ExpiringCacheExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> conn = client.connect()) {
            String key = "catalog:product:42";
            conn.sync().set(key, "cached-value", SetArgs.Builder.ex(300));

            String cachedValue = conn.sync().get(key); // Có thể null sau khi hết hạn.
            Long remainingSeconds = conn.sync().ttl(key);
            System.out.println("value=" + cachedValue + ", ttl=" + remainingSeconds);
        } finally {
            client.shutdown();
        }
    }
}
```

Ví dụ minh họa API TTL; dự án thực tế cần cấu hình TLS, xác thực, connection pool và khả năng xử lý lỗi theo môi trường. Khi dùng Redis Cluster, client phải hỗ trợ định tuyến slot và topology; **active/passive expiration vẫn áp dụng cho khóa trên node chịu trách nhiệm**, không làm thay đổi nguyên tắc hash slot.

### Tránh mọi khóa hết hạn đúng cùng một thời điểm

Nếu tạo hàng trăm nghìn khóa cache với `EX 300` trong cùng một đợt, nhiều khóa có thể đồng loạt hết hạn sau 5 phút, khiến hàng loạt request tải lại dữ liệu. Hãy cân nhắc phân tán thời hạn một cách có giới hạn (*TTL jitter*) cho loại dữ liệu cho phép, ví dụ TTL trong khoảng 270–330 giây thay vì tất cả đúng 300 giây. Đây là **quyết định nghiệp vụ**, không áp dụng ngẫu nhiên cho token bảo mật hay các hạn bắt buộc phải chính xác. Jitter giúp dàn đều việc làm mới cache, nhưng không bảo đảm sẽ xóa khóa vật lý ngay tại mỗi deadline.

## 12. Bài thực hành và câu hỏi tự kiểm tra

### Thực hành A — Quan sát hạn logic

Trên Redis thử nghiệm, đặt một khóa có TTL ngắn:

```redis
SET lab:expire:a "A" PX 5000
PTTL lab:expire:a
GET lab:expire:a
```

Sau hơn 5 giây thực tế, gọi `GET`, `EXISTS`, `PTTL` và ghi nhận kết quả. Giải thích vì sao không thể xác định chỉ từ `GET` rằng khóa được dọn bằng passive hay active.

### Thực hành B — So sánh ghi đè và thay đổi giá trị

```redis
SET lab:expire:counter 1 EX 120
INCR lab:expire:counter
TTL lab:expire:counter
SET lab:expire:counter 5
TTL lab:expire:counter
EXPIRE lab:expire:counter 30
PERSIST lab:expire:counter
TTL lab:expire:counter
```

Giải thích khi nào kết quả là một số dương, khi nào là `-1`, và sự khác nhau giữa sửa giá trị và ghi đè khóa. Thử xóa khóa bằng `DEL lab:expire:counter`, sau đó kiểm tra `TTL` có `-2` hay không.

### Thực hành C — Đọc chỉ số

Lấy `INFO stats` và `INFO keyspace` ở hai thời điểm cách nhau một khoảng xác định. Tính chênh lệch `expired_keys` và `evicted_keys`; so sánh để nhận diện hai nguyên nhân mất khóa. Không cố dùng số liệu này để đo riêng tỷ lệ passive/active hoặc đánh giá CPU mà không có các số liệu khác.

### Câu hỏi tự đánh giá

1. Vì sao một khóa đã hết TTL vẫn có thể còn chiếm bộ nhớ trong một thời gian?
2. Passive expiration và active expiration được kích hoạt khác nhau thế nào?
3. Một khóa có `EX 60` được `GET` sau 30 giây. Redis có tự gia hạn thêm 60 giây không?
4. `TTL` trả `-1` và `-2` khác nhau thế nào? Lệnh nào bỏ TTL mà vẫn giữ giá trị?
5. Vì sao `SET key value` sau khi `EXPIRE key 30` có thể làm mất TTL?
6. Vì sao khóa có TTL 300 giây có thể bị loại bỏ trước 300 giây trên máy chủ có áp lực bộ nhớ?
7. Vì sao không nên dùng keyspace notification `expired` làm hệ thống nhắc việc phải chạy chính xác một lần?
8. Khi tăng `active-expire-effort`, cần theo dõi thêm chỉ số vận hành nào để đánh giá tác động?

## 13. Tổng kết

Redis dùng **passive expiration** để xử lý các khóa hết hạn trong lúc truy cập và **active expiration** để chủ động thu hồi các khóa đã quá hạn dù không được đọc lại. Hai cơ chế kết hợp nhằm vừa bảo đảm dữ liệu quá hạn không còn được sử dụng như dữ liệu hợp lệ, vừa giảm bộ nhớ bị giữ bởi dữ liệu không dùng nữa.

Khi thiết kế cache, session và ứng dụng Java, cần đặt TTL theo đúng nghiệp vụ, hiểu `SET` có thể xóa hạn cũ, phân biệt `expired_keys` với `evicted_keys`, và không dùng thời điểm xóa vật lý hay thông báo `expired` làm bộ hẹn giờ thời gian thực. Theo dõi CPU, độ trễ và phân bố TTL giúp lựa chọn cấu hình expiration phù hợp với tải của từng Redis deployment.
