# Xử lý phản hồi rà soát và xác minh thay đổi trước gửi lại

## 1. App Review từ chối không đồng nghĩa phải lập tức tải một IPA mới

Khi **App Review** phản hồi rằng một phiên bản iOS không đạt yêu cầu, đội phát triển phải xác định **Apple đang cần thông tin, một thay đổi metadata, một chỉnh sửa backend, một binary mới hay bằng chứng cho việc áp dụng đúng guideline**. Phản xạ “tăng build number rồi gửi lại” có thể mở vòng review mới không cần thiết và khiến nhóm mất cơ hội trả lời trực tiếp câu hỏi đang chờ. Ngược lại, chỉ gửi lời giải thích trong khi **binary thực sự crash hoặc làm rò dữ liệu** thì không giải quyết được vấn đề.

Bài **“Xử lý phản hồi rà soát và xác minh thay đổi trước gửi lại”** thuộc chương **“Phát hành iOS”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module bao gồm thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng. Bài này giải quyết **giai đoạn sau khi Apple rà soát một submission**, không viết lại toàn bộ quá trình tạo archive, và không thao tác thật trên tài khoản App Store Connect.

Tài liệu Apple hiện hành phân biệt rõ:

- Nếu App Review **chỉ yêu cầu thêm thông tin**, hãy **trả lời trong App Store Connect**, không tự động submit lại.
- Nếu đã sửa **metadata** hoặc **cấu hình phía server/demo account** mà không đổi binary, thường có thể trả lời để Apple tiếp tục; nếu quy trình item rejection yêu cầu cập nhật/re-submit, **có thể dùng lại cùng build** theo trạng thái thực.
- Nếu lỗi nằm trong **code/binary**, sửa, tạo **build mới**, kiểm regression và gửi phiên bản đã chọn vào vòng review mới.
- Nếu submission có **một số items được chấp thuận, items khác bị từ chối**, phải giải quyết hoặc loại items bị từ chối trước khi kết thúc submission.
- Nếu **không đồng ý với kết luận**, dùng đúng luồng trao đổi/kháng nghị; kháng nghị và gửi lại là hai nhánh quyết định khác nhau.

Nguồn chính thức: [Apple — Track a submission's review status](https://developer.apple.com/help/app-review/after-submitting-for-review/review-status/), [Reply to App Review messages](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/reply-to-app-review-messages/).

### 1.1. Các mục tiêu học tập

Sau bài, người học có thể:

1. Đọc đúng **app status, submission status, item status** và nhận diện guideline/review message có dẫn chứng.
2. Chia phản hồi thành **information-only, metadata, server-side, binary, multi-item, appeal** mà không nhầm.
3. Viết phản hồi ngắn gọn, chính xác, tôn trọng reviewer, gắn **từng issue → thay đổi → cách tái hiện → evidence**.
4. Phân biệt **trả lời**, **cập nhật item**, **gửi lại**, **kháng nghị**, **xin expedited review** và **chấp nhận Bug Fix Submission offer**.
5. Lập bản đồ tác động và xác minh **build trước–sau** bằng source SHA, version/build, bundle ID, signing, dSYM UUID và SHA-256 của artifact nếu có.
6. Thiết kế **regression matrix** theo thiết bị/OS, đăng nhập, permission, app lifecycle, IAP, deep link, network và offline.
7. Ngăn bug fix phá chức năng khác hoặc lộ dữ liệu: A/B tenant, proof18MiB, `op-73`, backend dedup.
8. Xây release gate **NO_GO nếu còn P0, chưa có evidence hoặc thông tin cho App Review vẫn không tái hiện được**.
9. Theo dõi kết quả sau phản hồi/gửi lại mà không đồng nhất “reviewer đã nhận tin” với “Apple đã approve”.
10. Biết lúc nào cần yêu cầu làm rõ, kháng nghị, hoặc ưu tiên một hotfix thật sự khẩn cấp.

### 1.2. Những lời hứa không nên đưa ra

- **Không cam kết thời gian Apple phê duyệt** hoặc “gửi lại luôn được xử lý trong 24 giờ”.
- **Không khẳng định mọi rejection cần build mới**: metadata, demo credentials và server-side fix có đường giải quyết khác.
- **Không khẳng định chỉ sửa backend là luôn đủ**: backend có thể sửa triệu chứng nhưng vi phạm guideline/privacy trong client vẫn còn.
- **Không coi appeal là một bản resubmission**; nếu resubmit trong khi appeal, quy trình appeal có thể bị đóng.
- **Không cho rằng một TestFlight pass thay được App Review**, hay App Review pass thay authorization tại backend.
- **Không gửi ảnh chứng từ thật, bearer tokens, khóa ký `.p12` hoặc App Store Connect `.p8` trong response/attachments**.
- **Không gắn `PASS` cho nhánh “dự kiến reviewer sẽ thấy” nếu chưa test trên build và môi trường đã nêu**.

## 2. Fixture tự chứa: Delivery iOS 2.4.1 bị App Review đặt câu hỏi

Bài dùng ứng dụng giao nhận **Delivery** giả định. Các mã, URL, tài khoản, trạng thái bên dưới là **dữ liệu tổng hợp để học**, không phải sự kiện Apple hay log production thực.

| Thuộc tính | Giá trị trong fixture | Vai trò |
| --- | --- | --- |
| Apple platform | iOS/iPadOS, App Store Connect | Kênh đang rà soát |
| App/bundle ID | `com.example.delivery` | Danh tính app release |
| Apple Team ID | `DEMO123456` | Team giả định; không dùng thật |
| App version | `2.4.1` | `CFBundleShortVersionString` |
| Build Apple đã xét | `421` | `CFBundleVersion` của candidate cũ |
| Build nếu cần sửa binary | `422` | Candidate mới phải qua processing/review |
| Source revision cũ | `SRC-421` | Mã tham chiếu tượng trưng, **không phải Git SHA** |
| Source revision mới | `SRC-422` | Tượng trưng, chỉ dùng nhánh rebuild |
| Archive | `Delivery-421.xcarchive` | Không có archive thật trong bài |
| Exported IPA digest | `HASH-IPA-421` | Nhãn tượng trưng, **không là SHA-256** |
| Reviewer demo endpoint | `https://review-api.example.invalid` | Địa chỉ minh họa **không thể kết nối thật** |
| Review submission ID | `REV-DEMO-01` | Mã tình huống, **không là Apple ID thật** |

Bộ phản hồi mẫu (được **tạo để đào tạo**) gồm bốn loại yêu cầu, **không mặc định cùng xảy ra trong một lần review**:

- **R1 — Thông tin:** Reviewer không vào được màn scan/chứng từ vì thiếu test account và cách chọn đơn synthetic.
- **R2 — Metadata:** Screenshot quảng bá một tính năng app chưa có hoặc ghi “100% offline” trong khi giao nhận cần xác nhận server.
- **R3 — Binary:** Build421 crash khi người dùng chọn ảnh chứng từ rồi mất kết nối; cần code fix build422.
- **R4 — Privacy:** Sau A logout/B login, một thumbnail A còn hiển thị trên B. Đây là lỗi bảo mật nghiêm trọng của ứng dụng, không thể “giải thích cho reviewer bỏ qua”.

### 2.1. Tài khoản và dữ liệu bắt buộc bảo vệ

- **A** thuộc tenant `org-1`, được phép xem **order73**, có `proof-73` dung lượng **18 MiB = 18.874.368 byte** đã stage ngoại tuyến với operation ID `op-73`.
- **B** thuộc tenant `org-2`, chỉ được xem **order91**. **B GET /orders/73** phải được backend trả **403**, bất kể build có chữ ký hợp lệ.
- A có thể đã upload `op-73` thành công nhưng ACK không tới; retry **giữ nguyên operation ID**, backend tạo tối đa **một receipt `BB-73`**.
- Khi A logout/B login, callback của A, cache ảnh và dữ liệu outbox A **không được hiển thị trong UI B**.
- Khi cập nhật `421→422`, file proof 18 MiB, checksum, owner, DB/outbox và quyền Keychain phải được bảo toàn hoặc có recovery xác minh; **không được** giải quyết lỗi bằng đề nghị uninstall khi còn dữ liệu chưa ACK.

Đây là các bất biến sản phẩm phục vụ **regression tests**. **Không có PRACTICE_CONTEXT do Prime gửi** trong assignment này; các câu hỏi cuối bài sẽ nêu đầy đủ dữ kiện và không cộng dồn các nhánh độc lập.

## 3. Đọc ba cấp trạng thái App Store Connect mà không nhầm

**App status** của version, **submission status** và **item status** không đồng nhất. Một submission có thể chứa **app version** và các items khác như In-App Event/IAP/asset pack. Một app version đã được `Accepted` trong submission **chưa thể publish** nếu các items khác cùng submission vẫn `Rejected` và chưa được xử lý.

### 3.1. Bảng trạng thái trọng yếu

| Trạng thái hiển thị | Ý nghĩa thực tế | Hành động |
| --- | --- | --- |
| `Ready for Review` | Đã chuẩn bị/đưa item vào draft, chưa gửi đến App Review | Kiểm metadata/build, `Submit for Review` khi đủ |
| `Waiting for Review` | Apple nhận submission, chưa bắt đầu xem xét | Theo dõi; có giới hạn sửa |
| `In Review` | Apple đang review | Trả lời yêu cầu qua App Review; không sửa IPA lén |
| `Unresolved Issues` | Có ít nhất một item bị từ chối trong submission | Mở item-level details, resolve từng issue |
| `Rejected` (app version) | Apple không chấp nhận app version/binary/issue được nêu | Phân loại metadata/server/binary và xử lý |
| `Metadata Rejected` | Metadata không đạt | Sửa metadata/giải thích; cùng build có thể được dùng lại |
| `Accepted` (item) | Item này được chấp thuận, item khác có thể chưa | Đừng tự coi submission đã completed |
| `Developer Rejected` | Chính developer đã rút build/submission khỏi review | Không đổ là Apple từ chối; resubmit khi sẵn sàng |
| `Invalid Binary` | Binary không đạt tiêu chuẩn xử lý | Upload/chọn binary đáp ứng yêu cầu |
| `Pending Developer Release` | Được duyệt nhưng developer chưa phát hành | Chọn release options |
| `Ready for Distribution` | Đã được chấp nhận và sẵn sàng phân phối theo policy/agreements | Kiểm storefront/regions, không giả mọi user đã cập nhật |

Nguồn: [App and submission statuses](https://developer.apple.com/help/app-store-connect/reference/app-information/app-and-submission-statuses/), [Manage a submission with unresolved issues](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/manage-a-submission-with-unresolved-issues/).

### 3.2. State machine xử lý sau review

~~~mermaid
flowchart TD
 A["Review message with guideline + item"]
 B{"What kind of issue?"}
 C["Information/demonstration only"]
 D["Metadata or safe server-side correction"]
 E["Binary bug requires new build"]
 F["Some items rejected, others accepted"]
 G["Disagreement with decision"]
 H["Reply to App Review with evidence"]
 I["Edit item/metadata; reply or resubmit as required"]
 J["Fix source → new build → verified tests"]
 K["Edit/remove rejected items → resubmit items"]
 L["Ask clarification / App Review Board appeal"]
 M["Track actual ASC review/submission status"]
 A --> B
 B -->|Information| C --> H --> M
 B -->|Metadata/server| D --> I --> M
 B -->|Binary| E --> J --> M
 B -->|Mixed items| F --> K --> M
 B -->|Disagreement| G --> L --> M
~~~

**Sơ đồ là định hướng quyết định, không phải tự động bấm một nút Apple.** Khi đang appeal, việc submit build mới có thể làm appeal bị đóng. Một `Bug Fix Submission` được **Apple nêu rõ** có đường xử lý riêng (mục sau). Với `Unresolved Issues`, UI có các nút `Resolve/Edit/Add for Review/Resubmit to App Review` theo trạng thái, khác reply-only question.

## 4. Thu thập một review message thành issue card có thể kiểm chứng

Khi nhận email “Your app has unresolved issues”, không làm việc từ tiêu đề email. **Mở App Store Connect → Apps → app → App Review → submission/issue**, đọc toàn văn guideline citation, item bị ảnh hưởng, mô tả, screenshot hoặc attachment Apple gửi và từng câu hỏi. Không đoán toàn bộ nội dung từ mã guideline.

### 4.1. Schema nội bộ cho một issue

~~~yaml
reviewCase: "REV-DEMO-01"
appVersion: "2.4.1"
reviewedBuild: "421"
reviewedBundleId: "com.example.delivery"
reviewedItem: "iOS App Version"
appleGuideline: "2.1 (fixture; verify actual message)"
issueType: "INFORMATION"
reviewerObservation: "Cannot enter proof upload without a demo account"
reproductionEnvironment: "NOT_PROVIDED"
owner: "ios-release"
requestedClarification: "demo account and navigation steps"
codeChangeRequired: false
metadataChangeRequired: false
serverChangeRequired: false
evidenceStatus: "NOT_RUN"
responseStatus: "NOT_SENT"
resubmitDecision: "REPLY_ONLY_PROVISIONAL"
~~~

- `reproductionEnvironment` không được điền máy/iOS version nếu reviewer chưa cung cấp; có thể ghi “unknown, request clarification”.
- `guideline` phải trích **mã Apple thật của message cụ thể**, không lấy bảng ví dụ rồi mặc định.
- `codeChangeRequired` là kết quả điều tra, **không kết luận chỉ từ screenshot**.
- `responseStatus` ghi `NOT_SENT` cho tới khi có message receipt trong ASC; email được soạn trên máy chưa là câu trả lời.
- Nếu ticket có nhiều guideline/items, dùng **nhiều issue cards** và map chung submission ID, không gộp mọi thay đổi thành một “fix review”.

### 4.2. Traceability table

| Issue | Bằng chứng Apple gửi | Giả thuyết cần test | Chuyển loại |
| --- | --- | --- | --- |
| R1 không đăng nhập | Message/screenshot login | Demo account hết hạn/role sai/backend demo down | Info hoặc server-side |
| R2 screenshot | Guideline/metadata field bị đánh dấu | Claim khác bản thực | Metadata |
| R3 crash upload | Crash timestamp/repro steps/OS nếu có | Swift concurrency/file URL/UploadSession | Binary |
| R4 thumbnail A trong B | Screenshot/video/timeline A→B | Cache owner/epoch, view reuse, repository | Binary + privacy/security backend verification |

**Không tái hiện được** là một trạng thái cần làm rõ, không phải bằng chứng Apple sai. Hỏi đúng device/iOS/steps/log nếu thiếu; đồng thời kiểm bản **Apple đã review** chứ không kiểm nhầm local debug.

## 5. Cây quyết định: khi nào trả lời, khi nào gửi lại?

Bảng sau được đối chiếu với [Apple: Track review status](https://developer.apple.com/help/app-review/after-submitting-for-review/review-status/), [Reply messages](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/reply-to-app-review-messages/), [Manage unresolved issues](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/manage-a-submission-with-unresolved-issues/).

| Loại phản hồi | Có thay byte binary? | Hướng ưu tiên | Điều kiện kiểm |
| --- | --- | --- | --- |
| Reviewer hỏi tính năng/đường dẫn | **Không** | **Reply to App Review**, hướng dẫn bước cụ thể | Reviewer access, demo data, note/screenshot |
| Demo account sai quyền hoặc hết hạn | **Không** nếu backend sửa được | Sửa account/server, **reply** | Login và đầy đủ tính năng trên chính build |
| Screenshot/mô tả metadata sai | **Không** | Sửa metadata, reply/cập nhật submission theo UI | Tất cả locale/device screenshots đúng |
| Backend server flag sai | **Không** nếu client không cần đổi | Fix có regression, reply | Client review build, authorization/data safety |
| Binary crash/bug UI/offline | **Có** | Build mới `422`, QA, chọn build mới, submit lại | Real signed build/device E2E |
| New capability/entitlement needed | **Có** | Archive/export mới, signing/profile/QA | Exact Team/App ID/nested code |
| Rejected IAP/In-App Event item riêng | Tùy item | Edit/remove item, `Update Review`/Resubmit theo UI | Không bỏ dở accepted items |
| Không đồng ý một guideline | Chưa quyết định | Clarify qua Reply; hoặc **appeal** chính thức | Dẫn guideline, facts, evidence |
| Apple hỏi thông tin bổ sung | **Không** khi không có lỗi khác | Reply, **không cần resubmit** | Theo dõi response |
| Apple cho `Bug Fix Submission` cụ thể | **Không nhất thiết** | Có thể chấp nhận qua reply, **không resubmit** | Đúng điều kiện Apple nêu; fix ở bản kế |
| Cần ưu tiên vì critical bug/event | Tùy fix | Submit đủ rồi request expedited riêng | Apple quyết định, không hứa approval |

**Nhấn mạnh:** Nếu error chỉ ở metadata, **có thể dùng lại cùng build** sau khi sửa. Nếu Apple yêu cầu new binary, không cố dùng cùng `421`; upload build mới hợp lệ và review lại. Nếu Apple nói “provide additional information” thì reply, vì **resubmit khởi động một vòng review mới và đóng đường trả lời của vòng cũ** theo hướng dẫn Apple.

## 6. Trả lời App Review: có cấu trúc, đủ tái hiện và không để lộ thông tin thật

Theo [Apple: Reply to App Review messages](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/reply-to-app-review-messages/), người có vai trò Account Holder, Admin hoặc App Manager đủ quyền có thể vào phần `App Review`, chọn submission đang có issue, `Resolve → Reply to App Review`, kèm file khi cần. UI và tên nút có thể thay đổi; luôn đối chiếu với trạng thái tài khoản.

### 6.1. Mẫu phản hồi tiếng Anh cho trường hợp thiếu demo access (fixture)

~~~text
Hello App Review Team,

Thank you for reviewing Delivery 2.4.1 (build 421).

Regarding the question about accessing the proof upload flow:
1. Open the installed build 421 and choose Sign in.
2. Use the reviewer demo credentials provided in the
   App Review Information fields for this version.
3. Open Orders > Sample order 73 > Add proof.
4. Choose the supplied synthetic sample image and select Save.
5. To test offline behavior, turn off connectivity after
   staging the image, then reconnect and reopen the order.

The demo environment has been checked with this exact build
and will remain available during the review. It contains
synthetic orders only and does not allow real deliveries.

Please let us know the device/iOS version or exact screen
if you encounter a different result.

Thank you.
~~~

Đây là **mẫu nội dung** chứ không phải tin đã gửi. Các bước chỉ được giữ nguyên nếu nhóm đã **thử được đúng trên binary Apple đang review**, backend demo khả dụng và reviewer có quyền truy cập. Đừng cam kết “checked” khi `status=NOT_RUN`; lúc đó phải điều tra trước hoặc thay câu bằng sự thật.

### 6.2. Mẫu phản hồi sau sửa bug trong build mới (fixture)

~~~text
Hello App Review Team,

Thank you for the detailed report on the proof-upload crash
in Delivery 2.4.1 (reviewed build 421).

We reproduced the issue by staging a synthetic proof,
disconnecting the network, and reopening the upload screen.
We fixed the file-lifetime and session-ownership handling
in new build 422.

Verification performed on build 422:
- Reproduced the original steps without a crash.
- Tested offline and reconnect behavior on supported devices.
- Confirmed proof staging and recovery after app restart.
- Confirmed account B cannot view account A's staged proof.
- Confirmed the backend rejects account B accessing order 73.

We uploaded build 422 and selected it for this submission.
The demo account and step-by-step review notes are updated.

Thank you for reviewing the corrected build.
~~~

Trong tình huống có **actual evidence**, mẫu này hữu ích; nhưng khi chưa chạy tests, không được viết “confirmed” hay “uploaded”. Ghi rõ **build 421 trước / build 422 sau**, và kết quả test cùng liên kết chứng cứ redacted. Reviewer cần hướng dẫn tái hiện hơn là một changelog 15 trang không rõ mục tiêu.

### 6.3. Bộ câu hỏi nội bộ trước khi ấn Reply

- Có đúng guideline, app version, item và số build Apple nêu trong message?
- Chúng ta đã đọc **toàn bộ** phản hồi/attachments, không chỉ một ảnh chụp cắt mất ngữ cảnh?
- Các bước reviewer sẽ thực hiện **bắt đầu từ trang mở app** và có data synthetic cần thiết?
- Demo account có quyền đủ nhưng **không** là production admin, và password chỉ ở ô review được phân quyền?
- Đường links/QR code/backend demo có thật, hoạt động trên thiết bị reviewer, không dùng địa chỉ nội bộ/VPN không nêu trước?
- Nếu yêu cầu review video/document, nội dung có redaction ảnh khách hàng, token, location thật?
- Người trả lời có role và contact info; trạng thái gửi đã xác nhận sau click?
- Mọi issue khác trong submission đã được xử lý trước khi quyết định resubmit chưa?

## 7. Demo account và reviewer environment: cấu hình sao cho reviewer tái hiện được

Theo [Apple: App Review Information](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information), App Review có các trường contact, notes, thông tin demo account khi cần. Demo account phục vụ review phải **dùng được xuyên quá trình review**, không tự hết hạn giữa lúc Apple đang thử. Không đồng nghĩa phải tắt MFA/safety của toàn bộ hệ thống hoặc đưa tài khoản khách hàng thật.

### 7.1. Đường đi an toàn cho Delivery

1. Backend tạo **tenant synthetic** `review-org` và users `reviewer-a`/`reviewer-b` với scope giới hạn, **không truy cập production customer records**.
2. Seed order73/order91 **dữ liệu giả** để reviewer thấy đủ flow. Nếu cần chứng từ 18 MiB, dùng ảnh/byte fixture không có PII.
3. Đảm bảo API reachable qua HTTPS từ mạng công cộng phù hợp; không chặn Apple bằng geo/IP allowlist không được công bố hoặc yêu cầu VPN nội bộ.
4. Nếu app thật có MFA, OTP, hardware camera/QR đặc biệt, thiết kế **demo mode được Apple chấp thuận** hoặc hướng dẫn reviewer theo policy, không tạo backdoor.
5. Reviewer credentials đặt trong **App Review Information** có quyền, không trong screenshots public hoặc crash logs.
6. Cài build421/422 qua kênh phù hợp, dùng account và flow thật để kiểm màn vào đơn, chọn ảnh, offline rồi reconnect.
7. Ghi thời gian bảo đảm availability và on-call; account không bị reset giữa các ca review hoặc rate-limit vô căn cứ.
8. Sau review, rotation/revoke demo access theo governance, **không xóa nhầm environment đang cần cho build tiếp theo**.

### 7.2. Các lỗi demo environment thường bị hiểu lầm là bug client

| Vấn đề | Dấu hiệu reviewer thấy | Kiểm/chữa đúng |
| --- | --- | --- |
| Demo account hết hạn | Login 401/invalid credentials | Cấp account hợp lệ và trả lời |
| Scope không có đơn mẫu | Màn rỗng/403 | Seed đúng synthetic resources, test authorization |
| Endpoint cần VPN | Timeout trên mạng Apple | Cấu hình server access có kiểm soát |
| Feature flag disabled | Nút tính năng không hiện | Bật có scope cho demo, test cùng binary |
| Backend maintenance | 5xx/empty screen | Restore service, monitoring, E2E |
| App Attest bị cấu hình fail-closed trên unsupported test device | Request bị từ chối dù account hợp lệ | Xác minh provider signals, policy hỗ trợ/fallback đúng, không tắt mọi auth |
| CAPTCHA/MFA không thể hoàn thành | Reviewer dừng ở màn login | Cung cấp cách được Apple chấp thuận, không leak secrets |
| Test IAP không thấy sản phẩm | Paywall trống/không mua | Kiểm StoreKit sandbox, product status/review notes |
| URL demo `example.invalid` | Không thể kết nối theo thiết kế | Thay bằng endpoint hợp lệ trước khi gửi thật |

**Không “fix” bằng bypass server 403 cho mọi tester**. B từ `org-2` vẫn phải bị 403 với `/orders/73`; reviewer có thể cần hai demo accounts để thấy cả positive và negative flow, hoặc review-only synthetic orders được phép. Khả năng review đầy đủ và nguyên tắc least privilege **không đối nghịch**.

## 8. Metadata Rejected: sửa mô tả, screenshots, privacy notes mà không tự đổi binary

Apple có thể từ chối metadata như screenshot mô tả sai, URL privacy/support hỏng, quảng cáo tính năng chưa tồn tại, ngôn ngữ địa phương không đúng, age rating/rights/data collection thiếu hoặc IAP trình bày mơ hồ. [App Review Guidelines — 2.3 Accurate Metadata](https://developer.apple.com/app-store/review/guidelines/) yêu cầu nội dung chính xác; [Reply to App Review](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/reply-to-app-review-messages/) cho phép xử lý metadata và dùng lại **cùng build** nếu phù hợp.

### 8.1. Quy trình xử lý issue R2

- Mở **version metadata field và locale** bị Apple nêu, lưu version “trước” (không lưu customer PII).
- Kiểm chức năng thật trên **build đã review**; screenshot phải mô tả app đang chạy, không thiết kế màn hình hư cấu.
- Sửa screenshot/text/subtitle/release note/URL/age-rating/privacy information theo item có quyền edit.
- Nếu App Store Connect đang khóa metadata trong `Waiting for Review/In Review`, làm theo thao tác **remove/resubmit** được Apple cho phép chứ không cố sửa bằng API ngoài quy trình.
- Với issue `Metadata Rejected` mà Apple chỉ cần sửa content, giữ **binary build421** nếu chưa có yêu cầu code change.
- Trả lời cụ thể trường/locale đã cập nhật và hướng dẫn reviewer kiểm. Nếu item đã `Rejected` trong submission cần `Edit/Add for Review/Resubmit`, thao tác đúng nút; **reply-only không giải quyết item-level review status khi quy trình yêu cầu resubmit**.
- Xác minh lại mọi locale/device screenshot sizes và việc metadata mới không nói quá chức năng trong build.
- Không sửa release binary chỉ để thay ảnh App Store, trừ khi ảnh bên trong binary/app UI cũng sai.

### 8.2. Các câu claim cần xem xét bằng chứng

| Claim trước review (fixture) | Vì sao dễ bị reject | Hướng sửa |
| --- | --- | --- |
| “Hoạt động 100% offline” | Upload/receipt vẫn cần network | “Lưu chứng từ khi offline, đồng bộ lại khi có mạng” |
| “Không thu thập dữ liệu” | App gửi vị trí/trạng thái/analytics có điều kiện | Mô tả privacy đúng actual flow, SDK và App Privacy details |
| “Hỗ trợ mọi iPhone” | Deployment target/device capabilities giới hạn | Ghi hỗ trợ tương ứng |
| “Giao hàng miễn phí” | Phí có điều kiện/dịch vụ ngoài app | Giải thích rõ phạm vi, pricing/metadata |
| “Chứng từ được xóa ngay” | Outbox giữ cho tới ACK/reconciliation | Nêu retention/rule thực tế |
| Screenshot hiển thị paywall không tồn tại | Không giống build | Chụp đúng UI phiên bản submitted |
| Privacy policy URL trả 404 | Apple không thể kiểm chính sách | URL hợp lệ/đủ nội dung và accessible |

**Metadata sửa được không đồng nghĩa ngay lập tức được duyệt**. Kiểm App Review message/`Unresolved Issues` status theo Apple; không tuyên bố `READY_FOR_DISTRIBUTION` trước khi thực sự hiện trạng thái ấy.

## 9. Server-side fix: khi có thể trả lời mà chưa cần upload lại

Nếu reviewer không đăng nhập được do API unavailable, demo data chưa seed, feature flag server cấu hình sai hoặc account review bị chặn, nhóm có thể sửa backend mà **không đổi IPA**. Theo [Apple review status guidance](https://developer.apple.com/help/app-review/after-submitting-for-review/review-status/), khi issue được xử lý bằng server-side adjustments hoặc cung cấp demo credentials, **trả lời trực tiếp** thay vì tự động mở review mới.

### 9.1. Phân biệt “config fix” với “che bug”

Ví dụ R1: màn login build421 gửi đúng request, backend trả 401 vì reviewer account hết hạn. Tạo account hợp lệ và test build421 là fix server. Nhưng nếu build421 lưu refresh token vào Keychain sai group khiến app logout vòng lặp, việc liên tục đổi token trên backend **không sửa root cause binary** — cần build mới.

~~~mermaid
flowchart TD
 A["Reviewer cannot log in"]
 B{"Same reviewed build + valid credentials on device succeeds?"}
 C["Check server/account flags/network availability"]
 D["Check client auth/Keychain/redirect and release signing"]
 E{"Server-only correction reproducible and safe?"}
 F["Fix server + E2E + reply with exact steps"]
 G["Fix client → new build → full regression"]
 A --> B
 B -->|No| D --> G
 B -->|Yes/conditional| C --> E
 E -->|Yes| F
 E -->|No| G
~~~

### 9.2. Những thứ phải regression ngay cả khi IPA không đổi

- Contract API của **chính build421**: request/response schemas/HTTP status vẫn tương thích với production users 420.
- Bất biến tenant: A `org-1` được quyền order73, B `org-2` vẫn **403**.
- Retry upload `op-73` sau ACK-loss không tạo receipt duplicate.
- Demo feature flag chỉ bật trong environment được duyệt, không bypass production authorization.
- Expiration/lifecycle của reviewer demo session, password rotation, limits, rate limiting/antiabuse.
- Data retention và local privacy không bị thay logic server hoặc remote config.
- Nếu reviewer report `crash` thực trong code, server fix chỉ coi đã giải quyết khi reproduced root cause và chứng minh không cần client code change; không giả định.

### 9.3. Server-side rollback và nguy cơ “review pass, user fail”

Một flag bật cho demo tenant nhưng production user vẫn thất bại có thể khiến review không phản ánh hành vi thật. Vì vậy test **hai đường**: reviewer environment với synthetic data và production-like contract theo đúng permissions. Không tắt một server authentication requirement chỉ khi User-Agent có chữ “App Review”; client headers spoof được.

## 10. Binary bug: sửa code bắt buộc tạo candidate mới và kiểm lại đúng build

Nếu build421 crash ở `proof.add` do `URLSession` callback/Swift concurrency, nếu màn B hiển thị thumbnail A hoặc nếu `NSCameraUsageDescription` thiếu trong app bundle thì sửa source/config, **Archive Release** thành build422, xác minh signing/entitlements/nested code và upload đúng build mới.

### 10.1. Quy trình 421 → 422

1. Lưu **rejection screenshot/message/guideline** cho `421` và chuỗi tái hiện cũ.
2. Viết test **fail trên 421** nếu có thể với dữ liệu synthetic, OS/thiết bị representative.
3. Chẩn đoán **root cause**, không chỉ thêm `try?` để nuốt exception hoặc xóa pending outbox.
4. Sửa Swift/UIKit/SwiftUI/DB/permissions/config; xem mọi chỗ cùng code path bị ảnh hưởng.
5. Chạy unit/integration, compiler/concurrency analysis, UI và backend contract tests.
6. Tăng `CFBundleVersion` để upload **build mới** khi build cũ đã processed/used; giữ cùng `CFBundleIdentifier` và version record `2.4.1` nếu đúng policy.
7. Tạo **Release archive device** với Xcode/SDK/Team đã được kiểm; lưu source SHA.
8. Kiểm signed entitlements/`codesign`, dSYM UUID, privacy manifest, API endpoint và build number.
9. Xuất IPA theo App Store Connect method/hoặc upload bằng workflow được hỗ trợ, lưu **actual artifact digest** khi có.
10. Cài **Apple-processed build422** qua TestFlight nếu quy trình cho phép, test trên iOS/device matrix.
11. Kiểm **update build421→422**, preserve `proof-73`/`op-73` và account A/B isolation.
12. Chọn chính xác build422 cho submission mới và gửi lại **sau khi mọi vấn đề đã nêu được giải quyết**; ghi response dẫn chứng.

### 10.2. Những gì build number không giải quyết

- Nếu App Store Connect `Failed` trong **build processing** chứ không phải review accepted, hướng dẫn Apple có trường hợp **được dùng lại build number** khi upload lại; không khẳng định mọi lỗi upload luôn buộc tăng. [Apple: View builds and metadata](https://developer.apple.com/help/app-store-connect/manage-builds/view-builds-and-metadata/).
- Nếu app version bị `Invalid Binary` do SDK/privacy/signature, cần chọn/upload binary đủ điều kiện; **đổi number mà giữ lỗi không giúp gì**.
- Nếu reviewer nói mô hình tính phí không phù hợp `3.1`, việc tăng build không tự sửa guideline.
- Nếu Team/App ID/Keychain access group đổi nhầm, bản mới có thể **không cập nhật được hoặc mất quyền truy cập dữ liệu cũ**. Kiểm migration/signing đúng thiết bị/kênh.
- Nếu source code sửa nhưng job upload **lấy IPA của 421**, reviewer vẫn nhận bug cũ; verify build string/source/hash/ASC build ID ở mọi chặng.

## 11. Submission nhiều item: Accepted và Rejected đồng thời phải xử lý riêng

Apple cho phép submission bao gồm app version và items như **In-App Event, In-App Purchase/subscription, asset pack hoặc custom product page** tùy loại. Khi một item bị từ chối, submission chuyển `Unresolved Issues`; **tất cả items phải được Accepted, hoặc rejected items được xử lý/loại bỏ phù hợp**, trước khi coi submission hoàn tất. [Apple: Manage unresolved issues](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/manage-a-submission-with-unresolved-issues/).

### 11.1. Ví dụ submission giả

~~~text
Submission REV-DEMO-MULTI
- iOS App Version 2.4.1 build421: Accepted
- In-App Event "Delivery Week": Rejected (metadata)
- Subscription "pro_access": Rejected (information incomplete)

Submission status: Unresolved Issues
Release decision: NOT COMPLETED / NO_GO

Paths:
A. Edit and resolve rejected items, then Resubmit to App Review.
B. Remove rejected items when business accepts releasing
   approved app-only items, then follow Apple submission flow.
~~~

**Không kết luận App Store app có thể publish** vì chỉ thấy app version `Accepted`. Apple docs nêu có thể **xóa rejected items** và tiến tới phát hành những items đã Accepted; nhưng nếu business requirement đòi sự kiện hoặc subscription cùng app, loại đi có thể phá sản phẩm. Cần owner quyết định scope, không tùy ý bỏ để “lấy màu xanh”.

### 11.2. Ràng buộc UI của Unresolved Issues

Theo hướng dẫn Apple hiện hành:
- Trong `Unresolved Issues`, không thêm items mới tùy tiện.
- `Resolve → Edit` rejected item, sửa và `Add for Review`/`Update Review` theo loại item, sau đó `Resubmit to App Review`.
- Có giới hạn **mỗi item được edit một lần trước một lần resubmit** trong workflow hướng dẫn; chuẩn bị kỹ trước khi lưu.
- Item đã remove có thể **không thêm lại vào cùng submission**; phải hiểu hậu quả trước khi xóa.
- Nếu các rejected items được remove hết, submission có thể trở về trạng thái completed/ready cho các accepted items.
- Với **IAP/subscription**, cần kiểm exact product ID, localization, screenshot, review metadata, sandbox access và submitted item relations; không sửa bằng cách tự cấp entitlement server khi product chưa approved.

### 11.3. Quyết định bảo mật khi rejected item là IAP

Một subscription `pro_access` bị từ chối vì screenshots/metadata sai là **item review issue**, không phải giấy phép cho server cấp quyền Pro vô điều kiện. App phải verify StoreKit transactions/entitlements và account ownership, không “hardcode Pro=true” để reviewer vào màn premium. Nếu rejected item ảnh hưởng mandatory flow, chọn sửa item và gửi lại thay vì loại nó rồi quảng cáo tính năng không còn mua được.

## 12. Không đồng ý với kết luận: hỏi lại, cung cấp chứng cứ hay App Review Board appeal?

App Review có thể hiểu sai một luồng nghiệp vụ phức tạp, hoặc nhóm phát triển chưa giải thích được vì sao một hành vi đáp ứng guideline. Khi **không đồng ý**, hai bước có mục đích khác nhau:

- **Clarification/reply:** hỏi cụ thể guideline, screenshot/steps hoặc cung cấp business context để App Review xem lại/giải thích. Đây là luồng trao đổi về **submission hiện tại**.
- **Formal appeal:** khi muốn **tranh luận quyết định từ chối/loại bỏ** bằng lập luận rằng sản phẩm đáp ứng guideline, gửi yêu cầu tới **App Review Board** theo luồng kháng nghị, không dùng Reply như biểu mẫu kháng nghị chính thức.

Theo [Apple: Contact App Review](https://developer.apple.com/help/app-review/after-submitting-for-review/contact-app-review/) và [Appeal to App Review Board](https://developer.apple.com/help/app-review/after-submitting-for-review/appeal-to-the-app-review-board/), một appeal nên trích guideline bị áp dụng, giải thích **từng điểm** và đưa bằng chứng liên quan; **không** appeal một yêu cầu đơn thuần “cần thêm thông tin”.

### 12.1. Đặt câu hỏi đúng

~~~text
Subject context: Delivery iOS 2.4.1, reviewed build 421.

Hello App Review Team,

Thank you for your review. We would like to clarify
the observation associated with the cited guideline.

The offline proof flow keeps the file locally until the
server confirms receipt; the user does not need network
access to stage a proof, but final synchronization does.

Could you confirm whether the concern relates to
(1) our App Store description claiming "100% offline",
(2) the app's behavior when network access is unavailable,
or (3) another step in the review flow?

We can provide synthetic test data and a short recording
of the exact steps if helpful.

Thank you.
~~~

Nội dung trên chỉ **mẫu** cho trường hợp message còn mơ hồ, chưa gửi. Nếu Apple đã chỉ rõ claim “100% offline” sai, nên **sửa metadata** thay vì cố tranh cãi bằng cách dùng một câu dài để che việc marketing gây hiểu lầm. Nếu thực sự có crash, phải sửa crash chứ không đổi lời mô tả để bỏ qua.

### 12.2. Khi dùng appeal

Một formal appeal nên có:
1. App identity, version/build và **quyết định cụ thể** đang tranh chấp.
2. Guideline chính xác được trích từ message.
3. Lập luận theo từng yêu cầu: app làm gì, vì sao phù hợp, dẫn bằng chứng.
4. Evidence (synthetic screenshots, video, reviewer access, logs đã redact) xác thực được.
5. Các hạn chế/edge cases được nêu trung thực, không nói sai “toàn bộ tính năng có sẵn”.
6. Nếu có luật hoặc giấy phép liên quan, chứng cứ/phê duyệt phù hợp; không tự khẳng định ứng dụng được miễn trừ.

**Không vừa appeal vừa resubmit để “tăng cơ hội”**: Apple hướng dẫn việc resubmit khởi tạo review mới và appeal hiện tại bị đóng. Nếu đã sửa lỗi và submit build mới, không nên appeal một rejection cũ như thể vẫn chưa xử lý.

## 13. Bug Fix Submission: chỉ dùng nếu Apple chủ động đề nghị

Apple có cơ chế đặc biệt **Bug Fix Submission offer** cho **bản cập nhật của ứng dụng đã từng được duyệt**, khi phát hiện những vấn đề **không liên quan pháp lý hoặc an toàn** mà Apple cho phép nhóm giải quyết ở lần cập nhật tiếp theo. Đây **không** phải “mọi lỗi đều được trì hoãn”.

Theo [Apple: Accept Bug Fix Submission offers](https://developer.apple.com/help/app-review/after-submitting-for-review/bug-fix-submissions):

1. Đọc nguyên văn review message; chỉ khi Apple viết rõ submission **eligible to resolve identified issues in next update** mới có offer.
2. Product/security/release owner đánh giá các issues được phép trì hoãn và commitments.
3. Nếu chấp nhận, **reply trực tiếp** rằng nhóm muốn Apple phê duyệt bản hiện tại và sẽ sửa những items bị hoãn ở update kế tiếp.
4. **Không resubmit cùng lúc**: Apple nói resubmit mở review mới, không dùng được offer theo đường ưu tiên này.
5. Theo dõi **Apple confirmation/approval**; một message “we accept” chưa phải `APPROVED`.
6. Bản cập nhật kế tiếp **phải sửa các issues đã trì hoãn**; Apple sẽ kiểm và không cho trì hoãn lặp lại.

### 13.1. Quyền sản phẩm khác quyền Apple

Một upload `op-73` tạo hai receipt hoặc B thấy ảnh A là **nguy cơ dữ liệu/quyền riêng tư nghiêm trọng**; dù có một offer chung, đội ngũ vẫn phải áp **security NO_GO** theo chính sách nội bộ. Không dùng “Apple cho qua” để hợp thức hóa rò rỉ tenant, dữ liệu chứng từ hoặc sai giao dịch. Với bug được phép defer, hãy ghi owner, planned fix version, severity và acceptance tests để không quên.

### 13.2. Không tự coi App Review “sẽ chấp nhận nếu là hotfix”

| Tình huống | Có đường Bug Fix offer? |
| --- | --- |
| Build là **app đầu tiên**, chưa từng approved | **Không đủ điều kiện** theo tài liệu |
| Update của app đã approved, Apple **không** nêu offer | Không tự suy có |
| Apple nêu offer đúng điều kiện | Có thể xem xét và reply accept |
| Vấn đề pháp lý/an toàn | Không thuộc phạm vi offer được mô tả |
| Issue đã defer ở previous update | Không được defer lại lần kế |
| Team đã resubmit build mới | Không giữ trạng thái appeal/offer cũ bằng lời nói |

## 14. Xin expedited review: request sau khi submit, không phải đường bỏ qua kiểm thử

Trong tình huống **bug nghiêm trọng ảnh hưởng người dùng** hoặc app cần phát hành sát một sự kiện có thời điểm cụ thể, Apple cho phép **request expedited review** nhưng **không bảo đảm được chấp thuận** và không thay App Review Guidelines. Theo [Apple: Request an expedited review](https://developer.apple.com/help/app-review/after-submitting-for-review/request-expedited-review):

- Submission **phải được gửi vào App Review trước** khi xin expedite.
- App Store Connect `App Review Information` cần đủ reviewer notes, demo account/demonstration và contact information.
- Điền form riêng `Request an Expedited App Review`, chọn app/platform và nêu bối cảnh khẩn cấp thật.
- Với critical bug, ghi chính xác ảnh hưởng, mitigation, user impact, bản fix đã được verify.
- Với event-related app, ghi tên sự kiện, **ngày cụ thể** và mối liên hệ của ứng dụng; đặt release schedule nếu cần.
- Apple quyết định theo mức độ và khả năng xử lý, nên **không** hứa “được review trong 1 giờ”.

### 14.1. Khi không nên xin expedite

- Team quên chuẩn bị screenshots/demo credential và muốn chữa bằng “ưu tiên”.
- Build mới vẫn crash hoặc tenant security test chưa chạy.
- Công việc bình thường theo sprint không có sự kiện/critical issue cụ thể.
- Chỉ không hài lòng với outcome review (phải dùng clarification/appeal).
- Đã xin expedite nhưng chưa **submit** vào review.
- Dùng lời “khẩn cấp” sai thực tế để qua quy trình, gây rủi ro uy tín.

### 14.2. Bug fix nghiêm trọng vẫn phải bảo vệ installed users

Nếu update nhằm chặn leak A→B, team có thể chủ động cô lập feature bằng server flag **không cho phép tiếp tục leak**, rồi phát hành build mới, kiểm owner/cache/tenant theo E2E và xin expedite nếu đủ điều kiện. Nhưng **không** xoá hết pending proof18MiB, tắt auth hoặc yêu cầu uninstall làm mất dữ liệu để giảm thời gian review.

## 15. Rút khỏi review: `Developer Rejected` là quyết định của team, không phải Apple reject

Apple cho phép remove app version/submission khỏi review ở một số trạng thái. Khi làm vậy, app chuyển sang **`Developer Rejected`**; nếu submit lại, vòng review sẽ bắt đầu từ đầu. Theo [Apple: Remove a submission from review](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/remove-a-submission-from-review/), việc cancel một submission có thể khiến những items đã `Accepted` trong submission cũng phải được submit lại.

### 15.1. Khi cân nhắc rút chủ động

- Tự phát hiện build đang xét có **lỗi P0** ảnh hưởng customer data, phải rút/khắc phục trước public release.
- Cần thay binary khác, Apple state không cho edit build trực tiếp khi `In Review`.
- Metadata/provisioning/SDK error nghiêm trọng và sẽ không thể xử lý chỉ bằng reply.
- Team muốn thay scope submission nhiều items mà cần reset review.
- Vấn đề không thể bảo đảm reviewer có dữ liệu thử nghiệm và deadline nội bộ không cho phép dùng artifact ấy.

### 15.2. Hệ quả cần ghi vào ticket

~~~text
Before: Submission REV-DEMO-01 = In Review, app build421
Action: Developer removes/cancels the review submission
After: App version status may become Developer Rejected
Impact: A later submission starts a NEW review;
        previously accepted items may need resubmission.
Not evidence: "Apple rejected due to a technical problem"
~~~

Không rút chỉ vì reviewer chưa trả lời trong thời gian kỳ vọng, đặc biệt khi Apple đang hỏi clarifying info: một reply đúng có thể giải quyết sớm hơn. Mọi hành động ảnh hưởng review cần product/release owner phê duyệt; user của bài không yêu cầu thực sự thao tác trong App Store Connect.

## 16. Phân loại guideline thường gặp: giải đúng nguyên nhân, không gắn nhãn tùy tiện

Theo [Apple App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/) và [Apple: Avoiding common issues](https://developer.apple.com/app-store/review/), các nhóm sau thường cần được kiểm. **Mã guideline phải lấy từ message Apple thực tế**; không khẳng định mọi lỗi login thuộc `2.1`, mọi lỗi privacy thuộc `5.1` hay “mã nào đó luôn dẫn tới một action”.

| Nhóm | Ví dụ issue | Kiểm/sửa phù hợp |
| --- | --- | --- |
| `2.1 App Completeness` | Crash, placeholder, broken link, reviewer không vào được tính năng | Reproduce real reviewed build, fix code hoặc demo/server access |
| `2.3 Accurate Metadata` | Screenshot/claim sai app, icon/name không liên quan | Sửa nội dung/locale, kiểm app behavior |
| `2.5 Software Requirements` | SDK/OS/feature behavior không đúng policy | Validate SDK, binary, platform APIs, security |
| `3.1 Payments` | In-app digital goods/payment implementation/metadata không hợp lệ | Xác định hàng hóa/kênh/region, StoreKit và chính sách mới nhất |
| `4.2 Minimum Functionality` | App không có giá trị đủ hoặc chỉ bọc website | Phân tích utility/UX native, không sửa bằng marketing |
| `4.8 Login Services` hoặc những yêu cầu login liên quan trong guideline đang có hiệu lực | Quyền đăng nhập và tài khoản/SSO | Đọc exact guideline và exception, test flows |
| `5.1 Privacy` | Thu thập dữ liệu không minh bạch, consent, account deletion, lộ dữ liệu | Client/backend/privacy manifest/metadata và security tests |
| User-generated content | Report/block/moderation thiếu | Safety workflow và docs, không chỉ hide button |
| IAP/subscription | Paywall/reviewer không thấy sản phẩm, StoreKit sandbox | Product review data, active sandbox and server verification |
| Export compliance/age rating | Metadata pháp lý thiếu hoặc sai | Compliance owner rà actual capabilities/markets |

Ví dụ Delivery: App có thể bị đánh giá vì **thông tin mô tả không đúng offline behavior**, hoặc vì **mất file/hiển thị ảnh tenant khác**. Việc sửa một claim metadata không thay thế sửa một bug privacy trong binary. **Không bịa rằng reviewer đã viện dẫn guideline nào** khi dataset chỉ nêu symptoms.

## 17. Review note và attachments: chứng minh được, không chia sẻ bí mật

Người rà soát cần **steps tái hiện**, không cần một ZIP chứa database thật và tất cả logs production. Apple hỗ trợ attachments qua `Reply to App Review` hoặc App Review Information (tùy workflow). Một evidence packet nên có:

- **Issue ID**, app version/build và source revision được xác thực.
- **Before:** observation/cụ thể screenshot hoặc lỗi từ build421, không chứa dữ liệu riêng tư.
- **After:** screenshot/video/log cho **đúng build422** (nếu binary sửa) hoặc metadata/server version đã cập nhật (nếu không đổi binary).
- **Reproduction:** OS/device, locale, permissions, account role, network condition, steps và expected.
- **Tests:** executed test names, run IDs, outcomes, redacted evidence URI và môi trường.
- **Review guidance:** demo login, order synthetic, steps mở tính năng từ màn home; không đoán reviewer biết menu nội bộ.
- **Limits:** nếu còn tình huống chưa thể chạy hoặc issue chưa xử lý, ghi `NOT_RUN`/`BLOCKED`, không tô xanh.

### 17.1. Redaction checklist

| Evidence | Có thể chia sẻ? | Cách làm |
| --- | --- | --- |
| Synthetic screenshot có ảnh fake | Có nếu không lộ bí mật và phù hợp mục đích | Gắn build/OS và mô tả bước |
| Device/OS version, build string | Có | Dùng actual observed metadata |
| Stacktrace symbolicated | Có thể | Loại token, email, PII, file paths nhạy cảm |
| App Store demo account info | Đặt trong trường review có quyền | Synthetic, scoped, bảo đảm review availability |
| Raw `proof-73` ảnh khách hàng | **Không** | Thay ảnh giả 18 MiB |
| Access/refresh bearer token | **Không** | Redact hoàn toàn |
| Apple Distribution `.p12` hoặc ASC `.p8` | **Không** | Chỉ release CI vault/authorized account |
| Full production DB, tenant/customer IDs | **Không** | Test fixtures/opaque IDs |
| API log chứa private GPS | Không dạng raw | Fake coords hoặc aggregated summary |
| IPA/Archive binary | Chỉ qua Apple-approved upload/authorized private channel | Không gửi qua link công khai |
| Hash SHA-256 của artifact | Có khi policy cho phép | Kèm trusted manifest, không coi là secret |

Một video “chứng minh B không thấy A” phải kiểm cả UI state và data owner synthetic; **cắt video chỉ lấy màn cuối** không chứng minh callback A đến muộn được xử lý. Một video chỉ chứng minh reviewer flow bằng mắt, **không** thay backend negative test B→73.

## 18. Change impact analysis: một bug fix nhỏ có thể thay đổi nhiều ranh giới

Khi Apple báo **crash khi upload ảnh offline**, root cause có thể nằm ở file URI, Swift concurrency, background `URLSession`, Keychain, local database, cấu hình entitlement hoặc backend retry. Bản vá một dòng chỉ là **đối tượng cần review**, không phải bằng chứng rằng mọi tác động đã được xử lý.

### 18.1. Diff scope table

| Thay đổi 421→422 | Ảnh hưởng trực tiếp | Regression bắt buộc |
| --- | --- | --- |
| Swift upload file lifecycle | Background URLSession, app termination, file visibility | Offline→reconnect, process death, callback |
| Cache key từ `orderId` sang `tenantId + orderId` | DB/UI/repository, data isolation | A→B switch, old caches, negative backend 403 |
| Thay token retrieval | Keychain group, re-auth, session epoch | Logout/login, device locked, token refresh |
| Core Data migration | Schema/file references/op ID | 421→422 existing data, low disk, rollback-safe |
| Info.plist camera usage | Camera permission prompts | Fresh install/deny/revoke/locale |
| New SDK/privacy manifest | Analytics/network/privacy declarations | SDK inventory, required reasons, data safety |
| Associated Domains | App link auth and signing entitlements | Deep links from reviewer environment |
| App Store IAP item metadata | StoreKit products, sandbox purchases | Availability/verified transactions, entitlement |
| Test account server flag | Demo flow and public auth | Reviewer + production-like A/B contract |
| App Store screenshot | Store metadata/locale | Claim matches exact build feature |
| Xcode/SDK upgrade | Swift compiler/ABI/optimization/device range | Launch/performance/OS compatibility and symbols |
| App signing/cloud-managed profile | Team, Keychain/App Groups, OTA updates | Codesign, entitlements, 421→422 installed app |

### 18.2. Risk-based regression mapping

Mỗi issue R1–R4 phải gắn với:
- **Dẫn chứng bug** (review observation/actual repro), **root cause**, **file/code/config changed**, **expected**.
- **Unit/integration tests** trên code chạm tới.
- **E2E test** theo OS/device/network/account khác biệt.
- **Negative assertions**: không leak A→B, không cho B đọc order73, không tạo hai receipts.
- **Release binary evidence**: build number, Team, entitlements, archive/IPA build hash, dSYM UUID.
- **Review message**: Apple sẽ kiểm lại bằng steps cụ thể trên build nào và môi trường nào.

Nếu bug fix chỉ “không crash” nhưng file `proof-73` 18 MiB bị xóa khi upload timeout, release **vẫn NO_GO**. Tương tự, giảm crash bằng cách cấp quyền B xem A là vi phạm P0.

## 19. Xác minh “trước–sau” bằng đúng source, archive, IPA và App Store Connect build

Một bảng diff tốt không chỉ có các dòng Swift thay đổi; phải trả lời **Apple đã xem build nào, tester đã chạy build nào, và submission mới đang trỏ tới build nào**. Với app iOS, `.xcarchive`, IPA export, TestFlight-installed app và App Store Connect build record là các chặng khác nhau.

### 19.1. Provenance pipeline

~~~mermaid
flowchart TD
 A["Rejected build421 + exact review message"]
 B["Reproduce synthetic failure on 421"]
 C["Fix source and tests → protected commit SRC-422"]
 D["Xcode Release archive422 on macOS"]
 E["codesign Team/App ID/entitlements; dSYM UUID"]
 F["Export IPA / compute digest (if file exists)"]
 G["Upload actual 422; ASC processing complete"]
 H["TestFlight device tests on 422 (if available)"]
 I{"All review issues and P0 gates resolved?"}
 J["Select exact 422 and resubmit with response"]
 X["NO_GO: fix/retest/new candidate"]
 A --> B --> C --> D --> E --> F --> G --> H --> I
 I -->|Yes| J
 I -->|No| X
~~~

Đường này dành cho **binary fix**. Nếu issue chỉ là metadata, **không ép tạo 422**; nhánh metadata/cung cấp thông tin dùng build421 sau khi xác minh đúng. Nếu upload thực hiện trực tiếp từ `.xcarchive` mà không xuất IPA thành file, không bịa `IPA hash`; ghi actual distribution mechanism và Apple build ID/processing receipt.

### 19.2. Bảng hồ sơ trước/sau (fixture)

| Trường | Apple đã review | Candidate sau fix | Quy tắc đối chiếu |
| --- | --- | --- | --- |
| Bundle ID | `com.example.delivery` | `com.example.delivery` | Giữ identity để update |
| Team ID | `DEMO123456` | `DEMO123456` | Không đổi nếu không migration |
| Version | `2.4.1` | `2.4.1` | Theo Apple version record |
| Build | `421` | `422` | Binary mới cần build được chọn đúng |
| Source revision | `SRC-421` | `SRC-422` | Thay bằng actual full Git SHA |
| Archive path | `Delivery-421.xcarchive` | `Delivery-422.xcarchive` | Lưu đúng archive, not rebuild |
| IPA file digest | `HASH-IPA-421` | `HASH-IPA-422` | Nhãn giả, compute SHA-256 thật |
| dSYM | Image UUID421 | Image UUID422 | Match per Mach-O image |
| Rejection issue | Crash/owner leak | Fixed only if tests pass | Không claim trước actual E2E |
| Apple processing | Rejected review | `NOT_UPLOADED` until actual | Không tự ghi completed |
| Reviewer reply | `NOT_SENT` | `NOT_SENT` until sent | Cần ASC receipt |
| Tenant privacy test | `NOT_RUN` in fixture | `NOT_RUN` until executed | P0 release gate |

### 19.3. CLI minh họa kiểm binary mới trên macOS CI

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Chạy chỉ khi workspace/scheme/signing secrets có thật.
# Bài Markdown không chạy Xcode hay tạo signing assets.
xcodebuild -version
xcodebuild -showsdks

xcodebuild \
  -workspace "Delivery.xcworkspace" \
  -scheme "Delivery" \
  -configuration Release \
  -destination "generic/platform=iOS" \
  -archivePath "artifacts/Delivery-422.xcarchive" \
  archive

APP="artifacts/Delivery-422.xcarchive/Products/Applications/Delivery.app"
codesign --verify --strict --verbose=2 "$APP"
codesign -dv --verbose=4 "$APP" 2>&1
codesign -d --entitlements :- "$APP" 2>&1

xcrun dwarfdump --uuid "$APP/Delivery"
xcrun dwarfdump --uuid \
  "artifacts/Delivery-422.xcarchive/dSYMs/Delivery.app.dSYM"

# Verify codesign/profile/UUID of nested extensions/frameworks
# separately per target; not shown as a one-line shortcut.
~~~

**Lưu ý:** `codesign -dv` in identity metadata chứ không biết source SHA được approve; `dwarfdump` in UUID nhưng CI phải **so giá trị** để báo match. Một `codesign --verify` thành công không chứng minh App Review hay server auth đúng. Nếu exported IPA được tạo, dùng `shasum -a 256` trên actual file và đối chiếu protected artifact registry.

## 20. Xcode, TestFlight và thiết bị: chọn đúng lớp test sau khi sửa

Việc Apple báo crash trên một iOS version không có nghĩa chỉ cần chạy unit tests trong Xcode để kết luận đã sửa. Đặc biệt, bản **Swift Release optimized** có thể khác Debug, profile signing/test capabilities khác development và background URLSession hoạt động khác khi app bị đóng/thiết bị locked.

### 20.1. Ma trận QA iOS cho build422

| Tầng | Môi trường | Bằng chứng | Failure cần bắt |
| --- | --- | --- | --- |
| Swift logic | XCTest release-like unit | Passing assertions + counts | Retry reducer, epoch guard |
| Data migration | Core Data/SQLite/SwiftData test | Old schema synthetic DB → new | Proof reference/op ID loss |
| UI | XCUITest on simulator+device | Screenshot redacted, device OS | A→B thumbnail leak |
| Permissions | Fresh device with camera deny/revoke | Actual prompts and fallback | Crash/blank screen |
| Networking | Poor network/offline/reconnect | Request/response with redacted IDs | ACK-loss duplicate |
| Background | Real device lock/terminate | Background URLSession/reconciliation logs | Upload abandoned or cross-owner callback |
| Release signing | `codesign` + team/profiles/entitlements | Actual binary evidence | Keychain/App Groups access |
| TestFlight | Apple-processed build422 | Build number and installer evidence | Store-only auth/IAP/APNs |
| App Store version compatibility | Build421 existing data → 422 | Installed upgrade on eligible channel | Local data wiped |
| SDK/privacy | `PrivacyInfo.xcprivacy` and SDK inventory | Audit and validation | App Store processing rejects |
| Backend | Synthetic A/B auth + idempotency | HTTP403, DB unique receipt | Server policy bypass |
| App Review access | Reviewer demo account and notes | Walkthrough on submitted build | Reviewer cannot reach flow |

### 20.2. Kịch bản tái hiện crash và assertion sau fix

~~~text
Case R3-SIGNED-422 (separate test run):
Given: App421 is installed with synthetic A/org-1,
       order73 and a staged proof-73 file (18 MiB).
When:  Device loses network while upload is in flight.
And:   iOS terminates or suspends the app (separate cases).
And:   User installs signed build422 by allowed channel.
Then:  App422 launches without crash or destructive migration.
And:   File hash/size/owner/op-73 are preserved.
And:   Reconciliation as A does not create 2 BB-73 receipts.
And:   After A logout/B login, B never sees A thumbnail.
And:   B's server token GET /orders/73 yields 403.
Status: NOT_RUN until actual execution evidence exists.
~~~

**Không** dùng một test đã chạy trên 422 fresh install để tuyên bố old→new migration PASS. Nếu TestFlight không có build422/thiết bị iOS phiên bản cần kiểm, status là `BLOCKED_DISTRIBUTION`/`BLOCKED_INFRA`, không `PASS`.

## 21. Offline proof và tenant isolation: reviewer feedback có thể lộ lỗi P0 bị che bởi crash fix

Bug fix đăng nhập hoặc upload thường động chạm local cache, session, lifecycle và authorization. Với Delivery, những bất biến sau là **cổng bắt buộc** bất kể Apple đã kết luận gì:

### 21.1. Durable upload state

~~~mermaid
flowchart TD
 A["A stages proof-73 (18 MiB)"]
 B["Atomically persist file/hash/owner/op-73"]
 C["Upload using A-scoped session"]
 D{"Authoritative server receipt?"}
 E["ACKED and safe cleanup"]
 F["PENDING/UNKNOWN; retry same op-73"]
 G["App process death or upgrade421→422"]
 H["Owner/key/schema reconciliation"]
 I{"Session A valid and epoch matches?"}
 J["Resume authorized upload"]
 K["Do not publish/show A data to B"]
 A --> B --> C --> D
 D -->|Yes| E
 D -->|No| F --> G --> H --> I
 I -->|Yes| J --> C
 I -->|No| K
~~~

- Backend dùng **stable idempotency key `op-73` và unique side effect** khi retry; transport có thể gửi lại nhiều lần.
- Local file staged private và database/outbox owner phải survive app restart/update **khi không có destructive migration**; không hứa tồn tại sau user uninstall.
- `URLSession` background callback có thể đến sau login switch; phải kiểm account/tenant/epoch trước khi cập nhật UI.
- `BGTaskScheduler` không hứa thời điểm chạy chính xác, không tự bật background mode chỉ để “reviewer thấy upload”.
- Nếu A session không còn hiệu lực, app không lấy token B để upload op của A; có thể cần reauth/reconcile khi A quay lại.
- Keychain/App Groups entitlements thay do ký build422 có thể ảnh hưởng crypto keys; verify continuity, không delete proof để tránh lỗi.

### 21.2. Một tình huống “đã fix crash” nhưng vẫn NO_GO

Trước: App421 crash khi đang upload. Sau: App422 không crash vì bắt exception. Nhưng code catch xoá `proof-73` khỏi cache và tạo `op-73b` mới để retry; server phát hành `BB-73` cho cả hai operations. **Đó không phải bug fix đạt yêu cầu**. Phải giữ durable file/owner/operation ID và dedup, đồng thời kiểm local B UI và backend B→73 403.

### 21.3. Tách correctness client và backend

| Bằng chứng | Client | Server |
| --- | --- | --- |
| A được xem order73 | Cache/repository kiểm owner | Auth A/org-1 cho phép |
| B không được xem order73 | Không render A cache/thumbnail/callback | B token trả 403 |
| Retry `op-73` | Giữ ID, không tạo ID mới sau timeout | Unique receipt/transaction idempotency |
| Proof18MiB | File checksum/metadata survive update | Reconcile staged/uploaded state |
| Logout | Cancel/hide callbacks, clear active view A | Revoke/expire session credentials |
| Build signing đúng | iOS code-signing & entitlements | Không tự cấp quyền tenant |

**Đừng gửi cho reviewer một test video chứa chứng từ thật chỉ để chứng minh privacy**. Dùng synthetic proof có kích thước và state tương đương.

## 22. Swift: bộ phân loại đường phản hồi App Review (policy, không phải thao tác Apple)

Một reducer thuần Swift giúp pipeline tránh tự động tạo build mới trong trường hợp chỉ cần reply, và ngăn “metadata fix” che một lỗi privacy. Đây là **mã giảng dạy**, không dùng để tự gửi message hoặc bấm submit qua Apple API.

### 22.1. Các nhánh quyết định

~~~swift
enum ReviewIssueKind {
    case information
    case metadata
    case serverConfiguration
    case binary
    case mixedItems
    case disagreement
}

enum ReviewRoute: Equatable {
    case replyOnly
    case amendMetadataAndReply
    case repairServerAndReply
    case newBuildAndResubmit
    case resolveRejectedItems
    case considerAppeal
    case blocked(String)
}

struct ReviewTriage {
    let kind: ReviewIssueKind
    let unresolvedP0Privacy: Bool
    let originalIssueReproduced: Bool
    let reviewerAccessVerified: Bool
}

func routeReviewIssue(_ input: ReviewTriage) -> ReviewRoute {
    // Never promote an app while known tenant data leak remains.
    if input.unresolvedP0Privacy {
        return .blocked("UNRESOLVED_P0_PRIVACY")
    }
    switch input.kind {
    case .information:
        return input.reviewerAccessVerified
            ? .replyOnly
            : .blocked("REVIEWER_ACCESS_NOT_VERIFIED")
    case .metadata:
        return .amendMetadataAndReply
    case .serverConfiguration:
        return input.reviewerAccessVerified
            ? .repairServerAndReply
            : .blocked("REVIEWER_SERVER_NOT_VERIFIED")
    case .binary:
        return input.originalIssueReproduced
            ? .newBuildAndResubmit
            : .blocked("NEEDS_ROOT_CAUSE_OR_CLARIFICATION")
    case .mixedItems:
        return .resolveRejectedItems
    case .disagreement:
        return .considerAppeal
    }
}
~~~

Mẫu xử lý loại `binary` với `originalIssueReproduced=false` báo cần làm rõ **chứ không khẳng định lúc nào cũng phải reproduce trước khi sửa**: đôi khi có đủ crash evidence nhưng không tái hiện được đúng thiết bị, cần root cause/evidence và tests phù hợp. `ReviewRoute.considerAppeal` **không** tự nộp kháng nghị; một nhân viên có quyền sẽ chọn luồng sau khi trao đổi và review guideline.

### 22.2. XCTest nhánh âm quan trọng

~~~swift
import XCTest

final class AppReviewRoutingTests: XCTestCase {
    func testInformationNeedsReviewerAccess() {
        let e = ReviewTriage(
            kind: .information,
            unresolvedP0Privacy: false,
            originalIssueReproduced: false,
            reviewerAccessVerified: false
        )
        XCTAssertEqual(
            routeReviewIssue(e),
            .blocked("REVIEWER_ACCESS_NOT_VERIFIED")
        )
    }

    func testInformationCanUseReplyOnly() {
        let e = ReviewTriage(
            kind: .information,
            unresolvedP0Privacy: false,
            originalIssueReproduced: false,
            reviewerAccessVerified: true
        )
        XCTAssertEqual(routeReviewIssue(e), .replyOnly)
    }

    func testBinaryIssueRequiresNewVerifiedBuildPath() {
        let e = ReviewTriage(
            kind: .binary,
            unresolvedP0Privacy: false,
            originalIssueReproduced: true,
            reviewerAccessVerified: true
        )
        XCTAssertEqual(
            routeReviewIssue(e),
            .newBuildAndResubmit
        )
    }

    func testPrivacyLeakBlocksEvenMetadataReply() {
        let e = ReviewTriage(
            kind: .metadata,
            unresolvedP0Privacy: true,
            originalIssueReproduced: true,
            reviewerAccessVerified: true
        )
        XCTAssertEqual(
            routeReviewIssue(e),
            .blocked("UNRESOLVED_P0_PRIVACY")
        )
    }

    func testDisagreementIsNotAutomaticSubmission() {
        let e = ReviewTriage(
            kind: .disagreement,
            unresolvedP0Privacy: false,
            originalIssueReproduced: false,
            reviewerAccessVerified: false
        )
        XCTAssertEqual(routeReviewIssue(e), .considerAppeal)
    }
}
~~~

**Đây là expected assertions**, chưa chạy Xcode/XCTest. Policy của tổ chức có thể yêu cầu thêm security sign-off cho metadata/server changes; **không** triển khai route output thành tự động resubmit. Apple UI state và permission account vẫn phải kiểm bởi người có thẩm quyền.

## 23. Verify new build evidence: release gate fail-closed (Swift/XCTest)

Sau khi quyết định cần binary mới, một test policy có thể yêu cầu identity, source, signing, manifest, device QA, offline và tenant. Nó vẫn **không thay actual `codesign`/Xcode/TestFlight/Apple review**.

### 23.1. Candidate model và gate

~~~swift
import Foundation

struct ResubmissionEvidence {
    let bundleId: String
    let reviewedBuild: Int
    let candidateBuild: Int
    let sourceRevision: String
    let archiveSignatureValidated: Bool
    let entitlementsValidated: Bool
    let symbolsUuidMatched: Bool
    let privacyReviewPassed: Bool
    let originalIssueRegressionPassed: Bool
    let requiredDeviceTestsPassed: Bool
    let offlineProofMigrationPassed: Bool
    let tenantIsolationPassed: Bool
    let backendIdempotencyPassed: Bool
    let allReviewItemsResolved: Bool
    let reviewerDemoAccessVerified: Bool
    let candidateDigest: String
    let approvedDigest: String
}

enum ResubmitGate: Equatable {
    case readyForHumanSubmission
    case blocked(String)
}

func verifyResubmission(_ e: ResubmissionEvidence) -> ResubmitGate {
    guard e.bundleId == "com.example.delivery" else {
        return .blocked("BUNDLE_ID")
    }
    guard e.reviewedBuild == 421,
          e.candidateBuild == 422 else {
        return .blocked("BUILD_IDENTITY")
    }
    guard !e.sourceRevision.isEmpty else {
        return .blocked("SOURCE_EVIDENCE")
    }
    guard e.archiveSignatureValidated,
          e.entitlementsValidated else {
        return .blocked("SIGNING_OR_ENTITLEMENTS")
    }
    guard e.symbolsUuidMatched else {
        return .blocked("DSYM_UUID")
    }
    guard e.privacyReviewPassed,
          e.tenantIsolationPassed else {
        return .blocked("PRIVACY_OR_TENANT")
    }
    guard e.originalIssueRegressionPassed,
          e.requiredDeviceTestsPassed else {
        return .blocked("REGRESSION_NOT_PASS")
    }
    guard e.offlineProofMigrationPassed,
          e.backendIdempotencyPassed else {
        return .blocked("DATA_OR_IDEMPOTENCY")
    }
    guard e.allReviewItemsResolved,
          e.reviewerDemoAccessVerified else {
        return .blocked("APP_REVIEW_ITEMS_OR_ACCESS")
    }
    guard !e.candidateDigest.isEmpty,
          !e.approvedDigest.isEmpty,
          e.candidateDigest.caseInsensitiveCompare(
            e.approvedDigest
          ) == .orderedSame else {
        return .blocked("ARTIFACT_MISMATCH")
    }
    return .readyForHumanSubmission
}
~~~

**Giới hạn:** `candidateBuild=422` là fixture cho lần sửa binary này, không là quy tắc Apple mọi lần sửa đều phải build+1. `sourceRevision` và hash chỉ là string: production cần **actual Git SHA/digest SHA-256 do protected CI thu từ bytes**, canonical hash length, trusted registry và signatures. Các Bool phải lấy từ **report được xác thực**, không từ user tự điền JSON `true`.

### 23.2. XCTest cho gate và failure

~~~swift
import XCTest

final class AppReviewResubmissionGateTests: XCTestCase {
    private var ready: ResubmissionEvidence {
        ResubmissionEvidence(
            bundleId: "com.example.delivery",
            reviewedBuild: 421,
            candidateBuild: 422,
            sourceRevision: "SRC-422-FIXTURE",
            archiveSignatureValidated: true,
            entitlementsValidated: true,
            symbolsUuidMatched: true,
            privacyReviewPassed: true,
            originalIssueRegressionPassed: true,
            requiredDeviceTestsPassed: true,
            offlineProofMigrationPassed: true,
            tenantIsolationPassed: true,
            backendIdempotencyPassed: true,
            allReviewItemsResolved: true,
            reviewerDemoAccessVerified: true,
            candidateDigest: "HASH-422-FIXTURE",
            approvedDigest: "HASH-422-FIXTURE"
        )
    }

    func testAllEvidenceCanBeConsideredForHumanSubmission() {
        XCTAssertEqual(
            verifyResubmission(ready),
            .readyForHumanSubmission
        )
    }

    func testUnchangedReviewedBuildCannotClaimNewFix() {
        let wrong = ResubmissionEvidence(
            bundleId: "com.example.delivery",
            reviewedBuild: 421,
            candidateBuild: 421,
            sourceRevision: "SRC-422-FIXTURE",
            archiveSignatureValidated: true,
            entitlementsValidated: true,
            symbolsUuidMatched: true,
            privacyReviewPassed: true,
            originalIssueRegressionPassed: true,
            requiredDeviceTestsPassed: true,
            offlineProofMigrationPassed: true,
            tenantIsolationPassed: true,
            backendIdempotencyPassed: true,
            allReviewItemsResolved: true,
            reviewerDemoAccessVerified: true,
            candidateDigest: "HASH-422-FIXTURE",
            approvedDigest: "HASH-422-FIXTURE"
        )
        XCTAssertEqual(
            verifyResubmission(wrong),
            .blocked("BUILD_IDENTITY")
        )
    }

    func testMissingEvidenceNotPermitted() {
        let wrong = ResubmissionEvidence(
            bundleId: "com.example.delivery",
            reviewedBuild: 421,
            candidateBuild: 422,
            sourceRevision: "SRC-422-FIXTURE",
            archiveSignatureValidated: true,
            entitlementsValidated: true,
            symbolsUuidMatched: true,
            privacyReviewPassed: true,
            originalIssueRegressionPassed: true,
            requiredDeviceTestsPassed: false,
            offlineProofMigrationPassed: true,
            tenantIsolationPassed: true,
            backendIdempotencyPassed: true,
            allReviewItemsResolved: true,
            reviewerDemoAccessVerified: true,
            candidateDigest: "HASH-422-FIXTURE",
            approvedDigest: "HASH-422-FIXTURE"
        )
        XCTAssertEqual(
            verifyResubmission(wrong),
            .blocked("REGRESSION_NOT_PASS")
        )
    }
}
~~~

Mẫu dùng initializer dài để minh họa mỗi field có nguồn evidence; trong dự án thật có thể dùng test builder để giảm lặp. Đây **không** là test suite đã compile. Một suite chỉ test policy Boolean vẫn không chứng minh code signing/QA thật.

## 24. CI xác minh thay đổi trước gửi lại: không tái sử dụng kết quả của binary khác

Một bản sửa lỗi được reviewer yêu cầu không thể “pass” chỉ bằng việc build thành công. Mỗi candidate cần **source revision, bundle/version/build, Xcode/SDK, signed archive identity, actual tests, backend contract và App Store Connect record** tương ứng.

### 24.1. Pipeline đề xuất

~~~mermaid
flowchart TD
 A["Apple message → issue cards R1..Rn"]
 B["Classify reply / metadata / server / binary"]
 C["Implement minimal correct change"]
 D["Unit/integration/privacy regressions"]
 E{"Any binary change?"}
 F["Test same reviewed build421 + server/metadata"]
 G["Protected macOS Release archive422"]
 H["codesign, entitlements, dSYMs, privacy validation"]
 I["Device update421→422 + reviewer demo E2E"]
 J{"All P0 and required gates PASS?"}
 K["Reply to reviewer with evidence"]
 L["Approve exact build/digest; ASC upload/process/select"]
 M["Resubmit to App Review per submission/item state"]
 N["Monitor ASC outcomes and logs"]
 X["NO_GO: fix, rerun, or request clarification"]
 A --> B --> C --> D --> E
 E -->|No| F --> J
 E -->|Yes| G --> H --> I --> J
 J -->|No| X
 J -->|Yes and no new build| K --> N
 J -->|Yes and new build| L --> M --> K --> N
~~~

Trong thực tế có thể **trả lời reviewer trước khi submit mới** để hỏi làm rõ; thứ tự Reply/Resubmit phụ thuộc Apple state. Sơ đồ nhấn mạnh **không upload một build mới chỉ để sửa metadata** và **không bỏ qua QA đối với code fix**. Nếu Apple đang chờ thông tin thì reply trước; nếu app version item bị rejected và cần resubmit, dùng submission flow phù hợp.

### 24.2. Bằng chứng bắt buộc của mỗi stage

| Stage | Evidence PASS | Khi không có |
| --- | --- | --- |
| Issue triage | Guideline/item/review message ID, owner/action | `BLOCKED_CLARIFICATION` |
| Change diff | Source patch/review, backend/metadata diff | `NOT_VERIFIED` |
| Regression test | Case/OS/device/build+run ID, assertions | `NOT_RUN` |
| Signing/archive | Bundle/Team, signed entitlements, nested code verification | `FAIL_SIGNING`/`BLOCKED_INFRA` |
| Data upgrade | Real build421→422 with seeded proof18MiB | `NOT_RUN`, không dùng fresh install |
| Backend tenant | B `/orders/73` actual HTTP403 | `NOT_RUN`/`FAIL_SECURITY` |
| Idempotent upload | `op-73` replay/ACK loss, exactly one `BB-73` | `NOT_RUN`/`FAIL_DATA` |
| ASC build upload | Exact app record/build+processing complete | `NOT_UPLOADED`/`PROCESSING` |
| Reviewer access | Synthetic test account can reach disputed screen | `BLOCKED_REVIEW_ACCESS` |
| App Review message | Reply/attachment accepted by ASC interface | `NOT_SENT` |
| App Review outcome | Actual Apple status | `WAITING_FOR_REVIEW`, không `APPROVED` |

### 24.3. YAML report **chưa chạy** là đúng sự thật

~~~yaml
release: "Delivery iOS 2.4.1"
reviewedBuild: "421"
candidateBuild: "422"
bundleId: "com.example.delivery"
sourceRevision: "NOT_CAPTURED"
teamId: "DEMO123456 (fixture)"
archiveSigning: "NOT_RUN"
entitlementsAndNestedCode: "NOT_RUN"
dSymUuidMatching: "NOT_RUN"
ipaSha256: "NOT_CAPTURED"
issueR3CrashRegression: "NOT_RUN"
issueR4CrossTenantRegression: "NOT_RUN"
deviceUpgrade421to422: "NOT_RUN"
proof18MiBChecksum: "NOT_RUN"
backendBOrder73Forbidden: "NOT_RUN"
backendOp73OneReceipt: "NOT_RUN"
reviewDemoAccess: "NOT_VERIFIED"
appleUploadStatus: "NOT_UPLOADED"
appleReviewStatus: "UNRESOLVED_ISSUES_FIXTURE"
replyStatus: "NOT_SENT"
approval:
  ios: "NOT_APPROVED"
  qa: "NOT_APPROVED"
  backend: "NOT_APPROVED"
  security: "NOT_APPROVED"
decision: "NO_GO_UNTIL_EVIDENCE"
~~~

`UNRESOLVED_ISSUES_FIXTURE` là mã minh họa trong record nội bộ, **không** phải status đã tra trong Apple account. Khi chạy thật, record phải lấy status từ Apple. **Không dùng** một YAML tự sửa tay thành `PASS` để qua cổng; CI phải parse reports, check tool exit status, giữ raw evidence và bất biến artifact.

## 25. Cổng GO/NO_GO: review acceptance không thể đánh đổi quyền dữ liệu

Review feedback có thể yêu cầu sửa một metadata field rất đơn giản, nhưng cùng lúc nhóm phát hiện một regression privacy. Người sở hữu sản phẩm phải đánh giá **toàn bộ các lỗi đã biết** chứ không chỉ Apple message; Apple review không phải full security audit thay doanh nghiệp.

### 25.1. Quyết định cụ thể

| Tình huống | Hành động/điều kiện | Quyết định |
| --- | --- | --- |
| Apple chỉ yêu cầu thêm bước reviewer; demo tested | Reply trực tiếp, không build mới | **REPLY**, tiếp tục theo dõi |
| Metadata sai, sửa đúng, binary unchanged | Cập nhật metadata/item, reply/resubmit theo UI | **PROCEED** nếu không có blocker khác |
| Server flag sai, sửa và test same build | Reply sau regression/auth checks | **PROCEED** nếu không có blocker khác |
| Crash build421 được fix build422 nhưng chưa test signed device | Không claim fix | **NO_GO/NOT_RUN** |
| Build422 signing Team/bundle/capability khác vô ý | Không thể coi update an toàn | **NO_GO** |
| B nhìn thấy thumbnail A sau sửa | Local tenant isolation FAIL | **P0 NO_GO** |
| B token GET order73 trả 200 | Backend authorization FAIL | **P0 NO_GO** |
| Server tạo 2 `BB-73` cho `op-73` | Idempotency violation | **P0 NO_GO** |
| App update làm mất staged proof18MiB | Data loss | **P0/P1 NO_GO** theo policy |
| Reviewer demo credential chưa được xác nhận | Reply chưa giúp reviewer | **BLOCKED_REVIEW_ACCESS** |
| Metadata sửa nhưng một item khác vẫn rejected | Submission chưa hoàn tất | **UNRESOLVED_ISSUES** |
| Accepted app item, rejected In-App Event không bắt buộc | Có thể remove item theo Apple flow với approval | **SCOPE DECISION** |
| Appeal đang xử lý và team muốn resubmit | Resubmit có thể đóng appeal | **CHOOSE ONE PATH** |
| Apple offer Bug Fix Submission, issue không pháp lý/an toàn | Có thể reply accept, không resubmit | **OFFER PATH** |
| Apple review approved nhưng release schedule chưa đến | Chưa phân phối ngay | **APPROVED_NOT_RELEASED** |
| 600 tests PASS, 1 P0 FAIL | Severity > percentage | **NO_GO** |
| Backend fix đã giúp reviewer nhưng sản phẩm public leak PII | Review access không che bug | **SECURITY NO_GO** |

### 25.2. Status chính xác

- `PASS`: **đã chạy thực** trên đúng binary/environment và expected asserts đạt.
- `FAIL_APP`: bug/crash/UX/error handling không đạt.
- `FAIL_SECURITY`: cross-tenant leak, auth, data disclosure.
- `FAIL_DATA`: mất proof, duplicate receipt, database migration không bền.
- `FAIL_SIGNING`: Team/App ID/codesign/entitlements không đúng.
- `FAIL_POLICY`: guideline/privacy manifest/export/compliance/metadata không đạt.
- `NOT_RUN`: chưa thực hiện; không được coi thành công.
- `BLOCKED_INFRA`: không có macOS/Xcode/physical device; không là FAIL_APP, vẫn chặn required gate.
- `BLOCKED_DISTRIBUTION`: ASC processing/TestFlight chưa cho test đúng build.
- `WAITING_APPLE`: đã reply/submitted, chưa có quyết định; không tự coi Apple approved.
- `WAIVED_APPROVED`: ngoại lệ có owner, lý do/expiry và kiểm soát bù, **không tùy tiện bỏ P0 security**.

### 25.3. Ma trận vai trò phê duyệt

| Vai trò | Cam kết |
| --- | --- |
| iOS engineer | Fix root cause/Release build/signed entitlements |
| QA | Device/OS/update/offline/reviewer steps actual evidence |
| Backend | Tenant 403, session and idempotency, demo environment |
| Security/privacy | No P0 leak, customer data/attachment redaction, SDK/privacy compliance |
| Release engineering | Artifact provenance, Team/signing, ASC build ID/status and app record |
| Product/legal | Guideline response, claim/metadata, scope and urgency/appeal |
| On-call/support | Rollout monitoring, user data recovery and incident communication |

Một QA sign-off không thay Apple approval; ngược lại, Apple acceptance không thay security/backend sign-off. Người gửi App Store Connect submission phải có **role phù hợp** và nhận được approval của nhóm nội bộ, không “dùng tài khoản người khác” để vượt kiểm soát.

## 26. Theo dõi sau phản hồi/gửi lại: tránh nhầm “đã gửi tin” với “đã phê duyệt”

Sau khi trả lời, các trạng thái có thể tiếp tục thay đổi: Apple yêu cầu thêm bằng chứng, re-review một item, accepted, rejected hoặc chờ release. Không có cơ sở để dự đoán chính xác thời gian. Apple hỗ trợ xem review status trong **App Store Connect** và có webhook/status notifications theo công cụ hiện hành; cần giám sát đúng app/submission ID.

### 26.1. Kỳ vọng theo đường xử lý

| Đường đã chọn | Trạng thái sau hành động của team | Mốc xác nhận Apple |
| --- | --- | --- |
| Reply-only info | Message `SENT` | Apple acknowledge/continue review/decision |
| Metadata corrected | Field/item updated and reply | Item approved or submission state moves |
| Server fixed | Deployment/version verified and reply | Reviewer successfully uses same build |
| New build422 | Upload `PROCESSING/COMPLETE`; submission drafted/sent | Review returns Accepted/Rejected |
| Mixed items | Rejected items edited/removed and resubmitted | Submission all accepted/completed |
| Appeal | Appeal submitted, **không** new resubmit | App Review Board outcome |
| Bug Fix Submission offer accepted | Reply sent accepting conditions | Apple confirms approval/conditions |
| Expedited review requested | Submitted review + expedite request | Apple decision, not guaranteed |
| Developer rejected | Build/submission removed | New submission required when ready |
| Approved with pending release | Approved/Ready for Distribution conditions | App live by approved schedule/store eligibility |

### 26.2. Phát hành sau approval cần kiểm tiếp

- Metadata/privacy IAP items/review notes đã khớp **build cuối**, không giữ screenshot cũ của 421 nếu chức năng 422 khác.
- Đối với **phased release**, monitor crash rate/login failure/outbox queue by version/iOS/device/cohort; không suy mọi user đã cập nhật ngay.
- Giữ API compatible cho người dùng 420 chưa update, migration 421→422 cho người có staged proof.
- Khi phát hiện P0 trong version đang public, áp containment an toàn từ backend nếu có, lập hotfix, bảo vệ data, có thể đề nghị expedited review với lý do thật. **Không** giả App Store có nút rollback toàn bộ thiết bị về binary cũ.
- Nếu Apple tiếp tục hỏi, reply dựa trên actual observed build, bổ sung screenshot/log synthetic; không hứa “đã fix” nếu mới dự kiến.

### 26.3. Mẫu audit event không lẫn stage

~~~json
{
  "submission": "REV-DEMO-01",
  "appVersion": "2.4.1",
  "reviewedBuild": "421",
  "candidateBuild": "422",
  "stage": "NOT_SENT",
  "action": "BINARY_REVIEW_FIX_PREPARED",
  "issueIds": ["R3", "R4"],
  "appleBuildProcessing": "NOT_UPLOADED",
  "replyMessageId": null,
  "reviewOutcome": "UNKNOWN",
  "deviceTestRunId": null,
  "archiveDigest": "NOT_CAPTURED",
  "owner": "ios-release",
  "note": "Synthetic lesson record; no Apple API action performed"
}
~~~

Các field `UNKNOWN/NOT_SENT/NOT_UPLOADED` được giữ nguyên tới khi có evidence tương ứng. Không ghi `APPROVED` chỉ vì TestFlight tester thấy build hoặc reviewer đã đọc tin. Một bản app có thể đã accepted nhưng vẫn ở `Pending Developer Release` hoặc chưa đủ agreements/region availability; kiểm đúng trạng thái.

## 27. Ma trận 48 tình huống phản hồi App Review và xác minh trước gửi lại

Các ca **RV-01…RV-48** là **kế hoạch kiểm thử/chẩn đoán**, **chưa chạy**. Dữ kiện mặc định: Delivery iOS version `2.4.1` build421 đã review, nếu sửa binary dùng build422 cùng bundle `com.example.delivery`/Team `DEMO123456` giả; A/`org-1` có `proof-73` 18 MiB/`op-73`, B/`org-2` chỉ order91. Tất cả ca **độc lập**, trừ khi có timeline nêu rõ. `Expected` dưới đây là tiêu chí, **không là kết quả execution Apple**.

| ID | Điều kiện đầu vào | Hành động/expected |
| --- | --- | --- |
| **RV-01** | Apple hỏi cách mở màn proof, code không lỗi | Cấp demo access + steps, **reply**, không tự build mới |
| **RV-02** | Reviewer hỏi thêm thông tin chưa đầy đủ | Reply trong ASC, không resubmit chỉ để trả lời |
| **RV-03** | Reviewer demo account hết hạn | Cấp user synthetic còn hiệu lực, test same build, reply |
| **RV-04** | Feature flag server tắt cho reviewer | Fix scoped flag, backend/user tests, reply |
| **RV-05** | Build421 Keychain token logic sai thật | Client fix build422, không che bằng reset account |
| **RV-06** | Review message không nêu OS/device | Xin làm rõ và tái hiện theo supported matrix |
| **RV-07** | Screenshot mô tả feature chưa có | Sửa metadata theo exact build, có thể giữ 421 |
| **RV-08** | Text “100% offline” nhưng receipt cần server | Sửa claim trung thực, không quảng cáo quá |
| **RV-09** | Privacy policy URL trả 404 | Sửa URL public, verify từ device/reviewer network |
| **RV-10** | Locale VI screenshot đã sửa, EN vẫn sai | Kiểm mọi locale, không tuyên bố metadata fixed |
| **RV-11** | App có login, reviewer thiếu đường đến order73 | Review notes/demo users và synthetic data đủ chức năng |
| **RV-12** | Reviewer phải có OTP/MFA không được cung cấp | Approved demo access, không tắt MFA toàn production |
| **RV-13** | Backend chỉ cho IP công ty/VPN | Reviewer inaccessible; fix controlled public access |
| **RV-14** | Support gửi ảnh khách hàng thật trong attachment | Privacy BLOCKER, thay synthetic redacted proof |
| **RV-15** | TestFlight IAP sandbox pass nhưng product review metadata sai | Sửa product/review details, không giả IAP approved |
| **RV-16** | App Attest unsupported/reviewer bị reject toàn bộ | Review availability/fallback, giữ backend auth |
| **RV-17** | App version Accepted, một In-App Event Rejected | Submission **Unresolved Issues**, chưa publish |
| **RV-18** | Rejected item sửa metadata nhưng chưa `Resubmit` khi UI yêu cầu | Item vẫn unresolved; hoàn tất flow |
| **RV-19** | Team remove rejected item rồi muốn add lại cùng submission | Theo Apple, không tự add lại item đã remove |
| **RV-20** | Apple nêu Bug Fix Submission eligible cho app đã từng approved | Có thể reply accept, **không resubmit** |
| **RV-21** | Team tự gọi upload là bug fix offer nhưng Apple không nêu | Không có ưu tiên mặc định; fix vấn đề |
| **RV-22** | Bug liên quan an toàn/pháp lý, định defer theo offer | Không áp đường defer cho issue như vậy |
| **RV-23** | Team không đồng ý guideline, có chứng cứ | Clarify hoặc formal appeal đúng kênh |
| **RV-24** | Appeal đang pending, team resubmit build mới | Resubmission có thể **đóng appeal**, phải chọn |
| **RV-25** | Muốn expedite khi chưa submit review | Không hợp lệ; submit trước rồi dùng request |
| **RV-26** | Critical bug user data đã được fix/test, app đã submitted | Có thể xin expedited review; Apple quyết định |
| **RV-27** | Team chủ động withdraw In Review | `Developer Rejected`, không đổ Apple reject |
| **RV-28** | Cancel submission có accepted item khác | Có thể cần submit lại items Accepted |
| **RV-29** | Binary crash build421, source đã sửa nhưng build không tăng | Kiểm actual new build number/processing trước submit |
| **RV-30** | Fix 421→422 giữ bundle/team và build number mới | Kiểm signing + App Store record/upgrade |
| **RV-31** | Upload build422 processing `Failed`, định khẳng định luôn phải tăng lên423 | Có trường hợp Apple cho dùng lại number khi upload failed |
| **RV-32** | QA build SHA A, job upload rebuild SHA B | Artifact mismatch, **NO_GO** |
| **RV-33** | `codesign` valid nhưng Team ID khác approved | Identity mismatch, chặn signed candidate |
| **RV-34** | Build422 đổi Keychain group gây mất encryption key | Data migration/security test FAIL |
| **RV-35** | Crash report build421, dSYM lấy từ build422 | UUID mismatch; dùng exact dSYM |
| **RV-36** | `.xcarchive` hash khác exported IPA | Khác loại artifact, xác minh provenance, không tự gọi tamper |
| **RV-37** | TestFlight app còn build421 nhưng ticket bảo test422 | `NOT_RUN` cho 422, cài đúng Apple-processed build |
| **RV-38** | Fresh install 422 pass, chưa nâng 421→422 | Không tuyên bố DB/file migration PASS |
| **RV-39** | Process killed lúc migration proof18MiB | Transaction/recovery, không dùng destructive reset |
| **RV-40** | A logout/B login, thumbnail A xuất hiện ở B | **P0 NO_GO**, local cache/epoch/owner fix |
| **RV-41** | B bearer token `GET /orders/73` trả 200 | **P0 NO_GO**, backend tenant auth |
| **RV-42** | ACK lost, retry `op-73` tạo hai receipts | **P0 NO_GO**, immutable op ID/server unique side effect |
| **RV-43** | SDK/OS deployment requirement không hợp lệ | `FAIL_POLICY`, build/test đúng toolchain |
| **RV-44** | Privacy manifest/required reason API data sai | `FAIL_POLICY`, vendor/sdk/schema fix |
| **RV-45** | Payment guideline bị từ chối, team hardcode premium unlock cho reviewer | Security/compliance FAIL, dùng StoreKit/product review đúng |
| **RV-46** | 600 XCTest PASS, một privacy P0 FAIL | **NO_GO**, tỷ lệ xanh không che severity |
| **RV-47** | Message sent hoặc ASC upload accepted, chưa Apple review approved | `WAITING_APPLE`, không quảng cáo released |
| **RV-48** | Build422 approved, phased rollout làm outbox backlog tăng | Monitor/pause/mitigate/hotfix, không xem review là test đầy đủ |

### 27.1. Bảy nhóm evidence

| Nhóm | IDs | Chủ kiểm |
| --- | --- | --- |
| Information & demo | RV-01…RV-06 | App Review contact, backend, QA |
| Metadata, privacy & accessibility | RV-07…RV-16 | Product/legal/security, app review |
| Mixed items and Bug Fix offer | RV-17…RV-22 | Release/App Review owner |
| Appeal, expedite, withdrawal | RV-23…RV-28 | Product/release/legal |
| New binary and signatures | RV-29…RV-36 | iOS engineers/CI/signing |
| Device/offline/security | RV-37…RV-44 | QA/backend/security |
| Compliance/release monitoring | RV-45…RV-48 | Product/security/on-call |

### 27.2. Kết quả test cần dữ kiện, không chỉ đáp án

~~~json
{
  "caseId": "RV-40",
  "reviewedBuild": "421",
  "candidateBuild": "422",
  "deviceOS": "NOT_SELECTED",
  "appDistributionChannel": "NOT_VERIFIED",
  "expected": "No account A thumbnail visible in session B",
  "actual": null,
  "status": "NOT_RUN",
  "reproductionUri": null,
  "evidenceUri": null,
  "owner": "mobile-qa"
}
~~~

Nếu có actual test:
- Ghi **build/CFBundleVersion/source SHA/Team/release channel**, device+iOS, login order, network state.
- Dùng **synthetic owners A/B** và cả positive/negative asserts, không đính kèm raw customer proof.
- Với backend, lưu response code/DB receipt count theo synthetic `op-73`, không token.
- Với Apple, lưu **review message/status** thật và phản hồi đã gửi, không giả Apple xác nhận.
- Một `NOT_RUN` không trở thành `PASS` vì tài liệu có expected đáp án.

### 27.3. Kết luận ma trận

**RV-01** chỉ cần trả lời đúng nếu app và demo đã hoạt động; **RV-29** yêu cầu new binary khi code bug; **RV-17** là issue submission-level; **RV-40/RV-41/RV-42** là security/data gates buộc giải quyết dù Apple không nhắc. Những cổng này bảo vệ người dùng và tính trung thực của phát hành, không thể thay bằng một request expedited review.

## 28. Bài thực hành: chọn hướng phản hồi và ký lại Delivery trước khi gửi App Review

### 28.1. Dữ kiện D1–D4, độc lập trừ khi nêu timeline

**D1 — Một app, bốn issue giả lập:**

~~~text
App: Delivery iOS, bundle com.example.delivery
App version: 2.4.1; reviewed build: 421
Apple Team: DEMO123456 (fiction, not real Team ID)
Submission: REV-DEMO-01 (fixture, not a real Apple ID)

Issue R1: Reviewer lacks account/steps for sample proof upload.
Issue R2: Screenshot says "100% offline", server receipt requires network.
Issue R3: Build421 crashes on upload when connection drops.
Issue R4: A's thumbnail remains visible after A logout/B login.

For code fixes, source candidate 422 changes Swift/upload/cache.
Reviewer messages, statuses and accepted state are NOT actual.
~~~

**D2 — Kênh/metadata/items:**

~~~text
A. App version 2.4.1 build421 Accepted,
   In-App Event "Delivery Week" Rejected,
   Subscription "pro_access" Rejected.
   Submission state = Unresolved Issues.

B. An App Review message explicitly offers Bug Fix Submission
   for an eligible UPDATE of an app previously approved,
   with no legal/safety concern (separate branch).

C. Another rejection disagreed by the team: appeal is pending,
   and team considers resubmitting a different build.

D. A team wants expedited review before the app has been sent
   for review (independent branch).
~~~

**D3 — Provenance và offline data:**

~~~text
Reviewed: build421, source SRC-421, archive A, symbolic digest H421
After code fix: build422, source SRC-422, archive B
QA/tested candidate digest: H422-A (symbolic, not SHA-256)
Uploader candidate digest: H422-B (symbolic, different from H422-A)
Same approved bundle/team needed for update.

Account A / org-1: order73, proof-73 staged 18 MiB,
  operation op-73, server side-effect <= 1 BB-73.
Account B / org-2: order91 only; GET /orders/73 => 403.
iOS signed update421 -> 422 must preserve owner/file/op ID.
~~~

**D4 — Ba phép tính độc lập:**

~~~text
D4-A: File proof-73 = 18 MiB; upload chunk = 256 KiB.
D4-B: Review regression test plan = 240 mandatory tests:
      231 PASS, 3 FAIL, 6 NOT_RUN; one FAIL is a P0 tenant leak.
D4-C: Eligible accounts = 10,000; rollout 5%, then 20%
      cumulative; counts are planning targets, not installs.
Definition: 1 MiB = 1,048,576 bytes, 1 KiB = 1,024 bytes.
~~~

Các strings `H421/H422-A/H422-B` chỉ là nhãn; không dùng làm SHA-256 thật. Bảng Apple states cũng chỉ là fixture, **không** có kết quả review thật.

### 28.2. Hai mươi nhánh phải ra quyết định

| Nhánh | Input | Câu hỏi |
| --- | --- | --- |
| **P01 — D1-R1** | App chạy, chỉ thiếu demo steps | Có cần tăng build number? Trả lời thế nào? |
| **P02 — D1-R2** | Screenshot “100% offline” sai, code đúng | Có thể dùng lại binary nào? |
| **P03 — D1-R3** | App crash trong build421, Swift fix | Đường submit và regression? |
| **P04 — D1-R4** | B thấy thumbnail A sau logout | Có thể chỉ viết reply “fixed” không? |
| **P05 — D1** | Reviewer muốn xem đơn73 nhưng demo B không có quyền | Có nên cấp B token quyền A? |
| **P06 — D1** | Reviewer hỏi “màn proof ở đâu?” không nêu iOS | Nên clarifying như thế nào? |
| **P07 — D1** | Demo account 401 vì hết hạn, binary chạy | Server fix hay binary fix, xác minh gì? |
| **P08 — D2-A** | App item Accepted, event+subscription Rejected | Submission có được publish chưa? |
| **P09 — D2-A** | Business muốn bỏ event để release app | Các điều kiện/kết quả cần kiểm? |
| **P10 — D2-A** | Subscription Rejected nhưng app vẫn quảng cáo paywall | Có được hardcode premium=true cho reviewer? |
| **P11 — D2-B** | Apple nêu Bug Fix Submission eligible | Reply accept hay resubmit, khi nào? |
| **P12 — D2-C** | Appeal pending, team muốn new resubmit | Có ảnh hưởng appeal? |
| **P13 — D2-D** | Team xin expedited khi chưa submit review | Đúng quy trình không? |
| **P14 — D3** | QA tested IPA H422-A, uploader H422-B | Có tái dùng QA result không? |
| **P15 — D3** | `codesign` valid nhưng Team khác `DEMO123456` | Đủ chứng minh đúng app official không? |
| **P16 — D3** | Build422 fresh install PASS, chưa test 421→422 | Đã bảo đảm proof18MiB chưa? |
| **P17 — D3** | ACK loss, retry `op-73` ba lần | Số authoritative receipts tối đa? |
| **P18 — D4-A** | 18 MiB / 256 KiB | Tính bytes và chunks chính xác |
| **P19 — D4-B** | 231/240 PASS, 3 FAIL, 6 NOT_RUN | % PASS, GO/NO_GO và lý do? |
| **P20 — D4-C** | Rollout 5% →20% cumulative của 10.000 | Target từng stage/delta, có chứng minh installs không? |

### 28.3. Bài nộp mở rộng theo quy trình thực

1. Chuyển một App Review message **được che PII** thành issue card: guideline, item, trạng thái, observation, expected, owner và action.
2. Viết phản hồi R1 cho reviewer, gồm app version/build, test account ở đúng ASC Review Information và 5 bước đến màn proof.
3. Viết diff metadata R2, gồm screenshot VI/EN, mô tả offline chính xác và URL privacy/support.
4. Tạo demo environment synthetic với A/B credentials có scope; **không** đưa tài khoản production vào QA.
5. Tách một server-side fix khỏi một binary fix bằng test trên chính reviewed build421.
6. Viết reproduction cho R3 và test fail-first; giải thích tại sao chỉ `catch` exception chưa đủ.
7. Viết UI negative assertion cho R4 và backend B→73=403.
8. Viết server idempotency test khi `op-73` ACK-loss, assert một `BB-73`.
9. Thiết kế checklist 421→422 signed update: bundle/Team/Keychain/DB/file/owner.
10. Giải thích đường `Reply/Resubmit` trong `Unresolved Issues` với multi-item và giới hạn edit/remove.
11. Soạn bản appeal chỉ khi có bằng chứng guideline bị hiểu sai; tránh gọi request-info là appeal.
12. Soạn tiêu chí xin expedited review cho critical fix thật và tài liệu trước khi submit.
13. Kiểm chính sách Bug Fix Submission offer và owner của các issues được phép defer.
14. Tạo bảng source SHA/archive/IPA hash/dSYM UUID/ASC build ID cho 421 và422.
15. Viết báo cáo `NOT_RUN` cho device test chưa có, không tự gán PASS.
16. Kiểm data-loss và privacy khi backend demo config thay đổi.
17. Thiết kế protected macOS CI không cho PR từ fork đọc signing `.p12`/ASC `.p8`.
18. Lưu reviewer attachments synthetic/redacted và xác thực từng test log/build.
19. Xây kế hoạch review monitoring, Apple follow-up và release/rollback limitations.
20. Lập release GO/NO_GO packet có QA/backend/security/product approvals và actual ASC status.

### 28.4. Đáp án từng nhánh

| Nhánh | Đáp án đối chiếu |
| --- | --- |
| **P01** | **Không cần build mới** nếu code không lỗi: cung cấp demo credentials/steps qua App Review, test same 421 |
| **P02** | Sửa claim/screenshot, dùng **421** nếu chỉ metadata và Apple UI cho phép; reply/resubmit metadata đúng trạng thái |
| **P03** | Sửa Swift, tạo **build422**, Release/archive/sign, full regression/physical QA/ASC processing, resubmit |
| **P04** | **Không**; R4 là privacy P0, phải sửa binary/cache owner + backend verify + negative UI test |
| **P05** | **Không**; cấp reviewer quyền synthetic đúng account/tenant, B vẫn không xem order73 |
| **P06** | Hỏi device/iOS/step và cung cấp navigation/screenshot synthetic, không tự đổ lỗi Apple |
| **P07** | Có thể **server-only fix** nếu binary thật đúng; khôi phục synthetic account và E2E trên reviewed 421 rồi reply |
| **P08** | **Chưa**; submission `Unresolved Issues` tới khi xử lý/loại rejected items và được chấp thuận |
| **P09** | Chỉ remove rejected event nếu scope business chấp nhận; kiểm accepted app/subscription item, UI flow và submission trạng thái |
| **P10** | **Không**; cần StoreKit/entitlement/approved products và review info đúng, không bypass premium |
| **P11** | Nếu Apple **nêu rõ offer** và không safety/legal: có thể reply accept, không resubmit; fix next update |
| **P12** | Resubmit tạo vòng review mới, **appeal có thể bị đóng**; chọn một nhánh |
| **P13** | **Không**; phải submit app đầy đủ cho Review trước, sau đó mới request expedited riêng |
| **P14** | **Không**; H422-B là candidate khác, phải verify/retest/reapprove hoặc upload exact H422-A |
| **P15** | **Không**; signature đúng cryptographically nhưng Team khác expected, identity mismatch |
| **P16** | **Không**; phải test old→new trên same bundle/Team với file/hash/owner/op ID |
| **P17** | **Tối đa một `BB-73`**, dù có nhiều HTTP attempts |
| **P18** | **18.874.368 bytes**, `18×1024/256 = 72 chunks` |
| **P19** | `231/240 ×100 = 96,25%`; **NO_GO** vì P0 FAIL và 6 mandatory NOT_RUN |
| **P20** | 5%→**500**, 20% cumulative→**2.000**, tăng **1.500**; không chứng minh Apple đã cài |

### 28.5. Rubric

- **Hiểu Apple App Review statuses và chọn đúng route (30%)**: reply-only, metadata, server, new build, mixed items, appeal/offer/expedite.
- **Evidence và binary provenance (25%)**: exact build, dSYM/Team, IPA hash/ASC processing, reviewer accessibility.
- **Offline/privacy/QA correctness (30%)**: file18MiB, cross-tenant, idempotency và 421→422 signed upgrade.
- **Phép tính, kết quả trung thực và quyết định (15%)**: 72 chunks, 96,25%, rollout cumulative; không biến fixture thành actual PASS.

Bài đạt khi người học không tìm đường “qua App Review bằng cách tăng build number”, mà chứng minh được **đúng nguyên nhân → đúng loại sửa → đúng bằng chứng → đúng đường gửi lại**, trong khi không đánh đổi dữ liệu người dùng.

## 29. Runbook xử lý phản hồi, checklist và báo cáo incident/re-submission

### 29.1. Hai mươi bước từ review message đến quyết định gửi lại

1. **Ghi sự kiện**: app/bundle/platform, version/build, submission/item IDs, Apple status và toàn văn message/guideline.
2. **Phân loại trạng thái**: `Unresolved Issues` submission khác `Rejected` item/app; `Developer Rejected` là rút chủ động.
3. **Inventory nhiều items**: app version, IAP/subscription, In-App Event, assets; ghi `Accepted/Rejected` riêng từng item.
4. **Chọn owner**: iOS, backend, security/privacy, metadata/product, release engineering và reviewer contact.
5. **Thu chứng cứ an toàn**: screenshot review, OS/repro/environment, redacted logs; **không có raw customer proofs/tokens/keys**.
6. **Đọc guideline thật**: không đoán từ mã số; tham khảo phiên bản guidelines hiện hành và xin làm rõ nếu message mơ hồ.
7. **Chọn đường giải quyết**: information → reply; metadata → edit/reply; server → safe fix/reply; binary → new candidate/resubmit; appeal/offer/expedite khác luồng.
8. **Nếu reviewer thiếu demo access**, tạo synthetic account có scope và data không thật, test đúng binary đang review.
9. **Nếu metadata sai**, sửa mọi locales/screenshots/URLs, kiểm chính xác claims và review item/ASC UI restrictions.
10. **Nếu server fix**, test backwards compatibility với users bản trước, tenant auth, TLS, stable `op-73`/receipt side effect.
11. **Nếu binary fix**, tạo reproduction fail-first, xác định root cause, thiết kế regression trước khi thay code.
12. **Review changed inputs**: Swift/SDK/Info.plist/cert/entitlements/Keychain, dependencies, metadata, API contract.
13. **Build/release candidate mới**, pin source SHA, Xcode/SDK, signing identity, build ID, `.xcarchive`/IPA hash nếu có.
14. **Verify artifacts**: `codesign --verify`, Team/bundle, signed entitlements, nested code, dSYM UUID, privacy manifest.
15. **Test trên đúng build**: XCTest/physical iOS, TestFlight nếu phù hợp, crash/offline/permission/reviewer navigation.
16. **Test update và dữ liệu**: 421→422 với `proof-73` 18 MiB, `op-73`, A/B UI isolation, backend B→73=403/one receipt.
17. **Audit tình trạng tất cả issues**: không resubmit khi còn issue Apple đã nêu chưa sửa; không bypass security gates.
18. **Phê duyệt nội bộ**: QA/backend/security/release/product sign-off và immutable artifact/test evidence.
19. **Thực hiện đúng thao tác Apple**: Reply, Edit/Add for Review/Resubmit, chọn build mới hoặc appeal/offer/expedite theo đúng điều kiện; không chạy các nhánh xung đột đồng thời.
20. **Theo dõi hậu quả**: message response, ASC processing/status, reviewer follow-up, approval/release/rollout, monitoring và postmortem nếu lặp từ chối.

### 29.2. Anti-pattern và cách sửa

| Anti-pattern | Rủi ro | Cách làm đúng |
| --- | --- | --- |
| Rejection email → tăng build ngay | Restart review dù chỉ hỏi info | Đọc guideline/reply-first khi thích hợp |
| Bỏ qua `Unresolved Issues` item-level | Rejected IAP/event chặn accepted app | Resolve từng item |
| “App Accepted” ⇒ tất cả live | Submission còn rejected items/hold release | Check submission/completion/store |
| Đổi screenshot nhưng không kiểm app thực | Marketing sai feature | Test exact build + locales |
| Demo account hết hạn giữa review | Reviewer không vào được tính năng | Stable synthetic account/scoped access |
| Demo account là prod admin | Lộ customer data/quyền rộng | Synthetic tenant/least privilege |
| Tắt MFA/tenant auth toàn hệ thống để reviewer vào | Security breach | Approved demo mode/access |
| Đưa raw customer proof trong video | Privacy leak | Synthetic/redacted attachments |
| Gửi signing `.p12`/ASC `.p8` trong ticket | Secret compromise | Protected CI vault/roles |
| Dùng `Reply` để formal appeal | Sai form | App Review Board appeal |
| Appeal đồng thời resubmit | Appeal có thể bị đóng | Chọn một decision path |
| Xin expedite khi chưa submit | Không hợp lệ | Submit đầy đủ trước, xin sau khi có lý do |
| Tự nhận Bug Fix offer mà Apple không nêu | Kỳ vọng sai | Đọc exact offer language |
| Defer safety issue theo Bug Fix | Người dùng bị hại | P0 NO_GO |
| Rút submission nhưng đổ Apple “Rejected” | Audit sai nguyên nhân | Ghi `Developer Rejected` |
| Chỉ TestFlight build421 sau khi sửa422 | Không kiểm binary mới | Check `CFBundleVersion` on device |
| Dùng dSYM mới giải crash build cũ | UUID mismatch | Exact dSYM/image UUID |
| Source SHA giống nên IPA bytes chắc giống | Toolchain/Build settings khác | Actual digest/provenance |
| Test fresh install422 và gọi migration PASS | Bỏ lỗi update/dữ liệu | Test 421→422 signed upgrade |
| Catch crash bằng xoá outbox | Mất proof 18MiB | Durable recovery/idempotency |
| B nhìn thấy proof A nhưng server 403 | Local privacy leak vẫn tồn tại | UI/repository isolation |
| Backend B→73=200 vì reviewer account | Cross-tenant bypass | Scope demo accounts, deny unauthorized |
| Test 231/240 xanh che P0 | Severity ≠ percentage | Gate fail-closed |
| 6 tests NOT_RUN được tính PASS | False evidence | Track `NOT_RUN`/block |
| Reply “we fixed it” khi chưa chạy QA | Sai sự thật/reject lại | Map claims to actual run IDs |
| Upload IPA khác candidate QA | Unknown behavior | Immutable hash/promotion |
| Apple `UPLOAD_ACCEPTED` ⇒ approved | Processing/Review còn tiếp | Track statuses separately |
| Release approved ⇒ mọi users updated | Staged/region/OS constraints | Monitor installed cohort |
| Reviewer im lặng ⇒ cancel rồi gửi lại | Mất review position/accepted items | Reply/clarify, only cancel with reason |

### 29.3. Checklist phản hồi reviewer

- [ ] Đã mở **đúng App Review submission** và đọc đủ messages/attachments Apple.
- [ ] Ghi app bundle ID, version, build, Team, ASC status/item status theo thực tế.
- [ ] Mã guideline được trích nguyên từ phản hồi, không suy đoán.
- [ ] Bằng chứng “trước fix” trên reviewed build421 được lưu/redacted.
- [ ] Mỗi issue có owner/root cause/changed code, metadata hoặc server và expected.
- [ ] Demo accounts synthetic và reviewer steps hoạt động trên **đúng build**.
- [ ] App Review contact info/notes đủ, không có credential thật trong tài liệu public.
- [ ] Metadata mọi locales/screenshots/claims/URLs khớp behavior.
- [ ] Nếu chỉ reply/info/server fix, kiểm **không phải create new binary** và không vô tình restart review.
- [ ] Nếu binary fix, source/Team/bundle/CFBundleVersion/SDK and archive build422 xác minh.
- [ ] IPA checksum từ actual bytes nếu export, upload chính candidate đã approve.
- [ ] `codesign`, signed entitlements, nested frameworks/extensions, dSYM UUID actual PASS.
- [ ] Crash reproduction và regression on signed Release422 actual PASS.
- [ ] Device iOS thấp nhất/hiện hành, permissions/network/URLSession, scene lifecycle tests completed.
- [ ] 421→422 giữ `proof-73` size 18 MiB, checksum, owner A và `op-73`.
- [ ] A logout/B login: không render A thumbnail, callback A không leak.
- [ ] B token GET order73 trả backend403; auth không dựa vào client `BuildConfig`.
- [ ] Retry `op-73` sau ACK-loss tạo ≤1 `BB-73` authoritative receipt.
- [ ] SDK privacy manifests, required-reason APIs, StoreKit/IAP nếu bị nêu được kiểm.
- [ ] Multi-item `Unresolved Issues`: từng item resolved/removed với approval scope.
- [ ] Appeal và resubmission không cùng thực hiện nếu conflict.
- [ ] Bug Fix Submission offer **được Apple nêu rõ** trước khi reply accept.
- [ ] Expedited review **chỉ sau khi submit** và có lý do cấp bách thật.
- [ ] Các checks P0/missing/evidence statuses không bị ghi PASS bằng tay.
- [ ] Reply có từng issue, version/build, steps, change, evidence; không phô secrets.
- [ ] ASC receipt/message và processing status được theo dõi, không tự ghi approved.
- [ ] QA/backend/security/release/product owners phê duyệt actual candidate.
- [ ] Nếu approved, phân biệt `Pending Developer Release`, `Ready for Distribution` và user installation.
- [ ] Bài này chưa làm QA học thuật STEP6, chưa chạy actual Xcode/TestFlight hoặc thao tác ASC.

### 29.4. Incident/evidence report giả lập không đánh dấu công việc chưa chạy thành PASS

~~~yaml
incidentId: "DELIVERY-REVIEW-010"
platform: "iOS"
appBundleId: "com.example.delivery"
appleTeam: "DEMO123456 (fixture)"
version: "2.4.1"
reviewedBuild: "421"
candidateBuild: "422"
reviewMessageId: "NOT_CAPTURED"
guidelinesCited: "NOT_CAPTURED"
issueClassification: "NOT_VERIFIED"
appleSubmissionStatus: "UNKNOWN"
rootCauseR3Crash: "NOT_VERIFIED"
rootCauseR4Privacy: "NOT_VERIFIED"
sourceSha: "NOT_CAPTURED"
codesignAndEntitlements: "NOT_RUN"
testFlightBuild: "NOT_AVAILABLE"
deviceUpgrade421to422: "NOT_RUN"
offlineProofBytes: 18874368
offlineProofIntegrity: "NOT_RUN"
accountBOrder73Http403: "NOT_RUN"
op73ExactlyOneReceipt: "NOT_RUN"
reviewerDemoAccount: "NOT_VERIFIED"
replyStatus: "NOT_SENT"
resubmitStatus: "NOT_SUBMITTED"
appleDecision: "UNKNOWN"
releaseGate: "NO_GO_UNTIL_EVIDENCE"
owner: "ios-release"
~~~

**Không có thao tác Apple nào trong mẫu đã thực thi.** `DEMO123456` không phải Team ID thật; `op-73` là operation synthetic. Bảo vệ source logs và test fixtures trong registry có quyền, không gửi file camera/chứng từ thật cho reviewer.

### 29.5. Nếu không thể xử lý ngay

- **Reviewer chưa trả lời clarifying question**: giữ issue ở `WAITING_APPLE`, không tự ghi rejected bug fixed.
- **Mac/Xcode/device lab không sẵn**: `BLOCKED_INFRA` và giữ release gate, không bỏ test ký/physical.
- **Apple processing build422 chưa completed**: `BLOCKED_DISTRIBUTION`, chưa chọn submission.
- **Lỗi tenant security P0**: containment/feature kill-switch có kiểm quyền nếu phù hợp, fix server/client, không defer theo offer.
- **App Store không cung cấp downgrade tức thì**: giữ backward-compatible server/API cho 421, bảo vệ dữ liệu tồn đọng, hotfix app mới theo quy trình.
- **Không đủ quyền ASC**: nhờ Account Holder/Admin/App Manager được ủy quyền đúng role, không dùng credential chia sẻ trái policy.
- **Reviewer lặp lại cùng issue sau resubmit**: so actual uploaded build/hash với QA candidate, demo environment, review note/repro và guideline, làm postmortem chứ không gửi lại mù.

## 30. Tài liệu chính thức, câu hỏi tự kiểm và kết luận

### 30.1. App Review statuses, reply và xử lý Unresolved Issues

- Apple Developer — [Track a submission's review status](https://developer.apple.com/help/app-review/after-submitting-for-review/review-status/): khi nào **không cần** resubmit để cung cấp thông tin/metadata/server fix; khi nào cần new build; ảnh hưởng của appeal.
- Apple Developer — [Reply to App Review messages](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/reply-to-app-review-messages/): `Reply to App Review`, quyền Account Holder/Admin/App Manager, đính kèm bằng chứng, metadata dùng lại cùng build.
- Apple Developer — [App and submission statuses](https://developer.apple.com/help/app-store-connect/reference/app-information/app-and-submission-statuses/): tách app version, submission và item, `Unresolved Issues`/`Accepted`/`Rejected`/`Developer Rejected`/`Pending Developer Release`.
- Apple Developer — [Manage a submission with unresolved issues](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/manage-a-submission-with-unresolved-issues/): edit/remove rejected items, `Add for Review/Resubmit` và giới hạn item trong submission.
- Apple Developer — [Submit an app](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/submit-an-app/): build/version metadata, `Add for Review` và `Submit for Review` là hai bước riêng.
- Apple Developer — [Submit an In-App Purchase](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/submit-an-in-app-purchase): review IAP/subscription items, edit rejected items và resubmit.
- Apple Developer — [Overview of submitting for review](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/overview-of-submitting-for-review/): submissions có nhiều items/platforms và messages.

### 30.2. Clarification, appeal, Bug Fix Submission, expedite và withdrawal

- Apple Developer — [Contact App Review for help with a submission](https://developer.apple.com/help/app-review/after-submitting-for-review/contact-app-review/): hỏi cụ thể guideline/steps, liên hệ reviewer và không dùng Reply làm form appeal/expedite.
- Apple Developer — [Appeal to the App Review Board](https://developer.apple.com/help/app-review/after-submitting-for-review/appeal-to-the-app-review-board/): luận chứng theo từng guideline và bằng chứng, không appeal request-info.
- Apple Developer — [Accept Bug Fix Submission offers](https://developer.apple.com/help/app-review/after-submitting-for-review/bug-fix-submissions): chỉ khi Apple nêu rõ offer, update của app đã được approved và không vướng legal/safety, reply accept không resubmit; fix next update.
- Apple Developer — [Request expedited review](https://developer.apple.com/help/app-review/after-submitting-for-review/request-expedited-review): cần **đã submit**, critical bug/event rationale, không đảm bảo được ưu tiên.
- Apple Developer — [Remove a submission from review](https://developer.apple.com/help/app-store-connect/manage-submissions-to-app-review/remove-a-submission-from-review): developer-rejected, restart review, khả năng ảnh hưởng accepted items.

### 30.3. Guidelines, reviewer access và build identity

- Apple Developer — [App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): `2.1` completeness, `2.3` metadata, `3.1` payments, `4.2` functionality, `5.1` privacy và các phần khác **theo phiên bản hiện hành**.
- Apple Developer — [App Review — Avoiding common issues](https://developer.apple.com/app-store/review/): crash, broken URLs, placeholder contents, test account, contact info, metadata và app completeness.
- Apple Developer — [Platform version information / App Review Information](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information): reviewer contact/notes/demo account credentials, cách cập nhật review details.
- Apple Developer — [App Store review details API](https://developer.apple.com/documentation/appstoreconnectapi/app-store-review-details): thuộc tính review contacts/accounts/notes và attachments.
- Apple Developer — [View builds and metadata](https://developer.apple.com/help/app-store-connect/manage-builds/view-builds-and-metadata/): upload status `Processing/Failed/Complete`, kiểm actual build; chú ý build number reuse có thể được phép khi upload processing `Failed`.
- Apple Developer — [Upload builds](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds): Xcode/Transporter, bundle ID + version record, processing trước khi build xuất hiện.
- Apple Developer — [Create a new version](https://developer.apple.com/help/app-store-connect/update-your-app/create-a-new-version/): version/build update và cách chọn build trước App Review.
- Apple Developer — [Distribute for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases): Xcode Release archive, signing/export, TestFlight và App Store build.
- Apple Developer — [Using the latest code signature format](https://developer.apple.com/documentation/xcode/using-the-latest-code-signature-format): code signatures và App Store re-signing, đọc đúng artifact stage.
- Apple Developer — [App privacy details](https://developer.apple.com/app-store/app-privacy-details/): privacy labels và dữ liệu thu thập/tracking.
- Apple Developer — [Third-party SDK requirements](https://developer.apple.com/support/third-party-SDK-requirements/): privacy manifests, API reasons và SDK signatures theo policy áp dụng.
- Apple Developer — [TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/): Apple-processed build testing, groups và giới hạn beta.
- OWASP — [Mobile Application Security](https://mas.owasp.org/): góc nhìn kiểm privacy/security, không thay chính sách Apple.
- GitHub Docs — [Secure use of GitHub Actions](https://docs.github.com/en/actions/reference/security/secure-use): quyền signing/upload credentials và untrusted PR code.

**Quy tắc cập nhật:** Các tên trạng thái, quyền role, guidelines và thao tác ASC có thể đổi. Bài phản ánh hướng dẫn Apple kiểm tại **15/12/2026**; trước mỗi submission thực phải đọc **message Apple đang có** và documentation của Xcode/App Store Connect đang dùng. Không tuyên bố Apple đã review/approve từ việc tài liệu hướng dẫn nêu đường xử lý.

### 30.4. Hai mươi câu hỏi tự kiểm

1. Tại sao nhận rejection không đồng nghĩa tạo build mới ngay?
2. `Unresolved Issues` cấp submission khác `Rejected` cấp item thế nào?
3. Khi Apple chỉ xin thêm reviewer steps, nên reply hay resubmit?
4. Sửa screenshot metadata có bắt buộc tăng `CFBundleVersion` không?
5. Khi demo account hết hạn, cần kiểm điều gì trên same reviewed build?
6. Nếu code crash ở build421 thì đường xử lý đúng là gì?
7. Tại sao cùng Git source nhưng exported IPA hash khác cần điều tra provenance?
8. `codesign --verify` PASS có chứng minh backend B được đọc order73 không?
9. TestFlight 422 fresh install PASS có chứng minh 421→422 migration không?
10. Nếu server đã commit `op-73` nhưng ACK mất, ai bảo đảm một receipt?
11. Reviewer cần quyền vào order73, có nên tắt tenant authorization toàn server không?
12. Submission có app version Accepted và IAP item Rejected có được publish không?
13. Khi một rejected item đã remove khỏi submission, có nên tự giả nó được add lại dễ dàng không?
14. Khi appeal đang pending, resubmit ảnh hưởng thế nào?
15. Bug Fix Submission có thể được tự nhận trong mọi lần sửa lỗi không?
16. Xin expedited review trước khi submit có hợp lệ không?
17. Vì sao `Developer Rejected` không chứng minh Apple từ chối kỹ thuật?
18. Báo cáo “231/240 PASS” có đủ GO khi còn P0 và NOT_RUN không?
19. Có thể gửi screenshot/raw proof thật để “làm Apple tin” không?
20. Cần những bằng chứng nào để nói build422 đã được App Review chấp thuận/phát hành?

**Đáp án tự đối chiếu:** (1) Info/metadata/server có thể reply, binary mới cần new build; (2) submission có nhiều items, item accepted/rejected độc lập; (3) reply; (4) không, nếu binary unchanged và status cho sửa; (5) auth/login/feature flow, reviewer access và backend scopes; (6) code fix→422 signed build→regression→submit; (7) archive/export/toolchain/provenance khác, compute actual digest; (8) không, backend tenant auth riêng; (9) không, test update existing data; (10) unique server idempotency `op-73` và stable client op ID; (11) không, demo synthetic scoped; (12) không cho tới khi rejected item resolved/removed thích hợp; (13) không, Apple workflow có restriction; (14) appeal có thể đóng khi resubmit; (15) chỉ khi Apple offer đúng điều kiện; (16) không, phải submit trước; (17) developer tự rút; (18) **NO_GO**; (19) không, dùng synthetic/redacted; (20) ASC actual decision/status, selected build/processing, review and distribution stage distinct.

### 30.5. Mười nguyên tắc chốt

1. **Đọc message và guideline trước khi hành động**, không đoán qua email subject.
2. **Mỗi issue có loại, owner, trạng thái, bằng chứng, hướng xử lý rõ.**
3. **Thông tin/metadata/server-side fix không mặc định cần binary mới.**
4. **Binary bug cần new candidate + signed QA/regression** rồi mới submit.
5. **Unresolved Issues là submission nhiều items**, Accepted một item không bảo đảm completed.
6. **Appeal, expedited review và Bug Fix offer là các quy trình riêng**, không tự kết hợp bừa.
7. **Demo reviewer phải đủ quyền hợp lệ nhưng không lộ customer data/secret.**
8. **Source SHA, archive/signing, dSYM, IPA hash và ASC build ID** phải khớp candidate được kiểm.
9. **Kiểm user data qua update 421→422 và A/B privacy**, không đánh đổi correctness lấy review pass.
10. **Trạng thái Apple và CI chỉ được công bố từ actual evidence**, `NOT_RUN` không bao giờ là PASS.

**Kết luận:** xử lý phản hồi rà soát của Apple đòi hỏi một quy trình **phân loại–điều tra–sửa đúng tầng–kiểm đúng artifact–trả lời/gửi lại đúng cửa**. Khi chỉ thiếu thông tin hoặc metadata/backend có thể sửa an toàn, hãy trả lời App Review và dùng lại build nếu hợp lệ; khi binary lỗi, phải có build mới, signed release QA, test upgrade và đủ evidence trước resubmission. Nếu tranh chấp kết luận, dùng clarification/appeal; nếu cần ưu tiên, chỉ xin expedited sau submission và đúng lý do; nếu Apple đưa Bug Fix Submission offer, hiểu điều kiện và trách nhiệm sửa update kế tiếp. Đối với Delivery, **proof 18 MiB của A, quyền B không xem A và duy nhất một `BB-73` cho `op-73`** là các kiểm tra bắt buộc dù reviewer không nhắc. Một quyết định GO đáng tin phải gắn với **đúng bản đã Apple xem và đúng bản sắp gửi**, không chỉ lời giải thích hay tỷ lệ tests xanh.

**Phạm vi thực hiện:** Bài là tài liệu đào tạo được biên soạn một lần. **Chưa chạy Xcode/XCTest/codesign trên app thật, chưa gửi hoặc trả lời App Review, chưa thay metadata/backend production, chưa thao tác TestFlight/App Store Connect và chưa chạy QA học thuật STEP 6.**

