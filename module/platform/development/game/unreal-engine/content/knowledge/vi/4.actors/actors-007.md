# Cấu hình Tick, tick group và lựa chọn sự kiện thay cho cập nhật mỗi khung hình

> **Trọng tâm bài học:** Chọn Tick, thông báo khi trạng thái đổi hoặc timer theo đầu ra cần có, rồi xác minh group và prerequisite ở đúng tick function. **Nguyên tắc cốt lõi:** Tách luật khỏi nhịp trình bày, giữ baseline độc lập và dọn công việc theo chủ sở hữu; bộ đếm callback không tự chứng minh thời gian, độ mới theo frame hay lợi ích hiệu năng.

## Mục tiêu học tập

1. Phân biệt khả năng Tick của class, trạng thái bật hiện tại, khoảng cập nhật và thứ tự xử lý.
2. Chọn Tick, một lời gọi khi trạng thái đổi hoặc timer theo yêu cầu tính năng.
3. Giải thích vì sao thay Tick Interval không tự bật một Actor đã tắt Tick.
4. Đặt quan hệ producer–consumer đúng chiều mà không ép mọi Actor sang nhóm muộn hơn.
5. Kiểm chứng việc dừng cập nhật, dọn timer và tránh nhận thông báo lặp.
6. Bàn giao thử nghiệm có dữ kiện, giới hạn và trạng thái thực thi rõ ràng.

## 1. Bối cảnh và điều kiện thực hành

Một vật trưng bày xoay mượt, một nhãn chỉ đổi khi cửa mở và một bộ lấy mẫu mỗi phần tư giây đều là “cập nhật”, nhưng không cần cùng một nhịp. Nếu đưa cả ba vào Event Tick, bạn khó phân biệt việc thực sự cần làm liên tục với việc chỉ đang hỏi lại một câu đã biết đáp án.

Bài này xây bàn thử **GalleryPulse** trong một Level riêng. Ta giữ nguyên luật trạng thái khi thay cách lập lịch, rồi dùng bộ đếm và dữ liệu trước/sau để kiểm chứng. Mọi số liệu minh họa là dữ kiện thiết kế hoặc kết quả suy luận; chúng không phải số đo từ một lần chạy Unreal đã được thực hiện.

**Điều kiện bàn thử:**

- Dự án thử nghiệm Blueprint, không cần plugin ngoài.
- Level mới `L_GalleryPulse` trong `/Game/GalleryPulse/Maps`.
- Một người chơi trong PIE; không pause, không time dilation, không mạng.
- Không dùng Tick trong Editor để thay một phiên gameplay.
- Không cố định FPS làm tiền đề nghiệm thu.
- Mesh không mô phỏng vật lý, trừ nhánh riêng ở mục 10.
- Chỉ reset dữ liệu của bàn thử trong dự án riêng hoặc bản sao.

Khái niệm tham chiếu UE 5.6. Một số trang API Epic hiện mở phiên bản 5.5 hoặc mới hơn; danh mục nguồn ghi rõ điều đó. Nếu pin hoặc tùy chọn nâng cao khác, đối chiếu node ở phiên bản đang dùng trước khi nối graph. Không sao chép mặc định từ một template rồi coi đó là quy tắc chung của engine.

## 2. Tách bốn câu hỏi trước khi cấu hình

| Câu hỏi | Ví dụ GalleryPulse | Điều chưa được bảo đảm |
|---|---|---|
| Có cần làm việc này nữa không? | Bệ chỉ xoay khi được bật trưng bày | Biến bTurning không tự ngắt lời gọi Tick |
| Bao lâu cần kết quả mới? | Bộ lấy mẫu chấp nhận nhịp 0,25 s | Khoảng cấu hình không phải số callback đã đo |
| Kết quả cần ở giai đoạn nào? | Đọc dữ liệu sau mô phỏng | Một nhóm không tự chỉ định mọi quan hệ giữa hai Actor |
| Phải chờ ai hoàn tất? | Bộ đọc cần bản xuất của bộ tạo | Reference tới Actor khác không tự tạo thứ tự Tick |

Tick là một cơ chế lập lịch cho Actor hoặc Component. Group và prerequisite thuộc về tick function, không biến mọi công việc trong Actor thành một giao dịch. Xem nền tảng tại [Actor Ticking](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6).

Với thiết kế trong bài, “không cần chạy” là quyết định nghiệp vụ. Ta vừa có cờ bảo vệ trong hàm, vừa dùng lịch phù hợp. Cờ giúp một lời gọi đến nhầm không sửa dữ liệu; ngắt lịch giúp không phải gọi công việc không cần thiết.

### 2.1. Khả năng, mặc định khởi đầu và trạng thái hiện tại

Ở C++, `PrimaryActorTick` là nơi thường cấu hình tick function chính. Cần nhận ra:

- `bCanEverTick`: khả năng được đăng ký.
- `bStartWithTickEnabled`: lựa chọn bật khi bắt đầu.
- `TickInterval`: khoảng cập nhật.
- `TickGroup`: nhóm xử lý.

Đây không phải bốn cách viết cùng một công tắc. Một class đã loại khả năng Tick không được sửa bằng cách cứ gọi bật lúc chơi. Ý nghĩa các field có trong [FTickFunction](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FTickFunction?application_version=5.5).

Trong Blueprint, mở Class Defaults, tìm Actor Tick và mở phần nâng cao nếu cần. Ghi giá trị của đúng class đang dùng. Sau đó kiểm đúng instance trong PIE, không sửa một asset khác chỉ vì tên gần giống.

### 2.2. Tắt Actor không đồng nghĩa tắt mọi Component

`Set Actor Tick Enabled` tác động tới Tick của Actor đích, không phải lệnh dừng toàn bộ hệ thống con. Component có Tick riêng cần được xem xét riêng; [Set Component Tick Enabled](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Components/Tick/SetComponentTickEnabled) là API khác.

Vật vẫn rơi do physics hoặc Component vẫn cập nhật sau khi tắt Actor Tick chưa đủ để kết luận node hỏng. Bàn thử tránh nhập nhằng: chỉ Event Tick của `BP_GP_Display` được phép thay góc `RotorMesh`.

## 3. Chọn cơ chế theo hợp đồng công việc

Không bắt đầu bằng “Tick có chậm không?”. Hãy viết yêu cầu có thể kiểm tra:

- Rotor đổi góc theo thời gian trong lúc trưng bày.
- Nhãn đúng sau mỗi lần chấp nhận đổi trạng thái.
- Bộ lấy mẫu ghi năm ảnh chụp theo lịch rồi dừng.
- Bộ đọc chạy sau Tick của producer xác định.

| Việc | Cơ chế của bài | Lý do | Không dùng để |
|---|---|---|---|
| Quay hình khi đang hoạt động | Actor Tick | Cần cập nhật hình liên tục theo delta | Xác nhận trạng thái hay tăng lượt nghiệp vụ |
| Đổi nhãn OPEN/CLOSED | Hàm đổi trạng thái và dispatcher | Chủ sở hữu biết lúc dữ liệu đổi | Polling một Boolean mỗi frame |
| Chụp dữ liệu định kỳ | Timer có handle | Có nhịp và giới hạn số lần riêng | Lấy số callback làm đồng hồ chính xác |
| Đọc sau một Tick khác | Tick prerequisite | Chỉ mô tả hai bên liên quan | Tạo dữ liệu còn thiếu |
| Khởi tạo nhãn lúc kết nối | Snapshot một lần | Chưa chắc đã có event thay đổi | Giả lập thay đổi trạng thái |

Sơ đồ này là quy trình quyết định của bàn thử, không phải sơ đồ lớp engine:

```mermaid
flowchart TD
    A["Viết đầu ra cần có"] --> B{"Biết chính xác lúc dữ liệu đổi?"}
    B -->|Có| C["Cập nhật tại điểm đổi và gửi thông báo"]
    B -->|Không| D{"Cần kết quả liên tục để trình bày?"}
    D -->|Có| E["Cân nhắc Tick khi hoạt động"]
    D -->|Không| F{"Chấp nhận kiểm tra định kỳ?"}
    F -->|Có| G["Timer có handle và điều kiện dừng"]
    F -->|Không| H["Làm rõ nguồn sự kiện hoặc yêu cầu"]
    C --> I["Khởi tạo snapshot riêng"]
    E --> J["Chốt đầu vào và delta"]
    J --> K{"Phụ thuộc physics hoặc một Tick khác?"}
    K -->|Có| L["Chọn group hoặc prerequisite đúng phạm vi"]
    K -->|Không| M["Không thêm ràng buộc thừa"]
    G --> N["Dọn lịch khi kết thúc"]
    I --> O["Kiểm chứng dữ liệu và bộ đếm"]
    L --> O
    M --> O
    N --> O
    H --> A
```

Đổi cơ chế chỉ thành công khi hợp đồng còn đúng. Nhãn cập nhật thưa hơn nhưng sai trạng thái không phải tối ưu. Cũng không cần giữ Tick chỉ vì trước đây mọi việc nằm trong một EventGraph dài.

## 4. Khoảng Tick và delta: đọc đúng đơn vị

`Set Actor Tick Interval` thay khoảng của primary tick function, không bật Tick đang tắt; có hiệu lực ở lần Tick tiếp theo theo [API Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/AActor/SetActorTickInterval).

Trong bài, `0` là lượt cập nhật mỗi frame đủ điều kiện, `0.25` dùng để quan sát hình cập nhật thưa hơn. Không nhập số âm để biểu diễn “tắt”; dùng node bật/tắt riêng rồi kiểm bằng chứng.

Không biến khoảng mong muốn thành lời hứa “chính xác bốn lần trong một giây”. Ghi thời điểm và delta thực tế, nhất là khi frame dài hoặc vừa bật lại.

### 4.1. Góc quay theo thời gian, không theo số lần gọi

Tốc độ thiết kế là `90 độ/giây`:

```text
AngleUnwrapped += SpeedDegreesPerSecond * DeltaSeconds
VisualYaw = AngleUnwrapped mod 360
RotorMesh.SetRelativeRotation(Pitch=0, Yaw=VisualYaw, Roll=0)
```

`AngleUnwrapped` là số cộng dồn để kiểm toán; `VisualYaw` dùng biểu diễn. Không dựa vào Rotation đã chuẩn hóa để tính tổng. Với thời lượng thử ngắn, lưu các biến số thực và sai số nghiệm thu rõ ràng.

Ví dụ số học độc lập với engine:

| Lần | Delta | Góc tăng ở 90 độ/s | Góc cộng dồn |
|---|---:|---:|---:|
| 1 | 0,016 s | 1,44 độ | 1,44 độ |
| 2 | 0,034 s | 3,06 độ | 4,50 độ |
| 3 | 0,050 s | 4,50 độ | 9,00 độ |

Tổng delta là `0,100 s`. Mỗi callback cộng `1 độ` chỉ cho `3 độ`, không phải `9 độ`. Đó là lỗi đơn vị trong thuật toán, không phải bằng chứng FPS máy nào.

`Delta Seconds` của Event Tick là đầu vào thời gian cho lần xử lý; tham khảo [Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/events-in-unreal-engine?application_version=5.6). Bài lưu `SumTickDelta` để so với góc do chính các callback tạo ra:

```text
Abs(AngleUnwrapped - 90 * SumTickDelta) <= 0.01 degree
```

`0,01 độ` là ngưỡng của phép thử ngắn này, không phải cam kết độ chính xác số thực trên mọi nền tảng.

### 4.2. Giới hạn của công thức

Đây là quay trang trí tốc độ không đổi, không va chạm, không tác động luật. Nó không chứng minh một thuật toán vật lý hoặc hành vi mạng giữ nguyên khi thay nhịp.

Nếu có hạn chót nghiệp vụ, dùng nguồn thời gian được thiết kế cho nghiệp vụ; không lấy `TickCount * 0.25` làm thời gian đã trôi. Đổi nhịp để giảm công việc phải nghiệm thu lại độ trễ và sai số của tính năng, không chỉ kiểm graph còn chạy.

## 5. Group và prerequisite giải quyết hai loại thứ tự

### 5.1. Group theo dữ liệu cần đọc

| Group | Cách nghĩ khi chọn | Tránh kết luận |
|---|---|---|
| Pre Physics | Chuẩn bị trước mô phỏng | Dữ liệu vật lý cũ là kết quả mới |
| During Physics | Không cần kết quả physics nhất quán của frame hiện tại | Mô phỏng chắc chắn đã xong |
| Post Physics | Quan sát sau mô phỏng | Mọi Actor cùng nhóm đã có thứ tự riêng |
| Post Update Work | Có yêu cầu sau cập nhật camera | Đưa mọi logic vào đây để “chắc là cuối” |

Pha được giải thích trong [Actor Ticking](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6). Phần chính không đọc physics, nên đổi group không làm nhãn trạng thái đúng hơn. Nhánh riêng ở mục 10 giữ hai mục tiêu tách biệt.

`TickGroup` là nhóm tối thiểu; prerequisite có thể làm thực thi muộn hơn. Đây là lưu ý của [thuộc tính TickGroup](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FTickFunction/TickGroup?application_version=5.5), không phải lý do xây chuỗi phụ thuộc không giới hạn.

### 5.2. Quan hệ producer–consumer đúng chiều

Nếu Tick của `Consumer_A` đọc dữ liệu vừa do Tick của `Producer_A` xuất:

```text
Target: Consumer_A
Node: Add Tick Prerequisite Actor
Prerequisite Actor: Producer_A
```

Đọc thành “Consumer phải chờ Producer”, không phải chiều ngược. Quan hệ chỉ áp dụng cho Tick Actor đích; Component có lịch riêng không tự được nối vào. Xem [AddTickPrerequisiteActor](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/AddTickPrerequisiteActor?application_version=5.5).

Giữ đồ thị một chiều `Producer → Consumer`. Không thêm cạnh ngược để “chờ nhau”, không dùng Delay ngẫu nhiên để vá thứ tự. Nếu dữ liệu thật được tạo bởi timer hoặc kết quả bất đồng bộ, thiết kế hợp đồng hoàn tất riêng; prerequisite không biến callback khác thành một phần Tick đang chờ.

## 6. Sản phẩm mẫu GalleryPulse: ba nhịp, một trạng thái

### 6.1. Đầu ra và trách nhiệm

Tạo các asset riêng trong `/Game/GalleryPulse/Blueprints`:

| Asset | Instance | Trách nhiệm |
|---|---|---|
| `BP_GP_Display` | `Display_A` | Sở hữu trạng thái và quay mesh khi hoạt động |
| `BP_GP_Label` | `Label_A` | Nhận snapshot khi kết nối và khi trạng thái đổi |
| `BP_GP_Sampler` | `Sampler_A` | Nhận đúng năm mẫu rồi tự dừng |

Không class nào quét mọi Actor mỗi frame để tìm đối tượng khác. Level Blueprint giữ reference đúng ba instance đã đặt. Đây là bàn thử tĩnh có chủ đích, không phải hệ thống tìm kiếm đối tượng cho sản phẩm lớn.

Baseline trước mỗi lượt:

```text
Display:
    bOpen = false
    StateSerial = 0
    bTurning = false
    TickCount = 0
    SumTickDelta = 0
    AngleUnwrapped = 0

Label:
    bConnected = false
    RefreshCount = 0
    LastSerial = -1
    LastOpen = false

Sampler:
    bSampling = false
    SampleCount = 0
    SampleRows = empty
    SampleLimit = 5
    SamplePeriod = 0.25 seconds
```

Mỗi Actor có `bReady` mặc định false. Event BeginPlay chỉ đặt `bReady=true`; không tự tạo timer hay gọi Actor khác. Điều phối kiểm tra sẵn sàng thay vì đoán thứ tự BeginPlay.

### 6.2. Phần nhìn tối thiểu

Trong `BP_GP_Display`:

1. Giữ Scene Component làm root.
2. Thêm Static Mesh Component tên `RotorMesh` dưới root.
3. Gán Cube có sẵn trong Engine Content, không sửa asset nguồn.
4. Đặt relative scale RotorMesh là `(2, 0.5, 0.2)` để thấy hướng quay.
5. Tắt Simulate Physics; collision không tham gia bài thử.
6. Đặt SceneRoot và RotorMesh là Movable để phép thử thay transform khi chạy.
7. Giữ rotation root bằng 0; chỉ RotorMesh nhận yaw.
8. Đặt Actor ở vị trí dễ quan sát; vị trí không tham gia phép nghiệm thu góc.

`BP_GP_Label` có Text Render Component tên `StateText`, đặt tách khỏi bệ để đọc được. `BP_GP_Sampler` chỉ cần root; đầu ra chính là các hàng mẫu, không cần thêm UI.

### 6.3. Tick ban đầu

| Class | Event Tick dùng trong bài? | Start with Tick Enabled | Interval |
|---|---|---|---:|
| Display | Có | False | 0 |
| Label | Không có công việc mỗi frame | False | 0 |
| Sampler | Không dùng Actor Tick | False | 0 |

Interval `0` của Label/Sampler không có nghĩa chúng đang Tick liên tục. Trạng thái bật và khả năng thực thi phải đọc riêng. Không thêm Event Tick rỗng chỉ để làm xuất hiện biến kiểm tra.

Các custom event và function điều khiển Actor đã tồn tại không được đặt bên trong Tick. Phân biệt node gọi hàm với một event được engine lập lịch trước khi nối graph.

### 6.4. Hợp đồng trạng thái Display

Tạo function `SetOpen(NewOpen: Boolean)` trả `Changed: Boolean` và dispatcher `OnOpenChanged(NewOpen: Boolean, NewSerial: Integer)`.

```text
SetOpen(NewOpen):
    if NewOpen == bOpen:
        return Changed=false

    bOpen = NewOpen
    StateSerial = StateSerial + 1
    call OnOpenChanged(bOpen, StateSerial)
    return Changed=true
```

Luật của GalleryPulse: **yêu cầu cùng giá trị không tạo phiên bản mới**. Đây không phải hành vi tự động của mọi biến Blueprint. Mọi đường đổi bOpen trong bàn thử phải đi qua hàm này.

Label không tự tăng serial; nó phản ánh snapshot của Display. Một chữ đổi trên màn hình không được dùng như bằng chứng luật đã đổi đúng một lần.

### 6.5. Quay và reset Display

Tạo function:

- `ResetStopped`: chỉ gọi khi dừng; reset biến theo baseline và yaw RotorMesh về 0.
- `StartTurning`: đặt bTurning=true rồi bật Actor Tick.
- `StopTurning`: đặt bTurning=false rồi tắt Actor Tick.
- `SetVisualInterval(Seconds)`: nhận 0 hoặc số dương; gọi node interval, không tự bật.

Event Tick:

```text
Event Tick(DeltaSeconds):
    if not bTurning:
        return

    TickCount = TickCount + 1
    SumTickDelta = SumTickDelta + DeltaSeconds
    AngleUnwrapped = AngleUnwrapped + 90 * DeltaSeconds
    VisualYaw = AngleUnwrapped mod 360
    RotorMesh.SetRelativeRotation(0, VisualYaw, 0)
```

StopTurning gọi nhiều lần vẫn để cùng trạng thái dừng. Sau khi dừng đã hoàn tất, chụp TickCount rồi chụp lại sau khoảng quan sát. Không đòi một callback đang thực thi bị quay ngược giữa chừng.

Trong phép thay interval, đổi khi Display đang dừng rồi tạo phiên PIE mới. Như vậy câu hỏi “phần khoảng chờ còn lại được giữ không?” không bị trộn vào phép so chính.

### 6.6. Label: snapshot rồi thông báo thay đổi

Tạo function `Connect(Source: BP_GP_Display Reference)` và `Disconnect`. Tạo custom event `HandleOpenChanged` đúng chữ ký dispatcher. Bind/Unbind **chính handler này**, không dùng Unbind All để ngắt subscriber khác.

Connect thực hiện theo thứ tự:

1. Nếu đang kết nối, Disconnect nguồn cũ.
2. Kiểm Source hợp lệ; nếu không, trả lỗi và giữ bConnected=false.
3. Lưu Source.
4. Đặt LastSerial=-1, RefreshCount=0.
5. Bind HandleOpenChanged vào dispatcher của Source.
6. Đặt bConnected=true.
7. Gọi ApplySnapshot với bOpen và StateSerial hiện tại của Source.

Khởi tạo snapshot không gọi Source.SetOpen. Một lần kết nối không tạo thay đổi nghiệp vụ giả.

```text
ApplySnapshot(NewOpen, NewSerial):
    if not bConnected:
        return
    if NewSerial <= LastSerial:
        return

    LastSerial = NewSerial
    LastOpen = NewOpen
    RefreshCount = RefreshCount + 1

    if NewOpen:
        StateText.SetText("OPEN")
    else:
        StateText.SetText("CLOSED")

HandleOpenChanged(NewOpen, NewSerial):
    ApplySnapshot(NewOpen, NewSerial)
```

Tài liệu [tạo handler dispatcher](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-dispatcher-events-in-unreal-engine?application_version=5.6) và [Bind/Unbind](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6) hỗ trợ thao tác node. Quy tắc serial ở trên là hợp đồng riêng của bài, không phải bảo đảm giao nhận của dispatcher.

Disconnect giữ reference/handler cần dùng, đặt bConnected=false để từ chối cập nhật mới, unbind handler nếu Source còn hợp lệ rồi bỏ Source. EndPlay gọi Disconnect. Không reset Display từ EndPlay của Label.

### 6.7. Sampler: timer có chủ sở hữu và điểm dừng

Sampler có Source kiểu BP_GP_Display Object Reference, SamplingHandle kiểu Timer Handle, custom event `CaptureSample` không input và dispatcher `OnSamplingFinished` không input.

`StartSampling(Source)` thực hiện:

1. StopSampling để xóa lịch cũ do Sampler sở hữu.
2. Kiểm Source hợp lệ, SampleLimit=5 và SamplePeriod>0.
3. Lưu Source; đặt SampleCount=0 và xóa SampleRows.
4. Đặt bSampling=true.
5. Dùng Set Timer by Event, nối CaptureSample vào delegate.
6. Time=0.25; Looping=true; Initial Start Delay=0.25; Variance=0.
7. Lưu Return Value vào SamplingHandle.

Nếu bản đang dùng có `Max Once Per Frame`, bật và ghi giá trị trong hồ sơ. Đây là điều kiện của node ở phiên bản có pin, không phải pin bắt buộc hiện diện trên mọi bản UE. Tra [Set Timer by Event](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/SetTimerbyEvent).

SampleRows có thể là mảng struct do bạn tạo, với trường ordinal, sourceSerial, sourceOpen, sourceTickCount và observedGameSeconds. Không dùng một mảng text rồi mất khả năng kiểm từng kiểu dữ liệu.

```text
CaptureSample:
    if not bSampling:
        return

    if Source is not valid:
        StopSampling()
        record BLOCKED_SOURCE
        return

    SampleCount = SampleCount + 1
    append SampleRows:
        ordinal = SampleCount
        sourceSerial = Source.StateSerial
        sourceOpen = Source.bOpen
        sourceTickCount = Source.TickCount
        observedGameSeconds = Get Game Time in Seconds

    if SampleCount >= SampleLimit:
        StopSampling()
        call OnSamplingFinished
```

StopSampling đặt bSampling=false trước rồi dùng `Clear and Invalidate Timer by Handle` bằng handle đã lưu. EndPlay gọi StopSampling. Không tạo timer trong Tick; không quên handle chỉ vì timer gắn với đối tượng có thể tự hết hiệu lực khi đối tượng bị hủy.

Năm hàng là số callback graph chấp nhận trước dừng, **không phải** cam kết callback đúng tại 0,25; 0,50; 0,75; 1,00; 1,25 giây. Xem [Gameplay Timers](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6) và [Clear and Invalidate Timer by Handle](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/ClearandInvalidateTimerbyHandle).

### 6.8. Điều phối không đoán thứ tự BeginPlay

Level Blueprint có reference tới Display_A, Label_A, Sampler_A; thêm bRunStarted=false, ReadyChecks=0 và ReadyHandle.

Event BeginPlay dùng Set Timer by Event kiểm tra sẵn sàng, Time=0.05, Looping=true, Initial Start Delay=0.05, Variance=0 và lưu Return Value vào ReadyHandle. Mỗi lần kiểm:

- Tăng ReadyChecks.
- Nếu reference nào không hợp lệ: xóa timer, ghi BLOCKED, không chạy.
- Nếu cả ba bReady=true: xóa timer trước; nếu chưa bRunStarted thì đặt true và StartTrial.
- Nếu sau 100 lần vẫn thiếu: xóa timer, ghi đối tượng chưa sẵn sàng, không đoán là lỗi hiệu năng.

Không dùng “Delay một frame” làm bằng chứng mọi đối tượng đã sẵn sàng. 100 lần là điểm dừng kiểm tra, không được diễn đạt thành đã chờ chính xác năm giây.

Trước khi StartTrial gọi StartSampling, bind handler Level Blueprint vào OnSamplingFinished. Handler gọi Display.StopTurning rồi lưu snapshot kết thúc. Như vậy không cần người thử bấm Stop PIE đúng một thời điểm tuyệt đối.

### 6.9. Vì sao chia thành ba Actor?

Ba lựa chọn có chủ ý:

1. **State chỉ ở Display:** một nơi quyết định yêu cầu có tạo phiên bản mới không; đổi cách quay không sinh đường commit khác.
2. **Label có snapshot ban đầu:** kết nối được phục hồi mà không giả lập state change; event không phải kho lưu trạng thái.
3. **Sampler sở hữu handle:** dừng đúng lịch của nó mà không vô tình xóa lịch của một hệ khác.
4. **Reset giữa phiên:** mẫu của lượt thay interval không trộn với phần tích lũy trước đó.

Nếu Source không hợp lệ hoặc bReady không đạt, bàn thử dừng có trạng thái BLOCKED. Không gán bừa một Actor cùng class để tiếp tục rồi gọi đầu ra là tương đương.

## 7. Ba lượt độc lập từ cùng baseline

Không cộng bộ đếm giữa các lượt. Dừng PIE, chọn cấu hình, lưu thành phần cần thiết rồi chạy phiên mới. Dùng mã lượt `GP-R1`, `GP-R2`, `GP-R3`.

StartTrial của cả ba lượt:

```text
Display.ResetStopped()
Label.Connect(Display)

Display.SetOpen(true)
Display.SetOpen(true)
Display.SetOpen(false)

configure Display interval for this trial
start or leave stopped according to trial
Sampler.StartSampling(Display)
```

Lệnh true thứ hai phải trả Changed=false.

| Dữ kiện sau ba yêu cầu | Kỳ vọng |
|---|---:|
| Display.bOpen | False |
| Display.StateSerial | 2 |
| Label.LastOpen | False |
| Label.LastSerial | 2 |
| Label.RefreshCount | 3 |

RefreshCount gồm snapshot serial 0 và hai thay đổi serial 1, 2. Nó không phải số yêu cầu, số frame hay số hàng mẫu.

### 7.1. GP-R1: quay liên tục và lấy mẫu

Visual interval=0. Gọi StartTurning, chờ OnSamplingFinished kết thúc rồi đọc TickCount, SumTickDelta, AngleUnwrapped và năm SampleRows.

Một phiên hoạt động bình thường phải có Tick được chấp nhận; không điền trước 75 hay 150 cho TickCount. Đối chiếu góc bằng `90 * SumTickDelta` theo sai số đã chọn. Label.RefreshCount vẫn là 3; mọi hàng mẫu đọc serial 2 và bOpen=false.

Sampler không thay state, Label không tăng refresh chỉ vì bệ quay. Đây là ranh giới cần giữ trước khi thử thay lịch.

### 7.2. GP-R2: tắt Actor Tick, timer vẫn có việc

Từ baseline mới, visual interval=0 nhưng không StartTurning. Xác nhận Actor Tick tắt; vẫn StartSampling và chờ năm hàng.

Kỳ vọng Display.TickCount=0 và AngleUnwrapped=0. Label vẫn refresh ba lần; Sampler vẫn hoàn tất năm mẫu. Ngắt Actor Tick của Display không phải ngắt mọi cơ chế lập lịch trong World.

Nếu Sampler không chạy, kiểm ready gate, source, delegate và handle trước. Không bật Tick Display để che lỗi nối timer.

### 7.3. GP-R3: hình cập nhật thưa, luật không đổi

Từ baseline mới, visual interval=0.25, gọi StartTurning. Giữ các thao tác state và Sampler như R1.

Bệ có thể đổi hướng theo bước nhìn rõ hơn. Đó là thay đổi chất lượng trình bày phải chấp nhận có chủ ý. Tiêu chí trạng thái, nhãn và số mẫu giữ nguyên.

TickCount có thể khác R1. Không yêu cầu TickCount=SampleCount: hai lịch độc lập không phải khóa pha. Đối chiếu tổng delta và góc của Display bằng dữ kiện thực ghi.

**Ngoại lệ:** nếu bệ cần nội suy mượt hoặc ảnh hưởng tương tác, R3 có thể không đạt yêu cầu sản phẩm. Giữ nhịp phù hợp cho hình hoặc thiết kế cách trình bày khác; không nới tiêu chí state để đổi lấy ít callback.

### 7.4. Bộ bàn giao và điều kiện chấp nhận

```json
{
  "fixture": "GalleryPulse",
  "moduleScope": "Single-player PIE, no pause, no time dilation",
  "assets": {
    "map": "/Game/GalleryPulse/Maps/L_GalleryPulse",
    "display": "/Game/GalleryPulse/Blueprints/BP_GP_Display",
    "label": "/Game/GalleryPulse/Blueprints/BP_GP_Label",
    "sampler": "/Game/GalleryPulse/Blueprints/BP_GP_Sampler"
  },
  "instances": {
    "stateOwner": "Display_A",
    "snapshotConsumer": "Label_A",
    "timerOwner": "Sampler_A"
  },
  "sharedExpected": {
    "requestSequence": [true, true, false],
    "changedSequence": [true, false, true],
    "stateSerial": 2,
    "open": false,
    "labelLastSerial": 2,
    "labelRefreshCount": 3,
    "sampleCount": 5,
    "sampleOrdinals": [1, 2, 3, 4, 5],
    "sampleSourceSerial": 2,
    "sampleSourceOpen": false
  },
  "trials": [
    {
      "id": "GP-R1",
      "visualIntervalSeconds": 0,
      "startTurning": true,
      "expected": {
        "angleFormula": "90 * observed.SumTickDelta",
        "maxAbsoluteAngleErrorDegrees": 0.01,
        "tickCount": "record actual; do not prescribe a frame count"
      },
      "observed": null,
      "gateResults": null,
      "executionStatus": "NOT RUN"
    },
    {
      "id": "GP-R2",
      "visualIntervalSeconds": 0,
      "startTurning": false,
      "expected": {
        "displayTickCount": 0,
        "angleUnwrappedDegrees": 0
      },
      "observed": null,
      "gateResults": null,
      "executionStatus": "NOT RUN"
    },
    {
      "id": "GP-R3",
      "visualIntervalSeconds": 0.25,
      "startTurning": true,
      "expected": {
        "angleFormula": "90 * observed.SumTickDelta",
        "maxAbsoluteAngleErrorDegrees": 0.01,
        "tickCountEqualsSampleCountRequired": false
      },
      "observed": null,
      "gateResults": null,
      "executionStatus": "NOT RUN"
    }
  ],
  "sourceLossBranch": {
    "expected": "Stop owned sampling timer; preserve real rows; record BLOCKED_SOURCE",
    "observed": null,
    "executionStatus": "NOT RUN"
  },
  "limits": [
    "No gameplay physics or networking validation",
    "No exact timer wall-clock schedule claimed",
    "Minimal prerequisite trace has no engine-frame identifier",
    "No performance measurement performed"
  ],
  "handoffStatus": "NOT RUN"
}
```

Điền observed bằng dữ liệu thật. Giữ NOT RUN nếu chưa thử; không biến bảng kỳ vọng thành ảnh chụp log tưởng tượng.

| Gate | Đầu vào | Điều kiện chấp nhận | Khi không đạt |
|---|---|---|---|
| GP-G0 | Baseline phiên mới | Đúng ba instance, nguồn hợp lệ, ready gate thành công | BLOCKED; giữ lỗi reference/readiness |
| GP-G1 | true, true, false | Changed true/false/true, serial 2 | FAIL; kiểm điểm commit |
| GP-G2 | Label kết nối trước dãy lệnh | LastSerial 2, LastOpen false, refresh 3 | FAIL; kiểm snapshot và binding |
| GP-G3 | Sampler Start một lần | Năm hàng ordinal 1–5, sau đó dừng | FAIL; kiểm handle và guard |
| GP-G4 | GP-R2 | TickCount và góc Display bằng 0, Sampler hoàn tất | FAIL; tách đường timer và Actor Tick |
| GP-G5 | GP-R1 hoặc R3 | Góc khớp 90 × SumTickDelta, state không đổi thêm | FAIL; kiểm đơn vị/nguồn sửa state |
| GP-G6 | Stop đã hoàn tất | Counter liên quan không tăng khi quan sát lại | FAIL; tìm lịch hoặc callback còn sống |

Kèm ảnh Class Defaults, graph Start/Stop, bảng số liệu và lỗi chưa giải quyết. Một ảnh cuối đúng không đủ nếu đường dừng vẫn ghi thêm dữ liệu sau đó.

Khi điền hồ sơ, mỗi mã lượt phải trỏ tới baseline riêng, năm SampleRows thật và snapshot kết thúc do OnSamplingFinished ghi. GP-G1/G2 kiểm luật và nhãn trước khi nhận mẫu; GP-G3/G4/G5 kiểm đầu ra của đúng lượt; GP-G6 cần hai mốc sau khi thao tác dừng đã hoàn tất. Ghi kết quả từng gate và vị trí bằng chứng, không gán PASS cho lượt khác chỉ vì một lượt có cùng state cuối.

**Điểm dừng bàn giao:** thiếu source/readiness hoặc chưa đủ dữ kiện xác minh thì ghi BLOCKED hay NOT RUN ở đúng gate, giữ dữ liệu đã có và không đổi thêm nhiều cấu hình để làm số khớp. Gate chức năng đã chạy nhưng sai là FAIL. Chỉ chốt toàn bộ GalleryPulse khi ba lượt chính và các điều kiện dừng được đối chiếu; nhánh prerequisite/physics phải có trạng thái riêng, không được suy từ GP-R1.

## 8. Thử thứ tự bằng một cặp producer–consumer riêng

Tạo thêm `BP_GP_Producer` và `BP_GP_Consumer`. Cả hai có Actor Tick dùng được, interval=0, Start with Tick Enabled=false và group Post Physics. Chúng không mô phỏng vật lý; cùng group để cô lập quan hệ giữa hai Tick.

Producer có ProducedSerial=0 và TraceRows mảng string. Consumer có Source reference, ReadCount=0, LastReadSerial=-1. Truyền Source trong Configure trước khi bật. Cũng dùng bReady và cổng khởi động rõ như phần chính.

```text
Producer Event Tick:
    ProducedSerial += 1
    append own TraceRows: "P serial=" + ProducedSerial

Consumer Event Tick:
    if Source invalid:
        disable own Tick
        record BLOCKED_SOURCE
        return

    ReadCount += 1
    LastReadSerial = Source.ProducedSerial
    append Source.TraceRows:
        "C read=" + ReadCount + " serial=" + LastReadSerial

    if ReadCount == 20:
        disable own Tick
        disable Source Tick
        export TraceRows
```

Hai graph chạy đồng bộ thông thường; không tự chuyển Tick sang thread khác. TraceRows dùng chung chỉ là thiết bị ghi thứ tự của bàn thử nhỏ, không phải mẫu lưu log đa luồng tổng quát.

### 8.1. Lượt không ràng buộc

Reset khi đã dừng, không thêm prerequisite, bật Producer và Consumer rồi đọc trace.

Nếu thấy Producer trước Consumer, chỉ kết luận lần thử có thứ tự đó. Đổi tên Actor, thứ tự đặt vào Level hay thấy một mẫu đúng không tạo hợp đồng lập lịch.

Nếu có Consumer đọc serial 0 lúc kích hoạt, phân biệt biên bật trong frame với đoạn ổn định sau đó. Lưu phát hiện; không tăng tay ProducedSerial để làm số đẹp hơn.

### 8.2. Lượt có prerequisite

Phiên mới, cùng baseline, trước khi bật:

```text
Consumer.AddTickPrerequisiteActor(Producer)
enable Producer Actor Tick
enable Consumer Actor Tick
```

Lưu ảnh đúng Target/Prerequisite. Quan sát đoạn cả hai cùng đủ điều kiện cập nhật, đối chiếu serial đọc với snapshot Producer đã xuất trước lượt đọc.

Không dùng riêng `LastReadSerial == Source.ProducedSerial` ngay trong hàm đọc làm bằng chứng độ mới: đó là phép gán vừa thực hiện. Bằng chứng cần cấu hình quan hệ và thứ tự điểm ghi, không chỉ giá trị cuối.

Trace tối giản **không có mã frame engine**. Nó không tự chứng minh mọi dòng P và C cạnh nhau nằm cùng frame. Hợp đồng thứ tự dựa trên API prerequisite; trace hỗ trợ phát hiện sai Target/đường cập nhật, không thay công cụ trace theo frame khi yêu cầu đó quan trọng.

### 8.3. Dừng và gỡ quan hệ

Khi đổi Source:

1. Dừng Tick Consumer.
2. Gỡ prerequisite nguồn cũ bằng `Remove Tick Prerequisite Actor`.
3. Kiểm nguồn mới hợp lệ.
4. Gán và thêm quan hệ mới.
5. Reset phiên quan sát nếu trước/sau không còn cùng mốc.
6. Bật lại theo quy trình.

Không thêm Consumer làm prerequisite của Producer. Chu trình không phải “đồng bộ chặt hơn”. Nếu Producer tắt hoặc không tạo dữ liệu mới, quan hệ thứ tự không tự tạo snapshot cho Consumer.

## 9. Đọc kết quả trước khi nói về hiệu năng

Ít callback không đồng nghĩa sản phẩm tốt hơn. Những điều có thể nghiệm thu ở GalleryPulse là state chỉ tăng phiên bản khi đổi, Label không hỏi lại mỗi frame, Sampler dừng đúng giới hạn và Display chỉ quay khi được phép.

Chưa đo thì không báo “FPS tăng 20%”, “timer luôn nhẹ hơn Tick” hay “bỏ Tick không còn chi phí CPU”. Muốn nghiên cứu hiệu năng, giữ chất lượng đầu ra, cảnh, số instance, bản dựng và điều kiện máy rồi đo trước/sau đúng phạm vi. Ghi log mỗi callback cũng là công việc phải tách khỏi logic đang khảo sát.

### 9.1. Ước lượng để chọn nơi cần đo

Ví dụ thiết kế, không phải benchmark UE:

- 120 nhãn bị hỏi 60 lần/giây: `120 × 60 = 7.200` lời hỏi/giây.
- Mỗi nhãn chỉ đổi trung bình 2 lần/giây: `120 × 2 = 240` lần phản ánh thay đổi, chưa tính khởi tạo/đăng ký.
- Chênh lệch số lần gọi chưa thể quy thành miligiây CPU nếu không biết chi phí mỗi đường.

Một event gửi tới nhiều subscriber hay callback làm việc nặng vẫn có thể tạo đợt công việc lớn. Chọn cơ chế theo nghĩa dữ liệu trước, đo lợi ích sau.

### 9.2. Ảnh chụp không phải lịch sử

Timer phù hợp với Sampler vì nó không cần biết mọi biến đổi giữa hai ảnh chụp. Nếu yêu cầu mới là ghi **mọi** lần mở/đóng dù rất nhanh, năm mẫu có thể bỏ qua trạng thái trung gian. Ghi lịch sử tại nơi chấp nhận thay đổi; không giảm khoảng timer mãi để “có vẻ đủ nhanh”.

Ảnh chụp hiện trạng và lịch sử thay đổi đều có thể đúng với mục đích riêng. Lỗi là báo một loại như thể nó là loại còn lại.

## 10. Nhánh quan sát physics có phạm vi riêng

Tạo bản sao Level thử, không trộn vào GP-R1–R3. Đặt khối mô phỏng vật lý trên sàn và Actor quan sát chỉ đọc transform của đúng Component đang mô phỏng.

Ghi Component nguồn, group đọc, interval, pause/time dilation, mục đích dùng dữ liệu và phần chưa có trace chứng minh. So Pre Physics với Post Physics từ cùng mốc.

Một giá trị Z bằng nhau giữa hai ảnh không chứng minh group tương đương: khối có thể đứng yên. Cũng không gọi During Physics là “chắc chắn có kết quả mới”.

Bài không điều khiển khối bằng thuật toán quay trang trí, không thay bước mô phỏng và không kết luận mọi nhánh asynchronous physics giống nhau. Mục tiêu là xác định **đầu vào nào đã sẵn sàng**, không xây hệ mô phỏng mới.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Cần kiểm tra | Hệ quả | Cách sửa và bằng chứng |
|---|---|---|---|
| Bệ không quay dù interval=0 | Tick tắt hoặc sai instance | Đổi khoảng lặp không khôi phục đường quay; thử nghiệm hình chưa đạt | Kiểm Target/bTurning/trạng thái Tick; đi qua StartTurning |
| Nhãn tăng refresh theo frame | ApplySnapshot còn bị gọi từ Tick | Nhãn làm việc lặp và RefreshCount không còn chứng minh số snapshot được chấp nhận | Bỏ polling; kiểm snapshot 0 rồi serial 1, 2, tổng refresh 3 |
| Hai lệnh true tạo hai serial | Không so giá trị trước commit | Yêu cầu lặp thành hai thay đổi | Guard tại chủ sở hữu, Changed true rồi false |
| Sampler không chạy khi Display tắt | Timer chưa tạo hoặc sai delegate | Bật Tick không cần thiết để che lỗi | Kiểm ready/source/CaptureSample/handle, giữ GP-R2 dừng |
| Start liên tiếp tạo lịch khó quản lý | Không clear lịch cũ của mình | Nhiều đường ghi chồng | Stop trước Start, một handle rõ chủ sở hữu |
| Có hàng thứ sáu | Thiếu guard hoặc dọn lịch sai | Giới hạn mẫu không đáng tin | False trước clear, callback kiểm cờ trước count |
| Nhãn trống đến lần mở đầu | Chỉ bind không đọc snapshot | Thiếu trạng thái khởi đầu | Connect bind rồi ApplySnapshot hiện trạng |
| Subscriber khác mất kết nối | Dùng Unbind All cho việc cá nhân | Phá luồng không thuộc mình | Unbind đúng handler/nguồn, giữ đối chứng |
| Nhiều callback làm quay nhanh | Cộng góc cố định mỗi Tick | Cùng thời gian nhưng góc khác khi nhịp đổi, phá yêu cầu tốc độ | Tốc độ nhân delta; đối chiếu tổng |
| Hình mượt nhưng state sai | Phần nhìn tự ghi bOpen | Nhiều nguồn sự thật | Chỉ SetOpen commit, nhãn/sampler chỉ đọc |
| Prerequisite có mà vẫn sai | Sai Target/chiều hoặc nguồn ở Component | Cạnh không bao phủ nơi tạo dữ liệu; Consumer có thể đọc snapshot cũ dù ảnh cuối đúng | Xác định đúng tick function và phạm vi |
| Mọi Actor sang nhóm muộn | Dùng group thay mọi quan hệ | Ràng buộc thừa không có lý do | Group theo dữ liệu; cạnh riêng khi cần |
| Actor Tick tắt mà vật vẫn rơi | Physics/Component còn hoạt động | Tưởng node hỏng | Xác định hệ di chuyển, tách fixture |
| Ít Tick được báo là FPS tăng | Không đo/không giữ chất lượng | Báo tối ưu thiếu bằng chứng | Báo counter riêng, performance chưa đo |
| Phiên mới nhận dữ liệu cũ | Chưa dọn timer/binding | Lẫn mã lượt và baseline | Stop/Disconnect idempotent, kiểm phiên mới |

Chưa biết nguyên nhân thì BLOCKED và giữ dữ liệu. Không đổi cả interval, group, binding và state logic trong một lượt rồi gán công cho một thay đổi duy nhất.

## 12. Bài thực hành

### Bài 1. Tách lịch từ yêu cầu

Một bảng triển lãm có ba việc:

- Góc trang trí đổi theo thời gian khi người xem đứng gần.
- Tiêu đề chỉ đổi khi người quản lý chọn hiện vật khác.
- Thống kê cần ảnh chụp mỗi 2 giây và dừng sau 4 mẫu.

Chọn cơ chế cho mỗi việc, nêu chủ sở hữu dữ liệu, điểm bắt đầu/dừng và bằng chứng không còn polling thừa. Không cần dùng class sẵn của GalleryPulse.

### Bài 2. Dãy yêu cầu lặp

Chủ sở hữu bắt đầu bOpen=false, StateSerial=0. Subscriber có LastSerial=-1 và nhận snapshot ban đầu đúng một lần. Đổi giá trị tăng serial một; cùng giá trị không tăng.

Chạy `true, true, false, false, true`. Tính Changed từng yêu cầu, serial cuối, số thông báo và RefreshCount nếu chỉ nhận serial mới hơn LastSerial. Vì sao không bằng số yêu cầu?

### Bài 3. Kiểm toán góc

Rotor bắt đầu góc 0, tốc độ `72 độ/s`. Dãy delta chấp nhận: `0.02, 0.03, 0.05, 0.10` giây.

Tính góc từng bước và cuối. So với graph sai cộng `2 độ`/callback. Cần lưu gì để nghiệm thu mà không giả định FPS?

### Bài 4. Quyền sở hữu timer

Sampler limit=3. Start đặt active=true và tạo lịch nhưng không lưu handle. Callback tăng count trước rồi mới kiểm active. Stop chỉ tắt Actor Tick.

Nêu ít nhất bốn chỗ cần sửa. Xử lý thế nào nếu nguồn mất trước mẫu thứ hai? Không cần gây mất dữ liệu thật.

### Bài 5. Quan hệ thứ tự

A và B cùng Post Physics, interval=0. Tick A tạo snapshot, Tick B đọc nó. Component C trong B có Tick riêng và cũng cần kết quả A.

Nêu chiều prerequisite cho B; vì sao chưa giải quyết C? Nếu A ngừng tạo dữ liệu, prerequisite có tự làm dữ liệu mới lên không? Giá trị cuối sau 10 giây có giới hạn chứng minh nào?

### Bài 6. Lịch sử hay ảnh chụp?

Lịch thay đổi thật của cửa: đóng ở 0 s, mở ở 0,20 s, đóng ở 0,35 s, mở ở 0,80 s. Sampler chụp ở 0 s, 0,50 s, 1,00 s.

Viết ảnh chụp thu được và thay đổi có thể bị che. Muốn đủ lịch sử mở/đóng thì sửa thiết kế ở đâu? Thời điểm đề cho là dữ kiện số học, không phải độ chính xác timer engine.

## 13. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án và lý do Bài thực hành 1–6</summary>

**Bài 1.** Góc có thể dùng Tick trong khoảng hoạt động, tắt khi hết nhu cầu và không sửa luật hiện vật. Tiêu đề nhận lệnh/event tại nơi lựa chọn được chấp nhận, đọc snapshot lúc kết nối. Thống kê dùng timer có handle, counter và điểm dừng ở 4; dọn khi kết thúc. Bằng chứng gồm counter phần góc, serial lựa chọn và bốn hàng dữ liệu, không chỉ một ảnh màn hình.

**Bài 2.** Changed: true, false, true, false, true. Có ba thay đổi nên serial cuối=3. RefreshCount=4: snapshot 0 cộng serial 1, 2, 3. Hai yêu cầu lặp không tạo trạng thái mới; không được phát thông báo chỉ để counter khớp số lời gọi.

**Bài 3.** Góc tăng: 1,44; 2,16; 3,60; 7,20 độ. Cộng dồn: 1,44; 3,60; 7,20; 14,40 độ. Graph sai cho 8 độ. Lưu dãy delta hoặc tổng 0,20 s, tốc độ và góc chưa chuẩn hóa; đối chiếu 72 × 0,20=14,40. Phép tính không cho biết FPS của máy.

**Bài 4.** Lưu handle lịch của mình; clear lịch cũ trước start; kiểm active/source trước khi sửa count; Stop đặt inactive rồi clear; EndPlay đi cùng đường dọn. Tắt Actor Tick không xóa timer. Nguồn mất thì dừng, ghi BLOCKED_SOURCE với số mẫu đã thật sự nhận, không thêm hàng giả để báo thành công.

**Bài 5.** Target=B, Prerequisite Actor=A. C là tick function khác; cần quan hệ đúng ở C hoặc thiết kế truyền snapshot rõ ràng. Prerequisite chỉ là thứ tự, không khiến A xuất dữ liệu nếu A không chạy. Giá trị cuối có thể đúng dù đã đọc cũ nhiều lần; cần cấu hình và trace đúng phạm vi.

**Bài 6.** Ảnh: đóng, đóng, mở. Lần mở 0,20–0,35 s có thể mất hoàn toàn khỏi ảnh chụp; không suy cửa chưa từng mở. Ghi event lịch sử tại nơi commit mỗi thay đổi, với dữ liệu và nguồn thời gian đã thiết kế. Sampler không khôi phục được event chưa lưu.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao bCanEverTick, Start with Tick Enabled và trạng thái Tick hiện tại không dùng thay nhau?
2. Đổi interval Display đang dừng có đủ để nó quay lại?
3. Tắt Actor Tick có hủy timer và ngắt mọi Component Tick?
4. Post Physics giải quyết gì, và điều gì vẫn cần prerequisite riêng?
5. Label đọc snapshot rồi dựa vào event vì sao không phải polling?
6. SampleCount=5 vì sao không chứng minh đúng 1,25 giây đã trôi?
7. Một lần chạy đúng khi bỏ prerequisite có đủ để xóa quan hệ khỏi thiết kế?
8. Giảm callback rồi cần gì trước khi báo lợi ích hiệu năng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–8</summary>

1. Đó là khả năng đăng ký, lựa chọn khởi đầu và trạng thái vận hành. Thay đổi một lớp ý nghĩa không tự khắc phục mọi lớp khác.
2. Không. Interval không bật Tick đang tắt; cần StartTurning/bật theo hợp đồng, kiểm đúng instance và graph.
3. Không. Timer dọn bằng handle; Component có lịch riêng. Bài dọn tài nguyên theo chủ sở hữu, không dùng một node như lệnh dừng cả World.
4. Chọn giai đoạn sau mô phỏng vật lý. Hai tick function cùng nhóm có quan hệ tạo–đọc cụ thể vẫn cần khai báo hoặc truyền dữ liệu tương ứng; group không tự nói A trước B.
5. Snapshot đọc một lần khi kết nối. Sau đó chỉ nhận thay đổi được chấp nhận, không lặp câu hỏi mỗi frame hay mỗi chu kỳ.
6. Count là số mẫu graph nhận. Callback theo lịch frame và điều kiện môi trường; ghi thời điểm quan sát riêng, không suy thời gian thực bằng count nhân period.
7. Không. Quan sát không thay hợp đồng; một môi trường có thể tình cờ đúng. Chỉ bỏ khi nhu cầu không còn hoặc cơ chế khác đã đáp ứng.
8. Đầu ra/chất lượng tương đương và phép đo đúng phạm vi, điều kiện ổn định. Counter là kết quả riêng, CPU/frame time/FPS cần bằng chứng riêng.

</details>

## 15. Checklist nghiệm thu

- [ ] Ghi phiên bản Unreal, đường dẫn map, cấu hình single-player và mã lượt riêng GP-R1/R2/R3.
- [ ] Chỉ đúng class/instance cấu hình Tick, tách Component tự cập nhật.
- [ ] Mỗi công việc có yêu cầu nhịp, đầu vào và điểm dừng.
- [ ] Đặt interval riêng với bật/tắt, không dùng số âm để dừng.
- [ ] Chỉ đường Tick được phép đổi góc; chỉ SetOpen commit state.
- [ ] Label nhận snapshot đầu rồi chỉ serial mới.
- [ ] Dãy true, true, false cho serial 2 và refresh 3 từ baseline.
- [ ] Đối chiếu Sampler lưu đúng handle, hàng ordinal 1–5; nhánh nguồn mất giữ số hàng thật và ghi BLOCKED_SOURCE, không bù mẫu.
- [ ] GP-R2 giữ TickCount=0 nhưng nhãn/timer vẫn đúng.
- [ ] Đối chiếu góc với SumTickDelta, không giả định FPS.
- [ ] Nêu đúng Target/Prerequisite và phạm vi Actor/Component.
- [ ] Kèm ảnh Target/Prerequisite và trace có phạm vi rõ; không dùng giá trị cuối hay trace thiếu frame ID để kết luận độ mới từng frame.
- [ ] Thử physics trên nhánh riêng, ghi Component được đọc.
- [ ] Dọn handle/binding của mình khi dừng và EndPlay.
- [ ] Điền observed và gate bằng bằng chứng thật; giữ NOT RUN/FAIL/BLOCKED đúng phần chưa đạt, không chốt cả bộ hoặc báo tối ưu từ số callback.

Thiết kế cập nhật tốt không nghĩa là “không bao giờ Tick”. Nó giúp trả lời **việc nào cần chạy, khi nào cần dữ liệu mới, phải đợi nguồn nào và dừng thế nào**. Ở GalleryPulse, thay nhịp hình không được làm đổi số lần trạng thái được chấp nhận. Ranh giới đó giúp sửa và đo từng phần mà không phá luật chung.

## Tài liệu tham khảo

Tài liệu dưới đây không phải bằng chứng GalleryPulse đã được thực thi:

1. [Actor Ticking — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6): Tick, pha và quan hệ chờ.
2. [FTickFunction — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FTickFunction?application_version=5.5): cấu hình và khả năng Tick; đối chiếu header bản dùng.
3. [TickGroup — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FTickFunction/TickGroup?application_version=5.5): nhóm tối thiểu và prerequisite.
4. [Set Actor Tick Enabled](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Actor/Tick/SetActorTickEnabled): phạm vi Actor; trang hiện hành có thể mới hơn 5.6.
5. [Set Component Tick Enabled](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Components/Tick/SetComponentTickEnabled): công tắc Component riêng.
6. [AActor::SetActorTickInterval](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/AActor/SetActorTickInterval): interval không bật Tick.
7. [AActor::AddTickPrerequisiteActor — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/AddTickPrerequisiteActor?application_version=5.5): chiều và phạm vi quan hệ.
8. [Remove Tick Prerequisite Actor](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Actor/Tick/RemoveTickPrerequisiteActor): gỡ khi đổi nguồn.
9. [Gameplay Timers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6): timer và handle.
10. [Set Timer by Event](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/SetTimerbyEvent): pin và tùy chọn phụ thuộc phiên bản.
11. [Clear and Invalidate Timer by Handle](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Time/ClearandInvalidateTimerbyHandle): dừng handle đã lưu.
12. [Events — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/events-in-unreal-engine?application_version=5.6): điểm vào gameplay và Event Tick.
13. [Creating Dispatcher Events — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-dispatcher-events-in-unreal-engine?application_version=5.6): handler đúng chữ ký.
14. [Binding and Unbinding Events — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6): đăng ký/gỡ handler.
