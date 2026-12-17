# Đối chiếu yêu cầu kiểm thử và target API hiện hành

> **Chương:** Phát hành Google Play  
> **Phạm vi:** Ứng dụng Android bằng **Kotlin và Jetpack Compose**, dùng **ViewModel/StateFlow**, **Room** cho dữ liệu ngoại tuyến, **WorkManager** cho đồng bộ nền, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Bài hướng dẫn **đối chiếu điều kiện kiểm thử của tài khoản Play Console với yêu cầu target API tại thời điểm phát hành**, sau đó xây dựng bằng chứng tương thích và một quyết định go/no-go có thể kiểm chứng.

> **Mốc chính sách của bài: 15/12/2026.** Chính sách Google Play có thể đổi theo thời điểm, loại thiết bị, account và ứng dụng. Các mốc dưới đây được đối chiếu từ tài liệu chính thức của Google Play/Android Developers tại thời điểm soạn. **Khi chuẩn bị một bản phát hành thực tế, phải đọc lại Policy status và yêu cầu đang hiển thị trong chính Play Console của ứng dụng**, không coi nội dung bài là giấy phép phát hành vĩnh viễn.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **targetSdk**, **compileSdk**, **minSdk**, **API level của thiết bị**, **versionCode** và **điều kiện Google Play**.
2. Đối chiếu yêu cầu target API cho **app Android điện thoại/máy tính bảng** và các ngoại lệ **Wear OS, Android TV, Android Automotive OS, Android XR** đúng thời điểm.
3. Phân biệt quy định **nộp ứng dụng/bản cập nhật** với điều kiện **ứng dụng cũ còn được tìm thấy bởi người dùng mới**.
4. Xác định khi nào tài khoản **cá nhân tạo sau 13/11/2023** cần **closed test với ít nhất 12 người đã opt-in liên tục 14 ngày**, và hiểu việc đó **không tự động mở production**.
5. Lựa chọn **Internal, Closed, Open Testing và Production** theo mục đích và điều kiện thực tế của từng account.
6. Tạo bản Android App Bundle **AAB release** với target API đúng, xác minh artifact và **merged manifest**, không chỉ nhìn một dòng Gradle.
7. Xây dựng ma trận tương thích khi target Android 16/API 36: **edge-to-edge, predictive back, large-screen, permissions, lifecycle, Room/WorkManager** và các thay đổi OS tác động lên mọi app.
8. Đọc **Pre-launch report** của Play, phân biệt lỗi mà crawler tìm được với những hành trình phải kiểm thử thủ công hoặc automation riêng.
9. Viết **release gate** gồm kiểm thử tự động, kiểm thử trên thiết bị, quyền truy cập cho reviewer, khai báo chính sách, dữ liệu thử nghiệm và phương án theo dõi sau rollout.
10. Quyết định **GO / BLOCKED / NEEDS-RETEST** dựa trên bằng chứng cùng **versionCode, targetSdk, track, tester eligibility và test results**, không dựa vào cảm tính.

**Kết quả thực hành:** Người học lập được một **bảng đối chiếu tại ngày phát hành**, một **ma trận test có coverage cho API 36**, và một **biên bản sẵn sàng phát hành** được review trước khi đẩy app lên Production.

## 2. Vì sao phải đối chiếu hai nhóm điều kiện khác nhau?

Một ứng dụng có thể **chạy tốt trên điện thoại** nhưng không được nộp Play vì target API thấp. Ngược lại, một AAB có target API đúng có thể **crash khi xoay máy, vỡ edge-to-edge hoặc mất dữ liệu offline**, và việc vượt qua kiểm tra upload **không chứng minh chất lượng**.

### 2.1. Hai cổng kiểm tra

~~~text
Code Kotlin / Compose / Room / WorkManager
                  │
                  ▼
       Build AAB release + version
                  │
          ┌───────┴────────┐
          │                │
          ▼                ▼
    CỔNG CHÍNH SÁCH    CỔNG CHẤT LƯỢNG
    - target API       - test tự động
    - track/account    - test API/device
    - closed testing   - offline/sync
    - declarations     - performance/a11y
    - signing/AAB      - pre-launch report
          │                │
          └───────┬────────┘
                  ▼
       Play review / rollout
                  │
                  ▼
       Theo dõi sau phát hành
~~~

**Cổng chính sách** trả lời: “App này, account này, loại thiết bị này và thời điểm này có đủ điều kiện nộp/hiển thị không?”  
**Cổng chất lượng** trả lời: “Build chính xác định phát hành có hoạt động đúng và an toàn trên các thiết bị cần hỗ trợ không?”

**Không thay một cổng bằng cổng kia.** Closed test đủ ngày không miễn target API. AAB API 36 không miễn điều kiện closed testing áp dụng cho tài khoản. Pre-launch report ít cảnh báo không có nghĩa các ca nghiệp vụ đã được test hết.

### 2.2. Những thông tin phải có trước khi kết luận

| Thông tin | Ví dụ của bài | Vì sao cần |
| --- | --- | --- |
| Ngày dự kiến nộp | **15/12/2026** | Chính sách thay đổi theo deadline. |
| Loại ứng dụng | Android mobile thông thường | Không áp ngoại lệ Wear/TV/XR nhầm vào app điện thoại. |
| Loại tài khoản Play | Cá nhân hoặc tổ chức | Điều kiện closed test có phạm vi riêng. |
| Ngày tạo tài khoản cá nhân | Trước/sau **13/11/2023** | Xác định điều kiện closed testing đặc thù. |
| Trạng thái ứng dụng | New app / update / existing not updated | Target API cho submission khác discoverability. |
| Play Console cảnh báo | Policy status / Dashboard | Quyết định thực tế theo app/account. |
| Module/bản build | release AAB và applicationId | Debug APK không đại diện artifact phát hành. |
| targetSdk trong artifact | Ví dụ API **36** | Đây là thứ Google Play đánh giá. |
| versionCode, signing | Ví dụ versionCode **108** | Xác định bản có thể cập nhật và không nhầm giữa các track. |
| Test evidence | Unit, Room, device, closed test | Chứng minh chất lượng và quyền truy cập. |

**Dữ liệu ví dụ là giả định**, không phải metadata của một ứng dụng thật đang nằm trong workspace. Không tự suy ứng dụng nào đã có 12 người thử hoặc tài khoản nào được Google phê duyệt.

## 3. Chính sách target API hiện hành tại 15/12/2026

Theo hướng dẫn **Target API level requirements for Google Play apps** và **Meet Google Play's target API level requirement** của Google, các mốc có hiệu lực **từ 31/08/2026** như sau:

| Loại ứng dụng | **Nộp app mới / cập nhật** từ 31/08/2026 | **App đã phát hành, không cập nhật:** mục tiêu tối thiểu để duy trì discoverability cho người dùng mới trên OS mới |
| --- | --- | --- |
| **Android mobile thông thường** | **Android 16, API 36+** | **Android 15, API 35+** |
| **Wear OS** | **Android 15, API 35+** | **Android 14, API 34+** |
| **Android TV** | **Android 14, API 34+** | **Android 13, API 33+** |
| **Android Automotive OS** | **Android 15, API 35+** | **Android 12L, API 32+** |
| **Android XR** | **Android 14, API 34+** | **Android 14, API 34+** |

**Điểm phải nhớ:** Với **bản Android mobile mới hoặc bản update nộp ngày 15/12/2026**, **targetSdk 35 không đủ**, mặc dù 35 là ngưỡng discoverability cho **app đang phát hành và chưa cập nhật**. Hai nhóm có điều kiện khác nhau.

**Ngoại lệ:** Chính sách có ngoại lệ cho một số **permanently private apps** bị hạn chế chỉ cho người dùng trong tổ chức và phân phối nội bộ; phải đối chiếu điều kiện cụ thể của Google, không tự gắn nhãn “private” cho bất kỳ app chưa công khai nào để được miễn.

**Gia hạn:** Tài liệu chính thức năm 2026 có đề cập lựa chọn xin gia hạn đến **01/11/2026** cho app bị ảnh hưởng. **Ngày đó đã qua tại mốc 15/12/2026**, nên không dạy người học dựa vào một gia hạn chưa được xác nhận để nộp vào thời điểm này. Với app cụ thể, chỉ tin trạng thái cảnh báo/quyết định gia hạn thực tế trong Play Console và quy định đang có hiệu lực.

**Nguồn kiểm chứng:**

- Google Play Console Help — Target API requirements: https://support.google.com/googleplay/android-developer/answer/11926878
- Android Developers — Meet Google Play's target API requirement: https://developer.android.com/google/play/requirements/target-sdk
- Google Play — Policy summary: https://support.google.com/googleplay/android-developer/answer/16561298

### 3.1. Không đánh đồng app bị hạn chế discoverability với app bị xóa

**Ví dụ giả định:** Một app mobile đã phát hành target API 34 nhưng không phát hành update mới. Sau mốc chính sách 2026, app có thể **không còn xuất hiện/không được cài cho người dùng mới chạy Android OS cao hơn target của app** theo quy tắc availability. Người dùng trước đó đã cài vẫn có thể tìm lại/cài lại và sử dụng trên hệ điều hành mà app hỗ trợ. Điều này **không có nghĩa mọi phiên bản đã bị Google tự động xóa khỏi máy**.

Nếu nhóm phát hành update, bản mới **phải tuân yêu cầu submission API 36+**, không được dùng ngưỡng 35 dành cho app cũ chưa update.

### 3.2. Tại sao không ghi cứng một con số vào checklist vĩnh viễn?

Google thường cập nhật chính sách target sau các bản Android major mới. Checklist release nên có:

~~~text
Policy checked at: 2026-12-15
Official link: https://support.google.com/googleplay/android-developer/answer/11926878
Device category: Android mobile
Submission type: new app / update
Required target at check time: API 36+
Actual artifact target: (đọc từ AAB/merged manifest)
Play Console policy warning: (kiểm tra trạng thái thật)
Reviewer / evidence / checked again on release day: (...)
~~~

**Không đánh dấu PASSED trước khi đọc target thật của artifact**. Sau khi tăng targetSdk trong Gradle, một flavor hoặc merged manifest có thể khác; dùng công cụ phân tích build artifact và màn Play Console để xác minh.

## 4. Hiểu targetSdk, compileSdk, minSdk và API máy test

### 4.1. Định nghĩa ngắn

| Khái niệm | Vai trò | Không có nghĩa |
| --- | --- | --- |
| **compileSdk** | Bộ Android API mà code được biên dịch dựa vào. | Không phải mức target Google Play chấp nhận. |
| **targetSdk** | Khai báo ứng dụng hướng đến hành vi/giới hạn của API nào; nhiều behavior changes phụ thuộc nó. | Không phải phiên bản Android duy nhất có thể cài. |
| **minSdk** | API tối thiểu mà app chủ đích hỗ trợ. | Không phải ngưỡng Play submission. |
| **Thiết bị/emulator API** | Hệ điều hành chạy test thực tế. | Không tự động thay targetSdk của AAB. |
| **versionCode** | Số bản dùng để quản lý cập nhật/phát hành trong Google Play. | Không phải số API và không thể dùng thay targetSdk. |
| **versionName** | Nhãn phiên bản cho người dùng. | Không thay thế versionCode và policy. |

**Ví dụ:** App có **minSdk=26**, **compileSdk=36**, **targetSdk=36** có thể hỗ trợ các thiết bị từ Android 8.0/API 26 trở lên theo thiết kế và API checks. Điều đó không có nghĩa mọi hành vi API 36 chạy được trên API 26: API mới phải được kiểm tra runtime và có fallback khi cần.

### 4.2. Ví dụ Gradle Kotlin DSL

~~~kotlin
// app/build.gradle.kts — đoạn minh họa, không phải toàn bộ file.
android {
    namespace = "com.example.offlinenotebook"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.example.offlinenotebook"
        minSdk = 26
        targetSdk = 36

        versionCode = 108
        versionName = "1.8.0"
    }
}
~~~

**Giả định:** Module là app Android hỗ trợ Android mobile thông thường. Giá trị **minSdk=26, versionCode=108, package name** chỉ dành cho ví dụ; không phải cấu hình có thật của dự án hay quy tắc bắt buộc của Google. Cần dùng phiên bản Android Gradle Plugin/Compose/Kotlin hỗ trợ compileSdk này theo toolchain thực tế.

### 4.3. Tăng targetSdk không thay thế migration

Các thay đổi chỉ bật khi app target một API mới có thể tác động **edge-to-edge, navigation, permissions, nền, dữ liệu, màn hình lớn**. Việc code **biên dịch không lỗi** không bảo đảm runtime không crash hoặc UI không mất khả năng tương tác.

Một lộ trình hợp lý:

1. Xác nhận app hỗ trợ target API mới theo policy.
2. Nâng **compileSdk/toolchain** đủ để biên dịch những API mới cần dùng.
3. Nâng **targetSdk** trên branch migration.
4. Kiểm tra **target-specific changes** và **changes áp dụng cho mọi app chạy trên OS mới**.
5. Chạy unit/instrumented/UI tests và thử trên thiết bị mới/cũ.
6. Xuất **AAB release**, xác minh target thực trong artifact và chạy Play track test.

**Không khuyến nghị hạ targetSdk để né lỗi hành vi**, vì có thể khiến Google Play từ chối submission và giữ lỗ hổng bảo mật/khả năng tương thích.

## 5. Yêu cầu kiểm thử của tài khoản Google Play: ai phải làm gì?

**Yêu cầu kiểm thử trước Production phụ thuộc loại tài khoản và lịch sử tạo tài khoản**, không áp một ngưỡng cố định cho mọi ứng dụng/tổ chức.

Theo hướng dẫn chính thức **App testing requirements for new personal developer accounts**, tài khoản **developer cá nhân được tạo sau ngày 13/11/2023** phải có một **closed test với ít nhất 12 người tham gia đã opt-in liên tục trong tối thiểu 14 ngày** trước khi có thể **nộp đơn xin quyền truy cập Production** cho app. Sau đó developer phải hoàn thiện thông tin app, điền đơn về quá trình thử nghiệm và mức độ sẵn sàng; **Google xem xét đơn**, không phải đủ mốc 12/14 là Production tự mở ngay.

### 5.1. Cây quyết định áp dụng chính sách

~~~text
Tài khoản Play Console định phát hành app
                  │
                  ▼
        Account type là gì?
         ┌────────┴─────────┐
         │                  │
     Cá nhân              Tổ chức
         │                  │
         ▼                  ▼
   Tạo sau 13/11/2023?  Xem account requirements,
         │              Play Console và review
     ┌───┴────┐         tương ứng, không tự gán
     │        │         quy tắc cá nhân 12/14
    Có      Không
     │        │
     ▼        ▼
 Closed test   Xác minh điều kiện
 >=12 opt-in   Play Console hiện hành
 liên tục
 >=14 ngày
     │
     ▼
 Apply for production access
     │
     ▼
 Google xem xét và phê duyệt?
     │
     ▼
 Có production access + hoàn thiện app/policy
     │
     ▼
 Nộp bản build target API phù hợp
~~~

**Phân biệt:** Chính sách này nói về **một nhóm tài khoản cá nhân cụ thể** và quyền truy cập Production của app. Không kết luận một tài khoản tổ chức hoặc tài khoản cá nhân cũ **không cần thử nghiệm**: vẫn phải bảo đảm app đủ chất lượng, tuân quy định và các cảnh báo hiện trên Play Console. Chỉ là **quy tắc tối thiểu 12 người/14 ngày này không tự động áp dụng giống nhau cho tất cả account**.

### 5.2. Opt-in liên tục có nghĩa gì?

| Tình huống minh họa | Có đủ điều kiện 12/14 theo các dữ kiện được nêu không? |
| --- | --- |
| **12 testers** opt-in liên tục đủ **14 ngày**, còn opt-in lúc nộp đơn | **Đáp ứng ngưỡng thời gian/số lượng minh họa**, vẫn cần apply/review và điều kiện khác. |
| 12 testers tham gia đúng 7 ngày | **Chưa đạt** tối thiểu 14 ngày. |
| 20 testers nhưng chỉ 10 người giữ opt-in liên tục 14 ngày | **Chưa đạt** 12 người liên tục theo dữ kiện. |
| 12 testers đã opt-in 14 ngày rồi một người opt-out trước lúc nộp, không có người thay đủ lịch sử | **Không nên coi là đạt**; xác minh dashboard về số đủ điều kiện tại lúc apply. |
| 100 testers trên internal testing, không có closed test | **Internal không thay thế điều kiện closed test** dành cho account thuộc phạm vi. |
| Closed test đủ ngưỡng nhưng app có crash/blocker và chưa sửa | **Không nên nộp production** chỉ vì đủ ngày; có rủi ro review từ chối và người dùng gặp lỗi. |

**Google đánh giá điều kiện thực tế trong Play Console.** Nếu có nhiều nhóm test/track, hãy dùng báo cáo/điều kiện đang hiển thị; không tự cộng tester từ các danh sách hoặc từ lượt cài APK sideload nếu họ chưa opt-in đúng closed test.

### 5.3. Đơn xin production access cần bằng chứng thực chất

Thông tin Google yêu cầu khi nộp đơn có thể bao gồm:

1. Cách tuyển testers và phương pháp closed test.
2. Testers đã tương tác với những tính năng nào; mức độ tương tự hành vi người dùng thật.
3. Phản hồi về lỗi, UX, tính năng và cách nhóm thu thập phản hồi.
4. Những thay đổi đã thực hiện dựa trên kết quả thử nghiệm.
5. Lý do nhóm xác định app đã sẵn sàng Production.

**Đừng soạn câu trả lời giả hoặc tuyên bố đã có feedback chưa thu thập.** Cần ghi rõ run build/version, luồng offline/online đã thử, loại thiết bị, issue được sửa, kết quả retest và giới hạn còn lại.

Nguồn: https://support.google.com/googleplay/android-developer/answer/14151465

### 5.4. 12/14 không phải một “chứng chỉ chất lượng”

**12 testers liên tục trong 14 ngày** là **ngưỡng truy cập Production** được Google đặt cho một nhóm account. Nó **không thay thế**:

- Android unit tests và Room migration tests.
- Compose UI tests trên nhiều màn hình/font scale.
- Tình huống offline → online, WorkManager bị hoãn và retry idempotent.
- Crash/ANR checks hoặc kiểm thử accessibility.
- Target API requirement hiện hành.
- App content declarations, Data safety, privacy policy, reviewer access.
- Kiểm tra AAB release và các dependencies SDK.

Ngược lại, một dự án có 2.000 unit tests cũng **không tự được miễn** closed testing 12/14 nếu account thuộc phạm vi bắt buộc.

## 6. Chọn Internal, Closed, Open và Production đúng thứ tự

Google Play cung cấp các **testing tracks** với mục đích và giới hạn khác nhau.

| Track | Mục đích | Điểm cần nhớ |
| --- | --- | --- |
| **Internal testing** | Thử nhanh với nhóm tin cậy; Google nêu hỗ trợ **tối đa 100 testers** trong mô hình thông thường. | Thuận tiện phát hiện lỗi sớm; **không thay** closed test bắt buộc của tài khoản cá nhân mới. |
| **Closed testing** | Test với nhóm được chọn, theo dõi feedback và fix; là track phục vụ mốc **12 testers/14 ngày** khi áp dụng. | Testers phải opt-in hợp lệ và duy trì liên tục theo chính sách. |
| **Open testing** | Cho người dùng rộng hơn tham gia và gửi phản hồi. | Với nhóm tài khoản cá nhân mới, quyền open testing có thể phụ thuộc việc được Production access. |
| **Production** | App hoặc update đến người dùng được chỉ định phân phối. | Cần đủ điều kiện account, app review/policy, target API và kỹ thuật. |

**Không phải cứ hoàn tất Internal → Closed → Open theo chuỗi là một quy định cứng cho mọi account.** Đây là lộ trình kiểm thử có tính thực hành; **điều kiện bắt buộc cụ thể** phụ thuộc trạng thái Play Console và chính sách áp dụng.

### 6.1. Lộ trình được đề xuất cho app sổ tay offline-first

~~~text
Branch release candidate
        │
        ▼
JVM unit / Room / Compose / Worker tests
        │
        ▼
Release AAB target API compliant
        │
        ▼
Internal testing
  - login/logout
  - offline edit, sync retry
  - app access/permissions
  - smoke test trên các device thật
        │
        ▼
Closed testing
  - bug report từ người dùng thử
  - kiểm tra Android 16/API36
  - 12/14 nếu tài khoản thuộc điều kiện
        │
        ▼
Pre-launch report / manual critical flows
        │
        ▼
Fix → new versionCode/AAB → retest
        │
        ▼
Production access (nếu cần) + app/policy review
        │
        ▼
Staged rollout và theo dõi hậu phát hành
~~~

**Chú ý:** Thời gian closed test và việc phải retest sau khi sửa **không được suy thành một quy tắc máy móc** rằng mỗi lần nâng versionCode đều tự khởi động lại 14 ngày. Hãy đối chiếu **điều kiện opt-in/trạng thái track và đơn trong Play Console**; quan trọng về chất lượng là build được nộp phải được kiểm chứng phù hợp.

### 6.2. Những gì cần lưu trong test evidence

~~~text
App ID: com.example.offlinenotebook
Track: Closed testing
AAB versionCode: 108
Target API (verified): 36
Min SDK: 26
Build hash / release tag: (ghi thực tế)
Closed tester eligibility: (đọc Play Console)
Opt-in continuity: (đọc Play Console)
API/device matrix: (link báo cáo test)
Feedback/issues: (link bug tracker, đã redact PII)
Pre-launch report: (link/build tương ứng)
Critical regressions fixed/retested: (...)
Production access status: (đọc Dashboard)
Release reviewer / date: (...)
~~~

**Không tự điền “12 testers PASS” hay “Production approved” chỉ vì kế hoạch đã mời đủ 12 email**. Việc opt-in và review cần có bằng chứng thực tế.

Nguồn:

- https://support.google.com/googleplay/android-developer/answer/9845334
- https://support.google.com/googleplay/android-developer/answer/14151465
- https://support.google.com/googleplay/android-developer/answer/9859348

## 7. Kịch bản minh họa để không nhầm quy định

Các trường hợp sau **độc lập**, dùng để luyện cách ra quyết định tại **15/12/2026**. Chúng không phải thông tin về một tài khoản hay build thật.

| Case | Giả định | Kết luận sơ bộ |
| --- | --- | --- |
| A | App điện thoại **mới**, targetSdk 35, tài khoản tổ chức | **BLOCK target:** submission cần API 36+; loại account không miễn target. |
| B | App điện thoại **update**, targetSdk 36, personal account mới, closed test 5 ngày | **Chưa đủ closed-test eligibility** nếu quyền Production chưa được cấp; target đúng không bù kiểm thử. |
| C | App điện thoại **đã live**, không update, targetSdk 35 | Đạt **ngưỡng discoverability 2026** cho app cũ theo dữ kiện; nộp update mới phải API 36+. |
| D | App Wear OS **update**, targetSdk 35 | Phù hợp mức target cơ bản 2026 dành cho Wear; vẫn kiểm tra Wear-specific quality/policy. |
| E | App Android TV **mới**, targetSdk 34 | Phù hợp mức target cơ bản dành cho TV; **không** sao chép target 34 sang app điện thoại. |
| F | Personal account tạo sau 13/11/2023, 12 người closed opt-in 14 ngày, ứng dụng crash khi mở | Có thể đủ ngưỡng **để apply**, nhưng **NO-GO chất lượng** đến khi sửa và retest. |
| G | Đã phát hành API 34, có thông báo gia hạn đến 01/11/2026, muốn dùng để submit 15/12/2026 | **Không dựa vào gia hạn đã quá ngày**; kiểm tra cảnh báo/quyết định cụ thể của Play. |
| H | Internal test có 100 người, chưa có closed test nhưng account thuộc nhóm 12/14 | **Không đủ bằng chứng cho closed-test requirement**; internal và closed là hai track khác nhau. |

**Quy tắc trả lời:** Luôn nêu **app category, submission type, account type/creation date và evidence thực tế**. Với dữ kiện thiếu, kết luận phải là **“cần kiểm tra Play Console”**, không bịa trạng thái access/extension.

## 8. Nâng target API 36: cách nhận diện thay đổi có ảnh hưởng

Việc tăng **targetSdk từ 35 lên 36** có thể kích hoạt những quy tắc mới **trên thiết bị chạy Android 16/API 36 trở lên**, còn một số thay đổi hệ điều hành áp dụng cho **mọi app chạy Android 16**, bất kể target.

### 8.1. Phân loại trước khi viết test

| Nhóm thay đổi | Điều kiện áp dụng | Ví dụ cần kiểm tra |
| --- | --- | --- |
| **Target-specific behavior** | App target API 36+ và thiết bị đạt OS/API theo mô tả của thay đổi. | Edge-to-edge opt-out không còn tác dụng trên Android 16; predictive back; adaptive large screen. |
| **All-app OS behavior** | App chạy trên Android 16 bất kể target. | JobScheduler quota changes, bảo vệ Intent redirection, các thay đổi nền. |
| **Library/build changes** | Phiên bản AGP, Compose, AndroidX, NDK hoặc dependency. | Crash do SDK không tương thích, 16 KB native alignment, App Bundle packaging. |
| **Google Play policy** | Ngày nộp, loại app/track/account. | Target API 36 submission, closed-test eligibility. |
| **Product regressions** | Bất kỳ bản build nào nếu logic thay đổi. | Room migration mất outbox, login/logout trộn dữ liệu, WorkManager không retry. |

**Sai lầm phổ biến:** Tăng target lên 36 rồi chạy app trên emulator **API 34**, thấy UI ổn và kết luận đã kiểm tra mọi behavior change của Android 16. Một số thay đổi chỉ bộc lộ ở **cặp target=36 + device OS=36**. Phải test cả thiết bị đúng OS, không chỉ target Gradle.

Nguồn:

- https://developer.android.com/about/versions/16/behavior-changes-16
- https://developer.android.com/about/versions/16/behavior-changes-all
- https://developer.android.com/about/versions/16/summary

### 8.2. Ma trận hai trục OS và target

| target của build | Thiết bị API | Giá trị kiểm thử |
| --- | --- | --- |
| 35 | 35 | Baseline trước migration, nếu có bản cũ dùng so sánh. |
| **36** | **36** | **Bắt buộc cho targeted Android 16 behavior changes**. |
| **36** | **35** | Phát hiện tương thích ngược một phiên bản OS. |
| **36** | **34 / 33 / minSdk** | Kiểm tra fallback, permissions, API guards và thiết bị cũ. |
| **36** | Android phiên bản mới hơn (nếu dự án hỗ trợ) | Kiểm tra all-app behavior, adaptive screens và chính sách tương lai. |

**Không nhất thiết cần một điện thoại vật lý cho mọi tổ hợp.** Phân bổ giữa emulator instrumented tests và thiết bị đại diện; nhưng các ca **IME, TalkBack, gesture navigation, battery/Doze, camera/file picker và performance** nên có kiểm thử thực tế thích hợp.

## 9. Android 16/API 36: edge-to-edge và window insets

Google ghi nhận **Android 15/API 35** đã áp dụng edge-to-edge cho những app target API 35, nhưng còn một cách opt-out. Khi app **target API 36 và chạy trên Android 16**, cách opt-out qua **windowOptOutEdgeToEdgeEnforcement** bị vô hiệu hóa; ứng dụng cần thực sự xử lý nội dung tràn dưới system bars, display cutout và IME.

### 9.1. Những lỗi thường chỉ thấy sau nâng target

- TextField, nút **Lưu** hoặc bottom navigation bị system navigation bar che.
- Top bar che bởi status bar hoặc camera cutout.
- Danh sách LazyColumn không cuộn tới item cuối vì padding đáy thiếu.
- Snackbar hoặc FAB nằm dưới vùng gesture navigation.
- Bàn phím mềm (IME) mở lên làm editor/nút Save không thể truy cập.
- Light/dark status bar icons có độ tương phản kém.
- App được thử trên thiết bị 3-button navigation nhưng vỡ ở gesture navigation.

### 9.2. Compose dùng Insets/Scaffold theo đúng owner

~~~kotlin
package com.example.offlinenotebook.release

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

@Composable
fun NotebookRootScreen() {
    Scaffold(
        modifier = Modifier.fillMaxSize()
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .consumeWindowInsets(innerPadding)
                .imePadding()
        ) {
            Text("Danh sách ghi chú đã lưu trên thiết bị")
        }
    }
}
~~~

**Giải thích:** Nội dung nhận padding từ Scaffold và đánh dấu vùng inset đã tiêu thụ, sau đó xử lý IME theo thiết kế. Đây là **mẫu minh họa**, không phải lời khuyên cộng mọi loại padding hai lần ở tất cả layout: Scaffold, TopAppBar, NavigationBar và composables Material có thể đã xử lý một phần insets. Cần xem bản Compose/Material3 cụ thể, test thực trên **gesture + 3-button + IME + cutout** rồi điều chỉnh.

### 9.3. Test thiết kế cho editor offline-first

1. Chạy trên Android 16/API 36 với **targetSdk=36**.
2. Mở ghi chú dài, gõ gần cuối nội dung.
3. Hiện IME, kiểm tra **nút Lưu** còn có thể thao tác.
4. Cuộn danh sách 150 ghi chú đến cuối, không bị system bar che hàng cuối.
5. Xoay thiết bị, thay font scale, thử dark mode và màn có cutout.
6. Đảm bảo thao tác Lưu thành công với Room offline, không phụ thuộc việc IME đóng.

**Chỉ chụp screenshot khi IME đóng chưa đủ chứng minh tương thích edge-to-edge**. Cần kiểm tra trạng thái có bàn phím, gesture back và phần tử cuối màn.

Nguồn: https://developer.android.com/about/versions/16/behavior-changes-16

## 10. Các thay đổi Android OS ảnh hưởng Room, WorkManager và bảo mật

**Đừng dừng kiểm thử ở giao diện.** Ứng dụng sổ tay offline-first có đường dữ liệu:

~~~text
Compose → ViewModel → Room transaction
                      │
                      ▼
                 outbox PENDING
                      │
                      ▼
            WorkManager constraints
                      │
                      ▼
                  HTTP client
                      │
                      ▼
              ACK → Room → UI
~~~

Android mới có thể thay đổi lịch chạy nền, giới hạn truy cập và điều kiện lifecycle. Nếu chỉ kiểm tra **API 36/target36 mở màn không crash**, chưa chứng minh các thao tác **offline/online/retry và process death**.

### 10.1. JobScheduler quota trên Android 16

Tài liệu Android 16 mô tả các điều chỉnh **quota thời gian chạy công việc thường và expedited**, tùy standby bucket và trạng thái ứng dụng. WorkManager trên Android sử dụng cơ chế scheduler phù hợp, vì vậy thời điểm thực thi có thể thay đổi.

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Ghi chú được sửa offline | Room lưu ngay, có outbox PENDING; UI không đợi Worker. |
| Thiết bị vào Doze/Battery Saver | Work có thể bị hoãn, không mất outbox. |
| Work bị stop vì quota | Operation không bị đánh dấu ACKED giả, có đường retry/reconcile. |
| App trở lại foreground | Không enqueue trùng vô hạn hoặc quên outbox cũ. |
| Work chạy khi network CONNECTED | Vẫn xử lý HTTP timeout/401/409/429; CONNECTED không phải ACK. |
| Logout tài khoản A khi Worker A đang gửi | Không sử dụng token B để gửi operation A, không render dữ liệu A trong B. |

**Không kiểm thử bằng giả định WorkManager luôn chạy trong N giây sau khi enqueue.** WorkManager đưa ra **thực thi bền theo điều kiện**, không phải bộ đếm thời gian realtime. Mốc độ trễ cần dựa trên SLO của sản phẩm và kiểm thử với điều kiện thiết bị phù hợp.

Nguồn: https://developer.android.com/about/versions/16/behavior-changes-all

### 10.2. Không dùng vòng scheduleAtFixedRate như một bộ đồng bộ nền

Android 16 target-specific có thay đổi cách xử lý các lượt **scheduleAtFixedRate** bị bỏ lỡ ngoài lifecycle hợp lệ: hệ thống chỉ cho chạy ngay **tối đa một** lượt bị bỏ lỡ khi ứng dụng trở lại trạng thái hợp lệ, thay vì xả liên tiếp mọi lượt. App nào dùng timer lặp trong process để kích hoạt sync cần kiểm tra lại.

**Giải pháp kiến trúc:** Để **Room outbox bền** giữ nhiệm vụ, dùng WorkManager với constraints và reconcile; không dựa vào timer trong ViewModel/Activity hoặc TimerTask chạy đều mỗi vài giây để bảo đảm công việc qua process death.

Nguồn: https://developer.android.com/about/versions/16/behavior-changes-16

### 10.3. Bảo mật Intent, URI và deep link

Android 16 có thêm bảo vệ chống **Intent redirection** áp dụng cho ứng dụng chạy trên OS này theo điều kiện cụ thể. Dù platform tăng bảo vệ, app cần:

- Không tự start một nested Intent đến từ nguồn không tin cậy mà không validate.
- Không đưa token/session vào deep link công khai hoặc log.
- Kiểm tra exported components và app links.
- Với ghi chú nhập từ tệp, sử dụng **Storage Access Framework/content URI + permission grant**, không coi URI là đường dẫn file được phép truy cập vĩnh viễn.
- Kiểm tra tài khoản hiện hành khi mở note từ notification/deep link; không dựa vào noteId duy nhất nếu app multi-account.

**Không tắt một tính năng bảo mật của Android chỉ để cho test cũ chạy** nếu chưa hiểu rủi ro và chưa có phương án an toàn.

Nguồn: https://developer.android.com/about/versions/16/behavior-changes-all

### 10.4. Permission và privacy cần test theo nhiều API

Quyền Android thay đổi theo OS và target. Đối với app sổ tay:

| Tính năng | Điều kiện cần kiểm tra |
| --- | --- |
| Notifications | Trên Android 13/API33+ có quy định quyền notification theo loại sử dụng; từ chối permission không được làm mất ghi chú. |
| Chọn ảnh | Ưu tiên **Photo Picker** phù hợp và fallback; không xin quyền truy cập rộng nếu chỉ chọn một vài ảnh. |
| Chọn tài liệu | **SAF** cho phép user chọn, xử lý URI grant/revocation và provider cloud/offline. |
| Camera/microphone (nếu có) | Chỉ yêu cầu quyền thực sự cần, có UI khi từ chối. |
| Background tasks | WorkManager constraints/quota, foreground service theo type/policy nếu thực sự cần. |
| Account/session | Token bảo vệ, logout/revoke, không trộn tenant/account. |

**Chính sách Play về quyền nhạy cảm là một cổng riêng**: target API đạt không có nghĩa khai báo permission được chấp thuận. Đọc chính sách tương ứng với các permissions thật có trong **merged manifest** và SDK bên thứ ba.

### 10.5. Thêm kiểm tra accessibility và ngôn ngữ

Tăng target API không miễn trách nhiệm về trải nghiệm:

- TalkBack: button có role/label, list item đọc đúng tiêu đề.
- Font scale lớn: note editor và nút lưu không bị cắt.
- Tiếng Việt có dấu, emoji, chuỗi RTL/LTR: không mất khi Room round-trip.
- High contrast/dark theme: text, biểu tượng trạng thái đồng bộ dễ nhìn.
- Dynamic type + landscape/split screen: không chặn người dùng khỏi Save/Logout.
- Khi người dùng không cấp notification permission, UI vẫn truyền đạt trạng thái đồng bộ.

**Pre-launch report có thể giúp phát hiện một phần lỗi**, nhưng các ca trọng yếu vẫn phải có kiểm thử tự động và kiểm thử thủ công trên thiết bị đại diện.

## 11. 16 KB memory page size: một cổng tương thích khác target API

**Không đánh đồng 16 KB page size với targetSdk 36.** Đây là yêu cầu **khả năng chạy với page size của hệ điều hành/thiết bị**, đặc biệt ảnh hưởng tới mã native/NDK hoặc các SDK đóng gói thư viện native.

Theo trang Android Developers **Support 16 KB page sizes** (được cập nhật tháng 12/2026), Google Play yêu cầu app target **API 35+** hỗ trợ thiết bị 64-bit với **16 KB memory pages**; trang này ghi mốc **01/02/2027**: các bản cập nhật không hỗ trợ 16 KB sẽ không được phát hành theo yêu cầu được nêu. **Mốc này là tương lai so với ngày soạn 15/12/2026** và cần được đối chiếu lại trước release.

Nguồn: https://developer.android.com/guide/practices/page-sizes

### 11.1. Khi nào cần sửa native dependencies?

| Thành phần app | Rủi ro / hành động |
| --- | --- |
| 100% Kotlin/Java và dependencies cũng không chứa native libraries | Tài liệu Android cho biết có khả năng tương thích 16 KB theo cấu trúc; vẫn nên chạy smoke tests. |
| Có thư viện .so từ NDK/C++ | Kiểm tra ELF LOAD segment alignment, cập nhật NDK/toolchain và build lại. |
| Có SDK bên thứ ba chứa .so | Không chỉ nhìn code Kotlin; phải kiểm tra dependency native đóng gói trong APK/AAB. |
| APK chạy nhờ compatibility mode | Không coi là chứng cứ fully compliant; cần hỗ trợ native thực sự. |

### 11.2. Kiểm tra artifact bằng Android Studio

1. Xuất AAB/APK từ build release.
2. Dùng **Build → Analyze APK** hoặc APK Analyzer để xem thư mục **lib/** và những .so có trong APK được sinh.
3. Kiểm tra cảnh báo alignment và packaging theo tài liệu Android tương ứng.
4. Nếu app sử dụng native libs, thử trên emulator/thiết bị có **16 KB page size**, không chỉ thiết bị 4 KB.
5. Test khởi động, import tài liệu, Room, database, sync, navigation và crash/ANR trên cấu hình đó.

**Không tự suy** “Compose + Kotlin chắc chắn không có .so”: analytics, image codecs, database encryption, camera/media/ML SDK hoặc một dependency có thể kèm native binaries. Cần kiểm tra **artifact thực tế**.

### 11.3. Cách ghi trong release gate

~~~text
Artifact versionCode: 108
Target API: 36
Native .so present: YES / NO (kết quả APK Analyzer)
16 KB ELF alignment: PASS / FAIL / NOT APPLICABLE
16 KB device smoke test: PASS / FAIL / NOT RUN
Google Play compatibility warning: (kiểm tra Play Console)
Verified on: (ngày/thiết bị/tool version thực)
~~~

**Không đánh dấu PASS khi chưa phân tích artifact hoặc chưa chạy test cần thiết.** Nếu có một thư viện native cũ không hỗ trợ, phải nâng dependency/build thay vì chỉ tăng targetSdk.

## 12. Gradle và AAB release: xác minh đúng artifact được nộp

### 12.1. Những giá trị cần kiểm soát

| Thuộc tính | Vì sao quan trọng |
| --- | --- |
| **applicationId** | Nhận diện app trên Play, không được đổi tùy tiện khi update cùng app. |
| **versionCode** | Bản update thường cần lớn hơn bản đã phát hành theo quy định/version management; không reuse một versionCode upload cũ cho artifact khác. |
| **versionName** | Nhãn hiển thị, không thay thế versionCode. |
| **targetSdk** | Điều kiện chính sách và hành vi Android. |
| **minSdk** | Mức Android thấp nhất app hỗ trợ, liên quan thiết bị cũ. |
| **Release signing** | Play App Signing/upload key hoặc cơ chế signing tương ứng. |
| **Build type/flavor** | Debug, staging và release có thể khác URL, manifest, permissions, feature flags. |
| **App Bundle/AAB** | Artifact dành cho Google Play với các app mới theo mô hình hiện đại; cần kiểm tra APK splits được phân phối. |

### 12.2. Quy trình build phát hành minh họa

~~~text
1. Kiểm tra Gradle version, AGP, Kotlin, Compose BOM và SDK.
2. Cập nhật compileSdk/targetSdk cho variant release.
3. Xác minh versionCode và applicationId.
4. Chạy lint/unit/Room/Compose/instrumented tests phù hợp.
5. Xuất app-release.aab qua signed release build.
6. Phân tích AAB/merged manifest với Android Studio/bundletool.
7. Cài thử bản do Play tạo/phân phối trên test track.
8. Kiểm tra signing, network base URL và build config không chứa secret.
9. Ghi artifact hash, versionCode và kết quả test.
10. Chỉ nộp build đã được review vào track tương ứng.
~~~

**Lệnh Gradle thường dùng** (không phải mọi module đều cùng tên task):

~~~text
./gradlew :app:lintRelease
./gradlew :app:testReleaseUnitTest
./gradlew :app:bundleRelease
~~~

Với instrumented test, có thể dùng tác vụ **connectedAndroidTest** hoặc variant-specific task theo AGP/thiết bị. **Không tự coi các lệnh trên đã chạy** chỉ vì được liệt kê trong tài liệu. Nếu dự án dùng flavors như staging/production, tên task và artifact có thể khác, phải đối chiếu Gradle thực tế.

### 12.3. Đọc merged manifest và AAB, không chỉ build.gradle.kts

Một số cấu hình có:

- Product flavors với target/config applicationId khác nhau.
- Manifest placeholders/permissions do SDK merge vào.
- Build type release với minify/resource shrinking.
- Các SDK native .so hoặc network security config chỉ có ở một variant.
- Dynamic feature modules và split APK behavior từ bundle.

**Cần xác minh** target API, min API, permissions, exported components, applicationId/versionCode, ABIs và native libraries **trên artifact cuối** bằng công cụ Android Studio/bundletool hoặc màn **App Bundle Explorer** của Play Console.

**Test debug APK không thay cho test artifact release**: code shrinking, signing, resource stripping hoặc cấu hình network có thể làm release gặp lỗi khác.

### 12.4. Không để secrets trong AAB

**Không coi BuildConfig, resources hoặc native string là nơi lưu bí mật an toàn**. Secret nhúng vào client có thể bị trích xuất. Với app ghi chú:

- Access token được cấp theo phiên từ backend, không hardcode vào AAB.
- Reviewer/test account không dùng credential production thật.
- Signing key/upload key không đưa vào source control hoặc tài liệu public.
- Release không bật HTTP body logging, database debug tools hoặc test-only bypass.
- Obfuscation mapping cần lưu/truyền an toàn để giải mã stack traces, không để lộ dữ liệu người dùng.

**Build thành công không đồng nghĩa app đủ điều kiện Play review**, vì còn app content declarations, tester eligibility và tính đúng dữ liệu.

## 13. Android 16/API 36: predictive back và navigation

Với app **target API 36 chạy trên Android 16+**, predictive-back system animations được bật mặc định. Theo hướng dẫn platform, đường legacy **Activity.onBackPressed()** và phân phối **KEYCODE_BACK** không còn là cách đáng tin để nhận Back khi app target mới trên Android 16.

### 13.1. Cách kiểm tra màn điều hướng Compose

| Màn/luồng | Tình huống cần test | Kết quả cần đạt |
| --- | --- | --- |
| Danh sách → chi tiết | Gesture Back trở lại danh sách. | Không mở thêm Activity hoặc quay sai màn. |
| Editor có bản nháp | Back khi có thay đổi chưa lưu. | Hiển thị xác nhận / autosave theo contract; không tự mất text. |
| Modal dialog/bottom sheet | Back lần đầu. | Đóng lớp phủ đúng thứ tự; sau đó mới thoát màn khi phù hợp. |
| Điều hướng giữa nhiều tab | Back với back stack không rỗng/rỗng. | Không tạo vòng lặp hoặc nhân đôi destination. |
| Đổi tài khoản A → B | Back từ màn B. | Không hiển thị ghi chú A qua back stack/retained state. |
| Activity task root | Predictive back-to-home. | App và Activity lifecycle đúng, không crash. |

### 13.2. Compose BackHandler: chỉ chặn khi có lý do

~~~kotlin
package com.example.offlinenotebook.release

import androidx.activity.compose.BackHandler
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun NoteEditorBackBoundary(
    hasUnsavedChanges: Boolean,
    onConfirmExit: () -> Unit
) {
    BackHandler(
        enabled = hasUnsavedChanges,
        onBack = onConfirmExit
    )

    Text("Đang chỉnh sửa ghi chú")
}
~~~

**Đúng phạm vi:** Khi có thay đổi chưa lưu, BackHandler có thể mở một dialog xác nhận; khi không có thay đổi, để navigation system xử lý tự nhiên. Cần sử dụng **phiên bản AndroidX Activity/Navigation hỗ trợ predictive back đúng** và xem các API tiến độ gesture nếu app có animation tùy chỉnh.

**Không dùng KEYCODE_BACK để giả lập mọi luồng Back** trên API 36. Kiểm thử cả **gesture navigation thực tế** và đường điều hướng ứng dụng. Việc opt-out tạm thời có thể tồn tại trong một số cấu hình, nhưng không nên coi là chiến lược dài hạn thay cho migration.

Nguồn: https://developer.android.com/about/versions/16/behavior-changes-16

## 14. Android 16/API 36: large screens và orientation

Theo hướng dẫn Android 16, với app **target API 36**, các ràng buộc orientation, resizability và aspect ratio không còn được tôn trọng theo cách cũ **trên màn hình có smallest width từ 600 dp trở lên** theo điều kiện/ngoại lệ của platform. Điều này làm lộ các lỗi của layout từng được ép portrait.

### 14.1. Những giả định nguy hiểm

~~~text
SAI:
  Chỉ có portrait.
  Màn luôn rộng 360dp.
  Không bao giờ đổi kích thước Activity.
  Ghi chú dài chỉ cần một TextField có kích thước cố định.
  ViewModel sẽ luôn sống qua mọi biến cố window/process.

ĐÚNG:
  Kích thước và orientation có thể đổi.
  UI đọc constraints hiện tại và điều chỉnh layout.
  Draft quan trọng có chính sách lưu phù hợp.
  Navigation/Room outbox không phụ thuộc orientation.
~~~

### 14.2. Mô hình Compose adaptive đơn giản

~~~kotlin
package com.example.offlinenotebook.release

import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.unit.dp

@Composable
fun AdaptiveNotesLayout(
    narrow: @Composable () -> Unit,
    wide: @Composable () -> Unit
) {
    BoxWithConstraints {
        if (maxWidth >= 600.dp) {
            wide()
        } else {
            narrow()
        }
    }
}
~~~

**Cảnh báo:** Đây là minh họa phân nhánh theo chiều rộng hiện tại của container, không phải quy tắc Material adaptive đủ cho mọi thiết bị. App thật nên xét **WindowSizeClass**, foldable posture/insets, multi-window, accessibility và navigation behavior. Một cửa sổ trên tablet có thể bị thu hẹp đến chiều rộng điện thoại, nên đừng chọn layout chỉ từ nhãn “tablet”.

### 14.3. Ma trận kiểm tra large screen

| Thiết bị/cửa sổ | Hành động | Chứng cứ kỳ vọng |
| --- | --- | --- |
| Tablet/sw600dp+ | Xoay portrait → landscape. | Không crash, danh sách và editor vẫn dùng được. |
| Foldable khi mở/đóng | Thay width giữa narrow và expanded. | Không mất draft, không nhân đôi tác vụ WorkManager. |
| Split-screen | Thu hẹp cửa sổ khi đang chỉnh sửa. | Không mất text, CTA còn thao tác được. |
| Desktop windowing | Resize nhiều lần. | Compose state ổn định, không gọi network chỉ vì resize. |
| Large font scale | Mở note dài, nhập và cuộn. | Không clipping text hoặc nút Lưu. |

**Đừng coi một flag tạm thời opt-out resizability là cách hoàn tất migration.** Android tài liệu có nhắc một số trường hợp ngoại lệ và lựa chọn tạm thời cho API 36, nhưng để phát hành lâu dài cần layout adaptive thực sự; kiểm tra thay đổi trong phiên bản mới hơn.

Nguồn: https://developer.android.com/about/versions/16/behavior-changes-16

## 15. Xây ma trận kiểm thử đủ bao phủ API 36 và ứng dụng offline-first

Một app sổ tay Kotlin/Compose cần kiểm thử **cả nền tảng Android lẫn hành vi nghiệp vụ**. Ma trận nên được xác định trước khi xuất AAB release và dùng cùng bản build ở các track.

### 15.1. Ma trận thiết bị tối thiểu có mục đích

| Nhóm | Môi trường minh họa | Mục tiêu chính |
| --- | --- | --- |
| Android thấp nhất được hỗ trợ | Ví dụ API 26 nếu minSdk=26 | Không gọi API mới khi chưa guard; Room/SAF hoạt động. |
| Android 13/API 33 | Điện thoại thật/emulator | Notification permission, media picker, logout và offline. |
| Android 14/API 34 | Emulator/thiết bị đại diện | FGS/background behavior, grant/revocation và layout. |
| Android 15/API 35 | Điện thoại gesture navigation | Edge-to-edge, font scale, permissions, tương thích ngược. |
| **Android 16/API 36** | **targetSdk=36 + OS API36** | **Edge-to-edge, predictive back, large screens, work quotas** và mọi thay đổi liên quan. |
| Tablet/foldable, sw600dp+ | Android 16, resize/rotation | Adaptive UI, editor/selection, không mất draft. |
| Android 16 16 KB page size | Image/thiết bị có page size 16 KB khi liên quan | Native libraries alignment, startup, DB/media SDK. |
| Thiết bị thật có pin tiết kiệm/mạng chập chờn | Nhiều trạng thái mạng | WorkManager hoãn/retry, không mất outbox. |

**Đây là gợi ý phân bổ test**, không phải số lượng thiết bị do Google Play bắt buộc cho mọi app. Dựa trên **minSdk, audience, form factors, SDK native và dữ liệu Play Console** để chọn ma trận phù hợp. Với lỗi phụ thuộc gesture, IME, cảm biến, font hoặc vendor, cần thêm thiết bị thật.

### 15.2. Các chiều trạng thái cần kết hợp

~~~text
Build variant:
  debug / release AAB / Play-distributed test version

Target:
  baseline 35 vs candidate 36 (khi cần phân tích regression)

OS:
  minSdk / 33 / 34 / 35 / 36 / large screen

Lifecycle:
  foreground / background / rotation / process kill / reboot

Network:
  online / offline / metered / timeout / 401 / 409 / 429

Account:
  logged out / acct-A / switch A→B

Data:
  0 notes / 150 notes / long note / pending outbox / conflict
~~~

**Không cần chạy tích Descartes của mọi chiều** (có thể thành hàng nghìn tổ hợp), nhưng phải chọn **cặp rủi ro cao**: target36+OS36+predictive back; minSdk+SAF; offline+process death; switch account+Worker; large-screen+draft; release+R8; Test Lab+login.

### 15.3. Test target behavior không chỉ kiểm tra không crash

| Behavior | Hành động | PASS khi |
| --- | --- | --- |
| Edge-to-edge | Mở editor dài và IME trên Android 16 | Save và ký tự cuối có thể nhìn/chạm, không bị system bars che. |
| Predictive back | Back từ editor có draft chưa lưu | Confirm/autosave đúng UX, dữ liệu chưa lưu không mất ngoài contract. |
| Large screens | Resize và xoay khi note đang mở | Note ID/draft/selection còn đúng và UI không overflow. |
| WorkManager | Sửa offline rồi app background | Room/outbox bền, Worker xử lý khi có điều kiện, không đánh SYNCED giả. |
| Permission | Từ chối POST_NOTIFICATIONS | Ghi chú vẫn lưu/sync được theo quyền cần thiết. |
| App links/SAF | Mở note từ URI/deep link có quyền hợp lệ | Không mở nhầm account, không crash khi URI grant bị thu hồi. |
| Release R8 | Cài AAB phân phối từ Play test track | Serialization, DI, Room/WorkerFactory còn hoạt động. |
| Accessibility | TalkBack và font scale lớn | Nút có nhãn/hành động, text và thao tác vẫn truy cập được. |

### 15.4. P0 / P1 / P2: không đánh đồng mức độ lỗi

- **P0 / release blocker:** Crash lúc mở, mất dữ liệu, token leak, lưu offline không hoạt động, update làm corrupt Room hoặc dữ liệu A/B lộ cho nhau.
- **P1 / cần sửa hoặc quyết định có cơ sở:** Nút Save bị IME che trên form factor được hỗ trợ, predictive back bỏ draft ngoài contract, WorkManager không phục hồi, accessibility flow chính không dùng được.
- **P2 / có thể xử lý theo chính sách phát hành:** Lỗi spacing nhỏ không chặn thao tác, chuỗi dịch chưa tối ưu nhưng không vi phạm chính sách/khả năng truy cập trọng yếu.

**Mức ưu tiên là chính sách dự án**, không phải bảng P0/P1/P2 do Google Play quy định. Một vấn đề tưởng P2 có thể là blocker nếu vi phạm Play policy hoặc ảnh hưởng accessibility nghiêm trọng.

## 16. Ví dụ tạo bộ kiểm tra release gate có thể tự động hóa

**Mục tiêu của đoạn code này là minh họa cách chuyển một snapshot chính sách thành test có đầu vào**, không thay việc kiểm tra Play Console ngày nộp. Cần phân biệt **chính sách ổn định trong snapshot** và **thông tin trạng thái thật chỉ có thể lấy từ account/app**.

### 16.1. Model snapshot và điều kiện theo loại submission

~~~kotlin
package com.example.offlinenotebook.release

enum class DeviceCategory {
    MOBILE, WEAR_OS, ANDROID_TV, AUTOMOTIVE, ANDROID_XR
}

enum class SubmissionType {
    NEW_APP, APP_UPDATE, EXISTING_NO_UPDATE
}

data class TargetPolicySnapshot(
    val checkedOn: String,
    val minSubmitMobile: Int = 36,
    val minVisibleMobile: Int = 35,
    val minSubmitWear: Int = 35,
    val minVisibleWear: Int = 34,
    val minSubmitTv: Int = 34,
    val minVisibleTv: Int = 33,
    val minSubmitAuto: Int = 35,
    val minVisibleAuto: Int = 32,
    val minSubmitXr: Int = 34,
    val minVisibleXr: Int = 34
)

data class PlayCandidate(
    val category: DeviceCategory,
    val submissionType: SubmissionType,
    val targetSdk: Int,
    val artifactVersionCode: Int
)

fun requiredTarget(
    candidate: PlayCandidate,
    snapshot: TargetPolicySnapshot
): Int {
    val submitting =
        candidate.submissionType != SubmissionType.EXISTING_NO_UPDATE

    return when (candidate.category) {
        DeviceCategory.MOBILE ->
            if (submitting) snapshot.minSubmitMobile
            else snapshot.minVisibleMobile
        DeviceCategory.WEAR_OS ->
            if (submitting) snapshot.minSubmitWear
            else snapshot.minVisibleWear
        DeviceCategory.ANDROID_TV ->
            if (submitting) snapshot.minSubmitTv
            else snapshot.minVisibleTv
        DeviceCategory.AUTOMOTIVE ->
            if (submitting) snapshot.minSubmitAuto
            else snapshot.minVisibleAuto
        DeviceCategory.ANDROID_XR ->
            if (submitting) snapshot.minSubmitXr
            else snapshot.minVisibleXr
    }
}

fun targetPassesSnapshot(
    candidate: PlayCandidate,
    snapshot: TargetPolicySnapshot
): Boolean =
    candidate.targetSdk >= requiredTarget(candidate, snapshot)
~~~

**Không dùng hàm targetPassesSnapshot như cổng phê duyệt Production đầy đủ**. Nó chỉ so một con số target trong snapshot giả định **checkedOn=2026-12-15**. Nó không kiểm tra Play Console warnings, tester continuity, signing, 16 KB, app content policy, device compatibility hay build artifact có đúng target như input hay không.

### 16.2. Unit test các ca quan trọng

~~~kotlin
package com.example.offlinenotebook.release

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PlayTargetPolicySnapshotTest {
    private val snapshot = TargetPolicySnapshot(
        checkedOn = "2026-12-15"
    )

    @Test
    fun mobileUpdateTarget35IsNotEnough() {
        val candidate = PlayCandidate(
            DeviceCategory.MOBILE,
            SubmissionType.APP_UPDATE,
            targetSdk = 35,
            artifactVersionCode = 108
        )
        assertFalse(targetPassesSnapshot(candidate, snapshot))
    }

    @Test
    fun mobileUpdateTarget36PassesTargetGate() {
        val candidate = PlayCandidate(
            DeviceCategory.MOBILE,
            SubmissionType.APP_UPDATE,
            targetSdk = 36,
            artifactVersionCode = 109
        )
        assertTrue(targetPassesSnapshot(candidate, snapshot))
    }

    @Test
    fun alreadyLiveMobileNotUpdatedUsesVisibilityThreshold() {
        val candidate = PlayCandidate(
            DeviceCategory.MOBILE,
            SubmissionType.EXISTING_NO_UPDATE,
            targetSdk = 35,
            artifactVersionCode = 100
        )
        assertTrue(targetPassesSnapshot(candidate, snapshot))
    }

    @Test
    fun wearOsAndTvHaveDifferentSubmissionThresholds() {
        val wear = PlayCandidate(
            DeviceCategory.WEAR_OS,
            SubmissionType.NEW_APP,
            targetSdk = 35,
            artifactVersionCode = 1
        )
        val tv = PlayCandidate(
            DeviceCategory.ANDROID_TV,
            SubmissionType.NEW_APP,
            targetSdk = 34,
            artifactVersionCode = 1
        )
        assertTrue(targetPassesSnapshot(wear, snapshot))
        assertTrue(targetPassesSnapshot(tv, snapshot))
    }
}
~~~

**Đây là unit tests cho logic đối chiếu**, không phải tests xác nhận Google đã cho phép upload. **Nếu chính sách đổi**, thay snapshot sau khi tra nguồn chính thức, lưu ngày và chứng cứ đã xem; test cũ có thể phải thay theo policy mới.

### 16.3. Gate cho điều kiện closed testers: không tự mạo nhận Play Console

~~~kotlin
package com.example.offlinenotebook.release

data class ClosedTestingFacts(
    val personalAccountCreatedAfter2023Nov13: Boolean,
    val productionAccessAlreadyGranted: Boolean,
    val continuouslyEligibleTestersAtApplication: Int,
    val continuousOptInDays: Int
)

fun meetsExampleClosedTestThreshold(
    facts: ClosedTestingFacts
): Boolean {
    if (!facts.personalAccountCreatedAfter2023Nov13) {
        // Không kết luận account được Production access:
        // chỉ nói ngưỡng riêng 12/14 không áp tại hàm này.
        return true
    }
    if (facts.productionAccessAlreadyGranted) return true
    return facts.continuouslyEligibleTestersAtApplication >= 12 &&
        facts.continuousOptInDays >= 14
}
~~~

**Những field trong ClosedTestingFacts phải lấy từ bằng chứng thực tế** của Play Console và thông tin tài khoản; việc người học điền `12` và `14` trong test không chứng minh họ đã tuyển testers. Ngay cả khi hàm trả true, vẫn cần **apply for production access** và chờ kết quả xem xét, không tự động xuất bản.

### 16.4. Bằng chứng bổ sung ngoài pure policy tests

~~~text
targetPassesSnapshot(candidate) == true
     │
     ├── Kiểm chứng AAB thật có targetSdk tương ứng
     ├── Play Console không báo lỗi target API
     ├── Nếu bị áp closed test: dashboard đủ điều kiện
     ├── Production access đã được Google cấp khi cần
     ├── Release app content / data safety / access hoàn chỉnh
     ├── Unit + Room migration + Compose + Worker pass
     ├── OS API 36/device behavior tests pass
     ├── Pre-launch report đã review, lỗi nghiêm trọng đã xử lý
     └── Reviewer ký quyết định GO cho đúng versionCode
~~~

**Không coi true của một hàm policy là “GO”**. Chính sách Google thay đổi, còn chất lượng cần một bộ bằng chứng độc lập.

## 17. Kiểm thử tự động cho app Compose, Room và WorkManager trước Play

**Mục tiêu:** Chứng minh nâng target API không làm mất một thao tác quan trọng nào của app. Không thể chỉ dùng screenshot một màn hình hoặc dựa vào việc AAB upload thành công.

### 17.1. Kiến trúc test theo tầng

~~~text
JVM unit tests
  - version / domain logic / UI state mapping
  - policy snapshot check / parse ACK / idempotency
                │
                ▼
Android instrumented tests
  - Room migration, SQLite query/transaction
  - Compose semantics / navigation / IME
                │
                ▼
Integration tests
  - WorkManager constraints, fake HTTP server
  - login/logout, offline→online, process recreation
                │
                ▼
Release AAB smoke + Play testing tracks
  - shrinker, signing, permissions, split APKs
                │
                ▼
Pre-launch report + device matrix + manual critical flows
~~~

**Tách tầng giúp định vị lỗi:** UI test không chứng minh server ACK; Room test không chứng minh Play đã nhận target API; Pre-launch report không thay kiểm tra nghiệp vụ khi mất mạng.

### 17.2. Test không mất thao tác offline khi process bị dừng

Với sổ tay offline-first, điều kiện tối thiểu:

~~~text
S0: acct-A note-42 localVersion=7, serverVersion=7, SYNCED.
S1: thiết bị offline, user sửa nội dung → localVersion=8.
S2: Room transaction commit note v8 + outbox op-42-v8 PENDING.
S3: app/Worker có thể bị dừng, network vẫn offline.
S4: app trở lại; note v8/outbox op-v8 vẫn còn.
S5: online và Worker được phép chạy.
S6: server ACK đúng op-v8, Room commit ACKED/SYNCED.
~~~

**Những bất biến bắt buộc**:

- Khi offline, nút Lưu không đợi HTTP 200 để báo **“Đã lưu trên thiết bị”**.
- Note + outbox được ghi trong **một Room transaction** theo kiến trúc đã chọn.
- Retry **cùng operationId và payload**, kể cả timeout sau server commit.
- ACK version cũ không tự đánh SYNCED cho một local edit mới hơn.
- Logout A rồi login B không làm Worker A gửi bằng token B.
- Process death không bảo đảm finally/callback chạy; outbox bền là nguồn phục hồi.

### 17.3. Kotlin unit test: điều kiện ACK theo version

~~~kotlin
package com.example.offlinenotebook.release

data class SyncSnapshot(
    val localVersion: Long,
    val serverVersion: Long,
    val pendingOperationId: String,
    val pendingClientVersion: Long
)

fun canMarkCurrentNoteSynced(
    snapshot: SyncSnapshot,
    acknowledgedOperationId: String,
    acknowledgedVersion: Long
): Boolean =
    snapshot.pendingOperationId == acknowledgedOperationId &&
        snapshot.pendingClientVersion == snapshot.localVersion &&
        acknowledgedVersion >= snapshot.pendingClientVersion
~~~

~~~kotlin
package com.example.offlinenotebook.release

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AckVersionGateTest {
    @Test
    fun matchingAckForCurrentEditCanBeApplied() {
        val snap = SyncSnapshot(
            localVersion = 8,
            serverVersion = 7,
            pendingOperationId = "op-42-v8",
            pendingClientVersion = 8
        )
        assertTrue(
            canMarkCurrentNoteSynced(snap, "op-42-v8", 8)
        )
    }

    @Test
    fun ackForOlderEditCannotMarkNewerNoteSynced() {
        val snap = SyncSnapshot(
            localVersion = 9,
            serverVersion = 7,
            pendingOperationId = "op-42-v8",
            pendingClientVersion = 8
        )
        assertFalse(
            canMarkCurrentNoteSynced(snap, "op-42-v8", 8)
        )
    }

    @Test
    fun ackForAnotherOperationIsRejected() {
        val snap = SyncSnapshot(
            localVersion = 8,
            serverVersion = 7,
            pendingOperationId = "op-42-v8",
            pendingClientVersion = 8
        )
        assertFalse(
            canMarkCurrentNoteSynced(snap, "op-other", 8)
        )
    }
}
~~~

**Lưu ý:** Đây là **pure logic check**, không phải giao thức ACK production đầy đủ. Server ACK còn cần xác thực **accountId, noteId, result/type, expectedServerVersion, response signature/authorization theo contract** và Room transaction có WHERE account/version. Unit test trên không thay thế integration test backend.

### 17.4. Room migration tests: test dữ liệu trước và sau upgrade

Khi người dùng cập nhật app từ Play, database Room **không phải database rỗng**. Một migration không an toàn có thể xóa notes hoặc outbox đang pending dù bản update đạt target API.

~~~text
Fixture database schema cũ:
  note-42 bản v8 local, chưa ACK
  outbox op-42-v8 PENDING

Upgrade app/schema:
  migration 7 → 8 (ví dụ)

Expected:
  note-42 body và accountId vẫn đúng
  outbox op-42-v8 còn PENDING
  token/session không rò giữa tài khoản
  WorkManager hoặc app startup có cơ chế reconcile
  không dùng destructive migration làm mất dữ liệu
~~~

Trong Android instrumented test, dùng **MigrationTestHelper** với Room schema đã export và migration cụ thể của dự án. Cần seed dữ liệu theo schema phiên bản cũ thật, rồi mở DB phiên bản mới và assert từng bất biến. **Đừng tạo database bằng schema mới rồi nói đã test migration**: nó không chạy đường nâng cấp từ bản live.

### 17.5. Compose UI test không chỉ assert màn hình tồn tại

Để thấy cơ chế **event + semantics testTag** trong một ví dụ độc lập, tạo Composable trình diễn trạng thái “đã lưu local”. Đây là **UI demo**, không phải implementation lưu Room của ứng dụng thật:

~~~kotlin
package com.example.offlinenotebook.release

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun LocalSaveDemo(onSave: () -> Unit) {
    var saved by remember { mutableStateOf(false) }
    Column {
        Button(
            onClick = {
                onSave()
                saved = true
            },
            modifier = Modifier.testTag("note.save")
        ) {
            Text("Lưu")
        }
        if (saved) {
            Text(
                "Đã lưu trên thiết bị",
                modifier = Modifier.testTag("note.local.saved")
            )
        }
    }
}
~~~

Kiểm thử Compose:

~~~kotlin
package com.example.offlinenotebook.release

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class ReleaseSmokeComposeTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun localSaveDemoEmitsEventAndShowsStatus() {
        var saveEvents = 0
        rule.setContent {
            MaterialTheme {
                LocalSaveDemo(
                    onSave = { saveEvents++ }
                )
            }
        }

        rule.onNodeWithTag("note.save")
            .performClick()
        rule.onNodeWithTag("note.local.saved")
            .assertIsDisplayed()

        rule.runOnIdle {
            assertEquals(1, saveEvents)
        }
    }
}
~~~

**Giới hạn chứng minh:** Test này chỉ xác minh một **Composable demo** gọi callback đúng một lần và hiển thị trạng thái theo UI state; **không chứng minh Room đã commit hoặc WorkManager đã đồng bộ**. Với app thực, thay demo bằng NotesRoute/Repository được DI bằng fake, rồi thêm Room instrumented test chứng minh **“đã lưu local” chỉ xuất hiện sau transaction thành công**. Để kiểm tra API36, thử thêm trên thiết bị Android 16 với IME và gesture navigation thật.

### 17.6. WorkManager tests và quota

Với **androidx.work:work-testing** và TestDriver/WorkerFactory thích hợp:

- Constraint CONNECTED chưa đạt → Worker không tự gửi HTTP.
- Khi điều kiện đạt → Worker đọc outbox đúng account, gửi operation chưa ACK.
- Worker xử lý 401/409/429/timeout với phân loại phù hợp.
- WorkInfo SUCCEEDED **không mặc định** có nghĩa mọi operation đã ACKED.
- Khi app bị kill giữa Room commit và enqueue, **reconciliation** tìm lại pending.
- Khi Worker A đang RUNNING, user tạo operation mới, test race với unique work KEEP/queue-drain.

**Không dựa vào WorkManager TestDriver để kết luận Doze/quota trên mọi thiết bị sẽ giống nhau**. Cần device/system tests đại diện; WorkManager là scheduler có ràng buộc, không bảo đảm chạy đúng một thời điểm.

### 17.7. Release variant tests riêng

Ứng dụng có thể pass mọi test debug nhưng fail release do:

- R8/ProGuard loại hoặc đổi tên class dùng reflection/serialization.
- SDK analytics/DI/native initialization khác trong release.
- Signing khác làm App Links hoặc SDK OAuth provider thất bại.
- Network security config release không cho HTTP cleartext dùng ở staging.
- API base URL, Firebase project, feature flag hoặc backend environment sai.
- Trình phân phối split APK từ AAB có thiếu resource/ABI hoặc native alignment lỗi.

**Phải cài và thử bản từ Play internal/closed testing track**, dùng artifact giống release candidate, không chỉ run APK debug từ Android Studio.

## 18. Ma trận 50 tình huống kiểm thử và đối chiếu Play

Mỗi ca là **độc lập**, không cộng dồn dữ liệu Room, token, tester counts hoặc target settings giữa những ca. Các giá trị ứng dụng/phiên bản là giả định học tập; khi test thực tế phải ghi evidence thuộc đúng artifact.

### 18.1. Chính sách target và loại app

| Ca | Giả định | Điều cần kết luận |
| --- | --- | --- |
| 01 | New Android mobile, targetSdk 35, nộp 15/12/2026 | **Không đạt** ngưỡng submission API 36+ theo snapshot. |
| 02 | New Android mobile, targetSdk 36 | Đạt **ngưỡng target**; chưa chứng minh đủ các cổng khác. |
| 03 | Existing mobile, không update, targetSdk 35 | Đạt ngưỡng discoverability 2026 trong giả định. |
| 04 | Existing mobile target35, gửi một update | **Update phải API 36+**, không áp ngưỡng 35. |
| 05 | Existing mobile target34, chưa update | Có rủi ro bị hạn chế với **người dùng mới trên OS mới**, không tự xóa app khỏi máy đã cài. |
| 06 | New Wear OS target35 | Đối chiếu mức nộp Wear; không áp phone API36. |
| 07 | New Android TV target34 | Đối chiếu mức nộp TV; không áp phone API36. |
| 08 | New Android Automotive OS target35 | Đối chiếu mức nộp Automotive. |
| 09 | New Android XR target34 | Đối chiếu mức nộp XR và policy riêng. |
| 10 | App nộp 15/12/2026 dựa vào extension đến 01/11/2026 | Extension đã quá ngày; phải kiểm tra Play Console nếu có quyết định đặc biệt. |

### 18.2. Account, track và điều kiện closed testing

| Ca | Giả định | Điều cần kết luận |
| --- | --- | --- |
| 11 | Personal account tạo sau 13/11/2023, 12 testers closed 14 ngày liên tục | Có thể đáp ứng ngưỡng để **apply**; không tự có Production access. |
| 12 | Nhóm account trên chỉ có 11 testers đủ 14 ngày | Chưa đạt tối thiểu 12. |
| 13 | Có 12 testers nhưng opt-in mới 13 ngày | Chưa đủ tối thiểu 14 ngày. |
| 14 | Có 20 testers, chỉ 10 người đủ điều kiện liên tục | Chưa đủ ngưỡng 12 người đủ lịch sử theo giả định. |
| 15 | Có 100 testers internal, không có closed test | Internal không thay thế closed-test requirement áp dụng. |
| 16 | Personal account cũ hơn mốc hoặc account tổ chức | Không tự áp cùng quy tắc 12/14; kiểm tra account/app requirements thực. |
| 17 | Đủ 12/14, chưa nộp đơn Production | Vẫn cần apply và kết quả xét duyệt. |
| 18 | Đã có Production access nhưng update target35 cuối 2026 | Access không miễn target API 36 submission. |
| 19 | Closed testers báo crash khi offline | Sửa, retest cùng flow trước GO; không chỉ đợi hết 14 ngày. |
| 20 | App review cần login, không có demo/reviewer access | Có nguy cơ bị từ chối/không kiểm thử được; bổ sung hướng dẫn truy cập bảo mật. |

### 18.3. Android 16 behavior, form factors và quyền

| Ca | Thiết bị / thao tác | Kết quả cần xác minh |
| --- | --- | --- |
| 21 | API36/target36, mở note editor và IME | Save/last line không bị nav bar/IME che. |
| 22 | API36/target36, predictive gesture Back | Navigation đúng; draft theo chính sách, không dùng KEYCODE_BACK legacy. |
| 23 | API36/target36, root Back về home | Không crash, task state hợp lệ. |
| 24 | API36/target36, tablet sw600dp+ | Rotate/resize, layout không ép portrait sai. |
| 25 | Foldable và multi-window | ViewModel/draft phục hồi đúng, không mất note. |
| 26 | API35/target36 | Tương thích ngược edge-to-edge/back và API guards. |
| 27 | API33+/notification denied | Room save/sync không phụ thuộc quyền notification tùy tiện. |
| 28 | SAF URI grant bị thu hồi | App xử lý lỗi và yêu cầu chọn lại, không crash/đọc dữ liệu trái phép. |
| 29 | Font scale lớn/dark mode/TalkBack | Label, contrast, focus và CTA dùng được. |
| 30 | API36 với 16 KB memory page/native dependency | Không crash do .so misalignment; xác minh với APK Analyzer. |

### 18.4. Room, WorkManager, offline và release behavior

| Ca | Setup/action | Expected |
| --- | --- | --- |
| 31 | Offline save note v8 | Note/outbox commit; UI báo đã lưu local, không đợi HTTP. |
| 32 | App process chết sau save offline | Mở lại vẫn có v8/outbox, không mất bản sửa. |
| 33 | Network online sau offline | Worker gửi đúng account/operation khi được phép chạy. |
| 34 | Server commit rồi timeout | Retry cùng operationId/payload; side effect chỉ một khi backend idempotent. |
| 35 | HTTP 401/403 | Đúng AUTH_REQUIRED/permissions; không dùng token B cho A. |
| 36 | HTTP 409/412 | Conflict/merge, không ACKED giả. |
| 37 | HTTP 429/503 | Backoff, không busy-loop hoặc xóa operation. |
| 38 | ACK v8 sau khi note local v9 | V9 vẫn PENDING; không đổi thành SYNCED. |
| 39 | WorkInfo SUCCEEDED còn outbox PENDING | UI không báo đã đồng bộ tất cả; có reconcile. |
| 40 | Room schema migration sau update từ Play | Note/outbox/session data được bảo toàn theo contract. |

### 18.5. Release artifact, Play reports và rollout

| Ca | Hành động | Evidence |
| --- | --- | --- |
| 41 | Build signed AAB release với target36 | Artifact/merged manifest target36, đúng applicationId/versionCode. |
| 42 | Install từ internal/closed track | Release variant chạy đúng, App Signing/splits/DI/network hoạt động. |
| 43 | Kiểm tra SDK native/16 KB | APK Analyzer/Play warnings và test tương thích khi cần. |
| 44 | Pre-launch report ổn nhưng flow login không được crawler vào | Manual test và reviewer access vẫn cần. |
| 45 | Pre-launch report có crash/ANR nghiêm trọng | BLOCK hoặc fix/retest, không chỉ bỏ qua vì upload pass. |
| 46 | Release có Data safety/permissions declarations sai thực tế | BLOCK policy trước khi rollout. |
| 47 | versionCode đã được upload/không hợp lệ cho update | Sửa versioning, tạo artifact mới, kiểm tra track. |
| 48 | Update rollout một phần, Android vitals tăng ANR | Tạm dừng/điều chỉnh rollout và điều tra đúng version. |
| 49 | Internal test pass, production có target requirement khác sau deadline | Recheck Play policy vào ngày production submit; không dùng kết quả cũ. |
| 50 | Tester đủ 12/14 nhưng release gây mất note offline | **NO-GO chất lượng** dù điều kiện tester có thể đạt. |

### 18.6. Chọn tầng test, không dùng một E2E cho mọi lỗi

| Tầng | Dụng cụ | Mục tiêu |
| --- | --- | --- |
| Chính sách snapshot | JUnit pure Kotlin / bảng release | Phân biệt new/update/existing, category và mốc. |
| Cấu hình build | AGP/merged manifest, APK/AAB Analyzer | target/permissions/signing/ABI/artifact. |
| Logic nghiệp vụ | JUnit/coroutines-test | ACK version, UI state mapping, retry. |
| SQLite/Room | Android instrumented Room test | Transaction, migration, cross-account isolation. |
| Compose | Compose UI test/emulator/device | Gesture Back, insets, IME, adaptive layout. |
| WorkManager | work-testing + device | Constraints, quota behavior, reconciliation. |
| HTTP/backend | Fake server/staging integration | Idempotency, auth, conflict, upload/download. |
| Play testing tracks | Internal/closed/open, feedback | Artifact phân phối, người dùng thử, chức năng thực. |
| Pre-launch report | Play Console automated crawler | Crash/ANR/performance/accessibility trong phạm vi crawler. |
| Production metrics | Android vitals/telemetry | Crash, ANR và regression theo version/device. |

**Không đánh dấu 50 ca PASS từ bảng mẫu.** Chúng là những tiêu chí **sẽ phải kiểm tra**. Mỗi dòng thực thi cần tên build, ngày, thiết bị, kết quả và link bằng chứng để reviewer ký duyệt.

## 19. Đọc Pre-launch report đúng cách

**Google Play Pre-launch report** là một lớp **kiểm thử tự động** trên thiết bị/cấu hình do Google vận hành, thường phân tích **stability, performance và accessibility** sau khi nộp bản thử nghiệm phù hợp. Nó giúp phát hiện các vấn đề mà nhóm dễ bỏ sót, nhưng **không chứng minh toàn bộ ứng dụng đã được kiểm thử nghiệp vụ**.

### 19.1. Luồng cơ bản

~~~text
Upload AAB lên testing track phù hợp
                  │
                  ▼
Play thực hiện các bước kiểm thử tự động khi áp dụng
                  │
                  ▼
Pre-launch report
   ├── Stability: crash / ANR và lỗi runtime
   ├── Performance: cảnh báo trong các kịch bản thử
   ├── Accessibility: một số vấn đề về nhãn/kích thước/contrast
   └── Screenshots / test paths / device details
                  │
                  ▼
Nhóm xem chi tiết theo đúng versionCode
                  │
         ┌────────┴────────┐
         ▼                 ▼
  Lỗi nghiêm trọng       Không thấy vấn đề
         │                 │
         ▼                 ▼
     Fix + retest       Vẫn cần manual
                       critical path tests
~~~

Theo hướng dẫn Play Console, có thể xem báo cáo ở khu vực **Test and release → Testing → Pre-launch report** và mở phần Overview/Details tùy giao diện hiện hành. Nhãn menu có thể thay đổi theo cập nhật Play Console.

Nguồn: https://support.google.com/googleplay/android-developer/answer/9842757

### 19.2. Crawler có thể không đi qua những luồng quan trọng

- **Login cần OTP/MFA** hoặc captcha có thể khiến crawler không vào được màn sổ tay.
- Nếu app yêu cầu reviewer/test login, **cần hướng dẫn/credential thử nghiệm hợp lệ theo kênh được Google cung cấp**, không đưa password vào AAB.
- Nếu chức năng chỉ xuất hiện khi offline, crawler chạy online có thể **không thử** offline→online.
- Nếu Room được seed từ tài khoản test mới, crawler có thể thấy màn rỗng thay vì danh sách dài.
- Những thao tác cần dữ liệu nhập phức tạp, attachment hoặc user action cụ thể có thể không được crawler đi qua.
- Màn sau vài ngày WorkManager retry hoặc đóng/mở process có thể không nằm trong phiên crawl.

**“Pre-launch report: no issues” không tương đương “offline sync đã được kiểm thử đầy đủ”.** Khi cần coverage, thêm **Compose UI tests, Room/Worker integration tests và manual scenario** từ ma trận mục 18.

### 19.3. App access và test account không được rò dữ liệu

Đối với app cần đăng nhập, nhóm phát hành nên chuẩn bị:

1. **Tài khoản reviewer/test riêng** không có dữ liệu người dùng thật.
2. Luồng xác thực ổn định theo hướng dẫn Google; nếu app dùng MFA, có cách truy cập hợp lệ được Play chấp nhận.
3. Fixture đủ để reviewer/crawler đến màn chính và thử thao tác, nhưng không chứa nội dung nhạy cảm.
4. Giải thích nếu chức năng bị chặn bởi region, subscription, QR, hardware hoặc backend staging.
5. Các quyền reviewer chỉ đủ để đánh giá; không cấp quyền quản trị hệ thống production.
6. Sau test, quản lý lifecycle/thu hồi credentials test theo chính sách, không xóa tài khoản khi review đang diễn ra.

**Không tạo “review mode” cố ý che tính năng vi phạm chính sách hoặc hành vi thật**. Mục tiêu là reviewer tiếp cận đúng app, không đánh lừa quy trình kiểm tra.

### 19.4. Pre-launch report nên được ghi vào biên bản như thế nào?

~~~text
Report app/versionCode: 108
Upload track: Closed testing
Report date: (Play Console ghi)
Test device / OS: (ghi đúng báo cáo)
Stability: (số crash/ANR thực)
Performance: (cảnh báo thực)
Accessibility: (cảnh báo thực)
Screenshots/flows reached: (những màn thực crawler đã xem)
Login/app access worked: YES / NO / PARTIAL
Uncovered critical flows:
  - Offline save, WorkManager retry
  - Account A→B
  - Long note / IME / predictive back
Issue links: (...)
Decision: PASS / FIX / MANUAL-TEST-REQUIRED
Reviewer: (...)
~~~

**Không ghi “0 crash” khi báo cáo chưa hoàn thành hoặc crawler không khởi động được app**. “Không có evidence” khác “test pass”.

### 19.5. Accessibility và performance là dấu hiệu để điều tra

Nếu Play phát hiện:

- **Touch target nhỏ**: sửa kích thước vùng click, không chỉ tăng icon.
- **Thiếu contentDescription**: thêm semantics phù hợp, không dùng testTag thay nhãn TalkBack.
- **Text contrast kém**: kiểm tra light/dark/high contrast và disabled states.
- **ANR khi load Room**: di chuyển IO khỏi main, đo query/index và import.
- **Jank khi danh sách dài**: LazyColumn stable key, tránh work nặng trong composition, đo Macrobenchmark/JankStats.

**Không dừng ở việc xóa một warning trong giao diện Play**: cần truy vết bug tới code, viết regression test và xác minh trên release artifact mới.

## 20. Những cổng Play Console khác mà target API không thay thế

Yêu cầu target API chỉ là **một phần** của việc chuẩn bị phát hành. Google Play còn có chính sách về nội dung, quyền truy cập, bảo mật và khai báo ứng dụng. Danh sách dưới đây là **nhóm mục cần rà soát theo tính năng thực tế**; không phải mọi mục đều bắt buộc giống nhau cho mọi app.

### 20.1. App content và khả năng reviewer tiếp cận

| Mục cần rà soát | Ví dụ liên quan sổ tay |
| --- | --- |
| **App access / sign-in details** | Reviewer có cách login vào màn note/đồng bộ. |
| **Data safety** | Khai báo trung thực loại dữ liệu thu thập/chia sẻ, mục đích, cách xử lý theo app/SDK thực. |
| **Privacy policy** | Trang chính sách truy cập được và khớp hành vi ứng dụng. |
| **Permissions / sensitive APIs** | Chỉ khai báo quyền thật cần; những quyền hạn chế phải có lý do/quy trình khai báo khi áp dụng. |
| **Content rating / target audience** | Trả lời đúng đối tượng/nội dung của ứng dụng. |
| **Ads declaration** | Phản ánh việc thực sự có quảng cáo/SDK ad, không suy từ app target. |
| **Account deletion** | Nếu app có tạo tài khoản và quy định tương ứng áp dụng, kiểm tra chức năng và khai báo theo policy. |
| **Store listing assets** | Tên/mô tả/screenshot không gây hiểu sai và thể hiện tính năng thực. |

**Một app chỉ lưu Room local vẫn cần khai báo đúng theo hành vi thật**, đặc biệt khi dùng analytics/crash SDK, backend sync, cloud accounts hoặc SDK quảng cáo. Không điền Data safety là “không thu thập” chỉ vì mã tự viết không gửi dữ liệu: phải kiểm tra SDK và network thực tế.

Nguồn: https://support.google.com/googleplay/android-developer/answer/9859455

### 20.2. Quyền rộng không cần thiết dễ trở thành blocker

Ví dụ app cho user chọn một tệp Markdown hoặc ảnh để gắn vào ghi chú:

~~~text
User chọn một ảnh/tài liệu
        │
        ▼
Photo Picker / Storage Access Framework
        │
        ▼
Content URI + grant phù hợp
        │
        ▼
Import / hiển thị / lưu metadata
~~~

Đừng yêu cầu quyền truy cập **toàn bộ ảnh/video/tệp** khi chức năng chỉ cần user chọn vài mục, nếu API picker phù hợp đáp ứng nhu cầu. Play có các chính sách/khai báo riêng cho một số quyền nhạy cảm, vì vậy phải đọc đúng policy cho permissions trong **merged manifest** và giải trình tính năng thực tế.

### 20.3. Foreground service và background location

Nếu ứng dụng chỉ đồng bộ ghi chú qua WorkManager bình thường, **không tự thêm foreground-service type hoặc background location** để tăng cơ hội chạy nền. Các quyền/tính năng này có policy và Android runtime restrictions riêng.

Với ứng dụng có recording, upload dài, location hoặc health, phải xét thêm bộ khai báo/chính sách tương ứng; **không dùng một checklist sổ tay để suy mọi app đều cần những quyền đó**.

### 20.4. SDK bên thứ ba cũng là trách nhiệm của app

Trước release:

1. Liệt kê SDK thực sự đóng gói trong AAB (analytics, auth, HTTP, image, database encryption...).
2. Kiểm tra SDK có target/API compatibility và 16 KB support khi chứa .so.
3. Kiểm tra permissions SDK merge vào Manifest.
4. Kiểm tra dữ liệu SDK gửi ra ngoài và cập nhật Data safety/privacy.
5. Xem thông báo SDK/API/Play policy trên Console.
6. Chạy release smoke test với shrinker/obfuscation.

**Không coi thư viện “phổ biến” đương nhiên là tương thích với API 36 và mọi chính sách 2026.** Chỉ artifact thực tế và test trên thiết bị mục tiêu mới cung cấp bằng chứng.

## 21. Release gate: ra quyết định GO / NO-GO có căn cứ

Sau khi kiểm thử, cần một **bảng phê duyệt bản build cụ thể**, không chỉ một danh sách việc sẽ làm. Mọi thông tin phải gắn với **applicationId + versionCode + build hash + ngày kiểm tra**.

### 21.1. Bốn trạng thái kiểm tra

| Trạng thái | Ý nghĩa |
| --- | --- |
| **PASS** | Có evidence đã kiểm tra, đúng build và điều kiện, kết quả đạt. |
| **FAIL / BLOCKED** | Đã kiểm tra và không đạt, hoặc policy/account chưa cho phép. |
| **NOT_TESTED / UNKNOWN** | Chưa có evidence; **không tự coi là PASS**. |
| **NOT_APPLICABLE** | Không áp dụng, kèm lý do và người phê duyệt (ví dụ không có .so). |

**Đối với cổng bắt buộc**, UNKNOWN cũng là **NO-GO cho đến khi được xác minh**. Không điền NOT_APPLICABLE chỉ để tránh làm test khó.

### 21.2. Biên bản minh họa

~~~text
RELEASE READINESS — EXAMPLE ONLY
As-of: 2026-12-15
App: com.example.offlinenotebook
Submission: Android mobile APP_UPDATE
Account: (đọc Play Console)
Track: Closed testing → Production
Artifact: app-release.aab
VersionCode: 108
VersionName: 1.8.0
Artifact SHA-256: (tính trong CI)

POLICY
  Policy snapshot (Play target API): API36+ | PASS nếu đã recheck
  Artifact effective targetSdk: 36         | PASS nếu được đọc từ AAB
  Production access: (actual Play status)  | UNKNOWN
  Closed testing requirement: (if applies) | UNKNOWN
  App content / Data safety declarations   | UNKNOWN
  Permissions / SDK / 16 KB compatibility  | UNKNOWN

QUALITY
  JVM unit + Room migration tests          | NOT_TESTED
  Compose API36 edge-to-edge + back        | NOT_TESTED
  Large screen/rotation/IME                | NOT_TESTED
  Offline→online/WorkManager/ACK           | NOT_TESTED
  Account A/B isolation                    | NOT_TESTED
  Release AAB installed from Play track    | NOT_TESTED
  Pre-launch report reviewed               | NOT_TESTED
  Accessibility/performance                | NOT_TESTED
  Critical defects P0                      | UNKNOWN

DECISION: NO-GO WHILE REQUIRED EVIDENCE UNKNOWN
Owner: (người phụ trách)
Recheck Date: (ngày nộp)
~~~

**Đây là ví dụ với trạng thái UNKNOWN/NOT_TESTED có chủ ý**, không phải một báo cáo đã hoàn thành. Khi thực hành, cần thay từng mục bằng bằng chứng thật; không sao chép chữ PASS từ template vào biên bản nộp.

### 21.3. Cổng blocker tối thiểu

Nên **không đẩy Production** nếu bất kỳ điều kiện nào đang xảy ra:

1. **Target API của release artifact thấp hơn yêu cầu submission** tại thời điểm nộp.
2. **Production access chưa được cấp** hoặc yêu cầu closed testing chưa đạt nếu account thuộc phạm vi.
3. Play Console báo **policy/app content blocker** chưa được giải quyết.
4. Chưa thể cài được signed AAB release từ Play track hoặc release crash khi mở.
5. Room migration làm mất note/outbox, không đọc được dữ liệu người dùng hiện có.
6. Offline save bị mất, retry trùng side effect hoặc token của tài khoản A bị dùng cho B.
7. UI API36/target36 có lỗi ngăn Save/Back/navigation/khả năng truy cập thiết yếu.
8. Có crash/ANR nghiêm trọng chưa triage và chưa có quyết định rủi ro được phê duyệt.
9. Chưa kiểm chứng SDK native 16 KB khi artifact có .so và đó là yêu cầu áp dụng.

**Không phải mọi cảnh báo minor đều là blocker tuyệt đối**, nhưng mọi **policy violation, mất dữ liệu, lộ thông tin hoặc lỗi cản trở tác vụ chính** phải được xử lý trước khi phát hành. Với P1/P2, nhóm có thể dùng một quy trình risk acceptance rõ, không xóa test thất bại để báo xanh.

### 21.4. Build khác nghĩa là bằng chứng phải được xem lại

Nếu sau khi chạy Closed Test nhóm sửa một bug và tạo AAB mới:

- **versionCode** và artifact hash thay đổi.
- Cần xác minh **target/merged manifest/signing** của artifact mới.
- Chạy lại các regression tests liên quan, smoke tests và bản phát hành mới từ Play track.
- Pre-launch report liên quan **artifact cũ** không tự chứng minh artifact mới không lỗi.
- Không suy việc upload bản mới tự động làm mất lịch sử opt-in tester; đọc lại Play Console để biết điều kiện access, đồng thời xác minh build mới thật sự đã được tester thử đúng mức cần thiết.

### 21.5. Staged rollout không thay quyết định chất lượng

Sau khi được phép phát hành và mọi gate trọng yếu PASS, staged rollout có thể **giảm số người bị ảnh hưởng ban đầu** và cho nhóm theo dõi:

- Android vitals **crash rate và ANR rate** theo version/device.
- Feedback từ những người dùng đầu tiên.
- Số ghi chú lưu local nhưng vẫn pending quá lâu.
- WorkManager failure/quota/retry và HTTP 401/409/429/5xx bất thường.
- Thời gian mở app, UI jank, memory use.
- Migration failure theo nhóm OS và version trước đó.

**Không dùng rollout nhỏ làm cớ tung bản build đã biết gây mất dữ liệu.** Nếu phát hiện hồi quy sau rollout, có thể **tạm dừng/phanh rollout hoặc phát hành bản sửa** tùy khả năng Play Console; việc dừng rollout **không tự xóa bản lỗi khỏi những thiết bị đã cập nhật**.

### 21.6. Người dùng đã cài khác người dùng mới

Một app existing bị giới hạn discoverability do target API quá cũ vẫn có những người dùng hiện tại. Khi cập nhật để đạt API mới, phải kiểm tra:

1. Update từ **các versionCode đang thực sự được người dùng sử dụng**.
2. Migration Room từ schema cũ đúng, không destructive reset.
3. Chuyển đổi permissions/navigation khi target mới.
4. Retention của outbox khi WorkManager chưa ACK lúc người dùng nâng cấp.
5. Những deep links/notifications cũ có thể mở app sau update.

**Đạt khả năng tìm kiếm trên Play chưa giải quyết nguy cơ mất dữ liệu trong quá trình nâng cấp**. Vì vậy cần cả cổng policy và cổng migration.

## 22. Sai lầm thường gặp khi đối chiếu kiểm thử và target API

### Lỗi 1 — Coi compileSdk=36 là đã đủ target API

**Sai vì:** compileSdk là API dùng biên dịch, targetSdk có thể vẫn thấp. **Sửa:** kiểm tra targetSdk trong release variant/AAB và Play Console.

### Lỗi 2 — Dùng ngưỡng discoverability API35 cho app update

**Sai vì:** Từ 31/08/2026, app mobile mới/update cần API36+, còn API35+ là ngưỡng app đã live không update giữ khả năng hiển thị. **Sửa:** phân loại submission trước.

### Lỗi 3 — Áp ngưỡng mobile API36 cho Wear/TV/XR/Automotive

**Sai vì:** Có các ngoại lệ theo form factor. **Sửa:** đối chiếu bảng category của Google thay vì đoán từ package name.

### Lỗi 4 — Cho rằng gia hạn tới 01/11/2026 vẫn còn hiệu lực sau ngày đó

**Sai vì:** Ngày 15/12/2026 đã muộn hơn mốc gia hạn công bố. **Sửa:** kiểm tra quyết định cụ thể/Policy status, không dựa vào hướng dẫn cũ.

### Lỗi 5 — Lưu một ảnh chụp policy rồi dùng cho mọi năm

**Sai vì:** Google cập nhật yêu cầu theo Android major releases. **Sửa:** ghi ngày và URL chính thức, recheck vào ngày nộp.

### Lỗi 6 — Xem target API đúng đồng nghĩa đã được Production access

**Sai vì:** Access/account testing và target policy là hai cổng độc lập. **Sửa:** đọc Dashboard/Policy status/track permissions.

### Lỗi 7 — Áp 12 testers/14 ngày cho mọi tài khoản tổ chức

**Sai vì:** Chính sách kiểm thử riêng có phạm vi tài khoản cá nhân tạo sau 13/11/2023. **Sửa:** xác định account type/creation date và quy định đang áp dụng.

### Lỗi 8 — Đếm người được mời thay cho người đã opt-in liên tục

**Sai vì:** Lời mời email không bằng tester đủ điều kiện. **Sửa:** kiểm tra closed testing eligibility thực trong Console.

### Lỗi 9 — Đếm 100 internal testers để thay closed testing

**Sai vì:** Đó là track khác; không đáp ứng quy định closed test của nhóm tài khoản liên quan. **Sửa:** chạy closed test đủ điều kiện.

### Lỗi 10 — Cho rằng đủ 12/14 thì Google tự mở Production ngay

**Sai vì:** Vẫn cần apply for production access và Google xem xét. **Sửa:** theo dõi đơn cùng điều kiện app setup.

### Lỗi 11 — Test màn hình Android 16 bằng emulator API34

**Sai vì:** Không chạy trên OS 36 nên không thấy targeted changes. **Sửa:** test target36+OS36 và các cặp tương thích ngược.

### Lỗi 12 — Giữ edge-to-edge opt-out rồi bỏ kiểm tra IME

**Sai vì:** Trên Android16/target36 cách opt-out cũ không còn hiệu lực. **Sửa:** xử lý insets, IME, gesture nav.

### Lỗi 13 — Dùng Activity.onBackPressed/KEYCODE_BACK cũ

**Sai vì:** Behavior predictive back thay đổi. **Sửa:** API navigation/back được AndroidX hỗ trợ, thử gesture thực.

### Lỗi 14 — Khóa portrait và không test tablet

**Sai vì:** Android16/target36 có thay đổi ràng buộc orientation/resizability trên sw600dp+. **Sửa:** adaptive layout và rotation/resize tests.

### Lỗi 15 — Chỉ test app mới cài, bỏ qua nâng cấp

**Sai vì:** Người dùng cũ có Room DB và outbox pending. **Sửa:** migration tests từ schema live, bảo toàn dữ liệu.

### Lỗi 16 — Coi WorkInfo.SUCCEEDED là mọi ghi chú đã đồng bộ

**Sai vì:** WorkManager báo kết quả work, không phải ACK từng operation. **Sửa:** Room outbox/server ACK mới quyết định.

### Lỗi 17 — Chạy mỗi debug APK, không thử signed release AAB

**Sai vì:** R8, signing, splits, SDK config có thể khác. **Sửa:** test build phân phối từ Play track.

### Lỗi 18 — Ghi targetSdk=36 trong tài liệu nhưng artifact target thấp hơn

**Sai vì:** Product flavor/variant/merged manifest có thể khác. **Sửa:** xác minh artifact thực tế và thông tin Play upload.

### Lỗi 19 — Dùng versionName thay versionCode

**Sai vì:** versionName là nhãn, không phải định danh cập nhật mà Play dùng quản lý release. **Sửa:** kiểm tra versionCode hợp lệ/không trùng.

### Lỗi 20 — Cho rằng Kotlin/Compose không bao giờ có native .so

**Sai vì:** SDK bên thứ ba có thể chứa native binaries. **Sửa:** APK Analyzer, 16 KB alignment/device smoke tests.

### Lỗi 21 — Coi 16 KB page size là cùng một quy định với target API

**Sai vì:** Đây là yêu cầu tương thích binary riêng, có thời điểm/policy riêng. **Sửa:** đối chiếu cả hai và mốc 01/02/2027 trong tài liệu hiện hành.

### Lỗi 22 — Pre-launch report không báo lỗi nên coi mọi luồng đã pass

**Sai vì:** Crawler có thể không login hay thử offline/WorkManager. **Sửa:** ghi coverage thực, chạy manual/instrumented tests cho luồng còn thiếu.

### Lỗi 23 — Báo Pre-launch PASS khi report chưa chạy xong

**Sai vì:** UNKNOWN/NOT_TESTED không phải PASS. **Sửa:** đợi và đọc report theo đúng versionCode hoặc ghi blocker khi chưa có evidence.

### Lỗi 24 — Không cung cấp quyền reviewer truy cập app

**Sai vì:** Google/test automation có thể không mở được màn sau login. **Sửa:** thông tin App access/test credentials đúng kênh, tránh dữ liệu production thật.

### Lỗi 25 — Tạo “review mode” làm ứng dụng hoạt động khác và che vấn đề

**Sai vì:** Dễ gây đánh lừa review và không kiểm tra tính năng người dùng thật. **Sửa:** account thử nghiệm hợp lệ, truy cập đủ nhưng an toàn.

### Lỗi 26 — Data safety chỉ phản ánh code do nhóm tự viết

**Sai vì:** Analytics, auth, crash SDK/third-party cũng có thể thu thập dữ liệu. **Sửa:** audit tất cả SDK/network và khai báo trung thực.

### Lỗi 27 — Xin quyền toàn bộ media chỉ để chọn một ảnh

**Sai vì:** Có thể tạo vấn đề permission/policy không cần thiết. **Sửa:** Photo Picker/SAF khi phù hợp và đúng chức năng.

### Lỗi 28 — Đưa secret/token vào AAB để reviewer tiện đăng nhập

**Sai vì:** Secret client có thể bị trích xuất. **Sửa:** cung cấp test account qua quy trình bảo mật, không hardcode credential.

### Lỗi 29 — Nâng target rồi không test permission denial

**Sai vì:** App có thể mất khả năng lưu/chỉnh sửa nếu người dùng từ chối notification hoặc picker. **Sửa:** test happy path và denied/revoked permission.

### Lỗi 30 — Bỏ qua Google Play policy warnings vì AAB upload thành công

**Sai vì:** Upload không bảo đảm review/production approval. **Sửa:** xem Policy status, App content và track eligibility.

### Lỗi 31 — Gán lỗi P0 là “đã chấp nhận rủi ro” không có quyết định

**Sai vì:** Mất dữ liệu/vi phạm quyền là release blocker nghiêm trọng. **Sửa:** fix, retest, audit evidence rồi GO.

### Lỗi 32 — Có thay đổi AAB nhưng vẫn dùng báo cáo test của build cũ

**Sai vì:** Code/target/permissions đã khác. **Sửa:** ký duyệt lại đúng artifact hash/version.

### Lỗi 33 — Chỉ test Android 16, bỏ thiết bị minSdk

**Sai vì:** API guards/fallback có thể lỗi trên Android cũ. **Sửa:** có ma trận cả latest và min supported.

### Lỗi 34 — Dùng “không crash” làm định nghĩa duy nhất của tương thích

**Sai vì:** Có thể bị che Save/back/IME, mất note, stale UI hoặc accessibility không hoạt động. **Sửa:** semantic assertions, migration, sync và thiết bị thực.

### Lỗi 35 — Coi staged rollout là cách sửa lỗi đã biết gây mất dữ liệu

**Sai vì:** Người dùng đã nhận bản lỗi vẫn bị ảnh hưởng, tạm dừng rollout không rollback mọi máy. **Sửa:** không phát hành P0; theo dõi và phát hành hotfix có kiểm chứng khi cần.

### Lỗi 36 — Không lưu lịch sử xác minh policy theo ngày

**Sai vì:** Sau vài tháng khó chứng minh tại sao đã chọn API/track đó. **Sửa:** lưu URL, checkedAt, app category, account applicability, artifact và người review.

### Lỗi 37 — Tin rằng một lỗi cá nhân 12/14 có thể sửa bằng thay targetSdk

**Sai vì:** Target API không ảnh hưởng số người opt-in. **Sửa:** giải quyết đúng cổng access thay vì tạo AAB liên tục.

### Lỗi 38 — Chờ tester tự báo bug nhưng không hướng dẫn luồng thử

**Sai vì:** Người thử có thể chỉ mở app rồi thoát, không thử offline/màn dài. **Sửa:** gửi kịch bản test/feedback rõ, thu kết quả thật.

### Lỗi 39 — Không test account switch khi WorkManager vẫn chạy

**Sai vì:** Ghi chú A có thể bị gửi bằng token B hoặc render trong UI B. **Sửa:** fake credential/Room integration test và device background tests.

### Lỗi 40 — Công bố “phát hành thành công” khi mới build hoặc upload

**Sai vì:** Build, upload, review, rollout và hiện diện trên Play là các bước khác nhau. **Sửa:** ghi trạng thái thực ở từng cổng, chỉ nói live khi Play thực sự phân phối.

## 23. Bài tập tình huống

**Quy tắc chung:** Mỗi bài là **một kịch bản độc lập**. Mốc đối chiếu là **15/12/2026** trừ khi bài ghi ngày khác. Mọi applicationId, versionCode, account và test results dưới đây **đều giả định**, không phải dữ liệu thực tế của người dùng. Các bài có điều kiện tester phải phân biệt **đã mời**, **đã opt-in**, **đã đủ thời gian**, **đã apply** và **Google đã cấp quyền**.

### Bài 1 — App điện thoại mới target35

Một nhóm chuẩn bị nộp **new Android mobile app** ngày 15/12/2026:

~~~text
compileSdk = 36
targetSdk = 35
minSdk = 26
versionCode = 1
Account = tổ chức
~~~

Người phụ trách tuyên bố: “compileSdk đã 36 và account tổ chức, vậy đủ target Play”. Đánh giá kết luận, đề xuất những giá trị cần sửa/đối chiếu và các bước xác minh artifact.

### Bài 2 — Existing app chưa update

Một ứng dụng điện thoại **đã live**, không nộp update trong tháng 12/2026 và đang targetSdk=35. Một đồng nghiệp nói “Từ 31/08/2026 mọi app đều phải target36, nếu không app bị xóa khỏi điện thoại người dùng”.

Hãy phân biệt **ngưỡng discoverability** với **ngưỡng submission** và tác động tới người dùng cũ/mới.

### Bài 3 — App update target35

App Android mobile đã live từ năm trước. Nhóm muốn đưa **versionCode=108** targetSdk=35 lên Production ngày 15/12/2026. Production access đã được cấp. Có được nộp bản cập nhật theo yêu cầu target 2026 không? Vì sao access được cấp không giải quyết vấn đề?

### Bài 4 — Ngoại lệ Wear OS / Android TV

Hai app **mới** nộp ngày 15/12/2026:

~~~text
App W: Wear OS, targetSdk 35.
App T: Android TV, targetSdk 34.
~~~

Với từng app, xác định ngưỡng target tối thiểu thuộc category tương ứng. Nếu cùng codebase được build thành app mobile thông thường, có thể dùng target35/34 cho bản mobile không?

### Bài 5 — Gia hạn đã qua ngày

Một nhóm có screenshot thông báo extension **đến 01/11/2026** và muốn dựa vào ảnh đó để nộp bản mobile target35 ngày **15/12/2026**. Hãy phân tích rủi ro, thông tin nào cần kiểm tra trong Play Console và kết luận nên điền ở release gate trước khi xác minh.

### Bài 6 — Personal account và 12/14

Tài khoản developer **cá nhân tạo 01/02/2025** có một app mới. Nhóm closed test đạt:

~~~text
12 testers đã opt-in liên tục 14 ngày.
Dashboard hiện đủ điều kiện để apply.
Developer chưa bấm Apply for production.
Target của AAB = 36.
~~~

Người phụ trách tuyên bố “Đã được Production access”. Điều nào trong kết luận chưa có bằng chứng? Nêu bước cần làm tiếp và dữ liệu review có thể hỏi.

### Bài 7 — Có 20 testers nhưng chỉ 10 liên tục

Personal account thuộc điều kiện mới có **20 người tham gia** closed test nhưng chỉ **10 người đủ 14 ngày liên tục**; những người còn lại chỉ tham gia 5–10 ngày. Nhóm cộng tổng 20 và đánh PASS.

Giải thích vì sao sai và cách theo dõi eligibility đúng.

### Bài 8 — Internal test thay closed test?

App có **100 người dùng Internal testing**, tất cả báo không crash. Account là cá nhân tạo sau 13/11/2023, chưa có closed test và chưa được Production access. Có thể dùng 100 internal testers để chứng minh mốc 12/14 không? Internal test vẫn có giá trị gì?

### Bài 9 — Edge-to-edge che nút Save

Sau khi targetSdk=36, màn editor trên Android 16 có nút **Lưu** bị navigation bar che khi IME mở. Trên Android 14 thì không thấy lỗi.

Hãy nêu vì sao có thể liên quan target/OS combination, cách xử lý Compose window insets và ít nhất ba trường hợp kiểm thử lại.

### Bài 10 — Predictive Back làm mất bản nháp

App target36, chạy Android16. Trước đây nhóm dựa vào xử lý `onBackPressed()` legacy để hỏi xác nhận. Giờ gesture Back thoát editor không hỏi, mất body chưa lưu.

Đề xuất API/navigation strategy tương thích và test hành vi **draft modified / unmodified / modal open**.

### Bài 11 — Large screen bị ép portrait

Một app định target36, trong Manifest khai báo portrait và resizable=false. Trên tablet Android16 có màn **sw700dp**, app vẫn bị resize/rotate gây lỗi layout.

Vì sao có thể đúng theo thay đổi Android16? Lập danh sách test cho Compose màn danh sách/chi tiết/editor và state giữ sau Activity recreation.

### Bài 12 — minSdk và targetSdk

App có **minSdk=26**, **compileSdk=36**, **targetSdk=36**. Nhóm nói “App chỉ cài được trên Android16 vì target=36”.

Giải thích ý nghĩa ba biến và cách test API mới khi chạy trên Android API 26. Có phải minSdk luôn nên đặt 36 để phù hợp Play không?

### Bài 13 — WorkManager và app bị đưa vào nền

Người dùng lưu note-42 khi offline, Room đã commit note v8/outbox op-v8. Sau khi vào Doze, WorkManager chưa chạy trong vài phút. Nhóm đánh lỗi và muốn dùng timer chạy mỗi 5 giây.

Nêu sự khác nhau giữa **kết quả lưu local**, **lịch work** và **server ACK**. Đề xuất test constraints/retry/reconcile không vi phạm chính sách nền.

### Bài 14 — APK debug pass nhưng AAB release crash

Toàn bộ smoke test debug APK đều pass. Khi cài từ Internal testing, app crash lúc parse JSON ở một màn hình, do thay đổi minification/serialization.

Hãy nêu các bước chẩn đoán build variant, mapping, release dependencies và quy trình phát hành lại. Có nên xem bản debug pass là release gate đủ?

### Bài 15 — Room migration làm mất outbox

Bản đang live có Room schema v7, note-42 localVersion=8, outbox op-v8 PENDING. App update target36 mang Room schema v8 và dùng destructive migration, làm mất cả note/outbox.

Nêu mức độ blocker, loại test bắt buộc và cách chuẩn bị fixture migration đúng. Có thể dùng rollout 1% để chấp nhận rủi ro này không?

### Bài 16 — Pre-launch report không thấy lỗi

Play Pre-launch report nói không có crash trong phần crawler đã chạy. Tuy nhiên crawler chưa login vào sổ tay, chưa test offline, chưa mở editor dài hay gesture Back.

Nhóm kết luận “100% luồng đã pass”. Hãy đánh giá và đề xuất bằng chứng test bổ sung, cùng cách ghi **UNKNOWN/NOT_TESTED**.

### Bài 17 — 16 KB page size và SDK native

AAB target36 có một thư viện **libcodec.so** do SDK bên thứ ba cung cấp. Nhóm chỉ test máy 4 KB và nói “App Kotlin nên chắc chắn tương thích 16 KB”.

Tại mốc 15/12/2026, cần đối chiếu yêu cầu tương thích nào và deadline sắp tới nào từ tài liệu Google? Hãy lập quy trình kiểm tra artifact và thử trên 16 KB device.

### Bài 18 — Data safety và app access

App dùng backend sync, crash analytics SDK và cho chọn ảnh qua SAF/Photo Picker, nhưng khai Data safety là **không có dữ liệu nào rời thiết bị**. Reviewer cũng không được cấp tài khoản test để vào màn note.

Tìm ít nhất ba vấn đề và đề xuất bước sửa an toàn trước nộp Play.

### Bài 19 — GO hay NO-GO?

Release candidate versionCode 108 có tình trạng giả định:

~~~text
App: Android mobile update, targetSdk=36.
Production access: đã được cấp.
Unit tests: PASS.
Room migration: FAIL (mất 1 outbox PENDING).
Compose API36 edge-to-edge: PASS.
Pre-launch report: chưa hoàn tất.
Data safety: đã review và khớp SDK.
Signed AAB: được tạo.
~~~

Kết luận GO/NO-GO và giải thích rõ **hai cổng** đang ngăn phát hành. Cần thêm bằng chứng gì trước khi đổi trạng thái?

### Bài 20 — Lập release plan 12 ca độc lập

Xây bảng tối thiểu **12 ca kiểm thử** cho app sổ tay offline-first target36, với các yêu cầu:

1. New/update target vs existing discoverability.
2. Tài khoản personal sau 13/11/2023 và 12/14 opt-in.
3. Closed vs internal testing.
4. Release AAB target/versionCode/merged manifest.
5. Android16 edge-to-edge/IME.
6. Predictive Back và draft.
7. Tablet sw600dp+ và resize.
8. Room migration từ bản live.
9. Offline save và process death.
10. WorkManager retry/account scope.
11. Pre-launch report/app access/policy declarations.
12. 16 KB native compatibility và rollout metrics khi áp dụng.

Mỗi ca phải có **điều kiện ban đầu**, **hành động**, **expected policy/test evidence**, **người chịu trách nhiệm** và **kết luận GO/BLOCK/RETEST**. Không cộng dồn giả định từ những bài khác để biến một case fail thành pass.

## 24. Gợi ý tự đối chiếu và đáp án

- **Bài 1:** **Chưa đạt target submission**: new mobile app ngày 15/12/2026 cần **targetSdk 36+** theo snapshot. compileSdk=36 không thay thế targetSdk; account tổ chức không miễn yêu cầu target. Nâng target (và toolchain nếu cần), kiểm tra Android16 behavior changes, xuất AAB mới, đọc target từ artifact/merged manifest và đối chiếu Play Console. minSdk=26 có thể giữ nếu app hỗ trợ được API26.

- **Bài 2:** Đối với **existing mobile không update**, ngưỡng discoverability năm 2026 là **API35+** theo chính sách đã nêu, nên target35 có thể đủ ở cổng này. **Nếu nộp update mới**, ngưỡng chuyển thành **API36+**. App cũ target quá thấp có thể bị **hạn chế hiện diện với người dùng mới trên OS cao hơn**, không có nghĩa bị tự động gỡ khỏi mọi máy đang cài.

- **Bài 3:** **Không đạt** target submission của mobile app update ở mốc bài: target35 thấp hơn API36. Production access đã được cấp chỉ giải quyết quyền truy cập track, không thay chính sách target/API compatibility. Cần nâng target, test lại và nộp AAB đạt yêu cầu.

- **Bài 4:** Wear OS new app cần **API35+**, Android TV new app cần **API34+** theo snapshot 2026. Hai mức này là **ngoại lệ form factor**, không dùng để hạ target cho app mobile thông thường, vốn cần **API36+** khi nộp mới/update.

- **Bài 5:** Extension đến **01/11/2026** đã hết trước 15/12/2026; ảnh chụp cũ không đủ chứng minh có quyền nộp target35. Kiểm tra Policy status/Notifications/các quyết định gia hạn cụ thể trong Play Console và tài liệu hiện hành; release gate nên là **BLOCKED/UNKNOWN** cho đến khi có bằng chứng hợp lệ, phương án chắc chắn là nâng lên target36+ và retest.

- **Bài 6:** Dữ kiện 12 testers opt-in liên tục 14 ngày có thể làm nhóm đủ **điều kiện nộp đơn**, nhưng **chưa apply** nên không có bằng chứng Google đã cấp production access. Cần Apply for production, trả lời về testers, mức độ tham gia, feedback, lỗi đã sửa và production readiness; đợi trạng thái xét duyệt thật trong Dashboard.

- **Bài 7:** Không phải tổng số người được mời/tham gia mà là **ít nhất 12 người opt-in liên tục trong 14 ngày** theo phạm vi quy định. Chỉ 10 đủ lịch sử nên **chưa đạt**. Dùng closed testing dashboard và trạng thái tester ngay khi apply, không tự cộng các lượt opt-in rời rạc.

- **Bài 8:** **Không thay thế được**: 100 internal testers thuộc track khác, còn tài khoản thuộc nhóm cần closed test 12/14. Internal vẫn hữu ích để phát hiện crash, thử signed Play-distributed build, kiểm tra login/offline và nhận feedback nhanh trước khi mở rộng closed test.

- **Bài 9:** Với **target36 trên Android16**, edge-to-edge opt-out cũ bị vô hiệu; màn editor cần tính **systemBars/IME insets** đúng, không cộng padding trùng. Test **gesture navigation**, **3-button navigation**, **IME open**, **font scale lớn**, **landscape/cutout** và scroll tới cuối. Nút Save còn chạm được; không báo đã lưu trước Room commit.

- **Bài 10:** Dùng **AndroidX/Compose BackHandler và Navigation API hiện hành**, hoặc API hỗ trợ predictive gesture nếu animation tùy chỉnh. Khi draft modified, hiển thị xác nhận hoặc autosave theo contract; draft unmodified cho Back bình thường; khi modal mở, Back đóng modal trước. Không dựa vào KEYCODE_BACK legacy hoặc một override onBackPressed cũ trên API36.

- **Bài 11:** Android16/target36 có thể **bỏ qua giới hạn orientation/resizability trên sw600dp+**, nên manifest portrait không phải bằng chứng màn sẽ luôn portrait. Test tablet sw700dp, split-screen, resize, foldable, portrait/landscape, font scale, editor long note, lưu draft qua recreation; chọn layout theo window constraints và bảo vệ state.

- **Bài 12:** minSdk=26 cho phép thiết kế hỗ trợ API26+, compileSdk=36 là API dùng biên dịch, targetSdk=36 là mức target behavior/policy. Không phải chỉ cài trên Android16. Trên Android26 phải dùng API guards/fallback cho API mới và chạy test thích hợp; **không tăng minSdk lên 36 chỉ để qua Play** nếu sản phẩm cần hỗ trợ thiết bị cũ.

- **Bài 13:** Room commit là **đã lưu local**, WorkManager là **được lập lịch theo constraints/quota**, server ACK mới là **đã đồng bộ**. Doze có thể trì hoãn hợp lệ; không dùng vòng timer 5 giây gây hao pin và không bền. Test work-testing/TestDriver cho constraints, Room outbox tồn tại sau process death, retry cùng ID và device test scheduling thực.

- **Bài 14:** Debug và release có thể khác **R8/minify, signing, resource shrinking, DI, API base URL, manifest, dependencies**. Lấy crash log và mapping release, kiểm tra serializer keep rules, cài AAB mới từ internal track, test lại. Debug pass **không đủ** để xác nhận artifact release.

- **Bài 15:** Mất outbox/notes sau migration là **P0 / NO-GO**. Seed database **theo schema v7 thật** với note v8 và op-v8 PENDING, chạy migration 7→8 và assert account, body, version, operationId, state đều giữ. Không dùng destructive migration và không chấp nhận rủi ro mất dữ liệu bằng rollout 1%.

- **Bài 16:** “Crawler không tìm ra crash” **không chứng minh 100% coverage** nếu chưa login. Ghi báo cáo với **flows reached**, những phần **NOT_TESTED**; thêm reviewer access, Compose/instrumented tests cho editor/offline, WorkManager API tests, manual predictive Back/IME và kiểm tra release AAB trên thiết bị Android16.

- **Bài 17:** 16 KB memory page size là **cổng tương thích binary riêng**, cần kiểm tra .so ngay cả khi app chủ yếu Kotlin. Tài liệu Android tại mốc bài ghi **01/02/2027** là deadline sắp tới cho những bản cập nhật không hỗ trợ 16 KB theo yêu cầu nêu; recheck trước release. Dùng APK Analyzer xem lib/ELF alignment, cập nhật SDK/NDK nếu cần, thử trên **thiết bị/emulator page size 16 KB** và so cảnh báo Play Console.

- **Bài 18:** App đang sync dữ liệu lên backend và crash SDK có thể gửi telemetry, nên Data safety “không dữ liệu rời máy” có nguy cơ sai. Cần audit requests/SDK, cập nhật khai báo/Privacy policy trung thực, dùng SAF/Photo Picker với quyền tối thiểu; cấp reviewer test account hợp lệ qua App access, không hardcode token hoặc đưa ghi chú thật vào tài khoản.

- **Bài 19:** **NO-GO**. Room migration FAIL làm mất một outbox pending là blocker mất dữ liệu; Pre-launch report còn **NOT_TESTED/UNKNOWN** chưa thể coi pass. Cần sửa migration, chạy lại Room update tests trên DB cũ, smoke/retest AAB mới; kiểm tra Pre-launch report phù hợp, review artifact hash/versionCode, sau đó mới cân nhắc GO. Target36 và access granted không triệt tiêu hai vấn đề này.

- **Bài 20:** Chọn ít nhất 12 ca **độc lập** trong ma trận mục 18, thêm cột owner và state. Mỗi ca nêu rõ **policy evidence** (Play Console/official guide) hay **technical evidence** (artifact target, Room migration, Compose UI, WorkInfo, Pre-launch report). Nếu account applicability hoặc test coverage còn thiếu, đánh **UNKNOWN/RETEST**, không tự chuyển PASS. Nếu Room mất dữ liệu, đánh **BLOCK** bất kể các cổng khác đã pass.

### 24.1. Cách chấm một bài ra quyết định phát hành

| Thành phần | Đạt khi |
| --- | --- |
| Thời điểm | Có ngày chính sách được kiểm tra và ngày dự kiến nộp. |
| Đúng app category | Không trộn mobile/Wear/TV/Automotive/XR. |
| Đúng submission type | Phân biệt new/update/existing not updating. |
| Đúng account scope | Chỉ áp 12/14 khi tài khoản thuộc nhóm phải áp; đọc trạng thái thật. |
| Bằng chứng target | Đọc target của AAB/merged manifest, không chỉ Gradle dự kiến. |
| Bằng chứng test | Đúng build, thiết bị, OS, regression cases và kết quả thực. |
| Play evidence | Pre-launch report, app content, warnings, production access. |
| Kết luận | GO/NO-GO/RETEST có nguyên nhân và người chịu trách nhiệm. |

**Mục tiêu của bài không phải học thuộc duy nhất “36 và 12/14”**. Người học cần chứng minh **lúc nào quy định áp dụng**, **cho loại ứng dụng/tài khoản nào**, và **tại sao đủ điều kiện upload vẫn chưa đủ để phát hành an toàn**.

## 25. Checklist đối chiếu trước khi nộp Google Play

### 25.1. Chính sách và ngày phát hành

- [ ] Ghi **ngày kiểm tra chính sách** và **ngày dự kiến nộp**.
- [ ] Đối chiếu trang chính thức target API của Google Play ngay trước upload.
- [ ] Xác định **app new / app update / existing no update**.
- [ ] Xác định **Android mobile / Wear OS / TV / Automotive / XR**.
- [ ] Với **mobile new/update tại mốc 15/12/2026**, yêu cầu target **API 36+**.
- [ ] Với app mobile live không cập nhật, không nhầm ngưỡng discoverability **API 35+** thành ngưỡng nộp update.
- [ ] Không dựa vào extension 01/11/2026 đã quá hạn trừ khi có quyết định cụ thể đang áp dụng được xác minh.
- [ ] Nếu chính sách thay đổi, cập nhật bảng snapshot và kiểm thử logic đối chiếu.
- [ ] Đọc cảnh báo **Policy status**, Dashboard và thông báo của app trên Play Console.
- [ ] Không tự tuyên bố có ngoại lệ private app khi chưa xác minh điều kiện.

### 25.2. Tài khoản và testing tracks

- [ ] Xác minh **account type** và ngày tạo tài khoản.
- [ ] Nếu personal developer account tạo sau **13/11/2023**, xem điều kiện closed test của Google hiện hành.
- [ ] Kiểm tra **ít nhất 12 testers opt-in liên tục tối thiểu 14 ngày** khi quy định áp dụng.
- [ ] Không đếm lời mời, số tải APK hoặc internal testers thay cho opt-in closed testers đủ điều kiện.
- [ ] Xác minh số người/thời gian đạt yêu cầu **ngay trong Play Console** tại lúc nộp đơn.
- [ ] Nếu cần, đã **Apply for production access** với mô tả feedback và quá trình thử nghiệm trung thực.
- [ ] Không nhầm trạng thái **eligible to apply** với **approved production access**.
- [ ] Có kế hoạch **Internal → Closed → (Open nếu phù hợp) → Production** theo account/ứng dụng.
- [ ] Tester được hướng dẫn kịch bản offline/online, login/logout, long note, IME, Android 16/Back.
- [ ] Feedback/crash được ghi theo build/version và xử lý/retest có bằng chứng.

### 25.3. Build artifact và signing

- [ ] Dùng Android Gradle Plugin/Kotlin/Compose/SDK tương thích với build target.
- [ ] **compileSdk/targetSdk/minSdk** được hiểu và cấu hình đúng từng vai trò.
- [ ] Chỉ xác nhận compliance sau khi đọc **target thực trong signed release AAB/merged manifest**.
- [ ] Đúng applicationId/namespace/flavor/build type cho app sẽ phát hành.
- [ ] versionCode hợp lệ và không vô tình reuse artifact trước.
- [ ] versionName/release notes phản ánh tính năng thực.
- [ ] Đã kiểm tra signing/Play App Signing và quy trình quản lý upload key.
- [ ] Không hardcode token, signing key hoặc backend secret trong AAB/source.
- [ ] Kiểm tra permissions, exported components, network security config và SDK manifest merge.
- [ ] Đã smoke test **signed AAB release được phân phối qua Play testing track**, không chỉ debug APK.
- [ ] R8/minification/resource shrinking và serialization/DI hoạt động trên bản release.
- [ ] Đã kiểm tra khả năng AAB/splits chứa các native .so/ABIs cần hỗ trợ.
- [ ] Khi có native dependency, đã xem **16 KB page-size compatibility** và yêu cầu 2027 trong nguồn hiện hành.

### 25.4. Android 16 behavior và UI

- [ ] Test **target36 + OS API36** trên thiết bị/emulator phù hợp.
- [ ] Test tương thích ngược ở **Android 15/14/minSdk** theo đối tượng người dùng.
- [ ] Edge-to-edge xử lý status bar, navigation bar, gesture area, cutout và IME.
- [ ] Nút Save, bottom navigation và item cuối của LazyColumn không bị system bars che.
- [ ] Predictive Back hoạt động, không dựa vào KEYCODE_BACK legacy.
- [ ] Draft chưa lưu được xử lý đúng khi Back, rotation hoặc window resizing.
- [ ] Tablet/foldable **sw600dp+** hoạt động khi orientation/resize constraints bị bỏ qua.
- [ ] Adaptive layout chọn theo **window width/posture**, không chỉ nhãn thiết bị.
- [ ] Đã kiểm tra landscape, split-screen, font scale lớn, dark mode và TalkBack.
- [ ] Button/contentDescription/semantics không bị lỗi accessibilty ở màn trọng yếu.
- [ ] Notification permission denied không làm mất tính năng ghi chú local.
- [ ] SAF/Photo Picker/URI grant/revocation và deep link được kiểm thử theo API phù hợp.
- [ ] Không thêm foreground-service/exact alarm chỉ để tránh giới hạn nền.

### 25.5. Kotlin, Room và WorkManager

- [ ] Unit tests cho ViewModel/StateFlow/domain logic pass.
- [ ] Compose UI tests cho Empty/List/Long note/nút Lưu/Back pass.
- [ ] Room transaction và **migration từ schema đã live** có test giữ note/outbox.
- [ ] Không dùng destructive migration làm mất ghi chú thật hoặc thao tác pending.
- [ ] Offline save hoàn tất sau Room commit, không đợi network.
- [ ] Room outbox chứa operationId/payload snapshot bền.
- [ ] WorkManager xử lý constraints/quota/retry phù hợp Android mới.
- [ ] Retry timeout sau server commit **không tạo operationId mới**.
- [ ] HTTP 401/403/409/429/5xx được phân loại đúng; không retry vô hạn.
- [ ] ACK cũ không đánh SYNCED cho một edit mới hơn.
- [ ] WorkInfo.SUCCEEDED không được xem là ACK mọi outbox operations.
- [ ] Có reconcile khi process death xảy ra giữa Room commit và enqueue.
- [ ] Credential/token và Room query theo account, test chuyển A→B.
- [ ] Không ghi token, nội dung note thật hoặc PII vào Logcat/Test Lab/screenshot.

### 25.6. Play review và hồ sơ nội dung

- [ ] App access/reviewer login instructions đủ để kiểm tra tính năng thật.
- [ ] Test account không mang dữ liệu production thật và không làm lộ token.
- [ ] Data safety được đối chiếu với network thực và SDK third-party.
- [ ] Privacy policy công khai và phản ánh hoạt động dữ liệu đúng.
- [ ] Permissions/foreground-service declarations được xem theo tính năng thực tế.
- [ ] Content rating/target audience/ads/account deletion được khai báo khi áp dụng.
- [ ] Store listing/screenshot không gây hiểu sai hoặc dùng dữ liệu nhạy cảm.
- [ ] Play Console không còn cảnh báo blocker chưa giải quyết.
- [ ] Pre-launch report tương ứng **versionCode/AAB hiện tại** đã được xem và triage.
- [ ] Biết rõ những màn **crawler không vào được**, đã có manual/automation test bổ sung.
- [ ] Không coi **report chưa chạy** hoặc **không có coverage** là PASS.

### 25.7. Quyết định release và hậu phát hành

- [ ] Mỗi cổng bắt buộc ghi rõ **PASS / FAIL / UNKNOWN / N/A có lý do**.
- [ ] Có owner, ngày, artifact hash, link evidence và reviewer ký.
- [ ] Các P0 về crash, mất dữ liệu, quyền tài khoản và policy đã được sửa/test lại.
- [ ] Sau khi thay AAB/versionCode, các kiểm chứng tương ứng được chạy lại.
- [ ] Có staged rollout và kế hoạch giám sát version/device group.
- [ ] Có kịch bản tạm dừng rollout/phát hành bản sửa khi crash/ANR tăng.
- [ ] Có số đo **Android vitals, pending outbox age, WorkManager failures, p95 startup/jank** phù hợp.
- [ ] Không tuyên bố “đã phát hành” khi mới build/upload hoặc còn chờ Google review.
- [ ] Không nhầm việc dừng rollout với rollback mọi thiết bị đã cài.
- [ ] Có thời điểm recheck Play policy khi release bị trì hoãn qua một kỳ deadline mới.

**Checklist này là công cụ quản trị rủi ro, không phải cách tự cấp quyền phát hành.** Khi một mục cần quyền truy cập Play Console, chỉ account owner/reviewer có quyền mới xác minh được trạng thái thật. Các mục kỹ thuật phải được chạy trên đúng source/build/artifact.

## 26. Tài liệu chính thức cần kiểm tra lại trước release

**Quy tắc tham khảo:** Ưu tiên trang Google/Android gốc; khi chính sách thay đổi, bản hiện hành ở nguồn và **tình trạng thực trong Play Console** có giá trị cao hơn con số trong tài liệu học. Mốc kiểm chứng của bài: **15/12/2026**.

### 26.1. Target API và yêu cầu tài khoản

- **Google Play — Target API level requirements:** https://support.google.com/googleplay/android-developer/answer/11926878
- **Android Developers — Meet Google Play's target API requirement:** https://developer.android.com/google/play/requirements/target-sdk
- **Google Play — Target API policy summary:** https://support.google.com/googleplay/android-developer/answer/16561298
- **Google Play — App testing requirements for new personal developer accounts:** https://support.google.com/googleplay/android-developer/answer/14151465
- **Google Play — Set up internal, closed, or open testing:** https://support.google.com/googleplay/android-developer/answer/9845334
- **Google Play — Prepare and roll out a release:** https://support.google.com/googleplay/android-developer/answer/9859348

### 26.2. Android 16/API36 compatibility

- **Target-specific changes for Android 16/API36:** https://developer.android.com/about/versions/16/behavior-changes-16
- **Behavior changes affecting all apps on Android 16:** https://developer.android.com/about/versions/16/behavior-changes-all
- **Android 16 features/change list:** https://developer.android.com/about/versions/16/summary
- **Support 16 KB page sizes:** https://developer.android.com/guide/practices/page-sizes
- **Jetpack Compose window insets:** https://developer.android.com/develop/ui/compose/system/insets
- **Predictive Back:** https://developer.android.com/guide/navigation/custom-back/predictive-back-gesture
- **Adaptive layouts in Compose:** https://developer.android.com/develop/ui/compose/layouts/adaptive

### 26.3. Kiểm thử và Play review

- **Google Play — Use a pre-launch report:** https://support.google.com/googleplay/android-developer/answer/9842757
- **Google Play — Prepare app for review:** https://support.google.com/googleplay/android-developer/answer/9859455
- **Android testing fundamentals:** https://developer.android.com/training/testing/fundamentals
- **Test Compose UI:** https://developer.android.com/develop/ui/compose/testing
- **Room and migration testing:** https://developer.android.com/training/data-storage/room/testing-db
- **WorkManager:** https://developer.android.com/topic/libraries/architecture/workmanager
- **WorkManager testing:** https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing
- **Android Macrobenchmark:** https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview
- **Android app bundles:** https://developer.android.com/guide/app-bundle
- **Google Play Console:** https://play.google.com/console/

**Giới hạn nguồn và thời gian:** Thông tin target **API36/35** và closed test **12/14** có phạm vi rõ theo tài liệu đang áp dụng ở ngày 15/12/2026. Mốc **16 KB 01/02/2027** là thông tin về một thời điểm tương lai tại ngày soạn; không tự kéo ngưỡng này về trước. Google có thể bổ sung hoặc thay đổi chính sách; cần xác minh lại khi nộp một phiên bản vào một ngày khác.

**Giới hạn triển khai code:** Các đoạn Kotlin/Gradle/SQL là mã minh họa để học cách xây release gate và test; không phải toàn bộ dự án Android có sẵn dependency/manifest/DI/Room schema. Tên package, applicationId, versionCode, target policy snapshot và dữ liệu tester chỉ là ví dụ. Để chạy cần đặt code vào source sets phù hợp, cấu hình Android Gradle Plugin, Compose, AndroidX Test, JUnit4, Room compiler/WorkManager và thiết bị tương thích.

**Không tuyên bố đã chạy toolchain:** Nội dung trình bày quy trình và mẫu kiểm thử; chưa thực hiện Gradle build, upload AAB, đăng nhập Play Console, chạy Test Lab, đo pin hoặc xin Production access cho một app thực tế. Những hoạt động đó cần có dự án và quyền truy cập cụ thể ở vòng thực hành/kiểm chứng tiếp theo.

## 27. Ghi nhớ

**Đối chiếu phát hành Google Play luôn có hai câu hỏi riêng:** **“App này có đủ điều kiện nộp theo chính sách ngày hiện tại không?”** và **“Bản AAB chính xác định nộp có đủ chất lượng, tương thích và an toàn dữ liệu không?”**. Tại mốc **15/12/2026**, app Android mobile mới hoặc bản update phải target **API 36+**, còn ngưỡng discoverability của app cũ không update là **API 35+**. Wear OS, Android TV, Automotive và XR có ngoại lệ theo loại thiết bị.

**Không áp sai yêu cầu 12 người/14 ngày:** Chính sách closed testing tối thiểu này dành cho **một nhóm tài khoản cá nhân tạo sau 13/11/2023**; đủ điều kiện tester chỉ cho phép **apply for production access**, không thay review/approval, không bù target API thấp và không chứng minh app không mất dữ liệu.

**Khi nâng target API, hãy test hành vi thực**: Edge-to-edge và IME, predictive back, large screen/resize, permissions, Room migration, WorkManager khi offline/Doze, account switching và phát hành từ AAB release thật. Kết hợp unit tests, Compose UI tests, Room/Worker integration, Pre-launch report và tester feedback để tìm lỗi mà một nguồn đơn lẻ không thấy.

**Quyết định cuối cùng phải theo bằng chứng** gắn với ngày, applicationId, versionCode, artifact hash, target SDK, account/track eligibility, kết quả test và người phê duyệt. Nếu policy chưa đủ, production access chưa được cấp, test chưa hoàn thành hoặc còn P0 về mất dữ liệu, **không được đánh GO**. Đó là cách đưa ứng dụng Android bằng Kotlin và Jetpack Compose lên Google Play một cách có kiểm soát, có thể lặp lại và bảo vệ người dùng đang có dữ liệu ngoại tuyến.
