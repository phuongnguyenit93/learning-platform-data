# Chuẩn bị chính sách riêng tư cùng hướng dẫn truy cập để xét duyệt

> **Học phần:** Phát hành Google Play  
> **Dịch vụ:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android với Kotlin, Jetpack Compose, ViewModel và luồng dữ liệu, lưu Room, đồng bộ khi mất mạng qua WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.  
> **Trọng tâm:** chuẩn bị **Privacy Policy**, khai báo **Data safety** và **App access / sign-in details** để người xét duyệt Google Play có thể kiểm tra đúng chức năng và cách xử lý dữ liệu của bản phát hành, không phải vượt qua cơ chế bảo vệ bằng tài khoản thật.
>
> **Lưu ý phạm vi:** Đây là tài liệu thực hành và mẫu điền có điều kiện, **không phải chính sách riêng tư đã được phê duyệt cho một ứng dụng cụ thể**, cũng không thay thế tư vấn pháp lý. Tên ứng dụng, endpoint, dữ liệu và tài khoản bên dưới là giả định. Chỉ khai báo những điều **đã xác minh từ APK/AAB, SDK, backend và quy trình vận hành thực**. Quy tắc/biểu mẫu Play Console có thể thay đổi; kiểm tra hướng dẫn chính thức tại thời điểm gửi bản phát hành.

## 1. Tình huống xuyên suốt: Sổ Tay phát hành bản beta

Nhóm phát triển ứng dụng **Sổ Tay** có giao diện Jetpack Compose. Người dùng đăng nhập, lưu và chỉnh sửa ghi chú offline trong **Room**, sau đó WorkManager gửi các thay đổi lên backend khi mạng khả dụng. Màn `Settings` có nút “Quyền riêng tư” và “Xóa tài khoản”.

Nhóm chuẩn bị AAB để đưa lên **Google Play internal testing**, nhưng người xét duyệt không thể vào màn ghi chú vì app cần đăng nhập; một thành viên lại định điền **“Không thu thập dữ liệu”** trong Data safety vì “Room chỉ lưu nội bộ”.

Đây là hai vấn đề **khác nhau nhưng liên quan**:

1. **Sai thông tin quyền riêng tư:** Room lưu local không nhất thiết là “thu thập” theo định nghĩa Data safety, **nhưng** khi WorkManager đồng bộ email/tài khoản/nội dung ghi chú lên server thì dữ liệu đi **ra khỏi thiết bị**; phải đánh giá lại việc thu thập và chia sẻ.
2. **Không đủ khả năng xét duyệt:** nếu người xét duyệt không có tài khoản thử ổn định, không truy cập được nội dung sau login, phần chức năng bị hạn chế có thể không được kiểm tra đầy đủ.

Mục tiêu bài: tạo một **bộ hồ sơ xét duyệt có bằng chứng** gồm trang privacy policy công khai, đường dẫn trong app, Data safety khớp với thực tế, cơ chế xóa tài khoản/dữ liệu khi áp dụng và hướng dẫn đăng nhập bằng tiếng Anh cho người xét duyệt.

## 2. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **Privacy Policy**, **Data safety**, **App access / sign-in details**, in-app prominent disclosure/consent và thông tin pháp lý khác.
2. Lập **bản đồ luồng dữ liệu** từ Compose → ViewModel → Room → WorkManager → API/backend → SDK bên thứ ba.
3. Xác định dữ liệu chỉ xử lý local và dữ liệu **được gửi ra khỏi thiết bị**, không đánh đồng hai khái niệm.
4. Nhận biết việc thu thập/chia sẻ có thể xảy ra thông qua SDK analytics, crash reporting, ads hoặc backend subprocessors.
5. Viết một chính sách riêng tư minh bạch về loại dữ liệu, mục đích, nơi nhận, bảo mật, thời hạn giữ và cách xóa.
6. Đảm bảo URL privacy policy công khai, không đòi đăng nhập, không giới hạn địa lý, hiển thị tốt trên điện thoại và truy cập được từ app.
7. Liên kết các câu trả lời Data safety với bằng chứng, phân biệt `required`/`optional`, `collected`/`shared` và các trường hợp ngoại lệ của Play.
8. Hiểu cơ chế yêu cầu xóa tài khoản và dữ liệu khi ứng dụng cho phép tạo tài khoản.
9. Chuẩn bị **reviewer access** với tài khoản thử riêng, thông tin đăng nhập tái sử dụng được, hợp lệ bất kể vị trí và có thể truy cập các tính năng sau login.
10. Xử lý OTP, MFA, SSO, QR, membership, geofence và paywall một cách hợp lệ, không phát tán khóa truy cập quyền cao.
11. Test trạng thái offline/online, A/B session, dữ liệu demo, quyền truy cập và luồng xóa dữ liệu.
12. Thiết kế ownership/CI checklist để thông tin Play Console khớp AAB và thay đổi SDK.
13. Phân loại lý do review bị từ chối và quy trình sửa, gửi lại.
14. Viết bug report/evidence để người khác xác minh, không cần gửi ghi chú cá nhân hoặc token.
15. Phân biệt “đã chuẩn bị hồ sơ” với “đã được Google Play duyệt”.

## 3. Năm nhóm thông tin thường bị trộn lẫn

| Nhóm | Người dùng/đội review nhìn thấy gì? | Nhiệm vụ |
|---|---|---|
| **Privacy Policy** | Trang chính sách riêng tư qua URL công khai và link/text trong app. | Giải thích minh bạch việc truy cập, thu thập, sử dụng, chia sẻ, bảo vệ, lưu giữ và xóa dữ liệu. |
| **Data safety** | Các nhãn/tuyên bố trên store listing của Google Play, do developer khai. | Trả lời form theo các loại dữ liệu và định nghĩa Play; bao gồm SDK đã tích hợp. |
| **App access / sign-in details** | Thông tin chỉ dẫn trong Play Console phục vụ xét duyệt. | Cho reviewer vào được **tất cả chức năng cần kiểm tra**, kể cả phần bị login/paywall/geofence hạn chế. |
| **Prominent disclosure & consent** | Giải thích/đồng ý **trong trải nghiệm ứng dụng** khi hành vi thu thập dữ liệu thuộc trường hợp cần công bố/đồng ý riêng. | Không lấy Privacy Policy hoặc Data safety thay thế cho dialog/permission/consent bắt buộc. |
| **Account/data deletion** | Nút xóa tài khoản trong app và đường link web yêu cầu xóa (khi chính sách áp dụng). | Để user yêu cầu xóa tài khoản và dữ liệu liên quan, xử lý server/local/outbox/backup đúng policy. |

Một nhóm có thể làm rất tốt Privacy Policy nhưng vẫn bị vướng **review access**; hoặc reviewer vào app thành công nhưng Data safety khai sai vì chưa kiểm SDK.

## 4. Chính sách chính thức là nguồn gốc, không phải mẫu chung trên internet

Các tài liệu Google Play cần xem theo thời điểm gửi:

- [User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311) — privacy policy, Data safety, user data practices và deletion.
- [Provide information for the Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469) — định nghĩa data collection/sharing, SDK, các loại dữ liệu.
- [Prepare your app for review](https://support.google.com/googleplay/android-developer/answer/9859455) — App content, sign-in details và những thông tin cần cho việc xét duyệt.
- [Requirements for providing sign-in details](https://support.google.com/googleplay/android-developer/answer/15748846) — tài khoản reviewer, OTP/MFA, quyền truy cập, ngôn ngữ.
- [App account deletion requirements](https://support.google.com/googleplay/android-developer/answer/13327111) — in-app path và external web resource cho ứng dụng cho phép tạo tài khoản.

**Điểm đã được chính sách nêu:** Google Play yêu cầu **mọi ứng dụng** cung cấp privacy policy, kể cả app không xử lý dữ liệu cá nhân nhạy cảm, và policy phải nằm trong Play Console **và** có link/text ở trong app. Trường Data safety phải chính xác và phù hợp policy; sign-in details cần giúp reviewer truy cập những phần bị hạn chế.

## 5. Bắt đầu từ sơ đồ dữ liệu thực, không bắt đầu từ form

Trước khi soạn câu “chúng tôi thu thập…”, hãy xem hệ thống **thực sự làm gì**.

```mermaid
flowchart TD
    UI["Compose: Login / Notes / Settings"] --> VM["ViewModel / StateFlow"]
    VM --> ROOM["Room: notes + outbox + account scope"]
    ROOM --> WORK["WorkManager: pending commands"]
    WORK --> API["TLS API: sync notes / account"]
    API --> BACKEND["Backend: auth + notes + logs"]
    BACKEND --> THIRD["Processors/SDK services nếu có"]
    VM --> ANALYTICS["Analytics/crash SDK nếu đã tích hợp"]
    UI --> BROWSER["Browser: privacy policy / deletion link"]
    BACKEND --> DELETE["Account deletion handler & retention policy"]
```

Với **từng mũi tên**, ghi bằng chứng:

- Loại dữ liệu cụ thể.
- Nguồn và nơi đến.
- Có ra khỏi thiết bị không?
- Mục đích và bên nào truy cập/nhận?
- Bắt buộc/tuỳ chọn, người dùng có thể từ chối không?
- Cách mã hóa truyền/lưu, retention và deletion.
- Tên SDK/processor hoặc hợp đồng dịch vụ nếu có.
- File/endpoint/tính năng và cách test để xác minh.

**Không suy đoán “chắc có Firebase” hoặc “chắc có quảng cáo”** từ việc đây là ứng dụng Android. Chỉ đưa SDK/luồng dữ liệu **thực sự được dùng** vào inventory.

## 6. Mô hình dữ liệu giả định cho Sổ Tay

Để người học có trường hợp áp dụng, ta **giả định** Sổ Tay beta có:

1. Người dùng đăng ký bằng email và mật khẩu qua backend; server lưu mã tài khoản và thông tin xác thực.
2. Ghi chú được lưu local bằng Room, gồm `noteId`, `ownerId`, tiêu đề, nội dung, `localRevision`.
3. Khi user bật đồng bộ, WorkManager gửi các cập nhật ghi chú và metadata outbox tới backend của Sổ Tay.
4. App dùng HTTPS cho đồng bộ; backend giữ bản dữ liệu server theo retention policy sẽ được nhóm **xác định và triển khai**, không tự đặt thời gian.
5. Một SDK crash reporting có thể được bật ở bản thật **nếu kiểm kê có**; bài dùng nó làm nhánh điều kiện chứ không mặc định.
6. App cho phép tạo tài khoản, vì vậy phải có đường xóa tài khoản và liên quan dữ liệu khi áp dụng chính sách Play.
7. Reviewer có môi trường demo ổn định, dữ liệu tổng hợp, không là tài khoản user thật; có thể có hai vai trò account thử A/B nếu cần kiểm ownership.

**Các giả định không cho phép điền form thay sản phẩm thật.** Ví dụ nếu backend lưu thêm IP/device identifiers, SDK analytics gửi events hoặc app có push notifications, inventory và khai báo phải bổ sung.

## 7. Bảng kiểm kê dữ liệu trước khi viết policy

| Luồng giả định | Vị trí | Có rời thiết bị? | Cần làm rõ trước khi khai |
|---|---|---|---|
| Email đăng ký/đăng nhập | Compose → TLS backend | **Có** | Identifier, authentication, retention, account deletion. |
| Tiêu đề/nội dung ghi chú chỉ lưu Room | Local DB | **Không, nếu thực sự chưa gửi** | Nội dung riêng tư vẫn cần bảo vệ; không mặc định collected trong Data safety. |
| Ghi chú từ outbox đồng bộ lên server | WorkManager → API | **Có** | Các loại dữ liệu phù hợp form, mục đích sync, nơi nhận, cách xóa. |
| Token truy cập | Client ↔ auth server | **Tùy flow** | Không log, xác định dữ liệu nào truyền và có được lưu ngoài máy. |
| Crash reports | App → SDK/backend (nếu bật) | **Có thể có** | Crash logs, diagnostics, device IDs, nhà cung cấp và purposes. |
| Analytics events | App → analytics (nếu bật) | **Có thể có** | Event payload, user IDs, opt-in/out, processor/sharing. |
| Xuất ghi chú do user chọn | Android Share Sheet → ứng dụng nhận | **Chuyển cho app khác theo thao tác user** | Phân biệt user-initiated transfer và định nghĩa sharing/ngoại lệ của Play. |
| Backup/restore | Hệ thống hoặc cloud tùy config | **Tùy** | Android backup configuration, bản sao dữ liệu, retention và user expectation. |
| Support inquiry | Người dùng chủ động liên hệ | **Tùy kênh** | Email/ticket, retention, nhà cung cấp helpdesk. |

**Không dùng một checkbox duy nhất “No data collected” để mô tả toàn app** chỉ vì có Room. Phải đánh giá **mọi đường truyền ra khỏi thiết bị**, kể cả background WorkManager và thư viện bên thứ ba.

## 8. Data safety: “collected” có nghĩa gì?

Theo hướng dẫn điền form của Google Play, **collection** về cơ bản là **dữ liệu được truyền từ ứng dụng ra ngoài thiết bị**. Điều này gồm dữ liệu do app tự truyền và dữ liệu do SDK/thư viện tích hợp truyền.

Ví dụ:

- Note body được lưu chỉ trong Room, không gửi ra đâu: **local-only**, thường không khai là collected chỉ do lưu trên máy.
- Note body sau đó được upload lên server để sync: **đã truyền ra khỏi thiết bị**, cần xác định loại dữ liệu phù hợp Data safety.
- Crash SDK gửi crash logs/diagnostics: phải kiểm category và thu thập/chia sẻ theo cách SDK hoạt động.
- Dữ liệu pseudonymous có thể liên kết trở lại người dùng: **không tự được miễn** chỉ vì đã hash hoặc thay bằng opaque ID.
- Ephemeral processing, on-device processing và end-to-end-encrypted flows có **định nghĩa/ngoại lệ cụ thể** trong hướng dẫn; không tự suy “dữ liệu có TLS là E2EE”.

Một ngoại lệ “không cần hiển thị là collection” hoặc một trường hợp form xử lý riêng **không có nghĩa** app được giấu hành vi này khỏi Privacy Policy hoặc bỏ qua yêu cầu consent/quyền riêng tư khác.

## 9. Data safety: “shared” không đồng nghĩa mọi lần gửi lên server

**Sharing** theo form là chuyển dữ liệu theo các tình huống định nghĩa của Play tới một bên thứ ba. Có trường hợp nhà cung cấp xử lý dữ liệu thay developer theo ràng buộc cụ thể được xem xét khác; cũng có các ngoại lệ cho một số transfer do user chủ động hoặc mục đích pháp luật.

Đặt ba câu hỏi:

1. Backend thuộc pháp nhân developer hay một bên thứ ba độc lập?
2. Có SDK hay service provider nào nhận dữ liệu và được phép dùng cho mục đích riêng của họ không?
3. Có chuyển dữ liệu cho ứng dụng khác (ví dụ export/share), partner API hoặc server của bên thứ ba không?

**Ví dụ điều kiện:**

- Sổ Tay gửi nội dung note lên **server do nhà phát triển vận hành** để đồng bộ: rõ ràng là xử lý dữ liệu ra khỏi máy; có hay không “shared” phải đối chiếu chính định nghĩa/ngoại lệ Play, không mặc định YES/NO.
- Một SDK quảng cáo thu thập ID và gửi sang network để cá nhân hóa: thường cần đánh giá collection và sharing; không che giấu SDK vì “nó không thuộc code chúng tôi viết”.
- User chủ động nhấn “Share this note” sang email app: một số user-initiated transfers được xử lý theo ngoại lệ Play, nhưng chức năng và rủi ro phải minh bạch.

**Chỉ đánh dấu ngoại lệ sau khi xác minh điều kiện chính thức**, tài liệu nhà cung cấp SDK và hợp đồng xử lý dữ liệu, không suy từ tên dịch vụ.

## 10. Required/optional, purpose và encryption-in-transit

Data safety hỏi cách dữ liệu được xử lý; câu trả lời phải đúng theo từng loại:

| Câu hỏi | Cách suy luận |
|---|---|
| Dữ liệu **required** hay **optional**? | Chỉ gọi optional nếu **mọi người dùng** (kể cả vùng địa lý/thiết bị khác) thật sự có lựa chọn không cung cấp/thu thập loại đó theo quy định Play. |
| Dùng để làm gì? | App functionality, account management, analytics, fraud prevention, advertising hoặc mục đích phù hợp **thực tế**. |
| Có chia sẻ không? | Kiểm bên nhận và định nghĩa sharing/ngoại lệ. |
| Có mã hóa khi truyền không? | Kiểm **mọi** luồng dữ liệu ra khỏi máy của app/SDK trước khi khai encryption-in-transit; không chỉ API chính có TLS. |
| Có cơ chế xóa không? | Kiểm in-app/web deletion, backend deletion, thời hạn và ngoại lệ giữ lại theo chính sách/pháp luật. |

**Bẫy:** WorkManager chỉ chạy khi bật mạng không có nghĩa dữ liệu không được thu thập. “Tùy chọn đồng bộ” chỉ thực sự optional nếu đường sử dụng app **không sync** tồn tại đúng như mô tả ở mọi ngữ cảnh cần thiết.

## 11. Những khác biệt cần ghi giữa Privacy Policy và Data safety

Privacy Policy thường **rộng hơn** nhãn Data safety, vì policy cần giải thích hành vi truy cập, mục đích, cách bảo vệ và quyền của người dùng, cả khi dữ liệu chỉ nằm local.

Một quy tắc đối chiếu:

```text
Code + SDK + Backend actual behavior
               |
          Data inventory
            /       \
   Privacy Policy   Play Data safety
       (rộng)        (theo taxonomy Play)
            \       /
             Consistency
                  |
         Reviewer accessible flows
```

Nếu policy nói “Không gửi nội dung ghi chú khỏi thiết bị” nhưng WorkManager thực sự upload note lên server, **policy sai**, dù bạn chọn Data safety gì.

Nếu Play Data safety ghi “không thu thập dữ liệu” nhưng crash SDK đang gửi identifiers/diagnostics, phải **sửa form**, không chỉ sửa một câu trong policy.

## 12. Yêu cầu truy cập Privacy Policy theo Google Play

Theo chính sách User Data được Google Play công bố, cần:

- Có **privacy policy link trong Play Console** và **link hoặc text ở bên trong app**.
- URL **hoạt động và công khai**, không bị chặn bằng login, không geofence.
- **Không cung cấp PDF** làm URL Privacy Policy theo yêu cầu Play; dùng trang web có thể đọc.
- Trang phải **không phải tài liệu mở cho người ngoài tùy ý chỉnh sửa** (non-editable đối với người xem).
- Nội dung có tiêu đề rõ là **Privacy Policy / Chính sách quyền riêng tư**.
- Có nhận diện nhà phát triển hoặc ứng dụng đúng với store listing và kênh liên hệ về quyền riêng tư.
- Mô tả đầy đủ dữ liệu, bên được chia sẻ, cách xử lý an toàn, retention và deletion.

**Nên thực hiện thêm:** HTTPS, responsive mobile, ngôn ngữ phù hợp khách hàng, văn bản có thể chọn/copy, ngày cập nhật và URL ổn định. Một trang HTTPS tự nó **không chứng minh nội dung chính sách chính xác**.

## 13. Cấu trúc tối thiểu của một Privacy Policy có thể kiểm chứng

Một bố cục thực hành:

1. Tiêu đề, tên app, đơn vị phát hành và ngày hiệu lực/cập nhật.
2. Kênh liên hệ privacy.
3. Các loại thông tin app truy cập/lưu/thu thập (tách local và server).
4. Mục đích sử dụng dữ liệu.
5. Cơ sở pháp lý/consent nếu cần theo khu vực và luật áp dụng.
6. Bên xử lý/được chia sẻ, SDK và categories rõ ràng.
7. Cách bảo vệ dữ liệu trong quá trình truyền/lưu, quản lý session.
8. Thời gian lưu, tiêu chí xác định retention, ngoại lệ theo pháp luật.
9. Quyền người dùng: xem/xuất/sửa/xóa dữ liệu, rút consent nếu áp dụng.
10. **Xóa tài khoản và dữ liệu liên quan**: đường trong app, website request, xử lý pending outbox/backup theo quy trình thật.
11. Quy định về trẻ em nếu app phục vụ nhóm tuổi đó, không tự nói app dành cho trẻ khi không được cấu hình.
12. Cập nhật chính sách và cách thông báo thay đổi đáng kể.

**Không hứa** “chúng tôi xóa toàn bộ dữ liệu ngay lập tức trên mọi hệ thống” khi backup retention/ledger pháp lý còn tồn tại. Phải nêu đúng chính sách và ngoại lệ hợp pháp được phép.

## 14. Khung viết Privacy Policy để điền theo bằng chứng

> **Chỉ là khung học tập chưa có giá trị thay chính sách sản phẩm.** Các đoạn trong ngoặc vuông là phần phải được developer/pháp chế xác minh từ hệ thống thực và thay bằng thông tin chính xác; không đăng nguyên mẫu với placeholder lên Play.

```text
Chính sách quyền riêng tư — [Tên ứng dụng]

Đơn vị vận hành: [Tên pháp nhân/chủ ứng dụng như Play listing]
Liên hệ: [Kênh tiếp nhận yêu cầu quyền riêng tư được quản lý]
Ngày hiệu lực: [Ngày được duyệt và công bố]

1. Dữ liệu chúng tôi xử lý
  - Thông tin tài khoản: [loại và lý do sử dụng].
  - Nội dung ghi chú: [chỉ local hay đồng bộ server; điều kiện].
  - Chẩn đoán/SDK: [chỉ các loại thực sự thu thập].

2. Mục đích
  - [Đăng nhập/đồng bộ/khôi phục/hỗ trợ/chẩn đoán có chứng cứ].

3. Chia sẻ và bên xử lý
  - [Bên nhận, mục đích, loại dữ liệu, ngoại lệ theo quy định].

4. Bảo mật
  - [Cách truyền an toàn, bảo vệ session và phạm vi truy cập].

5. Lưu giữ và xóa
  - [Thời hạn/tiêu chí, đường xóa trong app, web request,
     backup/giữ lại theo quy định nếu thực sự áp dụng].

6. Quyền của người dùng
  - [Cách gửi yêu cầu/xác thực chủ tài khoản/phản hồi].

7. Thay đổi và liên hệ
  - [Cách công bố cập nhật, kênh liên hệ].
```

Một template được viết tốt nhưng **không khớp code/SDK/backend** vẫn không đạt yêu cầu minh bạch. Mỗi câu khẳng định cần có owner và bằng chứng.

## 15. Không sử dụng tuyên bố “chúng tôi không thu thập dữ liệu” thiếu chứng cứ

Những khẳng định dễ sai:

- “Mọi ghi chú luôn nằm trên máy” trong khi sync đã bật.
- “App không chứa dịch vụ bên thứ ba” trong khi dùng crash/analytics SDK.
- “Không lưu thông tin thiết bị” trong khi backend access logs ghi IP và user agent.
- “Không có dữ liệu cá nhân” vì email được thay bằng account UUID.
- “Dữ liệu mã hóa đầu cuối” trong khi server có thể giải mã note.
- “Xóa ngay mọi dữ liệu” trong khi còn bản sao backup/queue.
- “Không liên quan trẻ em” trong khi store listing target audience lại khai có trẻ em.
- “Không có ads” khi app SDK thực tế hiển thị quảng cáo.

Đối chiếu **thực tế** mới sửa policy hoặc kiến trúc. Nếu thu thập không cần thiết, lựa chọn tốt có thể là **loại bỏ luồng thu thập** thay vì viết policy dài hơn để hợp thức hóa mọi hành vi.

## 16. Link Privacy Policy trong Compose — dễ tìm và mở được

Đặt link ở màn **Settings → Quyền riêng tư** và những nơi phù hợp như onboarding/login, theo thiết kế app. Ví dụ:

```kotlin
@Composable
fun PrivacyPolicyEntry(
    privacyUrl: String,
    onOpenPolicy: (String) -> Unit
) {
    TextButton(onClick = { onOpenPolicy(privacyUrl) }) {
        Text("Chính sách quyền riêng tư")
    }
}
```

Ở tầng Activity/controller, chỉ mở URL **do app cấu hình đã kiểm**:

```kotlin
fun Context.openPrivacyPolicy(
    configuredUrl: String
): Boolean {
    val uri = Uri.parse(configuredUrl)
    if (uri.scheme != "https" || uri.host.isNullOrBlank()) {
        return false
    }

    val intent = Intent(Intent.ACTION_VIEW, uri)
    return try {
        startActivity(intent)
        true
    } catch (_: ActivityNotFoundException) {
        false // UI nên thông báo và cung cấp tùy chọn sao chép link.
    }
}
```

Imports Android/Compose được lược bớt; đây là snippet học tập. Production nên dùng **allowlist host/domain cố định, chống URL được cung cấp từ untrusted intent**, và cân nhắc browser/Custom Tabs. Không tự mở liên kết theo text do user ghi vào note.

**Test:** URL mở được cả khi chưa login, trên máy không có mặc định browser hoạt động thì app không crash, có accessibility label, không cần quyền storage/sensitive permissions để xem privacy policy.

## 17. Privacy Policy phải hoạt động với người chưa đăng nhập

Tester thực hiện:

```text
Cold install
→ App login screen
→ Chọn "Chính sách quyền riêng tư"
→ Trang web mở qua HTTPS, không login
→ Nội dung đọc được trên màn hình nhỏ
→ Trở lại app không bị mất trạng thái login
```

Nếu phải đăng nhập mới tìm được policy, người dùng chưa chấp nhận đăng ký sẽ không biết dữ liệu được xử lý ra sao. Google Play yêu cầu link/text **trong app**, nên đặt dễ tiếp cận (không chỉ trong màn Settings sau login) là thực hành tốt.

**Không đặt policy sau một link Google Drive có quyền riêng tư, yêu cầu request access, hoặc URL PDF** rồi kỳ vọng reviewer tự xin quyền truy cập.

## 18. Khi chính sách thay đổi, mã nguồn và Play Console phải nhất quán

Ví dụ phiên bản mới bổ sung SDK đo crash mà trước đó không có:

```mermaid
flowchart TD
    CHANGE["PR: add crash SDK"] --> INVENTORY["Review actual SDK data flows"]
    INVENTORY --> POLICY["Update privacy policy if needed"]
    INVENTORY --> DATA["Update Play Data safety declaration if needed"]
    POLICY --> INAPP["Verify in-app link points to current policy"]
    DATA --> REVIEW["Review App content / release changes"]
    INAPP --> TEST["Test real AAB + network behavior"]
    REVIEW --> GATE{"Descriptions match actual app?"}
    TEST --> GATE
    GATE -->|No| BLOCK["NO-GO until corrected"]
    GATE -->|Yes| READY["Review package can be submitted"]
```

**Không coi privacy form là thao tác điền một lần rồi quên.** Khi app thêm third-party SDK, đổi auth, đồng bộ thêm trường dữ liệu, bật Ads hoặc dùng quyền nhạy cảm, nhóm phải cập nhật inventory và kiểm lại từng khai báo.

## 19. Xóa tài khoản không chỉ là nút “Đăng xuất”

**Sign out** chỉ kết thúc phiên truy cập; **deactivate** chỉ tạm khóa tài khoản; **delete account** là yêu cầu xóa tài khoản và dữ liệu liên quan theo policy/pháp luật áp dụng.

Với app cho phép người dùng tạo tài khoản từ bên trong app, chính sách Google Play về account deletion yêu cầu, trong phạm vi áp dụng:

1. **Đường thao tác trong app** để yêu cầu xóa tài khoản và dữ liệu liên quan.
2. **Web link resource** cho phép người dùng yêu cầu xóa tài khoản và dữ liệu liên quan **không cần phải cài app**.
3. Khai báo thông tin deletion phù hợp tại **Data safety** trong Play Console.
4. Thực sự triển khai hệ thống xóa liên quan phía backend; không thay bằng việc disable tài khoản hoặc xóa giao diện.

Nếu app không có chức năng tạo tài khoản, cần đọc đúng định nghĩa/nhánh form theo sản phẩm; **đừng tự áp điều kiện một cách máy móc**. Nếu app vẫn giữ dữ liệu phục vụ pháp luật, fraud/security hoặc nghĩa vụ khác, policy cần giải thích giới hạn và thời hạn có căn cứ, không dùng ngoại lệ để giữ mọi dữ liệu vô thời hạn.

## 20. Đường xóa tài khoản ở ứng dụng Compose

Gợi ý UX:

```text
Settings
  ├─ Tài khoản
  │    ├─ Xuất dữ liệu (nếu hỗ trợ)
  │    ├─ Quyền riêng tư
  │    └─ Xóa tài khoản
  │         ├─ Giải thích dữ liệu bị xóa và thời gian xử lý
  │         ├─ Nhập xác nhận / xác thực lại nếu phù hợp
  │         ├─ Gửi yêu cầu qua backend đã xác thực
  │         ├─ Nhận trạng thái/biên nhận không chứa secret
  │         └─ Kết thúc phiên và dọn dữ liệu local theo policy
  └─ Đăng xuất (khác Xóa tài khoản)
```

Một nút Compose minh họa **chỉ mở luồng xác nhận**, không xóa ngay khi người dùng vô tình bấm:

```kotlin
@Composable
fun AccountDeletionRow(
    onRequestDeletion: () -> Unit
) {
    ListItem(
        headlineContent = { Text("Xóa tài khoản") },
        supportingContent = {
            Text("Yêu cầu xóa tài khoản và dữ liệu liên quan")
        },
        modifier = Modifier.clickable(
            onClick = onRequestDeletion
        )
    )
}
```

**Không để UI xóa dữ liệu server bằng một lệnh fire-and-forget rồi tự hiện “Đã xóa”** nếu chưa có xác nhận thực từ backend. Trạng thái `REQUESTED`, `PROCESSING`, `COMPLETED` và `FAILED` có ý nghĩa khác nhau.

## 21. Web resource cho yêu cầu xóa phải thực sự sử dụng được

Một trang web ví dụ về mục đích:

```text
https://privacy.example.invalid/delete-account
```

Đây là **địa chỉ không có thật** để minh họa, **không phải URL dùng gửi Play Console**.

Trang thật nên:

- Công khai và truy cập được trên trình duyệt điện thoại/desktop.
- Nhận diện rõ tên app và developer.
- Cho người dùng gửi yêu cầu xóa với cách xác minh chủ tài khoản hợp lý.
- Có kênh xử lý khi người dùng không đăng nhập/cài app nữa.
- Giải thích điều sẽ xóa, thời hạn và các ngoại lệ có căn cứ.
- Không bắt buộc người dùng phải tải lại app để bắt đầu yêu cầu.
- Không yêu cầu chia sẻ mật khẩu qua email hoặc form.
- Tránh thu thập nhiều thông tin hơn mức cần để xác minh yêu cầu.
- Có chống spam/abuse nhưng không làm quá trình xóa bất khả thi.

Theo hướng dẫn Google Play, đây là **web link resource nơi có thể yêu cầu xóa**, không phải link đến một chính sách nói “hãy liên hệ chúng tôi” nhưng thực tế không có đường tiếp nhận rõ ràng.

## 22. Xóa dữ liệu ở backend và offline outbox cần được thiết kế đồng bộ

Sổ Tay dùng Room + WorkManager. Một lỗi nghiêm trọng:

```text
T0: User A tạo ghi chú N01 → local Room và outbox R1.
T1: User A yêu cầu xóa tài khoản.
T2: Server đã xử lý xóa A.
T3: Thiết bị offline lưu R1 cũ.
T4: Thiết bị online; WorkManager gửi R1.
T5: Backend do bug vô tình tạo lại account/note A.
```

Để không “hồi sinh” dữ liệu đã xóa:

1. Backend xử lý deletion qua authenticated request (hoặc quy trình xác minh tương đương).
2. Chặn write cho account đã đóng/tombstone theo **policy và thời gian phù hợp**.
3. Invalidate/revoke tokens/sessions để không còn authenticated sync.
4. Dừng/hủy pending jobs của account trên client **như một phần cleanup**, nhưng không tin chỉ cleanup client là đủ.
5. Room/DataStore/files/cache trên thiết bị được dọn theo scope/UX policy.
6. Server xử lý dữ liệu liên quan, processors và backups theo retention/deletion policy đã công bố.
7. Dùng command ID/idempotency và owner gate để ngăn retry lệnh cũ thành tài khoản mới.
8. Có audit/status tối thiểu phù hợp pháp luật, không lưu private note body trong log xóa.

**Không phát triển “Delete account” bằng cách gọi `notesDao.clearAllTables()` rồi coi hoàn thành**: server và bên nhận dữ liệu vẫn có thể giữ thông tin.

## 23. Mô hình trạng thái xóa có thể kiểm thử

```kotlin
sealed interface AccountDeletionState {
    data object Idle : AccountDeletionState
    data object Confirming : AccountDeletionState
    data object Requesting : AccountDeletionState
    data class Pending(val requestId: String) : AccountDeletionState
    data object Completed : AccountDeletionState
    data class Failed(val reason: DeletionError) : AccountDeletionState
}

enum class DeletionError {
    NETWORK,
    UNAUTHORIZED,
    SERVER_UNAVAILABLE,
    UNKNOWN
}
```

Logic production cần giữ request state bền/đủ idempotent, xử lý app kill, retries và thông báo trung thực:

- Khi user bấm xác nhận, không tự hiện `Completed` nếu API chỉ nhận request.
- Nếu server trả `202 Accepted`, có thể biểu thị `Pending` và cung cấp status/biên nhận.
- Nếu server thực sự xác nhận hoàn thành, cập nhật UI đúng.
- Nếu app offline, nêu rõ **yêu cầu chưa được gửi thành công**, không nói “đã xóa server”.
- Nếu có time-limited legal retention, giải thích trong policy; không hiển thị misleading “xóa tất cả ngay lập tức”.

Mục tiêu học tập là **khả năng công bố và xét duyệt**, không triển khai toàn bộ account deletion backend trong snippet này.

## 24. Khả năng xóa phải có bằng chứng kỹ thuật và bằng chứng UX

Một đường test:

```text
GIVEN:
  Demo account A có A/N01 và pending outbox R1.
  Demo account B có B/N01 để kiểm isolation.

WHEN:
  User A chọn Settings → Xóa tài khoản.
  Xác nhận.
  Backend nhận request xóa hợp lệ.

THEN:
  UI phản ánh requested/pending/completed theo status thật.
  Credential A bị thu hồi theo policy.
  Data A xử lý theo deletion process.
  WorkManager không gửi thêm R1 như lệnh hợp lệ của A.
  Data B/N01 vẫn giữ nguyên.
  Web deletion request cũng dùng được ngoài app.
```

**Không đưa note title/email/tokens thật vào screenshots dùng cho Play reviewers hoặc artifact CI**. Demo accounts phải dùng dữ liệu tổng hợp và có cơ chế reset an toàn.

## 25. Data safety và Privacy Policy phải nói cùng một sự thật về deletion

Một bảng kiểm:

| Câu trả lời | Cần chứng minh bằng gì? |
|---|---|
| “Có thể yêu cầu xóa tài khoản” | Nút/flow trong app, web resource, backend tiếp nhận và xử lý. |
| “Dữ liệu người dùng có thể được xóa” | Chính sách retention/deletion, DB/processor/backup behavior thực. |
| “Không giữ dữ liệu sau khi xóa” | Bằng chứng xóa toàn bộ nơi nhận liên quan; nếu có ngoại lệ thì không được khai tuyệt đối. |
| “Chỉ xóa một số loại dữ liệu” | Các loại dữ liệu, lý do, thời hạn được nêu rõ và phù hợp form. |
| “Không có tài khoản” | App thực sự không cho tạo account theo định nghĩa chính sách; không chỉ UI ẩn một nút register. |

Review flow phải đi vào **màn xóa thật**, không chỉ nhìn thấy nút. Nếu backend xóa test account sau một lần review, cần cách **tạo lại demo reviewer accounts** trước mỗi lượt gửi Play, tránh credential chết.

## 26. App access: tại sao reviewer cần thông tin truy cập?

Google Play có thể cần truy cập các phần bị hạn chế do:

- Đăng nhập email/password, PIN, OTP hoặc SSO.
- Membership/chỉ người được mời.
- Subscription/paywall.
- Vùng địa lý, network/IP allowlist hoặc nội dung chỉ cho nhóm riêng.
- QR/barcode, 2FA, thiết bị/định danh tổ chức.
- Luồng onboarding bắt buộc, role/permission khác nhau.
- Dữ liệu demo cần để đi qua tính năng cốt lõi.

Nếu reviewer không truy cập được khu vực chính, họ không thể xác minh hành vi dữ liệu và nội dung ứng dụng. Play yêu cầu developer cung cấp **đầy đủ thông tin để reviewer đăng nhập và xem chức năng**, bằng form trong Play Console.

**Không coi app dành cho khách hàng doanh nghiệp là được miễn:** dù không có public signup, reviewer có thể vẫn cần user thử hoặc đường truy cập demo được duyệt.

## 27. Sign-in details theo hướng dẫn Google Play

Theo hướng dẫn chính thức về thông tin đăng nhập cho review:

1. Credentials phải **hoạt động và tái sử dụng được bất cứ lúc nào**, không hết hạn giữa các đợt xét duyệt.
2. Hoạt động **bất kể vị trí địa lý** của người xét duyệt.
3. Cung cấp **bằng tiếng Anh** trong Play Console.
4. OTP/2-step verification/MFA phải có **reviewer-compatible access** không phụ thuộc mã một lần hết hạn; tuyệt đối không yêu cầu reviewer gọi số cá nhân của developer.
5. QR/barcode không ở dạng alphanumeric cần có resource/link tĩnh phù hợp cách Play Console tiếp nhận.
6. Với SSO/Google/Facebook sign-in cần chỉ dẫn và tài khoản dùng được.
7. Nội dung sau paywall phải có cách cho reviewer **truy cập miễn phí, đầy đủ**, không yêu cầu reviewer tự trả tiền.
8. Với geofence/location-dependent access, cấp cách truy cập dùng được bất kể vị trí.
9. Hướng dẫn đủ rõ để reviewer đi qua những màn hình cần kiểm tra, không giả định họ đã biết app.

**An ninh:** tạo account thử ít quyền, dữ liệu giả và backend phù hợp; reviewer access ngoại lệ không được biến thành backdoor/mật khẩu chung trong production. “Không phụ thuộc OTP” có thể triển khai qua reviewer-only demo tenant/auth flow được chủ động thiết kế và giới hạn, không tắt xác thực cho user thật.

## 28. Nơi điền App access / sign-in details trong Play Console

Quy trình logic:

```text
Play Console
  → Chọn ứng dụng
  → Policy and programs / App content
  → App access hoặc Sign-in details (nhãn theo UI hiện hành)
  → Start / Manage
  → Add new instructions
  → Nhập reviewer credentials và từng bước đăng nhập
  → Save
  → Xác nhận thay đổi đã được đưa vào luồng review
```

Tên menu/nút có thể thay đổi theo Play Console và ngôn ngữ giao diện. Tài liệu “Prepare your app for review” hiện mô tả khai báo trên **App content**, có khả năng thêm **nhiều** bộ hướng dẫn khi có các vai trò/đường truy cập khác nhau.

Nếu sửa sign-in details sau lần bị từ chối, cần kiểm **Publishing overview** và gửi thay đổi để review theo workflow hiện hành; **chỉ Save không nhất thiết có nghĩa một lượt xét duyệt mới đã được gửi**.

## 29. Tạo hai demo accounts riêng cho reviewer

Giả định Sổ Tay có hai vai trò cần test isolation:

| Tài khoản | Mục đích | Dữ liệu mẫu | Quyền |
|---|---|---|---|
| **Reviewer A** | Tạo/sửa/đồng bộ ghi chú | A/N01 và A/N02, nội dung giả. | User thường, chỉ owner=A. |
| **Reviewer B** | Kiểm session switch / không rò A | B/N01 có cùng noteId nhưng nội dung khác. | User thường, chỉ owner=B. |

**Không dùng email người thật, tài khoản QA cá nhân hoặc tài khoản admin production.** Demo account nên:

- Không dùng dữ liệu cá nhân hay ghi chú thật.
- Có giới hạn quyền, tốc độ thao tác và hành động nguy hiểm.
- Có trạng thái đã seed, reviewer chỉ cần vài bước để thấy core features.
- Có thể khôi phục/reset nếu reviewer xóa note hoặc xóa account.
- Không hết hạn vô cớ, không bắt đổi password lần đầu.
- Đăng nhập được bất kể địa điểm, không yêu cầu VPN nội bộ hoặc IP allowlist.
- Không cần một số điện thoại riêng nhận SMS OTP.
- Không cho truy cập dữ liệu tenant production của người khác.

**Trade-off:** Reviewer cần đủ khả năng thao tác như user thật, nhưng **không cần quyền quản trị sản phẩm hoặc truy cập dữ liệu thật**.

## 30. Mẫu hướng dẫn reviewer bằng tiếng Anh (cần điền thông tin thật)

Mặc dù bài học viết tiếng Việt, **hướng dẫn Play reviewer nên được cung cấp bằng tiếng Anh** theo yêu cầu công bố về sign-in details.

```text
App: [APP_NAME]
Review build: [VERSION_CODE / TRACK]

Sign-in method:
1. Launch the app.
2. Tap "Sign in with email".
3. Enter demo email: [REVIEWER_A_EMAIL]
4. Enter demo password: [REVIEWER_A_PASSWORD]
5. Tap "Sign in". No SMS or time-limited OTP is required
   for this dedicated, restricted review account.

Core functionality:
6. Open "Notes" to view preloaded synthetic notes.
7. Open note "N01" and edit its title; tap "Save".
8. Turn off network temporarily and create a note.
9. Restore network to test background synchronization.
10. Open "Settings" -> "Privacy Policy".
11. Open "Settings" -> "Delete account" to review deletion flow.
    Use the dedicated resettable demo account for destructive tests.

Additional role (if needed):
- Reviewer B credentials: [REVIEWER_B_EMAIL] / [REVIEWER_B_PASSWORD]
- Sign out from A before signing in as B.
- B sees a different note with the same demo note identifier N01.

Special access:
- No location/VPN restriction.
- No paid subscription is required for this review account.
- The demo environment is available continuously.
- If the review build has a specific launch route, describe it here.

Support:
[REVIEW_CONTACT_CHANNEL_MONITORED_BY_TEAM]
```

**Quan trọng:** các giá trị trong dấu ngoặc vuông **không phải credentials thật**. Đoạn mẫu chỉ có tác dụng khi đội phát hành đã cấp tài khoản thử, kiểm nghiệm từng bước trên **AAB đúng track** rồi điền dữ kiện thực qua Play Console.

Reviewer support không được là yêu cầu “liên hệ để xin OTP mỗi lần” thay thế một bộ credentials **tái sử dụng và luôn hoạt động**.

## 31. Nếu ứng dụng dùng OTP hoặc MFA, reviewer vào như thế nào?

Hai yêu cầu phải cùng đúng:

1. **Security của user thật** không bị vô hiệu hóa.
2. **Người xét duyệt** có access hợp lệ, liên tục, không phụ thuộc mã một lần.

Các giải pháp có thể triển khai **sau security review**, tùy hệ thống:

- Một **demo environment/tenant** với tài khoản reviewer được pre-authorized và không có dữ liệu thật; chỉ áp exception cần thiết cho user reviewer và kiểm soát phạm vi.
- Một luồng demo đã thiết kế riêng không yêu cầu time-limited OTP, nhưng vẫn chặn truy cập dữ liệu production và các API đặc quyền.
- SSO account demo do tổ chức kiểm soát, đã cấp quyền truy cập ổn định và hướng dẫn rõ từng bước.
- Một reusable test PIN trong demo **nếu** cơ chế hợp lệ và được thiết kế có giới hạn; không dùng universal bypass PIN cho toàn production.

**Không nên:** cấp mã TOTP seed của nhân viên, bypass auth bằng hardcoded secret trong APK, whitelist “mọi người đăng nhập không mật khẩu”, dùng email/phone của user thật, hoặc cung cấp token admin cho reviewer.

Nếu hệ thống có tính năng bị hạn chế vì pháp luật/khu vực, cần đánh giá phương án reviewer access với policy và pháp chế; không cấp quyền trái pháp luật chỉ để qua review.

## 32. Paywall và membership: reviewer không phải trả phí mới xem được tính năng

Ví dụ Sổ Tay có tính năng “Xuất PDF” dành cho người trả phí:

```text
User bình thường:
  Sign in → Membership check → Paywall → Export PDF

Reviewer:
  Sign in with test account → Pre-provisioned entitlement
  → Export PDF được phép dùng để review
```

Điều cần chuẩn bị:

- Demo account có sẵn entitlement hợp lệ ở backend/test track.
- Không yêu cầu reviewer nhập thẻ thanh toán hoặc đăng ký gói cá nhân.
- Không hardcode bỏ qua billing/security cho mọi user.
- Nếu app dùng Google Play Billing, test entitlement phải phản ánh code path review phù hợp, không gắn “premium=true” tùy tiện trong APK production.
- Hướng dẫn nơi nhấn để mở tính năng và kết quả mong đợi.

**Nếu phần bị hạn chế chỉ xuất hiện sau khi mua**, chỉ cung cấp login thường không đủ để reviewer xem tất cả chức năng.

## 33. Geofence, VPN, doanh nghiệp và vùng quốc gia

Nếu app chỉ hoạt động ở một số khu vực:

- Phân biệt **khu vực app phát hành hợp pháp** với backend tự chặn mọi request từ quốc gia khác.
- Reviewer có thể truy cập từ vị trí bất kỳ; sign-in details theo chính sách phải hợp lệ **không phụ thuộc vị trí**.
- Với app doanh nghiệp, cần demo tenant không đòi VPN công ty/SSO credential cá nhân của nhân viên.
- Không cho reviewer “tự đổi GPS và tắt bảo mật để vào app”; xây lộ trình test an toàn, hợp lệ.
- Nếu nội dung bị hạn chế theo luật/giấy phép, xác minh giải pháp với policy/legal thay vì mở ngầm toàn bộ.

Một lời hướng dẫn `“Only works on our office Wi-Fi”` là tín hiệu **khả năng review chưa được đáp ứng**, trừ khi có một cơ chế thay thế hợp lệ giúp reviewer vào các màn cần kiểm.

## 34. QR, barcode, PIN và các màn onboarding không chuẩn

Một ứng dụng có thể yêu cầu:

- Scan QR để đăng nhập.
- Nhập mã tổ chức hai trường trở lên.
- Thiết lập PIN lần đầu.
- Đồng ý lời mời thành viên hoặc kích hoạt account qua email.
- Kết nối thiết bị phụ kiện trước khi hiện nội dung.
- Đi qua tutorial nhiều trang, chọn role, quyền runtime.

Review instructions phải nói rõ **đúng trình tự**, kèm resource tĩnh/tái sử dụng và quyền truy cập phù hợp. Với QR/barcode, xem yêu cầu Play về việc cung cấp đường link tĩnh để reviewer lấy credential không phải số/chữ.

Ví dụ:

```text
1. On the welcome screen, tap "Use demo organization".
2. Enter organization code: [REUSABLE_DEMO_CODE].
3. Choose "Demo Reader" (not "Admin").
4. Skip optional notification permission if prompted.
5. Open Notes > N01.
```

Đừng để email activation link hết hạn sau vài phút rồi cố giải thích bằng screenshot. Mục tiêu là reviewer có thể **tự làm lại** trong một phiên khác.

## 35. Hướng dẫn phải đầy đủ mọi chức năng bị hạn chế

Không chỉ mở được màn Home:

| Vùng chức năng | Đường truy cập reviewer | Cần kiểm |
|---|---|---|
| Notes list | Login A → Notes | Có dữ liệu demo, scroll/Compose hoạt động. |
| Edit/save | A → N01 → Edit → Save | Room local state đúng. |
| Offline notes | A → Airplane mode → Create/Edit | Không bắt buộc online để xem local notes, nếu app quảng cáo offline. |
| Sync | Bật mạng → chờ scheduler phù hợp | Không yêu cầu server staging chỉ truy từ VPN. |
| Switch account | Logout A → Login B | Không rò A sang B, reviewer có B credentials. |
| Privacy Policy | Login/Settings hoặc link trước login | Trang public đọc được. |
| Delete account | Settings → Account → Delete | Luồng request thật, demo reset được sau test. |
| Paywall premium | Login entitlement demo | Reviewer xem được tính năng phải xét. |
| Permissions | Màn sử dụng camera/notifications nếu có | Có rationale/fallback, không bật permission vô cớ. |

Nếu một feature chỉ tồn tại ở account tổ chức admin, cần demo role riêng **đúng phần quyền** nhưng không cấp quyền tới backend/live data ngoài phạm vi review.

## 36. Review account phải sống đủ lâu và có chủ sở hữu vận hành

Một lỗi thực tế: trước lần review đầu tài khoản demo hoạt động, nhưng một tháng sau:

- Mật khẩu tự hết hạn.
- QA xóa mất account.
- Backend test bị dừng ban đêm.
- Dữ liệu seed bị xóa theo cron.
- Tính năng bắt nhập OTP từ một số điện thoại của nhân viên đã nghỉ.
- Region allowlist thay đổi.
- Upgrade app làm schema entitlement demo sai.
- Account bị lock vì nhiều lần login từ thiết bị lạ.

Cần một **owner** chịu trách nhiệm:

1. Kiểm login reviewer định kỳ, nhất là **trước mỗi lần gửi review**.
2. Duy trì thông tin credentials và entitlement hợp lệ.
3. Reset dữ liệu giả/tài khoản sau test phá hủy mà không làm gián đoạn review đang diễn ra.
4. Theo dõi backend health; môi trường demo không lệ thuộc máy cá nhân.
5. Duy trì kênh support và quy trình xử lý lỗi xác thực.
6. Khi đổi auth provider/màn login, cập nhật hướng dẫn Play Console **cùng bản build**.

Không lấy hình thức “team có biết password” thay việc kiểm được **lộ trình reviewer thực tế từ Play install**.

## 37. Tách reviewer access khỏi production secrets

Một mẫu phân quyền:

```text
Public Privacy Policy webpage
  - Everyone can read.
  - No private keys or review credentials.

Play Console App access / Sign-in details
  - Dedicated demo credentials for reviewer.
  - Minimal permission; restricted synthetic data.

Backend/demo tenant
  - No access to production users' notes.
  - Controlled test records, resettable.
  - No blanket auth bypass.

Release CI
  - Upload signing key & Play API credentials only in protected jobs.
  - Never passed to reviewer or embedded in APK.

Regular user
  - Normal auth/MFA/payment/permissions stay enforced.
```

Play reviewers cần **trải nghiệm tính năng**, không cần password của developer account Play Console, service-account key, private keystore hay API secret.

**Nếu công khai reviewer credentials nhầm trên store listing/README public**, hãy coi đó là sự cố truy cập demo, xoay credentials và kiểm quyền hạn trước khi tiếp tục.

## 38. Các tình huống làm app bị chặn dù Privacy Policy đã đầy đủ

| Tình huống | Dấu hiệu | Cách khắc phục |
|---|---|---|
| Login không có demo account | Reviewer gặp màn đăng nhập trống. | Cung cấp sign-in details sống, có dữ liệu seed. |
| OTP gửi số người thật | Reviewer không thể xác thực. | Reviewer-compatible flow theo yêu cầu Play, không chia OTP cá nhân. |
| Geo/IP block | Reviewer bị 403 ở quốc gia khác. | Demo access hợp lệ mọi vị trí. |
| Paywall chắn core features | Reviewer chỉ thấy checkout. | Test entitlement/account miễn phí để xem tính năng. |
| Demo password hết hạn | Login fail sau vài tuần. | Lifecycle/monitor credential, update Play Console. |
| Hướng dẫn bằng tiếng Việt | Reviewer không hiểu/không đáp yêu cầu English. | Viết sign-in details bằng tiếng Anh. |
| Account trống không có N01 | Reviewer không thấy tính năng data-dependent. | Seed synthetic test data. |
| In-app policy chỉ ở Settings sau login | User chưa đăng nhập khó tiếp cận. | Cung cấp link dễ thấy trước login và Settings. |
| Privacy URL yêu cầu đăng nhập | Reviewer không thể đọc policy. | Public HTML page, không geofence/PDF. |
| Data safety không khai SDK diagnostics | Network thu dữ liệu nhưng form nói “no collection”. | Audit SDK và sửa form/policy. |
| Nút Delete account chỉ logout | Không thực thi data deletion. | Backend deletion + web link + test. |
| Review build trỏ staging không online | Backend 502 ngoài giờ hành chính. | Dùng môi trường demo/review có uptime phù hợp. |

**Không cần thay toàn bộ app khi gặp review blocker**: phân loại lỗi giữa nội dung khai báo, credentials, backend và app behavior rồi sửa tại đúng chỗ, nhưng phải kiểm lại **cùng artifact hoặc bản phát hành mới tương ứng**.

## 39. Khai báo App content không chỉ có Privacy Policy

Trên Play Console, **App content** có thể chứa nhiều nhóm khai báo tùy chức năng và chính sách hiện hành:

- Privacy Policy URL và Data safety.
- Sign-in details / App access cho reviewer.
- Ads declaration (có quảng cáo hay không).
- Target audience/children và thông tin Families nếu liên quan.
- Content rating và ứng dụng hướng đến đối tượng nào.
- App permissions/high-risk API declarations nếu manifest hoặc hành vi ứng dụng yêu cầu.
- Financial/health/government/AI-generated content hoặc các danh mục đặc biệt **chỉ khi áp dụng**.
- Account deletion data practices.
- Những thông tin khác Play Console yêu cầu ở thời điểm gửi.

**Không tự điền “Không áp dụng” cho mọi thứ** chỉ vì đây là ứng dụng ghi chú. Ví dụ một ứng dụng ghi chú có voice recording sẽ có privacy/permission implications khác với ứng dụng chỉ nhập text.

**Phạm vi bài:** tập trung vào **Privacy Policy + Data safety + sign-in details**. Những declaration khác cần chủ sở hữu riêng và kiểm theo policy cụ thể, không thể suy từ mẫu.

## 40. Khi cần prominent disclosure và consent trong app

Một link privacy policy không tự thay thế **prominent disclosure/consent** trong các tình huống Play yêu cầu thông báo/đồng ý rõ cho việc truy cập hoặc sử dụng dữ liệu cá nhân nhạy cảm không nằm trong kỳ vọng hợp lý của người dùng.

Ví dụ **giả định** Sổ Tay có tính năng ghi âm:

```text
User mở màn ghi âm.
→ App giải thích rõ vì sao cần microphone,
  dữ liệu đi đâu, phục vụ mục đích gì.
→ Người dùng chủ động đồng ý nếu trường hợp yêu cầu.
→ Sau đó mới yêu cầu runtime microphone permission.
→ App xử lý nhánh từ chối/thu hồi quyền.
```

Một dialog hợp lệ phải bám policy cụ thể về vị trí, nội dung và cách xin đồng ý. Android runtime permission không phải là giấy phép tự do gửi dữ liệu tới bất kỳ bên nào; privacy policy cũng không thay runtime permission.

Nếu app **không có microphone/camera/contacts/location**, đừng thêm permission và dialog chỉ vì một mẫu trên mạng. Mọi quyền không cần thiết làm tăng rủi ro privacy và có thể tạo review issues.

## 41. Audit SDK bên thứ ba trước khi khai Data safety

Một checklist inventory:

```text
Tên thư viện / SDK:
Phiên bản:
Vì sao được tích hợp:
Tự khởi tạo lúc app start?:
Loại dữ liệu được truy cập:
Dữ liệu có được truyền ra thiết bị?:
Endpoint / bên nhận:
Có SDK khác được nó kéo theo không?:
Mục đích gửi (analytics, crash, ads, auth...):
Bản build nào bật?:
Người dùng có thể opt out?:
Retention / processor / deletion docs:
Bằng chứng từ source/network test:
Owner chịu trách nhiệm:
```

**Không chỉ kiểm Gradle dependencies theo tên.** Một SDK có thể gửi network request khi startup hoặc có behavior khác theo build flag, consent state, vùng địa lý. Kiểm code config, tài liệu SDK, network traffic được phép và dashboard bên nhận.

**Không log body note hoặc token vào capture dùng làm evidence.** Network capture có thể chứa private data; dùng tài khoản tổng hợp, redact và lưu trong quyền truy cập hạn chế.

## 42. So sánh hai biến thể để tránh Data safety bị thiếu

Giả định:

```text
debug:
  crash SDK disabled
  analytics SDK disabled
  staging sync backend
  account A synthetic data

release:
  crash SDK enabled
  analytics SDK enabled by consent policy
  production sync backend
  real users
```

Khi Data safety được điền dựa trên debug build, form có nguy cơ **thiếu dữ liệu của release**. Mỗi lần kiểm:

1. Dùng đúng AAB/variant được đưa lên Play.
2. Kiểm flag/build config, SDK initialization và remote configuration.
3. Đọc đường network trên các luồng chính, trước/sau consent.
4. Kiểm features chỉ xuất hiện ở một số vùng/người dùng/thiết bị.
5. Kiểm SDK update đã thay collection behavior chưa.
6. Tổng hợp theo **phạm vi phiên bản app trên Play** theo hướng dẫn Data safety, không chỉ một máy demo.

**Đừng khai “optional” nếu ở một region không có cách từ chối** nhưng region khác có.

## 43. Kiểm kỹ policy URL và đường web deletion trong môi trường thật

Một test trên điện thoại, chưa login:

```text
T1: Mở policy URL ở trình duyệt ẩn danh.
T2: Mở trên thiết bị khác, khác mạng (không VPN nội bộ).
T3: Không bị redirect về login, PDF hay trang yêu cầu truy cập.
T4: Trang có tiêu đề/chủ sở hữu/contact.
T5: Nội dung tải đủ trên mobile, có thể scroll/zoom.
T6: Dữ liệu và nội dung đối chiếu Data safety.
T7: Từ app Compose chọn Privacy Policy → URL chính xác.
T8: Với app có account creation, web deletion link cũng dùng được.
```

Nếu trang privacy do static site/hosting phát, kiểm:

- HTTPS certificate/DNS/redirect hoạt động.
- Không geo-block người xét duyệt.
- Trang URL ổn định, không dùng link chỉ sống vài ngày.
- Không bị web app đòi cookie/login quá mức mới hiển thị.
- Không bị người ngoài chỉnh nội dung.
- Sẵn sàng khi Play review diễn ra ngoài giờ làm việc.

Không dùng test trên một trình duyệt đã đăng nhập Admin làm bằng chứng URL public.

## 44. Test đăng nhập reviewer trên đúng bản AAB phát hành thử

**Đừng test account reviewer chỉ bằng debug APK local.** Khác biệt có thể gồm:

- Play app signing certificate vs debug/upload certificate, ảnh hưởng SDK auth/OAuth.
- Release backend endpoint/feature flag khác debug.
- R8/obfuscation có thể tác động serializer hoặc auth SDK.
- Play-distributed split APK, dynamic feature, locale resources.
- App ID khác nếu debug có `applicationIdSuffix`.
- Billing/paywall entitlement hoặc app links chỉ có trên bản ký thật.

**Quy trình đáng tin:**

1. Build signed AAB từ commit đã qua CI Kotlin/Lint/tests.
2. Upload internal/closed test track theo quy trình được duyệt.
3. Cài từ Play bằng tester account thử.
4. Xóa cache hoặc dùng cài mới **theo mục tiêu** (không uninstall nếu đang test migration).
5. Đăng nhập bằng reviewer credentials được điền trong Play Console.
6. Tập làm theo **từng dòng của hướng dẫn tiếng Anh**, không dùng shortcut của developer.
7. Xem Notes, edit, offline/online sync, Settings/Privacy Policy, deletion, paywall nếu có.
8. Đăng xuất và đăng nhập lại; reviewer account phải tái sử dụng được.
9. Kiểm lỗi 401/403, geofence, OTP, account-lock, backend uptime và UI crash.
10. Chụp evidence **đã redact**, ghi build/version/app ID/test track và kết luận.

**Không upload secrets vào screenshots/video**. Credentials chỉ được nhập ở nơi Play Console hỗ trợ theo policy truy cập, không đưa vào public Store Listing.

## 45. Hai loại test: review access và bảo vệ người dùng thật

Đừng chỉ kiểm “reviewer vào được” mà bỏ qua data isolation.

```text
TEST A — Access:
  Reviewer A login → thấy A/N01.
  Reviewer B login → thấy B/N01.
  Cả hai mở được Privacy Policy và các tính năng demo.

TEST B — Isolation:
  Khi B active, callback sync A đến muộn.
  UI B không hiện title/body A.
  Room không ghi A vào B.
  WorkManager không gửi R1/A bằng token B.
  Backend authorization không tin accountId do client tự chọn.
```

Nếu reviewer access bị thiết kế thành backdoor chung trong production, app có thể “dễ duyệt” nhưng **mất an toàn**. Phải tách đường demo/account scope và bảo vệ backend tương đương yêu cầu dữ liệu thật.

Một policy minh bạch không hợp thức hóa hành vi rò tài khoản. **Privacy policy phản ánh hành vi đúng; code phải đúng với điều đã công bố.**

## 46. Cấu trúc gói bằng chứng review (không tạo file riêng trong bước này)

Bảng kiểm evidence nội bộ:

| Evidence ID | Nội dung | Nguồn/chủ sở hữu |
|---|---|---|
| `E01` | App name, applicationId, versionCode, AAB hash/commit. | Release manager. |
| `E02` | Privacy Policy public URL và ngày cập nhật. | Product/privacy owner. |
| `E03` | Data inventory theo app/backend/SDK. | Android + backend + privacy. |
| `E04` | Data safety form responses đã review. | Play Console owner. |
| `E05` | In-app policy link trên Play-installed build. | QA/video/screenshot đã redact. |
| `E06` | In-app account deletion flow + web resource. | Backend + UX QA. |
| `E07` | Demo account A/B active, role/entitlement mapping (credentials giữ trong Play Console). | QA/auth owner. |
| `E08` | English sign-in steps đã đi qua từ fresh install. | QA/release owner. |
| `E09` | SDK/permissions behavior trong release variant. | Android/security owner. |
| `E10` | Lint, unit/device tests, crash/ANR status. | CI/QA. |
| `E11` | Review blockers và quyết định khắc phục. | Release manager. |
| `E12` | Chính sách retention/deletion đã phê duyệt. | Privacy/legal/backend owner. |

**Không tập hợp password/token trong một file evidence public** chỉ để thuận tiện. Điều quan trọng là người có quyền nhìn thấy bằng chứng phù hợp, còn secrets ở luồng Play Console/vault được bảo vệ.

## 47. Quy trình chuẩn bị và gửi thông tin cho Play review

Một flow thực hành:

```mermaid
flowchart TD
    A["Reviewed release commit + signed AAB"] --> B["Inventory app, SDK, backend data flows"]
    B --> C["Publish accessible Privacy Policy"]
    B --> D["Fill/review Data safety + deletion"]
    C --> E["Verify in-app link in Play build"]
    D --> E
    E --> F["Provision reviewer accounts and entitlements"]
    F --> G["Write English sign-in/access instructions"]
    G --> H["Walk through all flows from Play installation"]
    H --> I{"Privacy/access/functional gates pass?"}
    I -->|No| J["Fix app/policy/form/account then retest"]
    J --> B
    I -->|Yes| K["Save App content and submit changes for review"]
    K --> L["Monitor Play Console review status"]
    L --> M{"Approved?"}
    M -->|No| N["Read policy issue and remediate, resubmit"]
    M -->|Yes| O["Proceed per rollout approvals"]
```

**Các nút/đường menu Play Console thay đổi theo thời gian**. Sau khi Save phải xác minh **Publishing overview/review submission** theo màn đang hiện. Không giả định “Upload AAB thành công” nghĩa privacy declarations đã được gửi và duyệt.

## 48. Khi bị từ chối: sửa đúng nguyên nhân và gửi lại

Nếu reviewer báo “Cannot access app”:

1. Đọc thông báo trong Play Console, ghi issue ID/phạm vi và build bị ảnh hưởng.
2. Kiểm credential thực trên bản Play-installed: expired, locked, location, OTP, paywall, backend availability.
3. Sửa auth/demo tenant hoặc nội dung tiếng Anh trong App access cho đúng chức năng.
4. Kiểm lại tài khoản ở một môi trường tương tự reviewer, bằng đường cài Play.
5. Cập nhật Sign-in details ở App content và **gửi lại review** qua Publishing overview theo giao diện hiện hành.
6. Lưu evidence rằng vấn đề đã khắc phục; không dùng tài khoản production admin để “chữa gấp”.

Nếu bị từ chối về Privacy Policy/Data safety:

1. So nội dung policy, form, app code, SDK và backend.
2. Sửa **nguồn thực** nếu app đang thu dữ liệu trái khai báo; hoặc sửa khai báo khi thiếu.
3. Kiểm link policy public và trong app.
4. Nếu phần bị nêu là deletion, kiểm in-app path/web request/actual deletion.
5. Gửi lại bản app/form theo yêu cầu; không giả định chỉ đổi website là tự kích hoạt xét duyệt.
6. Nếu chưa rõ, dùng kênh hỗ trợ/kháng nghị chính thức thay vì đoán theo lời đồn.

**Không cam kết thời gian Google Play sẽ xét duyệt xong.** Thời gian có thể phụ thuộc tài khoản, loại thay đổi, policy, khối lượng review; quy trình chỉ kiểm soát mức độ sẵn sàng và evidence.

## 49. Những lời khai mâu thuẫn thường dẫn đến review issues

| Privacy Policy | Data safety / App thực | Vì sao không khớp |
|---|---|---|
| “Chỉ lưu local.” | WorkManager sync body lên server. | Thực sự có truyền dữ liệu ra khỏi máy. |
| “Không có bên thứ ba.” | Crash SDK gửi diagnostics. | Chưa kiểm kê SDK/processor. |
| “Không ghi device information.” | Telemetry gửi device identifiers. | Chưa kiểm SDK field. |
| “Xóa dữ liệu ngay.” | Backend giữ note indefinitely. | Retention/deletion policy không đúng. |
| “Không có tài khoản.” | App register/login có user profile. | Khai sai account creation. |
| “Chỉ dữ liệu tùy chọn.” | Login buộc nhập email với mọi user. | Optional vs required chưa đúng. |
| “Dữ liệu chỉ dùng sync.” | Server analytics dùng thêm cho ad targeting. | Mục đích chưa được khai. |
| “Encrypted in transit.” | Một SDK gửi dữ liệu qua luồng không đáp tiêu chuẩn. | Phải kiểm mọi luồng, không chỉ API chính. |
| “Không yêu cầu login.” | Reviewer bị chặn ở login screen. | App access declaration không khớp. |
| “Reviewer có full features.” | Export PDF yêu cầu thanh toán. | Chưa cấp entitlement/review path. |
| “Có xóa tài khoản.” | Nút chỉ sign out hoặc disable. | Không thực thi deletion. |
| “Policy URL công khai.” | Link cần đăng nhập hoặc là PDF. | Vi phạm yêu cầu truy cập. |

**Cách khắc phục không phải “tối ưu câu chữ để qua review”** mà là đưa hành vi thật, khai báo và evidence về cùng một sự thật.

## 50. Ma trận 36 tình huống kiểm thử privacy và reviewer access

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **R01** | Privacy Policy URL mở ẩn danh. | Trang public readable, không login/PDF/geofence. |
| **R02** | Privacy Policy trong app trước login. | Có thể mở, app không crash. |
| **R03** | Policy có app/developer identification. | Khớp Play listing. |
| **R04** | Policy có privacy contact. | Kênh tiếp nhận hoạt động. |
| **R05** | Policy nói về local Room. | Phân biệt lưu local và thu thập ra thiết bị. |
| **R06** | WorkManager sync note lên backend. | Data inventory/Data safety được đánh giá đúng. |
| **R07** | Crash SDK bật ở release. | Khai diagnostics/identifiers theo hoạt động thật. |
| **R08** | SDK mới được thêm trong PR. | Review lại form/policy trước gửi. |
| **R09** | App không có Ads. | Ads declaration đúng; SDK thực được kiểm. |
| **R10** | Collect optional nhưng một region không opt-out. | Không khai optional sai. |
| **R11** | Data transfer dùng TLS. | Kiểm tất cả luồng trước khi khai encryption. |
| **R12** | Backend còn bản backup. | Retention/deletion mô tả trung thực. |
| **R13** | App cho user đăng ký. | Có in-app account deletion path. |
| **R14** | User đã uninstall app. | Web deletion resource vẫn dùng được. |
| **R15** | Account deletion request offline. | Không giả báo server deletion completed. |
| **R16** | Delete A khi outbox R1 còn pending. | Không hồi sinh A khi Worker retry. |
| **R17** | Hai owner A/B đều có N01. | Xóa A không xóa B. |
| **R18** | Reviewer A đăng nhập. | Credential sống, đúng tenant/permission. |
| **R19** | Reviewer B đăng nhập. | Khác owner; không thấy note A. |
| **R20** | Reviewer login từ địa điểm khác. | Không bị geo/IP blocker. |
| **R21** | Reviewer chỉ có OTP hết hạn. | FAIL; cung cấp reusable review flow. |
| **R22** | Reviewer tài khoản SSO. | Có đủ tài khoản/chỉ dẫn tiếng Anh. |
| **R23** | Reviewer cần QR. | QR/resource hợp lệ và tái sử dụng. |
| **R24** | Reviewer phải đổi mật khẩu lần đầu. | Có đường hướng dẫn hợp lệ, không bị khóa/hết hạn. |
| **R25** | Premium/paywall. | Reviewer có entitlement truy cập đầy đủ miễn phí. |
| **R26** | Tính năng admin. | Demo role đủ xem mà không chạm dữ liệu thật. |
| **R27** | Backend demo chỉ chạy giờ làm việc. | FAIL; cần uptime phục vụ review liên tục. |
| **R28** | Reviewer account bị xóa sau QA. | Reset/provision lại trước gửi review. |
| **R29** | Review guide viết tiếng Việt. | FAIL; viết English sign-in details. |
| **R30** | Guide nói vào Home nhưng core ở Notes. | Bổ sung steps từng tính năng. |
| **R31** | Cài debug APK login PASS nhưng Play AAB login FAIL. | Kiểm app signing fingerprint/R8/endpoint. |
| **R32** | Privacy link hoạt động trong debug nhưng release thiếu. | FAIL release validation, sửa đúng artifact. |
| **R33** | PR from fork muốn truy Play secrets. | Không cấp credentials signing/admin. |
| **R34** | App content Save nhưng chưa send review. | Kiểm Publishing overview/submission. |
| **R35** | Reviewer phản hồi cannot access. | Update account/English instructions, retest và resubmit. |
| **R36** | Policy/Data safety đã chuẩn nhưng app rò note A→B. | NO-GO; sửa lỗi dữ liệu trước phát hành. |

**36 ca này là ma trận thực hành**, không phải toàn bộ luật và không phải tất cả đều cần thiết cho mọi sản phẩm. Chọn theo tính năng thật, nhưng các bất biến privacy, reviewer access và không rò dữ liệu phải được chứng minh khi có.

## 51. Bài tập thực hành

### Bài 1 — Room có nghĩa là không thu thập dữ liệu?

Sổ Tay lưu note local bằng Room rồi WorkManager sync note lên backend. Một developer khai “No data collected”. Hãy chỉ ra lỗi suy luận và dữ liệu/nguồn nào cần inventory.

### Bài 2 — Data safety và Privacy Policy

Một policy nói “mọi dữ liệu chỉ ở thiết bị”, nhưng form khai gửi email/notes ra server. Cần sửa ở đâu và chứng minh bằng gì?

### Bài 3 — SDK crash reporting

Release build bật crash SDK, debug build tắt. QA chỉ kiểm debug rồi điền Data safety. Nêu rủi ro và quy trình kiểm đúng.

### Bài 4 — Local-only và E2EE

User A lưu note local và không bật đồng bộ. Dữ liệu này có bắt buộc là “collected” theo form chỉ vì nằm trong Room? Nếu bật sync qua HTTPS, liệu HTTPS tự biến thành end-to-end encryption không?

### Bài 5 — Optional collection

Chỉ user ở một số vùng có toggle tắt analytics, vùng khác analytics bắt buộc. Có thể khai optional toàn app không?

### Bài 6 — Privacy URL

Trang policy là một PDF nằm sau Google Drive access request. Có đạt yêu cầu Play không? Nêu phương án sửa.

### Bài 7 — In-app privacy link

Policy URL công khai nhưng chỉ có link trong Play listing, app không có link/text. Bản phát hành đã đủ chưa?

### Bài 8 — Policy template

Hãy nêu tối thiểu bảy mục cần có trong một Privacy Policy cho app đồng bộ ghi chú.

### Bài 9 — Xóa tài khoản hay sign out?

Nút “Delete account” chỉ logout và xóa Room local, backend vẫn giữ tất cả note. Có đủ không?

### Bài 10 — Offline deletion

Người dùng offline gửi yêu cầu xóa, app hiển thị “Đã xóa khỏi server” ngay. Sai ở đâu? Đề xuất state UI trung thực.

### Bài 11 — Xóa tài khoản và pending WorkManager

A có outbox R1 pending. Server xóa account A, sau đó Worker retry R1. Cần bảo vệ tại client và backend như thế nào?

### Bài 12 — Web deletion resource

User đã uninstall app và không còn session, muốn yêu cầu xóa tài khoản. Web resource nên có đặc tính gì để tiếp nhận yêu cầu hợp lệ?

### Bài 13 — Review account hết hạn

QA đã cung cấp email/password reviewer, nhưng password hết hạn sau 24 giờ. Vì sao không đáp điều kiện review? Cần cải thiện gì?

### Bài 14 — Reviewer và OTP

App login OTP qua điện thoại QA cá nhân. Người xét duyệt ở nơi khác không nhận được OTP. Hãy đề xuất phương án không hạ bảo mật cho user thật.

### Bài 15 — Sign-in guide bằng tiếng Anh

Hãy viết ít nhất sáu bước tiếng Anh để reviewer từ màn login tới xem/sửa note N01 và mở Privacy Policy.

### Bài 16 — Reviewer A và B có cùng N01

Account A/N01 và B/N01 trùng ID nhưng khác owner. Kiểm thử gì để chứng minh reviewer demo không có quyền truy cập dữ liệu chéo?

### Bài 17 — Paywall

Reviewer đăng nhập được nhưng tính năng Export PDF bị paywall. Chỉ dẫn login đã đủ chưa? Cách cung cấp review access hợp lệ là gì?

### Bài 18 — Geofence

App chỉ cho login trong một vùng; reviewer ở quốc gia khác bị chặn. Yêu cầu Play về sign-in details tác động như thế nào?

### Bài 19 — QR và SSO

App yêu cầu QR code tạo một lần hoặc login với SSO doanh nghiệp. Cần cung cấp gì trong Play Console?

### Bài 20 — Review submission

Team sửa App access instructions và bấm Save nhưng không thấy lượt review mới. Họ nên kiểm gì tiếp?

### Bài 21 — Ads/privacy

Một SDK quảng cáo bị bật theo remote config ở production nhưng không có trong môi trường beta. Điền “không có Ads”/“không sharing” dựa trên beta có đủ tin cậy không?

### Bài 22 — Prominent disclosure

App thêm vị trí chính xác cho một chức năng không hiển nhiên, chỉ đổi Privacy Policy rồi gọi Android permission. Có cần đánh giá thêm điều gì?

### Bài 23 — Báo cáo bị từ chối

Play gửi thông báo không truy cập được màn Notes sau login. Hãy nêu quy trình điều tra/sửa/gửi lại có bằng chứng.

### Bài 24 — GO/NO-GO

Privacy Policy chuẩn, Data safety đúng, reviewer login được, nhưng callback A bị render trên màn B khi đổi tài khoản. Có được phát hành không? Vì sao?

## 52. Lời giải gợi ý

**Bài 1.** Không. Room local-only không tự là collection, nhưng WorkManager upload email/notes/metadata ra khỏi thiết bị. Inventory mọi endpoint/SDK/network behavior, mục đích, bên nhận và retention trước khi điền form.

**Bài 2.** Phải so code/backend thực. Nếu app upload, policy “chỉ local” sai và cần sửa; Data safety phải theo taxonomy Play tương ứng. Evidence: code path, network test, SDK inventory, backend logs được redact.

**Bài 3.** Debug không đại diện release, có thể bỏ sót crash logs/identifiers. Kiểm **bản AAB/variant đưa lên Play**, SDK config/remote flags, vendor docs và network behavior; cập nhật Data safety/policy đúng.

**Bài 4.** Room local không tự là collected nếu dữ liệu không rời thiết bị. HTTPS/TLS chỉ mã hóa khi truyền, **không tự là end-to-end encryption**; server có thể đọc dữ liệu.

**Bài 5.** Không nên khai optional khi không phải mọi người dùng đều có lựa chọn phù hợp định nghĩa Play; kiểm từng region/variant và sửa thiết kế hoặc khai trung thực.

**Bài 6.** Không. Play yêu cầu URL policy công khai, hoạt động, không geofence, **không PDF**, non-editable. Host một trang HTML đọc được ẩn danh, có app/developer/contact.

**Bài 7.** Chưa đủ. Chính sách yêu cầu link hoặc text **trong app** và link ở Play Console. Đặt đường dễ tìm, tốt nhất dùng được trước login.

**Bài 8.** Ví dụ: app/developer identity, contact, loại dữ liệu, mục đích, bên nhận/SDK, bảo mật, retention, deletion/account deletion, quyền user, ngày thay đổi/hiệu lực.

**Bài 9.** Không. Đăng xuất/xóa Room không xử lý dữ liệu server/processor. Cần in-app deletion path, web resource nếu áp dụng, backend deletion thật và policy retention.

**Bài 10.** Offline chưa có xác nhận server nên không được báo hoàn thành. UI nên phân biệt `REQUESTING/PENDING/COMPLETED/FAILED`, retry/status có kiểm soát.

**Bài 11.** Client dừng/cleanup pending jobs và scoped local state, backend chặn post-deletion writes/tokens cũ, không tái tạo account; retention/backups xử lý theo policy có chứng cứ.

**Bài 12.** Trang public, không cần cài app, có phương thức gửi và xác minh request, không đòi password email, đúng app identity, giải thích scope/timeframe; hoạt động khi người dùng không còn thiết bị cũ.

**Bài 13.** Credentials theo yêu cầu phải reusable và luôn hợp lệ; password hết hạn khiến review bị chặn. Cấp demo account ổn định, owner giám sát và thử trước gửi.

**Bài 14.** Không dùng OTP cá nhân; thiết kế demo tenant/reviewer-specific auth hợp lệ có giới hạn, không time-limited OTP và không làm backdoor cho user production.

**Bài 15.** Ví dụ: “Open app → Tap Sign in → Enter reviewer email → Enter password → Open Notes → Select N01 → Edit and Save → Open Settings → Privacy Policy”. Điền thông tin tài khoản thật **chỉ trong Play Console**, không trong store listing public.

**Bài 16.** Login A/B, assert UI/Room/API owner scope; switch A→B→A, callback A/gen cũ không publish B; token B không được dùng cho R1 của A; backend không trả note của account khác.

**Bài 17.** Chưa. Cấp demo entitlement/đường miễn phí để reviewer truy cập đầy đủ tính năng sau paywall, không yêu cầu thanh toán cá nhân.

**Bài 18.** Review sign-in details phải dùng được bất kể vị trí. Chuẩn bị demo access hợp pháp không cần VPN/geo hack; kiểm các ràng buộc quốc gia/giấy phép.

**Bài 19.** Resource QR static/reusable theo hướng dẫn Play hoặc demo SSO account/step-by-step, không phụ thuộc link dùng một lần hoặc tài khoản nhân viên.

**Bài 20.** Kiểm Publishing overview, mục thay đổi sẵn sàng gửi và nút gửi xét duyệt theo UI hiện hành; Save không luôn là submit.

**Bài 21.** Không. Phải kiểm remote config/production behavior, SDK, ads và sharing theo bản phát hành/phạm vi app; không lấy beta tắt SDK làm evidence không thu thập.

**Bài 22.** Cần đánh giá **prominent disclosure/affirmative consent** theo policy dành cho sensitive/unexpected collection cùng runtime permission, purpose minimization và điều kiện người dùng từ chối.

**Bài 23.** Xác nhận đúng build/track, replay guide từ login, kiểm backend/OTP/geo/paywall/demo data, sửa account/instructions, Save và submit lại review; lưu screenshot/log đã redact.

**Bài 24.** **NO-GO.** Privacy disclosure và reviewer access không thay bảo vệ dữ liệu. Render private note A trong session B là lỗi privacy/security nghiêm trọng; phải sửa ownership/session gate, test hồi quy rồi mới phát hành.

## 53. Checklist quyết định trước khi gửi xét duyệt

- [ ] Privacy Policy có URL HTTPS công khai, không login, không PDF, không geofence.
- [ ] URL có thể mở trong trình duyệt ẩn danh trên nhiều thiết bị/mạng.
- [ ] Có link hoặc text Privacy Policy trong app, dễ truy cập trước login nếu có thể.
- [ ] Tên app/developer trùng thông tin trên Play listing; có privacy contact thật.
- [ ] Policy có loại dữ liệu, mục đích, bên nhận, bảo mật, retention và deletion.
- [ ] Không có placeholder, lời hứa sai về “không thu thập” hoặc “xóa tức thì”.
- [ ] Data inventory bao gồm Compose/ViewModel/Room/outbox/WorkManager/backend và SDK.
- [ ] Đã phân biệt local-only với transmitted-off-device theo định nghĩa Play.
- [ ] Đã kiểm collection/sharing/required/optional/SDK exceptions theo policy hiện hành.
- [ ] Encryption-in-transit và mục đích thu thập được xác minh cho mọi luồng liên quan.
- [ ] Data safety khớp nội dung Privacy Policy và hành vi release build.
- [ ] Các khai báo khác (ads, target audience, sensitive permissions) được đánh giá khi áp dụng.
- [ ] Nếu app cho tạo account, có in-app deletion request flow và web deletion resource hợp lệ.
- [ ] Backend deletion xử lý tài khoản, note, processors, tokens và retention đúng policy.
- [ ] Xóa account không để WorkManager/outbox tái tạo dữ liệu đã xóa.
- [ ] Hướng dẫn reviewer viết **bằng tiếng Anh**, rõ từng màn/tính năng.
- [ ] Reviewer account sống liên tục, không time-limited OTP, không hết hạn bất ngờ.
- [ ] Reviewer login không phụ thuộc địa lý, VPN cá nhân hoặc giờ làm việc.
- [ ] Demo accounts có dữ liệu giả, không là user thật hoặc admin production.
- [ ] Nếu có MFA/SSO/QR/PIN, đã có reviewer-compatible flow hợp lệ.
- [ ] Nếu có paywall/membership, reviewer có quyền xem đủ nội dung miễn phí.
- [ ] Cung cấp đủ accounts/roles để kiểm các tính năng bị giới hạn.
- [ ] Đã thử hướng dẫn reviewer từ **bản AAB cài qua Play test track**, không chỉ debug APK.
- [ ] Login, Notes, offline sync, privacy link và deletion đều được kiểm trên build đó.
- [ ] A/N01 và B/N01 cùng ID vẫn biệt lập; callback cũ không rò giữa session.
- [ ] Không lộ reviewer credentials trong public store listing/artifacts.
- [ ] Không cấp Play signing/admin/service-account keys cho reviewer hoặc PR không tin cậy.
- [ ] App content/Privacy Policy/Data safety/Sign-in details đã lưu và gửi review đúng workflow.
- [ ] Evidence có commit/app ID/version/track, QA result và các nguồn được redact.
- [ ] Có owner theo dõi demo account/backend availability trong suốt giai đoạn review.
- [ ] Có quy trình xử lý policy rejection, update thông tin và resubmit.
- [ ] Không khẳng định “đã Play approved” chỉ vì hồ sơ được điền hoặc AAB upload xong.

## 54. Nguồn chính thức và tài liệu bổ trợ

1. [Google Play Developer Program Policies — User Data](https://support.google.com/googleplay/android-developer/answer/10144311) — privacy policy, personal/sensitive data, Data safety.
2. [Provide information for Google's Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469) — collected/shared, SDKs, required/optional, exemptions.
3. [Prepare your app for review](https://support.google.com/googleplay/android-developer/answer/9859455) — App content, sign-in details, hướng dẫn reviewer.
4. [Requirements for providing sign in details for review](https://support.google.com/googleplay/android-developer/answer/15748846) — access stable/reusable, English, OTP/MFA, SSO, QR, paywalls, geofence.
5. [Understanding account deletion requirements](https://support.google.com/googleplay/android-developer/answer/13327111) — xóa account và dữ liệu, in-app/web paths.
6. [Play Console Requirements](https://support.google.com/googleplay/android-developer/answer/10788890) — cung cấp thông tin chính xác và resources cho review.
7. [Developer Program Policy overview](https://support.google.com/googleplay/android-developer/answer/18977446) — kiểm tra chính sách nền tảng, thay đổi hiện hành.
8. [Android Developers — Data and file storage overview](https://developer.android.com/training/data-storage) — dữ liệu lưu trên thiết bị.
9. [Android Developers — Room](https://developer.android.com/training/data-storage/room) — ghi chú local/offline data.
10. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — đồng bộ tác vụ nền.
11. [Android Developers — App architecture](https://developer.android.com/topic/architecture) — ViewModel, repository và UI data flow.
12. [Android Developers — Runtime permissions](https://developer.android.com/training/permissions/requesting) — yêu cầu và xử lý quyền Android.
13. [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle) — artifact phát hành để kiểm review build thực.
14. [Google Play — Set up open, closed or internal testing](https://support.google.com/googleplay/android-developer/answer/9845334) — đường tester cài từ Play.
15. [Google Play — Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348) — submission/review/release.

**Khi dùng trong dự án thật:** giao diện Play Console, policy, trường khai báo và thời gian xét duyệt có thể thay đổi; phải rà nguồn chính thức và dữ liệu thực tế **ngay trước khi gửi bản phát hành**. Các mẫu trong bài không tạo credentials, không publish policy URL và không gửi Play Console; nhiệm vụ của Worker chỉ là viết Markdown và cập nhật trạng thái kỹ thuật.

## 55. Tổng kết

Để **chuẩn bị chính sách riêng tư cùng hướng dẫn truy cập cho Google Play xét duyệt**, nhóm Android không thể chỉ dán một Privacy Policy mẫu hoặc điền tài khoản login bất kỳ. Cần bắt đầu từ **luồng dữ liệu thực** của ứng dụng: Compose nhận thao tác, ViewModel xử lý, Room lưu local, WorkManager đồng bộ, backend/SDK nhận dữ liệu; từ đó viết Privacy Policy minh bạch và trả lời Data safety theo định nghĩa Play. Các đường xóa tài khoản và dữ liệu phải thật sự hoạt động trong app và trên web khi chính sách áp dụng.

Với reviewer, phải tạo **tài khoản demo riêng có dữ liệu tổng hợp**, dùng được lâu dài, không phụ thuộc OTP cá nhân, địa lý, paywall hoặc admin secrets. Hướng dẫn **bằng tiếng Anh**, ghi từng bước vào các tính năng sau login, rồi kiểm trên **bản AAB cài qua Play testing track**, không chỉ debug APK. Khi bị từ chối, đọc đúng issue, sửa app/credentials/declarations và gửi lại qua luồng review.

**Nguyên tắc quan trọng nhất:** **Privacy Policy, Data safety, App access và hành vi ứng dụng phải thống nhất và có thể kiểm chứng.** Một hồ sơ có câu chữ đẹp nhưng sai về dữ liệu, hoặc account reviewer đăng nhập được nhưng gây rò note A→B, không phải điều kiện đủ để phát hành có trách nhiệm.



