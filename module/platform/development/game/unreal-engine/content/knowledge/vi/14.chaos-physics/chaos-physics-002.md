# Phân biệt thay đổi transform với tác động lực hoặc xung lực

> **Trọng tâm:** Đổi vị trí là ra lệnh về hình học; tác động lực là yêu cầu mô phỏng thay đổi chuyển động trong một khoảng thời gian; xung lực là một lần thay đổi động lượng. Bài học dùng ba khối đồ chơi ảo chuyển động chậm trên mặt bàn trưng bày để phân biệt ba hợp đồng đó. Không lấy hình ảnh “đều đang trượt” làm bằng chứng rằng ba cách có cùng ý nghĩa.
>
> **Nguyên tắc cốt lõi:** Với mỗi vật thể và mỗi giai đoạn, chọn rõ bên nắm quyền điều khiển. Khi Chaos đang quyết định chuyển động của rigid body, không đồng thời ép transform mỗi Tick để đạt một quỹ đạo đã định sẵn.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân loại yêu cầu thành đặt tư thế, điều khiển chuyển động bằng lực, hoặc tạo một thay đổi tức thời bằng xung lực.
- Giải thích vì sao cùng một vị trí cuối không chứng minh cùng vận tốc, lịch sử tiếp xúc hay quyền điều khiển.
- Dựng một fixture Blueprint hoàn chỉnh với ba khối ảo, bộ trạng thái hữu hạn, reset tường minh và hồ sơ quan sát riêng cho từng ca.
- Dùng Delta Seconds đúng nơi: tích phân tốc độ khi tự đổi vị trí, nhưng không nhân thêm Delta Seconds vào lực trước khi gọi Add Force.
- Phân biệt các cờ Accel Change, Vel Change và Teleport; không xem chúng là ba tên gọi cho cùng một hành vi.
- Đọc kết quả có xét component gốc, trạng thái mô phỏng, khối lượng, số lần gọi và giai đoạn lấy mẫu; giữ NOT RUN nếu chưa chạy Unreal.

## 1. Bối cảnh: cùng nhìn thấy chuyển động, nhưng đang yêu cầu điều gì?

Một bảo tàng ảo có bàn giải thích chuyển động. Người xem nhấn nút “So sánh”, ba khối màu dịch nhẹ theo chiều X ở ba làn độc lập. Khối xanh lam đi theo quy tắc vị trí do Blueprint tính. Khối xanh lục nhận lực trong thời gian hữu hạn. Khối tím nhận một xung lực duy nhất. Khi hết khoảng tác động, hai khối mô phỏng có thể tiếp tục trôi, còn khối do Blueprint điều khiển dừng vì không còn lệnh đổi vị trí.

Sản phẩm này không cần mô phỏng vật thể ngoài đời. Các số nhỏ và cấu hình mặt bàn đơn giản chỉ giúp quan sát rõ ba hợp đồng phần mềm. Không dùng nó để thiết kế cơ cấu vật lý, suy ra độ an toàn thực hay tuyên bố độ chính xác kỹ thuật của một hệ thống ngoài trò chơi.

Ba câu hỏi cần tách riêng:

1. **Vật cần ở đâu?** Một nhãn giao diện 3D được đặt lại đúng ô, một khối mẫu được trả về vị trí ban đầu: cần quy tắc pose.
2. **Vật đang chịu tác động nào trong một khoảng thời gian?** Một khối ảo được đẩy nhẹ khi giữ nút: cần quy tắc lực có thời lượng.
3. **Sự kiện này thay đổi chuyển động một lần ra sao?** Một nút minh họa tạo một lần thay đổi vận tốc: cần quy tắc xung lực, không phải lặp sự kiện ở mọi frame.

Câu trả lời không chỉ là tên node. Cần biết node tác động lên Actor hay Primitive Component, body nào đang được mô phỏng, vector ở không gian nào, thời gian được tích lũy thế nào và quyền sở hữu chuyển động thay đổi ở đâu.

## 2. Mô hình tư duy: vị trí, vận tốc và tác động là các lớp khác nhau

### 2.1. Transform không lưu thay cho hợp đồng chuyển động

Hai khối cùng ở X=5 cm chưa chắc tương đương: một khối có thể vừa được đặt tới đó và dừng, khối kia còn vận tốc nên tiếp tục trôi. Cần biết body đang đọc, bên điều khiển, trạng thái simulation và lịch tác động. Chụp một ảnh cuối không đủ phân biệt; hồ sơ phải mang thời gian, mode và velocity có nghĩa của body dynamic.

### 2.2. Ba phép cập nhật khái niệm

Các biểu thức sau là mô hình một chiều giản lược, không phải mã tái hiện nội bộ Chaos:

```text
Điều khiển vị trí:
    x_next = x_current + speed * dt

Lực, bỏ qua các tác động khác:
    a = force / mass
    velocity_next ≈ velocity_current + a * dt
    position được solver tích phân từ chuyển động

Xung lực, bỏ qua các tác động khác:
    delta_velocity = impulse / mass
    velocity_after = velocity_before + delta_velocity
    sau đó solver tiếp tục cập nhật vị trí
```

Ở dòng đầu, chương trình trực tiếp chọn vị trí kế tiếp. Ở hai dòng sau, chương trình cung cấp đầu vào cho mô phỏng. Va chạm, damping, ràng buộc và lịch cập nhật có thể ảnh hưởng trạng thái quan sát. Không được dùng công thức giản lược để thay cho dữ liệu chạy thực tế của một cảnh có tiếp xúc.

Với bài học trên bàn, chuyển động chỉ diễn ra nhẹ theo X. Khối không được thả rơi; trục Z và quay được khóa. Mặt bàn nhìn thấy chỉ là đồ họa nền, không tham gia collision của phép so sánh cơ bản. Nhờ đó, một khác biệt ở làn lực không bị lẫn ngay với ma sát mặt bàn. Đây là quyết định thiết kế fixture, không phải lời khuyên bỏ collision trong một sản phẩm hoàn chỉnh.

### 2.3. Cùng thay đổi vận tốc không có nghĩa cùng vị trí

Lực trải tác động theo thời gian nên khối tăng tốc dần; xung lực ở đầu khoảng quan sát cho khối vận tốc mới từ đầu. Trong mô hình không damping, lực tạo gia tốc a suốt T cho thay đổi vận tốc aT. Một xung lực có thể tạo cùng bước vận tốc nhưng lịch sử vị trí vẫn khác. Không kết luận node lực sai chỉ vì đi ít hơn node xung; phải so đúng đại lượng mà ca hứa hẹn.

### 2.4. Khối lượng và hai cờ bỏ qua ảnh hưởng khối lượng

Trong chế độ thông thường, cùng lực hoặc cùng xung lực không đảm bảo cùng đáp ứng khi khối lượng khác nhau. Hai cờ của Primitive Component thay đổi cách diễn giải vector:

| Lệnh | Cờ tắt | Cờ bật |
|---|---|---|
| Add Force | Vector là lực, khối lượng tham gia đáp ứng | Accel Change: vector được diễn giải theo gia tốc, khối lượng không làm thay đổi gia tốc đó |
| Add Impulse | Vector là xung lực, khối lượng tham gia đáp ứng | Vel Change: vector là thay đổi vận tốc, khối lượng không làm thay đổi bước vận tốc đó |

Đây là hợp đồng API, không phải mẹo để làm mọi vật “nặng như nhau”. Đặt tên dữ liệu theo đúng ý nghĩa. Một trường ForceValue nhưng đôi khi chứa gia tốc làm người đọc rất khó kiểm tra graph. Trong fixture bên dưới, ta dùng tên VectorMagnitude và ghi rõ Interpretation cho từng ca, thay vì âm thầm đổi nghĩa của cùng một ô. Ý nghĩa hai cờ được đối chiếu từ [AddForce](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/AddForce?application_version=5.5) và [AddImpulse](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/AddImpulse?application_version=5.5).

## 3. Chọn đường điều khiển và hiểu giới hạn của node

### 3.1. Sweep kiểm tra hình học, không biến thành lực

Set Actor Location với Sweep có thể dừng trước tọa độ yêu cầu vì blocking collision; nó không tìm một lực để đạt tọa độ ấy. Root được sweep, không phải mọi component con đều được sweep độc lập. Fixture chọn Body làm root và đọc Sweep Hit Result. Blocker xuất hiện ngoài cấu hình chuẩn làm ca nền không còn hợp lệ, không phải lý do tự tắt Sweep. Xem [Set Actor Location](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/K2_SetActorLocation?application_version=5.5).

### 3.2. Reset là thủ tục riêng, không phải điều khiển thường

Teleport không tự có nghĩa xóa velocity. Reset của bài xử lý chuyển động cũ tường minh, rồi trả pose. Việc đặt velocity về zero chỉ thuộc reset/dừng đặc quyền; đưa setter vào mọi Tick sẽ tạo bộ điều khiển khác và che đáp ứng với lực.

Với single body, bật simulation có thể làm component tách khỏi attachment; tắt không tự reattach. Vì thế bài chỉ dùng Body root độc lập, không hứa phục hồi cây attachment. Khi chuyển sang cấu trúc khác, cần hợp đồng gắn/tháo riêng. Các giới hạn được đối chiếu từ [SetSimulatePhysics](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetSimulatePhysics?application_version=5.5) và lưu ý thận trọng của [SetPhysicsLinearVelocity](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetPhysicsLinearVelocity?application_version=5.5).

### 3.3. Sơ đồ quyết định trước khi viết graph

```mermaid
flowchart TD
    A[Nhận yêu cầu chuyển động] --> B{Cần pose chính xác hay đáp ứng mô phỏng}
    B -->|Pose| C[Chọn chủ sở hữu transform]
    C --> D[Kiểm tra root và collision]
    D --> E[Đặt pose hoặc tích phân tốc độ]
    E --> F[Đọc vị trí thực và kết quả sweep]
    B -->|Đáp ứng mô phỏng| G[Kiểm tra Body đang simulate]
    G --> H{Tác động có thời lượng}
    H -->|Có| I[Add Force trong cửa sổ hữu hạn]
    H -->|Sự kiện một lần| J[Add Impulse một lần]
    I --> K[Ghi cờ và khối lượng]
    J --> K
    K --> L[Lấy mẫu từ chính Body]
    F --> M[So với hợp đồng từng ca]
    L --> M
    M --> N{Đã có bằng chứng chạy}
    N -->|Chưa| O[Giữ NOT RUN]
    N -->|Có| P[Ghi PASS FAIL hoặc sai khác]
```

Sơ đồ không chọn node dựa trên màu vật thể hay tên nút UI. Nó bắt đầu từ câu hỏi ai được quyết định trạng thái và điều gì phải được chứng minh.

## 4. Sản phẩm mẫu: ba làn chuyển động trên bàn trưng bày ảo

### 4.1. Đầu vào, đầu ra và những gì sản phẩm không hứa hẹn

Tên fixture là Tabletop Motion Board. Nó gồm một loại Blueprint khối, một controller chạy trước physics và một readout lấy mẫu sau physics. Người dùng chỉ cần chọn một cấu hình, nhấn Space để chạy một lượt, đọc bảng rồi nhấn R để reset.

**Đầu vào:** ba reference duy nhất tới khối T, F, I; vị trí chuẩn; khối lượng 1 hoặc 2 kg; cờ phụ thuộc khối lượng; cửa sổ tác động 0.5 giây; cửa sổ quan sát tối thiểu 1 giây game time; bước frame hợp lệ lớn hơn 0 và không quá 0.05 giây.

**Đầu ra:** hàng mẫu chứa RunId, StepId, Mode, AppliedSeconds, ElapsedAfterStep, trạng thái simulation, khối lượng thực đọc được, vị trí tương đối so với vị trí đầu và velocity cho hai làn dynamic. Một hàng cuối đánh dấu Terminal. Bảng nghiệm thu chỉ được điền sau khi có dữ liệu ấy.

**Không hứa hẹn:** hai lần chạy khác frame rate sẽ trùng bit; số đo bằng đúng công thức liên tục; mọi loại body đều được hỗ trợ; có kết quả hiệu năng; chuyển động này dùng được cho multiplayer. Fixture không có networking và không đẩy trạng thái lên server.

### 4.2. Danh sách asset và cấu trúc component

Tạo các asset riêng trong một thư mục bài thực hành:

| Asset | Loại | Trách nhiệm |
|---|---|---|
| E_MotionMode | Blueprint Enum | Transform, Force, Impulse |
| E_MotionStage | Blueprint Enum | Idle, Running, Finishing, Complete, Fault |
| E_MotionCommand | Blueprint Enum | None, Run, Reset |
| S_MotionSample | Blueprint Struct | Một hàng quan sát sau physics |
| BP_TabletopBlock | Actor Blueprint | Một Body root cùng các hàm thao tác rõ quyền |
| BP_MotionBoard | Actor Blueprint | Nhận input, preflight, reset, phát lệnh hữu hạn |
| BP_MotionReadout | Actor Blueprint | Lấy mẫu Post Physics và xác nhận mẫu cuối |
| L_TabletopMotion | Level | Bàn đồ họa, ba khối và hai bộ điều phối |

BP_TabletopBlock có một Static Mesh Component tên Body và dùng Body làm root. Xóa DefaultSceneRoot bằng cách thay root bằng Body trong editor. Chọn Engine BasicShapes Cube. Dùng scale đồng đều 0.2 để khối chuẩn có cạnh 20 cm. Không có mesh con mô phỏng, không có attachment, không có Timeline hay Movement Component.

Trong Details của Body:

- Mobility = Movable.
- Simulate Physics = false ở trạng thái biên soạn ban đầu.
- Enable Gravity = false.
- Linear Damping = 0, Angular Damping = 0 cho fixture cơ bản.
- Collision Enabled = Query and Physics; dùng collision đơn giản hợp lệ của cube.
- Khóa Position Z và khóa cả ba trục quay, để hai trục mặt bàn còn có thể chuyển động.
- Không đặt velocity trong Construction Script.
- Không bật simulation ở Construction Script.
- Không thêm một Event Tick khác trong khối.

Các trục khóa dùng hệ trục world của cấu hình chuẩn. Giữ actor rotation bằng zero, không xoay toàn fixture để “trang trí”. Nếu cần một bàn xoay, phải sửa hợp đồng hướng, vị trí và ràng buộc; không chỉ xoay mesh rồi mong mọi vector X vẫn là hướng cục bộ của bàn.

Đặt ba instance:

```text
Block_T: Location (0, -80, 10), Rotation (0, 0, 0), Scale (0.2, 0.2, 0.2)
Block_F: Location (0,   0, 10), Rotation (0, 0, 0), Scale (0.2, 0.2, 0.2)
Block_I: Location (0,  80, 10), Rotation (0, 0, 0), Scale (0.2, 0.2, 0.2)
```

Mặt bàn đồ họa có mặt trên ở Z = 0, đủ rộng để chứa đoạn X từ -30 tới 50 và cả ba làn. Đặt NoCollision cho mặt bàn. Có thể dùng màu nhạt hoặc đường kẻ để người xem thấy độ dịch nhỏ; không tạo ma sát giả rồi coi đó là dữ liệu vật lý. Camera tĩnh nhìn chéo xuống bàn, không tham gia công thức.

Trong BP_MotionBoard đặt Tick Group = Pre Physics, Tick Interval = 0. Trong BP_MotionReadout đặt Tick Group = Post Physics, Tick Interval = 0. Readout có reference Board được gán tường minh trong level. Board có reference Readout và ba reference khối; kiểm tra đối xứng reference trong preflight, không tìm Actor đầu tiên bằng Get All Actors Of Class.

Việc tách hai nhóm Tick là có chủ đích: phát lệnh trước mô phỏng, lấy mẫu sau mô phỏng. Tài liệu [Actor Ticking](https://dev.epicgames.com/documentation/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.5) giải thích thứ tự các nhóm và lý do dữ liệu ở Pre Physics chưa phải kết quả của frame đang phát lệnh.

### 4.3. Các biến cần tạo trong Board

| Biến | Kiểu | Giá trị hoặc quy tắc |
|---|---|---|
| BlockT, BlockF, BlockI | BP_TabletopBlock reference | Ba instance khác nhau, bắt buộc |
| Readout | BP_MotionReadout reference | Một instance, bắt buộc |
| Stage | E_MotionStage | Idle khi setup hợp lệ |
| PendingCommand | E_MotionCommand | None khi không có yêu cầu |
| RunId | Integer | Bắt đầu 0, tăng đúng một khi chấp nhận Run |
| StepId | Integer | Reset 0 ở đầu lượt, tăng theo bước phát lệnh |
| Elapsed | Float | Thời gian game đã lập lịch trong lượt |
| ActiveDuration | Float | 0.5, không sửa trong khi Running |
| ObserveDuration | Float | 1.0, phải lớn hơn ActiveDuration |
| TransformSpeed | Float | 10 cm/s |
| ForceMagnitude | Float | 20 theo quy ước vector vật lý của fixture |
| ImpulseMagnitude | Float | 10 theo quy ước vector vật lý của fixture |
| RequestedMassKg | Float | Chỉ 1 hoặc 2 |
| MassIndependent | Boolean | false ở ca nền |
| ImpulseSent | Boolean | false sau Prepare |
| ForceExposure | Float | Tổng thời lượng lực đã lập lịch |
| SampleReady | Boolean | false cho đến khi một bước được lập lịch |
| TerminalRequested | Boolean | true khi bước vừa qua chạm mốc quan sát |
| TerminalCaptured | Boolean | Chỉ Readout được xác nhận |
| LastDt, LastActiveDt | Float | Dữ kiện của bước vừa phát |
| LastSweepBlocked | Boolean | Tổng hợp hit của làn T |
| StartT, StartF, StartI | Transform | Chụp một lần khi setup ở trạng thái chưa chạy |

Dùng raw float nhất quán trong công thức Blueprint; không suy đơn vị chỉ từ nhãn hiển thị của ô Details. Trong bài, tọa độ là cm, thời gian là giây và vận tốc so sánh là cm/s. Lực nền được đặt theo hệ kg–cm–s để mô hình tay cho khối 1 kg có gia tốc 20 cm/s²; xung lực nền tạo bước vận tốc lý tưởng 10 cm/s. Nếu công cụ hiển thị đơn vị khác, quy đổi tường minh trước khi đối chiếu, không đổi âm thầm số trong bảng.

Tài liệu [Units of Measurement](https://dev.epicgames.com/documentation/unreal-engine/units-of-measurement-in-unreal-engine?application_version=5.5) cho biết Unreal có nhiều cách hiển thị đại lượng. Điều đó không cho phép thay đổi ý nghĩa một vector thuần số trong graph theo cảm tính. Hồ sơ phải ghi cả nhãn đơn vị của bài và cấu hình engine dùng khi đo.

### 4.4. Struct S_MotionSample

Tạo các field sau; tách dữ liệu quan sát khỏi verdict:

```text
RunId: Integer
StepId: Integer
Mode: E_MotionMode
ElapsedAfterStep: Float
FrameDt: Float
ActiveDt: Float
ForceExposure: Float
MassKg: Float
MassIndependent: Boolean
Simulating: Boolean
DeltaLocation: Vector
PhysicsVelocity: Vector
PhysicsVelocityMeaningful: Boolean
SweepBlocked: Boolean
Terminal: Boolean
Verdict: String
```

Verdict mặc định là OBSERVED, không phải PASS. Với làn Transform, PhysicsVelocityMeaningful = false và không dùng getter velocity để chứng minh vận tốc thiết kế. Hãy tính độ dời và xem lệnh đã phát; engine có thể biểu diễn chuyển động kinematic theo cách không phục vụ phép so sánh này. Với Force và Impulse, PhysicsVelocityMeaningful = true sau khi xác minh Body đang simulate.

Giới hạn hồ sơ trong một lượt: tối đa 900 bước, mỗi bước ba hàng. Nếu vượt giới hạn trước Terminal thì Fault với lý do SAMPLE_LIMIT. Đây là ngưỡng ngăn ghi không giới hạn trong bài học, không phải đánh giá hiệu năng của engine.

### 4.5. Vì sao chọn thiết kế này?

| Quyết định | Lý do | Giới hạn |
|---|---|---|
| Body làm root duy nhất | Pose và body được đo không tách nhau | Chỉ single body |
| Ba làn độc lập, bàn không collision | Không lẫn đáp ứng do tiếp xúc giữa các mẫu | Không minh họa ma sát mặt bàn |
| Controller Pre Physics, readout Post Physics | Tách lệnh khỏi kết quả của cùng bước | Phải giữ RunId/StepId |
| Reset cả pose và velocity | Lượt mới có trạng thái đầu biết trước | Không dùng reset làm điều khiển thường |
| Cửa sổ lực hữu hạn, không ép pose F/I | Thấy rõ lúc tác động và lúc trôi | Không điều khiển quỹ đạo chính xác |

Đường lỗi phải dừng có lý do, không tự thay cấu hình cho kết quả đẹp. Reset, lệnh thường và lấy mẫu là ba quyền riêng; artifact giữ chúng tách biệt.

### 4.6. Cổng bàn giao của một lượt hoàn chỉnh

Người nhận artifact phải dựng được toàn bộ đường **chọn ca → chuẩn bị → phát lệnh → lấy mẫu → kết luận**, không chỉ một graph có ba node chuyển động. Dùng bảng sau để nối cấu hình mục 4 với recipe mục 5 và ma trận mục 7; đây là yêu cầu bàn giao, chưa phải kết quả thực nghiệm.

| Cổng | Đầu vào và thao tác | Đầu ra phải đối chiếu | Khi không đạt |
|---|---|---|---|
| Chuẩn bị | Chọn M01; kiểm ba root và reference; lưu pose đầu, reset rồi Prepare | Cấu hình đã audit, ba khối đúng ô, mass thực phù hợp và dynamic bắt đầu không trôi | Lưu lý do lỗi ở giai đoạn PREPARE; không phát lực hoặc nhận một lượt chạy nửa chừng |
| Phát lệnh | Nhận đúng một Run; phát bước ở Pre Physics theo thời gian hợp lệ | RunId mới, StepId tăng, CallCount sát node và ForceExposure được tích lũy | Input lặp bị REJECT; Dt sai hoặc Body mất đi tới Fault thay vì bù ngầm |
| Quan sát | Đọc ba Body ở Post Physics, giữ cặp RunId/StepId | Bộ ba row đầy đủ; terminal được chụp trước khi đóng băng | Không gán sample cũ cho lệnh mới; giữ thiếu dữ liệu thành lỗi có tên |
| Đối chiếu | Đọc E thực cùng mass/cờ và so A01–A16 | Hồ sơ nêu riêng dự đoán, quan sát và sai khác; M02–M04 có lượt độc lập | Chưa chạy giữ NOT RUN; ca bị hủy không trở thành Complete hay số đo của ca khác |

Ba lựa chọn thiết kế quan trọng có thể kiểm tra ngay trên sản phẩm: **một Body root** làm địa chỉ pose và body được đo trùng nhau; **hai nhóm Tick khác nhau** đặt lệnh và readout ở hai phía của bước mô phỏng; **mẫu cuối trước đóng băng** giữ nguyên bằng chứng dynamic thay vì lấy trạng thái đã dừng làm kết quả. Các lựa chọn ấy có giá phải trả: fixture chỉ hỗ trợ body đơn, cần mang định danh bước và phải giữ riêng trạng thái trưng bày sau Complete. Không bỏ các ranh giới này chỉ để rút ngắn graph.

Ngoại lệ điển hình là một frame quá dài giữa lượt. Khi Dt vượt 0.05 giây, lịch phát lệnh của bài không còn đúng hợp đồng. Lưu INVALID_FRAME_DT và dữ liệu đã có, dừng có kiểm soát, rồi Reset cho một RunId mới sau khi điều kiện ổn định. Không clamp thời gian và nối phần còn lại vào hồ sơ cũ; làm vậy khiến người đọc tưởng một chuỗi không liên tục là cùng một phép so.

## 5. Recipe Blueprint: từ chuẩn bị tới hết một lượt

Các đoạn dưới là pseudocode mô tả graph và tên node, không phải tệp có thể dán trực tiếp thành Blueprint. Tạo function và biến theo tên đã nêu, nối exec theo thứ tự; phép tính float/vector dùng các node toán học tương ứng. Không có vòng chờ chủ động và không dùng Delay để ước lượng physics đã hoàn thành.

### 5.1. BP_TabletopBlock — hàm RestorePose

Inputs: StartPose kiểu Transform. Output: Success Boolean và Reason String.

```text
RestorePose(StartPose)
    nếu Body không hợp lệ hoặc Body không phải RootComponent:
        Success = false, Reason = INVALID_BODY_ROOT, return

    nếu Body đang simulate:
        Body -> Set Physics Linear Velocity((0,0,0), Add To Current=false)
        Body -> Set Physics Angular Velocity In Degrees((0,0,0), Add To Current=false)

    Body -> Set Simulate Physics(false)
    Set Actor Transform(StartPose, Sweep=false, Teleport=true)
    đọc lại Actor Transform

    nếu pose không khớp StartPose trong dung sai reset:
        Success=false, Reason=RESET_POSE_MISMATCH, return

    Success=true, Reason=OK
```

Dung sai reset: vị trí 0.01 cm, góc 0.01 độ, scale 0.0001 mỗi trục; đây là ngưỡng kiểm tra fixture, không phải bảo đảm tổng quát cho mọi cảnh. Pose chuẩn không có overlap với body khác. Sweep=false ở reset được phép vì đây là thủ tục khôi phục về ô chuẩn đã kiểm tra, không phải lệnh di chuyển trong lượt.

Không có lời hứa “Teleport đã xóa velocity”. Chính các setter zero và việc thiết lập lại mode mới tạo hợp đồng reset. Nếu restore thất bại, Board phải Fault và không bắt đầu tác động.

### 5.2. BP_TabletopBlock — hàm PrepareMode

Inputs: Mode, StartPose, RequestedMassKg. Output: Success và Reason.

```text
PrepareMode(Mode, StartPose, RequestedMassKg)
    gọi RestorePose; nếu fail thì return fail

    Body -> Set Enable Gravity(false)
    Body -> Set Linear Damping(0)
    Body -> Set Angular Damping(0)
    Body -> Set Mass Override In Kg(Bone Name=None,
                                   Mass In Kg=RequestedMassKg,
                                   Override Mass=true)

    nếu Mode == Transform:
        giữ Simulate Physics=false
    ngược lại:
        Body -> Set Simulate Physics(true)
        nếu Is Simulating Physics(Body, Bone Name=None) == false:
            fail SIMULATION_NOT_READY
        Body -> Set Physics Linear Velocity((0,0,0), Add To Current=false)
        Body -> Set Physics Angular Velocity In Degrees((0,0,0), Add To Current=false)

    đọc Get Mass trên Body
    kiểm hữu hạn, >0, gần RequestedMassKg trong 0.01 kg
    xác minh gravity/damping và root đúng hợp đồng
    Success=true
```

Khóa trục là cấu hình Details của asset, không thay theo từng lượt. Trước nghiệm thu, người kiểm tra phải mở Details và ghi rõ trạng thái khóa. Blueprint recipe không giả vờ đã có một getter kiểm chứng mọi ô cấu hình. “Preflight tự động PASS” và “cấu hình asset đã được audit thủ công” là hai cột khác nhau.

Nếu đang dùng bản engine mà tên node mass hoặc angular velocity khác, tra API đúng phiên bản, ghi sai khác và điều chỉnh recipe tương ứng. Không nối nhầm một node Character Movement chỉ vì cùng có chữ Velocity.

### 5.3. Board — setup và nhận lệnh

Ở BeginPlay, Board kiểm tra reference, mode khối và pose chuẩn; lưu StartT/F/I trước khi có Run. Không ghi đè StartPose trong Reset, nếu không “vị trí đầu” của lần sau có thể trở thành vị trí đang trôi.

Board gọi Enable Input với Player Controller của người dùng trong level một người chơi. Space chỉ xếp PendingCommand=Run khi Stage là Idle hoặc Complete và PendingCommand=None. R chỉ xếp Reset khi PendingCommand=None. Không gọi Add Impulse trực tiếp từ input event; tất cả lệnh được xử lý trong Tick Pre Physics của Board.

Nếu Space được bấm khi Running, in REJECT RUN_BUSY, không tăng RunId và không sửa ImpulseSent. Nếu Space và R đến gần nhau, lệnh được xếp trước giữ quyền; lệnh sau bị từ chối với COMMAND_PENDING. Người học có thể chọn quy tắc ưu tiên khác, nhưng phải ghi rõ và kiểm thử nó.

Preflight bắt buộc:

- Ba reference khối hợp lệ, khác nhau và đều đúng class.
- Mỗi Body là root, có Static Mesh/collision đơn giản, Mobility Movable.
- Board và Readout tham chiếu đúng nhau.
- StartPose chưa bị thay bởi lượt cũ; scale đồng đều, rotation zero.
- RequestedMassKg chỉ là 1 hoặc 2; các giá trị thời gian và độ lớn hữu hạn.
- ActiveDuration = 0.5, ObserveDuration = 1.0, ObserveDuration > ActiveDuration.
- Bối cảnh chạy đúng world; không chạy điều khiển vật lý từ Construction Script.
- Không có một nguồn Tick/Timeline khác điều khiển ba khối.

Giới hạn phạm vi rất có ích: thay vì chấp nhận mọi cấu hình rồi tìm cách bù, fixture từ chối những điều kiện mà bằng chứng của nó không bao phủ.

### 5.4. Board — xử lý Run tại đầu Tick Pre Physics

Nhánh này chỉ chạy khi nhận được PendingCommand=Run ở state cho phép. Nó hoàn tất trước khi phát bước đầu của lượt:

```text
AcceptRun()
    preflight; nếu fail -> Fault với lý do cụ thể, không tăng RunId

    PrepareMode(Transform, StartT, RequestedMassKg) trên BlockT
    PrepareMode(Force, StartF, RequestedMassKg) trên BlockF
    PrepareMode(Impulse, StartI, RequestedMassKg) trên BlockI
    nếu một Prepare fail -> StopAllAndFault, không phát lực/xung

    RunId = RunId + 1
    StepId = 0
    Elapsed = 0
    ForceExposure = 0
    ImpulseSent = false
    ImpulseCallCount = 0
    ForceCallCount = 0
    TransformCallCount = 0
    AnySweepBlocked = false
    SampleReady = false
    TerminalRequested = false
    TerminalCaptured = false
    Readout -> ResetRows(RunId)
    Stage = Running
    PendingCommand = None
```

Ba biến đếm CallCount và AnySweepBlocked là các biến bổ sung trong Board, kiểu Integer/Boolean. Cập nhật chúng ở đúng node tương ứng, không tính từ số frame hoặc số mẫu. Đây là cách phân biệt “sự kiện đã phát một lần” với “một lần in log”.

Prepare có thể thay đổi trạng thái khối đầu trước khi phát hiện khối sau lỗi. Vì thế nhánh fail phải đưa cả ba về trạng thái dừng có kiểm soát. Nó không được tuyên bố lượt đã bắt đầu nửa chừng. Các row của lượt cũ không bị đổi thành kết quả của lượt lỗi mới; in lỗi setup riêng với RunId hiện hành và giai đoạn PREPARE.

### 5.5. Board — lập lịch một bước

Ở mỗi Tick Pre Physics, xử lý lệnh đang chờ trước. Nếu state trở thành Running, chạy đúng một StepMotion với Delta Seconds của Tick đó. Nếu SampleReady từ frame trước vẫn còn true, Fault với SAMPLE_NOT_CONSUMED thay vì ghi đè dữ liệu chưa được readout lấy.

```text
StepMotion(Dt)
    yêu cầu Stage == Running
    nếu Dt không hữu hạn hoặc Dt <= 0 hoặc Dt > 0.05:
        StopAllAndFault(INVALID_FRAME_DT), return
    nếu SampleReady:
        StopAllAndFault(SAMPLE_NOT_CONSUMED), return
    nếu StepId >= 900:
        StopAllAndFault(SAMPLE_LIMIT), return

    LastDt = Dt
    LastActiveDt = Clamp(ActiveDuration - Elapsed, 0, Dt)
    StepId = StepId + 1

    nếu LastActiveDt > 0:
        DesiredLocation =
            BlockT.GetActorLocation + (TransformSpeed * LastActiveDt, 0, 0)
        BlockT.SetActorLocation(DesiredLocation, Sweep=true, Teleport=false)
        TransformCallCount += 1
        LastSweepBlocked = SweepHitResult.bBlockingHit
        AnySweepBlocked = AnySweepBlocked OR LastSweepBlocked

        Duty = LastActiveDt / Dt
        AppliedForce = (ForceMagnitude * Duty, 0, 0)
        BlockF.Body.AddForce(AppliedForce, BoneName=None,
                             AccelChange=MassIndependent)
        ForceCallCount += 1
        ForceExposure += LastActiveDt
    ngược lại:
        LastSweepBlocked = false

    nếu ImpulseSent == false:
        BlockI.Body.AddImpulse((ImpulseMagnitude, 0, 0),
                               BoneName=None, VelChange=MassIndependent)
        ImpulseSent = true
        ImpulseCallCount += 1

    Elapsed = Elapsed + Dt
    TerminalRequested = (Elapsed >= ObserveDuration)
    SampleReady = true
    nếu TerminalRequested:
        Stage = Finishing
```

Body của F/I phải được kiểm tra còn hợp lệ và còn đang simulate trước khi phát lệnh. Nếu một khối bị xóa hoặc ai tắt simulation giữa lượt, gọi StopAllAndFault với BODY_LOST hoặc SIMULATION_CHANGED. Không tự bật lại rồi xem lượt vẫn cùng điều kiện ban đầu.

**Vì sao có Duty?** Frame cuối cửa sổ có thể bắt đầu ở Elapsed=0.49 và kéo dài 0.02 giây. Chỉ 0.01 giây thuộc cửa sổ tác động. Nếu phát nguyên lực cho cả frame, lịch lực sẽ kéo dài quá mốc. Ở fixture game-thread này, Duty=0.01/0.02=0.5 dùng lực trung bình cho frame cắt biên. Nó giữ tổng thời lượng lực lập lịch tương đương 0.5 giây, nhưng không tái tạo chính xác mọi chi tiết của một lực bật/tắt giữa hai physics substep. Vì vậy kết quả vị trí vẫn phải có dung sai và phải ghi cấu hình bước mô phỏng.

Duty là tỉ lệ không thứ nguyên. Nó không phải thói quen nhân Force với Delta Seconds ở mọi Tick. Ở frame nằm trọn trong cửa sổ, Duty=1 và Add Force nhận đầy đủ vector lực. Nếu ta thêm một phép nhân Dt nữa ở đó, độ lớn đầu vào đã bị thu nhỏ sai hợp đồng.

**Vì sao vẫn Tick ở nửa giây sau?** Để lấy mẫu coast mà không thêm tác động. Làn T không còn lệnh đặt vị trí, F không còn lực và I không có thêm xung lực. F/I vẫn được Chaos cập nhật. Trong fixture không damping, không contact và không tác động khác, chúng có thể tiếp tục trôi. Không gọi Set Physics Linear Velocity về zero chỉ vì cửa sổ tác động đã kết thúc.

**Vì sao không clamp Dt rồi giả là dữ liệu thật?** Nếu frame mất 0.2 giây nhưng chương trình giả dùng 0.05, đồng hồ tác động và physics có thể không còn cùng nghĩa. Fixture từ chối lượt có Dt ngoài hợp đồng. Người dùng có thể chạy lại sau khi giải quyết gián đoạn; không được đổi nhãn thời gian để giấu frame dài.

### 5.6. Readout — lấy mẫu sau physics

BP_MotionReadout không phát lực, không reset và không đặt transform. Ở Tick Post Physics:

```text
nếu Board không hợp lệ:
    dừng ghi và báo READOUT_BOARD_MISSING
nếu Board.SampleReady == false:
    return
nếu RunId/StepId đã được ghi:
    báo DUPLICATE_SAMPLE, yêu cầu Board Fault
    return
nếu một Body cần đọc không hợp lệ:
    yêu cầu Board Fault(SAMPLE_BODY_LOST)
    return

với Mode trong [Transform, Force, Impulse]:
    tạo S_MotionSample
    copy dữ kiện RunId/StepId/LastDt/LastActiveDt/Elapsed từ Board
    DeltaLocation = Body.GetWorldLocation - StartLocation của chính làn đó
    Simulating = IsSimulatingPhysics(Body)
    MassKg = Body.GetMass
    nếu Mode == Transform:
        PhysicsVelocityMeaningful = false
        PhysicsVelocity = (0,0,0) chỉ là giá trị lưu trống có cờ đi kèm
    ngược lại:
        PhysicsVelocityMeaningful = true
        PhysicsVelocity = Body.GetPhysicsLinearVelocity(BoneName=None)
    Terminal = Board.TerminalRequested
    Verdict = OBSERVED
    append row

ghi LastCapturedRunId/StepId
Board.SampleReady = false
nếu Terminal:
    Board.TerminalCaptured = true
```

Nếu phát hiện một số không hữu hạn, không append ba hàng nửa vời. Có thể dựng ba row tạm, kiểm tra hết rồi append cùng lúc. Khi dữ liệu không hợp lệ, Fault với SAMPLE_NON_FINITE. Board phải biết readout chưa có một bộ ba hoàn chỉnh.

Ghi một header khi bắt đầu Run và một bộ ba terminal ra Output Log bằng Print String với Print to Log bật. Mảng Samples giữ tất cả các bước để người học kiểm tra trong debugger; không in hàng ngàn dòng lên màn hình mỗi giây. Có thể bổ sung nút in mảng sau khi Complete, nhưng nút này chỉ đọc dữ liệu đã chụp và không phát lại chuyển động.

Ví dụ định dạng, không phải log đã chạy:

```text
MOTION_HEADER run=... engine=... massRequest=... independent=...
MOTION_SAMPLE run=... step=... mode=...
    elapsed=... dt=... activeDt=... forceExposure=...
    sim=... mass=... dx=... dy=... dz=...
    velocityValid=... vx=... vy=... vz=...
    impulseCalls=... forceCalls=... transformCalls=...
    sweepBlocked=... terminal=... verdict=OBSERVED
```

Không điền số dự đoán vào dấu ba chấm rồi phát hành như log quan sát. Mẫu này chỉ chỉ ra các cột cần thu. Một ảnh có khối đang lệch không thay cho các giá trị và cấu hình đi kèm.

### 5.7. Finishing, Complete và Fault

Tick Pre Physics kế tiếp sau bước terminal xử lý Finishing:

```text
nếu TerminalCaptured == false hoặc SampleReady == true:
    StopAllAndFault(TERMINAL_SAMPLE_MISSING)
ngược lại:
    trên các Body đang simulate:
        zero linear velocity
        zero angular velocity
        Set Simulate Physics(false)
    Stage = Complete
    không sửa các row terminal đã lưu
```

Như vậy ảnh sau Complete là ảnh trưng bày đã đóng băng, còn mẫu terminal là trạng thái dynamic được lấy trước khi đóng băng. Không đọc lại Simulating=false sau đó rồi sửa hàng terminal thành false. Mọi số đo phải mang thời điểm của chính nó.

StopAllAndFault chỉ dừng và ghi lý do. Với từng Body còn hợp lệ, zero velocity nếu đang simulate rồi tắt simulation. Nó đặt Stage=Fault, PendingCommand=None, SampleReady=false và TerminalRequested=false. Nó không gán PASS, không tăng CallCount và không xóa bằng chứng lỗi. R cho phép gọi RestorePose của cả ba, xóa trạng thái lượt và trở về Idle nếu reset thành công.

Reset trong khi Running là một yêu cầu hủy lượt. Ghi CANCELLED_BY_RESET, dừng ba khối, restore và xóa bộ đệm quan sát của lượt bị hủy sau khi đã lưu thông báo hủy. Không xem lượt hủy là Complete và không dùng nó cho bảng so sánh định lượng.

### 5.8. Toàn bộ vòng đời ở mức kiểm tra được

```text
BeginPlay
    -> kiểm reference
    -> chụp ba StartPose một lần
    -> audit cấu hình
    -> Idle

Space
    -> xếp Run
Tick Pre Physics
    -> AcceptRun
    -> StepMotion hữu hạn
Tick Post Physics
    -> chụp bộ ba row theo StepId
...
Tick Pre Physics chạm mốc quan sát
    -> Stage Finishing, yêu cầu mẫu cuối
Tick Post Physics
    -> lưu ba row Terminal, xác nhận TerminalCaptured
Tick Pre Physics kế tiếp
    -> đóng băng sau khi mẫu cuối đã có
    -> Complete
R
    -> reset về StartPose đã lưu, trở về Idle
```

Đường này có đủ đầu vào, thao tác, đầu ra và cổng ngoại lệ. Người học không phải tự đoán một Delay bao lâu là “physics xong”, một frame nào được tính là lượt đầu hay cái gì xóa xung lực lặp.

## 6. Đọc dữ liệu: tiên đoán có điều kiện, không đánh đồng với quan sát

### 6.1. Bảng tay cho ca nền

Đặt mass=1 kg, MassIndependent=false, các giả định fixture giữ nguyên. Xét mô hình liên tục lý tưởng với vận tốc đầu zero, không damping và không tiếp xúc. Tại T=0.5 giây:

| Làn | Vị trí tương đối lý tưởng | Vận tốc lý tưởng | Lệnh sau T |
|---|---:|---:|---|
| Transform | X=5 cm | Tốc độ do lệnh thiết kế 10 cm/s trong cửa sổ | Không còn đổi vị trí |
| Force | X=2.5 cm | 10 cm/s | Ngừng thêm lực, cho phép trôi |
| Impulse | X=5 cm | 10 cm/s | Không thêm xung lực nữa |

Ở làn Transform, “10 cm/s” là tốc độ thiết kế khi tích phân, không phải lời khẳng định getter vận tốc vật lý sẽ cho số ấy. Sau cửa sổ, vị trí của làn này được giữ do không còn lệnh dịch.

Tại thời gian terminal E do hồ sơ ghi lại, với E từ 1.0 tới dưới 1.05 giây ở cấu hình hợp lệ:

```text
Dự đoán mô hình liên tục:
    X_T(E) = 5
    X_F(E) = 2.5 + 10 * (E - 0.5)
    X_I(E) = 10 * E
    V_F(E) = V_I(E) = 10

Ví dụ chỉ để tính tay khi E đúng 1.0:
    X_T = 5 cm
    X_F = 7.5 cm
    X_I = 10 cm
```

Không ép E=1.0 khi frame thực vượt mốc một chút. Quan trọng hơn, lực trung bình ở frame cắt biên, cách solver tích phân và số bước mô phỏng có thể làm số đo lệch khỏi mô hình liên tục. Tính tay là một oracle gần đúng có giả định, không phải log chuẩn để chép.

### 6.2. Khối lượng 2 kg và ca bỏ qua khối lượng

Với hai làn dynamic cùng chuyển từ 1 kg sang 2 kg, vẫn vector Force=20 và Impulse=10, hai cờ đều false, mô hình lý tưởng cho bước vận tốc cuối còn một nửa. Làn Transform không tự đổi quãng đường vì graph vị trí không đọc mass. Điều này phân biệt một quy tắc hình học với một quy tắc dựa vào đáp ứng động lực học.

Nếu bật MassIndependent thì cùng boolean được nối vào Accel Change ở F và Vel Change ở I. Phải ghi hai Interpretation khác nhau: một là gia tốc, một là thay đổi vận tốc. Ở các giá trị của fixture, so 1 kg với 2 kg không còn dự đoán khác nhau do riêng khối lượng. Không vì vậy kết luận hai API có cùng ngữ nghĩa.

Để tránh lẫn biến, chạy bốn lượt độc lập:

| CaseId | RequestedMassKg | MassIndependent | Câu hỏi |
|---|---:|---|---|
| M01 | 1 | false | Phân biệt ba dạng lịch chuyển động |
| M02 | 2 | false | Cùng vector có đáp ứng phụ thuộc mass không |
| M03 | 1 | true | Diễn giải vector khi hai cờ bật |
| M04 | 2 | true | Đổi riêng mass còn làm thay đổi đáp ứng do mass không |

Mỗi lượt phải Reset, kiểm velocity đầu và lưu RunId riêng. Không lấy X cuối M01 làm X đầu M02. Không thay mass giữa Running rồi gọi đó là cùng ca.

## 7. Ma trận nghiệm thu và hồ sơ bàn giao

### 7.1. Tách kiểm tra cấu trúc khỏi kiểm tra chạy

Artifact của bài là thiết kế và recipe có thể dựng trong editor. Nội dung này chưa phải bằng chứng đã compile Blueprint hoặc chạy Play In Editor. Trong một hồ sơ mới, tất cả hàng runtime bắt đầu bằng NOT RUN.

| ID | Điều kiện kiểm tra | Bằng chứng cần giữ | Quy tắc kết luận |
|---|---|---|---|
| A01 | Cả ba Body là root duy nhất, scale chuẩn | Ảnh hierarchy và Details | PASS khi đúng cả ba; thiếu một thì chưa đủ |
| A02 | Reference Board/Readout/khối không lẫn và không trùng | Ảnh instance reference, preflight | PASS khi cả kiểm tra tĩnh và preflight hợp lệ |
| A03 | Vùng chuẩn không có blocker/contact ngoài hợp đồng | Ảnh level và cấu hình collision | FAIL nếu đã thêm đối tượng tác động vào làn nhưng không đổi CaseId |
| A04 | Reset trả đủ pose và zero chuyển động | Log reset, vị trí đầu và velocity đầu của F/I | FAIL nếu chỉ đúng vị trí nhưng velocity còn đáng kể |
| A05 | Làn T nhận lệnh vị trí, không simulate trong lượt | Row cùng RunId/StepId và graph nhánh T | PASS khi simulation=false và không có nguồn điều khiển thứ hai |
| A06 | Làn F không bị ghi transform trong Running | Graph, CallCount và row simulation | FAIL nếu pose bị Timeline hoặc graph khác ép |
| A07 | Làn I nhận đúng một Add Impulse mỗi Run | ImpulseCallCount=1, graph event một lần | FAIL nếu mỗi frame tăng một |
| A08 | Tổng ForceExposure đạt 0.5 giây lập lịch | Header, tích lũy và terminal | Dung sai float 0.0001 giây; không đồng nhất với độ chính xác solver |
| A09 | Mẫu cuối lấy Post Physics trước đóng băng | Tick Group, StepId, TerminalCaptured | FAIL nếu mẫu được đọc trước lệnh hoặc sau đóng băng rồi gắn nhãn cũ |
| A10 | M01 thể hiện đúng ba hợp đồng | Hồ sơ vị trí, velocity và số lần gọi | Dùng mô hình có điều kiện, không chỉ một ảnh cuối |
| A11 | M02 thay riêng mass sau reset | Hai header M01/M02, GetMass thực | Không dùng số RequestedMass thay cho mass đọc được |
| A12 | M03/M04 ghi đúng ý nghĩa hai cờ | Header và Interpretation riêng F/I | FAIL nếu đổi nghĩa vector mà không ghi |
| A13 | Space khi Running không phát lại xung | REJECT RUN_BUSY và CallCount | PASS khi RunId/ImpulseCallCount không đổi do lệnh bị từ chối |
| A14 | R trong lượt hủy rõ ràng | CANCELLED_BY_RESET và reset readback | Không đánh Complete cho lượt bị hủy |
| A15 | Body mất hoặc đổi simulation được xử lý | Lý do Fault, trạng thái dừng | Không tiếp tục xuất hàng hợp lệ cho một lượt đã mất điều kiện |
| A16 | Không có tuyên bố chạy khi thiếu dữ liệu | Bảng verdict, log và tệp bàn giao | NOT RUN nếu chưa có bằng chứng runtime |

Đối với việc so số đo với mô hình liên tục M01, có thể bắt đầu bằng ngưỡng chênh vị trí 0.75 cm và chênh Vx 1 cm/s cho các điều kiện fixture đã nêu. Đây là **ngưỡng nghiệm thu bài thực hành tự đặt**, không phải thông số bảo đảm của Chaos. Ghi giá trị thực, E thực và cấu hình trước khi tính chênh. Nếu vượt ngưỡng, ghi FAIL với sai khác và điều tra; không tăng dung sai sau khi xem kết quả chỉ để đổi bảng sang xanh.

Hai làn dynamic phải có độ lệch Y/Z nhỏ theo ràng buộc chuẩn. Đặt ngưỡng quan sát 0.1 cm cho fixture. Nếu vượt, kiểm khóa trục, hướng vector và actor rotation trước khi kết luận lỗi tích phân. Với T, AnySweepBlocked=true làm ca nền không hợp lệ; không lấy vị trí dừng sớm so với oracle “không có blocker”.

### 7.2. Hồ sơ bàn giao

Giữ engine/platform/cấu hình physics, ảnh root và Details, graph các hàm, header/terminal rows M01–M04, cùng A01–A16 có ghi sai khác. Nếu một lượt lỗi, giữ bộ đệm quan sát trước lỗi. Artifact chưa chạy không được biến thành nghiệm thu runtime chỉ vì graph và phép tính trông hợp lý.

## 8. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể có và hệ quả | Cách sửa trong phạm vi bài |
|---|---|---|
| Ở frame rate cao, làn T đi xa hơn | Cộng một số cm cố định mỗi Tick khiến tốc độ phụ thuộc số frame | Dùng TransformSpeed * LastActiveDt; ghi thời gian và tổng độ dời |
| Làn F gần như không đi hoặc thay đổi mạnh theo frame rate | Nhân Force với Dt trước Add Force làm độ lớn đầu vào bị phụ thuộc frame time, không còn là lực đã khai báo | Bỏ phép nhân Dt thông thường; xem vector ngay trước node, chỉ giữ Duty có giải thích ở frame cắt biên |
| Làn I càng chạy càng tăng tốc | Add Impulse ở Tick không có guard hoặc guard bị reset, khiến một sự kiện biến thành nhiều tác động | Dùng ImpulseSent theo RunId; đặt bộ đếm sát node và xác minh ImpulseCallCount=1 tới terminal |
| Vật trở về ô rồi tiếp tục trôi | Reset chỉ đặt pose, velocity cũ còn lại khiến lượt mới không cùng điều kiện đầu | Zero velocity có chủ đích trong reset; đọc lại pose và velocity trước Run, không thêm setter vào Running |
| Mesh đi nhưng Actor/root khác không đi | Mesh con tự mô phỏng nhưng report đọc root khác, nên vị trí ghi không đại diện body đang đáp ứng | Dùng Body làm root của fixture; đối chiếu hierarchy với target getter, không suy từ root rỗng |
| Thấy rung hoặc không rõ lực có tác dụng | Hai đường cùng ghi transform và physics làm một kết quả bị hai bên sửa, không tách được đáp ứng do lực | Tắt Timeline/SetActorLocation ở F/I trong Running; audit nguồn ghi và giữ một chủ sở hữu |
| Tăng mass nhưng đáp ứng không đổi | Cờ mass-independent bật hoặc mass thực chưa thay; chỉ nhìn hình dễ kết luận sai về API | Đọc Accel Change/Vel Change và GetMass trong cùng header; so M01–M02 rồi M03–M04, không chỉ RequestedMass |
| Set Actor Location Sweep vẫn có mesh con xuyên | Hiểu nhầm root sweep kiểm mọi component khiến người viết nhận một kiểm tra hình học chưa bao phủ hệ con | Thu hẹp fixture còn một Body root; audit target collision, không gán bảo đảm cho hệ nhiều component |
| Kết quả gần lệch đúng một frame | Lấy sample trước physics rồi gắn vào lệnh mới làm dữ liệu quá khứ bị trình bày như đáp ứng hiện tại | Dùng readout Post Physics; đối chiếu RunId/StepId và chỉ đánh dấu SampleReady cho bước đã lập lịch |
| Đã ngừng lực nhưng khối còn trôi | Nhầm ngừng tác động với xóa vận tốc khiến người viết sửa mất chính chuyển động cần quan sát | Giữ coast và đọc velocity; chỉ dừng đặc quyền sau terminal hoặc khi Fault, không zero tại mốc 0.5 giây |
| Bấm Run lần hai làm sai bảng | Thiếu reset hoặc input phát xung trực tiếp làm dữ liệu hai lượt lẫn nhau và CallCount mất nghĩa | Queue command, từ chối RUN_BUSY; Prepare lại ba khối và tăng RunId đúng một lần khi nhận lượt mới |
| Bảng ghi PASS khi chưa có số đo | Chép oracle vào chỗ log biến giả định thành bằng chứng, nên không phát hiện được sai graph hay cấu hình | Đặt NOT RUN cho ca chưa chạy; tách dự đoán, quan sát, verdict và ghi sai khác theo từng hàng A01–A16 |

Mỗi hàng chỉ là hướng điều tra, không phải chẩn đoán chắc chắn từ một biểu hiện. Chẳng hạn “không đi” còn có thể do Body không simulate, giá trị quá nhỏ để nhìn rõ, UI chưa đưa focus cho viewport hoặc lệnh bị reject. Đọc header và trạng thái trước, không đổi đồng thời nhiều biến.

## 9. Bài thực hành

Mỗi đề bên dưới là một ca riêng bắt đầu từ fixture chuẩn. Không cộng dồn các thay đổi của đề trước vào đề sau. Viết câu trả lời hoặc bảng dự đoán trước khi mở đáp án; các câu hỏi có thể giải bằng lập luận và pseudocode, còn phần chạy phải ghi NOT RUN nếu chưa thực hiện.

### Bài 1 — Hai khối cùng ở một vị trí

Tại thời điểm quan sát, một khối do transform điều khiển và một khối dynamic đều có DeltaLocation.X=5 cm. Người viết báo cáo kết luận chúng tương đương và xóa các cột simulation/velocity. Nêu ít nhất ba dữ kiện còn thiếu, một tình huống cụ thể có thể làm hai khối khác nhau sau thời điểm đó và cách sửa báo cáo.

Đầu ra cần nộp: một bảng “đã biết / còn thiếu”, một diễn biến tiếp theo có điều kiện và câu kết luận báo cáo đã sửa. Không tự bịa velocity cho khối chưa có dữ liệu.

### Bài 2 — Frame cắt mốc

Một bước bắt đầu ở Elapsed=0.49 s, Dt=0.02 s. ActiveDuration=0.5 s, TransformSpeed=10, ForceMagnitude=20. Tính LastActiveDt, Duty, độ dời được yêu cầu cho T và vector lực phát cho F trong bước ấy. Giải thích vì sao không nhân vector lực vừa tính với Dt lần nữa. Không giả định đã quan sát được chính xác vị trí sau solver.

Đầu ra cần nộp: bốn giá trị tính được kèm đơn vị hoặc ý nghĩa vector, rồi tách một câu về lịch phát lệnh khỏi một câu về giới hạn dự đoán solver.

### Bài 3 — Hai lần nhấn nút

Từ Idle, người dùng nhấn Space để bắt đầu một Run; khi Run đã ở Running nhưng chưa hết mốc 0.5 s, họ nhấn Space lần thứ hai. Đội UI muốn phát Add Impulse ở mỗi key event để “chắc chắn lệnh tới nơi”. Viết quy tắc nhận/từ chối phù hợp fixture; nêu RunId, ImpulseSent và ImpulseCallCount phải thể hiện gì. Chỉ rõ vì sao Print String hiện một lần không tự chứng minh API được gọi một lần.

Đầu ra cần nộp: bảng hai sự kiện nhận/từ chối, quy tắc ba biến trạng thái và vị trí đặt bộ đếm. Cả hai lần bấm thuộc cùng một lượt đang xét, không giả định có Reset ở giữa.

### Bài 4 — Thay khối lượng

Chạy M01 với 1 kg rồi M02 với 2 kg; hai cờ đều false và dữ kiện khác không thay. Dự đoán quan hệ vận tốc cuối của hai làn dynamic theo mô hình giản lược. Sau đó xét hai cờ đều true. Nêu cột nào cần đọc để phân biệt “mass đã đổi nhưng cờ làm bỏ qua mass” với “mass chưa hề đổi”.

Đầu ra cần nộp: hai cặp so sánh M01–M02 và M03–M04, điều kiện để kết luận cùng cột dữ liệu chứng minh điều kiện ấy. Đây là bốn lượt độc lập, không đổi cờ giữa Running.

### Bài 5 — Đọc sample sai thời điểm

Một lập trình viên gộp Readout vào đầu Tick Pre Physics của Board. Họ đọc velocity, gọi Add Impulse rồi in sample vừa đọc với StepId mới. Mẫu đầu cho velocity zero nên họ kết luận Add Impulse không hoạt động. Chỉ ra lỗi liên kết thời gian và đề xuất sửa không dùng Delay tùy ý.

Đầu ra cần nộp: dòng thời gian có mốc đọc, mốc tác động và mốc gắn StepId; đề xuất vị trí readout đúng nhóm Tick, không chỉ thay số giây của Delay.

### Bài 6 — Reset và quyền sở hữu

Một khối đã nhận lực và đang trôi. Tính năng Reset chỉ gọi Set Actor Location với Teleport=true, sau đó trong mỗi Tick lại ép nó về điểm đầu. Đội thiết kế muốn tiếp tục thử Add Force trên cùng khối. Viết lại ranh giới giữa Reset và Running, nêu cách xử lý velocity và điều kiện để phép so lực sau reset có nghĩa.

Đầu ra cần nộp: hai pha Reset/Running có chủ sở hữu rõ, các giá trị phải trả về trạng thái đầu và một điều kiện từ chối lượt mới nếu readback chưa đạt. Không dùng một lệnh pose thành công thay cho toàn bộ hợp đồng reset.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1:** Cần mode/chủ sở hữu chuyển động, trạng thái simulation, velocity có nghĩa của body dynamic, thời gian và lịch tác động; root đang đọc cũng phải xác định. Ví dụ khối T vừa hết cửa sổ nên không đổi vị trí nữa, trong khi khối dynamic ở X=5 còn Vx=10 cm/s và tiếp tục trôi. Giữ cả DeltaLocation lẫn cờ PhysicsVelocityMeaningful; ghi thời điểm và hợp đồng. Không so một getter không có nghĩa ở T với velocity dynamic để tạo kết luận giả.

**Bài 2:** LastActiveDt=0.01 s; Duty=0.5; T yêu cầu thêm 0.1 cm theo X; F nhận vector (10,0,0) cho frame cắt biên theo chiến lược trung bình. Không nhân Dt nữa vì sẽ đổi lực trung bình thành một giá trị sai nghĩa. Tích lũy ForceExposure thêm 0.01 s. Đáp án không khẳng định solver đã cho chính xác một độ dời nào; vị trí sau physics là dữ liệu phải đọc.

**Bài 3:** Lần nhấn được chấp nhận khi Idle/Complete tạo một RunId mới; Run đang Running từ chối Space bằng RUN_BUSY. ImpulseSent chuyển false sang true ở bước phát đầu rồi giữ true đến lượt mới; ImpulseCallCount phải bằng 1. Một Print String có thể đặt ngoài vòng gọi hoặc bị UI gộp, vì vậy cần đếm sát node Add Impulse và xem graph, không dựa vào số dòng nhìn thấy trên màn hình.

**Bài 4:** Với cờ false, cùng vector và điều kiện lý tưởng, tăng mass gấp đôi làm thay đổi vận tốc do mỗi tác động còn một nửa. Làn T vẫn nhận quy tắc vị trí cũ. Với cờ true, thay riêng mass không tạo khác biệt do mass trong hai diễn giải đó; F đang dùng gia tốc còn I dùng bước vận tốc. Đọc GetMass, MassIndependent và Interpretation cùng nhau; RequestedMassKg chỉ là yêu cầu chưa phải bằng chứng.

**Bài 5:** Giá trị vừa đọc thuộc trạng thái trước tác động của bước mới, nhưng lại được gắn StepId sau phát lệnh. Tách phát lệnh Pre Physics khỏi readout Post Physics; mang RunId/StepId và SampleReady qua ranh giới. Mẫu đầu zero trước tác động có thể hợp lệ như một baseline riêng, nhưng không được gọi là kết quả của Add Impulse vừa gửi. Delay ngẫu nhiên không sửa được hợp đồng định danh bước.

**Bài 6:** Reset là thủ tục hữu hạn: dừng lượt cũ, xử lý velocity/rotation velocity, tắt simulation, trả pose đã lưu, thiết lập lại mode và zero velocity khi chuẩn bị dynamic. Sau khi vào Running, bỏ mọi Set Actor Location ép vị trí ở làn lực. Chỉ solver và tác động được phép quyết định chuyển động. Nếu vẫn ép về điểm đầu, phép so không còn đo đáp ứng riêng với lực, dù ảnh cho thấy khối ở đúng ô.

</details>

## 10. Câu hỏi tự kiểm tra

1. Một thao tác đổi transform có tự chứng minh vật đã chịu một lực tương ứng không?
2. Tại sao một lần Add Force và một lần Add Impulse không thể hoán đổi chỉ bằng cách giữ cùng con số vector?
3. Tại sao ngừng gọi Add Force không có nghĩa là velocity trở về zero?
4. Sweep ở Set Actor Location kiểm tra phạm vi nào trong fixture và giới hạn nào cần nhớ khi có component con?
5. Vì sao fixture không dùng velocity getter của làn T để nghiệm thu tốc độ do Blueprint thiết kế?
6. Duty ở frame cắt biên khác với phép nhân Force*Dt sai thói quen ở điểm nào?
7. Mẫu terminal được chụp trước hay sau khi đóng băng? Tại sao?
8. Khi chưa dựng và chạy level, có thể kết luận PASS cho A10 chỉ từ bảng tay không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không. Transform nói về pose được yêu cầu/đạt, không đủ dữ kiện về tác động, velocity hay lịch sử tiếp xúc.
2. Lực có thời lượng và tích lũy qua mô phỏng; xung lực biểu diễn tác động một lần. Cùng số thuần không làm hai đại lượng có cùng ý nghĩa hoặc cùng lịch sử chuyển động.
3. Velocity là trạng thái đang có. Không còn tác động tăng tốc không tự xóa trạng thái ấy; trong fixture không damping/contact, body có thể tiếp tục trôi.
4. Root được sweep; trong fixture đó chính là Body. Không suy rằng mọi component con được sweep độc lập hoặc có cùng đường kiểm tra.
5. Làn T không dùng simulation làm hợp đồng điều khiển. Độ dời theo thời gian và các lệnh đã gửi mới là bằng chứng phù hợp; cờ PhysicsVelocityMeaningful ngăn hiểu một ô trống/zero thành số đo vận tốc dynamic.
6. Duty là phần thời lượng hoạt động chia toàn frame, không thứ nguyên; frame trọn cửa sổ có Duty=1. Nhân thêm Dt vào lực mọi frame làm đổi độ lớn theo frame time ngoài ý nghĩa API.
7. Chụp Post Physics ở bước terminal, trước lúc Board đóng băng vào Pre Physics kế tiếp. Như vậy mẫu lưu còn thể hiện đáp ứng dynamic, không phải trạng thái đã bị thủ tục dừng sửa.
8. Không. Bảng tay là dự đoán có giả định. Chưa có bằng chứng chạy thì A10 là NOT RUN, dù recipe và phép tính đã được rà soát.

</details>

## 11. Checklist nghiệm thu / rà soát

- [ ] H1 và ví dụ chỉ nói về việc phân biệt transform, lực và xung lực trong bàn trưng bày ảo.
- [ ] Ba Body là root duy nhất; không có nguồn ghi chuyển động thứ hai.
- [ ] StartPose được chụp một lần trước lượt đầu, không bị reset theo vị trí đang trôi.
- [ ] Làn T dùng tốc độ nhân thời lượng hoạt động, không dùng độ dời cố định mỗi Tick.
- [ ] Lực không bị nhân thêm Delta Seconds; Duty cắt biên có ý nghĩa được giải thích.
- [ ] Xung lực có guard theo RunId và CallCount đúng một.
- [ ] Reset xử lý cả pose lẫn velocity; không dùng Teleport như lời hứa xóa velocity.
- [ ] Hai cờ mass-independent có ý nghĩa và Interpretation được ghi riêng.
- [ ] Readout lấy mẫu Post Physics, có RunId/StepId và cờ velocity có nghĩa.
- [ ] Mẫu terminal được giữ trước khi đóng băng và không bị sửa theo trạng thái sau đó.
- [ ] Có REJECT cho input lặp, Fault cho dữ liệu mất và CANCELLED cho reset giữa lượt.
- [ ] Ma trận phân biệt dự đoán, số đo và verdict; mọi ca chưa chạy vẫn là NOT RUN.
- [ ] Ghi engine/configuration và sai khác, không đổi dung sai sau khi xem kết quả.
- [ ] Không tự suy rộng artifact sang nhiều body, attachment động hay mạng.

**Kết luận:** Chọn transform khi đang ra lệnh về pose; chọn lực khi tác động cần duy trì theo thời gian; chọn xung lực khi biểu diễn một sự kiện thay đổi chuyển động một lần. Sau đó giữ đúng quyền sở hữu, thời gian và dữ liệu quan sát của lựa chọn ấy. Ba khối có thể cùng đi qua một ô trên bàn nhưng không vì vậy mà ba hợp đồng trở thành một.

## 12. Tài liệu tham khảo

Các liên kết dưới dùng tài liệu Epic cho UE 5.5 để người học đối chiếu tên node và tham số. Chúng không chứng minh artifact đã được compile hoặc chạy trên máy người học.

1. [UPrimitiveComponent::AddForce](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/AddForce?application_version=5.5): vector lực, thời lượng gọi và Accel Change.
2. [UPrimitiveComponent::AddImpulse](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/AddImpulse?application_version=5.5): tác động một lần và Vel Change.
3. [AActor::K2_SetActorLocation](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/K2_SetActorLocation?application_version=5.5): root sweep, kết quả di chuyển và Teleport.
4. [UPrimitiveComponent::SetSimulatePhysics](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetSimulatePhysics?application_version=5.5): trạng thái mô phỏng và lưu ý attachment của single body.
5. [UPrimitiveComponent::SetPhysicsLinearVelocity](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetPhysicsLinearVelocity?application_version=5.5): setter velocity dùng có chủ đích trong reset.
6. [UPrimitiveComponent::SetMassOverrideInKg](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetMassOverrideInKg?application_version=5.5): mass override theo kg; fixture chỉ dùng một body độc lập.
7. [Actor Ticking](https://dev.epicgames.com/documentation/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.5): thứ tự Pre Physics và Post Physics.
8. [Physics Sub-Stepping](https://dev.epicgames.com/documentation/unreal-engine/physics-sub-stepping-in-unreal-engine?application_version=5.5): bối cảnh chia bước và chi phí; không thay cho việc sửa lịch phát lệnh sai.
9. [Units of Measurement](https://dev.epicgames.com/documentation/unreal-engine/units-of-measurement-in-unreal-engine?application_version=5.5): các đại lượng/đơn vị hiển thị và yêu cầu giữ nhất quán khi ghi hồ sơ.
