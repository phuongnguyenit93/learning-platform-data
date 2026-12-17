# Thiết lập nguồn streaming và theo dõi nội dung được tải quanh người chơi

> **Trọng tâm:** Người chơi đã đứng tại một vị trí không có nghĩa mọi nội dung cần dùng ở đó đã sẵn sàng. Bài này đặt một nguồn World Partition lên Character trong công viên bảo tàng ảo, rồi theo dõi riêng yêu cầu của nguồn, thông báo vòng đời của các vật chứng và hình quan sát trong cảnh.
>
> **Nguyên tắc cốt lõi:** Nguồn phát yêu cầu; hệ streaming giải quyết yêu cầu; ứng dụng chỉ được kết luận từ loại bằng chứng mình thực sự có. Bật nguồn không đồng nghĩa tải xong, nhận BeginPlay không đồng nghĩa đo được bộ nhớ, và tắt nguồn không phải lệnh bảo đảm mọi cell lập tức biến mất.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt vị trí người chơi, vị trí nguồn, phạm vi nguồn và tập cell bị ảnh hưởng.
- Thiết lập một World Partition Streaming Source Component mà không vô tình giữ thêm nguồn mặc định của PlayerController.
- Tách trạng thái yêu cầu Loaded và Activated khỏi việc bật hoặc tắt nguồn.
- Dùng đúng hàm Is Streaming Completed của component đang khảo sát, không trộn với truy vấn của subsystem.
- Dựng vật chứng báo vòng đời mà không tạo các reference đặt sẵn nối những vùng cần streaming độc lập.
- Lưu snapshot có danh tính lượt, giới hạn chờ, dữ liệu thiếu và đường dọn dẹp rõ ràng.
- Bàn giao kết quả theo từng cổng: cấu hình, yêu cầu nguồn, hoạt động của vật chứng và quan sát hình ảnh.

**Bối cảnh và giới hạn:** Đây là một bài thuộc chương Thế giới và streaming của module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Sản phẩm chỉ là công viên bảo tàng ảo với ba cụm trưng bày. Nó không thu âm, quay hình hoặc theo dõi người thật. Toàn bộ vị trí bên dưới là dữ liệu của Actor trong trò chơi.

Nội dung là **đặc tả Editor/Blueprint để dựng lại**, không kèm project đã biên dịch hoặc bằng chứng chạy Unreal. Mọi hàng runtime bắt đầu bằng **NOT RUN**. Các con số là dữ kiện của fixture và giới hạn của công cụ học tập, không phải mặc định engine hay cam kết hiệu năng. Tài liệu tham chiếu dùng hướng dẫn UE 5.6 và các API UE 5.5; người dựng phải đối chiếu phiên bản đang cài.

## 1. Bốn câu hỏi khác nhau về một vùng nội dung

| Lớp | Câu hỏi | Bằng chứng trong bài |
|---|---|---|
| Cấu hình | Nội dung thuộc cơ chế nào? | Audit map, partition, Actor và Data Layer |
| Yêu cầu | Nguồn ở đâu, bật chưa và muốn trạng thái gì? | Component, cấu hình và debug nguồn |
| Hoàn tất | Yêu cầu hiện tại của component đã hoàn tất chưa? | Is Streaming Completed đúng target |
| Tính năng | Vật chứng hoạt động và hình ảnh dùng được chưa? | Receipt vòng đời và quan sát riêng |

Không thay bốn dòng bằng bLoaded. Report của bài không đo tổng byte RAM, chất lượng texture hay độ giật. Mesh còn hiện sau khi rời nguồn có thể liên quan nguồn khác, cấu hình hoặc biểu diễn khác; trước hết phải xác định đúng đối tượng/world, không tự gọi là lỗi unload.

## 2. Đặt nguồn và hiểu trạng thái đúng lớp

Nguồn yêu cầu một vùng, còn đơn vị xử lý là cell và nội dung liên quan. Nó không cắt từng mesh chính xác tại mép vòng tròn. Xem [World Partition, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine?application_version=5.6).

Component Source của fixture nằm trên Character, đi cùng owner; nó không phải Scene Component để đặt relative location riêng. Camera không trở thành nguồn bổ sung. Tắt Enable Streaming Source trên PC của map và kiểm lại khi chạy theo [APlayerController, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController?application_version=5.5). Dùng một local player, Play bình thường, không Eject/Simulate hoặc camera debug giữa lượt.

| Mục | Phân biệt |
|---|---|
| Enabled | Có tham gia làm nguồn hay không |
| Target Loaded | Yêu cầu chuẩn bị nội dung, không đồng nghĩa gameplay đang hoạt động |
| Target Activated | Yêu cầu nội dung hoạt động trong world |
| Completed | Kết quả hoàn tất yêu cầu tại lúc hỏi, không phải số byte hoặc ảnh đã hiện |

Không thấy BeginPlay chưa phân biệt Loaded với chưa tải. Ngược lại, một receipt không đo trạng thái mọi cell. Tên biến phải giữ các nghĩa riêng: SourceEnabled, SourceCompleted, WitnessOnline.

Shapes rỗng dùng loading range của partition. Default Visualizer Loading Range phục vụ hình gợi ý, không phải nút đổi phạm vi runtime. Có thể đối chiếu schema ở [component Python API UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/WorldPartitionStreamingSourceComponent?application_version=5.6), chỉ làm tham chiếu, không chạy Python. Bài không có oracle “vượt bán kính một cm là Actor phải biến mất”.

## 3. Luồng thực hiện và giới hạn của phép quan sát

Quy trình dùng một world mới cho mỗi ca. Người dựng chọn ca trước Play; Space chỉ chạy một lần. Manager khóa Character, đặt nó ở mốc ca đã chọn, bật nguồn nếu ca yêu cầu, đợi có giới hạn, quan sát ngắn rồi tắt nguồn và ghi đoạn sau tắt.

```mermaid
flowchart TD
    A[Audit map và phiên bản] --> B[Tạo world mới]
    B --> C[Khởi tạo schema và nhật ký]
    C --> D[Bind PC Character Component]
    D --> E{Đúng một ngữ cảnh khảo sát?}
    E -->|Không| F[SetupRejected và lý do]
    E -->|Có| G[Ready]
    G --> H[Space nhận một lượt]
    H --> I[Khóa input và đặt mốc]
    I --> J{Readback vị trí đạt?}
    J -->|Không| K[Invalid và cleanup]
    J -->|Có| L[Bật nguồn hoặc ca đối chứng tắt]
    L --> M[Lấy snapshot hữu hạn]
    M --> N{Đủ bằng chứng theo mode?}
    N -->|Chưa và còn hạn| M
    N -->|Hết hạn| O[Timeout có dữ kiện]
    N -->|Đủ| P[Quan sát ổn định]
    P --> Q[Tắt nguồn và đọc lại]
    O --> Q
    Q --> R[Đoạn sau tắt không suy unload]
    R --> S[Một báo cáo cuối]
    S --> T[Đóng và dọn owner]
```

Mỗi sample dùng một Now lấy ở đầu callback timer. Các getter được lưu vào biến local trước khi tạo row. Nếu getter trả sai ngữ cảnh hoặc dữ liệu không hữu hạn, không chèn một row toàn số 0 rồi coi nó là phép đo bình thường.

## 4. Sản phẩm mẫu: Museum Source Observatory

### 4.1. Đầu vào, đầu ra và danh mục asset

Sản phẩm bàn giao là map riêng L_SourceObservatory, ba vật chứng, hai class Character có cấu hình nguồn khác nhau, một PC, một Manager, một HUD và hồ sơ từng ca. Không cần tải asset ngoài hay xây cảnh nghệ thuật hoàn chỉnh.

| Asset | Vai trò |
|---|---|
| L_SourceObservatory | Map World Partition độc lập |
| GM_SourceObservatory | Chọn PC và class Pawn cho phiên ca |
| PC_SourceObservatory | Nhận Space, X, Escape; không cung cấp nguồn WP mặc định |
| BP_SourceWalkerActive | Character có component Source, Target State=Activated |
| BP_SourceWalkerLoaded | Bản con cùng Character, chỉ đổi Target State=Loaded |
| BP_StreamWitness | Actor spatial nhỏ gửi thông báo vòng đời |
| BP_SourceLab | Manager không spatial, giữ dữ liệu thuần và timer |
| WBP_SourceHUD | Hiển thị snapshot, không truy vấn World Partition |

Hai Pawn class có cùng capsule, vị trí camera và component. BP_SourceWalkerLoaded kế thừa BP_SourceWalkerActive, chỉ override cấu hình Target State ở Source; không viết BeginPlay riêng. Trước mỗi ca, GameMode được cấu hình dùng đúng Default Pawn Class. Không thử thay class Pawn giữa lượt.

Tên Source ở đây là tên component do người dựng đặt. Các hàm như InitializeCore, ReceiveOnline, RunPulse hoặc FinishObservation là hàm do bài định nghĩa. Chúng không phải node engine có sẵn.

### 4.2. Không gian có thể dựng lại

Đơn vị cm, mặt sàn ở Z=0. Ba mốc đặt Character cách nhau 200 m:

| Trạm | Tâm đặt capsule | Vị trí Actor vật chứng | ID |
|---|---|---|---|
| A | (0,0,90) | (1200,1000,0) | ExhibitA |
| B | (20000,0,90) | (21200,1000,0) | ExhibitB |
| C | (40000,0,90) | (41200,1000,0) | ExhibitC |

Dựng một dải sàn luôn có mặt từ X=-4000 tới 46000, Y=-4000 tới 4000, dày 40, mặt trên Z=0. Có thể dùng một cube tâm (21000,0,-20), kích thước đầy đủ (50000,8000,40); asset cube cơ sở 100 cm được scale theo kích thước đó. Sàn có collision chặn Pawn, không simulate physics và Is Spatially Loaded tắt.

Ba vòng đánh dấu mốc, ánh sáng và bảng chữ “Anchor A/B/C” cũng không spatial, không có code streaming. Chúng giúp kiểm vị trí, không phải vật chứng. Ghi rõ trên bảng Anchor rằng nó thuộc nền luôn hiện để không chụp nhầm làm bằng chứng streaming thành công.

PlayerStart tại (0,0,90), yaw=0. Character capsule radius=34, half height=88; camera cao 160 cm so mặt sàn, FOV=90. Tắt jump, crouch, sprint và movement input trong phiên khảo sát; bài chuyển giữa trạm bằng một thao tác placement có đọc lại, không đo việc đi bộ.

Vật chứng dùng SceneRoot tại tọa độ trong bảng. Cube trang trí ở relative (0,0,150), kích thước (200,200,300), không collision, không physics. TextRender ở relative (0,-115,230), nội dung Stream ExhibitA/B/C. Không thêm đèn, vòng ảnh hưởng lớn, Actor con hoặc mesh trải dài làm tăng bounds ngoài dự định.

### 4.3. Cấu hình World Partition và nội dung

Tạo map mới theo workflow World Partition của phiên bản đang dùng; không chuyển đổi map dự án đang có chỉ để làm bài. Nếu xuất phát từ Open World template, loại nội dung mẫu khỏi map thí nghiệm theo chủ ý rồi lưu riêng. Không để landscape, PC hoặc một source mẫu vô danh làm đầu vào ngầm.

Bảng audit của fixture:

| Mục | Giá trị học tập được chọn |
|---|---|
| Enable Streaming | Bật |
| Runtime Hash | Runtime Hash Set, một main partition |
| Tên main partition | MuseumMain |
| Cell Size nhỏ nhất | 3200 cm |
| Loading Range | 6000 cm |
| Is 2D | Bật |
| Origin | (0,0,0) |
| Bounds Method | Use Cell Bounds trong fixture này |
| Runtime Data Layers của vật chứng | Không gán |
| HLOD cho vật chứng | Không tạo/không dùng trong bản nền |
| Runtime grid/partition của vật chứng | MuseumMain, kiểm tên thật trong Editor |
| Is Spatially Loaded của vật chứng | Bật |
| Is Spatially Loaded của Manager/nền | Tắt |

Ghi lại các tên trường thực của bản engine. Nếu bản đó dùng Runtime Spatial Hash thay vì Runtime Hash Set, dừng coi nó là cùng fixture: tạo revision khác và đối chiếu giao diện/debug phù hợp. Không nhập thông số vào một class hash khác rồi giữ nhãn R01.

Đây là cấu hình thử nghiệm, không phải khuyến nghị dùng cell 32 m cho game thực. Giữ một partition để dễ kiểm đầu vào. Khi đổi cell size hoặc cách tính bounds, phải tạo lại hồ sơ vì tập cell có thể thay dù vị trí Actor không đổi.

Không đặt reference từ Level Blueprint tới ba vật chứng. Manager cũng không có ba biến Actor được kéo từ Outliner. Mảng registry của Manager chỉ chứa ID và tọa độ, tránh biến một công cụ quan sát thành phụ thuộc đặt sẵn giữa các vùng.

### 4.4. Cấu hình nguồn trên Character

Trong BP_SourceWalkerActive, thêm đúng một World Partition Streaming Source Component tên Source:

| Thuộc tính | Giá trị |
|---|---|
| Streaming Source Enabled lúc dựng | Tắt |
| Target State | Activated |
| Shapes | Mảng rỗng |
| Target Grids | Mảng rỗng, vì fixture có một partition |
| Priority | Normal |
| Debug Color | Một màu riêng dễ nhận |
| Default Visualizer Loading Range | 6000, chỉ phục vụ hình gợi ý |

Không dùng Activate/Deactivate tổng quát của Actor Component thay tên node streaming. Đường thao tác của bài gọi **Enable Streaming Source**, **Disable Streaming Source**, **Is Streaming Source Enabled** và **Is Streaming Completed** trên Source. API component liệt kê các hàm tương ứng ở [UWorldPartitionStreamingSourceComponent, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UWorldPartitionStreamingSourceCo-?application_version=5.5).

PC_SourceObservatory có Enable Streaming Source=false ở Class Defaults. Manager đọc Is Streaming Source Enabled trên PC trong preflight; node cùng tên nhưng target khác component. Đặt comment PC_DEFAULT_SOURCE và WALKER_COMPONENT_SOURCE ngay cạnh hai đường dây để không nối nhầm.

BP_SourceWalkerLoaded chỉ đổi Target State sang Loaded. Cấu hình target state được audit ở Editor và ghi ConfigEvidenceId; biến DeclaredMode trong báo cáo là nhãn ca, không giả làm getter trạng thái thật của engine. Không có bước tự suy rằng class có tên Loaded thì mọi cell chắc chắn đang Loaded.

### 4.5. Vì sao chọn thiết kế này?

| Quyết định | Lý do và đánh đổi |
|---|---|
| Nguồn trên Character, PC mặc định tắt | Địa chỉ setter/getter rõ; cần audit thêm nguồn phụ |
| Nền luôn có mặt | Placement không phụ thuộc sàn vừa được streaming; không đo khả năng tải collision của sàn |
| Vật chứng nhỏ, không reference đặt sẵn | Dễ tách tín hiệu; không đại diện cảnh có nhiều phụ thuộc |
| Manager chỉ giữ giá trị | Không giữ cặp Actor spatial trong mảng dài hạn; phải có token để ghép thông báo |
| Một ca trong một world mới | Tránh cache và trạng thái lượt cũ trộn nhau; tốn công khởi động phiên |
| Kết quả nguồn và vật chứng riêng | Không làm đầy khoảng trống bằng suy đoán; người đọc phải đối chiếu hai dòng |

### 4.6. Cổng bàn giao của một lượt đầu-cuối

Các mục 5–10 triển khai cùng một Museum Source Observatory: nguồn đã audit → bind hạ tầng → nhận ca → placement có readback → bật/giữ tắt nguồn → lấy sample và receipt → release → một report cuối. Người nhận phải dựng được cả đường này, không chỉ gọi Enable Streaming Source rồi chụp mesh.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Map/hash/partition, ba ID, Target State và các nguồn phụ cùng ConfigEvidenceId | Dừng trước so kết quả; sửa nguồn rồi tạo revision/world mới, không đổi nhãn ca để hợp thức hóa cấu hình |
| Sẵn sàng | Một PC–Walker–Source đúng owner, nguồn PC tắt, schema không bị clear sau receipt sớm | Giữ SetupRejected và lý do; chưa có một lượt readiness đã được xác nhận |
| Nhận và đặt | Một RunId, baseline Online trước request, Teleport bool và hai readback vị trí hợp lệ | Giữ PLACEMENT_REJECTED hoặc PLACEMENT_NOT_CONFIRMED; không lấy RequestedOrigin thay vị trí đã đọc |
| Quan sát | Sample tăng GameNow, đúng target getter, cờ CompletionWasAsked và receipt có Id/Token | Giữ missing hoặc fault đúng tên; không dùng Completed thay WitnessOnline hay dùng OnlineIds thay cell count |
| Release | DisableReadback thực, ba giây sau tắt hợp lệ hoặc nhánh AbortNow có lý do | Chưa quan sát đủ thì giữ giới hạn; không chờ ledger rỗng hoặc ép Destroy để biến nó thành bằng chứng unload |
| Chuyển giao | Report, graph/asset, ca/revision và dữ kiện cell/hình ảnh riêng | Chưa chạy giữ NOT RUN; ảnh Editor không thay log runtime và không chứng minh bộ nhớ đã giải phóng |

Sáu lựa chọn ở mục 4.5 cần có dấu vết đối chiếu, không chỉ lời khuyên chung. Ví dụ, **PC tắt và Source đúng owner** có preflight/readback; **ledger thuần giá trị** có schema và đường receipt; **một world cho mỗi ca** có hồ sơ lượt riêng; **cổng nguồn và vật chứng tách biệt** có hai field không điền hộ nhau. Người nhận chỉ nên xác nhận phần đã có bằng chứng, đồng thời giữ Unknowns cho phần chưa thu.

**Ngoại lệ cần bàn giao rõ:** B_Loaded có completion true ở ba sample nhưng không có BeginPlay receipt. Đừng thêm một lời gọi Enable khác hoặc đổi Target State để làm vật chứng xuất hiện rồi vẫn giữ nhãn ca cũ. Giữ SOURCE_REQUEST_SETTLED_ONLY, dữ liệu ledger và ảnh cell nếu thực sự có; nếu cần kiểm gameplay ready, đó là ca Activated riêng với đầu vào đã audit. Ngược lại, receipt đã có trước request phải đi cùng baseline để FirstReadyElapsed không bị trình bày thành thời gian tải đĩa.

## 5. Schema Blueprint: dữ liệu thuần trước, reference sau

Tạo Enum E_SourceCase với A_Activated, B_Activated, C_Activated, B_Loaded và B_Disabled. Biến CaseId của Manager được chọn trước Play. Tạo E_LabStage gồm Boot, Ready, Placing, Waiting, Observing, AfterDisable, Done, Fault và Closed.

Không dùng một Enum để vừa mô tả stage của Manager vừa mô tả trạng thái cell. Hai miền đó khác nhau. Done nghĩa công cụ đã kết thúc quy trình, không nghĩa thế giới đã unload.

### 5.1. Các struct cần tạo

| Struct | Field và kiểu |
|---|---|
| F_WitnessSpec | Id:Name; ExpectedOrigin:Vector |
| F_WitnessRow | Id:Name; Token:Guid; Online:Bool; LastBegin:Float; LastEnd:Float; BeginCount:Int; EndCount:Int; LastEndReason:String |
| F_SourceSample | RunId:Int; Seq:Int; Stage:E_LabStage; GameNow:Float; Elapsed:Float; PawnLocation:Vector; SourceEnabled:Bool; CompletionWasAsked:Bool; SourceCompleted:Bool; TargetOnline:Bool; TargetToken:Guid; OnlineIds:String; LedgerFault:Bool |
| F_RunReport | CaseId; RunId; Revision; ConfigEvidenceId; RequestedOrigin; SourceModeLabel; InitialOnlineIds; TargetWasOnlineBefore; FirstReadyElapsed; WaitOutcome; ObserveOutcome; DisableReadback; FinalOnlineIds; SampleCount; FinalReason |
| F_ReceiptEvent | EventSeq:Int; GameNow:Float; Kind:String; Id:Name; Token:Guid; Reason:String |

Trong F_SourceSample, SourceCompleted chỉ có nghĩa khi CompletionWasAsked=true. Giao diện phải hiện NOT ASKED khi false, không hiện chữ false như thể đã hỏi engine và nhận câu trả lời chưa hoàn tất.

LastBegin và LastEnd chỉ được dùng cùng cờ/counter tương ứng. Field chưa quan sát là NOT OBSERVED trong report, không dùng giá trị float mặc định 0 để kể rằng một event xảy ra tại thời điểm 0.

### 5.2. Dữ liệu và reference của Manager

BP_SourceLab có các biến sau:

```text
CaseId, FixtureRevision="MSO-R01", ConfigEvidenceId
Stage=Boot, bCoreInitialized=false, bClosing=false, bUsed=false
bAcceptReceipts=true, bLedgerFault=false, LedgerFaultReason=""
Specs[3], WitnessRows[3], ReceiptEvents[], Samples[]
EventSeq=0, RunId=0, SampleSeq=0, PulseCalls=0
PCRef, WalkerRef, SourceRef, HUDRef
BootStartGame, LastPulseGame, RunStartGame, StageStartGame
RequestedOrigin, ExpectedWitnessId, ModeLabel
PlaceStableCount=0, CompletionStreak=0
EarliestCompletionGame, WaitDeadlineGame
WaitOutcome="NOT STARTED", ObserveOutcome="NOT STARTED"
bTargetWasOnlineBefore=false, bHasReadyElapsed=false
FirstReadyElapsed, bHasTerminal=false
TimerHandle, BootPulseCount=0
```

PCRef, WalkerRef, SourceRef và HUDRef chỉ trỏ tới hạ tầng của phiên không spatial. Không có biến ExhibitARef, ExhibitBRef, ExhibitCRef. WitnessRows giữ Guid và giá trị, không giữ Actor object.

Giới hạn mặc định: timer 0,1 giây game; Boot tối đa 5 giây game; placement tối đa 1 giây; chờ nguồn tối đa 12 giây; quan sát sau ready 2 giây; sau disable 3 giây. Samples tối đa 256 row, ReceiptEvents tối đa 96 event, toàn lượt không quá 25 giây game và 400 callback. Các giới hạn dùng để dừng công cụ, không phải SLA tải nội dung.

### 5.3. InitializeCore phải idempotent

Vật chứng có thể vào BeginPlay trước Event BeginPlay của Manager. Không xử lý bằng Delay một giây ở mọi Actor. Tạo hàm InitializeCore, gọi được từ BeginPlay của Manager và ngay đầu các hàm nhận receipt:

1. Nếu bCoreInitialized=true thì return, không clear gì.
2. Đặt bCoreInitialized=true ngay trước khi tạo mảng.
3. Tạo Specs đúng ba dòng từ bảng tọa độ, ID duy nhất.
4. Tạo WitnessRows ba dòng Online=false, counter=0, Token=Guid rỗng.
5. Clear Samples và ReceiptEvents một lần duy nhất; reset EventSeq.
6. Đặt Stage=Boot, bClosing=false và bAcceptReceipts=true.
7. Không bind PC, tạo HUD hoặc start timer từ hàm này.

Event BeginPlay của Manager gọi InitializeCore rồi bắt đầu phần boot riêng. Nó tuyệt đối không lại gán Online=false hoặc clear mảng đã nhận event. Đây là bất biến quan trọng: callback khởi tạo muộn không được xóa bằng chứng callback sớm.

## 6. BP_StreamWitness: báo hoạt động mà không giữ cell sống hộ công cụ

Vật chứng là một Actor tĩnh theo vị trí nhưng có graph BeginPlay/EndPlay, không Tick. Instance có Id được nhập đúng từ Specs. Không thêm reference từ instance này tới vật chứng khác hoặc kéo Manager từ Outliner vào một biến instance.

Theo [Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6), EndPlay có nhiều nguồn, bao gồm đóng phiên và streaming. Vì vậy event đó cần giữ lý do, không bị đổi tên thành UnloadedFromRAM. Bài dùng một token mới cho mỗi lần BeginPlay để không giả định object identity hoặc local state luôn bắt đầu lại như asset defaults.

### 6.1. Graph BeginPlay và đăng ký có giới hạn

Khai báo Token:Guid, bPublished:Bool, RegisterTries:Int và RetryHandle. Ở mỗi BeginPlay, gán lại Token=New Guid, bPublished=false, RegisterTries=0, clear RetryHandle cũ nếu có. Việc gán lại là chủ ý, kể cả khi engine tái sử dụng một object sau một chu kỳ streaming.

Tạo function TryPublishOnline:

```text
TryPublishOnline:
    if bPublished: return
    RegisterTries += 1
    find all BP_SourceLab in this gameplay world
    if count == 1 and manager valid:
        call manager.ReceiveOnline(self, Id, Token)
        if accepted:
            bPublished = true
            clear and invalidate RetryHandle
            return
    if RegisterTries >= 10:
        clear and invalidate RetryHandle
        Print "WITNESS_REGISTRATION_NOT_CONFIRMED", Id, Token
        return
    if RetryHandle is not active:
        Set Timer by Event -> TryPublishOnline
        rate = 0.1, looping = true
```

Nếu không tìm được Manager, vật chứng không tự spawn một Manager mới. Nó ghi RegistrationNotConfirmed và dừng retry. Việc không có receipt khi đó chưa phân biệt được “không activated” với “đăng ký lỗi”; đây là lý do phải xem log local khi audit ca âm.

Ở EndPlay, trước hết clear RetryHandle. Nếu bPublished=true, tìm lại đúng một Manager còn hợp lệ và gọi ReceiveOffline(Id, Token, EndPlayReason chuyển thành text). Không gọi lại đăng ký từ EndPlay. Sau cùng gán bPublished=false. Nếu Manager đã đóng hoặc đã EndPlay trước, không dựng lại hạ tầng để ép ghi event.

### 6.2. ReceiveOnline: kiểm payload rồi mới commit ledger

ReceiveOnline là function đồng bộ trong BP_SourceLab, trả Accepted:Bool và Reason:String. Sender là tham số Actor chỉ tồn tại trong lời gọi, không được đưa vào struct hay biến instance.

Thứ tự graph:

1. Gọi InitializeCore.
2. Nếu bClosing, bAcceptReceipts=false hoặc Stage=Closed thì trả SESSION_CLOSED.
3. Kiểm Sender Is Valid và class đúng BP_StreamWitness; không cast rồi mặc định mọi instance đều thuộc registry.
4. Tìm Id trong Specs; yêu cầu đúng một dòng.
5. Kiểm Token không rỗng; đọc Actor Location một lần, yêu cầu khoảng cách tới ExpectedOrigin không quá 1 cm.
6. Nếu row đang Online với đúng Token, trả true/DUPLICATE_SAME_TOKEN mà không tăng BeginCount.
7. Nếu row đang Online với Token khác, bật bLedgerFault với DUPLICATE_LIVE_ID, không ghi đè token cũ.
8. Nếu token mới trùng một row khác, bật TOKEN_COLLISION, không commit.
9. Kiểm ReceiptEvents chưa đạt giới hạn; nếu đầy, xử lý LEDGER_BUFFER_FULL thay vì xóa event đầu.
10. Tạo candidate row từ row hiện tại; đặt Online=true, Token mới, LastBegin=Now, BeginCount+1.
11. Ghi candidate vào đúng index, tăng EventSeq rồi append ONLINE cùng Id/Token.
12. Trả true/ACCEPTED.

Now lấy đúng một lần trong function. Không lưu Sender vào một biến tiện lợi để lần sau kiểm lại, vì mục đích là giữ ledger thuần giá trị. Lời gọi từ Actor đang hoạt động đủ cho graph kiểm instance tại thời điểm nhận; nó không phải hệ xác thực cho client mạng hoặc dữ liệu đối kháng.

### 6.3. ReceiveOffline: token cũ không được tắt thế hệ mới

Function ReceiveOffline nhận Id, Token và Reason; không yêu cầu dereference Actor đang kết thúc vòng đời. Các trường đến từ đúng graph Witness của fixture, không mở thành API công khai cho mạng.

Sau InitializeCore và cổng phiên mở, tìm row theo Id. Nếu Token khác token đang lưu, append STALE_OFFLINE trong giới hạn rồi return; không gán Online=false. Nếu row đã Offline với cùng Token thì return DUPLICATE_OFFLINE, không tăng EndCount lần nữa.

Với đúng row Online và đúng Token, tạo candidate Online=false, LastEnd=Now, EndCount+1, LastEndReason=Reason; commit rồi append OFFLINE. Không xóa BeginCount hoặc LastBegin, vì người đọc cần biết row đã từng hoạt động trước khi kết thúc.

Nếu EventSeq đạt giới hạn, đặt LedgerFault và để công cụ kết thúc có tên lỗi. Không lặng lẽ tiếp tục công bố trạng thái “chắc chắn đúng” khi đã bỏ mất các event dùng để ghép vòng đời.

## 7. PC, Character và boot của Manager

### 7.1. Character tối giản và khóa di chuyển

BP_SourceWalkerActive là Character không gắn vũ khí, không AI và không gameplay task khác. Camera gắn vào capsule ở relative Z=70, dùng góc nhìn cố định; mesh người không cần thiết. Không bind WASD, Jump hoặc look trong bản nền. Những key khảo sát đi qua PC.

Event BeginPlay của Character chỉ gọi Stop Movement Immediately rồi Disable Movement trên CharacterMovement. Component Source đã tắt từ defaults; không tự enable trong Character BeginPlay. Manager là nơi duy nhất điều phối enable/disable.

### 7.2. PC chỉ chuyển ý định

PC_SourceObservatory nhận ba phím:

- Space: RequestStart trên Manager sau khi bind.
- X: RequestCancel; không gọi Disable trực tiếp.
- Escape: RequestClose; không giữ một công cụ đang chờ vô hạn.

Phiên nền không pause, time dilation bằng 1; deadline bên dưới là game-time, không phải giờ thực.

Dùng Game Only input cho fixture bàn phím này; HUD không có nút tương tác. PC tìm Manager đúng một lần sau khi nó sẵn sàng qua boot, giữ một ref tới Manager không spatial. Nếu count khác một thì hiển thị setup error qua log và không route Space.

### 7.3. Boot không dựa vào thứ tự BeginPlay

Ở BeginPlay của Manager, sau InitializeCore, lưu BootStartGame, BootPulseCount=0. Tạo một timer lặp 0,1 giây gọi LabPulse. Chỉ có một handle và một timer cho cả boot lẫn phần chạy; không tạo timer thứ hai khi nhận Space.

Mỗi pulse ở Boot:

1. Tăng BootPulseCount.
2. Tìm local PlayerController index 0 và cast đúng PC_SourceObservatory.
3. Lấy Pawn từ PC, cast class chính xác theo ca; kiểm Pawn.Controller quay về PC.
4. Lấy component Source từ biến component của Walker; kiểm Source.GetOwner=Walker.
5. Kiểm PC Is Streaming Source Enabled=false; nếu true thì SetupRejected với PC_SOURCE_ENABLED, không tự sửa rồi báo baseline sạch.
6. Gọi Disable Streaming Source trên Source, đọc Is Streaming Source Enabled; nếu còn true thì SetupRejected/SOURCE_DISABLE_REJECTED.
7. Kiểm ba ID Specs duy nhất, tọa độ hữu hạn, FixtureRevision và ConfigEvidenceId không rỗng.
8. Nếu bLedgerFault đã bật, SetupRejected với đúng lý do ledger.
9. Tạo WBP_SourceHUD với owning PC này, set OwnerLab=self, Add to Viewport; chỉ làm một lần.
10. Lưu PCRef/WalkerRef/SourceRef, chuyển Ready, publish snapshot.

Class mong đợi: B_Loaded dùng BP_SourceWalkerLoaded; bốn ca khác dùng BP_SourceWalkerActive. Kiểm class chỉ tránh chọn nhầm template, không thay việc audit Target State bên trong component.

SetupRejected là nhánh AbortNow với WaitOutcome=SETUP_REJECTED và Stage=Fault; không tăng RunId của lượt chưa bắt đầu.

Nếu PC/Pawn chưa tồn tại thì giữ Boot và thử pulse sau, tối đa 5 giây game hoặc 60 boot pulse, điều kiện nào gặp trước. Ngược lại, sai class hoặc hai chiều possession sai là lỗi, không thử chiếm một Pawn khác.

### 7.4. DecodeCase thuần dữ liệu

```text
A_Activated:
    origin=(0,0,90); expectedId=ExhibitA; mode=Activated
B_Activated:
    origin=(20000,0,90); expectedId=ExhibitB; mode=Activated
C_Activated:
    origin=(40000,0,90); expectedId=ExhibitC; mode=Activated
B_Loaded:
    origin=(20000,0,90); expectedId=ExhibitB; mode=Loaded
B_Disabled:
    origin=(20000,0,90); expectedId=ExhibitB; mode=DisabledControl
```

## 8. RequestStart và placement: đọc lại trước khi bật nguồn

RequestStart trước hết kiểm Stage=Ready, bUsed=false, bClosing=false và không LedgerFault. Nếu không, in REJECT cùng stage; không tăng RunId, không clear report cũ, không nhận một lượt xếp hàng.

Với yêu cầu được nhận, bUsed=true trước bất kỳ thao tác có thể dẫn tới callback. Tăng RunId từ 0 lên 1, clear Samples một lần, reset SampleSeq, CompletionStreak và các kết quả của ca. Giữ ReceiptEvents khởi tạo để biết vật chứng nào đã Online trước request; không xóa lịch sử baseline cho đẹp.

Đọc Now, lưu RunStartGame và StageStartGame. DecodeCase vào RequestedOrigin/ExpectedWitnessId/ModeLabel. Chụp InitialOnlineIds và bTargetWasOnlineBefore từ ledger ngay lúc này. Nếu target đã Online, đặt LatencyInterpretation=ALREADY_ONLINE_AT_REQUEST; không về sau báo “mất 0,3 giây để tải từ đĩa”.

Gán LastPulseGame=Now và PulseCalls=0 tại request, để thời gian đọc ở Ready không trở thành sample gap. DecodeCase không nhận enum lạ: từ chối thay vì fallback A.

Kiểm health hai chiều PC–Pawn và component Owner lần nữa. Stop Movement Immediately, Disable Movement, gọi Disable Streaming Source rồi đọc false. Chỉ sau readback đó mới gọi node Teleport trên Walker tới RequestedOrigin, rotation (0,0,0). Blueprint Teleport tương ứng K2_TeleportTo trên [AActor, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5).

Lưu bool trả về nhưng không coi bool là vị trí chính xác. Đọc Actor Location, Rotation và velocity vào local. Nếu Teleport=false, đi tới BeginRelease với WaitOutcome=PLACEMENT_REJECTED. Nếu true, đặt Stage=Placing, PlaceStableCount=0 và PlacementDeadline=Now+1,0.

Ở mỗi pulse Placing:

```text
check same PC, Walker, Source owner and no LedgerFault
read location and rotation once
if distance(location, RequestedOrigin) > 5 cm:
    PlaceStableCount = 0
else if abs(pitch) <= 0.5 and abs(roll) <= 0.5:
    PlaceStableCount += 1
else:
    PlaceStableCount = 0

if deadline exceeded:
    BeginRelease("PLACEMENT_NOT_CONFIRMED")
else if PlaceStableCount >= 2 and Now > RunStartGame:
    RequestedSourceOrigin = current Actor Location
    append placement-confirmed sample
    StartSourceRequest(Now)
```

Chỉ đếm hai pulse có GameNow tăng thực, không đếm hai callback bắt kịp trong cùng một thời điểm game. Yaw không ảnh hưởng vùng cầu của bản nền, nhưng vẫn ghi để so khung nhìn. Vận tốc cần gần zero theo tiêu chí 1 cm/s; nếu còn chuyển động thì chưa tăng PlaceStableCount.

Teleport có thể điều chỉnh vị trí để tránh chồng lấn, nên dung sai 5 cm là lựa chọn của fixture. Nếu lệch hơn, không tăng dung sai ngay để ép ca đạt. Kiểm sàn, capsule và chướng ngại, ghi lỗi rồi làm ca mới. Giai đoạn này chưa có kết quả source readiness.

StartSourceRequest đặt Stage=Waiting, StageStartGame=Now, WaitDeadlineGame=Now+12, EarliestCompletionGame=Now+0,2 và CompletionStreak=0. Nếu mode khác DisabledControl, gọi Enable Streaming Source trên Source, đọc Is Streaming Source Enabled. False sau lệnh là SOURCE_ENABLE_NOT_CONFIRMED. Nếu mode DisabledControl, giữ nguồn tắt, không gọi Is Streaming Completed để tìm chứng cứ unload.

## 9. LabPulse: snapshot hữu hạn và cổng hoàn tất

Một callback LabPulse chỉ xử lý stage hiện tại một lần. Sau một chuyển stage, return, không chạy tiếp nhiều nhánh trong cùng pulse. Điều này giúp người đọc ghép sample trước và sau lệnh mà không phải đoán thứ tự.

### 9.1. Các guard dùng chung

Đầu mỗi pulse của lượt đang chạy:

1. Tăng PulseCalls; quá 400 thì AbortNow/PULSE_LIMIT.
2. Lấy Now một lần bằng Get Game Time in Seconds.
3. Nếu Now không hữu hạn hoặc nhỏ hơn LastPulseGame thì AbortNow/CLOCK_INVALID.
4. Nếu Now bằng LastPulseGame thì không append sample, không tăng các streak.
5. Nếu Now-LastPulseGame >0,5 giây trong phần ghi, AbortNow/SAMPLE_GAP; không nội suy các row bị thiếu.
6. Kiểm Now-RunStartGame không vượt 25 giây game.
7. Kiểm PCRef/WalkerRef/SourceRef hợp lệ, hai chiều possession đúng, Source owner vẫn là Walker và PC không tự bật nguồn.
8. Nếu bLedgerFault, AbortNow với đúng LedgerFaultReason.
9. Nếu Samples đã đầy, AbortNow/SAMPLE_BUFFER_FULL.
10. Cập nhật LastPulseGame sau khi đã tính gap, rồi mới xử lý stage.

### 9.2. BuildSample đọc getter đúng target

Tạo function BuildSample nhận Now và CompletionAllowed. Lưu Actor Location từ Walker, Enabled từ Source, rồi tìm row ExpectedWitnessId trong ledger. OnlineIds được ghép theo thứ tự Specs A,B,C để log không đổi thứ tự ngẫu nhiên.

```text
BuildSample:
    row.RunId = RunId
    row.Seq = SampleSeq + 1
    row.Stage = Stage
    row.GameNow = Now
    row.Elapsed = Now - RunStartGame
    row.PawnLocation = Walker.GetActorLocation
    row.SourceEnabled = Source.IsStreamingSourceEnabled
    row.CompletionWasAsked = false
    row.SourceCompleted = false

    if CompletionAllowed and row.SourceEnabled:
        row.SourceCompleted = Source.IsStreamingCompleted
        row.CompletionWasAsked = true

    row.TargetOnline = WitnessRows[targetIndex].Online
    row.TargetToken = that row's Token only when Online
    row.OnlineIds = IDs whose ledger rows are Online
    row.LedgerFault = bLedgerFault
    SampleSeq += 1
    append row
    return local row
```

Getter component [IsStreamingCompleted, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UWorldPartitionStreamingSourceCo-/IsStreamingCompl-?application_version=5.5) trả kết quả cho nguồn component đó. Đừng chọn nhầm overload Is Streaming Completed có Query State/Query Sources ở World Partition Subsystem chỉ vì tên node giống nhau.

### 9.3. Waiting cho Activated

Sau placement, kiểm vị trí hiện tại cách RequestedSourceOrigin không quá 5 cm, vận tốc không quá 1 cm/s; sai thì BeginRelease/ANCHOR_CHANGED. Kiểm này áp dụng tới hết Observing để một lệnh dịch ngoài graph không làm thay phạm vi mà report vẫn dùng mốc cũ.

Trong Waiting mode Activated:

- BuildSample với CompletionAllowed=true.
- Nếu SourceEnabled=false thì BeginRelease/SOURCE_UNEXPECTEDLY_DISABLED.
- Trước EarliestCompletionGame, giữ CompletionStreak=0.
- Sau mốc đó, SourceCompleted=true thì tăng streak; false thì reset streak=0.
- Khi streak>=3 và TargetOnline=true, lưu FirstReadyElapsed nếu chưa có, WaitOutcome=SOURCE_AND_WITNESS_READY, chuyển Observing.
- Nếu Now>WaitDeadlineGame trước khi đạt cổng, WaitOutcome=WAIT_TIMEOUT rồi BeginRelease.

Thứ tự xét deadline đứng trước công bố ready ở pulse muộn. Nếu đến 12,4 giây mới có đủ điều kiện, không lùi timestamp về 12,0 để giả đạt trong hạn. Báo Timeout với dữ liệu vừa quan sát được, để người đọc thấy nguồn đã có thể thay đổi sau hạn của công cụ.

Ba sample liên tiếp là debounce của report, không phải chứng minh engine không thể đổi trạng thái ở frame tiếp theo. FirstReadyElapsed là thời gian từ request tới **cổng của công cụ**, gồm placement và các lần lấy mẫu. Nó không được đổi tên thành DiskLoadTime hay thời gian hoàn tất chính xác tới phần nghìn giây.

### 9.4. Waiting cho Loaded và ca giữ nguồn tắt

Mode Loaded cũng hỏi Source completion khi enabled và dùng ba sample tăng thời gian. Nhưng nó không chờ BeginPlay của vật chứng: chính phép đo vòng đời đó không đủ để kiểm Loaded.

Khi streak>=3, ghi WaitOutcome=SOURCE_REQUEST_SETTLED_ONLY rồi Observing. Nếu target Online, bật TargetActivityNeedsAudit và giữ row nguyên trạng. Không tự nói source Loaded đã làm Activated; có thể cấu hình source/nguồn khác hoặc trạng thái còn giữ cần audit. Nếu target không Online, kết quả vẫn chưa tự chứng minh cell đã nằm trong RAM: cần đối chiếu trạng thái cell từ công cụ engine.

Mode DisabledControl giữ SourceEnabled=false, không hỏi completion. Sau 3 giây game kể từ StageStartGame, ghi WaitOutcome=DISABLED_INTERVAL_OBSERVED và BeginRelease. Nếu enabled bất ngờ thì dừng với CONTROL_SOURCE_ENABLED. Mục tiêu ca này là kiểm công cụ không dùng bool completion của một nguồn tắt làm chứng cứ readiness.

### 9.5. Observing và đoạn sau disable

Ở Observing, giữ nguồn bật thêm 2 giây, tiếp tục BuildSample. Với Activated, nếu nguồn không còn completed hoặc vật chứng đích không còn Online, ghi ObserveOutcome=READY_CONDITION_CHANGED và BeginRelease. Không xóa WaitOutcome đã có: cổng ready từng đạt và sau đó điều kiện đổi là hai dữ kiện cần giữ.

Với Loaded, ObserveOutcome chỉ ghi REQUEST_ONLY_OBSERVATION, cùng TargetOnline từng sample; không có cổng gameplay ready. Đủ 2 giây thì ghi OBSERVATION_WINDOW_FINISHED rồi BeginRelease.

BeginRelease tự lấy Now một lần nếu được gọi từ input; các stage time đều dùng mốc đó. Đây là function idempotent:

1. Nếu Stage đã AfterDisable hoặc đã terminal, không tạo lần release thứ hai.
2. Lưu WaitOutcome/ObserveOutcome/Reason đang có, không gán mọi thứ thành Success.
3. Nếu Source hợp lệ và vẫn thuộc Walker của lượt, gọi Disable Streaming Source.
4. Đọc lại Enabled; nếu false ghi DisableReadback=CONFIRMED_FALSE; ngược lại NOT CONFIRMED.
5. Đặt Stage=AfterDisable và StageStartGame=Now.
6. Không clear ledger, không gọi Destroy trên vật chứng, không chờ một hàm completion của nguồn đã tắt.

Trong AfterDisable, BuildSample với CompletionAllowed=false. Lưu những ID còn Online và các Offline receipt tới. Sau 3 giây, FinalizeReport. Nếu enabled lại, giữ SOURCE_REENABLED_DURING_RELEASE thay vì gán cờ false theo lần gọi trước.

Post-disable chỉ cho một cửa sổ quan sát hữu hạn. Không yêu cầu OnlineIds phải rỗng để dừng. Tắt nguồn loại một yêu cầu; nó không ra lệnh tắt mọi yêu cầu khác, cũng không định thời điểm garbage collection. FinalOnlineIds không rỗng là dữ kiện phải giải thích bằng audit, không tự là lỗi của Disable.

## 10. Đóng, lỗi và giao diện: một kết quả cuối cho một lượt

### 10.1. FinalizeReport không tự chứng nhận nội dung

FinalizeReport trước hết kiểm bHasTerminal. Nếu true thì return. Nếu false, đặt true trước khi in SUMMARY. Chốt SampleCount, số event, thời điểm cuối và những field đã thực sự có. Không biến trường thiếu thành một số 0 để CSV hoặc HUD trông đầy đủ.

Với đường bình thường, Stage=Done, bAcceptReceipts=false, clear TimerHandle. HUD giữ report cuối dưới nhãn “ảnh chụp cuối của lượt”; vật chứng còn thay đổi sau đó không được hiển thị như bảng đang theo dõi trực tiếp.

Báo cáo phân biệt:

| Field | Ví dụ nhãn hợp lệ |
|---|---|
| WaitOutcome | SOURCE_AND_WITNESS_READY, SOURCE_REQUEST_SETTLED_ONLY, WAIT_TIMEOUT |
| ObserveOutcome | OBSERVATION_WINDOW_FINISHED, READY_CONDITION_CHANGED, NOT STARTED |
| DisableReadback | CONFIRMED_FALSE, NOT CONFIRMED, SOURCE NOT AVAILABLE |
| CellStateEvidence | NOT CAPTURED hoặc mã ảnh/debug người dựng thực sự lưu |
| VisualEvidence | NOT OBSERVED hoặc ghi chú quan sát có mã |
| MemoryEvidence | NOT MEASURED trong toàn bộ artifact nền |
| RuntimeStatus | NOT RUN trước khi triển khai |

### 10.2. AbortNow và RequestCancel

AbortNow dành cho ngữ cảnh hỏng, buffer đầy, gap không hợp lệ hoặc clock lỗi. Nó đặt bClosing=true, ngừng nhận receipt, clear timer, disable Source nếu còn hợp lệ và đúng owner. Sau đó chốt đúng một SUMMARY lỗi với dữ liệu đã có; không cố chạy thêm 3 giây quan sát khi công cụ không còn đủ điều kiện thu mẫu.

RequestCancel bằng X trong lượt khỏe đi qua BeginRelease với reason CANCELLED_BY_OPERATOR rồi kết thúc có quan sát sau tắt. Trong Boot/Ready, X chỉ đóng vì chưa có một lượt để gọi Cancelled. Escape dùng RequestClose: đóng ngay, dọn handle và source, giữ report ClosedEarly nếu lượt đã bắt đầu.

Dùng bHasTerminal để tránh X và một pulse timeout cùng in hai SUMMARY. Không đặt guard chỉ ở nút UI, vì cả API lẫn timer đều có thể dẫn tới kết thúc.

Event EndPlay của Manager gọi CloseInternal không publish lên HUD đang bị hủy. Nó clear timer, đặt bAcceptReceipts=false trước khi cắt ref, disable Source đúng owner nếu có. PC và HUD cũng bỏ OwnerLab/ref theo đường riêng. Không clear timer toàn world hoặc xóa Actor của cell để làm test sạch.

### 10.3. WBP_SourceHUD chỉ nhận snapshot

Widget có các TextBlock: Header, Context, SourceState, WitnessState, Timing, Result và Limits. Nó nhận F_RunReport cùng row sample mới nhất qua function RenderSnapshot; không tự lấy World Partition Subsystem.

Hiển thị ví dụ là **khuôn dạng**, không phải log đã chạy:

```text
Case B_Activated | Run 1 | MSO-R01 | Waiting
PawnOrigin = <giá trị đọc thực>
SourceEnabled = <readback>
SourceCompleted = <true/false/NOT ASKED>
Witness B = <Online/Offline/NOT CONFIRMED>, token = <token lượt hoạt động>
ActiveWitnessIds = <ledger IDs>, NOT cell count
Elapsed = <game seconds>
Memory = NOT MEASURED | Visual = NOT OBSERVED
X: hủy có release | Escape: đóng ngay
```

## 11. Đối chiếu bằng công cụ engine

Graph nền không duyệt runtime cell. Để kết luận về cell, cần debug phù hợp phiên bản, đúng world và cùng RunId/thời điểm. Trong development, phần Debugging của tài liệu World Partition đã dẫn có các lệnh:

```text
wp.Runtime.ToggleDrawStreamingSources
wp.Runtime.ToggleDrawRuntimeHash2D
wp.Runtime.DumpStreamingSources
```

Toggle là đảo hiển thị, không gọi lặp trong timer; ghi trạng thái và tắt sau phiên. Dump dùng để audit tập nguồn, không thay vị trí Pawn. Build không có công cụ thì ghi NOT AVAILABLE. Không Override Loading Range để cứu ca rồi giữ ConfigEvidenceId cũ.

Ghép audit, sample nguồn, receipt đúng token, ảnh/debug nếu có và SUMMARY. Không chụp Anchor B luôn hiện rồi gọi là Stream ExhibitB. Không có phép đo bộ nhớ thì giữ NOT MEASURED.

Mở rộng nhiều nguồn cần revision mới, ghi rõ nguồn/target/priority; tắt một nguồn không triệt mọi yêu cầu khác. Mở rộng đi bộ liên tục cần Travel chỉ ghi dữ kiện, rồi FreezeAtStation khóa origin trước cổng Waiting. Không dùng completion ở vị trí cũ để công bố vị trí mới sẵn sàng. Bản nền kiểm ba mốc, chưa đo trải nghiệm xuyên biên khi đi bộ.


## 12. Nghiệm thu độc lập và hồ sơ bàn giao

Dựng nguồn rồi compile từng Blueprint, xử lý lỗi node/pin trước khi Play. Compile qua không tự đổi các hàng runtime thành PASS. Chạy mỗi ca ở world mới, phục hồi MSO-R01 sau ca âm; không cộng dồn một PC sai vào ca buffer đầy.

| Mã | Setup/thao tác riêng | Điều cần đối chiếu |
|---|---|---|
| S01 | A_Activated, class Active, Space một lần | Placement A; nguồn bật; cổng source và vật chứng A |
| S02 | B_Activated, class Active | Cùng quy trình tại B; không dùng receipt A thay B |
| S03 | C_Activated, class Active | Origin C trong sample và vật chứng C đúng token |
| S04 | B_Loaded, class Loaded | Completion ghi riêng; không chờ BeginPlay làm oracle Loaded |
| S05 | B_Disabled, class Active | Giữ nguồn tắt; completion NOT ASKED; hết interval hữu hạn |
| S06 | Bật nguồn PC trước Play | Preflight từ chối PC_SOURCE_ENABLED, không tự sửa |
| S07 | Sai class Pawn cho B_Loaded | Từ chối class trước request, không fallback Active |
| S08 | Space hai lần trong Waiting | Một RunId; lần sau REJECT, không reset deadline |
| S09 | Dịch Walker khỏi anchor khi Waiting | ANCHOR_CHANGED, giữ dữ liệu đã có và release |
| S10 | Source bị tắt ngoài graph khi chờ | SOURCE_UNEXPECTEDLY_DISABLED, không công bố ready |
| S11 | Sai Id của vật chứng B ở bản ca âm | Ledger báo lỗi hoặc thiếu receipt hợp lệ; không nhận nhầm |
| S12 | Target chưa báo nhưng source complete | Không đạt cổng Activated; kết thúc đúng deadline |
| S13 | Gửi Offline token cũ bằng fixture logic | Không hạ row đang Online với token mới |
| S14 | Giảm capacity sample để kiểm lỗi | SAMPLE_BUFFER_FULL; không xóa dữ liệu đầu và chạy tiếp |
| S15 | X trong Waiting/Observing | Một release, một SUMMARY, không có request mới |
| S16 | Escape hoặc đóng Play giữa lượt | Handle/source/ref được dọn theo owner, không callback công bố tiếp |

Tất cả Observed hiện là **NOT RUN**. S13 có thể kiểm bằng lời gọi dữ liệu dựng và phải ghi logic-only; không xem nó là bằng chứng thứ tự event engine. Các ca gây gap hoặc thay source bằng công cụ debug cần mô tả thao tác thực; chưa tái hiện được thì ghi chưa tái hiện, không sửa log.

Một hồ sơ ca có: EngineVersion, build/chế độ Play, map và FixtureRevision, ConfigEvidenceId, CaseId, class Pawn, runtime hash/partition, source audit, RunId, thao tác, receipt/sample, Expected, Observed, kết quả và Unknowns. Với mỗi tiêu chí dùng PASS/FAIL/INCONCLUSIVE/NOT RUN có lý do. Một tiêu chí PASS không bù tiêu chí chưa có bằng chứng.

Bàn giao graph và nguồn đúng revision, không chỉ SUMMARY. Nếu không giữ được ảnh/debug cell thì giới hạn kết luận ở source/receipt thật đã thu. Sau khi đổi phạm vi hoặc dependency nội dung, cần baseline mới thay vì so trực tiếp một elapsed cũ.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể có và hệ quả | Cách kiểm/sửa |
|---|---|---|
| Tắt component mà cảnh vẫn hiện | PC/camera/source khác còn yêu cầu; dễ kết luận sai Disable hỏng | Kiểm dump nguồn và PC readback; giữ dữ kiện sau tắt, không Destroy vật chứng |
| Đổi màu/range visualizer nhưng phạm vi không đổi | Nhầm hình gợi ý với loading range runtime, làm hồ sơ ghi phạm vi mới trong khi yêu cầu thật chưa đổi | Audit partition và Shapes, tạo revision mới nếu đổi phạm vi thật; giữ cấu hình và hình gợi ý thành hai bằng chứng |
| Manager khiến nhiều vùng cùng hoạt động | Reference đặt sẵn nối nội dung cần tách, làm thí nghiệm mất độc lập | Bỏ Actor ref trong Manager/Level Blueprint, dùng registry giá trị và audit lại |
| Loaded không có receipt nên báo fail | Dùng BeginPlay làm máy đo mọi trạng thái cell khiến ca chuẩn bị nội dung bị kết luận sai như ca kích hoạt gameplay | Đọc completion và debug cell riêng; giữ gameplay readiness chưa xác nhận, không đổi Target State chỉ để có receipt |
| Complete vừa bật đã true | Vùng đã sẵn, yêu cầu rỗng hoặc cấu hình không đúng ý định; elapsed dễ bị diễn giải quá mức | Giữ baseline, origin, config và witness; không gọi đó là cold-load time |
| OnlineIds=2 nên báo hai cell tải | Đếm Actor rồi gán thành cell/memory count làm báo cáo trả lời sai đơn vị và sai câu hỏi | Khi trình bày có thể dùng nhãn ActiveWitnessIds cho tập ID; muốn cell count phải có dữ kiện từ công cụ cell, không suy từ số row |
| BeginPlay của Manager xóa receipt sớm | Khởi tạo lặp làm mất lịch sử, tạo thứ tự giả | InitializeCore idempotent; BeginPlay không clear ledger đã tạo |
| Offline cũ làm mất trạng thái mới | Ghép chỉ theo Id, bỏ token vòng đời khiến một thông báo muộn hạ nhầm thế hệ đang hoạt động | So cả Id+Token, ghi stale riêng; không cập nhật row mới, đối chiếu chuỗi S13 trước khi kiểm engine |
| Log vẫn tăng sau Escape | Timer/input/receipt chưa bị chặn theo owner làm ảnh chụp cuối bị cập nhật như một phiên còn sống | Đóng cổng trước cleanup, clear đúng handle và thu hồi OwnerLab/input do fixture cấp; thử S16 và giữ bằng chứng cleanup riêng |
| Buffer đầy mà bảng vẫn xanh | Bỏ row cũ im lặng làm hồ sơ không đủ kiểm | Dừng có tên lỗi và giữ phần đã thu, không tự nâng capacity giữa lượt |
| Anchor đúng nhưng vật chứng không khớp | Id, origin, spatial flag, partition hoặc source có thể sai; vị trí đúng của Pawn bị dùng nhầm để xác nhận mọi đầu vào khác | Đi từ audit đến log đăng ký và reason đã từ chối; không chỉ tăng loading range để che lỗi |
| Mesh không hiện dù có receipt | Camera, visibility, material hoặc đối tượng quan sát khác; receipt bị dùng quá phạm vi | So đúng Stream Exhibit và token/revision, ghi quan sát hình riêng |

## 14. Bài thực hành

Làm từng đề từ dữ kiện riêng, không mang lỗi của bài trước sang bài sau. Nộp kết luận cùng loại bằng chứng còn thiếu trước khi mở đáp án. Thứ tự đi từ đọc field và ghép token tới kiểm nguồn chồng, diễn giải số đo rồi quyết định bàn giao; không cần chạy engine để giải phần suy luận này.

**Bài 1 — Đặt tên kết quả.** Một sample có Enabled=true, CompletionWasAsked=true, Completed=true, TargetOnline=false ở mode Activated. Viết hai câu được phép kết luận, một câu không được phép và quyết định tiếp theo trước deadline.

**Bài 2 — Ghép vòng đời.** Row ExhibitB Online/T2, BeginCount=2. Nhận Offline(B,T1), rồi nhận Online(B,T2) do retry, sau đó Offline(B,T2). Lập bảng Online, Token và counter sau mỗi bước; chỉ tăng EndCount khi đủ điều kiện.

**Bài 3 — Nguồn chồng nhau.** Sau một revision bật nguồn PC, tắt Source của Walker mà ExhibitA vẫn Online. Đề xuất thứ tự đọc ba mẩu bằng chứng trước khi nói về lỗi; giải thích vì sao không gọi Destroy để kiểm unload.

**Bài 4 — Hiểu số thời gian.** Report ghi FirstReadyElapsed=0,4 giây và TargetWasOnlineBefore=true. Một báo cáo khác ghi 2,1 giây với target chưa Online trước request, phần debug cell chưa thu. Có được kết luận máy thứ nhất tải đĩa nhanh hơn 5,25 lần không? Ghi những trường cần thêm nếu mục tiêu là so hiệu năng.

**Bài 5 — Chọn hành động bàn giao.** Ca B_Loaded có ba completion sample true, không có receipt, ảnh cell chưa chụp. Ca B_Disabled có OnlineIds rỗng suốt ba giây. Người nhận muốn ghi cả hai là “tất cả nội dung đã unload đúng”. Lập bảng kết luận thay thế, phần còn thiếu và một thay đổi tối thiểu của kế hoạch kiểm. Mỗi hàng nêu rõ: bằng chứng đã có → câu được phép viết → câu phải rút lại → dữ kiện cần thêm cho đúng câu hỏi. Không đổi Target State, xóa vật chứng hay lấy ảnh một ca khác để bù.

<details>
<summary>Đáp án và lý do cho bài thực hành</summary>

1. Được nói nguồn đang enabled và component đã báo completed tại lần đọc đó. Được nói chưa có row vật chứng đích Online trong ledger hiện tại. Chưa được nói toàn phòng đã sẵn sàng tương tác hoặc target không nằm trong RAM. Cổng Activated chưa đủ; tiếp tục chờ có giới hạn, sau hạn ghi Timeout cùng dữ kiện, không chuyển target thành true.
2. Offline T1 là stale: Online/T2 giữ nguyên, EndCount không tăng. Online T2 là retry trùng: giữ BeginCount=2. Offline T2 đúng token mới hạ Online=false và tăng EndCount một lần. Bảng cần ghi EndCount nền là E rồi kết thúc E+1, không tự bịa E=0 nếu đề chưa cho.
3. Đọc audit revision và PC readback; đọc tập nguồn runtime/vị trí/target; đối chiếu receipt/token và đối tượng hình đang thấy. Destroy tạo một nguyên nhân kết thúc mới, phá câu hỏi nguồn còn được cell yêu cầu hay không. Nó không chứng minh tác dụng của disable hoặc thời điểm giải phóng bộ nhớ.
4. Không. 5,25 chỉ là 2,1/0,4, không phải tỉ lệ tốc độ đĩa. Hai cổng ứng dụng khác baseline, còn bao gồm placement/lấy mẫu. Cần cùng build, thiết bị, cache policy, nội dung, điều kiện nguồn, revision và công cụ profiling phù hợp; giữ warm/cold tách biệt và lặp có kiểm soát. Chưa có phép đo đó thì không công bố xếp hạng.
5. Loaded: ghi nguồn báo hoàn tất yêu cầu, gameplay receipt chưa có, trạng thái cell chưa được xác nhận độc lập. Disabled: ghi nguồn được giữ tắt và không có vật chứng Online theo công cụ trong interval, không nói mọi package đã rời RAM. Cả hai phải rút câu “tất cả nội dung đã unload đúng” vì không có bằng chứng cùng phạm vi với chữ “tất cả” hay phép đo bộ nhớ. Bổ sung quan sát runtime cell đúng world cho câu hỏi cell; nếu hỏi bộ nhớ, lập phép đo riêng. Kế hoạch tối thiểu phải nêu rõ world/ca/revision và thời điểm dữ kiện bổ sung, không dùng ảnh cuối thay toàn interval. Không đổi tên các field hiện có để lấp phần thiếu.

</details>

## 15. Câu hỏi tự kiểm tra

1. Tại sao tắt Enable Streaming Source của PC khi đã thêm Source trên Character?
2. Default Visualizer Loading Range khác Loading Range của partition ở điểm nào?
3. Vì sao Manager giữ Guid/ID thay vì ba ref Actor vật chứng đặt sẵn?
4. Vì sao CompletionWasAsked phải tồn tại ngoài bool SourceCompleted?
5. Offline sau khi kết thúc Play có chứng minh cell vừa unload do rời nguồn không?
6. Khi chưa chạy Unreal, những phần nào được bàn giao và những field nào phải giữ chưa xác nhận?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Để cô lập nguồn đang khảo sát; nếu giữ PC, hai yêu cầu có thể chồng nhau. Thêm component không tự vô hiệu hóa PC.
2. Một bên giúp hình dung trong Editor/debug, một bên thuộc cấu hình xử lý runtime của partition; không dùng hình vẽ thay audit. Đổi bán kính hiển thị mà không đổi đầu vào runtime không tạo một thí nghiệm phạm vi mới, dù ảnh minh họa đã khác.
3. Để công cụ không tạo dependency đặt sẵn giữa các vùng và để ghép vòng đời bằng giá trị. Điều đó vẫn cần audit nội dung, không tự chứng minh mọi phụ thuộc đã biến mất.
4. False có thể là chưa hỏi, hoặc đã hỏi và engine trả chưa hoàn tất. Trộn hai nghĩa làm ca disabled trông như một phép đo thất bại.
5. Không. EndPlay có nhiều lý do, còn giải phóng bộ nhớ là câu hỏi khác; phải giữ Reason và bối cảnh. Khi cả Play kết thúc, chính vòng đời world đã đổi, nên không quy event ấy riêng cho việc rời một nguồn trong một world còn hoạt động.
6. Có thể bàn giao đặc tả, graph dự kiến, oracle dữ liệu và kế hoạch kiểm. Build/runtime/ảnh cell/quan sát hình và bộ nhớ chưa thực hiện phải giữ NOT RUN, NOT CAPTURED, NOT OBSERVED hoặc NOT MEASURED tương ứng.

</details>

## 16. Checklist nghiệm thu / rà soát

- [ ] Đúng map và runtime hash/partition đã ghi revision.
- [ ] PC mặc định không cung cấp nguồn, component có owner đúng.
- [ ] Shapes/Target State/Enabled được audit riêng, không suy từ màu.
- [ ] Vật chứng không có reference đặt sẵn xuyên vùng.
- [ ] InitializeCore không xóa receipt đã nhận.
- [ ] Online/Offline ghép đúng ID và token, retry idempotent.
- [ ] Placement có readback trước khi bật nguồn.
- [ ] Getter completion lấy từ đúng component và có cờ đã hỏi.
- [ ] Loaded, Activated và ca tắt có kết quả khác nhãn.
- [ ] Gap, deadline, buffer và cleanup đều có đường lỗi hữu hạn.
- [ ] Một lượt chỉ tạo một SUMMARY, đóng cổng trước dọn owner.
- [ ] Không gọi witness count là cell count hoặc số byte.
- [ ] Runtime chưa chạy giữ NOT RUN, không dùng log mẫu làm Observed.
- [ ] Phần hình ảnh, cell state và bộ nhớ còn thiếu được ghi rõ.
- [ ] Sáu cổng bàn giao nối được cấu hình, request, receipt/sample và report cùng ca/revision.
- [ ] Ca Loaded/Disabled không bị đổi tên thành kiểm unload; baseline Online trước request được giữ khi diễn giải elapsed.

## 17. Tài liệu tham khảo

- [World Partition — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine?application_version=5.6): nguồn, runtime partition, nội dung spatial và công cụ debug.
- [Streaming Source Component — UE 5.5 API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UWorldPartitionStreamingSourceCo-?application_version=5.5): target của các node bật/tắt và đọc hoàn tất.
- [Source component schema — UE 5.6 Python API](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/WorldPartitionStreamingSourceComponent?application_version=5.6): đối chiếu thuộc tính, không phải yêu cầu dùng Python.
- [APlayerController — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController?application_version=5.5): nguồn mặc định của PC.
- [Actor Lifecycle — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): BeginPlay, EndPlay và giới hạn suy diễn về vòng đời.
- [Gameplay Timers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6): handle, lịch lặp và dọn timer.
