# Đối soát dữ liệu, chuyển lưu lượng và kế hoạch quay lui khi sao lưu hoặc nâng cấp Redis

## 1. Bối cảnh và mục tiêu

Trong một đợt nâng cấp Redis, đổi máy chủ, chuyển từ Redis đơn lẻ sang Sentinel/Cluster hoặc phục hồi từ bản sao lưu, việc khởi động được instance đích mới chỉ xác nhận rằng Redis có thể chạy. Hệ thống chỉ thực sự sẵn sàng phục vụ khi **dữ liệu cần giữ đã được đối soát**, **ứng dụng được chuyển sang đích mới đúng thứ tự** và **có phương án phục hồi nếu xảy ra lỗi**.

Redis là cơ sở dữ liệu khóa–giá trị nhưng mỗi kiểu dữ liệu có ngữ nghĩa riêng: String có thể giữ phiên đăng nhập hay bộ đếm, Hash giữ thuộc tính giỏ hàng, Set lưu thành viên, Sorted Set duy trì bảng xếp hạng, Streams lưu sự kiện và trạng thái consumer group. Cùng với đó là TTL, eviction, cơ chế ghi bền RDB/AOF, replication, Redis Cluster và cách Java client giữ kết nối. Một phép so sánh số lượng khóa không thể chứng minh tất cả thành phần này đã được chuyển chính xác.

Sau bài học, người học có thể:

1. Xác định dữ liệu nào bắt buộc giữ nguyên, dữ liệu nào có thể tái tạo và đặt RPO/RTO tương ứng.
2. Thiết kế phép đối soát có khả năng giải thích các sai lệch do TTL, ghi đồng thời, dữ liệu lớn và trạng thái Streams.
3. Lập quy trình chuyển lưu lượng Redis theo từng giai đoạn với điểm dừng, người chịu trách nhiệm và tiêu chí chấp nhận.
4. Phân biệt quay lui trước khi mở ghi trên đích mới với quay lui sau khi đã có dữ liệu mới; chọn biện pháp tránh mất ghi.
5. Thực hiện diễn tập, theo dõi sau chuyển đổi và lưu bằng chứng đủ để vận hành hoặc kiểm toán.

## 2. Hiểu rõ chính xác dữ liệu cần bảo toàn

Trước khi chọn kỹ thuật sao chép, phải trả lời: Redis đang đóng vai trò **cache có thể tái tạo**, **kho dữ liệu vận hành quan trọng**, hay **nền tảng luồng sự kiện**? Mức bảo đảm cho mỗi vai trò khác nhau.

| Loại dữ liệu | Ví dụ | Mức kiểm tra và yêu cầu phục hồi |
|---|---|---|
| Cache đọc xuyên (read-through) | Thông tin sản phẩm có nguồn gốc ở database chính | Chấp nhận tái tạo theo nguồn; cần đo cache miss, tải database sau chuyển đổi và TTL |
| Phiên đăng nhập, token | String chứa session, token thu hồi | Kiểm tra tồn tại, giá trị và thời điểm hết hạn; mất hoặc kéo dài TTL đều có thể gây lỗi/bất lợi bảo mật |
| Bộ đếm, hạn mức | String dùng INCR, rate limit | Cần kiểm tra giá trị, TTL, thứ tự cập nhật và tình huống ghi trùng/lọt |
| Dữ liệu nghiệp vụ | Hash giỏ hàng, Set quyền, Sorted Set thứ tự ưu tiên | Đối soát đầy đủ theo khóa quan trọng và nội dung logic; xác định nguồn chân lý khi có xung đột |
| Hàng đợi/luồng | Stream đơn hàng, consumer group và Pending Entries List (PEL) | Kiểm tra entry ID, payload, group, consumer pending và tiến trình xử lý; tránh mất hoặc xử lý lại sự kiện ngoài kiểm soát |
| Khóa phân tán | Key với SET NX PX và token sở hữu | TTL và quyền sở hữu rất nhạy cảm; nên hết hạn/khởi tạo lại một cách có kiểm soát hoặc chặn tác vụ phụ thuộc trong lúc chuyển đổi |

Ví dụ, key **cache:product:42** có thể xóa và tải lại từ hệ quản trị dữ liệu chính. Nhưng key **order:sequence** dùng cấp số thứ tự hay Stream **orders:events** không thể tùy tiện tái tạo nếu nó là nguồn duy nhất về trạng thái hoặc sự kiện chưa xử lý.

Các chỉ tiêu thường dùng:

- **RPO (Recovery Point Objective)**: lượng dữ liệu tối đa chấp nhận mất, tính theo thời điểm hoặc số thao tác. Nếu nghiệp vụ yêu cầu RPO = 0 cho các lệnh đã xác nhận, kế hoạch phải chứng minh không có ghi bị bỏ sót trong điểm cắt; Redis replication bất đồng bộ tự nó không bảo đảm RPO = 0.
- **RTO (Recovery Time Objective)**: thời gian gián đoạn tối đa có thể chấp nhận từ lúc bắt đầu sự cố đến khi dịch vụ trở lại mức vận hành yêu cầu.
- **Cửa sổ quay lui**: khoảng thời gian còn giữ được đường quay về và có khả năng đối soát mọi ghi mới. Cửa sổ này có thể kết thúc trước khi hạ tầng cũ bị xóa, vì dữ liệu giữa hai bên đã phân kỳ.

Cần lập danh mục prefix/keyspace, kiểu dữ liệu, mục đích, chủ sở hữu, chính sách TTL, nguồn chân lý, tính chất ghi đồng thời và mức ưu tiên. Với Redis Cluster, danh mục phải tính cả các hash slot trên toàn bộ primary; với Redis standalone, cần xét từng logical database được dùng.

## 3. Những điều một bản sao lưu hoặc replica chưa chứng minh được

Redis cung cấp nhiều đường đưa dữ liệu sang đích, nhưng chúng có điểm nhất quán khác nhau:

| Phương án | Điều được bảo toàn | Giới hạn cần kiểm chứng |
|---|---|---|
| RDB/BGSAVE | Ảnh chụp dữ liệu tại một thời điểm logic của quá trình fork | Các ghi diễn ra sau thời điểm chụp không nằm trong RDB; cần kiểm tra kết quả lưu và độ tương thích bản RDB với Redis đích |
| AOF | Chuỗi thao tác ghi phục hồi trạng thái theo chính sách append/fsync | Vẫn có cửa sổ mất dữ liệu tùy cấu hình fsync; thao tác sao lưu phải xét cấu trúc AOF hiện hành và quá trình rewrite |
| Replica của nguồn | Có thể nhận các thay đổi liên tục từ primary và bắt kịp trước cắt | Replication mặc định bất đồng bộ; độ trễ và nguy cơ mất ghi vẫn tồn tại; chỉ áp dụng khi phiên bản và topology hỗ trợ |
| Sao chép logic từng key | Có thể chuyển có chọn lọc theo prefix hoặc kiểu dữ liệu | SCAN không tạo snapshot; ghi đồng thời, TTL, khối dữ liệu lớn và trạng thái bổ sung dễ tạo sai lệch |
| Tái tạo cache | Khởi động đích trống và để ứng dụng làm ấm | Có thể gây cache stampede, tăng tải database gốc hoặc thay đổi hành vi timeout |

**Không đồng nhất “backup hợp lệ” với “migration hoàn chỉnh”.** Một RDB được nạp thành công chưa chứng minh các ghi trong thời gian restore đã tới đích, cũng không chứng minh ACL, cấu hình maxmemory, TLS, module, script/function, topology hay thông số kết nối Java đã tương đương. Những thành phần ngoài dữ liệu cần được kiểm tra và triển khai riêng.

Trong nâng cấp phiên bản, phải xem hướng hỗ trợ đọc RDB/AOF, cú pháp cấu hình, module, ACL, client và thay đổi hành vi của phiên bản đích. Không mặc định có thể hạ phiên bản Redis bằng cách mở lại tệp dữ liệu được phiên bản mới ghi. Khả năng quay lui thực tế thường dựa trên bản sao lưu **trước nâng cấp** và hạ tầng cũ còn tương thích.

## 4. Tiền kiểm trước ngày chuyển đổi

Một tài liệu tiền kiểm nên có ít nhất các mục sau:

| Nhóm | Câu hỏi cần được trả lời | Bằng chứng |
|---|---|---|
| Dữ liệu | Những prefix, kiểu dữ liệu, DB, slot nào sẽ được chuyển? Có key không TTL hoặc key dung lượng lớn không? | Bảng phân loại, thống kê trên từng primary/DB, danh sách key quan trọng |
| Ghi bền | RDB/AOF đang bật như thế nào? Bản backup nào đã restore thử thành công? | Thời điểm và kết quả backup, mã định danh bản lưu, kết quả diễn tập restore |
| Khả năng tương thích | Phiên bản nguồn/đích, module, ACL, Lua script, Redis Functions, Redis client có tương thích không? | Ma trận tương thích và kiểm thử ứng dụng |
| Topology | Standalone, Sentinel hay Cluster? Slot/replica có đủ, trạng thái cluster có ổn định không? | INFO replication, CLUSTER INFO, CLUSTER SLOTS và sơ đồ kết nối |
| Tài nguyên | CPU, RAM, disk, persistence I/O, băng thông, maxmemory, eviction policy của đích đã đạt yêu cầu? | Số đo tải thực tế và phép thử áp lực |
| Ứng dụng | Java client có pool, cache DNS, topology refresh, retry, timeout và connection draining như thế nào? | Cấu hình kiểm thử và kết quả chuyển endpoint |
| Vận hành | Ai cho phép cắt, ai xác nhận dữ liệu, ai sở hữu ứng dụng và ai quyết định quay lui? | Runbook có người phụ trách, ngưỡng cảnh báo, kênh liên lạc |
| An toàn | Có xác thực, TLS, phân quyền và nơi lưu backup bảo vệ dữ liệu nhạy cảm? | Kiểm tra ACL/quyền truy cập, quy trình quản lý secret |

Dùng các lệnh đọc sau để thu thập trạng thái tại nguồn và đích. Ví dụ minh họa dùng hostname nội bộ; cần chạy với cơ chế xác thực/TLS phù hợp môi trường, tránh đặt mật khẩu vào lịch sử shell hoặc log.

~~~bash
# Chạy với từng endpoint tương ứng (nguồn, đích), lưu thời gian thu thập.
redis-cli -h redis-source.internal -p 6379 INFO server
redis-cli -h redis-source.internal -p 6379 INFO persistence
redis-cli -h redis-source.internal -p 6379 INFO replication
redis-cli -h redis-source.internal -p 6379 INFO keyspace
redis-cli -h redis-source.internal -p 6379 INFO stats

redis-cli -h redis-target.internal -p 6379 INFO server
redis-cli -h redis-target.internal -p 6379 INFO persistence
redis-cli -h redis-target.internal -p 6379 INFO replication
redis-cli -h redis-target.internal -p 6379 INFO keyspace
redis-cli -h redis-target.internal -p 6379 INFO stats
~~~

Với Redis Cluster, bổ sung **CLUSTER INFO** và **CLUSTER SLOTS** tại các node thích hợp; kiểm tra đủ 16.384 slot được gán và cluster báo trạng thái hoạt động bình thường. Một lần chạy SCAN từ một node Cluster không quét được toàn cụm: cần thu thập trên từng primary quản lý slot hoặc dùng công cụ hiểu topology Cluster. Tránh chạy các phép quét đầy đủ với mức song song không kiểm soát trong giờ cao điểm.

## 5. Thiết kế đối soát dữ liệu đáng tin cậy

### 5.1. Đặt cùng mốc nhất quán

Mâu thuẫn thường gặp: so nguồn lúc 10:00:00 nhưng so đích lúc 10:00:10, trong khi nguồn vẫn nhận ghi. Khi đó một key khác nhau chưa chắc là lỗi copy.

Có ba cách tạo mốc đối soát, theo thứ tự ưu tiên phụ thuộc kiến trúc:

1. **Cùng một ảnh chụp logic**: tạo snapshot, phục hồi vào môi trường kiểm tra và ghi lại dấu mốc snapshot. Phù hợp kiểm tra tính hợp lệ của backup, nhưng chưa bao phủ ghi mới sau snapshot.
2. **Replica bắt kịp một nguồn xác định**: chỉ so độ tiến triển replication khi cùng replication lineage; ghi nhận offset nguồn/replica, trạng thái kết nối và độ trễ. Khi cắt, chặn ghi nguồn, đợi mọi ghi đã được xác nhận tới đích rồi mới đối soát cuối.
3. **Đóng băng hoặc rào ghi ở tầng ứng dụng**: dừng các luồng ghi liên quan, đợi request đang chạy hoàn thành, tạo điểm cắt và so sánh khi tập dữ liệu ổn định. Nếu dùng cơ chế đồng bộ delta khác replication, phải có nhật ký thay đổi bền vững, có thứ tự và kiểm được kết quả áp dụng.

Dù dùng phương án nào, phải lưu **mốc thời gian, phương pháp chốt dữ liệu, phạm vi đã kiểm, danh sách ngoại lệ**. SCAN trên dữ liệu đang thay đổi có thể lặp key, bỏ qua key mới xuất hiện hoặc cho kết quả không phản ánh một thời điểm duy nhất. Vì thế bản quét khi còn ghi chỉ phù hợp làm kiểm tra sơ bộ; chốt chuyển đổi cần một rào nhất quán.

### 5.2. So sánh theo tầng, từ rẻ đến đắt

| Tầng kiểm tra | Cách làm | Kết luận hợp lệ |
|---|---|---|
| Topology và sức khỏe | Kiểm tra replica link, lag, cluster state, slot và các lỗi persistence | Đích có khả năng phục vụ trong kiến trúc dự kiến |
| Tổng thể | Số khóa theo DB/primary, tổng dung lượng, phân bố prefix/type, số key có TTL | Phát hiện mất mảng dữ liệu hoặc sai phạm vi copy |
| Mẫu có chủ đích | Đọc key quan trọng, key TTL ngắn, key lớn, key mới ghi, key sát thời điểm cắt | Phát hiện sai lệch có rủi ro cao |
| Đối soát toàn bộ | Liệt kê key ở một trạng thái đủ ổn định; so tập khóa và giá trị logic | Chứng minh tính tương đương trong phạm vi và mốc đã nêu |
| Ngữ nghĩa ứng dụng | Đọc/ghi thử, thao tác idempotency, nhận và ack sự kiện, đường cache miss | Kiểm tra hành vi mà so byte dữ liệu chưa phản ánh |

**DBSIZE bằng nhau không đồng nghĩa dữ liệu bằng nhau.** Hai bên đều có 100.000 key nhưng mỗi bên có thể thiếu một tập key khác nhau. Ngược lại, số khóa khác nhau đôi khi xuất phát từ TTL đang hết hạn hoặc eviction đã được chấp thuận. Không nên dùng số lượng khóa làm điều kiện duy nhất để cắt.

### 5.3. Chuẩn hóa kết quả theo kiểu dữ liệu

Muốn so checksum trên từng key, cần định nghĩa **biểu diễn logic chuẩn** và cách phân vùng tính toán, tránh phụ thuộc thứ tự trả về ngẫu nhiên:

| Kiểu Redis | Nội dung cần so | Cách chuẩn hóa gợi ý |
|---|---|---|
| String | Giá trị byte, có thể là nhị phân; bộ đếm và chuỗi đều là String | So bytes thực tế, không tự ép sang Unicode hoặc số |
| Hash | Tập field và giá trị của từng field | Sắp theo field (theo bytes), rồi ghép field/value có chiều dài rõ ràng |
| Set | Toàn bộ member | Sắp theo bytes của member; không phụ thuộc thứ tự SMEMBERS/SSCAN |
| Sorted Set | Tập member và score | Sắp theo member, so score theo ngữ nghĩa số của Redis; phân biệt mất member với đổi score |
| List | Thứ tự và toàn bộ phần tử | So từng vị trí, vì đổi thứ tự có thể thay đổi nghiệp vụ |
| Stream | Entry ID, field/value và thứ tự; trạng thái consumer group/PEL nếu được dùng | So entries và metadata group bằng quy tắc riêng |
| Key có TTL | Sự có mặt, chính sách không hết hạn hay hết hạn | So thời điểm hết hạn dự kiến hoặc PTTL sau khi hiệu chỉnh thời gian trôi |

Có thể tạo digest theo từng key, sau đó nhóm theo prefix/hash slot để kiểm tra phạm vi lớn mà không giữ mọi giá trị trong RAM. Hàm đóng gói dữ liệu phải dùng độ dài byte cho từng trường để tránh va chạm do nối chuỗi mơ hồ; thuật toán hash nên có tính chống va chạm phù hợp, chẳng hạn SHA-256. Khi digest khác, truy ngược danh sách key trong nhóm để đưa ra báo cáo sai lệch chi tiết. Hash giá trị của lệnh **DUMP** không phải lúc nào cũng thích hợp làm bằng chứng tương đương logic giữa các phiên bản, do biểu diễn tuần tự hóa có thể khác nhau.

Không bỏ qua dữ liệu được quản lý bởi module Redis; cần biết module có hỗ trợ backup, restore, replication và so sánh dữ liệu ở phiên bản đích hay không.

### 5.4. Xử lý TTL theo thời điểm thực

Giả sử khi đọc nguồn, một key có **PTTL = 120.000 ms**. Nếu sau 20 giây mới đọc đích, TTL khoảng 100.000 ms có thể là chính xác. So sánh hai giá trị PTTL bằng nhau mà bỏ qua thời gian là sai.

Các giá trị PTTL cần được diễn giải:

- **-2**: key không tồn tại.
- **-1**: key tồn tại nhưng không có TTL.
- **Từ 0 trở lên**: thời gian còn lại tính theo mili giây.

Thay vì so độ lệch tuyệt đối của PTTL ở hai thời điểm độc lập, có thể quy đổi ra **thời điểm hết hạn dự kiến** bằng thời gian phía server và PTTL, tính thêm độ trễ mạng, độ lệch đồng hồ và cửa sổ lấy mẫu. Những key đã hết hạn trong khoảng quan sát nên được phân loại thành “biến động TTL hợp lệ” nếu chứng minh được từ mốc gốc. Không được dùng nhãn này để bỏ qua sai lệch TTL kéo dài bất thường hay một key vốn không có TTL bỗng được gán TTL.

Khi chuyển bằng thao tác logic, hãy kiểm tra kỹ việc giữ TTL: sao chép giá trị String bằng **GET/SET** theo cách thông thường có thể làm mất hoặc đặt lại TTL nếu không xử lý thời hạn. **DUMP** mang giá trị tuần tự hóa, còn TTL là đối số riêng của **RESTORE**; thao tác cần bù thời gian trôi để không vô tình gia hạn phiên đăng nhập hoặc rate limit. RDB/replication có đặc điểm bảo toàn thời hạn khác và phải kiểm thử trên cách triển khai thực tế.

### 5.5. Kiểm tra Streams vượt ra ngoài số lượng entry

Với Stream, **XLEN** giống nhau không chứng minh hai phía tương đương. Cần đối soát:

- Entry ID và toàn bộ field/value của những entry phải giữ; thứ tự entry và điểm cuối Stream.
- Cấu hình retention/trimming như MAXLEN/MINID do ứng dụng áp dụng.
- Danh sách consumer group, last-delivered ID và tiến trình xử lý.
- Pending Entries List (PEL), các consumer sở hữu pending, chính sách retry/claim và nguy cơ chạy lại tác vụ.
- Quan hệ giữa việc ghi sự kiện, xử lý side effect nghiệp vụ và **XACK**.

Ví dụ: hai Redis đều có 10.000 entry trong **orders:events**, nhưng group ở nguồn đã xử lý đến ID A còn group ở đích mới chỉ xử lý đến ID B. Nếu chuyển consumer ngay, sự kiện có thể bị bỏ sót hoặc xử lý lặp. Việc có cùng dữ liệu Stream không có nghĩa mọi trạng thái consumer group sẽ tự đồng nhất trong mọi kiểu di chuyển; cần kiểm tra cụ thể hoặc có quy trình dựng lại group an toàn.

~~~bash
# Lệnh đọc minh họa, chỉ chạy trên bản ghi/consumer group hiện hữu.
redis-cli -h redis-source.internal TYPE orders:events
redis-cli -h redis-source.internal XLEN orders:events
redis-cli -h redis-source.internal XINFO STREAM orders:events
redis-cli -h redis-source.internal XINFO GROUPS orders:events
redis-cli -h redis-source.internal XPENDING orders:events order-workers
redis-cli -h redis-source.internal XRANGE orders:events - + COUNT 10
~~~

### 5.6. Ghi nhận sai lệch để ra quyết định

Mỗi sai lệch nên có cấu trúc:

| Trường | Ý nghĩa |
|---|---|
| Key / prefix / hash slot | Vị trí tìm thấy sai lệch |
| Kiểu, mốc thời gian, nguồn/đích | Ngữ cảnh quan sát |
| Phân loại | Thiếu key, thừa key, sai giá trị, TTL sai, group/PEL sai, lỗi đọc |
| Độ quan trọng | Critical, high, medium, low theo tác động nghiệp vụ |
| Căn cứ chấp nhận | Ví dụ cache được tái tạo từ nguồn khác, key hết hạn đúng thời điểm |
| Hành động | Copy lại có kiểm soát, sửa cơ chế đồng bộ, tái dựng cache, hoặc dừng chuyển đổi |
| Người xác nhận | Chủ nghiệp vụ hoặc người chịu trách nhiệm dữ liệu |

Đối với key nghiệp vụ quan trọng, **sai lệch chưa giải thích được phải được xem là điều kiện dừng**. Không coi việc “lệch rất ít phần trăm” là mặc nhiên an toàn: một key duy nhất liên quan đến thanh toán hoặc giới hạn tồn kho cũng có thể gây hậu quả nghiêm trọng.

## 6. Chuẩn bị kỹ thuật chuyển lưu lượng

### 6.1. Xác định ai là nguồn ghi có thẩm quyền

Trong suốt quá trình chuyển đổi, nguyên tắc dễ kiểm soát nhất là **chỉ một môi trường nhận ghi nghiệp vụ có thẩm quyền tại một thời điểm**. Có thể đọc bản sao để so sánh, nhưng trước điểm cắt mọi ghi chính đi vào nguồn cũ; sau điểm cắt mọi ghi chính đi vào đích mới.

Ghi kép (dual-write) vào hai Redis có vẻ tạo dự phòng, song hai lần ghi không nằm trong một giao dịch nguyên tử chung. Lỗi mạng, timeout, retry hoặc đảo thứ tự có thể khiến hai phía lệch nhau, đặc biệt với INCR, thao tác khóa phân tán, XADD/XACK và các bản cập nhật phụ thuộc phiên bản. Chỉ chọn ghi kép khi ứng dụng có cơ chế idempotency, phân giải xung đột, giám sát lệch và đường xử lý thất bại được chứng minh bằng thử nghiệm.

Cần thống nhất **fencing/rào ghi**: sau khi đổi quyền chủ, môi trường cũ không được âm thầm nhận ghi còn sót từ pool, worker hoặc tác vụ nền. Có thể phối hợp trạng thái routing có phiên bản (epoch), dừng worker, chặn ghi qua proxy hoặc quyền truy cập phù hợp. Chỉ sửa DNS mà không quản lý pool kết nối không đủ để ngăn split-brain.

### 6.2. Tách các đường ứng dụng có thể gây ghi

Không chỉ HTTP request mới ghi Redis. Cần kiểm kê:

- Java application server và các connection pool;
- background worker, scheduler, consumer của Streams;
- tác vụ cấp phát ID, rate limiter, job retry, session refresh;
- scripts/functions và dịch vụ phụ thuộc Redis qua endpoint cũ;
- quy trình vận hành thủ công có thể ghi trực tiếp.

Khi chuyển endpoint, yêu cầu các instance ứng dụng tải cấu hình mới nhất, tạo kết nối tới đúng topology và **drain/đóng các kết nối cũ**. Với Redis Cluster, Java client cần xử lý chuyển hướng **MOVED/ASK**, cập nhật topology và không giả định một endpoint đại diện toàn bộ hash slot. Với Sentinel, phải thử failover detection và cập nhật primary. DNS TTL ngắn không làm các TCP connection đang mở tự chuyển sang host mới.

### 6.3. Giai đoạn đọc thử và canary

Một quy trình an toàn có thể gồm:

1. **Khôi phục và làm ấm đích**: nạp snapshot, đồng bộ phần ghi tiếp theo, thiết lập cấu hình, chạy health check.
2. **Shadow read**: ứng dụng đọc nguồn để trả kết quả thật, đọc đích để đối soát bất đồng bộ; không để kết quả đích ảnh hưởng phản hồi người dùng. Giới hạn tốc độ và tránh lộ dữ liệu nhạy cảm qua log.
3. **Canary khi còn chỉ đọc**: một số request kiểm thử hoặc endpoint chỉ đọc có thể dùng đích, với điều kiện kết quả không yêu cầu quan sát các ghi mới hơn khả năng đồng bộ của đích.
4. **Điểm cắt có rào ghi**: tạm dừng ghi nguồn, chờ request/worker đang chạy xong, chốt đồng bộ và đối soát; chuyển cả đường ghi và những đường đọc yêu cầu tính nhất quán sang đích.
5. **Mở ghi đích và theo dõi**: chỉ mở khi mọi client quan trọng đã nhận route mới hoặc được kiểm soát; xác minh không còn luồng ghi hợp lệ sang nguồn.

Không tùy tiện duy trì tỷ lệ đọc 50/50 giữa cũ và mới sau khi đích bắt đầu nhận ghi, bởi một lần đọc từ nguồn cũ có thể trả dữ liệu cũ. Nếu yêu cầu split traffic phức tạp, phải có cơ chế bảo đảm read-after-write hoặc sticky routing được kiểm thử riêng.

## 7. Runbook chuyển đổi có điểm dừng

Runbook nên là văn bản có thể thực thi và xác minh, không chỉ mô tả định hướng. Mẫu sau cần điều chỉnh theo quy mô và yêu cầu nghiệp vụ:

| Mốc | Việc thực hiện | Điều kiện để đi tiếp |
|---|---|---|
| T-7 đến T-1 ngày | Xác nhận phạm vi, thử restore, kiểm thử phiên bản/client, diễn tập cutover và rollback | Backup đã restore thành công; các bước và người phụ trách đã rõ |
| T-60 phút | Kiểm tra sức khỏe nguồn/đích, tài nguyên, replication, cluster slot, ACL, pool; lưu bản đồ route hiện tại | Không có lỗi persistence/topology chưa xử lý |
| T-30 phút | Chạy đối soát sơ bộ, shadow reads và tổng hợp sai lệch; xác định danh sách key/group critical | Không còn sai lệch critical chưa giải thích |
| T-10 phút | Công bố cửa sổ, ngừng thay đổi hạ tầng khác, chuẩn bị cơ chế chặn ghi và bảng điều khiển | Người chỉ huy chuyển đổi và người xác nhận dữ liệu sẵn sàng |
| T0 | Dừng nhận ghi mới ở nguồn, drain request/job, chốt offset/delta và đối soát cuối | Mọi ghi đã xác nhận thuộc phạm vi cần bảo toàn đều được chuyển; vượt ngưỡng lag thì hủy cắt |
| T0 + vài phút | Chuyển routing đồng bộ theo epoch, mở kết nối và ghi đích, kiểm tra read/write trên canary hợp lệ | Không có split-brain, ứng dụng và consumer đọc/ghi đúng đích |
| T+15/T+30 phút | Theo dõi lỗi, latency, stream backlog, evictions, hit rate, memory và đối soát key mới | Chỉ số nằm trong ngưỡng đã thống nhất |
| Sau thời gian quan sát | Chốt nghiệm thu, bảo quản backup và bằng chứng; quyết định thời điểm hủy đường quay lui | Chủ dữ liệu và vận hành phê duyệt hoàn tất |

Các mốc thời gian chỉ là ví dụ, không phải giá trị mặc định áp dụng cho mọi dịch vụ. Với hệ thống yêu cầu không có gián đoạn ghi, cần một kiến trúc chuyển đổi riêng chứng minh được cơ chế đồng bộ, fencing và RPO; không thể bỏ bước chốt nhất quán chỉ bằng cách giảm thời gian dừng.

Đối với ứng dụng Java, nên coi thay đổi route là một **thay đổi cấu hình có phiên bản**, với pool kết nối cho cả nguồn và đích được chuẩn bị trước. Một cấu hình có thể có dạng:

~~~yaml
# Ví dụ cấu hình điều phối logic, không phải file Redis server.
redisRouting:
  epoch: 42
  active: target
  sourceEndpoint: redis-source.internal:6379
  targetEndpoint: redis-target.internal:6379
  writeFenceSource: true
~~~

Một instance Java chỉ được chuyển sang epoch 42 sau khi có thể xác thực đích, tạo pool tới đích và chấp nhận chính sách chặn ghi nguồn. Việc chuyển route trên nhiều instance phải được điều phối; thay đổi một biến cục bộ ở một instance không tạo ra điểm cắt nguyên tử trên toàn hệ thống. Nếu có retry tự động, cần rà soát lệnh có thể bị thực thi hai lần (ví dụ INCR, LPUSH, XADD) khi mất kết nối sau lúc server đã xử lý nhưng trước khi client nhận phản hồi.

~~~mermaid
flowchart TD
    A[Backup và restore thử] --> B[Đích sẵn sàng, đối soát sơ bộ]
    B --> C{Sai lệch quan trọng?}
    C -- Có --> D[Dừng, sửa đồng bộ]
    D --> B
    C -- Không --> E[Shadow read và kiểm thử client]
    E --> F[Chặn ghi nguồn, drain]
    F --> G{Đồng bộ cuối và đối soát đạt?}
    G -- Không --> H[Mở lại nguồn, hủy cutover]
    G -- Có --> I[Đổi route và rào nguồn cũ]
    I --> J[Mở ghi đích, quan sát]
    J --> K{Đạt ngưỡng nghiệm thu?}
    K -- Có --> L[Chốt hoàn tất]
    K -- Không --> M[Đánh giá đường quay lui theo ghi phát sinh]
~~~

## 8. Giám sát sau điểm cắt

Nên so cùng thời điểm giữa baseline trước chuyển đổi và số liệu sau chuyển đổi. Chỉ số cần gắn với điều kiện go/no-go, ví dụ:

| Nhóm | Tín hiệu nên giám sát | Ý nghĩa |
|---|---|---|
| Ứng dụng | Tỷ lệ lỗi, timeout, p95/p99 latency, retry và saturation pool | Ảnh hưởng người dùng và Java client |
| Redis | connected_clients, blocked_clients, rejected_connections, CPU, memory, evicted_keys, expired_keys | Đích có đủ năng lực và áp dụng chính sách tương đương |
| Persistence | rdb_last_bgsave_status, aof_last_write_status (nếu có), I/O và dung lượng disk | Khả năng lưu bền và phục hồi sau sự cố |
| Replication/Cluster | Link status, khoảng cách offset khi cùng lineage, trạng thái slot, cluster_state | Sức khỏe dữ liệu phân tán |
| Dữ liệu | Tỷ lệ mismatch theo prefix, key critical sai, sai TTL, key đột ngột mất | Phát hiện mất hoặc lệch giá trị |
| Streams | Lag, PEL, số lần xử lý lại, số sự kiện chưa ack, dead-letter nếu ứng dụng có | Phát hiện bỏ sót hoặc lặp xử lý |
| Nguồn hạ tầng phụ | Tải database chính, lượng cache miss, DNS và connection pool cũ | Phát hiện hiệu ứng dây chuyền và kết nối còn sót |

Các ngưỡng phải xuất phát từ SLO và baseline của hệ thống. Ví dụ minh họa: “Dừng nếu có **bất kỳ** mismatch chưa giải thích trên key critical; cân nhắc quay lui nếu lỗi ứng dụng vượt 1% liên tục 5 phút hoặc p99 tăng hơn 30% so baseline”. Các số này chỉ để chỉ cách thiết lập trigger; cần hiệu chỉnh trước diễn tập.

Phải theo dõi **nguồn cũ còn nhận write hay không**. Nếu ghi xuất hiện tại cả hai bên sau điểm cắt, đó là tình huống có nguy cơ split-brain; cần ưu tiên dừng ghi sai tuyến và xác định dữ liệu nào là bản có thẩm quyền.

## 9. Kế hoạch quay lui theo trạng thái dữ liệu

### 9.1. Định nghĩa điểm quay lui

Rollback không đơn thuần là đổi lại hostname. Cần phân biệt ba mốc:

| Trạng thái tại thời điểm lỗi | Khả năng quay lui | Quy trình quyết định |
|---|---|---|
| Trước điểm cắt, nguồn vẫn là nguồn ghi duy nhất | Thường có thể quay lại phục vụ bằng nguồn | Giữ route nguồn, giải tỏa chặn ghi, điều tra đích và lên lịch lại |
| Sau đổi route nhưng đích chưa nhận ghi nghiệp vụ nào | Có thể quay lại nếu chứng minh nguồn còn cùng trạng thái | Chặn route mới, kiểm tra không có ghi, đổi route về nguồn, mở ghi nguồn |
| Đích đã xác nhận ghi mới | Nguồn cũ có thể đã lỗi thời | Chặn ghi, thu thập nhật ký/offset, đối soát delta ngược; chỉ quay lui nếu mọi ghi cần giữ được áp dụng an toàn hoặc nghiệp vụ chấp nhận RPO |

Nếu đã có ghi mới trên đích mà nguồn không có, việc trỏ ứng dụng về nguồn cũ có thể **làm mất những giao dịch đã được xác nhận với người dùng**. Khi không thể phát lại hoặc hòa giải các ghi đó một cách tin cậy, phương án an toàn hơn có thể là **roll-forward**: sửa lỗi ngay trên đích, tăng tài nguyên, sửa client, chuyển sang replica hợp lệ của đích hoặc phục hồi đích bằng cơ chế phù hợp.

Quyết định quay lui phải nêu rõ **nguồn sự thật của các ghi sau cutover**, tình trạng in-flight request và tác động đến những thao tác không idempotent.

### 9.2. Điều kiện kích hoạt và quyền quyết định

Đặt trigger từ trước thay vì chỉ quyết định dưới áp lực sự cố:

- Có key dữ liệu critical bị mất, sai giá trị, sai TTL gây tác động nghiệp vụ hoặc lệch consumer group chưa xử lý.
- Sai route tạo ghi đồng thời ở cả hai môi trường.
- Lỗi kết nối, timeout hoặc độ trễ vượt ngưỡng SLO sau khi đã áp dụng biện pháp giảm tải nhanh mà vẫn không đạt.
- Đích xảy ra vấn đề persistence/replication/slot làm đe dọa khả năng đáp ứng RPO.
- Java client không thể duy trì kết nối hoặc không theo kịp topology đích, tạo mất dịch vụ diện rộng.

Người chỉ huy sự cố phải có quyền **dừng mở rộng lưu lượng** ngay. Người xác nhận dữ liệu quyết định điều kiện bảo toàn dữ liệu; người phụ trách ứng dụng chịu trách nhiệm route, pool và worker. Mọi quyết định lưu timestamp, người duyệt, bằng chứng và trạng thái dữ liệu.

### 9.3. Runbook quay lui minh họa

**Nhánh A — Chưa có ghi trên đích**

1. Chặn yêu cầu chuyển thêm sang đích và xác nhận số ghi được chấp nhận tại đích là 0 kể từ điểm cắt.
2. Giữ/hồi phục route cũ ở cấu hình điều phối, tăng epoch để các instance không tiếp tục sử dụng cấu hình lỗi thời.
3. Kết nối lại nguồn cũ, kiểm tra các lệnh đọc/ghi nghiệp vụ và consumer.
4. Mở lưu lượng theo dõi, xác nhận không còn kết nối ghi không hợp lệ đến đích; ghi lại nguyên nhân thất bại.

**Nhánh B — Đã có ghi trên đích**

1. Dừng các luồng ghi ở cả hai phía tại rào kiểm soát, drain tác vụ đang chạy và giữ nguyên log/backup làm bằng chứng.
2. Xác định các thao tác đã được đích xác nhận sau điểm cắt, bao gồm retry không chắc chắn và side effect ở hệ thống khác.
3. Kiểm tra có nhật ký thay đổi bền vững hay cơ chế tái phát có thứ tự và idempotent hay không; đối soát delta trên key critical và Streams/PEL.
4. Chỉ khi đã chuyển được toàn bộ ghi cần giữ về nguồn một cách kiểm chứng được, mới mở route nguồn cũ. Phải kiểm tra lệnh tăng bộ đếm, ghi luồng, TTL và idempotency để tránh áp dụng hai lần.
5. Nếu không đủ điều kiện, duy trì chặn ghi hoặc chế độ suy giảm có kiểm soát để khôi phục đích/roll-forward; thông báo RPO thực tế nếu có nguy cơ mất ghi.

Không chạy thao tác xóa toàn bộ dữ liệu ở một phía để “đồng bộ sạch” trong lúc chưa có kế hoạch phục hồi được xác nhận. Tránh ghi đè snapshot cũ đã được xác minh bằng dữ liệu của đích đang lỗi; sao lưu pháp chứng độc lập giúp phân tích và khôi phục.

### 9.4. Điều kiện hủy đường quay lui

Chỉ ngừng giữ hạ tầng cũ và bản backup quay lui khi:

- Đích đạt các kiểm tra chức năng, tải, dữ liệu và persistence trong thời gian quan sát thỏa thuận.
- Các client, background job và consumer đã chuyển route, không còn ghi hợp lệ vào nguồn cũ.
- Ghi mới đã đủ lâu để việc quay về không còn là phương án mặc định; có phương án khôi phục/roll-forward thay thế.
- Backup mới trên đích được tạo, kiểm tra và restore thử trong môi trường phù hợp.
- Chủ nghiệp vụ và vận hành đã ký xác nhận, có tài liệu hóa sự cố và bài học từ diễn tập.

## 10. Tình huống thực hành: nâng cấp Redis cho ứng dụng đặt hàng Java

Giả sử hệ thống sử dụng Redis cũ và chuẩn bị chuyển sang Redis mới. Các nhóm key:

| Key / cấu trúc | Chức năng | Chính sách khi chuyển |
|---|---|---|
| session:{userId}, String có TTL | Phiên đăng nhập người dùng | Giữ giá trị và thời hạn; sai TTL có thể làm logout hàng loạt hoặc phiên tồn tại quá lâu |
| cart:{userId}, Hash | Giỏ hàng | So đầy đủ field/value cho người dùng đang hoạt động |
| cart:active, Set | Danh sách giỏ đang mở | So tập member, không so thứ tự |
| promotion:rank, Sorted Set | Xếp hạng ưu tiên khuyến mãi | So cả member và score |
| orders:events, Stream | Sự kiện đặt hàng | Giữ entry ID, dữ liệu và trạng thái consumer group; phối hợp với dịch vụ xử lý đơn |
| cache:catalog:*, String | Cache sản phẩm | Được phép làm ấm lại từ database nếu có giới hạn tải và TTL phù hợp |

**Giả định vận hành:** đơn hàng và Streams yêu cầu RPO bằng 0 với thao tác đã xác nhận; cache sản phẩm có thể mất. Nguồn cũ vẫn nhận ghi cho tới điểm T0; đích được nạp dữ liệu và đồng bộ liên tục theo phương án kỹ thuật đã diễn tập.

Trước T0, nhóm vận hành làm shadow read 1% các lượt đọc, giới hạn tốc độ, đối chiếu Hash/Set/ZSet/Stream và thời hạn session. Có 50 key cache khác nhau vì nguồn vừa cập nhật, nhưng không có sai lệch trên nhóm critical; sự khác biệt cache được ghi rõ, sửa lại trước khi chốt hoặc chấp nhận theo chính sách tái tạo.

Tại T0, hệ thống dừng tạo sự kiện mới, cho các yêu cầu đặt hàng và consumer đang chạy kết thúc theo chính sách, khóa cửa ghi ở nguồn, đợi delta đồng bộ và đối soát cuối. Sau khi xác minh Stream cùng entry ID và trạng thái xử lý tương thích, bộ điều phối phát cấu hình route epoch mới, các Java client cập nhật kết nối và nguồn cũ được fencing.

Mười phút sau, p99 tăng và consumer lag lớn. Để quyết định quay lui, nhóm phải hỏi: **Đã có bao nhiêu đơn hàng được ghi thành công vào đích kể từ T0?** Nếu có 120 đơn mới và nguồn cũ không chứa chúng, việc đổi route thẳng về nguồn sẽ mất dữ liệu đã xác nhận. Nhóm cần khắc phục hiệu năng trên đích hoặc bảo đảm phát lại đầy đủ 120 đơn theo nhật ký nghiệp vụ, có kiểm tra idempotency và trạng thái Streams. Nếu chưa có ghi sau T0, việc quay lại đơn giản hơn nhiều.

Tình huống này cho thấy đối soát, chuyển lưu lượng và rollback là ba phần của **một bài toán toàn vẹn dữ liệu**. Mỗi phần phải cùng dùng một định nghĩa “ghi nào đã hoàn tất” và “bản ghi nào là bản có thẩm quyền”.

## 11. Những lỗi thường gặp

1. **Đếm key rồi kết luận thành công.** Cần đối soát tập key, giá trị, TTL và metadata liên quan thay vì chỉ dựa vào DBSIZE.
2. **So SCAN khi nguồn tiếp tục thay đổi mà coi là ảnh chụp.** Cần rào ghi hoặc phương pháp theo dõi delta và mốc nhất quán.
3. **Dùng DUMP/RESTORE nhưng làm mới TTL ngoài ý muốn.** Cần xác định thời hạn tuyệt đối và đo sai lệch cho key sắp hết hạn.
4. **Chuyển DNS nhưng quên Java pool/worker.** Các kết nối TCP cũ tiếp tục ghi vào môi trường cũ; cần quản lý pool, topology và fencing.
5. **Bật ghi kép mà không có idempotency hay phân giải xung đột.** Một phía có thể đã ghi thành công khi phía kia timeout.
6. **Chỉ so XLEN, không kiểm consumer group/PEL.** Dữ liệu Stream có thể đủ nhưng việc xử lý sự kiện vẫn bị bỏ sót hoặc lặp.
7. **Coi replica đồng nghĩa bảo đảm không mất dữ liệu.** Cần xem replication lag, điểm cắt, cửa sổ failover và chính sách durability.
8. **Dùng rollback kiểu đổi endpoint sau khi đích đã nhận ghi.** Phải phát lại/hòa giải ghi đã xác nhận hoặc lựa chọn roll-forward.
9. **Quên thử backup hồi phục trước khi nâng cấp.** Một tệp backup tồn tại trên disk chưa chứng minh có thể restore.
10. **Xóa nguồn quá sớm.** Không còn đường quay lui, mất khả năng điều tra dữ liệu khi phát hiện sai lệch trễ.

## 12. Mẫu biên bản nghiệm thu

Một biên bản sau chuyển đổi có thể điền theo mẫu:

| Hạng mục | Giá trị ghi nhận |
|---|---|
| Thay đổi | Mã yêu cầu, phiên bản Redis nguồn/đích, topology |
| Mốc dữ liệu | Thời điểm snapshot, offset hoặc rào ghi, phương pháp đồng bộ delta |
| Phạm vi | DB, primary, slot, prefix/key type và ngoại lệ |
| Backup | Đường dẫn lưu an toàn, checksum, thời điểm tạo, kết quả restore thử |
| Đối soát | Số key kiểm, số digest khớp, sai lệch critical/high còn mở và cách giải thích TTL |
| Streams | Entry ID phạm vi kiểm, group/PEL, số lượng pending và quyết định xử lý |
| Ứng dụng | Phiên bản Java client, route epoch, kiểm tra pool và worker |
| Theo dõi | Baseline/lúc cutover/sau cutover: error rate, p99, cache miss, memory, lag |
| Quay lui | Trigger, trạng thái nguồn cũ, số ghi sau cutover, lựa chọn rollback hay roll-forward |
| Phê duyệt | Người phụ trách dữ liệu, ứng dụng, hạ tầng; ngày giờ ký nhận |

Biên bản phải nêu **cái gì đã được kiểm**, **đến thời điểm nào**, **bằng phương pháp nào** và **còn giới hạn gì**. Kết quả “PASS” không gắn với phạm vi đối soát là bằng chứng yếu.

## 13. Câu hỏi tự kiểm tra

1. Vì sao hai Redis có cùng DBSIZE vẫn có thể không tương đương? Hãy mô tả cách chứng minh trên tập key.
2. Khi nguồn có PTTL = 30 giây và 5 giây sau đích có PTTL = 25 giây, kết luận gì có thể và chưa thể đưa ra?
3. Vì sao đánh giá một Stream bằng XLEN và XRANGE chưa đủ nếu hệ thống có consumer group?
4. Khi dùng Redis Cluster, tại sao quét SCAN trên một node không chứng minh đã kiểm đủ dữ liệu?
5. Nếu Redis mới đã nhận thành công 200 ghi nhưng Redis cũ chưa có chúng, cần điều kiện nào trước khi quay lui về Redis cũ?
6. Java application đã cập nhật hostname nhưng vẫn ghi về nguồn cũ: hãy chỉ ra ít nhất ba vị trí cần kiểm tra.
7. Với cache có thể tái tạo và bộ đếm thanh toán không thể tái tạo, RPO và tiêu chí nghiệm thu phải khác nhau như thế nào?

**Bài tập áp dụng:** Lập runbook cho một dịch vụ Java dùng String TTL, Hash, Sorted Set và Streams. Chọn một phương án tạo mốc nhất quán; thiết kế phép đối soát, bảng chỉ số theo dõi, hai trigger dừng chuyển đổi và nhánh quay lui sau khi có ghi mới. Diễn tập tình huống đích mất kết nối trong lúc một lệnh INCR đã được Redis xử lý nhưng client nhận timeout: mô tả cách tránh retry gây tăng bộ đếm hai lần và chứng minh RPO theo yêu cầu nghiệp vụ.

**Ghi nhớ:** Thành công của một lần sao lưu hoặc nâng cấp Redis được đo bằng dữ liệu và hành vi ứng dụng ở đúng mốc nhất quán. Kế hoạch cutover và rollback chỉ có ý nghĩa khi chỉ rõ ai được ghi, thao tác nào đã được xác nhận và cách bảo toàn những ghi phát sinh sau thời điểm chuyển quyền.
