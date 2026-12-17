# Phân biệt vòng đời Activity với vòng đời tiến trình

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **vòng đời của một instance Activity** với **sự tồn tại và mức ưu tiên của process Android** chứa ứng dụng.
- Giải thích các callback Activity thường gặp, nhận biết trường hợp hệ điều hành kết thúc process **mà không gọi onDestroy()**.
- Xác định dữ liệu nào thuộc **trạng thái UI tạm thời**, **ViewModel**, **saved instance state**, **kho cục bộ bền vững** và **backend**.
- Thiết kế chức năng lưu phiếu ngoại tuyến, phục hồi màn hình và đồng bộ nền không phụ thuộc vào việc process luôn còn sống.
- Phân biệt **ProcessLifecycleOwner** với cơ chế quản lý process thật của Android và hiểu giới hạn của Service/WorkManager.
- Xây dựng bài kiểm thử thay đổi cấu hình, chuyển nền, giết process, khởi động lại và gửi lại yêu cầu an toàn.

## 1. Hai vòng đời tồn tại song song nhưng không đồng nhất

Trong lĩnh vực **MOBILE_APPLICATION_DEVELOPMENT**, Android SDK cung cấp vòng đời để lập trình viên phản ứng khi người dùng mở, rời hoặc quay lại màn hình. Đồng thời, hệ điều hành quản lý các **tiến trình** nhằm phân phối bộ nhớ, CPU và pin. Nhầm lẫn hai cơ chế này thường khiến ứng dụng mất bản nháp, xử lý trùng yêu cầu hoặc hiển thị sai trạng thái đồng bộ.

**Activity lifecycle** mô tả những thay đổi của **một instance Activity**, chẳng hạn được tạo, hiển thị, nhận tương tác, bị che hoặc bị hủy. Hệ thống thông báo một số chuyển đổi qua callback như **onCreate**, **onStart**, **onResume**, **onPause**, **onStop** và **onDestroy**.

**Process lifecycle**, theo nghĩa quản lý hệ điều hành, mô tả việc **process Linux chứa mã ứng dụng được tạo, tồn tại và có thể bị kết thúc**. Process có thể chứa nhiều Activity, Service, Receiver, Provider và các đối tượng khác. Android không cung cấp một cặp callback đối xứng kiểu **onProcessCreate/onProcessDestroy** mà ứng dụng luôn nhận được mỗi khi process bắt đầu hoặc kết thúc.

| Câu hỏi | Vòng đời Activity | Vòng đời tiến trình |
| --- | --- | --- |
| Đơn vị được quản lý | Một instance Activity cụ thể | Một process chạy mã ứng dụng |
| Ai phát sinh chuyển đổi? | Android theo task, navigation, configuration và UI | Android cùng cơ chế quản lý process/tài nguyên; process cũng có thể crash hoặc bị dừng |
| Callback quan sát được | onCreate, onStart, onResume, onPause, onStop, onDestroy | Không có callback kết thúc process được bảo đảm |
| Có thể tồn tại khi màn hình không hiển thị? | Instance Activity có thể ở trạng thái stopped | Process có thể vẫn sống và ở mức ưu tiên thấp hơn |
| Có thể bị thay thế nhưng process vẫn sống? | Có: recreation do cấu hình hoặc đóng/mở Activity | Có thể vẫn là process cũ |
| Có thể bị kết thúc mà Activity không nhận onDestroy? | Có | Có: hệ thống kết thúc process đột ngột |
| Dữ liệu RAM có bền vững không? | Không | Không |

**Kết luận cốt lõi:** một Activity bị hủy **không có nghĩa process đã chết**; và process bị hệ thống kết thúc **không có nghĩa Activity kịp chạy onDestroy()**.

### 1.1. Ví dụ đời thực

Ứng dụng kỹ thuật viên có màn hình nhập phiếu kiểm tra:

1. Người dùng mở phiếu, Android tạo **InspectionActivity** trong process ứng dụng.
2. Người dùng xoay thiết bị; Android có thể hủy **instance Activity cũ** và tạo instance mới **trong cùng process**.
3. Người dùng bấm Home; Activity chuyển khỏi foreground, nhưng process có thể tiếp tục tồn tại ở trạng thái cached hoặc mức ưu tiên phù hợp.
4. Một lúc sau Android cần RAM và kết thúc process đang ở nền. Ứng dụng **không được bảo đảm** nhận onDestroy tại thời điểm đó.
5. Người dùng quay lại ứng dụng; Android tạo process mới, khởi tạo app và Activity phù hợp. Bản nháp chỉ được khôi phục đáng tin nếu ứng dụng đã lưu đúng nơi trước đó.

Đối với phiếu ngoại tuyến, hai lần “quay lại màn hình” ở bước 2 và bước 5 trông có thể giống nhau với người dùng, nhưng **nguồn dữ liệu còn tồn tại** khác nhau.

## 2. Mô hình cơ bản của vòng đời Activity

Để hiểu process death, trước hết cần biết Activity làm gì trong các trạng thái thông thường.

| Callback | Ý nghĩa thực hành | Nên thực hiện | Không nên giả định |
| --- | --- | --- | --- |
| **onCreate()** | Instance Activity được tạo; nhận Bundle trạng thái khi phù hợp | Thiết lập UI, nhận dependency, khôi phục trạng thái nhỏ | Chỉ gọi đúng một lần trong toàn bộ phiên dùng app |
| **onStart()** | Activity chuyển sang trạng thái có thể nhìn thấy | Bắt đầu quan sát tài nguyên gắn với khả năng hiển thị | Activity đang nhận mọi tương tác |
| **onResume()** | Activity vào trạng thái resumed | Kích hoạt những xử lý cần trạng thái tương tác | Process vừa được tạo |
| **onPause()** | Activity rời trạng thái resumed | Tạm dừng hoạt động tương tác cần thiết | Đã đến thời điểm cuối cùng chắc chắn để ghi dữ liệu lớn |
| **onStop()** | Activity không còn hiển thị | Giải phóng tài nguyên UI và ngừng observer phù hợp | Process sẽ chết ngay sau đó |
| **onRestart()** | Activity stopped đang trở lại started | Quan sát chuyển đổi trở lại | Luôn được gọi khi người dùng mở app |
| **onDestroy()** | Instance Activity bị hủy khi lifecycle bình thường | Hủy tài nguyên gắn với instance | Callback luôn được gọi trước khi process bị kill |

Một trình tự hay gặp khi mở Activity:

~~~text
onCreate -> onStart -> onResume
~~~

Khi che màn hình và trở lại, có thể gặp:

~~~text
onPause -> onStop
onRestart -> onStart -> onResume
~~~

Khi đổi cấu hình khiến Activity được tạo lại, có thể gặp:

~~~text
Activity cũ:
  onPause -> onStop -> onDestroy

Activity mới:
  onCreate -> onStart -> onResume
~~~

Các trình tự trên là **mô hình thông dụng**, không phải cam kết thứ tự giống hệt trong mọi trường hợp; multi-window, dialog, trạng thái focus và phiên bản Android có thể làm luồng khác đi. Hơn nữa, **onSaveInstanceState()** không phải một bước cố định trong mọi luồng và thứ tự tương đối của nó với những callback khác có thể khác theo API level.

### 2.1. Sơ đồ trạng thái Activity ở mức khái niệm

~~~mermaid
stateDiagram-v2
    [*] --> Created: onCreate
    Created --> Started: onStart
    Started --> Resumed: onResume
    Resumed --> Started: onPause
    Started --> Stopped: onStop
    Stopped --> Started: onRestart / onStart
    Stopped --> Destroyed: onDestroy nếu có
    Started --> Destroyed: khi hệ thống hủy instance
    Destroyed --> [*]
~~~

Sơ đồ cố ý lược bỏ một số trạng thái/chuyển đổi; dùng nó để nắm trách nhiệm theo **instance**, không để suy ra Android luôn phát một sự kiện hủy theo đường đi này khi process bị kết thúc.

## 3. Process được Android tạo và duy trì như thế nào?

Android thường tạo một process khi cần chạy component của ứng dụng mà chưa có process tương ứng. Khi component được khởi tạo, framework nạp mã và tài nguyên, thiết lập các thành phần hệ thống liên quan và chạy những callback theo thứ tự mà nền tảng quy định.

Một process ứng dụng có thể chứa:

- **Activity** cho giao diện.
- **Service** khi ứng dụng có dịch vụ hợp lệ.
- **BroadcastReceiver** nhận sự kiện phù hợp.
- **ContentProvider** phục vụ truy cập dữ liệu qua URI.
- **Application instance**, ViewModel, singleton, các đối tượng Kotlin/Java và coroutine đang hoạt động.

**Process khác Application object.** Một lớp **android.app.Application** thường được tạo trong mỗi process ứng dụng được hệ thống khởi tạo; nó không có callback kết thúc process đáng tin cậy. Với cấu hình nhiều process, không thể cho rằng singleton hoặc trạng thái được tạo trong process A sẽ tự được chia sẻ với process B.

### 3.1. Khởi tạo process không đồng nghĩa mở một màn hình

Một process có thể được tạo vì hệ thống cần chạy Service, một receiver được phép nhận broadcast hoặc khởi tạo provider để xử lý yêu cầu. Trong các trường hợp đó, Activity có thể chưa được tạo.

Ngược lại, một Activity mới có thể được mở bên trong process đã sống từ trước. Vì vậy:

> **onCreate của Activity không phải dấu mốc khởi động process**, và việc không còn Activity hiển thị không phải bằng chứng process đã kết thúc.

Những thành phần như ContentProvider có những quy tắc khởi tạo riêng, có thể được tạo **trước Application.onCreate** trong cùng process. Không nên xây thiết kế chỉ dựa trên giả định mọi mã khởi tạo ứng dụng đã chạy trước tất cả provider.

### 3.2. Vì sao process bị kết thúc?

Hệ điều hành quản lý mức ưu tiên process theo những thành phần đang hoạt động và khả năng phục vụ người dùng. Khi thiếu tài nguyên, process ít quan trọng hơn có thể bị dừng để giải phóng bộ nhớ. Process cũng có thể bị kết thúc do crash, hành động dừng ứng dụng hoặc các cơ chế khác.

Một cách phân loại khái quát:

| Tình trạng process | Ý nghĩa thường gặp | Mức an toàn để giữ dữ liệu chỉ trong RAM |
| --- | --- | --- |
| **Foreground** | Đang phục vụ tương tác trực tiếp hoặc công việc được hệ thống đánh giá quan trọng | Vẫn không bảo đảm trước crash hoặc sự kiện bất thường |
| **Visible** | Có thành phần hiển thị, nhưng không nhất thiết ở trạng thái tương tác trực tiếp | Không phải nơi lưu bền vững |
| **Service process** | Có Service đang thực hiện công việc trong phạm vi được phép | Không mặc nhiên sống vô hạn |
| **Cached/background** | Không cần trực tiếp phục vụ tương tác hiện tại | Có thể bị hệ thống thu hồi khi cần |

Mức ưu tiên thực tế phức tạp hơn bảng này và phụ thuộc các component, phiên bản Android và trạng thái máy. Đừng coi “đang foreground” là bảo đảm tuyệt đối không chết; đừng coi “đã vào background” là sẽ bị kill ngay.

### 3.3. Android không báo trước mọi lần kill

Nếu Android kết thúc process do áp lực bộ nhớ, ứng dụng **có thể không nhận bất kỳ callback Activity/Service nào vào thời điểm kill**. Một callback thông báo áp lực bộ nhớ, khi có, cũng không phải lời hứa rằng hệ thống sẽ cho thời gian ghi một lượng dữ liệu lớn.

Không xây cơ chế lưu bản nháp dựa trên:

- onDestroy() của Activity.
- onDestroy() của Service.
- Một hàm xử lý “app exit” tự tạo.
- Một singleton dự kiến vẫn sống sau khi người dùng rời app.
- Giả định hệ thống sẽ luôn gửi broadcast trước khi process kết thúc.

Thay vào đó, ghi dữ liệu quan trọng **ngay ở những mốc nghiệp vụ cần bảo đảm**.

## 4. Bảng so sánh các kịch bản dễ nhầm

| Kịch bản | Activity có thể xảy ra điều gì? | Process có thể xảy ra điều gì? | Dữ liệu cần dựa vào đâu? |
| --- | --- | --- | --- |
| Xoay màn hình | Activity có thể bị tạo lại | Thường vẫn là process cũ | Saved UI state; ViewModel cho presentation; kho bền vững cho bản nháp |
| Đổi ngôn ngữ/kích thước cửa sổ | Có thể recreate Activity | Có thể vẫn sống | Khôi phục UI và đọc repository |
| Bấm Home | Activity thường rời resumed, có thể stopped | Có thể tiếp tục sống và bị giảm ưu tiên | Dữ liệu quan trọng đã được lưu |
| Mở Activity khác cùng app | Activity trước có thể paused/stopped | Thường cùng process nếu không cấu hình khác | Repository hoặc UI state phù hợp |
| Nhấn Back để kết thúc Activity | Instance bị finish/hủy theo luồng bình thường | Process có thể vẫn tồn tại | Chính sách lưu nháp/đóng phiếu; không trông đợi restore một Activity đã finish |
| Android thu hồi RAM khi app ở nền | Activity không nhất thiết nhận onDestroy lúc kill | Process bị kết thúc | Database/tệp, saved state có thể hỗ trợ phục hồi UI nhưng không là nguồn sự thật |
| Crash không được xử lý | Luồng callback có thể dừng đột ngột | Process thường bị kết thúc | Những dữ liệu đã commit trước lỗi |
| Người dùng force stop từ Settings | App bị đưa vào trạng thái dừng theo cơ chế nền tảng | Process bị kết thúc; công việc/trigger có điều kiện đặc biệt | Dữ liệu đã lưu; không suy luận WorkManager sẽ chạy ngay |
| Tắt rồi bật thiết bị | Các instance/process cũ không tồn tại | Process mới được tạo khi cần | Kho cục bộ bền vững + backend |
| Swipe ứng dụng khỏi Recents | Task có thể bị loại khỏi danh sách | Hành vi process phụ thuộc phiên bản/hãng/điều kiện | Không được giả định tương đương force stop hay process death |

**Quan trọng:** các thao tác người dùng **Back, Home, Recents, Force stop, swipe away** không tương đương nhau. Hãy ghi rõ thao tác trong test case, thay vì dùng một từ chung “đóng app”.

## 5. Tại sao ViewModel không giải quyết toàn bộ process death?

**ViewModel** thuộc lớp presentation; trong các luồng được hỗ trợ, nó có thể tiếp tục tồn tại khi Activity được tạo lại do thay đổi cấu hình. Đây là lợi ích lớn vì không phải tải lại mọi thứ mỗi lần xoay màn hình.

Tuy nhiên, ViewModel **nằm trong bộ nhớ của process**. Khi process kết thúc, ViewModel cũ cũng biến mất. Một ViewModel mới có thể được tạo khi app khởi động lại, nhưng biến MutableStateFlow hoặc List trong ViewModel cũ **không tự hồi sinh**.

### 5.1. Ba loại trạng thái nên tách

| Dạng dữ liệu | Ví dụ | Nơi quản lý phù hợp | Bảo đảm cần nắm |
| --- | --- | --- | --- |
| **Trạng thái trình bày sống ngắn** | Loading, animation, mục đang highlight | Compose/Activity/ViewModel | Có thể tạo lại từ dữ liệu khác |
| **Trạng thái UI nhỏ cần phục hồi** | ID phiếu đang mở, tab, vị trí cuộn, chuỗi tìm kiếm ngắn | SavedStateHandle, rememberSaveable hoặc saved instance state theo nhu cầu | Có điều kiện khôi phục; không thay cho database |
| **Dữ liệu nghiệp vụ bền vững** | Bản nháp, nội dung phiếu, hàng đợi gửi, tham chiếu ảnh | Room/SQLite, DataStore hoặc tệp phù hợp, backend | Phải có mốc ghi thành công và chính sách migration/xóa |

**SavedStateHandle** có thể giúp ViewModel mới nhận lại một số dữ liệu UI đã được lưu qua cơ chế saved state. Điều này **không có nghĩa ViewModel cũ sống lại**, và cơ chế saved state cũng không được thiết kế làm kho lưu một phiếu nhiều ảnh hoặc dữ liệu lớn.

### 5.2. Saved instance state không phải nơi lưu toàn bộ hồ sơ

Android có **onSaveInstanceState(Bundle)** và cơ chế tự lưu một số trạng thái UI. Bộ dữ liệu này phục vụ **khôi phục trạng thái màn hình**, không phải lưu trữ nghiệp vụ dài hạn.

Những giới hạn:

- Dữ liệu trong Bundle cần gọn và có dạng mà hệ thống có thể lưu/khôi phục; truyền object lớn hoặc bitmap dễ gặp giới hạn kích thước giao dịch.
- Không phải mọi trường hợp Activity kết thúc đều có saved state để khôi phục; đặc biệt khi người dùng chủ động finish một màn hình hoặc loại bỏ task.
- Thời điểm framework ghi và khôi phục trạng thái phụ thuộc vòng đời; việc gọi callback không bảo đảm dữ liệu nghiệp vụ đã được commit vào database.
- Trạng thái nhỏ có thể phục hồi **đến màn hình phù hợp** nếu hệ thống giữ thông tin task/state cần thiết; không có bảo đảm khôi phục mọi UI sau mọi kiểu kết thúc ứng dụng.

Mẫu thiết kế tốt: lưu **draftId** nhỏ bằng SavedStateHandle, còn nội dung phiếu và ảnh nằm trong repository. Khi màn hình được tạo lại, dùng draftId để đọc dữ liệu thật.

## 6. ProcessLifecycleOwner có phải vòng đời process thực sự không?

AndroidX Lifecycle cung cấp **ProcessLifecycleOwner**, một LifecycleOwner đại diện cho trạng thái foreground/background ở cấp **process ứng dụng đang chạy** theo các Activity mà thư viện theo dõi.

Nó hữu ích cho việc:

- Nhận tín hiệu ứng dụng chuyển tới foreground để làm mới UI hoặc kiểm tra dữ liệu khi phù hợp.
- Tạm dừng hoặc tiếp tục một số việc liên quan đến tương tác người dùng.
- Ghi nhận thống kê phiên sử dụng ở mức phù hợp với chính sách riêng tư.

**Nhưng ProcessLifecycleOwner không phải nguồn báo process death đáng tin cậy.** Những điểm phải nhớ:

1. **ON_CREATE** ở cấp ProcessLifecycleOwner thường được phát một lần cho process.
2. Các sự kiện **ON_START/ON_RESUME** và **ON_PAUSE/ON_STOP** phản ánh trạng thái aggregate của những Activity được theo dõi.
3. Một số sự kiện rời foreground có thể được **trì hoãn ngắn** để tránh báo sai trong trường hợp Activity recreate do cấu hình.
4. **ON_DESTROY không được dùng để báo process bị kill**; theo hợp đồng ProcessLifecycleOwner, sự kiện này không được phát như callback kết thúc process.
5. Nếu ứng dụng có nhiều process, tín hiệu chỉ phản ánh quá trình theo dõi **trong process tương ứng**, không tự tổng hợp toàn bộ các process của app.

Ví dụ ứng dụng chuyển từ Activity A sang Activity B trong cùng app: hệ thống có thể hủy/tạo Activity, nhưng xét ở cấp process, người dùng vẫn đang sử dụng ứng dụng. Không nên hiểu sự kiện **onStop của một Activity** là “cả app đã vào background”.

### 6.1. Bảng phân biệt ba người quan sát

| Cơ chế | Đơn vị phản ánh | Thích hợp cho | Không thích hợp cho |
| --- | --- | --- | --- |
| Activity LifecycleOwner | Một instance Activity | Bắt đầu/dừng observer theo UI | Xác định mọi lần process bị hệ thống kill |
| ViewModel lifecycle/scope | Một ViewModelStoreOwner và phạm vi presentation | Giữ state qua một số configuration changes | Lưu bản nháp sau process death |
| ProcessLifecycleOwner | Trạng thái foreground/background tổng hợp của các Activity trong process | Theo dõi phiên hoạt động, refresh khi trở lại app | Mốc “app sắp bị kill”, lưu dữ liệu cuối cùng |

**Không dùng onStop của ProcessLifecycleOwner để trì hoãn toàn bộ việc lưu phiếu**; có thể mất process trước khi lưu hoàn tất hoặc không nhận đúng tín hiệu trong mọi tình huống.

## 7. Vòng đời process và công việc nền: giới hạn thực tế

Nhiều đội gặp lỗi khi cho rằng “chỉ cần chuyển xử lý từ Activity sang Service thì process luôn còn sống”. Điều này không đúng.

**Service** là component chạy theo giới hạn Android, không phải process được miễn quản lý RAM hoặc một thread nền tự động. Started Service, bound Service và foreground service có trách nhiệm, quyền và chính sách khác nhau.

**WorkManager** hỗ trợ quản lý công việc có thể trì hoãn và cần tiếp tục sau những kiểu gián đoạn thông thường, trong phạm vi chính sách hệ điều hành và cấu hình app. Một công việc được enqueue có thể được lưu trong cơ chế bền vững của WorkManager, nhưng:

- Không bảo đảm chạy ngay hoặc đúng một thời điểm cố định.
- Có thể bị hoãn theo điều kiện mạng, pin, Doze, App Standby và các giới hạn hệ thống.
- Có thể bị dừng rồi thử lại; logic cần an toàn khi gọi lặp.
- Force stop có cách xử lý đặc biệt; không nên coi tương đương hệ thống thu hồi một cached process.
- Enqueue thành công **không** chứng minh backend đã nhận dữ liệu.

### 7.1. Bốn lớp trách nhiệm khi đồng bộ

~~~mermaid
flowchart LR
    UI["Activity / ViewModel"] --> UC["Use case"]
    UC --> DB["Local database + outbox"]
    UC --> SCH["WorkManager yêu cầu cơ hội chạy"]
    SCH --> WORK["Worker"]
    WORK --> DB
    WORK --> API["Backend"]
    API --> DB
    DB --> UI
~~~

- **Activity/ViewModel:** cho người dùng biết “Đã lưu cục bộ”, “Chờ đồng bộ”, “Đang gửi” hay “Đã đồng bộ”.
- **Local database/outbox:** giữ **ý định nghiệp vụ** và trạng thái đã commit, không phụ thuộc RAM của Activity.
- **Scheduler/Worker:** thử thực thi khi điều kiện cho phép; có thể được gọi lại.
- **Backend:** xác nhận nội dung đã được chấp nhận theo hợp đồng. Cần xử lý idempotency và xung đột.

Như vậy, **công việc bền vững không có nghĩa process sống mãi**; nó có nghĩa ứng dụng đã thiết kế để **có thể tiếp tục** từ trạng thái ghi được khi process mới được tạo và môi trường cho phép.

## 8. Ví dụ code: quan sát các callback Activity

Mã Kotlin sau là công cụ học để xem log; nó không tự lưu bản nháp.

~~~kotlin
package com.example.fieldinspection

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity

class InspectionActivity : ComponentActivity() {
    private val tag = "InspectionActivity"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Log.d(tag, "onCreate: saved=${savedInstanceState != null}")
    }

    override fun onStart() {
        super.onStart()
        Log.d(tag, "onStart")
    }

    override fun onResume() {
        super.onResume()
        Log.d(tag, "onResume")
    }

    override fun onPause() {
        super.onPause()
        Log.d(tag, "onPause")
    }

    override fun onStop() {
        super.onStop()
        Log.d(tag, "onStop")
    }

    override fun onSaveInstanceState(outState: Bundle) {
        Log.d(tag, "onSaveInstanceState")
        super.onSaveInstanceState(outState)
    }

    override fun onDestroy() {
        Log.d(tag, "onDestroy: finishing=$isFinishing")
        super.onDestroy()
    }
}
~~~

Nhóm nên quan sát các trường hợp:

1. Mở Activity từ launcher.
2. Bấm Home rồi quay lại.
3. Xoay màn hình (nếu Activity có thể được recreate).
4. Mở một Activity khác rồi bấm Back.
5. Đưa app vào background, mô phỏng process được hệ thống kết thúc trong điều kiện test; khôi phục và so sánh log.

**Không dùng việc thiếu log onDestroy để chẩn đoán lỗi riêng lẻ** nếu chưa xác định process, PID, trạng thái task và thao tác kiểm thử. Trong process death đột ngột, việc không có log onDestroy có thể là đúng hành vi nền tảng.

## 9. Ví dụ kiến trúc: saved draft ID + repository

Giả sử người dùng nhập phiếu kiểm tra. Mục tiêu là **không tạo bản nháp mới chỉ vì Activity được tạo lại** và **không mất phiếu khi process bị kết thúc**.

### 9.1. Các quy tắc

- Mỗi bản nháp có ID ổn định, được tạo trong local database khi giao dịch thành công.
- ViewModel giữ ID bản nháp đang mở trong SavedStateHandle để thuận tiện khôi phục màn hình.
- Nội dung phiếu (mã thiết bị, ghi chú, tham chiếu ảnh) được đọc/ghi ở repository bền vững.
- Khi khôi phục, ID trong saved state **không tự chứng minh bản ghi tồn tại**: phải kiểm tra repository.
- Trạng thái đã đồng bộ chỉ được chuyển sau xác nhận máy chủ; không dựa trên tiến trình còn sống.

### 9.2. Mẫu Kotlin rút gọn

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel

interface DraftStore {
    suspend fun exists(draftId: String): Boolean
    suspend fun createDraft(): String
    suspend fun updateNotes(draftId: String, notes: String)
}

class InspectionViewModel(
    private val savedState: SavedStateHandle,
    private val store: DraftStore
) : ViewModel() {
    suspend fun resolveDraftId(): String {
        val previous = savedState.get<String>("draft_id")
        if (previous != null && store.exists(previous)) {
            return previous
        }

        val created = store.createDraft()
        savedState["draft_id"] = created
        return created
    }

    suspend fun saveNotes(notes: String) {
        val id = resolveDraftId()
        store.updateNotes(id, notes)
        // Chỉ thông báo "Đã lưu" khi repository xác nhận ghi thành công.
    }
}
~~~

**Đây là ví dụ phân trách nhiệm, không phải một triển khai production hoàn chỉnh.** Trong dự án thực cần dependency injection, hiển thị kết quả bất đồng bộ, xử lý exception/thiếu dung lượng, chống tạo trùng khi nhiều sự kiện gọi đồng thời, cơ chế migration và chính sách khi bản nháp bị xóa ở nơi khác.

Đặc biệt, **saved state chỉ là một cách tìm lại draft ID**. Nếu người dùng mở phiếu từ danh sách hoặc backend, route có thể cung cấp ID ngay. Khi không có saved state, ứng dụng vẫn có thể tìm những bản nháp chưa hoàn thành trong kho cục bộ theo quy tắc sản phẩm.

### 9.3. Không thực hiện I/O trong callback chỉ để “cứu” dữ liệu

Nếu cần autosave ghi chú, có thể debounce thao tác nhập theo thiết kế, nhưng phải xác định rõ mốc bảo đảm **ghi đã thành công**. Ví dụ nếu người dùng nhấn “Hoàn tất” thì đừng chỉ lưu text trong StateFlow rồi lập tức hiện “Đã lưu”; use case cần đợi repository commit thành công.

Khi Activity vào onStop, bạn có thể tắt observer hoặc giải phóng camera, **không cần chờ tới onStop để bắt đầu lưu toàn bộ phiếu**. Nguyên tắc là lưu theo sự kiện nghiệp vụ với thông báo trạng thái đúng mức.

## 10. Chu trình lưu phiếu ngoại tuyến và process death

Một ứng dụng hiện trường có thể đi theo chuỗi:

~~~mermaid
sequenceDiagram
    actor U as Kỹ thuật viên
    participant A as Activity / ViewModel
    participant DB as Database + Outbox
    participant WM as WorkManager
    participant API as Backend
    U->>A: Nhập phiếu khi offline
    A->>DB: Ghi bản nháp bền vững
    DB-->>A: Commit thành công
    A-->>U: Đã lưu trên thiết bị
    U->>A: Chọn Hoàn tất
    A->>DB: Ghi trạng thái chờ + outbox trong giao dịch
    DB-->>A: Commit thành công
    A->>WM: Yêu cầu công việc gửi khi đủ điều kiện
    Note over A,WM: Android có thể dừng process ở nền
    WM->>DB: Đọc tác vụ còn chờ sau khi có cơ hội chạy
    WM->>API: Gửi với mã thao tác cố định
    alt Máy chủ xác nhận
        API-->>WM: Đã chấp nhận
        WM->>DB: Ghi trạng thái Synced
    else Mất phản hồi/lỗi tạm
        API-->>WM: Không có phản hồi chắc chắn
        WM->>DB: Giữ yêu cầu chờ xác minh/thử lại
    end
    DB-->>A: Khi UI hoạt động, đọc trạng thái thực
    A-->>U: Trạng thái cập nhật
~~~

**Hai tình huống ngắt process khác nhau:**

1. **Process bị dừng trước khi lưu DB/outbox thành công:** thao tác chưa có bảo đảm. UI không được nói “Đã lưu” trước commit; cần xử lý lỗi và xác định trải nghiệm.
2. **Process bị dừng sau khi lưu DB/outbox thành công:** khi app hoặc worker có cơ hội chạy lại, trạng thái còn trong database; worker có thể tiếp tục hoặc thử lại an toàn.

Với tệp ảnh và metadata database, một transaction SQL thường không tự bao trùm file system. Cần chiến lược ghi tệp tạm, chuyển sang vị trí bền vững, gắn ID và dọn tệp không còn được tham chiếu.

### 10.1. Tại sao cần idempotency?

Nếu backend đã nhận yêu cầu tạo phiếu nhưng kết nối bị ngắt **trước khi phản hồi đến thiết bị**, client không thể kết luận server chưa tạo bản ghi. Khi thử lại, phải dùng **mã thao tác giống lần gửi đầu** và server cần thực hiện cơ chế chống lặp phù hợp.

Không dùng chính PID, instance ID của Activity hoặc một biến RAM làm danh tính yêu cầu nghiệp vụ: những giá trị đó có thể thay đổi sau process restart.

### 10.2. Trạng thái cần hiển thị chính xác

| Trạng thái | Ý nghĩa | Người dùng nên thấy |
| --- | --- | --- |
| **Editing** | Dữ liệu đang chỉnh sửa, một phần có thể chưa commit | Đang nhập; cảnh báo khi rời nếu cần |
| **LocalSaved** | Bản nháp đã được ghi bền vững trên thiết bị | Đã lưu trên thiết bị |
| **PendingSync** | Đã có yêu cầu gửi trong hàng đợi | Chờ đồng bộ |
| **Syncing** | Một nỗ lực gửi/kiểm tra đang diễn ra | Đang đồng bộ |
| **Synced** | Backend đã xác nhận theo hợp đồng | Đã đồng bộ |
| **NeedsAuth** | Cần xác thực lại để tiếp tục | Đăng nhập lại; không tự xóa bản nháp |
| **Conflict** | Phiên bản trên máy chủ thay đổi | Cần xem và giải quyết xung đột |
| **Rejected** | Dữ liệu không được chấp nhận theo quy tắc | Cần sửa thông tin cụ thể |

**Activity onResume không được tự đặt trạng thái Synced** chỉ vì mạng đã có hoặc worker đã được enqueue. Nó phải đọc trạng thái ghi nhận đúng từ repository/backend.

## 11. WorkManager và khởi tạo lại process

Lớp UI có thể yêu cầu một công việc đồng bộ bền vững với **WorkManager**. Ví dụ Kotlin rút gọn:

~~~kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun requestInspectionSync(context: Context) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<SyncPendingWorker>()
        .setConstraints(constraints)
        .build()

    WorkManager.getInstance(context.applicationContext)
        .enqueueUniqueWork(
            "inspection-sync",
            ExistingWorkPolicy.KEEP,
            request
        )
}
~~~

Đoạn code giả định bạn đã khai báo **SyncPendingWorker**, thêm dependency WorkManager tương ứng và đã lựa chọn cách cung cấp repository/network client cho Worker. Đây là ví dụ **yêu cầu lập lịch**, không mô tả toàn bộ worker.

Đối với **ExistingWorkPolicy.KEEP**, yêu cầu mới có thể không được thêm khi unique work tương ứng còn ở trạng thái chưa hoàn tất. Vì vậy, worker và outbox phải được thiết kế phù hợp để không bỏ sót một phiếu được thêm lúc worker đang chạy; có thể cần chính sách trigger tiếp theo hoặc tổ chức hàng đợi khác, tùy yêu cầu.

**NetworkType.CONNECTED** chỉ nói có kết nối được Android nhận biết, không đảm bảo máy chủ đang truy cập được, token còn hạn hoặc upload sẽ thành công. Worker cần timeout, phân loại lỗi, retry và xác nhận backend.

### 11.1. Công việc chạy lại không có nghĩa process cũ sống lại

WorkManager có thể khôi phục/điều phối công việc khi điều kiện thỏa mãn theo hợp đồng. Khi process mới được tạo để thực thi, tất cả singleton, object và coroutine của process trước có thể không còn; Worker phải **tái tạo dependency và đọc dữ liệu đã lưu**, không trông chờ một danh sách phiếu còn trong ViewModel cũ.

Không dùng Service để giữ mã trong RAM thay cho outbox. Foreground service có điều kiện/notification và giới hạn riêng theo API level; nó cũng không tạo bảo đảm miễn nhiễm với mọi kiểu kết thúc process.

## 12. Tương tác giữa Activity, Process và Application

Một sai lầm khác là dùng đối tượng **Application** như kho dữ liệu phiên. Đối tượng Application thường sống chừng nào process tương ứng còn hoạt động, nhưng cũng mất khi process kết thúc.

### 12.1. Singleton và Application state

Ví dụ không phù hợp:

~~~kotlin
object DraftMemory {
    var pendingInspectionNotes: String = ""
}
~~~

Nếu người dùng nhập ghi chú nhưng chỉ gán vào DraftMemory, dữ liệu biến mất sau process death. Singleton có thể có ích để cache tạm **nếu không phải nguồn sự thật**; sau mỗi process start phải có phương án tải từ database hoặc backend.

### 12.2. Nhiều process làm vấn đề phức tạp hơn

Một ứng dụng có thể cấu hình một Android component chạy trong process khác bằng thuộc tính manifest tương ứng. Trong trường hợp này:

- Mỗi process có không gian bộ nhớ riêng; singleton không được tự động chia sẻ.
- Có thể có nhiều Application instance theo các process được tạo.
- ProcessLifecycleOwner quan sát foreground/background trong phạm vi process mà nó chạy.
- Truy cập cùng dữ liệu cần cơ chế phối hợp an toàn qua database, IPC/provider hoặc phương án khác.

**Không tự tách component sang process khác chỉ để tăng độ bền**. Tách process tăng chi phí giao tiếp, nhất quán dữ liệu, startup và debug, nhưng không làm dữ liệu RAM trở thành bền vững.

## 13. Cách kiểm thử chính xác thay đổi cấu hình và process death

Không thể kết luận ứng dụng chịu được process death chỉ bằng việc **xoay màn hình** hoặc bật tùy chọn **Don't keep activities**.

### 13.1. Bốn bài kiểm tra có mục đích khác nhau

| Bài kiểm tra | Cách thực hiện khái quát | Chứng minh điều gì? | Không chứng minh điều gì? |
| --- | --- | --- | --- |
| **Configuration change** | Xoay màn hình, đổi ngôn ngữ/kích thước khi phù hợp | UI có thể recreate đúng, giữ trạng thái | ViewModel/DB sống qua process death |
| **Don't keep activities** | Bật Developer options, rời Activity và quay lại | Phát hiện lỗi tái tạo Activity | Không đồng nghĩa kill toàn bộ process |
| **Process kill khi app ở nền** | Đưa app về nền, dùng công cụ test phù hợp để kết thúc process được coi có thể kill | Kiểm tra startup/restore khi object RAM bị mất | Không đại diện mọi luồng Force stop hoặc OEM policy |
| **Force stop** | Dừng ứng dụng bằng Settings hoặc công cụ tương đương | Hành vi ở trạng thái app bị force-stopped | Không tương đương hệ thống thu hồi cached process |

**Swipe khỏi Recents** không phải một phép thử process death chuẩn giữa mọi thiết bị và phiên bản Android. Tác động tới task, process và service có thể khác. Nên có thêm test trên thiết bị thật.

### 13.2. Một chuỗi lệnh ADB hỗ trợ quan sát

Ví dụ package thử nghiệm là **com.example.fieldinspection**. Chỉ chạy trên **thiết bị test và tài khoản test**, không dùng trên thiết bị người dùng thật nếu chưa được phép:

~~~bash
# Xác định thiết bị emulator hoặc điện thoại test
adb devices -l

# Xem PID hiện tại nếu process tồn tại
adb shell pidof com.example.fieldinspection

# Người kiểm thử mở app, nhập bản nháp và chờ xác nhận lưu.
# Đưa ứng dụng về Home trước khi yêu cầu hệ thống kill process.
adb shell input keyevent KEYCODE_HOME

# Yêu cầu Android kết thúc process thuộc package nếu được coi an toàn để kill.
adb shell am kill com.example.fieldinspection

# Kiểm tra PID sau thao tác (có thể không còn process).
adb shell pidof com.example.fieldinspection
~~~

**Lưu ý quan trọng:**

- **am kill** chỉ kết thúc những process ứng dụng được hệ thống đánh giá có thể kill trong điều kiện tương ứng; nó có thể không thực hiện thay đổi nếu process còn quan trọng hoặc thuộc môi trường khác.
- So sánh **PID trước/sau** và log để xác minh thực sự đã có process restart; không coi việc lệnh không báo lỗi là bằng chứng chắc chắn process đã chết.
- Sau đó đưa app trở lại bằng luồng người dùng cần test, chẳng hạn từ Recents; **khởi chạy trực tiếp một Activity bằng adb** có thể tạo một đường điều hướng khác với việc hệ thống phục hồi task.
- Khi có nhiều thiết bị, chọn serial cụ thể bằng **adb -s SERIAL** để không thao tác nhầm.
- Tùy chính sách thiết bị, cần dùng công cụ thử nghiệm Android Studio hoặc instrumentation phù hợp để tái hiện những ca khác.

**Đừng thay am kill bằng force-stop rồi kết luận đã mô phỏng một cached process bị hệ thống thu hồi.** Force stop có hành vi đặc biệt liên quan trạng thái stopped của package và giới hạn nhận tác vụ/sự kiện.

### 13.3. Quan sát những gì?

Khi test process death, ghi:

1. Build, Android API level, model, target SDK và trạng thái mạng.
2. PID trước khi rời app và sau khi mở lại.
3. Những callback Activity xuất hiện trong Logcat và sự có/không của Application initialization.
4. Draft ID, số ảnh, nội dung phiếu thực tế trong kho cục bộ.
5. Trạng thái outbox và mã thao tác trước/sau restart.
6. Trạng thái server, đặc biệt khi đã nhận thao tác nhưng client mất phản hồi.
7. Hành vi màn hình: mở lại đúng phiếu hay về danh sách, có thông báo lỗi chính xác không.

Không ghi token, thông tin khách hàng hoặc nội dung ảnh nhạy cảm trong log/test artifact. Test nên dùng dữ liệu giả hoặc dữ liệu đã được cho phép.

## 14. Ma trận kiểm thử ứng dụng ngoại tuyến

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| LIF-01 | Xoay màn hình trong khi nhập | Activity có thể recreate, nhưng các trường đã được lưu theo chính sách vẫn còn |
| LIF-02 | Home rồi quay lại khi process không chết | UI trở lại hợp lý, không tự tạo phiếu mới |
| LIF-03 | Home rồi process bị kill trước khi quay lại | Instance mới khôi phục từ repository; không phụ thuộc singleton cũ |
| LIF-04 | Process chết sau khi DB commit bản nháp | Phiếu vẫn có và có thể tiếp tục sửa |
| LIF-05 | Process chết trước khi dữ liệu thực sự commit | Không báo sai “đã lưu”; cần thông báo/khôi phục theo mốc bảo đảm |
| LIF-06 | Process chết sau commit outbox nhưng trước khi worker chạy | Yêu cầu còn chờ và được xét lại khi có cơ hội |
| LIF-07 | Server nhận phiếu nhưng phản hồi mất trước khi worker ghi Synced | Retry/đối soát không tạo bản ghi trùng |
| LIF-08 | Người dùng bấm Back kết thúc màn hình | Xử lý bản nháp theo lựa chọn sản phẩm, không dựa vào restore bắt buộc |
| LIF-09 | Bật Don't keep activities | Kiểm tra lifecycle/recreation nhưng không đánh đồng với process death |
| LIF-10 | Force stop và mở thủ công lại | Dữ liệu đã lưu tồn tại; workflow không giả định scheduler được kích hoạt ngay |
| LIF-11 | Đổi ngôn ngữ/kích thước trong màn hình phiếu | Resource/UI cập nhật và trạng thái nghiệp vụ nhất quán |
| LIF-12 | Người dùng đăng xuất khi còn phiếu chờ | Dữ liệu và token được xử lý đúng chính sách bảo mật |
| LIF-13 | Ảnh đã nhập xong nhưng chưa gắn metadata vào phiếu | Có cơ chế phát hiện/dọn hoặc khôi phục tệp mồ côi |
| LIF-14 | Thiết bị gần hết dung lượng | Lỗi ghi được hiển thị; không xác nhận lưu thành công |

Để xác minh **quy trình đồng bộ**, cần kiểm tra cả kho cục bộ và backend. Một UI không crash không chứng minh rằng phiếu không bị mất hoặc gửi trùng.

## 15. Các sai lầm thiết kế thường gặp

**“onDestroy sẽ luôn chạy khi process chết.”** Sai: Android có thể kill process mà không gọi callback đó.

**“onCreate chỉ chạy lúc ứng dụng được mở lần đầu.”** Sai: mỗi instance Activity mới có onCreate, kể cả sau recreation và process restart.

**“Activity bị hủy thì mọi singleton cũng bị xóa.”** Sai: nếu process còn sống, singleton có thể vẫn tồn tại; nhưng không nên dựa vào nó cho dữ liệu bền vững.

**“ViewModel sống qua mọi tình huống.”** Sai: nó hỗ trợ một số trường hợp thay đổi cấu hình, không sống qua process death.

**“SavedStateHandle thay database.”** Sai: trạng thái nhỏ, có điều kiện khôi phục; không dùng lưu ảnh, phiếu lớn hay hàng đợi nghiệp vụ.

**“Ứng dụng vào background là process bị kill.”** Sai: process có thể ở cache; hệ điều hành quyết định khi nào thu hồi.

**“ProcessLifecycleOwner.ON_STOP báo trước app sắp chết.”** Sai: đó là tín hiệu aggregate foreground/background, không phải callback process termination.

**“Service giữ process sống mãi mãi.”** Sai: Service vẫn bị giới hạn và process vẫn chịu quản lý.

**“WorkManager chạy ngay khi mạng được bật.”** Sai: có constraints và chính sách lập lịch; không cam kết thời điểm.

**“Force stop mô phỏng đúng low-memory kill.”** Sai: hai cơ chế có trạng thái và tác động nền khác nhau.

**“Swipe app khỏi Recents luôn kill process.”** Sai: hành vi không đồng nhất theo phiên bản và OEM.

**“Có kết nối nghĩa là đã sync.”** Sai: backend cần xác nhận; với timeout, có thể phải đối soát hoặc retry theo idempotency.

**“Dùng một process riêng cho worker sẽ bền hơn.”** Sai: mỗi process đều có thể kết thúc; yêu cầu thêm IPC/nhất quán dữ liệu.

## 16. Quy trình thiết kế tính năng có khả năng phục hồi

Với chức năng nhập phiếu kiểm tra có ảnh minh chứng, nhóm có thể thực hiện theo thứ tự:

1. **Xác định điểm lưu:** khi rời trường, nhấn Lưu nháp hay hoàn tất phiếu, dữ liệu nào phải được commit và phản hồi gì mới được gọi là thành công.
2. **Xác định nguồn sự thật:** phiếu nằm trong local database; ảnh ở tệp bền vững; mã thao tác gửi nằm trong outbox.
3. **Giữ state UI nhỏ:** draft ID, tab và bộ lọc có thể dùng SavedStateHandle hoặc cơ chế saved state tương ứng.
4. **Thiết kế luồng restore:** Activity/ViewModel mới đọc ID, kiểm tra bản ghi còn tồn tại, khôi phục và hiển thị trạng thái thực.
5. **Tách tác vụ đồng bộ khỏi UI:** WorkManager/worker đọc outbox, không phụ thuộc instance Activity.
6. **Thiết kế retry/idempotency:** giữ mã thao tác ổn định; xử lý server đã nhận nhưng client mất phản hồi.
7. **Đảm bảo dữ liệu nhạy cảm:** lưu token trong kho phù hợp, kiểm soát ảnh và xử lý logout/đổi tài khoản.
8. **Kiểm thử cả recreation lẫn process kill:** tách scenario, xác minh PID và dữ liệu.
9. **Đo và cải thiện:** theo dõi crash, thời gian restore, sự cố mất bản nháp, số thao tác trùng và tỉ lệ đồng bộ thất bại.

### 16.1. Tiêu chí nghiệm thu

- Không có quy tắc lưu phiếu quan trọng nào chỉ được thực hiện trong onDestroy/onStop.
- Activity mới có thể tái dựng màn hình từ repository mà không cần singleton RAM cũ.
- ViewModel/SavedStateHandle chỉ giữ trạng thái UI và tham chiếu nhẹ.
- Dữ liệu và outbox được commit trước khi thông báo thành công.
- Khởi động lại process không tạo phiếu mới ngoài ý định người dùng.
- Worker chạy lại không tạo yêu cầu trùng khi server đã nhận trước đó.
- Không hiển thị Synced khi chưa có xác nhận hợp lệ.
- Các test với config change, process kill, force stop và background đều được phân biệt.

## 17. Bài tập thực hành

### Bài 1 — Phân loại sự kiện

Cho các sự kiện:

1. Người dùng xoay màn hình; Activity cũ bị hủy và Activity mới được tạo.
2. Người dùng bấm Home; ứng dụng không còn hiển thị nhưng process vẫn còn.
3. Android thu hồi một process đang cached; không có log onDestroy.
4. Một receiver được phép nhận broadcast khiến process app khởi động mà không mở Activity.
5. Người dùng bấm Back, Activity kết thúc nhưng Service hợp lệ trong cùng process còn hoạt động.

Với mỗi sự kiện, chỉ ra thay đổi ở **Activity instance** và **process**, đồng thời nêu dữ liệu nào có thể mất.

### Bài 2 — Chọn nơi lưu trạng thái

Ứng dụng có: tab đang chọn, mã phiếu đang mở, nội dung ghi chú mới nhập, danh sách ảnh minh chứng, hàng đợi gửi và token đăng nhập. Hãy phân chia vào Compose state/ViewModel, SavedStateHandle, database, file hoặc kho bí mật an toàn. Nêu rõ điều kiện mới được báo “Đã lưu”.

### Bài 3 — Vì sao Don't keep activities chưa đủ?

Một lập trình viên xoay màn hình và bật Don't keep activities, thấy dữ liệu trong ViewModel vẫn xuất hiện nên tuyên bố đã xử lý process death. Hãy giải thích lỗ hổng của phép thử và đề xuất phương pháp test khác, gồm bước kiểm chứng process thực sự đã restart.

### Bài 4 — Phân biệt onStop và ProcessLifecycleOwner

Ứng dụng có Activity A mở Activity B. Activity A nhận onStop; đồng thời người dùng vẫn tương tác với Activity B. Có nên hiểu ứng dụng đã vào background và yêu cầu kết thúc session không? ProcessLifecycleOwner giúp phân biệt gì? Nó có bảo đảm gọi ON_DESTROY trước process kill không?

### Bài 5 — Retry sau mất phản hồi

Kỹ thuật viên gửi phiếu; server đã lưu nhưng kết nối mất trước khi trả kết quả. Android kết thúc process. Khi mở lại, client phải làm gì để không tạo hai phiếu? Những thông tin nào bắt buộc được lưu trước khi gửi?

### Bài 6 — Đánh giá thiết kế sai

Cho thiết kế:

~~~text
Activity:
  onCreate: tạo phiếu mới trong bộ nhớ
  onTextChange: cập nhật singleton DraftMemory
  onDestroy: ghi dữ liệu xuống DB, gọi upload

Service:
  giữ singleton DraftMemory
  gửi lại nếu app bị đóng
~~~

Hãy tìm ít nhất năm rủi ro và viết lại luồng phù hợp khi có process death hoặc mạng chập chờn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) là recreation Activity, process thường còn; (2) Activity tạm không hiển thị nhưng process vẫn sống; (3) process chết, RAM mất và onDestroy không được bảo đảm; (4) process có thể được tạo vì receiver, không cần Activity; (5) Activity kết thúc không đồng nghĩa process chết. Mọi dữ liệu chưa lưu bền vững đều có rủi ro mất.

**Bài 2:** tab và trạng thái trình bày nhỏ có thể dùng saved state; mã phiếu là ID nhỏ; nội dung ghi chú/ảnh/hàng đợi cần database và tệp; token cần kho bảo vệ phù hợp. UI chỉ báo lưu thành công sau khi repository xác nhận commit.

**Bài 3:** xoay màn hình/Don't keep activities chủ yếu thử Activity recreation; không chứng minh RAM của toàn process đã mất. Cần đưa app về nền, yêu cầu kết thúc process trong điều kiện phù hợp, kiểm tra PID và mở lại từ luồng cần test, xác minh dữ liệu trong repository.

**Bài 4:** không; onStop của A có thể xảy ra khi B đang foreground. ProcessLifecycleOwner phản ánh aggregate foreground/background của các Activity trong process; không phải cơ chế báo kill và không phát ON_DESTROY như lời hứa kết thúc process.

**Bài 5:** outbox phải giữ ID thao tác và dữ liệu đủ để gửi lại; backend phải hỗ trợ idempotency hoặc cơ chế đối soát. Khi khôi phục, client đọc outbox và retry an toàn, chỉ đổi Synced sau xác nhận phù hợp.

**Bài 6:** singleton mất khi process chết; onDestroy không đáng tin; upload không nên nằm trong callback UI; Service không sống mãi; tự tạo phiếu mới ở mỗi onCreate dẫn đến trùng khi recreation; không có trạng thái giao dịch/outbox/idempotency. Cần tạo bản nháp bền vững, lưu khi có mốc nghiệp vụ, khôi phục theo ID và dùng worker/outbox cho đồng bộ.

</details>

## Tổng kết

**Vòng đời Activity** cho biết Android quản lý **một instance giao diện** thế nào; **vòng đời tiến trình** liên quan việc process được hệ thống tạo, duy trì, giảm ưu tiên hoặc kết thúc. Hai cơ chế có liên hệ nhưng không thay thế nhau: Activity có thể bị tạo lại trong process vẫn sống, còn process có thể bị kill mà không có onDestroy. Để ứng dụng Android và sản phẩm di động nói chung giữ dữ liệu ngoại tuyến và tác vụ nền đáng tin cậy, cần tách **UI state**, **saved state**, **ViewModel**, **kho dữ liệu bền vững** và **scheduler**, đồng thời kiểm thử riêng recreation, process death và force stop. Quy tắc quan trọng nhất là **không dùng callback kết thúc vòng đời làm điểm lưu dữ liệu duy nhất**; chỉ xác nhận thành công sau khi dữ liệu đã được ghi và kiểm chứng theo đúng hợp đồng nghiệp vụ.
