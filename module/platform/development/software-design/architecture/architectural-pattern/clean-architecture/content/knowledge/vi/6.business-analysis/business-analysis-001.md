# Thu thập mục tiêu người dùng, tác nhân và kịch bản nghiệp vụ chủ đạo

## 1. Vì sao phải phân tích nghiệp vụ trước khi thiết kế kiến trúc?

Khi bắt đầu xây dựng một chức năng, nhóm phát triển thường nhận được những yêu cầu như “thêm nút đăng ký”, “tạo API ghi danh” hoặc “lưu học viên vào bảng enrollment”. Những mô tả này đã ngầm chọn một cách triển khai, nhưng chưa trả lời được các câu hỏi quan trọng hơn:

- Người dùng thực sự muốn đạt được kết quả gì?
- Ai được phép khởi tạo hoặc tham gia quy trình?
- Điều kiện nào khiến nghiệp vụ thành công, bị từ chối hoặc phải chờ?
- Hệ thống nào cung cấp dữ liệu cần thiết?
- Khi một bước thất bại, dữ liệu và trạng thái nghiệp vụ phải ra sao?

**Phân tích nghiệp vụ (business analysis)** làm rõ vấn đề, mục tiêu, tác nhân, phạm vi và các kịch bản trước khi chuyển chúng thành thiết kế phần mềm. Trong **Clean Architecture**, kết quả phân tích là đầu vào để xác định Domain policy, Use Case, boundary, port và adapter. Nếu nhóm chỉ lấy giao diện hoặc cấu trúc database làm điểm xuất phát, quy tắc nghiệp vụ dễ bị phân tán vào controller, truy vấn hoặc callback của framework.

Bài học này tập trung vào cách **thu thập mục tiêu người dùng, xác định tác nhân và mô tả kịch bản nghiệp vụ chủ đạo** bằng ví dụ nền tảng học tập. Sau khi học, người đọc có thể:

1. Xác định stakeholder, actor và system boundary.
2. Viết mục tiêu người dùng ở mức kết quả có ý nghĩa.
3. Thu thập thông tin qua phỏng vấn, quan sát, tài liệu và workshop.
4. Mô tả main success scenario cùng các nhánh thay thế và ngoại lệ.
5. Phân biệt quy tắc nghiệp vụ với yêu cầu giao diện hoặc kỹ thuật.
6. Chuyển kết quả phân tích thành use case và ranh giới phù hợp với Clean Architecture.

## 2. Phân biệt stakeholder, actor và user goal

Ba khái niệm này liên quan nhưng không đồng nghĩa.

| Khái niệm | Ý nghĩa | Ví dụ trong nền tảng học tập |
| --- | --- | --- |
| **Stakeholder (bên liên quan)** | Người hoặc tổ chức có lợi ích, trách nhiệm, ảnh hưởng hoặc chịu tác động từ hệ thống | Học viên, giảng viên, phòng đào tạo, bộ phận hỗ trợ, đơn vị vận hành |
| **Actor (tác nhân)** | Vai trò bên ngoài hệ thống đang phân tích, tương tác với hệ thống để đạt mục tiêu hoặc cung cấp/nhận thông tin | Học viên đăng ký khóa học; nhân viên đào tạo mở lớp; dịch vụ hồ sơ trả trạng thái tài khoản |
| **User goal (mục tiêu người dùng)** | Kết quả có ý nghĩa mà actor muốn đạt được qua một lần tương tác hoặc một quy trình | Học viên hoàn tất đăng ký một khóa học đủ điều kiện |

Một stakeholder không nhất thiết là actor trực tiếp. Ví dụ, ban giám hiệu có thể yêu cầu báo cáo tỷ lệ hoàn thành nhưng không sử dụng chức năng đăng ký; họ vẫn là stakeholder vì quyết định và chịu ảnh hưởng từ kết quả. Ngược lại, một dịch vụ xác thực có thể là actor hỗ trợ dù không phải con người và không phải người thụ hưởng cuối cùng.

### 2.1. Xác định đúng system boundary

Trước khi liệt kê actor, hãy phát biểu rõ hệ thống nào đang được phân tích. Ví dụ:

> Hệ thống đang xét là **dịch vụ đăng ký khóa học** của nền tảng học tập. Dịch vụ tiếp nhận yêu cầu đăng ký, kiểm tra điều kiện, tạo đăng ký và trả kết quả. Dịch vụ hồ sơ học viên, cổng thanh toán và hệ thống gửi thông báo là các hệ thống bên ngoài.

Khi boundary đã rõ, actor là vai trò hoặc hệ thống nằm **bên ngoài** boundary nhưng có tương tác với nó. Một module nội bộ như EnrollmentRepository không phải actor của use case; nó là thành phần triển khai bên trong hệ thống. Nếu thay đổi phạm vi phân tích từ toàn bộ nền tảng sang riêng dịch vụ đăng ký, một module trước đây ở bên trong có thể trở thành hệ thống bên ngoài. Vì vậy phải luôn ghi rõ boundary của sơ đồ.

~~~mermaid
flowchart LR
  LEARNER["Học viên"] --> ENROLL["Dịch vụ đăng ký khóa học"]
  STAFF["Nhân viên đào tạo"] --> ENROLL
  ENROLL <--> DIRECTORY["Dịch vụ hồ sơ học viên"]
  ENROLL <--> COURSE["Danh mục khóa học"]
  ENROLL --> NOTICE["Dịch vụ thông báo"]
  ENROLL --> REPORT["Hệ thống báo cáo"]
~~~

Sơ đồ context cho thấy ai tương tác với dịch vụ đăng ký và các hệ thống nào nằm ngoài phạm vi. Nó chưa mô tả lớp, database hoặc hướng phụ thuộc mã nguồn.

### 2.2. Phân loại actor

- **Primary actor (tác nhân chính):** khởi tạo use case để đạt mục tiêu. Ví dụ: học viên yêu cầu đăng ký khóa học.
- **Supporting actor (tác nhân hỗ trợ):** cung cấp dịch vụ hoặc dữ liệu để use case hoàn tất. Ví dụ: dịch vụ hồ sơ học viên trả về trạng thái hoạt động.
- **Offstage stakeholder (bên liên quan gián tiếp):** có lợi ích hoặc quy định cần được xem xét nhưng không tương tác trực tiếp trong kịch bản. Ví dụ: phòng đào tạo quy định điều kiện tiên quyết.

Một actor là **vai trò**, không nhất thiết là tên người, chức danh hay tài khoản cụ thể. Một nhân viên có thể đảm nhận nhiều vai trò; một vai trò có thể được nhiều người đảm nhận. Ghi “Học viên” thay vì tên một người cụ thể giúp kịch bản có thể tái sử dụng và kiểm thử.

### 2.3. Bảng actor cho ví dụ đăng ký khóa học

| Actor/Stakeholder | Loại | Mục tiêu hoặc đóng góp | Câu hỏi cần xác nhận |
| --- | --- | --- | --- |
| Học viên | Primary actor | Đăng ký khóa học phù hợp | Có được hủy hoặc đăng ký lại không? |
| Nhân viên đào tạo | Primary actor trong luồng quản trị | Hỗ trợ đăng ký hoặc xử lý ngoại lệ | Quyền thao tác và phạm vi lớp được phép xử lý? |
| Dịch vụ hồ sơ học viên | Supporting actor | Cung cấp trạng thái tài khoản | Trạng thái nào được coi là đủ điều kiện? |
| Danh mục khóa học | Supporting actor hoặc nguồn dữ liệu | Cung cấp lịch, trạng thái và điều kiện khóa học | Nguồn nào có thẩm quyền về số chỗ? |
| Dịch vụ thông báo | Supporting actor | Gửi xác nhận sau khi đăng ký | Gửi đồng bộ hay xử lý nền? |
| Phòng đào tạo | Stakeholder | Định nghĩa chính sách tuyển sinh | Ai phê duyệt thay đổi điều kiện? |

Một hệ thống bên ngoài có thể vừa là actor hỗ trợ trong use case này, vừa là system under analysis trong một phân tích khác. Vai trò phụ thuộc vào boundary và mục tiêu đang xem xét.

## 3. Thu thập mục tiêu và yêu cầu từ nhiều nguồn

Người yêu cầu thường trình bày giải pháp họ mong muốn, nhưng người phân tích cần tìm hiểu vấn đề và kết quả thực tế. “Thêm nút đăng ký ngay” có thể là một giải pháp; mục tiêu thực có thể là “học viên tự hoàn tất đăng ký mà không cần nhân viên nhập lại dữ liệu”. Hai cách diễn đạt dẫn đến thiết kế và tiêu chí thành công khác nhau.

### 3.1. Các phương pháp thu thập thông tin

| Phương pháp | Phù hợp khi | Cách thực hiện | Rủi ro cần chú ý |
| --- | --- | --- | --- |
| **Phỏng vấn** | Cần hiểu động cơ, quy tắc ngầm và trường hợp ngoại lệ | Hỏi người thực hiện, người quyết định và người chịu tác động | Câu trả lời có thể phản ánh trí nhớ hoặc ý kiến cá nhân |
| **Quan sát công việc** | Quy trình thực tế khác tài liệu hoặc lời mô tả | Quan sát một số lần xử lý từ đầu đến cuối | Không làm gián đoạn công việc; chú ý dữ liệu riêng tư |
| **Phân tích tài liệu** | Có biểu mẫu, quy định, hợp đồng API hoặc báo cáo hiện hành | Đối chiếu phiên bản, chủ sở hữu và hiệu lực tài liệu | Tài liệu có thể cũ hoặc mô tả quy trình lý tưởng |
| **Workshop** | Nhiều nhóm có quan điểm hoặc phụ thuộc khác nhau | Cùng vẽ quy trình, thống nhất thuật ngữ và quyết định còn mở | Người có tiếng nói lớn có thể lấn át nhóm khác |
| **Phân tích dữ liệu/sự cố** | Cần biết tần suất, điểm nghẽn và nguyên nhân lỗi | Xem log, ticket, báo cáo và số liệu đã được phép sử dụng | Tương quan không tự chứng minh nguyên nhân |
| **Prototype** | Khó diễn đạt trải nghiệm hoặc thứ tự thao tác | Cho người dùng thử bản phác thảo và hỏi về kết quả mong đợi | Không nhầm phản hồi về giao diện với xác nhận chính sách |

Không nên chỉ phỏng vấn người đặt hàng. Người dùng tuyến đầu, người xử lý ngoại lệ, nhóm vận hành và chủ sở hữu hệ thống tích hợp có thể nắm những điều kiện mà tài liệu chính thức không đề cập.

### 3.2. Câu hỏi phỏng vấn gợi mở

Đối với mục tiêu:

- Khi hoàn tất công việc này, anh/chị muốn đạt được kết quả gì?
- Vì sao kết quả đó quan trọng? Hiện tại đang gặp trở ngại nào?
- Điều gì khiến anh/chị xem một lần xử lý là thành công?
- Nếu không có chức năng mới, anh/chị sẽ xử lý bằng cách nào?

Đối với actor và quyền hạn:

- Ai khởi tạo quy trình, ai phê duyệt và ai nhận kết quả?
- Có vai trò nào được phép xử lý trường hợp mà người dùng thông thường không được phép?
- Hệ thống bên ngoài nào cung cấp dữ liệu hoặc nhận thông tin?
- Ai chịu trách nhiệm khi dữ liệu nguồn không đúng hoặc dịch vụ không khả dụng?

Đối với kịch bản:

- Trước khi bắt đầu, điều kiện nào phải được thỏa mãn?
- Sau mỗi bước, trạng thái hoặc dữ liệu nào thay đổi?
- Trường hợp nào thường bị từ chối, trì hoãn hoặc phải chuyển người xử lý?
- Nếu cùng một yêu cầu được gửi hai lần, hệ thống phải phản hồi thế nào?
- Nếu một hệ thống hỗ trợ timeout sau khi yêu cầu đã được tiếp nhận, làm sao biết thao tác đã thành công?

Đối với chính sách:

- Điều kiện này nằm trong quy định nào và ai có quyền thay đổi?
- Có khác biệt theo loại khóa học, thời gian, nhóm học viên hoặc địa điểm không?
- Nếu hai quy tắc xung đột, quy tắc nào được ưu tiên?
- Có thời điểm hiệu lực hoặc quy tắc chuyển tiếp cho các đăng ký đã tạo không?

### 3.3. Ghi nhận nguồn và mức độ chắc chắn

Không biến giả định thành yêu cầu đã được xác nhận. Mỗi phát hiện nên có nguồn, người xác nhận, ngày cập nhật và trạng thái:

| Phát hiện | Nguồn | Trạng thái | Cần làm rõ |
| --- | --- | --- | --- |
| Học viên chỉ đăng ký khóa học đang mở | Quy định đào tạo phiên bản hiện hành | Đã xác nhận | Không |
| Tài khoản phải hoạt động | Chủ sở hữu dịch vụ hồ sơ | Đang xác nhận | Định nghĩa trạng thái “tạm khóa” |
| Hết chỗ thì đưa vào danh sách chờ | Phỏng vấn nhân viên | Giả thuyết | Có áp dụng cho mọi khóa học không? |
| Email xác nhận phải gửi trong vài phút | Yêu cầu vận hành | Chờ thống nhất | Định nghĩa thời hạn và cách đo |

Đánh dấu rõ **đã xác nhận**, **giả thuyết**, **mâu thuẫn** hoặc **câu hỏi mở** giúp nhóm không xây dựng kiến trúc dựa trên một chi tiết chưa có chủ sở hữu.

## 4. Viết mục tiêu người dùng ở mức có ý nghĩa

Một mục tiêu tốt mô tả **kết quả mà actor cần đạt**, không phải danh sách thao tác hoặc tên màn hình.

| Mô tả yếu | Mục tiêu tốt hơn | Vì sao |
| --- | --- | --- |
| Mở trang khóa học | Tìm được khóa học phù hợp với điều kiện của mình | Nêu kết quả có ý nghĩa |
| Nhấn nút Đăng ký | Hoàn tất đăng ký một khóa học đủ điều kiện | Không gắn mục tiêu vào một giao diện |
| Ghi dữ liệu vào bảng enrollment | Tạo một đăng ký hợp lệ và nhận xác nhận | Nêu kết quả nghiệp vụ |
| Gọi API kiểm tra học viên | Xác minh học viên đủ điều kiện đăng ký | Nêu ý nghĩa của dữ liệu cần lấy |

### 4.1. Cấp độ mục tiêu

Có thể phân nhóm mục tiêu theo phạm vi:

- **Mục tiêu cấp cao (strategic):** kết quả rộng của tổ chức, như tăng tỷ lệ học viên hoàn tất thủ tục tự phục vụ.
- **Mục tiêu người dùng (user goal):** một kết quả hoàn chỉnh mà actor muốn đạt qua một tương tác, như đăng ký thành công một khóa học.
- **Mục tiêu hỗ trợ (subfunction):** bước nhỏ phục vụ mục tiêu lớn, như tìm khóa học, xác minh trạng thái hoặc xem lịch học.

Use case thường nên tập trung vào mục tiêu người dùng hoặc một hành vi hệ thống có ý nghĩa. Không nên biến mỗi click hoặc mỗi trường dữ liệu thành một use case riêng nếu chúng chỉ là bước nhỏ trong cùng một mục tiêu.

### 4.2. Mẫu ghi mục tiêu

~~~text
Actor chính:
Mục tiêu:
Giá trị nhận được:
Điều kiện để bắt đầu:
Kết quả mong đợi:
Phạm vi/giới hạn:
Stakeholder có liên quan:
~~~

Ví dụ:

~~~text
Actor chính: Học viên đã đăng nhập
Mục tiêu: Hoàn tất đăng ký một khóa học còn nhận đăng ký
Giá trị nhận được: Có chỗ học và biết trạng thái đăng ký của mình
Điều kiện để bắt đầu: Khóa học tồn tại và cho phép đăng ký
Kết quả mong đợi: Một đăng ký hợp lệ được ghi nhận và có mã tham chiếu
Phạm vi/giới hạn: Chưa bao gồm thanh toán học phí và hủy đăng ký
Stakeholder: Học viên, phòng đào tạo, chủ sở hữu hồ sơ học viên
~~~

Phạm vi/giới hạn rất quan trọng. Nếu không nói rõ “chưa bao gồm thanh toán”, các nhóm có thể đưa thêm cổng thanh toán vào use case mà chưa có yêu cầu hoặc quyền sở hữu phù hợp.

## 5. Xây dựng kịch bản nghiệp vụ chủ đạo

**Kịch bản (scenario)** mô tả một đường đi cụ thể qua tương tác giữa actor và hệ thống để đạt hoặc không đạt một mục tiêu. Một use case có thể có một main success scenario và nhiều nhánh thay thế hoặc ngoại lệ.

Một bản mô tả hữu ích thường gồm:

1. Tên và mục tiêu use case.
2. Actor chính, actor hỗ trợ và stakeholder liên quan.
3. Trigger (sự kiện khởi đầu).
4. Preconditions (điều kiện trước khi bắt đầu).
5. Main success scenario (luồng thành công chính).
6. Alternative flows (luồng thay thế vẫn có ý nghĩa hợp lệ).
7. Exception/error flows (lỗi hoặc điều kiện không thể tiếp tục).
8. Postconditions (trạng thái sau khi kết thúc).
9. Business rules và câu hỏi còn mở.

### 5.1. Main success scenario

Luồng chính mô tả trường hợp phổ biến nhất khi các điều kiện cần thiết đều thỏa mãn. Mỗi bước nên nêu actor hoặc hệ thống thực hiện hành động và kết quả quan sát được.

**UC-ENR-01 — Đăng ký khóa học**

| Thuộc tính | Mô tả |
| --- | --- |
| Mục tiêu | Học viên hoàn tất đăng ký một khóa học đủ điều kiện |
| Actor chính | Học viên |
| Actor hỗ trợ | Dịch vụ hồ sơ học viên, danh mục khóa học |
| Trigger | Học viên gửi yêu cầu đăng ký khóa học |
| Preconditions | Học viên đã được xác thực; khóa học có thể được tra cứu |
| Postconditions khi thành công | Một đăng ký duy nhất tồn tại; hệ thống trả mã và trạng thái đăng ký |

**Luồng thành công chính:**

1. Học viên chọn khóa học và gửi yêu cầu đăng ký.
2. Hệ thống xác định danh tính học viên từ ngữ cảnh xác thực và kiểm tra dữ liệu đầu vào.
3. Hệ thống lấy thông tin khóa học và xác nhận khóa học đang nhận đăng ký.
4. Hệ thống hỏi dịch vụ hồ sơ về trạng thái hoạt động của học viên.
5. Hệ thống kiểm tra các điều kiện nghiệp vụ còn lại.
6. Hệ thống tạo một đăng ký cho cặp học viên và khóa học.
7. Hệ thống trả mã đăng ký cùng trạng thái thành công.
8. Hệ thống ghi nhận yêu cầu thông báo xác nhận theo chính sách đã thống nhất.

Kịch bản này nói **điều gì xảy ra**, không quy định rằng phải có màn hình React, controller Express hay bảng PostgreSQL cụ thể.

### 5.2. Luồng thay thế và ngoại lệ

Không nên chỉ mô tả happy path. Các nhánh thể hiện chính sách quan trọng và thường giúp phát hiện ranh giới chưa rõ.

| Mã nhánh | Điều kiện | Hành vi mong đợi | Trạng thái sau cùng |
| --- | --- | --- | --- |
| A1 | Học viên đã đăng ký khóa học | Trả kết quả “đã đăng ký” hoặc phản hồi theo chính sách idempotency | Không tạo đăng ký thứ hai |
| A2 | Khóa học chưa mở đăng ký | Từ chối với lý do khóa học chưa mở | Không có đăng ký mới |
| A3 | Khóa học đã đóng | Từ chối theo quy tắc nghiệp vụ | Không có đăng ký mới |
| A4 | Học viên không hoạt động | Từ chối theo chính sách đủ điều kiện | Không có đăng ký mới |
| E1 | Dịch vụ hồ sơ không phản hồi | Báo lỗi tích hợp hoặc đưa yêu cầu vào trạng thái chờ theo chính sách | Không kết luận sai rằng học viên bị khóa |
| E2 | Database từ chối ghi do unique constraint | Ánh xạ thành kết quả đã tồn tại nếu đúng constraint; lỗi khác phải được báo riêng | Tối đa một đăng ký |
| E3 | Mất kết nối sau khi database đã ghi nhưng trước khi response đến client | Cho phép client truy vấn trạng thái hoặc gửi lại an toàn bằng idempotency key | Không tạo bản ghi trùng |
| E4 | Ghi nhận thông báo thất bại sau khi đăng ký thành công | Giữ đăng ký đã tạo; xử lý gửi lại theo cơ chế thông báo | Không làm mất kết quả nghiệp vụ |

**Luồng thay thế** không phải lúc nào cũng là lỗi. “Đã đăng ký từ trước” có thể là một kết quả hợp lệ nếu thao tác được thiết kế idempotent. Ngược lại, “dịch vụ hồ sơ timeout” là lỗi kỹ thuật, không nên gộp với “học viên không đủ điều kiện”.

### 5.3. Preconditions và postconditions

- **Precondition** là điều kiện cần đúng trước khi use case bắt đầu, chẳng hạn danh tính đã được xác thực. Nếu hệ thống phải tự thực hiện bước đó, hãy thể hiện như một bước hoặc use case riêng thay vì âm thầm giả định.
- **Postcondition** mô tả điều phải đúng sau khi use case kết thúc, cả khi thành công và khi thất bại.

Với đăng ký khóa học:

- Thành công: tồn tại tối đa một bản ghi đăng ký cho cặp học viên/khóa học; kết quả có mã tham chiếu.
- Bị từ chối do khóa học đóng: không tạo bản ghi mới.
- Dịch vụ hồ sơ không khả dụng: hệ thống không được biến lỗi kỹ thuật thành kết luận tài khoản không hoạt động.
- Thông báo chưa gửi được: trạng thái đăng ký đã commit vẫn được bảo toàn và có cách xử lý gửi lại nếu yêu cầu thông báo được chấp nhận.

Viết postcondition giúp xác định ranh giới transaction, yêu cầu idempotency và trách nhiệm phục hồi. Đây là thông tin quan trọng trước khi quyết định dùng synchronous HTTP, message queue hay outbox.

## 6. Phân biệt kịch bản, business rule và yêu cầu chất lượng

Các loại thông tin này bổ sung cho nhau nhưng cần ghi riêng để tránh biến một giải pháp kỹ thuật thành chính sách.

| Loại | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **User goal** | Actor muốn đạt kết quả gì? | Đăng ký khóa học |
| **Scenario** | Actor và hệ thống tương tác thế nào để đạt kết quả? | Chọn khóa học → xác minh → tạo đăng ký → nhận mã |
| **Business rule** | Điều gì phải đúng theo chính sách? | Một học viên không có hai đăng ký cho cùng một khóa học |
| **Functional requirement** | Hệ thống phải cung cấp hành vi nào? | Hệ thống phải trả trạng thái đăng ký và mã tham chiếu |
| **Quality attribute / non-functional requirement** | Hành vi phải đạt chất lượng nào? | 95% yêu cầu hoàn tất trong ngưỡng thời gian đã thỏa thuận |
| **Constraint** | Giới hạn hoặc điều kiện bắt buộc nào chi phối giải pháp? | Phải tích hợp với hệ thống hồ sơ hiện hành |

Ví dụ, “phải dùng PostgreSQL” thường là constraint hoặc quyết định kỹ thuật; nó không phải business rule. “Mỗi học viên chỉ có một đăng ký cho mỗi khóa học” là quy tắc nghiệp vụ. “Không quá một bản ghi” có thể được thực thi bằng unique constraint, nhưng cách triển khai không làm thay đổi chủ sở hữu ý nghĩa của quy tắc.

Yêu cầu chất lượng cần có cách đo và điều kiện kiểm thử. Câu “hệ thống phải nhanh” chưa đủ. Hãy xác định tải, phân vị thời gian, thời điểm đo, phạm vi lỗi và điều kiện hạ tầng trước khi dùng nó để ra quyết định kiến trúc.

## 7. Từ phân tích nghiệp vụ đến Clean Architecture

Sau khi hiểu mục tiêu, actor và kịch bản, nhóm mới có cơ sở xác định các thành phần phần mềm. Không nên ánh xạ máy móc mỗi actor thành một class, mỗi bước kịch bản thành một service hoặc mỗi danh từ thành một entity. Hãy xem **quy tắc, trạng thái và trách nhiệm** trước.

### 7.1. Bản đồ chuyển đổi

| Kết quả phân tích | Câu hỏi thiết kế | Thành phần Clean Architecture có thể hình thành |
| --- | --- | --- |
| Mục tiêu “đăng ký khóa học” | Hệ thống cần thực hiện quy trình nào? | Use Case EnrollStudent |
| Quy tắc “khóa học phải mở” | Bất biến thuộc khái niệm nào? | Entity/Domain policy Course |
| Học viên khởi tạo qua HTTP | Làm sao chuyển request thành input? | Inbound HTTP controller/adapter |
| Cần đọc khóa học | Use case cần hành vi đọc nào? | Port CourseReader |
| Cần kiểm tra trạng thái học viên | Use case cần hỏi điều gì? | Port StudentStatus |
| Cần ghi đăng ký duy nhất | Hợp đồng lưu trữ phải bảo đảm điều gì? | Port EnrollmentWriter |
| Prisma hiện thực lưu trữ | Chuyển contract thành thao tác DB thế nào? | Persistence adapter |
| Dịch vụ hồ sơ có API riêng | Dịch giao thức và lỗi ra sao? | Integration adapter |
| Chọn các implementation lúc khởi động | Ai tạo và nối các đối tượng? | Composition root |

### 7.2. Sơ đồ phụ thuộc sau khi phân tích

Trong sơ đồ dưới đây, mũi tên A → B có nghĩa mã nguồn A phụ thuộc vào B:

~~~mermaid
flowchart TB
  subgraph OUT["Lớp ngoài / Adapters và Drivers"]
    HTTP["HTTP Controller"]
    DB["Prisma Enrollment Adapter"]
    STUDENT["Student Directory HTTP Adapter"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    UC["EnrollStudent Use Case"]
    COURSEPORT["CourseReader port"]
    STATUSPORT["StudentStatus port"]
    WRITEPORT["EnrollmentWriter port"]
  end
  subgraph DOMAIN["Domain"]
    COURSE["Course / Enrollment policies"]
  end
  ROOT --> HTTP
  ROOT --> DB
  ROOT --> STUDENT
  ROOT --> UC
  HTTP --> UC
  UC --> COURSEPORT
  UC --> STATUSPORT
  UC --> WRITEPORT
  UC --> COURSE
  DB --> COURSEPORT
  DB --> WRITEPORT
  STUDENT --> STATUSPORT
  COURSEPORT --> COURSE
~~~

Use case biết mục tiêu và hợp đồng cần dùng, không biết Express, Prisma hoặc định dạng API của dịch vụ hồ sơ. Các adapter biết công nghệ ngoài và contract phía trong. Composition root chọn implementation và nối object graph. Kịch bản nghiệp vụ vì vậy trở thành một quy trình có thể kiểm thử bằng fake port mà không cần chạy toàn bộ hệ thống.

### 7.3. Không để actor hoặc giao diện quyết định mô hình Domain

Actor là vai trò bên ngoài, còn entity là mô hình bảo vệ chính sách bên trong. Không nhất thiết tạo class StudentActor chỉ vì có actor “Học viên”. Có thể có entity Student nếu miền nghiệp vụ cần quản lý trạng thái và hành vi của học viên. Cũng không nên đưa HttpRequest, UserSession hoặc response SDK vào entity chỉ vì chúng chứa dữ liệu liên quan đến người dùng.

Tương tự, một bước trong kịch bản như “gửi email” có thể được thể hiện bằng một outbound port nếu ứng dụng cần yêu cầu gửi thông báo. Tuy nhiên, nhà cung cấp email và chi tiết SDK thuộc adapter. Việc gửi email có phải là một phần bắt buộc của mục tiêu đăng ký hay chỉ là hiệu ứng phụ cần xử lý sau khi commit phải được xác nhận trong phân tích.

## 8. Quản lý phạm vi, ưu tiên và khả năng truy vết

Không phải mọi kịch bản đều có mức độ quan trọng như nhau. Để xác định phạm vi phát hành, hãy ghi:

- **Tần suất:** actor thực hiện thường xuyên đến mức nào?
- **Giá trị:** kết quả đóng góp gì cho người dùng hoặc tổ chức?
- **Rủi ro:** sai sót có gây mất dữ liệu, vi phạm chính sách hoặc ảnh hưởng lớn không?
- **Phụ thuộc:** có cần hệ thống hoặc nhóm khác trước khi hoàn tất không?
- **Độ bất định:** quy tắc nào chưa được chủ sở hữu xác nhận?

Một ma trận ưu tiên đơn giản:

| Kịch bản | Giá trị | Rủi ro | Bất định | Hướng xử lý |
| --- | --- | --- | --- | --- |
| Đăng ký khóa học hợp lệ | Cao | Cao | Trung bình | Làm rõ và triển khai sớm |
| Gửi email xác nhận | Trung bình | Thấp | Trung bình | Xác nhận thời hạn và cơ chế retry |
| Nhân viên sửa đăng ký thủ công | Trung bình | Cao | Cao | Workshop về quyền hạn và audit |
| Hủy đăng ký | Cao | Cao | Cao | Phân tích riêng chính sách hoàn chỗ/hoàn phí |

### 8.1. Ma trận truy vết

Mỗi yêu cầu nên liên kết với nguồn, mục tiêu, kịch bản, quy tắc và cách xác minh. Ví dụ:

| ID | Yêu cầu/quy tắc | Nguồn | Kịch bản | Thành phần dự kiến | Kiểm chứng |
| --- | --- | --- | --- | --- | --- |
| BR-01 | Chỉ khóa học đang mở mới nhận đăng ký | Phòng đào tạo | UC-ENR-01, A2/A3 | Domain policy | Unit test khóa học mở/đóng |
| BR-02 | Tài khoản phải hoạt động | Chủ sở hữu hồ sơ | UC-ENR-01, A4 | Application + StudentStatus port | Test true/false và lỗi tích hợp |
| BR-03 | Một đăng ký cho mỗi cặp học viên/khóa học | Quy định đăng ký | UC-ENR-01, A1/E2 | Application contract + DB constraint | Integration/concurrency test |
| FR-01 | Trả mã tham chiếu khi đăng ký thành công | Người dùng sản phẩm | UC-ENR-01 | Use case output + presenter | API acceptance test |
| NFR-01 | Thời gian phản hồi trong ngưỡng đã thỏa thuận | Vận hành | UC-ENR-01 | Adapter, DB, runtime | Performance test |

Truy vết hai chiều giúp trả lời: “Yêu cầu này đến từ đâu và ai xác nhận?” cũng như “Nếu quy tắc này đổi, kịch bản và kiểm thử nào cần cập nhật?”. Khi yêu cầu bị loại bỏ, nhóm có thể nhận diện những thành phần không còn cần thiết.

## 9. Các lỗi phân tích thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Bắt đầu bằng màn hình hoặc endpoint | Quy trình bị khóa vào một kênh giao tiếp | Hỏi mục tiêu và kết quả actor muốn đạt |
| Gọi mọi stakeholder là actor | Sơ đồ tương tác lẫn lộn, khó xác định boundary | Xác định ai thực sự trao đổi với hệ thống |
| Mục tiêu chỉ là thao tác nhỏ | Use case bị chia quá vụn | Nâng mô tả lên kết quả có giá trị hoàn chỉnh |
| Chỉ ghi luồng thành công | Bỏ sót chính sách và hành vi khi lỗi | Phân tích nhánh thay thế, ngoại lệ và postcondition |
| Giả định API ngoài luôn sẵn sàng | Lỗi kỹ thuật bị hiểu thành kết quả nghiệp vụ | Mô tả timeout, retry, trạng thái không xác định |
| Nhầm business rule với công nghệ | Domain phụ thuộc framework/database | Ghi riêng quy tắc và cơ chế triển khai |
| Không ghi người sở hữu quyết định | Nhóm tự suy diễn khi có xung đột | Ghi nguồn, người xác nhận và câu hỏi mở |
| Chốt microservice ngay từ đầu | Tăng chi phí vận hành trước khi có nhu cầu | Bắt đầu bằng module boundary; tách process khi có lý do |

## 10. Bài tập thực hành

Một nền tảng học tập muốn bổ sung chức năng cho học viên đăng ký khóa học. Hiện nay, học viên gửi yêu cầu cho nhân viên đào tạo; nhân viên kiểm tra khóa học, hỏi bộ phận hồ sơ về trạng thái học viên rồi nhập dữ liệu vào hệ thống. Nhóm sản phẩm muốn học viên tự thực hiện quy trình.

**Nhiệm vụ:**

1. Liệt kê stakeholder, primary actor và supporting actor; nêu rõ system boundary.
2. Viết ít nhất hai user goal, phân biệt mục tiêu hoàn chỉnh với thao tác giao diện.
3. Soạn bộ câu hỏi phỏng vấn cho học viên, nhân viên đào tạo và chủ sở hữu dịch vụ hồ sơ.
4. Viết main success scenario cho mục tiêu đăng ký khóa học.
5. Xác định ít nhất bốn nhánh thay thế/ngoại lệ và postcondition tương ứng.
6. Phân loại thông tin thành business rule, functional requirement, quality attribute và constraint.
7. Chuyển kết quả thành use case, Domain policy, inbound adapter, outbound ports và adapters.
8. Tạo ma trận truy vết từ yêu cầu đến kịch bản và kiểm thử.

**Gợi ý tự đánh giá:** Một bài phân tích tốt phải cho biết ai có thẩm quyền xác nhận điều kiện đăng ký; không được coi timeout của dịch vụ hồ sơ là trạng thái học viên không hoạt động; không được tạo đăng ký thứ hai khi request được gửi lại; và không được buộc use case phụ thuộc vào HTTP hoặc ORM. Nếu chưa có đủ dữ kiện, ghi câu hỏi mở thay vì tự chọn đáp án.

## 11. Kết luận

Phân tích nghiệp vụ bắt đầu từ **kết quả mà stakeholder cần**, xác định **actor thực sự tương tác với hệ thống** và mô tả **kịch bản từ trigger đến trạng thái sau cùng**. Phỏng vấn, quan sát, tài liệu và dữ liệu vận hành bổ sung cho nhau; mỗi phát hiện cần có nguồn và trạng thái xác nhận. Main success scenario chỉ là một phần của use case: nhánh thay thế, ngoại lệ, business rule và postcondition mới giúp nhóm hiểu đủ hành vi.

Khi chuyển sang Clean Architecture, mục tiêu và kịch bản dẫn đường cho Use Case; bất biến dẫn đường cho Domain; nhu cầu tương tác dẫn đường cho port; giao diện và công nghệ bên ngoài được đặt trong adapter; composition root kết nối các implementation. Làm rõ những điều này trước khi chọn framework hoặc schema giúp kiến trúc bảo vệ đúng chính sách và thay đổi đúng nơi khi yêu cầu thực sự đổi.
