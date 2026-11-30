# Thực hành bảo mật có trách nhiệm và tôn trọng phạm vi được phép

Một sinh viên phát hiện trang quản lý học tập có đường dẫn trông giống giao diện quản trị. Liệu việc trang đó có thể truy cập từ Internet có đồng nghĩa sinh viên được phép thử đăng nhập, dò tìm đường dẫn khác hoặc kiểm tra dữ liệu của người dùng? **Không.** Khả năng kỹ thuật để gửi yêu cầu đến một hệ thống không đồng nghĩa với quyền thực hiện thử nghiệm trên hệ thống đó.

Bảo mật máy tính là một lĩnh vực vừa có tính kỹ thuật vừa có tính trách nhiệm nghề nghiệp. Người làm bảo mật cần hiểu dữ liệu được biểu diễn và lưu trữ ra sao, các điều kiện logic được kiểm tra thế nào, thuật toán có thể sai ở đâu, hệ điều hành quản lý quyền gì, mạng chuyển yêu cầu giữa những bên nào và cơ sở dữ liệu thực thi truy vấn như thế nào. Nhưng hiểu kỹ thuật thôi chưa đủ: phải biết **mình được phép làm gì, nhằm mục đích gì, với dữ liệu nào, trong thời gian nào và khi nào cần dừng lại**.

Bài học tập trung vào những nguyên tắc phòng vệ, quy trình kiểm tra an toàn và cách xử lý phát hiện bảo mật có trách nhiệm. Các ví dụ thực hành dùng dữ liệu giả lập trong môi trường do người học kiểm soát.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao bảo mật, quyền riêng tư, an toàn vận hành và niềm tin của người dùng là một phần của trách nhiệm nghề nghiệp.
2. Phân biệt xác thực, phân quyền, quyền sở hữu hệ thống và **sự cho phép kiểm tra bảo mật**.
3. Xác định phạm vi được phép từ văn bản hoặc quy trình ủy quyền: tài sản, tài khoản, phương pháp, thời gian, giới hạn tải, dữ liệu, bên thứ ba và cách báo cáo.
4. Áp dụng tư duy ranh giới tin cậy để nhận diện rủi ro trong phần mềm, hệ điều hành, mạng và cơ sở dữ liệu.
5. Thực hiện kiểm tra phòng vệ bằng dữ liệu tổng hợp trong môi trường thử nghiệm được cấp quyền; dừng đúng lúc khi gặp hệ thống hoặc dữ liệu ngoài phạm vi.
6. Mô tả cách ghi nhận, báo cáo, khắc phục và xác minh vấn đề bảo mật mà hạn chế gây thêm thiệt hại.

## 2. Vì sao bảo mật gắn với trách nhiệm nghề nghiệp?

Hệ thống máy tính thường phục vụ người không trực tiếp kiểm tra được cách phần mềm hoạt động. Người học gửi thông tin cá nhân cho nền tảng giáo dục; người bệnh tin rằng hồ sơ chỉ được nhân viên có trách nhiệm truy cập; doanh nghiệp dựa vào cơ sở dữ liệu để quản lý đơn hàng. Một lỗi bảo mật có thể làm lộ thông tin, thay đổi kết quả, gián đoạn dịch vụ và gây thiệt hại lan sang nhiều bên.

Ba mục tiêu kinh điển của an toàn thông tin là **CIA**:

| Mục tiêu | Ý nghĩa | Ví dụ trên nền tảng học tập |
|---|---|---|
| **Confidentiality — Tính bí mật** | Người hoặc tiến trình không có quyền không được biết thông tin được bảo vệ | Học viên A không thể xem điểm riêng của học viên B |
| **Integrity — Tính toàn vẹn** | Dữ liệu và hoạt động không bị thay đổi trái phép hay ngoài ý muốn | Điểm đánh giá không thể bị sửa bằng yêu cầu giả mạo |
| **Availability — Tính sẵn sàng** | Dịch vụ đủ khả năng hoạt động khi người dùng cần | Học viên có thể nộp bài trong giờ cao điểm và được hỗ trợ khi hệ thống lỗi |

Ba mục tiêu có quan hệ với nhau nhưng không thay thế nhau. Mã hóa có thể giúp bảo vệ bí mật dữ liệu, nhưng không tự ngăn tài khoản hợp lệ sửa điểm trái thẩm quyền. Sao lưu có thể hỗ trợ khôi phục sau sự cố, nhưng không tự bảo vệ nội dung bản sao lưu khỏi truy cập trái phép.

Bên cạnh CIA, người làm nghề còn phải chú ý:

- **Quyền riêng tư:** thu thập, sử dụng, chia sẻ và lưu trữ dữ liệu cá nhân đúng mục đích, với biện pháp bảo vệ phù hợp.
- **Tính an toàn:** hạn chế rủi ro đối với sức khỏe, sinh kế và quyền lợi khi hệ thống liên quan đến dịch vụ thiết yếu.
- **Trách nhiệm giải trình:** có đầu mối chịu trách nhiệm, dấu vết quyết định và cách khắc phục khi xảy ra lỗi.
- **Khả năng tiếp cận:** biện pháp bảo vệ không vô tình khóa người dùng hợp pháp, chẳng hạn người dùng công nghệ hỗ trợ hoặc kết nối mạng yếu.

Một biện pháp kỹ thuật tốt phải được đánh giá trong **bối cảnh tác động**. Ví dụ, giới hạn tốc độ giúp giảm nguy cơ lạm dụng, nhưng giới hạn quá chặt có thể khiến nhiều người dùng chung một mạng trường học không nộp bài được.

## 3. Các khái niệm dễ nhầm: quyền truy cập, quyền kiểm tra và phạm vi

### 3.1. Xác thực không phải phân quyền

- **Xác thực (authentication):** hệ thống kiểm tra người hoặc dịch vụ đang yêu cầu là ai, thông qua tài khoản, phiên đăng nhập hay phương thức xác thực phù hợp.
- **Phân quyền (authorization):** sau khi biết chủ thể là ai, hệ thống quyết định chủ thể đó có quyền thực hiện **hành động cụ thể đối với tài nguyên cụ thể** hay không.
- **Kiểm soát truy cập (access control):** các cơ chế thực thi quyết định phân quyền, chẳng hạn chính sách vai trò, quyền đối tượng và kiểm tra tại máy chủ.
- **Ủy quyền kiểm tra bảo mật:** chủ sở hữu hoặc người có thẩm quyền hợp lệ cho phép một hoạt động kiểm tra với phạm vi và điều kiện rõ ràng.

Đăng nhập thành công vào một trang web chỉ cho phép thực hiện các chức năng mà tài khoản được cấp quyền. Nó **không tự động cho phép** dò thử tài khoản khác, khai thác lỗi, đọc dữ liệu của người khác, kiểm tra máy chủ đằng sau dịch vụ hoặc quét hạ tầng của nhà cung cấp.

**Có thể quan sát một hệ thống** cũng khác với **được phép thử nghiệm lên hệ thống**. Một địa chỉ Internet công khai hoặc API phản hồi yêu cầu không phải là lời mời kiểm thử.

### 3.2. Thế nào là phạm vi được phép?

Phạm vi (scope) là phần tài sản, hoạt động và điều kiện đã được chấp thuận. Trong công việc bảo mật, phạm vi nên xác định được bằng thông tin cụ thể, có thể đối chiếu và còn hiệu lực.

| Thành phần phạm vi | Cần làm rõ | Ví dụ về giới hạn |
|---|---|---|
| Chủ thể cho phép | Ai có thẩm quyền với hệ thống và quyền phê duyệt? | Trưởng nhóm vận hành được giao quyền cho môi trường kiểm thử |
| Mục tiêu | Hoạt động kiểm tra nhằm tìm hiểu điều gì? | Xác minh học viên chỉ xem được ghi chú của chính mình |
| Tài sản | Ứng dụng, dịch vụ, tên miền, môi trường và API cụ thể nào? | Chỉ môi trường thử nghiệm được chỉ định |
| Tài khoản | Tài khoản nào được sử dụng? | Hai tài khoản giả lập do nhóm cung cấp |
| Dữ liệu | Loại dữ liệu nào được phép xem, tạo, thay đổi? | Chỉ hồ sơ tổng hợp, không có thông tin người thật |
| Phương pháp | Loại kiểm tra nào được phép? | Kiểm tra logic phân quyền với bộ trường hợp đã duyệt |
| Tải và thời gian | Giới hạn tần suất, khung giờ, dung lượng? | Tải thấp trong giờ kiểm thử đã thống nhất |
| Thành phần liên quan | Dịch vụ nhà cung cấp, hệ thống tích hợp, đối tác có nằm trong quyền cho phép không? | Không kiểm tra trực tiếp dịch vụ bên thứ ba |
| Giới hạn hành vi | Hoạt động nào phải tránh? | Không thử làm gián đoạn dịch vụ, không truy xuất dữ liệu thật |
| Xử lý phát hiện | Báo cho ai, bằng kênh nào, khi nào dừng? | Báo đầu mối phụ trách, ngừng khi vượt phạm vi |

Phạm vi có thể nằm trong văn bản giao việc, quy tắc chương trình tiếp nhận báo lỗi, tài liệu kiểm thử hoặc hợp đồng. Nếu có mâu thuẫn, mơ hồ hay thay đổi trong quá trình làm, cần xác minh với người có thẩm quyền trước khi tiếp tục phần chưa rõ.

### 3.3. Những điều không suy ra từ một quyền đã có

| Sự việc | Điều có thể kết luận | Điều **không** được tự suy ra |
|---|---|---|
| Có tài khoản học viên | Được sử dụng chức năng dành cho học viên đó | Được truy cập hồ sơ học viên khác |
| Được giao kiểm thử một API | Được thực hiện phép kiểm tra đã duyệt trên API trong phạm vi | Được thử toàn bộ tên miền, máy chủ hoặc hệ thống tích hợp |
| Có quyền xem một bản ghi | Được đọc bản ghi theo mục đích cho phép | Được sao chép, phát tán hoặc sử dụng cho mục đích khác |
| Được kiểm thử tại môi trường phát triển | Được thao tác trong môi trường phát triển đã cấp quyền | Được lặp lại cùng phép thử trên sản xuất |
| Thấy mã nguồn hoặc thông tin cấu hình công khai | Có thể ghi nhận thực tế quan sát theo cách hợp lệ | Được sử dụng thông tin đó để đăng nhập hoặc truy xuất tài sản khác |
| Tìm thấy quy tắc thưởng lỗi bảo mật | Có thể đọc kỹ quy tắc và tham gia đúng điều kiện | Mọi mục tiêu cùng thương hiệu đều nằm trong phạm vi |

**Nguyên tắc thực hành:** Không chắc chắn về quyền thì dừng hành động có thể gây tác động, lưu lại câu hỏi cần giải đáp và xin xác nhận. Không dùng việc “chỉ muốn giúp đỡ” để tự mở rộng quyền.

## 4. Quy trình ra quyết định trước khi kiểm tra

Một quy trình đơn giản giúp tránh nhầm lẫn giữa hứng thú kỹ thuật và hành động được cho phép:

~~~mermaid
flowchart TD
    A["Muốn thực hiện một bước kiểm tra"] --> B{"Có ủy quyền rõ ràng, còn hiệu lực?"}
    B -- "Không hoặc chưa rõ" --> C["Dừng, hỏi người có thẩm quyền"]
    B -- "Có" --> D{"Đúng tài sản, dữ liệu, tài khoản, phương pháp và thời gian?"}
    D -- "Không hoặc chưa rõ" --> C
    D -- "Có" --> E{"Có nguy cơ gián đoạn, truy cập dữ liệu thật hoặc ảnh hưởng bên thứ ba?"}
    E -- "Có, chưa được kiểm soát" --> F["Điều chỉnh cách kiểm tra hoặc xin phê duyệt bổ sung"]
    E -- "Không" --> G["Thực hiện bước tối thiểu, ghi nhận kết quả cần thiết"]
    G --> H{"Phát hiện điều bất thường hoặc vượt phạm vi?"}
    H -- "Có" --> I["Ngừng thao tác liên quan, bảo vệ bằng chứng tối thiểu, thông báo"]
    H -- "Không" --> J["Đối chiếu mục tiêu và tiếp tục trong giới hạn"]
~~~

Trước một buổi kiểm tra, nhóm nên thống nhất được bốn câu:

1. **Tôi đang kiểm tra điều gì?** Ví dụ: học viên không thể đọc ghi chú của người khác.
2. **Tôi được phép thử ở đâu và bằng gì?** Ví dụ: cơ sở dữ liệu mẫu trong môi trường thử nghiệm với hai tài khoản giả lập.
3. **Tôi sẽ chứng minh kết quả theo cách ít tác động nhất nào?** Ví dụ: xác nhận rằng yêu cầu không được cấp quyền trả về trạng thái bị từ chối.
4. **Tôi dừng và thông báo khi nào?** Ví dụ: kết quả bất ngờ chứa dữ liệu thật, phát sinh lỗi dịch vụ hoặc cần thao tác ra ngoài tài sản được cấp quyền.

Không cần tiếp tục mở rộng thử nghiệm sau khi đã có đủ thông tin cho mục tiêu được giao. Việc thu thập thêm dữ liệu có thể tạo rủi ro quyền riêng tư mà không làm tăng giá trị của kết luận.

## 5. Từ tư duy tính toán đến phân tích ranh giới tin cậy

Trong khoa học máy tính, một yêu cầu của người dùng trải qua nhiều bước biến đổi: trình duyệt tạo thông điệp, mạng chuyển thông điệp, máy chủ xác thực và phân quyền, thuật toán xử lý, cơ sở dữ liệu lưu hoặc đọc kết quả. Trách nhiệm bảo mật bắt đầu từ việc xác định **ranh giới tin cậy** (trust boundary): chỗ dữ liệu hoặc yêu cầu chuyển từ bên có mức tin cậy này sang bên khác.

Giả sử nền tảng học trực tuyến có kiến trúc:

~~~mermaid
flowchart LR
    U["Thiết bị học viên"] -->|HTTPS| W["Máy chủ ứng dụng"]
    W --> A["Xác thực phiên"]
    A --> P["Kiểm tra quyền trên tài nguyên"]
    P --> DB[("Cơ sở dữ liệu học tập")]
    W --> L["Nhật ký vận hành có kiểm soát"]
    W --> X["Dịch vụ bên thứ ba đã tích hợp"]
~~~

Sơ đồ cho thấy một số điểm cần xem xét:

| Ranh giới | Câu hỏi bảo mật | Hành vi phòng vệ phù hợp |
|---|---|---|
| Thiết bị → mạng | Thông tin có bị đọc hoặc sửa trên đường truyền? | Cấu hình HTTPS/TLS phù hợp; không đưa bí mật vào URL hoặc log |
| Yêu cầu → ứng dụng | Đầu vào có đúng định dạng, kích thước và ý nghĩa nghiệp vụ? | Xác thực và kiểm tra đầu vào ở máy chủ; giới hạn tài nguyên |
| Phiên → tài nguyên | Người này có quyền với chính đối tượng đang yêu cầu? | Kiểm tra quyền trên từng hành động và tài nguyên |
| Ứng dụng → cơ sở dữ liệu | Truy vấn có đưa dữ liệu đầu vào vào câu lệnh không an toàn? | Tham số hóa truy vấn, cấp quyền DB tối thiểu |
| Ứng dụng → hệ điều hành | Tiến trình có thể đọc hoặc ghi tệp, bí mật và tiến trình nào? | Tài khoản dịch vụ với quyền thấp, cấu hình phân tách |
| Ứng dụng → dịch vụ ngoài | Dữ liệu nào được truyền đến nhà cung cấp? | Chỉ chia sẻ cần thiết, kiểm soát quyền tích hợp và phạm vi |
| Ứng dụng → nhật ký | Nhật ký có lưu thông tin nhạy cảm hoặc bị sửa không? | Lược bỏ dữ liệu nhạy cảm, phân quyền và thời hạn lưu |

**Một nguyên tắc logic quan trọng:** Dữ liệu đi từ trình duyệt hoặc từ một thành phần bên ngoài phải được xem là đầu vào không đáng tin cậy. Việc một trường dữ liệu đã được ẩn trên giao diện không chứng minh người dùng không thể gửi giá trị khác. Máy chủ phải kiểm tra lại điều kiện hợp lệ và quyền thực hiện.

### 5.1. Bảo mật gắn với biểu diễn thông tin

Một chuỗi ký tự có thể mang nghĩa khác nhau theo ngữ cảnh: tên người, mã tài khoản, câu lệnh truy vấn hoặc tên tệp. Nếu chương trình nhầm dữ liệu thông thường với chỉ thị thực thi, hậu quả có thể vượt quá dự định. Vì vậy, cần phân biệt rõ **dữ liệu**, **lệnh** và **quyền**.

Ví dụ, khi tìm hồ sơ theo mã do người dùng nhập, ứng dụng phải truyền mã đó như **tham số dữ liệu** trong truy vấn thay vì ghép trực tiếp vào văn bản câu lệnh. Điều này giúp bộ xử lý phân biệt dữ liệu với cú pháp truy vấn. Song tham số hóa chỉ giải quyết một lớp rủi ro: vẫn phải kiểm tra người dùng có quyền đọc hồ sơ hay không.

### 5.2. Bảo mật gắn với thuật toán và độ phức tạp

Độ phức tạp thời gian hoặc bộ nhớ ảnh hưởng đến khả năng chịu tải. Nếu một chức năng có chi phí xử lý tăng mạnh khi kích thước đầu vào tăng, dữ liệu lớn bất thường có thể khiến dịch vụ chậm hoặc cạn tài nguyên. Nhóm phát triển cần giới hạn kích thước đầu vào, đặt thời gian xử lý phù hợp, sử dụng thuật toán đủ hiệu quả và theo dõi tài nguyên trong điều kiện được phép.

Ngược lại, **kiểm tra tải** trên môi trường sản xuất có thể gây gián đoạn cho người dùng thật. Dù mục tiêu là đánh giá tính sẵn sàng, hoạt động đó cần quyền cho phép, kế hoạch năng lực, ngưỡng dừng và phối hợp vận hành riêng. Không tự ý tạo tải lớn vì nghĩ rằng đó chỉ là một bài kiểm tra.

### 5.3. Bảo mật gắn với cơ sở dữ liệu và hệ điều hành

Ứng dụng có thể cho người dùng xem đúng bản ghi nhưng lại kết nối cơ sở dữ liệu bằng tài khoản có quá nhiều quyền. Khi một thành phần bị lỗi, quyền cấp quá rộng làm tăng phạm vi thiệt hại. Tương tự, chương trình chạy bằng quyền quản trị hệ điều hành khi không cần thiết sẽ mở rộng khả năng ảnh hưởng đến tệp, dịch vụ và tiến trình khác.

Nguyên tắc **đặc quyền tối thiểu** (least privilege) yêu cầu mỗi người dùng, tiến trình và dịch vụ chỉ được cấp những quyền thực sự cần để hoàn thành nhiệm vụ. Nguyên tắc này cần áp dụng ở nhiều lớp: quyền truy cập dữ liệu, quyền tệp, quyền thực thi, quyền tài khoản dịch vụ, quyền API và quyền quản trị hạ tầng.

## 6. Thực hành phòng vệ trong môi trường do mình sở hữu

Để học bảo mật, có thể dùng môi trường cục bộ, dữ liệu giả lập và tài khoản thử nghiệm do bản thân tạo. Mục tiêu là **kiểm chứng một thuộc tính bảo vệ**, không phải tìm cách truy xuất tài khoản hoặc dữ liệu của người khác.

### 6.1. Thí nghiệm an toàn: kiểm tra quyền trên từng hồ sơ

Giả sử bảng ghi chú gồm mã ghi chú, mã chủ sở hữu và nội dung. Yêu cầu bảo mật là: mỗi học viên chỉ đọc được ghi chú do mình sở hữu. Ví dụ Python dùng cơ sở dữ liệu SQLite trong bộ nhớ; các bản ghi đều là dữ liệu giả.

~~~python
import sqlite3

db = sqlite3.connect(":memory:")
db.execute(
    """
    CREATE TABLE notes (
        id INTEGER PRIMARY KEY,
        owner_id INTEGER NOT NULL,
        content TEXT NOT NULL
    )
    """
)
db.executemany(
    "INSERT INTO notes (id, owner_id, content) VALUES (?, ?, ?)",
    [
        (101, 1, "Ghi chú giả lập của học viên 1"),
        (102, 2, "Ghi chú giả lập của học viên 2"),
    ],
)


def doc_ghi_chu(db, authenticated_user_id, note_id):
    """Đọc ghi chú khi người dùng đã xác thực là chủ sở hữu."""
    row = db.execute(
        """
        SELECT content
        FROM notes
        WHERE id = ? AND owner_id = ?
        """,
        (note_id, authenticated_user_id),
    ).fetchone()
    return None if row is None else row[0]


assert doc_ghi_chu(db, 1, 101) == "Ghi chú giả lập của học viên 1"
assert doc_ghi_chu(db, 1, 102) is None
assert doc_ghi_chu(db, 2, 102) == "Ghi chú giả lập của học viên 2"
assert doc_ghi_chu(db, 2, 101) is None

print("Kiểm tra dữ liệu giả lập: PASS")
db.close()
~~~

Ví dụ thể hiện hai nguyên tắc:

1. **Tham số hóa:** các giá trị mã ghi chú và người dùng được truyền như dữ liệu, không nối vào cú pháp SQL.
2. **Phân quyền theo đối tượng:** điều kiện truy vấn kiểm tra cả mã tài nguyên và mã chủ sở hữu.

Trong ứng dụng thật, giá trị **authenticated_user_id phải đến từ phiên hoặc thông tin xác thực đã được máy chủ xác minh**. Không được tin vào mã người dùng tự khai trong biểu mẫu hay tham số URL. Khi có quyền chia sẻ ghi chú, nhóm, vai trò quản trị hoặc chính sách phức tạp hơn, hệ thống cần mô hình phân quyền phù hợp; ví dụ giản lược này không bao phủ những trường hợp đó.

Phép thử kiểm chứng một thuộc tính với dữ liệu đã tạo trước. Nó không chứng minh mọi chức năng đều an toàn, cũng không thay thế kiểm thử tích hợp, kiểm tra cấu hình máy chủ hay đánh giá theo môi trường vận hành thực tế.

### 6.2. Bảng trường hợp kiểm tra quyền

Trước khi viết mã kiểm thử, mô tả hành vi mong muốn:

| Điều kiện giả lập | Kết quả mong đợi | Thuộc tính được kiểm tra |
|---|---|---|
| Học viên 1 đọc ghi chú 101 | Cho phép | Chủ sở hữu được truy cập |
| Học viên 1 đọc ghi chú 102 | Từ chối | Không được đọc dữ liệu của học viên 2 |
| Học viên 2 đọc ghi chú 101 | Từ chối | Phân quyền áp dụng nhất quán |
| Người chưa xác thực yêu cầu ghi chú | Từ chối | Phải xác thực trước khi xem dữ liệu riêng |
| Mã ghi chú không tồn tại | Không trả dữ liệu | Xử lý trường hợp thiếu tài nguyên |
| Tham số mã ghi chú sai định dạng | Trả lỗi hợp lệ, không làm lộ chi tiết nội bộ | Xử lý đầu vào và thông báo lỗi |

Các trường hợp đầu có thể kiểm tra bằng mã giả lập; hai tình huống cuối cần thêm lớp ứng dụng giả lập để đánh giá thông báo và trạng thái. Với dữ liệu riêng tư, cần cân nhắc phản hồi sao cho không tiết lộ sự tồn tại của tài nguyên không thuộc quyền.

### 6.3. Thiết kế phòng vệ theo nhiều lớp

**Defense in depth** (phòng vệ nhiều lớp) có nghĩa không dựa vào một biện pháp duy nhất. Trong ứng dụng học tập:

- Kiểm tra phiên đăng nhập ở máy chủ.
- Kiểm tra quyền của người dùng trên từng tài nguyên và hành động.
- Dùng truy vấn tham số hóa và giới hạn quyền tài khoản kết nối cơ sở dữ liệu.
- Bảo vệ kết nối mạng và thông tin bí mật.
- Giới hạn kích thước yêu cầu, tài nguyên và tần suất xử lý khi phù hợp.
- Ghi nhật ký hoạt động nhạy cảm ở mức cần thiết, theo dõi lỗi và cảnh báo.
- Sao lưu an toàn, diễn tập khôi phục và quản lý cập nhật.

Lỗi tại một lớp sẽ không nhất thiết dẫn đến mất quyền kiểm soát toàn hệ thống nếu các lớp còn lại được thiết kế tốt. Tuy nhiên, nhiều lớp cùng sử dụng một bí mật hoặc cùng phụ thuộc một cấu hình sai thì vẫn có thể thất bại đồng thời; số lượng lớp không tự bảo đảm chất lượng.

## 7. Những thực hành quan trọng trong phát triển phần mềm an toàn

### 7.1. Kiểm soát danh tính và quyền hạn

Hệ thống cần phân biệt tài khoản thường, người quản lý nội dung, người vận hành và dịch vụ tự động. Quyền cấp cho từng vai trò nên dựa trên nhiệm vụ thực tế và được xem xét khi người dùng chuyển vai trò hoặc rời tổ chức.

Đối với thông tin xác thực:

- Không lưu mật khẩu ở dạng văn bản rõ hoặc ghi vào nhật ký.
- Sử dụng cơ chế lưu mật khẩu chuyên dụng với thuật toán băm mật khẩu thích hợp và muối riêng, dựa trên thư viện được bảo trì; tránh tự phát minh thuật toán mã hóa.
- Quản lý khóa và bí mật bằng cơ chế phù hợp với môi trường, tránh đưa vào mã nguồn, tệp công khai và thông báo lỗi.
- Cân nhắc xác thực nhiều yếu tố, bảo vệ khôi phục tài khoản và chặn lạm dụng theo mức rủi ro.
- Không coi đăng nhập thành công là thay thế cho kiểm tra quyền ở từng yêu cầu.

Ví dụ, một nhân viên có quyền sửa khóa học A không đương nhiên có quyền sửa khóa học B. Hệ thống phải kiểm tra đối tượng và hành động, không chỉ kiểm tra rằng người dùng có vai trò “nhân viên”.

### 7.2. Kiểm tra dữ liệu và xử lý lỗi

Máy chủ nên xác thực loại dữ liệu, độ dài, giới hạn số, trạng thái nghiệp vụ và tính nhất quán. Đối với truy vấn cơ sở dữ liệu, dùng tham số; đối với nội dung hiển thị, mã hóa đầu ra phù hợp với ngữ cảnh; đối với tệp, giới hạn loại, kích thước và vị trí lưu phù hợp.

Thông báo lỗi cho người dùng cần có ý nghĩa nhưng không tự động tiết lộ câu lệnh cơ sở dữ liệu, đường dẫn nội bộ, khóa bí mật hoặc nội dung hồ sơ người khác. Nhật ký phục vụ kỹ thuật có thể chứa thêm thông tin chẩn đoán, nhưng phải được giới hạn quyền và tối thiểu hóa dữ liệu.

### 7.3. Thiết lập cấu hình an toàn mặc định

Những quyền không cần thiết nên được tắt hoặc không cấp ngay từ đầu. Môi trường phát triển, thử nghiệm và sản xuất cần được phân tách phù hợp. Tài khoản thử nghiệm không được phép truy cập dữ liệu sản xuất chỉ vì được dùng trong kiểm thử.

Cập nhật bản vá và thư viện phụ thuộc cần có quy trình đánh giá, thử nghiệm và triển khai. Việc thấy một phiên bản phần mềm cũ là **tín hiệu cần rà soát**, không tự động chứng minh có thể khai thác hay xác định chính xác mức rủi ro. Quyết định ưu tiên cần xét mức phơi lộ, tính chất tài sản và các biện pháp giảm thiểu hiện có.

### 7.4. Bảo vệ quyền riêng tư trong chính hoạt động bảo mật

Để điều tra lỗi không nhất thiết phải sao chép toàn bộ cơ sở dữ liệu. Cần phân biệt:

- **Dữ liệu để tái hiện:** ưu tiên dữ liệu tổng hợp, được tạo riêng cho thử nghiệm.
- **Dữ liệu để chứng minh:** chỉ ghi lại phần đủ để mô tả hiện tượng, che hoặc lược bỏ định danh không cần thiết.
- **Dữ liệu để vận hành:** chỉ giữ theo mục đích, thời hạn và quyền truy cập phù hợp.

Kể cả mã định danh, dấu thời gian, địa chỉ mạng hay bản ghi đã che tên vẫn có thể gián tiếp tiết lộ cá nhân khi kết hợp. Không công bố hoặc chuyển dữ liệu cho bên khác nếu không có quyền và mục đích phù hợp.

## 8. Khi nào một hoạt động kiểm tra đã vượt phạm vi?

Hãy xét một số tình huống thường gặp:

| Tình huống | Cách hành xử có trách nhiệm | Lý do |
|---|---|---|
| Được kiểm tra phân quyền hai tài khoản giả lập, nhưng yêu cầu bất ngờ trả dữ liệu thật | Ngừng thao tác liên quan, không mở thêm bản ghi, ghi nhận tối thiểu và báo đầu mối | Dữ liệu thật nằm ngoài mục đích chứng minh |
| Được kiểm tra trang học tập, nhưng thấy liên kết sang hệ thống thanh toán của đối tác | Không tự kiểm tra hệ thống đối tác; xác định chủ sở hữu và xin phạm vi riêng nếu cần | Sự tích hợp không chuyển quyền kiểm thử sang bên thứ ba |
| Phát hiện tệp có vẻ chứa khóa truy cập trong nơi có thể xem công khai | Không sử dụng khóa để truy cập; thông báo kín theo kênh thích hợp | Nhìn thấy bí mật không tạo ra quyền dùng nó |
| Có quyền thử nghiệm môi trường staging, muốn xác nhận lại trên production | Chỉ tiến hành nếu production được cấp quyền rõ ràng và có kế hoạch an toàn riêng | Dữ liệu và tác động vận hành khác nhau |
| Kiểm tra logic trả về lỗi khiến dịch vụ chậm bất thường | Dừng hoặc thu hẹp phép thử, thông báo đơn vị vận hành | Tiếp tục có thể làm gián đoạn người dùng |
| Một người đề nghị “cứ quét toàn mạng xem sao” nhưng chưa có thẩm quyền | Làm rõ tài sản, phạm vi, phương pháp và phê duyệt trước | Chỉ dẫn mơ hồ không thay thế quyền cho phép |
| Thấy thông tin cá nhân qua lỗi được phát hiện tình cờ | Tránh xem tiếp hoặc chia sẻ; chỉ lưu dấu hiệu tối thiểu theo quy trình | Giảm thiệt hại và nguy cơ tiết lộ thêm |
| Tham gia chương trình tiếp nhận lỗi có điều khoản giới hạn | Đọc điều khoản hiện hành, kiểm tra danh sách tài sản và phương pháp cho phép | Điều khoản áp dụng cho từng chương trình, không phải quyền chung |

Đặc biệt, các hoạt động có thể gây **từ chối dịch vụ, thay đổi hoặc xóa dữ liệu, thử đăng nhập hàng loạt, truy cập thông tin người thật, phát tán tệp hoặc tác động dịch vụ bên ngoài** cần được xem là rủi ro cao và không tự thực hiện khi chưa được cho phép rõ ràng, có kiểm soát phù hợp.

Không được viện dẫn mục tiêu “chứng minh lỗ hổng” để tiếp tục đến khi đã có quyền điều khiển hoặc truy xuất lượng lớn dữ liệu. Trong nhiều trường hợp, bằng chứng nhỏ, an toàn và được chủ hệ thống xác nhận là đủ để hỗ trợ sửa lỗi.

## 9. Quy trình ghi nhận và báo cáo phát hiện bảo mật

Phát hiện một hành vi bất thường chỉ là bước đầu. Báo cáo có ích cần giúp người có trách nhiệm hiểu **điều kiện, mức ảnh hưởng, độ tin cậy của phát hiện và cách kiểm chứng an toàn**.

### 9.1. Ghi lại bằng chứng tối thiểu

Trong phạm vi được cấp quyền, ghi lại:

1. **Thời điểm và môi trường:** môi trường thử nghiệm, phiên bản hoặc cấu hình liên quan nếu được phép ghi nhận.
2. **Tài sản và chức năng:** đường đi nghiệp vụ, endpoint hoặc thao tác thuộc phạm vi đã duyệt.
3. **Tiền điều kiện:** vai trò tài khoản giả lập, trạng thái dữ liệu tổng hợp và điều kiện thử.
4. **Kết quả mong đợi và quan sát:** ví dụ, truy cập phải bị từ chối nhưng phiên bản thử nghiệm cho phép.
5. **Mức độ chắc chắn:** có tái hiện được trong môi trường được phép không; yếu tố nào chưa kiểm chứng?
6. **Tác động có thể xảy ra:** phạm vi dữ liệu hoặc chức năng có thể bị ảnh hưởng, không phóng đại thành thiệt hại chưa được xác minh.
7. **Biện pháp tạm thời và đề xuất sửa:** giới hạn quyền, sửa kiểm tra tài nguyên, tăng giám sát hoặc thay đổi cấu hình.
8. **Đầu mối và trạng thái xử lý:** ai đã nhận, khi nào xác nhận và mốc xem xét lại.

Không đưa mật khẩu, token, thông tin riêng của người dùng hoặc dữ liệu thực tế không cần thiết vào báo cáo. Hình ảnh minh chứng nên dùng dữ liệu giả hoặc che thông tin phù hợp.

### 9.2. Mẫu báo cáo giả định

> **Tiêu đề:** Kiểm tra quyền đọc ghi chú trên môi trường thử nghiệm
>
> **Phạm vi được phép:** Chức năng đọc ghi chú, môi trường thử nghiệm, tài khoản giả lập 1 và 2; không dùng dữ liệu thật.
>
> **Kỳ vọng:** Tài khoản 1 chỉ đọc ghi chú thuộc tài khoản 1.
>
> **Quan sát:** Một trường hợp thử được phê duyệt cho thấy hệ thống trả nội dung của ghi chú giả lập thuộc tài khoản 2.
>
> **Tác động tiềm ẩn:** Nếu cùng logic tồn tại ở môi trường khác, quyền riêng tư đối với ghi chú có thể bị ảnh hưởng; chưa xác nhận điều này trên sản xuất.
>
> **Đề xuất:** Kiểm tra lại điều kiện phân quyền ở máy chủ cho từng ghi chú; bổ sung kiểm thử phủ định; rà soát chức năng liên quan theo kế hoạch được phê duyệt.
>
> **Bằng chứng:** Mã trường hợp thử và kết quả đã lược bỏ thông tin nhạy cảm, lưu trong kênh báo cáo nội bộ.

Mẫu này trình bày đủ để người phụ trách bắt đầu xử lý mà không cần công bố chi tiết khai thác hoặc dữ liệu cá nhân.

### 9.3. Phối hợp công bố có trách nhiệm

Khi phát hiện vấn đề ở hệ thống thuộc đơn vị khác, cần sử dụng kênh liên hệ bảo mật chính thức nếu có, trình bày thông tin cần thiết một cách kín đáo và làm theo quy trình tiếp nhận hợp lệ. Nếu có chương trình báo lỗi, chỉ hoạt động trong phạm vi và điều kiện của chương trình đó.

**Công bố phối hợp** (coordinated vulnerability disclosure) là quá trình trao đổi để đơn vị phụ trách có thể xác minh, giảm thiểu, sửa chữa và thông báo phù hợp cho người dùng. Thời điểm công bố chi tiết phải cân nhắc mức khẩn cấp, nguy cơ bị lạm dụng, quy định áp dụng và việc phối hợp với các bên liên quan. Không mặc định một mốc thời gian chung hoặc tự ý phát tán hướng dẫn khai thác.

Đối với phát hiện ngoài phạm vi, dừng việc thử nghiệm thêm; hỏi kênh báo cáo phù hợp thay vì tiếp tục điều tra để lấy thêm bằng chứng.

## 10. Ứng phó khi có sự cố bảo mật

**Sự cố** là tình huống đã hoặc có thể ảnh hưởng đáng kể đến an toàn thông tin hay vận hành, chẳng hạn tài khoản bị sử dụng trái phép, dữ liệu bị thay đổi bất thường hoặc dịch vụ ngừng hoạt động. Không phải mọi cảnh báo đều là sự cố đã xác nhận.

Quy trình ứng phó thường gồm những hoạt động có quan hệ lặp lại:

~~~mermaid
flowchart LR
    A["Phát hiện dấu hiệu"] --> B["Xác minh và phân loại mức độ"]
    B --> C["Khoanh vùng và hạn chế thiệt hại"]
    C --> D["Khắc phục nguyên nhân"]
    D --> E["Khôi phục, kiểm tra lại"]
    E --> F["Rút kinh nghiệm, cải tiến"]
    F --> A
~~~

Trong một sự cố thật, những quyết định như ngắt kết nối máy chủ, vô hiệu hóa tài khoản, xóa tệp hoặc khôi phục bản sao lưu có thể làm mất dữ liệu, gián đoạn dịch vụ hoặc cản trở điều tra. Chỉ người có thẩm quyền theo quy trình vận hành mới thực hiện những thao tác đó và cần cân nhắc việc bảo toàn bằng chứng.

Người phát hiện vấn đề có thể làm những việc thuộc vai trò của mình:

- Thông báo qua kênh đã quy định, nêu thời điểm, dấu hiệu, hệ thống và ảnh hưởng đã quan sát.
- Hạn chế chia sẻ chi tiết nhạy cảm ra nhóm không liên quan.
- Không tự ý “dọn dẹp” hệ thống hoặc xóa dấu vết để chứng minh mình đã xử lý xong.
- Hợp tác với nhóm vận hành, bảo mật và các bên có trách nhiệm để tái hiện và xác minh an toàn.
- Cập nhật tài liệu và kiểm thử phòng ngừa sau khi có bản sửa.

Việc thông báo cho khách hàng, cơ quan quản lý hoặc các bên liên quan phải căn cứ loại dữ liệu, mức ảnh hưởng, quy định áp dụng và trách nhiệm của tổ chức. Người thực hành cần biết đường báo cáo nội bộ trước khi sự cố xảy ra.

## 11. Đánh giá rủi ro và ưu tiên xử lý

Không nên ưu tiên một phát hiện chỉ vì nó trông phức tạp về mặt kỹ thuật. Rủi ro phụ thuộc cả vào khả năng xảy ra, mức ảnh hưởng và điều kiện vận hành.

Để luyện tập, có thể dùng ma trận sơ bộ:

| Mức độ | Khả năng xảy ra (L) | Hậu quả (I) |
|---|---|---|
| 1 | Khó xảy ra trong điều kiện hiện có | Ảnh hưởng hạn chế, dễ phục hồi |
| 2 | Có thể xảy ra khi có điều kiện cụ thể | Ảnh hưởng một nhóm chức năng hoặc người dùng |
| 3 | Dễ xảy ra hoặc thường xuyên có điều kiện kích hoạt | Ảnh hưởng lớn đến dữ liệu, quyền lợi hoặc hoạt động |

Điểm ưu tiên tham khảo là **R = L × I**, với L và I trong khoảng 1–3. Đây là công cụ học tập để đặt câu hỏi, không phải mô hình đo xác suất chính xác.

| Rủi ro giả định | L | I | Điểm tham khảo | Hướng xử lý |
|---|---:|---:|---:|---|
| Thông báo lỗi chứa tên cấu hình nội bộ không nhạy cảm | 2 | 1 | 2 | Rà soát và rút gọn thông báo lỗi |
| Tài khoản nhân viên có quyền quá rộng trên dữ liệu mẫu | 2 | 2 | 4 | Kiểm tra vai trò và giảm quyền không cần thiết |
| Một lỗi phân quyền có thể làm lộ hồ sơ riêng của nhiều học viên | 2 | 3 | 6 | Ưu tiên giới hạn truy cập, sửa và kiểm thử hồi quy |
| Dịch vụ không có cách khôi phục phù hợp khi hỏng dữ liệu quan trọng | 2 | 3 | 6 | Xây dựng sao lưu, kiểm tra phục hồi và phân công trách nhiệm |

Những con số là **giả định minh họa**. Mức rủi ro thực tế cần dựa trên tài sản, cách truy cập, độ nhạy dữ liệu, biện pháp đang có và khả năng chịu đựng của đơn vị vận hành. Một hậu quả đặc biệt nghiêm trọng cần được xem xét kỹ ngay cả khi khả năng xảy ra thấp.

Trong đánh giá biện pháp bảo mật, cũng phải tính **rủi ro của chính việc kiểm tra**: phép thử có thể khiến hệ thống gián đoạn, thay đổi dữ liệu hoặc làm lộ thông tin? Nếu có, cần giảm mức thử, chuyển sang dữ liệu tổng hợp hoặc xin phương án kiểm tra riêng.

## 12. Tình huống thực hành tổng hợp

Một nhóm sinh viên được phép kiểm tra **môi trường thử nghiệm** của nền tảng nộp bài. Người phụ trách cung cấp hai tài khoản giả lập, mỗi tài khoản có một bài nộp mẫu. Phạm vi cho phép là xác minh phân quyền đọc và sửa bài nộp, với thao tác giới hạn, không dùng dữ liệu thật và không kiểm tra hạ tầng ngoài môi trường này.

### 12.1. Xác định tài sản và đặc điểm cần bảo vệ

| Tài sản | Rủi ro | Yêu cầu an toàn |
|---|---|---|
| Nội dung bài nộp | Lộ bài của người khác | Chỉ chủ sở hữu và người chấm được cấp quyền phù hợp mới có thể đọc |
| Điểm và nhận xét | Bị sửa trái phép | Chỉ vai trò được phép mới được thay đổi theo quy trình |
| Tài khoản và phiên | Truy cập nhầm quyền | Xác thực đúng, phiên được bảo vệ và kiểm tra quyền ở mỗi thao tác |
| Cơ sở dữ liệu | Mất hoặc sai nội dung | Giao dịch nhất quán, sao lưu và tài khoản dịch vụ hạn chế quyền |
| Dịch vụ nộp bài | Gián đoạn sát hạn | Giới hạn tải, theo dõi lỗi, kịch bản phục hồi và kênh hỗ trợ |

### 12.2. Lập kế hoạch kiểm tra tối thiểu

1. Xác nhận hai tài khoản, môi trường, phương pháp và giới hạn được phê duyệt.
2. Tạo bài nộp giả lập tương ứng nếu phạm vi cho phép, hoặc dùng dữ liệu mẫu đã cung cấp.
3. Kiểm tra người dùng có thể xem và sửa bài nộp của chính mình đúng theo vai trò.
4. Kiểm tra ứng dụng từ chối yêu cầu đối với bài nộp **giả lập** của tài khoản kia theo trường hợp đã duyệt.
5. Xác nhận thông báo lỗi không tiết lộ nội dung bài nộp hay chi tiết nội bộ không cần thiết.
6. Ghi nhận kết quả theo mã trường hợp thử, không sao chép dữ liệu không liên quan.
7. Báo người phụ trách những trường hợp không đạt và kiểm tra lại sau khi có bản sửa.

Đây là kiểm tra **quyền theo tài nguyên** trong phạm vi riêng. Nó không cho phép nhóm thử đoán tài khoản thật, dò tài nguyên ngoài tập thử hoặc dùng kết quả để mở rộng sang môi trường sản xuất.

### 12.3. Tình huống thay đổi phạm vi

Trong khi kiểm tra, nhóm thấy ứng dụng thử nghiệm liên kết đến dịch vụ lưu tệp trên một hệ thống có tên khác. Dù liên kết này phục vụ chức năng nộp bài, nhóm **chưa được phép** kiểm tra trực tiếp dịch vụ đó nếu nó không nằm trong phạm vi đã thống nhất.

Hành động phù hợp là ghi nhận rằng cần xác minh quyền và chủ sở hữu dịch vụ, hỏi người phụ trách trước khi mở rộng kiểm tra. Nếu đã xuất hiện dấu hiệu truy cập nhầm dữ liệu thật, dừng ngay những thao tác liên quan và báo cáo theo kênh được giao.

### 12.4. Thế nào là hoàn thành?

Một buổi kiểm tra hoàn thành khi:

- Đã thực hiện những trường hợp thử **đã phê duyệt** ở mức đủ để trả lời mục tiêu.
- Có kết quả và bằng chứng tối thiểu cho từng trường hợp.
- Các phát hiện được phân loại rõ thành đã xác nhận, cần kiểm tra thêm hoặc ngoài phạm vi.
- Không còn dữ liệu thử nghiệm nhạy cảm hoặc tài khoản tạm thời nào phải được xử lý mà chưa có đầu mối chịu trách nhiệm.
- Người sở hữu hệ thống biết kết quả và bước sửa chữa tiếp theo nếu có.

Độ dài báo cáo, số lượng thao tác hay mức độ “đột nhập sâu” không phải thước đo chất lượng của một buổi kiểm tra có trách nhiệm.

## 13. Bài tập tự kiểm tra

### Bài 1 — Nhận diện quyền cho phép

Bạn được yêu cầu kiểm tra tính đúng của chức năng xem bài nộp trên môi trường staging bằng tài khoản giả lập. Một đồng nghiệp gửi thêm địa chỉ production và nói: “Chắc giao diện giống nhau, thử luôn cho chắc.”

**Câu hỏi:** Bạn có thể thử trên production ngay không? Cần thông tin bổ sung nào?

*Gợi ý:* Không tự mở rộng từ staging sang production. Cần xác nhận người có thẩm quyền, tài sản cụ thể, tài khoản và dữ liệu thử, phương pháp, giới hạn tải, thời gian, phương án ứng phó và cách báo cáo trước khi làm.

### Bài 2 — Phân biệt xác thực và phân quyền

Người dùng đã đăng nhập thành công. Yêu cầu đọc bài nộp mang mã của người khác bị máy chủ từ chối.

**Câu hỏi:** Hệ thống đang áp dụng mục tiêu nào? Điều gì xảy ra nếu ứng dụng chỉ kiểm tra đã đăng nhập?

*Gợi ý:* Xác thực cho biết tài khoản nào đang gửi yêu cầu; phân quyền quyết định tài khoản có được đọc bài nộp cụ thể hay không. Nếu chỉ kiểm tra đăng nhập, có thể xuất hiện lỗi truy cập chéo tài nguyên.

### Bài 3 — Xem xét ba mục tiêu CIA

Hệ thống lưu bài nộp với mã hóa khi truyền, nhưng giáo viên có thể vô tình ghi đè điểm của nhau và không có quy trình khôi phục sau sự cố.

**Câu hỏi:** Những vấn đề nào còn tồn tại?

*Gợi ý:* Bảo vệ đường truyền không tự giải quyết tính toàn vẹn của thao tác ghi hoặc tính sẵn sàng khi mất dữ liệu. Cần kiểm soát quyền ghi, giao dịch nhất quán, lưu vết phù hợp, sao lưu và diễn tập phục hồi.

### Bài 4 — Ranh giới tin cậy

Một ứng dụng nhận trường mã học viên từ biểu mẫu và dùng trường đó để quyết định hồ sơ nào được hiển thị. Người dùng có thể tự chỉnh sửa mã trong trình duyệt.

**Câu hỏi:** Thiết kế cần thay đổi ở đâu?

*Gợi ý:* Máy chủ phải xác định danh tính từ phiên đã xác thực, kiểm tra quyền trên tài nguyên và dùng tham số hóa truy vấn. Không dựa vào mã người dùng do phía trình duyệt gửi để xác định chủ thể có quyền.

### Bài 5 — Báo cáo phát hiện tối thiểu

Trong môi trường được cấp quyền, bạn phát hiện một trường hợp thử với hai tài khoản giả lập không bị từ chối như mong đợi.

**Câu hỏi:** Hãy viết bản tóm tắt gồm sáu thông tin mà người phụ trách cần để xử lý, tránh đưa dữ liệu cá nhân thật.

*Gợi ý:* Tài sản và môi trường, phạm vi cấp quyền, điều kiện thử, kết quả mong đợi, kết quả quan sát, ảnh hưởng tiềm ẩn và đề xuất sửa hoặc kiểm tra lại. Không cần thu thập thêm dữ liệu ngoài mục tiêu.

### Bài 6 — Đánh giá rủi ro của chính việc kiểm tra

Một nhóm muốn kiểm tra hệ thống có chịu được lượng yêu cầu lớn hay không và định gửi rất nhiều yêu cầu vào giờ học trực tuyến đang diễn ra.

**Câu hỏi:** Vấn đề trách nhiệm nghề nghiệp là gì? Hãy đề xuất một cách đánh giá an toàn hơn.

*Gợi ý:* Việc kiểm tra có thể làm gián đoạn dịch vụ và gây thiệt hại cho người học. Cần quyền riêng cho kiểm tra tải, môi trường và kế hoạch thích hợp, phối hợp nhóm vận hành, giám sát và ngưỡng dừng; ưu tiên mô phỏng hoặc môi trường thử nghiệm đủ tương đồng khi khả thi.

### Bài 7 — Gặp bí mật ngoài phạm vi

Trong lúc làm nhiệm vụ được giao, bạn nhìn thấy một khóa truy cập có vẻ đang hoạt động trong tệp cấu hình được công khai nhầm.

**Câu hỏi:** Bạn có nên dùng khóa để xác minh rằng nó còn hiệu lực?

*Gợi ý:* Không. Khả năng nhìn thấy khóa không cho phép sử dụng khóa đó. Không sao chép hay phát tán; báo kín cho đơn vị phụ trách với thông tin tối thiểu và tránh kiểm tra ngoài phạm vi.

### Bài 8 — Quyết định của người làm nghề

Nhóm dự án muốn tắt mọi nhật ký để bảo vệ quyền riêng tư và giảm dung lượng, trong khi đội vận hành lo không thể điều tra sự cố.

**Câu hỏi:** Hãy đề xuất phương án cân bằng.

*Gợi ý:* Xác định mục đích từng sự kiện log, chỉ ghi thông tin cần thiết, tránh bí mật và nội dung nhạy cảm, đặt thời hạn lưu, phân quyền, bảo vệ tính toàn vẹn của log và quy trình truy cập phục vụ điều tra. Cả việc lưu mọi thứ lẫn việc xóa mọi dấu vết đều có rủi ro.

## 14. Bảng ghi nhớ trước khi thực hành

| Trước | Trong | Sau |
|---|---|---|
| Xác minh chủ thể ủy quyền và thời hạn hiệu lực | Chỉ thao tác trên tài sản, tài khoản và dữ liệu được chỉ định | Tổng hợp kết quả đúng mục tiêu |
| Đọc phạm vi và các điều cấm cụ thể | Giữ tải và cách thử trong ngưỡng cho phép | Lược bỏ thông tin nhạy cảm trong báo cáo |
| Lập trường hợp thử với dữ liệu tổng hợp | Dừng khi xuất hiện dữ liệu thật, rủi ro hoặc đối tượng ngoài phạm vi | Chuyển phát hiện qua kênh được phê duyệt |
| Chuẩn bị người liên hệ và quy tắc dừng | Ghi nhận kết quả tối thiểu có thể kiểm chứng | Theo dõi sửa lỗi và kiểm thử lại khi được giao |
| Đánh giá tác động của phép thử đến người dùng và đối tác | Không sử dụng bí mật hoặc quyền phát hiện tình cờ | Xử lý tài khoản, dữ liệu và bằng chứng thử theo quy định |

## 15. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Asset (tài sản) | Hệ thống, dữ liệu, tài khoản hoặc dịch vụ cần bảo vệ |
| Threat (mối đe dọa) | Tác nhân hoặc sự kiện có khả năng gây hại |
| Vulnerability (điểm yếu) | Khiếm khuyết có thể khiến tài sản chịu rủi ro bảo mật |
| Risk (rủi ro) | Khả năng xảy ra sự kiện bất lợi cùng mức hậu quả của nó |
| Authentication | Kiểm tra danh tính của chủ thể yêu cầu |
| Authorization | Quyết định chủ thể được làm gì đối với tài nguyên nào |
| Scope (phạm vi) | Tài sản, hoạt động và điều kiện cụ thể được phép thực hiện |
| Least privilege | Chỉ cấp quyền tối thiểu cần cho nhiệm vụ |
| Trust boundary | Ranh giới mà dữ liệu hoặc thao tác đi qua giữa các mức tin cậy |
| Defense in depth | Bảo vệ bằng nhiều lớp kiểm soát bổ trợ |
| Data minimization | Chỉ thu thập và sử dụng dữ liệu cần cho mục đích hợp lệ |
| Responsible disclosure | Báo cáo và phối hợp xử lý phát hiện bảo mật theo cách hạn chế thiệt hại |
| Incident response | Quy trình phát hiện, khoanh vùng, khắc phục, khôi phục và rút kinh nghiệm sau sự cố |

## Kết luận

Thực hành bảo mật có trách nhiệm đòi hỏi hai năng lực đi cùng nhau: **hiểu hệ thống đủ sâu để bảo vệ nó** và **tôn trọng quyền, phạm vi cùng tác động đối với con người**. Tư duy tính toán giúp phân tách vấn đề; logic và thuật toán giúp kiểm tra điều kiện quyền; cấu trúc dữ liệu, cơ sở dữ liệu, hệ điều hành và mạng giúp nhận diện các ranh giới tin cậy và nguy cơ vận hành. Tuy nhiên, một kiểm tra chỉ thực sự phù hợp khi có ủy quyền rõ ràng, sử dụng phương pháp tương xứng, dừng đúng lúc, thu thập bằng chứng tối thiểu và báo cáo qua kênh có trách nhiệm. Mục tiêu cuối cùng của công việc bảo mật là giảm thiểu thiệt hại, bảo vệ quyền lợi của người sử dụng và nâng cao mức độ tin cậy của hệ thống.
