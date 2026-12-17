# Tổ chức cụm nội dung tái sử dụng bằng Level Instance

> **Trọng tâm:** Một phòng trưng bày được đặt hai lần trong thế giới không nên trở thành hai bộ nguồn phải sửa tay. Level Instance giúp giữ một nguồn không gian dùng lại, nhưng nguồn chung không có nghĩa hai lượt tương tác phải chia sẻ tiến độ. Bài này dựng hai cụm đọc hiện vật từ cùng một Level, sửa nguồn có kiểm soát rồi kiểm tra trạng thái runtime của từng cụm.
>
> **Nguyên tắc cốt lõi:** Tách ba danh tính: Level nguồn, vị trí đặt trong world và phiên hành vi đang chạy. Nguồn quyết định cấu trúc dùng chung; world quyết định vị trí; gameplay phải tự có hợp đồng sở hữu, cấu hình và dọn dẹp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chọn Level Instance thay vì folder, Actor Group, Blueprint nhiều component hoặc Packed Level Actor khi cần tái sử dụng một cụm không gian có hành vi.
- Đặt pivot và biến đổi của cụm bằng dữ kiện, không sửa từng Actor con để bù sai hệ tọa độ.
- Tạo một Level nguồn, đặt hai instance cùng nguồn và giải thích phạm vi ảnh hưởng khi chỉnh sửa nguồn.
- Giữ reference nội bộ trong cụm, không lưu reference từ host tới một Actor con được chọn thủ công trong Editor.
- Dựng một phiên tương tác riêng cho từng cụm, kiểm caller, phiên, revision và kết quả trình bày trước khi công bố tiến độ.
- Kiểm chứng riêng sửa nguồn, biến đổi không gian, tính độc lập runtime và cleanup; không dùng một ảnh đúng để thay cả bốn loại bằng chứng.

Bài thuộc module Unreal Engine với Blueprint và C++. Tên OpenPod, ReadPanel là hàm do người học dựng, không phải node engine.

**Giới hạn xác nhận:** Đây là đặc tả để người học dựng lại. Chưa biên dịch Blueprint, chạy PIE/Standalone, cook hoặc đo hiệu năng. Các bảng nghiệm thu có Expected, còn Observed ban đầu là **NOT RUN**. Hai phòng bảo tàng ảo chỉ đọc nhãn hiện vật, không có chiến đấu hay thiết bị ngoài đời.

## 1. Chọn đơn vị tái sử dụng theo thứ cần giữ chung

Folder và Actor Group phục vụ tổ chức/chọn trong Editor; bài chọn Level Instance vì đơn vị cần dùng lại là một địa điểm có hình học và hành vi tự chứa.

Đừng bắt đầu từ câu “cách nào ít Actor nhất?”. Hãy hỏi: thay đổi cần lan tới mọi bản đặt hay chỉ một vị trí; phần dùng chung là hình học, cấu hình hay cả hành vi; state nào phải độc lập; và khi đóng phiên thì ai thu hồi quyền? Câu trả lời quyết định ranh giới tái sử dụng trước khi chọn công cụ.

[Level Instancing, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-instancing-in-unreal-engine?application_version=5.6) mô tả nguồn Level dùng chung, đặt nhiều instance, sửa trong ngữ cảnh và biến đổi toàn cụm. Tài liệu cũng phân biệt Packed Level Actor cho cụm tĩnh thiên về hiển thị. Bài giữ Level Instance thường vì phải bảo toàn Hub và Panel có logic.

Phần còn lại là hợp đồng của Museum Pod Reuse Lab, không phải mọi giới hạn của Level Instance. Không dùng thí nghiệm nhỏ này để khẳng định nó tối ưu hơn mọi Blueprint hoặc tự giảm draw call.

### 1.1. Ba loại thay đổi không được trộn

**Sửa nguồn:** đổi caption B trong Level nguồn rồi lưu. Hai vị trí cùng nguồn phải phản ánh nội dung mới khi kiểm đúng revision.

**Sửa placement:** di chuyển hoặc quay Level Instance Actor trong host. Bố cục local không đổi; tọa độ world thay đổi theo placement.

**Sửa state runtime:** người dùng đọc Panel A tại West. Cờ đã đọc của West thay đổi, East không đổi. Dừng Play thì state của ví dụ bị bỏ; nó không ghi trở lại Level nguồn.

## 2. Hợp đồng nguồn, placement và identity

Level nguồn tên L_ReadingPod_Source chứa đúng một BP_PodHub, hai BP_PodPanel và các mesh trang trí. Host tên L_PodReuse_Host đặt hai Level Instance cùng trỏ vào nguồn này. Hub đứng tại pivot nguồn để vị trí runtime của Hub là điểm đối chiếu placement.

| Loại identity | Ví dụ | Không dùng thay cho |
|---|---|---|
| Source asset | /Game/PodReuse/Levels/L_ReadingPod_Source | PodId runtime |
| SourceRevision | POD-R01 | EngineVersion hoặc Blueprint revision |
| PlacementKey | West, East | Tên tự sinh của Actor |
| Session | một lần Manager mở lab | Thời gian tồn tại asset |
| PodEpoch | 1 rồi 2 sau Reset của một Pod | SourceRevision |
| CommandSerial | số lệnh Manager đã nhận | Số lần timer chạy |

Mỗi Hub có hai reference cùng Level nguồn: PanelA và PanelB. Trong nguồn, người dựng gán đúng hai Actor này bằng Details. Không gán PC, Manager host hoặc Hub ở instance khác vào nguồn. Runtime Manager khám phá các Hub theo class, rồi đối chiếu transform với bảng placement hữu hạn. Manager không serialize một con trỏ từ host vào Actor con bên trong Level Instance.

Với Embedded, cấu trúc Level Instance ở Editor không phải đối tượng để gameplay bám cả đời. Bài chủ ý giữ API trên Hub nội bộ, không gọi “Get Level Instance con West” để tìm dữ liệu. Đây cũng là lý do không đặt logic bắt buộc trong Level Blueprint của nguồn.

### 2.1. Giới hạn world dùng trong lab

Chọn host có World Partition và tắt Enable Streaming trong World Settings cho fixture nhỏ. Source dùng External Actors; chọn Embedded ở Level Behavior của hai placement và ghi lại giá trị thực tế trong hồ sơ. Không bật Data Layer runtime, Actor Filters, overrides hoặc source streaming trong bài.

[World Partition, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine?application_version=5.6) cho phép tách việc dùng World Partition với tùy chọn streaming. Bài tắt streaming để sự vắng mặt của một Pod không bị nhập nhằng với chính sách nạp vùng. Nếu người học chuyển sang world có streaming, phải thiết kế lại đăng ký, mất nội dung và reacquire, không chỉ tăng thời gian chờ.

Theo mục Level Behavior của hướng dẫn Level Instancing, Embedded đưa nội dung vào world sở hữu khi sinh streaming. Vì vậy không đặt dependency vào sự tồn tại runtime của Actor bao Level Instance. Không lấy việc Editor đang hiện đủ hai cụm làm chứng cứ runtime đã khởi tạo.

## 3. Luồng đầu-cuối và các bất biến

```mermaid
flowchart TD
    A[Chốt phạm vi và revision] --> B[Dựng nguồn với pivot rõ]
    B --> C[Gán hai Panel nội bộ]
    C --> D[Tạo hai placement cùng nguồn]
    D --> E[Audit Editor và lưu]
    E --> F[Manager bắt đầu phiên]
    F --> G[Khám phá Hub có giới hạn]
    G --> H{Đúng hai Hub và transform?}
    H -->|Không| I[SetupError và cleanup]
    H -->|Có| J[Mở West và East]
    J --> K{Hai readback hợp lệ?}
    K -->|Không| I
    K -->|Có| L[Ready và nhận lệnh]
    L --> M[Kiểm caller phiên epoch]
    M --> N[Candidate và trình bày]
    N --> O{Readback khớp?}
    O -->|Có| P[Commit đúng Pod]
    O -->|Không| Q[Fault và khóa phiên]
    P --> L
    L --> R[Đóng hoặc hết thời hạn]
    Q --> R
    R --> S[Thu hồi input và dọn owner]
```

Bất biến cần viết thành cổng trong graph:

1. Một Session chỉ mở với đúng hai Hub đã nhận diện, hai reference khác nhau.
2. Mỗi Hub chỉ nhận đúng một Manager và một PodId cho tới khi đóng.
3. PanelA và PanelB khác nhau, có LocalKey khác nhau, transform local đúng nguồn.
4. Một lệnh được nhận chỉ nhắm một Pod; không lặp qua cả mảng Hub để sửa state.
5. Cờ đã đọc chỉ commit sau khi cả hai Panel trình bày và readback phù hợp.
6. Reset đổi PodEpoch của Pod đang chọn; không sửa SourceRevision hoặc Pod còn lại.
7. Fault không được biến thành Ready chỉ vì một dòng chữ trông đúng.
8. Sau Close, mọi public mutation bị từ chối và timer Manager không tạo snapshot mới.

## 4. Sản phẩm mẫu: Museum Pod Reuse Lab

### 4.1. Danh mục cần dựng

```text
/Game/PodReuse/
  Levels/L_ReadingPod_Source
  Levels/L_PodReuse_Host
  Blueprints/BP_PodPanel
  Blueprints/BP_PodHub
  Blueprints/BP_PodLabManager
  Blueprints/BP_PodLabPC
  Blueprints/BP_PodLabGameMode
  UI/WBP_PodLab
  Types/E_PodKey
  Types/E_PodAction
  Types/E_LabState
  Types/E_HubState
  Types/ST_PanelView
  Types/ST_PodView
  Types/ST_LabView
  Materials/M_PodNeutral
  Materials/M_PodRead
```

| Asset | Vai trò | Có trong nguồn? |
|---|---|---|
| BP_PodPanel | Một nhãn, trình bày candidate và trả readback | Hai Actor |
| BP_PodHub | Giữ tiến độ và API của một Pod | Một Actor |
| Sàn/bệ/trang trí | Hình học local dùng lại | Có |
| BP_PodLabManager | Nhận diện hai Pod, route lệnh và phiên | Không, chỉ host |
| BP_PodLabPC | Input và Widget do chính PC sở hữu | Không |
| CameraActor | Góc nhìn cả hai cụm | Không |
| GameMode | Chọn PC, không tự cấp logic vào nguồn | Không |

Không đưa PlayerStart, Directional Light toàn cảnh, PC hoặc Manager vào selection khi tạo nguồn. Một Pod không được spawn thêm Manager. Tất cả Actor trong nguồn có Is Main World Only tắt.

### 4.2. Hình học local và pivot

Dùng cm. Nguồn được dựng quanh world origin trong một level làm việc sạch. BP_PodHub ở (0,0,0), rotation (0,0,0), scale (1,1,1), không mesh và không collision. Chọn chính Hub làm Pivot Actor khi tạo Level Instance.

| Actor trong nguồn | Tọa độ nguồn | Kích thước đầy đủ hoặc cấu hình |
|---|---|---|
| PodFloor | (0,0,-10) | Cube (700,600,20), mặt trên Z=0 |
| PedestalA | (-150,100,40) | Cube (160,120,80) |
| PedestalB | (150,100,40) | Cube (160,120,80) |
| BP_PodPanel A | (-150,100,0) | LocalKey=A |
| BP_PodPanel B | (150,100,0) | LocalKey=B |
| BackStripe | (0,260,100) | Cube (650,20,200), không đóng lối |
| FrontMarker | (0,-250,1) | Plane (80,80), trang trí |
| BP_PodHub | (0,0,0) | Pivot và API nội bộ |

Panel root ở Z=0, còn TextRender component ở local (0,-65,125), quay mặt về phía -Y trong nguồn. Tùy mesh/text axis của engine, người dựng audit hướng thật; không sửa Actor transform trong host để chữa chữ quay ngược. Panel không collision; bệ/sàn tĩnh, không simulation. Không có Character đi bộ trong sản phẩm này; input chọn Pod bằng UI, để tập trung vào tái sử dụng và state.

Các kích thước cube là world dimensions mong muốn. Nếu Engine Cube cơ sở là 100 cm, scale tương ứng Floor=(7,6,0.2). Ghi rõ mesh nguồn và bounds đã đọc; không chép scale đó sang asset có kích thước khác.

### 4.3. Hai placement và oracle tọa độ

Host có hai instance cùng source asset. Đặt scale đồng nhất bằng 1, không mirror hoặc nonuniform scale.

| PodId | Location | Yaw | Vai trò |
|---|---|---|---|
| West | (-650,0,0) | 0 độ | Cụm trái |
| East | (650,0,0) | 180 độ | Cụm phải quay ngược |

Với rotation quanh Z, local điểm p đổi sang world bằng Rz(yaw) nhân p rồi cộng location. Chỉ cần hai giá trị 0 và 180 nên có thể kiểm tay:

| Actor | West world | East world |
|---|---|---|
| Hub | (-650,0,0) | (650,0,0) |
| Panel A root | (-800,100,0) | (800,-100,0) |
| Panel B root | (-500,100,0) | (500,-100,0) |
| FrontMarker | (-650,-250,1) | (650,250,1) |

Host có mặt nền trang trí lớn ở (0,0,-35), kích thước (2400,1200,20), không phục vụ đo gameplay. Một CameraActor ở (0,-1800,1800), nhìn về (0,0,0); chốt FOV và aspect trong hồ sơ. Có thể cần camera phụ để quan sát mặt nhãn East vì nó quay ngược; HUD vẫn hiển thị text của Pod được chọn. Không kết luận chữ trên cả hai cụm đều dễ đọc từ một góc camera.

### 4.4. Quyết định thiết kế và ranh giới

| Quyết định | Vì sao chọn | Đánh đổi phải bàn giao |
|---|---|---|
| Hai placement cùng một Level nguồn | Kiểm sửa nguồn chung khác sao chép Actor rời | Sai nguồn ảnh hưởng cả hai nên cần audit revision |
| Pivot là Hub tại gốc | Đối chiếu placement bằng Actor gameplay còn tồn tại | Không được dời Hub trong nguồn mà quên hợp đồng host |
| State giữ trong Hub runtime | Hai instance có tiến độ độc lập | Cần test cả hai chiều, không chỉ nhìn UI |
| Manager khám phá theo class và transform | Tránh reference host→Actor con serialize trong Editor | Chỉ hợp fixture nhỏ, không phải registry production |
| Tắt streaming trong lab | Cô lập câu hỏi tái sử dụng | Không chứng minh load/unload đúng |
| Không Level Blueprint nguồn | Tách logic khỏi bao Level | Phải tự dựng Hub/API rõ ràng |
| Candidate rồi readback | Phát hiện presentation không khớp trước commit | Có nhánh Fault, không giả định rollback |

### 4.5. Cổng bàn giao của một cụm đầu-cuối

Các mục 5–10 triển khai cùng một Museum Pod Reuse Lab: biên soạn nguồn → đặt West/East → khám phá và mở phiên → đọc/reset đúng Pod → readback → công bố → đóng. Đầu vào là source cùng External Actors đã audit, hai placement và ExpectedSourceRevision; đầu ra là bộ asset/graph hoàn chỉnh cùng hồ sơ phân biệt nguồn, transform, state và vòng đời. Không bàn giao riêng ảnh hai phòng rồi coi như đã chứng minh tính tái sử dụng.

| Cổng bàn giao | Bằng chứng phải nối được với nhau | Khi thiếu hoặc trái hợp đồng |
|---|---|---|
| Nguồn | Asset path, context sửa, Caption/SourceRevision và inventory cùng revision | Sửa nguồn rồi audit lại; không sửa class default thay kiểm R01→R02 |
| Placement | Cùng source, pivot Hub, hai transform và root Panel theo bảng | Giữ lỗi tọa độ; không dời con riêng để che pivot sai |
| Mở phiên | Mapping duy nhất, hai OpenPod và readback e1/r1/00 của cùng Session | Cleanup phần đã mở, giữ first failure; chưa cấp quyền Ready |
| Mutation | Caller/version, before/candidate, hai Present và hai readback trước commit | Fault khi nửa trình bày lỗi; không dùng một Panel đúng bù Panel còn lại |
| Cách ly | Before/after của Pod đích và Pod không đích trong cùng CommandSerial | Giữ CROSS_POD_MUTATION và dấu vết; không repaint Pod kia để giả độc lập |
| Kết thúc | Một terminal, timer/ref/input đúng owner được thu hồi và Unknowns còn rõ | Chưa quan sát giữ NOT RUN; nút mất không chứng minh callback đã ngừng |

Bảy lựa chọn ở mục 4.4 có đánh đổi cần bảo vệ bằng artifact. **Nguồn chung** được đối chiếu bằng ca sửa instance property trong source; **pivot tại Hub** bằng phép tính transform; **state từng Hub** bằng hai chiều đọc/reset; **khám phá hữu hạn** bằng unique mapping; **streaming tắt** bằng hồ sơ host; **API không dựa Level Blueprint** bằng đường gọi vào Hub; **candidate trước commit** bằng kết quả từng Panel. Không dùng một loại bằng chứng thay cho cả bảy.

**Ngoại lệ cần bàn giao rõ:** West trả APPLIED ở Panel A nhưng Panel B báo MISSING_SINK. Candidate chưa trở thành tiến độ được xác nhận. Giữ before/candidate và ResultA/ResultB cùng Session/Epoch/Revision, để Hub và Manager đi Fault rồi cleanup đúng owner. Ảnh Panel A có chữ mới không cho phép ghi “West đã đọc”; điều kiện thử lại là sửa nguồn/test revision và mở world mới, không tiếp tục mutation trên phiên lỗi.

## 5. Tạo nguồn và kiểm thay đổi trong Editor

### 5.1. Tạo cụm đúng ranh giới

Trong level làm việc, dựng đúng bảng 4.2, tạo class Panel/Hub trước khi gán reference. PanelA/PanelB trên Hub được gán tới hai instance nguồn; chúng không trỏ về Class Default Object và không trỏ ra host.

Chọn Hub, hai Panel và đúng các mesh nguồn. Dùng thao tác Create Level Instance trong menu Level của selection, chọn pivot từ Hub và lưu L_ReadingPod_Source. Kiểm source asset thực của Actor bao sau thao tác; không chỉ đổi Actor Label để trông như đã dùng nguồn mới.

Ghi các mục trong phiếu nguồn:

```text
SourceAudit:
  EngineVersion = bản đang dùng, không lấy theo nhánh website
  SourceAsset = /Game/PodReuse/Levels/L_ReadingPod_Source
  SourceRevision = POD-R01
  PivotActor = Hub nguồn tại (0,0,0)
  SourceUseExternalActors = giá trị đã kiểm trong Editor
  Content = 1 Hub, 2 Panel, 5 mesh theo bảng
  HubReferences = Panel A và Panel B của chính nguồn
  UnexpectedActors = danh sách hoặc NONE
  LevelScriptGameplay = NONE
  MainWorldOnlyOnRequiredActors = false
  RuntimeObserved = NOT RUN
```

Năm mesh của fixture là Floor, PedestalA, PedestalB, BackStripe, FrontMarker. Nếu người dựng thêm decal hay point light, phải bổ sung inventory và audit ranh giới thay vì vẫn ghi đúng năm mesh.

[Actor Editor Context, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-editor-context-in-unreal-engine?application_version=5.6) giúp xác định context đang nhận Actor mới. Trước khi thêm một mesh lúc sửa nguồn, kiểm widget context đúng Level Instance, rồi sau lưu kiểm Actor đó thuộc nguồn chứ không bị đặt vào host. Bài không dựa vào màu selection để suy nơi lưu dữ liệu.

OFPA không phải hệ lưu state chơi. Theo [One File Per Actor, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/one-file-per-actor-in-unreal-engine?application_version=5.6), External Actors là cách tổ chức dữ liệu authoring. Hồ sơ nguồn cần đi cùng các asset/Actor packages liên quan; không lấy một file map đơn lẻ làm bản bàn giao đầy đủ.

### 5.2. Đặt hai instance, không sao chép thành nguồn khác

Ở host, đặt hai instance từ cùng source. Tạo tên Editor LI_Pod_West và LI_Pod_East chỉ để đọc dễ. Nhập transform bảng 4.3 trên Actor bao. Không sửa transform từng Panel con ở host.

Kiểm bằng Details và ít nhất hai góc nhìn:

- Cả hai placement chỉ tới cùng source asset.
- Hub tương ứng đúng gốc placement; không có offset do pivot sai.
- Scale là (1,1,1), pitch/roll bằng 0.
- Khoảng world giữa hai Hub là 1300 cm.
- Tọa độ Panel root khớp bảng tính tay.
- Không còn bộ Actor nguồn rời nằm chồng bên dưới một placement.
- Không có Manager hoặc Camera bị lặp bên trong mỗi cụm.

### 5.3. Bài kiểm R01 → R02 không phá nguồn

R01 đặt CaptionA là “Gốm: đất và nhiệt”, CaptionB là “Dệt: sợi và nhịp”. Hai Caption là Text instance-editable trên Panel; Construction Script chỉ gọi một hàm PreviewCaption để đưa Caption vào TextRender khi dựng.

Bản R02 chỉ đổi CaptionB thành “Dệt: sợi, nhịp và hoa văn”, và SourceRevision của Hub thành POD-R02 trong source. Không đổi layout, class hoặc transform host.

Quy trình kiểm:

1. Lưu bản nguồn đã audit và ghi R01 cùng đường dẫn asset.
2. Vào chế độ edit nguồn qua một placement; xác nhận context.
3. Đổi đúng hai giá trị trên; ghi Before/After.
4. Lưu kết thúc edit, quay lại host, quan sát cả hai placement.
5. Kiểm source asset của chúng vẫn là cùng Level, transform không đổi.
6. Mở source trực tiếp để kiểm CaptionB và SourceRevision đã lưu.
7. Chạy ca runtime mới với Manager.ExpectedSourceRevision=POD-R02.
8. Không lấy phiên PIE cũ làm bằng chứng cập nhật source mới.


## 6. Dữ liệu Blueprint: tách nguồn khỏi snapshot

### 6.1. Enum và struct

Tạo các Enum:

| Enum | Giá trị |
|---|---|
| E_PodKey | None, West, East |
| E_PanelKey | A, B |
| E_PodAction | SelectWest, SelectEast, ReadA, ReadB, ResetSelected, CloseLab |
| E_LabState | Booting, Ready, Fault, Closed |
| E_HubState | Idle, Open, Fault, Closed |

E_PanelKey là enum riêng; không dùng integer 0/1 ở mọi nơi rồi để UI tự suy ý nghĩa.

```text
ST_PanelView:
  PodId: E_PodKey
  Session: Integer
  PodEpoch: Integer
  Revision: Integer
  Key: E_PanelKey
  Caption: Text
  bRead: Boolean
  StatusText: Text

ST_PodView:
  PodId: E_PodKey
  Session: Integer
  PodEpoch: Integer
  Revision: Integer
  SourceRevision: String
  bStateConfirmed: Boolean
  bReadA: Boolean
  bReadB: Boolean
  ReadCount: Integer
  State: E_HubState
  LastReason: String

ST_LabView:
  Session: Integer
  ViewSerial: Integer
  State: E_LabState
  Selected: E_PodKey
  West: ST_PodView
  East: ST_PodView
  ActiveCaption: Text
  StatusText: Text
  bActionsEnabled: Boolean
```

Revision là số version state runtime của một Hub; bắt đầu 1 khi mở. Mỗi Read được nhận lần đầu tăng 1; Read lặp trả ALREADY_READ, không tăng. Reset được nhận tăng PodEpoch một đơn vị, đặt Revision=1 và xóa hai cờ. PodEpoch không quay lại 1 trong cùng Session.

Session Manager bắt đầu 1 trong một world mới. Nó không phải khóa lưu game; không ghép nhiều world dựa vào số 1. Bài chỉ mở một phiên lab trong mỗi lần Play, không có nút reopen.

### 6.2. Biến của Panel

BP_PodPanel có SceneRoot, Backboard StaticMesh không collision, TextRender CaptionText và TextRender StateText. Tick tắt. Đặt LocalKey và Caption trên instance nguồn; LocalKey không đổi runtime.

Biến runtime, không Instance Editable:

| Biến | Giá trị đầu | Chủ ghi |
|---|---|---|
| BoundHub | None | OpenPanel/ClosePanel |
| BoundPodId | None | OpenPanel |
| BoundSession, BoundEpoch | 0,0 | OpenPanel/Present |
| AppliedRevision | 0 | Present |
| AppliedRead | false | Present |
| bOpen | false | OpenPanel/ClosePanel |
| bPresentationValid | false | Present/ClosePanel |
| LastApplied | ST_PanelView mặc định | Present |

Không đặt bRead chung trong GameInstance hoặc Blueprint static data. Không dùng Material Parameter Collection để biểu diễn từng Pod, vì fixture cần hai trạng thái riêng.

Construction Script chỉ PreviewCaption và trạng thái “CHƯA MỞ PHIÊN”; không mở logic gameplay. BeginPlay của Panel chỉ đánh dấu bRuntimeStarted=true. Nó không tự tìm Hub theo class, không tự tạo timer, không tự công bố là Ready.

### 6.3. Biến của Hub và Manager

Hub có PanelA, PanelB, SourceRevision, ExpectedPanelA=(-150,100,0), ExpectedPanelB=(150,100,0). Chỉ ba biến đầu cần nhập ở source; expected vectors là hằng của thiết kế class.

Hub runtime giữ ManagerRef, PodId, Session, PodEpoch, Revision, State, bReadA/B, bBusy và LastReason. PanelActor references được thiết kế cùng source, ManagerRef không có trong dữ liệu authoring.

Manager host giữ ExpectedSourceRevision, hai placement specifications, hai HubRefs sau discovery, OwnerPC, Session=1, Selected=West, LabState, ViewSerial, TimerHandle, BootStartTime, LastPulseTime, PulseCount, bClosing và LastView. Không tick; dùng một timer 0.25 giây cho discovery/audit hữu hạn.

Thời hạn chọn của bài: setup tối đa 5 game seconds, phiên Ready tối đa 180 game seconds, tối đa 800 callback timer. Đây là giới hạn ứng dụng của fixture, không benchmark. Timer không phải đồng hồ real time khi game pause; hồ sơ phải ghi game time.

## 7. BP_PodPanel: trình bày có owner và readback

Các public hàm dưới đây đều trả bAccepted và Reason. Trường readback chỉ có nghĩa khi bPresentationValid=true. Trong graph dùng Is Valid trước dereference Actor và component, không chỉ so None.

### 7.1. PreparePanel và OpenPanel

PreparePanel trả LocalKey, Caption, bRuntimeStarted và transform. Nó không sửa ownership. Kiểm Caption không rỗng và TextRender tồn tại. Hub gọi kiểm cả hai Panel trước khi mở bất kỳ Panel nào.

OpenPanel nhận CallerHub, PodId, Session, Epoch:

- CallerHub hợp lệ, State của Caller là giai đoạn đang mở do chính Hub quản lý.
- bRuntimeStarted=true; bOpen=false; LocalKey thuộc A/B.
- PodId không None, Session>0, Epoch>0.
- CallerHub.PanelA==self nếu LocalKey=A, hoặc PanelB==self nếu B.
- CallerHub không trỏ cả hai slots vào cùng self.
- Khi đạt, lưu BoundHub/PodId/Session/Epoch, đặt bOpen=true, bPresentationValid=false.
- Chưa tự tạo bRead=true hoặc đánh Ready.

Kiểm ngược từ Panel về Hub làm reference chéo bị chặn. Nó không tự chứng minh đồ thị nguồn là đúng; Hub còn phải audit vị trí và LocalKey.

### 7.2. Present nhận toàn bộ candidate

Present nhận CallerHub và ST_PanelView Candidate. Mọi guard chạy trước Set Text:

```text
Present(CallerHub, Candidate):
  bAccepted=false; Reason=""
  if not bOpen -> Reason=PANEL_CLOSED; return
  if invalid CallerHub or CallerHub != BoundHub -> WRONG_HUB; return
  if invalid CaptionText or StateText -> MISSING_SINK; return
  if Candidate.PodId != BoundPodId -> WRONG_POD; return
  if Candidate.Session != BoundSession -> STALE_SESSION; return
  if Candidate.Key != LocalKey -> WRONG_LOCAL_KEY; return
  if Candidate.PodEpoch < BoundEpoch -> STALE_EPOCH; return
  if Candidate.PodEpoch == BoundEpoch and Candidate.Revision < AppliedRevision
      -> STALE_REVISION; return
  if Candidate.PodEpoch > BoundEpoch + 1 -> EPOCH_GAP; return
  if Candidate.Caption is not Caption from source -> CAPTION_MISMATCH; return
  if Candidate.PodEpoch > BoundEpoch and Candidate.Revision != 1
      -> RESET_REVISION_INVALID; return
  write CaptionText and StateText from Candidate
  set material Neutral/Read from Candidate.bRead
  Applied fields = Candidate; BoundEpoch=Candidate.PodEpoch
  bPresentationValid=true; bAccepted=true; Reason=APPLIED
```

StateText được tạo trong Hub là “CHƯA ĐỌC” hoặc “ĐÃ ĐỌC”, đi kèm key và PodId. Màu chỉ bổ sung. Không có animation latent trong transaction; nếu sau này thêm animation, phải tách accepted-data khỏi completed-visual, không giữ nguyên readback này rồi coi animation đã xong.

Cho phép lặp lại cùng Revision để audit/reapply candidate cùng dữ liệu. Nhưng nếu cùng Session/Epoch/Revision mà khác bRead hoặc Caption, từ chối SAME_REVISION_CONFLICT; thêm guard này trước ghi. Nó ngăn hai giá trị khác nhau cùng nhận một nhãn version. Với lần Present đầu AppliedRevision=0 nên không kích hoạt xung đột.

ReadPanelView chỉ trả bản sao LastApplied và bValid; kiểm bOpen, bPresentationValid, BoundHub hợp lệ. Không return pointer tới TextBlock. Đọc state trong bộ nhớ xác nhận dữ liệu được gán, **không** xác nhận ảnh cuối trên màn hình hoặc người dùng đã hiểu.

### 7.3. ClosePanel không xóa owner khác

ClosePanel nhận CallerHub, Session. Chỉ đóng nếu caller và session khớp; lặp sau đã đóng có thể trả ALREADY_CLOSED. Đặt bOpen=false trước các ghi UI, bPresentationValid=false, StateText về “KHÔNG CÒN PHIÊN”; xóa BoundHub và runtime fields. Caption nguồn vẫn giữ để authoring không bị phá.

Event EndPlay làm cleanup local cùng thứ tự, không gọi mutation lên Hub đang bị tháo dỡ. Nếu TextRender đã invalid thì bỏ thao tác text nhưng vẫn thu hồi cờ/ref local. [AActor::EndPlay, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor/EndPlay?application_version=5.5) là mốc removal cần xét ngoài một nút Close do người dùng bấm.

## 8. BP_PodHub: một giao dịch, một Pod

### 8.1. ValidateSource không sửa đầu vào

Hub kiểm bRuntimeStarted của chính Hub và hai Panel, ref hợp lệ, PanelA!=PanelB, LocalKey đúng A/B, Caption không rỗng, SourceRevision bằng Manager yêu cầu. Bắt đầu Hub.BeginPlay chỉ đặt bRuntimeStarted=true, không dùng thứ tự BeginPlay giữa các Actor để mở Panel.

Lấy Get Actor Transform của Hub. Dùng Inverse Transform Location đưa root world của từng Panel về hệ Hub; so với expected local vectors, sai số tối đa 1 cm. Kiểm chênh rotation local và scale theo phiếu nguồn: Panel root rotation trùng Hub rotation, scale 1, sai số góc 0.1 độ / scale 0.001. TextRender có rotation riêng không đi vào kiểm Actor root.

Các điểm số học này chỉ áp dụng fixture không scale. Nếu source có nonuniform scale hoặc Actor cha khác, báo UNSUPPORTED_TRANSFORM thay vì tự mở rộng công thức.

```text
ValidateSource(ExpectedRevision):
  valid Hub, PanelA, PanelB, root components
  bRuntimeStarted on all three
  exactly A and B; references distinct
  captions not empty; SourceRevision==ExpectedRevision
  Hub scale approximately1; no pitch/roll
  local positions/rotations/scales match source table
  no Panel already bound to another active Hub
  return SOURCE_VALID or named reason
```

Nếu một Hub bị trỏ PanelA sang Panel A của Pod kia, local coordinate thường đã sai; kể cả ai dời đồ cho vị trí khớp, ownership và reference checks lúc mở vẫn cần giữ. Không dùng riêng khoảng cách để chứng minh membership.

### 8.2. OpenPod: reserve rồi mở hai con

OpenPod nhận Manager caller, PodId, Session, ExpectedRevision. Chỉ State=Idle và không Busy. Manager phải đang Booting và Caller có self trong mapping candidate của đúng Pod; mapping này đã được dựng trước khi gọi OpenPod, nhưng Manager chưa Ready.

Đặt bBusy=true; ValidateSource. Khi chưa đạt, clear Busy và return REJECT, không mở con nào. Khi đạt, giữ ManagerRef/PodId/Session, PodEpoch=1, Revision=1, bReadA/B=false trong candidate mở. Chuyển Hub tạm vào trạng thái Open nhưng bBusy=true để callback không mutation.

Gọi OpenPanel A rồi B. Nếu B lỗi, gọi ClosePanel A với đúng Hub/session. Sau đó Hub chuyển Fault, không tự trở về Idle để thử lại trong cùng phiên. Trả lỗi và phần nào đã mở để Manager cleanup cả lab.

Nếu cả hai mở, tạo hai PanelView cùng pod/session/epoch/revision, Caption lấy từ source Panel tương ứng. Present A rồi B, đọc lại cả hai. Chỉ khi bValid và mọi field khớp candidate thì commit state Open, Busy=false, LastReason=OPENED. Lỗi Present/readback dẫn Fault, thu hồi hai con và return lỗi. Manager không được coi OpenPod.bAccepted là đủ nếu sau đó readback Hub không Open.

### 8.3. GuardCaller dùng chung

GuardCaller(CandidateManager, ExpectedSession, ExpectedEpoch, ExpectedRevision) kiểm:

1. Hub.State=Open, không Busy.
2. ManagerRef hợp lệ, caller==ManagerRef và Manager.State=Ready.
3. Manager.Mapping[PodId]==self, Session khớp và caller OwnerPC vẫn hợp lệ.
4. ExpectedEpoch và ExpectedRevision đúng state hiện tại.
5. SourceRevision và cấu hình Panel không đổi kể từ Open.
6. Cả Panel còn bound đúng Hub; mọi reference cần dereference đều valid.

Không tự tìm Manager mới nếu Manager cũ biến mất. Những nguyên nhân đó là lỗi ownership hoặc hết phiên, không phải cơ hội “tự sửa” bằng Actor đầu tiên trong world.

### 8.4. ReadLocalPanel và ResetPod

ReadLocalPanel nhận key A/B cùng caller và expected version. GuardCaller trước. Nếu cờ tương ứng đã true, trả ALREADY_READ và snapshot không đổi. Ngược lại bBusy=true, clone hai cờ thành CandidateReadA/B, đổi đúng một cờ, CandidateRevision=Revision+1. Không tăng Revision trên state chính trước khi trình bày.

ApplyCandidate tạo hai PanelView, gọi Present/readback như Open. Thành công commit cờ/revision, LastReason=READ_ACCEPTED; ReadCount tính từ hai bool, không giữ counter độc lập có thể lệch.

ResetPod cũng GuardCaller, tạo CandidateEpoch=PodEpoch+1, CandidateRevision=1, cả hai cờ=false. Dù đã trống vẫn cho reset như yêu cầu mở một epoch mới; báo RESET_ACCEPTED, không giả là no-op. Không sửa caption hoặc SourceRevision.

Nếu ApplyCandidate thất bại: Hub.State=Fault, Busy=false, LastReason chứa Panel/phase đầu lỗi; ClosePanel hai con theo owner. Commit state gameplay cũ không được gắn nhãn là snapshot mới đã thành công. ReadHubView trong Fault trả State=Fault và bStateConfirmed=false; Manager khóa lab, không tiếp tục Read từ state cũ.

### 8.5. Hàm chung không bị cắt ở happy path

```text
ApplyCandidate(EpochNew, RevisionNew, ReadANew, ReadBNew):
  build CandidateA and CandidateB from source captions
  A.Present(self,CandidateA) -> ResultA
  if not accepted -> FAIL(A_PRESENT)
  B.Present(self,CandidateB) -> ResultB
  if not accepted -> FAIL(B_PRESENT_AFTER_A)
  A.ReadPanelView -> ReadA, ValidA
  B.ReadPanelView -> ReadB, ValidB
  if not ValidA or not ValidB -> FAIL(READBACK_INVALID)
  compare all identity/version/key/caption/read/status fields
  if any mismatch -> FAIL(READBACK_MISMATCH)
  SUCCESS; caller commits the same candidate once
```

ClosePod nhận đúng Manager/session hoặc được gọi local từ EndPlay. Đặt State=Closed và Busy=true trước khi đóng con, xóa ManagerRef sau cùng, trả cleanup local. Không Destroy Panel hay Hub từ Manager: chúng thuộc nội dung Level, Manager chỉ kết thúc phiên hành vi của mình.

## 9. Manager: khám phá hữu hạn, mở đúng hai Pod

### 9.1. Khởi động từ PC, không tự chạy ở BeginPlay

BP_PodLabManager.BeginPlay chỉ đặt bRuntimeStarted=true, State=Booting và chờ BeginFromPC. PC do GameMode chọn; Default Pawn có thể None vì đây là lab camera tĩnh. Không bật input trên các Pod.

BP_PodLabPC.BeginPlay:

1. Get All Actors of Class BP_PodLabManager trong world hiện tại; yêu cầu đúng một.
2. Kiểm CameraRef trên Manager hợp lệ; Set View Target with Blend với BlendTime=0.
3. Create Widget WBP_PodLab với OwningPlayer=self, bind OnAction tới PC.HandleWidgetAction đúng một lần.
4. Bind Manager.OnViewChanged tới PC.ReceiveView; thêm Widget vào viewport.
5. Đặt Show Mouse Cursor=true, Input Mode Game and UI; Widget có đường focus rõ, không chặn nút Close.
6. Gọi Manager.BeginFromPC(self); khi bị từ chối, Widget báo setup lỗi, không tự chọn Manager khác.

Manager không nhận PC do Get Player Controller bên trong mọi hàm. Nó giữ đúng OwnerPC đã mở phiên. Không dùng Level Blueprint để nối lifecycle.

Theo [GetAllActorsOfClass, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/GetAllActorsOfClass?application_version=5.5), kết quả là các Actor thuộc class trong world; không có cam kết thứ tự. Fixture dùng truy vấn khởi tạo hữu hạn với đúng hai Hub, không biến nó thành truy vấn Tick cho world lớn.

### 9.2. BeginFromPC và TryDiscover

BeginFromPC chỉ nhận một lần: bStarted phải false, PC hợp lệ, CameraRef hợp lệ, expected revision không rỗng. Đặt bStarted=true trước thao tác tạo timer, lưu OwnerPC, BootStartTime=Get Game Time in Seconds, PulseCount=0. Tạo timer 0.25, looping=true, giữ handle; gọi TryDiscover một lần ngay.

Mỗi TryDiscover:

```text
TryDiscover:
  if State != Booting or bClosing -> return
  if invalid OwnerPC -> FailLab(OWNER_LOST)
  if GameTime-BootStartTime >5 -> FailLab(BOOT_TIMEOUT)
  Get All Actors Of Class BP_PodHub -> Hubs
  if Hubs.Length >2 -> FailLab(UNEXPECTED_HUB_COUNT)
  if Hubs.Length <2 -> return WAIT_HUBS
  if either Hub not RuntimeStarted or Panel not RuntimeStarted -> return WAIT_BEGINPLAY
  for each Hub:
    compare Actor transform to West and East specifications
    exactly one match required, distance<=2cm, angle<=0.5deg, scale tolerance0.001
    assign candidate slot; duplicate slot -> FailLab(DUPLICATE_SLOT)
  verify both slots filled by distinct Hubs
  each Hub.ValidateSource(ExpectedSourceRevision)
  non-wait source error -> FailLab(SOURCE_INVALID with reason)
  store candidate mapping West/East before OpenPod
  West.OpenPod(self,West,1,ExpectedSourceRevision)
  if rejected -> FailLab(WEST_OPEN_FAILED); return
  East.OpenPod(self,East,1,ExpectedSourceRevision)
  read back both Hub views
  verify Open, session1,epoch1,revision1,readcount0
  on any failure -> FailLab(OPEN_OR_READBACK_FAILED)
  State=Ready; Selected=West; ReadyStartTime=GameTime
  ActiveCaption="Chọn nhãn A hoặc B"; PublishCurrent()
```

So transform không chỉ so yaw bằng phép trừ trực tiếp; chuẩn hóa góc về miền ngắn nhất trước Abs để 180 và -180 tương đương. Pitch/roll cùng kiểm gần 0; scale so từng trục. Một Hub ở đúng X nhưng khác Y hoặc Z không được nhận.

Khi một Hub source lỗi, không bỏ nó khỏi kết quả rồi chờ Hub khác “đúng” xuất hiện. Count là đúng class của fixture; nguồn sai cần report. Không spawn Hub dự phòng để đạt số lượng hai.

### 9.3. Pulse: audit chứ không sửa thế giới

[Set Timer by Event, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/K2_SetTimerDelegate?application_version=5.5) là cơ chế gọi event; bài giữ một handle cho một Manager. Đếm PulseCount là đếm callback ứng dụng, không phải frame hay công việc streaming.

Pulse tăng count, kiểm Now hữu hạn và không đi lùi. Nếu >800 thì CloseLab(CAPACITY_LIMIT). Nếu Booting gọi TryDiscover. Nếu Ready và Now-ReadyStartTime>=180 thì CloseLab(TIME_LIMIT) trước xử lý thêm input. Timer không tự reset hạn khi chọn Pod hoặc Reset.

Trong Ready, mỗi Pulse kiểm OwnerPC, hai HubRefs, mapping transform nguồn và AuditHub. AuditHub đọc snapshot hai Panel và so state đã commit, source revision/caption, positions local, identity/session/epoch/revision. Không Present lại để che sai khác; mismatch dẫn FailLab(AUDIT_MISMATCH). Không Publish mỗi Pulse khi không đổi, tránh làm ViewSerial vô nghĩa.

FailLab giữ first failure, đặt State=Fault, khóa input và clear timer trước khi ClosePod cả hai mapping. Nó công bố terminal Fault một lần, không gọi CloseLab để che reason thành Closed. ReadHubView trả bản sao state; bStateConfirmed chỉ true khi Open và AuditHub đạt, còn Fault/Closed luôn false.

### 9.4. SubmitAction và route theo mapping

SubmitAction nhận CallerPC, Action, ExpectedSession, ExpectedViewSerial. Trước hết kiểm State=Ready, không closing, CallerPC==OwnerPC, OwnerPC hợp lệ, Session và ViewSerial khớp LastView. REJECT không tăng CommandSerial và không đổi Selected.

Với envelope hợp lệ, tăng CommandSerial một lần. SelectWest/East chỉ đổi Selected và xóa ActiveCaption cũ; nếu đã chọn thì trả ALREADY_SELECTED, không tạo tiến độ. ReadA/B lấy Hub theo Selected, đọc view mới và kiểm trùng view đã công bố, rồi gọi ReadLocalPanel với version của view ấy. ResetSelected gọi ResetPod tương tự.

Hub trả bAccepted=true khi state được commit. Nếu ALREADY_READ, Manager giữ cờ/revision và trả no-op reason; CommandSerial vẫn ghi lệnh đã qua cổng Manager, không được gọi đó là số lần đọc mới. WRONG_* hoặc Hub.Fault khiến Manager.FailLab. Không lặp lệnh mutation sau lỗi.

```text
On accepted Read A at West:
  West before = epoch1/revision1/read00
  East before = epoch1/revision1/read00
  call only Mapping[West].ReadLocalPanel(A,...)
  West after must = epoch1/revision2/read10
  East after must equal East before exactly
  ActiveCaption = Caption A from the accepted West Panel view
  PublishCurrent with both snapshots

On accepted Reset West:
  West after = epoch2/revision1/read00
  East must remain equal its prior snapshot
  ActiveCaption = "Đã mở lại tiến độ cụm West"
```

Manager còn kiểm Pod không được nhắm giữ nguyên trước–sau mutation. Nếu East đổi trong lệnh West, khóa lab với CROSS_POD_MUTATION thay vì chỉ vẽ East trở lại. Đây là bằng chứng lỗi cần giữ lại.

CloseLab là action đặc biệt được PC gọi kể cả lỗi setup để thu hồi UI. Nó không cần version mới nhất để người dùng thoát, nhưng vẫn cần đúng OwnerPC nếu owner đã thiết lập.

## 10. Snapshot, HUD và cleanup có quyền sở hữu

### 10.1. Widget không giữ Actor con

WBP_PodLab có sáu nút: West, East, ReadA, ReadB, ResetSelected, Close. Hiển thị State, Selected, SourceRevision, hai dòng tiến độ và ActiveCaption. Mỗi button gọi OnAction(Action, CachedSession, CachedViewSerial) trong Widget. PC là listener, route tới Manager. Widget không nhận HubRef hoặc PanelRef.

PC đặt ExpectedSession=1 trước BeginFromPC. ReceiveView của PC kiểm Sender==ManagerRef, cùng Session, ViewSerial không lùi. Nó lưu bản sao rồi gọi Widget.ApplySnapshot. ApplySnapshot cập nhật toàn bộ TextBlock và enabled state từ một snapshot, không binding getter chạy ngầm tới Actor.

[Event Dispatchers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6) cung cấp bind/call/unbind. Trong fixture, bind trên instance cụ thể và giữ đúng event để unbind lúc đóng; không dùng Unbind All trên một dispatcher có thể còn listener khác.

Phím 1/2/A/B/R/Escape của PC có cùng đường SubmitAction như Widget. Không có một đường phím tắt sửa cờ trực tiếp. Khi gõ text ở UI nếu có thêm sau này, phải giải quyết focus để phím A/B không bị hiểu nhầm; bản nền không có ô nhập liệu.

### 10.2. PublishCurrent và log

PublishCurrent chỉ dùng view đã readback hợp lệ. Tăng ViewSerial, xây ST_LabView một lần, lưu LastView, gọi dispatcher kèm Sender=self. State Fault/Closed có bActionsEnabled=false và ActiveCaption trung tính; không tiếp tục hiển thị caption đã chọn như kết quả còn xác nhận.

Log dùng Print String với Print to Log bật, gồm:

```text
Session / CommandSerial / Action / Selected
SourceRevision / Hub identity for this run
West epoch/revision/read bits
East epoch/revision/read bits
Result / Reason / State
DataAudit / VisualObservation
```

Identity Actor trong log chỉ là dữ kiện chẩn đoán một lượt, không khóa bền vững và không dùng tên đó làm route. Bài không tạo file lưu game hoặc gửi telemetry ra dịch vụ ngoài.

### 10.3. Close và EndPlay

CloseLab đầu tiên đặt bClosing=true, State=Closed, khóa action, clear timer bằng handle. Đóng Hub West/East nếu ref còn valid và thuộc phiên; chỉ đóng tài nguyên gameplay, không Destroy Level content. LastView terminal có reason và CleanupObserved riêng. Publish terminal một lần nếu OwnerPC/Widget còn sống, sau đó PC unbind Manager và Widget.

PC.Remove UI theo owner, gọi Remove From Parent cho chính Widget đã tạo, xóa ref, phục hồi input mode phù hợp màn hiện tại. Ở lab standalone, có thể trả Input Mode Game Only và Show Mouse Cursor=false trước thoát. Không gọi console thoát ứng dụng; Close chỉ kết thúc lab và giữ cảnh đứng yên.

Manager.EndPlay clear handle và cleanup local idempotent, không đòi Widget còn tồn tại. Hub/Panel.EndPlay tự thu hồi cờ/ref local kể cả Manager đang mất. Mọi public mutation nhìn State Closed/Fault hoặc owner invalid phải từ chối. Thứ tự tháo dỡ không được biến thành reason ghi đè first failure.

Dùng [Clear and Invalidate Timer by Handle, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UKismetSystemLibrary/K2_ClearAndInvalidateTimerHandle?application_version=5.5) cho handle Manager sở hữu. Chỉ giảm bActionsEnabled không dừng callback.

## 11. Nghiệm thu từ source tới hành vi độc lập

### 11.1. Trình tự dựng và cổng bàn giao

Dựng Enum/struct trước Panel, Hub rồi Manager/PC/Widget. Compile từng class, sửa error node/pin cụ thể trước Play. Tạo nguồn sau khi class và reference rõ, đặt hai placement, audit host rồi mới thử BeginFromPC.

Bàn giao bốn lớp bằng chứng:

| Lớp | Câu hỏi | Chưa đủ nếu chỉ có |
|---|---|---|
| Nguồn | Hai placement có cùng source và sửa nguồn lan đúng? | Hai hình giống nhau |
| Transform | Pivot/local/world có khớp bảng? | Kéo cụm thấy gần đúng |
| Runtime | Hai Pod có state/version độc lập? | Một caption đúng |
| Vòng đời | Close/lỗi đã thu hồi quyền và timer? | Nút không bấm được |

R01 và R02 chạy ở các world mới, ExpectedSourceRevision tương ứng. Đừng đổi expected string giữa một phiên đang Open rồi lấy mismatch làm lỗi engine. Các ca phá source/placement phải khôi phục nền trước ca tiếp.

### 11.2. Ma trận ca độc lập

Tất cả Observed hiện **NOT RUN**. Mỗi ca bắt đầu từ source/host đã audit, world mới, trừ khi cột điều kiện ghi chuỗi. PASS chỉ thuộc tiêu chí của hàng, không bù hàng khác.

| Mã | Điều kiện / thao tác | Expected cần kiểm |
|---|---|---|
| L01 | Mở R01 chuẩn | Hai Pod Open e1/r1/00; selected West |
| L02 | R01, ReadA West | West10/r2; East00/r1; caption A đúng |
| L03 | Sau L02 ReadA West lặp | ALREADY_READ, version/cờ không đổi |
| L04 | R01, SelectEast rồi ReadB | East01/r2; West00/r1 |
| L05 | Đọc cả A/B tại West | West11/r3, Count2; East không đổi |
| L06 | Sau L05 Reset West | West e2/r1/00; East giữ nguyên |
| L07 | Sau reset gửi command mang e1 | Hub STALE_EPOCH, không mutation |
| L08 | Gọi SubmitAction bằng ViewSerial cũ | REJECT trước CommandSerial |
| L09 | Dời placement East +10 cm Y | SetupError transform, không Ready |
| L10 | Hub source PanelA=PanelB | Source invalid; không mở nửa phiên |
| L11 | Sai LocalKey của Panel B | Source invalid, không tự đổi key |
| L12 | Caption B rỗng | SetupError, không dùng caption mặc định |
| L13 | Thêm Hub thứ ba cùng class vào host | UNEXPECTED_HUB_COUNT |
| L14 | Manager kỳ vọng R02 nhưng nguồn R01 | Source revision mismatch rõ |
| L15 | B làm Present lỗi sau A | Hub Fault, Manager khóa, không commit mới |
| L16 | Hủy một Panel trong lúc Ready | Audit hoặc action phát hiện mất, Fault |
| L17 | Đóng lab, sau đó gọi Read | Closed, không thêm mutation/snapshot |
| L18 | Để Ready tới 180 game seconds | TIME_LIMIT, timer/input bị thu hồi |
| L19 | OwnerPC mất trong Ready | Cleanup an toàn, không tìm PC mới |
| L20 | Sửa source R01→R02 đúng mục5 | Cả hai cùng nội dung R02, transform giữ |
| L21 | Quay East180 theo bảng | Root positions đúng, LocalKey không đổi |
| L22 | Dùng bản map riêng với hai source khác | Audit phân biệt, không báo chung nguồn |

L15 là ca chèn lỗi có kiểm soát: trong bản Blueprint test riêng, tạo Boolean bRejectPresentForTest ở Panel B, mặc định false và ghi TestRevision. Chỉ bật nó trong L15, không làm một nút UI production có thể tùy tiện phá transaction. Sửa xong phải khôi phục class nền và audit source trước ca khác.


## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả có thể có | Cách sửa cụ thể |
|---|---|---|
| Chỉ một cụm đổi caption sau lưu | Hai placement trỏ hai source hoặc edit chưa được commit; sửa tay cụm kia che lỗi nguồn | Kiểm asset path, context và source readback trước; khôi phục ca cùng một nguồn |
| East có Panel A ở phía “sai” | Suy key từ trái/phải màn hình sau quay khiến route nhầm Panel | Dùng LocalKey và bảng world; không đổi A/B để khớp mắt nhìn |
| Dời cả cụm làm Panel lệch | Pivot/scale sai hoặc con đã được bù riêng khiến cùng local key không còn tới vị trí đã hứa | Audit gốc Hub, source local và placement; sửa đúng lớp rồi tạo revision |
| GetAllActors trả East trước nên tiến độ đảo | Dùng thứ tự mảng làm identity, UI gán nhầm Pod | Match đủ transform và unique slot trước Open, không Sort bằng tên tự sinh |
| Manager ref con mất trong runtime | Bám Actor bao/editor reference ngoài hợp đồng runtime làm route lệnh tới đối tượng không còn hợp lệ | Khám phá Hub hữu hạn; kiểm source/ownership, không giữ Level Instance Actor làm state |
| Lệnh West làm East đổi màu/cờ | Reference chéo hoặc state/material toàn cục khiến tiến độ Pod không đích thay đổi ngoài ý định | Kiểm nguồn, owner hai chiều, before/after Pod không đích và L02/L04; giữ lỗi thay vì vẽ lại East |
| Cùng Revision nhưng hai nội dung khác | Thiếu xung đột version nên cùng nhãn dữ liệu nhận hai nghĩa | SAME_REVISION_CONFLICT trước ghi; Fault khi readback không khớp |
| Một Panel lỗi nhưng Hub vẫn báo đã đọc | Commit trước trình bày/readback; giao diện nửa mới bị công bố là thành công | Candidate trước, kiểm cả hai, lỗi thì Fault/Close và giữ first reason |
| Mở Play đôi lúc thiếu Panel | Dựa thứ tự BeginPlay hoặc world sai cấu hình khiến nguồn chưa sẵn sàng bị nhận nhầm là hỏng hoặc mở nửa phiên | Chờ readiness hữu hạn, giữ WAIT khác SOURCE_INVALID; không Delay tùy tiện |
| Đóng UI nhưng log audit còn tăng | Chỉ ẩn Widget để timer Manager còn quyền, tạo snapshot sau khi người dùng tưởng đã thoát | Đóng phiên trước, clear đúng handle, unbind đúng owner, kiểm L17/L18 |
| Thêm hàng trăm Pod rồi nói ít tốn hơn | Đồng nhất nguồn dùng lại với chi phí thấp khiến quyết định ngân sách không có dữ liệu hỗ trợ | Đo workload cụ thể riêng; lab hai Pod không là benchmark hay cam kết draw call |

Mỗi hàng là giả thuyết khoanh vùng, không phải nguyên nhân đã đo. Giữ input, revision và trường hợp lỗi trước khi thay một biến. Không làm bảng xanh bằng cách bỏ một Pod khỏi mapping hoặc tự đổi expected revision lúc đang chạy.

## 13. Bài thực hành

Mỗi đề bắt đầu từ dữ kiện riêng. Thứ tự đi từ tính transform và phạm vi sửa tới version, lỗi nửa transaction và tổng hợp hồ sơ. Nộp bảng dữ kiện → quyết định → lý do/giới hạn trước khi mở đáp án; bài 1 kèm phép tính, bài 5 kèm cổng bằng chứng tiếp theo. Không cộng dồn biến thể giữa các đề.

### Bài 1 — Kiểm tọa độ sau quay

Một placement có Hub=(1000,200,0), yaw=180, scale 1. Hai Panel vẫn ở local (-150,100,0) và (150,100,0). Tính world root của chúng và khoảng cách A–B. Có thể dùng chữ “bên trái màn hình” để nhận diện A không?

### Bài 2 — Chọn phạm vi sửa

Hai placement đang cùng source. Đội nội dung muốn thay Caption B cho cả hai, nhưng chỉ muốn tiến độ West trở về trống. Nêu hai thao tác khác lớp, field thay đổi và bằng chứng phải giữ. Không dùng thay source cho một reset runtime.

### Bài 3 — So snapshot trước và sau

Đầu vào: West e2/r4/read11, East e1/r2/read01. Reset West được nhận. Candidate/readback đều thành công. Viết after chính xác của cả hai Pod. Sau đó command cũ mang West e2/r4 tới Hub: quyết định gì, vì sao?

### Bài 4 — Xử lý lỗi nửa transaction

ReadA West có CandidateRevision=2. Panel A đã APPLIED, Panel B trả MISSING_SINK. Hub gameplay trước đó r1/read00. Người dựng muốn chỉ sửa TextBlock HUD thành read10 rồi tiếp tục. Lập bảng state công bố, cleanup, evidence và điều kiện thử lại.

### Bài 5 — Đánh giá hồ sơ bàn giao

Hồ sơ có: ảnh hai cụm giống nhau, một log West10/East00 không ghi Session, ảnh đổi material mặc định của BP_PodPanel và số FPS không metadata. Đội báo “Level Instance tái sử dụng đúng, hai Pod độc lập và nhanh hơn”. Với từng kết luận, nêu phần nào được hỗ trợ, còn thiếu gì và ca kiểm tối thiểu tiếp theo. Nộp ba hàng nguồn chung / cách ly tiến độ / chi phí, mỗi hàng có bằng chứng hiện có, mức kết luận và hành động kiểm. Nếu cả L02 và L20 sau đó đạt nhưng chưa có phép đo chi phí, có được duyệt cả ba lời khẳng định không?

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

**Bài 1.** Quay 180 đưa A thành (150,-100,0), B thành (-150,-100,0); cộng Hub được A=(1150,100,0), B=(850,100,0). Khoảng cách vẫn 300 cm. Trái/phải màn hình còn phụ thuộc camera; identity phải là key và reference đã match, không vị trí trên ảnh.

**Bài 2.** Đổi Caption B trên Actor instance trong Level nguồn, tăng SourceRevision và kiểm source commit cùng hai placement ở world mới. Reset West là lệnh runtime của Hub West, tăng riêng PodEpoch, Revision về 1 và cờ00. Source/caption không bị reset, East không đổi. Hai thao tác không chứng minh nhau; giữ hồ sơ L20 và L06 riêng.

**Bài 3.** West e3/r1/read00; East e1/r2/read01 giữ nguyên. Command e2/r4 bị STALE_EPOCH; không tăng revision hoặc đổi cờ. Không so riêng số revision4 với1 vì epoch đã khác. Reset được nhận tạo phiên con mới, không “lùi” cùng một version.

**Bài 4.** Không commit r2/read10 như thành công. Hub Fault với reason B_PRESENT_AFTER_A/MISSING_SINK, thu hồi hai Panel theo owner; Manager Fault khóa mutation và công bố dữ liệu không còn xác nhận. Lưu result A/B, before/candidate, session/epoch/revision và first failure. Sửa sink trên nguồn/test revision, khôi phục baseline rồi dùng world mới; không repaint HUD để giả transaction thành công.

**Bài 5.** Ảnh chỉ hỗ trợ sự giống nhau trong góc quan sát; chưa chỉ ra source asset. Log thiếu identity/version chỉ gợi ý state bất đối xứng, chưa gắn với thao tác. Đổi class material không cô lập source edit. FPS vô metadata không so được chi phí. Kiểm L20 với source property, L02/L04/L06 với before/after đúng phiên và cleanup L17; câu hỏi hiệu năng cần thiết kế đo riêng có điều kiện, không suy từ số Actor nguồn. Bảng kết luận giữ ba cổng độc lập: nguồn chung cần asset/context và source propagation; cách ly cần before/after cùng Session và Pod identity; chi phí cần workload, môi trường và đại lượng đo đã định. L02/L20 đạt chỉ hỗ trợ phạm vi của hai ca ấy, không xác nhận chi phí hay tự thay kiểm chiều East→West và cleanup. Chưa đo thì ghi NOT MEASURED và hoãn kết luận “nhanh hơn”, không gộp thành một PASS tổng.
</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao SourceRevision không thể dùng thay PodEpoch?
2. Tại sao Hub chờ bRuntimeStarted của Panel thay vì giả định BeginPlay đã xong theo thứ tự Outliner?
3. Khi host dùng Embedded, tại sao API gameplay của lab nằm ở Hub thay vì Actor bao Level Instance?
4. GetAllActors trả đúng hai Hub có đủ để mở phiên chưa?
5. Readback của LastApplied có chứng minh người dùng nhìn thấy chữ đúng không?
6. Những kết luận nào còn NOT RUN nếu mới dựng xong đặc tả và đọc tài liệu Epic?

<details>
<summary>Đáp án tự kiểm tra và lý do</summary>

1. SourceRevision định danh dữ liệu authoring dùng chung. PodEpoch định danh tiến độ một Pod trong phiên runtime. Hai trường có vòng đời và phạm vi khác nhau; reset một Pod không sửa nguồn.
2. Nguồn không có cam kết thứ tự giữa Actor cho logic của bài. Cổng readiness và deadline làm rõ đang chờ hay setup hỏng, không lấy một khoảng Delay đoán làm chứng cứ đủ.
3. Hợp đồng lab không dựa vào sự tồn tại runtime của bao editor. Hub giữ logic tự chứa và không cần Level Blueprint nguồn hay reference host serialize xuyên ranh giới.
4. Chưa. Cần match transform duy nhất, nguồn/ref/key đúng, owner hợp lệ, mở hai Hub và readback cả hai. Count không chứng minh identity.
5. Không. Nó kiểm bộ dữ liệu mà hàm đã gán. Render, camera, font/material và khả năng đọc/hiểu còn cần quan sát; một bool APPLIED không thay ảnh hay thử người dùng.
6. Compile, runtime init/mutation/cleanup, source propagation được quan sát trong Editor thật, cooked behavior và mọi số đo hiệu năng chưa thực hiện đều chưa xác nhận. Oracle tính tay và kế hoạch có thể bàn giao đúng tên của chúng.
</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] H1 và phạm vi là tái sử dụng cụm bằng Level Instance, không chỉ sao chép mesh.
- [ ] Source asset, source revision, class revision và engine version được ghi riêng.
- [ ] Nguồn có đúng Hub, hai Panel và inventory mesh; không PC/Manager/lighting toàn cảnh.
- [ ] Pivot ở Hub nguồn, hai placement cùng source, scale 1 và transform đúng bảng.
- [ ] Source references không trỏ ra host; host không lưu reference trực tiếp vào Actor con.
- [ ] Lab không phụ thuộc Actor bao Level Instance hoặc Level Blueprint nguồn ở runtime.
- [ ] Context và instance property nguồn của R01/R02 được kiểm, không nhầm class default.
- [ ] Discovery hữu hạn và match slot duy nhất; không dùng thứ tự GetAllActors hay tên sinh tự động.
- [ ] Open, Read và Reset có owner/session/epoch/revision guards.
- [ ] Candidate/readback trước commit; nửa presentation lỗi đi Fault có reason.
- [ ] Ca bất đối xứng và reset từng bên chứng minh cách ly đúng phạm vi.
- [ ] Close, timeout và EndPlay thu hồi input, dispatcher, timer và ref đúng owner.
- [ ] DataAudit khác VisualObservation; mọi hàng chưa chạy giữ NOT RUN.
- [ ] Không có tuyên bố tự giảm draw call, tối ưu bộ nhớ hoặc streaming đã được đo.
- [ ] Mỗi cổng bàn giao có evidence cùng source revision/Session; không ghép ảnh và log khác lượt.
- [ ] Nửa presentation lỗi giữ ResultA/ResultB và first failure, không repaint HUD để báo commit thành công.

## 16. Tài liệu tham khảo

Các liên kết dưới đây đã đối chiếu khi soạn; engine project thực tế chưa được biết. Kiểm đúng phiên bản cài đặt trước khi diễn giải một khác biệt UI hoặc API.

- [Level Instancing — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-instancing-in-unreal-engine?application_version=5.6): nguồn chung, quy trình Editor và các ranh giới Level Behavior/Packed Level Actor.
- [GetAllActorsOfClass — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/GetAllActorsOfClass?application_version=5.5): phạm vi class/world của discovery.
- [Event Dispatchers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6): bind, call và unbind của đường snapshot.
- [AActor::EndPlay — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor/EndPlay?application_version=5.5): cleanup khi Actor bị tháo khỏi level.
