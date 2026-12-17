# Phân phối beta bằng TestFlight và thu phản hồi

## 1. Vì sao TestFlight là một phần của phát hành iOS?

Một ứng dụng iOS có thể **build/Archive thành công** nhưng vẫn gặp lỗi khi được cài qua kênh phân phối thực tế: bản build dùng backend sai, phiên đăng nhập bị mất sau khi cập nhật, Share Extension không nhập được dữ liệu, ứng dụng crash trên một phiên bản iOS, hoặc người dùng không biết cách gửi báo lỗi. Trước khi gửi sản phẩm lên App Store, đội phát triển nên vận hành **một vòng beta có kiểm soát** thay vì chỉ chuyển trực tiếp từ máy lập trình viên sang khách hàng.

**TestFlight** là dịch vụ Apple dùng để phân phối ứng dụng/bản cập nhật **chưa phát hành chính thức** cho các nhóm kiểm thử nội bộ và bên ngoài. Nhóm phát triển tải build lên **App Store Connect**, chọn tester groups và builds, chuẩn bị thông tin “What to Test”, cho phép người thử cài bằng ứng dụng TestFlight rồi thu **screenshot feedback, crash feedback, nhận xét và số liệu mức độ tham gia**. Beta là một hoạt động học hỏi và sửa lỗi; **có build trong TestFlight không đồng nghĩa app đã được App Review phê duyệt để phát hành công khai**.

Bài thuộc chương **Phát hành iOS** của học phần **MOBILE_APPLICATION_DEVELOPMENT**, tập trung thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, SDK native, vòng đời, quyền truy cập, offline storage và background work. Phần này đi sâu **TestFlight trên iOS/iPadOS**, không suy quy tắc Google Play closed testing áp dụng cho TestFlight. **SPECIAL_NOTE được giao rỗng; không có PRACTICE_CONTEXT**. Ứng dụng mẫu **FieldNotes**, tester IDs, dữ liệu và các run kết quả đều **tổng hợp để học**, không phải một dự án Apple thực hay một chiến dịch beta đã chạy.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **build/upload/processing/internal testing/external beta review/testing/App Store release**.
2. Thiết kế các **nhóm tester có mục tiêu**, chọn đúng kênh internal hoặc external và hiểu giới hạn/điều kiện phân phối.
3. Chuẩn bị **App Store Connect record, signing, bundle ID, build number, Xcode Archive và Test Information**.
4. Tạo **What to Test** có bước tái hiện, kỳ vọng và cách gửi phản hồi; dùng email hoặc public link có giới hạn.
5. Thu **crash reports, screenshot feedback, comments, app/device/OS/build metadata** một cách tôn trọng quyền riêng tư.
6. Phân loại, khử trùng lặp, ưu tiên phản hồi; tách **lỗi ứng dụng, lỗi backend, lỗi môi trường và đề xuất UX**.
7. Tính **invitation conversion, install funnel, participation, crash frequency, coverage và release gates** với đúng mẫu số.
8. Thử **offline→online, account switching, push, Share Extension, login, iOS lifecycle và StoreKit sandbox** trên beta.
9. Xử lý **build hết hạn, group sai, external review chưa duyệt, public link bị lộ và lỗi dữ liệu** có quy trình.
10. Lập báo cáo go/no-go để chọn build App Store dựa trên **bằng chứng**, không dựa vào cảm giác “không ai phàn nàn”.

## 2. Bản đồ quy trình từ Xcode đến phản hồi

~~~mermaid
flowchart TD
    CODE["Pin code commit, Xcode, iOS SDK, signing"] --> QA["Automated + physical-device QA"]
    QA --> ARCHIVE["Xcode Product → Archive"]
    ARCHIVE --> UPLOAD["Upload to App Store Connect"]
    UPLOAD --> PROCESS["Apple processing and export-compliance checks"]
    PROCESS --> GATE{"Eligible TestFlight build?"}
    GATE -- "No" --> REPAIR["Fix signing/metadata/processing and upload new build"]
    REPAIR --> UPLOAD
    GATE -- "Yes" --> INTERNAL["Internal groups: controlled smoke"]
    INTERNAL --> DECIDE{"External beta needed?"}
    DECIDE -- "Yes" --> EXT["External group + Test Information + beta review"]
    DECIDE -- "No" --> RUN["Collect internal test evidence"]
    EXT --> APPROVAL{"Beta review approved?"}
    APPROVAL -- "No" --> REPAIR
    APPROVAL -- "Yes" --> INVITE["Email invites or public links"]
    INVITE --> RUN["Tester installs/uses build"]
    RUN --> FEEDBACK["Screenshots, crash reports, comments, metrics"]
    FEEDBACK --> TRIAGE["Reproduce → classify → fix → verify"]
    TRIAGE --> RELEASE{"All mandatory gates passed?"}
    RELEASE -- "No" --> CODE
    RELEASE -- "Yes" --> STORE["Select tested build + App Review submission"]
~~~

### 2.1. TestFlight không thay App Store Review

**TestFlight App Review** dành cho external beta builds và có phạm vi/trạng thái riêng. **App Review để xuất bản ứng dụng** là quy trình khác. External beta build đã được duyệt vẫn có thể bị từ chối khi submit bản phát hành chính thức do metadata, privacy, business model hoặc vấn đề phát sinh.

### 2.2. Upload không đồng nghĩa được mời tester ngay

Sau khi Xcode báo upload thành công, Apple vẫn cần **processing** trước khi build xuất hiện và đủ điều kiện testing. Các trạng thái như **Missing Compliance, Ready to Submit, Waiting for Review, In Beta Review, Testing, Rejected, Expired** không có nghĩa tương đương. Đội vận hành phải ghi **build status thực từ App Store Connect**, không chỉ exit code của xcodebuild.

### 2.3. Thu phản hồi là một vòng lặp, không phải hộp thư bỏ quên

Một feedback có giá trị khi được gắn **build, device/OS, bối cảnh, cách tái hiện, expected/actual, mức ảnh hưởng, owner và trạng thái xác minh**. Phản hồi của tester giúp xác định vấn đề nhưng **không tự là kết quả đã được tái hiện** hoặc test tự động.

## 3. Những giới hạn TestFlight cần nhớ đúng

Theo tài liệu [Apple TestFlight Overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/) và hướng dẫn chính thức tính đến **15/12/2026**:

| Thuộc tính | Quy tắc Apple | Diễn giải thực dụng |
|---|---|---|
| **Internal testers** | Tối đa **100 App Store Connect users** có quyền truy cập nội dung của app | Không phải 100 email khách hàng bất kỳ. |
| **External testers** | Tối đa **10.000 người/app** | Có thể mời bằng email hoặc public link theo cấu hình. |
| **Thời gian một build** | Có thể thử tối đa **90 ngày** | Hết hạn thì build không còn dùng để testing; phải upload build mới. |
| **External beta review** | Build gửi external testing cần đi qua **TestFlight App Review** theo quy trình; first build cần full review, later builds cùng version có thể không | Không đồng nghĩa App Store public review. |
| **Internal Only** | Build upload là **TestFlight Internal Only** chỉ thêm được vào internal groups | Không nâng thành external bằng cách đổi tên group. |
| **Tạo external group** | Hiện tại phải có **internal group trước** | Kiểm App Store Connect UI/roles, không copy workflow cũ. |
| **Beta review submissions** | Hiện hướng dẫn giới hạn **6 builds/24 giờ** và **một build/mỗi app version đang review tại một thời điểm** | Không upload liên tục để lách review queue. |

**Giới hạn là quy định sản phẩm tại ngày audit**, không phải một hằng số bạn nên hardcode vào hệ thống mãi mãi. Kiểm trang Apple chính thức trước chiến dịch beta tương lai, nhất là khi app trải rộng nhiều nền tảng.

### 3.1. Hai loại tài khoản trong cùng quy trình

**App Store Connect user** là thành viên team có role/app access cho internal testing. **External tester** có thể là người dùng độc lập được mời, **không cần role App Store Connect**. Đưa một customer vào App Store Connect chỉ để họ test sẽ cấp quyền quản lý không cần thiết; ưu tiên external testing.

### 3.2. Build expiration khác hết hạn developer certificate

**90 ngày** là thời hạn TestFlight của một build beta, không phải lời khẳng định mọi signing certificate cũng hết hạn sau 90 ngày. Nếu certificate/profile có vấn đề, đó là một **signing/distribution issue khác**, cần chẩn đoán riêng.

### 3.3. Public link không phải kênh phân phối public App Store

Một public invite link cho external tester chỉ mở **đăng ký beta** với giới hạn và điều kiện do team thiết lập. Người tham gia vẫn cài qua TestFlight và có thể phải đợi build external approved; link không biến ứng dụng thành sản phẩm được App Store phát hành rộng rãi.

### 3.4. Không suy “100 + 10.000 là 10.100 người cài thành công”

Các con số là **giới hạn enrollment/participation** theo kênh, không phải số người đã chấp nhận, cài, mở app hoặc thực hiện test. Funneling và device compatibility làm số active testers nhỏ hơn nhiều.

## 4. Môi trường và quyền truy cập cần chuẩn bị

Trước khi mở TestFlight tab, nhóm cần:

1. **Apple Developer Program** với membership/team thích hợp.
2. **App Store Connect app record** đúng **Bundle Identifier** của app định kiểm.
3. **Xcode/SDK** đáp ứng yêu cầu upload theo thời điểm; build Release ký/archived đúng Team/entitlements.
4. **Marketing/app information, encryption/export compliance**, privacy policy, test login/backend information khi áp dụng.
5. **App Store Connect roles** có quyền quản trị tester, build và feedback theo công việc.
6. **CI/QA test devices** đại diện OS versions, form factors và quyền/điều kiện người dùng thực.
7. **Synthetic accounts/test data**, backend environments và bảo vệ production data.

### 4.1. Điều kiện upload iOS tại ngày 15/12/2026

Apple yêu cầu ứng dụng gửi lên App Store Connect từ **28/04/2026** được build bằng **Xcode 26+** với **iOS/iPadOS 26 SDK** tương ứng. Với iOS/iPadOS, từ **09/09/2026** app upload phải có deployment target tối thiểu **iOS 13+**. Đây là policy **tại thời điểm viết**, không được giữ mãi nếu Apple thay đổi. Xem [Apple Upcoming Requirements](https://developer.apple.com/support/upcoming-requirements/).

### 4.2. Không trộn deployment target với SDK version

Một app được build bằng **iOS 26 SDK** vẫn có thể đặt **iOS deployment target thấp hơn** nếu toolchain và APIs hỗ trợ. Target OS tối thiểu không phải iOS SDK được dùng để compile. Cũng không phải mọi iPhone/iPad ngoài đời đều hỗ trợ deployment target của bạn; cần test compatibility.

### 4.3. App ID và TestFlight Internal Only

TestFlight build phải có **application identifiers trong provisioning** theo hướng dẫn Apple. Nếu dùng upload option **TestFlight Internal Only**, chỉ dùng nội bộ, không thể chuyển build ấy sang external testing. Nếu kế hoạch gồm external beta, hãy chọn **đúng distribution method khi upload** từ đầu.

### 4.4. Export compliance không được bỏ qua

App sử dụng các chức năng mật mã có thể cần trả lời **US export compliance** hoặc cung cấp tài liệu theo luật/Apple. Build có thể xuất hiện trạng thái **Missing Compliance**; đây không phải bằng chứng code compile sai. Đội privacy/legal/release cần xem đúng trường hợp, không tự khai “không dùng encryption” nếu có TLS/crypto.

## 5. Ba loại kiểm thử: local, internal, external

| Hình thức | Ai test? | Mục tiêu | Không thay thế |
|---|---|---|---|
| **Local unit/UI/instrumented & device QA** | Developer/QA trên project | Logic, lifecycle, UI, database, crash reproduction | Kiểm cài qua Apple beta channel và người dùng ngoài team. |
| **TestFlight internal** | App Store Connect users, tối đa 100 | Smoke signing/backend, regression, nhanh chóng phát hiện lỗi | Trải nghiệm đa dạng của người dùng ngoài công ty. |
| **TestFlight external** | Người ngoài đội, tối đa 10.000 | Thiết bị/mạng/hành vi thực tế, UX, accessibility, phản hồi | App Review chính thức và dữ liệu production đủ quy mô. |

### 5.1. Nên bắt đầu beta nhỏ

Ví dụ FieldNotes có 12 tester nội bộ, chưa nên phát link ra 2.000 người khi **login, save note và offline replay** chưa ổn. Phát nhỏ trước giúp nhận feedback có kiểm soát, giảm rủi ro lộ thông tin test/prod và tránh làm data migration nhiều người gặp lỗi đồng thời.

### 5.2. Mục tiêu internal và external khác nhau

Internal thường biết rõ architecture, có thể gửi reproduction logs và xác minh test criteria. External testers thường phản ánh **cách hiểu nút bấm, onboarding, thông báo, hiệu suất trên mạng yếu**, và cần chỉ dẫn dễ hiểu. Một nhóm internal PASS không tự chứng minh UX tốt cho external.

### 5.3. TestFlight không thay sandbox backend

TestFlight là **kênh phân phối app**, không tự tách API/backend production của FieldNotes. Nếu config của beta trỏ vào production server, nó vẫn có thể ghi dữ liệu thật. Đừng hiểu “TestFlight” nghĩa toàn bộ hệ thống dữ liệu đã chạy trong sandbox; **chỉ StoreKit IAP có sandbox behavior do Apple định nghĩa**, còn backend của bạn phải được cấu hình/kiểm riêng.

## 6. Xác định một build không nhập nhằng

Mỗi vòng beta cần khóa **version, build number, source commit, archive/artifact, signing, backend config, feature flags, TestFlight group và test period**.

| Thuộc tính | Ví dụ FieldNotes giả định |
|---|---|
| App name | FieldNotes |
| Bundle ID | **com.example.fieldnotes** |
| Marketing version | **2.4.0** |
| Build number | **2407** |
| TestFlight build key nội bộ | **IOS-2.4.0-2407** |
| Source commit | **COMMIT_A** (placeholder) |
| Backend | **staging.fieldnotes.example** (placeholder, không phải địa chỉ đã tạo) |
| Group | **INT-QA**, **EXT-ACCESSIBILITY** |
| Start date | **15/12/2026** |
| Test window | **15–21/12/2026** trong fixture |

### 6.1. Version và build không tự là cùng một số

**CFBundleShortVersionString** là phiên bản người dùng thấy (ví dụ 2.4.0), còn **CFBundleVersion** là số build dùng phân biệt các upload/version states. Mỗi upload phải tuân **App Store Connect build-number uniqueness/ordering rules**. Đừng upload hai IPA khác nhau rồi gọi cả hai đều 2.4.0 (2407) và mong App Store Connect phân biệt.

### 6.2. Artifact hash chống gắn nhầm feedback

Hash **archive/IPA final bytes** và lưu run metadata. Apple TestFlight có thể phân phối **thinned variants** của app tùy thiết bị; hash file upload không đồng nghĩa hash bytes cài trên từng máy. Sử dụng **App Store Connect build identity** và crash symbol UUID cho triage, không giả mỗi thiết bị có nguyên IPA upload.

### 6.3. Không hardcode backend thật trong bài học

Domain và account fixture chỉ dùng minh họa. Với sản phẩm thật, bản TestFlight có thể cần **staging vs production-like backend**; config phải được review và tester được thông báo liệu thao tác có ảnh hưởng dữ liệu thật hay không.

## 7. Phát build từ Xcode Organizer

Trình tự thao tác thường gặp:

1. Mở project/workspace bằng Xcode đáp ứng App Store Connect SDK requirement.
2. Chọn **scheme** chính và **Release** configuration, kiểm **Signing & Capabilities** của app/extension.
3. Chạy unit/UI tests, preflight test data và actual-device smoke khi cần.
4. Chọn **Any iOS Device (arm64)/generic iOS destination** phù hợp, **Product → Archive**.
5. Trong **Organizer → Distribute App**, chọn workflow App Store Connect/TestFlight đúng mục tiêu; **không chọn TestFlight Internal Only** nếu cần external.
6. Validate signing/entitlements, export compliance, app metadata rồi upload.
7. Mở **App Store Connect → Apps → FieldNotes → TestFlight**, theo dõi processing đến khi build có trạng thái phù hợp.
8. Ghi **archive ID, build number, upload time, processing result, linked tester group** và release owner.

### 7.1. Không mặc định một archive là một build đang testing

Archive tồn tại trên máy không có nghĩa **upload** thành công; upload success không nghĩa **processed**; processed không nghĩa **gán vào group**; gán group chưa chắc external review đã approved. Tracking mỗi bước giúp tránh câu “đã phát beta rồi” khi testers thực tế vẫn chưa cài được.

### 7.2. Xcode Cloud và external testers

Với **Xcode Cloud**, Apple ghi rằng builds có thể cần **được thêm thủ công vào groups** trong App Store Connect; đừng suy mọi cloud build tự đi tới đúng group. Cấu hình flow chính xác theo [Add internal testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/).

### 7.3. Thay đổi Bundle ID là thay application identity

Một bundle **com.example.fieldnotes.beta** được Apple xem là app identity khác **com.example.fieldnotes**. Điều này có thể tốt nếu muốn beta song song nhưng làm thay đổi **local container, keychain/access-group, app record và update path**. Không đổi Bundle ID chỉ để chữa upload conflict khi người dùng đang có dữ liệu.

## 8. App Store Connect: phân biệt các trạng thái

| Trạng thái ví dụ | Đặc điểm | Người vận hành làm gì? |
|---|---|---|
| **Upload accepted / processing** | Apple đang xử lý binary | Theo dõi processing và metadata/compliance; chưa mời. |
| **Missing Compliance** | Chưa hoàn tất encryption/export compliance theo yêu cầu | Bổ sung thông tin/tài liệu chính xác. |
| **Ready to Submit** | Build có thể đủ điều kiện internal hoặc gửi beta review | Chọn group/test info và review path. |
| **Waiting for Review / In Beta Review** | External build đang đợi/được xét | Không báo external đã được quyền cài. |
| **Rejected** | Apple từ chối beta build/metadata | Đọc reason, sửa build/metadata, resubmit đúng quy trình. |
| **Testing** | Build đang phân phối cho nhóm phù hợp | Thu install, sessions, feedback, crashes. |
| **Expired** | Build hết hạn testing hoặc được expire theo workflow | Phát build mới, không suy dữ liệu tester được di chuyển tự động. |

Các tên/mô tả trạng thái ở đây dùng để **giải thích**, hãy đọc [Apple — App build statuses](https://developer.apple.com/help/app-store-connect/reference/app-uploads/app-build-statuses) trên UI chính thức theo nền tảng/version. Không tự xây code chỉ so sánh các label giao diện mà không kiểm API enums/nuances.

### 8.1. App Store public states là một đường khác

**Ready for Distribution/Waiting for Review/Rejected** trong App Store release workflow không đồng nghĩa TestFlight Beta Review states. Khi chọn build phát hành, có bước **App Review submission** và các yêu cầu privacy/screenshots/age rating/policy độc lập.

### 8.2. Reviewer cần test credentials khi app có đăng nhập

Nếu beta build cần login và external review không có đường truy cập, có thể bị trì hoãn/từ chối. Cần **test account an toàn, không chứa user secrets thật, có thể reset**, mô tả feature flags/kịch bản cho reviewer khi Apple yêu cầu. Không chia sẻ production admin password qua Test Information.

### 8.3. Processing failure và runtime failure không được trộn

Build không xuất hiện do signing/export compliance là **distribution blocker**. Build xuất hiện và tester cài được nhưng crash khi mở là **product defect**. Sửa khác nhau: đừng đổi signing certificate khi lỗi thực tế là view lifecycle.

## 9. Tạo nhóm Internal Testing cho smoke test đầu tiên

**Internal testers** là những người có quyền App Store Connect với app phù hợp, giới hạn **100**. Apple hiện cho phép nhóm internal được cấu hình **tự phân phối các build mới** hoặc thêm build thủ công, tùy nguồn upload/setting; **Xcode Cloud builds có yêu cầu thêm build thủ công** nêu trong tài liệu. Không dùng role Account Holder một cách tùy tiện chỉ để người thử cài beta.

### 9.1. Thao tác từng bước

1. Trong **App Store Connect → Apps → FieldNotes → TestFlight**, vào **Internal Testing**.
2. Tạo hoặc chọn nhóm **INT-QA**.
3. **Invite Testers**, chọn **App Store Connect users** có app access (QA/developer/product owner) theo role.
4. **Add Builds**, chọn đúng **version 2.4.0 / build 2407**, kiểm nó không ở trạng thái Processing/Missing Compliance.
5. Điền **What to Test** rõ ràng: test offline note save, sync replay, account switch, App Group/share flow và permissions.
6. Chọn tự động phân phối/thông báo nếu đúng workflow, hoặc thêm/thông báo thủ công theo chính sách nhóm.
7. Xác nhận **tester nhận lời mời, chấp nhận và cài**; không lấy số invitation làm số installations.

### 9.2. Internal testing vẫn cần permission và dữ liệu an toàn

Nhân viên của công ty vẫn là người dùng beta trên thiết bị, có thể dùng Apple Account cá nhân. Hãy thông báo **app có thể chưa ổn định**, dữ liệu staging có thể bị reset, nên dùng **test accounts/notes**, không chụp màn hình chứa dữ liệu thật.

### 9.3. Duyệt nội bộ trước external

Ví dụ nhóm đặt **mandatory internal gate**: build mở được, login/Logout đúng, một note offline lưu bền, sync idempotent, không bị lộ notes giữa USER-A và USER-B, push deep link về đúng account. Nếu chưa đạt, **giữ external chưa phát**, dù beta review có thể được gửi.

### 9.4. Internal-only build là một thuộc tính build

Nếu bản được upload với nhãn **TestFlight Internal Only**, Apple chỉ cho thêm vào **internal tester groups**. Đây là hạn chế **của build upload**, không phải tên của tester group. Muốn external, cần **upload/build có distribution eligibility phù hợp** và TestFlight beta review.

## 10. Tạo External Testing group và qua Beta App Review

External testers là người ngoài App Store Connect team, có thể gồm người dùng mục tiêu, beta community, accessibility testers hoặc khách hàng đồng ý tham gia. Theo [Apple Invite external testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/invite-external-testers), hiện cần có **internal testing group** trước khi tạo external group.

### 10.1. Trình tự cho nhóm external

1. Chọn **TestFlight → External Testing → + → Create Group**, ví dụ **EXT-ACCESSIBILITY**.
2. Chọn **Add Builds**, chỉ định version/build đã xử lý xong.
3. Cung cấp **What to Test**, test information, Feedback Email và liên hệ beta review cần thiết.
4. Chọn **Automatically notify testers** hoặc ghi rõ sẽ **Notify Testers thủ công** sau approved.
5. Nếu yêu cầu, chọn **Submit Review** rồi theo dõi **Waiting for Review/In Beta Review**.
6. Khi approved và build eligible, mời qua **email hoặc public invitation link**.
7. Kiểm tester nhận invite, accept, install, hoàn thành flows; đưa feedback vào triage.

### 10.2. Một version không thể có nhiều builds beta review đồng thời tùy ý

Apple mô tả **một build mỗi app version đang review tại một thời điểm** và tối đa **sáu builds submitted cho TestFlight App Review trong 24 giờ**. Nếu build 2407 đang chờ review, upload 2408 không mặc nhiên thay nó hoặc khiến cả hai được external duyệt song song. Kiểm trạng thái và release queue.

### 10.3. First build review và các build tiếp theo

**Build đầu** gửi cho external testing cần xét duyệt đầy đủ; những build tiếp theo của **cùng version** có thể không cần full review. Từ “có thể” quan trọng: **không bảo đảm auto approved**, Apple vẫn được xem xét build/metadata và có thể yêu cầu thông tin.

### 10.4. Lỗi test information có thể ngăn beta review

Nếu Beta App Description mơ hồ, cần login nhưng thiếu thông tin test, hoặc đường link test sai, Apple có thể cần clarification. Dùng **test accounts tối thiểu, note seed giả, instructions rõ**, không đưa credentials production hoặc dữ liệu user thật vào màn reviewer.

### 10.5. Beta review approved không phải full App Review approved

Một bản có status **Testing** ở external vẫn phải trải qua **App Store submission/review** khi quyết định phát hành. Không dùng email “TestFlight approved” để nói với khách hàng app đã chính thức lên Store.

## 11. Chọn mời bằng email hay public link

| Cách mời | Ưu điểm | Nhược điểm/rủi ro | Dùng khi |
|---|---|---|---|
| **Email invitation** | Chọn người cụ thể, theo dõi tên/email theo quy tắc Apple | Phải xử lý địa chỉ email và unsubscribed testers đúng policy | Nhóm có đăng ký/chủ động tham gia, doanh nghiệp đối tác. |
| **Public link — Open to Anyone** | Mời nhanh, giảm công thu thập email | Link có thể bị chia sẻ vượt cohort dự kiến | Beta rộng, không có dữ liệu cực nhạy cảm và có limit. |
| **Public link — Filter by Criteria** | Lọc **device/OS** theo điều kiện Apple hỗ trợ | Không phải bảo đảm app chạy tốt trên mọi thiết bị được chấp nhận | Test feature chỉ trên iOS/device phù hợp. |

### 11.1. Public link có giới hạn số tester

Apple cho phép đặt **Tester Limit từ 1 đến 10.000** cho public link group theo hướng dẫn hiện hành. Hạn group không có nghĩa toàn app có thể vượt **10.000 external testers**; phải xét giới hạn tổng và current state.

### 11.2. Apple có thể đánh dấu anonymous

Tester qua public link thường được hiển thị **Anonymous** trong App Store Connect thay vì tên/email. Nếu tester **tự nhập email khi gửi một feedback**, email có thể xuất hiện **cho feedback ấy**, không khiến tất cả hoạt động của người đó lộ địa chỉ. Không cố dùng tracking URL vượt điều tester đã đồng ý để tái định danh.

### 11.3. Criteria không thay tiêu chuẩn bảo mật

Lọc iOS version/device không bảo vệ **staging backend credential, deep links, test APIs hay dữ liệu account**. Một public link vẫn có thể bị share rộng; dùng **test account hạn quyền, rate limits, staging isolation và feature flags**.

### 11.4. Có thể vô hiệu hóa public link

Khi đạt số tester mục tiêu hoặc link bị phát tán không mong muốn, người quản trị có thể **disable/change criteria/change tester limit** trong App Store Connect. Tuy vậy, đóng link không nhất thiết xóa build đã cài hay thu hồi dữ liệu đã gửi. Phân biệt **chặn enrollment mới** với **kết thúc testing hiện hữu**.

### 11.5. Tên nhóm nên nêu mục tiêu thay vì dữ liệu cá nhân

Tên có ích như **EXT-VOICEOVER-IOS26**, **EXT-OFFLINE-RURAL-NETWORK**, **EXT-NEW-USER-ONBOARDING**, **EXT-RETURNING-USERS**. Không đặt tên group chứa bệnh lý, số điện thoại, thông tin mật của khách hàng hoặc một người cụ thể nếu không cần thiết.

## 12. Cách viết “What to Test” hữu ích

Apple cho điền **What to Test** khi gán build cho group, có thể có bản dịch theo ngôn ngữ. Đó là hướng dẫn xuất hiện với người thử; nhóm nên trình bày **mục tiêu, thao tác, kỳ vọng, phiên bản và cách gửi feedback**, không chỉ “Please test everything”.

### 12.1. Mẫu nội dung ngắn cho FieldNotes 2.4.0 (2407)

~~~text
FieldNotes 2.4.0 (2407) — Beta nội bộ và nhóm đăng ký thử.

Chúng tôi muốn kiểm 4 hành vi:
1) Tạo một ghi chú khi không có mạng, đóng/mở app: nội dung vẫn còn.
2) Bật mạng trở lại, chọn Đồng bộ: ghi chú chỉ xuất hiện 1 lần.
3) Đăng xuất USER-A, đăng nhập USER-B: không thấy ghi chú của USER-A.
4) Chia sẻ một đoạn văn bản vào FieldNotes qua Share Sheet,
   sau đó mở app và xác nhận nội dung vào đúng tài khoản.

Không sử dụng thông tin cá nhân nhạy cảm. Đây là bản thử;
dữ liệu thử trong môi trường staging có thể được đặt lại.

Khi gặp lỗi: chụp ảnh màn hình qua TestFlight hoặc gửi nhận xét,
nêu build, iOS/device, bước vừa làm, kết quả thực tế và mong đợi.
Hạn thử của chiến dịch: 21/12/2026 (theo kế hoạch nhóm).
~~~

**Đây là script mẫu** chứ không phải bản được gửi thật. Không ghi email/URL liên hệ giả như một địa chỉ hoạt động. Với dự án thực, điền **Feedback Email trong App Store Connect** bằng địa chỉ được quản lý/được phép, cùng privacy wording.

### 12.2. Một testcase tốt phải có oracle

“Đồng bộ có hoạt động không?” không đủ. “Khi offline tạo note N01, sau reconnect backend nhận **một operationId** và danh sách hiển thị **một note**, không duplicate” có **điều kiện đầu vào, thao tác, kỳ vọng rõ**. Tester không cần đọc code nhưng cần biết phát hiện **sai** như thế nào.

### 12.3. Không đưa test steps quá nhiều vào một đợt

Một nhóm chỉ có 5 phút thường hoàn thành **3–5 luồng ngắn**. Nếu cần test accessibility sâu, tạo group/hướng dẫn riêng. Việc “mọi người tự khám phá” có thể bổ sung exploratory feedback nhưng không thay **mandatory scenarios**.

### 12.4. Gắn thay đổi giữa hai builds vào What to Test

Build 2408 fix duplicate offline note thì What to Test nên nêu **các bước kiểm lại bug 2407**, thay vì copy nguyên bản của 2407. Các thay đổi chưa có, đừng tự nói “fixed” khi chưa có QA evidence.

## 13. Feedback Email và beta Test Information

Trong **TestFlight → Test Information**, Apple yêu cầu **Beta App Description** và **Feedback Email** cho external testing, cùng những thông tin hỗ trợ beta review theo App Store Connect. Tài liệu [Provide test information](https://developer.apple.com/help/app-store-connect/test-a-beta-version/provide-test-information) nói thông tin beta có thể **khác metadata public release**.

### 13.1. Nội dung nên có

- **Beta App Description**: FieldNotes là ứng dụng ghi chú offline-first, có cloud sync tùy chọn, đang kiểm hành vi reconnect/account switching.
- **Feedback Email**: hộp thư team được quản lý, có thời gian và owner phản hồi.
- **Contact Information**: người có quyền trả lời beta review cho Apple.
- **Test credentials/instructions** khi reviewer cần vào các tính năng khóa đăng nhập.
- **What to Test per build/group** với trường hợp test có thể tự tái hiện.
- **Privacy disclosure** rằng tester không nên đưa dữ liệu thật vào test backend và phản hồi có thể chứa screenshots/crash reports.

### 13.2. “Feedback Email” không phải kênh support công khai mặc định

Một email dành cho beta có thể xử lý khối lượng nhỏ và dữ liệu nhạy cảm hơn support thường; cần **ticket triage, retention và access controls**. Đừng điền email một cá nhân nghỉ việc hoặc địa chỉ không có người theo dõi.

### 13.3. Không yêu cầu tester gửi crash raw logs qua chat

TestFlight có cơ chế nhận crash feedback và Xcode/App Store Connect inspection. Nếu cần log bổ sung, cung cấp **support channel an toàn, redaction instructions và consent**, tránh yêu cầu copy token, Apple ID email, note contents hay toàn bộ sysdiagnose qua nhóm chat công khai.

## 14. Trải nghiệm từ góc nhìn tester

Một external tester điển hình:

1. Nhận **email invite hoặc public link**, xem thông tin thử nghiệm/thiết bị cần thiết.
2. Cài hoặc mở **ứng dụng TestFlight** bằng Apple Account tương thích theo yêu cầu.
3. Chấp nhận lời mời, xem beta app details/What to Test và **Install** đúng build.
4. Mở beta, hoàn thành các flow với **dữ liệu thử** và lưu nhận xét về trải nghiệm.
5. Nếu gặp lỗi, gửi **screenshot feedback**, crash feedback hoặc email theo TestFlight.
6. Khi có build mới eligible, nhận thông báo/cập nhật tùy trạng thái nhóm và setting.

### 14.1. Accepted không phải Installed

Người thử đã **Accept invite** có thể chưa bấm **Install**; đã **Installed** chưa chắc mở app. App Store Connect có các trạng thái **Invited, Accepted, Installed** và metrics Sessions/Crashes/Feedback; không tự đo active testers từ số emails được mời.

### 14.2. Beta có thể thay ứng dụng đang cài

Nếu TestFlight beta có cùng Bundle ID với bản App Store đang cài, việc cài/chuyển bản có thể tác động **app container/update state**. Không khuyên tester uninstall production app hoặc xóa dữ liệu để “làm sạch beta”. Khi thử migration/account/Keychain, dùng **thiết bị test riêng, backup hợp lệ, restore plan**, không thử destructive reset trên thiết bị chứa note cá nhân.

### 14.3. Thử trên đúng OS/device

Nếu app deployment target không hỗ trợ iOS của tester, người đó không thể cài. Public link criteria theo device/OS chỉ lọc enrollment, không thêm APIs còn thiếu lên OS cũ. Ghi **iOS version và hardware** trong bug report.

### 14.4. Không hứa phiên bản beta dùng vĩnh viễn

TestFlight build **hết hạn sau tối đa 90 ngày** hoặc team có thể expire sớm. Tester không nên dùng beta như storage lâu dài cho thông tin không thể khôi phục. Một đợt beta chuyên nghiệp cần thông báo **khoảng thử, dữ liệu staging và cách thoát chương trình**.

## 15. Nhận screenshot feedback và nhận xét

Theo [Apple — View tester feedback](https://developer.apple.com/help/app-store-connect/test-a-beta-version/view-tester-feedback/), tester trên TestFlight hiện đại có thể **gửi screenshot và mô tả**; đội phát triển xem tại **App Store Connect → TestFlight → Feedback → Screenshots**, lọc theo **platform, app version, build group, build, OS, device**.

### 15.1. Giao diện thu thập

Khi tester chụp screenshot từ trong beta app, TestFlight có thể cung cấp cách **gửi kèm nhận xét/markup**, tùy phiên bản nền tảng/TestFlight. Tester cũng có thể gửi feedback từ ứng dụng TestFlight. Đội phát triển không nên tự đặt một cử chỉ riêng rồi nói đó là tính năng bắt buộc Apple hỗ trợ trên mọi iOS cũ.

### 15.2. Những trường tối thiểu của feedback ticket

| Field | Giá trị tốt |
|---|---|
| **Feedback ID** | FB-001 (hệ thống nội bộ). |
| **Build** | IOS-2.4.0-2407. |
| **Device/OS** | iPhone/iOS version có trong report, nếu Apple cung cấp. |
| **Flow** | Offline note save/reconnect, Share Extension, onboarding. |
| **Expected vs actual** | Một note sau sync vs hai note duplicate. |
| **Repro steps** | 4 bước tái hiện, test account synthetic. |
| **Artifact** | Screenshot/crash report URI được phân quyền. |
| **Privacy flag** | Redacted, needs-redaction, suspected-sensitive-data. |
| **Owner/status** | Android không liên quan; iOS Data/QA owner; Needs Repro/Confirmed/Fixed. |

### 15.3. Không biến screenshots thành kho dữ liệu công khai

Screenshot có thể chứa **email, tên khách hàng, vị trí, ghi chú, số đơn hàng hoặc tokens**. Khi chuyển từ App Store Connect/Xcode sang issue tracker, dùng **redaction và access controls**, xin phép tester theo chính sách áp dụng; không mở rộng quyền xem chỉ vì screenshot “do beta tester tự gửi”.

### 15.4. Feedback từ public link có thể anonymous

Apple cho biết người vào bằng **public link** hiển thị **anonymous**; email chỉ hiện nếu tester tự nhập khi gửi feedback, theo phạm vi đã nêu. Vì vậy không thiết kế workflow mà **bắt buộc reply trực tiếp bằng email** cho mọi public-link report. Dùng follow-up request trong app hoặc in-app anonymized ticket nếu cần và có consent.

### 15.5. Chỉ số Feedback không tương đương số bug độc lập

Ba screenshots của cùng một lỗi **tap Save button quá nhỏ** từ một người hoặc nhiều người vẫn có thể là **một issue với nhiều evidences**. Khi tính severity/trend, phân biệt **number of submissions, unique report clusters và affected users**.

## 16. Crash feedback và symbolication

TestFlight cung cấp crash reports qua **Feedback → Crashes** trong App Store Connect và có thể mở report trong **Xcode**; các crash từ testers được Apple tổng hợp cho nhà phát triển theo cơ chế TestFlight. [Apple — View build status and metrics](https://developer.apple.com/help/app-store-connect/test-a-beta-version/view-build-status-and-metrics) liệt kê các số liệu Invites/Installs/Sessions/Crashes/Feedback.

### 16.1. Crash report không phải mọi loại sự cố

App **đứng hình (hang), ANR-like freeze, bị kill do memory, network timeout** có thể không tạo một crash feedback hữu ích theo cùng cách. Apple lưu ý report khi app trở nên không phản hồi có thể không có file crash trong zip feedback. Cần bổ sung **hang/performance instrumentation và user reproduction**.

### 16.2. Phải ghép đúng dSYM của build

Một address như **0x1040...** trong crash log chưa đủ hiểu function nào; cần **dSYM có UUID khớp binary đã phân phối**, bao gồm target/extension nếu cần. Lưu Xcode archive/symbols theo **build number, architecture và UUID**; đừng dùng dSYM 2408 cho crash 2407.

### 16.3. Apple có hạn xem/tải crash feedback

Tài liệu Apple nói **crash reports có thể tải trong 120 ngày**. Đây là **retention của loại feedback report trong App Store Connect**, khác hạn **90 ngày dùng build TestFlight**. Nhóm cần archive/redact evidence đúng policy thay vì chờ hết hạn rồi không còn stack trace. Không giữ raw PII vô hạn chỉ vì đã tải về.

### 16.4. Correlate với user hành trình thật

Nếu một crash xuất hiện khi USER-A logout và USER-B login, hãy tái hiện với **synthetic accounts**, session generation và owner checks. Tránh đưa **raw tokens/note bodies** vào crash breadcrumbs; dùng **redacted event names, timestamps và non-identifying trace IDs**.

### 16.5. Crash rate có nhiều cách tính

**Crashes / sessions** là tỷ số số sự cố trên sessions (có thể lớn hơn 100% nếu nhiều crash/session), không phải **% users crashed**. **Crashes / installed testers** cũng không phải tỷ lệ crash-free sessions. Chọn denominator/measurement window, tránh gọi hai metric khác nhau cùng “crash rate”.

## 17. Chu trình xử lý feedback không làm mất mối liên hệ với build

Feedback chỉ hữu ích nếu được **nhận → xác thực bối cảnh → phân loại → tái hiện → quyết định → sửa → kiểm lại → phản hồi tester**. Một báo cáo “app chậm” thường cần OS/device/network/battery context; một báo cáo “tôi không thể lưu note” có thể là lỗi dữ liệu nghiêm trọng và phải ưu tiên ngay.

~~~mermaid
flowchart TD
    IN["TestFlight screenshot, crash, email, support ticket"] --> REDACT["Protect PII and archive original report in restricted store"]
    REDACT --> LINK["Attach build, OS, device, flow, environment"]
    LINK --> DUP{"Same root-cause cluster?"}
    DUP -- "Yes" --> AGG["Link as evidence to existing issue"]
    DUP -- "No" --> ISSUE["Create issue with reproduction and expected/actual"]
    AGG --> SEV["Risk severity and affected cohort"]
    ISSUE --> SEV
    SEV --> TRIAGE{"Reproducible?"}
    TRIAGE -- "No" --> NEED["Need Info: ask safely, add targeted instrumentation"]
    TRIAGE -- "Yes" --> FIX["Assign owner and fix hypothesis"]
    FIX --> VERIFY["Regression test on new build, same scenarios"]
    VERIFY --> DONE{"Pass + no regressions?"}
    DONE -- "No" --> FIX
    DONE -- "Yes" --> COMM["Update tracker, tester follow-up, release gate"]
~~~

### 17.1. Một feedback có nhiều trường thông tin

Ví dụ **FB-002**: “Nhấn Đồng bộ ba lần trên mạng chập chờn, thấy ghi chú N02 xuất hiện hai lần”. Chưa biết đó là **UI render duplicate, local DB duplicate, server duplicate hay sync ACK retry**. Cần thêm **operation ID, record IDs, build, user role synthetic, connection sequence và database snapshots** trong lab. Không khuyên tester xóa app để chữa khi còn note offline.

### 17.2. Một bug có thể có hàng chục evidences

Nhóm **FB-002, FB-007, FB-011** cùng stacktrace là một crash cluster. Giữ **distinct submission IDs**, link về **ISSUE-42** để đếm affected testers. Không xóa screenshots/notes chưa cần; có privacy policy phù hợp về retention và redaction.

### 17.3. Trạng thái triage nên tách biệt

| Trạng thái | Ý nghĩa |
|---|---|
| **NEW** | Report vừa nhận, chưa kiểm an toàn/metadata. |
| **NEEDS_INFO** | Thiếu build/steps hoặc bị anonymized; cần follow-up. |
| **TRIAGED** | Đã có category/owner/impact. |
| **REPRODUCED** | QA tái hiện trên test fixture đúng build. |
| **FIX_IN_PROGRESS** | Đang sửa code/config/backend. |
| **FIX_READY_FOR_VERIFY** | Có build candidate mới, chưa PASS test. |
| **VERIFIED** | Trên build mới, test actual đúng; không suy production already released. |
| **DEFERRED_WITH_RISK** | Postpone có owner, reasons và expiry; không tương đương Fixed. |
| **CLOSED_DUPLICATE** | Có parent issue, vẫn giữ evidence. |

### 17.4. Không dùng thẻ Done chỉ vì PR được merge

PR sửa code được merge vào branch chưa chứng minh **build tester đã nhận fix**. Cần một TestFlight build mới với **source commit và testing evidence**. Nếu Feedback report từ build 2407, gắn “Fixed in 2408, verified on device X” chỉ khi build 2408 đã chạy actual test.

## 18. Phân loại và mức độ ưu tiên

| Loại | Ví dụ FieldNotes | Cách xử lý |
|---|---|---|
| **Data loss/security** | Offline note mất sau upgrade; USER-A note hiện trong USER-B | **Critical**, pause expansion ngay, preserve evidence. |
| **Crash/hang** | Crash lúc share extension import; UI không phản hồi 10s | High hoặc Critical theo số affected/data risk. |
| **Blocking core task** | Không login/Save note trên OS được hỗ trợ | High, có thể chặn mở external. |
| **Performance/battery** | Mỗi lần sync CPU cao, nền dùng pin bất thường | Đo device/network/thermal; không đo theo cảm nhận duy nhất. |
| **Accessibility** | VoiceOver không gọi được nút Save | High nếu ngăn tính năng lõi, không coi cosmetic. |
| **Usability** | Nhãn “Đã đồng bộ” khó hiểu | UX issue; xem tần suất ảnh hưởng. |
| **Feature request** | Thêm tag màu cho note | Product backlog; không mặc định fix trong beta. |
| **Environment/config** | Tester trỏ nhầm staging domain, thiếu account | Ops/config issue; phân loại rõ tránh sửa code sai. |

### 18.1. Severity khác priority

**Severity** đo mức độ tác động nếu lỗi xảy ra. **Priority** xét severity, số người bị ảnh hưởng, deadline beta, khả năng workaround và risk. Ví dụ crash hiếm nhưng làm lộ dữ liệu là **Critical** dù ít người báo; một đề xuất màu sắc được 30 người thích có thể là low priority cho release.

### 18.2. Không dùng lượt feedback như mẫu khảo sát đại diện

Testers có thể là người dùng tích cực/thành thạo hơn dân số khách hàng. Một người gửi 12 feedback không phải 12 unique people. Các tỷ lệ cần dựa vào **invites, installs, sessions, active tester definitions** rõ và trích từ App Store Connect theo thời kỳ, không suy “30% người dùng sẽ bỏ app” từ hai screenshots.

### 18.3. Bug không tái hiện không tự là bug sai

Một vấn đề thiết bị/OS ít gặp có thể chưa tái hiện trong lab; dùng **NEEDS_INFO**, giới hạn telemetry đã đồng ý và **risk-based gate**. Không xóa khỏi triage chỉ vì đội kỹ thuật chưa gặp.

### 18.4. Accessibility feedback cần test bằng công nghệ hỗ trợ

Nếu tester dùng VoiceOver, Switch Control, Dynamic Type hoặc Reduced Motion, QA cần test **thực tế tương ứng**, không chỉ screenshot. Bug “Save button không đọc bằng VoiceOver” có thể chặn người dùng hoàn thành task dù màn hình nhìn bình thường.

## 19. Thu số liệu TestFlight mà không nhầm mẫu số

App Store Connect có **Invites, Installs, Sessions, Crashes, Feedback** trên build; testers có trạng thái **Invited/Accepted/Installed**, dữ liệu có thể lọc theo OS/device/version/group. Mỗi số đo cần **cửa sổ thời gian và phạm vi build**.

### 19.1. Một bộ thước đo phù hợp

| Metric | Định nghĩa dùng trong bài | Lưu ý |
|---|---|---|
| **Invitation acceptance** | Accepted / Invited (email cohort đủ dữ liệu) | Public-link visitors không có mẫu số invite email tương đương. |
| **Install conversion** | Installed / Accepted (cùng cohort, window) | Không phải Installed / Sessions. |
| **Activation** | Testers hoàn thành một sự kiện kích hoạt đã định / Installed eligible | Requires app analytics/voluntary test tracking, không suy từ Sessions. |
| **Completion** | Testers hoàn thành kịch bản bắt buộc / testers assigned kịch bản | Group assignments phải kiểm. |
| **Crash frequency** | Crashes / Sessions trong cùng window/build | Không đồng nghĩa crash-free users. |
| **Feedback participation** | Distinct testers submitted ≥1 report / eligible installed testers | Anonymous public link có thể giới hạn distinct identity. |
| **Defect density (beta)** | Unique reproduced issues / selected scenario coverage | Không tự so sánh giữa nhóm không tương đồng. |

### 19.2. Mẫu số phải nhất quán build/window/platform

Nếu **build 2407** có 100 sessions từ 15–21/12, không tính 8 crashes từ **build 2408** vào rate của 2407. Nếu tester chuyển build trong tuần, report phải ghi phân bổ; không gộp mọi crashes rồi chia sessions của riêng RC mới.

### 19.3. Public-link metrics là funnel riêng

Public link có **views, accepted/incompatible criteria/link full** theo Apple. Không gọi **total link views** là invited users, vì một người có thể xem link nhiều lần; không cộng views vào email invite count rồi tính acceptance.

### 19.4. Sessions không phải unique testers

Một người có thể mở app 20 lần (20 sessions) trong khi một người khác mở một lần. Muốn đánh giá coverage, cần **unique testers per cohort** và hoàn thành scenarios; sessions có ích cho activity/crash exposure nhưng không chứng minh user diversity.

### 19.5. Không thu thêm PII chỉ để làm dashboard đẹp

Tester public-link được Apple anonymize theo rules; đừng tự gắn device fingerprint/cross-app tracking để “khôi phục email”. Nếu có in-app analytics riêng, cần **privacy policy/consent và data minimization**, không tự cho TestFlight license thu dữ liệu tùy ý.

## 20. Phản hồi về hành vi offline-first và tài khoản

Với FieldNotes, hai rủi ro lớn nhất trước phát hành là **mất ghi chú chưa đồng bộ** và **lộ nội dung giữa hai tài khoản**. Những tình huống này cần script rõ và oracle bằng local/database/server evidence synthetic.

### 20.1. Test dừng đồng bộ giữa hai records

Tester tạo note **N01** khi offline, đóng app rồi mở lại, bật mạng và đồng bộ. Kỳ vọng **một note N01** được giữ, backend nhận cùng một stable operation ID khi retry. Nếu ACK bị mất, retry có thể gửi request thêm một lần nhưng **không tự tạo note duplicate khi backend idempotent**.

### 20.2. Test account switch khi có callback trễ

USER-A khởi tạo sync, logout, USER-B login. Response dành cho A về sau không được cập nhật **UI/cache/database scoped USER-B**. Gắn report với **session generation, owner ID synthetic và operation IDs**; không yêu cầu tester xuất access token để tái hiện.

### 20.3. Test app rời foreground

Tester đang soạn note, nhận cuộc gọi/notification, app vào background rồi resume. Local draft phải được giữ theo app policy. Beta channel không làm iOS lifecycle khác đi; những bug này cần **real iPhone/device interruption test**.

### 20.4. Test Share Extension

Chia sẻ text/ảnh từ app khác vào **FieldNotesShare**, import vào app chính qua App Group. Kiểm **permissions/entitlements, sandbox container, owner isolation**. Tester phản hồi “nút Chia sẻ biến mất” có thể do **activation rules, app installed state hoặc extension crash**, không chỉ main app.

### 20.5. Không để beta writes phá production

TestFlight không tự cung cấp staging database; app beta **cần được cấu hình** đúng backend. Nếu app beta có cùng Bundle ID với production version, dữ liệu local thật có thể vẫn tồn tại khi cập nhật. Trước testing destructive migration nên dùng **test device/backup/controlled database**, không yêu cầu xóa app theo phản xạ.

## 21. Test push, notification deep link và permission denied

TestFlight build được phân phối bằng Store-like workflow, nhiều service configurations như APNs production behavior có thể khác bản Development. Cần kiểm **signed aps-environment, push token/backend environment, test user preference và iOS notification authorization**; không suy TestFlight “luôn dùng APNs sandbox” chỉ vì StoreKit sandbox.

### 21.1. Tối thiểu sáu nhánh

1. User **grants notifications**, nhận một reminder hợp lệ.
2. User **denies**, app vẫn hoạt động, không báo đã hiển thị khi chưa.
3. User **revokes in Settings**, app cập nhật UX/state.
4. App **foreground**, hiển thị banner/in-app content theo thiết kế.
5. App **background/terminated**, user tap notification, route tới đúng note/owner.
6. Account switch giữa gửi và tap notification, chặn mở note của tài khoản cũ.

### 21.2. Chỉ có token không chứng minh thông báo đến

Device token được cấp nhưng backend có thể gửi sai **topic/environment**, notification bị hệ thống trì hoãn, Focus/permissions ảnh hưởng hiển thị. Theo dõi **server send result, app delegate events, user interaction**, không kết luận signing lỗi khi nguyên nhân là notification authorization.

### 21.3. Không đưa nội dung nhạy cảm vào notification trong beta

Thông báo có thể hiện trên lock screen của tester. Dùng **synthetic note titles**, cho user privacy controls và tránh log raw push payload. Khi nhận feedback ảnh lock screen, cần redaction.

## 22. Test StoreKit trong TestFlight không bị tính tiền thật

Apple giải thích **ứng dụng tải qua TestFlight sử dụng sandbox environment cho Apple In-App Purchases/Subscriptions**, transaction test không bị thu phí. Trong TestFlight, subscription renewals được Apple **tăng tốc** (theo hướng dẫn hiện tại: một ngày/lần, tối đa sáu lần trong một tuần) và behavior có khác production; việc setup Sandbox Apple Account có những bước riêng. Xem [Testing subscriptions and In-App Purchases in TestFlight](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testing-subscriptions-and-in-app-purchases-in-testflight/).

### 22.1. Sandbox StoreKit khác backend của chính app

FieldNotes TestFlight có thể dùng StoreKit sandbox nhưng API Cloud Sync vẫn có thể trỏ vào **production account server** nếu config sai. Không dùng nhãn **sandbox** để suy mọi user data là giả hoặc mọi thanh toán backend đều được tách.

### 22.2. Đừng hứa “mua trong TestFlight là gói trả phí vĩnh viễn”

Subscription/purchase trong TestFlight là giao dịch **test**. Khi app release chính thức, người dùng có thể phải mua lại production theo chính sách product; không dùng sandbox entitlements để trao **quyền tài khoản production dài hạn** ngoài contract.

### 22.3. Account StoreKit test và Apple Account cài app

Apple có hướng dẫn **Sandbox Apple Account settings** dùng cho những kịch bản billing retry, subscription renewal, refunds. Thao tác sign out **Media & Purchases** có thể tác động purchases khác trên thiết bị; dùng **dedicated testing device/account** và xem tài liệu theo iOS version, không chỉ thử trên điện thoại cá nhân đang dùng thanh toán thật.

### 22.4. Ranh giới bài học

Đây là bài **beta distribution và feedback**, không phải xây hệ thống StoreKit end-to-end. Đối với release gate, điều quan trọng là **gắn test IAP với sandbox environment và verify entitlements/back-end handling**, không coi crash ở StoreKit là kết quả App Store payments production.

## 23. Build hết hạn và khi nào nên Expire Build

Apple cho phép **Expire Build** trong App Store Connect. Build TestFlight có vòng đời tối đa **90 ngày**; expire sớm để kết thúc phân phối khi beta kết thúc hoặc phát hiện risk. Theo [Stop testing a build](https://developer.apple.com/help/app-store-connect/test-a-beta-version/stop-testing-a-build/), expire build khiến internal/external testers **không còn cài build đó**.

### 23.1. Xóa group không giống expire build

Apple lưu ý **gỡ một build khỏi tester group** có thể để testers đang dùng build tiếp tục truy cập cho tới khi đổi build/ngừng test. Nếu cần dừng **toàn bộ đợt thử nghiệm**, dùng **Stop testing/Expire Build** theo chính sách; không coi xóa group là kill switch an toàn cho mọi thiết bị đã cài.

### 23.2. Expire build không bảo đảm xóa data server

Ngay cả sau khi hết hạn TestFlight, **uploaded notes, crash reports, screenshots và SDK data** có thể vẫn tồn tại theo retention ở hệ thống riêng. Tách việc **dừng enrollment/install**, **vô hiệu hóa backend credentials**, **xóa test data** và **đóng tickets** thành các runbook actions.

### 23.3. Đừng chờ 90 ngày mới xử lý severe bug

Nếu beta build lộ note giữa tài khoản, cần **pause group/public link, expire build theo mức độ, rollback/disable backend feature khi an toàn, notify testers và triển khai fixed build**. Một build còn 40 ngày không có nghĩa nên cho nó tiếp tục chạy.

### 23.4. Expired không tự chuyển tester sang bản App Store

Khi App Store bản chính thức được phát hành, **có thể testers vẫn chạy bản beta** cho đến khi install/switch hoặc build hết hạn theo trạng thái. Hãy gửi hướng dẫn chuyển phiên bản rõ ràng và bảo toàn dữ liệu; không giả user có thể tự động cập nhật liền mạch trong mọi trường hợp.

## 24. Thay đổi build khi đã có testers

**Build 2407** có thể đang chạy ở INT-QA, còn **2408** mới được upload. Nhóm cần quản lý **assignment, notify, compatibility** thay vì chỉ nhìn app version 2.4.0.

### 24.1. Checklist trước khi thêm 2408 vào group

1. Confirm **2408 processed/eligible**, signer/entitlements và test environment đúng.
2. Ghi change log: fix 2407 issues nào, migration có thay schema không?
3. Thực hiện **upgrade test 2407→2408** để giữ local note/outbox và keychain sessions.
4. Cập nhật **What to Test** cho regression case, localized instructions.
5. Quyết định **automatic notification/manual Notify Testers** theo group/approval state.
6. Theo dõi tester installs/build adoption; không gắn crash 2407 cho 2408.
7. Khi cần, expire 2407 sau khi có kế hoạch xử lý dữ liệu/beta incidents.

### 24.2. Không suy mọi tester tự cập nhật

Tester có thể tắt auto-updates hoặc không mở TestFlight. Dữ liệu metrics theo build mới thường có **selection bias**: người cài 2408 sớm tích cực hơn. Khi đo regression, cần **testers/OS/device comparability** và actual sessions.

### 24.3. Không dùng version bump thay cho data migration

Nếu database schema v4→v5, cập nhật app có thể cần **atomic local migration**. Build 2408 trên thiết bị fresh install PASS không chứng minh upgrade từ 2407 PASS; cần seed old store, crash/low-storage cases và owner/outbox verification.

## 25. Fixture FieldNotes: chương trình beta có ba cohort độc lập

Các số liệu dưới đây **hoàn toàn giả định, dùng để tính toán**, không phải thống kê TestFlight thực. Ngày **15–21/12/2026** là cửa sổ đo minh họa của build **2.4.0 (2407)**. Nhóm testers **không trùng nhau trong fixture**; không chuyển giả định đó sang sản phẩm thật khi App Store Connect có testers tham gia nhiều groups.

### 25.1. Hệ thống thử nghiệm

| Thành phần | Giá trị minh họa |
|---|---|
| Bundle ID | **com.example.fieldnotes** |
| Version/build | **2.4.0 (2407)** |
| Backend | **STAGING-A**, test accounts **USER-A** và **USER-B** |
| Internal group | **INT-QA**, 12 tester emails thuộc ASC team |
| External email group | **EXT-ACCESSIBILITY**, 60 tester emails, beta review đã approved **chỉ trong giả định** |
| External public-link group | **EXT-EXPLORE**, 200 link page views, có enrollment criteria |
| Mandatory flows | Launch/login, save offline, reconnect/dedupe, account switch, Share Extension |
| QA period | **15–21/12/2026**, xét đúng một build 2407 |
| Dữ liệu | Synthetic note N01/N02, không có user PII thật |

### 25.2. Email-invited groups: số người ở từng giai đoạn

| Cohort | Invited | Accepted | Installed | Completed assigned scenarios | Sessions | Crashes |
|---|---:|---:|---:|---:|---:|---:|
| **INT-QA** | **12** | **10** | **9** | **8** | **90** | **2** |
| **EXT-ACCESSIBILITY** | **60** | **42** | **36** | **28** | **240** | **7** |
| **Tổng hai cohort** | **72** | **52** | **45** | **36** | **330** | **9** |

**Completed** ở đây là **một tester hoàn thành tất cả scenarios được gán**, không phải số scenarios đã chạy. Các con số phản ánh giai đoạn đã xảy ra trong fixture, không phải tổng TestFlight metrics ngoài đời. Giả định source count **sessions/crashes** được lọc đúng build/window và testers hai group không trùng.

### 25.3. Public-link group: số đo khác loại

| Quan sát riêng của EXT-EXPLORE | Số giả định |
|---|---:|
| Public-link page views | **200** |
| Accepted enrollment | **70** |
| Installed build | **50** |
| Completed exploratory checklist | **38** |
| Sessions | **300** |
| Crashes | **4** |

**200 views không được gọi 200 invited unique people**: một người có thể mở link nhiều lần. Vì vậy **70/200** chỉ là tỷ lệ **accepted enrollments / page views** mô tả lượt tương tác, **không là tỷ lệ chấp nhận lời mời email hay xác suất một người chấp nhận**. Nếu có repeated views, nó không đại diện unique-user conversion.

### 25.4. Quy ước thời gian

Mọi tỷ lệ ở mục 26 dùng **cửa sổ 15–21/12/2026**, một build 2407 và đúng cohort. Nếu một tester nâng lên build 2408 trong tuần, phải chia sessions/crashes sang build 2408, không đưa vào mẫu số của 2407.

### 25.5. Không cộng các cohort bừa nếu dữ liệu thật có overlap

Trong bài giả định các cohort disjoint nên cộng 12+60=72 emails. Thực tế **một Apple Account có thể thuộc nhiều nhóm**, hoặc một tester dùng nhiều thiết bị; app metrics có thể phản ánh một người ở nhiều group. Khi report unique testers, **deduplicate theo nguồn dữ liệu được phép** chứ không lấy tổng hàng group làm unique count.

## 26. Tính toán funnel beta đúng định nghĩa

### 26.1. Acceptance của nhóm email

\[
\mathrm{AcceptRate}_{INT}=\frac{10}{12}\times100\%=83{,}33\%.
\]

\[
\mathrm{AcceptRate}_{EXT}=\frac{42}{60}\times100\%=70{,}00\%.
\]

Hai cohort email (giả định disjoint): **52/72 = 72,22%**. Đây là **tỷ lệ nhận lời mời**, không chứng minh app được cài.

### 26.2. Install among accepted

**INT-QA: 9/10 = 90%**; **EXT-ACCESSIBILITY: 36/42 = 85,71%**. Tổng hai nhóm **45/52 = 86,54%**. Nếu muốn cài/đã mời, dùng **45/72=62,50%** với nhãn **install among invited**, không đổi tên thành install among accepted.

### 26.3. Completion among installed

**INT-QA: 8/9 = 88,89%**; **EXT-ACCESSIBILITY: 28/36 = 77,78%**. Tổng hai nhóm **36/45=80,00%**.

Một người hoàn thành flows không chứng minh flow PASS; có thể ghi nhận một lỗi nghiêm trọng khi thực hiện. **Completion khác success**.

### 26.4. Crash frequency per session

**INT-QA: 2/90 = 2,22 crashes/100 sessions**; **EXT-ACCESSIBILITY: 7/240 = 2,92 crashes/100 sessions**; tổng **9/330 = 2,73 crashes/100 sessions**. Đây là **event frequency** theo sessions, không phải % người dùng crash-free; cùng một người có thể gây nhiều crashes.

### 26.5. Public link funnel riêng

**Accepted-to-installed = 50/70 = 71,43%**; **completed among installed=38/50=76,00%**; **crashes/100 sessions=4/300×100=1,33**. **70/200 = 35% accepted enrollments per page view** chỉ là ratio mô tả event counts không phải conversion unique invitations.

### 26.6. Coi observed sample là nhỏ

9 crashes trên 330 sessions chưa đủ kết luận crash rate production theo quy mô lớn. Nó giúp tìm lỗi; nhưng confidence intervals, device mix, selection bias và cửa sổ quan sát cần đánh giá nếu muốn dự báo. **Mức ưu tiên của lỗi lộ dữ liệu/mất note không thể bị giảm chỉ vì crashes/100 sessions thấp**.

## 27. Fixture phản hồi: tám reports, bảy issue IDs

Đây là **bộ ticket tổng hợp**, tách biệt số lượt Crashes metrics ở mục 25: **một crash event không nhất thiết có một feedback submission**, và một feedback có thể gửi nhiều screenshots. Không tự trừ hay cộng 8 reports với 9 crashes.

| Report ID | Hành vi do tester mô tả | Nhóm | Phân loại dự kiến |
|---|---|---|---|
| **FB01** | Sau USER-A logout, USER-B thấy tiêu đề note của USER-A | INT-QA | **SEC-01**, Critical owner leak. |
| **FB02** | Đồng bộ sau reconnect tạo hai card của N02 | EXT-ACCESSIBILITY | **SYNC-02**, High duplicate/maybe data integrity. |
| **FB03** | Cùng duplicate N02 nhưng có ảnh khác | EXT-EXPLORE | **SYNC-02**, duplicate report, gắn thêm evidence. |
| **FB04** | App crash khi mở Share Extension từ Photos | INT-QA | **CRASH-03**, High. |
| **FB05** | VoiceOver không tìm thấy nút Save | EXT-ACCESSIBILITY | **A11Y-04**, High task blocker. |
| **FB06** | Tester từ chối notifications, không thấy banner | EXT-EXPLORE | **UX-05/expected denied**, cần phân biệt expected behavior và message sai. |
| **FB07** | Screenshot có note chứa địa chỉ/email thật của tester | EXT-EXPLORE | **PRIV-06**, xử lý bảo mật/redaction trước triage. |
| **FB08** | Tester nói “giao diện sync hơi khó hiểu” | INT-QA | **UX-07**, improvement/Needs Info. |

### 27.1. Vì sao có bảy issue IDs thay vì tám reports?

Trong fixture này, nhóm phân loại **FB02+FB03** thành một root cause **SYNC-02**. **FB06** là một confusion report, chưa khẳng định product defect; **FB07** là một **privacy handling event**. Tập unique issues có thể khác số reports. Bảng nêu **SEC-01, SYNC-02, CRASH-03, A11Y-04, UX-05, PRIV-06, UX-07** = **7 issue IDs**, trong đó **FB02/FB03 chung một**. Bảy issue IDs không đồng nghĩa bảy confirmed product bugs: một số còn cần xác minh hoặc chỉ là xử lý privacy.

### 27.2. Phân loại lại FB06

Nếu user chọn Denied, **không có notification** là platform behavior bình thường. Nhưng nếu UI hiển thị **“Đã hiển thị thông báo”**, đó là **misleading-state bug**. Cần xem expected UI và screenshots; không tự kết luận Apple push service lỗi.

### 27.3. FB07 cần chặn lộ thêm trước khi debug

Không tải screenshot chứa email thật về tracker công khai rồi gắn tag PII. Trước tiên **restrict access**, giữ bản gốc chỉ theo retention/consent, tạo bản redacted, notify privacy owner khi cần, rồi mới xử lý UI/issue. Nếu tester qua public link là Anonymous, đừng tự suy email có thể dùng follow-up.

### 27.4. Feedback chưa được tái hiện không được đánh PASS

FB01 user-account leak cần **reproduction steps, owner checks và fix verification**. Chỉ có feedback report không tự chứng minh root cause; nhưng severity nghiêm trọng vẫn có thể khiến team **pause beta** trước khi có reproduction đầy đủ.

## 28. Thiết kế kịch bản beta: phân phối theo rủi ro thay vì ngẫu nhiên

Nhóm FieldNotes có 4 nhóm chức năng:

| Workstream | Mục tiêu beta | Người dùng/thiết bị cần có |
|---|---|---|
| **WS-OFFLINE** | Save draft, process death, reconnect/retry, no duplicate | Kết nối yếu, nhiều lần tắt app/thiết bị. |
| **WS-SESSION** | Login/logout/account switch + late callbacks | Tester có ít nhất hai test accounts, scenarios tách biệt. |
| **WS-EXTENSION** | Share Sheet, App Group import, Photos permission | iPhone/iPad thực, các source apps/OS được hỗ trợ. |
| **WS-A11Y** | VoiceOver/Dynamic Type/Reduced Motion, localization | Tester có kỹ năng test accessibility hoặc QA kết hợp. |

### 28.1. Điều kiện đầu vào quan trọng hơn số lượt gửi invite

Nếu chỉ mời 500 người cùng iPhone model/OS version và mạng tốt, bạn có thể bỏ sót bug **offline re-entry**. Một đội beta chất lượng xác định **device/OS/network/accessibility matrix** trước, sau đó mới phân bổ tester slots.

### 28.2. Các trường hợp phải để QA tái hiện riêng

Crash khi Share Extension vào background, account switch, low-storage database migration và lost ACK yêu cầu **controlled fault injection**. Tester bên ngoài không nên được yêu cầu **cố tình làm đầy bộ nhớ/xóa dữ liệu thật/đưa máy vào trạng thái hỏng** để tái hiện.

### 28.3. Kịch bản exploratory vẫn hữu ích

Cho external testers một khoảng 10 phút dùng app tự nhiên và hỏi họ **“Bạn thấy điểm nào không đáng tin?”** có thể phát hiện UX khó lường. Nhưng cần nêu rõ đó là **exploratory testing**, không dùng làm PASS cho mandatory data integrity scenarios chưa chạy.

### 28.4. Kết hợp định lượng và định tính

**Crash frequency, install conversion** cho biết hành vi đo được; **feedback screenshot, user narratives, accessibility observations** giải thích nguyên nhân. Không lấy một metric thấp để bỏ qua một câu chuyện bảo mật được tái hiện.

## 29. Privacy của tester, screenshot, log và app analytics

Một chương trình beta có thể thu thập **ảnh màn hình, thông tin thiết bị/OS, crash stack, email mời, feedback text và các events trong app**. Không phải mọi loại đều thuộc cùng một chủ thể: Apple cung cấp TestFlight feedback, còn hệ thống telemetry của FieldNotes/SDK riêng có privacy obligations riêng.

### 29.1. Bảng kiểm dữ liệu và đường đi

| Nguồn | Dữ liệu có thể xuất hiện | Bảo vệ tối thiểu |
|---|---|---|
| **Email invitation** | Email address, trạng thái Invited/Accepted/Installed | App Store Connect role/access, không export CSV công khai. |
| **Public link invite** | Anonymous tester, install/session metrics theo Apple | Không tự tái định danh bằng tracking ngoài sự đồng ý. |
| **Screenshot feedback** | UI, note contents, ảnh, location/email trên màn | Redact trước khi chuyển sang tracker/team rộng. |
| **Crash feedback** | Stack, device/OS/build và có thể metadata nhạy cảm | Access control, matched dSYM, retention phù hợp. |
| **In-app analytics** | Session and event IDs nếu app tự gửi | Data minimization, consent/settings, segregate beta data. |
| **Backend logs** | Owner IDs, request IDs, API paths/timestamps | Pseudonymous IDs, không ghi tokens/body, restrict access. |
| **Tester support email** | Tester email, reproduction details, attachments | Support retention, encryption, triage policies. |

### 29.2. Không cho tester vô tình làm mất ghi chú thật

Nếu cài beta lên app Store cùng Bundle ID, dữ liệu local có thể là dữ liệu thật của người dùng. Hướng dẫn **dùng test accounts/test devices** và backup hợp lệ, không bảo tester chép dữ liệu nhạy cảm sang staging. Khi beta hết hạn, điều quan trọng là **preserve/export/migrate data theo design**; không hứa mọi note tự có trên cloud.

### 29.3. Đồng ý gửi feedback khác đồng ý chạy analytics độc lập

Tester tự gửi screenshot vào TestFlight không tự đồng ý **marketing SDK profiling**, thu location background hoặc upload mọi user content. Nếu app beta tích hợp analytics/crash SDK riêng, hãy kiểm **privacy policy, requested permissions, SDK data types, retention** và thông báo phù hợp.

### 29.4. Test account deletion đúng chủ sở hữu

Tester có quyền yêu cầu xóa dữ liệu/account theo policy khi applicable. Nếu backend staging dùng ID dễ nhầm, xóa phải **owner-scoped**: không xóa USER-B khi USER-A rút consent. Phải xử lý **local cached notes, pending ops, server records, service provider logs** theo quy trình được duyệt.

### 29.5. Đừng gửi tên tester trong telemetry kỹ thuật

Để tái hiện lỗi, **test run ID, build number, anonymous session ID, time window và fault injection marker** thường đủ. Không cần ghi Apple Account, email, access token hoặc note body vào từng log event. Nếu cần liên hệ tester, dùng **App Store Connect feedback channel/voluntary contact** có quyền.

## 30. Theo dõi phản hồi bằng App Store Connect API và webhooks

Apple có **App Store Connect API** cho **beta testers, groups, feedback screenshots/crashes** và **webhook notifications** khi có feedback mới. Dùng API là tiện cho workflow nhưng không thay được quyền truy cập và privacy rules. Tham khảo [Beta feedback crash submissions](https://developer.apple.com/documentation/appstoreconnectapi/beta-feedback-crash-submissions) và [View tester feedback](https://developer.apple.com/help/app-store-connect/test-a-beta-version/view-tester-feedback/).

### 30.1. Workflow tự động hóa an toàn

~~~mermaid
flowchart LR
    API["ASC webhook / authorized API polling"] --> VERIFY["Authenticate, validate event IDs, rate limits"]
    VERIFY --> FETCH["Fetch feedback metadata by authorized API"]
    FETCH --> SCAN["Classify sensitive data; redaction/restricted store"]
    SCAN --> DEDUP["Idempotent feedback ID deduplication"]
    DEDUP --> TICKET["Create or link issue to build+OS+cluster"]
    TICKET --> OWNER["Assign owner, severity, response timeline"]
    OWNER --> DASH["Aggregate reports, verified tests, gate status"]
~~~

### 30.2. Webhook có thể giao lặp lại

Một webhook notification hoặc retry có thể được nhận hơn một lần; dùng **stable event/feedback IDs và idempotent upsert**, không tạo duplicate tickets vô hạn. **Nhận webhook** không chứng minh feedback đã được tải/triage thành công; có queue/retry/ack riêng.

### 30.3. Không tích hợp bằng cách scrape session cookies

App Store Connect API keys có role/scope và secret management; dùng **official API/authorization**, không dùng credentials của Account Holder trong một cron job, không paste API key vào code/test file. App permissions có thể hạn chế người được xem feedback, nên automation phải có **least privilege**.

### 30.4. Một notification chỉ là tín hiệu có sự kiện

API/webhook report có thể thiếu attachments hoặc feedback bị xóa sau đó. Ghi **source event ID, fetch result, retry state và permission error**; không gắn report resolved chỉ vì đã nhận thông báo.

### 30.5. Không âm thầm trả lời tester trên behalf

Nếu workflow gửi email follow-up, phải có **approved contact policy, message template, opt-out và channel**. Public-link tester có thể anonymous, không có địa chỉ email để reply. Không cố dùng hashed device ID làm dữ liệu liên hệ.

## 31. Evidence manifest cho một lần phát beta

Bằng chứng quyết định release cần kết nối **code commit → IPA/archive → ASC build → group → testers → actual test outcomes**. Những bước này có thể thuộc nhiều hệ thống nên dùng một **manifest** thống nhất, nhưng không tự ghi PASS từ expectations.

### 31.1. Ví dụ YAML tổng hợp, chưa chạy

~~~yaml
isSynthetic: true
app: FieldNotes
bundleId: com.example.fieldnotes
version: 2.4.0
build: "2407"
sourceCommit: COMMIT_A_PLACEHOLDER
xcodeVersion: TO_BE_CAPTURED
sdk: iOS26
distribution: TESTFLIGHT
archiveSha256: TO_BE_COMPUTED_FROM_FINAL_BYTES
appStoreConnectBuildId: TO_BE_CAPTURED
processingStatus: NOT_VERIFIED
externalBetaReviewStatus: NOT_SUBMITTED
testWindow:
  from: "2026-12-15"
  to: "2026-12-21"
groups:
  - INT-QA
  - EXT-ACCESSIBILITY
  - EXT-EXPLORE
feedbackPolicy:
  syntheticAccounts: true
  redactScreenshots: true
  noTokensOrNoteBodiesInLogs: true
evidence:
  archiveUri: TO_BE_UPLOADED
  crashSymbolUUIDs: TO_BE_CAPTURED
  testRunUri: TO_BE_UPLOADED
  testerFeedbackExport: ACCESS_RESTRICTED
actualTestResult: NOT_RUN
releaseDecision: NOT_EVALUATED
~~~

**Chú ý:** đoạn YAML là **mẫu lưu thông tin**, không phải App Store Connect export, không có archive thật, không có hash thật. Chỉ thay **TO_BE_CAPTURED** bằng kết quả khi chạy actual tools. Không dùng URL/UUID giả để đánh dấu hoàn thành.

### 31.2. Một screenshot phải gắn đúng build

Người báo “Save không hiện” trên 2407 không chứng minh bug vẫn tồn tại trong 2408. Khi triage, gắn report với **build/platform/OS/device, feature flag/backend**, rồi test lại trên 2408. Đừng sửa issue lịch sử của 2407 thành “PASS trên 2407” sau khi 2408 có fix.

### 31.3. Hash archive không thay App Store Connect build ID

File archive được upload rồi Apple xử lý/repackage/thinning; dùng **App Store Connect build version/number/build ID** khi lấy tester metrics. Hash còn có ích cho **reproducible build provenance** nhưng không đại diện mọi binary installed trên devices.

### 31.4. Dữ liệu test phải có retention

Một export ZIP TestFlight có screenshot chứa note có thể nằm trong local Downloads hoặc bug tracker sau incident. Định nghĩa **who may access, retention, deletion, privacy-owner approval** và không giữ mọi test attachment vĩnh viễn chỉ vì hỗ trợ debug.

## 32. Tách test design, execution và quyết định rollout

| Thành phần | Nội dung | Kết quả hợp lệ |
|---|---|---|
| **Scenario design** | Given/When/Then, expected, prerequisites, setup | DESIGNED/NOT_RUN. |
| **Test execution** | Run on exact build/device/OS/backend, logs/proof | PASS/FAIL/BLOCKED/INCONCLUSIVE. |
| **Issue triage** | Root cause, severity, owner, reproduction | OPEN/REPRODUCED/FIX_READY/VERIFIED. |
| **Release gate** | Mandatory checks, thresholds, risk approvals | GO/NO-GO/DEFERRED_WITH_RISK. |
| **Apple distribution** | TestFlight beta review/actual App Review | Apple approval states, riêng với internal gate. |

### 32.1. PASS trong test không đồng nghĩa GO

Một negative test “app bị từ chối cài trên OS không hỗ trợ” PASS khi platform chặn đúng, nhưng bản release vẫn cần test core workflows cho thiết bị được hỗ trợ. Tương tự TestFlight processed/approved chưa chứng minh dữ liệu account an toàn.

### 32.2. Không dùng một failed technical test như “infrastructure BLOCKED”

Nếu app crash trên một iPhone hợp lệ khi chạy đúng script, đó là **PRODUCT_FAIL**. Nếu tester không thể truy cập staging vì test lab outage chưa chạy vào app, đó là **INFRA_BLOCKED**. Bằng chứng cần phân biệt để không thao túng pass rate.

### 32.3. Mẫu số phải được định trước

Khi planned tests 16 mà chỉ chạy 10, đừng bỏ 6 tests khỏi kế hoạch để nói “100% pass”. Ghi **planned, executed (PASS+FAIL), blocked, not-run và per-mandatory coverage**. Số lỗi privacy/data integrity không nên được “hòa tan” trong hàng trăm tests khác.

## 33. Ma trận thiết bị, OS, mạng và accessibility

Một beta tốt không yêu cầu mọi tester dùng mọi cấu hình. Nó yêu cầu **coverage có mục tiêu và bằng chứng**.

| Cohort | Thiết bị/OS giả định | Tình huống trọng tâm | Ý nghĩa |
|---|---|---|---|
| **INT-QA-A** | iPhone với iOS 26 | Login/sync/push/Share Extension | Compatibility mới nhất. |
| **INT-QA-B** | iPhone với iOS 18 | Upgrade data/local storage/permission | Hỗ trợ hệ điều hành cũ trong phạm vi app. |
| **EXT-LOW-NET** | Thiết bị hỗ trợ, mạng chậm/đổi Wi‑Fi→cellular | Offline→online, lost ACK, timeout | Không trùng với test Wi‑Fi mạnh. |
| **EXT-A11Y** | iPhone/iPad hỗ trợ VoiceOver/Dynamic Type | Save button, navigation, error messages | Accessibility task completion. |
| **EXT-SHARE** | iOS/iPadOS và nguồn share khác nhau | Share Extension, App Group, photos | Lifecycle/sandbox integration. |
| **EXT-POWER** | Thiết bị tài nguyên hạn chế | App resume, background work, memory | Stability khi OS kill/background. |

### 33.1. OS version phải khả dụng với deployment target

Không phân công một build có minimum iOS 18 cho tester trên iOS 16 rồi coi install fail là bug. Kiểm compatibility criteria và group trước khi mời; ghi **NOT_APPLICABLE** có lý do thay vì một FAIL ngẫu nhiên.

### 33.2. Accessibility là một release criterion

VoiceOver không thể tìm nút Save không phải vấn đề chỉ “tinh chỉnh UX”. Nếu ngăn hoàn thành task chính với nhóm người dùng dự kiến, đó có thể là **mandatory blocker**. Dùng **real assistive technology**, Dynamic Type lớn và localized label tests.

### 33.3. Beta testers có thể dùng build khác nhau

Nếu nhóm INT dùng 2408 còn EXT đang 2407 vì beta review chậm, crash reports của EXT không thể dùng để kết luận 2408 vẫn có lỗi. Dashboard phải phân tích **build cohort**, không cộng chung rồi nhìn một trend duy nhất.

### 33.4. Test device không thay production population

Một vài chục testers cho tín hiệu sớm, không chứng minh performance với hàng triệu records/server scale. Beta report cần mô tả **coverage gaps** và risk để quyết định staged public rollout/monitoring sau App Review.

## 34. Ma trận 60 ca nghiệm thu TestFlight (E01–E60)

**E01–E60 chỉ là acceptance test design**, không phải các lần chạy TestFlight thật. Mỗi test cần **build 2407/2408, app version, environment, device/OS, tester cohort, expected, actual, source evidence và outcome** khi thực thi. Một ca **negative test** có thể PASS khi TestFlight/ứng dụng từ chối đúng thao tác không hợp lệ. Không gây sự cố production, giả crash/destructive upgrade trên máy chứa dữ liệu thật.

| Mã | Setup hoặc hành động | Expected outcome |
|---|---|---|
| **E01** | Release candidate archive đúng Team, Bundle ID, signing, deployment target | Archive đủ điều kiện upload khi các điều kiện khác đạt. |
| **E02** | Upload Xcode 26+iOS26 SDK ngày 15/12/2026 | Khớp requirement Apple tại ngày kiểm, không phải chứng minh App Review PASS. |
| **E03** | App iOS upload đặt deployment target dưới iOS13 sau 09/09/2026 | Không đạt minimum iOS upload requirement tương ứng. |
| **E04** | Build upload nhưng còn processing | Không tự hiển thị là tester có thể cài. |
| **E05** | Build có Missing Compliance | Yêu cầu export compliance xử lý thật, không gắn Ready To Test giả. |
| **E06** | Bundle ID trong binary khác ASC app record | Không gán nhầm build vào app identity. |
| **E07** | Archive có main app đúng nhưng Share Extension signing sai | Phát hiện trước external beta; sửa target/capabilities. |
| **E08** | Upload bằng TestFlight Internal Only | Chỉ được thêm internal groups; không gán external. |
| **E09** | Build 2407 processed nhưng chưa thêm vào group | Không tự thông báo installed/available cho mọi tester. |
| **E10** | Build 2407 được gán đúng INT-QA và có What to Test | Internal testers eligible nhận hướng dẫn phù hợp. |
| **E11** | Internal group tester không thuộc ASC users có app access | Không thêm thành internal tester bằng email tùy ý. |
| **E12** | Nhóm internal đã đạt 100 testers | Không mời người thứ 101 qua internal channel; cân nhắc external. |
| **E13** | Xcode Cloud build chưa được thêm vào internal group | Kiểm manual add requirement; không suy auto distribute. |
| **E14** | EXT group được tạo trước khi có internal group | UI/workflow phải tuân điều kiện create internal first. |
| **E15** | External tester được mời qua email và build cần beta review | Không cho cài external trước approved build. |
| **E16** | First external build gửi review | Full beta review theo hướng dẫn, chưa là public App Review. |
| **E17** | Build cùng version gửi review khi đã có build khác đang review | Không suy được review đồng thời tùy ý. |
| **E18** | Đội submit hơn sáu builds cho beta review trong 24 giờ | Quy trình bị giới hạn theo quy tắc Apple hiện hành. |
| **E19** | External build đã approved nhưng auto notify bị tắt | Phải Notify Testers thủ công để mở đúng luồng. |
| **E20** | External group đang có 10.000 testers | Không hứa invitation thứ 10.001 hợp lệ. |
| **E21** | Public link Open to Anyone bị chuyển tiếp ra mạng xã hội | Link có thể lan rộng; kiểm limit/criteria/backend security. |
| **E22** | Public link giới hạn chỉ iOS26, tester iOS cũ | Không đưa tester không phù hợp vào flow được lọc theo criteria. |
| **E23** | Public-link tester không tự khai email | Hiển thị anonymous, không tự truy email. |
| **E24** | Email invite tester ở trạng thái Invited | Không tính là Accepted hoặc Installed. |
| **E25** | Tester Accepted nhưng chưa Install | Acceptance count tăng, installation count chưa tăng. |
| **E26** | Tester Install nhưng không mở app | Không tính scenario completed chỉ từ install. |
| **E27** | Build expired sau tối đa 90 ngày | Không tiếp tục coi là build beta đang available. |
| **E28** | Group xóa build nhưng tester vẫn đang dùng | Không coi group removal là immediate global revoke. |
| **E29** | Admin Expire Build qua ASC | Không còn cho internal/external install build đó theo hướng dẫn. |
| **E30** | Tester cài beta có cùng Bundle ID với app chính thức | Có backup/upgrade/data plan, không hướng dẫn clear app data. |
| **E31** | Tester chụp screenshot trong TestFlight và gửi feedback | Report được gắn build/OS/device nếu có, privacy scan trước khi share rộng. |
| **E32** | Screenshot chứa note/email thật | Chặn public export, redact và restrict original theo policy. |
| **E33** | Public-link tester gửi feedback không có email | Triage không tự đòi email hoặc suy danh tính. |
| **E34** | Email-invited tester phản hồi | Email có thể hiện trong detailed feedback, phải bảo vệ access. |
| **E35** | Tester gửi crash report cho build 2407 | Có build ID, crash details và symbolicate với dSYM đúng UUID. |
| **E36** | Crash 2407 nhưng reviewer dùng dSYM 2408 | Không coi symbolication như evidence hợp lệ. |
| **E37** | Một feedback nói app freeze nhưng không có crash attachment | Phân loại hang/performance, không kết luận “không lỗi”. |
| **E38** | Crash feedback cần tải sau 120 ngày | Nhận diện retention/download window, không hứa luôn còn report. |
| **E39** | FB02 và FB03 cùng duplicate N02 | Gắn cùng SYNC-02, giữ hai submission evidence. |
| **E40** | Tester Denied notifications, không thấy banner | Đây có thể là expected OS behavior, kiểm UX state trước phân loại. |
| **E41** | USER-A note xuất hiện trong USER-B | Critical owner isolation, pause beta và điều tra. |
| **E42** | Offline note N01 sau process death biến mất | Data integrity FAIL, chặn mở rộng tester. |
| **E43** | Mất ACK khiến backend tạo bản ghi N02 hai lần | Cần idempotency key/backend fix, không chỉ UI dedupe. |
| **E44** | Logout USER-A khi callback sync A trễ sau USER-B login | Callback phải giữ owner/session generation, không ghi cache B. |
| **E45** | Share Extension không claim App Group phù hợp | Lỗi entitlement/integration, test main và .appex. |
| **E46** | VoiceOver không kích hoạt được Save | Accessibility task blocker, high severity. |
| **E47** | iOS notifications granted nhưng push không nhận | Kiểm token/backend/topic/production environment, không tự blame TestFlight. |
| **E48** | User revokes notifications sau test successful | App vẫn có fallback và không báo delivered sai. |
| **E49** | TestFlight StoreKit IAP chạy sandbox | Không tính tiền mua thật và không coi production subscription permanent. |
| **E50** | Tester bật backend production vì config nhầm | Security/data-scope incident, tạm dừng và xử lý dữ liệu. |
| **E51** | INT 12 invited, 10 accepted | Acceptance **83,33%**, không tính như installs. |
| **E52** | EXT email 60 invited, 42 accepted | Acceptance **70%**, không gộp public views. |
| **E53** | INT 9 installed, 8 completed | Completion among installed **88,89%**. |
| **E54** | EXT 36 installed, 28 completed | Completion among installed **77,78%**. |
| **E55** | Email cohorts 9 crashes/330 sessions | **2,73 crashes/100 sessions**, không là % users. |
| **E56** | Public link 200 views, 70 accepts | Views có thể lặp; không là 70/200 unique invitation acceptance. |
| **E57** | Tester 2407 chuyển sang 2408 | Counts/crashes phải filter đúng build/window, không lẫn data. |
| **E58** | API webhook báo feedback hai lần | Stable feedback ID dedup tránh tạo duplicate issues. |
| **E59** | Build TestFlight approved, chưa submit public App Review | Chưa gọi app officially released hoặc App Store Review PASS. |
| **E60** | RC-02 đã fix bug RC-01 | New run/build evidence; giữ lịch sử FAIL RC-01 bất biến. |

### 34.1. Không tuyên bố E01–E60 đã chạy

Bảng ghi **điều kiện và expected**; actual App Store Connect trạng thái, xcodebuild signing, device installation, review approval và tester feedback cần **truy cập Apple account/Xcode/device thật**. Trong bài không có quyền/App Store Connect app record nên toàn bộ vẫn **DESIGNED/NOT_RUN**, không có Apple beta approval được giả lập.

### 34.2. Negative expected result và test outcome khác nhau

**E08** có expected “internal-only không được external testing”; nếu Apple từ chối gán build đúng như quy định, **test negative PASS**, nhưng release external của build đó vẫn **NOT_ELIGIBLE**. Không được đổi nghĩa để một hành vi blocked trở thành “khả năng external đã được test thành công”.

### 34.3. Kiểm môi trường trước khi đánh product FAIL

Nếu App Store Connect status là **Missing Compliance**, điều đó là **release workflow blocker**. Nếu test device thiếu kết nối Apple Store trong lab nên không thể cài, có thể là **INFRA_BLOCKED**. Nếu tester cài được nhưng share extension crash, là **PRODUCT_FAIL**. Ghi **reason/owner** rõ.

### 34.4. Nền tảng ngoài iOS

TestFlight cũng hỗ trợ các nền tảng Apple khác, nhưng **bài này chỉ vận hành iOS/iPadOS**. Các giới hạn tổng quát 100/10.000/90 ngày có thể được Apple cập nhật; khi dùng cho tvOS/watchOS/macOS/visionOS phải kiểm **OS-specific test flows và feedback mechanism**, không bê nguyên iPhone screenshot instructions cho Apple TV.

## 35. Hai mươi kịch bản Gherkin để kiểm beta và phản hồi

Các scenario dưới đây là **acceptance specifications**, chưa được chạy. Những Given liên quan App Store Connect state chỉ là fixture; khi thực thi cần **gắn App Store Connect build ID, role, dates, review status, TestFlight app version và actual evidence**.

~~~gherkin
Feature: Distribute FieldNotes iOS beta using TestFlight and learn from feedback

  Scenario: Upload does not immediately allow TestFlight installation
    Given FieldNotes build 2407 has been archived and uploaded
    And Apple is still processing that build
    When the release owner checks tester availability
    Then the build is not reported as installable
    And processing or compliance issues are tracked separately

  Scenario: Internal users are not arbitrary public beta testers
    Given INT-QA is an internal TestFlight group
    And a candidate tester has no App Store Connect access to FieldNotes
    When the team attempts to enroll this person internally
    Then the person is not granted internal team access just for beta
    And the external tester workflow is considered instead

  Scenario: TestFlight Internal Only build cannot be assigned externally
    Given build 2407 was uploaded as TestFlight Internal Only
    When an external group tries to include that build
    Then the build must not be eligible for external testing
    And a properly distributed external-eligible build is required

  Scenario: External beta requires review approval when applicable
    Given an external group contains a first candidate build
    And TestFlight App Review has not yet approved it
    When the team prepares email invitations
    Then testers are not told they can install the build immediately
    And review status must be checked before distribution

  Scenario: Internal group exists before external group creation
    Given no internal tester group exists for this app
    When the operator plans the first external tester group
    Then the operator first creates or configures an internal group
    And the App Store Connect workflow requirements are met

  Scenario: External review approval does not equal public App Store release
    Given build 2407 was approved for external TestFlight testing
    When the release manager reports status to stakeholders
    Then the report identifies beta approval only
    And a separate App Store Review is still needed for public release

  Scenario: Email invitation and installation have different states
    Given INT-QA invited twelve people
    And ten people accepted but only nine installed
    When the owner reports participation
    Then acceptance uses ten over twelve
    And installations must not be reported as ten

  Scenario: Public link privacy is respected
    Given a tester joined EXT-EXPLORE using a public TestFlight link
    And did not voluntarily share an email address
    When the team reviews the tester record
    Then the tester is treated as anonymous under Apple rules
    And no hidden account fingerprinting is introduced

  Scenario: Device criteria are checked before public link enrollment
    Given a public link allows only compatible iOS devices
    When a tester visits using an incompatible device or OS
    Then the invitation criteria are applied as configured
    And the incompatibility is not called a crash of FieldNotes

  Scenario: What to Test contains reproducible expected outcomes
    Given the build focuses on offline-first note synchronization
    When QA writes What to Test for group INT-QA
    Then steps specify creating an offline note and reconnecting
    And the expected result is exactly one preserved note

  Scenario: Screenshot containing personal data is redacted
    Given tester FB07 submitted a screenshot with a personal email address
    When the report is transferred to the team issue tracker
    Then private information is redacted from the shared version
    And original access remains restricted under policy

  Scenario: Crash report must be symbolicated with matching build
    Given crash feedback came from FieldNotes build 2407
    When a developer symbolicates the crash
    Then dSYM UUIDs must match the relevant distributed binary
    And symbols from build 2408 are not treated as valid by default

  Scenario: A hang without crash attachment is still investigated
    Given a tester reports a frozen application
    And no crash attachment is present
    When triage starts
    Then the issue remains eligible for hang or performance investigation
    And the absence of a crash report does not prove app health

  Scenario: Two feedback submissions may share one root cause
    Given FB02 and FB03 describe duplicate note N02 after reconnect
    When the triage team reviews both reports
    Then both submissions remain as evidence
    And the same root-cause issue SYNC-02 is used if confirmed

  Scenario: Account switching must not expose another account's notes
    Given USER-A has a local note N01 and a pending sync
    When USER-A logs out and USER-B logs in
    And a delayed USER-A callback returns
    Then no USER-A note appears in USER-B repository or UI
    And a violation blocks beta expansion

  Scenario: Denied notifications are not automatically an app crash
    Given a tester denied notification permission
    When the reminder time arrives
    Then FieldNotes does not falsely claim a notification was shown
    And the issue is classified by actual OS and UI behavior

  Scenario: TestFlight purchases use a sandbox environment
    Given FieldNotes offers a test subscription through StoreKit
    When a tester purchases it from a TestFlight build
    Then the transaction is handled as sandbox testing
    And permanent production paid entitlement is not inferred

  Scenario: Group removal differs from expiring a build
    Given a TestFlight build is already installed on a tester device
    When an administrator removes the build from one group
    Then the action is not assumed to revoke all installed copies immediately
    And Expire Build is considered when stopping the build's testing

  Scenario: Crashes per session are not percent of users
    Given email cohorts show nine crashes across 330 sessions
    When analytics calculates the frequency
    Then the metric is 2.73 crashes per one hundred sessions
    And it is not reported as percent of testers who crashed

  Scenario: Fixed builds preserve the history of earlier failed runs
    Given build 2407 contains an account isolation failure
    And build 2408 contains a code fix with new test results
    When the release owner evaluates build 2408
    Then a distinct run and actual evidence are recorded
    And build 2407 failure history remains unchanged
~~~

### 35.1. Gherkin không tự tạo Apple review result

Một TestFlight external approval cần **Apple processing/actual Beta App Review**, không thể giả bằng Given. Kịch bản giúp team xây **step definitions/integration tests**, nhưng chưa có executable test runner trong assignment này. Kết luận **DESIGNED/NOT_RUN** là chính xác khi chưa chạy.

### 35.2. Một scenario có thể cần nhiều lớp bằng chứng

Scenario screenshot redaction cần **privacy/access control checks**; crash symbolication cần **matching binaries/dSYM**; offline note/account switch cần **local persistence/backend test fixture**. Không lấy một ảnh chụp App Store Connect group làm PASS cho cả ba.

### 35.3. Expected rejection có thể là test PASS

Nếu tester external không được phép cài internal-only build, đó là **Apple enforcement đúng**, và negative test có thể PASS. Nhưng kế hoạch external beta **vẫn không có eligible build** và release owner cần upload bản đúng. Tách **test assertion result** khỏi **operational launch state**.

## 36. Bài thực hành độc lập P1–P9

### 36.1. Quy ước

Mỗi bài P1–P9 là **một tình huống độc lập** trừ những dữ liệu fixture mục 25–27 được nhắc cụ thể. Không cộng crashes/submissions hoặc người thử từ nhiều bài rồi kết luận về một đợt beta thật. Mọi thời điểm, reviewer approvals, account IDs, nhóm và kết quả đều là **synthetic**. Giải từng đề trước khi xem **đáp án ở mục 37**.

### 36.2. P1 — Chọn internal hay external

Một dự án FieldNotes có **20 đồng nghiệp** và **300 khách hàng tự nguyện thử**. Team muốn phát cho tất cả ngay, nhưng build **2.4.0 (2407)** được upload bằng **TestFlight Internal Only**, chưa có external beta review. Có 3 yêu cầu:

1. Chọn đúng kênh cho 20 đồng nghiệp và 300 khách hàng; vì sao không tạo 320 App Store Connect users?
2. Số testers có vượt các giới hạn **100 internal/10.000 external** không?
3. Nêu các bước bắt buộc để 300 khách hàng có một **external-eligible build**, không phải chỉ thêm một group.
4. Nếu Apple chưa approved beta review thì team có được báo “300 external testers đã cài” không?
5. Nếu user cần share extension trong beta, main app ký đúng nhưng extension sai profile có được bỏ qua vì “chỉ beta” không?

### 36.3. P2 — Trạng thái build và beta review

**Bốn trạng thái độc lập** (không cộng dồn như một timeline):

- **A:** Xcode upload xong, ASC đang **Processing**.
- **B:** ASC hiển thị **Missing Compliance**.
- **C:** Build đã **Ready to Submit**, external review chưa gửi.
- **D:** Build đã **approved cho external beta**, nhưng group chọn **Automatically notify testers = off** và chưa thực hiện Notify Testers.

**Yêu cầu:** với A/B/C/D, nêu tester đã cài được chưa theo dữ liệu đề, next action, owner và sai lầm nếu gắn **Testing** quá sớm. Phân biệt full App Review với TestFlight beta review.

### 36.4. P3 — Tính funnel email và public link

Dùng **số liệu ở mục 25**, các nhóm không trùng trong fixture:

- INT-QA: Invited12, Accepted10, Installed9, Completed8, Sessions90, Crashes2.
- EXT-ACCESSIBILITY: Invited60, Accepted42, Installed36, Completed28, Sessions240, Crashes7.
- EXT-EXPLORE public link: PageViews200, Accepted70, Installed50, Completed38, Sessions300, Crashes4.

**Yêu cầu:**

1. Tính acceptance rate mỗi email cohort và tổng hai email cohorts.
2. Tính installs among accepted và completion among installed cho từng email cohort và tổng.
3. Tính crashes per **100 sessions** cho mỗi email cohort và tổng.
4. Tính public-link accepted-to-installed, completed among installed và crashes/100 sessions.
5. Tại sao **70/200** không được gọi “70 accepted / 200 invited unique persons”, và vì sao không cộng 200 views vào 72 email invites?
6. Có được nói “2,73% users crash” từ 9/330 không?

### 36.5. P4 — Public link và quyền riêng tư

**Tình huống:** EXT-EXPLORE dùng public link **Open to Anyone** giới hạn 80 testers; link bị chia sẻ lên diễn đàn lớn. 70 testers đã chấp nhận trong fixture, một người gửi feedback bằng screenshot chứa email thật và địa chỉ. Người quản trị muốn export tester CSV, sau đó gắn device fingerprint để tìm người đã gửi report.

**Yêu cầu:**

1. Khi 70 đã accepted và limit=80, còn tối đa bao nhiêu enrollment **nếu không có thay đổi policy/slot khác**?
2. Phân biệt **disable public link, remove tester from group, Expire Build**.
3. Vì sao CSV có thể không chứa tên/email của public-link testers?
4. Cách xử lý screenshot, email thật và quyền trả lời tester.
5. Đề xuất điều kiện Device/OS filter và cách tránh lộ staging endpoints/keys.

### 36.6. P5 — Phân loại tám feedback

Dùng **FB01–FB08 ở mục 27**:

1. Đếm số feedback submissions và **distinct issue IDs** sau khi gộp FB02/FB03.
2. Nêu thứ tự xử lý **FB01 owner leak, FB02/FB03 duplicates, FB04 Share Extension crash, FB05 accessibility**.
3. FB06 notification Denied có phải bug chắc chắn không?
4. FB07 screenshot chứa PII cần làm gì trước khi mở issue công khai?
5. Khi nào report có thể đổi từ **REPRODUCED** sang **VERIFIED**, và gắn build nào?
6. Vì sao không lấy 8 feedback submissions thay cho số TestFlight Crashes events?

### 36.7. P6 — Crash, dSYM và TestFlight expiration

**Ba nhánh độc lập:**

- **A:** Crash report của build **2407**, archive/dSYM chỉ còn của **2408**.
- **B:** Build **2407** đã quá **90 ngày kể từ khi upload** và App Store Connect báo Expired, nhưng team vẫn gửi link hướng dẫn cài.
- **C:** Crash feedback của một beta build đã quá **120 ngày**, đội chưa lưu bản hợp lệ.

**Yêu cầu:** tìm nguyên nhân và khắc phục A/B/C; chỉ rõ giới hạn **90 ngày** khác **120 ngày**, những evidence fields cần lưu khi tạo mỗi archive và vì sao không tự xuất raw logs chứa user tokens.

### 36.8. P7 — Beta offline-first và server thật

**Fixture độc lập:** Build 2407 được phân phối qua TestFlight với **StoreKit sandbox**, nhưng Cloud Sync API vô tình trỏ **production**. Tester USER-A có note N01 chưa sync. Khi reconnect client retry hai lần với operation ID K-N01, server nhận ACK mất. Tester logout A rồi login USER-B, một callback A trả muộn và chèn N01 vào danh sách B.

**Yêu cầu:**

1. Vì sao TestFlight StoreKit sandbox **không bảo đảm backend là staging**?
2. Nếu backend hỗ trợ idempotent operationId, **hai request attempts** nên tạo mấy business effects?
3. Owner/session checks cần chặn điều gì?
4. Phân loại severity và cách pause/incident khi đã ghi data test lên production.
5. Hướng dẫn tester cần tránh điều gì về **uninstall/clear app storage**?

### 36.9. P8 — Release gate 16 ca smoke

Đây là **một bộ outcome giả định độc lập của RC-01 / build 2407**; không phải chạy thật trên Apple:

| ID | Gate test | Outcome RC-01 |
|---|---|---|
| **S01** | Xcode/SDK and archive upload requirements | **PASS** |
| **S02** | Signing main/Share Extension/profile/entitlements | **PASS** |
| **S03** | ASC processing and export compliance | **PASS** |
| **S04** | Internal group and tester setup | **PASS** |
| **S05** | External beta review approved | **PASS** |
| **S06** | What to Test and Feedback Email documented | **PASS** |
| **S07** | Test account/backend config and auth verified | **PASS** |
| **S08** | Offline draft N01 survives app resume | **PASS** |
| **S09** | Reconnect/retry does not duplicate notes | **FAIL** |
| **S10** | Account switch prevents USER-A data in USER-B | **FAIL** |
| **S11** | Share Extension opens/imports without crash | **FAIL** |
| **S12** | Screenshot privacy redaction test | **PASS** |
| **S13** | Crash report dSYM matches build | **PASS** |
| **S14** | VoiceOver Save button on target device | **BLOCKED** (lab device unavailable) |
| **S15** | 2407→2408 upgrade preserves local data | **NOT_RUN** |
| **S16** | Public-link anonymous enrollment policy check | **NOT_RUN** |

**BETA-GATE-V1 được thống nhất trước khi xem kết quả:** execution coverage **≥95%**; pass rate among executed **≥95%**; mandatory **S02, S05, S08, S09, S10, S11, S12, S13, S14, S15, S16** phải PASS; không có critical data/security issue chưa được sửa; evidence phải đúng build/OS/backend; có beta-release/incident owner approval.

**Yêu cầu:**

1. Tính planned, PASS, FAIL, BLOCKED, NOT_RUN và **executed=PASS+FAIL**.
2. Tính **execution coverage**, **pass among executed**, **pass among planned**.
3. Nếu ai đó sai lầm tính BLOCKED vào executed, coverage báo sai là bao nhiêu?
4. RC-01 **GO hay NO-GO**? Nêu bốn lý do.
5. **RC-02 giả định độc lập** có 16/16 tests executed, 16/16 PASS với mandatory data/privacy/backend/release evidence verified và no critical open issues. Có thể **đề xuất GO** cho authorized owner không? Có được sửa lịch sử RC-01 thành PASS không?

### 36.10. P9 — Incident public beta sau khi mời rộng

**Tình huống độc lập:** External link của build 2407 đã được chia sẻ tới 600 người (chỉ 80 accepted do group limit). Hai tester báo **USER-A note xuất hiện trong USER-B**, ảnh feedback có PII và một số request từ beta đã tới production backend. Team định **xóa external group**, đăng build 2408 và thông báo “đã xử lý tất cả” ngay khi upload xong.

**Yêu cầu:**

1. Vì sao chỉ xóa group **không đủ** khi cần stop toàn bộ beta?
2. Đề xuất **pause/expire/restrict backend, preserve evidence, privacy incident response, tester notification**.
3. Khi nào có thể mời lại testers sang build 2408?
4. Vì sao không hướng dẫn testers uninstall app/clear data ngay?
5. Lập **postmortem** và tối thiểu bốn preventive controls.

### 36.11. Hồ sơ thực hành cần nộp

Một submission tốt gồm: **TestFlight plan/grouplist, accurate internal/external eligibility, build identity/status chain, What to Test script, feedback ticket workflow, privacy policy, funnel calculations, crash symbolication/expiration plan, release gate calculation, incident runbook**. Ghi rõ **DESIGNED vs EXECUTED** và từng result source. Không lấy thông tin Apple Account/tester/notes thật để làm bài ngoài scope được phép.

## 37. Đáp án tự đối chiếu P1–P9

### 37.1. P1 — Phân nhóm và eligibility

**20 đồng nghiệp** có thể là **internal testers** nếu họ thực sự có **App Store Connect user access** với app và role được Apple cho phép; nếu chỉ là đồng nghiệp không có quyền đó, dùng external hoặc cấp role theo chính sách team, không mặc định nội bộ. **300 khách hàng** dùng **external testing**. Về số lượng, **20 ≤100** và **300 ≤10.000**; đó là headcount dự kiến, chưa là accept/install.

Build đã upload **TestFlight Internal Only** không thể gán external. Cần tạo **external-eligible build** theo Xcode/ASC workflow, processing/expor compliance đạt, có internal group trước external, **external group + What to Test + Test Information + Beta App Review** khi áp dụng, được approved và notified rồi mới cho tester cài. Chưa review approved thì không tuyên bố 300 người đã cài. Share Extension cần signing/entitlement đúng **ngay cả bản beta**; main app đúng không cứu extension sai.

### 37.2. P2 — Bốn trạng thái không cộng dồn

| Nhánh | Có thể báo testers cài được? | Hành động kế |
|---|---|---|
| **A Processing** | **Chưa đủ căn cứ**; Apple còn xử lý | Chờ kết quả processing, kiểm build identity/metadata. |
| **B Missing Compliance** | **Chưa** đủ điều kiện theo scope | Release/compliance owner cung cấp thông tin/tài liệu export đúng. |
| **C Ready to Submit**, external chưa review | **Không được suy external installable** | Tạo group, gửi beta review/test info đúng; internal có path riêng. |
| **D External approved, auto notify off** | Build có thể eligible, nhưng **không tuyên bố đã notified/installed** | Authorized owner dùng Notify Testers rồi theo dõi Invited/Accepted/Installed. |

**TestFlight Beta App Review** xét cho external beta, khác **full App Review** để công khai trên App Store. Upload success, processed, beta approved, notified, installed và published là **những trạng thái phân biệt**.

### 37.3. P3 — Funnel đúng mẫu số

| Metric | INT-QA | EXT-ACCESSIBILITY | Hai email cohorts |
|---|---:|---:|---:|
| **Acceptance / invited** | **10/12 = 83,33%** | **42/60 = 70,00%** | **52/72 = 72,22%** |
| **Installed / accepted** | **9/10 = 90,00%** | **36/42 = 85,71%** | **45/52 = 86,54%** |
| **Completed / installed** | **8/9 = 88,89%** | **28/36 = 77,78%** | **36/45 = 80,00%** |
| **Crashes / 100 sessions** | **2/90×100 = 2,22** | **7/240×100 = 2,92** | **9/330×100 = 2,73** |

**Public link riêng:** **Installed among accepted = 50/70 = 71,43%**; **completed among installed = 38/50 = 76,00%**; **crashes/100 sessions = 4/300×100 = 1,33**. **70/200=35%** chỉ là **accepts per page-view count**, không phải 35% unique invited people vì **200 page views không là 200 unique invites**. Không cộng **200 views** với **72 email invites**. **9/330** là crashes/session frequency (nhiều crashes cùng một tester/session có thể xảy ra), **không phải 2,73% users crashed**.

### 37.4. P4 — Public link và privacy

Nếu group limit **80**, đã có **70 accepted** và không có slot/enrollment constraints khác trong fixture thì tối đa **10** chỗ theo limit còn lại. **Disable public link** chặn tuyển mới từ link; **remove group/tester** điều chỉnh access/assignment, không mặc định xóa installed binary ngay; **Expire Build** theo Apple chặn install và kết thúc testing build được chọn.

Apple có thể chỉ hiển thị public-link testers là **Anonymous**, nên CSV không có tên/email như nhóm mời qua email. Screenshot chứa email/địa chỉ phải **restrict original, redact copy, triage privacy**, không export rộng. Nếu tester tự cung cấp email khi feedback thì chỉ dùng trong phạm vi được Apple hiển thị/consented; không dùng device fingerprint để nhận diện lại người ẩn danh. Public link có thể đặt **device/OS filter, tester limit**, còn staging phải bảo vệ bằng **least-privilege account, server authentication, rate limits, no embedded secrets và isolation**.

### 37.5. P5 — Reports và severity

**8 feedback submissions**; **7 issue IDs** sau khi **FB02+FB03 → SYNC-02**. Các issue IDs: **SEC-01, SYNC-02, CRASH-03, A11Y-04, UX-05, PRIV-06, UX-07**. Không đồng nghĩa 7 confirmed bugs: FB06 có thể expected behavior; FB07 là privacy handling event.

**Ưu tiên cao nhất:** FB01 **owner leak** (Critical), cần pause; FB02/FB03 **duplicate** (High, kiểm server/local ledger và idempotency); FB04 **Share Extension crash** (High); FB05 **VoiceOver Save blocker** (High accessibility). Thứ tự trong cùng severity còn phụ thuộc ảnh hưởng và acceptance criteria. FB06 user Denied notifications nên thiếu banner có thể expected; bug chỉ khi UX/state false hoặc flow sai. FB07 cần **restricted storage + redaction** trước issue tracker. Đổi sang **VERIFIED** khi có **actual regression run trên build mới** khớp fix và đúng OS/device, ví dụ 2408 (nếu đã chạy); không sửa bug history 2407 thành PASS. **8 feedback không bằng 9 crash events** vì report và crash metric là hai nguồn/đơn vị khác nhau.

### 37.6. P6 — Hai thời hạn khác nhau

| Nhánh | Root cause | Hành động đúng |
|---|---|---|
| **A: Crash 2407, chỉ có dSYM 2408** | Symbol UUID có thể không khớp | Tìm archive/dSYM **2407** đúng binary; nếu không có, ghi **SYMBOLICATION_BLOCKED**, không suy stack từ 2408. |
| **B: 2407 đã quá 90 ngày** | TestFlight build đã hết hạn | Upload/approve/phát build mới phù hợp, thông báo tester; không coi link cũ còn hiệu lực. |
| **C: crash feedback quá 120 ngày** | Window tải crash report Apple đã qua | Xác nhận availability hiện tại; có thể không tải được nữa, dùng đã lưu bản được phép hoặc tạo evidence mới; không bịa log. |

Trước mỗi upload nên lưu **archive/build/version, dSYM UUIDs, source commit, Xcode/SDK, ASC build ID, backend configuration, timestamp, artifact hash và nơi giữ bằng chứng có quyền**. **90 ngày** là thời hạn sử dụng build, **120 ngày** là thời hạn Apple nêu để tải crash reports; không nhầm. Crash logs có thể chứa thông tin nhạy cảm, phải **redact/restrict**, không export credentials hoặc token.

### 37.7. P7 — StoreKit sandbox không là backend sandbox

TestFlight dùng **StoreKit IAP sandbox**, nhưng **Cloud Sync endpoint do app tự cấu hình** và có thể là production. Với backend có **idempotency key K-N01 + payload/owner validation**, **2 request attempts chỉ có 1 business effect**. Không khẳng định điều đó nếu backend chưa hỗ trợ dedupe.

Callback USER-A phải kiểm **owner ID, session generation và operation identity** trước khi cập nhật UI/repository của USER-B; nếu đã lộ note là **Critical privacy/data isolation incident**, cần **pause beta, secure logs/incident evidence, contain production endpoints, assess data written/received, inform privacy/security owner and testers as required**, rồi build fix và verify. Không hướng dẫn tester uninstall/clear app data khi còn N01 chưa đồng bộ vì có thể làm mất ghi chú. Cần backup/export/reconciliation an toàn cho tình huống thực.

### 37.8. P8 — Kết quả BETA-GATE-V1

| Chỉ số | Phép tính | Kết quả |
|---|---|---:|
| Planned | S01–S16 | **16** |
| PASS | S01–S08, S12, S13 | **10** |
| FAIL | S09, S10, S11 | **3** |
| BLOCKED | S14 | **1** |
| NOT_RUN | S15, S16 | **2** |
| Executed | PASS + FAIL = 10 + 3 | **13** |
| Execution coverage | 13/16 | **81,25%** |
| Pass rate among executed | 10/13 | **76,92%** |
| Pass among all planned | 10/16 | **62,50%** |
| **Sai khi tính BLOCKED là executed** | 14/16 | **87,50%** |

**RC-01 NO-GO** vì **S09 duplicate sync FAIL**, **S10 account isolation FAIL (Critical)**, **S11 Share Extension crash FAIL**, **coverage 81,25% <95%**, **pass among executed 76,92% <95%**, và **S14 BLOCKED, S15/S16 NOT_RUN** đều liên quan mandatory checks. Kể cả các tỷ lệ khác cao, một lỗi lộ tài khoản là đủ để chặn expansion.

**RC-02 độc lập giả định 16/16 executed và 16/16 PASS** với đúng build/OS/backend và no critical unresolved issues → coverage **100%**, pass rate **100%**, có thể **đề xuất GO** cho release owner. Quyết định vẫn tùy **Apple processing/review approval** và policy hiện hành; không có nghĩa bản đã public. **Không thay kết quả FAIL của RC-01 thành PASS** sau fix: giữ run IDs/artifacts và ghi riêng RC-02 evidence.

### 37.9. P9 — Runbook external beta incident

**600 người thấy link** không có nghĩa có 600 testers: trong tình huống chỉ **80 accepted**. **Xóa group** không đảm bảo mọi binary đang cài dừng dùng, nên khi user data leak xảy ra cần **disable public link, pause notifications/invites, Expire Build khi đúng mức độ, restrict backend/feature và kiểm installed sessions**. Bảo toàn logs/screenshot có privacy control, thông báo security/privacy owner, phân tích tenant/owner leak và dữ liệu thực đã lên production, gửi hướng dẫn cho tester phù hợp incident policy.

Build **2408** chỉ được mời lại khi **build processed/eligible, review approved nếu external, test owner isolation/offline/shared data đã PASS trên đúng môi trường, privacy response đầy đủ và release owner duyệt**. Không nói “đã xử lý tất cả” khi mới upload. Không khuyên uninstall/clear local storage vì có thể mất unsynced notes. Postmortem nên chỉ rõ **root cause, detection gap, affected cohort, backend staging failure, owner/session check, rollout approval, communication timeline**. Prevention tối thiểu: **security mandatory gate, staging endpoint allowlist, account-switch regression suite, Canary external limit, screenshot privacy handling, idempotency tests và fast Expire Build runbook**.

### 37.10. Rubric chấm bài

| Trọng số | Tiêu chí |
|---:|---|
| **15%** | Phân biệt upload/processing/internal/external/beta review/public App Review. |
| **10%** | Đúng giới hạn nhóm, public link, 90 ngày và eligibility. |
| **15%** | What to Test, tester scripts, status/feedback pipeline. |
| **15%** | Funnel metrics: đúng mẫu số, public views riêng, crash frequency. |
| **15%** | Data integrity, owner isolation, StoreKit sandbox vs backend. |
| **10%** | Screenshot/crash/dSYM/PII privacy. |
| **10%** | Release gate calculations, mandatory blockers, evidence history. |
| **10%** | Incident handling, pause/expire/recovery/communication. |

Rubric chỉ nhằm tự học; **chưa có bằng chứng Apple TestFlight thật đã chạy hoặc review đã phê duyệt**.

## 38. Release gate: khi nào mở internal, external và App Store?

Một chiến dịch beta nên có **ba cổng quyết định riêng**. Cổng đã vượt không có nghĩa cổng kế tự động đạt; đặc biệt **Apple approval và team quality/security approval là hai kiểm chứng khác nhau**.

### 38.1. Cổng A — Internal smoke

| Điều kiện | Oracle tối thiểu |
|---|---|
| Build/signing | Xcode Archive, ASC processing và app/extension signing đủ điều kiện. |
| App usability | Launch/login/save note hoạt động trên thiết bị hỗ trợ. |
| Offline safety | Local note không mất khi app background/relaunch. |
| Security | Owner isolation/access tokens không lộ vào debug/crash reports. |
| Tester operations | App Store Connect internal group và What to Test sẵn sàng. |

**Kết luận:** Nếu fail critical, chỉ test/debug nội bộ; **không mở external**. Một build đã internal-ready vẫn cần đủ thông tin/review để external-ready.

### 38.2. Cổng B — External beta

| Điều kiện | Oracle tối thiểu |
|---|---|
| **TestFlight external eligibility** | Không phải Internal Only; TestFlight Beta App Review approved khi cần. |
| **Tester targeting** | Group/criteria, invite emails/public link limit, privacy notice, feedback channel. |
| **Critical regressions** | Không có data loss, cross-account leak, blocking crashes trong mandatory paths. |
| **Feedback operations** | Ticket triage, privacy redaction, crash symbols, incident owner. |
| **Rollback/stop** | Có quyền disable link, Expire Build, backend feature flag và communication plan. |

**Kết luận:** Approved external build mà **chưa có security gate** vẫn **NO-GO** theo team policy; Apple beta review không thay trách nhiệm dữ liệu của developer.

### 38.3. Cổng C — App Store submission

Sau internal/external beta, chọn **một build đã được test đúng binary identity** để gửi **full App Review**. Đồng thời review **privacy labels/manifest, App Review notes, export compliance, screenshots/metadata/age rating, accessibility, app version and build status**, và chuẩn bị **staged release/public monitoring** theo Apple. Đây không phải quyền tự động sinh ra từ external beta approval.

### 38.4. Công thức gate phải được cố định trước khi có kết quả

\[
\mathrm{ExecutionCoverage}=
\frac{\mathrm{PASS}+\mathrm{FAIL}}{\mathrm{Planned}}\times100\%.
\]

\[
\mathrm{PassAmongExecuted}=
\frac{\mathrm{PASS}}{\mathrm{PASS}+\mathrm{FAIL}}\times100\%.
\]

**BLOCKED và NOT_RUN không được tính executed.** Nếu không có test nào chạy, mẫu số của pass rate là **0**, giá trị phải được báo **N/A hoặc Undefined**, không mặc định 100%. Nếu một test fail vì product/security, không chuyển thành BLOCKED chỉ để tăng pass rate.

### 38.5. Quality threshold không áp đảo critical security gate

Giả sử 99/100 tests PASS nhưng test còn lại **lộ notes USER-A sang USER-B**, kết luận vẫn **NO-GO** nếu chưa có fix/risk decision được phép. Ngưỡng 95% chỉ hỗ trợ quản trị; không biến privacy breach thành “1% lỗi chấp nhận được”.

### 38.6. Khi có waiver

Một test accessibility trên thiết bị hiếm không chạy được có thể được cân nhắc **waiver có owner/risk/expiry**, nếu policy cho phép. Nhưng lỗi dữ liệu người dùng cross-account hoặc bất kỳ hành vi bị cấm không được coi đã an toàn chỉ vì waiver được tạo; cần approval đúng thẩm quyền và có thể **giữ release**.

## 39. Runbook khi TestFlight beta có sự cố

Khi tester báo **cross-account exposure**, backend sai môi trường hoặc crash hàng loạt, đội cần phản ứng nhanh nhưng có kiểm chứng. **Tắt public link** chỉ ảnh hưởng enrollment; nó không đảm bảo build đã cài không còn hoạt động. **Expire Build** là control chính thức để ngừng testing build; backend flags/session restrictions/notifications là lớp bổ sung.

~~~mermaid
flowchart TD
    ALERT["Feedback, crash spike, security report"] --> RECORD["Record build/version/group/OS and restrict evidence"]
    RECORD --> RISK{"Data leak, data loss or widespread crash?"}
    RISK -- "Yes" --> PAUSE["Pause invites/public link; consider Expire Build"]
    RISK -- "No" --> TRIAGE["Triage by severity and affected cohort"]
    PAUSE --> BACKEND["Contain backend feature/credentials safely"]
    BACKEND --> INVEST["Reproduce with synthetic accounts and preserve evidence"]
    TRIAGE --> INVEST
    INVEST --> FIX["Fix code/config/migration and create new build"]
    FIX --> QA["Verify data/owner/device/OS/feedback privacy"]
    QA --> GATE{"Mandatory release gate PASS?"}
    GATE -- "No" --> PAUSE
    GATE -- "Yes" --> REVIEW["Apple processing/review as required"]
    REVIEW --> RESUME["Invite eligible testers, monitor, communicate"]
~~~

### 39.1. Nhánh data leak

1. **Stop expansion**, ghi nhận mức ảnh hưởng, bảo vệ logs/screenshots.
2. **Quiesce/contain** backend endpoints/feature flags theo sự cố, tránh xóa bằng chứng hoặc làm mất dữ liệu user trước khi lập kế hoạch.
3. Test trên **USER-A/USER-B synthetic**, xác định session/token/owner checks hỏng ở local, server hay share container.
4. Privacy/security owner quyết định **notice/reporting/retention/deletion** theo policy/law, không tự hứa đã xóa dữ liệu khi chưa verify.
5. Tạo fixed build, chạy **owner isolation regression, upgrade migration và late callback tests**.
6. Mở lại beta có giới hạn khi team gate và Apple distribution state đúng.

### 39.2. Nhánh crash hàng loạt

Kiểm **ASC build metrics, crash feedback filters theo iOS/device/build**, symbolicate bằng dSYM đúng. Nếu crash chỉ trên một OS, giữ group/criteria phù hợp, nhưng đừng giả affected users=0 ở OS đó chỉ vì sample chưa đủ. Có thể **Expire Build** nếu nghiêm trọng; báo tester cách chuyển sang bản sửa.

### 39.3. Nhánh public link bị lộ

**Disable public link** để ngăn đăng ký mới, xác minh tester limit/criteria và group access, review staging API keys/permissions. Đừng cố xác định danh tính anonymous tester bằng phương pháp xâm phạm privacy. Nếu chỉ muốn dừng invite nhưng không dừng testers hiện tại, việc expire toàn bộ build có thể là hành động quá mạnh; chọn theo incident severity.

### 39.4. Nhánh build hết hạn

Đối chiếu **upload/test start, expiration status**, chuẩn bị build mới, update What to Test, thông báo testers và migrate data theo policy. Không yêu cầu reinstall trắng/xóa storage như giải pháp mặc định, đặc biệt khi note offline chưa sync.

### 39.5. Nhánh feedback chứa bí mật

Nếu screenshot/log chứa token hoặc note thật, áp **privacy incident SOP**: restrict/download controls, redact copies, rotate secrets nếu có nguy cơ, review retention và notify tester/owner nếu cần. Không gắn screenshot raw vào public bug tracker rồi xóa sau khi thấy bị lộ.

### 39.6. Sau sự cố cần postmortem có thể hành động

Report gồm **timeline, affected builds/groups, detection sources, root cause, data impact, decisions, backend containment, missed tests, owner và prevention milestones**. Giữ immutable RC-01 evidence và tạo RC-02 test run riêng. “Chúng tôi đã sửa” phải có **fix build + verification**, không chỉ PR merged.

## 40. Những sai lầm TestFlight phổ biến

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Upload success = beta available | Tester không cài được vì processing | Theo dõi ASC build status và compliance. |
| Internal-only build được mời external | Workflow không eligible | Upload đúng external-eligible distribution. |
| Tất cả testers có thể là 100 internal | Cấp role ASC không cần thiết | Internal là App Store Connect users, external cho khách. |
| Bỏ internal group, tạo external ngay | Sai điều kiện Apple hiện hành | Tạo internal group trước. |
| External review accepted = App Store released | Stakeholder báo sai public status | Full App Review/public release riêng. |
| Có 10.000 external slots nên mời 10.000 ngay | Blast radius khi gặp crash/data loss | Canary cohort nhỏ, quality gate. |
| Build 90 ngày không bao giờ hết hạn sớm | Không xử lý security incident | Chủ động Expire Build theo risk. |
| Xóa group = mọi binary đã cài tắt ngay | Tester có thể vẫn dùng build | Phân biệt assignment, disable link, Expire Build. |
| Chỉ dùng public link để bảo mật | Link bị forward | Tester limits, criteria và backend isolation. |
| Xem public-link testers như có email | Tự tái định danh/privacy issue | Tôn trọng anonymous semantics. |
| Đếm page views như invited unique users | Conversion sai | Công bố link events riêng. |
| Đếm Invited như Installed | Overstate adoption | Invited/Accepted/Installed riêng. |
| Đếm Installed là đã chạy test | Overstate coverage | Completed scenarios có evidence. |
| Gọi Crashes/Sessions là percent users crashed | Sai metric | Ghi crashes per 100 sessions. |
| Gộp sessions 2407 với crashes 2408 | Trend sai | Filter đúng build/window/OS. |
| Không ghi What to Test | Tester phản hồi chung chung | Hướng dẫn steps/expected/feedback. |
| Mỗi feedback = một unique bug | Duplicate tickets và severity lệch | Cluster root cause, giữ submissions. |
| Crash không có attachment = không có lỗi | Hangs có thể không tạo crash log | Thu reproduction/performance traces. |
| Symbolicate 2407 bằng dSYM 2408 | Kết luận stack sai | UUID/build-match. |
| Chờ hết 120 ngày rồi mới tải crash report | Mất evidence | Thu trong retention window, giữ an toàn. |
| Chụp screenshot có PII rồi share cả team | Lộ dữ liệu tester | Redact/restrict trước khi phân phối. |
| Xin tester gửi Apple ID/token | Security incident | Synthetic accounts/trace IDs. |
| TestFlight StoreKit sandbox = backend staging | Beta ghi nhầm production | Explicit backend config/network verification. |
| Giả in-app subscription test là đã có paid entitlement production | Thu phí/UX sai | StoreKit sandbox policies, production validation riêng. |
| App Beta cùng Bundle ID nên không ảnh hưởng production | Data overwrite/migration risk | Test device/backup, stable upgrade plan. |
| Tự động gắn FIXED sau PR merge | Fix chưa được tester nhận/test | New build regression actual PASS. |
| Một internal tester PASS = mọi người dùng PASS | Sample không đại diện | Device/OS/network/accessibility cohorts. |
| Không test VoiceOver vì “cosmetic” | Không hoàn thành core task | Accessibility mandatory test. |
| Thay FAIL bằng BLOCKED để tăng tỷ lệ | Báo cáo thiếu trung thực | Executed PASS+FAIL và giữ outcome. |
| Sửa lịch sử 2407 sau khi 2408 PASS | Mất khả năng kiểm toán | Immutable build/run evidence. |

### 40.1. Một lỗi quy trình có thể hại dữ liệu nhiều hơn lỗi UI

Đội có thể khiến tester mất **note chưa đồng bộ** khi khuyên họ xóa app để chữa lỗi cài beta, hoặc để SDK ghi data lên production vì config staging không được kiểm. Vì thế beta plan phải kèm **test data preservation, backend boundary và incident recovery**, không chỉ có danh sách tính năng.

### 40.2. Không dùng bản beta để né yêu cầu App Review

TestFlight không phải cách bán/phân phối app public vĩnh viễn mà tránh App Review. Build beta có giới hạn/thời hạn, external beta review và Apple program rules. Khi sẵn sàng phát hành, phải chọn build và qua **App Review chính thức**, không duy trì beta link như Store replacement.

## 41. Checklist trước, trong và sau TestFlight beta

### 41.1. Trước khi upload build

- [ ] Có **App Store Connect app record, stable Bundle ID, Team/access roles** đúng.
- [ ] Xcode/SDK/deployment target đáp ứng **Apple upload policy tại ngày submit**.
- [ ] Chốt **source commit, version/build number, environment và feature flags**.
- [ ] Archive/app extension signing, entitlements và profiles đã được kiểm trên Release.
- [ ] Unit/UI tests, offline persistence và account isolation checks có actual evidence.
- [ ] Backend staging và test accounts đã được xác minh, không vô tình ghi production.
- [ ] Có kế hoạch **data backup/upgrade preservation** nếu tester đã cài production app.
- [ ] Có người xử lý **export compliance, privacy, app test information**.
- [ ] Có archive/dSYM/symbol UUID/provenance và storage an toàn.

### 41.2. Trước khi mời internal testers

- [ ] Build upload **processed/eligible**, không bị Missing Compliance.
- [ ] Internal tester thuộc **ASC users có quyền với app**, không cấp role dư.
- [ ] Group **INT-QA** và build 2407 được gắn đúng.
- [ ] **What to Test** có scenario ID, steps/expected, privacy warning.
- [ ] Email/feedback routing và triage owner hoạt động.
- [ ] Kiểm tester có thể nhận/accept/install bằng TestFlight, không nhầm các trạng thái.
- [ ] Có cổng **stop external expansion** khi internal finding Critical/High.

### 41.3. Trước khi external beta

- [ ] Build không phải **TestFlight Internal Only**.
- [ ] Đã có internal group theo quy trình App Store Connect hiện hành.
- [ ] External group có mục tiêu và giới hạn phù hợp, không mời vô tội vạ.
- [ ] Test Information, Beta App Description, Feedback Email và reviewer credentials hợp lệ.
- [ ] TestFlight beta review đã được **approved** khi cần; không nhầm App Review public.
- [ ] Chọn **email hoặc public link**, optional OS/device criteria và tester limit.
- [ ] Tester biết beta có thể lỗi, dùng test accounts, không gửi PII trong screenshots.
- [ ] Kênh incident **disable link / Expire Build** có người có quyền vận hành.
- [ ] Sau approved, **Notify Testers** nếu auto-notify không bật.

### 41.4. Trong thời gian testing

- [ ] Theo dõi **Invited/Accepted/Installed**, sessions/crashes/feedback đúng build/window.
- [ ] Không dùng public-link **page views** như unique email invite counts.
- [ ] Thu screenshots/comments/crashes theo quyền; **redact PII** trước khi vào tracker rộng.
- [ ] Khử trùng lặp feedback bằng stable IDs và giữ parent issue/evidences.
- [ ] Phân loại **security, data integrity, crashes, accessibility, UX, environment**.
- [ ] Match dSYM UUID/crash report với **đúng build**.
- [ ] Test denied/revoked notifications, offline sync, owner switch và background transitions.
- [ ] Test Share Extension/App Group, iPad/OS variants và VoiceOver.
- [ ] Theo dõi **StoreKit sandbox** riêng khỏi app backend.
- [ ] Báo tester khi issue confirmed, thay đổi test steps hoặc release fixed build.
- [ ] Không có code/SDK change đáng kể nào chưa qua privacy/security review.

### 41.5. Trước khi kết thúc beta và gửi App Store

- [ ] Mandatory tests đã **executed và PASS**; critical issues được resolved/verified.
- [ ] Planned/executed/PASS/FAIL/BLOCKED/NOT_RUN có mẫu số rõ.
- [ ] Không coi **TestFlight beta approval** thay **App Store submission/review**.
- [ ] Dữ liệu test cần export/deletion/retention plan, không ép tester uninstall mất note.
- [ ] Xác định build chính xác để submit, symbols/hash/evidence đầy đủ.
- [ ] Thông báo tester ngày kết thúc/thay build, cách tiếp tục dùng app an toàn.
- [ ] Khi cần **Expire Build**, không chỉ remove group rồi coi đã dừng.
- [ ] Phân loại các feedback chưa sửa: deferred risk, owner, deadline, user impact.
- [ ] Có **post-release monitoring/staged rollout** và incident owner.
- [ ] Giữ lịch sử RC-01, không ghi đè khi RC-02 PASS.

## 42. Nguồn Apple chính thức và câu hỏi tự kiểm

Thông tin này được đối chiếu theo nguồn Apple đang công bố vào **15/12/2026**. Trước chiến dịch beta trong tương lai, cần mở lại **App Store Connect Help, TestFlight documentation và Apple Upcoming Requirements** vì UX, roles, review limits và API có thể cập nhật. Các liên kết là **nguồn kỹ thuật để kiểm**, không phải bằng chứng đã chạy build FieldNotes.

### 42.1. Quy trình TestFlight và quyền tester

- [Apple — TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/): các bước upload, nhóm internal/external, cài, phản hồi và 90 ngày.
- [Apple — TestFlight product](https://developer.apple.com/testflight/): 100 internal/10.000 external, beta feedback, public links.
- [Apple — Add internal testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-internal-testers/): internal ASC users, tạo nhóm, builds, automatic distribution/notes about Xcode Cloud.
- [Apple — Invite external testers](https://developer.apple.com/help/app-store-connect/test-a-beta-version/invite-external-testers): external review, group requirements, email/public link, 6 submissions/24h và trạng thái thông báo.
- [Apple — Add testers to builds](https://developer.apple.com/help/app-store-connect/test-a-beta-version/add-testers-to-builds): direct testers/groups, internal-only restrictions.
- [Apple — View and manage tester information](https://developer.apple.com/help/app-store-connect/test-a-beta-version/view-and-manage-tester-information): Invited/Accepted/Installed, tester metadata và anonymous public links.
- [Apple — Provide test information](https://developer.apple.com/help/app-store-connect/test-a-beta-version/provide-test-information): Beta App Description, Feedback Email, reviewer test details.
- [Apple — Stop testing a build](https://developer.apple.com/help/app-store-connect/test-a-beta-version/stop-testing-a-build/): Expire Build để kết thúc testing.

### 42.2. Thu thập và xử lý feedback

- [Apple — View tester feedback](https://developer.apple.com/help/app-store-connect/test-a-beta-version/view-tester-feedback/): Screenshots/Crashes, filtering, anonymous names, download, 120-day crash reports, per-group feedback settings.
- [Apple — View build status and metrics](https://developer.apple.com/help/app-store-connect/test-a-beta-version/view-build-status-and-metrics): Invites, Installs, Sessions, Crashes, Feedback.
- [Apple — Xcode viewing/responding to feedback](https://developer.apple.com/documentation/xcode/viewing-and-responding-to-feedback): feedback organizer, tester contact scope và resolved state.
- [Apple — Beta feedback crash submissions API](https://developer.apple.com/documentation/appstoreconnectapi/beta-feedback-crash-submissions): developer-authorized read/webhook workflows.
- [Apple — Beta testers API](https://developer.apple.com/documentation/appstoreconnectapi/beta-testers): tester/group/build assignment và anonymous tester limitations.

### 42.3. Upload, compliance, sandbox và release

- [Apple — Upload builds](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds): Xcode/Transporter/ASC upload, processing và build association.
- [Apple — App build statuses](https://developer.apple.com/help/app-store-connect/reference/app-uploads/app-build-statuses): Missing Compliance, Ready to Submit, beta review/processing states.
- [Apple — Upcoming Requirements](https://developer.apple.com/support/upcoming-requirements/): SDK/toolchain/OS targets and dated changes.
- [Apple — Testing subscriptions and IAP in TestFlight](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testing-subscriptions-and-in-app-purchases-in-testflight/): sandbox, TestFlight renewal speed and limitations.
- [Apple — StoreKit testing environments](https://developer.apple.com/documentation/storekit/testing-at-all-stages-of-development-with-xcode-and-the-sandbox): Xcode StoreKit, Sandbox và TestFlight phân biệt.
- [Apple — App Review submission overview](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/overview-of-submitting-for-review/): full App Review và trạng thái beta/App Store riêng.
- [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): nội dung/behavior/privacy rules khi phát hành công khai.

### 42.4. Mười lăm câu hỏi tự kiểm

| Câu hỏi | Đáp án ngắn |
|---|---|
| **1.** Internal testers tối đa bao nhiêu? | **100 App Store Connect users** có quyền phù hợp. |
| **2.** External testers tối đa? | **10.000/app** theo Apple tại ngày kiểm. |
| **3.** Một build TestFlight thử được tối đa bao lâu? | **90 ngày**. |
| **4.** File crash feedback tải trong bao lâu theo Apple? | **120 ngày** (loại report riêng). |
| **5.** Build TestFlight Internal Only mời external được không? | **Không**. |
| **6.** Upload success có phải processed? | **Không**. |
| **7.** External beta approved có đồng nghĩa public App Review approved? | **Không**. |
| **8.** Public-link tester có tên/email trong ASC mặc định không? | Thường **Anonymous**, trừ tự cung cấp email trong feedback theo Apple. |
| **9.** Accepted có nghĩa Installed? | **Không**. |
| **10.** INT-QA fixture acceptance rate? | **10/12 = 83,33%**. |
| **11.** EXT email fixture completion among installed? | **28/36 = 77,78%**. |
| **12.** Hai email groups có crash frequency? | **9/330×100 = 2,73 crashes/100 sessions**. |
| **13.** Dùng 200 public-link views làm 200 unique invited? | **Không**. |
| **14.** RC-01 smoke execution coverage và pass rate? | **13/16 = 81,25%**; **10/13 = 76,92%**. |
| **15.** StoreKit sandbox có bảo đảm Cloud Sync staging? | **Không**, backend riêng cần kiểm. |

## 43. Kết luận

**Phân phối beta bằng TestFlight là một chu trình kiểm soát rủi ro và thu phản hồi**, không phải một thao tác bấm Upload rồi gửi link. Nhóm cần chốt **app/build/signing/backend identity**, hoàn tất processing, chọn internal/external groups và beta review đúng, hướng dẫn tester bằng **What to Test có expected outcomes**, rồi thu **screenshots/crashes/comments/metrics** gắn đúng build/OS.

Các giới hạn **100 internal, 10.000 external và 90 ngày cho build** giúp hiểu cơ chế Apple, nhưng không phải chỉ tiêu phải lấp đầy. **Lời mời, acceptance, installation, completion và sessions** là những trạng thái/đơn vị khác nhau; **crashes per session** không thể tự đổi thành **% người dùng crash**. Với FieldNotes giả định, hai email cohorts có **52 accepted/72 invited, 45 installed và 36 completed**, còn public-link views là tập quan sát riêng không được cộng vào email invites.

Beta feedback cần chuyển thành **issue có thể tái hiện và được kiểm chứng**, đồng thời bảo vệ screenshot/stacktrace chứa PII. Một **FB01 lộ note giữa USER-A/USER-B**, hay lỗi N02 bị sync trùng, đủ lý do **giữ external rollout** ngay cả khi tỷ lệ cài đặt cao. **TestFlight StoreKit sandbox không thay backend isolation**, và một bản build được beta review approved vẫn cần **App Review chính thức** để ra App Store.

Trong release gate ví dụ, **10 PASS/13 executed** và **3 FAIL** cho thấy **NO-GO** vì còn những bất biến dữ liệu và stability chưa đạt, chứ không vì thiếu một con số lượt mời. Khi đã sửa, team phải **upload một build mới, chạy regression trên đúng thiết bị/môi trường, lưu bằng chứng mới và giữ nguyên lịch sử lỗi cũ**. Nguyên tắc xuyên suốt: **mời đúng người → hướng dẫn đúng việc → đo đúng mẫu số → xử lý đúng vấn đề → chỉ mở rộng khi chứng cứ đủ**.











