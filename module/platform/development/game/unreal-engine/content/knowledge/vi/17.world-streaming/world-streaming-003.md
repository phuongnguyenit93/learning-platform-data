# Dùng Data Layers để quản lý biến thể và trạng thái nội dung thế giới

> **Trọng tâm:** Một phòng trưng bày có thể giữ nguyên sàn, lối đi và bảng điều khiển nhưng thay bộ trang trí theo mùa. Data Layers giúp biểu đạt những tập nội dung đó; tuy nhiên, yêu cầu đổi trạng thái, trạng thái hiệu lực và hình ảnh thực sự quan sát được là ba loại bằng chứng khác nhau.
>
> **Nguyên tắc cốt lõi:** Tổ chức nội dung theo ranh giới có thể giải thích, rồi chỉ công bố biến thể sau khi đọc lại đúng world, đúng layer và đúng các đối tượng của lần yêu cầu hiện tại. Không lấy một lần gọi hàm thành công thay cho toàn bộ quá trình chuyển cảnh.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt Data Layer Asset với Data Layer Instance, đồng thời chọn Editor hay Runtime theo nhu cầu thật.
- Lập bảng gán Actor để nội dung thường trực không biến mất cùng một bộ trang trí.
- Giải thích trạng thái riêng của một layer và trạng thái hiệu lực khi nó nằm dưới layer cha.
- Dựng một sản phẩm Blueprint có thứ tự đổi trạng thái, cổng chấp nhận, thời hạn và đường dọn dẹp rõ ràng.
- Tách dữ liệu trạng thái, sự hiện diện của Actor đang hoạt động và quan sát hình ảnh thành các cột nghiệm thu độc lập.
- Nhận ra giới hạn của fixture không tải theo khoảng cách, không suy kết quả nhỏ thành chứng nhận hiệu năng cho thế giới lớn.
- Bàn giao asset, world, graph và hồ sơ từng ca mà không tự điền kết quả dự kiến thành kết quả đã chạy.

Bài thuộc chương **Thế giới và streaming** của module Unreal Engine với Blueprint và C++. Ví dụ là bảo tàng ảo phi bạo lực, chỉ thay biển và hình trang trí. Không mô phỏng cơ chế ngoài đời, không thu dữ liệu người dùng và không có nội dung ảnh hưởng tới an toàn vật lý.

**Giới hạn xác nhận:** Đây là đặc tả Editor/Blueprint để dựng lại. Chưa có project được biên dịch, chưa chạy PIE/Standalone, chưa cook hoặc đo bộ nhớ. Mọi hàng runtime bắt đầu là **NOT RUN**. Các giá trị tọa độ, thời hạn và capacity dưới đây là hợp đồng do bài chọn, không phải mặc định hay bảo đảm của Epic.

## 1. Vấn đề cần giải: thay nội dung mà không thay cả thế giới

Người phụ trách bảo tàng muốn hai bộ trang trí Xuân và Đông dùng cùng một khoảng sảnh. Mỗi bộ có một bảng tên và một vật trang trí hình học. Có lúc chỉ cần chuẩn bị bộ Đông, có lúc muốn tạm đóng toàn bộ nội dung theo mùa, còn sàn, ánh sáng nền và bảng thao tác phải ở đó trong mọi trường hợp.

Sản phẩm của bài giữ một world, ba Runtime Data Layer Instance và bốn Actor biến thể. Tính đúng đắn không được định nghĩa bằng “nhìn thấy có màu Xuân”. Ta yêu cầu:

1. Người khác tìm được asset tương ứng và instance trong world.
2. Từng Actor nằm đúng một layer con, không lẫn layer tổ chức của biên tập viên.
3. Chỉ một nơi có quyền gửi lệnh đổi trạng thái.
4. Mỗi lệnh được nhận có một mã và một kết quả cuối.
5. Các layer được đọc lại đúng trạng thái riêng và hiệu lực.
6. Bộ Actor đang hoạt động khớp với kỳ vọng hữu hạn của fixture.
7. Phần hình ảnh hoặc chi phí chưa quan sát được vẫn mang nhãn chưa kiểm.

## 2. Mô hình tư duy: tài sản, instance, thành viên và trạng thái

### 2.1. Asset là định nghĩa dùng lại, instance thuộc world

DLA_SeasonGate là asset trong Content Browser. Trong map MuseumSeasonLab, nó có một Data Layer Instance cụ thể. Nếu cùng asset được dùng ở map khác, không vì thế mà hai world cùng chia sẻ một trạng thái runtime.

Tách hai thứ bằng câu hỏi: “Ý nghĩa nào được đặt tên ở mức project?” và “Trong world đang chạy, tập nội dung nào được điều khiển?”. Bảng cấu hình của Lab giữ asset reference để giải quyết ý nghĩa; khi mở phiên, Lab dùng Data Layer Manager của đúng world để tìm instance tương ứng. Tìm không ra là lỗi đầu vào, không phải lý do tự tạo một instance khi đang chơi.

Không dùng display label làm khóa nghiệp vụ. Người dựng có thể đổi tên hiển thị để dễ tìm mà không muốn thay quy tắc. Bài dùng các asset đã gán trực tiếp vào ba biến cấu hình, kiểm khác nhau từng đôi, sau đó resolve thành ba instance. Như vậy, tên vẫn giúp đọc nhưng không trở thành chuỗi phải ghép ở nhiều graph.

### 2.2. Editor Data Layer không thay thế Runtime Data Layer

Một layer Editor có thể giúp người làm mỹ thuật tập trung vào biển, đồ trang trí hoặc vùng đang sửa. Nó không phải công tắc nội dung được thiết kế cho người dùng cuối. Ngược lại, Runtime Data Layer là phần của hợp đồng nội dung khi world chạy.

Trong bài không tạo một Editor Data Layer “Spring” rồi mong node runtime điều khiển nó. Nếu muốn có layer riêng cho ghi chú thiết kế, đặt tên ED_WorkNotes, đánh dấu Editor và không đưa nó vào sơ đồ điều khiển. Các ghi chú không được chứa Actor cần để nghiệm thu runtime.

### 2.3. Trạng thái riêng khác trạng thái hiệu lực

Dùng thứ tự khái niệm Unloaded < Loaded < Activated để đọc quan hệ cha–con. Một layer con có thể được yêu cầu Activated nhưng bị cha giới hạn ở Loaded hoặc Unloaded. Vì vậy báo cáo phải giữ cả LocalState và EffectiveState.

Ví dụ tính theo hợp đồng phân cấp:

| Cha Gate | Xuân riêng | Xuân hiệu lực dự kiến | Điều chưa chứng minh |
|---|---|---|---|
| Activated | Activated | Activated | Hình ảnh đã vẽ đúng |
| Loaded | Activated | Loaded | Chi phí tài nguyên đã được đo |
| Unloaded | Activated | Unloaded | Mọi byte liên quan đã được trả cho hệ thống |
| Activated | Unloaded | Unloaded | Không còn asset dùng chung bởi nơi khác |

Ba trạng thái là ý nghĩa điều khiển của nội dung, không phải ba con số đo RAM. Khi Activated được đọc lại, ảnh vẫn phụ thuộc view, component visibility, material và renderer. Khi Unloaded được đọc lại, một asset dùng chung có thể còn do đối tượng khác sử dụng. Không lấy tên enum làm kết quả profiler.

[API EDataLayerRuntimeState, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/WorldPartition/DataLayer/EDataLayerRuntimeState?application_version=5.5) là nơi tra ba giá trị enum. Các cổng và bảng ứng dụng trong bài là thiết kế của fixture.

### 2.4. Data Layer là một phần của điều kiện nạp

Ở world có spatial streaming, còn phải xét vị trí, runtime grid, nguồn streaming và cấu hình Actor. Activated cho một layer không có nghĩa mọi Actor của nó ở mọi nơi đều lập tức hiện ra.

Để cô lập bài học, toàn bộ bốn Actor trang trí được đặt **Is Spatially Loaded=false**. Bảng điều khiển cũng không spatial và không thuộc Runtime Data Layer. Bài không cần di chuyển người dùng hay thêm nguồn nạp để giải thích một biến thể không xuất hiện. Đây là lựa chọn dạy học, không phải hướng dẫn tắt spatial loading cho cả thế giới lớn.

[World Partition, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine?application_version=5.6) hỗ trợ đối chiếu các lớp điều kiện đó. Không sao chép cấu hình grid mặc định từ một phiên bản website vào project mà chưa kiểm engine thực.

## 3. Chọn ranh giới layer trước khi viết graph

Có ba câu hỏi cần trả lời cho từng Actor: nó thuộc biến thể nào, phải tồn tại ở mọi biến thể hay không, và ai có quyền điều khiển nó.

| Nhóm | Quyết định trong Lab | Vì sao |
|---|---|---|
| Sàn, tường, ánh sáng nền cố định | Không vào Runtime Data Layer nào | Không được mất khi người dùng đóng trang trí |
| Bảng điều khiển, PlayerController, Pawn | Không vào Runtime Data Layer nào | Giữ đường hồi phục và nơi hiển thị lỗi |
| Hai Actor Xuân | Chỉ thuộc Spring | Tránh kết quả gán nhiều layer phụ thuộc một logic ngoài bài |
| Hai Actor Đông | Chỉ thuộc Winter | Có thể kiểm kê tập thành viên chính xác |
| SeasonGate | Là cha của hai instance con, không chứa Actor trực tiếp | Cô lập ảnh hưởng phân cấp |
| Ghi chú biên tập | Nếu có thì Editor riêng, không dùng runtime | Tách tiện ích làm việc khỏi nội dung chạy |

Không gán cùng Actor trang trí vào cả Gate và Spring. Bài cần quan hệ cha–con của instance, không phải thêm nhiều membership vào Actor. Nếu muốn học nhiều membership, phải xác định logic của world và version riêng; không suy từ quan hệ cây sang phép AND/OR giữa các tập độc lập.

Ranh giới tốt còn có nghĩa không tạo hard reference đã lưu từ Manager tới từng Actor trang trí. Một manager thường trực trỏ vào đồ có thể nạp/gỡ vừa làm thiết kế khó hiểu vừa có thể tạo dependency không mong muốn. Lab chỉ giữ asset reference và instance Data Layer; Actor được quan sát bằng truy vấn hữu hạn tại thời điểm kiểm.

## 4. Sản phẩm mẫu: Museum Seasonal Layer Lab

### 4.1. Đầu ra cần dựng

Tạo map World Partition tên L_MuseumSeasonLab. Các hàm recipe do người học tạo, không phải node sẵn. Không dùng Level Blueprint để giữ lệnh. Sản phẩm gồm:

| Asset / thành phần | Vai trò |
|---|---|
| DLA_SeasonGate | Runtime Data Layer Asset cho cổng chung |
| DLA_SeasonSpring | Runtime asset cho bộ Xuân |
| DLA_SeasonWinter | Runtime asset cho bộ Đông |
| BP_SeasonDecoration | Actor trang trí không Tick, có dữ liệu Variant/Part |
| BP_SeasonLab | Actor thường trực, duy nhất nơi đổi trạng thái |
| BP_SeasonPC | PlayerController route input và giữ HUD |
| BP_SeasonPawn | Pawn có camera tĩnh, không logic đổi layer |
| BP_SeasonMode | Chọn PC/Pawn cho map |
| WBP_SeasonHUD | Chỉ hiển thị snapshot từ Lab |
| E_SeasonCommand | Spring, Winter, PreloadWinter, ParentLoaded, ParentUnloaded, Clear |
| E_SeasonStage | Booting, Ready, Quiescing, Applying, Fault, Closed |
| ST_SeasonSample / ST_SeasonReport | Dữ liệu quan sát và kết quả của một operation |

### 4.2. Hình học và đồ trang trí

Sử dụng đơn vị Unreal mặc định cm của fixture. Sàn cube có tâm (0,0,-20), kích thước đầy đủ (1800,1400,40), collision BlockAll. Tường phía sau ở (0,650,200), kích thước (1800,40,400). Hai tường bên ở X=±880, Y=0, Z=200, kích thước (40,1300,400). Không cần trần; không để cảnh thử phụ thuộc nắng chuyển theo thời gian.

BP_SeasonPawn có SceneRoot và Camera, camera đặt world tại (0,-900,220), hướng nhìn tới (0,100,150). Chọn FOV=75, không shake, không tự xoay. Người học căn rotation bằng Look At trong Editor hoặc tự ghi rotation cuối vào hồ sơ. Không dùng ảnh nhìn từ Editor thay camera runtime.

Bốn instance BP_SeasonDecoration có dữ liệu:

| Variant | Part | ID | Vị trí tâm | Hình / chữ |
|---|---|---|---|---|
| Spring | Board | SPR_BOARD | (-220,200,180) | Bảng “Bộ Xuân” |
| Spring | Form | SPR_FORM | (180,200,90) | Khối hình học xanh lá |
| Winter | Board | WIN_BOARD | (-220,200,180) | Bảng “Bộ Đông” |
| Winter | Form | WIN_FORM | (180,200,90) | Khối hình học xanh dương |

Các vị trí trùng giữa hai biến thể có chủ đích. Bình thường chỉ một bộ Activated. Nếu thấy hai bảng chồng nhau thì đó là tín hiệu kiểm gán hoặc nguồn điều khiển, không phải lý do dời một bộ sang chỗ khác để che lỗi.

Board dùng một StaticMeshComponent phẳng và TextRenderComponent. Form dùng cube kích thước 140×140×180 hoặc một mesh hình học đơn giản tương đương đã ghi revision. Tất cả NoCollision, không simulate, không Tick, Is Spatially Loaded=false, Include Actor in HLOD=false cho fixture. Không đặt đèn hay âm thanh trong các layer biến thể; giảm số hệ cần lý giải.

### 4.3. Cấu hình Data Layer Instance

Trong Content Browser tạo đúng ba Data Layer Asset và đặt loại Runtime. Từ Data Layers Outliner của đúng world, tạo instance từ từng asset. Kéo Spring và Winter thành hai con trực tiếp của Gate. Không thêm tổ tiên Runtime khác, không External Data Layer, không load filter Client Only/Server Only.

Đặt Initial Runtime State của cả ba instance là Unloaded. Đánh dấu các trạng thái tải/hiện trong Editor sao cho có thể biên tập, nhưng ghi riêng chúng với Initial Runtime State. Một hàng bị ẩn ở Editor không được dùng làm oracle khi Play.

Gán hai Actor Xuân chỉ vào Spring, hai Actor Đông chỉ vào Winter; kiểm từng Actor bằng Details và bảng inventory. Gate không nhận Actor. Sàn, Lab, Pawn, đèn và bảng điều khiển không nhận layer nào trong bộ ba.

[Hướng dẫn Data Layers của Epic](https://dev.epicgames.com/documentation/unreal-engine/world-partition-data-layers-in-unreal-engine) giới thiệu asset/instance và Outliner. Trang không ghim phiên bản được kiểm ở nhánh 5.9; vì thế các chi tiết phụ thuộc phiên bản phải đối chiếu bản cài. Phần triển khai dùng hợp đồng ba instance đơn giản và các API 5.5 có tên rõ, không dựa vào tính năng mới của nhánh đó.

### 4.4. Bảng lệnh và oracle

Mỗi lệnh là một cấu hình đích đầy đủ, không phải “đảo trạng thái hiện tại”. Bấm Spring hai lần không được biến thành tắt Xuân.

| Command | Gate riêng | Spring riêng | Winter riêng | Spring hiệu lực | Winter hiệu lực | Active probe kỳ vọng |
|---|---|---|---|---|---|---|
| Spring | Activated | Activated | Unloaded | Activated | Unloaded | SPR_BOARD + SPR_FORM |
| Winter | Activated | Unloaded | Activated | Unloaded | Activated | WIN_BOARD + WIN_FORM |
| PreloadWinter | Activated | Unloaded | Loaded | Unloaded | Loaded | Không có probe đã BeginPlay |
| ParentLoaded | Loaded | Activated | Unloaded | Loaded | Unloaded | Không có probe đã BeginPlay |
| ParentUnloaded | Unloaded | Activated | Unloaded | Unloaded | Unloaded | Không có probe đã BeginPlay |
| Clear | Unloaded | Unloaded | Unloaded | Unloaded | Unloaded | Không có probe đã BeginPlay |

Trong bảng, “probe” là BP_SeasonDecoration đã đánh bStarted=true tại BeginPlay. Bộ đếm không phải bộ đếm mọi UObject trong bộ nhớ. Row PreloadWinter xác nhận ý định và trạng thái layer, không báo đã đo số byte của Đông.

Không tự suy enum bằng số để tính minimum trong Blueprint sản phẩm. Hàm DecodeCommand trả bảng đích tường minh và các bộ ID kỳ vọng. Hàm ExpectedEffective cũng là bảng tường minh cho sáu lệnh. Điều này giúp người đọc phát hiện sai mapping mà không phụ thuộc ordinal của enum trong code.

### 4.5. Lựa chọn thiết kế và đánh đổi

1. **Ba layer, một cây nhỏ:** đủ phân biệt own/effective, nhưng không bao phủ mọi cây nội dung.
2. **Nội dung không spatial:** bỏ biến khoảng cách để thấy rõ Data Layer; chưa nghiệm thu streaming quanh người chơi.
3. **Lệnh đầy đủ thay toggle:** dễ tái hiện và log; cần duy trì bảng mục tiêu khi thêm lệnh.
4. **Gate Unloaded trước khi áp đích:** tạo ranh giới yên tĩnh, tránh hai bộ cùng active; có thể tăng chi phí chuyển và không hứa chuyển mượt.
5. **Không tham chiếu Actor biến thể đã lưu:** tránh giữ identity cũ sau unload/reload; phải kiểm kê ở thời điểm quan sát.
6. **Hai lần đọc liên tiếp đạt:** giảm việc công bố từ một snapshot thoáng qua; không chứng minh mọi khung hình trung gian hoàn hảo.
7. **Fault không tự rollback về “mùa trước”:** khi một setter hoặc readback lỗi, không giả định còn trạng thái đầu; người dựng giữ report và bắt đầu world mới sau sửa nguồn.

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 6–11 triển khai cùng một Museum Seasonal Layer Lab: audit nguồn → resolve đúng world → hạ Gate → áp hai con rồi Gate → đọc trạng thái/probe → công bố hoặc Fault → đóng phiên. Đầu vào cần bàn giao gồm ba asset/instance, cây đã kiểm, inventory bốn Actor và bảng sáu lệnh; đầu ra gồm map/graph hoàn chỉnh, hồ sơ từng command và giới hạn hình ảnh/tài nguyên riêng, không chỉ một ảnh bộ Xuân.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | SourceRevision, ba Runtime asset/instance, hierarchy, membership và cấu hình nonspatial | Sửa nguồn trước world mới; không lấy tên layer hoặc bool audit thay inventory thực |
| Bind và khởi tạo | Cùng world/authority, đúng hai chiều PC–Lab, BOOT_CLEAR và mẫu đầu | Giữ reason cùng Stage; bind được nhận chưa có nghĩa Ready |
| Nhận ý định | Caller, Stage, CommandSerial, command đích và BeforeSample của cùng operation | Giữ REJECT riêng; không tăng serial, thêm setter hay xóa báo cáo trước cho click bị từ chối |
| Chuyển nội dung | SetterRows có thứ tự, local/effective/probe cùng SampleSeq và hai lần khớp | Thiếu một lớp thì chưa commit; giữ dữ liệu chờ hoặc Fault đúng reason, không lặp setter để ép kết quả |
| Công bố | Một SUMMARY, LastCommitted đúng sau readback và HUD đủ field | Giữ Pending tách lịch sử; ảnh mùa mới không thay cổng active ID hoặc chứng minh chuyển tiếp mượt |
| Đóng và chuyển giao | CLOSE_CLEAR hoặc CleanupRequestedOnly đúng đường; timer/ref có owner; hồ sơ môi trường và Unknowns | Chưa quan sát giữ NOT RUN; cleanup đã gửi không trở thành cleanup đã xác nhận hay số đo bộ nhớ |

Bảy lựa chọn ở mục 4.5 phải có dấu vết tương ứng. Chẳng hạn, **lệnh đầy đủ** được đối chiếu qua D08, **Gate không recursive** qua local/effective ở D05–D06, **không giữ Actor biến thể** qua dữ liệu thuần trong report, và **hai sample khớp** qua SampleSeq/thời điểm thực. Đây là những đánh đổi của fixture này, không phải cam kết áp dụng nguyên trạng cho mọi cây Data Layer.

**Ngoại lệ cần bàn giao rõ:** command Spring có các enum đích khớp nhưng ActiveIds rỗng ở sample đầu. Chưa có đủ điều kiện commit: giữ sample với bProbeMatch=false và tiếp tục trong hạn; nếu không hội tụ thì Fault theo hợp đồng. Không tạo SPR_BOARD giả hoặc dùng ảnh Xuân ở command khác bù vào. Ngược lại, khi hai sample state/probe đạt, chỉ được xác nhận StateAndProbeContractMatched; VisualObservation và MemoryEvidence vẫn giữ trạng thái chưa có bằng chứng tương ứng.

## 5. Luồng đầu-cuối và các bất biến

```mermaid
flowchart TD
    A[Audit world và thành viên] --> B[Bind PC và Lab]
    B --> C[Resolve ba instance]
    C --> D{Đủ ngữ cảnh và authority?}
    D -->|Không| E[Setup Fault có reason]
    D -->|Có| F[Ready với snapshot]
    F --> G[Nhận một command]
    G --> H{Hợp lệ và không Busy?}
    H -->|Không| I[REJECT không đổi operation]
    H -->|Có| J[Quiescing: Gate Unloaded]
    J --> K{Readback và probe yên?}
    K -->|Chưa| L{Còn hạn và dữ liệu hợp lệ?}
    L -->|Có| J
    L -->|Không| M[Fault giữ bằng chứng]
    K -->|Có| N[Áp hai con rồi Gate]
    N --> O[Đọc local và effective]
    O --> P[Đếm active probe theo ID]
    P --> Q{Hai sample liên tiếp khớp?}
    Q -->|Không| R{Còn hạn?}
    R -->|Có| O
    R -->|Không| M
    Q -->|Có| S[Commit command và report]
    S --> F
    M --> T[Khóa lệnh và yêu cầu cleanup]
```

Các bất biến được giữ trước mọi side effect:

- Chỉ BP_SeasonLab đã bind với OwnerPC nhận lệnh.
- Chỉ Ready nhận lệnh đổi; Close có quy tắc riêng, không chen giữa một operation.
- CommandSerial chỉ tăng sau tất cả guard và trước setter đầu.
- Quiescing chưa làm LastCommittedCommand thành command mới.
- LocalReadback, EffectiveReadback và ActiveIds cùng một SampleSeq.
- Mỗi CommandSerial có tối đa một terminal report.
- REJECT không xóa LastReport và không tăng CommandSerial.
- Không poll vô hạn: có deadline, max gap, sample capacity và giới hạn phiên.
- Các biến thể không quyết định trạng thái của Lab.
- UI chỉ nhận snapshot, không gọi trực tiếp Data Layer Manager; luôn có chữ trạng thái, không chỉ màu.

Tính nguyên vẹn của một command là nguyên vẹn về báo cáo và quyền công bố, không phải transaction nguyên tử của engine. Ba setter là ba lời gọi có thứ tự. Nếu lời gọi thứ hai thất bại, bài không giả định lời gọi thứ nhất chưa xảy ra. Đó là lý do phải đi Fault và giữ từng kết quả.

## 6. Schema và các hàm nền

### 6.1. Dữ liệu cấu hình và phiên

Trong BP_SeasonLab, tạo:

| Biến | Kiểu / giá trị | Ý nghĩa |
|---|---|---|
| GateAsset, SpringAsset, WinterAsset | Data Layer Asset object reference, instance editable | Đầu vào asset, không phải Actor reference |
| OwnerPC | BP_SeasonPC reference, chỉ gán khi Bind thành công | Bên được gửi lệnh |
| LayerManager | Data Layer Manager reference | Resolve từ world hiện tại |
| GateInstance, SpringInstance, WinterInstance | Data Layer Instance references | Cache của cùng phiên/world |
| Stage | E_SeasonStage, Booting | Cổng nhận lệnh |
| SessionLabel | String không rỗng, ví dụ MSL-R01 | Dấu vết fixture, không định danh con người |
| CommandSerial / UserAcceptedCount | Hai Integer, 0 | Serial mọi operation / quota riêng người dùng |
| SampleSeq | Integer, 0 | Mã sample trong command hiện tại |
| LastCommittedCommand | Command + bHasCommitted=false ban đầu | Không suy từ giá trị enum mặc định |
| PendingCommand | Command + bHasPending | Ý định đang xử lý |
| PhaseStartedAt, LastPollAt | Float thời gian game | Deadline và gap |
| MatchStreak | Integer, 0 | Số sample liên tiếp khớp |
| TimerHandle | Timer Handle | Đúng handle do Lab tạo |
| Samples | Array ST_SeasonSample, capacity 240 | Dữ liệu hữu hạn cho command |
| LastReport | ST_SeasonReport + bHasReport | Báo cáo cuối độc lập với request bị từ chối |
| bCloseAfterClear | Bool=false | Chỉ Close từ Ready |
| PulseCount | Integer, 0 | Ngân sách sampler của phiên |
| bTerminalIssued | Bool=false | Hàng rào báo cáo một lần |

Dùng thời gian game từ Get Game Time in Seconds. Bài không hỗ trợ Pause, time dilation hoặc đổi world giữa command; các điều kiện ấy là thay revision. Chưa đo latency ngoài đời hay chi phí I/O bằng đồng hồ này.

ST_SeasonSample gồm SessionLabel, CommandSerial, SampleSeq, StageAtSample, GameTime, Gap, ba LocalState, ba EffectiveState, ActiveIds array, InvalidProbeCount, bStateMatch, bProbeMatch, bSourceValid, Reason. ActiveIds phải sorted ổn định để log, nhưng so tập bằng exact membership/count chứ không dựa thứ tự trả của Get All Actors Of Class.

ST_SeasonReport giữ AcceptedCommand, DesiredStates, SetterRows theo thứ tự, BeforeSample, LastSample, Outcome, Reason, PhaseElapsed, CleanupStatus và RuntimeEvidence. Khởi đầu RuntimeEvidence=NOT RUN ở tài liệu; chỉ người dựng mới điền bằng quan sát thực.

### 6.2. DecodeCommand và ExpectedActiveIds

DecodeCommand dùng Switch on E_SeasonCommand, xuất ba trạng thái đích theo mục 4.4 và bKnown. Default trả bKnown=false, không dùng Spring làm fallback.

ExpectedActiveIds trả array hai ID cho Spring/Winter, array rỗng cho bốn lệnh còn lại. Không làm hàm ấy đọc live state: expected phải đến từ command bất biến, không lấy observed làm oracle.

Hàm ValidateAssets kiểm cả ba reference hợp lệ, khác nhau từng đôi và SessionLabel có nội dung sau trim. Trong Editor người dựng còn kiểm loại Runtime, cây và membership. Những kiểm thủ công được ghi vào bSourceAudited cùng SourceRevision, không được gọi là API đã tự xác minh mọi asset.

### 6.3. Kiểm sở hữu

ContextValid trả true chỉ khi OwnerPC hợp lệ, OwnerPC.LabRef==self, cùng world, PC đang giữ đúng Pawn dự kiến và LayerManager/ba instance còn hợp lệ. Cùng world được bảo đảm bằng việc resolve manager từ self và bind PC của world đang chạy; nếu thay level hoặc manager bị hủy, EndPlay đóng phiên.

Không tạo manager bằng Construct Object. Nó thuộc hệ World Partition. Nếu node Get Data Layer Manager trả None, giữ lỗi NO_LAYER_MANAGER; không tự chế UObject cùng class để vượt qua guard.

Bài chạy Standalone một người dùng và yêu cầu Has Authority tại Lab khi bind và trước setter. Các load filter giữ mặc định None. Khi chuyển sang network hoặc Client Only/Server Only, cần thiết kế chủ thể được quyền gọi lại; không xóa guard authority chỉ để làm một ca khách “có vẻ hoạt động”. [SetDataLayerInstanceRuntimeState, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/WorldPartition/DataLayer/UDataLayerManager/SetDataLayerInst-?application_version=5.5) nêu ranh giới phía thực thi của API.

### 6.4. Kiểm lớp nguồn trong phiên

Mọi poll giữ lại SourceRevision và đọc lại các reference của PC, manager, instance. Dữ liệu cấu hình editable được chốt khi Bind; UI không được sửa asset reference giữa chừng. Nếu người dựng debug sửa biến đầu vào sau Bind, đánh CONFIG_CHANGED và Fault thay vì resolve sang layer khác trong command cũ.

Các kiểm này không phát hiện mọi sửa nguồn từ console hoặc Sequencer. Vì thế fixture cấm nguồn điều khiển ngoài Lab trong các ca nền, và report phải ghi có hay không ca can thiệp chủ động. Việc không phát hiện một writer bên ngoài không chứng minh writer ấy không tồn tại.

## 7. BP_SeasonDecoration: đối tượng quan sát, không phải người điều khiển

Tạo Actor với SceneRoot, ShapeMesh và LabelText; probe sai tuple là INVALID_PROBE, không bỏ qua. Bật hay tắt component dựa trên Part trong Construction Script chỉ để tạo hình Board hoặc Form. Không gọi Data Layer Manager ở Construction Script, BeginPlay hoặc EndPlay. Chỉ Lab thay trạng thái layer.

Thêm các biến instance editable Variant, Part và EntryId. Chọn Variant từ enum chỉ có Spring/Winter; Part chỉ có Board/Form. EntryId là Name nhưng phải khớp bảng bốn giá trị ở mục 4.2. Không tự suy EntryId từ tên Actor vì việc duplicate Actor trong Editor có thể thêm hậu tố.

Biến bStarted mặc định false, không editable. BeginPlay đặt true. EndPlay đặt false; không gửi “mùa đã đóng” cho Manager, không giữ callback sang một phiên mới. Probe không có timer và không giữ reference của Lab.

Tạo hàm ReadProbe thuần dữ liệu, trả bStarted, Variant, Part, EntryId và bConfigurationValid. bConfigurationValid kiểm tuple theo bảng:

```text
Spring + Board -> SPR_BOARD
Spring + Form  -> SPR_FORM
Winter + Board -> WIN_BOARD
Winter + Form  -> WIN_FORM
mọi tổ hợp khác hoặc ID không khớp -> false
```

Construction Script làm đúng hình không chứng minh membership. Hai lớp kiểm riêng: inventory Editor xác nhận Actor thuộc layer nào; ReadProbe xác nhận Actor đang quan sát tự khai báo đúng tuple nào. Nếu copy SPR_BOARD sang Winter nhưng giữ Variant=Spring, kiểm tập active sẽ phát hiện không đúng kỳ vọng Winter. Nếu đồng thời sửa cả tuple lẫn membership sai theo cùng cách, vẫn cần đối chiếu inventory nguồn; không có phép kiểm nội bộ nào thay được mọi audit đầu vào.

Trong fixture không có instance BP_SeasonDecoration nào khác ngoài bốn Actor. Tất cả ca thêm bản sao phải phục hồi sau thử. Không dùng một class chung đang xuất hiện ở nhiều phần project rồi kết luận mỗi Actor trả về đều thuộc Lab.

## 8. Bind, khởi tạo và snapshot ban đầu

### 8.1. BP_SeasonPC sở hữu input và HUD

BP_SeasonMode chọn BP_SeasonPC và BP_SeasonPawn. World Settings dùng đúng GameMode Override; lưu world/actor/asset đã sửa và kiểm lỗi nguồn trước Play. Pawn chỉ có camera tĩnh, không phím đổi biến thể, không nguồn input khác. PC tắt mouse cursor vì bài dùng phím; có thể thêm nút ở revision sau nhưng phải đi cùng SubmitCommand.

Trong Event BeginPlay của PC:

1. Đặt bClosing=false, LabRef=None, HUDRef=None.
2. Get All Actors Of Class BP_SeasonLab; yêu cầu đúng một Actor hợp lệ.
3. Lưu LabRef ứng viên, Create Widget WBP_SeasonHUD với Owning Player=self. Nếu tạo lỗi, xóa LabRef, ghi UI_CREATE_FAILED và không bind, không mở operation.
4. Lưu HUDRef và Add To Viewport, rồi gọi Lab.BindOwner(self). Cặp tham chiếu PC→Lab đã có trước khi Lab mở operation.
5. Nếu BindOwner bị từ chối, gỡ HUD, xóa LabRef và ghi lỗi cấu hình; không route phím.
6. Nếu bind được nhận, gọi Lab.RequestSnapshot(self), chuyển kết quả sang HUD.RenderSnapshot. Fault sau bind vẫn được hiển thị, không bị gọi là Ready.

Không bắt Lab phải hoàn tất BeginPlay trước PC. BP_SeasonLab không đổi layer trong BeginPlay; toàn bộ tạo phiên nằm trong BindOwner có guard. Các biến mặc định phải đủ dùng trước BeginPlay, hoặc EnsureInitialized do BindOwner gọi đúng một lần thiết lập chúng. Không dùng Delay 0.2 để đoán thứ tự khởi tạo.

PC nhận phím 1–6 để gửi sáu command theo thứ tự bảng mục 4.4; Escape gửi BeginClose. Các sự kiện là Pressed, không dùng lặp Hold mỗi Tick. Mỗi handler kiểm !bClosing, LabRef hợp lệ và LabRef.OwnerPC==self trước khi gọi. Kết quả REJECT được đưa vào vùng LastRequestMessage riêng, không ghi đè LastReport.

Để cập nhật HUD, Lab sau mỗi thay đổi Stage hoặc sample đã chọn gọi OwnerPC.ReceiveSnapshot. PC kiểm Sender==LabRef và !bClosing trước RenderSnapshot. Tại Closed, PC render snapshot cuối trước, rồi gỡ HUD ở phần đóng chủ động hoặc để màn hình kết quả nếu người dựng chọn rõ; bản bài chọn giữ HUD kết quả Closed và khóa phím 1–6. EndPlay luôn Remove From Parent và xóa references của PC.

### 8.2. BindOwner của Lab

Hàm nhận CallerPC và xuất bAccepted/Reason:

```text
Nếu Stage != Booting hoặc OwnerPC đã được gán:
    trả false, ALREADY_BOUND
Nếu CallerPC không hợp lệ hoặc không thuộc đúng world:
    trả false, INVALID_OWNER
Nếu !HasAuthority hoặc SourceRevision rỗng hoặc !bSourceAudited:
    trả false, SOURCE_NOT_READY
Nếu ba asset không hợp lệ/không khác nhau:
    trả false, INVALID_ASSETS

Lấy Data Layer Manager từ world context của self
Nếu None:
    trả false, NO_LAYER_MANAGER

Resolve Gate/Spring/Winter bằng Get Data Layer Instance from Asset
Nếu bất kỳ None hoặc các instance trùng nhau:
    trả false, INVALID_INSTANCES

Chốt cấu hình; gán OwnerPC; bInitialized=true; kiểm CallerPC.LabRef==self
Chốt ExpectedPawn=CallerPC.GetPawn, yêu cầu đúng BP_SeasonPawn hợp lệ
Đọc sample nguồn ban đầu
Nếu local ba layer không đều Unloaded:
    Fault INITIAL_STATE_MISMATCH; trả accepted=true kèm trạng thái Fault

Mở operation nội bộ Clear, Label=BOOT_CLEAR
Bắt đầu Quiescing như mục 9
trả true, INITIALIZING
```

Ở đây accepted=true nghĩa bind được nhận, không có nghĩa phiên đã Ready. PC hiển thị Stage và Reason thật. Một bind đi Fault vẫn có chủ sở hữu đủ rõ để yêu cầu Close hoặc đọc report; không tự hủy Actor Lab để làm mất bằng chứng.

Get Data Layer Manager thuộc World Partition Blueprint Library; [API UWorldPartitionBlueprintLibrary, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/WorldPartition/UWorldPartitionBlueprintLibrary?application_version=5.5) liệt kê hàm BlueprintCallable nhận WorldContextObject và trả Data Layer Manager. Với engine cài khác, đối chiếu node trong thư viện của bản đó. Các hàm manager tiếp theo cũng có đối chiếu API 5.5, không trộn target Data Layer Subsystem cũ chỉ vì tên gần giống.

Get Data Layer Instance from Asset nhận target LayerManager và đúng biến asset. Không dùng Get All Objects Of Class hoặc duyệt instance của các world khác. Giữ kết quả trong phiên hiện tại; khi world kết thúc, tham chiếu mất hiệu lực và không được tái sử dụng cho map kế tiếp.

### 8.3. ReadSample: đọc mà không điều khiển

ReadSample không có setter, không phải snapshot nguyên tử toàn engine. Nó lấy một mốc Now bằng Get Game Time in Seconds, đọc local/effective của Gate, Spring, Winter, rồi truy vấn các probe hiện có. Không gọi lại setter từ bên trong getter khi thấy chưa đạt.

[GetDataLayerInstanceRuntimeState, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/WorldPartition/DataLayer/UDataLayerManager/GetDataLayerInst-_3?application_version=5.5) và [GetDataLayerInstanceEffectiveRuntimeState, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/WorldPartition/DataLayer/UDataLayerManager/GetDataLayerInst-_4?application_version=5.5) là hai phép đọc cần giữ thành hai trường, dù ở một ca chúng tình cờ giống nhau.

CollectActiveIds dùng Get All Actors Of Class BP_SeasonDecoration vào một mảng local:

- Với mỗi Actor hợp lệ, gọi ReadProbe.
- bStarted=false thì ghi StartedFalseCount nếu muốn chẩn đoán, không tính nó là active.
- bStarted=true nhưng bConfigurationValid=false thì tăng InvalidProbeCount.
- bStarted=true và valid thì thêm EntryId vào ActiveIds; nếu ID đã có, đánh DUPLICATE_ACTIVE_ID.
- Không giữ mảng Actor vào biến member hay LastReport. Chỉ giữ Name/enum và số đếm.
- Cuối hàm, exact count và exact membership mới cho bProbeMatch.

Một Actor trả về không có nghĩa renderer đã vẽ nó; bStarted chỉ là dấu mốc vòng đời do probe báo. Ngược lại, không tìm được active probe không tự chứng minh tài nguyên dùng chung đã bị giải phóng. Báo cáo ghi ActiveProbeSet, không ghi “đã giải phóng RAM”.

## 9. SubmitCommand và Quiescing

### 9.1. Guard trước side effect

SubmitCommand nhận CallerPC và Command. Kiểm theo thứ tự:

1. CallerPC==OwnerPC, PC.LabRef==self và ContextValid.
2. Stage==Ready, bHasPending=false, không có TimerHandle đang active.
3. Command được DecodeCommand xác nhận.
4. UserAcceptedCount còn dưới 20 command người dùng đã nhận; command nội bộ và request bị từ chối không tiêu quota.
5. Cấu hình chốt không bị đổi và authority còn hợp lệ.

Không đạt thì trả REJECT với reason, không tăng CommandSerial, không gọi setter và không sửa LastReport. LIMIT_REACHED cho biết cần đóng phiên rồi chạy world mới, không tự wrap serial về 0.

Khi nhận, tăng CommandSerial và UserAcceptedCount cho command người dùng; reset SampleSeq=0, Samples rỗng, bTerminalIssued=false, MatchStreak=0, SetterRows rỗng. Sao chép command và ba desired states vào PendingReport. bHasPending=true. Lưu BeforeSample riêng trước setter đầu; nếu không đọc được, Fault PRE_SAMPLE_INVALID nhưng vẫn giữ CommandSerial và một report.

### 9.2. Chuyển Gate xuống Unloaded

Set Stage=Quiescing và PhaseStartedAt=Now. Gọi đúng một lần Set Data Layer Instance Runtime State:

- Target=LayerManager.
- In Data Layer Instance=GateInstance.
- In State=Unloaded.
- In Is Recursive=false.

Giữ Recursive=false là phần quan trọng: ta hạ cổng cha mà không tự viết đè trạng thái riêng của hai con. Từ đó mới có thể thấy một child riêng Activated nhưng hiệu lực Unloaded trong report. Không dùng recursive cho tiện rồi tiếp tục giải thích rằng child state còn nguyên.

Ghi SetterRow gồm CommandSerial, Step=QUIESCE_GATE, TargetId=Gate, RequestedState=Unloaded, Recursive=false, ReturnBool và CallGameTime. Giá trị bool được giữ làm dữ kiện API, **không dùng làm tín hiệu nội dung đã sẵn sàng**. Tài liệu API không mô tả bool này thành chứng nhận streaming hoàn tất; bài cũng không diễn giải mọi false là một lỗi quyền cụ thể. Quyết định cuối đến từ readback và thời hạn.

Set LastPollAt=Now, PulseCount=0. Set Timer by Event, Time=0.1, Looping=true, event gọi PollOperation; lưu return vào TimerHandle. Nếu không tạo được timer hợp lệ, Fault TIMER_START_FAILED. Không dùng Delay rồi gọi hàm đệ quy để tạo một lịch không có handle sở hữu.

[UDataLayerManager, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/WorldPartition/DataLayer/UDataLayerManager?application_version=5.5) liệt kê các hàm set/resolve/get được dùng; phần lịch, serial và report là mã ứng dụng do bài thiết kế.

### 9.3. PollOperation trong Quiescing

Mỗi callback bắt đầu bằng guard, không giả định nó chỉ đến ở Stage mong muốn. Nếu Stage không phải Quiescing hoặc Applying, clear đúng TimerHandle và return; không tạo report mới từ callback lạc.

Đặt Now=GetGameTimeInSeconds, Gap=Now-LastPollAt rồi LastPollAt=Now. Gap phải hữu hạn, >0 và <=0.5. Chọn max gap để tránh coi hai snapshot quá xa là chuỗi ổn định. Không nói 0.5 giây là ngưỡng kỹ thuật của Chaos hay World Partition; đây là hợp đồng quan sát của Lab.

Tăng PulseCount. Nếu >240 hoặc Samples đã đủ 240 trước append, Fault SAMPLE_CAPACITY. Nếu ContextValid thất bại, Fault CONTEXT_LOST. Nếu cấu hình đổi, Fault CONFIG_CHANGED. Không append các giá trị giả bằng zero.

ReadSample; giữ sample ngay cả khi state chưa đạt. Với Quiescing, điều kiện khớp là:

```text
GateLocal == Unloaded
GateEffective == Unloaded
SpringEffective == Unloaded
WinterEffective == Unloaded
ActiveIds.Count == 0
InvalidProbeCount == 0
không duplicate ID và context hợp lệ
```

SpringLocal và WinterLocal không bắt buộc Unloaded ở bước này; lưu chúng để thấy trạng thái riêng có thể còn Activated. Chỉ kiểm đúng các trường cần cho cổng, không đổi oracle giữa chừng theo thứ đang nhìn thấy.

Nếu khớp, MatchStreak++; không khớp thì MatchStreak=0. Khi MatchStreak>=2, gọi ApplyTarget trong cùng flow và return khỏi poll, không tiếp tục so deadline của phase cũ. Nếu chưa đủ và Now-PhaseStartedAt>10, Fault QUIESCE_TIMEOUT. Thời hạn là giới hạn Lab ngừng chờ, không phải cam kết mọi máy phải nạp trong 10 giây.

Một InvalidProbeCount>0 hoặc duplicate ID là lỗi cấu hình rõ, nên Fault PROBE_CONTRACT_INVALID ngay thay vì chờ đến timeout. Trường hợp bộ active còn là bộ cũ hợp lệ thì tiếp tục chờ tới giới hạn, vì hệ streaming có thể chưa hoàn tất yêu cầu.

## 10. Áp đích, đọc lại và commit

### 10.1. ApplyTarget chỉ phát ba lệnh có thứ tự

Hàm chỉ được gọi từ cổng Quiescing đạt; kiểm Stage/bHasPending/serial trước thao tác. Đặt Stage=Applying, PhaseStartedAt=Now, MatchStreak=0. Không reset Samples hay serial khi đổi phase.

Thứ tự phát: nối execution Spring→Winter→Gate, không latent. Kiểm context trước từng setter, chỉ ghi các lời gọi thực; không gọi setter lặp trong poll.

```text
Set SpringInstance -> PendingDesiredSpring, Recursive=false
Ghi SetterRow APPLY_SPRING với return bool thực
Set WinterInstance -> PendingDesiredWinter, Recursive=false
Ghi SetterRow APPLY_WINTER với return bool thực
Set GateInstance -> PendingDesiredGate, Recursive=false
Ghi SetterRow APPLY_GATE với return bool thực
```

Vì Gate đang Unloaded, thay hai child local trước không có chủ đích mở hai biến thể cùng lúc. Gate là lệnh cuối cho phép mục tiêu hiệu lực xuất hiện. Đây vẫn không phải transaction nguyên tử; yếu tố bên ngoài có thể phá giả định, nên readback không được bỏ.

### 10.2. Điều kiện Applying đạt

PollOperation lấy sample như trước. So tất cả local với ba desired states, tất cả effective với bảng oracle, ActiveIds với ExpectedActiveIds. Ngoài ra phải không có invalid/duplicate probe và SourceRevision/config còn giữ.

Với Spring/Winter, yêu cầu đúng hai active IDs; không nhận count>=2. Một bản sao SPR_FORM không được che bởi việc vẫn có hai loại Part. Với PreloadWinter/ParentLoaded/ParentUnloaded/Clear, yêu cầu active set rỗng; StartedFalseCount có thể khác nhau theo thời điểm tạo đối tượng nên chỉ là chẩn đoán, không làm oracle tài nguyên.

Hai sample liên tiếp đạt thì FinishSuccess. Nếu state chưa đạt tới Now-PhaseStartedAt>10 thì Fault APPLY_TIMEOUT. Nếu sample gap/buffer/context sai thì Fault reason cụ thể, không đổi thành APPLY_TIMEOUT để mọi lỗi trông giống nhau.

“Success” ở đây được ghi là **StateAndProbeContractMatched**, không ghi “cảnh render hoàn hảo” hoặc “đã tiết kiệm bộ nhớ”. HUD hiển thị hai dòng riêng: hợp đồng trạng thái đã khớp, quan sát hình ảnh chưa được ứng dụng tự xác nhận.

### 10.3. FinishSuccess và report duy nhất

FinishSuccess kiểm !bTerminalIssued && bHasPending. Đặt bTerminalIssued=true trước callback UI để ngăn việc UI gọi ngược tạo hai report. Clear and Invalidate Timer by Handle. LastCommittedCommand=PendingCommand, bHasCommitted=true; sao chép PendingReport với Outcome=StateAndProbeContractMatched, LastSample thực, RuntimeEvidence theo hồ sơ thực hiện.

Ghi SUMMARY một lần bằng Print String có Print to Log. bHasPending=false. Nếu bCloseAfterClear=false, Stage=Ready. Nếu true và PendingCommand==Clear, Stage=Closed, Reason=CLOSED_AFTER_CLEAR và OwnerPC nhận snapshot cuối; không phục hồi biến thể trước Close.

Thứ tự này quan trọng: chỉ công bố command cuối sau readback. Trong Quiescing, người dùng có thể tạm thấy sảnh trống; HUD phải ghi “đang chuyển” chứ không hiển thị mùa mới như đã hoàn tất. Giữ LastCommitted ở vùng lịch sử nhưng không dùng nó làm nhãn của nội dung đang được chứng nhận.

Mẫu report để người dựng điền, không phải log đã chạy:

```text
SessionLabel=MSL-R01
CommandSerial=<mã thực>; Command=<lệnh>
Before=<sample nguồn có mã>
SetterRows=<các lời gọi thực theo thứ tự>
LastSample=<Local Gate/Spring/Winter; Effective Gate/Spring/Winter>
ActiveIds=<ID thực từ probe>; MatchStreak=<giá trị thực>
Outcome=<StateAndProbeContractMatched|Fault>
Reason=<reason thực>
VisualObservation=NOT OBSERVED nếu chưa quan sát
MemoryEvidence=NOT MEASURED
RuntimeEvidence=NOT RUN trong hồ sơ chưa thực hiện
```

## 11. Fault, Close và vòng đời

### 11.1. Fault không nói trạng thái đầu đã được khôi phục

FaultOnce nhận Reason, kiểm bTerminalIssued trước. Đặt hàng rào terminal trước mọi công việc khác, Stage=Fault, clear TimerHandle, lưu LastSample mới nhất đã đọc và danh sách setter đã phát. LastCommitted không được đổi thành PendingCommand.

Nếu LayerManager và GateInstance còn hợp lệ, đúng authority và cùng world, phát một yêu cầu cleanup Gate→Unloaded, Recursive=false. Ghi riêng CLEANUP_REQUEST với bool và thời điểm. Không poll ngầm sau Fault, không gọi nó là CleanupConfirmed. Khi không còn context, ghi CleanupNotSubmitted.

Fault không hứa rằng UI sẽ biến mất khỏi renderer ngay hay tất cả nội dung đã gỡ. Nó khóa lệnh, thông báo trạng thái chưa xác nhận và giữ bằng chứng. Người dựng sửa nguồn rồi dùng world mới cho ca tiếp; không tiếp tục spam command trên cấu hình lỗi.

### 11.2. BeginClose từ Ready hoặc Fault

Từ Ready, BeginClose nhận đúng OwnerPC, đặt bCloseAfterClear=true rồi mở command nội bộ Clear qua cùng pipeline. Close không bỏ qua readback. Trong Quiescing/Applying, BeginClose trả REJECT BUSY; PC có thể hiển thị “chờ lệnh hiện tại kết thúc”. Không xếp một hàng đợi Close bí mật hoặc giữ nhiều command.

Từ Fault, BeginClose không thể cam kết cleanup hoàn tất bằng một pipeline đã hỏng. Nó clear timer nếu còn, gửi cleanup GateUnloaded khi còn context, chuyển Closed với CleanupRequestedOnly và giữ report Fault. PC khóa phím. Người dựng phải dừng world và kiểm/sửa nguồn; không gọi đây là phục hồi thành công.

Command limit 20 áp cho command người dùng. BOOT_CLEAR và CLOSE_CLEAR được đánh Kind=Internal trong report, có serial tăng như mọi operation nhưng không tiêu quota người dùng. Dùng biến UserAcceptedCount riêng; tránh nhầm tổng serial với giới hạn input. Khi quota đủ, chỉ Close được nhận, không tự chuyển world hay reset số đếm.

### 11.3. EndPlay

EndPlay là hàng rào mạnh cho ứng dụng: đặt Stage=Closed, bTerminalIssued=true, bHasPending=false, clear đúng timer, bỏ OwnerPC/LayerManager/instance refs. Không phát yêu cầu đổi Data Layer khi world đang bị dỡ; việc chạm manager lúc đó không đem lại một ca cleanup có thể xác nhận.

Nếu operation chưa có terminal, lưu hoặc log một hàng ABANDONED_ENDPLAY với sample cuối đã có, không gọi StateAndProbeContractMatched. Không cố giữ object sống để chờ thêm sample.

PC EndPlay khóa input route, Remove From Parent đúng HUDRef của nó, xóa LabRef. Không Unbind All Events trên đối tượng dùng chung; fixture không tạo binding manager global, nên không cần xóa listener của hệ khác.

### 11.4. RenderSnapshot của HUD

HUD có các TextBlock: Session, Stage, Request, Committed, Pending, LocalStates, EffectiveStates, ActiveIds, LastOutcome, EvidenceLimit. RenderSnapshot cập nhật mọi trường từ struct mới, kể cả placeholder khi không có report. Không để một TextBlock của command trước tồn tại cạnh trạng thái mới.

UI không giữ reference Actor trang trí, không tự Get All Actors để “sửa” số đếm và không gọi SetVisibility trên chúng. Nếu muốn ảnh động chuyển UI, đó là presentation độc lập; nó không được đánh dấu command thành công trước Lab.

## 12. Nghiệm thu: cấu hình, trạng thái và quan sát là ba cổng

Trình tự dựng là asset/world → BP_SeasonDecoration → Lab → PC/Pawn/HUD → GameMode Override. Compile từng Blueprint, xử lý lỗi node/pin trước Play. Kiểm inventory ở Editor trước, sau đó mới chạy BOOT_CLEAR và các lệnh. Không sửa membership giữa một operation rồi xem đó là ca nền.

Mỗi ca độc lập dùng world mới, trừ hàng có chuỗi rõ. Phục hồi mọi nguồn bị cố ý làm sai trước ca kế tiếp. Tất cả hàng hiện có Observed=NOT RUN.

| Ca | Đầu vào / thao tác | Tiêu chí cần đối chiếu |
|---|---|---|
| D01 | World nền, bind một lần | BOOT_CLEAR xong mới Ready; active set rỗng |
| D02 | Ready, Spring | Đích mục 4.4 khớp, đúng hai SPR ID |
| D03 | D02 rồi Winter | Có Quiescing; cuối chỉ hai WIN ID |
| D04 | Ready, PreloadWinter | Winter local/effective Loaded, không active probe |
| D05 | Ready, ParentLoaded | Spring local Activated, effective Loaded |
| D06 | Ready, ParentUnloaded | Spring local Activated, effective Unloaded |
| D07 | Ready, Clear | Ba local/effective Unloaded, active set rỗng |
| D08 | Spring lặp sau D02 | Serial mới, không toggle sang Clear |
| D09 | Bấm Winter khi Applying | REJECT BUSY, không thêm setter/serial |
| D10 | Caller không phải OwnerPC | REJECT, không đổi world state |
| D11 | Gán SpringAsset trùng WinterAsset | Bind lỗi trước setter |
| D12 | Asset không có instance trong world | INVALID_INSTANCES, không tự tạo instance |
| D13 | Một probe sai EntryId | INVALID_PROBE khi probe hoạt động; không bỏ qua |
| D14 | Thêm bản sao SPR_FORM | Duplicate active ID không được commit |
| D15 | Gán Manager vào Spring sai nguồn | Audit phải chặn trước chạy; không thử trên baseline |
| D16 | Sửa asset reference của Lab sau bind | CONFIG_CHANGED, report giữ source ban đầu |
| D17 | Gap quan sát vượt 0.5 khi đang chờ | Fault gap, không gán thành công từ sample muộn |
| D18 | Close từ Ready | CLOSE_CLEAR qua readback rồi Closed |
| D19 | Close từ Fault | CleanupRequestedOnly, không giả xác nhận |
| D20 | EndPlay giữa operation | Timer/ref được dọn; không có SUMMARY thành công giả |

D15 là ca audit tĩnh: cố ý làm Manager có thể bị gỡ sẽ phá chính công cụ quan sát. Sửa lại trước runtime thay vì tự gây lỗi rồi mong công cụ đã mất còn báo hoàn chỉnh. Các ca thao tác thời gian phải được đánh chưa tái hiện nếu chưa tạo được điều kiện, không dùng dữ liệu giả gọi là engine đã chạy.

Một hồ sơ ca cần SourceRevision, EngineVersion, chế độ chạy, session/serial, input, setter rows, sample và outcome. Riêng hình ảnh ghi đúng camera, thời điểm và quan sát chữ/hình. Riêng bộ nhớ ghi công cụ, phạm vi và số đo thật; bài chưa có nên để NOT MEASURED. Không lấy state enum hoặc count Actor thay profiler.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả có thể có | Cách sửa cụ thể |
|---|---|---|
| Tắt trong Outliner mà runtime vẫn hiện | Đang đổi trạng thái Editor nên ảnh biên tập bị hiểu là kết quả của lệnh runtime | So Initial Runtime State và command trong report; giữ ảnh Editor riêng, thử D01/D07 ở world mới |
| Asset có nhưng resolve None | Chưa có instance ở world hiện tại nên request không có đích dù Content Browser có tên đúng | Tạo/gán instance trong đúng world, save rồi bind lại; giữ INVALID_INSTANCES thay tự tạo khi chạy |
| Spring riêng Activated mà không active | Cha hoặc điều kiện nạp khác đang giới hạn, nên kết luận “node hỏng” từ một trường là quá sớm | Đọc local/effective của cả cây, audit Is Spatially Loaded và nguồn; đối chiếu D05/D06 |
| Xuân và Đông cùng xuất hiện | Membership sai hoặc writer khác làm bộ biến thể chồng nhau, không còn cùng fixture | Kiểm inventory từng Actor và setter log; bỏ graph toggle ngoài Lab, phục hồi nguồn rồi chạy lại D03 |
| Sàn biến mất khi đổi mùa | Thành phần thường trực nằm trong layer biến thể khiến người dùng mất đường đi hoặc công cụ quan sát | Sửa inventory, đưa sàn/đèn/controller ra ngoài bộ ba; audit D15 trước runtime |
| Bấm một lần nhiều serial | Input route trùng hoặc Hold biến một ý định thành nhiều operation, làm report khó ghép | Chỉ Pressed ở PC, kiểm một Lab/BUSY guard và log ACCEPT/REJECT; thử click trong Applying |
| HUD báo mùa mới quá sớm | Return bool hoặc Pending bị dùng làm Committed, công bố kết quả chưa được đọc lại | Commit sau hai sample khớp; RenderSnapshot cập nhật đủ field và giữ nhãn đang chuyển riêng |
| Loaded bị gọi là render lỗi | Đang chuẩn bị nội dung nhưng mong thấy hình, khiến người dựng sửa material cho một oracle sai | Đối chiếu command/enum và kỳ vọng D04/D05 trước; không dùng shader hoặc SetVisibility để vượt cổng |
| Unloaded bị báo đã giải phóng RAM | Enum và active count bị đánh đồng với tài nguyên dùng chung nên kết luận tiết kiệm thiếu phép đo | Giữ NOT MEASURED; lập phép đo riêng có công cụ, phạm vi, điều kiện và revision trước khi nêu số byte |
| Sau reload vẫn dùng Actor cũ | Lưu reference trang trí qua unload/reload làm identity không còn đại diện đối tượng đang quan sát | Chỉ giữ ID/giá trị trong report, truy vấn hữu hạn mỗi sample; kiểm hiệu lực trước ReadProbe |
| Lệnh không hội tụ nhưng UI đứng mãi | Thiếu deadline hoặc handle không thuộc owner khiến operation không có kết quả cuối | Rà gap/capacity/timeout và Clear đúng handle; Fault giữ sample cuối thay retry hoặc gửi setter vô hạn |
| Setter bị gọi từ client tùy tiện | Chủ thể thực thi không hợp Load Filter nên request có thể không hiệu lực, dễ bị nhầm là tải chậm | Trở về Standalone/authority và filter mặc định của fixture; network cần thiết kế riêng, không xóa guard để che lỗi |

## 14. Bài thực hành

Viết lời giải trước khi mở đáp án. Năm bài độc lập đi từ đọc hierarchy tới xử lý biên rồi quyết định bàn giao; không cộng dồn biến thể. Bài 1 nộp bảng local/effective và giới hạn, bài 2–3 nộp quyết định kèm dữ liệu phải giữ, bài 4 nộp inventory cùng ca kiểm, bài 5 nộp bảng kết luận–bằng chứng–việc còn thiếu.

1. Gate=Loaded, Spring riêng=Activated, Winter riêng=Unloaded. Nêu effective dự kiến và ba điều chưa được kết luận về hình ảnh/tài nguyên.
2. PendingCommand=Winter, Stage=Applying, CommandSerial=8. Một click Spring tới. Viết bảng serial, setter mới và LastCommitted phải xử lý ra sao.
3. Sample Applying của Spring có local/effective đúng, active IDs là SPR_BOARD, SPR_FORM, SPR_FORM. Có được commit không? Đề xuất kiểm phát hiện và nguồn cần audit.
4. Nhóm muốn giữ một đường đi thường trực nhưng gán sàn vào Spring để dễ chọn trong Editor. Lập phương án tổ chức và một ca kiểm không làm mất công cụ quan sát.
5. Handover có return bool=true, một ảnh Xuân và report thiếu effective/serial. Người dựng đề nghị ký “đã chuyển đúng và giảm bộ nhớ”. Chọn quyết định, dữ kiện phải bổ sung và giới hạn có thể bàn giao ngay.

<details>
<summary>Đáp án bài thực hành và lý do</summary>

1. Spring effective Loaded, Winter Unloaded. Chưa chứng minh renderer đã vẽ, số byte resident hay chuyển tiếp mượt. Cổng cha giới hạn child dù child riêng Activated; các kết luận khác cần bằng chứng riêng.
2. Trả REJECT BUSY, serial vẫn 8, không thêm setter, không đổi LastCommitted hay Pending Winter. Chỉ callback đang xử lý operation 8 được phép tiến hành; click không trở thành command xếp hàng.
3. Không. Count/tập đa phần tử không khớp, duplicate ID là lỗi. Kiểm bản sao Actor và EntryId/membership, không dùng AddUnique để che đầu vào trùng rồi báo thành công.
4. Sàn ở ngoài Runtime layer; có thể dùng folder hoặc Editor organization riêng không tham gia lệnh mùa. Audit membership tĩnh và chạy Clear trên nguồn đã sửa để kiểm sàn/công cụ còn đúng, không bắt đầu bằng ca làm mất chính Lab.
5. Chưa ký kết luận tổng hợp đó. Nộp ba hàng riêng: **yêu cầu đã gửi** có thể được hỗ trợ bởi bool/setter log nhưng còn thiếu context/serial; **hợp đồng state/probe đã khớp** cần report của cùng world/revision/serial, local/effective, exact active set và terminal; **đã giảm bộ nhớ** cần phép đo riêng có phạm vi và điều kiện so sánh. Một ảnh Xuân chỉ hỗ trợ quan sát hình ở mốc ảnh, chưa ghép được với operation thiếu mã. Có thể bàn giao đặc tả, ảnh chưa liên kết và danh sách thiếu, để quyết định nghiệm thu là chưa đủ bằng chứng; không sửa expected thành observed.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao cùng một Data Layer Asset không có nghĩa hai world cùng trạng thái?
2. Vì sao Recursive=false quan trọng ở bước Quiescing?
3. Hai sample liên tiếp khớp bảo vệ điều gì và không bảo đảm điều gì?
4. Vì sao Fault không tự gán LastCommittedCommand=PendingCommand?
5. Vì sao Loaded/Activated không thay được quan sát render hoặc profiling?
6. Khi chưa chạy Unreal, phần nào được bàn giao và phần nào phải giữ NOT RUN?

<details>
<summary>Tự đối chiếu có giải thích</summary>

1. Instance là ngữ cảnh của world. Asset là đầu vào dùng lại; cần resolve qua manager của world đang chạy để tránh điều khiển hoặc đọc nhầm ngữ cảnh.
2. Bài muốn giữ child local để quan sát ảnh hưởng của cha. Recursive=true viết thêm trạng thái con, làm phép so local/effective không còn chỉ thay cổng.
3. Giúp không commit từ một snapshot ứng dụng thoáng qua. Không phải snapshot nguyên tử mọi hệ, không chứng minh mọi khung hình trung gian hay nền tảng khác đều đúng.
4. Đích mới chưa qua cổng. Gán như vậy biến ý định thành kết quả; report phải giữ sự không chắc chắn và trạng thái nguồn cuối thực đọc.
5. Enum mô tả điều khiển, còn ảnh và tài nguyên phụ thuộc nhiều hệ. Probe BeginPlay cũng chỉ hỗ trợ một lớp quan sát, không phải toàn bộ renderer hay allocator.
6. Có thể giao cấu trúc asset, graph, oracle tính theo dữ kiện, nguồn tham khảo và kế hoạch. Compile, streaming, render, cleanup thực và số đo vẫn chưa được xác nhận.

</details>

## 16. Checklist nghiệm thu / rà soát

- [ ] Ba asset khác nhau, đúng Runtime và có instance trong đúng world.
- [ ] Spring/Winter là con trực tiếp của Gate, không có ancestor ngoài hợp đồng.
- [ ] Bốn Actor đúng membership và Is Spatially Loaded=false.
- [ ] Sàn/đèn/PC/Pawn/Lab không ở layer biến thể.
- [ ] Initial Runtime State tách khỏi checkbox Editor.
- [ ] Một Lab/OwnerPC, quan hệ hai chiều có trước operation đầu.
- [ ] Command đầy đủ, không toggle từ cache hay có writer ngoài.
- [ ] Gate quiesce Recursive=false, hai con rồi Gate khi applying.
- [ ] Return bool, local, effective và active ID có trường riêng.
- [ ] Exact probe count/duplicate/tuple được kiểm, không che bằng AddUnique.
- [ ] Gap/deadline/capacity và terminal một lần có đường Fault.
- [ ] Close và EndPlay dọn đúng timer/ref; request khác confirmation.
- [ ] Expected khác Observed, runtime chưa chạy giữ NOT RUN.
- [ ] Render và memory có giới hạn bằng chứng riêng.
- [ ] Từng cổng bàn giao nối SourceRevision/session/serial/sample với đúng loại bằng chứng, không ghép ảnh từ command khác.
- [ ] Hồ sơ Fault/Close ghi rõ request, trạng thái xác nhận và phần còn thiếu; không gọi CleanupRequestedOnly là đã phục hồi.

## 17. Tài liệu tham khảo

- [World Partition — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine?application_version=5.6): đối chiếu spatial loading và các lớp điều kiện ngoài Data Layer.
- [World Partition - Data Layers](https://dev.epicgames.com/documentation/unreal-engine/world-partition-data-layers-in-unreal-engine): khái niệm asset/instance, Editor/Runtime và hierarchy; trang không ghim phiên bản hiện đọc ở 5.9.
- [UDataLayerManager — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/WorldPartition/DataLayer/UDataLayerManager?application_version=5.5): tra target và các hàm resolve/set/get, tránh trộn subsystem cũ.
- [SetDataLayerInstanceRuntimeState — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/WorldPartition/DataLayer/UDataLayerManager/SetDataLayerInst-?application_version=5.5): kiểm tham số recursive và phía thực thi.
- [UWorldPartitionBlueprintLibrary — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/WorldPartition/UWorldPartitionBlueprintLibrary?application_version=5.5): tra GetDataLayerManager, WorldContextObject và target manager dùng cho recipe.
- [EDataLayerRuntimeState — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/WorldPartition/DataLayer/EDataLayerRuntimeState?application_version=5.5): enum dùng trong bảng và report.

Nếu node hoặc hành vi khác bản cài, giữ EngineVersion và lỗi cụ thể rồi đối chiếu API của bản đó. Không lấy phiên bản website làm bằng chứng project đã nâng cấp.
