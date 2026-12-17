# Phân biệt ứng dụng, tiến trình, phiên sử dụng và tác vụ

Khi phát triển ứng dụng Android hoặc iOS, bốn câu nói sau có thể cùng đúng:

- Ứng dụng vẫn **được cài đặt** dù chưa có mã nào đang chạy.
- **Tiến trình** của ứng dụng đã bị hệ điều hành kết thúc để thu hồi bộ nhớ.
- Người dùng vẫn có thể **tiếp tục phiên làm việc** đang soạn dở khi mở ứng dụng lại.
- Một **tác vụ đồng bộ** đã được xếp lịch có thể được thực hiện sau đó, nếu được thiết kế với cơ chế nền phù hợp.

Để hiểu vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và xử lý nền, cần xác định rõ đối tượng nào tồn tại ở cấp sản phẩm, hệ điều hành, trải nghiệm người dùng và đơn vị công việc.

## 1. Bốn khái niệm ở bốn cấp độ

| Khái niệm | Câu hỏi nó trả lời | Bản chất | Vòng đời điển hình |
| --- | --- | --- | --- |
| **Ứng dụng (application/app)** | “Sản phẩm nào được cài và có thể mở?” | Gói phần mềm, tài nguyên, dữ liệu và danh tính ứng dụng trên thiết bị. | Từ lúc cài đặt đến khi gỡ cài đặt; nhiều lần chạy có thể diễn ra trong khoảng này. |
| **Tiến trình (process)** | “Thực thể hệ điều hành nào đang thực thi mã?” | Không gian địa chỉ, bộ nhớ, luồng thực thi và tài nguyên được hệ điều hành quản lý. | Được tạo khi cần chạy thành phần của ứng dụng; có thể kết thúc bất cứ lúc nào theo chính sách hệ điều hành. |
| **Phiên sử dụng (session)** | “Một đợt tương tác hoặc trạng thái nghiệp vụ liên tục được tính như thế nào?” | Ranh giới logic do sản phẩm, máy chủ hoặc công cụ phân tích quy định. | Bắt đầu/kết thúc theo quy tắc như mở màn hình, đăng nhập, hoàn thành quy trình hoặc không hoạt động quá lâu. |
| **Tác vụ/công việc (work/job)** | “Việc cụ thể nào cần được hoàn thành?” | Đơn vị thực thi có đầu vào, điều kiện chạy, kết quả, lỗi và chính sách thử lại. | Từ khi tạo/đặt lịch đến khi thành công, thất bại hoặc bị hủy; có thể dài hơn một tiến trình. |

**Không có quan hệ một-một cố định.** Một ứng dụng có thể có nhiều tiến trình, nhiều phiên và nhiều tác vụ. Một tiến trình có thể phục vụ nhiều màn hình hoặc phiên; một phiên có thể kéo dài qua nhiều lần tạo tiến trình; một tác vụ có thể bắt đầu trong phiên này nhưng hoàn thành khi không còn ai mở ứng dụng.

> **Chú ý về thuật ngữ “task”:** Trên **Android**, `Task` viết hoa trong tài liệu quản lý giao diện còn mang nghĩa **một nhóm `Activity` và ngăn xếp Back**. Đây là khái niệm khác với tác vụ đồng bộ, tải tệp hoặc công việc nền trong `WorkManager`. Trên **iOS**, `BGTask` lại chỉ một loại công việc nền được hệ thống điều phối. Phải nhìn vào ngữ cảnh trước khi dịch “task” thành “tác vụ”.

## 2. Ứng dụng: danh tính và dữ liệu tồn tại lâu hơn một lần chạy

Ứng dụng là đơn vị mà người dùng nhận diện, cài đặt, cập nhật và gỡ cài đặt. Trên Android, nó thường gắn với gói ứng dụng (`applicationId`/package); trên iOS gắn với bundle identifier và cấu hình quyền tương ứng. Mã, tài nguyên và vùng lưu trữ được hệ điều hành quản lý theo danh tính ứng dụng.

Ba tình huống cho thấy **ứng dụng không đồng nghĩa với tiến trình**:

1. Vừa cài xong ứng dụng ghi chú: ứng dụng tồn tại, nhưng có thể chưa có tiến trình nào của nó.
2. Mở ứng dụng: hệ điều hành tạo tiến trình và khởi tạo các thành phần cần thiết.
3. Chuyển sang ứng dụng khác: tiến trình có thể còn trong bộ nhớ, bị tạm dừng hoặc bị thu hồi; gói ứng dụng và dữ liệu đã lưu vẫn tồn tại.

Việc người dùng đóng một màn hình, đưa ứng dụng xuống nền hoặc hệ điều hành kết thúc tiến trình **không có nghĩa ứng dụng bị gỡ cài đặt**. Ngược lại, xóa dữ liệu ứng dụng hoặc gỡ cài đặt có thể làm mất các dữ liệu cục bộ tùy nền tảng và chính sách sao lưu.

Cần phân biệt **cấu hình ứng dụng** (quyền đã cấp, cài đặt), **dữ liệu người dùng** (bản nháp, danh sách ghi chú) và **bộ nhớ đang chạy** (biến, đối tượng, cache RAM). Chỉ loại cuối cùng mặc nhiên phụ thuộc vào tuổi thọ của tiến trình.

## 3. Tiến trình: nơi mã chạy, không phải thời gian người dùng dùng app

### 3.1. Tiến trình khác luồng và khác màn hình

Một **process** có không gian bộ nhớ và ít nhất một **thread**; trong process có thể có nhiều thread hoặc coroutine/task bất đồng bộ. Một màn hình (`Activity`, `Fragment`, `UIViewController` hay giao diện SwiftUI) là thành phần UI, không phải tiến trình độc lập.

- **Android:** theo mặc định, các thành phần của một ứng dụng dùng chung tiến trình và main thread; cấu hình `android:process` có thể đặt một số thành phần vào tiến trình khác. Thư viện đa tiến trình và dịch vụ riêng cần xử lý ranh giới bộ nhớ/IPC.
- **iOS:** vòng đời process và vòng đời giao diện có thể tách rời. Trong ứng dụng hỗ trợ nhiều cửa sổ, các `UIScene` có vòng đời độc lập trong cùng app process; app extension có thể chạy ở process riêng.

Không thể suy ra “mỗi màn hình là một tiến trình” hay “mỗi ứng dụng luôn chỉ có đúng một tiến trình”.

### 3.2. Tại sao tiến trình có thể biến mất?

Thiết bị có giới hạn RAM, pin và thời gian chạy nền. Android cân nhắc mức độ quan trọng của process dựa trên thành phần đang phục vụ người dùng; iOS cũng có thể chuyển ứng dụng xuống nền, đình chỉ hoặc chấm dứt process. Hành vi thực tế còn phụ thuộc phiên bản hệ điều hành, trạng thái thiết bị và quyền/cơ chế nền đang sử dụng.

**Không được giả định có callback “trước khi process chết” để kịp lưu dữ liệu.** Ví dụ, `onDestroy()` của Android `Activity` không phải lời hứa sẽ chạy khi hệ thống kết thúc toàn bộ tiến trình. Dữ liệu nghiệp vụ quan trọng cần được ghi sớm và có thể phục hồi ở lần khởi chạy tiếp theo.

Khi ứng dụng được mở lại, process mới có thể có PID mới và bộ nhớ khởi tạo lại. Các biến `static`, singleton, bộ đệm RAM, đối tượng `ViewModel` hay coroutine còn chạy trong process cũ không tự sống lại. **Process recreation** khác với **đổi cấu hình UI** (ví dụ xoay màn hình): trong trường hợp đổi cấu hình, Android thường tạo lại `Activity` nhưng process có thể vẫn giữ nguyên.

### 3.3. Trạng thái nhìn thấy không chứng minh tiến trình còn sống

Giao diện hiện lên gần giống lúc trước có thể do:

- Android giữ ngăn xếp `Activity` khi đưa task xuống nền.
- Cơ chế lưu state và khôi phục giao diện tái tạo vị trí, bộ lọc hoặc nội dung nhập.
- Ứng dụng đọc lại bản nháp từ cơ sở dữ liệu cục bộ hoặc máy chủ.

Vì thế “quay lại đúng màn hình cũ” **không đủ** để kết luận process chưa từng bị kết thúc.

## 4. Phiên sử dụng: phải định nghĩa theo mục tiêu đo lường

“Phiên” không có một định nghĩa duy nhất do Android/iOS áp đặt. Hãy ghi rõ **loại phiên**, **điểm bắt đầu**, **điểm kết thúc** và **dữ liệu cần giữ**.

| Loại phiên | Ví dụ | Cách kết thúc phù hợp | Có nhất thiết kết thúc khi process chết? |
| --- | --- | --- | --- |
| **Phiên tương tác (engagement/analytics)** | Một đợt người dùng mở app và thao tác. | Theo quy tắc sản phẩm, chẳng hạn rời app quá một khoảng không hoạt động đã định nghĩa. | Không; tiêu chuẩn phân tích có thể nối các lần mở lại. |
| **Phiên xác thực (authentication)** | Người dùng đăng nhập để truy cập API. | Đăng xuất, hết hạn/thu hồi thông tin xác thực, hoặc chính sách bảo mật. | Không; token/phiên phía máy chủ có vòng đời riêng. |
| **Phiên nghiệp vụ (workflow)** | Một lượt đặt vé, điền biểu mẫu hoặc học bài. | Hoàn tất, hủy, hết hạn nghiệp vụ. | Không; bản nháp/tiến độ có thể được khôi phục. |
| **Phiên giao diện (UI/scene)** | Một cửa sổ chỉnh sửa tài liệu. | Khi cửa sổ/scene bị đóng theo cơ chế nền tảng. | Phụ thuộc khả năng khôi phục; không đồng nhất với phiên xác thực. |

Ví dụ, người dùng mở app học tập, đăng nhập rồi làm bài kiểm tra:

- **Phiên xác thực** có thể kéo dài qua nhiều ngày nếu chính sách cho phép.
- **Phiên làm bài** kết thúc khi nộp bài hoặc hết thời hạn, dù người dùng đã chuyển qua app khác nhiều lần.
- **Phiên tương tác** để phân tích sản phẩm có thể tách thành nhiều đợt, tùy quy tắc đo.
- **Process** có thể bị tạo lại trong lúc phiên làm bài vẫn hợp lệ.

Không nên dùng PID, `Activity` instance, thời điểm `onCreate` hoặc thời điểm `sceneDidBecomeActive` làm định danh phiên nghiệp vụ. Hãy sử dụng định danh rõ nghĩa, ví dụ `examAttemptId`, lưu tại nơi thích hợp và kiểm tra với máy chủ nếu có giới hạn thời gian/quyền truy cập.

**Một trường hợp đặc biệt trên iOS:** tên lớp `UISceneSession` là định danh/quản lý một phiên *scene UI*, không tự động là phiên đăng nhập hay phiên analytics. Tương tự, “background `URLSession`” là **phiên truyền tải mạng** của Foundation, không phải phiên người dùng.

## 5. Tác vụ: việc cần làm và điều kiện để hoàn thành

Một tác vụ kỹ thuật có thể là đọc database, mã hóa ảnh, gửi bản nháp lên server, đồng bộ dữ liệu hoặc tải tệp. Mỗi tác vụ nên trả lời được:

1. **Đầu vào và định danh:** đang đồng bộ bản nháp nào, tải tệp nào?
2. **Điều kiện chạy:** cần mạng, đăng nhập, đủ pin hoặc người dùng đang tương tác không?
3. **Khi bị gián đoạn:** có thể hủy, phải khôi phục hay cần xếp lịch lại?
4. **Khi chạy lại:** làm sao tránh tạo hai đơn hàng hoặc gửi trùng dữ liệu?
5. **Kết quả:** lưu trạng thái hoàn tất/lỗi ở đâu để UI đọc lại được?

### 5.1. Tác vụ gắn với process

Ví dụ, tính toán một gợi ý tìm kiếm bằng Kotlin coroutine gắn với `ViewModel` hoặc một Swift `Task` gắn với màn hình. Khi người dùng rời màn hình hoặc process kết thúc, công việc có thể bị hủy/mất. Cách này phù hợp với việc ngắn, không quan trọng nếu phải tính lại.

Một coroutine đang chạy **không đồng nghĩa** với một tác vụ được hệ điều hành đảm bảo xếp lịch lại. Tương tự, tạo thread hoặc timer không tự cấp quyền chạy nền vô hạn.

### 5.2. Tác vụ cần duy trì qua lần chạy app

**Android:** `WorkManager` phù hợp với công việc bền vững có thể hoãn hoặc thử lại, như đồng bộ bản nháp khi có mạng. Nó lưu yêu cầu công việc và phối hợp cơ chế lập lịch của hệ thống; thời điểm thực thi còn chịu ràng buộc về pin, mạng và chính sách nền. Công việc vẫn cần mã xử lý lỗi, chống trùng và lưu tiến độ. Với các trường hợp cần chạy ngay và hiển thị thông báo, phải xem loại công việc và các yêu cầu `foreground service`/quyền tương ứng.

Ví dụ Kotlin minh họa phần **đặt lịch** (giả định `SyncDraftWorker` đã được triển khai, đọc bản nháp từ lưu trữ và gửi theo định danh):

```kotlin
val request = OneTimeWorkRequestBuilder<SyncDraftWorker>()
    .setInputData(workDataOf("draftId" to draftId))
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .build()

WorkManager.getInstance(context).enqueueUniqueWork(
    "sync-draft-" + draftId,
    ExistingWorkPolicy.KEEP,
    request
)
```

`ExistingWorkPolicy.KEEP` chỉ hạn chế tạo thêm *yêu cầu công việc trùng tên đang tồn tại* trên thiết bị. Nó **không thay thế** idempotency key/kiểm tra trùng giao dịch tại máy chủ.

**iOS:** lựa chọn phụ thuộc loại công việc. `BGTaskScheduler` cho phép đăng ký và đề nghị hệ thống chạy công việc làm mới/xử lý nền; hệ thống quyết định cơ hội chạy theo điều kiện thực tế. Với tải lên hoặc tải xuống tệp phù hợp, một `URLSession` cấu hình nền có thể giao phần truyền tải cho hệ thống, kể cả khi app bị hệ thống tạm dừng hoặc kết thúc. Nếu **người dùng chủ động buộc thoát** app khỏi giao diện đa nhiệm, hành vi chuyển tải nền khác với việc hệ thống kết thúc process; không được hứa rằng tác vụ vẫn tiếp tục.

Không nên xây dựng yêu cầu “đúng 8:00 phải đồng bộ xong” chỉ dựa vào `WorkManager` hay `BGTaskScheduler`. Nếu công việc có thời hạn chặt chẽ, thiết kế phải xem xét khả năng nền tảng và điều kiện thực thi được hỗ trợ.

### 5.3. Trên Android, “task” còn là ngăn xếp điều hướng

Android định nghĩa một **task giao diện** là tập hợp `Activity` trong **back stack**, ví dụ:

```text
Task giao diện Android:
Danh sách thư -> Chi tiết thư -> Soạn trả lời
    (root)           (trên)            (đỉnh)
```

Theo điều hướng `Activity` thông thường, mở màn hình mới sẽ đưa Activity lên đỉnh; thao tác **Back** đưa người dùng về màn hình phía dưới, còn **Home** thường đưa cả task xuống nền. Trên Android 12 trở lên, Back ở **root launcher Activity** mặc định có thể đưa task xuống nền thay vì kết thúc Activity. Thực tế khác nhau theo cấu hình điều hướng và phiên bản Android.

Điểm dễ nhầm:

- **Task giao diện** mô tả lịch sử điều hướng, **không phải** một job tải tệp hoặc coroutine.
- **Một task không phải một process**: ngăn xếp có thể còn được hệ thống ghi nhớ trong khi process chứa các Activity đã bị kết thúc; khi quay lại có thể phải tái tạo Activity.
- Với kiến trúc **single-Activity** và Navigation/Compose, nhiều màn hình logic có thể tồn tại trong một Activity; cần phân biệt **navigation back stack của thư viện UI** với back stack **Activity/task** do hệ điều hành quản lý.
- Một ứng dụng Android có thể liên quan đến nhiều task/cửa sổ tùy cách khởi chạy và cấu hình; không thể mặc định “một app = một task”.

Trên iOS, thông thường không có khái niệm Android Task/back stack tương đương một-một. Điều hướng là chuyện của `UINavigationController`, SwiftUI `NavigationStack` hoặc kiến trúc UI của ứng dụng; scene/cửa sổ lại có vòng đời riêng.

## 6. Sơ đồ mối quan hệ và một kịch bản đầy đủ

```mermaid
flowchart TD
    APP["Ứng dụng đã cài"] -->|"Mở lần đầu"| P1["Tiến trình P1"]
    P1 -->|"Người dùng soạn bản nháp"| S["Phiên làm việc S1"]
    S -->|"Ghi dữ liệu"| D["Lưu trữ bền vững"]
    P1 -->|"Đặt lịch"| W["Công việc đồng bộ W1"]
    P1 -.->|"OS thu hồi bộ nhớ"| STOP["P1 kết thúc"]
    APP -->|"Mở lại"| P2["Tiến trình P2"]
    D -->|"Khôi phục bản nháp và phiên"| P2
    W -->|"Khi điều kiện phù hợp"| D
```

Sơ đồ là mô hình logic: công việc `W1` chỉ có khả năng sống qua process nếu đã được lưu/đăng ký bằng cơ chế phù hợp; phiên `S1` chỉ khôi phục nếu ứng dụng đã lưu trạng thái cần thiết.

Xét ứng dụng soạn báo cáo hiện trường có chế độ ngoại tuyến:

| Thời điểm | Người dùng/hệ thống | Ứng dụng | Process | Phiên soạn báo cáo | Tác vụ tải ảnh |
| --- | --- | --- | --- | --- | --- |
| T0 | Cài ứng dụng | Có trên thiết bị | Chưa cần chạy | Chưa bắt đầu | Chưa có |
| T1 | Mở app, tạo báo cáo `R42` | Vẫn là cùng một app | P1 được tạo | Tạo `S1`, lưu ID báo cáo | Chưa có |
| T2 | Thêm ảnh khi mất mạng | Không đổi | P1 đang chạy | Bản nháp lưu vào database | Xếp lịch `W1`, chờ mạng |
| T3 | Nhấn Home; OS sau đó thu hồi RAM | Không đổi | P1 có thể bị kết thúc | Chưa hoàn tất về mặt nghiệp vụ | `W1` còn lịch nếu cơ chế hỗ trợ |
| T4 | Mạng trở lại | Không đổi | Có thể chưa có UI process | Trạng thái `S1` vẫn trong dữ liệu | Hệ thống có thể cấp cơ hội chạy `W1` |
| T5 | Người dùng mở lại | Không đổi | P2 có thể được tạo | Đọc `R42` và tiếp tục | UI hiển thị trạng thái đã lưu |

Nếu lập trình viên chỉ giữ `R42` trong một biến của P1, báo cáo có nguy cơ mất ở T3. Nếu chỉ chạy upload trong coroutine gắn với màn hình, không thể suy ra việc tải ảnh sẽ tiếp tục ở T4. Nếu đặt lịch thành công nhưng API không chống yêu cầu lặp, thử lại có thể tạo bản ghi trùng trên server.

Các giải pháp là **lưu bản nháp**, **ghi trạng thái và định danh tác vụ**, **dùng scheduler thích hợp**, **xử lý thử lại/idempotency** và **khôi phục UI từ dữ liệu**.

## 7. Dữ liệu nào phải tồn tại qua sự kiện nào?

| Dữ liệu | Ví dụ | Chiến lược lưu phù hợp |
| --- | --- | --- |
| Trạng thái UI tạm thời | Tab đang chọn, ô tìm kiếm, vị trí cuộn | Cơ chế saved UI state: Android `rememberSaveable`/`SavedStateHandle` cho dữ liệu nhỏ; iOS `@SceneStorage` hoặc lưu state UI phù hợp. |
| Trạng thái nghiệp vụ quan trọng | Bản nháp, giỏ hàng, tiến độ bài kiểm tra | Database/file cục bộ có lưu sớm (Android Room/DataStore tùy loại, iOS SwiftData/Core Data/SQLite/file), đồng bộ máy chủ khi cần. |
| Phiên xác thực | Refresh token, thông tin đăng nhập | Lưu thông tin nhạy cảm bằng phương án bảo vệ phù hợp (Android Keystore kết hợp cơ chế lưu bí mật, iOS Keychain); kiểm tra hiệu lực ở server. |
| Danh sách công việc đang chờ | Báo cáo nào cần đồng bộ, trạng thái upload | Scheduler bền vững phù hợp và bảng trạng thái nghiệp vụ; lưu ID, trạng thái, số lần thử khi cần. |
| Bộ đệm có thể tái tạo | Ảnh thu nhỏ, kết quả tính tạm | Có thể giữ RAM/cache; chấp nhận bị xóa và tính lại. |

**Nguyên tắc thiết kế:** quyết định nơi lưu theo *hậu quả nếu process biến mất*, không theo việc hiện tại người dùng có nhìn thấy màn hình hay không. Đừng chỉ chờ callback chuyển nền mới lưu bản nháp quan trọng: lưu định kỳ theo thay đổi và tại các mốc hợp lý giúp giảm cửa sổ mất dữ liệu.

Trong ứng dụng đa nền tảng như Flutter/React Native, phần logic chia sẻ có thể dùng API riêng của framework, nhưng các quy tắc sống/chết của process, quyền truy cập và cơ chế nền Android/iOS vẫn áp dụng.

## 8. Cách kiểm tra để không nhầm vòng đời

| Phép thử | Cần quan sát | Kết luận cần tránh |
| --- | --- | --- |
| Chuyển Home rồi quay lại | UI có giữ trạng thái, việc nền có bị dừng hoặc xếp lịch lại? | “UI giữ nguyên nên chắc chắn process chưa chết.” |
| Để app ở nền lâu, tạo áp lực bộ nhớ, rồi mở lại | Trạng thái từ RAM có được tạo lại? Bản nháp có phục hồi từ đĩa? | “`onDestroy()` luôn chạy nên có thể lưu khi bị kill.” |
| Thử tình huống xoay màn hình trên Android | Activity/View có tái tạo? Process có còn? | “Xoay màn hình = process death.” |
| Tắt mạng khi đang đồng bộ rồi bật lại | Công việc retry có điều kiện? Có gửi trùng dữ liệu? | “Đặt lịch thành công = API đã xử lý xong.” |
| Chủ động force-stop/force-quit rồi mở lại | Hành vi scheduler và chuyển tải nền thay đổi thế nào theo OS? | “Force-quit giống hệt process bị hệ thống thu hồi.” |
| Mở nhiều cửa sổ/scene (khi thiết bị hỗ trợ) | Trạng thái UI mỗi cửa sổ có độc lập, dữ liệu nghiệp vụ có nhất quán? | “Mỗi cửa sổ buộc phải có một process/phiên đăng nhập riêng.” |

**Lưu ý kiểm thử:** trên Android, `Don't keep activities` chủ yếu giúp thử việc tạo lại Activity, không thay thế phép thử process death. `Force-stop` có các tác động đặc biệt lên ứng dụng và lịch công việc. Trên iOS, vuốt ứng dụng khỏi bộ chuyển app cũng khác với việc hệ điều hành tự kết thúc process. Vì thế phải ghi rõ **cách gây ra trạng thái** khi viết báo cáo lỗi.

## 9. Bài tập tự đối chiếu

**Tình huống A.** Người dùng đã cài app bán hàng từ hôm qua, sáng nay mở app để điền đơn `O15`, sau đó bấm Home. Android thu hồi process của app. Đến chiều người dùng mở lại và tiếp tục đơn ở bước thanh toán.

- Trong câu chuyện này có bao nhiêu lần cài ứng dụng?
- Có thể có bao nhiêu lần tạo process?
- Điều kiện nào giúp đơn `O15` còn tiếp tục được?
- Có thể kết luận phiên đăng nhập đã kết thúc khi process bị thu hồi không?

**Tình huống B.** Người dùng bấm “Đồng bộ” rồi rời ứng dụng ngay. Nhóm phát triển cần đồng bộ được sau khi có mạng và không tạo hóa đơn hai lần. Chọn cơ chế, dữ liệu cần lưu và quy tắc xử lý lỗi phù hợp cho Android và iOS.

**Tình huống C.** Trên Android, người dùng đi `InboxActivity → DetailActivity → ReplyActivity` rồi nhấn Back. Cùng lúc một job đồng bộ vẫn đang chờ mạng. “Task” nào thay đổi sau thao tác Back?

<details>
<summary>Gợi ý lời giải</summary>

- **A:** Chỉ nêu một lần cài đặt; process có thể được tạo ít nhất hai lần (P1 và P2), không cần biết PID cụ thể. Đơn còn tiếp tục vì dữ liệu nghiệp vụ đã được lưu và có cơ chế khôi phục; phiên đăng nhập phụ thuộc quy tắc xác thực, không phụ thuộc trực tiếp process.
- **B:** Lưu yêu cầu đồng bộ và ID hóa đơn; Android dùng WorkManager khi phù hợp, iOS dùng cơ chế BackgroundTasks hoặc chuyển tải nền tùy loại công việc. Cả hai cần trạng thái retry, điều kiện mạng và định danh idempotency xử lý ở server. Không khẳng định hệ điều hành chạy công việc tại một thời điểm tuyệt đối.
- **C:** Android **task giao diện/back stack** sẽ bỏ `ReplyActivity` và trở về `DetailActivity` theo hành vi điều hướng thông thường. Job đồng bộ là **công việc khác**, không tự bị hoàn thành hay xóa theo thao tác Back.

</details>

## 10. Ghi nhớ khi thiết kế

- **App** trả lời *cái gì được cài và thuộc về sản phẩm nào*.
- **Process** trả lời *mã nào đang chạy trong bộ nhớ của hệ điều hành*.
- **Session** trả lời *đợt tương tác/xác thực/quy trình nào được coi là tiếp diễn*; phải khai báo định nghĩa.
- **Work/job** trả lời *việc nào cần hoàn thành*, cùng điều kiện, retry và tính bền vững.
- **Android task/back stack** trả lời *chuỗi Activity nào được điều hướng và quay lại*; không đánh đồng với work/job.

Một ứng dụng di động đáng tin cậy phải hoạt động đúng khi **process kết thúc giữa phiên**, khi **phiên kéo dài qua nhiều lần mở app** và khi **tác vụ bị hoãn, thử lại hoặc hủy**. Phân biệt đúng bốn cấp độ này là nền tảng để thiết kế vòng đời, lưu trữ ngoại tuyến, quyền và công việc nền trên Android lẫn iOS.

## Tài liệu tham khảo chính thức

- Android Developers — [Processes and threads overview](https://developer.android.com/guide/components/processes-and-threads).
- Android Developers — [Tasks and the back stack](https://developer.android.com/guide/components/activities/tasks-and-back-stack).
- Android Developers — [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
- Android Developers — [Task scheduling / WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Apple Developer — [Managing your app's life cycle](https://developer.apple.com/documentation/uikit/managing-your-app-s-life-cycle).
- Apple Developer — [Transitioning to the UIKit scene-based life cycle](https://developer.apple.com/documentation/uikit/transitioning-to-the-uikit-scene-based-life-cycle).
- Apple Developer — [Background Tasks](https://developer.apple.com/documentation/backgroundtasks).
- Apple Developer — [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
