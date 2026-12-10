# Thiết kế input, output, tiền điều kiện, hậu điều kiện và luồng thay thế

## Mục tiêu học tập

Hoàn thành bài học, người học có thể:

1. Định nghĩa một **use case** theo mục tiêu nghiệp vụ, tác nhân kích hoạt, phạm vi và kết quả quan sát được thay vì theo tên API hay thao tác CRUD.
2. Thiết kế **input boundary** và **output boundary** độc lập với HTTP, cơ sở dữ liệu và framework; phân biệt dữ liệu bắt buộc, ngữ cảnh tin cậy và dữ liệu không nên truyền vào.
3. Viết **tiền điều kiện**, **bất biến**, **hậu điều kiện thành công** và **hậu điều kiện thất bại** chính xác, có thể kiểm thử.
4. Mô hình hóa luồng chính và **luồng thay thế/ngoại lệ**: sai dữ liệu, không đủ quyền, điều kiện nghiệp vụ không thỏa, tranh chấp cập nhật và sự cố hạ tầng.
5. Triển khai, kiểm thử và thay đổi một use case theo **Dependency Rule**, trong đó adapter và composition root phụ thuộc vào hợp đồng phía trong.

## 1. Use case là hợp đồng về một mục tiêu, không phải một endpoint

Trong Clean Architecture, **use case (ca sử dụng)** mô tả cách ứng dụng phối hợp những quy tắc miền và những năng lực bên ngoài để đạt một mục tiêu cụ thể. Nó trả lời: *Ai muốn đạt kết quả gì? Hệ thống kiểm tra điều gì? Nếu thành công hoặc không thành công, điều gì phải đúng?*

Ví dụ, “người học đăng ký một chỗ trong buổi thực hành” là mục tiêu nghiệp vụ. Những cách triển khai sau **không định nghĩa** bản chất của use case:

- Nút **Đăng ký** trong giao diện web hoặc ứng dụng di động.
- HTTP POST đến một đường dẫn nhất định.
- Một handler GraphQL hoặc một lệnh CLI của nhân viên.
- Lệnh INSERT vào bảng registrations trong PostgreSQL.
- Một controller Spring, Express hoặc NestJS.

Những cơ chế đó thuộc các **adapter**. Khi cùng một use case được gọi từ nhiều kênh, chính sách về thời gian mở đăng ký, sức chứa và chống đăng ký trùng vẫn phải được thực thi thống nhất.

Một use case chất lượng cần có **hợp đồng có thể hiểu và kiểm chứng độc lập với hạ tầng**: input, output, tiền điều kiện, hành vi chính, các nhánh thay thế, hậu điều kiện và trách nhiệm đảm bảo tính nhất quán.

## 2. Tình huống xuyên suốt: đăng ký chỗ trong buổi học

Giả sử một nền tảng đào tạo có các buổi học trực tiếp với số chỗ giới hạn. Chúng ta dùng các **quy tắc giả định** sau cho ví dụ, không coi đây là chính sách mặc định của mọi nền tảng:

1. Người yêu cầu phải là học viên đã **xác thực**; họ chỉ có thể tự đăng ký cho chính mình qua kênh tự phục vụ.
2. Buổi học phải tồn tại và có trạng thái **OPEN**; buổi bị hủy không thể nhận đăng ký.
3. Thời gian nhận đăng ký là khoảng **[opensAt, closesAt)**: bắt đầu được tính, mốc đóng không được tính.
4. Số đăng ký **CONFIRMED** không được vượt quá sức chứa của buổi học.
5. Mỗi học viên có nhiều nhất **một** đăng ký CONFIRMED cho cùng một buổi học.
6. Một lần đăng ký thành công tạo một mã đăng ký, ghi nhận chỗ và trả kết quả CONFIRMED.
7. Một lần bị từ chối vì điều kiện nghiệp vụ **không được** tạo đăng ký hoặc tiêu thụ chỗ.

Ngoài phạm vi ví dụ: danh sách chờ, thanh toán, chuyển suất, hủy đăng ký, đăng ký hộ và gửi thông báo. Những khả năng này có thể được bổ sung thành yêu cầu riêng khi phía nghiệp vụ xác nhận.

### Một bản đặc tả ngắn trước khi viết code

| Thành phần | Mô tả |
| --- | --- |
| **Tên use case** | RegisterForSession / Đăng ký tham gia buổi học |
| **Tác nhân chính** | Học viên đã xác thực |
| **Mục tiêu** | Có được một suất CONFIRMED trong buổi học còn nhận đăng ký |
| **Kích hoạt** | Học viên gửi ý định đăng ký từ một kênh được phép |
| **Input chính** | Mã buổi học và định danh học viên đã xác thực |
| **Output thành công** | Mã đăng ký, mã buổi học, trạng thái CONFIRMED |
| **Output thất bại** | Mã lý do ổn định, không kèm chi tiết kỹ thuật |
| **Dữ liệu cần phối hợp** | Thông tin buổi học, đăng ký đã tồn tại, khả năng lưu chỗ nguyên tử |
| **Thời gian nghiệp vụ** | Đồng hồ được truyền qua port, cùng một mốc quan sát cho một lần xử lý |
| **Cam kết nhất quán** | Không tạo chỗ trùng; không vượt sức chứa khi các yêu cầu chạy đồng thời |

Use case **không** cần biết người dùng đã bấm nút màu gì, body JSON có cấu trúc nào hoặc dữ liệu được lưu bằng JDBC hay ORM.

## 3. Thiết kế input: đưa vào đúng thông tin để thực hiện mục tiêu

**Input boundary** là hợp đồng đầu vào do phía trong sở hữu. Nó diễn đạt dữ liệu mà use case thực sự cần, không sao chép nguyên trạng request của một framework.

Ví dụ về input model:

~~~typescript
// application/RegisterForSession.ts
export type RegisterInput = Readonly<{
  sessionId: string;
  studentId: string;
}>;
~~~

Đây là ví dụ tối giản. Một hệ thống có miền lớn hơn có thể dùng SessionId và StudentId dạng value object, được tạo và validate trước khi gọi use case.

### Những gì nên và không nên nằm trong input

| Trường / dữ liệu | Có nên đưa vào use case? | Lý do |
| --- | --- | --- |
| sessionId | Có | Xác định buổi học muốn đăng ký |
| studentId đã xác thực | Có | Xác định chủ thể chịu chính sách đăng ký |
| HTTP request, response hoặc route | Không | Thuộc giao thức và inbound adapter |
| Cookie, JWT thô, framework SecurityContext | Không | Thuộc cơ chế xác thực ở biên |
| confirmedCount do trình duyệt gửi | Không | Dữ liệu có thể cũ hoặc bị sửa, phải đọc từ nguồn tin cậy |
| remainingSeats do UI hiển thị | Không | Chỉ là thông tin tham khảo, không quyết định được đăng ký |
| SQL query, database connection, ORM entity | Không | Thuộc outbound adapter |
| now lấy trực tiếp từ Date.now trong use case | Không nên | Làm test khó xác định; dùng Clock port hoặc ngữ cảnh thời gian tin cậy |
| idempotency key | Khi có yêu cầu retry an toàn | Diễn đạt ý định gửi lại một thao tác, cần quy định phạm vi và cách lưu |

**Danh tính không được lấy từ một trường tự khai của client.** HTTP adapter xác thực token/session và chuyển danh tính tin cậy thành studentId. Nếu use case còn được gọi từ CLI quản trị hoặc message consumer, mỗi adapter phải bảo đảm nguồn danh tính đáng tin cậy theo chính sách tương ứng.

### Phân biệt kiểm tra cú pháp với chính sách nghiệp vụ

- **Ở inbound adapter:** body/route có đúng schema, sessionId có phải chuỗi không rỗng, client có xác thực không, kích thước và định dạng dữ liệu có hợp lệ không?
- **Ở application:** học viên đang đăng ký cho đúng chủ thể được phép không, buổi học có tồn tại không, đã đăng ký trước đó chưa?
- **Ở domain:** buổi học còn OPEN không, giờ đăng ký đã bắt đầu/chưa kết thúc chưa, sức chứa còn không?
- **Ở persistence adapter:** phiên bản dữ liệu và ràng buộc duy nhất có còn đúng tại lúc ghi không?

Các tầng có thể phòng thủ bổ sung để tránh dữ liệu không hợp lệ; điều cần tránh là đặt **nguồn quy tắc nghiệp vụ duy nhất** vào controller hoặc SQL, khiến các kênh khác bỏ qua được chính sách.

## 4. Thiết kế output: thành công và từ chối phải có nghĩa rõ ràng

**Output boundary** của use case nêu kết quả ứng dụng cần công bố, không phải ResponseEntity, mã HTTP hay JSON tùy tiện.

Một thiết kế dễ kiểm thử là kết quả phân biệt được thành công với từ chối:

~~~typescript
// application/RegisterResult.ts
export type RegisterErrorCode =
  | "SESSION_NOT_FOUND"
  | "ALREADY_REGISTERED"
  | "SESSION_CANCELLED"
  | "REGISTRATION_NOT_STARTED"
  | "REGISTRATION_CLOSED"
  | "SESSION_FULL"
  | "CONCURRENT_CHANGE";

export type RegisterResult =
  | Readonly<{
      ok: true;
      enrollment: {
        registrationId: string;
        sessionId: string;
        status: "CONFIRMED";
      };
    }>
  | Readonly<{ ok: false; code: RegisterErrorCode }>;
~~~

Những quyết định có chủ ý:

- **Trả mã đăng ký** chỉ sau khi ghi thành công, không phát một mã giả khiến client hiểu nhầm đã có chỗ.
- **Mã lỗi có ý nghĩa nghiệp vụ** cho phép HTTP, CLI và consumer diễn đạt khác nhau theo kênh.
- **Không công bố số chỗ còn lại hoặc version** nếu use case không có nhu cầu trả chúng. Đặc biệt, đừng cho dữ liệu nội bộ trở thành hợp đồng API ngoài ý muốn.
- **Không trả exception của database** hoặc mã lỗi PostgreSQL/MySQL như một phần của contract.
- **Không dùng true/false duy nhất** khi người gọi thực sự cần phân biệt hết chỗ, trùng đăng ký, đã đóng đăng ký và tranh chấp cập nhật.

Không nhất thiết mọi hệ thống phải dùng union type. Có thể sử dụng result object, output port/presenter hoặc exception ứng dụng có mã ổn định. Quan trọng là **phân biệt kết quả dự kiến của nghiệp vụ với lỗi kỹ thuật không được dự kiến**, rồi đặt trách nhiệm chuyển đổi tại boundary.

### Output hợp đồng trong lõi khác HTTP response

Ví dụ adapter HTTP có thể ánh xạ:

| Kết quả application | HTTP đề xuất | Ý nghĩa đối với client |
| --- | --- | --- |
| Thành công | 201 Created | Đã tạo một đăng ký CONFIRMED |
| SESSION_NOT_FOUND | 404 Not Found | Không tìm thấy buổi học |
| ALREADY_REGISTERED | 409 Conflict | Học viên đã có đăng ký |
| SESSION_FULL | 409 Conflict | Sức chứa không còn |
| REGISTRATION_NOT_STARTED | 422 Unprocessable Content | Yêu cầu đúng định dạng nhưng chưa đến kỳ mở |
| REGISTRATION_CLOSED / SESSION_CANCELLED | 409 Conflict | Buổi học không còn nhận đăng ký |
| CONCURRENT_CHANGE | 409 Conflict | Trạng thái thay đổi khi xử lý, có thể cần làm mới |
| Hạ tầng không sẵn sàng | 5xx phù hợp | Không xác nhận thành công; cân nhắc chính sách retry |

Bảng trên là **một phương án biểu diễn**, không phải tiêu chuẩn bắt buộc cho mọi API. Cụ thể hóa mã HTTP và định dạng lỗi ở adapter để có thể thay đổi giao thức mà không cần sửa quy tắc nghiệp vụ.

## 5. Tiền điều kiện, guard và bất biến: đừng nhầm lẫn

**Tiền điều kiện** mô tả điều phải đúng trước khi một hành vi được phép bắt đầu hoặc hoàn tất. Với use case hướng đến người dùng, nhiều tiền điều kiện là **business guard**: khi chúng không thỏa, hệ thống cần trả kết quả từ chối có kiểm soát, không phải crash.

Có thể phân loại:

1. **Điều kiện ở ranh giới tin cậy:** tác nhân đã xác thực; input đúng cấu trúc. Nếu chưa xác thực, inbound adapter không gọi use case tự phục vụ.
2. **Tiền điều kiện nghiệp vụ:** buổi học OPEN, trong kỳ đăng ký, chưa hết chỗ, học viên chưa đăng ký.
3. **Bất biến miền:** số đăng ký xác nhận nằm trong khoảng từ 0 đến capacity; mỗi cặp (buổi học, học viên) có tối đa một đăng ký CONFIRMED.
4. **Điều kiện ghi tại thời điểm commit:** phiên bản và ràng buộc duy nhất chưa bị một thao tác khác làm thay đổi; thao tác lưu thực sự nguyên tử.

**Tại sao phải tách mục 2 và 4?** Một kiểm tra “còn chỗ” tại thời điểm đọc chưa bảo đảm còn chỗ khi ghi. Hai request có thể đồng thời nhìn thấy còn một chỗ. Use case cần chính sách miền *và* adapter cần cơ chế ghi nguyên tử/kiểm soát đồng thời phù hợp.

### Bảng tiền điều kiện có thể kiểm chứng

| Mã | Điều kiện | Ai cung cấp dữ liệu đáng tin cậy? | Nếu sai |
| --- | --- | --- | --- |
| P-01 | Người yêu cầu đã xác thực | Inbound adapter và cơ chế auth | Từ chối trước khi gọi use case |
| P-02 | sessionId hợp lệ về cấu trúc | DTO parser / input validation | Input error |
| P-03 | Buổi học tồn tại | Session repository port | SESSION_NOT_FOUND |
| P-04 | Học viên chưa có đăng ký CONFIRMED | Enrollment repository port | ALREADY_REGISTERED |
| P-05 | Buổi học OPEN | Session domain policy | SESSION_CANCELLED |
| P-06 | opensAt ≤ thời điểm nghiệp vụ hiện tại < closesAt | Session domain policy + Clock | Chưa mở / đã đóng |
| P-07 | confirmedCount < capacity | Session domain policy | SESSION_FULL |
| P-08 | Có thể ghi duy nhất và không vượt sức chứa | Persistence adapter/transaction | CONCURRENT_CHANGE hoặc lý do chính xác sau đọc lại |

Với những điều kiện cùng sai, hãy **quy định rõ thứ tự ưu tiên**. Ví dụ một học viên đã đăng ký trước đó vẫn có thể nhận ALREADY_REGISTERED dù buổi học đã đóng. Thứ tự này là lựa chọn hợp đồng ứng dụng, cần nhất quán giữa các kênh và phù hợp yêu cầu bảo mật.

### Mốc thời gian: điều nhỏ nhưng dễ làm lệch quy tắc

Trong ví dụ, thời gian được so sánh theo **instant** (millisecond UTC), khoảng [opensAt, closesAt). Ở thời điểm bằng opensAt, đăng ký được phép; bằng closesAt, đăng ký bị đóng. Nếu nghiệp vụ nói “đến hết ngày 30/06 theo giờ Việt Nam”, adapter/logic chính sách thời gian cần chuyển đúng ngày địa phương sang một instant kết thúc. Không nên cộng tùy tiện 24 giờ nếu miền có daylight saving hoặc múi giờ biến động.

Use case nên lấy một mốc thời gian nhất quán qua Clock port trong lúc xử lý. Cũng cần chốt quy định **thời điểm quyết định** là lúc nhận yêu cầu hay lúc commit; nếu điều kiện phải đúng ở commit, adapter cần kiểm tra lại dưới giao dịch phù hợp.

## 6. Hậu điều kiện: định nghĩa rõ điều hệ thống đã cam kết

Hậu điều kiện không chỉ là “API trả 201” hay “phương thức return thành công”. Nó mô tả **trạng thái hệ thống phải đúng sau khi use case hoàn tất**.

### Hậu điều kiện khi thành công

Khi RegisterForSession trả kết quả thành công:

1. Tồn tại **đúng một** bản đăng ký CONFIRMED mới cho học viên trong buổi học.
2. Mã đăng ký trả ra tham chiếu bản ghi đã **commit**.
3. confirmedCount của buổi học tăng đúng một so với trước thao tác thành công, **không vượt capacity**.
4. Ràng buộc duy nhất (sessionId, studentId) vẫn đúng.
5. Việc tạo đăng ký và tăng số chỗ đã dùng được commit **cùng một đơn vị nguyên tử** trong thiết kế storage tương ứng.

**Lưu ý:** nếu sau này có hủy đăng ký, tổng số chỗ đã dùng có thể giảm bởi một use case khác. Phát biểu “tăng đúng một” mô tả hiệu ứng của chính giao dịch đăng ký này, không phải rằng số đếm sẽ mãi giữ nguyên sau khi có hoạt động khác.

### Hậu điều kiện khi từ chối dự kiến

Nếu bị từ chối vì buổi học đã hủy, ngoài kỳ nhận đăng ký, hết chỗ hoặc đã đăng ký:

- Không tạo thêm bản đăng ký CONFIRMED.
- Không tăng confirmedCount vì thao tác bị từ chối.
- Không phát thông báo “đăng ký thành công”.
- Trả mã lý do đúng theo hợp đồng, không trả một thành công giả.

Với lỗi hạ tầng hoặc timeout, cần phân biệt **“chưa biết giao dịch đã commit hay chưa”** với **“chắc chắn chưa commit”**. Timeout sau khi database đã commit là tình huống có thật; API không nên khẳng định chắc chắn dữ liệu không đổi nếu chưa có cơ chế kiểm chứng. Idempotency key và truy vấn trạng thái có thể giúp caller giải quyết sự không chắc chắn.

### Một bảng postcondition ngắn

| Kết thúc use case | Bản đăng ký mới | Số chỗ đã dùng | Kết quả |
| --- | --- | --- | --- |
| Thành công | Một bản CONFIRMED | Tăng một, không vượt capacity | Mã đăng ký + CONFIRMED |
| Từ chối nghiệp vụ | Không tạo | Không đổi vì yêu cầu này | Mã lý do |
| Xung đột phiên bản (đã rollback) | Không tạo bởi yêu cầu này | Không đổi bởi yêu cầu này | CONCURRENT_CHANGE |
| Timeout chưa biết commit | Chưa thể kết luận | Chưa thể kết luận | Trạng thái không chắc chắn, cần đối soát/retry an toàn |

## 7. Thiết kế luồng chính và luồng thay thế

**Luồng chính (happy path)** là đường ngắn nhất dẫn đến mục tiêu khi mọi điều kiện đều thỏa:

1. Adapter xác thực tác nhân, đọc sessionId và xây dựng input.
2. Use case tải buổi học theo sessionId.
3. Use case xác định học viên chưa có đăng ký CONFIRMED cho buổi đó.
4. Domain kiểm tra trạng thái, khoảng thời gian và sức chứa.
5. Use case yêu cầu output port **ghi đăng ký có điều kiện**.
6. Adapter persistence xác nhận điều kiện ngay trong đơn vị ghi nguyên tử, lưu bản đăng ký và cập nhật số ghế.
7. Khi commit thành công, use case trả RegisterResult thành công; adapter hiển thị theo giao thức.

**Luồng thay thế** là đường đi hợp lệ khác do điều kiện nghiệp vụ thay đổi. **Luồng ngoại lệ** thường liên quan lỗi đầu vào, hệ thống hoặc hạ tầng mà cần xử lý riêng. Tên gọi có thể khác giữa các phương pháp phân tích, nhưng phải mô tả rõ **điểm tách luồng, hành động và trạng thái kết thúc**.

| Mã luồng | Điểm phát hiện | Điều kiện | Xử lý | Kết thúc |
| --- | --- | --- | --- | --- |
| A-01 | Trước use case | Không xác thực | Adapter chặn | Không ghi; phản hồi 401 |
| A-02 | Đọc input | sessionId trống hoặc sai định dạng | Adapter trả input error | Không ghi |
| A-03 | Bước 2 | Không có buổi học | Trả SESSION_NOT_FOUND | Không ghi |
| A-04 | Bước 3 | Học viên đã đăng ký | Trả ALREADY_REGISTERED | Không ghi |
| A-05 | Bước 4 | Buổi học bị hủy | Trả SESSION_CANCELLED | Không ghi |
| A-06 | Bước 4 | Chưa đến giờ mở | Trả REGISTRATION_NOT_STARTED | Không ghi |
| A-07 | Bước 4 | Đã đến giờ đóng | Trả REGISTRATION_CLOSED | Không ghi |
| A-08 | Bước 4 | Đã đủ chỗ | Trả SESSION_FULL | Không ghi |
| A-09 | Bước 6 | Request khác chiếm chỗ/đổi trạng thái trước | Port trả stale/conflict sau rollback | CONCURRENT_CHANGE; không ghi bởi request này |
| A-10 | Bước 6 | Đăng ký trùng dưới cạnh tranh | Unique constraint chặn | ALREADY_REGISTERED; không ghi thêm |
| E-01 | Bất kỳ I/O | Database không khả dụng | Ghi nhận lỗi kỹ thuật, xử lý theo chính sách retry | Không tuyên bố thành công |
| E-02 | Sau ghi | Mất phản hồi/timeout | Kiểm chứng qua idempotency/status khi cần | Chưa khẳng định chưa commit |

### Sơ đồ luồng điều khiển

~~~mermaid
flowchart TD
    A["Nhận ý định đăng ký"] --> B{"Xác thực và input hợp lệ?"}
    B -- "Không" --> X["Adapter từ chối"]
    B -- "Có" --> C["Tải buổi học"]
    C --> D{"Tồn tại?"}
    D -- "Không" --> E["SESSION_NOT_FOUND"]
    D -- "Có" --> F{"Đã đăng ký?"}
    F -- "Có" --> G["ALREADY_REGISTERED"]
    F -- "Chưa" --> H{"Domain cho phép tại thời điểm này?"}
    H -- "Không" --> I["Mã từ chối theo chính sách"]
    H -- "Có" --> J["Ghi có điều kiện qua port"]
    J --> K{"Commit thành công?"}
    K -- "Trùng" --> G
    K -- "Stale" --> L["CONCURRENT_CHANGE"]
    K -- "Có" --> M["CONFIRMED + mã đăng ký"]
~~~

Sơ đồ mô tả xử lý logic, không khẳng định tất cả bước đọc/ghi là nguyên tử. Ranh giới nguyên tử phải được định nghĩa trong contract của thao tác ghi và được adapter triển khai.

## 8. Mã minh họa: domain, use case và các port

Các ví dụ dưới đây dùng **TypeScript** và giả định project có cấu hình module/type checking thích hợp. Mỗi block ghi rõ file logic. Phần domain và application chỉ sử dụng kiểu của chính chúng và kiểu chuẩn của ngôn ngữ.

### 8.1. Domain diễn đạt điều kiện của buổi học

~~~typescript
// domain/TrainingSession.ts
export type SessionRejection =
  | "SESSION_CANCELLED"
  | "REGISTRATION_NOT_STARTED"
  | "REGISTRATION_CLOSED"
  | "SESSION_FULL";

export class TrainingSession {
  constructor(
    public readonly id: string,
    private readonly state: "OPEN" | "CANCELLED",
    private readonly opensAtMs: number,
    private readonly closesAtMs: number,
    private readonly capacity: number,
    private readonly confirmedCount: number,
    public readonly version: number
  ) {
    if (
      !Number.isSafeInteger(capacity) || capacity <= 0 ||
      !Number.isSafeInteger(confirmedCount) ||
      confirmedCount < 0 || confirmedCount > capacity ||
      !Number.isSafeInteger(version) || version < 0 ||
      !Number.isFinite(opensAtMs) ||
      !Number.isFinite(closesAtMs) || opensAtMs >= closesAtMs
    ) {
      throw new Error("INVALID_SESSION_STATE");
    }
  }

  rejectionAt(nowMs: number): SessionRejection | null {
    if (this.state !== "OPEN") return "SESSION_CANCELLED";
    if (nowMs < this.opensAtMs) return "REGISTRATION_NOT_STARTED";
    if (nowMs >= this.closesAtMs) return "REGISTRATION_CLOSED";
    if (this.confirmedCount >= this.capacity) return "SESSION_FULL";
    return null;
  }
}
~~~

Đây là domain entity thu nhỏ có **danh tính, phiên bản và hành vi đánh giá khả năng nhận chỗ**. Nó không biết SQL, HTTP hoặc ORM. Phiên bản hỗ trợ kiểm soát đồng thời ở application/persistence; nó không phải chi tiết bắt buộc của mọi entity.

Ví dụ kiểm tra số chỗ và thời gian **trước khi yêu cầu commit**, nhưng bản thân đối tượng trong bộ nhớ không thể ngăn một request khác chiếm chỗ sau đó. Bảo đảm toàn hệ thống còn phụ thuộc vào contract ghi có điều kiện.

Trong mã sản xuất, việc khôi phục một TrainingSession từ dữ liệu hỏng cần có lỗi và giám sát thích hợp ở adapter, thay vì âm thầm chỉnh confirmedCount hoặc coi lỗi schema thành “hết chỗ”.

### 8.2. Port cho năng lực bên ngoài

~~~typescript
// application/ports.ts
import type { TrainingSession } from "../domain/TrainingSession";

export interface BusinessClock {
  nowMs(): number;
}

export type CommitResult =
  | Readonly<{ kind: "COMMITTED"; registrationId: string }>
  | Readonly<{ kind: "DUPLICATE" }>
  | Readonly<{ kind: "STALE_SESSION" }>;

export interface RegistrationStore {
  findSession(sessionId: string): Promise<TrainingSession | null>;
  alreadyRegistered(
    sessionId: string, studentId: string
  ): Promise<boolean>;
  commitRegistration(input: {
    sessionId: string;
    studentId: string;
    expectedVersion: number;
  }): Promise<CommitResult>;
}
~~~

**Cam kết của commitRegistration** là một phần thiết yếu của contract port, dù không thể diễn đạt đầy đủ chỉ qua kiểu TypeScript:

- Phải ghi **một đăng ký CONFIRMED** và tăng confirmedCount/phiên bản của buổi học **trong cùng giao dịch nguyên tử**.
- Chỉ ghi nếu version vẫn khớp, buổi học còn đủ chỗ và các điều kiện trạng thái nhất quán; mọi thao tác sửa buổi học liên quan phải cập nhật version hoặc tuân thủ cơ chế khóa tương đương.
- Phải từ chối đăng ký trùng cho cùng sessionId và studentId (ví dụ bằng unique constraint phù hợp với quy tắc “đăng ký còn hiệu lực”).
- Nếu bất kỳ điều kiện nào thất bại, rollback toàn bộ thao tác liên quan; không trả COMMITTED.
- Nếu kiểm tra thời điểm đóng mở bắt buộc ở **thời điểm commit**, hợp đồng và implementation phải bổ sung việc kiểm tra thời gian tại cùng ranh giới nguyên tử.

Đây là cách tách **ý nghĩa và yêu cầu nhất quán của use case** khỏi **cơ chế transaction/SQL** của adapter. Việc dùng kiểu port ở phía trong không biến mọi triển khai thành đúng đắn: cần integration test xác minh lời hứa của port.

### 8.3. Use case điều phối, trả kết quả có cấu trúc

~~~typescript
// application/RegisterForSession.ts
import type { SessionRejection } from "../domain/TrainingSession";
import type { BusinessClock, RegistrationStore } from "./ports";

export type RegisterInput = Readonly<{
  sessionId: string;
  studentId: string;
}>;

export type RegisterErrorCode =
  | "SESSION_NOT_FOUND"
  | "ALREADY_REGISTERED"
  | SessionRejection
  | "CONCURRENT_CHANGE";

export type RegisterResult =
  | Readonly<{
      ok: true;
      enrollment: {
        registrationId: string;
        sessionId: string;
        status: "CONFIRMED";
      };
    }>
  | Readonly<{ ok: false; code: RegisterErrorCode }>;

const rejected = (code: RegisterErrorCode): RegisterResult => ({
  ok: false, code
});

export class RegisterForSession {
  constructor(
    private readonly store: RegistrationStore,
    private readonly clock: BusinessClock
  ) {}

  async execute(input: RegisterInput): Promise<RegisterResult> {
    const session = await this.store.findSession(input.sessionId);
    if (!session) return rejected("SESSION_NOT_FOUND");

    if (await this.store.alreadyRegistered(
      input.sessionId, input.studentId
    )) {
      return rejected("ALREADY_REGISTERED");
    }

    const violation = session.rejectionAt(this.clock.nowMs());
    if (violation) return rejected(violation);

    const saved = await this.store.commitRegistration({
      sessionId: input.sessionId,
      studentId: input.studentId,
      expectedVersion: session.version
    });

    if (saved.kind === "DUPLICATE") {
      return rejected("ALREADY_REGISTERED");
    }
    if (saved.kind === "STALE_SESSION") {
      return rejected("CONCURRENT_CHANGE");
    }
    return {
      ok: true,
      enrollment: {
        registrationId: saved.registrationId,
        sessionId: input.sessionId,
        status: "CONFIRMED"
      }
    };
  }
}
~~~

Phân tích trách nhiệm:

- **Input/Output là kiểu application**, không chứa ResponseEntity, Request hay cấu trúc bảng.
- **Đọc dữ liệu** để quyết định theo quy tắc miền; domain session quyết định trạng thái, thời gian và sức chứa.
- **Port chịu trách nhiệm bảo toàn hậu điều kiện khi commit**, tránh race giữa đọc và ghi.
- **Mã lỗi dự kiến** có luồng rõ ràng; lỗi kết nối database bất thường không bị ngụy trang thành SESSION_NOT_FOUND hoặc SESSION_FULL.
- **Use case không gọi Date.now(), INSERT hoặc gửi HTTP response**; tất cả đều có thể thay bằng fake trong kiểm thử.

Use case không nên gọi adapter trực tiếp bằng new SqlRegistrationStore(...). Composition root tạo RegistrationStore thực, BusinessClock thực và RegisterForSession rồi truyền đối tượng cho controller/handler.

## 9. Adapter đầu vào: chuyển giao thức thành ý định nghiệp vụ

Một adapter HTTP có thể nhận request, kiểm tra xác thực, chuyển thông tin tin cậy thành RegisterInput rồi ánh xạ kết quả sang mã HTTP.

~~~typescript
// adapters/http/registerHandler.ts (minh họa)
import type {
  RegisterErrorCode
} from "../../application/RegisterForSession";
import { RegisterForSession } from "../../application/RegisterForSession";

type HttpRequest = Readonly<{
  params: { sessionId: string };
  auth?: { studentId: string };
}>;

type HttpResponse = Readonly<{ status: number; body: unknown }>;

const statuses: Record<RegisterErrorCode, number> = {
  SESSION_NOT_FOUND: 404,
  ALREADY_REGISTERED: 409,
  SESSION_CANCELLED: 409,
  REGISTRATION_NOT_STARTED: 422,
  REGISTRATION_CLOSED: 409,
  SESSION_FULL: 409,
  CONCURRENT_CHANGE: 409
};

export async function registerHandler(
  request: HttpRequest,
  useCase: RegisterForSession
): Promise<HttpResponse> {
  if (!request.auth) {
    return { status: 401, body: { code: "UNAUTHENTICATED" } };
  }
  if (typeof request.params.sessionId !== "string"
      || !request.params.sessionId.trim()) {
    return { status: 400, body: { code: "INVALID_SESSION_ID" } };
  }

  const result = await useCase.execute({
    sessionId: request.params.sessionId,
    studentId: request.auth.studentId
  });

  if (result.ok) {
    return { status: 201, body: result.enrollment };
  }
  return {
    status: statuses[result.code],
    body: { code: result.code }
  };
}
~~~

Đoạn mã minh họa đã giả định middleware **xác minh** auth và cấp studentId đáng tin cậy. Trong hệ thống thực, không được coi một field request.auth do client gửi là chứng thực; nó phải do framework/auth adapter tạo ra sau xác minh chữ ký, session và quyền cần thiết.

Các ngoại lệ kỹ thuật như mất kết nối, timeout và log/trace được xử lý tại outer adapter hoặc cơ chế quan sát hệ thống. Đừng đưa stack trace SQL hoặc thông điệp driver vào body công khai. Nếu kênh CLI dùng cùng use case, CLI chỉ cần thay phần nhập lệnh và trình bày kết quả.

## 10. Adapter lưu trữ: tính nguyên tử là điều kiện thực thi hợp đồng

Giả sử persistence lưu sessions(id, capacity, confirmed_count, version, ...) và registrations(id, session_id, student_id, status, ...). Một cách triển khai trong database quan hệ là **giao dịch với cập nhật có điều kiện**.

~~~sql
-- Pseudocode SQL: cú pháp cụ thể phụ thuộc DBMS.
BEGIN;

UPDATE sessions
SET confirmed_count = confirmed_count + 1,
    version = version + 1
WHERE id = :session_id
  AND version = :expected_version
  AND state = 'OPEN'
  AND confirmed_count < capacity;

-- Nếu không cập nhật đúng 1 row: ROLLBACK, trả STALE_SESSION.
-- Nếu cập nhật được đúng 1 row, thực hiện trong CÙNG giao dịch:

INSERT INTO registrations(id, session_id, student_id, status)
VALUES (:registration_id, :session_id, :student_id, 'CONFIRMED');

-- Unique constraint trên đăng ký còn hiệu lực ngăn trùng.
-- Nếu INSERT lỗi trùng: ROLLBACK, trả DUPLICATE.
COMMIT;
~~~

Điểm quan trọng:

- Điều kiện **confirmed_count < capacity** được đánh giá tại thao tác ghi, không chỉ lúc đọc.
- Điều kiện **version = expected_version** phát hiện trạng thái đã thay đổi khi nhiều request tranh chấp.
- **INSERT và UPDATE phải cùng transaction**, nên khi INSERT trùng, UPDATE tăng chỗ được rollback.
- Cần unique constraint phù hợp với vòng đời đăng ký. Nếu chỉ một bản đăng ký *đang CONFIRMED* được phép, unique constraint cố định trên (session_id, student_id) có thể quá chặt khi sau này cho hủy và đăng ký lại; thiết kế constraint/partial unique index hoặc bảng trạng thái cần khớp chính sách được xác nhận.
- Số chỗ, trạng thái và thời gian nhận đăng ký phải được kiểm soát cùng mức nhất quán mong muốn. Nếu các writer cập nhật trạng thái mà không cập nhật version, optimistic concurrency không còn đủ.

Nếu database không hỗ trợ một dạng constraint mong muốn, adapter có thể chọn khóa theo hàng, isolation phù hợp, transactional procedure hoặc một thiết kế lưu trữ khác **nhưng vẫn phải giữ cùng contract**. Không nên dạy người học rằng cứ gọi hai câu SQL bất kỳ trong một transaction là tự động giải quyết mọi race condition.

### Đọc lại hay tự động retry khi xung đột?

Khi port trả STALE_SESSION, use case có thể:

1. Trả CONCURRENT_CHANGE để caller chủ động làm mới; hoặc
2. Tải lại trạng thái và thực hiện lại điều kiện nghiệp vụ với **số lần retry có giới hạn**.

Nếu đọc lại thấy hết chỗ, kết quả có thể trở thành SESSION_FULL. Nếu người học khác vừa đăng ký cùng sessionId/studentId, kết quả có thể là ALREADY_REGISTERED. Cả hai chính sách đều hợp lý tùy trải nghiệm và chi phí; điều quan trọng là không **tự động báo thành công** khi chưa có commit cho người yêu cầu.

### Gửi thông báo không được phá hậu điều kiện

Nếu sau này bổ sung email thông báo, không nên gửi “đăng ký thành công” trước commit. Nếu cần cam kết cuối cùng email sẽ được gửi sau commit, có thể dùng **outbox**: lưu event cùng transaction, rồi worker gửi bất đồng bộ và xử lý retry/idempotency. Một use case đơn giản có thể chỉ trả kết quả cho client mà không gửi email; đừng trộn yêu cầu chưa được chốt vào định nghĩa thành công.

## 11. Kiểm thử input, output và từng luồng

Một bộ kiểm thử tốt phải kiểm chứng **hợp đồng hành vi**, không chỉ gọi một phương thức rồi xem nó có return hay không.

### Ma trận test cho use case

| Test | Bối cảnh | Kết quả mong đợi | Phần trạng thái cần kiểm tra |
| --- | --- | --- | --- |
| T-01 | Session OPEN, trong giờ, còn 2 chỗ, chưa đăng ký | Thành công, mã đăng ký CONFIRMED | Một commit thành công |
| T-02 | Không tìm thấy session | SESSION_NOT_FOUND | Không gọi commit |
| T-03 | Đã đăng ký trước đó | ALREADY_REGISTERED | Không gọi commit |
| T-04 | Session CANCELLED | SESSION_CANCELLED | Không gọi commit |
| T-05 | now = opensAt | Có thể đăng ký | Commit khi còn chỗ |
| T-06 | now = closesAt | REGISTRATION_CLOSED | Không gọi commit |
| T-07 | confirmedCount = capacity | SESSION_FULL | Không gọi commit |
| T-08 | Hai request đồng thời, một chỗ cuối | Tối đa một commit | confirmedCount không vượt capacity |
| T-09 | Insert trùng ở bước commit | ALREADY_REGISTERED | Rollback tăng count |
| T-10 | Version đã đổi | CONCURRENT_CHANGE | Không tạo đăng ký cho request này |
| T-11 | Mất kết nối database | Lỗi kỹ thuật được xử lý ở outer boundary | Không chuyển thành lỗi nghiệp vụ giả |
| T-12 | Không xác thực | Adapter trả 401 | Use case không được gọi |

### Test đơn vị bằng fake port

~~~typescript
// application/RegisterForSession.test.ts (Node test minh họa)
import assert from "node:assert/strict";
import { test } from "node:test";
import { TrainingSession } from "../domain/TrainingSession";
import { RegisterForSession } from "./RegisterForSession";
import type { RegistrationStore, CommitResult } from "./ports";

class FakeStore implements RegistrationStore {
  session: TrainingSession | null =
    new TrainingSession("S1", "OPEN", 1000, 5000, 2, 1, 4);
  duplicate = false;
  commitResult: CommitResult = {
    kind: "COMMITTED", registrationId: "R-1"
  };
  commitCalls = 0;

  async findSession(): Promise<TrainingSession | null> {
    return this.session;
  }
  async alreadyRegistered(): Promise<boolean> {
    return this.duplicate;
  }
  async commitRegistration(): Promise<CommitResult> {
    this.commitCalls++;
    return this.commitResult;
  }
}

test("đăng ký hợp lệ tạo kết quả CONFIRMED", async () => {
  const fake = new FakeStore();
  const useCase = new RegisterForSession(fake, {
    nowMs: () => 2000
  });

  const result = await useCase.execute({
    sessionId: "S1", studentId: "ST1"
  });
  assert.deepEqual(result, {
    ok: true,
    enrollment: {
      registrationId: "R-1",
      sessionId: "S1",
      status: "CONFIRMED"
    }
  });
  assert.equal(fake.commitCalls, 1);
});

test("hết chỗ thì không gọi commit", async () => {
  const fake = new FakeStore();
  fake.session = new TrainingSession(
    "S1", "OPEN", 1000, 5000, 2, 2, 4
  );
  const useCase = new RegisterForSession(fake, {
    nowMs: () => 2000
  });

  const result = await useCase.execute({
    sessionId: "S1", studentId: "ST2"
  });
  assert.deepEqual(result, { ok: false, code: "SESSION_FULL" });
  assert.equal(fake.commitCalls, 0);
});

test("version conflict không được báo thành công", async () => {
  const fake = new FakeStore();
  fake.commitResult = { kind: "STALE_SESSION" };
  const useCase = new RegisterForSession(fake, {
    nowMs: () => 2000
  });

  const result = await useCase.execute({
    sessionId: "S1", studentId: "ST3"
  });
  assert.deepEqual(result, {
    ok: false, code: "CONCURRENT_CHANGE"
  });
  assert.equal(fake.commitCalls, 1);
});
~~~

Fake store trong ví dụ không mô phỏng transaction thật. Nó chỉ chứng minh use case chọn đúng nhánh và trả đúng output. Để kiểm chứng “hai request không lấy cùng chỗ cuối”, cần **integration test** chạy đồng thời các transaction với repository thực hoặc môi trường mô phỏng có cùng đặc tính khóa/constraint.

### Acceptance criteria theo Given/When/Then

~~~gherkin
Feature: Đăng ký chỗ trong buổi học

  Scenario: Đăng ký thành công
    Given buổi học đang OPEN và nhận đăng ký
    And còn ít nhất một chỗ
    And học viên A chưa có đăng ký CONFIRMED
    When học viên A yêu cầu đăng ký
    Then một đăng ký CONFIRMED được lưu
    And số chỗ đã sử dụng tăng một
    And hệ thống trả mã đăng ký

  Scenario: Đã đăng ký trước đó
    Given học viên A đã có đăng ký CONFIRMED
    When học viên A đăng ký lại cùng buổi học
    Then hệ thống từ chối với ALREADY_REGISTERED
    And không tạo thêm đăng ký hoặc tiêu thụ thêm chỗ

  Scenario: Đúng thời điểm đóng đăng ký
    Given thời điểm hiện tại bằng closesAt
    When học viên yêu cầu đăng ký
    Then hệ thống từ chối với REGISTRATION_CLOSED
    And không thay đổi trạng thái đăng ký

  Scenario: Hai người cùng chọn chỗ cuối
    Given chỉ còn một chỗ
    When hai học viên khác nhau đăng ký đồng thời
    Then tối đa một đăng ký được xác nhận
    And số đăng ký CONFIRMED không vượt sức chứa
~~~

Những kịch bản này không nhắc REST endpoint, database hay framework. Adapter có thể có thêm test riêng cho authentication, parse JSON và status code. Đó là cách **một đặc tả nghiệp vụ được dùng qua nhiều kênh**.

## 12. Thất bại dự kiến, exception hạ tầng và idempotency

Các kết quả nghiệp vụ như **SESSION_FULL** hoặc **ALREADY_REGISTERED** là nhánh thường được dự tính khi thiết kế. Lỗi mất mạng, database không truy cập được hoặc dữ liệu lưu trữ hỏng là **sự cố kỹ thuật**.

Đừng xử lý mọi exception bằng:

~~~typescript
try {
  return await useCase.execute(input);
} catch {
  return { ok: false, code: "SESSION_FULL" };
}
~~~

Cách này che giấu sự cố lưu trữ thành thông điệp “hết chỗ” sai sự thật, gây khó khắc phục và có thể khiến người dùng hành động không phù hợp.

Thay vào đó:

- Use case biểu diễn **từ chối nghiệp vụ dự kiến** bằng result hoặc loại lỗi application rõ ràng.
- Adapter chuyển **lỗi hạ tầng** sang phản hồi hệ thống phù hợp, ghi log có kiểm soát và bảo vệ thông tin nội bộ.
- Với timeout sau commit, xác nhận tính chắc chắn của trạng thái trước khi khuyên gửi lại yêu cầu.

### Nếu cần retry an toàn

Khi mạng mất sau khi đăng ký thành công nhưng trước khi client nhận response, người dùng có thể bấm lại. **Chống đăng ký trùng** bảo vệ tính duy nhất nhưng không tự trả lại **kết quả thành công gốc** cho cùng một ý định.

Nếu sản phẩm yêu cầu retry trả về cùng kết quả, có thể mở rộng input bằng **idempotencyKey** và quy định:

1. Khóa được ràng buộc với học viên, loại thao tác và nội dung yêu cầu (ví dụ sessionId).
2. Hệ thống lưu trạng thái và kết quả của một yêu cầu thành công theo khóa đó tại ranh giới lưu trữ nhất quán.
3. Gửi lại cùng khóa và cùng payload trả kết quả gốc; dùng lại khóa với payload khác bị từ chối.
4. Có thời hạn giữ khóa, chính sách dọn dẹp và quản lý race giữa hai request cùng khóa.

Không nhầm idempotency key với “đảm bảo exactly once” trên toàn mạng. Cần kết hợp ràng buộc duy nhất, giao dịch, retry và truy vấn trạng thái theo yêu cầu thực tế.

## 13. Phân chia trách nhiệm theo Dependency Rule

| Thành phần | Nhiệm vụ | Điều không nên làm |
| --- | --- | --- |
| **Domain entity/policy** | Đánh giá trạng thái OPEN, thời gian đăng ký, sức chứa và các bất biến | Import HTTP framework, driver, ORM hoặc truy vấn SQL |
| **Use case** | Nhận input, kiểm tra quy trình, phối hợp port, trả output nghiệp vụ | Biết request/response, tự tạo JDBC connection, render UI |
| **Input boundary** | Công bố dữ liệu và lệnh mà use case nhận | Bị định nghĩa bởi HttpServletRequest, Request, ResponseEntity |
| **Output boundary** | Công bố thành công/từ chối và dữ liệu kết quả | Trả ORM entity hoặc exception SQL |
| **Output port** | Nêu năng lực đọc/ghi/clock mà use case cần | Kế thừa JpaRepository hoặc lộ transaction manager |
| **Inbound adapter** | Xác thực, parse/validate transport, gọi use case, ánh xạ output | Sao chép chính sách nghiệp vụ sang từng controller |
| **Outbound adapter** | Ánh xạ dữ liệu, thực hiện transaction, version check, unique constraint | Tự quyết định quy tắc mới mà application không biết |
| **Composition root** | Tạo adapter cụ thể, cài đặt Clock, nối phụ thuộc | Đặt nghiệp vụ vào cấu hình khởi tạo |

Dependency Rule là **hướng phụ thuộc mã nguồn**, không phải lệnh cấm use case gọi repository lúc chạy. Use case gọi **interface do phía trong định nghĩa**; adapter ở ngoài triển khai nó. Khi đổi database, message broker hoặc framework, hợp đồng nghiệp vụ có thể giữ ổn định nếu yêu cầu không đổi.

## 14. Các sai lầm phổ biến

### 14.1. Input phản chiếu toàn bộ HTTP request

Truyền nguyên request body, cookie, header và đối tượng framework vào use case khiến logic khó dùng lại ở CLI hay message consumer. Hãy chuyển request thành input model nhỏ, gồm những giá trị có ý nghĩa nghiệp vụ và danh tính tin cậy.

### 14.2. Output phản chiếu bảng database

Trả bản ghi registrations với mọi cột khiến schema thành hợp đồng công khai, dễ lộ version, trạng thái nội bộ hoặc dữ liệu cá nhân. Chỉ trả dữ liệu use case cần công bố; adapter tự ánh xạ ra JSON.

### 14.3. Chỉ viết happy path

Nếu không nêu “đã đăng ký”, “hết chỗ”, “đã đóng”, “tranh chấp phiên bản” và “timeout chưa biết kết quả”, lập trình viên thường tự phát minh cách xử lý. Điều đó dễ tạo trải nghiệm và tính nhất quán khác nhau giữa các kênh.

### 14.4. Nhầm precondition với assert trong code

Một precondition nghiệp vụ thường là điều kiện có thể không thỏa hợp lệ, như SESSION_FULL. Nó cần kết quả từ chối hữu ích. Assert hoặc exception lập trình chỉ phù hợp với điều **không bao giờ được phép sai** trong mã đã đúng, ví dụ object khôi phục có invariant hỏng.

### 14.5. Kiểm tra rồi ghi mà không khóa hoặc điều kiện nguyên tử

Hai request có thể cùng vượt qua kiểm tra confirmedCount < capacity trước khi bất kỳ request nào commit. **Validation trong domain không thay thế transaction/optimistic concurrency**.

### 14.6. Đánh đồng lỗi hạ tầng với từ chối nghiệp vụ

Database timeout không phải SESSION_NOT_FOUND, thất bại ghi do kết nối không phải SESSION_FULL. Khi trạng thái commit không chắc chắn, phải có chính sách xác minh/idempotency rõ ràng.

### 14.7. Nhồi tất cả logic vào use case

Use case không nên trở thành “god service” chứa SQL, thuật toán hiển thị, chính sách miền lặp lại và xử lý mạng. Nó điều phối; entity/domain policy sở hữu quy tắc; port mô tả khả năng; adapter thực hiện cơ chế.

### 14.8. Tạo quá nhiều abstraction không mang ý nghĩa

Không phải mọi phương thức đều cần một interface riêng, và không phải mọi luồng đều cần nhiều lớp DTO trùng hệt nhau. Abstraction có giá trị khi nó bảo vệ một hợp đồng hoặc lý do thay đổi cụ thể. Thiết kế vừa đủ, nhưng làm rõ các ranh giới quan trọng.

## 15. Quy trình viết đặc tả use case trong dự án thực tế

1. **Ghi mục tiêu và tác nhân:** ai yêu cầu, hành động nhằm tạo ra giá trị nào? Có tác nhân phụ hoặc kênh khác không?
2. **Xác định phạm vi:** điều gì thuộc use case này; điều gì là nghiệp vụ khác hoặc chưa quyết định?
3. **Định nghĩa input boundary:** giá trị bắt buộc, value object, ngữ cảnh tin cậy; phân biệt input từ client với dữ liệu phải tải từ nguồn chuẩn.
4. **Định nghĩa output boundary:** dữ liệu thành công, mã từ chối, trường được phép công bố, khả năng xử lý retry.
5. **Liệt kê tiền điều kiện:** chia điều kiện xác thực, input, business guard và yêu cầu commit.
6. **Liệt kê hậu điều kiện:** thành công thay đổi gì; thất bại phải giữ gì; hệ thống có thể ở trạng thái không chắc chắn nào?
7. **Viết luồng chính:** từ kích hoạt đến kết quả mà không lẫn cơ chế HTTP/SQL.
8. **Viết luồng thay thế và ngoại lệ:** chỉ rõ bước phát hiện, mã lỗi, side effect và trạng thái kết thúc.
9. **Thiết kế entity, port và adapter:** đưa chính sách miền vào lõi, dùng port cho dữ liệu/clock/giao dịch cần thiết, lắp ghép ở composition root.
10. **Truy vết đến kiểm thử:** mỗi điều kiện và hậu điều kiện có ít nhất một trường hợp kiểm thử; concurrency và adapter cần integration test.
11. **Làm rõ giả định đang mở:** đặc biệt về thời gian, phân quyền, retry, thông báo, tính nguyên tử và trạng thái có thể phục hồi.

Một mẫu đặc tả tối thiểu có thể lưu trong tài liệu dự án:

~~~text
Use case: [Tên gắn với mục tiêu]
Tác nhân / nguồn danh tính: [...]
Kích hoạt: [...]
Phạm vi, giả định: [...]
Input boundary: [...]
Output thành công: [...]
Output từ chối dự kiến: [...]
Tiền điều kiện: [P-01, P-02, ...]
Bất biến: [...]
Luồng chính: [1, 2, ...]
Luồng thay thế: [A-01, A-02, ...]
Hậu điều kiện thành công: [...]
Hậu điều kiện từ chối: [...]
Nguy cơ đồng thời / idempotency: [...]
Port cần dùng: [...]
Kiểm thử chấp nhận / integration: [...]
Vấn đề còn cần nghiệp vụ xác nhận: [...]
~~~

Không nên coi template là mục tiêu cuối cùng. Giá trị của đặc tả nằm ở khả năng mọi bên liên quan cùng hiểu **khi nào được phép làm**, **kết quả nào được cam kết** và **điều gì xảy ra khi không thể hoàn tất**.

## 16. Bài tập vận dụng: hoàn tiền một đơn hàng

Một nền tảng thương mại điện tử có đề nghị:

> “Thêm nút Hoàn tiền; khi nhấn gọi endpoint POST, đổi trạng thái đơn hàng sang REFUNDED rồi gọi API của cổng thanh toán.”

Các quy tắc được giả định cho bài tập:

- Chỉ nhân viên có quyền **refund_order** mới được yêu cầu hoàn tiền.
- Đơn hàng phải ở trạng thái PAID, chưa hoàn tiền trước đó.
- Số tiền hoàn không được vượt số tiền còn có thể hoàn.
- Cổng thanh toán có thể timeout sau khi đã chấp nhận lệnh.
- Khi hoàn tiền được xác nhận thành công, hệ thống lưu giao dịch hoàn và cập nhật số dư có thể hoàn.

Hãy thiết kế:

1. **Input** cho RefundOrder: nên truyền orderId, số tiền, actor đã xác thực và idempotency key nào? Dữ liệu nào không nên tin từ browser?
2. **Output** khi thành công và khi cổng thanh toán báo đang xử lý: có nên trả REFUNDED ngay hay cần trạng thái PENDING_REFUND?
3. **Tiền điều kiện** về quyền, trạng thái PAID, số tiền hợp lệ và chưa vượt tổng hoàn.
4. **Hậu điều kiện** nếu gateway trả thành công, từ chối, timeout hoặc callback đến hai lần.
5. **Luồng thay thế** cho: đơn không tồn tại, quyền không đủ, hoàn vượt số dư, gateway từ chối, callback bị lặp, hai yêu cầu hoàn đồng thời.
6. **Boundary/port** cho repository, payment gateway, clock và trạng thái giao dịch; nơi đặt transaction và outbox.
7. **Kiểm thử** với fake gateway và integration test kiểm tra tính nhất quán khi retry/callback.

### Hướng trả lời tham khảo

Input boundary nên dùng RefundOrderInput với orderId, Money, actorId tin cậy, idempotencyKey; không nhận trực tiếp request, gateway SDK type hay “số dư còn lại” do client tự khai. Output cần phân biệt **đã chấp nhận để xử lý**, **đang xử lý** và **đã hoàn tiền được xác nhận**, không đồng nhất timeout với thất bại. Use case kiểm tra quyền và policy; domain bảo vệ số tiền còn được hoàn; payment port che SDK của nhà cung cấp; persistence adapter bảo vệ ràng buộc trạng thái/phiên bản. Hoàn tiền qua dịch vụ ngoài thường không thể được bao trùm bằng một database transaction duy nhất, nên cần idempotency, trạng thái trung gian, callback/webhook xác minh, retry hoặc cơ chế đối soát phù hợp.

Đây cũng là ví dụ cho thấy **hậu điều kiện không nhất thiết luôn đồng nghĩa với một cập nhật cuối cùng ngay lập tức**. Đặc tả phải mô tả đúng điều đã được cam kết tại thời điểm response, tránh báo REFUNDED khi mới chỉ gửi lệnh ra gateway.

## Ghi nhớ

**Một use case tốt là một hợp đồng nghiệp vụ có thể kiểm thử:** input mô tả ý định và ngữ cảnh tin cậy; output diễn đạt thành công hay từ chối; tiền điều kiện và bất biến quyết định khi nào được thực hiện; hậu điều kiện nêu rõ trạng thái phải được bảo đảm; luồng thay thế và ngoại lệ cho biết hệ thống xử lý thế nào khi điều kiện không thỏa. Trong Clean Architecture, entity/domain policy giữ quy tắc, use case điều phối, port khai báo năng lực, adapter xử lý HTTP/database/framework và composition root nối các phụ thuộc theo **Dependency Rule**. Làm rõ cả đồng thời, timeout và idempotency để hợp đồng đúng không chỉ trong happy path mà cả trong vận hành thực tế.
