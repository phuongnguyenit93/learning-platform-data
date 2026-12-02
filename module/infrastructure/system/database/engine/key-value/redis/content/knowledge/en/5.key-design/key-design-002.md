# Thiết kế khóa theo thực thể, quan hệ và mẫu truy cập

Redis lưu dữ liệu theo **khóa (key)**, nhưng cách thiết kế khóa ảnh hưởng trực tiếp đến những lệnh ứng dụng phải gọi, số lần truy cập qua mạng, bộ nhớ sử dụng, khả năng mở rộng và tính nhất quán. Khi làm việc với Redis, không nên bắt đầu bằng câu hỏi “có những bảng nào để chuyển sang key?” mà nên hỏi **ứng dụng đọc và ghi dữ liệu theo cách nào**.

Ví dụ, một nền tảng học trực tuyến cần đọc thông tin khóa học theo ID, kiểm tra học viên đã đăng ký hay chưa, lấy danh sách khóa học của một học viên, hiển thị bảng xếp hạng và cache thông tin khóa học. Mỗi yêu cầu có thể phù hợp với một khóa và một cấu trúc dữ liệu khác nhau. Redis hỗ trợ String, Hash, List, Set, Sorted Set và Streams; TTL giúp quản lý vòng đời dữ liệu. Thiết kế đúng cũng cần tính đến persistence, thao tác đồng thời, replication, Redis Cluster và cách Java client truy cập.

Bài học thuộc chương **Thiết kế khóa** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Chúng ta sẽ thiết kế một mô hình Redis nhỏ nhưng có thể mở rộng, trong đó **thực thể**, **quan hệ giữa thực thể** và **mẫu truy cập** là ba yếu tố quyết định.

## 1. Bắt đầu từ mẫu truy cập, không phải tên bảng

Giả sử hệ thống có các thực thể `Course` (khóa học), `Student` (học viên), `Enrollment` (đăng ký học) và `Lesson` (bài học). Trước khi tạo khóa Redis, hãy liệt kê các truy vấn và cập nhật thật sự cần phục vụ.

| Mã | Nhu cầu của ứng dụng | Thao tác cần tối ưu | Cấu trúc Redis gợi ý |
| --- | --- | --- | --- |
| Q1 | Xem thông tin khóa học theo ID | Đọc vài thuộc tính hoặc toàn bộ dữ liệu của một thực thể | Hash hoặc String chứa dữ liệu serialize |
| Q2 | Kiểm tra học viên 7 đã đăng ký khóa 42 chưa | Kiểm tra thành viên, không cần quét danh sách | Set của những học viên thuộc khóa học |
| Q3 | Liệt kê các khóa học của học viên 7 | Truy vấn quan hệ theo chiều ngược lại | Set hoặc Sorted Set của những khóa học thuộc học viên |
| Q4 | Lấy 10 học viên có điểm cao nhất của khóa 42 | Truy vấn có thứ tự theo điểm | Sorted Set |
| Q5 | Tăng số lượt xem bài học 100 | Ghi đồng thời từ nhiều Java instance | String dạng số với `INCR` |
| Q6 | Trả lại trang thông tin khóa học thường được đọc | Cache có thể hết hạn và nạp lại | String với TTL |
| Q7 | Lấy những khóa học đã xuất bản thuộc chủ đề Redis | Lọc theo thuộc tính không phải khóa chính | Set chỉ mục phụ hoặc truy vấn tại database nguồn |

Với từng truy vấn, cần bổ sung bốn thông tin: **tần suất đọc/ghi**, **số lượng phần tử dự kiến**, **mức dữ liệu cũ được phép** và **độ trễ mục tiêu**. Ví dụ, “kiểm tra đăng ký” được gọi ở mỗi lần mở bài học có thể đòi hỏi một thao tác tra cứu thành viên nhanh. Nhưng “liệt kê tất cả đăng ký trong năm” có thể là tác vụ báo cáo phù hợp hơn với cơ sở dữ liệu quan hệ.

```mermaid
flowchart TD
    A[Yêu cầu nghiệp vụ] --> B[Mẫu đọc và ghi]
    B --> C{Đọc theo khóa hay điều kiện?}
    C -->|Theo ID| D[Hash / String]
    C -->|Quan hệ thành viên| E[Set]
    C -->|Có xếp thứ tự / điểm| F[Sorted Set]
    C -->|Lọc tùy ý, JOIN phức tạp| G[Database nguồn hoặc chỉ mục chuyên biệt]
    D --> H[Thiết kế key, TTL, cập nhật và giám sát]
    E --> H
    F --> H
    G --> H
```

Mô hình này hướng dẫn lựa chọn ban đầu; một nghiệp vụ có thể dùng nhiều cấu trúc song song. Redis không tự tạo khóa ngoại, chỉ mục quan hệ hay bảo đảm tất cả khóa đại diện cho cùng một thực thể luôn đồng bộ.

## 2. Xây quy ước tên khóa nhất quán

Redis không có cây thư mục dữ liệu. Dấu hai chấm `:` trong tên khóa chỉ là **quy ước do ứng dụng đặt ra**, giúp phân biệt loại dữ liệu, môi trường và chủ sở hữu. Ví dụ:

```text
edu:v1:tenant:acme:course:42:meta
│   │  │      │    │      │  └─ mục đích: metadata
│   │  │      │    │      └──── ID thực thể
│   │  │      │    └─────────── loại thực thể
│   │  │      └──────────────── tenant
│   │  └─────────────────────── phạm vi tenant
│   └────────────────────────── phiên bản quy ước key
└────────────────────────────── tên hệ thống
```

Các khóa mẫu dùng xuyên suốt bài:

| Tên khóa | Vai trò | Kiểu Redis |
| --- | --- | --- |
| `edu:v1:tenant:acme:course:42:meta` | Thuộc tính khóa học 42 | Hash |
| `edu:v1:tenant:acme:course:42:members` | Những học viên thuộc khóa 42 | Set |
| `edu:v1:tenant:acme:student:7:courses` | Những khóa học của học viên 7 | Set |
| `edu:v1:tenant:acme:course:42:leaderboard` | Bảng xếp hạng của khóa 42 | Sorted Set |
| `edu:v1:tenant:acme:lesson:100:views` | Bộ đếm lượt xem bài 100 | String |
| `edu:v1:tenant:acme:cache:course:42` | Bản cache trả về cho API | String có TTL |
| `edu:v1:tenant:acme:index:courses:published` | ID các khóa học đã xuất bản | Set |

Một quy ước tốt thường có các tính chất sau:

1. **Ổn định:** đổi tên hiển thị khóa học không làm đổi key nếu ID vẫn là 42. Dùng ID bất biến khi có thể.
2. **Có phạm vi:** tách môi trường, ứng dụng hoặc tenant để tránh hai module viết nhầm vào cùng khóa.
3. **Có mục đích:** hậu tố `:meta`, `:members`, `:views` làm rõ cấu trúc và cách sử dụng.
4. **Có phiên bản khi cần di trú:** `v1` giúp phân biệt hai cách mã hóa khác nhau trong giai đoạn chuyển đổi; nó không phải yêu cầu bắt buộc cho mọi hệ thống.
5. **Không tiết lộ dữ liệu nhạy cảm:** tránh nhúng email, số điện thoại, token phiên, mật khẩu hoặc thông tin cá nhân trực tiếp vào tên khóa. Tên khóa có thể xuất hiện trong log và công cụ giám sát.
6. **Có giới hạn độ dài:** tên khóa quá dài tiêu tốn RAM và băng thông. Giá trị do người dùng nhập cần được chuẩn hóa, kiểm soát độ dài hoặc chuyển sang ID/hash ổn định trước khi ghép vào key.

Đừng giả định chỉ vì một khóa có `tenant:acme` mà Redis tự chặn tenant khác đọc nó. Phân tách tenant và cấp quyền truy cập là trách nhiệm của kiến trúc ứng dụng, ACL, kết nối và quy trình vận hành.

## 3. Biểu diễn thực thể bằng Hash hay String?

Với Q1, thông tin khóa học có thể được lưu thành một Hash:

```redis
HSET edu:v1:tenant:acme:course:42:meta title "Redis Foundations" level "beginner" status "published" owner_id "9"
HGET edu:v1:tenant:acme:course:42:meta title
HMGET edu:v1:tenant:acme:course:42:meta title status
HGETALL edu:v1:tenant:acme:course:42:meta
```

Hash cho phép cập nhật một field mà không phải ghi lại toàn bộ dữ liệu:

```redis
HSET edu:v1:tenant:acme:course:42:meta title "Redis in Practice"
HGET edu:v1:tenant:acme:course:42:meta title
```

Nếu ứng dụng chỉ đọc và ghi toàn bộ một DTO đã serialize, String chứa JSON có thể đơn giản hơn:

```redis
SET edu:v1:tenant:acme:cache:course:42 "{\"id\":42,\"title\":\"Redis in Practice\",\"status\":\"published\"}" EX 300
GET edu:v1:tenant:acme:cache:course:42
```

| Tiêu chí | Hash | String chứa JSON |
| --- | --- | --- |
| Truy cập một thuộc tính | `HGET` trực tiếp | Thông thường phải lấy chuỗi rồi giải mã JSON ở client |
| Cập nhật một thuộc tính | `HSET` | Thường phải đọc, sửa JSON rồi ghi lại; có thể tạo race |
| Lấy toàn bộ đối tượng | `HGETALL` hoặc chọn field bằng `HMGET` | `GET` một giá trị rồi deserialize |
| Quản lý schema | Ứng dụng quy định tên và ý nghĩa field | Ứng dụng quy định schema JSON |
| Bộ nhớ/hiệu năng | Phụ thuộc số field, kích thước và cách Redis mã hóa Hash | Phụ thuộc kích thước payload và tần suất thay đổi |
| TTL thông dụng | TTL trên khóa; tính năng TTL theo field Hash phụ thuộc phiên bản Redis | TTL trên khóa String |

Không có câu trả lời “Hash luôn nhanh hơn JSON”. Một Hash có hàng nghìn field và lệnh `HGETALL` thường xuyên có thể rất tốn băng thông; một String JSON lớn sửa nhiều lần cũng có chi phí serialize và truyền dữ liệu. Chọn theo số field cần đọc, mẫu cập nhật, kích thước dữ liệu và kết quả đo thực tế.

**Một thực thể có thể tương ứng với nhiều khóa**: metadata ở Hash, thành viên ở Set và điểm ở Sorted Set. Đổi lại, khi xóa thực thể phải xác định các khóa liên quan và chính sách dọn dữ liệu.

## 4. Biểu diễn quan hệ một–nhiều và nhiều–nhiều

Trong cơ sở dữ liệu quan hệ, bảng `enrollments(student_id, course_id)` có thể dùng để truy vấn đăng ký. Với Redis, hai câu hỏi “ai thuộc khóa học 42?” và “học viên 7 tham gia những khóa nào?” có thể cần **hai hướng tra cứu**.

### Quan hệ khóa học → học viên

```redis
SADD edu:v1:tenant:acme:course:42:members student:7 student:8
SISMEMBER edu:v1:tenant:acme:course:42:members student:7
SCARD edu:v1:tenant:acme:course:42:members
```

`SISMEMBER` trả về `1` nếu học viên 7 thuộc Set, `0` nếu không. `SCARD` trả số thành viên. Set loại bỏ phần tử trùng, phù hợp với quan hệ “đã đăng ký hay chưa”, nhưng không lưu thứ tự đăng ký.

### Quan hệ học viên → khóa học

```redis
SADD edu:v1:tenant:acme:student:7:courses course:42
SADD edu:v1:tenant:acme:student:8:courses course:42
SMEMBERS edu:v1:tenant:acme:student:7:courses
```

`SMEMBERS` phù hợp khi số phần tử nhỏ và có giới hạn. Với tập rất lớn, nên dùng `SSCAN` để duyệt tăng dần hoặc thiết kế một cơ chế phân trang có thứ tự bằng Sorted Set/database. `SSCAN` không cung cấp phân trang ổn định theo trang số khi có cập nhật đồng thời.

```mermaid
flowchart LR
    C[course:42:members / Set] -->|student:7| S1[Học viên 7]
    C -->|student:8| S2[Học viên 8]
    S1 -->|course:42| R[student:7:courses / Set]
```

Hai Set là **hai bản biểu diễn của cùng quan hệ**, do đó phải cập nhật và đối soát. Redis không tự duy trì chỉ mục đảo như database quan hệ. Khi học viên 7 rời khóa 42, cần bỏ `student:7` khỏi Set của khóa và `course:42` khỏi Set của học viên.

### Khi quan hệ còn có thuộc tính riêng

Một bản đăng ký có thể có thời điểm, trạng thái thanh toán, tiến độ và kết quả thi. Chỉ lưu thành viên trong Set là không đủ để mô tả toàn bộ quan hệ. Có thể đặt thêm:

```text
edu:v1:tenant:acme:enrollment:42:7:meta
```

với một Hash chứa `enrolled_at`, `progress` và các thuộc tính khác, nếu mẫu truy cập theo cặp ID là ổn định. Tuy nhiên, điều này tăng số khóa và rủi ro cập nhật thiếu một phía. Nếu dữ liệu là hồ sơ đăng ký chính thức có giao dịch/ràng buộc mạnh, RDBMS thường nên giữ bản ghi có thẩm quyền, còn các Set của Redis đóng vai trò chỉ mục đọc nhanh có thể xây dựng lại.

## 5. Chọn Set, Sorted Set và chỉ mục phụ theo truy vấn

### Khi cần thứ tự: dùng Sorted Set

Q4 cần lấy học viên có điểm cao nhất. Sorted Set lưu mỗi member duy nhất với một score:

```redis
ZADD edu:v1:tenant:acme:course:42:leaderboard 95 student:7 80 student:8
ZREVRANGE edu:v1:tenant:acme:course:42:leaderboard 0 9 WITHSCORES
ZSCORE edu:v1:tenant:acme:course:42:leaderboard student:7
ZREVRANK edu:v1:tenant:acme:course:42:leaderboard student:7
```

`ZREVRANGE 0 9` trả tối đa 10 thành viên theo điểm giảm dần. `ZREVRANK` trả thứ hạng **đánh số từ 0** theo thứ tự giảm dần, hoặc nil nếu member không tồn tại. Với thứ hạng phụ thuộc điểm và thường xuyên cập nhật, Sorted Set giúp tránh việc ứng dụng phải đọc hết thành viên rồi tự sắp xếp.

Nếu muốn liệt kê các khóa học của học viên **theo thời điểm đăng ký**, một Sorted Set với member là `course:42` và score là timestamp có thể phù hợp hơn Set. Nhưng nếu chỉ cần kiểm tra thành viên, Set có mô hình đơn giản hơn. Chọn đúng cấu trúc theo **thao tác**, không dựa vào tên “danh sách” trong nghiệp vụ.

### Khi cần lọc theo trạng thái/chủ đề: chỉ mục phụ có chủ đích

Redis không tự lập chỉ mục cho mọi field trong Hash. Nếu cần Q7, ứng dụng có thể duy trì các Set chứa ID:

```redis
SADD edu:v1:tenant:acme:index:courses:published 42 43
SADD edu:v1:tenant:acme:index:courses:topic:redis 42
SINTER edu:v1:tenant:acme:index:courses:published edu:v1:tenant:acme:index:courses:topic:redis
```

Kết quả `SINTER` trong ví dụ là ID `42`. Tuy nhiên, nếu trạng thái của khóa 42 chuyển từ `published` sang `draft` thì **cả Hash metadata lẫn Set chỉ mục** cần cập nhật. Nếu Set chỉ mục bị bỏ quên, truy vấn trả về kết quả sai. Với tập lớn, phép giao Set có thể tốn CPU và trả rất nhiều phần tử; không nên tự động coi Redis là công cụ tìm kiếm điều kiện tổng quát.

Khi cần lọc linh hoạt theo nhiều thuộc tính, phân trang ổn định, truy vấn quan hệ hoặc tổng hợp báo cáo, hãy xem xét truy vấn tại database nguồn hoặc một hệ thống tìm kiếm/chỉ mục phù hợp. Tránh tạo hàng chục chỉ mục thủ công nếu không có truy vấn thực tế cần dùng đến chúng.

## 6. Thiết kế vòng đời khóa và TTL theo bản chất dữ liệu

TTL không phải tham số mặc định “mỗi khóa đều nên có”. Thời hạn sống phải phù hợp với ý nghĩa của dữ liệu và khả năng tái tạo:

| Nhóm dữ liệu | Ví dụ | TTL gợi ý ở mức nguyên tắc | Khi khóa biến mất |
| --- | --- | --- | --- |
| Bản cache có nguồn | `cache:course:42` | Có TTL dựa trên độ tươi cần thiết; ví dụ 300 giây để thử nghiệm | Đọc lại database và nạp cache |
| Trạng thái tạm | Session hoặc khóa chống yêu cầu trùng | Có TTL theo thời hạn nghiệp vụ và bảo mật | Xử lý phiên hết hạn hoặc yêu cầu lại |
| Metadata nguồn lưu trong Redis | `course:42:meta` nếu Redis là kho chính | Thường không đặt TTL tùy tiện | Có thể làm mất dữ liệu nghiệp vụ |
| Quan hệ/chỉ mục phụ | `course:42:members`, `index:courses:published` | Thường sống theo vòng đời đối tượng và quy trình đồng bộ | Query bị sai/thiếu nếu chỉ mục hết hạn độc lập |
| Bảng xếp hạng theo mùa | `leaderboard:season:2026` | Có kế hoạch chốt mùa, lưu trữ và dọn | Phải biết kết quả đã được chuyển vào nguồn lưu dài hạn chưa |

Ví dụ với cache:

```redis
SET edu:v1:tenant:acme:cache:course:42 "{\"id\":42,\"title\":\"Redis in Practice\"}" EX 300
TTL edu:v1:tenant:acme:cache:course:42
PERSIST edu:v1:tenant:acme:cache:course:42
TTL edu:v1:tenant:acme:cache:course:42
```

Sau `PERSIST`, nếu khóa vẫn tồn tại thì `TTL` trả về `-1`: không còn hạn hết hạn. Lệnh này chỉ để minh họa; trong đường cache thực tế, bỏ TTL mà không có chính sách invalidation có thể khiến bản cache cũ tồn tại quá lâu.

Hai trường hợp thường gây lỗi:

1. **TTL không đồng bộ:** khóa metadata còn tồn tại nhưng Set chỉ mục đã hết hạn, khiến đối tượng không hiện trong danh sách dù tra cứu theo ID vẫn thấy.
2. **Đặt TTL lại ngoài ý muốn:** một số thao tác ghi đè toàn bộ khóa (như `SET` thông thường) có thể loại bỏ TTL cũ nếu không dùng tùy chọn giữ TTL; trong khi các lệnh cập nhật field của Hash không tự động xóa TTL trên khóa.

Ngoài expiration, Redis còn có **eviction** khi đạt ngưỡng `maxmemory` theo chính sách đã cấu hình. Một khóa chưa hết TTL vẫn có thể bị loại bỏ nếu policy cho phép; vì thế không dùng sự tồn tại của khóa cache làm bằng chứng dữ liệu nghiệp vụ chắc chắn còn.

## 7. Cập nhật nhiều khóa: tính nhất quán và thao tác đồng thời

Việc biểu diễn một quan hệ theo hai chiều giúp truy vấn nhanh nhưng tạo ra bài toán **dual write**. Xét thao tác học viên 7 đăng ký khóa 42:

```text
1. Ghi bản đăng ký vào database nghiệp vụ.
2. Thêm student:7 vào course:42:members.
3. Thêm course:42 vào student:7:courses.
4. Làm mới hoặc vô hiệu hóa những cache liên quan.
```

Nếu bước 2 thành công nhưng bước 3 lỗi, hai phía Redis bất nhất. Nếu database đã commit nhưng Redis không cập nhật, Redis trả về chỉ mục cũ. Khi Redis chỉ là **bản sao/chỉ mục đọc nhanh**, một cách xử lý phù hợp là ghi database trước, phát sự kiện từ cơ chế đáng tin cậy như transactional outbox nếu cần, rồi cập nhật hoặc dựng lại các khóa Redis; định kỳ đối soát để sửa sai lệch.

### Redis có giúp gộp hai lệnh nguyên tử không?

Trong Redis **đơn node**, có thể dùng giao dịch Redis để thực thi các lệnh đã xếp hàng mà không bị lệnh của client khác xen giữa:

```redis
MULTI
SADD edu:v1:tenant:acme:course:42:members student:7
SADD edu:v1:tenant:acme:student:7:courses course:42
EXEC
```

Nhưng `MULTI`/`EXEC` **không tự rollback các lệnh đã thành công khi một lệnh khác báo lỗi lúc thực thi**; nó cũng không tạo giao dịch phân tán với PostgreSQL/MySQL. Nếu ứng dụng cần kiểm tra điều kiện và cập nhật liên quan, có thể dùng `WATCH` để phối hợp lạc quan hoặc script/Redis Functions cho logic nguyên tử phù hợp.

Trong **Redis Cluster**, thao tác nhiều khóa có ràng buộc **cùng hash slot**. Hai khóa ở ví dụ thuộc hai thực thể khác nhau, thường không nằm cùng slot; không thể tự động áp dụng giao dịch nhiều khóa như trên trong mọi cấu hình Cluster. Thiết kế phải chọn giữa đồng vị trí theo hash tag, cập nhật độc lập có đối soát hoặc đổi cách biểu diễn quan hệ. Phần sau giải thích đánh đổi này.

Đồng thời, một lệnh `SADD` đơn lẻ là nguyên tử đối với Set đó; nếu client gửi lại cùng member, Set không tạo bản trùng. Tuy vậy, tính nguyên tử ở một khóa không có nghĩa toàn bộ quy trình đăng ký học viên, thanh toán và gửi thông báo đã trở thành một giao dịch.

## 8. Redis Cluster, hash slot và khóa nóng

Redis Cluster phân phối khóa vào các **hash slot**. Các lệnh tác động nhiều khóa trong cùng một thao tác thường yêu cầu các khóa liên quan nằm cùng slot. Redis hỗ trợ **hash tag**: khi tên khóa chứa một cặp ngoặc nhọn hợp lệ, phần bên trong `{...}` được dùng để tính slot.

Ví dụ, hai khóa dưới đây được đặt cùng slot vì cùng hash tag:

```text
edu:v1:{acme:course:42}:meta
edu:v1:{acme:course:42}:members
```

Điều này có ích nếu một thiết kế thực sự cần thao tác đa khóa nguyên tử **trong phạm vi khóa học 42**. Tuy nhiên, khóa `edu:v1:{acme:student:7}:courses` không có hash tag giống khóa học, nên không thể dựa vào cách đặt tên này để thực hiện giao dịch nhiều khóa xuyên qua quan hệ hai chiều.

Không nên đặt cùng một tag cho **toàn bộ tenant** chỉ để mọi khóa cùng slot: cách đó có thể dồn tải vào một shard, làm mất lợi ích phân vùng. Việc gom tất cả khóa của một khóa học quá lớn cũng có thể tạo hotspot; chỉ gộp những khóa thực sự cần thao tác chung. Trước khi thiết kế hash tag, cần biết workload và giới hạn của client Java dùng với Cluster.

### Khóa nóng và tập quá lớn

Một khóa `course:42:views` có thể nhận hàng chục nghìn lần tăng mỗi giây nếu khóa học cực kỳ phổ biến. Dù `INCR` là thao tác đơn giản, **một khóa vẫn thuộc một slot/primary**, nên tải tập trung. Có thể cân nhắc phân tán bộ đếm vào nhiều khóa theo bucket rồi tổng hợp định kỳ, nhưng điều đó làm phức tạp việc đọc số chính xác tức thời.

Tương tự, một Set `course:42:members` chứa hàng triệu phần tử và bị đọc `SMEMBERS` trên mỗi request sẽ tốn băng thông/bộ nhớ. Với nhu cầu “học viên 7 có thuộc khóa không?”, `SISMEMBER` phù hợp hơn; để duyệt danh sách rất lớn có thể dùng `SSCAN` hoặc một mô hình phân trang đã xác định thứ tự.

## 9. Chi phí bộ nhớ, hiệu năng và khả năng quan sát

Khi thiết kế khóa, không chỉ tính số byte của giá trị. Redis còn sử dụng bộ nhớ cho tên khóa, cấu trúc quản lý đối tượng, metadata expiration, bộ cấp phát và chi phí của cấu trúc dữ liệu. Một triệu khóa Hash rất nhỏ có thể tiêu tốn nhiều RAM hơn dự kiến từ kích thước dữ liệu thô. Ngược lại, gom quá nhiều đối tượng vào một Hash khổng lồ khiến truy cập toàn bộ và dọn dữ liệu trở nên nặng.

| Dấu hiệu | Nguyên nhân thiết kế có thể có | Cách điều tra/điều chỉnh |
| --- | --- | --- |
| `used_memory` tăng nhanh | Nhiều khóa nhỏ, payload lớn, chỉ mục nhân bản | `INFO memory`, `MEMORY USAGE <key>` và đo trên dữ liệu mẫu |
| Một số request Redis rất chậm | `HGETALL`, `SMEMBERS`, `LRANGE` phạm vi lớn, script lâu | `SLOWLOG GET 10`, đo latency phía Java |
| Cache bị mất trước TTL | Eviction khi đạt giới hạn bộ nhớ | `INFO stats`, `maxmemory` và `maxmemory-policy` |
| Nhiều Redis call cho một API | Key quá phân mảnh hoặc client gặp N+1 access | Đánh giá gom field, pipeline và thứ tự đọc |
| Một shard chịu tải vượt trội | Hot key hoặc hash tag gom quá nhiều khóa | Xem phân bố request theo key/slot và cân nhắc chia tải |
| Dữ liệu trong danh sách không khớp khi tra cứu theo ID | Chỉ mục đảo/Set phụ cập nhật thiếu | Đối soát với nguồn dữ liệu và đường ghi |

Các lệnh thường dùng khi điều tra:

```redis
TYPE edu:v1:tenant:acme:course:42:meta
HLEN edu:v1:tenant:acme:course:42:meta
SCARD edu:v1:tenant:acme:course:42:members
ZCARD edu:v1:tenant:acme:course:42:leaderboard
MEMORY USAGE edu:v1:tenant:acme:course:42:meta
INFO memory
INFO stats
```

`MEMORY USAGE` trả về số byte ước tính cho khóa tồn tại, không đại diện cho toàn bộ chi phí hệ thống. `INFO` phản ánh server đang kết nối và có thể cần quyền phù hợp. Độ trễ cần đo cả phía client/API (p95/p99, timeout, cache hit/miss), không chỉ thời gian xử lý lệnh trong Redis.

Khi xem tên khóa, dùng `SCAN` để duyệt theo lượt, tránh `KEYS *` trên hệ thống lớn:

```redis
SCAN 0 MATCH edu:v1:tenant:acme:course:* COUNT 100
```

Lệnh này chỉ chạy **một bước quét**, trả về cursor và một nhóm kết quả; phải dùng cursor trả về cho lượt tiếp theo cho đến khi trở lại `0` nếu muốn hoàn tất. `COUNT` là gợi ý, không bảo đảm đúng 100 khóa. `SCAN` không tạo ảnh chụp nhất quán nếu khóa thay đổi đồng thời, và có thể trả trùng; ứng dụng duyệt cần xử lý trường hợp đó.

## 10. Bài thực hành: thiết kế key cho khóa học 42

Ví dụ dưới đây có thể nhập trực tiếp vào `redis-cli` trên một **Redis dành riêng cho thực hành**. Để bài tập có thể chạy lặp lại, dùng các khóa mang tiền tố `edu:v1:tenant:acme:` và chỉ dọn các khóa được liệt kê. Không chạy các lệnh xóa trên Redis dùng chung hoặc đang phục vụ dữ liệu thật.

### Bước 1 — Tạo thực thể và quan hệ

```redis
HSET edu:v1:tenant:acme:course:42:meta title "Redis Foundations" level "beginner" status "published"
HSET edu:v1:tenant:acme:course:43:meta title "Java Essentials" level "beginner" status "published"
SADD edu:v1:tenant:acme:course:42:members student:7 student:8
SADD edu:v1:tenant:acme:student:7:courses course:42
SADD edu:v1:tenant:acme:student:8:courses course:42
ZADD edu:v1:tenant:acme:course:42:leaderboard 95 student:7 80 student:8
SET edu:v1:tenant:acme:lesson:100:views 0
SADD edu:v1:tenant:acme:index:courses:published 42 43
SADD edu:v1:tenant:acme:index:courses:topic:redis 42
SET edu:v1:tenant:acme:cache:course:42 "{\"id\":42,\"title\":\"Redis Foundations\"}" EX 300
```

### Bước 2 — Kiểm tra các mẫu đọc

```redis
HGET edu:v1:tenant:acme:course:42:meta title
SISMEMBER edu:v1:tenant:acme:course:42:members student:7
SMEMBERS edu:v1:tenant:acme:student:7:courses
ZREVRANGE edu:v1:tenant:acme:course:42:leaderboard 0 1 WITHSCORES
SINTER edu:v1:tenant:acme:index:courses:published edu:v1:tenant:acme:index:courses:topic:redis
INCR edu:v1:tenant:acme:lesson:100:views
TTL edu:v1:tenant:acme:cache:course:42
```

Kết quả cần quan sát: tên khóa học 42 là `Redis Foundations`; kiểm tra thành viên học viên 7 trả về `1`; Set của học viên 7 chứa `course:42`; bảng xếp hạng có học viên 7 trước học viên 8; giao hai chỉ mục trả về `42`; lượt xem sau một lệnh `INCR` là `1`; TTL cache giảm dần và có thể hết hạn theo thời điểm chạy lệnh.

### Bước 3 — Thử thay đổi và nhận diện rủi ro

```redis
HSET edu:v1:tenant:acme:course:42:meta status "draft"
HGET edu:v1:tenant:acme:course:42:meta status
SISMEMBER edu:v1:tenant:acme:index:courses:published 42
SREM edu:v1:tenant:acme:index:courses:published 42
SISMEMBER edu:v1:tenant:acme:index:courses:published 42
```

Ngay sau khi đổi field `status` thành `draft` nhưng trước `SREM`, truy vấn theo chỉ mục vẫn coi khóa 42 là published. Đây là minh họa rõ ràng về **dữ liệu dư thừa cần đồng bộ**. Trong ứng dụng thật phải xác định nguồn dữ liệu chính và chính sách sửa sai lệch nếu một bước ghi thất bại.

### Bước 4 — Dọn đúng dữ liệu lab

Trên môi trường thực hành riêng, có thể xóa chính xác các khóa do bước 1 tạo, thay vì dùng `FLUSHDB` hoặc `FLUSHALL`:

```redis
UNLINK edu:v1:tenant:acme:course:42:meta edu:v1:tenant:acme:course:43:meta edu:v1:tenant:acme:course:42:members edu:v1:tenant:acme:student:7:courses edu:v1:tenant:acme:student:8:courses edu:v1:tenant:acme:course:42:leaderboard edu:v1:tenant:acme:lesson:100:views edu:v1:tenant:acme:index:courses:published edu:v1:tenant:acme:index:courses:topic:redis edu:v1:tenant:acme:cache:course:42
```

`UNLINK` gỡ các khóa được chỉ định khỏi keyspace và giải phóng phần lớn bộ nhớ bất đồng bộ. Giá trị trả về là số khóa thực sự tồn tại và được gỡ; nó có thể nhỏ hơn 10 nếu một số khóa đã bị xóa hoặc cache hết hạn.

## 11. Checklist thiết kế cho một nghiệp vụ mới

Trước khi đưa một nhóm khóa vào Redis production, hãy tự trả lời:

1. Những API/luồng xử lý nào đọc hoặc ghi nhóm dữ liệu này? Mỗi luồng cần tra cứu theo ID, kiểm tra thành viên, sắp xếp hay lọc?
2. Khóa thuộc thực thể nào, tenant/môi trường nào; ID có ổn định không và có vô tình chứa dữ liệu nhạy cảm không?
3. Vì sao chọn String, Hash, Set hoặc Sorted Set? Nếu có nhiều cấu trúc cùng mô tả một thực thể, ai duy trì sự nhất quán?
4. Redis là nguồn dữ liệu chính hay cache/chỉ mục có thể tái tạo? Khi Redis mất dữ liệu, hệ thống phục hồi từ đâu?
5. TTL, eviction policy, giới hạn bộ nhớ và cách xóa khóa khi thực thể không còn sử dụng được xác định thế nào?
6. Khi nhiều Java instance ghi đồng thời, thao tác nào cần nguyên tử? Nếu chạy Cluster, những khóa cần thao tác cùng nhau có ở cùng slot không?
7. Khi đối tượng tăng từ 100 lên một triệu phần tử, lệnh đọc hiện tại có còn phù hợp không? Có hot key hoặc shard mất cân bằng không?
8. Đã có metric cho thời gian đáp ứng, cache hit/miss, memory usage, eviction và sai lệch chỉ mục chưa?

**Ghi nhớ:** Thiết kế khóa Redis hiệu quả bắt đầu bằng **mẫu truy cập của ứng dụng**, sau đó chọn cấu trúc dữ liệu, quy ước tên khóa, TTL và cách duy trì quan hệ. Hash/String hỗ trợ dữ liệu thực thể; Set biểu diễn quan hệ thành viên; Sorted Set giải quyết truy vấn có thứ tự; các chỉ mục phụ phục vụ những bộ lọc đã biết. Mỗi cấu trúc phụ giúp đọc nhanh hơn nhưng tạo thêm chi phí bộ nhớ và trách nhiệm đồng bộ khi ghi. Khi hệ thống phát triển, cần đánh giá đồng thời tính nhất quán, Redis Cluster, hot key, persistence và khả năng phục hồi từ dữ liệu nguồn.
