# Xây hành vi phân cấp bằng StateTree và lựa chọn với Behavior Tree

> **Trọng tâm:** Một hướng dẫn viên ở quầy bảo tàng ảo có thể đang trong phiên làm việc, đang mở cửa và đang giới thiệu một hiện vật cùng lúc ở các mức ý nghĩa khác nhau. Hãy tách trạng thái cấp cao, lựa chọn hoạt động và quyền công bố nội dung. StateTree và Behavior Tree biểu diễn những quan hệ này theo các cách khác nhau; đổi tên các ô không làm hai hệ trở thành một.
>
> **Nguyên tắc cốt lõi:** Chỉ một hệ được quyền quyết định giao diện của một instance trong một phiên. Lịch, thực thi và view là ba lớp bằng chứng; lịch đổi chưa chứng minh task cũ đã thoát.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Biểu diễn một phiên làm việc bằng các trạng thái cha–con, chỉ rõ điều kiện chọn và điều kiện rời trạng thái.
- Phân biệt StateTree task đang Running với task đã hoàn thành; hiểu vì sao một tác vụ ghi nhãn tức thời vẫn có thể giữ quyền cho tới Exit.
- Dựng một Behavior Tree có Selector, nhóm nhánh, Blackboard và decorator quan sát thay đổi.
- Chọn một nguồn dữ liệu có thẩm quyền và ngăn hai cây cùng ghi nội dung của một hướng dẫn viên.
- Xây artifact Blueprint tự chứa cho hai cách triển khai độc lập trên cùng lịch bảo tàng.
- Xử lý abort, stop, task đến muộn và kết thúc vòng đời bằng epoch cùng lease, không dựa vào thứ tự callback tưởng tượng.
- Đánh giá thiết kế bằng báo cáo Expected/Observed, giữ NOT RUN khi chưa chạy Unreal.

## 1. Bối cảnh và phạm vi

Sản phẩm là **Museum Desk Decision Lab**: một hướng dẫn viên dạng bảng đứng tại quầy, thay đổi lời giới thiệu theo lịch hữu hạn. Không đi lại, không truy tìm người dùng, không có tác nhân đối kháng hoặc thiết bị ngoài đời. Ba hiện vật trong danh mục chỉ là dữ liệu chữ; bài dùng hai nhãn A/B để nhìn rõ chuyển hoạt động.

Có hai biến thể của cùng bài thực hành:

1. **StateTreeOnly:** StateTree Component trên Pawn quyết định nhãn theo phân cấp.
2. **BehaviorTreeOnly:** một AIController của Pawn chạy Behavior Tree và Blackboard.

Chạy chúng ở **hai phiên PIE riêng**, không chạy song song trên cùng Pawn rồi so kết quả bằng mắt. Một instance là đủ. Đây là **đặc tả triển khai Blueprint**, không phải project đã biên dịch hoặc được kiểm chứng chạy. Người viết chưa chạy Unreal Editor, PIE hay packaged cho artifact này. Mọi hàng nghiệm thu runtime mặc định **NOT RUN**. Các khoảng thời gian, giới hạn và số hàng trong bài là lựa chọn của fixture, không phải mặc định hay bảo đảm hiệu năng từ Epic.

Phạm vi module là phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Bài ưu tiên Blueprint để thấy dữ liệu, binding, lifecycle và node trong editor. Không cần thêm C++ chỉ để che bớt một hợp đồng chưa rõ.

### 1.1. Dữ liệu đầu vào cố định

Lịch bình thường tính theo giây game kể từ khi BeginSession được chấp nhận:

| Khoảng elapsed | DesiredLeaf | Nội dung ứng dụng |
|---|---:|---|
| 0 ≤ t < 3 | 0 | Opening: đang chuẩn bị quầy |
| 3 ≤ t < 6 | 1 | Ready: chào mừng, chưa giới thiệu |
| 6 ≤ t < 10 | 2 | CaptionA: giới thiệu bình gốm |
| 10 ≤ t < 14 | 3 | CaptionB: giới thiệu bản đồ |
| 14 ≤ t < 17 | 4 | Closing: kết thúc phục vụ |
| 17 ≤ t < 20 | 5 | Closed: quầy đã đóng |
| t ≥ 20 | Không còn phiên | Stop, giao diện trung tính |

Đây là lịch tĩnh; không có random, sự kiện từ mạng hay khoảng cách đến người chơi. Nút CloseEarly chỉ tạo một yêu cầu đóng sớm được chốt, không phải trạng thái toggle. Khi được nhận ở Opening/Ready/Caption, nó thay phần còn lại bằng Closing trong 3 giây rồi Closed tới hết phiên.

DesiredLeaf = -1 dành cho Fault khi còn trong quy trình dừng lỗi. Không có nhãn bình thường ứng với một số khác miền -1..5.

## 2. Hai mô hình tư duy, không phải hai giao diện của cùng một máy

### 2.1. StateTree: đường trạng thái đang hoạt động

Theo [StateTree Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-state-tree-in-unreal-engine?application_version=5.6), quá trình chọn xét Enter Conditions và có thể kích hoạt một đường từ cha tới lá. Transition điều khiển việc chọn lại; không nên coi Enter Condition là bộ ngắt luôn tự phát hiện mọi thay đổi.

Trong fixture, một đường có thể là Root → Open → Caption → A. Open diễn tả “đang phục vụ”, Caption diễn tả “đang đọc nội dung”, còn A chỉ hiện vật cụ thể. Ba lớp ấy có ý nghĩa riêng dù cuối cùng chỉ một bảng chữ được xuất ra.

Task của nhiều trạng thái đang active có thể cùng tồn tại. Vì vậy không gắn ở cả Open và A hai task cùng ghi toàn bộ bảng chữ. Chọn phân cấp đúng không tự giải quyết tranh chấp tài nguyên.

Bài không dựa vào ngữ nghĩa hoàn thành của nhiều task chạy cùng trạng thái: mỗi lá chỉ có một task giữ view. Các trạng thái nhóm không có task. Người học vẫn thấy phân cấp qua điều kiện chọn, nhóm chuyển và đường active, nhưng không phải đồng thời giải bài toán hoàn thành nhiều task.

### 2.2. Behavior Tree: lựa chọn có ưu tiên

Một Selector tìm một nhánh phù hợp theo thứ tự. Sequence diễn tả chuỗi bước mà thành công của bước trước cho phép bước sau. Blackboard giữ dữ liệu mà decorator và task đọc; bản thân một key không phải hành động.

[Behavior Tree Overview](https://dev.epicgames.com/documentation/unreal-engine/behavior-tree-in-unreal-engine---overview) mô tả cách Unreal dùng thay đổi được quan sát để yêu cầu đánh giá hoặc hủy nhánh. Điều đó **không có nghĩa mọi Blueprint task miễn phí hoặc không bao giờ Tick**. Bài cố ý không viết polling trong task; thay đổi DesiredLeaf mới là đầu vào lựa chọn.

Một nhánh “CaptionA” đúng về điều kiện chỉ nói nó được phép giữ view. Nó không tự mở timer đọc chữ, phát âm thanh hay di chuyển Pawn. Những hành động ấy cần hợp đồng và cleanup riêng nếu được bổ sung.

### 2.3. Điểm chung và ranh giới cần giữ

| Câu hỏi | StateTree trong bài | Behavior Tree trong bài |
|---|---|---|
| Dữ liệu mong muốn ở đâu? | Pawn.DesiredLeaf | Cùng Pawn, sao chép sang một key |
| Cách chọn? | Enter Conditions khi selection | Selector và decorator |
| Cách phản ứng khi lịch đổi? | On Tick Transition được cấu hình | Blackboard observer với abort |
| Ai giữ bảng chữ? | Một task lá đang Running | Một task lá chưa Finish Execute |
| Ai thu hồi quyền cũ? | ExitState và broker | Receive Abort AI và broker |
| Có thể coi task hoàn thành là “giữ mãi”? | Không | Không |

Chọn StateTree khi câu hỏi chính của thiết kế là “đang ở giai đoạn nào, các giai đoạn con có gì chung, khi nào chuyển?”. Chọn Behavior Tree khi việc lựa chọn hoạt động và ưu tiên đọc rõ hơn bằng các nhánh điều kiện. Đây là nhận định thiết kế cho trường hợp này, không phải quy tắc mọi trò chơi đều phải theo.

Bài triển khai cả hai để luyện ánh xạ, không để chứng minh công cụ nào luôn nhanh hơn. Không có benchmark trong tài liệu này.

## 3. Luồng đầu-cuối và nguồn sự thật

```mermaid
flowchart TD
    A[BeginSession] --> B{Đầu vào và owner hợp lệ?}
    B -->|Không| C[Từ chối setup, view trung tính]
    B -->|Có| D[Tăng epoch và khởi tạo lịch]
    D --> E{Mode của phiên}
    E -->|StateTreeOnly| F[Khởi động StateTree Component]
    E -->|BehaviorTreeOnly| G[Chuẩn bị controller và Blackboard]
    G --> H[Chạy Behavior Tree]
    F --> I[Đọc DesiredLeaf từ cùng Pawn]
    H --> I
    I --> J[Chọn task lá phù hợp]
    J --> K[Claim lease và công bố snapshot]
    K --> L[Broker cập nhật lịch hữu hạn]
    L --> M{DesiredLeaf thay đổi?}
    M -->|Có| N[Transition hoặc decorator abort]
    N --> O[Task cũ release có token]
    O --> J
    M -->|Không| P[Giữ view, không tạo lại hành động]
    P --> L
    L --> Q{Hết phiên hoặc lỗi?}
    Q -->|Có| R[Thu hồi lease trước khi stop]
    R --> S[Dừng cây và hủy tài nguyên sở hữu]
    S --> T[Lưu report, view trung tính]
```

Nguồn sự thật là Pawn. Widget không tính lịch. Task không tự tăng DesiredLeaf. Controller không giữ một đồng hồ thứ hai. Blackboard chỉ là bản sao phục vụ quyết định ở một mode, không phải nơi viết ngược vào lịch.

## 4. Sản phẩm mẫu: Museum Desk Decision Lab

### 4.1. Danh mục asset và trách nhiệm

| Asset | Lớp hoặc loại | Trách nhiệm |
|---|---|---|
| BP_DeskGuide | Pawn | Lịch, broker, report, ownership |
| AIC_DeskChoice | AIController | Chỉ khởi chạy/dừng BT được giao |
| ST_DeskSession | StateTree, Component Schema | Phân cấp giai đoạn |
| STT_HoldDeskView | StateTreeTaskBlueprintBase | Claim/giữ/release một leaf |
| BB_DeskChoice | Blackboard | Một key Int DesiredLeaf |
| BT_DeskChoice | Behavior Tree | Lựa chọn nhánh theo DesiredLeaf |
| BTT_HoldDeskView | BTTask_BlueprintBase | Claim/giữ/release view của nhánh |
| WBP_DeskReport | UserWidget | Hiện snapshot và thông tin phiên |
| E_DeskMode | Enum | StateTreeOnly hoặc BehaviorTreeOnly |
| S_DeskSnapshot | Struct | Nội dung được broker công bố |
| S_DeskRow | Struct | Hàng bằng chứng hữu hạn |

### 4.2. Component và thiết lập Pawn

BP_DeskGuide dùng SceneComponent làm root, StaticMesh trang trí bảng quầy và WidgetComponent tùy chọn; để đơn giản, bài chọn widget đưa vào viewport qua local PlayerController. Mesh không simulate physics và không xử lý collision game. Pawn không có movement component; quầy đứng yên.

Thêm StateTree Component, gán ST_DeskSession đúng schema. Tắt tự khởi động AI logic của component nếu phiên bản có tùy chọn đó; nếu tên thuộc tính khác, kiểm class tương ứng trước khi triển khai. Cổng preflight bắt buộc xác nhận component chưa chạy trước BeginSession. Không dùng “dường như chưa đổi chữ” làm bằng chứng nó chưa chạy.

Auto Possess Player = Disabled. Auto Possess AI = Disabled. AI Controller Class = AIC_DeskChoice. Trong mode StateTree, không sinh controller. Trong mode BT, Spawn Default Controller do Pawn gọi sau preflight; chỉ tiếp tục nếu Get Controller trả đúng AIC_DeskChoice và Controller.GetPawn trả lại chính Pawn.

AIC_DeskChoice không tự Run Behavior Tree trong OnPossess. OnPossess chỉ ghi có quyền điều khiển và chuẩn bị reference; lệnh chạy nằm trong StartDecision của fixture sau khi lịch/Blackboard đã sẵn sàng. Cách này tránh cây đọc key mặc định 0 rồi tự xuất Opening trước lúc phiên được cấp epoch.

### 4.3. Catalog bất biến trong một phiên

| Leaf | Heading | Body |
|---:|---|---|
| 0 | Quầy đang mở | Chuẩn bị thông tin trưng bày. |
| 1 | Chào mừng | Mời chọn thời điểm đọc nhãn trong lịch mẫu. |
| 2 | Bình gốm | Bình gốm cách điệu, mã hiện vật A. |
| 3 | Bản đồ | Bản đồ minh họa, mã hiện vật B. |
| 4 | Quầy sắp đóng | Nội dung đang được kết thúc có kiểm soát. |
| 5 | Quầy đã đóng | Phiên giới thiệu đã hoàn tất. |
| -1 | Lỗi cấu hình | Không công bố nội dung hiện vật. |

Cặp Heading/Body là snapshot chữ, không chứa Actor reference. Không tra asset hoặc tên hiện vật từ một cây khác. SourceRevision = DeskFixture_R01 và CatalogRevision = Catalog_R01 được lưu ở mỗi report.

### 4.4. Bất biến thiết kế

1. Một Pawn có tối đa một SessionRunning.
2. Mode được chốt trước BeginSession; không đổi nóng.
3. Khi không có phiên hoặc đang Stopping, không task nào được ClaimView.
4. View chỉ được ghi qua PublishLeaf hoặc NeutralizeView do broker sở hữu.
5. Lease hiện hành gồm Epoch + LeaseId + SourceMode + Leaf. Release thiếu một phần không được xóa view.
6. DesiredLeaf được viết duy nhất bởi UpdateSchedule hoặc ReportFault trong broker.
7. Blackboard được viết một chiều từ broker qua controller; task không sửa key.
8. RuntimeStatus không được tự chuyển thành PASS vì tồn tại graph.

### 4.5. Vì sao chọn thiết kế này?

Một lịch chung làm đầu vào của hai mode tương đương và giảm sai khác do hai đồng hồ. Đổi lại, đây không phải ví dụ “AI tự suy luận lịch”. Phải ghi rõ lịch được định sẵn.

Broker lease làm callback muộn trở thành thao tác có thể kiểm tra thay vì nguồn làm mất chữ ngẫu nhiên. Đổi lại, task phải lưu token và gọi release đúng; thêm biến không có giá trị nếu không nối vào guard.

Task giữ Running làm thời gian sống của hoạt động khớp thời gian giữ view. Đổi lại, người dựng không thể dùng Finish Execute(true) ngay sau SetText rồi vẫn kỳ vọng abort dọn view vài giây sau.

Hai mode ở hai phiên tách biệt giúp nhìn đúng một chủ thể quyết định. Đổi lại, chưa thể suy luận chi phí đồng thời của nhiều hệ hoặc nhiều NPC từ bài này.

Không dùng âm thanh, montage, MoveTo hoặc latent Delay trong task giúp hợp đồng nhỏ nhưng đầy đủ. Khi thêm chúng, phải bổ sung resource handle và hủy đúng lúc; không được coi release view là đã hủy mọi việc.

### 4.6. Cổng bàn giao của một phiên đầu-cuối

Các mục 5–8 là recipe đầy đủ của cùng sản phẩm: nhập lịch/catalog → dựng broker → nối đúng một hệ quyết định → công bố snapshot → thu hồ sơ → đóng phiên. Đầu vào cần bàn giao gồm SourceRevision/CatalogRevision, ConfigMode, schema/context hoặc Blackboard đúng asset, cùng một Pawn đứng tại quầy. Đầu ra gồm các asset trong bảng 4.1, Rows/FinalReason và bằng chứng cây thực sự nắm view; không chỉ một ảnh có đúng chữ.

| Cổng | Bằng chứng cần đối chiếu | Khi thiếu hoặc không khớp |
|---|---|---|
| Nguồn và cấu hình | Lịch/các miền leaf đúng revision; một mode, asset và binding đã audit | Dừng trước Start; không chọn nhãn mặc định để che thiếu dữ kiện |
| Mở phiên | Epoch mới, mode chốt, ST chưa có controller hoặc cặp BT sở hữu đúng hai chiều | Giữ Reason của setup/start; dọn đúng tài nguyên của fixture |
| Chọn và công bố | DesiredSerial, đường active hoặc Blackboard, token claim và snapshot cùng phiên | Giữ TRANSITION_PENDING trong cửa sổ; sau settle báo lỗi thay vì sửa chữ hộ task |
| Thu mẫu | Sáu row có ObservedElapsed thật, token hợp lệ và metadata nguồn | Không bù mốc đã bỏ lỡ bằng snapshot cuối; giữ INVALID cùng dữ liệu đã có |
| Đóng và chuyển giao | FINAL/FinalReason, neutral view, task cleanup và tài nguyên sở hữu đã dọn | Chưa có log/quan sát thì giữ NOT RUN, không lấy sáu sample thay chứng cứ cleanup |

Ngoại lệ cần hiểu rõ: lease cũ bị thu hồi bởi claim mới không chứng minh Exit/Abort cũ đã thực hiện. Bàn giao riêng row REVOKED_BY_NEW_CLAIM và kết quả callback release; token stale phải bị từ chối nhưng task vẫn kết thúc cleanup cục bộ. Ngược lại, sáu sample đúng cũng không chứng minh D13 EndPlay đã được kiểm.

Năm lựa chọn ở mục 4.5 phải được bảo vệ bằng dấu vết tương ứng: lịch chung bằng các row desired; quyền độc quyền bằng mode/token; thời gian giữ view bằng task lifecycle; đối chứng hai mode bằng revision giống nhau; phạm vi nhỏ bằng kiểm kê tài nguyên. Không đổi tiêu chí sau khi thấy dữ liệu để tuyên bố hai công cụ tương đương.

## 5. Dữ liệu Blueprint và hợp đồng broker

### 5.1. Biến trên BP_DeskGuide

Tạo các biến sau; enum, struct và array là dữ liệu của bài:

| Biến | Kiểu | Khởi tạo |
|---|---|---|
| ConfigMode | E_DeskMode, Instance Editable | StateTreeOnly |
| SessionMode | E_DeskMode | Chốt khi BeginSession |
| Epoch | Integer | 0 |
| SessionEpoch | Integer | 0 |
| bSessionRunning, bStopping | Boolean | false |
| Elapsed, PreviousElapsed | Float | 0 |
| StartGameTime | Float | 0 |
| DesiredLeaf | Integer | -1 |
| DesiredSerial | Integer | 0 |
| DesiredChangedAt | Float | 0 |
| bCloseLatched | Boolean | false |
| CloseStartedAt | Float | 0 |
| NextLeaseId | Integer | 0 |
| bHasLease | Boolean | false |
| CurrentLeaseId, CurrentLeaseEpoch | Integer | 0 |
| CurrentLeaseLeaf | Integer | -1 |
| CurrentLeaseMode | E_DeskMode | Không đọc khi bHasLease=false |
| ViewSnapshot | S_DeskSnapshot | Snapshot trung tính |
| DecisionController | AIC_DeskChoice reference | None |
| ReportWidget | WBP_DeskReport reference | None |
| Rows | Array of S_DeskRow | Rỗng |
| SampleTimes | Array Float | 0.75, 3.75, 6.75, 10.75, 14.75, 17.75 |
| NextSampleIndex | Integer | 0 |
| MaxRows | Integer | 64 |
| bFaultPending | Boolean | false |
| FaultCode | Name | None |
| bStartRequested, bCloseRequested | Boolean | false |

Trong S_DeskSnapshot lưu bPublished, SessionEpoch, LeaseId, Leaf, SourceMode, Heading, Body, DesiredSerialAtPublish và PublishedAtElapsed. Snapshot trung tính có bPublished=false, Heading “Chưa có phiên”, Body rỗng, Leaf=-99, LeaseId=0. Không dùng Leaf=-1 làm trung tính vì -1 là Fault có ý nghĩa khác.

S_DeskRow lưu SessionEpoch, SessionMode, RowKind, ObservedElapsed, DesiredLeaf, DesiredSerial, bHasLease, LeaseEpoch, LeaseId, LeaseLeaf, ViewLeaf, bViewPublished, Heading, bInvariantPass, Result và Reason. Thêm SourceRevision, CatalogRevision và EngineVersion người dựng điền theo môi trường thực.

### 5.2. Graph BeginPlay và input

BeginPlay thực hiện:

1. Lấy local PlayerController của level một người chơi; thiếu thì ghi SETUP_NO_LOCAL_PC và không bắt đầu.
2. Tạo WBP_DeskReport một lần, gán GuideRef=Self, Add To Viewport. Widget chỉ gửi RequestStart/RequestClose, không gọi task.
3. Bật input nếu chọn phím thử: Space gọi RequestStart; C gọi RequestClose; X gọi RequestStop. Các nút UI gọi cùng hàm.
4. Đặt view trung tính, bộ đếm về giá trị khởi tạo.
5. Không StartLogic/RunBehaviorTree tự động tại đây.

RequestStart chỉ đặt bStartRequested=true nếu không Running/Stopping và chưa có request. RequestClose chỉ đặt bCloseRequested=true khi đang chạy, chưa bCloseLatched, DesiredLeaf trong 0..3. Các yêu cầu sai trả một Reason; không thay epoch hoặc timer.

Actor Tick là nơi duy nhất tiêu thụ cờ request và cập nhật lịch. Không cho button trực tiếp viết DesiredLeaf: điều đó làm một lần click chen vào giữa các bước mà không có mốc thời gian báo cáo.

RequestStop được phép từ mọi trạng thái và gọi StopSession với lý do UserStop. Lệnh Stop lặp khi đã dừng không xóa Rows đã đóng hoặc tăng số phiên hoàn tất giả.

### 5.3. ValidateSetup

ValidateSetup trả bool + Reason và không có side effect trừ ghi thông báo lỗi tĩnh. Kiểm tra:

- Một Guide trong fixture, Mode thuộc enum hợp lệ, SourceRevision/CatalogRevision không rỗng.
- StateTree Component tồn tại và gán đúng ST_DeskSession; schema Context Actor Class là BP_DeskGuide.
- StateTree logic chưa chạy; không có controller được giữ từ phiên trước.
- Get Controller=None trước khi tạo mode BT; không tự cướp Pawn từ controller khác.
- Catalog đủ bảy leaf, ID duy nhất, text không rỗng, khoảng lịch tăng nghiêm ngặt.
- SampleTimes tăng nghiêm ngặt, nằm trong [0,20), MaxRows≥ số hàng fixture dự kiến.
- Widget hợp lệ, GuideRef trỏ đúng Self; không có hai widget cạnh tranh cùng mã phiên.
- Hai cây, Blackboard và task class đã được compile/save; mọi cảnh báo chưa hiểu phải được ghi trước khi gọi preflight đạt.

### 5.4. BeginSession

Tạo Function BeginSession trả bool + Reason. Recipe:

```text
BeginSession:
  nếu Running hoặc Stopping: return false, SESSION_BUSY
  ValidateSetup; nếu fail: NeutralizeView, return false, Reason
  Epoch = Epoch + 1
  SessionEpoch = Epoch
  SessionMode = ConfigMode
  Rows.Empty; NextSampleIndex = 0
  Elapsed = 0; PreviousElapsed = 0
  StartGameTime = Get Game Time in Seconds
  bCloseLatched = false; bFaultPending = false; FaultCode = None
  DesiredLeaf = 0; DesiredSerial = 1; DesiredChangedAt = 0
  NextLeaseId = 0; bHasLease = false
  bSessionRunning = true; bStopping = false
  ViewSnapshot = Neutral
  nếu SessionMode == StateTreeOnly:
      xác nhận GetController == None
      gọi Start Logic trên StateTree Component
  nếu SessionMode == BehaviorTreeOnly:
      gọi Spawn Default Controller trên Self
      lấy GetController, cast AIC_DeskChoice
      kiểm Controller.GetPawn == Self
      lưu DecisionController
      gọi StartDecision(Self, SessionEpoch, DesiredLeaf)
      nếu false: StopSession(START_DECISION_FAILED)
  chỉ return true nếu quá trình start không báo lỗi
```

Với StateTree, Start Logic là yêu cầu chạy. Việc task đầu tiên thực sự xuất view được kiểm ở sample sau, không suy từ việc đã nối node Start. Nếu start không tạo hoạt động hoặc tree dừng ngoài ý muốn, hàng settle check không đạt và fixture dừng có Reason.

Không chạy cả hai nhánh do dùng hai Branch không loại trừ. Dùng Switch on E_DeskMode hoặc nhánh if/else rõ ràng. Graph mode không hợp lệ đi vào StopSession, không rơi xuống nhánh mặc định chạy BT.

### 5.5. UpdateSchedule và CommitDesired

Actor Tick kiểm trạng thái trước khi đọc các biến phiên:

```text
Event Tick(DeltaSeconds):
  nếu bStartRequested:
      bStartRequested = false
      BeginSession()
  nếu !bSessionRunning hoặc bStopping: return

  Now = Get Game Time in Seconds
  Elapsed = Now - StartGameTime
  Dt = Elapsed - PreviousElapsed
  nếu Elapsed không hữu hạn hoặc Dt < 0 hoặc Dt > 0.25:
      StopSession(INVALID_CLOCK_OR_GAP); return
  PreviousElapsed = Elapsed

  nếu ConfigMode != SessionMode:
      StopSession(MODE_CHANGED_DURING_SESSION); return

  nếu bCloseRequested:
      bCloseRequested = false
      nếu !bCloseLatched và DesiredLeaf >= 0 và DesiredLeaf <= 3:
          bCloseLatched = true
          CloseStartedAt = Elapsed

  nếu bFaultPending:
      StopSession(FaultCode); return
  nếu Elapsed >= 20:
      StopSession(NATURAL_END); return

  NewLeaf = ResolveDesired(Elapsed, bCloseLatched, CloseStartedAt)
  CommitDesired(NewLeaf)
  CollectDueSamples()
  CheckDecisionHealth()
```

ResolveDesired là hàm pure của dữ liệu đầu vào. Khi bCloseLatched=true, trả 4 nếu Elapsed-CloseStartedAt<3, ngược lại trả 5. Nếu không latch, dùng chuỗi so sánh tăng từ 3,6,10,14,17 của bảng lịch. Không bắt buộc kiểm float bằng “==3”.

CommitDesired nếu NewLeaf==DesiredLeaf thì không làm gì. Nếu khác, cập nhật DesiredLeaf trước, tăng DesiredSerial, đặt DesiredChangedAt=Elapsed và thêm row DESIRED_CHANGED. Trong mode BT, gọi DecisionController.SyncDesired(SessionEpoch, DesiredLeaf); nếu không thành công thì ReportFault với mã cụ thể. Trong mode StateTree không ghi Blackboard dù asset BB có tồn tại trong project.

Ngưỡng Dt=0.25 là hợp đồng của fixture đo, không phải một giới hạn kỹ thuật của StateTree hay BT. Editor bị pause, breakpoint kéo dài hoặc máy quá chậm có thể làm fixture INVALID; khi đó mở phiên mới sau khi giải quyết nguyên nhân. Không xóa guard chỉ để có chữ PASS.

### 5.6. ClaimView và PublishLeaf

ClaimView nhận RequestMode, RequestEpoch, RequestedLeaf; trả Accepted, LeaseId, Reason. Mọi graph task phải dùng các pin trả về, không mặc định Claim luôn thành công.

Điều kiện chấp nhận là: Pawn hợp lệ, đang Running và không Stopping, RequestEpoch=SessionEpoch=Epoch, RequestMode=SessionMode, RequestedLeaf=DesiredLeaf và leaf có trong catalog. Khi một lease khác còn tồn tại do callback thoát chưa đến, broker được phép **thu hồi** lease cũ trước khi cấp lease mới; ghi REVOKED_BY_NEW_CLAIM. Điều này không âm thầm coi cleanup cũ đã chạy.

Sau chấp nhận: tăng NextLeaseId, lưu CurrentLeaseId/CurrentLeaseEpoch/CurrentLeaseLeaf/CurrentLeaseMode, đặt bHasLease=true. Chưa SetText trong Claim; task gọi PublishLeaf tiếp để đường cấp quyền và đường xuất dữ liệu có thể đối chiếu độc lập.

PublishLeaf nhận cùng token, xác minh toàn bộ tuple còn trùng cùng bHasLease, Running và DesiredLeaf. Đọc text từ catalog của Pawn, tạo S_DeskSnapshot mới nguyên vẹn rồi giao snapshot cho widget trong một lời gọi ApplySnapshot. Không cập nhật Heading và Body bằng hai task.

Nếu publish bị từ chối, task trả lỗi và broker ghi Reason. Không lấy dữ liệu cũ làm kết quả thay thế. Khi đang trong đường Stop thì chỉ bỏ qua publish muộn có log, không tạo thêm vòng Fault từ một hành động đã bị thu hồi hợp lệ.

### 5.7. ReleaseView, ReportFault và StopSession

ReleaseView nhận Mode, Epoch, LeaseId, Leaf. Nếu tuple không còn là lease hiện hành thì ghi RELEASE_STALE và return false; **không xóa view**. Nếu trùng, đặt bHasLease=false, tạo snapshot trung tính và cập nhật widget. Không tăng DesiredLeaf hoặc chuyển lịch tại đây.

ReportFault ghi FaultCode đầu tiên, bFaultPending=true, DesiredLeaf=-1 và DesiredSerial tăng. Nếu mode BT và controller còn hợp lệ có thể đồng bộ key -1 để quan sát nhánh Fault, nhưng không chờ cây “tự cứu”. Tick kế tiếp StopSession. ReportFault lặp không thay FaultCode gốc hoặc kéo dài phiên vô hạn.

StopSession thực hiện thứ tự do ứng dụng sở hữu:

1. Nếu đã Stopping thì return; nếu không Running thì chỉ trả ALREADY_STOPPED.
2. Ghi row FINAL bằng SessionEpoch hiện tại và Reason trước khi thay token.
3. Đặt bStopping=true, bSessionRunning=false; bỏ mọi request.
4. Thu hồi lease, làm view trung tính; tăng Epoch để mọi token cũ hết hiệu lực.
5. Nếu mode ST: gọi Stop Logic trên StateTree Component với Reason.
6. Nếu mode BT: gọi ShutdownDecision trên controller còn hợp lệ, nhả quyền đúng cặp, hủy controller do fixture đã sinh.
7. Xóa DecisionController reference, đóng report, đặt bStopping=false.

Task Exit/Abort đến sau bước 4 vẫn có thể gọi ReleaseView, nhưng không xóa dữ liệu của một phiên mới vì epoch không khớp. Khi StopLogic gây callback ngay trong lời gọi, guard bStopping và token cũng bảo vệ cùng nguyên tắc.

EndPlay gọi StopSession nếu cần, dừng logic còn lại, Remove From Parent widget do Self tạo và xóa reference. Không Destroy controller không do fixture sở hữu. Nếu GetController đã bị thay bởi một controller ngoài hợp đồng, ghi OWNER_CHANGED rồi chỉ thu hồi tài nguyên của fixture, không tự UnPossess controller lạ.

## 6. Dựng StateTree theo phân cấp

### 6.1. Schema và binding

Bật plugin StateTree/GameplayStateTree theo bản Unreal đang dùng và khởi động lại editor nếu được yêu cầu. Tạo ST_DeskSession với **StateTree Component Schema**, Context Actor Class = BP_DeskGuide. Đây là schema dùng StateTree Component của Actor/Pawn trong bài, không trộn StateTree AI Component Schema từ ví dụ khác.

[StateTree Quick Start, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/statetree-quick-start-guide?application_version=5.6) minh họa chọn Component Schema, binding thuộc tính Actor vào điều kiện và task Blueprint. Bài chỉ dùng cơ chế đó trong quầy thông tin, không dùng gameplay của ví dụ tài liệu.

Mọi điều kiện số nguyên đọc Actor.DesiredLeaf trực tiếp qua binding. Không sao chép sang biến task bằng một lần Enter rồi dùng giá trị cũ cho mọi Transition. Nếu Details hiển thị binding chưa resolve hoặc asset không xuất hiện khi gán component, dừng để sửa schema/class, không đổi asset một cách ngẫu nhiên.

### 6.2. Cấu trúc trạng thái

```text
Root
  Fault                 Enter: DesiredLeaf == -1
  Closed                Enter: DesiredLeaf == 5
  Closing               Enter: DesiredLeaf == 4
  Opening               Enter: DesiredLeaf == 0
  Open                  Enter: DesiredLeaf >= 1 AND DesiredLeaf <= 3
    Ready               Enter: DesiredLeaf == 1
    Caption             Enter: DesiredLeaf >= 2 AND DesiredLeaf <= 3
      A                 Enter: DesiredLeaf == 2
      B                 Enter: DesiredLeaf == 3
```

Root, Open, Caption là nhóm, không gắn task. Mỗi lá có đúng một STT_HoldDeskView với LeafId tương ứng. Thứ tự sibling làm vùng hợp lệ dễ rà; các miền Enter không chồng nhau. Caption không được chọn chỉ vì Open đúng: phải có con A hoặc B hợp lệ.

Nhìn debugger khi ở A phải thấy đường active có các cấp tương ứng. Một nhãn UI “A” không tự chứng minh cấu trúc asset có Open/Caption. Chụp asset và dữ liệu runtime là hai bằng chứng khác nhau.

### 6.3. Transition tường minh

- Opening: On Tick, DesiredLeaf!=0 → Root.
- Closing: On Tick, DesiredLeaf!=4 → Root.
- Closed: On Tick, DesiredLeaf!=5 → Root.
- Fault: On Tick, DesiredLeaf!=-1 → Root; fixture bình thường sẽ Stop trước khi dùng đường này.
- Open: On Tick, DesiredLeaf<1 OR DesiredLeaf>3 → Root.
- Ready: On Tick, DesiredLeaf!=1 AND DesiredLeaf>=1 AND DesiredLeaf<=3 → Open.
- Caption: On Tick, DesiredLeaf==1 → Open.
- A: On Tick, DesiredLeaf==3 → Caption.
- B: On Tick, DesiredLeaf==2 → Caption.

Ngoài ra mỗi task lá khi báo Failed có transition On State Failed → Root. Không thêm On State Completed vô điều kiện tự quay Root cho task đang giữ view chỉ để “cây cứ chạy”. Trên đường lỗi, ReportFault phải cập nhật DesiredLeaf=-1 trước FinishTask(false), nếu không có thể tái chọn ngay chính nhánh lỗi.

Điều kiện OR của Open cần nhóm đúng: (DesiredLeaf<1) OR (DesiredLeaf>3), không phải hai dòng mặc định AND khiến điều kiện không bao giờ đúng. Trên editor có khác biệt trình bày group theo phiên bản, kiểm bằng ca chuyển A→Closing và A→Fault.

Transition được xét theo hierarchy của cây; đừng nói “parent luôn ngắt trước child”. Thiết kế này làm các điều kiện con chỉ xử lý miền Open, còn rời miền do Open xử lý, nên tránh mâu thuẫn giữa yêu cầu đi A/B và yêu cầu đóng cửa. Không bổ sung transition con “mismatch bất kỳ → Open” vì DesiredLeaf=4 không có lá hợp lệ trong Open.

### 6.4. STT_HoldDeskView

Tạo Blueprint từ StateTreeTaskBlueprintBase. Input/context: Actor reference bind tới Context Actor; Input LeafId integer đặt theo lá. Biến task: GuideRef, CapturedEpoch, CapturedMode, LeaseId, bClaimed.

Dùng **EnterState event mới không có giá trị trả về**, không dùng phiên bản deprecated trả StateTreeRunStatus. API [StateTreeTaskBlueprintBase, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/StateTreeTaskBlueprintBase?application_version=5.6) nêu FinishTask dùng để kết thúc task; bài dùng trang API để tra vòng đời, không chạy Python.

```text
EnterState:
  bClaimed = false; LeaseId = 0
  cast Context Actor -> BP_DeskGuide, nếu fail: FinishTask(false), return
  GuideRef = kết quả cast
  CapturedEpoch = GuideRef.SessionEpoch
  CapturedMode = StateTreeOnly
  ClaimView(CapturedMode, CapturedEpoch, LeafId)
  nếu từ chối:
      nếu GuideRef còn Running và không Stopping: ReportFault(ST_CLAIM_REJECTED)
      FinishTask(false); return
  lưu LeaseId, bClaimed = true
  PublishLeaf(CapturedMode, CapturedEpoch, LeaseId, LeafId)
  nếu từ chối:
      ReleaseView với token đã lưu
      bClaimed = false
      ReportFault(ST_PUBLISH_REJECTED) nếu không đang Stop
      FinishTask(false); return
  không gọi FinishTask trên đường thành công
```

Không cần Tick task, timer hay latent Delay. Task thành công về việc công bố vẫn **đang Running** vì hoạt động “giữ view” chưa kết thúc. Transition sẽ đưa task ra khỏi active state khi lịch đổi.

ExitState: nếu bClaimed và GuideRef còn hợp lệ thì ReleaseView bằng CapturedMode/CapturedEpoch/LeaseId/LeafId; sau đó bClaimed=false, LeaseId=0, GuideRef=None. Exit không tăng lịch và không FinishTask(true) để cố chọn một kết quả khác sau khi đã rời.

Cấu hình task nhận Enter/Exit khi được reselect theo chủ ý của phiên bản đang dùng; trong fixture không có transition tự reselect cùng lá khi DesiredLeaf không đổi. Nếu bạn thêm tính năng reselect, phải xác định lại chuyện claim mới hay giữ lease, không bê nguyên số đếm từ baseline.

## 7. Dựng Behavior Tree và adapter Blackboard

### 7.1. Chuẩn bị BB_DeskChoice

Tạo key Int tên chính xác DesiredLeaf. Gán BB_DeskChoice vào Blackboard Asset của BT_DeskChoice. Không tạo bảy Boolean độc lập vì việc chuyển từ A sang B bằng hai lần Set có thể sinh tổ hợp tạm thời “cả hai đúng” hoặc “cả hai sai”.

Một key Int cũng không tự giải quyết mọi chuyện: key phải đúng loại, có giá trị khởi tạo tường minh và được đồng bộ một chiều. Trong fixture, giá trị trong Blackboard phải bằng Pawn.DesiredLeaf sau SyncDesired. Người dựng kiểm bằng Get Value as Int và debugger, không chỉ thấy node Set Value đã được nối.

### 7.2. StartDecision trên AIC_DeskChoice

Controller giữ GuideRef, BoundEpoch, BlackboardRef và bDecisionStarted. OnPossess không chạy cây. Tạo StartDecision(Guide, RequestedEpoch, InitialLeaf) trả bool + Reason.

```text
StartDecision:
  nếu bDecisionStarted: return false, CONTROLLER_BUSY
  kiểm Guide hợp lệ, GetPawn == Guide, Guide.GetController == Self
  kiểm Guide đang Running, Mode == BehaviorTreeOnly
  kiểm RequestedEpoch == Guide.SessionEpoch == Guide.Epoch
  GuideRef = Guide; BoundEpoch = RequestedEpoch
  Use Blackboard với asset BB_DeskChoice
  kiểm bool và Blackboard Component output hợp lệ
  lưu BlackboardRef
  Set Value as Int, KeyName=DesiredLeaf, Value=InitialLeaf
  đọc lại; nếu khác: return false, BB_INITIAL_READBACK
  Run Behavior Tree, BTAsset=BT_DeskChoice
  kiểm Return Value; nếu false: return false, BT_START_FAILED
  bDecisionStarted = true
  return true
```

[AAIController, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/AAIController?application_version=5.5) liệt kê RunBehaviorTree là hàm BlueprintCallable nhận BTAsset và trả bool. Bài kiểm pin ấy nhưng không đổi nó thành bằng chứng task đã chạy. Đối chiếu signature trên bản editor thực của bạn; tài liệu API không phải bằng chứng fixture đã được biên dịch.

Use Blackboard, Get Blackboard, Set/Get Value as Int là các node được tìm từ đối tượng đúng kiểu trong controller. Nếu editor của bạn không hiển thị node mong đợi, kiểm context và lớp, không tạo hàm rỗng có cùng tên để graph compile giả. Reference BlackboardRef phải là component mà BT đang sử dụng, không phải một component thêm tay chưa được cây đọc.

SyncDesired(ExpectedEpoch, NewLeaf) xác minh controller/Pawn hai chiều, Guide đang Running đúng mode, BoundEpoch=ExpectedEpoch=Guide.SessionEpoch. Chỉ sau đó Set Value as Int rồi đọc lại. Hàm không tự tăng epoch hay sửa lịch khi từ chối.

ShutdownDecision trước hết đặt bDecisionStarted=false, bỏ quyền phát lệnh, rồi Stop Logic trên Brain Component nếu hợp lệ. Xóa GuideRef/BlackboardRef sau khi đã yêu cầu dừng. Quyền xóa view vẫn nằm ở broker; controller không ClearText để tranh với task abort. UnPossess và Destroy controller chỉ do BP_DeskGuide quản lý khi còn đúng quan hệ sở hữu.

### 7.3. Cấu trúc BT_DeskChoice

Tạo Root nối một Selector tên DeskChoice. Các nhánh con xếp từ trái qua phải như sau:

```text
Root
  Selector DeskChoice
    BTT_HoldDeskView LeafId=-1  [DesiredLeaf == -1]
    BTT_HoldDeskView LeafId=5   [DesiredLeaf == 5]
    BTT_HoldDeskView LeafId=4   [DesiredLeaf == 4]
    BTT_HoldDeskView LeafId=0   [DesiredLeaf == 0]
    Selector OpenChoice        [DesiredLeaf >= 1 AND DesiredLeaf <= 3]
      BTT_HoldDeskView LeafId=1 [DesiredLeaf == 1]
      Selector CaptionChoice  [DesiredLeaf >= 2 AND DesiredLeaf <= 3]
        BTT_HoldDeskView LeafId=2 [DesiredLeaf == 2]
        BTT_HoldDeskView LeafId=3 [DesiredLeaf == 3]
```

Các ngoặc vuông là Blackboard Based Condition decorator, không phải task so sánh tùy ý. Với khoảng, dùng hai so sánh Int được kết hợp AND trên cùng nhánh; các leaf dùng Equal tới số cụ thể. Đặt Notify Observer = On Result Change và Observer Aborts = Both ở các điều kiện lựa chọn cần phản ứng.

Bài không có nhánh fallback ghi Ready vô điều kiện: nếu key sai miền, không được che lỗi bằng nhãn chào mừng. CheckDecisionHealth sẽ phát hiện không có view hợp lệ sau thời gian settle và dừng với mã cụ thể. Chỉ thêm Wait fallback khi bạn thiết kế rõ nó không được công bố nội dung giả và không che cấu hình sai.

Khi Blackboard đổi từ 2 sang 4, nhánh A phải mất quyền và nhánh Closing được phép giữ view. Khi đổi từ 2 sang 3, vẫn thuộc Open/Caption nhưng lựa chọn lá phải đổi. Hai ca này kiểm các tầng khác nhau; chỉ thử A→B chưa đủ chứng minh thoát Open hoạt động đúng.

### 7.4. BTT_HoldDeskView

Tạo Blueprint từ BTTask_BlueprintBase. Expose LeafId kiểu Int bằng Instance Editable để đặt khác nhau ở từng node. Biến lưu token giống task StateTree.

Sử dụng Receive Execute AI và Receive Abort AI, không trộn thêm phiên bản generic của hai event mà không có lý do. [UBTTask_BlueprintBase, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/BehaviorTree/Tasks/UBTTask_BlueprintBase?application_version=5.5) là tài liệu vòng đời để kiểm Finish Execute/Finish Abort và trách nhiệm với sự kiện ngoài task.

```text
Receive Execute AI(OwnerController, ControlledPawn):
  bClaimed = false; LeaseId = 0
  cast OwnerController -> AIC_DeskChoice
  cast ControlledPawn -> BP_DeskGuide
  kiểm hai reference bằng Controller.GuideRef và Controller.GetPawn
  kiểm Guide.DecisionController == OwnerController
  CapturedEpoch = Controller.BoundEpoch
  CapturedMode = BehaviorTreeOnly
  gọi ClaimView(CapturedMode, CapturedEpoch, LeafId)
  nếu từ chối:
      báo fault nếu Guide còn trong phiên không Stopping
      Finish Execute(false); return
  lưu GuideRef, LeaseId, bClaimed=true
  gọi PublishLeaf với token
  nếu từ chối:
      ReleaseView với token
      bClaimed=false
      ReportFault nếu còn phiên hoạt động
      Finish Execute(false); return
  không gọi Finish Execute trên đường giữ view hợp lệ
```

Receive Abort AI: nếu bClaimed và GuideRef hợp lệ thì ReleaseView bằng token lưu. Dù release bị từ chối vì stale, vẫn dọn bClaimed/LeaseId/GuideRef và gọi Finish Abort. Không để nhánh đang abort chờ mãi vì token đã bị broker thu hồi hợp lệ.

Task này không có Receive Tick AI, timer, dispatcher hoặc latent action. Nếu thêm subscribe vào một nguồn event trong phiên bản mở rộng, bạn phải unregister khi abort và khi kết thúc nguồn. Đừng suy ra engine tự thu hồi mọi callback ngoài task chỉ vì latent action của task được xử lý.

Leaf “Closed” cũng là một hoạt động đang giữ view tới hết phiên. Finish Execute(true) ngay khi hiển thị Closed sẽ trả quyền về Selector và có thể làm cùng task được thực hiện lại, tạo log/lease liên tục. Muốn “một lần rồi dừng hẳn” phải thiết kế một lifecycle khác và cập nhật tiêu chí, không chỉ đổi một pin.

## 8. Giao diện, lấy mẫu và phân biệt loại bằng chứng

### 8.1. WBP_DeskReport chỉ nhận snapshot

Widget chứa TextBlock Header, Body, SessionInfo và Status. ApplySnapshot nhận S_DeskSnapshot đầy đủ, thay cả Header/Body và lưu snapshot hiện hành. SessionInfo có thể hiện epoch/mode/lease/leaf, nhưng không tính DesiredLeaf hoặc tự chọn nội dung.

Nút Start gửi RequestStart. Close gửi RequestClose. Stop gửi RequestStop. Các nút nhận hit test đúng để click không truyền xuống input cảnh ngoài ý muốn; không dùng một vòng Tick của widget để liên tục gọi BeginSession.

Khi view trung tính, Header và Body phải được thay cùng lúc; giữ Heading A với Body rỗng vẫn có thể gây hiểu rằng A đang được chọn. Status có thể hiện “đã dừng” hoặc Reason cuối, tách khỏi nội dung hiện vật.

### 8.2. CollectDueSamples

SampleTimes là các mốc mong muốn, còn ObservedElapsed là thời gian thật lúc Tick ghi row. Không gọi một sample ở 3.81 là đã được lấy chính xác 3.75.

Khi NextSampleIndex còn trong mảng và Elapsed≥SampleTimes[index], tạo row bằng dữ liệu hiện có; tăng index đúng một lần. Nếu một Tick đã vượt nhiều mốc vì gap không hợp lệ, guard clock phải dừng trước khi tạo các row giả ở thời điểm quá khứ. Không lấp sáu hàng bằng cùng snapshot cuối rồi gắn sáu timestamp lý thuyết.

Check bộ đệm trước Append: nếu Rows.Num≥MaxRows thì StopSession(REPORT_CAPACITY_EXCEEDED). Stop phải vẫn có cách lưu Reason cuối riêng trong FinalReason khi buffer đầy; không gọi lại Append vô hạn để ghi chính lỗi buffer.

Ở baseline, sáu mốc đủ xa ranh giới ít nhất 0.75 giây. Chúng giúp nhìn đầu ra đã có thời gian settle, không phải một cam kết hệ quyết định phải luôn có độ trễ bằng 0.75 giây.

### 8.3. CheckDecisionHealth và tiêu chí settle

Trong 0.5 giây đầu sau DesiredChangedAt, khác biệt giữa desired và view là TRANSITION_PENDING; không gọi là PASS cho nội dung mới và không kết luận lỗi chỉ từ một frame ấy.

Sau cửa sổ đó, kiểm:

- bHasLease=true, CurrentLeaseEpoch=SessionEpoch=Epoch.
- Lease mode=SessionMode; Leaf của lease và ViewSnapshot bằng DesiredLeaf.
- bPublished=true, snapshot token trùng lease và text bằng catalog.
- Nếu BT: controller/Pawn đúng hai chiều, BlackboardRef hợp lệ và key bằng DesiredLeaf.
- Nếu ST: không có DecisionController của fixture, asset/component đúng mode.
- ConfigMode không đổi, thời gian và sample buffer hợp lệ.

Nếu vi phạm thì ghi row DECISION_HEALTH_FAIL, giữ snapshot quan sát được và StopSession. Đừng tự SetText đúng catalog ngay trong health check vì làm như vậy sẽ che việc cây không thực hiện nhiệm vụ.

0.5 giây là dung sai quan sát của bài, không phải hạn thời gian thực được engine bảo đảm. Khi nghiên cứu latency phải đo riêng thời điểm key/transition/task enter/view commit bằng công cụ phù hợp. Bài chỉ kiểm một hợp đồng ứng dụng hữu hạn và có giới hạn.

## 9. Kế hoạch chạy và ma trận nghiệm thu

### 9.1. Một lượt baseline đầy đủ

1. Dừng PIE, phục hồi fixture R01 và đặt ConfigMode=StateTreeOnly.
2. Compile/save asset liên quan; ghi engine/build/map/revision và kết quả audit.
3. Play, xác nhận view trung tính và chưa có controller, rồi Start đúng một lần.
4. Quan sát các mốc; không bấm Close/Stop; để phiên dừng ở 20 giây.
5. Lưu Rows và FinalReason, ảnh active path ở ít nhất A và Closing.
6. Dừng PIE, đặt BehaviorTreeOnly, chạy lại từ trạng thái mới và cùng lịch.
7. Lưu asset debugger/Blackboard phù hợp mode; so theo ý nghĩa row, không so LeaseId giữa hai engine hoạt động khác nhau.

ExpectedLeaf ở sáu mốc là 0,1,2,3,4,5. Lease phải dương và nhất quán nội bộ; không mặc định số lease luôn bằng Leaf+1.

### 9.2. Các ca độc lập

Mỗi ca bắt đầu từ phiên mới và khôi phục R01 sau khi thử biến thể. Ca lỗi không được cộng dồn lên ca kế tiếp.

| Mã | Đầu vào/thao tác | Kết quả cần đối chiếu |
|---|---|---|
| D01 | StateTree baseline | Sáu mốc đúng leaf/token; tự dừng, view trung tính |
| D02 | BT baseline | Cùng nội dung sáu mốc, Blackboard khớp, tự dừng |
| D03 | Start lặp lúc đang ở A | SESSION_BUSY; không reset elapsed, epoch hoặc nội dung |
| D04 | CloseEarly lúc đang ở A | Closing sau settle, Closed sau 3 giây; không trở lại B |
| D05 | CloseEarly lặp | Không đổi CloseStartedAt; không kéo dài Closing |
| D06 | Stop lúc A đang giữ view | Lease thu hồi, neutral, không publish lại sau stop |
| D07 | Task release bằng token của phiên cũ | RELEASE_STALE; view của phiên hiện tại không bị xóa |
| D08 | Đổi ConfigMode khi đang chạy | INVALID mode change, dừng; không tự chạy hệ còn lại |
| D09 | BT: bỏ Observer Aborts ở nhánh A, bản sao thử | Health check phát hiện view cũ sau settle; không sửa chữ thay cây |
| D10 | ST: xóa Transition rời miền Open, bản sao thử | A/B không được coi là Closing; lỗi quan sát được, không báo đạt |
| D11 | BT: key sai tên hoặc sai asset, bản sao thử | Setup/readback hoặc health fail có Reason; không fallback Ready |
| D12 | ST: LeafId B gán nhầm 2, bản sao thử | Claim bị từ chối và đường lỗi rõ; không công bố A cho lịch B |
| D13 | Kết thúc level giữa Caption | Không còn logic/widget/controller sở hữu của phiên cũ |
| D14 | Gap game vượt 0.25 giây trong lượt thử | INVALID_CLOCK_OR_GAP; không giả mạo các sample bị bỏ qua |
| D15 | MaxRows bị giảm trong ca âm | Dừng REPORT_CAPACITY_EXCEEDED; FinalReason vẫn lưu được |
| D16 | Publish dùng Mode khác mode phiên | Từ chối, không ghi view; chỉ đúng hệ được quyền |

D07 và D16 có thể kiểm trước bằng gọi hàm broker từ nút debug riêng trong level thử, truyền token dựng. Các lời gọi dựng kiểm guard, không chứng minh task engine thực sự tạo callback muộn. Muốn chứng minh cleanup runtime phải có cả D06/D13 và log task tương ứng.

## 10. Lỗi thường gặp và cách sửa

| Triệu chứng / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa cụ thể |
|---|---|---|
| StateTree ở A mãi dù DesiredLeaf=4 | Chỉ có Enter Condition mà thiếu Transition rời Open; lịch đổi không tự tạo selection mong muốn | Thêm Transition On Tick ở Open cho ngoài miền 1..3, giữ guard nội bộ con đúng miền; kiểm D10 |
| Task StateTree lặp Enter liên tục | FinishTask(true) ngay sau Publish kết hợp đường completion quay Root tạo vòng chọn lại | Giữ task Running cho hoạt động giữ view; không hoàn thành trên đường publish hợp lệ |
| BT chuyển key nhưng nhãn cũ còn | Decorator không quan sát/không abort đúng nhánh hoặc key ghi vào component khác khiến UI tiếp tục công bố hoạt động hết quyền | Rà asset,key,type, BlackboardRef và Observer Aborts; kiểm cả A→B lẫn A→Closing |
| Abort treo, task mới không được chọn | Receive Abort AI thiếu Finish Abort ở một nhánh, thường khi Guide invalid, nên quá trình nhường quyền chưa kết thúc | Dọn local cả hai nhánh rồi Finish Abort; release stale không phải lý do chờ vô hạn |
| Chữ đúng rồi trống ngẫu nhiên | Release của task cũ ClearText vô điều kiện sau task mới publish | So toàn bộ epoch/lease/mode/leaf trước release; không cho task gọi widget trực tiếp |
| Hai mode tranh nhau bảng chữ | Component tự Start trong khi BT cũng chạy, hoặc nhánh switch không loại trừ làm nguồn quyết định và kết quả không còn gắn một mode | Tắt auto start, preflight mode sở hữu, broker từ chối RequestMode khác phiên |
| Một lần Start tạo nhiều controller | OnPossess tự Run lại hoặc RequestStart không có guard Running làm lặp tài nguyên, token hoặc phiên ngoài ý định | Giữ một điểm start, verify cặp Pawn/Controller, dùng SESSION_BUSY không tăng epoch |
| Lịch BT khác lịch ST một nhịp | Mỗi hệ giữ timer hoặc tự cộng elapsed khác nhau khiến hai report không còn chung đầu vào thời gian | Chỉ Pawn tính lịch; Blackboard là bản sao một chiều, task không sửa đồng hồ |
| Closed bị claim lại liên tục | BTT Finish Execute(true) dù hoạt động vẫn cần giữ quyền | Giữ task thực thi cho tới abort/stop; đừng coi SetText xong là lifecycle đã xong |
| Snapshot A có Body của B | Hai nơi viết từng phần UI hoặc widget tự resolve catalog tạo nội dung ghép không đại diện một leaf đã được cấp quyền | Tạo struct đầy đủ trong broker rồi ApplySnapshot một lần, widget không chọn nội dung |
| Sample mốc cũ có trạng thái cuối phiên | Sau gap lớn, graph bù nhiều sample bằng cùng snapshot nên báo cáo dựng lại lịch sử chưa quan sát | Guard gap trước thu mẫu, lưu thời gian quan sát thật, không dựng lại lịch sử chưa đo |
| Health luôn xanh dù cây chết | Health tự cập nhật view theo lịch trước khi kiểm | Health chỉ đọc và báo lỗi; mọi publish phải qua task được cấp lease |
| EndPlay xóa controller không thuộc fixture | Chỉ thấy GetController khác None rồi hủy, không kiểm ownership, có thể phá tài nguyên của hệ khác trong level | Thu hồi tài nguyên của Self, so DecisionController và cặp Pawn trước unpossess/destroy |
| Chuyển A→Closing không ra khỏi nhóm Open | OR của condition bị viết thành AND hoặc child mismatch trỏ sai nhóm khiến dữ liệu ngoài miền không có đường chọn hợp lệ | Rà group ngoặc, miền leaf và điểm đến; chụp condition thật thay vì chỉ chú thích |

## 11. Bài thực hành

Mỗi đề bắt đầu từ fixture R01, không cộng dồn biến thể. Bài 1 đọc trạng thái, bài 2–4 xử lý miền và vòng đời, bài 5 tổng hợp quyết định bàn giao. Nộp bảng dữ kiện → quyết định → lý do; bài 2 thêm bảng điều kiện/đích, bài 3 thêm guard và kết quả, bài 4 thêm thứ tự kiểm cùng nhánh cleanup, bài 5 thêm danh sách chứng cứ còn thiếu. Chưa cần chạy Unreal để giải phần suy luận; khi thực sự dựng thử, giữ báo cáo runtime tách riêng.

### Bài 1 — Đọc đường trạng thái

Ở t=8, lịch bình thường có DesiredLeaf=2. StateTree debugger cho đường Root/Open/Caption/A, task A đang Running và snapshot Leaf=2, token đúng. Một bạn nói “task chưa hoàn thành nên bài đang lỗi”. Đánh giá câu nói, nêu thời điểm hoạt động giữ view phải kết thúc và dữ kiện còn thiếu để chứng nhận toàn bộ phiên.

### Bài 2 — Chọn Transition đúng miền

Khi DesiredLeaf đổi 2→4, A có một Transition “DesiredLeaf!=2 → Open”; Open chỉ có con cho 1..3. Không có Transition rời Open. Chỉ ra lỗi và viết lại hai lớp điều kiện để vẫn xử lý được 2→3 nhưng không ép 2→4 trở lại Open.

### Bài 3 — Release muộn

Broker đang giữ Epoch=12, LeaseId=9, Mode=BT, Leaf=3. Callback cũ gọi Release với Epoch=11, LeaseId=9, Mode=BT, Leaf=2. Bạn có được xóa view vì LeaseId bằng nhau không? Viết guard tối thiểu và kết quả trả về; nói rõ log này kiểm được điều gì, chưa kiểm được điều gì.

### Bài 4 — Blackboard đúng chưa đủ

Trong mode BT, Pawn.DesiredLeaf=4, Blackboard DesiredLeaf=4 nhưng view vẫn A sau 0.8 giây. Không có lỗi clock. Đề xuất thứ tự ba bước kiểm tra trước khi sửa text. Nếu phát hiện task A có Receive Abort AI nhưng không Finish Abort ở nhánh cast fail, cách sửa đúng là gì?

### Bài 5 — So sánh hai hồ sơ

Hồ sơ ST có sáu sample đúng, nhưng không lưu EndPlay. Hồ sơ BT có sáu sample đúng, đã kiểm Stop ở Caption, nhưng catalog khác R01. Viết bảng hai hàng nêu điều đã có bằng chứng, điều chưa được chứng nhận và bước bổ sung phù hợp cho từng hồ sơ. Liệt kê ba nhóm dữ kiện cần bổ sung; giải thích vì sao chưa được kết luận công cụ nào “tốt hơn” hoặc gộp hai hồ sơ thành một baseline đã đạt.

<details>
<summary>Đáp án tham khảo cho bài thực hành</summary>

**Bài 1.** Running là chủ ý: task đang giữ view, không phải chờ một phép tính bị treo. Nó release khi rời A hoặc stop. Chưa đủ chứng nhận Closed/Stop, cleanup, ca âm, tính đúng của các mốc khác hoặc mode còn lại. Đường active và snapshot đúng chỉ hỗ trợ kết luận tại mốc đã quan sát.

**Bài 2.** Con trỏ về Open không có lá hợp lệ cho 4. Ở A chỉ chuyển nội bộ khi DesiredLeaf=3 → Caption. Ở Open đặt ngoài miền 1..3 → Root; Root chọn Closing khi 4. Có thể chọn cách tương đương nhưng phải phủ miền rõ và không tạo vòng chọn trạng thái không có con hợp lệ.

**Bài 3.** Không xóa. Guard gồm Running/không Stopping khi cần công bố, bHasLease và toàn bộ Epoch/LeaseId/Mode/Leaf trùng lease hiện hành. Release không trùng trả false/RELEASE_STALE và giữ view. Dữ liệu dựng chứng minh nhánh guard theo token, chưa chứng minh engine thực sự đã tạo callback trễ trong một lượt.

**Bài 4.** Kiểm key đúng component đang được cây sử dụng; kiểm điều kiện/Observer Aborts trên nhánh A và Closing; kiểm Receive Abort AI cùng token cleanup. Không SetText để che lỗi. Nhánh cast fail vẫn dọn local và Finish Abort; không dereference Guide invalid và không chờ release thành công mới cho abort hoàn tất.

**Bài 5.** Hàng ST: sáu mốc hỗ trợ view/token tại các lần lấy mẫu, chưa hỗ trợ cleanup khi level kết thúc; bổ sung D13 và bằng chứng dọn tài nguyên đúng revision. Hàng BT: một số chuyển/stop được quan sát trên catalog khác, chưa phải đối chứng R01; phục hồi catalog rồi chạy hồ sơ riêng, giữ cả dữ liệu khác revision như ghi nhận ngoài baseline. Ba nhóm bổ sung là revision/catalog đồng nhất, hồ sơ stop/EndPlay tương ứng, metadata engine/build cùng row/debugger. Không gộp hai tập để lấp phần thiếu: chúng không cùng mode/đầu vào và không thay được ca chưa kiểm. Không có số đo chi phí hay phạm vi lỗi tương đương để xếp hạng hai công cụ.

</details>

## 12. Câu hỏi tự kiểm tra

1. Enter Condition đúng có tự bảo đảm một StateTree đang active sẽ chuyển ngay khi dữ liệu đổi không?
2. Vì sao Open và Caption trong fixture không gắn task ghi bảng chữ?
3. Blackboard key là nguồn lịch hay bản sao? Ai được sửa DesiredLeaf?
4. Khi Publish thành công, vì sao task BT không Finish Execute(true)?
5. Release bị từ chối vì stale có được coi là lý do không Finish Abort?
6. Vì sao Report/Health không tự sửa view theo Expected?

<details>
<summary>Đáp án và giải thích tự kiểm tra</summary>

1. Không. Cần đường Transition/selection đã cấu hình; chỉ sửa Enter Condition không thay thế cách rời trạng thái đang giữ.
2. Để chỉ lá sở hữu view. Task ở nhiều cấp active có thể chồng quyền; phân cấp không tự tuần tự hóa các action.
3. Pawn là nguồn lịch; Blackboard là bản sao một chiều trong mode BT. Broker UpdateSchedule/ReportFault viết DesiredLeaf, không task hoặc widget.
4. Hoạt động giữ view chưa kết thúc. Finish Execute trả quyền thực thi về cây và có thể gây chọn lại; abort/stop mới kết thúc lifecycle đã chọn.
5. Không. Token stale nghĩa quyền cũ đã bị thu hồi hoặc thay thế; dọn local và Finish Abort để task không treo.
6. Vì sửa trước kiểm sẽ làm cây chết trông vẫn đúng. Health chỉ đọc, ghi sai khác và dừng; publish phải do task có lease.

</details>

## 13. Checklist nghiệm thu / rà soát

- [ ] H1, nội dung và fixture đúng quầy bảo tàng ảo, không thêm hành vi ngoài phạm vi.
- [ ] Chỉ một mode chạy trên một Pawn trong một phiên.
- [ ] StateTree dùng đúng schema, context, binding và Transition theo miền.
- [ ] BT dùng đúng Blackboard/key/type và Observer Aborts.
- [ ] Task giữ Running đúng nghĩa, Exit/Abort có cleanup và kết thúc phù hợp.
- [ ] Broker kiểm đầy đủ epoch, lease, mode và leaf.
- [ ] Stop thu hồi quyền trước khi yêu cầu cây dừng; EndPlay dọn tài nguyên sở hữu.
- [ ] Sample ghi thời điểm quan sát thật, không bù lịch sử bằng snapshot cuối.
- [ ] Kết quả Expected/Observed tách riêng; phần chưa chạy giữ NOT RUN.
- [ ] Hai hồ sơ có engine/build/map/revision và sai khác có thể đối chiếu.
- [ ] Đối chiếu riêng đường A→B trong miền và A→Closing ra ngoài miền.
- [ ] Phân biệt broker thu hồi lease với bằng chứng Exit/Abort đã hoàn tất.
- [ ] Không gộp report khác catalog hoặc dùng sample đúng thay chứng cứ EndPlay.

## 14. Tài liệu tham khảo

- [StateTree Overview — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-state-tree-in-unreal-engine?application_version=5.6): tra selection, hierarchy, transition và nguồn binding.
- [StateTree Quick Start — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/statetree-quick-start-guide?application_version=5.6): tra Component Schema và cách nối thuộc tính context.
- [StateTreeTaskBlueprintBase — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/StateTreeTaskBlueprintBase?application_version=5.6): tra EnterState mới, FinishTask và ExitState; không cần chạy Python.
- [Behavior Tree Overview](https://dev.epicgames.com/documentation/unreal-engine/behavior-tree-in-unreal-engine---overview): tra lựa chọn và observer; trang mở ở nhánh 5.9.
- [UBTTask_BlueprintBase — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/BehaviorTree/Tasks/UBTTask_BlueprintBase?application_version=5.5): tra Execute/Abort và trách nhiệm cleanup callback.
- [AAIController — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/AAIController?application_version=5.5): tra RunBehaviorTree/UseBlackboard, lớp sở hữu, đầu vào và giá trị bool; không thay kết quả chạy.

Engine của người học chưa được biết. Các nhánh tài liệu trên đã được đối chiếu khi soạn, không dùng nhánh mặc định website để suy phiên bản project. Nếu node, schema hay completion policy khác, ghi phiên bản thực và rà API tương ứng trước khi đổi graph; không chuyển một mô tả tài liệu thành lời khẳng định đã chạy thành công.
