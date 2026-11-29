# Vai trò bộ nhớ chính và lưu trữ bền vững trong Redis

Redis thường được gọi là *cơ sở dữ liệu trong bộ nhớ* (*in-memory data store*). Cách gọi này nhấn mạnh rằng Redis phục vụ các thao tác trên dữ liệu chủ yếu từ **RAM**, nhưng không có nghĩa Redis chỉ tồn tại trong RAM hoặc không thể khôi phục dữ liệu khi tiến trình dừng. Redis còn có các cơ chế ghi dữ liệu xuống bộ nhớ lưu trữ bền vững, điển hình là **RDB** và **AOF**.

Trong phạm vi học về hệ thống dữ liệu khóa–giá trị Redis, việc phân biệt RAM, cơ chế lưu bền và sao lưu giúp trả lời ba câu hỏi quan trọng:

1. Vì sao Redis phù hợp để phục vụ cache, session, bộ đếm và các cấu trúc dữ liệu cần truy cập nhanh?
2. Điều gì còn lại sau khi Redis bị dừng đột ngột hoặc máy chủ mất điện?
3. Nên chọn cách cấu hình nào khi dữ liệu có thể tái tạo và khi dữ liệu phải được phục hồi?

## 1. Hai vai trò khác nhau: RAM để phục vụ, đĩa để khôi phục

Trong cách triển khai Redis thông thường, **bộ dữ liệu đang hoạt động** (keyspace) cùng các cấu trúc String, Hash, List, Set, Sorted Set và Streams được duy trì trong RAM. Khi ứng dụng gọi `GET`, `HGET`, `ZADD` hoặc `XREAD`, Redis thao tác trực tiếp với cấu trúc dữ liệu trong bộ nhớ, thay vì tìm và đọc một bản ghi trên đĩa cho từng yêu cầu.

Điều này mang lại độ trễ rất thấp và tốc độ xử lý cao, nhưng bộ nhớ RAM có các giới hạn:

- **Dung lượng:** dữ liệu, metadata, bộ nhớ cho client, replication và các tác vụ nền cùng tiêu thụ RAM.
- **Tính dễ mất:** nội dung RAM của tiến trình không còn khi tiến trình kết thúc hoặc máy chủ mất nguồn.
- **Chi phí:** lưu toàn bộ tập dữ liệu trong RAM đòi hỏi tính toán dung lượng và chính sách loại bỏ khóa phù hợp.

Ngược lại, **bộ nhớ lưu trữ bền vững** như SSD/HDD có nhiệm vụ giữ lại trạng thái có thể dùng để nạp lại dữ liệu sau khi Redis khởi động. Redis không biến thành một cơ sở dữ liệu đọc đĩa theo từng truy vấn chỉ vì đã bật persistence: các tệp RDB/AOF chủ yếu phục vụ việc **khôi phục**, còn thao tác đọc/ghi bình thường vẫn diễn ra trên dữ liệu trong RAM.

```mermaid
flowchart LR
    App["Ứng dụng: GET, SET, HSET, XADD"] -->|Yêu cầu| Mem["Redis: dữ liệu đang phục vụ trong RAM"]
    Mem -->|Snapshot theo thời điểm| RDB[("Tệp RDB trên đĩa")]
    Mem -->|Ghi nhật ký các thay đổi| AOF[("Nhật ký AOF trên đĩa")]
    RDB -->|Nạp khi khởi động nếu dùng RDB| Restore["Khôi phục trạng thái Redis"]
    AOF -->|Phát lại / nạp nếu dùng AOF| Restore
    Restore --> Mem
```

Sơ đồ mô tả **hai con đường lưu bền khác nhau**. Một triển khai có thể tắt cả hai, bật RDB, bật AOF hoặc bật đồng thời. Trình tự phục hồi phụ thuộc cấu hình thực tế; khi cả RDB và AOF được bật và AOF hợp lệ, Redis thường ưu tiên AOF vì nó có khả năng chứa những thay đổi mới hơn snapshot RDB.

### Ví dụ: một giỏ hàng tồn tại ở đâu?

```redis
SET cart:42 "{\"itemIds\":[101,205],\"quantity\":2}"
EXPIRE cart:42 1800
GET cart:42
TTL cart:42
```

Khóa `cart:42` được truy cập từ RAM và có thời hạn tồn tại khoảng 30 phút. Có bật persistence hay không là một quyết định **độc lập** với việc khóa có TTL: RDB/AOF có thể lưu thông tin hết hạn, nhưng khi quá thời điểm hết hạn, khóa sẽ không còn hợp lệ sau khi khôi phục. Persistence không có nghĩa mọi khóa được giữ vĩnh viễn.

## 2. Vì sao in-memory tạo ra lợi thế hiệu năng?

Redis loại bỏ phần lớn chi phí truy xuất ngẫu nhiên tới đĩa trên đường xử lý thông thường. Các thao tác đơn giản trên key/value và các cấu trúc dữ liệu được thiết kế để thực hiện rất nhanh. Độ trễ vẫn phụ thuộc mạng, kích thước giá trị, độ phức tạp của lệnh, số lượng client và tải hệ thống; không phải mọi lệnh Redis đều có chi phí như nhau.

Chẳng hạn:

| Tình huống | Vai trò của RAM | Hệ quả khi thiết kế |
| --- | --- | --- |
| Đọc cache sản phẩm thường xuyên | Trả lời trực tiếp từ dữ liệu trong RAM | Giảm số lần truy vấn cơ sở dữ liệu nguồn |
| Tăng bộ đếm lượt xem | Cập nhật giá trị của một khóa ngay trong bộ nhớ | Phù hợp với nhiều lượt cập nhật nhỏ |
| Đọc Hash hồ sơ người dùng | Lấy trường cần thiết trong cấu trúc Hash | Hạn chế phải xử lý cả đối tượng ở ứng dụng |
| Dùng Sorted Set cho bảng xếp hạng | Duy trì thứ tự có điểm số trong RAM | Truy vấn thứ hạng nhanh nếu thiết kế khóa tốt |
| Dùng Stream cho luồng sự kiện | Lưu bản ghi và metadata của Stream trong bộ nhớ | Phải quản lý tăng trưởng dữ liệu và chính sách giữ bản ghi |

Điểm cần ghi nhớ: **in-memory là lựa chọn về cách phục vụ dữ liệu; durability là mức độ có thể phục hồi sau sự cố**. Hai đặc tính liên quan nhưng không thay thế cho nhau.

## 3. RDB: chụp ảnh dữ liệu tại từng thời điểm

**RDB (Redis Database snapshot)** tạo một ảnh chụp nhất quán của tập dữ liệu tại một thời điểm và lưu thành tệp dạng nhị phân, thường có tên `dump.rdb`. Khi Redis khởi động với cấu hình thích hợp, nó có thể nạp tệp đó vào RAM.

Redis thường tạo snapshot bằng công việc nền (`BGSAVE`). Trên các hệ điều hành hỗ trợ `fork`, tiến trình con ghi snapshot trong khi tiến trình chính tiếp tục phục vụ yêu cầu; cơ chế *copy-on-write* giúp hai tiến trình dùng chung nhiều trang bộ nhớ cho tới khi có thay đổi.

Ví dụ cấu hình:

```conf
# Ví dụ minh họa, không phải giá trị mặc định cho mọi phiên bản
save 300 10
save 60 10000
```

Các điều kiện trên có nghĩa Redis có thể tạo snapshot khi trong khoảng thời gian chỉ định có ít nhất số lần thay đổi tương ứng: 10 lần trong 300 giây **hoặc** 10.000 lần trong 60 giây. Đây là điều kiện kích hoạt snapshot, không phải lời hứa rằng từng lần ghi đã được đồng bộ xuống đĩa ngay lập tức.

**Ưu điểm của RDB:**

- Tệp snapshot gọn, thuận tiện để sao lưu, chuyển bản sao và khởi động lại với một ảnh dữ liệu.
- Ít phải ghi đĩa liên tục hơn so với nhật ký ghi từng thay đổi.
- Hữu ích cho khôi phục theo mốc thời gian đã lưu và cho môi trường cần kiểm soát chi phí I/O.

**Giới hạn của RDB:**

- Những thay đổi phát sinh **sau snapshot thành công gần nhất** có thể mất nếu máy chủ gặp sự cố trước snapshot kế tiếp.
- Tạo snapshot cần CPU, I/O và bộ nhớ bổ sung; khi dữ liệu bị sửa nhiều trong lúc `BGSAVE` chạy, *copy-on-write* có thể làm tăng mức sử dụng RAM.
- Snapshot chỉ cho biết trạng thái tại mốc chụp, không ghi riêng lịch sử từng thao tác.

Ví dụ: snapshot thành công lúc **10:00**, các lệnh ghi tiếp tục đến **10:07**, máy chủ mất nguồn lúc **10:08**. Nếu chỉ sử dụng RDB và chưa có snapshot mới thành công, quá trình phục hồi có thể chỉ đưa dữ liệu về trạng thái lúc **10:00**. Đây là **cửa sổ có thể mất dữ liệu** (*data-loss window*) của RDB.

## 4. AOF: ghi lại những thay đổi để có thể phát lại

**AOF (Append Only File)** ghi thông tin các thao tác làm thay đổi dữ liệu vào nhật ký trên đĩa. Khi khởi động lại, Redis sử dụng thông tin trong AOF để dựng lại trạng thái dữ liệu. Sau khi nhật ký tăng kích thước, Redis có thể **rewrite AOF** để tạo biểu diễn gọn hơn của trạng thái hiện tại, giảm lượng dữ liệu phải giữ và khôi phục.

Ví dụ cấu hình:

```conf
appendonly yes
appendfsync everysec
```

Ở đây cần phân biệt **ghi lệnh vào bộ đệm/hệ điều hành** với **`fsync` để yêu cầu hệ điều hành đồng bộ xuống thiết bị lưu trữ**. Redis hỗ trợ ba chính sách phổ biến:

| `appendfsync` | Ý nghĩa | Đánh đổi chính |
| --- | --- | --- |
| `always` | Yêu cầu đồng bộ dữ liệu AOF với mỗi lần ghi liên quan | Chi phí I/O và độ trễ cao hơn; tăng mức bảo vệ trước sự cố |
| `everysec` | Đồng bộ AOF định kỳ, thường khoảng mỗi giây | Cân bằng phổ biến; vẫn có thể mất các cập nhật rất gần thời điểm sự cố |
| `no` | Để hệ điều hành quyết định thời điểm đồng bộ | Hiệu năng có thể tốt hơn nhưng cửa sổ mất dữ liệu khó dự đoán hơn |

Lựa chọn `everysec` thường được mô tả là có **nguy cơ mất khoảng một giây ghi gần nhất khi xảy ra sự cố**, nhưng đây là mức xấp xỉ, không phải cam kết mất tối đa chính xác một giây trong mọi loại lỗi. `always` cũng không thay thế cho phần cứng đáng tin cậy, sao lưu, giám sát và quy trình kiểm tra phục hồi.

Trong các phiên bản Redis mới, AOF có thể được quản lý dưới dạng nhiều thành phần (chẳng hạn tệp base và các tệp tăng dần) cùng metadata liên quan, thay vì luôn là một tệp đơn giản. Vì vậy khi sao lưu hoặc khôi phục, cần làm theo cách tổ chức tệp AOF của **phiên bản Redis đang chạy**, tránh giả định chỉ cần sao chép tùy ý một tệp.

**Ưu điểm của AOF:**

- Có thể phục hồi trạng thái gần thời điểm sự cố hơn so với RDB chụp thưa.
- Có các mức đánh đổi rõ ràng giữa độ trễ ghi và mức bảo vệ dữ liệu thông qua `appendfsync`.
- Có cơ chế rewrite để kiểm soát dung lượng nhật ký.

**Giới hạn của AOF:**

- Ghi xuống thiết bị lưu trữ thường xuyên hơn, tạo thêm I/O và có thể ảnh hưởng độ trễ.
- Nhật ký có thể tăng nhanh, nhất là khi khối lượng cập nhật lớn; rewrite cần tài nguyên.
- Nếu file hoặc ổ đĩa lỗi, hết dung lượng hay cấu hình không đúng, AOF vẫn có nguy cơ không đảm bảo khả năng phục hồi.

## 5. So sánh và kết hợp RDB với AOF

| Tiêu chí | Không bật persistence | Chỉ RDB | Chỉ AOF | RDB + AOF |
| --- | --- | --- | --- | --- |
| Dữ liệu còn sau khi restart | Thường không | Theo snapshot gần nhất | Theo nội dung AOF hợp lệ | Theo cơ chế khôi phục được ưu tiên; thường AOF |
| Mức dữ liệu có thể mất khi sự cố | Có thể mất toàn bộ dữ liệu trong RAM | Các thay đổi sau snapshot | Phụ thuộc `appendfsync` và điều kiện sự cố | Vẫn phụ thuộc cấu hình AOF và khả năng sử dụng các tệp |
| Chi phí ghi đĩa | Thấp nhất | Theo mỗi đợt snapshot | Liên tục theo thao tác thay đổi và đợt sync | Có chi phí của cả hai cơ chế |
| Độ thuận tiện khi sao lưu ảnh dữ liệu | Không có ảnh tự sinh | RDB phù hợp | Cần xử lý theo định dạng/bộ tệp AOF | Có thể dùng snapshot và chiến lược sao lưu AOF phù hợp |
| Tình huống phù hợp | Cache tái tạo được | Cho phép quay về mốc snapshot | Ưu tiên khôi phục gần thời điểm sự cố | Cần cả snapshot và nhật ký cập nhật |

**Bật cả RDB và AOF không có nghĩa mọi lệnh ghi đều có hai bản sao an toàn ngay lập tức**. Redis vẫn phục vụ dữ liệu chủ yếu trong RAM, và các mức độ bền vững phụ thuộc thời điểm snapshot, chính sách fsync, trạng thái ổ đĩa và sự cố cụ thể.

Ngoài cách dùng đồng thời, một số phiên bản/cấu hình còn hỗ trợ lưu phần nền của AOF bằng biểu diễn kiểu RDB trong quá trình rewrite (thường gọi là *RDB preamble*). Đây là một chi tiết tối ưu cơ chế khôi phục AOF, không phải một chế độ cơ sở dữ liệu đọc trực tiếp từ đĩa.

## 6. Điều gì xảy ra khi Redis dừng hoặc gặp sự cố?

Hãy xét chuỗi sự kiện:

1. Lúc **09:00**, Redis có snapshot RDB thành công.
2. Lúc **09:04**, ứng dụng chạy `SET order:501 pending` và Redis trả lời thành công.
3. Lúc **09:04:00.5**, máy chủ mất nguồn.
4. Redis khởi động lại và nạp dữ liệu theo cấu hình persistence.

Kết quả phụ thuộc chế độ đang bật:

- **Không có persistence:** `order:501` không thể được dựng lại từ RAM đã mất; ứng dụng phải lấy lại dữ liệu từ nguồn khác nếu có.
- **Chỉ RDB:** `order:501` sẽ không xuất hiện trong bản snapshot lúc 09:00. Nếu không có snapshot sau thời điểm ghi, cập nhật đó mất khi phục hồi.
- **AOF `everysec`:** lệnh có thể đã hoặc chưa được đồng bộ xuống đĩa trước khi mất nguồn; vì vậy không thể suy từ phản hồi `OK` rằng cập nhật chắc chắn đã sống sót sau mất điện.
- **AOF `always`:** Redis nỗ lực đồng bộ thường xuyên hơn, đổi lấy chi phí ghi. Vẫn cần xét lỗi phần cứng, hệ thống tệp và các điều kiện vận hành.

Có ba khái niệm cần tách bạch:

| Khái niệm | Câu hỏi cần trả lời |
| --- | --- |
| **Acknowledgement** (xác nhận ghi) | Redis đã trả lời lệnh ghi cho client chưa? |
| **Durability** (lưu bền) | Sau lỗi tiến trình/máy chủ, cập nhật có còn trong dữ liệu phục hồi không? |
| **Availability** (sẵn sàng phục vụ) | Khi một Redis node bị lỗi, hệ thống có node khác để tiếp tục nhận yêu cầu không? |

Một lần ghi được xác nhận chưa chắc đã được `fsync`. Replication và failover có thể tăng khả năng sẵn sàng nhưng **không tự động biến mọi ghi thành durable**: Redis replication thông thường là bất đồng bộ nên bản sao có thể chưa nhận được những thay đổi mới nhất khi sự cố xảy ra.

Tương tự, giao dịch `MULTI`/`EXEC` giúp nhóm các lệnh theo ngữ nghĩa thực thi của Redis nhưng **không tự động thay thế cấu hình persistence**.

## 7. TTL, eviction, replication và backup liên quan thế nào?

Đây là những cơ chế dễ bị nhầm với lưu bền:

| Cơ chế | Mục tiêu chính | Có thay cho persistence không? |
| --- | --- | --- |
| **TTL / expire** | Xác định thời điểm khóa hết hiệu lực | Không. Thông tin hết hạn có thể được lưu, nhưng khóa vẫn hết hạn theo thời gian thực |
| **Eviction** | Thu hồi RAM khi vượt chính sách giới hạn bộ nhớ | Không. Khóa bị loại khỏi bộ dữ liệu; persistence không phải kho lưu trữ để tự lấy lại khóa đã eviction |
| **Replication** | Có bản sao dữ liệu ở node khác để hỗ trợ đọc/failover | Không. Độ trễ đồng bộ và thao tác xóa có thể lan sang bản sao |
| **RDB / AOF** | Tạo dữ liệu cho quá trình phục hồi sau restart/sự cố | Là cơ chế lưu bền của Redis, nhưng không tự động tạo backup ngoại vi |
| **Backup độc lập** | Giữ bản sao có thể khôi phục từ nơi/thời điểm khác | Bổ sung cho persistence, giúp xử lý lỗi người dùng, hỏng dữ liệu hoặc mất toàn bộ máy chủ |

Khi dùng TTL, Redis lưu thời điểm hết hạn theo cách cho phép đánh giá lại sau khi khởi động. Ví dụ một session còn 5 phút lúc máy dừng, nhưng máy khởi động 20 phút sau thì session đã hết hạn; không được cộng lại 5 phút chỉ vì vừa restart.

Khi cấu hình `maxmemory`, Redis có thể từ chối một số lệnh cần cấp phát thêm bộ nhớ (chính sách `noeviction`) hoặc loại bỏ khóa theo một chính sách như `allkeys-lru`, `allkeys-lfu`, `volatile-ttl`. Sử dụng eviction cho cache thường hợp lý hơn so với dùng nó cho dữ liệu nghiệp vụ cần lưu giữ đầy đủ.

**Không đồng nhất replication với backup.** Nếu ứng dụng vô tình xóa khóa hoặc dữ liệu bị thay đổi không mong muốn, các thay đổi đó có thể được nhân bản sang replica. Một kế hoạch phục hồi tốt cần backup tách khỏi node hiện tại, quản lý thời gian giữ bản sao và diễn tập restore.

## 8. Theo dõi RAM và tình trạng lưu bền khi vận hành

Một Redis có persistence vẫn có thể hết RAM. Dung lượng cần dự trù không chỉ gồm tổng kích thước value, mà còn có key, metadata, cấu trúc dữ liệu, memory allocator, client buffers, replication buffers và chi phí phát sinh khi snapshot/AOF rewrite.

Một số lệnh hữu ích để kiểm tra:

```bash
# Xem cấu hình lưu bền hiệu lực (tùy quyền hạn của máy chủ)
redis-cli CONFIG GET save
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync

# Xem trạng thái snapshot, AOF, tiến trình lưu nền, lỗi gần đây...
redis-cli INFO persistence

# Xem chỉ số RAM và chính sách giới hạn bộ nhớ
redis-cli INFO memory
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy

# Xem mốc RDB save gần nhất và ước lượng bộ nhớ một khóa
redis-cli LASTSAVE
redis-cli MEMORY USAGE cart:42
```

Những chỉ số nên hiểu:

- `used_memory`: bộ nhớ do Redis allocator quản lý; không bằng toàn bộ RAM thực tế mà hệ điều hành báo cho tiến trình.
- `used_memory_rss`: dung lượng bộ nhớ resident theo góc nhìn hệ điều hành; có thể lớn hơn do fragmentation và các overhead.
- `rdb_last_bgsave_status` và `rdb_last_save_time`: dấu hiệu snapshot gần nhất có thành công và được ghi vào thời điểm nào.
- `aof_enabled` và `aof_last_write_status`: AOF có bật không và tình trạng ghi gần đây.
- `rdb_bgsave_in_progress`, `aof_rewrite_in_progress`: liệu tác vụ lưu nền có đang chạy.

Không nên chỉ kiểm tra rằng `appendonly yes` đã được bật rồi xem hệ thống là an toàn. Cần theo dõi lỗi ghi, tình trạng đầy đĩa, thời gian hoàn thành các tác vụ nền, không gian trống, độ trễ và **kiểm tra khả năng restore từ bản sao lưu thật**.

### Ví dụ cấu hình minh họa cho dữ liệu cần khôi phục

```conf
# redis.conf - chỉ là ví dụ để học, cần điều chỉnh theo workload và tài nguyên
save 300 10
appendonly yes
appendfsync everysec

# Giá trị maxmemory phải được tính từ RAM thực tế và phần headroom
maxmemory 2gb
maxmemory-policy noeviction
```

Cấu hình trên kết hợp snapshot và AOF để phục hồi, đồng thời ưu tiên **báo lỗi khi không còn đủ chỗ cấp phát** thay vì tự động eviction khóa. Nó không đảm bảo không mất dữ liệu trong mọi sự cố; `everysec` vẫn có cửa sổ rủi ro. `maxmemory 2gb` chỉ là ví dụ và không đảm bảo mức sử dụng RAM thực tế của toàn tiến trình luôn dưới 2 GB.

Nếu Redis chỉ là cache của dữ liệu đã lưu chắc chắn ở nơi khác, chính sách eviction như `allkeys-lru` hoặc `allkeys-lfu` có thể phù hợp hơn. Với Redis làm nơi lưu dữ liệu nghiệp vụ quan trọng, cần đánh giá rõ yêu cầu mất dữ liệu tối đa, độ trễ, sao lưu và phương án dự phòng trước khi dùng làm nguồn dữ liệu chính.

## 9. Chọn mức lưu bền theo yêu cầu nghiệp vụ

Việc lựa chọn nên bắt đầu từ hai mục tiêu:

- **RPO (Recovery Point Objective):** hệ thống chấp nhận mất tối đa bao nhiêu dữ liệu khi xảy ra sự cố? RPO càng nhỏ càng đòi hỏi thiết kế và cơ chế ghi bền chặt chẽ hơn.
- **RTO (Recovery Time Objective):** hệ thống cần khôi phục để phục vụ trở lại nhanh đến mức nào? Khối lượng dữ liệu, cách khôi phục AOF/RDB và hạ tầng dự phòng đều ảnh hưởng RTO.

| Trường hợp | Khả năng chấp nhận mất dữ liệu | Gợi ý tiếp cận |
| --- | --- | --- |
| Cache kết quả truy vấn có thể tải lại | Cao, vì nguồn chính vẫn còn | Có thể tắt persistence hoặc dùng RDB thưa; chọn eviction và TTL hợp lý |
| Session hoặc giỏ hàng có thể khôi phục một phần | Phụ thuộc trải nghiệm người dùng | Cân nhắc AOF `everysec`, đồng thời có chiến lược xử lý session/giỏ hàng bị mất |
| Bộ đếm thống kê tổng hợp | Tùy khả năng tái tính | Dùng RDB hoặc AOF tùy RPO; định kỳ đồng bộ về nguồn bền vững nếu cần |
| Queue/Stream phục vụ tác vụ quan trọng | Thường thấp | Bật persistence phù hợp, replica, backup; ứng dụng cần retry, idempotency và xử lý ghi lặp |
| Số dư tiền hoặc sổ cái cần bảo toàn nghiêm ngặt | Rất thấp hoặc gần như bằng không | Không nên coi cấu hình Redis đơn lẻ là bảo đảm duy nhất; dùng nguồn dữ liệu có cam kết giao dịch và độ bền đáp ứng yêu cầu |

Không tồn tại một cấu hình persistence tối ưu cho mọi hệ thống. Ghi xuống đĩa thường xuyên hơn giúp giảm cửa sổ rủi ro nhưng tiêu tốn tài nguyên; snapshot thưa giúp giảm I/O nhưng làm tăng lượng dữ liệu có thể mất; nhiều replica nâng tính sẵn sàng nhưng không thay thế bản sao lưu độc lập.

## 10. Bài thực hành và câu hỏi tự kiểm tra

Với **Redis chạy trong môi trường thực hành**, có thể quan sát khóa, TTL và các chỉ số lưu bền:

```bash
redis-cli SET lab:counter 1
redis-cli INCR lab:counter
redis-cli EXPIRE lab:counter 600
redis-cli GET lab:counter
redis-cli TTL lab:counter
redis-cli INFO persistence
redis-cli LASTSAVE
```

Sau đó kiểm tra cấu hình RDB/AOF và thử khởi động lại một instance riêng để quan sát dữ liệu có được nạp lại không. Nếu muốn kiểm tra hành vi khi **crash**, cần phân biệt với shutdown bình thường: thao tác tắt Redis có kiểm soát có thể kích hoạt lưu dữ liệu, dẫn tới kết quả khác với sự cố mất nguồn. Không thực hiện thử nghiệm ngắt đột ngột trên Redis đang phục vụ người dùng thật.

Tự trả lời các câu hỏi sau:

1. Redis đang ghi AOF thì dữ liệu có tự động được đọc từ tệp AOF cho mỗi lệnh `GET` không? Vì sao?
2. Vì sao `SET` trả về `OK` không đủ để khẳng định dữ liệu chắc chắn tồn tại sau khi mất nguồn?
3. Trong ví dụ snapshot lúc 10:00 và crash lúc 10:08, dữ liệu nào có nguy cơ mất nếu chỉ dùng RDB?
4. Vì sao một replica và một bản backup độc lập giải quyết hai loại rủi ro khác nhau?
5. Khi dùng Redis chỉ để cache, vì sao việc chấp nhận eviction có thể hợp lý, trong khi với dữ liệu tài chính thì không?

**Điểm cốt lõi:** Redis dùng **RAM để cung cấp tốc độ**, còn **RDB/AOF để hỗ trợ khôi phục trạng thái** sau sự cố. Độ bền thực tế luôn là kết quả của cấu hình, thời điểm dữ liệu được ghi xuống thiết bị, chính sách TTL/eviction, hạ tầng và quy trình backup/restore. Hiểu ranh giới này là nền tảng để thiết kế cache, persistence, replication và kế hoạch vận hành Redis an toàn.
