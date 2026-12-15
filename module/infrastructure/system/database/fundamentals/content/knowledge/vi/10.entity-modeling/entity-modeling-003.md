# Phân biệt thực thể, giá trị mô tả và sự kiện nghiệp vụ

## 1. Một tình huống, ba loại thông tin

Xét nền tảng đào tạo trực tuyến. Học viên **An** đăng ký khóa **SQL cơ bản**; học phí tại lúc đăng ký là **450.000 VND**. An nộp bài kiểm tra, được chấm **0 điểm** lúc đầu, sau đó giảng viên phát hiện lỗi chấm và sửa thành **80 điểm**. Cuối cùng An hoàn tất khóa học.

Khi lưu câu chuyện này vào cơ sở dữ liệu, có ba loại thông tin không nên đánh đồng:

- **Thực thể (entity):** *An*, *khóa SQL cơ bản* và *lượt đăng ký cụ thể của An vào khóa đó* là những thứ hệ thống cần nhận diện, tham chiếu và quản lý qua thời gian.
- **Giá trị mô tả (descriptive value/attribute):** tên “An”, tên khóa học, số tiền 450.000 VND, điểm 0 hay 80 là thông tin **mô tả** một đối tượng hoặc một giao dịch. Giá trị có ý nghĩa riêng nhưng thông thường không cần một danh tính độc lập như học viên.
- **Sự kiện nghiệp vụ (business event):** *An đã đăng ký*, *điểm đã được ghi*, *điểm đã được sửa* và *khóa học đã được hoàn thành* là những **việc đã xảy ra** tại các thời điểm xác định.

Đây là đề tài của chương **Mô hình thực thể** trong học phần **DATABASE_FUNDAMENTALS**. Phân biệt đúng các khái niệm giúp xác định bảng, khóa, ràng buộc, các quan hệ, cách lưu lịch sử và cách tổng hợp bằng SQL. Nó cũng giúp tránh hai lỗi phổ biến: coi mọi danh từ là bảng độc lập và coi một cột trạng thái hiện tại là đủ để giải thích toàn bộ lịch sử.

**Mục tiêu học tập:** Sau bài, người học có thể nhận diện thực thể và danh tính của nó; phân biệt giá trị đơn giản, đối tượng giá trị và thực thể; phát hiện sự kiện đáng lưu; thiết kế lược đồ quan hệ để lưu trạng thái và lịch sử; giải thích những đánh đổi về nhất quán, chuẩn hóa và truy cập đồng thời.

## 2. Bức tranh khái niệm: “là ai”, “có gì”, “đã xảy ra gì”

Ba câu hỏi dưới đây là cách nhanh nhất để bắt đầu:

| Loại thông tin | Câu hỏi cốt lõi | Ví dụ | Thường cần lưu gì? |
| --- | --- | --- | --- |
| **Thực thể** | **Ai/cái gì là đối tượng này, ngay cả khi các thuộc tính đổi?** | Học viên, khóa học, một lượt đăng ký | Định danh ổn định, thuộc tính, liên kết, trạng thái/vòng đời |
| **Giá trị mô tả** | **Đối tượng có đặc điểm hay giá trị nào?** | Họ tên, email, điểm số, học phí, địa chỉ | Kiểu dữ liệu, đơn vị, ràng buộc miền giá trị; có thể là nhiều cột |
| **Sự kiện nghiệp vụ** | **Việc gì đã xảy ra, khi nào, liên quan đến ai/cái gì?** | Đã đăng ký, ghi điểm, sửa điểm, hoàn thành | Mã sự kiện, loại, đối tượng liên quan, thời điểm, dữ liệu của lần phát sinh |

Một thực thể có thể **thay đổi trạng thái** sau nhiều sự kiện. Một sự kiện có thể chứa **giá trị mô tả** tại thời điểm xảy ra.

```mermaid
flowchart LR
    E["THỰC THỂ<br/>Lượt đăng ký #1001"]
    V["GIÁ TRỊ MÔ TẢ<br/>Điểm 80; học phí 450.000 VND"]
    S["SỰ KIỆN<br/>Điểm đã sửa thành 80"]
    V -->|"mô tả trạng thái / thông tin chốt"| E
    S -->|"liên quan đến"| E
    S -->|"mang giá trị mới"| V
```

**Lưu ý thuật ngữ:** Trong lý thuyết quan hệ, *relation* có nghĩa toán học riêng, còn ở đây “thực thể” là đối tượng mà nghiệp vụ muốn theo dõi. Một thực thể thường được ánh xạ thành một hàng trong bảng, nhưng hai khái niệm không hoàn toàn đồng nhất: một thực thể có thể cần nhiều bảng, và một bảng cũng có thể lưu giá trị, quan hệ hay sự kiện.

## 3. Thực thể: danh tính quan trọng hơn giá trị hiện tại

### 3.1. Tiêu chí nhận diện thực thể

Một **thực thể** có danh tính mà hệ thống quan tâm, độc lập tương đối với các giá trị mô tả của nó. Hãy đặt câu hỏi:

> Nếu một vài thuộc tính thay đổi, chúng ta vẫn nói đến **cùng một đối tượng** chứ?

Ví dụ, học viên An đổi email từ `an.old@example.com` sang `an.new@example.com`. Hệ thống vẫn phải hiểu rằng đây là **cùng học viên**, không phải người mới. Danh tính học viên không nên phụ thuộc vào một email có thể thay đổi.

Tương tự, khóa học thay tiêu đề từ “SQL căn bản” thành “SQL nhập môn” vẫn có thể là **cùng khóa học**, nếu hệ thống không chủ ý tạo phiên bản khóa mới. Điều này phụ thuộc quyết định nghiệp vụ, không phải chỉ vào sự giống nhau của hai chuỗi tên.

Một thực thể thường có:

- **Danh tính:** mã học viên, mã khóa, mã đăng ký.
- **Thuộc tính hiện tại:** tên, email, tiêu đề, trạng thái.
- **Vòng đời:** được tạo, cập nhật, tạm khóa, hoàn thành hoặc chấm dứt.
- **Quan hệ:** học viên có lượt đăng ký; lượt đăng ký thuộc khóa học.
- **Quy tắc toàn vẹn:** ID phải duy nhất; liên kết phải hợp lệ; các chuyển trạng thái phải được kiểm soát.

### 3.2. Danh tính nghiệp vụ và khóa chính không phải cùng một khái niệm

Trong SQL, `PRIMARY KEY` xác định duy nhất một hàng. Đây là **công cụ biểu diễn danh tính**, không phải lý do duy nhất để gọi một khái niệm là thực thể.

Ví dụ:

```sql
CREATE TABLE learners (
    learner_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name  TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE
);
```

- `learner_id` là khóa chính kỹ thuật, ổn định để tham chiếu.
- `email` là giá trị mô tả có quy tắc duy nhất, **không nên mặc nhiên coi là danh tính bất biến**.
- `full_name` có thể đổi mà không làm học viên trở thành thực thể khác.

Ngược lại, không phải cứ cấp một ID cho dữ liệu là dữ liệu đó lập tức trở thành **thực thể nghiệp vụ**. Ví dụ, hệ thống có thể cấp ID cho từng lần ghi một khoản điểm để tiện quản lý; số điểm 80 vẫn chỉ là **giá trị**, còn lần ghi điểm có thể được xem như một **sự kiện**.

### 3.3. Một thực thể có thể được tạo từ quan hệ giữa các thực thể khác

Ví dụ An đăng ký khóa SQL trong học kỳ 2026-FALL. Lúc đầu có thể nghĩ rằng “đăng ký” chỉ là liên kết nhiều-nhiều giữa `learners` và `courses`.

Nhưng nếu lượt đăng ký có **ngày bắt đầu, học phí đã chốt, trạng thái, điểm cuối kỳ và khả năng học lại**, nó cần được quản lý qua thời gian. Khi đó, **lượt đăng ký (enrollment)** là một **thực thể liên kết** (*associative entity*).

```mermaid
erDiagram
    LEARNERS ||--o{ ENROLLMENTS : "có"
    COURSES ||--o{ ENROLLMENTS : "được đăng ký qua"
    LEARNERS {
        bigint learner_id PK
        text full_name
        text email
    }
    COURSES {
        bigint course_id PK
        text title
        bigint current_fee_vnd
    }
    ENROLLMENTS {
        bigint enrollment_id PK
        bigint learner_id FK
        bigint course_id FK
        text term_code
        text status
        bigint agreed_fee_vnd
    }
```

Một học viên có thể có nhiều lượt đăng ký; một khóa có thể được đăng ký bởi nhiều học viên. `ENROLLMENTS` mang thuộc tính **của lượt đăng ký**, như học phí đã cam kết. Nếu học viên học lại khóa ở học kỳ khác, đó có thể là **lượt đăng ký khác**, dù vẫn là cùng học viên và cùng khóa.

**Điểm tinh tế:** “Lượt đăng ký” là một thực thể có vòng đời; “đã đăng ký vào lúc 09:00” là **sự kiện tạo ra hoặc thay đổi lượt đăng ký**. Hai thứ liên quan chặt chẽ nhưng trả lời các câu hỏi khác nhau.

## 4. Giá trị mô tả: đặc tính của đối tượng, không nhất thiết có danh tính riêng

### 4.1. Thuộc tính và giá trị đơn

**Thuộc tính (attribute)** mô tả một đặc điểm; **giá trị (value)** là nội dung của thuộc tính tại một thời điểm.

Ví dụ:

| Thuộc tính | Giá trị ví dụ | Kiểu/điều kiện phù hợp |
| --- | --- | --- |
| `learners.full_name` | “An” | `TEXT NOT NULL`, kiểm tra không rỗng theo nghiệp vụ |
| `learners.email` | `an@example.com` | `TEXT`, kiểm tra và chuẩn hóa theo chính sách |
| `courses.current_fee_vnd` | `500000` | `BIGINT NOT NULL CHECK (current_fee_vnd >= 0)` |
| `enrollments.agreed_fee_vnd` | `450000` | `BIGINT NOT NULL CHECK (agreed_fee_vnd >= 0)` |
| `enrollments.final_score` | `80.00` | `NUMERIC(5,2)`, giới hạn từ 0 đến 100; có thể `NULL` |
| `enrollments.status` | `COMPLETED` | Miền giá trị hữu hạn |

Cả giá 500.000 VND và giá 450.000 VND đều là số tiền, nhưng **ý nghĩa khác nhau**:

- `current_fee_vnd` mô tả mức học phí hiện hành của khóa.
- `agreed_fee_vnd` là **giá trị chốt cho lượt đăng ký cụ thể**.

Đổi học phí hiện tại sang 550.000 VND **không nên tự động làm thay đổi** học phí An đã đồng ý trước đó. Một giá trị có thể được lưu ở nhiều nơi **có chủ đích để bảo toàn lịch sử**, miễn là hệ thống giải thích rõ mỗi trường phản ánh mốc thời gian nào.

### 4.2. Giá trị không có nghĩa là “không cần kiểm tra”

Giá trị mô tả phải có **miền giá trị và đơn vị** rõ ràng:

- Điểm phải nằm trong khoảng 0–100 nếu thang điểm đó được sử dụng.
- `score = 0` là điểm đã biết, **khác với** `score IS NULL` (chưa có điểm/không áp dụng tùy nghiệp vụ).
- Học phí là VND nguyên trong ví dụ; nếu dùng nhiều loại tiền, cần lưu **mã tiền tệ** và quy tắc xử lý số tiền.
- Thời gian sự kiện nên lưu bằng kiểu thời gian phù hợp và diễn giải rõ múi giờ; không coi chuỗi hiển thị là một thời điểm chuẩn.

Ví dụ:

```sql
final_score NUMERIC(5,2)
    CHECK (final_score BETWEEN 0 AND 100)
```

Ràng buộc này cho phép `NULL`. Nếu chưa chấm điểm là tình huống hợp lệ, điều đó có thể là đúng; nếu mọi bản ghi bắt buộc có điểm, cần thêm `NOT NULL`.

### 4.3. Đối tượng giá trị (*value object*)

Trong phân tích miền nghiệp vụ, một số giá trị gồm **nhiều thuộc tính kết hợp** nhưng vẫn không có danh tính độc lập cần theo dõi. Ví dụ một **địa chỉ giao hàng** có:

```text
ShippingAddress:
    recipient_name = "Nguyễn An"
    street         = "12 Lê Lợi"
    city           = "Đà Nẵng"
    country_code   = "VN"
```

Nếu hai địa chỉ có cùng các thành phần mô tả được coi là **giá trị tương đương** trong quy tắc nghiệp vụ, không cần tạo một thực thể “địa chỉ số 7” chỉ để định danh địa chỉ đó. Trong hệ thống quan hệ, có thể lưu các thành phần bằng nhiều cột hoặc một bảng phụ; lựa chọn cấu trúc lưu trữ **không tự thay đổi bản chất khái niệm**.

Một ví dụ khác là **Money** gồm `amount` và `currency`. Hai số `100` với đơn vị `VND` và `USD` không tương đương. Do đó, nhiều hệ thống mô hình hóa **giá trị tiền có đơn vị** thay vì truyền đi một số không rõ ý nghĩa.

### 4.4. Khi nào “giá trị” trở thành “thực thể”?

Ranh giới được quyết định bởi **cách nghiệp vụ cần quản lý nó**.

Ví dụ, địa chỉ giao hàng tại lúc đặt có thể là **bản chụp giá trị** thuộc đơn. Nhưng nếu một tổ chức vận hành quản lý nhiều **địa điểm giao nhận** có ID, người phụ trách, lịch sử bảo trì và mã kho riêng, mỗi địa điểm có thể là một **thực thể**. Hai địa điểm cùng địa chỉ văn bản vẫn có thể là hai đối tượng cần phân biệt.

Hãy tự hỏi:

1. Có cần tham chiếu **đúng đối tượng này** từ nhiều nơi không?
2. Đối tượng có vòng đời độc lập, được tạo/xóa/đổi trạng thái không?
3. Có hai đối tượng **mô tả giống hệt nhau** mà nghiệp vụ vẫn phải phân biệt không?
4. Nếu giá trị mô tả đổi, có phải giữ nguyên danh tính cũ không?

Nếu câu trả lời thường là **có**, khả năng đây là thực thể cao hơn. Nếu hệ thống chỉ quan tâm **nội dung giá trị**, nó có thể là thuộc tính hoặc đối tượng giá trị.

**Không đánh đồng:** “có bảng riêng” ≠ “chắc chắn là thực thể”; “không có ID” ≠ “không thể là thực thể”. Mô hình khái niệm và cấu trúc vật lý có liên quan nhưng không hoàn toàn trùng nhau.

## 5. Sự kiện nghiệp vụ: một sự thật đã xảy ra

### 5.1. Dấu hiệu nhận biết một sự kiện

Một **sự kiện nghiệp vụ** ghi nhận rằng **một sự việc có ý nghĩa đã xảy ra**. Tên sự kiện nên diễn đạt điều đã hoàn tất, ví dụ:

- `EnrollmentActivated` — lượt đăng ký đã được kích hoạt.
- `ScoreRecorded` — điểm đã được ghi nhận.
- `ScoreCorrected` — điểm đã được sửa.
- `CourseCompleted` — học viên đã hoàn thành khóa.
- `PaymentCaptured` — khoản thanh toán đã được thu thành công.

Sự kiện thường trả lời:

- **Việc gì?** Loại sự kiện.
- **Với ai/cái gì?** Thực thể liên quan, ví dụ `enrollment_id`.
- **Khi nào xảy ra?** `occurred_at`.
- **Hệ thống biết lúc nào?** `recorded_at`, nếu có thể nhận trễ.
- **Giá trị liên quan?** Điểm cũ/mới, số tiền, trạng thái nguồn.
- **Nguồn/định danh sự kiện?** Giúp truy vết và tránh xử lý trùng khi tích hợp.

Ví dụ:

```text
event_id        = 502
event_type      = "ScoreCorrected"
enrollment_id   = 1001
old_score       = 0
new_score       = 80
occurred_at     = "2026-12-04T08:30:00+07:00"
recorded_at     = "2026-12-04T08:31:12+07:00"
reason          = "Sửa lỗi chấm điểm"
```

Đây là bản mô tả sự kiện minh họa; ở phần SQL bên dưới ta dùng một lược đồ tối giản chỉ lưu **giá trị điểm mới** và chi tiết ghi chú.

### 5.2. Sự kiện khác yêu cầu thực hiện (*command*)

Hai câu sau không đồng nghĩa:

- **“Hãy đăng ký An vào khóa SQL”** là một **yêu cầu/lệnh** (*command*). Lệnh có thể bị từ chối vì hết chỗ, khóa đóng hoặc trùng đăng ký.
- **“An đã được đăng ký thành công”** là một **sự kiện**. Điều đó phải phản ánh một thay đổi đã được chấp nhận theo quy trình.

```mermaid
flowchart LR
    C["Lệnh: Đăng ký khóa"] --> V{"Kiểm tra quyền,<br/>điều kiện và ràng buộc"}
    V -->|"Không hợp lệ"| R["Từ chối / báo lỗi"]
    V -->|"Hợp lệ"| W["Ghi lượt đăng ký"]
    W --> S["Sự kiện: Đã kích hoạt đăng ký"]
    S --> P["Báo cáo / thông báo / xử lý tiếp"]
```

Không nên phát sự kiện `EnrollmentActivated` như một sự thật đã có hiệu lực **trước khi** bước ghi bắt buộc được xác nhận. Trong hệ thống phân tán, việc xuất bản sự kiện ra message broker có thể cần **transactional outbox**, idempotency và xử lý thử lại để tránh trạng thái DBMS và hệ thống thông báo bị lệch.

### 5.3. Sự kiện khác trạng thái hiện tại (*state*)

Tại thời điểm cuối:

```text
Lượt đăng ký #1001:
    status      = "COMPLETED"
    final_score = 80
```

Đây là **trạng thái hiện tại**. Nó không trả lời đầy đủ các câu hỏi:

- An được chấm 0 lúc nào?
- Vì sao điểm được sửa?
- Điểm đã đổi bao nhiêu lần?
- Người học hoàn tất khóa ở thời điểm nào?

Chuỗi sự kiện có thể giải thích lịch sử:

```mermaid
flowchart LR
    A["01/12<br/>Đăng ký được kích hoạt"]
    B["03/12<br/>Ghi điểm 0"]
    C["04/12<br/>Sửa điểm thành 80"]
    D["05/12<br/>Hoàn thành khóa"]
    A --> B --> C --> D
```

Một hệ thống có thể lưu **cả trạng thái và lịch sử sự kiện**: trạng thái hỗ trợ truy vấn nhanh, sự kiện phục vụ truy vết/đối soát. Nếu chỉ giữ trạng thái, thông tin quá khứ có thể không còn. Nếu chỉ giữ sự kiện, để biết trạng thái hiện tại có thể phải đọc và áp dụng nhiều sự kiện theo quy tắc phù hợp.

**Lưu bảng sự kiện không tự động đồng nghĩa với event sourcing.** Event sourcing là một lựa chọn kiến trúc mà chuỗi sự kiện được sử dụng làm nguồn để tái dựng trạng thái theo quy tắc đã thiết kế. Một hệ thống quan hệ thông thường vẫn có thể ghi sự kiện nghiệp vụ để kiểm toán hoặc đối soát mà không áp dụng event sourcing.

### 5.4. Sự kiện khác nhật ký kỹ thuật (*technical log*)

| Loại bản ghi | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Sự kiện nghiệp vụ** | “Điểm của lượt đăng ký 1001 đã sửa thành 80” | Sự thật quan trọng đối với quy trình học tập |
| **Nhật ký kỹ thuật** | “HTTP POST /grade trả mã 200” | Hỗ trợ quan sát, chẩn đoán và vận hành |
| **Audit trail** | “Tài khoản nhân viên X đổi cột điểm từ 0 sang 80” | Ghi dấu hành động thay đổi, có thể phục vụ kiểm toán |
| **Trạng thái** | `final_score = 80` | Giá trị hiện tại của lượt đăng ký |

Các bản ghi có thể liên quan nhưng khác mục tiêu. Một HTTP request thành công **không phải bằng chứng tuyệt đối** rằng việc chấm điểm đã hoàn tất đúng nghiệp vụ. Một sự kiện `ScoreCorrected` có thể bao gồm thông tin người sửa và lý do, nhưng không nhất thiết thay thế toàn bộ audit trail kỹ thuật hoặc pháp lý.

## 6. Bài tập phân loại nhanh trước khi tạo bảng

Hãy phân biệt các khái niệm trong cùng miền học tập:

| Khái niệm | Phân loại thường phù hợp | Vì sao? |
| --- | --- | --- |
| Một học viên cụ thể | **Thực thể** | Có danh tính và lịch sử độc lập |
| Họ tên của học viên | **Giá trị mô tả** | Có thể đổi mà không tạo học viên mới |
| Khóa học có mã riêng | **Thực thể** | Được quản lý, tham chiếu qua thời gian |
| Tên khóa học | **Giá trị mô tả** | Thuộc tính của khóa |
| Lượt đăng ký trong học kỳ cụ thể | **Thực thể liên kết** | Có vòng đời, trạng thái, học phí chốt |
| Mức học phí đã cam kết | **Giá trị giao dịch** | Mô tả điều khoản của một lượt đăng ký |
| Điểm số 0 hoặc 80 | **Giá trị** | Là thông tin cần kiểm tra miền hợp lệ |
| “Điểm đã được ghi là 0” | **Sự kiện** | Việc đã xảy ra tại thời điểm xác định |
| “Điểm đã sửa thành 80” | **Sự kiện** | Cần ghi nhận một thay đổi lịch sử |
| `status = 'COMPLETED'` | **Trạng thái hiện tại** | Cho biết đối tượng đang ở giai đoạn nào |
| “Khóa đã hoàn thành ngày 05/12” | **Sự kiện** | Cho biết mốc phát sinh đã xảy ra |
| Mã thông báo webhook từ cổng thanh toán | **Giá trị định danh nguồn sự kiện** | Phục vụ chống nhận trùng; không phải bản thân sự kiện |
| Tập hợp thông tin về một lần thanh toán | Tùy mô hình: **giao dịch/thực thể** có vòng đời và **các sự kiện** thu/hoàn | Cần làm rõ câu hỏi nghiệp vụ và số lần thanh toán |

**Mẹo:** Đừng chỉ dựa vào từ loại. Từ “đăng ký” có thể chỉ **lượt đăng ký đang tồn tại**, một **lệnh đăng ký** hoặc **sự kiện đăng ký thành công**. Phải đọc cả câu và hỏi hệ thống cần trả lời điều gì.

## 7. Từ mô hình khái niệm sang lược đồ SQL

Ví dụ PostgreSQL dưới đây thể hiện ba tầng:

1. Bảng **thực thể**: `learners`, `courses` và `enrollments`.
2. Các **cột giá trị mô tả**: tên, email, học phí, điểm, trạng thái.
3. Bảng **sự kiện nghiệp vụ**: `enrollment_events`.

### 7.1. Khai báo bảng thực thể

```sql
CREATE TABLE learners (
    learner_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name  TEXT NOT NULL
               CHECK (length(btrim(full_name)) > 0),
    email      TEXT NOT NULL UNIQUE
);

CREATE TABLE courses (
    course_id       BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title           TEXT NOT NULL,
    current_fee_vnd BIGINT NOT NULL
                    CHECK (current_fee_vnd >= 0)
);

CREATE TABLE enrollments (
    enrollment_id  BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    learner_id     BIGINT NOT NULL
                   REFERENCES learners(learner_id),
    course_id      BIGINT NOT NULL
                   REFERENCES courses(course_id),
    term_code      TEXT NOT NULL,
    status         TEXT NOT NULL
                   CHECK (status IN (
                       'PENDING', 'ACTIVE', 'COMPLETED', 'CANCELLED'
                   )),
    agreed_fee_vnd BIGINT NOT NULL
                   CHECK (agreed_fee_vnd >= 0),
    final_score    NUMERIC(5, 2)
                   CHECK (final_score BETWEEN 0 AND 100),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (learner_id, course_id, term_code)
);
```

Giải thích:

- `learner_id` và `course_id` định danh hai thực thể có vòng đời riêng.
- `enrollment_id` định danh một **lượt đăng ký cụ thể**.
- `learner_id` và `course_id` trong `enrollments` là **khóa ngoại** bảo vệ liên kết.
- `UNIQUE (learner_id, course_id, term_code)` thể hiện **giả định nghiệp vụ**: mỗi học viên đăng ký một khóa tối đa một lần trong một kỳ. Nếu được học lại **nhiều lần trong cùng kỳ**, phải thay quy tắc duy nhất (ví dụ bổ sung số lần học).
- `agreed_fee_vnd` là giá đã thỏa thuận, tách khỏi `current_fee_vnd` hiện hành.
- `final_score` được phép `NULL` khi chưa có điểm; số `0` vẫn là giá trị hợp lệ.
- `status` trả lời trạng thái **hiện tại**, không tự lưu lịch sử thay đổi trạng thái.

**Hạn chế của ví dụ:** `UNIQUE(email)` chưa tự xử lý khác biệt chữ hoa/chữ thường hay chuẩn hóa email theo yêu cầu riêng; việc xác thực email phải có quy trình khác. Các ràng buộc trên cũng chưa tự kiểm tra toàn bộ chuyển trạng thái như `PENDING → ACTIVE → COMPLETED`.

### 7.2. Khai báo bảng sự kiện

```sql
CREATE TABLE enrollment_events (
    event_id       BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    event_key      TEXT NOT NULL UNIQUE,
    enrollment_id  BIGINT NOT NULL
                   REFERENCES enrollments(enrollment_id),
    event_type     TEXT NOT NULL
                   CHECK (event_type IN (
                       'ACTIVATED',
                       'SCORE_RECORDED',
                       'SCORE_CORRECTED',
                       'COMPLETED',
                       'CANCELLED'
                   )),
    score_value    NUMERIC(5, 2)
                   CHECK (score_value BETWEEN 0 AND 100),
    occurred_at    TIMESTAMPTZ NOT NULL,
    recorded_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    note           TEXT,
    CONSTRAINT event_score_rule
        CHECK (
            (
                event_type IN ('SCORE_RECORDED', 'SCORE_CORRECTED')
                AND score_value IS NOT NULL
            )
            OR
            (
                event_type NOT IN ('SCORE_RECORDED', 'SCORE_CORRECTED')
                AND score_value IS NULL
            )
        )
);
```

| Trường | Vai trò |
| --- | --- |
| `event_id` | Định danh riêng của bản ghi sự kiện |
| `event_key` | Khóa sự kiện từ nguồn hoặc do ứng dụng tạo, có `UNIQUE` để hỗ trợ chống xử lý trùng |
| `enrollment_id` | Liên kết sự kiện với lượt đăng ký mà nó nói tới |
| `event_type` | Việc đã xảy ra |
| `score_value` | Giá trị **mới** ở sự kiện ghi/sửa điểm; không phải một thực thể |
| `occurred_at` | Thời điểm nghiệp vụ phát sinh |
| `recorded_at` | Thời điểm hệ thống ghi nhận |
| `note` | Ghi chú/lý do nếu nghiệp vụ yêu cầu |

`event_id` là ID **bản ghi của sự kiện**. Việc sự kiện có ID riêng để truy vết hoặc chống trùng **không làm cho điểm số 80 trở thành một thực thể**. Bản chất dữ liệu phụ thuộc vào ý nghĩa của nó.

Ràng buộc `event_score_rule` đảm bảo sự kiện ghi/sửa điểm có giá trị mới, nhưng **không kiểm tra** điểm trước đó, thứ tự hợp lệ, quyền của giảng viên, hoặc liệu sự kiện `COMPLETED` chỉ xảy ra sau khi hoàn tất điều kiện học. Các yêu cầu đó cần logic bổ sung.

### 7.3. Sơ đồ quan hệ đầy đủ

```mermaid
erDiagram
    LEARNERS ||--o{ ENROLLMENTS : "đăng ký"
    COURSES ||--o{ ENROLLMENTS : "được đăng ký"
    ENROLLMENTS ||--o{ ENROLLMENT_EVENTS : "phát sinh"
    ENROLLMENTS {
        bigint enrollment_id PK
        bigint learner_id FK
        bigint course_id FK
        text status
        bigint agreed_fee_vnd
        numeric final_score
    }
    ENROLLMENT_EVENTS {
        bigint event_id PK
        text event_key UK
        bigint enrollment_id FK
        text event_type
        numeric score_value
        timestamptz occurred_at
    }
```

Bảng `enrollment_events` là quan hệ **một lượt đăng ký – nhiều sự kiện**. Không cần cột `last_event_1`, `last_event_2`, `last_event_3` trong bảng đăng ký: nếu số sự kiện có thể tăng theo thời gian, bảng sự kiện riêng là cách quản lý linh hoạt hơn.

### 7.4. Chèn dữ liệu để thấy lịch sử và trạng thái

Trong môi trường thử nghiệm mới, chèn ID cụ thể cho dễ theo dõi:

```sql
INSERT INTO learners (learner_id, full_name, email)
VALUES (1, 'An', 'an@example.com');

INSERT INTO courses (course_id, title, current_fee_vnd)
VALUES (101, 'SQL cơ bản', 500000);

INSERT INTO enrollments (
    enrollment_id, learner_id, course_id,
    term_code, status, agreed_fee_vnd, final_score
) VALUES (
    1001, 1, 101,
    '2026-FALL', 'ACTIVE', 450000, NULL
);
```

Để mô phỏng một lịch sử đã xảy ra, ta chèn các sự kiện thử nghiệm sau và đưa bản ghi đăng ký về **trạng thái cuối** trong cùng một giao dịch:

```sql
BEGIN;

INSERT INTO enrollment_events (
    event_key, enrollment_id, event_type,
    score_value, occurred_at, note
) VALUES
    (
        'demo/1001/activated', 1001, 'ACTIVATED',
        NULL, TIMESTAMPTZ '2026-12-01 09:00:00+07',
        'Kích hoạt đăng ký'
    ),
    (
        'demo/1001/score-first', 1001, 'SCORE_RECORDED',
        0, TIMESTAMPTZ '2026-12-03 17:00:00+07',
        'Điểm ghi nhận lần đầu'
    ),
    (
        'demo/1001/score-corrected', 1001, 'SCORE_CORRECTED',
        80, TIMESTAMPTZ '2026-12-04 08:30:00+07',
        'Sửa lỗi chấm điểm'
    ),
    (
        'demo/1001/completed', 1001, 'COMPLETED',
        NULL, TIMESTAMPTZ '2026-12-05 10:00:00+07',
        'Hoàn tất khóa học'
    );

UPDATE enrollments
SET status = 'COMPLETED',
    final_score = 80
WHERE enrollment_id = 1001;

COMMIT;
```

Đoạn trên chỉ **nạp lịch sử mẫu**. Trong hệ thống chạy thật, sự kiện phải được ghi theo **từng bước nghiệp vụ thực sự được xác nhận**, không tự sinh toàn bộ lịch sử tương lai trong một giao dịch. Ngoài ra, vì dùng `GENERATED BY DEFAULT AS IDENTITY` và chèn ID tường minh cho minh họa, hệ thống thực tế cần sử dụng ID được sinh đúng cách (ví dụ `INSERT ... RETURNING`) và quản lý sequence nếu nhập dữ liệu thủ công.

**Trạng thái cuối:**

| enrollment_id | learner_id | course_id | status | agreed_fee_vnd | final_score |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1001 | 1 | 101 | COMPLETED | 450000 | 80 |

**Các mốc đã xảy ra:**

| Thời điểm giờ Việt Nam | event_type | score_value | Diễn giải |
| --- | --- | ---: | --- |
| 01/12/2026 09:00 | ACTIVATED | NULL | Đăng ký được kích hoạt |
| 03/12/2026 17:00 | SCORE_RECORDED | 0 | Điểm 0 được ghi nhận |
| 04/12/2026 08:30 | SCORE_CORRECTED | 80 | Sửa thành điểm 80 |
| 05/12/2026 10:00 | COMPLETED | NULL | Hoàn thành khóa |

Bản ghi `enrollments` không cần giữ `final_score = 0` mãi mãi. Nếu yêu cầu truy vết, giá trị 0 **được giữ trong sự kiện lịch sử**; thông tin hiện tại phản ánh điểm 80. Điều này khác với việc lặp dư thừa một cách ngẫu nhiên.

## 8. Truy vấn khi biết loại thông tin mình cần

### 8.1. “An hiện đang học gì?” — truy vấn thực thể và trạng thái

```sql
SELECT
    e.enrollment_id,
    l.full_name,
    c.title AS course_title,
    e.term_code,
    e.status,
    e.agreed_fee_vnd,
    e.final_score
FROM enrollments AS e
JOIN learners AS l
  ON l.learner_id = e.learner_id
JOIN courses AS c
  ON c.course_id = e.course_id
WHERE e.learner_id = 1
ORDER BY e.enrollment_id;
```

Đây là câu hỏi về **các lượt đăng ký hiện có và trạng thái của chúng**. Không cần quét toàn bộ bảng sự kiện để lấy điểm hiện tại nếu cột `final_score` đã được cập nhật nhất quán theo thiết kế.

### 8.2. “Điểm của An đã thay đổi thế nào?” — truy vấn sự kiện

```sql
SELECT
    event_id,
    event_type,
    score_value,
    occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS occurred_at_vietnam,
    note
FROM enrollment_events
WHERE enrollment_id = 1001
ORDER BY occurred_at, event_id;
```

Đây là câu hỏi lịch sử. Truy vấn sẽ hiển thị cả **SCORE_RECORDED = 0** lẫn **SCORE_CORRECTED = 80**. Nếu chỉ đọc cột `final_score` trong `enrollments`, không thể biết lần sửa từ 0 lên 80.

**Cẩn thận về thứ tự:** sắp xếp theo `occurred_at` phù hợp khi muốn xem theo thời điểm nghiệp vụ. Nếu sự kiện đến trễ, được ghi từ nhiều nguồn, hoặc đồng hồ nguồn không đồng bộ, cần quy tắc thứ tự và version riêng nếu **thứ tự tuyệt đối** ảnh hưởng việc tái tạo trạng thái. `event_id` tự sinh không mặc nhiên chứng minh một sự kiện xảy ra trước sự kiện khác.

### 8.3. “Ngày nào có bao nhiêu lượt ghi/sửa điểm?” — tổng hợp sự kiện

```sql
SELECT
    DATE(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AS event_date,
    COUNT(*) FILTER (WHERE event_type = 'SCORE_RECORDED')
        AS scores_recorded,
    COUNT(*) FILTER (WHERE event_type = 'SCORE_CORRECTED')
        AS scores_corrected
FROM enrollment_events
GROUP BY DATE(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
ORDER BY event_date;
```

| event_date | scores_recorded | scores_corrected |
| --- | ---: | ---: |
| 2026-12-01 | 0 | 0 |
| 2026-12-03 | 1 | 0 |
| 2026-12-04 | 0 | 1 |
| 2026-12-05 | 0 | 0 |

Các ngày không có sự kiện nào **không xuất hiện** trong kết quả; các ngày trên có dòng vì có sự kiện loại khác. Nếu cần bảng đủ mọi ngày trong một khoảng, phải dùng một bảng lịch hoặc sinh dãy ngày theo DBMS và ghép với kết quả tổng hợp.

### 8.4. “Có bao nhiêu người đang đăng ký?” — đếm thực thể, không đếm sự kiện

Lệnh `JOIN enrollments` với `enrollment_events` sẽ tạo **một hàng cho mỗi sự kiện**, không phải một hàng cho mỗi lượt đăng ký. Ví dụ lượt 1001 có bốn sự kiện, nên:

```sql
SELECT COUNT(e.enrollment_id) AS misleading_count
FROM enrollments AS e
JOIN enrollment_events AS ev
  ON ev.enrollment_id = e.enrollment_id
WHERE e.enrollment_id = 1001;
-- 4: số hàng sau JOIN, KHÔNG phải 4 lượt đăng ký.
```

Đếm số lượt đăng ký đúng:

```sql
SELECT COUNT(*) AS enrollment_count
FROM enrollments
WHERE course_id = 101;
-- 1
```

Nếu cần đếm người học có đăng ký, trong hệ thống cho phép nhiều lượt đăng ký, dùng `COUNT(DISTINCT learner_id)` theo bộ lọc phù hợp; đó là **số học viên**, khác với số lượt đăng ký và số sự kiện.

Đây là lý do thiết kế phải làm rõ **mức hạt (*grain*)**: một hàng đại diện **một thực thể**, **một giá trị được đo** hay **một lần phát sinh**? Chọn sai mức hạt làm sai thống kê dù câu lệnh SQL có cú pháp hợp lệ.

## 9. Từ yêu cầu nghiệp vụ đến mô hình: quy trình sáu bước

Khi gặp một bài toán mới, hãy tránh đi thẳng từ các danh từ xuất hiện trong tài liệu yêu cầu sang danh sách bảng. Có thể thực hiện sáu bước:

### Bước 1 — Viết các câu hỏi hệ thống phải trả lời

Ví dụ:

- Học viên này là ai và đang theo học những khóa nào?
- Học phí nào đã được cam kết lúc đăng ký?
- Lần sửa điểm gần nhất diễn ra khi nào và vì sao?
- Báo cáo số lần sửa điểm trong tháng có cần tách khỏi số người học không?

Các câu hỏi xác định **thực thể, giá trị cần lưu và sự kiện cần ghi nhận**.

### Bước 2 — Liệt kê danh tính và vòng đời

Tìm những đối tượng vẫn tồn tại khi thuộc tính đổi: học viên, khóa học, lượt đăng ký. Hỏi mỗi đối tượng được tạo ra khi nào, chấm dứt khi nào, và một đối tượng có thể tồn tại nhiều lần trong cùng bối cảnh hay không.

Không chọn ID chỉ theo độ dài tên cột. Hãy xác định **đơn vị nghiệp vụ thực sự cần phân biệt** trước.

### Bước 3 — Xác định các giá trị mô tả và miền hợp lệ

Ví dụ học phí không âm, điểm từ 0 đến 100, email được kiểm tra theo quy tắc, trạng thái có danh sách cho phép. Phân biệt giá hiện tại với giá **tại thời điểm cam kết**.

Nếu một giá trị gồm nhiều phần không thể hiểu đúng khi tách rời (như số tiền + tiền tệ), cân nhắc mô hình hóa nó như một **đối tượng giá trị** thay vì nhiều trường không liên hệ.

### Bước 4 — Xác định sự kiện phải giữ lịch sử

Liệt kê các câu “đã ...” có ý nghĩa: “đã đăng ký”, “đã sửa điểm”, “đã hoàn thành”. Mỗi sự kiện cần gắn với **thực thể** nào, có **giá trị tại thời điểm phát sinh** nào, và có cần lưu cả thời điểm xảy ra lẫn thời điểm ghi nhận không?

Không cần biến **mọi thao tác kỹ thuật** thành business event. Chỉ lưu sự kiện có ý nghĩa đối với yêu cầu truy vết, báo cáo, điều phối hoặc kiểm toán; tránh thu thập thông tin cá nhân không cần thiết.

### Bước 5 — Ánh xạ sang bảng và ràng buộc

- Thực thể có danh tính → bảng với `PRIMARY KEY` phù hợp.
- Thuộc tính và giá trị → cột với kiểu, `NOT NULL`, `CHECK`, `UNIQUE` khi cần.
- Quan hệ giữa thực thể → `FOREIGN KEY`, hoặc thực thể liên kết cho N–N và quan hệ có thuộc tính riêng.
- Lịch sử sự kiện cần truy vấn → bảng sự kiện có ID, khóa tham chiếu, thời gian và giá trị liên quan.
- Điều kiện xuyên nhiều hàng và nhiều bước → giao dịch và cơ chế kiểm soát đồng thời; không giả định `CHECK` một hàng có thể thực thi mọi quy tắc.

### Bước 6 — Kiểm chứng bằng truy vấn và tình huống thay đổi

Hãy thử các tình huống: đổi email; khóa đổi tên/học phí; học viên học lại; giảng viên sửa điểm hai lần; webhook gửi trùng; sự kiện xảy ra hôm qua nhưng hôm nay mới nhận. Mô hình tốt phải diễn giải được **bản ghi nào giữ nguyên danh tính, giá trị nào đổi và sự kiện nào cần được lưu**.

## 10. Ranh giới khó: không phải lúc nào cũng phân loại ngay được

### 10.1. Địa chỉ: giá trị hay thực thể?

- **Địa chỉ tại thời điểm giao hàng:** thường là **giá trị chốt** thuộc đơn, có thể lưu các trường recipient/street/city.
- **Kho hàng/chi nhánh được quản lý:** thường là **thực thể**, có mã kho, vòng đời, nhân sự, trạng thái.
- **Địa chỉ trong sổ địa chỉ người dùng:** tùy yêu cầu. Nếu cần người dùng quản lý từng mục, đổi tên, đặt mặc định, có thể dùng một đối tượng được định danh riêng dù thông tin địa chỉ vẫn là giá trị.

**Bài học:** cùng một cấu trúc dữ liệu dạng “địa chỉ” có thể đóng các vai trò khác nhau.

### 10.2. Thanh toán: thực thể hay sự kiện?

Trong hệ thống thanh toán, một **payment** có thể là thực thể/giao dịch được theo dõi qua các trạng thái `CREATED`, `AUTHORIZED`, `CAPTURED`, `REFUNDED`. Nhưng “đã thu 450.000 VND vào lúc 10:00” là một **sự kiện** liên quan đến payment đó.

Nếu chỉ lưu `payment.status = 'REFUNDED'`, hệ thống chưa chắc giải thích được có hoàn một phần hay toàn phần, thời điểm và số lần hoàn. Ngược lại, chỉ lưu một hàng “thanh toán thành công” khi còn nhiều bước và số lần thử cũng có thể không đủ cho quy trình vận hành.

### 10.3. Điểm số: giá trị hay thực thể?

Điểm `80` thường là **giá trị**. Nhưng nếu hệ thống có một **bài làm/submission** cần ID riêng, nhiều lượt chấm, phản hồi, giảng viên và quy trình phúc khảo, bản thân **bài làm hoặc phiếu chấm** có thể là thực thể. Mỗi lần ghi/sửa điểm vẫn có thể là sự kiện.

Không nên tạo bảng `scores` chỉ vì “điểm” là danh từ, cũng không nên ép mọi lịch sử chấm vào một cột `final_score` khi nghiệp vụ cần truy vết.

### 10.4. “Đăng ký”: quan hệ hay thực thể?

Nếu chỉ cần biết học viên nào thuộc khóa nào và không có vòng đời riêng, một bảng liên kết N–N với PK ghép có thể đủ. Nếu cần trạng thái, học phí chốt, nhiều lần đăng ký, ngày hết hạn và lịch sử, **lượt đăng ký** có thể trở thành thực thể liên kết có ID riêng.

Lựa chọn dựa trên câu hỏi nghiệp vụ và vòng đời, không chỉ vì người thiết kế thích PK một cột.

## 11. Lưu trạng thái và sự kiện: nhất quán, trùng lặp và thời gian

### 11.1. Phối hợp cập nhật trạng thái với ghi sự kiện

Khi giảng viên sửa điểm từ 0 lên 80, hệ thống cần vừa **ghi nhận sự kiện** vừa **cập nhật điểm hiện tại**. Nếu một việc thành công và việc kia thất bại, dữ liệu có thể không nhất quán.

Với cả hai bảng trong cùng một PostgreSQL database, có thể dùng giao dịch:

```sql
BEGIN;

INSERT INTO enrollment_events (
    event_key, enrollment_id, event_type,
    score_value, occurred_at, note
) VALUES (
    'request/grade-correction-1001-v2',
    1001, 'SCORE_CORRECTED',
    80, TIMESTAMPTZ '2026-12-04 08:30:00+07',
    'Sửa lỗi chấm điểm'
);

UPDATE enrollments
SET final_score = 80
WHERE enrollment_id = 1001;

COMMIT;
```

Đây là **mẫu minh họa cho một lượt sửa điểm** (không chạy lặp lại cùng bộ dữ liệu đã nạp ở mục 7 vì `event_key` sẽ gây xung đột khi chạy lại). Một triển khai thực tế cần kiểm tra số hàng được cập nhật, quyền sửa điểm, điểm hiện có, điều kiện chuyển trạng thái và xử lý yêu cầu lặp.

Ví dụ, nếu webhook hoặc request được gửi lại, chỉ tạo `event_key` duy nhất chưa đủ để đảm bảo **toàn bộ lệnh được xử lý idempotent**. Cần thiết kế cách kiểm tra sự kiện đã được ghi, nội dung có khớp, và không áp dụng lại tác động hoặc ghi đè dữ liệu mới hơn.

### 11.2. Sự kiện “bất biến” là nguyên tắc nghiệp vụ, không phải phép màu của bảng

Thông thường, sự kiện đã xác nhận cần được **bổ sung** và bảo toàn lịch sử. Nếu ghi sai điểm, có thể ghi `SCORE_CORRECTED` thay vì xóa sự kiện cũ để “làm sạch” lịch sử.

Tuy nhiên, SQL không tự biến một bảng `_events` thành bất biến. Nếu tài khoản ứng dụng có quyền `UPDATE` và `DELETE`, các dòng vẫn có thể bị sửa/xóa. Muốn có chính sách giữ lịch sử phải xem xét:

- Quyền ghi và quyền sửa/xóa, chỉ cấp ở mức cần thiết.
- Cách ghi sự kiện điều chỉnh hoặc bù trừ khi sai sót.
- Yêu cầu lưu giữ, dữ liệu nhạy cảm và khả năng xóa/ẩn danh theo quy định.
- Backup, audit và quy trình khôi phục.
- Lập luận về tính nhất quán khi nhiều worker xử lý sự kiện đồng thời.

**Không lưu thông tin nhạy cảm không cần thiết trong payload sự kiện chỉ vì muốn giữ mọi lịch sử.**

### 11.3. `occurred_at` và `recorded_at` phục vụ hai câu hỏi khác nhau

Một sự kiện xảy ra lúc **23:50 ngày 01/12** nhưng mạng trễ, hệ thống nhận lúc **00:10 ngày 02/12** (giờ Việt Nam).

- Báo cáo **“việc đã xảy ra trong ngày nào?”** thường nhóm theo `occurred_at`.
- Báo cáo **“hệ thống nhận và xử lý trong ngày nào?”** thường nhóm theo `recorded_at`.

Cả hai đều hợp lệ **nếu đúng định nghĩa báo cáo**. Sự kiện đến trễ có thể làm thay đổi số liệu của ngày trước, nên báo cáo chốt kỳ phải có chính sách xử lý muộn và đối soát.

### 11.4. Truy cập đồng thời và thứ tự sự kiện

Giả sử hai giảng viên sửa cùng điểm gần như đồng thời. Cả hai đều đọc điểm 0, sau đó một người ghi 70 và người còn lại ghi 80. Nếu không có kiểm soát, hệ thống có thể có hai sự kiện nhưng trạng thái cuối phụ thuộc thứ tự ghi và thậm chí lệch với diễn giải mong muốn.

Các lựa chọn kiểm soát gồm:

- Ghi trong giao dịch với khóa hàng khi cần.
- Cập nhật có điều kiện dựa trên phiên bản hoặc giá trị hiện hành.
- Xác định thứ tự xử lý sự kiện và trường hợp đến muộn.
- Kiểm tra mối quan hệ giữa trạng thái mới và sự kiện đã ghi.

Đó là phần giao nhau giữa **mô hình thực thể**, **giao dịch ACID**, **độ cô lập** và **truy cập đồng thời** trong cơ sở dữ liệu. Chỉ tạo bảng sự kiện không tự giải quyết lỗi ghi đè.

## 12. Chuẩn hóa, lặp dữ liệu có chủ đích và tính chất của DBMS

### 12.1. Khi nào nên tách giá trị khỏi thực thể?

Theo tư duy chuẩn hóa, những thuộc tính phụ thuộc vào khóa của một thực thể nên được lưu tại nơi phù hợp. Ví dụ:

- `learners.full_name` thuộc học viên, không nên sao chép thành nguồn hiện tại duy nhất trong mọi `enrollments`.
- `courses.current_fee_vnd` thuộc giá đang áp dụng cho khóa.
- `enrollments.agreed_fee_vnd` thuộc **thỏa thuận tại lần đăng ký**, không phải bản sao “phải theo kịp” giá hiện tại.

Nếu chỉ lưu `course_id` và lấy `current_fee_vnd` mỗi khi cần xem hóa đơn cũ, báo cáo quá khứ có thể thay đổi khi học phí hiện tại đổi. Vì thế lưu **giá trị lịch sử chốt tại giao dịch** là một quyết định có lý do.

### 12.2. Giá trị có cấu trúc không buộc phải nhúng hoặc tạo bảng riêng

Một đối tượng giá trị như `Money(amount, currency)` có thể thành hai cột trong bảng quan hệ. Trong DBMS tài liệu, nó có thể thành đối tượng lồng nhau:

```json
{
  "enrollmentId": 1001,
  "agreedFee": {
    "amount": 450000,
    "currency": "VND"
  }
}
```

Cấu trúc vật lý khác nhau nhưng **ý nghĩa** vẫn là giá trị mô tả thỏa thuận của lượt đăng ký. Nếu “đồng tiền” có bảng mã, tỷ giá, quy tắc quy đổi riêng, có thể tạo thêm bảng tham chiếu; điều đó không khiến mỗi khoản tiền 450.000 trở thành thực thể độc lập.

### 12.3. Sự kiện không nhất thiết chỉ xuất hiện trong hệ quan hệ

Sự kiện có thể được lưu trong bảng quan hệ, collection tài liệu hoặc nhật ký sự kiện theo kiến trúc riêng. Điều cần giữ là:

- Định danh để phân biệt và chống xử lý trùng.
- Liên kết chính xác đến đối tượng nghiệp vụ.
- Loại sự kiện và dữ liệu của lần phát sinh.
- Thời gian và quy tắc thứ tự phù hợp.
- Cam kết lưu bền vững, tính toàn vẹn và kiểm soát quyền.

Trong cơ sở dữ liệu quan hệ, `PRIMARY KEY` và `FOREIGN KEY` hỗ trợ mạnh việc đảm bảo bản ghi và liên kết. Trong một số cơ sở dữ liệu tài liệu, tham chiếu được lưu như ID nhưng không tự có cơ chế FK tương đương; ứng dụng phải thiết kế kiểm soát liên kết phù hợp.

## 13. Những sai lầm mô hình hóa thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Dùng email làm danh tính duy nhất cho học viên | Đổi email khiến liên kết bị rối hoặc phải cập nhật rộng | ID ổn định làm PK, email là giá trị có thể đổi và ràng buộc riêng |
| Tạo bảng riêng cho mọi danh từ | Lược đồ phức tạp, nhiều `JOIN` không cần thiết | Phân biệt thuộc tính, đối tượng giá trị, thực thể có vòng đời |
| Coi điểm 0 là “chưa có điểm” | Báo cáo sai và mất thông tin | Phân biệt `0` với `NULL`; đặt quy tắc rõ |
| Chỉ lưu `final_score` | Không biết lịch sử sửa điểm, lý do và thời điểm | Lưu sự kiện sửa điểm khi nghiệp vụ cần |
| Coi một lần đăng ký là một dòng quan hệ không có vòng đời dù cần học lại và hoàn tiền | Khó phân biệt các lần và các điều khoản | Mô hình lượt đăng ký như thực thể liên kết |
| Lấy học phí hiện tại để tính khoản thu đã cam kết | Số tiền lịch sử đổi theo bảng giá mới | Lưu `agreed_fee_vnd` khi đăng ký |
| Ghi yêu cầu “hãy hoàn thành” thành sự kiện “đã hoàn thành” trước khi kiểm tra | Hệ thống lưu một sự thật không xảy ra | Chỉ ghi sự kiện sau khi nghiệp vụ được xác nhận |
| Đếm hàng sau khi JOIN với bảng sự kiện mà coi là số thực thể | Một thực thể có nhiều sự kiện bị đếm nhiều lần | Xác định grain; đếm từ bảng thực thể hoặc `DISTINCT` |
| Coi `recorded_at` là thời điểm sự kiện xảy ra | Báo cáo sai khi sự kiện đến muộn | Lưu và phân biệt cả hai khi cần |
| Cấp ID cho giá trị rồi kết luận nó là thực thể | Tách bảng sai mức trừu tượng | Xét danh tính, vòng đời và quy tắc nghiệp vụ |
| Suy ra mọi “event” là event sourcing | Thiết kế phức tạp ngoài yêu cầu | Phân biệt bảng lịch sử, audit và kiến trúc event sourcing |
| Chỉ dùng `UNIQUE(event_key)` và bỏ qua xử lý trùng toàn luồng | Có thể áp dụng tác động lặp hoặc bỏ qua nội dung mâu thuẫn | Idempotency cho toàn thao tác, kiểm tra payload và trạng thái |
| Ghi sự kiện và trạng thái bằng hai transaction không phối hợp | Một phía thành công, phía kia thất bại | Giao dịch chung khi cùng DBMS; outbox/workflow khi khác hệ thống |
| Lưu toàn bộ email, số điện thoại, địa chỉ trong mọi sự kiện | Phình dữ liệu và tăng rủi ro riêng tư | Chỉ lưu trường cần thiết, phân quyền và retention phù hợp |

## 14. Bài tập vận dụng

### Bài 1 — Phân loại thực thể, giá trị, sự kiện

Trong ứng dụng thư viện có các thông tin:

1. Một **cuốn sách vật lý** được dán mã tài sản và có thể chuyển giữa các kệ.
2. **Tên sách** “Cơ sở dữ liệu căn bản”.
3. **Vị trí kệ hiện tại** “A-12”.
4. “Cuốn sách đã được mượn lúc 09:00 ngày 15/12.”
5. Một **lượt mượn** có mã riêng, ngày đến hạn, người mượn và trạng thái.
6. “Cuốn sách đã được trả lúc 17:00.”

**Yêu cầu:** Phân loại từng mục.

**Gợi ý:** (1) và (5) là **thực thể** vì có danh tính/vòng đời; (2) và (3) là **giá trị mô tả**; (4) và (6) là **sự kiện**. Nếu một đầu sách có nhiều bản sao vật lý, cần phân biệt thực thể “đầu sách” và “bản sao/cuốn sách vật lý” theo nhu cầu nghiệp vụ.

### Bài 2 — Có cần tạo thực thể địa chỉ?

Một đơn hàng đã gửi đến “12 Lê Lợi, Đà Nẵng”. Khách đổi địa chỉ mặc định sau khi đặt. Hệ thống phải giữ nguyên địa chỉ giao trên đơn cũ.

**Yêu cầu:** Lưu địa chỉ ở đâu? Nó nhất thiết phải có bảng riêng với ID không?

**Gợi ý:** Lưu **bản chụp giá trị địa chỉ** gắn với đơn; không được chỉ tham chiếu giá trị mặc định hiện tại nếu lịch sử phải giữ nguyên. Không nhất thiết phải là thực thể; có thể lưu các cột địa chỉ trong bảng đơn hoặc cấu trúc phù hợp.

### Bài 3 — Đăng ký học lại

An đăng ký khóa SQL học kỳ mùa thu, học chưa đạt, rồi đăng ký lại chính khóa đó trong học kỳ mùa xuân.

**Yêu cầu:** Là cùng học viên và khóa học hay có thực thể mới? Khóa `UNIQUE(learner_id, course_id)` có phù hợp không?

**Gợi ý:** Vẫn là **cùng học viên** và **cùng khóa**, nhưng là **hai lượt đăng ký** khác nhau. Khóa duy nhất chỉ gồm hai cột sẽ chặn học lại; có thể thêm học kỳ hoặc lần học để định danh theo quy tắc mới.

### Bài 4 — Giá trị điểm và lịch sử sửa

Hệ thống hiện hiển thị điểm 80. Giảng viên muốn biết điểm ban đầu là 0 hay 60, ai sửa và lúc nào.

**Yêu cầu:** Chỉ có cột `final_score` có đủ không? Cần thêm thông tin nào?

**Gợi ý:** Không đủ. Cần lịch sử `ScoreRecorded`/`ScoreCorrected` hoặc cấu trúc audit phù hợp, với liên kết tới lượt đăng ký, điểm và thời điểm. Khi nghiệp vụ yêu cầu người sửa và lý do, cần ghi chúng có kiểm soát.

### Bài 5 — Phân biệt lệnh và sự kiện

Người dùng bấm “Đăng ký khóa học”, nhưng hệ thống từ chối vì khóa đã đủ chỗ.

**Câu hỏi:** Có nên ghi `EnrollmentActivated` như một sự kiện nghiệp vụ đã xảy ra không?

**Gợi ý:** Không. Đây là **yêu cầu bị từ chối**, chưa có đăng ký được kích hoạt. Có thể ghi log hoặc sự kiện riêng về việc đăng ký thất bại **nếu nghiệp vụ cần** và đặt tên đúng ý nghĩa, nhưng không được ghi sự kiện khẳng định kết quả thành công chưa xảy ra.

### Bài 6 — Đếm sai số lượt đăng ký

Một lượt đăng ký có bốn sự kiện. Truy vấn `JOIN enrollments` với `enrollment_events` rồi `COUNT(enrollment_id)` trả về 4.

**Câu hỏi:** Kết quả 4 là số gì? Muốn đếm lượt đăng ký phải làm sao?

**Gợi ý:** Đó là số hàng sau `JOIN` (tương ứng với số sự kiện của lượt đó). Đếm trực tiếp từ `enrollments` hoặc `COUNT(DISTINCT enrollment_id)` khi phù hợp.

### Bài 7 — Sự kiện đến muộn

Sự kiện hoàn thành khóa xảy ra lúc 23:50 ngày 31/12, nhưng hệ thống ghi nhận lúc 00:10 ngày 01/01 (cùng múi giờ).

**Yêu cầu:** Trong báo cáo “khóa hoàn thành theo ngày xảy ra” và báo cáo “sự kiện được nhận theo ngày”, sự kiện thuộc ngày nào?

**Gợi ý:** Báo cáo theo `occurred_at` ghi nhận **31/12**; báo cáo theo `recorded_at` ghi nhận **01/01**. Chọn theo định nghĩa nghiệp vụ và quy tắc chốt kỳ.

### Bài 8 — Phác thảo mô hình theo yêu cầu

Một ứng dụng đặt lịch khám cần biết bệnh nhân, bác sĩ, cuộc hẹn, triệu chứng mô tả, thời gian hẹn và lịch sử các lần dời lịch.

**Yêu cầu:** Hãy liệt kê các **thực thể**, **giá trị** và **sự kiện** có thể cần lưu. Nêu khóa và liên kết chính.

**Gợi ý:** Bệnh nhân, bác sĩ và cuộc hẹn thường là **thực thể**. Triệu chứng, thời điểm hẹn, trạng thái là **giá trị mô tả**. `AppointmentRescheduled` là **sự kiện** gắn `appointment_id` cùng thời gian cũ/mới và thời điểm thay đổi. Nếu cần bảo vệ dữ liệu khám chữa bệnh, phải bổ sung các quy tắc quyền truy cập và bảo mật phù hợp.

## 15. Tổng kết và bảng tự kiểm

Khi mô hình hóa một nghiệp vụ, hãy phân loại từ **ý nghĩa dữ liệu** trước khi chọn bảng:

| Câu hỏi tự kiểm | Nếu câu trả lời là “có” |
| --- | --- |
| Có cần biết **đúng đối tượng nào** ngay cả khi các thuộc tính thay đổi? | Xem xét một **thực thể** có danh tính ổn định |
| Chỉ cần biết **nội dung giá trị** hoặc tập các thành phần mô tả? | Xem xét **thuộc tính/đối tượng giá trị** |
| Cần biết **việc gì đã thực sự xảy ra**, khi nào, liên quan tới ai? | Xem xét **sự kiện nghiệp vụ** |
| Muốn biết đối tượng **hiện đang ở trạng thái nào**? | Lưu hoặc tính **trạng thái hiện tại** |
| Muốn biết **vì sao trạng thái có giá trị ấy** hoặc các lần thay đổi? | Cần **lịch sử sự kiện/audit** theo yêu cầu |
| Một hàng có thể tham gia nhiều liên kết và có thuộc tính/vòng đời riêng? | Xem xét **thực thể liên kết** |
| Giá trị hiện tại có thể thay đổi nhưng hợp đồng cũ phải giữ nguyên? | Lưu **giá trị chốt tại thời điểm giao dịch** |
| Nhiều sự kiện cùng liên quan một thực thể? | Định nghĩa **mức hạt báo cáo** trước khi đếm |

**Thực thể** trả lời câu hỏi *“đối tượng nào?”*; **giá trị mô tả** trả lời *“đặc điểm/giá trị gì?”*; **sự kiện nghiệp vụ** trả lời *“việc gì đã xảy ra?”*. Ba loại thông tin bổ sung cho nhau, nhưng không được thay thế nhau tùy tiện.

Phân biệt đúng chúng là điểm xuất phát cho việc tạo bảng và khóa, định nghĩa FK/CHECK/UNIQUE, tránh lặp dữ liệu không cần thiết, ghi nhận lịch sử và viết SQL tổng hợp không bị nhân bản. Từ nền tảng này, người học có thể tiếp tục các chủ đề của **DATABASE_FUNDAMENTALS** như chuẩn hóa, giao dịch, truy cập đồng thời, chỉ mục và lựa chọn mô hình lưu trữ phù hợp.
