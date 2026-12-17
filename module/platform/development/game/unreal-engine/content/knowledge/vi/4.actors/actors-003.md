# Vòng đời Actor từ tạo đối tượng đến BeginPlay và EndPlay

> **Trọng tâm bài học:** Phân biệt đường tạo và kết thúc của Actor, rồi đặt readiness, timer và subscription vào đúng trách nhiệm của từng instance. **Nguyên tắc cốt lõi:** BeginPlay không bảo đảm mọi đối tác đã sẵn sàng; Stop/EndPlay phải thu hồi đúng phần việc mình sở hữu, còn thời điểm thu hồi bộ nhớ cần bằng chứng khác.

## Mục tiêu học tập

- Phân biệt ba nguồn hình thành Actor: tải từ dữ liệu đã lưu, nhân bản cho Play In Editor và spawn trong World.
- Chọn đúng nơi cho mặc định, chuẩn bị dữ liệu, bắt đầu quan sát và kết thúc công việc runtime.
- Giải thích vì sao một tham chiếu hợp lệ chưa bảo đảm Actor khác đã sẵn sàng phục vụ.
- Gắn timer và subscription với chủ sở hữu, rồi dừng chúng bằng một thủ tục có thể gọi lặp an toàn.
- Đọc trace theo từng instance và từng lượt chạy, không biến một lần quan sát thành quy luật thứ tự toàn cục.
- Phân biệt kết thúc gameplay với việc UObject cuối cùng được thu hồi bộ nhớ.

## 1. Bối cảnh và phạm vi bài học

Một bảng thông tin trong khu trưng bày có thể được đặt sẵn trong Level hoặc được tạo khi khách mở một khu mới. Cả hai đều là Actor, nhưng đường đi tới lúc bắt đầu chơi không giống nhau. Khi bảng ngừng hoạt động, việc ẩn nó, ngắt nghe thông báo, rời World và thu hồi bộ nhớ cũng không phải cùng một thao tác.

Bàn thử trong bài mang tên **LifeDesk**. Nó dùng Blueprint, một World, một người chơi trong PIE và không có mạng, streaming hay SaveGame. Tình huống là bảng thông tin nghe một nguồn phát thông báo của phòng trưng bày. Không cần asset tải ngoài hoặc plugin bổ sung.

Các recipe graph và bảng kết quả dưới đây là thiết kế tham chiếu, chưa phải báo cáo đã chạy. Khi tự thực hiện, ghi phiên bản Unreal Engine và kết quả quan sát thực tế. Tài liệu khái niệm được đối chiếu với Epic UE 5.6; một số trang API liên kết của Epic hiển thị 5.5 hoặc bản hiện hành, đã được ghi rõ ở cuối bài. Đối chiếu chữ ký và node trên phiên bản đang dùng trước khi triển khai.

## 2. Có nhiều đường vào, không có một chuỗi tạo duy nhất

Đặt sẵn trong Level là cách tác giả tạo dữ liệu; nó không có nghĩa mọi lần chạy đều đi qua cùng một đường khởi tạo.

| Tình huống | Cách hiểu cần giữ |
|---|---|
| Mở bản đồ đã lưu trong một game World | Actor có dữ liệu được nạp; không phải mỗi lần đều là một lệnh SpawnActor do gameplay gọi |
| Bấm Play In Editor | Actor của Editor được nhân bản sang World chơi thử; bản runtime không phải chính đối tượng đang chỉnh trong Editor |
| Spawn khi game đang chạy | Một instance mới được tạo từ class và các tham số được truyền tại lúc spawn |
| Spawn có trì hoãn hoàn tất | Có giai đoạn đối tượng tồn tại nhưng việc construction chưa hoàn tất; phải theo đúng hợp đồng finish của đường spawn đó |

Đây là các nhánh khái quát trong [Actor Lifecycle của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6). Sơ đồ sau là bản đồ đọc, không phải mã để tự gọi các hook của engine.

```mermaid
flowchart TD
    A["Dữ liệu Actor trong map"] --> B["Tải từ package"]
    A --> C["Nhân bản vào PIE World"]
    D["Yêu cầu spawn từ class"] --> E["Tạo instance mới"]
    B --> F["PostLoad"]
    C --> G["PostDuplicate"]
    E --> H["PostActorCreated và construction"]
    F --> I["Khởi tạo các Component"]
    G --> I
    H --> I
    I --> J["BeginPlay của Actor"]
    J --> K["Bắt đầu công việc khi dữ liệu phụ thuộc sẵn sàng"]
    K --> L["Dừng việc do ứng dụng sở hữu"]
    L --> M["EndPlay khi rời vòng chơi"]
    M --> N["Dọn tài nguyên UObject ở giai đoạn phù hợp"]
```

Mũi tên từ công việc tới EndPlay không bắt buộc ứng dụng phải chủ động dừng trước. Có thể chính EndPlay gọi thủ tục dừng. Một lần ngừng quan sát thông báo cũng có thể xảy ra khi Actor vẫn tiếp tục tồn tại.

### 2.1. PostLoad không phải tên khác của constructor

Constructor thiết lập mặc định và cấu trúc nền tảng. PostLoad xử lý trường hợp dữ liệu đối tượng vừa được nạp, chẳng hạn logic tương thích dữ liệu ở native code. API PostLoad không dành cho mọi đối tượng vừa được tạo mới. Vì vậy, đặt một biến runtime chỉ trong PostLoad có thể bỏ sót đường spawn. [UObject::PostLoad](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObject/UObject/PostLoad?application_version=5.5)

Trong bài Blueprint này, bạn không ghi đè PostLoad. Mục đích biết tên hook là để đọc trace native và thiết kế hệ thống không giả định mọi Actor được sinh từ một nguồn.

### 2.2. PostActorCreated và construction không phải gameplay đã bắt đầu

PostActorCreated gắn với đường tạo Actor. Tài liệu API mô tả nó nằm trước construction script và sau khi native components đã được tạo. Không suy ra từ việc một Actor đã xuất hiện trong Editor rằng nó đã nhận BeginPlay. [AActor::PostActorCreated](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/PostActorCreated?application_version=5.5)

Construction Script thích hợp cho việc dựng hình biểu diễn theo cấu hình. Nó không phải nơi khởi động phiên nhận thông báo của LifeDesk. Một tác vụ có tác dụng phụ lâu dài, như đăng ký vào nguồn runtime, cần một điểm bắt đầu và kết thúc rõ hơn. [Construction Script](https://dev.epicgames.com/documentation/en-us/unreal-engine/construction-script-in-unreal-engine?application_version=5.6)

### 2.3. PIE là một nhánh riêng phải ghi trong báo cáo

Một trace thu được từ PIE không chứng minh đường load của bản đóng gói đã được chạy. Cũng không gộp tên của bản Editor với tên runtime rồi kết luận một instance đã BeginPlay hai lần.

Trong LifeDesk, mỗi bản ghi mang RunId, ObserverId và tên object runtime. Nếu chạy hai phiên khác nhau, cùng ObserverId vẫn chỉ là cùng vai trò trong bài, không chứng minh cùng UObject.

## 3. Giao trách nhiệm cho đúng giai đoạn

Một câu hỏi hiệu quả hơn “viết trong hàm nào?” là “lúc này dữ kiện nào đã đáng tin?”.

| Việc cần làm | Giai đoạn phù hợp trong thiết kế này | Điều không được giả định |
|---|---|---|
| Đặt giá trị mặc định và cấu hình hình học | Class Defaults, cấu trúc Component và construction theo nhu cầu | Mọi World gameplay hoặc Actor đối tác đều tồn tại |
| Chuẩn bị trạng thái của một phiên play | BeginPlay | BeginPlay của tất cả Actor khác đã hoàn tất |
| Bắt đầu nghe một nguồn cụ thể | StartObserving do ứng dụng định nghĩa, sau kiểm tra readiness | Tham chiếu khác None đã đủ điều kiện |
| Ngừng nghe trong khi vẫn giữ bảng | StopObserving do ứng dụng định nghĩa | Phải Destroy mới được ngừng |
| Dừng việc khi rời gameplay | EndPlay gọi StopObserving | Luôn còn truy cập được nguồn hoặc người chơi |
| Giải phóng tài nguyên ở tầng UObject | Theo hợp đồng native/engine tương ứng | Đây là nơi tốt để phát nốt thông báo gameplay |

BeginPlay là một native event có thể ghi đè khi play bắt đầu cho Actor. Nó là mốc của **Actor này**, không phải hàng rào sẵn sàng của toàn bộ hệ thống. [AActor::BeginPlay](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/BeginPlay?application_version=5.5)

Nếu viết C++ hoặc Blueprint kế thừa có xử lý của lớp cha, giữ đường gọi xử lý cha theo hợp đồng kế thừa. Với Blueprint con của một Blueprint đã có logic BeginPlay/EndPlay, kiểm tra Add Call to Parent Function khi cần; đừng âm thầm bỏ mất phần chuẩn bị hoặc cleanup của cha.

## 4. BeginPlay, readiness và thứ tự quan sát

Giả sử P01 là bảng đặt sẵn, S01 là bảng spawn và Source là nguồn thông báo. Dòng “P01 đã BeginPlay” chỉ chứng minh callback của P01 đã tới. Nó chưa chứng minh Source đã hoàn tất nghiệp vụ riêng.

LifeDesk tách hai trạng thái:

- **PlayReady:** graph BeginPlay của chính đối tượng đã hoàn tất bước chuẩn bị do bài quy định.
- **Observing:** bảng đã nhận một Source hợp lệ, đăng ký đúng handler và có timer của phiên quan sát.

PlayReady không có nghĩa asset nào cũng đã tải hoặc mọi đối tác đều sẵn sàng. Nó chỉ là hợp đồng nhỏ của bàn thử này.

### 4.1. Không lấy Delay làm chứng minh

“Chờ 0,2 giây rồi dùng Actor khác” là một giả định về lịch chạy. Trong bàn thử, lệnh bắt đầu quan sát kiểm tra điều kiện thực. Nếu chưa đạt, lệnh trả false và ghi BLOCKED; người thực hành xử lý nguyên nhân rồi thử lại.

Thiết kế đó giúp phân biệt hai lỗi:

1. Tham chiếu sai hoặc chưa được truyền.
2. Tham chiếu đúng nhưng đối tượng chưa cho phép sử dụng.

Không chữa lỗi thứ nhất bằng một Delay dài hơn. Không chữa lỗi thứ hai bằng việc bỏ kiểm tra.

### 4.2. Đọc thứ tự cục bộ, không áp đặt thứ tự toàn cục

Bạn có thể kiểm tra rằng trên **cùng một probe**, bản ghi BeginPlay nằm trước StartObserving thành công của phiên đó. Bạn không yêu cầu P01 BeginPlay phải nằm trước Source BeginPlay, hoặc handler P01 phải luôn được dispatcher gọi trước handler S01.

Trình tự phím do người thực hành thực hiện là một đầu vào có kiểm soát. Thứ tự giữa callback của nhiều Actor không trở thành một API chỉ vì một lần chạy đã cho cùng thứ tự.

## 5. EndPlay, Destroy và garbage collection là ba chuyện khác nhau

EndPlay cho biết Actor bị đưa ra khỏi Level/vòng play trong những tình huống tương ứng. Cleanup trong bài phải xử lý được cả việc chủ động Destroy lẫn kết thúc lượt PIE. [AActor::EndPlay](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/EndPlay?application_version=5.5)

Destroy là yêu cầu loại Actor theo cơ chế engine, không phải lời gọi C++ delete tức thời. API Destroy hiện hành mô tả việc hủy có tính trì hoãn; giá trị true còn có thể bao gồm trường hợp đã được đánh dấu hủy. Không dùng return true làm bằng chứng toàn bộ bộ nhớ đã được trả ngay. [AActor::Destroy](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/AActor/Destroy)

Garbage collection quản lý khả năng tiếp cận và thu hồi UObject. Tham chiếu được engine theo dõi khác với raw pointer không được phản chiếu; khi cần giữ hoặc kiểm tra đối tượng, phải chọn loại tham chiếu phù hợp. Đối với Blueprint trong bài, kiểm tra Is Valid trước khi gọi lên đối tượng có thể đã kết thúc. Không giữ một reference rồi coi đó là quyền tiếp tục nghiệp vụ. [Unreal Object Handling](https://dev.epicgames.com/documentation/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6)

Đừng đợi BeginDestroy mới ngắt công việc gameplay. Nó thuộc tầng dọn UObject, có thể liên quan cleanup bất đồng bộ của tài nguyên native; không phải phương án thay cho EndPlay. [UObject::BeginDestroy](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObject/UObject/BeginDestroy?application_version=5.5)

Một Actor rời gameplay cũng không luôn tương đương một instance mới sạch sẽ ở lần gặp sau. Tài liệu lifecycle có lưu ý về một số trường hợp streaming nạp lại nhanh. Bài này không bật streaming, nhưng thiết kế thật phải có chính sách tái nhập riêng, thay vì suy “đã EndPlay thì mọi biến chắc chắn trở về default”.

## 6. Quyền sở hữu của timer và subscription

LifeDesk có hai kiểu công việc:

1. Probe tự lên lịch một heartbeat để ghi dấu nó còn quan sát.
2. Probe đăng ký một handler vào Event Dispatcher của Source.

Cả hai được tạo bởi StartObserving và được thu hồi bởi StopObserving. Source không dọn hộ tất cả công việc của probe.

### 6.1. Timer có handle, không phải một chuỗi Delay vô chủ

Timer Manager cung cấp handle để quản lý tác vụ đã lên lịch. Timer gắn với đối tượng có các hành vi tự hủy tương ứng khi đối tượng bị hủy, nhưng bài vẫn dừng handle thuộc phiên quan sát khi người dùng ngừng quan sát mà chưa Destroy Actor. Không cần chỉnh garbage collector để đạt việc đó. [Gameplay Timers](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6)

Recipe sử dụng Set Timer by Event, lưu Return Value vào một biến Timer Handle. Time là 1,0 giây, Looping bật, Initial Start Delay là 1,0, variance là 0. Đây là đồng hồ quan sát, không phải cam kết thời gian thực chính xác. Không dùng số heartbeat để suy ra tổng số frame. [Set Timer by Event](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/SetTimerbyEvent?application_version=5.6)

Khi dừng, gọi Clear and Invalidate Timer by Handle với đúng biến đã lưu. Không tạo timer mới chỉ để lấy một handle rồi xóa nhầm timer đó. Trang node hiện hành xác nhận thao tác clear timer; so sánh tên/pin trên bản engine đang dùng. [Clear and Invalidate Timer by Handle](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/ClearandInvalidateTimerbyHandle)

### 6.2. Chỉ gỡ subscription thuộc về mình

Dispatcher là một danh sách người nhận. Probe phải dùng đúng Source instance khi Bind và Unbind, đồng thời dùng cùng cặp object–handler. Trong bàn thử, handler là function HandleSample của chính probe, được chọn bằng Create Event có chữ ký khớp.

Không dùng Unbind All Events để dọn subscription của một probe: thao tác rộng có thể gỡ cả listener khác của cùng nguồn. Việc Bind cùng một event nhiều lần có quy tắc riêng, nhưng nó không thay thế guard của ứng dụng cho SessionNo và timer. [Binding and Unbinding Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6)

### 6.3. Idempotent là đặc tính của helper, không phải lời hứa engine gọi đúng một lần

StopObserving có thể được gọi khi đóng bảng, rồi lại được gọi từ EndPlay. Kết quả cuối vẫn phải là không quan sát, không có timer đang chạy và không giữ Source.

Không cần ép engine phát EndPlay hai lần để thử điều này. Hãy gọi helper StopObserving hai lần khi Actor còn hoạt động, rồi thử EndPlay trong một nhánh khác. Đó là kiểm tra trách nhiệm của code mình sở hữu.

## 7. Sản phẩm mẫu: bàn thử LifeDesk

### 7.1. Đầu vào cố định

Tạo một project thử hoặc một bản sao làm việc an toàn. Tạo folder /Game/LifeDesk và lưu Level L_LifeDesk riêng. Không thay Blueprint, input hoặc map mặc định của dự án đang phát hành.

| Thành phần | Định danh bài học | Vai trò |
|---|---|---|
| BP_LifeSource | SRC | Phát serial tăng dần qua dispatcher OnSample |
| BP_LifeProbe đặt trong Level | P01 | Quan sát nguồn, có thể dừng mà không bị hủy |
| BP_LifeProbe tạo bằng SpawnActor | S01 | Chứng minh đường tạo runtime và cleanup khi Destroy |
| Level Blueprint của L_LifeDesk | DRIVER | Điều phối lệnh thủ công, giữ reference đã kiểm tra |

Đặt Source ở (0, 200, 100), P01 ở (0, 0, 100); S01 spawn tại (200, 0, 100), Rotation bằng 0 và Scale bằng 1. Không bật physics, không thêm collider hay Tick cho các Blueprint này. Chúng là Actor đo bằng log; hình học không quyết định kết quả.

Dùng PIE Selected Viewport, một player, không network play và không đổi mode giữa một lượt thử. Focus viewport trước khi gửi phím. Nếu project đã dùng các phím bên dưới, chọn phím khác trên bản thử và ghi lại ánh xạ; đừng ghi đè input của game chính.

### 7.2. Hợp đồng dữ liệu

Trong BP_LifeSource:

| Tên | Kiểu | Mặc định / cách dùng |
|---|---|---|
| RunId | String | Instance Editable, đặt R01 trước lượt chạy |
| bSourceReady | Boolean | false; chỉ graph BeginPlay đặt true, EndPlay đặt false |
| Serial | Integer | 0 lúc bắt đầu play |
| OnSample | Event Dispatcher | Một input Integer tên InSerial |

Trong BP_LifeProbe:

| Tên | Kiểu | Mặc định / cách dùng |
|---|---|---|
| RunId | String | Instance Editable và Expose on Spawn |
| ObserverId | String | Instance Editable và Expose on Spawn; P01 hoặc S01 |
| RuntimeName | String | Lấy Get Object Name của Self khi BeginPlay |
| bPlayReady | Boolean | false |
| bEnding | Boolean | false |
| bObserving | Boolean | false |
| Source | BP_LifeSource Object Reference | None; chỉ helper quản lý |
| HeartbeatHandle | Timer Handle | Chưa có timer |
| SessionNo | Integer | 0; tăng khi bắt đầu một phiên quan sát mới |
| SessionSignals | Integer | 0; đếm thông báo trong phiên hiện tại |
| AcceptedSignalsTotal | Integer | 0; không reset khi ngừng rồi nghe lại trong cùng lượt play |
| Heartbeats | Integer | 0; đếm heartbeat của phiên hiện tại |
| Seq | Integer | 0; số thứ tự bản ghi cục bộ của probe |

Dùng Object Reference cho Source và reference của instance runtime; không dùng Class Reference thay thế. Expose on Spawn cho phép điền dữ liệu tại node spawn; chỉ Set sau node spawn có thể quá muộn cho logic đã chạy trước đó. [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6)

Get Object Name trả tên object thực. Nó khác nhãn tác giả tự gõ trong Outliner; tên có thể khác giữa các phiên. Luôn ghép với RunId và ObserverId, không biến tên đó thành mã lưu trữ lâu dài. [GetObjectName API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/GetObjectName?application_version=5.5)

### 7.3. Những bất biến phải giữ

- Construction Script không đặt timer hoặc Bind dispatcher.
- bPlayReady không được bật bằng một lệnh StartObserving.
- bObserving chỉ true sau khi đã qua kiểm tra Source và bắt đầu phiên.
- Gọi StartObserving lần nữa với cùng Source khi đang nghe không tăng SessionNo và không đặt lại timer.
- Muốn đổi Source, phải Stop trước; không âm thầm để subscription cũ tồn tại.
- StopObserving đóng cờ nhận việc trước khi thao tác lên tài nguyên.
- EndPlay ghi reason thực tế và gọi cùng helper dừng.
- Nguồn không phát thông báo mới khi bSourceReady false.
- Mỗi serial hợp lệ làm tăng đúng một đơn vị ở mỗi probe đang nghe.
- Mọi số liệu nghiệm thu phải thuộc cùng một RunId và đúng instance.

## 8. Xây graph theo các trách nhiệm nhỏ

Các khối text ở phần này là **recipe graph**, không phải C++ có thể dán để biên dịch. Chuyển mỗi bước thành node Blueprint tương ứng, giữ các nhánh thất bại và thứ tự dây thực thi.

### 8.1. Tạo nguồn và một dispatcher có chữ ký rõ

Tạo BP_LifeSource từ Actor. Trong My Blueprint, thêm Event Dispatcher OnSample với input InSerial kiểu Integer. Các handler sẽ nhận đúng kiểu dữ liệu đó. [Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6)

BeginPlay của Source:

```text
Event BeginPlay
  -> Set Serial = 0
  -> Set bSourceReady = true
  -> Print String:
       [LifeDesk] run={RunId} source=SRC event=SourceBegin
       Print to Log=true; Print to Screen=false
```

Tạo function EmitSample có output Accepted kiểu Boolean:

```text
EmitSample
  -> Branch bSourceReady
     false: log SourceBlocked; return false
     true:
       Serial = Serial + 1
       log SourceEmit serial={Serial}
       Call OnSample(InSerial=Serial)
       log SourceEmitDone serial={Serial}
       return true
```

Tạo pure function IsSourceReady trả bSourceReady. EndPlay đặt bSourceReady false, ghi End Play Reason qua chuyển enum thành String. Không tạo timer trong Source. Không gọi Unbind All khi Source kết thúc để giả vờ cleanup của probe đã được chứng minh.

### 8.2. Chuẩn hóa một dòng trace của probe

Tạo function EmitTrace(EventName String, Detail String), tăng Seq rồi nối thành một chuỗi:

```text
[LifeDesk] run={RunId} observer={ObserverId}
object={RuntimeName} seq={Seq} session={SessionNo}
event={EventName} observing={bObserving} detail={Detail}
```

Trong graph dùng Append hoặc Format Text rồi chuyển về String, Print String với Print to Log true và Print to Screen false. Viết thành một dòng thực tế để dễ lọc. Tên field do bài quy định, không phải định dạng log tự động của engine.

Không đưa token đăng nhập, tên người chơi thật hoặc đường dẫn riêng của máy vào trace. Một run thử chỉ cần định danh kỹ thuật cục bộ như R01.

### 8.3. BeginPlay của probe chỉ chuẩn bị chính nó

```text
Event BeginPlay
  -> Set RuntimeName = Get Object Name(Self)
  -> Set Seq = 0
  -> Set bEnding = false
  -> Set bObserving = false
  -> Set Source = None
  -> Set SessionNo = 0
  -> Set SessionSignals = 0
  -> Set AcceptedSignalsTotal = 0
  -> Set Heartbeats = 0
  -> Set bPlayReady = true
  -> EmitTrace("BeginPlay", "ready=true")
```

Các probe của bài không có subscription từ Editor hoặc từ một phiên trước; đó là precondition của fixture. Nếu mở rộng sang pooling/tái nhập World, cần một hợp đồng reset riêng, không sao chép đoạn reset này để che tài nguyên cũ.

Tạo getter IsProbeReady trả bPlayReady AND NOT bEnding. Không cho getter sửa dữ liệu.

### 8.4. Tạo hai handler để dùng cùng danh tính khi gắn và gỡ

Tạo function HandleSample(InSerial Integer), không output, không latent node. Tạo function Heartbeat(), không input/output, cũng không latent node.

Khi cần delegate, dùng Create Event với Object là Self và chọn đúng function theo chữ ký. Dùng **cùng function HandleSample của cùng probe** khi Bind và Unbind. Không tạo một handler có tên gần giống nhưng khác function rồi gỡ nhầm.

HandleSample:

```text
HandleSample(InSerial)
  -> Nếu NOT bObserving OR bEnding: return
  -> Nếu Source không Is Valid: StopObserving("SourceUnavailable"); return
  -> Nếu NOT Source.IsSourceReady: StopObserving("SourceNotReady"); return
  -> SessionSignals = SessionSignals + 1
  -> AcceptedSignalsTotal = AcceptedSignalsTotal + 1
  -> EmitTrace("SampleAccepted",
       serial={InSerial}; sessionCount={SessionSignals};
       total={AcceptedSignalsTotal})
```

Heartbeat:

```text
Heartbeat
  -> Nếu NOT bObserving OR bEnding: return
  -> Nếu Source không Is Valid: StopObserving("SourceUnavailable"); return
  -> Nếu NOT Source.IsSourceReady: StopObserving("SourceNotReady"); return
  -> Heartbeats = Heartbeats + 1
  -> EmitTrace("Heartbeat", count={Heartbeats})
```

Các handler của fixture chạy trong luồng gameplay và không thực hiện công việc bất đồng bộ. Cờ đóng việc không thay cho thiết kế thread-safe nếu sau này nối HTTP, task hoặc callback của hệ thống khác.

### 8.5. StartObserving không làm thay nhiệm vụ của BeginPlay

Tạo function StartObserving(InSource BP_LifeSource Object Reference), output Started Boolean.

```text
StartObserving(InSource)
  -> Nếu NOT bPlayReady OR bEnding:
       log StartBlocked reason=ProbeNotReady; return false
  -> Nếu InSource không Is Valid:
       log StartBlocked reason=InvalidSource; return false
  -> Nếu NOT InSource.IsSourceReady:
       log StartBlocked reason=SourceNotReady; return false
  -> Nếu bObserving:
       Nếu Source == InSource:
          log StartNoop reason=AlreadyObserving; return true
       Ngược lại:
          log StartBlocked reason=StopBeforeSwitch; return false
  -> Clear and Invalidate Timer by Handle(HeartbeatHandle)
  -> Set Source = InSource
  -> SessionNo = SessionNo + 1
  -> Set SessionSignals = 0
  -> Set Heartbeats = 0
  -> Bind Event to OnSample(Target=Source,
       Event=Create Event(Self, HandleSample))
  -> Set bObserving = true
  -> Set Timer by Event(
       Event=Create Event(Self, Heartbeat),
       Time=1.0, Looping=true,
       Initial Start Delay=1.0, Initial Start Delay Variance=0.0)
  -> Save Return Value into HeartbeatHandle
  -> EmitTrace("StartAccepted", "source=SRC")
  -> return true
```

Chỉ dùng Source đã lưu sau nhánh kiểm tra. Trong một hệ thống có nhiều nguồn, thêm định danh Source vào trace. Bài này chỉ đặt đúng một nguồn.

Nhánh StartNoop trả true nghĩa “đang ở đúng trạng thái được yêu cầu”, không có nghĩa vừa mở một session mới. Vì thế, người điều phối không được tăng một bộ đếm đăng ký dựa riêng vào Started.

### 8.6. StopObserving đóng cổng trước, thu hồi tài nguyên sau

Tạo function StopObserving(Reason String). Ghi giá trị bObserving ban đầu vào local WasObserving.

```text
StopObserving(Reason)
  -> Set WasObserving = bObserving
  -> Set bObserving = false
  -> Clear and Invalidate Timer by Handle(HeartbeatHandle)
  -> Nếu Source Is Valid:
       Unbind Event from OnSample(
         Target=Source,
         Event=Create Event(Self, HandleSample))
  -> Set Source = None
  -> EmitTrace("StopDone",
       reason={Reason}; wasObserving={WasObserving})
```

Không đặt nhánh “nếu bObserving false thì return ngay” ở đầu rồi bỏ qua cleanup. Một trạng thái không nhất quán trong tương lai vẫn cần được dọn về kết quả an toàn. Với fixture đúng, lần dừng thứ hai không còn tài nguyên để thu hồi nhưng vẫn được ghi nhận.

Không reset AcceptedSignalsTotal trong helper. Nhờ vậy, sau khi dừng có thể chứng minh số đã nhận không tăng nữa. Muốn xóa thống kê, tạo một tác vụ riêng với precondition riêng, không giấu trong cleanup.

### 8.7. EndPlay không cần nguồn còn sống

```text
Event EndPlay(End Play Reason)
  -> Set bEnding = true
  -> Set bPlayReady = false
  -> EmitTrace("EndPlayEnter", reason={End Play Reason})
  -> StopObserving("EndPlay")
  -> EmitTrace("EndPlayExit", "cleanup=requested")
```

Nếu Source đã rời World, nhánh Is Valid trong helper ngăn gọi lên nó. Timer của probe vẫn được clear và cờ nhận việc vẫn đóng. Không đòi thứ tự kết thúc Source trước hay sau probe.

Cleanup=requested không phải một tuyên bố “mọi tài nguyên của engine đã được giải phóng”. Nó mô tả trách nhiệm của helper đã được gọi. Điều kiện nghiệp vụ vẫn cần đối chiếu ở trace và trạng thái khi Actor còn có thể kiểm tra.

### 8.8. Snapshot không tạo hiệu ứng phụ

Tạo function ReportSnapshot() chỉ EmitTrace trạng thái:

```text
Snapshot
  -> EmitTrace("Snapshot",
       ready={bPlayReady}; ending={bEnding};
       sessionSignals={SessionSignals};
       total={AcceptedSignalsTotal};
       heartbeats={Heartbeats};
       timerExists={Does Timer Exist by Handle(HeartbeatHandle)})
```

Đừng Bind lại, bắt đầu lại timer hoặc sửa bộ đếm trong function báo cáo. Nếu việc mở cửa sổ kiểm tra làm dữ liệu thay đổi thì bằng chứng không còn độc lập.

### 8.9. Nối bộ điều phối của Level

Đặt một BP_LifeSource và một BP_LifeProbe vào L_LifeDesk. Đặt RunId R01 cho cả hai; ObserverId P01 trên probe. Tạo reference trực tiếp đến hai instance trong Level Blueprint, đặt tên SourceRef và PlacedRef.

Thêm biến SpawnedRef kiểu BP_LifeProbe Object Reference và RunId String R01 trong Level Blueprint. Mọi phím dùng nhánh Pressed, không dùng chuỗi Repeat để tránh tạo thêm lệnh.

| Phím mẫu | Graph điều phối |
|---|---|
| 1 | Nếu PlacedRef và SourceRef Is Valid, gọi PlacedRef.StartObserving(SourceRef); log Started |
| 2 | Nếu SpawnedRef còn Is Valid, log SpawnBlocked; nếu không, SpawnActor BP_LifeProbe với RunId hiện tại, ObserverId S01 và transform quy định; lưu return vào SpawnedRef, kiểm tra kết quả |
| 3 | Nếu SpawnedRef và SourceRef Is Valid, gọi SpawnedRef.StartObserving(SourceRef); log Started |
| 4 | Nếu SourceRef Is Valid, gọi EmitSample và ghi kết quả |
| 5 | Nếu PlacedRef Is Valid, gọi StopObserving("Manual") hai lần liên tiếp, rồi ReportSnapshot |
| 6 | Nếu SpawnedRef Is Valid, log DestroyRequested của DRIVER, gọi Destroy Actor lên SpawnedRef rồi đặt SpawnedRef=None; không gọi Stop trước ở nhánh này |
| 7 | Gọi ReportSnapshot riêng trên từng reference còn Is Valid; với reference không hợp lệ chỉ log ProbeUnavailable |
| 8 | Nếu PlacedRef Is Valid, gọi StartObserving(None) rồi ghi kết quả; chỉ dùng khi P01 đã dừng |
| 9 | Nhánh thử riêng: nếu SourceRef Is Valid, Destroy Actor nguồn rồi đặt SourceRef=None; không dùng trong lượt chính |

SpawnActor có thể kích hoạt nhiều bước trước khi dây thực thi trở lại node tiếp theo. Vì vậy, không Set ObserverId sau spawn rồi hy vọng BeginPlay đã nhìn thấy nó. Điền pin Expose on Spawn, Compile Blueprint khi thêm biến và Refresh Node nếu cần trên bản engine thực tế.

Không tự gọi BeginPlay hoặc EndPlay từ DRIVER. Các phím chỉ gọi helper của bài hoặc tác vụ engine thích hợp. Nếu một Start bị BLOCKED, đọc reason; không ép bPlayReady true để vượt chặn.

## 9. Thực hiện các lượt thử có thể đối chiếu

### 9.1. Kiểm tra trước Play

- Compile và Save hai Blueprint cùng Level; ghi lỗi compile nếu có, chưa thử tiếp trên graph lỗi.
- Construction Script để trống hoặc chỉ cấu hình biểu diễn, không có Bind, Set Timer hay thay biến thống kê runtime.
- P01 ở Level đúng một instance; Source đúng một instance; chưa có S01 trong bản Editor.
- Kiểm tra ObserverId và RunId trên instance P01, Source và node Spawn của DRIVER.
- Mở Output Log, giữ phần log gốc của lượt chạy; có thể lọc LifeDesk trên bản nhìn, không xóa mất đầu vào điều tra.
- Ghi mode chạy và số player; không trộn trace của Simulate hoặc một cửa sổ khác vào R01.

### 9.2. R01: nghe, dừng và Destroy trong cùng một World

Bấm Play, focus viewport. BeginPlay của Source và P01 có thể xen thứ tự khác nhau. Chờ các dấu readiness của chính hai đối tượng, rồi thực hiện từng lệnh, quan sát phản hồi trước khi sang dòng tiếp.

| Bước | Thao tác | Source Serial sau bước | P01: tổng đã nhận | S01: tổng đã nhận | Trạng thái cần kiểm |
|---|---|---:|---:|---:|---|
| A | Phím 1, bắt đầu P01 | 0 | 0 | Chưa tồn tại | P01 session 1, observing true |
| B | Phím 1 lần nữa | 0 | 0 | Chưa tồn tại | StartNoop, vẫn session 1 |
| C | Phím 2, tạo S01 | 0 | 0 | 0 | S01 có BeginPlay riêng, chưa tự nghe |
| D | Phím 3, bắt đầu S01 | 0 | 0 | 0 | S01 session 1, observing true |
| E | Phím 4 một lần | 1 | 1 | 1 | Mỗi probe có một SampleAccepted serial 1 |
| F | Phím 4 một lần | 2 | 2 | 2 | Mỗi probe có một SampleAccepted serial 2 |
| G | Phím 5 | 2 | 2 | 2 | P01 StopDone hai lần, timer không còn |
| H | Phím 4 một lần | 3 | 2 | 3 | Chỉ S01 nhận serial 3 |
| I | Phím 8 | 3 | 2 | 3 | P01 từ chối None, không mở session 2 |
| J | Phím 6 | 3 | 2 | Không đọc lại Actor đã hủy | S01 EndPlay và cleanup được ghi |
| K | Phím 4 một lần | 4 | 2 | Không áp dụng | Không probe nào nhận serial 4 |
| L | Phím 7 | 4 | 2 | ProbeUnavailable | P01 tồn tại, không nghe, không timer |

Có thể có Heartbeat xen giữa các bước khi probe đang nghe. Số này phụ thuộc thời gian người thực hành và lịch xử lý; không đặt điều kiện “đến bước F phải có đúng hai heartbeat”.

Sau G, để game tiếp tục không pause trong ít nhất vài giây theo thời gian quan sát, rồi dùng Snapshot đối chiếu. TimerExists của P01 phải false và không có Heartbeat mới của P01 sau StopDone. Nêu khoảng quan sát thực, không dùng việc vừa nhấn Stop PIE ngay sau G làm bằng chứng timer đã dừng riêng.

Sau J, không gọi ReportSnapshot lên một reference hỏng để tìm “biến cuối”. Nếu cần số S01 trước hủy, chụp Snapshot trước J hoặc lưu bản ghi scalar của DRIVER. Lúc này điều quan sát được là dấu EndPlay/StopDone cùng việc không có SampleAccepted serial 4 của S01, không phải giờ GC đã giải phóng bộ nhớ.

### 9.3. R02: EndPlay khi ngừng PIE mà không Destroy thủ công

Dừng phiên trước, trở về bản Editor. Đổi RunId trên Source, P01 và biến RunId của DRIVER sang R02 rồi lưu.

1. Play, kiểm tra readiness và bắt đầu P01 bằng phím 1.
2. Phát một sample, chụp Snapshot xác nhận total 1.
3. Không nhấn phím 5 hoặc 6; dừng PIE bằng điều khiển Stop của Editor.
4. Tìm EndPlayEnter, reason thực tế và StopDone của P01.
5. Ghi nguồn và probe có thể kết thúc theo thứ tự khác nhau, không yêu cầu log Source kết thúc sau probe.
6. Trở lại Editor: bản P01 đặt sẵn vẫn có trong map; không kết luận runtime probe của R02 vẫn còn gameplay.

Mục đích là chứng minh code cleanup không chỉ gắn với lệnh Destroy của DRIVER. Không cần đo thời gian thu hồi bộ nhớ hoặc ép garbage collection.

### 9.4. R03: nguồn mất trước người nghe

Dùng RunId R03, Play mới. Chỉ bắt đầu P01 rồi phát một sample. Trong nhánh thử riêng này, dùng phím 9 để hủy Source.

Heartbeat tiếp theo của P01 kiểm tra Source, gọi StopObserving khi không còn nguồn hợp lệ/sẵn sàng và không tăng Heartbeats cho nhịp bị từ chối. Ghi thời điểm quan sát và Snapshot P01 sau nhánh đó. Không giả định helper phải được gọi ngay trong cùng dòng log DestroyRequested của DRIVER: việc phát hiện mất nguồn ở đây được thiết kế theo nhịp heartbeat.

Nếu ứng dụng thật cần ngừng ngay lập tức khi nguồn sắp mất, thiết kế thêm một thông báo đóng nguồn cùng hợp đồng thứ tự. Đó là thay đổi yêu cầu, không phải lý do bịa rằng polling một giây phản ứng tức thời.

### 9.5. R04: ngừng rồi đăng ký lại, không BeginPlay lại

Trong lượt mới, bắt đầu P01, phát serial 1, Stop hai lần rồi bắt đầu P01 lại với cùng Source hợp lệ.

| Mốc | SessionNo | SessionSignals | AcceptedSignalsTotal |
|---|---:|---:|---:|
| Sau lần Start đầu | 1 | 0 | 0 |
| Sau serial 1 | 1 | 1 | 1 |
| Sau hai Stop | 1 | 1 | 1 |
| Sau Start mới | 2 | 0 | 1 |
| Sau serial 2 | 2 | 1 | 2 |

Không gọi BeginPlay để reset. Đăng ký lại là một phiên quan sát mới trong cùng vòng play; bảng không bị Destroy và không được tạo thành instance khác. Đối chiếu RuntimeName, RunId và ObserverId để phân biệt.

## 10. Đọc bằng chứng và nghiệm thu sản phẩm nhỏ

### 10.1. Mẫu trace rút gọn, không phải log đã thu

Dưới đây là các dòng **giả lập để giải thích hợp đồng**, đã bỏ Heartbeat. Tên object và tiền tố do engine in có thể khác; không đối chiếu nguyên văn một tên được engine tự sinh.

```text
run=R01 observer=P01 object=ProbePlacedRuntime seq=1 session=0 event=BeginPlay
run=R01 observer=P01 object=ProbePlacedRuntime seq=2 session=1 event=StartAccepted
run=R01 observer=P01 object=ProbePlacedRuntime seq=3 session=1 event=StartNoop
run=R01 observer=S01 object=ProbeSpawnedRuntime seq=1 session=0 event=BeginPlay
run=R01 observer=S01 object=ProbeSpawnedRuntime seq=2 session=1 event=StartAccepted
source=SRC event=SourceEmit serial=1
observer=P01 event=SampleAccepted serial=1 total=1
observer=S01 event=SampleAccepted serial=1 total=1
source=SRC event=SourceEmit serial=2
observer=P01 event=SampleAccepted serial=2 total=2
observer=S01 event=SampleAccepted serial=2 total=2
observer=P01 event=StopDone wasObserving=true
observer=P01 event=StopDone wasObserving=false
source=SRC event=SourceEmit serial=3
observer=S01 event=SampleAccepted serial=3 total=3
observer=P01 event=StartBlocked reason=InvalidSource
driver=DRIVER event=DestroyRequested observer=S01
observer=S01 event=EndPlayEnter
observer=S01 event=StopDone reason=EndPlay
observer=S01 event=EndPlayExit
source=SRC event=SourceEmit serial=4
observer=P01 event=Snapshot total=2 observing=false timerExists=false
```

Thứ tự P01/S01 bên trong một lần dispatcher gọi không phải tiêu chí nghiệm thu. Dòng đầu tiên của S01 cũng không phải mô tả đường PostLoad; nó chỉ là callback Blueprint mà fixture có quan sát.

### 10.2. Tiêu chí chấp nhận

| Mã | Điều kiện | Bằng chứng cần bàn giao |
|---|---|---|
| LD-01 | P01 đặt sẵn và S01 spawn có trace BeginPlay riêng | RunId, ObserverId, tên runtime và bước tạo S01 |
| LD-02 | Start lặp cùng nguồn không mở session khác | Hai lệnh đầu R01, session vẫn 1 và StartNoop |
| LD-03 | Serial 1–2 tới đúng hai probe | Hai bản ghi trên mỗi probe, không tăng thừa |
| LD-04 | P01 dừng mà Actor vẫn tồn tại | Hai StopDone, Snapshot và nguồn vẫn phát được serial 3 |
| LD-05 | P01 không nhận serial 3–4 và không heartbeat sau dừng | Trace đầy đủ trong khoảng quan sát, TimerExists false |
| LD-06 | S01 cleanup khi Destroy trong lúc đang nghe | EndPlayEnter, reason, StopDone, không nhận serial 4 |
| LD-07 | P01 cleanup khi Stop PIE, không Destroy thủ công | R02 với trace reason thực tế |
| LD-08 | Nguồn mất không gây đọc reference hỏng | R03 và Snapshot sau khi Heartbeat phát hiện |
| LD-09 | Nghe lại mở session 2, tổng tích lũy đúng | Bảng R04 và trace cùng RuntimeName |
| LD-10 | Không lẫn kết thúc gameplay với GC | Kết luận ghi rõ những phần chưa đo |

Khi chưa chạy, các mã ở trạng thái NOT RUN. Khi thiếu Source hoặc graph chưa compile, ghi BLOCKED kèm nguyên nhân. Không đổi thành PASS vì bảng kỳ vọng được viết đúng.

### 10.3. Vì sao chọn thiết kế này?

**Tách sẵn sàng khỏi nghe:** giữ cho BeginPlay chỉ hoàn tất phần chuẩn bị nội bộ. Lệnh bắt đầu explicit giúp người học thấy ranh giới và không phụ thuộc thứ tự BeginPlay của các Actor khác.

**Timer do probe sở hữu:** mỗi probe có một handle. Dừng P01 phải không tác động timer S01. Đây là một phép kiểm độc lập cho cleanup có phạm vi.

**Dispatcher phát serial:** số đếm không phụ thuộc thời gian bấm phím nhanh hay chậm. Một serial hợp lệ làm tăng một ở mỗi người nhận đang nghe, nên có thể phát hiện nhận thừa hoặc bỏ sót.

**Hai đường kết thúc:** R01 Destroy một probe đang nghe, R02 Stop PIE khi probe vẫn nghe. Nếu chỉ kiểm một nhánh, helper gắn nhầm với một nút thủ công có thể chưa bị phát hiện.

**Không đo GC bằng log gameplay:** sản phẩm cần chứng minh nghĩa vụ nghe đã kết thúc. Thêm một yêu cầu đo bộ nhớ sẽ là một phép đo khác, có công cụ và điều kiện riêng, không thể suy ra từ EndPlayExit.

### 10.4. Phiếu bàn giao tham chiếu

```json
{
  "fixture": "LifeDesk",
  "map": "/Game/LifeDesk/L_LifeDesk",
  "mode": "PIE Selected Viewport, one player",
  "engineVersionObserved": null,
  "executionStatus": "NOT RUN",
  "expected": {
    "R01": {
      "sourceSerial": 4,
      "P01AcceptedSignalsTotal": 2,
      "S01AcceptedBeforeDestroy": 3,
      "P01SessionNo": 1,
      "P01TimerExistsAfterStop": false
    },
    "R04AfterSecondSignal": {
      "sessionNo": 2,
      "sessionSignals": 1,
      "acceptedSignalsTotal": 2
    }
  },
  "observed": null,
  "evidenceFiles": [],
  "notVerified": [
    "native PostLoad and PostDuplicate trace",
    "streaming and re-entry",
    "network roles",
    "packaged build behavior",
    "time of garbage collection"
  ]
}
```

Bản hoàn thành của người học bổ sung phiên bản, trace từng RunId, ảnh các graph có liên quan, bảng PASS/FAIL/BLOCKED và các khác biệt chưa giải thích. Giữ bản kỳ vọng và số đo riêng, không thay null bằng số kỳ vọng để tạo ấn tượng đã chạy.

### 10.5. Hoàn tất bàn giao theo từng nhánh, không gộp kết quả

Gói bàn giao tối thiểu giữ hai Blueprint và Level của fixture, phiên bản engine quan sát được, bảng lệnh đã dùng, trace gốc theo RunId, ảnh các graph Start/Stop/EndPlay và phiếu LD-01 tới LD-10. Dùng danh tính runtime để nối bằng chứng; không dùng một ảnh Outliner hoặc bảng kỳ vọng thay cho trace của lượt chạy.

Bảng sau đã điền **kết quả đích của thiết kế**, không phải kết quả thu từ Unreal. Bốn nhánh bắt đầu bằng lượt play mới như mục 9; không cộng số liệu giữa chúng.

| Cổng nghiệm thu | Given — điều kiện đầu | When — tác động | Then — đầu ra cần đối chiếu | Hiện trạng |
|---|---|---|---|---|
| LD-G1 / R01 | Source và P01 đã sẵn sàng, serial 0; chưa có S01 | Làm đủ A tới L, chỉ Start/Stop theo bảng | Source tới serial 4; P01 total 2, session 1, timer không còn; S01 nhận 3 trước Destroy và không nhận serial 4 | NOT RUN; chưa có trace thực |
| LD-G2 / R02 | Lượt mới, P01 đang nghe và đã nhận một sample | Stop PIE mà không Stop helper hoặc Destroy thủ công trước đó | Có EndPlay reason thực tế và StopDone của đúng P01; không áp đặt thứ tự kết thúc giữa Source và probe | NOT RUN; chưa có trace thực |
| LD-G3 / R03 | Lượt mới, P01 đang nghe và total 1 | Hủy nguồn, để callback heartbeat kế tiếp kiểm tra | Probe đóng observing, clear timer và bỏ Source; nhịp thất bại không tăng Heartbeats, total giữ 1; khoảng trễ phát hiện được ghi riêng | NOT RUN; chưa có trace thực |
| LD-G4 / R04 | Lượt mới, P01 nhận serial 1 rồi Stop hai lần | Start lại cùng nguồn và phát serial 2 | Cùng instance có session 2, SessionSignals 1 và total 2; không có lời gọi BeginPlay thủ công | NOT RUN; chưa có trace thực |
| LD-GB / nhánh chặn | Source None hoặc chưa ready; giữ bản thống kê trước lệnh | Gửi StartObserving và đọc lý do từ chối | Trả false, không mở session/timer mới; ghi BLOCKED kèm nguyên nhân và giữ bước đó chưa nghiệm thu | NOT RUN; chưa có trace thực |

Nếu một cổng sai, ghi FAIL với RunId và đoạn trace đầu tiên không khớp, giữ dữ liệu trước khi sửa rồi chạy lại nhánh có đối chứng. Nếu không thể compile, không truy cập được Source hoặc thiếu bằng chứng của một nhánh, ghi BLOCKED/NOT RUN đúng thực trạng. Không điền PASS cho cả LifeDesk chỉ vì R01 đạt; cũng không sửa các số kỳ vọng để khớp một lần chạy lỗi. Phần native load, streaming, mạng, bản đóng gói và GC trong `notVerified` vẫn nằm ngoài kết luận của bài.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Điều cần kiểm tra / hệ quả | Cách sửa và cách đối chiếu |
|---|---|---|
| Đổi một biến trong Editor làm xuất hiện timer hoặc callback | Tác dụng phụ đã bị đặt trong Construction Script; việc chỉnh nội dung can thiệp phiên runtime | Chuyển đăng ký sang StartObserving, construction chỉ dựng biểu diễn; kiểm graph và thử lại trên fixture mới |
| Probe dùng Source rồi báo Accessed None | Không kiểm tra reference hoặc nối nhầm Class Reference | Dùng Object Reference và nhánh Is Valid, giữ StartBlocked; xác nhận target là instance trong cùng lượt play |
| Tăng Delay vẫn thỉnh thoảng lỗi khởi đầu | Thời gian chờ bị dùng làm readiness; graph có thể chạy khi nguồn chưa sẵn sàng dù reference khác None | Đổi sang getter trạng thái và phản hồi có lý do; không ép cờ ready ở DRIVER |
| Bấm Start lần hai làm SessionNo tăng | Thiếu nhánh idempotent hoặc tăng trước khi kiểm bObserving; một yêu cầu lặp bị ghi thành phiên mới và có thể đặt lại timer | Kiểm cùng Source trước mọi thay đổi; R01 bước B phải giữ session 1 |
| P01 dừng nhưng S01 cũng mất thông báo | Dùng Unbind All trên nguồn dùng chung | Gỡ đúng cặp Self–HandleSample; phát serial 3 và kiểm S01 tăng một |
| P01 vẫn có Heartbeat sau StopDone | Lưu sai handle, tạo timer ở nhiều chỗ hoặc chỉ đổi cờ UI | Kiểm mọi node Set Timer, giữ một handle thuộc phiên; dùng TimerExists và trace sau dừng |
| Stop lần hai làm lỗi | Helper đọc Source dù lần trước đã đặt None hoặc cố dùng tài nguyên đã dọn; cleanup không còn an toàn khi được gọi lại từ EndPlay | Kiểm Is Valid, cho phép handle rỗng và Source None, không reset dữ liệu chứng minh |
| Source bị hủy trước thì probe lỗi khi cleanup | Đang đòi một thứ tự EndPlay toàn cục | Đóng cờ trước, clear tài nguyên của mình và bỏ qua gọi lên nguồn không hợp lệ |
| S01 BeginPlay ghi ObserverId mặc định | Dữ liệu chỉ Set sau SpawnActor | Dùng Expose on Spawn và kiểm node đã refresh; không diễn giải lại trace cũ như thể ID đã đúng |
| Destroy trả về nên tiếp tục truy cập S01 | Nhầm yêu cầu hủy với quyền tiếp tục gameplay hoặc bộ nhớ còn tồn tại | Chụp scalar trước hủy, đặt reference điều phối None và không gọi lên object đã kết thúc |
| Đếm dòng log thấy P01 BeginPlay hai lần | Trộn Editor/runtime, nhiều player hoặc nhiều RunId; kết luận nhầm cùng instance được khởi tạo hai lần sẽ che lỗi phân loại bằng chứng | Lọc đúng lượt và object runtime, ghi mode; không tự thêm DoOnce để che dấu vết chưa phân loại |
| Snapshot làm dữ liệu tăng hoặc timer chạy lại | Function quan sát đang sửa trạng thái; kết quả thay đổi chỉ vì người kiểm tra mở báo cáo | Tách lệnh khỏi báo cáo; kiểm cùng một snapshot hai lần không tăng total/session |
| Một listener nhận serial cũ sau đổi nguồn | Đổi Source trước khi gỡ binding nguồn cũ hoặc cho phép chuyển âm thầm | Từ chối Start khác nguồn khi đang nghe, yêu cầu Stop rõ ràng và kiểm source identity |
| Gọi EndPlayExit là “đã trả RAM” | Dùng bằng chứng gameplay cho một kết luận về bộ nhớ | Đổi kết luận về nghĩa vụ cleanup; nếu cần đo RAM, lập phép đo độc lập |
| Phiên mới hiện tổng cũ mà không giải thích | Đang tái sử dụng object hoặc giữ dữ liệu ở nơi sống lâu hơn fixture | Xác minh world/instance và chính sách reset; không quy mọi trường hợp cho engine bỏ qua BeginPlay |

Khi một hàng kiểm tra thất bại, giữ trace trước khi chỉnh graph. Chỉ thay một giả thuyết rồi thực hiện lại cả đoạn có đối chứng. Đừng vừa đổi timer, vừa đổi dispatcher, vừa xóa log rồi kết luận đã tìm nguyên nhân.

## 12. Bài thực hành

### Bài 1. Đọc chuỗi thao tác của hai bảng

Một lượt có P và Q đều BeginPlay xong; nguồn bắt đầu Serial 0. Start P, Start P cùng nguồn lần nữa, Start Q; phát serial 1; Stop P hai lần; phát serial 2; Start P lại rồi phát serial 3. Không Destroy, không mất nguồn.

Theo hợp đồng LifeDesk, điền SessionNo, SessionSignals và AcceptedSignalsTotal cuối cùng của P và Q. Nêu serial mỗi probe được phép nhận và vì sao Start lặp ban đầu không mở thêm timer.

### Bài 2. Chọn đúng bằng chứng cho đường tạo

Bạn có ba quan sát:

1. Một native Actor được nạp từ map đã lưu, có bản ghi PostLoad.
2. Một bản probe của PIE có log BeginPlay nhưng không có instrument native.
3. Một Actor runtime được tạo bằng SpawnActor có ObserverId đã điền tại node spawn.

Với mỗi quan sát, viết một điều có thể kết luận và một điều chưa đủ bằng chứng. Bạn có được gộp cả ba thành “mọi Actor đều chạy PostLoad rồi BeginPlay” không?

### Bài 3. Sửa helper dừng bị sai phạm vi

Helper cũ có nội dung:

```text
Stop
  -> Nếu bObserving false: return
  -> Source.UnbindAllEvents()
  -> bObserving = false
  -> Set Source = None
```

Có hai probe dùng chung nguồn, mỗi probe có timer riêng. Viết lại thứ tự tối thiểu và các điều kiện cần thiết. Nêu hai phép thử độc lập để phát hiện bản cũ sai, kể cả khi Source vẫn còn sống.

### Bài 4. Phân loại kết luận của báo cáo

Một báo cáo ghi:

- K1: “Trong R01, P01 không nhận serial 3–4 sau Stop, timer không còn và total vẫn 2.”
- K2: “Vì EndPlayExit được in, bộ nhớ của Actor đã được trả đúng lúc đó.”
- K3: “P01 log trước S01, nên mọi hệ thống có thể dựa vào thứ tự BeginPlay ấy.”
- K4: “R02 cho thấy cleanup có được gọi khi dừng PIE mà không nhấn Destroy.”
- K5: “Chưa có trace load native hoặc bản đóng gói trong bàn thử này.”

Với mỗi câu, ghi chấp nhận hoặc bác bỏ theo dữ kiện đã nêu; sửa các câu bị bác bỏ thành một phát biểu có thể bảo vệ.

### Bài 5. Nguồn hết trước người nghe

Một probe đang observing, Heartbeats 4, SessionSignals 2, AcceptedSignalsTotal 2. Nguồn bị hủy. Trước khi timer tới nhịp kế, không có thông báo nào khác. Ở callback kế, nhánh Source Is Valid trả false.

Mô tả trạng thái cuối của probe theo recipe; Heartbeats có tăng lên 5 không? Phần nào được dọn dù nguồn không còn hợp lệ? Nếu game cần phản ứng tức thời thay vì đợi heartbeat, bạn phải đổi hợp đồng nào?

## 13. Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở sau khi tự làm năm bài</summary>

**Bài 1.** P nhận serial 1 và 3: SessionNo 2, SessionSignals 1, AcceptedSignalsTotal 2. Q nhận cả 1, 2, 3: SessionNo 1, SessionSignals 3, AcceptedSignalsTotal 3. Start P lặp cùng nguồn trả StartNoop trước nhánh tăng session hoặc Set Timer. Stop không xóa tổng; Start thật sự lần sau chỉ reset thống kê của phiên, nên P không thành total 1.

**Bài 2.** Quan sát 1 hỗ trợ kết luận instance thuộc đường nạp được instrument và PostLoad đã được quan sát; chưa chứng minh trình tự giữa mọi Actor hoặc toàn bộ hệ thống sẵn sàng. Quan sát 2 hỗ trợ mốc bắt đầu play của instance PIE đó; không chứng minh PostLoad hay PostDuplicate đã được đo. Quan sát 3 hỗ trợ dữ liệu được truyền lúc spawn và có instance mới nếu kết quả spawn đã được xác nhận; chưa chứng minh code sau spawn luôn chạy trước BeginPlay. Không gộp ba nhánh thành một chuỗi PostLoad phổ quát.

**Bài 3.** Lưu WasObserving nếu cần, đóng bObserving trước, clear và invalidate đúng HeartbeatHandle, nếu Source còn hợp lệ thì Unbind đúng Self–HandleSample, đặt Source None và ghi kết quả. Không early-return chỉ vì cờ đã false. Phép thử một: dừng P rồi phát serial mới, Q vẫn nhận, P không nhận; nó phát hiện UnbindAll sai phạm vi. Phép thử hai: giữ P sống sau dừng, chờ và Snapshot; timer phải không còn và không có heartbeat, đồng thời gọi Stop lần hai không lỗi. Chỉ Destroy ngay sau Stop có thể che việc quên clear timer.

**Bài 4.** K1 chấp nhận khi có trace đủ khoảng quan sát và snapshot đúng instance. K2 bác bỏ: chỉ kết luận helper được gọi trong nhánh kết thúc, chưa đo lúc thu hồi bộ nhớ. K3 bác bỏ: chỉ kết luận thứ tự đã thấy trong lượt đó; hệ thống cần readiness hoặc một quan hệ phụ thuộc được định nghĩa. K4 chấp nhận nếu trace R02 đúng precondition. K5 chấp nhận vì nó nêu rõ giới hạn thay vì lấp khoảng trống bằng suy diễn.

**Bài 5.** Nhánh thất bại diễn ra trước phép cộng Heartbeats, nên giữ 4; hai bộ đếm sample vẫn 2. StopObserving đóng observing, clear timer, bỏ qua gọi Unbind lên nguồn không hợp lệ và đặt Source None. bPlayReady có thể vẫn true, bEnding vẫn false vì probe chưa EndPlay. Muốn ngừng ngay phải thêm tín hiệu đóng nguồn hoặc cơ chế quản lý ownership thông báo trước khi hủy; cần quy định cách xử lý subscription và thứ tự, không chỉ giảm interval rồi gọi đó là tức thời.

</details>

## 14. Câu hỏi tự kiểm tra

1. BeginPlay của một probe khác gì với việc probe bắt đầu nghe Source?
2. Vì sao Construction Script không giữ subscription runtime của LifeDesk?
3. Kết thúc quan sát có bắt buộc Destroy Actor không? Hãy chỉ một bằng chứng trong R01.
4. Vì sao gỡ đúng handler tốt hơn Unbind All trên nguồn dùng chung?
5. Cùng tên ObserverId ở hai RunId có chứng minh cùng UObject không?
6. Vì sao EndPlay phải kiểm tra Source thay vì đòi nguồn còn sống?
7. Một lần Stop helper chạy hai lần có chứng minh engine đã gọi EndPlay hai lần không?

<details>
<summary>Đáp án tự kiểm tra 1–7</summary>

1. BeginPlay hoàn tất chuẩn bị nội bộ và mở điều kiện PlayReady của probe; StartObserving nhận một nguồn cụ thể và tạo nghĩa vụ nghe. Hai mốc được tách để tránh phụ thuộc thứ tự khởi đầu giữa các Actor.
2. Construction phục vụ dựng đối tượng theo cấu hình, không quản lý phiên play trong fixture. Đặt tác dụng phụ lâu dài ở đó làm thao tác tác giả nội dung có thể tham gia một vòng đời không được cleanup tương ứng.
3. Không. R01 sau hai Stop, P01 vẫn có Snapshot, total 2 và có thể Start lại ở một lượt phù hợp; nó không còn nhận serial 3–4 dù chưa bị hủy.
4. Probe chỉ sở hữu subscription của nó. Unbind All có phạm vi rộng hơn, có thể khiến listener Q/S01 mất việc mà chúng vẫn nghĩ đang quan sát.
5. Không. ObserverId là vai trò do bài gán. Cần RunId, mode và danh tính runtime để phân biệt; cả tên object cũng không phải mã lưu trữ vĩnh viễn.
6. Các đối tượng có thể rời World theo những đường và thứ tự khác nhau. Cleanup phải hoàn tất phần nó sở hữu ngay cả khi không còn gọi được đối tác.
7. Không. Ứng dụng chủ động gọi helper khi ngừng quan sát và EndPlay có thể gọi lại. Tính idempotent được kiểm ở helper, không suy một sự kiện engine chưa được quan sát.

</details>

## 15. Checklist nghiệm thu

- [ ] Xác định được đặt sẵn, PIE và spawn là những bối cảnh khác nhau, không ép một chuỗi tạo cho tất cả.
- [ ] Ghi RunId, mode và danh tính runtime trước khi dùng trace để kết luận.
- [ ] Giữ construction không có timer hoặc subscription runtime.
- [ ] Phân biệt PlayReady của chính mình với readiness của nguồn.
- [ ] Có nhánh từ chối Source None hoặc chưa sẵn sàng, không dùng Delay làm bằng chứng.
- [ ] Start lặp cùng nguồn không tăng SessionNo hoặc đặt lại timer.
- [ ] Mỗi probe giữ đúng timer handle và đúng cặp object–handler của nó.
- [ ] Stop hai lần không lỗi, không xóa tổng chứng minh và không gỡ listener khác.
- [ ] Có R01 chứng minh dừng quan sát trong khi Actor vẫn tồn tại.
- [ ] Có R02 kiểm EndPlay mà không nhấn Destroy thủ công.
- [ ] Có R03 xử lý nguồn mất trước, ghi rõ độ trễ phát hiện.
- [ ] Có R04 chứng minh session mới khác việc BeginPlay lại.
- [ ] Không truy cập một Actor đã được yêu cầu hủy để đọc “trạng thái cuối”.
- [ ] Tách bảng kỳ vọng, dữ liệu thực tế và phần NOT RUN.
- [ ] Không dùng EndPlayExit làm bằng chứng thời điểm thu hồi RAM hoặc tính đúng của bản đóng gói.

Sau bài, một hệ thống có thể bổ sung streaming, nhiều World, mạng hoặc tác vụ bất đồng bộ. Mỗi phần làm phát sinh hợp đồng mới về danh tính, readiness và ownership. Giữ LifeDesk làm đối chứng nhỏ; đừng thêm tất cả vào cùng một lần thử rồi đánh mất khả năng giải thích một callback.

## Tài liệu tham khảo

- [Actor Lifecycle — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): các nhánh tạo, PIE, kết thúc và lưu ý streaming.
- [Construction Script — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/construction-script-in-unreal-engine?application_version=5.6): graph chuẩn bị Blueprint instance.
- [AActor::Destroy — API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/AActor/Destroy): ngữ nghĩa yêu cầu hủy và return value; trang được mở hiển thị 5.9.
- [Unreal Object Handling — UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6): tham chiếu và garbage collection.
- [Gameplay Timers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6): quản lý timer và handle.
- [Set Timer by Event — Blueprint API 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/SetTimerbyEvent?application_version=5.6): input, looping và handle trả về.
- [Clear and Invalidate Timer by Handle — API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/ClearandInvalidateTimerbyHandle): clear timer; trang được mở hiển thị 5.9.
- [Binding and Unbinding Events — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6): phạm vi gắn/gỡ handler và Unbind All.
- [Event Dispatchers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6): định nghĩa input và cách sử dụng dispatcher.
- [Blueprint Variables — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): instance-editable và Expose on Spawn.
