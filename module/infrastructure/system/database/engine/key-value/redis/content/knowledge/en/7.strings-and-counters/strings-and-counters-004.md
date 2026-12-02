# SET NX và SET XX trong khởi tạo hoặc cập nhật

## 1. Bài toán: chỉ tạo khi chưa có, chỉ cập nhật khi đã có

Redis là hệ thống dữ liệu khóa–giá trị hỗ trợ String, Hash, Set, Sorted Set, Streams, TTL, lưu bền, replication và clustering. Trong nhóm **Chuỗi và bộ đếm**, lệnh **SET** đóng vai trò nền tảng để ghi một giá trị String vào một key. Khi nhiều ứng dụng Java hoặc nhiều tiến trình cùng thao tác, một lệnh SET thông thường có thể ghi đè trạng thái hiện có dù đó không phải điều người lập trình mong muốn.

Ví dụ, hai instance của dịch vụ cùng khởi tạo trạng thái đơn hàng:

~~~text
Instance A: nếu order:901:status chưa có thì ghi "created"
Instance B: nếu order:901:status chưa có thì ghi "created"
~~~

Nếu mỗi instance tự thực hiện GET để kiểm tra rồi SET để ghi, cả hai có thể cùng thấy key chưa tồn tại và cùng tiến hành ghi. Khoảng thời gian giữa **kiểm tra** và **ghi** là một race condition. Redis giải quyết đúng nhu cầu này ngay trong **một lệnh** bằng hai tùy chọn điều kiện:

- **SET key value NX**: chỉ ghi nếu key **chưa tồn tại** (*Not eXists*). Phù hợp thao tác khởi tạo có điều kiện.
- **SET key value XX**: chỉ ghi nếu key **đang tồn tại** (*eXists*). Phù hợp thao tác cập nhật có điều kiện, tránh vô tình tạo key mới.

Hai lựa chọn này kiểm tra sự tồn tại và ghi **nguyên tử ở phạm vi một lệnh Redis**: giữa điều kiện và hành động ghi của cùng một lệnh, một lệnh client khác không thể chen vào để đổi trạng thái trên cùng Redis server. Tuy nhiên, chúng không so sánh giá trị cũ và không tạo cơ chế giao dịch phân tán giữa nhiều key, nhiều master hay hệ lưu trữ khác.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Viết đúng cú pháp **SET NX**, **SET XX** và đọc phản hồi **OK** so với **null**.
2. Giải thích tính nguyên tử của điều kiện tồn tại và giới hạn của nó khi có nhiều writer.
3. Kết hợp NX/XX với **EX**, **PX**, **KEEPTTL**; nhận biết việc ghi SET có thể thay đổi TTL.
4. Chọn NX cho khởi tạo, XX cho cập nhật, INCR cho bộ đếm và cơ chế CAS/WATCH khi phải kiểm tra giá trị cũ.
5. Viết ví dụ Java Lettuce, kiểm tra cạnh tranh bằng redis-cli và tránh retry nguy hiểm sau timeout/failover.

## 2. Cú pháp và ý nghĩa từng tùy chọn

Hình thức lệnh SET hiện đại (những tùy chọn cụ thể cần đối chiếu phiên bản Redis đang triển khai):

~~~text
SET key value [NX | XX] [GET]
              [EX seconds | PX milliseconds |
               EXAT unix-time-seconds | PXAT unix-time-milliseconds |
               KEEPTTL]
~~~

Trong đó **NX** và **XX** là hai điều kiện thay thế nhau, không sử dụng đồng thời cho cùng một SET. Các lựa chọn thời hạn trong nhóm EX/PX/EXAT/PXAT/KEEPTTL cũng mang các ý nghĩa loại trừ nhau. Tùy chọn **GET** được Redis bổ sung ở các phiên bản mới hơn; bài này tập trung vào kết quả mặc định không có GET, và sẽ giải thích riêng điểm cần thận trọng khi sử dụng GET.

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **key** | Tên Redis key cần ghi | **cart:42:status** |
| **value** | Giá trị String được lưu dưới dạng bytes | **active**, **42**, dữ liệu JSON |
| **NX** | Chỉ ghi nếu key chưa tồn tại | **SET k v NX** |
| **XX** | Chỉ ghi nếu key đang tồn tại | **SET k v XX** |
| **EX seconds** | Đặt hạn dùng theo số giây dương | **EX 300** |
| **PX milliseconds** | Đặt hạn dùng theo mili giây dương | **PX 1500** |
| **EXAT / PXAT** | Đặt thời điểm hết hạn tuyệt đối theo Unix time | Dùng khi đã xác định mốc hết hạn |
| **KEEPTTL** | Giữ thời điểm hết hạn đã có nếu thao tác SET thực sự ghi | **SET k v XX KEEPTTL** |
| **GET** | Yêu cầu trả về giá trị String cũ thay vì phản hồi trạng thái thông thường | Phải phân biệt giá trị cũ với việc ghi có thành công hay không |

**Lưu ý kiểu dữ liệu:** Redis **SET** có thể ghi đè một key trước đó chứa Hash, List, Set hoặc kiểu khác, biến key thành String. Tùy chọn XX chỉ kiểm tra key có tồn tại, **không kiểm tra key hiện tại có phải String, có đúng phiên bản hay đúng chủ sở hữu hay không**. Do đó, trong ứng dụng có schema key cố định, cần đặt tên key rõ ràng và tránh để nhiều chức năng dùng cùng một tên key với các kiểu dữ liệu khác nhau.

## 3. SET NX: khởi tạo đúng một key nếu chưa tồn tại

### 3.1. Ví dụ cơ bản và phản hồi

Trên Redis dành cho học tập, thử:

~~~bash
redis-cli -p 6379 DEL lab:set:state
redis-cli -p 6379 SET lab:set:state initialized NX
redis-cli -p 6379 SET lab:set:state overwritten NX
redis-cli -p 6379 GET lab:set:state
~~~

Khi trước đó key không tồn tại, kết quả dự kiến là:

| Lệnh | Phản hồi | Trạng thái key |
| --- | --- | --- |
| **DEL lab:set:state** | Integer 0 hoặc 1 | Key bị xóa nếu tồn tại |
| **SET ... initialized NX** | **OK** | Giá trị mới **initialized** |
| **SET ... overwritten NX** | **null** (redis-cli thường hiển thị **(nil)**) | Vẫn là **initialized** |
| **GET lab:set:state** | **initialized** | Không thay đổi |

**Null không phải một Error reply**. Redis đã xử lý lệnh hợp lệ nhưng không ghi vì điều kiện NX không thỏa. Trong RESP2, phản hồi có thể là null bulk string; thư viện client Java thường ánh xạ thành **null**. Trong RESP3, null có kiểu riêng, nhưng ngữ nghĩa không đổi.

### 3.2. Vì sao NX đúng khi hai client khởi tạo đồng thời?

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis primary
    participant B as Client B
    A->>R: SET k value-A NX
    Note over R: Key chưa tồn tại
    R-->>A: OK
    B->>R: SET k value-B NX
    Note over R: Key đã tồn tại
    R-->>B: null
~~~

Ở một Redis primary đang hoạt động bình thường, hai lệnh SET NX trên **cùng key** được xử lý tuần tự. Nếu ban đầu key chưa có và không có thao tác xóa/hết hạn xen giữa, **chỉ một lệnh NX có thể ghi thành công**. Thứ tự thành công phụ thuộc lệnh nào được Redis xử lý trước, không phụ thuộc client nào tạo request trước theo đồng hồ ứng dụng.

Điều kiện “không có xóa/hết hạn xen giữa” quan trọng: nếu một key được tạo rồi bị xóa hoặc hết hạn, một NX sau đó **có thể lại thành công**. NX không có nghĩa key chỉ có thể được khởi tạo một lần trong toàn bộ vòng đời hệ thống.

### 3.3. Vì sao GET rồi SET không thay thế được NX?

~~~text
Client A                       Client B
GET key -> null
                               GET key -> null
SET key "A" -> OK
                               SET key "B" -> OK
Kết quả cuối: "B"
~~~

Hai client đều thấy key vắng mặt trước khi ghi. Dù mỗi lệnh GET/SET riêng lẻ là nguyên tử, **chuỗi hai lệnh không nguyên tử**. Thay bằng:

~~~text
Client A: SET key "A" NX
Client B: SET key "B" NX
~~~

Redis kiểm tra điều kiện và ghi trong một thao tác; một client nhận **OK**, client còn lại thường nhận **null** khi key vẫn tồn tại.

### 3.4. Khởi tạo có TTL phải thực hiện trong cùng lệnh

Một trường hợp phổ biến là tạo một token hoặc marker chỉ có hiệu lực trong khoảng thời gian hữu hạn:

~~~bash
redis-cli -p 6379 SET lab:signup:token:42 pending NX EX 600
redis-cli -p 6379 TTL lab:signup:token:42
~~~

Nếu key chưa có, Redis tạo String **pending** và gắn TTL 600 giây ngay trong một lệnh. Nếu key đã tồn tại, Redis không thay value và cũng **không đặt lại TTL** do điều kiện NX thất bại.

Tránh cách làm thành hai lệnh:

~~~text
SETNX lab:signup:token:42 pending
EXPIRE lab:signup:token:42 600
~~~

Giữa SETNX và EXPIRE, ứng dụng có thể bị crash hoặc mất mạng; key đã tạo nhưng không có TTL dự kiến. **SET ... NX EX** khắc phục khoảng trống nguyên tử giữa khởi tạo và gắn thời hạn. Nếu không cần TTL, SET NX đơn thuần vẫn hợp lệ.

### 3.5. Những điều NX không bảo đảm

- **Không xác nhận người tạo:** nếu NX trả null, key có thể do client khác tạo, hoặc do chính request trước đó của bạn đã chạy nhưng phản hồi bị mất.
- **Không bất biến:** client khác vẫn có thể dùng SET thông thường để ghi đè sau khi NX thành công.
- **Không kiểm tra value:** NX chỉ kiểm tra sự tồn tại. Nó không so sánh nội dung với một giá trị mong muốn.
- **Không phải duy nhất vĩnh viễn:** khi key hết hạn hoặc bị xóa, NX có thể thành công trở lại.
- **Không phải bảo đảm đồng thuận sau failover:** replication Redis thường bất đồng bộ, nên một ghi vừa được xác nhận trên primary có thể chưa đến replica được thăng cấp.

NX phù hợp **create-if-absent trên một Redis key**; tính đúng đắn nghiệp vụ lâu dài cần được đánh giá riêng.

## 4. SET XX: cập nhật chỉ khi key còn tồn tại

### 4.1. Ví dụ cơ bản

~~~bash
redis-cli -p 6379 DEL lab:set:profile-state
redis-cli -p 6379 SET lab:set:profile-state active XX
redis-cli -p 6379 GET lab:set:profile-state
redis-cli -p 6379 SET lab:set:profile-state pending
redis-cli -p 6379 SET lab:set:profile-state active XX
redis-cli -p 6379 GET lab:set:profile-state
~~~

Kết quả dự kiến:

| Bước | Phản hồi chính | Giải thích |
| --- | --- | --- |
| XX khi key chưa có | **null** | Không tạo key mới |
| GET khi key chưa có | **null** | Vẫn vắng mặt |
| SET không điều kiện | **OK** | Tạo String **pending** |
| XX khi key đang có | **OK** | Thay **pending** thành **active** |
| GET sau cùng | **active** | Đã cập nhật |

**XX không có nghĩa là “chỉ sửa value nếu value cũ bằng X”**. Nó chỉ có nghĩa là key **có tồn tại**. Một key đang chứa dữ liệu từ client khác cũng thỏa XX; lệnh có thể ghi đè dữ liệu đó.

### 4.2. Cập nhật nhưng không được tạo lại key đã hết hạn

Giả sử phiên đăng nhập có TTL và một sự kiện cập nhật trạng thái phiên đến muộn. Nếu dùng SET thông thường, ứng dụng vô tình tạo lại phiên đã bị xóa hoặc đã hết hạn. Dùng XX giúp từ chối ghi trong tình huống key không còn:

~~~bash
redis-cli -p 6379 SET lab:session:42 active EX 300
redis-cli -p 6379 SET lab:session:42 refreshed XX EX 300
~~~

Nếu phiên còn tồn tại tại lúc Redis xử lý lệnh XX, value thành **refreshed** và TTL trở thành 300 giây tính từ lần cập nhật. Nếu phiên đã bị xóa/hết hạn trước lúc đó, XX trả null và **không tạo lại phiên**.

Điều này phù hợp với một phần của yêu cầu “không hồi sinh key đã hết hạn”. Tuy nhiên, XX **không xác thực danh tính phiên, token hoặc quyền truy cập**: một session key còn tồn tại nhưng đã bị một tác nhân khác thay value vẫn được XX cập nhật. Với nghiệp vụ bảo mật, phải kiểm tra thêm điều kiện dựa trên phiên bản/token và chính sách xác thực ở tầng ứng dụng hoặc thao tác nguyên tử phù hợp.

### 4.3. XX không phải compare-and-swap

Giả sử hai writer cùng cập nhật một trạng thái:

~~~text
Key order:901:state = "created"

Client A: GET -> "created"
Client B: GET -> "created"
Client A: SET order:901:state "paid" XX  -> OK
Client B: SET order:901:state "cancelled" XX -> OK

Kết quả cuối = "cancelled"
~~~

Cả hai lệnh XX đều hợp lệ vì key tồn tại. Nếu yêu cầu chuyển trạng thái **chỉ khi giá trị vẫn là created**, phải dùng một cơ chế so sánh giá trị và cập nhật nguyên tử, chẳng hạn **WATCH/MULTI/EXEC** hoặc Lua script phù hợp, với key cùng slot trong Redis Cluster. Chỉ dùng XX có thể tạo **lost update** và cho phép chuyển trạng thái nghiệp vụ sai.

### 4.4. SET XX có thể thay thế kiểu dữ liệu

~~~bash
redis-cli -p 6379 DEL lab:set:type
redis-cli -p 6379 HSET lab:set:type name An
redis-cli -p 6379 TYPE lab:set:type
redis-cli -p 6379 SET lab:set:type text XX
redis-cli -p 6379 TYPE lab:set:type
~~~

Trước XX, key có kiểu **hash**; sau khi SET XX thành công, nó trở thành **string**. Đừng suy ra XX chỉ cập nhật nội dung String hiện có. Nếu một key bắt buộc là Hash, hãy dùng các lệnh Hash như HSET/HSETNX hoặc kiểm tra schema bằng cách thích hợp; tránh dùng cùng tên key cho nhiều kiểu dữ liệu.

## 5. Phản hồi của NX và XX: OK, null, lỗi

Không dùng tùy chọn GET, hành vi điển hình là:

| Key trước lệnh | Lệnh | Điều kiện | Phản hồi | Key sau lệnh |
| --- | --- | --- | --- | --- |
| Không có | **SET k A NX** | Đạt | **OK** | A |
| Có giá trị B | **SET k A NX** | Không đạt | **null** | Giữ B |
| Không có | **SET k A XX** | Không đạt | **null** | Vẫn không có |
| Có giá trị B | **SET k A XX** | Đạt | **OK** | A |
| Có Hash/List/Set | **SET k A XX** | Đạt vì key có tồn tại | **OK** | Thay bằng String A |
| Key vừa hết hạn trước khi lệnh được xử lý | **SET k A NX** | Thường đạt vì key được xem là không tồn tại | **OK** | A |
| Key vừa hết hạn trước khi lệnh được xử lý | **SET k A XX** | Không đạt | **null** | Không có |

Đặc biệt:

- **OK**: thao tác SET thực sự ghi thành công.
- **null**: điều kiện NX/XX không đạt; đây là **kết quả bình thường**, không phải exception.
- **ERR**, **OOM**, **NOAUTH**, **NOPERM**, **READONLY**, **MOVED/ASK**, timeout...: vấn đề cú pháp, quyền, tài nguyên, định tuyến hoặc kết nối; cần phân loại riêng.

**Một giá trị rỗng vẫn là key tồn tại.** Nếu key chứa chuỗi rỗng, số **0** dưới dạng chuỗi hoặc JSON **null** dưới dạng văn bản, NX vẫn không ghi; XX vẫn có thể ghi. Redis không tự hiểu giá trị “rỗng” có nghĩa key vắng mặt. Dùng **EXISTS**, **GET** và kiểu phản hồi đúng để phân biệt trường hợp nghiệp vụ.

### 5.1. Tùy chọn GET làm thay đổi ý nghĩa phản hồi

Các phiên bản Redis có hỗ trợ **SET ... GET** cho phép lấy **giá trị String cũ** cùng thao tác SET. Khi dùng GET, phản hồi không còn đơn thuần là nhãn **OK/null cho biết có ghi thành công hay không**. Một giá trị cũ trả về có thể là dữ liệu hợp lệ, và sự kết hợp điều kiện NX/XX với GET có chi tiết tương thích phụ thuộc phiên bản Redis.

Nếu ứng dụng chỉ cần biết **đã khởi tạo/đã cập nhật hay chưa**, hãy dùng **SET NX/XX không có GET** và kiểm tra **OK** so với **null**. Nếu cần đồng thời đọc giá trị cũ, đọc tài liệu phiên bản triển khai và kiểm thử chính xác tổ hợp GET + NX/XX; không quy đổi máy móc chuỗi cũ thành Boolean thành công. Khi key cũ mang kiểu không phải String, SET với GET còn có thể báo lỗi kiểu dữ liệu.

### 5.2. Thất bại do điều kiện khác thất bại do lệnh

~~~mermaid
flowchart TD
    A["SET key value NX hoặc XX"] --> B{"Nhận phản hồi hoàn chỉnh?"}
    B -- "Có" --> C{"Phản hồi?"}
    C -- "OK" --> D["Đã ghi String mới"]
    C -- "null" --> E["Không ghi: điều kiện không đạt"]
    C -- "Error reply" --> F["Phân tích lỗi Redis"]
    B -- "Không" --> G["Timeout/mất kết nối: kết quả chưa chắc chắn"]
~~~

Nếu client không đọc được phản hồi do timeout, không được coi nó tương đương với **null**. Lệnh có thể đã được server thực thi và phản hồi bị mất. Điều này đặc biệt quan trọng với NX dùng làm marker chống xử lý trùng hoặc XX dùng để cập nhật trạng thái quan trọng.

## 6. TTL, hết hạn và điều kiện ghi

### 6.1. SET thành công thường xóa TTL cũ nếu không nêu chính sách hạn dùng

Giả sử:

~~~bash
redis-cli -p 6379 SET lab:ttl:state pending EX 120
redis-cli -p 6379 TTL lab:ttl:state
redis-cli -p 6379 SET lab:ttl:state active XX
redis-cli -p 6379 TTL lab:ttl:state
~~~

Sau SET EX, TTL thường là số giây dương đang giảm. Sau **SET XX thành công nhưng không có EX/PX/KEEPTTL**, key thường **mất hạn dùng cũ** và TTL trả **-1** (key tồn tại nhưng không còn thời hạn). Đây là bẫy lớn khi cập nhật session, khóa tạm, cache hoặc các marker sống ngắn.

SET ghi giá trị mới là thao tác thay thế, nên mặc định loại bỏ TTL gắn với key trước đó. Nếu điều kiện NX/XX **không đạt**, Redis không thay value và **không sửa TTL**.

### 6.2. Ba chiến lược TTL khi cập nhật

| Mục tiêu | Lệnh | Tác động nếu điều kiện thành công |
| --- | --- | --- |
| Tạo key và TTL nếu chưa có | **SET k v NX EX 300** | Key mới có TTL 300 giây |
| Cập nhật key tồn tại và **làm mới** TTL | **SET k v XX EX 300** | Key mới giữ value v và TTL được tính lại từ thời điểm ghi |
| Cập nhật key tồn tại và **giữ nguyên** thời điểm hết hạn | **SET k v XX KEEPTTL** | Value thay đổi, TTL cũ tiếp tục đếm xuống |
| Cập nhật key tồn tại và **xóa hạn dùng** | **SET k v XX** | Value thay đổi, TTL thường trở thành -1 |
| Chỉ ghi khi chưa có, thời gian chính xác hơn | **SET k v NX PX 1500** | Ghi và đặt TTL 1.500 mili giây nếu key vắng mặt |

**KEEPTTL** chỉ có ý nghĩa khi lệnh thực sự ghi; nó không biến điều kiện XX thất bại thành thành công. **EX**, **PX**, **EXAT**, **PXAT** và **KEEPTTL** biểu diễn các chính sách hết hạn thay thế nhau. Khi cập nhật session, hãy quyết định rõ nên **gia hạn thời gian sử dụng (sliding expiration)** hay **giữ thời điểm hết hạn tuyệt đối** để tránh kéo dài phiên ngoài chính sách.

### 6.3. Key hết hạn được xem là không tồn tại

Redis có thể loại bỏ key hết hạn khi truy cập (passive expiration) hoặc trong các lượt kiểm tra định kỳ (active expiration). Bởi vậy, việc key chưa được dọn vật lý ngay tại thời điểm TTL đạt 0 không có nghĩa XX sẽ ghi thành công vào một key đã hết hạn. Redis áp dụng ngữ nghĩa hết hạn khi xử lý lệnh.

Đối với phép kiểm tra điều kiện:

- Key **đã hết hạn** tại thời điểm xử lý → thường được xem như **vắng mặt**: NX có thể ghi, XX từ chối.
- Key **còn hạn** → được xem là **tồn tại**: NX từ chối, XX có thể ghi.
- Key bị **DEL** hoặc xóa bởi chính sách eviction → lại là vắng mặt; NX có thể tạo mới.

Không dùng riêng trạng thái NX/XX làm đồng hồ chính xác tuyệt đối trong giao thức phối hợp nhiều hệ thống. Client có thể thấy TTL giảm giữa hai lệnh; việc kiểm tra và cập nhật dựa trên điều kiện nên gộp trong một thao tác Redis nếu cần tính nguyên tử.

### 6.4. Các giá trị TTL cần nhớ

~~~bash
redis-cli -p 6379 TTL lab:ttl:state
redis-cli -p 6379 PTTL lab:ttl:state
~~~

**TTL** trả số giây còn lại cho key đang có thời hạn, **-1** nếu key có nhưng không có TTL, **-2** nếu không có key. **PTTL** trả thời gian còn lại bằng mili giây. Đây là các giá trị trạng thái hợp lệ, không phải Redis Error reply.

## 7. Chọn đúng NX, XX hay lệnh khác cho từng nghiệp vụ

### 7.1. Khởi tạo giá trị mặc định một lần

Một ứng dụng có thể khởi tạo cài đặt mặc định cho một người dùng:

~~~bash
redis-cli -p 6379 SET user:42:theme light NX
~~~

Nếu key đã có, Redis giữ nguyên cài đặt của người dùng. Điều này an toàn hơn SET vô điều kiện khi nhiều instance ứng dụng cùng chạy bước khởi tạo. **NX chỉ bảo vệ một key cụ thể**; nếu một user có nhiều key mặc định cần được tạo cùng nhau như một tập bất biến, cần thiết kế transaction/script trên các key phù hợp hoặc dùng một cấu trúc dữ liệu có phạm vi hợp lý.

### 7.2. Cập nhật trạng thái chỉ khi đối tượng vẫn còn

~~~bash
redis-cli -p 6379 SET session:42:state active XX KEEPTTL
~~~

Lệnh này tránh tạo lại session đã biến mất và vẫn giữ hạn dùng cũ nếu key tồn tại. Tuy nhiên, XX chỉ kiểm tra **key có tồn tại**. Nó không kiểm tra người dùng có quyền thay đổi session, token hiện tại là token nào hay trạng thái chuyển đổi có hợp lệ. Những điều đó cần nằm trong logic nghiệp vụ và thao tác kiểm tra nguyên tử phù hợp.

### 7.3. Bộ đếm: dùng INCR, không dùng GET + SET XX

Một bộ đếm lượt xem không nên tăng bằng chuỗi:

~~~text
GET views
Tính toán trong Java: old + 1
SET views newValue XX
~~~

Nếu hai client cùng đọc old, cả hai có thể ghi newValue giống nhau và làm **mất một lần tăng**. Dùng:

~~~bash
redis-cli -p 6379 INCR page:views
redis-cli -p 6379 INCRBY page:views 5
~~~

INCR/INCRBY thực hiện thay đổi số nguyên nguyên tử ở mức một lệnh và trả **giá trị sau tăng**. INCR còn có quy tắc riêng cho key chưa tồn tại: coi giá trị ban đầu là 0, nên **INCR key** trên key vắng mặt tạo key với giá trị 1. Vì vậy, nếu mục tiêu chỉ là tăng bộ đếm từ 0, không cần dùng NX để tạo giá trị 0 trước.

Khi cần khởi tạo bộ đếm ở giá trị nền khác, có thể dùng **SET key baseline NX** rồi INCR, nhưng hãy cân nhắc thứ tự khởi tạo và tính đúng đắn khi nhiều worker cùng tăng. Nếu cần TTL cho bộ đếm, chính sách đặt TTL phải được xử lý như một phần của bài toán nguyên tử, tránh tách những thao tác nhạy cảm thành check-then-set.

### 7.4. Trường Hash: HSETNX khác SET NX

Nếu dữ liệu đang nằm trong một Redis Hash:

~~~text
HSETNX user:42:profile nickname An
~~~

HSETNX chỉ đặt **field nickname** khi field đó chưa tồn tại **trong Hash**, trong khi SET NX kiểm tra sự tồn tại của **toàn bộ key**. Chúng không thể thay thế trực tiếp cho nhau.

| Nhu cầu | Lệnh phù hợp | Điều kiện áp dụng |
| --- | --- | --- |
| Tạo String key nếu vắng mặt | **SET k v NX** | Key không tồn tại |
| Cập nhật String key nếu có | **SET k v XX** | Key tồn tại |
| Thêm một field Hash nếu field chưa có | **HSETNX hash field value** | Field chưa tồn tại trong Hash |
| Tăng bộ đếm nguyên tử | **INCR / INCRBY** | String chứa số nguyên hợp lệ hoặc key vắng mặt |
| Đặt nhiều key chỉ khi tất cả đều vắng | **MSETNX** | Cần xét giới hạn nhiều key/cùng slot trong Cluster |
| Đổi giá trị khi giá trị cũ còn đúng | **WATCH/MULTI/EXEC** hoặc script phù hợp | So sánh trạng thái cũ, không chỉ tồn tại |

**MSETNX** là một lệnh khác với SET NX: nó có thể đặt một nhóm key nếu **không key nào trong nhóm đã tồn tại**, nhưng giới hạn multi-key của Redis Cluster vẫn phải được tôn trọng. Nếu các key thuộc nhiều slot, không thể coi MSETNX là cơ chế transaction phân tán xuyên shard.

## 8. Cạnh tranh ghi: NX/XX không thay thế kiểm soát phiên bản

### 8.1. Last writer wins khi hai XX cùng thành công

Nếu key tồn tại, nhiều writer có thể lần lượt thực hiện SET XX:

~~~text
T0: status = "draft"
T1: Service A đọc status = "draft"
T2: Service B đọc status = "draft"
T3: A SET status "submitted" XX -> OK
T4: B SET status "cancelled" XX -> OK
T5: status = "cancelled"
~~~

Cả hai lệnh XX có tính nguyên tử riêng, nhưng **không có điều kiện version hoặc expected value** nên cập nhật sau ghi đè cập nhật trước. Muốn bảo vệ chuyển trạng thái **draft → submitted** chỉ khi draft vẫn còn đúng, cần **compare-and-set (CAS)**.

### 8.2. Ví dụ WATCH/MULTI/EXEC trên một connection

Trong Redis dành cho lab, mở một phiên redis-cli tương tác duy nhất:

~~~bash
redis-cli -p 6379
~~~

Gõ theo thứ tự:

~~~text
SET lab:cas:status draft EX 300
WATCH lab:cas:status
GET lab:cas:status
MULTI
SET lab:cas:status submitted XX KEEPTTL
EXEC
~~~

Ở một chương trình thực tế, ứng dụng cần **đọc kết quả GET**, so sánh với **draft** rồi **chỉ thực hiện MULTI/SET/EXEC nếu phù hợp**. Ví dụ terminal minh họa đường đi thành công khi chưa có client khác sửa key. Nếu một client khác thay đổi/xóa/hết hạn key được WATCH trong khoảng giữa WATCH và EXEC (theo các điều kiện của Redis/phiên bản đang dùng), EXEC có thể trả **null**, nghĩa là transaction bị hủy vì điều kiện optimistic concurrency không còn thỏa. Ứng dụng phải đọc lại giá trị, quyết định retry giới hạn hoặc trả xung đột.

Đặc biệt:

- **QUEUED** của lệnh trong MULTI mới cho biết lệnh đã được xếp hàng, chưa phải cập nhật thành công.
- **EXEC** cần được kiểm tra: mảng kết quả khi transaction chạy, hoặc tín hiệu abort khi WATCH phát hiện xung đột.
- **WATCH** phải thực hiện trên **cùng connection** với transaction tương ứng; không tùy tiện chuyển connection từ pool giữa WATCH và EXEC.
- **KEEPTTL** giữ hạn dùng của key khi SET thành công, tránh vô tình chuyển session tạm thành key không hết hạn.
- Trong Redis Cluster, các key liên quan transaction phải tuân theo ràng buộc **cùng hash slot** và sử dụng client hỗ trợ cluster đúng cách.

### 8.3. Lua khi cần kiểm tra value rồi thay thế trong một thao tác

Trong một số nghiệp vụ, có thể dùng Lua script ngắn để so sánh **giá trị mong đợi** với giá trị hiện tại rồi chỉ SET nếu vẫn khớp:

~~~lua
-- KEYS[1]: key cần cập nhật
-- ARGV[1]: giá trị hiện tại mong đợi
-- ARGV[2]: giá trị mới
if redis.call('GET', KEYS[1]) ~= ARGV[1] then
    return 0
end
redis.call('SET', KEYS[1], ARGV[2], 'XX', 'KEEPTTL')
return 1
~~~

Script trả **1** khi đã kiểm tra và ghi thành công, **0** khi giá trị cũ không khớp hoặc key không tồn tại. Một script Redis chạy nguyên tử đối với các lệnh khác trên cùng server, nên tránh được khoảng trống giữa GET và SET. Script mẫu chỉ dùng cho một **String key** và phải được giới hạn công việc để không chặn event loop quá lâu. Trong Cluster, key được đưa qua KEYS đúng quy tắc slot; nếu script mở rộng nhiều key, phải xét các ràng buộc cluster.

**Lưu ý:** script mẫu là ví dụ minh họa CAS; nếu cần so sánh version thay vì so sánh toàn bộ String, ứng dụng có thể thiết kế một cấu trúc dữ liệu và script/transaction phù hợp hơn. Không giả định rằng String lớn hoặc JSON có thể được cập nhật an toàn theo từng field bằng SET XX.

## 9. SET NX trong marker chống trùng và khóa tạm

### 9.1. Marker xử lý một yêu cầu

Ví dụ có request ID **req-901** và một worker muốn đánh dấu đã nhận xử lý:

~~~bash
redis-cli -p 6379 SET "work:request:req-901" processing NX EX 600
~~~

Nếu trả **OK**, worker đã tạo marker mới. Nếu trả null, marker hiện có, nên worker phải quyết định dựa trên trạng thái nghiệp vụ thay vì tự khởi động thêm một tác vụ tương tự.

**Đây không tự động là bảo đảm exactly-once**. Chẳng hạn worker tạo marker rồi crash trước khi thực hiện tác vụ; các lần thử tiếp theo sẽ bị NX ngăn cho đến khi marker hết hạn. Nếu xử lý xong nhưng chưa đánh dấu hoàn tất ở nguồn dữ liệu bền vững, retry sau khi TTL hết có thể tạo tác dụng phụ trùng. Muốn bảo đảm nghiệp vụ cần chiến lược trạng thái, bền vững, retry và idempotency của chính tác vụ.

### 9.2. Khóa tạm dùng token và TTL

Mẫu thường gặp để **thử giành quyền sở hữu tạm thời**:

~~~bash
redis-cli -p 6379 SET "lock:invoice:901" "owner-token-unique" NX PX 30000
~~~

NX bảo đảm một lần tạo key thắng tại thời điểm đó; PX giúp khóa tự hết hạn nếu owner crash. Nhưng vẫn có những rủi ro:

- Worker xử lý quá lâu, khóa hết hạn; worker khác có thể giành được trong khi worker cũ vẫn chạy.
- Không được **DEL lock** vô điều kiện khi kết thúc: nếu token cũ đã hết hạn và lock mới thuộc worker khác, DEL có thể xóa nhầm khóa của họ.
- Khi giải phóng, phải **so sánh token chủ sở hữu và xóa nguyên tử** (script/biện pháp tương ứng theo phiên bản); cần xem xét fencing token nếu tài nguyên bên ngoài phải chống hành động từ owner cũ.
- Redis failover/replication bất đồng bộ có thể làm thay đổi khả năng quan sát khóa; không coi mẫu đơn giản này là cam kết loại trừ lẫn nhau tuyệt đối trước mọi sự cố phân tán.

Với công việc quan trọng như ghi nhận thanh toán hay cập nhật hệ thống bên ngoài, khóa Redis cần nằm trong một thiết kế kiểm soát nhất quán lớn hơn. Đây là ví dụ sử dụng NX/TTL, không phải một thuật toán khóa phân tán hoàn chỉnh.

## 10. Java Lettuce: kiểm tra trạng thái trả về và TTL

Ví dụ dưới đây sử dụng **Lettuce** với một Redis instance lab có endpoint **127.0.0.1:6379**. Tùy phiên bản Lettuce và môi trường, cần dependency, TLS, xác thực, timeout và cấu hình serializer phù hợp.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisConditionalSetExample {
    private RedisConditionalSetExample() {}

    static boolean initializeIfMissing(
            RedisCommands<String, String> redis,
            String key,
            String value,
            long ttlSeconds) {
        String result = redis.set(key, value, new SetArgs().nx().ex(ttlSeconds));
        return "OK".equals(result);
    }

    static boolean updateIfExisting(
            RedisCommands<String, String> redis,
            String key,
            String value,
            long ttlSeconds) {
        String result = redis.set(key, value, new SetArgs().xx().ex(ttlSeconds));
        return "OK".equals(result);
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "lab:java:set:state";

            redis.del(key);

            boolean created = initializeIfMissing(redis, key, "new", 300);
            boolean createdAgain = initializeIfMissing(redis, key, "other", 300);
            boolean updated = updateIfExisting(redis, key, "active", 300);

            System.out.println("created=" + created);           // true
            System.out.println("createdAgain=" + createdAgain); // false
            System.out.println("updated=" + updated);           // true
            System.out.println("value=" + redis.get(key));      // active
            System.out.println("ttl=" + redis.ttl(key));        // đang đếm xuống

            redis.del(key);
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Diễn giải API:** phương thức SET của Lettuce thường trả String **"OK"** khi ghi thành công hoặc **null** khi điều kiện NX/XX không đạt. Phương thức bọc thành Boolean như trên chỉ phân biệt hai kết quả hợp lệ đó; lỗi mạng hoặc lỗi Redis sẽ được thư viện báo qua exception, **không** được tự quy đổi thành false.

Ví dụ dùng **SetArgs().nx().ex(...)** và **SetArgs().xx().ex(...)** để gộp điều kiện và TTL trong cùng request. Trong ứng dụng có nhiều worker, các giá trị created/updated chỉ mô tả kết quả tại thời điểm lệnh thực thi, không chứng minh rằng không có writer khác thay đổi key ngay sau đó.

### 10.1. Phân biệt ba nhánh ở tầng ứng dụng

~~~text
SET ... NX hoặc SET ... XX
        |
        +-- "OK"  -> Ghi thành công.
        |
        +-- null  -> Điều kiện không thỏa; xử lý nhánh nghiệp vụ thích hợp.
        |
        +-- exception / timeout / mất kết nối
                   -> Không có phản hồi thành công chắc chắn.
                      Phân tích lỗi, idempotency và chính sách retry.
~~~

Ví dụ một API tạo cấu hình mặc định:

| Kết quả của SET NX | Trả lời API có thể phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| OK | **Created** theo hợp đồng API | Ghi thành công tại Redis, còn phụ thuộc yêu cầu bền vững nghiệp vụ |
| null | **Already exists** hoặc đọc lại dữ liệu hiện có | Có thể do client khác tạo hoặc lần thử trước đã thành công |
| Timeout | **Unknown / retriable** theo thiết kế | Không coi timeout là thất bại chắc chắn hoặc key vắng mặt |

Không cần tự động trả cùng một mã HTTP cho mọi hệ thống: nghiệp vụ, idempotency và nguồn dữ liệu chính quyết định hợp đồng API.

### 10.2. Kết nối Cluster và ý nghĩa trên một key

Trong Redis Cluster, mỗi key thuộc một trong 16.384 hash slot. SET NX/XX vẫn là điều kiện nguyên tử cho **một key trên master đang sở hữu slot đó**. Dùng **RedisClusterClient** hoặc thư viện nhận biết Cluster để định tuyến và cập nhật topology sau MOVED/ASK. Nếu các thao tác sau đó cần nhiều key trong một transaction/script, phải thiết kế hash tag cho các key liên quan:

~~~text
cart:{user-42}:state
cart:{user-42}:version
~~~

Hai key có tag **user-42** cùng slot. Tuy nhiên, **một lần SET NX trên state không tự tạo/cập nhật key version nguyên tử**; nếu cần ràng buộc hai key, hãy dùng thao tác đa khóa phù hợp tại một slot hoặc mô hình dữ liệu khác.

### 10.3. Timeout, retry và failover

Khi ứng dụng timeout sau SET NX, lệnh có thể đã được Redis xử lý nhưng phản hồi bị mất. Retry cùng SET NX có thể trả null vì lần đầu đã tạo key; điều này **không chứng minh một client khác đã tạo**. Có thể đọc lại dữ liệu/marker có request ID hoặc dùng quy trình idempotent để phân biệt.

SET XX với một value cố định thường lặp lại được về mặt cú pháp nhưng **không phải luôn an toàn về nghiệp vụ**. Ví dụ XX lặp lại có thể ghi đè cập nhật mới hơn của client khác, thay đổi TTL lần nữa hoặc tái tạo một trạng thái không mong muốn nếu key vừa được tạo lại. Vì vậy, retry phải có giới hạn và xem xét **phiên bản, request ID, quyền sở hữu và kỳ vọng trạng thái**.

Redis replication thông thường là bất đồng bộ: sau failover, replica được promote có thể chưa nhận một ghi mới nhất dù primary cũ đã trả OK. SET NX/XX không biến hệ thống thành kho dữ liệu nhất quán mạnh. Nếu không thể mất hoặc lặp một thao tác nghiệp vụ quan trọng, hãy xác định hệ lưu trữ có thẩm quyền, quy trình xác nhận và mục tiêu RPO/RTO.

## 11. Thực hành từng bước với redis-cli

Bài thực hành dùng Redis lab tại **127.0.0.1:6379** và các key có tiền tố **lab:set:**. Các lệnh minh họa có tác động ghi/xóa key, vì vậy chỉ chạy trên môi trường học tập hoặc namespace đã được phép dùng. Mỗi bước có kết quả mong đợi để bạn đối chiếu, không yêu cầu chạy script bên ngoài.

### Bước 1 — Khởi tạo bằng NX và kiểm tra không ghi đè

~~~bash
redis-cli -p 6379 DEL lab:set:demo
redis-cli -p 6379 SET lab:set:demo alpha NX EX 120
redis-cli -p 6379 SET lab:set:demo beta NX EX 300
redis-cli -p 6379 GET lab:set:demo
redis-cli -p 6379 TTL lab:set:demo
~~~

Kỳ vọng:

1. NX lần đầu trả **OK** và key nhận giá trị **alpha**.
2. NX lần hai trả **(nil)** hoặc null theo cách hiển thị; không ghi giá trị **beta**.
3. GET vẫn là **alpha**; TTL vẫn đếm từ khoảng **120 giây**, không bị reset về 300 giây bởi lần NX không thành công.

Khi đã có key, điều kiện NX phụ thuộc **sự tồn tại**, không phụ thuộc value có bằng alpha hay không.

### Bước 2 — Cập nhật bằng XX và giữ nguyên TTL

~~~bash
redis-cli -p 6379 TTL lab:set:demo
redis-cli -p 6379 SET lab:set:demo gamma XX KEEPTTL
redis-cli -p 6379 GET lab:set:demo
redis-cli -p 6379 TTL lab:set:demo
~~~

Nếu key chưa hết hạn, SET XX KEEPTTL trả **OK**, giá trị trở thành **gamma**, TTL tiếp tục giảm thay vì được gia hạn. Nếu key đã hết hạn trước bước này, SET XX sẽ trả null; khi đó hãy thực hiện lại bước 1 để có key với TTL mới trước khi quan sát.

### Bước 3 — Cập nhật bằng XX nhưng vô tình loại bỏ TTL

~~~bash
redis-cli -p 6379 SET lab:set:demo delta XX
redis-cli -p 6379 GET lab:set:demo
redis-cli -p 6379 TTL lab:set:demo
~~~

Nếu key đang tồn tại, SET XX trả **OK**, value thành **delta**; TTL được thay bằng trạng thái **-1** vì lệnh không kèm thời hạn và không dùng KEEPTTL. Đây là minh chứng vì sao **đặt EX/PX hoặc KEEPTTL rõ ràng** quan trọng trong các workflow cập nhật.

### Bước 4 — XX không tạo lại key đã mất

~~~bash
redis-cli -p 6379 DEL lab:set:demo
redis-cli -p 6379 SET lab:set:demo resurrected XX EX 60
redis-cli -p 6379 GET lab:set:demo
redis-cli -p 6379 TTL lab:set:demo
~~~

XX trả null, GET trả null và TTL là **-2** vì key không tồn tại. Giá trị **resurrected** không được ghi.

### Bước 5 — Chuỗi rỗng vẫn được xem là tồn tại

~~~bash
redis-cli -p 6379 SET lab:set:empty ""
redis-cli -p 6379 EXISTS lab:set:empty
redis-cli -p 6379 SET lab:set:empty candidate NX
redis-cli -p 6379 SET lab:set:empty updated XX
redis-cli -p 6379 GET lab:set:empty
~~~

Kỳ vọng: EXISTS trả **1** vì key chứa chuỗi rỗng vẫn tồn tại. NX trả null, XX trả **OK** và GET sau cùng là **updated**. Không sử dụng phép kiểm tra “value không rỗng” để thay thế cho kiểm tra sự tồn tại của key.

### Bước 6 — Thấy rõ XX không kiểm tra kiểu dữ liệu

~~~bash
redis-cli -p 6379 HSET lab:set:kind name An
redis-cli -p 6379 TYPE lab:set:kind
redis-cli -p 6379 SET lab:set:kind converted XX
redis-cli -p 6379 TYPE lab:set:kind
redis-cli -p 6379 GET lab:set:kind
~~~

TYPE trước SET là **hash**, sau SET XX thành công là **string**. Lệnh không báo WRONGTYPE vì SET ghi đè key đã tồn tại. Nếu ứng dụng dùng Hash, phải lựa chọn lệnh Hash hoặc quy ước đặt tên key nhất quán.

### Bước 7 — Quan sát hai client tranh khởi tạo

Mở hai cửa sổ terminal, cùng kết nối Redis lab:

~~~bash
# Chỉ chạy một lần trước khi bắt đầu.
redis-cli -p 6379 DEL lab:set:race
~~~

Ở terminal A:

~~~bash
redis-cli -p 6379 SET lab:set:race "owner-A" NX EX 60
~~~

Ở terminal B:

~~~bash
redis-cli -p 6379 SET lab:set:race "owner-B" NX EX 60
~~~

Sau khi cả hai lệnh đã chạy, kiểm tra:

~~~bash
redis-cli -p 6379 GET lab:set:race
redis-cli -p 6379 TTL lab:set:race
~~~

Với key ban đầu vắng mặt và chưa bị hết hạn/xóa giữa các thao tác, chỉ một trong hai SET NX nhận **OK**. Kết quả **owner-A** hay **owner-B** phụ thuộc lệnh nào đến Redis và được xử lý trước. Nếu chạy thủ công theo thứ tự A rồi B, A thường thắng; muốn tạo cạnh tranh đồng thời thật sự cần môi trường thử nghiệm gửi hai yêu cầu gần nhau, nhưng ngữ nghĩa nguyên tử vẫn như nhau.

### Bước 8 — Dọn dữ liệu thử nghiệm

~~~bash
redis-cli -p 6379 DEL lab:set:demo lab:set:empty lab:set:kind lab:set:race
redis-cli -p 6379 DEL lab:set:state lab:set:profile-state lab:ttl:state
redis-cli -p 6379 DEL lab:signup:token:42 lab:session:42 lab:cas:status
~~~

Chỉ xóa các key lab bạn đã chủ động tạo. Nếu dùng key ví dụ không có tiền tố **lab:** trong môi trường thực hành riêng, quyết định dọn theo phạm vi dữ liệu bạn kiểm soát; tránh dùng FLUSHALL để dọn một bài học.

## 12. Phân biệt lỗi điều kiện, lỗi Redis và lỗi kết nối

Một hệ thống production không nên gom mọi kết quả khác **OK** thành cùng một thông báo “Redis thất bại”. Dưới đây là một số trường hợp điển hình:

| Phản hồi / triệu chứng | Bản chất | Cách xử lý ban đầu |
| --- | --- | --- |
| **null** từ SET NX | Key đã tồn tại khi điều kiện được xét | Đọc lại trạng thái/kiểm tra idempotency nếu cần |
| **null** từ SET XX | Key chưa tồn tại hoặc đã hết hạn | Không tạo lại ngoài ý muốn; tùy nghiệp vụ chọn nhánh not found |
| **ERR syntax error** | Cú pháp hoặc tổ hợp tùy chọn không hợp lệ | Sửa câu lệnh; không retry nguyên mẫu |
| **ERR invalid expire time in 'set' command** | Thời lượng hết hạn không hợp lệ | Kiểm tra đơn vị/tham số thời gian dương |
| **NOAUTH / NOPERM** | Chưa xác thực hoặc thiếu quyền | Sửa cấu hình xác thực/ACL và giới hạn quyền theo nhu cầu |
| **OOM** | Redis không thể thực hiện ghi do chính sách/tình trạng bộ nhớ | Kiểm tra maxmemory, eviction, kích thước key và tải |
| **READONLY** | Ghi nhầm replica chỉ đọc | Khám phá lại primary/master và định tuyến |
| **MOVED / ASK** trong Cluster | Slot thuộc node khác hoặc đang di chuyển | Dùng Cluster-aware client, xử lý topology/chuyển hướng |
| **Timeout / socket đóng** | Không nhận được phản hồi hoàn chỉnh | Xác định kết quả có thể đã xảy ra; áp dụng idempotency và retry có giới hạn |

Trong mã Java, việc Redis trả **null** cho NX/XX không thỏa là một **kết quả bình thường**. Lỗi xác thực, tài nguyên hoặc cú pháp có thể được chuyển thành exception do Redis client. Timeout phải được xử lý cẩn thận hơn vì client không biết chắc lệnh đã được áp dụng chưa.

### 12.1. Ghi log và metric gì?

Nên quan sát ở mức ứng dụng:

- Số lệnh **SET NX/XX** theo trạng thái: thành công, điều kiện không đạt, lỗi Redis, timeout.
- Độ trễ p50/p95/p99 của đường gọi Redis, cả thời gian chờ connection và thời gian chạy lệnh.
- Số lần retry, reconnect, lỗi topology và thất bại sau failover.
- Tỷ lệ key hết hạn bất thường hoặc TTL chuyển thành **-1** sau những đường cập nhật cần hạn dùng.
- Với marker/khóa tạm: tỷ lệ tranh chấp NX, thời gian giữ khóa và số lần công việc chạy trùng.

Không cần log toàn bộ value, token hoặc tên key chứa thông tin nhạy cảm. Có thể log tên lệnh, loại tài nguyên, request ID phù hợp và mã lỗi để điều tra mà không tiết lộ nội dung dữ liệu.

Ở phía Redis, các lệnh **INFO commandstats**, **SLOWLOG GET**, **INFO clients**, **INFO memory** và các chỉ số mạng/CPU giúp khoanh vùng độ trễ và lỗi tài nguyên. **SLOWLOG** phản ánh thời gian xử lý lệnh theo ngưỡng giám sát, không đại diện cho mọi thời gian chờ mạng hoặc connection pool của Java client.

## 13. Tóm tắt lựa chọn và các bẫy thường gặp

### 13.1. Bảng quyết định

| Câu hỏi nghiệp vụ | Cách tiếp cận | Điều phải kiểm tra |
| --- | --- | --- |
| Tạo một String nếu chưa tồn tại? | **SET key value NX** | Nếu key đã tồn tại, phản hồi null và không ghi |
| Tạo mới kèm TTL? | **SET key value NX EX/PX ...** | Điều kiện và TTL trong cùng một lệnh |
| Cập nhật nếu key đang còn? | **SET key value XX** | Mặc định có thể xóa TTL cũ |
| Cập nhật và gia hạn TTL? | **SET key value XX EX/PX ...** | Không tạo lại key đã hết hạn |
| Cập nhật nhưng giữ hạn cũ? | **SET key value XX KEEPTTL** | TTL tiếp tục đếm xuống |
| Tăng bộ đếm số nguyên? | **INCR / INCRBY** | Tránh GET + SET gây lost update |
| Chỉ tạo một field Hash? | **HSETNX** | Điều kiện áp dụng cho field, không phải toàn key |
| Cập nhật nếu value cũ đúng? | **WATCH/MULTI/EXEC** hoặc Lua CAS | Bảo vệ expected value/version, xử lý xung đột |
| Tạo marker chống trùng trong một thời hạn? | **SET ... NX EX/PX** cùng cơ chế idempotency | Không tự suy ra exactly-once |
| Khóa tạm? | **SET lock token NX PX ...** và giải phóng so sánh token nguyên tử | Hết hạn, owner cũ, failover và fencing |

### 13.2. Những khẳng định dễ sai

| Nhầm lẫn | Giải thích đúng |
| --- | --- |
| “NX làm key vĩnh viễn không thể ghi đè.” | NX chỉ bảo vệ chính lần SET đó; lệnh khác có thể sửa/xóa key về sau. |
| “NX trả null nghĩa là chắc chắn client khác tạo key.” | Lần thử trước của chính client có thể đã thành công nhưng mất phản hồi. |
| “XX chỉ cập nhật key có giá trị String.” | SET XX chỉ kiểm tra tồn tại, có thể ghi đè Hash/List/Set thành String. |
| “XX bảo vệ khỏi lost update.” | Hai writer XX trên cùng key đều có thể thành công, writer sau ghi đè writer trước. |
| “SET XX sẽ luôn giữ TTL đã có.” | SET thành công mặc định thường xóa TTL cũ nếu không có thời hạn/KEEPTTL. |
| “Dùng SETNX rồi EXPIRE tương đương SET NX EX.” | Hai lệnh riêng có cửa sổ crash ở giữa; SET NX EX là một thao tác nguyên tử. |
| “NX trả OK bảo đảm không bao giờ mất marker.” | Failover với replication bất đồng bộ hoặc mất dữ liệu vẫn có thể khiến marker biến mất. |
| “GET ra chuỗi rỗng tức key chưa có.” | Chuỗi rỗng vẫn là String value hợp lệ của một key tồn tại. |
| “NX/XX có thể dùng thay giao dịch nhiều key.” | Một SET chỉ điều kiện hóa một key; nhiều key cần cơ chế giao dịch/script phù hợp. |

### 13.3. Câu hỏi tự kiểm tra

1. Hai tiến trình cùng chạy **SET k A NX EX 60** và **SET k B NX EX 60** trên key ban đầu vắng mặt. Có thể cả hai cùng trả OK không, nếu không có xóa/hết hạn giữa hai lệnh?
2. Một key còn TTL 100 giây. Sau **SET k new XX**, TTL thường là bao nhiêu? Thay đổi ra sao với **KEEPTTL**?
3. Nếu GET k trả chuỗi rỗng, SET k v NX có ghi thành công không? Vì sao?
4. Nếu key đang là Hash, **SET k value XX** có nhất thiết trả WRONGTYPE không? Kiểu dữ liệu sau lệnh là gì?
5. Vì sao dùng GET rồi SET XX để tăng bộ đếm có thể làm mất lượt tăng? Nên dùng lệnh nào?
6. Nếu **SET k value NX EX 300** timeout, retry trả null, có kết luận chắc chắn request ban đầu thất bại được không?
7. Một worker đã giữ khóa Redis nhưng công việc kéo dài vượt TTL. Worker đó có còn bảo đảm là owner duy nhất không?
8. Tại sao SET XX không đủ để đảm bảo chuyển trạng thái **draft → approved** chỉ khi trạng thái vẫn là draft?

**Gợi ý trả lời:** (1) không, trừ khi key bị xóa/hết hạn và được tạo lại ở giữa; (2) thường **-1** sau SET XX không TTL, còn KEEPTTL giữ hạn cũ; (3) không vì key tồn tại; (4) có thể ghi thành String; (5) dùng INCR/INCRBY; (6) không, request trước có thể đã chạy; (7) không, owner khác có thể giành lock; (8) cần so sánh expected value/version nguyên tử, không chỉ sự tồn tại của key.

Điểm cốt lõi của **SET NX** và **SET XX** là điều kiện hóa một thao tác ghi theo **sự tồn tại của key tại thời điểm Redis xử lý lệnh**: NX dành cho khởi tạo có điều kiện; XX dành cho cập nhật có điều kiện. Cả hai hữu ích khi phối hợp nhiều client Java, cache và trạng thái có TTL, nhưng cần chọn chính sách hết hạn rõ ràng và xử lý đúng phản hồi OK/null. Khi nghiệp vụ cần tăng số nguyên, so sánh phiên bản, chống xử lý trùng bền vững hoặc giao dịch nhiều key, hãy sử dụng công cụ tương ứng thay vì đặt toàn bộ kỳ vọng nhất quán lên NX/XX.


