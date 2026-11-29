# Hash tag trong tên khóa và ảnh hưởng tới phân bố dữ liệu

## 1. Vì sao thiết kế tên khóa ảnh hưởng đến kiến trúc Redis?

Redis là hệ thống dữ liệu khóa–giá trị trong bộ nhớ, thường dùng để cache, lưu phiên đăng nhập, bộ đếm, hàng đợi, bảng xếp hạng và dữ liệu cần truy cập nhanh. Các cấu trúc String, Hash, Set, Sorted Set và Streams đều được truy cập thông qua **key**. Khi triển khai một Redis instance độc lập, tên khóa chủ yếu giúp ứng dụng phân biệt loại dữ liệu và tổ chức vòng đời TTL. Nhưng với **Redis Cluster**, một phần tên khóa còn quyết định **master nào sở hữu dữ liệu và thực thi lệnh**.

Giả sử ứng dụng quản lý người dùng có hai key:

~~~text
shop:user:42:profile
shop:user:42:cart
~~~

Chúng có tiền tố gần giống nhau, nhưng Redis Cluster **không** tự động xếp chúng lên cùng node. Một phép băm có thể ánh xạ hai key đến hai **hash slot** khác nhau. Nếu ứng dụng cần dùng **MGET**, **MULTI/EXEC** hoặc Lua script để thao tác trên nhiều key cùng lúc, việc các key thuộc hai slot có thể khiến lệnh bị từ chối với lỗi **CROSSSLOT**.

Để kiểm soát điểm đặt các key liên quan, Redis Cluster có cú pháp **hash tag**: một đoạn không rỗng nằm trong cặp ngoặc nhọn **{...}** của tên key.

~~~text
shop:user:{42}:profile
shop:user:{42}:cart
           ^^
        Cùng hash tag 42
~~~

Hai key trên có cùng hash tag nên được gán **cùng hash slot**. Điều này giúp những thao tác đa khóa hợp lệ có thể thực hiện trên cùng master. Đổi lại, **mọi key dùng chung tag đều tập trung về một slot**; nếu tag được dùng quá rộng hoặc nhận quá nhiều lưu lượng, nó có thể gây mất cân bằng dữ liệu và tải giữa các master.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cách Redis Cluster tính hash slot và tác dụng thực tế của hash tag.
2. Xác định **chính xác** phần chuỗi được Redis chọn làm hash tag, kể cả các trường hợp ngoặc rỗng và lồng nhau.
3. Thiết kế key cho transaction, Lua, cache, bộ đếm và Streams mà không gây CROSSSLOT ngoài ý muốn.
4. Phân biệt **đặt dữ liệu cùng chỗ (co-location)** với **phân phối đều tải (distribution)**; tránh hot slot, hot key và mất cân bằng shard.
5. Kiểm tra thiết kế bằng **CLUSTER KEYSLOT**, theo dõi các master và lựa chọn granularity của hash tag theo nghiệp vụ.

## 2. Từ tên khóa đến hash slot: quy tắc nền tảng

### 2.1. Redis Cluster có 16.384 hash slots

Redis Cluster chia không gian khóa thành **16.384 slot logic**, đánh số **0 đến 16383**. Mỗi slot được gán cho một master tại một thời điểm ổn định; replica giữ bản sao của master đó, chứ không tạo một phân vùng độc lập.

~~~mermaid
flowchart TD
    A["Key: shop:user:{42}:cart"] --> B["Tìm hash tag hợp lệ: 42"]
    B --> C["CRC16 trên byte của tag"]
    C --> D["Lấy phần dư cho 16384"]
    D --> E["Hash slot"]
    E --> F{"Bảng phân bổ slot"}
    F --> M1["Master A"]
    F --> M2["Master B"]
    F --> M3["Master C"]
~~~

Ở mức khái niệm, thuật toán là:

~~~text
Nếu tên khóa có hash tag hợp lệ:
    dữ liệu_để_băm = phần byte bên trong hash tag
Ngược lại:
    dữ liệu_để_băm = toàn bộ byte tên khóa

hash_slot = CRC16(dữ liệu_để_băm) mod 16384
~~~

Trong thuật toán Redis Cluster, CRC16 là biến thể được Redis định nghĩa cho slot calculation. Các thư viện Redis Cluster sử dụng cùng quy tắc nên có thể tính vị trí một key nhất quán. Nên để **cluster-aware client** thực hiện phép tính thay vì tự viết lại logic xử lý byte, dấu ngoặc và chuyển hướng topology trong ứng dụng.

Ví dụ phân bổ slot có thể là:

| Master | Các slot sở hữu (minh họa) | Giữ dữ liệu nào? |
| --- | --- | --- |
| Master A | 0–5460 | Key được băm vào khoảng này |
| Master B | 5461–10922 | Key được băm vào khoảng này |
| Master C | 10923–16383 | Key được băm vào khoảng này |

Trong thực tế mỗi master có thể giữ nhiều khoảng slot không liền nhau, và slot có thể di chuyển trong quá trình **resharding**. Số slot được giao gần bằng nhau **không bảo đảm** mỗi master có cùng số key, số byte RAM, số lệnh mỗi giây hoặc chi phí CPU: những đại lượng đó còn phụ thuộc phân bố key, kiểu dữ liệu, kích thước value và tần suất truy cập.

### 2.2. Redis tìm hash tag ở đâu?

Quy tắc chính xác của cú pháp phổ biến trong Redis Cluster:

1. Tìm dấu **{** đầu tiên trong chuỗi byte tên key.
2. Tìm dấu **}** đầu tiên xuất hiện **sau** dấu mở vừa tìm.
3. Nếu có dấu đóng và giữa hai dấu có **ít nhất một byte**, chỉ băm phần bên trong.
4. Nếu không có cặp hợp lệ theo quy tắc trên, Redis băm **toàn bộ tên khóa**.

Redis không cố phân tích ngoặc theo cấu trúc phân cấp; dấu ngoặc lồng nhau không hoạt động như cú pháp lập trình. Nếu cặp đầu tiên là cặp rỗng, Redis không bỏ qua nó để tìm một cặp hash tag xuất hiện sau.

| Tên key | Phần Redis dùng để băm | Giải thích |
| --- | --- | --- |
| **user:42:profile** | Toàn bộ **user:42:profile** | Không có dấu ngoặc mở |
| **user:{42}:profile** | **42** | Có cặp ngoặc với nội dung |
| **cart:{42}** | **42** | Cùng tag với ví dụ ngay trên |
| **{42}:cart:{other}** | **42** | Cặp hợp lệ đầu tiên được dùng |
| **obj{a}{b}** | **a** | Không kết hợp a và b |
| **obj{}:{a}** | Toàn bộ **obj{}:{a}** | Cặp đầu tiên rỗng; không chuyển sang a |
| **obj{a** | Toàn bộ **obj{a** | Thiếu dấu đóng |
| **obj}a{** | Toàn bộ **obj}a{** | Không có dấu đóng sau dấu mở |
| **obj{{a}}:x** | **{a** | Dấu mở thứ hai là một byte thuộc nội dung tag |
| **obj{a}tail** | **a** | Tiền tố/hậu tố ngoài tag không đổi slot |

Từ đó có hai tính chất cần nhớ:

**Bất biến theo phần ngoài tag:** nếu hai key có cùng nội dung hash tag hợp lệ, chúng có cùng slot dù phần tiền tố/hậu tố khác nhau.

**Không suy luận theo tiền tố:** nếu hai key chỉ cùng tiền tố hoặc cùng ID nhưng **không** có tag hợp lệ, Redis vẫn băm toàn bộ chuỗi, vì vậy chúng **không được bảo đảm** nằm cùng slot.

### 2.3. Cùng tag và cùng slot khác nhau thế nào?

- **Cùng tag ⇒ cùng slot.** Hai key có tag **{42}** đều băm từ đúng bytes **42**, bất kể tên khác nhau.
- **Cùng slot ⇏ cùng tag.** Vì có vô số chuỗi key/tag nhưng chỉ 16.384 slot, các chuỗi khác nhau có thể tình cờ băm ra cùng slot. Không nên phụ thuộc vào sự trùng hợp khi thiết kế dữ liệu.
- **Cùng slot ⇒ cùng master ở một thời điểm ổn định.** Khi Redis Cluster di chuyển slot, toàn bộ key thuộc slot đó có thể chuyển sang master mới; trong giai đoạn chuyển, client phải xử lý MOVED/ASK và các giới hạn thao tác nhiều key.
- **Cùng tag không làm chúng thành một Redis key.** Redis vẫn quản lý từng key, TTL, kiểu dữ liệu, giá trị và bộ nhớ độc lập.

Hash tag là cơ chế **định tuyến theo slot**, không phải chỉ mục, quan hệ khóa ngoại, tính năng bảo mật hoặc nhóm transaction tự động.

## 3. Hash tag tác động ra sao ở các chế độ triển khai?

| Kiến trúc | Tag ảnh hưởng nơi ghi key? | Hệ quả |
| --- | --- | --- |
| **Standalone** | **Không** | Một instance giữ toàn bộ keyspace; dấu ngoặc trong key chỉ là ký tự tên khóa |
| **Primary + replica với Sentinel** | **Không** | Sentinel tìm primary và điều phối failover, không chia keyspace thành slot |
| **Redis Cluster** | **Có** | Tag được dùng để tính slot; bảng slot quyết định master sở hữu key |

Redis vẫn cho phép dùng tên **user:{42}:profile** ở standalone, nhưng không có lợi ích phân mảnh tương ứng. Nếu bạn dự kiến sau này chuyển sang Cluster, thiết kế key thống nhất từ sớm có thể giảm số trường hợp cần đổi tên key, giao dịch và code Java.

Khi bật replication, replica sao chép dữ liệu của primary/shard tương ứng. Redis không tạo thêm dung lượng chứa **dữ liệu khác nhau** chỉ vì có replica. Khi dùng Cluster, việc chia slot sang nhiều master giúp tăng tổng dung lượng và thông lượng *khi workload được phân phối phù hợp*.

## 4. Co-location: khi nào nên gom key vào cùng slot?

**Co-location** nghĩa là đặt các key có liên hệ nghiệp vụ trên cùng master để một số thao tác đa khóa có thể diễn ra tại một nơi xử lý.

### 4.1. Giỏ hàng và thông tin checkout theo user

~~~text
shop:user:{u42}:profile        -> Hash
shop:user:{u42}:cart           -> Hash
shop:user:{u42}:coupon         -> String
shop:user:{u42}:checkout       -> Hash
~~~

Tất cả các key cùng tag **u42**. Khi một chức năng cần đọc nhiều key trong một lệnh hoặc dùng script để kiểm tra và cập nhật trạng thái liên quan, chúng thỏa điều kiện cùng slot. Các key của user khác có tag khác, tạo cơ hội phân tán qua các master.

Ngược lại, tên sau **không** có đảm bảo cùng slot:

~~~text
shop:user:u42:profile
shop:user:u42:cart
~~~

Một tiền tố giống nhau là quy ước đặt tên có ích cho con người, nhưng Redis Cluster không dùng thuật toán chia theo prefix.

### 4.2. Một đơn hàng có nhiều key con

~~~text
order:{ord-901}:state
order:{ord-901}:items
order:{ord-901}:inventory-reservation
~~~

Gom theo **order ID** có thể phù hợp nếu thao tác xử lý đơn hàng cần đọc/ghi nhiều key trong phạm vi đơn đó. Tuy nhiên, nếu bài toán yêu cầu cập nhật nguyên tử **đơn hàng A và đơn hàng B** ở hai slot, tag theo order không giải quyết được tính nguyên tử xuyên shard; cần đổi ranh giới dữ liệu hoặc thiết kế cơ chế phối hợp khác.

### 4.3. Redis Streams

~~~text
queue:{email}:pending
queue:{email}:retry
queue:{email}:dead-letter
~~~

Các Stream dùng chung tag **email** sẽ có cùng slot, hữu ích khi một thao tác cần tham chiếu nhiều Stream. Nhưng một queue cực kỳ bận rộn có thể tạo **hot slot** dù các Stream khác vẫn phân tán tốt. Nếu mục tiêu là thông lượng cao, có thể phải chia queue thành nhiều partition và xử lý đa luồng ở tầng consumer; điều đó làm thay đổi cách đọc nhiều Stream trong một lệnh và cách bảo toàn thứ tự.

### 4.4. Multi-key, transaction và Lua

Trong Redis Cluster, nhiều lệnh thao tác trên **nhiều key** yêu cầu các key phải thuộc **cùng một hash slot**, ví dụ:

| Lệnh/cơ chế | Tình huống | Vai trò của hash tag |
| --- | --- | --- |
| **MGET, MSET** | Đọc/ghi nhiều String cùng lệnh | Bảo đảm các key cùng slot để server thực hiện lệnh đa khóa |
| **DEL** với nhiều key | Xóa nhiều key trong một lệnh | Tránh yêu cầu có key ở các shard khác nhau |
| **RENAME** | Đổi tên key nguồn sang tên đích | Hai tên key cần tuân thủ cùng slot trong Cluster |
| **SUNION, SINTER, ZUNION, ZINTER** | Kết hợp nhiều Set/ZSet | Các key tham gia phải đáp ứng ranh giới slot |
| **XREAD / XREADGROUP** trên nhiều Stream | Đọc nhiều nguồn trong một lệnh | Các Stream liên quan phải phù hợp quy tắc cluster |
| **MULTI/EXEC** | Nhiều lệnh cần được xử lý trong một giao dịch | Thiết kế các key giao dịch cùng slot, dùng client hỗ trợ Cluster |
| **EVAL/EVALSHA, Redis Functions** | Script/function tham chiếu nhiều key | Tuân thủ giới hạn các key/slot do Cluster đặt ra |

Một số thư viện Cluster-aware có thể **tự tách** các thao tác giống MGET thành nhiều request gửi tới các node khác nhau rồi ghép kết quả. Hành vi đó là tính năng ở **client**, không biến Redis thành giao dịch nguyên tử phân tán. Cần đọc tài liệu của driver đang dùng và phân biệt lệnh thực sự được thực thi một lần trên server với nhiều lệnh riêng được driver phát ra.

**MULTI/EXEC và Lua không phá bỏ ranh giới slot.** Redis không cung cấp một transaction nguyên tử phân tán trên nhiều master chỉ nhờ viết một script. Các key mà script/function thao tác cũng cần được truyền và khai báo đúng theo quy tắc của Redis.

### 4.5. Một key với nhiều field không phải nhiều key

~~~text
HSET shop:user:42:profile name An email an@example.test
~~~

Lệnh này chỉ thao tác trên **một Redis key** (Hash), dù có hai field. Không có vấn đề CROSSSLOT giữa field name và email. Cần phân biệt:

- **Tên Redis key**: đối tượng dùng để tính slot.
- **Field của Hash**: thuộc dữ liệu bên trong một key; không có hash slot riêng.
- **Member của Set hoặc Sorted Set**: tương tự, là phần tử bên trong một key.
- **Entry/field của Stream**: thuộc một key Stream duy nhất.

Nếu các trường của một đối tượng luôn được đọc/ghi cùng nhau và có vòng đời giống nhau, mô hình hóa chúng trong một Hash đôi khi đơn giản hơn việc tạo nhiều key con. Đổi lại, Hash rất lớn hoặc đối tượng nóng vẫn tập trung ở một slot; lựa chọn kiểu dữ liệu cần dựa trên truy cập, TTL, khả năng cập nhật và chi phí bộ nhớ.

## 5. Hash tag có thể khiến phân bố dữ liệu lệch như thế nào?

### 5.1. Gom toàn bộ key vào một tag

Giả sử hệ thống có một triệu key cache:

~~~text
cache:{global}:product:1
cache:{global}:product:2
cache:{global}:product:3
...
cache:{global}:product:1000000
~~~

**Mọi key đều cùng tag global**, nên tất cả sẽ rơi vào một slot, do đó tập trung trên một master. Dù Cluster có ba, sáu hay nhiều master, các master còn lại không tự chia được tải của **một slot duy nhất**. Có thể xảy ra:

- Một master tiêu thụ phần lớn RAM và CPU.
- Kết nối, băng thông mạng và độ trễ của master đó tăng, trong khi master khác còn dư tài nguyên.
- Lệnh đa khóa trên những key này dễ thực hiện trên cùng slot, nhưng **throughput ghi không được phân tán**.
- Khi chuyển slot đang nóng sang master khác, nút thắt có thể chỉ đổi vị trí.

Không nên dùng một tag chung cho toàn hệ thống chỉ để loại bỏ CROSSSLOT. Đó là lựa chọn đánh đổi mục tiêu scale-out lấy co-location quá rộng.

### 5.2. Một tenant lớn so với nhiều tenant nhỏ

~~~text
tenant:{acme}:user:1
tenant:{acme}:user:2
tenant:{acme}:user:3
tenant:{beta}:user:1
tenant:{gamma}:user:1
~~~

Tag theo tenant giúp những key của một tenant có thể nằm cùng slot, nhưng nếu tenant **acme** chiếm 80% traffic hoặc dữ liệu thì master sở hữu slot đó sẽ chịu tải lớn hơn. Tag theo tenant chỉ phù hợp khi **mỗi tenant là đơn vị cần thao tác cùng chỗ** và mỗi tenant đủ nhỏ so với năng lực shard.

Một phương án khác là tag theo user:

~~~text
tenant:acme:user:{u1}:profile
tenant:acme:user:{u2}:profile
tenant:acme:user:{u3}:profile
~~~

Khi ấy dữ liệu của nhiều user có thể phân tán sang nhiều slot, nhưng thao tác nguyên tử **trên toàn tenant** sẽ không còn được thực hiện bằng một lệnh Redis đa khóa. Đó là đánh đổi quan trọng giữa **phạm vi nguyên tử** và **khả năng phân tải**.

### 5.3. Hot key khác hot slot

**Hot key** là một key cụ thể nhận nhiều yêu cầu hoặc thao tác nặng, chẳng hạn một bộ đếm toàn cục hoặc một Sorted Set được cập nhật liên tục. **Hot slot** là slot có tổng lượng công việc lớn do một hoặc nhiều key cùng băm vào nó.

- Đổi tag cho một **hot key đơn lẻ** chỉ đưa nó sang một slot khác, không chia nhỏ công việc trên key ấy.
- Phân tán nhiều key từ một **hot slot** sang các tag khác nhau có thể giảm tải, nếu nghiệp vụ cho phép.
- Một key có value rất lớn (như một Hash khổng lồ) vẫn nằm trên **một master**; thêm dấu ngoặc không chia nội dung key đó thành nhiều shard.
- Đọc trên replica có thể giúp một số bài toán chịu được dữ liệu trễ, nhưng không giúp tăng khả năng thực thi ghi vào cùng master và không xóa bỏ rủi ro replication lag.

Vì vậy, mục tiêu của hash tag không phải luôn là “càng ít tag càng tốt” hay “càng nhiều tag càng tốt”, mà là chọn **phạm vi co-location nhỏ nhất vẫn đáp ứng thao tác nghiệp vụ bắt buộc phải nguyên tử/cùng node**.

## 6. Chọn phạm vi hash tag theo ranh giới nghiệp vụ

### 6.1. Các phương án thường gặp

| Phạm vi tag | Ví dụ | Ưu điểm | Rủi ro/đánh đổi |
| --- | --- | --- | --- |
| **Toàn ứng dụng** | **app:{all}:user:42** | Mọi key cùng slot, ít gặp CROSSSLOT | Hầu hết tải dồn một shard; mất lợi ích scale-out |
| **Theo tenant** | **tenant:{acme}:user:42** | Dễ làm việc nhiều key trong cùng tenant | Tenant lớn có thể làm nóng một slot |
| **Theo user** | **tenant:acme:user:{u42}:cart** | Phân tán nhiều user, gom dữ liệu liên quan từng user | Không hỗ trợ nguyên tử nhiều user trên các slot khác nhau |
| **Theo đơn hàng** | **order:{ord-901}:state** | Các key của một đơn hàng nằm cùng shard | Tổng hợp/xử lý đa đơn có thể cần ứng dụng phối hợp |
| **Theo partition/hàng đợi** | **queue:{email-p03}:pending** | Phân tải qua nhiều partition, giữ nhóm key của partition cùng slot | Cần quản lý assignment của producer/consumer và thứ tự theo partition |
| **Không dùng tag** | **cache:product:901** | Các key được băm toàn bộ tên, thường dễ phân tán với số lượng lớn | Không kiểm soát được việc nhiều key liên quan có cùng slot |

Một ví dụ thiết kế theo user:

~~~text
# Bốn key của cùng user nằm cùng một slot.
app:prod:user:{u42}:profile
app:prod:user:{u42}:cart
app:prod:user:{u42}:session
app:prod:user:{u42}:last-seen

# Dữ liệu user khác có tag khác, có thể nằm trên master khác.
app:prod:user:{u43}:profile
app:prod:user:{u44}:cart
~~~

**Tách phần định danh nghiệp vụ với phần dữ liệu:** tên **profile**, **cart**, **session** nằm ngoài tag vì chúng là loại dữ liệu khác nhau của cùng một user. Định danh **u42** nằm trong tag vì đó là đơn vị cần cùng slot. Nếu loại dữ liệu là một tập key độc lập, không bao giờ thao tác đa khóa, có thể bỏ tag để Redis băm toàn bộ key.

### 6.2. Khi nào cần đổi mô hình dữ liệu, không chỉ đổi tên key?

Một vấn đề thường gặp:

~~~text
wallet:{user-A}:balance
wallet:{user-B}:balance
~~~

Đó là hai slot có thể khác nhau. Không thể giả định một giao dịch MULTI/EXEC trên Redis Cluster sẽ chuyển tiền nguyên tử giữa hai wallet này. Đổi cả hai tag thành **{wallet}** chỉ để cùng slot làm mọi ví của ứng dụng bị dồn về một shard và có thể vẫn không đáp ứng đầy đủ yêu cầu bền vững, kiểm toán, chống ghi trùng.

Nếu cần giao dịch tài chính có cam kết nhất quán bền vững, Redis Cluster không tự cung cấp giao dịch phân tán ACID giữa các master. Cần xác định hệ thống lưu trữ có thẩm quyền và giao thức giao dịch phù hợp. Redis có thể đóng vai trò cache, khóa/tín hiệu tạm thời hoặc dữ liệu suy ra, tùy thiết kế nghiệp vụ.

### 6.3. Đặt key theo nhóm đọc hay nhóm ghi?

Nếu các key luôn được **đọc cùng nhau**, dùng tag chung có thể giúp dùng một số lệnh đa khóa, nhưng không nhất thiết cải thiện tổng throughput. Nếu các key luôn được **cập nhật cùng một transaction**, co-location có thể là ràng buộc cần thiết. Nếu các key chỉ cùng tên tiền tố nhưng độc lập về thao tác và TTL, việc gom chúng vào một slot có thể không mang lại lợi ích.

Hãy xác định các thao tác thực tế trước khi chọn tag:

1. Những key nào phải được cập nhật **cùng một lệnh/script/transaction**?
2. Những key nào chỉ được đọc độc lập và có thể phân tán?
3. Nhóm co-location lớn nhất có bao nhiêu key, bao nhiêu byte, bao nhiêu lệnh/giây?
4. Trong một nhóm có thể xuất hiện **đối tượng cực nóng hoặc cực lớn** không?
5. Sau khi mở rộng số master, việc chuyển cả slot của nhóm đó có gây gánh nặng không?

Nếu nhóm quá lớn, có thể cần tách theo bucket, user, hàng đợi hoặc thời gian rồi phối hợp các kết quả ở tầng ứng dụng. Cần chủ động chấp nhận rằng một số thao tác liên bucket sẽ không còn nguyên tử theo Redis.

## 7. Thiết kế tên key nhất quán và tránh lỗi hash tag

### 7.1. Một quy ước có thể áp dụng

~~~text
<application>:<environment>:<entity-type>:{<routing-id>}:<data-kind>[:<detail>]
~~~

Ví dụ:

~~~text
shop:prod:user:{u42}:profile
shop:prod:user:{u42}:cart
shop:prod:order:{ord-901}:state
shop:prod:order:{ord-901}:items
shop:prod:rate-limit:{client-812}:requests
~~~

Đây chỉ là mẫu quy ước đặt tên, không phải cú pháp Redis bắt buộc. Redis không xem dấu **:** là cấu trúc namespace có ý nghĩa đặc biệt khi tính slot; dấu **{** và **}** mới kích hoạt quy tắc chọn hash tag của Cluster.

Nếu cần tách tải giữa các môi trường nằm chung Cluster, có thể đưa định danh môi trường vào **nội dung tag**:

~~~text
shop:prod:user:{prod:u42}:cart
shop:staging:user:{staging:u42}:cart
~~~

Hai tag khác nhau nên không bị ràng buộc phải cùng slot. Tuy vậy, tag khác nhau vẫn có xác suất nhỏ trùng số slot do giới hạn 16.384 slot; nếu yêu cầu cách ly hoàn toàn về tài nguyên hoặc bảo mật thì nên dùng cluster/instance và chính sách truy cập riêng. Hash tag không phải biện pháp cách ly tenant.

### 7.2. Dấu ngoặc trong dữ liệu đầu vào

Nếu lấy định danh từ người dùng rồi ghép trực tiếp vào cặp ngoặc, ví dụ **user:{ID}:cart**, một ID chứa **}** hoặc **{** có thể khiến Redis đọc nhầm hash tag:

~~~text
# Giả sử ID nghiệp vụ là a}b.
user:{a}b}:cart
      ^
      Redis lấy tag "a", không phải "a}b".
~~~

Vì vậy:

- Ưu tiên dùng **ID kỹ thuật ổn định** có tập ký tự được kiểm soát (UUID, số, ID đã chuẩn hóa), thay vì tên hiển thị tự do.
- Nếu routing ID có thể chứa dấu ngoặc, thiết lập phép **mã hóa/chuẩn hóa hai chiều, không mơ hồ** hoặc ánh xạ nó sang token ổn định không chứa ngoặc. Đừng chỉ bỏ bớt ký tự nếu có thể làm hai ID khác nhau trở thành giống nhau.
- Kiểm tra **encoding byte** nhất quán giữa các client, nhất là với Unicode và các dạng chuẩn hóa khác nhau. Redis tính slot trên bytes, không trên cách một chuỗi hiển thị.
- Nếu cần quyền theo tenant/user, thực thi **ACL, tách môi trường, xác thực và kiểm tra quyền ở ứng dụng**; tag không ngăn người dùng truy cập key thuộc tag khác.
- Giới hạn chiều dài key và dữ liệu tùy nhu cầu; tên key quá dài tiêu tốn RAM cho mỗi key và làm phình log/traffic. Tránh để email, token hoặc thông tin nhạy cảm nằm trong tên key dễ lộ qua công cụ vận hành.

### 7.3. Bẫy về cặp ngoặc đầu tiên

~~~text
session:{}:{u42}
session:{{u42}}:cart
session:{u42}:cart
~~~

Ba key này **không** được bảo đảm cùng slot:

- **session:{}:{u42}**: cặp đầu tiên rỗng; Redis băm toàn bộ tên key.
- **session:{{u42}}:cart**: tag hợp lệ được chọn là **{u42** (có dấu mở ở đầu nội dung).
- **session:{u42}:cart**: tag hợp lệ là **u42**.

Đây là lý do nên có một **hàm xây dựng tên key thống nhất** cho các module Java và kiểm thử hash slot của các cặp key cần co-location. Không để mỗi service tự ghép chuỗi theo một cách khác nhau.

### 7.4. Thay đổi tag là thay đổi cách định tuyến

Đổi tên key từ:

~~~text
shop:user:{u42}:cart
~~~

sang:

~~~text
shop:user:{tenant-a:u42}:cart
~~~

có thể đổi hash slot. Redis không tự đổi tên toàn bộ dữ liệu khi ứng dụng thay convention. Trong Cluster, **RENAME** giữa những key khác slot thường không dùng được. Kế hoạch migration có thể cần:

1. Xác định danh sách key cũ/mới, TTL, type, phiên bản serializer và khối lượng dữ liệu.
2. Quyết định chuyển đổi theo đợt, dual-read hoặc cơ chế đồng bộ phù hợp; xử lý ghi đồng thời và tính nhất quán.
3. Sao chép dữ liệu qua ứng dụng/công cụ có nhận biết cluster, giữ TTL nếu cần, xác nhận trước khi xóa key cũ.
4. Theo dõi độ trễ, tải shard, tỉ lệ lỗi, trùng/lệch dữ liệu và có phương án rollback.

Không thể coi đổi tag như thay một tiền tố hiển thị thông thường. Đây là thay đổi có thể ảnh hưởng đến cả **hình thức truy cập đa khóa, định tuyến và phân bố tài nguyên**.

## 8. Đo phân bố dữ liệu và nhận diện hot slots

### 8.1. Quan sát slot và nơi nó được đặt

Trên một Redis Cluster trong lab, dùng:

~~~bash
# Tìm slot của một key. Kết quả giống nhau dù gửi tới node cluster nào
# có hỗ trợ lệnh này và dùng cùng thuật toán.
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER KEYSLOT "shop:user:{u42}:profile"
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER KEYSLOT "shop:user:{u42}:cart"
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER KEYSLOT "shop:user:{u43}:cart"

# Khảo sát topology và những khoảng slot đang thuộc master nào.
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER NODES
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER SLOTS
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER INFO
~~~

Hai lệnh KEYSLOT đầu phải trả **cùng số slot**. Lệnh thứ ba sử dụng tag khác, thường trả số slot khác nhưng không nên coi đó là điều đảm bảo toán học. Có thể dùng **CLUSTER SHARDS** trên Redis phiên bản có hỗ trợ để xem mô hình shard và endpoint chi tiết hơn.

Để xem số key thuộc một slot, tìm node **đang sở hữu slot** rồi gọi:

~~~bash
# Thay 1234 bằng số slot thực tế và host/port bằng master đang sở hữu nó.
redis-cli -h 127.0.0.1 -p 7000 CLUSTER COUNTKEYSINSLOT 1234
~~~

Lệnh này cho **số lượng key** thuộc slot trên node được hỏi, không phải số byte RAM hoặc tần suất truy cập. Nếu chạy trên node không sở hữu slot, số liệu có thể không phản ánh toàn bộ dữ liệu của slot đó. Muốn đánh giá dung lượng, cần quan sát bộ nhớ và kích thước key trên master tương ứng.

### 8.2. Những số liệu nào thực sự chứng minh cân bằng?

| Số liệu | Có thể trả lời | Không thể suy ra chỉ từ số liệu này |
| --- | --- | --- |
| **Số slot/master** | Slot logic được phân bố ra sao | Mỗi master dùng RAM/CPU/ops ngang nhau |
| **Số key/master** | Key count lệch nhiều không | Kích thước các key có giống nhau không |
| **Used memory/master** | Shard nào đang dùng nhiều RAM | Key nào gây ra sự chênh lệch hoặc lưu lượng |
| **Commands/ops/CPU/master** | Master nào đang chịu tải xử lý cao | Có phải do chính hash tag hay do key/script nặng |
| **Băng thông và output buffer** | Có hiện tượng truyền phản hồi lớn hoặc client chậm không | Hash slots có cân bằng số lượng key không |
| **Latency p95/p99, SLOWLOG** | Có tăng trễ hoặc lệnh xử lý lâu không | Toàn bộ nguyên nhân về mạng, client pool và ứng dụng |
| **Top hot keys / kích thước key** | Key nào nhận traffic lớn hoặc tiêu tốn nhiều bộ nhớ | Toàn bộ phân bố slot nếu chỉ lấy mẫu ít key |

Các lệnh quan sát thường hữu ích (chạy trên **từng master** phù hợp, thay địa chỉ cho thực tế):

~~~bash
redis-cli -h 127.0.0.1 -p 7000 INFO memory
redis-cli -h 127.0.0.1 -p 7000 INFO stats
redis-cli -h 127.0.0.1 -p 7000 INFO cpu
redis-cli -h 127.0.0.1 -p 7000 INFO commandstats
redis-cli -h 127.0.0.1 -p 7000 SLOWLOG GET 10
redis-cli -c -h 127.0.0.1 -p 7000 MEMORY USAGE "shop:user:{u42}:cart"
~~~

**MEMORY USAGE** đo gần đúng lượng bộ nhớ Redis dành cho **một key**, không đo tổng các key có cùng tag. Tương tự, **INFO commandstats** là thống kê theo loại lệnh trên node, không trực tiếp cho biết từng slot có bao nhiêu request. Muốn xác định tải theo slot cần kết hợp telemetry ở ứng dụng/client, thống kê hot keys và mapping key → slot.

### 8.3. Một quy trình điều tra khi một master quá tải

1. **Xác nhận hiện tượng:** master nào có CPU, RAM, ops/sec hoặc p99 vượt các master khác? Kiểm tra trong cùng cửa sổ thời gian và cùng điều kiện tải.
2. **Kiểm tra topology:** có phải các slot đã phân đều nhưng key/bytes/traffic không đều? Số slot gần bằng nhau không đồng nghĩa workload bằng nhau.
3. **Tìm hot key/hot group:** thống kê những lệnh/key xuất hiện nhiều ở phía ứng dụng, phân tích kích thước dữ liệu, TTL, cấu trúc String/Hash/Set/ZSet/Stream.
4. **Tính slot các key nóng:** dùng CLUSTER KEYSLOT xác định chúng có cùng tag hoặc cùng slot không; so với master hiện tại.
5. **Chọn biện pháp:** nếu do nhiều key chung một tag quá rộng, chia nhóm tag ở mức nghiệp vụ hợp lý; nếu do một key nóng, cân nhắc mô hình dữ liệu/bộ đếm phân vùng, cache phía client hoặc phương án chuyên biệt.
6. **Đo lại:** so sánh throughput, p95/p99, memory, CPU, lỗi CROSSSLOT và chi phí thao tác multi-key sau thay đổi.

Không nên chuyển một hot slot sang master khác rồi kết luận đã tối ưu: **cùng một lượng công việc vẫn tập trung trên một node**, chỉ khác node chịu tải. Cũng không nên thay đổi hash tag trong production mà chưa có kế hoạch di chuyển dữ liệu và kiểm thử tính nhất quán.

## 9. Resharding, failover và ảnh hưởng của hash tag

Redis Cluster tách hai quyết định:

1. **Key thuộc slot nào:** được tính từ bytes của key hoặc hash tag, theo công thức CRC16 modulo 16384.
2. **Slot hiện do master nào giữ:** do bảng phân bổ slot của cluster quy định; có thể thay đổi khi resharding hoặc failover.

Ví dụ:

~~~text
Trước resharding:
  shop:user:{u42}:cart     -> slot S -> Master A
  shop:user:{u42}:profile  -> slot S -> Master A

Sau khi chuyển quyền sở hữu slot S:
  shop:user:{u42}:cart     -> slot S -> Master B
  shop:user:{u42}:profile  -> slot S -> Master B
~~~

**Số slot S của key không đổi**, vì tag không đổi. Chỉ ánh xạ slot → master thay đổi. Trong giai đoạn chuyển slot, một số key có thể đang được di chuyển và Redis có thể trả **MOVED** hoặc **ASK**; multi-key operation trên các key cùng slot cũng cần được đánh giá khi slot đang chuyển. Cluster-aware client phải xử lý topology và chuyển hướng đúng cách.

Khi master lỗi và một replica được thăng cấp, master sở hữu các slot có thể đổi dù tên key không đổi. Hash tag không cung cấp failover hoặc độ bền dữ liệu: tính sẵn sàng phụ thuộc replication, cơ chế bầu chọn, kết nối, cấu hình cluster và trạng thái dữ liệu trên replica.

**Cảnh báo về độ bền:** Redis replication thường bất đồng bộ. Một ghi đã được primary xác nhận có thể chưa kịp tới replica trước khi failover. Việc mọi key cùng tag/same slot không biến Redis thành hệ giao dịch đồng thuận bền vững hoặc đảm bảo không mất ghi.

## 10. Áp dụng trong Java: đặt key nhất quán với Lettuce

Một ứng dụng Java sử dụng Redis Cluster cần driver nhận biết cluster để tính slot, học topology và xử lý MOVED/ASK. **Hash tag là một quy ước ở dữ liệu đầu vào**; driver không thể đoán rằng hai key cần cùng slot nếu ứng dụng đặt tên thiếu nhất quán.

Ví dụ sau minh họa Lettuce, giả sử Redis Cluster trong môi trường lab đã khởi động ở cổng 7000, các node khác truy cập được và ứng dụng có dependency Lettuce tương thích.

~~~java
import io.lettuce.core.KeyValue;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;
import java.util.List;

public class RedisHashTagExample {
    // Chỉ dùng ID kỹ thuật đã được kiểm soát hoặc chuẩn hóa.
    static String userKey(String userId, String kind) {
        if (!userId.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid user ID");
        }
        if (!kind.matches("(profile|cart|session)")) {
            throw new IllegalArgumentException("Invalid key kind");
        }
        return "shop:prod:user:{" + userId + "}:" + kind;
    }

    public static void main(String[] args) {
        RedisClusterClient client =
            RedisClusterClient.create("redis://127.0.0.1:7000");

        try (StatefulRedisClusterConnection<String, String> conn = client.connect()) {
            RedisAdvancedClusterCommands<String, String> redis = conn.sync();

            String profile = userKey("u42", "profile");
            String cart = userKey("u42", "cart");

            redis.set(profile, "An");
            redis.set(cart, "2 items");

            // Hai key cùng tag u42, do đó cùng hash slot.
            List<KeyValue<String, String>> values = redis.mget(profile, cart);
            for (KeyValue<String, String> item : values) {
                System.out.println(item.getKey() + " = "
                    + (item.hasValue() ? item.getValue() : "<missing>"));
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

Trong hệ thống thực, có thể khởi tạo driver với nhiều seed endpoints và cơ chế refresh topology phù hợp; cấu hình timeout, TLS, ACL và retry theo môi trường. Cần chú ý:

- **userKey** là một điểm tạo tên khóa tập trung, giúp mọi service/module dùng cùng quy tắc và kiểm soát ký tự ngoặc.
- Validation của ví dụ giới hạn **kind** theo danh sách cho phép. Nếu một loại dữ liệu mới được thêm, cập nhật schema và test tập trung thay vì tùy tiện ghép chuỗi.
- **RedisClusterClient** hỗ trợ định tuyến Cluster. Không thay bằng một RedisClient standalone chỉ vì bạn biết một IP trong cụm.
- **MGET** là ví dụ về thao tác đa khóa; kết quả bao gồm từng key/value và trường hợp không có key. Trong các phiên bản client nhất định, driver có thể có hỗ trợ riêng cho cross-slot MGET, nhưng ứng dụng không được suy ra tính nguyên tử liên shard.
- Không log đầy đủ tên key nếu phần định danh có thể tiết lộ dữ liệu cá nhân; có thể log slot hoặc định danh đã được xử lý theo chính sách bảo mật.

### 10.1. Một tình huống sai thường gặp trong nhiều service

Service A định nghĩa:

~~~text
shop:prod:user:{u42}:cart
~~~

Service B định nghĩa:

~~~text
shop:prod:user:{shop:u42}:profile
~~~

Hai tên đều có vẻ dùng ID u42, nhưng tag **u42** và **shop:u42** khác nhau. Chúng không được bảo đảm cùng slot. Nếu cả hai service cần một giao dịch chung, phải thống nhất schema tag ở **một hợp đồng kỹ thuật**, có kiểm thử số slot và quản trị thay đổi khi nâng phiên bản.

## 11. Thực hành: kiểm chứng hash tag và CROSSSLOT

Thực hành này yêu cầu **Redis Cluster đã được triển khai trong môi trường học tập**, ví dụ cổng 7000 trên localhost. Nếu chạy trên Redis standalone, lệnh **CLUSTER KEYSLOT** có thể báo cluster support disabled; khi đó cần môi trường Cluster để kiểm chứng tuyến đường thực tế.

### Bước 1 — Kiểm tra topology

~~~bash
redis-cli -c -h 127.0.0.1 -p 7000 PING
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER INFO
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER SLOTS
~~~

Kiểm tra cluster đang hoạt động bình thường và biết các node nào sở hữu nhóm slot. **-c** cho phép redis-cli theo các chuyển hướng thông dụng, hữu ích khi lệnh phải được gửi sang master khác.

### Bước 2 — So sánh key cùng tag và khác tag

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:{42}:profile"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:{42}:cart"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:{43}:profile"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:42:profile"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:42:cart"
~~~

Nhận xét cần ghi lại:

1. Hai key có tag **{42}** chắc chắn trả cùng slot.
2. Key có tag **{43}** không bắt buộc phải khác slot với **{42}**, dù thường khác.
3. Hai key **lab:user:42:profile** và **lab:user:42:cart** có chung tiền tố nhưng **không có cam kết** cùng slot.
4. Nếu một cặp tình cờ cùng slot, điều đó không chứng minh cú pháp không tag luôn bảo đảm co-location.

### Bước 3 — Kiểm tra trường hợp dấu ngoặc đặc biệt

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:x:{42}:a"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:y:{42}:b"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:x:{}:{42}"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:x:{{42}}:a"
~~~

Hai lệnh đầu cho cùng slot. Các lệnh sau dùng **toàn bộ key** hoặc tag khác theo quy tắc ngoặc đầu tiên. Bài thực hành giúp phát hiện lỗi ghép tên khóa tự động.

### Bước 4 — Thử MGET trên những key cùng slot

~~~bash
redis-cli -c -p 7000 SET "lab:user:{42}:profile" "An"
redis-cli -c -p 7000 SET "lab:user:{42}:cart" "2 items"
redis-cli -c -p 7000 MGET "lab:user:{42}:profile" "lab:user:{42}:cart"
~~~

MGET đọc hai key cùng slot và trả hai giá trị theo thứ tự yêu cầu. Hai key là các đối tượng Redis riêng biệt: có thể có TTL khác nhau và tồn tại độc lập.

### Bước 5 — Quan sát CROSSSLOT có kiểm chứng

Trước khi thử lệnh đa khóa giữa hai user, so sánh:

~~~bash
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:{42}:profile"
redis-cli -c -p 7000 CLUSTER KEYSLOT "lab:user:{43}:profile"
~~~

Nếu hai kết quả **khác nhau**, chạy:

~~~bash
redis-cli -c -p 7000 MGET "lab:user:{42}:profile" "lab:user:{43}:profile"
~~~

Redis server có thể báo **CROSSSLOT Keys in request don't hash to the same slot** vì hai key không thuộc cùng slot. Đây là lỗi thiết kế ranh giới multi-key, **không phải lỗi mạng**; retry nguyên lệnh không khắc phục được. Nếu tình cờ cả hai tag cho cùng slot, hãy chọn một tag khác đã được CLUSTER KEYSLOT xác nhận thuộc slot khác rồi thử lại.

Lệnh **MOVED/ASK** có bản chất khác: đó là phản hồi để client điều hướng tới node đang nắm slot hoặc node tạm thời trong quá trình di chuyển, không phải lỗi do hai key thuộc các slot khác nhau.

### Bước 6 — Quan sát số key trong một slot

Tìm số slot được trả về cho tag **42** ở bước 2, sau đó xem master sở hữu slot đó qua CLUSTER SLOTS. Trên **master đang sở hữu slot**, chạy:

~~~bash
# Thay 1234 và cổng 7000 bằng slot/master thực tế của lab.
redis-cli -p 7000 CLUSTER COUNTKEYSINSLOT 1234
~~~

Lệnh chỉ thống kê **số key** hiện có trong slot trên node tương ứng, không đo trực tiếp CPU, latency hay tổng bytes RAM. So sánh với các chỉ số INFO memory, INFO stats và INFO cpu khi muốn hiểu workload thực tế.

### Bước 7 — Dọn key tạo trong lab

~~~bash
redis-cli -c -p 7000 DEL "lab:user:{42}:profile" "lab:user:{42}:cart"
~~~

Chỉ dùng key có tiền tố **lab:** trên Cluster học tập mà bạn kiểm soát. Nếu đã tạo thêm key để thử tag **43**, dọn riêng key đó. Tránh chạy **FLUSHALL** chỉ để dọn một bài thực hành.

## 12. Các quyết định thiết kế trong dự án thực tế

### 12.1. Cache sản phẩm

Cache từng sản phẩm được truy cập độc lập:

~~~text
catalog:product:901
catalog:product:902
catalog:product:903
~~~

Không bắt buộc phải có tag. Nếu cần đọc nhiều sản phẩm, ứng dụng có thể dùng nhiều GET hoặc khả năng cross-slot MGET của driver nếu có, hiểu rằng đó có thể là nhiều request và không nguyên tử. Tránh đặt **catalog:{all}:product:...** chỉ vì muốn MGET luôn cùng slot, khi số sản phẩm và tải quá lớn.

### 12.2. Cache trạng thái của cùng một người dùng

~~~text
user:{u42}:profile
user:{u42}:settings
user:{u42}:permissions-cache
~~~

Tag theo user có ích khi các trạng thái này thường được xử lý cùng nhau. **Permissions-cache** vẫn cần cơ chế cập nhật và TTL hợp lý; cùng slot không bảo đảm dữ liệu cache tự đồng bộ với database nguồn.

### 12.3. Bộ đếm giới hạn tốc độ

~~~text
ratelimit:{client-812}:minute
ratelimit:{client-812}:burst
~~~

Hai key của một client có thể cùng slot để thao tác bằng script nếu cần. Nếu một client gây số lượng request đặc biệt lớn, slot của nó có thể nóng; phải kết hợp giới hạn tải ở gateway/application hoặc thay đổi mô hình phân vùng thay vì chỉ đổi tên tag.

### 12.4. Bảng xếp hạng

~~~text
leaderboard:global
leaderboard:region:vn
leaderboard:region:sg
~~~

Một Sorted Set global duy nhất là **một Redis key**, nên luôn thuộc một slot dù có thêm hash tag hay không. Nếu bảng xếp hạng trở nên quá lớn hoặc quá nóng, cần quyết định chia theo khu vực/nhóm và cách tổng hợp kết quả ở ứng dụng. Việc gắn tag **{global}** không chia một Sorted Set đơn thành nhiều shard.

### 12.5. Stream và queue theo partition

~~~text
jobs:{p00}:events
jobs:{p01}:events
jobs:{p02}:events
~~~

Mỗi partition có tag riêng để có cơ hội chạy trên shard khác. Producer phải quyết định key partition ổn định; consumer phải đăng ký đúng partition. Tổng thứ tự của mọi message trên các partition không được Redis tự bảo đảm theo một thứ tự chung, dù mỗi Stream có thứ tự ID riêng.

## 13. Checklist đánh giá thiết kế hash tag

Trước khi triển khai hoặc thay đổi quy tắc đặt key, hãy kiểm tra:

| Câu hỏi | Dấu hiệu thiết kế phù hợp |
| --- | --- |
| Key nào phải thao tác trong cùng một lệnh/transaction? | Có ranh giới co-location được giải thích bằng nghiệp vụ |
| Đơn vị tag nhỏ đến đâu? | Không gom nhiều đối tượng độc lập vào một tag toàn cục không cần thiết |
| Tag được xây từ dữ liệu nào? | ID ổn định, encoding nhất quán, không để dấu ngoặc nhập nhằng |
| Mỗi tag có thể lớn/nóng đến mức nào? | Có ước lượng RAM, số key, peak ops và kích thước value |
| Phân bố thực tế được quan sát ra sao? | Theo dõi cả slot, memory, CPU, network, p95/p99, hot keys |
| Thao tác đa khóa có được kiểm thử? | Kiểm tra CLUSTER KEYSLOT; có test CROSSSLOT và resharding |
| Có nhiều microservice cùng tạo key? | Dùng chung quy ước/schema key hoặc thư viện builder nhất quán |
| Đổi tag có cần migration? | Có quy trình sao chép, xác nhận, giữ TTL và xử lý ghi đồng thời |
| Ứng dụng có cluster-aware client? | Có thể refresh topology, theo MOVED/ASK và retry đúng loại lỗi |
| Có giả định không mất dữ liệu nhờ cùng slot? | Đã đánh giá riêng replication, AOF/RDB, backup và mục tiêu RPO/RTO |

### Tự kiểm tra

1. Vì sao **shop:user:42:cart** và **shop:user:42:profile** không được bảo đảm cùng hash slot dù chung tiền tố?
2. Trong tên **x{}:{42}**, Redis dùng chuỗi **42** hay toàn bộ tên key để tính slot? Vì sao?
3. Hai key có tag **{42}** và **{0042}** có chắc chắn cùng slot không?
4. Nếu cả triệu key của ứng dụng mang tag **{all}**, việc bổ sung master có tự chia bớt tải cho các key đó không?
5. Vì sao **HSET profile field value** không gặp CROSSSLOT giữa các field của cùng Hash?
6. Một transaction cập nhật hai user ở hai slot khác nhau cần thay đổi gì về thiết kế nghiệp vụ hoặc lưu trữ?
7. Khi slot chuyển từ master A sang master B, hash slot của một key có tag không đổi có thay đổi không?
8. Vì sao đo số slot mỗi master thôi chưa đủ kết luận phân bố dữ liệu và tải đã cân bằng?

### Gợi ý trả lời ngắn

1. Vì Redis Cluster băm **toàn bộ tên key** nếu không có hash tag hợp lệ.
2. Băm **toàn bộ tên key** vì cặp ngoặc đầu tiên rỗng.
3. **Không.** Hai chuỗi tag khác nhau; có thể vô tình trùng slot nhưng không được bảo đảm.
4. **Không.** Một slot luôn thuộc một master tại thời điểm ổn định; cần thay đổi cách phân nhóm/kiến trúc dữ liệu để chia tải trong một hot slot.
5. Các field nằm **bên trong cùng một Redis key** và không có slot riêng.
6. Cần chọn ranh giới co-location khác hoặc dùng cơ chế phối hợp/phân tán ngoài transaction Redis đơn node phù hợp yêu cầu.
7. **Không.** Hash của key ra cùng slot; chỉ thay đổi master đang sở hữu slot.
8. Vì số key, kích thước dữ liệu và tần suất truy cập có thể rất lệch dù số slot bằng nhau.

Hash tag là công cụ định tuyến đơn giản nhưng có ảnh hưởng lớn tới thiết kế Redis Cluster. **Tag càng rộng**, càng dễ đặt nhiều key cùng chỗ cho thao tác đa khóa, nhưng càng có nguy cơ dồn dữ liệu và lưu lượng lên một slot. **Tag càng hẹp**, tải càng có cơ hội phân tán, nhưng các giao dịch/lệnh cần nhiều key có thể vượt ranh giới shard. Chọn tag theo **đơn vị nghiệp vụ phải xử lý cùng nhau**, kiểm chứng slot bằng Redis và đo tải theo master là cách khai thác cơ chế này hiệu quả khi xây dựng cache, giao dịch, Streams và hệ thống Java sử dụng Redis Cluster.
