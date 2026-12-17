# Task, back stack và cách người dùng quay lại màn hình trước

> **Chương:** Nền tảng Android  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS; sử dụng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **task**, **Activity**, **Activity back stack** và **Navigation back stack**; phân biệt chúng với tiến trình ứng dụng và lịch sử màn hình do ứng dụng tự quản lý.
2. Dự đoán hành vi của **Back**, **Up**, **Home** và **Recents** với một chuỗi màn hình cụ thể.
3. Hiểu sự khác biệt giữa việc tạo Activity mới và chuyển destination trong một Activity dùng **Jetpack Navigation**.
4. Chọn cách điều hướng phù hợp khi mở ứng dụng từ launcher, notification, deep link hoặc từ một ứng dụng khác.
5. Nhận biết tác động của **launchMode**, **Intent flags** và **onNewIntent()**, đặc biệt khi có nhiều instance.
6. Xử lý nút/gesture Back theo API hiện đại, hỗ trợ **predictive back** và tránh chặn hành vi hệ thống không cần thiết.
7. Kiểm thử vòng đời, khôi phục dữ liệu, quyền truy cập, trạng thái ngoại tuyến và các tình huống Back không làm mất công việc người dùng.

## 1. Tình huống khởi đầu: “Quay lại” thực sự quay về đâu?

Giả sử một ứng dụng quản lý phiếu bảo trì trên Android có luồng:

**Danh sách phiếu → Chi tiết phiếu → Sửa phiếu → Chọn ảnh.**

Người dùng đang ở màn hình **Chọn ảnh** và thực hiện thao tác Back. Có ít nhất ba khả năng tùy cách ứng dụng được thiết kế:

- Nếu chọn ảnh là một **màn hình nội bộ** được đưa vào back stack, Back thường đóng màn hình đó và trở về **Sửa phiếu**.
- Nếu chọn ảnh được mở bằng một **Activity của ứng dụng khác**, Back có thể đưa người dùng về Activity đã gọi nó, trong một lịch sử nhiệm vụ có thể bao gồm Activity từ nhiều ứng dụng.
- Nếu giao diện chọn ảnh là một **dialog/bottom sheet** đang hiển thị, Back thường đóng lớp giao diện này trước khi rời màn hình cha.

Vậy Back không có nghĩa “luôn mở Activity có tên MainActivity”, không có nghĩa “luôn trở về trang chủ”, và cũng không đồng nghĩa “đóng toàn bộ ứng dụng”.

Để xử lý đúng, lập trình viên phải biết **màn hình hiện tại nằm trong stack nào**, thao tác điều hướng được tạo bằng cơ chế nào, và có giao diện tạm thời nào đang chặn Back không.

## 2. Bốn khái niệm nền tảng

### 2.1. Activity

**Activity** là thành phần Android cung cấp một điểm vào có giao diện tương tác. Một Activity có vòng đời như **onCreate**, **onStart**, **onResume**, **onPause**, **onStop**, **onDestroy**. Activity không nhất thiết tương đương một trang trong ứng dụng:

- Ứng dụng cũ hoặc đa Activity có thể dùng một Activity cho từng màn hình.
- Ứng dụng hiện đại thường dùng **một Activity** và nhiều **destination** được hiển thị bằng Fragment hoặc Jetpack Compose.

Ví dụ **MainActivity** có thể chứa cả danh sách, chi tiết và màn hình sửa phiếu. Chuyển giữa ba màn hình đó không bắt buộc tạo ba Activity.

### 2.2. Task

**Task** là đơn vị mà Android tổ chức các Activity liên quan đến một công việc người dùng. Một task có thể chứa Activity của **nhiều ứng dụng**, chẳng hạn ứng dụng bảo trì mở giao diện của một ứng dụng khác để chọn nội dung.

Hệ thống có thể đưa task ra nền rồi khôi phục nó khi người dùng chọn lại từ launcher hoặc Recents. Task có danh tính/lịch sử riêng; không nên coi task là tiến trình (**process**) hay một đối tượng singleton của ứng dụng.

### 2.3. Activity back stack

Trong một task, các Activity thường được tổ chức theo nguyên tắc **LIFO — vào sau, ra trước**:

~~~text
Task của ứng dụng bảo trì

ĐÁY                                     ĐỈNH
[DanhSachActivity] -> [ChiTietActivity] -> [SuaPhieuActivity]
                                               ^
                                          đang hiển thị
~~~

Nếu ứng dụng dùng các Activity độc lập và quy tắc mặc định, Back ở **SuaPhieuActivity** đưa người dùng về **ChiTietActivity**, đồng thời Activity trên cùng thường bị finish và loại khỏi stack. Hệ thống không cần giữ toàn bộ các Activity ở trạng thái **onResume** cùng lúc.

Một Activity có thể được tạo nhiều instance, vì vậy stack còn có thể chứa các instance lặp lại của cùng một class.

### 2.4. Navigation back stack

**Jetpack Navigation** lưu lịch sử **destination** trong **NavController**. Khi ứng dụng dùng một Activity, stack này có thể chỉ nằm **bên trong MainActivity**, không tạo thêm Activity của hệ thống.

Ví dụ:

~~~text
Activity back stack của task:
[MainActivity]

Navigation back stack bên trong MainActivity:
[DanhSach] -> [ChiTiet/42] -> [SuaPhieu/42]
                                   ^
                            destination hiện tại
~~~

Back ở **SuaPhieu/42** thường **pop destination** về **ChiTiet/42**. MainActivity vẫn là Activity duy nhất. Khi đã về destination gốc và không còn lịch sử nội bộ cần pop, Back có thể được chuyển đến hệ thống để xử lý task.

**Quy tắc nhớ nhanh:** task chứa Activity; Activity có thể chứa NavHost; NavHost quản lý destination. Đừng dùng từ “back stack” mà không xác định đang nói tới tầng nào.

### Sơ đồ quan hệ

~~~mermaid
flowchart TD
    A["Android quản lý task"] --> B["Activity back stack"]
    B --> C["Activity A"]
    B --> D["MainActivity"]
    D --> E["NavHost / NavController"]
    E --> F["Destination: Danh sách"]
    E --> G["Destination: Chi tiết"]
    E --> H["Destination: Sửa phiếu"]
    D --> I["Dialog / sheet / UI tạm thời"]
~~~

Sơ đồ thể hiện **quan hệ khái niệm**, không có nghĩa Android tự động tạo tất cả các thành phần cùng lúc hoặc một NavHost luôn giữ mọi destination ở trạng thái đang render.

## 3. Back, Up, Home và Recents khác nhau thế nào?

| Thao tác | Vị trí/nguồn | Ý nghĩa chung | Có thể xảy ra |
|---|---|---|---|
| **System Back** | Nút điều hướng hoặc cử chỉ cạnh màn hình | Trở lại bước trước trong lịch sử tương tác; nếu hết lịch sử nội bộ, hệ thống xử lý cấp Activity/task | Pop destination, đóng Activity, đóng lớp UI tạm thời hoặc đưa task ra nền ở root phù hợp |
| **Up** | Mũi tên trên thanh công cụ của ứng dụng | Đi lên trong cấu trúc điều hướng của **chính ứng dụng** | Quay lại màn hình cha, tái tạo đường đi trong app khi cần |
| **Home** | Điều hướng hệ thống | Đưa người dùng về màn hình chính của thiết bị | Task ứng dụng chuyển nền; không có nghĩa đã finish tất cả Activity |
| **Recents** | Giao diện tác vụ gần đây | Chuyển giữa các task/cửa sổ gần đây | Đưa task được chọn lên trước với trạng thái còn được hệ thống duy trì |

### 3.1. Back theo lịch sử; Up theo cấu trúc của ứng dụng

Trong **task bình thường của chính ứng dụng**, Up và Back thường đưa người dùng về cùng destination ngay trước đó. Nhưng trường hợp **deep link từ một ứng dụng khác** làm khác biệt rõ:

- **Back:** người dùng mong trở về nơi họ đang ở trước khi mở liên kết, có thể là ứng dụng ngoài.
- **Up:** người dùng mong đi về một màn hình cha có ý nghĩa **bên trong ứng dụng đích**, ví dụ từ **Chi tiết phiếu** về **Danh sách phiếu**.

Ở destination gốc, thường **không hiển thị Up** vì Up không phải nút thoát ứng dụng. Back của hệ thống vẫn có thể đưa người dùng rời màn hình ứng dụng.

### 3.2. Home không phải Back

Nếu người dùng đang ở trang **Sửa phiếu** rồi bấm Home, task thường chuyển nền. Khi mở lại app qua launcher hoặc Recents, hệ thống có thể đưa người dùng trở lại trang **Sửa phiếu** nếu task còn được giữ.

Ngược lại, Back từ **Sửa phiếu** thường rời màn hình này theo lịch sử điều hướng. Khi đó không nên giả định “bấm Back giống bấm Home”.

### 3.3. Điều gì xảy ra khi Back ở Activity gốc?

Android có ngoại lệ quan trọng:

- Trên **Android 11 (API 30) trở xuống**, Back ở **root launcher Activity** theo hành vi hệ thống mặc định thường **finish Activity**.
- Từ **Android 12 (API 31)**, Back ở **root launcher Activity** theo hành vi mặc định có thể **đưa Activity/task ra nền** thay vì finish, giúp quay lại nhanh hơn.

**Root launcher Activity** là Activity điểm vào launcher được khai báo với **ACTION_MAIN** và **CATEGORY_LAUNCHER**. Đừng áp dụng quy tắc Android 12 này máy móc cho mọi Activity hoặc tình huống deep link. Hành vi thực tế còn phụ thuộc phiên bản Android, cấu hình task, cách launch và xử lý Back tùy chỉnh.

**Hệ quả:** test “Back ở trang chủ phải gọi onDestroy()” là tiêu chí không đúng cho mọi phiên bản. Cần kiểm tra trải nghiệm mong đợi và trạng thái task, thay vì bắt Activity phải hủy.

## 4. Dự đoán stack qua từng thao tác

Xét ba Activity độc lập **A, B, C** với launch mode mặc định **standard** và không có Intent flags đặc biệt.

| Bước | Hành động | Activity stack (trái là đáy) | Đỉnh hiện tại |
|---|---|---|---|
| 1 | Mở ứng dụng từ launcher vào A | A | A |
| 2 | A gọi startActivity(B) | A → B | B |
| 3 | B gọi startActivity(C) | A → B → C | C |
| 4 | Back từ C | A → B | B |
| 5 | B gọi startActivity(C) lần nữa | A → B → C | C |
| 6 | C gọi startActivity(C) | A → B → C → C | C mới |
| 7 | Back từ C mới | A → B → C | C trước |

Điểm đáng chú ý ở bước 6: **standard** cho phép tạo thêm instance cùng class. Việc nhấn nút mở chi tiết nhiều lần có thể tạo lịch sử dài và gây trải nghiệm bất ngờ nếu không kiểm soát luồng điều hướng.

### Ví dụ Kotlin với hai Activity

~~~kotlin
// Trong Activity A:
val intent = Intent(this, DetailActivity::class.java)
startActivity(intent)

// Trong DetailActivity, khi một hành động đã hoàn tất:
finish() // Kết thúc Activity hiện tại; không tự kết thúc toàn bộ task
~~~

Đây là mã minh họa **phần thân hàm** của Activity, cần import **android.content.Intent**, project phải khai báo **DetailActivity** đúng quy định manifest.

**finish()** yêu cầu kết thúc instance Activity hiện tại. Nó không có nghĩa “đưa màn hình danh sách về top trong mọi tình huống” hoặc “xóa toàn bộ back stack”. Nếu có cấu hình task đặc biệt hoặc nhiều Activity phía dưới, kết quả phụ thuộc stack thực tế.

### Một bài kiểm tra tư duy

Nếu stack là **A → B → C**, C đã bị finish, sau đó B gọi **startActivity(D)**, stack sẽ là **A → B → D** theo quy tắc mặc định. Back ở D về **B**, không về **C**: C đã bị loại khỏi lịch sử.

## 5. Vòng đời Activity khi chuyển màn hình

Back stack không phải kho lưu giữ toàn bộ đối tượng trong bộ nhớ vĩnh viễn.

Trong đường đi đơn giản **A → B**:

1. A đang ở trạng thái người dùng tương tác.
2. Khi B được mở lên trước và che A, A thường đi qua **onPause**, rồi **onStop** nếu không còn hiển thị.
3. B đi qua các callback khởi tạo/hiển thị cần thiết và đến **onResume**.
4. Khi Back làm B bị finish, A thường trở lại qua các callback phù hợp và tiếp tục tương tác.

Thứ tự callback chính xác có thể bị ảnh hưởng bởi giao diện không che toàn màn hình, cửa sổ, đa nhiệm và tình huống hệ thống. Không dùng bảng “Activity A luôn onStop trước khi Activity B onResume” như quy tắc tuyệt đối.

### 5.1. Task ở nền không bảo đảm process còn sống

Hệ thống có thể kết thúc process của ứng dụng khi thiếu tài nguyên, dù task vẫn còn được người dùng nhìn thấy trong Recents hoặc được khôi phục sau đó. Khi quay lại, Activity có thể phải được **tạo lại**.

Vì vậy cần phân biệt:

| Thành phần dữ liệu | Cơ chế ví dụ | Phạm vi bảo đảm |
|---|---|---|
| Biến trong Activity | Thuộc tính thường | Chỉ còn khi instance/tiến trình còn sống |
| State UI ngắn hạn | onSaveInstanceState, SavedStateHandle, rememberSaveable theo tình huống | Hỗ trợ khôi phục trạng thái nhỏ khi hệ thống tái tạo trong điều kiện được hỗ trợ |
| Dữ liệu phiên được quản lý trong process | ViewModel | Qua một số thay đổi cấu hình, không tự sống sau mọi process death |
| Dữ liệu cần lưu lâu dài | Room, DataStore hoặc storage phù hợp | Khôi phục qua các phiên theo hợp đồng lưu trữ; vẫn chịu ảnh hưởng gỡ app/xóa dữ liệu |
| Công việc cần tiếp tục theo điều kiện | WorkManager khi phù hợp | Công việc bền vững theo cơ chế lập lịch, không hứa chạy tức thời |

Nếu người dùng đang sửa phiếu ngoại tuyến, **Back không được trở thành lý do khiến dữ liệu đã cam kết lưu cục bộ biến mất**. Thiết kế UI state và dữ liệu nghiệp vụ phải có chiến lược lưu riêng.

## 6. Navigation Component: back stack của destination

Trong ứng dụng Android một Activity, **Jetpack Navigation** thường được dùng để quản lý các màn hình. **NavController** sở hữu các entry cho destination; **NavHost** hiển thị phần UI ứng với entry hiện tại.

Ví dụ đồ thị:

~~~text
root graph
  ├─ danh_sach     (start destination)
  ├─ chi_tiet/{id}
  └─ sua_phieu/{id}
~~~

Dòng điều hướng:

~~~text
Ban đầu: [DanhSach]
Chạm phiếu 42:
          [DanhSach, ChiTiet(42)]
Chọn sửa:
          [DanhSach, ChiTiet(42), SuaPhieu(42)]
Back:
          [DanhSach, ChiTiet(42)]
Back:
          [DanhSach]
~~~

Các phần tử trên là **destination entries**, không phải các Activity mới.

### 6.1. navigate, popBackStack và navigateUp

- **navigate(route):** yêu cầu chuyển đến destination được xác định; tùy tùy chọn điều hướng, có thể thêm entry.
- **popBackStack():** cố gắng lấy destination ở đỉnh ra để quay đến entry phía trước; có kết quả Boolean để biết thao tác pop thành công hay không.
- **navigateUp():** thực hiện điều hướng lên theo ngữ nghĩa kiến trúc của ứng dụng; có thể có xử lý phù hợp với task và deep link.

Ví dụ biểu đạt ý tưởng trong Navigation Compose:

~~~kotlin
// Điều hướng đến chi tiết; id đã được kiểm soát và mã hóa phù hợp.
navController.navigate("chi_tiet/42")

// Trở về entry trước trong back stack nội bộ.
val popped = navController.popBackStack()

// Nút Up trên thanh công cụ.
navController.navigateUp()
~~~

Các lệnh trên là **đoạn mã trong một project đã cấu hình NavHost và NavController**; không phải chương trình chạy độc lập. Với **route có tham số**, cần dùng định nghĩa route và chiến lược mã hóa/kiểu đối số phù hợp với phiên bản Navigation thực tế; không nối trực tiếp dữ liệu người dùng tùy ý vào đường dẫn.

### 6.2. Pop về một destination xác định

Ở các phiên bản Navigation hỗ trợ overload theo route/ID, có thể yêu cầu pop về một entry mục tiêu:

~~~kotlin
navController.popBackStack(
    route = "danh_sach",
    inclusive = false
)
~~~

Với **inclusive = false**, mục tiêu **danh_sach** được giữ lại khi tìm thấy trong stack; các entry phía trên bị pop. Với **inclusive = true**, chính entry mục tiêu cũng có thể bị loại, vì vậy phải có đường tiếp tục hợp lệ.

Nếu route không tồn tại trong stack hoặc stack hiện tại khác dự kiến, kết quả không được giả định thành công. Thói quen tốt là thiết kế graph, xác định rõ luồng cần quay về và kiểm tra kết quả trong những trường hợp đặc biệt.

**Sai lầm:** khi muốn rời trang chi tiết, gọi **navigate("danh_sach")** vô điều kiện. Điều này có thể **đẩy một entry DanhSach mới lên stack**, dẫn đến lịch sử trùng lặp. Khi mục tiêu là quay lại entry cũ, cân nhắc pop hoặc tùy chọn popUpTo/singleTop phù hợp.

### 6.3. Navigation cho nhiều tab hoặc thanh điều hướng dưới

Ứng dụng có tab như **Phiếu**, **Báo cáo**, **Cá nhân** có thể muốn giữ trạng thái riêng khi chuyển qua lại. Với Navigation Component, nhóm có thể dùng cấu hình **popUpTo + saveState + restoreState + launchSingleTop** theo pattern hỗ trợ bởi phiên bản thư viện đang dùng.

Điều đó khác với việc tạo một Activity mới cho mỗi tab. Cần kiểm tra người dùng quay lại bằng Back theo cấu trúc tab đã thiết kế, thay vì vô tình đi qua hàng chục lần chọn cùng tab.

### 6.4. Fragment back stack cũng là tầng riêng

Ở ứng dụng View/Fragment, **FragmentManager** có thể lưu giao dịch thêm vào back stack qua **addToBackStack(...)**, trong khi **NavController** có thể điều phối các giao dịch đó. Không nên tự pop FragmentManager đồng thời pop NavController cho cùng một thao tác trừ khi kiến trúc yêu cầu thật và đã chứng minh không xung đột.

Tầng sở hữu navigation cần là **nguồn quyết định duy nhất** cho luồng thường xuyên để giảm lỗi double-pop.

## 7. Điều hướng từ launcher, notification, deep link và ứng dụng khác

Nguồn khởi chạy ảnh hưởng đến kỳ vọng Back/Up.

### 7.1. Từ launcher

Người dùng chạm biểu tượng ứng dụng, truy cập màn hình chính rồi mở các trang bên trong. Task thông thường có lịch sử tương ứng những gì họ đã thao tác.

**Back:** đảo ngược các bước điều hướng. Ở root launcher Activity, hành vi hệ thống phụ thuộc phiên bản như đã nêu.

### 7.2. Từ notification

Ví dụ người dùng chạm thông báo **“Phiếu 42 cần xử lý”** và đến thẳng **Chi tiết phiếu 42**. Cần quyết định:

- Đây là **một activity/destination thông thường** của app, nên Up về **Danh sách phiếu**?
- Back phải trả về **ứng dụng người dùng đang dùng trước khi chạm thông báo** hay một màn hình có sẵn trong task?
- Nếu ứng dụng đã mở một task khác, notification có tái sử dụng task hay tạo luồng riêng?

Khi tạo **PendingIntent** cho notification, cách lập task/back stack là thiết kế có chủ ý, không phải một chi tiết không quan trọng. Android cung cấp các cơ chế như **TaskStackBuilder** để tạo **synthetic back stack** trong những trường hợp thích hợp, còn Navigation Component có cơ chế deep link tương ứng. Cần theo tài liệu nền tảng và kiểm thử với app đang chạy, app bị đóng và nhiều task.

### 7.3. Deep link

Deep link có thể mở màn hình nằm sâu trong ứng dụng từ trình duyệt, email hoặc ứng dụng khác. Tùy loại link, flags, task và Navigation graph, kết quả Back/Up có thể khác với việc tự đi từ trang chủ.

**Nguyên tắc trải nghiệm:**

- **Back** nên tôn trọng ngữ cảnh người dùng đã đến từ đâu.
- **Up** nên giúp đi về cấu trúc của ứng dụng đích, ví dụ về danh sách.
- Đường link có thể được mở khi người dùng **chưa đăng nhập**: sau đăng nhập cần có đường trở lại đích hợp lệ.
- Khi nội dung không còn tồn tại hoặc không có quyền, hiển thị lỗi có đường thoát rõ; không điều hướng vào một màn hình trống.

### 7.4. Activity từ ứng dụng khác

Khi một Activity gọi ứng dụng khác qua Intent, task có thể bao gồm các Activity từ nhiều ứng dụng nếu không có quy tắc task khác can thiệp. Vì thế Back đôi khi đi qua UI của app ngoài trước khi trở về app ban đầu.

Không dùng giả định “mọi Activity trong một task đều thuộc cùng package” để thiết kế phân quyền hay xử lý giao diện.

## 8. Launch modes và Intent flags: khi nào cần can thiệp Activity stack?

Hành vi mặc định thường đủ tốt. Chỉ sửa task/stack nếu có yêu cầu cụ thể như notification, trả về màn hình gốc của một flow hoặc hạn chế tạo nhiều instance ngoài ý muốn.

### 8.1. Launch mode trong manifest

| launchMode | Tác dụng chính (mô tả rút gọn) | Ví dụ khi cần cân nhắc |
|---|---|---|
| **standard** | Mỗi lần launch thông thường tạo một instance mới | Đa số Activity |
| **singleTop** | Nếu instance đích đã ở **đỉnh task** liên quan, chuyển Intent mới đến nó qua **onNewIntent()** thay vì tạo instance mới | Tránh mở lặp cùng Activity khi đang đứng ở nó |
| **singleTask** | Theo quy tắc task affinity và khả năng tái sử dụng task, dùng một instance gốc thích hợp; nếu đã có instance, đưa task/instance liên quan lên và xử lý Activity phía trên theo quy tắc | Trường hợp đặc thù cần điều phối task |
| **singleInstance** | Activity được đặt theo mô hình task dành riêng với giới hạn Activity khác chia sẻ task | Trường hợp rất đặc thù |
| **singleInstancePerTask** | Biến thể ràng buộc instance ở gốc mỗi task và có quy tắc về nhiều task | Chỉ khi đã hiểu hành vi theo API hỗ trợ |

**Không dùng singleTask/singleInstance chỉ để sửa một lỗi Back không rõ nguyên nhân.** Chúng thay đổi mạnh cách quản lý task và có thể tạo kết quả khác mong đợi khi app được mở từ launcher/deep link/notification.

### 8.2. Intent flags thường gặp

| Flag | Ý nghĩa cốt lõi | Cảnh báo |
|---|---|---|
| **FLAG_ACTIVITY_SINGLE_TOP** | Nếu Activity đích đã ở đỉnh phù hợp, tái sử dụng và gọi onNewIntent() | Không tìm Activity đang ở sâu trong stack |
| **FLAG_ACTIVITY_CLEAR_TOP** | Nếu Activity đích đã tồn tại trong task liên quan, xóa các Activity phía trên để trở về nó | Với Activity ở mode **standard**, chính instance đích cũ có thể cũng bị thay bằng instance mới |
| **FLAG_ACTIVITY_NEW_TASK** | Yêu cầu launch trong task theo quy tắc hệ thống; có thể tái sử dụng task phù hợp | **Không đồng nghĩa luôn tạo một task hoàn toàn mới** |
| **FLAG_ACTIVITY_CLEAR_TASK** | Xóa task liên quan trước khi launch Activity mới | Cần kết hợp với **FLAG_ACTIVITY_NEW_TASK**; xóa lịch sử điều hướng nên chỉ dùng khi thật sự hợp lý |

Có thể biểu diễn một Intent minh họa:

~~~kotlin
val intent = Intent(this, ListActivity::class.java).apply {
    addFlags(
        Intent.FLAG_ACTIVITY_CLEAR_TOP or
            Intent.FLAG_ACTIVITY_SINGLE_TOP
    )
}
startActivity(intent)
~~~

Giả sử task chứa **A → ListActivity → DetailActivity**, lệnh trên có thể đưa task về instance **ListActivity** đang tồn tại và chuyển Intent mới đến nó, nếu thỏa điều kiện liên quan. **SINGLE_TOP** kết hợp giúp tránh tạo mới khi đích được đưa lên đỉnh. Nếu không có instance đích hoặc task không như giả định, kết quả cần được kiểm tra riêng.

**Không nhầm lẫn:** chỉ có **CLEAR_TOP** và Activity đích dùng **standard** thì instance cũ của đích có thể bị hủy và một instance mới được tạo để nhận Intent. Đây là khác biệt quan trọng với suy nghĩ “CLEAR_TOP luôn giữ nguyên instance đích”.

### 8.3. Khi nhận onNewIntent()

Nếu hệ thống tái sử dụng một Activity và gửi Intent mới, Activity cần cập nhật dữ liệu tương ứng:

~~~kotlin
override fun onNewIntent(intent: Intent) {
    super.onNewIntent(intent)
    setIntent(intent)

    // Đọc dữ liệu/định danh từ intent, kiểm tra hợp lệ,
    // cập nhật state hoặc điều hướng theo kiến trúc ứng dụng.
}
~~~

Ví dụ là phần thân **Activity** và phải được gắn vào lớp có quyền override. **setIntent(intent)** hỗ trợ nhất quán khi code khác đọc **getIntent()** sau đó; không thay thế xử lý dữ liệu mới. Không tin dữ liệu Intent ngoài ứng dụng mà chưa xác minh định dạng, quyền và trạng thái đăng nhập.

### 8.4. Điều hướng sau đăng xuất

Sau khi đăng xuất, người dùng không nên dùng Back để quay lại màn hình có dữ liệu nhạy cảm từ phiên trước.

Với ứng dụng nhiều Activity, có thể có tình huống dùng **NEW_TASK | CLEAR_TASK** để tạo một điểm vào đăng nhập sạch, **nhưng chỉ sau khi đã xóa/đánh dấu hết hiệu lực session và dữ liệu nhạy cảm đúng cách**. Với ứng dụng một Activity dùng Navigation, thường nên đặt lại graph hoặc pop phần lịch sử đã xác thực theo kiến trúc.

Flag không phải cơ chế bảo mật. Mọi màn hình và API phải kiểm tra trạng thái xác thực/quyền khi được mở lại; không dựa hoàn toàn vào việc “đã xóa stack”.

## 9. Mã Kotlin: dùng Navigation Compose để quay lại đúng nơi

Ví dụ sau chỉ minh họa cách định nghĩa các destination cơ bản trong project đã cài đặt **Navigation Compose** với phiên bản phù hợp. Nó không khai báo toàn bộ Activity, theme hay dependency Gradle.

~~~kotlin
@Composable
fun MaintenanceNavigation() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "danh_sach"
    ) {
        composable("danh_sach") {
            ListScreen(
                onOpenDetail = {
                    navController.navigate("chi_tiet")
                }
            )
        }

        composable("chi_tiet") {
            DetailScreen(
                onEdit = {
                    navController.navigate("sua_phieu")
                },
                onUp = {
                    navController.navigateUp()
                }
            )
        }

        composable("sua_phieu") {
            EditScreen(
                onLeave = {
                    navController.popBackStack()
                }
            )
        }
    }
}
~~~

**Giả định:** ListScreen, DetailScreen và EditScreen là các composable do dự án cung cấp với callback tương ứng; không dùng đoạn mã này như project chạy độc lập. Để đơn giản, ví dụ chưa truyền ID phiếu hay cài đặt saved state.

Từ đây:

- **DanhSach → ChiTiet → SuaPhieu** tạo ba entry của Navigation.
- Back khi ở **SuaPhieu** được NavHost/Navigation xử lý bằng cách pop entry nếu không có callback tùy chỉnh ưu tiên cao hơn.
- **onUp** cho nút thanh công cụ dùng **navigateUp()**.
- **onLeave** trong ví dụ thể hiện một hành động quay về trước có chủ đích; nếu màn hình có dữ liệu chưa lưu, cần thêm xác nhận hoặc cơ chế lưu phù hợp trước khi gọi.

**Không tạo một BackHandler ở mọi màn hình chỉ để gọi popBackStack()** nếu NavHost đã xử lý Back đúng. Callback tùy chỉnh nên chỉ xuất hiện khi có **UI cần xử lý trước**, ví dụ panel, dialog hoặc cảnh báo dữ liệu chưa lưu.

## 10. Xử lý Back tùy chỉnh trong Jetpack Compose

Một trường hợp có lý do rõ ràng là màn hình sửa phiếu **có thay đổi chưa lưu**. Người dùng bấm Back hoặc Up phải biết họ có thể mất phần đang nhập.

### 10.1. Một ví dụ giới hạn, không chặn Back vô điều kiện

~~~kotlin
@Composable
fun EditDraftScreen(
    isDirty: Boolean,
    onNavigateUp: () -> Unit
) {
    var showDiscardDialog by rememberSaveable {
        mutableStateOf(false)
    }

    // Chỉ giữ Back khi đang có thay đổi chưa lưu.
    BackHandler(enabled = isDirty && !showDiscardDialog) {
        showDiscardDialog = true
    }

    Column {
        Text("Sửa phiếu")

        TextButton(
            onClick = {
                if (isDirty) showDiscardDialog = true
                else onNavigateUp()
            }
        ) {
            Text("Quay lại")
        }

        // Các trường nhập và nút Lưu do UI thực tế cung cấp.
    }

    if (showDiscardDialog) {
        AlertDialog(
            onDismissRequest = { showDiscardDialog = false },
            title = { Text("Bỏ thay đổi?") },
            text = {
                Text("Các nội dung chưa lưu sẽ bị mất.")
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        showDiscardDialog = false
                        onNavigateUp()
                    }
                ) {
                    Text("Bỏ thay đổi")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = { showDiscardDialog = false }
                ) {
                    Text("Tiếp tục sửa")
                }
            }
        )
    }
}
~~~

**Các import cần thiết** nằm ở AndroidX Activity Compose (**BackHandler**), Compose Runtime/Saveable, Compose Material 3 và các layout tương ứng. Ví dụ giả định **onNavigateUp** thực hiện điều hướng hợp lệ từ một destination con, không ở root.

Cách vận hành:

1. Khi **isDirty = false**, Back mặc định đi qua Navigation/system; nút “Quay lại” cũng điều hướng.
2. Khi **isDirty = true**, callback chặn Back để mở dialog xác nhận.
3. Khi dialog hiện, callback tự tắt qua điều kiện **!showDiscardDialog**, để lớp dialog có thể xử lý việc đóng/gesture theo cơ chế UI của nó.
4. Xác nhận **Bỏ thay đổi** mới gọi hàm điều hướng. **Tiếp tục sửa** chỉ đóng dialog.

Hãy giữ **isDirty** theo dữ liệu biểu mẫu thật, không gán true tùy tiện chỉ vì người dùng đã chạm một ô. Với sản phẩm cần offline-first, nên cân nhắc tự lưu nháp bền vững và giải thích rõ điều gì thực sự sẽ bị mất.

### 10.2. Vì sao không gọi finish() trong mọi BackHandler?

Trong app một Activity, gọi **finish()** từ màn hình sửa có thể rời **toàn bộ Activity**, bỏ qua destination **ChiTiet** và khiến người dùng mất ngữ cảnh. **BackHandler** nên điều phối tầng UI hiện tại, còn NavController giữ trách nhiệm quản lý các destination.

### 10.3. OnBackPressedDispatcher trong Activity/Fragment dựa trên View

Khi dự án dùng Activity/Fragment truyền thống, AndroidX có **OnBackPressedDispatcher** và **OnBackPressedCallback**. Ví dụ ý tưởng trong Activity:

~~~kotlin
private val panelBackCallback =
    object : OnBackPressedCallback(false) {
        override fun handleOnBackPressed() {
            closeExpandedPanel()
        }
    }

// Gọi trong onCreate của ComponentActivity sau khởi tạo phù hợp:
onBackPressedDispatcher.addCallback(
    this,
    panelBackCallback
)

// Khi panel mở: panelBackCallback.isEnabled = true
// Khi panel đóng: panelBackCallback.isEnabled = false
~~~

Đây là **các mảnh mã minh họa**, cần hàm **closeExpandedPanel()** và import AndroidX phù hợp. Callback chỉ bật khi panel thực sự mở; ngoài trường hợp đó, Back được chuyển cho FragmentManager/navigation/system xử lý. Không để callback bật vĩnh viễn mà không làm gì vì sẽ khiến người dùng bị “mắc kẹt” ở màn hình.

AndroidX hỗ trợ gắn callback theo vòng đời. Nếu dùng Compose, ưu tiên **BackHandler** của Activity Compose khi phù hợp thay vì tự cài thêm cơ chế song song.

## 11. Predictive back: người dùng xem trước đích quay lại

Trên Android hiện đại, **predictive back** giúp cử chỉ vuốt Back thể hiện trước một phần đích đến hoặc hoạt ảnh chuyển đổi, giảm cảm giác không biết thao tác sẽ đưa mình đi đâu.

Về mặt ý tưởng:

~~~text
Bắt đầu vuốt cạnh màn hình
          |
          v
Xem trước đích Back (khi được hỗ trợ)
          |
     +----+-----+
     |          |
  Thả để      Hủy vuốt
  hoàn tất       |
     |          v
Đi về đích   Ở lại màn hình
~~~

### 11.1. Mốc phiên bản cần biết

- **Android 13 (API 33)** giới thiệu cơ chế predictive back.
- Trên **Android 13–14**, việc quan sát một số hoạt ảnh predictive back có thể cần bật tùy chọn nhà phát triển và cấu hình ứng dụng phù hợp.
- Từ **Android 15**, những hoạt ảnh hệ thống như **back-to-home**, **cross-activity** và **cross-task** có thể xuất hiện mặc định cho ứng dụng đã hỗ trợ/opt in; không còn dựa vào cùng tùy chọn developer cũ.
- Với ứng dụng **target Android 16 (API 36) trở lên và chạy trên Android 16 trở lên**, những thay đổi tương thích quan trọng được áp dụng: hoạt ảnh predictive back của hệ thống mặc định được bật theo chính sách áp dụng, và cơ chế cũ như **Activity.onBackPressed()** hoặc chặn **KEYCODE_BACK** không còn là đường xử lý đáng tin cậy trong điều kiện đó.

Các chi tiết phụ thuộc targetSdk, AndroidX version, manifest và UI đang mở. Khi phát hành, phải kiểm tra tài liệu thay đổi hành vi theo **target SDK thực tế**.

### 11.2. API nên dùng

| Kiến trúc | Hướng xử lý |
|---|---|
| Navigation Compose | Để **NavHost** quản lý Back mặc định; dùng **BackHandler** khi cần xử lý UI đặc biệt |
| Compose cần phản hồi theo tiến độ cử chỉ | Xem **PredictiveBackHandler** theo phiên bản AndroidX và kịch bản UI có nhu cầu |
| Activity/Fragment kiểu View | Dùng **OnBackPressedDispatcher / OnBackPressedCallback** của AndroidX phù hợp |
| Tích hợp trực tiếp API platform Android 13+ | Dùng **OnBackInvokedCallback** khi yêu cầu kiến trúc và phiên bản cho phép, hiểu cách tương tác với AndroidX |
| Muốn ghi log khi người dùng rời app | Không cài callback chặn Back chỉ để ghi log; dùng lifecycle/navigation observer phù hợp |

**Đừng dùng** override **onBackPressed()** hoặc intercept **KeyEvent.KEYCODE_BACK** làm chiến lược chính cho ứng dụng mới. Việc nuốt Back ở những callback bật thường trực còn có thể làm mất hoạt ảnh predictive back và phá thói quen điều hướng của người dùng.

### 11.3. Callback có trạng thái bật/tắt

Khi nhiều callback cùng tồn tại, callback được ưu tiên tùy cơ chế dispatcher và phạm vi UI. Trong Compose, handler **ở mức trong hơn** có thể được xét trước handler ngoài theo quy tắc thư viện; dialog và các thành phần UI đặc biệt có thể xử lý Back của chính chúng.

Hãy xác định **UI state nào thật sự cần chặn Back**, bật handler khi cần, và tắt ngay khi trạng thái đó không còn. Đây là thiết kế tốt hơn viết một handler tổng quát với hàng loạt điều kiện và luôn chặn hệ thống.

### 11.4. Opt-out chỉ dành cho chuyển tiếp có kiểm soát

Android hỗ trợ cấu hình **android:enableOnBackInvokedCallback** để điều chỉnh việc dùng cơ chế predictive back ở các Activity/ứng dụng theo quy tắc nền tảng. Một số dự án cũ dùng opt-out trong thời gian chuyển đổi.

**Không coi tắt predictive back là giải pháp lâu dài**. Tập trung nâng cấp thư viện, thay API Back cũ và kiểm tra hành vi. Cần xác minh quy tắc opt-out cho phiên bản Android/targetSdk đang triển khai.

## 12. Xử lý Back với bàn phím, dialog, sheet và quyền hệ thống

Back nên đóng **lớp UI tạm thời ở trên cùng** trước khi điều hướng rời màn hình khi cơ chế hệ thống/thư viện hỗ trợ.

| Trạng thái đang thấy | Kỳ vọng thông thường khi Back | Lưu ý |
|---|---|---|
| Bàn phím ảo (IME) đang hiện | Đóng bàn phím trước, giữ ngữ cảnh nhập | Kiểm tra trên bàn phím và bản Android mục tiêu |
| Dialog xác nhận | Đóng dialog hoặc xử lý chính sách dismiss được định nghĩa | Với hành động nguy hiểm, không mất dữ liệu âm thầm |
| Bottom sheet | Thu/đóng sheet nếu đây là lớp tạm | Không đồng thời pop trang dưới |
| Menu hoặc panel mở rộng | Đóng lớp đang mở | Chỉ bật BackHandler khi panel hiển thị |
| Form chưa lưu | Xin xác nhận bỏ thay đổi hoặc lưu nháp | Cân nhắc offline persistence và thời điểm cam kết |
| Màn hình con bình thường | Quay về entry trước | Ưu tiên Navigation/system Back |
| Root của ứng dụng | Để hệ thống xử lý task | Không tự bắt người dùng bấm “Thoát” nhiều lần |

Không thiết kế “bấm Back hai lần trong 2 giây mới được rời app” theo mặc định, đặc biệt ở root: điều đó thường trái kỳ vọng và có thể xung đột gesture navigation/predictive back.

### Trường hợp quyền camera hoặc vị trí

Một lời nhắc quyền do hệ điều hành trình bày có vòng đời và hành vi riêng. Người dùng từ chối hoặc thoát khỏi luồng cấp quyền không có nghĩa phải pop toàn bộ màn hình nghiệp vụ. App cần nhận kết quả API, hiển thị lý do/cách thay thế, giữ dữ liệu đã nhập và kiểm tra lại quyền khi tiếp tục thao tác.

## 13. Task, back stack và nghiệp vụ offline-first

Ví dụ một nhân viên đang sửa phiếu bảo trì:

~~~text
Danh sách -> Chi tiết #42 -> Sửa phiếu #42
                               |
                   (đã thay đổi ghi chú, chưa gửi server)
                               |
                        Người dùng Back
~~~

Thiết kế đúng đòi phân biệt:

1. **Dữ liệu chỉ đang trong UI state:** có thể mất nếu rời màn hình mà chưa lưu.
2. **Dữ liệu đã lưu local thành công:** phải được truy xuất từ kho lưu bền vững theo hợp đồng, dù Back pop màn hình.
3. **Dữ liệu chờ đồng bộ:** không được đánh dấu “đã đồng bộ” chỉ vì quay lại trang danh sách.
4. **Tác vụ nền:** có thể tiếp tục khi điều kiện cho phép nhưng không được gắn cứng vào sự tồn tại của Activity ở đỉnh.
5. **Kết quả server xác nhận:** khi đó mới có thể đổi trạng thái thành “Đã đồng bộ”.

**Back không phải lệnh rollback dữ liệu** trừ khi sản phẩm định nghĩa rõ một thao tác bỏ thay đổi chưa lưu. Tương tự, “đã lưu thành công” phải dựa trên kết quả repository/database, không dựa vào việc gọi **navigateUp()** hay **finish()**.

### Mô hình trạng thái minh họa

~~~kotlin
sealed interface DraftSaveState {
    object Unsaved : DraftSaveState
    object Saving : DraftSaveState
    data class SavedLocally(val localId: String) : DraftSaveState
    data class Failed(val message: String) : DraftSaveState
}
~~~

Bộ trạng thái này nói về **lưu phiếu trên máy**, không phải đồng bộ. Khi có yêu cầu đồng bộ, mô hình trạng thái đồng bộ cần được bổ sung riêng để tránh nhầm lẫn.

### Không phụ thuộc Activity để giữ công việc bền vững

Nếu yêu cầu đồng bộ phải tiếp tục sau khi người dùng rời màn hình, hãy lưu operation queue và dùng cơ chế làm việc nền như **WorkManager** nếu phù hợp. Android kiểm soát điều kiện chạy nền; không hứa “bấm Back là upload chạy ngay trong 1 giây”.

Việc một **Activity** bị finish không đồng nghĩa mọi operation đã hoàn thành; và việc một **Activity** còn trong stack không bảo đảm mạng hoặc process luôn sống.

## 14. Kiểm thử thực tế: viết trước kết quả mong đợi

Với tính năng điều hướng, chỉ nhìn ảnh chụp màn hình không đủ. Nên kiểm thử chuỗi hành động và quan sát cả nơi Back đưa người dùng tới.

### 14.1. Ma trận chính

| ID | Điều kiện | Hành động | Kết quả mong đợi |
|---|---|---|---|
| NAV-01 | Ở màn hình danh sách | Mở chi tiết rồi Back | Trở lại danh sách, không bị thêm một danh sách mới lên stack |
| NAV-02 | Ở chi tiết | Mở sửa phiếu rồi Back | Trở lại chi tiết theo luồng được thiết kế |
| NAV-03 | Ở form có thay đổi chưa lưu | Back | Có bảo vệ dữ liệu hoặc xác nhận phù hợp; không bỏ thay đổi âm thầm |
| NAV-04 | Dialog hoặc sheet mở | Back | Đóng lớp UI trên cùng, không pop hai màn hình |
| NAV-05 | Bàn phím đang mở | Back | Bàn phím và điều hướng xử lý theo kỳ vọng nền tảng |
| NAV-06 | Ở root launcher Activity | Back | Hành vi đúng với Android/targetSdk và task; thử ít nhất Android 11 và Android 12+ nếu hỗ trợ |
| NAV-07 | Task đang ở trang con | Home rồi mở lại | Trạng thái/hành trình đúng với task còn được giữ hoặc phục hồi |
| NAV-08 | Deep link mở chi tiết từ app khác | Back và Up riêng biệt | Back tôn trọng ngữ cảnh trước; Up quay về cấu trúc app |
| NAV-09 | Thông báo mở thẳng phiếu | Back/Up | Không mắc kẹt hoặc bị đưa đến trang không tồn tại |
| NAV-10 | Mở cùng Activity nhiều lần | Back liên tiếp | Số instance theo quy tắc launch, không phát sinh vòng lặp vô hạn |
| NAV-11 | Có nhiều tab | Đổi tab, mở chi tiết, Back | Lịch sử và trạng thái tab theo thiết kế |
| NAV-12 | Mất mạng rồi lưu phiếu local | Back và mở lại | Phiếu đã cam kết lưu vẫn còn, đồng bộ được biểu đạt đúng |
| NAV-13 | App bị hệ thống thu hồi process | Mở lại | Dữ liệu quan trọng được khôi phục từ lưu trữ bền vững |
| NAV-14 | Gesture predictive back đang vuốt | Bắt đầu rồi hủy cử chỉ | Không điều hướng hoặc hủy dữ liệu khi cử chỉ bị hủy |
| NAV-15 | User đăng xuất | Bấm Back | Không quay vào dữ liệu phiên cũ mà không xác thực |

Các tiêu chí là định hướng **cần được điều chỉnh theo kiến trúc ứng dụng**. Với mô hình một Activity, kiểm tra stack của destination; với nhiều Activity, kiểm tra stack Activity. Đừng lấy một tiêu chí về **finish** áp dụng cho mọi mô hình.

### 14.2. Thử trên emulator và điện thoại thật

Nên có:

- Android dùng nút Back và Android điều hướng bằng **gesture**.
- Thiết bị Android 11 hoặc thấp hơn nếu sản phẩm vẫn hỗ trợ, Android 12+, Android hiện hành mà dự án target.
- Tình huống app đang chạy, app được mở từ launcher, app được mở từ notification/deep link.
- Màn hình nhỏ, chữ lớn và trình đọc màn hình nếu sản phẩm yêu cầu.
- Mất mạng, kết thúc tiến trình theo phương pháp kiểm thử phù hợp, thiết bị thiếu tài nguyên.

Simulator/emulator hữu ích để lặp nhanh, nhưng các thao tác cử chỉ, tác động của nhà sản xuất, điều kiện nền và process death cần được kiểm tra thêm trên máy thật.

### 14.3. Quan sát task và Activity bằng công cụ

Trong môi trường debug trên thiết bị thử nghiệm, một số lệnh ADB có thể hữu ích:

~~~bash
adb devices -l

# Quan sát thông tin activity/task qua dumpsys;
# định dạng dữ liệu tùy phiên bản Android:
adb shell dumpsys activity activities
~~~

Khi dùng nhiều thiết bị, thêm **-s [serial]** để chọn đúng thiết bị. Đầu ra **dumpsys** có thể lớn, chứa thông tin liên quan đến các task/ứng dụng khác và thay đổi giữa các phiên bản OS. Nên tìm phần tương ứng package/task của ứng dụng, tránh dựa vào một nhãn nội bộ duy nhất như API ổn định.

Ngoài ra, dùng **Logcat** có filter theo process/package, theo dõi các callback vòng đời và thời điểm giao diện nhận Intent mới. Không ghi dữ liệu nhạy cảm hoặc token vào log chỉ để tìm lỗi Back.

### 14.4. Mẫu báo cáo lỗi điều hướng

~~~text
Mã lỗi: NAV-BACK-004
Thiết bị: [model]
Android / targetSdk: [phiên bản]
Kiểu điều hướng hệ thống: gesture / 3-button
Build: [commit + debug/release]
Cách mở ứng dụng: launcher / notification / deep link
Trạng thái trước lỗi: [màn hình + dialog/panel + dữ liệu chưa lưu]
Các bước tái hiện: [1, 2, 3...]
Kỳ vọng: [màn hình hoặc lớp UI cần trở về]
Thực tế: [màn hình thực tế, crash hoặc mất state]
Tần suất: [số lần thử / số lần xảy ra]
Bằng chứng: [video/log đã loại dữ liệu nhạy cảm]
~~~

Không báo chỉ “Back sai”. Thiếu **đường vào** và **stack trước đó**, người sửa lỗi có thể không tái hiện được.

## 15. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách khắc phục |
|---|---|---|
| Xem một Activity là một màn hình trong mọi ứng dụng | Một Activity có thể chứa nhiều destination | Phân biệt Activity stack và Navigation stack |
| Mọi nút quay lại đều gọi finish() | Có thể đóng cả Activity thay vì chỉ pop một destination | Giao trách nhiệm cho NavController/FragmentManager phù hợp |
| Mỗi lần quay về danh sách lại navigate sang danh sách mới | Stack chứa nhiều entry trùng nhau | Pop, popUpTo hoặc singleTop theo yêu cầu |
| Xem Home giống Back | Home đưa task ra nền, không nhất thiết pop Activity | Kiểm thử riêng hai hành động |
| Cho rằng Back ở root luôn finish Activity | Android 12+ xử lý khác root launcher trong trường hợp mặc định | Kiểm thử theo OS và đường launch |
| Cho rằng NEW_TASK luôn tạo task hoàn toàn mới | Hệ thống có thể tái sử dụng task phù hợp | Hiểu affinity/flags và xem task thực tế |
| Cho rằng CLEAR_TOP luôn giữ instance đích | Với standard, instance có thể được thay mới | Hiểu launchMode, kết hợp SINGLE_TOP khi phù hợp |
| Override onBackPressed hoặc bắt KEYCODE_BACK để xử lý mọi trường hợp | Xung đột cơ chế Back hiện đại và predictive back | Dùng AndroidX/Navigation APIs thích hợp |
| BackHandler bật vĩnh viễn và không có đường thoát | Người dùng mắc kẹt, mất hành vi hệ thống | Chỉ bật khi UI cần xử lý; tắt khi hết nhu cầu |
| Để màn hình Form mất dữ liệu vì Back | Trải nghiệm không đáng tin cậy, nhất là khi offline | Lưu nháp bền vững hoặc xác nhận bỏ thay đổi |
| Gắn upload vào onDestroy() | Callback và network không bảo đảm đủ điều kiện thực thi | Repository + cơ chế nền phù hợp |
| Sau logout vẫn cho Back vào màn hình phiên cũ | Nguy cơ lộ dữ liệu, thiếu kiểm tra quyền | Xóa session, thiết kế lại stack, kiểm tra bảo mật mọi entry |
| Chỉ kiểm tra Back từ launcher | Deep link/notification khác cấu hình task | Kiểm thử theo mọi đường vào quan trọng |
| Nhầm ViewModel giữ state qua mọi process death | ViewModel vẫn có thể mất theo process | Saved state cho UI nhỏ và storage bền vững cho nghiệp vụ |

## 16. Bài tập thực hành: thiết kế luồng phiếu bảo trì

**Tình huống giả định:** Ứng dụng Android có một **MainActivity** với Navigation Compose và ba destination:

- **DanhSach** — điểm bắt đầu.
- **ChiTiet(id)** — hiển thị thông tin phiếu.
- **SuaPhieu(id)** — sửa mã thiết bị và ghi chú.

Người dùng có thể mở **ChiTiet(42)** từ **DanhSach**, hoặc chạm **notification** để mở trực tiếp **ChiTiet(42)** khi trước đó đang dùng ứng dụng nhắn tin. Tại **SuaPhieu(42)**, ghi chú có thể thay đổi nhưng chưa lưu. Ứng dụng có lưu nháp local và cơ chế đồng bộ sau đó.

### Nhiệm vụ

1. Vẽ **Activity back stack** và **Navigation back stack** sau chuỗi: mở launcher → DanhSach → ChiTiet(42) → SuaPhieu(42).
2. Cho biết **Back** từ SuaPhieu(42) nên đi đâu khi **không có thay đổi**. Nếu **có thay đổi chưa lưu**, đề xuất luồng xử lý.
3. Khi đã về ChiTiet(42), vì sao gọi **navigate("DanhSach")** có thể không phải cách tốt nhất để quay về danh sách?
4. Phân tích kỳ vọng của **Back** và **Up** khi ChiTiet(42) được mở bằng notification/deep link từ ứng dụng khác. Những thông tin nào còn cần xác minh để biết chính xác task thực tế?
5. Giả sử một Activity **DetailActivity** có mode **singleTop** nhưng đang ở giữa stack **A → DetailActivity → C**. Nếu A hoặc C launch DetailActivity, có chắc instance cũ được tái sử dụng không? Giải thích.
6. Với task **A → B → C**, ứng dụng launch B bằng **FLAG_ACTIVITY_CLEAR_TOP** và B dùng **standard**. Kết quả có nhất thiết giữ nguyên instance B cũ không?
7. Người dùng bấm Back ở root launcher Activity trên Android 11 và Android 12. Mô tả khác biệt theo hành vi hệ thống mặc định.
8. Liệt kê bốn ca test để chứng minh người dùng không mất nháp đã **lưu trên máy** khi dùng Back, Home hoặc sau khi tiến trình bị kết thúc.
9. Tìm hai lý do không nên dùng BackHandler toàn cục để luôn gọi **finish()** trong MainActivity.

### Gợi ý tự đối chiếu

<details>
<summary>Xem gợi ý sau khi tự làm bài</summary>

1. **Activity stack:** có thể chỉ là **[MainActivity]**. **Navigation stack:** **[DanhSach, ChiTiet(42), SuaPhieu(42)]**; tùy graph thực tế có thể có entry lồng nhau.
2. Không có thay đổi: pop về **ChiTiet(42)**. Có thay đổi chưa lưu: hiển thị xác nhận hoặc lưu nháp đúng hợp đồng; không âm thầm làm mất nội dung.
3. **navigate** có thể thêm entry DanhSach khác lên stack; nếu mục tiêu là entry sẵn có thì dùng **popBackStack/popUpTo** hợp lý.
4. Back nên tôn trọng lịch sử người dùng, có thể về ứng dụng nhắn tin; Up về cấu trúc của ứng dụng bảo trì. Cần biết loại deep link, cách tạo PendingIntent, các flags, tình trạng task hiện có và cơ chế Navigation đang dùng.
5. **Không chắc.** **singleTop** chỉ tái sử dụng instance đích khi nó đã ở đỉnh task thích hợp; instance ở giữa có thể không được tái sử dụng theo điều kiện của singleTop.
6. **Không.** Với **standard**, dùng CLEAR_TOP đơn lẻ có thể xóa B cũ và tạo B mới, sau khi các Activity phía trên đã được loại bỏ. Xem kết hợp SINGLE_TOP hoặc launch mode khi thực sự cần tái sử dụng.
7. Android 11 trở xuống thường finish root launcher Activity; Android 12+ mặc định đưa task/root activity ra nền trong trường hợp áp dụng.
8. Ví dụ: lưu nháp local rồi Back; lưu local rồi Home/mở lại; lưu local rồi thử kịch bản process death/khôi phục; lưu local khi offline, Back rồi mở lại kiểm tra trạng thái **chờ đồng bộ** và dữ liệu vẫn còn.
9. **finish()** có thể bỏ qua Navigation back stack và làm người dùng rời toàn app; callback toàn cục còn có thể chặn hành vi Back/predictive back mặc định của hệ thống.

</details>

## 17. Checklist khi triển khai tính năng điều hướng

- [ ] Phân biệt rõ back stack Activity của task và back stack destination của NavController.
- [ ] Vẽ được đường đi **launcher → màn hình con → Back → root**.
- [ ] Up trên app bar có ý nghĩa theo cấu trúc ứng dụng; không xuất hiện vô lý ở root.
- [ ] Home/Recents hoạt động đúng kỳ vọng, không bị nhầm với Back.
- [ ] Các màn hình tạm như dialog, sheet và bàn phím có cơ chế đóng phù hợp.
- [ ] Không tạo lặp các entry/Activity ngoài ý muốn khi người dùng bấm nhanh.
- [ ] Không sửa launchMode hoặc dùng flags đặc biệt nếu chưa có lý do và test cụ thể.
- [ ] Đã kiểm tra CLEAR_TOP, SINGLE_TOP và onNewIntent ở những luồng sử dụng.
- [ ] Deep link và notification có Back/Up hợp lý khi app đã chạy và khi khởi chạy mới.
- [ ] Không dựa vào override onBackPressed/KEYCODE_BACK cho luồng Back hiện đại.
- [ ] Callback Back tùy chỉnh có điều kiện bật/tắt theo trạng thái UI.
- [ ] Đã thử predictive back và cử chỉ bị hủy trên thiết bị/targetSdk phù hợp.
- [ ] Dữ liệu chưa lưu được bảo vệ; dữ liệu đã lưu cục bộ không bị mất chỉ vì pop màn hình.
- [ ] Đã phân biệt ViewModel/saved state với dữ liệu cần lưu bền vững.
- [ ] Sau logout, Back không hiển thị dữ liệu phiên cũ trái phép.
- [ ] Có kiểm thử trên emulator và thiết bị thật, với các đường vào khác nhau.
- [ ] Có log/bằng chứng cho lỗi điều hướng mà không lộ dữ liệu nhạy cảm.

## 18. Tài liệu nền tảng để tự tra cứu

Các hành vi task, navigation và callback Back phụ thuộc phiên bản Android, AndroidX và targetSdk. Khi triển khai dự án thực tế, hãy kiểm tra tài liệu chính thức tương ứng:

- [Android Developers — Tasks and the back stack](https://developer.android.com/guide/components/activities/tasks-and-back-stack): khái niệm task, Activity stack, launch modes và flags.
- [Android Developers — Principles of navigation](https://developer.android.com/guide/navigation/principles): ý nghĩa Up, Back và deep link.
- [Android Developers — Navigation and the back stack](https://developer.android.com/guide/navigation/backstack): NavController, popBackStack và destination stack.
- [Android Developers — Provide custom back navigation](https://developer.android.com/guide/navigation/custom-back): BackHandler, OnBackPressedDispatcher.
- [Android Developers — Add support for predictive back gesture](https://developer.android.com/guide/navigation/custom-back/predictive-back-gesture): predictive back, callback và kiểm thử.
- [Android Developers — Behavior changes: Android 16](https://developer.android.com/about/versions/16/behavior-changes-16): những thay đổi liên quan khi target Android 16.

**Ghi nhớ:** **Task** là lịch sử Activity do hệ thống quản lý; **NavController** có thể quản lý một lịch sử destination bên trong một Activity; còn **Back** là hành vi quay lại theo ngữ cảnh người dùng, không phải lệnh đóng ứng dụng vô điều kiện. Thiết kế tốt để hệ thống/Navigation xử lý mặc định, chỉ can thiệp khi có lý do UX cụ thể, và giữ dữ liệu nghiệp vụ bền vững độc lập với việc một màn hình còn nằm trong back stack hay không.
