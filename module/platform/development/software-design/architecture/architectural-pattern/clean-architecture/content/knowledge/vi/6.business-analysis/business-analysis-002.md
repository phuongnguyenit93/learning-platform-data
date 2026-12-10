# Xây dựng ngôn ngữ thống nhất cho khái niệm và hành động của miền

Một hệ thống có thể tách đúng entity, use case, boundary, adapter và composition root theo Clean Architecture nhưng vẫn khó thay đổi nếu mỗi nhóm hiểu **một từ nghiệp vụ theo một nghĩa khác nhau**. Chẳng hạn, người quản lý gọi “đăng ký lớp” là gửi yêu cầu, nhân viên vận hành coi “đăng ký” là đã được giữ chỗ, còn lập trình viên dùng `register()` cho thao tác tạo tài khoản. Ba cách hiểu dẫn đến ba hành vi khác nhau dù đều mang tên “đăng ký”.

**Ngôn ngữ thống nhất của miền (Ubiquitous Language)** là tập thuật ngữ và cách diễn đạt được chuyên gia nghiệp vụ cùng nhóm phát triển thống nhất, sử dụng nhất quán trong trao đổi, mô hình, mã nguồn và kiểm thử **trong một phạm vi nghiệp vụ được xác định**. Khái niệm này thường gắn với Domain-Driven Design (DDD), nhưng nó cũng đặc biệt hữu ích cho Clean Architecture: giúp nhận diện đâu là **chính sách nghiệp vụ ổn định**, đâu là chi tiết giao diện/cơ sở dữ liệu/framework để áp dụng đúng Dependency Rule.

Bài học thuộc phần **Phân tích nghiệp vụ** này hướng dẫn cách khám phá, định nghĩa, sử dụng và duy trì ngôn ngữ miền, từ đó đặt tên entity, use case, boundary, adapter có chủ đích và phát hiện những hiểu nhầm trước khi chúng thành lỗi phần mềm.

## 1. Vì sao cần một ngôn ngữ thống nhất?

Hãy xét yêu cầu: “Học viên đăng ký lớp; nếu còn chỗ thì xác nhận; trường hợp đã ghi danh thì báo lỗi”.

Câu này còn nhiều điểm mơ hồ:

- “**Lớp**” là nội dung khóa học hay một đợt mở lớp vào ngày cụ thể?
- “**Đăng ký**” chỉ tạo yêu cầu hay đã chiếm một chỗ?
- “**Còn chỗ**” được tính từ số đơn đăng ký, số đơn đã xác nhận hay số người có mặt?
- “**Ghi danh**” đồng nghĩa với đăng ký, hay là trạng thái sau khi nhân viên chấp thuận?
- “**Báo lỗi**” là từ chối yêu cầu vì trùng đăng ký, vì hết chỗ, hay vì lớp đã đóng?

Nếu mỗi câu hỏi được trả lời khác nhau tại UI, use case và SQL adapter, hệ thống rất dễ xuất hiện quy tắc lặp, kiểm thử thiếu và dữ liệu mâu thuẫn. Cấu trúc thư mục có đẹp đến đâu cũng không tự giải quyết được bất đồng về ý nghĩa.

Một ngôn ngữ miền tốt giúp:

1. **Làm rõ quy tắc:** “Yêu cầu đăng ký không giữ chỗ; xác nhận đăng ký mới phân bổ một chỗ” là phát biểu có thể kiểm thử.
2. **Tạo mô hình nhất quán:** `Enrollment` và `CourseOffering` có trách nhiệm riêng; tránh đối tượng mơ hồ tên `Record` hoặc `Data`.
3. **Đặt tên hành vi đúng:** `RequestEnrollment` khác `ConfirmEnrollment`; hai use case không được gộp chỉ vì cùng thao tác lên một bảng.
4. **Thiết kế boundary theo nhu cầu thật:** port diễn đạt “lưu đăng ký đang chờ” thay vì cung cấp các phương thức SQL hoặc HTTP chung chung.
5. **Giảm chi phí thay đổi:** khi nghiệp vụ nói “hủy đăng ký”, nhóm biết những quy tắc, lệnh, sự kiện và kiểm thử nào liên quan.

Ngôn ngữ thống nhất **không phải bảng dịch thuật một lần rồi cất đi**. Nó hình thành qua trao đổi và được hiệu chỉnh khi hiểu biết về miền thay đổi.

## 2. Xác định phạm vi và khám phá những từ đang được dùng

Không nên bắt đầu bằng việc tự đặt tên class. Trước hết, chọn **một quy trình hoặc năng lực nghiệp vụ cụ thể** và mời người hiểu quy trình đó cùng phân tích. Ví dụ xuyên suốt của bài là chức năng tiếp nhận và xác nhận đăng ký các đợt mở lớp của một nền tảng đào tạo.

### 2.1. Thu thập ngôn ngữ từ tình huống thực

Các nguồn hữu ích bao gồm mô tả quy trình, quy định nghiệp vụ, form hiện tại, báo cáo, ví dụ phiếu xử lý, kịch bản hỗ trợ khách hàng và trao đổi với chuyên gia nghiệp vụ. Thay vì hỏi chung chung “có những entity nào?”, hãy hỏi:

| Câu hỏi làm rõ | Thông tin cần tìm |
| --- | --- |
| “Khi học viên nhấn nút Đăng ký, điều gì đã xảy ra?” | Tên hành động, kết quả tức thời và trạng thái mới |
| “Khi nào học viên chắc chắn có chỗ?” | Điều kiện xác nhận, cam kết và bất biến số chỗ |
| “Nếu hai người cùng tranh một chỗ cuối?” | Quy tắc ưu tiên, điểm cần bảo đảm nhất quán |
| “Khi một người hủy đăng ký, chỗ được trả lại lúc nào?” | Chuyển trạng thái, ngoại lệ và tác động liên quan |
| “Có được đăng ký hai lần vào cùng đợt lớp?” | Quy tắc duy nhất và cách hiểu “đăng ký đang hoạt động” |
| “Từ ‘khóa học’ có nghĩa gì với bộ phận nội dung và vận hành?” | Ranh giới ngữ cảnh và khả năng một từ mang nhiều nghĩa |

Một buổi thảo luận hiệu quả ghi nhận **câu nói nguyên văn**, người nói, ví dụ thực tế và các chỗ chưa thống nhất. Đừng vội chuyển tất cả lời nói thành tên bảng hoặc màn hình.

### 2.2. Phân loại những gì nghe được

Có thể dùng bốn nhóm chính để bắt đầu phân tích:

- **Khái niệm/danh từ:** Học viên, Khóa học, Đợt mở lớp, Đăng ký, Chỗ được phân bổ.
- **Hành động/động từ:** Yêu cầu đăng ký, Xác nhận đăng ký, Hủy đăng ký, Đóng nhận đăng ký.
- **Trạng thái và kết quả:** Đang chờ, Đã xác nhận, Đã hủy, Hết chỗ, Đóng đăng ký.
- **Quy tắc và điều kiện:** Mỗi học viên chỉ có một đăng ký đang hoạt động cho cùng đợt lớp; số đăng ký đã xác nhận không vượt chỉ tiêu.

Phân loại giúp phát hiện lỗi đặt tên: `Enrollment` là khái niệm, `ConfirmEnrollment` là hành động, còn `EnrollmentConfirmed` mô tả việc **đã xảy ra**. Ba tên này phục vụ ba mục đích khác nhau.

### 2.3. Làm rõ bất đồng ngay trên ví dụ

Thay vì tranh luận định nghĩa trừu tượng, hãy đặt một ca có số liệu:

> Đợt mở lớp có chỉ tiêu 20 chỗ; hiện 19 đăng ký đã xác nhận và 5 yêu cầu đăng ký đang chờ. Khi một yêu cầu thứ sáu được gửi, lớp còn chỗ hay đã hết chỗ?

Trong **quy tắc minh họa được chọn cho bài này**, đơn đang chờ *không giữ chỗ*. Vì vậy, đợt lớp còn **1 chỗ để xác nhận**; có thể tiếp nhận thêm yêu cầu đang chờ nếu chưa đóng nhận đăng ký. Chỉ một trong những yêu cầu được xác nhận tiếp theo có thể nhận chỗ cuối cùng.

Đây là **giả định nghiệp vụ của ví dụ**, không phải định luật cho mọi nền tảng đào tạo. Một hệ thống khác có thể giữ chỗ khi gửi yêu cầu và cần một bộ thuật ngữ/quy tắc khác. Điểm quan trọng là mọi bên thống nhất **chính xác hệ thống này hành xử ra sao**.

## 3. Lập từ điển miền có ví dụ và ranh giới rõ ràng

Một từ điển miền (*domain glossary*) nên có **tên được chọn, định nghĩa nghiệp vụ, điều không có nghĩa, ví dụ và quy tắc liên quan**. Không nên chỉ liệt kê “đăng ký = enrollment” mà bỏ qua trạng thái và hành vi.

Bảng dưới đây là một bộ thuật ngữ đề xuất cho **ngữ cảnh Vận hành đăng ký lớp** trong ví dụ:

| Thuật ngữ được chọn | Định nghĩa trong ngữ cảnh | Phân biệt với |
| --- | --- | --- |
| **Khóa học** (*Course*) | Nội dung đào tạo có mục tiêu và chương trình học | **Đợt mở lớp** là một lần tổ chức cụ thể của khóa học |
| **Đợt mở lớp** (*CourseOffering*) | Lần tổ chức khóa học với thời gian, chỉ tiêu và trạng thái nhận đăng ký riêng | Không đồng nhất với danh mục khóa học |
| **Học viên** (*Learner*) | Người được hệ thống nhận diện là chủ thể tham gia đào tạo | Tài khoản đăng nhập có thể là người quản trị/giảng viên |
| **Đăng ký** (*Enrollment*) | Bản ghi thể hiện quan hệ đăng ký của một học viên với một đợt mở lớp | Không tự động chứng minh đã được phân chỗ |
| **Yêu cầu đăng ký** (*RequestEnrollment*) | Hành động tạo đăng ký ở trạng thái **Đang chờ** | Khác **Xác nhận đăng ký** |
| **Đang chờ** (*PENDING*) | Đăng ký đã được tiếp nhận, chưa có chỗ được phân bổ | Không phải **Đã xác nhận** |
| **Xác nhận đăng ký** (*ConfirmEnrollment*) | Hành động xét điều kiện và phân bổ một chỗ cho đăng ký hợp lệ | Không đồng nghĩa với gửi email xác nhận |
| **Đã xác nhận** (*CONFIRMED*) | Đăng ký đã được phân bổ một chỗ | Không đồng nghĩa “đã thanh toán” nếu có hệ thống thanh toán riêng |
| **Hủy đăng ký** (*CancelEnrollment*) | Hành động kết thúc một đăng ký theo quy tắc hủy | Không đồng nhất với xóa bản ghi khỏi database |
| **Đã hủy** (*CANCELLED*) | Đăng ký không còn hoạt động; nếu trước đó đã xác nhận thì có thể trả lại chỗ theo chính sách | Không quay lại **Đang chờ** nếu không có quy trình phục hồi |
| **Chỉ tiêu** (*Capacity*) | Số chỗ tối đa được phép phân bổ trong một đợt mở lớp | Không phải số yêu cầu đang chờ |
| **Số chỗ còn lại** (*AvailableSeats*) | `Capacity - ConfirmedCount` trong quy tắc minh họa | Không phải số người chưa có mặt trong lớp |

Quy ước quan trọng:

- **Một thuật ngữ có một nghĩa chính trong ngữ cảnh đã chọn.** Ghi các từ đồng nghĩa hoặc tên cũ như “ghi danh” dưới mục đang dùng, đồng thời chỉ rõ khi nào không được dùng nữa.
- **Định nghĩa phải có khả năng kiểm chứng bằng ví dụ.** “Đã xác nhận” phải dẫn tới hậu quả cụ thể: giảm số chỗ còn lại và phát sinh kết quả xác nhận.
- **Không trộn thuật ngữ công nghệ vào định nghĩa nghiệp vụ.** “Đăng ký là một row trong bảng enrollment” mô tả persistence, không định nghĩa ý nghĩa của đăng ký.
- **Ngôn ngữ có thể bằng tiếng Việt, code có thể bằng tiếng Anh.** Chỉ cần bảng ánh xạ nhất quán và có cùng ngữ nghĩa, ví dụ “Đợt mở lớp” ↔ `CourseOffering`. Không dịch máy những thuật ngữ mơ hồ theo từng file.

Một mục glossary hoàn chỉnh hơn có thể ghi: **Thuật ngữ:** “Xác nhận đăng ký”; **Định nghĩa:** “Phân bổ một chỗ cho một đăng ký đang chờ khi đợt lớp còn chỗ”; **Tiền điều kiện:** đăng ký hợp lệ, đợt lớp còn nhận xác nhận; **Hậu điều kiện:** trạng thái thành `CONFIRMED` và số chỗ đã phân bổ tăng một; **Ngoại lệ:** hết chỗ hoặc đăng ký đã hủy; **Người xác nhận:** đại diện vận hành lớp học.

## 4. Chuẩn hóa ngôn ngữ cho hành động, sự kiện và câu hỏi

Các hành động nên có **động từ cụ thể + đối tượng miền**. Đừng dùng một phương thức `process()` cho mọi trường hợp rồi buộc người đọc tra code để hiểu hành vi.

### 4.1. Phân biệt lệnh, sự kiện và truy vấn

| Loại | Ý nghĩa | Cách đặt tên ví dụ | Điều cần chú ý |
| --- | --- | --- | --- |
| **Command / yêu cầu hành động** | Đề nghị hệ thống thực hiện một thay đổi; có thể bị từ chối | `RequestEnrollment`, `ConfirmEnrollment`, `CancelEnrollment` | Chưa chứng minh hành động thành công |
| **Domain event / sự kiện đã xảy ra** | Một sự thật nghiệp vụ đã được ghi nhận | `EnrollmentRequested`, `EnrollmentConfirmed`, `EnrollmentCancelled` | Thường dùng quá khứ; chỉ phát khi trạng thái tương ứng được xác lập |
| **Query / câu hỏi** | Yêu cầu đọc thông tin mà không chủ ý thay đổi trạng thái nghiệp vụ | `GetAvailableSeats`, `ListPendingEnrollments` | Tên phải cho biết thông tin trả về |
| **Business rule / quy tắc** | Điều kiện quyết định một lệnh hợp lệ và kết quả ra sao | “Không xác nhận khi chỉ tiêu đã đầy” | Dùng ngôn ngữ khẳng định, có thể thành test |

Lưu ý: `EnrollmentConfirmed` nói rằng nghiệp vụ đã xác nhận đăng ký; `ConfirmationEmailSent` chỉ nói cơ chế gửi thư đã xử lý một thông báo. **Gửi email thành công không tự làm đăng ký được xác nhận.**

### 4.2. Đặt tên theo ý nghĩa, tránh theo cơ sở dữ liệu và màn hình

| Tên mơ hồ hoặc gắn kỹ thuật | Tên nghiệp vụ gợi ý | Vì sao rõ hơn? |
| --- | --- | --- |
| `UpdateEnrollmentStatus` | `ConfirmEnrollment` hoặc `CancelEnrollment` | Mỗi hành động có điều kiện và hậu quả khác nhau |
| `InsertRegistrationRow` | `RequestEnrollment` | Người dùng yêu cầu đăng ký, không quan tâm câu SQL |
| `EnrollmentManager.process()` | `ConfirmEnrollment.execute()` | Diễn đạt một use case có thể xác định |
| `isValid = true` | `canConfirmEnrollment` hoặc kết quả có nguyên nhân | Nêu rõ “hợp lệ để làm gì” |
| `notify()` | `NotifyLearnerOfConfirmation` | Chỉ rõ chủ thể và nội dung thông báo |
| `GetData` | `ListPendingEnrollments` | Diễn đạt câu hỏi nghiệp vụ |

Không nhất thiết mỗi động từ trở thành một class. Mức tách use case do độ phức tạp, ranh giới giao dịch và khả năng thay đổi quyết định. Tên nhất quán giúp **đưa ra quyết định đó một cách có lý do**.

### 4.3. Mô tả vòng đời bằng các từ đã thống nhất

```mermaid
stateDiagram-v2
    [*] --> PENDING: Yêu cầu đăng ký được tiếp nhận
    PENDING --> CONFIRMED: Xác nhận đăng ký (còn chỗ)
    PENDING --> CANCELLED: Hủy yêu cầu
    CONFIRMED --> CANCELLED: Hủy đăng ký (được phép)
    CANCELLED --> [*]
```

Trong ví dụ, `CANCELLED` là trạng thái kết thúc của đăng ký; nếu học viên muốn tham gia lại, cần bắt đầu **một yêu cầu đăng ký mới**, tùy quy tắc chống trùng. Sơ đồ chưa xử lý mọi tình huống thực tế (khóa thời hạn, danh sách chờ, hoàn tiền...), vì các chính sách đó cần được xác nhận trước khi thêm vào mô hình.

Một câu mô tả tốt sẽ dùng đúng từ trong glossary: “Khi **xác nhận đăng ký** đang chờ, hệ thống phân bổ một chỗ trong **đợt mở lớp** nếu **số chỗ còn lại** lớn hơn 0”. Không dùng luân phiên “duyệt”, “chốt”, “ghi danh” cho cùng hành động trừ khi nhóm đã xác nhận chúng thực sự đồng nghĩa.

## 5. Từ ngôn ngữ miền đến quy tắc và kịch bản chấp nhận

Ngôn ngữ chung không dừng ở đặt tên. Mỗi khái niệm và hành động quan trọng nên dẫn đến **tiền điều kiện, kết quả, bất biến và kịch bản chấp nhận**.

Giả sử nghiệp vụ xác nhận các quy tắc sau cho ví dụ:

- **R1:** Chỉ tiếp nhận yêu cầu đăng ký khi đợt mở lớp đang mở nhận đăng ký.
- **R2:** Một học viên không được có hai đăng ký **đang hoạt động** (`PENDING` hoặc `CONFIRMED`) trong cùng đợt lớp.
- **R3:** Yêu cầu `PENDING` chưa phân bổ chỗ; chỉ `CONFIRMED` mới tính vào `ConfirmedCount`.
- **R4:** Xác nhận chỉ thành công khi đăng ký đang `PENDING` và `AvailableSeats > 0`.
- **R5:** Số đăng ký `CONFIRMED` không bao giờ vượt `Capacity`, kể cả khi nhiều người xác nhận đồng thời.
- **R6:** Khi hủy một đăng ký đã xác nhận theo quy định, chỗ đó được giải phóng; hủy đơn đang chờ không làm thay đổi số chỗ đã phân bổ.

Các quy tắc là **lựa chọn cụ thể của bài học**; trong dự án thực tế phải được chuyên gia nghiệp vụ chấp nhận và ghi rõ phiên bản áp dụng.

### Kịch bản chấp nhận bằng ngôn ngữ nghiệp vụ

**Kịch bản A — Tiếp nhận yêu cầu:**

- **Giả sử** đợt lớp đang mở nhận đăng ký và học viên chưa có đăng ký đang hoạt động.
- **Khi** học viên yêu cầu đăng ký vào đợt lớp.
- **Thì** hệ thống tạo một `Enrollment` ở trạng thái `PENDING`; số chỗ đã phân bổ không đổi.

**Kịch bản B — Xác nhận chỗ cuối cùng:**

- **Giả sử** chỉ tiêu là 20, đã có 19 đăng ký `CONFIRMED` và một đăng ký `PENDING`.
- **Khi** nhân viên xác nhận đăng ký đang chờ đó.
- **Thì** đăng ký thành `CONFIRMED` và `AvailableSeats` từ 1 còn 0.

**Kịch bản C — Từ chối vì hết chỗ:**

- **Giả sử** `AvailableSeats = 0` và còn một đăng ký `PENDING`.
- **Khi** nhân viên yêu cầu xác nhận.
- **Thì** hệ thống từ chối với kết quả “hết chỗ”; đăng ký vẫn `PENDING` và số chỗ đã phân bổ không đổi.

**Kịch bản D — Hai yêu cầu xác nhận đồng thời:**

- **Giả sử** chỉ còn một chỗ và hai đăng ký khác nhau đều `PENDING`.
- **Khi** hai yêu cầu xác nhận chạy gần như đồng thời.
- **Thì** nhiều nhất một đăng ký chuyển thành `CONFIRMED`; `ConfirmedCount` không vượt `Capacity`.

Kịch bản D đòi hỏi **cơ chế nhất quán của hạ tầng** (ví dụ transaction, row lock hoặc optimistic concurrency), nhưng **bất biến R5 là chính sách nghiệp vụ**, không phải đặc điểm riêng của PostgreSQL. Phân biệt này giúp thiết kế đúng port và adapter mà vẫn giữ Dependency Rule.

## 6. Chấp nhận nhiều ngôn ngữ ở các ngữ cảnh nghiệp vụ khác nhau

“Thống nhất” **không có nghĩa toàn công ty phải dùng một mô hình với một nghĩa duy nhất cho mọi từ**. Trong DDD, mỗi *bounded context* có ngữ nghĩa và mô hình riêng. Những ngữ cảnh có thể chia sẻ thuật ngữ khi nghĩa thật sự trùng nhau; khi không trùng, cần dịch rõ ràng tại ranh giới.

Ví dụ với nền tảng đào tạo:

| Ngữ cảnh | Cách dùng từ | Điều không nên ép đồng nhất |
| --- | --- | --- |
| **Danh mục đào tạo** | `Course` mô tả chương trình học, nội dung và phiên bản | Một Course chưa phải một lịch mở lớp cụ thể |
| **Vận hành đăng ký lớp** | `CourseOffering` có lịch/chỉ tiêu; `Enrollment` đại diện quan hệ đăng ký | Không trộn Enrollment với bản ghi thanh toán |
| **Thanh toán** | `Payment` mô tả giao dịch, trạng thái thu tiền và hoàn tiền | `PaymentSettled` không đồng nghĩa `EnrollmentConfirmed` |
| **Định danh và truy cập** | `UserAccount` mô tả tài khoản, xác thực và vai trò hệ thống | Không mặc định mọi tài khoản là học viên |

Khi hệ thống thanh toán báo `PaymentSettled`, adapter tích hợp có thể ánh xạ thông điệp thành dữ liệu đầu vào để ứng dụng đăng ký lớp **đánh giá điều kiện** xác nhận. Nó không nên trực tiếp sửa trạng thái `Enrollment` bằng cách bỏ qua use case. Trong ví dụ của bài này, thanh toán chưa được đặt làm điều kiện xác nhận; nếu dự án có quy tắc đó, các bên phải bổ sung vào glossary và kịch bản R1–R6.

Các adapter ở vòng ngoài có thể làm **lớp chuyển đổi ngôn ngữ** giữa ngữ cảnh, ví dụ:

```text
Thông điệp từ ngữ cảnh Thanh toán:
    PaymentSettled(paymentId, reference)

       ↓ Adapter chuyển đổi / tra cứu ánh xạ

Dữ liệu hoặc lệnh theo ngữ cảnh Đăng ký lớp:
    PaymentEvidence(enrollmentId, paymentReference)
       ↓
    Use case quyết định bước tiếp theo theo chính sách đăng ký
```

Phép ánh xạ phải giải thích được ý nghĩa, định danh và trường hợp thất bại; không nên chỉ đổi tên field để giả vờ hai khái niệm là một.

## 7. Đưa ngôn ngữ đã thống nhất vào Clean Architecture

Sau khi thống nhất quy tắc, thuật ngữ nên xuất hiện nhất quán trong các thành phần:

```mermaid
flowchart TB
    Expert["Chuyên gia nghiệp vụ + nhóm phát triển"]
    Glossary["Glossary, quy tắc, kịch bản chấp nhận"]
    Domain["Entity: Enrollment, CourseOffering"]
    UseCase["Use case: RequestEnrollment, ConfirmEnrollment"]
    Port["Output port: EnrollmentRepository"]
    Adapter["Adapter: SqlEnrollmentRepository"]
    UI["HTTP / UI adapter: ánh xạ thuật ngữ giao diện"]
    Expert --> Glossary
    Glossary --> Domain
    Glossary --> UseCase
    UseCase --> Domain
    UseCase --> Port
    Adapter --> Port
    UI --> UseCase
```

Các mũi tên từ glossary là **mối liên hệ phân tích/thiết kế**; các mũi tên giữa các thành phần mã nguồn là **hướng phụ thuộc**. Cần phân biệt hai ý nghĩa nếu vẽ dependency graph tự động từ import. Cốt lõi vẫn là **domain/application không import SQL adapter, HTTP controller hay framework**.

| Khái niệm miền | Vị trí trách nhiệm trong Clean Architecture | Ví dụ ánh xạ |
| --- | --- | --- |
| Đăng ký / Đợt mở lớp | Entity hoặc mô hình miền | `Enrollment`, `CourseOffering` |
| Xác nhận đăng ký | Use case/application policy và hành vi domain | `ConfirmEnrollment.execute(command)` |
| Chỉ tiêu, còn chỗ, không trùng đăng ký | Bất biến/quy tắc miền, được ứng dụng điều phối | `offering.canConfirm()`, kiểm thử R2/R5 |
| Yêu cầu tra cứu/lưu đăng ký | Output port do phía trong sở hữu | `EnrollmentRepository` |
| Truy vấn bảng và cập nhật số chỗ nguyên tử | Infrastructure adapter | `SqlEnrollmentRepository` |
| Request body và HTTP status | Input/output adapter | JSON `offeringId` → command; kết quả → 201/409 |
| Chọn adapter và connection pool | Composition root | Tạo SQL adapter rồi inject vào use case |

### 7.1. Minh họa mã TypeScript dùng đúng thuật ngữ

Đoạn mã sau minh họa **hành động Yêu cầu đăng ký** (R1–R3). Để dễ đọc, các khối tương ứng những file riêng và bỏ qua các chi tiết khởi động framework.

```typescript
// domain/CourseOffering.ts
export type OfferingStatus = "OPEN" | "CLOSED";

export class CourseOffering {
  constructor(
    public readonly id: string,
    public readonly status: OfferingStatus
  ) {}

  acceptsEnrollmentRequests(): boolean {
    return this.status === "OPEN";
  }
}
```

```typescript
// domain/Enrollment.ts
export type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

export class Enrollment {
  private constructor(
    public readonly id: string,
    public readonly learnerId: string,
    public readonly offeringId: string,
    public readonly status: EnrollmentStatus
  ) {}

  static request(
    id: string,
    learnerId: string,
    offeringId: string
  ): Enrollment {
    if (!id || !learnerId || !offeringId) {
      throw new Error("ENROLLMENT_IDENTIFIERS_REQUIRED");
    }
    return new Enrollment(id, learnerId, offeringId, "PENDING");
  }
}
```

```typescript
// application/enrollment/ports.ts
import type { CourseOffering } from "../../domain/CourseOffering";
import type { Enrollment } from "../../domain/Enrollment";

export interface CourseOfferingReader {
  findById(id: string): Promise<CourseOffering | null>;
}

export interface EnrollmentRepository {
  // Bảo đảm không tạo bản ghi thứ hai đang hoạt động cho cặp này.
  createPendingIfAbsent(
    enrollment: Enrollment
  ): Promise<"CREATED" | "ALREADY_ACTIVE">;
}

export interface EnrollmentIdGenerator {
  nextId(): string;
}
```

```typescript
// application/enrollment/RequestEnrollment.ts
import { Enrollment } from "../../domain/Enrollment";
import type {
  CourseOfferingReader,
  EnrollmentRepository,
  EnrollmentIdGenerator
} from "./ports";

export type RequestEnrollmentResult =
  | { kind: "REQUESTED"; enrollmentId: string }
  | { kind: "OFFERING_NOT_FOUND" }
  | { kind: "ENROLLMENT_CLOSED" }
  | { kind: "ALREADY_ACTIVE" };

export class RequestEnrollment {
  constructor(
    private readonly offerings: CourseOfferingReader,
    private readonly enrollments: EnrollmentRepository,
    private readonly ids: EnrollmentIdGenerator
  ) {}

  async execute(command: {
    learnerId: string;
    offeringId: string;
  }): Promise<RequestEnrollmentResult> {
    const offering = await this.offerings.findById(command.offeringId);
    if (!offering) return { kind: "OFFERING_NOT_FOUND" };

    if (!offering.acceptsEnrollmentRequests()) {
      return { kind: "ENROLLMENT_CLOSED" };
    }

    const enrollment = Enrollment.request(
      this.ids.nextId(), command.learnerId, offering.id
    );
    const result = await this.enrollments.createPendingIfAbsent(enrollment);

    if (result === "ALREADY_ACTIVE") {
      return { kind: "ALREADY_ACTIVE" };
    }
    return { kind: "REQUESTED", enrollmentId: enrollment.id };
  }
}
```

Ý nghĩa trong ví dụ:

- `Enrollment.request()` tạo trạng thái `PENDING`, phù hợp định nghĩa “Yêu cầu đăng ký”.
- `CourseOffering.acceptsEnrollmentRequests()` phản ánh chính sách “đợt lớp đang mở”.
- `RequestEnrollment` điều phối nghiệp vụ theo tên người vận hành hiểu được.
- `EnrollmentRepository.createPendingIfAbsent()` là **hợp đồng ứng dụng yêu cầu tính duy nhất**; adapter SQL phải hiện thực thao tác một cách **nguyên tử** (ví dụ điều kiện/constraint phù hợp và transaction), không thể chỉ “SELECT rồi INSERT” không khóa mà mong tránh trùng khi chạy đồng thời.
- Chỉ có adapter mới cần biết ORM, SQL và schema. Composition root cung cấp các implementation `CourseOfferingReader`, `EnrollmentRepository`, `EnrollmentIdGenerator` lúc chạy.

Đoạn mã minh họa R1–R3 và một phần R2. Nó **chưa triển khai use case Xác nhận đăng ký**, kiểm soát đồng thời cho R5, phân quyền, yêu cầu định dạng ID hay mọi trường hợp lỗi hạ tầng. Trong triển khai thực, cần bổ sung các nhánh đó. Lưu ý riêng R1 có thể thay đổi trong lúc use case đang chạy; nếu việc đóng nhận đăng ký phải có hiệu lực nguyên tử với thao tác tạo đăng ký, hợp đồng persistence cần phối hợp điều kiện này trong cùng đơn vị nhất quán.

### 7.2. Adapter dịch ngôn ngữ bên ngoài tại boundary

Ví dụ API công khai dùng `POST /enrollment-requests`, JSON `learnerId`/`offeringId`; HTTP adapter diễn giải request thành command của `RequestEnrollment` và ánh xạ `ALREADY_ACTIVE` sang một HTTP conflict phù hợp. Use case không nhận `Request` của Express/Spring và cũng không trả `HttpResponse`.

Nếu một hệ thống cũ gọi “course session” là `class_run` trong bảng dữ liệu, SQL adapter có thể ánh xạ field `class_run_id` thành `offeringId`. **Không cần đổi schema trước khi có thể dùng thuật ngữ miền trong application**; adapter là điểm chuyển đổi có kiểm soát.

### 7.3. Tên class đúng chưa chứng minh kiến trúc đúng

Một use case tên đẹp như `ConfirmEnrollment` nhưng import `PrismaClient` để tự truy vấn vẫn vi phạm Dependency Rule. Ngược lại, một port mang tên `EnrollmentRepository` nhưng trả `PrismaEnrollmentModel` cũng kéo chi tiết hạ tầng vào lõi. Ngôn ngữ miền giúp tạo boundary **có ý nghĩa**, còn Dependency Rule quyết định **phụ thuộc mã nguồn được phép đi đâu**. Hai nguyên tắc bổ trợ nhau.

## 8. Kiểm thử ngôn ngữ bằng ví dụ cụ thể

Người làm nghiệp vụ cần đọc kịch bản và đồng ý rằng đó là hành vi mong đợi. Lập trình viên cần biến cùng kịch bản ấy thành test của use case/entity, thay vì viết những bài test chỉ kiểm tra chi tiết gọi ORM.

Ví dụ với `RequestEnrollment`, một kiểm thử dùng fake port:

```typescript
// tests/RequestEnrollment.test.ts (minh họa Vitest)
import { expect, it } from "vitest";
import { CourseOffering } from "../domain/CourseOffering";
import { RequestEnrollment } from "../application/enrollment/RequestEnrollment";
import type {
  CourseOfferingReader, EnrollmentRepository, EnrollmentIdGenerator
} from "../application/enrollment/ports";
import type { Enrollment } from "../domain/Enrollment";

class FakeOfferingReader implements CourseOfferingReader {
  constructor(private readonly offering: CourseOffering | null) {}
  async findById(): Promise<CourseOffering | null> {
    return this.offering;
  }
}

class FakeEnrollmentRepository implements EnrollmentRepository {
  readonly saved: Enrollment[] = [];
  async createPendingIfAbsent(
    enrollment: Enrollment
  ): Promise<"CREATED" | "ALREADY_ACTIVE"> {
    if (this.saved.some(x => x.learnerId === enrollment.learnerId &&
                              x.offeringId === enrollment.offeringId &&
                              x.status !== "CANCELLED")) {
      return "ALREADY_ACTIVE";
    }
    this.saved.push(enrollment);
    return "CREATED";
  }
}

class FixedIds implements EnrollmentIdGenerator {
  nextId(): string { return "ENR-001"; }
}

it("tiếp nhận yêu cầu thành trạng thái đang chờ", async () => {
  const store = new FakeEnrollmentRepository();
  const useCase = new RequestEnrollment(
    new FakeOfferingReader(new CourseOffering("O-01", "OPEN")),
    store,
    new FixedIds()
  );

  const result = await useCase.execute({
    learnerId: "L-01", offeringId: "O-01"
  });

  expect(result).toEqual({
    kind: "REQUESTED", enrollmentId: "ENR-001"
  });
  expect(store.saved[0].status).toBe("PENDING");
});

it("không tiếp nhận khi đợt lớp đã đóng", async () => {
  const store = new FakeEnrollmentRepository();
  const useCase = new RequestEnrollment(
    new FakeOfferingReader(new CourseOffering("O-01", "CLOSED")),
    store,
    new FixedIds()
  );

  expect(await useCase.execute({
    learnerId: "L-01", offeringId: "O-01"
  })).toEqual({ kind: "ENROLLMENT_CLOSED" });
  expect(store.saved).toHaveLength(0);
});
```

Những test này khẳng định **“tiếp nhận yêu cầu” không có nghĩa “đã xác nhận”**, và đợt lớp đóng thì không được tiếp nhận. Chúng không chứng minh rằng adapter database thực sự bảo đảm tính duy nhất khi nhiều request đồng thời. Cần thêm **integration test** với database/constraint thật cho R2 và kịch bản cạnh tranh R5.

Một test có tên `shouldInsertRow()` chỉ nói về cách lưu dữ liệu; `shouldRejectEnrollmentRequestWhenOfferingIsClosed()` nói thẳng quy tắc nghiệp vụ, thường có giá trị trao đổi và bảo trì cao hơn.

## 9. Duy trì ngôn ngữ chung khi yêu cầu thay đổi

Ngôn ngữ miền có thể thay đổi khi nghiệp vụ được khám phá sâu hơn. Có thể duy trì theo một quy trình nhẹ:

1. **Ghi nhận thuật ngữ gây tranh luận:** trích câu nói hoặc ví dụ, nêu các nghĩa đang bị dùng.
2. **Xác định ngữ cảnh:** thuật ngữ thuộc vận hành đăng ký, nội dung đào tạo hay thanh toán? Ai đủ thẩm quyền xác nhận nghĩa trong ngữ cảnh đó?
3. **Chọn định nghĩa bằng tình huống phản ví dụ:** định nghĩa mới có phân biệt được `PENDING` và `CONFIRMED`, khóa học và đợt mở lớp không?
4. **Nối định nghĩa với quy tắc và dữ liệu:** bổ sung trạng thái, bất biến, yêu cầu concurrency, điều kiện hủy và kết quả lỗi.
5. **Cập nhật xuyên suốt:** glossary, mô hình domain, use case, port, event, kịch bản chấp nhận, tài liệu API và nhãn UI khi thích hợp.
6. **Đánh giá tương thích:** đổi tên trường API, message hoặc database là thay đổi hợp đồng bên ngoài; cân nhắc versioning, mapping tương thích và migration.
7. **Xác minh bằng ví dụ mới:** yêu cầu chuyên gia nghiệp vụ duyệt tình huống trước/sau, kiểm tra test và đồ thị phụ thuộc mã nguồn.

### Checklist cho code review và phân tích nghiệp vụ

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Tên entity/use case có được người nghiệp vụ hiểu và phân biệt rõ không? | Có định nghĩa, tình huống sử dụng, không dùng tên tổng quát |
| Cùng một từ có hai nghĩa khác nhau trong cùng ngữ cảnh không? | Các nghĩa mâu thuẫn đã được tách hoặc đổi tên |
| Lệnh, kết quả và sự kiện có diễn đạt đúng thời điểm không? | `ConfirmEnrollment` khác `EnrollmentConfirmed` |
| Mọi trạng thái có điều kiện vào/ra và hậu quả rõ không? | Có bảng quy tắc, sơ đồ trạng thái, acceptance test |
| Các port có dùng ngôn ngữ của phía trong không? | Không lộ kiểu ORM, HTTP, SDK |
| Bản dịch giữa các ngữ cảnh có minh bạch không? | Có mapping, nguồn sự thật và quy tắc xử lý lỗi |
| Các ràng buộc cạnh tranh đã được thể hiện? | Có bất biến nghiệp vụ và cơ chế kiểm chứng ở adapter |
| Các từ đồng nghĩa/tên cũ có được xử lý? | Glossary đánh dấu tên ưu tiên, lịch sử, người xác nhận |

### Những sai lầm thường gặp

| Sai lầm | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| Để lập trình viên tự đặt tên chỉ từ tên bảng | Mô hình bị dẫn dắt bởi schema, bỏ sót quy tắc | Tham gia phân tích cùng người vận hành nghiệp vụ |
| Dùng “đăng ký”, “ghi danh”, “xác nhận” như từ đồng nghĩa | Trạng thái và hậu quả bị trộn | Định nghĩa từng hành động và trạng thái bằng ví dụ |
| Xây glossary nhưng code và test tiếp tục dùng `processData` | Ngôn ngữ không tác động tới quyết định thiết kế | Dùng thuật ngữ đã chọn trong entity/use case/test |
| Ép mọi bộ phận dùng cùng mô hình `Course` | Mô hình phình to và nghĩa xung đột | Tách ngữ cảnh, dịch rõ tại boundary |
| Định nghĩa dựa trên màn hình hoặc HTTP endpoint | Hành vi bị khóa vào một giao diện | Mô tả kết quả nghiệp vụ trước khi chọn adapter |
| Đặt mọi quy tắc vào SQL trigger hoặc controller | Khó kiểm thử độc lập, vi phạm ranh giới | Đưa chính sách về domain/application; adapter bảo đảm cơ chế |
| Đổi tên từ bên ngoài mà không xem tương thích | Làm hỏng consumer API/event/database | Thiết kế mapping, version/migration theo nhu cầu |
| Tạo tài liệu glossary quá phức tạp rồi không cập nhật | Tài liệu mất độ tin cậy | Duy trì ngắn gọn, gắn định nghĩa với kịch bản và code review |

## 10. Bài tập thực hành

**Bối cảnh:** một nền tảng đào tạo có 100 người đăng ký một khóa học, nhưng khóa đó được tổ chức thành hai đợt mở lớp khác ngày. Nhân viên nói “còn 3 suất”; một lập trình viên tính từ số tài khoản tạo mới, người khác tính từ số đơn đăng ký đang chờ.

Hãy thực hiện lần lượt:

1. Viết định nghĩa cho **Khóa học**, **Đợt mở lớp**, **Đăng ký**, **Chỗ còn lại** và **Xác nhận đăng ký**; nêu trường hợp dễ bị nhầm cho mỗi từ.
2. Chỉ ra “3 suất” phải gắn với đợt lớp nào và được tính từ trạng thái nào. Đặt câu hỏi cho nghiệp vụ nếu dữ kiện chưa đủ.
3. Phân loại các tên `ConfirmEnrollment`, `EnrollmentConfirmed`, `GetAvailableSeats` thành command, event và query.
4. Viết hai kịch bản chấp nhận cho trường hợp còn một chỗ và hai yêu cầu xác nhận chạy đồng thời.
5. Đề xuất entity, use case, output port và adapter cần có; vẽ mũi tên phụ thuộc theo Dependency Rule.
6. Nếu module thanh toán gọi `PaymentSettled` là “đăng ký thành công”, xác định vì sao câu nói đó có thể sai trong ngữ cảnh Vận hành đăng ký lớp và cần chuyển đổi ở đâu.

**Gợi ý tự đánh giá:** một phương án tốt làm rõ rằng **Course** khác **CourseOffering**; **Enrollment(PENDING)** không bảo đảm chỗ; “còn chỗ” phải tính trên **một đợt mở lớp cụ thể**; số xác nhận không vượt chỉ tiêu khi đồng thời; và UI/SQL adapter chỉ chuyển đổi dữ liệu, không tự định nghĩa lại quy tắc.

## 11. Kết luận

Xây dựng ngôn ngữ thống nhất cho miền là công việc **khám phá và thương lượng ý nghĩa nghiệp vụ**, không đơn thuần đổi tên biến. Hãy bắt đầu từ các câu nói và tình huống thực, thống nhất danh từ, động từ, trạng thái, bất biến và ngoại lệ; ghi thành glossary cùng kịch bản chấp nhận; rồi dùng chính ngôn ngữ đó trong entity, use case, port và kiểm thử.

Trong Clean Architecture, cách làm này giúp phía trong chứa **chính sách có ý nghĩa nghiệp vụ**, còn adapter và framework ở phía ngoài xử lý những chi tiết kỹ thuật. **Dependency Rule** giữ hướng phụ thuộc mã nguồn; **ngôn ngữ miền** giúp quyết định nên đặt *những ý nghĩa và hành vi nào* ở phía trong. Kết hợp hai yếu tố giúp mô hình dễ hiểu, kiểm thử đúng điều cần bảo vệ và tái cấu trúc ít gây hiểu nhầm hơn.
