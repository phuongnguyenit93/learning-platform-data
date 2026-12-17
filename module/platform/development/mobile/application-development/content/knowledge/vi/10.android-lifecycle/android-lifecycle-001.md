# Vòng đời Activity từ tạo đến dừng và hủy

> **Chương:** Vòng đời Android  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS; sử dụng SDK gốc, xử lý vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **Activity lifecycle** và vai trò các callback **onCreate**, **onStart**, **onResume**, **onPause**, **onStop**, **onRestart**, **onDestroy**.
2. Phân biệt **Activity được tạo**, **đang hiển thị**, **có thể tương tác**, **chuyển nền**, **bị hủy** và **process bị hệ điều hành kết thúc**.
3. Dự đoán các chuỗi callback thường gặp khi người dùng mở ứng dụng, vào app khác, bấm Back, xoay thiết bị, khóa màn hình hoặc trở về task đang có.
4. Xác định lúc khởi tạo, bắt đầu, tạm dừng và giải phóng tài nguyên như cảm biến, camera, collector của Flow hoặc listener.
5. Sử dụng **saved instance state**, **ViewModel** và **lưu trữ bền vững** đúng phạm vi để không mất dữ liệu quan trọng.
6. Viết một Activity Kotlin ghi log vòng đời, kết hợp state UI và thực hiện kiểm thử trên emulator lẫn thiết bị Android thật.
7. Nhận diện các bẫy của multi-window, AndroidX Lifecycle, Jetpack Compose, quyền truy cập và tác vụ nền.

## 1. Vì sao Activity phải có vòng đời?

Trên điện thoại, ứng dụng không kiểm soát hoàn toàn khi nào mình có mặt trên màn hình hoặc còn được chạy. Người dùng có thể:

- Mở ứng dụng, chạm sang màn hình khác và quay lại.
- Bấm Home, mở trình duyệt hoặc chuyển task qua Recents.
- Khóa điện thoại, thay đổi cấu hình, xoay màn hình hoặc thay ngôn ngữ.
- Nhận cuộc gọi, lời nhắc quyền, cửa sổ hệ thống hay một Activity khác.
- Để hệ điều hành thu hồi bộ nhớ và **kết thúc process** của ứng dụng.
- Mở lại app từ launcher, notification hoặc deep link.

**Activity lifecycle** là hợp đồng callback giúp Activity phản hồi khi trạng thái hiển thị/tương tác thay đổi. Android gọi các phương thức vòng đời vào những thời điểm phù hợp; code ứng dụng có trách nhiệm khởi tạo UI, giữ/khôi phục state và quản lý tài nguyên.

Điểm mấu chốt: **Activity không phải nơi cất giữ dữ liệu vĩnh viễn**. Một instance Activity có thể bị tạo lại, kể cả khi người dùng vẫn đang ở cùng một màn hình theo trải nghiệm. Cũng không nên hiểu **onDestroy()** là “ứng dụng chắc chắn đã đóng vĩnh viễn”.

### Tình huống xuyên suốt

Nhân viên hiện trường mở ứng dụng **Bảo trì**, nhập mã thiết bị và ghi chú cho phiếu đang lưu ngoại tuyến. Khi có cuộc gọi đến, ứng dụng chuyển nền; sau đó hệ điều hành thiếu bộ nhớ và kết thúc process. Nhân viên mở lại từ Recents.

Thiết kế đúng cần trả lời ba câu hỏi **riêng biệt**:

1. **UI:** màn hình nào cần được hiển thị khi trở lại?
2. **State ngắn hạn:** ô nhập, vị trí cuộn hoặc bộ lọc vừa chọn có thể khôi phục ra sao?
3. **Dữ liệu nghiệp vụ:** phiếu đã được xác nhận lưu cục bộ có còn nguyên không, dù Activity và process cũ đã mất?

Ba câu hỏi có cơ chế giải quyết khác nhau. Lifecycle callback chỉ là điểm điều phối, không tự bảo đảm dữ liệu được lưu.

## 2. Hai khái niệm dễ nhầm: Activity và process

**Activity** là một thành phần giao diện có vòng đời riêng. **Process** là tiến trình hệ điều hành đang thực thi code của ứng dụng; một process có thể chứa nhiều Activity cùng các thành phần khác.

| Thành phần | Chịu trách nhiệm | Có thể kết thúc khi nào? |
|---|---|---|
| **Activity instance** | Màn hình/giao diện và điều phối tương tác | Người dùng Back, thay đổi cấu hình, Activity bị finish hoặc hệ thống tạo lại |
| **Task/back stack** | Lịch sử Activity của công việc người dùng | Có thể còn tồn tại/được khôi phục khi process cũ không còn |
| **Process** | Thực thi code, heap và các đối tượng trong RAM | Hệ điều hành kết thúc vì tài nguyên hoặc các điều kiện khác |
| **ViewModel** | Giữ UI state và logic trình bày qua một số thay đổi cấu hình | Bị hủy khi scope kết thúc; không tự sống qua process death |
| **Repository/database** | Nguồn dữ liệu và khả năng lưu bền vững | Tồn tại theo hợp đồng lưu trữ, khác với lifetime của Activity |

**Activity bị onDestroy không nhất thiết đồng nghĩa process kết thúc.** Ngược lại, nếu hệ điều hành giết process khi Activity đang ở nền, app có thể **không được gọi onDestroy()** hay một callback “cuối cùng” để chạy code dọn dẹp.

Đây là lý do không đặt lệnh **“lưu dữ liệu quan trọng” chỉ trong onDestroy()**.

## 3. Sáu callback chính và onRestart

Một Activity thường trải qua những phương thức vòng đời:

| Callback | Ý nghĩa cốt lõi | Công việc phù hợp | Tránh làm |
|---|---|---|---|
| **onCreate()** | Instance được tạo; nhận state được lưu nếu có | Khởi tạo UI, dependency, kết nối ViewModel, đăng ký một số launcher | Gọi mạng đồng bộ hoặc coi đây là nơi chắc chắn chỉ chạy một lần |
| **onStart()** | Activity bước vào trạng thái hiển thị | Bắt đầu theo dõi dữ liệu/tài nguyên cần khi màn hình được nhìn thấy | Giữ collector/listener khi không còn cần nhìn thấy |
| **onResume()** | Activity vào trạng thái resumed, sẵn sàng tương tác theo quy tắc hệ thống | Tiếp tục các tương tác cần foreground; kiểm tra UI cần làm mới | Coi onResume luôn tương đương “duy nhất trên màn hình/đang có focus” |
| **onPause()** | Activity chuẩn bị mất trạng thái resumed | Tạm dừng thao tác gắn chặt với tương tác; xử lý nhanh | Chạy công việc dài, ghi database/mạng đồng bộ làm nghẽn chuyển màn hình |
| **onStop()** | Activity không còn hiển thị | Ngừng hoạt động chỉ cần khi hiển thị; giải phóng tài nguyên theo cặp onStart/onStop | Giả định callback chắc chắn sẽ chạy trước mọi process death |
| **onDestroy()** | Activity instance bị hủy theo luồng vòng đời thông thường | Dọn tài nguyên gắn với chính instance còn lại | Dùng làm nơi duy nhất lưu dữ liệu hoặc gửi đồng bộ |
| **onRestart()** | Activity đã stopped chuẩn bị trở lại started | Ghi nhận hoặc làm mới phần thật sự cần khi quay lại | Coi đây là lần tạo Activity mới |

Trong nhiều tài liệu, sáu callback **onCreate/onStart/onResume/onPause/onStop/onDestroy** được xem là các điểm chính; **onRestart** là bước trung gian quan trọng khi một Activity đã stopped trở lại hoạt động.

### 3.1. Sơ đồ trạng thái tham khảo

~~~mermaid
flowchart TD
    A["Hệ thống tạo Activity"] --> B["onCreate()"]
    B --> C["onStart()"]
    C --> D["onResume(): Resumed"]
    D --> E["onPause()"]
    E --> F{"Activity trở lại tương tác ngay?"}
    F -->|"Có"| D
    F -->|"Không"| G["onStop(): Stopped"]
    G --> H{"Quay lại hay hủy?"}
    H -->|"Quay lại"| I["onRestart()"]
    I --> C
    H -->|"Hủy theo lifecycle"| J["onDestroy()"]
    G -. "Process có thể bị hệ thống kết thúc, không có callback cuối cùng đáng tin cậy" .-> K["Process death"]
~~~

Sơ đồ là **mô hình tư duy**, không phải bản cam kết mọi callback đều xảy ra trong mọi trường hợp. Hệ thống có thể bỏ qua một số callback nếu process bị kết thúc; các tình huống đa cửa sổ, màn hình trong suốt hoặc thay đổi cấu hình có thể thay đổi cách quan sát.

## 4. onCreate(): tạo instance và cấu hình giao diện

**onCreate(savedInstanceState: Bundle?)** thường là callback đầu tiên khi hệ thống tạo một Activity instance. Công việc điển hình:

1. Gọi **super.onCreate(savedInstanceState)**.
2. Cấu hình giao diện bằng **setContentView(...)** hoặc **setContent { ... }** nếu dùng Jetpack Compose.
3. Kết nối ViewModel, nguồn dữ liệu và dependency phục vụ màn hình.
4. Khôi phục **state UI nhỏ** từ Bundle nếu hệ thống truyền vào và thiết kế cần.
5. Đăng ký những thành phần cần được thiết lập một lần cho **instance Activity đó**, chẳng hạn Activity Result launcher.

Ví dụ:

~~~kotlin
override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)

    val restoredCount =
        savedInstanceState?.getInt("tap_count") ?: 0

    // Khởi tạo UI và dùng restoredCount nếu thích hợp.
}
~~~

**savedInstanceState có thể null** nếu Activity mới được tạo không có state cũ được cung cấp. Đừng gọi **savedInstanceState!!**.

### 4.1. onCreate có chạy một lần trong đời ứng dụng?

**Không.** Nó chạy cho **mỗi lần tạo Activity instance**, bao gồm:

- Lần đầu vào app.
- Khi hệ thống tạo Activity mới theo luồng navigation.
- Sau nhiều kiểu thay đổi cấu hình khiến Activity phải được tạo lại.
- Khi Android tái tạo Activity sau process death và có trạng thái phù hợp để khôi phục.

Một Activity đã ở background rồi quay lại mà instance vẫn còn thì **không nhất thiết gọi onCreate lần nữa**.

### 4.2. Không làm nghẽn onCreate

Tránh đọc file lớn, gọi mạng đồng bộ, giải mã ảnh độ phân giải cao hoặc truy vấn database tốn thời gian ngay trên main thread của **onCreate**. Khởi tạo chậm có thể làm màn hình giật, khiến thời gian mở app tăng hoặc dẫn đến **ANR (Application Not Responding)**.

Thay vào đó, hiển thị trạng thái loading rõ ràng và thực hiện I/O bằng API/coroutine phù hợp; hủy công việc đúng vòng đời nếu chỉ cần khi màn hình còn hiện.

## 5. onStart(): màn hình bắt đầu hiển thị

**onStart()** báo Activity đang bước vào trạng thái **visible/started**. Nó hữu ích cho công việc cần khi UI **được nhìn thấy**, chẳng hạn:

- Đăng ký cập nhật dữ liệu trực tiếp phục vụ màn hình đang hiển thị.
- Bắt đầu listener gắn với khả năng hiển thị của Activity.
- Quan sát trạng thái có thể thay đổi từ bên ngoài (theo cách lifecycle-aware).
- Khởi động một số hoạt động xem trước khi màn hình cần hiển thị.

~~~kotlin
override fun onStart() {
    super.onStart()
    // Bắt đầu những tài nguyên chỉ cần khi Activity hiển thị.
}
~~~

Trong kiến trúc mới, có thể để **repeatOnLifecycle(Lifecycle.State.STARTED)** xử lý việc thu thập Flow. Khi Activity không còn ở trạng thái STARTED, collector bên trong sẽ dừng; khi quay lại STARTED, nó được tạo lại theo quy tắc coroutine/lifecycle.

**Không** nghĩ onStart luôn đồng nghĩa Activity đang là nơi nhận touch/focus cao nhất. Một cửa sổ hoặc Activity khác có thể đang ở trên.

## 6. onResume(): hoạt động ở foreground và tương tác

**onResume()** là điểm Activity vào trạng thái **resumed**. Người dùng thường có thể tương tác với Activity ở giai đoạn này.

~~~kotlin
override fun onResume() {
    super.onResume()
    // Tiếp tục hoạt động cần trạng thái resumed.
}
~~~

Những công việc hợp lý có thể gồm:

- Cập nhật trạng thái giao diện khi người dùng quay lại.
- Tiếp tục một số cảm biến/animation/input cần foreground.
- Kiểm tra lại điều kiện quyền nếu hành động trước đó đưa người dùng ra cài đặt hệ thống.

Tuy nhiên, không nên dựa vào **onResume()** để phát hiện duy nhất sự kiện **“ứng dụng vừa khởi động”** vì callback này có thể chạy nhiều lần.

### 6.1. Multi-window và top-resumed

Từ những phiên bản Android hỗ trợ multi-window, nhiều Activity trên màn hình có thể đồng thời ở trạng thái resumed trong một số tình huống. **onResume không phải chứng nhận Activity duy nhất đang có focus cao nhất**.

Nếu tài nguyên cần độc quyền như camera trong một kịch bản multi-window, cần xem xét API **onTopResumedActivityChanged(isTopResumedActivity: Boolean)** (API 29+) và cơ chế quản lý tài nguyên thực tế. Không mặc định mở camera trong mọi onResume và giữ nó bất kể top-resumed state.

### 6.2. Mỗi lần onResume có nên gọi lại API mạng?

Không mặc định. Gọi API mỗi lần Activity resumed có thể tạo lưu lượng dư thừa, kết quả đua nhau về và thay dữ liệu người dùng đang chỉnh sửa.

Có thể dùng repository và chính sách cache/refresh có điều kiện, ví dụ theo thời điểm dữ liệu cuối cùng được tải hoặc khi người dùng yêu cầu làm mới. Với offline-first, màn hình nên đọc dữ liệu local làm nguồn phù hợp, còn đồng bộ mạng là một luồng khác.

## 7. onPause(): sắp mất trạng thái resumed

Khi một Activity khác hoặc giao diện hệ thống chuyển lên trước, Activity hiện tại thường nhận **onPause()**. Tại đây cần xử lý **nhanh** vì luồng chuyển màn hình có thể đang chờ.

~~~kotlin
override fun onPause() {
    // Tạm dừng thao tác chỉ có ý nghĩa khi Activity đang tương tác.
    super.onPause()
}
~~~

Ví dụ:

- Tạm dừng animation, playback hoặc một luồng xử lý phụ thuộc tương tác theo nhu cầu thực tế.
- Ngừng cập nhật vị trí/cảm biến nếu chỉ được phép hoạt động ở trạng thái resumed.
- Chốt một số trạng thái nhỏ trong bộ nhớ và chuyển trách nhiệm lưu bền vững sang kho dữ liệu phù hợp.

**Không đặt thao tác I/O dài, mã hóa video hoặc upload đồng bộ trong onPause**. Callback cần kết thúc nhanh; app có thể bị chậm chuyển màn hình hoặc ANR nếu code chiếm main thread.

### 7.1. onPause không có nghĩa Activity đã biến mất

Một Activity bị che một phần (chẳng hạn bởi Activity dạng dialog hoặc một cửa sổ trong multi-window) có thể nhận **onPause** nhưng chưa nhận **onStop**. Vì vậy:

- **PAUSED:** không còn ở trạng thái resumed.
- **STOPPED:** không còn hiển thị.

Nếu tài nguyên chỉ cần khi Activity **hiển thị**, cặp **onStart/onStop** có thể hợp lý. Nếu chỉ cần khi Activity **đang tương tác/top-resumed**, **onResume/onPause** hoặc callback chuyên biệt có thể phù hợp.

## 8. onStop(): không còn hiển thị

Khi Activity không còn nhìn thấy, hệ thống gọi **onStop()** trong luồng bình thường.

~~~kotlin
override fun onStop() {
    // Ngừng tác vụ chỉ cần khi UI hiển thị và giải phóng tài nguyên.
    super.onStop()
}
~~~

Tại đây có thể:

- Ngừng listener/cập nhật hình ảnh chỉ cần khi người dùng đang xem.
- Giải phóng một số tài nguyên được giữ ở onStart.
- Hạn chế việc tiếp tục render hoặc xử lý sự kiện cho Activity không còn nhìn thấy.

Nếu một collector được tạo qua **repeatOnLifecycle(STARTED)**, framework giúp dừng khối đó khi lifecycle xuống dưới STARTED, nên không cần tự tạo thêm một cơ chế hủy trùng lặp cho cùng collector.

### 8.1. Có nên lưu toàn bộ bản nháp trong onStop?

**Không coi onStop là điểm duy nhất bảo đảm dữ liệu.** Dù callback thường chạy khi Activity chuyển nền, hệ thống có thể kết thúc process mà không cho phép app chạy đầy đủ một chuỗi callback. Ngoài ra, thao tác lưu chậm trên main thread không phù hợp với callback vòng đời.

Với dữ liệu nghiệp vụ cần bền vững:

1. Lưu khi người dùng bấm **Lưu**, hoặc tự lưu theo chiến lược được thiết kế.
2. Thực thi giao dịch qua repository/storage theo hợp đồng.
3. Chỉ thông báo **“Đã lưu trên thiết bị”** khi thao tác ghi đã thành công.
4. Dữ liệu chưa đồng bộ cần nằm trong kho bền vững, không chỉ trong biến Activity hoặc một callback sẽ chạy khi thoát.

**onStop có thể được dùng làm tín hiệu bổ sung** để khởi động một tác vụ ghi nhanh hoặc hoàn thiện lưu trạng thái, nhưng không là phương án duy nhất để bảo vệ bản nháp quan trọng.

## 9. onRestart(): trở lại sau khi đã stopped

Nếu Activity đã ở trạng thái **STOPPED** rồi được đưa trở lại mà cùng instance vẫn tồn tại, hệ thống thường gọi:

~~~text
onRestart() → onStart() → onResume()
~~~

Ví dụ:

1. Người dùng đang nhập phiếu trong Activity.
2. Bấm Home: Activity đi về nền và thường stopped.
3. Mở lại từ Recents khi instance còn sống.
4. Activity đi qua **onRestart → onStart → onResume**.

~~~kotlin
override fun onRestart() {
    super.onRestart()
    // Có thể ghi nhận Activity đang quay lại từ trạng thái stopped.
}
~~~

Không chạy lại mọi bước khởi tạo vốn đã làm ở **onCreate** nếu instance vẫn tồn tại. Hãy tách rõ thao tác **tạo UI**, **bật quan sát khi visible** và **làm mới theo nhu cầu**.

### Nếu process đã bị kết thúc?

Khi hệ thống phải **tạo lại instance**, Activity đi vào luồng **onCreate** mới thay vì dựa vào onRestart của instance đã mất. Đây là lý do chỉ dùng onRestart để “khôi phục dữ liệu sau khi máy thiếu RAM” là sai.

## 10. onDestroy(): kết thúc một Activity instance

**onDestroy()** là callback cuối trong luồng hủy thông thường của **Activity instance**. Nó có thể xảy ra khi:

- Activity được **finish** theo hành vi điều hướng/ứng dụng.
- Hệ thống hủy instance để **tạo lại** do thay đổi cấu hình hoặc lý do tái tạo.
- Một số luồng hủy do hệ thống thực thi.

~~~kotlin
override fun onDestroy() {
    // Dọn những tài nguyên còn gắn với instance Activity này.
    super.onDestroy()
}
~~~

### 10.1. onDestroy có nghĩa người dùng thoát ứng dụng?

**Không.** Một Activity có thể bị hủy khi xoay màn hình mà người dùng vẫn đang trong ứng dụng. Một Activity khác có thể đang hiển thị trong cùng task/process. Cũng có thể Android đưa root Activity ra nền thay vì finish trong một số tình huống Back mặc định trên phiên bản mới.

Hai thuộc tính hỗ trợ chẩn đoán:

~~~kotlin
override fun onDestroy() {
    val finishing = isFinishing
    val changingConfiguration = isChangingConfigurations

    Log.d(
        "ActivityTrace",
        "onDestroy finishing=" + finishing +
            " changingConfiguration=" + changingConfiguration
    )
    super.onDestroy()
}
~~~

- **isFinishing** cho biết Activity đang kết thúc theo cơ chế finish.
- **isChangingConfigurations** giúp nhận biết tình huống Activity bị hủy để thay đổi cấu hình.

Không dựa vào hai cờ này để quyết định dữ liệu người dùng có được phép xóa hay không; dữ liệu bền vững phải được quản lý bằng quy tắc nghiệp vụ riêng.

### 10.2. Vì sao onDestroy không phù hợp để upload hoặc lưu dữ liệu cuối cùng?

Hệ điều hành có thể **kết thúc toàn bộ process** khi Activity đã ở nền mà **không gọi onDestroy()**. Không có bảo đảm về thời gian còn lại để hoàn thành giao dịch mạng.

- Không đặt code **upload toàn bộ phiếu trong onDestroy**.
- Không đặt code **xóa file tạm duy nhất đang chứa dữ liệu chưa lưu**.
- Không coi callback này là sự kiện **“user logged out”**.
- Không đưa code phát hành khóa/mật khẩu vào log chỉ để xem Activity đã hủy.

Tài nguyên gắn với lifecycle nên có cơ chế cleanup theo owner phù hợp, nhưng công việc cần bền vững phải được thiết kế độc lập.

## 11. Các chuỗi callback thường gặp

Bảng dưới đây mô tả **thứ tự điển hình**, không bảo đảm mọi callback trong mọi môi trường. Cửa sổ, phiên bản Android, lifecycle đa cửa sổ và process death có thể làm thay đổi quan sát.

| Tình huống | Một chuỗi phổ biến | Điều người học cần nhớ |
|---|---|---|
| Mở Activity mới lần đầu | **onCreate → onStart → onResume** | Tạo instance rồi hiển thị/tương tác |
| Activity đang resumed, bấm Home | **onPause → onStop** | Task chuyển nền; không tự đồng nghĩa finish |
| Trở lại Activity đã stopped, instance còn sống | **onRestart → onStart → onResume** | Không tạo lại Activity |
| Mở Activity khác che hoàn toàn | Activity cũ thường **onPause → onStop** | Activity cũ vẫn có thể ở back stack |
| Back làm Activity con kết thúc | Activity con thường **onPause → onStop → onDestroy** | Instance con bị loại theo navigation |
| Activity khác che một phần | **onPause**, có thể chưa **onStop** | Vẫn còn một phần hiển thị |
| Xoay thiết bị khi Activity không tự xử lý config change | Instance cũ **pause/stop/destroy**, instance mới **create/start/resume** | Thứ tự chi tiết và saved state phụ thuộc trường hợp |
| Process đang nền bị hệ thống kết thúc | **Không có callback cuối cùng được bảo đảm** | Phải khôi phục từ saved state/storage phù hợp |
| User force-stop ứng dụng | Ứng dụng bị ngừng theo thao tác hệ thống | Không coi như test process recreation thông thường |

### 11.1. Back và Home khác nhau

**Back** thường quay lại lịch sử Activity/destination; trong trường hợp Activity con được finish, có thể gọi onDestroy cho instance con. **Home** đưa task ra nền và thường dẫn đến onPause/onStop.

Ngoài ra, hành vi **Back ở root launcher Activity** có sự thay đổi theo phiên bản Android: từ Android 12, trường hợp mặc định có thể đưa task ra nền thay vì finish. Vì thế, **đừng viết bài test yêu cầu onDestroy luôn phải chạy ngay khi bấm Back ở trang gốc**.

### 11.2. Xoay màn hình khác Home/Back

Nếu thay đổi cấu hình làm Activity phải tạo lại, **onCreate** xuất hiện một lần nữa cho instance mới. Những biến instance như **var draft = ""** không tự mang sang Activity mới, trừ khi state được quản lý/khôi phục bằng cơ chế phù hợp.

Việc khai báo các **configChanges** trong manifest để chặn tái tạo Activity không phải cách mặc định giải quyết lỗi mất state. Nó chuyển trách nhiệm xử lý cập nhật tài nguyên/layout sang ứng dụng và có thể tạo lỗi tinh vi. Nên dùng ViewModel, saved state và kiến trúc UI phù hợp trước.

## 12. onSaveInstanceState và onRestoreInstanceState: giữ UI state ngắn hạn

Ngoài bảy callback trên, Android có cơ chế lưu **transient UI state** bằng một **Bundle**.

~~~kotlin
override fun onSaveInstanceState(outState: Bundle) {
    outState.putInt("tap_count", tapCount)
    super.onSaveInstanceState(outState)
}
~~~

Nếu hệ thống có một Bundle được lưu và sử dụng khi Activity tái tạo, bạn có thể khôi phục qua:

- **onCreate(savedInstanceState)**; hoặc
- **onRestoreInstanceState(savedInstanceState)** khi callback được gọi trong trường hợp có state phù hợp.

**Không khôi phục cùng giá trị hai lần** nếu việc khôi phục có side effect; chọn một nơi rõ ràng.

### 12.1. saved instance state không phải kho dữ liệu lâu dài

Bởi Bundle được hệ thống quản lý qua cơ chế giới hạn kích thước, nên chỉ đặt dữ liệu **nhỏ**, ví dụ:

- ID phiếu hiện tại.
- Nội dung ô nhập ngắn cần giữ qua tái tạo.
- Bộ lọc danh sách hoặc tab đang chọn.
- Vị trí cuộn/selection nếu không được framework tự quản lý.

Không đặt ảnh bitmap lớn, danh sách hàng nghìn phiếu, toàn bộ response JSON hay file đính kèm vào Bundle. Dữ liệu quá lớn có thể gây lỗi như **TransactionTooLargeException** và làm trải nghiệm không ổn định.

### 12.2. Khi nào onSaveInstanceState được gọi?

Không có quy tắc đơn giản **“onSaveInstanceState luôn chạy trước onStop”** đúng với mọi phiên bản Android. Thứ tự callback liên quan có thể khác giữa phiên bản và luồng hệ thống.

Quan trọng hơn: **Android không bảo đảm gọi onSaveInstanceState khi người dùng chủ động kết thúc Activity theo một số cách, ví dụ Back làm Activity finish**. Không dùng cơ chế này để cam kết bảo vệ một phiếu bảo trì mà người dùng đã yêu cầu lưu.

Nếu state chưa được cam kết vào storage, saved instance state chỉ là cách **hỗ trợ khôi phục trải nghiệm** trong các trường hợp hệ thống cho phép.

### 12.3. ViewModel, SavedStateHandle và cơ sở dữ liệu

| Dữ liệu | Cách quản lý gợi ý | Phạm vi |
|---|---|---|
| Vị trí cuộn và lựa chọn tab | rememberSaveable/saved state/UI component phù hợp | UI state nhỏ |
| Bộ lọc đang chọn | ViewModel với SavedStateHandle nếu cần khôi phục | Có thể hỗ trợ tái tạo Activity và process recreation do hệ thống |
| Danh sách phiếu đã tải | Repository + cache/database + StateFlow | Nguồn dữ liệu không phụ thuộc Activity instance |
| Phiếu đã lưu offline | Room/SQLite hoặc kho bền vững phù hợp | Qua các lần mở app khi dữ liệu chưa bị xóa |
| File ảnh người dùng đính kèm | File storage bền vững, lưu URI/path tương đối và quyền phù hợp | Đúng theo hợp đồng lưu trữ và hệ thống |
| Công việc đồng bộ nền | WorkManager với operation queue được lưu | Không lệ thuộc việc Activity còn ở trạng thái resumed |

**ViewModel không tự tồn tại sau process death**. **SavedStateHandle** là cơ chế lưu **một phần state nhỏ** qua trường hợp hệ thống cho phép; không thay cho database và không bảo đảm giữ dữ liệu sau mọi kiểu force-stop/finish/gỡ app.

## 13. Ví dụ Kotlin hoàn chỉnh: Activity ghi log vòng đời

Ví dụ dưới đây dùng **ComponentActivity** và Android View đơn giản, không yêu cầu permission, mạng hoặc thư viện giao diện ngoài AndroidX Activity. Mục đích là quan sát callback và kiểm tra saved state của một bộ đếm.

### 13.1. File LifecycleLabActivity.kt

~~~kotlin
package com.example.lifecyclelab

import android.os.Bundle
import android.util.Log
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import androidx.activity.ComponentActivity

class LifecycleLabActivity : ComponentActivity() {

    companion object {
        private const val TAG = "ActivityTrace"
        private const val KEY_TAP_COUNT = "tap_count"
    }

    private var tapCount: Int = 0
    private lateinit var counterView: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Log.d(
            TAG,
            "onCreate savedState=" + (savedInstanceState != null)
        )

        tapCount = savedInstanceState?.getInt(KEY_TAP_COUNT) ?: 0

        counterView = TextView(this)
        val button = Button(this).apply {
            text = "Nhấn thử"
            setOnClickListener {
                tapCount += 1
                updateCounter()
            }
        }

        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(32, 48, 32, 32)
            addView(counterView)
            addView(button)
        }

        setContentView(layout)
        updateCounter()
    }

    private fun updateCounter() {
        counterView.text = "Số lần nhấn: " + tapCount
    }

    override fun onStart() {
        super.onStart()
        Log.d(TAG, "onStart")
    }

    override fun onResume() {
        super.onResume()
        Log.d(TAG, "onResume")
    }

    override fun onPause() {
        Log.d(TAG, "onPause")
        super.onPause()
    }

    override fun onStop() {
        Log.d(TAG, "onStop")
        super.onStop()
    }

    override fun onRestart() {
        super.onRestart()
        Log.d(TAG, "onRestart")
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putInt(KEY_TAP_COUNT, tapCount)
        Log.d(TAG, "onSaveInstanceState count=" + tapCount)
        super.onSaveInstanceState(outState)
    }

    override fun onRestoreInstanceState(savedInstanceState: Bundle) {
        super.onRestoreInstanceState(savedInstanceState)
        Log.d(TAG, "onRestoreInstanceState")
    }

    override fun onDestroy() {
        Log.d(
            TAG,
            "onDestroy finishing=" + isFinishing +
                " changingConfig=" + isChangingConfigurations
        )
        super.onDestroy()
    }
}
~~~

**Giải thích:**

- **TAG** giúp lọc log.
- **tapCount** là biến instance trong RAM; khi instance được tạo lại, nó lấy giá trị từ saved state nếu có.
- **onSaveInstanceState** lưu bộ đếm nhỏ, không phải phiếu nghiệp vụ.
- **onRestoreInstanceState** chỉ ghi log; ví dụ đã khôi phục bộ đếm trong onCreate để tránh khôi phục hai lần.
- **isFinishing** và **isChangingConfigurations** giúp điều tra nguyên nhân hủy một instance trong các luồng bình thường.
- Dùng **32/48** trực tiếp cho padding chỉ để giữ ví dụ ngắn; mã sản phẩm thật nên sử dụng kích thước theo đơn vị dp và tài nguyên thiết kế phù hợp.

### 13.2. Cấu hình Activity trong manifest

Trong một dự án Android đã có **AndroidManifest.xml** đúng cấu trúc, có thể cấu hình launcher Activity như sau:

~~~xml
<activity
    android:name=".LifecycleLabActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>
</activity>
~~~

Đây là **đoạn khai báo nằm trong thẻ application**, không phải toàn bộ manifest. Giá trị **android:exported="true"** cần thiết cho launcher Activity có intent filter ở các cấu hình Android mục tiêu áp dụng. Với app thật, còn phải tuân thủ cấu hình targetSdk, theme và những yêu cầu manifest khác.

### 13.3. Chạy và đọc Logcat

1. Build và chạy trên Android Emulator hoặc thiết bị Android vật lý.
2. Mở **Logcat** trong Android Studio và lọc theo **ActivityTrace** cùng process/package.
3. Bấm nút vài lần.
4. Bấm Home, mở lại từ Recents.
5. Xoay màn hình nếu hệ thống/app cho phép.
6. Bấm Back từ Activity con hoặc test root theo phiên bản OS.
7. So sánh callback thực tế với bảng dự đoán ở phần 11.

Một số lệnh ADB phục vụ môi trường thử nghiệm:

~~~bash
adb devices -l

# Chỉ để xem log tương ứng tag mẫu:
adb logcat -s ActivityTrace:D '*:S'
~~~

Lệnh shell có cách trích dẫn khác nhau giữa môi trường; trên PowerShell hoặc bash có thể cần điều chỉnh cú pháp quoting theo công cụ. Nếu có nhiều thiết bị, thêm **-s SERIAL** để chọn đúng đích.

**Đừng coi log ghi được là bằng chứng mọi callback luôn được gọi.** Mục tiêu là đo và giải thích sự khác biệt theo hệ điều hành, không ép log khớp một sơ đồ lý tưởng.

## 14. AndroidX Lifecycle: quan sát trạng thái thay vì tự quản lý thủ công

AndroidX cung cấp **LifecycleOwner**, **Lifecycle**, các trạng thái như **CREATED**, **STARTED**, **RESUMED**, cùng observer và coroutine API để code gắn với vòng đời.

### 14.1. LifecycleOwner và các trạng thái

**ComponentActivity** triển khai những hợp đồng lifecycle do AndroidX cung cấp. Các thành phần trong app có thể quan sát lifecycle qua **lifecycle** của Activity.

Ví dụ:

~~~kotlin
val current = lifecycle.currentState

val visibleOrMore = current.isAtLeast(
    Lifecycle.State.STARTED
)
~~~

Đây là đoạn mã trong một **LifecycleOwner** đã có import **androidx.lifecycle.Lifecycle**. **isAtLeast** hữu ích để kiểm tra một điều kiện tại một thời điểm, nhưng không nên dùng việc polling liên tục để thay observer/cơ chế repeatOnLifecycle.

### 14.2. repeatOnLifecycle: thu thập Flow khi màn hình hiển thị

Một Activity chỉ cần hiển thị các phiếu đang thay đổi khi nó còn ít nhất ở trạng thái **STARTED**. Ví dụ:

~~~kotlin
lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        repository.drafts.collect { drafts ->
            renderDrafts(drafts)
        }
    }
}
~~~

Trong đoạn mã minh họa:

- **lifecycleScope** của Activity cung cấp scope có lifecycle thích hợp.
- **repeatOnLifecycle(STARTED)** khởi chạy khối khi trạng thái đạt STARTED và hủy khối khi xuống dưới STARTED; khối có thể chạy lại khi Activity quay lại.
- **repository.drafts** giả định là một **Flow<List<Draft>>** hoặc kiểu tương ứng.
- **renderDrafts** là hàm cập nhật UI mà project cần cung cấp.

Các import thường đến từ **androidx.lifecycle.lifecycleScope**, **androidx.lifecycle.repeatOnLifecycle**, **kotlinx.coroutines.launch**, **kotlinx.coroutines.flow.collect** và các dependency lifecycle/coroutine tương ứng.

**Lưu ý:** đặt repeatOnLifecycle bên trong một scope chỉ được tạo một lần ở onCreate hoặc điểm điều phối phù hợp. Nếu gọi **lifecycleScope.launch {...}** mỗi lần onStart mà không kiểm soát, có thể tạo nhiều collector không cần thiết.

### 14.3. Cặp onStart/onStop và onResume/onPause

Một listener được đăng ký khi STARTED nên được hủy khi STOPPED theo quy ước của API; một tài nguyên chỉ cần khi RESUMED nên được xử lý ở cặp RESUME/PAUSE phù hợp.

Không nên đăng ký ở **onStart** nhưng chỉ hủy ở **onDestroy** nếu tài nguyên không cần hoạt động khi màn hình stopped. Vòng đời dài hơn mức cần thiết có thể tiêu tốn pin hoặc tạo callback gửi về UI không còn hiển thị.

Đối với tài nguyên có lifecycle riêng (camera, media player, location provider), cần kiểm tra hướng dẫn API tương ứng thay vì áp dụng mọi nơi cùng một cặp callback.

## 15. Jetpack Compose: Activity lifecycle khác composition lifecycle

Compose giúp UI được xây bằng các composable, nhưng **composition** và **Activity** không phải cùng một vòng đời.

- Activity đi qua callback hệ thống như **onCreate/onStop**.
- Composable có thể **được thêm vào hoặc rời composition** do điều hướng, điều kiện UI hoặc thay đổi cấu trúc.
- **Recomposition** có thể chạy nhiều lần khi state đổi mà **Activity không cần onCreate mới**.
- Một Activity có thể vẫn RESUMED nhưng màn hình con/destination đã thay đổi và composable cũ rời composition.

### 15.1. remember, rememberSaveable và ViewModel

| Công cụ | Dùng để | Giới hạn |
|---|---|---|
| **remember** | Giữ state trong composition qua recomposition | Không tự khôi phục qua Activity recreation |
| **rememberSaveable** | State UI nhỏ có cơ chế lưu/khôi phục qua SavedStateRegistry phù hợp | Không là kho bền vững, không lưu dữ liệu lớn |
| **ViewModel** | State/logic trình bày qua thay đổi cấu hình | Không tự sống qua process death |
| **SavedStateHandle** | Khôi phục một phần state nhỏ của ViewModel khi hệ thống hỗ trợ | Không thay database và không bảo đảm mọi loại kết thúc |
| **Room/DataStore** | Dữ liệu lưu bền vững phù hợp loại dữ liệu | Cần I/O, transaction/migration/quyền truy cập đúng |

Ví dụ state của một ô nhập trong Compose:

~~~kotlin
@Composable
fun DraftCodeField() {
    var code by rememberSaveable {
        mutableStateOf("")
    }

    OutlinedTextField(
        value = code,
        onValueChange = { code = it },
        label = { Text("Mã thiết bị") }
    )
}
~~~

Đây là **Composable độc lập về ý tưởng**, cần import **androidx.compose.runtime**, **androidx.compose.runtime.saveable** và Material component thích hợp. Nó có thể giữ **code** qua một số tình huống tái tạo có saved state, nhưng **không chứng minh mã đã được lưu vào database**.

### 15.2. collectAsStateWithLifecycle

Khi dùng Compose cùng ViewModel xuất **StateFlow**, có thể thu thập state theo lifecycle của UI:

~~~kotlin
@Composable
fun DraftListScreen(viewModel: DraftListViewModel) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    Text(text = uiState.summary)
}
~~~

Đoạn này giả định ViewModel có **uiState** kiểu phù hợp (ví dụ **StateFlow<DraftListUiState>** với thuộc tính **summary**), và dự án đã có thư viện **lifecycle-runtime-compose** tương thích cùng import **androidx.lifecycle.compose.collectAsStateWithLifecycle**.

Collector không nhất thiết hoạt động vô hạn khi UI không ở lifecycle thích hợp; đây là cách tốt hơn việc tùy tiện launch collector không hủy trong Composable.

### 15.3. LaunchedEffect và DisposableEffect là vòng đời composition

**LaunchedEffect** gắn một coroutine với việc Composable hiện diện và các key của effect. Khi key đổi hoặc Composable rời composition, effect có thể bị hủy/khởi chạy lại.

**DisposableEffect** dùng để đăng ký và hủy listener gắn với Composable:

~~~kotlin
@Composable
fun LifecycleTrace(owner: LifecycleOwner) {
    DisposableEffect(owner) {
        val observer = LifecycleEventObserver { _, event ->
            Log.d("ComposeTrace", "event=" + event.name)
        }

        owner.lifecycle.addObserver(observer)

        onDispose {
            owner.lifecycle.removeObserver(observer)
        }
    }
}
~~~

Cần import **DisposableEffect**, **LifecycleOwner**, **LifecycleEventObserver** và **Log**. Với một screen trong Navigation, owner được truyền cần là **LifecycleOwner phù hợp cho screen đó**, không mặc định lấy Activity cho mọi tình huống.

**Không** gọi hàm ghi file, gửi mạng hoặc đăng ký listener trực tiếp trong thân Composable như một side effect không kiểm soát; recomposition có thể khiến đoạn code chạy lặp lại.

## 16. Quyền truy cập, camera và vị trí theo vòng đời

Android yêu cầu một số tác vụ phải được thực hiện qua quyền hệ thống. Activity lifecycle ảnh hưởng thời điểm có thể dùng và phải ngừng tài nguyên, nhưng không tự cấp quyền.

### 16.1. Khởi chạy yêu cầu quyền

Trong Activity, có thể đăng ký launcher bằng Activity Result API:

~~~kotlin
private val cameraPermissionLauncher =
    registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            showCameraReadyState()
        } else {
            showCameraUnavailableState()
        }
    }
~~~

Đây là mảnh mã trong **ComponentActivity**; project cần import **androidx.activity.result.contract.ActivityResultContracts**, khai báo quyền phù hợp trong manifest (khi API áp dụng) và định nghĩa các hàm cập nhật UI. Mục tiêu là **nhận kết quả quyền**, chưa phải code khởi tạo camera.

Việc đăng ký launcher theo API thích hợp cần ổn định qua recreation. Không dựa vào biến Boolean của Activity từ trước khi app chuyển nền để kết luận quyền vẫn còn; người dùng có thể đổi quyền ở Settings.

### 16.2. Chọn đúng thời điểm nắm giữ camera

Camera có thể là tài nguyên cần được nhả khi Activity không còn được ưu tiên sử dụng. Tùy API/cấu trúc:

- Với UI chỉ cần camera khi đang tương tác, cân nhắc **onResume/onPause** hoặc cơ chế lifecycle-aware của CameraX.
- Với multi-window, xem trường hợp top-resumed trên Android hỗ trợ.
- Nếu Activity bị che hoặc bị thu hồi quyền, phải xử lý việc đóng phiên camera và cập nhật UI.
- Không giữ camera sau khi người dùng rời màn hình chụp ảnh chỉ vì Activity host vẫn còn STARTED.

Tại đây, **ownership của màn hình con và lifecycle của camera** có thể quan trọng hơn lifecycle của một MainActivity duy nhất.

### 16.3. Vị trí và tác vụ nền

Nếu người dùng cần vị trí **chỉ khi màn hình mở**, dừng cập nhật khi UI không còn cần. Nếu sản phẩm đòi hỏi tác vụ vị trí khi app không ở foreground, đó là yêu cầu khác với **chỉ duy trì listener qua onStop**: phải tuân thủ permission, foreground service/background execution và chính sách Android tương ứng.

**Không giả định yêu cầu quyền background là mặc định hợp lệ** cho mọi ứng dụng. Hãy giải thích mục đích, dùng API được nền tảng hỗ trợ và cân nhắc giới hạn pin/bảo mật.

## 17. Offline-first và tác vụ nền: dữ liệu sống lâu hơn Activity

Một ứng dụng bảo trì cần hoạt động khi mạng yếu phải có mô hình dữ liệu khác biến UI tạm thời.

### 17.1. Tách ba vòng đời

~~~mermaid
flowchart TD
    A["Người dùng nhập phiếu"] --> B["UI state ở Activity/Composable"]
    B --> C["Repository xác thực và lưu local"]
    C --> D{"Ghi bền vững thành công?"}
    D -->|"Không"| E["UI báo lỗi lưu, chưa được đánh dấu thành công"]
    D -->|"Có"| F["Database chứa phiếu + trạng thái chờ đồng bộ"]
    F --> G["Activity có thể stopped/destroyed"]
    F --> H["Worker đồng bộ khi hệ thống cho phép"]
    H --> I{"Server xác nhận?"}
    I -->|"Không"| J["Giữ local, ghi lỗi/retry có kiểm soát"]
    I -->|"Có"| K["Cập nhật trạng thái đã đồng bộ"]
~~~

Sơ đồ cho thấy **Activity rời màn hình không được làm biến mất phiếu đã cam kết lưu local**.

### 17.2. Khi người dùng bấm Back hoặc Home

- Back có thể pop destination hoặc finish Activity tùy task/navigation.
- Home thường đưa app/task ra nền.
- Cả hai **không** có nghĩa máy chủ đã nhận dữ liệu.
- Nếu người dùng đã bấm **Lưu**, UI chỉ báo lưu thành công khi repository xác nhận.
- Nếu có thay đổi chưa lưu, cần chính sách như **lưu nháp tự động** hoặc xác nhận trước khi rời màn hình.

### 17.3. Vì sao không khởi chạy đồng bộ trong onDestroy?

Giả sử app bắt đầu upload trong onDestroy. Nếu hệ thống kết thúc process vì thiếu RAM, callback có thể không chạy, hoặc upload bị ngắt. Nếu app muốn đồng bộ qua nhiều phiên, nên:

1. Ghi bản ghi và yêu cầu đồng bộ vào kho bền vững.
2. Dùng **WorkManager** hoặc cơ chế thích hợp cho công việc cần trì hoãn theo điều kiện.
3. Thiết kế retry, chống gửi trùng, xử lý xác nhận máy chủ.
4. Quan sát kết quả theo nguồn dữ liệu, không theo việc Activity còn tồn tại.

**WorkManager không cam kết chạy đúng một thời điểm tuyệt đối.** Nó hoạt động theo lịch và ràng buộc do hệ điều hành quyết định, vì vậy không phải cơ chế làm việc tức thời khi UI còn mở.

## 18. Kiểm thử Android Activity lifecycle có thể tái hiện

Viết bài kiểm thử với trạng thái đầu vào, hành động, callback dự kiến và cách kiểm tra dữ liệu sau thao tác.

### 18.1. Ma trận kiểm thử

| ID | Điều kiện đầu | Thao tác | Kỳ vọng kiểm tra |
|---|---|---|---|
| LC-01 | Chưa chạy app | Mở launcher Activity | Có **onCreate/onStart/onResume**, UI hiển thị |
| LC-02 | Activity resumed | Bấm Home | Thường thấy **onPause/onStop**; không tự giả định onDestroy |
| LC-03 | Activity stopped, process còn | Mở lại từ Recents | Thường **onRestart/onStart/onResume** |
| LC-04 | Activity con đang trên cùng | Back | Activity con kết thúc theo navigation, Activity trước quay lại |
| LC-05 | Activity có thể tái tạo cấu hình | Xoay màn hình | Activity instance có thể bị tạo lại; state UI nhỏ được khôi phục nếu thiết kế |
| LC-06 | Đang nhập form | Hiển thị Activity/dialog che một phần | Có thể **onPause** mà chưa **onStop** |
| LC-07 | App đang nền | Hệ thống kết thúc process theo kịch bản test | App phục hồi đúng dữ liệu bền vững; không dựa onDestroy |
| LC-08 | Có collector Flow hiển thị danh sách | Chuyển nền rồi quay lại | Collector lifecycle-aware dừng/hoạt động lại hợp lý |
| LC-09 | Đang dùng camera | Chuyển nền/thu hồi quyền | Tài nguyên được giải phóng/khôi phục theo chính sách |
| LC-10 | Đã lưu phiếu offline | Home/Back, mở lại app | Phiếu local còn, trạng thái đồng bộ trung thực |
| LC-11 | Lưu vào storage thất bại | Bấm Lưu | Hiển thị lỗi; không đánh dấu SavedLocally |
| LC-12 | Hệ thống thay đổi cỡ chữ/ngôn ngữ | Quan sát tái tạo | Bố cục cập nhật và state không mất |
| LC-13 | App chạy multi-window | Chuyển focus giữa hai cửa sổ | Không suy rằng Activity RESUMED luôn là top/focused |
| LC-14 | Người dùng force-stop | Mở ứng dụng trở lại | Đây là ca khởi động lại riêng, không dùng làm bằng chứng hệ thống restore Bundle |
| LC-15 | App có WorkManager chờ mạng | Chuyển nền khi mất mạng, sau đó có mạng | Work chạy theo điều kiện; dữ liệu vẫn còn trước khi server xác nhận |

**Khi chưa chạy một ca, ghi NOT RUN**, không đánh dấu PASS chỉ vì ví dụ Kotlin có thể biên dịch.

### 18.2. Kiểm thử process death cho đúng ý nghĩa

Trên Android Emulator hoặc điện thoại thử nghiệm:

1. Mở app và tạo **dữ liệu đã được lưu local**.
2. Đưa app vào nền bằng Home; xác nhận phiên bản đã lưu.
3. Dùng công cụ kiểm thử thích hợp để yêu cầu hệ thống kết thúc **background process** hoặc tạo áp lực tài nguyên.
4. Mở lại task/app; kiểm tra bản ghi đã lưu được đọc lại.
5. So sánh log để xem Activity instance mới được tạo như thế nào.

**Không đánh đồng** các phương pháp:

- Tùy chọn developer **Don't keep activities** buộc Activity bị hủy khi rời, hữu ích để phát hiện lỗi recreation nhưng **không mô phỏng đầy đủ process death**.
- **am kill** đối với process nền và thực tế hệ thống thu hồi bộ nhớ có hành vi phụ thuộc điều kiện.
- **am force-stop** có ý nghĩa khác, ảnh hưởng cả trạng thái stopped của package và công việc nền; không thay cho test hệ thống phục hồi task/state.

Nếu kiểm thử yêu cầu **Bundle** được restore, phải thiết kế phương pháp phù hợp với cách Android lưu state, không dùng force-stop rồi kết luận chức năng saved state sai.

### 18.3. Ghi log theo callback

Dùng ví dụ **LifecycleLabActivity** và Logcat để ghi lại:

~~~text
Thiết bị: [emulator hoặc model thật]
Android: [version/API]
Build: [commit, debug/release, targetSdk]
Đường vào: launcher / notification / deep link
Trạng thái trước: [Activity/foreground/background]
Hành động: [Home, Back, rotation, lock, ...]
Callback quan sát: [dòng log kèm thời điểm]
Kỳ vọng: [theo hành vi/thiết kế]
Thực tế: [kết quả]
Trạng thái: PASS / FAIL / BLOCKED / NOT RUN
Bằng chứng: [log/ảnh/video đã loại dữ liệu nhạy cảm]
~~~

Báo cáo cần ghi **đường vào và phiên bản Android**, vì một thao tác Back từ root launcher không nhất thiết giống Back từ Activity con hoặc deep link.

## 19. Các lỗi phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi onCreate chỉ chạy một lần cho cả đời app | Khởi tạo trùng hoặc mất state khi recreate | Viết code chịu được nhiều Activity instance |
| Dùng biến Activity để giữ phiếu chưa đồng bộ | Mất khi recreation/process death | Repository + lưu bền vững |
| Lưu dữ liệu chỉ trong onDestroy | Mất dữ liệu khi callback không chạy | Cam kết ghi ở thời điểm nghiệp vụ phù hợp |
| Gọi mạng/ghi file lớn trên main thread trong onPause | UI chậm, có thể ANR | I/O bất đồng bộ và storage architecture |
| Để listener hoạt động suốt khi Activity stopped | Hao pin, cập nhật UI vô ích | Ghép START/STOP hoặc lifecycle-aware API |
| Mỗi onStart lại launch collector không hủy | Collector trùng, xử lý nhiều lần | repeatOnLifecycle trong scope đúng |
| Coi onResume luôn là cửa sổ có focus duy nhất | Tranh chấp camera trong multi-window | Xử lý top-resumed/camera lifecycle phù hợp |
| Cho rằng onPause luôn kéo theo onStop | Sai với Activity vẫn hiển thị một phần | Phân biệt paused và stopped |
| Cho rằng onDestroy luôn chạy khi process chết | Không có callback cuối cùng đáng tin cậy | Dọn/tự lưu qua cơ chế thích hợp |
| Dùng ViewModel như database | Mất khi process chết | SavedStateHandle cho state nhỏ; DB cho nghiệp vụ |
| Đưa bitmap hoặc danh sách lớn vào Bundle | TransactionTooLarge hoặc lỗi hệ thống | Lưu ID/trạng thái nhỏ; dữ liệu lớn ở storage |
| Chặn config change để tránh sửa lỗi state | UI có thể sai locale/font/kích thước | Khôi phục state đúng, test cấu hình |
| Đặt request permission trong onResume không điều kiện | Lặp yêu cầu, trải nghiệm kém | Yêu cầu khi có hành động/ngữ cảnh phù hợp |
| Mở camera mọi onResume và không nhả khi cần | Tranh chấp phần cứng, hao pin | CameraX/lifecycle/top-resumed và cleanup |
| Chạy đồng bộ nền qua Activity coroutine | Công việc chết theo UI/lifecycle | Lưu queue + WorkManager khi phù hợp |
| Đánh dấu “đã đồng bộ” khi Activity bị stop | Sai sự thật về trạng thái server | Chỉ xác nhận sau phản hồi máy chủ |
| Test force-stop rồi đòi Bundle phải restore | Hiểu sai cơ chế hệ thống | Phân biệt các phép thử recreation/process death |
| Chỉ nhìn callback log không xem UI/dữ liệu | Không phát hiện lỗi mất phiếu | Kết hợp log, test chức năng và dữ liệu bền vững |

## 20. Bài tập thực hành: màn hình sửa phiếu bị gián đoạn

**Bối cảnh:** Ứng dụng Android dùng **một MainActivity** và Jetpack Compose để hiển thị màn hình **Sửa phiếu #42**. Nhân viên nhập mã thiết bị, ghi chú và chụp ảnh. Ghi chú mới đang ở UI state, chưa lưu xuống database. Ứng dụng có danh sách phiếu từ repository local và dùng WorkManager để đồng bộ những bản ghi đã lưu.

### Nhiệm vụ

1. Vẽ một vòng đời Activity điển hình từ mở app → resumed → Home → stopped → mở lại từ Recents khi instance còn sống.
2. Với trường hợp người dùng xoay màn hình, hãy nêu callback nào có thể chạy ở Activity cũ và Activity mới. Vì sao không thể giữ mã phiếu chỉ bằng một **var** trong MainActivity?
3. Nếu Android thu hồi process sau khi Activity stopped, có bảo đảm **onDestroy()** được gọi không? Nêu giải pháp giữ phiếu đã lưu và ghi chú chưa lưu.
4. Chọn vị trí đúng để lưu: vị trí cuộn, ID phiếu đang mở, bản nháp quan trọng, ảnh chụp gốc, hàng đợi đồng bộ và một bộ đếm UI thử nghiệm.
5. Giải thích điểm khác nhau giữa **onPause** và **onStop** nếu một Activity kiểu dialog che một phần MainActivity.
6. Với màn hình cần quan sát danh sách phiếu, viết pseudocode dùng **repeatOnLifecycle(STARTED)** để bắt đầu và dừng collect đúng lúc.
7. Nếu người dùng mở camera, tại sao cần lưu ý **onTopResumedActivityChanged** hoặc camera lifecycle khi chạy multi-window?
8. Vì sao **rememberSaveable** không thể thay thế Room/database trong ứng dụng này?
9. Lập ít nhất **6 test case** gồm Home, Back, rotation, process death, quyền camera và offline save. Mỗi test phải có kết quả mong đợi và bằng chứng cần thu thập.
10. Hãy phân biệt thông điệp **“Đã lưu trên thiết bị”** với **“Đã đồng bộ”** khi Activity onStop nhưng mạng đang mất.

### Hướng dẫn tự đối chiếu

<details>
<summary>Chỉ mở sau khi tự thực hiện</summary>

**1.** Chuỗi thường gặp: **onCreate → onStart → onResume → onPause → onStop → onRestart → onStart → onResume**. Nếu instance/process bị hủy, không được mặc định có onRestart.

**2.** Thay đổi cấu hình có thể tạo Activity instance mới: instance cũ tạm dừng/dừng/hủy, instance mới tạo/bắt đầu/resumed. **var** của Activity cũ thuộc instance cũ; khôi phục state qua SavedStateHandle/rememberSaveable khi phù hợp, đồng thời lấy dữ liệu bền vững từ repository.

**3.** Không có callback onDestroy cuối cùng được bảo đảm khi process bị giết. Phiếu đã lưu ở DB/file bền vững; nếu ghi chú chưa lưu thật sự cần bảo vệ, thực hiện autosave hoặc lưu nháp nghiệp vụ theo chiến lược rõ. Saved instance state có thể hỗ trợ trạng thái UI nhỏ nhưng không thay cam kết lưu.

**4.** Vị trí cuộn và bộ đếm: state UI nhỏ; ID phiếu: saved state/SavedStateHandle tùy kiến trúc; phiếu và ảnh: storage bền vững; operation queue: database bền vững được worker đọc.

**5.** Activity có thể mất resumed (**onPause**) nhưng vẫn nhìn thấy một phần nên chưa stopped; công việc cần visibility và công việc cần focus phải quản lý khác nhau.

**6.** Pseudocode:

~~~kotlin
lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        repository.drafts.collect { drafts ->
            updateUi(drafts)
        }
    }
}
~~~

Đặt khối này ở vị trí tạo collector một lần cho lifecycle owner, không launch một collector mới trong mỗi onStart.

**7.** Trong multi-window có thể có nhiều Activity resumed; không suy rằng onResume là focus độc quyền. Tài nguyên camera cần theo lifecycle/API và trạng thái ưu tiên thực tế.

**8.** rememberSaveable lưu phần state nhỏ cho cơ chế khôi phục UI; bản nháp, ảnh và thao tác chờ đồng bộ phải sống qua Activity/process lifecycle và được lưu trong kho bền vững.

**9.** Ví dụ: LC-02 Home, LC-03 quay lại, LC-05 rotation, LC-07 process death, LC-09 camera permission, LC-10 offline save. Cần ghi Android version, build, thao tác, log và kết quả dữ liệu sau mở lại.

**10.** Lưu cục bộ thành công không đồng nghĩa server xác nhận; **onStop** chỉ là một callback giao diện, không quyết định trạng thái đồng bộ.

</details>

## 21. Checklist triển khai Activity lifecycle

- [ ] Mô tả đúng các callback **onCreate/onStart/onResume/onPause/onStop/onRestart/onDestroy**.
- [ ] Không nhầm **Activity**, **task/back stack**, **process** và **ViewModel**.
- [ ] Tách khởi tạo UI, quan sát dữ liệu khi hiển thị và tài nguyên chỉ dùng khi resumed.
- [ ] Tài nguyên được đăng ký/hủy theo cặp lifecycle và API chuyên biệt phù hợp.
- [ ] Không thực hiện I/O lớn trên main thread trong callback vòng đời.
- [ ] Không dựa vào onDestroy/onStop là thời điểm duy nhất lưu dữ liệu quan trọng.
- [ ] Dữ liệu UI nhỏ có cơ chế saved state khi cần và không làm Bundle quá lớn.
- [ ] ViewModel giữ state qua config change, nhưng không được nhầm thành lưu bền vững.
- [ ] Repository/database lưu bản nháp và operation queue cần sống qua process death.
- [ ] Compose sử dụng effect và lifecycle-aware collection thay vì side effect lặp khi recomposition.
- [ ] Quyền camera/location được kiểm tra lại theo kết quả thực tế, không mặc định tồn tại suốt.
- [ ] Đã xét multi-window, top-resumed và Activity chỉ bị che một phần.
- [ ] App không báo **đã đồng bộ** khi mới lưu cục bộ hoặc chỉ chuyển sang background.
- [ ] Có test chuyển Home/Recents, Back, thay đổi cấu hình, process recreation, thiếu mạng.
- [ ] Có log trên emulator và thiết bị Android thật; kết quả không chứa dữ liệu nhạy cảm.
- [ ] Có phân biệt NOT RUN, BLOCKED, FAIL và PASS trong báo cáo kiểm thử.

## 22. Tài liệu Android để tiếp tục nghiên cứu

Các API lifecycle và mức độ khôi phục có thể phụ thuộc phiên bản Android, AndroidX và targetSdk của dự án. Nên đối chiếu khi triển khai:

- [Android Developers — The activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle): ý nghĩa callback và trạng thái Activity.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): sự khác biệt giữa ViewModel, saved state và dữ liệu bền vững.
- [Android Developers — Lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/lifecycle): LifecycleOwner và quan sát vòng đời.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): lưu và quản lý state trong Compose.
- [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving): rememberSaveable, SavedStateHandle và khôi phục state.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền vững theo điều kiện.

**Kết luận:** Vòng đời Activity là tập hợp tín hiệu giúp ứng dụng Android quản lý giao diện và tài nguyên khi người dùng chuyển giữa các trạng thái **tạo → hiển thị → tương tác → tạm dừng → không còn hiển thị → hủy**. Không callback đơn lẻ nào bảo đảm dữ liệu người dùng an toàn qua mọi tình huống. Chất lượng ứng dụng nằm ở việc **dùng callback đúng trách nhiệm, quan sát lifecycle một cách có kiểm soát và lưu dữ liệu nghiệp vụ ở tầng bền vững độc lập với Activity**, kể cả khi app làm việc ngoại tuyến hoặc hệ điều hành thu hồi process.
