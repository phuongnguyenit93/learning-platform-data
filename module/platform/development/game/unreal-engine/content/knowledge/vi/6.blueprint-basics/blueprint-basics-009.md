# Đọc lỗi biên dịch, đặt breakpoint và quan sát giá trị trên Blueprint

> **Trọng tâm bài học:** Đọc lỗi Compile, đặt breakpoint và quan sát pin để phân biệt sai kiểu, reference runtime và sai logic trên đúng Blueprint instance. **Nguyên tắc cốt lõi:** Gắn dữ liệu với lần gọi cùng mốc trước hoặc sau node, rồi dùng cùng đầu vào và đối chứng để bác bỏ giả thuyết; Watch cũ, Compile xanh hoặc chữ trông đúng không thay cho bằng chứng.

## Mục tiêu học tập

- Phân loại một triệu chứng thành lỗi không biên dịch được, lỗi runtime hoặc hành vi sai dù graph biên dịch thành công.
- Từ thông báo, tìm đúng asset và node liên quan; ghi nguyên văn lỗi trước khi sửa.
- Chọn đúng instance đang chạy và một vị trí dừng có ý nghĩa trước hoặc sau thao tác ghi.
- Giải thích được một giá trị là trạng thái hiện tại, dữ liệu của lần gọi trước hay dữ liệu chưa có bằng chứng đã được tính.
- Dựng một bàn thử hai bảng thông tin, gây một sai lệch có kiểm soát trên bản thử rồi đối chiếu trước và sau.
- Bàn giao một báo cáo có đầu vào, bằng chứng, giả thuyết, thay đổi, kiểm tra lại và phần chưa chạy.

## 1. Bối cảnh, phạm vi và điều kiện thực hành

Bài sử dụng Unreal Engine 5.6 làm mốc cho giao diện và khái niệm. Một số trang API node của Epic hiện hiển thị phiên bản mới hơn; các liên kết đó chỉ được dùng để xác nhận kiểu Target, đầu vào hoặc ý nghĩa node, không để khẳng định mọi nhãn menu giống hệt trong 5.6. Khi giao diện khác, tìm chức năng tương ứng và ghi phiên bản đang dùng.

Bàn thử là một bản đồ riêng của dự án học tập, một người chơi, không mạng, không save game, không tải bất đồng bộ và không có gameplay quan trọng khác. Không chỉnh asset của dự án thật để tạo lỗi. Không cần cài plugin, chạy lệnh hệ thống hoặc xóa cấu hình Editor.

Các graph bên dưới là công thức dựng thủ công bằng node, không phải văn bản có thể dán để tự tạo Blueprint. Tên hàm, biến, kết quả và bảng số liệu là đặc tả của ví dụ. Mọi bảng kết quả được ghi là **mong đợi theo đặc tả**, không phải kết quả đã được chạy trong Unreal ở tài liệu này.

## 2. Phân loại trước khi mở debugger

| Vấn đề | Bằng chứng đầu tiên | Chưa được kết luận |
|---|---|---|
| Compile thất bại | Message và node của asset hiện tại | Một phiên chơi cũ không kiểm graph mới |
| Runtime có lỗi | Target, lời gọi và các bước đã thực hiện | Không giả định state đã được hoàn tác |
| Compile được nhưng sai logic | Đầu vào, phép tính độc lập, snapshot trước/sau | Không có dòng lỗi chưa có nghĩa là đúng |
| Chưa biết có gọi đúng nơi | Dấu vào caller và identity Target | Không sửa công thức trong hàm chưa được gọi |

Ví dụ card cap5, đang có2, thêm3 mà ra4: trước hết kiểm công thức và đường ghi. Nếu message lại nói reference thiếu, cần xác định object nào đang không dùng được. Hai triệu chứng có thể cùng xuất hiện nhưng chưa chắc chung nguyên nhân.

```mermaid
flowchart TD
    A["Ghi triệu chứng và đầu vào"] --> B{"Compile hiện tại?"}
    B -- "Không" --> C["Đọc message, tới node"]
    C --> D["Sửa một lỗi cấu trúc"]
    D --> B
    B -- "Có" --> E["Chốt caller, World, instance"]
    E --> F{"Vào đúng hàm?"}
    F -- "Chưa" --> G["Kiểm trigger và Target"]
    G --> E
    F -- "Có" --> H["Chụp input và Before"]
    H --> I["Dừng trước ghi"]
    I --> J{"Candidate đúng?"}
    J -- "Không" --> K["Kiểm nguồn và công thức"]
    J -- "Có" --> L["Theo ghi và trình bày"]
    K --> M["Lặp từ baseline"]
    L --> M
    M --> N["Ca biên và đối chứng B"]
    N --> O["Bàn giao kết quả có giới hạn"]
```

Đây là quy trình điều tra của bài, không mô tả nội bộ compiler. Mỗi lần sửa phải quay về baseline, không sửa tiếp trên phiên đã tích lũy nhiều thay đổi.

## 3. Đọc Compile theo nội dung thay vì chỉ theo màu

Toolbar phân biệt cần Compile lại, cảnh báo và thất bại. Đọc message của asset hiện tại, đừng chỉ nhìn biểu tượng. Xem [Blueprint Editor Toolbar của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/toolbar-in-the-blueprints-visual-scripting-editor-for-unreal-engine?application_version=5.6).

Ghi một lỗi bằng: phiên bản engine, asset, thao tác vừa làm, severity, nguyên văn message, graph/function/node được dẫn tới và thay đổi gần nhất. Message dẫn tới node gọi có thể chỉ ra đầu vào sai từ nơi khác. Sửa một chỗ, Compile lại và đối chiếu, không xóa lịch sử hoặc che cảnh báo để làm bảng “sạch”.

### Ca Compile riêng, không phá baseline

Sau khi dựng mục 6–7, nhân bản asset học tập `BP_DebugCard` thành `BP_DebugCard_CompileProbe`. Không đặt bản này vào map chính.

1. Tìm `Set Text` có Target là Text Render Component.
2. Bản đúng phải nối reference TextRenderComponent vào Target.
3. Chỉ ngắt dây Target; giữ node trên đường exec.
4. Compile bản sao, lưu message và liên kết node.
5. Nếu compiler phản ánh self/Target không phù hợp, nối lại đúng reference và Compile lại để đối chiếu.

Giả định là self của Blueprint Actor không thay được TextRenderComponent. Nếu phiên bản hiện tại biểu diễn khác hoặc không tạo lỗi đó, ghi BLOCKED cùng node/tooltip; không gây thêm lỗi ngẫu nhiên để ép giống tài liệu. [API Set Text](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText) xác nhận loại Target; trang hiện mới hơn mốc 5.6.

Dây bị từ chối khi chỉnh graph chưa phải kết quả chạy Compile. Compile thành công chưa bảo đảm ref runtime được gán. Save cũng không thay Compile hoặc test.

[Compiler Results của Epic](https://dev.epicgames.com/documentation/unreal-engine/compiler-results?application_version=4.27) mô tả danh sách và liên kết lỗi nhưng là giao diện 4.27. Với 5.6, xác nhận panel thực tế, không chép vị trí menu cũ như một cam kết.

## 4. Đặt điểm dừng để trả lời một câu hỏi

Đặt breakpoint theo mệnh đề, không rải mọi node. Trong PIE/SIE, debugger cho dừng trước node và chọn instance ở Debug Object; pin Watch gắn với lần tính đã xảy ra. Xem [Blueprint Debugging Example](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6).

| Mã | Vị trí fixture | Câu hỏi |
|---|---|---|
| BP-E | Trước tăng RequestCount trong AttemptAdd | Đúng object và Amount? |
| BP-C | Set Taken, sau Set CandidateLocal | Candidate nào sắp được ghi, Taken cũ là bao nhiêu? |
| BP-P | Print String sau Set Text nhánh chấp nhận | State/counter/LastLine đã cập nhật? |
| BP-R | Print receipt ở driver sau lời gọi | Caller nhận kết quả của bước nào? |

BP-C chưa thực hiện Set Taken. Chỉ BP-P mới nằm sau các bước ghi của nhánh chấp nhận. Mốc này do graph của bài quyết định.

Nếu không dừng, kiểm phiên PIE/SIE, class của object, breakpoint có hợp lệ, nhánh có được đi tới và trigger có gọi không. Có thể đặt điểm ở caller để tách “chưa vào hàm” khỏi “rẽ trước node”. Khi graph vừa đổi, Compile và tạo phiên phù hợp; không sửa thuật toán chỉ vì một điểm chưa trúng.

Dùng bước thực thi và bước một frame đúng mục đích. Phiên đang bị breakpoint giữ không dùng để đo FPS, độ trễ hoặc thời gian tải.

## 5. Quan sát giá trị phải kèm mốc thời gian logic

Một số `4` không có identity và mốc chưa đủ bằng chứng. Phiếu suy luận cho biến thể R2:

```text
Run=DC-R2; Variant=clamp-max-minus-one
World/object=ghi đúng phiên và D_A đang chạy
Function=AttemptAdd; Amount=3
Boundary=BP-C, Set Taken CHƯA thực hiện
BeforeLocal=2; EffectiveCapacity=5
CandidateLocal=4; Taken hiện tại=2
ExpectedCandidate theo đặc tả=5
Observed=NOT RUN trong tài liệu này
```

Mâu thuẫn đã có trước ghi nên cần kiểm công thức/nguồn dữ liệu trước khi đổ lỗi cho Set Text.

Tách BeforeLocal (snapshot lần gọi), Taken (state hiện tại), pin output (lần đánh giá có ngữ cảnh) và LastLine/chữ thực tế (hai đầu ra cần so). Nhánh từ chối Amount có thể không đánh giá Clamp; Watch còn số cũ hoặc không có dữ liệu không chứng minh công thức đã xử lý Amount mới.

Receipt phải có CaseId, StepId và CardId. Driver ở bài này gọi đồng bộ và ghi receipt trước lời gọi tiếp theo. Nếu thêm timer/callback, cần mã yêu cầu và tương quan riêng; không suy nhân quả từ thứ tự log độc lập. Call Stack/Trace hỗ trợ điều tra, không thay lịch sử đầy đủ của game.

## 6. Sản phẩm mẫu: đặc tả DebugCardLab

Sản phẩm nhỏ là hai bảng sức chứa đặt cạnh nhau trong một bản đồ. Người thử gửi một yêu cầu số lượng, card xác nhận hoặc từ chối, rồi driver ghi receipt. Dòng chữ và bộ đếm giúp ta nhìn một lỗi từ cả phía lưu trạng thái lẫn phía gọi.

### 6.1. Tài nguyên và ranh giới

Tạo khu vực nội dung riêng:

```text
/Game/Labs/DebugCardLab/
    Blueprints/BP_DebugCard
    Blueprints/BP_DebugDriver
    Probes/BP_DebugCard_CompileProbe
    Maps/L_DebugCardLab
```

`CompileProbe` là bản sao dùng để kiểm Compile, không phải class runtime của D_A/D_B. Ca sai công thức dùng một thay đổi tạm thời, được ghi rõ rồi phục hồi trên **bản học tập**, không đổi đồng thời công thức lẫn driver.

Không cần texture hoặc mesh ngoài. Mỗi `BP_DebugCard` có một `SceneRoot` và một `TextRenderComponent` tên `Display`. Chọn vị trí, rotation và kích thước chữ sao cho quan sát được từ camera của dự án học tập; hình học không tham gia phép tính số lượng. Tắt Tick của card và driver nếu không dùng; không có logic nào ở đây cần cập nhật mỗi frame.

Tách bản đồ này khỏi map đang làm việc. Tên package, class và Actor label là các danh tính khác nhau. Ghi Actor label thuận tiện là `D_A`, `D_B`, `D_Driver`; khi debugger dùng tên object có hậu tố runtime, ghi đúng tên thực tế thay vì ép nó phải giống label.

### 6.2. Hợp đồng card

Một phiên của card bắt đầu bằng `ResetForRun`. Card chỉ nhận phép thêm khi Ready, Amount trong đoạn 1–20 và output reference hợp lệ. Số lượng không vượt sức chứa hiệu lực. Một yêu cầu hợp lệ có thể chỉ nhận phần còn thiếu; `bAccepted=true` không có nghĩa đã nhận trọn Amount.

| Thành phần | Quy tắc của bài |
|---|---|
| Capacity cấu hình | Integer trong đoạn 1–10 |
| SeedTaken khi reset | Integer từ 0 tới Capacity |
| EffectiveCapacity | Snapshot Capacity được chốt khi reset thành công |
| Amount hợp lệ | Integer từ 1 tới 20 |
| Candidate | `Clamp(Before + Amount, 0, EffectiveCapacity)` |
| Chấp nhận | Candidate lớn hơn Before |
| Từ chối Full | Candidate không lớn hơn Before sau các guard |
| Đầu ra bị ngắt | Từ chối `MissingOutput` trước khi ghi Taken |
| Dòng chữ | `CardId\|Taken/EffectiveCapacity` bằng chuỗi ASCII chẩn đoán |
| Tách phiên | Mỗi ca kiểm tra dùng PIE mới, không cộng dồn ca trước |

Giới hạn đầu vào làm phép cộng tối đa 30 trong fixture, không kiểm thử tràn Integer. Không dùng graph này như một dịch vụ kho có tiền tệ, giao dịch mạng hoặc dữ liệu bền vững.

### 6.3. Biến và nơi được ghi

| Tên | Kiểu | Phạm vi chỉnh | Nơi ghi hợp lệ |
|---|---|---|---|
| CardId | Name | Instance Editable | Cấu hình trước phiên |
| Capacity | Integer | Instance Editable, mặc định 5 | Cấu hình trước phiên |
| EffectiveCapacity | Integer | Nội bộ | ResetForRun |
| Taken | Integer | Nội bộ | ResetForRun hoặc nhánh chấp nhận AttemptAdd |
| Ready | Boolean | Nội bộ, mặc định false | ResetForRun |
| OutputRef | TextRenderComponent Object Reference | Nội bộ | ResetForRun, DisconnectOutputForTest |
| RequestCount | Integer | Nội bộ | ResetForRun, đầu mỗi AttemptAdd |
| AcceptedCount | Integer | Nội bộ | ResetForRun, nhánh chấp nhận |
| RejectedCount | Integer | Nội bộ | ResetForRun, FinishRejected |
| LastReason | Name | Nội bộ, mặc định Idle | ResetForRun, hai nhánh kết thúc |
| LastLine | String | Nội bộ, mặc định INIT | ResetForRun hoặc nhánh chấp nhận |
| BeforeLocal | Integer local | Trong AttemptAdd | Chụp Taken sau khi tăng RequestCount |
| CandidateLocal | Integer local | Trong AttemptAdd | Sau guard, nhận đầu ra công thức |
| LineLocal | String local | Trong AttemptAdd | Sau khi ghi Taken |

Không mở Taken thành biến chỉnh ngoài để “debug cho tiện”. Một công cụ quan sát tốt không tự tạo thêm đường ghi ngoài hợp đồng. Các biến chẩn đoán được trả qua snapshot hoặc xem ở đúng object, không dùng chúng làm dữ liệu gameplay của một Actor khác.

Vai trò kiểu và instance của biến dựa trên [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6). Việc chốt EffectiveCapacity ở reset là lựa chọn thiết kế của bài nhằm giữ đầu vào ổn định, không phải hành vi tự động của Unreal.

### 6.4. Hai instance chuẩn

Trong `L_DebugCardLab`:

| Actor label | CardId | Capacity | SeedTaken ở baseline driver | Dòng sau reset |
|---|---|---:|---:|---|
| D_A | A | 5 | 2 | `A\|2/5` |
| D_B | B | 8 | 1 | `B\|1/8` |

Đặt hai instance của **cùng BP_DebugCard**, không tạo hai class gameplay khác nhau. Driver có hai reference kiểu `BP_DebugCard Object Reference` tên `CardA` và `CardB`, được gán đúng instance trong map. Xác nhận `CardA != CardB` trước khi thử.

Một số ca chủ động dùng Seed khác bảng baseline; ca đó ghi Seed ngay trong dữ kiện. Capacity A=5, B=8 không đổi. Nguồn công thức biến thể phải được ghi trong report, không giấu bằng một giá trị config khác.

## 7. Dựng các graph với ranh giới quan sát rõ ràng

### 7.1. ComposeLine: tính chuỗi mà không ghi trạng thái

Tạo function `ComposeLine`, có thể đánh dấu Pure, trả `LineOut` kiểu String. Dùng `CardId` chuyển sang String, `Taken` và `EffectiveCapacity` chuyển số nguyên sang String, rồi nối theo đúng thứ tự:

```text
CardIdString + "|" + TakenString + "/" + CapacityString
```

Hàm này không cộng Taken, không tăng counter, không gửi yêu cầu và không gọi Set Text. Dùng chuỗi ASCII để bằng chứng không lệ thuộc bản dịch; đây không phải mẫu xây dựng toàn bộ nội dung bản địa hóa của trò chơi.

Nếu muốn minh bạch hơn khi xem dữ liệu, có thể thay hàm đọc biến bằng hàm Pure nhận ba giá trị vào. Trong cả hai cách, chụp chuỗi sau ghi vào `LineLocal` trước khi dùng nó cho LastLine và Set Text. Như vậy hai đầu ra cùng dùng một snapshot chuỗi, thay vì một node đọc lại trạng thái ở một mốc khác.

Hàm Pure diễn đạt phép tính, còn function có exec dùng cho cập nhật. Xem [Functions của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6). Đừng dùng số lần node Pure được đánh giá để đếm số yêu cầu; số lần đó không phải hợp đồng gameplay của fixture.

### 7.2. ResetForRun: tạo một baseline được kiểm tra

Function impure `ResetForRun`; tạo local `LineLocal` kiểu String riêng trong function này (không dùng local của AttemptAdd):

- Input `SeedTaken`: Integer.
- Output `bResetOK`: Boolean.
- Không có Delay, timer hay async.

Dựng theo trình tự:

```text
ResetForRun(SeedTaken)
    Ready = false
    RequestCount = 0
    AcceptedCount = 0
    RejectedCount = 0
    LastReason = ResetFailed

    kiểm Capacity >= 1
    kiểm Capacity <= 10
    kiểm SeedTaken >= 0
    kiểm SeedTaken <= Capacity
    nếu một điều kiện sai:
        Return bResetOK = false

    OutputRef = Display
    kiểm Is Valid(OutputRef) bằng Branch riêng
    nếu sai:
        Return bResetOK = false

    EffectiveCapacity = Capacity
    Taken = SeedTaken
    LineLocal = ComposeLine()
    LastLine = LineLocal
    Set Text(Target = OutputRef, Value = ToText(LineLocal))
    LastReason = ResetReady
    Ready = true
    Return bResetOK = true
```

Mỗi điều kiện được thể hiện bằng đường quyết định rõ. Không lấy biểu thức Boolean gộp rồi giả định nó ngăn mọi truy cập object ở phía khác. Ở đây kiểm số học không dereference object; bước Is Valid đứng trước Set Text trên exec.

Với reset thất bại, Ready giữ false. Không gọi AttemptAdd để “xem có chạy không” rồi dùng trạng thái cũ làm baseline. Driver dừng ca và ghi BLOCKED kèm điều kiện sai. Việc reset lại sau một cấu hình hỏng cần được ghi là lần reset mới, không gộp lịch sử counter của hai lượt.

Reset có chủ đích chạm tới đầu ra. Nó không phải khôi phục dữ liệu đã lưu trên đĩa và không được gọi âm thầm giữa hai bước cùng một ca.

### 7.3. FinishRejected: một nơi cập nhật phần từ chối

Function impure nội bộ `FinishRejected`:

- Input `ReasonIn`: Name; `BeforeIn`: Integer.
- Outputs `bAccepted=false`, `BeforeOut=BeforeIn`, `AfterOut=Taken`, `ReasonOut=ReasonIn`.

Graph:

```text
RejectedCount = RejectedCount + 1
LastReason = ReasonIn
Return(false, BeforeIn, Taken, ReasonIn)
```

Function này không tăng RequestCount lần nữa, không Set Taken, không viết LastLine và không gọi Set Text. Khi gọi nó từ AttemptAdd, nối các output tới Return node tương ứng của AttemptAdd. Đừng chỉ gọi helper rồi bỏ quên output public.

Đặt quyền truy cập phù hợp để caller bên ngoài không sử dụng helper như một API yêu cầu. Helper là chi tiết cài đặt của card, không phải một bước driver phải gọi trước AttemptAdd.

### 7.4. AttemptAdd: đường cập nhật đúng

Function impure `AttemptAdd` có input `Amount` Integer. Các output là `bAccepted` Boolean, `Before` Integer, `After` Integer và `Reason` Name.

Tạo ba local `BeforeLocal`, `CandidateLocal`, `LineLocal`. Mỗi lần gọi:

```text
AttemptAdd(Amount)
    [BP-E: điểm dừng trước node tăng RequestCount]

    RequestCount = RequestCount + 1
    BeforeLocal = Taken
    CandidateLocal = Taken

    nếu Ready == false:
        FinishRejected(NotReady, BeforeLocal)
        Return bằng output helper

    nếu Amount < 1:
        FinishRejected(InvalidAmount, BeforeLocal)
        Return bằng output helper

    nếu Amount > 20:
        FinishRejected(InvalidAmount, BeforeLocal)
        Return bằng output helper

    nếu Is Valid(OutputRef) == false:
        FinishRejected(MissingOutput, BeforeLocal)
        Return bằng output helper

    CandidateLocal = Clamp_Integer(
        Value = BeforeLocal + Amount,
        Min = 0,
        Max = EffectiveCapacity
    )

    nếu CandidateLocal <= BeforeLocal:
        FinishRejected(AlreadyFull, BeforeLocal)
        Return bằng output helper

    [BP-C: điểm dừng trên Set Taken]
    Taken = CandidateLocal
    AcceptedCount = AcceptedCount + 1
    LastReason = Applied
    LineLocal = ComposeLine()
    LastLine = LineLocal
    Set Text(Target = OutputRef, Value = ToText(LineLocal))

    [BP-P: điểm dừng trên Print String]
    Print String("DebugCard accepted: " + LastLine, Print To Log = true)

    Return(true, BeforeLocal, Taken, Applied)
```

Đầu vào số lượng không được dùng trực tiếp như Taken mới. Với A đang có 4/5 và Amount20, trạng thái đích là 5/5, không phải 20/5 hoặc 24/5. Nếu caller quản lý một kho khác, nó cần lượng thực nhận `After-Before`, không được trừ nguyên Amount chỉ dựa trên bAccepted.

Tại BP-C, `CandidateLocal` đã được gán bằng một node Set trước đó. Điều này tránh dùng một pin Pure chưa được đánh giá tại mốc đang dừng làm bằng chứng duy nhất. `BeforeLocal` giữ snapshot của đầu lần gọi, không được thay bằng Get Taken sau commit.

Các pin exec và data phải được lần theo riêng, đúng kiểu Target. Xem [Nodes của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/nodes-in-unreal-engine?application_version=5.6) cho cách đọc dây và kiểu pin. Màu dây chỉ giúp nhận diện, không thay việc đọc tooltip kiểu và tên tham số.

### 7.5. DisconnectOutputForTest và GetSnapshot

`DisconnectOutputForTest` là function impure chỉ dùng trong bàn thử:

```text
OutputRef = None
Return
```

Nó không hủy Display, không đổi chữ đang nhìn thấy và không Set Taken. Vì vậy sau ngắt reference, việc vẫn nhìn thấy dòng cũ không chứng minh OutputRef đang dùng được. Thử nghiệm này chỉ sửa trạng thái runtime của Actor học tập.

`GetSnapshot` là function đọc, không ghi, trả:

```text
CardId
EffectiveCapacity
Taken
Ready
OutputBound = IsValid(OutputRef)
RequestCount
AcceptedCount
RejectedCount
LastReason
LastLine
```

Nếu không tiện tạo nhiều output, dùng struct snapshot với đúng các field trên. Không đưa setter vào GetSnapshot. Một snapshot chỉ phản ánh thời điểm caller đọc; nó không tự tạo lịch sử mỗi lần thay đổi.

[Is Valid chính thức](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid) kiểm tính dùng được của object reference, không xác nhận card đã Reset, Capacity hợp lệ hay object chính là Display bạn định dùng. Phiên bản trang API hiện mới hơn 5.6, nên xác nhận node/tooltip tương ứng trên bản đang thử.

## 8. Dựng driver và khóa cách khởi động mỗi ca

### 8.1. Dữ liệu của BP_DebugDriver

| Biến | Kiểu/phạm vi |
|---|---|
| CardA, CardB | BP_DebugCard Object Reference, Instance Editable |
| CaseId | Integer, Instance Editable, 1–6 |
| HasRun | Boolean nội bộ, mặc định false |
| LastStepId | Name nội bộ |
| LastAccepted | Boolean nội bộ |
| LastBefore, LastAfter | Integer nội bộ |
| LastReceiptReason | Name nội bộ |

Driver không sở hữu Taken riêng. LastReceipt chỉ giữ kết quả gần nhất. BeginPlay của driver chỉ đặt HasRun=false và thông báo chờ. Card không tự gửi request ở BeginPlay; driver Reset rồi gọi theo thứ tự, không dựa thứ tự BeginPlay giữa Actor.

### 8.2. Trigger thủ công trong Level Blueprint

Tạo reference D_Driver trong Level Blueprint, nối sự kiện thử riêng như phím `1` Pressed tới public `RunSelectedCase`. Chỉ thêm ở map học tập và cho viewport chơi nhận focus. Nếu input/UI dự án chặn phím, dùng trigger tương đương được hỗ trợ và ghi rõ; không sửa input dự án thật hoặc dùng Call In Editor rồi gọi là test PIE.

Đặt breakpoint đầu RunSelectedCase để xác nhận trigger. [Level Blueprint của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-blueprint-in-unreal-engine?application_version=5.6) mô tả cách tham chiếu Actor cụ thể. Level graph chỉ làm điểm vào; ca thử nằm ở driver.

### 8.3. RunSelectedCase

1. HasRun=true thì Return, tránh nhấn lặp.
2. Kiểm IsValid(CardA), rồi IsValid(CardB), rồi CardA khác CardB.
3. Kiểm CaseId1–6.
4. Set HasRun=true trước request.
5. Gọi ResetForRun A rồi B theo Seed của ca.
6. Một reset false thì ghi BLOCKED và Return.
7. Đọc snapshot xác nhận CardIdA/B và cap5/8.
8. Chạy từng bước mục 9, ghi receipt và snapshot trước bước tiếp.

Không Get All Actors rồi lấy phần tử đầu. Target sai vẫn có thể tính đúng nhưng không kiểm card cần kiểm.

### 8.4. Receipt và quy trình phiên

Chuỗi exec cho mỗi bước:

```text
LastStepId = R4-S2
AttemptAdd(CardA, Amount2)
    -> lưu Accepted, Before, After, Reason vào LastReceipt
    -> đọc GetSnapshot trên CardA
    -> [BP-R] Print String receipt
    -> mới tới lời gọi tiếp theo
```

Dữ liệu đích R4-S2 là receipt true2→4/Applied, counter2/1/1 và LastLineA|4/5. Bật Print To Log, không dựa thời gian dòng chữ trên màn hình. [Print String](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Development/PrintString) hiện là API mới hơn 5.6; message tự đặt không tự trở thành engine error.

Mỗi ca: Stop → phục hồi biến thể cần thử → Compile → đặt CaseId trên object Editor → PIE mới → chọn object runtime/debugpoint → trigger một lần → chụp receipt/snapshot → Stop. Khi Watch chưa có dữ liệu, không ép nó phải có giá trị; xác nhận node đã chạy và đúng ngữ cảnh trước.

## 9. Sáu ca thử độc lập và kết quả cần đối chiếu

Trừ khi ca ghi Seed khác, A reset về 2/5 và B về 1/8. Counter của cả hai về 0; LastReason=ResetReady, OutputBound=true, Ready=true. Mọi phép thử trong bảng dùng graph đúng, ngoại trừ biến thể ghi rõ ở R2.

Một receipt đúng có Before bằng trạng thái trước yêu cầu, không phải đọc lại Taken sau commit. “Không đổi” trong cột B nghĩa là snapshot B vẫn 1/8, counter0/0/0 và LastLine `B|1/8`; không chỉ là nhìn B vẫn có chữ.

### 9.1. DC-R1: đường chấp nhận thông thường

Đầu vào: CaseId1, A Seed2, B Seed1. Gửi A Amount2 đúng một lần.

| Mốc | Taken A | CandidateLocal A | Request/Accepted/Rejected | LastLine |
|---|---:|---:|---|---|
| Sau reset | 2 | Chưa dùng để kết luận request | 0/0/0 | `A\|2/5` |
| BP-E trước tăng RequestCount | 2 | Chưa xét | 0/0/0 | `A\|2/5` |
| BP-C trước Set Taken | 2 | 4 | 1/0/0 | `A\|2/5` |
| BP-P sau Set Text | 4 | 4 | 1/1/0 | `A\|4/5` |
| BP-R ở caller | 4 | Không cần đọc lại local đã ra khỏi hàm | 1/1/0 | `A\|4/5` |

Receipt mong đợi: `true, Before2, After4, Applied`. B không đổi. Số nhận thực tế là2.

Nếu tại BP-C đã thấy Taken4, trước hết kiểm tra bạn có thật sự đang dừng **trước** Set Taken của lời gọi đầu không. Có thể bạn bước qua node, đang dừng lời gọi khác, có một đường ghi khác hoặc chọn nhầm object. Không thay bảng mong đợi để hợp thức hóa ảnh chụp.

### 9.2. DC-R2: sai logic nhưng vẫn Compile được

Trên bản học tập, chỉ đổi Max của Clamp từ `EffectiveCapacity` sang `EffectiveCapacity - 1`. Ghi `Variant=clamp-max-minus-one`. Không đổi Capacity, Seed, driver hoặc công thức ComposeLine.

Đầu vào: A Seed2, Amount3. Tính độc lập:

```text
Before = 2
Amount = 3
Capacity = 5

Đặc tả đúng:
    Sum = 5
    Clamp(5, 0, 5) = 5

Biến thể sai:
    Max = 5 - 1 = 4
    Clamp(5, 0, 4) = 4
```

| Bằng chứng | Graph đúng | Biến thể sai được dự đoán |
|---|---:|---:|
| BeforeLocal tại BP-C | 2 | 2 |
| EffectiveCapacity | 5 | 5 |
| CandidateLocal tại BP-C | 5 | 4 |
| Taken trước Set Taken | 2 | 2 |
| Taken tại BP-P | 5 | 4 |
| Receipt After | 5 | 4 |
| Counter cuối | 1/1/0 | 1/1/0 |
| LastLine | `A\|5/5` | `A\|4/5` |

Cả hai đường đều đi nhánh chấp nhận vì Candidate lớn hơn2. Counter đúng hình thức không chứng minh công thức đúng. Compile thành công của biến thể, nếu quan sát được, chỉ cho biết graph không vi phạm kiểm tra cấu trúc mà compiler đã thực hiện.

Sau khi chụp mâu thuẫn, sửa đúng một điểm Max về EffectiveCapacity, Compile và chạy lại từ PIE mới cùng CaseId2. Bằng chứng sửa lỗi là Candidate/After/LastLine trở về5 cùng đầu vào, không phải chỉ một lần Compile xanh. Chạy lại R1 để xác nhận đường thường chưa bị hỏng. Không giữ biến thể sai sang R3–R6.

### 9.3. DC-R3: thiếu reference được từ chối có chủ đích

Đầu vào: A Seed2, B Seed1. Driver gọi `DisconnectOutputForTest` trên A rồi `AttemptAdd(1)` trên A.

| Trường | Mong đợi |
|---|---|
| Ready | true |
| OutputBound | false |
| Receipt | false, Before2, After2, MissingOutput |
| Taken | 2 |
| Request/Accepted/Rejected | 1/0/1 |
| LastReason | MissingOutput |
| LastLine | `A\|2/5`, không ghi lại |
| Text đang nhìn thấy | Có thể vẫn là dòng trước khi ngắt; không dùng nó chứng minh ref còn gán |
| B | Không đổi |

Không có lý do để BP-C hoặc BP-P nhánh chấp nhận được đi qua trong ca đúng. Nếu các điểm đó dừng, kiểm đường Is Valid và Target của lệnh Disconnect.

Trong fixture, thiếu OutputRef là điều kiện nghiệp vụ của bàn thử nên request bị từ chối **trước khi thay Taken**. Đây là lựa chọn thiết kế nhằm làm lỗi đầu ra nhìn thấy rõ, không phải một yêu cầu mọi hệ thống UI phải ngừng cập nhật model khi view thiếu. Một kiến trúc model độc lập view có thể chọn quy tắc khác, nhưng phải thay đặc tả và test tương ứng.

### 9.4. DC-R4: từ chối, nhận một phần và đầy

Trong cùng **ca R4**, các bước S1–S4 nối tiếp nhau. Ca R4 vẫn độc lập với R1–R3.

| Bước | Amount | Before | After | Accepted | Reason | Counter Request/Accepted/Rejected |
|---|---:|---:|---:|---|---|---|
| S1 | 0 | 2 | 2 | false | InvalidAmount | 1/0/1 |
| S2 | 2 | 2 | 4 | true | Applied | 2/1/1 |
| S3 | 20 | 4 | 5 | true | Applied | 3/2/1 |
| S4 | 1 | 5 | 5 | false | AlreadyFull | 4/2/2 |

Cuối ca A có LastReason=AlreadyFull, LastLine=`A|5/5`, Ready=true, OutputBound=true. B không đổi.

S3 nhận thực tế1, không phải20. S4 không Set Text nên dòng cuối từ S3 vẫn đúng; đây không phải mất refresh. Dấu từ chối nằm ở Reason/counter và receipt, không nhất thiết phải đổi nội dung card. Nếu thiết kế sản phẩm cần hiện thông báo “đã đầy”, thêm một kênh phản hồi riêng theo quyết định có chủ ý, không sửa Taken để làm cho dòng chữ thay đổi.

### 9.5. DC-R5: chọn sai object và suy từ Watch cũ

Đầu vào: A Seed2, B Seed1. Gửi A Amount2, sau đó A Amount0. Không gửi yêu cầu nào cho B.

- Sau S1: A4/5, counter1/1/0, LastReasonApplied.
- Sau S2: A4/5, counter2/1/1, LastReasonInvalidAmount.
- B ở1/8, counter0/0/0 trong cả ca.

Ở một phiên của ca này, chọn D_B trong Debug Object rồi so với receipt của A. Số Taken1 của B không mâu thuẫn receipt After4 của A; chúng là hai object khác nhau. Ghi sự khác danh tính trước khi chọn lại A.

Ở một phiên lặp lại ca này, quan sát BP-E của S2 và nhánh từ chối. Formula Clamp không được dùng để tính Candidate mới cho Amount0. Nếu Watch của pin đó còn hiển thị4 hoặc thông báo không có dữ liệu, không ghi “Clamp(0) ra4”. Bằng chứng quyết định là S2 đi tới InvalidAmount trước công thức; chỉ số Request và StepId xác định lời gọi.

Không chủ động tạo data dependency mới chỉ để làm một Watch cập nhật rồi kết luận graph gốc đã chạy như vậy. Nếu cần đo một giá trị mới, thêm snapshot chẩn đoán trên bản thử, ghi rõ thay đổi và chạy lại ca; đừng trộn bằng chứng của graph đã thay với graph trước đó.

### 9.6. DC-R6: đầy từ đầu và kiểm tách instance

Đầu vào riêng của ca: A Seed5, B Seed1. Gửi A Amount1, rồi B Amount3.

| Instance | Receipt | Taken cuối | Request/Accepted/Rejected | LastLine |
|---|---|---:|---|---|
| A | false, Before5, After5, AlreadyFull | 5 | 1/0/1 | `A\|5/5` |
| B | true, Before1, After4, Applied | 4 | 1/1/0 | `B\|4/8` |

Cùng After4 có thể xuất hiện ở A của R1 và B của R6 nhưng khác Capacity, counter và danh tính. Không dùng mỗi số After để ghép log.

Kết thúc R6, Stop rồi chạy lại R1 bằng phiên mới để đối chiếu A2→4, B1 không đổi. Nếu Actor runtime của phiên cũ không còn trong dropdown, đó không phải lý do chọn một instance bất kỳ và giữ nguyên kết luận cũ. Ghi lại object của phiên mới.

## 10. Một giả thuyết tốt phải có phép kiểm phân biệt

R2 ra4 thay vì5 có thể do Max giảm1, do chuỗi hiển thị sai hoặc gọi nhầm object. Chúng cho dự đoán khác:

| Giả thuyết | Dấu phân biệt |
|---|---|
| Max giảm1 | Tại BP-C: Cap5, Before2, Max4, Candidate4 |
| Chỉ sai chuỗi | Candidate5 và Taken5, nhưng LastLine hoặc hình sai |
| Gọi nhầm B | CardIdB, cap8 hoặc Seed1 trong lời gọi |

Phiếu ngắn: câu hỏi → đầu vào → giả thuyết → mốc phân biệt → một thay đổi → lặp ca gốc → đối chứng → kết quả thật/NOT RUN.

Đừng viết “Clamp hỏng” khi nó tính đúng theo Max sai từ một dây khác. So trước/sau ở cùng ranh giới; ảnh trước Set Taken và ảnh sau toàn hàm không phải hai mốc tương đương. Nếu LastLine đúng nhưng chữ sai, tiếp tục kiểm Target/view, không sửa công thức không liên quan.

## 11. Runtime error không tự tạo transaction

Kiểu ref đúng lúc Compile không bảo đảm ref được gán lúc gọi. Ghi ca/bước, class/function/node, Target ngay trước gọi, các biến đã ghi, receipt có về hay không và biến thể graph.

### Nhánh đối chiếu tùy chọn trên bản sao

Không cần nhánh này để nghiệm thu R3. Nếu muốn quan sát lỗi ref, chỉ dùng bản sao class/map học tập:

1. Giữ DisconnectOutputForTest, chỉ bỏ qua guard OutputRef.
2. Đặt breakpoint Set Text; A Seed2 nhận Amount1.
3. Trước Set Text, theo graph dự đoán OutputRefNone, Taken3, AcceptedCount1, LastLineA|3/5.
4. Nếu tiếp tục, ghi message runtime thực tế; không hứa chuỗi lỗi, dừng game hay rollback cụ thể.
5. Stop và phục hồi guard trước ca khác.

Các bước ghi xảy ra trước node Target thiếu nên không tự được hoàn tác. Không cố crash, xóa component hoặc cấu hình để tạo lỗi. Nếu đường chạy khác giả định, ghi BLOCKED.

Sau sửa, R3 đúng phải false/Before2/After2/MissingOutput, counter1/0/1, LastLine giữA|2/5. Hết message chưa đủ: guard đặt sau Set Taken vẫn vi phạm từ chối-không-ghi. Thay Target để hết lỗi cũng có thể đang viết nhầm B.

Chọn quy tắc model/view có chủ ý. Fixture từ chối khi view thiếu; kiến trúc cho model chạy độc lập view cần hợp đồng khác, không dùng Is Valid để che quyết định chưa chốt.

## 12. Nghiệm thu sản phẩm và bộ bằng chứng

### 12.1. Đầu ra đủ để người khác chạy lại

Bộ bàn giao gồm:

| Nhóm | Nội dung cần có |
|---|---|
| Danh tính | Engine, map, class, hai Actor, CardId và driver |
| Đầu vào | CaseId, Seed, Capacity, Amount từng bước, biến thể |
| Compile | Kết quả của asset hiện tại, lỗi/cảnh báo còn lại |
| Mốc debug | Node breakpoint, trước/sau thao tác nào, object runtime |
| Dữ liệu | Receipt, snapshot state và LastLine của cả A/B |
| Sửa lỗi | Một thay đổi nhỏ được mô tả đủ để kiểm tra |
| Chạy lại | Ca gốc, một ca biên, một đối chứng độc lập |
| Giới hạn | Phần chưa chạy, khác phiên bản hoặc bị chặn |

JSON tham chiếu này có dữ kiện đích đã điền, không thay các giá trị null bằng kết quả tưởng tượng:

```json
{
  "lab": "DebugCardLab",
  "map": "/Game/Labs/DebugCardLab/Maps/L_DebugCardLab",
  "runtimeClass": "/Game/Labs/DebugCardLab/Blueprints/BP_DebugCard",
  "driverClass": "/Game/Labs/DebugCardLab/Blueprints/BP_DebugDriver",
  "compileProbeClass": "/Game/Labs/DebugCardLab/Probes/BP_DebugCard_CompileProbe",
  "outputComponent": "Display",
  "driverInstanceLabel": "D_Driver",
  "instanceContract": {
    "A": {"editorLabel": "D_A", "capacity": 5, "defaultSeed": 2},
    "B": {"editorLabel": "D_B", "capacity": 8, "defaultSeed": 1}
  },
  "referenceCases": {
    "R1": {"A": {"taken": 4, "request": 1, "accepted": 1, "rejected": 0, "line": "A|4/5"}, "B": {"taken": 1, "request": 0}},
    "R2Defect": {"A": {"taken": 4, "request": 1, "accepted": 1, "rejected": 0, "line": "A|4/5"}, "breakBeforeSet": {"before": 2, "candidate": 4, "taken": 2}},
    "R2Fixed": {"A": {"taken": 5, "request": 1, "accepted": 1, "rejected": 0, "line": "A|5/5"}, "breakBeforeSet": {"before": 2, "candidate": 5, "taken": 2}},
    "R3": {"A": {"taken": 2, "reason": "MissingOutput", "request": 1, "accepted": 0, "rejected": 1, "outputBound": false, "line": "A|2/5"}},
    "R4": {"A": {"taken": 5, "reason": "AlreadyFull", "request": 4, "accepted": 2, "rejected": 2, "line": "A|5/5"}, "receivedByStep": [0, 2, 1, 0]},
    "R5": {"A": {"taken": 4, "reason": "InvalidAmount", "request": 2, "accepted": 1, "rejected": 1, "line": "A|4/5"}, "B": {"taken": 1, "request": 0, "accepted": 0, "rejected": 0, "line": "B|1/8"}},
    "R6": {"A": {"taken": 5, "request": 1, "accepted": 0, "rejected": 1, "line": "A|5/5"}, "B": {"taken": 4, "request": 1, "accepted": 1, "rejected": 0, "line": "B|4/8"}}
  },
  "controlBRule": "R1-R5: B có Seed 1, RequestCount 0, AcceptedCount 0, RejectedCount 0 và LastLine B|1/8; R6 có request riêng cho B",
  "runStatus": {"R1": "NOT RUN", "R2Defect": "NOT RUN", "R2Fixed": "NOT RUN", "R3": "NOT RUN", "R4": "NOT RUN", "R5": "NOT RUN", "R6": "NOT RUN", "repeatR1": "NOT RUN"},
  "compileProbeStatus": "NOT RUN",
  "runtimeProbeStatus": "NOT RUN",
  "compileProbeObserved": null,
  "runtimeProbeObserved": null,
  "observedRuns": null,
  "artifactStatus": "NOT RUN"
}
```

Không đặt observedRuns bằng referenceCases rồi gọi là test report. Đường dẫn Blueprint trong JSON là package asset, không phải khẳng định tên object runtime có dạng nào.

### 12.2. Điều kiện hoàn thành

| Mã | Given — mốc đầu vào | When — phép kiểm | Then — đầu ra và bằng chứng cần đối chiếu |
|---|---|---|---|
| DC-01 | Map học tập và ba package runtime/driver/probe mục 6.1 | Chọn CardA, CardB và đọc class/object | A/B khác reference, cùng class đúng, CardId A/B, Capacity 5/8; probe không nằm trên đường chạy chính |
| DC-02 | Graph baseline đúng, Seed A=2/B=1 | Compile hiện tại rồi reset cả hai | Hai reset true, Ready/OutputBound true, counter 0/0/0, dòng `A\|2/5` và `B\|1/8`; một reset false thì BLOCKED trước request |
| DC-03 | R1 từ baseline, A nhận Amount=2 | Dừng BP-C rồi theo tới BP-P và BP-R | BP-C: Taken=2, Candidate=4, counter 1/0/0; sau nhánh A=4, receipt true/2→4/Applied, counter 1/1/0; B không đổi |
| DC-04 | R2 bản sao học tập, chỉ Max=cap-1, A Seed=2/Amount=3 | Compile biến thể và dừng trước Set Taken | Ghi Max=4/Candidate=4/Taken=2 thay vì Candidate=5 theo đặc tả; đây là phát hiện logic, không lấy AcceptedCount làm chứng cứ công thức đúng |
| DC-05 | Cùng R2 và cùng đầu vào, chỉ sửa Max về cap | Compile rồi mở phiên mới và lặp R2, sau đó R1 riêng | R2 Candidate=5/After=5/dòng `A\|5/5`; R1 lại A: 2→4; giữ message, receipt và đối chứng để chứng minh sửa một điểm |
| DC-06 | R3 reset hợp lệ rồi ngắt OutputRef | Gọi A Amount=1 | false/2→2/MissingOutput, counter 1/0/1, LastLine `A\|2/5` giữ nguyên; BP-C/BP-P chấp nhận không được đi qua |
| DC-07 | R4 riêng, Amount lần lượt 0, 2, 20, 1 | Lưu receipt ngay sau mỗi lời gọi | After lần lượt 2, 4, 5, 5; lượng thực nhận 0, 2, 1, 0; cuối counter 4/2/2, LastReason=AlreadyFull và LastLine `A\|5/5`, B không đổi |
| DC-08 | R5 A nhận 2 rồi 0, B không nhận | Đọc Debug Object, StepId và trace của S2 | A=4/counter 2/1/1, B=1/counter 0/0/0; Watch công thức không được đánh giá ở S2 không biến thành bằng chứng Amount=0 đã được tính |
| DC-09 | R6 A Seed=5, B Seed=1 | A nhận 1, B nhận 3; Stop và lặp R1 bằng phiên mới | R6 A false/5→5/counter 1/0/1, B true/1→4/counter 1/1/0; R1 mới trở lại A: 2→4/B=1, identity runtime được ghi lại |
| DC-10 | Các ca đã có bằng chứng riêng hoặc còn thiếu | Phục hồi Max/guard, kiểm class và dọn breakpoint thử | Chỉ đánh PASS ca đã quan sát khớp; giữ NOT RUN/BLOCKED có lý do cho probe/ca chưa chạy, không bàn giao biến thể sai như baseline |

**Cổng bàn giao:** chỉ đánh PASS một dòng khi dữ kiện quan sát của đúng phiên khớp cả state, receipt và đối chứng; số liệu ở cột Then vẫn là kỳ vọng khi chưa chạy. FAIL nghĩa là đã quan sát khác hợp đồng, BLOCKED là chưa thực hiện được phép kiểm vì điều kiện hoặc công cụ, NOT RUN là chưa thử. Khi baseline Compile/reset không đạt, dừng trước request, giữ message và không dùng dữ liệu phiên cũ thay cho kết quả mới.

Nếu CompileProbe không tạo lỗi Target như giả định, ghi riêng `compileProbeStatus=BLOCKED` cùng node/tooltip và phiên bản; không suy rằng R2 cũng bị chặn. DC-04 kiểm biến thể Clamp của R2, còn CompileProbe là phép đối chiếu cấu trúc riêng ở mục 3. RuntimeProbe mục 11 là tùy chọn, không cần cố gây lỗi để đổi trạng thái; giữ NOT RUN nếu không thực hiện. Người nhận phải thấy rõ phần nào đã kiểm, phần nào còn mở và baseline nào đã được phục hồi.

### 12.3. Lý do chọn thiết kế và điểm phải đổi khi mở rộng

1. **Hai card dùng chung class nhưng khác cấu hình:** giúp phát hiện nhầm instance mà không thay thuật toán. Một card duy nhất không tạo được đối chứng identity rõ bằng cách này.
2. **Reset do driver gọi đồng bộ:** loại thứ tự BeginPlay khỏi giả thuyết ban đầu. Nếu tính năng thật cần tải config, phải thêm trạng thái readiness thay vì dựa vào thứ tự Actor xuất hiện.
3. **CandidateLocal được ghi trước breakpoint commit:** phép tính đã có một mốc quan sát riêng với Taken. Nó không biến mọi Watch thành lịch sử; chỉ làm bằng chứng của fixture rõ hơn.
4. **Counter và Reason tách khỏi dòng chữ:** một từ chối có thể giữ dòng cũ nhưng vẫn có receipt mới. Không dùng refresh view làm thước đo số yêu cầu.
5. **Ngắt OutputRef thay vì hủy component:** tạo thiếu dữ liệu có thể phục hồi mà không trộn thêm lifecycle hoặc garbage collection.
6. **Dừng ca khi reset không đạt:** không sửa Seed trong lúc đang chạy để làm con số giống bảng, vì như vậy phá đầu vào của phép so sánh.

Khi thêm mạng, save game, callback hoặc caller có reentrancy, contract đơn luồng đồng bộ của bài không tự mở rộng theo. Đặt thêm điều kiện, mã phiên và phép kiểm tương ứng trước khi tái sử dụng quy trình.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân cần kiểm | Hệ quả | Cách sửa và bằng chứng cần đọc lại |
|---|---|---|---|
| Compile báo lỗi nhưng vẫn bấm Play để xem graph mới | Asset chưa có bản thực thi hợp lệ hiện tại | Có thể quan sát nhầm trạng thái hoặc bản cũ | Dừng; ghi message, sửa và Compile trước ca mới |
| Xóa hết message ngay khi thấy màu đỏ | Mất context lỗi đầu tiên | Khó biết sửa gì và lỗi nào còn tồn tại | Lưu message/node/last change trước, rồi Compile lại có kiểm soát |
| Breakpoint không trúng nên sửa công thức | Caller/trigger/nhánh chưa tới | Thêm lỗi mới vào chỗ chưa được gọi | Dừng ở RunSelectedCase và BP-E để tách hai câu hỏi |
| Nhìn Taken của B và receipt của A | Debug Object không khớp Target | Tưởng kết quả mâu thuẫn | Ghi CardId, Capacity, object runtime cùng một snapshot |
| Tại BP-C thấy Taken cũ và báo Set không chạy | Node Set chưa thực thi | Chẩn đoán sai ranh giới | Theo bước tới BP-P rồi so Candidate với Taken |
| Dùng Watch Clamp khi nhánh Amount0 bị từ chối | Công thức không được đánh giá trong nhánh đó | Biến dữ liệu cũ thành bằng chứng mới | Ghi StepId và trace nhánh; chỉ kết luận từ giá trị đã có mốc |
| Đặt breakpoint trên nhiều node rồi đo hiệu năng | Phiên bị ngắt liên tục | Số đo không đại diện chạy bình thường | Tách ca logic khỏi đo hiệu năng, bỏ breakpoint trong lượt đo riêng |
| Hết runtime error là gọi PASS | Chưa kiểm state hoặc view còn lại | Taken có thể đã đổi sai trước node được vá | Đọc Before/After/counter/LastLine và chạy lại ca gốc |
| Guard Is Valid đặt sau Set Taken | Chỉ ngăn dereference muộn | Request bị từ chối nhưng state đã đổi | Di chuyển quyết định theo contract trước commit rồi lặp R3 |
| Dùng bAccepted để trừ nguyên Amount | Không xem After-Before | R4-S3 có thể làm kho caller trừ thừa | Tính lượng thực nhận từ receipt; đổi API nếu cần hợp đồng khác |
| Nhấn trigger nhiều lần trong một phiên | Driver không khóa HasRun | Các ca bị cộng dồn | Bật gate trước request, dùng phiên mới cho mỗi ca độc lập |
| Reset A thành công, B thất bại nhưng vẫn chạy | Không kiểm cả hai output reset | Đối chứng không có baseline đáng tin | Ghi BLOCKED và dừng trước bước gửi Amount |
| Chỉ sửa Max rồi không lặp ca biên | Thiếu kiểm tra hồi quy | Có thể làm sai đường Full hoặc clamp một phần | Lặp R2, R1 và R4 ở phiên độc lập |
| LastLine đúng mà card trên màn hình sai | Component hoặc Actor nhìn không đúng | Sửa công thức không liên quan | Kiểm Target của Set Text và danh tính hình đang xem |
| Copy log không có CaseId/StepId | Không phân biệt lần gọi | Ghép Before của bước này với After bước khác | Lưu receipt ngay sau từng call, trước bước tiếp theo |
| Bật hoặc giữ lại bản probe trong map chính | Trộn class sai với baseline | Ca sau không còn kiểm đúng artifact | Kiểm class A/B, bỏ probe khỏi đường chạy chính và ghi manifest |

Không dùng sửa hàng loạt pin, đổi nhiều kiểu hoặc thêm nhiều Is Valid khắp nơi như thay thế cho một giả thuyết. Mỗi guard phải có kết quả từ chối hoặc phục hồi rõ; một Branch false đi vào ngõ cụt không tự thành xử lý lỗi tốt.

## 14. Bài thực hành

Các đề sau có dữ kiện riêng. Không cộng dồn kết quả giữa các bài. Có thể giải bằng bảng và sơ đồ trước khi dựng một bản thử mới; phép suy luận không được ghi thành kết quả đã chạy trong Unreal.

### Bài 1. Phân biệt trước và sau Set

Một card C có EffectiveCapacity7, Taken3, Ready=true, OutputRef hợp lệ và counter0/0/0. Nó nhận Amount2 bằng graph đúng. Breakpoint nằm trên Set Taken, sau Set CandidateLocal.

1. Điền BeforeLocal, CandidateLocal, Taken và ba counter tại mốc dừng.
2. Điền các giá trị sau khi toàn bộ nhánh chấp nhận kết thúc.
3. Receipt và LastLine đích là gì?
4. Vì sao Taken chưa tăng tại breakpoint không chứng minh Set hỏng?

### Bài 2. Chọn đúng loại điều tra

Ba báo cáo độc lập:

- A: Compile của bản vừa sửa báo Target không phù hợp, chưa chạy PIE bản mới.
- B: Compile thành công; card trước4, cap6, Amount2, CandidateLocal5; graph dùng Max=cap-1.
- C: Compile thành công; trước Set Text thấy Target=None, Taken đã tăng; sau tiếp tục Editor có message runtime liên quan reference thiếu.

Với mỗi báo cáo, ghi loại vấn đề, bằng chứng cần lưu và bước sửa/kiểm lại đầu tiên. Không gộp ba báo cáo thành cùng một nguyên nhân.

### Bài 3. Lập bảng receipt và lượng thực nhận

Card X có cap6, Seed4, OutputRef hợp lệ, Ready=true. Trong một ca, gửi tuần tự Amount0, Amount2, Amount3. Guard Amount vẫn chỉ nhận1–20, graph Clamp đúng.

Điền Before, After, bAccepted, Reason và counter sau mỗi bước. Tính lượng thực nhận của từng yêu cầu. Cho biết LastLine và LastReason cuối có cần cùng mô tả một thao tác cập nhật hay không.

### Bài 4. Một ảnh không có danh tính

Yêu cầu cần kiểm là A: cap5, Seed2, Amount3. Driver receipt ghi After5. Ảnh Watch lại cho Taken1, cap8 nhưng không ghi object, mốc và lần gọi.

Hãy viết tối đa sáu thông tin cần bổ sung trước khi kết luận bug. Đưa ra một giả thuyết không cần sửa Clamp. Nêu một bằng chứng bác bỏ hoặc ủng hộ giả thuyết đó.

### Bài 5. Guard có mặt nhưng hợp đồng vẫn sai

Một biến thể có graph:

```text
BeforeLocal = Taken
Taken = Clamp(Taken + Amount, 0, Cap)
nếu OutputRef không hợp lệ:
    trả false, BeforeLocal, Taken, MissingOutput
```

Đầu vào: Taken2, Cap5, Amount2, OutputRef=None. Hợp đồng yêu cầu thiếu output thì từ chối trước khi đổi Taken.

1. Receipt của biến thể biểu lộ vấn đề gì?
2. Sửa tối thiểu vị trí quyết định như thế nào?
3. Sau sửa cần những state/counter nào để chứng minh từ chối đúng?
4. Vì sao chỉ không còn runtime message chưa đủ?

### Bài 6. Thiết kế phiếu chứng minh đã sửa

Card Q có cap6, Seed4, Amount2. Biến thể dùng Max=cap-1 và vẫn có thể Compile thành công. Bạn chỉ được sửa một điểm của công thức, không đổi đầu vào.

Viết phiếu gồm mâu thuẫn trước sửa, node/mốc cần dừng, thay đổi, kết quả mong đợi sau sửa và hai ca hồi quy độc lập. Có ít nhất một ca đầy ngay từ đầu và một đối chứng instance khác không nhận yêu cầu.

<details>
<summary>Gợi ý đối chiếu Bài 1–6</summary>

**Bài 1.** Tại BP-C: BeforeLocal3, CandidateLocal5, Taken3, counter1/0/0. Sau nhánh: Taken5, counter1/1/0, LastReasonApplied; receipt true/Before3/After5/Applied và LastLine `C|5/7`. Breakpoint ở trước Set nên Taken3 chính là dữ kiện phù hợp mốc. Cần bước qua tới mốc sau ghi để đánh giá tác dụng node.

**Bài 2.** A là lỗi cấu trúc/kiểu ở Compile: giữ message nguyên văn, asset và link node, sửa Target đúng kiểu rồi Compile. B là logic sai theo đặc tả: Candidate5 đã khác kết quả6 trước commit, kiểm Max và lặp cùng đầu vào sau sửa. C là lỗi runtime của reference nhưng state có thể đã bị ghi trước đó: giữ Target ở mốc gọi cùng các biến đã đổi, sửa validation theo hợp đồng rồi kiểm Before/After, không giả định rollback.

**Bài 3.**

| Bước | Before | After | Accepted | Reason | Counter | Nhận thực |
|---|---:|---:|---|---|---|---:|
| Amount0 | 4 | 4 | false | InvalidAmount | 1/0/1 | 0 |
| Amount2 | 4 | 6 | true | Applied | 2/1/1 | 2 |
| Amount3 | 6 | 6 | false | AlreadyFull | 3/1/2 | 0 |

LastLine `X|6/6` đến từ lần chấp nhận thứ hai; LastReasonAlreadyFull đến từ lần từ chối thứ ba. Chúng khác mốc vì hợp đồng cho phép một từ chối giữ nguyên đầu ra. Không cần giả lập một lần cập nhật để hai field “trông đồng thời”.

**Bài 4.** Sáu thông tin hữu ích: phiên/World; class và object runtime; CardId/Capacity; CaseId/StepId; Target của lời gọi; node và mốc trước/sau ghi. Giả thuyết là đang nhìn B có cap8 và Taken1. Chọn đúng object của A và chụp CardId cùng Cap5 ở cùng receipt sẽ kiểm giả thuyết. Nếu đúng là A và cap5 mà vẫn Taken1 ở mốc sau commit của cùng request, cần điều tra tiếp đường ghi; không được giữ giả thuyết nhầm object bất chấp dữ liệu mới.

**Bài 5.** Biến thể cho false/Before2/After4/MissingOutput: đã từ chối nhưng vẫn đổi model. Đặt validation OutputRef trước tính/commit theo hợp đồng; không dereference output trên nhánh false. Sau sửa Taken2, receipt false2→2, Request1/Accepted0/Rejected1, LastLine giữ dòng trước và LastReasonMissingOutput. Hết message chỉ nói đường lỗi dereference không còn xuất hiện, không chứng minh Taken không bị ghi sớm.

**Bài 6.** Trước sửa, Sum6 nhưng Max5 nên Candidate5, Taken trước commit4 và After dự đoán5. Dừng trước Set Taken, sau Set CandidateLocal; sửa Max về cap6. Phiên mới với cùng Seed4/Amount2 phải có Candidate6, receipt true4→6 và dòng `Q|6/6`. Hồi quy đầy từ đầu Seed6+1 phải từ chối AlreadyFull, không đổi6. Hồi quy đường thường có thể Seed1+2→3; trong mỗi ca giữ instance đối chứng riêng ở Seed1/cap8, counter0 và dòng không đổi. Chỉ ghi PASS sau khi có số liệu thật, còn phiếu chưa chạy là NOT RUN.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao Compile thành công chưa đủ để gọi Set Text an toàn ở runtime?
2. Breakpoint trên Set Taken của fixture nằm trước hay sau lần ghi mà node đó thực hiện?
3. Khi một nhánh từ chối đi vòng công thức, giá trị Watch trên pin công thức có chứng minh đầu vào mới đã được tính không?
4. Tại sao phải ghi cả CardId, Capacity và object runtime, thay vì chỉ tên Blueprint?
5. Một message runtime xuất hiện sau khi state đã bị ghi có buộc engine hoàn tác state đó không?
6. RequestCount và AcceptedCount bằng nhau có chứng minh công thức Candidate đúng không?
7. Một macro không hiện thành một frame riêng trong Call Stack có đủ để kết luận macro không được dùng không?
8. Điều gì làm phép so sánh trước/sau sửa có giá trị hơn việc chụp hai ảnh chữ “đã đúng”?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–8</summary>

1. Compile kiểm cấu trúc/kiểu mà nó có thể kiểm, còn OutputRef có thể None hoặc khác object dự định khi lời gọi thực sự xảy ra. Cần validation và đúng identity tại mốc dùng.
2. Trước lần ghi của Set Taken. Mốc sau toàn nhánh được đặt riêng ở BP-P, nên không dùng hai mốc thay thế nhau.
3. Không. Phải có bằng chứng node được đánh giá trong lời gọi đang xét; dữ liệu cũ hoặc chưa có dữ liệu không trả lời Amount mới.
4. Nhiều instance cùng class có cấu hình và trạng thái khác nhau. CardId/Capacity và object giúp gắn số liệu với đúng lời gọi, còn tên class chỉ cho biết loại.
5. Không. Graph đã thực hiện các bước trước đó; hợp đồng chống cập nhật dở dang phải được thiết kế bằng validation, thứ tự ghi hoặc cơ chế khác phù hợp.
6. Không. R2 sai Max vẫn tăng AcceptedCount vì Candidate4 lớn hơn Before2; cần so giá trị với phép tính độc lập.
7. Không. Tài liệu debugger mô tả macro xuất hiện trong hàm chứa nó thay vì frame macro riêng. Cần xem graph/trace và vị trí gọi, không dùng sự vắng mặt một frame làm bằng chứng duy nhất.
8. Cùng đầu vào, cùng baseline và identity, cùng mốc quan sát, một thay đổi có giới hạn, receipt/state/view cùng đối chứng và ca hồi quy. Hai ảnh không có điều kiện so sánh có thể chỉ chụp hai phiên khác nhau.

</details>

## Checklist nghiệm thu

- [ ] Ghi được phiên bản Unreal và đúng map/class của fixture.
- [ ] Xác nhận A/B là hai instance khác nhau, cap5/8 và Seed của ca đang kiểm.
- [ ] Phân loại Compile, runtime hoặc logic trước khi sửa graph.
- [ ] Lưu nguyên văn message và node liên quan trước khi xóa danh sách lỗi.
- [ ] Xác nhận Debug Object là đúng object runtime của lời gọi.
- [ ] Ghi breakpoint đang ở trước hay sau thao tác cập nhật nào.
- [ ] Tách BeforeLocal, CandidateLocal, Taken, LastLine và chữ thực tế.
- [ ] Không coi Watch của nhánh chưa chạy là dữ liệu được tính mới.
- [ ] Lưu receipt ngay sau từng lời gọi với CaseId/StepId/CardId.
- [ ] Đối chiếu đủ R4, bao gồm nhận một phần và từ chối khi đầy.
- [ ] Sửa đúng một giả thuyết rồi chạy lại ca gốc và đối chứng.
- [ ] Phục hồi guard, Max và class baseline sau các probe.
- [ ] Tắt hoặc gỡ breakpoint thử không cần thiết; không để probe lỗi tham gia map chính.
- [ ] Giữ NOT RUN/BLOCKED cho phần chưa thực hiện, không sao chép bảng đích thành kết quả thật.

Kết quả đáng tin của bài không phải là một graph nhiều Watch hoặc một báo cáo không còn màu đỏ. Đó là khả năng đưa ra câu hỏi đủ nhỏ, chọn bằng chứng đúng mốc và chứng minh được rằng cùng đầu vào sau sửa đã đi qua đúng hợp đồng.

## Tài liệu tham khảo

- [Blueprint Debugging Example — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6): breakpoint, chọn instance, Watch, Call Stack và Execution Trace.
- [Blueprint Editor Toolbar — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/toolbar-in-the-blueprints-visual-scripting-editor-for-unreal-engine?application_version=5.6): trạng thái Compile và các điều khiển debug theo ngữ cảnh.
- [Nodes — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/nodes-in-unreal-engine?application_version=5.6): exec, data, kiểu pin và kết nối.
- [Functions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): tham số, kết quả, Pure/Impure và quyền truy cập.
- [Blueprint Variables — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): kiểu dữ liệu, cấu hình và thuộc tính instance.
- [Flow Control — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/flow-control-in-unreal-engine?application_version=5.6): Branch cùng các cơ chế điều khiển luồng.
- [Blueprint Best Practices — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): scope biến và tổ chức Blueprint dùng lại.
- [Level Blueprint — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-blueprint-in-unreal-engine?application_version=5.6): reference tới Actor cụ thể của map.
- [Compiler Results — UE 4.27](https://dev.epicgames.com/documentation/unreal-engine/compiler-results?application_version=4.27): tham khảo lịch sử về panel và liên kết lỗi; không cam kết giao diện 5.6 giống hệt.
- [Set Text — API TextRender](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText): Target và input của đúng loại node; trang API hiện mới hơn 5.6.
- [Is Valid — Blueprint API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid): tính dùng được của object reference; trang API hiện mới hơn 5.6.
- [Print String — Blueprint API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Development/PrintString): ghi log/screen phục vụ chẩn đoán; trang API hiện mới hơn 5.6.
