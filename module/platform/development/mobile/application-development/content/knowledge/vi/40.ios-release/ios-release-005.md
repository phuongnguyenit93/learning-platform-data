# Chuẩn bị mô tả, ảnh chụp, thông tin hỗ trợ và ghi chú rà soát

> **Chương:** Phát hành iOS  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc hoặc giải pháp đa nền tảng khi phù hợp, có xét vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền.  
> **Mục tiêu:** Tạo bộ **App Store Connect metadata** trung thực, nhất quán với bản iOS được nộp: mô tả sản phẩm, bản địa hóa, ảnh chụp ứng dụng, thông tin hỗ trợ và quyền riêng tư; chuẩn bị **App Review Information** giúp reviewer đăng nhập, truy cập tính năng và hiểu các luồng cần điều kiện đặc biệt; lập QA, xử lý yêu cầu bổ sung và giữ bằng chứng theo từng phiên bản.  
> **Phạm vi:** App Store iOS/iPadOS, TestFlight ở nơi có liên quan và các vai trò phối hợp với website hỗ trợ/backend. Giao diện App Store Connect, giới hạn ký tự/ảnh, kích thước ảnh và chính sách Apple thay đổi theo thời điểm và loại app; người phát hành **phải đối chiếu trang App Store Connect của app thực tế và tài liệu Apple hiện hành**. Các URL, tài khoản và số liệu FieldNotes trong bài là **fixture giả, không phải tài khoản/dịch vụ đã tồn tại**. Không có thao tác nộp app, đăng nhập App Store Connect, chạy Xcode hoặc kiểm thiết bị trong bước soạn nội dung.

**Tình huống dẫn nhập.** FieldNotes là ứng dụng iOS ghi biên bản kiểm tra hiện trường: tạo nháp khi mất mạng, đính kèm ảnh được người dùng chọn, tùy chọn thêm vị trí, rồi gửi biên bản lên workspace có phân quyền. Nhóm chuẩn bị bản `2.6.0 (build 126)` cho App Store. Phần mô tả quảng cáo “đồng bộ tức thì trong mọi tình huống”, trong khi ảnh chụp lại hiển thị “Đang chờ đồng bộ”; trang hỗ trợ chuyển đến trang chủ không có hướng dẫn; reviewer mở app bị yêu cầu đăng nhập tài khoản nhân viên thật kèm MFA mà không có cách thử; tài khoản demo chỉ được đọc một báo cáo trống. Build có thể chạy tốt nhưng **reviewer không thể xác minh chức năng**, người dùng bị tạo kỳ vọng sai và đội hỗ trợ không có đường xử lý lỗi.

Bài học giải quyết câu hỏi: **người dùng thấy gì trên App Store; người rà soát cần gì để thử app; đâu là dữ liệu công khai và đâu là thông tin riêng dành cho reviewer; làm sao kiểm mọi nội dung khớp build, locale, quyền truy cập và đường hỗ trợ?** Chất lượng của bản phát hành là một hợp đồng gồm **binary, product-page metadata, chính sách dữ liệu và khả năng tái hiện chức năng** — không chỉ archive hoặc upload thành công.

## 1. Bốn bề mặt thông tin phải tách biệt

### 1.1. Trang sản phẩm App Store: thông tin cho người dùng

Tên app, subtitle, mô tả, từ khóa, ảnh chụp, app preview, phân loại, tuổi phù hợp, ngôn ngữ, liên kết hỗ trợ và các thông tin hiển thị khác giúp người dùng **quyết định cài đặt**. Nội dung phải trung thực về tính năng có mặt trong bản được nộp và điều kiện sử dụng — chẳng hạn FieldNotes cần tài khoản workspace để đồng bộ lên tổ chức.

### 1.2. App Review Information: thông tin cho đội rà soát

Thông tin liên hệ reviewer, demo account nếu app có login, ghi chú kỹ thuật/hướng dẫn thao tác, cách kích hoạt tính năng, thiết bị/phụ kiện cần thiết hoặc workflow đặc biệt được chuẩn bị trong App Store Connect theo trường được cung cấp. Đây **không phải đoạn quảng cáo công khai**. Không giả tất cả trường đều riêng tư tuyệt đối; chỉ nhập secrets/tài khoản demo qua giao diện phù hợp và theo policy của tổ chức.

### 1.3. What's New / release notes: thay đổi của một phiên bản

Ghi chú phiên bản hiển thị cho người dùng mô tả **điểm thay đổi thực có trong build được phân phối**, không phải nơi đưa mật khẩu demo cho reviewer. Không nhầm **What's New in This Version** với **App Review Notes** hay **TestFlight beta description/What to Test**, vì chúng phục vụ người đọc và giai đoạn khác nhau.

### 1.4. Support / privacy websites: nơi duy trì sau phát hành

Trang Support URL phải hữu ích khi người dùng gặp lỗi mà không mở được app; privacy policy URL giải thích cách xử lý dữ liệu khi chính sách yêu cầu. Hai trang không thể được thay bằng một ô “liên hệ reviewer” trong Console. Liên kết cần hoạt động lâu dài, nội dung nhất quán với data practices và thông tin tài khoản/đội hỗ trợ thật.

### 1.5. Bảng ranh giới thông tin

| Bề mặt | Độc giả | Nội dung phù hợp | Tuyệt đối tránh |
| --- | --- | --- | --- |
| App description/subtitle/screenshots | Người dùng App Store | Giá trị thật, điều kiện dùng, hình ảnh đúng build | Claim không có thật, ảnh dữ liệu khách hàng, secret |
| What's New | Người dùng đang cân nhắc cập nhật | Thay đổi/fix trong build này | Demo password, stacktrace, internal IDs |
| App Review Information | Apple reviewer | Demo access và luồng khó khám phá | Tài khoản nhân viên thật, token admin, câu quảng cáo thay hướng dẫn |
| Support website | Người cài app, có thể chưa đăng nhập | Cách liên hệ, FAQ, xử lý offline, tài khoản và quyền | Chỉ trang 404/login wall, dữ liệu khách hàng công khai |
| Privacy policy/App Privacy | Người dùng và App Review | Data collection, tracking, retention, third-party SDK | Khai sai/thiếu data flow thực |
| TestFlight beta notes | Người tham gia thử nghiệm | Bản thử, mục tiêu thử, bug reporting | Kết luận bản App Store chính thức đã qua review |

### 1.6. Hai loại “chấp thuận” khác nhau

App có thể upload/processing thành công mà metadata chưa đủ để submit; bản được reviewer chấp thuận có thể còn chờ **release/publishing** theo lựa chọn phát hành; TestFlight internal hoặc external beta có gate riêng. Không dùng “App Store Connect chấp nhận binary” như bằng chứng metadata, chính sách dữ liệu hoặc app đã public.

### 1.7. Metadata là hợp đồng có phiên bản

Một snapshot phát hành nên nối: `Bundle ID`, app version, `build number`, artifact/commit, locale, screenshots/previews, description/What's New, privacy answers, Support URL, review-access configuration và trạng thái review. Nếu dùng metadata cũ với build mới, một tính năng bị xóa vẫn có thể được quảng cáo hoặc reviewer test nhầm luồng.

### 1.8. Không dùng một bộ nội dung cho mọi loại app

Ứng dụng consumer có onboarding công khai khác ứng dụng quản trị B2B cần được tổ chức cấp quyền. Với FieldNotes, nên ghi rõ **cần workspace account** và cung cấp đường thử có quyền giới hạn cho reviewer; không giả thiết ứng dụng B2B có thể được dùng không đăng nhập hoặc buộc mọi người chia sẻ tài khoản thật.

## 2. Inventory trước khi soạn: bản build, tính năng và người chịu trách nhiệm

### 2.1. Định danh bản sẽ nộp

~~~yaml
# Chỉ là schema minh họa, không phải một file cần tạo thêm.
releaseRecord: FIELDNOTES-IOS-260
bundleId: com.example.fieldnotes.ios
marketingVersion: "2.6.0"
buildNumber: "126"
channel: app-store
reviewOwner: release-manager-role
productPageOwner: product-content-role
privacyOwner: privacy-review-role
supportOwner: support-operations-role
binaryProvenance: "<approved build/commit reference>"
metadataLocales: ["vi", "en"]
submissionState: "DRAFT"
~~~

Không nhập App Store Connect API private key, Apple Developer password, user data hoặc reviewer demo password vào bản inventory phát cho mọi người. Có thể lưu **key/credential reference** trong secret manager theo quyền.

### 2.2. Ma trận tính năng theo build

| Tính năng FieldNotes | Có trong bản 2.6.0? (fixture) | Điều kiện | Cần phản ánh ở đâu? |
| --- | --- | --- | --- |
| Tạo nháp khi offline | Có | Đã login workspace trước hoặc policy app cho phép | Mô tả, screenshot, review flow |
| Đồng bộ khi có mạng | Có | Auth/session, backend và tác vụ nền theo OS | Mô tả **không hứa thời điểm tức thì**, review notes |
| Chọn ảnh chứng cứ | Có | Người dùng chủ động chọn, quyền tài nguyên hợp lệ | Screenshot, data declaration, review guide |
| Vị trí một lần tùy chọn | Có | Permission user action; có fallback thủ công | Claim chính xác, purpose string, privacy answers |
| Chuyển tài khoản | Có | Workspace authorization | Reviewer demo A/B và test bảo mật |
| Thanh toán trong app | **Không** trong fixture | — | Không tự quảng cáo subscription hoặc điền sandbox IAP |
| Thiết bị đo BLE bên ngoài | **Không** trong fixture | — | Không bịa phụ kiện/hướng dẫn hardware |

Nếu sản phẩm thật khác fixture, sửa dữ kiện trước khi dùng copy hoặc checklist. Một description/ảnh không được dựa trên roadmap chưa được ship.

### 2.3. Bản địa hóa có thể khác thị trường

Ghi `primary locale`, các localized metadata đã thực sự thêm, thị trường phân phối và ngôn ngữ UI trong binary. App Store Connect có cơ chế fallback cho metadata không được dịch; **fallback hiển thị không đảm bảo app UI đã bản địa hóa**. Người làm nội dung phải kiểm cả ảnh chứa chữ lẫn đường support phù hợp ngôn ngữ.

### 2.4. Ai phê duyệt cái gì?

| Vai trò | Điều cần duyệt |
| --- | --- |
| Product/content | Claim, tên, subtitle, benefit, consistency |
| Mobile engineering | Tính năng thực, screenshots từ đúng build, availability |
| Privacy/security | Data practices, SDKs, consent, demo-account scope, sensitive screenshots |
| Support | Support URL, contact, hours/response channel, FAQ accuracy |
| Release owner | Version/build/locale/review readiness, submission và rollout |
| Legal/compliance nếu áp dụng | Trademarks, licenses, regulated claims, terms |

Một người có thể đảm nhiệm nhiều vai trò ở nhóm nhỏ, nhưng vẫn cần **ghi dấu phê duyệt và trách nhiệm xử lý**; không gộp mọi thứ thành “designer đã đưa ảnh là xong”.

### 2.5. Ma trận nguồn bằng chứng

~~~text
Product claim     -> feature demo/test on the candidate build
Screenshot        -> captured candidate app state + approved synthetic data
Support link      -> actual external URL reachability and content review
Privacy response  -> inventory of actual SDK/network/storage data flows
Review notes      -> reviewer steps reproduced with demo account
What's New        -> change list tied to version/build
Localization      -> native UI + metadata + screenshots + help coverage
~~~

Không chép claim từ brochure hoặc video marketing cũ mà không kiểm binary. Nếu một tính năng chưa sẵn sàng do feature flag, metadata phải phản ánh **trải nghiệm người dùng/reviewer được cung cấp thật**.

### 2.6. Lịch chuẩn bị hai chiều

Metadata không nên bắt đầu sau khi build đã gửi review. Tạo bản nháp copy, screenshot plan và support page sớm; trước submission **đóng băng phiên bản nội dung gắn với build**. Sau thay đổi quan trọng ở app, lặp lại review metadata/privacy/screenshots; không chỉ build lại IPA rồi nộp như cũ.

### 2.7. Không lẫn App Store Connect roles và credential kỹ thuật

Người nhập metadata cần quyền phù hợp trong App Store Connect; người tạo/cấp signing identity dùng quyền Apple Developer/certificates theo tổ chức; CI upload build có thể dùng App Store Connect API key scoped. `.p8` API private key **không phải** code-signing private key; không đưa secrets vào CSV metadata hoặc support website.

## 3. Các trường metadata và mục đích thực tế

### 3.1. App Name

Tên ứng dụng cần nhận diện được sản phẩm, không làm người dùng nhầm với thương hiệu khác, không nhồi từ khóa gây hiểu lầm. Tên hiển thị trên App Store và tên dưới biểu tượng trên Home Screen có thể đến từ **hai cấu hình khác nhau**; sau khi đổi nội dung, kiểm cả product page lẫn `CFBundleDisplayName`/localized app display name ở build iOS. Không hứa tên mới sẽ tự đổi tên ứng dụng trên thiết bị nếu binary không chứa cấu hình tương ứng.

### 3.2. Subtitle

Subtitle là phần giá trị ngắn giúp người dùng hiểu công dụng, không chỉ lặp lại App Name. Ví dụ: `Biên bản hiện trường, kể cả khi offline` — **chỉ sử dụng** nếu app thực sự cho tạo nháp khi không có mạng và mô tả rõ giới hạn cần đăng nhập/đồng bộ. Mỗi locale cần kiểm độ dài, cách cắt chữ và nghĩa; không đặt claim “miễn phí trọn đời” nếu pricing có thể thay đổi.

### 3.3. Description

Description giải thích **vấn đề, tính năng và điều kiện dùng**, theo văn phong phục vụ người đọc. Khác screenshot, description có thể mô tả quy trình bằng chữ. Tránh danh sách từ khóa rời rạc, nhồi tên đối thủ, claim về quyền riêng tư “không thu thập dữ liệu” khi app thực sự gửi reports/location/crash logs. Không gắn thông tin bắt buộc vào một hình mà người dùng đọc màn hình không thể tiếp cận.

### 3.4. Promotional Text

Promotional Text, khi trường được hỗ trợ, dành cho thông điệp có thời hạn như chương trình đang diễn ra hoặc highlight **đang đúng**. Quy tắc chỉnh sửa và giới hạn riêng cần kiểm trên App Store Connect. Không dùng để lách việc cung cấp ảnh/mô tả đúng build; một banner “hoạt động offline” vẫn phải đúng khả năng thực tế.

### 3.5. Keywords

Keywords bổ trợ khả năng khám phá; chọn thuật ngữ người dùng thật tìm, gắn đúng ứng dụng. Tránh lạm dụng thương hiệu không sở hữu, keyword cạnh tranh gây nhầm lẫn, hay tuyên bố về tính năng không có. Kiểm trường keyword **theo locale**, cú pháp và giới hạn hiện hành; không gửi một chuỗi quá dài rồi hy vọng Console tự sửa.

### 3.6. Category, age rating và nội dung được phép

Primary/secondary category, age rating questionnaire và thông tin nội dung liên quan cách app được phân loại, hiển thị và review. Chọn dựa trên **chức năng, nội dung do người dùng tạo và điều kiện sử dụng**. Một app ghi nhận ảnh hiện trường có thể lưu ảnh tùy chọn, nhưng không mặc định thuộc danh mục y tế/thiết bị an toàn; nếu thực sự có claim regulated, cần đánh giá chính sách/luật riêng.

### 3.7. What's New cho phiên bản cập nhật

Ví dụ với `2.6.0 (126)`:

> “Đã cải thiện khả năng giữ nháp khi chuyển giữa trạng thái có mạng và ngoại tuyến, đồng thời bổ sung thông báo rõ hơn khi một biên bản đang chờ đồng bộ. Chúng tôi cũng sửa một số lỗi hiển thị trên iPad.”

Chỉ dùng sau khi các thay đổi này thực sự có trong build. Tránh “đã sửa mọi lỗi” hoặc “đồng bộ ngay cả khi không có mạng”. Trường What's New và điều kiện bắt buộc có thể phụ thuộc đây là bản phát hành mới hay update; kiểm Console.

### 3.8. Support URL, Marketing URL, Privacy Policy URL

**Support URL** đưa người dùng đến nơi nhận trợ giúp; **Marketing URL** nếu có phục vụ thông tin quảng bá; **Privacy Policy URL** đưa tới chính sách dữ liệu. Chúng không tự thay thế nhau dù có thể cùng domain. Một trang chủ có nút “Contact” ẩn sau đăng nhập thường là support kém cho người đang không vào được app. Trang hỗ trợ cần cách liên hệ **không phụ thuộc vào việc mở app**.

### 3.9. Copyright và các thông tin định danh

Khai báo bản quyền và chủ sở hữu phải phản ánh quyền thật với nhãn hiệu/hình ảnh/code/media. Không đặt biểu tượng công ty đối tác hoặc logo chứng nhận không được phép trong screenshots. Địa chỉ, tổ chức và thông tin người bán có các yêu cầu hiển thị theo thị trường/chính sách riêng; chỉ nhập giá trị được chủ tài khoản duyệt.

### 3.10. “Public” và “private” không đo bằng tên field

Thông tin product page, screenshots và release notes là nội dung hướng tới công chúng; reviewer notes và demo access là thông tin vận hành có phạm vi riêng trong Console. **Không dùng description, release notes hoặc preview video để phát demo passwords, API tokens hay email khách hàng**. Không nhầm “private reviewer field” với nơi chứa production admin secrets; vẫn phải cấp quyền tối thiểu và có thể thu hồi.

### 3.11. App Store metadata và In-App Purchase metadata khác phạm vi

Nếu app có subscription, in-app purchase, in-app events hoặc custom product pages, các đối tượng metadata/ảnh/điều kiện review có thể **riêng**. Không áp nội dung review notes của app như lời giải thích đầy đủ cho một IAP mới đang chờ review. FieldNotes fixture **không có Billing**, nên mọi bảng IAP được đánh `N/A` có lý do; ứng dụng thật phải bổ sung product identifiers, test access và entitlement checks tương ứng.

### 3.12. Lược đồ quản lý nội dung

~~~yaml
version: "2.6.0"
build: "126"
bundleId: "com.example.fieldnotes.ios"
locale: "vi"
appName: "FieldNotes"
subtitle: "Biên bản hiện trường, cả khi offline"
descriptionRef: "<reviewed localized text artifact>"
whatsNewRef: "<changes verified against this build>"
supportUrlRef: "<approved live page>"
privacyPolicyRef: "<approved live page>"
screenshots:
  - deviceFamily: "iphone"
    assetRef: "<approved capture reference>"
    testedState: "draft_saved_offline"
reviewNotesRef: "<restricted reviewer-access instructions>"
status: "PENDING_QA"
~~~

Đây chỉ là **mô hình tư duy**, không phải định dạng import API đã được kiểm. Không tự tạo một tệp JSON/YAML khác trong quy trình worker này.

## 4. Viết mô tả đúng sản phẩm và dễ kiểm chứng

### 4.1. Cấu trúc bốn phần

Một description rõ ràng có thể theo thứ tự: **ai dùng → giá trị chính → workflow cụ thể → điều kiện và hỗ trợ**. Với FieldNotes: dành cho nhân viên hiện trường có workspace, ghi nháp offline, đính ảnh đã chọn, đồng bộ sau khi có mạng và quyền phù hợp, có trạng thái rõ khi chưa gửi. Không tuyên bố dịch vụ bảo đảm liên tục khi OS có thể trì hoãn background work.

### 4.2. Ví dụ đoạn mô tả tiếng Việt

> **FieldNotes — biên bản hiện trường có trạng thái rõ ràng**  
> Ghi nhanh nội dung kiểm tra khi đang ở hiện trường, ngay cả lúc kết nối không ổn định. Nháp được lưu trên thiết bị; ứng dụng cho biết biên bản nào đang chờ gửi và biên bản nào đã nhận xác nhận từ hệ thống.  
>  
> **Bạn có thể:** tạo và chỉnh sửa nháp, chọn ảnh chứng cứ, thêm vị trí khi chủ động cho phép, xem báo cáo thuộc workspace của mình và đồng bộ khi thiết bị có kết nối phù hợp.  
>  
> **Lưu ý:** Để truy cập báo cáo tổ chức và đồng bộ lên hệ thống, bạn cần tài khoản được cấp quyền. Một số thao tác nền có thể được iOS trì hoãn; bản ghi chưa được xác nhận vẫn hiển thị trạng thái chờ đồng bộ. Truy cập mục Trợ giúp để được hỗ trợ về tài khoản và dữ liệu ngoại tuyến.

Đoạn này là **mẫu biên tập**, không phải lời mô tả đã được product/legal phê duyệt. Với bản thực phải kiểm tính năng, copy tone, độ dài field và các thuật ngữ tiếng Việt/Anh tương ứng.

### 4.3. Ma trận “claim → bằng chứng”

| Claim | Kiểm trên build thật | Điều chỉnh khi chưa đúng |
| --- | --- | --- |
| “Tạo nháp khi offline” | Tắt mạng, tạo `D-17`, đóng mở app, nháp còn | Chỉ nói lưu tạm nếu không durable |
| “Đồng bộ” | Server trả receipt, UI chuyển PENDING→ACK | Không nói “đồng bộ tức thì” |
| “Ảnh chứng cứ” | iOS PhotosPicker, quyền hợp lệ, ảnh được gắn vào bản ghi | Nói “chọn ảnh” thay “tự chụp mọi lúc” nếu không có camera flow |
| “Vị trí tùy chọn” | Denied/precise/reduced accuracy có fallback | Không gắn “GPS chính xác tuyệt đối” |
| “Bảo mật workspace” | Backend per-object ACL A/B và session tests | Không hứa “mã hóa đầu cuối” nếu chưa có E2EE |
| “Dùng trên iPad” | UI iPadOS/tested support trên target device | Không đăng screenshot iPad nếu layout chưa support |

### 4.4. Cảnh báo ngôn ngữ tuyệt đối

Các từ “luôn luôn”, “không bao giờ”, “100% bảo mật”, “mọi thiết bị”, “không mất dữ liệu” và “ngay lập tức” dễ tạo lời hứa không chứng minh được. Thay bằng **điều kiện có thể test**. Ví dụ “nháp được lưu trên thiết bị khi thao tác lưu thành công” chính xác hơn “dữ liệu không bao giờ biến mất” vì uninstall/restore/key loss có thể tạo giới hạn.

### 4.5. Một claim có thể đúng nhưng thiếu điều kiện

“Xem mọi báo cáo” có thể đúng với quản trị viên test, nhưng người dùng thường chỉ được phép xem báo cáo thuộc workspace. Nếu metadata dùng bản demo admin để quay screenshot, người dùng có thể hiểu sai. Dùng **representative least-privilege account** và mô tả “báo cáo bạn được cấp quyền xem”.

### 4.6. Trình bày benefit trước implementation

Người dùng thường cần biết “ghi nháp ngoại tuyến” hơn “Room/SQLite caching”; “đính ảnh chứng cứ” hơn “PhotosPicker transfer API”. Implementation details dùng ở reviewer notes nếu cần giải thích hành vi đặc biệt, không nên thay toàn bộ description bằng SDK jargon.

### 4.7. Tránh claim chưa có trong phát hành

Một tính năng chỉ nằm sau remote flag tắt cho phần lớn người dùng không nên được quảng cáo như đã phổ biến. Nếu tính năng được mở theo workspace plan, region hoặc phê duyệt doanh nghiệp, nêu điều kiện rõ và cung cấp reviewer **quyền thử feature**. Roadmap có thể dùng ở kênh marketing riêng nếu tuân chính sách, nhưng product page của bản hiện tại không được gây hiểu nhầm.

### 4.8. Hướng dẫn cập nhật và hỗ trợ phải nhất quán

Description nói người dùng có thể lấy lại nháp sau mất mạng; Support FAQ nên giải thích nháp chỉ lưu trên thiết bị trước khi server ACK và **gỡ ứng dụng có thể làm mất nháp chưa đồng bộ**. Một support page lại khuyên “xóa app để sửa sync” là mâu thuẫn nguy hiểm dù copy quảng cáo nghe hấp dẫn.

### 4.9. Mô tả tiếng Anh không phải bản dịch máy từng chữ

Ví dụ `pending sync` nên thống nhất thành “đang chờ đồng bộ” và “waiting to sync”, tránh dịch nhầm thành “đã sao lưu”. Dùng glossary product và native proofreading; test độ dài/không cắt trên store listing. Text không có dấu và ảnh tiếng Anh trong locale tiếng Việt là dấu hiệu cần QA.

### 4.10. Đọc mô tả theo hai góc nhìn

Người mới: “Tôi hiểu app dùng làm gì và điều kiện account chưa?” Reviewer: “Tôi có thể tìm tính năng mà description nêu ở đâu?” Nếu reviewer không thể thử một tính năng được quảng cáo vì môi trường khóa, review notes phải giải thích và cung cấp **đường thử hợp lệ**, không bảo reviewer tự suy qua backend production.

### 4.11. Đếm ký tự và các quy tắc chính tả

App Store Connect có các **giới hạn độ dài khác nhau** theo field; kiểm trực tiếp, kể cả Unicode code points/grapheme handling. Viết bản dài trước rồi tối ưu, không cố nhồi mọi tính năng vào Subtitle. Rà tên riêng/trademark, punctuation, localization placeholders và từ bị lặp; Apple sẽ kiểm metadata theo guideline, không chỉ bằng compiler.

## 5. Ảnh chụp App Store: nguồn, kích thước, độ trung thực và quyền riêng tư

### 5.1. Ảnh chụp không phải poster chung

Ảnh chụp ứng dụng giúp người dùng thấy **trải nghiệm thực**. Dùng giao diện trong build được nộp; có thể áp bố cục/chú thích trong giới hạn guidelines hiện hành, nhưng không biến screenshot thành một quảng cáo cho feature chưa tồn tại hoặc tạo UI bằng công cụ đồ họa rồi nói đó là màn hình thật. Nếu thêm text/banner, giữ phần giao diện app dễ nhìn và không đưa claim sai.

### 5.2. Ma trận thiết bị cần xác nhận trong App Store Connect

| Thiết bị/cấu hình | Cần kiểm | Không suy |
| --- | --- | --- |
| iPhone display sizes hiện được App Store Connect yêu cầu | Screenshot dimensions, aspect ratio, layout trong target | Một ảnh iPhone cũ được accept mọi kích thước mới |
| iPad nếu app hỗ trợ iPadOS | Sidebar, split view, landscape/portrait, text size | Phóng ảnh iPhone lên là UI iPad hợp lệ |
| Các thiết bị/platform khác nếu app thực sự phân phối | Bộ ảnh yêu cầu riêng theo loại app | iOS screenshots thay watchOS/macOS/visionOS screenshots |
| Locales khác nhau | Text overlay, ngày/số, empty/denied states, tiếng Việt/Anh | Screenshot tiếng Việt phù hợp mọi territory |

Apple thay danh sách kích thước/nhóm screenshot được nhận. **Không hardcode số pixel hoặc số ảnh bắt buộc từ trí nhớ**; mở upload panel cho app version/localization thật, lấy thông số mới nhất và xác minh assets đáp ứng. Nếu workflow cho phép dùng screenshot kích thước lớn đại diện/scale, kiểm preview Apple thực thay vì suy sẽ tự resize đẹp.

### 5.3. Chọn năm khung hình theo hành trình nghiệp vụ

Một storyboard cho FieldNotes:

1. **Danh sách được cấp quyền:** thể hiện workspace và số biên bản, không dùng tên khách hàng thật.
2. **Tạo biên bản:** form nhập với synthetic values, nút “Lưu nháp”.
3. **Đã lưu khi offline:** badge `Đang chờ đồng bộ`, người dùng thấy dữ liệu còn trên thiết bị.
4. **Ảnh chứng cứ:** màn chọn/đính kèm ảnh thử không chứa người thật hoặc tọa độ nhạy cảm.
5. **Đã đồng bộ có xác nhận:** trạng thái `Đã gửi` chỉ khi server demo thật trả receipt.

Ảnh 3 và 5 là **hai trạng thái độc lập**; không trộn icon “offline” với badge “đã đồng bộ”. Nếu app chưa implement trạng thái receipt, không tạo overlay photoshop “Đã gửi” giả.

### 5.4. Tạo fixture chụp ảnh kiểm soát

~~~yaml
# Dữ liệu giả cho screenshot test, không chứa khách hàng thật.
tenant: DEMO-STORE
accountAlias: DEMO-REVIEWER-A
workspace: W-DEMO-1
reportId: R-DEMO-101
reportTitle: "Kiểm tra thiết bị mẫu"
draftId: D-DEMO-17
revision: 5
attachment: "photo-placeholder-with-rights"
location: "not-shown"
syncState: "PENDING"
deviceAppearance: "light"
locale: "vi"
~~~

Nếu chụp trạng thái `SYNCED`, tạo fixture khác có verified demo server receipt. Tránh chụp tài khoản admin có quyền “xem mọi workspace” nếu tính năng ấy không tồn tại với user thường.

### 5.5. Chụp trên Simulator hoặc thiết bị thật

Ảnh có thể được chụp trên Xcode Simulator hoặc iPhone/iPad phù hợp. Ví dụ lệnh minh họa cho Simulator **đang boot**:

~~~bash
# Chạy trên Mac/Xcode được ủy quyền; tên file và đường dẫn chỉ là ví dụ.
xcrun simctl io booted screenshot "fieldnotes-iphone-draft.png"
~~~

Lệnh không chạy trong bài này, và **một ảnh Simulator hợp kích thước chưa chứng minh build trên thiết bị thật ổn**. Nếu ảnh sản phẩm có camera/video/AR/sensor không hoạt động trên Simulator, dùng thiết bị thật và test fixture hợp pháp. Kiểm thanh trạng thái, quyền, pin/time và dữ liệu cá nhân trước xuất bản.

### 5.6. Screenshot tự động qua XCUITest

~~~swift
import XCTest

final class StoreScreenshotTests: XCTestCase {
    @MainActor
    func testCaptureOfflineDraft() throws {
        let app = XCUIApplication()
        // Demo launch flag chỉ dành cho authorized test build/environment.
        app.launchArguments += ["-uiTesting", "-demoFixture", "offline-draft"]
        app.launch()

        XCTAssertTrue(app.staticTexts["Đang chờ đồng bộ"].waitForExistence(timeout: 10))
        let shot = XCUIScreen.main.screenshot()
        let attachment = XCTAttachment(screenshot: shot)
        attachment.name = "FieldNotes-offline-draft-vi"
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
~~~

**Skeleton chưa chạy:** test IDs, target Swift/Xcode/XCTest versions và seed mechanism phải được nhóm thực hiện; screenshot attachment trong XCTest result **không tự là file App Store đúng kích thước/đã được approve**. Cần export, review pixels, crop/layout, localize và kiểm portal acceptance. Không để cờ `-demoFixture` trở thành backdoor cho tài khoản người dùng thật hoặc vô hiệu backend ACL trong production.

### 5.7. Ảnh chụp từ đúng version/build

Gắn mỗi asset với: `build 126`, `Bundle ID`, locale, target device/simulator runtime, appearance, fixture, screen name, capture timestamp, reviewer và checksum. Nếu UI đổi giữa build 126→127, danh sách ảnh cần được đối chiếu lại; không tái dùng ảnh của một bản có tính năng bị xóa.

### 5.8. Crop, compositing và chú thích

Tùy guideline Apple, có thể có yêu cầu về screenshot thể hiện UI thực và quy cách hiển thị. Kiểm:

- Không kéo méo tỉ lệ pixel/aspect ratio để lấp khung.
- Không che khuất nội dung quan trọng bằng marketing sticker.
- Không thêm logo hoặc screenshot của hệ điều hành khác để giả trải nghiệm iOS.
- Không gắn nhãn “offline” lên màn server đã ACK nếu nghiệp vụ không đúng.
- Không dùng ảnh có copyright chưa được cấp quyền.
- Không cài QR code/URL lạ/đường thanh toán ngoài ứng dụng khi trái chính sách.

Nếu cần template frame hoặc caption, xét **độ trung thực trước tính thẩm mỹ**. Bản không overlay vẫn có thể tốt nếu rõ tính năng.

### 5.9. Safe areas, status bar và tính chân thực

iPhone có Dynamic Island/notch/safe areas, iPad có layout khác. Kiểm screenshot không cắt heading/nút, keyboard/permission dialogs không vô tình che tính năng, time/battery không gây hiểu nhầm. Không chế ảnh cho “có đủ icon quyền” khi build thực từ chối permission và app có fallback khác.

### 5.10. Dark mode và Dynamic Type

Nếu app hỗ trợ Dark Mode hoặc tăng cỡ chữ, có thể giới thiệu một trạng thái để người dùng hiểu, nhưng không làm bộ ảnh trở nên khó đọc, lệch tone hoặc cắt text. Product page copy/text overlays phải có contrast phù hợp và không bị localization overflow. Screenshot accessibility **không thay** test VoiceOver/Dynamic Type trên app thật.

### 5.11. Ảnh phải tránh dữ liệu cá nhân

Trước khi xuất asset, kiểm pixel và metadata ngoài ảnh: email, tên thật, avatar người dùng, số điện thoại, bảng địa chỉ, lat/lon, biển số, thông tin thanh toán, tên workspace của khách hàng, notification preview, QR có token, ảnh cơ sở vật chất riêng. Test fixtures và asset usage rights phải có record. **Đừng xử lý bằng blur hời hợt** nếu text còn OCR/đọc được; dùng dữ liệu synthetic từ đầu an toàn hơn.

### 5.12. Metadata hình ảnh và bảo vệ provenance

Lưu original capture, approved edited image, kích thước, thiết bị, locale, commit/build và reviewer. Trước upload, rà embedded metadata/EXIF (nếu có), filesystem names và thông tin nội bộ không cần công khai; xuất format mà Apple hỗ trợ, kiểm color profile/transparency theo uploader. **Không dùng cùng một file export đã lỗi cho nhiều kích thước bằng cách đổi đuôi tên**.

## 6. Thứ tự ảnh, bản địa hóa và khả năng hiểu product page

### 6.1. Ảnh đầu tiên có công việc riêng

Ảnh đầu nên cho người dùng hiểu **giá trị chính trong vài giây**. FieldNotes có thể bắt đầu bằng màn lập biên bản và thông điệp “Lưu nháp ngay tại hiện trường”, không mở đầu bằng màn Settings rối rắm. Nếu hỗ trợ screenshot có chú thích, nội dung caption phải trùng trạng thái UI thật.

### 6.2. Một chuỗi ảnh phải kể câu chuyện

~~~text
1. Create record -> 2. Add evidence -> 3. Save offline
    -> 4. Review pending state -> 5. Sync with server receipt
~~~

Số lượng ảnh trong chuỗi là phương án biên tập; **không khẳng định đây là số bắt buộc của Apple**. Chỉ sử dụng số vị trí/phân loại cho phép tại thời điểm upload.

### 6.3. Locales phải được map với content, không chỉ file name

| Element | vi | en |
| --- | --- | --- |
| Feature heading | “Lưu nháp ngoại tuyến” | “Save drafts offline” |
| Pending state | “Đang chờ đồng bộ” | “Waiting to sync” |
| Success state | “Đã nhận xác nhận” | “Confirmed by server” |
| Account requirement | “Cần tài khoản tổ chức” | “Organization account required” |
| Support label | “Trợ giúp” | “Support” |

Nếu UI iOS thực chỉ có tiếng Anh, đừng xuất ảnh giao diện bằng text Việt “dịch tay” khiến người dùng nghĩ binary đã localize UI. Có thể giữ screenshot UI English với caption Việt khi được phép nhưng phải đánh giá kỳ vọng, mục tiêu thị trường và guideline.

### 6.4. Chữ trong screenshot có thể bị cắt

Tiếng Việt thường dài hơn tiếng Anh ở một số label, iPad landscape khác iPhone portrait. Kiểm text/spacing trên **asset cuối** chứ không chỉ screenshot raw. Nếu caption “Đồng bộ an toàn khi mạng trở lại” đè lên badge “Chưa gửi”, tạo cảm giác mâu thuẫn dù mỗi câu riêng đúng.

### 6.5. Bản địa hóa ngày giờ/đơn vị

Trạng thái báo cáo có ngày tháng, đồng tiền hoặc đơn vị vị trí: dùng locale/timezone/measurement đúng bản test. Không để ngày giả `01/02/2030` gây mơ hồ giữa MM/DD và DD/MM; có thể chọn format locale rõ. Đảm bảo giao diện không hiển thị năm/đơn vị khác nhau trong cùng carousel khi không có lý do.

### 6.6. Định dạng và độ đọc trên màn nhỏ

Sau export, thu nhỏ ảnh ở kích thước hiển thị store thực tế và tự hỏi: “Nút nào là tính năng? Chữ có đọc được? CTA/consent có bị che? App có thực sự hỗ trợ iPad?” Không tối ưu typography chỉ nhìn trên màn 4K desktop.

### 6.7. Khi app có iPadOS support

Kiểm **native layout trên iPad**: navigation sidebar, split view/multicolumn, orientation và popovers. Apple có thể yêu cầu/cho phép screenshots riêng theo thiết bị; đừng phóng ảnh iPhone vào màn iPad rồi ghi “iPad ready” nếu app có lỗi responsive UI.

### 6.8. Khi app là universal nhưng một feature chỉ trên iPhone

Nếu app target cả iPhone/iPad, cần nói rõ availability/requirements khi có khác biệt có ý nghĩa. Reviewer có thể chạy trên iPad; notes nên hướng dẫn nếu một feature cần phần cứng camera/AR/nfc cụ thể hoặc unavailable theo simulator. Không bịa feature availability để có ảnh.

### 6.9. App Store product page và accessibility

Ảnh có thể hỗ trợ người nhìn nhanh, nhưng **mô tả văn bản phải nêu tính năng cốt lõi** để không phụ thuộc ảnh. Tránh caption quá dài, low contrast và chữ cực nhỏ. Ngoài product page, kiểm VoiceOver, Dynamic Type, Reduce Motion và accessibility labels trên **build thật**; một bộ screenshot đẹp không chứng minh app accessible.

### 6.10. Checklist duyệt từng asset

~~~text
Asset ID, locale, device family and dimensions:
Source build/version and capture provenance:
Actual feature available and correct business state:
Synthetic data, cleared notifications and no PII:
Copyright/trademark/asset permissions:
Caption grammar and absence of misleading claim:
Legibility after upload preview:
Apple uploader accepted or NOT RUN:
Product/privacy/QA approval:
~~~

Mọi mục cần kết quả thực khi dùng production. Nếu một asset mới được thiết kế nhưng chưa upload, ghi `NOT RUN` ở kiểm uploader; đừng gọi “approved by App Store” từ việc mở PNG.

## 7. App Previews và tài nguyên đa phương tiện

### 7.1. Video preview khác video marketing dài

App Preview — nếu App Store Connect cho phép ở device/locale tương ứng — cần thể hiện thao tác thật, đúng tính năng và độ dài/format Apple quy định. Một video thương hiệu với stock footage nhưng gần như không có UI có thể gây hiểu lầm hoặc không phù hợp hướng dẫn. Kiểm rule cho device class trước khi quay.

### 7.2. Storyboard preview FieldNotes

~~~text
Opening: recognizable FieldNotes app and task list
Action 1: choose R-DEMO-101 and create draft
Action 2: select safe synthetic image evidence
Action 3: show clearly "Waiting to sync" while offline
Action 4: restore authorized network -> display confirmed receipt
Ending: a concise benefit already supported by the build
~~~

Mỗi mốc phải có video capture/canned script và demo backend **không mang dữ liệu thật**. Nếu không thể quay đúng hành vi, không dùng animation giả để tạo một chức năng không tồn tại.

### 7.3. Quyền với âm thanh, ảnh và thương hiệu

Nếu có audio, nhạc, giọng nói, hình ảnh/branding người khác, cần quyền sử dụng và tuân review guidelines. Không dùng một bản nhạc thương mại chỉ vì đã có link trên mạng. Với app B2B, **video không cần nhạc** cũng đủ nếu UI rõ và subtitles/captions dễ hiểu.

### 7.4. Không dùng push notification thật làm minh họa riêng tư

Khi quay một notification, nên dùng synthetic token/payload và placeholder, không để lộ sender/report/tenant thật. Tắt thông báo ngoài app trên máy quay. Khi tap push dẫn tới báo cáo, app phải check session/ACL; không dàn dựng “B có thể xem R-101 của A” như một chức năng.

### 7.5. Localization và captions

Tạo captions theo locale được hỗ trợ, kiểm chính tả/độ dài và không che nút. Nếu app preview có lời đọc, cân nhắc nội dung có thể hiểu khi tắt tiếng, hỗ trợ accessibility theo guidance của Apple và đội nội dung.

### 7.6. Kiểm định kỹ thuật

Trước upload, kiểm device dimensions, orientation, file size, encoding, frame rate, duration, audio channel/bitrate và các ràng buộc chính xác do uploader công bố. **Không chép thông số video từ tài liệu cũ như một quy tắc cho mọi App Store listing**. Preview có thể bị transcoding/crop; xem kết quả sau xử lý.

### 7.7. Khi không cần preview

Nếu các screenshots đã minh họa đủ trải nghiệm, video đòi quyền nội dung/nguồn lực lớn và chưa có evidence, có thể chọn **không đưa preview** khi không bắt buộc. Một preview kém trung thực gây hại hơn không có preview.

### 7.8. Chỉ số đo hiệu quả nội dung

Khi App Store Connect cung cấp analytics phù hợp, có thể theo dõi product page views, conversion, acquisition sources và các experiments/custom product pages trong phạm vi tính năng khả dụng. Số liệu chịu selection bias và các thay đổi promotion/traffic, không thể suy một ảnh mới gây tăng conversion chỉ từ một tuần quan sát chưa có control. Privacy constraints cần được tôn trọng khi phân tích nhóm nhỏ.

## 8. Thông tin hỗ trợ: URL, FAQ, liên hệ và quy trình giải quyết sự cố

### 8.1. Support URL phục vụ ai?

Người dùng có thể **chưa đăng nhập được**, bị khóa tài khoản, mất mạng hoặc gặp crash khi mở app; Support URL phải cung cấp đường nhận trợ giúp ngoài phiên đăng nhập ứng dụng. Một trang chỉ hiển thị dashboard workspace sau khi SSO có thể không giúp reviewer hoặc user bị lỗi SSO. Nếu doanh nghiệp cần authenticated ticket để truy cập thông tin riêng, vẫn nên có trang hướng dẫn và liên hệ **công khai ở mức phù hợp**.

### 8.2. Cấu trúc trang hỗ trợ tối thiểu

~~~text
FieldNotes Support
  Product and platform: iOS / iPadOS
  Help topics:
    - Sign in or request a workspace account
    - Understand locally saved vs server-confirmed reports
    - Use Photo Picker/location permissions safely
    - Sync when online and diagnose background delays
    - Recover after device or app update
    - Report a problem with a sanitized diagnostic reference
    - Account deletion / data request as applicable
  Contact:
    - monitored support form/email route with scope
    - response time policy that can realistically be met
  Privacy / terms links:
    - working public links
~~~

Không hứa 24/7 nếu không có nhân sự/contract. Tránh một form báo lỗi bắt user cung cấp full access token, mật khẩu, bản sao cơ sở dữ liệu hoặc ảnh cá nhân không cần thiết.

### 8.3. Support URL và Marketing URL khác nhau

Website marketing có thể kể câu chuyện sản phẩm; support page phải trả lời “tôi bị lỗi đăng nhập thì làm gì”, “nháp chưa sync có an toàn không”, “liên hệ ai”. Nếu dùng cùng domain, vẫn nên có **đường trực tiếp** tới hướng dẫn/support. Đừng để Support URL chuyển đến trang landing với CTA tải app duy nhất.

### 8.4. Mô hình đường dẫn minh họa

~~~text
https://support.example.com/fieldnotes
https://support.example.com/fieldnotes/ios/offline-drafts
https://www.example.com/fieldnotes/privacy
~~~

**Đây là URL placeholder thuộc domain ví dụ, không phải website FieldNotes có thật.** Khi triển khai phải thay bằng domain được tổ chức sở hữu, kiểm thực trạng DNS/HTTPS/HTTP status và accessibility. Không nhập các URL mẫu này vào App Store Connect rồi tuyên bố đã có trang hỗ trợ.

### 8.5. Kiểm reachability

Một URL hữu ích cần:

- HTTPS/TLS hợp lệ và domain ổn định theo policy.
- Không trả 404/5xx hoặc vòng redirect vô tận.
- Không buộc người dùng mở ứng dụng đang crash.
- Đủ nội dung trên iPhone Safari, desktop và accessibility mode.
- Ngôn ngữ, thời gian hỗ trợ và contact route phù hợp region.
- Không yêu cầu trình duyệt cài chứng chỉ/VPN nội bộ cho các trang công khai.

Nếu support dành riêng khách hàng B2B sau đăng nhập, ghi rõ bước xin tài khoản và có kênh khẩn cấp khi login lỗi.

### 8.6. Không dùng contact email của nhân viên cá nhân

Gửi support tới mailbox/ticket queue do tổ chức quản lý, có người thay thế và retention/audit. Một địa chỉ nhân viên nghỉ việc sẽ khiến Support URL “trông còn sống” nhưng không ai trả lời. Apple reviewer contact và public end-user support có thể là hai nhóm khác nhau, nhưng đều phải hoạt động.

### 8.7. FAQ về dữ liệu ngoại tuyến

Ví dụ một câu trả lời trung thực:

> “Nếu biên bản đang ở trạng thái ‘Đang chờ đồng bộ’, dữ liệu hiện mới được lưu trong ứng dụng trên thiết bị. Không gỡ ứng dụng hoặc xóa dữ liệu trước khi nhận xác nhận đồng bộ hay làm theo hướng dẫn hỗ trợ. Đồng bộ nền có thể bị iOS trì hoãn; mở ứng dụng khi có mạng để kiểm trạng thái.”

Không hứa có thể khôi phục mọi nháp từ cloud nếu server chưa có receipt. FAQ phải khớp sản phẩm hiện hành và chính sách backup/restore, kể cả khi user đổi tài khoản.

### 8.8. Chẩn đoán bằng mã tham chiếu thay dữ liệu nhạy cảm

Hướng dẫn user gửi phiên bản app `2.6.0 (126)`, model iOS, loại lỗi, thời gian tương đối và mã support event ngẫu nhiên được bảo vệ. Không thu số điện thoại/GPS/report contents nếu không thật sự cần. Nếu cần ảnh chụp màn hình, yêu cầu che dữ liệu khách hàng; support staff cũng phải redaction trước khi đính vào ticket.

### 8.9. Policy dữ liệu và tài khoản

Nếu app cho tạo tài khoản thì có thể có yêu cầu **account deletion** theo Apple guideline hiện hành, ngoài luật/quy định dữ liệu liên quan. FieldNotes doanh nghiệp có account được IT tổ chức cấp, cần phân biệt “rời workspace”, “xóa tài khoản” và “xóa báo cáo thuộc tổ chức”; đường hỗ trợ phải giải thích đúng workflow và quyền dữ liệu thay vì chỉ thêm một nút Delete giả. Tham chiếu chủ chính sách trước khi nộp.

### 8.10. Trang hỗ trợ phải được thử giống API

Ví dụ test:

~~~text
Given: no app login and ordinary mobile browser.
When: open the exact Support URL entered in App Store Connect.
Then: HTTPS page loads, product identity is clear, contact is usable,
      offline/migration guidance agrees with build 126,
      privacy policy is reachable, and no real user data is displayed.
~~~

Nội dung hỗ trợ có thể đổi **sau khi app đã phát hành**, vì vậy cần owner và quy trình kiểm liên kết định kỳ. Một lần test tại ngày submit không bảo đảm support route vẫn hoạt động sáu tháng sau.

### 8.11. Chuyển domain không nên phá bản cũ

Nếu chuyển provider/trang help, giữ redirect đã kiểm cho Support URL cũ hoặc cập nhật Console khi được phép. Người dùng trên phiên bản trước có thể còn bấm link trong phần Settings; kiểm cả in-app Help link và App Store product page URL. Không xóa đường cũ trước khi bảo đảm không còn người dùng phụ thuộc.

### 8.12. Thước đo vận hành

Theo dõi HTTP availability, số ticket chưa xử lý, thời gian phản hồi theo loại yêu cầu và link health; **đừng công khai ticket details** để tăng “minh bạch”. Support readiness là một phần release gate, không là phụ lục SEO.

## 9. Privacy Policy, App Privacy và sự phù hợp của mô tả dữ liệu

### 9.1. Privacy Policy URL và App Privacy labels là hai thành phần

Privacy policy là tài liệu bên ngoài giải thích cách xử lý dữ liệu; App Store Connect còn có **App Privacy responses/labels** theo phân loại và hướng dẫn hiện hành. Không coi “đã gắn Privacy Policy URL” là đã hoàn thành toàn bộ khai báo App Privacy, hoặc ngược lại. Quy tắc có thể áp dụng khác theo loại app/tài khoản/SDK; kiểm trong Console.

### 9.2. Inventory dữ liệu theo dòng chảy thực

| Data type | FieldNotes làm gì? (fixture) | Reviewer/privacy cần biết |
| --- | --- | --- |
| Email/account identifier | Dùng đăng nhập và quyền workspace | Mục đích, liên kết danh tính, retention |
| Nội dung report/title | Lưu offline; gửi backend sau user action | Ai có quyền, dữ liệu chứa gì, backup/retention |
| Ảnh user chọn | App tạo attachment và có thể upload | Thu thập/share, loại ảnh, cleanup, access controls |
| Vị trí tùy chọn | One-shot theo user action | Precise/reduced accuracy, thời điểm, lưu ở đâu |
| Crash/diagnostic | Có thể gửi SDK nếu đã tích hợp | SDK vendor, phạm vi collected data, policy |
| Push token | Gắn installation/session để gửi push | Có được liên kết account, khi logout thì sao |
| Billing/advertising identifiers | Không có trong fixture | Không bịa rằng app có ads/trackers |

Danh sách phải được thay bằng **actual data flows của build và SDKs**; nhất là analytics/crash/ad/attribution SDK có thể thu thập khác với domain business code.

### 9.3. Privacy manifests và SDK compliance

Một số iOS SDK/APIs có yêu cầu về privacy manifests, third-party SDK signatures hoặc lý do sử dụng API được Apple quản lý theo policy; cần kiểm dependency inventory/toolchain hiện hành. **Privacy manifest không thay App Privacy answers**, và App Privacy labels không chứng minh SDK đã tuân quy định kỹ thuật. Đội build và privacy phải đối chiếu cả ba: binary/SDK behavior, manifests và declarations.

### 9.4. Permission purpose strings phải nói thật

Nếu app cần ảnh/vị trí/camera/microphone ở một số workflows, `Info.plist` usage descriptions (khi API yêu cầu) phải giải thích giá trị cụ thể bằng ngôn ngữ dễ hiểu, và screenshot/review notes không khuyến khích cấp quyền không cần thiết. Với chọn ảnh dùng system PhotosPicker, **không tự kết luận phải xin full Photos library permission**; kiểm API thực. Nếu có location, tách When In Use với Always/background behavior và mô tả đúng.

### 9.5. App Tracking Transparency không phải câu hỏi chung “có analytics không”

Tracking theo định nghĩa của Apple có điều kiện riêng; không phải mọi crash metric hoặc first-party analytics đều mặc định thuộc cùng loại, cũng không thể nói “không tracking” chỉ vì không có quảng cáo hiển thị. Xem data sharing/linking/third-party SDK behavior, ATT requirements và App Privacy definitions hiện hành. Không tự bật prompt ATT như cách chữa metadata thiếu bằng chứng.

### 9.6. Screenshot hoặc review account không được làm rò dữ liệu

Ảnh chụp có thể vô tình chứa email, tên workspace, token trong URL/QR, precise location hoặc customer report. Reviewer demo tenant cũng có thể chứa dữ liệu thật nếu seed sai. Dùng fixture dữ liệu tổng hợp, account quyền tối thiểu, signed uploads có expiry và logs scrubbed. **Reviewer có quyền kiểm tính năng không đồng nghĩa phải được đọc dữ liệu khách hàng thật**.

### 9.7. Lời hứa “offline” cần thông báo giới hạn lưu trữ

Một report offline chưa gửi có thể chỉ tồn tại trong local sandbox, không được server backup. Privacy/support/description cần nhất quán về nơi dữ liệu được lưu và quy trình xóa. Nếu app có tính năng “Delete Account”, quyết định chuyện các báo cáo thuộc doanh nghiệp, retention và hợp đồng phải được pháp lý/product duyệt; không tự xóa record của tổ chức theo user button khi không có quyền.

### 9.8. Test denial và thay đổi quyền

Ở review device, người dùng có thể từ chối Photos/Location/Notification. Nếu app mở màn hình trống hoặc crash khi denied, claim “không cần quyền” và UX không nhất quán. Có fallback: nhập địa chỉ bằng tay, chọn ảnh lại, hộp thông tin trong app thay push. Không hướng dẫn reviewer bắt buộc cấp **Always Location** nếu feature chỉ cần một lần.

### 9.9. Liên kết support và privacy phải có nội dung phù hợp địa phương

Nếu App Store listing là tiếng Việt nhưng privacy policy chỉ tiếng Anh, điều đó có thể hợp lệ/tùy quy định hoặc gây khó hiểu cho người dùng; phải đánh giá thị trường, luật và hướng dẫn của Apple. Cung cấp bản dịch đã legal review khi cần, không chỉ dịch máy rồi thay cam kết retention.

### 9.10. Kiểm câu “không thu thập dữ liệu”

Nếu app gửi report, user ID, device token hoặc crash diagnostics tới backend/provider, một câu “chúng tôi hoàn toàn không thu thập bất kỳ dữ liệu nào” có thể sai tùy định nghĩa. Tách việc **thu thập**, **liên kết với danh tính** và **theo dõi/tracking** theo taxonomy Apple; tham khảo nguồn dữ liệu từ server, mobile code và SDKs, không dựa câu trả lời marketing.

### 9.11. Chứng cứ audit thay vì screenshot checklist

~~~text
Privacy review ID:
Candidate build and dependency manifest:
Data flow owner and third-party SDK inventory:
App Privacy questionnaire checked at date:
Privacy Policy URL and live content/version:
Permission purpose strings and tested denied states:
Account deletion/retention flow if applicable:
Observed vs claimed data flows:
Approver and unresolved questions:
~~~

Mỗi lần thêm SDK crash hoặc chuyển storage provider có thể cần kiểm lại privacy disclosure. “Không đổi UI” không đồng nghĩa “không đổi privacy”.

### 9.12. Khi chưa có câu trả lời chắc chắn

Không đoán hoặc chọn một nhãn “sạch” cho nhanh; đánh dấu **BLOCKED_BY_PRIVACY_REVIEW**, yêu cầu người phụ trách sản phẩm/backend/SDK cung cấp data inventory, cập nhật declaration/website rồi mới submit. Một review note dài không sửa được khai báo dữ liệu không đúng.

## 10. App Review Information: viết ghi chú để reviewer tự tái hiện được

### 10.1. Ai đọc ghi chú rà soát?

App Review Notes cung cấp **thông tin thực thi cho Apple reviewer**, không phải release notes bán hàng. Reviewer cần biết **cách đi từ màn đầu đến chức năng bị khóa/khó khám phá**, điều kiện login, quyền thiết bị, backend demo/hardware và lý do behavior có vẻ bất thường. Nội dung phải đúng build được nộp, không dựa vào một cuộc họp riêng.

### 10.2. Các trường thông tin cần chuẩn bị

Tùy Console và ứng dụng: contact person, email/phone, username/password demo nếu có sign-in, review notes, attachments/documentation nếu hỗ trợ, và câu trả lời về quyền truy cập/cấu hình đặc biệt. Kiểm trường nào yêu cầu và role nào được xem; **không đăng reviewer credentials trong App Description, public support page hay screenshot**.

### 10.3. Mẫu cấu trúc review notes

~~~text
App/version/build: FieldNotes iOS 2.6.0 (126)
Purpose: field inspection drafts + authorized workspace sync.
Demo environment: isolated, synthetic data only.
Login: use the credentials supplied in the designated Review fields.
Prerequisites: internet for initial login; no enterprise VPN required.
Step 1: Sign in as DEMO-REVIEWER-A (W-DEMO-1).
Step 2: Open report R-DEMO-101 from the report list.
Step 3: Disable network after initial sign-in; edit and save a draft.
Step 4: Reopen app; verify "Waiting to sync" and local draft preserved.
Step 5: Re-enable network; perform sync and observe server receipt.
Step 6: Optionally choose a synthetic photo or deny location permission.
Expected: clear pending/confirmed states and graceful permission fallback.
Support/review contact: staffed role in App Store Connect contact fields.
Special notes: No external accessory. No production customer data.
~~~

**Đây là mẫu độc lập, không phải tài khoản hoạt động**. Review notes phải khớp app UI locale/nút hiện tại, không yêu cầu Apple reviewer sửa database, chạy script nội bộ hoặc dùng VPN.

### 10.4. Ghi bước ngắn nhưng đủ kiểm

Mỗi feature nên có: `precondition → action → expected visible result`. Ví dụ: “Login demo A → Báo cáo → chọn R-DEMO-101 → tắt Wi-Fi → Lưu nháp → thấy ‘Đang chờ đồng bộ’”. Tránh “Hãy thử mọi chức năng” hoặc “liên hệ sales để mở quyền”, vì reviewer không có ngữ cảnh nội bộ.

### 10.5. Demo access phải chạy được ngoài mạng công ty

Nếu app dùng SSO/enterprise IdP, reviewer không phải nhân viên tổ chức. Cần cung cấp account demo theo channel/chính sách Apple, test login từ mạng ngoài, không yêu cầu VPN, thiết bị được cấp phép hoặc email doanh nghiệp thật. Nếu tính năng chỉ cho người dùng đã được tổ chức onboarding, mô tả rõ và tạo **bộ dữ liệu/role review đã được ủy quyền**.

### 10.6. Hạn chế quyền demo

Demo account chỉ nên truy cập **tenant synthetic có report giả**, không có quyền production admin, billing thật, thay khóa, export toàn bộ dữ liệu hoặc đọc accounts thật. Nếu cần hai roles để chứng minh permission, cấp A và B riêng, với `W-DEMO-1`/`W-DEMO-2` và mapping ACL do backend enforce.

### 10.7. Ghi hành vi offline đúng chiều

Một review guide có thể yêu cầu login khi online lần đầu, rồi tắt mạng để tạo nháp. Không ghi “login mới luôn hoạt động khi offline” nếu sản phẩm chỉ hỗ trợ session đã được tạo. Đồng bộ có thể bị OS trì hoãn; cho phép một nút user-triggered sync hợp pháp nếu app có, thay vì nói background job chắc chắn chạy trong 30 giây.

### 10.8. Đừng chuyển lỗi app thành “reviewer dùng sai”

Nếu reviewer không đăng nhập được vì demo tenant chết hoặc login liên tục 500, cần sửa môi trường, không viết notes trách reviewer. Reviewer notes chỉ giúp mô tả điều kiện có thật; **không thay cách xử lý lỗi hợp lý trong app**.

### 10.9. Mô tả behavior khác thường có bằng chứng

Một app dùng location one-time có thể hiển thị “Chọn thủ công” khi bị từ chối quyền; nên ghi rõ reviewer có thể **từ chối location** mà vẫn hoàn thành report. Một màn không hiển thị vì workspace role cần entitlement phải có demo role tương ứng. Đối với kết nối với thiết bị đo/AR/NFC, reviewer có thể cần hướng dẫn hoặc phương án demonstration được Apple chấp nhận; không bịa “tính năng chạy trên mọi simulator”.

### 10.10. Ghi chú không phải chỗ xin miễn các guideline

Review Notes có thể giải thích business model, regulated integrations hay cách thử, nhưng không miễn Privacy Policy/Account Deletion/Payments/Minimum Functionality/Hardware requirements hiện hành. Nếu metadata claim không đúng hoặc app chỉ là website wrapper thiếu functionality, ghi chú dài không tự làm app đủ điều kiện.

### 10.11. Reviewer contact phải được trực chiến

Địa chỉ email/phone reviewer phải được giám sát quanh giai đoạn review theo SLA tổ chức; có người thay thế và được phép xử lý backend demo/account. Không điền người phụ trách đã rời công ty. Liên hệ reviewer có thể khác Support URL công khai; **cả hai phải hoạt động**.

### 10.12. Version notes và reviewer notes kiểm chéo

Nếu What's New nói “Sửa lỗi khôi phục nháp” trong `2.6.0`, reviewer notes nên có flow xác minh trên demo data; screenshot có trạng thái offline thực; Support FAQ không hướng dẫn xóa app. Bốn bề mặt phải cùng mô tả **một phiên bản sản phẩm**.

## 11. Tài khoản reviewer, MFA, quyền truy cập và điều kiện đặc biệt

### 11.1. Ba trạng thái truy cập không được đánh đồng

1. **Tài khoản Apple reviewer/Console:** đội Apple có quyền kiểm quá trình submit theo vai trò của họ; nhà phát triển không kiểm soát danh tính cá nhân reviewer.
2. **Tài khoản demo bên trong ứng dụng:** do nhà phát triển cấp cho reviewer để trải nghiệm chức năng đòi login.
3. **Tài khoản dịch vụ backend/Apple API của CI:** credentials vận hành, **không cấp** cho reviewer.

Đừng copy App Store Connect API `.p8` hoặc admin token vào ô username demo. Reviewer chỉ cần tài khoản người dùng test đủ điều kiện để xem chức năng, không cần quyền quản trị hạ tầng.

### 11.2. Mô hình demo identities

~~~yaml
demoTenant: T-REVIEW
accounts:
  - alias: DEMO-REVIEWER-A
    workspace: W-DEMO-1
    grants: ["read:R-DEMO-101", "write:R-DEMO-101"]
  - alias: DEMO-REVIEWER-B
    workspace: W-DEMO-2
    grants: ["read:R-DEMO-202", "write:R-DEMO-202"]
reports:
  - id: R-DEMO-101
    owner: DEMO-REVIEWER-A
  - id: R-DEMO-202
    owner: DEMO-REVIEWER-B
securityInvariant: "B cannot access R-DEMO-101"
~~~

Mật khẩu/tokens **không xuất hiện** trong fixture bài học. Khi triển khai, tạo credentials riêng trong approved identity service; nhập qua các trường được Apple hướng dẫn, bảo vệ tenant và rotate sau review nếu chính sách yêu cầu.

### 11.3. Reviewer login phải bền trong thời gian rà soát

Tránh demo account tự hết hạn ngay sau submission, khóa sau vài lần thử, phụ thuộc email OTP chỉ gửi vào mailbox nội bộ, captcha không thể giải hoặc xác thực thiết bị đã đăng ký của một nhân viên. Reviewer có thể review ngoài giờ nhóm trực; account/backend phải hoạt động ổn định trong **suốt review window theo thời gian thực**, không hứa một deadline Apple sẽ review trong 24 giờ.

### 11.4. MFA/SSO: giữ an toàn mà vẫn review được

Nếu app buộc MFA hoặc SSO, phương án phù hợp là **flow demo được ủy quyền và mô tả rõ**: ví dụ tổ chức tạo sandbox IdP/reviewer role với authentication method Apple có thể hoàn thành, hoặc review-specific test credentials theo chính sách bảo mật và App Review guidance. Không tắt MFA cho **mọi** tài khoản production, không gắn static OTP trong binary và không dùng superuser token để bỏ ACL. Nếu thật sự cần người cung cấp mã qua kênh live, nêu trong notes và trực review contact — nhưng giải pháp phụ thuộc thời gian có rủi ro reviewer bị chặn, nên ưu tiên tự phục vụ.

### 11.5. Không giới hạn reviewer bằng IP/VPN/quốc gia

Review có thể diễn ra từ môi trường mạng/region khác văn phòng. Nếu backend demo chỉ mở IP allowlist nội bộ, SSL client certificate hoặc VPN của công ty, reviewer không thể thử. Chuẩn bị môi trường được bảo vệ bằng **auth và ACL**, không phụ thuộc IP Apple không được biết trước; ghi điều kiện geographic/legal access thật và hướng dẫn review phù hợp.

### 11.6. Simulator khác thiết bị thật

Một số API như camera, NFC, Bluetooth accessory, HealthKit, local network và push behavior có thể khác trên simulator/real devices. Nếu app phụ thuộc sensor/hardware không dễ sẵn có, notes phải mô tả thiết bị/phụ kiện, cách kiểm, demo account và tài liệu/video được guideline cho phép. **Không hứa feature chạy trên Simulator** khi đã biết cần phần cứng thật.

### 11.7. Dữ liệu demo phải đủ các trạng thái

Một report trống không đủ kiểm: create/edit/delete (nếu feature có), draft local, pending sync, confirmed server receipt, attachment, permission denied và record không có quyền. Với FieldNotes, tạo `R-DEMO-101` có dữ liệu synthetic, đảm bảo reviewer A có thể chỉnh sửa và reviewer B bị backend từ chối truy cập. Không dùng dữ liệu khách hàng thật làm sẵn để reviewer xem.

### 11.8. Reviewer notes cho chức năng nền

Không viết “sau đúng 30 giây, background sync hoàn tất” vì BGTaskScheduler/OS quyết định thời điểm. Hướng dẫn cách kiểm trạng thái bền và **nút retry/sync do người dùng kích hoạt** nếu build có; phân biệt local saved với server confirmed. Nếu app có push, mô tả cách gửi thông báo thử mà không cung cấp APNs private key.

### 11.9. Reviewer notes cho nội dung geo-restricted

Nếu tính năng hoặc nội dung chỉ hợp pháp/tồn tại ở khu vực nhất định, ghi rõ điều kiện geographic availability và phương án Apple reviewer có thể kiểm trong phạm vi guideline. Không giả địa chỉ/location bằng dữ liệu thật nhạy cảm hoặc yêu cầu reviewer giả mạo vị trí trái chính sách. Nếu chỉ một user có quyền, tạo demo workspace/phân quyền thử phù hợp.

### 11.10. Reviewer notes cho purchases/subscriptions nếu có

Nếu app thật có IAP: ghi cách tới paywall, sản phẩm thử, restore purchases và entitlement, cùng tài khoản/demo nếu cần. Không yêu cầu reviewer **trả tiền thật** để kiểm tính năng; tuân sandbox/review procedures Apple hiện hành. Nếu app không có IAP như fixture, `N/A` thay vì đưa instructions của hệ thống không tồn tại.

### 11.11. Khi reviewer cần giải thích về tài khoản tổ chức

Viết “Ứng dụng dùng cho người được tổ chức cấp workspace; bản demo cấp quyền tới tenant giả, reviewer không cần xin tài khoản khách hàng” rồi chỉ các thao tác thực. Nếu app có cơ chế signup/invitation-only, mô tả ai đủ điều kiện. Không yêu cầu reviewer liên hệ một doanh nghiệp khác để tự xin quyền.

### 11.12. Checklist demo access

~~~text
Demo identity created and approved by product/security:
Credentials entered in correct restricted review fields:
Login succeeds from a fresh device/network:
No unplanned MFA/OTP/VPN/geo blocker:
Tenant has synthetic data and correct least-privilege roles:
Reviewer can reach every advertised feature:
Account will remain usable through review:
No production personal/customer data accessible:
Backend logs redacted; abuse/rate limits still safe:
How to reset or rotate account after review:
~~~

Một trường username/password trong Console được điền đủ **chưa phải** test login PASS; phải có actual external network/device reproduction.

## 12. Các luồng đặc biệt cần giải thích trong ghi chú rà soát

### 12.1. Ảnh, camera và quyền truy cập thư viện

Khi dùng PhotosPicker, reviewer có thể chọn ảnh do họ chủ động cung cấp mà app không cần xin full library permission tùy API; notes hướng dẫn chọn ảnh synthetic. Nếu camera là feature riêng, phải có mô tả quyền/Info.plist tương ứng. Đừng yêu cầu reviewer cấp **mọi** quyền ảnh nếu chức năng chỉ cần chọn một file.

### 12.2. Vị trí: một lần và độ chính xác giới hạn

~~~text
Path A: allow location access -> app reads an authorized one-shot fix.
Path B: deny location access -> app permits manual address/pin if supported.
Path C: reduced accuracy -> UI explains limitation, no false precise fix.
~~~

Nếu app chỉ có Path A mà description nói vị trí tùy chọn, đây là bug/copy mismatch, không sửa bằng review note “hãy luôn Allow”. Không cung cấp precise coordinates của nhân viên hay khách hàng thật trong review documentation.

### 12.3. Offline-first: khác với server session offline

Đầu tiên login bằng demo account qua mạng hợp lệ, tải thông tin workspace có quyền, sau đó tắt mạng để tạo nháp; app hiển thị lưu local và pending. Khi mạng trở lại, iOS có thể trì hoãn sync nền; reviewer có thể mở app để xác nhận cơ chế user-visible, không cần chạy command. Trường hợp token hết hạn khi offline phải có UX `needs reauth` sau khi kết nối lại thay vì lộ data account khác.

### 12.4. Hệ thống backend hỗ trợ review không được nghỉ theo lịch nội bộ

Nếu staging demo server chỉ bật giờ hành chính hoặc tự xóa dữ liệu nightly, notes phải nêu phạm vi thật, nhưng **tốt hơn là cung cấp môi trường review ổn định**. Automated cleanup có thể làm reviewer mở R-DEMO-101 và gặp 404. Cần snapshot/seed strategy có kiểm không làm mất phiên test trong thời gian Apple rà soát.

### 12.5. Deep links và external authentication

Reviewer có thể vào app từ Universal Link, OAuth callback hoặc notification. Trong notes, mô tả **link hợp lệ không mang secret**, điều kiện login và kết quả hiển thị. Không dùng localhost hoặc redirect URI chỉ reachable trong mạng công ty. Universal Links/Associated Domains cần test trên bản signed thực và domain HTTPS, không chỉ Simulator.

### 12.6. Push notifications

Đăng ký permission và chọn kênh hiển thị theo iOS behavior; notes nên ghi push là tính năng bổ trợ hoặc cách tạo một notification test **nếu app có**. Không đưa APNs authentication `.p8`, device token thật hoặc endpoint admin trong review notes. Provider accepted không bảo đảm notification xuất hiện khi OS settings/Focus mode chặn.

### 12.7. Background location, audio, Bluetooth

App có background modes phải có **lý do sử dụng thực** và reviewer instructions phù hợp; không bật Background Modes capability chỉ để tránh bị suspend khi test. Nếu app không dùng continuous background location như FieldNotes fixture, không quảng cáo/ghi chú rằng app theo dõi nhân viên mọi lúc.

### 12.8. Sign in with Apple và login providers

Nếu app tích hợp bên thứ ba hoặc Sign in with Apple, test mọi provider được quảng cáo; rule Apple về yêu cầu hỗ trợ Sign in with Apple trong một số mô hình login cần được kiểm theo guideline hiện hành. Review account chỉ cho login email/password không đủ để chứng minh OAuth provider mới thêm hoạt động, nhưng vẫn có thể hỗ trợ reviewer truy cập phần chính khi notes giải thích rõ.

### 12.9. Account deletion và content moderation

Nếu app cho user tạo account và có User Generated Content, có thể có các nghĩa vụ về account deletion, report/block/moderation trong App Review Guidelines. Review notes chỉ ra vị trí chức năng và test role; nếu thiếu functionality bắt buộc, phải sửa app/policy. Không giấu một màn chưa triển khai bằng cách nói “chỉ dùng nội bộ”.

### 12.10. In-App Purchase và external payments

Các luồng thanh toán chịu quy tắc Apple/pháp luật/region/product đặc thù. Nếu app có subscription, cần screenshots/metadata/terms rõ theo policy và reviewer có thể tiếp cận IAP flow. **Không đề xuất workaround thanh toán ngoài app để né Apple review**, và không dùng account thật có thẻ thanh toán cho demonstration.

### 12.11. Mã hóa/export compliance

App Store Connect có các mục export compliance/encryption hoặc khai báo kỹ thuật khác tùy app. Không tự chọn “không dùng mã hóa” chỉ vì app không tự viết thuật toán, trong khi sử dụng TLS/crypto APIs. Xác minh Apple documentation và nghĩa vụ pháp lý/quốc gia khi điền; reviewer notes không phải nơi thay form khai báo.

### 12.12. Ghi chú mô tả tính năng chỉ qua hardware ngoài

Nếu feature cốt lõi yêu cầu peripheral được bán kèm mà reviewer không có, cần giải thích chi tiết, video/demo theo guidance và kênh liên hệ phù hợp. FieldNotes không cần phụ kiện theo fixture nên **không được bịa accessory requirement**. Với thiết bị thật, ảnh chụp marketing cũng phải phản ánh interaction khả thi trên thiết bị reviewer có thể kiểm.

### 12.13. Reviewer reset và trạng thái sử dụng lại

Nếu reviewer A tạo report mới, backend demo cần xử lý dữ liệu test tăng dần an toàn; có thể provision isolated workspace per review submission hoặc reset có kiểm mà không xóa data đang được review. Reviewers có thể quay lại nhiều lần; không assume feature đã test đúng một lượt rồi xóa credentials.

### 12.14. Một bản notes tốt không kể lại toàn bộ thiết kế nội bộ

Ghi đủ **ngữ cảnh mà người ngoài không tự đoán được**, như account access, path tới feature khó thấy, entitlement và behavior ngoài ý muốn do OS. Không cần cho reviewer schema DB, source code, secrets, class names hoặc tài liệu vận hành production; một ghi chú quá dài che mất bước quan trọng cũng gây hại.

## 13. TestFlight beta, App Review và App Store release không phải một cổng

### 13.1. Trình tự phân phối khái niệm

~~~mermaid
flowchart TD
    CODE["Archive / signed upload"] --> PROC["App Store Connect processing"]
    PROC --> TF["TestFlight testing and tester access"]
    PROC --> APP["App Store version metadata + submission"]
    TF --> EXT["External beta review when required"]
    APP --> REV["App Review for App Store submission"]
    REV --> APPROVED["Approved / release scheduling state"]
    APPROVED --> PUB["Released to App Store according to selection"]
~~~

Sơ đồ chỉ minh họa **các nhánh**, không bắt buộc dùng TestFlight trước mọi App Store submission. Mỗi đường có tiêu chí, nội dung beta/review và trạng thái riêng.

### 13.2. Internal vs external TestFlight

TestFlight internal testers thường được quản lý qua App Store Connect roles/group logic, external testers có quy trình Beta App Review/eligibility khi áp dụng. Số lượng testers, thời hạn builds và các màn hình cụ thể **cần kiểm Apple hiện hành**. Một build qua internal TestFlight chưa tự là App Store approved build, và external beta approval chưa thay App Store review.

### 13.3. “What to Test” khác App Review Notes

TestFlight beta notes nói người thử tập trung vào lỗi/feature nào và gửi feedback ở đâu. App Review Notes hướng dẫn **Apple reviewer** vào app và kiểm điều kiện đặc biệt. What's New là nội dung **public** của version App Store. Không dùng cùng một mẫu password/stacktrace cho cả ba kênh.

### 13.4. Screenshot TestFlight không tự là App Store asset

Tester có thể gửi screenshot qua feedback; các ảnh đó thường chứa dữ liệu cá nhân/bug UI. Không copy thẳng ảnh feedback thành product screenshots. Cần tạo **assets từ fixture tổng hợp**, đúng device/locale/layout và quyền sử dụng, rồi upload vào metadata từng locale.

### 13.5. Build processing thành công vẫn có thể chờ metadata

App Store Connect có các trạng thái build processing, version submission, review và publication. Nếu thiếu support URL hoặc App Privacy, cần sửa phần metadata/policy. Không tăng build number và upload IPA mới chỉ để chữa lỗi typo description nếu Console cho phép sửa text ở trạng thái phù hợp.

### 13.6. Khi review yêu cầu binary mới

Nếu lỗi nằm ở app (crash, login broken, privacy disclosure mismatch do SDK, thiếu account deletion), metadata notes không chữa được; sửa source/build, archive/upload candidate mới với build number phù hợp và chạy lại regression. Cần cập nhật screenshot nếu UI/feature đổi.

### 13.7. Nếu reviewer cần thêm thông tin

Apple có kênh thông báo/vấn đề trong App Store Connect như Resolution Center/App Review messages theo luồng hiện hành. Người phụ trách cần đọc yêu cầu, cung cấp điều kiện tái hiện/guidance, phân loại **metadata-only vs binary fix**, cập nhật demo access, và ghi lịch sử. Không tạo nhiều submission không nhất quán trong lúc chưa hiểu câu hỏi.

### 13.8. Phased release khác TestFlight

Phased release/phân phối có điều khiển (nếu được hỗ trợ) thuộc việc phát phiên bản chính thức tới người dùng, không phải cấp quyền beta. App đã lên Store có thể gây tác động với dữ liệu thật; phải có monitoring, forward-fix và support. “Pause phased release” không phải cơ chế tự cài lại phiên bản cũ cho mọi người.

### 13.9. Review account phải sống qua các vòng

Submission đầu có thể được hỏi bổ sung, review lại sau sửa notes hoặc binary; account demo/môi trường synthetic phải bền qua các vòng hợp lệ. Nếu đổi password, cập nhật fields bảo mật, retest fresh install và đảm bảo reviewer không bị khóa bởi old sessions/OTP.

### 13.10. Release notes và metadata có version owner

Khi build 126 bị thay bằng 127, release owner phải xác minh **bản mô tả, screenshots, What's New và review instructions** còn đúng 127. Đặc biệt, nếu sửa trạng thái đồng bộ để khắc phục lỗi review, screenshot badge cũ phải được chụp lại; không nói “UI không đổi” theo cảm tính.

### 13.11. Không tự suy Apple đã review tính bảo mật backend

App Review có nhiều mục tiêu policy/product, nhưng **không thay penetration test hay authorization test** của nhóm. Reviewer demo A đăng nhập thành công không chứng minh user B bị từ chối report của A; backend ACL vẫn cần test độc lập.

### 13.12. Dùng bằng chứng theo đúng tầng

| Tầng | Bằng chứng | Không đủ cho |
| --- | --- | --- |
| Build/Xcode | Archive và signing thành công | App Store approval |
| Transport/processing | App Store Connect nhận build | Description/screenshot compliance |
| TestFlight | Tester cài, gửi feedback | Public App Store review/availability |
| App Review | Submission response/status | Không mất nháp/offline/backend security |
| App Store release | Public version available | Mọi user đã cập nhật, mọi support URL về sau hoạt động |

## 14. Quy trình chuẩn bị và nộp phiên bản trên App Store Connect

### 14.1. Preflight: xác minh app record

Mở đúng app trong App Store Connect, xác nhận `Bundle ID`, App ID/Team ID, product page, platform (iOS/iPadOS), version đang chuẩn bị, build đã processing và quyền account. Không chọn app chỉ dựa display name; hai app có tên giống nhưng Bundle ID khác sẽ có update/data continuity khác.

### 14.2. Bước 1 — Chốt build và feature list

Gắn `marketing version 2.6.0`, `build 126`, source commit, signing/distribution channel, OS/device support và tested features. Snapshot những tính năng chỉ bật theo feature flag và demo configuration, tránh notes hứa một UI mà reviewer không thấy.

### 14.3. Bước 2 — Điền metadata từng locale

Đối với từng localization đã được thêm trong Console, rà:

- App Name, Subtitle, Description, Keywords, Promotional Text nếu dùng.
- What's New cho release update khi trường yêu cầu.
- Screenshots/App Previews ở đúng thiết bị/loại asset.
- Support URL/Marketing URL/Privacy Policy URL theo scope và localization.
- Category, age rating, copyright hoặc thông tin người bán liên quan.

Không coi dữ liệu tự lưu trong file content management system là đã **được lưu trên Console**; cần kiểm actual fields và preview.

### 14.4. Bước 3 — App Privacy và policy declarations

Đối chiếu SDKs, data flows, linked identifiers, tracking status, permissions, privacy manifests, age/content rating, encryption/export compliance và các màn policy khác Console yêu cầu. Khi câu trả lời sai/chưa có owner, đánh `BLOCKED`; không submit dựa vào việc form có thể bấm Continue.

### 14.5. Bước 4 — App Review Information

Nhập contact thực, stable demo credentials qua trường thích hợp, review notes step-by-step, thông tin hardware/regional restrictions, demo data và hướng xử lý permission. Kiểm account từ **fresh install trên mạng ngoài tổ chức**; không dừng ở việc đã viết nội dung ghi chú.

### 14.6. Bước 5 — Kiểm release build đúng kênh

Test TestFlight/internal test hoặc bản phân phối phù hợp trên thiết bị, không chỉ Xcode Preview/Simulator. Một bản archive tạo thành công nhưng thiếu runtime entitlement/migration có thể bị lỗi ngay khi review. Kiểm deep links, push, location/photos, login và offline recovery với signer/team/config dự kiến.

### 14.7. Bước 6 — Review metadata và click-path cùng nhau

Người duyệt đọc **mô tả và ảnh bên cạnh app đang chạy**. Với mỗi claim, họ vào app bằng demo account và thực hiện thao tác. Nếu copy viết “Bản đồ thời gian thực” nhưng UI chỉ cho nhập vị trí thủ công, dừng; đổi copy/asset hoặc sửa feature trước submission.

### 14.8. Bước 7 — Submit và theo dõi trạng thái

Đội release gửi submission theo workflow Apple đang hiển thị và theo dõi trạng thái (chẳng hạn preparation, waiting, in review, issues, approval/release) bằng tên thực tế tại thời điểm đó. **Không giả mọi app có cùng state machine/nhãn**, hoặc tự động public ngay sau approval; lựa chọn automatic/manual/scheduled/phased release phải được owner ghi nhận.

### 14.9. Bước 8 — Phản hồi yêu cầu bổ sung

Khi Apple hỏi trong App Review messages/Resolution Center, phân loại:

~~~text
Information issue -> provide accurate steps, demo access, contact.
Metadata issue    -> fix misleading copy/asset/URL/locale.
Policy declaration-> inspect real data flow and revise declaration.
Binary issue      -> fix app, build/upload new candidate, retest.
Account issue     -> repair demo tenant/SSO/MFA and replay review flow.
Compliance issue  -> contact appropriate legal/policy owner.
~~~

Không tự khẳng định “chỉ cần phản hồi giải thích” khi bản build có crash hoặc thiếu feature bắt buộc.

### 14.10. Bước 9 — Release và kiểm hậu phát hành

Sau approval và release action đúng policy, kiểm product page trực tiếp theo region/locale/device, live links, version và crash/support signals. App Store cache/availability có thể có độ trễ; không khẳng định “mọi người dùng đã update” chỉ vì trang storefront đã hiển thị. Hỗ trợ người dùng đang ở version cũ theo kế hoạch tương thích backend/data.

### 14.11. Thay metadata sau khi submit có thể có hệ quả

Một số trường có thể sửa trong tình trạng nhất định hoặc cần gửi lại review/version mới; điều kiện thay đổi theo field và App Store Connect state. Khi phát hiện screenshot sai, tránh “edit ngay trên production” không kiểm state; liên hệ release owner, xem lựa chọn hiện hành, ghi ảnh hưởng tới timeline và test lại asset hiển thị.

### 14.12. Mẫu điều phối trạng thái

~~~text
Version/build submitted: 2.6.0 (126)
Product metadata reviewed: PASS / FAIL / NOT RUN
Localized screenshots uploader: PASS / FAIL / NOT RUN
Support and privacy URLs tested: PASS / FAIL / NOT RUN
App Privacy declarations reviewed: PASS / BLOCKED
Review account external login: PASS / FAIL / NOT RUN
Reviewer steps on build: PASS / FAIL / NOT RUN
Device/data update path: PASS / FAIL / NOT RUN
Actual Console submission/review state: [record when observed]
Release selection: automatic / manual / scheduled / phased as applicable
Decision owner and evidence:
~~~

Không biến một record local thành thông báo đã submit nếu chưa nhìn thấy trạng thái Console thật.

## 15. Kiểm thử bộ metadata như một thành phần của bản phát hành

### 15.1. Kiểm thử ở tầng nào?

| Tầng | Cách kiểm | Không chứng minh |
| --- | --- | --- |
| Content lint | Lỗi chính tả, placeholders, claim/locale consistency | Apple uploader chấp nhận |
| Asset validation | Kích thước/format/metadata/PII/copyright review | UI trong build thật có như ảnh |
| Browser link checks | Support/Privacy URL HTTPS, contact route | Account backend hoạt động |
| iOS UI/release tests | Feature/photo/location/offline/entitlements | Public product page đã publish |
| External reviewer rehearsal | Demo login/notes/permissions trên fresh device | Apple reviewer chắc chắn approve |
| App Store Connect submission | Fields/processing/review state thực | Không có lỗi app hay backend |
| Post-release monitoring | Store appearance, crash/support metrics | Mọi thiết bị đã nhận bản |

Một QA “metadata lint PASS” không thay App Review. Một reviewer login PASS không chứng minh cả hai languages/screenshots hoặc data privacy chính xác.

### 15.2. Test matrix theo locale và thiết bị

~~~text
Locales:
  vi (primary)
  en (localized)

Platforms:
  iPhone supported screen families
  iPad supported screen families, if product targets iPad

Appearance:
  light/dark, appropriate text size

Network/account:
  offline after initial auth, online
  account DEMO-REVIEWER-A, denied B access

Metadata:
  description/subtitle, screenshot order,
  support/privacy URLs, reviewer notes.
~~~

Không cần chạy mọi cross-product combination nếu không tăng giá trị; chọn risk-based pairwise matrix, nhưng ghi **những tổ hợp chưa thử** và lý do. Locale và device family khác nhau có thể lộ text overflow/asset mismatch.

### 15.3. Golden screenshot testing và snapshot diff

UI screenshot snapshot tests có thể phát hiện layout/strings đổi, nhưng output snapshot **không tự đạt yêu cầu App Store screenshot**. Cần kiểm sau export: đúng build, synthetic data, device ratio, uploader rules và editor sign-off. Nếu snapshot thay đổi do iOS font rendering/SDK, review diff thay vì approve mọi pixel change tự động.

### 15.4. Content consistency unit check ý tưởng

~~~text
For each localized feature claim:
  assert feature is enabled in candidate build/test account;
  assert at least one reviewer step reaches the feature;
  assert screenshot labels reflect same business state;
  assert no superseded version-only feature is presented.

For each public URL:
  assert URL scheme HTTPS and configured host approved;
  assert page loads without app login and contains usable content;
  assert redirects remain in approved support/privacy domain.

For each screenshot:
  assert device/locale/source build tagged and image checks passed.
~~~

Đây là **spec để triển khai**, không phải một automated lint đã chạy. Chỉ kiểm HTTP 200 không đủ nếu trang support là placeholder “Coming soon”.

### 15.5. Kiểm sự khác nhau giữa ảnh và build

Một screenshot “Đã đồng bộ” có thể thực sự chụp ở thời điểm app chưa nhận server receipt. Test app state instrumented/reviewed dataset; nếu chưa verify, đổi screenshot sang pending hoặc tạo fixture đúng. Nhiệm vụ này thuộc product+engineering, không chỉ design assets.

### 15.6. Reviewer journey phải thử từ thiết bị trắng

Trên thiết bị/simulator với app được cài bằng đúng review-like channel, đăng nhập user demo **không có cache/session cũ**, bật/tắt mạng, grant/deny permission, mở R-DEMO-101, tạo nháp, khôi phục và gửi. Chạy ít nhất một lần ngoài mạng nội bộ để bắt SSO/VPN/timezone/captcha blockers.

### 15.7. Kiểm hạn token và quá trình review

Sandbox demo token/credentials có thể hết hạn, số lần thử login bị rate-limit hoặc backend xóa seed; test lặp qua một chu kỳ tự động cleanup của môi trường. Nếu cần reseed, có owner/monitoring và không làm mất dữ liệu session reviewer đang thực hiện.

### 15.8. Form contact phải xử lý dữ liệu tối thiểu

Kiểm form gửi được ticket với synthetic input, không hiển thị email thật cho người khác, không tự upload full console logs. Bản mobile Safari phải tải; nếu dùng CAPTCHA, test accessibility và fallback phù hợp. Một trang support có widget bị third-party cookies chặn có thể nhìn được nhưng không gửi yêu cầu được.

### 15.9. Kiểm third-party SDK thay đổi privacy answers

Khi nâng analytics/crash/attribution framework, so data flows với App Privacy labels, privacy policy và permission texts. Nếu SDK mới thu thập identifiers/background metrics khác, update metadata trước submit. **Không suy “không đổi tính năng người dùng” nghĩa là không cần privacy review**.

### 15.10. Kiểm links deep-link mở từ Store/Safari

App links/Universal Links có thể gắn team/app identifier và associated domains. Chạy on-device test với signed build, không chỉ gõ URL trong simulator. Nếu deep link mở report thuộc workspace B, backend ACL phải deny A dù URL hợp lệ. Liên kết hỗ trợ trong App Store **không nhất thiết là Universal Link** và không nên buộc chuyển vào app đang lỗi.

### 15.11. Accessibility QA song hành

Kiểm screenshot text readability, metadata không chỉ chứa ảnh chữ; ứng dụng thực dùng VoiceOver/TalkBack tương ứng nền tảng (bài này trọng tâm VoiceOver), Dynamic Type, Reduce Motion và lối thoát khi quyền bị từ chối. App Preview có captions/không phụ thuộc âm thanh nếu phù hợp. Các kiểm này ảnh hưởng khả dụng và review readiness chứ không chỉ “polish”.

### 15.12. Tài liệu evidence cuối cùng

~~~text
Case ID:
Candidate build/commit and App Store Connect version:
Locale and storefront/region:
Device/iOS version/appearance:
Source screenshot/preview checksum:
Public URL and observed response/content:
Reviewer demo account alias, not password:
Expected/actual and redacted evidence:
Status: PASS / FAIL / NOT RUN / N/A:
Tester, UTC timestamp, issue owner:
~~~

Một đoạn mô tả “đã xem xong” không có build/locale/URL không đủ khi Apple trả lại một screenshot hoặc khi đội phải tái hiện lỗi sau vài tháng.

## 16. Đo lường, điều phối lỗi và dừng nộp

### 16.1. Chỉ số nội dung không bằng số tải

Product-page conversion, viewing/engagement hoặc kết quả thử các biến thể có thể giúp cải thiện metadata, nhưng sự khác biệt do quốc gia, acquisition source, seasonality và traffic bias; **không khẳng định nguyên nhân chỉ từ tỷ lệ một tuần**. Với app B2B, tỷ lệ cài thấp có thể phản ánh người dùng phải có account tổ chức, không đồng nghĩa ảnh xấu.

### 16.2. Funnel QA metadata

~~~text
Proposed claims
  -> claims validated against build
  -> screenshots localized and approved
  -> live Support/Privacy URLs verified
  -> demo reviewer journey reproduced
  -> metadata submitted / feedback addressed
  -> product page actually available
~~~

Mỗi bước có denominator riêng. 12 screenshots được chụp ≠ 12 screenshots accepted; 10 account demo tạo ra ≠ 10 account có thể login từ mạng ngoài.

### 16.3. Ví dụ tính conversion giả

Một cohort thử nội dung sản phẩm có `2.400` product page views và `180` first-time downloads trong cùng quy tắc attribution (giả định metric được cung cấp nhất quán). Tỷ lệ \(180/2400\times100=7{,}5\%\). Cohort khác `1.500` views và `105` downloads → \(7\%\). Chênh lệch **0,5 điểm phần trăm** không tự chứng minh bộ ảnh A tốt hơn B khi traffic không được randomize và có country/device mix khác.

### 16.4. Số link hoạt động không nói chất lượng support

Nếu có 10 liên kết kiểm và 9 trả HTTP 200, availability test tỷ lệ \(9/10=90\%\). Nhưng một trang có nội dung rỗng vẫn có thể trả 200; còn trang Privacy Policy duy nhất bị 404 là **release blocker**, không thể chấp nhận chỉ vì trung bình 90% link hoạt động. Phân loại mức nghiêm trọng theo mục đích link.

### 16.5. Khả năng đăng nhập reviewer là gate nhị phân

Nếu reviewer không thể truy cập core app từ account được cấp, đây là **blocking issue**, không có ý nghĩa dùng average “95% các trường metadata đã điền”. Cho reviewer demo account hoạt động ưu tiên hơn tối ưu typography dòng thứ ba của description.

### 16.6. Đặt severity có cơ sở

| Mức nội bộ minh họa | Ví dụ | Phản ứng |
| --- | --- | --- |
| P0 | Lộ dữ liệu khách hàng trong screenshot; demo role có quyền production admin; policy khai sai nghiêm trọng | Stop submission, bảo vệ dữ liệu/incident |
| P1 | Reviewer login bị chặn; Support/Privacy link 404; screenshot mô tả feature chưa có; app crash trên review device | NO-GO tới khi sửa và retest |
| P2 | Locale phụ bị cắt caption nhưng không ảnh hưởng nghĩa, có đường sửa | Scope/owner/remediation trước release theo risk |
| P3 | Dấu câu hoặc typography nhỏ, không gây hiểu nhầm | Có thể sửa trong vòng nội dung phù hợp |

Đây **không phải severity codes của Apple**; release team phải mapping theo chính sách của tổ chức. Không giảm mức độ lộ PII chỉ vì App Store reviewer chưa báo.

### 16.7. Một phản hồi review có thể có nhiều nguyên nhân

Reviewer báo “cannot log in” có thể do password sai, SSO MFA, backend 503, geo block, account bị disable, expired test token hoặc hướng dẫn sai button. Đừng vội đổi App Name/ảnh. Thu response sanitized và tái hiện từ fresh network, phân loại rồi sửa đúng tầng.

### 16.8. Khi nào nên dừng submission?

Dừng nếu có: secrets/PII trong metadata, claim sai, reviewer không thể thử feature, Privacy Policy/App Privacy chưa được duyệt, metadata dùng ảnh của build khác, account deletion/compliance thiếu theo policy, app crash hoặc mất dữ liệu, build chưa đủ signing/provisioning. Ghi owner và điều kiện retest cụ thể; không “cứ submit rồi trả lời sau” nếu lỗi đã biết.

### 16.9. Kết quả review chưa phải bằng chứng toàn bộ QA

App Store approval cho thấy submission đã qua quy trình review của Apple; nó không đảm bảo mọi backend authorization, offline recovery, data retention, iOS OEM/network edge case đã được kiểm. Cần giữ automated regression và monitoring sau phát hành.

### 16.10. Mẫu quyết định GO/NO-GO

~~~text
Decision ID: FIELDNOTES-IOS-STORE-260
Binary: 2.6.0 (126), Bundle ID, signed build hash
Locales and screenshots/preview approvals:
Public description/What's New claim evidence:
Support URL/Privacy Policy reachability:
App Privacy/permissions/SDK compliance:
Reviewer account login + written notes rehearsal:
Device/iOS/offline migration/authorization evidence:
Review/publishing state:
Open P0/P1/P2 and owners:
Status: GO / LIMITED GO / NO-GO
Actual QA evidence, NOT RUN and N/A list:
Responsible approver and next validation:
~~~

## 17. Ma trận 80 ca AS01–AS80 kiểm metadata và khả năng rà soát

**AS01–AS80 chỉ là kịch bản kiểm thử đề xuất, chưa được thực thi.** Mỗi ID là **một ca độc lập** với fixture riêng; không lấy kết quả đăng nhập hay dữ liệu khác từ ca trước. Khi kiểm thật, ghi `App version/build, Bundle ID, locale, asset/link ID, iOS device, backend, expected, actual, evidence, status`. Nếu tính năng không tồn tại (ví dụ In-App Purchase của FieldNotes fixture), có thể ghi `N/A` kèm lý do; nếu chưa thử, bắt buộc `NOT RUN`.

### 17.1. AS01–AS10 — mô tả, claim và các trường văn bản

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **AS01** | App Name giống thương hiệu không sở hữu. | Kiểm quyền/trademark, sửa trước nộp. |
| **AS02** | Subtitle chỉ lặp lại App Name. | Biên tập thành giá trị thật có thể kiểm. |
| **AS03** | Description nói “đồng bộ tức thì kể cả offline”. | Claim FAIL; phân biệt local saved và server ACK. |
| **AS04** | What's New ghi feature chưa có ở build 126. | Content/build mismatch, dừng submission. |
| **AS05** | Keywords gồm sản phẩm đối thủ/trademark không có quyền. | Review chính sách/trademark, loại từ sai. |
| **AS06** | Description ẩn yêu cầu tài khoản tổ chức. | Nêu rõ workspace eligibility/đường hỗ trợ. |
| **AS07** | Promo text nói giảm giá đã hết. | Sửa/tắt message và xác minh quy tắc field. |
| **AS08** | App category/age rating không phù hợp nội dung. | Review questionnaire và app content thực tế. |
| **AS09** | Display name trong binary khác app-page branding. | Check expected naming và giải thích/sửa nếu gây hiểu nhầm. |
| **AS10** | Locale Việt và Anh dùng nghĩa khác nhau cho `pending`. | Glossary/biên tập để không hứa server ACK sai. |

### 17.2. AS11–AS20 — screenshots đúng thiết bị và dữ liệu

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **AS11** | Ảnh iPhone bị kéo giãn theo kích thước iPad. | Reject/reshoot đúng device family/aspect. |
| **AS12** | Ảnh của build 124 quảng cáo UI không còn ở 126. | Screenshot/build mismatch, cập nhật asset. |
| **AS13** | Screenshot chứa email/tenancy khách hàng thật. | Privacy blocker, tạo fixture synthetic từ đầu. |
| **AS14** | Screenshot gắn “Synced” khi local outbox PENDING. | Business-state mismatch, không publish ảnh. |
| **AS15** | Chữ caption bị che trên iPhone screen ratio. | Check exported asset/store preview, adjust layout. |
| **AS16** | Logo đối tác xuất hiện chưa có license. | Tạm dừng asset, xác minh quyền. |
| **AS17** | Ảnh ở Simulator nhưng feature camera không có thật. | Kiểm trên device, không dàn dựng unsupported flow. |
| **AS18** | EXIF/filename chứa dữ liệu riêng tư. | Scrub file metadata/asset provenance trước upload. |
| **AS19** | iPadOS hỗ trợ nhưng chưa kiểm sidebar/landscape. | Missing iPad evidence, test native layout. |
| **AS20** | Poster đầu là trang Settings khó hiểu, thiếu value. | Review storyboard theo hành trình người dùng. |

### 17.3. AS21–AS30 — bản địa hóa và video preview

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **AS21** | Metadata vi nhưng ảnh UI en giả có tiếng Việt overlay. | Xác minh localization thật/khả năng chấp nhận, không giả UI translated. |
| **AS22** | Text Việt bị cắt khi export screenshot. | Chỉnh layout, duyệt asset cuối. |
| **AS23** | Thời gian báo cáo mơ hồ `01/02/2030`. | Định dạng locale rõ, test label consistency. |
| **AS24** | English What's New mô tả feature khác vi. | Đồng bộ nghĩa/feature scope. |
| **AS25** | App Preview dùng stock footage thay UI app. | Kiểm hướng dẫn App Preview, capture actual feature. |
| **AS26** | Video dùng nhạc thương mại chưa được phép. | Rights/licensing blocker, thay asset. |
| **AS27** | Preview chỉ có lời nói, người xem tắt âm thanh không hiểu. | Caption/visual storytelling theo accessibility guidance. |
| **AS28** | Video sai duration/codec/resolution uploader yêu cầu. | Re-export theo rules hiện hành; actual uploader test. |
| **AS29** | Screenshot/API version không gắn source build. | Asset provenance thiếu, không đánh QA PASS. |
| **AS30** | Không có preview video dù không bắt buộc. | Không tự coi FAIL; screenshots trung thực có thể đủ. |

### 17.4. AS31–AS40 — hỗ trợ và liên kết

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **AS31** | Support URL trả 404. | Release blocker; sửa URL/page trước submit. |
| **AS32** | Support URL 200 nhưng chỉ có trang “Coming soon”. | Content/usefulness FAIL, không đủ vì HTTP 200. |
| **AS33** | Support yêu cầu login app đang crash. | Cung cấp kênh ngoài app/trang hướng dẫn công khai. |
| **AS34** | Contact email trỏ nhân viên đã nghỉ. | Sửa mailbox/team ownership và thử ticket. |
| **AS35** | Hướng dẫn support bảo người dùng xóa app đang có nháp offline. | Data-loss risk, sửa FAQ/recovery. |
| **AS36** | Trang support có form bị CAPTCHA lỗi trên Safari. | Kiểm form usability/accessibility, có fallback. |
| **AS37** | Privacy Policy URL chuyển vòng redirect. | Link FAIL, sửa HTTPS route. |
| **AS38** | Trang trợ giúp tiếng Việt chỉ có marketing CTA. | Bổ sung FAQ/contact phù hợp người dùng. |
| **AS39** | App Settings mở link support cũ, Store dùng link mới. | Kiểm redirect/backward compatibility cho bản đã cài. |
| **AS40** | Support ticket yêu cầu gửi raw access token. | Security FAIL, thay bằng redacted diagnostics. |

### 17.5. AS41–AS50 — quyền riêng tư, SDK và compliance

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **AS41** | Có Privacy Policy URL nhưng App Privacy chưa review. | Hai bề mặt riêng; khai báo đúng actual data flows. |
| **AS42** | App thu user ID/report nhưng description nói không thu thập gì. | Privacy/claim mismatch, sửa disclosures. |
| **AS43** | Thêm SDK analytics mới nhưng không cập nhật inventory. | Re-evaluate collection/tracking/privacy manifest. |
| **AS44** | iOS photo picker chỉ chọn ảnh nhưng app xin full library permission. | Review need/minimization, không yêu cầu quyền rộng vô cớ. |
| **AS45** | Vị trí bị từ chối và app crash. | Functional + claim FAIL; manual fallback. |
| **AS46** | App nói chỉ lấy location một lần nhưng bật background tracking. | Security/privacy blocker; sửa code/declarations. |
| **AS47** | Demo tenant có customer reports thật. | P0; isolate/purge synthetic-only, audit access. |
| **AS48** | Privacy policy mô tả retention khác backend implementation. | Legal/product/backend alignment trước submit. |
| **AS49** | Account creation có nhưng delete flow thiếu nếu Apple yêu cầu. | Policy/functional gap, triển khai đúng workflow. |
| **AS50** | Export compliance form được điền “none” mà chưa xác minh crypto behavior. | Review với compliance owner theo form hiện hành. |

### 17.6. AS51–AS60 — Reviewer notes, access và MFA

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **AS51** | Reviewer account chỉ truy cập được từ VPN công ty. | Login FAIL; chuẩn bị đường demo hợp lệ bên ngoài. |
| **AS52** | Tài khoản demo cần OTP gửi email nhân viên nghỉ. | Review blocker, thay demo auth scheme phù hợp. |
| **AS53** | Reviewer notes nói “thử mọi chức năng” không có steps. | Cung cấp precondition/action/expected cho feature chính. |
| **AS54** | Password demo bị đưa vào public Description. | P0 secret exposure; gỡ/rotate, dùng field review phù hợp. |
| **AS55** | Demo A có quyền production admin để mọi tính năng hiện. | Least-privilege FAIL, tạo synthetic role. |
| **AS56** | Demo B mở báo cáo R-DEMO-101 của A. | Backend must deny, reviewer access không bypass ACL. |
| **AS57** | Demo tenant bị nightly cleanup giữa review. | Sửa seed/stability/recovery và retest external login. |
| **AS58** | Reviewer notes hứa BGTask chạy sau 30 giây. | False guarantee; hướng dẫn visible pending/user-driven path. |
| **AS59** | Reviewer contact phone/email không có người trực. | Contact readiness FAIL, cập nhật owner. |
| **AS60** | Feature khó khám phá chỉ mở qua role flag không có reviewer hướng dẫn. | Notes/role-access update; không giấu feature. |

### 17.7. AS61–AS70 — TestFlight, review và build

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **AS61** | Internal TestFlight beta được cài nhưng chưa App Store review. | Không claim App Store approved. |
| **AS62** | External TestFlight Beta App Review được chấp thuận. | Không thay public App Store version review. |
| **AS63** | Chép TestFlight screenshot có PII vào App Store listing. | Privacy blocker, tạo asset từ synthetic fixture. |
| **AS64** | Build processing complete nhưng product page metadata thiếu. | Submission chưa sẵn sàng; bổ sung đúng trường. |
| **AS65** | Submission issues yêu cầu demo credentials lại. | Retest login, cập nhật secure review fields và reply. |
| **AS66** | Reviewer báo crash khi vào report. | Cần binary fix/new build, không chỉ notes. |
| **AS67** | Build 127 có UI khác nhưng screenshot còn của 126. | Revalidate/recapture version-linked assets. |
| **AS68** | Có “Ready for Release” nhưng chưa thực hiện manual release. | Không tự báo app public; kiểm Console release action. |
| **AS69** | Reviewer yêu cầu thông tin encryption/export. | Xử lý qua proper compliance form/owner. |
| **AS70** | Team dùng What's New làm nơi lưu login password. | Sai audience/secret leak, di chuyển tới field review phù hợp. |

### 17.8. AS71–AS80 — QA release, vận hành và sự cố

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **AS71** | Support page từ chối truy cập không auth. | Release gate FAIL tới khi có help/contact công khai cần thiết. |
| **AS72** | Reviewer demo login PASS nhưng offline D-17 migration chưa test. | Business update QA còn NOT RUN, không full GO. |
| **AS73** | 10 link kiểm, 9 trả HTTP 200 nhưng privacy link lỗi. | 90% numeric không đủ; privacy link là blocker. |
| **AS74** | 2.400 views và 180 downloads cohort A. | Tính conversion 7,5% theo fixture; không suy nhân quả. |
| **AS75** | 1.500 views và 105 downloads cohort B. | 7%; chênh A 0,5 pp, chưa chứng minh A tốt hơn. |
| **AS76** | Ảnh có dữ liệu khách hàng bị public. | Dừng, loại asset, incident response và audit. |
| **AS77** | Apple trả metadata issue vì screenshot sai. | Sửa asset, kiểm Console state/need resubmit. |
| **AS78** | Người dùng báo app hỗ trợ không trả lời sau release. | Kiểm contact operations/SLA, sửa Support route. |
| **AS79** | App Store approval xong, team coi backend ACL đã được kiểm. | False equivalence, phải có security tests riêng. |
| **AS80** | Hội đồng GO/NO-GO chỉ có Expected và checkboxes chưa thực thi. | Status NOT RUN, owner/evidence thiếu; không tự claim PASS. |

### 17.9. Mẫu evidence cho AS51

~~~text
Case: AS51
Layer: reviewer-access rehearsal
App: FieldNotes 2.6.0 (126), iOS / iPadOS supported target
Fixture: DEMO-REVIEWER-A, synthetic workspace W-DEMO-1
Precondition: no cached login, ordinary external network
Action: follow exact App Review Notes, authenticate, open R-DEMO-101
Expected: no VPN/MFA blocker, record is accessible by A only
Actual: [fill after authorized test]
Evidence: sanitized video/steps, HTTP status without tokens/PII
Status: PASS / FAIL / NOT RUN
~~~

### 17.10. Không kết luận từ 80 ca “đã được viết”

Chia evidence thành **content/claim QA, screenshot/media validation, external website availability, privacy & Apple forms, reviewer account/device rehearsal, App Store Connect actual submission/review**, và post-release operations. App Store uploader acceptance phải kiểm ở môi trường có quyền; web URL không có trong fixture thì test link = `NOT RUN`; test chỉ chạy trên Simulator không chứng minh các tính năng cần hardware. **Từng ca cần Actual riêng, không tự chép Expected vào cột kết quả.**

## 18. Bài thực hành FieldNotes A–M: chuẩn bị bộ nộp iOS có thể rà soát

### 18.1. Fixture, ranh giới và quy tắc chung

Hãy lập bộ metadata cho ứng dụng giả **FieldNotes iOS 2.6.0 (build 126)**, `Bundle ID = com.example.fieldnotes.ios`, hỗ trợ iPhone/iPadOS theo giả định, hai locale `vi` và `en`. Trong build thử:

| Thành phần | Dữ kiện giả | Điều kiện |
| --- | --- | --- |
| App name | FieldNotes | Chưa có trademark khác trong fixture |
| Tính năng 1 | Tạo nháp khi offline sau lần đăng nhập online đầu | Lưu local durable; không bảo đảm server đã nhận |
| Tính năng 2 | Sync khi network và auth hợp lệ | UI ACK chỉ sau `REC-17` |
| Tính năng 3 | Chọn ảnh chứng cứ | Người dùng chủ động chọn |
| Tính năng 4 | One-shot location tùy chọn | Có manual fallback khi permission denied |
| Tính năng 5 | Xem report thuộc workspace | Backend kiểm per-report ACL |
| Unsupported features | Offline first-time login, realtime continuous GPS, E2EE, subscription | **Không quảng cáo** |
| Account A | `DEMO-REVIEWER-A`, `W-DEMO-1` | Có quyền `R-DEMO-101` |
| Account B | `DEMO-REVIEWER-B`, `W-DEMO-2` | Có quyền `R-DEMO-202`, **không** `R-DEMO-101` |
| Local draft | `D-17` revision 5 | Thuộc A, chưa server ACK |
| Sync operation | `OP-17 PENDING` | Retry cùng ID; chỉ ACK nếu nhận `REC-17` hợp lệ |
| Review account | Password nhập vào App Store Connect restricted review field | Không cung cấp password/OTP thật trong bài |
| Public Support URL minh họa | `https://support.example.com/fieldnotes` | **Placeholder**, không mặc định tồn tại |
| Public Privacy URL minh họa | `https://www.example.com/fieldnotes/privacy` | **Placeholder**, không mặc định tồn tại |
| Screenshots dự kiến | 5 scenes/locale trên iPhone, thêm iPad khi target yêu cầu | Phải xác minh Console device sizes hiện hành |

**Quy tắc bắt buộc:** Từng phần **A–M là một ca độc lập**. Khi bước nhắc `D-17`/`OP-17`, reset về fixture của chính bước đó; **không** cộng nháp, server receipts, version changes hoặc metrics qua các phần. Các URL `example.com` chỉ là **placeholder**; status HTTP của chúng chỉ được giả lập trong bài E, không đại diện thực tế. Không suy một testcase mô tả đã được chạy. Dữ liệu/roles đều synthetic, không liên hệ khách hàng hay Apple accounts thật.

### 18.2. Phần A — Nhận diện bốn loại metadata

Phân loại vào **public App Store product page, public What's New, restricted App Review Information, external support/privacy**:

~~~text
A1: "Tạo biên bản và lưu nháp khi offline."
A2: "Phiên bản này cải thiện trạng thái chờ đồng bộ."
A3: "Sign in with the demo account in Review fields,
     open R-DEMO-101 and disable Wi-Fi to inspect pending state."
A4: "FAQ: Do not uninstall while reports are waiting to sync."
A5: "Demo account login password."
~~~

Yêu cầu: chỉ ra nơi lưu từng mục, tránh nơi hiển thị công khai cho password; A4 nên được đặt trực tiếp ở đâu và có được quảng cáo là đã server backup chưa?

### 18.3. Phần B — Sửa mô tả thổi phồng

Marketing đề xuất:

> “FieldNotes tự động đồng bộ mọi biên bản ngay lập tức kể cả không có mạng, định vị liên tục với độ chính xác tuyệt đối và mã hóa đầu cuối 100%. Ai cũng xem được mọi báo cáo.”

Dựa fixture, viết lại **2–4 câu tiếng Việt trung thực**, đề cập khi nào cần account, trạng thái nháp và vị trí tùy chọn. Nêu ít nhất bốn claims sai và cách chứng minh bằng test.

### 18.4. Phần C — Storyboard ảnh và trạng thái sai

Một bộ ảnh dự kiến:

~~~text
S1: Authorized report list with synthetic titles.
S2: Form for creating D-17.
S3: Offline UI shows badge "Đang chờ đồng bộ".
S4: Evidence photo chosen from fixture library.
S5: Designer changes "Đang chờ đồng bộ" to "Đã đồng bộ"
    in Photoshop; there is NO server receipt.
~~~

Yêu cầu chọn ảnh nào có thể cân nhắc dùng sau QA, ảnh nào phải sửa, tạo replacement scenario nào mới được hiển thị “Đã đồng bộ”. Cần chụp thực từ build và thiết bị/locale ra sao?

### 18.5. Phần D — Bản địa hóa vi/en và iPad

Một iPhone screenshot locale vi hiển thị “Đang chờ đồng bộ”; tệp tiếng Anh được designer đổi text overlay thành “Synced” để ngắn hơn. iPad screenshot được tạo bằng cách stretch PNG iPhone. Yêu cầu sửa semantics, thiết kế luồng QA và chỉ ra ranh giới giữa iPhone/iPad requirements và localization thật. Có thể tự dự đoán exact Apple pixel dimensions từ bài này không?

### 18.6. Phần E — Link hỗ trợ và quyền riêng tư

Trong **môi trường kiểm thử giả riêng E**, crawler nhận:

~~~text
Support URL: HTTP 200; content="Coming soon"; no contact route.
Privacy Policy URL: HTTP 404.
Marketing URL: HTTP 200; informational product overview.
All URLs are sample domains, not real hosted pages.
~~~

Yêu cầu phân loại pass/fail **theo mục đích**, không chỉ HTTP status. Nêu support page phải có ít nhất bốn thông tin và privacy URL phải sửa trước submit hay không.

### 18.7. Phần F — Review login với SSO/MFA

~~~text
Account A can sign in only from company VPN.
MFA OTP goes to an employee's private mailbox.
Reviewer notes: "Please contact the sales team to enable login."
The report R-DEMO-101 exists, but external reviewer cannot reach it.
~~~

Yêu cầu thiết kế một hướng truy cập tự phục vụ **an toàn và phù hợp review**, giữ backend ACL, không nhúng master token vào IPA và không tắt MFA cho production users. Liệt kê bằng chứng cần test.

### 18.8. Phần G — Luồng offline và hai tài khoản

Fixture G độc lập:

~~~text
G0: DEMO-REVIEWER-A logs in online.
G1: A creates D-17 rev5, OP-17 pending; network disabled.
G2: App is killed/reopened, still offline.
G3: Network returns; POST OP-17 reaches server and commits REC-17.
G4: HTTP response is lost.
G5: A logs out; B logs in and opens R-DEMO-202.
G6: Late callback and worker for A may still run.
~~~

Yêu cầu viết **reviewer instructions** cho trạng thái pending/confirmed mà không hứa BGTask fixed deadline; nêu hành vi đúng khi G4/G5/G6 và điều **không được hiển thị trong screenshot**.

### 18.9. Phần H — App Privacy và SDK mới

Ứng dụng thu report content, login identifier, ảnh do người dùng chọn và push token; location chỉ theo user action. Một bản build 126 thêm crash analytics SDK thu diagnostic events theo hành vi provider. Nhóm content vẫn điền “No data collected” và privacy policy chỉ nói “chúng tôi lưu tất cả trên thiết bị”. Yêu cầu giải thích vì sao cần data inventory + SDK documentation/server review, cách xử lý App Privacy và Privacy Policy; có thể tự suy rằng app tracking theo ATT là có/không chỉ từ câu “có analytics” không?

### 18.10. Phần I — TestFlight khác App Review

Hai ca độc lập:

~~~text
I1: Build 126 available to internal TestFlight testers.
I2: External TestFlight Beta App Review completed for build 126.
Neither statement mentions App Store product page metadata submission.
~~~

Yêu cầu xác định điều gì đã được chứng minh và điều gì **chưa được chứng minh** về việc app được App Review cho phát hành chính thức. Phân biệt `What to Test`, `What's New` và `App Review Notes`.

### 18.11. Phần J — Conversion và tính nhân quả

Hai nhóm dữ liệu **độc lập, không có phân bổ ngẫu nhiên**:

~~~text
Cohort A: product page views = 2400, first-time downloads = 180.
Cohort B: product page views = 1500, first-time downloads = 105.
~~~

Tính conversion mỗi cohort, độ chênh **điểm phần trăm**, và giải thích vì sao chưa thể kết luận thumbnail/screenshot A tốt hơn. Phân biệt số lượt tải với người dùng active.

### 18.12. Phần K — Quyết định với 10 links

Một dashboard test link **độc lập** có `10` links, `9` trả 200, một `Privacy Policy URL` trả 404. Đồng thời screenshot có dữ liệu khách hàng thật bị phát hiện trước submission. Hãy tính tỷ lệ links trả 200, xác định có thể GO không, chỉ ra hành động ưu tiên để ngăn lộ PII và sửa privacy policy.

### 18.13. Phần L — Khi review feedback cần phân loại

Trong ba ca **độc lập**, reviewer gửi:

~~~text
L1: Cannot sign in as demo account; backend 403 on login.
L2: Screenshot displays a button removed from build 126.
L3: App crashes immediately after choosing a photo on iPad.
~~~

Yêu cầu phân loại `demo infrastructure/account`, `metadata` hay `binary`, chọn sửa/thử lại hợp lý, nêu có cần build mới không và cách cập nhật notes/version assets.

### 18.14. Phần M — Dossier GO/NO-GO và reviewer script

Lập hồ sơ theo mẫu:

~~~text
ID: FIELDNOTES-IOS-REVIEW-260
App: FieldNotes iOS 2.6.0 (126)
Bundle ID and team/signing review:
Public copy claims & What's New verified:
vi/en screenshot/image copyright & source build:
iPhone/iPad supported dimensions and preview status:
Support URL/Privacy Policy URL external content test:
App Privacy/SDK/permissions/account deletion as applicable:
Review account/SSO/MFA external login and per-object ACL:
Reviewer steps for offline draft + authorized server receipt:
TestFlight status vs actual App Store Connect review state:
AS01-AS80 execution evidence and NOT RUN/N/A list:
Open P0/P1/P2 and owners:
Decision: GO / LIMITED GO / NO-GO
Release, support and rollback/forward-fix owner:
~~~

Kèm **5–8 bước App Review Notes** bằng tiếng Anh hoặc tiếng Việt rõ ràng tùy workflow/team, không chứa demo password thật. Nếu F hoặc K chưa được sửa, giải thích vì sao không được GO.

## 19. Đáp án tự đối chiếu A–M

### 19.1. Đáp án A — Metadata theo audience

**A1**: description hoặc screenshot caption công khai sau khi claim được kiểm. **A2**: public What's New của `2.6.0 (126)`, với điều kiện thực sự có thay đổi. **A3**: App Review Notes trong thông tin dành cho reviewer. **A4**: FAQ trên **Support URL** và có thể link từ in-app Help; không nói “đã server backup” vì `OP-17` còn pending. **A5**: chỉ demo credentials qua field review có kiểm soát của App Store Connect/Apple-approved mechanism, **không** đưa vào description, screenshot, What's New hay bài học. Review notes có thể dẫn tới field credentials mà không in mật khẩu.

### 19.2. Đáp án B — Copy trung thực

Một cách viết:

> “FieldNotes giúp nhân viên có tài khoản workspace ghi biên bản và lưu nháp trên thiết bị khi kết nối không ổn định. Khi có mạng và phiên đăng nhập hợp lệ, bạn có thể gửi biên bản và xem trạng thái chờ đồng bộ hoặc đã nhận xác nhận. Bạn có thể chủ động chọn ảnh và thêm vị trí một lần; nếu không cấp quyền vị trí, ứng dụng hỗ trợ nhập thông tin thủ công.”

Claims sai trong đề: (1) `sync ngay kể cả offline` trái khả năng gửi server; (2) `realtime GPS liên tục` không có; (3) `độ chính xác tuyệt đối` không thể bảo đảm; (4) `E2EE 100%` không được hỗ trợ; (5) `ai cũng xem mọi báo cáo` trái backend per-object ACL. Kiểm bằng test offline `PENDING` vs server receipt, one-shot location/denied fallback, crypto architecture và A/B ACL test. Không tự thêm claim khác để câu văn đẹp hơn.

### 19.3. Đáp án C — Ảnh chụp theo sự thật

`S1–S4` có thể cân nhắc sau khi chứng minh là **capture từ app thật**, build 126, đúng locale/device/source synthetic/asset rights. **S5 không hợp lệ** vì Photoshop đổi badge thành `Đã đồng bộ` khi server chưa commit/ACK; phải loại. Để chụp success, tạo **kịch bản độc lập**: online, authorized DEMO-REVIEWER-A, POST `OP-17`, backend trả verified `REC-17`, UI chuyển sang trạng thái confirmed rồi mới chụp. Không dùng ảnh mock screenshot như evidence hệ thống đã đồng bộ.

### 19.4. Đáp án D — Hai lỗi khác nhau

`Waiting to sync` mới khớp `Đang chờ đồng bộ`; `Synced` làm sai semantics và có thể dẫn người dùng xóa nháp chưa gửi. iPad screenshot phải được chụp/test trên **iPad native layout** hoặc phương án export được Apple hỗ trợ, **không kéo giãn iPhone PNG**. Mỗi locale phải check UI strings/overlays/length, và device screenshot dimensions lấy từ **App Store Connect tại thời điểm nộp**, không đoán pixel numbers trong bài.

### 19.5. Đáp án E — HTTP 200 chưa phải support usable

**Support URL FAIL** dù 200 vì chỉ “Coming soon”, không có contact/FAQ. Cần ít nhất sản phẩm/nền tảng hỗ trợ, cách liên hệ, hướng dẫn offline nháp chưa sync, đăng nhập/account recovery, và privacy/data request links hoặc hành vi tương đương phù hợp. **Privacy Policy URL FAIL** vì 404, là release blocker cần sửa; **Marketing URL** có thể PASS bước reachability/content khi thực sự là product overview hợp lệ, nhưng không thay hai trang kia. Vì domain chỉ là placeholder, tất cả kết quả chỉ là giả trong scenario E; ngoài đời **NOT RUN** cho tới khi test website thật.

### 19.6. Đáp án F — Self-service reviewer account có ACL

Tạo dedicated synthetic tenant `W-DEMO-1`, DEMO-REVIEWER-A được phép login từ external network qua approved test auth flow mà reviewer có thể hoàn thành, không lệ thuộc VPN hay private mailbox OTP; cung cấp credentials qua field review phù hợp, reviewer notes chỉ cách vào `R-DEMO-101`. Giữ MFA/password policy của production users; không hardcode privileged token/bypass backend ACL. Test fresh install/no-cache trên mạng ngoài, role permissions, server availability khi reviewer quay lại, logout/relogin, denied access với B và contact fallback. Chỉ sau thực chạy mới đánh PASS.

### 19.7. Đáp án G — Local bền và remote không chắc chắn

Sau G1/G2, `D-17 rev5` vẫn ở local, `OP-17 PENDING`; UI không nói đã gửi. G3 server đã commit nhưng **G4 response mất** nên client không được suy thất bại vĩnh viễn hoặc tạo OP mới; phải reconcile/retry **cùng `OP-17`**, xác minh receipt `REC-17` trước local ACK. G5/G6 callback A đến muộn không làm lộ report A trên màn B, worker A không dùng B token; backend từ chối B trên `R-DEMO-101`. Hướng dẫn reviewer tắt mạng sau login, kiểm trạng thái local, bật mạng, kích hoạt sync theo khả năng app, **không đặt deadline BGTask**. Screenshot pending và success chỉ chụp ở hai fixture đúng; không chụp dữ liệu A trên B screen hoặc hứa synced ở G4.

### 19.8. Đáp án H — Privacy declarations cần data inventory

App thực thu user ID, report content, selected images, push token và crash diagnostics nếu SDK gửi; local+server data flows phải được phân loại theo định nghĩa Apple. “No data collected” và “tất cả chỉ trên thiết bị” trái fixture; phải kiểm backend, privacy manifests, third-party SDK documentation, consent/permission, retention và sửa **App Privacy responses lẫn Privacy Policy**, cùng claims public nếu có. **Không thể tự xác định ATT tracking chỉ từ “có analytics”**; tracking có định nghĩa về cross-app/company data uses, linking/sharing và consent riêng.

### 19.9. Đáp án I — Beta ≠ public review

`I1` chứng minh build có thể được internal TestFlight tester tiếp cận nếu đã xác minh cài thực; không chứng minh App Store product page hay review. `I2` chứng minh đi qua Beta App Review cho external testing theo điều kiện, **không đồng nghĩa App Store release approved**. `What to Test` là hướng dẫn beta testers, `What's New` công khai cho người dùng version update, `App Review Notes` chỉ đường cho Apple reviewer; không chép passwords vào các bề mặt công khai.

### 19.10. Đáp án J — Conversion đúng mẫu, không chứng minh nhân quả

| Cohort | Phép tính | Conversion |
| --- | --- | --- |
| A | \(180/2400 \times 100\) | **7,5%** |
| B | \(105/1500 \times 100\) | **7,0%** |
| A trừ B | \(7,5-7,0\) | **+0,5 điểm phần trăm** |

Không randomize traffic: locale/region/source/device khác nhau có thể giải thích chênh lệch; views/downloads phải cùng định nghĩa/attribution. **Downloads ≠ active users**, một lượt tải không chứng minh user đăng nhập hoặc hoàn thành business journey. Để kết luận về screenshot cần experiment hợp lệ và kiểm sample size/confounders.

### 19.11. Đáp án K — Tỷ lệ 90% không đủ GO

\(9/10\times100=90\%\) links trả HTTP 200. **Privacy Policy URL 404** khiến một link bắt buộc không hoạt động, thêm **screenshot có PII thật** là privacy incident/high severity: **NO-GO**, không công khai metadata. Tạm dừng export/upload, loại ảnh bị ảnh hưởng, kiểm asset backups/staged copies và quyền truy cập, sử dụng synthetic data, xem có exposure ngoài phạm vi hay chưa, sửa privacy policy URL/page, thử lại trên browser ngoài và cập nhật audit. Không “đạt 90% link pass nên tiếp tục” vì gate theo mức quan trọng chứ không average.

### 19.12. Đáp án L — Nhận diện tầng cần sửa

- **L1:** Demo account/backend/auth configuration issue; xác định nguyên nhân 403, quyền tenant/SSO/role/geo, sửa authorized review environment/credentials/notes, retest fresh external login. Không tự loại backend ACL; **chưa chắc** cần binary mới nếu app flow đúng.
- **L2:** Metadata screenshot sai build; chụp lại từ 126 và sửa asset/review metadata trong state cho phép; thường **không cần** sửa binary nếu nút bị xóa là intentional.
- **L3:** **Binary functional defect** trên iPad; điều tra PhotosPicker/transfer/cancellation/memory, sửa code rồi build 127/new candidate khi cần, UI/device regression, chụp lại assets nếu UI thay đổi. Một reviewer note “đừng chọn ảnh” không sửa crash.

Mỗi ca độc lập, không suy reviewer gặp cả ba lỗi trong một submission. Nếu build thay, cập nhật provenance và mọi nội dung liên quan.

### 19.13. Đáp án M — Dossier có thể kiểm chứng

Hồ sơ gồm Bundle ID, build/signed artifact, locales, source screenshots, public URLs, privacy/data flows, reviewer account và note flow, iPhone/iPad tests, TestFlight vs App Store state, các status AS01–AS80 và P0/P1 owners. Một mẫu 8 bước notes:

~~~text
App Review instructions — FieldNotes iOS 2.6.0 (126)
1. Launch on a supported iPhone or iPad with internet access.
2. Use DEMO-REVIEWER-A credentials entered in the designated
   App Review login fields. No corporate VPN or hardware is required.
3. Open Reports and select R-DEMO-101 in workspace W-DEMO-1.
4. Disconnect the network after sign-in; edit and save a local draft.
5. Reopen the app. The draft should remain "Waiting to sync".
6. Restore network access and use the in-app sync action if available;
   the confirmed state appears after a valid server receipt.
7. Optionally select a synthetic photo. If location is denied,
   use the supported manual location field.
8. Contact the App Review address in the submission if demo access
   is unexpectedly unavailable; no live customer data is involved.
~~~

Đây là **mẫu notes** phải điều chỉnh theo UI/build thật, không xác nhận đã có account/demo server. Nếu tình huống F (VPN/MFA blocker) hoặc K (link privacy lỗi/ảnh PII) chưa sửa, **NO-GO** dù toàn bộ copy và các screenshot khác trông tốt. `NOT RUN` phải còn nguyên cho mọi test chưa chạy.

### 19.14. Rubric tự chấm

| Tiêu chí | Điều kiện đạt |
| --- | --- |
| Audience | Public description, What's New, private reviewer info và support tách đúng |
| Truthfulness | Claim/ảnh/preview thống nhất với build và account role |
| Technical | Source device/locale/build và uploader constraints được kiểm |
| Privacy | Synthetic data, URL/privacy labels, SDK and permission audit |
| Reviewability | Reviewer self-service account/notes có thể tái hiện |
| Quantitative | 7,5%, 7,0%, 0,5 pp và 90% được diễn giải đúng |
| Release | GO/NO-GO theo severity, Actual không suy từ Expected |

Một câu trả lời có copy đẹp nhưng không xử lý reviewer login, PII trong ảnh hoặc link Privacy Policy hỏng vẫn **không đạt** bộ hồ sơ chuẩn bị App Store an toàn.

## 20. Checklist nghiệm thu, ownership và runbook khi Apple yêu cầu sửa

### 20.1. Checklist public copy

- [ ] `Bundle ID`, marketing version và build được nêu đúng trong hồ sơ nội bộ.
- [ ] App Name/Subtitle mô tả đúng tên và giá trị, không dùng trademark/claims chưa có quyền.
- [ ] Description phản ánh feature có thật, hạn chế login/account/region và điều kiện offline.
- [ ] Không ghi “server đã đồng bộ” nếu chỉ lưu local hoặc request timeout.
- [ ] What's New bám sát diff của đúng version, không chứa reviewer credentials.
- [ ] Promotional Text/Keywords/Category/age rating phù hợp actual app và chính sách.
- [ ] Từng locale có chính tả/thuật ngữ nhất quán, không copy một UI dịch giả.
- [ ] Không đưa service/admin credentials, release signing keys, token hoặc dữ liệu khách hàng vào metadata.
- [ ] Mọi claim có evidence từ build hoặc được loại bỏ trước submission.

### 20.2. Checklist ảnh chụp và App Preview

- [ ] Mỗi asset có source build/commit, thiết bị, locale, fixture và người duyệt.
- [ ] Ảnh lấy từ giao diện ứng dụng thật, không vẽ một chức năng chưa tồn tại.
- [ ] iPhone/iPad device families, orientation, pixel size, format theo uploader hiện hành.
- [ ] Không kéo giãn screenshot khác aspect ratio để vượt qua upload validation.
- [ ] Không có PII, precise GPS, access token, QR chứa secret, notification riêng tư.
- [ ] Copyright/trademark/media assets có quyền sử dụng.
- [ ] Chữ caption, crop/safe-area và contrast đọc được trên màn nhỏ.
- [ ] Pending vs ACK trạng thái phản ánh đúng local/server data.
- [ ] App Preview, nếu có, thể hiện thao tác thật, video/audio/caption hợp lệ.
- [ ] Mỗi locale được kiểm cả UI string và text overlay, không thay nghĩa để vừa ảnh.
- [ ] App Store Connect uploader/preview đã thực nhận asset hoặc ghi NOT RUN.
- [ ] Thay binary/UI lớn kéo theo re-review screenshots.

### 20.3. Checklist Support URL và chính sách công khai

- [ ] Support URL là HTTPS, được tổ chức sở hữu, không phải placeholder `example.com`.
- [ ] Website mở từ Safari ngoài app, không cần đăng nhập vào app đang lỗi.
- [ ] Có tên sản phẩm, hướng dẫn login, offline/sync, quyền, cách liên hệ.
- [ ] Contact form/email thực hoạt động, được trực và có người thay thế.
- [ ] Không khuyên uninstall app chứa nháp chưa gửi như default fix.
- [ ] Privacy Policy URL thực hoạt động, nội dung được legal/privacy owner duyệt.
- [ ] App Privacy responses, third-party SDK behavior, purpose strings và policy nhất quán.
- [ ] Các link redirect/locale/mobile display/keyboard accessibility được test.
- [ ] Không có support form thu mật khẩu/token/raw customer report tùy tiện.
- [ ] Có chủ thể giám sát link health sau release.

### 20.4. Checklist reviewer demo access

- [ ] Đã tạo reviewer account với **synthetic tenant và quyền tối thiểu**.
- [ ] Apple Review fields chứa credentials đúng cơ chế; không đưa password ra public page.
- [ ] Login test thành công trên fresh iOS device/simulator + external network.
- [ ] Không cần corporate VPN, employee mailbox OTP, device whitelist bất khả thi.
- [ ] MFA/SSO test path được security approve, không bypass production ACL.
- [ ] Account sẽ còn sử dụng trong review, backend demo không tự tắt/cleanup làm hỏng.
- [ ] Reviewer có bước rõ để tìm mọi feature được quảng cáo.
- [ ] Feature phụ thuộc hardware/region/permission có giải thích và fallback hợp lệ.
- [ ] Offline instructions phân biệt local save với receipt, không hứa background deadline.
- [ ] Có contact person/email/phone theo trường bắt buộc và được theo dõi.
- [ ] Reviewer B không thể đọc R-DEMO-101 của A; backend test độc lập PASS.
- [ ] Khả năng rotate/reset demo credentials sau review có owner.

### 20.5. Checklist release/submission state

- [ ] Build processing và signing/entitlements đã được kiểm trên target iOS.
- [ ] TestFlight beta review status không bị ghi là App Store review approval.
- [ ] Public metadata cho đúng locale và version được lưu/preview trong App Store Connect.
- [ ] Age/content privacy/export compliance forms xử lý đúng theo account/app.
- [ ] Reviewer notes và public What's New có nội dung riêng, đúng audience.
- [ ] Actual review submission/publishing state có ngày giờ, người quan sát.
- [ ] Sửa metadata sau khi nộp được xem xét theo state/version rules hiện hành.
- [ ] Có quyết định phát hành manual/automatic/phased nếu được hỗ trợ.
- [ ] Không kết luận mọi người dùng đã thấy version chỉ vì Apple processing xong.
- [ ] Có monitoring, hotfix/forward-fix, privacy incident và support on-call owners.

### 20.6. Checklist kiểm thử và kết quả AS01–AS80

- [ ] Mỗi ca có Expected/Actual/evidence/status, chưa chạy = NOT RUN.
- [ ] Screenshot asset validation tách khỏi uploader acceptance và app/device testing.
- [ ] Support website kiểm nội dung/contact thực, không chỉ HTTP status.
- [ ] Privacy SDK inventory được review sau thay dependency.
- [ ] Reviewer account kiểm từ fresh install và network ngoài tổ chức.
- [ ] iPad/native device conditions được kiểm nếu app hỗ trợ.
- [ ] Authentication/session/account A/B và offline D-17/OP-17 được thử.
- [ ] Có phân biệt metadata-only fix và binary rebuild khi App Review hỏi.
- [ ] P0/P1 blocker không bị “đạt trung bình 90%” che khuất.
- [ ] Có người sign-off và mô tả residual risks, N/A có lý do.

### 20.7. Runbook A — App Review không đăng nhập được

~~~text
1. Capture App Review message and exact build/version (no password).
2. Verify the intended demo account still exists and is enabled.
3. Reproduce on a clean external network/device with no cached auth.
4. Inspect SSO, MFA, geo/IP restrictions and backend health.
5. Confirm tenant/report permissions and synthetic data availability.
6. Repair demo access via authorized identity/account process.
7. Recheck account B cannot access A's R-DEMO-101.
8. Update appropriate secure Review fields and concise notes.
9. Reply via the Apple review communication channel; retain evidence.
~~~

Đừng viết public description “password: …” hoặc tắt MFA của toàn bộ người dùng để reviewer vào được. Không tạo super-admin credential chỉ để né 403.

### 20.8. Runbook B — Screenshot bị từ chối hoặc sai nội dung

~~~text
1. Identify locale, device class, uploader error and version.
2. Check source build vs current feature/UX state.
3. Remove asset with PII/copyright/false claims immediately.
4. Seed synthetic data and capture from actual target app.
5. Export supported dimensions/format without distortion.
6. Verify caption/localization, crop, legibility and consent.
7. Preview/upload in the correct App Store Connect localization.
8. Document reviewer/product approval and replacement checksum.
9. Respond with factual correction and revalidate dependent assets.
~~~

Nếu ảnh quảng cáo `Đã đồng bộ` nhưng build chưa có verified receipt, **sửa business semantics và screenshot**, không chỉ tăng chất lượng JPG.

### 20.9. Runbook C — Support/Privacy URL lỗi

~~~text
1. Confirm the URL exactly as entered into App Store Connect.
2. Test from a normal external browser/network and mobile Safari.
3. Check TLS, redirects, HTTP status, page content and contact form.
4. Restore real Support FAQ/Privacy Policy with approved ownership.
5. Ensure no credentials or customer data leak through redirect/query.
6. Recheck in-app Help links for older installed builds.
7. Record live test evidence, privacy/legal sign-off and UTC timestamp.
8. Resume submission only after critical URLs are functional.
~~~

Một website 200 “Coming soon” không đủ và một privacy link 404 là **blocker**. Không tạm nhập Marketing URL thay Privacy Policy URL để vượt validation.

### 20.10. Runbook D — Reviewer nêu privacy/data mismatch

Đóng băng metadata/candidate khi cần, lấy data inventory từ iOS code/third-party SDKs/backend, kiểm App Privacy taxonomy, tracking definitions, privacy manifests/required reason APIs, permission purpose strings và account deletion. Cập nhật app/code hoặc declarations/Privacy Policy theo thực tế, thực hiện test và legal/security review. **Không chọn “No data collected” chỉ để giảm câu hỏi** khi report/user ID/analytics được gửi đi.

### 20.11. Runbook E — Review notes mô tả feature không tới được

So sánh feature flag, demo account role, navigation path, region/backend config, build version và release notes. Nếu feature tồn tại nhưng thiếu đường truy cập, bổ sung steps/role hợp lệ và retest. Nếu feature chưa triển khai hoặc chỉ có trong build khác, sửa binary hoặc metadata, đừng bắt reviewer “tự hiểu” hay viết notes bịa đường UI.

### 20.12. Runbook F — Binary crash khi reviewer chọn ảnh/vị trí

Thu crash report đã scrub, tái hiện iPhone/iPad theo iOS version/permission states, kiểm PhotosPicker transfer, retained file/URI-like references, task cancellation, main-thread/actor use, memory và Info.plist purpose strings. Fix code và test device/regression; upload candidate mới với build number phù hợp, kiểm screenshots/What's New/review guide sau thay đổi. **Một notes “đừng bấm nút đó” không phải fix**.

### 20.13. Runbook G — Dữ liệu cá nhân xuất hiện trong product page

Ưu tiên containment: dừng xuất bản hoặc thay asset theo khả năng Console, hạn chế quyền truy cập bản xuất, điều tra exposure/affected people, giữ bằng chứng pháp chứng được phép, kích hoạt incident/privacy response owner. Thay bằng fixture tổng hợp, scrub file metadata/preview/video, kiểm bản dịch locale khác/Store caches và thêm pre-export PII review gate. Không chỉ “blur một ô” mà bỏ qua bản gốc trong artifacts.

### 20.14. Runbook H — App đã được duyệt nhưng người dùng báo không vào được

Đây có thể là backend outage, expired certificate/SSO, account/tenant permission, region availability, App Store propagation hoặc in-app migration. Kiểm version, device, support route, synthetic reproduction và release/feature flag; không đổ toàn bộ cho App Review. Nếu user đang có nháp chưa gửi, **không khuyến nghị uninstall/xóa app data** khi chưa có kế hoạch bảo toàn. Có hotfix/forward-fix và thông báo theo mức ảnh hưởng.

### 20.15. Runbook I — Bản địa hóa sai sau khi sửa metadata

Kiểm field/locale nào thực sự được lưu, primary locale/fallback, screenshot texts, date/number units và App Store preview theo territory. Đừng sửa tệp `vi` rồi suy `en` được cập nhật; mỗi localization là một bề mặt QA. Nếu UI của binary còn English-only, cần đối chiếu claim “đã hỗ trợ tiếng Việt” và kế hoạch dịch UI thật.

### 20.16. Mười câu hỏi đóng submission

1. Người dùng đang nhìn **đúng mô tả của build 126** hay của roadmap?
2. Ảnh có phải capture app thật với dữ liệu synthetic, đúng iPhone/iPad/locale không?
3. Trạng thái “đã đồng bộ” có verified server receipt không?
4. Support URL có giúp người dùng khi app/login không hoạt động?
5. Privacy Policy và App Privacy có đúng dữ liệu SDK/backend thực tế không?
6. Reviewer có demo account tự phục vụ từ mạng ngoài, không cần VPN/OTP nhân viên?
7. Review notes có đủ steps tìm feature đặc biệt và denied-permission fallback?
8. Beta TestFlight có bị nhầm với public App Store approval không?
9. Metadata và screenshot có được đối chiếu sau lần đổi build cuối không?
10. Mọi ca AS01–AS80 chưa chạy đã được giữ `NOT RUN` chứ không tự điền PASS?

Nếu còn PII trong ảnh, demo login không dùng được, Privacy Policy URL hỏng hoặc build crash, **NO-GO** cho tới khi có actual evidence sửa lỗi. Một checklist chỉ được đánh dấu sau khi thực thi là kết quả; tài liệu này mới xác định **điều phải kiểm**.

## 21. Tài liệu tham khảo, cây quyết định và kết luận

### 21.1. App Store Connect và yêu cầu metadata

- [Apple Developer — App Store Connect Help](https://developer.apple.com/help/app-store-connect/): điểm bắt đầu cho app information, product page, screenshots, localizations, App Review Information và trạng thái phát hành.
- [App Store Connect Help — Manage app information](https://developer.apple.com/help/app-store-connect/manage-app-information/): các trường metadata, quyền chỉnh sửa và trạng thái từng phiên bản.
- [App Store Connect Help — Reference](https://developer.apple.com/help/app-store-connect/reference/): tham chiếu yêu cầu ảnh, app previews, metadata và các đặc tả được Apple công bố.
- [Apple — App Store Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): nguyên tắc metadata accuracy, chức năng tối thiểu, user-generated content, login, IAP và quyền riêng tư.
- [Apple — App Store Review](https://developer.apple.com/app-store/review/): tổng quan review process, chuẩn bị submission và phản hồi vấn đề.

**Những giới hạn cụ thể** như character counts, file sizes, supported iPhone/iPad screenshots, privacy form fields và account-specific requirements phải xem trong **App Store Connect + Apple guidelines phiên bản hiện hành**, không suy từ một bảng số lưu trong giáo trình. Bài này không tra web/live policy và không login Console.

### 21.2. App Privacy và quyền riêng tư

- [Apple — App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/): cách khai App Privacy và phân loại dữ liệu theo định nghĩa Apple.
- [App Store Connect Help — Manage app privacy](https://developer.apple.com/help/app-store-connect/manage-app-privacy/): luồng khai báo dữ liệu và metadata privacy.
- [Apple — Privacy manifests](https://developer.apple.com/documentation/bundleresources/privacy_manifest_files): privacy manifest declarations cho app/SDK trong phạm vi được quy định.
- [Apple — App Tracking Transparency](https://developer.apple.com/documentation/apptrackingtransparency): tracking authorization theo chính sách/API.
- [Apple — Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/): diễn giải dễ hiểu, thiết kế giao diện, quyền và accessibility.

Một SDK crash/analytics có thể tạo dữ liệu cần khai dù không xuất hiện trong screenshot. **Privacy Policy URL, App Privacy labels, privacy manifests, ATT và Info.plist purpose strings là các nghĩa vụ khác nhau**, không mục nào tự thay hết các mục còn lại.

### 21.3. Xcode, TestFlight và SDK native

- [Apple — TestFlight](https://developer.apple.com/testflight/): beta distribution và tester workflows.
- [Apple — App Store Connect Help: Test a beta version](https://developer.apple.com/help/app-store-connect/test-a-beta-version/): internal/external tester setup, beta information và Beta App Review.
- [Apple — Xcode Documentation](https://developer.apple.com/documentation/xcode): archive, run, debugging và signing của binary trước submission.
- [Apple — XCTest](https://developer.apple.com/documentation/xctest): UI tests và screenshot attachments.
- [Apple — PhotosUI](https://developer.apple.com/documentation/photosui): PhotosPicker media selection.
- [Apple — Core Location](https://developer.apple.com/documentation/corelocation): authorization và location accuracy.
- [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): iOS background scheduling theo system policy.
- [Apple — User Notifications](https://developer.apple.com/documentation/usernotifications): notification authorization/delivery và user-visible behavior.

Code Swift/XCTest/`xcrun simctl` trong bài là **mẫu cấu trúc chưa thực thi**. Kiểm SDK/Xcode version và API availability theo deployment target trước khi đưa vào CI screenshot pipeline.

### 21.4. Cây quyết định thông tin phải đặt ở đâu

~~~text
Is it a benefit or limitation the end user should know before install?
  -> App Store description/subtitle/screenshots (truthful, localized).

Is it a change included in this specific release?
  -> Public What's New text for that version.

Is it a how-to or troubleshooting path usable when app is inaccessible?
  -> Public Support URL and help content.

Does it describe data collection/retention/tracking and user rights?
  -> Privacy Policy, App Privacy responses and applicable declarations.

Does only Apple reviewer need it to access a hidden workflow?
  -> App Review Information / Review Notes / restricted demo fields.

Does it guide beta testers to reproduce issues?
  -> TestFlight What to Test/beta-specific information.

Is it an API token, real user private data or admin credential?
  -> Not public metadata; store and transmit only via approved secure
     workflow, with least privilege and explicit need.
~~~

### 21.5. Cây quyết định phản hồi khi App Review hỏi

~~~mermaid
flowchart TD
    REPORT["App Review reports an issue"] --> CLASS{"Which layer fails?"}
    CLASS --> COPY["Description/screenshot/localization"]
    CLASS --> ACCESS["Demo account/MFA/SSO/backend access"]
    CLASS --> PRIV["Privacy policy/App Privacy/compliance"]
    CLASS --> BIN["Binary crash/missing functionality"]
    COPY --> QA["Correct asset and revalidate target locale/build"]
    ACCESS --> REPRO["External clean-device login and ACL regression"]
    PRIV --> OWNER["Privacy/legal + SDK data flow review"]
    BIN --> FIX["Code fix, new build, device regression"]
    QA --> RESPONSE["Respond in official review channel"]
    REPRO --> RESPONSE
    OWNER --> RESPONSE
    FIX --> RESPONSE
~~~

Không có một cách sửa chung cho mọi review issue. Đặc biệt, **bản app crash phải sửa code**, không chỉ cập nhật đoạn mô tả; **support URL hỏng phải sửa website**, không chỉ đề nghị reviewer bỏ qua.

### 21.6. Mười hai điều không nên nhầm

~~~text
Public description      != App Review Notes.
What's New              != TestFlight What to Test.
Apple account credential!= App demo user credential.
Privacy Policy URL      != completed App Privacy declaration.
Screenshot image file   != uploader-accepted, truthful App Store asset.
Simulator screenshot    != evidence of all hardware APIs on real device.
Localized overlay text  != actual UI localization.
HTTP 200 support page   != functioning user help channel.
Review demo login PASS  != backend ACL/security PASS.
TestFlight beta approval!= App Store public version approval.
App Review approval     != entire mobile/backend QA certification.
Review submitted        != available to every App Store user.
~~~

### 21.7. Chuỗi bằng chứng tối thiểu

~~~text
Public statement
  -> reproducible app feature on candidate build
  -> matching localized screenshot/caption and device evidence
  -> matching Support/Privacy content and policy declarations
  -> reviewer can access via safe demo account and exact steps
  -> actual App Store Connect submission/review state
  -> release/monitoring ownership after publication
~~~

Mọi mũi tên là một điểm có thể FAIL độc lập. Nếu thiếu actual evidence ở một điểm, đánh `NOT RUN` hoặc `BLOCKED`, không “gán mặc định xanh” vì các bước trước đã hoàn tất.

### 21.8. Giới hạn và sự khác nhau giữa kỹ thuật và phê duyệt

- Bài học chỉ viết một **Markdown Knowledge** theo STEP 4; không kiểm App Store Connect, website giả, Xcode build, screenshot size hiện hành hoặc demo backend thực tế.
- Các URL `example.com`, identifiers, version 2.6.0 (126), accounts A/B và server receipt `REC-17` là **fixtures học tập**.
- **AS01–AS80 là planned cases**, không có test nào tự được coi đã chạy.
- Bài thực hành A–M được tách independent cases; các phép tính \(180/2400\), \(105/1500\), \(9/10\) là **kết quả toán học của ví dụ**, không có nguồn dữ liệu sản phẩm thật.
- STEP 6 học thuật/content QA là bước **khác**, không được đánh dấu hoàn thành khi chỉ có file written/readback.
- Người triển khai phải xem yêu cầu Apple có hiệu lực theo app/platform/region/account và nhận đủ approvals của product/privacy/security trước submission thật.

### 21.9. Mười nguyên tắc của bộ metadata đáng tin

1. **Mô tả điều đã có**, không quảng bá roadmap như feature của build.
2. **Ảnh từ app thật**, đúng thiết bị, locale, build và quyền dữ liệu.
3. **Pending khác synced**; trạng thái backend phải đúng trước khi nói xác nhận.
4. **Support URL phải giúp được người bị chặn ngoài app**, không chỉ trang marketing.
5. **Privacy policy và App Privacy theo data flow/SDK thực**, không theo cảm tính.
6. **Review notes có precondition/action/expected** để người không thuộc nhóm nội bộ thử được.
7. **Demo account quyền tối thiểu, không dữ liệu thật**, không bỏ ACL vì muốn qua review.
8. **TestFlight khác App Store review**, What's New khác beta/review notes.
9. **Theo dõi version-linked evidence**, đặc biệt khi build đổi sau screenshot.
10. **Không tự ghi PASS khi chưa chạy**, và luôn có owner xử lý phản hồi hậu phát hành.

### 21.10. Kết luận

**Chuẩn bị mô tả, ảnh chụp, thông tin hỗ trợ và ghi chú rà soát** là một công việc phát hành iOS có cả nội dung, kỹ thuật, bảo mật, pháp lý và vận hành. Public product page phải giúp người dùng hiểu app **thực sự làm gì** và điều kiện sử dụng; screenshots/App Previews phải khớp đúng UI, build, thiết bị và locale; Support URL phải hoạt động khi người dùng không thể mở app; Privacy Policy/App Privacy phản ánh chính xác đường dữ liệu; App Review Information phải cho reviewer **đường truy cập an toàn, tự phục vụ và đủ rõ để kiểm từng chức năng**.

Đối với ứng dụng như FieldNotes, rủi ro không chỉ là một ảnh sai kích thước hay URL 404. Nếu marketing gọi nháp offline là “đã đồng bộ”, user có thể xóa dữ liệu chưa được server nhận. Nếu reviewer chỉ có tài khoản VPN/MFA nội bộ, app có thể không được kiểm dù binary hoàn toàn chạy. Nếu screenshot chứa khách hàng thật hoặc demo user có quyền quá rộng, một phần metadata trở thành sự cố riêng tư. Nếu bản TestFlight chạy tốt nhưng quyền iPad/PhotosPicker hoặc backend authorization chưa thử, App Review submission vẫn thiếu bằng chứng release readiness.

Ma trận **AS01–AS80**, bài thực hành **FieldNotes A–M**, checklist và runbooks đưa tất cả về chuỗi `Claim → Build → Asset/URL → Reviewer access → Actual result → Release decision`. Một bản chuẩn bị tốt không hứa Apple chắc chắn chấp thuận; nó **giảm lỗi có thể tránh, giúp reviewer hiểu đúng sản phẩm và bảo vệ người dùng từ trước khi cài đặt tới sau khi phát hành**.
