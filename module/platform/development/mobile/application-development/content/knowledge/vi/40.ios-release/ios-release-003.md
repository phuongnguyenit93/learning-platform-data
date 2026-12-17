# Quản lý thông tin ứng dụng trong App Store Connect

## Mục tiêu học tập

Trong chương **Phát hành iOS** của học phần **MOBILE_APPLICATION_DEVELOPMENT**, nhóm phát triển cần thiết kế, kiểm thử và đưa ứng dụng di động tới người dùng trên Android/iOS bằng các SDK nền tảng. Một bản iOS có thể chạy ổn trong Xcode nhưng vẫn chưa sẵn sàng xuất bản: danh tính ứng dụng, mô tả, ảnh, giá, lãnh thổ, quyền riêng tư, phân loại độ tuổi, thông tin App Review và build phát hành có thể chưa thống nhất.

Bài học này tập trung vào **quản lý thông tin ứng dụng trong App Store Connect** — nơi lưu hồ sơ ứng dụng, sản phẩm hiển thị trên App Store, các phiên bản iOS, build/TestFlight, khai báo tuân thủ và quá trình nộp xét duyệt. Sau khi học, bạn có thể:

1. Phân biệt **Apple Developer Program**, Certificates/Identifiers/Profiles, **Xcode**, **App Store Connect**, **App Store**, **TestFlight** và các hệ thống backend của ứng dụng.
2. Tạo/nhận diện **app record** với đúng platform, **Bundle ID**, SKU và các thông tin nền tảng; nhận biết trường có ràng buộc không thể thay tùy tiện sau tạo/upload.
3. Phân biệt **app-level metadata** và **platform version metadata**; xác định trường nào localize, thay trực tiếp, cần gửi duyệt hoặc cần một app version mới.
4. Quản lý tên ứng dụng, subtitle, description, keywords, promotional text, What's New, support/marketing/privacy URLs, categories và bản quyền phù hợp App Review Guidelines.
5. Chuẩn bị ảnh chụp màn hình và app preview theo thiết bị, locale, tính năng thật, quyền sử dụng nội dung và yêu cầu App Store Connect hiện hành.
6. Thiết lập thông tin **App Privacy**, chính sách riêng tư, SDK bên thứ ba, **age rating**, quyền nội dung, export compliance và các khai báo khu vực.
7. Phân biệt **`CFBundleIdentifier`, `CFBundleShortVersionString`, `CFBundleVersion`**, App Store version và build đã xử lý; chọn chính xác build để submit.
8. Sử dụng **TestFlight**, hồ sơ beta test, nhóm internal/external, feedback và build expiration mà không nhầm với review/publish production.
9. Cung cấp tài khoản demo, hướng dẫn kiểm thử và thông tin liên hệ cho **App Review**, xử lý phản hồi/rejection, chọn release manual/automatic/phased phù hợp.
10. Thiết kế kiểm soát quyền App Store Connect, release checklist, bản dịch/metadata QA, audit và quy trình bàn giao; áp dụng với ứng dụng offline-first có dữ liệu nhạy cảm.

**Phạm vi:** Bài viết một bài độc lập cho chủ đề **“Quản lý thông tin ứng dụng trong App Store Connect”**. Đây **không** phải hướng dẫn xin Apple Developer Program, quản trị signing certificate chuyên sâu hay chương trình đào tạo ASO thuần marketing. Các đường dẫn UI, tên trạng thái, hạn mức và chính sách Apple có thể thay đổi; hãy đối chiếu **App Store Connect Help/App Review Guidelines** ở thời điểm thực hiện. Các giá trị demo và ID trong bài là **synthetic**, không phải app/công ty/tài khoản thực. `SPECIAL_NOTE` của đề bài rỗng; không có bộ dữ liệu thực hành được Prime chỉ định.

## 1. Hệ sinh thái phát hành iOS: mỗi hệ thống giữ vai trò nào?

### 1.1. Không phải mọi thứ đều nằm trong App Store Connect

| Thành phần | Quản lý chính | Không tự làm thay |
| --- | --- | --- |
| **Xcode** | Target, build settings, Bundle ID, archive, signing, upload | Metadata listing, duyệt Store |
| **Apple Developer** | Membership, Identifiers, signing capabilities, certificates/profiles | Nội dung sản phẩm từng phiên bản |
| **App Store Connect** | App record, metadata, pricing/availability, TestFlight, submissions, báo cáo | Kiểm thử chức năng thay QA |
| **App Store** | Trang sản phẩm và phân phối bản được Apple phát hành | Source code hoặc draft metadata chưa duyệt |
| **TestFlight** | Chia sẻ beta build và feedback | App Store public availability |
| **Backend** | Authentication, dữ liệu, sync, tenant scopes, feature flags | Store metadata và Apple review workflow |

Ví dụ, sửa `CFBundleDisplayName` trong Xcode có thể thay tên dưới icon trên thiết bị, nhưng **không** tự sửa tên app trên trang App Store; ngược lại, đổi tên listing trong Connect **không** tự sửa tên dưới icon của binary đã cài.

### 1.2. Bốn tầng danh tính hay bị lẫn

- **Bundle ID** như `com.example.fieldinspection.ios`: định danh ứng dụng trong ecosystem Apple, cần khớp Xcode/app record.
- **App Store Connect Apple ID**: mã số app do Connect cấp, dùng tham chiếu app record; khác Apple Account đăng nhập.
- **SKU**: chuỗi theo dõi nội bộ do team chọn khi tạo record, khách không nhìn thấy.
- **Tên hiển thị**: App Store name và `CFBundleDisplayName` có thể khác, phải kiểm brand consistency.

### 1.3. Bốn vòng đời độc lập

1. **Vòng đời app record:** tạo hồ sơ, chọn platform, thiết lập danh tính.
2. **Vòng đời version metadata:** nháp → đầy đủ thông tin → nộp xét duyệt → được duyệt/đưa lên store.
3. **Vòng đời build:** Xcode archive/upload → processing → TestFlight hoặc được liên kết với App Store version.
4. **Vòng đời người dùng:** cài bản cũ → cập nhật binary → migration/local session/offline sync → tiếp tục sử dụng.

Điểm quan trọng: **build processed ≠ version submitted ≠ review approved ≠ live on App Store ≠ user đã nâng cấp**.

### 1.4. Những vai trò tham gia

Account Holder quản lý membership/agreements cao nhất; Admin/App Manager có quyền quản lý nhiều phần phát hành; Marketing có thể được cấp quyền chỉnh một số metadata/asset; Developer có thể thao tác build/TestFlight tùy quyền; Finance/Sales liên quan giá/doanh thu; App Review liên hệ người phụ trách kỹ thuật/support. **Phải kiểm đúng role permissions hiện hành** thay vì mặc định bất kỳ thành viên team cũng có thể submit/release.

### 1.5. Tại sao metadata là chất lượng sản phẩm?

App listing là một phần của trải nghiệm đầu tiên và là thông tin để Apple đánh giá. Một ảnh hứa “sử dụng không cần mạng hoàn toàn” trong khi chỉ hỗ trợ lưu offline một số thao tác, một privacy label thiếu SDK analytics hoặc một demo account không đăng nhập được có thể tạo hiểu nhầm/review blocker dù binary không crash.

## 2. Case xuyên suốt: ứng dụng kiểm tra hiện trường

### 2.1. Fixture minh họa

Giả định nhóm xây **Field Inspection**: kỹ thuật viên tạo phiếu kiểm tra, chụp ảnh, lưu dữ liệu cục bộ rồi đồng bộ sau khi có mạng. Android và iOS có cùng nghiệp vụ nhưng có Bundle ID/package và store workflows **riêng**.

| Thuộc tính | Giá trị **giả định** |
| --- | --- |
| App Store display name | Field Inspection |
| iOS Bundle ID | `com.example.fieldinspection.ios` |
| SKU nội bộ | `FI-IOS-001` |
| Apple ID app | `CONNECT_GENERATED_ID` |
| Ngôn ngữ ưu tiên | Vietnamese; bổ sung English |
| App Store version cũ | 1.8.0 |
| App Store version đề xuất | 1.9.0 |
| Build string đề xuất | 19003 |
| Môi trường thử | App Store Connect/TestFlight authorized staging |
| User fixture | U7 và U8 synthetic |
| Dữ liệu offline U7 | 1.000 phiếu và 200 thao tác chờ |
| Phiếu golden | INSP-0204, revision 7, áp suất 120 kPa |
| Dữ liệu nhạy cảm | Ảnh thiết bị, vị trí khi user cho phép, tài khoản |
| Backend | API có authZ theo account, hỗ trợ app cũ |

Tất cả số liệu bài tập chỉ để luyện quy trình và kiểm dữ liệu. Không tải dữ liệu người dùng thật, mật khẩu hay token vào ảnh App Store/đoạn demo/issue công khai.

### 2.2. Một lần phát hành phải nhất quán

Nhóm muốn tạo version 1.9.0 có **tính năng thêm ảnh minh chứng**, sửa lỗi đồng bộ ngoại tuyến và cải thiện VoiceOver. Những gì khai trên listing, bản dịch, App Privacy, screenshots, App Review Notes và build được chọn **phải cùng mô tả tính năng thực**. Nếu marketing cập nhật ảnh trong khi archive đã chọn vẫn là 1.8.0, metadata đang quảng cáo một ứng dụng không tồn tại trong binary.

### 2.3. Những bất biến quan trọng

~~~text
ASC-01: App record Bundle ID matches the Xcode release target.
ASC-02: App Store version 1.9.0 matches MARKETING_VERSION.
ASC-03: Selected processed build is the reviewed 1.9.0 candidate.
ASC-04: Product description/screenshots match actual app behavior.
ASC-05: All published locales provide accurate support/legal links.
ASC-06: Privacy answers cover the app and relevant third-party SDKs.
ASC-07: Review team can access protected features with safe demo data.
ASC-08: Countries/pricing match business and legal approval.
ASC-09: Existing users update without losing 200 offline operations.
ASC-10: Status "Ready for Distribution" isn't misreported early.
~~~

### 2.4. Sơ đồ dữ liệu từ Xcode tới App Store

~~~mermaid
flowchart TD
    DEV["Apple Developer: App ID + capabilities"] --> X["Xcode target / archive"]
    X --> UP["Upload signed build"]
    AC["App Store Connect: app record"] --> VER["iOS version metadata"]
    UP --> PROC["Build processing / compliance"]
    PROC --> TF["TestFlight beta"]
    PROC --> SEL["Select build for App Store version"]
    VER --> SEL
    REV["Review credentials + privacy + compliance"] --> SUB["Submit for App Review"]
    SEL --> SUB
    SUB --> AP["Approved"]
    AP --> RELEASE["Manual / automatic / phased release"]
    RELEASE --> STORE["App Store product page"]
    STORE --> USER["iPhone/iPad users"]
~~~

Các nhánh và trạng thái thật có điều kiện; sơ đồ làm rõ **build được upload và metadata đã lưu không phải quyết định phát hành tự động**.

### 2.5. Hồ sơ chứng cứ

Mỗi lần thay metadata nên ghi: app record ID, platform, version/build, locale, người sửa/duyệt, ảnh/screenshot source, nguồn xác thực privacy, danh mục giá/vùng, App Review information và status before/after. **Không** đưa demo password, Apple API private key hoặc dữ liệu user thật vào một release ledger có quyền truy cập rộng.

## 3. Chuẩn bị quyền truy cập và các điều kiện trước khi tạo app record

### 3.1. Membership và agreements

Ứng dụng cần tài khoản Apple Developer Program phù hợp để phân phối; App Store Connect user phải thuộc đúng team, có role được phép. Một số hành động có thể bị chặn nếu **Account Holder chưa chấp thuận phiên agreements mới**, tax/banking hoặc thỏa thuận liên quan hoạt động bán hàng chưa hoàn tất.

Không giải quyết bằng chia sẻ mật khẩu Apple Account của Account Holder; dùng đúng invitation/role và quy trình phê duyệt.

### 3.2. Xác định người sở hữu app

Chọn legal entity/account, Bundle ID namespace và người chịu trách nhiệm lâu dài. Nếu ứng dụng thuộc doanh nghiệp nhưng app record tạo trong tài khoản cá nhân của contractor, chuyển giao sau này có thể phức tạp và phụ thuộc điều kiện **App Transfer**. Quyết định account ownership **trước** khi tạo record.

### 3.3. Kiểm Bundle ID trong Apple Developer

App record chọn một Bundle ID đã đăng ký/được team có quyền quản. Bundle ID Xcode release target phải match; một test target, widget extension, notification service extension có thể có **bundle identifier riêng** theo mô hình entitlement, không trùng target main app. Không chọn Bundle ID của staging chỉ vì danh sách ngắn dễ nhìn.

### 3.4. Chọn SKU

`FI-IOS-001` là mã nội bộ để đối chiếu tài chính/release; **không hiện trên trang App Store**. Apple hướng dẫn SKU không thể đổi sau khi tạo app record; nên dùng scheme quản trị có thể duy trì, không chứa PII hoặc thông tin mật. Không nhầm SKU với Product ID của một in-app purchase.

### 3.5. Chọn platform

App Store Connect có thể lưu nhiều platform trong app record theo loại và cấu hình phân phối; thông tin app-level có thể được chia sẻ, nhưng **version metadata, binaries và review theo từng platform**. iPhone/iPad là các thiết bị thuộc platform iOS/iPadOS, không bắt buộc tạo hai app records riêng nếu app Universal hỗ trợ cả hai.

### 3.6. Primary language

Chọn primary language của metadata phù hợp nhóm khách hàng, có thể thêm localizations khác; ngôn ngữ hiển thị phụ thuộc **App Store storefront, thiết bị, settings và locales có sẵn**, không phải một phép so khớp máy móc theo IP. Product/app owner cần thống nhất ngôn ngữ fallback và số ngôn ngữ sẽ được bảo trì khi release.

### 3.7. Quyền tối thiểu

Người viết mô tả/ảnh không nhất thiết cần quyền thay giá hoặc submit. Người upload build không cần toàn quyền sửa giá/trader settings. Áp nguyên tắc least privilege, MFA, audit và tách quyền approve/release với đội marketing khi phù hợp.

### 3.8. Preflight checklist

~~~text
Approved Apple Developer team and agreements.
Correct Bundle ID registered and available.
App ownership and legal entity verified.
SKU chosen for long-term internal tracking.
Primary language and first market decided.
App name and rights reviewed for conflicts.
Release role/backup role and MFA confirmed.
Expected app architecture and data collection inventoried.
No production Apple Account passwords copied to tickets.
~~~

## 4. Tạo app record lần đầu trong App Store Connect

### 4.1. Quy trình khái quát

Theo hướng dẫn App Store Connect Help hiện hành:

1. Vào **Apps** bằng Apple Account có quyền trong đúng team.
2. Chọn **New App** trong hành động thêm app.
3. Chọn platform sẽ phân phối, ví dụ iOS.
4. Nhập tên app, primary language, **Bundle ID** và **SKU**.
5. Xác nhận nội dung/ownership, tạo app record.
6. Kiểm Apple ID tự cấp và thông tin vừa tạo trước upload binary.

Không mô tả nút/label UI như cam kết cố định: Apple có thể đổi vị trí/tên mục. Có thể tạo app record **trước khi upload build**; bài học này không tạo app record thật và không thao tác trong Apple account.

### 4.2. Các định danh

| Trường | Ví dụ | Điều quan trọng |
| --- | --- | --- |
| Name | Field Inspection | Localized, review/trademark rules |
| Bundle ID | `com.example.fieldinspection.ios` | Phải match target Xcode |
| SKU | `FI-IOS-001` | Internal, không đổi tùy tiện sau tạo |
| Apple ID | Tự phát sinh | Khác App Store Connect login account |
| Primary Language | Vietnamese | Metadata fallback, không ép app UI |
| Platform | iOS | Version/build riêng theo platform |

### 4.3. Bundle ID có thể thay sau upload không?

Apple nêu **Bundle ID của app record không thể thay sau khi upload build**. Đổi Bundle ID ở Xcode rồi upload là khác identity; không có “đổi tên package” tự giữ app container/Keychain/iCloud data như bản update thông thường. Với ứng dụng đã public, thay identity là dự án migration/transfer riêng, không là thao tác điền trường metadata.

### 4.4. SKU có thể sửa không?

Apple mô tả SKU là mã duy nhất do developer đặt và **không thể thay sau khi thêm app vào tài khoản**. Vì vậy không dùng `2026-campaign-test` làm SKU production nếu sắp đổi campaign. Đừng dựa vào SKU để quản lý version hoặc download analytics theo build.

### 4.5. Tên App Store khác Home Screen name

Name localized trong App Store Connect quyết định tên hiển thị trên product page theo locale. `CFBundleDisplayName` nằm trong binary xác định tên dưới icon theo cấu hình iOS/localization. Đổi một nơi không tự cập nhật nơi còn lại; có thể dùng tên ngắn dưới icon nhưng phải bảo đảm brand/không gây hiểu nhầm.

### 4.6. Nếu tạo nhầm app record

Không vội xóa/transfer một app có builds/IAP/users đã tồn tại. Xác minh records và trạng thái theo Apple rules, phân quyền, ownership và khả năng archive/remove nếu có; escalation Account Holder/App Manager. Việc xóa app record không phải cách sửa build có Bundle ID không khớp.

### 4.7. Test đúng record trước khi upload

Trong doanh nghiệp có `com.example.fieldinspection.ios` và `com.example.fieldinspection.staging`, phải đảm bảo archive production có đúng Bundle ID, signing team và version/build. Xcode upload có thể bị từ chối hoặc đi sai record nếu identity/permissions khác; kiểm trước khi archive.

### 4.8. Điểm chặn

**No-Go** nếu app record thuộc sai legal entity, Bundle ID khác release target, thiếu quyền/trader compliance quan trọng hoặc metadata giả mạo. Sửa trước khi có người dùng, vì app identity/ownership càng khó thay sau phát hành.

## 5. Phân biệt app-level metadata và iOS version metadata

### 5.1. Vì sao quan trọng?

Trong App Store Connect, thông tin app **dùng chung giữa các platform** không có cùng vòng đời với **platform version information**. Một số trường được phép sửa ngay khi app đang live; một số chỉ được sửa lúc version ở trạng thái editable hoặc khi nộp version mới. Nút Save **không có nghĩa** bất kỳ thay đổi nào cũng lập tức hiển thị công khai.

### 5.2. Bảng đối chiếu

| Nhóm | Ví dụ | Nguyên tắc vận hành |
| --- | --- | --- |
| **App-level identity** | Bundle ID, SKU, Apple ID | Nhiều trường bị cố định sau tạo/upload |
| **App-level product/compliance** | App name, category, age rating, content rights | Mức chỉnh sửa phụ thuộc field/status/policy |
| **Platform version text** | Description, keywords, What's New, copyright | Có thể cần tạo version mới/submit review |
| **Platform version media** | Screenshots, app previews | Theo platform, size, locale và review |
| **Review-only information** | Contact, demo login, reviewer notes | Không phải public marketing copy |
| **Commercial/distribution** | Pricing, countries, availability | Quản lý theo quyền và trạng thái riêng |
| **App privacy** | Privacy Policy URL, data collection answers | Phải đúng dữ liệu app đang phân phối |
| **TestFlight metadata** | Beta description, What to Test, feedback email | Dùng cho tester, không thay public listing |

**Tham chiếu chính xác**: trang Apple *Required, localizable, and editable properties* nêu yêu cầu và khi nào từng trường được chỉnh; không dựng một quy tắc “mọi field đều chỉ sửa sau version mới”.

### 5.3. App Store version và build version là hai bản ghi

App Store version `1.9.0` đại diện cho phiên sản phẩm đang chuẩn bị review. Có thể có nhiều **processed builds** cùng `MARKETING_VERSION=1.9.0` với build strings 19001, 19002, 19003 phục vụ sửa lỗi trước submit. Team phải chọn **đúng một build** tương ứng version để review theo workflow; không mặc định build mới nhất là build được chọn.

### 5.4. Sửa mô tả khi app đang live

Description/keywords/screenshots thường gắn quy trình version/review; có những trường **promotional text**, support URLs hoặc một số khai báo có thể chỉnh ngoài phát hành binary theo quy định hiện hành. Vì vậy:

1. Kiểm field có editable trong trạng thái hiện tại không.
2. Xem có cần new version/submission/review không.
3. Ghi locale, owner, nội dung before/after và ngày hiệu lực.
4. Kiểm App Store thực tế sau khi change được publish.

Không khuyến cáo dùng promotional text để “lách review” nội dung bị từ chối; vẫn phải tuân theo App Review Guidelines.

### 5.5. Sửa metadata không sửa binary

Đổi description hoặc support URL không tự thêm chức năng App Links, sửa database schema hay cập nhật privacy permissions trong app. Nếu phiên bản live chưa hỗ trợ tính năng, metadata không được quảng bá như đã có. Khi tính năng mới cần code, nộp version/build phù hợp.

### 5.6. Sửa binary không tự cập nhật metadata

Upload build 19003 mới không tự thay screenshots, What's New, subtitle, Data Collection details hoặc app demo account. **Metadata review là một công đoạn release riêng** và cần đối chiếu feature checklist của chính build 19003.

### 5.7. Kiểm trạng thái trước khi sửa

Các status thường gặp gồm `Prepare for Submission`, `Ready for Review`, `In Review`, `Metadata Rejected`, `Rejected`, `Pending Developer Release` và `Ready for Distribution`. Quyền chỉnh sửa từng field khác nhau theo status; không dùng các tên này như finite-state machine đầy đủ vì Apple có các status và nhánh khác (TestFlight/review/agreements). Đọc App Store Connect Help đúng lúc.

### 5.8. Bảng quản trị thay đổi metadata

~~~yaml
# Synthetic planning record, not an ASC API payload.
appId: "CONNECT_GENERATED_ID"
platform: "iOS"
version: "1.9.0"
field: "description"
locale: "vi"
previousValueApproved: "LINK_TO_REVIEWED_TEXT"
newValueDraft: "LINK_TO_DRAFT"
requiresAppReview: "CHECK_CURRENT_FIELD_AND_STATUS"
owner: "Product & Localization"
technicalReviewer: "iOS owner"
privacyReviewer: "Privacy owner if related"
status: "DRAFT_NOT_PUBLISHED"
~~~

## 6. Viết tên, subtitle, description và keywords chính xác

### 6.1. Tên ứng dụng

Tên hiển thị trên App Store cần đúng quyền thương hiệu, ngắn, dễ nhận biết và không gắn nhãn “official” nếu không có quyền. Hướng dẫn hiện hành quy định **name tối đa 30 ký tự** và phải có ít nhất hai ký tự; kiểm character counting/locale/Unicode đúng chuẩn App Store Connect khi submit. Không chèn hàng loạt từ khóa hoặc tên đối thủ để thao túng tìm kiếm.

### 6.2. Subtitle

Subtitle tóm tắt lợi ích chính, thường tối đa **30 ký tự** theo reference hiện hành. Ví dụ “Ghi phiếu, đồng bộ an toàn” có thể phù hợp nếu app thực sự hỗ trợ quy trình đó. Đừng nói “Offline 100%” nếu còn thao tác cần xác thực server hoặc không thể upload ảnh khi mất mạng.

### 6.3. Description

Apple giới hạn **description tối đa 4.000 ký tự** theo reference platform version. Mô tả nên giải thích đối tượng, tính năng chính, điều kiện dùng mạng, hỗ trợ thiết bị và lợi ích thật; văn bản plain text, không nhúng HTML. Câu đầu thường quan trọng vì người dùng chưa mở rộng mô tả. Không liệt kê mọi permission hoặc copy chính sách riêng tư vào description thay cho URL policy.

### 6.4. Keywords

Phần keywords có giới hạn **100 bytes** theo reference hiện hành, không phải “100 từ” hay luôn là 100 ký tự Unicode. Tiếng Việt dùng ký tự nhiều byte UTF-8; kiểm **byte length** sau chuẩn hóa đầu vào, tránh vượt. Không thêm tên apps/công ty khác, từ khóa không liên quan hoặc lặp lại vô ích tên app/developer.

### 6.5. Promotional Text

Đoạn hiển thị phía trên description, tối đa **170 ký tự** theo tài liệu hiện hành, có thể chỉnh mà không cần bản binary mới trong những trường hợp được Apple cho phép. Thích hợp cho thông tin kịp thời: ví dụ “Nâng cấp đồng bộ ổn định hơn trong phiên bản mới.” Không dùng để cam kết một tính năng sẽ có trước khi phát hành thực.

### 6.6. What's New in This Version

Trường này dành cho **các bản cập nhật** chứ không phải bản đầu tiên; tài liệu Apple giới hạn **4.000 ký tự** và yêu cầu với các subsequent versions. Nên nêu thay đổi hữu ích, sửa lỗi, khả năng tương thích; không viết duy nhất “Bug fixes” khi bản mới có migration/ràng buộc dùng mạng quan trọng.

~~~text
Ví dụ What's New 1.9.0 (synthetic):
- Lưu bản nháp kiểm tra ổn định hơn khi mất mạng.
- Cải thiện trải nghiệm đính kèm ảnh và VoiceOver.
- Sửa lỗi hiển thị trạng thái đồng bộ trên một số thiết bị.
~~~

Chỉ công bố những nội dung đã test trên build sẽ phát hành, không hứa tự động đồng bộ hoàn tất ngay khi thiết bị offline.

### 6.7. Support URL và Marketing URL

**Support URL** là yêu cầu của platform version; phải dẫn tới trang hoạt động có thông tin liên hệ/support thật và phù hợp locale/pháp luật áp dụng. **Marketing URL** thường không bắt buộc, chỉ cung cấp thông tin sản phẩm. Không trỏ support vào một landing page trắng hay trang bắt user đăng nhập tài khoản mà họ đã không vào được.

### 6.8. Copyright

Khai người/tổ chức có quyền sở hữu nội dung theo yêu cầu field; năm là năm quyền tương ứng theo guideline, không mượn tên tổ chức khác. Metadata không thay được thỏa thuận license cho ảnh, video, fonts, bản đồ hoặc bài viết được nhúng trong app.

### 6.9. Mẫu metadata vi/en tương ứng

| Field | Vietnamese | English |
| --- | --- | --- |
| Name | Field Inspection | Field Inspection |
| Subtitle | Ghi phiếu hiện trường | Field inspection records |
| Feature claim | Lưu nháp khi mất mạng | Save drafts offline |
| Limitation | Đồng bộ cần mạng và đăng nhập hợp lệ | Sync requires network and valid session |
| Support URL | `https://example.invalid/vi/support` | `https://example.invalid/en/support` |

`example.invalid` là domain placeholder, **không dùng làm URL thực khi submit**. Để QA, kiểm ý nghĩa lời hứa hai ngôn ngữ tương đương, không dịch sai trạng thái “đã lưu local” thành “synced to cloud”.

### 6.10. Kiểm claims đối chiếu binary

| Tuyên bố listing | Bằng chứng cần có |
| --- | --- |
| Offline-first | Lưu DB/outbox bền qua process death |
| Camera attachments | Permission, picker, file/Photo Library paths |
| Secure sign-in | TLS/Auth, session/revoke, no token leak |
| Location on consent | Permission rationale, approximate/denied paths |
| Accessible | VoiceOver/Dynamic Type tests trên device |
| Đồng bộ đáng tin | Idempotency, retry/backoff, conflict handling |

Metadata không thể “đoán đúng” các claims chỉ từ screenshot thiết kế Figma. Product, iOS QA, security và privacy phải cùng xác nhận.

## 7. App Store localizations: dịch đúng sản phẩm, không chỉ dịch chữ

### 7.1. Localized metadata là gì?

App Store Connect hỗ trợ tạo name, subtitle, description, keywords, screenshots/previews và nhiều trường khác theo **locale**. Người dùng có thể thấy primary language/fallback tùy App Store storefront và thiết lập thiết bị. **Ngôn ngữ của App Store listing** độc lập một phần với `Localizable.strings`/`String Catalog` trong binary.

### 7.2. Chọn locales có thể duy trì

Nếu nhóm có hỗ trợ tiếng Việt và tiếng Anh, có thể bắt đầu bằng `vi` và `en-US` hoặc locale Apple hỗ trợ được chọn đúng trong Connect. Tránh tạo 15 translations máy móc khi không có support/QA cho những ngôn ngữ đó; mỗi ngôn ngữ cần ảnh, descriptions, notes và URL nhất quán.

### 7.3. Kiểm bản dịch theo nghiệp vụ

Trong app offline-first, “Saved locally” khác “Synced”. “Draft” khác “Submitted”; “Pending upload” không phải “Rejected”. Một bản dịch làm user tin ảnh đã gửi lên server có thể gây rủi ro nghiệp vụ. Reviewer bản dịch nên có glossary và test version UX thực.

### 7.4. Locale của screenshot và app binary

Nếu screenshot Vietnamese nhưng app ở App Store build chưa hỗ trợ tiếng Việt hoặc ảnh đặt vào locale English, user có thể thấy product page không phản ánh app. Các screenshot cần lấy từ **release-like app** đúng language/device, tuân theo privacy và represent actual content.

### 7.5. Thiết bị/Storefront ảnh hưởng fallback

Không nói “user ở Việt Nam luôn thấy vi” theo vị trí GPS: Apple tính localization theo App Store country/region, ngôn ngữ thiết bị và localizations đã cung cấp. Test storefront/Apple Account với quyền phù hợp, không tự sửa global region của user production để phục vụ demo.

### 7.6. Localized support URLs

Support URL có thể khác theo locale. Kiểm locale fallback, redirect, HTTPS, contact details, giờ hỗ trợ/timezone và chính sách dữ liệu; trang `/vi/support` không được trả 404. Không dùng placeholder làm hyperlink live.

### 7.7. Giá/availability không là bản dịch

Storefront determines available countries/currencies và Apple quản nhiều yếu tố giá. Thay text locale không đổi giá/lãnh thổ. Khi app mô tả “miễn phí”, phải kiểm chính sách giá/IAP cho từng vùng và entitlement, không chỉ dịch chữ “free”.

### 7.8. Quy trình duyệt bản địa hóa

~~~text
Draft marketing copy
  -> Legal/trademark check
  -> Technical feature-claim verification
  -> Professional/domain translation
  -> Screenshot matching actual localized app
  -> Privacy/support URL validation
  -> In-Connect preview per locale/device
  -> Reviewer approval with version/build reference
  -> Submit changes per field review requirement
~~~

### 7.9. Kiểm tình trạng metadata bị thiếu

Không phải mọi field có thể localize cùng cách; Apple có reference **Required, Localizable, Editable Properties**. Ghi table locale × required fields để biết tiếng Việt thiếu subtitle hoặc screenshot iPad trước App Review. Một phiên English hoàn chỉnh không chứng minh phiên Vietnamese đã đủ assets.

### 7.10. Không quên app-localization độc lập

Nếu iOS app dùng strings trong SwiftUI/Storyboard chưa được dịch, người dùng có thể xem listing Vietnamese rồi cài UI English. Đây không nhất thiết là lỗi App Store Connect, nhưng là product-quality mismatch cần owner và kế hoạch rõ.

## 8. Categories, quyền nội dung và tuổi được phép

### 8.1. Primary và secondary category

Chọn primary category phản ánh **chức năng thực** của ứng dụng, secondary category khi phù hợp. Một app thu thập báo cáo kỹ thuật có thể thuộc Productivity/Business tùy phạm vi và chính sách Apple, không chọn Health/Medical chỉ vì muốn tìm kiếm tốt nếu không cung cấp dịch vụ đó. Categories là discovery/placement, không thay privacy/legal rules.

### 8.2. Content rights

Apple yêu cầu khai quyền đối với nội dung được phân phối. Ứng dụng có bản đồ, ảnh, biểu tượng thiết bị, tài liệu vận hành hoặc nội dung bên thứ ba cần license phù hợp. App có tài khoản user tải ảnh riêng lên server không đồng nghĩa doanh nghiệp sở hữu bản quyền mọi ảnh; review terms và quy trình báo cáo gỡ nội dung khi cần.

### 8.3. Age rating không phải chọn tùy ý

App Store Connect sử dụng câu hỏi về **nội dung, tần suất, capabilities/in-app controls** và vùng để xác định age rating. Không mặc định app doanh nghiệp là `4+` nếu có nội dung người dùng tạo, trò chuyện, chia sẻ vị trí, quảng cáo hoặc các yếu tố khác ảnh hưởng bảng hỏi.

### 8.4. Thang rating có thể thay theo OS và khu vực

Hướng dẫn Apple hiện hành phân biệt nhóm age rating theo các OS mới (chẳng hạn iOS/iPadOS 26) và các OS trước đó, đồng thời có quy định riêng theo khu vực. Không gắn cứng một bảng số tuổi trong code marketing rồi tự cho đó là nhãn được Apple duyệt. Kiểm **result from questionnaire** và region/OS handling trong Connect.

### 8.5. Khi thêm tính năng mới

Nếu version 1.9.0 thêm chat nhóm/ảnh do user chia sẻ, rating và user-generated content moderation có thể thay. Cập nhật câu trả lời thật, review controls báo cáo/block, moderation, safety policies; không giữ rating từ 1.8.0 chỉ vì UI nhìn giống.

### 8.6. Chất lượng dữ liệu khai báo

| Câu hỏi | Bằng chứng |
| --- | --- |
| Có user-generated content? | Photo/upload/comment capabilities |
| Có giao tiếp giữa users? | Chat, messages, notifications |
| Có chia sẻ vị trí? | Location permissions + data flows |
| Có quảng cáo? | SDK inventory, monetization model |
| Có gambling/chance-based interactions? | Domain and feature check |
| Có nội dung nhạy cảm? | User journeys and moderation policy |

### 8.7. Nội dung không phù hợp và lệnh xóa tài khoản

App có accounts hoặc user-generated content có thể có nghĩa vụ riêng theo App Review Guidelines/luật, như account deletion và report inappropriate content khi áp dụng. Không suy “mình chọn 4+ nên không cần moderation”, cũng không ép reviewer dùng tài khoản production chứa dữ liệu nhạy cảm để kiểm.

### 8.8. Kết quả

Primary category, content rights, age rating và moderation checklist phải là kết quả đồng thuận giữa Product, Legal, Security/Privacy và iOS owner. **Marketing không được đơn phương chọn rating thấp nhất** để tăng số người tải.

## 9. Screenshots và app previews theo thiết bị, phiên bản và locale

### 9.1. Vì sao không dùng mockup tự do?

Ảnh trên product page phải phản ánh **trải nghiệm thật** của ứng dụng. Có thể dùng thiết kế trình bày và chú thích hợp lý theo App Review Guidelines, nhưng không quảng bá nút “Đồng bộ ngay” khi binary không có, ghép dữ liệu/ảnh từ user thật không được phép hoặc làm màn hình trông như chức năng chưa tồn tại.

### 9.2. Yêu cầu tổng quan

Theo App Store Connect Help hiện hành, có thể tải lên **từ một đến mười screenshots** cho nhóm thiết bị/size được hỗ trợ, ở định dạng `.jpeg`/`.jpg`/`.png`; **app previews là video tùy chọn**, tối đa ba mỗi device size/localization được hỗ trợ. Kích thước pixel/resolution, orientation và devices yêu cầu **phụ thuộc platform/Apple specs tại thời điểm upload** — không dùng một bộ kích thước cũ cho mọi iPhone/iPad.

### 9.3. Không nhầm ảnh iPhone và iPad

App iOS Universal có thể cần hình ảnh theo các size families iPhone/iPad mà App Store Connect yêu cầu. Nếu UI cùng hình thức ở các sizes, Apple có tính năng scale ảnh từ resolution phù hợp; nếu tablet dùng split view khác biệt, nên kiểm/cung cấp ảnh iPad đúng trải nghiệm. Không lấy screenshot iPhone kéo giãn để giả màn hình tablet.

### 9.4. Ảnh thứ nhất

Ảnh đầu thường có tác động lớn tới lựa chọn tải; nên hiển thị **core workflow**, không chỉ splash screen/logo. Với Field Inspection, có thể dùng dashboard phiếu synthetic và trạng thái offline được biểu thị chính xác. Không cho vào hình fake notification “Đã đồng bộ” khi vẫn pending.

### 9.5. Ảnh dữ liệu thật và PII

Không dùng ảnh công trình, vị trí GPS, biển số, tên khách hàng, email/điện thoại hoặc thông tin inspection thực không được phép. Tạo **synthetic fixtures** nhất quán, che/xóa PII đúng quy trình. Blur đơn giản có thể không đủ nếu metadata ảnh, thumbnail hay layer ẩn còn dữ liệu.

### 9.6. App preview video

Video phải thể hiện UI thật, duration/orientation/codec theo Apple specs. Khi có metadata cho nhiều locales, preview có thể hiển thị ở storefront khác như fallback nếu thiếu locale-specific version. Cần kiểm âm thanh/subtitle/bản quyền, không dùng đoạn nhạc hoặc giọng nói không có license.

### 9.7. Media Manager và Asset Library

App Store Connect Help hiện hành có **Product Page Information**, **Media Manager** và **Asset Library** để quản lý asset và placements; các khả năng có thể phụ thuộc status/app version. Không nhầm việc upload file vào Asset Library với **file đã được đặt vào vị trí product page và được duyệt**. Kiểm preview final theo device size/localization.

### 9.8. Asset checklist

| Kiểm tra | Expected |
| --- | --- |
| Device families | iPhone/iPad cần thiết có assets đúng |
| Resolution/file type | Đáp specs hiện hành, không bị kéo méo |
| Locale | Tiếng Việt/English nội dung thống nhất |
| Feature claim | Trùng build 1.9.0 được chọn |
| Privacy | Không có PII, token, GPS thực |
| Rights | Quyền dùng ảnh, icon, video, âm thanh |
| Accessibility | Text dễ đọc, caption hợp lý |
| Preview | Hiển thị đúng thứ tự và poster frame |
| Status | Assets đã được review/publish khi cần |

### 9.9. Sau khi version đã duyệt

Apple có quy tắc chỉnh/screenshots theo version/status; **không suy chỉ cần kéo ảnh mới vào Connect là trang live lập tức đổi**. Có thể phải tạo version mới để sửa screenshots đã duyệt. Xem tài liệu App Store Connect tại thời điểm thao tác.

### 9.10. Bộ ảnh minh họa

~~~text
Shot 1: Dashboard - 1000 synthetic inspection records.
Shot 2: Inspection INSP-0204 - 120 kPa, revision 7.
Shot 3: Create local draft while offline.
Shot 4: Pending sync queue (200 synthetic operations).
Shot 5: Evidence photo using synthetic equipment.
Shot 6: VoiceOver/Dynamic Type accessible form.

Every shot uses the approved iOS release-like build and locale.
None includes live GPS, customer names or secret credentials.
~~~

Những cảnh trên chỉ là **kịch bản tạo assets**, không phải screenshot đã được tạo hoặc nộp App Store Connect.

## 10. App Privacy: khai đúng dữ liệu thu thập của ứng dụng và SDK

### 10.1. Privacy disclosure khác quyền hệ điều hành

`NSCameraUsageDescription` hoặc `NSLocationWhenInUseUsageDescription` là thông điệp xin quyền khi runtime; **App Privacy** trong App Store Connect khai loại dữ liệu được thu thập/liên kết theo chính sách Apple. Một app xin quyền location **không tự có nghĩa** mọi dữ liệu location đều được server thu thập; ngược lại, analytics SDK có thể thu data mặc dù app không hiện permission prompt tương ứng.

### 10.2. Bản đồ luồng dữ liệu

Trước khi điền form, lập inventory:

~~~text
UI / OS permissions
  -> Local data stored on-device
  -> Network requests to own backend
  -> Third-party SDK events/crash/performance
  -> Push token and notification provider
  -> Analytics/advertising/attribution (if present)
  -> Optional data sharing with other parties
~~~

Với mỗi loại, hỏi: có thu thập theo định nghĩa Apple hay chỉ xử lý local? Liên kết với identity không? Dùng để tracking không? Purpose gì? Có liên quan third-party SDK không? Điều kiện user có đồng ý/chọn opt-in? Không đoán câu trả lời từ tên SDK.

### 10.3. Phân loại dữ liệu Field Inspection

| Loại dữ liệu | Kiểm luồng thật | Câu hỏi Privacy |
| --- | --- | --- |
| Email/account ID | Backend login/identity | Linked to user? Purposes? |
| Ảnh hiện trường | Local file / cloud upload | User content collected? |
| GPS tọa độ | On-device only hoặc backend | Location data collected? Precision? |
| Crash logs | Telemetry vendor | Diagnostics? Identifiers? |
| Device ID/push token | APNs registration/backend | Device identifiers? |
| Sync metrics | Events/backlog/operations | Usage or diagnostics? |
| SDK analytics | Third-party contracts | Data shared/tracking purposes? |

Bảng trên là câu hỏi kiểm tra, **không phải kết luận rằng Field Inspection thực tế thu tất cả dữ liệu**. Cần chẩn đoán trên build/version cùng SDK đã đóng gói.

### 10.4. Third-party SDK bắt buộc tính

Apple yêu cầu thông tin phản ánh dữ liệu do **công ty và đối tác bên thứ ba thu thập** khi dùng app. SDK Crashlytics/analytics/ad/Maps có thể có phạm vi riêng; muốn khai đúng phải đọc provider privacy docs, SDK manifests, code config, consent state và network traces cho chức năng có bật.

### 10.5. Tracking và ATT

Nếu app/SDK theo dõi người dùng giữa apps/websites của các công ty khác theo định nghĩa Apple, có thể cần khai tracking và sử dụng **AppTrackingTransparency** khi phù hợp. Không viết “we don't track” chỉ vì không có quảng cáo hiển thị nếu attribution SDK thực hiện tracking. Đồng thời **không xin ATT** nếu app không dùng dữ liệu theo định nghĩa tracking, chỉ để “trông tuân thủ”.

### 10.6. Chuyển dữ liệu khi offline

200 pending outbox chứa payload công việc **có thể chỉ đang nằm trên thiết bị**, chưa được backend thu. Khi đồng bộ sau kết nối, luồng data collection có thể thay. Privacy team phải xét kỹ **định nghĩa collection và behavior thực**, không coi mọi row trong Room là đã được server thu thập.

### 10.7. Chính sách phiên bản đang live

Theo Apple Help, khi app hiện available trên App Store, câu trả lời **App Privacy nên phản ánh dữ liệu thu thập bởi chính phiên bản đang live**. Nếu build 1.9.0 sắp bổ sung analytics type mới nhưng chưa được phát hành, không tự publish khai báo không khớp 1.8.0 đang live hoặc giấu data mới khi build phát hành; cần **kế hoạch đồng bộ disclosure và rollout** với Privacy/Release owner.

### 10.8. Privacy Policy URL và Privacy Choices URL

Với iOS, Privacy Policy URL phải trỏ đến chính sách rõ ràng, public và còn hoạt động; thông tin liên hệ, cách xử lý dữ liệu, quyền của người dùng theo luật và thực tế sản phẩm phải phù hợp. **Privacy Choices URL** là trường khác, thường dùng điều hướng đến các lựa chọn dữ liệu/quyền riêng tư nếu có; kiểm yêu cầu theo app, policy và localization.

### 10.9. Không dùng “No Data Collected” làm mặc định

Phải có evidence app/SDK không thu dữ liệu theo định nghĩa Apple trước khi chọn. Crash reporting, user login, ảnh upload hoặc GPS có thể liên quan. Một privacy nutrition label không trung thực vừa là rủi ro review vừa gây mất tin cậy.

### 10.10. Tài liệu quyết định data collection

~~~yaml
# Planning record; not Apple's API schema.
appVersion: "1.9.0"
sourceBuild: "19003"
dataType: "Location"
featurePath: "Optional inspection geotag"
collectedBy: "OWN_BACKEND_OR_NONE_TO_VERIFY"
linkedToUser: "VERIFY_ACTUAL_FLOW"
purpose: "VERIFY"
tracking: "VERIFY_APPLE_DEFINITION"
consentAndRetention: "LINK_APPROVED_POLICY"
reviewedBy: "Privacy + iOS + Backend"
status: "UNVERIFIED_NOT_PUBLISHED"
~~~

Không lưu raw customer location hoặc token trong checklist public. Các câu trả lời chưa xác minh phải giữ ở trạng thái draft.

## 11. Quyền runtime, privacy manifests và minh bạch với người dùng

### 11.1. Permission purpose strings

iOS sử dụng các usage description keys để giải thích lý do app muốn camera, location, photos, microphone… khi API yêu cầu; thiếu khóa/phần mô tả phù hợp có thể khiến permission behavior lỗi hoặc App Review phát hiện không minh bạch. Nội dung cần giải thích **đúng tính năng** chứ không viết “Ứng dụng cần quyền để hoạt động” vô nghĩa.

### 11.2. Ví dụ `Info.plist`

~~~xml
<!-- Illustrative purpose descriptions. Localize for the user. -->
<key>NSCameraUsageDescription</key>
<string>Chụp ảnh minh chứng cho phiếu kiểm tra do bạn chọn.</string>
<key>NSLocationWhenInUseUsageDescription</key>
<string>Gắn vị trí hiện trường khi bạn đồng ý.</string>
~~~

Đây là fragment minh họa, không phải plist hoàn chỉnh. Nếu app dùng Photos Picker không cần xin full Photos authorization, đừng tự thêm quyền rộng chỉ vì có lựa chọn ảnh. Quyền location background/full accuracy cần điều kiện, entitlement và purpose riêng khi thực sự sử dụng.

### 11.3. Privacy manifests và required-reason APIs

Hệ sinh thái Apple có **privacy manifests** cho app/SDK và yêu cầu giải trình một số categories of required-reason APIs; cung cấp metadata trong App Store Connect không thay các khai báo trong bundle. Khi cập nhật vendor SDK, rà signatures/privacy manifest/reasons và App Privacy questionnaires của phiên build thực.

### 11.4. Liên kết giữa App Store page và permission prompt

Nếu trang store nói “chỉ dùng vị trí khi bạn nhấn ghi lại địa điểm”, nhưng code tự truy cập location ngay startup, claims có thể sai. QA cần test user denied/approximate/limited path và đối chiếu screenshot/description/privacy disclosure.

### 11.5. Camera và ảnh nhạy cảm

Ảnh khách hàng không được đưa vào App Store screenshots, crash attachments hay review notes. Nếu reviewer cần test camera, tạo tài khoản demo với ảnh/thiết bị synthetic hoặc flow chụp thử không chứa dữ liệu thật.

### 11.6. User account deletion và revoke

Khi app hỗ trợ tạo account, Apple có các yêu cầu liên quan tới xóa account trong app theo guideline; nếu phù hợp phải có UX và backend process thật. Chỉ đặt đường dẫn “Privacy Choices” mà không có chức năng xóa account không tự đáp yêu cầu.

### 11.7. Checklist tích hợp

~~~text
Store privacy answers reviewed for all app and vendor data flows.
Privacy Policy URL and locale-specific text verified.
Info.plist usage descriptions match actual prompts.
Privacy manifests and required-reason APIs reviewed.
No unexpected ATT/IDFA access.
SDK version inventory retained with release candidate.
Consent, deletion and data export flows tested if applicable.
No customer PII in review media or support artifacts.
~~~

### 11.8. Khi privacy thiếu hoặc mâu thuẫn

**No-Go** nếu đã xác minh SDK thu dữ liệu nhạy cảm nhưng form chọn “No Data Collected”; hoặc bản phát hành gửi GPS/ảnh ngoài mục đích đã công bố. Cần sửa code/config hoặc disclosure/policy theo quyết định Privacy/Legal và review lại trước submit.

## 12. Accessibility Nutrition Labels và hỗ trợ tiếp cận

### 12.1. Trường dữ liệu mới không đồng nghĩa app tự accessible

App Store Connect có phần **Accessibility Nutrition Labels** cho thông tin tính năng hỗ trợ tiếp cận trên product page; trên các OS mới như iOS/iPadOS 26 trở lên, Apple hiển thị nhãn theo device category. Nhóm có thể khai hỗ trợ VoiceOver, Voice Control, Larger Text, Reduce Motion, captions… **chỉ khi đã thử đủ user journey**.

### 12.2. Khác giữa accessibility label và App Privacy label

| Loại nhãn | Nội dung | Người xác minh |
| --- | --- | --- |
| **App Privacy** | Dữ liệu thu thập, mục đích, liên kết/tracking | Privacy/Security/SDK owner |
| **Accessibility Nutrition** | Tính năng trợ năng ứng dụng hỗ trợ | iOS QA, accessibility testers |
| **Age rating** | Nội dung/độ tuổi theo questionnaire | Product/Legal/Content owner |

Không chuyển “VoiceOver đã bật trên iPhone” thành “app hỗ trợ đầy đủ VoiceOver”: từng control vẫn có thể không được gắn label/accessibilityAction đúng.

### 12.3. Test chính xác trước khi khai

- VoiceOver đọc được title, form labels, validation errors, trạng thái offline/sync.
- Dynamic Type không cắt nội dung ở font lớn.
- Focus order hợp lý khi mở sheet/modal và khi keyboard hiện.
- Tap targets và contrast đáp ứng guideline áp dụng.
- Media có captions/transcripts khi phù hợp.
- Reduce Motion làm giảm animation có thể gây khó chịu.
- Tablet/iPad layout không làm mất accessible controls.

### 12.4. App Accessibility URL

Có thể cung cấp URL mô tả chi tiết chức năng hỗ trợ, các giới hạn, thiết bị/ngôn ngữ được hỗ trợ. URL phải tương ứng app thật và không quảng cáo khả năng chưa có. Không copy link từ sản phẩm khác chỉ để điền đủ.

### 12.5. Khi app mới nâng version

Nếu 1.9.0 sửa VoiceOver cho màn tạo phiếu nhưng màn camera vẫn chưa hỗ trợ, disclosure phải chính xác theo Apple's criteria, không khai “toàn bộ app accessible” theo cảm nhận. Khi có thay đổi, cần update nhãn/trang trợ năng phù hợp binary live.

### 12.6. Evidence

~~~text
Device: iPhone / iPad (record exact model and OS)
Build: 1.9.0 (19003) - actual reviewed artifact
Feature: VoiceOver for inspection creation
Given: account U7 with synthetic offline draft
When: navigate fields, submit validation, check status
Then: controls and statuses correctly announced
Evidence: QA recording without user PII, issues, owner
Result: NOT_RUN until executed
~~~

Không khai PASS cho Accessibility Nutrition Label khi mới chỉ đọc checklist mà chưa thử trên thiết bị và phiên app liên quan.

## 13. Pricing and Availability: giá, lãnh thổ và thời điểm có mặt

### 13.1. App “được duyệt” nhưng có thể chưa bán ở quốc gia của user

Trong App Store Connect, **Pricing and Availability** quản lý giá, mức giá, lãnh thổ/countries, availability và một số lịch phát hành. Apple Account storefront country/region của người dùng có thể quyết định nơi họ mua/tải ứng dụng; **không** dùng GPS của user làm căn cứ duy nhất để chẩn đoán “không thấy app”.

### 13.2. Lãnh thổ cần chọn có chủ đích

Nếu Field Inspection chỉ phục vụ doanh nghiệp tại Việt Nam, có thể chọn những storefront được cho phép theo chiến lược phân phối, nhưng backend, luật về dữ liệu/công cụ, bản dịch và support phải tương ứng. Chọn “all countries” để quảng bá rộng không thay việc tuân thủ những địa phương có yêu cầu riêng.

### 13.3. Đơn vị giá và price points

Giá trên App Store theo price tiers/price points, country/region, currency và thuế/pháp lý liên quan. Không hardcode “$9.99 ở mọi vùng” trong description. Hỗ trợ sales/legal quyết định free/paid/pricing changes theo khả năng chỉnh giá và thỏa thuận/thuế hiện hành.

### 13.4. Miễn phí không đồng nghĩa không có in-app purchase

App có thể miễn phí download nhưng bán subscription/IAP trong ứng dụng; App Store product page/metadata/privacy và review cần thể hiện rõ functionality/payment terms. Không gắn “100% free” trong ảnh nếu core business feature đòi trả tiền; Apple có các quy tắc IAP cho digital goods/features cần kiểm theo mô hình cụ thể.

### 13.5. Agreements, banking và tax

Nếu kiếm tiền từ paid app/IAP, team có thể cần active agreements, banking/tax details phù hợp Apple account và khu vực. Reviewer metadata không nên đưa thông tin ngân hàng vào release note/description; quyền Finance riêng và approval.

### 13.6. Availability và compliance theo vùng

Khu vực như EU/EEA, Hàn Quốc, Việt Nam, Trung Quốc hoặc nơi có regulated products có thể có yêu cầu bổ sung với **trader status, age rating, licensing, contact information hoặc service eligibility**. Cần kiểm App Store Connect hiện hành và pháp lý ứng dụng thực; đừng suy chỉ từ quốc gia đăng ký doanh nghiệp.

### 13.7. Gỡ khỏi sale khác việc xóa app khỏi thiết bị

Nếu ngừng availability ở một số storefront, app có thể không còn được tải mới, nhưng **người dùng đã cài** có thể vẫn chạy bản đang ở máy; backend/offline records và nhu cầu hỗ trợ không tự biến mất. Không dùng “Remove from Sale” như thao tác xóa bản 1.9.0 khỏi tất cả devices.

### 13.8. Pre-order và release controls

Pre-order có thể sử dụng ở các region/điều kiện được Apple hỗ trợ, khác trạng thái app approved/live. Ngày launch cần thống nhất metadata, support và backend; **pre-order không là kênh TestFlight** và không cấp quyền truy cập beta cho bất kỳ account nào.

### 13.9. Bảng review lãnh thổ

| Câu hỏi | Owner |
| --- | --- |
| Countries/storefronts nào được phép? | Product/Legal |
| Giá theo từng khu vực? | Finance/Product |
| Nội dung/quyền dịch vụ hợp pháp? | Legal/Compliance |
| Ngôn ngữ và support tương ứng? | Localization/Support |
| App có backend/service coverage? | Backend/SRE |
| Có cần trader/business disclosures? | Legal/Account Holder |
| Có user cũ bị loại sau thay đổi? | Customer Success |

### 13.10. Điểm dừng

Không submit version vào storefront chưa có quyền cung cấp dịch vụ, chưa có customer support hợp lệ hoặc chưa đáp khu vực compliance. Bản binary chính xác không thay business/legal review.

## 14. Export compliance, content rights và khai báo theo khu vực

### 14.1. Mã hóa HTTPS cũng cần đánh giá theo câu hỏi export

Apple có **export compliance questionnaire** cho apps sử dụng, truy cập hoặc tích hợp encryption. Đây không có nghĩa mọi app sử dụng TLS đều phải nộp giấy phép mã hóa: việc cần documentation hay được miễn tùy loại crypto, nguồn implement, vùng phân phối và hướng dẫn Apple/law. Không chọn `No encryption` chỉ vì developer “không tự viết AES” nếu SDK dùng crypto.

### 14.2. Câu hỏi cần phân loại

~~~text
Does the app use cryptographic functions?
Only Apple's platform-provided encryption or also third-party?
Standard industry algorithms or proprietary/unpublished methods?
Uses encryption for auth/network/storage/media?
Which countries/regions and documents may be applicable?
Who owns the export classification decision?
~~~

Ví dụ Field Inspection dùng HTTPS, Keychain và có thể dùng custom SQLCipher/crypto SDK; legal/security cần đánh giá đúng đường, không chọn exemption bằng mẹo để khỏi phải điền form.

### 14.3. `ITSAppUsesNonExemptEncryption`

Trong `Info.plist` có key dùng thông báo app có dùng encryption không được miễn, hỗ trợ giảm việc trả lời lại export questions nếu khai báo đúng. **Không** chỉ chèn giá trị false vào plist để bypass compliance khi thực tế app dùng crypto cần khai.

~~~xml
<!-- Example only: value must be verified with current export rules. -->
<key>ITSAppUsesNonExemptEncryption</key>
<false/>
~~~

Fragment trên **không phải** kết luận dành cho ứng dụng Field Inspection; phải xét SDK/crypto và hướng dẫn export hiện hành trước khi dùng.

### 14.4. Content rights và regulated app

Ảnh/tài liệu/định vị từ bên thứ ba cần quyền sử dụng; với ứng dụng y tế, tài chính, cờ bạc, thu thập dữ liệu trẻ em hoặc nội dung chuyên biệt, có thể có hồ sơ regulatory/approval khác. App Store Connect có những khai báo bổ sung theo app/region; đừng dùng một template “Yes/No” chung cho mọi app.

### 14.5. Digital Services Act và trader status

Khi phân phối vào EU theo quy định áp dụng, nhà phát triển có thể phải xác nhận **trader status** và thông tin pháp lý được Apple yêu cầu hiển thị. Không nhầm tên công ty trong description với hồ sơ pháp lý DSA; phối hợp Account Holder/Legal và không đưa address/phone cá nhân không được phép vào ticket công khai.

### 14.6. Age rating theo Việt Nam và các khu vực

Age rating có thể có biến thể region-specific. Đọc questionnaire/labels hiện hành và đặc điểm thị trường mục tiêu; không đơn giản copy rating từ Android Play Console hoặc bản iOS 1.8.0 khi tính năng user content đã thay.

### 14.7. Lưu chứng cứ theo chính sách

Ghi quyết định crypto/exemption, người duyệt, sources, screenshot màn hình Connect **đã redacted**, version/build và ngày. Không đính kèm secret/key/export license cá nhân vào thư mục marketing không có quyền.

### 14.8. Bản phát hành chưa review compliance

Một build processed thành công có thể vẫn thiếu export compliance hoặc tài liệu khai theo khu vực và chưa thể đi tiếp TestFlight/review. Đây là vấn đề **compliance/metadata**, không tự sửa bằng việc upload lại cùng source với build number mới.

## 15. In-App Purchases, subscriptions và tính nhất quán metadata

### 15.1. Khi nào cần để ý?

Nếu app bán chức năng số, subscription, consumables hoặc quyền sử dụng, App Store Connect có **In-App Purchases/subscription groups** và các submissions riêng; thông tin sản phẩm, giá, locale và review phải nhất quán với paywall trong binary. Mua dịch vụ vật lý/công việc doanh nghiệp có thể thuộc luồng thanh toán khác theo guideline; cần review pháp lý/StoreKit.

### 15.2. App SKU không phải IAP Product ID

`FI-IOS-001` định danh app record nội bộ, khác `com.example.fieldinspection.premium.monthly` là ví dụ Product ID IAP. Khi đổi price/locale của một IAP, không đổi app Bundle ID; một IAP có vòng đời review/availability riêng.

### 15.3. Metadata marketing và paywall

Nếu listing ghi “tạo phiếu không giới hạn” nhưng paywall cần subscription sau ba phiếu, đây là claim gây hiểu nhầm. Công bố điều kiện theo guideline, thử restoration/entitlement và **không nhập thông tin payment thật vào review notes**.

### 15.4. Test reviewers cần truy cập được

Nếu tính năng nằm sau paid entitlement hoặc role admin, cung cấp đường kiểm hợp lệ: sandbox/test account, cấu hình entitlement và reviewer instructions, không chia sẻ production customer account. Nếu có IAP trong submission phải kiểm item/offer liên quan đã được duyệt/được nộp theo đúng workflow.

### 15.5. Kết quả App Review nhiều items

Một submission có app version kèm IAP/events/asset packs có thể phải chờ **các items liên quan** được review đủ theo Apple. Không nói “app đã được approved” chỉ vì một item riêng có status Accepted.

### 15.6. Gia hạn/dừng entitlement

Người dùng app 1.8.0 vẫn có subscriptions; bản 1.9.0 không được tự ngắt quyền hợp lệ do đổi Build ID. Server/StoreKit 2 cần xử lý entitlement/transaction theo contract; thông tin “What's New” không thay backend purchase verification.

### 15.7. Nhánh không có monetization

Nếu Field Inspection dùng internal enterprise accounts và **không bán IAP**, ghi **Not applicable** có căn cứ thay vì tạo IAP test thừa. Vẫn cần kiểm pricing/availability và hướng dẫn Apple liên quan private/Custom Apps/Unlisted Apps nếu distribution không dành cho công chúng.

### 15.8. Giới hạn bài học

Các chi tiết receipt validation, App Store Server Notifications V2, sandbox transactions và offer eligibility là chủ đề StoreKit/billing chuyên sâu. Trong bài này mục tiêu là **biết IAP liên hệ tới app metadata/review**, không tự triển khai payment backend chỉ từ một checklist.

## 16. Chọn mô hình phân phối phù hợp với đối tượng người dùng

### 16.1. Public App Store

Phù hợp khi muốn app discoverable/có mặt trên storefront theo availability. Phải có product page và đầy đủ thông tin App Review/Store policy. App chỉ dùng cho nhân viên nội bộ không tự mặc định nên public.

### 16.2. Unlisted distribution

Apple có mô hình **unlisted app** không xuất hiện trong tìm kiếm như app public nhưng truy cập bằng direct link theo điều kiện. Không nhầm unlisted với ứng dụng riêng chỉ một tổ chức được dùng: ai có link và đủ điều kiện có thể truy cập, nên auth/server tenancy vẫn cần bảo vệ.

### 16.3. Custom Apps qua Apple Business Manager

Ứng dụng B2B cho tổ chức cụ thể có thể dùng **Custom Apps** và App Store Connect/Apple Business Manager theo điều kiện phù hợp. Khác với TestFlight và không có nghĩa bỏ qua App Review. Kiểm yêu cầu Organization ID/khách hàng và vai trò phân phối.

### 16.4. Internal enterprise distribution

Các đội có Apple Developer Enterprise Program hoặc MDM/internal channels có quy tắc riêng, không tự đồng nhất với public App Store Connect. Không dùng enterprise signing cho khách hàng bên ngoài nếu không phù hợp chính sách. Khi cần app cho kỹ thuật viên, đánh giá user population, legal/account ownership, support và method thực.

### 16.5. TestFlight không thay đường phân phối lâu dài

TestFlight builds chỉ dành cho beta, thời gian khả dụng hữu hạn; không dùng TestFlight làm hệ thống production thường trực cho khách hàng chỉ để tránh điền App Store metadata. Sau khi 90 ngày hết hiệu lực, người dùng còn bản beta có thể không dùng tiếp được.

### 16.6. Phân phối khác vẫn cần bảo vệ data

App public, unlisted hay custom đều có thể chứa Room-equivalent persistence như SwiftData/Core Data, Keychain và offline outbox; khác kênh distribution không cho phép xóa draft khi chuyển kênh hoặc login. Test upgrade/migration theo phương thức phát hành thực.

### 16.7. Ma trận chọn kênh

| Đối tượng | Phương án cần nghiên cứu | Câu hỏi |
| --- | --- | --- |
| Người dùng đại chúng | Public App Store | Locale, prices, regions |
| Khách mời có link | Unlisted | Bảo mật server account |
| Doanh nghiệp cụ thể | Custom Apps | ABM organization access |
| Nhân viên nội bộ | MDM/internal options | Program entitlement/policy |
| QA trước release | TestFlight | Beta groups and expiration |

Không đưa ra lời hứa “sẽ được Apple chấp thuận” khi chưa có review chính thức.

## 17. Version và build: mapping App Store Connect với Xcode

### 17.1. Ba khái niệm

| Tên | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `PRODUCT_BUNDLE_IDENTIFIER` / `CFBundleIdentifier` | `com.example.fieldinspection.ios` | App identity |
| `MARKETING_VERSION` / `CFBundleShortVersionString` | `1.9.0` | App Store version |
| `CURRENT_PROJECT_VERSION` / `CFBundleVersion` | `19003` | Build string phân biệt các bản upload |

Không nhầm **App Store Connect Apple ID** với Bundle ID, hoặc `build 19003` với phiên bản marketing 1.9.0.

### 17.2. App Store version record

Trong Connect, **Create New Version** tạo nháp mới cho platform đang có app record, với version number tăng theo Apple rules. Metadata của bản trước có thể được copy sang bản mới, **không có nghĩa đúng với chức năng mới**. Phải rà lại description, images, permissions/privacy, What's New và support URLs.

### 17.3. Build string

Khi upload một archive cùng marketing version sau khi sửa bug, cần **tăng build string** đủ để Connect nhận biết build mới theo điều kiện upload. Ví dụ 1.9.0 (19001) → 1.9.0 (19002) → 1.9.0 (19003). Không giữ build number rồi upload file khác và cho rằng Apple sẽ tự thay bản cũ.

### 17.4. Xcode Build Settings

~~~text
Release target:
  PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldinspection.ios
  MARKETING_VERSION = 1.9.0
  CURRENT_PROJECT_VERSION = 19003
  CODE_SIGN_STYLE = Automatic or Manual (approved)
  DEVELOPMENT_TEAM = approved Apple Developer Team ID
~~~

Đây là record minh họa, không phải cấu hình production thực. Signing, entitlements và deployment target phải phù hợp App ID/profile/SDK hiện hành. **Không** in private signing key/cert password trong release logs.

### 17.5. Info.plist generation

Xcode có thể tạo `Info.plist` từ build settings; không luôn có file `Info.plist` viết tay trong repo. Có thể dùng placeholders `$(PRODUCT_BUNDLE_IDENTIFIER)`/`$(MARKETING_VERSION)`/`$(CURRENT_PROJECT_VERSION)` trong Info.plist được xử lý bởi build settings. Khi xác minh, đọc **Info.plist của archive đã ký**, không suy từ template.

### 17.6. Ví dụ plist fragment

~~~xml
<!-- Simplified build-setting-based Info.plist fragment -->
<key>CFBundleIdentifier</key>
<string>$(PRODUCT_BUNDLE_IDENTIFIER)</string>
<key>CFBundleShortVersionString</key>
<string>$(MARKETING_VERSION)</string>
<key>CFBundleVersion</key>
<string>$(CURRENT_PROJECT_VERSION)</string>
~~~

Các khóa/placeholder có thể do Xcode quản lý tự động. Không copy vào file binary đã ký hoặc sửa plist trong IPA sau archive/signing — điều đó có thể phá chữ ký code.

### 17.7. Build vs version selection

Trong Connect, build phải được upload, xử lý thành công, tương thích platform/version và **được liên kết/chọn cho version** trước submit. TestFlight build 19003 được nhóm beta chạy không tự là build đang chuẩn bị review nếu App Store version đang chọn 19002.

### 17.8. Build phụ, extensions và entitlements

Notification service extension, widgets/App Clips (nếu có) có bundle IDs/signing capabilities riêng theo quy tắc Apple. App record identity chính cần khớp target chính; binary còn phải chứa entitlements tương ứng App Groups, Push Notifications, Associated Domains, Keychain sharing. Metadata product page không tự cấp entitlements.

### 17.9. Phân biệt version với backend schema

`1.9.0` không tự bằng SwiftData model v4 hoặc API v2. Khi iOS app cũ offline lâu ngày reconnect, backend phải hỗ trợ format/tenancy theo support window, không chỉ so string `"1.9.0"` rồi ngắt mọi client cũ. Hệ thống version là danh tính binary, không thay protocol migration.

### 17.10. Kiểm runtime/App Store mapping

~~~swift
import Foundation

struct AppBuildIdentity {
    let bundleIdentifier: String
    let shortVersion: String
    let buildString: String

    static func current() -> AppBuildIdentity {
        let bundle = Bundle.main
        return AppBuildIdentity(
            bundleIdentifier: bundle.bundleIdentifier ?? "UNKNOWN",
            shortVersion: (bundle.object(
                forInfoDictionaryKey: "CFBundleShortVersionString"
            ) as? String) ?? "UNKNOWN",
            buildString: (bundle.object(
                forInfoDictionaryKey: "CFBundleVersion"
            ) as? String) ?? "UNKNOWN"
        )
    }
}
~~~

Đây là code **đọc metadata của app đang chạy**, không tự xác minh Connect record/Apple review status. Tên Bundle ID/version/build là thông tin release không nên thay đổi bằng remote config.

## 18. Upload build và xử lý trong App Store Connect

### 18.1. Chuỗi chuẩn bị

1. Xcode project có đúng target Bundle ID, deployment target, capabilities và signing.
2. Chạy unit/integration/device tests trên release-like build.
3. Set marketing version và build string chưa dùng theo quy tắc Apple.
4. Archive với scheme/configuration của release.
5. Verify archive Info.plist, entitlements, code signing và dSYM.
6. Upload qua Xcode Organizer hoặc công cụ Apple hỗ trợ (Transporter/CI API tùy workflow).
7. Chờ Apple processing/validation, xử lý export compliance và yêu cầu liên quan.
8. Chọn đúng processed build trong TestFlight hoặc App Store version submission.

### 18.2. Upload thành công chưa là “Ready for Sale”

Một archive upload có thể còn `Processing`, `Invalid Binary` hoặc `Missing Compliance`, chưa có available build để chọn. App Store version cũng có thể chưa đầy đủ metadata hoặc App Review info. Cần ghi trạng thái từng tầng thay vì “đã lên store”.

### 18.3. Tính duy nhất của build

Apple phân biệt app builds qua **Bundle ID + version number + build string** theo tài liệu. Nếu build 19003 bị lỗi nội dung và đã upload, tăng build string cho artifact sửa (ví dụ 19004) thay vì overwrite build cũ cùng danh tính. Release ledger phải ánh xạ build ID với source commit/hash để review không chọn nhầm.

### 18.4. Code signing và matching team

Provisioning/signing xác định ai được phân phối binary trong Apple ecosystem. App Store Connect metadata không sửa được lỗi code signing/entitlements của IPA; xử lý ở Apple Developer/Xcode/CI rồi upload archive mới. Không đưa private .p12 signing material vào App Store product assets/tickets.

### 18.5. TestFlight và App Store build selection

Một build có thể dùng beta TestFlight và nếu đủ điều kiện được chọn cho submission. Nhưng việc external beta review hoàn tất **không tự** khiến bản đó đã được App Store production review/approve. Chọn build có evidence đã test đúng user journeys, không chọn dựa “build number cao nhất”.

### 18.6. Dữ liệu tồn tại trong phiên bản cũ

Bản 1.8.0 chứa SwiftData/Core Data store, photos, Keychain session và 200 pending outbox. Build 1.9.0 **phải test upgrade-in-place** trên thiết bị có dữ liệu từ bản cũ, không chỉ install mới qua TestFlight hoặc Xcode run trên simulator sạch. Signed build valid không bảo đảm migration valid.

### 18.7. dSYM và crash diagnostics

Giữ Xcode archive, dSYM UUID, app/build ID, release commit và crash symbol files phù hợp. Khi build 19003 có crash và chỉ còn dSYM 19002, không tự coi stack đã symbolicate chính xác. App Store Connect có crash/analytics data nhưng sampling, delay và privacy giới hạn; cần nhiều nguồn evidence.

### 18.8. Mẫu build record

~~~yaml
# Synthetic artifact provenance.
appRecordAppleId: "CONNECT_GENERATED_ID"
bundleId: "com.example.fieldinspection.ios"
platform: "iOS"
appStoreVersion: "1.9.0"
buildString: "19003"
gitRevision: "RECORD_ACTUAL"
archiveChecksum: "COMPUTE_ACTUAL"
signingTeamId: "VERIFY_ACTUAL"
entitlements: "REVIEWED_LINK"
testflightGroups: ["internal-fi-qa"]
appStoreSelected: false
reviewSubmitted: false
deviceUpgradeFrom1800: "NOT_RUN"
~~~

### 18.9. Không cài bằng chứng giả

Build `19003` trong bài là placeholder; chưa có archive ký hoặc Apple processing. Một table “Build processed” do người viết tự ghi không thay kết quả thật trong Connect và thiết bị. Khi thực hành cần account/binary phù hợp và quyền được Apple/đội release cấp.

## 19. TestFlight: quản lý thử nghiệm trước App Store

### 19.1. Mục đích

TestFlight phân phối beta builds cho nhóm nội bộ hoặc external testers, thu feedback, sessions/crashes và hỗ trợ xử lý sự cố trước App Review production. Nó không phải product page public và không có nghĩa một build đã được duyệt bán trên App Store.

### 19.2. Test information khác App Store description

TestFlight có thể yêu cầu **Beta App Description**, **What to Test**, contact/feedback email và thông tin review beta liên quan. `What to Test` cần ghi nhiệm vụ cụ thể: tạo phiếu offline, đính kèm ảnh, reconnect, VoiceOver form; không copy toàn bộ marketing description rồi coi testers đã biết kiểm gì.

### 19.3. Internal và external

Theo Apple Help hiện hành, TestFlight hỗ trợ tối đa **100 internal testers** là App Store Connect users có quyền phù hợp và tối đa **10.000 external testers**. External builds có thể cần **Beta App Review**; không giả cứ thêm email là tester cài được lập tức. Quyền mời/nhóm, account và build eligibility cần được kiểm.

### 19.4. Build expiration

TestFlight build có thể thử **tối đa 90 ngày** kể từ khi upload, sau đó hết hạn. Do vậy không thể dùng TestFlight như kênh production lâu dài cho nhân viên và không hứa beta users có quyền chạy ứng dụng vô thời hạn.

### 19.5. Nhóm QA nên test đúng cohort

| Group | Focus |
| --- | --- |
| `fi-internal-smoke` | Build processing, startup, auth, major flows |
| `fi-upgrade-legacy` | 1.8.0→1.9.0 với SwiftData/Core Data từ bản cũ |
| `fi-accessibility` | VoiceOver/Dynamic Type/iPad |
| `fi-offline-and-retry` | 200 pending/low network/server reconciliation |
| `fi-external-pilot` | User journey và support feedback authorized |

Names synthetic, không tạo groups thực. Không chia sẻ internal-only access token hoặc user PII cho external testers.

### 19.6. TestFlight không chứng minh App Store listing

Beta description/screenshots có thể khác production product page. Một build được TestFlight testers cài thành công **không** chứng minh App Store screenshots đúng kích thước, metadata localization đủ, App Privacy đầy đủ hoặc version đã App Review approved.

### 19.7. TestFlight và app đã cài

Nếu tester cài TestFlight build đè App Store app cùng Bundle ID và signing/distribution model tương thích, data có thể được giữ theo hệ thống iOS, nhưng test path phải ghi rõ version/build/source. Không hướng dẫn xóa ứng dụng để đổi TestFlight khi cần kiểm migration 200 pending.

### 19.8. Feedback và dữ liệu riêng tư

TestFlight feedback có thể chứa screenshots, diagnostics và thông tin người thử. Chỉ cho tester dùng synthetic data, hướng dẫn không gửi token, GPS/ảnh khách hàng thật và quản lý retention/roles. Không copy raw crash reports vào marketing product page.

### 19.9. Exit criteria beta

~~~text
Selected processed build and expiration recorded.
Internal/external groups and permissions verified.
Beta review approval checked where needed.
Correct What to Test and safe test accounts supplied.
Upgrade-in-place, offline and privacy test results linked.
No open critical crash/data loss/account isolation bugs.
App Store product metadata separately ready for review.
~~~

## 20. App Review Information: để reviewer có thể kiểm được app

### 20.1. App Review không thể tự tạo dữ liệu nghiệp vụ nội bộ

Nếu Field Inspection yêu cầu đăng nhập doanh nghiệp, VPN, tenant, quyền role, camera hoặc dữ liệu phiếu, Apple reviewer có thể không truy cập được khi thiếu hướng dẫn. App Review information là nơi cung cấp contact và **demo login/test path**; thông tin này khác description marketing và không hiển thị công khai trên store.

### 20.2. Những trường quan trọng

Theo Apple *Platform version information*, App Review information gồm liên hệ với **name/email/phone**, reviewer notes, sign-in details nếu cần và metadata khác tùy app. Notes nên nêu cách đi tới tính năng chính, phần cứng đặc biệt, feature flags, test content và các hạn chế cần biết.

### 20.3. Demo account phải hữu dụng

Tài khoản reviewer nên có quyền cần để thử core flows, dữ liệu synthetic, không hết hạn giữa quá trình review, không yêu cầu MFA qua điện thoại nhân viên hoặc email công ty đóng. Tránh cấp production admin account có dữ liệu thật; có thể cung cấp test environment phân quyền hẹp và backend stable theo policy.

### 20.4. Khi app đòi OTP hoặc SSO

Hãy chuẩn bị cơ chế reviewer truy cập được theo hướng dẫn Apple, chẳng hạn test tenant/demo login hoặc hướng dẫn rõ dịch vụ SSO được Apple cho phép. Không ghi OTP tĩnh cho tài khoản production hoặc gửi refresh token thật vào notes.

### 20.5. Thử offline-first

~~~text
Review scenario (synthetic):
1. Sign in with the reviewer demo account.
2. Open Sample Inspection INSP-0204.
3. Turn off network connectivity.
4. Edit pressure 120 kPa and save local draft.
5. Observe "Saved on device / Pending sync".
6. Reconnect and allow authorized sync.
7. Verify accepted server state; no duplicates.
~~~

Đây là lộ trình đề xuất cho reviewer nếu app cho phép/thiết bị hỗ trợ; không chắc Apple sẽ thực hiện đầy đủ. QA nội bộ vẫn phải tự test và cung cấp evidence.

### 20.6. Contact cho review

Sử dụng email/phone kênh công việc thực, có người trực nhận phản hồi trong thời gian review; không đưa số cá nhân của khách hàng, địa chỉ nhà hoặc mailbox không ai theo dõi. Nếu app đang sau giờ làm việc, team cần escalation/coverage để Apple hỏi thêm.

### 20.7. Notes không thay phần compliance

Một dòng “This app uses encryption for security” trong reviewer notes không thay export compliance declaration. Notes “we do not track” không thay App Privacy/ATT. Các trường liên quan phải được điền đúng nơi và test trên binary.

### 20.8. Hạn chế dùng tài khoản thật

Reviewer account phải có **synthetic content**, scopes được giới hạn; backend vẫn kiểm authZ. Không cấp quyền đọc chéo tenants U7/U8 để “Apple tiện kiểm”; một reviewer có quyền ít hơn production admin nhưng đủ để đi qua app được duyệt.

### 20.9. Nếu app cần phần cứng

Ứng dụng điều khiển BLE/NFC/thiết bị đặc biệt cần chuẩn bị hướng dẫn, demo video/flow, test fixtures và cách reviewer trải nghiệm theo guideline hiện hành. Không dựng screenshot giả thiết bị đã kết nối nếu app không thể thực hiện trong điều kiện bình thường.

### 20.10. Trước khi submit

**QA không được xem notes là “đã test thay Apple”.** Nội dung reviewer notes là hỗ trợ xét duyệt; internal test phải được hoàn thành trên build/entitlements/backend thực, đặc biệt login và dữ liệu offline.

## 21. App Review: chuẩn bị submission và xử lý trạng thái

### 21.1. Submit không chỉ là nhấn Save

Apple phân biệt hành động **lưu metadata**, **chọn build**, **Add for Review** và **Submit for Review**. Theo App Store Connect Help hiện hành, có thể đưa app version vào draft submission, kiểm các items liên quan, sau đó mới **Submit for Review**. Việc app chuyển `Ready for Review` chưa có nghĩa submission đã được gửi/Apple đã bắt đầu xem xét.

### 21.2. Quy trình từng bước

1. Kiểm app record đúng Bundle ID/platform/owner.
2. Tạo version 1.9.0 nếu đang cập nhật, rà metadata từ version trước.
3. Điền đủ name/category/age rating, privacy, price/availability, localizations, screenshots và version information.
4. Chọn processed build **19003** đã được kiểm QA.
5. Cung cấp export compliance, content rights, App Review contact, demo account/notes.
6. Chọn các IAP/in-app events hoặc items cần submit cùng nếu áp dụng.
7. Chọn Add for Review, kiểm draft submission.
8. Thực hiện Submit for Review qua role được phép.
9. Theo dõi App Review/status/message và phản hồi đúng kênh.

### 21.3. Một submission có nhiều items

Apple hỗ trợ submission bao gồm app version và items liên quan (IAP, events, custom product pages, asset packs…) theo quy định. **Mỗi item phải đáp yêu cầu review phù hợp**; không nói app live chỉ vì item IAP đã Accepted. Không tự ghép items hai platforms vào một submission khi Apple yêu cầu riêng.

### 21.4. Metadata Rejected

Trường hợp thông tin trang sản phẩm, ảnh, quyền nội dung, privacy declarations hoặc claims không hợp lệ nhưng binary có thể không phải nguyên nhân chính. Đọc App Review message **cụ thể**, sửa metadata đúng phần bị từ chối và gửi lại theo trạng thái/flow Apple cho phép. Không upload 10 archives mới để chữa một mô tả sai.

### 21.5. Binary/app Rejected

Nếu app crash, reviewer không login được, thiếu entitlement/purpose string, không đáp guideline hoặc chức năng không hoạt động, cần sửa **build hoặc backend** như nguyên nhân; build number/version cần tăng khi upload binary mới theo quy tắc Apple. Reviewer Notes giúp giải thích điều kiện nhưng không biến binary lỗi thành hợp lệ.

### 21.6. App Review Communication

Phản hồi ngắn, có bằng chứng, nêu vị trí tính năng/test credentials được bảo vệ và build/version. Tránh tranh cãi hoặc đổ lỗi Apple khi chưa hiểu issue, không đính kèm raw user DB/Keychain dumps. Nếu guideline liên quan privacy/legal, có người có thẩm quyền review.

### 21.7. Thời gian review không phải SLA cứng

Thời gian duyệt phụ thuộc tình huống và khối lượng Apple, có thể cần thêm thông tin. Không hứa với đối tác “phiên bản sẽ live đúng 09:00” chỉ vì submit hôm trước; phân biệt **submission time**, **approval time**, **release chosen schedule**, **storefront propagation**.

### 21.8. Account changes và role

Submission theo Apple Help yêu cầu role phù hợp như Account Holder/Admin/App Manager; người chỉ có quyền chỉnh ảnh/metadata không mặc định được submit. Thiếu quyền là **IAM blocker**, không phải lý do chia sẻ tài khoản chủ sở hữu.

### 21.9. Khi cần rút submission

Có các hành động remove/reject developer/withdraw tùy trạng thái; thao tác được phép và effect khác nhau. Trước khi rút, đối chiếu version/build, IAP items và hậu quả deadline; không gọi một action “Cancel” theo hướng dẫn cũ mà chưa xem status hiện hành.

### 21.10. Dấu mốc nên lưu

~~~text
Version metadata complete
  -> Build 19003 selected
  -> App Review demo available
  -> Compliance answers verified
  -> Draft submission created
  -> Submitted for Review
  -> In Review / Need Information / Rejected / Approved
  -> Release execution by chosen method
  -> Actual storefront verification
~~~

Đây là checklist hướng dẫn, **không** là danh sách exhaustive của mọi App Store Connect statuses.

## 22. Release controls: manual, automatic, scheduled và phased

### 22.1. Apple duyệt ≠ tự động đến mọi người dùng

App Store Connect có **manual release**, **automatic release** và **automatic no earlier than** theo lựa chọn, kèm các quyền điều khiển/availability. Khi bản được approve có thể chờ `Pending Developer Release` nếu chọn manual; khi release xong bản chuyển sang tình trạng phân phối theo hệ thống Apple. Luôn kiểm actual status trên Connect.

### 22.2. Manual release

Phù hợp khi muốn phối hợp backend migration, support và business launch. Cần người có quyền chủ động release **sau approval**. Không nói “đã phát hành” lúc mới được Apple duyệt và còn đang chờ manual release.

### 22.3. Automatic và no earlier than

Automatic thường phát hành sau approval theo policy; no earlier than hỗ trợ điều kiện mốc ngày khi Apple và settings cho phép. Không coi một ngày đặt trước là bảo đảm absolute launch time ở mọi storefront; review và propagation vẫn có thể ảnh hưởng.

### 22.4. Phased release của iOS

Theo Apple Help hiện hành, phased release cho **bản cập nhật iOS** triển khai tự động theo tỷ lệ nhóm eligible có **automatic updates enabled** trong bảy ngày:

| Ngày phased release | Tỷ lệ eligible auto-update users |
| --- | ---: |
| 1 | 1% |
| 2 | 2% |
| 3 | 5% |
| 4 | 10% |
| 5 | 20% |
| 6 | 50% |
| 7 | 100% |

Điểm rất quan trọng: **người dùng vẫn có thể tải/cập nhật thủ công từ App Store bất kỳ lúc nào**, kể cả khi phased release mới 1%. Đây không phải “hard cap chỉ 1% users có thể tiếp cận binary”.

### 22.5. Pause phased release

Apple Help hiện hành cho biết có thể pause phased release **tối đa 30 ngày** trong bối cảnh áp dụng, và việc pause không gỡ binary đã cài. Phải ghi actual version, affected cohorts và lý do. Không hứa pause đã “rollback” người dùng 1.9.0 về 1.8.0.

### 22.6. Không downgrade trực tiếp bằng App Store

Apple hướng dẫn không thể **revert App Store về version trước** như thao tác thông thường sau khi phát bản có vấn đề. Cần **tạo và nộp version mới** với fix/rollback logic ở code, đồng thời tương thích dữ liệu đã migrate. Điều này đặc biệt quan trọng nếu SwiftData/Core Data store v4 không thể mở bởi binary 1.8.0.

### 22.7. Version rollout và backend

Một người có app 1.8.0 offline 30 ngày vẫn có thể reconnect sau khi 1.9.0 đã live. Backend phải giữ API v1/capabilities cần thiết trong support window và idempotency; không release server schema v2 phá tất cả app cũ ngay ngày Apple approve.

### 22.8. Go/No-Go trước nhấn Release

~~~text
Identity and version/build checked.
Actual processed build matches approved QA.
Required metadata, privacy, compliance all verified.
Review approved and correct release setting selected.
Pricing/territory/locale availability reviewed.
Backend feature flags and old-client support ready.
Existing user migration with offline drafts tested.
Support comms, monitoring and escalation owners assigned.
No unresolved critical data/security issue.
~~~

### 22.9. Sau khi nhấn Release

Theo dõi status trong Connect và **product page của storefront mục tiêu** bằng điều kiện phù hợp; check install/build version trên authorized device, không khẳng định toàn bộ users auto-updated trong vài phút. Một số fields có propagation delay và không phải mọi user online.

### 22.10. Mẫu báo cáo chính xác

~~~text
App: Field Inspection (synthetic)
App Store version: 1.9.0; selected build 19003
Review: APPROVED / evidence pending
Release method: MANUAL / to be verified
Storefront availability: VI and EN markets / to verify
Phased rollout: planned, not yet started
Installed versions: unknown until analytics shows evidence
User data migration: NOT_RUN until tested
Status: NOT_RELEASED
~~~

Không điền “Live” khi chỉ có email approval hoặc build processed.

## 23. Quản trị thay đổi metadata, API và phân quyền

### 23.1. Một người sửa nhầm metadata có thể ảnh hưởng nhiều thị trường

Đổi primary language, Name, price/availability, screenshots hoặc privacy answer có thể hiện ở nhiều storefront/locales. Cần **change owner, approver, preview, diff/rollback plan và time window** ngay cả khi UI có nút Save tiện lợi.

### 23.2. App Store Connect API

Apple cung cấp **App Store Connect API** cho một số app info, metadata, builds, TestFlight, analytics và submissions. Khả năng hỗ trợ từng field thay đổi; không mặc định UI nào cũng có endpoint public hoặc mọi API writes đều được chấp nhận ở mọi app status. Đọc schema/permissions chính thức khi tạo automation.

### 23.3. API keys khác signing keys

App Store Connect API key/issuer/key ID dùng xác thực API calls; khác iOS distribution signing private key và khác App Store Server API/StoreKit keys. Lộ token/`.p8` cho Connect API có thể gây đọc/sửa dữ liệu theo role, phải quản lý vault/JIT/scoped access/audit.

### 23.4. Không push metadata từ untrusted PR

Untrusted branch có thể thay description, screenshot URLs, prices hoặc privacy answers nếu CI chạy API write jobs với quyền rộng. Chỉ protected release job đã review mới có quyền cập nhật Connect; PR jobs dùng **read-only lint/diff/test** và không thấy API private keys.

### 23.5. Idempotency và diff

Automation nên đọc state có quyền, so desired metadata theo app ID/platform/version/locale/field, tạo diff để người duyệt, rồi update supported fields. Không thực hiện “PUT mọi field bằng giá trị rỗng nếu chưa có trong CSV” vì có thể xóa localizations/URLs/live privacy info.

### 23.6. Các phiên bản concurrent

Nếu Marketing sửa description trong Connect cùng lúc CI automation publish, có thể ghi đè nhau. Cần owner cho từng field, locking/change window hoặc optimistic verification, audit trạng thái before/after; không chạy script lặp vô hạn để “đè cho thắng”.

### 23.7. Read-only metadata inventory mẫu

~~~json
{
  "appRecordId": "PLACEHOLDER_APPLE_APP_ID",
  "platform": "IOS",
  "version": "1.9.0",
  "selectedBuild": "19003",
  "locales": ["vi", "en-US"],
  "fieldsToAudit": [
    "name",
    "subtitle",
    "description",
    "keywords",
    "whatsNew",
    "supportUrl",
    "screenshots",
    "privacy"
  ],
  "mode": "DRY_RUN_ONLY"
}
~~~

JSON trên là **mẫu inventory tự định nghĩa, không phải request schema App Store Connect API**. Không gửi nguyên JSON này tới endpoint Apple rồi giả đã cập nhật dữ liệu.

### 23.8. Audit trail

Ghi who/when/why, exact app/version/locale/field, old/new value hash hoặc redacted diff, approval, status change, review result và evidence link. Không log credentials/reviewer demo passwords, raw API private key, customer account data.

### 23.9. Backup metadata và media

Giữ versioned metadata snapshots/asset sources trong hệ thống được kiểm soát. Nếu cần revert promotional text hoặc support URL (trường editable), có evidence trước đó; nếu field cần new version/review, **không thể giả restore bằng một API call trực tiếp**.

### 23.10. Handover quyền

Khi nhân viên rời nhóm, revoke App Store Connect account/API keys theo policy, chuyển ownership và reviewer contact, kiểm quyền Admin/App Manager/Marketing; không copy Apple Account password và `.p8` qua chat để “người sau tiếp tục được”.

## 24. Khi metadata sai: triage theo nguyên nhân

### 24.1. “Không thấy app trên App Store”

Kiểm app status **Ready for Distribution** hay còn `Pending Developer Release`, country availability, Apple Account storefront, age rating/region restriction, search indexing/propagation delay và channel unlisted/custom. Không kết luận app bị reject chỉ vì tìm tên trên một điện thoại chưa vào đúng storefront.

### 24.2. “Description đã đổi nhưng ngoài store còn cũ”

Xác định field có được sửa khi current status, đã Save/Submit/Review/Publish đúng chưa; locale/Storefront/fallback khác nhau, propagation delay và app version. Không ép xóa app/đăng xuất Apple Account user production để chữa sai mô tả.

### 24.3. “Screenshot mới không xuất hiện”

Kiểm ảnh ở **Asset Library** hay thực sự placed trong Product Page Information/Media Manager, đúng device size/locale/version, reviewed/published status. Một file upload success không chứng minh ảnh được đặt vào trang live.

### 24.4. “App Review không đăng nhập được”

Kiểm reviewer demo credentials đã expire, MFA/IP/VPN/business tenant, backend status và role scopes. Tạo đường demo an toàn, không gửi production administrator password và không xóa auth server protection chỉ để qua review.

### 24.5. “Build 19003 không chọn được”

Kiểm upload/processing/invalid binary, platform, Bundle ID, version/build metadata, export compliance/required documentation, signing entitlements và quyền trong Connect. Không đoán là metadata thiếu nếu thực tế binary processing failed.

### 24.6. “App Privacy không thể publish”

Kiểm data types đã thêm và từng questionnaire chưa hoàn thành, role permissions và trạng thái app. Phân biệt **data types của live version** với thay đổi dự kiến trong future candidate; không khai bừa “No Data Collected”.

### 24.7. “Người dùng ở Việt Nam không thấy app”

Kiểm Apple Account region và **App Availability tại Việt Nam**, pháp lý/age rating/regional requirements, approval status và distribution model; không dựa đơn thuần GPS IP. Nếu app custom/unlisted, search behavior khác app public.

### 24.8. “App được approve nhưng chưa live”

Release method có thể là manual/no-earlier-than hoặc đang chờ bước chính thức, availability còn giới hạn. Verify status `Pending Developer Release` và quyền bấm Release. Không báo “đã có thể tải” nếu chưa kiểm storefront.

### 24.9. “Phased release 1% nhưng user tự update được”

Đây có thể là **hành vi đúng** vì phased release chỉ phân bổ auto-updates; người dùng có thể chủ động tải version mới từ App Store trong lúc rollout ở mức thấp. Không viết incident report gọi đây là security bypass.

### 24.10. “Ứng dụng live nhưng người dùng mất dữ liệu”

Đây là **runtime/data incident**, không được giải quyết chỉ bằng cách sửa description/What's New hoặc yêu cầu uninstall. Kiểm SwiftData/Core Data migration, Keychain, local filesystem, offline outbox, auth, OS lifecycle, dSYM/crash report; pause phased release khi cần và lên kế hoạch **roll-forward app version** bảo toàn dữ liệu.

## 25. Hậu kiểm product page, user data và quy trình bàn giao

### 25.1. Xác minh trạng thái store ngoài Connect

Sau release, kiểm **product page thực** của các storefront mục tiêu (name, subtitle, description, screenshots, pricing, age rating, privacy policy và accessibility labels nếu có). Dùng account/region test hợp lệ và ghi actual device/OS, không tự suy từ việc Connect hiển thị `Ready for Distribution` rằng mọi storefront/locale đã cập nhật ngay.

### 25.2. Install và update là hai phép thử khác nhau

App 1.9.0 có thể cài mới, login và hiện đúng screenshot, nhưng khi update từ 1.8.0 trên máy có local data lại gặp Core Data migration fail/Keychain inaccessible. Cần test **cả fresh install và in-place upgrade** từ binary thực đã phân phối.

### 25.3. Offline fixture U7

~~~text
Before update:
  U7 owns 1000 synthetic inspection records.
  200 durable outbox operations are pending while offline.
  INSP-0204 revision 7 has pressure 120 kPa.
  App version is 1.8.0, old persistence model.

During update:
  Install candidate 1.9.0 without uninstall/clear data.
  Keep device offline; don't allow worker to auto-sync yet.

After update while offline:
  Account partition remains U7.
  1000 inspection rows remain.
  All 200 pending operation IDs remain.
  INSP-0204 revision/pressure are unchanged.
  Attachments and local save survive process death.

After reconnect:
  Server accepts/reconciles idempotent operations.
  No duplicates or cross-account U7-to-U8 leakage.
~~~

### 25.4. SwiftData/Core Data migrations

Model/container revisions có cơ chế migration riêng; không copy Room SQL của Android vào iOS. Test tạo fixture bằng **build 1.8.0** rồi cập nhật 1.9.0 và mở store, không tạo DB sạch bằng code mới để giả đã kiểm version migration. Nếu schema không backward-compatible, không khuyên cài lại app 1.8.0 để “rollback”.

### 25.5. iOS Keychain sau update

Keychain accessibility và entitlements có thể ảnh hưởng token, nhất là sau reboot/restore hoặc đổi Access Group/team/capabilities. Phân biệt temporarily inaccessible/credential missing/revoked; cho user re-auth an toàn khi cần nhưng **không xóa 200 outbox commands** khi xóa session. Build/version metadata đúng không đảm bảo Keychain alias còn tương thích.

### 25.6. BGTask và push

Sau update, BackgroundTasks identifiers, App Groups, APNs entitlements/token và UserNotifications behavior có thể đổi. OS có quyền trì hoãn background work; không hứa 200 pending sẽ đồng bộ ngay chính xác sau hai phút. Test refresh foreground, pending state, notification permission và data consistency.

### 25.7. Phân biệt chỉ số marketing và reliability

App Store Connect có Analytics/Sales/ratings/reviews theo mức quyền được cấp, trong khi crash/hang/energy và backend sync metrics còn từ Xcode/MetricKit/vendor/server. Conversion giảm có thể do screenshot/price, còn crash-free sessions giảm có thể do code. **Không dùng number of impressions như bằng chứng DB migration PASS.**

### 25.8. Mẫu status hậu phát hành

~~~yaml
releaseId: "FI-IOS-1.9.0-EXAMPLE"
appStoreVersion: "1.9.0"
selectedBuild: "19003"
storefrontsVerified: ["NOT_RUN"]
localesVerified: ["NOT_RUN"]
appPrivacyVerified: false
existingUsersUpgradeTest: "NOT_RUN"
offlineOutboxIntegrity: "NOT_RUN"
crashAndHangMonitoring: "PENDING"
supportOwner: "ROLE_TO_ASSIGN"
rollbackPolicy: "ROLL_FORWARD_NEW_VERSION"
overallStatus: "NOT_VERIFIED"
~~~

Các giá trị chưa verified không được thay bằng “PASS” khi chỉ có dự đoán.

### 25.9. Bàn giao release owner

Người nhận cần app record/Bundle ID/SKU, App Store version/build, review status, localizations, image sources, privacy/legal decisions, demos, contacts, TestFlight cohorts, release method, countries/price, known issues, analytics dashboards, APIs/roles và action items. **Receiver phải ACK**, không chỉ được CC email; dùng vault/JIT cho credentials.

### 25.10. Điểm kết thúc vòng release

Không đóng công việc khi chỉ có Apple approval. Done khi product page đúng, binary users nhận đúng, TestFlight/prod branches được quản lý, support còn hoạt động, lỗi nghiêm trọng đã giải quyết hoặc có owner/mitigation, và người dùng bản cũ/offline vẫn có đường nâng/recovery.

## 26. Mười hai tình huống tổng hợp trong App Store Connect

### 26.1. Case A — Bundle ID sai ngay khi tạo app

**Dữ kiện:** Xcode target production dùng `com.example.fieldinspection.ios`; App Store Connect record tạo bằng `com.example.fieldinspection.staging`. **Rủi ro:** upload đi sai app/không thể match record. **Xử lý:** chưa nộp, xác minh ownership/status và tạo/chọn record đúng theo quy tắc Apple, không đổi bundle ID binary đang dùng chỉ để khớp staging. **Bằng chứng:** Bundle ID của archive và app record trùng.

### 26.2. Case B — Marketing đổi App Store Name nhưng Home Screen khác

**Dữ kiện:** Connect đổi tên product page thành “Field Inspection Pro” nhưng archive vẫn `CFBundleDisplayName="Field Inspection"`. **Xử lý:** phân biệt hai nguồn tên, quyết định UX/brand rõ, cập nhật code/localization nếu cần version mới. **Bằng chứng:** product page theo locale và tên dưới icon trên build phát hành.

### 26.3. Case C — SKU bị chọn theo chiến dịch ngắn hạn

**Dữ kiện:** Team tạo SKU `fi-holiday-2026`, vài tháng sau muốn đổi SKU thành mã kế toán. **Xử lý:** không giả SKU đổi được sau record creation; lưu accounting mapping bên ngoài theo app Apple ID/SKU đã cấp, thiết kế scheme bền cho app mới. **Bằng chứng:** inventory/finance mapping.

### 26.4. Case D — Screenshot quảng cáo “đã sync” khi app offline

**Dữ kiện:** Screenshot iOS 1.9.0 cho thấy banner “Đã đồng bộ” dù app thực chỉ commit vào local outbox. **Rủi ro:** misleading claim và người dùng mất cảnh giác với drafts chưa ở server. **Xử lý:** sửa asset/copy theo trạng thái `Pending Sync`, test với fixture offline, submit asset đúng version/locale. **Bằng chứng:** QA video + Store image review.

### 26.5. Case E — Metadata tiếng Việt hiển thị ảnh tiếng Anh

**Dữ kiện:** Listing vi description đúng, nhưng screenshot fallback vẫn từ locale English. **Xử lý:** kiểm Media Manager/Asset Library placements, device size, localization, primary/fallback rules. **Bằng chứng:** product page preview vi và English trên đúng storefront/thiết bị, không chỉ file tồn trong Library.

### 26.6. Case F — Privacy label bỏ sót SDK crash reporting

**Dữ kiện:** Ứng dụng thu crash diagnostics và device identifiers qua SDK nhưng form chọn “No Data Collected”. **Xử lý:** Privacy/Security inventory SDK/version, data flows/purposes, sửa khai báo theo Apple rules, chỉ publish sau xác minh. **Bằng chứng:** reviewed SDK map và form data types đúng live version.

### 26.7. Case G — Age rating cũ không phản ánh tính năng UGC mới

**Dữ kiện:** Bản 1.9.0 thêm chat + ảnh do users chia sẻ, age rating giữ từ 1.8.0. **Xử lý:** đi lại questionnaire capabilities/content frequency và moderation controls; phối hợp Legal/Product. **Bằng chứng:** rating phù hợp app version/regions; không tự chọn rating thấp nhất.

### 26.8. Case H — Upload build processed nhưng App Review không login

**Dữ kiện:** Demo account phụ thuộc OTP gửi điện thoại nhân viên, reviewer không thể truy cập. **Xử lý:** test tenant/credentials không hết hạn, flow đăng nhập được reviewer truy cập, notes/contact có thông tin rõ, không đưa token thật. **Bằng chứng:** một QA chưa biết hệ thống làm theo notes và truy cập được features.

### 26.9. Case I — Submit đã lưu draft nhưng team tuyên bố “In Review”

**Dữ kiện:** Operator chỉ click **Add for Review**, chưa `Submit for Review`. **Xử lý:** xem App Review submission thực, role/approval, hoàn thành submit khi hợp lệ. **Bằng chứng:** App Store Connect status đã chuyển theo workflow. “Ready for Review” không là “In Review”.

### 26.10. Case J — Phased release 1%, user tự cập nhật lên lỗi

**Dữ kiện:** 1.9.0 rollout 1% auto-updates nhưng một khách bấm Update thủ công và gặp crash. **Xử lý:** không coi đây là bypass: Apple cho manual download/update; pause nếu severity phù hợp, giữ backend support và chuẩn bị hotfix. **Bằng chứng:** installed build/time/cohort/approved release logs.

### 26.11. Case K — App approved, manual release còn pending

**Dữ kiện:** Approval email đã tới, trang App Store chưa có 1.9.0 vì chọn manual release. **Xử lý:** xác minh `Pending Developer Release`, release owner/approval window, bấm Release khi đã Go, kiểm storefront. **Bằng chứng:** Ready for Distribution và actual product page, không chỉ email.

### 26.12. Case L — Hotfix cần giữ SwiftData outbox

**Dữ kiện:** 1.9.0 đã phân phối và migrate store, crash khi mở bản nháp; có 200 pending U7. **Xử lý:** pause phased release nếu phù hợp nhưng không khẳng định downgrade, phát version **1.9.1** với model/schema compatible, test 1.8.0→1.9.1 và 1.9.0→1.9.1, bảo toàn local data. **Bằng chứng:** actual physical-device fixtures, crash/metric recovery, App Review/Store release records.

## 27. Ma trận 80 ca nghiệm thu thông tin ứng dụng trên App Store Connect

**ASC-01..ASC-80** là **đặc tả test/diễn tập**, không phải 80 ca đã chạy trong tài khoản Apple. Để đánh PASS thật, ghi app record Apple ID, Bundle ID, version/build, country/locale, Apple role, device/OS nếu cần, trạng thái trước/sau, steps, observed evidence và owner. Không có account/thiết bị/quyền → **NOT_RUN/BLOCKED**, không tự suy.

### 27.1. App record, định danh và quyền (ASC-01 đến ASC-12)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| ASC-01 | Tạo record mới iOS | Đúng Apple team/account, platform, name |
| ASC-02 | Chọn Bundle ID production | Record khớp Xcode release target |
| ASC-03 | Chọn Bundle ID staging nhầm | Gate chặn trước upload |
| ASC-04 | SKU dùng cho internal tracking | Không chứa PII/secret, mapping bền |
| ASC-05 | Muốn đổi SKU sau tạo record | Không giả được phép sửa; xử lý mapping |
| ASC-06 | Upload build sau khi đổi Bundle ID | Identity mismatch được phát hiện |
| ASC-07 | App Store name khác CFBundleDisplayName | Chỉ rõ hai nguồn, brand QA |
| ASC-08 | Account Holder chưa ký agreement | Setup blocker được nhận diện |
| ASC-09 | Marketing role thử submit app | Least privilege, không share admin account |
| ASC-10 | Developer bị thu hồi quyền | IAM/audit và backup owner đúng |
| ASC-11 | iOS + platform khác trong record | Shared app info vs platform-specific version rõ |
| ASC-12 | User yêu cầu đổi owner sang company | Review App Transfer/legal, không xóa record mù |

### 27.2. Product metadata và localizations (ASC-13 đến ASC-24)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| ASC-13 | Name vượt giới hạn hiện hành | Input validation ngăn publish |
| ASC-14 | Subtitle hứa offline 100% sai | Copy được sửa theo binary |
| ASC-15 | Description chứa HTML/claim chưa có | QA chặn misleading content |
| ASC-16 | Keywords tiếng Việt vượt byte limit | Kiểm bytes/Unicode, không vượt |
| ASC-17 | Promotional text thay khi live | Kiểm đúng editable/status/publish path |
| ASC-18 | What's New của subsequent version trống | Bắt điền thông tin release phù hợp |
| ASC-19 | Support URL vi trả 404 | Không submit tới khi link hoạt động |
| ASC-20 | Marketing URL placeholder `example.invalid` | Gate chặn public placeholder |
| ASC-21 | Copyright dùng thương hiệu không có quyền | Legal review fail, sửa chủ sở hữu |
| ASC-22 | Screenshot vi nhưng locale en-US | Placement/localization QA phát hiện |
| ASC-23 | Primary language fallback khác dự tính | Test storefront/device locale thực |
| ASC-24 | App UI chưa dịch dù listing đã vi | Product localization gap được ghi rõ |

### 27.3. Media, category và age rating (ASC-25 đến ASC-36)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| ASC-25 | Screenshot ngoài specs device | Upload/QA từ chối đúng |
| ASC-26 | iPad screenshot bị kéo giãn từ iPhone | Review representation theo size |
| ASC-27 | Asset ở Library chưa placed | Không báo đã publish product image |
| ASC-28 | Ảnh quảng cáo nút chưa có trong build | False claim bị phát hiện |
| ASC-29 | Screenshot chứa GPS/tên khách thật | Privacy gate chặn và thay synthetic |
| ASC-30 | App preview audio/video chưa có quyền | Legal/content review fail |
| ASC-31 | App preview locale thiếu | Fallback được kiểm và ghi giới hạn |
| ASC-32 | Category không phản ánh app | Chọn primary phù hợp chức năng |
| ASC-33 | User content + chat mới xuất hiện | Age rating được đánh giá lại |
| ASC-34 | Age rating khác theo OS/region | Apple questionnaire/result được kiểm |
| ASC-35 | Thiếu controls cho user-generated content | Security/Legal review và fixes |
| ASC-36 | Ảnh App Store đã duyệt cần đổi | Đúng version/status review path |

### 27.4. Privacy, accessibility và compliance (ASC-37 đến ASC-48)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| ASC-37 | Crash SDK thu diagnostics | App Privacy bao gồm data flows thật |
| ASC-38 | Privacy chọn No Data Collected sai | Hard No-Go, cập nhật disclosure |
| ASC-39 | User chỉ lưu GPS local | Không tự coi backend đã thu data |
| ASC-40 | Ảnh offline sau đó upload | Collection timing/purpose được xét |
| ASC-41 | Thêm vendor analytics 1.9.0 | Privacy impact theo live/build version |
| ASC-42 | Privacy Policy URL không mở được | Chặn submit, có chính sách thật |
| ASC-43 | ATT/tracking SDK khác khai báo | Review định nghĩa và consent |
| ASC-44 | Permission prompt khác metadata claim | App/Store descriptions được sửa đúng |
| ASC-45 | Thiếu privacy manifest/required-reason API | Build/compliance checklist phát hiện |
| ASC-46 | Khai VoiceOver nhưng form inaccessible | Accessibility declaration fail |
| ASC-47 | App dùng crypto nhưng trả sai export question | Export compliance review chặn |
| ASC-48 | Territory có trader/regulatory disclosure | Regional legal metadata được xác minh |

### 27.5. Pricing, IAP, distribution và TestFlight (ASC-49 đến ASC-60)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| ASC-49 | App approved nhưng region không available | Chẩn đoán storefront/territory đúng |
| ASC-50 | Product page hứa free nhưng paywall xuất hiện | Listing/paywall/review nhất quán |
| ASC-51 | IAP Product ID bị nhầm SKU app | Phân biệt hai identifiers |
| ASC-52 | Paid app thiếu agreements/tax | Đúng Account Holder/Finance workflow |
| ASC-53 | Custom App bị xem là public | ABM distribution được quyết định đúng |
| ASC-54 | Unlisted app link bị chia sẻ | Không giả unlisted = account-private |
| ASC-55 | TestFlight beta description khác public listing | Beta info không được coi production |
| ASC-56 | External tester chưa qua beta review | Không báo họ đã cài được |
| ASC-57 | TestFlight build hết 90 ngày | Expiration được báo, có next build |
| ASC-58 | 100 internal testers hoặc external 10k cap | Đánh giá giới hạn policy hiện hành |
| ASC-59 | TestFlight feedback có dữ liệu khách | Redaction/access/retention áp dụng |
| ASC-60 | Beta build chạy nhưng public metadata thiếu | App Review readiness vẫn No-Go |

### 27.6. Version/build, App Review và release (ASC-61 đến ASC-72)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| ASC-61 | Xcode Bundle ID khác app record | Artifact chặn trước upload |
| ASC-62 | App Store version 1.9.0, build 19003 | Bundle metadata khớp và đã processed |
| ASC-63 | Upload build mới dùng lại build string | Phát hiện version/build duplicate |
| ASC-64 | Build 19003 processed nhưng 19002 selected | Correct build selection được review |
| ASC-65 | Missing export compliance | Không submit trước khi xử lý |
| ASC-66 | Reviewer demo account hết hạn | QA test reviewer path và sửa |
| ASC-67 | Reviewer không thể truy cập sau MFA/VPN | Cung cấp demo flow an toàn |
| ASC-68 | Chỉ click Add for Review | Không báo đã Submit for Review |
| ASC-69 | Metadata Rejected vì ảnh sai | Sửa metadata đúng item/status |
| ASC-70 | Binary Rejected vì crash startup | Sửa build/QA và upload mới |
| ASC-71 | Manual release đã approved | Chưa báo live trước release và storefront check |
| ASC-72 | Phased release ngày 1 một user manual update | Không coi là lỗi, kiểm policy |

### 27.7. Vận hành, offline data và bàn giao (ASC-73 đến ASC-80)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| ASC-73 | Phased release paused vì crash | Machines đã cài vẫn cần hotfix |
| ASC-74 | iOS update đã migrate DB model | Không giả binary cũ đọc store mới |
| ASC-75 | U7 có 200 pending trước upgrade | Update-in-place giữ đủ operation IDs |
| ASC-76 | INSP-0204 rev 7/120 kPa trước upgrade | Data checksums/value đúng sau nâng |
| ASC-77 | U7 logout, U8 login sau update | Không rò data U7; session guards |
| ASC-78 | SDK crashes nhưng dSYM thiếu | Ghi evidence gap, không bịa symbolication |
| ASC-79 | Metadata automation chạy trên untrusted PR | Không cấp Connect API write keys |
| ASC-80 | Bàn giao app record/release owner | Bundle ID, roles, statuses, QA, privacy và ACK |

### 27.8. Mẫu test record có thể thực thi

~~~text
ID: ASC-75 / IN_PLACE_UPGRADE_WITH_OFFLINE_OUTBOX
Environment: Authorized iPhone/iPad lab device and TestFlight/App Store
App record: Apple-generated app ID, recorded and verified
Bundle ID: com.example.fieldinspection.ios
From: 1.8.0, actual installed build and persistence model
To: 1.9.0 (19003), approved candidate build
Actor: iOS QA and Data owner
Fixture: U7, 1000 inspections, 200 pending commands,
         INSP-0204 rev=7 and pressure=120 kPa
Given:
  Install 1.8.0 on lab device. Seed synthetic data while offline.
  Record checksums, operation IDs and installed bundle/build.
When:
  Upgrade in-place to 1.9.0 without uninstall or clearing storage.
Then:
  iOS package identity and update path accepted.
  SwiftData/Core Data store migration preserves all records.
  200 pending operation IDs remain while offline.
  Attachment files and Keychain recovery behavior are correct.
  Restart/reauth and server reconciliation do not lose/duplicate data.
Evidence:
  Device build info, redacted tests, DB counts, hashes, logs.
Status: NOT_RUN until actual test execution.
~~~

### 27.9. Bốn tầng PASS cần tách

| Tầng | Chứng minh | Không thay được |
| --- | --- | --- |
| Metadata static | Field/value/locale/URL requirements | Apple review acceptance |
| App Store Connect workflow | Role/status/submission/build selected | App actually running on device |
| Device/runtime | Correct install, upgrade, data and permissions | Regional pricing/privacy legal review |
| Production observation | Product page, metrics, support, adoption | Missing test for offline/rare devices |

Nếu reviewer demo account login thành công nhưng quyền App Privacy sai, submission vẫn không đủ tiêu chí chất lượng; nếu toàn bộ metadata PASS nhưng mất 200 pending, **release vẫn No-Go**.

## 28. Checklist nghiệm thu thông tin ứng dụng iOS

### 28.1. App record, tổ chức và danh tính

- [ ] Đúng Apple Developer team, legal entity và agreements.
- [ ] App Store Connect role/Account Holder backup đã kiểm.
- [ ] Đúng app record/platform iOS, không nhầm staging.
- [ ] Bundle ID khớp Xcode release target/archive.
- [ ] SKU theo scheme bền, không chứa secret hoặc dữ liệu cá nhân.
- [ ] Apple-generated App ID đã ghi vào inventory.
- [ ] Primary language, app name và brand quyền sử dụng đã duyệt.
- [ ] Có kế hoạch App Transfer nếu ownership cần thay, không tự xóa app.

### 28.2. Văn bản product page

- [ ] Name, subtitle đáp giới hạn ký tự và không misleading.
- [ ] Description nói đúng tính năng và điều kiện network.
- [ ] Keywords đúng byte limit và không spam/trademark violation.
- [ ] Promotional text phù hợp release và editable status.
- [ ] What's New của bản cập nhật cụ thể, đã được QA xác nhận.
- [ ] Support URL dùng HTTPS hợp lệ và có contact thực.
- [ ] Marketing URL nếu có hoạt động và đúng sản phẩm.
- [ ] Copyright/Content Rights đã được Legal duyệt.
- [ ] Categories phù hợp công dụng thực.
- [ ] Từng locale có reviewer/owner và fallback đúng.

### 28.3. Screenshots và app previews

- [ ] Assets lấy từ build đúng, synthetic data/không PII.
- [ ] Sizes/file types theo Apple specifications hiện hành.
- [ ] iPhone/iPad device groups tương ứng binary.
- [ ] Screenshot mở đầu cho thấy core app flow.
- [ ] Không dùng ảnh giả tính năng chưa có.
- [ ] Đúng locale/device placements trong Product Page/Media Manager.
- [ ] Asset Library upload không bị nhầm với published placement.
- [ ] App previews có quyền video/nhạc/giọng nói, captions phù hợp.
- [ ] Đã preview product page thực ở các locales mục tiêu.

### 28.4. Privacy, accessibility và compliance

- [ ] App Privacy data inventory bao gồm SDK bên thứ ba.
- [ ] No Data Collected chỉ khi thực sự phù hợp định nghĩa Apple.
- [ ] Privacy Policy URL và Privacy Choices URL phù hợp, mở được.
- [ ] Runtime permission descriptions đúng mục đích.
- [ ] Privacy manifests/required-reason APIs/ATT rà theo build.
- [ ] Age rating questionnaire dựa tính năng/nội dung thực.
- [ ] Accessibility Nutrition Labels chỉ khai các features đã test.
- [ ] Export compliance/encryption answers có security/legal review.
- [ ] Trader/regional/regulated content requirements xét theo thị trường.
- [ ] Account deletion/moderation/privacy user controls đầy đủ nếu cần.

### 28.5. Pricing và distribution

- [ ] Free/paid model, IAP/subscription copy nhất quán paywall.
- [ ] IAP Product IDs khác app SKU, quyền IAP review đã kiểm.
- [ ] App Availability đã chọn đúng countries/storefronts.
- [ ] Pricing/tax/banking/agreements phù hợp nếu thu tiền.
- [ ] Public/unlisted/custom/internal distribution model được xác nhận.
- [ ] Không dùng TestFlight làm kênh production lâu dài.
- [ ] Có giải pháp hỗ trợ người dùng vùng/thiết bị không eligible.

### 28.6. Build, TestFlight và App Review

- [ ] `CFBundleIdentifier`, `CFBundleShortVersionString`, `CFBundleVersion` khớp record/version/build.
- [ ] Xcode archive được ký bằng đúng team/capabilities.
- [ ] Build processed, export compliance hoàn thành.
- [ ] Đúng build 19003 được chọn cho app version.
- [ ] TestFlight internal/external groups và beta review state rõ.
- [ ] TestFlight 90-day expiration được quản lý, có build kế tiếp.
- [ ] Reviewer demo account không chứa PII, không hết hạn giữa review.
- [ ] Review notes mô tả đầy đủ login/offline/features cần kiểm.
- [ ] Contact name/email/phone thực và có on-call responder.
- [ ] Add for Review khác Submit for Review đã được phân biệt.
- [ ] Submission/App Review statuses có evidence, không dự đoán.

### 28.7. Release và hậu kiểm

- [ ] Manual/automatic/no-earlier-than release method có approval.
- [ ] Phased release semantics của **auto-update** đã rõ.
- [ ] Manual App Store update trong phased release được tính rủi ro.
- [ ] Pause không bị nhầm với rollback binary đã cài.
- [ ] Có kế hoạch hotfix version mới/SwiftData migration compatibility.
- [ ] Product page thực, pricing, locales/regions được verify.
- [ ] App 1.8.0→1.9.0 in-place giữ đủ 1.000 records/200 pending.
- [ ] INSP-0204 revision 7, 120 kPa, attachments không sai.
- [ ] Keychain session/re-auth và U7/U8 isolation được test.
- [ ] Backend tiếp tục support phiên cũ còn dùng hợp lệ.
- [ ] Crash/hang/analytics/support owner theo dõi rollout.
- [ ] Release handover có ACK và quyền API/Store tối thiểu.

### 28.8. Definition of Done

~~~text
RECORD: Apple team, app record, Bundle ID, SKU correct.
LISTING: Text/media are accurate for every approved locale.
COMPLIANCE: Privacy, age, rights, export, regional rules reviewed.
VERSION: App Store version and selected processed build match.
REVIEW: Demo/testing information is complete and safe.
DISTRIBUTION: Pricing, countries and release method authorized.
DEVICE: Fresh install and upgrade-in-place verified.
DATA: Local/Keychain/outbox preserved without cross-account leak.
OPERATIONS: Monitoring, incidents, support and handover covered.
TRUTHFUL: Unknown/blocked/unexecuted checks remain NOT_RUN.
~~~

## 29. Hai mươi bài tập thực hành độc lập

**Quy ước:** Mỗi bài là **độc lập**. Trừ khi đề nêu rõ, không dùng số của bài trước. Tên app, accounts, build numbers, địa chỉ website, screenshots và telemetry đều synthetic. Chỉ test bằng app/team/test accounts được quyền, không truy cập Apple Account, real user data hay production API keys để “minh họa” theo các bước.

### Bài tập 1 — Phân biệt bốn định danh

Một app có `PRODUCT_BUNDLE_IDENTIFIER=com.example.fieldinspection.ios`, `App Store Connect Apple ID=1234567890` (giả), `SKU=FI-IOS-001`, `CFBundleDisplayName=Field Inspection`. Giải thích trường nào định danh binary, trường nào là app record ID, trường nào nội bộ và trường nào hiện dưới icon. Cần sửa ở đâu nếu đổi **App Store name**?

### Bài tập 2 — Sai Bundle ID trước lần upload

Team tạo app record với `com.example.fieldinspection.staging`, archive phát hành có `com.example.fieldinspection.ios`. Hãy viết sáu bước xử lý an toàn trước khi nộp App Review; vì sao không nên đổi release Bundle ID sang staging chỉ để giảm thời gian?

### Bài tập 3 — SKU muốn đổi theo chiến dịch

SKU `fi-2026-campaign` đã dùng khi tạo app record và Product muốn đổi `fi-enterprise-master` cho hệ thống kế toán. Nêu giới hạn của App Store Connect, phương án quản trị inventory bên ngoài và các trường không được nhầm SKU.

### Bài tập 4 — Marketing description sai chức năng

App 1.9.0 chỉ lưu draft offline nhưng listing nói “Tự động gửi mọi ảnh lên cloud trong 30 giây ngay cả khi mất mạng”. Hãy viết lại lời hứa phù hợp, ba tests chứng minh tính năng thật và quy trình review bản dịch Việt–Anh.

### Bài tập 5 — Keywords theo bytes

Một keyword field giới hạn 100 bytes. Giả sử sau trim/dedupe, ba chuỗi synthetic có byte lengths 38, 42 và 27 (đã tính dấu phân cách theo cách xuất bản). Tổng là bao nhiêu và có vượt giới hạn không? Vì sao không thay phép kiểm bytes bằng đếm Unicode characters? Bạn cần làm gì trước khi submit?

### Bài tập 6 — Localizations và screenshot

App có Vietnamese primary, English phụ. Description vi đã dịch, nhưng tất cả screenshots trong locale vi chứa UI English, và Product Page Information chỉ mới đặt ảnh ở English. Hãy xây quy trình sửa per-locale/per-device và điều kiện xác nhận product page thật.

### Bài tập 7 — Screenshot có PII

Ảnh App Store chứa số điện thoại khách, GPS hiện trường và logo vendor chưa có quyền. Một designer đề nghị blur bằng rectangle rồi export JPEG. Nêu rủi ro, quy trình an toàn hơn và evidence cần có trước upload.

### Bài tập 8 — Age rating khi thêm chat và ảnh

Bản 1.8.0 chỉ có form nhập số, bản 1.9.0 cho phép nhắn tin, chia sẻ ảnh hiện trường và nhận content từ users. Hãy xác định bảng hỏi/controls phải xem xét, người phê duyệt và vì sao không giữ age rating cũ theo thói quen.

### Bài tập 9 — App Privacy và SDK analytics

Team tuyên bố “No Data Collected” nhưng app mới đóng gói analytics/crash SDK gửi diagnostics và identifiers tới bên thứ ba. Hãy thiết kế data flow inventory, các câu hỏi linked-to-user/tracking/purposes và cách điều chỉnh form khi current live app vẫn là 1.8.0.

### Bài tập 10 — App Accessibility label

App marketing khai hỗ trợ VoiceOver, nhưng QA cho thấy nút “Lưu nháp” không có accessibility label và lỗi nhập không được đọc. Nêu vì sao không thể chỉ dựa setting VoiceOver trên iPhone, test plan và cách sửa nhãn/form metadata.

### Bài tập 11 — Export compliance và TLS

App dùng TLS/Keychain và một library mã hóa third-party. Developer đánh `ITSAppUsesNonExemptEncryption=false` vì “có Internet thì chắc được miễn”. Hãy nêu các câu hỏi export compliance cần xác minh, nơi khai và bằng chứng nên lưu. Có được dùng một câu trả lời cố định cho mọi app không?

### Bài tập 12 — Chọn phiên bản và build đúng

App Store Connect có app version 1.9.0 và processed builds `19001`, `19002`, `19003`. Build 19001 crash, 19002 sửa crash nhưng thiếu privacy purpose string, 19003 qua QA. Trang App Store version vẫn chọn 19002. Hãy mô tả cách phát hiện, bước chuẩn bị/chọn build và lý do “bản cuối được upload” không chắc là bản được submit.

### Bài tập 13 — TestFlight không phải production

Đội beta dùng TestFlight build đã qua external beta review, nhóm Product nói “Apple đã approved nên có thể bán trên App Store”. Nêu các vòng review khác nhau, metadata/availability cần có và giới hạn lifetime của beta build. Có thể dùng TestFlight lâu dài thay public app được không?

### Bài tập 14 — Demo account bị MFA/VPN chặn

App Review cần kiểm màn tạo phiếu, nhưng tài khoản demo yêu cầu OTP từ số điện thoại nhân viên và backend chỉ chấp nhận IP văn phòng. Thiết kế reviewer-friendly path không bỏ security, không dùng customer credentials, và gợi ý nội dung notes cho review.

### Bài tập 15 — Add for Review chưa phải Submit

Operator đã click `Add for Review`; App Store version hiển thị `Ready for Review` và đội marketing gửi thông cáo “Apple đang xét duyệt”. Hãy phân biệt trạng thái thật, ai được submit theo role hiện hành và evidence cần có trước khi gửi thông báo.

### Bài tập 16 — Phased release ngày 1

Phased release 1.9.0 đã mở ngày đầu, tỷ lệ tự động được phân phối là 1%. Số thiết bị eligible synthetic là 20.000 với auto-update bật và bạn giả định tỷ lệ áp đúng mẫu này. **Tính** số user xấp xỉ được rollout tự động ngày đầu; có thể có hơn con số đó cài 1.9.0 không và vì sao? Nếu phát hiện crash dữ liệu, điều gì phải làm?

### Bài tập 17 — App đã được duyệt nhưng chưa live

Team chọn manual release cho bản 1.9.0 và Apple đã approve. Product không thấy app update tại Việt Nam và tưởng bị từ chối. Lập checklist trạng thái, availability/region, quyền release, storefront propagation và thông điệp đúng cho stakeholders.

### Bài tập 18 — Lỗi metadata hay lỗi binary?

Hai trường hợp độc lập: (A) screenshot của version mới chứa nút chưa có; (B) reviewer mở app và startup crash trên iPhone khi dùng offline DB cũ. Phân loại loại rejection có thể xảy ra, owner fix, app metadata/build cần thay gì và cách không lặp lại.

### Bài tập 19 — Roll-forward khi đã có 200 pending

1.9.0 đã release và chuyển SwiftData store v3→v4. Một số users crash khi mở 1.000 phiếu, có 200 pending U7. Team định gỡ app để cài lại 1.8.0. Nêu vì sao không an toàn; kế hoạch hotfix 1.9.1; ba điều kiện dữ liệu cần giữ và hướng dẫn support.

### Bài tập 20 — Lập bộ nghiệm thu App Store Connect

Thiết kế ít nhất **14 Given–When–Then test/drill cases** gồm app record/Bundle ID/SKU, localized name/description/keywords/screenshots, age rating, App Privacy/accessibility, pricing/countries, export compliance, selected build 1.9.0(19003), TestFlight groups, reviewer login, Add/Submit/approval, manual/phased release, data upgrade-in-place, monitor/handover.

Mỗi ca có `owner/role, app record/version/build, locale/region, precondition, action, expected, observed evidence, status`. Có ít nhất một **privacy negative test**, một kiểm screenshot iPad, một App Review demo login, một test **U7 200 pending**, một test phân biệt phased manual update và một rule **NOT_RUN** cho bước chưa có account/thiết bị.

## 30. Đáp án tham khảo và tiêu chí tự đối chiếu

<details>
<summary>Mở gợi ý đáp án cho cả 20 bài</summary>

**Bài 1 — Bốn định danh.** `com.example.fieldinspection.ios` là Bundle ID/`CFBundleIdentifier` của binary; Apple ID số do Connect phát sinh tham chiếu app record; `FI-IOS-001` là SKU internal; `CFBundleDisplayName` hiển thị dưới icon trên thiết bị. Muốn đổi **App Store name**, sửa localized Name trong Connect theo editable/review status; nếu muốn đổi tên dưới icon thì phải đổi app binary/localized InfoPlist.strings và phát version mới tương ứng. Không đổi Bundle ID để đổi tên sản phẩm.

**Bài 2 — Bundle ID.** (1) Xác minh Xcode target/Build Settings/entitlements; (2) kiểm app record hiện có/status; (3) xác nhận record thuộc team/legal entity đúng; (4) phối hợp người có quyền để tạo/chọn record Bundle ID production theo Apple workflow nếu cần; (5) archive release giữ `com.example.fieldinspection.ios`; (6) upload/test app đúng record và ghi inventory. Đổi binary sang staging có thể làm app production khác identity, App Group/Keychain/Push và update continuity bị phá.

**Bài 3 — SKU.** Apple coi SKU là mã nội bộ cố định sau tạo record; không giả có thể sửa bằng UI/API. Duy trì mapping `old SKU ↔ new accounting project key ↔ Apple ID` trong hệ thống Finance/asset inventory, không xóa production record để tạo lại. SKU không phải Bundle ID, Apple numeric app ID, version/build string hay IAP Product ID.

**Bài 4 — Tuyên bố đúng.** Ví dụ “Bạn có thể tạo và lưu bản nháp khi mất mạng; ứng dụng sẽ thử đồng bộ khi có kết nối và phiên hợp lệ, trạng thái được hiển thị rõ.” Tests: local DB save qua process death, 200 pending khi offline không mất, reconnect/idempotent server acceptance; kiểm iOS background scheduling không hứa thời gian cố định. Vietnamese/English copy có glossary `Saved locally≠Synced`, ảnh và build cùng version, Product/QA sign-off.

**Bài 5 — Byte length.** `38+42+27=107 bytes`; vượt giới hạn 100 bytes **7 bytes** theo giả định đề đã bao dấu phân cách. UTF-8 tiếng Việt nhiều byte/character, phải đo actual byte count và tránh trùng/không liên quan/trademark. Rút gọn hợp lệ, kiểm field của Connect và release metadata review trước submit.

**Bài 6 — Locale/media.** Tạo screenshots bằng build localized vi thật, dùng synthetic data, đúng iPhone/iPad specifications, đặt assets cho locale vi trong Product Page/Media Manager (chứ không chỉ upload Library), kiểm ordering/fallback; duyệt English riêng. Verify actual preview và product page theo account/storefront, ghi locale/device/version/approval evidence. Không kéo giãn iPhone để giả iPad.

**Bài 7 — PII trong ảnh.** Blur có thể bỏ sót thumbnail/metadata/layers hoặc re-identification; ưu tiên **recreate bằng synthetic content** và icon/map được cấp quyền. Kiểm OCR/metadata theo quy trình content team nếu cần, source assets và rights approval, reviewer sign-off, không dùng real location/customer info. Không upload first rồi xóa sau vì Store/media caching/archives.

**Bài 8 — Age rating.** Rà questionnaire về user-generated content, messaging, shared location, advertising/in-app controls/content frequency; thêm moderation/report/block nếu guidelines yêu cầu, Legal/Product/Safety cùng duyệt. Rating có thể khác theo region/OS, không mặc định giữ `4+` từ app cũ vì chat/ảnh thay risk.

**Bài 9 — App Privacy.** Map SDK data types, purpose, collection by third party, linked-to-user/tracking, opt-in và data retention; so live 1.8.0 với candidate 1.9.0, publish disclosure tương ứng live version theo Apple help và điều phối khi 1.9.0 go-live. “No Data Collected” phải được chứng minh; không đợi sau launch mới nghiên cứu SDK.

**Bài 10 — Accessibility.** VoiceOver OS có sẵn không đồng nghĩa form đã accessible. QA test label “Lưu nháp”, focus order, Dynamic Type, error announcements và offline status trên iPhone/iPad, sửa SwiftUI `accessibilityLabel`/`accessibilityHint`/error routing theo design. Chỉ khai Accessibility Nutrition Label hỗ trợ khi đáp criteria qua tests; URL mô tả giới hạn nếu cần.

**Bài 11 — Export compliance.** Có TLS/Keychain/third-party crypto thì phải phân loại theo questionnaire Apple và luật export: thuật toán chuẩn hay proprietary, platform-provided hay implementation khác, countries, documentation/exemptions được phép. Security/Legal kiểm docs và ghi quyết định/version/SDK inventory; khi cần upload hồ sơ vào App Store Connect, gắn đúng build theo hướng dẫn. `ITSAppUsesNonExemptEncryption=false` chỉ được dùng khi phản ánh thực tế/miễn khai hợp lệ, không là cách tắt câu hỏi bằng gian lận.

**Bài 12 — Chọn build.** Build 19003 đã QA nhưng app version đang chọn 19002, vì vậy submit hiện tại có thể đưa bản lỗi permission. Phải kiểm 19003 đã processed/compatible version, export compliance/entitlements, release artifact hash và QA record, sau đó chọn đúng 19003 trong App Store version, review metadata và submit theo workflow. “Latest uploaded” không tự được Connect liên kết/chọn; upload/processing/selection/submission là bước độc lập.

**Bài 13 — TestFlight.** External beta review cho phép nhóm thử bản beta theo điều kiện, **không** thay App Review production. Cần product metadata, age rating/privacy/compliance, pricing/availability, correct build/version, reviewer notes, submission và release decision. TestFlight builds có lifetime **tối đa 90 ngày**, không dùng làm kênh production lâu dài cho người dùng.

**Bài 14 — Reviewer login.** Chuẩn bị synthetic tenant demo với account ổn định, đủ role để trải nghiệm, không cần OTP trên điện thoại cá nhân hoặc VPN bí mật; có thể thiết kế supported demo/sandbox flow bảo toàn server auth. Ghi App Review contact, bước đăng nhập, vị trí nút tạo phiếu, cách thử offline/reconnect, giấy phép phần cứng nếu cần và timestamp/version. QA độc lập phải làm theo notes thành công trước khi submit. Không đưa production admin account hoặc refresh token.

**Bài 15 — Draft chưa gửi.** `Add for Review` tạo/liên kết item vào draft và có thể chuyển trạng thái `Ready for Review`; cần **Submit for Review** mới gửi chính thức. Role submit theo Apple Help hiện hành như Account Holder/Admin/App Manager; không chia sẻ password để một người Marketing tự submit nếu họ không có quyền. Xác minh submission history/status Apple, không công bố “In Review” từ screenshot Ready for Review.

**Bài 16 — Phased release.** `20.000×1%=200` là số **xấp xỉ** trong mô hình đồng đều của đề, không phải số guaranteed installed users thực: Apple chọn sample eligible auto-updates theo điều kiện, device online/battery/network có thể ảnh hưởng. **Manual downloads/updates vẫn có thể xảy ra**, nên số devices thực nhận bản 1.9.0 có thể trên 200; người mua mới cũng có thể tải theo Store availability. Nếu crash/data-loss critical: Release/IC cân nhắc pause phased, contain, giữ data và chuẩn bị roll-forward version mới, không nói tất cả máy đã bị rollback.

**Bài 17 — Approved/manual.** Xem chính version/platform status `Pending Developer Release`, manual release setting, quyền App Manager/Admin, availability tại Vietnam storefront và các region conditions, reviewer status và propagation. Nếu vẫn pending manual, cần release owner Go decision rồi thực hiện action được phép, verify product page/installed build. Thông điệp: “Bản cập nhật đã được Apple duyệt và đang chờ bước phát hành của đội; chưa được xác nhận xuất hiện công khai tại các storefront mục tiêu.”

**Bài 18 — Rejection.** A là **metadata issue** có thể bị Metadata Rejected: Product/Design sửa screenshot claims theo binary, đặt đúng locale/device/version và submit review theo status. B là **binary/runtime issue** có thể bị Rejected: iOS/Data owner tái hiện upgrade-in-place trên old SwiftData/Core Data fixture, sửa migration/build, tăng build string nếu upload lại, QA kiểm 1.000/200 và reviewer re-test. Phân loại theo actual Apple message, không suy auto từ nhãn trong bài.

**Bài 19 — Roll-forward.** Gỡ app có thể xóa local DB/ảnh/outbox U7; binary 1.8.0 có thể không đọc được model v4 dù hạ app thành công. Pause phased release có thể giảm auto updates nhưng không gỡ bản đã cài; phát **1.9.1** sửa crash/migration theo supported schema, TestFlight/physical-device tests từ 1.8.0 và 1.9.0. Kiểm giữ 1.000 rows, 200 operation IDs, INSP-0204 revision 7/120 kPa và attachments/checksum; reconnect/idempotency và auth isolation; support cấm uninstall/clear data khi chưa có recovery được xác minh.

**Bài 20 — Bộ kiểm thử.** Một đáp án gồm 16 cases: (1) Bundle ID/app record match; (2) SKU permanent and no PII; (3) name/description/keywords limits/locale; (4) screenshots iPhone/iPad synthetic; (5) age rating UGC questionnaire; (6) privacy negative with crash SDK; (7) VoiceOver accessibility label; (8) availability/pricing storefront VI; (9) export compliance; (10) build 1.9.0(19003) processed and selected; (11) TestFlight internal/external groups/90-day expiry; (12) reviewer demo account access; (13) Add vs Submit for Review statuses; (14) manual/phased release manual update behavior; (15) in-place upgrade preserving U7 200 pending and U8 isolation; (16) monitoring and handover with receiver ACK. Với mỗi case ghi owner/role, app/version/build, locale/region, expected/actual and evidence; chưa có app account/device thì **NOT_RUN**. Privacy leak, PII screenshots và data loss là hard No-Go.

</details>

## 31. Tài liệu chính thức của Apple và nguồn kiểm chứng

Các mục bên dưới là **đường dẫn tham chiếu chính thức** để xác minh quy trình/field/status App Store Connect. Apple có thể thay đổi role permissions, UI, hạn mức, screenshot sizes và region policies; mỗi release cần owner kiểm nguồn trong thời điểm làm thật. Những số liệu ví dụ `1.8.0/1.9.0/19003` là **training fixtures**, không đại diện cho binary đã phát hành.

### 31.1. App record và thông tin ứng dụng

1. **Create an app record — Add a new app:** https://developer.apple.com/help/app-store-connect/create-an-app-record/add-a-new-app/
2. **View and edit app information:** https://developer.apple.com/help/app-store-connect/create-an-app-record/view-and-edit-app-information/
3. **App information reference:** https://developer.apple.com/help/app-store-connect/reference/app-information/app-information/
4. **Required, localizable and editable properties:** https://developer.apple.com/help/app-store-connect/reference/app-information/required-localizable-and-editable-properties/
5. **Platform version information:** https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/
6. **App Store localizations:** https://developer.apple.com/help/app-store-connect/reference/app-information/app-store-localizations/

Tài liệu xác định vai trò **Bundle ID/SKU/Apple ID**, nhóm fields shared vs platform versions, limits text/media và thời điểm được sửa. Không copy một danh sách fields cũ rồi khẳng định mọi thông tin sửa được khi app đang live.

### 31.2. Assets, ratings, privacy và accessibility

1. **Manage App Store assets:** https://developer.apple.com/help/app-store-connect/manage-app-information/manage-your-app-store-assets
2. **Upload app previews and screenshots:** https://developer.apple.com/help/app-store-connect/manage-app-information/upload-app-previews-and-screenshots/
3. **Set an app age rating:** https://developer.apple.com/help/app-store-connect/manage-app-information/set-an-app-age-rating
4. **Age ratings values and definitions:** https://developer.apple.com/help/app-store-connect/reference/app-information/age-ratings-values-and-definitions
5. **Manage App Privacy:** https://developer.apple.com/help/app-store-connect/manage-app-information/manage-app-privacy
6. **Accessibility Nutrition Labels:** https://developer.apple.com/help/app-store-connect/manage-app-accessibility/overview-of-accessibility-nutrition-labels
7. **Apple App Review Guidelines:** https://developer.apple.com/app-store/review/guidelines/
8. **App Store Product Page:** https://developer.apple.com/app-store/product-page/

Riêng screenshots/app previews phải kiểm specs thiết bị mới; App Privacy phải bao gồm SDK data collection đúng version live; Accessibility Nutrition Labels không được khai trước khi có kiểm thử.

### 31.3. Build, TestFlight, review và phased release

1. **Create a new version:** https://developer.apple.com/help/app-store-connect/update-your-app/create-a-new-version/
2. **TestFlight Overview:** https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/
3. **Submit an app:** https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/submit-an-app
4. **Overview of submitting for review:** https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/overview-of-submitting-for-review
5. **Release a version update in phases:** https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases
6. **Overview of maintaining an app:** https://developer.apple.com/help/app-store-connect/update-your-app/overview-of-maintaining-an-app/

Kiểm **chính app version, selected build và draft/review state** trước khi truyền thông rằng Apple đang review hoặc app đã live. Phased release chỉ chi phối automatic updates theo điều kiện; manual update vẫn có thể xảy ra trong khi phased rollout.

### 31.4. Giá, lãnh thổ và export compliance

1. **Manage App Store availability:** https://developer.apple.com/help/app-store-connect/manage-your-apps-availability/manage-availability-for-your-app-on-the-app-store/
2. **Overview of export compliance:** https://developer.apple.com/help/app-store-connect/manage-app-information/overview-of-export-compliance
3. **Determine and upload encryption documentation:** https://developer.apple.com/help/app-store-connect/manage-app-information/determine-and-upload-app-encryption-documentation
4. **Export compliance documentation reference:** https://developer.apple.com/help/app-store-connect/reference/app-information/export-compliance-documentation-for-encryption
5. **App Store Connect API:** https://developer.apple.com/documentation/appstoreconnectapi
6. **App Store Connect Help index:** https://developer.apple.com/help/app-store-connect/

Apple Account storefront, local laws/trader status, export compliance, pricing/tax agreements và distribution model có thể làm ứng dụng không available ở một vùng dù build/review hợp lệ. Phải kiểm người có role và support/Legal approvals.

### 31.5. Verification record tối thiểu

~~~yaml
# Reference checklist; not a successful Apple submission.
checkedAt: "YYYY-MM-DD"
appStoreConnectTeam: "VERIFY_ACTUAL"
appRecordAppleId: "VERIFY_ACTUAL"
bundleId: "com.example.fieldinspection.ios"
platform: "iOS"
version: "1.9.0"
build: "19003"
recordAndSku: "NOT_RUN"
localesAndAssets: "NOT_RUN"
privacyAgeAccessibility: "NOT_RUN"
regionsAndPricing: "NOT_RUN"
exportCompliance: "NOT_RUN"
testflightAndReviewInfo: "NOT_RUN"
selectedBuild: "NOT_RUN"
submissionStatus: "NOT_SUBMITTED"
inPlaceUpgradeData: "NOT_RUN"
releaseApprovedBy: "PENDING"
reviewDateAndOwner: "PENDING"
~~~

Những field chưa kiểm phải giữ nguyên **NOT_RUN/UNKNOWN**; không bịa Apple review success, links đến sản phẩm không tồn tại hoặc screenshot đã được Apple duyệt.

## 32. Tổng kết

**Quản lý App Store Connect là quản lý một hồ sơ sản phẩm có nhiều vòng đời, không phải điền một form quảng cáo.** Nhóm cần phân biệt tài khoản Apple Developer, Xcode Bundle ID và build settings, App Store Connect app record/SKU, platform version metadata, TestFlight, App Review và product page thực mà người dùng nhìn thấy.

**Thông tin ứng dụng phải nhất quán với binary đã chọn.** App Store Name, description, subtitle, keywords, screenshots, previews và localizations cần chính xác, hợp quyền nội dung, đúng devices và các giới hạn hiện hành. App Privacy phải phản ánh data flows của app **và SDK bên thứ ba**, còn age rating, Accessibility Nutrition Labels, encryption/export và regional requirements cần người có chuyên môn duyệt; một checkbox sai có thể ảnh hưởng an toàn người dùng và việc xét duyệt.

Quy trình phát hành gồm **tạo/cập nhật app record → xác minh Bundle ID/version/build → upload và xử lý build → thử qua TestFlight → chuẩn bị metadata/reviewer login/compliance → Add for Review → Submit for Review → được duyệt → phát hành theo phương thức chọn → kiểm product page và app thực trên thiết bị**. Một bước hoàn thành không chứng minh các bước sau đã hoàn thành. Manual/automatic/phased release có đặc điểm riêng; **pause rollout không hạ binary đã cài**, và sửa lỗi production thường cần **roll-forward version mới**.

Với ứng dụng lưu dữ liệu offline, **khả năng nâng cấp an toàn là điều kiện cuối cùng**. App 1.9.0 phải nhận đúng dữ liệu 1.8.0, giữ 1.000 phiếu/200 pending của U7 trong fixture, không làm sai revision/ảnh, không để U7 rò sang U8 và chỉ báo “Đã đồng bộ” sau server acceptance. Không hướng dẫn uninstall/clear data khi chưa xác minh recovery, dù metadata và code signing đều đúng.

**Bàn giao không chỉ là trao quyền đăng nhập.** Người nhận cần app record IDs, ownership, roles, version/build, approved metadata, privacy/legal decisions, release/TestFlight status, dashboard, review notes, source assets và công việc tồn; quyền bí mật cấp qua IAM/vault, không qua chat. Bộ 80 ca ASC và 20 bài tập là **đặc tả luyện tập**, chưa có kết quả thực thi; khi dùng thực tế phải gắn actual evidence, người chịu trách nhiệm và trạng thái PASS/FAIL/NOT_RUN.

Nguyên tắc ghi nhớ: **đúng app record, đúng Bundle ID và build, đúng lời hứa trên trang sản phẩm, đúng khai báo dữ liệu, đúng người duyệt và phát hành, và bảo toàn trải nghiệm/dữ liệu của người đang dùng.** Đó là nền tảng để quản lý thông tin ứng dụng trong App Store Connect đáng tin cậy qua nhiều năm phát hành iOS.
