# Ghi nhận quy tắc nghiệp vụ trong từ điển dữ liệu

> **Chương:** Thiết kế quan hệ  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn, chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và nguyên tắc chọn, kết nối, vận hành kho dữ liệu.

## 1. Vấn đề: hai người hiểu một trường theo hai cách

Một nền tảng đào tạo có trường `status` trong bảng `courses`. Lập trình viên A hiểu `status = 'OPEN'` là “khóa học đã công bố”; lập trình viên B hiểu là “còn nhận đăng ký”. Hai cách hiểu dẫn đến hai hành vi khác nhau:

- A hiển thị khóa học trong danh sách khi `status = 'OPEN'`.
- B cho phép đăng ký khi `status = 'OPEN'`, ngay cả khi đã hết chỗ.
- Bộ phận học vụ cho rằng khóa học vẫn có thể được công bố nhưng **tạm ngưng nhận đăng ký**.

Nếu không ghi lại ý nghĩa dữ liệu và quy tắc nghiệp vụ, các bên có thể viết SQL đúng cú pháp nhưng cho kết quả sai về mặt hệ thống.

Một ví dụ khác là cột `capacity`. Có người hiểu đó là **tổng số ghế**, người khác hiểu là **số ghế còn trống**. Nếu báo cáo và quy trình đăng ký dùng hai cách hiểu khác nhau, dữ liệu sẽ không nhất quán dù DBMS vẫn chạy bình thường.

**Từ điển dữ liệu (data dictionary)** là tài liệu có cấu trúc giải thích dữ liệu đang biểu diễn điều gì, được phép chứa những giá trị nào, liên kết với dữ liệu khác như thế nào và các quy tắc nghiệp vụ nào phải được giữ đúng. Nó tạo cầu nối giữa ngôn ngữ nghiệp vụ, mô hình quan hệ, DDL SQL, API, kiểm thử và vận hành.

**Ý chính:** ghi quy tắc vào từ điển dữ liệu giúp mọi người hiểu và kiểm chứng quy tắc; **chỉ ghi vào tài liệu chưa tự làm DBMS thực thi quy tắc**. Các bất biến cần được hiện thực bằng ràng buộc, giao dịch, logic ứng dụng hoặc cơ chế khác đúng với phạm vi của chúng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò, cấu trúc và giới hạn của một từ điển dữ liệu trong thiết kế quan hệ.
2. Viết định nghĩa nhất quán cho thực thể, thuộc tính, khóa, miền giá trị, tính bắt buộc và ý nghĩa của `NULL`.
3. Chuyển câu nói nghiệp vụ thành quy tắc **rõ đối tượng, điều kiện, ngoại lệ và thời điểm kiểm tra**.
4. Gán mã quy tắc, chủ sở hữu, nguồn phê duyệt, phiên bản, cách thực thi và bài kiểm thử.
5. Phân biệt quy tắc thực thi bằng `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY` với quy tắc cần giao dịch hoặc nghiệp vụ ứng dụng.
6. Dùng một ví dụ xuyên suốt để đối chiếu từ điển, sơ đồ ER, DDL và truy vấn SQL.
7. Phát hiện các trường hợp thiếu quy tắc, mâu thuẫn, thay đổi chính sách và “lệch” giữa tài liệu với hệ thống đang chạy.

## 2. Từ điển dữ liệu là gì và khác gì một sơ đồ ER?

Một từ điển dữ liệu có thể là bảng tính được quản lý, tệp YAML/Markdown có kiểm soát phiên bản, wiki, metadata catalog hoặc cơ sở dữ liệu metadata chuyên dụng. Hình thức không quan trọng bằng việc **định nghĩa rõ, có chủ sở hữu, truy vết được và được duy trì khi hệ thống thay đổi**.

| Công cụ/tài liệu | Trả lời câu hỏi gì? | Ví dụ |
|---|---|---|
| **Sơ đồ ER (ERD)** | Những loại thực thể nào tồn tại và liên kết 1:1, 1:N, N:M ra sao? | Một học viên có thể có nhiều đăng ký |
| **Từ điển dữ liệu** | Cột `enrolled_at` nghĩa là gì? Có `NULL` không? Đơn vị và nguồn là gì? | Thời điểm DB chấp nhận bản ghi đăng ký, dạng UTC có múi giờ |
| **Danh mục quy tắc nghiệp vụ** (*rule catalog*) | Điều kiện nào luôn phải đúng; ai quyết định và kiểm tra thế nào? | Một học viên không đăng ký cùng khóa hai lần |
| **DDL/schema DBMS** | DB đang có bảng/cột/ràng buộc nào? | `UNIQUE(learner_id, course_id)` |
| **Hợp đồng API** | Đầu vào/đầu ra mà một ứng dụng cung cấp là gì? | `POST /enrollments` cần `course_id` |
| **Bộ kiểm thử** | Làm sao chứng minh quy tắc đúng, kể cả dữ liệu sai và ghi đồng thời? | Gửi hai yêu cầu đăng ký cùng cặp ID |
| **Data catalog/lineage** | Dữ liệu được tạo, sao chép, biến đổi và dùng ở đâu? | `course_id` từ DB giao dịch sang bảng phân tích |

ERD thường giỏi diễn tả **quan hệ**, nhưng không đủ để ghi chi tiết: trường nào bắt buộc, một giá trị 0 nghĩa gì, thế nào là “khóa học mở”, quy tắc làm tròn, thời điểm áp dụng hoặc người chịu trách nhiệm. Ngược lại, từ điển dữ liệu có thể dẫn chiếu ERD thay vì vẽ lại mọi đường liên kết.

### 2.1. Từ điển logic và từ điển vật lý

- **Mức nghiệp vụ/khái niệm:** định nghĩa “học viên”, “lượt đăng ký”, “khóa học mở” bằng ngôn ngữ dễ hiểu, độc lập sản phẩm DB.
- **Mức logic:** thuộc tính, miền giá trị, khóa ứng viên, quan hệ và ràng buộc dưới mô hình quan hệ.
- **Mức vật lý:** tên schema/bảng/cột, kiểu PostgreSQL hay MySQL, chỉ mục, tên constraint, trigger, migration và các khác biệt triển khai.

Một mục từ điển tốt cho phép lần theo từ **quy tắc được phê duyệt** đến **cách DBMS hoặc ứng dụng thực thi**. Không nhất thiết nhét tất cả vào cùng một ô; có thể liên kết giữa các phần để tránh lặp dữ liệu.

### 2.2. Từ điển không chỉ là danh sách tên cột

Bảng chỉ có hai cột “Tên trường” và “Kiểu dữ liệu” có ích cho người đọc schema, nhưng **chưa đủ** nếu mục tiêu là ghi nhận quy tắc nghiệp vụ. Phải thêm ý nghĩa, điều kiện hợp lệ, lý do ngoại lệ, phạm vi, chủ sở hữu và cách chứng minh.

Ví dụ `capacity INTEGER` chưa cho biết:

- Đây là tổng sức chứa hay số ghế còn trống?
- Có thể bằng 0 không?
- Có giới hạn tối đa theo loại khóa học không?
- Được phép giảm sau khi học viên đã đăng ký không?
- Ai được sửa và việc sửa có cần duyệt không?
- Ở trạng thái khóa đã đóng, sức chứa còn áp dụng thế nào?

## 3. Thành phần của một mục từ điển dữ liệu

Không có một bộ cột bắt buộc cho mọi tổ chức, nhưng một mẫu thực dụng gồm các nhóm sau.

| Nhóm thông tin | Thuộc tính nên ghi | Tại sao cần? |
|---|---|---|
| **Định danh** | Tên nghiệp vụ, tên kỹ thuật, bảng, cột, mã metadata | Để chỉ đúng đối tượng |
| **Ngữ nghĩa** | Định nghĩa, phạm vi, ví dụ hợp lệ, điều không có nghĩa | Để tránh diễn giải khác nhau |
| **Kiểu và miền** | Kiểu logic, kiểu vật lý, độ dài, đơn vị, timezone, danh sách giá trị | Để thiết kế cột và API |
| **Sự hiện diện** | Có bắt buộc không, `NULL` mang ý nghĩa gì, giá trị mặc định | Để tránh nhầm thiếu với 0/rỗng |
| **Định danh/quan hệ** | PK, FK, UNIQUE, khóa tự nhiên, bảng tham chiếu, số lượng tham gia | Để bảo vệ toàn vẹn |
| **Quy tắc** | Mã quy tắc, tiền điều kiện, biểu thức, ngoại lệ, thời điểm áp dụng | Để truy vết kiểm tra |
| **Nguồn gốc** | Hệ thống tạo, nguồn chuẩn, tuyến biến đổi, nơi sử dụng | Để thống nhất dữ liệu |
| **Quản trị** | Chủ sở hữu nghiệp vụ, người quản lý kỹ thuật, mức nhạy cảm | Để phê duyệt và bảo vệ |
| **Vòng đời** | Phiên bản, trạng thái, ngày hiệu lực, thay đổi tương thích | Để quản lý migration |
| **Chứng minh** | Vị trí thực thi, mã constraint, đường dẫn kiểm thử, cách đối soát | Để tài liệu không tách rời thực tế |

Không phải trường nào cũng cần dùng hết trong bài tập nhập môn. Mục tiêu là xác định các **thông tin cốt lõi tối thiểu** và khả năng mở rộng khi hệ thống quan trọng hơn.

### 3.1. Mẫu mô tả một cột

Ví dụ cho cột `courses.capacity`:

| Trường metadata | Giá trị minh họa |
|---|---|
| Mã thuộc tính | `DD-COURSE-004` |
| Tên nghiệp vụ | Sức chứa tối đa của một lớp |
| Tên kỹ thuật | `courses.capacity` |
| Định nghĩa | Tổng số suất đăng ký được phép của lớp, không phải số suất còn trống |
| Miền giá trị | Số nguyên lớn hơn 0 |
| Kiểu PostgreSQL | `INTEGER NOT NULL` |
| Đơn vị | Suất đăng ký/học viên |
| `NULL` | Không cho phép |
| Default | Không tự đặt giá trị; phải có từ quyết định tạo lớp |
| Quy tắc liên quan | `BR-COURSE-001`, `BR-COURSE-003` |
| Người sở hữu nghiệp vụ | Bộ phận học vụ |
| Nguồn dữ liệu | Hệ thống quản lý khóa học |
| Thực thi | `CHECK (capacity > 0)` |
| Kiểm thử | Từ chối 0, -1, `NULL` |

Bản ghi này có thể được lưu trong một bảng quản trị metadata hoặc tài liệu. Từ điển còn cần định nghĩa **mục từ thuộc cấp bảng và quan hệ** vì không phải quy tắc nào cũng thuộc một cột.

### 3.2. Thuộc tính nên có ví dụ hợp lệ và không hợp lệ

Một định nghĩa như “Mã lớp học” chưa đủ. Nên bổ sung:

- **Hợp lệ:** `DB101`, `SQL-INTRO`.
- **Không hợp lệ:** chuỗi rỗng, có dấu cách không được phép, mã trùng.
- **Tình huống biên:** chữ hoa/chữ thường có được coi là khác nhau không?
- **Phạm vi duy nhất:** chỉ trong một học kỳ hay toàn nền tảng?
- **Giá trị thay đổi:** có được sửa mã lớp sau khi đã đăng ký không?

Ví dụ khiến một quy tắc vốn mơ hồ trở thành thứ có thể kiểm thử.

## 4. Tách định nghĩa dữ liệu khỏi quy tắc nghiệp vụ

Hai câu sau liên quan nhưng khác nhau:

> “`courses.capacity` là số suất đăng ký tối đa của một lớp.” — **Định nghĩa dữ liệu.**

> “Mỗi lớp phải có `capacity > 0` và không được có số đăng ký đang hoạt động vượt `capacity`.” — **Quy tắc nghiệp vụ.**

Định nghĩa cho biết **một giá trị nghĩa là gì**; quy tắc cho biết **điều gì được phép hoặc bắt buộc xảy ra**. Nhiều quy tắc có thể tham chiếu cùng một cột, và một quy tắc có thể liên quan nhiều bảng.

### 4.1. Các loại quy tắc thường cần ghi nhận

| Loại | Câu hỏi | Ví dụ |
|---|---|---|
| **Miền giá trị** | Giá trị nào hợp lệ? | `capacity > 0` |
| **Sự hiện diện** | Khi nào dữ liệu được thiếu? | `learner.full_name` không được `NULL` hoặc chỉ là dấu cách |
| **Tính duy nhất** | Thế nào được xem là hai bản ghi trùng? | `username` duy nhất trên toàn hệ |
| **Tính tham chiếu** | Có được trỏ đến thực thể không tồn tại? | Đăng ký phải tham chiếu lớp còn tồn tại |
| **Quan hệ tham gia** | Mỗi thực thể có bao nhiêu liên kết? | Mỗi đăng ký thuộc đúng một học viên và một lớp |
| **Điều kiện liên cột** | Các cột của cùng hàng ràng buộc nhau thế nào? | `seats_remaining <= capacity` |
| **Điều kiện liên hàng/bảng** | Tổng hợp nhiều hàng phải thỏa gì? | Tổng lượt đăng ký hợp lệ không vượt sức chứa |
| **Quy tắc thời gian** | Điều kiện áp dụng khi nào? | Chỉ nhận đăng ký trong khoảng mở cổng |
| **Quy tắc chuyển trạng thái** | Được chuyển từ trạng thái nào sang trạng thái nào? | Không xác nhận khi lớp đóng |
| **Quy tắc tính toán** | Giá trị được tính từ dữ liệu nào? | Tổng tiền = tổng số lượng × đơn giá theo quy định |
| **Quyền và phạm vi** | Ai có quyền xem/sửa? | Học viên chỉ đăng ký cho chính mình |
| **Vòng đời** | Lưu, hủy, ẩn hoặc xóa khi nào? | Giữ lịch sử đăng ký theo chính sách |

**Không nên ép mọi quy tắc vào một `CHECK`.** Một quy tắc liên quan nhiều hàng, nhiều hệ thống hoặc hành vi lịch sử đòi hỏi giải pháp khác.

### 4.2. Quy tắc nghiệp vụ không phải tất cả đều là bất biến của một hàng

Ví dụ:

- “Mã lớp chỉ gồm 3–16 ký tự in hoa, số và dấu gạch nối” → có thể kiểm tra cùng hàng.
- “Một học viên không có hai đăng ký trùng lớp” → ràng buộc duy nhất trên cặp khóa.
- “Số chỗ không bao giờ âm” → `CHECK` trên cột đếm.
- “Không vượt sức chứa khi nhiều người đăng ký đồng thời” → cần thiết kế giao dịch và kiểm soát mọi đường ghi.
- “Sau khi thanh toán, phải gửi email trong 5 phút” → phụ thuộc xử lý bất đồng bộ, không phải kiểm tra `CHECK` trên hàng.

Từ điển nên ghi **cơ chế thực thi phù hợp** chứ không biến mọi yêu cầu thành một ràng buộc SQL không thực hiện được.

## 5. Viết quy tắc nghiệp vụ thành một phát biểu có thể kiểm chứng

Một quy tắc tốt nên trả lời ít nhất bảy câu hỏi:

1. **Đối tượng:** áp dụng cho bảng, thực thể, giao dịch hay sự kiện nào?
2. **Điều kiện/kích hoạt:** trong trạng thái nào hoặc khi hành động nào xảy ra?
3. **Yêu cầu:** điều gì phải đúng, điều gì bị cấm?
4. **Ngoại lệ:** có trường hợp đặc biệt nào được chấp nhận không?
5. **Thời điểm kiểm tra:** khi nhập, khi commit, khi chuyển trạng thái hay theo lịch?
6. **Phạm vi:** trong một lớp, một học kỳ hay toàn hệ thống?
7. **Kết quả vi phạm:** từ chối, giữ trạng thái chờ, ghi cảnh báo hay gửi đối soát?

So sánh hai cách viết:

**Mơ hồ:** “Học viên không được đăng ký trùng.”

**Rõ hơn:**

> `BR-ENR-001` — Với mọi cặp `(learner_id, course_id)`, chỉ được có **tối đa một bản ghi đăng ký** trong bảng `enrollments`, không phụ thuộc thời điểm tạo. Khi yêu cầu mới trùng cặp, DBMS từ chối và API trả lỗi đã đăng ký. Quy tắc có hiệu lực cho toàn nền tảng.

Câu thứ hai xác định **khóa**, **phạm vi**, **ngữ nghĩa theo thời gian** và **xử lý lỗi**. Lưu ý chính sách “tối đa một bản ghi mọi thời điểm” là **giả định của ví dụ**. Nếu nghiệp vụ cho phép học lại và lưu nhiều lần đăng ký, phải sửa quy tắc thành “tối đa một bản ghi còn hiệu lực ở mỗi thời điểm” và thiết kế khóa/unique khác.

### 5.1. Mẫu bản ghi quy tắc

| Trường | Ví dụ |
|---|---|
| ID quy tắc | `BR-ENR-001` |
| Tên ngắn | Một học viên đăng ký một lớp tối đa một lần |
| Mô tả chính thức | Không tồn tại hai hàng cùng `(learner_id, course_id)` |
| Phạm vi | Toàn bộ bảng `enrollments` trong một hệ thống |
| Thời điểm áp dụng | Mọi `INSERT`/`UPDATE` tác động khóa |
| Ngoại lệ | Không |
| Chủ sở hữu nghiệp vụ | Trưởng bộ phận học vụ |
| Nguồn/định nghĩa | Quy chế đăng ký phiên bản được phê duyệt |
| Phương thức bảo đảm | `PRIMARY KEY (learner_id, course_id)` |
| Kiểm tra ở ứng dụng | Cảnh báo đăng ký trùng, xử lý lỗi unique |
| Kiểm thử | Hai `INSERT` cùng cặp ID, kể cả khi đồng thời |
| Trạng thái | Approved / Implemented / Tested |
| Phiên bản | `1.0`, ngày hiệu lực theo quy trình phát hành |

Tên người hoặc chức danh trong mẫu là vai trò minh họa, không phải quy định chung. Tổ chức có thể dùng ID liên kết tới công cụ quản lý yêu cầu thay vì chép nguyên đặc tả dài vào bảng.

## 6. Ví dụ xuyên suốt: học viên, khóa học và đăng ký

Ta dùng mô hình nhỏ gồm ba thực thể:

- `LEARNER`: học viên có tài khoản.
- `COURSE`: lớp/khóa học được mở đăng ký.
- `ENROLLMENT`: một lần ghi nhận học viên đăng ký một lớp.

Sơ đồ ER logic:

```mermaid
erDiagram
    LEARNER ||--o{ ENROLLMENT : registers
    COURSE ||--o{ ENROLLMENT : receives
    LEARNER {
        bigint learner_id PK
        string username UK
        string full_name
    }
    COURSE {
        bigint course_id PK
        string course_code UK
        string title
        int capacity
        int seats_remaining
        string status
    }
    ENROLLMENT {
        bigint learner_id PK,FK
        bigint course_id PK,FK
        datetime enrolled_at
    }
```

Cách đọc:

- Một học viên có thể có **0 đến nhiều** đăng ký.
- Mỗi đăng ký phải thuộc **đúng một** học viên.
- Một khóa học có thể có **0 đến nhiều** đăng ký.
- Mỗi đăng ký phải thuộc **đúng một** khóa học.

Trong phạm vi bài, ta chọn quy tắc **một cặp học viên–khóa học có tối đa một bản ghi đăng ký xuyên suốt vòng đời**. Nếu lớp có quy trình hủy/đăng ký lại, cần thiết kế lại phần này; đây là điểm từ điển dữ liệu phải ghi rõ, không được để mỗi lập trình viên tự đoán.

### 6.1. Những câu hỏi phải được trả lời trước khi tạo bảng

| Câu hỏi | Quyết định của ví dụ |
|---|---|
| Username có phân biệt hoa/thường? | Chỉ chấp nhận ký tự chữ thường ASCII, số và `_` |
| Một username có thể trùng không? | Không, duy nhất toàn nền tảng |
| Tên hiển thị có thể thiếu không? | Không; cũng không chỉ chứa dấu cách |
| Mã khóa học có thể trùng không? | Không, duy nhất toàn nền tảng |
| Lớp có thể có sức chứa bằng 0 không? | Không |
| `seats_remaining` nghĩa gì? | Số chỗ chưa được giữ, thuộc khoảng 0..capacity |
| Mỗi học viên có thể có nhiều đăng ký cùng lớp không? | Không theo chính sách ví dụ |
| Khi nào nhận đăng ký? | Khi lớp `OPEN` và còn chỗ |
| Ai được phép ghi đăng ký? | Backend đã xác thực, phân quyền và sử dụng giao dịch |
| Khi hết chỗ, xử lý thế nào? | Không ghi đăng ký; trả kết quả từ chối có thể hiểu |

Ghi rõ các quyết định này **trước DDL** giúp việc đặt tên cột, khóa và logic đồng thời trở nên có cơ sở.

## 7. Từ điển dữ liệu ở cấp bảng

Một mục cấp bảng cần cho biết **mỗi hàng đại diện cho cái gì**, khi nào tồn tại và được quản lý bởi ai.

| Bảng | Mỗi hàng đại diện cho | Khóa chính | Nguồn ghi chính | Ghi chú vòng đời |
|---|---|---|---|---|
| `learners` | Một hồ sơ học viên trong nền tảng | `learner_id` | Dịch vụ tài khoản | Có thể tách trạng thái hoạt động khỏi lịch sử |
| `courses` | Một lớp/đợt mở đăng ký được định danh riêng | `course_id` | Dịch vụ quản lý đào tạo | `OPEN`/`CLOSED` là trạng thái nhận đăng ký của ví dụ |
| `enrollments` | Một cặp học viên–lớp đã được ghi nhận | `(learner_id, course_id)` | Dịch vụ đăng ký | Ví dụ không hỗ trợ nhiều bản ghi cùng cặp |

**Chú ý cách định nghĩa “khóa học”:** có tổ chức dùng một thực thể `COURSE` đại diện cho môn học như “SQL căn bản” được mở nhiều kỳ; khi đó cần thêm thực thể `COURSE_OFFERING` hoặc `CLASS_SECTION` cho **đợt mở đăng ký**. Trong ví dụ, `COURSE` được quy ước là **một đợt/lớp có sức chứa riêng**. Từ điển phải ghi điều này để tránh nhầm “môn học” và “lớp được mở”.

### 7.1. Thuộc tính bắt buộc ở cấp bảng

Một số thông tin nên có trong từ điển cấp bảng:

- **Mục đích:** bảng hỗ trợ quy trình nào?
- **Đơn vị một hàng (grain):** một học viên, một lớp, một đăng ký hay một sự kiện?
- **Khóa ứng viên:** các tổ hợp thuộc tính phân biệt hàng.
- **Quan hệ và số lượng tham gia:** liên kết nào là bắt buộc/tùy chọn?
- **Tần suất và quyền ghi:** ai sở hữu và luồng nào được phép thay đổi?
- **Trạng thái/vòng đời:** tạo mới, cập nhật, đóng, lưu trữ, xóa.
- **Chính sách bảo mật/lưu giữ:** thuộc phạm vi nào, mức nhạy cảm ra sao?
- **Quy tắc tham chiếu:** được phép xóa hàng cha khi đã có hàng con không?

Nếu không xác định “mỗi hàng là gì”, một bảng dễ bị dùng để trộn **thực thể**, **trạng thái hiện tại** và **lịch sử sự kiện**, gây khó chuẩn hóa và truy vấn.

## 8. Từ điển dữ liệu ở cấp cột: một ví dụ hoàn chỉnh

Dưới đây là phiên bản rút gọn nhưng đủ để chuyển sang DDL. Từ điển thực tế có thể bổ sung mã cột, owner, ngày hiệu lực và liên kết test ở mỗi hàng.

### 8.1. Bảng `learners`

| Cột | Định nghĩa nghiệp vụ | Kiểu PostgreSQL | Bắt buộc | Miền/khóa |
|---|---|---|---|---|
| `learner_id` | Định danh kỹ thuật ổn định của một học viên | `BIGINT` | Có | PK, sinh bởi identity |
| `username` | Tên đăng nhập duy nhất, dạng chữ thường ASCII theo quy định | `VARCHAR(40)` | Có | 3–40 ký tự `[a-z0-9_]`, unique |
| `full_name` | Tên hiển thị của học viên | `VARCHAR(120)` | Có | Sau khi bỏ dấu cách đầu/cuối để kiểm tra, phải còn nội dung |

### 8.2. Bảng `courses`

| Cột | Định nghĩa nghiệp vụ | Kiểu PostgreSQL | Bắt buộc | Miền/khóa |
|---|---|---|---|---|
| `course_id` | ID kỹ thuật của **một đợt lớp** | `BIGINT` | Có | PK, identity |
| `course_code` | Mã lớp công khai | `VARCHAR(16)` | Có | 3–16 ký tự in hoa ASCII, số, dấu `-`; unique |
| `title` | Tên hiển thị lớp | `VARCHAR(200)` | Có | Không chỉ là dấu cách |
| `capacity` | Tổng số chỗ được phép giữ | `INTEGER` | Có | Lớn hơn 0 |
| `seats_remaining` | Số chỗ chưa được giữ tại trạng thái hiện tại | `INTEGER` | Có | Từ 0 đến `capacity` |
| `status` | Trạng thái cho phép đăng ký | `VARCHAR(12)` | Có | `OPEN` hoặc `CLOSED` |

### 8.3. Bảng `enrollments`

| Cột | Định nghĩa nghiệp vụ | Kiểu PostgreSQL | Bắt buộc | Miền/khóa |
|---|---|---|---|---|
| `learner_id` | Học viên của lượt đăng ký | `BIGINT` | Có | FK đến `learners`; một phần PK |
| `course_id` | Lớp mà học viên đăng ký | `BIGINT` | Có | FK đến `courses`; một phần PK |
| `enrolled_at` | Thời điểm DB ghi nhận lượt đăng ký | `TIMESTAMPTZ` | Có | Mặc định từ DB, hiển thị theo múi giờ giao diện |

**Quy ước thời gian:** `TIMESTAMPTZ` của PostgreSQL biểu diễn thời điểm có múi giờ trong cách xử lý của DBMS; biểu diễn hiển thị phụ thuộc thiết lập timezone. Từ điển nên chỉ ra **ý nghĩa thời điểm**, nguồn đồng hồ, mức độ chính xác và quy tắc hiển thị/chuyển đổi, không chỉ ghi mỗi kiểu dữ liệu.

### 8.4. Ngữ nghĩa của `NULL` phải được ghi tường minh

Với các cột mẫu, tất cả cột dữ liệu được khai báo bắt buộc. Nhưng trong hệ thật, các cột như `completed_at` hoặc `phone_verified_at` có thể được phép `NULL`.

Một mục từ điển nên ghi cả:

- **Cho phép `NULL`?** Có/không.
- **Nếu có, nghĩa là gì?** Chưa hoàn thành, chưa được ghi nhận hay không áp dụng?
- **Có khác chuỗi rỗng/0 không?** Có.
- **Quy tắc chuyển từ `NULL` sang giá trị thực?** Ai và khi nào cập nhật?
- **Báo cáo sẽ đếm thế nào?** `COUNT(*)`, `COUNT(column)` và các phép tổng hợp xử lý thiếu dữ liệu khác nhau.

Nếu không ghi các quy ước này, báo cáo rất dễ biến “chưa chấm” thành điểm 0 hoặc “chưa có ngày kết thúc” thành ngày mặc định.

## 9. Danh mục quy tắc có mã ID: nối nghiệp vụ và thiết kế

Từ điển dữ liệu nên có **một danh mục quy tắc liên kết** thay vì viết cùng một quy tắc bằng nhiều câu không thống nhất trong mô tả từng cột.

| Mã | Quy tắc nghiệp vụ (giả định cho ví dụ) | Đối tượng | Điểm cưỡng chế chính |
|---|---|---|---|
| `BR-LRN-001` | Username bắt buộc, 3–40 ký tự thường ASCII/số/`_` | `learners.username` | `NOT NULL` + `CHECK` |
| `BR-LRN-002` | Username duy nhất toàn nền tảng | `learners.username` | `UNIQUE` |
| `BR-LRN-003` | Tên học viên có ít nhất một ký tự nội dung sau kiểm tra trim | `learners.full_name` | `NOT NULL` + `CHECK` |
| `BR-CRS-001` | Mã lớp hợp lệ và không trùng | `courses.course_code` | `CHECK` + `UNIQUE` |
| `BR-CRS-002` | Sức chứa lớp phải lớn hơn 0 | `courses.capacity` | `NOT NULL` + `CHECK` |
| `BR-CRS-003` | Số chỗ còn lại từ 0 đến sức chứa | `courses.seats_remaining` | `NOT NULL` + `CHECK` |
| `BR-CRS-004` | Trạng thái chỉ `OPEN` hoặc `CLOSED` | `courses.status` | `NOT NULL` + `CHECK` |
| `BR-ENR-001` | Không tồn tại hai đăng ký trùng cặp học viên–lớp | `enrollments` | Khóa chính kết hợp |
| `BR-ENR-002` | Mỗi đăng ký tham chiếu học viên và lớp đang tồn tại | Hai FK của `enrollments` | `FOREIGN KEY` |
| `BR-ENR-003` | Chỉ đăng ký khi lớp `OPEN` và còn chỗ | Luồng tạo đăng ký | Ghi có điều kiện + giao dịch |
| `BR-ENR-004` | Hệ thống không chấp nhận quá `capacity` đăng ký | `courses` + `enrollments` | Giao dịch/kiểm soát mọi đường ghi + đối soát |
| `BR-SEC-001` | Người học chỉ có thể đăng ký cho chính mình, trừ quyền được cấp | API đăng ký | Backend xác thực/ủy quyền |

**Lưu ý:** tên và ID `BR-*` là ví dụ để người học luyện thao tác quản trị. ID trong một dự án thực phải ổn định và không được tái sử dụng cho hai quy tắc khác nhau.

### 9.1. Không coi mọi mục là một câu lệnh DDL

Ví dụ `BR-CRS-002` có thể được thực thi trực tiếp bằng `CHECK (capacity > 0)`. Nhưng `BR-ENR-004` phụ thuộc nhiều hàng: nếu hai học viên đăng ký đồng thời, một câu `SELECT COUNT(*)` kiểm tra trước rồi `INSERT` có thể sai do race condition.

Mục từ điển cần nói rõ **“DB constraint”, “giao dịch ở server”, “phân quyền”, “kiểm thử đồng thời”** hoặc “cần quy trình đối soát” thay vì ghi chung chung “kiểm tra backend” và xem như đã hoàn thành.

### 9.2. Ghi lý do của quy tắc, không chỉ biểu thức

Ví dụ:

- `BR-LRN-002` — **Lý do:** mỗi username xác định một tài khoản đăng nhập trong hệ.
- `BR-ENR-001` — **Lý do:** chính sách hiện tại không cho phép một học viên có nhiều hồ sơ đăng ký cùng một lớp.
- `BR-ENR-003` — **Lý do:** tránh vượt sức chứa và ghi vào lớp đã đóng.
- `BR-SEC-001` — **Lý do:** giới hạn quyền theo danh tính học viên.

Khi quy tắc phải thay đổi, người bảo trì có thể xem **vì sao nó tồn tại**, không chỉ sửa cú pháp SQL.

## 10. Chuyển quy tắc thành DDL PostgreSQL

Đây là một hiện thực ví dụ của từ điển dữ liệu ở trên. Cú pháp dùng **PostgreSQL**, không mặc định chạy nguyên vẹn trên mọi DBMS.

```sql
CREATE TABLE learners (
    learner_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR(40) NOT NULL,
    full_name VARCHAR(120) NOT NULL,

    CONSTRAINT uq_learner_username UNIQUE (username),
    CONSTRAINT ck_learner_username_format
        CHECK (username ~ '^[a-z0-9_]{3,40}$'),
    CONSTRAINT ck_learner_full_name_nonblank
        CHECK (char_length(btrim(full_name)) > 0)
);

CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code VARCHAR(16) NOT NULL,
    title VARCHAR(200) NOT NULL,
    capacity INTEGER NOT NULL,
    seats_remaining INTEGER NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'OPEN',

    CONSTRAINT uq_course_code UNIQUE (course_code),
    CONSTRAINT ck_course_code_format
        CHECK (course_code ~ '^[A-Z0-9-]{3,16}$'),
    CONSTRAINT ck_course_title_nonblank
        CHECK (char_length(btrim(title)) > 0),
    CONSTRAINT ck_course_capacity
        CHECK (capacity > 0),
    CONSTRAINT ck_course_remaining
        CHECK (seats_remaining BETWEEN 0 AND capacity),
    CONSTRAINT ck_course_status
        CHECK (status IN ('OPEN', 'CLOSED'))
);

CREATE TABLE enrollments (
    learner_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_enrollments PRIMARY KEY (learner_id, course_id),
    CONSTRAINT fk_enrollments_learner FOREIGN KEY (learner_id)
        REFERENCES learners (learner_id),
    CONSTRAINT fk_enrollments_course FOREIGN KEY (course_id)
        REFERENCES courses (course_id)
);
```

### 10.1. Tên constraint giúp truy vết về quy tắc

Khi một `INSERT` bị từ chối, backend thường có thể biết **loại lỗi và tên ràng buộc**. Nếu từ điển ghi rõ:

```text
BR-LRN-002 -> uq_learner_username -> test_unique_username
BR-CRS-003 -> ck_course_remaining  -> test_remaining_range
BR-ENR-001 -> pk_enrollments       -> test_duplicate_enrollment
BR-ENR-002 -> fk_enrollments_*     -> test_missing_parent
```

thì nhóm phát triển có thể nối nhanh lỗi DBMS với **lý do nghiệp vụ** và thông điệp API phù hợp.

Tránh nhúng quá nhiều logic vào tên constraint: tên nên ổn định, rõ ràng, tuân theo quy ước hệ thống và giới hạn độ dài DBMS.

### 10.2. Kiểu dữ liệu cũng là một phần của quy tắc

Một quy tắc “số chỗ không âm” không nên được lưu dưới một `VARCHAR` chỉ để rồi chuyển kiểu ở mọi truy vấn. `INTEGER` phù hợp cho số suất nguyên; `TIMESTAMPTZ` phù hợp khi `enrolled_at` biểu diễn một thời điểm; `VARCHAR` phù hợp với mã lớp vốn không dùng để tính toán.

**Từ điển phải ghi cả ý nghĩa và kiểu**: một bảng có thể dùng kiểu SQL hợp lệ nhưng không phản ánh đúng miền nghiệp vụ.

### 10.3. `CHECK` và vấn đề `NULL`

Trong SQL, `CHECK` chỉ từ chối khi biểu thức là `FALSE`, còn `TRUE` hoặc `UNKNOWN` được chấp nhận. Nếu bỏ `NOT NULL` ở `capacity`, biểu thức `capacity > 0` với `NULL` trả `UNKNOWN`, có thể vượt qua `CHECK`.

Bởi vậy, từ điển cần ghi **hai quy tắc riêng** nếu cần: “không được thiếu” và “phải lớn hơn 0”. DDL cũng cần cả `NOT NULL` và `CHECK`.

## 11. Quy tắc xuyên bảng: ghi rõ giới hạn của DDL

Quy tắc `BR-ENR-004` nói tổng đăng ký không vượt sức chứa. Nó **không được DBMS bảo đảm hoàn toàn** chỉ bằng `CHECK (seats_remaining BETWEEN 0 AND capacity)` và FK.

Giả sử còn đúng một chỗ, hai học viên cùng đăng ký:

```text
Thời điểm T1: Request A đọc seats_remaining = 1
Thời điểm T2: Request B đọc seats_remaining = 1
Thời điểm T3: A quyết định "còn chỗ"
Thời điểm T4: B cũng quyết định "còn chỗ"
Thời điểm T5: Cả hai đều cố ghi đăng ký
```

Đây là **lỗi kiểm tra trước–ghi sau** (*check-then-act race*). Nếu chỉ ghi “backend kiểm tra còn chỗ”, từ điển đang bỏ sót điều kiện quan trọng về đồng thời.

### 11.1. Mô tả quy tắc đủ để triển khai

Một mục đầy đủ hơn của `BR-ENR-003`:

| Trường | Nội dung |
|---|---|
| Sự kiện | Nhận yêu cầu tạo đăng ký mới |
| Tiền điều kiện | Người dùng có quyền, học viên/lớp tồn tại |
| Điều kiện nghiệp vụ | `courses.status = 'OPEN'` và `seats_remaining > 0` |
| Hiệu ứng nếu thành công | Giảm một chỗ, thêm đúng một đăng ký |
| Tính nguyên tử | Hai thay đổi cùng commit hoặc cùng rollback |
| Đồng thời | Hai yêu cầu tranh ghế cuối không được cùng thành công |
| Trùng đăng ký | DB từ chối trùng khóa; API phân loại lỗi |
| Phương thức thực thi | Cập nhật có điều kiện dưới giao dịch và khóa phù hợp |
| Kiểm thử | 2–N request song song cho lớp còn 1 chỗ |
| Điều kiện vận hành | Mọi đường thêm/xóa/điều chỉnh đăng ký phải theo cùng quy trình |

Định nghĩa rõ **điều gì là thành công** và **điều gì bị từ chối** còn quan trọng hơn một đoạn mã SQL duy nhất.

### 11.2. Ví dụ ghi nguyên tử dùng PostgreSQL

Một cách thực hiện minh họa là `UPDATE` giữ chỗ có điều kiện và `INSERT` phụ thuộc kết quả trong **cùng một câu lệnh**:

```sql
-- $1 là course_id, $2 là learner_id do backend bind.
WITH seat_reserved AS (
    UPDATE courses
       SET seats_remaining = seats_remaining - 1
     WHERE course_id = $1
       AND status = 'OPEN'
       AND seats_remaining > 0
     RETURNING course_id
)
INSERT INTO enrollments (course_id, learner_id)
SELECT course_id, $2
FROM seat_reserved
RETURNING learner_id, course_id, enrolled_at;
```

Cách diễn giải:

- Nếu lớp không mở hoặc hết chỗ, `UPDATE` trả **0 hàng**, nên `INSERT` không thêm gì. API phải xem đây là kết quả không thành công, không được báo “Đã đăng ký”.
- Nếu câu lệnh thêm đăng ký vi phạm FK hoặc khóa chính, hiệu ứng giữ chỗ trong cùng câu lệnh được rollback theo tính nguyên tử của câu lệnh PostgreSQL.
- Khi có hai request cùng muốn lấy chỗ cuối, việc cập nhật cùng hàng khóa học được DBMS điều phối; câu lệnh thứ hai không được tự trừ ghế dưới 0 chỉ vì đã đọc giá trị cũ.
- Nếu backend còn nhiều thao tác khác phải đi cùng việc đăng ký, cần tổ chức chúng trong một **transaction** thích hợp và xử lý rollback.
- Khi xóa một đăng ký hoặc tăng/giảm sức chứa, cũng phải quy định thao tác tương ứng với `seats_remaining`; nếu đường ghi khác trực tiếp thêm hàng mà không giữ chỗ, bộ đếm và đăng ký có thể lệch nhau.

**Phân biệt:** quy tắc “còn chỗ” thực hiện ở ứng dụng để báo sớm cho người dùng, nhưng quyết định cuối phải xuất phát từ **thao tác ghi trên trạng thái được DB bảo vệ**. Đếm số đăng ký từ client trước khi `INSERT` không phải biện pháp đủ mạnh dưới đồng thời.

### 11.3. Không phải mọi yêu cầu xuyên hệ thống đều thuộc database

Nếu đăng ký còn phụ thuộc xác nhận thanh toán từ một dịch vụ khác, giao dịch của DB đăng ký **không thể tự rollback giao dịch của dịch vụ thanh toán**. Từ điển cần dẫn chiếu quy tắc nghiệp vụ tới trạng thái quy trình, xử lý retry, idempotency, outbox hoặc cơ chế bù trừ theo kiến trúc.

Từ điển có thể ghi rằng một đăng ký `CONFIRMED` phải tương ứng với một thanh toán hợp lệ, nhưng cần mô tả **ai xác nhận, ở trạng thái nào, trong bao lâu và xử lý ngoại lệ ra sao**. Không nên gắn nhãn “đã được DB bảo đảm” cho một quy tắc vượt ra ngoài giao dịch DB.

## 12. Ghi nhận quy tắc tính toán và dữ liệu dẫn xuất

Không phải mọi cột đều là giá trị người dùng nhập. Một số trường **được tính từ các trường khác**:

- Tổng tiền đơn hàng từ số lượng, đơn giá, thuế và giảm giá.
- Số chỗ còn lại từ sức chứa và số đăng ký đã được ghi nhận.
- Tỷ lệ hoàn thành học phần từ số bài hoàn thành và số bài bắt buộc.
- Tuổi hiện tại từ ngày sinh và ngày tham chiếu.

Với dữ liệu dẫn xuất, từ điển cần ghi:

| Trường cần xác định | Ví dụ cho `seats_remaining` |
|---|---|
| Công thức logic | `capacity - số chỗ đã giữ` |
| “Đã giữ” là trạng thái nào? | Trong ví dụ: mọi hàng `enrollments` đều giữ chỗ |
| Nguồn dữ liệu | `courses.capacity` và `enrollments` |
| Thời điểm cập nhật | Đồng thời với việc thêm/xóa đăng ký |
| Đơn vị | Suất/học viên |
| Độ chính xác | Số nguyên, không âm |
| Có lưu vật lý không? | Có, như một bộ đếm được quản lý giao dịch |
| Cách đối soát | So với số hàng đăng ký tương ứng |
| Chủ sở hữu quy tắc | Nhóm học vụ và nhóm dịch vụ đăng ký |

### 12.1. Công thức đúng nhưng dữ liệu vẫn có thể lệch

Giả sử `capacity = 10`, `seats_remaining = 3`. Ta suy ra đang có bảy suất đã giữ, **nếu** quy trình luôn cập nhật đồng bộ. Nếu một công cụ import thêm đăng ký mà không giảm bộ đếm, quy tắc bị vi phạm dù `CHECK (0 <= seats_remaining <= capacity)` vẫn đúng.

Một câu truy vấn đối soát PostgreSQL:

```sql
SELECT
    c.course_id,
    c.capacity,
    c.seats_remaining,
    COUNT(e.learner_id) AS enrollment_count
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id, c.capacity, c.seats_remaining
HAVING c.seats_remaining <> c.capacity - COUNT(e.learner_id);
```

Nếu câu truy vấn trả hàng, có chênh lệch giữa bộ đếm và số đăng ký theo **giả định dữ liệu hiện tại**. Tuy nhiên, nếu sản phẩm có trạng thái giữ chỗ tạm thời, hủy, hoàn tiền hoặc đặt chỗ chờ, công thức cần thay đổi đúng nghiệp vụ. Đây là lý do từ điển phải nêu rõ **ngữ nghĩa của “số chỗ đã giữ”**.

### 12.2. Khi nào lưu và khi nào tính lại?

Lưu `seats_remaining` giúp kiểm tra chỗ còn lại nhanh và hỗ trợ cập nhật nguyên tử trên một hàng, nhưng phải duy trì nhất quán với đăng ký. Tính `capacity - COUNT(enrollments)` theo yêu cầu tránh một bản sao bộ đếm, nhưng với cạnh tranh có thể cần khóa, cách bảo vệ chống vượt chỗ và tối ưu truy vấn.

Đây là một đánh đổi thiết kế; từ điển nên ghi rõ **trường gốc**, **trường dẫn xuất**, **công thức** và **lý do lưu dữ liệu dẫn xuất**, thay vì xem tất cả cột độc lập ngang nhau.

## 13. Quy tắc thời gian, phạm vi và ngoại lệ

Một phát biểu “học viên chỉ được đăng ký khi lớp còn mở” còn mơ hồ nếu không quy định **khi nào và theo đồng hồ nào**.

Một phiên bản chính xác hơn:

> `BR-ENR-005` — Yêu cầu đăng ký mới chỉ được chấp nhận khi trạng thái lớp là `OPEN` **tại thời điểm thao tác ghi được xử lý**, trong khoảng thời gian đăng ký được phê duyệt; nếu yêu cầu đang chờ và lớp đóng trước khi ghi, thao tác bị từ chối.

Nếu có `registration_opens_at` và `registration_closes_at`:

- Có bao gồm đúng thời điểm mở/đóng không? Ví dụ `start <= now < end`.
- Timestamp lưu theo UTC/kiểu có múi giờ hay ngày giờ địa phương?
- Giờ lấy từ DB, backend hay từ thiết bị người dùng?
- Có ngoại lệ do quản trị viên cấp quyền không?
- Quy tắc dựa vào **thời điểm gửi yêu cầu** hay **thời điểm commit**?

Từ điển phải giải thích cả **thời điểm có hiệu lực của dữ liệu** và **thời điểm áp dụng quy tắc**. Không nên chỉ ghi “trong giờ đăng ký”.

### 13.1. Phạm vi duy nhất phải xác định cụ thể

“Username là duy nhất” cần biết:

- Duy nhất trong một lớp, một tổ chức thuê dịch vụ hay toàn nền tảng?
- Có phân biệt chữ hoa/thường không?
- Username đã ngừng hoạt động có được tái sử dụng không?
- Quy tắc thay đổi khi hợp nhất hai hệ thống không?

Ví dụ DDL hiện tại đặt `UNIQUE(username)` trên bảng chung, tức duy nhất **trong bảng** theo ngữ nghĩa so sánh của DB. Nếu là hệ đa khách thuê (*multi-tenant*), có thể cần `UNIQUE(tenant_id, username)`. Quy tắc nghiệp vụ phải nêu trước khi quyết định khóa.

### 13.2. Ngoại lệ phải có giới hạn và dấu vết

Một quy tắc như “Không cho đăng ký sau hạn” có thể có ngoại lệ “cán bộ học vụ được mở muộn trong vòng 48 giờ”. Phải ghi rõ:

- Ai có quyền phê duyệt?
- Ngoại lệ áp dụng cho những lớp nào?
- Có cần ghi lý do và log phê duyệt không?
- Ngoại lệ cho phép bỏ qua **điều kiện thời gian** hay cả điều kiện **sức chứa**?
- Có thể dùng lại ngoại lệ nhiều lần không?

Không nên ghi đơn giản “quản trị viên có thể bỏ qua tất cả điều kiện”, vì dễ phá bất biến và khó kiểm toán.

## 14. Phân loại mức độ thực thi và kiểm thử

Một danh mục quy tắc hữu dụng nên phân biệt **quy tắc chỉ được mô tả** với quy tắc đã có thực thi và kiểm thử.

Một luồng trạng thái minh họa:

```text
DRAFT
  ↓ được bộ phận nghiệp vụ thẩm định
APPROVED
  ↓ có mã thực thi và migration liên kết
IMPLEMENTED
  ↓ đã có kiểm thử chức năng, dữ liệu lỗi, đồng thời khi cần
VERIFIED
  ↓ hệ thống ngừng áp dụng, lưu lịch sử
RETIRED
```

Không nên gán `VERIFIED` chỉ vì có một câu `CHECK` trong tài liệu. Cần chỉ ra **bài kiểm thử đã chạy**, môi trường và kết quả có thể tra cứu.

### 14.1. Ma trận truy vết từ quy tắc sang nơi thực thi

| Quy tắc | UI/Backend | DBMS | Kiểm thử |
|---|---|---|---|
| `BR-LRN-001` | Hiển thị yêu cầu username | `ck_learner_username_format` + `NOT NULL` | Chuỗi rỗng/độ dài biên/chữ hoa |
| `BR-LRN-002` | Báo trùng dễ hiểu | `uq_learner_username` | Hai `INSERT` cùng username, kể cả đồng thời |
| `BR-CRS-003` | Hiển thị số ghế | `ck_course_remaining` | Ghi -1; ghi lớn hơn capacity |
| `BR-ENR-001` | Cảnh báo đã đăng ký | `pk_enrollments` | Thêm cặp ID trùng |
| `BR-ENR-002` | Kiểm tra ID đầu vào | Hai FK | Đăng ký cho ID không tồn tại |
| `BR-ENR-003` | Kiểm tra quyền + thông báo hết chỗ | Ghi có điều kiện dưới giao dịch | Hai người tranh chỗ cuối |
| `BR-SEC-001` | Kiểm tra người gọi có quyền | Quyền DB/RLS có thể bổ sung | Một học viên đăng ký thay người khác |

Cột `DBMS` có thể chứa **constraint**, transaction/stored procedure, trigger, RLS, index hoặc một dẫn chiếu tới cách thực hiện khác. Nếu không có bảo đảm ở DB, không được ghi “DB constraint” cho đẹp bảng.

### 14.2. Truy vết hai chiều

- **Từ yêu cầu đến mã:** `BR-ENR-001` → tên constraint → migration tạo bảng → test.
- **Từ mã về yêu cầu:** thấy `pk_enrollments` hoặc một điều kiện `WHERE status = 'OPEN'` → tìm quy tắc nào phê duyệt.
- **Từ lỗi vận hành đến nguyên nhân:** khi DB trả lỗi unique, backend đối chiếu mã ràng buộc để báo “Đã đăng ký lớp này”.

Truy vết hai chiều giúp phát hiện **quy tắc bị mất thực thi** sau khi refactor hoặc **đoạn mã còn tồn tại** dù chính sách đã thay đổi.

## 15. Ví dụ kiểm thử có thể suy từ từ điển

Từ điển cần làm phát sinh các ca kiểm thử, không chỉ phục vụ tài liệu.

### 15.1. Dữ liệu hợp lệ

```sql
INSERT INTO learners (username, full_name)
VALUES ('mai_anh', 'Mai Anh')
RETURNING learner_id;

INSERT INTO courses
    (course_code, title, capacity, seats_remaining, status)
VALUES ('SQL-INTRO', 'SQL căn bản', 2, 2, 'OPEN')
RETURNING course_id;
```

Ứng dụng lấy ID thực tế từ `RETURNING` rồi gọi quy trình đăng ký an toàn. Không nên giả định ID luôn bằng 1 vì sequence có thể đã được sử dụng.

### 15.2. Dữ liệu sai cần bị từ chối

```sql
-- PostgreSQL: mỗi câu dưới đây cố ý vi phạm một ràng buộc.
-- Thực thi riêng trong database thử nghiệm.

-- Tên đăng nhập quá ngắn.
INSERT INTO learners (username, full_name)
VALUES ('ab', 'Mai Anh');

-- Tên đăng nhập có chữ hoa ngoài miền được phép.
INSERT INTO learners (username, full_name)
VALUES ('Mai_Anh', 'Mai Anh');

-- Tên hiển thị chỉ có khoảng trắng.
INSERT INTO learners (username, full_name)
VALUES ('mai_anh2', '   ');

-- Sức chứa không hợp lệ.
INSERT INTO courses
    (course_code, title, capacity, seats_remaining)
VALUES ('SQL-BAD', 'SQL kiểm thử', 0, 0);

-- Số chỗ còn lại vượt sức chứa.
INSERT INTO courses
    (course_code, title, capacity, seats_remaining)
VALUES ('SQL-BAD2', 'SQL kiểm thử', 2, 3);
```

Các lỗi minh họa không nên chạy liên tiếp trong một transaction PostgreSQL đã chuyển sang trạng thái lỗi mà không `ROLLBACK`. Đây là **test dữ liệu xấu có chủ đích**, không phải lệnh để dùng trên hệ thống thật.

### 15.3. Kiểm thử tính duy nhất

Từ điển ghi `BR-LRN-002` → thử:

- Ghi cùng username hai lần.
- Ghi đồng thời từ hai kết nối.
- Ghi tên khác hoa/thường: với quy tắc chỉ nhận chữ thường ASCII, một giá trị chữ hoa phải bị từ chối bởi `CHECK` trước khi bàn tới unique.
- Nếu thay chính sách cho phép Unicode/case-insensitive, phải cập nhật test và quy tắc normalization/unique tương ứng.

### 15.4. Kiểm thử tham chiếu và đồng thời

Từ `BR-ENR-002` và `BR-ENR-003`, thử:

- `INSERT` đăng ký khi `learner_id` không tồn tại → vi phạm FK.
- `INSERT` đăng ký khi `course_id` không tồn tại → vi phạm FK.
- Hai yêu cầu cùng học viên/lớp → chỉ được có một bản ghi đăng ký.
- Hai học viên khác nhau cùng đăng ký lớp còn một chỗ → tối đa một thao tác thành công.
- Giao dịch bị rollback sau khi giữ chỗ → không được để mất chỗ.
- API timeout sau commit không rõ kết quả → retry phải tránh ghi trùng.

Các trường hợp đồng thời cần chạy **gần như cùng lúc**, không chỉ gọi tuần tự rồi kết luận hệ thống an toàn.

## 16. Quản trị vòng đời của từ điển dữ liệu

Từ điển chỉ hữu ích nếu luôn phản ánh **chính sách đang có hiệu lực** và cách hệ thống thực thi.

### 16.1. Chủ sở hữu nghiệp vụ và chủ sở hữu kỹ thuật

- **Business owner:** quyết định và phê duyệt ý nghĩa, quy tắc, ngoại lệ. Ví dụ trưởng bộ phận học vụ phê duyệt “một người được đăng ký lại cùng khóa hay không”.
- **Data steward / người quản trị dữ liệu:** bảo đảm tính nhất quán thuật ngữ, chất lượng mô tả và quy trình cập nhật.
- **Technical owner:** bảo đảm schema, migration, API, chỉ mục, kiểm thử và giám sát triển khai quy tắc.
- **Security/privacy owner:** tư vấn quyền truy cập, phân loại nhạy cảm, lưu giữ và chia sẻ khi áp dụng.
- **Người dùng dữ liệu:** phản hồi khi định nghĩa gây hiểu sai hoặc báo cáo sử dụng không đúng.

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ, nhưng **quyền phê duyệt ý nghĩa nghiệp vụ** và **trách nhiệm triển khai kỹ thuật** cần rõ ràng.

### 16.2. Thay đổi chính sách đăng ký lại: một ví dụ migration

Giả sử quy tắc cũ `BR-ENR-001` cấm hai hàng cùng `(learner_id, course_id)`. Một năm sau, học vụ quyết định **cho phép học viên học lại**, nhưng mỗi thời điểm chỉ có **tối đa một đăng ký ACTIVE** cho một lớp.

Nếu chỉ xóa `PRIMARY KEY (learner_id, course_id)` thì có thể vô tình cho phép vô hạn đăng ký trùng. Thay đổi đúng phải xem lại:

1. **Định nghĩa một hàng:** giờ đại diện cho **một lần đăng ký**, không còn “một cặp học viên–lớp”.
2. **Khóa chính:** có thể thêm `enrollment_id` hoặc `attempt_no` vào định danh.
3. **Trạng thái:** cần `ACTIVE`, `CANCELED` hoặc khái niệm vòng đời tương đương.
4. **Tính duy nhất:** chỉ một đăng ký `ACTIVE` cho mỗi cặp, có thể dùng partial unique index trên PostgreSQL.
5. **Tính sức chứa:** một học viên hủy và đăng ký lại phải cập nhật ghế nhất quán.
6. **API và báo cáo:** endpoint cũ, số lượt đăng ký, số học viên phân biệt có thể thay đổi nghĩa.
7. **Dữ liệu quá khứ:** chuyển dữ liệu cũ và gán định danh mới có truy vết.
8. **Kiểm thử và tài liệu:** sửa mã quy tắc/phiên bản, cập nhật test và hợp đồng dữ liệu.

Ví dụ **một mảnh** của thiết kế mới trên PostgreSQL (không phải migration hoàn chỉnh):

```sql
-- Với bảng enrollments ĐÃ có enrollment_id, learner_id, course_id, status.
CREATE UNIQUE INDEX uq_one_active_enrollment
    ON enrollments (learner_id, course_id)
    WHERE status = 'ACTIVE';
```

Đây là ràng buộc tối đa một đăng ký **ACTIVE** cho mỗi cặp, nhưng không tự định nghĩa cách hủy, giữ chỗ, chuyển trạng thái hoặc xử lý khi hai yêu cầu thay đổi trạng thái đồng thời. Ví dụ này chỉ minh họa **ảnh hưởng của thay đổi quy tắc tới khóa và ràng buộc**. Không chạy đoạn chỉ mục trên cấu trúc bảng cũ chưa được thay đổi.

### 16.3. Kiểm soát thay đổi theo chu trình

```mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ thay đổi"] --> B["Rà soát từ điển và quy tắc liên quan"]
    B --> C["Phê duyệt ngữ nghĩa, phạm vi, ngoại lệ"]
    C --> D["Thiết kế schema / API / migration"]
    D --> E["Kiểm thử dữ liệu cũ và cạnh tranh"]
    E --> F["Triển khai có kiểm soát"]
    F --> G["Đối soát và giám sát"]
    G --> H["Cập nhật trạng thái, phiên bản và tài liệu tham chiếu"]
```

Từ điển cần có **phiên bản/nhật ký thay đổi**. Không nên sửa một dòng định nghĩa rồi để các báo cáo và API cũ hoạt động theo nghĩa trước đó mà không ai biết.

## 17. Các lỗi thường gặp khi ghi nhận quy tắc

**“Từ điển dữ liệu chỉ cần tên cột và kiểu.”** Thiếu ý nghĩa nghiệp vụ, `NULL`, đơn vị, miền giá trị, nguồn gốc và quy tắc thì khó thiết kế nhất quán.

**“Câu ‘không được trùng’ là đủ rõ.”** Chưa đủ nếu không biết trùng theo cột nào, phạm vi nào, có phân biệt hoa/thường không và bản ghi đã hủy có được tái sử dụng hay không.

**“Có mô tả trong từ điển nghĩa là DB đã bảo đảm.”** Tài liệu không tự thực thi. Cần DDL, giao dịch, code và test tương ứng.

**“Bảng có FK thì ERD và quy tắc nghiệp vụ đã được thực thi toàn bộ.”** FK bảo đảm tham chiếu, không tự bảo đảm mọi điều kiện min/max, lịch sử trạng thái, sức chứa hoặc quyền truy cập.

**“Có `CHECK (score >= 0)` là chắc chắn cột không thiếu.”** Với `NULL`, so sánh cho `UNKNOWN`, `CHECK` có thể chấp nhận. Cần `NOT NULL` khi bắt buộc hiện diện.

**“Số chỗ còn lại chính là sức chứa.”** Không đúng theo định nghĩa của ví dụ. Một giá trị là **tổng sức chứa**, một giá trị là **số suất chưa được giữ**.

**“Chỉ cần kiểm tra ở backend trước khi ghi.”** Các request có thể đồng thời đọc cùng trạng thái cũ; cần ràng buộc/ghi nguyên tử theo phạm vi.

**“Quy tắc ở mọi tổ chức giống nhau.”** “Mã học viên”, “khóa học”, “lượt đăng ký”, “đã hoàn thành” có thể có ngữ nghĩa khác nhau. Đừng chép quy tắc mà bỏ qua nguồn phê duyệt.

**“Mọi ngoại lệ đều có thể giải quyết bằng quyền admin.”** Ngoại lệ phải có loại, phạm vi, người phê duyệt và cơ chế ghi nhận rõ ràng; không được tự ý phá bất biến.

**“Một công thức trong báo cáo là đủ; không cần ghi định nghĩa thời gian.”** Cùng công thức nhưng phạm vi ngày, timezone hoặc cách xử lý hủy có thể khiến kết quả khác nhau.

**“Thay đổi quy tắc chỉ cần sửa tài liệu.”** Cần phân tích tác động lên schema, migration, dữ liệu cũ, API, kiểm thử, báo cáo và vận hành.

**“Mọi quy tắc nghiệp vụ nên chuyển thành trigger.”** Trigger có thể hữu ích cho một số bất biến nhưng làm tăng độ phức tạp và phải kiểm tra hiệu năng, đồng thời, quyền và khả năng quan sát. Ưu tiên ràng buộc khai báo khi đủ.

## 18. Bài tập thực hành

### Bài 1. Viết định nghĩa cột

Một bảng có cột `reserved_count INTEGER`. Yêu cầu: “số lượng đã được giữ” nhưng chưa rõ có tính giữ chỗ tạm thời hay không.

**Hỏi:** Bạn cần hỏi ít nhất những điều gì trước khi đặt `CHECK`?

*Gợi ý đáp án:* Đơn vị đếm, trạng thái nào được tính là “giữ”, giá trị có thể `NULL` không, phạm vi lớp/đợt mở, thời điểm cập nhật, nguồn dữ liệu và quy tắc hoàn tác khi hủy. `CHECK (reserved_count >= 0)` chỉ bảo vệ miền giá trị, không tự xác định “giữ” nghĩa là gì.

### Bài 2. Biến câu mơ hồ thành quy tắc

Câu mơ hồ: “Mỗi học viên chỉ được đăng ký một lần.”

**Hỏi:** Viết lại thành quy tắc có đối tượng, phạm vi, thời điểm và ngoại lệ.

*Đáp án tham khảo:* “Trong cùng một đợt lớp, không tồn tại hai bản ghi đăng ký có cùng `(learner_id, course_id)` ở bất kỳ thời điểm nào; quy tắc áp dụng cả khi hủy, không có ngoại lệ. Nếu có yêu cầu học lại thì cần tạo một đợt lớp khác.” Đây là một chính sách có thể chọn, không phải chân lý cho mọi nền tảng.

### Bài 3. Chọn nơi thực thi

Điền phương thức phù hợp cho:

1. Username không `NULL`.
2. Username duy nhất.
3. Đăng ký phải thuộc học viên có thật.
4. Không vượt sức chứa khi hai người tranh chỗ cuối.
5. Học viên chỉ đăng ký cho chính mình.

*Đáp án:* (1) `NOT NULL`; (2) `UNIQUE`/chỉ mục phù hợp; (3) `FOREIGN KEY`; (4) thao tác ghi có điều kiện, giao dịch và mọi đường ghi thống nhất; (5) xác thực và phân quyền backend, có thể có quyền DB/RLS bổ sung.

### Bài 4. Phân biệt NULL và 0

Cột `final_grade INTEGER` được phép chưa có khi bài chưa chấm. Một người đề xuất lưu 0 thay `NULL` để `AVG(final_grade)` dễ chạy.

*Đáp án:* Không nên nếu 0 là điểm thật hợp lệ. `NULL` mang nghĩa “chưa chấm”; giá trị 0 mang nghĩa “đã chấm và được 0”. Thay thế làm sai phân tích và phải được quyết định theo nghiệp vụ.

### Bài 5. Lập mục từ điển cột

Hãy tạo mục từ điển cho `courses.course_code` gồm tên, định nghĩa, kiểu, miền, `NULL`, tính duy nhất, ví dụ, owner và cách kiểm thử.

*Gợi ý:* Dùng định nghĩa ở mục 8; nêu rõ mã lớp định danh một **đợt mở**, không phải môn học chung, và thử mã thiếu, mã không hợp lệ, mã trùng.

### Bài 6. Phân biệt DDL và bất biến liên hàng

Trong schema mẫu có `CHECK (seats_remaining BETWEEN 0 AND capacity)`. Hai nhân viên khác nhau có thể cùng đăng ký thành công trong lúc chỉ còn một chỗ nếu backend thực hiện `SELECT` trước rồi hai lệnh ghi riêng không?

*Đáp án:* Có nguy cơ nếu con đường ghi không được bảo vệ nguyên tử. CHECK bảo vệ số chỗ không âm nhưng không tự bảo đảm số hàng đăng ký và bộ đếm luôn khớp. Cần giao dịch và cập nhật có điều kiện, đồng thời không cho đường ghi khác bỏ qua.

### Bài 7. Ánh xạ quy tắc sang kiểm thử

Cho quy tắc `BR-ENR-001`: một cặp học viên–lớp xuất hiện tối đa một lần.

**Hỏi:** Nêu hai bài kiểm thử, trong đó một bài kiểm thử đồng thời.

*Đáp án:* (1) Thêm cùng cặp hai lần tuần tự, lần hai bị từ chối. (2) Hai kết nối cố thêm cùng cặp gần như đồng thời, tối đa một bản ghi được commit; backend xử lý lỗi unique/idempotency.

### Bài 8. Phạm vi duy nhất của username

Một nền tảng bắt đầu phục vụ nhiều tổ chức. Mỗi tổ chức được phép có tài khoản tên `admin` riêng. Quy tắc `UNIQUE(username)` cũ cần xem lại thế nào?

*Đáp án:* Định nghĩa khóa duy nhất theo phạm vi tổ chức, ví dụ `UNIQUE(tenant_id, username)`, bảo vệ `tenant_id` và kiểm soát quyền. Cập nhật từ điển, schema, API, migration và test dữ liệu cũ.

### Bài 9. Ngày hiệu lực và múi giờ

Một lớp nhận đăng ký đến “23:59 ngày cuối tháng”. Cách mô tả đó đã đủ dùng chưa?

*Đáp án:* Chưa. Cần chỉ rõ múi giờ, phút/giây/nanogiây, điều kiện bao gồm hay không bao gồm mốc đóng, nguồn đồng hồ và quy tắc khi request đã gửi nhưng giao dịch chưa ghi. Thường có thể diễn đạt bằng cận trên loại trừ `now < registration_closes_at` ở một múi giờ và thời điểm thống nhất.

### Bài 10. Thay đổi quy tắc học lại

Ban đầu `PRIMARY KEY (learner_id, course_id)`. Nay cho phép học viên hủy rồi đăng ký lại cùng lớp. Cần thay đổi gì?

*Gợi ý đáp án:* Định nghĩa lại đơn vị một hàng thành một lần đăng ký, thêm định danh lượt, có trạng thái, đặt quy tắc tối đa một lượt ACTIVE, cập nhật sức chứa, chỉnh migration, API và test. Không chỉ xóa primary key rồi bỏ mặc dữ liệu trùng.

### Bài 11. Viết đường truy vết

Từ `BR-LRN-002` “username duy nhất”, hãy viết chuỗi từ yêu cầu đến vận hành.

*Đáp án minh họa:* `BR-LRN-002` → `learners.username` → `uq_learner_username` → migration tạo `UNIQUE` → test thêm trùng và concurrent insert → backend phân loại unique violation → API trả thông điệp phù hợp → giám sát số lỗi xung đột.

### Bài 12. Lỗi báo cáo do định nghĩa khác nhau

Bộ phận học vụ báo “100 học viên”; nhóm kỹ thuật báo “120 đăng ký”. Có chắc một bên sai không?

*Đáp án:* Không. Có thể 100 học viên phân biệt tạo ra 120 lượt đăng ký. Cần xác định **đơn vị một hàng (grain)**, chỉ tiêu định nghĩa “học viên”, “đăng ký”, cách lọc trạng thái, thời gian và truy vấn đếm `COUNT(DISTINCT learner_id)` so với `COUNT(*)`.

### Bài 13. Xử lý ngoại lệ

Giảng viên được phép đăng ký thêm một học viên sau hạn. Hệ thống có nên tạm tắt mọi ràng buộc trên `enrollments`?

*Đáp án:* Không. Ngoại lệ thời gian phải có người phê duyệt và giới hạn. PK/FK, quy tắc trùng, sức chứa và quyền vẫn cần bảo vệ; nếu có ngoại lệ sức chứa riêng thì phải được phê duyệt và triển khai có kiểm toán.

### Bài 14. Rà soát dữ liệu cũ trước migration

Từ điển mới yêu cầu `capacity > 0`, nhưng bảng cũ có một số lớp `capacity = 0`. Có nên chạy `ALTER TABLE ... ADD CHECK` rồi tự động sửa mọi lớp về 1?

*Đáp án:* Không tự động nếu chưa xác định ý nghĩa các lớp cũ. Cần thống kê, trao đổi chủ sở hữu nghiệp vụ, sửa/backfill theo chính sách, cập nhật đường ghi mới và triển khai ràng buộc theo khả năng DBMS; ghi nhật ký/đối soát cần thiết.

## 19. Checklist khi bàn giao từ điển dữ liệu

Trước khi chấp nhận một mô hình quan hệ được triển khai, hãy rà lại:

- [ ] Mỗi bảng có định nghĩa **một hàng đại diện cho gì**.
- [ ] Mỗi cột có tên, ý nghĩa, kiểu, đơn vị, miền giá trị và ví dụ.
- [ ] Các trường nullable ghi rõ **khi nào và vì sao giá trị thiếu**.
- [ ] Khóa chính, khóa ứng viên, FK và quy tắc duy nhất được xác định.
- [ ] Các quan hệ ERD đã được chuyển thành ràng buộc đúng phạm vi, gồm bắt buộc/tùy chọn.
- [ ] Mỗi quy tắc nghiệp vụ quan trọng có **ID, mô tả kiểm chứng được, owner, phiên bản và nguồn phê duyệt**.
- [ ] Quy tắc xuyên hàng/bảng ghi rõ cơ chế giao dịch, đường ghi và kiểm thử đồng thời.
- [ ] Quy tắc về thời gian ghi rõ timezone, cận và thời điểm áp dụng.
- [ ] Quy tắc về quyền không bị nhầm với FK hoặc ID khó đoán.
- [ ] Quy tắc về dữ liệu dẫn xuất ghi nguồn, công thức, cách cập nhật và đối soát.
- [ ] Có đường truy vết từ quy tắc đến DDL, API, migration và test.
- [ ] Mọi thay đổi schema/chính sách có đánh giá dữ liệu hiện tại và người phê duyệt.
- [ ] Những điều **chưa được cưỡng chế** được đánh dấu trung thực, không gán trạng thái “đã bảo đảm”.
- [ ] Có quy trình phát hiện chênh lệch giữa từ điển, schema đang chạy và kết quả nghiệp vụ.

## 20. Ghi nhớ

- **Từ điển dữ liệu** là hợp đồng ngữ nghĩa nối nghiệp vụ với mô hình quan hệ và hệ thống chạy thực tế; nó cần nhiều hơn tên và kiểu của cột.
- **Định nghĩa dữ liệu** trả lời giá trị có nghĩa gì; **quy tắc nghiệp vụ** trả lời điều gì phải đúng, ở phạm vi nào và khi nào.
- Mỗi quy tắc nên có **mã ID ổn định, đối tượng, điều kiện, ngoại lệ, chủ sở hữu, nơi thực thi và bài kiểm thử**.
- Những bất biến về khóa, miền giá trị và tham chiếu thường phù hợp với `NOT NULL`, `CHECK`, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`.
- Những bất biến **xuyên hàng/bảng, trạng thái và cạnh tranh** cần thiết kế giao dịch, thao tác ghi nguyên tử và kiểm soát đường ghi; không thể chỉ ghi “backend kiểm tra”.
- Quy tắc về `NULL`, thời gian, đơn vị, trạng thái và phạm vi duy nhất cần được viết rõ vì chúng là nguồn gốc phổ biến của lỗi báo cáo và tính toàn vẹn.
- **Tài liệu không tự cưỡng chế dữ liệu**; phải liên kết từ điển với DDL, migration, API, kiểm thử và giám sát.
- Từ điển phải được **duy trì có phiên bản** khi quy tắc thay đổi, nhất là những thay đổi làm ảnh hưởng khóa hoặc ý nghĩa của một hàng.

Ghi nhận quy tắc nghiệp vụ trong từ điển dữ liệu giúp đội ngũ thiết kế, lập trình, kiểm thử, phân tích và vận hành cùng hiểu một hệ thống theo **một ngôn ngữ dữ liệu chung**. Khi mỗi định nghĩa có thể truy vết đến ràng buộc và bài kiểm thử tương ứng, mô hình quan hệ không chỉ đúng về hình thức mà còn giữ đúng ý nghĩa nghiệp vụ khi hệ thống phát triển.
