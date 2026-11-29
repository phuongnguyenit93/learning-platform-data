# Đếm gần đúng số phần tử khác nhau với HyperLogLog

## 1. Bài toán: đếm người dùng duy nhất mà không lưu toàn bộ danh sách

Redis không chỉ cung cấp String, Hash, Set, Sorted Set và Streams để lưu những giá trị có thể truy xuất trực tiếp, mà còn có **HyperLogLog (HLL)** để giải một bài toán thống kê: **ước lượng số phần tử khác nhau (distinct count, cardinality)** đã xuất hiện trong một luồng dữ liệu. Đây là lựa chọn hữu ích cho số người dùng truy cập một ngày, số thiết bị hoạt động, số truy vấn khác nhau, số sản phẩm được xem hoặc số IP duy nhất trong một khoảng thời gian.

Giả sử một ứng dụng Java thu được các sự kiện:

~~~text
09:00  user-42   mở trang
09:01  user-17   mở trang
09:03  user-42   mở trang lần nữa
09:10  user-58   mở trang
09:12  user-17   mở trang lần nữa
~~~

Ta muốn đếm **số người dùng duy nhất**, không phải số lượt mở trang. Ở ví dụ này:

- **Số sự kiện:** 5.
- **Số user ID khác nhau (chính xác):** 3.
- **Ước lượng bằng HyperLogLog:** một con số gần 3, không nhất thiết bằng 3 trong mọi dữ liệu/thử nghiệm.

Với hàng triệu người dùng mỗi ngày, lưu từng user ID trong một Redis Set có thể tiêu thụ lượng bộ nhớ đáng kể. HLL đánh đổi khả năng truy xuất từng phần tử và độ chính xác tuyệt đối để có **dung lượng nhỏ, gần như cố định**.

~~~mermaid
flowchart LR
    A["Luồng sự kiện truy cập"] --> B["Trích xuất ID ổn định"]
    B --> C["PFADD uv:2026-11-29 user-id"]
    C --> D["HyperLogLog: bản tóm tắt thống kê"]
    D --> E["PFCOUNT: ước lượng số ID khác nhau"]
~~~

**HLL không lưu một danh sách ID có thể lấy ra.** Nó giữ trạng thái thống kê để ước lượng cardinality. Khi yêu cầu cần biết user nào đã truy cập, có xóa được một user cụ thể hay không, hoặc cần kết quả chính xác tuyệt đối, phải chọn giải pháp khác.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **số lượt sự kiện** với **số phần tử khác nhau**, và phân biệt kết quả **chính xác** với **ước lượng**.
2. Giải thích trực giác thuật toán HyperLogLog, sai số thống kê và mức sử dụng bộ nhớ của Redis HLL.
3. Dùng **PFADD**, **PFCOUNT**, **PFMERGE** đúng với giá trị trả về và ràng buộc của từng lệnh.
4. Thiết kế key theo ngày/tuần/nhóm nghiệp vụ, tính hợp nhiều tập và quản lý TTL.
5. So sánh HLL với **Set**, **counter** và **bitmap** trước khi quyết định đưa vào hệ thống.
6. Thực hành Redis CLI và gọi HLL từ **Java Lettuce**, nhận diện các lỗi dữ liệu, bảo mật và vận hành.

## 2. Cardinality là gì và vì sao COUNT thông thường chưa đủ?

**Cardinality** của một tập là số giá trị **khác nhau** trong tập ấy. Nếu luồng sự kiện chứa:

~~~text
A, B, A, C, B, D, A
~~~

thì có 7 sự kiện nhưng chỉ có 4 giá trị duy nhất: A, B, C, D.

Ví dụ trong một hệ thống:

| Câu hỏi | Đơn vị cần đếm | Cách hiểu |
| --- | --- | --- |
| Trang được mở bao nhiêu lượt? | Số event/page view | Một user xem 10 lần được đếm 10 |
| Có khoảng bao nhiêu người dùng khác nhau? | Distinct user ID | Một user xem 10 lần về nguyên tắc chỉ đóng góp một phần tử |
| Có bao nhiêu phiên đăng nhập? | Distinct session ID | Một user có thể có nhiều session |
| Có khoảng bao nhiêu địa chỉ IP xuất hiện? | Distinct IP | NAT/VPN làm IP không tương đương người dùng |
| Có bao nhiêu đơn hàng đã tạo chính xác? | Distinct order ID | Thường cần dữ liệu và đối soát chính xác, HLL có thể không phù hợp |

Kết quả distinct phụ thuộc **định nghĩa phần tử**. Cùng luồng request nhưng đếm theo user ID, session ID, IP hoặc thiết bị sẽ cho các cardinality khác nhau. HLL không biết ý nghĩa của chuỗi mà ứng dụng đưa vào; Redis chỉ xử lý các byte đại diện cho phần tử.

### 2.1. Ba cách tiếp cận thường gặp

**Cộng bộ đếm:** mỗi event gọi INCR. Rất nhanh và ít bộ nhớ, nhưng đếm **số event**, không khử trùng lặp theo user.

**Lưu Set:** mỗi event gọi SADD với ID, rồi SCARD. Kết quả là **chính xác**, và còn có thể dùng SISMEMBER, SMEMBERS, SREM; đổi lại Redis phải lưu dữ liệu nhận diện từng member.

**Dùng HyperLogLog:** mỗi event gọi PFADD với ID, rồi PFCOUNT. Kết quả **gần đúng**, không thể dùng HLL để lấy lại danh sách ID hay kiểm tra một ID đã có chắc chắn chưa. Dung lượng sketch có giới hạn nhỏ ngay cả khi số phần tử tăng rất lớn.

| Tiêu chí | INCR (counter) | SADD + SCARD (Set) | PFADD + PFCOUNT (HyperLogLog) |
| --- | --- | --- | --- |
| Đếm event | **Có** | Không phải mục đích trực tiếp | Không |
| Đếm số giá trị duy nhất | Không | **Chính xác** | **Ước lượng** |
| Tăng bộ nhớ theo số ID duy nhất | Không đáng kể cho một counter | Có, theo số member | Gần như cố định khi ở dạng dense |
| Biết ID X có mặt không | Không | **SISMEMBER** | **Không thể** |
| Liệt kê tất cả ID | Không | Có thể, với chi phí bộ nhớ/đọc | Không |
| Xóa riêng ID | Không | Có **SREM** | Không |
| Gộp distinct nhiều nhóm | Không đơn giản | SUNION/SCARD với dữ liệu chi tiết | PFCOUNT nhiều key hoặc PFMERGE để ước lượng hợp |
| Phù hợp số liệu cần chính xác tuyệt đối | Chỉ khi đếm đúng loại sự kiện | Có | **Không** |

Nếu yêu cầu số liệu thống kê dashboard chấp nhận sai số nhỏ, HLL thường có ưu thế. Nếu báo cáo tài chính, tính phí, giới hạn quyền truy cập hoặc thực hiện nghiệp vụ đòi hỏi kết quả chính xác tuyệt đối, HLL không thay thế nguồn dữ liệu có thể kiểm chứng.

## 3. Trực giác thuật toán HyperLogLog

### 3.1. Không cần nhớ mọi phần tử

HLL không lưu toàn bộ ID đã gặp. Thay vào đó, nó:

1. Đưa mỗi phần tử qua một **hàm băm** để nhận các bit có phân bố gần ngẫu nhiên.
2. Dùng một phần kết quả băm để chọn **register** (ô thống kê).
3. Dùng mẫu bit còn lại, đặc biệt là số lượng bit 0 liên tiếp trước bit 1 đầu tiên, làm dấu hiệu cho thấy tập có thể đã có bao nhiêu phần tử khác nhau.
4. Cập nhật thống kê trong register, thông thường theo phép **lấy giá trị lớn nhất** giữa trạng thái cũ và quan sát mới.
5. Kết hợp các register và cơ chế hiệu chỉnh để ước lượng cardinality.

Trực giác: nếu các bit phân bố ngẫu nhiên, gặp một mẫu có nhiều bit 0 ở đầu sẽ hiếm hơn gặp mẫu có ít bit 0. Khi quan sát càng nhiều **giá trị khác nhau**, khả năng gặp những mẫu hiếm càng tăng. HLL dùng nhiều register để giảm độ biến động của ước lượng.

~~~text
ID A -> hash -> chọn register 105 -> quan sát độ dài chuỗi bit 0
ID B -> hash -> chọn register 881 -> cập nhật thống kê
ID A -> cùng hash -> cùng quan sát -> thường không làm thay đổi register
...
Nhiều register -> ước lượng số ID khác nhau
~~~

Đây là mô hình ý tưởng chứ không phải mô tả từng bit trong mã nguồn Redis. Điều cần nhớ là **HLL nén thông tin thống kê**, không lưu danh sách ID.

### 3.2. Số register, bộ nhớ và sai số điển hình của Redis

Redis HyperLogLog sử dụng **16.384 register**. Ở biểu diễn dense, mỗi register về cơ bản chiếm **6 bit**, nên phần register là:

~~~text
16.384 register × 6 bit = 98.304 bit
98.304 bit ÷ 8 = 12.288 byte = 12 KiB
~~~

Đối với Redis HLL, độ lệch chuẩn tương đối thường được nêu khoảng **0,81%**. Con số này là **sai số thống kê điển hình (standard error)**, không phải một cam kết rằng mọi PFCOUNT đều nằm trong ±0,81% số thực.

| Đại lượng | Cách hiểu đúng |
| --- | --- |
| **16.384 register** | Kích thước cấu trúc thống kê lõi |
| **Khoảng 12 KiB dense** | Phần dữ liệu register khi ở dạng dense; còn có metadata và overhead của Redis |
| **Sparse encoding** | Redis có thể dùng biểu diễn thưa nhỏ hơn khi cardinality/trạng thái còn ít, rồi chuyển sang dense khi cần |
| **Sai số chuẩn ~0,81%** | Đặc tính thống kê của phép ước lượng, không phải giới hạn tuyệt đối cho mọi lần đo |
| **PFCOUNT** | Ước lượng cardinality; trả Integer cho ứng dụng, không chứa danh sách giá trị |

Ví dụ với một tập có **1.000.000 ID thật sự khác nhau**, 0,81% tương ứng khoảng **8.100** về mặt quy mô sai số chuẩn. Điều này **không** có nghĩa Redis chắc chắn trả trong khoảng 991.900–1.008.100: độ lệch là ngẫu nhiên theo dữ liệu băm và kỹ thuật ước lượng. Các cardinality nhỏ có cơ chế hiệu chỉnh riêng; không lấy ví dụ 3 user trùng kết quả đúng 3 để kết luận HLL luôn chính xác.

**Lưu ý về bộ nhớ:** “12 KiB” không phải footprint chính xác của mọi key Redis HLL. Còn phần header, Redis object, key name, allocator và encoding sparse/dense. Nên dùng **MEMORY USAGE** để đo trên phiên bản Redis thật.

### 3.3. Phần tử xuất hiện lặp lại thì sao?

Một ID được đưa vào PFADD nhiều lần tạo ra cùng kết quả băm, nên **không làm tăng cardinality thực**. Trạng thái HLL thường cũng không thay đổi sau lần đầu quan sát đủ để cập nhật register.

Tuy nhiên, do HLL lưu trạng thái thống kê hữu hạn, **hai ID khác nhau có thể không làm thay đổi register**, và **một lần register thay đổi chưa chắc làm giá trị PFCOUNT nhảy thêm đúng 1**. Vì vậy:

- Không dùng kết quả PFADD để kết luận chính xác “người này vừa xuất hiện lần đầu”.
- Không dùng hiệu giữa hai kết quả PFCOUNT gần nhau làm bộ đếm chính xác số ID mới.
- Có thể cập nhật bằng luồng sự kiện lặp và chấp nhận rằng cardinality ước lượng không tăng theo từng event.

## 4. Ba lệnh chính: PFADD, PFCOUNT và PFMERGE

### 4.1. PFADD: thêm phần tử quan sát được

Cú pháp:

~~~text
PFADD key element [element ...]
~~~

Ví dụ:

~~~bash
redis-cli -p 6379 PFADD lab:hll:uv user-42 user-17 user-42
redis-cli -p 6379 PFADD lab:hll:uv user-58
redis-cli -p 6379 PFCOUNT lab:hll:uv
~~~

**PFADD** đưa một hoặc nhiều phần tử vào **bản tóm tắt HLL**. Trong một Redis key, việc thêm lại user-42 không tạo một member thứ hai như một danh sách. **PFCOUNT** sau chuỗi thao tác trên thường cho ước lượng gần 3.

Giá trị trả về của PFADD là **Integer**:

| Kết quả | Có nghĩa gì? | Không có nghĩa gì? |
| --- | --- | --- |
| **1** | Trạng thái HLL đã được cập nhật, hoặc key HLL mới được tạo | Không chứng minh số distinct tăng đúng 1 |
| **0** | Không có thay đổi trạng thái register cần ghi | Không chứng minh phần tử chắc chắn từng xuất hiện trước đó |

PFADD có thể thêm nhiều phần tử trong một lệnh, nhưng **kết quả vẫn chỉ 0 hoặc 1**, không trả số phần tử mới như SADD. Nếu 100 ID mới cùng được gửi, phản hồi **không** phải 100.

Một lệnh PFADD chỉ bổ sung thông tin thống kê. HLL không giữ ID gốc ở dạng có thể lấy lại bằng một lệnh tương đương SMEMBERS.

### 4.2. PFCOUNT: đọc cardinality ước lượng

Cú pháp:

~~~text
PFCOUNT key [key ...]
~~~

Trường hợp một HLL:

~~~bash
redis-cli -p 6379 PFCOUNT lab:hll:uv
~~~

Redis trả **Integer** là ước lượng số phần tử khác nhau. Nếu key HLL chưa tồn tại, PFCOUNT thường trả **0**, không có nghĩa key đã được tạo. Nếu key đang chứa dữ liệu không phải biểu diễn HLL hợp lệ, Redis có thể trả lỗi thay vì số ước lượng.

Trường hợp nhiều HLL:

~~~bash
redis-cli -p 6379 PFCOUNT lab:hll:day1 lab:hll:day2
~~~

Lệnh trả ước lượng của **hợp (union)** các phần tử đã quan sát ở hai HLL, **không** đơn thuần cộng hai giá trị PFCOUNT riêng lẻ. Một ID có mặt ở cả ngày 1 và ngày 2 nên chỉ đóng góp một phần tử về mặt toán học.

Ví dụ:

~~~text
Ngày 1: {A, B, C} -> distinct = 3
Ngày 2: {B, C, D} -> distinct = 3
Hợp:    {A, B, C, D} -> distinct = 4
~~~

Vì là xấp xỉ, số Redis trả về có thể không trùng chính xác 4 với mọi tập/thử nghiệm. Nhưng **ngữ nghĩa** của PFCOUNT nhiều key là ước lượng kích thước của hợp, **không** phải phép cộng 3 + 3 = 6.

### 4.3. PFMERGE: ghi bản tóm tắt của hợp vào một key

Cú pháp:

~~~text
PFMERGE destkey sourcekey [sourcekey ...]
~~~

Ví dụ:

~~~bash
redis-cli -p 6379 PFMERGE lab:hll:union lab:hll:day1 lab:hll:day2
redis-cli -p 6379 PFCOUNT lab:hll:union
~~~

**PFMERGE** hợp nhất các trạng thái HLL, ghi kết quả vào **destkey** và trả trạng thái thành công (thường là **OK**). Nó **không** trả cardinality; muốn biết cardinality của key đích, gọi **PFCOUNT**.

Chọn destination riêng, rõ vòng đời. Khi cần báo cáo chính xác theo tập nguồn hiện tại, không tùy tiện tái sử dụng một destination đã chứa lịch sử của các nguồn trước đó: một phép merge có thể bao gồm trạng thái đã có của destination, dẫn tới giá trị không còn đại diện cho đúng cửa sổ thời gian mong muốn. Có thể dùng **PFCOUNT nhiều key** nếu chỉ cần số hợp mà không cần giữ bản tóm tắt tổng hợp.

### 4.4. So sánh nhanh ba lệnh

| Lệnh | Ghi dữ liệu? | Trả về | Khi nào dùng |
| --- | --- | --- | --- |
| **PFADD** | Có, vào HLL key | Integer **0/1** theo thay đổi trạng thái | Xử lý sự kiện, ghi nhận ID quan sát được |
| **PFCOUNT một key** | Đọc ước lượng, có thể cập nhật cache nội bộ | Integer ước lượng | Dashboard distinct của một nhóm/thời gian |
| **PFCOUNT nhiều key** | Tính ước lượng hợp | Integer ước lượng hợp | Distinct cho nhiều ngày/nhóm mà không cần lưu key tổng |
| **PFMERGE** | Có, ghi HLL đích | Trạng thái **OK** | Tạo HLL hợp để sử dụng lại |

**Ghi nhớ:** PFADD 1/0 là **trạng thái cấu trúc**, PFCOUNT là **ước lượng số lượng**, PFMERGE là **thao tác gộp**. Không lấy phản hồi của lệnh này để suy ra kiểu kết quả của lệnh khác.

## 5. Một ví dụ xuyên suốt: người dùng duy nhất theo ngày

### 5.1. Chọn đúng định danh đầu vào

Giả sử muốn đo **daily active users (DAU)**, định nghĩa là số tài khoản đã có ít nhất một hoạt động hợp lệ trong ngày. Mỗi sự kiện phải được quy về cùng một **user ID ổn định**:

~~~text
Trang chủ  -> user-42
Trang tìm kiếm -> user-42
Trang sản phẩm -> user-42
Trang chủ  -> user-17

PFADD hll:dau:2026-11-29 user-42 user-42 user-42 user-17
~~~

Ước lượng cardinality cần gần 2, không gần 4. Nếu lại gửi **request ID** duy nhất của mỗi lần truy cập, HLL sẽ ước lượng **số request**, không phải số người dùng. Tương tự, dùng email không chuẩn hóa hay ID từ hai hệ thống nhận dạng khác nhau có thể khiến cùng một người bị tính thành nhiều phần tử.

Một quy ước input đáng tin cậy cần có:

- **Định nghĩa đối tượng:** user ID, device ID hay session ID? Có loại bot, tài khoản nội bộ hoặc user ẩn danh không?
- **Chuẩn hóa:** cùng một thực thể phải luôn tạo ra cùng một chuỗi byte; tránh chỗ viết hoa, chỗ viết thường hoặc Unicode mã hóa khác nhau.
- **Thời gian:** ngày được tính theo UTC, múi giờ thị trường hay múi giờ của người dùng? Mọi producer phải áp dụng cùng một quy tắc.
- **Trễ sự kiện:** sự kiện được đưa vào ngày của **event time** hay ngày nhận (**processing time**)? Những sự kiện đến sau khi đóng ngày xử lý ra sao?
- **Bảo mật:** tránh đưa thông tin định danh nhạy cảm thô vào log, tên key và telemetry; cân nhắc dùng ID kỹ thuật đã được xử lý phù hợp yêu cầu dữ liệu cá nhân.

HLL chỉ giải quyết khâu **ước lượng distinct sau khi đã xác định danh tính của phần tử**, không tự sửa sai chất lượng hoặc định nghĩa của dữ liệu nguồn.

### 5.2. Đặt một HLL cho mỗi ngày

Ví dụ các key:

~~~text
metrics:dau:2026-11-28
metrics:dau:2026-11-29
metrics:dau:2026-11-30
~~~

Mỗi ngày là một tập quan sát độc lập. Thử hai ngày với các giá trị cố tình trùng:

~~~bash
redis-cli -p 6379 PFADD lab:hll:dau:day1 user-42 user-17 user-58
redis-cli -p 6379 PFADD lab:hll:dau:day2 user-17 user-58 user-99
redis-cli -p 6379 PFCOUNT lab:hll:dau:day1
redis-cli -p 6379 PFCOUNT lab:hll:dau:day2
redis-cli -p 6379 PFCOUNT lab:hll:dau:day1 lab:hll:dau:day2
~~~

Về mặt tập hợp, mỗi ngày có 3 user khác nhau, còn **hợp hai ngày** có 4 user. PFCOUNT nhiều key cho ước lượng của hợp. Không được tính “unique users hai ngày” bằng cách cộng hai giá trị unique của từng ngày vì user-17 và user-58 xuất hiện ở cả hai ngày.

### 5.3. Tuần, tháng và cửa sổ nhiều ngày

Để ước lượng **weekly active users (WAU)** hoặc **monthly active users (MAU)**:

1. Có HLL theo từng ngày với quy tắc ID và timezone nhất quán.
2. Chọn chính xác các ngày thuộc cửa sổ cần báo cáo.
3. Gọi **PFCOUNT day1 day2 ... dayN** để lấy ước lượng hợp, hoặc PFMERGE vào key kết quả riêng nếu cần dùng lại.
4. Không cộng các PFCOUNT từng ngày; sự chồng lặp ID khiến tổng bị đếm trùng.

~~~text
Daily HLL 1 ─┐
Daily HLL 2 ─┼─> Ước lượng union (PFCOUNT nhiều key)
Daily HLL 3 ─┘                     |
                                   v
                              WAU xấp xỉ
~~~

Với cửa sổ **trượt 7 ngày** (rolling 7 days), mỗi lần báo cáo cần lấy đúng 7 bucket đang thuộc cửa sổ; tổng hợp tuần theo lịch có thể gồm những ngày khác. Nếu cần kết quả theo **24 giờ gần nhất tính chính xác đến phút**, bucket một ngày quá thô: có thể thiết kế bucket theo giờ hoặc khoảng nhỏ hơn rồi gộp những bucket liên quan, chấp nhận chi phí key và sai lệch biên cửa sổ.

### 5.4. Phân nhóm theo tenant, sản phẩm hoặc khu vực

Có thể mở rộng schema key:

~~~text
metrics:uv:tenant:alpha:2026-11-29
metrics:uv:tenant:beta:2026-11-29
metrics:uv:region:vn:2026-11-29
metrics:uv:region:sg:2026-11-29
~~~

Hãy làm rõ câu hỏi:

- **Unique users của tenant alpha:** PFCOUNT một key tenant alpha.
- **Unique users trên cả alpha và beta:** PFCOUNT cả hai key; cùng user ở hai tenant được đếm một lần nếu dùng cùng hệ ID.
- **Tổng số quan hệ user–tenant duy nhất:** nếu một user ở hai tenant cần đóng góp 2, phải đưa **cặp định danh** như alpha:user-42 và beta:user-42 làm phần tử, hoặc tính những metric riêng theo đúng định nghĩa.

Không có lựa chọn nào “đúng mặc định” khi dữ liệu được phân nhóm; HLL đếm **chuỗi phần tử bạn đã cung cấp**, và cách định danh quyết định metric có ý nghĩa gì.

## 6. Dùng hợp nhiều HLL và tránh tính nhầm giao nhau

### 6.1. Phép hợp có ý nghĩa gì?

Cho tập ngày A và B:

~~~text
A = {user-1, user-2, user-3, user-4}
B = {user-3, user-4, user-5}

|A|       = 4
|B|       = 3
|A ∪ B|   = 5
|A ∩ B|   = 2
~~~

PFCOUNT A B ước lượng **|A ∪ B|**. Nó không cung cấp danh sách các member của A ∪ B, cũng không cho biết trực tiếp **user-3 và user-4** là hai member giao nhau.

PFMERGE có thể giữ tóm tắt của A ∪ B để tái sử dụng:

~~~bash
redis-cli -p 6379 PFMERGE lab:hll:union:days lab:hll:dau:day1 lab:hll:dau:day2
redis-cli -p 6379 PFCOUNT lab:hll:union:days
~~~

Phản hồi PFMERGE là OK, còn PFCOUNT trả cardinality ước lượng. Các key nguồn vẫn là những HLL của ngày tương ứng; không dùng một key union đã chứa nhiều cửa sổ cũ làm nguồn dữ liệu của báo cáo mới một cách vô thức.

### 6.2. Có thể ước lượng giao hai tập không?

Về mặt tập hợp:

~~~text
|A ∩ B| = |A| + |B| - |A ∪ B|
~~~

Có thể **ước lượng gián tiếp** vế phải bằng các PFCOUNT. Nhưng khi phần giao rất nhỏ so với hai tập lớn, phép trừ giữa ba số **đều có sai số thống kê** có thể làm sai số tương đối của phần giao rất lớn, thậm chí cho kết quả âm. Không được coi đó là một phép tính giao chính xác.

Ví dụ:

~~~text
Distinct ngày A ≈ 100.000
Distinct ngày B ≈ 100.000
Distinct hợp   ≈ 199.500
Suy ra giao     ≈ 500
~~~

Sai số ở cấp hàng trăm/hàng nghìn của các đại lượng lớn có thể áp đảo con số giao 500. Nếu cần đối chiếu retention giữa hai ngày hoặc xác định danh sách user quay lại, lựa chọn có thể là Redis Set, database phân tích hoặc cấu trúc chuyên biệt phục vụ truy vấn giao tập.

### 6.3. Không thể xóa một ID khỏi HLL

HLL không giữ danh sách để thực hiện:

~~~text
PFREMOVE hll user-42  # Không có lệnh Redis HyperLogLog tương đương.
~~~

Giả sử một sự kiện bị xác định là bot và cần loại trừ khỏi metric. Bạn **không thể** chỉ gửi thao tác trừ hoặc xóa member khỏi HLL đã ghi. Muốn khôi phục kết quả chính xác theo bộ lọc mới, cần xây dựng lại HLL từ **nguồn sự kiện gốc** đã được lọc, hoặc tái thiết kế bucket/nguồn dữ liệu cho phép làm lại.

Điều này ảnh hưởng đặc biệt đến số liệu chịu yêu cầu điều chỉnh hoặc xóa dữ liệu cá nhân. Không coi “HLL không liệt kê được ID” là bằng chứng rằng mọi yêu cầu quyền riêng tư, xóa hoặc quản trị dữ liệu đã tự động được giải quyết; cần xem xét dữ liệu sự kiện gốc, ID được băm, bản sao lưu, thời gian giữ dữ liệu và nghĩa vụ của hệ thống.

## 7. Bộ nhớ, hiệu năng và chi phí cập nhật

### 7.1. 12 KiB có nghĩa gì ở quy mô hệ thống?

Một HLL dense có phần register khoảng 12 KiB. Ví dụ **giả định** có 365 bucket ngày của một metric, phần register dense ước chừng:

~~~text
365 × 12.288 byte ≈ 4,49 triệu byte (khoảng 4,28 MiB)
~~~

Đây chỉ là phép nhân phần register, **chưa tính** tên key, object metadata, allocator, persistence và replica. Nếu có 1.000 tenant, mỗi tenant có bucket theo ngày, số **key** tăng theo tích tenant × ngày, dù kích thước **mỗi HLL** không tăng theo số user. Vì vậy HLL có thể tiết kiệm rất lớn so với Set, nhưng không miễn phí khi phân nhóm quá chi tiết.

Redis có thể bắt đầu bằng **sparse encoding** ít tốn bộ nhớ hơn và chuyển sang **dense encoding** khi trạng thái phức tạp. Phần **12 KiB** là một mốc hữu ích cho biểu diễn dense, không phải lượng RAM chính xác sẽ nhìn thấy qua INFO memory.

### 7.2. Độ phức tạp và tần suất đọc

**PFADD** cập nhật các register dựa trên mỗi phần tử; với N phần tử trong một lệnh, chi phí tăng theo lượng phần tử được gửi. **PFCOUNT một key** có thể tận dụng giá trị ước lượng được cache trong cấu trúc khi phù hợp; PFCOUNT nhiều key cần hợp nhất các bản tóm tắt để ước lượng union. Dù HLL có kích thước nhỏ, truy vấn hợp **rất nhiều key** với tần suất cao vẫn tạo chi phí CPU và mạng đáng kể.

Khi dùng cho dashboard:

- Gom những ID quan sát được thành batch PFADD vừa phải thay vì một request Redis cho mỗi sự kiện nếu throughput và latency cho phép.
- Cache kết quả PFCOUNT ở tầng báo cáo trong khoảng hợp lý khi không cần cập nhật từng mili giây.
- Dùng PFCOUNT nhiều key cho truy vấn ad hoc; cân nhắc PFMERGE vào key tổng khi cùng một union được dùng nhiều lần.
- Không để số bucket quá lớn hoặc truy vấn hàng nghìn bucket trên mỗi lần tải trang nếu có thể tiền tính báo cáo định kỳ.
- Giám sát **latency p95/p99**, **INFO commandstats**, **SLOWLOG**, tổng số HLL key và mức RAM của mỗi nhóm bucket.

**Không nhầm “bộ nhớ sketch nhỏ” với “toàn bộ workload rẻ”.** Số event/giây, số key, số lần merge và đường truyền Redis–Java vẫn ảnh hưởng tới tài nguyên thực tế.

### 7.3. Đo trên Redis thật

~~~bash
redis-cli -p 6379 TYPE lab:hll:uv
redis-cli -p 6379 MEMORY USAGE lab:hll:uv
redis-cli -p 6379 INFO memory
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 SLOWLOG GET 10
~~~

**TYPE** của một Redis HyperLogLog thông thường trả **string**, vì Redis lưu sketch trong một biểu diễn nhị phân tương thích kiểu Redis String. Điều này **không** có nghĩa nó là một chuỗi văn bản để ứng dụng GET rồi tự chỉnh sửa. **GET** có thể trả payload nhị phân không thích hợp cho người đọc; không ghi đè bằng SET hoặc APPEND nếu muốn giữ cấu trúc HLL hợp lệ.

**MEMORY USAGE** giúp ước lượng bộ nhớ thực tế của một key. Nếu lệnh trả null vì key không tồn tại, không thể suy ra mọi HLL của hệ thống đều có cùng footprint. SLOWLOG phản ánh thời gian xử lý lệnh ở Redis theo ngưỡng, không bao gồm toàn bộ thời gian chờ mạng hay connection pool ở Java.

## 8. TTL, bucket và tính ổn định của báo cáo

### 8.1. Một HLL theo ngày cần tồn tại bao lâu?

HLL không có TTL riêng cho từng phần tử. Thời hạn hết hạn **EXPIRE/TTL** áp dụng cho **cả Redis key**:

~~~bash
redis-cli -p 6379 PFADD lab:hll:ttl user-42 user-17
redis-cli -p 6379 EXPIRE lab:hll:ttl 604800
redis-cli -p 6379 TTL lab:hll:ttl
~~~

Ở đây 604.800 giây tương ứng 7 ngày. Nếu HLL bị hết hạn, PFCOUNT key trả 0 do key không còn, chứ không có nghĩa **thực tế trong ngày không có người dùng**. Kết quả 0 của một bucket đã mất dữ liệu rất khác với cardinality thật sự bằng 0.

Trong hệ thống báo cáo, phải thiết kế:

1. **Retention dài hơn khoảng cửa sổ báo cáo:** nếu cần tính WAU trượt 7 ngày, các bucket cần tồn tại trong mọi thời điểm truy vấn thuộc cửa sổ, cộng thời gian cho event đến muộn và vận hành.
2. **Xác định ngày theo event time hay processing time:** mọi service cần nhất quán.
3. **Xử lý late arrivals:** nếu bucket ngày cũ đã hết hạn, thêm event muộn có thể tạo lại HLL chỉ với một phần dữ liệu và làm số liệu sai mà không có lỗi Redis.
4. **Không tự động đặt lại TTL trên mọi event** nếu chính sách muốn bucket tự hết hạn ở một mốc cố định; việc gia hạn liên tục có thể kéo dài thời gian lưu ngoài dự kiến.
5. **Dữ liệu nguồn và khả năng rebuild:** nếu metric quan trọng, giữ đủ dữ liệu gốc trong kho phù hợp để tính lại khi cần.

### 8.2. Tránh khoảng trống giữa PFADD và EXPIRE

Một lệnh PFADD tạo HLL mới và một lệnh EXPIRE sau đó **không nguyên tử với nhau**. Nếu worker crash ở giữa, key có thể không được gắn TTL. Khi mọi lần ghi đều phải giữ chính sách hạn dùng, có thể dùng một Lua script ngắn để kiểm tra lần tạo đầu, PFADD và EXPIRE trong **cùng một lượt xử lý**:

~~~lua
-- KEYS[1]: HLL bucket
-- ARGV[1]: ID quan sát được
-- ARGV[2]: retention tính bằng giây, là số nguyên dương
local ttl = tonumber(ARGV[2])
if not ttl or ttl < 1 or ttl ~= math.floor(ttl) then
    return redis.error_reply('ERR invalid retention')
end

local newKey = (redis.call('EXISTS', KEYS[1]) == 0)
local changed = redis.call('PFADD', KEYS[1], ARGV[1])
if newKey then
    redis.call('EXPIRE', KEYS[1], ttl)
end
return changed
~~~

Script trên phù hợp với **một writer path đã thống nhất**: khi HLL vừa được tạo, nó gắn TTL ngay; khi key đã có, nó giữ TTL cũ. Script trả về trạng thái thay đổi theo PFADD, **không** trả distinct count. Cần kiểm soát schema key, giá trị retention, quyền chạy script, cấu hình lỗi và thời gian chạy. Nếu một đường ghi khác tạo sẵn bucket mà quên TTL, nhánh newKey sẽ không tự sửa bucket đó; phải có quy trình kiểm tra và sửa các key thiếu TTL.

**Điểm cần lưu ý:** một TTL tính từ *lần tạo bucket* không giống TTL tính từ *thời điểm kết thúc ngày*. Nếu mục tiêu giữ dữ liệu đến một mốc cố định, nên tính expiry timestamp từ chính sách bucket và dùng lệnh hết hạn tuyệt đối phù hợp. Nếu dữ liệu tới trễ, cần quyết định thời điểm đóng bucket, thời hạn trễ tối đa và cách backfill.

### 8.3. PFADD có làm mất TTL cũ không?

Một PFADD trên HLL còn tồn tại thường cập nhật cấu trúc tại chính key đó mà **không tự xóa TTL** như SET thay thế một String key. Tuy nhiên, PFADD khi key chưa tồn tại có thể **tạo key mới không có TTL** nếu ứng dụng không đặt hạn dùng. Vì vậy, chính sách expiration phải được lập rõ ngay từ lúc khởi tạo bucket.

### 8.4. Không dùng HLL làm nguồn sự thật duy nhất cho số liệu cần điều chỉnh

Một HLL ngày có thể chính xác về **ngữ nghĩa tập cần đo** nhưng vẫn sai số xấp xỉ; còn vấn đề bot, event trễ, user ID hợp nhất hoặc xóa dữ liệu có thể khiến số liệu cuối kỳ cần được tính lại. Do không thể xóa một phần tử cụ thể, HLL phù hợp vai trò **bản tóm tắt có thể tái tạo** khi có nguồn sự kiện gốc.

Nếu retention của nguồn gốc ngắn hơn retention HLL, khả năng tính lại có thể mất. Đây là quyết định về **data governance**, không chỉ là tối ưu Redis.

## 9. Java Lettuce: ghi nhận user ID và đọc distinct count

Ứng dụng Java nên dùng Redis client hỗ trợ lệnh HyperLogLog thay vì tự xử lý định dạng nhị phân của key. Ví dụ dưới đây dùng **Lettuce** cùng một Redis instance dành cho lab, không có TLS/password; khi triển khai thật cần cấu hình xác thực, mã hóa đường truyền, pool/connection, timeout và dependency phiên bản phù hợp.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

public final class DistinctUserCounter {
    private DistinctUserCounter() {}

    private static String keyForDay(Instant eventTime) {
        LocalDate day = LocalDate.ofInstant(eventTime, ZoneOffset.UTC);
        return "lab:java:hll:dau:" + day;
    }

    private static void recordUser(
            RedisCommands<String, String> redis,
            Instant eventTime,
            String userId) {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId must not be blank");
        }
        String key = keyForDay(eventTime);

        // PFADD trả 0/1 theo thay đổi trạng thái HLL,
        // KHÔNG phải thông báo userId có duy nhất hay không.
        Long changed = redis.pfadd(key, userId);
        System.out.println("HLL state changed: " + changed);
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            Instant day1 = Instant.parse("2026-11-28T08:00:00Z");
            Instant day2 = Instant.parse("2026-11-29T08:00:00Z");

            String k1 = keyForDay(day1);
            String k2 = keyForDay(day2);
            redis.del(k1, k2);  // Chỉ dùng trong lab để có kết quả khởi đầu.

            recordUser(redis, day1, "user-42");
            recordUser(redis, day1, "user-17");
            recordUser(redis, day1, "user-42");
            recordUser(redis, day2, "user-17");
            recordUser(redis, day2, "user-58");

            Long day1Distinct = redis.pfcount(k1);
            Long day2Distinct = redis.pfcount(k2);
            Long twoDayDistinct = redis.pfcount(k1, k2);

            System.out.println("Day 1 unique estimate: " + day1Distinct);
            System.out.println("Day 2 unique estimate: " + day2Distinct);
            System.out.println("Union estimate: " + twoDayDistinct);

            String unionKey = "lab:java:hll:union";
            redis.del(unionKey);
            String mergeStatus = redis.pfmerge(unionKey, k1, k2);
            System.out.println("Merge status: " + mergeStatus);
            System.out.println("Merged estimate: " + redis.pfcount(unionKey));

            redis.del(k1, k2, unionKey);  // Chỉ dọn key của bài lab.
        } finally {
            client.shutdown();
        }
    }
}
~~~

Trong ví dụ này:

- **recordUser** dùng event time quy về **UTC**, không dùng giờ máy Java một cách ngầm định. Một ứng dụng nhiều service phải thống nhất lựa chọn timezone.
- **pfadd** trả **Long 0/1**; không dùng giá trị đó để tạo một sự kiện “đã nhận user mới”.
- **pfcount một hoặc nhiều key** trả **Long** là cardinality ước lượng, không phải độ dài danh sách.
- **pfmerge** trả trạng thái thao tác, rồi cần gọi **pfcount** trên key hợp nhất nếu muốn ước lượng.
- **del** trong đoạn demo chỉ phục vụ thực hành; không được xóa bucket production mỗi lần ứng dụng khởi động.

Nếu một bản Lettuce cũ có cách khai báo overload/kiểu trả về khác, cần dùng API/JavaDoc đúng phiên bản dependency. **Redis Cluster** cần RedisClusterClient thay vì RedisClient standalone, đồng thời phải xét vấn đề multi-key cùng hash slot ở phần sau.

### 9.1. Những vấn đề của Java trong production

**Tránh một PFADD cho từng request nếu không cần:** Ở tốc độ cao, có thể gom nhiều ID trong một batch PFADD theo cùng key ngày/tenant. Việc gom batch giảm round trip nhưng làm tăng độ trễ ghi nhận và có thể cần cơ chế retry/đệm.

**Ổn định mã hóa byte:** Hai Java service không được một nơi dùng user ID có leading zero, nơi khác bỏ zero; một nơi lưu "User-42", nơi khác "user-42" nếu chúng thật sự đại diện cùng người. HLL thấy chúng là hai phần tử khác nhau.

**Tách nguồn dữ liệu khỏi metric:** Nếu HLL chỉ dùng cho dashboard, có thể gửi sự kiện thông qua pipeline/Stream để một consumer cập nhật thống kê. Điều đó giúp giảm coupling đường request nhưng cần cân nhắc delay, duplicate, failure và khả năng replay.

**Không để timeout biến thành sai số do sự cố:** HLL chịu trùng lặp đầu vào khá tốt về mặt cardinality, nên retry cùng PFADD với cùng ID và cùng key thường có thể an toàn hơn lệnh INCR. Nhưng nếu lần thử lại chọn **key ngày khác** vì sử dụng thời gian hiện tại thay vì event time, cùng event có thể bị ghi vào **hai bucket khác nhau**, làm sai phân tích thời gian.

### 9.2. Mẫu dữ liệu Java cần phân biệt

~~~text
eventId:   "request-abc-123"   -> định danh một sự kiện
userId:    "user-42"           -> định danh người dùng cần đếm
eventTime: "2026-11-29T08:00:00Z"

HLL key = "metrics:dau:2026-11-29"
HLL element = "user-42"
~~~

Không dùng **eventId** làm element khi muốn đếm **users**. Nếu một user ID có thể đổi (sáp nhập tài khoản, chuyển tenant, xóa tài khoản), hãy xác định chính sách phân tích lịch sử trước khi chốt metric.

## 10. Thực hành CLI: so sánh HyperLogLog với Set

Các lệnh dưới đây dùng một Redis instance lab tại **127.0.0.1:6379**. Chỉ dùng key có tiền tố **lab:hll:**; không chạy trên dữ liệu thật nếu chưa có quyền. Để tái lập kết quả, dọn key lab trước khi bắt đầu.

### Bước 1 — Khởi tạo HLL và Set đối chứng

~~~bash
redis-cli -p 6379 DEL lab:hll:sample lab:hll:exact
redis-cli -p 6379 PFADD lab:hll:sample user-1 user-2 user-3
redis-cli -p 6379 SADD lab:hll:exact user-1 user-2 user-3
redis-cli -p 6379 PFCOUNT lab:hll:sample
redis-cli -p 6379 SCARD lab:hll:exact
~~~

Ở bộ dữ liệu nhỏ, hai kết quả thường cùng là 3. **SCARD là số đúng**, còn **PFCOUNT vẫn là phép ước lượng**, dù tình cờ bằng nhau. Không thể lấy kết quả đúng ở một mẫu nhỏ để chứng minh HLL không có sai số.

### Bước 2 — Đưa phần tử lặp lại

~~~bash
redis-cli -p 6379 PFADD lab:hll:sample user-2 user-2 user-3
redis-cli -p 6379 SADD lab:hll:exact user-2 user-2 user-3
redis-cli -p 6379 PFCOUNT lab:hll:sample
redis-cli -p 6379 SCARD lab:hll:exact
~~~

Kỳ vọng Set vẫn có 3 member. HLL duy trì một ước lượng gần 3. Phản hồi PFADD 0/1 cho biết cấu trúc thống kê có đổi không; phản hồi SADD chính là số member **mới** được thêm vào Set. Đây là khác biệt quan trọng của hai loại lệnh.

### Bước 3 — So sánh khả năng kiểm tra thành viên

~~~bash
redis-cli -p 6379 SISMEMBER lab:hll:exact user-2
redis-cli -p 6379 SISMEMBER lab:hll:exact user-99
redis-cli -p 6379 SMEMBERS lab:hll:exact
~~~

Set trả lời chính xác user-2 có mặt và user-99 không có, đồng thời cho phép liệt kê member. HyperLogLog không có lệnh tương đương SISMEMBER/SMEMBERS để biết ID nào đã được quan sát.

### Bước 4 — Hai ngày có người trùng nhau

~~~bash
redis-cli -p 6379 DEL lab:hll:d1 lab:hll:d2 lab:hll:merged
redis-cli -p 6379 PFADD lab:hll:d1 user-1 user-2 user-3
redis-cli -p 6379 PFADD lab:hll:d2 user-2 user-3 user-4
redis-cli -p 6379 PFCOUNT lab:hll:d1
redis-cli -p 6379 PFCOUNT lab:hll:d2
redis-cli -p 6379 PFCOUNT lab:hll:d1 lab:hll:d2
~~~

Về lý thuyết tập hợp, số distinct từng ngày là 3 và số distinct hai ngày là 4. Redis cho số **ước lượng** tương ứng. Nếu cộng PFCOUNT từng ngày, ta dễ nhầm thành 6 và đếm trùng user-2, user-3.

### Bước 5 — Tạo bản tóm tắt union

~~~bash
redis-cli -p 6379 PFMERGE lab:hll:merged lab:hll:d1 lab:hll:d2
redis-cli -p 6379 PFCOUNT lab:hll:merged
redis-cli -p 6379 TYPE lab:hll:merged
redis-cli -p 6379 MEMORY USAGE lab:hll:merged
~~~

PFMERGE trả OK; PFCOUNT merged là ước lượng hợp. TYPE thường cho **string** do cách Redis lưu HLL. MEMORY USAGE đo bộ nhớ thật của HLL tại thời điểm đó, có thể thấp hơn footprint của biểu diễn dense khi tập còn nhỏ.

### Bước 6 — Xem tác dụng của TTL

~~~bash
redis-cli -p 6379 EXPIRE lab:hll:d1 120
redis-cli -p 6379 TTL lab:hll:d1
redis-cli -p 6379 PFADD lab:hll:d1 user-5
redis-cli -p 6379 TTL lab:hll:d1
~~~

HLL key còn sống có thể được PFADD tiếp mà TTL key vẫn đang đếm xuống. **Nếu chờ hơn 120 giây**, key d1 có thể hết hạn; PFCOUNT d1 sẽ về 0, không phải bằng chứng ngày đó không từng có user.

### Bước 7 — Kiểm tra thao tác không phù hợp và dọn lab

Không dùng SET, APPEND hoặc ghi một JSON String lên key HLL để “cập nhật số liệu”: nó làm mất trạng thái sketch hợp lệ. Không dùng PFADD lên key đang chứa Set hoặc Hash và mong Redis tự chuyển kiểu dữ liệu sang HLL.

~~~bash
redis-cli -p 6379 DEL lab:hll:sample lab:hll:exact
redis-cli -p 6379 DEL lab:hll:d1 lab:hll:d2 lab:hll:merged
redis-cli -p 6379 DEL lab:hll:uv lab:hll:ttl lab:hll:dau:day1 lab:hll:dau:day2
redis-cli -p 6379 DEL lab:hll:union:days
~~~

DEL trả **số key thực sự bị xóa**; thực hành nên dọn dữ liệu đúng phạm vi thay vì gọi FLUSHDB/FLUSHALL.

## 11. Bảng lỗi và cách xử lý khi dùng HyperLogLog

| Tình huống | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| **PFADD trả 0** | Không đổi trạng thái thống kê | Không suy ra ID có/không có mặt; chỉ là kết quả hợp lệ |
| **PFADD trả 1** | Trạng thái HLL thay đổi hoặc được tạo | Không suy ra distinct count tăng chính xác 1 |
| **PFCOUNT trả 0** | Ước lượng bằng 0, hoặc key không tồn tại | Kiểm tra key có bị hết hạn/xóa và pipeline có ghi dữ liệu đúng không |
| **PFCOUNT lệch SCARD** | Sai số xấp xỉ có thể là bình thường | Đánh giá phân bố sai số theo tập thử, định nghĩa phần tử và mức chấp nhận |
| **WRONGTYPE** | Key là kiểu Redis không chấp nhận cho HLL | Chọn namespace key riêng, tránh sử dụng cùng key cho Set/Hash/ZSet |
| **Invalid HyperLogLog string** | Payload HLL bị ghi đè/hỏng hoặc không hợp lệ | Kiểm tra các đường SET/APPEND, khôi phục từ nguồn sự kiện |
| **NOAUTH / NOPERM** | Thiếu xác thực hoặc quyền trên lệnh/key | Kiểm tra ACL, tài khoản và cấu hình client |
| **OOM** | Redis không đủ bộ nhớ theo chính sách ghi hiện hành | Kiểm tra maxmemory, số lượng bucket, memory, eviction |
| **READONLY** | Client gửi ghi vào replica chỉ đọc | Khám phá lại primary/master |
| **MOVED / ASK** | Redis Cluster yêu cầu chuyển hướng | Dùng cluster-aware client, kiểm tra topology |
| **CROSSSLOT** | PFCOUNT/PFMERGE dùng nhiều key không cùng slot trong Cluster | Thiết kế hash tag hoặc dùng phương án tổng hợp phù hợp |
| **Timeout / mất kết nối** | Không biết chắc request được xử lý hay chưa | Retry cùng event ID và cùng bucket có giới hạn; quan sát kết quả thống kê và backlog |

Không dùng Redis HLL như một Set có đầy đủ lệnh. Redis biểu diễn HLL trên nền String nhưng các lệnh HLL cần **payload có định dạng hợp lệ**; TYPE string **không** tự chứng minh bất kỳ String nào cũng là HLL.

### 11.1. Đo sai số thay vì chỉ kiểm tra một ví dụ nhỏ

Một bộ kiểm thử có thể tạo ID xác định (không cần dữ liệu nhạy cảm), ghi đồng thời vào **Set** và **HLL** riêng rồi so:

~~~text
exact = SCARD(setKey)
estimate = PFCOUNT(hllKey)
absolute_error = abs(estimate - exact)
relative_error = absolute_error / exact   (chỉ khi exact > 0)
~~~

Đánh giá nhiều cỡ tập, nhiều cách phân bố và nhiều tập ID đại diện cho workload thật, đồng thời đo RAM/thông lượng. **Một phép thử có relative_error thấp** không phải bảo đảm hệ thống luôn duy trì sai số dưới một ngưỡng cứng.

Sai số của HLL là sai số thống kê do thuật toán ước lượng. Lỗi định danh (một user bị tách thành hai ID), sự kiện mất trên đường pipeline, bucket sai múi giờ hoặc dữ liệu bị evict là **sai lệch do hệ thống**; chúng có thể lớn hơn nhiều và không được giải quyết bằng việc nhắc tới con số 0,81%.

## 12. Redis Cluster, replication và độ tin cậy của metric

### 12.1. Một HLL key luôn thuộc một hash slot

Trong Redis Cluster, mỗi HLL là **một Redis key**, vì vậy toàn bộ trạng thái HLL của key đó được đặt trên **một hash slot**. Redis không chia các register của một HLL trên nhiều master.

~~~text
metrics:dau:2026-11-28  -> một slot
metrics:dau:2026-11-29  -> có thể là slot khác
metrics:dau:2026-11-30  -> có thể là slot khác
~~~

**PFADD** một key là thao tác một key, phù hợp định tuyến slot. Nhưng **PFCOUNT nhiều key** và **PFMERGE** là các thao tác đụng tới nhiều Redis key. Trong Redis Cluster, các key của một thao tác multi-key thường **phải thuộc cùng hash slot**; nếu không, server có thể trả **CROSSSLOT**.

Ví dụ thiết kế có hash tag:

~~~text
metrics:dau:{tenant-42}:2026-11-28
metrics:dau:{tenant-42}:2026-11-29
metrics:dau:{tenant-42}:2026-11-30
~~~

Ba key có cùng tag **tenant-42** nên cùng slot; các phép PFCOUNT/PFMERGE trên đúng những key đó có thể đáp ứng điều kiện slot. Đây là một quyết định **co-location theo tenant**, không phải điều kiện luôn tốt cho hiệu năng.

### 12.2. Đánh đổi giữa gộp trực tiếp và phân phối tải

| Cách đặt key | Lợi ích | Giới hạn |
| --- | --- | --- |
| **Một tag chung cho mọi ngày của một tenant** | PFCOUNT/PFMERGE trên nhiều ngày thuận tiện vì cùng slot | Mọi bucket của tenant đó vào một shard; tenant lớn có thể làm nóng slot |
| **Mỗi ngày có tên key được băm độc lập** | Có thể phân tải sự kiện giữa các master | PFCOUNT/PFMERGE xuyên các slot không chạy như một lệnh multi-key trên server |
| **Bucket theo tenant và nhóm nhỏ hơn** | Có cơ hội phân phối thêm tải | Để lấy distinct cho cả tenant phải có cách tổng hợp các sketch/bucket phù hợp |
| **Một HLL global duy nhất** | Đơn giản để đo distinct toàn kỳ | Một key/slot có thể nóng, không lưu được từng cửa sổ riêng |

Khi cần gộp những HLL ở các slot khác nhau, **không được cộng PFCOUNT** vì sẽ đếm trùng. Phải có một chiến lược được thiết kế rõ ràng: đưa sự kiện về một pipeline thống kê để tạo bucket có thể gộp, tái tổng hợp từ nguồn sự kiện, hoặc sử dụng công cụ xử lý sketch hợp lệ ở tầng khác với quy tắc mã hóa/tương thích được kiểm soát. Không tự nối byte của hai payload HLL rồi coi đó là union.

Nếu thư viện client triển khai một phép multi-key bằng cách tự tách request và gộp kết quả, cần xác nhận **ngữ nghĩa** của nó: tổng các PFCOUNT đơn lẻ không tương đương PFCOUNT union của Redis. Nên kiểm thử cross-slot và failover trước khi đưa dashboard vào production.

### 12.3. Failover và dữ liệu ghi chưa được sao chép

Redis replication thông thường là **bất đồng bộ**. Sau khi PFADD trả lời client, trạng thái register mới có thể chưa đến replica. Nếu primary gặp lỗi và replica được chọn làm primary mới, một số cập nhật HLL gần thời điểm sự cố có thể mất.

Với HLL, có thể **replay những event có ID ổn định và được đặt vào đúng bucket** để tái xây dựng/giảm thiếu dữ liệu, nếu hệ thống lưu đủ sự kiện nguồn. Tuy nhiên, retry khi chưa biết request có chạy không phải có giới hạn và cần biết chính sách event time, retention và deduplication. Nếu sự kiện đến sau khi bucket hết hạn, ghi lại có thể tạo một HLL không đầy đủ.

HLL không tự cung cấp snapshot của toàn bộ event và không thay thế RDB/AOF, replication hoặc backup. Nếu Redis chỉ giữ thống kê có thể rebuild, hãy xác định thời gian tối đa chấp nhận dashboard bị thiếu/trễ. Nếu metric là nguồn quyết định kinh doanh quan trọng, cân nhắc lưu dữ liệu gốc trong hệ thống phân tích bền vững.

## 13. Chọn HyperLogLog hay giải pháp khác?

### 13.1. Bảng quyết định

| Nhu cầu | Nên cân nhắc | Vì sao |
| --- | --- | --- |
| Ước lượng DAU/WAU trên lượng event rất lớn | **HyperLogLog** | Bộ nhớ nhỏ, chấp nhận sai số thống kê |
| Tổng số view hoặc click | **INCR/INCRBY** | Đếm sự kiện, không cần distinct |
| Biết chính xác bao nhiêu user duy nhất | **Set** hoặc kho dữ liệu exact distinct | Không chấp nhận sai số của HLL |
| Kiểm tra user X đã xuất hiện chưa | **Set / database** | HLL không hỗ trợ truy vấn membership |
| Lấy danh sách user cần gửi thông báo | **Set / database** | HLL không lưu lại danh sách phần tử |
| Xóa hoặc sửa một ID cụ thể | **Set / dữ liệu gốc có thể xử lý xóa** | HLL không hỗ trợ thao tác xóa member |
| Đếm distinct trên tập ID nguyên có miền nhỏ và biết trước | **Bitmap** có thể phù hợp | Phù hợp ID số có giới hạn, hỗ trợ bit và truy vấn thao tác tương ứng; bộ nhớ phụ thuộc phạm vi ID |
| Cần xếp hạng người dùng theo score | **Sorted Set** | HLL không lưu score hoặc thứ hạng |
| Cần thống kê nhiều thuộc tính và phân tích lịch sử linh hoạt | **Kho dữ liệu phân tích** | Truy vấn khác nhau, điều chỉnh định nghĩa và truy vết dễ hơn |
| Cần thống kê nhanh nhưng có thể tính lại khi lỗi | **Event source + HLL như lớp phục vụ** | Phân tách nguồn dữ liệu và bản tóm tắt |

**Bitmap** cũng là cấu trúc hiệu quả trong một số bài toán distinct với ID có thể quy về vị trí bit nhỏ và ổn định; nhưng nếu ID phân tán trên một miền số rất lớn, bitmap có thể tốn bộ nhớ theo **vị trí bit lớn nhất**, không theo số user đang hoạt động. HLL không cần biết trước một miền ID nguyên được giới hạn.

### 13.2. Khi nào HLL là lựa chọn sai?

Không chọn HLL làm dữ liệu chính khi:

- Chênh lệch vài phần tử có thể quyết định **thu tiền, thanh toán, quota cứng hoặc phân quyền**.
- Cần **trả lại chính xác tập người dùng** hay kiểm tra một người cụ thể.
- Cần **xóa một phần tử** hoặc tính lại chỉ từ sketch sau khi quy tắc lọc thay đổi.
- Cần **giao chính xác** của các tập rất lớn nhưng phần giao nhỏ.
- Số phần tử ít, Set exact đơn giản, bộ nhớ đủ và dữ liệu còn được dùng cho nhiều câu hỏi khác.
- Chất lượng ID đầu vào thấp, dữ liệu mất sự kiện hoặc bucket bị hết hạn quá sớm; dùng HLL chỉ che giấu vấn đề chứ không sửa nó.

### 13.3. Thiết kế metric theo cả độ chính xác và khả năng khôi phục

Một kiến trúc thường gặp:

~~~mermaid
flowchart TB
    A["Ứng dụng / sự kiện"] --> B["Nguồn sự kiện hoặc kho dữ liệu bền vững"]
    B --> C["Consumer chuẩn hóa ID và event time"]
    C --> D["PFADD vào HLL theo bucket"]
    D --> E["PFCOUNT / PFMERGE hoặc phép union"]
    E --> F["Dashboard distinct gần đúng"]
    B --> G["Đối soát exact / rebuild theo yêu cầu"]
~~~

Hình trên là **một phương án**, không phải điều kiện bắt buộc. Với cache/analytics ít quan trọng, ứng dụng có thể ghi trực tiếp PFADD vào Redis. Nhưng khi cần kiểm tra/điều chỉnh số liệu, một nguồn sự kiện đã chuẩn hóa giúp rebuild và đối soát hiệu quả hơn.

## 14. Checklist triển khai và câu hỏi tự kiểm tra

### 14.1. Checklist kỹ thuật

Trước khi đưa HLL lên production, cần tự trả lời:

1. **Metric đo cái gì?** User ID, session ID, IP, request ID hay cặp tenant–user? Các service có cùng định nghĩa không?
2. **Sai số có được chấp nhận?** Sai số chuẩn khoảng 0,81% có phù hợp quyết định nghiệp vụ, và có ngân sách sai số hệ thống riêng không?
3. **Chuẩn hóa ID như thế nào?** Trùng ID, đổi tên tài khoản, đồng bộ danh tính, encoding Unicode và quyền riêng tư đã được xem xét?
4. **Bucket thời gian nào?** UTC hay múi giờ riêng, event time hay processing time, có xử lý late arrivals không?
5. **Retention bao lâu?** Có đủ cho WAU/MAU, báo cáo trễ, backup và quy trình rebuild không?
6. **Có cần union nhiều key không?** Trong Cluster, các key đó cùng slot hay đã có cơ chế tổng hợp khác?
7. **Một HLL key có bị nóng không?** Theo dõi PFADD throughput, latency, kết nối và chi phí merge.
8. **Có thể khôi phục khi mất dữ liệu không?** Nguồn sự kiện có giữ đủ dữ liệu và quy tắc xây dựng lại không?
9. **Quyền truy cập có đúng không?** ACL/TLS, không log dữ liệu nhạy cảm hoặc sửa payload HLL bằng lệnh String thông thường.
10. **Có kiểm thử độ chính xác không?** Đối chiếu SCARD trên các tập thử và xác nhận định nghĩa của metric.

### 14.2. Các nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “PFADD trả 1 nghĩa là có đúng một user mới.” | 1 chỉ thể hiện thay đổi trạng thái sketch/key, không phải đếm distinct mới chính xác. |
| “PFADD trả 0 nghĩa là user đã tồn tại.” | Hai ID khác nhau có thể cùng không thay đổi trạng thái HLL; không xác định membership được. |
| “PFCOUNT luôn đúng trong khoảng ±0,81%.” | 0,81% là sai số chuẩn điển hình, không phải bảo đảm giới hạn sai số tuyệt đối. |
| “PFCOUNT day1 + PFCOUNT day2 là WAU.” | User xuất hiện nhiều ngày bị đếm trùng; phải ước lượng union. |
| “PFMERGE trả số distinct.” | PFMERGE ghi sketch hợp và trả trạng thái; PFCOUNT mới trả ước lượng. |
| “Có thể dùng SREM tương tự để xóa user khỏi HLL.” | HLL không hỗ trợ xóa từng member hoặc liệt kê ID. |
| “HLL là String nên có thể SET/APPEND tùy ý.” | Payload HLL là dữ liệu nhị phân có định dạng; ghi String thường làm hỏng khả năng xử lý bằng PF*. |
| “Một bucket lớn tự chia sang nhiều master.” | Một Redis key thuộc một slot; phân tải cần thiết kế phân vùng. |
| “Các HLL khác slot vẫn union được bằng một PFCOUNT trong Cluster.” | Multi-key cần tuân theo ràng buộc slot của Cluster. |
| “HLL giải quyết mọi lỗi do mất event hoặc sai user ID.” | HLL chỉ ước lượng từ đầu vào đã nhận; sai dữ liệu nguồn vẫn làm sai metric. |
| “TTL hết hạn và PFCOUNT trả 0 nghĩa là ngày đó có 0 user.” | Key có thể đã mất; thiếu dữ liệu không đồng nghĩa không có hoạt động. |

### 14.3. Tự kiểm tra

1. Một user mở trang 50 lần. Với HLL đếm distinct user ID, về mặt cardinality user đó đóng góp bao nhiêu phần tử?
2. Vì sao dùng INCR thay PFADD để tính DAU có thể bị đếm trùng?
3. PFADD trả 1 có chứng minh một ID chưa từng xuất hiện trước đó hay không?
4. PFCOUNT của một key HLL trả lại kiểu dữ liệu gì? Có thể liệt kê các ID đã ghi không?
5. Một ngày có A, B, C; ngày khác có B, C, D. Tại sao không cộng hai distinct count để lấy distinct hai ngày?
6. Sai số chuẩn khoảng 0,81% có đồng nghĩa mọi ước lượng sai không quá 0,81%?
7. Muốn xác định user đã quay lại ở cả hai ngày với độ chính xác cao, chỉ dùng hai HLL rồi lấy hiệu có đủ không?
8. Khi bucket bị EXPIRE, PFCOUNT trả 0 cho thấy điều gì, và làm sao phân biệt với một ngày không có activity?
9. Trong Redis Cluster, hai HLL nằm ở hai slot có thể dùng một lệnh PFMERGE trực tiếp không?
10. Vì sao phải dùng đúng event time khi retry PFADD sau timeout?
11. 16.384 register và 6 bit/register cho mốc bộ nhớ dense nào, chưa kể overhead?
12. Khi nào nên dùng Set thay vì HLL?

**Gợi ý:** (1) một; (2) INCR đếm event; (3) không; (4) Integer ước lượng, không liệt kê được; (5) có phần tử trùng, cần union; (6) không; (7) không, sai số của phép trừ có thể lớn; (8) key đã mất nên cần kiểm tra tồn tại và retention; (9) không nếu khác slot theo quy tắc multi-key; (10) để retry cùng event vào đúng bucket; (11) 12.288 byte = 12 KiB phần register; (12) khi cần exact count, membership, liệt kê hoặc xóa member.

**Kết luận:** Redis HyperLogLog là công cụ hữu ích để **đếm gần đúng số giá trị khác nhau** trong một luồng lớn với chi phí bộ nhớ thấp. PFADD cập nhật trạng thái sketch; PFCOUNT trả ước lượng cardinality hoặc union; PFMERGE tạo bản tóm tắt hợp. Giá trị của HLL đến từ việc chấp nhận sai số thống kê để tiết kiệm bộ nhớ, **không** phải khả năng thay thế mọi chức năng của Set. Trong hệ thống Java có TTL, replication và Redis Cluster, hãy thiết kế chặt định nghĩa ID, cửa sổ thời gian, ranh giới slot, chính sách khôi phục và cách xử lý sai số trước khi dùng HLL cho dashboard hay báo cáo.
