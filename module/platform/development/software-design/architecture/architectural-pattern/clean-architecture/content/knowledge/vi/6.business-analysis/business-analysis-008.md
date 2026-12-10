# Chuyển kịch bản nghiệp vụ thành danh sách use case và tiêu chí chấp nhận

## 1. Vì sao phải đi từ kịch bản trước khi thiết kế các lớp?

Trong **Clean Architecture**, mã của entity, use case, boundary, adapter và composition root chỉ có giá trị khi thể hiện đúng **mục tiêu nghiệp vụ**. Nếu bắt đầu bằng màn hình, bảng dữ liệu hoặc API endpoint, đội phát triển dễ tạo các chức năng CRUD mà chưa trả lời được: ai muốn làm gì, khi nào được phép làm, kết quả nào là thành công và tình huống nào phải bị từ chối.

Bài học thuộc chương **Phân tích nghiệp vụ** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module tập trung áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để tái cấu trúc hệ thống dễ thay đổi hơn.

Mục tiêu của bài là biến **mô tả hoạt động thật của người dùng** thành ba kết quả có thể đưa cho nhóm thiết kế và kiểm thử:

1. **Danh sách use case có ranh giới rõ:** tên theo mục tiêu của actor, không chỉ theo thao tác trên dữ liệu.
2. **Đặc tả luồng cho từng use case:** điều kiện bắt đầu, luồng chính, luồng thay thế, lỗi và hậu điều kiện.
3. **Tiêu chí chấp nhận kiểm chứng được:** mỗi quy tắc quan trọng có ví dụ đầu vào, hành động và kết quả quan sát được.

> Nguyên tắc xuyên suốt: **kịch bản mô tả một tình huống**, **use case mô tả một mục tiêu**, **tiêu chí chấp nhận xác định bằng chứng mục tiêu và quy tắc đã được thực hiện đúng**. Ba dạng này liên kết nhưng không đồng nghĩa.

## 2. Phân biệt các khái niệm dễ bị nhầm lẫn

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Kịch bản nghiệp vụ (business scenario)** | Ai gặp tình huống gì, diễn biến ra sao, có điều kiện gì? | “Học viên đăng ký khóa học còn một chỗ, đồng thời một học viên khác cũng đăng ký.” |
| **Mục tiêu của actor** | Người tham gia muốn đạt kết quả có ý nghĩa nào? | “Tôi muốn có một lượt đăng ký hợp lệ.” |
| **Use case** | Hệ thống hỗ trợ actor đạt mục tiêu bằng các tương tác và quy tắc nào? | `UC-01 Đăng ký khóa học`. |
| **User story** | Giá trị mong muốn dưới góc nhìn vai trò là gì? | “Là học viên, tôi muốn đăng ký khóa học đang mở để tham gia học.” |
| **Quy tắc nghiệp vụ (business rule)** | Điều kiện và bất biến nào luôn phải được tôn trọng? | Không có quá `capacity` lượt đăng ký `ACTIVE` trên một khóa. |
| **Tiêu chí chấp nhận (acceptance criterion)** | Điều gì phải đúng để một yêu cầu được chấp nhận? | Khi chỉ còn một chỗ và có hai đăng ký đồng thời, tối đa một đăng ký thành công. |
| **Acceptance test** | Kiểm thử cụ thể nào chứng minh tiêu chí? | Gửi hai yêu cầu cạnh tranh và kiểm tra kết quả cùng dữ liệu lưu. |

**Một use case có thể có nhiều kịch bản.** “Đăng ký thành công”, “khóa học đã đầy”, “đăng ký trùng” và “hai người tranh chỗ cuối” là các kịch bản của **cùng mục tiêu đăng ký khóa học**. Chúng chưa cần trở thành bốn use case riêng.

**Một kịch bản dài có thể chứa nhiều mục tiêu.** Nếu mô tả đi từ đăng ký, xem trạng thái đến hủy lượt đăng ký, đó là ba mục tiêu độc lập và thường nên có ba use case riêng. Không nên lấy mỗi click, mỗi form hoặc mỗi lệnh SQL làm một use case.

**Use case trong phân tích nghiệp vụ** là mô hình hành vi hướng mục tiêu; **use-case interactor trong Clean Architecture** là một cách hiện thực hóa chính sách ứng dụng. Chúng thường tương ứng gần nhau nhưng không bắt buộc là quan hệ một-một giữa mỗi dòng của đặc tả và một class.

## 3. Xác lập phạm vi bằng một kịch bản thực tế

Xét một nền tảng đào tạo trực tuyến có khóa học miễn phí, số chỗ giới hạn. Product Owner cung cấp mô tả ban đầu:

> “Học viên đăng nhập, chọn khóa học đang mở và bấm đăng ký. Nếu còn chỗ thì hệ thống ghi nhận; nếu đã đăng ký thì không tạo thêm. Học viên có thể xem trạng thái và hủy trước ngày bắt đầu. Quản trị viên có thể đóng nhận đăng ký. Thỉnh thoảng hai học viên cùng đăng ký chỗ cuối nên hệ thống phải tránh vượt sức chứa.”

Mô tả trên **chưa đủ để viết code an toàn**: chưa quy định “đã đăng ký” nghĩa là gì, đăng ký trùng phản hồi ra sao, điều kiện hủy cụ thể thế nào hoặc giao dịch đồng thời được xử lý ra sao. Người phân tích cần biến những chỗ mơ hồ này thành giả định minh bạch và câu hỏi để xác nhận.

### 3.1. Chốt từ điển và quy ước của ví dụ

Để bài học có thể thực hành, **các quy tắc dưới đây là giả định của tình huống minh họa**, không phải quy định sẵn của mọi hệ thống đào tạo:

| Thuật ngữ | Định nghĩa được dùng trong ví dụ |
| --- | --- |
| **Learner** | Tài khoản học viên đã được xác thực. Định danh lấy từ phiên đăng nhập, không tin trường do client tự gửi. |
| **Course** | Khóa học có `published`, `registrationOpen`, `startsAt` và `capacity`. |
| **Enrollment** | Quan hệ học viên–khóa học, trạng thái `ACTIVE` hoặc `CANCELLED`. |
| **Chỗ còn lại** | `capacity - số enrollment ACTIVE`; enrollment `CANCELLED` không chiếm chỗ. |
| **Đang mở đăng ký** | Khóa đã xuất bản, `registrationOpen = true`, và thời điểm hiện tại **trước** `startsAt`. |
| **Đăng ký trùng** | Cặp học viên–khóa học đã có enrollment `ACTIVE`. |
| **Hủy hợp lệ** | Học viên sở hữu enrollment `ACTIVE`, thực hiện **trước** `startsAt`. |
| **Đăng ký lại** | Enrollment đã `CANCELLED` có thể chuyển thành `ACTIVE` nếu khóa còn mở và còn chỗ. |
| **Thời điểm** | So sánh các mốc thời gian ở cùng chuẩn, ví dụ UTC; quy tắc là `now < startsAt`. |

Ví dụ không đề cập học phí, voucher, hàng chờ, duyệt thủ công, gửi email hay tích hợp hệ thống thanh toán. Những chức năng đó **ngoài phạm vi** của bài. Không tự tạo use case gửi email chỉ vì đăng ký đã thành công.

### 3.2. Actor, hệ thống và tác nhân phụ

- **Học viên**: actor chính của đăng ký, xem và hủy enrollment.
- **Quản trị viên khóa học**: actor chính của thao tác đóng nhận đăng ký.
- **Dịch vụ xác thực/identity provider**: hệ thống hỗ trợ xác định danh tính và quyền; đây là chi tiết tích hợp, không tự động là use case nghiệp vụ độc lập.
- **Bộ lập lịch hoặc đồng hồ hệ thống**: hỗ trợ điều kiện `startsAt`; không phải người dùng đạt mục tiêu “kiểm tra thời gian”.

**Ranh giới hệ thống** trong ví dụ là “nền tảng quản lý đăng ký khóa học”. Người học nhấn “Đăng ký” là tương tác bên ngoài; “kiểm tra chỗ còn lại” hoặc “ghi một row” là hành vi bên trong hệ thống.

```mermaid
flowchart LR
    Learner["Học viên"]
    Admin["Quản trị viên"]
    subgraph Platform["Nền tảng quản lý đăng ký"]
      UC1["UC-01 Đăng ký khóa học"]
      UC2["UC-02 Xem trạng thái đăng ký"]
      UC3["UC-03 Hủy đăng ký"]
      UC4["UC-04 Đóng nhận đăng ký"]
    end
    Learner --> UC1
    Learner --> UC2
    Learner --> UC3
    Admin --> UC4
```

Sơ đồ chỉ thể hiện **actor và mục tiêu sử dụng hệ thống**, chưa phải đồ thị import của mã nguồn hoặc sơ đồ deployment.

## 4. Quy trình chuyển kịch bản thành use case

Có thể thực hiện qua bảy bước có sản phẩm đầu ra rõ ràng.

### Bước 1 — Ghi lại chuỗi sự kiện bằng ngôn ngữ nghiệp vụ

Trước khi nhắc tới controller hay database, hãy ghi:

1. Học viên xem một khóa học.
2. Học viên quyết định đăng ký.
3. Hệ thống đối chiếu trạng thái khóa và lượt đăng ký hiện có.
4. Nếu hợp lệ và còn chỗ, lượt đăng ký được kích hoạt.
5. Học viên xem lại kết quả.
6. Trước khi khóa bắt đầu, học viên có thể yêu cầu hủy.
7. Quản trị viên có thể ngừng nhận đăng ký mới.

Mỗi câu nên có **actor/hệ thống, hành động và kết quả**. Ghi rõ dữ kiện chưa xác minh thay vì biến chúng thành quy tắc code.

### Bước 2 — Tìm mục tiêu có giá trị độc lập

Đặt câu hỏi: “Nếu chỉ hoàn thành hành động này, actor có đạt một kết quả có ý nghĩa hay chưa?”

- Đăng ký thành công → một kết quả nghiệp vụ có ý nghĩa.
- Xem trạng thái → có thông tin phục vụ quyết định của học viên.
- Hủy đăng ký → giải phóng quyền tham gia/chỗ.
- Đóng nhận đăng ký → thay đổi chính sách tiếp nhận của khóa.
- Gọi `SELECT`, tính `capacity - activeCount`, đổi JSON thành DTO → **bước nội bộ**, không phải mục tiêu độc lập của actor.

### Bước 3 — Gom kịch bản chính và ngoại lệ vào đúng mục tiêu

Một mục tiêu có thể có nhiều nhánh: còn chỗ, đầy, đã đăng ký, khóa đóng, lỗi hạ tầng. Các nhánh đều quy về hành vi **đăng ký khóa học** nên giữ trong **UC-01**, không bẻ mỗi nhánh thành use case mới.

### Bước 4 — Xác định điều kiện trước/sau

Mỗi use case cần trả lời:

- Điều kiện nào phải có khi bắt đầu? Ví dụ học viên đã xác thực.
- **Hậu điều kiện thành công** là gì? Ví dụ chính xác một enrollment `ACTIVE` cho cặp học viên–khóa học.
- Khi bị từ chối hoặc có lỗi, điều gì **không được thay đổi**? Ví dụ không tăng số enrollment hoạt động và không chiếm chỗ.

### Bước 5 — Tách quy tắc nghiệp vụ khỏi giao diện

Phát biểu “không được vượt sức chứa” là quy tắc nghiệp vụ; “trả HTTP 409” là một quyết định về giao diện API có thể được kiểm tra riêng. Ghi quy tắc theo ngôn ngữ domain trước; sau đó mới ánh xạ lỗi sang HTTP, GraphQL hay CLI.

### Bước 6 — Đặt mã định danh và khả năng truy vết

Gán ID nhất quán: `UC-01`, `BR-01`, `AC-01.1`... Mỗi tiêu chí chấp nhận liên kết đến use case và quy tắc nó bảo vệ. Mã ID không tạo ra chính sách; nó giúp quản lý thay đổi và tránh bỏ sót kiểm thử.

### Bước 7 — Xác nhận với bên quyết định nghiệp vụ

Cần hỏi Product Owner hoặc stakeholder về các điểm có thể thay đổi kết quả, chẳng hạn:

- Học viên đã `ACTIVE` có được xem “đã đăng ký” ngay cả khi khóa vừa bị đóng không?
- Sau khi hủy, đăng ký lại có được phép không?
- Hủy sau thời điểm bắt đầu có ngoại lệ nào?
- Một enrollment được lưu thành công nhưng response bị mất thì retry được xử lý thế nào?
- Số chỗ có tính cả enrollment bị hủy không?
- Khi tranh chỗ cuối, tiêu chí công bằng nào được ưu tiên (thứ tự commit hay hàng chờ)?

Trong bài, các câu trả lời được **giả định rõ tại mục 3.1** để có thể tiếp tục đặc tả. Khi làm dự án thật, chúng phải được stakeholder xác nhận và lưu cùng quyết định.

## 5. Danh sách use case được rút ra

| ID | Use case hướng mục tiêu | Actor chính | Tiền điều kiện | Hậu điều kiện thành công | Mức ưu tiên minh họa |
| --- | --- | --- | --- | --- | --- |
| **UC-01** | Đăng ký khóa học | Học viên | Đã xác thực; khóa học tồn tại | Đăng ký `ACTIVE` hợp lệ, không vượt sức chứa | Cao |
| **UC-02** | Xem trạng thái đăng ký của mình | Học viên | Đã xác thực | Trả trạng thái của chính học viên; không sửa dữ liệu | Trung bình |
| **UC-03** | Hủy đăng ký | Học viên | Đã xác thực; có lượt đăng ký của mình | Enrollment chuyển `ACTIVE → CANCELLED` khi còn được phép; chỗ được trả lại | Cao |
| **UC-04** | Đóng nhận đăng ký của khóa học | Quản trị viên | Có quyền quản trị khóa | `registrationOpen = false`; lượt đăng ký hiện hữu giữ nguyên | Trung bình |

Mức ưu tiên trong bảng dùng để minh họa cách lập backlog; **không phải cam kết dự án đã được phê duyệt**. Muốn sắp xếp release thật cần tính giá trị, rủi ro, phụ thuộc, nguồn lực và kế hoạch sản phẩm.

### 5.1. Vì sao không lập riêng use case cho mọi bước kỹ thuật?

| Hành động trong kịch bản | Phân loại đúng | Nơi có thể xử lý trong Clean Architecture |
| --- | --- | --- |
| Kiểm tra quyền đăng nhập | Điều kiện đầu vào/bảo mật; một phần ranh giới API và chính sách phân quyền | Authentication adapter + application authorization |
| Kiểm tra khóa có mở | Bước và quy tắc của UC-01 | Use case/domain policy; adapter lấy dữ liệu |
| Tính số chỗ còn lại | Quy tắc/điều kiện của UC-01 | Chính sách nghiệp vụ với dữ liệu nhất quán |
| Ghi enrollment xuống PostgreSQL | Chi tiết hiện thực hóa hậu điều kiện | Output port + persistence adapter |
| Trả JSON trạng thái | Định dạng kết quả ở giao diện | Presenter/controller |
| Ghi audit nếu được yêu cầu | Yêu cầu hỗ trợ/cross-cutting hoặc nghiệp vụ riêng khi có mục tiêu | Port/adapter phù hợp với yêu cầu đã xác nhận |

**Hạt độ của use case** nên đủ lớn để phản ánh một mục tiêu có giá trị, đủ nhỏ để nêu rõ trigger, điều kiện và hậu điều kiện, thay vì rập khuôn “mỗi endpoint một use case” hoặc “mỗi bảng một use case”.

## 6. Đặc tả chi tiết UC-01: Đăng ký khóa học

| Thuộc tính | Nội dung |
| --- | --- |
| ID / tên | `UC-01 — Đăng ký khóa học` |
| Actor chính | Học viên |
| Trigger | Học viên gửi yêu cầu đăng ký một khóa học |
| Dữ liệu đầu vào | Định danh học viên từ context xác thực; mã khóa học đã được validate |
| Tiền điều kiện | Học viên đã xác thực; hệ thống có thể xác định khóa học được yêu cầu |
| Luồng chính | Kiểm tra enrollment hiện có, xác định điều kiện nhận đăng ký, phân bổ chỗ và kích hoạt enrollment nguyên tử, trả kết quả |
| Hậu điều kiện thành công | Có đúng một enrollment `ACTIVE` cho cặp học viên–khóa học; `activeCount ≤ capacity` |
| Hậu điều kiện khi bị từ chối | Không thêm/kích hoạt enrollment mới; không chiếm thêm chỗ |
| Ràng buộc tính nhất quán | Quyết định đủ chỗ và ghi enrollment phải được bảo đảm nguyên tử trước cạnh tranh đồng thời |

### 6.1. Luồng chính thành công

1. **Học viên** yêu cầu đăng ký khóa học `clean-101`.
2. **Hệ thống** xác định học viên `learner-42` từ context đã xác thực và kiểm tra mã khóa học hợp lệ.
3. **Hệ thống** kiểm tra học viên chưa có enrollment `ACTIVE` cho khóa này.
4. **Hệ thống** kiểm tra khóa đã xuất bản, nhận đăng ký, chưa đến thời điểm bắt đầu và còn ít nhất một chỗ.
5. **Hệ thống** tạo hoặc kích hoạt enrollment trong một thao tác bảo đảm bất biến sức chứa.
6. **Hệ thống** ghi nhận trạng thái `ACTIVE` và trả kết quả “đăng ký thành công”.
7. **Học viên** thấy trạng thái đăng ký.

**Không được** tách bước 4 và bước 5 thành một thao tác kiểm tra không khóa rồi một thao tác ghi thiếu bảo vệ. Hai học viên có thể cùng thấy một chỗ và cùng vượt giới hạn. Đặc tả nghiệp vụ nêu **bất biến**, còn lựa chọn transaction/locking/unique constraint thuộc thiết kế triển khai và phải được kiểm chứng bằng integration test.

### 6.2. Luồng thay thế và ngoại lệ

| Mã nhánh | Tình huống | Kết quả được kỳ vọng |
| --- | --- | --- |
| **A1** | Học viên đã có enrollment `ACTIVE` | Trả `already_registered`; không thêm row, không chiếm chỗ. |
| **A2** | Khóa không tồn tại hoặc chưa xuất bản | Từ chối với lý do khóa không khả dụng; không thay đổi enrollment. |
| **A3** | Khóa đã đóng nhận đăng ký hoặc đã đến `startsAt` | Từ chối đăng ký mới; không thay đổi enrollment. |
| **A4** | Khóa còn mở nhưng đủ số enrollment `ACTIVE` | Trả `course_full`; không tạo enrollment. |
| **A5** | Enrollment trước đó `CANCELLED`, khóa còn mở và còn chỗ | Kích hoạt lại enrollment; tổng lượt `ACTIVE` tăng đúng một. |
| **E1** | Chưa đăng nhập/không có danh tính hợp lệ | Từ chối trước khi ghi; không tin ID từ request tùy ý. |
| **E2** | Lỗi database/timeout khi ghi | Không báo thành công; không để lại thao tác ghi nửa chừng. |
| **E3** | Nhiều học viên tranh chỗ cuối | Tối đa số chỗ còn lại được kích hoạt; các yêu cầu khác nhận kết quả hết chỗ hoặc được retry theo chính sách rõ. |

**Thứ tự ưu tiên khi điều kiện trùng nhau:** Với học viên **đã ACTIVE**, trong ví dụ trả `already_registered` kể cả khi quản trị viên vừa đóng nhận đăng ký; nếu chưa ACTIVE mới xét điều kiện khóa mở/đủ chỗ. Quy ước này phải được ghi rõ vì nó ảnh hưởng đến hành vi idempotent khi client gửi lại yêu cầu.

Ở ví dụ này, nếu `now = startsAt` thì **không được đăng ký hoặc hủy nữa**; đó là quy tắc biên cần có test. Trạng thái đã `CANCELLED` không đồng nghĩa chắc chắn được đăng ký lại: mọi điều kiện mở và sức chứa vẫn phải thỏa tại lần đăng ký lại.

### 6.3. Biểu diễn luồng quyết định

```mermaid
flowchart TD
    Start["Nhận yêu cầu từ học viên đã xác thực"]
    Exists{"Đã có enrollment ACTIVE?"}
    Already["Trả already_registered"]
    Available{"Khóa đã xuất bản, đang mở, chưa bắt đầu?"}
    Reject["Trả course_unavailable"]
    Atomic{"Phân bổ chỗ + ghi nguyên tử"}
    Success["Kích hoạt ACTIVE, trả created"]
    Full["Trả course_full"]
    Failure["Lỗi hạ tầng, không báo thành công"]

    Start --> Exists
    Exists -->|"Có"| Already
    Exists -->|"Không"| Available
    Available -->|"Không"| Reject
    Available -->|"Có"| Atomic
    Atomic -->|"Thành công"| Success
    Atomic -->|"Hết chỗ khi cạnh tranh"| Full
    Atomic -->|"Thao tác ghi lỗi"| Failure
```

Sơ đồ thể hiện **quyết định nghiệp vụ**, không mô tả một câu lệnh SQL hay API cụ thể. Kiểm tra ngoài transaction chỉ có ý nghĩa sơ bộ; ở điểm `Atomic`, các điều kiện có thể đổi do yêu cầu đồng thời nên phải được kiểm tra/bảo đảm lại trong cơ chế lưu đáng tin cậy.

## 7. Chuẩn hóa business rules để tránh mâu thuẫn

Một danh sách business rules dùng chung cho các use case:

| Mã | Quy tắc | Use case chịu tác động |
| --- | --- | --- |
| **BR-01** | Chỉ học viên đã xác thực mới được đăng ký, xem hoặc hủy enrollment của chính mình. | UC-01, UC-02, UC-03 |
| **BR-02** | Chỉ khóa đã xuất bản, `registrationOpen=true` và `now < startsAt` mới nhận lượt đăng ký mới. | UC-01 |
| **BR-03** | Mọi thời điểm: `activeEnrollmentCount(course) ≤ capacity(course)`. | UC-01, UC-03 |
| **BR-04** | Mỗi cặp học viên–khóa học có tối đa một enrollment `ACTIVE`; gọi đăng ký lại khi đang ACTIVE không chiếm thêm chỗ. | UC-01 |
| **BR-05** | Enrollment `CANCELLED` có thể chuyển lại thành `ACTIVE` khi thỏa BR-02 và BR-03. | UC-01 |
| **BR-06** | Học viên chỉ được hủy enrollment `ACTIVE` của mình khi `now < startsAt`; hủy thành công trả lại đúng một chỗ. | UC-03 |
| **BR-07** | Chỉ quản trị viên có quyền đối với khóa được đặt `registrationOpen=false`. | UC-04 |
| **BR-08** | Đóng nhận đăng ký không tự động xóa/hủy enrollment đã ACTIVE. | UC-04 |
| **BR-09** | Trạng thái enrollment của học viên khác không được tiết lộ qua UC-02. | UC-02 |
| **BR-10** | Khi ghi/chuyển trạng thái thất bại, hệ thống không công bố thành công; điều kiện nguyên tử và bất biến sức chứa phải được giữ. | UC-01, UC-03, UC-04 |

Bất biến BR-03 là **chính sách nghiệp vụ** dù cơ chế thực thi thực tế dùng lock, transaction hoặc so sánh phiên bản. Một truy vấn `COUNT(*)` không khóa rồi `INSERT` không bảo đảm quy tắc dưới tải đồng thời. Cần thống nhất với người phụ trách nghiệp vụ trước khi chọn mức nhất quán và cách xử lý cạnh tranh.

Đây là cơ hội phát hiện **xung đột yêu cầu**: nếu stakeholder muốn “hủy lúc nào cũng được” nhưng đồng thời “không hủy sau giờ bắt đầu”, cần đưa ra quyết định dứt khoát. Không nên để hai cách hiểu song song trong acceptance criteria.

## 8. Chuyển quy tắc thành tiêu chí chấp nhận có thể kiểm chứng

### 8.1. Cấu trúc Given–When–Then

Cách mô tả phổ biến:

```gherkin
Given <bối cảnh và trạng thái ban đầu>
When <actor thực hiện một hành động>
Then <kết quả có thể quan sát hoặc kiểm tra>
And <bất biến hoặc hậu điều kiện liên quan>
```

- **Given** chuẩn bị dữ liệu và điều kiện; tránh phụ thuộc chi tiết thao tác trên UI nếu mục tiêu kiểm chứng là nghiệp vụ.
- **When** là một hành động có ý nghĩa (actor gửi đăng ký, hủy, đóng nhận).
- **Then** nêu kết quả quan sát được và trạng thái hệ thống: kết quả, số enrollment ACTIVE, khả năng truy cập.
- **And** dùng khi có thêm kết quả cần thiết; không bắt buộc mỗi kịch bản phải có bốn dòng.

Tiêu chí nên **độc lập công nghệ** ở mức nghiệp vụ. Ví dụ “hệ thống không vượt 30 chỗ” là tiêu chí; “lệnh SQL phải dùng `SELECT ... FOR UPDATE`” là lựa chọn kỹ thuật cần test kỹ thuật riêng, không phải yêu cầu nghiệp vụ trừ khi có ràng buộc công nghệ đã được chấp thuận.

### 8.2. UC-01 — Tiêu chí chấp nhận cho đăng ký khóa học

**AC-01.1 — Đăng ký thành công khi còn chỗ** (BR-02, BR-03, BR-04)

```gherkin
Scenario: Học viên đăng ký khóa học còn chỗ
  Given học viên "learner-42" đã đăng nhập
  And khóa "clean-101" đã xuất bản, đang mở đăng ký và chưa bắt đầu
  And khóa có sức chứa 3, hiện có 2 enrollment ACTIVE
  And "learner-42" chưa có enrollment ACTIVE ở khóa này
  When học viên yêu cầu đăng ký "clean-101"
  Then kết quả là "created"
  And enrollment của học viên ở khóa này có trạng thái ACTIVE
  And khóa có đúng 3 enrollment ACTIVE
```

**AC-01.2 — Đăng ký trùng không chiếm thêm chỗ** (BR-04)

```gherkin
Scenario: Gửi lại yêu cầu khi đã đăng ký
  Given "learner-42" đã có enrollment ACTIVE ở "clean-101"
  And khóa hiện có 3 enrollment ACTIVE
  When "learner-42" yêu cầu đăng ký "clean-101" lần nữa
  Then kết quả là "already_registered"
  And vẫn chỉ có một enrollment ACTIVE của học viên ở khóa
  And tổng enrollment ACTIVE vẫn là 3
```

**AC-01.3 — Khóa đã đóng hoặc đã đến giờ bắt đầu** (BR-02)

```gherkin
Scenario Outline: Không tạo enrollment khi không còn nhận đăng ký
  Given học viên chưa đăng ký khóa
  And khóa đã xuất bản với trạng thái <registrationOpen>
  And thời điểm hiện tại <timeRelation> thời điểm bắt đầu
  When học viên yêu cầu đăng ký khóa
  Then kết quả là "course_unavailable"
  And không phát sinh enrollment ACTIVE mới

  Examples:
    | registrationOpen | timeRelation       |
    | false            | trước              |
    | true             | đúng bằng          |
    | true             | sau                |
```

Trường hợp khóa chưa xuất bản cũng phải có một scenario từ chối riêng hoặc thêm hàng trong bảng dữ liệu; không nên quên điều kiện `published` chỉ vì ví dụ trên tập trung `registrationOpen` và thời điểm.

**AC-01.4 — Khóa đủ chỗ** (BR-03)

```gherkin
Scenario: Khóa học đã đạt sức chứa
  Given khóa đang nhận đăng ký với capacity = 2
  And hiện đã có 2 enrollment ACTIVE
  And học viên yêu cầu chưa có enrollment ACTIVE
  When học viên yêu cầu đăng ký khóa
  Then kết quả là "course_full"
  And tổng enrollment ACTIVE vẫn là 2
```

**AC-01.5 — Tranh chỗ cuối không làm vượt giới hạn** (BR-03, BR-10)

```gherkin
Scenario: Hai học viên đồng thời tranh một chỗ cuối
  Given khóa đang nhận đăng ký với capacity = 2
  And đã có 1 enrollment ACTIVE
  And hai học viên khác nhau chưa đăng ký
  When cả hai yêu cầu đăng ký đồng thời
  Then chính xác một yêu cầu tạo thêm enrollment ACTIVE
  And yêu cầu còn lại nhận kết quả hết chỗ
  And tổng enrollment ACTIVE cuối cùng là 2
```

Kết quả mô tả một cặp yêu cầu hợp lệ với storage hoạt động bình thường. Nếu có timeout mạng hoặc lỗi hệ thống, phải kiểm tra riêng nhánh lỗi; không nên gộp lỗi hạ tầng vào kết quả “hết chỗ”.

**AC-01.6 — Đăng ký lại sau khi hủy** (BR-02, BR-03, BR-05)

```gherkin
Scenario: Đăng ký lại sau khi hủy trước đây
  Given enrollment của học viên ở khóa đang là CANCELLED
  And khóa đã xuất bản, đang mở, chưa bắt đầu và còn một chỗ
  When học viên yêu cầu đăng ký lại
  Then kết quả là "created"
  And enrollment của học viên chuyển thành ACTIVE
  And số enrollment ACTIVE tăng đúng một
```

**AC-01.7 — Học viên chưa xác thực** (BR-01)

```gherkin
Scenario: Từ chối yêu cầu không có người dùng xác thực
  Given yêu cầu không gắn với học viên đã xác thực
  When bên gọi yêu cầu đăng ký khóa
  Then hệ thống từ chối
  And không tạo hoặc kích hoạt enrollment
```

Ở mức API HTTP, adapter có thể ánh xạ thành `401 Unauthorized`; đó là **contract giao diện** để kiểm tra thêm. Bài toán nghiệp vụ chỉ cần bảo đảm request không hợp lệ không tạo quyền tham gia.

**AC-01.8 — Ghi thất bại không tạo trạng thái nửa chừng** (BR-10)

```gherkin
Scenario: Lỗi khi commit thao tác giữ chỗ và ghi enrollment
  Given học viên và khóa đáp ứng mọi điều kiện đăng ký
  And storage sẽ báo lỗi trong lúc commit
  When học viên yêu cầu đăng ký
  Then hệ thống không công bố kết quả "created"
  And không tồn tại trạng thái giữ chỗ đã commit
      nhưng enrollment chưa được lưu tương ứng
```

Đây là tiêu chí nhất quán cần kiểm tra bằng integration/failure test. Với hệ phân tán có thao tác bất đồng bộ, hậu điều kiện có thể là trạng thái pending và quy trình bù trừ được thiết kế rõ; **không được tự giả định** transaction của một database có thể rollback tác động ở hệ thống ngoài.

### 8.3. Tiêu chí chấp nhận cho UC-02, UC-03 và UC-04

**UC-02 — Xem trạng thái đăng ký**

- **AC-02.1:** Khi học viên đã đăng nhập yêu cầu xem đăng ký của mình, hệ thống chỉ trả enrollment thuộc danh tính đó cùng trạng thái `ACTIVE/CANCELLED`; không thay đổi dữ liệu.
- **AC-02.2:** Khi người dùng cố truy cập enrollment của người khác bằng cách sửa ID trong URL/payload, hệ thống không tiết lộ dữ liệu và từ chối theo chính sách phân quyền.
- **AC-02.3:** Khi học viên chưa từng đăng ký khóa, kết quả thể hiện “chưa có đăng ký”, không giả định enrollment mặc định `ACTIVE`.

**UC-03 — Hủy đăng ký**

```gherkin
Scenario: Học viên hủy enrollment trước thời điểm bắt đầu
  Given "learner-42" có enrollment ACTIVE ở "clean-101"
  And thời điểm hiện tại trước startsAt của khóa
  And khóa hiện có 2 enrollment ACTIVE
  When học viên hủy enrollment của mình
  Then enrollment chuyển sang CANCELLED
  And khóa còn đúng 1 enrollment ACTIVE
  And hệ thống xác nhận hủy thành công
```

- **AC-03.2:** Nếu thời điểm hiện tại đúng bằng hoặc sau `startsAt`, hủy không được thực hiện và enrollment giữ `ACTIVE`.
- **AC-03.3:** Nếu enrollment đã `CANCELLED`, yêu cầu hủy lặp trả trạng thái “đã hủy” và không giải phóng chỗ thêm lần thứ hai.
- **AC-03.4:** Học viên khác không được hủy enrollment của người dùng hiện tại.
- **AC-03.5:** Nếu database lỗi khi chuyển trạng thái và cập nhật số chỗ, hệ thống không trả thành công một phần.

**UC-04 — Đóng nhận đăng ký**

```gherkin
Scenario: Quản trị viên đóng nhận đăng ký
  Given quản trị viên có quyền quản lý khóa "clean-101"
  And khóa đang mở nhận đăng ký
  And đã có 2 enrollment ACTIVE
  When quản trị viên đóng nhận đăng ký
  Then registrationOpen của khóa trở thành false
  And 2 enrollment ACTIVE hiện tại được giữ nguyên
  And mọi lượt đăng ký mới sau khi thay đổi có hiệu lực đều bị từ chối
```

- **AC-04.2:** Người không có quyền quản trị khóa bị từ chối và trạng thái khóa không thay đổi.
- **AC-04.3:** Gửi lại lệnh đóng khi khóa đã đóng không tạo thêm thay đổi có hại; hệ thống trả trạng thái hiện hành.
- **AC-04.4:** Nếu thao tác đóng và đăng ký mới diễn ra đồng thời, kết quả phải tuân theo một thứ tự giao dịch nhất quán: đăng ký hoàn tất **trước** lúc đóng có hiệu lực có thể hợp lệ; đăng ký được quyết định **sau** khi đóng có hiệu lực phải bị từ chối.

Đây là các tiêu chí mô tả hành vi; cần làm rõ “có hiệu lực” ở mức commit của hệ thống lưu đáng tin cậy. Không nên hứa mọi request được gửi trước thao tác đóng đều chắc chắn được chấp nhận.

## 9. Ma trận truy vết: từ kịch bản đến kiểm thử

Một yêu cầu tốt cho phép truy ngược từ test tới quyết định nghiệp vụ ban đầu.

| Nhu cầu/kịch bản ban đầu | Quy tắc | Use case | Tiêu chí chấp nhận | Bằng chứng kiểm thử dự kiến |
| --- | --- | --- | --- | --- |
| Học viên đăng ký khóa mở còn chỗ | BR-01, BR-02, BR-03 | UC-01 | AC-01.1 | Use-case test + adapter integration |
| Học viên bấm đăng ký nhiều lần | BR-04 | UC-01 | AC-01.2 | Test lặp request, assert một ACTIVE |
| Quản trị viên đóng đăng ký | BR-02, BR-07, BR-08 | UC-04 và UC-01 | AC-04.1, AC-04.2, AC-01.3 | Test quyền + test đăng ký sau đóng |
| Hai học viên tranh chỗ cuối | BR-03, BR-10 | UC-01 | AC-01.5 | Concurrency integration test với DB thật |
| Học viên xem trạng thái của mình | BR-01, BR-09 | UC-02 | AC-02.1, AC-02.2 | API authorization test |
| Học viên hủy trước giờ học | BR-06 | UC-03 | AC-03.1, AC-03.2 | Unit policy + integration state transition |
| Hủy rồi đăng ký lại | BR-05, BR-06 | UC-03, UC-01 | AC-01.6, AC-03.1 | End-to-end luồng hai use case |
| Ghi đăng ký thất bại | BR-10 | UC-01 | AC-01.8 | Fault injection / transaction rollback test |

```mermaid
flowchart LR
    Scenario["Kịch bản nghiệp vụ"]
    Goal["Mục tiêu actor"]
    UC["Use case UC-xx"]
    Rule["Business rule BR-xx"]
    AC["Acceptance criterion AC-xx"]
    Test["Acceptance / integration test"]

    Scenario --> Goal
    Goal --> UC
    Scenario --> Rule
    UC --> AC
    Rule --> AC
    AC --> Test
```

Đồ thị này mô tả **truy vết yêu cầu**, không phải Dependency Rule của source code. Một rule có thể tham gia nhiều use case, và một acceptance criterion có thể kiểm tra nhiều rule. Ma trận không cần “mỗi ô chỉ một ID”; cần đủ chi tiết để biết thay đổi quy tắc sẽ ảnh hưởng bài test nào.

### Dùng ma trận khi thay đổi yêu cầu

Giả sử Product Owner sửa quy tắc: “Học viên được phép hủy tới 24 giờ trước giờ bắt đầu” thay vì hủy bất kỳ lúc nào trước giờ bắt đầu.

1. Cập nhật **BR-06** thành điều kiện `now ≤ startsAt - 24 giờ` (phải xác nhận cách tính tại đúng mốc).
2. Cập nhật UC-03, AC-03.1/03.2 và các test biên.
3. Xem xét UX hiển thị thời hạn hủy.
4. Kiểm tra UC-01 có phụ thuộc thời điểm này hay không (trong ví dụ **không trực tiếp**).
5. Thay đổi domain/application policy và adapter hiển thị tương ứng, tránh sửa SQL trước khi định nghĩa rõ rule.

Đây là lợi ích của phân tích nghiệp vụ đối với Clean Architecture: **phần mềm thay đổi theo chính sách được phát biểu rõ**, không theo các điều kiện rải rác trong controller hoặc persistence mapper.

## 10. Chuyển từ đặc tả use case sang Clean Architecture

Danh sách UC và các rule là đầu vào để quyết định **chính sách nằm ở đâu**, **port nào cần thiết** và **adapter nào hiện thực công nghệ**.

### 10.1. Phân biệt trách nhiệm từ yêu cầu

| Đầu ra phân tích | Nơi thiết kế thường phù hợp | Ví dụ |
| --- | --- | --- |
| Bất biến đơn giản của enrollment | **Entity / domain** | Trạng thái hợp lệ, thuộc tính learner/course không rỗng |
| Quy tắc sức chứa và điều kiện đăng ký | **Domain policy + use case** | `activeCount ≤ capacity`, khóa phải mở |
| Trình tự thực hiện một mục tiêu | **Application use case** | Kiểm tra quyền và chính sách, ghi kết quả, trả result |
| Nhu cầu tra cứu/lưu nhất quán | **Output boundary/port** | `RegistrationGateway` với hợp đồng thao tác nguyên tử |
| Chuyển JSON và lấy principal | **Inbound adapter/controller** | `course_id → courseId`; lấy `learnerId` tin cậy |
| Chuyển dữ liệu và thao tác database | **Outbound persistence adapter** | Transaction, row mapping, ràng buộc unique |
| Hiển thị kết quả | **Presenter** | `created` → HTTP 201; `course_full` → lỗi API phù hợp |
| Ghép implementation | **Composition root** | Bind `RegistrationGateway` với PostgreSQL implementation |

**Dependency Rule:** application có thể import domain và port do phía trong sở hữu; SQL adapter import port để thực hiện; composition root biết adapter cụ thể. Luồng gọi từ use case đến port ở runtime không có nghĩa use case cần import PostgreSQL driver.

### 10.2. Thiết kế hợp đồng từ outcome nghiệp vụ

Từ AC-01.* ta có thể định nghĩa một hợp đồng application trung lập:

```ts
// application/EnrollInCourse.ts — minh họa hợp đồng
export type EnrollInCourseCommand = Readonly<{
  learnerId: string;      // lấy từ context đã xác thực
  courseId: string;
}>;

export type EnrollInCourseResult =
  | { kind: "created"; enrollmentId: string; status: "ACTIVE" }
  | { kind: "already_registered"; enrollmentId: string; status: "ACTIVE" }
  | { kind: "course_unavailable" }
  | { kind: "course_full" };

export interface EnrollInCourseInputBoundary {
  execute(command: EnrollInCourseCommand): Promise<EnrollInCourseResult>;
}
```

Những kết quả này có ý nghĩa trong ngôn ngữ nghiệp vụ, **không chứa HTTP response, ORM row hoặc mã lỗi PostgreSQL**. Lỗi infrastructure có thể ném lỗi ứng dụng đã chuẩn hóa hoặc dùng error result riêng; tuyệt đối không bị biến thành `course_full` hay `created`.

Một output port có thể phát biểu nhu cầu nhất quán mà use case cần:

```ts
// application/ports.ts — hợp đồng khái niệm
export interface RegistrationGateway {
  // Bảo đảm các điều kiện đăng ký, số chỗ và thay đổi enrollment
  // được đánh giá/ghi nguyên tử theo chính sách nghiệp vụ đã thống nhất.
  attemptEnrollment(
    learnerId: string,
    courseId: string
  ): Promise<EnrollInCourseResult>;
}
```

Đây là **một phương án thiết kế**. Nếu đặt toàn bộ kiểm tra mở khóa, trùng và sức chứa bên trong adapter SQL một cách tùy tiện, nguy cơ là **chính sách nghiệp vụ bị chuyển xuống hạ tầng**. Hợp đồng port phải mang ngữ nghĩa do domain/application định nghĩa; có thể tách policy domain thuần để kiểm thử độc lập và yêu cầu adapter áp dụng nó trên snapshot nhất quán trong transaction.

Một phương án khác là cung cấp **unit-of-work/transaction boundary** ở application để use case áp dụng domain policy trong ngữ cảnh được khóa/đồng bộ, còn adapter chỉ hiện thực thao tác hạ tầng. Lựa chọn cuối cùng phụ thuộc storage, mức đồng thời và chi phí phức tạp, nhưng phải giữ cùng **bất biến BR-03** và cùng **AC-01.5**.

### 10.3. Sơ đồ đi qua các boundary

```mermaid
sequenceDiagram
    autonumber
    actor Student as Học viên
    participant API as HTTP Controller
    participant UC as EnrollInCourse Use Case
    participant Policy as Domain Policy
    participant Port as RegistrationGateway Port
    participant Adapter as SQL Adapter

    Student->>API: Gửi yêu cầu đăng ký
    API->>UC: execute(command trung lập)
    UC->>Policy: Áp quy tắc khi có dữ liệu nhất quán
    UC->>Port: Yêu cầu đăng ký nguyên tử
    Port->>Adapter: Gọi implementation đã inject
    Adapter-->>UC: Kết quả domain/application
    UC-->>API: EnrollInCourseResult
    API-->>Student: Phản hồi tương ứng
```

Sơ đồ này là hình **minh họa vai trò và luồng runtime**, trong đó port biểu diễn abstraction; ở runtime lời gọi được dispatch trực tiếp đến đối tượng adapter. Domain policy có thể thực thi bên trong phạm vi transaction được adapter cung cấp; vị trí gọi policy trong mã thực tế phải bảo đảm không kiểm tra dữ liệu cũ rồi ghi mất kiểm soát. Không suy luận từ sơ đồ rằng application thực hiện một bước kiểm tra trước DB rồi tự động an toàn với concurrency.

### 10.4. Gắn kiểm thử theo tầng và tiêu chí

| Bằng chứng | Mục tiêu kiểm chứng | Acceptance criteria liên quan |
| --- | --- | --- |
| Domain policy unit tests | Quy tắc mở khóa, thời điểm bắt đầu, số chỗ, trạng thái | AC-01.1, AC-01.3, AC-01.4, AC-03.2 |
| Use case unit tests với fake port | Thứ tự điều phối, mapping outcome, không báo thành công giả | AC-01.1, AC-01.2, AC-01.7, AC-01.8 |
| Persistence integration tests | Atomicity, unique constraint, tranh chỗ cuối, rollback | AC-01.2, AC-01.5, AC-01.8, AC-03.5 |
| API/inbound adapter tests | Danh tính, phân quyền, schema request/response | AC-01.7, AC-02.2, AC-04.2 |
| End-to-end nghiệp vụ | Tạo → xem → hủy → đăng ký lại; đóng → đăng ký bị từ chối | AC-01.6, AC-02.1, AC-03.1, AC-04.1 |
| Architecture/dependency checks | Core không import HTTP/SQL/ORM; adapter hiện thực port | Không phải AC nghiệp vụ riêng; là quality gate kiến trúc |

**Không đánh đồng “test pass với fake” với “đã giữ bất biến concurrency”.** Fake kiểm tra luồng chính sách, nhưng chỉ test tích hợp trên storage và giao dịch đáng tin cậy mới kiểm chứng được chỗ cuối không bị cấp đôi.

## 11. Làm acceptance criteria đủ tốt trước khi phát triển

Một tiêu chí chấp nhận tốt thường có:

- **Actor và điều kiện rõ:** học viên đã xác thực, khóa mở, số chỗ cụ thể.
- **Hành động duy nhất, có thể lặp:** đăng ký, xem trạng thái, hủy hoặc đóng nhận.
- **Kết quả kiểm chứng được:** outcome cụ thể, trạng thái hoặc số bản ghi đúng.
- **Luồng âm và điều kiện biên:** khóa đầy, bị đóng, đúng mốc `startsAt`, đăng ký trùng, lỗi commit.
- **Không phụ thuộc quyết định kỹ thuật không cần thiết:** không ép dùng framework, driver hoặc cú pháp SQL cụ thể.
- **Có thể truy vết đến rule/use case:** biết đang bảo vệ yêu cầu nào.
- **Không mâu thuẫn:** BR-02, BR-03, BR-06 được giải thích nhất quán.
- **Có người xác nhận:** stakeholder làm rõ các giả định quan trọng về nghiệp vụ.

### 11.1. Phân biệt acceptance criteria và yêu cầu phi chức năng

Yêu cầu như “màn hình phản hồi nhanh” **không đủ đo lường**. Nếu hiệu năng là điều kiện chấp nhận, cần xác nhận workload và ngưỡng thực tế; ví dụ minh họa:

> “Với 100 yêu cầu đăng ký/giây trong môi trường test có cấu hình đã thống nhất, 95% yêu cầu hoàn tất trong không quá 500 ms, không vượt capacity và không gây tỷ lệ lỗi hạ tầng vượt ngưỡng đã thống nhất.”

**Con số 100 và 500 ms chỉ là giả định để minh họa cách viết có thể đo**, không phải SLA của nền tảng. Cần stakeholder và nhóm kỹ thuật xác nhận trước khi trở thành tiêu chí phát hành.

Các yêu cầu về bảo mật, audit, độ sẵn sàng, khả năng quan sát, retry và chống duplicate cũng cần tiêu chí chất lượng cụ thể khi thuộc phạm vi. Chúng có thể ảnh hưởng cách thiết kế adapter/deployment nhưng không thay thế mô tả mục tiêu nghiệp vụ.

### 11.2. Thế nào là một tiêu chí kém?

| Câu viết chưa tốt | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| “Hệ thống xử lý đúng đăng ký.” | Không có điều kiện và kết quả | Nêu trạng thái khóa, chỗ còn, enrollment outcome và bất biến |
| “Controller gọi repository ba lần.” | Khóa chặt implementation, bỏ qua kết quả | Nêu hậu điều kiện được lưu nhất quán và test adapter riêng |
| “Học viên không thể đăng ký trùng.” | Mơ hồ về phản hồi và tác động số chỗ | Nêu kết quả `already_registered`, chỉ một ACTIVE, không giảm chỗ |
| “Đăng ký đầy phải lỗi.” | Không xác định lỗi, thay đổi dữ liệu và concurrency | Nêu `course_full`, không sinh ACTIVE, luôn `activeCount ≤ capacity` |
| “Hủy trước ngày bắt đầu.” | Chưa xác định đúng thời điểm biên | `now < startsAt`, tại `now = startsAt` phải từ chối |
| “Hệ thống phải hoạt động nhanh.” | Không có workload/ngưỡng | Xác nhận mục tiêu p95, tải và môi trường đo |

## 12. Điều phối refinement và bàn giao cho thiết kế

Khi phân tích yêu cầu cùng Product Owner, QA và kỹ sư, có thể dùng mẫu sau cho từng use case:

```text
USE CASE: UC-xx — <động từ + mục tiêu>
ACTOR: <ai chủ động>
TRIGGER: <sự kiện bắt đầu>
PRECONDITIONS: <điều kiện đã có>
MAIN SUCCESS FLOW: <các tương tác và quyết định chính>
ALTERNATE FLOWS: <đăng ký trùng, khóa đóng, hết chỗ...>
FAILURE FLOWS: <không xác thực, lỗi hạ tầng...>
POSTCONDITIONS: <trạng thái thành công / từ chối>
BUSINESS RULES: BR-xx, BR-yy
ACCEPTANCE CRITERIA: AC-xx.1, AC-xx.2...
OPEN QUESTIONS: <các điểm cần stakeholder xác nhận>
OUT OF SCOPE: <các khả năng chưa được yêu cầu>
```

### Gợi ý trình tự phiên refinement

1. **Đọc nguyên văn kịch bản** để người liên quan nhận ra vấn đề và mục tiêu.
2. **Thống nhất actor và biên hệ thống**; tránh lẫn hành động người dùng với hành vi DB.
3. **Phân thành use case** theo mục tiêu và nêu hậu điều kiện.
4. **Đi qua từng nhánh lỗi** từ góc nhìn người dùng và hệ thống: điều gì được bảo đảm, điều gì thay đổi?
5. **Viết Given–When–Then** bằng dữ liệu cụ thể, chú ý trường hợp trùng, đồng thời, ranh giới thời gian và quyền.
6. **Xác nhận business rules**, gắn ID và lập ma trận truy vết.
7. **Bàn giao cho kiến trúc/QA** để thiết kế domain/use case/ports và bộ test với cùng ngữ nghĩa.

Một artifact được xem là **ready for implementation** khi actor, trigger, phạm vi, rule, hậu điều kiện và những tiêu chí rủi ro cao đã đủ rõ để nhóm triển khai không phải tự quyết định chính sách. Những câu hỏi chưa có đáp án cần được nêu ra cùng mức ảnh hưởng; không nên mặc nhiên coi là đã chốt.

Bản đặc tả đã rõ vẫn cần được **review theo thay đổi**; khi rule đổi, điều chỉnh use case, acceptance criteria, test và thiết kế tương ứng. Việc hoàn thành code mà chưa kiểm tra các tiêu chí này chưa đủ để khẳng định mục tiêu nghiệp vụ đã đạt.

## 13. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Lấy danh sách endpoint hoặc bảng DB làm toàn bộ use case | Thiếu mục tiêu, bỏ sót trạng thái/ngoại lệ | Bắt đầu từ actor, trigger, hậu điều kiện |
| Viết một use case cho mỗi nhánh lỗi | Backlog rời rạc và lặp logic | Nhóm nhánh theo mục tiêu tương ứng |
| Chỉ có “happy path” | Lỗi trùng, đầy, quyền, đồng thời xuất hiện muộn | Tách nhánh thay thế/ngoại lệ ngay khi phân tích |
| Không định nghĩa `ACTIVE/CANCELLED` | Các nhóm hiểu số chỗ khác nhau | Tạo glossary và quy tắc chuyển trạng thái |
| Chỉ kiểm tra đủ chỗ ở UI | Hai request đồng thời có thể vượt capacity | Quy định invariant, đòi hỏi atomicity và integration test |
| Tiêu chí phụ thuộc Express/SQL/ORM | Khó thay adapter, bỏ sót nghiệp vụ | Viết outcome trung lập trước, ánh xạ API sau |
| Không xác định danh tính tin cậy | Học viên có thể tác động đăng ký người khác | Gắn principal xác thực vào input boundary và policy |
| Test chỉ assert HTTP 201 | Có thể trả thành công khi DB ghi sai | Kiểm tra hậu điều kiện và bất biến dữ liệu |
| Bỏ qua yêu cầu chất lượng | Không đánh giá được tải, latency, reliability | Thống nhất mục tiêu đo, môi trường và kịch bản |
| Coi câu hỏi chưa chốt là quy tắc chính thức | Đội phát triển tự bịa chính sách | Ghi rõ giả định, owner và quyết định được xác nhận |

## 14. Bài tập áp dụng

### Bài 1 — Tách mục tiêu ra khỏi thao tác

Một stakeholder nói:

> “Người dùng ấn nút mua, hệ thống kiểm tra giỏ, gọi kho, ghi hóa đơn, gửi email; sau đó khách có thể tra cứu và hủy đơn.”

Hãy xác định actor, mục tiêu và danh sách use case hợp lý. Phân biệt các thao tác nội bộ như “gọi kho” với use case có giá trị độc lập. Viết ít nhất hai câu hỏi cần xác minh, chẳng hạn khi nào hủy được và gửi email thất bại có làm đơn thất bại không.

### Bài 2 — Viết rule và tiêu chí chấp nhận cho sức chứa

Một khóa có `capacity = 20` và đang có 19 enrollment `ACTIVE`. Hai học viên mới gửi đăng ký cùng lúc. Hãy viết `BR-xx` và ít nhất hai AC cho trường hợp thông thường và cạnh tranh. Không dùng câu “database sẽ tự xử lý”.

### Bài 3 — Khám phá xung đột

Nhóm kinh doanh đưa ra hai câu: “Cho phép hủy trước giờ bắt đầu” và “Sau khi giảng viên duyệt danh sách thì không được hủy”, nhưng chưa xác định duyệt có thể xảy ra lúc nào. Liệt kê câu hỏi cần làm rõ và nêu hậu điều kiện cần duy trì nếu hai quy tắc cùng áp dụng.

### Bài 4 — Nối với Clean Architecture

Từ UC-01, đề xuất entity, application use case, input command/result, output port, inbound/outbound adapters và composition root. Vẽ **mũi tên phụ thuộc mã nguồn** và giải thích vì sao `EnrollInCourse` không nên import `PgEnrollmentRepository` dù lúc chạy nó cần lưu enrollment.

### Bài 5 — Đánh giá độ tốt của một acceptance criterion

Nhận xét câu “Khi bấm nút đăng ký thì controller phải gọi `save()` và trả 201”. Viết lại dưới dạng Given–When–Then để kiểm tra **kết quả nghiệp vụ** kể cả trường hợp học viên đã đăng ký trước đó.

### Câu hỏi tự kiểm tra

1. **Một kịch bản thất bại có luôn là use case riêng?** Không. Nó thường là nhánh của mục tiêu/use case hiện hữu.
2. **Một use case có cần ứng với đúng một class?** Không tuyệt đối. Use case phân tích mô tả mục tiêu; thiết kế có thể dùng interactor và nhiều domain/adapter collaborators.
3. **Tiêu chí chấp nhận có nên chỉ nói “HTTP 200/201”?** Không. Cần quan sát hậu điều kiện nghiệp vụ; HTTP status là hợp đồng giao diện bổ sung.
4. **Làm sao biết một yêu cầu là business rule?** Nó diễn tả giới hạn, bất biến hoặc điều kiện mà nghiệp vụ yêu cầu đúng, không chỉ thao tác kỹ thuật.
5. **Ai xác nhận các quy tắc mơ hồ?** Stakeholder/Product Owner có thẩm quyền, cùng phân tích rủi ro với nhóm kỹ thuật và QA.
6. **Vì sao kiểm thử use case với fake chưa đủ cho AC tranh chỗ cuối?** Vì fake không chứng minh transaction/lock/unique constraint hoạt động đúng dưới đồng thời.
7. **Traceability giúp gì khi yêu cầu đổi?** Biết BR, UC, AC, test và phần thiết kế nào cần xem lại để giảm bỏ sót.

## 15. Checklist để chuyển giao từ phân tích sang thiết kế

- **Mô tả kịch bản:** actor, mục tiêu, trigger, điểm bắt đầu và kết quả mong đợi.
- **Ranh giới:** hệ thống chịu trách nhiệm gì, bên ngoài cung cấp dữ liệu/dịch vụ gì.
- **Use case inventory:** tên hành động theo mục tiêu, không trùng lặp nhánh lỗi.
- **Tiền/hậu điều kiện:** gồm cả trường hợp bị từ chối và thao tác thất bại.
- **Business rules:** rõ nghĩa, nhất quán và có ID.
- **Trạng thái và dữ liệu:** glossary, state transition, nguồn định danh tin cậy.
- **Tiêu chí chấp nhận:** Given–When–Then có dữ liệu cụ thể, đủ happy/alternate/error/edge/concurrency.
- **Khả năng truy vết:** scenario → UC/BR → AC → test.
- **Khả năng triển khai:** đã nhận diện ranh giới transaction, độ nhất quán, quyền và tích hợp ngoài.
- **Dependency Rule:** entity/use case dự kiến độc lập HTTP/SQL/ORM; port thuộc phía policy cần khả năng, adapter thực thi phía ngoài.
- **Quyết định còn mở:** được ghi rõ chủ sở hữu, mức ưu tiên và tác động nếu chưa chốt.

**Kết luận:** Chuyển kịch bản nghiệp vụ thành use case là quá trình **tìm mục tiêu của actor, phát biểu quy tắc và hậu điều kiện, rồi diễn đạt thành ví dụ có thể kiểm chứng**. Khi danh sách UC, business rules và acceptance criteria nhất quán, nhóm có nền tảng vững để thiết kế entity, use case, boundary và adapter đúng Dependency Rule, đồng thời biết chính xác “đã xong” nghĩa là gì ở góc nhìn nghiệp vụ.
