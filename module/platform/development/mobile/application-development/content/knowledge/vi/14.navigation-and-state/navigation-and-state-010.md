# Thiết kế luồng onboarding và trạng thái đã hoàn thành

## 1. Onboarding là một luồng điều hướng có trạng thái, không chỉ là các trang giới thiệu

Khi cài một ứng dụng di động lần đầu, người dùng có thể gặp vài màn hình giới thiệu giá trị sản phẩm, chọn tùy chọn ban đầu, xem hướng dẫn và đi đến màn hình chính. Luồng này thường được gọi là **onboarding**. Một sản phẩm có onboarding tốt phải trả lời được những câu hỏi tưởng đơn giản: Khi nào người dùng đã hoàn thành? Đóng ứng dụng ở bước thứ hai rồi mở lại thì đi đâu? Đã hoàn thành phiên bản trước có phải xem lại mọi thứ sau khi cập nhật? Nhấn thông báo hoặc deep link vào một màn hình chưa được phép mở thì xử lý thế nào?

Onboarding dễ bị thiết kế như một danh sách View/Activity rồi đặt một boolean **isFirstLaunch**. Cách này gây lỗi khi người dùng bỏ dở, chuyển tài khoản, xóa dữ liệu, ứng dụng bị hệ điều hành kết thúc tiến trình hoặc yêu cầu pháp lý thay đổi. Bài học thuộc chương **Điều hướng và trạng thái** của học phần phát triển ứng dụng di động Android/iOS; trọng tâm là **thiết kế một luồng onboarding có tiêu chí hoàn thành rõ ràng, lưu được trạng thái và điều hướng an toàn**.

Ví dụ xuyên suốt là ứng dụng giả định **FieldNotes** cho kỹ thuật viên hiện trường. Người dùng mới cần biết ứng dụng hỗ trợ xem công việc, lưu bản nháp ngoại tuyến và đồng bộ khi có mạng. Luồng onboarding có ba bước bắt buộc trong phiên bản đang xét: **Giới thiệu**, **Hiểu trạng thái lưu ngoại tuyến**, **Hoàn tất**. Ngoài ra, màn hình chính có thể đề nghị đăng nhập, xin quyền camera khi thực sự chụp ảnh và xin thông báo khi bật lời nhắc. Các yêu cầu đó **không tự động là cùng một trạng thái hoàn thành onboarding**.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **onboarding, đăng nhập, xác thực quyền, cấp quyền hệ điều hành, chấp thuận điều khoản và hướng dẫn tính năng**.
2. Vẽ state machine cho **chưa bắt đầu, đang thực hiện, hoàn thành, cần thực hiện lại một phần**.
3. Định nghĩa điều kiện **hoàn thành thật** và vị trí lưu dấu mốc bền vững, có phiên bản.
4. Lắp một **entry gate** để chọn onboarding, màn hình chính hoặc đường khôi phục lỗi mà không nháy sai màn hình lúc khởi tạo.
5. Áp dụng SwiftUI/**@AppStorage** và Android **DataStore/StateFlow/Compose** cho trường hợp tương ứng.
6. Xử lý Back/Skip/Done, deep link, push notification, cold launch, offline, nhiều tài khoản và nhiều cửa sổ.
7. Kiểm thử vòng đời, idempotency, khả năng tiếp cận và thay đổi chính sách sản phẩm trước khi phát hành.

**Phạm vi:** mã minh họa SwiftUI/iOS và Kotlin/Jetpack Compose/AndroidX. Các phiên bản SDK, API và quy định pháp lý thay đổi theo thời gian; nội dung mô tả nguyên lý thiết kế, không thay thế hướng dẫn pháp lý hoặc hợp đồng quyền của sản phẩm. Khi triển khai, kiểm tra deployment target, minSdk, định dạng lưu và tài liệu nền tảng hiện hành.

## 2. Tách các loại “đã hoàn thành” để tránh lỗi nghiệp vụ

Một ứng dụng có thể có nhiều bước xuất hiện gần lúc khởi chạy lần đầu nhưng **không nên gộp hết vào một cờ**.

| Loại trạng thái | Câu hỏi | Ví dụ FieldNotes | Cách quản lý |
|---|---|---|---|
| **Product onboarding** | Đã được hướng dẫn phần kiến thức nền bắt buộc của phiên bản này chưa? | Hiểu cách lưu nháp và biểu tượng chờ đồng bộ. | Trạng thái có phiên bản theo phạm vi phù hợp. |
| **Authentication** | Người dùng hiện được xác thực là ai? | Đăng nhập tài khoản kỹ thuật viên. | Session/token qua hệ thống xác thực, không qua cờ onboarding. |
| **Authorization** | Tài khoản được xem/sửa dữ liệu nào? | Có quyền truy cập công việc A không? | Kiểm tra quyền từ nguồn tin cậy mỗi khi cần. |
| **OS permission** | Hệ điều hành đã cấp quyền nào? | Camera, location, notifications. | Đọc API permission của OS khi cần; không tự đánh dấu “đã cấp” bằng boolean. |
| **Consent/acknowledgment** | Người dùng đã chấp thuận điều khoản cụ thể chưa? | Xác nhận chính sách bắt buộc theo bản hiện hành, nếu có. | Lưu và kiểm chứng theo yêu cầu nghiệp vụ/pháp lý; version/actor/time khi cần. |
| **Feature discovery** | Đã xem một mẹo/tính năng mới chưa? | Đã xem hướng dẫn chụp ảnh mới. | Trạng thái riêng của từng tính năng, có thể bỏ qua nếu sản phẩm cho phép. |
| **Profile setup** | Đã điền thông tin cần thiết chưa? | Chọn đơn vị làm việc. | Dữ liệu hồ sơ ở repository/backend theo account. |

**Ví dụ sai:** khi người dùng chọn “Bỏ qua”, lập trình viên ghi **hasAcceptedPrivacyPolicy = true** và **hasCameraPermission = true** để cho qua màn hình. Đây là hai trạng thái không thể suy ra từ thao tác bỏ qua giới thiệu. Quyền camera thực tế vẫn do iOS/Android quyết định, còn chấp thuận bắt buộc phải có một hành động hợp lệ riêng.

### 2.1. Bốn câu hỏi cần chốt trước khi viết UI

1. **Điều kiện hoàn thành:** những bước nào bắt buộc, những bước nào tùy chọn?
2. **Chủ thể hoàn thành:** theo thiết bị/cài đặt, theo tài khoản, hay theo tổ chức/chính sách?
3. **Hiệu lực:** hoàn thành một lần vĩnh viễn, hay theo phiên bản onboarding/điều khoản?
4. **Khôi phục:** nếu app bị gián đoạn ở giữa hoặc không đọc được trạng thái lưu, UX an toàn là gì?

Nếu không trả lời đủ, rất khó biết nút **Xong**, **Bỏ qua** hoặc một callback mạng thực sự phải cập nhật cờ nào.

## 3. Sơ đồ thông tin của luồng onboarding

Với FieldNotes, giả sử sản phẩm muốn người dùng hiểu offline-first trước khi dùng các thao tác gửi biên bản:

~~~text
Ứng dụng khởi động
  └── Entry gate: nạp trạng thái có phiên bản
      ├── Đang nạp / lỗi nạp
      ├── Chưa hoàn thành onboarding bắt buộc
      │   ├── Bước 1: Giới thiệu giá trị
      │   ├── Bước 2: Cách lưu và đồng bộ offline
      │   └── Bước 3: Xác nhận hoàn tất
      └── Đã hoàn thành phiên bản bắt buộc
          └── Authentication gate (nếu sản phẩm yêu cầu)
              ├── Cần đăng nhập
              └── Phiên hợp lệ → App shell
                  ├── Công việc
                  ├── Báo cáo / bản nháp
                  └── Cài đặt
~~~

Đây là **một thứ tự gate mẫu**, không phải nguyên tắc bắt buộc rằng onboarding luôn đứng trước đăng nhập. Với một sản phẩm chỉ cho nhân sự tổ chức xem onboarding sau đăng nhập, thứ tự có thể là **Auth → Onboarding theo account → Main**. Quan trọng là **mỗi gate có nguồn dữ liệu và điều kiện riêng**, không dùng một boolean để quyết định cả ba.

### 3.1. Các trạng thái điều hướng phải quan sát được

| Trạng thái entry | Ý nghĩa | Màn hình phù hợp |
|---|---|---|
| **Loading** | Chưa xác định được trạng thái onboarding/session | Splash/placeholder ngắn, có xử lý lỗi nếu kéo dài. |
| **NeedsOnboarding** | Chưa đáp ứng yêu cầu onboarding phiên bản bắt buộc | Luồng onboarding với bước đang thực hiện hợp lệ. |
| **NeedsAuthentication** | Onboarding đã hợp lệ nhưng phiên đăng nhập không hợp lệ | Màn hình đăng nhập hoặc cơ chế xác thực được hỗ trợ. |
| **Ready** | Onboarding đủ điều kiện và session/quyền đã được xác minh theo policy | App shell, route cần mở nếu hợp lệ. |
| **Unavailable/Error** | Không thể xác minh trạng thái cần thiết | Thông điệp có thử lại/khôi phục, không tự đánh dấu completed. |

Không mặc định **NeedsOnboarding** trong lúc chờ dữ liệu bất đồng bộ rồi ngay sau đó đổi thành **Ready**. Người dùng cũ có thể thấy màn hình onboarding **nhấp nháy trong một khung hình**, các hiệu ứng init có thể chạy sai hoặc analytics ghi sự kiện bắt đầu onboarding không có thật.

## 4. Mô hình trạng thái: chưa bắt đầu, dở dang và đã hoàn thành

Một state machine đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> Loading
    Loading --> NotStarted: Không có dấu mốc phiên bản phù hợp
    Loading --> InProgress: Có tiến độ hợp lệ
    Loading --> Completed: Đã hoàn thành phiên bản bắt buộc
    Loading --> Error: Không đọc/xác minh được
    Error --> Loading: Thử lại
    NotStarted --> InProgress: Bắt đầu
    InProgress --> InProgress: Next / Back / khôi phục bước
    InProgress --> Completing: Xong tại bước hợp lệ
    Completing --> Completed: Ghi bền vững thành công
    Completing --> InProgress: Lỗi lưu, có thể thử lại
    Completed --> NeedsNewRequiredStep: Chính sách/phiên bản tăng
    NeedsNewRequiredStep --> Completing: Hoàn tất yêu cầu mới
~~~

**Completed không có nghĩa là “đã hiển thị trang cuối”.** Chỉ một **hành động hoàn tất hợp lệ** sau khi các yêu cầu được thỏa mãn và việc ghi dấu mốc bền vững thành công mới chuyển sang Completed.

### 4.1. Những bất biến (invariants) quan trọng

- **Không cập nhật dấu mốc hoàn thành ngay khi mở trang đầu hoặc tới trang cuối.**
- **Không tự coi được hoàn thành khi người dùng đóng app, bấm Back hoặc bỏ qua bước bắt buộc.**
- **Không cho hai lần nhấn Xong tạo hai lệnh nghiệp vụ hoặc hai bản ghi consent.**
- **Không cho trạng thái giao diện tạm trong RAM là bằng chứng hoàn thành qua process death.**
- **Không cho route từ notification vượt qua yêu cầu onboarding/đăng nhập/phân quyền.**
- **Không coi quyền từ chối của OS là lý do tự đánh dấu người dùng đã chấp thuận.**
- Nếu yêu cầu phiên bản thay đổi, **giữ lịch sử hợp lệ** và chỉ yêu cầu bổ sung phần chưa hoàn thành theo policy.

### 4.2. Progress và completion là hai khái niệm khác nhau

Ví dụ:

~~~yaml
requiredOnboardingVersion: 2
completedRequiredVersion: 1
inProgressStep: offline-intro
~~~

Ở đây, người dùng **đã hoàn thành v1** nhưng **chưa hoàn thành v2**. Con trỏ **inProgressStep** chỉ giúp khôi phục vị trí; nó không chứng minh người dùng đã xem đủ nội dung bắt buộc của v2. Nếu cấu trúc bước thay đổi, tiến độ cũ cần được xác minh/migrate trước khi dùng.

Đây là **dữ liệu minh họa**, không phải thay đổi được đề xuất cho metadata YAML của bài học.

## 5. Thiết kế điều kiện hoàn thành minh bạch

Trước khi gắn nút Xong, phân loại các bước:

| Bước | Có thể bỏ qua? | Khi nào coi bước đáp ứng? | Tác động đến Completed |
|---|---|---|---|
| Giới thiệu chức năng | Theo quyết định UX | Người dùng đã đi qua hoặc bấm bỏ qua hợp lệ | Có thể không chặn nếu chỉ giáo dục. |
| Hiểu offline/sync | Trong ví dụ FieldNotes là bắt buộc | Người dùng xác nhận hoàn tất hướng dẫn này | Là điều kiện của v2. |
| Chọn chủ đề giao diện | Có thể bỏ qua | Có giá trị mặc định nếu bỏ qua | Không cần chặn. |
| Cấp quyền camera | **Không được ép** nếu không thực sự cần cho tính năng này | Trạng thái OS, có thể denied | Không suy ra từ onboarding completion. |
| Cho phép thông báo | Người dùng có thể từ chối | OS trả trạng thái hiện hành | Không chặn dùng tính năng không liên quan. |
| Chấp thuận điều khoản bắt buộc | Không được coi là đồng ý qua Skip | Có bằng chứng chấp thuận hợp lệ theo policy | Gate riêng, không gộp cờ tiện lợi. |
| Đăng nhập | Tùy sản phẩm | Session hợp lệ | Authentication gate riêng. |

Nếu tổ chức muốn thu acknowledgment chính thức cho nội dung bắt buộc, lưu dấu mốc theo **phiên bản, chủ thể, thời điểm và bằng chứng** khi cần. Không tạo mẫu UX khiến người dùng tưởng “Xem tiếp” đồng nghĩa với đồng ý điều khoản pháp lý.

### 5.1. Định nghĩa của nút Skip

**Skip** chỉ có nghĩa chính xác trong phạm vi được cho phép. Ví dụ:

- Skip phần tham quan sản phẩm có thể **đóng tour** mà không khẳng định đã đọc mọi trang.
- Skip một tùy chọn như chọn màu giao diện có thể chấp nhận giá trị mặc định.
- Skip bước bắt buộc về consent **không thể** đánh dấu đã chấp thuận.
- “Nhắc tôi sau” cần một trạng thái defer/snooze và giới hạn phù hợp; không tương đương Completed.

Nên đặt nhãn như **“Bỏ qua phần giới thiệu”**, **“Để sau”**, **“Tiếp tục”**, **“Hoàn tất thiết lập”** theo nghĩa thật, thay vì chỉ có nút “Xong” ở mọi trang.

## 6. Trạng thái lưu ở đâu: theo thiết bị, tài khoản hay tổ chức?

Đây là quyết định thiết kế ảnh hưởng tới đăng xuất, đổi thiết bị, backup và multi-account.

| Phạm vi | Ví dụ hợp lý | Điểm cần chú ý |
|---|---|---|
| **Installation/device-local** | Đã xem tour thao tác chung trên thiết bị này | Xóa app/data hoặc restore backup có thể ảnh hưởng; không chứng minh tài khoản đã đồng ý chính sách. |
| **Account-scoped** | Người dùng đã hoàn tất onboarding nghiệp vụ riêng cho vai trò | Chuyển tài khoản phải tải trạng thái đúng người, không rò giữa tài khoản. |
| **Organization/policy-scoped** | Đã xác nhận quy trình nội bộ bản N theo tổ chức | Quyền và yêu cầu có thể đổi khi người dùng chuyển tổ chức. |
| **Per-feature** | Đã xem hướng dẫn tính năng scan mã QR | Không cần bắt toàn app xem lại tour mỗi lần có feature mới. |
| **Per-session** | Đã xem một lời nhắc tạm trong phiên hiện tại | Không được dùng thay dấu mốc bền vững. |

**FieldNotes có thể lưu product tour theo installation**, nhưng nếu tổ chức bắt buộc từng nhân viên xác nhận quy trình an toàn, dấu xác nhận đó phải theo **tài khoản và phiên bản chính sách**. Gộp hai trường hợp vào một cờ **onboardingDone** sẽ tạo nguy cơ người dùng B thừa hưởng trạng thái của người dùng A trên thiết bị dùng chung.

### 6.1. Các giá trị lưu tối thiểu

Một mô hình đơn giản cho product onboarding có thể gồm:

~~~text
completedRequiredVersion: Int
inProgressStepID: String? (nếu UX cho phép resume)
updatedAt: timestamp? (phục vụ chẩn đoán hoặc chính sách, không tự chứng minh consent)
~~~

Với policy/account-scoped, có thể cần:

~~~text
accountID / organizationID
policyID, acceptedVersion
acceptedAt, acceptanceMethod, audit metadata theo yêu cầu
serverAcknowledgment hoặc trạng thái đang chờ nếu hỗ trợ offline
~~~

**Không lưu token, bí mật, dữ liệu nhạy cảm vào preference thường chỉ vì tiện làm gate.** Trạng thái có giá trị pháp lý hoặc bảo mật cần cơ chế xác thực và nguồn kiểm chứng phù hợp; UI chỉ phản ánh kết quả.

## 7. Đánh dấu completion theo phiên bản, không chỉ boolean

Boolean **hasCompletedOnboarding = true** đủ cho bản demo nhỏ chỉ có một hành trình không thay đổi. Trong sản phẩm lâu dài, thay bằng dấu mốc như **completedRequiredVersion** có thể hữu ích hơn:

~~~text
currentRequiredVersion = 2
completedRequiredVersion = 0  -> cần onboarding
completedRequiredVersion = 1  -> cần nội dung bổ sung v2
completedRequiredVersion = 2  -> đã đáp ứng
completedRequiredVersion = 3  -> đã hoàn thành phiên bản mới hơn;
                                 xem xét policy tương thích thay vì ép xem lại v2
~~~

Quy tắc **completedRequiredVersion >= currentRequiredVersion** chỉ phù hợp khi các phiên bản **tuyến tính và tích lũy**. Nếu onboarding gồm các module độc lập, có thể cần **set những requirement đã đáp ứng**, ví dụ **offline-guide@2, privacy@3, team-safety@1**. Không dùng một số tăng tuyến tính để thay thế các điều kiện độc lập.

### 7.1. Cập nhật ứng dụng không đồng nghĩa bắt xem lại toàn bộ

Ví dụ người dùng đã hoàn thành v1, phiên bản mới bổ sung hướng dẫn “Báo cáo khi ngoại tuyến” v2. Một thiết kế hợp lý có thể:

1. Phát hiện phần mới **chưa đáp ứng**.
2. Giữ các phần đã hoàn thành mà vẫn hợp lệ.
3. Chỉ mở **bước bắt buộc mới**, không lặp toàn bộ tour.
4. Ghi completedVersion mới **sau khi người dùng thực sự hoàn tất yêu cầu mới**.
5. Có đường thoát hợp lệ nếu yêu cầu thay đổi liên quan quyền/điều khoản riêng.

Nếu đây chỉ là giới thiệu một feature tùy chọn, có thể dùng contextual tooltip thay vì cưỡng ép root onboarding. Mục tiêu là giúp người dùng thành công, không tăng số trang xuất hiện khi nâng cấp.

## 8. Entry gate: chọn đúng màn hình ngay lần đầu

Điều hướng không nên được quyết định bằng một biến mặc định **false** trước khi đọc kho lưu bất đồng bộ. Trước khi chọn root:

~~~mermaid
flowchart TD
    START["App/scene được khởi tạo"] --> LOAD["Nạp onboarding version + session cần thiết"]
    LOAD --> RESULT{"Trạng thái đọc được?"}
    RESULT -- "Lỗi" --> ERROR["Trạng thái lỗi và thử lại; không tự completed"]
    RESULT -- "Có" --> DONE{"Đáp ứng onboarding bắt buộc?"}
    DONE -- "Chưa" --> ONBOARD["Onboarding flow / bước khôi phục"]
    DONE -- "Rồi" --> AUTH{"Cần xác thực và session hợp lệ?"}
    AUTH -- "Chưa" --> LOGIN["Authentication flow"]
    AUTH -- "Rồi" --> MAIN["Main app shell"]
    MAIN --> PENDING{"Có pending route hợp lệ?"}
    PENDING -- "Có" --> CHECK["Kiểm tra quyền, dữ liệu, scene trước khi điều hướng"]
    PENDING -- "Không" --> HOME["Màn hình mặc định"]
    CHECK --> DEST["Mở đích một lần hoặc fallback"]
~~~

### 8.1. Những lỗi gate cần tránh

- **Flicker:** hiển thị onboarding rồi ngay lập tức thay bằng Main sau khi đọc DataStore.
- **Navigation loop:** mỗi lần composable recompose hoặc SwiftUI body tính lại thì push một route.
- **Back về onboarding:** sau khi completed, Back từ Main vô tình đưa người dùng về các trang onboarding trên back stack cũ.
- **Premature navigation:** ghi completed chưa thành công nhưng đã thay root; sau relaunch xuất hiện onboarding lại.
- **Unauthorized deep link:** mở báo cáo nhạy cảm trước khi xác thực session/quyền.
- **Empty root:** lỗi đọc trạng thái mà không có UX thử lại, người dùng mắc kẹt ở splash.

Sau khi completed, root nên được xây **theo trạng thái bền vững đã xác nhận**, không chỉ dựa vào một callback tạm. Nếu dùng NavController, cần tổ chức route/back stack để Back không lộ một bản onboarding đã hoàn thành không còn phù hợp.

## 9. Điều hướng giữa các bước: Next, Back, Skip, Done

### 9.1. Luồng điều hướng rõ ý nghĩa

| Nút | Vai trò | Có thay completed không? |
|---|---|---|
| **Next / Tiếp tục** | Sang bước kế tiếp sau khi đầu vào bước hiện tại hợp lệ | **Không**, trừ khi đây đồng thời là hành động hoàn tất được định nghĩa rõ. |
| **Back / Quay lại** | Quay về bước trước mà không xóa dữ liệu đã nhập trái policy | Không. |
| **Skip / Bỏ qua** | Bỏ một bước/tour tùy chọn theo đúng quy tắc | Không tự đặt completed cho yêu cầu bắt buộc. |
| **Done / Hoàn tất** | Kết thúc các bước bắt buộc và lưu dấu mốc | **Có, chỉ sau khi ghi bền vững thành công**. |
| **Retry / Thử lại** | Thực hiện lại việc đọc/lưu bị lỗi | Chỉ sau khi kiểm chứng kết quả. |
| **Close / Đóng** | Đóng hướng dẫn tùy chọn | Không tự công nhận consent hay bắt buộc đã hoàn tất. |

### 9.2. Nút Xong có thể bị nhấn nhiều lần

Kỹ thuật viên bấm **Hoàn tất** hai lần vì mạng chậm hoặc UI không phản hồi. Màn hình cần:

- Trạng thái **completing** và disable nút khi lệnh đang xử lý.
- Ghi version qua một thao tác đủ tính nguyên tử theo cơ chế persistence.
- Không tạo event analytics/consent record trùng khi có hai callback.
- Chỉ chuyển root khi repository đã trả thành công.
- Nếu lỗi, hiển thị Retry mà **không giả định đã hoàn thành**.

Không suy ra “đã lưu version” từ việc một animation kết thúc.

## 10. SwiftUI: onboarding nhỏ với @AppStorage

Với **product tour cấp installation**, SwiftUI có **@AppStorage** để gắn một giá trị đơn giản trong UserDefaults vào UI. Mẫu dưới đây minh họa một luồng ba bước và chỉ cập nhật dấu mốc khi người dùng bấm Hoàn tất ở bước cuối. **NavigationStack** chỉ cần nếu từng bước có phân cấp nội dung; luồng tuyến tính có thể dùng state cục bộ như ví dụ.

~~~swift
import SwiftUI

private let requiredOnboardingVersion = 2

struct FieldNotesEntryView: View {
    @AppStorage("onboarding.completedRequiredVersion")
    private var completedVersion = 0

    var body: some View {
        Group {
            if completedVersion >= requiredOnboardingVersion {
                MainContentView()
            } else {
                RequiredOnboardingFlow {
                    completedVersion = requiredOnboardingVersion
                }
            }
        }
    }
}

struct RequiredOnboardingFlow: View {
    enum Step: Int, CaseIterable {
        case welcome, offline, finish
    }

    @State private var step: Step = .welcome
    let onComplete: () -> Void

    private var title: String {
        switch step {
        case .welcome: return "Chào mừng đến FieldNotes"
        case .offline: return "Hiểu lưu nháp ngoại tuyến"
        case .finish: return "Sẵn sàng bắt đầu"
        }
    }

    var body: some View {
        VStack(spacing: 20) {
            Text(title).font(.title2)
            Text("Bước " + String(step.rawValue + 1) + " / 3")

            Button(step == .finish ? "Hoàn tất" : "Tiếp tục") {
                if step == .finish {
                    onComplete()
                } else if let next = Step(rawValue: step.rawValue + 1) {
                    step = next
                }
            }

            if step != .welcome {
                Button("Quay lại") {
                    if let previous = Step(rawValue: step.rawValue - 1) {
                        step = previous
                    }
                }
            }
        }
        .padding()
    }
}

struct MainContentView: View {
    var body: some View {
        Text("Khu vực làm việc")
    }
}
~~~

**Điều kiện của ví dụ:** @AppStorage lưu một cờ **device-local** đơn giản và đồng bộ qua UserDefaults; nó không phải hệ thống xác thực, lưu consent có tính pháp lý hoặc kho nháp nghiệp vụ. Logic **>=** giả định các version tuyến tính, tích lũy. Các trang chỉ có tiêu đề mô phỏng; app thật phải có nội dung cần học, nhãn/trợ năng, trạng thái lỗi và chính sách khôi phục theo yêu cầu.

### 10.1. Hạn chế của ví dụ @AppStorage

- **@State step** có thể reset khi view bị loại hoặc tiến trình chết; nếu muốn tiếp tục từ bước giữa, cần lưu progress riêng theo policy.
- Giá trị UserDefaults có thể được ảnh hưởng bởi **backup/restore hoặc cách cài đặt**, không nên dùng làm bằng chứng người dùng thực hiện consent trên server.
- Đoạn mã không có trạng thái **saving/completing** hoặc xử lý lỗi ghi phức tạp; với quy trình bắt buộc phải xác minh bền vững, dùng **repository/async gate state machine** riêng.
- Không dùng UserDefaults để lưu password/token hoặc dữ liệu nhạy cảm.
- Nếu onboarding theo **account**, một khóa cài đặt đơn như trên không đủ; cần định danh owner và cơ chế lưu đúng người.

### 10.2. iOS hỗ trợ phiên bản hệ điều hành thấp hơn

Mẫu cơ bản dùng SwiftUI và @AppStorage theo những phiên bản hỗ trợ các API này; nếu luồng cần **NavigationStack**, nó có từ iOS 16. Khi deployment target thấp hơn, chọn container/điều hướng tương thích hoặc nâng target theo quyết định sản phẩm. Đừng dùng một API mới rồi giả định framework tự backport.

## 11. iOS: khi cần một onboarding repository và entry state bất đồng bộ

Trong ứng dụng nhiều tài khoản hoặc có chính sách bắt buộc kiểm chứng trên server, **@AppStorage một mình không đủ**. Lúc này, hãy để một service/repository quyết định trạng thái hoàn thành, còn SwiftUI chỉ theo dõi các trạng thái **loading, onboarding, ready, error**.

### 11.1. Giao diện repository mẫu

~~~swift
import Foundation

protocol OnboardingRepository {
    func loadCompletedRequiredVersion() async throws -> Int
    func markRequiredVersionCompleted(_ version: Int) async throws
}

enum EntryState: Equatable {
    case loading
    case onboarding
    case ready
    case error
}

@MainActor
final class EntryModel: ObservableObject {
    @Published private(set) var state: EntryState = .loading
    @Published private(set) var isCompleting = false

    private let repository: OnboardingRepository
    private let currentVersion = 2

    init(repository: OnboardingRepository) {
        self.repository = repository
    }

    func load() async {
        state = .loading
        do {
            let completed = try await repository.loadCompletedRequiredVersion()
            state = completed >= currentVersion ? .ready : .onboarding
        } catch {
            state = .error
        }
    }

    func completeRequiredSteps() async {
        guard state == .onboarding, !isCompleting else { return }
        isCompleting = true
        defer { isCompleting = false }
        do {
            try await repository.markRequiredVersionCompleted(currentVersion)
            state = .ready
        } catch {
            state = .error
        }
    }
}
~~~

**Phạm vi minh họa:** repository chưa được hiện thực; đây là hợp đồng để kết nối với UserDefaults, database hoặc backend theo chính sách. Nếu phiên bản có bước bắt buộc riêng, **completeRequiredSteps** chỉ được gọi sau khi đã kiểm tra trạng thái những yêu cầu đó, không tin vào việc một màn hình nào đó được hiển thị. Với consent có yêu cầu kiểm chứng, repository phải nhận phản hồi hợp lệ từ nguồn có thẩm quyền, không tự đánh dấu ready khi network timeout.

### 11.2. Quy tắc UI theo model

- **loading:** hiển thị trạng thái nạp; tránh nháy onboarding.
- **onboarding:** hiển thị luồng bước; khi bấm Hoàn tất, gọi complete một lần.
- **ready:** khởi tạo app shell, tiếp tục gate đăng nhập/quyền nếu cần.
- **error:** cho thử lại, và nếu có tiến độ chưa lưu thì giữ nó khi có thể.
- **isCompleting:** disable nút Hoàn tất, hiển thị trạng thái ghi.

Nếu app có nhiều cửa sổ iPad, service trạng thái onboarding có thể chia sẻ theo **account**, nhưng điều hướng/tour progress của từng scene phải được quản lý theo quyết định UX. Đừng tự cho một thao tác trong cửa sổ A pop navigation stack của cửa sổ B.

### 11.3. UIKit: thay root hay push từng bước?

Trong ứng dụng UIKit, có thể dùng một **AppCoordinator** để đọc repository và quyết định root controller:

~~~text
Launch / scene connect
  → AppCoordinator.loadGate()
  → LoadingController
  → OnboardingNavigationController  (nếu chưa hoàn thành)
  → MainTabController               (nếu đã hoàn thành)

Khi bấm Hoàn tất:
  → repository.markCompleted(...)
  → nhận kết quả thành công
  → AppCoordinator.replaceRoot(MainTabController)
~~~

Với luồng tuyến tính, một UINavigationController có thể quản lý Back giữa các bước. **Sau completion, không chỉ push MainTabController lên trên onboarding stack cũ**: một thao tác Back hoặc back gesture có thể đưa người dùng về các trang đã hoàn thành. Thay root/stack theo kiến trúc scene là cách tránh đường quay lại không còn hợp lệ.

Nếu chỉ một phần onboarding viết bằng SwiftUI trong app UIKit, **UIHostingController** có thể nằm trong onboarding navigation controller; completion action vẫn phải gửi về coordinator/repository, không tự đánh dấu hoàn thành qua việc hosting view bị hủy.

## 12. Android: lưu version bằng Preferences DataStore

Trên Android, **Preferences DataStore** phù hợp với trạng thái cài đặt nhỏ như **version hoàn thành product onboarding**. Nó có Flow quan sát dữ liệu và cung cấp thao tác edit theo transaction của DataStore. Đây là một lựa chọn hiện đại hơn việc tự đọc/ghi SharedPreferences không có mô hình lỗi/vòng đời rõ ràng trong nhiều kiến trúc.

### 12.1. Repository Kotlin

~~~kotlin
import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.onboardingDataStore by preferencesDataStore(
    name = "onboarding_state"
)

class OnboardingStore(context: Context) {
    private val store = context.applicationContext.onboardingDataStore

    private val completedVersionKey =
        intPreferencesKey("completed_required_version")

    val completedVersion: Flow<Int> =
        store.data.map { preferences ->
            preferences[completedVersionKey] ?: 0
        }

    suspend fun markRequiredVersionCompleted(requiredVersion: Int) {
        require(requiredVersion > 0)
        store.edit { preferences ->
            val old = preferences[completedVersionKey] ?: 0
            if (old < requiredVersion) {
                preferences[completedVersionKey] = requiredVersion
            }
        }
    }
}
~~~

**Giải thích:**

- Delegate **preferencesDataStore** được khai báo một lần ở phạm vi top-level, tránh tạo nhiều instance DataStore khác nhau cho cùng một file trong một process.
- Dùng **applicationContext**, không giữ Activity/Fragment trong repository lâu sống.
- **completedVersion** phát giá trị từ lưu trữ; lúc chưa có dữ liệu, repository áp dụng policy mặc định **0**.
- **edit** cập nhật dữ liệu theo cơ chế transaction, không tách thành thao tác read rồi write dễ race.
- Ghi version theo **max(old, requiredVersion)** tránh một luồng cũ ghi đè ngược dấu mốc lớn hơn. Điều kiện này chỉ hợp lý khi version tuyến tính và cùng phạm vi owner.

Trong sản phẩm thật, không nhận **requiredVersion** tùy ý từ deep link hoặc dữ liệu chưa kiểm tra. Hãy để **use case/domain policy** quyết định phiên bản nào được phép đánh dấu, sau khi các yêu cầu thực sự đã thỏa mãn.

### 12.2. Lỗi đọc DataStore không đồng nghĩa người dùng mới

Nếu **DataStore.data** phát lỗi I/O hoặc dữ liệu bị hỏng không khôi phục được, entry gate cần một **Error/Retry state**, không âm thầm coi đó là version 0 rồi hiển thị onboarding hoặc overwrite dữ liệu cũ.

Không dùng cách biến mọi exception thành **false** để “tránh crash”: nó có thể che lỗi dữ liệu, tạo onboarding lặp vô tận hoặc làm mất dấu mốc cũ. DataStore có API và chính sách xử lý corruption/migration riêng; chọn cách khôi phục phù hợp, có test và không tự reset một consent quan trọng.

### 12.3. Phạm vi backup và chuyển tài khoản

DataStore nằm trong vùng lưu trữ của app và có thể chịu ảnh hưởng của **backup/restore** tùy cấu hình Android. Vì thế, một dấu mốc “đã xem tour trên cài đặt này” có thể được phục hồi sau khi cài lại trên thiết bị khác trong một số cấu hình. Đừng giả định **xóa ứng dụng luôn khiến onboarding xuất hiện lại**, hoặc **reinstall luôn giữ nó**. Kiểm thử chính sách backup và hành vi người dùng mong muốn.

Với onboarding theo account, không lưu một int dùng chung không kèm owner; cần khóa theo tài khoản hoặc kho dữ liệu tách theo user, và chính sách khi đăng xuất/chuyển account.

## 13. Android: ViewModel và gate Compose theo trạng thái đã lưu

Chuyển Flow từ DataStore thành **StateFlow<GateState>** giúp UI chỉ dựng màn hình cần thiết khi có kết quả. Không dùng một boolean mặc định **false** để suy ra ngay người dùng chưa hoàn thành.

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

enum class GateState {
    LOADING, ONBOARDING, MAIN, ERROR
}

class EntryViewModel(
    private val store: OnboardingStore
) : ViewModel() {

    val gate: StateFlow<GateState> =
        store.completedVersion
            .map { completed ->
                if (completed >= 2) GateState.MAIN
                else GateState.ONBOARDING
            }
            .catch { error ->
                if (error is CancellationException) throw error
                emit(GateState.ERROR)
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = GateState.LOADING
            )

    private val _completionFailed = MutableStateFlow(false)
    val completionFailed: StateFlow<Boolean> = _completionFailed

    private val _isCompleting = MutableStateFlow(false)
    val isCompleting: StateFlow<Boolean> = _isCompleting

    fun finishRequiredOnboarding() {
        if (_isCompleting.value) return
        _isCompleting.value = true
        viewModelScope.launch {
            _completionFailed.value = false
            try {
                store.markRequiredVersionCompleted(2)
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _completionFailed.value = true
            } finally {
                _isCompleting.value = false
            }
        }
    }
}
~~~

**Lưu ý:** đoạn mã giả định ViewModel được tạo bằng factory/DI cung cấp OnboardingStore. Trạng thái **isCompleting** ngăn nhấn liên tiếp từ UI thông thường; nếu completion còn có thể được khởi phát đồng thời từ nhiều nguồn, use case cần cơ chế đồng bộ/idempotency mạnh hơn. Domain use case phải xác minh toàn bộ yêu cầu trước khi gọi markRequiredVersionCompleted. Nếu **store.edit** thành công, Flow phát version mới và gate chuyển sang MAIN; **click callback** không tự chuyển root trước khi ghi.

### 13.1. Compose entry screen

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun FieldNotesEntry(viewModel: EntryViewModel) {
    val gate by viewModel.gate.collectAsStateWithLifecycle()
    val saveFailed by viewModel.completionFailed.collectAsStateWithLifecycle()
    val isCompleting by viewModel.isCompleting.collectAsStateWithLifecycle()

    when (gate) {
        GateState.LOADING -> CircularProgressIndicator()
        GateState.ONBOARDING -> RequiredOnboardingScreen(
            saveFailed = saveFailed,
            isCompleting = isCompleting,
            onComplete = viewModel::finishRequiredOnboarding
        )
        GateState.MAIN -> MainAppScreen()
        GateState.ERROR -> Text("Không tải được trạng thái. Cần thử lại.")
    }
}

@Composable
fun RequiredOnboardingScreen(
    saveFailed: Boolean,
    isCompleting: Boolean,
    onComplete: () -> Unit
) {
    var step by rememberSaveable { mutableStateOf(0) }

    Column {
        Text("Bước " + (step + 1) + " / 3")
        Button(enabled = !isCompleting, onClick = {
            if (step < 2) step += 1 else onComplete()
        }) {
            Text(if (step == 2) "Hoàn tất" else "Tiếp tục")
        }
        if (saveFailed) {
            Text("Chưa lưu được trạng thái. Hãy thử lại.")
        }
    }
}

@Composable
fun MainAppScreen() {
    Text("Khu vực làm việc")
}
~~~

**Đây là minh họa gate**, không phải UI onboarding hoàn chỉnh. Các chuỗi chưa được đưa vào Android string resources, chưa có nút Back/Skip hợp lệ hoặc phân quyền. Nút bị khóa khi đang ghi nhưng UI sản xuất còn cần chỉ báo tiến trình phù hợp. Dữ liệu progress chỉ được giữ trong **rememberSaveable** theo điều kiện hỗ trợ; **completion version** nằm trong DataStore.

### 13.2. Vì sao không điều hướng trong body mỗi lần nhận state?

Nếu Composable gọi **navController.navigate("main")** trực tiếp khi **gate == MAIN**, mọi recomposition có thể gây lệnh navigate lặp. Với gate toàn app, có thể dựng **root theo state** như trên; nếu phải dùng NavHost, điều khiển chuyển route qua một hiệu ứng có key/chính sách idempotent, kết hợp **popUpTo** phù hợp để xóa phần onboarding khỏi back stack sau completion.

Không để người dùng bấm Back từ màn hình chính rồi quay lại trang cuối onboarding đã hoàn thành. Với Navigation Compose, chọn graph/root và thao tác pop stack theo contract cụ thể; cần test Back và predictive back theo phiên bản Android mục tiêu.

### 13.3. Android Views/Fragment không bắt buộc chuyển Compose

Nếu app vẫn dùng Activity, Fragment và NavController, có thể dùng cùng **OnboardingStore + EntryViewModel**. Activity collect GateState theo vòng đời, còn Fragment/Navigation graph hiển thị luồng phù hợp. Không tạo hai ViewModel độc lập cùng đánh dấu completed mà không có shared use case. Nếu app đang di trú từng phần, một ComposeView có thể hiển thị onboarding bên trong Activity cũ; navigation owner vẫn cần được xác định rõ.

## 14. Lưu tiến độ đang dở: điểm tiếp tục không phải completion

Khi người dùng đọc tới bước thứ hai rồi nhận cuộc gọi, có hai chính sách hợp lý:

- **Restart tour:** mở lại từ đầu vì luồng ngắn, không có dữ liệu nhập giá trị.
- **Resume:** mở lại tại bước gần nhất hợp lệ, nếu luồng dài hoặc có lựa chọn người dùng cần giữ.

Cả hai phải được mô tả rõ để test. Nếu chọn resume:

1. Lưu **ID bước**, không chỉ index nếu cấu trúc có thể thay đổi theo phiên bản/feature flag.
2. Lưu kèm **onboardingVersion** để phát hiện progress từ flow cũ.
3. Khi khởi động, kiểm tra ID còn thuộc danh sách bước được phép.
4. Không tự vượt bước bắt buộc chỉ vì index đã lớn hơn giới hạn.
5. Khi completed được ghi thành công, dọn progress không còn cần thiết theo policy.

### 14.1. Khi nào một step ID cũ trở nên không hợp lệ?

Ví dụ v1 có **welcome → permissions → done**, v2 có **welcome → offline-guide → done**. Nếu lưu **currentStepIndex = 2**, sau cập nhật app có thể cho người dùng vào trang **done** mà chưa học offline-guide. Dùng step ID có version và migration rule sẽ tránh lỗi này.

~~~text
progress:
  version: 1
  currentStepID: permissions

requiredFlow:
  version: 2
  steps: [welcome, offline-guide, done]

Khôi phục:
  Không tìm thấy permissions trong v2
  -> chọn bước hợp lệ theo migration policy
  -> không tự đánh dấu complete
~~~

**State nhỏ phục vụ khôi phục UI không phải bằng chứng hoàn thành.** Nếu có điều khoản/consent riêng, chỉ khôi phục trạng thái đã được xác nhận và có provenance phù hợp.

## 15. Deep link và notification đến trước khi hoàn tất onboarding

Người dùng mới có thể nhấn liên kết đến **Chi tiết công việc B** từ email hoặc notification trước khi từng mở FieldNotes. Nếu app tự bỏ qua onboarding và mở B, có thể vi phạm hướng dẫn bắt buộc, thậm chí bỏ qua đăng nhập/phân quyền.

### 15.1. Luồng xử lý pending route

~~~mermaid
flowchart TD
    IN["Deep link / notification: yêu cầu mở B"] --> PARSE{"Đích đúng định dạng?"}
    PARSE -- "Không" --> HOME["Fallback an toàn"]
    PARSE -- "Có" --> PENDING["Đưa B vào pending route có kiểm soát"]
    PENDING --> ENTRY{"Entry gate đã sẵn sàng?"}
    ENTRY -- "Chưa" --> WAIT["Loading / Onboarding theo policy"]
    WAIT --> ENTRY
    ENTRY -- "Rồi" --> AUTH{"Session và quyền B hợp lệ?"}
    AUTH -- "Không" --> LOGIN["Đăng nhập / không có quyền / đích không tồn tại"]
    AUTH -- "Có" --> NAV["Chọn scene và mở B đúng một lần"]
    NAV --> CONSUME["Đánh dấu route đã xử lý"]
~~~

**Đích đang chờ** là yêu cầu điều hướng, **không phải bằng chứng truy cập**. Khi người dùng hoàn thành onboarding, hãy kiểm tra lại session, quyền, dữ liệu và ngữ cảnh. Nếu tài khoản B không được xem công việc đó, app phải hiển thị fallback an toàn.

### 15.2. Các trường hợp nên test

| Trường hợp | Kỳ vọng |
|---|---|
| Link đến B, chưa onboarding | Lưu pending, làm onboarding, sau đó mới kiểm tra quyền và mở B. |
| Link đến B, cần đăng nhập | Sau onboarding phải xác thực trước khi tải nội dung B. |
| B bị xóa trong lúc onboarding | Không crash, thông báo không khả dụng, có đường về. |
| Hai notification B và C đến gần nhau | Có policy chọn mới nhất hoặc hàng đợi, không route cạnh tranh. |
| Người dùng bấm Back giữa onboarding | Không tự hoàn tất hoặc mở B khi chưa đủ điều kiện. |
| Process death khi đang onboarding và có pending link | Nếu muốn tiếp tục đích sau relaunch, cần lưu pending route an toàn với expiry; không tin route cũ vô hạn. |
| Đã ở chi tiết B rồi bấm link B | Không push nhiều bản B vô cớ. |

Không lưu nguyên payload push chứa dữ liệu nhạy cảm vào preference chỉ để giữ pending route. Có thể lưu một route ID đã chuẩn hóa, thời hạn hiệu lực và các thông tin cần thiết tối thiểu; luôn kiểm tra lại quyền khi dùng.

## 16. Onboarding có liên quan đăng nhập: chọn thứ tự gate rõ ràng

Hai thiết kế thường gặp:

**A. Product tour trước đăng nhập:** phù hợp khi muốn giới thiệu giá trị ứng dụng không có thông tin tài khoản. Hoàn thành tour có thể theo device, sau đó mở đăng nhập.

**B. Đăng nhập trước onboarding theo role/account:** phù hợp khi mỗi tổ chức hoặc vai trò có quy trình riêng. Session được xác minh, rồi tải trạng thái hoàn tất theo tài khoản/chính sách.

### 16.1. Các điểm quyết định

| Câu hỏi | Nếu chọn tour trước auth | Nếu chọn auth trước tour |
|---|---|---|
| Nội dung có cá nhân hóa không? | Hạn chế dữ liệu cá nhân, dùng giới thiệu chung | Có thể tải nội dung đúng vai trò. |
| Dấu mốc completion theo ai? | Thường theo cài đặt, nhưng không mặc định | Có thể theo tài khoản/tổ chức. |
| Đổi tài khoản trên cùng máy? | Có thể không cần xem lại tour chung | Phải nạp state của người mới. |
| Hết phiên trong lúc đang đọc? | Không liên quan nếu tour không cần auth | Tạm dừng/yêu cầu đăng nhập nếu dữ liệu riêng cần bảo vệ. |
| Offline trước đăng nhập? | Có thể hiển thị tour không cần mạng | Cần policy rõ nếu auth/role không thể xác minh. |

Một phiên đăng nhập hết hạn **không làm mất dấu mốc đã hoàn thành tour chung**, nhưng nếu onboarding có điều khoản theo account thì phải kiểm tra lại đúng account sau đăng nhập. Không dùng việc cờ completed == true như bằng chứng token còn hạn.

## 17. Xin quyền theo ngữ cảnh, không biến onboarding thành màn hình ép quyền

Quyền **camera, vị trí, ảnh, thông báo** được cấp và thu hồi bởi hệ điều hành. Đưa một permission screen vào onboarding có thể khiến người dùng chưa hiểu tại sao app cần quyền.

### 17.1. Một lựa chọn UX hợp lý

- Giới thiệu ngắn **camera giúp chụp ảnh biên bản**, nhưng chỉ xin quyền camera khi người dùng chọn **Chụp ảnh**.
- Có thể trình bày giá trị **thông báo công việc**, nhưng người dùng được quyết định bật khi tính năng thật sự cần và theo policy sản phẩm.
- Với **Photo Picker/PhotosPicker**, nếu chỉ cần chọn một ảnh thì ưu tiên cơ chế chọn hệ thống phù hợp thay vì tự xin quyền đọc toàn bộ thư viện.
- Khi người dùng từ chối quyền, có đường thay thế hoặc hướng dẫn Settings nếu tính năng thực sự bắt buộc.

### 17.2. Phân biệt ba trạng thái

| Trạng thái | Ai xác nhận? | Khi nào thay đổi? |
|---|---|---|
| **Đã được giới thiệu chức năng camera** | UI/onboarding state | Khi người dùng hoàn thành bước giới thiệu hợp lệ. |
| **Đã yêu cầu quyền camera** | Logic tương tác; có thể lưu để tránh lời nhắc UX lặp | Khi app thực sự kích hoạt request quyền. |
| **Camera hiện được cho phép** | iOS/Android permission API | Có thể đổi trong Settings; phải đọc lại khi cần. |

Không thể suy ra **đã được giới thiệu** là **đã cấp quyền**. Và cũng không thể ghi **consent = true** sau một lời nhắc chung mà chưa có sự chấp thuận rõ ràng theo yêu cầu.

### 17.3. Permission denial không phải “onboarding thất bại”

Nếu kỹ thuật viên không cho camera, nhưng vẫn có thể tạo biên bản văn bản và lưu nháp, onboarding có thể hoàn thành bình thường. Màn hình chụp ảnh sau đó sẽ xử lý điều kiện quyền. Nếu tính năng thật sự yêu cầu camera theo quy định nghiệp vụ, cần giải thích lý do, đường fallback hoặc giới hạn chức năng rõ ràng, không dùng vòng xin quyền vô hạn.

## 18. Hoạt động ngoại tuyến và kết thúc tiến trình

Onboarding thường được xem lần đầu, đúng lúc ứng dụng có ít cache và dễ thiếu mạng. Phải thiết kế cả trường hợp này.

| Tình huống | Chính sách hợp lý |
|---|---|
| Product tour chỉ có nội dung cục bộ | Có thể xem và hoàn tất offline, lưu dấu mốc local. |
| Bước cần server xác nhận vai trò | Giữ trạng thái **đang chờ xác minh** hoặc có lỗi/retry, không tự cấp quyền. |
| Consent yêu cầu máy chủ ghi nhận trước khi dùng tính năng nhạy cảm | Không báo completed cho phần đó khi chưa có xác nhận; có thể giới hạn chức năng. |
| Người dùng đang giữa bước và chuyển app | Khôi phục progress theo policy; không tự nhảy tới bước cuối. |
| OS kết thúc tiến trình khi app ở nền | Dữ liệu completed đã lưu bền vững phải còn; state RAM không phải nguồn duy nhất. |
| Cập nhật app thay đổi flow | Dùng version/step ID và migration policy để chọn điểm tiếp tục. |
| Mạng trở lại sau một lần hoàn tất local | Nếu cần sync dấu mốc theo account, có cơ chế retry/idempotency và reconciliation. |

**Không dùng callback vào background như thời điểm ghi completion duy nhất.** Hệ điều hành có thể kết thúc tiến trình mà không cho app thời gian chạy callback cuối; hoàn tất phải được ghi **khi người dùng thực hiện hành động Hoàn tất** hoặc theo quy tắc tự động đã định nghĩa rõ.

### 18.1. Process death khác chuyển activity/scene

- Android có thể tái tạo Activity do thay đổi cấu hình, chuyển task hoặc sau process death; **rememberSaveable/SavedStateHandle** có thể phục hồi một phần UI state theo điều kiện hệ thống, nhưng không thay DataStore/repository cho completion.
- iOS có **scenePhase/UIScene lifecycle**; **@State** có thể mất khi view/process bị tái tạo. **@AppStorage** có thể phù hợp với dấu mốc đơn giản; cơ chế khôi phục scene cần chính sách riêng.
- Trên cả hai OS, **force stop/force quit** không đồng nhất với mọi dạng system process termination; công việc nền và thông báo có thể chịu quy tắc khác.

### 18.2. “Hoàn tất” phải đủ bền vững trước khi mở Main

Một hành trình an toàn:

~~~text
Người dùng bấm Hoàn tất
  → xác minh tất cả yêu cầu bắt buộc
  → đánh dấu state Completing, disable nút
  → ghi dấu mốc version qua repository
      ├── Thành công: phát Completed → entry gate vào Main
      └── Lỗi: hiển thị Retry và giữ progress hợp lệ
~~~

Không thực hiện lệnh ghi sau khi đã thay root rồi chỉ hy vọng nó sẽ kịp chạy; khi process bị hủy giữa chừng, app có thể quay lại onboarding dù vừa thông báo hoàn tất.

## 19. Nhiều thiết bị, nhiều tài khoản và đồng bộ trạng thái

Một nhân viên có thể dùng cùng tài khoản trên điện thoại Android, iPhone và tablet. Có ba lựa chọn chính:

| Chính sách | Hệ quả | Khi phù hợp |
|---|---|---|
| **Theo installation** | Mỗi cài đặt có thể xem tour riêng | Hướng dẫn thao tác phụ thuộc thiết bị/giao diện. |
| **Theo account** | Hoàn thành trên máy A có thể được công nhận trên máy B | Nội dung bắt buộc thuộc tài khoản và có cơ chế xác nhận. |
| **Kết hợp** | Tour UI theo thiết bị, acknowledgment nghiệp vụ theo account | Sản phẩm có cả hướng dẫn tương tác và chính sách tổ chức. |

### 19.1. Xung đột khi offline

Ví dụ điện thoại ghi nhận product tour v2 offline, tablet đã hoàn thành v3. Nếu chỉ đồng bộ version tăng tuyến tính, có thể chọn **max** cho tour tích lũy. Nhưng với **consent có văn bản khác nhau**, không thể luôn dùng max mà bỏ qua điều kiện chứng minh/chủ thể; cần đối chiếu theo **policyID và acceptedVersion**.

Các thiết kế theo tài khoản cần:

- Định danh actor/account ổn định và xác thực tại thời điểm ghi.
- Không trả dữ liệu completion của tài khoản A cho B trên cùng thiết bị.
- Quy tắc sync/reconcile và quyền truy cập rõ.
- Chống gửi acknowledgment trùng do retry và khởi chạy lại.
- Chính sách khi account bị thu hồi quyền, xóa hoặc đăng xuất.

### 19.2. iPad multiwindow và Android multiwindow

Một ứng dụng có thể có nhiều window/scene. Khi một scene hoàn thành onboarding:

- Dấu mốc theo account/installation có thể cập nhật chung.
- Mỗi scene phải tự phản ánh gate mới từ nguồn dữ liệu, không buộc cả hai chuyển route bằng một lệnh push toàn cục.
- Progress cục bộ của scene khác có thể cần đóng/điều chỉnh an toàn theo policy.
- Không giữ một **navigation path toàn cục duy nhất** nếu mỗi cửa sổ có luồng độc lập.

## 20. Thay phiên bản onboarding khi cập nhật sản phẩm

Versioning không chỉ là tăng một số trong source code. Trước một thay đổi, hãy lập bảng tác động:

| Thay đổi | Có cần bắt người cũ xem lại? | Cách lưu |
|---|---|---|
| Sửa lỗi chính tả/tối ưu hình minh họa | Thông thường không | Giữ version completion nếu yêu cầu không đổi. |
| Thêm gợi ý thao tác tùy chọn | Thường không chặn main app | Feature tip riêng, có trạng thái đã xem nếu cần. |
| Thêm bước bắt buộc mới của sản phẩm | Có thể chỉ yêu cầu bước mới | Requirement version / completed set. |
| Đổi chính sách bảo mật cần chấp thuận riêng | Tuân theo quy trình và yêu cầu pháp lý | Consent record riêng theo version/actor. |
| Đổi role từ kỹ thuật viên sang quản lý | Có thể cần onboarding theo vai trò | Account/role-scoped requirement, không reset tour thiết bị vô cớ. |
| Thay đổi thứ tự các trang | Không nên đánh mất completed hợp lệ | Step ID ổn định và migration policy. |
| Chuyển UI XML/UIKit sang Compose/SwiftUI | Không phải lý do tự bắt mọi người onboarding lại | Giữ repository và state version hiện có. |

### 20.1. Feature flag và thử nghiệm A/B

Nếu có hai biến thể onboarding A và B:

- Xác định **variant** ổn định trong suốt lượt onboarding của một người.
- Completion phải gắn với **các yêu cầu thực chất**, không chỉ số bước hay vị trí nút.
- Nếu bật/tắt feature flag giữa lúc người dùng đang ở bước 2, phải xác định cách map progress, không đưa họ tới trang không còn tồn tại.
- Analytics và thử nghiệm phải tránh đếm người dùng đang ở Loading như đã bắt đầu tour.
- Không dùng A/B testing để bỏ qua các bước consent hoặc quyền bắt buộc.

Một kết quả chuyển đổi tốt nhưng gây tăng tỷ lệ mất nháp, nhận thức sai về offline hoặc người dùng không hiểu quyền là dấu hiệu onboarding chưa đạt chất lượng.

## 21. UX và khả năng tiếp cận của luồng onboarding

Onboarding là lần đầu người dùng tiếp xúc với cấu trúc app. Một luồng có nhiều màn hình đẹp nhưng nút nhỏ, nội dung dài và không có cách quay lại sẽ làm tăng tỷ lệ bỏ dở.

### 21.1. Mỗi bước trả lời một câu hỏi

| Bước mẫu | Câu hỏi cần trả lời | Một hành động rõ |
|---|---|---|
| **Giới thiệu** | Ứng dụng giải quyết công việc nào của tôi? | “Tiếp tục”. |
| **Lưu ngoại tuyến** | Khi mất mạng, biên bản của tôi có còn không? | “Tôi đã hiểu” hoặc hành động tương đương theo yêu cầu. |
| **Hoàn tất** | Bước tiếp theo là gì? | “Bắt đầu sử dụng”. |

Tránh nhồi tất cả quyền, điều khoản, hướng dẫn, thông báo và câu hỏi sở thích vào một form dài mà người dùng phải vượt qua mới được xem bất cứ thứ gì. Nếu có bước bắt buộc, giải thích ngắn gọn **vì sao bắt buộc**, hậu quả nếu không hoàn tất và cách tiếp tục hợp lệ.

### 21.2. Dấu tiến độ không được đánh lừa

Chỉ hiển thị “Bước 2/3” nếu các bước được đánh số theo cách người dùng đang nhìn thấy. Nếu có bước nhánh tùy vai trò, số lượng bước có thể khác nhau. Dấu tiến độ nên dựa trên **flow đã resolve** cho người dùng hiện tại, không hardcode một tổng số khi feature flag thay đổi.

Nếu có nút Bỏ qua, nhãn và vị trí của nó phải nhất quán với policy. Không giấu nút bắt buộc dưới vùng cuộn hoặc làm người dùng tưởng một bước tùy chọn là bắt buộc.

### 21.3. Accessibility

- Dùng **VoiceOver** trên iOS và **TalkBack** trên Android để đọc tiêu đề, thứ tự bước, nút và lỗi.
- Hỗ trợ **Dynamic Type/font scaling**, chữ tiếng Việt có dấu, văn bản dài và định dạng ngày/số theo locale.
- Không chỉ dùng animation hoặc màu để biểu thị trạng thái **đã hoàn tất**.
- Khi chuyển bước, focus của công cụ hỗ trợ nên đến tiêu đề/nội dung phù hợp, không quay ngẫu nhiên về đầu hoặc ra khỏi màn hình.
- Nút đủ vùng chạm, có nhãn cụ thể; khi có loading/saving, phản hồi có thể được đọc hoặc nhận biết rõ.
- Nếu animation chuyển trang, tôn trọng thiết lập **Reduce Motion** và không bắt người dùng xem hết animation mới tiếp tục.
- Trên iPad/tablet, thử cả bàn phím, trackpad, cửa sổ hẹp và bố cục hai cột nếu sản phẩm hỗ trợ.

### 21.4. Lối quay lại khi có dữ liệu đang nhập

Nếu onboarding có form nhập hồ sơ, bấm Back không được âm thầm xóa lựa chọn đã lưu; khi thoát luồng có dữ liệu chưa lưu, cần chính sách khôi phục/hủy phù hợp. **Step progress** và **form data** là hai loại dữ liệu khác nhau: người dùng có thể đã đi tới bước 3 nhưng việc lưu hồ sơ vẫn thất bại.

## 22. Analytics: đo onboarding mà không làm sai completion

Nên đo mục đích sử dụng thật: người dùng có hiểu hướng dẫn và hoàn thành công việc không? Không chỉ đếm số lần màn hình được vẽ.

### 22.1. Những sự kiện mẫu

| Sự kiện | Khi nào phát? | Thuộc tính không nhạy cảm có thể có |
|---|---|---|
| **onboarding_started** | Người dùng thực sự bắt đầu một flow, không phải lúc gate đang Loading | requiredVersion, variant |
| **step_viewed** | Một bước trở thành điểm đang xem theo quy tắc xác định | stepID, version |
| **step_completed** | Bước có điều kiện riêng được xác nhận | stepID, version |
| **onboarding_skipped** | Người dùng bỏ qua phần được phép | stepID, lý do kỹ thuật nếu có |
| **onboarding_completion_requested** | Người dùng bấm Hoàn tất hợp lệ | version |
| **onboarding_completed** | Repository xác nhận ghi completion thành công | version, owner scope |
| **onboarding_completion_failed** | Ghi/công nhận thất bại | loại lỗi tổng quát, không chứa dữ liệu nhạy cảm |
| **entry_ready** | Các gate bắt buộc đều thỏa mãn | phiên bản cấu hình |

**Không phát onboarding_completed khi chỉ mở trang cuối.** Đừng gửi lại sự kiện hoàn thành mỗi lần app khởi động và đọc cờ đã hoàn thành. Nếu analytics cần chính xác một lần, phải thiết kế **event ID/idempotency** hoặc cơ chế khử trùng ở tầng thu thập; một boolean hiển thị UI không đủ đảm bảo delivery exactly once qua retry.

### 22.2. Chỉ số đánh giá

- **Completion rate:** số người hoàn thành yêu cầu / số người thực sự bắt đầu, với tập người dùng và kỳ quan sát định nghĩa rõ.
- **Step drop-off:** tỷ lệ người rời ở từng bước, phân tích riêng lỗi kỹ thuật và lựa chọn bỏ qua hợp lệ.
- **Time to first useful task:** từ lúc cài/đăng nhập đến khi người dùng xem công việc hoặc lưu nháp đầu tiên.
- **Onboarding re-entry error:** người đã hoàn thành bị yêu cầu xem lại không đúng policy.
- **Lost progress/error rate:** có bao nhiêu lần mất tiến độ hoặc không thể ghi completion.
- **Post-onboarding task success:** người dùng có thực sự phân biệt “Đã lưu trên thiết bị” và “Đã đồng bộ” khi làm việc?

Không đưa nội dung ghi chú, token xác thực, số điện thoại hoặc dữ liệu công việc nhạy cảm vào telemetry onboarding. Áp dụng cơ chế consent/retention và chính sách quyền riêng tư của sản phẩm đối với analytics.

## 23. Bảo mật, quyền riêng tư và tính nhất quán

Onboarding thường đứng ở đầu app nhưng **không phải security boundary duy nhất**. Một người dùng có thể gọi deep link, tự tạo Intent trên Android, gửi URL vào app iOS hoặc khởi tạo lại Activity/ViewController bằng đường hệ thống.

### 23.1. Mọi route nhạy cảm vẫn phải kiểm tra quyền

Nếu chưa xem tour nhưng có token hợp lệ, sản phẩm có thể yêu cầu xem tour trước khi vào main theo policy. Tuy nhiên, khi đã xem tour, điều đó **không tự cấp quyền xem công việc A**. Quyền cần kiểm tra ở tầng xác thực/ủy quyền và backend, kể cả khi người dùng nhập một route đúng định dạng.

Không tạo một client-side flag **onboardingCompleted = true** rồi dùng nó để kiểm soát quyền của tài nguyên quan trọng. Flag này chỉ chứng minh trạng thái UX trong phạm vi đáng tin của nó.

### 23.2. Trường hợp đồng thời

- Hai cửa sổ cùng bấm Hoàn tất: ghi state có cơ chế chống cạnh tranh và không lùi version.
- Android Activity được tái tạo đúng khi request lưu đang chạy: không phát thêm command chỉ do UI render lại.
- iPhone nhận notification trong lúc đang ghi completion: pending route chờ kết quả và authorization.
- Offline completion local đang chờ server sync: UI phải phân biệt **completed locally** và **server acknowledged** nếu policy yêu cầu.
- Người dùng đổi account lúc onboarding đang mở: hủy/đổi owner của state và không ghi completion cho tài khoản cũ sau khi session đã thay.

### 23.3. Không tự lưu consent thành công sau network timeout

Với thỏa thuận cần server ghi nhận, timeout không chứng minh **đã chấp thuận thành công** hoặc **chắc chắn thất bại**. Hợp đồng API nên có ID yêu cầu, version và cách truy vấn trạng thái sau khi mất phản hồi. Nếu retry, dùng idempotency và đối soát; không tự bỏ ràng buộc bằng cờ local.

## 24. Ma trận kiểm thử onboarding, persistence và điều hướng

Các trường hợp sau cần được chạy với cả iOS/SwiftUI và Android/Compose hoặc với UI host tương ứng. Điều kiện khởi đầu phải được kiểm soát bằng test account, cài đặt và kho lưu được cấu hình hợp lệ.

| Mã | Điều kiện ban đầu | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| **O01 — First install** | Chưa có completion record | Mở app | Đến onboarding phiên bản bắt buộc, không vào main trái policy. |
| **O02 — Existing user** | completedVersion đáp ứng yêu cầu | Cold launch | Vào entry/auth/main phù hợp, không nháy onboarding. |
| **O03 — Bỏ dở** | Đang ở bước hai, chưa hoàn tất | Chuyển app rồi quay lại | Giữ hoặc reset progress theo policy, không tự completed. |
| **O04 — Process death** | Đã hoàn thành và lưu thành công | Để OS kết thúc tiến trình, relaunch | Không yêu cầu onboarding lại ngoài policy. |
| **O05 — Process death dở dang** | Có tiến độ nhưng chưa completed | OS kết thúc và relaunch | Không nhảy tới Main; resume bước hợp lệ nếu được hỗ trợ. |
| **O06 — Back** | Đang ở bước hai | Quay lại bước một | Completion không đổi; dữ liệu nhập giữ theo policy. |
| **O07 — Skip optional** | Bước tour tùy chọn | Bấm Bỏ qua | Chỉ bỏ phần cho phép; không tạo consent giả. |
| **O08 — Skip required** | Bước bắt buộc | Tìm cách bỏ qua | Không thể đánh dấu hoàn thành nếu chưa đáp ứng. |
| **O09 — Save error** | Không ghi được kho lưu | Bấm Hoàn tất | Hiện Retry/lỗi, không vào Main như đã thành công. |
| **O10 — Double tap** | Đang ở nút Hoàn tất | Bấm liên tiếp | Một chuyển trạng thái logic, không ghi event/consent trùng. |
| **O11 — Update version** | Đã hoàn thành v1 | Cập nhật app yêu cầu v2 | Chỉ yêu cầu nội dung mới theo policy, giữ phần đã đáp ứng. |
| **O12 — Progress migration** | progress step ID cũ không có trong flow mới | Mở app sau update | Chọn bước hợp lệ, không tự kết luận completed. |
| **O13 — Deep link cold start** | Chưa onboarding | Nhấn link công việc B khi app chưa chạy | Giữ pending, qua gate, xác thực quyền rồi mở B. |
| **O14 — Notification while in flow** | Đang ở bước hai | Nhấn notification về B | Không mở B trái gate; không mất progress cần giữ. |
| **O15 — Link expired/unauthorized** | Đã hoàn thành onboarding | Mở route B đã bị thu hồi | Fallback an toàn, không lộ dữ liệu. |
| **O16 — Permission denied** | Không cho camera/notification | Hoàn thành tour | Vẫn đúng policy; tính năng tương ứng có fallback. |
| **O17 — Permission changed** | Trước đó cho phép camera | Thu hồi trong Settings rồi quay lại | App dùng trạng thái OS mới, không tin cờ onboarding. |
| **O18 — Offline intro** | Không có mạng, tour cục bộ | Hoàn thành product tour | Có thể lưu local khi policy cho phép; không báo server acknowledged sai. |
| **O19 — Account switch** | A hoàn thành, B chưa hoàn thành | Đăng xuất A, đăng nhập B | Onboarding theo account phản ánh đúng B, không kế thừa A. |
| **O20 — Backup/restore** | App có flag local | Restore theo cấu hình thiết bị | Kết quả theo policy backup đã thiết kế, được ghi nhận. |
| **O21 — Multiwindow** | Hai scene cùng app trên iPad | Hoàn thành ở cửa sổ 1 | Cửa sổ 2 cập nhật gate theo policy, không bị push route sai. |
| **O22 — Layout/font** | Font lớn, tablet/cửa sổ hẹp | Đi qua tất cả bước | Nội dung không bị cắt, nút vẫn truy cập được. |
| **O23 — Accessibility** | VoiceOver/TalkBack bật | Next, Back, Retry, Finish | Đọc đúng bước, focus hợp lý, trạng thái lưu dễ nhận biết. |
| **O24 — Analytics** | Đã completed từ trước | Mở app nhiều lần | Không phát lại sự kiện onboarding_completed như completion mới. |
| **O25 — DataStore failure** | Android kho dữ liệu không đọc được | Cold launch | Error/Retry, không âm thầm reset thành người dùng mới. |
| **O26 — iOS save scope** | UserDefaults chứa tour theo installation | Đổi account | Không biến tour flag thành bằng chứng consent của account mới. |

### 24.1. Mục tiêu kiểm thử theo tầng

| Tầng | Điều có thể xác minh | Điều chưa đủ |
|---|---|---|
| **Unit test** | Gate reducer, version comparisons, Skip/Done invariant, route parser | Không chứng minh toàn bộ navigation/back trên thiết bị. |
| **Repository integration test** | DataStore/UserDefaults/database read/write, lỗi I/O, migration và chống ghi lùi | Không chứng minh permission OS hoặc push thực. |
| **UI test** | Nhãn nút, tiến độ, Back, focus, trạng thái Loading/Retry | Không khẳng định backend đã công nhận consent nếu không kiểm tra API. |
| **Instrumentation/device test** | Process death, nhiều Activity/scene, notification, font, offline | Một model điện thoại không đại diện mọi phiên bản OS. |
| **Backend test** | Account isolation, idempotency, authorization, consent acknowledgment | Không xác nhận UX đã dễ hiểu trên thiết bị thật. |

### 24.2. Kiểm tra progress mà không phụ thuộc thời gian thực

Đối với Android, sử dụng fake repository phát **Flow version** và test dispatcher để kiểm tra **LOADING → ONBOARDING → MAIN**. Với SwiftUI, dùng fake implementation của **OnboardingRepository** để mô phỏng load, save success/failure và kiểm tra EntryModel. Tránh dùng **Thread.sleep** hoặc chờ số giây không xác định; điều khiển trạng thái bằng dữ liệu test.

Các test nên đo chính xác **lệnh hoàn thành đã được ghi bền vững hay chưa**, không chỉ quan sát màn hình Main xuất hiện. Nếu cần kiểm tra ghi permission/consent, xác nhận qua nguồn dữ liệu phù hợp thay vì đọc một label.

## 25. Kịch bản Gherkin để nghiệm thu

~~~gherkin
Feature: Onboarding có trạng thái hoàn thành đáng tin cậy

  Scenario: Người dùng mới cần hoàn thành phiên bản bắt buộc
    Given chưa có dấu mốc hoàn thành onboarding hợp lệ
    And phiên bản bắt buộc hiện tại là 2
    When kỹ thuật viên mở FieldNotes
    Then entry gate hiển thị luồng onboarding phù hợp
    And không coi việc mở trang đầu là đã hoàn thành

  Scenario: Chỉ ghi hoàn thành sau thao tác hợp lệ
    Given kỹ thuật viên đang ở bước cuối onboarding bắt buộc
    When kỹ thuật viên chọn Hoàn tất
    And repository xác nhận ghi phiên bản 2 thành công
    Then trạng thái completedRequiredVersion là 2
    And entry gate có thể mở khu vực làm việc theo các gate tiếp theo

  Scenario: Lỗi ghi hoàn thành không được che giấu
    Given kỹ thuật viên đã đáp ứng các bước bắt buộc
    And kho lưu không thể ghi trạng thái hoàn thành
    When kỹ thuật viên bấm Hoàn tất
    Then UI vẫn cho phép sửa lỗi hoặc thử lại
    And không hiển thị Main với giả định completion đã thành công

  Scenario: Nhấn deep link khi chưa hoàn tất onboarding
    Given kỹ thuật viên chưa hoàn thành onboarding
    And có liên kết yêu cầu mở công việc B
    When người dùng nhấn liên kết và ứng dụng khởi chạy
    Then yêu cầu B được giữ có kiểm soát
    And người dùng hoàn thành các gate bắt buộc trước
    And quyền truy cập B được kiểm tra trước khi mở nội dung

  Scenario: Nâng cấp ứng dụng chỉ yêu cầu phần mới
    Given tài khoản đã hoàn thành onboarding phiên bản 1
    And bản phát hành mới yêu cầu nội dung bổ sung phiên bản 2
    When kỹ thuật viên cập nhật và mở ứng dụng
    Then hệ thống ghi nhận những phần trước vẫn hợp lệ
    And chỉ yêu cầu nội dung bổ sung theo policy
    And không tự đánh dấu phiên bản 2 trước khi đáp ứng

  Scenario: Đổi tài khoản không dùng nhầm completion
    Given tài khoản A đã hoàn thành onboarding theo account
    And tài khoản B chưa hoàn thành
    When kỹ thuật viên đổi từ A sang B trên cùng thiết bị
    Then entry gate sử dụng trạng thái của B
    And không áp dụng dấu mốc của A cho B

  Scenario: Nhận thông báo khi đang làm onboarding
    Given kỹ thuật viên đang ở bước offline-guide
    When người dùng nhấn thông báo mở công việc B
    Then tiến độ onboarding được bảo vệ theo chính sách
    And route B không vượt qua gate và authorization
    And không điều hướng lặp khi ứng dụng trở lại active
~~~

## 26. Bài thực hành: thiết kế onboarding version 2 cho FieldNotes

### 26.1. Đề bài

Đội ngũ đang phát triển **FieldNotes** cho Android và iOS. Bản trước có onboarding v1 với hai màn hình **Giới thiệu** và **Hoàn tất**. Bản mới cần thêm một bước bắt buộc **Lưu ngoại tuyến và trạng thái đồng bộ**. Có ba tình huống người dùng:

| Người dùng | Dữ liệu ban đầu | Yêu cầu |
|---|---|---|
| **A** | Chưa có completion record | Xem toàn bộ phần bắt buộc của v2 trước khi tới Main. |
| **B** | Đã hoàn thành v1, chưa học phần offline | Chỉ học phần mới theo policy, không phải xem lại mọi tour cũ. |
| **C** | Đã hoàn thành v2 | Vào Main hoặc authentication gate ngay khi trạng thái được xác minh. |

Ngoài ra, người dùng có thể **đăng nhập trên hai thiết bị**, đổi tài khoản trên máy dùng chung, nhấn notification mở công việc B trong lúc onboarding, mất mạng hoặc bị hệ điều hành kết thúc tiến trình giữa bước. Ứng dụng có quyền camera và notification, nhưng hai quyền này chỉ được xin khi người dùng thực hiện tính năng phù hợp. Mọi bản nháp đã báo lưu thành công phải nằm ở nguồn lưu bền vững, độc lập với bước onboarding.

**Dữ kiện giả định:** product tour theo installation, nhưng nếu tổ chức yêu cầu xác nhận nội dung nghiệp vụ có giá trị theo account thì hệ thống phải bổ sung bản ghi riêng. Không có yêu cầu pháp lý cụ thể hoặc con số thống kê thật được cung cấp trong đề bài.

### 26.2. Nhiệm vụ của người học

1. Vẽ **sơ đồ các gate** từ cold launch đến onboarding, authentication và Main, bao gồm nhánh Loading/Error.
2. Vẽ **state machine** với InProgress, Completing và Completed; viết ít nhất năm invariants.
3. Chọn mô hình lưu có **completedRequiredVersion** và **inProgressStepID**; giải thích ownership và migration từ v1 lên v2.
4. Mô tả Skip, Back, Next, Hoàn tất và Retry; phân biệt bước tùy chọn với bước bắt buộc.
5. Viết **SwiftUI demo @AppStorage** cho tour cục bộ; nêu giới hạn với account-scoped và consent.
6. Viết **OnboardingStore bằng DataStore** ở Android, trình bày Flow đọc và edit cập nhật version nguyên tử.
7. Dựng **Compose entry gate** bằng ViewModel/StateFlow, tránh hiển thị onboarding nhấp nháy trước khi nạp xong.
8. Thiết kế một **pending route** khi notification yêu cầu mở công việc B, kèm expiry và kiểm tra authorization.
9. Nêu hành vi khi **mất mạng, process death, lỗi I/O và người dùng nhấn Hoàn tất hai lần**.
10. Đề xuất **tám test case** có đủ first install, existing user, v1 upgrade, save error, deep link, account switch, permission denied và accessibility.
11. Xác định sự kiện analytics nào chỉ được phát sau khi ghi trạng thái hoàn thành thành công; loại dữ liệu nhạy cảm nào không được đưa vào log.
12. Giải thích khi nào product tour vẫn là installation-scoped, và khi nào cần chuyển sang account-scoped theo yêu cầu tổ chức.

### 26.3. Hướng tự đối chiếu

Bài làm đạt yêu cầu khi:

- Không nhầm **completed onboarding** với **đã đăng nhập, đã cấp quyền hay đã đồng ý điều khoản**.
- Có Loading/Error trong entry gate, không để false mặc định khiến người dùng cũ thấy tour nháy qua.
- Dấu mốc được lưu chỉ sau **hành động hợp lệ và ghi thành công**.
- Tiến độ là step ID/version hợp lệ, không phải chỉ số để mặc định vượt bước mới.
- Route từ notification không bỏ qua gate hoặc quyền truy cập, và không tạo route lặp.
- UI đã báo completed thì sau process death vẫn có nguồn bền vững để khôi phục.
- Người dùng A/B/C nhận đúng nội dung; account-scoped state không rò giữa tài khoản.
- Không phụ thuộc việc có mạng để đọc product tour cục bộ, nhưng không báo server acknowledged khi chưa được xác nhận.
- Có đường lỗi/retry và test thực tế với VoiceOver/TalkBack, màn hình nhỏ, chữ lớn.
- DataStore/@AppStorage được dùng cho mục đích phù hợp, không làm kho token hoặc consent quan trọng theo cách thiếu kiểm chứng.

## 27. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng **isFirstLaunch** thay completion thật | Người dùng đã xem bước đầu bị coi hoàn tất hoặc bắt xem lại sai | Dùng state machine + completed version. |
| Đặt **completed=true** trong onAppear/onCreate | Mở trang cuối đã được tính là hoàn tất | Chỉ đánh dấu sau hành động đúng và ghi thành công. |
| Dùng **@State/remember** làm completion bền vững | Relaunch có thể hiển thị onboarding lại | Lưu vào kho phù hợp và đọc qua gate. |
| Mặc định false trước khi đọc DataStore | Flicker và navigation/analytics sai | Loading state riêng trước khi quyết định. |
| Không xử lý lỗi đọc/ghi | User mắc ở splash hoặc được vào Main không đúng | Error/Retry, không tự completed. |
| Dùng một cờ cho tour, auth và consent | Bỏ qua kiểm tra quyền, rủi ro pháp lý | Tách trạng thái và owner. |
| Skip tự đánh dấu consent | Người dùng không đồng ý thật | Skip chỉ phần được phép, consent có quy trình riêng. |
| Nhấn Xong hai lần gửi nhiều request | Duplicated acknowledgment/event | Trạng thái Completing, transaction và idempotency. |
| Dùng step index qua bản update | Nhảy qua bước bắt buộc mới | Step ID và version/migration. |
| Update app là reset toàn tour | Làm phiền người dùng cũ | Chỉ yêu cầu phần mới phù hợp. |
| Đổi account không xóa/cache lại gate | B thừa hưởng completion hoặc quyền của A | Dùng state theo account và reset chủ sở hữu đúng. |
| Onboarding local boolean được dùng làm quyền backend | Có thể mở nội dung không được phép | Authorization độc lập ở nguồn tin cậy. |
| Route từ push tự navigate khi app chưa sẵn sàng | Cold launch mất route hoặc crash | Pending route + gate + authorization. |
| Hoàn tất bằng callback màn hình vào background | Có thể không chạy trước process death | Ghi ngay trong command Hoàn tất. |
| Camera denied bị coi chưa onboarding | Lặp prompt, chặn tính năng không liên quan | Đọc permission OS, cấp quyền theo ngữ cảnh. |
| Root Main được push lên onboarding stack | Back về tour đã hoàn thành | Thay root hoặc dọn back stack hợp lệ. |
| Chia sẻ một navigation path giữa mọi window | iPad cửa sổ khác chuyển màn hình không mong muốn | Điều hướng theo scene, state completion theo scope tương ứng. |
| Logging toàn bộ dữ liệu notification/account | Lộ thông tin riêng tư | Thu tối thiểu thông tin chẩn đoán không nhạy cảm. |

## 28. Tài liệu tham khảo và kết luận

### 28.1. Tài liệu nền tảng

- [Apple — SwiftUI AppStorage](https://developer.apple.com/documentation/swiftui/appstorage): liên kết preference và state cho giá trị cục bộ đơn giản.
- [Apple — SwiftUI State](https://developer.apple.com/documentation/swiftui/state): lifetime của state trong view.
- [Apple — NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack): điều hướng theo phân cấp/đích.
- [Apple — UserDefaults](https://developer.apple.com/documentation/foundation/userdefaults): giới hạn và semantics của preferences.
- [Apple — ScenePhase](https://developer.apple.com/documentation/swiftui/scenephase): vòng đời scene trên SwiftUI.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): lưu cấu hình nhỏ dạng Flow và transaction.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): rememberSaveable, hoisting và state.
- [Android Developers — Navigation in Compose](https://developer.android.com/develop/ui/compose/navigation): tổ chức destination, back stack và deep link.
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): quan sát trạng thái theo lifecycle.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): tách data layer, UI layer và nguồn sự thật.

Các API và khuyến nghị có thể thay đổi theo phiên bản iOS/Android và thư viện. Khi triển khai trên thiết bị thật, kiểm tra chính xác **availability, minSdk, deployment target, SDK behavior, backup policy và phiên bản dữ liệu lưu**.

### 28.2. Kết luận

**Thiết kế onboarding đáng tin cậy là thiết kế một quá trình chuyển trạng thái có điều kiện và có thể khôi phục.** Người dùng chưa bắt đầu, đang thực hiện và đã hoàn tất phải được phân biệt rõ; tiến độ đang dở không tương đương completion; một lần xem màn hình cuối không thay thế thao tác xác nhận và ghi bền vững. Hãy tách product onboarding khỏi đăng nhập, phân quyền, permission và consent; quản lý dấu mốc theo **phiên bản và chủ thể**; dùng **entry gate có Loading/Error** trước khi chọn root; bảo vệ pending route từ deep link/thông báo; và kiểm tra process death, offline, account switch, migration cùng accessibility. Với iOS có thể bắt đầu từ **@AppStorage** cho tour đơn giản, còn Android có thể dùng **DataStore + StateFlow + Compose**, nhưng những dữ liệu bắt buộc hoặc theo tài khoản cần repository/authorization đáng tin cậy. Nhờ đó, onboarding trở thành phần nhất quán của kiến trúc điều hướng và trạng thái, thay vì một chuỗi màn hình chỉ chạy đúng trong lần cài ứng dụng đầu tiên.
