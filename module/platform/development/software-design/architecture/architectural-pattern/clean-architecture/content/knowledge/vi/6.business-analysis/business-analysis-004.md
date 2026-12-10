# Tìm quy tắc bất biến, trạng thái hợp lệ và các chuyển đổi được phép

## 1. Từ yêu cầu nghiệp vụ đến một mô hình có thể kiểm chứng

Trong một nền tảng học tập, yêu cầu “người học có thể đăng ký khóa học” thoạt nhìn rất đơn giản. Nhưng hệ thống cần trả lời thêm nhiều câu hỏi:

- Khóa học ở trạng thái nào mới cho phép đăng ký?
- Một người học đã gửi đăng ký thì có được gửi lần nữa không?
- Ai có quyền phê duyệt hoặc từ chối đăng ký?
- Đăng ký đang chờ duyệt có được hủy không? Đăng ký đã hoàn thành thì sao?
- Khi nào được ghi nhận “đã hoàn thành”? Cần bằng chứng gì?
- Nếu hai yêu cầu phê duyệt và hủy đến cùng lúc, kết quả cuối cùng được bảo đảm ra sao?

Đây là công việc **phân tích nghiệp vụ** trước khi quyết định controller, bảng dữ liệu hoặc framework. Trong Clean Architecture, những kết quả phân tích ấy trở thành **quy tắc miền (domain rules)**, **bất biến (invariants)**, **trạng thái hợp lệ (valid states)** và **chuyển đổi được phép (allowed transitions)**. Các use case điều phối việc thực hiện; adapter thực hiện I/O; composition root lắp ghép các dependency theo **Dependency Rule**.

Bài học này tập trung vào phương pháp tìm và diễn đạt quy tắc sao cho:

1. Có thể xác định rõ một trạng thái nghiệp vụ nào là hợp lệ.
2. Mỗi hành động có điều kiện tiên quyết, kết quả và lỗi xác định.
3. Hành vi sai bị ngăn ngay tại nơi sở hữu quy tắc.
4. Có thể kiểm thử mà không cần chạy giao diện, cơ sở dữ liệu hay framework.
5. Những bất biến liên quan nhiều bản ghi vẫn được bảo vệ khi có yêu cầu đồng thời.

Trong bài, ví dụ xuyên suốt là **quy trình đăng ký khóa học có phê duyệt**. Đây là một mô hình minh họa; khi triển khai thật phải xác minh các điều kiện với người hiểu nghiệp vụ của sản phẩm.

## 2. Phân biệt bốn khái niệm cốt lõi

### 2.1. Quy tắc nghiệp vụ (business rule)

**Quy tắc nghiệp vụ** diễn đạt điều tổ chức hoặc sản phẩm yêu cầu hệ thống phải tuân theo.

Ví dụ:

> Chỉ quản trị viên phụ trách khóa học mới có quyền phê duyệt đăng ký đang chờ xử lý.

Một quy tắc thường nêu **đối tượng**, **điều kiện**, **hành động** và **kết quả**. Có quy tắc thuộc một entity; cũng có quy tắc cần nhiều nguồn dữ liệu hoặc phải được kiểm tra ở use case trước khi gọi domain.

### 2.2. Bất biến (invariant)

**Bất biến** là một điều kiện phải luôn đúng tại những thời điểm mà mô hình cam kết trạng thái nghiệp vụ hợp lệ. Trong thiết kế entity/aggregate, ta thường yêu cầu bất biến đúng **trước và sau mọi thao tác nghiệp vụ công khai**, đặc biệt ở trạng thái đã commit.

Ví dụ:

- Một đăng ký chỉ có **một** trạng thái trong tập trạng thái được định nghĩa.
- Đăng ký ở trạng thái `COMPLETED` phải có thông tin xác nhận hoàn thành hợp lệ.
- Không được có hai đăng ký cho cùng một cặp người học–khóa học, **nếu đó thực sự là chính sách được xác nhận**.

Bất biến không đồng nghĩa với “một dữ liệu không bao giờ được thay đổi”. Trạng thái đăng ký có thể chuyển từ `PENDING` sang `ACTIVE`; **điều kiện bảo đảm tính hợp lệ** mới là thứ phải được duy trì.

### 2.3. Trạng thái hợp lệ (valid state)

**Trạng thái hợp lệ** là một cấu hình dữ liệu mà mô hình chấp nhận, đáp ứng các bất biến tương ứng.

Ví dụ, với một đăng ký:

- `PENDING`: đã gửi và đang chờ quyết định.
- `ACTIVE`: đã được chấp thuận và có hiệu lực.
- `REJECTED`: đã bị từ chối.
- `CANCELLED`: đã hủy.
- `COMPLETED`: đã hoàn thành đủ điều kiện.

Tập giá trị trạng thái hợp lệ chỉ là bước đầu. Còn phải biết **những trường dữ liệu nào phải đi kèm từng trạng thái**: nếu `COMPLETED` mà không có mốc xác nhận hoàn thành, mô hình có thể mâu thuẫn dù giá trị `status` thuộc enum hợp lệ.

### 2.4. Chuyển đổi trạng thái (state transition)

**Chuyển đổi trạng thái** diễn tả một hành động được phép đưa entity từ trạng thái hiện tại sang trạng thái đích **khi các điều kiện bảo vệ (guards) được thỏa mãn**.

Ví dụ:

`PENDING --approve--> ACTIVE`

Chuyển đổi này chỉ được phép nếu đăng ký thực sự đang chờ duyệt, người yêu cầu có thẩm quyền, và các điều kiện bổ sung của nghiệp vụ đã được thỏa mãn.

Một chuyển đổi thường có:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Trạng thái nguồn** | Entity đang ở đâu? | `PENDING` |
| **Lệnh/hành động (command)** | Ai yêu cầu làm gì? | `ApproveEnrollment` |
| **Guard** | Những điều kiện nào phải đúng? | Chỉ `PENDING`; người duyệt có quyền |
| **Trạng thái đích** | Entity trở thành gì? | `ACTIVE` |
| **Dữ liệu cập nhật** | Trường nào được ghi? | `approvedBy`, `approvedAt` nếu chính sách yêu cầu |
| **Sự kiện miền** | Sự thật nào đã xảy ra? | `EnrollmentApproved` |
| **Lỗi khi không hợp lệ** | Phản hồi thế nào? | `INVALID_TRANSITION` hoặc `NOT_AUTHORIZED` |

**Chuyển đổi có guard** khác với sửa trực tiếp một cột trạng thái: nó thể hiện **ý nghĩa và các điều kiện nghiệp vụ** của việc thay đổi.

## 3. Bất biến, guard và quy tắc giữa các đối tượng khác nhau thế nào?

Không phải quy tắc nào cũng nên viết thành một điều kiện trong method `setStatus`.

| Nhóm quy tắc | Câu hỏi | Ví dụ | Nơi thường kiểm tra |
| --- | --- | --- | --- |
| **Bất biến cấu trúc** | Đối tượng nào được xem là hợp lệ? | ID không rỗng; `COMPLETED` có `completedAt` | Constructor/factory, entity hoặc value object |
| **Bất biến vòng đời** | Trạng thái nào được phép xuất hiện? | Không thể trở lại `PENDING` sau khi `REJECTED` | Entity/domain policy |
| **Guard của chuyển đổi** | Lệnh cụ thể có được thực hiện lúc này không? | Chỉ `PENDING` mới được `approve()` | Method nghiệp vụ của entity |
| **Chính sách phụ thuộc dữ kiện** | Có cần các thông tin bên ngoài entity không? | Đủ số bài học đã hoàn tất mới được hoàn thành | Domain policy trên dữ kiện được cung cấp |
| **Bất biến liên bản ghi** | Nhiều bản ghi có phải thỏa một ràng buộc chung không? | Không có hai đăng ký cho cùng người học và khóa học | Use case + hợp đồng port + transaction/constraint trong adapter |
| **Quy tắc thời gian** | Điều kiện đúng tại thời điểm nào? | Đóng đăng ký sau hạn chót | Domain nhận thời điểm làm input; use case cung cấp dữ kiện |
| **Phân quyền** | Ai được thực hiện hành động? | Người phê duyệt phải có quyền với khóa học | Authentication ở adapter; authorization policy ở application/domain tùy ngữ nghĩa |

Ví dụ “khóa học phải đang mở **tại lúc gửi yêu cầu**” là một **guard tại thời điểm tạo đăng ký**. Không được vô tình biến nó thành bất biến “mọi đăng ký đang tồn tại đều phải gắn với khóa học đang mở”: khóa học có thể đóng **sau khi** đã có các lượt đăng ký hợp lệ.

Tương tự, “chỉ được hoàn thành khi đạt yêu cầu” cần xác định **bằng chứng hoàn thành được kiểm tra ở thời điểm chuyển đổi nào** và có phải lưu lại bằng chứng đó để kiểm toán hay không.

## 4. Quy trình khai thác quy tắc từ người hiểu nghiệp vụ

Một yêu cầu có thể được viết bằng ngôn ngữ giao diện: “Hiện nút Phê duyệt khi cần”. Để tìm bất biến, cần hỏi sâu hơn về điều kiện và hành vi thực.

### Bước 1 — Xác định mục tiêu, tác nhân và ngôn ngữ miền

Liệt kê các mục tiêu cụ thể: gửi đăng ký, phê duyệt, từ chối, hủy, ghi nhận hoàn thành. Xác định ai thực hiện từng việc: người học, người quản trị khóa học, hệ thống tự động.

Thống nhất thuật ngữ:

- **Khóa học** là sản phẩm được đăng ký.
- **Đăng ký (Enrollment)** là quan hệ nghiệp vụ giữa một người học và một khóa học.
- **Phê duyệt** là quyết định làm đăng ký có hiệu lực.
- **Hoàn thành** là kết quả sau khi đủ các điều kiện học tập.

Nếu các bên dùng “ghi danh” và “đăng ký” để chỉ hai quy trình khác nhau, phải ghi rõ khác biệt ấy. Không đặt hai hành vi khác nhau chung một tên `update()` chỉ vì chúng sửa cùng bảng.

### Bước 2 — Thu thập câu chuyện và các sự kiện đã xảy ra

Hỏi về các tình huống cụ thể: “Lần gần nhất một đăng ký bị từ chối là vì sao?”, “Điều gì xảy ra khi người học hủy sau khi được duyệt?”, “Có trường hợp nào cần làm lại sau khi hoàn thành không?”.

Có thể dùng bảng sự kiện đơn giản để ghi lại:

| Sự kiện nghiệp vụ | Điều gì xảy ra trước đó? | Quy tắc ứng viên |
| --- | --- | --- |
| `EnrollmentSubmitted` | Người học gửi yêu cầu | Yêu cầu đủ dữ kiện, khóa học nhận đăng ký |
| `EnrollmentApproved` | Người có quyền phê duyệt | Trước đó phải `PENDING` |
| `EnrollmentRejected` | Yêu cầu bị từ chối | Chỉ áp dụng khi đang chờ; có thể cần lý do |
| `EnrollmentCancelled` | Người học hoặc quản trị hủy | Những trạng thái nào được hủy? |
| `EnrollmentCompleted` | Đạt yêu cầu học tập | Phải `ACTIVE` và có bằng chứng đủ điều kiện |

**Sự kiện** mô tả điều đã xảy ra; **lệnh (command)** mô tả yêu cầu làm điều gì đó. Không nên gọi `EnrollmentApproved` là lệnh nếu thực chất ta đang yêu cầu hệ thống xét duyệt.

### Bước 3 — Viết mỗi quy tắc thành một câu kiểm chứng được

Mẫu hữu ích:

> Khi [đối tượng ở trạng thái/điều kiện X], nếu [điều kiện bổ sung Y], thì [hành động Z] được phép/bị từ chối và hệ thống phải bảo đảm [kết quả W].

Ví dụ:

> Khi đăng ký ở trạng thái `PENDING`, nếu người thực hiện được phân quyền phê duyệt khóa học, thì lệnh phê duyệt chuyển đăng ký sang `ACTIVE` và ghi nhận người phê duyệt.

Từ câu này có thể sinh test cho cả nhánh được phép và nhánh bị từ chối.

### Bước 4 — Đặt câu hỏi về ngoại lệ, thời gian và cạnh tranh

Các câu hỏi thường giúp tìm quy tắc chưa được nói thành lời:

- Nếu cùng một lệnh được gửi hai lần thì sao?
- Nếu hai người đồng thời sửa một đăng ký thì sao?
- Có khoảng thời gian nào được phép hủy mà sau đó không được hủy?
- Nếu dữ liệu đầu vào thiếu hoặc đến từ phiên bản cũ thì sao?
- Nếu khóa học đóng ngay khi người học gửi yêu cầu thì thời điểm nào quyết định?
- Nếu cần phục hồi một đăng ký đã bị hủy thì đó là **lệnh mới**, hay phải tạo **đăng ký mới**?
- Có ngoại lệ nào cho quản trị viên? Ngoại lệ được ghi nhận và kiểm toán thế nào?
- Khi một thao tác lỗi giữa chừng, trạng thái nào phải được giữ nguyên?

Không nên tự điền câu trả lời dựa trên sở thích kỹ thuật. Với câu chưa rõ, ghi nhận thành **quyết định nghiệp vụ đang cần xác minh**.

### Bước 5 — Gán mỗi quy tắc cho nơi chịu trách nhiệm

Sau khi phân tích, đánh dấu quy tắc ở cấp:

- **Entity/value object**: tự bảo vệ dữ liệu và chuyển trạng thái của đối tượng.
- **Domain policy**: quyết định trên nhiều dữ kiện nghiệp vụ.
- **Use case**: tải dữ liệu, xác minh điều kiện ở cấp quy trình, gọi domain và lưu kết quả qua port.
- **Adapter/database**: hiện thực giao dịch, constraint và tương tác hệ thống thật.
- **Controller/presenter**: kiểm tra hình dạng request, ánh xạ kết quả hoặc lỗi sang HTTP/CLI.

Cùng một bất biến có thể cần **biểu diễn bằng chính sách miền** và **được củng cố bằng cơ chế lưu trữ**. Việc database có unique constraint không thay thế câu mô tả quy tắc nghiệp vụ; ngược lại, một câu mô tả đúng nhưng thao tác ghi có race condition cũng chưa bảo đảm hệ thống đúng.

## 5. Bảng quy tắc cho ví dụ đăng ký khóa học

Giả sử buổi phân tích nghiệp vụ đã xác nhận các quy tắc minh họa sau:

| ID | Quy tắc | Phạm vi | Trường hợp cần kiểm thử |
| --- | --- | --- | --- |
| R-01 | Đăng ký mới phải có mã người học và mã khóa học hợp lệ | Bất biến entity/value object | Mã rỗng bị từ chối |
| R-02 | Đăng ký mới bắt đầu ở `PENDING` | Khởi tạo entity | Factory trả đúng trạng thái |
| R-03 | Chỉ `PENDING` được phê duyệt thành `ACTIVE` | Chuyển trạng thái | Phê duyệt `REJECTED` bị từ chối |
| R-04 | Chỉ `PENDING` được từ chối thành `REJECTED` | Chuyển trạng thái | Từ chối `ACTIVE` bị từ chối |
| R-05 | `PENDING` và `ACTIVE` có thể bị hủy thành `CANCELLED` | Chuyển trạng thái | Không hủy `COMPLETED` |
| R-06 | Chỉ `ACTIVE` và đã đủ yêu cầu mới thành `COMPLETED` | Guard + bất biến | Chưa đủ yêu cầu không hoàn thành |
| R-07 | `COMPLETED` phải có thời điểm hoàn thành | Bất biến entity | Snapshot hoàn thành thiếu mốc bị từ chối |
| R-08 | Mỗi cặp người học–khóa học chỉ có **một bản ghi đăng ký** | Liên bản ghi | Hai yêu cầu đồng thời không tạo trùng |
| R-09 | Khi khóa học không nhận đăng ký, lệnh gửi mới bị từ chối | Guard theo thời điểm | Khóa học đóng trước thời điểm chấp nhận |
| R-10 | Chỉ tác nhân có quyền mới được phê duyệt/từ chối | Phân quyền | Người không có quyền không thay đổi trạng thái |

**Phạm vi R-08 là một quyết định cần xác nhận:** nếu sản phẩm cho phép đăng ký lại sau khi bị hủy/từ chối, quy tắc phải được viết lại, ví dụ “chỉ có một đăng ký đang hoạt động cho mỗi cặp” hoặc “mỗi lần đăng ký là một attempt riêng”. Hợp đồng lưu trữ và unique index sẽ khác. Không nên suy ra quyền đăng ký lại từ enum trạng thái.

**Phạm vi R-09 cũng cần chốt thời điểm kiểm tra:** trước khi yêu cầu được nhận, lúc transaction lưu, hay tại một thời điểm nghiệp vụ đã thống nhất. Kiểm tra trước rồi ghi sau có thể gây khác biệt nếu khóa học bị đóng đồng thời.

Bảng quy tắc nên được trao đổi lại với chuyên gia nghiệp vụ trước khi trở thành code. Tên ID giúp nối yêu cầu với domain method, test và phần kiểm toán thay đổi.

## 6. Xây bảng trạng thái và chuyển đổi được phép

### 6.1. Định nghĩa trạng thái

Với mô hình minh họa:

| Trạng thái | Ý nghĩa | Còn có hành động nào? |
| --- | --- | --- |
| `PENDING` | Đã gửi, đang chờ xét duyệt | Phê duyệt, từ chối, hủy |
| `ACTIVE` | Đã được chấp thuận, có hiệu lực | Hoàn thành, hủy |
| `REJECTED` | Bị từ chối | Không có chuyển đổi trong phiên bản quy tắc này |
| `CANCELLED` | Bị hủy | Không có chuyển đổi trong phiên bản quy tắc này |
| `COMPLETED` | Hoàn thành đủ điều kiện | Không có chuyển đổi trong phiên bản quy tắc này |

`REJECTED`, `CANCELLED` và `COMPLETED` là **trạng thái kết thúc** trong mô hình này. Một sản phẩm khác có thể cho khôi phục hoặc đăng ký lại; khi đó phải thiết kế một chuyển đổi có tên, guard và lịch sử rõ ràng, không sửa trạng thái tùy ý.

### 6.2. Ma trận chuyển đổi

| Trạng thái nguồn | Lệnh | Guard nghiệp vụ | Trạng thái đích | Khi guard không thỏa |
| --- | --- | --- | --- | --- |
| Chưa tồn tại | `SubmitEnrollment` | Dữ liệu hợp lệ; khóa học cho đăng ký; không trùng | `PENDING` | Từ chối tạo |
| `PENDING` | `ApproveEnrollment` | Người duyệt có quyền | `ACTIVE` | Không đổi trạng thái |
| `PENDING` | `RejectEnrollment` | Người duyệt có quyền; lý do hợp lệ nếu bắt buộc | `REJECTED` | Không đổi trạng thái |
| `PENDING` | `CancelEnrollment` | Chủ thể có quyền hủy | `CANCELLED` | Không đổi trạng thái |
| `ACTIVE` | `CancelEnrollment` | Chủ thể có quyền; trong thời hạn nếu áp dụng | `CANCELLED` | Không đổi trạng thái |
| `ACTIVE` | `CompleteEnrollment` | Đã đủ điều kiện hoàn thành | `COMPLETED` | Không đổi trạng thái |

**Mọi ô không có trong bảng đều bị từ chối** theo phiên bản chính sách đã chọn. Chính sách mặc định từ chối dễ kiểm tra hơn cách cho phép mọi cập nhật trạng thái rồi dần bổ sung ngoại lệ.

### 6.3. Biểu đồ trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: SubmitEnrollment [hợp lệ]
    PENDING --> ACTIVE: ApproveEnrollment [được quyền]
    PENDING --> REJECTED: RejectEnrollment [được quyền]
    PENDING --> CANCELLED: CancelEnrollment [được quyền]
    ACTIVE --> CANCELLED: CancelEnrollment [được quyền]
    ACTIVE --> COMPLETED: CompleteEnrollment [đủ điều kiện]
    REJECTED --> [*]
    CANCELLED --> [*]
    COMPLETED --> [*]
~~~

Sơ đồ cho biết **chuyển đổi nào có mặt** trong mô hình, nhưng không diễn đạt đầy đủ logic guard như phân quyền, điều kiện hoàn thành hay bảo đảm ghi đồng thời. Vì vậy, sơ đồ phải đi cùng ma trận và ví dụ kiểm thử; không nên xem các mũi tên là đặc tả duy nhất.

### 6.4. Phát hiện chuyển đổi thiếu hoặc mâu thuẫn

Khi review bảng chuyển đổi, hỏi:

1. Có trạng thái nào không có đường đi tới hoặc đi ra nhưng nghiệp vụ vẫn cần không?
2. Một lệnh có hai trạng thái đích mà không nêu điều kiện phân biệt không?
3. Có thể thực hiện một lệnh trên trạng thái kết thúc không?
4. Khi lệnh thất bại, entity có giữ nguyên trạng thái không?
5. Có trường hợp **lệnh lặp** không? Lần gọi thứ hai nên báo lỗi hay trả cùng kết quả?
6. Sau khi thay đổi trạng thái có phải lưu audit/event không?
7. Quy tắc liên bản ghi có được bảo đảm trong transaction không?

**Lặp lệnh** và **lặp message** không đồng nhất. Ví dụ, nếu API nhận lại cùng một idempotency key do retry, có thể trả kết quả đã ghi trước đó. Điều đó không bắt entity phải cho phép `approve()` hai lần khi đã ở `ACTIVE`.

## 7. Thiết kế entity bảo vệ bất biến thay vì cho sửa trạng thái tự do

Một thiết kế dễ mắc lỗi:

~~~typescript
type EnrollmentStatus =
  | "PENDING"
  | "ACTIVE"
  | "REJECTED"
  | "CANCELLED"
  | "COMPLETED";

type EnrollmentRecord = {
  studentId: string;
  courseId: string;
  status: EnrollmentStatus;
  completedAtMs: number | null;
};

// Không an toàn: mọi caller có thể đổi trạng thái tùy ý.
const enrollment: EnrollmentRecord = /* dữ liệu đã tải */ {} as EnrollmentRecord;
enrollment.status = "COMPLETED";
// completedAtMs vẫn null => trạng thái mâu thuẫn.
~~~

Đoạn trên có enum hợp lệ nhưng **không bảo vệ mối quan hệ giữa các trường**. Một cách tốt hơn là đưa chuyển đổi vào hành vi có tên và giới hạn khả năng sửa trực tiếp.

### 7.1. Entity minh họa bằng TypeScript

~~~typescript
// domain/enrollment.ts
export type EnrollmentStatus =
  | "PENDING"
  | "ACTIVE"
  | "REJECTED"
  | "CANCELLED"
  | "COMPLETED";

export type EnrollmentSnapshot = {
  id: string;
  studentId: string;
  courseId: string;
  status: EnrollmentStatus;
  completedAtMs: number | null;
};

export class DomainRuleViolation extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "DomainRuleViolation";
  }
}

export class Enrollment {
  private constructor(
    public readonly id: string,
    public readonly studentId: string,
    public readonly courseId: string,
    private currentStatus: EnrollmentStatus,
    private completionTimeMs: number | null
  ) {
    if (!id.trim() || !studentId.trim() || !courseId.trim()) {
      throw new DomainRuleViolation("INVALID_ENROLLMENT_IDENTITY");
    }

    const validStatuses: readonly string[] = [
      "PENDING", "ACTIVE", "REJECTED", "CANCELLED", "COMPLETED"
    ];
    if (!validStatuses.includes(currentStatus)) {
      throw new DomainRuleViolation("INVALID_ENROLLMENT_STATUS");
    }

    if (
      (currentStatus === "COMPLETED") !== (completionTimeMs !== null)
    ) {
      throw new DomainRuleViolation("INCONSISTENT_COMPLETION_STATE");
    }
    if (completionTimeMs !== null && !Number.isFinite(completionTimeMs)) {
      throw new DomainRuleViolation("INVALID_COMPLETION_TIME");
    }
  }

  static submit(id: string, studentId: string, courseId: string): Enrollment {
    return new Enrollment(id, studentId, courseId, "PENDING", null);
  }

  static restore(snapshot: EnrollmentSnapshot): Enrollment {
    return new Enrollment(
      snapshot.id,
      snapshot.studentId,
      snapshot.courseId,
      snapshot.status,
      snapshot.completedAtMs
    );
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  approve(): void {
    this.requireStatus("PENDING", "APPROVE");
    this.currentStatus = "ACTIVE";
  }

  reject(): void {
    this.requireStatus("PENDING", "REJECT");
    this.currentStatus = "REJECTED";
  }

  cancel(): void {
    if (this.currentStatus !== "PENDING" && this.currentStatus !== "ACTIVE") {
      throw new DomainRuleViolation("CANCEL_NOT_ALLOWED");
    }
    this.currentStatus = "CANCELLED";
  }

  complete(requirementsMet: boolean, completedAtMs: number): void {
    this.requireStatus("ACTIVE", "COMPLETE");

    if (!requirementsMet) {
      throw new DomainRuleViolation("COMPLETION_REQUIREMENTS_NOT_MET");
    }
    if (!Number.isFinite(completedAtMs)) {
      throw new DomainRuleViolation("INVALID_COMPLETION_TIME");
    }

    this.currentStatus = "COMPLETED";
    this.completionTimeMs = completedAtMs;
  }

  snapshot(): EnrollmentSnapshot {
    return {
      id: this.id,
      studentId: this.studentId,
      courseId: this.courseId,
      status: this.currentStatus,
      completedAtMs: this.completionTimeMs
    };
  }

  private requireStatus(expected: EnrollmentStatus, action: string): void {
    if (this.currentStatus !== expected) {
      throw new DomainRuleViolation("INVALID_TRANSITION_" + action);
    }
  }
}
~~~

Ví dụ trên cố ý thu gọn để thấy các nguyên tắc:

- **Factory `submit()`** tạo đúng trạng thái khởi đầu `PENDING`.
- **Constructor riêng tư** chỉ được sử dụng qua factory hoặc `restore()`; không có setter `status` công khai.
- **`approve()`, `reject()`, `cancel()`, `complete()`** thể hiện hành động nghiệp vụ và guard tương ứng.
- **`complete()`** chỉ thay đổi trạng thái sau khi kiểm tra điều kiện; nếu lỗi, entity vẫn ở `ACTIVE`.
- **`restore()`** kiểm tra dữ liệu đã tải có tạo ra trạng thái hợp lệ hay không.
- **`snapshot()`** trả dữ liệu thuần cho adapter chuyển thành persistence model, không trả đối tượng ORM.

Đoạn code giữ đúng hai bất biến: trạng thái thuộc danh sách hợp lệ; `COMPLETED` có `completedAtMs` hữu hạn còn những trạng thái khác không có thời điểm hoàn thành. Chính sách thực tế có thể cần thêm thông tin: bằng chứng hoàn thành, lý do từ chối, người phê duyệt, thời điểm hủy hoặc lịch sử chuyển đổi. Khi các trường này là yêu cầu nghiệp vụ, bổ sung chúng vào mô hình và bất biến tương ứng.

**Giới hạn của ví dụ:** tham số `requirementsMet` là dữ kiện đã được xác minh, không phải giá trị boolean tùy ý từ HTTP request. Use case/domain policy phải đánh giá điều kiện hoàn thành dựa trên dữ liệu đáng tin cậy. Nếu chỉ tin vào `request.body.requirementsMet`, người dùng có thể tự tuyên bố mình hoàn thành.

### 7.2. Vì sao tránh `setStatus()` công khai?

Một setter chung khiến bất kỳ caller nào cũng có thể đưa entity từ `PENDING` thẳng đến `COMPLETED` hoặc quay lại từ `REJECTED` sang `ACTIVE` mà không áp dụng guard. Khi các thao tác được đặt tên theo nghiệp vụ, caller phải **nêu rõ ý định** và domain có một điểm nhất quán để bảo vệ quy tắc.

Tuy nhiên, không phải mọi domain đều cần mutable class. Với phong cách bất biến, mỗi command có thể trả về một entity mới hoặc một giá trị `Result`. Điều quan trọng là không tạo ra trạng thái sai, không phải phải dùng setter hay exception theo đúng một khuôn mẫu.

## 8. Đặt quy tắc thời gian vào đâu?

Giả sử đăng ký chỉ được tạo trước hạn `enrollmentCloseAtMs` và chỉ với khóa học `PUBLISHED`. Đây là quy tắc của nghiệp vụ, nhưng nó cần biết **thời điểm hiện tại**.

Không nên để entity tự gọi `Date.now()` nếu cần kiểm thử ranh giới thời gian một cách xác định. Use case có thể lấy đồng hồ qua một port và truyền giá trị vào domain policy:

~~~typescript
// domain/course.ts
export class Course {
  constructor(
    public readonly id: string,
    private readonly status: "DRAFT" | "PUBLISHED" | "ARCHIVED",
    private readonly enrollmentCloseAtMs: number
  ) {}

  ensureAcceptingEnrollmentsAt(nowMs: number): void {
    if (!Number.isFinite(nowMs)) {
      throw new Error("INVALID_TIME");
    }

    if (this.status !== "PUBLISHED") {
      throw new Error("COURSE_NOT_PUBLISHED");
    }

    // Quy ước được xác nhận: đúng hạn chót vẫn được đăng ký.
    if (nowMs > this.enrollmentCloseAtMs) {
      throw new Error("ENROLLMENT_CLOSED");
    }
  }
}

// application/clock.ts
export interface Clock {
  nowMs(): number;
}

// use case có thể gọi:
course.ensureAcceptingEnrollmentsAt(clock.nowMs());
~~~

Cần làm rõ các yếu tố nghiệp vụ sau:

- **Ranh giới thời gian:** chính xác tại hạn chót được phép hay không? Ví dụ này chọn “được phép”.
- **Múi giờ:** giá trị lưu nên chuẩn hóa thành một mốc thời gian rõ ràng; giao diện diễn giải múi giờ người dùng.
- **Thời điểm quyết định:** lấy lúc nhận request hay lúc commit? Với các cạnh tranh quan trọng, cần tính lại hoặc ràng buộc kết quả trong transaction.
- **Thay đổi quy định theo thời gian:** nếu chính sách áp dụng theo phiên bản hoặc thời điểm hiệu lực, domain cần mô hình hóa điều đó thay vì đọc một biến môi trường tùy ý.

Quy tắc như “đăng ký hợp lệ tại thời điểm tạo” khác với “khóa học phải tiếp tục mở mãi mãi”. Phân biệt hai câu này tránh tạo bất biến sai về mặt thời gian.

## 9. Quy tắc liên bản ghi và ranh giới nhất quán

Entity `Enrollment` có thể tự kiểm tra trạng thái của mình. Nhưng nó không thể tự biết liệu database đã có một đăng ký khác của cùng người học và khóa học chưa. Đây là **bất biến trải qua nhiều bản ghi**.

Có hai câu hỏi khác nhau:

1. **Ai định nghĩa quy tắc?** Domain/application phải mô tả rõ chính sách “một đăng ký cho mỗi cặp”.
2. **Ai thực thi nguyên tử?** Adapter lưu trữ phải dùng constraint/transaction/thao tác có semantics phù hợp.

### 9.1. Race condition khi chỉ kiểm tra rồi lưu

Giả sử hai request đồng thời:

~~~text
Request A: tìm đăng ký -> chưa thấy
Request B: tìm đăng ký -> chưa thấy
Request A: tạo đăng ký
Request B: tạo đăng ký
Kết quả: có thể có hai bản ghi nếu không có ràng buộc
~~~

Cả hai đều có thể vượt qua kiểm tra `exists` riêng lẻ. Dùng thêm một vòng `if` trong use case không giải quyết được race condition.

### 9.2. Thiết kế port nói rõ hành vi

~~~typescript
// application/enrollment-registration.ts
export type RegistrationResult =
  | { status: "created"; enrollmentId: string }
  | { status: "already-exists"; enrollmentId: string };

export interface EnrollmentRegistration {
  registerOnce(input: {
    enrollmentId: string;
    studentId: string;
    courseId: string;
  }): Promise<RegistrationResult>;
}
~~~

Adapter PostgreSQL có thể sử dụng unique constraint trên `(student_id, course_id)`, cùng một câu lệnh insert phù hợp và truy vấn để xác định ID hiện có. Điều thiết yếu là bảo đảm **hai request đồng thời không tạo hai bản ghi**, và trả kết quả nhất quán với port. Adapter MongoDB có thể dùng unique index và thao tác upsert an toàn tương ứng.

Nếu sản phẩm cho phép nhiều lần đăng ký nhưng chỉ một lượt ở trạng thái hoạt động, hãy xác định lại **cặp khóa và điều kiện duy nhất** trước khi chọn cơ chế lưu. Đổi constraint theo cảm tính có thể làm thay đổi chính sách nghiệp vụ mà không ai nhận ra.

### 9.3. Chuyển trạng thái đồng thời cần kiểm soát phiên bản

Giả sử hai người cùng tải `Enrollment` ở `PENDING`:

- Quản trị viên A phê duyệt, muốn lưu `ACTIVE`.
- Người học B hủy, muốn lưu `CANCELLED`.

Nếu cả hai tự ghi `UPDATE enrollments SET status = ...` mà không kiểm tra phiên bản, kết quả phụ thuộc vào thao tác ghi cuối, và hệ thống có thể báo thành công cho cả hai dù một quyết định đã bị ghi đè.

Một lựa chọn là **optimistic concurrency control**:

~~~sql
UPDATE enrollments
SET status = $1, version = version + 1
WHERE id = $2 AND version = $3;
~~~

Adapter kiểm tra số dòng được cập nhật:

- **1 dòng:** phiên bản mong đợi khớp, thao tác lưu thành công.
- **0 dòng:** bản ghi đã đổi hoặc không còn tồn tại; trả conflict thích hợp, không âm thầm ghi đè.

Cần có cột `version` và hợp đồng lưu thể hiện kỳ vọng này. Với hệ thống nhiều người sửa hoặc bất biến bao trùm nhiều đối tượng, có thể cần transaction, khóa dữ liệu hoặc thiết kế lại aggregate boundary.

**Phạm vi transaction** cũng là quyết định kiến trúc: việc tạo đăng ký, cập nhật số ghế và ghi một sự kiện cần phát có phải thành công cùng nhau không? Nếu có, các thay đổi liên quan cần một cơ chế nhất quán phù hợp. Transactional outbox là một lựa chọn để ghi sự kiện cần phát trong cùng transaction với dữ liệu nghiệp vụ rồi giao bất đồng bộ.

## 10. Kết nối domain với use case theo Dependency Rule

Một use case phê duyệt cần **tải** đăng ký, kiểm tra quyền, gọi chuyển đổi domain và **lưu** trạng thái mới. Domain không nên trực tiếp gọi PostgreSQL hay nhận đối tượng HTTP.

~~~mermaid
flowchart LR
    H["HTTP Controller<br/>Inbound adapter"] --> U["ApproveEnrollment<br/>Use case"]
    U --> D["Enrollment.approve()<br/>Domain entity"]
    U --> P["EnrollmentRepository<br/>Port ở application"]
    A["PostgresEnrollmentRepository<br/>Outbound adapter"] -.->|"implements"| P
    A --> DB[("Database")]
~~~

### 10.1. Use case với version check

~~~typescript
// application/approve-enrollment.ts
import { Enrollment } from "../domain/enrollment";

export interface EnrollmentRepository {
  load(id: string): Promise<
    | { entity: Enrollment; version: number }
    | null
  >;

  saveIfVersionMatches(
    entity: Enrollment,
    expectedVersion: number
  ): Promise<"saved" | "conflict">;
}

export class ApproveEnrollment {
  constructor(private readonly enrollments: EnrollmentRepository) {}

  async execute(enrollmentId: string): Promise<void> {
    const current = await this.enrollments.load(enrollmentId);
    if (!current) throw new Error("ENROLLMENT_NOT_FOUND");

    // Phân quyền đã được use case/policy phù hợp xác minh.
    current.entity.approve();

    const result = await this.enrollments.saveIfVersionMatches(
      current.entity,
      current.version
    );

    if (result === "conflict") {
      throw new Error("ENROLLMENT_CHANGED_CONCURRENTLY");
    }
  }
}
~~~

Đây là **lược đồ điều phối**, giả định bước kiểm tra quyền đã được thực hiện trước khi gọi `approve()`. Trong hệ thống thực, use case phải xác minh actor, khóa học liên quan và chính sách phân quyền; không được coi comment là một biện pháp bảo vệ.

Port `EnrollmentRepository` thuộc vùng application, nơi tiêu thụ nó. `PostgresEnrollmentRepository` ở vòng ngoài phụ thuộc vào port, không có chiều import ngược từ use case sang adapter.

Lỗi `ENROLLMENT_CHANGED_CONCURRENTLY` có thể được controller chuyển thành HTTP 409 hoặc một kết quả phù hợp với kênh. Nếu muốn retry, use case phải **tải lại và đánh giá lại guard** trên trạng thái mới; không tự động phát lại thay đổi cũ mà không xem chính sách còn đúng hay không.

### 10.2. Không trộn các kiểu kiểm tra

Hãy phân biệt:

- **Kiểm tra request:** `enrollmentId` có đúng kiểu và định dạng từ HTTP không? Thuộc inbound adapter.
- **Authentication:** hệ thống biết tác nhân nào thực hiện? Thuộc cơ chế xác thực ở biên.
- **Authorization:** tác nhân có được thực hiện lệnh này với khóa học này? Thuộc application/domain policy trên dữ kiện tin cậy.
- **Kiểm tra chuyển trạng thái:** entity hiện đang `PENDING`? Thuộc domain.
- **Kiểm tra concurrency:** phiên bản bản ghi có khớp khi ghi? Được port yêu cầu và adapter/database bảo đảm.
- **Trình bày lỗi:** dùng status code hoặc thông điệp ngôn ngữ nào? Thuộc presenter/controller.

Một hành động chỉ đúng khi tất cả điều kiện cần thiết được áp dụng ở đúng ranh giới.

## 11. Kiểm thử bất biến và máy trạng thái

Không nên chỉ kiểm thử “đi từ `PENDING` sang `ACTIVE` thành công”. Phần quan trọng là các trạng thái **không được phép** và việc entity không bị sửa nửa chừng sau lỗi.

### 11.1. Unit test cho đường đi hợp lệ

~~~typescript
import { strict as assert } from "node:assert";
import { Enrollment } from "../domain/enrollment";

const enrollment = Enrollment.submit("enr-1", "student-7", "course-3");
assert.equal(enrollment.status, "PENDING");

enrollment.approve();
assert.equal(enrollment.status, "ACTIVE");

enrollment.complete(true, 1000);
assert.equal(enrollment.status, "COMPLETED");
assert.equal(enrollment.snapshot().completedAtMs, 1000);
~~~

Test này không cần HTTP hoặc database vì toàn bộ hành vi nằm trong domain.

### 11.2. Unit test chuyển đổi bị cấm và tính nguyên vẹn sau lỗi

~~~typescript
import { strict as assert } from "node:assert";
import {
  DomainRuleViolation,
  Enrollment
} from "../domain/enrollment";

const enrollment = Enrollment.submit("enr-2", "student-7", "course-3");

assert.throws(
  () => enrollment.complete(true, 1000),
  (error: unknown) =>
    error instanceof DomainRuleViolation &&
    error.code === "INVALID_TRANSITION_COMPLETE"
);
assert.equal(enrollment.status, "PENDING");

enrollment.approve();
assert.throws(
  () => enrollment.complete(false, 1000),
  (error: unknown) =>
    error instanceof DomainRuleViolation &&
    error.code === "COMPLETION_REQUIREMENTS_NOT_MET"
);
assert.equal(enrollment.status, "ACTIVE");
assert.equal(enrollment.snapshot().completedAtMs, null);
~~~

Những assertion cuối chứng minh hành động bị từ chối **không làm thay đổi trạng thái một phần**.

### 11.3. Kiểm tra hàng loạt chuyển đổi

Có thể xây một **bảng test** dựa trên ma trận trạng thái:

| Trạng thái ban đầu | `approve` | `reject` | `cancel` | `complete(true)` |
| --- | --- | --- | --- | --- |
| `PENDING` | Cho phép | Cho phép | Cho phép | Từ chối |
| `ACTIVE` | Từ chối | Từ chối | Cho phép | Cho phép |
| `REJECTED` | Từ chối | Từ chối | Từ chối | Từ chối |
| `CANCELLED` | Từ chối | Từ chối | Từ chối | Từ chối |
| `COMPLETED` | Từ chối | Từ chối | Từ chối | Từ chối |

Để kiểm tra mỗi ô, hãy tạo một entity **mới** ở trạng thái phù hợp; đừng tái sử dụng đối tượng đã bị một test khác thay đổi. Nếu có property-based testing, có thể tạo chuỗi lệnh ngẫu nhiên và xác nhận **mọi trạng thái sau thao tác thành công** luôn thỏa bất biến, còn thao tác lỗi không làm mất dữ liệu.

### 11.4. Kiểm thử theo lớp

| Loại test | Điều gì được chứng minh? | Ví dụ |
| --- | --- | --- |
| Domain unit test | Guard, chuyển đổi, bất biến của entity | Không thể hoàn thành từ `PENDING` |
| Use case test với fake port | Điều phối và áp dụng policy | Không gọi `save` nếu domain từ chối |
| Integration test | Transaction, unique constraint, version check | Hai yêu cầu tạo cùng cặp chỉ sinh một bản ghi |
| Contract test | Adapter tuân thủ output/error của port | `saveIfVersionMatches` trả conflict khi version cũ |
| Architecture test | Dependency Rule được bảo vệ | Domain/application không import ORM/HTTP adapter |
| Acceptance test | Quy tắc phản ánh tình huống thực của người dùng | Người không có quyền không thể phê duyệt |

Một test với fake repository không thể chứng minh database xử lý race condition; một integration test ghi thành công cũng không chứng minh đầy đủ ý nghĩa chuyển trạng thái nếu thiếu các trường hợp bị từ chối.

## 12. Quyết định ranh giới aggregate và phạm vi bất biến

Một **aggregate** thường được hiểu là một nhóm đối tượng cần được thay đổi như một đơn vị nhất quán, có **aggregate root** bảo vệ các bất biến bên trong ranh giới đó. Đây là một công cụ thiết kế hữu ích khi áp dụng các ý tưởng của DDD trong Clean Architecture, nhưng không phải mọi ứng dụng phải đưa mọi đối tượng vào aggregate phức tạp.

Với ví dụ đăng ký khóa học:

- `Enrollment` tự bảo vệ chuyển đổi trạng thái của một đăng ký.
- Chính sách “không có hai đăng ký cho cùng cặp” liên quan đến **nhiều bản ghi đăng ký**, cần mức nhất quán đủ mạnh ở nơi lưu.
- Chính sách “không nhận quá số ghế” liên quan đến nhiều đăng ký và sức chứa khóa học, có thể cần một **SeatReservation** riêng hoặc thao tác đặt chỗ nguyên tử.
- Kiểm tra tiến độ hoàn thành có thể cần dữ liệu từ `LearningProgress`, nhưng không nên bắt `Enrollment` tự truy vấn mọi service.

Một aggregate quá lớn có thể tạo contention và buộc nhiều thao tác không liên quan phải chờ nhau. Aggregate quá nhỏ lại có thể không bảo đảm được bất biến cần tính nguyên tử. Hãy quyết định ranh giới theo **quy tắc cần nhất quán**, chứ không theo số lượng bảng hoặc thư mục.

### Ví dụ: bất biến sức chứa

Giả sử khóa học có giới hạn 100 chỗ. Quy tắc nghiệp vụ là:

> Sau mỗi lần đăng ký được chấp nhận, số chỗ đã cấp không được vượt quá sức chứa.

Nếu hai giao dịch cùng đọc `seatsUsed = 99` rồi đều tăng thêm một, kết quả có thể vượt 100 nếu không có kiểm soát đồng thời. Domain policy có thể xác định điều kiện `seatsUsed < capacity`, nhưng adapter phải bảo đảm thao tác cấp ghế **nguyên tử**, chẳng hạn conditional update có kiểm tra số chỗ hoặc một transaction với khóa phù hợp.

Không thể chỉ thêm `if (seatsUsed < capacity)` trong controller và coi bất biến đã được bảo vệ.

## 13. Từ quy tắc nghiệp vụ đến thiết kế dữ liệu và thông điệp

Bất biến và trạng thái là ngôn ngữ của miền, nhưng cuối cùng cần được biểu diễn trên persistence và giao tiếp ở biên.

### 13.1. Lưu trữ không phải chủ sở hữu ý nghĩa nghiệp vụ

Một bảng có cột `status VARCHAR` và constraint chỉ cho phép năm giá trị là cần thiết nhưng chưa đủ. Nó không ngăn được việc cập nhật thẳng từ `PENDING` sang `COMPLETED` nếu không có quy tắc chuyển đổi tại nơi thực hiện lệnh.

Ngược lại, entity có guard đúng mà adapter lưu dữ liệu không nguyên tử cũng có thể tạo ra trạng thái sai. Hai lớp bảo đảm các khía cạnh khác nhau:

- **Domain** diễn đạt ý nghĩa và ngăn các chuyển đổi bị cấm.
- **Persistence** thực hiện các constraint và bảo đảm nhất quán khi ghi dữ liệu.

### 13.2. Domain event ghi nhận điều đã xảy ra

Khi `approve()` thành công, có thể phát ra một sự kiện miền `EnrollmentApproved`. Event phải phản ánh **một sự thật đã xảy ra**, không phải thay thế việc thực hiện guard. Nếu cần thông báo cho hệ thống email, báo cáo hoặc tích hợp bên ngoài, application có thể ghi event cần phát qua outbox để không mất sự kiện giữa commit và publish.

~~~json
{
  "eventType": "EnrollmentApproved",
  "version": 1,
  "eventId": "evt-204",
  "data": {
    "enrollmentId": "enr-2",
    "courseId": "course-3"
  }
}
~~~

Message dành cho tích hợp nên có schema ổn định/version hóa, không mang nguyên ORM model. Event có thể được gửi lại; consumer cần cơ chế xử lý lặp an toàn nếu tạo tác dụng phụ.

### 13.3. Một command có thể có nhiều kết quả hợp lệ

Ví dụ lệnh `SubmitEnrollment` có thể trả một trong các kết quả:

- `CREATED`: đã tạo đăng ký mới.
- `ALREADY_EXISTS`: đã có bản ghi, theo chính sách không tạo thêm.
- `COURSE_NOT_OPEN`: khóa học không nhận đăng ký.
- `CAPACITY_EXCEEDED`: không còn chỗ nếu sản phẩm giới hạn sức chứa.

Tên và mã kết quả phải phản ánh **ý nghĩa nghiệp vụ**. Controller mới quyết định ánh xạ sang HTTP 201, 200, 409 hay thông điệp giao diện. Domain không cần import HTTP status.

## 14. Các lỗi phân tích và thiết kế thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Xem danh sách enum là đặc tả hoàn chỉnh | Không biết chuyển đổi nào bị cấm | Lập ma trận nguồn–lệnh–guard–đích |
| Cho mọi thành phần tự `setStatus()` | Có thể vượt qua guard | Đặt method nghiệp vụ và giới hạn thay đổi trực tiếp |
| Đồng nhất invariant với validation HTTP | Job/CLI có thể tạo dữ liệu sai | Entity/value object vẫn bảo vệ bất biến |
| Tưởng “được đăng ký khi khóa học mở” nghĩa là “đăng ký cũ chỉ hợp lệ khi khóa học còn mở” | Quy tắc thời gian bị diễn giải sai | Viết rõ thời điểm hiệu lực của guard |
| Đưa logic phê duyệt vào controller | Các kênh giao tiếp có thể áp dụng chính sách khác nhau | Chuyển guard sang domain/policy |
| Entity tự truy vấn database để kiểm tra điều kiện | Domain phụ thuộc hạ tầng | Use case thu thập dữ kiện qua port rồi gọi domain |
| Tách `checkExists` và `insert` không có unique constraint | Tạo trùng khi có request đồng thời | Port lưu nguyên tử và constraint |
| Thao tác cập nhật status không kiểm tra version | Lost update khi phê duyệt/hủy cạnh tranh | Optimistic locking hoặc transaction phù hợp |
| Dùng cờ boolean lấy trực tiếp từ client làm bằng chứng hoàn thành | Người dùng tự vượt quy tắc | Đánh giá bằng dữ liệu đáng tin cậy và policy |
| Không kiểm tra lệnh thất bại có làm thay đổi entity không | Có thể lưu trạng thái nửa chừng | Test rollback tại mức entity và transaction |
| Tự suy ra quy tắc đăng ký lại sau khi hủy | Unique constraint có thể sai chính sách | Xác nhận với người hiểu nghiệp vụ |
| Tạo quá nhiều domain service cho điều kiện đơn giản | Khó lần theo logic | Đặt quy tắc tại entity/value object phù hợp |

## 15. Quy trình thực hành cho một yêu cầu mới

Khi nhận tính năng “người học có thể hoàn thành một khóa học”, hãy thực hiện tuần tự:

1. **Ghi mục tiêu và tác nhân:** ai yêu cầu hoàn thành, ai xác nhận, khi nào hệ thống công nhận kết quả.
2. **Liệt kê khái niệm và dữ kiện:** `Enrollment`, `Course`, `LearningProgress`, bằng chứng hoàn thành, thời điểm xét.
3. **Tìm sự kiện và lệnh:** `CompleteEnrollment` là lệnh; `EnrollmentCompleted` là sự kiện sau thành công.
4. **Viết bất biến:** chỉ đăng ký `ACTIVE` mới có thể hoàn thành; đã hoàn thành phải có mốc và bằng chứng hợp lệ nếu yêu cầu.
5. **Thiết kế tập trạng thái và bảng chuyển đổi:** xem trạng thái nào dẫn đến `COMPLETED` và guard của từng mũi tên.
6. **Xác nhận trường hợp cạnh biên:** thiếu một bài học, đến sát hạn, hai request hoàn thành cùng lúc, bị hủy trong lúc xử lý.
7. **Phân chia trách nhiệm:** domain quyết định điều kiện, use case lấy dữ liệu từ progress port, adapter lưu atomically, controller ánh xạ response.
8. **Viết kiểm thử hành vi:** đường đi hợp lệ, đường đi bị cấm, không đổi trạng thái khi lỗi, conflict đồng thời.
9. **Review bằng ngôn ngữ nghiệp vụ:** yêu cầu và test có diễn đạt đúng quyết định của người hiểu sản phẩm không?
10. **Lưu các giả định chưa thống nhất:** tránh dùng chi tiết triển khai làm câu trả lời mặc định cho câu hỏi nghiệp vụ.

### Mẫu phiếu ghi quy tắc

Có thể dùng mẫu ngắn khi làm việc với người phân tích hoặc chủ sở hữu sản phẩm:

~~~text
ID:
Tên quy tắc:
Tác nhân / đối tượng:
Sự kiện hoặc lệnh kích hoạt:
Trạng thái nguồn:
Điều kiện (guard):
Trạng thái / dữ liệu sau thành công:
Kết quả khi bị từ chối:
Có phụ thuộc thời gian không? Mốc thời gian nào?
Có bao trùm nhiều bản ghi không? Phạm vi nhất quán?
Có được lặp lệnh / retry không? Semantics là gì?
Trường hợp cạnh biên:
Ví dụ được phép:
Ví dụ không được phép:
Người xác nhận và ngày quyết định:
~~~

Phiếu này có thể được chuyển thành acceptance criteria, bảng trạng thái, test case và thiết kế port, giúp giảm khoảng cách giữa mô tả nghiệp vụ và code.

## 16. Bài tập tự đánh giá

**Câu 1.** Một yêu cầu nói: “Sau khi hoàn thành, người học vẫn có thể hủy đăng ký để hoàn tiền”. Sơ đồ chuyển đổi hiện tại có hỗ trợ không?

**Gợi ý:** Chưa. `COMPLETED` đang là trạng thái kết thúc. Cần xác minh đó là **hủy đăng ký**, **yêu cầu hoàn tiền**, hay một workflow độc lập. Không thêm chuyển đổi `COMPLETED -> CANCELLED` trước khi xác định chính sách và ảnh hưởng đến chứng nhận/tiến độ.

**Câu 2.** Controller đã kiểm tra `status === "PENDING"` trước khi gọi repository update. Domain có cần `approve()` kiểm tra lại không?

**Gợi ý:** Có. Controller không phải nơi sở hữu quy tắc. Các kênh khác có thể gọi use case và trạng thái cũng có thể thay đổi giữa kiểm tra với thao tác ghi. Domain bảo vệ guard; adapter bảo vệ concurrency khi lưu.

**Câu 3.** Nếu `complete(true, now)` được gọi với `true` từ body HTTP, hệ thống có an toàn không?

**Gợi ý:** Không. Boolean phải đến từ việc đánh giá bằng chứng nghiệp vụ đáng tin cậy. Use case cần lấy tiến độ/điều kiện qua port rồi chuyển kết quả đã xác minh tới domain.

**Câu 4.** Nếu hai request cùng tạo một đăng ký trong cùng giây, unit test trên entity có đủ chứng minh không trùng không?

**Gợi ý:** Không. Đây là bất biến liên bản ghi; cần hợp đồng lưu nguyên tử và integration test với database/constraint.

**Câu 5.** Đăng ký đã được tạo hợp lệ khi khóa học mở. Sau đó khóa học bị đóng. Đăng ký có tự trở thành không hợp lệ không?

**Gợi ý:** Không nhất thiết. Phải tách **guard tại thời điểm gửi** khỏi **bất biến trong suốt vòng đời**. Chính sách được xác nhận quyết định hành vi thật.

**Câu 6.** Một use case tải `PENDING`, domain cho `approve()`, nhưng trước khi lưu một tác nhân khác đã `cancel()`. Cần xử lý thế nào?

**Gợi ý:** Kiểm tra version/transaction khi ghi; trả conflict hoặc tải lại và đánh giá lại guard. Không âm thầm ghi đè trạng thái mới.

**Câu 7.** Một quy tắc cấm chuyển từ `REJECTED` sang `ACTIVE`. Việc đặt `status` thành private có đủ chưa?

**Gợi ý:** Chưa hẳn. Cần chỉ cho thay đổi qua method có guard, bảo vệ cả đường restore và persistence mapping, và có test chuyển đổi bị cấm. Trong JavaScript runtime, `private` TypeScript chủ yếu được kiểm tra ở mức type; không thay thế kiểm soát toàn bộ đường ghi dữ liệu.

## 17. Ghi nhớ

**Bất biến** xác định điều kiện để dữ liệu nghiệp vụ luôn hợp lệ; **trạng thái** mô tả vị trí trong vòng đời; **chuyển đổi** diễn tả một hành động có trạng thái nguồn, guard và kết quả đích. Phân tích tốt không dừng ở việc liệt kê enum, mà phải tìm các điều kiện bị cấm, trường hợp cạnh biên, quy tắc thời gian và phạm vi nhất quán khi nhiều yêu cầu đồng thời.

Trong Clean Architecture, domain sở hữu ý nghĩa của các quyết định; use case điều phối dữ liệu và hành động; adapter thực thi I/O cùng các ràng buộc lưu trữ; composition root lắp ghép hệ thống. **Một mô hình nghiệp vụ đúng được bảo vệ bằng cả hành vi domain rõ ràng và các cơ chế nhất quán ở boundary**, rồi được chứng minh bằng kiểm thử phù hợp với từng trách nhiệm.
