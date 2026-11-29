# Cuckoo filter: quản lý thành viên và khả năng xóa

## 1. Bài toán: kiểm tra thành viên nhanh nhưng đôi khi cần loại bỏ

Một hệ thống Java dùng Redis có thể phải trả lời hàng triệu lần mỗi ngày những câu hỏi như: “Mã sản phẩm này có thể nằm trong tập hàng đã đồng bộ chưa?”, “ID sự kiện này có thể đã được quan sát chưa?”, hoặc “Địa chỉ IP này có thể thuộc danh sách cần kiểm tra thêm không?”. Nếu lưu toàn bộ phần tử vào **Redis Set**, hệ thống có thể dùng **SISMEMBER** để có câu trả lời chính xác và **SREM** để xóa, nhưng phải dành bộ nhớ cho từng giá trị gốc.

**Cuckoo filter (CF)** là một cấu trúc dữ liệu xác suất dùng để **kiểm tra khả năng một phần tử thuộc tập**, không phải một cơ sở dữ liệu chính xác về các phần tử. Khác với Bloom filter truyền thống, Cuckoo filter được thiết kế để **hỗ trợ xóa phần tử** thông qua thao tác trên dấu vân tay (*fingerprint*) đã lưu.

Ví dụ về cách ứng dụng dùng CF trước khi truy vấn nguồn dữ liệu có thẩm quyền:

~~~mermaid
flowchart LR
    A["Yêu cầu kiểm tra product-42"] --> B["CF.EXISTS filter product-42"]
    B --> C{"CF trả kết quả?"}
    C -- "0: có thể bỏ qua DB nếu đồng bộ đúng" --> D["Bỏ qua truy vấn tốn kém"]
    C -- "1: có thể tồn tại" --> E["Kiểm tra Redis Set/DB có thẩm quyền"]
    E --> F["Đưa ra kết quả chính xác"]
~~~

Chỉ được bỏ qua DB khi đã thiết kế bảo đảm filter không thiếu dữ liệu do xóa nhầm, dữ liệu cập nhật trễ, TTL hay mất trạng thái. Nếu không có bảo đảm đó, cả phản hồi 0 cũng cần được xem xét theo mức rủi ro nghiệp vụ.

Cuckoo filter phù hợp khi ứng dụng chấp nhận **false positive**: kết quả “có thể có” dù phần tử thật ra chưa được thêm. Nó **không phù hợp làm nguồn duy nhất** để xác định quyền truy cập, tính phí, giao dịch tài chính, tính chính xác số đơn hàng hoặc quyết định chặn tuyệt đối một người dùng.

### Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **membership test** với truy vấn chính xác, hiểu **false positive**, **false negative** và hệ quả của việc xóa.
2. Giải thích ý tưởng **fingerprint**, hai bucket ứng viên và cơ chế di chuyển phần tử của Cuckoo filter.
3. Dùng đúng các lệnh **CF.RESERVE**, **CF.ADD**, **CF.ADDNX**, **CF.EXISTS**, **CF.MEXISTS**, **CF.COUNT**, **CF.DEL**.
4. Chọn phương án ghi theo batch với **CF.INSERT/CF.INSERTNX**, kiểm soát capacity và lỗi thao tác.
5. Thiết kế quy tắc xóa, đồng bộ với nguồn dữ liệu có thẩm quyền, TTL, retry và rebuild an toàn.
6. Vận dụng Java client, thực hành redis-cli, giám sát bộ nhớ và chọn giữa **Set**, **Bloom filter**, **Cuckoo filter**, **HyperLogLog**.

## 2. Cuckoo filter nằm ở đâu trong hệ sinh thái Redis?

**Redis Core** cung cấp các cấu trúc như String, Hash, Set, Sorted Set và Streams. Các lệnh bắt đầu bằng **CF.** thuộc khả năng **RedisBloom / Redis probabilistic data structures**, được cung cấp bởi module hoặc một bản phân phối/dịch vụ Redis có tích hợp tính năng tương ứng. Redis Stack và một số dịch vụ managed cung cấp khả năng này, nhưng **không phải Redis instance nào cũng nhận CF.ADD hay CF.RESERVE**.

Trước khi thử code, xác định rõ môi trường có hỗ trợ RedisBloom/Cuckoo:

~~~bash
# Lệnh quan sát trên môi trường lab có quyền phù hợp.
redis-cli -p 6379 COMMAND INFO CF.RESERVE CF.ADD CF.EXISTS CF.DEL
~~~

Nếu server báo **unknown command** khi chạy CF.RESERVE, cần kiểm tra khả năng module/tính năng của bản Redis đang sử dụng; **không** phải cứ tăng phiên bản redis-cli là tự bật được Cuckoo filter trên server.

### 2.1. Bốn bài toán thường bị gọi chung là “đếm/kiểm tra phần tử”

| Câu hỏi nghiệp vụ | Cấu trúc phù hợp | Tính chất cần nhớ |
| --- | --- | --- |
| X có **thực sự** thuộc tập không? | **Redis Set + SISMEMBER** hoặc database | Đúng theo dữ liệu đang lưu, cho phép liệt kê và xóa chính xác |
| X **có thể** thuộc tập không, không cần xóa? | **Bloom filter** | Tiết kiệm bộ nhớ, nhưng xóa trực tiếp không phải tính năng Bloom truyền thống |
| X **có thể** thuộc tập không, đôi khi cần xóa? | **Cuckoo filter** | Có CF.DEL, nhưng nhận diện dựa trên fingerprint, cần hiểu rủi ro va chạm |
| Có **khoảng bao nhiêu** phần tử khác nhau? | **HyperLogLog** | Ước lượng cardinality, không trả lời membership của một ID |

**CF.EXISTS** không giống **SISMEMBER**, và **CF.COUNT** không giống **SCARD**. Cuckoo filter không lưu tập ID ở dạng có thể liệt kê hay truy vấn bằng tên; mọi số liệu count của nó phải được hiểu trong mô hình gần đúng của cấu trúc.

### 2.2. Một quy tắc thiết kế quan trọng

Nếu CF đóng vai trò **bộ lọc trước (prefilter)**, nên xác định:

- **Nguồn sự thật:** database/Set nào có thể kiểm tra chính xác?
- **Cách cập nhật:** khi thêm/xóa dữ liệu thật, CF được cập nhật theo thứ tự nào?
- **Khả năng sửa sai:** có thể xây lại CF nếu gặp va chạm, mất trạng thái hoặc khác biệt với nguồn thật không?
- **Chấp nhận sai số:** false positive làm tốn thêm bao nhiêu truy vấn? False negative có được chấp nhận không?
- **Đường ghi khác:** có worker, batch job, import hoặc migration nào có thể thay đổi dữ liệu thật nhưng không cập nhật filter không?

Không nên quyết định chỉ dựa trên việc CF chiếm ít RAM hơn Set; tác động lên tính đúng đắn thường quan trọng hơn dung lượng.

## 3. Trực giác thuật toán: fingerprint, bucket và relocation

### 3.1. Không lưu phần tử gốc

Khi thêm một item vào Cuckoo filter, thuật toán tạo một **fingerprint** ngắn dựa trên giá trị item và xác định các **bucket** ứng viên. Filter lưu fingerprint trong bucket, thay vì lưu nguyên chuỗi item như một Redis Set.

~~~text
Item: "user:42"
    |
    v
Hash -> fingerprint ngắn + hai bucket ứng viên
    |
    +--> Bucket A: [fpA, fpB, ...]
    |
    +--> Bucket B: [fpC, ...]
~~~

Khi kiểm tra, CF tính fingerprint và bucket tương ứng rồi tìm fingerprint giống nhau. Vì fingerprint ngắn hơn item gốc nên **nhiều item khác nhau có thể tạo fingerprint trùng**. Đó là nguồn gốc của false positive.

### 3.2. Vì sao có tên “Cuckoo”?

Khi hai bucket ứng viên đã đầy, Cuckoo filter có thể **di chuyển (kick/relocate)** một fingerprint đang ở trong bucket sang bucket thay thế của nó, tạo chỗ cho fingerprint mới. Quá trình di chuyển có giới hạn số lần thử để tránh xử lý vô hạn.

~~~mermaid
flowchart TD
    I["CF.ADD item X"] --> H["Tính fingerprint và bucket A/B"]
    H --> S{"Bucket còn chỗ?"}
    S -- "Có" --> P["Đặt fingerprint"]
    S -- "Không" --> K["Di chuyển fingerprint khác"]
    K --> R{"Có chỗ sau di chuyển?"}
    R -- "Có" --> P
    R -- "Không / vượt giới hạn" --> F["Cần mở rộng hoặc trả lỗi full"]
~~~

Sự thành công khi thêm phụ thuộc **capacity, kích thước bucket, số lần di chuyển tối đa, mức tải và cơ chế expansion**. Vì vậy, không được giả định filter có thể tăng vô hạn chỉ vì Redis còn RAM.

### 3.3. False positive và false negative

Định nghĩa rõ:

| Tình huống | Ý nghĩa | Có thể xảy ra với CF? |
| --- | --- | --- |
| **True positive** | Item đã thêm, kiểm tra trả có thể có | Có |
| **True negative** | Item chưa thêm, kiểm tra trả không có | Có |
| **False positive** | Item thực sự không thuộc tập nhưng kiểm tra trả có thể có | **Có**, do va chạm fingerprint |
| **False negative** | Item thực sự thuộc tập nhưng kiểm tra trả không có | Với mô hình thêm thành công và không xóa sai: thông thường **không**; với xóa không kiểm soát, va chạm, lỗi đồng bộ: **có thể** |

Hai câu cần nhớ:

1. **CF.EXISTS trả 1 chỉ nói “có thể tồn tại”**, không chứng minh item đúng là thành viên gốc đã thêm.
2. **CF.EXISTS trả 0 chỉ đáng tin khi filter còn đầy đủ và đúng giao thức cập nhật.** Xóa nhầm hoặc mất dữ liệu filter có thể làm một item thực sự tồn tại trở thành âm tính giả.

### 3.4. Bản chất của việc xóa

Để xóa item, Cuckoo filter tính fingerprint và bucket, sau đó xóa **một fingerprint khớp**. Nó không nhất thiết biết fingerprint ấy đến từ item gốc nào vì nhiều item có thể va chạm. Khi cố xóa một item **chưa từng được thêm**, nếu fingerprint của nó trùng với một item thật sự đang có, thao tác xóa có thể xóa nhầm fingerprint đang đại diện cho item thật.

Vì vậy, khả năng xóa là lợi thế so với Bloom filter truyền thống, nhưng **không tương đương phép SREM chính xác**. Một ứng dụng đòi hỏi không có âm tính giả sau xóa cần kiểm soát nghiêm ngặt nguồn sự thật, quyền xóa, lịch sử thêm/xóa và có thể phải chọn Set thay vì CF.

## 4. Khởi tạo filter với CF.RESERVE và capacity

### 4.1. Cú pháp

~~~text
CF.RESERVE key capacity
  [BUCKETSIZE bucketSize]
  [MAXITERATIONS maxIterations]
  [EXPANSION expansion]
~~~

Ý nghĩa các tham số:

| Thành phần | Vai trò | Điều cần lưu ý |
| --- | --- | --- |
| **key** | Redis key của Cuckoo filter | Namespace phải khác key String/Hash/Set |
| **capacity** | Sức chứa dự kiến ban đầu | Không phải giới hạn cứng tuyệt đối trong mọi cấu hình có expansion |
| **BUCKETSIZE** | Số fingerprint có thể nằm trong mỗi bucket | Ảnh hưởng hiệu năng, độ đầy và tính chất false positive |
| **MAXITERATIONS** | Giới hạn số vòng di chuyển fingerprint khi thêm | Quá ít có thể tăng lỗi full; quá nhiều làm thao tác chậm hơn |
| **EXPANSION** | Hệ số/chiến lược mở rộng qua các sub-filter khi đầy | Đổi chi phí bộ nhớ, tra cứu và false positive tổng |

Các tùy chọn nâng cao và giá trị mặc định phụ thuộc phiên bản RedisBloom; khi vận hành, ưu tiên **định cỡ dựa trên số item, số lần thêm lặp, khả năng xóa và phép đo thực tế**, không chép mặc định giữa nhiều phiên bản.

### 4.2. Tạo filter lab

~~~bash
# Đặt tên duy nhất trong môi trường lab.
redis-cli -p 6379 CF.RESERVE lab:cf:members 1000
redis-cli -p 6379 CF.INFO lab:cf:members
~~~

Lệnh reserve thành công trả trạng thái **OK**. **CF.INFO** giúp kiểm tra metadata về cấu trúc, số bucket/filter, mức sử dụng và các thông số triển khai tùy phiên bản. Một số thông tin trong CF.INFO là số lượng fingerprint/đăng ký thêm, **không phải** số item gốc duy nhất có thể xuất ra được.

**Không gọi CF.RESERVE lặp lại trên key đã tồn tại** rồi coi đó là một lần resize an toàn. Nếu key đã là một Cuckoo filter, reserve lại thường dẫn đến lỗi. Không DEL filter production chỉ để “chạy lại bước reserve”; điều đó xóa toàn bộ trạng thái membership.

### 4.3. CF.ADD có thể tự tạo filter: nên chủ động hay không?

Khi key CF chưa tồn tại, lệnh **CF.ADD** có thể tạo filter theo cấu hình mặc định của RedisBloom. Đây là tiện ích, nhưng dễ dẫn đến sizing không phù hợp nếu workload lớn hơn dự kiến.

Đối với một hệ production có nhu cầu biết capacity và thông số mở rộng, nên **CF.RESERVE rõ ràng ở bước triển khai**, rồi cho worker ghi dữ liệu. Để tránh race khi nhiều worker cùng khởi tạo, phân biệt kết quả “đã có filter đúng cấu hình” với lỗi khác; không xóa và tạo lại key đang phục vụ traffic.

### 4.4. TTL là của toàn bộ Redis key

Cuckoo filter không quản lý TTL độc lập cho từng fingerprint theo giao thức CF.* thông thường. Có thể đặt hạn dùng cho **cả filter key**:

~~~bash
redis-cli -p 6379 EXPIRE lab:cf:members 86400
redis-cli -p 6379 TTL lab:cf:members
~~~

Sau khi key hết hạn, toàn bộ trạng thái membership biến mất. Nếu một client tự CF.ADD trở lại, filter có thể được tạo mới và không còn chứa những item cũ. **CF.EXISTS trả 0 trên filter vừa tái tạo không chứng minh item trước đó chưa từng thuộc tập.** Cần thiết kế chính sách TTL, rebuild và nguồn sự thật trước khi dùng CF như bộ lọc phủ định.

## 5. Thêm item bằng CF.ADD và CF.ADDNX

### 5.1. CF.ADD: thêm một lần quan sát, không kiểm tra duy nhất

Cú pháp:

~~~text
CF.ADD key item
~~~

Ví dụ:

~~~bash
redis-cli -p 6379 CF.ADD lab:cf:members user:42
redis-cli -p 6379 CF.ADD lab:cf:members user:17
redis-cli -p 6379 CF.EXISTS lab:cf:members user:42
~~~

**CF.ADD** thêm dấu vân tay đại diện cho item vào filter và trả kết quả thành công của thao tác thêm (thông thường Integer **1**). Nếu item giống hệt đã được thêm, **CF.ADD vẫn có thể thêm một bản fingerprint nữa**. Nó **không giống SADD** của Redis Set, vốn không tạo bản sao member cùng giá trị.

~~~bash
redis-cli -p 6379 CF.ADD lab:cf:members user:42
redis-cli -p 6379 CF.COUNT lab:cf:members user:42
~~~

Sau khi CF.ADD user:42 hai lần, **CF.COUNT** có thể phản ánh nhiều bản fingerprint tương ứng. Nhưng vì nhận diện dựa trên fingerprint, count **không phải** số lần xuất hiện chính xác của item gốc trong một sổ cái sự kiện.

**Trường hợp dùng CF.ADD:** mỗi lần ghi đại diện cho một yêu cầu giữ lại một bản xuất hiện, ví dụ bộ lọc được quản lý cùng với một bộ đếm tham chiếu riêng; hoặc dữ liệu nguồn bảo đảm mỗi item chỉ được ghi đúng một lần. Nếu nguồn sự kiện gửi trùng mà bạn chỉ cần set membership, CF.ADD lặp vô hạn là lựa chọn tốn chỗ và có thể làm filter đầy nhanh.

### 5.2. CF.ADDNX: chỉ thêm nếu filter nhận định chưa tồn tại

Cú pháp:

~~~text
CF.ADDNX key item
~~~

Ví dụ với key tách riêng để quan sát:

~~~bash
redis-cli -p 6379 CF.RESERVE lab:cf:unique 1000
redis-cli -p 6379 CF.ADDNX lab:cf:unique product:1001
redis-cli -p 6379 CF.ADDNX lab:cf:unique product:1001
redis-cli -p 6379 CF.COUNT lab:cf:unique product:1001
~~~

Thông thường lần đầu **CF.ADDNX** trả **1** (đã thêm), lần hai trả **0** (filter nhận định item có mặt) và count của item ở bộ dữ liệu nhỏ thường gần 1. Tuy nhiên, đừng biến phản hồi 0 thành bằng chứng chắc chắn item thực sự đã từng được thêm: **false positive có thể khiến CF.ADDNX bỏ qua việc thêm một item mới hoàn toàn**.

Vì CF.ADDNX phải dựa vào membership xấp xỉ để quyết định, nó không có tính chất giống **SET NX** trên key chính xác hoặc một unique constraint trong database.

### 5.3. So sánh ADD, ADDNX và SADD

| Lệnh | Tình huống item đã thật sự có mặt | Hành vi đáng chú ý | Có bảo đảm uniqueness chính xác? |
| --- | --- | --- | --- |
| **CF.ADD** | Thêm thêm một fingerprint | Có thể xuất hiện nhiều bản sao, tăng mức sử dụng filter | **Không** |
| **CF.ADDNX** | Thường không thêm | Một false positive cũng có thể chặn item thực sự mới | **Không** |
| **SADD** | Không thêm member trùng | Kiểm tra theo giá trị member thực, trả số member mới | **Có**, trong phạm vi Set |

Khi một ứng dụng cần **chống ghi trùng hóa đơn hoặc chống phát sinh thanh toán trùng**, dùng CF.ADDNX để thay thế khóa duy nhất là sai: false positive có thể làm bỏ qua một hóa đơn hợp lệ, còn bộ lọc không phải bản ghi bền vững và đầy đủ về thao tác nghiệp vụ.

### 5.4. Xử lý lỗi thêm

Thao tác CF.ADD có thể thất bại do:

- Module Cuckoo không có trên server, hoặc user thiếu ACL.
- Key đã tồn tại nhưng không phải một Cuckoo filter.
- Filter đầy, cơ chế relocation/expansion không đáp ứng được.
- Redis gặp lỗi bộ nhớ, read-only replica, network hoặc timeout.

**Chỉ coi item đã được filter bao phủ khi lệnh thêm thật sự được chấp nhận.** Nếu ứng dụng vẫn dùng một CF thiếu item làm bộ lọc phủ định để bỏ qua database, các item bị bỏ lỡ sẽ trở thành **false negative ở cấp hệ thống**, dù thuật toán CF về lý thuyết có tính chất không âm tính giả dưới giả định chuẩn.

Khi một CF đã đầy hoặc không thể thêm, ứng dụng nên chuyển sang **kiểm tra nguồn chính xác trực tiếp**, lập cảnh báo và rebuild/đổi dung lượng, thay vì âm thầm coi item đã có trong filter.

## 6. Kiểm tra và quan sát với CF.EXISTS, CF.MEXISTS, CF.COUNT

### 6.1. CF.EXISTS: trả lời “có thể có”

Cú pháp:

~~~text
CF.EXISTS key item
~~~

Ví dụ:

~~~bash
redis-cli -p 6379 CF.EXISTS lab:cf:unique product:1001
redis-cli -p 6379 CF.EXISTS lab:cf:unique product:9999
~~~

Phản hồi Integer:

| Kết quả | Diễn giải nên dùng |
| --- | --- |
| **1** | Item **có thể** thuộc filter; có thể là true positive hoặc false positive |
| **0** | Fingerprint tương ứng không được tìm thấy ở vị trí tra cứu; kết luận vắng mặt chỉ đáng tin nếu filter chưa bị xóa nhầm/mất cập nhật |
| **Redis Error reply** | Không phải kết quả membership; kiểm tra key, module, quyền và trạng thái server |

Một item **chưa từng thêm** vẫn có khả năng trả 1; một item đã xóa đúng có thể trả 0 nhưng vẫn có thể trả 1 do một fingerprint va chạm còn lại. Không thiết kế business logic theo kỳ vọng “CF.EXISTS sẽ luôn bật/tắt chính xác theo một item”.

### 6.2. CF.MEXISTS: kiểm tra nhiều item trong một lời gọi

Cú pháp:

~~~text
CF.MEXISTS key item [item ...]
~~~

Ví dụ:

~~~bash
redis-cli -p 6379 CF.MEXISTS lab:cf:unique product:1001 product:9999 product:1002
~~~

Lệnh trả về một mảng kết quả membership tương ứng **theo thứ tự item truyền vào**. Mỗi phần tử là 0 hoặc 1 với ngữ nghĩa xấp xỉ của CF.EXISTS. Nó giúp giảm số round trip nếu cần kiểm tra một batch ID, nhưng phản hồi **không** phải danh sách member thật sự có trong database.

Nếu batch có 100 ID và 20 kết quả bằng 1, không được tự kết luận chính xác có 20 ID đã lưu. Một số có thể false positive; một số item thật có thể thiếu do dữ liệu đồng bộ hoặc thao tác xóa không an toàn.

### 6.3. CF.COUNT: không phải distinct count chính xác

Cú pháp:

~~~text
CF.COUNT key item
~~~

Ví dụ:

~~~bash
redis-cli -p 6379 CF.COUNT lab:cf:members user:42
redis-cli -p 6379 CF.COUNT lab:cf:members user:999
~~~

**CF.COUNT** phản ánh số dấu vân tay tương ứng có thể được tìm thấy cho item trong filter. Nó hữu ích khi muốn quan sát khả năng lưu các mục trùng, nhưng **không phải** một bộ đếm chính xác số lần item xuất hiện theo nguồn gốc. Va chạm fingerprint có thể ảnh hưởng kết quả; xóa có thể làm thay đổi count của nhiều item liên quan đến cùng fingerprint.

Phân biệt:

| Lệnh | Giá trị trả về | Câu hỏi trả lời |
| --- | --- | --- |
| **CF.EXISTS key item** | 0/1 | Item có thể đang được biểu diễn không? |
| **CF.MEXISTS key item...** | Mảng 0/1 | Những item nào trong batch có thể đang được biểu diễn? |
| **CF.COUNT key item** | Số đếm theo fingerprint | Có thể có bao nhiêu bản đại diện của item? |
| **SCARD setKey** | Số nguyên chính xác | Có bao nhiêu member khác nhau trong Set? |
| **PFCOUNT hllKey** | Cardinality ước lượng | Có khoảng bao nhiêu ID khác nhau từng được thêm vào HLL? |

Nếu cần **số lượng sản phẩm đang kích hoạt**, dùng thống kê chính xác ở nguồn dữ liệu/Set; CF.COUNT một item không trả tổng cardinality của cả tập.

### 6.4. Không thể liệt kê các item gốc

Redis Cuckoo filter **không cung cấp một lệnh tương đương SMEMBERS** để lấy lại danh sách item. Sau khi lưu một triệu fingerprint, bạn không thể lấy lại một triệu ID gốc chỉ từ filter để đối soát dữ liệu.

Nếu có nhu cầu audit, xóa theo ID, khôi phục sau sự cố, xuất danh sách thành viên hoặc tính lại filter, cần giữ một **nguồn dữ liệu có thẩm quyền** ngoài filter, chẳng hạn Redis Set có TTL/retention rõ ràng hoặc database.

## 7. Xóa bằng CF.DEL: tính năng mạnh và giới hạn quan trọng nhất

### 7.1. CF.DEL xóa một lần đại diện

Cú pháp:

~~~text
CF.DEL key item
~~~

Ví dụ trong filter độc lập:

~~~bash
redis-cli -p 6379 CF.RESERVE lab:cf:deletions 1000
redis-cli -p 6379 CF.ADD lab:cf:deletions user:42
redis-cli -p 6379 CF.EXISTS lab:cf:deletions user:42
redis-cli -p 6379 CF.DEL lab:cf:deletions user:42
redis-cli -p 6379 CF.EXISTS lab:cf:deletions user:42
~~~

**CF.DEL** trả **1 khi tìm được một fingerprint để xóa**, **0 khi không tìm thấy**. Phản hồi 1 không chứng minh đã xóa **đúng ID gốc**, vì filter không lưu ID đó nguyên vẹn. Nếu hai item có fingerprint va chạm, một lệnh xóa có thể tác động gián tiếp tới item khác.

### 7.2. Xóa một item chưa từng được thêm là nguy hiểm

Giả sử filter thật sự chỉ có user:42. Một item khác user:999 có thể tình cờ có fingerprint và bucket ứng viên đủ giống để CF.EXISTS user:999 trả 1. Nếu ứng dụng thấy kết quả đó rồi gọi **CF.DEL user:999**, nó có thể xóa dấu vân tay đại diện cho **user:42**. Từ đó CF.EXISTS user:42 có thể trả 0 dù user:42 vẫn thuộc tập thật.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant F as Cuckoo filter
    participant D as Database chính xác
    A->>F: CF.EXISTS user:999
    F-->>A: 1 (có thể là false positive)
    A->>F: CF.DEL user:999
    Note over F: Có thể xóa fingerprint của user:42
    A->>D: Kiểm tra user:42
    D-->>A: user:42 vẫn tồn tại
    A->>F: CF.EXISTS user:42
    F-->>A: Có thể trả 0 (sai lệch sau xóa)
~~~

Vì thế, **đừng quyết định xóa CF chỉ dựa trên CF.EXISTS=1**. Trước khi xóa cần biết từ **nguồn dữ liệu chính xác** rằng item thật sự đang được quản lý, đồng thời có giao thức cập nhật tránh double-delete/duplicate-add không kiểm soát.

### 7.3. CF.DEL không giống SREM, và COUNT không chữa được va chạm

| Tính chất | **SREM** trên Redis Set | **CF.DEL** trên Cuckoo filter |
| --- | --- | --- |
| Nhận diện item | So sánh giá trị member thật | So sánh fingerprint và vị trí |
| Xóa member chưa tồn tại | Không xóa member khác | Có rủi ro xóa nhầm nếu false positive |
| Lặp thao tác xóa | Thường an toàn ở mức Set: trả 0 lần tiếp theo | Có thể tiếp tục xóa fingerprint khác nếu xảy ra va chạm/đã thêm trùng |
| Trả danh sách còn lại | Có thể với SMEMBERS/SSCAN | Không thể lấy item gốc |
| Dùng làm nguồn quyền/quota chính xác | Có thể kết hợp quy tắc nghiệp vụ | Không nên |

Một lời gọi **CF.COUNT item** không bảo đảm item đó được thêm N lần thật sự. Do va chạm, count không đủ tin cậy để làm cơ chế quyết định “được xóa đúng N lần” như một reference counter chính xác.

### 7.4. Thiết kế xóa an toàn hơn: nguồn chính xác quyết định

Ví dụ dùng database quản lý quan hệ **(tenantId, productId)** chính xác và filter chỉ là cache/prefilter:

1. Khi thêm, ghi quan hệ vào database bằng **unique constraint** và xác nhận thành công.
2. Chỉ khi quan hệ thực sự chuyển từ **không tồn tại → tồn tại**, ứng dụng/consumer cập nhật filter.
3. Khi xóa, thực hiện thao tác database có điều kiện để xác nhận **tồn tại → bị xóa**.
4. Chỉ gửi **một thao tác CF.DEL** cho một lần chuyển trạng thái hợp lệ, theo cơ chế outbox hoặc đồng bộ đáng tin cậy.
5. Nếu không chắc lệnh CF.DEL đã chạy do timeout, **không retry xóa mù**; kiểm tra nhật ký thay đổi/request ID hoặc chọn rebuild từ nguồn chính xác.
6. Định kỳ đối soát mẫu hoặc rebuild filter khi giao thức đồng bộ có sự cố.

Việc xác nhận item có thật trong database **giảm nguy cơ xóa nhầm**, nhưng không loại bỏ hoàn toàn rủi ro của fingerprint collision: một CF.DEL đối với item thật vẫn có thể xóa nhầm fingerprint tương đương khác nếu filter không phân biệt được. Nếu nghiệp vụ yêu cầu bảo đảm tuyệt đối về âm tính giả, giải pháp là **dùng dữ liệu chính xác thay vì phụ thuộc CF**.

### 7.5. Trùng lặp và thứ tự thêm/xóa

Ví dụ sai:

~~~text
CF.ADD item-X      -- thành công
CF.ADD item-X      -- retry, thêm fingerprint lần nữa
CF.DEL item-X      -- xóa một fingerprint
CF.EXISTS item-X   -- có thể vẫn trả 1 vì còn fingerprint khác
~~~

Nếu application muốn mô hình **mỗi item chỉ xuất hiện một lần**, dùng CF.ADDNX có thể giảm thêm lặp, nhưng nó lại có khả năng bỏ qua item mới do false positive. Do đó phải chọn giữa hai đánh đổi dựa trên nghiệp vụ, không thể có đầy đủ ngữ nghĩa của unique constraint chỉ nhờ CF.ADDNX.

Nếu theo mô hình **số bản tham chiếu (reference count)**, cần nguồn đếm chính xác và điều phối thêm/xóa nhất quán. Một filter xấp xỉ tự nó không phải sổ cái reference count.

## 8. Thêm hàng loạt với CF.INSERT và CF.INSERTNX

### 8.1. Cú pháp batch

RedisBloom cung cấp cách thêm nhiều item trong một lệnh:

~~~text
CF.INSERT key [CAPACITY capacity] [NOCREATE] ITEMS item [item ...]
CF.INSERTNX key [CAPACITY capacity] [NOCREATE] ITEMS item [item ...]
~~~

Đây là các lệnh dành cho **batch insertion**:

- **CF.INSERT**: thực hiện thêm từng item theo ngữ nghĩa cho phép thêm lại.
- **CF.INSERTNX**: cố thêm từng item khi bộ lọc nhận định item chưa có, tương ứng đánh đổi của CF.ADDNX.
- **CAPACITY**: chỉ định capacity khởi đầu trong tình huống cần **tạo filter mới**; không phải cách resize một filter đã tồn tại.
- **NOCREATE**: không tự tạo filter nếu key chưa tồn tại; dùng khi muốn phát hiện thiếu bước khởi tạo hoặc key đã bị hết hạn.
- **ITEMS**: bắt đầu danh sách item cần thêm; số item trong batch có thể lớn hơn một.

~~~bash
redis-cli -p 6379 CF.RESERVE lab:cf:batch 200
redis-cli -p 6379 CF.INSERT lab:cf:batch ITEMS event:1 event:2 event:3
redis-cli -p 6379 CF.INSERTNX lab:cf:batch ITEMS event:2 event:4
redis-cli -p 6379 CF.MEXISTS lab:cf:batch event:1 event:2 event:3 event:4
~~~

Ở dataset nhỏ, CF.INSERT thường ghi nhận các item 1, 2, 3; CF.INSERTNX thường bỏ qua event:2 và thêm event:4. Các lệnh batch trả **một kết quả tương ứng mỗi item**, thay vì một số đếm distinct tổng hợp. Hãy đọc và xử lý từng phần tử phản hồi theo đúng tài liệu phiên bản RedisBloom đang triển khai.

### 8.2. Phản hồi batch không phải SCARD

Nếu CF.INSERTNX trả 0 cho một phần tử, ý nghĩa thông thường là item được nhận định đã có và **không được thêm mới**. Không dùng phản hồi 0 làm cơ sở quyết định bỏ qua một khoản phí hoặc một quyền mới, vì false positive có thể khiến **item thực sự chưa có cũng bị bỏ qua**.

Một batch không có exception **không có nghĩa mọi entry đều thay đổi trạng thái**. Với lệnh cho phép thêm không điều kiện, số lần ghi dấu vân tay cũng không tương đương số ID khác nhau. Nếu các item tới từ luồng sự kiện, cần chuẩn hóa/dedupe upstream theo mục tiêu nghiệp vụ.

### 8.3. NOCREATE hữu ích khi vòng đời key phải được kiểm soát

Ví dụ:

~~~bash
# Filter đã có do bước CF.RESERVE: ghi được.
redis-cli -p 6379 CF.INSERTNX lab:cf:batch NOCREATE ITEMS event:5 event:6
~~~

Nếu filter bị xóa hoặc hết hạn ngoài ý muốn, một batch dùng **NOCREATE** có thể báo lỗi rõ ràng thay vì âm thầm tạo lại một filter rỗng rồi khiến tất cả ID cũ biến mất khỏi kết quả membership.

Đối với prefilter dùng để **loại bỏ truy vấn khi CF.EXISTS=0**, phát hiện việc thiếu filter và chuyển sang database trực tiếp an toàn hơn tự tạo một filter rỗng rồi tin vào những kết quả phủ định.

### 8.4. Lỗi giữa batch và retry

Một lệnh batch có thể không thực hiện được mọi item nếu gặp giới hạn capacity hoặc lỗi; riêng phản hồi từng item và hành vi trả lỗi phải được kiểm tra theo phiên bản RedisBloom. Redis xử lý lệnh theo thứ tự nhưng **không cung cấp transaction rollback kiểu SQL** cho mọi tình huống lỗi runtime. Đừng cho rằng nếu một batch gặp lỗi thì không có bất kỳ dấu vân tay nào được ghi.

Khi timeout xảy ra sau khi gửi CF.INSERT:

- Có thể một phần hoặc toàn bộ item đã được thêm trước khi client mất phản hồi.
- Retry **CF.INSERT** có thể thêm fingerprint trùng, làm thay đổi tải và count.
- Retry **CF.INSERTNX** giúp giảm trùng ở các item filter nhận diện được, nhưng có false positive và không tạo uniqueness chính xác.
- Với hệ thống đòi hỏi state chính xác, lưu event ID/operation ID ở nguồn có thẩm quyền và dùng **rebuild có kiểm soát** nếu trạng thái CF không còn đáng tin.

Với workload rất lớn, chia batch thành nhóm kích thước hợp lý để giảm chi phí mạng mà không tạo lệnh quá nặng trên server; đo latency khi filter gần đầy vì việc relocation có thể làm thời gian thêm tăng.

## 9. Sizing, expansion, false-positive rate và chi phí bộ nhớ

### 9.1. Capacity không phải số item chính xác hiện còn trong database

Giả sử bạn dự kiến mỗi ngày có khoảng 500.000 cặp user–product cần theo dõi. Nếu reserve capacity 1.000 rồi thêm hàng trăm nghìn item, filter có thể phải mở rộng nhiều lần hoặc thất bại, tùy cấu hình.

Capacity cần tính theo **mức sử dụng đỉnh có thể đồng thời tồn tại**, không chỉ tổng ID mới trung bình mỗi giờ. Cùng một item được CF.ADD lặp nhiều lần cũng có thể chiếm nhiều vị trí hơn dự kiến. Nếu hệ thống có xóa và thêm liên tục, kích thước hữu hiệu có thể bị ảnh hưởng bởi va chạm, relocation, mức đầy và các sub-filter đã được tạo.

### 9.2. Sai số Cuckoo filter không chỉ có một con số mặc định

Tỷ lệ **false positive** phụ thuộc vào fingerprint, bucket size, mức tải và cách triển khai/mở rộng filter. Không có một ngưỡng như “mọi Cuckoo filter luôn sai dưới 1%” đúng với tất cả capacity và phiên bản.

Ví dụ lựa chọn:

| Mức độ false positive | Hệ quả |
| --- | --- |
| Thấp | Ít lần kiểm tra database dư thừa hơn, có thể tốn thêm không gian/cấu hình |
| Cao | Một số truy vấn bị gửi tới database dù item không tồn tại |
| Gần đầy | Thêm có thể chậm do relocation, hoặc fail nếu không mở rộng được |
| Nhiều sub-filter | Có thể tăng chi phí kiểm tra và false positive tổng hợp |
| Xóa nhiều không có sổ cái | Nguy cơ sai lệch membership và âm tính giả tăng |

Một mục tiêu như **FPR dưới 0,5% trên dữ liệu thực** cần được **đo kiểm** bằng tập ID không từng thêm, tại các mức tải khác nhau. Không chỉ nhìn CF.INFO rồi khẳng định tỷ lệ false positive chính xác sẽ bằng một giá trị lý thuyết.

### 9.3. Vì sao mở rộng nhiều lần có thể tăng sai số tổng?

Một cơ chế expansion có thể tạo thêm các sub-filter khi cấu trúc trước đó đầy. Để kiểm tra item, engine có thể phải xét trạng thái qua nhiều sub-filter. Nếu mỗi sub-filter có một xác suất false positive nhất định, xác suất “bất kỳ sub-filter nào báo có” có thể tăng khi số sub-filter tăng.

Đây là nguyên tắc thống kê; cách phân phối capacity, fingerprint và tối ưu của RedisBloom cụ thể cần được xác nhận trên phiên bản đang dùng. **Không mặc định mở rộng filter là miễn phí** về RAM, CPU, độ trễ và FPR.

### 9.4. Đo bộ nhớ thật

~~~bash
redis-cli -p 6379 CF.INFO lab:cf:members
redis-cli -p 6379 MEMORY USAGE lab:cf:members
redis-cli -p 6379 TYPE lab:cf:members
redis-cli -p 6379 INFO memory
~~~

**CF.INFO** cho biết thông tin cấu trúc do module cung cấp; **MEMORY USAGE** cho biết ước lượng bộ nhớ Redis dành cho key. Không tính RAM bằng cách lấy số item nhân độ dài chuỗi ID: filter không lưu ID gốc như một Set. Nhưng vẫn có overhead của Redis key, module data, bộ nhớ allocator và bộ nhớ replication/persistence.

TYPE có thể hiển thị kiểu module, không giống String/Set truyền thống. Không dùng **SET** hay **HSET** lên cùng key Cuckoo filter để “thêm metadata”; hãy đặt metadata ở key riêng nếu cần.

### 9.5. Kế hoạch công suất theo từng giai đoạn

Một quy trình sizing thực tế:

1. Ước lượng **số ID cần biểu diễn cùng lúc** ở mức p95/p99 hoặc worst case.
2. Xác định mức **thêm lặp**, tần suất xóa và chính sách TTL/rebuild.
3. Thử các cấu hình capacity/BUCKETSIZE/MAXITERATIONS/EXPANSION trên Redis lab cùng phiên bản production.
4. Đo RAM, thời gian thêm, thời gian kiểm tra và số lỗi full tại 25%, 50%, 75%, 90% mức tải mong đợi.
5. Kiểm tra FPR thực nghiệm trên những ID khác với tập được thêm.
6. Kiểm tra hành vi xóa khi nhiều ID có fingerprint trùng và khi có retry/double-delete.
7. Dự phòng monitoring và quy trình thay thế filter trước khi đạt vùng tải không an toàn.

Nếu mục tiêu FPR, độ trễ và an toàn xóa không đạt dù tăng capacity, hãy xem xét Redis Set hoặc mô hình hybrid thay vì tăng cấu hình CF vô hạn.

## 10. TTL, nguồn sự thật và khả năng phục hồi trạng thái

### 10.1. Một CF key hết hạn khác với việc xóa từng item

~~~text
CF.DEL filter item-A   -> thử loại một fingerprint của item-A
EXPIRE filter 3600     -> đặt thời hạn của cả filter key
DEL filter             -> xóa toàn bộ Cuckoo filter ngay lập tức
~~~

Ba thao tác trên mang ba ý nghĩa khác nhau. EXPIRE không biết item nào đã thêm lúc nào; các item không có TTL riêng theo giao thức CF.* cơ bản. Nếu cần “mỗi membership tự hết hạn sau 15 phút” hãy cân nhắc:

- Chia filter theo các **bucket thời gian**; tuy nhiên không thể suy diễn chính xác một item thuộc bucket nào sau khi chỉ có filter, nếu không có metadata riêng.
- Dùng Redis Set/Sorted Set có ID và timestamp hoặc database để biết item nào cần xóa.
- Dùng lịch rebuild định kỳ từ dữ liệu nguồn thay vì gọi CF.DEL cho từng item hết hạn khi không có quy tắc xóa an toàn.

### 10.2. Ghi và xóa không thể giao dịch nguyên tử với database ngoài Redis chỉ nhờ CF.*

Giả sử database là nguồn chính xác:

~~~mermaid
flowchart TB
    A["Thay đổi thành viên tại database"] --> B["Transaction/outbox ghi event thay đổi"]
    B --> C["Consumer có idempotency đọc event"]
    C --> D["Cập nhật CF hoặc kích hoạt rebuild"]
    D --> E["Ứng dụng dùng CF như bộ lọc hỗ trợ"]
    E --> F["Kiểm tra DB khi cần kết quả chính xác"]
~~~

Database commit thành công nhưng consumer cập nhật CF thất bại có thể làm CF **thiếu item**. Nếu ứng dụng tin tuyệt đối vào CF.EXISTS=0 để bỏ qua database thì sẽ bỏ sót item thật. Vì thế, một mô hình an toàn hơn là có cờ **filter-ready/coverage version**: chỉ sử dụng kết quả phủ định khi đã biết filter được xây từ một snapshot nhất quán và mọi thay đổi sau snapshot được áp dụng đầy đủ.

Trong thời gian cập nhật chưa đồng bộ hoặc đang rebuild, chuyển sang đường **kiểm tra chính xác tại nguồn**, dù chi phí tăng.

### 10.3. Cần phân biệt timeout thêm và timeout xóa

| Tình huống | Nguy cơ khi retry | Cách ứng xử |
| --- | --- | --- |
| **CF.ADD** timeout | Có thể thêm lặp fingerprint | Xác minh/tracking operation, cân nhắc rebuild nếu không chắc |
| **CF.ADDNX** timeout | Có thể đã thêm, retry thường bị bỏ qua nhưng có false positive | Không dùng làm bằng chứng uniqueness chính xác |
| **CF.DEL** timeout | **Double-delete có thể gây hỏng membership** khi fingerprint trùng | Không retry mù; dùng nguồn sự thật và cơ chế khôi phục |
| **CF.RESERVE** timeout | Có thể key đã được tạo | Kiểm tra key/module/metadata, không tự DEL reserve lại |
| **CF.EXISTS** timeout | Không có câu trả lời membership | Fallback DB theo chính sách; không coi timeout là 0 |

Nếu yêu cầu tuyệt đối không được bỏ sót item thật, **bất kỳ lỗi cập nhật filter nào** nên khiến hệ thống ngừng tin vào kết quả âm tính của filter đó cho đến khi đã kiểm tra/rebuild xong.

### 10.4. Rebuild và chuyển sang filter mới

Một phương án khi dữ liệu nguồn còn đầy đủ:

1. Chọn tên key **mới có phiên bản**, chẳng hạn **catalog:cf:v2**.
2. Reserve capacity phù hợp, nạp dữ liệu từ snapshot nguồn chính xác, không nạp trực tiếp từ CF cũ vì không liệt kê được ID.
3. Đồng bộ các thay đổi phát sinh trong quá trình nạp bằng changelog/outbox hoặc một cửa sổ tạm dừng ghi được thiết kế.
4. Đo thống kê và đối chiếu mẫu với Set/database, xác định filter đã bao phủ dữ liệu đến mốc nào.
5. Chỉ chuyển ứng dụng sang CF mới sau khi đã có cơ chế **cutover** bảo đảm không bỏ sót thay đổi.
6. Giữ filter cũ trong thời gian rollback phù hợp; chỉ xóa sau khi có chứng cứ hệ thống đã chuyển an toàn.

Không xây một CF mới từ trạng thái **CF.EXISTS** của filter cũ trên một tập ID bất kỳ rồi coi đó là nguồn sự thật: false positive của filter cũ sẽ lan sang filter mới, còn item thiếu không tự được phục hồi.

## 11. Java với Spring Data Redis: gửi lệnh CF.* và xử lý lỗi đúng

### 11.1. Vì sao cần kiểm tra khả năng hỗ trợ lệnh module?

RedisBloom không phải nhóm lệnh cơ bản của mọi bản Redis. Một Java client có thể không cung cấp phương thức đặt tên **cfAdd**, **cfDel** hoặc **cfExists** ở cùng một phiên bản API. Khi đó, có thể dùng **đường thực thi lệnh module/raw command** được client hỗ trợ; nhưng cần xác minh cách driver mã hóa đối số, giải mã RESP và routing khi dùng Redis Cluster.

Ví dụ dưới đây sử dụng **Spring Data Redis** với **StringRedisTemplate** đã được cấu hình trong ứng dụng Spring Boot. Một số driver/version hỗ trợ thực thi lệnh module bằng **RedisConnection.execute**. Đừng coi đây là API phổ biến với mọi provider: xác minh trên đúng phiên bản Spring Data Redis và client đang sử dụng, đồng thời thử nghiệm tích hợp trên server có RedisBloom.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class CuckooMembershipService {
    private final StringRedisTemplate redis;

    public CuckooMembershipService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    private long intReply(String command, String key, String item) {
        // Chỉ dùng tên command do mã ứng dụng quyết định,
        // tuyệt đối không cho client gửi command tùy ý.
        Long value = redis.execute((RedisCallback<Long>) connection -> {
            Object raw = connection.execute(
                    command,
                    utf8(key),
                    utf8(item));

            if (raw instanceof Number n) {
                return n.longValue();
            }
            throw new IllegalStateException(
                    "Unexpected Redis reply for " + command);
        });
        return Objects.requireNonNull(value, "Missing Redis response");
    }

    public boolean mayContain(String key, String item) {
        return intReply("CF.EXISTS", key, item) == 1L;
    }

    public boolean addIfProbablyMissing(String key, String item) {
        // false có nghĩa CF không thêm vì nó nhận định đã tồn tại,
        // không chứng minh item thực sự có trong database.
        return intReply("CF.ADDNX", key, item) == 1L;
    }

    public boolean deleteFingerprint(String key, String item) {
        // Chỉ gọi khi nguồn chính xác đã ghi nhận xóa có điều kiện.
        // Không retry mù lệnh này nếu không nhận được phản hồi!
        return intReply("CF.DEL", key, item) == 1L;
    }
}
~~~

Đoạn code giả định:

- Một Redis server hỗ trợ lệnh **CF.*** và có quyền thực thi các lệnh đó.
- Filter đã được khởi tạo đúng schema/capacity; **CF.EXISTS** được gọi trên key hợp lệ.
- Caller đã kiểm tra **key/item** không rỗng, độ dài chấp nhận được và key thuộc namespace được phép.
- Dữ liệu key/item được mã hóa bằng UTF-8 nhất quán giữa các service.

**Không tự động coi exception là false.** Nếu RedisBloom chưa được bật, key bị mất, kết nối timeout hoặc Redis báo lỗi, ứng dụng phải xử lý đó là **filter unavailable** và cân nhắc truy vấn nguồn chính xác. Trả **false** cho tất cả lỗi có thể khiến hệ thống bỏ qua item thật.

### 11.2. Lớp nghiệp vụ nên có nguồn xác thực cuối

Ví dụ luồng xử lý an toàn hơn để kiểm tra một membership chính xác:

~~~java
public boolean memberExists(String tenantId, String productId) {
    // Các giá trị tenantId/productId phải được xác thực trước.
    String filterKey = "catalog:cf:tenant:" + tenantId;

    if (filterCoverage.isCertified(filterKey)) {
        try {
            if (!cuckooMembershipService.mayContain(filterKey, productId)) {
                // Chỉ tối ưu bằng phản hồi âm tính khi filter được
                // chứng nhận đầy đủ và đường xóa không phá độ tin cậy.
                return false;
            }
        } catch (RuntimeException ex) {
            // Log/metric lỗi CF, sau đó dùng nguồn chính xác.
            metrics.markFilterUnavailable(filterKey);
        }
    }

    return productRepository.existsForTenant(tenantId, productId);
}
~~~

Đây là **mã minh họa đặt trong một service đã có các dependency** filterCoverage, cuckooMembershipService, metrics và productRepository; không phải đoạn Java độc lập có thể biên dịch khi thiếu các thành phần đó.

Điều kiện **isCertified** ở đây đại diện cho một **hợp đồng nghiệp vụ thực**: filter được xây đủ từ nguồn dữ liệu, mọi cập nhật quan trọng đã được phản ánh, không có xóa nhầm/không an toàn, TTL còn hợp lệ và sự cố đã được xử lý. Không tự tạo một boolean “filterReady=true” cố định rồi xem như đã có bảo đảm đó.

Khi không thể chứng minh filter không có âm tính giả, thiết kế có thể **luôn kiểm tra DB**, hoặc chỉ dùng CF để ưu tiên/caching thông tin không quan trọng, thay vì sử dụng phản hồi 0 để loại bỏ dữ liệu thật.

### 11.3. Không lạm dụng CF.ADDNX cho chống trùng nghiệp vụ

Ví dụ nghiệp vụ “chỉ tạo một đơn hàng cho một request ID”:

~~~text
Yêu cầu xử lý payment-901
    -> CF.ADDNX payments:filter payment-901
    -> nếu trả 0 thì từ chối xử lý
~~~

Mẫu trên **không an toàn**: một ID mới có thể bị false positive, khiến lệnh CF.ADDNX trả 0 và một khoản thanh toán hợp lệ bị từ chối. Nếu lệnh trả 1 rồi service crash, filter cũng không nói được database/đối tác thanh toán đã commit chưa.

Giải pháp đúng hơn là một **unique constraint / idempotency record** ở hệ dữ liệu phù hợp, hoặc một state machine giao dịch với định danh request rõ ràng. Cuckoo filter có thể hỗ trợ giảm lưu lượng tra cứu nếu đã kiểm soát được sai số và đường fallback, không thay thế nền tảng idempotency chính xác.

### 11.4. Redis Cluster và raw command

Trong Redis Cluster, một CF key thuộc **một hash slot**, không chia fingerprint của cùng key sang nhiều shard. Nếu dùng raw module command, client phải **định tuyến theo key** và xử lý MOVED/ASK hoặc topology refresh tương thích. Một client standalone kết nối ngẫu nhiên đến một node Cluster có thể nhận chuyển hướng hoặc lỗi.

Nếu sử dụng Redis Cluster với dữ liệu theo tenant:

~~~text
catalog:cf:{tenant-42}:products
catalog:db-cache:{tenant-42}:meta
~~~

Hai key trên dùng hash tag **tenant-42** để nằm cùng slot nếu có yêu cầu phối hợp nhiều key trên Redis; nhưng bản thân **CF.ADD/CF.EXISTS/CF.DEL** chỉ thao tác **một key**. Đưa mọi tenant vào một tag chung khiến toàn bộ tải dồn lên một shard, không phải cách mở rộng tốt.

## 12. Thực hành redis-cli: thêm, kiểm tra, xóa và quan sát sai số

Thực hành này dùng Redis lab tại cổng 6379 **đã có RedisBloom/Cuckoo**. Chỉ dùng key có tiền tố **lab:cf:**. Không chạy DEL/EXPIRE trên filter production hoặc filter dùng chung. Vì các kết quả CF là xác suất, với dữ liệu nhỏ phần lớn đáp ứng kỳ vọng, nhưng **không mặc định mọi câu lệnh membership đều phải khớp chính xác như Set**.

### Bước 1 — Khởi tạo filter độc lập

~~~bash
# Chỉ xóa filter do bài lab này sở hữu để có trạng thái ban đầu.
redis-cli -p 6379 DEL lab:cf:lesson
redis-cli -p 6379 CF.RESERVE lab:cf:lesson 1000
redis-cli -p 6379 CF.INFO lab:cf:lesson
~~~

CF.RESERVE trả **OK** nếu được tạo thành công. Hãy ghi lại CF.INFO trước khi thêm item. Nếu server báo unknown command, dừng lab và kiểm tra tính năng RedisBloom; không cố sử dụng Set rồi gọi CF.* trên nó.

### Bước 2 — Thêm và kiểm tra

~~~bash
redis-cli -p 6379 CF.ADD lab:cf:lesson user:42
redis-cli -p 6379 CF.ADD lab:cf:lesson user:17
redis-cli -p 6379 CF.EXISTS lab:cf:lesson user:42
redis-cli -p 6379 CF.EXISTS lab:cf:lesson user:9999
redis-cli -p 6379 CF.MEXISTS lab:cf:lesson user:17 user:42 user:9999
~~~

Thông thường CF.EXISTS user:42 và user:17 trả **1**; user:9999 thường trả **0**. Kết quả **1 cho user:9999 vẫn có thể là false positive**, không phải lỗi bắt buộc phải sửa Redis. CF.MEXISTS trả một danh sách 0/1 theo đúng thứ tự ID.

### Bước 3 — Quan sát việc thêm trùng

~~~bash
redis-cli -p 6379 CF.COUNT lab:cf:lesson user:42
redis-cli -p 6379 CF.ADD lab:cf:lesson user:42
redis-cli -p 6379 CF.COUNT lab:cf:lesson user:42
~~~

Lệnh ADD lần hai có thể thêm một bản fingerprint nữa. CF.COUNT thường tăng từ giá trị gần 1 lên gần 2 trong ví dụ ít item; **không** dùng con số đó như một bộ đếm giao dịch chính xác.

### Bước 4 — So sánh CF.ADDNX

~~~bash
redis-cli -p 6379 CF.RESERVE lab:cf:lesson:nx 1000
redis-cli -p 6379 CF.ADDNX lab:cf:lesson:nx product:1001
redis-cli -p 6379 CF.ADDNX lab:cf:lesson:nx product:1001
redis-cli -p 6379 CF.ADDNX lab:cf:lesson:nx product:1002
redis-cli -p 6379 CF.MEXISTS lab:cf:lesson:nx product:1001 product:1002
~~~

Thông thường CF.ADDNX lần đầu cho product:1001 trả 1, lần hai trả 0 và product:1002 trả 1. Nếu product:1002 từng bị false positive thì nó có thể không được thêm, chính là lý do **ADDNX không tạo uniqueness chính xác**.

### Bước 5 — Thử xóa đúng một lần

~~~bash
redis-cli -p 6379 CF.RESERVE lab:cf:lesson:delete 1000
redis-cli -p 6379 CF.ADD lab:cf:lesson:delete task:11
redis-cli -p 6379 CF.EXISTS lab:cf:lesson:delete task:11
redis-cli -p 6379 CF.DEL lab:cf:lesson:delete task:11
redis-cli -p 6379 CF.EXISTS lab:cf:lesson:delete task:11
~~~

Trong tình huống đơn giản, DEL trả 1 và CF.EXISTS sau đó thường trả 0. **Không nên chạy nhiều lần CF.DEL cùng item** để thử nghiệm việc retry trên filter có dữ liệu đáng giữ: một lần xóa nữa không phải thao tác idempotent chắc chắn.

### Bước 6 — Batch insert

~~~bash
redis-cli -p 6379 CF.RESERVE lab:cf:lesson:batch 1000
redis-cli -p 6379 CF.INSERT lab:cf:lesson:batch ITEMS evt:1 evt:2 evt:3
redis-cli -p 6379 CF.INSERTNX lab:cf:lesson:batch NOCREATE ITEMS evt:2 evt:4
redis-cli -p 6379 CF.MEXISTS lab:cf:lesson:batch evt:1 evt:2 evt:3 evt:4
redis-cli -p 6379 CF.INFO lab:cf:lesson:batch
~~~

Quan sát phản hồi theo từng item và so với kết quả membership. Nếu dùng **CAPACITY** trong CF.INSERT khi key chưa tồn tại, tham số đó dành cho bước khởi tạo, không thay đổi capacity của filter hiện có.

### Bước 7 — Kiểm tra sai kiểu và TTL

~~~bash
redis-cli -p 6379 SET lab:cf:lesson:wrongtype plain-string
redis-cli -p 6379 CF.EXISTS lab:cf:lesson:wrongtype task:11
redis-cli -p 6379 DEL lab:cf:lesson:wrongtype

redis-cli -p 6379 EXPIRE lab:cf:lesson 300
redis-cli -p 6379 TTL lab:cf:lesson
redis-cli -p 6379 CF.INFO lab:cf:lesson
redis-cli -p 6379 MEMORY USAGE lab:cf:lesson
~~~

Lệnh CF.EXISTS trên key String thông thường được kỳ vọng báo lỗi kiểu dữ liệu hoặc format không phù hợp; **không** coi lỗi đó là phản hồi 0. TTL 300 giây áp dụng cho toàn bộ filter, không phải từng user ID bên trong.

### Bước 8 — So sánh cùng Redis Set

~~~bash
redis-cli -p 6379 SADD lab:cf:lesson:exact user:42 user:17
redis-cli -p 6379 SISMEMBER lab:cf:lesson:exact user:42
redis-cli -p 6379 SISMEMBER lab:cf:lesson:exact user:9999
redis-cli -p 6379 SCARD lab:cf:lesson:exact
redis-cli -p 6379 SMEMBERS lab:cf:lesson:exact
~~~

Set có số lượng chính xác và có thể liệt kê/kiểm tra member thật. Cuckoo filter chỉ cho biết membership xấp xỉ và không thể liệt kê item. Bài tập mở rộng: tạo nhiều ID thử nghiệm ở môi trường riêng, thêm vào Set và CF, sau đó kiểm tra một tập ID chưa từng thêm để đo tỷ lệ false positive quan sát được; không chạy script nặng trên Redis chung.

### Bước 9 — Dọn đúng key của bài lab

~~~bash
redis-cli -p 6379 DEL lab:cf:lesson lab:cf:lesson:nx lab:cf:lesson:delete
redis-cli -p 6379 DEL lab:cf:lesson:batch lab:cf:lesson:exact
~~~

Không dùng FLUSHDB/FLUSHALL để dọn một bài thực hành. Khi DEL filter, mọi fingerprint mất đi; nếu có ứng dụng đang dùng kết quả âm tính từ filter đó, việc xóa có thể làm thay đổi hành vi nghiệp vụ ngay lập tức.

## 13. Vận hành Redis Cuckoo filter: quan sát, lỗi và khôi phục

### 13.1. Theo dõi cả độ tin cậy của filter, không chỉ RAM

Một CF có thể còn nhỏ và truy vấn rất nhanh nhưng **không đáng tin** vì worker bỏ lỡ cập nhật, TTL hết hạn hoặc một số lần xóa bị lặp. Các metric quan trọng:

| Metric/công cụ | Cần trả lời câu hỏi gì? |
| --- | --- |
| **CF.INFO** | Filter có bao nhiêu bucket/sub-filter, mức tải và thông số cấu hình gì? |
| **MEMORY USAGE** | Chi phí RAM của một CF thực tế bao nhiêu? |
| **INFO memory** | Redis còn dư bộ nhớ và có áp lực OOM/eviction không? |
| **INFO commandstats** | Tần suất/chi phí CF.ADD, CF.DEL, CF.EXISTS và các lệnh khác ra sao? |
| **SLOWLOG GET** | Lệnh module nào xử lý chậm đáng chú ý ở server? |
| **Tỷ lệ lỗi thêm** | Có vượt capacity, lỗi full, OOM hoặc module unavailable không? |
| **Tỷ lệ false positive đo bằng mẫu** | Bao nhiêu item CF báo có nhưng database xác nhận không có? |
| **Tỷ lệ false negative đo bằng mẫu** | Có item DB nói có mà CF trả 0 không? Nếu có, điều tra ngay |
| **Độ trễ đồng bộ** | Sau commit DB bao lâu filter mới nhận thay đổi? |
| **Số lần CF.DEL lặp/không chắc kết quả** | Có nguy cơ double-delete phá trạng thái membership không? |
| **Thời điểm rebuild/cutover** | Filter hiện hành được chứng nhận bao phủ dữ liệu đến mốc nào? |

Đo hiệu năng ở cả Redis và ứng dụng Java: p50/p95/p99 của thao tác CF, thời gian chờ connection, timeout, số lần fallback database và tải database khi filter không sẵn sàng.

### 13.2. Đừng dùng tỷ lệ hit của CF làm tỷ lệ tồn tại thật

Giả sử 10.000 lần CF.EXISTS có 4.000 lần trả 1. Điều này **không** chứng minh 40% ID thực sự tồn tại: số trả 1 gồm cả true positive và false positive. Để đo chất lượng:

1. Chọn mẫu query theo phân phối lưu lượng thật.
2. Với mỗi CF.EXISTS=1, kiểm tra database để phân biệt positive thật/giả.
3. Chọn mẫu những item **database xác nhận có** rồi kiểm tra CF.EXISTS để phát hiện âm tính giả ở cấp hệ thống.
4. Phân tách kết quả theo tenant, thời gian tồn tại filter, mức đầy và đường thêm/xóa.
5. Dừng tin vào phản hồi âm tính của filter nếu phát hiện thiếu cập nhật hoặc xóa không an toàn.

Đừng báo cáo mỗi “tỷ lệ positive” như một chỉ số FPR: **FPR = số false positive / tổng số item thật sự âm tính được kiểm tra**, không phải số phản hồi 1 chia tổng request.

### 13.3. Các lỗi thường gặp

| Tình huống | Ý nghĩa có thể có | Hướng xử lý |
| --- | --- | --- |
| **unknown command CF.ADD** | Chưa bật RedisBloom/Cuckoo tại endpoint | Kiểm tra bản phân phối/module và route |
| **Key đã tồn tại khi CF.RESERVE** | Đã khởi tạo filter hoặc key bị trùng tên | Kiểm tra metadata/type; không DEL dữ liệu production |
| **WRONGTYPE / invalid filter** | Key chứa kiểu/format không phải Cuckoo filter | Sửa namespace và đường ghi; không ghi đè tùy tiện |
| **CF.ADD/INSERT bị lỗi full** | Không đủ capacity/expansion/relocation | Chuyển fallback, cảnh báo và rebuild/sizing |
| **CF.ADDNX trả 0** | Filter nhận định item có mặt | Không suy ra uniqueness chính xác |
| **CF.EXISTS trả 1 với ID không có trong DB** | False positive hoặc dữ liệu CF còn stale sau xóa | Chấp nhận nếu chỉ là prefilter; kiểm tra nguồn chính xác |
| **CF.EXISTS trả 0 với ID có trong DB** | Sai lệch sau xóa, filter thiếu cập nhật, mất key hoặc lỗi lifecycle | Tắt tối ưu âm tính, điều tra và rebuild |
| **CF.DEL trả 0** | Không tìm thấy fingerprint để xóa | Kiểm tra thao tác trước đó, không tự suy ra DB đã/đang xóa |
| **CF.DEL timeout** | Không biết chắc đã xóa hay chưa | Không retry mù; đối soát bằng operation log/nguồn thật |
| **NOAUTH/NOPERM** | Thiếu xác thực/ACL lệnh module | Điều chỉnh quyền tối thiểu cần thiết |
| **OOM** | Redis không thể đáp ứng nhu cầu bộ nhớ | Điều tra RAM, số filter, capacity, chính sách eviction |
| **READONLY** | Gửi lệnh ghi vào replica | Định tuyến lại primary/master |
| **MOVED/ASK** | Cluster yêu cầu chuyển hướng slot | Dùng cluster-aware client cho module command |
| **TTL hết hạn** | Mất cả trạng thái filter | Fallback nguồn thật, thiết kế lại retention |
| **Kết quả count không như số lần thêm** | Fingerprint collision, duplicate hoặc semantics gần đúng | Không dùng CF.COUNT làm sổ cái nghiệp vụ |

Khi nhận phản hồi lỗi Redis, **không ép lỗi thành số 0** rồi trả về “item không thuộc tập”. Sự khác biệt giữa **một membership test âm tính hợp lệ** và **không kiểm tra được** là ranh giới an toàn của toàn bộ thiết kế.

### 13.4. Redis Cluster, replica và tính bền vững

Mỗi Cuckoo filter là **một Redis key** thuộc **một hash slot** trong Redis Cluster. Một CF có tải rất cao không tự được phân tán fingerprint giữa nhiều master. Có thể phân vùng theo tenant/khoảng thời gian nếu muốn chia tải, nhưng khi đó ứng dụng phải biết ID thuộc filter nào; không có lệnh CF.EXISTS tự tìm trên mọi filter.

Redis replication thường bất đồng bộ, nên một ghi CF.ADD đã được primary trả lời vẫn có thể chưa đến replica trước failover. Tương tự, persistence/backup phụ thuộc cấu hình Redis và khả năng tương thích dữ liệu module. Điều này có thể làm CF mất cập nhật và mất tính bao phủ.

Khi CF chỉ là **chỉ mục hỗ trợ có thể rebuild**, có thể chấp nhận mất trạng thái nếu có nguồn dữ liệu chính xác và quy trình fallback. Nếu CF bị coi là nguồn dữ liệu duy nhất, một sự cố replica hoặc tải module bị lỗi có thể khiến membership không khôi phục được vì filter **không lưu item gốc**.

### 13.5. Sao lưu, chuyển dữ liệu và những lệnh dành cho chunk

Một số bản RedisBloom cung cấp **CF.SCANDUMP** và **CF.LOADCHUNK** để xuất/nạp trạng thái filter dưới dạng các chunk nhị phân:

~~~text
CF.SCANDUMP key iterator
CF.LOADCHUNK key iterator data
~~~

Đây không phải cách liệt kê item gốc. SCANDUMP trả thông tin iterator và payload nhị phân để **khôi phục trạng thái cấu trúc**, không thể biến thành danh sách ID duy nhất. LOADCHUNK cần dữ liệu binary nguyên vẹn, đúng trình tự/iterator và phiên bản module tương thích.

Không copy/paste payload nhị phân SCANDUMP từ terminal dạng text rồi coi là bản backup an toàn. Khi cần chuyển filter giữa các môi trường, sử dụng công cụ/client hỗ trợ binary và kiểm tra phục hồi trên server tương thích; nếu nguồn dữ liệu gốc còn đầy đủ, rebuild từ nguồn chính xác thường dễ xác minh tính đúng đắn hơn.

### 13.6. Bảo mật và dữ liệu cá nhân

Filter lưu fingerprint, nhưng **không tự giải quyết mọi nghĩa vụ bảo mật/riêng tư**. Tên key có thể tiết lộ tenant, môi trường hoặc loại dữ liệu; log lệnh/tham số ở ứng dụng có thể lộ item thô. Dữ liệu nguồn, outbox, backup và các hệ liên quan vẫn phải được quản trị đúng vòng đời.

Không dùng CF như một danh sách chặn IP/người dùng mang hiệu lực cưỡng chế nếu false positive có thể chặn nhầm và thao tác xóa có thể làm lọt item cần chặn. Có thể dùng CF để **lọc ứng viên cần tra cứu chính xác**, sau đó ra quyết định tại nguồn xác thực.

## 14. So sánh Cuckoo filter với các lựa chọn khác

### 14.1. Bảng quyết định

| Nhu cầu | Chọn gì? | Lý do |
| --- | --- | --- |
| Kiểm tra thành viên chính xác, thêm/xóa thường xuyên | **Redis Set** | SISMEMBER, SADD, SREM dựa trên giá trị gốc |
| Có rất nhiều ID, cho phép false positive, không xóa riêng item | **Bloom filter** | Cấu trúc xác suất tiết kiệm bộ nhớ; không cần cơ chế xóa |
| Có rất nhiều ID, cho phép false positive, muốn xóa có kiểm soát | **Cuckoo filter** | CF.DEL hỗ trợ xóa fingerprint, nhưng cần đối phó va chạm |
| Đếm gần đúng số ID khác nhau | **HyperLogLog** | PFCOUNT trả cardinality xấp xỉ, không hỗ trợ membership |
| Đếm event hoặc tổng lượt xem | **INCR/INCRBY** | Đếm sự kiện, không phân biệt ID khác nhau |
| Lưu thứ hạng theo score | **Sorted Set** | ZADD/ZRANGE theo điểm, không phải probabilistic membership |
| Chống trùng thanh toán, phân quyền, quota cứng | **Database/Set chính xác + giao thức nghiệp vụ** | Cần kết quả xác định và idempotency rõ ràng |

### 14.2. Bloom filter và Cuckoo filter: chọn theo thao tác xóa

**Bloom filter truyền thống** thường không hỗ trợ xóa một phần tử trực tiếp vì nhiều item có thể cùng đặt các bit; xóa bit của một item có thể phá membership của item khác. **Cuckoo filter** có thể xóa một fingerprint, giúp phù hợp với tập thay đổi theo thời gian.

Tuy vậy, “có lệnh xóa” **không** có nghĩa “xóa chính xác tuyệt đối”. Khi số item nhỏ và cần xóa thường xuyên với chính sách nhất quán mạnh, Redis Set thường là phương án đơn giản, dễ vận hành và ít rủi ro hơn dù tốn thêm RAM.

### 14.3. Tình huống nên dùng Cuckoo filter

Một hệ thống có 10 triệu mã hàng (được lưu chính xác ở database), mỗi request cần hỏi “mã này có thể hiện diện không” trước khi gọi database:

- Nếu mã thường **không tồn tại**, CF có thể giảm lượng truy vấn DB nhờ phản hồi âm tính.
- Khi CF trả 1, ứng dụng **vẫn kiểm tra DB** để loại false positive.
- Khi mã được thêm/xóa, một consumer đồng bộ CF từ outbox, có metric theo dõi độ trễ.
- Nếu consumer tụt hậu hoặc xảy ra lỗi xóa, **tắt tối ưu âm tính** và kiểm tra DB trực tiếp cho đến khi rebuild/đối soát.

Nếu doanh nghiệp không chấp nhận tạm thời tăng truy vấn DB trong lúc filter mất đồng bộ, phải xây dựng biện pháp đảm bảo sẵn sàng/capacity bổ sung; không nên giấu rủi ro bằng cách trả false khi CF lỗi.

## 15. Checklist thiết kế, ngộ nhận và tự kiểm tra

### 15.1. Checklist trước production

| Câu hỏi | Điều phải xác nhận |
| --- | --- |
| Redis có hỗ trợ CF.* không? | Module/tính năng RedisBloom hoạt động trên tất cả node cần thiết |
| Item được chuẩn hóa ra sao? | Cùng một ID có cùng byte UTF-8 ở mọi producer/consumer |
| Filter dùng cho quyết định gì? | Chỉ prefilter hay đang chi phối quyền/tính phí? |
| Nguồn chính xác nằm đâu? | Có thể đối soát và rebuild không? |
| Dùng CF.ADD hay CF.ADDNX? | Có thể thêm lặp hay bỏ qua item mới vì false positive? |
| Có CF.DEL không? | Ai được xóa, làm sao tránh xóa item chưa thêm/double-delete? |
| Capacity đủ chưa? | Đã thử gần đầy và kiểm soát lỗi expansion chưa? |
| Bộ nhớ/latency thế nào? | Đã đo CF.INFO, MEMORY USAGE và p95/p99 chưa? |
| Có thể tin phản hồi âm tính không? | Có chứng nhận filter đồng bộ đủ và không xóa sai không? |
| TTL/eviction/failover thì sao? | Có fallback và rebuild khi key mất/thiếu dữ liệu không? |
| Timeout thao tác thêm/xóa thì sao? | Có biết khi nào được retry, khi nào phải rebuild không? |
| Ứng dụng Java có tương thích module command? | Đã test trên driver/server/Redis Cluster thật chưa? |
| Dữ liệu có nhạy cảm không? | ACL/TLS, tên key, log và retention phù hợp chưa? |

### 15.2. Những nhầm lẫn cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “CF.EXISTS trả 1 thì item chắc chắn tồn tại.” | False positive có thể khiến item không thật sự tồn tại vẫn trả 1. |
| “CF.EXISTS trả 0 luôn chính xác trong mọi lỗi.” | Xóa sai, mất key hoặc thiếu cập nhật có thể tạo âm tính giả cấp hệ thống. |
| “CF.ADD giống SADD, tự loại hết duplicate.” | CF.ADD có thể thêm một fingerprint cho mỗi lần gọi. |
| “CF.ADDNX tương đương unique constraint.” | False positive có thể chặn việc thêm item thực sự mới. |
| “CF.DEL tương đương SREM và luôn idempotent.” | Va chạm fingerprint và double-delete có thể gây xóa nhầm. |
| “CF.COUNT là số lần ID đã xuất hiện trong hệ thống.” | Nó là số đếm xấp xỉ theo fingerprint, không phải sổ cái. |
| “CF.MEXISTS trả số item mới.” | Nó trả kết quả membership 0/1 theo từng item. |
| “Cuckoo filter có thể liệt kê mọi member.” | Nó không lưu item gốc theo cách có thể liệt kê như Set. |
| “Capacity là giới hạn cố định duy nhất.” | Expansion và cấu hình ảnh hưởng khả năng chứa, hiệu năng và FPR. |
| “Filter có đủ RAM thì không thể lỗi thêm.” | Relocation/giới hạn cấu trúc vẫn có thể làm thao tác thất bại. |
| “Một key CF được Cluster tự chia fingerprint trên nhiều master.” | Một key thuộc một slot; phân vùng cần thiết kế. |
| “TTL áp dụng riêng cho từng item.” | EXPIRE thường áp dụng cho toàn bộ filter key. |
| “Sai số chỉ quan trọng khi đọc.” | Sai số membership còn ảnh hưởng ADDNX và DEL, tác động trạng thái tương lai. |

### 15.3. Câu hỏi tự kiểm tra

1. CF.EXISTS trả 1 khác SISMEMBER trả 1 như thế nào?
2. Vì sao CF.DEL là một điểm khác biệt lớn giữa Cuckoo filter và Bloom filter truyền thống?
3. Nếu chưa từng thêm user:999 nhưng CF.EXISTS user:999 trả 1, điều đó có thể giải thích thế nào?
4. Vì sao gọi CF.DEL user:999 trong câu 3 có nguy cơ làm mất membership của user khác?
5. CF.ADD và CF.ADDNX khác nhau thế nào khi item đã được thêm?
6. CF.ADDNX trả 0 có chứng minh tồn tại một bản ghi chính xác trong database không?
7. Có thể dùng CF.COUNT user:42 như bộ đếm chính xác số lần gửi một event không?
8. Khi CF.RESERVE báo key đã tồn tại, có nên xóa rồi reserve lại ngay trong production không?
9. Khi key CF hết hạn, CF.EXISTS trả 0 có ý nghĩa gì với dữ liệu đã lưu trước đó?
10. Vì sao retry CF.DEL sau timeout nguy hiểm hơn retry kiểm tra CF.EXISTS?
11. Khi filter gần đầy và CF.ADD lỗi, ứng dụng nên làm gì nếu nó đang dùng CF để bỏ qua DB khi âm tính?
12. CF.INSERTNX xử lý một danh sách item khác gì so với một lệnh CF.ADDNX?
13. Vì sao phải đo FPR thực tế trên một tập ID không từng thêm?
14. Nếu doanh nghiệp cần cấm chính xác một IP, nên ra quyết định dựa hoàn toàn vào CF không?
15. Hãy đề xuất quy trình rebuild CF từ nguồn chính xác mà không bỏ sót những thay đổi phát sinh trong khi rebuild.

**Gợi ý:** (1) CF có false positive, Set kiểm tra giá trị gốc; (2) CF hỗ trợ xóa fingerprint; (3) va chạm fingerprint; (4) xóa có thể tác động item thật; (5) ADD cho phép thêm lặp, ADDNX chỉ thêm nếu filter nhận định chưa có; (6) không; (7) không; (8) không, phải kiểm tra trạng thái và quyền sở hữu; (9) filter đã mất lịch sử, cần fallback/rebuild; (10) double-delete không bảo đảm idempotency; (11) chuyển fallback DB và giám sát; (12) xử lý nhiều item với phản hồi theo item; (13) tỷ lệ false positive phụ thuộc dữ liệu/mức đầy/cấu hình; (14) không; (15) snapshot + changelog/outbox + catch-up + đối soát + cutover.

**Kết luận:** Cuckoo filter là cấu trúc xác suất hữu ích khi muốn **kiểm tra membership với bộ nhớ tiết kiệm và có khả năng xóa**. Các lệnh **CF.ADD/CF.ADDNX**, **CF.EXISTS/CF.MEXISTS/CF.COUNT**, **CF.DEL** và **CF.INSERT/CF.INSERTNX** giải quyết những thao tác khác nhau, không thay thế tính chính xác của Redis Set hay database. Điểm khó nhất không phải viết lệnh CF.DEL mà là **duy trì tính đúng đắn khi fingerprint va chạm, thao tác lặp, timeout, TTL và nhiều worker cùng cập nhật**. Trong hệ thống Java, hãy dùng CF như một lớp tối ưu có thể kiểm chứng/rebuild, giữ nguồn dữ liệu có thẩm quyền và chuyển sang đường kiểm tra chính xác bất cứ khi nào filter không còn đáng tin.
