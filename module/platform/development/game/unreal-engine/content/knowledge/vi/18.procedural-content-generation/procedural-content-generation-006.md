# Đo chi phí tạo cảnh và so sánh sinh trong Editor với sinh lúc chạy cho cùng khu vườn

> **Trọng tâm:** Một khu vườn hiện ra nhanh trong Editor chưa chứng minh nó rẻ khi người chơi đi tới; một lệnh Generate trả về nhanh cũng chưa chứng minh công việc đã xong. Bài này dựng cùng một khu vườn trang trí bằng PCG, đo riêng thời gian chờ hoàn tất, kiểm đầu ra và đọc chi phí trên timeline thay vì gộp mọi thứ thành “mất bao nhiêu mili giây”.
>
> **Nguyên tắc cốt lõi:** Chỉ so các số có cùng ý nghĩa, cùng đầu ra và điều kiện đủ rõ. Thời gian công cụ, thời gian chờ của ứng dụng, thời gian xử lý trên từng luồng và chất lượng khung hình không thay thế nhau.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Viết câu hỏi đo với điểm bắt đầu, điểm kết thúc, đơn vị và phần việc bị loại trừ.
- Dựng cùng một PCG Graph cho khu vườn trang trí trong Editor và trong một phiên game.
- Đặt đồng hồ quanh công việc bất đồng bộ mà không nhầm thời gian gọi hàm với thời gian hoàn tất.
- Kiểm tập instance đầu ra theo một khóa không phụ thuộc thứ tự component hoặc thứ tự sinh.
- Thiết kế các lượt lặp có nhãn môi trường, cache và công cụ đo; giữ cả lượt lỗi thay vì chỉ báo lượt đẹp.
- Dùng PCG Profiler và Unreal Insights để giải thích quan sát, không cộng thời lượng lồng nhau thành một tổng giả.
- Bàn giao kết luận có giới hạn: phần đã quan sát, phần chưa đo và điều kiện phải thử lại.

Bài thuộc **Sinh môi trường với PCG** trong module Unreal Engine với Blueprint và C++; sản phẩm dùng Editor, PCG Graph và đặc tả Blueprint.

**Giới hạn xác nhận:** chưa tạo project, biên dịch Blueprint, sinh cảnh, chạy game, đóng gói hay thu trace của fixture này. Mọi ô thực nghiệm bắt đầu là **NOT RUN**, số chi phí là **NOT MEASURED**. Dữ kiện hình học và ví dụ thống kê trong bài là thiết kế hoặc dữ liệu dựng để học cách tính, không phải benchmark.

## 1. Chốt câu hỏi trước khi mở công cụ

Bài chọn câu hỏi cơ sở: **với cùng graph, seed, transform và tập 80 cây hợp lệ, khoảng thực từ ngay trước Generate Local tới đầu hàm hậu sinh là bao lâu trong Editor world và trong game world?** Runtime ở đây là sinh theo yêu cầu trong game, Generation Trigger=On Demand; không phải scheduler Generate At Runtime theo khoảng cách.

Cùng graph không làm hai môi trường giống nhau. Editor có viewport, selection và transaction; game có đường tải/build khác. Kết quả mô tả hai môi trường đã khai báo, không tách “chi phí PCG thuần” bằng một phép trừ. PIE, Standalone và packaged là nhóm riêng.

| Trường | Định nghĩa | Không phải |
|---|---|---|
| SubmitCallWall | Khoảng quanh riêng Generate Local | Toàn bộ thời gian tạo vườn |
| SubmitToHookWall | Trước lời gọi tới đầu hàm hậu sinh | CPU thuần, GPU time hoặc app-ready |
| AuditWall | Kiểm kê sau hook | Một phần của SubmitToHookWall |
| GameFrameTime | Độ dài frame thực trong trace | Thời gian riêng node PCG |
| NodeTiming | Số công cụ báo với scope ghi rõ | Tổng end-to-end bằng cách cộng tùy ý |
| StableViewCost | Cửa sổ góc nhìn sau sinh/settle | Chi phí sinh hay tải đầu tiên |

Đầu ra tương đương cần nhiều hơn count: cùng mesh, mapping từng ô và local transform trong dung sai. Muốn so render còn phải kiểm material, collision, mobility, culling và ảnh. Hook graph không là hàng rào toàn GPU. Câu hỏi nên lưu sẵn nội dung hay sinh khi chơi cần thêm load, memory, frame và yêu cầu sản phẩm; median wall không đủ quyết định.

## 2. Đồng hồ, bất đồng bộ và các ranh giới

Lời gọi sinh có thể xếp việc rồi trả điều khiển về. Đặt T0 trước node và T1 ngay sau node chỉ cho SubmitCallWall. Nếu phần lớn việc chạy sau đó, số nhỏ này hoàn toàn có thể đi cùng một lượt chờ lâu.

Bài dùng **Get Accurate Real Time**, lấy Seconds và Partial Seconds trong cùng một lần gọi rồi chuyển Seconds sang Double trước khi cộng. Hàm ReadWall trả Double bằng tổng ấy. Đây là thời gian ứng dụng, không lấy Delta Seconds tích lũy, không lấy game time đã chịu time dilation.

[UGameplayStatics, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics?application_version=5.5) liệt kê Get Accurate Real Time. Trong Blueprint cần kéo một node vào ReadWall và nối cả hai output từ cùng lần thực thi đánh giá. Không gọi hai lần rồi ghép phần nguyên của lần trước với phần lẻ của lần sau.

Điều này không làm phép đo miễn nhiễm sai số. Có thời gian đi qua graph Blueprint và thời gian chờ callback được thực thi. Khoảng đo là hợp đồng của harness; không được quảng cáo là độ chính xác phần cứng hoặc là từng chu kỳ CPU của PCG.

### 2.1. Ba thời điểm cần giữ riêng

TSubmit chụp trước Generate sau khi lưu request; TReturn chụp ngay sau lời gọi; THook chụp ở lệnh đầu hàm hậu sinh trước inventory/log. Tính ms = 1000 × hiệu giây, kiểm hữu hạn/không âm; chỉ làm tròn khi hiển thị. Thiếu THook là chưa có duration hoàn tất, không bằng 0 hay deadline.

Hook có thể tới trước đường return. Nó lưu THook rồi chờ bHasReturn trước Evaluate; không ép SubmitCallWall phải nhỏ hơn SubmitToHookWall và không mở lại terminal.

### 2.2. Một hook cho một quan sát dùng một lần

Component PCG cung cấp Post Generate Function Names. Bài đặt đúng một tên OnCostGraphReady trên owner của component. Hàm nhận **duy nhất một tham số PCGDataCollection** và bật Call In Editor, theo [PostGenerateFunctionNames, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCG/UPCGComponent/PostGenerateFunctionNames?application_version=5.5).

Tham số này không phải SampleId do harness tự gắn. Không giả vờ engine trả lại serial của ứng dụng. Cách giữ danh tính trong bài là một Actor chỉ cho phép một lời gọi sinh được đo trong toàn bộ vòng đời quan sát. Callback ngoài cửa sổ bị ghi là ngoài quan sát; Actor đã dùng không được tái vũ trang bằng cách gán bUsed=false.

## 3. Luồng công việc và loại bằng chứng

```mermaid
flowchart TD
    A[Chốt câu hỏi và manifest] --> B[Audit graph mesh và môi trường]
    B --> C{Nguồn sạch và đúng revision?}
    C -->|Không| D[Từ chối trước khi đo]
    C -->|Có| E[Chụp input và mở quan sát một lần]
    E --> F[TSubmit rồi Generate Local]
    F --> G[TReturn cho riêng thời gian gọi]
    F --> H{Hook tới trong cửa sổ?}
    H -->|Không| I[Đóng quan sát thiếu kết quả]
    H -->|Có| J[THook trước audit và log]
    J --> K[Kiểm inventory vào candidate]
    K --> L{Đủ 80 ô và dữ kiện hợp lệ?}
    L -->|Không| M[Giữ thời điểm nhưng loại khỏi so chuẩn]
    L -->|Có| N[Commit snapshot theo ô]
    N --> O[Ghép cặp Editor và game cùng cấu hình]
    O --> P[Đọc trace riêng cho frame và CPU GPU]
    P --> Q[Quyết định có giới hạn và unknowns]
    I --> Q
    M --> Q
```

Sơ đồ không bắt game phải chờ vô hạn. Quan sát được đóng có tên khi hết hạn hoặc khi người dựng hủy. Đóng quan sát không phải hủy việc của PCG và không chứng minh tài nguyên sinh đã biến mất.

Cần ba gói bằng chứng: cấu hình nguồn, record do harness thực sự tạo và trace/quan sát bổ sung. Ảnh cấu hình, report và trace hỗ trợ các loại kết luận khác nhau.

## 4. Sản phẩm mẫu: Museum Garden Cost Lab

### 4.1. Artifact và phạm vi cố định

Sản phẩm gồm một khu vườn phẳng, một graph sinh 80 proxy cây, một Actor sở hữu PCG và đồng hồ, hai cách khởi động cùng hàm đo, một bộ kiểm kê theo ô và phiếu so sánh. Không có người tham gia thật, không thu tên hay video người dùng, không chỉnh hệ thống ngoài Unreal.

| Asset | Trách nhiệm |
|---|---|
| L_CostSource | Map nguồn sạch, chưa lưu kết quả PCG |
| PCG_CostGarden | Sinh điểm và instance từ dữ kiện cố định |
| SM_CostPlant | Proxy cây trang trí duy nhất |
| M_CostPlant | Vật liệu opaque màu xanh cố định |
| BP_CostBed | Owner PCG, clock, inventory và report dùng một lần |
| BP_CostPC | Nguồn input game, không tự gọi PCG ngoài Owner |
| BP_CostView | Pawn camera cố định, không mô phỏng/chạy đường đi |
| WBP_CostReadout | Hiển thị snapshot, không làm nguồn số đo |
| Phiếu MGC-R01 | Graph/mesh/map revision, settings và protocol |

Cùng L_CostSource có thể mở trong Editor hoặc chạy game. Sau một phép đo Editor, không Save Actor đã dùng hay output sinh vào nguồn sạch. Đóng map và chọn bỏ thay đổi của lượt, rồi mở lại nguồn đã audit cho lượt mới. Nếu đã lưu nhầm, phục hồi nguồn sạch có bằng chứng trước khi tiếp tục; đổi tên map không tự làm nó sạch.

Host không dùng World Partition, sublevel, Data Layers, PCG Partitioned hoặc Hierarchical Generation. Có đúng một BP_CostBed trong level. Không thêm Actor hoặc script khác tự sửa seed, Generate, Cleanup hoặc ẩn cây. Quy mô nhỏ để người học kiểm được toàn bộ tập đầu ra, không phải mô hình tải production.

### 4.2. Hình học nguồn

Đơn vị cm. BP_CostBed có Location/Rotation=(0, 0, 0), Scale=(1, 1, 1), Root Scene. Box Bounds relative=(0, 0, 100), extent=(1100, 900, 200), không collision/không hiện trong game. PCG cùng Actor dùng bounds phù hợp.

Sàn cube tâm (0, 0, -20), kích thước đầy đủ 2400×2000×40, material opaque xám. SM_CostPlant có pivot đáy Z=0, footprint 40×40, cao 160, material opaque xanh; không animation/Nanite, collision và ảnh hưởng navigation tắt. Graph lưới Z=0 không lấy mẫu sàn.

Camera ở (0, -2600, 1600), nhìn (0, 0, 100), FOV=60; dùng Find Look At Rotation lúc dựng rồi lưu rotation, không di chuyển runtime. Editor khóa góc tương ứng khi xem ảnh nhưng không suy overhead giống game. Một Directional Light, Sky Light và PostProcessVolume unbound với exposure cố định; lưu renderer/light settings trong manifest, không để Auto Exposure che sai khác.

### 4.3. Graph tối thiểu có oracle hữu hạn

Tạo PCG_CostGarden với chuỗi sau:

```text
Grid80: Create Points Grid
  -> Vary80: Transform Points
  -> SpawnPlant: Static Mesh Spawner
  -> Output
```

Đây là tên node do người dựng đặt để đối chiếu, không phải node plugin mới. Dùng đường CPU của graph trong fixture. Không thêm Debug, Print String, trace collision, spline, asset query hay random mesh selection vào baseline. Các node hiển thị debug chỉ bật ở lượt audit riêng.

**Grid80** tạo lưới phẳng local gồm 10 cột × 8 hàng, tâm ô cách nhau 200. Extents=(1000, 800, 0), Cell Size=(200, 200, 200), mode Cell Center, dùng hệ tọa độ local của Actor. Nếu phiên bản có lựa chọn cull ngoài volume, ghi và khóa nó; bounds rộng hơn miền điểm nên baseline không chủ ý cắt điểm.

Oracle tâm trước biến đổi là X=-900+200i với i=0..9; Y=-700+200j với j=0..7; Z=0. Chỉ tiếp tục khi inspect đúng Debug Object cho thấy 80 điểm và các tâm ấy. Không chỉnh ExpectedCount để hợp thức hóa mode tạo corners. Nếu UI phiên bản dùng tên khác, xác định bằng tài liệu và inspect, ghi setting thực; không đo khi chưa có cùng tập nguồn.

**Vary80** dịch local X/Y trong [-30, 30], Z=0; yaw trong [-180, 180], pitch/roll=0; uniform scale trong [0.8, 1.2]. Chọn seed node cố định, component seed=15701. Không thay seed giữa Editor và game. Ghi rõ các cờ absolute/relative trong bản hiện tại, bảo đảm kết quả ở miền nguồn được mô tả; nếu graph cũ có option recompute seed thì ghi và giữ nguyên.

**SpawnPlant** chỉ có một mesh SM_CostPlant, trọng số 1, material M_CostPlant. Chọn loại component instancing nhất quán và audit output thật. Không mặc định số component phải bằng 1; hợp đồng của bộ kiểm kê là tổng instance và đúng mesh, không phải thứ tự component. Không dùng Actor Spawner cho baseline.

Node reference của Epic mô tả vai trò các node PCG và việc graph có thể dùng ở Editor/game; bài thêm lưới, seed và oracle riêng cho thí nghiệm này. Tham khảo [PCG Node Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine?application_version=5.6). Tất cả con số cấu hình ở trên là dữ kiện fixture, không phải giá trị tối ưu do Epic bảo đảm.

### 4.4. Thiết lập PCG Component

Trên BP_CostBed: Graph là PCG_CostGarden; seed=15701; Generation Trigger=On Demand; Is Partitioned=false; Is Editor Only=false; không tạo trên thả Actor nếu có tùy chọn Generate On Drop; không có Runtime Generation Source và không có graph chạy tự động theo khoảng cách.

Post Generate Function Names chứa đúng một phần tử OnCostGraphReady. Không vừa dùng hook này vừa bind event Generated rồi tính hai kết quả. Construction Script không Generate, Cleanup hay reset dữ liệu quan sát. BeginPlay của BP_CostBed chỉ chuẩn bị adapter runtime, không tự sinh.

Đọc lại Editing Mode và cách lưu generated resources trên bản engine đang dùng. Baseline là map sạch không có output đã lưu. Dù mode có thể giữ generated resources khi Save, protocol không được Save kết quả của lượt vào nguồn. Khi mở game mà đã có 80 instance trước request, preflight phải từ chối, không báo thời gian sinh bằng 0.

Dùng [GenerateLocal, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCG/UPCGComponent/GenerateLocal/1?application_version=5.5), bForce=true trong cả hai môi trường. Hàm được khai báo BlueprintCallable và là lời gọi local có thể trì hoãn. Bài không dùng đường network multicast, không đo máy khách hay server.

### 4.5. Manifest để phép so không trôi mục tiêu

Ghi engine/plugin/build, Editor/PIE/Standalone/packaged, map/graph/mesh/material revision; seed/options/transform/bounds/trigger/partition; renderer/RHI/resolution/scalability/VSync/frame cap/camera/lighting; CPU/GPU/RAM/power mode; trace và cửa sổ công cụ; thứ tự/cache label; OutputContractId/ClockContractId/deadline/watchdog.

Cache label như FirstObservedInProcess hay ProcessWarmWorldFresh là mô tả vận hành, không bảo đảm OS/disk/driver cache lạnh. Không xóa cache hệ thống để làm bài; chưa biết ghi Unknown. Metadata không cần serial thiết bị hoặc danh tính người dùng.

### 4.6. Vì sao chọn những ranh giới này?

| Lựa chọn | Lý do | Đánh đổi phải ghi |
|---|---|---|
| 80 điểm có ô nguồn | Kiểm toàn tập, ghép đầu ra không phụ thuộc thứ tự | Không đại diện khu vườn lớn |
| Một mesh opaque | Giảm thay đổi do lựa chọn asset | Không kết luận về hệ nhiều loài |
| Không partition/scheduler | Tách phép so Editor–game cơ sở | Chưa đo streaming theo không gian |
| Một Actor/một request | Tránh callback cũ bị nhận là lượt mới | Mỗi lượt cần nguồn/world sạch |
| Hook trước inventory | Không tính vòng kiểm kê vào thời gian chờ graph | Vẫn gồm overhead tới hook |
| Output audit rồi mới đủ điều kiện so | Cảnh ít cây không được thắng | Số đo nhanh có thể bị loại có lý do |
| Trace riêng theo mục đích | Giữ câu hỏi frame/CPU/GPU rõ | Cần kiểm ảnh hưởng instrumentation |

### 4.7. Cổng bàn giao của sản phẩm đầu-cuối

Các mục 5–10 triển khai cùng một Museum Garden Cost Lab: nguồn sạch → nhận một request → chụp submit/return/hook → kiểm đủ tập → đóng report → ghép nhóm → diễn giải. Đầu vào bàn giao là MGC-R01, nguồn 80 ô và manifest hai môi trường; đầu ra là graph/Blueprint, các report có cờ thời gian, canonical rows và phiếu quyết định. Người nhận phải lần được một SampleId qua toàn bộ đường, không chỉ xem một con số trên HUD.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Graph/mesh/map revision, seed/options và inventory rỗng cùng manifest | Sửa nguồn trước world mới; không đổi nhãn để nhận output đã có thành sinh nhanh |
| Nhận ý định | Đúng adapter/owner, một ACCEPT và bUsed trước send | Giữ REJECT riêng; nó không có duration sinh hoặc SampleId mới do engine cấp |
| Đồng hồ | TSubmit/TReturn/THook và bHas* thuộc cùng quan sát, hook trong cửa sổ | Giữ Invalid hoặc thiếu mốc có tên; không điền deadline hay lúc poll vào THook |
| Đầu ra | Inventory đúng owner, 80 CellId duy nhất, mesh/transform và source không drift | Giữ raw timing nhưng loại khỏi nhóm chuẩn; không bỏ row lỗi để làm cảnh tương đương |
| Phép so | Cặp E/R cùng contract và nhãn build/cache/instrumentation, mọi attempt còn thấy | Tách nhóm hoặc hoãn kết luận; không gộp trace-on với baseline để đủ năm số |
| Đóng và chuyển giao | Một terminal, input/binding đúng owner được dọn, trace và Unknowns có phạm vi | Chưa chạy giữ NOT RUN; chưa đo giữ NOT MEASURED, không suy engine job đã hủy |

Bảy lựa chọn ở mục 4.6 có dấu vết riêng: lưới qua coverage; một mesh qua inventory; không partition qua settings; một request qua A03/A04; hook trước audit qua clocks; output gate qua A14/A15; instrumentation qua manifest. Chúng là quyết định của fixture, không phải công thức làm mọi dự án nhanh hơn.

**Ngoại lệ cần bàn giao rõ:** một attempt có THook trong hạn và count=80 nhưng ô 17 trùng, ô 63 thiếu. Giữ hai mốc cùng raw wall và lý do output-invalid; không đưa wall ấy vào median chuẩn. Người nhận cần raw transforms và mapping để phân biệt lỗi sinh với lỗi inspector, chưa được gọi nó là bằng chứng runtime tối ưu hơn.

Đầu ra bàn giao là graph, Blueprint, manifest, report từng lượt, canonical output và quyết định. Một video cây mọc lên chỉ là minh họa. Ngoại lệ cũng là sản phẩm: thiếu hook, sai nguồn, count mismatch hay timeout phải có tên và dữ liệu, không tự sửa cho trông như một sample chuẩn.

## 5. Schema Blueprint và hợp đồng sở hữu

### 5.1. Trạng thái và dữ liệu chỉ giá trị

Tạo E_CostStage: Fresh, Armed, Waiting, Auditing, Complete, Invalid, Closed. Fresh chưa có request; Armed đã qua nguồn; Waiting đã gửi; Auditing đã có THook; Complete chỉ có khi audit đạt. Invalid và Closed đều không cho gửi lại trên cùng Actor.

Tạo E_CostEnvironment: EditorWorld, GameWorld. Trên instance khai báo ExpectedEnvironment; StartSample nhận ObservedAdapter từ nút Editor hoặc caller runtime. Giá trị này giúp phát hiện đi nhầm đường, không tự chứng minh engine build. Phiếu môi trường là bằng chứng riêng phải kiểm.

ST_CostClock có bHasSubmit, bHasReturn, bHasHook, TSubmit, TReturn, THook và các trường hiển thị có cờ hợp lệ. Không dùng -1 như một thời gian hợp lệ. ST_CostInstance giữ CellId, MeshId, LocalLocation, LocalRotation và LocalScale. Không lưu UObject của từng cây vào report.

ST_CostReport giữ SampleId, manifest thuần giá trị, Stage, Outcome, Reason, Clock, CandidateCount, ValidCellCount, AuditDuration, OutputRows, CleanupObservation và Unknowns. Fields timing chưa có được biểu đạt bằng cờ; Widget hiện NOT MEASURED thay 0. OutputRows chỉ commit khi đủ 80 dòng đạt.

Trên BP_CostBed có PCGRef trỏ đúng component của self; bUsed=false; bActive=false; bTerminalWritten=false; Stage=Fresh; bSourceAudited=false; bEditorManualWatchdogAcknowledged=false; PollCount=0; TickCount=0; DeadlineSeconds=10.0; MaxRuntimeTicks=10000; MaxInventoryComponents=8; MaxInventoryInstances=128. Giới hạn là chính sách bảo vệ công cụ học tập, không phải giới hạn engine.

Có một Dispatcher OnSnapshotChanged chỉ để runtime Widget lấy bản sao. Editor đọc Report qua Details hoặc hàm PrintReport sau khi đo, không in log trong khoảng chờ. Không để Widget nắm PCGRef hoặc tự sửa Stage.

### 5.2. Các hàm phải dựng

| Hàm | Tác dụng và giới hạn |
|---|---|
| ReadWall | Một lần đọc clock, trả Double giây |
| ValidateSource | Guard cấu hình, nguồn sạch, cùng revision |
| ReadInventory | Thu candidate hữu hạn, không sửa PCG/cảnh |
| StartSample | Mở duy nhất một request, chụp TSubmit và gửi |
| OnCostGraphReady | Hook đúng chữ ký, chụp THook trước mọi việc khác |
| EvaluateCompletion | Kiểm cửa sổ, source drift và inventory |
| CheckDeadline | Watchdog không gửi thêm lệnh PCG |
| AbortObservation | Đóng quan sát, không tuyên bố engine đã hủy |
| PublishTerminal | Đóng đúng một outcome và tạo snapshot |
| PrintReport | In report đã có, không bịa mốc thời gian mới |
| CloseObservation | Thu hồi input/callback ứng dụng, giữ hồ sơ |

Các hàm không có Delay/Timeline bên trong transaction. ReadInventory chạy vòng hữu hạn đồng bộ sau THook. Không xếp mỗi instance sang một frame vì như vậy source có thể đổi giữa các phần mà report vẫn trông như snapshot.

### 5.3. Quyền của hai adapter

StartEditorSample, CheckEditorDeadline, AbortEditorObservation là ba hàm không input bật Call In Editor, route tới hàm chung; Start kiểm ExpectedEnvironment=EditorWorld. Editor không giả Event Tick/timer game sẽ chạy: phải xác nhận manual watchdog trước Start.

Runtime BP_CostPC route G tới StartGameSample của đúng Bed; guard caller=OwnerPC, hai chiều PC–Pawn, ExpectedEnvironment=GameWorld, một Bed/View. X Abort, C Close; không gán input lên cây. GameMode tạo BP_CostPC/BP_CostView camera cố định; PC tạo đúng một WBP_CostReadout, gán OwnerPC/Bed, bind OnSnapshotChanged để nhận bản sao. Widget lỗi thì từ chối trước đo. Close/EndPlay unbind đúng delegate, xóa Widget do PC sở hữu, không dọn tài nguyên của Actor khác.

## 6. Dựng StartSample và hook mà không bỏ sót nhánh

### 6.1. ValidateSource trước khi mở clock

ValidateSource trả bValid/Reason, không tự sửa Actor hoặc component. Kiểm theo thứ tự để lý do đầu tiên có ích:

1. Stage là Fresh hoặc Armed, bUsed=false, bActive=false và chưa có terminal của lượt.
2. PCGRef valid, Get Owner đúng self, đúng graph/seed/transform/partition và đúng fixture đã audit.
3. Chỉ một Bed thuộc fixture; không có tác nhân khác gửi Generate/Cleanup. Nếu đang có generation chưa kết thúc hoặc không xác nhận được trạng thái sạch, từ chối SOURCE_NOT_QUIESCENT.
4. Source baseline không có instance; ReadInventory kiểu preflight cho Count=0 và không có component lạ chứa output. Audit trước ấy không nằm trong khoảng đo.
5. SampleId không rỗng, manifest đủ field và ClockContractId đúng. Nhãn cache không tự nâng từ Unknown thành Warm.
6. Đường adapter đúng môi trường kỳ vọng; runtime ownership đúng; Editor đã xác nhận manual watchdog.
7. Không đang compile shader hoặc chỉnh graph theo quy trình đã chốt; nếu chưa kiểm được thì trường ấy Unknown và không đủ điều kiện nhóm chuẩn.

Đọc được generation-in-progress trong phiên bản là một bằng chứng giúp guard, nhưng không dùng riêng một bool làm toàn bộ audit. [PCGComponent schema, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGComponent?application_version=5.5) mô tả các cờ và cấu hình liên quan; bài tra schema để hiểu dữ kiện, không yêu cầu chạy Python. Node/getter nào không được expose cho Blueprint ở bản hiện tại phải được kiểm qua công cụ/Details và ghi nguồn audit, không tự bịa node.

### 6.2. StartSample: dữ kiện trước, clock sau

Accepted là harness nhận ý định, không phải bool hoàn tất từ Generate Local. Block dưới là đặc tả Blueprint.

Nếu ValidateSource thất bại, trả Accepted=false/Reason và giữ Stage Fresh hoặc Armed; không tăng SampleId, không đặt bUsed và không xóa report cũ của Actor khác. Nút gọi có thể hiện REJECT riêng. Actor mới được phép sửa nguồn trước khi nhận request đầu tiên, nhưng sau ACCEPT không sửa.

Nếu hợp lệ, chụp SourceSnapshot gồm transform self/Bounds, graph reference identity, seed, manifest revision và cấu hình kiểm được. Lập Report mới với sample metadata, output rỗng và mọi cờ clock false. bUsed=true được đặt **trước** lời gọi sinh. Stage=Waiting, bActive=true, bTerminalWritten=false, HookCount=0, PollCount=0, TickCount=0; bEvaluating=false.

Trong cùng luồng không có latent:

```text
StartSample accepted:
  copy source snapshot and manifest into Report
  bUsed = true
  bActive = true
  Stage = Waiting
  TSubmit = ReadWall()
  bHasSubmit = true
  PCGRef.GenerateLocal(force = true)
  TReturn = ReadWall()
  bHasReturn = true
  validate TReturn >= TSubmit and both finite
  if active and hook already stored:
      EvaluateCompletion()
  else if active:
      remain Waiting
  return Accepted = true
```

Nếu clock sai sau return, gọi PublishTerminal Invalid/CLOCK_INVALID. Nếu hook đã tới nhưng source audit sau đó fail, giữ clock raw với label OutputInvalid; không nói chính PCG đã thất bại khi dữ liệu chỉ cho thấy đầu ra không hợp đồng.

Bật Tick runtime chỉ khi request được nhận. Đường Editor không bật một timer giả. Không Print String, cập nhật HUD hoặc chạy inventory giữa TSubmit và Generate. Một string log dài ngay trước TSubmit vẫn có thể tạo ảnh hưởng nền, nên mọi metadata log của lượt được xuất sau khi có terminal.

### 6.3. OnCostGraphReady: bảo vệ callback đồng bộ và muộn

Tạo Function OnCostGraphReady với duy nhất input Data kiểu PCGDataCollection, không output; bật Call In Editor. Gán tên chính xác vào PCG Component. Lệnh đầu hàm gọi ReadWall và lưu vào biến local HookObservedNow trước bất kỳ việc khác.

Sau đó kiểm bActive=true, Stage=Waiting, bHasSubmit=true, bUsed=true, HookCount=0 và source owner còn đúng. Nếu sai, chỉ tăng DiagnosticOutsideHookCount có giới hạn hoặc ghi diagnostics sau đo; không sửa Report đã đóng, không đưa Actor về Fresh. Không đếm callback muộn như một request mới.

Nếu đúng, HookCount=1; THook=HookObservedNow; bHasHook=true. Nếu thời điểm không hữu hạn, nhỏ hơn TSubmit hoặc lớn hơn TSubmit+DeadlineSeconds, đóng Invalid với reason tương ứng. Có timestamp tới muộn không biến lượt timeout thành một lượt hợp lệ.

Nếu bHasReturn=false, lưu hook và return, không audit ngay. Khi StartSample chạy tiếp qua TReturn, nó gọi EvaluateCompletion. Nếu bHasReturn=true thì OnCostGraphReady gọi EvaluateCompletion. Nhờ vậy có đúng một đường đánh giá bất kể hook tới trước hay sau đường return.

Không gọi Generate từ hook. Không đọc Data rồi sửa graph. Tham số giữ đúng chữ ký engine, còn hợp đồng đầu ra trong bài được kiểm qua instance thật. Nếu người dựng chọn thêm kiểm Data, nó phải là biến thể instrumented khác, không âm thầm thêm vào baseline.

### 6.4. EvaluateCompletion: clock hợp lệ chưa đủ

Guard bActive, bHasSubmit/Return/Hook, HookCount=1, bEvaluating=false và chưa có terminal. Đặt bEvaluating=true; Stage=Auditing. Kiểm source snapshot hiện tại còn khớp. Kiểm lại seed, transform và metadata mà harness có thể đọc; kết hợp audit source revision. Nếu graph bị sửa ở Editor giữa lượt, reject sample và ghi SOURCE_DRIFT, không sửa nhãn revision sau đo.

Tính SubmitCallWall và SubmitToHookWall từ timestamps. Dù callback tới trước TReturn, SubmitCallWall có thể lớn hơn SubmitToHookWall; đó không tự là clock lỗi. Trường này phản ánh hook đã được thực thi trong đường gọi. Không ép chúng bằng nhau hoặc lấy max để “sửa” số.

Chụp TAudit0=ReadWall, chạy ReadInventory, chụp TAudit1. AuditWall chỉ hợp lệ khi hai mốc hợp lệ. Candidate lưu riêng, không gán OutputRows một phần. Kiểm count, mapping, transform và flags đầu ra. Nếu fail, PublishTerminal Invalid với Reason cụ thể; Clock vẫn giữ đúng raw data đã có.

Nếu candidate đạt, gán OutputRows=CandidateRows đã sort CellId, OutputContractPassed=true, Stage=Complete và PublishTerminal Complete/OUTPUT_ACCEPTED. Đây là **harness outcome**, chưa phải “runtime rẻ”, “render đạt” hay “cảnh đã đẹp”.

### 6.5. Watchdog khác nhau nhưng không đổi metric

Runtime Event Tick chỉ khi bActive: tăng TickCount, đọc Now một lần, gọi CheckDeadline. Vượt 10000 ticks thì Invalid/WATCHDOG_CAPACITY; Now-TSubmit>10 mà chưa hook thì Invalid/HOOK_NOT_OBSERVED_IN_WINDOW. Pause/treo có thể ngừng Tick; callback về sau vẫn kiểm deadline theo clock thực. Đây không là hard real-time.

Editor CheckEditorDeadline gọi hàm chung bằng tay, tối đa 32 polls: trước hạn Waiting, sau hạn Invalid. Người vận hành phải Check khi quá cửa sổ hoặc Abort; không callback/không thao tác thì hồ sơ chưa đóng, không eligible. Không dùng lúc bấm Check làm THook; ghi WatchdogMode riêng. Câu hỏi phục hồi UI tự động cần nghiên cứu adapter khác.

Abort đóng CancelledByObserver, bActive=false trước publish, không gọi CancelGeneration hay Cleanup và không hứa task engine đã dừng. Callback sau chỉ diagnostics; không rearm cùng Actor. Chờ/kiểm công việc bằng công cụ PCG trước khi đóng world.

### 6.6. PublishTerminal và CloseObservation

PublishTerminal guard bTerminalWritten=false. Đặt bActive=false, tắt Tick runtime, bTerminalWritten=true và lưu Stage/Outcome/Reason. Chỉ một snapshot terminal, có cờ timing đầy đủ. Không tính report print vào khoảng SubmitToHookWall.

CloseObservation được phép từ Fresh, Waiting hoặc terminal. Nếu đang Waiting, tạo terminal ClosedBeforeHook với timestamp quan sát dừng riêng, không tạo THook. Nếu đã terminal, không ghi terminal thứ hai. Thu hồi nguồn input PC giữ, xóa Widget do PC tạo và bỏ dispatcher binding do chính nó đăng ký. Editor dùng Close để chốt việc đọc hồ sơ; không xóa dữ liệu đã đo.

Event EndPlay gọi nhánh đóng không phụ thuộc PC còn valid. Không gọi Generate/Cleanup trong EndPlay để cố làm report xanh. Khi một world đóng, việc hủy tài nguyên của engine là vòng đời riêng; report chỉ nói observer đã ngừng chấp nhận dữ kiện. Không có số memory ở đây.

## 7. ReadInventory: chứng minh cùng vườn trước khi so thời gian

### 7.1. Phạm vi và giới hạn kiểm kê

Output ngoài Bed là source không đúng baseline; phải sửa owner rule có revision, không tự quét rộng hơn.

Chỉ lấy các component InstancedStaticMeshComponent thuộc chính BP_CostBed. HISM cũng là lớp dẫn xuất, nên nếu component class được chọn là HISM thì lấy qua cùng kiểu cơ sở. Không quét toàn world để đếm nhầm cây trang trí tay, không lấy Static Mesh Actor bên ngoài bù ô thiếu.

Get Components By Class trả tối đa 8 component theo giới hạn fixture. Với từng component, kiểm valid, GetOwner==self, mesh đúng SM_CostPlant, material/collision/mobility theo phiếu. Nếu có component không đúng mesh mà count>0, fail FOREIGN_OUTPUT. Component không có instance được kiểm riêng, không tự suy nó là dấu vết lỗi hoặc bỏ khỏi thông tin kiểm kê.

Tổng count phải <=128 trước khi đọc transform; count chuẩn=80. Vòng đọc dùng Get Instance Transform với World Space=true, kiểm bool thành công từng row. Chuyển bằng inverse Actor transform chụp trong SourceSnapshot. Tránh dùng relative của component như thể đã là local của Bed.

### 7.2. Mapping về ô nguồn

Vì lưới đều và jitter nhỏ hơn nửa ô, mỗi point phải thuộc đúng một tâm nguồn. Từ LocalX/LocalY:

```text
i = Round((LocalX + 900) / 200)
j = Round((LocalY + 700) / 200)
require 0 <= i <= 9 and 0 <= j <= 7
CenterX = -900 + 200*i
CenterY = -700 + 200*j
require abs(LocalX-CenterX) <= 30 + PositionTolerance
require abs(LocalY-CenterY) <= 30 + PositionTolerance
CellId = 10*j + i
```

PositionTolerance=0.01 cm trong fixture; đó là dung sai kiểm thuật toán dữ liệu này, không cam kết engine mọi nền tảng. Không dùng tolerance để nhận sai mode grid. Z phải gần 0 trong cùng tolerance; pitch/roll gần 0 theo AngleTolerance=0.01 độ; yaw trong miền đã chốt sau normalize; ba scale bằng nhau theo ScaleTolerance=0.0001 và trong [0.8, 1.2] cộng tolerance.

SeenCells bắt đầu rỗng, CountMap không dựa vào thứ tự input. CellId đã có thì fail DUPLICATE_CELL; không ghi đè row cũ rồi vẫn báo 80. Cuối vòng, SeenCells phải có đúng mọi số 0..79 và tổng count=80. Giữ lỗi đọc transform riêng với lỗi thiếu ô.

Bán kính footprint tối đa theo hình vuông mesh và scale là sqrt(20²+20²)×1.2, khoảng 33.95 cm. Khoảng cách giữa hai tâm kề theo một trục ít nhất 200-60=140 cm; hai footprint không chạm nhau theo cận ấy. Đây là chứng minh số học của thiết kế, không phải ảnh thực hay kiểm collision.

### 7.3. So canonical giữa Editor và game

Sort row theo CellId, giữ MeshId/local transform. Chỉ ghép hai lượt manifest đúng cùng cấu hình/seed và OutputContractPassed. Mỗi ô kiểm mesh, vị trí, rotation chuẩn hóa và scale theo tolerance. Count 80 mà seed khác vẫn không EquivalentOutput; giữ số ô khác và row ví dụ.

Bảng 80 row là nguồn chính; checksum nếu thêm phải công bố thứ tự/quantization, không thay so tolerance hay xác nhận render. Report chỉ dữ liệu giá trị, không gọi Actor của world cũ khi so.

### 7.4. Observer cost và cửa sổ frame

Inventory sau THook không nằm trong SubmitToHookWall nhưng vẫn tốn CPU ở frame kế bên. Phân tích sinh thì khoanh TSubmit..THook và biên audit; phân tích app-ready thì tính audit nếu app cần nó. Lượt tắt inventory là biến thể instrumentation, không tự có bằng chứng output tương đương.

## 8. Protocol Editor và game: cùng nguồn, khác môi trường

### 8.1. Kiểm chức năng trước batch

Bật PCG, dựng/compile đủ asset và xử lý lỗi trước đo. Một lượt Functional riêng mỗi môi trường kiểm source empty, một Generate, hook, 80 ô và Close; không trộn nó vào batch. Giả lập hook/clock chỉ kiểm nhánh Blueprint, không chứng minh engine callback đúng thứ tự. Source sạch phải được lưu trước sinh.

Chờ compile/shader theo công cụ và ghi quan sát. Không suy “cache lạnh” từ việc vừa mở project hoặc “asset hoàn toàn sẵn” từ một biểu tượng đã tắt.

### 8.2. Lượt E trong Editor world

Mở L_CostSource sạch, không PIE/SIE, không generation đang chạy, output count 0. Gán SampleId/manifest/ExpectedEnvironment=EditorWorld, xác nhận manual watchdog. Bấm StartEditorSample một lần, không sửa graph/transform/chọn debug khi Waiting.

Sau terminal mới PrintReport/lưu canonical. Nếu quá cửa sổ chưa kết thúc, dùng CheckEditorDeadline; Abort chỉ đóng observer. Chờ/kiểm công việc PCG còn lại bằng công cụ trước khi đóng map. Không Reset bUsed; bỏ thay đổi của lượt và mở lại nguồn sạch cho lượt mới. Nếu lưu nhầm output, phục hồi/audit, giữ sự cố trong nhật ký.

### 8.3. Lượt R trong game world

Cùng source revision, chỉ adapter/runtime setup khác. Nguồn không có output đã lưu và không giữ thay đổi PIE vào map. Setup đúng một PC–View–Bed–HUD trước G một lần; không route cùng ý định từ cả Widget và phím. X Abort, C Close. World mới cho sample mới.

PIE trước để kiểm chức năng; packaged Development chỉ được ghi khi thực sự build/cook và kiểm trong executable ấy. Không đổi nhãn cửa sổ PIE thành Packaged. Camera, resolution và cờ công cụ được ghi đúng thực tế; E và R là biến môi trường, không giả vờ không có overhead khác.

### 8.4. Lặp hữu hạn và giữ mọi attempt

Protocol cơ sở: sau lượt Functional, tối đa 5 sample chuẩn mỗi môi trường. Xen thứ tự E01/R01, R02/E02, E03/R03, R04/E04, E05/R05; world/nguồn sạch và cùng nhóm cache vận hành. Không chạy thêm tới khi median đẹp. FirstObserved giữ riêng khỏi ProcessWarmWorldFresh; thêm batch phải ghi lý do trước.

Mỗi Start có hàng Accepted/Rejected, Outcome, hook/output flags, nhóm đủ điều kiện và reason. Request bị từ chối không có generation duration. Timeout là attempt thiếu kết quả chứ không biến mất khỏi mẫu số. Báo cả số attempts và số eligible, không chỉ năm lượt đẹp.

## 9. Dùng profiler để giải thích, không đổi câu hỏi

### 9.1. PCG Profiler và scope graph

Chọn đúng graph/Debug Object, mở Profiling tab theo phiên bản thực. Ghi tên cột, đơn vị và số thực thi; chưa hiểu scope thì UNKNOWN_SCOPE. Không chép số Editor sang game. Không cộng các node chồng nhau/lồng nhau để ra end-to-end. Lượt bật profiler mang nhãn instrumentation riêng, không trộn median baseline im lặng.

### 9.2. Timing Insights và frame

Dùng trace phục vụ CPU/frame/task, GPU nếu cần; xác nhận track thật trong lượt Functional trước. Không bật mọi kênh hoặc yêu cầu quyền cao chỉ để làm bài. [Timing Insights của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/timing-insights-in-unreal-engine) mô tả timeline frame/luồng/timer; trang không ghim hiện đọc ở 5.9 nên kiểm khả năng trên bản cài.

Định vị request bằng mốc thật đã xác minh. Không trừ timestamp ứng dụng với clock GPU hay timeline khác gốc. Nếu thêm marker/log hỗ trợ phiên bản, kiểm nó xuất hiện trong trace và dùng cùng biến thể TraceAnnotated ở E/R; không bịa tên event hoặc kênh PCG. Không gộp với baseline không marker.

Đọc frame giao khoảng sinh, game thread spike, worker song song và công việc render/load sau hook. Một event dài trên worker không chứng minh game thread bị khóa cùng thời gian. Ví dụ suy luận: 8 ms ở worker A chồng 6 ms ở B trong cửa sổ 10 ms; tổng 14 ms không phải người chơi chờ 14 ms. Parent 10 ms gồm child 4 ms thì cộng 14 ms còn đếm lặp.

### 9.3. Chi phí sau sinh và điều chưa đo

Đặt settle 3 s rồi cửa sổ góc nhìn 10 s là protocol minh họa, không bảo đảm asset/shader đã yên trên máy thật; trace phải kiểm. Giữ camera/renderer/material/culling/instrumentation cùng điều kiện, không debug points ở một bản. Editor selection/viewport khác game nên không gọi phép so ấy là render thuần.

Muốn so render, tạo nghiên cứu cùng loại game build với output lưu sẵn và output sinh xong cùng canonical. Muốn app-ready, định nghĩa mốc readiness riêng và tính cả audit nếu ứng dụng thật cần nó. Count 0 sau cleanup không chứng minh memory về 0; hook không chứng minh texture resident. Chưa đo load/memory thì giữ NOT MEASURED, không dùng wall thay thế.

## 10. Tổng hợp và diễn giải kết quả có điều kiện

### 10.1. Điều kiện vào nhóm chuẩn

Request được nhận, clock đủ/hợp lệ, hook trong cửa sổ, source không drift, canonical đạt và metadata đủ mới eligible. Ghép cùng clock/output contract, build/cache/instrumentation đã chốt; Editor/game là biến nghiên cứu còn seed/resolution/revision ngoài ý định thì không được trôi.

Nhóm ghi attempts, eligible, reason loại, median, min/max và SampleId. Năm lượt mô tả batch, không bảo đảm percentile hay không hitch. Timeout không được gán deadline thành duration để lấp ô.

### 10.2. Bài tính minh họa, không phải số đo Unreal

Giả sử sau kiểm hợp lệ, **dữ liệu dựng** cho SubmitToHookWall là:

| Nhóm | Năm giá trị giả định (ms) | Median |
|---|---|---:|
| E, trace tắt, nhóm W | 12; 10; 11; 13; 9 | 11 |
| R, trace tắt, nhóm W | 8; 7; 9; 10; 6 | 8 |

Chênh median là 3 ms; tỷ lệ giảm so E là 3/11, khoảng 27.27%. Không nói runtime nhanh hơn 37.5% trừ khi định nghĩa mẫu số khác; 3/8 mô tả E cao hơn R so với R. Ghi cả số tuyệt đối để tỷ lệ không gây ấn tượng quá mức.

Ngay cả dữ liệu giả ấy cũng chỉ mô tả wall của hai môi trường trong nhóm W. Nó chưa cho GPU time, frame spike, memory hay trải nghiệm tải. Nếu R còn một attempt timeout ngoài năm số, phải nêu nó cùng số hoàn tất; không xóa timeout để biểu đồ đẹp.

### 10.3. Từ quan sát tới quyết định

R cùng 80 ô và wall thấp hơn chỉ chứng minh khoảng submit→hook thấp hơn trong batch ấy. R ít cây thì sai output, không phải tối ưu. Spawner chiếm scope rõ thì đáng điều tra, chưa kết luận GPU là nút thắt. Wall thấp nhưng frame spike vẫn là rủi ro khác. Load sau hook nghĩa readiness sản phẩm rộng hơn hook, không chứng minh API sai.

Phiếu quyết định có Question, EvidenceRefs, EligibleGroup, Observation, CompetingExplanations, NextChange, AcceptanceForRetest, Unknowns. Đổi một yếu tố chính và tạo batch mới; không vừa đổi mesh, seed, frame cap rồi quy cho một nguyên nhân.

Vườn cố định có thể hưởng việc chuyển công biên soạn ra khỏi lúc chơi nhưng còn load/render output. Vườn cần đổi seed khi chơi có tính linh hoạt nhưng cần ngân sách và fallback. Đây là lập luận thiết kế, chưa là kết luận hiệu năng của fixture.

## 11. Nghiệm thu artifact trước khi dùng kết quả

Mỗi ca dưới đây độc lập, dùng map/Actor mới trừ hàng có chuỗi ghi rõ. Mọi Observed ban đầu là **NOT RUN**. Ca giả lập hook/clock phải mang nhãn LOGIC_ONLY; nó không chứng minh engine đã gọi hook theo cách ấy.

| Mã | Setup/thao tác | Kỳ vọng cần đối chiếu |
|---|---|---|
| A01 | E baseline sạch, nhận Start | Một request, một hook, đủ 80 CellId trước Complete |
| A02 | R baseline sạch, G một lần | Cùng contract và canonical output như E tương ứng |
| A03 | G hoặc Start lặp khi Waiting | REJECT, không đổi TSubmit, không có Generate thứ hai |
| A04 | Gọi lại sau Complete trên cùng Actor | REJECT USED, không xóa report hoặc tái vũ trang |
| A05 | Seed game khác nguồn E | Manifest mismatch; không vào cùng nhóm so |
| A06 | Có output sẵn trước Start | SOURCE_NOT_EMPTY, chưa mở clock |
| A07 | Hook sai tên/chữ ký trong nguồn lỗi | Không hợp thức hóa; watchdog/ca chức năng chặn đo |
| A08 | Clock giả làm hook trước return | Một Evaluate sau đủ clock, không hai SUMMARY |
| A09 | Hook giả lặp sau hook đầu | Không sửa THook/canonical đã chấp nhận |
| A10 | Callback sau Abort | Diagnostics riêng, report terminal không đổi |
| A11 | Không hook quá hạn trong runtime | Invalid có reason, không dùng 10 giây làm duration sinh |
| A12 | Editor chưa xác nhận manual watchdog | REJECT trước Generate |
| A13 | Editor Check trước/sau hạn | Trước Waiting, sau Invalid; không dùng thời điểm bấm làm THook |
| A14 | Một ô bị trùng nhưng tổng count vẫn 80 | DUPLICATE_CELL; output không đủ điều kiện |
| A15 | Một instance sai mesh hoặc transform | FOREIGN_OUTPUT hoặc lỗi row; không commit candidate dở |
| A16 | Transform/seed nguồn đổi giữa request | SOURCE_DRIFT, không đổi nhãn sau đo |
| A17 | Inventory vượt giới hạn | Dừng có reason/capacity, không cắt bỏ im lặng |
| A18 | Close hoặc EndPlay khi Waiting | Terminal thiếu hook đúng loại, observer không nhận dữ liệu tiếp |
| A19 | Trace chỉ một nhóm được bật | Tách Instrumentation, không trộn median |
| A20 | Hai canonical row sets khác thứ tự component | Ghép theo CellId; cùng dữ liệu vẫn được nhận tương đương |

Nghiệm thu gồm nguồn, clock, output, lifecycle và protocol. PASS của A01 không bù A14 thiếu kiểm. Nếu một ca không tái hiện được callback muộn bằng engine, ghi chưa tái hiện và thử logic riêng; không tự ghi PASS cho runtime.

Bàn giao các Blueprint/graph đúng revision, source sạch, phiếu cấu hình, nhật ký attempts, report từng sample, 80 row canonical và trace nếu đã thu. Nếu chỉ hoàn thành tài liệu/graph dự kiến, ghi đúng mức ấy. Chưa chạy engine thì chưa có batch benchmark.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa, bằng chứng cần giữ |
|---|---|---|
| Generate trả rất nhanh nên báo vườn rẻ | Chỉ đo lời gọi, bỏ việc trì hoãn; số không trả lời thời gian chờ | Giữ SubmitCallWall riêng, lấy THook cho scope submit→hook |
| Editor nhanh “bằng 0” ở lượt sau | Output đã có hoặc graph không làm cùng công việc; baseline không còn sạch | Preflight count 0, cùng force/config và nguồn sạch, giữ lượt lỗi |
| Runtime nhanh hơn nhưng ít cây | Output sai được coi là tối ưu, làm phép so mất ý nghĩa | Kiểm 80 ô/mesh/transform trước khi vào nhóm chuẩn |
| Hai bảng cùng count nhưng bố cục khác | Seed/config khác hoặc mapping theo index tùy thứ tự, khiến hai cảnh khác nhau bị ghép như cùng vườn | Ghép CellId, so canonical từng row và manifest; giữ danh sách ô sai trước khi so thời gian |
| Hook tới hai lần, report thay đổi | Observer không khóa một-lần; callback ngoài quan sát sửa kết quả đã công bố, nên không còn xác định được sample nào được đo | Đặt bUsed trước send, giữ HookCount và terminal guard; thử A09/A10, không rearm Actor |
| Timeout được ghi là 10000 ms sinh | Hạn chờ bị biến thành thời gian hoàn tất chưa có, làm median chứa một giá trị không được quan sát | Duration thiếu giữ cờ false, lưu deadline/outcome riêng và báo attempt timeout ngoài nhóm eligible |
| Editor treo Waiting mãi mà tưởng có timer | Dựa vào game Tick trong Editor world, thiếu watchdog thực | Xác nhận manual Check/Abort, không đưa lượt chưa đóng vào nhóm |
| Số wall đổi khi mở nhiều cửa sổ | Instrumentation/viewport/background khác, điều kiện không còn cùng nhóm | Ghi trạng thái công cụ, tách nhóm và thử lại có protocol |
| Tổng node lớn hơn wall rồi báo tool sai | Cộng scope song song hoặc lồng nhau thành elapsed gây đếm chồng và quy sai thời gian chờ | Xem timeline, phân biệt exclusive/inclusive và phạm vi; giữ từng track thay vì ép tổng bằng wall |
| Frame sau hook giật nhưng bỏ qua | Hook graph bị coi là hàng rào renderer/asset readiness, nên wall thấp che rủi ro trải nghiệm sau sinh | Đọc frame/trace sau hook, định nghĩa app-ready riêng và giữ trace ấy ở đúng nhóm instrumentation |
| Audit đúng nhưng HUD còn 0 ms | Widget dùng mặc định thay cờ hợp lệ, khiến missing thành số đo | Snapshot có bHas*, placeholder NOT MEASURED và đúng SampleId |
| Dọn xong ảnh hết cây nên nói memory về 0 | Count/render không đo residency hay cấp phát; kết luận ấy có thể dẫn tới chốt ngân sách không có bằng chứng | Chỉ nói quan sát output, để memory NOT MEASURED nếu chưa có công cụ đúng và protocol cùng revision |

Mỗi hàng là hướng điều tra, không phải kết luận nguyên nhân của một lượt chưa xem. Khi sửa, thay một biến và giữ revision trước/sau. Đừng đồng thời xóa output, đổi seed và đổi loại component rồi gán mọi khác biệt cho một nguyên nhân duy nhất.

## 13. Bài thực hành

Làm từng đề riêng, không cộng dồn thay đổi. Nộp bảng dữ kiện → quyết định → lý do trước khi mở đáp án. Các số trong đề là dữ liệu dựng.

### Bài 1 — Gọi xong khác tạo xong

TSubmit=100.000000 s, TReturn=100.000200 s, THook=100.018000 s. Audit bắt đầu ở 100.018100 và kết thúc 100.020600. Tính ba khoảng tương ứng và viết một câu không vượt quá bằng chứng. Không dùng số nào thay GPU time?

### Bài 2 — Đủ count nhưng thiếu hợp đồng

E có 80 row, đủ CellId 0..79. R có 80 row nhưng CellId 17 xuất hiện hai lần và không có CellId 63. R wall là 7 ms, E là 12 ms. Quyết định R có vào nhóm chuẩn không, mô tả lỗi và chọn bước điều tra đầu tiên mà không sửa ExpectedCount.

### Bài 3 — Callback sớm và callback muộn

Hai ca độc lập: ca A, hook tới trong đường gọi trước TReturn; ca B, người vận hành Abort sau 2 giây và hook tới ở giây 3. Viết thứ tự xử lý của mỗi ca, các field được phép thay và số terminal được công bố. Đừng coi một local SampleId là ID tác vụ do engine trả.

### Bài 4 — Chọn nhóm thống kê

Có sáu attempts R: R01=8 ms hợp lệ/trace tắt; R02=6 ms hợp lệ/trace tắt; R03=7 ms hợp lệ/trace bật; R04 không có hook trước hạn; R05=10 ms hợp lệ/trace tắt; R06=5 ms nhưng output 60 cây. Với nhóm “R, trace tắt, output chuẩn”, liệt kê sample, tính median và viết dòng báo attempts không giấu lỗi.

### Bài 5 — Từ số liệu tới quyết định sản phẩm

Một khu vườn cố định có E/R cùng canonical output. Nhóm warm-observed cho R wall thấp hơn E; trace R có một frame spike trong khoảng sinh, chưa đo first-use load hoặc memory. Đội muốn viết “runtime tốt hơn nên bỏ toàn bộ đường sinh Editor”. Nộp bảng ba cột: kết luận được phép kèm loại bằng chứng; kết luận chưa đủ kèm dữ kiện thiếu; protocol tiếp theo chỉ thay một yếu tố chính và điều kiện nhận kết quả. Thêm một quyết định tạm thời giữ nguyên, thay đổi có điều kiện hoặc hoãn, không tự đặt một ngân sách sản phẩm chưa được cho.

<details>
<summary>Đáp án gợi ý và cách đối chiếu bài thực hành</summary>

**Bài 1:** SubmitCallWall=0.2 ms; SubmitToHookWall=18 ms; AuditWall=2.5 ms. Một câu đúng là “trong lượt giả định, hook được quan sát sau submit 18 ms, còn audit mất 2.5 ms ở ranh giới riêng”. Không số nào là GPU time. Không cộng audit rồi vẫn giữ tên SubmitToHookWall.

**Bài 2:** R không đủ điều kiện. Count tổng không phát hiện duplicate/missing; giữ DUPLICATE_CELL và danh sách ô thiếu, raw wall không biến thành một benchmark thắng. Điều tra đúng Debug Object/nguồn grid và bước mapping/canonical ở revision R trước, kiểm raw transform để phân biệt đầu ra trùng thật với lỗi mapping. Không tự bỏ row thứ hai để còn 79 hoặc bù ô 63 bằng giá trị dự đoán.

**Bài 3:** A chụp THook vào local ngay đầu hook, lưu bHasHook nhưng chờ bHasReturn trước Evaluate; Start sau call chụp TReturn rồi đánh giá đúng một lần. B đóng CancelledByObserver trước, bActive=false; callback tới sau chỉ vào diagnostics, không sửa THook của report hoặc tạo Complete. Mỗi ca có một terminal; ca B không có duration hoàn tất hợp lệ dù callback về sau có timestamp quan sát.

**Bài 4:** Nhóm chuẩn gồm R01, R02, R05: sort 6, 8, 10 nên median 8 ms. R03 thuộc nhóm trace bật; R04 là attempt thiếu hoàn tất trong cửa sổ; R06 sai output. Báo “6 attempts, 3 eligible cho nhóm này, 1 trace-on ở nhóm khác, 1 timeout và 1 output-invalid”, kèm metadata. Không gọi n=6 cho median ba số, không cho R04 bằng deadline rồi trộn vào median.

**Bài 5:** Có thể nói R có submit→hook thấp hơn trong batch warm-observed cụ thể và đã có output tương đương; không thể nói nó luôn tốt hơn, không hitch, ít memory hoặc first-use nhanh. Protocol tiếp theo có thể giữ graph/seed/output và camera, so hai cách cung cấp cùng vườn trong cùng packaged Development: output được lưu sẵn và output sinh theo yêu cầu. Chốt mốc ý định→ready, trace frame, nhóm first-observed/warm và tiêu chí trước. Nếu chưa dựng được bản lưu sẵn tương đương hoặc chưa có dữ kiện tải/memory, quyết định ấy còn DEFERRED; không bỏ pipeline Editor chỉ vì một median khác môi trường. Bảng tốt nối mỗi lời khẳng định với đúng scope: wall trong batch đã nêu; frame spike với trace tương ứng; first-use/memory ở cột thiếu. Chọn hoãn thay toàn pipeline cho tới khi có hai đường cung cấp cùng output trong cùng build và một tiêu chí sản phẩm được xác định trước. Đây là tiêu chí ra quyết định, không phải một kết quả hiệu năng mới.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao Generate Local không được coi là hàm trả về “vườn đã sẵn sàng”?
2. Tại sao THook phải chụp trước inventory và log? Điều đó có loại mọi ảnh hưởng observer không?
3. Vì sao một Actor quan sát không được đặt bUsed=false để đo lần hai ngay sau Abort?
4. Count=80 có đủ cho so cùng vườn không? Cần thêm khóa và dữ kiện nào?
5. Vì sao thời gian CPU các scope có thể lớn hơn elapsed window mà không có mâu thuẫn?
6. Hai adapter watchdog khác nhau ảnh hưởng điều gì và không được dùng để định nghĩa lại metric nào?
7. Median của vài lượt warm-observed nói gì và chưa nói gì về sản phẩm?
8. Khi chưa chạy Unreal, tác giả có thể bàn giao gì và phải giữ nhãn nào?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Nó khởi đầu công việc local có thể trì hoãn. Đường gọi trở về khác hook graph và khác readiness của renderer/ứng dụng; harness giữ các ranh giới riêng.
2. Để số submit→hook không chứa vòng kiểm kê/format report. Tải quan sát vẫn có thể tác động lịch hoặc frame sau hook, nên cần nhãn instrumentation và cửa sổ riêng.
3. Callback PCG không mang serial ứng dụng của ta. Nếu tác vụ cũ còn chạy, rearm có thể nhận nhầm callback cũ cho lần mới; một đời quan sát một request tránh giả định ấy.
4. Chưa. Cần mesh/settings, mapping CellId đầy đủ duy nhất và local transform theo tolerance, manifest revision/seed; render equivalence còn cần audit vật liệu/culling/ảnh.
5. Work có thể song song, và inclusive scopes có thể lồng nhau. Chỉ cộng đúng loại exclusive khi hiểu scope; elapsed là khoảng trên clock, không phải tổng tùy ý.
6. Khác khả năng tự đóng quan sát khi không callback; Editor cần manual Check/Abort. THook và TSubmit vẫn là ranh giới metric, không thay THook bằng lúc bấm poll.
7. Nó mô tả batch đủ điều kiện với môi trường đã khai báo, không bảo đảm tail, cold first-use, memory, mọi máy hay lựa chọn pipeline tốt nhất.
8. Đặc tả nguồn, graph dự kiến, thuật toán, oracle số học và kế hoạch nghiệm thu. Build/runtime NOT RUN, số chi phí NOT MEASURED; không có trace/participant evidence thì không tự điền.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] Câu hỏi chính định nghĩa submit, hook, clock và phần bị loại trừ.
- [ ] Runtime On Demand được phân biệt với scheduler Generate At Runtime.
- [ ] Map nguồn sạch, đúng graph/seed/options và không có output lưu sẵn.
- [ ] Grid có 80 ô đúng tâm trước khi biến đổi; mesh/bounds được audit.
- [ ] Hàm hậu sinh đúng tên, một PCGDataCollection input và Call In Editor.
- [ ] bUsed đặt trước send; callback trước return, lặp và muộn có guard.
- [ ] Editor manual watchdog và runtime Tick watchdog có nhãn, hạn và giới hạn.
- [ ] Close/Abort không tuyên bố đã hủy PCG hay giải phóng memory.
- [ ] Inventory hữu hạn, đúng owner/mesh và Get Instance Transform thành công.
- [ ] Mapping CellId duy nhất 0..79; canonical so theo ô không theo component index.
- [ ] Timing thiếu có cờ và placeholder, không biến thành 0 hoặc deadline.
- [ ] Mọi Start/reject/timeout/output-invalid được giữ trong nhật ký attempts.
- [ ] Trace/instrumentation/cache/build không bị trộn giữa các nhóm.
- [ ] Chất lượng frame, readiness, load và memory được kết luận đúng loại.
- [ ] Bài tập và câu hỏi có đáp án ẩn khớp, không gán số dựng làm số đo.
- [ ] Raw timing của lượt output-invalid được giữ nhưng không lọt vào median nhóm chuẩn.
- [ ] Phiếu quyết định nêu bằng chứng, giải thích cạnh tranh và cổng thử lại trước khi đổi pipeline.
- [ ] Runtime chưa làm vẫn NOT RUN, số chưa đo vẫn NOT MEASURED.

## 16. Tài liệu tham khảo

- [PCG Node Reference, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/procedural-content-generation-framework-node-reference-in-unreal-engine?application_version=5.6): tra vai trò node và đối chiếu graph.
- [PCGCreatePointsGridSettings, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PCGCreatePointsGridSettings?application_version=5.5): tra các field grid; dùng làm schema, không yêu cầu chạy Python.
- [GenerateLocal, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCG/UPCGComponent/GenerateLocal/1?application_version=5.5): tra lời gọi local và chữ ký Blueprint.
- [PostGenerateFunctionNames, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/PCG/UPCGComponent/PostGenerateFunctionNames?application_version=5.5): đối chiếu owner function và signature hậu sinh.
- [UGameplayStatics, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics?application_version=5.5): tra clock Get Accurate Real Time.
- [GetInstanceTransform, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UInstancedStaticMeshComponent/GetInstanceTransform?application_version=5.5): kiểm bool đọc transform và lựa chọn world space.
- [Timing Insights](https://dev.epicgames.com/documentation/en-us/unreal-engine/timing-insights-in-unreal-engine): đối chiếu frame/luồng/timer; trang không ghim hiện được đọc ở 5.9, cần kiểm bản cài.

Không lấy phiên bản mặc định website làm phiên bản project. Các field/node phải đối chiếu đúng engine đang dùng. Nếu signature hoặc lưu generated resources khác, ghi sai khác và sửa fixture có revision trước khi thu số; không gán lỗi compile hay nguồn không tương đương thành một “kết quả hiệu năng”.
