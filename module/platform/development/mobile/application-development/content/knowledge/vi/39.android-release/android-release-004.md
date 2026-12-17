# Chuẩn bị trang ứng dụng, ảnh chụp và nội dung mô tả

## 1. Trang Google Play là một phần của sản phẩm, không chỉ là ảnh quảng cáo

Một ứng dụng Android có thể biên dịch thành Android App Bundle (AAB), ký bằng khóa upload hợp lệ và vượt kiểm thử, nhưng vẫn bị Google Play yêu cầu chỉnh sửa hoặc từ chối vì **trang ứng dụng mô tả tính năng không có thật, ảnh chụp lộ dữ liệu người dùng, hình không đúng quy cách hoặc nội dung không nhất quán với chính sách quyền riêng tư**. Trang ứng dụng cũng là nơi người dùng quyết định họ có hiểu đúng mục đích, giới hạn và giá trị của ứng dụng hay không.

Bài **“Chuẩn bị trang ứng dụng, ảnh chụp và nội dung mô tả”** thuộc chương **Phát hành Android**, module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module là thiết kế, kiểm thử và phát hành Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá lựa chọn đa nền tảng. Chủ đề của bài này là **store listing Android trên Google Play**: câu chữ, đồ họa, ảnh màn hình, địa phương hóa, khai báo tính năng, quyền riêng tư, kiểm tra chất lượng và quản trị thay đổi. iOS/App Store có bộ quy định riêng; không sử dụng kích thước ảnh Google Play để kết luận cho App Store.

Ví dụ xuyên suốt: **Sổ tay hiện trường**, ứng dụng giả định cho nhân viên kiểm tra công trình. Bản `REL-42` hỗ trợ ghi chú, chụp ảnh, lưu bản nháp ngoại tuyến và đồng bộ khi có kết nối; vị trí chỉ được lấy khi người dùng cấp quyền và mở tác vụ phù hợp. Một tính năng tổng hợp báo cáo bằng AI **chưa được phát hành**. Nhóm dự định xuất bản trang tiếng Việt và tiếng Anh. Đây là fixture học tập, **không phải ứng dụng hay tài khoản Google Play đã được xác minh**. `SPECIAL_NOTE` được giao rỗng; không có `PRACTICE_CONTEXT` riêng.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Xác định các trường **app name, short description, full description**, icon, feature graphic, screenshots và video; phân biệt phần bắt buộc với khuyến nghị.
2. Viết mô tả **trung thực, rõ mục đích, đúng phiên bản**, phân biệt tính năng đã phát hành, tính năng có điều kiện, tính năng đang nghiên cứu và giới hạn offline/background.
3. Thiết kế bộ ảnh chụp phản ánh **UI thực tế, dữ liệu giả an toàn, luồng sử dụng có giá trị**, phù hợp tỉ lệ/kích thước, không gây hiểu lầm.
4. Kiểm icon/feature graphic và quy tắc cấm spam keyword, xếp hạng giả, khuyến mại sai, trademark không có quyền và CTA không phù hợp.
5. Chuẩn bị **Việt/Anh** với bản địa hóa không chỉ văn bản mà cả ảnh, alt text, đơn vị, thời gian, chữ dài và trải nghiệm app.
6. Phân biệt **main store listing**, custom store listings, store listing experiments, release notes, Data safety và khai báo app content.
7. Tạo ma trận traceability **claim → tính năng trong build → ảnh/chứng cứ → kịch bản kiểm thử → chủ sở hữu phê duyệt**.
8. Xây quy trình kiểm độ dài, kích thước, quyền sử dụng hình ảnh, privacy leakage, asset version và reviewer handoff.
9. Thiết kế phép đo listing performance đúng mẫu số, tránh khẳng định nhân quả từ các nhóm người dùng không tương đương.
10. Viết kế hoạch phát hành nội dung có rollback/chỉnh sửa, phát hiện drift khi ứng dụng thay đổi và kiểm tình trạng Google Play review.

### 1.2. Ký hiệu giả định

| Nhãn | Nghĩa |
|---|---|
| `APP-101` | Sổ tay hiện trường, application ID giả `com.example.fieldnotes`. |
| `REL-42` | Candidate release có ghi chú, chụp ảnh, bản nháp offline, đồng bộ trở lại. |
| `FEATURE-101` | Ghi chú và đính ảnh hiện trường. |
| `FEATURE-102` | Lưu nháp khi mất mạng, đồng bộ sau khi có kết nối và điều kiện OS cho phép. |
| `FEATURE-103` | Đính vị trí theo quyền người dùng khi tính năng yêu cầu. |
| `FEATURE-999` | AI tự tạo báo cáo, **chưa có trong REL-42**. |
| `DRAFT-101` | Nháp offline của user A, chỉ dùng dữ liệu tổng hợp giả. |
| `SS-01`–`SS-08` | Tám vị trí trong storyboard bộ ảnh điện thoại, **không bắt buộc phải dùng cả tám**. |
| `LIST-vi`/`LIST-en` | Phiên bản nội dung listing tiếng Việt/tiếng Anh. |
| `ASSET-REV-03` | Số revision giả của bộ creative đã duyệt. |

Các tên, tài khoản, tính năng và số liệu trong bài là dữ kiện luyện tập, không ám chỉ đã tạo/công bố một trang Google Play thật.

## 2. Nắm đúng cấu trúc Play Console trước khi thiết kế nội dung

### 2.1. Trang ứng dụng, bản ứng dụng và phát hành là ba đối tượng

~~~mermaid
flowchart TD
  P[Android product APP-101] --> STORE[Store presence / Store listings]
  P --> CONTENT[App content / policy declarations]
  P --> RELEASE[Test and release / signed AAB tracks]
  STORE --> COPY[Name and short/full descriptions]
  STORE --> VISUAL[Icon, feature graphic, screenshots, optional video]
  STORE --> LOCALE[Languages and optional custom store listings]
  CONTENT --> POLICY[Privacy policy, Data safety, ads, rating, audience]
  RELEASE --> BUILD[REL-42 signed app bundle and runtime features]
  COPY --> VERIFY[Claim-to-build consistency gate]
  VISUAL --> VERIFY
  POLICY --> VERIFY
  BUILD --> VERIFY
~~~

Theo [Play Console Help — Create and set up your app](https://support.google.com/googleplay/android-developer/answer/9859152), listing được quản lý trong **Grow users → Store presence → Store listings**; đường dẫn UI có thể đổi. Metadata và creative không thay thế **signed AAB**, và ngược lại một AAB ký đúng không tự làm listing chính xác.

### 2.2. Listing được chia sẻ giữa các tracks

Theo tài liệu Google Play, main store listing có thể hiển thị trên nhiều tracks, kể cả testing tracks. **Đừng giả rằng ảnh chụp mới tải lên chỉ hiển thị với internal testers**. Nếu bản production hiện tại chưa có FEATURE-999 nhưng listing quảng cáo FEATURE-999 vì QA test branch đã có, người dùng public có thể nhận kỳ vọng sai. Quản lý nội dung theo **tính năng thật đang khả dụng với đối tượng nhìn thấy listing**, không chỉ theo nhánh code mới nhất.

### 2.3. Những thứ không được gộp vào một trường

| Thành phần | Vai trò chính | Không thay thế được |
|---|---|---|
| App name | Nhận diện app/brand trong Google Play. | Package/application ID của APK. |
| Short description | Tóm tắt giá trị đầu tiên người dùng nhìn thấy. | Mô tả đầy đủ, hướng dẫn riêng tư. |
| Full description | Nêu đối tượng, tính năng, lợi ích, điều kiện và giới hạn. | Privacy policy hoặc khai báo Data safety. |
| Screenshots | Chứng minh trải nghiệm bằng giao diện thật. | Build QA hoặc ảnh quảng cáo không phản ánh UI. |
| Feature graphic | Đồ họa giới thiệu hiển thị ở các bề mặt Google Play. | Launcher icon, screenshot hay video. |
| Preview video | Trình bày trải nghiệm nếu lựa chọn dùng. | Video quảng cáo không liên quan hoặc màn tính năng chưa có. |
| Release notes | Điều gì thay đổi ở phiên bản vừa phát hành. | Mô tả tổng thể ứng dụng. |
| Data safety, audience, ads, rating | Khai báo tuân thủ chính sách/thu thập dữ liệu. | Copy marketing khẳng định “không thu thập dữ liệu”. |

### 2.4. Nguồn sự thật phải xuất phát từ build

Với REL-42, chỉ công bố claim về camera, offline và location khi build **thực sự chứa capability, UI tương ứng và quyền truy cập đúng**. Release manager phải có bản kê claim kèm build/feature flag/OS scope, tránh một team marketing viết theo roadmap năm sau còn QA kiểm bản hiện tại.

## 3. Từ nhu cầu người dùng tới lời hứa có thể kiểm chứng

### 3.1. Xác định đối tượng và tình huống

Ứng dụng Sổ tay hiện trường dành cho nhân viên ghi nhận hạng mục, ảnh và ghi chú tại công trường, đôi khi mất kết nối. Từ đó xác định ba tình huống hữu ích: **tạo ghi chú có ảnh**, **lưu nháp khi offline**, **tiếp tục đồng bộ khi kết nối trở lại**. Nội dung listing chỉ nên nói những điều **khách hàng kiểm được** sau khi cài, không kể toàn bộ nội bộ dùng WorkManager, SQLite/Room hoặc background task scheduler.

### 3.2. Claim phải có điều kiện khi nền tảng hạn chế

| Claim dễ bị hiểu sai | Viết an toàn hơn khi đã kiểm được hành vi |
|---|---|
| “Đồng bộ ngay lập tức dù điện thoại đã tắt.” | “Nháp được lưu trên thiết bị và có thể đồng bộ khi kết nối trở lại.” |
| “GPS chính xác tuyệt đối.” | “Có thể đính vị trí theo quyền và độ chính xác được thiết bị cho phép.” |
| “Ảnh luôn được lưu vĩnh viễn.” | “Lưu bản nháp để tiếp tục hoàn thiện; kiểm chính sách lưu trữ và sao lưu.” |
| “AI tạo báo cáo trong một chạm.” | **Không đưa vào** khi FEATURE-999 chưa có trong REL-42. |
| “Không dùng dữ liệu cá nhân.” | Chỉ công bố nếu đã xác minh đúng theo toàn bộ data flow và Data safety. |
| “Ứng dụng hoạt động trên mọi điện thoại Android.” | Chỉ tuyên bố trong phạm vi OS/device hỗ trợ đã kiểm. |

Nói “có thể” không phải giấy phép viết tính năng giả: chỉ viết khi feature thực hỗ trợ và xác định điều kiện nếu ảnh hưởng trải nghiệm. **Quyền riêng tư và chính sách dữ liệu phải nhất quán** với cách app/SDK thực thu thập, chia sẻ, mã hóa, lưu và xóa thông tin.

### 3.3. Claim ledger

~~~yaml
release: REL-42
claims:
  - id: CL-01
    text: "Ghi chú kèm ảnh tại hiện trường"
    feature: FEATURE-101
    state: shipped
    evidence: "QA-SCREEN-CAPTURE-01"
    screenshot: SS-02
    owner: mobile-product
  - id: CL-02
    text: "Lưu nháp ngoại tuyến"
    feature: FEATURE-102
    state: shipped-with-conditions
    evidence: "OFFLINE-DRAFT-INTEGRITY-TEST"
    screenshot: SS-03
    owner: sync-team
  - id: CL-03
    text: "Tự tạo báo cáo bằng AI"
    feature: FEATURE-999
    state: not-shipped
    allowedInListing: false
    owner: product
~~~

Đây là file **minh họa trong bài**, không được tạo cạnh repository thật. Tên `QA-SCREEN-CAPTURE-01` chỉ là evidence placeholder dùng làm bài tập; không có test nào đã chạy. Trong thực tế có thể lưu ledger ở release ticket/content system, gắn phiên bản và approvals.

### 3.4. Luồng phê duyệt claim

Product đề xuất giá trị → Android engineer xác nhận feature/permission/OS scope → QA xác nhận UI/conditions → privacy/security đối chiếu data practices → localization reviewer kiểm diễn đạt → release owner duyệt listing revision. Mỗi bên phê duyệt phần chuyên môn, không đòi designer tự kiểm scheduling Doze hay engineer tự quyết định quyền sử dụng ảnh khách hàng.

## 4. Giới hạn ký tự và quy cách nội dung cơ bản

Google Play Help hiện nêu:

| Trường | Giới hạn | Nội dung nên ưu tiên |
|---|---:|---|
| **App name** | **30 ký tự** | Tên/brand ngắn, đủ phân biệt, không keyword stuffing. |
| **Short description** | **80 ký tự** | Chức năng/lợi ích cốt lõi, câu tự nhiên, dễ hiểu trên màn nhỏ. |
| **Full description** | **4.000 ký tự** | Đối tượng, tác vụ chính, điều kiện sử dụng, điểm khác biệt thực tế. |

Nguồn: [Create and set up your app](https://support.google.com/googleplay/android-developer/answer/9859152) và [Add preview assets](https://support.google.com/googleplay/android-developer/answer/9866151). Giới hạn áp dụng với ký tự full-width/half-width; khi dùng tiếng Việt có dấu, emoji/combining characters và nhiều loại Unicode, **bộ đếm của Play Console là nơi xác nhận cuối cùng**, không suy chỉ bằng byte UTF-8.

### 4.1. Nguyên tắc vượt lên giới hạn kỹ thuật

Đủ số ký tự không có nghĩa đã đạt policy. Google Play không chấp nhận metadata sai lệch, lặp từ khóa để thao túng tìm kiếm, giả xếp hạng/giải thưởng, CTA kiểu “cài ngay”, biểu tượng không liên quan hoặc định dạng gây hiểu nhầm. Ngay cả một đoạn dưới 80 ký tự vẫn có thể bị chặn nếu nói tính năng chưa phát hành.

### 4.2. Không nhầm ngôn ngữ mặc định và thị trường phân phối

App có thể có default language, bản vi-VN/en-US và người dùng ở nhiều quốc gia. Ngôn ngữ listing có thể theo preference/Play fallback; **quốc gia phân phối, bản dịch và custom listing targeting là các lựa chọn riêng**. Không mặc định cứ ở Việt Nam mọi người sẽ thấy bản tiếng Việt nếu chưa cấu hình/tương thích ngôn ngữ.

### 4.3. Bản mô tả là phần nội dung cần quản trị revision

Ghi `LIST-vi-r3`, `LIST-en-r2` và `ASSET-REV-03` với build/claim ledger, owner, ngày duyệt và nơi đăng. Tránh team sửa một câu ở Play Console mà release ticket không biết, khiến QA dùng ảnh của bản mới và metadata của bản cũ.
## 5. Đặt tên ứng dụng: rõ brand, đúng sản phẩm, không lợi dụng tìm kiếm

### 5.1. Tên hiển thị khác package name

**“Sổ tay hiện trường”** là app name mẫu, còn `com.example.fieldnotes` là application ID trong Android packaging. Đổi tên hiển thị trên Play không tự đổi application ID; đổi application ID có thể làm app mới chứ không phải bản cập nhật. Tên nên gắn sản phẩm/mục đích người dùng, tránh dài 30 ký tự đầy từ khóa, app ranking hoặc trademark bên thứ ba.

### 5.2. Bộ kiểm tên

| Tiêu chí | Câu hỏi |
|---|---|
| Nhận diện | Người dùng có hiểu đây là app ghi nhận hiện trường không? |
| Pháp lý | Tên/logo có dùng nhãn hiệu người khác không được phép? |
| Kỹ thuật | Trong giới hạn 30 ký tự và render không vỡ trên thiết bị nhỏ? |
| Khác biệt | Có bị lẫn với sản phẩm chính thức của một cơ quan/brand khác? |
| Nhất quán | Khớp biểu tượng, tên trong launcher/onboarding/website hỗ trợ? |
| Địa phương hóa | Bản dịch tiếng Anh nếu dùng có giữ cùng brand và ý nghĩa không? |
| Policy | Không chứa “#1”, “Tốt nhất”, ưu đãi giá, emoji/trùng keyword gây hiểu lầm? |

Không đăng tên **“SỔ TAY HIỆN TRƯỜNG SỐ 1 2026!!!”** để tìm kiếm nổi bật; chứa cả overclaim/xếp hạng và dấu câu giật gân không phù hợp chính sách metadata. Với name dài hợp lệ nhưng bị truncate ở card tìm kiếm, thử xem trên điện thoại/tablet thực; **giới hạn ký tự là cổng kỹ thuật, khả năng đọc là cổng UX**.

### 5.3. Thông điệp nhất quán

Đừng để Play ghi **“Sổ tay hiện trường”**, app launcher ghi “Field AI Pro” và website hỗ trợ ghi “Inspection 360” nếu ba tên không có quan hệ được giải thích. Sự bất nhất gây khó cho user tìm support, nghi giả mạo và phản hồi tiêu cực, dù store vẫn cho phép lưu tên.

## 6. Mô tả ngắn: một câu nói rõ lợi ích có thể sử dụng ngay

### 6.1. Công thức hữu ích

Một dạng viết đơn giản là **động từ + việc người dùng làm + lợi ích/điều kiện có thật**. Ví dụ:

> Ghi chú hiện trường kèm ảnh, lưu nháp offline và đồng bộ khi có mạng

Chuỗi trên có **68 ký tự Unicode code point** trong fixture (đã đếm khi soạn; Play Console vẫn là nguồn kiểm cuối) và ngắn hơn giới hạn 80. Nó không hứa background đồng bộ tức thì, không nêu tính năng AI chưa có. Có thể thay từ “offline” thành “khi mất mạng” để phù hợp độc giả, nhưng vẫn cần đúng semantics.

### 6.2. Dùng một tiêu chí, không liệt kê mọi tính năng

Mô tả ngắn không nên như danh sách thô “camera, gps, video, tài liệu, AI, ghi chú, cloud, chat, thống kê, free”. Người đọc cần nhanh chóng xác nhận app giúp **làm gì**, không phải học cấu trúc module. Short description có thể hiện ở vị trí khác ngoài detail page, nên nếu chỉ nhìn một dòng vẫn phải có nghĩa.

### 6.3. Phân tích một bản vi phạm

> ỨNG DỤNG TỐT NHẤT #1!! Tải ngay để xem AI tạo báo cáo tức thì

Chuỗi này **chỉ 61 ký tự** nhưng sai vì overclaim xếp hạng, CTA, in hoa/biểu tượng giật gân và FEATURE-999 chưa có trong REL-42. Đây là ví dụ **cố tình sai**, tuyệt đối không đem làm copy thật. Sửa bằng cách viết lợi ích sử dụng đã có, có người kiểm chứng.

### 6.4. Khi nào dùng từ “miễn phí”, “an toàn” hay “tự động”?

- “Miễn phí” có thể thay đổi theo tính năng/mua trong app/plan và còn bị chính sách về nội dung quảng bá chi phối; không chèn như badge/CTA khi Play cấm.
- “Bảo mật tuyệt đối” là claim gần như không thể chứng minh; có thể mô tả controls đã kiểm, nhưng không thay Data safety.
- “Tự động đồng bộ” có thể đúng khi app lên lịch theo OS; không có nghĩa hoạt động tức thì trong Doze, khi bị force-stop, mạng tắt hay trước unlock.
- “Lưu offline” chỉ đúng với những dữ liệu thực giữ bền; ảnh lưu ở cache có thể bị hệ thống xóa thì không được hứa ảnh giữ bền như nháp.

### 6.5. Bộ copy mẫu hai ngôn ngữ

| Ngôn ngữ | Short description | Độ dài code point trong ví dụ |
|---|---|---:|
| `vi` | Ghi chú hiện trường kèm ảnh, lưu nháp offline và đồng bộ khi có mạng | 68 |
| `en-US` | Capture field notes with photos, save offline drafts and sync when online | 73 |

Độ dài là kiểm sơ bộ trên đúng chuỗi hiển thị; reviewer phải **copy/paste vào Play Console** và đọc ngữ pháp/typography từng locale. “Offline draft” chưa đồng nghĩa tất cả tệp đính kèm đã được đồng bộ hay sẵn sàng ở mọi thiết bị.
## 7. Mô tả đầy đủ: giúp người đọc hiểu công việc, không viết tài liệu SDK

### 7.1. Kết cấu theo câu hỏi người dùng

Một full description tốt có thể có bốn đoạn:

1. **Ứng dụng dành cho ai?** Người kiểm tra hiện trường cần ghi nhận ghi chú và ảnh.
2. **Làm những việc gì?** Tạo ghi chú, đính ảnh, lưu nháp và đồng bộ khi có điều kiện.
3. **Điều gì xảy ra khi mất mạng/không cấp quyền?** Nháp vẫn có thể được lưu trong phạm vi app, vị trí là tùy chọn theo quyền.
4. **Người dùng cần biết điều kiện nào?** Đăng nhập/tài khoản nếu app yêu cầu, hạn chế offline và kênh hỗ trợ.

Không phải đoạn nào cũng cần keyword. **Full description tối đa 4.000 ký tự, nhưng không có yêu cầu lấp đầy 4.000**; độ dài nên vừa đủ cho user quyết định đúng.

### 7.2. Bản mô tả đầy đủ mẫu để học cách viết

~~~text
Sổ tay hiện trường giúp nhân viên kiểm tra công trình ghi lại các hạng mục,
chụp ảnh minh họa và hoàn thiện ghi chú trong một quy trình rõ ràng.

Những việc có thể thực hiện:
- Tạo ghi chú cho từng hạng mục, kèm mô tả và ảnh chụp.
- Lưu bản nháp trên thiết bị khi chưa có kết nối mạng.
- Tiếp tục đồng bộ dữ liệu khi kết nối được khôi phục và ứng dụng có điều kiện thực hiện.
- Đính vị trí khi bạn chọn tính năng và cấp quyền phù hợp.

Một số chức năng cần đăng nhập, kết nối Internet hoặc quyền truy cập
của thiết bị. Hãy kiểm tra trạng thái đồng bộ trước khi xóa hoặc chuyển dữ
liệu quan trọng. Nếu bạn không cấp quyền vị trí, bạn vẫn có thể sử dụng
các chức năng ghi chú không cần vị trí.

Liên hệ kênh hỗ trợ được hiển thị trên trang ứng dụng khi cần trợ giúp.
~~~

Đây là bản **nháp minh họa, không có dữ liệu tài khoản thực**. Dấu đầu dòng hoặc định dạng phải được kiểm trong Play Console và theo metadata policy. Nếu app thực tế bắt buộc vị trí mới tạo được ghi chú, câu “vẫn có thể dùng chức năng không cần vị trí” cần sửa theo bản đã QA; không cố ghi theo lời hay khi hành vi sai.

### 7.3. Mô tả hành vi offline chính xác

Với Android, **mất mạng ≠ đóng app ≠ hệ điều hành trì hoãn background work ≠ user force-stop**. Vì vậy phải phân biệt “lưu nháp ngoại tuyến” (có thể kiểm bằng DB/file bền) với “đồng bộ ngay cả khi khóa màn hình” (phụ thuộc WorkManager, network/battery restrictions, permissions, thời điểm hệ điều hành cho phép). Đừng quảng cáo “hoạt động 24/7 không cần Internet” nếu ảnh chỉ được upload khi online.

### 7.4. Sự thật của một tính năng có điều kiện

Nếu FEATURE-103 cần foreground location permission, nói **“có thể đính vị trí khi cho phép”**; không nói “luôn theo dõi GPS”. Nếu có role-based access, đừng chụp các menu dành riêng quản trị viên rồi mô tả như mọi tài khoản sẽ thấy. Nếu sản phẩm có paid features, phân biệt capabilities trong plan được mô tả theo policy và các khai báo In-app purchases.

### 7.5. Không trộn release notes vào mô tả tổng thể

Mô tả đầy đủ diễn giải giá trị dài hạn, còn **“Có gì mới”** là thay đổi theo release (ví dụ “Cải thiện xử lý đồng bộ nháp khi mạng gián đoạn”). Đừng thay toàn bộ full description bằng nhật ký commit, số versionCode hoặc chuỗi lỗi kỹ thuật không dành cho người dùng. Cả hai vẫn phải khớp với bản phân phối công khai.

## 8. Kỹ thuật viết copy rõ ràng và tuân thủ chính sách metadata

### 8.1. Bốn kiểu câu phải được kiểm đặc biệt

| Kiểu | Ví dụ chưa đạt | Vì sao |
|---|---|---|
| Tuyên bố xếp hạng | “Ứng dụng #1 cho mọi công trình!” | Không có căn cứ, metadata policy hạn chế ranking claim. |
| Đảm bảo phi thực tế | “Không bao giờ mất dữ liệu hoặc lỗi đồng bộ.” | Không chứng minh được trên mọi điều kiện. |
| Tính năng chưa phát hành | “AI tự động viết báo cáo không cần chỉnh sửa.” | FEATURE-999 chưa có trong REL-42. |
| CTA/keyword nhồi | “Tải ngay!!! camera GPS offline tốt nhất miễn phí…” | Nội dung kém liên quan, giật gân, có thể vi phạm policy. |

### 8.2. Lập quy tắc chứng cứ cho từng từ mang tính tuyệt đối

Những từ như **“luôn”, “tất cả”, “tức thì”, “không bao giờ”, “chính xác 100%”, “bảo mật tuyệt đối”** cần bị đánh dấu khi review. Không có nghĩa chúng bị cấm tuyệt đối trong mọi ngữ cảnh, nhưng phải có proof phù hợp; trong thực tế product thông thường nên thay bằng mô tả chức năng/điều kiện có thể kiểm.

### 8.3. Chính sách về hình ảnh, thương hiệu và lời chứng thực

Không dùng logo Google Play, badge xếp hạng, thương hiệu doanh nghiệp khác, hình người nổi tiếng, đánh giá khách hàng ẩn danh hoặc testimonial bịa đặt. Google Play cấm metadata không phù hợp, gây hiểu nhầm và dùng brand/logo không được phép. Xem [Metadata policy](https://support.google.com/googleplay/android-developer/answer/9898842) và [Best practices for your store listing](https://support.google.com/googleplay/android-developer/answer/13393723).

### 8.4. Phân biệt lỗi copy với lỗi product

Nếu ảnh tuyên bố có “Chế độ đo GPS nền” mà app thực tế chưa có, không phải lúc nào chỉ cần sửa câu. Có thể product đã tự phát hành thiếu một cam kết thiết yếu đã được quảng bá qua ads/website; cần thống nhất marketing, QA, policy và support. Lỗi trong listing có thể là triệu chứng **claim governance** chưa có source of truth.

## 9. Bộ preview assets: chuẩn kỹ thuật bắt buộc và khuyến nghị

Theo [Play Console Help — Add preview assets to showcase your app](https://support.google.com/googleplay/android-developer/answer/9866151), bộ creative cơ bản gồm icon, feature graphic và screenshots; video là lựa chọn thêm.

| Loại | Yêu cầu hiện được Google Play Help nêu | Ghi chú |
|---|---|---|
| **Google Play app icon** | **512 × 512 px**, PNG **32-bit có alpha**, tối đa **1.024 KB**. | Khác launcher icon/adaptive icon trong APK. |
| **Feature graphic** | **1.024 × 500 px**, JPEG hoặc PNG 24-bit **không alpha**. | Hiển thị ở nhiều bề mặt và làm cover video nếu có. |
| **Phone screenshots** | **2–8 ảnh**; PNG hoặc JPEG, tối đa **8 MB/ảnh**, mỗi chiều **320–3.840 px**. | Chính sách screenshot còn có yêu cầu tỷ lệ chiều và nội dung. |
| **Screenshot chung** | Ảnh JPEG hoặc PNG 24-bit không alpha; cạnh nhỏ nhất 320, lớn nhất 3.840; tỷ lệ dài/ngắn **không quá 2,3** theo mục screenshot chung. | Đọc mục device-specific của chính trang nguồn nếu khác. |
| **Screenshot dùng cho những bề mặt đề xuất lớn (app)** | Khuyến nghị **ít nhất 4 ảnh** có kích thước tối thiểu **1.080 px** và tỉ lệ 9:16 portrait hoặc 16:9 landscape theo khuyến nghị. | Đây là điều kiện cho một số hình thức quảng bá, **không** là số ảnh tối thiểu toàn listing. |
| **Preview video** | YouTube URL phù hợp; public/unlisted, embeddable, không age restricted, tránh ads/monetization. | Không bắt buộc cho app thông thường. |

**Chú ý phiên bản và phân loại:** Google Play Help còn có yêu cầu riêng cho tablet, foldable, Wear OS, TV, Automotive và XR. Không lấy thông số điện thoại làm tiêu chuẩn mọi dạng thiết bị. Khi publish, **bề mặt Play Console và tài liệu cùng ngày** là nơi kiểm cuối; specs và điều kiện đề xuất có thể cập nhật.

### 9.1. “Bắt buộc” và “rất khuyến nghị” khác nhau

- Bắt buộc: đúng định dạng/kích thước, không vi phạm metadata/policy, số lượng tối thiểu phù hợp loại thiết bị app phân phối.
- Rất khuyến nghị: ảnh đầu nêu trải nghiệm rõ, ít chữ, UI chiếm phần lớn, bốn ảnh hi-res cho vị trí đề xuất, alt text rõ, hình phù hợp từng thiết bị.
- Không nên báo **policy violation** chỉ vì không đạt một lời khuyên tối ưu hóa marketing; nhưng vẫn nên ghi **quality improvement**.

### 9.2. Ảnh tĩnh không thay file đích

Không “khắc phục” screenshot không đạt ratio bằng cách kéo giãn screenshot hoặc cắt mất thành phần UI quan trọng. Chụp lại từ emulator/device với resolution/orientation phù hợp, sau đó xử lý đồ họa theo giới hạn cho phép. Nhãn “high quality” đòi **đọc được khi thu nhỏ**, không chỉ nhiều pixel.
## 10. Icon Google Play: rõ ở kích thước nhỏ, đồng bộ thương hiệu

### 10.1. Store icon và launcher icon không phải cùng một artifact

- **Play Store icon:** file upload cho trang ứng dụng, hiện yêu cầu PNG 32-bit có alpha, 512 × 512 px, tối đa 1.024 KB theo [preview-assets guideline](https://support.google.com/googleplay/android-developer/answer/9866151).
- **Android launcher icon:** tài nguyên trong APK/AAB, có thể dùng adaptive icon với lớp foreground/background/monochrome tùy Android/launcher. Không giả Play Console tự lấy ảnh launcher độ phân giải cao từ build.
- **Brand system:** hai icon có thể dựa cùng logo/hình khối, nhưng export và vùng an toàn tương thích từng bề mặt cần kiểm riêng.

Nếu bản có icon 512×512 nhưng logo chỉ rộng 10 px giữa khung lớn, trên màn hình máy nhỏ sẽ khó nhận diện. Nếu thêm chữ li ti hoặc thành phần “mới”, “top” giả, có thể vừa kém đọc vừa vi phạm metadata policy.

### 10.2. Quy trình chuẩn bị

1. Designer nhận logo có quyền sử dụng và palette từ brand owner.
2. Tạo bản vector/master để thay đổi resolution mà không mất nét.
3. Xuất PNG đúng kích thước, color space và alpha theo quy cách Play.
4. So icon trên light/dark backgrounds và ở kích thước thumbnail.
5. Kiểm xem có logo công ty/đối tác chưa được phép, nhãn “official”, huy hiệu Play/ranking không.
6. Xác nhận cùng bản brand với screenshot/video, giữ tên revision và source license.
7. Cho QA/brand owner phê duyệt trước khi upload Play Console.

### 10.3. Một kiểm tra kỹ thuật và một kiểm tra nội dung

**Kiểm tra kỹ thuật** trả lời: 512×512, PNG 32-bit, bytes không vượt 1.024 KB, có alpha, không lỗi decode. **Kiểm tra nội dung** trả lời: đúng brand, không giả badge/notification, không giống quá mức app khác, đọc được trong thumbnail. Cả hai cần thiết; một file qua linter vẫn có thể gây hiểu lầm.

## 11. Feature graphic: 1.024 × 500, kể chuyện bằng hình chứ không nhồi chữ

### 11.1. Vai trò

Feature graphic có thể được dùng làm cover preview video hoặc xuất hiện ở các bề mặt đề xuất/giới thiệu Google Play. Với APP-101, graphic có thể mô tả **ghi chú trên thiết bị, ảnh hiện trường và trạng thái bản nháp** theo phong cách thương hiệu, nhưng không tự tạo một màn “AI phát hiện lỗi” chưa tồn tại.

### 11.2. Quy cách và bố cục

Google Play yêu cầu **JPEG hoặc PNG 24-bit không alpha, 1.024×500 px**. Vùng ảnh có thể bị cắt/đè UI tùy bề mặt, nên đặt nội dung trọng tâm ở vùng trung tâm, giảm chữ nhỏ và kiểm preview crop. Google khuyến nghị tránh lặp logo lớn giống icon khi cả hai hiển thị kề nhau, tránh hình chỉ có chữ và tránh chi tiết dễ biến mất khi thu nhỏ.

### 11.3. Wireframe minh họa

~~~text
Feature graphic 1024 × 500
+----------------------------------------------------------+
| subtle construction texture                              |
|        +----------------------------------------+        |
|        |  NOTE CARD    PHOTO   OFFLINE DRAFT    |        |
|        |    [representative UI, not fabricated] |        |
|        +----------------------------------------+        |
|                                          brand motif     |
+----------------------------------------------------------+
    ↑ content center; keep text minimal; verify crop zones
~~~

Đây là sơ đồ bố cục, **không phải file ảnh được tạo**. Các thành phần UI minh họa chỉ có thể đưa vào nếu tương ứng build thực; không hiển thị ảnh công trường/tên người dùng chưa có quyền khai thác.

### 11.4. Không dùng những tín hiệu bị cấm/không phù hợp

Không đặt nút giả “Install now”, logo Google Play, “Top 1”, “Sale 50%”, testimonial giả hoặc hình biểu tượng báo có thông báo chưa đọc nếu đó chỉ là thủ thuật thu hút. Feature graphic phải phù hợp toàn bộ listing, kể cả khi hiển thị độc lập ở một chiến dịch/promotional surface.

### 11.5. Bản địa hóa graphic

Nếu có chữ tiếng Anh trên feature graphic nhưng listing vi-VN toàn tiếng Việt, cần quyết định bản địa hóa tương ứng. Nếu graphic hoàn toàn bằng hình không chứa chữ, có thể dùng chung nếu các biểu tượng có ý nghĩa ở thị trường đích. Tuy nhiên UI bên trong hình có chữ tiếng Anh vẫn là nội dung cần localization review.

## 12. Phone screenshots: định dạng, tỷ lệ và thiết bị đúng

### 12.1. Mức tối thiểu và mức nên làm

Với ứng dụng điện thoại thông thường, Google Play mô tả **2 đến 8 phone screenshots**, PNG/JPEG tối đa 8 MB mỗi ảnh, chiều 320–3840 px. Mục yêu cầu chung cho screenshots bổ sung điều kiện ratio dài/ngắn tối đa 2,3 và định dạng PNG 24-bit no alpha/JPEG. Đối với một số vị trí đề xuất lớn cho apps, Google khuyến nghị **ít nhất bốn ảnh ≥1080 px** theo 9:16 portrait hoặc 16:9 landscape, ví dụ 1080×1920 px.

**Không nói “phải đủ tám ảnh”**: tám là số tối đa của nhóm phone; bộ hai ảnh hợp lệ theo quy định cơ bản có thể vẫn kém chất lượng marketing. Mục tiêu thực hành APP-101 là bốn đến sáu ảnh chất lượng cao, không tạo thêm ảnh lặp chỉ để đầy tám vị trí.

### 12.2. Một ví dụ kích thước

| Kích thước giả định | Tỷ lệ dài/ngắn | Đánh giá định dạng cơ bản |
|---|---:|---|
| 1080×1920 | 1,778 | Phù hợp 9:16 và khuyến nghị high-resolution. |
| 720×1280 | 1,778 | Có thể phù hợp yêu cầu phone, nhưng không đạt mức ≥1080 chiều ngắn cho khuyến nghị. |
| 320×700 | 2,188 | Trong 320–3840, ratio dưới 2,3; phải kiểm chất lượng đọc thực tế. |
| 320×1000 | 3,125 | **Không đạt ratio** chung tối đa 2,3. |
| 1440×3040 | 2,111 | Nằm trong max 3840 và ratio ≤2,3; cần kiểm UI crop và loại device. |
| 4096×2304 | 1,778 | **Không đạt giới hạn 3840** của phone screenshot. |

Phép chia tỷ lệ ở đây để minh họa quy tắc, **chưa phải verdict Play Console** cho từng file: còn định dạng, alpha, dung lượng, device section và policy. Không suy một kích thước hợp lệ cho điện thoại sẽ hợp lệ ở Android TV/Wear OS.

### 12.3. Chụp màn hình thật, đừng thiết kế màn hình tưởng tượng

Google khuyến nghị screenshots phải cho thấy **trải nghiệm thực trong app** và ưu tiên UI ở các ảnh đầu. Có thể thêm một dòng chú thích ngắn nếu không che luồng chính, nhưng không dựng một UI có AI report, realtime map tracking hoặc số liệu KPI không tồn tại. Nếu dùng mock data để bảo vệ riêng tư, mock được tạo **trong UI build thật**, không chỉnh Photoshop để thêm nút/hành vi app chưa làm được.

### 12.4. Status bar và dấu vết riêng tư

Trước chụp, tắt notifications nhạy cảm, cuộc gọi, tên Wi‑Fi hoặc account, email/địa chỉ, trạng thái pin giả kỳ lạ. Google khuyến nghị status bar sạch, battery/Wi‑Fi/cellular biểu diễn ổn định. Screenshot fixture nên dùng tài khoản sandbox, tọa độ giả không phải địa chỉ nhà người dùng, ảnh dự án giả có quyền dùng và timestamp hợp lý.

### 12.5. Ảnh màn hình landscape, foldable và tablet

Nếu APP-101 có adaptive UI, hãy chụp theo **thiết bị thực mà app hỗ trợ**; không kéo dãn hình điện thoại thành tablet. Khi khai báo app hỗ trợ tablet/foldable, Google Play có mục assets riêng và quy định khác. Nên kiểm quality checklist large screens, không dùng một screenshot điện thoại có khung thiết bị gập giả để chứng minh đã tối ưu tablet/foldable.

## 13. Storyboard ảnh chụp APP-101: đi từ vấn đề tới kết quả

### 13.1. Sáu ảnh trọng tâm

| Vị trí | Cảnh chụp trong build thật | Thông điệp bổ trợ (nếu dùng) | Evidence cần có |
|---|---|---|---|
| **SS-01** | Danh sách hạng mục và nút tạo ghi chú. | “Quản lý ghi chú hiện trường” | UI screen list, không hiện tên khách hàng thật. |
| **SS-02** | Form ghi chú với ảnh đính kèm. | “Ghi nhận công việc bằng ảnh” | FEATURE-101, runtime camera/gallery behavior. |
| **SS-03** | Nháp có trạng thái lưu khi offline. | “Tiếp tục khi mất kết nối” | FEATURE-102, durable draft test. |
| **SS-04** | Trạng thái đồng bộ khi có mạng lại. | “Theo dõi tiến trình đồng bộ” | Verify queue/ack, không hứa tức thì. |
| **SS-05** | Chọn thêm vị trí, permission UX. | “Đính vị trí khi cho phép” | FEATURE-103, permission-denied branch. |
| **SS-06** | Màn chi tiết ghi chú đã hoàn thiện. | “Xem lại thông tin đã ghi nhận” | Real detail screen + synthetic records. |

**SS-07** có thể là màn tìm kiếm/lọc ghi chú nếu thật sự hỗ trợ; **SS-08** có thể là màn thông tin quyền riêng tư/trợ giúp nếu hữu ích. Đây là **đề xuất thứ tự, không phải bộ ảnh đã tạo**. Nếu feature thiếu, bỏ ảnh đó thay vì dựng hình quảng cáo.

### 13.2. Ưu tiên ba ảnh đầu

Nhiều bề mặt chỉ cho người dùng thấy một phần ảnh hoặc một vài ảnh đầu. Do đó SS-01/02/03 nên phản ánh giá trị người dùng nhận sớm: **ghi chú → ảnh → offline**. Không dành ba ảnh đầu cho splash screen, login gate và màn settings nếu không phải trọng tâm trải nghiệm, trừ khi app có mục đích khác đã được chứng minh.

### 13.3. Mỗi ảnh cần có mục đích khác nhau

Tám ảnh tương tự cùng một danh sách, chỉ khác màu nền và slogan là lặp thông tin. Thứ tự nên có tiến trình sử dụng (user journey), nhưng không cắt một ảnh thành nhiều phần khiến khó hiểu khi từng ảnh bị hiển thị riêng lẻ ở search/ads. Google cho phép screenshot trình bày có thiết kế, nhưng khuyến nghị ưu tiên UI thực và rõ ngay ảnh đầu.

### 13.4. Đừng để overlay che chi tiết cần đọc

Chú thích không nên che tên trường, hành động hoặc chỉ báo trạng thái. Google khuyến nghị tagline nếu cần **không quá 20% ảnh**; đây là guideline trong mục screenshots, không nên hiểu bắt buộc mọi ảnh phải có 20% chữ. Khi thu nhỏ còn 300 px bề rộng, user phải hiểu main content trong vài giây.

### 13.5. Chứng cứ theo screenshot

~~~yaml
assetId: SS-03
locale: vi
deviceClass: phone
sourceBuild: REL-42
screen: offline-draft
claims:
  - CL-02
syntheticFixture: DRAFT-101
reviewers:
  - android-qa
  - privacy
  - localization
status: proposed-not-captured
~~~

Đây là asset record mẫu. **status: proposed-not-captured** cố ý phân biệt kịch bản với hình đã chụp; khi upload cần ghi actual resolution/hash/QA approval và liên kết bản build dùng để tạo screenshot.

## 14. Quy trình chụp và xuất ảnh có thể tái lập

### 14.1. Chuẩn bị môi trường

1. Dùng đúng REL-42 build hoặc bản tương đương đã kiểm với tính năng và feature flags tương ứng release.
2. Cấu hình thiết bị/emulator được hỗ trợ, locale, cỡ chữ, orientation, độ phân giải, light/dark theme.
3. Seed **dữ liệu tổng hợp** trên sandbox account; không chụp người dùng hay dữ liệu doanh nghiệp thật.
4. Kiểm mạng và permissions để làm rõ trạng thái offline/location, không sửa mock UI ngoài app để giả hành vi.
5. Chọn màn theo storyboard, ẩn notification/call/ID/timestamp nhạy cảm, chụp trực tiếp UI.
6. Xuất PNG/JPEG theo đặc tả, kiểm kích thước, alpha, bytes, ratio và readability.
7. Liên kết asset tới REL-42, claim ID, screenshot position và locale; review độc lập privacy/policy.
8. Upload dưới quyền Play Console phù hợp, preview trên surface, ghi revision và reviewer.

### 14.2. Lệnh ADB chụp mẫu

~~~bash
# Educational example only, on a device with synthetic fixture data.
adb shell wm size
adb shell wm density
adb shell screencap -p /sdcard/Download/field-notes-ss01.png
adb pull /sdcard/Download/field-notes-ss01.png ./field-notes-ss01.png
~~~

Các lệnh trên **không được chạy trong tác vụ viết bài này**. Khi dùng thực tế, đường dẫn trên thiết bị phải được quyền truy cập, một số môi trường Android hạn chế cách capture hoặc status bar; phải dùng chính sách dự án. Không đưa ảnh debug có thông tin thật vào Git history, chat hoặc CDN. Pixel size là kết quả thiết bị/emulator thực, không phải “chắc chắn đạt Google Play” vì còn ratio/PNG/JPEG metadata/byte size và nội dung.

### 14.3. Kịch bản offline thực

Để chụp SS-03, tạo note trong REL-42, tắt mạng, lưu DRAFT-101, verify DB hoặc file bền được cập nhật, chụp trạng thái UI. Không chỉ bật icon airplane mode rồi chụp một toast “Offline saved” giả; QA cần chứng minh đã lưu và sau process death có thể mở nháp đúng user A. Nếu ảnh chụp chứa nhãn “đã đồng bộ” khi mạng tắt, đó là lỗi UI/claim cần sửa.

### 14.4. Quản lý ảnh nguồn và bản xuất

Giữ tệp nguồn thiết kế trong workspace có quyền, file exported sanitized, license/attribution, asset checksum và changelog. Một `SS-03-vi-r3.png` có thể khác `SS-03-en-r2.png` vì locale. Không commit customer data hoặc production access tokens chỉ để “dễ chụp lại”. Nếu dùng generator để chụp UI, phải đảm bảo fixture không giả capability và script không có quyền truy cập production.
## 15. Quyền riêng tư trong screenshots: dữ liệu giả phải giống thật nhưng không là dữ liệu thật

### 15.1. Những thông tin không thể xuất hiện trong asset public

Không chụp ảnh người dùng/công trình thật nếu chưa có cơ sở và quyền sử dụng phù hợp; đặc biệt tránh tên người, số điện thoại, email, tài khoản, ảnh khuôn mặt/biển số, tọa độ GPS thật, địa chỉ hiện trường, hóa đơn, API token, bearer key, QR chứa thông tin cá nhân, nội dung thông báo hệ thống. Trên Google Play, ảnh có thể được dùng lại ở bề mặt quảng bá của Google, không chỉ trong một màn app detail; vì vậy **phát hành screenshot là công bố rộng**, không coi asset tester-only là private.

### 15.2. Kỹ thuật fixture thay vì làm mờ mọi thứ sau chụp

Tạo một **sandbox workspace** với các bản nháp:
- “Kiểm tra hạng mục cửa A” là dự án tổng hợp, không có địa chỉ thật.
- User “Nguyễn Kiểm Thử” và ID “TEST-A” không trùng dữ liệu khách hàng.
- Ảnh cảnh công trình sử dụng tài sản có quyền hoặc ảnh minh họa được phê duyệt.
- GPS nếu hiển thị dùng địa điểm mẫu không dẫn tới nhà riêng/cơ sở nhạy cảm; có thể tránh hiển thị số tọa độ.
- Đồng hồ/timestamp thuộc kịch bản giả, trạng thái máy/network đúng test.

Nếu build yêu cầu nhập mã khách hàng thực mới vào được workflow, phải **tạo test tenant đúng quyền**. Không đưa production DB sang máy thiết kế rồi che bằng blur theo cảm tính; ảnh thô/lịch sử/source file có thể vẫn chứa dữ liệu.

### 15.3. Mờ hóa không luôn đủ

Blur che số điện thoại vẫn có thể để lộ tên doanh nghiệp, địa chỉ hoặc ảnh khuôn mặt. Nếu ảnh nguồn đã đi qua cloud editing/CDN, việc xóa bản xuất không xóa mọi bản sao. Dùng dữ liệu tổng hợp ngay từ nguồn để giảm rủi ro, sau đó QA review cả file nguồn và bản export. Kiểm EXIF/metadata vị trí trong JPEG khi có ảnh camera; loại dữ liệu không cần thiết trước public upload.

### 15.4. Xử lý quyền và consent trong ảnh

Nếu screenshot hiển thị dialog permission Android, nó phải là dialog thực theo OS/API level, không dựng giả nút “Cho phép” trông như màn hệ thống để dụ quyền. Khi app cho phép từ chối vị trí mà vẫn dùng được ghi chú, có thể hiển thị UX fallback; nếu không, không bịa. Không phơi token/biometric/OTP thật khi mô tả đăng nhập.

### 15.5. Content safety khác data safety

Một ảnh không có PII vẫn có thể dùng hình không có license; một ảnh licensed vẫn có thể mô tả feature chưa có; một ảnh đúng tính năng vẫn có thể không đạt 1080×1920 hoặc có alpha không phù hợp. Vì vậy cần **nhiều cổng QA**, không chỉ privacy reviewer.

## 16. Thiết bị màn lớn, máy gập, Wear OS, TV và phạm vi phân phối

### 16.1. Chọn theo sản phẩm thực sự hỗ trợ

Nếu APP-101 chỉ phát cho điện thoại, không dựng assets đồng hồ/TV giả để làm listing “đầy”. Nếu sản phẩm hỗ trợ tablet/foldable/Chromebook, cần chụp UI thích ứng thực tế, test layout/navigation/multiwindow. Các bề mặt Google Play có yêu cầu riêng và có thể thay đổi qua thời gian.

### 16.2. Bảng định hướng thiết bị theo Play Console Help hiện tại

| Dạng thiết bị | Định hướng kiểm | Quy tắc tránh nhầm |
|---|---|---|
| **Phone** | 2–8 PNG/JPEG, tối đa 8 MB mỗi ảnh, 320–3840 px/chiều. | Mục screenshot chung thêm ratio ≤2,3. |
| **Tablet/Chromebook** | Google khuyến nghị tối thiểu 4 ảnh cho large screens, ảnh lớn và UI thật tương ứng. | Không phóng to screenshot điện thoại. |
| **Foldable** | Mục Foldable Screenshots riêng, 3–8 ảnh 960–3840 px, các dạng inner/outer theo mô tả. | Không một ảnh portrait phone thay cho unfolded inner screen. |
| **Wear OS** | Cần ít nhất một screenshot phản ánh giao diện đồng hồ hiện tại nếu phát Wear OS. | Không dùng khung thiết bị/chữ overlay ngoài app UI theo hướng dẫn riêng. |
| **Android TV** | Có screenshot và TV banner khi phân phối TV. | Tỷ lệ/kiểu điều khiển khác phone. |
| **Android Automotive OS** | Quy tắc theo app category/parked features, dùng generic system UI. | Không giả chụp xe/OEM cụ thể hoặc định dạng sai. |
| **Android XR** | Có yêu cầu 4–8 ảnh/tỷ lệ riêng theo hướng dẫn hiện hành. | Không áp thông số phone. |

Đây là tóm tắt định hướng từ [preview assets help](https://support.google.com/googleplay/android-developer/answer/9866151), **không thay bảng quy cách chi tiết** ở từng device section. Không lấy mọi “highly recommended” thành bắt buộc về publish; Play Console báo lỗi cuối phải được xử lý theo đúng section và store policy.

### 16.3. Thiết kế trải nghiệm trước khi chụp

Một app adaptive phải hoạt động trên kích cỡ màn lớn. Nếu screenshot tablet có sidebar đẹp nhưng build production tablet chỉ là phone UI bị stretch, đó là mismatch. Thiết kế/QA kiểm activity lifecycle, orientation, fold/unfold transitions, text scaling, camera preview và lưu nháp offline trên device target trước khi chụp.

### 16.4. Ngôn ngữ và device type đi cùng nhau

Ảnh large-screen localized tiếng Anh cần cùng feature flags/OS scope với ảnh phone vi-VN. Không thể chụp hai thiết bị ở hai commit khác nhau rồi chỉ thay locale tag. Asset inventory lưu cả build ID, locale, device class, resolution và rights owner.

## 17. Preview video: tùy chọn nhưng phải đúng trải nghiệm và quyền tác giả

### 17.1. Chức năng và nguồn

Video preview cho Google Play thường nhập **YouTube URL**, không phải tải MP4 bất kỳ vào trường Preview video. Theo Google Play Help, video cần **public hoặc unlisted, embeddable, không age-restricted** và tránh quảng cáo monetization; một video đã tải ở YouTube nhưng không cho embed hoặc private sẽ không hiển thị đúng.

### 17.2. Kịch bản 25 giây minh họa

~~~text
0–4 s:   Người dùng mở danh sách ghi chú Sổ tay hiện trường.
4–10 s:  Tạo ghi chú và chụp/đính ảnh mẫu đã được cấp quyền.
10–16 s: Tắt mạng và lưu DRAFT-101; UI hiển thị "Đã lưu nháp".
16–22 s: Bật mạng và cho thấy trạng thái đồng bộ/kiểm kết quả.
22–25 s: Màn chi tiết ghi chú, kết thúc tự nhiên; không nút tải ngay.
~~~

Đây là storyboard, không phải video đã sản xuất. Mọi timecode trong storyboard đều phải được dựng bằng footage app thật khi sản xuất; không cắt ghép để tạo khả năng xử lý nhanh hơn thực tế. Các nội dung music/logo/stock phải có quyền dùng theo kênh YouTube/Google Play.

### 17.3. Mute autoplay và phần đầu của video

Google Play có thể autoplay preview video **không âm thanh** ở một số surfaces, với phần đầu quan trọng. Vì vậy hãy nêu tác vụ chính ngay trong những giây đầu, chữ overlay nếu có phải đọc được khi tắt tiếng, tránh trình bày quá nhiều logo/logo animation đầu clip. Google khuyến nghị phần lớn video thể hiện trải nghiệm thực, không chỉ đồ họa quảng cáo. Không tạo đoạn “AI tự tạo báo cáo” khi feature chưa phát hành.

### 17.4. Quản lý phiên bản

Nếu video quay từ UI v1 nhưng bản đang phân phối đã đổi navigation v3, cần xét cập nhật/removal video trước khi người dùng hiểu sai. Đặc biệt khi video hiển thị trạng thái permission/capture khác hiện hành, đây là vấn đề **policy accuracy**, không chỉ aesthetic.
## 18. Alt text và khả năng tiếp cận của bộ creative

### 18.1. Alt text không phải mô tả marketing thứ hai

Google Play khuyến nghị cung cấp alt text cho graphic và screenshots để hỗ trợ người dùng screen reader, khoảng **140 ký tự hoặc ít hơn** theo hướng dẫn preview assets. Alt text nên mô tả nội dung quan trọng/trạng thái UI, không mở đầu thừa “Hình ảnh chụp…” nếu công nghệ hỗ trợ đã thông báo đó là ảnh.

### 18.2. Ví dụ cho APP-101

| Asset | Alt text mô tả chức năng |
|---|---|
| SS-01 | Danh sách hạng mục kiểm tra và nút tạo ghi chú mới |
| SS-02 | Màn nhập ghi chú hiện trường với ảnh minh họa đã đính kèm |
| SS-03 | Màn ghi chú hiển thị trạng thái bản nháp đã lưu ngoại tuyến |
| SS-04 | Danh sách nháp đang đồng bộ sau khi kết nối trở lại |
| SS-05 | Màn chọn đính vị trí với lựa chọn cấp quyền truy cập |
| Feature graphic | Thẻ ghi chú, ảnh hiện trường và trạng thái bản nháp theo phong cách ứng dụng |

Đây là **bản alt text gợi ý** cần kiểm lại với ảnh thực được tạo. Không viết “Báo cáo AI hoàn tất” cho asset không có UI đó; không nhân bản cùng alt text cho sáu ảnh khác nhau.

### 18.3. Kiểm trải nghiệm thị giác

- Chữ chú thích trên ảnh đủ tương phản với nền và không quá nhỏ khi thu nhỏ trong store cards.
- Không dùng chỉ màu đỏ/xanh để giải thích trạng thái “đang đồng bộ”/“đã lưu”.
- Trật tự thông tin không phụ thuộc nhìn được toàn bộ 8 ảnh cùng lúc; mỗi ảnh nên có ý nghĩa riêng.
- Không dùng screenshot tối nhưng logo/feature graphic sáng gây hiểu app có theme mặc định khác nếu theme đó chưa có.
- Với localization có chữ dài, tránh cắt giữa từ hoặc che nút.

### 18.4. Scope accessibility của store listing

Alt text của ảnh Google Play **không** sửa lỗi TalkBack của app. Đây là hai hoạt động kiểm riêng: creative accessibility ở store và accessibility semantics/touch targets/contrast trong ứng dụng. Nếu listing nói “dễ sử dụng cho mọi người”, càng cần kiểm sản phẩm thực trên thiết bị, không chỉ thêm alt text.

## 19. Bản địa hóa: văn bản, ảnh và sự thật của tính năng phải khớp

### 19.1. Hệ thống ngôn ngữ theo Google Play

Play Console cho phép quản lý các bản dịch listing và graphic assets. User có thể xem localized text/images khi language preference phù hợp; nếu thiếu bản dịch, Google Play có thể hiển thị bản mặc định hoặc một bản dịch máy có thông báo. Với custom store listings, cơ chế default language/target countries cũng riêng. Xem [Translate and localize your app](https://support.google.com/googleplay/android-developer/answer/9844778).

### 19.2. Một ma trận vi/en tối thiểu

| Trường | LIST-vi | LIST-en |
|---|---|---|
| App name | Sổ tay hiện trường | Field Notes (tên gợi ý, chưa duyệt brand) |
| Short description | Ghi chú hiện trường kèm ảnh, lưu nháp offline và đồng bộ khi có mạng | Capture field notes with photos, save offline drafts and sync when online |
| Full description | Giải thích tác vụ, quyền vị trí, offline bằng tiếng Việt. | Dịch theo ngữ nghĩa, không chỉ từng từ máy móc. |
| SS-01–SS-06 | UI tiếng Việt và alt text vi. | UI/overlay tiếng Anh nếu app hỗ trợ, alt text en. |
| Feature graphic | Bản không chữ hoặc chữ đã duyệt cho vi. | Bản theo tiếng Anh nếu cần. |
| Preview video | Video có phụ đề/overlay phù hợp khi có. | Không dùng video phát âm tiếng Việt với caption tiếng Anh sai ý. |

Tên tiếng Anh **chưa được xem là brand hợp pháp** chỉ vì chúng ta dịch. Người duyệt phải kiểm trademark/brand style, không tự coi “Field Notes” là tên độc quyền của APP-101.

### 19.3. Khác nhau giữa dịch và địa phương hóa

“Offline” có thể là thuật ngữ quen thuộc với nhóm kỹ thuật nhưng người dùng phổ thông hiểu “lưu khi mất mạng” hơn. Các màn có ngày/tháng, giờ, đơn vị chiều dài/diện tích, tên địa phương, số tiền và nội dung permissions phải phù hợp locale khi chụp. Không lấy ảnh UI tiếng Việt gắn thêm headline tiếng Anh rồi coi là ảnh screenshot en hoàn chỉnh nếu chữ trong app vẫn gây khó hiểu cho thị trường đó.

### 19.4. Khi một locale có tính năng khác

Nếu server rollout FEATURE-103 ở Việt Nam mà chưa ở US, đừng dùng một bộ hình cho hai nước rồi hứa tính năng giống nhau. Cần xác định product/geo/role flags và distribution/CSL scope; có thể dùng custom store listing hoặc chỉnh copy chính cho điều kiện thực, **không dùng localization để che thiếu feature**.

### 19.5. Fallback và kiểm hiển thị

Test ngôn ngữ thiết bị/Play preference, tài khoản mới/cũ và country targeting trong khả năng Play Console cho phép. Đọc từng trang bằng mắt thay vì chỉ kiểm JSON translation values; ảnh tiếng Anh nhưng caption vi hay alt text chưa dịch sẽ là quality defect. Có owner cho từng bản địa hóa và ngày review sau release thay đổi UI.

## 20. Custom store listings và A/B experiments: chỉ tối ưu sau khi đúng sự thật

### 20.1. Main listing và custom listing khác nhau

**Main store listing** là baseline cho APP-101. **Custom store listings** có thể nhắm nhóm người dùng/quốc gia/nguồn traffic hoặc phân loại khác theo khả năng Play Console và điều kiện app, sử dụng nội dung/creative phù hợp. Không coi custom listing là cách vượt policy để trình bày FEATURE-999 chưa phát hành; claim accuracy áp dụng mọi nhóm.

### 20.2. Khi nào cần bản riêng?

Một ví dụ hợp lý là app có hai nhóm khách hàng đều dùng cùng REL-42, một nhóm muốn nhấn mạnh **ảnh công trình**, nhóm kia **nháp offline**, và cả hai capabilities đều đã được kiểm. Nếu một tính năng chỉ dành cho paid users, phải ghi điều kiện thay vì quảng cáo như free capability, kể cả custom listing nhắm chiến dịch trả phí.

### 20.3. Store listing experiments

Google Play hỗ trợ experiments trên listing mặc định hoặc localized listing để kiểm variants graphic/text. Theo [Run A/B tests on your store listing](https://support.google.com/googleplay/android-developer/answer/12053285), nên thay **một nhóm asset tại một thời điểm** khi muốn phân biệt tác động; Play Console có số lượng variants, target metric, audience allocation, confidence và minimum detectable effect do công cụ hỗ trợ. Không tự trộn một test icon + ảnh + short description + video rồi khẳng định riêng icon đã tăng hiệu quả.

### 20.4. Chỉ số cần cập nhật theo giao diện Play mới

Tài liệu Google Play về hiệu quả listing **nêu thay đổi trong năm 2026 sang các chỉ số chú trọng click/intention**, gồm impressions, unique install/open clicks và click-through rate ở một số báo cáo. **Không tự coi “conversion” luôn là completed installs** hoặc so dữ liệu report cũ với report mới không định nghĩa lại mẫu số. Đọc [Understand and grow your app's user base](https://support.google.com/googleplay/android-developer/answer/9859173) và metric definition thực trên Play Console khi tính.

### 20.5. Phân biệt dữ liệu thí nghiệm với suy luận nhân quả

Nếu variant có 150 clicks từ 3.000 impressions còn control 120 từ 3.000, quan sát tỷ lệ là 5% và 4%, chênh 1 điểm phần trăm. Nhưng cần xem traffic allocation, uncertainty/confidence, quốc gia, language, thời gian, ad campaign mix và verdict của Play experiment. **Chưa đủ để tuyên bố ảnh mới thắng có ý nghĩa thống kê**, nhất là khi có seasonality/traffic source shift.
## 21. App content, Data safety, chính sách quyền riêng tư và listing phải nhất quán

### 21.1. Một mô tả trung thực chưa đủ để được publish

Play Console có khu vực **App content** để khai báo thông tin pháp lý/chính sách như quyền riêng tư, Data safety, ads, target audience/content rating, app access instructions và những yêu cầu áp dụng theo loại app. Những khai báo này **không nằm trong short/full description**, nhưng có thể xuất hiện trên trang ứng dụng và được Google review cùng build.

### 21.2. Đối chiếu data flow cụ thể của APP-101

| Dữ liệu/behavior | Copy và screenshot được phép mô tả | Cần xác minh ngoài listing |
|---|---|---|
| Ảnh hiện trường | “Đính ảnh vào ghi chú.” | Permission/storage/upload SDKs, lưu/xóa/chia sẻ ảnh theo privacy policy. |
| Vị trí | “Có thể đính vị trí nếu cấp quyền.” | Runtime permission, purpose/precision, Data safety nếu data thực thu thập/chia sẻ. |
| Offline draft | “Lưu nháp khi mất mạng.” | On-device persistence, retention, account isolation và backup/deletion behavior. |
| Đồng bộ | “Tiếp tục khi có mạng.” | Encryption/network endpoint, retry/idempotency, server retention. |
| Tài khoản | “Đăng nhập để đồng bộ giữa các thiết bị” nếu thực hỗ trợ. | App access for reviewers, privacy, account deletion khi thuộc policy. |
| Analytics/Crash SDK | Không cần chèn tên vendor vào short description. | Data safety và privacy policy phải phản ánh collection/sharing thực. |

Google Play yêu cầu developer chịu trách nhiệm về tính đầy đủ/chính xác của Data safety, bao gồm SDK tích hợp; review tự động của Google không thay trách nhiệm của chủ ứng dụng. Xem [Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469) và [User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311).

### 21.3. Privacy policy phải có nội dung thật, truy cập được

Theo [Prepare your app for review](https://support.google.com/googleplay/android-developer/answer/9859455), privacy policy cần được cung cấp theo yêu cầu Google Play, có URL hợp lệ và nội dung mô tả thu thập/sử dụng/chia sẻ/lưu/xóa dữ liệu, trong app cũng phải có điểm truy cập theo chính sách. Không lấy một chuỗi placeholder `https://example.com/privacy` làm privacy URL production. Link phải hoạt động công khai khi reviewer mở, không yêu cầu login không được cung cấp hoặc chặn địa lý.

### 21.4. Một tuyên bố marketing có thể xung đột với Data safety

Nếu short description ghi **“Không thu thập bất kỳ dữ liệu nào”** nhưng app gửi vị trí/ảnh và SDK analytics lên server, đó là bất nhất nghiêm trọng. Sửa copy thôi chưa đủ nếu Data safety/permission disclosures cũng sai. Ngược lại, app có thể thu thập dữ liệu đúng quyền và policy, nhưng marketing cần diễn giải trung thực, không phóng đại hoặc khiến user hiểu sai.

### 21.5. Quyền truy cập reviewer

Nếu app bắt buộc đăng nhập/2FA, người review cần **test account và hướng dẫn truy cập** qua mục app access phù hợp, không đưa username/password public trong description/screenshots. Account thử nghiệm phải có quyền và dữ liệu không nhạy cảm, không bị khóa giữa kỳ review. Nếu listing ảnh có tính năng admin/paid-only, reviewer cần đường kiểm hoặc thông tin giới hạn rõ.

### 21.6. Tệp chính sách và website không phải ảnh chụp

Privacy policy và developer contact cần giữ cập nhật độc lập với bộ ảnh. Ảnh screenshot có thể bị lưu cache/hiển thị nhiều vị trí, nên sửa một câu trong privacy policy không tự xoá claim sai đã in vào hình. Phát hành thay đổi lớn về quyền cần kiểm **toàn bộ**: app, listing, Data safety, privacy URL, app content declarations, support.

## 22. Phân biệt nội dung trên listing với phân phối, giá, quảng cáo và tương tác user

### 22.1. Category, tags và developer contact

Chọn app/game category và tags theo chức năng thực. Với APP-101, định vị “công cụ ghi chú/nhật ký công việc” có thể phù hợp hơn category không liên quan chỉ vì nhiều lượt tải. Contact email cần hoạt động và thuộc tổ chức; không công khai email cá nhân của người thiết kế. Tên developer hiển thị phải đúng hồ sơ tài khoản và policy, không tự tuyên bố là đơn vị nhà nước/chứng nhận chính thức.

### 22.2. Ads và in-app purchases

Nếu app tích hợp ads SDK hoặc hiển thị quảng cáo theo định nghĩa Play, khai báo “Contains ads” theo chính sách. Nếu có mua trong ứng dụng, plan/price/availability phải mô tả đúng và không dùng promotional badge sai ở icon/feature graphic. Việc app không bán bất cứ thứ gì hôm nay không cho phép tự gắn nhãn “miễn phí mãi mãi” vào copy nếu điều này chưa được phê duyệt.

### 22.3. Content rating và target audience

Trang ứng dụng công khai được người dùng nhiều độ tuổi nhìn thấy; ảnh quảng cáo phải phù hợp quy định. Nếu app nhắm trẻ em hoặc lĩnh vực nhạy cảm, có điều kiện riêng về nội dung/dữ liệu/chính sách. Không chỉnh target audience cho “dễ được duyệt” nếu user profile thực khác; nội dung marketing và form target audience phải nhất quán.

### 22.4. Pricing, country availability và listing language

Một người ở quốc gia không được phân phối app có thể không cài được dù xem nội dung quảng cáo ở nơi khác. Giá/vùng phân phối/thiết bị hỗ trợ do Play Console và sản phẩm quyết định; một custom listing/translation không tự mở quyền cài ở nước khác. Với country-targeted campaign, kiểm Play distribution eligibility và điều khoản dịch vụ trước khi phát nội dung.

### 22.5. Developer Distribution Agreement và bản quyền

Google có quyền sử dụng các preview assets của app để quảng bá theo thỏa thuận phát triển/phân phối. Vì vậy cần **quyền sử dụng lại hợp pháp trên bề mặt Google Play**, không lấy ảnh stock/ảnh khách hàng chỉ được cấp phép nội bộ rồi đưa lên store. Giữ bằng chứng license/consent/attribution trong asset inventory, và kiểm quyền dành cho video/âm nhạc/trademark riêng.

## 23. Quản lý phiên bản nội dung, assets và trạng thái review

### 23.1. Một bản release có ít nhất ba version quan trọng

~~~text
Build identity:
  release: REL-42
  android applicationId: com.example.fieldnotes
  artifact digest: <approved AAB SHA-256>
  capability flags: FEATURE-101, FEATURE-102, FEATURE-103
  absent: FEATURE-999

Store copy:
  listing vi: LIST-vi-r3
  listing en: LIST-en-r2
  claims: CL-01, CL-02, CL-03 (CL-03 = not allowed)

Creative:
  bundle: ASSET-REV-03
  phone screenshots: SS-01...SS-06
  icon: approved PNG reference
  feature graphic: approved 1024x500 reference
  optional video: reviewed YouTube reference or none
~~~

Không gắn screenshot/copy vào một build ID nếu thực tế những assets đó lấy từ build khác có feature flags khác. Record nguồn và scope để support/QA biết user đang thấy listing nào.

### 23.2. Tách môi trường soạn, phê duyệt và xuất bản

1. Product owner freeze claim list phù hợp build/chính sách.
2. Copywriter soạn vi/en dưới giới hạn, không thêm feature theo roadmap.
3. Designer/chụp từ build thử nghiệm đúng semantics, dùng synthetic data.
4. Localization/brand/privacy/QA review từng asset trên các thiết bị và locale.
5. Release owner chuẩn bị trang/preview trong Play Console theo quyền.
6. Kiểm lại field lengths, upload errors, disclosures, target markets và changes pending review.
7. Submit changes theo Publishing overview/review workflow của Play Console; ghi trạng thái thực, không giả đã xuất bản.
8. Sau khi approved/live, đối chiếu trang public ở các locale/thiết bị được phép; quản lý điều chỉnh và sự cố.

### 23.3. Review listing không đồng nghĩa rollout AAB

Một thay đổi screenshot/copy có thể có review/publishing lifecycle khác binary release. Không tự cho rằng “REL-42 production AAB vẫn draft ⇒ assets đã tải lên chỉ ẩn trong draft”, hoặc “listing saved ⇒ live ngay”. Theo dõi app content/publishing overview, managed publishing nếu dùng, QA account roles và ngày review thực. User có thể thấy listing thay đổi trước khi tất cả được cập nhật lên REL-42; claim phải đúng với **binary hiện sẵn cho user**.

### 23.4. Rollback creative và tác động cache

Nếu một screenshot sai, có thể chỉnh/thay asset listing qua Play Console và chờ xét duyệt; nhưng nội dung có thể còn xuất hiện ở caches/promotional surfaces một thời gian. Không hứa một nút rollback làm hình biến mất tức thì ở mọi thiết bị. Nếu ảnh lộ dữ liệu, kích hoạt privacy incident response, yêu cầu takedown/xóa tại nhà cung cấp theo đường hỗ trợ và đánh giá trách nhiệm thông báo, không chỉ upload ảnh khác.

### 23.5. RACI mẫu

| Hoạt động | Product | Android QA | Brand/Design | Privacy/Legal | Release owner |
|---|---|---|---|---|---|
| Định nghĩa claim đã ship | Chịu trách nhiệm | Kiểm feature/OS | Tham khảo | Xem risk | Duyệt gate |
| Short/full copy | Phê duyệt nội dung | Kiểm semantics | Đề xuất tone | Kiểm nhạy cảm | Publish |
| Screenshot capture | Xác định journey | Chứng minh UI/synthetic state | Layout/crop/alt text | Kiểm PII/license | Gắn revision |
| Listing localization | Kiểm meaning | Kiểm product locale | Text overflow | Review claims | Upload |
| App content/Data safety | Owner data flow | Kiểm SDK runtime | Không quyết định | Chủ trì review | Đảm bảo complete |
| Experiment/rollback | Đặt hypothesis | Kiểm cohorts | Tạo variants | Approve claims | Monitor/apply |

Một nhóm nhỏ có thể gộp người, nhưng không được gộp **trách nhiệm** thành “designer tự xác nhận privacy và background sync” nếu không có bằng chứng.

## 24. Đánh giá hiệu quả trang ứng dụng có trách nhiệm

### 24.1. Một phễu đơn giản và định nghĩa đo lường

~~~text
Eligible user views a Play listing
    ↓ impressions
User expresses intent through an Install/Open click
    ↓ unique user clicks and CTR
Google Play/device processing, permissions, network, policies
    ↓ actual installation/open and first-run experience
User creates first note, returns, retains account
    ↓ product activation and retention
~~~

Tại thời điểm tài liệu Google Play cập nhật năm 2026, listing performance tập trung vào **unique user click metrics** ở một số báo cáo. Đừng trộn click/install-completed/activation/retention vào cùng một tỷ lệ. Đọc metric definitions và filters trong Play Console hiện tại, nhất là trước khi so các năm.

### 24.2. Ví dụ phép tính CTR đúng mẫu số

Trong một fixture độc lập:
- Listing A: **3.000 impressions, 150 unique install clicks**.
- Listing B: **3.000 impressions, 120 unique install clicks**.
- Giả sử cùng định nghĩa impression/click và cùng kỳ phân tích, không lặp người trong số đo.

\[
CTR_A = \frac{150}{3\,000}\times100\%=\boxed{5\%}.
\]

\[
CTR_B = \frac{120}{3\,000}\times100\%=\boxed{4\%}.
\]

Chênh **1 điểm phần trăm**, tương đương **25% tương đối so với 4%** (không phải tăng 25 điểm phần trăm). Đây chỉ là **số quan sát**, không chứng minh A thắng có ý nghĩa thống kê hoặc gây tăng installs thực tế.

### 24.3. Khi nào không được kết luận

Một variant chạy ở Việt Nam, variant khác ở Mỹ; variant A từ ads, B từ organic; A dành users đã cài, B dành users mới; A được xem sau launch campaign, B trước campaign — tất cả đều có **selection/traffic confounding**. Dùng Play Console experiments đã randomize trong phạm vi hỗ trợ, xem confidence/MDE/verdict, không tự suy từ số “clicks lớn hơn” nếu sample nhỏ.

### 24.4. Đừng tối ưu conversion bằng lời hứa giả

Ảnh “AI tự tạo báo cáo” có thể thu hút clicks dù app chưa làm được; nếu người dùng tải về rồi thất vọng, retention/reviews giảm và có risk policy. Chỉ thí nghiệm các variants **đều đúng, được quyền sử dụng và tuân thủ chính sách**. Số CTR cao hơn không hợp thức hóa nội dung gây hiểu lầm.

### 24.5. Phản hồi reviewer và hành động tiếp theo

Nếu Play Console báo thiếu asset/metadata policy, phân loại **technical format**, **claim mismatch**, **privacy policy/declaration**, **review access**, **rights/brand** hoặc **store configuration**. Sửa theo nguyên nhân, giữ bản trước đã duyệt và evidence; không gửi lặp phiên bản tương tự để “thử may mắn”. Khi có thay đổi chính sách, cập nhật checklist/tài liệu thay vì chỉ sửa một ảnh.
## 25. Ma trận 48 ca kiểm thử trang Google Play

**T01–T48 là các kịch bản QA được thiết kế, không có kết quả kiểm thử thực tế.** Mỗi case cần: build/listing locale, dữ liệu fixture, bước kích hoạt, oracle, người review và cleanup. Khi test trong Play Console thật chỉ dùng quyền/tài khoản được phê duyệt; không publish hoặc chạy thí nghiệm ngoài kế hoạch.

### 25.1. T01–T12: metadata, nội dung mô tả và sự thật feature

| Ca | Thiết lập/trigger | Expected oracle |
|---|---|---|
| **T01** | App name đúng “Sổ tay hiện trường”, kiểm số ký tự. | ≤30 và đúng brand; không có badge xếp hạng. |
| **T02** | Tên thử có 31 ký tự. | Bị phát hiện vượt giới hạn trước submit; không tự cắt mất nghĩa. |
| **T03** | Short vi có 68 Unicode code points theo mẫu. | Kiểm lại với Play Console ≤80 và UI text hiển thị trọn vẹn. |
| **T04** | Short text dài 81 ký tự. | Validator/Play Console reject; phải viết lại, không thay bằng ảnh chứa chữ. |
| **T05** | Full description 4.001 ký tự theo bộ đếm console. | Không hợp lệ; rút gọn giữ ý và kiểm lại. |
| **T06** | Mô tả ghi FEATURE-999 AI, nhưng REL-42 chưa có. | Claim-to-build gate **FAIL**, gỡ claim/ảnh liên quan. |
| **T07** | Short ghi “đồng bộ ngay khi offline” trong Doze/không mạng. | Reject promise không khả thi; viết điều kiện đúng. |
| **T08** | Screenshot có UI chọn vị trí nhưng user có thể denied. | Copy không tuyên bố GPS bắt buộc/chính xác tuyệt đối. |
| **T09** | Text nhồi “#1, best, install now” và keyword lặp. | Policy review fail, không lấy số ký tự hợp lệ làm PASS. |
| **T10** | Mô tả đầy đủ là changelog chứa versionCode/commit hashes. | Product copy review yêu cầu giá trị, use case, giới hạn rõ. |
| **T11** | Listing ghi “không thu thập dữ liệu” nhưng SDK gửi analytics. | Data flow/claim mismatch, **NO-GO**. |
| **T12** | Mô tả screenshot khác phiên bản đang public thấy ở Play. | So release build/feature flags/target cohort; sửa trước public. |

### 25.2. T13–T24: icon, graphic, phone screenshots, video

| Ca | Thiết lập/trigger | Expected oracle |
|---|---|---|
| **T13** | Icon PNG 512×512, 32-bit alpha, 800 KB. | Qua yêu cầu kỹ thuật cơ bản, vẫn cần brand/policy review. |
| **T14** | Icon JPG hoặc PNG 256×256. | Không đúng Play icon specification. |
| **T15** | Icon đúng size nhưng gắn huy hiệu “#1 on Google Play”. | Metadata/brand policy reject. |
| **T16** | Feature graphic JPEG 1024×500. | Đạt hình học, cần crop/readability/accuracy gate. |
| **T17** | Feature graphic PNG có alpha hoặc 1000×500. | Không đạt format/dimensions đã yêu cầu. |
| **T18** | Ảnh chụp phone chỉ có một ảnh. | Không đủ số lượng phone yêu cầu. |
| **T19** | Tám ảnh phone đều đúng specs nhưng sáu ảnh giống hệt. | Kỹ thuật có thể pass, content quality review **FAIL** do lặp. |
| **T20** | Screenshot 320×1000 (ratio 3,125). | Fail giới hạn ratio 2,3 của screenshot chung. |
| **T21** | Screenshot 1080×1920, PNG 24-bit không alpha. | Pass geometry/format cơ bản; cần UI/privacy review. |
| **T22** | Screenshot 1080×1920 file 10 MB. | Fail phone ≤8 MB; tối ưu bằng cách không phá hình. |
| **T23** | Screenshot “AI report ready” chỉ là Photoshop, app chưa có. | Policy accuracy **FAIL** bất kể độ phân giải. |
| **T24** | Preview video YouTube private/age-restricted/not embeddable. | Không đạt yêu cầu hiển thị; dùng public/unlisted, không ads. |

### 25.3. T25–T36: privacy, accessibility, localization, thiết bị

| Ca | Thiết lập/trigger | Expected oracle |
|---|---|---|
| **T25** | Screenshot có email/địa chỉ công trường người thật. | Privacy gate **BLOCKED**, tạo synthetic capture và kiểm bản nguồn. |
| **T26** | JPEG xuất còn GPS EXIF từ ảnh camera thật. | Metadata/privacy review fail, loại dữ liệu trước phát hành. |
| **T27** | Ảnh dùng stock/logo bên thứ ba không có license phù hợp. | Rights review **NO-GO**, thay asset có quyền dùng. |
| **T28** | Status bar có thông báo riêng tư/OTP. | Chụp lại trạng thái sạch, không chỉ crop làm lộ bản source. |
| **T29** | Alt text SS-03 viết “AI hoàn thành” trong khi ảnh là nháp offline. | Semantics accessibility fail; viết đúng nội dung hiện hữu. |
| **T30** | Alt text dài hơn 140 ký tự theo guideline. | Rút gọn vào nội dung quan trọng, kiểm field thực. |
| **T31** | UI text ở ảnh vi tràn khung khi dịch en. | L10n visual QA fail, chụp lại layout thích ứng. |
| **T32** | LIST-en có mô tả tiếng Anh nhưng SS-01 vẫn có tagline vi không dịch. | Localized asset review fail hoặc quyết định fallback có giải thích. |
| **T33** | Listing vi nói FEATURE-103 đang có, bản target country không bật. | Cohort-specific claim gate fail; sửa targeting/copy. |
| **T34** | Tablet screenshot được phóng từ ảnh phone, UI co kéo. | Device authenticity fail, capture adaptive UI thật. |
| **T35** | Wear OS app phát hành nhưng không có ảnh giao diện watch phù hợp. | Device-type preview asset requirement fail. |
| **T36** | Feature graphic có chữ sát mép và bị overlay/crop trên card. | Preview readability/centering quality fail, sửa bố cục. |

### 25.4. T37–T48: review, phân phối, metrics và governance

| Ca | Thiết lập/trigger | Expected oracle |
|---|---|---|
| **T37** | Listing dùng FEATURE-102, nhưng DRAFT-101 không tồn tại sau process kill. | Claim-to-runtime test **FAIL** và defect cần xử lý. |
| **T38** | Listing mô tả quyền vị trí tùy chọn, app từ chối quyền thì crash. | Android behavior fail; không publish claim cho tới khi sửa. |
| **T39** | Play Console thiếu privacy policy URL hoặc URL yêu cầu login. | App content gate **NO-GO** theo chính sách hiện hành. |
| **T40** | App có ads SDK, khai báo “No ads”. | Declaration inconsistency fail, sửa app content. |
| **T41** | App account login bắt buộc, reviewer thiếu test login. | App access review incomplete; cung cấp hướng dẫn an toàn. |
| **T42** | Chỉnh ảnh trong internal test, nghĩ public không thấy do cùng main listing. | Risk review cảnh báo assets shared across tracks. |
| **T43** | Localized custom listing target US nhưng app không phân phối US. | Availability/targeting check, không tự mở phân phối qua listing. |
| **T44** | Đổi icon và short text đồng thời trong A/B experiment rồi kết luận icon tốt. | Attribution **INCONCLUSIVE**; test một thay đổi khi cần tách nguyên nhân. |
| **T45** | Variant 150 clicks/3000 impressions, control 120/3000. | Đúng CTR 5%/4%, +1 điểm %; chưa kết luận significant. |
| **T46** | So “conversion install” của báo cáo trước với unique clicks mới 2026. | Metric definition mismatch, chuẩn hóa kỳ/định nghĩa. |
| **T47** | Listing đã Save trong Console nhưng chưa approved/live. | Status là pending, không báo đã phát hành. |
| **T48** | Asset QA fake PASS nhưng chưa xem trang Play public ở locale thật. | Report **INCONCLUSIVE** cho hiển thị, cần authorized end-to-end QA. |

### 25.5. Trạng thái kết quả

| Trạng thái | Ý nghĩa |
|---|---|
| **PASS** | Điều kiện test thật sự kích hoạt; file/copy/build và oracle được chứng minh. |
| **FAIL** | Điều kiện kích hoạt nhưng nội dung/format/behavior vi phạm yêu cầu. |
| **BLOCKED** | Không thể chạy hoặc không thể publish do privacy/policy/access/compliance. |
| **INCONCLUSIVE** | Chưa đủ điều kiện/evidence, mẫu số sai hoặc không kiểm đúng bề mặt. |
| **NOT TESTED** | Chưa chạy hoặc không có thiết bị/account/service hợp lệ. |

Chỉ có spreadsheet/checklist tick “PASS” mà không giữ evidence/resolution/build/locale/owner không chứng minh đã kiểm. Không sử dụng data khách hàng hay khóa Google Play thực để thử các case policy vi phạm; mô phỏng local/sandbox trước.
## 26. Bài thực hành: chuẩn bị listing cho APP-101 mà không hứa quá tính năng

### 26.1. Môi trường và dữ kiện chung

Product team chuẩn bị trang Google Play của **APP-101 – Sổ tay hiện trường**, build `REL-42`. Tính năng đã có trong build: FEATURE-101 ghi chú kèm ảnh, FEATURE-102 nháp offline/đồng bộ trở lại theo điều kiện OS/network, FEATURE-103 vị trí theo quyền. **FEATURE-999 AI report chưa có**. Nhóm có listing `LIST-vi`, `LIST-en` và bộ asset `ASSET-REV-03` chưa được xuất bản. Quyền Google Play, dữ liệu fixture và Play Console là **giả định bài tập**, không có sản phẩm thật được sửa.

Các giới hạn áp dụng trong bài lấy từ tài liệu Google Play hiện được tra cứu:
- App name **≤30 ký tự**, short description **≤80**, full description **≤4.000**.
- Play icon **512×512 PNG 32-bit có alpha, ≤1.024 KB**.
- Feature graphic **1024×500 JPEG hoặc PNG 24-bit không alpha**.
- Phone screenshots **2–8 PNG/JPEG, ≤8 MB/ảnh, các chiều 320–3840 px, ratio dài/ngắn ≤2,3** theo mục chung.
- Khuyến nghị marketing đặc thù cho apps có **≥4 screenshots 1080×1920 portrait** hoặc tương đương 16:9 landscape, khi muốn đủ điều kiện một số bề mặt đề xuất.
- Alt text graphic/screenshot theo hướng dẫn **khuyến nghị ≤140 ký tự**.
- Preview video **tùy chọn**, theo URL YouTube hợp lệ/embeddable/public hoặc unlisted và không ads.

**Các ca C1–C20 độc lập tuyệt đối**. Với mỗi ca, reset listing, dữ liệu user, locale, draft và assets; không cộng kết quả của ca trước, không giả yêu cầu nhà cung cấp đã được sửa qua case khác. Tất cả kết quả “đạt” bên dưới chỉ là expected oracle, không chứng minh đã upload/Google review thật.

### 26.2. Đề bài C1–C20

| Ca | Dữ kiện độc lập | Câu hỏi cần giải |
|---|---|---|
| **C1 — Tên** | App name là “Sổ tay hiện trường” với 18 Unicode code points. | Có đạt giới hạn 30? Tên có bảo đảm brand/legal pass không? |
| **C2 — Mô tả ngắn** | Short vi “Ghi chú hiện trường kèm ảnh, lưu nháp offline và đồng bộ khi có mạng”, 68 code points. | Còn bao nhiêu ký tự theo giới hạn 80? |
| **C3 — Full description** | Bản tiếng Việt 4.012 ký tự theo Play Console. | Vượt giới hạn bao nhiêu và phải sửa thế nào? |
| **C4 — Icon vượt dung lượng** | Icon PNG 512×512/32-bit alpha nhưng nặng 1.320 KB. | Có hợp lệ không, vượt mức 1.024 KB bao nhiêu? |
| **C5 — Feature graphic** | JPG 1024×500, source đúng brand nhưng chữ nhỏ sát mép. | Format có đủ, cần sửa gì về hiển thị? |
| **C6 — Screenshot ratio** | SS-02 PNG 320×1000 px, 600 KB, không alpha. | Tính ratio, có đạt ≤2,3 không? |
| **C7 — Screenshot dung lượng** | SS-03 1080×1920 PNG 24-bit nhưng 8,2 MB. | Có đạt giới hạn 8 MB không, cần làm gì? |
| **C8 — Khuyến nghị bốn ảnh** | Có bốn phone screenshots 1080×1920 PNG/JPEG hợp lệ, mỗi ảnh khác UI. | Đạt phần khuyến nghị high-res nào, vẫn cần kiểm gì? |
| **C9 — Offline claim** | Short ghi “đồng bộ luôn trong một phút” khi WorkManager có thể bị OS trì hoãn. | Giữ/sửa claim nào, bằng chứng cần kiểm? |
| **C10 — Tính năng chưa phát hành** | Designer vẽ SS-06 “AI tạo báo cáo”, FEATURE-999 chưa có. | Có thể dùng vì chỉ là mockup không? |
| **C11 — Dữ liệu thật** | SS-01 có địa chỉ khách hàng, ảnh công trình chưa được cấp quyền. | Biện pháp phòng ngừa và xử lý? |
| **C12 — Alt text sai** | SS-03 là nháp offline nhưng alt ghi “Báo cáo tự động hoàn tất”. | Viết lại một alt text thích hợp. |
| **C13 — Bản địa hóa** | LIST-en có short en nhưng ảnh tiếng Việt chèn tagline không dịch; app UI có en. | Cần sửa những asset/step nào? |
| **C14 — Video** | Video preview ở YouTube là private và có ads. | Có nên đưa URL này vào Play không? |
| **C15 — Privacy** | App gửi location sau khi user chọn, SDK analytics gửi usage; copy ghi “không thu thập dữ liệu”. | Có thể chỉ sửa Data safety không? |
| **C16 — CTR** | Variant A có 150 unique install clicks/3.000 impressions, B có 120/3.000. | CTR mỗi bên, chênh điểm %, chênh tương đối, ý nghĩa thống kê? |
| **C17 — Custom listing** | Listing nhắm thị trường chưa bật FEATURE-103 nhưng quảng cáo vị trí tự động. | Thay targeting/copy/product ra sao? |
| **C18 — App review** | REL-42 yêu cầu login, reviewer không có test credentials. | Cần làm gì mà không đưa login vào description public? |
| **C19 — Bộ sáu ảnh** | 6 ảnh phone; 4 đạt cả kỹ thuật và nội dung, 1 sai tỷ lệ, 1 chứa thông tin user thật. | Bao nhiêu ảnh được duyệt trước sửa, tỷ lệ %, có thể publish cả bộ không? |
| **C20 — Lưu vs phát hành** | Store listing revision đã được Save, trạng thái pending review, production cũ vẫn chưa có FEATURE-103. | Có được thông báo listing live và quảng cáo FEATURE-103 ngay không? |

### 26.3. Bài nộp yêu cầu

1. Lập **claim ledger** `CL-01/CL-02/CL-03`: feature ID, trạng thái phát hành, proof/test, copy sử dụng, screenshot, reviewer, điều kiện/locale.
2. Soạn **app name, short description vi/en, full description vi** trong giới hạn; đếm code points sơ bộ và xác nhận lại ở Play Console khi có quyền.
3. Thiết kế **storyboard SS-01–SS-06** với cảnh chụp, fake-data fixture, màn app thật, alt text và loại device.
4. Tạo **asset matrix** icon/feature graphic/phone screenshots/preview video, ghi format/resolution/ratio/bytes/right-to-use/source build/revision.
5. Giải C1–C20 với verdict **PASS/FAIL/BLOCKED/INCONCLUSIVE** và nêu điều không thể chứng minh bằng mô tả lý thuyết.
6. Chọn tối thiểu 10 tests T01–T48 để làm QA plan, phân biệt static validator/Android device/play-console review/policy/locale.
7. Giải thích vì sao **Data safety, privacy policy, app access** và copy cần cùng một vòng kiểm chứng.
8. Lập bản báo cáo giả định **CTR** có mẫu số đúng, không tự tuyên bố thắng A/B nếu chưa có phương pháp/thống kê phù hợp.

### 26.4. Thang đánh giá minh họa

| Năng lực | Trọng số |
|---|---:|
| Accuracy và tuân thủ metadata/app content | 25% |
| Graphic specs, screenshot authenticity, privacy | 25% |
| Storyboard, copywriting và localization | 20% |
| Quy trình release/review và asset governance | 15% |
| Phép tính, QA evidence và đo lường | 15% |

**Điều kiện loại:** Nếu sử dụng dữ liệu cá nhân chưa được phép, fake UI chưa phát hành, tự khai báo Data safety sai hoặc đăng asset có quyền sở hữu không hợp lệ, đánh giá **NO-GO** bất kể tất cả kích thước ảnh đều đạt.
## 27. Lời giải C1–C20 và kiểm tra đơn vị

### 27.1. Bảng kết quả

| Ca | Đáp án ngắn | Verdict theo đề |
|---|---|---|
| **C1** | 18 ≤30; còn **12 ký tự** theo fixture, nhưng vẫn cần kiểm brand/trademark. | **PASS về độ dài**, chưa kết luận legal. |
| **C2** | 80−68 = **12 ký tự còn lại**. | **PASS sơ bộ**, xác minh Play Console. |
| **C3** | 4.012−4.000 = **12 ký tự vượt**. | **FAIL**, chỉnh nội dung có ý nghĩa. |
| **C4** | 1.320−1.024 = **296 KB vượt**, dù 512×512 đúng. | **FAIL**, tối ưu ảnh đúng spec. |
| **C5** | 1024×500 JPEG đúng kỹ thuật hình học; chữ sát mép/crop khó đọc. | **NEEDS REVISION**, preview/content QA. |
| **C6** | 1000/320 = **3,125**, lớn hơn **2,3**. | **FAIL** ratio. |
| **C7** | **8,2 > 8 MB**, vượt **0,2 MB** theo đơn vị fixture. | **FAIL** dung lượng. |
| **C8** | Bốn ảnh high-res đúng 9:16 đáp ứng khuyến nghị số lượng/size cho một số surfaces. | **PASS phần spec**, chưa pass privacy/UI. |
| **C9** | Không hứa đồng bộ trong một phút; nêu lưu nháp/sync khi có điều kiện. | **FAIL** claim tuyệt đối. |
| **C10** | FEATURE-999 chưa ship; mockup không thể thay real screenshot. | **BLOCKED** policy accuracy. |
| **C11** | Không upload ảnh/PII; chụp lại từ sandbox/synthetic; incident review nếu đã lộ. | **BLOCKED** privacy/license. |
| **C12** | Alt phù hợp: “Màn ghi chú hiển thị bản nháp đã lưu khi không có mạng”. | **PASS về nội dung mẫu** nếu ảnh thật khớp. |
| **C13** | Dịch/chụp lại UI/overlay/alt text theo en, kiểm language fallback/QA. | **FAIL** localization trước sửa. |
| **C14** | Private video và có ads không đáp ứng yêu cầu hiển thị. | **FAIL** video eligibility. |
| **C15** | Không; sửa claim, kiểm toàn data flows/SDK, Data safety, privacy URL. | **BLOCKED** vì disclosure sai. |
| **C16** | A=**5%**, B=**4%**, +**1 điểm %**, tương đối +**25%**; chưa chứng minh significance. | **INCONCLUSIVE** về A/B winner. |
| **C17** | Không quảng cáo location nếu cohort không có; sửa targeting/copy hoặc phát hành feature hợp lệ. | **FAIL** claim-to-cohort. |
| **C18** | Cung cấp demo account/review access ở mục Play Console app access, không public credential. | **BLOCKED** review readiness. |
| **C19** | **4/6 = 66,67%** đạt; hai ảnh lỗi phải xử lý. | **NO-GO** với cả bộ chưa sửa. |
| **C20** | Save/pending ≠ approved/live; production cũ không hỗ trợ FEATURE-103. | **NO-GO** cho claim/live announcement. |

**Lưu ý:** Các verdict là **đáp án tiêu chí**, không phải trạng thái mà Google Play đã cấp. “PASS về kỹ thuật” không bao hàm policy, bản quyền hay sản phẩm thực tế.

### 27.2. C1–C4: giới hạn văn bản và icon

**C1:** Tên “Sổ tay hiện trường” dài 18 Unicode code points trong fixture. Vì giới hạn 30:
\[
30-18=\boxed{12\ \text{ký tự còn lại}}.
\]
Đủ giới hạn nhưng cần kiểm thuộc sở hữu brand, không gây nhầm với app/tổ chức khác, và render thumbnail. Không vì còn 12 ký tự mà nhét “#1”.

**C2:** Short vi có 68 code points:
\[
80-68=\boxed{12\ \text{ký tự còn lại}}.
\]
Phép đếm sơ bộ không thay bộ đếm của Play Console, nhất là khi Unicode dùng combining marks/emoji; trong câu mẫu không có emoji.

**C3:** Full description Console đếm 4.012:
\[
4\,012-4\,000=\boxed{12\ \text{ký tự vượt giới hạn}}.
\]
Sửa bằng biên tập câu/lặp ý để còn ≤4.000, không chỉ xóa mù đoạn nói về quyền riêng tư/điều kiện offline.

**C4:** Icon 1.320 KB, giới hạn 1.024 KB:
\[
1\,320-1\,024=\boxed{296\ \mathrm{KB}\ \text{vượt}}.
\]
Hình 512×512 và 32-bit alpha đúng nhưng size sai. Tối ưu encoding/palette theo khả năng mà vẫn đáp ứng PNG 32-bit, không thay định dạng thành JPEG để “nhẹ” vì icon yêu cầu PNG có alpha.

### 27.3. C5–C8: kiểm file lẫn khả năng đọc

**C5:** JPEG 1024×500 đáp ứng kích thước và loại file feature graphic, nhưng chữ sát mép có thể bị crop/overlay, khi thu nhỏ không đọc được. Đặt trọng tâm trung tâm, giảm chữ, test preview surfaces; không gọi là **ready to publish** chỉ vì dimensions pass.

**C6:** Ratio SS-02:
\[
\frac{\max(320,1000)}{\min(320,1000)}
=\frac{1000}{320}=\boxed{3{,}125}>2{,}3.
\]
Cần capture/export đúng tỉ lệ. Ở width 320, height phải ≤ \(320\times2{,}3=736\) nếu chỉ xét ratio/limits; nhưng không kéo dãn hoặc crop mất UI thật để “pass”.

**C7:** 8,2 MB >8 MB; giảm ~0,2 MB hoặc hơn bằng export/optimization không làm ảnh mờ, chú ý file format/metadata, kiểm lại bytes theo Play Console.

**C8:** 4 ảnh 1080×1920, tỉ lệ 9:16, là số lượng/kích thước phù hợp khuyến nghị cho một số large recommendation surfaces đối với app. Vẫn cần đảm bảo mỗi ảnh nói về tính năng có thật, no alpha nếu PNG 24-bit, ≤8 MB, không PII/license violation, có alt text và Play review. Không có bảo đảm app được featured.

### 27.4. C9–C12: hành vi Android và quyền riêng tư

**C9:** Không cam kết “trong một phút” khi Android scheduling phụ thuộc Doze/battery/network/app state. Nói **“Lưu nháp khi mất mạng; đồng bộ khi kết nối và điều kiện cho phép”** nếu đã QA xác nhận. Chụp thử offline recovery và server acknowledgment, không dùng screenshot giả toast.

**C10:** FEATURE-999 không ship. Dù “mockup chỉ để quảng cáo”, screenshot mô tả khả năng app nên vi phạm yêu cầu accuracy. Không đăng asset, cập nhật storyboard/copy hoặc chờ feature thực và release phù hợp.

**C11:** Screenshot chứa địa chỉ khách hàng và ảnh chưa có quyền sử dụng. Cần bỏ nguồn nhạy cảm, tạo test tenant/ảnh licensed, scan file/thumbnails/EXIF và review. Nếu đã upload/lan truyền, kích hoạt quy trình xử lý rò dữ liệu và quyền sở hữu; không chỉ che mờ bản export.

**C12:** Alt text “Màn ghi chú hiển thị bản nháp đã lưu khi không có mạng” mô tả UI, không thêm AI/report, ngắn hơn 140 ký tự khuyến nghị. Nó chỉ đúng nếu SS-03 thực sự hiển thị trạng thái đã lưu.

### 27.5. C13–C15: locale, video và disclosures

**C13:** LIST-en phải có screenshot/overlay/alt text phù hợp; có thể chụp từ app locale en rồi xuất ảnh tiếng Anh, hoặc xóa tagline ngoài UI nếu không cần. Kiểm text overflow, Play language preference và bản fallback. Không trộn UI vi với overlay en một cách gây hiểu nhầm.

**C14:** Video private và có ads không phù hợp. Chuyển sang unlisted/public, embeddable, tắt monetization/ads theo chính sách, kiểm quyền nhạc và age restriction hoặc **bỏ video** nếu chưa đạt; video không bắt buộc cho app thông thường.

**C15:** Vì có location và analytics SDK data flow, copy “không thu thập dữ liệu” có thể sai. Rà dữ liệu thực collection/sharing, policy, consent, SDK dependencies, Data safety form, privacy URL và lời trong ảnh; không sửa duy nhất form để giữ marketing claim sai.

### 27.6. C16: CTR và sự khác nhau giữa điểm % với tỷ lệ tương đối

\[
CTR_A=\frac{150}{3000}\times100\%=\boxed{5\%},
\quad
CTR_B=\frac{120}{3000}\times100\%=\boxed{4\%}.
\]
\[
\Delta_{\mathrm{absolute}}=5\%-4\%=\boxed{1\text{ điểm phần trăm}}.
\]
\[
\Delta_{\mathrm{relative}}=\frac{5\%-4\%}{4\%}\times100\%
=\boxed{25\%}.
\]

Mẫu này **không chứng minh confidence/statistical significance**. Muốn áp dụng variant, đọc Play experiment results, sampling/traffic allocation, target metric, minimum detectable effect và time window; không lấy 25% làm tỷ lệ tăng **số lượt cài đặt thực**.

### 27.7. C17–C20: audience, review, chất lượng bộ ảnh và trạng thái live

**C17:** Một custom listing không thể quảng cáo FEATURE-103 cho user cohort không được bật. Chỉnh copy để phản ánh chức năng có sẵn, đổi targeting theo availability thực nếu được Play hỗ trợ, hoặc chỉ công bố sau feature rollout/tracks được xác nhận. Không dùng thuật ngữ “tự động vị trí” nếu thực cần permission opt-in.

**C18:** Review app cần thông tin đăng nhập hợp lệ/test account từ **App content → App access** theo UI Play Console hiện hành, không đặt credential trong full description/screenshot. Đảm bảo account sandbox có dữ liệu được phép và quyền truy cập trong suốt review.

**C19:** 6 ảnh gồm 4 đạt, 2 lỗi:
\[
\frac{4}{6}\times100\%=\boxed{66{,}666\ldots\%\approx66{,}67\%}.
\]
Hai ảnh sai ratio/PII không thể nằm trong bộ public. Có thể thay hai ảnh, hoặc bỏ chúng nếu số ảnh còn lại đáp ứng rule và nội dung đủ, **nhưng không được nộp bộ sáu chưa sửa**. “66,67% hợp lệ” là số QA nội bộ, không phải ngưỡng Google Play chấp nhận cả bộ.

**C20:** Save nội dung nhưng pending review không có nghĩa public live. Production build cũ chưa có FEATURE-103 thì không được quảng cáo như mọi user đã dùng được. Cần đợi trạng thái approved/live và khớp với build/feature availability, theo dõi managed publishing/Google Play review, thông báo khách hàng dựa trạng thái đã xác minh chứ không tự bấm Save rồi công bố.
## 28. Test harness: tự động phát hiện lỗi định dạng trước khi mở Play Console

### 28.1. Ba lớp kiểm nên tách biệt

~~~mermaid
flowchart TD
  SOURCE[Approved copy and asset manifest] --> STATIC[Text / image format validation]
  STATIC --> PRODUCT[Claim-to-build and Android behavior review]
  PRODUCT --> PRIVACY[Rights, privacy and app-content review]
  PRIVACY --> CONSOLE[Authorized Play Console preview and review]
  CONSOLE --> FINAL[Final live listing verification]
~~~

Một script có thể phát hiện file 320×1000 hoặc short description 81 ký tự, nhưng **không thể tự chứng minh** ảnh hiển thị UI thực, có quyền dùng logo, không chứa dữ liệu nhạy cảm hoặc lời hứa đúng backend behavior. Cần các reviewers/thiết bị/Play Console ở tầng tương ứng.

### 28.2. Validator văn bản Node.js đơn giản

~~~javascript
// Example source code only; not executed in this lesson.
// Count Unicode code points as a preliminary approximation.
// The Google Play Console counter remains authoritative.
const limits = {
  name: 30,
  shortDescription: 80,
  fullDescription: 4000,
};

function codePointCount(text) {
  return Array.from(text.normalize("NFC")).length;
}

function validateCopy(locale, copy) {
  const errors = [];
  for (const [field, limit] of Object.entries(limits)) {
    const value = String(copy[field] ?? "");
    const count = codePointCount(value);
    if (count > limit) {
      errors.push(field + ": " + count + " > " + limit);
    }
    if (value.trim() === "") {
      errors.push(field + ": empty for locale " + locale);
    }
  }
  return errors;
}

const listingVi = {
  name: "Sổ tay hiện trường",
  shortDescription:
    "Ghi chú hiện trường kèm ảnh, lưu nháp offline và đồng bộ khi có mạng",
  fullDescription: "Ghi chú công trình với ảnh và bản nháp ngoại tuyến.",
};

const issues = validateCopy("vi", listingVi);
if (issues.length) {
  throw new Error(issues.join("; "));
}
~~~

`Array.from` đếm Unicode code points sau NFC, có thể khác cách Play Console đếm ở một số ký tự kết hợp/emoji; không coi script là chứng nhận. **Không tự động submit** ngay khi code pass. Cần kiểm spelling, tính năng và policy như những test thủ công độc lập.

### 28.3. Validator ảnh PNG/JPEG theo metadata

Một pipeline thực có thể dùng một thư viện đọc ảnh tin cậy (ví dụ `sharp` trong Node.js) để lấy **kích thước, loại file, alpha và file bytes**, sau đó so với các giới hạn đã khai báo. Ví dụ dưới đây là skeleton đầy đủ để hiểu thuật toán; phải cài `sharp` vào dự án riêng được phê duyệt và review toolchain/dependency:
 
~~~javascript
// Educational Node.js ESM example. Requires reviewed "sharp" dependency.
// Do not run on photos containing real users/private data in this lesson.
import fs from "node:fs/promises";
import sharp from "sharp";

const MAX_SCREENSHOT_BYTES = 8_000_000; // conservative decimal MB
const MAX_ICON_BYTES = 1024 * 1024;     // 1024 KiB interpretation

async function inspectAsset(path, kind) {
  const stat = await fs.stat(path);
  const meta = await sharp(path).metadata();
  const width = meta.width ?? 0;
  const height = meta.height ?? 0;
  const longest = Math.max(width, height);
  const shortest = Math.min(width, height);
  const aspect = shortest > 0 ? longest / shortest : Infinity;
  const png = meta.format === "png";
  const jpeg = meta.format === "jpeg";
  const hasAlpha = Boolean(meta.hasAlpha);
  const errors = [];

  if (kind === "icon") {
    if (!png || width !== 512 || height !== 512 ||
        !hasAlpha || stat.size > MAX_ICON_BYTES) {
      errors.push("Play icon: wrong format/dimensions/alpha/bytes");
    }
  } else if (kind === "featureGraphic") {
    if (!(png || jpeg) || width !== 1024 || height !== 500 ||
        (png && hasAlpha)) {
      errors.push("Feature graphic: wrong format/dimensions/alpha");
    }
  } else if (kind === "phoneScreenshot") {
    if (!(png || jpeg) || (png && hasAlpha) ||
        shortest < 320 || longest > 3840 ||
        aspect > 2.3 || stat.size > MAX_SCREENSHOT_BYTES) {
      errors.push("Phone screenshot: wrong format/ratio/size");
    }
  } else {
    errors.push("Unknown asset kind");
  }
  return {path, kind, width, height, aspect, bytes: stat.size, errors};
}

// Example:
// inspectAsset("./SS-01-vi.png", "phoneScreenshot").then(console.log);
~~~

**Giới hạn của ví dụ:**
- `sharp` có thể xoay/đọc EXIF orientation theo cách khác pipeline thiết kế; cần chuẩn hóa orientation và metadata khi triển khai thật.
- Byte limit trong script dùng **8.000.000** để bảo thủ với cách nói “8 MB”; nếu Play Console phân biệt MB/MiB hoặc thay rule, cập nhật validator từ chính sách hiện hành. Đừng tuyên bố `8*1024*1024` luôn là đúng theo Play.
- `meta.hasAlpha` kiểm thông tin channel, nhưng không thay quy tắc PNG 24-bit/32-bit và color-depth metadata chi tiết. Nếu cần strict verification, kiểm `channels`, `depth`, alpha/color model, ảnh encode thực; Play Console vẫn là final gate.
- Validator chỉ đo kỹ thuật. File vẫn có thể chứa PII, watermark, trademark, screenshot fake hoặc claim chưa ship.

### 28.4. Metadata manifest, không lưu ảnh thật trong code QA

~~~yaml
listingRevision: LIST-vi-r3
sourceBuild: REL-42
language: vi
assets:
  - id: SS-01
    sourceScreen: notes-list
    captureAccount: SANDBOX-USER-A
    expectedDevice: phone
    expectedFormat: png
    expectedWidth: 1080
    expectedHeight: 1920
    piiReview: pending
    rightsReview: pending
    contentEvidence: CL-01
  - id: SS-03
    sourceScreen: offline-draft
    captureAccount: SANDBOX-USER-A
    expectedDevice: phone
    expectedFormat: png
    expectedWidth: 1080
    expectedHeight: 1920
    piiReview: pending
    rightsReview: pending
    contentEvidence: CL-02
~~~

Các trạng thái `pending` chủ ý: khi chưa có ảnh thật/QA phải ghi **NOT TESTED**, không điền `approved` để bảng trông hoàn chỉnh. Manifest phải gắn hash của **file thực** sau export, không chỉ tên file mà designer có thể thay bytes.

### 28.5. Thử claim-to-build bằng contract tests

~~~text
Claim CL-02:
  Product promise: offline draft persists after no network/process death
  Build: REL-42
  Test:
    launch sandbox account A
    disconnect network
    create DRAFT-101
    save it
    terminate and restart app
    open DRAFT-101 under A
    verify no B cross-account access

Expected:
  DRAFT-101 persists with correct owner/revision
  UI represents pending sync accurately
  marketing copy uses "can sync when connection returns",
  not guaranteed exact one-minute background sync
~~~

Đây là test design; để PASS cần Android device/emulator, persistence layer, backend fixture và real app build. Nếu chỉ có screen mock/trạng thái fake, có thể review ngữ pháp nhưng **không chứng minh** hành vi offline.

### 28.6. Test privacy theo nguồn, không chỉ pixel

- Fixture generation policy: synthetic accounts/photos/geo, documented image licensing.
- Capture path: QA screenshot trực tiếp từ build test với quyền phù hợp.
- Export: kiểm lộ email/notifications, EXIF, OCR chỉ khi được phép/khả thi; manual vision review.
- Rights: nguồn ảnh, logo, video/music, copy rights/terms của assets.
- Upload: người có quyền, revision được duyệt; không dùng file nguồn chứa thông tin thật trên asset CDN.
- Incident: nếu ảnh public lộ PII, dừng phổ biến và xử lý privacy incident theo quy trình, không chỉ xoá ảnh tại một máy.

### 28.7. Test accessibility/locale

~~~text
For each locale (vi, en):
  review short/full copy and Play Console character counter
  verify screenshots source build and visible language
  inspect alt text <= 140 recommended chars
  inspect overlays at 25%, 50% and device-size preview
  compare labels with actual app actions/permission states
  verify fallback when a locale's custom assets are absent
~~~

Không dùng sự hiện diện của alt text để suy app TalkBack accessible; kiểm app riêng. Không bắt người đọc screenshot phải hiểu toàn bộ thông tin chỉ bằng màu sắc.

### 28.8. Phân loại kết quả test

Khi validator kỹ thuật PASS nhưng ảnh có thông tin user thật, kết quả cuối **BLOCKED**. Khi tất cả QA nội bộ PASS mà chưa preview trong Play Console, trạng thái **READY FOR SUBMISSION** chứ chưa LIVE. Khi Play Console accepted nhưng app public chưa hiển thị đúng locale, báo **INCONCLUSIVE/INVESTIGATING**, không khai “phát hành hoàn thành”.

### 28.9. Checklist automation cần có nguồn luật rõ

Mỗi rule nên có `ruleId`, `sourceUrl`, `lastVerifiedAt`, `appliesToDevice`, `mandatoryOrRecommended`, `validatorVersion`. Ví dụ `PHONE-SCREEN-COUNT` mandatory 2–8 khác `PHONE-HIRES-PROMO-4` recommended. Khi Google thay spec, policy owner cập nhật rule/test và sửa bài học nếu cần; một script tồn tại lâu hơn một chính sách có thể gây false reject/false pass.

### 28.10. Bộ chứng cứ nộp về release

~~~text
APP-101 / REL-42 / LIST-vi-r3 / ASSET-REV-03

Copy lengths:
  name: 18 / 30 (preliminary Unicode code point count)
  short: 68 / 80 (preliminary)
  full: verify actual exported string and Play Console counter

Assets:
  icon: dimension/type/bytes, brand approved
  feature: 1024x500, no-alpha, crop-reviewed
  phone: 2..8 unique real UI screenshots, sized and sanitized
  video: optional, validated YouTube URL if present

Truthfulness:
  CL-01 and CL-02 verified against REL-42 test evidence
  CL-03 / FEATURE-999 excluded because not shipped

Legal/Privacy:
  assets rights proof, PII-free
  Data safety/privacy URL/app access reviewed

Publishing:
  Play Console status: NOT TESTED until authorized submission
~~~

Không có private Play Console credential trong evidence. Mọi link/tên ID trên đây là placeholder đào tạo trừ các số giới hạn đã dẫn nguồn.
## 29. Anti-pattern: ảnh đẹp nhưng trang ứng dụng vẫn không được chấp nhận

| Sai lầm | Hệ quả | Sửa đúng |
|---|---|---|
| Viết app name bằng 30 ký tự toàn keywords. | Khó hiểu và có nguy cơ spam metadata. | Tên brand đúng mục đích, không thao túng ranking. |
| Thêm “#1”, “Top”, “Best of Play” giả vào icon. | Deceptive/ranking policy violation. | Icon thương hiệu không badge giả. |
| Chèn “Tải ngay” vào short description. | Không phù hợp hướng dẫn promotional copy. | Tóm tắt chức năng thực. |
| Tính số ký tự theo byte UTF-8. | Sai với tiếng Việt/Unicode, dễ bị Play reject. | Đếm sơ bộ code points và xác nhận Play Console. |
| Bịa “AI report” từ roadmap chưa ship. | Quảng cáo sai product, review reject/user thất vọng. | Đối chiếu claim-to-build/flags. |
| Quảng cáo đồng bộ “ngay lập tức mọi lúc” trên Android. | OS background restrictions không đảm bảo. | Nêu điều kiện network/scheduling và UX trạng thái. |
| Hứa offline mọi file khi ảnh chỉ nằm trong cache. | Data loss/misleading claim. | Kiểm persistence contract, viết đúng phạm vi. |
| Copy y nguyên mô tả iOS cho Play Android. | Có thể sai feature, quyền/OS/policy khác. | Copy theo Android build/Google Play rules. |
| Dùng full description làm changelog hàng trăm dòng. | User không hiểu app dành cho ai. | Giá trị cốt lõi ở full; thay đổi version ở release notes. |
| Đưa password review vào public full description. | Lộ credentials/public store. | App access trong Play Console, sandbox account. |
| Viết “không thu thập dữ liệu” khi SDK gửi analytics. | Data safety/privacy inconsistency. | Audit data flows và sửa mọi disclosures. |
| Chỉ sửa copy nhưng không sửa Data safety. | User nhận các thông tin mâu thuẫn. | Review đồng bộ build/copy/privacy policy. |
| Trỏ privacy policy tới trang 404/đòi đăng nhập. | Reviewer/user không mở được. | URL public, app-specific, cập nhật. |
| Để developer contact là email nhân viên rời nhóm. | Support mất, account governance risk. | Kênh liên hệ tổ chức có owner. |
| Dùng icon launcher 48 px làm Play icon 512 px. | Mờ hoặc sai spec. | Export master đúng kích thước/format. |
| Xuất icon JPEG 512×512. | Sai định dạng icon. | PNG 32-bit có alpha theo Play spec. |
| Icon có “notification badge” giả. | Misleading UI icon. | Loại tín hiệu không có thật. |
| Feature graphic sai 1024×500 rồi crop méo. | Upload/preview lỗi và hình biến dạng. | Chỉnh artboard nguồn đúng ratio. |
| Feature graphic có PNG alpha. | Không đạt yêu cầu no-alpha. | Export PNG24/JPEG phù hợp. |
| Đặt toàn bộ tagline sát mép feature graphic. | Bị crop/overlay che mất. | Center focus + safe areas. |
| Lặp logo lớn icon và feature graphic. | Thông tin trùng/visual kém. | Visual bổ sung giá trị/brand. |
| Dùng ba màn splash/loading cho ảnh đầu. | Không chứng minh chức năng. | UI tác vụ chính ngay từ ảnh đầu. |
| Tạo tám ảnh giống nhau cho đủ slot. | Low-value creative, kém trải nghiệm. | 2–8 ảnh độc lập; ưu tiên chất lượng. |
| Phóng to ảnh điện thoại thành tablet. | Giao diện giả khác app trên tablet. | Chụp adaptive UI thật. |
| Xem yêu cầu phone áp dụng mọi thiết bị. | Sai đối với TV/Wear/foldable/XR. | Device-specific Play Help specs. |
| Kéo giãn ảnh 320×1000 để đúng ratio. | UI sai hình, khó đọc. | Capture/export đúng kích thước/ảnh thật. |
| Xuất PNG có alpha cho screenshot yêu cầu PNG24. | Có thể fail technical validation. | Bỏ alpha đúng format từ ảnh nguồn. |
| Chỉ kiểm file size/dimensions mà bỏ source rights. | Vi phạm bản quyền dù hình đạt chuẩn. | Rights record/consent. |
| Chụp dữ liệu khách hàng rồi blur vội. | PII có thể vẫn ở source/metadata/cloud history. | Synthetic fixtures ngay từ đầu. |
| EXIF còn GPS thật. | Rò địa điểm riêng tư. | Remove metadata/capture synthetic. |
| Screenshot chứa email/OTP notification. | Public information leak. | Device test sạch, manual privacy review. |
| Mock screenshot bổ sung nút app chưa có. | App depiction không trung thực. | Chỉ chỉnh presentation không giả capability. |
| Dùng stock photo một mình như screenshot. | Không phản ánh actual in-app experience. | Captured app UI foreground. |
| Gắn đánh giá user/award bịa vào ảnh. | Misleading testimonials/rankings. | Loại; chỉ claims thật và theo policy. |
| Chèn CTA “Install now” lên ảnh/video. | Không đúng promo guidance. | Nêu giá trị/screen tự nhiên. |
| Video YouTube private/age-restricted. | Không hiển thị trên Play. | Public/unlisted/embeddable/no ads. |
| Video có nhạc không có quyền trên YouTube. | Claim copyright/ads gây lỗi Play. | License audio/video rights. |
| Video có 20 giây logo trước gameplay/UI. | Người dùng không thấy sản phẩm. | Actual experience xuất hiện đầu tiên. |
| Alt text copy nguyên short description cho mọi ảnh. | Screen reader không hiểu từng màn. | Alt text cụ thể theo UI. |
| Alt text nói AI trong ảnh offline draft. | Mô tả sai, accessibility defect. | Đọc ảnh thực rồi viết đúng. |
| Dịch mỗi chữ trên ảnh, UI vẫn khác locale đích. | Inconsistent localization. | Capture app locale, review UI/overlay. |
| App US không bật feature nhưng custom listing quảng cáo. | Claim-to-cohort mismatch. | Targeting/copy đúng availability. |
| Tạo custom listing để lách policy. | Vẫn bị áp chính sách và review. | Mọi variant phải trung thực. |
| A/B test thay cả icon và mô tả rồi chỉ ghi icon tăng CTR. | Attribution không hợp lệ. | Test một yếu tố khi cần xác định nguyên nhân. |
| Tăng CTR bằng feature giả rồi coi là thành công. | Policy risk, uninstall/retention xấu. | Mọi experiment variants phải đúng sản phẩm. |
| Coi unique install clicks bằng completed installs. | Sai mẫu số và hiệu quả. | Đọc định nghĩa metric theo report 2026. |
| So conversion trước/sau thay đổi định nghĩa. | Mô hình trend sai. | Chuẩn hóa metrics/cohort/time window. |
| Save listing rồi thông báo “đã live”. | Pending review có thể chưa hiển thị. | Check approved/published/public page status. |
| Upload asset trên test track rồi nghĩ public không thấy. | Main listing shared across tracks. | Review visibility, cohort/feature availability. |
| Rollback bằng thay ảnh mà không xử lý PII đã public. | Cache/ảnh copy vẫn có thể tồn tại. | Incident response và provider remediation. |
| Không ghi phiên bản build/locale/asset revision. | Lỗi khó tìm, nội dung drift sau release. | Manifest + claim ledger + approval. |
| Chỉ dựa script sharp/Node để tuyên bố policy PASS. | Linter không thấy IP/false feature. | Multi-gate QA + Console review. |
| Bỏ qua reviewer login/permissions. | Google không thể truy cập feature. | App access hợp lệ qua Console. |
| Xóa disclaimer về tính năng cần account/permission để tăng CTR. | User kỳ vọng sai. | Viết rõ điều kiện thực, không gian dối. |

## 30. Checklist trước khi gửi thay đổi lên Google Play

### 30.1. Product truth và metadata

- [ ] Tên ứng dụng phản ánh brand và không giả mạo tổ chức khác.
- [ ] Name ≤30, short description ≤80, full description ≤4.000 theo bộ đếm Play Console.
- [ ] Không có emoji/badge/ranking/keyword stuffing/CTA trái metadata guidelines.
- [ ] Một câu short copy giải thích chức năng thực trên thiết bị nhỏ.
- [ ] Full description nêu đối tượng, tác vụ, lợi ích và điều kiện sử dụng quan trọng.
- [ ] Mỗi claim nối được với feature, build, user role, region/flag và test evidence.
- [ ] Không đề cập FEATURE-999 AI chưa phát hành.
- [ ] Offline/camera/location được mô tả đúng network/background/permission semantics.
- [ ] Không bảo đảm tuyệt đối về dữ liệu, bảo mật, thời gian hoặc pin khi không có bằng chứng.
- [ ] App name, launcher/brand và support website không mâu thuẫn.
- [ ] Release notes riêng, không thay full description bằng changelog kỹ thuật.
- [ ] Dùng ngôn ngữ tự nhiên, không nhồi từ khóa hoặc ngữ pháp khó hiểu.

### 30.2. Icon và feature graphic

- [ ] Play icon 512×512 PNG32 alpha, file không quá 1.024 KB.
- [ ] Không dùng JPEG/ảnh launcher độ phân giải thấp để thay Play icon.
- [ ] Icon đọc được ở thumbnail, tương phản trên light/dark backgrounds.
- [ ] Không dùng badge thông báo/xếp hạng/giá/chứng nhận giả.
- [ ] Feature graphic 1024×500 JPEG hoặc PNG24 không alpha.
- [ ] Brand/visual focus ở trung tâm, nội dung không bị crop/overlay.
- [ ] Không có logo Google Play, nhãn hiệu/nhân vật third party chưa được cấp quyền.
- [ ] Không lạm dụng chữ nhỏ, hình quá rối hoặc lặp logo quá lớn.
- [ ] Asset source/licensing và revision được lưu trong inventory.
- [ ] Các biến thể vi/en có quyền/brand/meaning được duyệt.

### 30.3. Phone screenshots và device assets

- [ ] 2–8 phone screenshots, đúng file format và ≤8 MB mỗi ảnh.
- [ ] Mỗi chiều 320–3840 px và ratio ≤2,3 theo mục screenshot chung.
- [ ] Bốn ảnh ≥1080×1920/tỉ lệ phù hợp nếu muốn đáp ứng khuyến nghị promo.
- [ ] Mỗi ảnh phản ánh actual app UI, không mockup feature chưa có.
- [ ] Ba ảnh đầu thể hiện tác vụ quan trọng, không chỉ splash/login.
- [ ] Ảnh có storyline rõ, hạn chế lặp và hạn chế caption che UI.
- [ ] Không kéo giãn, không pixelated và không crop mất chức năng.
- [ ] Status bar/notifications sạch, tài khoản fixture, không PII.
- [ ] EXIF/metadata vị trí và ảnh nguồn được kiểm.
- [ ] Dữ liệu/công trình/hình ảnh có quyền sử dụng lại trên Google Play.
- [ ] Ảnh tablet/foldable/Wear/TV/XR chỉ theo form factor được hỗ trợ.
- [ ] Đã đọc device-specific asset requirements tại ngày xuất bản.
- [ ] Asset dùng đúng build/feature flag, không nhầm màn dev với release.
- [ ] Alt text mô tả đúng screenshot, ≤140 ký tự theo khuyến nghị.
- [ ] Ngôn ngữ/cỡ chữ/khả năng đọc được kiểm trên devices/bề mặt preview.

### 30.4. Preview video nếu chọn có

- [ ] YouTube URL hợp lệ, không dùng playlist/channel làm video.
- [ ] Video public/unlisted, embeddable, không age restricted.
- [ ] Tắt ads/monetization theo yêu cầu, kiểm copyright claims.
- [ ] Cảnh đầu là actual app experience, không chỉ logo.
- [ ] Giao diện và tính năng hiện trong video đúng bản phát hành.
- [ ] Chữ/subtitles/audio được bản địa hóa hoặc trình bày dễ hiểu khi tắt tiếng.
- [ ] Không chèn “Tải ngay”, ranking giả, hình video không có quyền.
- [ ] Thumbnail/feature graphic đồng bộ và đọc được khi Play overlay nút play.
- [ ] Nếu chưa đạt thì bỏ video thay vì dùng clip không hợp lệ.

### 30.5. Localization và custom listings

- [ ] Locale mặc định rõ; bản vi/en có owner và ngày duyệt.
- [ ] Localized short/full và UI/screenshot overlay cùng ngôn ngữ.
- [ ] Alt text được dịch theo hình thực, không clone từ mô tả ngắn.
- [ ] Thời gian/ngày/tháng/đơn vị/địa danh fake phù hợp locale.
- [ ] Long-text overflow và thumbnail crop kiểm từng ngôn ngữ.
- [ ] Country targeting chỉ dùng nơi sản phẩm được phân phối/hỗ trợ.
- [ ] Custom listing claims đúng capability/role/feature flags của target.
- [ ] Test fallback khi không có một bản dịch/asset riêng.
- [ ] Không dùng custom listing để phát thông tin policy sai.
- [ ] A/B variants đều tuân thủ policy và phản ánh app thật.

### 30.6. App content, privacy và hỗ trợ

- [ ] Privacy policy URL public, hợp lệ, phản ánh dữ liệu thực.
- [ ] Data safety chính xác, bao gồm dữ liệu do SDK thu thập/chia sẻ.
- [ ] Ads, audience/content rating và các khai báo khác được review.
- [ ] App access/reviewer login test được cấp đúng nơi, không public secrets.
- [ ] Đăng nhập/account deletion/retention đúng những quy định có liên quan.
- [ ] Camera/location/notification permissions khớp runtime và copy.
- [ ] Developer contact email được theo dõi, không thuộc nhân sự đã nghỉ.
- [ ] Terms/license/trademark/consent của ảnh, nhạc, icon được ghi.
- [ ] Không có địa chỉ, token, user data hoặc third-party branding chưa được phép.
- [ ] Sự cố PII đã xử lý theo incident process, không chỉ thay ảnh.

### 30.7. Release, review và đo lường

- [ ] Asset manifest có build, locale, source, hash, reviewer, revision.
- [ ] Claim ledger có trạng thái `shipped`/`not shipped` và evidence.
- [ ] Play Console upload/save được phân biệt review/publish/live.
- [ ] Pending changes được owner theo dõi, không tự báo đã live.
- [ ] Listing đang public phản ánh bản app thực có sẵn cho user/cohort.
- [ ] Official store review feedback được giải quyết đúng nguyên nhân.
- [ ] Sau public kiểm trang trên locale/device/kênh được hỗ trợ.
- [ ] Nếu thay asset khẩn cấp có rollback/incident/takedown runbook.
- [ ] CTR/unique clicks/installs/retention có định nghĩa, mẫu số và giai đoạn.
- [ ] A/B test có giả thuyết, randomization, confidence/MDE/verdict phù hợp.
- [ ] Chỉ báo PASS khi test thực; phần chưa có Console/device evidence ghi INCONCLUSIVE.
- [ ] Nội dung được review lại mỗi khi UI/feature/privacy policy thay đổi.
## 31. Bộ 40 câu hỏi tự kiểm tra và đáp án

### 31.1. Câu hỏi

**Câu 1.** Vì sao store listing Android phải được kiểm cùng build chứ không chỉ gửi cho designer tự soạn?

**Câu 2.** App name hiển thị trên Google Play khác Android application ID như thế nào?

**Câu 3.** Giới hạn ký tự app name, short description và full description theo Play Console là bao nhiêu?

**Câu 4.** Vì sao đếm độ dài bằng UTF-8 byte size dễ sai với tiếng Việt?

**Câu 5.** Mô tả ngắn nên ưu tiên cấu trúc thông tin nào?

**Câu 6.** Một short description 60 ký tự có “#1, tốt nhất, tải ngay” có mặc nhiên hợp lệ không?

**Câu 7.** Mô tả đầy đủ nên trình bày những nhóm thông tin nào?

**Câu 8.** Vì sao không được đưa FEATURE-999 chưa phát hành vào screenshot?

**Câu 9.** “Có lưu nháp offline” khác “đồng bộ ngay cả khi app bị force-stop” như thế nào?

**Câu 10.** Vì sao claim “không thu thập bất kỳ dữ liệu nào” cần kiểm cả SDKs?

**Câu 11.** Google Play app icon yêu cầu file/kích thước nào?

**Câu 12.** Google Play feature graphic yêu cầu kích thước/file/alpha nào?

**Câu 13.** Play icon có bắt buộc giống hệt Android launcher/adaptive icon bên trong APK không?

**Câu 14.** Phone screenshot tối thiểu/tối đa bao nhiêu ảnh, file format và dung lượng thế nào?

**Câu 15.** Các giới hạn kích thước cạnh và tỷ lệ dài/ngắn screenshot chung là gì?

**Câu 16.** Với 320×1000, ratio bao nhiêu và có hợp lệ theo ngưỡng 2,3 không?

**Câu 17.** Vì sao nhóm app có thể nên chuẩn bị ít nhất bốn screenshot 1080×1920 dù tối thiểu là hai?

**Câu 18.** Tại sao không thể phóng to screenshot phone thành tablet mà vẫn gọi là trải nghiệm thực?

**Câu 19.** Bộ ảnh SS-01–SS-06 có lợi ích gì so với chụp sáu màn bất kỳ?

**Câu 20.** Có thể vẽ một nút “AI tự động báo cáo” vào screenshot để nói về roadmap không?

**Câu 21.** Kể ít nhất năm loại dữ liệu cần loại khỏi screenshots public.

**Câu 22.** Vì sao nên tạo dữ liệu tổng hợp trước khi chụp thay vì blur ảnh sản xuất?

**Câu 23.** EXIF của ảnh JPEG có thể gây rò dữ liệu gì?

**Câu 24.** Vì sao ảnh có kích thước đúng vẫn có thể vi phạm chính sách Google Play?

**Câu 25.** Feature graphic đặt slogan sát mép có rủi ro gì?

**Câu 26.** Preview video cho app thông thường có bắt buộc không? Google Play nhận qua đâu?

**Câu 27.** Video preview có thể dùng YouTube private, age-restricted và có ads không?

**Câu 28.** Alt text cho screenshot nên mô tả những gì và guideline độ dài bao nhiêu?

**Câu 29.** Alt text trên Play có thay thế kiểm TalkBack trong ứng dụng không?

**Câu 30.** Localized listing tiếng Anh có cần xem lại screenshot UI tiếng Việt hay chỉ dịch short text?

**Câu 31.** Main listing và custom store listing khác nhau điểm nào?

**Câu 32.** Vì sao custom listing không được quảng cáo một tính năng chưa có cho country cohort mục tiêu?

**Câu 33.** Store listing experiments cần kiểm soát điều gì để có thể quy tác động cho một asset?

**Câu 34.** Google Play listing performance mới trong năm 2026 thay đổi cách diễn giải “conversion” thế nào?

**Câu 35.** 150 clicks/3000 impressions có CTR bao nhiêu?

**Câu 36.** A=5%, B=4% có chênh tuyệt đối và chênh tương đối bao nhiêu?

**Câu 37.** Vì sao CTR cao hơn trong một snapshot chưa bảo đảm variant thắng có ý nghĩa thống kê?

**Câu 38.** Data safety, privacy policy và mô tả ứng dụng phải nhất quán ở những điểm nào?

**Câu 39.** Sau khi Save nội dung trong Play Console, có thể ngay lập tức thông báo listing đã live không?

**Câu 40.** Nêu điều kiện tối thiểu để coi `ASSET-REV-03` sẵn sàng gửi Google Play và tiêu chí đánh dấu đã phát hành thành công.

### 31.2. Đáp án và lý giải

1. Vì copy/screenshots là lời hứa công khai về behavior thực. Chúng phải khớp REL-42/feature flags/user role/OS/permission, build cũ đang phân phối và policy; designer không thể tự xác nhận background sync/data flow.

2. App name là tên hiển thị có thể bản địa hóa; application ID là identity package dùng Android/Google Play update/distribution. Đổi app name không tự đổi package; đổi application ID có thể thành app khác.

3. **30 ký tự** cho app name, **80** cho short, **4.000** cho full description theo Play Console Help được kiểm khi soạn bài; Play Console hiện hành xác nhận cuối cùng.

4. Unicode tiếng Việt có thể dùng nhiều bytes cho một ký tự; code point/grapheme/normalization cũng có thể khác. Không dùng `Buffer.byteLength` làm số ký tự của Play Console.

5. Một câu rõ **việc người dùng làm và lợi ích**; không keyword stuffing và không CTA/ranking giả. Nội dung vẫn hiểu được nếu hiển thị ở nơi khác ngoài detail page.

6. Không. Số ký tự hợp lệ chỉ là một gate; ranking/call-to-action/format gây hiểu lầm và tính năng giả vẫn có thể vi phạm metadata policy.

7. Người dùng mục tiêu, tác vụ chính, giá trị nổi bật, cách sử dụng, quyền/điều kiện offline/network/account khi quan trọng; không biến thành changelog.

8. FEATURE-999 chưa có trong build, ảnh giả tạo kỳ vọng sai và rủi ro vi phạm metadata/deceptive behavior, dù hình được thiết kế đẹp và có label “sắp ra mắt”.

9. Offline draft là persistence local được kiểm; background sync phụ thuộc network, trạng thái app, OS scheduling/power restrictions và server. Không đảm bảo exact deadline khi app bị force-stop/khóa máy.

10. SDK analytics, crash reporting, location/camera/network có thể collect/share dữ liệu, kể cả khi developer không trực tiếp gọi API đó; Data safety và privacy phải phản ánh data flows thực.

11. **PNG 32-bit có alpha, 512×512 px, tối đa 1.024 KB** theo Google Play preview-assets page.

12. **1.024×500 px, JPEG hoặc PNG 24-bit không alpha**.

13. Không. Launcher/adaptive icon trong app có resource requirements khác; Play icon là ảnh high-resolution upload riêng, chỉ cần nhất quán brand.

14. **2–8 phone screenshots**, PNG/JPEG, **≤8 MB mỗi ảnh** theo hướng dẫn hiện hành; còn phải đủ content/device requirements.

15. Cạnh nhỏ nhất 320, lớn nhất 3.840 px; tỷ lệ cạnh dài/cạnh ngắn **≤2,3** trong mục requirements chung, cùng đúng format/alpha.

16. \(1000/320=3{,}125\), lớn hơn 2,3 nên **không đạt ratio**. Không kéo giãn/cắt hỏng UI; chụp lại/export đúng thiết bị.

17. Ít nhất bốn ảnh chất lượng cao, tỉ lệ/size phù hợp là **khuyến nghị/điều kiện cho một số bề mặt đề xuất lớn**; tối thiểu publication chung không biến thành bốn, và không bảo đảm được featured.

18. Hình stretch không cho thấy UI app adaptive trên tablet và có thể tạo ấn tượng sai; test/capture thật form factor tương ứng.

19. Storyboard biến ảnh thành hành trình chức năng, mỗi ảnh có user value/claim/evidence/locale, tránh sáu màn trùng hoặc ảnh đầu chỉ splash.

20. Không. Roadmap/mô phỏng không được tạo như screenshot app đang có; chỉ mô tả capabilities đã phát hành đúng build/cohort.

21. Ví dụ tên, email, số điện thoại, địa chỉ/tọa độ GPS, ảnh khuôn mặt/biển số, thông báo riêng tư, hóa đơn, OTP/token và customer identifiers.

22. Blur có thể không che hết hoặc dữ liệu vẫn còn trong ảnh source/history/EXIF; fake sandbox data từ đầu giảm nguy cơ public leak và cũng tái lập screenshot.

23. GPS/location, camera device/timestamp và các metadata khác có thể gây lộ địa điểm, con người/tổ chức hoặc thời gian chụp.

24. Policy còn có tính trung thực, bản quyền/trademark, dữ liệu cá nhân, nội dung không phù hợp, khả năng đọc và device-specific constraints.

25. Có thể bị Google Play crop/overlay trên các surfaces, khiến text mất hoặc khó đọc; cần center focus/safe area/preview.

26. Không bắt buộc cho app thông thường; nhập YouTube URL hợp lệ (không playlist/channel URL) trong Play Console khi muốn dùng.

27. Không. Theo Play help video phải public/unlisted, embeddable, không age restricted, tắt ads/monetization theo rule và kiểm quyền tác giả.

28. Mô tả nội dung UI quan trọng, mục đích/trạng thái màn; không lặp marketing/không nói tính năng không có. Google khuyến nghị **≤140 ký tự**.

29. Không. Alt text ở listing phục vụ accessibility của ảnh Play; TalkBack/semantics/contrast/touch target trong app phải test riêng.

30. Cần kiểm UI/ngôn ngữ/overlay/alt text/timestamp/đơn vị và fallback theo locale; dịch short text không đủ nếu ảnh vẫn chứa nội dung sai ngôn ngữ.

31. Main listing làm baseline; custom listing có thể nhắm segments/regions/traffic theo khả năng Play Console. Cả hai chịu cùng yêu cầu accuracy/policy.

32. User ở cohort đó không truy cập feature; claim thành misleading. Sửa targeting/copy hoặc hoàn thiện product rollout trước khi nêu tính năng.

33. Hypothesis, metric definition, audience randomization, traffic/country/language, confidence/MDE, và khi cần quy riêng tác động hãy thay một asset/group một lúc.

34. Play chuyển nhiều báo cáo listing theo hướng **unique intent clicks/impressions/CTR** vào năm 2026; không coi đó là completed installs hoặc so với số đo cũ không chuẩn hóa.

35. \(150/3000\times100\%=\boxed{5\%}\).

36. \(5\%-4\%=\boxed{1\text{ điểm phần trăm}}\). Tương đối với B là \((5-4)/4\times100\%=\boxed{25\%}\).

37. Có thể do ngẫu nhiên, khác sample/country/channel/campaign/seasonality hoặc thiếu confidence; cần kết quả experiment đã điều chỉnh thống kê và đọc theo target metric thực.

38. Cùng nói thật về camera/ảnh/vị trí, SDK data collection/sharing, encryption/retention/deletion, quyền user và bên nhận dữ liệu; copy không thay phần khai báo bắt buộc.

39. Không. Save có thể chưa được review/approved/live; kiểm Publishing overview/managed publishing/public listing với quyền và thời điểm thực trước thông báo.

40. Trước submit: metadata trong giới hạn, assets đúng specs/hợp pháp/không PII, claim-to-build QA, privacy/Data safety, localization/alt text, reviewer access và owner approval. Sau submit: Play review/approved/live, trang public đúng locale/device/cohort và không có mismatch mới được báo hoàn tất.
## 32. Nguồn chính thức, cách cập nhật thông số và giới hạn bài học

### 32.1. Google Play store listing và creative

- [Play Console Help — Create and set up your app](https://support.google.com/googleplay/android-developer/answer/9859152): app name/short/full description 30/80/4.000, main listing, store presence, category/contact và quy trình thiết lập.
- [Play Console Help — Add preview assets to showcase your app](https://support.google.com/googleplay/android-developer/answer/9866151): icon, feature graphic, phone/tablet/foldable/Wear/TV/Automotive/XR screenshots, preview video, alt text, content policy và recommended marketing quality.
- [Play Console Help — Metadata](https://support.google.com/googleplay/android-developer/answer/9898842): metadata phản ánh thực tế, chống keyword spam, deceptive rankings, fake badges, inappropriate content và brand impersonation.
- [Play Console Help — Best practices for your store listing](https://support.google.com/googleplay/android-developer/answer/13393723): nội dung mô tả, thông điệp, screenshots và cách xử lý vi phạm.
- [Play Console Help — Manage assets with Asset Library](https://support.google.com/googleplay/android-developer/answer/16386748): upload/quản lý/dùng lại screenshots, feature graphics/icons qua main/custom listings, experiments và events.
- [Android Developers — Capture app screenshots for Google Play](https://developer.android.com/google/play/requirements/screenshots-android-cli): cách chuẩn bị/capture screenshot theo UI và form factor; đối chiếu tài liệu hiện hành khi dùng tooling mới.
- [Android Developers — Adaptive app quality guidelines](https://developer.android.com/docs/quality-guidelines/adaptive-app-quality): large/foldable/Chromebook UI quality, điều kiện cho trải nghiệm thực.

### 32.2. Languages, custom listings và experiments

- [Play Console Help — Translate and localize your app](https://support.google.com/googleplay/android-developer/answer/9844778): ngôn ngữ listing, assets tùy locale, bản dịch người/máy và fallback.
- [Play Console Help — Create custom store listings](https://support.google.com/googleplay/android-developer/answer/9867158): targeting theo nhóm/quốc gia/traffic, giới hạn/khả năng và translations cho custom listing.
- [Play Console Help — Run A/B tests on your store listing](https://support.google.com/googleplay/android-developer/answer/12053285): experiments, variants, target unique clicks, MDE/confidence, kết quả và tối ưu một nhóm asset.
- [Play Console Help — Understand and grow your app's user base](https://support.google.com/googleplay/android-developer/answer/9859173): định nghĩa impressions, unique clicks, CTR và thay đổi báo cáo trong 2026.
- [Play Console Help — View app statistics](https://support.google.com/googleplay/android-developer/answer/139628): số liệu installs/reviews/crashes và các trang thống kê khác, phân biệt với intent clicks.

### 32.3. App content, privacy và các khai báo liên quan

- [Play Console Help — Prepare your app for review](https://support.google.com/googleplay/android-developer/answer/9859455): privacy policy, ads, app access, content rating/target audience và policy declaration trước release.
- [Play Console Help — Provide information for Google Play's Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469): data collection/sharing/security, trách nhiệm đối với SDK và tính chính xác form.
- [Play Console Help — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311): nghĩa vụ privacy policy, user data security/transparency và quyền liên quan.
- [Play Console Help — Manage target audience and app content settings](https://support.google.com/googleplay/android-developer/answer/9867159): age groups, permissions/disclosures phù hợp đối tượng.
- [Google Play Developer Policy Center](https://play.google.com/about/developer-content-policy/): chính sách đầy đủ và thay đổi áp dụng theo loại ứng dụng/vùng.

### 32.4. Lưu ý quan trọng về nguồn và cập nhật

1. **Dữ liệu kỹ thuật trong bài được tham khảo từ trang trợ giúp Google Play hiện hành khi soạn (15/12/2026)**. Google có thể thay đổi tên menu, chính sách, kích thước asset, device classes, metrics và yêu cầu review; khi publish phải đối chiếu **Play Console thực và tài liệu mới nhất**. Nếu policy summary và full policy khác nhau, **full policy** có hiệu lực.
2. Một trang Help có thể đồng thời nêu **minimum required** và **highly recommended**. Ví dụ 2–8 ảnh phone là yêu cầu listing; ≥4 ảnh high-res 9:16 cho một số bề mặt quảng bá là khuyến nghị/eligibility. Không tự nâng một khuyến nghị thành quy định Google áp dụng mọi sản phẩm.
3. **Bài là Knowledge STEP 4**, không đăng nhập Google Play, không tạo ứng dụng thật, không upload icon/feature graphic, không chụp screenshot thật hoặc video YouTube, không biên dịch/chạy Android build/Node `sharp` script, không thực hiện A/B experiments, không qua Content QA STEP 6.
4. `APP-101`, `REL-42`, `CL-01..03`, `FEATURE-101..999`, `SS-01..08`, `LIST-vi`/`LIST-en`, `ASSET-REV-03`, users và contact trong ví dụ là **fixture/placeholder đào tạo**, không tương ứng app hoặc dữ liệu khách hàng thật.
5. Các mô tả vi/en, full text và storyboard **chỉ là bản soạn mẫu**; phải được xác minh bằng build, Data safety, privacy policy và legal rights trước public release. Không copy các claim có điều kiện vào product khác mà không kiểm feature.
6. Các hàm JavaScript đếm code points và inspect image metadata là **ví dụ học kỹ thuật**, không phải chính sách đầy đủ hoặc implementation đã chạy. Đếm Unicode và cách hiểu 8MB/1024KB có thể khác Play Console; Play thực mới có thẩm quyền kiểm form.
7. Không được tự mô phỏng Play review bằng việc điền `status: approved` vào manifest. Bài chỉ hướng dẫn state và test cases; **không** tuyên bố Google đã approved nội dung.
8. Google Play Store listing metrics trong năm 2026 có thay đổi nhằm nhấn mạnh **unique install/open intent clicks**; không trộn completed installs của định nghĩa cũ với clicks mới để tạo báo cáo tăng trưởng giả.
9. Alt text và localized creative không thay runtime accessibility/internationalization tests. Một ảnh hợp lý về marketing có thể vẫn là bản chụp từ UI có lỗi chữ quá nhỏ, permission flow sai hoặc data loss.
10. Privacy policy, data collection/sharing và license/consent dùng ở sản phẩm thực cần được owner/privacy/legal kiểm; ví dụ trong bài không là tư vấn pháp lý hay xác nhận tuân thủ cho một app cụ thể.

## 33. Tổng kết: lời hứa trên Google Play phải trùng trải nghiệm Android thực

### 33.1. Bảy nguyên tắc nhớ lâu

1. **Bắt đầu từ product truth:** Android build/feature flags/permissions/offline behavior xác định nội dung được phép nói.
2. **Ngắn và rõ:** app name 30, short 80, full 4.000 chỉ là giới hạn; độ hiểu đúng và policy mới tạo niềm tin.
3. **Ảnh thực trước ảnh đẹp:** screenshots mô tả actual app UI, dùng synthetic data, ghi build/locale/rights và có QA.
4. **Đúng asset type:** Play icon, feature graphic, phone/tablet/foldable và preview video có quy cách khác nhau; tách bắt buộc khỏi khuyến nghị.
5. **Địa phương hóa theo trải nghiệm:** dịch copy, UI, overlays, alt text và xem target cohort, không chỉ thay một chuỗi tên ứng dụng.
6. **Nội dung gắn với privacy:** Data safety, privacy URL, ads, account access và backend data flows phải cùng một sự thật.
7. **Phát hành có chứng cứ:** Save/submit/review/approved/live khác nhau; số CTR có mẫu số và có thể chưa chứng minh hiệu quả thống kê.

### 33.2. Chuỗi quyết định rút gọn

~~~mermaid
flowchart TD
  BUILD[Identify released Android build and true capabilities] --> CLAIM[Build claim ledger and audience scope]
  CLAIM --> COPY[Write name, short/full descriptions per locale]
  COPY --> VISUAL[Capture real screenshots and create approved graphics]
  VISUAL --> VALID[Check text limits, formats, sizes, privacy, rights and alt text]
  VALID --> CONFORM{Claims, Data safety and app access consistent?}
  CONFORM -->|No| FIX[Correct product, copy, permissions or declarations]
  FIX --> VALID
  CONFORM -->|Yes| SUBMIT[Submit authorized Play Console changes]
  SUBMIT --> REVIEW{Approved and live in target locale/cohort?}
  REVIEW -->|No| INVESTIGATE[Address feedback and pending publishing state]
  REVIEW -->|Yes| MEASURE[Check public listing, clicks, retention and drift]
  MEASURE --> UPDATE[Revision/owner review when feature or policy changes]
~~~

### 33.3. Tám câu hỏi trước khi gửi trang ứng dụng

~~~text
What can REL-42 really do for the user right now?
Does every line of copy have a corresponding verified feature?
Are the icon, feature graphic and screenshots compliant by device type?
Do the screenshots show the actual interface with synthetic safe data?
Are assets licensed, localized, legible and described by appropriate alt text?
Are Data safety, privacy policy, app access and listing claims consistent?
Have we distinguished saved, under review, approved and publicly live?
Are reported clicks/CTR from well-defined and comparable populations?
~~~

**Kết luận:** chuẩn bị trang ứng dụng, ảnh chụp và nội dung mô tả không chỉ là công việc “điền ba ô và tải vài tấm hình”. Đó là quy trình chuyển **khả năng Android đã kiểm chứng** thành một lời hứa rõ ràng cho người dùng, tuân thủ yêu cầu kỹ thuật Google Play và bảo vệ danh tính, dữ liệu, thương hiệu. Khi nhóm có **claim ledger, nội dung vi/en được duyệt, screenshot storyboard chụp từ build thật, asset manifest có bản quyền/không PII, Data safety nhất quán và cổng review trước/sau publish**, ứng dụng có thể được giới thiệu hấp dẫn **mà không đánh đổi tính trung thực, khả năng tiếp cận và sự tin cậy của người dùng**.
