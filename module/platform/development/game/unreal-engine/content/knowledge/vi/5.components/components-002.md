# Tạo Component tái sử dụng cho hành vi của nhiều Actor

> **Trọng tâm bài học:** Đóng gói luật lượt sử dụng trong một ActorComponent có API rõ ràng, rồi dùng nó ở hai host không cùng lớp gameplay mà vẫn giữ trạng thái riêng. **Nguyên tắc cốt lõi:** Chốt dữ liệu trước khi thông báo, chỉ một nơi được ghi ngân sách và dựng phần nhìn từ snapshot; dùng chung lớp không có nghĩa dùng chung instance hoặc tự có chống gửi lặp.

## Mục tiêu học tập

1. Chọn ActorComponent cho luật lượt phi không gian và giải thích vì sao không cần SceneComponent.
2. Khai báo cấu hình, trạng thái đã chốt và API có kiểu; xác nhận host không có đường ghi Remaining.
3. Lắp cùng lớp BPC_UseBudget vào hai host độc lập rồi đối chiếu snapshot sau một yêu cầu để phát hiện dùng nhầm instance.
4. Nối đúng Target/handler, dựng lại phần nhìn từ GetSnapshot và kiểm tra không phát sinh tiêu thụ.
5. Đối chiếu R1–R5 với hợp đồng để phát hiện khởi tạo lặp, cấu hình sai, thiếu lượt và callback gọi ngược.

Một quầy phát thẻ lưu niệm và một đèn kể chuyện có hình dáng, phản hồi và mục đích khác nhau. Tuy vậy, cả hai đều có thể dùng cùng một quy tắc: mỗi phiên bắt đầu với một số lượt, yêu cầu hợp lệ làm giảm số lượt, yêu cầu vượt số còn lại bị từ chối. Nếu chép quy tắc ấy vào hai Actor rồi sửa riêng, chúng rất dễ lệch nhau ở trường hợp số âm, khởi tạo lặp hoặc hết lượt.

Bài này xây dựng một Actor Component chỉ quản lý **ngân sách lượt sử dụng**. Hai lớp Actor không cùng lớp cha gameplay sẽ cùng chứa Component đó; mỗi Actor giữ cách trình bày riêng. Mục tiêu không phải làm mọi Actor giống nhau, mà làm cho một luật có thể được dùng lại mà không biết tên mesh, đèn, widget hay lớp chủ sở hữu.

Các tên asset, thông số và bảng kết quả của UseDesk dưới đây là dữ liệu tự tạo để thực hành. Chúng là đặc tả và kết quả suy ra từ graph, **không phải nhật ký đã chạy Unreal Engine**. Chỉ đổi một dòng kiểm tra thành PASS khi có bằng chứng chạy tương ứng trên phiên bản đang dùng.

## 1. Bối cảnh và phạm vi

Phạm vi là một Level thử, một người chơi, các graph chạy trên game thread và các Component được thêm sẵn trong Blueprint Editor. Bài chưa triển khai replication, lưu tiến trình, giao dịch máy chủ, đồng bộ nhiều luồng hoặc tạo Component động. Một yêu cầu bị gửi hai lần vẫn là hai yêu cầu; không được coi thiết kế này là cơ chế chống gửi lặp qua mạng.

Chuẩn bị một project thử riêng có thể chỉnh sửa, ghi phiên bản engine và tạo Level **L_UseDesk**. Các bước giao diện dùng cách gọi của tài liệu Epic UE 5.6. Nếu phiên bản hiện tại đổi vị trí nút, tìm theo tên chức năng và xác nhận đúng kiểu đích; không chọn một node gần tên nhưng khác Target để làm graph hết lỗi.

## 2. Chọn ranh giới dùng lại trước khi tạo asset

### 2.1. Ba lớp trách nhiệm

Tách yêu cầu thành ba câu hỏi:

| Câu hỏi | Nơi chịu trách nhiệm trong UseDesk |
|---|---|
| Có được trừ số lượt này không? | BPC_UseBudget |
| Actor này phản hồi khi được dùng như thế nào? | BP_PostcardBooth hoặc BP_StoryBeacon |
| Thử các bước nào, theo thứ tự nào? | Level Blueprint của L_UseDesk |

Component không biết quầy sẽ phát một tấm thẻ hay đèn sẽ báo một câu chuyện. Nó chỉ trả lời yêu cầu số học và phát dữ liệu trạng thái đã được chấp nhận. Actor không tự trừ thêm một biến Remaining riêng sau khi nhận sự kiện. Level Blueprint không chứa bản thứ ba của luật.

Một dấu hiệu ranh giới chưa tốt là bên trong Component có graph:

```text
Get Owner
  → Cast to BP_PostcardBooth
  → nếu thất bại, Cast to BP_StoryBeacon
  → tìm TextRender hoặc PointLight theo tên
```

Component như vậy vẫn bị buộc vào hai loại chủ thể. Thêm chủ thể thứ ba lại phải sửa phần được gọi là “dùng chung”. Trong bài này, Component không cần Get Owner để thực hiện luật. Host chủ động giữ tham chiếu đến Component của mình và tự nối phần trình bày.

### 2.2. Vì sao không dùng một Actor cha chung?

Có thể dùng kế thừa khi hai loại đối tượng thật sự có cùng quan hệ “là một loại”. Nhưng việc quầy và đèn đều có lượt sử dụng không bắt buộc chúng trở thành con của một Actor gameplay chung.

Chọn composition ở đây vì:

- Quy tắc lượt là một khả năng có thể thêm hoặc bỏ khỏi một host.
- Kiosk và beacon có thể phát triển cấu trúc Component hiển thị riêng.
- Muốn sửa giới hạn số học thì sửa một lớp BPC_UseBudget, không đổi hệ cây lớp của host.
- Một instance của Component vẫn có dữ liệu riêng; dùng chung lớp không có nghĩa dùng chung số lượt.

Đây là quyết định thiết kế cho bài thử, không phải lệnh cấm kế thừa. Nếu cả hai host thật sự chia sẻ giao thức tương tác lớn hơn, một lớp nền hoặc interface có thể có ích ở vòng sau. Không thêm abstraction chỉ để tránh hai wrapper ngắn.

### 2.3. Vì sao chọn ActorComponent?

Ngân sách lượt không có Location, Rotation hoặc Scale. Nó không cần mesh, collision hoặc một điểm gắn. Chọn **ActorComponent**, không chọn SceneComponent chỉ vì muốn thấy nó trong cây không gian.

Theo [Components của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6), lớp ActorComponent phù hợp với hành vi trừu tượng; SceneComponent bổ sung transform, còn các lớp PrimitiveComponent bổ sung khả năng hình học. Bài dùng sự phân biệt đó để giữ luật tách khỏi phần nhìn, không suy ra rằng mọi hành vi của dự án đều phải nằm trong Component.

## 3. Hợp đồng BPC_UseBudget

### 3.1. Bất biến và giới hạn

Trong một phiên đã khởi tạo hợp lệ:

```text
1 <= ActiveCapacity <= 1000
0 <= Remaining <= ActiveCapacity
Revision bắt đầu bằng 1 sau khởi tạo thành công.
Mỗi TryUse được chấp nhận tăng Revision đúng 1.
Một TryUse bị từ chối không đổi Remaining hoặc Revision.
Chỉ BPC_UseBudget được ghi trạng thái runtime của ngân sách.
```

Giới hạn 1000 là quy ước của bàn thử, không phải giới hạn của Unreal. Nó làm dữ liệu dễ kiểm tra, tránh dùng một số khổng lồ để che thiết kế chưa rõ, đồng thời giữ phép tính trong miền đơn giản. Do không có đường nạp thêm lượt trong bài, một phiên có tối đa 1000 lần trừ thành công và một lần khởi tạo, nên Revision không cần tăng vô hạn.

Không dùng Float cho số lượt nguyên. Không clamp một cấu hình sai rồi báo khởi tạo thành công, vì như vậy người đặt dữ liệu không biết mình đã nhập Start vượt Capacity.

### 3.2. Cấu hình khác trạng thái

Tạo Actor Component Blueprint **BPC_UseBudget**. Trong Content Browser, tạo Blueprint Class rồi chọn Actor Component; nếu hộp thoại dùng danh sách All Classes, tìm ActorComponent và xác nhận lớp cha trước khi tạo. Compile asset trước khi tìm nó trong Add Component của host.

Tạo các biến sau, đặt nhóm rõ ràng và ghi Tooltip:

| Biến | Kiểu | Mặc định | Vai trò |
|---|---|---:|---|
| ConfigCapacity | Integer | 3 | Sức chứa cấu hình; cho phép chỉnh trên Component của host |
| ConfigStart | Integer | 3 | Số lượt khởi đầu; cho phép chỉnh cùng ConfigCapacity |
| bInitialized | Boolean | false | Trạng thái runtime nội bộ |
| ActiveCapacity | Integer | 0 | Capacity đã chốt cho phiên |
| Remaining | Integer | 0 | Số lượt hiện tại |
| Revision | Integer | 0 | Số phiên bản thay đổi trong instance |
| bInNotification | Boolean | false | Chặn lệnh thay đổi quay lại từ callback đồng bộ |

Hai biến Config được chỉnh trước khi bắt đầu lượt thử. Các biến runtime không mở Instance Editable và không để host tự Set; bật quyền Private phù hợp trong Blueprint của chúng. Quyền truy cập biến và khả năng chỉnh trong Details là những vấn đề cần đọc đúng theo giao diện của phiên bản đang dùng. Không dùng một biểu tượng con mắt để suy ra toàn bộ hợp đồng API.

Ngay cả khi công cụ cho phép sửa Config lúc đang chơi, bài **không hỗ trợ đổi cấu hình đang hoạt động**. InitializeBudget sao chép hai giá trị hợp lệ sang ActiveCapacity và Remaining một lần. TryUse không đọc lại ConfigCapacity sau đó. Nếu muốn kiểm cấu hình khác, dừng phiên, sửa dữ liệu rồi chạy lượt mới từ baseline.

Tắt **Start with Tick Enabled** trong Component và không nối Event Tick. Luật chỉ chạy khi có lệnh, không cần hỏi lại mỗi frame. Đây là quyết định về thời điểm cập nhật, không phải bằng chứng đã tăng FPS.

### 3.3. Kiểu kết quả

Tạo Blueprint Enumeration **E_UseBudgetResult** với các mục:

```text
Initialized
AlreadyInitialized
Applied
NotReady
InvalidConfig
InvalidAmount
Insufficient
Busy
```

Không dùng String “OK” vừa cho khởi tạo vừa cho tiêu thụ. Host chỉ phát phản hồi sử dụng thành công khi kết quả là Applied. Initialized cho biết ngân sách đã sẵn sàng, không có nghĩa người chơi vừa dùng quầy hoặc kích hoạt câu chuyện.

Dữ liệu giao tiếp đều là giá trị nhỏ có kiểu. Không truyền mesh, Actor chủ, widget hoặc một tham chiếu cấp phát có phạm vi không rõ.

### 3.4. API công khai và sự kiện

| Thành phần | Đầu vào | Đầu ra | Quyền thay đổi |
|---|---|---|---|
| InitializeBudget | Không có | Result: E_UseBudgetResult | Chốt trạng thái đúng một lần nếu cấu hình hợp lệ |
| TryUse | Amount: Integer | Result, RemainingAfter: Integer | Trừ khi tất cả điều kiện đạt |
| GetSnapshot | Không có | Ready: Boolean, Value: Integer, Capacity: Integer, Version: Integer | Chỉ đọc |
| OnBudgetChanged | Ready, Value, Capacity, Version | Event Dispatcher không có giá trị trả về | Thông báo snapshot đã chốt |

Đặt InitializeBudget và TryUse là function có exec, không đánh Pure. GetSnapshot có thể là Pure vì chỉ đọc bInitialized, Remaining, ActiveCapacity và Revision. Đừng giấu Set Remaining trong getter để “tiện cập nhật UI”.

Tài liệu [Functions của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6) giải thích khác biệt giữa function có exec và function Pure. Trong thiết kế này, tên getter không đủ; graph của nó cũng phải thực sự không gây tác dụng phụ.

## 4. Dựng các graph của Component

Các khối sau là **mô tả graph theo thứ tự exec**, không phải mã có thể dán vào Unreal để tự tạo node. Người học cần tạo node, nối pin dữ liệu đúng kiểu và kiểm tra từng Return Node. Không đưa Delay hoặc một thao tác latent vào các function này.

### 4.1. GetSnapshot

Tạo function GetSnapshot, khai báo bốn output:

- Ready: Boolean, lấy từ bInitialized.
- Value: Integer, lấy từ Remaining.
- Capacity: Integer, lấy từ ActiveCapacity.
- Version: Integer, lấy từ Revision.

Nối trực tiếp các Get tới Return. Không đọc ConfigStart để làm Value. Trước khởi tạo, snapshot là false, 0, 0, 0; sau khởi tạo, nó mô tả dữ liệu đã hoạt động.

Nếu một graph cần lưu snapshot để so trước/sau, đưa các output vào biến local của graph ấy. Không mặc định rằng một Pure node chỉ được đánh giá đúng một lần trong mọi cách nối dây.

### 4.2. InitializeBudget

Thứ tự kiểm tra là một phần hợp đồng:

```text
InitializeBudget:
  nếu bInNotification:
    Return Busy

  nếu bInitialized:
    Return AlreadyInitialized

  nếu ConfigCapacity < 1 hoặc ConfigCapacity > 1000:
    Return InvalidConfig

  nếu ConfigStart < 0 hoặc ConfigStart > ConfigCapacity:
    Return InvalidConfig

  Set bInNotification = true
  Set ActiveCapacity = ConfigCapacity
  Set Remaining = ConfigStart
  Set Revision = 1
  Set bInitialized = true

  Call OnBudgetChanged(true, Remaining, ActiveCapacity, Revision)

  Set bInNotification = false
  Return Initialized
```

Tạo đủ các Branch theo trình tự; không chỉ ghép một biểu thức dài rồi để nhánh false rơi vào graph cập nhật. Bốn đường trả về sớm không được chạm vào trạng thái.

Thành công khởi tạo phát một sự kiện. Khởi tạo lặp không phát sự kiện và không trả Remaining về ConfigStart. Nếu quầy đã hết lượt mà lần gọi InitializeBudget thứ hai lại làm nó đầy, API ấy là Reset được đặt tên sai.

bInNotification được bật trước khi gọi dispatcher và hạ sau khi dispatcher trả về. Những biến số đã được chốt trước khi listener đọc snapshot. Nó bảo vệ trước một listener nối sai, gọi lại một lệnh thay đổi trong lúc đang nhận thông báo.

Đây là chặn tái nhập đồng bộ của bàn thử trên game thread, không phải lock đa luồng hoặc transaction mạng. Nó cũng không bảo vệ được graph ngoài cố tình truy cập và ghi biến runtime trái hợp đồng.

### 4.3. TryUse

Tạo function TryUse với input Amount và hai output. Giữ output RemainingAfter đúng ở mọi nhánh, kể cả từ chối:

```text
TryUse(Amount):
  nếu bInNotification:
    Return Busy, Remaining

  nếu không bInitialized:
    Return NotReady, Remaining

  nếu Amount <= 0:
    Return InvalidAmount, Remaining

  nếu Amount > Remaining:
    Return Insufficient, Remaining

  Set bInNotification = true
  Set Remaining = Remaining - Amount
  Set Revision = Revision + 1

  Call OnBudgetChanged(true, Remaining, ActiveCapacity, Revision)

  Set bInNotification = false
  Return Applied, Remaining
```

Không clamp Amount vào phần còn lại. Với Remaining = 2, TryUse(3) bị từ chối và vẫn còn 2; không tự nhận 2 rồi báo Applied cho yêu cầu 3.

Không tách “đủ lượt” ở host rồi “trừ lượt” trong Component thành hai nguồn luật. Host có thể đọc snapshot để trình bày, nhưng quyết định cuối cùng phải nằm trong TryUse.

Vì Remaining đã được khởi tạo trong miền 0..1000, phép trừ chỉ chạy khi 0 < Amount <= Remaining. Sau một lần trừ, kết quả vẫn ở miền hợp lệ mà không cần dùng clamp để sửa hậu quả.

### 4.4. Dispatcher là thông báo, không phải nơi ra quyết định

Tạo OnBudgetChanged trong My Blueprint, khai báo bốn input đúng kiểu và đúng thứ tự:

```text
Ready    : Boolean
Value    : Integer
Capacity : Integer
Version  : Integer
```

Thực hiện Call dispatcher sau khi các Set đã xong. Không hỏi listener có đồng ý với phép trừ rồi để nhiều listener mỗi nơi tự thay số. Mỗi host chỉ đọc dữ liệu trong event và cập nhật phần nhìn.

Một dispatcher không có listener sẽ không giúp dựng giao diện, nhưng điều đó không làm phép trừ bị hủy. Component vẫn sở hữu trạng thái. Việc bind và việc gửi snapshot là hai phần khác nhau, theo [Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6) và [Creating Dispatcher Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-dispatcher-events-in-unreal-engine?application_version=5.6) của Epic.

### 4.5. Luồng trách nhiệm

```mermaid
flowchart TD
    A[Host giữ tham chiếu UseBudget của chính mình] --> B[Bind handler trình bày]
    B --> C[InitializeBudget]
    C --> D{Cấu hình hợp lệ?}
    D -- Không --> E[Snapshot chưa Ready và hiển thị lỗi cấu hình]
    D -- Có --> F[Chốt ActiveCapacity và Remaining]
    F --> G[Phát snapshot khởi tạo]
    G --> H[Host cập nhật text và đèn]
    H --> I[Yêu cầu TryUse với Amount]
    I --> J{Ready và Amount hợp lệ và đủ lượt?}
    J -- Không --> K[Trả lý do và giữ nguyên dữ liệu]
    J -- Có --> L[Trừ Remaining rồi tăng Revision]
    L --> M[Phát snapshot thay đổi]
    M --> H
    K --> N[Host báo từ chối mà không phát hiệu ứng thành công]
```

Các mũi tên không phải quan hệ attachment. BPC_UseBudget không đứng dưới PointLight trong cây Scene Component và không cần một transform để phát thông báo.

## 5. Hai host không chia sẻ lớp gameplay

### 5.1. BP_PostcardBooth

Tạo Actor Blueprint **BP_PostcardBooth**, lớp cha Actor, không làm con của BP_StoryBeacon.

Thêm:

- Scene Component làm Root.
- Static Mesh Component tên Body, chọn Cube có sẵn cho hình mẫu.
- Text Render Component tên BudgetLabel, đặt trước hoặc phía trên Body.
- BPC_UseBudget, đổi tên instance Component trong host thành UseBudget.

Chọn UseBudget trong Components panel, đặt ConfigCapacity = 3 và ConfigStart = 3. Đây là cấu hình của Component trong lớp host; sau khi đặt instance vào Level, đọc lại đúng Component để tránh sửa nhầm Actor khác.

Tạo function **ApplyBudgetSnapshot** trên host nhận Ready, Value, Capacity, Version:

```text
nếu Ready:
  Format Text "THẺ: {Value}/{Capacity}"
  Set Text trên BudgetLabel
nếu không Ready:
  Set Text trên BudgetLabel = "CHƯA SẴN SÀNG"

Print String một dòng chứa HostID, Ready, Value, Capacity, Version
không Set Remaining
không gọi TryUse
```

HostID là biến Name do người học đặt, không phải danh tính giao dịch toàn cục. Trong Level, dùng P01 cho quầy chính và P02 cho đối tượng đối chứng nếu có. Nó giúp đọc dấu vết, không cấp quyền sửa ngân sách.

### 5.2. BP_StoryBeacon

Tạo Actor Blueprint riêng **BP_StoryBeacon**, cũng bắt đầu từ Actor.

Thêm Root, một Cube Body để nhận diện, Point Light tên StoryLight, Text Render tên BudgetLabel và một BPC_UseBudget tên UseBudget. Đặt ConfigCapacity = 5, ConfigStart = 4.

Chọn StoryLight có Mobility cho phép thay đổi trong runtime; dùng Movable trong bàn thử để giảm việc trộn thêm điều kiện ánh sáng tĩnh. Đặt màu dễ nhận và ghi các thiết lập của light trong phiếu thử.

ApplyBudgetSnapshot của beacon:

```text
nếu Ready:
  Format Text "CHUYỆN: {Value}/{Capacity}"
  Set Text trên BudgetLabel
  Set Visibility trên StoryLight = (Value > 0)
nếu không Ready:
  Set Text trên BudgetLabel = "CHƯA SẴN SÀNG"
  Set Visibility trên StoryLight = false

Print String HostID, Ready, Value, Capacity, Version
không Set Remaining
không gọi TryUse
```

Bài dùng Visibility để bật/tắt biểu diễn ánh sáng, không đổi Affects World lúc runtime. [Point Lights của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/point-lights-in-unreal-engine?application_version=5.6) phân biệt những thiết lập đó. Nếu cảnh sáng khiến mắt khó nhận việc đổi light, kiểm tra Visibility và text cùng snapshot; không sửa luật ngân sách để “làm cho thấy rõ”.

Set Text ở đây có Target là **Text Render Component**, không phải Text widget của UMG. Trang [Set Text](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText) hiện được phục vụ ở phiên bản tài liệu mới hơn UE 5.6; đọc lại signature trên bản đang dùng. Bản thử không phụ thuộc một vị trí menu cố định.

### 5.3. Adapter giống nhau không phải luật được chép lại

Ở **mỗi** host, tạo các biến hỗ trợ sau; chúng không phải bản sao trạng thái ngân sách:

| Biến | Kiểu và mặc định | Quyền chỉnh |
|---|---|---|
| HostID | Name; đặt P01 hoặc B01 ở Level | Instance Editable, chỉ dùng nhận diện bằng chứng |
| bAutoInitialize | Boolean = true | Instance Editable trước lượt thử |
| bHostSetupComplete | Boolean = false | Host tự ghi, không cho bên ngoài Set |
| ObservedChangeEvents | Integer = 0 | Chỉ handler của host tăng |

Tạo getter Pure công khai **IsHostSetupComplete**, chỉ trả bHostSetupComplete. Tạo **GetBudgetState** Pure trên host, dùng UseBudget.GetSnapshot để trả Ready, Value, Capacity, Version và đọc thêm ObservedChangeEvents. Nhờ vậy Level Blueprint đọc được bằng chứng qua API host, không phải mở quyền ghi các biến nội bộ. Cả hai getter không gọi init, không đổi bộ đếm và không render.

Ở cả hai host, tạo function RequestUse(Amount), output Result và RemainingAfter:

1. Lấy trực tiếp tham chiếu UseBudget từ Components panel của chính host.
2. Gọi TryUse trên tham chiếu ấy.
3. Nếu Result = Applied, ghi phản hồi thành công riêng của host.
4. Nếu khác Applied, ghi đúng lý do từ chối; không phát phản hồi thành công.
5. Trả nguyên kết quả cho bên gọi.

Quầy có thể Print “đã nhận yêu cầu thẻ”, beacon Print “đã nhận yêu cầu chuyện”. Đó chỉ là phản hồi thử; bài chưa tạo hệ thống in thẻ hay phát audio thật.

Host không kiểm Amount để tự tính một Remaining khác. Hai wrapper ngắn có cấu trúc tương tự là chấp nhận được ở bước này: chúng giữ ranh giới giữa ý định tương tác và API dùng chung. Nếu cần gom giao diện host sau này, có thể thêm Blueprint Interface mà không thay luật Component.

## 6. Khởi tạo và kết nối theo một giao thức rõ ràng

### 6.1. Bind vào instance nào?

Trong EventGraph của từng host:

1. Kéo tham chiếu UseBudget của chính Actor vào graph.
2. Từ nó tạo Bind Event to OnBudgetChanged.
3. Tạo Custom Event **HandleBudgetChanged** từ pin Event để nhận đúng signature.
4. Nối các giá trị event sang ApplyBudgetSnapshot.
5. Tăng biến **ObservedChangeEvents** của host đúng một lần trong handler; biến này chỉ là bộ đếm bằng chứng.

Không bind vào một Component tìm được bằng Get All Actors of Class rồi lấy phần tử đầu. Việc “có event tới” không chứng minh nó tới từ Component đúng instance.

Theo [Binding and Unbinding Events của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6), một event cụ thể chỉ được bind một lần vào danh sách tương ứng. Tuy vậy, hai handler khác nhau hoặc hai nguồn Target khác nhau vẫn là hai kết nối. Không dựa vào việc bind lặp bị hạn chế để bỏ qua kiểm tra graph.

### 6.2. Host chủ động mở ngân sách

Tạo function InitializeAndPresent trong mỗi host:

```text
Call InitializeBudget trên UseBudget
lưu InitResult
Call GetSnapshot
Call ApplyBudgetSnapshot với bốn giá trị vừa đọc
Return InitResult
```

Event BeginPlay của host:

```text
Set ObservedChangeEvents = 0
Bind HandleBudgetChanged vào UseBudget.OnBudgetChanged

nếu bAutoInitialize:
  InitializeAndPresent
ngược lại:
  GetSnapshot → ApplyBudgetSnapshot

Set bHostSetupComplete = true
```

bAutoInitialize là Boolean của host, mặc định true; bHostSetupComplete mặc định false. Không gán bHostSetupComplete từ Construction Script.

Component không tự Initialize trong BeginPlay của nó. Bài không dựa vào một suy đoán rằng BeginPlay của host luôn chạy trước hoặc sau BeginPlay của mọi Component. Host là bên ra lệnh khởi tạo sau khi đã nối listener của mình.

Sau khởi tạo thành công, handler đã có thể cập nhật phần nhìn một lần, rồi ApplyBudgetSnapshot từ GetSnapshot cập nhật lại cùng dữ liệu. Việc dựng lại này phải an toàn: không trừ thêm lượt và không tạo thêm OnBudgetChanged. ObservedChangeEvents chỉ tăng ở handler, không tăng mỗi lần render.

Lượt đọc snapshot trực tiếp còn giúp khôi phục phần nhìn khi UI được dựng lại hoặc khi đã bỏ lỡ một thông báo. Dispatcher không tự phát lại lịch sử cho listener mới.

### 6.3. Dọn kết nối đúng phạm vi

Trong EndPlay của host, nếu tham chiếu UseBudget còn hợp lệ, unbind **đúng HandleBudgetChanged** từ đúng dispatcher instance. Không dùng Unbind All như thao tác dọn mặc định khi mình không sở hữu tất cả listener.

Thiết kế không có timer hoặc đăng ký ở một Actor toàn cục bên ngoài, nên phần dọn việc đang chạy rất nhỏ. Nếu sau này thêm timer hoặc lắng nghe một nguồn sống lâu hơn host, phải bổ sung quyền sở hữu và dọn chúng; không suy ra rằng mọi công việc tự biến mất chỉ vì Component bị hủy cùng Actor.

Không dùng “hết lượt” để Destroy Component. Remaining = 0 là trạng thái hợp lệ; giữ instance giúp caller nhận Insufficient thay vì một tham chiếu lỗi.

## 7. Sản phẩm mẫu: UseDesk và baseline

### 7.1. Danh mục tối thiểu

Tạo vùng nội dung riêng, chẳng hạn /Game/UseDesk, với các asset do mình tạo:

| Asset | Vai trò |
|---|---|
| E_UseBudgetResult | Kết quả có kiểu |
| BPC_UseBudget | Luật và trạng thái riêng của mỗi Component |
| BP_PostcardBooth | Host có text quầy |
| BP_StoryBeacon | Host có text và đèn |
| L_UseDesk | Level thử và kịch bản điều khiển |

Trong Level, đặt một booth ở X = -200, Y = 0, Z = 50 và một beacon ở X = 200, Y = 0, Z = 50. Những tọa độ này chỉ giúp nhìn tách hai host; chúng không ảnh hưởng luật ngân sách.

Đặt nhãn Actor **Booth_P01**, **Beacon_B01** và HostID lần lượt P01, B01. Chọn từng Actor, chọn UseBudget trong Details và xác nhận:

| Host | Lớp host | Capacity | Start | bAutoInitialize | bHostSetupComplete trước phiên |
|---|---|---:|---:|---|---|
| P01 | BP_PostcardBooth | 3 | 3 | true | false |
| B01 | BP_StoryBeacon | 5 | 4 | true | false |

Không đổi ConfigStart của B01 thành 5 vì nghĩ Capacity là số ban đầu. Hai giá trị có vai trò khác nhau và ca thử cố ý không cho chúng bằng nhau ở beacon.

### 7.2. Cổng chạy kịch bản

Trong Level Blueprint, giữ tham chiếu rõ tới hai Actor đã đặt. Tạo Custom Event RunUseDeskMain và một đường khởi động thử, chẳng hạn Keyboard 1 Pressed gọi event này khi đang PIE.

Trước khi chạy:

1. Kiểm hai tham chiếu hợp lệ.
2. Gọi IsHostSetupComplete của từng host, yêu cầu cả hai trả true.
3. Gọi GetBudgetState của từng host, yêu cầu Ready = true cho cả hai.
4. Nếu thiếu điều kiện, ghi BLOCKED và không gọi TryUse.
5. Dùng bMainRunStarted trong Level Blueprint, mặc định false, để kịch bản chính chỉ chạy một lần trong phiên.

Đường input chỉ phục vụ bàn thử, không thuộc BPC_UseBudget. Nếu nhấn phím không tới event, xác nhận focus của cửa sổ PIE và đường input trước. Không thêm Tick hoặc tự trừ biến để “kiểm tra tạm”.

Các lần gọi trong RunUseDeskMain nối bằng exec theo đúng bảng; sau mỗi lần gọi, đọc snapshot của **cả hai** host rồi ghi một dòng. Không thêm Delay để đoán rằng đối tượng khác “chắc đã sẵn sàng”.

### 7.3. Bảng kết quả mong đợi của lượt chính R1

Mỗi bộ ba dưới đây có dạng Remaining / Revision / ObservedChangeEvents. Capacity đã chốt của P01 là 3, của B01 là 5.

| Bước | Lệnh | Kết quả | P01 | B01 |
|---:|---|---|---|---|
| 0 | Hai host khởi tạo | Initialized cho mỗi host | 3 / 1 / 1 | 4 / 1 / 1 |
| 1 | P01.RequestUse(1) | Applied, RemainingAfter = 2 | 2 / 2 / 2 | 4 / 1 / 1 |
| 2 | B01.RequestUse(2) | Applied, RemainingAfter = 2 | 2 / 2 / 2 | 2 / 2 / 2 |
| 3 | P01.RequestUse(0) | InvalidAmount, 2 | 2 / 2 / 2 | 2 / 2 / 2 |
| 4 | P01.RequestUse(3) | Insufficient, 2 | 2 / 2 / 2 | 2 / 2 / 2 |
| 5 | P01.RequestUse(2) | Applied, 0 | 0 / 3 / 3 | 2 / 2 / 2 |
| 6 | P01.RequestUse(1) | Insufficient, 0 | 0 / 3 / 3 | 2 / 2 / 2 |
| 7 | B01.RequestUse(2) | Applied, 0 | 0 / 3 / 3 | 0 / 3 / 3 |
| 8 | P01.InitializeAndPresent() | AlreadyInitialized | 0 / 3 / 3 | 0 / 3 / 3 |

Bước 8 có thể dựng lại text thông qua snapshot nhưng không phát thay đổi ngân sách. Bài đếm event thay đổi, không đếm số lần gọi Set Text.

Bốn lệnh tiêu thụ thành công là bước 1, 2, 5 và 7. Mỗi host có hai lần thành công nên Revision cuối là 1 + 2 = 3. Các bước bị từ chối không góp thêm vào Revision hoặc event.

Nếu sau bước 1 beacon cũng giảm từ 4 xuống 3, vấn đề không nằm ở phép trừ 3 - 1. Hãy kiểm Target, việc chia sẻ một reference và đường host phản hồi trước.

## 8. Các lượt biên phải chạy độc lập

Dừng PIE và bắt đầu từ baseline riêng cho mỗi lượt. Không cộng dồn R2 vào R1 rồi đối chiếu với bảng có đầu vào khác.

### 8.1. R2: yêu cầu trước khởi tạo

Dùng một booth mới hoặc một phiên sạch của host thử:

- ConfigCapacity = 3, ConfigStart = 3.
- bAutoInitialize = false.
- Handler đã bind, bHostSetupComplete = true sau đường BeginPlay.
- Snapshot ban đầu false, 0, 0, 0; ObservedChangeEvents = 0.

Gọi RequestUse(1): mong đợi NotReady, RemainingAfter = 0, không có thay đổi. Sau đó gọi InitializeAndPresent: mong đợi Initialized, snapshot true, 3, 3, 1 và event count = 1. Gọi RequestUse(1) lần nữa: Applied, snapshot true, 2, 3, 2 và event count = 2.

Ca này chứng minh “Component đã tồn tại” không đồng nghĩa “hợp đồng dữ liệu đã được khởi tạo”. Không sửa nó bằng cách cho TryUse tự khởi tạo ngầm; như vậy nơi gửi lệnh mất khả năng phân biệt bước chuẩn bị với hành vi gameplay.

### 8.2. R3: cấu hình không hợp lệ

Tạo booth thử độc lập, Capacity = 2, Start = 3, bAutoInitialize = true.

Kết quả dự kiến:

- InitializeBudget trả InvalidConfig.
- Ready vẫn false; ActiveCapacity, Remaining, Revision đều 0.
- OnBudgetChanged không phát, event count = 0.
- Phần nhìn hiển thị CHƯA SẴN SÀNG; không gọi đó là “đã hết lượt”.
- RequestUse(1) trả NotReady chứ không tự trừ hoặc âm thầm clamp Start về 2.

Dừng phiên, sửa Start = 2 rồi chạy lượt mới. Mong đợi khởi tạo hợp lệ thành true, 2, 2, 1. Hai lần chạy có baseline khác nhau, phải lưu bằng chứng riêng.

Thử thêm Capacity = 0, Capacity = 1001 hoặc Start = -1 như các biến thể riêng. Từng biến thể phải bị InvalidConfig; không cần chạy tất cả trong cùng một host đang hoạt động.

### 8.3. R4: bảo vệ trước callback gọi ngược

Ở host thử riêng, thêm Boolean bProbeReentry, mặc định false trong bản bàn giao. Khi true, trong HandleBudgetChanged, **sau khi đọc snapshot**, nếu Version = 2 thì thử gọi TryUse(1) đúng một lần trên cùng UseBudget và ghi kết quả nested. Không gọi vô điều kiện ở mọi version.

Chạy với Capacity = 3, Start = 3:

1. Khởi tạo: 3, Revision 1, event count 1; probe chưa chạy.
2. Gọi RequestUse(1) ở đường ngoài.
3. Component chốt Remaining = 2, Revision = 2 rồi phát event.
4. Handler nhận event, lời gọi nested gặp bInNotification = true, trả Busy và vẫn 2.
5. Handler trả về, Component hạ guard; lời gọi ngoài trả Applied, RemainingAfter = 2.
6. Snapshot cuối true, 2, 3, 2 và event count = 2.

Đây là lỗi kết nối cố ý trên bản thử, không phải cách tích hợp bình thường. Gỡ nhánh probe hoặc đặt false sau khi ghi bằng chứng. Đừng sửa Component cho phép callback chi thêm một lượt chỉ để làm cả hai lệnh đều trả Applied.

Guard chỉ ngăn thay đổi trong quá trình thông báo đồng bộ. Nếu host tự gọi lại TryUse ở một thời điểm sau khi function đã trả về, đó là lệnh mới và vẫn có thể được chấp nhận; cần thiết kế chống gửi lặp riêng nếu sản phẩm yêu cầu.

### 8.4. R5: trình bày được dựng lại

Chạy một booth sạch Capacity = 3, Start = 3, tiêu thụ 1 để được Remaining = 2, Revision = 2 và event count = 2.

Sau đó:

1. Gọi GetSnapshot và ApplyBudgetSnapshot năm lần.
2. Không gọi RequestUse.
3. Mong đợi Remaining, Revision và event count vẫn giữ 2, 2, 2.
4. Unbind đúng handler của host, gọi RequestUse(1) một lần: Component vẫn còn 1, Revision 3 nhưng host không nhận event mới.
5. Bind lại đúng handler, đọc GetSnapshot rồi ApplyBudgetSnapshot.
6. Mong đợi UI hiển thị 1/3, không cần giả lập một lần tiêu thụ để “làm UI tỉnh lại”.

ObservedChangeEvents của host sau đoạn mất kết nối vẫn là 2 vì nó không nghe lần thay đổi thứ ba. Revision là dữ liệu của Component, còn bộ đếm sự kiện là bằng chứng ở listener; chúng không luôn bằng nhau trong mọi thiết kế kết nối.

Ca này không khuyến khích bỏ listener trong sản phẩm. Nó kiểm tra khả năng khôi phục phần nhìn mà không làm thay đổi luật.

## 9. Nghiệm thu và bàn giao bằng chứng

### 9.1. Điều kiện chấp nhận

| Mã | Điều kiện cần chứng minh |
|---|---|
| UD-01 | Hai lớp host đều chứa BPC_UseBudget, không phải bản chép logic riêng |
| UD-02 | Component không tham chiếu hai lớp host, mesh, light hoặc TextRender của chúng |
| UD-03 | Hai cấu hình 3/3 và 5/4 khởi tạo đúng, trạng thái riêng theo từng instance |
| UD-04 | Lượt R1 khớp từng dòng, gồm snapshot của cả host đang dùng và host đối chứng |
| UD-05 | Không có đường Set Remaining bên ngoài BPC_UseBudget |
| UD-06 | Initialize lặp không nạp lại lượt, không tăng Revision hay phát thay đổi |
| UD-07 | Đầu vào không hợp lệ không thay dữ liệu và có kết quả đúng kiểu |
| UD-08 | Callback gọi ngược bị Busy mà không trừ lượt lần hai trong cùng notification |
| UD-09 | Đọc snapshot và dựng lại UI không tiêu thụ lượt |
| UD-10 | Unbind/rebind có đúng Target và handler; snapshot khôi phục phần nhìn |
| UD-11 | Không có Event Tick dùng để đồng bộ ngân sách hoặc phần nhìn |
| UD-12 | Bản bàn giao phân biệt kết quả mong đợi, kết quả thực tế và phần chưa chạy |

Không lấy một ảnh hai tấm biển hiển thị 0 làm toàn bộ bằng chứng. Ảnh đó không cho biết bước dùng quá mức có bị từ chối hay một host đã sửa trực tiếp giá trị.

### 9.2. Mẫu dấu vết tối thiểu

Mỗi dòng cần chứa RunID, Step, HostID, Amount khi có, Result, Ready, Value, Capacity, Version và ObservedChangeEvents. Bật Print To Log cho bản thử hoặc ghi vào mảng dữ liệu nhỏ để xuất báo cáo; không chỉ dựa vào dòng màn hình có thể đã bị thay thế.

Ví dụ dưới đây là **dòng tham chiếu tự dựng**, chưa phải log Unreal:

```csv
RunID,Step,HostID,Amount,Result,Ready,Value,Capacity,Version,ObservedChangeEvents
R1,0,P01,,Initialized,true,3,3,1,1
R1,0,B01,,Initialized,true,4,5,1,1
R1,1,P01,1,Applied,true,2,3,2,2
R1,1,B01,,CONTROL,true,4,5,1,1
R1,4,P01,3,Insufficient,true,2,3,2,2
R1,8,P01,,AlreadyInitialized,true,0,3,3,3
```

Các dòng chỉ trích một phần của R1; không được chạy chúng như kịch bản bỏ qua bước 2, 3, 5, 6, 7. Khi kiểm thực tế, lưu bảng đầy đủ và ảnh graph của Target chứ không chỉ kết quả in.

Trang [Print String của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Development/PrintString) hiện là tài liệu API phiên bản mới hơn. Dùng nó để đối chiếu Print To Log/Print To Screen và kiểm lại pin trên phiên bản hiện hành. Print String trong bàn thử không thay cho một hệ thống telemetry phát hành hoặc kiểm chứng bản Shipping.

### 9.3. Phiếu bàn giao trung thực

```json
{
  "case": "UseDesk",
  "engineVersion": null,
  "language": "vi",
  "componentClass": "/Game/UseDesk/BPC_UseBudget",
  "hosts": [
    {"id": "P01", "blueprint": "/Game/UseDesk/BP_PostcardBooth", "capacity": 3, "start": 3},
    {"id": "B01", "blueprint": "/Game/UseDesk/BP_StoryBeacon", "capacity": 5, "start": 4}
  ],
  "expectedR1Final": {
    "P01": {"remaining": 0, "revision": 3, "changeEvents": 3},
    "B01": {"remaining": 0, "revision": 3, "changeEvents": 3}
  },
  "observedR1Final": null,
  "expectedIndependentRuns": {
    "R2": {"beforeInitResult": "NotReady", "final": {"ready": true, "value": 2, "capacity": 3, "version": 2, "observedChangeEvents": 2}},
    "R3": {"capacity": 2, "start": 3, "initResult": "InvalidConfig", "final": {"ready": false, "value": 0, "capacity": 0, "version": 0, "observedChangeEvents": 0}},
    "R4": {"outerResult": "Applied", "nestedResult": "Busy", "final": {"ready": true, "value": 2, "capacity": 3, "version": 2, "observedChangeEvents": 2}},
    "R5": {"final": {"ready": true, "value": 1, "capacity": 3, "version": 3, "observedChangeEvents": 2}, "display": "THẺ: 1/3"}
  },
  "observedIndependentRuns": {"R2": null, "R3": null, "R4": null, "R5": null},
  "runStatus": {
    "R1": "NOT RUN",
    "R2": "NOT RUN",
    "R3": "NOT RUN",
    "R4": "NOT RUN",
    "R5": "NOT RUN"
  },
  "runtimeClaim": "No Unreal execution is claimed by this reference document."
}
```

Các đường dẫn trong phiếu là package path của asset Blueprint, không phải literal tên generated class để đưa vào một API C++. R3 trong JSON chỉ ghi nhánh cấu hình sai ban đầu; lượt sửa Start = 2 là một phiên mới với dấu vết riêng, không ghi đè bằng chứng của nhánh sai.

Khi chạy thật, ghi engineVersion bằng bản đang dùng, thay từng giá trị observed bằng kết quả đo của đúng lượt và đổi riêng trạng thái đã kiểm. Giá trị null không phải kết quả 0 hoặc bằng chứng thất bại; nó cho biết chưa có kết quả thực tế. Không biến toàn bộ runStatus thành PASS sau khi mới thấy R1 đúng.

### 9.4. Cổng bàn giao đầu-cuối

Dùng bảng sau để nối bằng chứng ở mục 7–8 với đầu ra bàn giao; không coi một ảnh UI cuối lượt là đủ.

| Cổng | Given — đầu vào đã chốt | When — thao tác kiểm | Then — kết quả cần đối chiếu | Thực tế trong tài liệu |
|---|---|---|---|---|
| UD-G0 | Hai host có đúng asset và Component instance riêng, Config 3/3 và 5/4 | Đọc Target, baseline và IsHostSetupComplete trước R1 | Chỉ chạy khi cả hai sẵn sàng; thiếu ref hoặc readiness thì BLOCKED, không gọi TryUse | NOT RUN |
| UD-G1 | Phiên R1 sạch và bảng exec đầy đủ | Ghi cả P01 và B01 sau từng bước 0–8 | Khớp từng dòng 7.3; cuối mỗi host là Remaining 0, Capacity riêng, Revision 3, event count 3 | NOT RUN |
| UD-G2 | Host R2 chưa init, rồi mở ngân sách theo giao thức | Gửi yêu cầu trước và sau init | Trước: NotReady, không thay đổi; sau init rồi Use 1: true, 2, 3, 2 và event count 2 | NOT RUN |
| UD-G3 | Phiên R3 riêng với Config 2/3 | Initialize rồi RequestUse(1) | InvalidConfig rồi NotReady; snapshot false, 0, 0, 0 và event count 0; không clamp hoặc ghi Ready giả | NOT RUN |
| UD-G4 | Phiên R4 riêng, probe chỉ gọi ngược tại Version 2 | Gửi một RequestUse(1) ngoài | Nested Busy, ngoài Applied; Remaining 2, Revision 2 và chỉ hai event kể từ init | NOT RUN |
| UD-G5 | Phiên R5 đã dùng 1, rồi thử render, unbind và rebind đúng handler | Làm đủ sáu bước 8.4 và lấy snapshot cuối | UI 1/3, Revision 3 nhưng listener chỉ nghe hai event; không tiêu thụ để làm mới UI | NOT RUN |
| UD-G6 | Có bảng, graph Target và kết quả thực tế cho từng lượt | Đối chiếu hợp đồng, tắt probe và ghi quyết định bàn giao | FAIL nếu kết quả sai, BLOCKED nếu chưa dựng được baseline; chỉ PASS từng lượt có bằng chứng, giữ các lượt chưa chạy là NOT RUN | NOT RUN |

Nếu UD-G0 chưa đạt, dừng kịch bản thay vì thêm Delay hoặc dùng một Component tìm ngẫu nhiên. Nếu dữ liệu sai tại một cổng sau đó, giữ nguyên dấu vết và baseline của lượt lỗi, khoanh lại Target/đường Set; không điền bảng expected vào observed để hợp thức hóa kết quả. Gỡ nhánh chẩn đoán R4 trước bàn giao tích hợp và ghi riêng bước kiểm tra ấy.

### 9.5. Vì sao các quyết định này giữ khả năng dùng lại?

1. **ActorComponent chỉ giữ luật:** không có transform hoặc phần nhìn nên nó không phụ thuộc host là quầy hay đèn. Phần trình bày được thay mà không sửa phép kiểm Amount.
2. **Cấu hình được chốt khi init:** dữ liệu thử có mốc rõ ràng; thay Details giữa lượt không âm thầm đổi sức chứa đang hoạt động.
3. **Lệnh có kết quả, sự kiện có snapshot:** caller biết yêu cầu có được chấp nhận, listener biết trạng thái đã chốt. Hai trách nhiệm không bị lẫn thành “nghe event rồi tự trừ”.
4. **Host sở hữu kết nối:** chính host biết TextRender và light nào của mình. Component không cần danh sách cast hoặc một tìm kiếm toàn Level.
5. **Snapshot đọc độc lập:** mất kết nối giao diện không buộc trò chơi tạo thêm thay đổi giả để lấy trạng thái hiện tại.
6. **Đối chứng theo instance:** sửa một quầy phải để beacon nguyên vẹn, kiểm tra được rằng cùng lớp không đồng nghĩa cùng biến runtime.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc hệ quả cần kiểm tra | Cách sửa và điểm đối chiếu |
|---|---|---|
| Thêm host mới phải sửa nhiều Cast trong Component | Luật bị gắn với những lớp chủ cụ thể; khả năng dùng lại chỉ là hình thức | Bỏ truy cập phần nhìn khỏi Component; host nhận snapshot rồi tự phản hồi |
| P01 dùng một lượt, B01 cũng giảm | Hai đường gọi có thể trỏ cùng Component hoặc cùng biến chứa trạng thái | Ghi Target và HostID, lấy UseBudget trực tiếp của từng host, so snapshot đối chứng |
| UI đúng nhưng Remaining có hai bản | Host vừa nghe event vừa tự giữ và trừ một số lượt khác; hai nguồn sự thật sẽ lệch | Xóa đường ghi ở host, chỉ render snapshot từ Component |
| ConfigStart vượt Capacity vẫn sẵn sàng | Graph clamp âm thầm hoặc nhánh false rơi vào đường Set; dữ liệu sai bị che | Trả InvalidConfig trước mọi Set; kiểm Ready false và event count 0 |
| Gọi Initialize khi hết lượt lại đầy | Init có tác dụng Reset; caller có thể dùng nó để vượt luật | Kiểm bInitialized trước chốt dữ liệu; AlreadyInitialized phải giữ nguyên snapshot |
| TryUse(0) vẫn báo thành công | Điều kiện Amount sai hoặc host phát hiệu ứng chỉ vì có exec tới | Đòi Amount > 0, host chỉ phản hồi thành công với Applied |
| Yêu cầu 3 khi còn 2 bị trừ thành 0 | Đang thực hiện “nhận tối đa có thể” khác hợp đồng “đủ toàn bộ mới nhận” | Từ chối Insufficient và giữ 2; muốn hỗ trợ một phần phải thiết kế kết quả khác |
| Getter làm số lượt giảm | Một Pure function đang có Set hoặc gọi lệnh thay đổi; số lần đọc UI ảnh hưởng gameplay | Đưa lệnh vào TryUse có exec, GetSnapshot chỉ nối Get tới Return |
| UI không có trạng thái ban đầu | Bind sau khi init hoặc tưởng dispatcher phát lại dữ liệu lịch sử | Bind trước init, luôn có GetSnapshot để dựng phần nhìn |
| Handler chỉ cập nhật được một host | Target bind sai, dùng reference dùng chung hoặc tên Component để đoán | Đọc Target từng Bind/Unbind, chọn Component instance thuộc chính host |
| Render UI gọi lại RequestUse | Callback quay về lệnh, gây tái nhập hoặc tiêu thụ lặp | Handler chỉ render; dùng R4 để kiểm Busy, gỡ graph chẩn đoán sau thử |
| Hai lần ApplySnapshot làm hai lần phát thẻ | Hiệu ứng nghiệp vụ nằm nhầm trong render, nên refresh cũng tạo kết quả | Đặt phản hồi sử dụng trên nhánh Applied của RequestUse, không trong ApplySnapshot |
| Unbind một màn hình làm listener khác im | Dùng Unbind All vượt quyền sở hữu kết nối | Unbind đúng event và Target mình đã đăng ký; kiểm lại các listener còn lại |
| Chuyển host thành Actor con của nhau để lấy ngân sách | Gắn quan hệ kế thừa hoặc attachment vào một khả năng không cần nó | Thêm cùng lớp BPC vào mỗi host, giữ instance riêng; chỉ kế thừa khi quan hệ miền phù hợp |
| Có Component rồi mà NotReady | Chưa mở ngân sách theo giao thức, hoặc init lỗi | Kiểm InitResult, Config và snapshot; không bypass bằng cách Set bInitialized ở host |
| Sửa Config trong lúc chơi nhưng snapshot không đổi | ActiveCapacity/Remaining đã được chốt, không hỗ trợ hot reconfigure | Dừng phiên, đổi baseline và chạy lại; nếu sản phẩm cần đổi sống, thiết kế API riêng |
| Print màn hình biến mất nên nghĩ event không chạy | Thời lượng, key hoặc focus làm mất bằng chứng quan sát | Ghi log hoặc trace có RunID/Step; không đổi luật để chữa vấn đề hiển thị |
| Một yêu cầu mạng gửi hai lần bị trừ hai lượt | Bài chưa có định danh giao dịch và chống gửi lặp | Không tuyên bố idempotence cho TryUse; tách yêu cầu mới cho máy chủ/transaction nếu cần |

Đừng bắt đầu bằng việc thêm Delay vào chỗ chưa hiểu. Chốt dữ liệu và Target, đọc InitResult rồi theo luồng exec của một lệnh cụ thể sẽ giúp khoanh vấn đề tốt hơn một khoảng chờ phỏng đoán.

## 11. Bài thực hành

### Bài 1: tính từ hợp đồng, không nhìn host

Một Component mới có ConfigCapacity = 6, ConfigStart = 4. Listener đúng đã bind trước init. Thực hiện theo thứ tự:

```text
InitializeBudget
TryUse(2)
TryUse(3)
TryUse(-1)
TryUse(2)
InitializeBudget
```

Lập bảng Result, Remaining, ActiveCapacity, Revision và số sự kiện thay đổi sau từng bước. Không cộng một lần refresh UI thành sự kiện ngân sách.

### Bài 2: thêm host thứ ba không sửa luật

Tạo đặc tả cho BP_StampPedestal có Capacity = 2, Start = 1. Nó hiển thị “CÓ THỂ ĐÓNG DẤU” khi Ready và Value > 0; ngược lại hiển thị rõ CHƯA SẴN SÀNG hoặc HẾT LƯỢT.

Nêu các Component, cách bind, đường RequestUse và ba phép kiểm đủ để chứng minh host mới sử dụng cùng luật. Không thêm Cast to BP_StampPedestal vào BPC_UseBudget, không sao chép TryUse sang host.

### Bài 3: phân loại phụ thuộc

Một bản BPC_UseBudget hiện chứa:

1. Kiểm ConfigStart <= ConfigCapacity.
2. Cast GetOwner thành BP_PostcardBooth rồi SetText.
3. Trừ Remaining sau khi kiểm Amount hợp lệ.
4. Gọi OnBudgetChanged với bốn giá trị snapshot.
5. Tìm PointLight tên StoryLight trong owner.
6. GetSnapshot chỉ trả bốn giá trị đang hoạt động.

Chọn phần giữ lại trong Component, phần chuyển sang host và giải thích phạm vi ảnh hưởng khi đổi tên phần nhìn.

### Bài 4: tìm lỗi bằng đối chứng

Hai host A và B khởi tạo từ cùng lớp Component, A là 3/3, B là 5/4. Sau A.RequestUse(1), snapshot ghi được là:

```text
A: true, 2, 3, 2
B: true, 4, 5, 1
UI A: "THẺ: 2/3"
UI B: "CHUYỆN: 2/3"
```

Luật của B đã sai chưa? Đề xuất hai kiểm tra có thể phân biệt lỗi state với lỗi wiring trình bày. Không sửa Config của B thành 3 để làm UI “khớp”.

### Bài 5: listener tới muộn

Một Component đã khởi tạo 5/4 và dùng thành công 2 lượt. Sau đó một bảng hiển thị mới bind vào OnBudgetChanged, nhưng chưa có lệnh nào tiếp theo.

Nêu snapshot cần hiện, cách lấy nó và điều không được làm để lấy dữ liệu. Nếu người học đề xuất tự gọi TryUse(0) để đánh thức UI, hãy chỉ ra kết quả theo hợp đồng và vì sao đề xuất không giải quyết đúng trách nhiệm.

### Bài 6: đánh giá yêu cầu mở rộng

Nhóm muốn dùng cùng BPC cho một quầy online, nơi request có thể được gửi lại sau mất kết nối. Họ nói: “Initialize đã idempotent nên TryUse cũng an toàn khi gọi lặp.”

Nêu phần nào đúng trong nhận xét, phần nào sai, và hai loại dữ liệu hoặc quy tắc còn thiếu trước khi có thể tuyên bố chống gửi lặp. Không cần triển khai giao thức mạng trong bài này.

## 12. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án và lý do cho Bài 1–6</summary>

**Bài 1.** Bảng tham chiếu:

| Bước | Result | Remaining | Capacity | Revision | Sự kiện |
|---|---|---:|---:|---:|---:|
| Init | Initialized | 4 | 6 | 1 | 1 |
| Use 2 | Applied | 2 | 6 | 2 | 2 |
| Use 3 | Insufficient | 2 | 6 | 2 | 2 |
| Use -1 | InvalidAmount | 2 | 6 | 2 | 2 |
| Use 2 | Applied | 0 | 6 | 3 | 3 |
| Init lặp | AlreadyInitialized | 0 | 6 | 3 | 3 |

Yêu cầu 3 không nhận một phần và yêu cầu âm bị từ chối trước phép trừ. Hai lần thành công làm Revision tăng hai lần. Initialize lặp không phải Reset.

**Bài 2.** Host cần Root/phần nhìn tùy chọn, TextRender và một instance BPC_UseBudget. Cấu hình Component là 2/1. Bind handler đúng instance trước init; handler và GetSnapshot chỉ cập nhật thông điệp. RequestUse(1) chỉ gọi TryUse và phản hồi thành công ở Applied. Ba kiểm tra tốt: khởi tạo hiện 1/2; lần dùng thứ nhất về 0/2 rồi lần hai Insufficient; một booth đối chứng không đổi khi pedestal được dùng. Thêm host không buộc Component biết BP_StampPedestal.

**Bài 3.** Giữ 1, 3, 4, 6 vì chúng mô tả luật và giao tiếp dữ liệu độc lập host. Chuyển 2 và 5 sang host vì chúng biết lớp chủ, text và light cụ thể. Đổi tên BudgetLabel hoặc StoryLight chỉ nên ảnh hưởng adapter/phần nhìn của host tương ứng, không làm graph ngân sách dùng chung mất compile.

**Bài 4.** Snapshot B vẫn true, 4, 5, 1 nên chưa có bằng chứng luật của B bị đổi. UI B lại hiển thị snapshot của A. Kiểm Target/đường dây vào ApplyBudgetSnapshot của B và event handler nào đã bind vào Component A. Sau đó gọi GetSnapshot trực tiếp từ UseBudget của B, render riêng snapshot ấy và so lại. Nếu dữ liệu B đúng nhưng phần nhìn sai, không sửa cấu hình để che wiring.

**Bài 5.** Snapshot hiện tại là Ready true, Value 2, Capacity 5, Version 2. Listener mới bind không tự có event cũ; đọc GetSnapshot một lần rồi ApplyBudgetSnapshot. Không tiêu thụ hoặc reset để gây một thông báo giả. TryUse(0) trả InvalidAmount và không phát event, nên vừa sai mục đích vừa không đạt điều mong muốn.

**Bài 6.** Initialize lặp khi đã khởi tạo không nạp lại lượt là idempotence của **một thao tác cụ thể**. TryUse(1) hai lần liên tiếp khi còn đủ sẽ trừ hai lượt, đúng thiết kế hiện tại. Một hệ thống chống gửi lặp cần định danh ổn định của yêu cầu/quyền sử dụng, nơi giữ kết quả đã xử lý và quy tắc xác nhận/ghi thay đổi có tính nhất quán ở phía có thẩm quyền. Chi tiết quyền, vòng đời request và lỗi đồng thời phải được đặc tả trước; thêm một Boolean “đã bấm” ở UI không đủ.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao một ActorComponent không có transform vẫn có thể hữu ích cho hai Actor có hình dáng khác nhau?
2. ConfigCapacity và ActiveCapacity khác nhau ở thời điểm nào, và TryUse phải dùng giá trị nào?
3. Vì sao GetSnapshot không được tự Initialize hoặc trừ lượt?
4. Nếu bind sau khi InitializeBudget hoàn tất, thiếu điều gì để phần nhìn hiện trạng thái đầu?
5. OnBudgetChanged có bắt buộc phải có listener thì phép trừ mới hợp lệ không?
6. bInNotification bảo vệ loại tái nhập nào, và không thay thế điều gì?
7. Vì sao ObservedChangeEvents của một listener có thể nhỏ hơn Revision sau một giai đoạn unbind?
8. Khi một yêu cầu bị Insufficient, host nên phát phản hồi thành công hay chỉ lý do từ chối?

<details>
<summary>Đáp án gợi ý cho 8 câu tự kiểm tra</summary>

1. Component giữ quy tắc dữ liệu, không giữ hình học. Hai host dùng cùng API nhưng tự nhận snapshot để đổi text, light hoặc phần nhìn riêng; khả năng tái sử dụng nằm ở hợp đồng không phụ thuộc hình dáng.
2. Config là đầu vào trước lượt; ActiveCapacity là bản đã chốt khi init thành công. TryUse so với Remaining đang hoạt động và không tự nạp lại Config, nhờ vậy một phiên có baseline ổn định.
3. Getter có thể được gọi khi UI cần đọc hoặc được đánh giá nhiều chỗ. Nếu nó cập nhật trạng thái, số lần render sẽ quyết định gameplay và không còn là truy vấn thuần.
4. Cần GetSnapshot rồi ApplyBudgetSnapshot. Sự kiện báo một thay đổi tại lúc phát, không tự phát lại lịch sử cho kết nối tới muộn.
5. Không. Component kiểm và chốt dữ liệu trước khi thông báo. Thiếu listener làm mất phản hồi nhìn thấy, không biến một phép trừ hợp lệ thành giao dịch bị hủy.
6. Nó từ chối các lệnh thay đổi gọi ngược trong callback đồng bộ của cùng notification. Nó không phải khóa đa luồng, cơ chế máy chủ xác thực hoặc chống request lặp ở thời điểm khác.
7. Listener đã bỏ lỡ một thay đổi khi không còn bind, trong khi Revision vẫn tăng tại Component. Đọc snapshot khôi phục nội dung hiện tại, không làm bộ đếm event ở listener tự nhận phần lịch sử đã mất.
8. Chỉ báo từ chối theo kết quả. Phản hồi sử dụng thành công thuộc nhánh Applied; nối nó vào mọi exec từ RequestUse khiến cả yêu cầu bị từ chối cũng có tác dụng trình bày sai.

</details>

## 14. Checklist nghiệm thu Component dùng lại

- [ ] Đọc đúng lớp cha ActorComponent của BPC_UseBudget, không thêm transform chỉ để tiện tìm trong cây.
- [ ] Tìm và kiểm cả hai host, xác nhận chúng chứa hai instance riêng của cùng lớp Component.
- [ ] Ghi ConfigCapacity và ConfigStart của từng host trước khi PIE.
- [ ] Giữ bInitialized, Remaining, ActiveCapacity, Revision và guard chỉ ghi bên trong Component.
- [ ] Kiểm InitializeBudget từ chối cấu hình sai trước mọi Set và không reset khi gọi lặp.
- [ ] Kiểm TryUse theo thứ tự guard, Ready, Amount rồi số lượt còn lại.
- [ ] Kiểm GetSnapshot không có tác dụng phụ và trả dữ liệu active, không trả Config thay Remaining.
- [ ] Bind handler đúng Target trước init; có đường GetSnapshot để dựng lại phần nhìn.
- [ ] Giữ ApplyBudgetSnapshot chỉ trình bày; không gọi RequestUse hoặc phát kết quả nghiệp vụ trong render.
- [ ] Ghi snapshot của cả host được dùng lẫn host đối chứng sau mỗi bước R1.
- [ ] Thử NotReady, InvalidConfig, InvalidAmount, Insufficient và AlreadyInitialized trên baseline đúng.
- [ ] Thử Busy trong bản probe riêng, sau đó gỡ hoặc tắt nhánh gọi ngược.
- [ ] Unbind đúng handler/Target mình sở hữu, không dọn toàn bộ listener vô điều kiện.
- [ ] Ghi riêng phần mong đợi, phần đã chạy và NOT RUN; chưa chạy Unreal thì không ghi PASS.
- [ ] Không hứa Component hiện tại đã hỗ trợ replication, lưu game, tạo động hoặc chống gửi lặp.

## 15. Hướng mở rộng sau khi bàn thử đúng

Một Component dùng lại tốt thường có ít kiến thức về môi trường hơn host của nó. Điều đó không có nghĩa nó phải cố dùng được ở mọi nơi ngay từ đầu.

Nếu cần nạp thêm lượt, hãy thêm một lệnh có hợp đồng riêng: ai được gọi, giới hạn bao nhiêu, phát event lúc nào, xử lý trùng ra sao. Đừng tận dụng InitializeBudget để vừa init vừa reset vừa refill theo ngữ cảnh caller đoán.

Nếu cần chủ thể ngoài gọi nhiều host qua một kiểu chung, hãy cân nhắc một Blueprint Interface ở lớp host. Interface diễn đạt khả năng nhận yêu cầu; Component tiếp tục giữ luật. Không dùng interface chỉ để che một Get All Actors of Class trỏ nhầm instance.

Nếu cần UI dựng lại nhiều lần, tách listener của UI với host và ghi rõ ai bind/unbind. Snapshot vẫn là điểm đọc hiện trạng; đừng lưu một bản ngân sách authoritative mới trong widget.

Nếu cần multiplayer, xác định phía nào quyết định số lượt và cách replication/phản hồi trước khi sao chép graph sang client. Không suy ra quyền mạng từ việc một function có Public hoặc BlueprintCallable.

Với UseDesk, tiêu chí dừng hợp lý là hai host khác nhau dùng cùng một luật, các ca bị từ chối không đổi dữ liệu, phần nhìn được dựng lại không thay gameplay và bản bàn giao chỉ nói những gì đã được kiểm chứng. Đó là nền tảng để thêm hành vi có kiểm soát thay vì thêm một Component “dùng chung” nhưng phải biết mọi Actor trong dự án.

## Tài liệu tham khảo

- [Components — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6): các nhóm Component và vai trò hành vi không gian/phi không gian.
- [Blueprint Variables — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): kiểu dữ liệu, cấu hình và phạm vi chỉnh biến trong Blueprint.
- [Functions — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): input/output, quyền truy cập và Pure/Impure.
- [Event Dispatchers — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6): định nghĩa và truyền dữ liệu qua dispatcher.
- [Creating Dispatcher Events — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-dispatcher-events-in-unreal-engine?application_version=5.6): tạo handler đúng signature và kết nối delegate pin.
- [Binding and Unbinding Events — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6): đăng ký và gỡ đúng kết nối sự kiện.
- [Blueprint Best Practices — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): tái sử dụng hành vi và cập nhật theo sự kiện.
- [Point Lights — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/point-lights-in-unreal-engine?application_version=5.6): Mobility và các thuộc tính của light dùng trong host minh họa.
- [Set Text — Epic Blueprint API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText): Target Text Render Component; trang được phục vụ ở phiên bản API mới hơn, cần đối chiếu bản đang dùng.
- [Print String — Epic Blueprint API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Development/PrintString): ghi bằng chứng của bàn thử; trang API hiện hành không phải cam kết về log bản Shipping.
