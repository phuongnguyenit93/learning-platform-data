# AIController và cách giao quyền điều khiển cho nhân vật tự động

> **Trọng tâm:** Có một nhân vật trong level, có một AIController và có quan hệ điều khiển hợp lệ là ba điều khác nhau. Bài này dựng một hướng dẫn viên tại quầy bảo tàng ảo, nhận quyền điều khiển, tự chuyển lời giới thiệu qua ba hiện vật cố định, tạm dừng rồi bàn giao lại.
>
> **Nguyên tắc cốt lõi:** Chỉ chạy hành vi khi Controller đang điều khiển đúng Pawn đã kiểm tra. Mọi lần mất quyền phải dừng công việc do Controller sở hữu và làm rõ dữ liệu hiển thị nào không còn hiệu lực.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt Actor, Pawn, Character, Controller, AIController và PlayerController trong một luồng điều khiển cụ thể.
- Giải thích AI Controller Class và Auto Possess AI quyết định điều gì, không đồng nhất cấu hình class với instance đang điều khiển.
- Tạo và xác minh cặp Controller–Pawn bằng cả hai chiều tham chiếu.
- Dùng On Possess làm mốc tiếp nhận một Pawn, thay vì giả định BeginPlay luôn cung cấp một Pawn sẵn sàng.
- Tổ chức hành vi tự động có timer, trạng thái, cổng chấp nhận lệnh và đường dọn dẹp khi nhả quyền hoặc kết thúc vòng đời.
- Dựng một sản phẩm Blueprint hoàn chỉnh, ghi được bằng chứng cấu hình, quan hệ điều khiển và hành vi mà không dùng chuyển động làm phép kiểm thay thế.

## 1. Bối cảnh và phạm vi

Trong gian bảo tàng ảo, nhân vật G1 đứng tại quầy hướng dẫn. Khi người vận hành bấm **Giao quyền**, một AIController được gắn với G1. Bấm **Bắt đầu / tiếp tục**, hướng dẫn viên tự lần lượt giới thiệu ba hiện vật: bản đồ, đồng hồ và bình gốm. Bấm **Tạm dừng** giữ nguyên nội dung; **Nhả quyền** dừng lượt và trả bảng về trạng thái trung tính.

Ba điểm giới thiệu là ba mục nội dung cố định, không phải các đích di chuyển. Nhân vật đứng yên có chủ đích. Nhờ vậy, người học có thể chứng minh possession và vòng đời hành vi trước khi thêm NavMesh, MoveTo, Behavior Tree hoặc animation phức tạp. Một nhân vật đi được chưa chắc do đúng Controller điều khiển; một nhân vật đứng yên cũng chưa chắc chưa được possess.

Bài dùng Blueprint và graph mô tả bằng văn bản. Các hàm như EnsureGuideInitialized hoặc PublishCurrent là hàm do người học tạo theo đặc tả, không phải tên node có sẵn của engine. Tên node engine được ghi riêng ở những nơi sử dụng. Không có project đã biên dịch hay kết quả chạy Unreal đi kèm; mọi hàng kiểm thử runtime khởi đầu là **NOT RUN**.

Phạm vi là một người dùng, một world Standalone, một G1, một AIController do sản phẩm quản lý và một giao diện vận hành. Không thiết kế điều khiển mạng, theo dõi người dùng, thiết bị ngoài đời hay điều hướng tự trị. Nhân vật và hiện vật đều là dữ liệu trong trò chơi.

## 2. Ai là đối tượng, ai là bên ra quyết định?

### 2.1. Actor, Pawn và Character

Actor là đối tượng có thể được đặt hoặc sinh trong world. Một Actor trưng bày bình gốm không tự trở thành đối tượng mà Controller possess được. Pawn là lớp dành cho thực thể có thể được Controller điều khiển. Character kế thừa Pawn và có những thành phần hỗ trợ nhân vật như capsule và CharacterMovement.

G1 dùng Character để người học thấy quan hệ quen thuộc trong một game. Tuy nhiên, bài không gọi Add Movement Input, không phát lệnh đường đi và không dùng CharacterMovement để chạy nội dung. Mesh có thể là nhân vật cách điệu hoặc hình trang trí đơn giản; hình đẹp không tham gia hợp đồng possession.

Một Widget cũng không phải Pawn. Việc người dùng bấm nút trên widget là ý định gửi tới bộ điều phối; không có thao tác possess widget.

### 2.2. Controller không phải mesh vô hình đi cạnh nhân vật

| Quan hệ | Câu hỏi nó trả lời | Không chứng minh |
|---|---|---|
| Attachment | Transform nào phụ thuộc transform nào? | Ai đang điều khiển Pawn |
| Owner | Actor được gán Owner nào? | Cặp possession hợp lệ |
| Controller của Pawn | Pawn đang do Controller nào điều khiển? | Hành vi riêng của sản phẩm đã khởi động |
| Pawn của Controller | Controller đang nắm Pawn nào? | UI đã nhận đúng dữ liệu mới |
| Timer đang hoạt động | Callback đã được đăng ký còn hoạt động không? | Callback đã chạy đủ hoặc đúng Pawn |

### 2.3. AIController khác PlayerController

PlayerController là phía gắn với người chơi, nhận và chuyển ý định của người chơi trong kiến trúc game. AIController thực hiện chính sách tự động cho Pawn. Trong sản phẩm này, PlayerController chỉ giữ giao diện vận hành và camera quan sát; AIC_MuseumGuide điều khiển G1.

### 2.4. Cấu hình là khả năng, possession là trạng thái hiện tại

AI Controller Class trên Pawn chọn class mặc định khi engine cần tạo AIController theo đường hỗ trợ tương ứng. Field này không phải tham chiếu tới một Controller đang sống. Auto Possess AI chọn hoàn cảnh tự tạo/giao điều khiển, chẳng hạn Pawn có sẵn trong level hoặc được spawn trong lúc chạy.

[APawn, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APawn?application_version=5.5) liệt kê cả AIControllerClass, AutoPossessAI và AutoPossessPlayer. Vì thế, khi có hai Pawn cùng Blueprint nhưng khác hoàn cảnh sinh, không nên chỉ nhìn class mặc định rồi cho rằng cả hai có cùng Controller.

Sản phẩm chính chọn **manual possession**: Auto Possess AI = Disabled, Auto Possess Player = Disabled. Bộ điều phối tạo đúng một AIC và gọi Possess một cách tường minh. AI Controller Class vẫn đặt là AIC_MuseumGuide để metadata của Pawn rõ ràng, nhưng sản phẩm không dựa vào việc field đó tự sinh instance.

## 3. Thời điểm giao quyền và nguồn sự thật

### 3.1. BeginPlay không phải lời hứa “Get Pawn luôn hợp lệ”

BeginPlay là mốc Actor bắt đầu tham gia gameplay. Nó không phải hợp đồng rằng tất cả Actor khác đã BeginPlay, mọi tham chiếu cấp level đã được gán, hoặc Controller đã possess đúng Pawn. Thứ tự tạo Actor và đường spawn có thể làm lộ giả định sai này.

Trong bài, BeginPlay của AIC không khởi động lời giới thiệu. On Possess tiếp nhận Pawn được truyền vào, kiểm quan hệ và gọi một hàm khởi tạo có thể lặp an toàn trên Pawn. Việc khởi tạo dữ liệu thuần này không cần chờ một UI đã được tạo.

### 3.2. Cặp tham chiếu hai chiều

Với C là AIC_MuseumGuide, P là G1, điều kiện BindingOK của bài là:

```text
IsValid(C)
IsValid(P)
C.GetPawn() == P
P.GetController() == C
C.CachedGuide == P
C.State thuộc BoundPaused hoặc Touring
```

Một reference CachedGuide còn hợp lệ không chứng minh C vẫn điều khiển P. Sau một lần bàn giao, Actor cũ có thể vẫn sống và vẫn có thể gọi hàm Blueprint trên P. Vì thế, ApplyGuideSnapshot ở phía Pawn cũng kiểm lại quan hệ trước khi chấp nhận dữ liệu.

### 3.3. Possess là yêu cầu thay đổi quan hệ, không có bool thành công thay thế readback

[Possess, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AController/Possess?application_version=5.5) là BlueprintCallable và BlueprintAuthorityOnly. Hàm này thuộc Controller, nhận Pawn đích, và chỉ thực hiện phía có authority theo hợp đồng API. Không coi pin exec chạy qua là bằng chứng mọi hậu điều kiện của ứng dụng đều đạt.

Sau Possess, manager đọc C.GetPawn, P.GetController và C.State. Chỉ nhận thành công khi đúng cặp và State=BoundPaused. Nếu cặp khớp nhưng controller báo Faulted, đó là possession đã xảy ra nhưng khởi tạo sản phẩm không đạt. Hai loại lỗi cần được báo khác nhau.

### 3.4. On Possess không tự tạo toàn bộ hệ hành vi

On Possess là mốc để Blueprint phản ứng với một Pawn vừa nhận. Nó không bắt buộc phải chạy Behavior Tree, tạo Blackboard hay bắt đầu timer riêng của sản phẩm. Trong AIC_MuseumGuide, mốc này chỉ chuẩn bị dữ liệu và đặt BoundPaused; người dùng phải bấm Start.

Epic có [bStartAILogicOnPossess](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/AAIController/bStartAILogicOnPossess?application_version=5.5) và [bStopAILogicOnUnposses](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/AAIController/bStopAILogicOnUnposses?application_version=5.5). Những cờ về AI logic này không thay cho việc quản lý timer tùy biến, widget reference hoặc biến CachedGuide của bài. Bài không tạo Behavior Tree/Brain task; timer của bài có chủ sở hữu và đường clear riêng.

## 4. Sản phẩm mẫu: Museum Guide Ownership Lab

### 4.1. Tài sản và trách nhiệm

Dựng một map L_GuideOwnership với camera cố định, quầy và G1. Bảng vận hành hiển thị hai cột: **quan hệ đọc lại** và **nội dung hướng dẫn viên**. Người học nhìn được trường hợp quan hệ đã đúng nhưng hành vi đang dừng.

| Tài sản | Lớp gốc | Vai trò |
|---|---|---|
| BP_MuseumGuide | Character | G1, giữ bản sao hiển thị đã được chấp nhận |
| AIC_MuseumGuide | AIController | Quyền điều khiển, lịch giới thiệu và dọn timer |
| BP_GuideDesk | Actor | Điều phối lệnh, tạo C, readback, tạo UI |
| WBP_GuideDesk | UserWidget | Nút bấm và hiển thị snapshot; không possess |
| E_GuideState | Enum | Detached, BoundPaused, Touring, Faulted |
| S_GuideView | Struct | Dữ liệu chữ, serial và trạng thái được công bố |
| S_GuideReport | Struct | Bản ghi quan hệ và chẩn đoán |
| BP_GuideGameMode | GameModeBase | PlayerController quan sát, không auto possess G1 |

Ba hiện vật có thể là ba static mesh trang trí cạnh quầy. Chúng không làm mục tiêu truy vấn. Catalog của controller gồm dữ liệu cố định bên dưới, không đọc Actor theo tên trong world.

| Index | ExhibitId, kiểu Name | Tiêu đề | Nội dung mẫu |
|---:|---|---|---|
| 0 | map-room | Bản đồ gian trưng bày | Ba vùng màu giúp nhận biết bố cục gian bảo tàng ảo. |
| 1 | clock-room | Đồng hồ trang trí | Hình kim là chi tiết minh họa, không phải thời gian hệ thống. |
| 2 | ceramic-room | Bình gốm cách điệu | Màu và họa tiết là dữ liệu giới thiệu của hiện vật ảo. |

Khoảng chuyển nội dung là 4.0 giây game time. Đây là thông số sản phẩm chọn, không phải thời gian engine đảm bảo chính xác trên mọi frame. Ca nghiệm thu kiểm thứ tự và quan hệ, không yêu cầu callback phải tới đúng từng millisecond.

### 4.2. Cấu hình scene

G1 có Capsule và CharacterMovement như Character cơ sở. Đặt trên sàn ngang, không overlap các mesh khác. Mesh trang trí không simulate physics. Không gọi lệnh di chuyển trong bất kỳ graph nào của fixture; tắt tick trên các Blueprint nếu không dùng. CharacterMovement có thể Disable Movement cho fixture đứng yên này; điều đó không ngăn possession hoặc lời giới thiệu.

Đặt G1.Auto Possess AI=Disabled và Auto Possess Player=Disabled. AI Controller Class=AIC_MuseumGuide. Trên instance đã đặt trong level, kiểm lại các field có thể bị override; không chỉ xem Class Defaults.

BP_GuideGameMode dùng PlayerController thông thường và SpectatorPawn làm Default Pawn Class. Camera của sản phẩm là một CameraActor riêng. Người vận hành không điều khiển G1; manager sẽ set view target tới CameraActor và đặt chế độ UI Only. SpectatorPawn của người chơi là thực thể khác, không dùng trong bất kỳ phép cast Guide nào.

Đặt đúng một BP_GuideDesk, gán biến instance Guide=G1 và ViewCamera tới camera. Không dùng Get All Actors Of Class rồi lấy phần tử 0: cách đó che lỗi nhiều instance và không bảo vệ được danh tính đích.

### 4.3. Dữ liệu snapshot

```text
S_GuideView
  Epoch: Integer
  Sequence: Integer
  State: E_GuideState
  ExhibitIndex: Integer
  ExhibitId: Name
  Title: Text
  Body: Text

S_GuideReport
  CommandSerial: Integer
  ControllerName: String
  GuideName: String
  ControllerPawnName: String
  PawnControllerName: String
  State: E_GuideState
  BindingOK: Boolean
  TimerActive: Boolean
  Epoch: Integer
  Sequence: Integer
  AdvanceCount: Integer
  Reason: Name
```

Name dùng cho mã kiểm định, Text dùng nội dung người đọc. Tên Actor trong report chỉ hỗ trợ chẩn đoán; so sánh object reference mới quyết định cặp có khớp. Không so chuỗi “G1” rồi cho một Actor trùng tên quyền cập nhật.

Epoch là số phiên/biến cố quyền do C tăng; Sequence là số lần thử publish trong phiên. Chúng gắn dữ liệu với nguồn và thứ tự, không tự hủy timer hoặc thay thiết kế authority. Tên Actor chỉ để đọc log; quyền được so bằng object reference.

### 4.4. Máy trạng thái và các cổng

```mermaid
flowchart TD
    A[Scene sẵn sàng] --> B[Desk đọc G1 và PC]
    B --> C{Cấu hình hợp lệ}
    C -->|Không| D[Report ConfigError]
    C -->|Có| E[Tạo một AIC]
    E --> F[Lệnh Giao quyền]
    F --> G{Hai phía đều chưa bận}
    G -->|Không| H[REJECT không đổi quyền]
    G -->|Có| I[Possess G1]
    I --> J[On Possess kiểm Pawn]
    J --> K{Quan hệ và dữ liệu đúng}
    K -->|Không| L[Faulted và dừng timer]
    K -->|Có| M[BoundPaused]
    M --> N[Lệnh Start]
    N --> O[Publish nội dung và timer]
    O --> P{Callback còn BindingOK}
    P -->|Có| Q[Chuyển mục cố định]
    Q --> P
    P -->|Không| L
    O --> R[Pause hoặc Release]
    R --> S[Clear timer]
    S --> T{Release}
    T -->|Không| M
    T -->|Có| U[Un Possess và Detached]
```

Manager không tự cướp Pawn đang có Controller khác. Nếu Guide.GetController không rỗng và không phải C của sản phẩm, Attach trả PAWN_BUSY. Nếu C đang nắm Pawn khác, trả CONTROLLER_BUSY. Đây là chính sách bảo thủ của fixture, không phải khẳng định API Possess tự áp dụng chính sách đó cho mọi game.

### 4.5. Tại sao tách thành ba nơi?

Pawn chỉ giữ khả năng thể hiện một snapshot hợp lệ. Controller sở hữu chính sách thứ tự và nhịp giới thiệu. Desk sở hữu UI cùng vòng đời instance C. Nếu đưa tất cả vào Level Blueprint, ví dụ ngắn hơn nhưng khó chỉ ra ai phải clear timer khi nhả quyền.

Tách Start khỏi On Possess cho phép nghiệm thu độc lập: AC-02 kiểm quan hệ và BoundPaused; AC-03 mới kiểm Touring. Giữ các mục nội dung tĩnh loại bỏ lỗi pathfinding khỏi bài về quyền điều khiển. Chọn một controller sống xuyên suốt phiên UI còn giúp thấy Un Possess không đồng nghĩa Destroy Actor.

### 4.6. Đường bàn giao đầu-cuối và lý do thiết kế

Đầu vào cố định là G1 đứng yên, một Desk được gán reference tường minh, camera riêng, catalog ba mục và Interval=4.0. Đầu ra cần dựng gồm các class/struct ở bảng 4.1, graph đầy đủ ở mục 5–8, UI bảy ô, hai timer có chủ sở hữu và hồ sơ AC-01–AC-18. Không nghiệm thu bằng việc nhìn mesh hoặc thấy một dòng chữ đã xuất hiện.

| Quyết định | Vì sao phù hợp tình huống | Đánh đổi và cách kiểm lại |
|---|---|---|
| Một Desk sinh một C, G1 thuộc scene | Phân biệt quyền tạo/hủy instance với quyền điều khiển Pawn | Phải giữ đúng Return Value; EndPlay chỉ hủy C do Desk tạo, không xóa G1 |
| Nhận Pawn qua On Possess rồi đọc hai chiều | Loại giả định BeginPlay đã có đúng Pawn và cache luôn còn đúng | Mỗi callback cần guard mới; report phải cùng cặp object và cùng thời điểm |
| BoundPaused tách khỏi Touring | Chứng minh quan hệ trước, lịch tự động sau | Cần nút Start và hai ca AC-02/03 riêng; có nội dung chưa đồng nghĩa timer đang chạy |
| Pawn giữ snapshot, Desk sở hữu UI | Widget không truy cập một Actor cũ để tự suy trạng thái | RefreshUI phải thay toàn bộ ô, kể cả placeholder khi thiếu C hoặc G1 |
| Một handle cho mỗi lịch, clear ở nhiều đường kết thúc | Nhả quyền, mất Pawn và kết thúc world không phải cùng một sự kiện | Clear lặp phải không tạo công việc mới; xác nhận riêng TourTimer và RefreshTimer |

Một vòng bàn giao hợp lệ đi qua **cấu hình scene → tạo C → Attach/readback → Start/callback → Pause/resume → Release → kết thúc phiên**. Ở mỗi cổng, ghép CommandSerial, Epoch, Sequence và object đang sống với hành động vừa thực hiện. Sequence có thể tăng do callback giữa hai lần chụp, nên một ảnh trước/sau không đủ quy thay đổi cho click lặp; cần report theo cùng ngữ cảnh của AC-04/05.

Ngoại lệ là một phần của sản phẩm: cặp khác đang giữ quyền phải dừng ở PAWN_BUSY hoặc CONTROLLER_BUSY mà không nhả bên ngoài; Interval sai có thể tạo quan hệ nhưng khởi tạo Faulted, nên Desk chỉ thu hồi đúng cặp mình vừa tạo. Khi Guide bị hủy, giữ log của lượt cũ làm bằng chứng lịch sử, dừng Tour và thay UI thành GUIDE_MISSING; không dùng snapshot cũ để công bố BindingOK mới.

Người nhận cần ba lớp bằng chứng độc lập: cấu hình và revision của scene; quan hệ đọc lại cùng State/timer; nội dung theo đúng Epoch/Sequence. Graph chưa chạy chỉ được ghi đã rà soát tĩnh. Thiếu runtime thì giữ NOT RUN, không điền expected vào observed hoặc lấy một ca thành công bù ca lỗi.

## 5. Dựng BP_MuseumGuide: chỉ chấp nhận người đang điều khiển

### 5.1. Biến và hàm tối thiểu

Trong BP_MuseumGuide tạo biến bGuideInitialized=false, LastWriter kiểu Controller Object Reference=None và View kiểu S_GuideView. Biến View là bản sao để đọc, không phải nơi AIController đọc ngược lại chính sách Tour. Không để UI sửa trực tiếp View.

Tạo các hàm EnsureGuideInitialized, ApplyGuideSnapshot, ClearGuideView và ReadGuideView. Khai báo các input/output trước, compile các Blueprint phụ thuộc rồi mới nối graph để tránh lẫn node thiếu signature với lỗi runtime. Hàm ReadGuideView chỉ trả bản sao struct, không có exec thay đổi trạng thái.

| Hàm | Input | Output | Trách nhiệm |
|---|---|---|---|
| EnsureGuideInitialized | Không | Ready, Reason | Khởi tạo dữ liệu local một lần |
| ApplyGuideSnapshot | Writer: Controller, Incoming: S_GuideView | Accepted, Reason | Xác minh quyền rồi thay View |
| ClearGuideView | Writer: Controller, ReasonCode: Name | Cleared | Xóa dữ liệu do đúng writer cũ công bố |
| ReadGuideView | Không | Snapshot: S_GuideView | Trả bản sao để Desk hiển thị |

EnsureGuideInitialized không spawn Actor, không lấy PlayerController, không tạo widget và không phát timer. Lần đầu đặt View về Detached, Epoch=0, Sequence=0, ExhibitIndex=-1, ExhibitId=None, Title=“Chưa có hướng dẫn viên tự động”, Body=“Chọn Giao quyền để bắt đầu.”; LastWriter=None rồi bGuideInitialized=true. Những lần sau không reset View. Ready=true và Reason=READY.

Có thể gọi EnsureGuideInitialized trong BeginPlay của Pawn để chuẩn bị phần hiển thị, nhưng controller vẫn gọi nó từ On Possess. Vì hàm idempotent, hai nơi không làm mất trạng thái. Đây là cách loại bỏ phụ thuộc thứ tự BeginPlay cho dữ liệu local, không phải bảo đảm mọi hệ thống phức tạp đều có thể khởi tạo tùy lúc.

### 5.2. ApplyGuideSnapshot kiểm quan hệ trước dữ liệu

Graph phải dùng các nhánh Is Valid trước khi dereference Writer. Không ghép một chuỗi AND có Get Pawn của reference có thể None rồi trông chờ việc đánh giá Boolean sẽ tự bảo vệ.

```text
ApplyGuideSnapshot(Writer, Incoming):
  Accepted = false
  Reason = INVALID_WRITER
  if Writer không IsValid: return

  if self không HasAuthority:
    Reason = AUTHORITY_REQUIRED
    return

  CurrentController = GetController(self)
  WriterPawn = GetPawn(Writer)
  if CurrentController != Writer hoặc WriterPawn != self:
    Reason = WRITER_NOT_CONTROLLER
    return

  gọi EnsureGuideInitialized
  if không Ready:
    Reason = GUIDE_NOT_READY
    return

  if Incoming.State không phải BoundPaused và không phải Touring:
    Reason = BAD_VIEW_STATE
    return

  if Incoming.Epoch <= 0 hoặc Incoming.Sequence <= 0:
    Reason = BAD_SERIAL
    return

  if Incoming.ExhibitIndex < 0 hoặc Incoming.ExhibitIndex > 2:
    Reason = BAD_EXHIBIT_INDEX
    return

  if Incoming.ExhibitId không khớp ID cố định của index:
    Reason = BAD_EXHIBIT_ID
    return

  if LastWriter == Writer:
    if Incoming.Epoch < View.Epoch:
      Reason = OLD_EPOCH
      return
    if Incoming.Epoch == View.Epoch và
       Incoming.Sequence <= View.Sequence:
      Reason = OLD_SEQUENCE
      return

  LastWriter = Writer
  View = Incoming
  Accepted = true
  Reason = VIEW_ACCEPTED
```

“ID cố định của index” có thể triển khai bằng Select Name với ba giá trị mục 4.1; nó không phụ thuộc tìm kiếm Actor. Tiêu đề và Body do catalog trong controller cung cấp, nhưng mã index/ID phải khớp để report không ghép “đồng hồ” với dữ liệu bình gốm.

### 5.3. ClearGuideView không xóa dữ liệu của người tiếp nhận mới

Clear là thao tác khác Apply. Nó dùng để thu hồi phần hiển thị của một writer cũ, không công bố một mục Touring mới.

```text
ClearGuideView(Writer, ReasonCode):
  Cleared = false
  if Writer không IsValid: return
  if LastWriter != Writer: return

  CurrentController = GetController(self)
  if IsValid(CurrentController) và CurrentController != Writer:
    return

  View = struct trung tính:
    Epoch = 0
    Sequence = 0
    State = Detached
    ExhibitIndex = -1
    ExhibitId = None
    Title = "Nội dung tự động đã dừng"
    Body = chuỗi giải thích từ ReasonCode
  LastWriter = None
  Cleared = true
```

Kiểm Controller hiện tại bảo vệ trường hợp Pawn đã thuộc người mới nhưng callback cũ tới muộn. Nếu quyền đã chuyển, writer cũ không được xóa View của người mới. Khi Controller hiện tại None, clear vẫn được chấp nhận nếu LastWriter đúng; đây là đường dọn sau Un Possess.

ReasonCode ánh xạ thành Text ngắn qua Select: RELEASED → “Đã nhả quyền”; BINDING_LOST → “Quan hệ điều khiển không còn hợp lệ”; CONTROLLER_END → “Bộ điều khiển đã kết thúc”; VIEW_REJECTED → “Dữ liệu công bố bị từ chối”. Mã ngoài bảng dùng “Nội dung đang chờ kiểm tra”. Không hiển thị một reference đã bị hủy để lấy tên trong lúc dựng câu.

Nếu Pawn đang EndPlay, không cần cố ghi vào widget từ Pawn. Pawn không sở hữu widget; Desk tự hiển thị “Guide không còn tồn tại” khi reference mất hiệu lực. Mục tiêu của cleanup là chặn công việc sai và làm rõ trạng thái, không đảm bảo một Actor đang rời world vẫn còn phải vẽ thêm frame cuối.

## 6. Dựng AIC_MuseumGuide: sở hữu phiên và lịch

### 6.1. Khai báo trạng thái

AIC_MuseumGuide kế thừa AIController, không phải PlayerController. Tạo các biến sau:

| Biến | Kiểu | Giá trị đầu | Ý nghĩa |
|---|---|---|---|
| State | E_GuideState | Detached | Trạng thái ứng dụng |
| CachedGuide | BP_MuseumGuide ref | None | Pawn đã được kiểm tra |
| TourTimer | TimerHandle | Invalid | Timer do AIC sở hữu |
| Epoch | Integer | 0 | Số phiên/biến cố quyền |
| Sequence | Integer | 0 | Số lần publish trong phiên |
| ExhibitIndex | Integer | 0 | Index nội dung hiện hành |
| AdvanceCount | Integer | 0 | Số callback chuyển mục đã được nhận |
| Interval | Float | 4.0 | Giây game time giữa các chuyển mục |
| LastReason | Name | NONE | Chẩn đoán gần nhất |
| bEnding | Boolean | false | Không nhận công việc khi EndPlay |

Dữ liệu catalog được trả bằng hàm GetCatalogRow(Index), dùng Switch on Int cho 0,1,2, trả Found, Id, Title và Body. Các literal đúng bảng 4.1. Default của Switch trả Found=false, Id=None và Text rỗng. Không dùng modulo để “chữa” một index hỏng ngay tại hàm đọc; lỗi dữ liệu cần lộ ra thay vì tự đổi thành nội dung khác.

### 6.2. GuardRelation dùng trước mọi lệnh hành vi

Tạo function GuardRelation, output OK, Reason và GuideOut. Hàm không đổi State. Nó kiểm theo thứ tự, trả ở nhánh sai đầu tiên:

1. bEnding=false và HasAuthority=true.
2. State thuộc BoundPaused hoặc Touring.
3. CachedGuide IsValid.
4. Get Pawn của self == CachedGuide.
5. Get Controller của CachedGuide == self.

Trả GuideOut=CachedGuide chỉ ở nhánh OK. Cách này khiến Start, Pause, Publish và callback dùng chung một hợp đồng. Một hàm có reference đầu ra không làm reference đó hợp lệ mãi; caller dùng ngay trong luồng đồng bộ và kiểm lại ở lần gọi sau.

### 6.3. On Possess chỉ chuẩn bị và xác minh

Thêm Event On Possess trong AIC, dùng Pawn từ pin sự kiện. Không lấy nhân vật người chơi để thay cho pin này. Graph không chứa Delay hoặc gọi UI.

```text
Event On Possess(PossessedPawn):
  Clear and Invalidate Timer by Handle(TourTimer)
  Epoch += 1
  Sequence = 0
  AdvanceCount = 0
  ExhibitIndex = 0
  CachedGuide = None
  State = Faulted
  LastReason = POSSESS_PREFLIGHT

  if bEnding hoặc không HasAuthority:
    LastReason = AUTHORITY_OR_ENDING
    return

  Cast PossessedPawn to BP_MuseumGuide -> Candidate
  if cast fail:
    LastReason = WRONG_PAWN_CLASS
    return

  if GetPawn(self) != Candidate:
    LastReason = PAWN_MISMATCH
    return
  if GetController(Candidate) != self:
    LastReason = CONTROLLER_MISMATCH
    return

  Candidate.EnsureGuideInitialized -> Ready
  if không Ready:
    LastReason = GUIDE_NOT_READY
    return

  if Interval < 0.25 hoặc Interval > 30:
    LastReason = BAD_INTERVAL
    return

  CachedGuide = Candidate
  State = BoundPaused
  LastReason = BOUND_PAUSED
  gọi PublishCurrent
```

Khoảng Interval là chính sách kiểm đầu vào của bài. Sản phẩm không cần chấp nhận 0 hoặc giá trị quá nhỏ. Bản cấu hình chuẩn giữ 4.0; một ca kiểm lỗi có thể cố ý đổi về 0 và phải được khôi phục trước ca khác.

Event BeginPlay của AIC chỉ có thể ghi log “Controller đã tham gia world”; không xóa State/CachedGuide nếu On Possess đã chuẩn bị chúng. Giá trị đầu được khai báo trong Class Defaults. Không nối một chuỗi Set State Detached trong BeginPlay rồi vô tình ghi đè kết quả possession.

### 6.4. PublishCurrent tạo snapshot, không cho UI tự dựng policy

Tạo function PublishCurrent output Published và Reason:

```text
PublishCurrent:
  Published = false
  GuardRelation -> OK, GuideOut, Reason
  if không OK:
    EnterFault(Reason)
    return

  GetCatalogRow(ExhibitIndex) -> Found, Id, Title, Body
  if không Found:
    EnterFault(BAD_CATALOG_INDEX)
    return

  Sequence += 1
  Incoming = S_GuideView(
    Epoch, Sequence, State, ExhibitIndex, Id, Title, Body)
  GuideOut.ApplyGuideSnapshot(self, Incoming) -> Accepted, ApplyReason

  if không Accepted:
    EnterFault(VIEW_REJECTED)
    Reason = ApplyReason
    return

  LastReason = PUBLISHED
  Published = true
  Reason = PUBLISHED
```

BoundPaused vẫn có một mục hiện hành để người vận hành xem. UI hiển thị cả State nên không nhầm nội dung đang giữ với lịch đang chạy. Lúc mới possess, mục đầu tiên có thể đã hiển thị nhưng TimerActive=false; đó là kết quả đúng của AC-02.

### 6.5. StartTour và PauseTour

StartTour và PauseTour trả Accepted/Reason. Nếu GuardRelation không đạt, trả Accepted=false cùng mã lỗi và không đăng ký timer; khi đã có lịch cũ nhưng mất quan hệ, gọi EnterFault để dừng nó. StartTour được Desk gọi từ nút Bắt đầu / tiếp tục. Hàm GuardRelation trước, nếu State=Touring trả ALREADY_TOURING và không đổi timer, index, Sequence hay AdvanceCount. Không reset khoảng đếm ở mỗi lần nhấp lặp.

Nếu State=BoundPaused, clear handle cũ trước để trạng thái timer sạch. Đặt State=Touring, gọi PublishCurrent; nếu Published=false thì dừng. Dùng Set Timer by Event với Event=AdvanceTour, Time=Interval, Looping=true, Initial Start Delay giữ mặc định tương ứng Time hoặc đặt tường minh Interval nếu node phiên bản đang dùng có pin đó. Lưu Return Value vào TourTimer. Kiểm Is Timer Active by Handle; nếu false, EnterFault(TIMER_NOT_ACTIVE). LastReason=TOUR_STARTED chỉ khi cổng này qua.

PauseTour gọi GuardRelation. Nếu đã BoundPaused trả ALREADY_PAUSED mà không tăng Sequence. Nếu đang Touring, clear/invalidate TourTimer, đặt BoundPaused, PublishCurrent để báo trạng thái mới, trả TOUR_PAUSED khi publish đạt. Index và AdvanceCount được giữ. Khi Start lại, người đọc nhìn mục hiện hành đủ một Interval mới rồi mới chuyển sang mục kế tiếp.

### 6.6. Callback AdvanceTour

AdvanceTour là Custom Event không có input, nối với timer. Nó không giữ một Pawn local từ lúc tạo timer để dùng mãi về sau.

```text
Custom Event AdvanceTour:
  if State != Touring: return
  GuardRelation -> OK, Reason
  if không OK:
    EnterFault(Reason)
    return

  AdvanceCount += 1
  ExhibitIndex = (ExhibitIndex + 1) modulo 3
  PublishCurrent -> Published
  if không Published: return

  LastReason = TOUR_ADVANCED
```

### 6.7. EnterFault là đường dừng an toàn, không là đường hồi phục ngầm

Tạo function EnterFault(ReasonIn):

1. Clear and Invalidate Timer by Handle cho TourTimer.
2. Lưu OldGuide=CachedGuide vào local; đặt State=Faulted và LastReason=ReasonIn.
3. Nếu OldGuide IsValid, gọi ClearGuideView(self, ReasonIn).
4. Không spawn Controller/Pawn mới, không tự Possess lại và không gọi PublishCurrent từ EnterFault.
5. Giữ CachedGuide để report chẩn đoán nếu reference vẫn hợp lệ; GuardRelation sẽ từ chối vì State=Faulted.

## 7. Nhả quyền và kết thúc vòng đời

### 7.1. PrepareRelease trước khi gọi Un Possess

Tạo function PrepareRelease trên C để manager dùng trong đường nhả quyền bình thường. Nó clear/invalidate TourTimer, nếu State=Touring thì đặt BoundPaused, giữ nguyên index, rồi LastReason=RELEASING. Hàm này không gọi PublishCurrent và không đổi quan hệ Controller–Pawn.

Sau đó manager mới gọi node Un Possess trên C. [AController::UnPossess, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AController/UnPossess?application_version=5.5) là thao tác nhả Pawn, không phải Destroy Actor. Controller có thể tiếp tục sống để nhận lại cùng một G1 ở phiên mới.

### 7.2. On Un Possess thu hồi cache của phiên cũ

Trong AIC thêm Event On Un Possess, dùng pin UnpossessedPawn làm dữ kiện sự kiện. Nó giúp không phải đoán Pawn cũ bằng Get Pawn sau khi quan hệ đã thay đổi. Chuẩn hóa graph như sau:

```text
Event On Un Possess(UnpossessedPawn):
  Clear and Invalidate Timer by Handle(TourTimer)
  OldGuide = CachedGuide
  CachedGuide = None
  Epoch += 1
  Sequence = 0
  State = Detached
  LastReason = UNPOSSESSED

  if OldGuide IsValid:
    OldGuide.ClearGuideView(self, RELEASED)
```

ClearGuideView tự kiểm LastWriter và Controller hiện tại. Do vậy, đường cleanup không ghi đè nội dung của người tiếp nhận khác. Event này không tạo widget, không Restart Tour và không gọi Possess trở lại.

### 7.3. Pawn bị hủy khác nhả quyền chủ động

API Un Possess mô tả riêng việc Pawn bị hủy được xử lý qua đường PawnDestroyed. Không dùng một giả định duy nhất “On Un Possess chắc chắn là callback duy nhất ở mọi đường destroy” làm nền cho dọn tài nguyên tùy biến.

Desk bind OnDestroyed của G1. Khi sự kiện tới, nó gọi StopTourForMissingPawn trên C còn hợp lệ rồi đặt Guide=None. Hàm StopTourForMissingPawn chỉ clear/invalidate timer, CachedGuide=None, State=Faulted, LastReason=GUIDE_DESTROYED. Không dereference Pawn đã hủy, không cố Un Possess lần nữa và không tự spawn lại nhân vật.

Nếu engine đã thực hiện một phần cleanup trước đó, việc clear handle lặp lại vẫn không tạo timer mới. Nếu callback timer tới sau khi reference mất hiệu lực nhưng trước report UI tiếp theo, GuardRelation cũng từ chối. Không quy định thứ tự log EndPlay/OnDestroyed/On Un Possess cố định cho mọi engine version; nghiệm thu trạng thái cuối và không có publish hợp lệ trên Pawn chết.

### 7.4. EndPlay của Controller

Trong Event EndPlay của AIC: bEnding=true, clear/invalidate TourTimer, lưu OldGuide nếu còn hợp lệ, CachedGuide=None, State=Detached, LastReason=CONTROLLER_END. Thử ClearGuideView(self, CONTROLLER_END) trên OldGuide hợp lệ; guard phía Pawn quyết định có được clear hay không.

## 8. Dựng BP_GuideDesk và giao diện vận hành

### 8.1. Biến và các hàm của Desk

Tạo Guide: BP_MuseumGuide ref và ViewCamera: CameraActor ref, đều Instance Editable. Tạo Controller: AIC_MuseumGuide ref=None, Widget: WBP_GuideDesk ref=None, bClosing=false, bReady=false, CommandSerial=0 và RefreshTimer: TimerHandle.

Các hàm RequestAttach, RequestStart, RequestPause, RequestRelease, RequestInspect trả Accepted và Reason để UI/report thể hiện ý định có được nhận không. Tạo thêm hai hàm thử nghiệm DebugRemoveGuide và DebugRemoveController chỉ dùng trong map học tập. Chúng không nằm trong đường vận hành bình thường, và sau ca phá vòng đời phải dừng phiên rồi chạy lại scene nền.

Desk không chọn Actor bằng tag hay tên. Reference Guide được gán từ instance level; Controller được lấy từ Return Value của đúng Spawn Actor From Class. Không có đường Get All Actors rồi dùng Actor đầu tiên.

### 8.2. BeginPlay của Desk

Blueprint triển khai theo thứ tự:

1. bReady=false, kiểm Guide và ViewCamera IsValid; gọi Guide.EnsureGuideInitialized.
2. Kiểm HasAuthority trên Desk; nếu false báo AUTHORITY_REQUIRED và không spawn C.
3. Đọc Guide.GetController; nếu đã có Controller, báo GUIDE_NOT_EMPTY_AT_SETUP. Đây thường là dấu hiệu auto possession chưa tắt hoặc một graph khác đã lấy quyền.
4. Lấy Get Player Controller 0 và kiểm IsValid. Nếu không có thì báo PLAYER_CONTEXT_MISSING, không tạo UI có Owning Player rỗng rồi tiếp tục.
5. Spawn Actor From Class với class AIC_MuseumGuide, transform Identity; kiểm Return Value và gán Controller. Vị trí spawn của C không gán quyền cho G1.
6. Kiểm Controller.GetPawn=None và State=Detached. Bind OnDestroyed của Guide và Controller tới hai sự kiện xử lý riêng.
7. Create Widget WBP_GuideDesk, Owning Player=PC đã kiểm tra; gán DeskRef qua input Expose on Spawn. Kiểm widget hợp lệ, Add to Viewport.
8. Set View Target with Blend trên PC tới ViewCamera, Blend Time=0; Show Mouse Cursor=true; Set Input Mode UI Only với widget cần focus.
9. bReady=true; đặt timer RefreshUI mỗi 0.25 giây, lưu handle RefreshTimer; gọi RefreshUI ngay.

Các lỗi giữa chừng không đi tiếp với reference thiếu. Gọi CleanupSetupFailure: bClosing=true, unbind các OnDestroyed đã bind để handler không tạo thêm cập nhật lúc thu hồi, rồi clear RefreshTimer; nếu Widget hợp lệ thì Remove From Parent; nếu Controller do Desk vừa tạo còn hợp lệ thì PrepareRelease rồi Destroy Actor; gán các reference sở hữu về None; giữ bReady=false và Print String mã lỗi một lần để chẩn đoán.

CleanupSetupFailure không Destroy Guide vì G1 là Actor được scene sở hữu, không phải Actor do Desk sinh. Một lỗi UI không cho phép xóa cả scene để thử lại.

Không thay bReady từ false sang true bằng một timer retry ngầm sau lỗi cấu hình; sửa fixture và chạy lại phiên. Timer 0.25 giây thuộc Desk và chỉ đọc/hiển thị. Timer 4 giây thuộc C và thay nội dung tự động. Sau Release, timer UI vẫn có thể chạy để báo Detached; vì vậy “vẫn thấy UI cập nhật report” không có nghĩa timer Tour chưa được clear.

### 8.3. RequestAttach: không chiếm quyền ngoài ý muốn

Ở đầu mọi Request, tăng CommandSerial cho ý định mới và kiểm bReady=true, bClosing=false. Những guard IsValid phải có nhánh exec trước phép đọc. Với Attach, sau các guard dùng graph sau:

```text
RequestAttach:
  Accepted = false
  kiểm Guide và Controller đều IsValid
  nếu sai -> MISSING_INSTANCE, RefreshUI, return

  P = Guide
  C = Controller
  PawnNow = GetPawn(C)
  ControllerNow = GetController(P)

  if PawnNow == P và ControllerNow == C:
    if C.State thuộc BoundPaused hoặc Touring:
      Accepted = true
      Reason = ALREADY_BOUND
      RefreshUI
      return
    Reason = EXISTING_BINDING_FAULTED
    RefreshUI
    return

  if IsValid(PawnNow):
    Reason = CONTROLLER_BUSY
    RefreshUI
    return

  if IsValid(ControllerNow):
    Reason = PAWN_BUSY
    RefreshUI
    return

  gọi Possess trên C, In Pawn=P
  đọc lại C.GetPawn và P.GetController
  if cả hai khớp và C.State == BoundPaused:
    Accepted = true
    Reason = ATTACH_ACCEPTED
  else:
    Reason = ATTACH_READBACK_FAILED
    nếu C.GetPawn == P và P.GetController == C:
      C.PrepareRelease
      C.UnPossess
  RefreshUI
```

### 8.4. Start, Pause và Release

RequestStart/RequestPause kiểm reference C, Guide và cặp hai chiều như bước đầu RequestAttach. Nếu sai, Accepted=false và báo NOT_OUR_BINDING; không gọi hàm hành vi trên reference cache cũ. Nếu đúng, gọi C.StartTour hoặc C.PauseTour, lấy mã trả về rồi RefreshUI. C vẫn tự GuardRelation vì nó có thể được gọi từ nơi khác.

RequestRelease xử lý như sau:

- Nếu C không hợp lệ, trả CONTROLLER_MISSING.
- Nếu C.GetPawn=None và Guide không do C điều khiển, trả ALREADY_RELEASED; clear timer riêng của C bằng PrepareRelease nếu cần và đặt trạng thái Detached qua đường reset local có kiểm tra không còn Pawn.
- Nếu C.GetPawn là Pawn khác, trả CONTROLLER_BUSY, không nhả Pawn ngoài fixture.
- Nếu Guide hợp lệ và cặp hai chiều đúng, gọi PrepareRelease rồi Un Possess trên C.
- Đọc lại: C.GetPawn=None; nếu Guide còn hợp lệ thì Guide.GetController phải khác C. Đạt thì Accepted=true/RELEASE_ACCEPTED; không đạt thì RELEASE_READBACK_FAILED.

Để triển khai nhánh ALREADY_RELEASED rõ ràng, thêm hàm FinalizeDetachedIfEmpty trên C: nếu GetPawn còn IsValid thì trả false; ngược lại clear timer, CachedGuide=None, State=Detached, LastReason=ALREADY_RELEASED rồi trả true. Hàm không tăng Epoch và không công bố View. Không dùng nó để xóa cờ lỗi của một cặp đang sống.

Nút Inspect chỉ tăng CommandSerial và gọi RefreshUI; nó không chữa cấu hình, không attach, không resume. Người học có thể kiểm chứng việc “quan sát” không thay trạng thái bằng cách bấm Inspect hai lần và so Epoch/Sequence/AdvanceCount.

### 8.5. UI và đường dữ liệu một chiều

WBP_GuideDesk chứa năm nút chính BtnAttach, BtnStart, BtnPause, BtnRelease, BtnInspect. Một vùng TestLifecycle có BtnRemoveGuide và BtnRemoveController, ghi rõ “Ca thử mất vòng đời; chạy lại phiên sau khi dùng”. Mỗi OnClicked kiểm DeskRef IsValid rồi gọi đúng hàm tương ứng; widget không giữ Controller hoặc Pawn reference riêng.

Tạo TextBlocks T_Command, T_Binding, T_State, T_Timer, T_Serial, T_Title và T_Body. Tạo hàm ApplyDeskView nhận các Text hoặc một struct giao diện do bạn định nghĩa. Chỉ hàm này SetText toàn bộ các ô. Không dùng UMG binding truy cập sâu vào Guide.GetController mỗi frame, vì nó dễ dereference reference đã mất và làm phép đọc phân tán.

RefreshUI trên Desk đọc một report từ C nếu C hợp lệ, đọc View từ Guide nếu Guide hợp lệ, rồi tạo một snapshot giao diện. Nếu Guide mất, Title/Body luôn là thông báo GUIDE_MISSING, không giữ nội dung đồng hồ từ lần trước. Nếu Controller mất, hiển thị CONTROLLER_MISSING dù Pawn có thể còn giữ bản sao View; nội dung cũ không được trình bày như một lịch đang sống.

ReadStatus trên C tạo S_GuideReport bằng cách lưu local PawnNow=GetPawn, Cached=CachedGuide, rồi đọc Controller của Cached chỉ nếu Cached IsValid. BindingOK đúng công thức mục 3.2. TimerActive dùng Is Timer Active by Handle(TourTimer), không suy từ State=Touring. Desk đặt CommandSerial của mình vào bản sao report trước hiển thị.

Một report tối thiểu khi mới attach, theo thiết kế chứ chưa đo:

```text
Command=Attach
Accepted=true Reason=ATTACH_ACCEPTED
C=AIC_MuseumGuide_... P=G1
C.Pawn=G1 P.Controller=AIC_MuseumGuide_...
State=BoundPaused BindingOK=true TimerActive=false
Epoch=1 Sequence=1 AdvanceCount=0
Exhibit=map-room
ObservedRuntime=NOT RUN cho đến khi thật sự chạy
```

### 8.6. Hai ca hủy và EndPlay của Desk

DebugRemoveGuide: kiểm bReady, Guide IsValid; lưu tên chẩn đoán trước, gọi Destroy Actor trên Guide. Trong HandleGuideDestroyed, đặt Guide=None, nếu C IsValid gọi StopTourForMissingPawn, rồi RefreshUI. Khi handler được gọi giữa EndPlay toàn level và bClosing=true, chỉ bỏ reference; không tạo UI hay timer mới.

DebugRemoveController: gọi PrepareRelease trên C nếu hợp lệ rồi Destroy Actor. HandleControllerDestroyed đặt Controller=None, RefreshUI nếu chưa bClosing. C.EndPlay tự clear công việc của mình; UI không cố gọi nó sau khi reference mất hiệu lực.

Event EndPlay của Desk:

```text
bClosing = true
bReady = false
Clear and Invalidate Timer by Handle(RefreshTimer)
Unbind các delegate OnDestroyed đã bind nếu object còn IsValid
if Controller IsValid:
  Controller.PrepareRelease
  if Guide IsValid và đúng cặp hai chiều:
    Controller.UnPossess
  Destroy Actor(Controller)  // instance do Desk tạo
Controller = None
if Widget IsValid:
  Remove From Parent(Widget)
Widget = None
```

Không Destroy G1 hoặc camera từ EndPlay của Desk. Trong một scene ứng dụng thật, khôi phục Input Mode/camera trước đó cũng cần có chủ sở hữu và hợp đồng; map lab kết thúc cùng phiên nên không tuyên bố đã xử lý mọi chuyển menu/travel.

## 9. Một lượt kiểm tra đầu-cuối

Dựng các class/struct/enum theo dependency trước, compile từng Blueprint để sửa lỗi type/signature. Sau đó gán đúng Guide và ViewCamera vào Desk, kiểm chế độ auto trên instance G1 và mở map với GameMode đã chọn.

Thực hiện một lượt nền trong PIE Standalone:

1. Quan sát UI trước Attach: C sống, C.GetPawn=None, G1.GetController=None, State=Detached, timer Tour inactive.
2. Bấm Attach: kiểm hai tham chiếu khớp, State=BoundPaused, catalog map-room được công bố nhưng chưa tự chuyển.
3. Chờ dài hơn một Interval trong world đang chạy: index không đổi khi BoundPaused. Đây là phép kiểm “chưa Start”, không là benchmark.
4. Bấm Start: TimerActive=true, State=Touring, item hiện hành giữ hoặc được publish lại theo recipe.
5. Quan sát ba lần callback có cùng Epoch, Sequence tăng, index đi 0→1→2→0; AdvanceCount tăng từng lần được nhận.
6. Bấm Pause: TimerActive=false, BindingOK=true, nội dung giữ nguyên. Chờ một khoảng đủ quan sát trong cùng world time, không có Sequence mới do Tour.
7. Bấm Start: tiếp tục từ index đang giữ, một Interval mới rồi chuyển; không quay về đầu như một phiên possession mới.
8. Bấm Release: C vẫn sống nhưng không có Pawn; G1 không còn Controller C, View trung tính, không có nội dung tự động mới.
9. Attach lại: Epoch mới, index về 0, trạng thái BoundPaused; không có timer Tour cũ chạy xen phiên.
10. Kết thúc phiên: không còn callback UI/Tour từ các Actor của world vừa rời.

Mọi bước này là kế hoạch. Nếu chưa chạy engine, ghi NOT RUN. Nếu compile hỏng ở bước đầu, lưu lỗi compile cụ thể và không điền các bước runtime bằng dự đoán.

## 10. Ma trận nghiệm thu

Mỗi ca bắt đầu từ scene nền hoặc trạng thái được chỉ rõ, không cộng dồn sửa cấu hình giữa các ca. Ghi EngineVersion, build/map, revision Blueprint, CommandSerial và thời điểm game của report. “Đạt” là điều cần quan sát, không phải kết quả bài đã chạy.

| Mã | Đầu vào / thao tác | Điều cần đối chiếu | Ban đầu |
|---|---|---|---|
| AC-01 | Phiên mới, chưa Attach | C sống nhưng hai đầu chưa nối; Detached, timer false | NOT RUN |
| AC-02 | Attach từ AC-01 | C.Pawn=G1, G1.Controller=C; BoundPaused, timer false | NOT RUN |
| AC-03 | Start từ AC-02 | Touring, timer active; thứ tự catalog đúng trong cùng Epoch | NOT RUN |
| AC-04 | Attach lặp khi Touring | ALREADY_BOUND; không reset Epoch/index/timer | NOT RUN |
| AC-05 | Start lặp khi Touring | ALREADY_TOURING; không tạo lịch thứ hai | NOT RUN |
| AC-06 | Pause khi Touring | Cặp còn đúng, timer false, index được giữ | NOT RUN |
| AC-07 | Start sau Pause | Giữ index rồi tiến tiếp; không bắt đầu phiên mới | NOT RUN |
| AC-08 | Release khi Touring | C sống, C.Pawn=None; View trung tính, không publish tiếp | NOT RUN |
| AC-09 | Release lặp khi Detached | ALREADY_RELEASED, không sinh instance mới | NOT RUN |
| AC-10 | Attach sau Release | Epoch mới, index=0, BoundPaused | NOT RUN |
| AC-11 | G1 đã có Controller khác trước Attach | PAWN_BUSY; không cướp quyền | NOT RUN |
| AC-12 | C đang nắm Pawn khác trước Attach | CONTROLLER_BUSY; không nhả Pawn đó | NOT RUN |
| AC-13 | Interval=0 ở phiên độc lập | On Possess báo lỗi; Desk thu hồi cặp của mình | NOT RUN |
| AC-14 | Hủy Guide khi Touring | Timer dừng; reference không được dereference; UI báo thiếu Guide | NOT RUN |
| AC-15 | Hủy Controller khi Touring | UI báo thiếu Controller; không coi View cũ là lịch sống | NOT RUN |
| AC-16 | Dừng phiên khi Touring | Hai timer được dọn, không tái tạo UI/Actor trong EndPlay | NOT RUN |
| AC-17 | Snapshot từ writer không điều khiển G1 | Apply từ chối, View không bị thay trái quyền | NOT RUN |
| AC-18 | Inspect lặp trong BoundPaused | Không đổi Epoch/Sequence/index/AdvanceCount | NOT RUN |

AC-11/12 cần một cấu hình thử riêng dựng sẵn cặp khác, không thêm graph cướp quyền vào fixture nền. Sau mỗi ca hủy hoặc chỉnh Interval, chạy lại phiên chuẩn. Nếu ca chưa thể dựng, ghi NOT RUN và lý do; không thay bằng “có lẽ đúng”.

Hồ sơ bàn giao gồm graph/asset revision, bảng cấu hình auto trên instance, report hai chiều, View cùng Epoch/Sequence, log mã từ chối và kết luận từng ca. Cấu hình đúng, quan hệ đúng và nội dung tự chuyển là ba lớp bằng chứng riêng.

## 11. Đối chiếu đường tự tạo Controller

Manual possession giúp thấy từng cổng, nhưng không phải cách duy nhất. Với đường Auto Possess AI, chọn chính sách đúng hoàn cảnh Pawn được đặt sẵn hay spawn runtime, đặt AI Controller Class đúng và không đồng thời chạy manager tạo C thủ công.

Tự tạo Controller cũng chưa đồng nghĩa tự chạy sản phẩm. AIC_MuseumGuide nhận On Possess rồi vẫn ở BoundPaused; cần một caller được thiết kế để gọi Start. Helper Get AIController không tự sinh một instance khi trả None. Việc gọi Spawn Default Controller thuộc đường tạo Controller mặc định của Pawn, không phải cách lấy một Controller bất kỳ đã spawn rồi tự nối bằng tên.

Khi đổi kiến trúc, kiểm lại cả đường tạo và đường dọn: ai sở hữu instance, có tái dùng nó sau Un Possess không, Pawn chết thì ai hủy Controller còn lại. Không trộn nhiều cơ chế rồi sửa bằng việc liên tục gọi Possess trên Tick.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa cụ thể và điểm đối chiếu |
|---|---|---|
| Có AIC trong Outliner nhưng GetPawn=None | Chỉ spawn mà chưa possess, nên một Actor tồn tại bị nhầm thành hành vi đã có đích | Đi qua Attach; đọc C.GetPawn và G1.GetController cùng State như AC-02 |
| Blueprint class đúng nhưng instance G1 có Controller khác | Auto/instance override hoặc graph khác đã lấy quyền; Possess lại có thể thay một quan hệ ngoài fixture | Kiểm cả instance lẫn class, giữ PAWN_BUSY ở AC-11 và không tự nhả bên đang giữ |
| BeginPlay báo None ngẫu nhiên | Giả định thứ tự tạo làm cache rỗng hoặc kết quả On Possess bị BeginPlay ghi đè | Khởi tạo qua On Possess, giữ Ensure idempotent và không đặt lại State trong BeginPlay |
| Attach xong nhưng không tự chuyển lời | BoundPaused là trạng thái hợp lệ; sửa bằng timer trong On Possess sẽ phá phép kiểm quan hệ riêng | Kiểm State và timer, gọi Start; dùng AC-02/03 thay vì coi mesh đứng yên là lỗi |
| Nhấp Start nhanh làm nội dung đổi quá dày | Tạo nhiều timer hoặc reset lịch mỗi click khiến một ý định sinh nhiều callback hoặc dời nhịp ngoài hợp đồng | ALREADY_TOURING không sửa handle/index/serial; kiểm AC-05 cùng thời điểm callback |
| Pause làm tưởng AI mất quyền | Đánh đồng hành vi và possession dẫn đến Un Possess khi chỉ cần giữ nội dung | Đọc hai reference, chỉ clear TourTimer rồi giữ BoundPaused; so AC-06 với AC-08 |
| Release xong vẫn công bố nội dung | Timer chưa clear hoặc callback dùng cache cũ có thể ghi lên phiên không còn quyền | Clear trước nhả, GuardRelation mỗi callback và ClearGuideView có kiểm writer; kiểm AC-08/10 |
| Pawn bị hủy gây Accessed None | Dereference trước IsValid hoặc UI giữ Actor cũ khiến đường đọc chạm reference đã mất | Dùng nhánh exec IsValid, handler đúng G1 và snapshot từ Desk; giữ AC-14 riêng với Release |
| View cũ bị trình bày như lịch đang sống | UI chỉ thay State, giữ Title/Body khiến người đọc tin nội dung cũ còn do Controller hiện tại phát | ApplyDeskView thay toàn bộ ô khi thiếu C hoặc Guide; kiểm AC-14/15 và report cùng lượt |
| Gán Owner nhưng vẫn chưa có Controller | Nhầm Owner với possession làm thay metadata nhưng không tạo cặp điều khiển | Dùng Possess trên đúng C với Pawn, rồi readback; không sửa Owner để chữa GetPawn=None |
| Cờ Stop AI Logic bật mà timer vẫn chạy | Timer tùy biến không được các cờ Brain logic quản lý, nên lịch còn sống sau nhả quyền | Clear TourTimer trong PrepareRelease, các đường mất Pawn và EndPlay; không coi cờ AI logic là cleanup |
| Log ghép nhiều phiên trông như đi sai thứ tự | Thiếu Epoch/Sequence và CommandSerial làm hàng cũ bị so với một lệnh mới | Gắn nhãn cùng snapshot, giữ log nguyên phiên và object identity; chưa đủ provenance thì không kết luận thứ tự sai |

## 13. Bài thực hành

Làm riêng từng đề từ fixture được nêu, không cộng dồn thay đổi. Viết câu trả lời trước khi mở phần đối chiếu. Bài 1 đọc cặp cơ bản; bài 2–3 tách ý định lặp và chuyển trạng thái; bài 4 khoanh vùng mất vòng đời; bài 5 tổng hợp kiến trúc mới. Đầu ra có thể là bảng hoặc mô tả graph, không cần giả vờ đã có log runtime.

1. Trong phiên mới, C tồn tại, AI Controller Class đúng nhưng C.GetPawn=None và G1.GetController=None. Nêu trạng thái phù hợp, thao tác tiếp theo và hai dữ kiện phải đọc sau thao tác.
2. Ở Touring/index=2, người dùng bấm Attach rồi Start lần nữa. Lập bảng thay đổi được phép đối với Epoch, index, timer và Sequence; giải thích vì sao không gọi Possess lại.
3. Ở BoundPaused/index=1, bấm Start, Pause rồi Release. Phân biệt thời điểm cặp possession đổi và thời điểm nội dung bị thu hồi.
4. Một log sau Destroy Guide vẫn ghi Title của đồng hồ và BindingOK=true. Nêu ít nhất ba chỗ cần kiểm, nhưng không kết luận nguyên nhân chỉ từ log này.
5. Ở một map thử riêng, nhóm muốn đặt sẵn một Guide và spawn Guide khác runtime bằng auto possession. Viết bảng hai hàng gồm hoàn cảnh sinh, Auto Possess AI, AI Controller Class, nơi bắt đầu hành vi, nơi dọn công việc và cặp cần đọc lại. Giữ yêu cầu không đổi dữ liệu của Pawn khác; nêu cách phát hiện nếu manual manager vẫn còn chạy.

<details>
<summary>Đối chiếu bài thực hành</summary>

1. Detached, không phải Touring bị lỗi chỉ vì chưa có Pawn. Gọi Attach; đọc C.GetPawn==G1 và G1.GetController==C, rồi kiểm BoundPaused/timer false để tách quan hệ và hành vi.
2. Attach trả ALREADY_BOUND, Start trả ALREADY_TOURING; cả bốn dữ kiện không đổi do hai lệnh này. Sequence chỉ có thể đổi vì callback hợp lệ khác; cần CommandSerial/thời điểm để không quy nó cho click. Possess lại có thể reset phiên ngoài ý định.
3. Start/Pause đổi lịch và State nhưng cặp còn nguyên. Release clear timer, Un Possess, sau readback cặp không còn; View phải trung tính qua cleanup hoặc UI ghi thiếu reference. Pause không được xóa nội dung như một phiên mới.
4. Kiểm report có phải snapshot trước hủy không; Guide validity đã được đọc trước dereference chưa; handler OnDestroyed có bind đúng instance không; UI có thay toàn bộ ô khi thiếu Guide không. BindingOK cũ và title cũ chưa phân biệt lỗi cache với log ghép thời điểm.
5. Hai hàng lần lượt chọn policy cho Pawn đặt sẵn và Pawn spawn runtime, cùng class AIC dự kiến; có thể dùng một policy bao phủ cả hai khi đó là chủ ý đã ghi rõ. Ở cả hai, On Possess chuẩn bị rồi caller được thiết kế gọi Start; Controller clear lịch khi mất quyền/EndPlay và bên tạo sở hữu việc hủy instance. Kiểm mỗi Pawn có đúng C, mỗi C trỏ về đúng Pawn và không có C thừa. Tắt manual manager trong map thử; nếu còn chạy, guard đầu vào hoặc report instance thừa phải làm lộ xung đột, không sửa bằng cướp quyền. Cách này tách chính sách tạo, bắt đầu hành vi và dọn vòng đời thay vì chỉ đổi một field auto.

</details>

## 14. Câu hỏi tự kiểm tra

1. Một StaticMeshActor có thể thay G1 trong pin Possess chỉ vì nó có Owner không?
2. Tại sao phải kiểm cả C.GetPawn và P.GetController?
3. Có thể dùng Get Player Controller 0 để lấy AIC của Guide không?
4. Vì sao pin exec sau Possess chưa là nghiệm thu sản phẩm?
5. Epoch có tự hủy timer hoặc bảo đảm an toàn cho mạng không?
6. Tại sao Un Possess và Destroy Actor cần các ca thử khác nhau?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không. Possess nhận Pawn; Actor/Owner là quan hệ khác. Cần chọn class phù hợp, không ép kiểu một Actor không phải Pawn.
2. Cache hoặc một phía có thể không còn phản ánh cặp mong muốn. Hai chiều cùng state ứng dụng mới đủ cho BindingOK của bài, và phải đọc lại ở callback sau.
3. Không. PlayerController phục vụ người chơi; lấy Controller trên đúng Guide rồi cast hoặc dùng helper Get AIController với đầu vào thích hợp.
4. Nó chỉ cho biết đường thực thi đã đi tiếp. Cần readback quan hệ, trạng thái khởi tạo, publish và timer theo từng cổng; một cặp khớp vẫn có thể Faulted.
5. Không. Đó là số phiên để gắn provenance và từ chối dữ liệu cũ theo policy. Clear handle, validity/quan hệ guards và thiết kế authority vẫn cần riêng.
6. Nhả quyền giữ các Actor sống, còn destroy thay đổi vòng đời và đường cleanup. Pawn bị hủy cũng không buộc mọi callback có thứ tự giống nhả chủ động; nghiệm thu trạng thái cuối và không có công việc cũ.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] G1 là Pawn/Character đúng class, không nhầm Actor trang trí.
- [ ] Cấu hình auto trên instance khớp đường manual đã chọn.
- [ ] Desk chỉ tạo một C và giữ đúng Return Value.
- [ ] Không lấy Guide bằng phần tử đầu một danh sách Actor.
- [ ] On Possess kiểm pin Pawn và hai chiều quan hệ.
- [ ] BeginPlay không ghi đè trạng thái đã tiếp nhận.
- [ ] Start/Pause lặp không tạo timer hoặc reset phiên thừa.
- [ ] Callback kiểm validity và quyền hiện tại trước publish.
- [ ] Snapshot có Epoch/Sequence, writer và mã hiện vật đúng hợp đồng.
- [ ] Release clear timer trước Un Possess và có readback.
- [ ] Destroy Guide/Controller và EndPlay đều có đường dọn.
- [ ] UI phân biệt quan hệ, hành vi và dữ liệu hiển thị cũ.
- [ ] Report của lệnh và callback có cùng object identity, CommandSerial, Epoch/Sequence và ngữ cảnh thời điểm khi đối chiếu.
- [ ] PAWN_BUSY và CONTROLLER_BUSY không nhả hoặc sửa nội dung của cặp ngoài fixture.
- [ ] Mọi ca chưa thực hiện giữ NOT RUN, không chép expected thành observed.

## 16. Tài liệu tham khảo

- [AController::Possess — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AController/Possess?application_version=5.5): authority, Pawn đầu vào và callback tiếp nhận.
- [AController — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AController?application_version=5.5): khái niệm possession và ReceiveUnPossess với Pawn của sự kiện.
- [APawn — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APawn?application_version=5.5): class mặc định và cấu hình auto possession.
- [bStartAILogicOnPossess — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/AAIController/bStartAILogicOnPossess?application_version=5.5) và [bStopAILogicOnUnposses — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/AAIController/bStopAILogicOnUnposses?application_version=5.5): đối chiếu cờ AI logic, không coi là cleanup cho timer tùy biến.
- [Get AIController](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/AI/GetAIController): tra helper lấy Controller hiện tại theo loại đầu vào; không phải hàm tạo một instance.
- [AController::UnPossess — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AController/UnPossess?application_version=5.5): tra thao tác nhả quyền và phân biệt đường Pawn bị hủy, không thay thế cleanup tùy biến.

Các trang API ghim 5.5 được dùng để đối chiếu chữ ký. Get AIController không ghim được đọc ở nhánh 5.9 trong lượt đối chiếu này; đây không phải xác nhận engine của dự án. Khi dựng, đối chiếu phiên bản đang cài, ghi sai khác node/pin cụ thể và giữ NOT RUN cho phần chưa được thực nghiệm.
