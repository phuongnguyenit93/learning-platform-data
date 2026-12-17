# Kiểm tra tính hợp lệ của đối tượng trước khi xử lý sự kiện đến muộn

> **Trọng tâm bài học:** Kiểm tra cả khả năng truy cập đối tượng và quyền áp dụng của kết quả đến muộn trên đúng phiên, lựa chọn và yêu cầu. **Nguyên tắc cốt lõi:** Chụp context trước khi chờ, đi qua cổng exec trước mọi getter và đóng quyền nhận trước cleanup; một reference còn valid không tự chứng minh kết quả còn liên quan.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt reference khác `None`, kiểm tra `Is Valid` và điều kiện sử dụng của tính năng.
2. Đặt kiểm tra trên đường exec trước mọi getter hoặc lời gọi cần truy cập đối tượng.
3. Chụp context gồm phiên mở, lượt chọn, số yêu cầu và đúng instance trước khi lên lịch công việc.
4. Từ chối kết quả cũ mà không xóa trạng thái chờ hoặc dữ liệu của yêu cầu mới.
5. Kết hợp đóng cổng nhận, hủy công việc do mình sở hữu và tháo đúng binding.
6. Tạo phép thử có thứ tự xác định cho kết quả cũ, kết quả lặp, nguồn đã đổi và nguồn đã kết thúc.

## 1. Bối cảnh và điều kiện thực hành

Một bảng thông tin trong khu trưng bày đang chờ kết quả của thẻ A. Người dùng chuyển sang B trước khi A trả lời. A vẫn tồn tại, đúng lớp và đọc được dữ liệu, nhưng kết quả của A không còn quyền thay đổi bảng. Nếu chỉ thêm `Is Valid` rồi cập nhật giao diện, chương trình có thể hết lỗi truy cập đối tượng mà vẫn hiển thị sai.

Bài này xây bàn thử **LateDesk** để tách ba câu hỏi: đối tượng còn dùng được không, kết quả thuộc yêu cầu nào và yêu cầu đó còn được phép áp dụng không. Các bảng số liệu dưới đây là kết quả suy ra từ hợp đồng của fixture, **không phải nhật ký đã chạy Unreal Engine**. Người học cần dựng Blueprint, chạy từng ca và bổ sung bằng chứng thật trước khi đánh dấu đạt.

Bàn thử dùng Unreal Engine 5.6, một World, Blueprint trên game thread và một người dùng; không có mạng hoặc worker thread. Cần biết tạo Actor Blueprint, biến, function có tham số và Branch.

Các tài liệu khái niệm ở cuối bài cố định phiên bản 5.6. Trang node `Is Valid` và `Print String` hiện phục vụ tài liệu 5.9. Dùng chúng để kiểm tra ý nghĩa tham số, rồi đối chiếu node thực tế trong bản engine đang dùng; không coi ảnh hoặc pin của phiên bản khác là bảo đảm giao diện 5.6 giống hệt.

Fixture có ba loại Actor:

- `BP_LateCard`: giữ bản ghi của một thẻ trưng bày.
- `BP_LateDesk`: sở hữu lựa chọn hiện tại và quyết định có áp dụng receipt không.
- `BP_LateDriver`: gọi các bước thử theo đúng thứ tự và giữ bản sao receipt.

Receipt là gói phản hồi. Ca chính giữ nó trong biến Driver rồi giao sau khi trạng thái đổi: **mô phỏng thứ tự đến muộn**, không phải tác vụ nền đã chạy.

Dùng Scene Root mặc định, biến và Output Log; không cần tải asset. Chỉ thêm giao diện sau khi state đúng, không dùng màu mesh làm nguồn sự thật.

## 2. Bốn lớp kiểm tra không thay thế nhau

### 2.1. Khả năng truy cập và danh tính

Theo tài liệu Epic, `Is Valid` kiểm object không null và không pending kill. Nó không biết người dùng còn chọn object hoặc dữ liệu có mới không. So reference khác None cũng không thay toàn bộ kiểm tra usable. Không tự kiểm cờ nội bộ hoặc buộc garbage collection. [Is Valid](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid).

Hai Actor có thể cùng class, CardId và Value nhưng là hai instance. Bài so bằng object reference để kiểm đúng nguồn; mã nội dung và Actor Label không thay identity.

### 2.2. Context và quyền dùng dữ liệu

Giữ cùng A không có nghĩa mọi yêu cầu đọc A là một. LateDesk tách:

| Số | Tăng khi nào | Phân biệt |
|---|---|---|
| `OpenEpoch` | Mỗi lần mở phiên mới | Lần mở bảng |
| `SelectionVersion` | Mỗi lần chọn, kể cả chọn lại A | Ý định lựa chọn |
| `RequestSerial` | Mỗi BeginRead thành công | Yêu cầu đang chờ |

Các số chỉ có nghĩa trong một Desk của một World, không là ID toàn cục hay giao thức mạng. Bài không bảo đảm exactly-once qua sự cố.

Context đúng vẫn chưa đủ: nguồn có thể đổi Value hoặc quyền đọc. Hợp đồng chỉ nhận **revision hiện tại**; giá trị 40 đã lỗi thời khi thẻ đổi sang 55 phải bị loại. Màn hình lịch sử có thể dùng chính sách khác, nhưng cần contract/nhãn riêng, không âm thầm bỏ kiểm revision.

## 3. Đường exec phải bảo vệ đúng lời gọi

Epic phân biệt pure function được đánh giá khi đầu ra dữ liệu được cần với impure function cần đường exec. Một dây dữ liệu không tự tạo quan hệ “đã đi qua Branch trước”. Bài dùng function đọc nguồn **không đánh dấu Pure** để thấy rõ thời điểm lấy snapshot. [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6).

### 3.1. Graph dễ gây hiểu lầm

Không dựng điều kiện bảo vệ như sau:

```text
Branch Condition =
    IsValid(SourceRef) AND SourceRef.GetValue() > 0
```

`GetValue` vẫn là một đầu vào cần tính để cấp dữ liệu cho điều kiện. Đừng dựa vào kỳ vọng Boolean AND sẽ chặn mọi getter phía còn lại như một chuỗi câu lệnh có short-circuit. Không cần cố chạy graph lỗi này trên dữ liệu thật để chứng minh nguy cơ.

Tương tự, nối getter từ `ActiveSource` vào `Print String` ở nhánh từ chối có thể làm chính đoạn log gây `Accessed None`.

### 3.2. Graph được dùng trong fixture

```text
Exec vào
  → Branch: các điều kiện scalar của Desk còn đúng?
      False → ghi lý do từ scalar, Return
      True  → so đúng reference nguồn, không đọc member của nguồn
                → Is Valid với nhánh exec
                    Is Not Valid → ghi InvalidSource, Return
                    Is Valid     → gọi Source.GetLiveSnapshot
                                     → lưu output vào local
                                     → Branch theo snapshot local
```

Trong phiên bản có node pure `Is Valid`, đưa kết quả Boolean của **chỉ phép kiểm đó** vào một Branch; getter nguồn chỉ nằm sau exec True. Có thể dùng node Is Valid có nhánh exec nếu menu phiên bản cung cấp. Điểm bắt buộc là đường gọi getter, không phải hình thức node.

`Validated Get` là tiện ích đọc một biến reference có cổng hợp lệ, không tự thêm kiểm tra phiên, request hay quyền sử dụng. Đổi node không thay hợp đồng.

### 3.3. Kiểm lại tại điểm dùng

Sau latent action, timer hoặc phản hồi khác, kiểm lại validity lẫn context. Boolean `WasValid` từ trước Delay không cấp quyền mãi.

Core từ validity tới GetLiveSnapshot/commit là function đồng bộ, không latent hay callback ra ngoài. Nếu thêm chúng, phải xử lý đổi context/tái nhập, không giữ nguyên chứng minh của fixture.

## 4. Sản phẩm mẫu: dữ liệu và hợp đồng LateDesk

Tạo một folder riêng `/Game/LateDesk`. Các tên ở đây là quy ước của fixture, không phải tên hệ thống bắt buộc của engine.

### 4.1. Các asset và thứ tự tạo

1. Tạo Enum `E_LateReceiveResult`.
2. Tạo Struct `ST_LateCardState`, chỉ chứa scalar.
3. Tạo Actor Blueprint `BP_LateCard`.
4. Tạo Struct `ST_LateReceipt`, có reference kiểu `BP_LateCard Object Reference`.
5. Tạo Struct `ST_LateDeskReport`, chỉ chứa dữ liệu để xem kết quả.
6. Tạo Actor Blueprint `BP_LateDesk` và `BP_LateDriver`.
7. Tạo map `L_LateDeskLab`.

Khi đổi chữ ký struct hoặc function, Compile các Blueprint sử dụng trước khi đọc lỗi tiếp theo. Make/Break Struct giúp thấy các trường của receipt; việc chụp scalar thành bản ghi được thiết kế ở đây không làm bản sao Actor. [Struct Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6).

### 4.2. Enum kết quả nhận

Các giá trị của `E_LateReceiveResult`:

```text
Unknown
Applied
Closed
SessionMismatch
SelectionMismatch
NoPending
RequestMismatch
SourceMismatch
InvalidSource
ReceiptMismatch
SourceUnavailable
SourceChanged
PayloadMismatch
```

`Unknown` chỉ là mặc định khi chưa có receipt. Không dùng nó làm kết quả thành công ngầm khi quên nối nhánh.

### 4.3. Snapshot nguồn

`ST_LateCardState`:

| Trường | Kiểu | Nghĩa |
|---|---|---|
| `bUsable` | Boolean | Nguồn đã khởi tạo, được phép đọc và chưa vào bước kết thúc |
| `CardId` | Name | Mã nội dung của fixture |
| `Revision` | Integer | Phiên bản dữ liệu/quyền đọc của nguồn |
| `Value` | Integer | Giá trị trưng bày, từ 0 đến 1000 |

`bUsable=false` là phản hồi có nghĩa. Caller không dùng những trường còn lại để cập nhật bảng trong trường hợp này.

### 4.4. Receipt phải chụp context trước khi chờ

`ST_LateReceipt`:

| Trường | Kiểu | Giá trị được lấy từ đâu |
|---|---|---|
| `SourceRef` | BP_LateCard Object Reference | Đúng instance đã chọn |
| `OpenEpoch` | Integer | Epoch của Desk lúc bắt đầu yêu cầu |
| `SelectionVersion` | Integer | Lượt chọn lúc bắt đầu yêu cầu |
| `RequestSerial` | Integer | Serial vừa cấp cho yêu cầu |
| `CardId` | Name | Snapshot tại lúc bắt đầu |
| `SourceRevision` | Integer | Revision của snapshot |
| `Value` | Integer | Giá trị của snapshot |

Đặt tham số receipt là dữ liệu giá trị, không bật Pass-by-Reference để bên nhận sửa trực tiếp bản đang giữ ở Driver. Dù copy struct, trường object reference vẫn trỏ cùng Actor. Việc sửa scalar `Value` của bản copy không sửa `Value` trong Actor; gọi function trên `SourceRef` lại có thể sửa chính Actor đó.

Trong core, `BeginRead` tạo sẵn receipt từ một snapshot. Driver giữ receipt, đổi trạng thái rồi giao lại. Khi thay bằng tác vụ thật, phải mang context đã chụp qua tác vụ. Không dựng lại epoch/serial bằng cách đọc giá trị hiện tại của Desk khi callback chạy, vì như vậy kết quả cũ sẽ được khoác context mới.

### 4.5. Report không cần dereference nguồn

`ST_LateDeskReport` chứa:

- `bOpen`, `bPending`, `bHasVisible`;
- `OpenEpoch`, `SelectionVersion`, `NextRequestSerial`, `PendingSerial`;
- `VisibleCardId`, `VisibleValue`;
- `ReceivedCount`, `AppliedCount`, `DroppedCount`;
- `AcceptanceReadCount`;
- `LastResult`.

Report không cần lấy Actor Label từ nguồn đã chết. Muốn biết receipt nào bị loại, in các scalar có sẵn trong receipt cùng lý do, không gọi getter của một object vừa bị từ chối.

## 5. Blueprint nguồn: dữ liệu còn sống chưa chắc còn được dùng

### 5.1. Biến của BP_LateCard

| Biến | Mặc định | Ai được ghi |
|---|---:|---|
| `bInitialized` | false | `InitializeFixture`, một lần |
| `CardId` | None | `InitializeFixture` |
| `Value` | 0 | Khởi tạo hoặc `TrySetValue` |
| `Revision` | 0 | Khởi tạo, đổi Value hoặc quyền đọc |
| `bAvailable` | false | Khởi tạo hoặc `TrySetAvailable` |
| `bEnding` | false | Event EndPlay |

Để biến runtime private trong Blueprint của nguồn. Không cho Driver Set trực tiếp `Revision` rồi nhận đó là test bình thường. Driver gọi API đã định nghĩa. Dữ liệu đề bài A/B được truyền rõ ràng, không suy từ tên instance.

### 5.2. InitializeFixture

Function impure, input `InCardId: Name`, `InValue: Integer`; output `bAccepted: Boolean`.

```text
bAccepted = false
Nếu bInitialized hoặc bEnding: Return
Nếu InCardId == None: Return
Nếu InValue < 0: Return
Nếu InValue > 1000: Return

CardId = InCardId
Value = InValue
Revision = 1
bAvailable = true
bInitialized = true
bAccepted = true
Return
```

Dùng chuỗi Branch cho các điều kiện có thứ tự. Các phép so scalar nội bộ có thể kết hợp khi không truy cập object khác, nhưng trong bài nên giữ graph dễ lần theo.

Không ghi lại dữ liệu trong `BeginPlay` sau lời gọi khởi tạo từ Driver. Driver không dựa vào Actor nào được BeginPlay trước. Actor nguồn bắt đầu bằng dữ liệu mặc định, và chỉ được dùng sau khi `InitializeFixture` trả true.

### 5.3. GetLiveSnapshot

Function impure, không input, output `State: ST_LateCardState`.

```text
State = bản mặc định với bUsable=false
Nếu chưa bInitialized: Return State
Nếu bEnding: Return State
Nếu không bAvailable: Return State

State.bUsable = true
State.CardId = CardId
State.Revision = Revision
State.Value = Value
Return State
```

Function này không broadcast, không gọi Desk, không có latent action và không đổi dữ liệu của nguồn. Giữ nó impure trong fixture để dễ kiểm đường exec và dễ đếm lần đọc tại phía Desk. Không biến getter thành nơi “sửa cho dữ liệu hợp lệ”.

### 5.4. TrySetValue và TrySetAvailable

`TrySetValue(NewValue)` trả `bAccepted`, `bChanged`:

1. Mặc định cả hai false.
2. Từ chối nếu chưa khởi tạo hoặc đang kết thúc.
3. Từ chối nếu NewValue ngoài 0..1000.
4. Nếu NewValue bằng Value, trả accepted=true, changed=false.
5. Nếu Revision đã bằng `1000000`, từ chối thay đổi.
6. Ngược lại gán Value, tăng Revision một, trả cả hai true.

`TrySetAvailable(NewAvailable)` dùng cùng nguyên tắc, không kiểm phạm vi số. Mỗi lần quyền đọc thực sự đổi thì tăng Revision. Nhờ vậy, thẻ tắt rồi bật lại không tự làm receipt của đời dữ liệu cũ trở thành mới.

Giới hạn một triệu là hợp đồng hữu hạn của fixture, không phải giới hạn của Integer trong Unreal. Không cho phép số quay vòng để trùng token cũ. Khi đạt giới hạn, đánh dấu cần khởi tạo lại fixture trong World mới; đừng tự Set Revision về 1 giữa lúc còn thông báo cũ.

### 5.5. EndPlay là điểm đóng quyền của tính năng

Event EndPlay của Card:

```text
bEnding = true
bAvailable = false
gọi parent nếu Blueprint có triển khai kế thừa cần gọi
```

Không tự gọi Event EndPlay để giả vờ Actor đã bị hủy. Ca thử dùng `Destroy Actor`, kết thúc PIE hoặc đường kết thúc thật của engine.

Tài liệu lifecycle cho thấy EndPlay có thể xuất hiện qua nhiều đường, không chỉ lệnh Destroy; việc trả bộ nhớ lại thuộc bước khác. Vì vậy bài đóng quyền đọc theo trạng thái tính năng, không suy từ một thời điểm garbage collection hoặc reset mặc định sau khi streaming. [Actor Lifecycle](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6).

## 6. Blueprint Desk: một nơi quyết định quyền áp dụng

### 6.1. Trạng thái và quyền ghi

Desk có các biến sau, runtime không Instance Editable:

| Nhóm | Biến |
|---|---|
| Đời sống | `bInitialized=false`, `bEnding=false`, `bOpen=false` |
| Context | `OpenEpoch=0`, `SelectionVersion=0`, `NextRequestSerial=0` |
| Lựa chọn | `ActiveSource=None` |
| Yêu cầu | `bPending=false`, `PendingSerial=0`, `ExpectedId=None`, `ExpectedRevision=0`, `ExpectedValue=0` |
| Nội dung đã nhận | `bHasVisible=false`, `VisibleCardId=None`, `VisibleValue=0` |
| Chẩn đoán | `ReceivedCount=0`, `AppliedCount=0`, `DroppedCount=0`, `AcceptanceReadCount=0`, `LastResult=Unknown` |

Trong mọi ca, chỉ `TryAcceptReceipt` được tăng Applied và công bố nội dung đã nhận. Không cho timer, Driver hay giao diện Set trực tiếp VisibleValue.

`GetReport` trả struct copy từ biến của Desk, không gọi Card. Mỗi thao tác thử xong, Driver lấy report này để chép kết quả.

### 6.2. InitializeFixture và OpenSession

`InitializeFixture()` của Desk chỉ được nhận một lần trong World mới. Nó xác nhận các mặc định ở bảng trên, đặt `bInitialized=true` và trả `bAccepted=true`. Nếu đã khởi tạo hoặc đang kết thúc thì trả false, không reset token/counter.

`OpenSession()`:

```text
Mặc định bAccepted=false
Nếu chưa Initialized hoặc Ending hoặc bOpen: Return
Nếu OpenEpoch >= 1000000: Return

OpenEpoch += 1
bOpen = true
ActiveSource = None
bPending = false
PendingSerial = 0
ExpectedId = None
ExpectedRevision = 0
ExpectedValue = 0
bHasVisible = false
VisibleCardId = None
VisibleValue = 0
bAccepted = true
```

Open không đặt `SelectionVersion` hoặc `NextRequestSerial` về 0. Một lần đóng/mở không biến dữ liệu cũ thành yêu cầu số 1 của cùng epoch.

### 6.3. SelectSource luôn tạo lượt chọn mới

Input `Candidate: BP_LateCard Object Reference`; output `bAccepted`.

1. Từ chối nếu Desk chưa mở hoặc đang kết thúc.
2. Nếu SelectionVersion đạt một triệu, từ chối mà không thay lựa chọn cũ.
3. Tăng SelectionVersion một.
4. Đóng `bPending`, đặt PendingSerial=0 và xóa Expected fields.
5. Xóa ActiveSource và nội dung Visible.
6. Chỉ sau đó kiểm Is Valid Candidate qua exec.
7. Nếu invalid, trả false; Desk đã ở lượt lựa chọn mới nhưng không có nguồn.
8. Nếu valid, gọi Candidate.GetLiveSnapshot và giữ output vào local.
9. Nếu local.bUsable=false, trả false; không gán ActiveSource.
10. Nếu usable, gán ActiveSource=Candidate và trả true.

Chọn lại cùng A vẫn là một hành động chọn mới và vô hiệu hóa receipt trước. Nếu sản phẩm muốn “bấm lại A không đổi context”, cần định nghĩa đường lệnh riêng; không thay giữa các ca.

Không đọc Candidate.CardId trước cổng để log.

### 6.4. BeginRead tạo context bất biến

Output `bAccepted`, `Receipt: ST_LateReceipt`. Output mặc định là false và receipt mặc định; caller không xếp hàng khi false.

```text
Nếu chưa mở, Ending hoặc chưa Initialized: Return
Nếu NextRequestSerial >= 1000000: Return
Is Valid ActiveSource?
  không → Return
  có   → ActiveSource.GetLiveSnapshot → LocalState
Nếu không LocalState.bUsable: Return

NextRequestSerial += 1
PendingSerial = NextRequestSerial
ExpectedId = LocalState.CardId
ExpectedRevision = LocalState.Revision
ExpectedValue = LocalState.Value
bPending = true

Receipt.SourceRef = ActiveSource
Receipt.OpenEpoch = OpenEpoch
Receipt.SelectionVersion = SelectionVersion
Receipt.RequestSerial = PendingSerial
Receipt.CardId = ExpectedId
Receipt.SourceRevision = ExpectedRevision
Receipt.Value = ExpectedValue
bAccepted = true
Return
```

Một BeginRead thành công thay thế yêu cầu đang chờ của cùng lựa chọn. Thất bại trước commit không tự nhận yêu cầu mới hoặc trả receipt cũ qua output. Trong fixture này, việc đọc snapshot lúc yêu cầu là tác vụ đủ nhỏ để thực hiện đồng bộ; phần đến muộn là giao lại receipt đã chụp.

### 6.5. CancelPending và CloseSession

`CancelPending()` đặt `bPending=false`, PendingSerial=0 và xóa Expected fields. Nó không đổi Visible, không giảm NextRequestSerial và không đếm là một receipt bị loại.

`CloseSession()` thực hiện:

1. Gán bOpen=false trước mọi lời gọi cleanup.
2. CancelPending.
3. Xóa ActiveSource.
4. Xóa Visible.
5. Nếu phiên bản mở rộng có handle hoặc binding do Desk sở hữu, thu hồi chúng sau khi cổng đã đóng.

Close có thể gọi lặp mà không mở lại cổng hoặc tăng Applied/Dropped. Epoch tăng ở lần Open thành công tiếp theo, không tăng liên tục theo số lần Close.

Event EndPlay của Desk đặt bEnding=true rồi gọi CloseSession. Khi EndPlay xảy ra, đừng phát một yêu cầu mới để “lưu nốt label”. Phần thu hồi nguồn lực không được phụ thuộc vào việc label có đang hiển thị hay không.

## 7. Cổng nhận receipt: kiểm tra rẻ và an toàn trước

### 7.1. Quy tắc thống nhất khi từ chối

Tạo helper nội bộ `RejectReceipt(Result)` chỉ:

- tăng DroppedCount một;
- đặt LastResult=Result;
- không thay bPending, context, ActiveSource hoặc Visible.

Mỗi `TryAcceptReceipt` tăng ReceivedCount đúng một lần ở đầu. Mọi nhánh phải kết thúc bằng **một** reject hoặc **một** Applied, không chạy tiếp sang nhánh khác.

Vì vậy luôn có:

```text
ReceivedCount = AppliedCount + DroppedCount
```

Một receipt cũ không được xóa yêu cầu mới. Fixture cố ý giữ pending khi một receipt hiện tại bị từ chối vì nguồn đổi; Driver hoặc giao diện gọi BeginRead mới hoặc CancelPending. Đây không phải chính sách timeout hoàn chỉnh. Khi cần hết hạn tự động, thêm đường lệnh riêng có token và kiểm tra lại, không cho bất kỳ receipt sai nào cancel công việc hiện tại.

### 7.2. Thứ tự kiểm tra cụ thể

Tạo function impure `TryAcceptReceipt(InReceipt)`, output `Result: E_LateReceiveResult`.

| Thứ tự | Điều kiện phải qua | Nếu không qua |
|---:|---|---|
| 1 | bInitialized, không bEnding và bOpen | Closed |
| 2 | receipt.OpenEpoch bằng OpenEpoch | SessionMismatch |
| 3 | receipt.SelectionVersion bằng SelectionVersion | SelectionMismatch |
| 4 | bPending | NoPending |
| 5 | receipt.RequestSerial bằng PendingSerial | RequestMismatch |
| 6 | receipt.SourceRef bằng ActiveSource | SourceMismatch |
| 7 | Is Valid receipt.SourceRef trên đường exec | InvalidSource |
| 8 | receipt.CardId/SourceRevision bằng ExpectedId/ExpectedRevision | ReceiptMismatch |
| 9 | Gọi nguồn lấy snapshot usable | SourceUnavailable |
| 10 | Live.CardId và Live.Revision bằng ExpectedId/ExpectedRevision | SourceChanged |
| 11 | receipt.Value trong 0..1000, bằng ExpectedValue và Live.Value | PayloadMismatch |
| 12 | Commit nội dung, đóng pending | Applied |

Các phép kiểm 1–6 chỉ dùng scalar/reference của Desk và receipt. Chúng không gọi function trên nguồn. So bằng reference không phải đọc member của object; đừng đổi nó thành so CardId qua getter.

Tại bước 9, tăng AcceptanceReadCount ngay trước lời gọi `GetLiveSnapshot`. Counter này chỉ đo số lần cổng nhận đi tới getter, **không bao gồm** các lượt đọc trong SelectSource hoặc BeginRead.

### 7.3. Blueprint recipe của đường nhận

```text
TryAcceptReceipt(InReceipt)
  ReceivedCount += 1
  Branch điều kiện Desk mở
    False → RejectReceipt(Closed) → Return Closed
  Branch epoch đúng
    False → RejectReceipt(SessionMismatch) → Return SessionMismatch
  Branch lượt chọn đúng
    False → RejectReceipt(SelectionMismatch) → Return SelectionMismatch
  Branch đang có pending
    False → RejectReceipt(NoPending) → Return NoPending
  Branch serial đúng
    False → RejectReceipt(RequestMismatch) → Return RequestMismatch
  Branch SourceRef == ActiveSource
    False → RejectReceipt(SourceMismatch) → Return SourceMismatch
  Is Valid InReceipt.SourceRef với exec
    Is Not Valid → RejectReceipt(InvalidSource) → Return InvalidSource
    Is Valid → tiếp tục kiểm scalar của receipt
  Branch mã/revision receipt đúng Expected
    False → RejectReceipt(ReceiptMismatch) → Return ReceiptMismatch
  AcceptanceReadCount += 1
  InReceipt.SourceRef.GetLiveSnapshot → LocalLiveState
  Branch LocalLiveState.bUsable
    False → RejectReceipt(SourceUnavailable) → Return SourceUnavailable
  Branch live ID/revision đúng Expected
    False → RejectReceipt(SourceChanged) → Return SourceChanged
  Branch payload hợp lệ và đúng snapshot
    False → RejectReceipt(PayloadMismatch) → Return PayloadMismatch

  bPending = false
  PendingSerial = 0
  bHasVisible = true
  VisibleCardId = InReceipt.CardId
  VisibleValue = InReceipt.Value
  AppliedCount += 1
  LastResult = Applied
  Return Applied
```

Expected fields được giữ để chẩn đoán sau commit, không còn cấp quyền khi bPending=false.

Không gọi Print String bằng dữ liệu nguồn từ bên trong helper reject. Driver in Result và report sau khi function đã trả. Cổng nhận không broadcast để người quan sát có thể đồng bộ đổi lựa chọn giữa validation và commit.

### 7.4. Sơ đồ cổng

```mermaid
flowchart TD
    A["Receipt đến"] --> B["Received + 1"]
    B --> C{"Desk còn mở?"}
    C -- Không --> X["Drop đúng 1 lần, giữ yêu cầu hiện tại"]
    C -- Có --> D{"Epoch và lượt chọn đúng?"}
    D -- Không --> X
    D -- Có --> E{"Pending và serial đúng?"}
    E -- Không --> X
    E -- Có --> F{"Đúng instance nguồn?"}
    F -- Không --> X
    F -- Có --> G{"Is Valid nguồn?"}
    G -- Không --> X
    G -- Có --> H{"Metadata receipt đúng?"}
    H -- Không --> X
    H -- Có --> I["Đọc snapshot nguồn sau cổng"]
    I --> J{"Usable, revision và payload đúng?"}
    J -- Không --> X
    J -- Có --> K["Đóng pending rồi commit Visible"]
    K --> L["Applied + 1, trả kết quả"]
    X --> M["Dropped + 1, trả lý do"]
```

Sơ đồ gộp một số điều kiện cho dễ nhìn. Khi dựng graph thực, giữ thứ tự lý do ở bảng 7.2 để bảng kết quả thử có nghĩa ổn định.

## 8. Dựng Driver mà không phụ thuộc thứ tự BeginPlay

### 8.1. Bố trí Actor trong map

Đặt:

| Actor Label | Class | Vai trò |
|---|---|---|
| Desk_A | BP_LateDesk | Đối tượng được kiểm tra |
| Desk_B | BP_LateDesk | Đối chứng không nhận receipt của ca chính |
| Card_A | BP_LateCard | Mã A, giá trị 40 |
| Card_B | BP_LateCard | Mã B, giá trị 80 |
| Card_AClone | BP_LateCard | Cùng mã A và giá trị 40, instance khác |
| Driver | BP_LateDriver | Sắp xếp thứ tự các bước |

Vị trí hình học tùy ý, vì bài không dùng khoảng cách, va chạm hay ánh sáng. Không cần dựng asset phức tạp để kiểm tra một điều kiện về context.

Trong Driver tạo các biến Object Reference đúng kiểu, bật Instance Editable và gán từng instance bằng Details. Thêm CaseNumber Integer, mặc định 1. Đừng dùng Get All Actors rồi chọn phần tử đầu tiên làm nguồn.

### 8.2. Chuỗi chuẩn bị chung

Event BeginPlay của Driver gọi `RunSelectedCase`. Các Actor khác không tự gọi Open/Select/BeginRead ở BeginPlay.

Driver kiểm từng reference cần dùng bằng exec. Nếu một reference thiếu, ghi BLOCKED và dừng ca trước khi đọc thuộc tính. Sau đó:

1. Card_A.InitializeFixture(A,40), Card_B.InitializeFixture(B,80), Card_AClone.InitializeFixture(A,40).
2. Desk_A.InitializeFixture và Desk_B.InitializeFixture.
3. Kiểm tất cả bAccepted=true; một giá trị false làm ca BLOCKED.
4. Chạy đúng một CaseNumber.
5. Lấy report của Desk_A và Desk_B.
6. In các scalar bằng Print String, bật Print to Log.
7. Ghi kết quả thật vào phiếu ca rồi Stop PIE.

Chọn Object Reference cho instance, không phải Class Reference. Xem [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6).

### 8.3. Giữ receipt bằng biến riêng

Driver có `OldReceipt`, `NewReceipt` và `WrongSourceReceipt`, đều ST_LateReceipt. Khi BeginRead thành công, Set đúng biến từ output của **lời gọi đó** ngay trên đường exec.

Không dùng cùng output pin của lần gọi cũ rồi đổi target, cũng không đọc `PendingSerial` tại lúc giao để sửa OldReceipt thành số mới. Mỗi dòng giao trong bảng thử gọi:

```text
Desk_A.TryAcceptReceipt(ReceiptĐãChụp)
  → lưu ResultLocal
  → Desk_A.GetReport
  → Print String từ ResultLocal và report scalar
```

Chép lại toàn bộ struct trước khi sửa một trường cho ca gây lỗi có kiểm soát. Make/Break Struct chỉ là cách nối dữ liệu, không tự bảo đảm receipt thuộc yêu cầu hiện tại.

## 9. Các ca thử độc lập và số liệu kỳ vọng

Mỗi ca bắt đầu từ PIE mới với khởi tạo chung 8.2. Không cộng counter của R1 vào R2. Desk_B không mở, không chọn nguồn và không được Driver gọi nhận receipt, nên mọi counter của B phải giữ 0.

### 9.1. R1: đổi lựa chọn khi nguồn cũ vẫn hợp lệ

```text
OpenSession
SelectSource(Card_A)
BeginRead → OldReceipt
SelectSource(Card_B)
BeginRead → NewReceipt
giao OldReceipt
giao NewReceipt
giao lại NewReceipt
```

| Bước giao | Result kỳ vọng | Pending sau bước | Visible | Received/Applied/Dropped |
|---|---|---|---|---|
| OldReceipt của A | SelectionMismatch | true, serial 2 | Chưa có | 1 / 0 / 1 |
| NewReceipt của B | Applied | false | B:80 | 2 / 1 / 1 |
| NewReceipt lặp | NoPending | false | B:80 | 3 / 1 / 2 |

Card_A chưa bị hủy. Nếu chương trình “sửa” test bằng cách Destroy A khi chọn B, bạn đã làm mất phản ví dụ quan trọng: nguồn cũ hợp lệ nhưng không còn quyền cập nhật.

Report cuối: Epoch=1, SelectionVersion=2, NextRequestSerial=2, AcceptanceReadCount=1. Chỉ receipt của B đi tới getter tại cổng nhận.

### 9.2. R2: yêu cầu mới trên cùng một lựa chọn

```text
OpenSession
SelectSource(Card_A)
BeginRead → OldReceipt
BeginRead → NewReceipt
giao OldReceipt
giao NewReceipt
giao OldReceipt lần nữa
```

| Bước | Result | Lý do |
|---|---|---|
| Receipt serial 1 | RequestMismatch | Pending hiện là serial 2 |
| Receipt serial 2 | Applied | Đúng request hiện tại |
| Serial 1 giao lại | NoPending | Thành công trước đã đóng cổng pending |

Cuối ca: Epoch=1, Selection=1, NextSerial=2, Received=3, Applied=1, Dropped=2, AcceptanceReads=1, Visible=A:40. Token lựa chọn riêng không đủ để phân biệt hai lượt đọc cùng A.

### 9.3. R3: đóng rồi mở lại cùng Desk

```text
OpenSession
SelectSource(Card_A)
BeginRead → OldReceipt
CloseSession
OpenSession
SelectSource(Card_B)
BeginRead → NewReceipt
giao OldReceipt
giao NewReceipt
```

OldReceipt bị SessionMismatch; NewReceipt Applied. Cuối ca Epoch=2, Selection=2, NextSerial=2, Received=2, Applied=1, Dropped=1, AcceptanceReads=1, Visible=B:80.

Thêm một lần giao OldReceipt **trong lúc đang đóng, trước Open lần hai** là nhánh R3C riêng. Nó phải trả Closed. Nếu thêm bước này vào R3 chính, Received/Dropped tăng thêm một và không còn khớp bảng chính. Ghi rõ nhánh nào đã chạy.

### 9.4. R4: mã nội dung trùng nhưng instance khác

1. Open, chọn Card_A và BeginRead thành OldReceipt.
2. Copy OldReceipt sang WrongSourceReceipt.
3. Chỉ thay SourceRef của WrongSourceReceipt thành Card_AClone.
4. Giữ nguyên CardId=A, Value=40 và toàn bộ token.
5. Giao WrongSourceReceipt, rồi giao OldReceipt gốc.

Kết quả lần lượt SourceMismatch và Applied. Cuối ca Received=2, Applied=1, Dropped=1, AcceptanceReads=1, Visible=A:40.

Card_AClone có thể hợp lệ và cùng nội dung. Chỉ so CardId sẽ bỏ sót ca này. Đừng đổi mã Clone thành C rồi nói phép kiểm mã A đã giải quyết danh tính object.

### 9.5. R5: dữ liệu nguồn đổi sau khi yêu cầu được chụp

1. Open, chọn Card_A, BeginRead thành OldReceipt.
2. Card_A.TrySetValue(55), phải accepted=true và changed=true.
3. Giao OldReceipt.
4. BeginRead lại thành NewReceipt.
5. Giao NewReceipt.

Lần đầu đi qua Is Valid rồi đọc được nguồn, nhưng live Revision=2 khác ExpectedRevision=1 nên SourceChanged. Receipt cũ không được ghi Visible hoặc xóa pending. Lần đọc mới cấp serial 2, revision 2, value 55 và áp dụng được.

Cuối ca: Received=2, Applied=1, Dropped=1, AcceptanceReads=2, Visible=A:55. Việc getter được gọi không tự chứng minh receipt sẽ được chấp nhận.

### 9.6. R6: nguồn không còn dùng được sau Destroy

1. Open, chọn Card_A, BeginRead thành OldReceipt.
2. Gọi Destroy Actor đúng Card_A trong PIE thử nghiệm.
3. Sau khi lệnh đó hoàn tất, giao OldReceipt.
4. Lấy report từ Desk, không gọi getter/label trên Card_A.

Đầu ra bắt buộc: Received=1, Applied=0, Dropped=1, AcceptanceReads=0 và chưa có Visible. Nếu reference hai bên còn so bằng, lý do là InvalidSource; nếu cách biểu diễn reference sau cleanup làm cổng identity từ chối sớm hơn, SourceMismatch cũng thể hiện cổng an toàn trước getter. Ghi lý do thực tế, không sửa thứ tự cổng để ép một thời điểm null hóa cụ thể.

Đây là phép thử khả năng từ chối, không phải phép đo thời gian garbage collection. Không gọi lại Destroy qua reference invalid và không bắt buộc chạy GC thủ công.

### 9.7. R7: object còn tồn tại nhưng quyền đọc bị tắt

1. Open, chọn Card_A, BeginRead thành OldReceipt.
2. Card_A.TrySetAvailable(false), xác nhận changed=true.
3. Giao OldReceipt: SourceUnavailable.
4. Card_A.TrySetAvailable(true), xác nhận changed=true.
5. BeginRead mới thành NewReceipt rồi giao.

Revision lần lượt 1 → 2 → 3. Kết quả mới nhận A:40 với revision 3. Cuối ca Received=2, Applied=1, Dropped=1, AcceptanceReads=2. Không cần Destroy để mô tả một nguồn chưa đủ điều kiện sử dụng.

Nhánh R7B riêng: tắt rồi bật lại **trước khi giao OldReceipt**. Nguồn usable nhưng revision đã là 3, nên OldReceipt trả SourceChanged. Đây là lý do đổi quyền cũng tăng revision.

### 9.8. R8: receipt sai không được hủy một pending đúng

Từ baseline mở/chọn A/BeginRead:

1. Copy receipt sang BadReceipt, chỉ đổi Value từ 40 thành 999.
2. Giao BadReceipt: PayloadMismatch.
3. Giao receipt gốc: Applied.

Cuối ca Received=2, Applied=1, Dropped=1, AcceptanceReads=2, Visible=A:40. BadReceipt đi qua các kiểm tra context và phải đọc live để hoàn tất validation, nhưng không chiếm quyền đóng pending.

Nhánh metadata sai thay SourceRevision thành 99 là R8M riêng; nó trả ReceiptMismatch **trước getter**, rồi receipt gốc vẫn áp dụng. AcceptanceReads cuối nhánh này là 1, không phải 2.

### 9.9. Bảng tổng đối chiếu

| Ca chính | Received | Applied | Dropped | AcceptanceReads | Nội dung cuối |
|---|---:|---:|---:|---:|---|
| R1 đổi lựa chọn | 3 | 1 | 2 | 1 | B:80 |
| R2 yêu cầu mới | 3 | 1 | 2 | 1 | A:40 |
| R3 mở lại | 2 | 1 | 1 | 1 | B:80 |
| R4 sai instance cùng mã | 2 | 1 | 1 | 1 | A:40 |
| R5 nguồn đổi dữ liệu | 2 | 1 | 1 | 2 | A:55 |
| R6 Destroy nguồn | 1 | 0 | 1 | 0 | Chưa có |
| R7 tắt quyền rồi đọc lại | 2 | 1 | 1 | 2 | A:40 |
| R8 payload sai rồi đúng | 2 | 1 | 1 | 2 | A:40 |

Các nhánh C/B/M không nằm trong tổng của ca chính. Nếu thay thứ tự thao tác, ghi đây là ca khác và suy lại counter trước khi so với chạy thực.

## 10. Nối với nguồn đến muộn thật mà vẫn giữ cùng cổng

### 10.1. Helper timer tùy chọn

Core R1–R8 không cần timer. Sau khi chúng đạt, tạo `BP_LateDelivery` với BoardRef, ReceiptCopy, bConfigured=false, bDelivered=false và TimerHandle.

`Configure(Board,Receipt,DelaySeconds)` chỉ nhận một lần: kiểm Board valid, delay dương và chưa configured; copy dữ liệu; đặt configured=true; Set Timer by Event một lần, lưu handle. Event gọi DeliverOnce:

```text
Nếu chưa configured hoặc đã delivered: Return
delivered = true
Is Valid BoardRef?
  không → bỏ kết quả
  có → BoardRef.TryAcceptReceipt(ReceiptCopy)
xóa BoardRef và ReceiptCopy khi không cần giữ
```

Helper clear đúng handle trong cleanup/EndPlay, không đặt delivered=false để tự giao lại. Timer gọi helper, không gọi Card: hủy Card không tự chứng minh timer trên helper đã hủy. Phân biệt object owner của callback với object nằm trong payload. [Gameplay Timers](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6).

Chạy riêng ba nhánh: chụp receipt A rồi chọn B trước timer; Close Board nhưng giữ Actor trước timer; hủy helper trước hạn. Hai nhánh đầu dùng cùng cổng nhận để loại kết quả. Nhánh cuối không tự tăng Dropped trên Board nếu Board chưa được gọi. Không cam kết callback đúng 0.500 giây hoặc suy ra hiệu năng. Manual queue cố định thứ tự, helper chỉ chứng minh một nguồn giao theo thời gian thật.

### 10.2. Binding và nguồn bên ngoài

Với Event Dispatcher, lưu publisher instance và handler của subscriber, bind đúng nguồn rồi unbind đúng phần mình sở hữu khi đổi nguồn hoặc đóng. Không dùng Unbind All để dọn một listener. [Binding and Unbinding Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6).

Unbind hạn chế lần phát tương lai qua binding ấy; nó không thay guard cho receipt đã được nơi khác giữ. Chỉ có guard mà không cleanup lại để công việc thừa tiếp tục tồn tại. Dispatcher cũng không tự là async: nếu thêm lời gọi đồng bộ ra ngoài, phải xem khả năng tái nhập.

Khi thay bằng HTTP, load asset hoặc task nền, đọc contract nguồn: owner, khả năng hủy thật hay chỉ bỏ kết quả, thread giao callback và nội dung payload. Fixture chưa triển khai các nguồn ấy; mọi truy cập Blueprint trong bài thuộc game thread.

## 11. Nghiệm thu bằng dữ liệu và giới hạn rõ ràng

### 11.1. Hồ sơ sản phẩm

Bàn giao paths của asset/map, engine/nền tảng, instance, baseline, context chụp ở đâu, thứ tự giao và report sau mỗi receipt. Ghi điểm kiểm trước getter để chứng minh đường từ chối không dereference. Tách số kỳ vọng, số quan sát và NOT RUN/BLOCKED.

Ví dụ hồ sơ tham chiếu, **không phải kết quả chạy**:

```json
{
  "fixture": "LateDesk",
  "map": "/Game/LateDesk/L_LateDeskLab",
  "sourceBlueprint": "/Game/LateDesk/BP_LateCard",
  "receiverBlueprint": "/Game/LateDesk/BP_LateDesk",
  "driverBlueprint": "/Game/LateDesk/BP_LateDriver",
  "receiptType": "/Game/LateDesk/ST_LateReceipt",
  "types": {
    "result": "/Game/LateDesk/E_LateReceiveResult",
    "cardState": "/Game/LateDesk/ST_LateCardState",
    "deskReport": "/Game/LateDesk/ST_LateDeskReport"
  },
  "instances": {
    "testedDesk": "Desk_A",
    "controlDesk": "Desk_B",
    "sources": ["Card_A", "Card_B", "Card_AClone"],
    "driver": "Driver"
  },
  "baseline": "PIE mới và khởi tạo chung 8.2 cho mỗi ca; không cộng dồn counter",
  "case": "R1",
  "expected": {
    "openEpoch": 1,
    "selectionVersion": 2,
    "nextRequestSerial": 2,
    "received": 3,
    "applied": 1,
    "dropped": 2,
    "acceptanceReads": 1,
    "visibleCardId": "B",
    "visibleValue": 80,
    "pending": false
  },
  "summaryColumns": ["received", "applied", "dropped", "acceptanceReads", "visible"],
  "expectedIndependentRuns": {
    "R1": [3, 1, 2, 1, "B:80"],
    "R2": [3, 1, 2, 1, "A:40"],
    "R3": [2, 1, 1, 1, "B:80"],
    "R4": [2, 1, 1, 1, "A:40"],
    "R5": [2, 1, 1, 2, "A:55"],
    "R6": [1, 0, 1, 0, null],
    "R7": [2, 1, 1, 2, "A:40"],
    "R8": [2, 1, 1, 2, "A:40"]
  },
  "separateBranchChecks": {
    "R3C": "receipt giao lúc đóng trả Closed trước getter; không gộp vào R3 chính",
    "R7B": "tắt rồi bật trước giao: SourceChanged vì revision 1 thành 3",
    "R8M": "ReceiptMismatch trước getter, receipt gốc vẫn Applied; acceptanceReads cuối bằng 1"
  },
  "controlExpected": {"received": 0, "applied": 0, "dropped": 0, "acceptanceReads": 0},
  "observed": null,
  "observedIndependentRuns": null,
  "mainRunStatus": {"R1": "NOT RUN", "R2": "NOT RUN", "R3": "NOT RUN", "R4": "NOT RUN", "R5": "NOT RUN", "R6": "NOT RUN", "R7": "NOT RUN", "R8": "NOT RUN"},
  "separateBranchStatus": {"R3C": "NOT RUN", "R7B": "NOT RUN", "R8M": "NOT RUN"},
  "optionalTimerSourceStatus": "NOT RUN",
  "executionStatus": "NOT RUN",
  "handoffStatus": "NOT RUN",
  "limits": [
    "single World and game thread",
    "manual delivery proves ordering cases, not actual background execution",
    "no network or packaged-build result claimed"
  ]
}
```

Không dán object reference vào JSON rồi kỳ vọng có thể khôi phục Actor từ chuỗi đó. Fixture report chỉ mô tả bằng chứng của phiên chạy cụ thể, không phải định dạng save game.

### 11.2. Điều kiện chấp nhận

| Mã | Given: mốc và đầu vào | When: thao tác cần quan sát | Then: kết quả kỳ vọng và bằng chứng |
|---|---|---|---|
| LD-01 | World mới, reference Driver đã gán đúng instance | Chạy khởi tạo 8.2 trước ca được chọn | Mỗi Initialize trả true; Desk_A/Desk_B và ba Card có danh tính ghi trong phiếu. Thiếu ref hoặc lời gọi trả false thì BLOCKED, chưa giao receipt |
| LD-02 | Graph TryAcceptReceipt đúng thứ tự 7.2 | Theo exec và đặt điểm kiểm ngay trước GetLiveSnapshot | Các đường scalar/reference bị từ chối không đi tới getter; log chỉ đọc receipt/report scalar. Với R1 chỉ một lượt nhận tăng AcceptanceReadCount |
| LD-03 | R1 giữ Card_A sống, đã chuyển lựa chọn sang B | Giao receipt A, receipt B rồi receipt B lặp | Ba lý do là SelectionMismatch/Applied/NoPending; sau lần đầu pending serial 2 vẫn true; cuối 3/1/2/1 và B:80 |
| LD-04 | R2 giữ cùng ActiveSource A, pending serial 2 | Giao serial 1, serial 2 rồi serial 1 | RequestMismatch/Applied/NoPending; cuối 3/1/2/1, A:40. Chép token của từng receipt, không sửa receipt cũ từ state hiện tại |
| LD-05 | R3 mở lại Desk thành epoch 2 | Giao receipt epoch 1 rồi receipt mới | SessionMismatch/Applied; cuối 2/1/1/1 và B:80. Nhánh R3C chạy riêng phải thấy Closed lúc đóng, không cộng vào số R3 chính |
| LD-06 | R4 có Card_AClone cùng mã A và Value=40 | Giao bản chỉ thay SourceRef, rồi giao bản gốc | SourceMismatch/Applied; cuối 2/1/1/1, A:40. Điểm kiểm cho thấy bản sai instance bị loại trước getter |
| LD-07 | R5 đổi Value sau BeginRead; R7 đổi quyền đọc | Chạy từng ca trên baseline mới rồi đọc lại | R5 loại SourceChanged và nhận A:55; R7 loại SourceUnavailable rồi nhận A:40. Cả hai cuối 2/1/1/2; R7B riêng loại receipt revision 1 dù nguồn usable ở revision 3 |
| LD-08 | R6 đã gọi Destroy Actor trên đúng Card_A | Giao OldReceipt và lấy report từ Desk | Cuối 1/0/1/0, chưa có Visible; InvalidSource hoặc SourceMismatch theo biểu diễn reference thực tế, không getter/label nguồn và không ép lịch GC |
| LD-09 | Một receipt đúng đã được Applied | Giao lại receipt ấy trong R1 hoặc R2 | NoPending, không tăng Applied/AcceptanceReads; mỗi lần gọi TryAcceptReceipt chỉ có một Applied hoặc một reject |
| LD-10 | Một ca độc lập và Desk_B không nhận receipt | Lấy report sau từng lần giao | Received=Applied+Dropped ở mọi mốc; toàn bộ counter nhận của B bằng 0. Giữ cả phiếu trung gian để phát hiện áp dụng nhầm instance |
| LD-11 | R8 có BadReceipt chỉ sai Value, bản gốc vẫn đúng | Giao bản sai rồi bản gốc | PayloadMismatch/Applied; cuối 2/1/1/2, A:40; reject không xóa pending. R8M riêng loại metadata trước getter và kết thúc AcceptanceReads=1 |
| LD-12 | Hồ sơ có expected, observed và trạng thái riêng từng ca | Đối chiếu R1–R8, các nhánh C/B/M và nguồn timer tùy chọn | Chỉ đánh PASS phần có log/report thực; phần chưa chạy giữ NOT RUN. FAIL giữ bước đầu lệch, BLOCKED giữ thiếu đầu vào và dừng trước truy cập; không suy kết quả thread/network/GC hoặc đóng gói từ manual queue |

Khi sai, chốt ca FAIL với report và bước đầu lệch, không sửa counter bằng Set thủ công để có ảnh đẹp. Khi thiếu reference/type/node cần thiết, ghi BLOCKED và dừng trước khi dereference.

### 11.3. Lý do thiết kế và điểm dừng

1. **Giữ nguồn cũ sống trong R1:** phản ví dụ buộc phân biệt freshness với validity, không dựa Destroy để che lỗi context.
2. **Chụp token trước khi chờ:** callback không thể khoác epoch/serial mới cho công việc cũ; receipt copy giữ được đối chứng.
3. **Reject không cancel pending:** A trả trễ không thể hủy B. Nếu cần kết thúc chờ khi lỗi hiện tại, thiết kế một lệnh có token riêng.
4. **Đọc live sau cổng và commit không gọi ra ngoài:** receipt cũ bị loại trước getter; receipt đúng vẫn kiểm revision. Không mở điểm tái nhập giữa validation và commit.
5. **Không ép lịch GC:** R6 chứng minh không dùng object invalid, không chứng minh một lịch trả bộ nhớ cụ thể.

Nếu muốn đổi chính sách, ghi contract mới và ca phản ví dụ trước; không sửa counter hoặc bỏ kiểm tra chỉ để bảng thử khớp.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Cách nghĩ hoặc cấu trúc sai | Hệ quả | Cách sửa và phép đối chiếu |
|---|---|---|---|
| Không còn Accessed None nhưng bảng vẫn hiện A | Chỉ có Is Valid | Nguồn cũ sống vẫn ghi đè B | Thêm token/identity; chạy R1 mà không Destroy A |
| Getter chạy trước cổng | Gộp object getter vào biểu thức Boolean | Kiểm tra trông đúng nhưng truy cập xảy ra sớm | Tách exec Branch/Is Valid rồi mới gọi; theo đường tới getter |
| Log gây lỗi ở nhánh từ chối | Log gọi GetDisplayName hoặc getter của nguồn | Phần chẩn đoán dereference chính object invalid | In scalar đã chụp và enum lý do |
| Receipt cũ bỗng có serial mới | Callback đọc token hiện tại từ Desk | Phản hồi cũ được nhận như yêu cầu mới | Chụp token lúc BeginRead và giữ copy |
| Bị treo chờ B sau khi A trả lời | Mọi reject đều CancelPending | Kết quả cũ hủy công việc mới | Reject chỉ cập nhật counter/lý do; R1 kiểm pending serial 2 còn true |
| Chọn A hai lần vẫn nhận lượt đầu | Dùng source reference làm toàn bộ context | Không phân biệt hai ý định cùng object | Tách SelectionVersion hoặc chính sách request rõ ràng |
| Đóng rồi mở vẫn hiện kết quả cũ | Reset serial nhưng không có epoch | Token cũ trùng token mới | Epoch tăng theo Open, không reset trong cùng đời Desk |
| Cùng mã nên coi cùng source | So CardId thay instance | AClone có thể được nhận nhầm | So object reference trước getter; giữ R4 cùng mã/value |
| Value đổi mà receipt cũ vẫn qua | Không có revision hoặc không tăng khi dữ liệu đổi | Hiển thị một bản đã lỗi thời theo contract | Tăng revision qua API và kiểm live revision, chạy R5 |
| Tắt/bật thẻ làm kết quả cũ sống lại | Quyền đọc đổi nhưng revision giữ nguyên | Đời dữ liệu cũ được nhận lại khi usable=true | Đổi quyền cũng đổi revision, chạy R7B |
| Receipt lặp làm refresh nhiều lần | Thành công không đóng pending | Cùng kết quả được áp dụng lại | Đóng bPending trước return Applied, R1 lần giao thứ ba |
| Destroy nguồn nhưng helper vẫn phát | Nhầm object trong payload với owner timer | Callback vẫn tới dù nghĩ đã hủy hết | Dọn handle đúng owner và giữ receiver guard |
| Đổi source làm listener khác ngừng hoạt động | Dùng Unbind All để dọn một subscriber | Xóa binding ngoài phạm vi của mình | Unbind đúng handler trên đúng publisher |
| Weak reference bị hiểu là request token | Chỉ thay kiểu con trỏ | Object còn sống nhưng lựa chọn đã cũ vẫn lọt | Kết hợp validity với epoch/selection/request |
| Số liệu R3 lệch một receipt | Trộn nhánh R3C vào R3 chính | Sai kết luận về counter hoặc guard | Tách baseline và đánh số ca, suy lại từng bước |
| Đã clear timer nên bỏ mọi guard | Coi cleanup là xóa mọi kết quả đã được giữ | Nguồn khác hoặc payload chụp sẵn vẫn có thể giao | Cleanup và acceptance là hai lớp riêng |
| Áp dụng xong rồi mới xác minh nguồn | Đặt validation ở cuối | Dữ liệu sai đã tác động trước khi trả lỗi | Mọi check trước commit, không rollback giả |

## 13. Bài thực hành

Các bài sau không cần chạy lại các ca chính để hiểu đề. Hãy ghi dự đoán trước khi mở đáp án.

### Bài 1: object còn sống, lượt chọn đã cũ

Desk mở epoch 4. Sau khi chọn thẻ X, SelectionVersion=7, BeginRead cấp serial 12. Receipt RX chụp đủ những số đó. Sau đó chọn thẻ Y, SelectionVersion=8, BeginRead cấp serial 13. X và Y đều còn valid. Giao RX rồi RY.

- Lý do của từng receipt là gì?
- Receipt đầu có được xóa pending serial 13 không?
- Sau hai lần giao, Received/Applied/Dropped bằng bao nhiêu nếu trước đó đều 0?

### Bài 2: cùng lựa chọn, hai request

Epoch=2, SelectionVersion=5, ActiveSource vẫn A. Hai BeginRead liên tiếp cấp serial 20 rồi 21. Giao receipt 20 khi pending 21, giao receipt 21, rồi giao lại receipt 21.

Tính ba kết quả, số getter được gọi ở đường nhận và nội dung cuối nếu A có Value=70 không đổi. Dữ liệu receipt đều đúng và source luôn usable.

### Bài 3: chọn cách nối graph

Bạn thấy:

```text
Branch(
  IsValid(Target) AND Target.GetLiveSnapshot().bUsable
)
```

Viết lại đường exec để Target invalid không bị gọi getter. Sau đó bổ sung kiểm tra scalar `Receipt.RequestSerial == PendingSerial` sao cho receipt trễ bị chặn trước getter. Nêu vì sao việc đặt tên function là Pure không biến nó thành một lần chụp dữ liệu.

### Bài 4: bản ghi sai và chính sách pending

Bắt đầu Received=0, Applied=0, Dropped=0, AcceptanceReads=0. Desk đang mở, pending serial 9, mọi token/identity/metadata đúng. ExpectedValue=30. Receipt thứ nhất có Value=31 nhưng live source vẫn Value=30 và đúng revision. Receipt thứ hai là bản gốc Value=30.

Theo contract không-cancel-khi-reject của bài, tính kết quả và bốn counter cuối. Nếu người viết helper reject đặt bPending=false, receipt thứ hai sẽ bị đổi thành lý do nào?

### Bài 5: kết thúc tính năng không đồng nghĩa hủy object

Một Board Actor chưa bị Destroy. Người dùng CloseSession khi một helper độc lập đã giữ receipt và timer của helper chưa tới hạn.

- Helper kiểm Is Valid BoardRef có thể đủ để áp dụng kết quả không?
- Tại sao Board vẫn cần kiểm bOpen hoặc epoch?
- Nếu Board tự clear timer của Board, có thể khẳng định timer của helper đã bị clear không?

### Bài 6: khóa kiểm tra cho lần tắt/bật

Thẻ A bắt đầu Revision=6, Available=true, Value=25. Receipt chụp revision 6. Sau đó TrySetAvailable(false) thành công, rồi TrySetAvailable(true) thành công; Value không đổi. Giả sử mọi token Desk vẫn khớp, source valid.

Tính revision hiện tại và kết quả receipt cũ. Thiết kế một ca đọc mới để kết thúc bằng Applied mà không sửa token trong receipt cũ.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–6</summary>

**Bài 1.** RX trả SelectionMismatch vì lượt chọn 7 khác 8; RX không được thay bPending hoặc PendingSerial. RY áp dụng và đóng pending. Counter cuối 2/1/1; getter chỉ được gọi cho RY. Validity của X không liên quan tới quyền cập nhật lựa chọn Y.

**Bài 2.** Kết quả là RequestMismatch, Applied, NoPending. Chỉ receipt 21 ở lần đầu đi tới getter, nên AcceptanceReads=1. Counter receipt là 3/1/2; Visible=A:70. SelectionVersion giống nhau không thay cho serial yêu cầu.

**Bài 3.** Đầu tiên Branch theo trạng thái Desk và serial scalar; false thì return lý do, true mới tới Is Valid Target với exec. Nhánh invalid return, nhánh valid mới gọi GetLiveSnapshot rồi lưu local và xét bUsable. Pure output được tính khi dữ liệu cần nó, không là bộ nhớ lịch sử; muốn snapshot phải Set giá trị tại mốc đã định.

**Bài 4.** Receipt đầu PayloadMismatch, pending vẫn true. Receipt thứ hai Applied. Counter cuối Received=2, Applied=1, Dropped=1, AcceptanceReads=2 vì cả hai đi tới kiểm live. Nếu reject xóa pending, receipt đúng bị NoPending; đó là lỗi chính sách làm phản hồi sai chặn phản hồi hợp lệ.

**Bài 5.** Không. Object Board có thể valid nhưng cổng tính năng đã đóng. Helper chỉ tránh gọi lên object unusable; Board phải tự quyết định còn quyền áp dụng không. Timer owner của Board và helper khác nhau, nên clear timer của một owner không chứng minh công việc của owner kia biến mất. Hãy dọn đúng handle và vẫn kiểm ở chỗ nhận.

**Bài 6.** Revision thành 8 vì quyền đọc đổi hai lần. Receipt metadata vẫn là revision 6, live snapshot là 8 nên SourceChanged. Gọi BeginRead mới để nhận serial mới, ExpectedRevision=8 và receipt mới, rồi giao receipt đó. Không sửa receipt cũ vì sẽ mất danh tính tác vụ gốc.

</details>

## 14. Câu hỏi tự kiểm tra

1. Một reference khác None nhưng Card đang bAvailable=false có đủ điều kiện hiển thị không? Cổng nào phân biệt?
2. Vì sao phải so reference dù CardId cũng được kiểm?
3. Khi callback đến, đọc lại OpenEpoch hiện tại để ghi vào receipt có đúng không?
4. Tại sao không cộng CancelPending vào DroppedCount?
5. Vì sao Is Valid trước Delay không thay Is Valid ở lúc dùng sau Delay?
6. Nếu nguồn bị Destroy nhưng Board chưa nhận callback, ReceivedCount có tự tăng không?
7. TWeakObjectPtr trong C++ giải quyết điều gì và không giải quyết điều gì trong bài?
8. Nếu thêm một dispatcher gọi người quan sát ở giữa validation và commit, cần xem lại giả định nào?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–8</summary>

1. Không. Kiểm usable của snapshot nguồn là điều kiện tính năng; object validity không biết bAvailable.
2. Hai instance có thể cấu hình trùng mã. Reference kiểm đúng object của lựa chọn, CardId kiểm nội dung snapshot, hai vai trò không thay nhau.
3. Không. Context phải được chụp khi yêu cầu bắt đầu. Ghi context hiện tại vào phản hồi cũ sẽ làm nó giả như thuộc lượt mới.
4. Dropped đếm receipt đã đi vào cổng nhận và bị loại. Cancel là một lệnh thay quyền, không tự là một receipt; trộn chúng sẽ phá Received=Applied+Dropped.
5. Đối tượng hoặc quyền sử dụng có thể đổi trong khoảng chờ. Kiểm lại tại điểm truy cập và kiểm lại context, không dựa Boolean quá khứ.
6. Không. Counter do TryAcceptReceipt tăng khi thật sự được gọi; hủy nguồn không là một lần giao receipt vào Board.
7. Nó cung cấp tham chiếu không sở hữu cho UObject trong C++, hữu ích cho cache có thể mất target; không tự xác nhận epoch/request hiện tại, không là cancellation và không tự cho phép dereference từ bất kỳ thread nào.
8. Core giả định đoạn đó đồng bộ và không gọi ra ngoài để đổi lựa chọn hoặc đóng nguồn. Dispatcher có thể tái nhập, đổi state hoặc kết thúc đối tác; phải thiết kế snapshot/revalidation/guard thích hợp thay vì giữ nguyên chứng minh cũ.

</details>

## 15. Checklist nghiệm thu và hướng mở rộng

- [ ] Ghi rõ engine, map, tên instance và ca thử, không dùng số liệu kỳ vọng như log thật.
- [ ] Chỉ khởi tạo nguồn/Desk một lần mỗi World; không reset token khi còn receipt cũ.
- [ ] Phân biệt object reference với class, Actor Label và mã nội dung.
- [ ] Chụp epoch, lượt chọn và serial trước khi đặt lịch hoặc xếp hàng.
- [ ] Dùng receipt copy và scalar snapshot, biết trường reference vẫn trỏ cùng object.
- [ ] Đặt mọi getter nguồn ở sau exec validity, không núp trong biểu thức AND.
- [ ] Không dereference nguồn invalid để viết log.
- [ ] Kiểm đúng instance trước khi đọc live và đúng revision trước commit.
- [ ] Receipt cũ hoặc sai không hủy pending của yêu cầu mới.
- [ ] Thành công đóng pending trước khi receipt lặp được giao.
- [ ] Bảng Received=Applied+Dropped luôn khớp theo từng ca độc lập.
- [ ] R1 giữ nguồn cũ còn sống; R4 giữ mã/giá trị trùng để thực sự kiểm identity.
- [ ] R6 không đòi thời điểm null/GC cố định và không gọi source sau khi bị chặn.
- [ ] Cleanup thu hồi đúng timer/binding của mình, không Unbind All tùy tiện.
- [ ] Close/EndPlay đóng cổng trước cleanup, không khởi động công việc mới.
- [ ] Ghi riêng manual-order tests, helper timer thật và mọi phần NOT RUN/BLOCKED.

Sau khi bàn thử đạt, có thể thay nguồn giao bằng một tác vụ tải nội dung hoặc một hệ thống khác. Trước khi nối, vẽ lại ba đường: **ai sở hữu công việc**, **context được chụp ở đâu**, **ai cấp quyền áp dụng**. Nếu ba câu trả lời rõ ràng, kiểm Is Valid trở thành đúng một lớp trong thiết kế thay vì một node vá lỗi đặt sau cùng.

## Tài liệu tham khảo

- [Is Valid, Blueprint API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid): ý nghĩa object usable; trang đang phục vụ 5.9, đối chiếu node phiên bản đang dùng.
- [Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): các đường EndPlay và thu hồi Actor.
- [Functions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): exec, pure/impure, tham số và kết quả.
- [UFunctions, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/ufunctions-in-unreal-engine?application_version=5.6): pure function không phải cache kết quả.
- [Flow Control, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/flow-control-in-unreal-engine?application_version=5.6): dùng Branch để thể hiện quyết định trên đường exec.
- [Blueprint Variables, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): kiểu reference và thiết lập biến.
- [Struct Variables, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6): Make/Break Struct và nhóm dữ liệu.
- [Gameplay Timers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6): handle, owner và quản lý lịch gọi.
- [Binding and Unbinding Events, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6): bind/unbind theo đúng publisher và handler.
- [Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): lựa chọn tham chiếu C++, ảnh hưởng GC và giới hạn thread.
- [Print String, Blueprint API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Development/PrintString): xuất thông tin scalar phục vụ thử nghiệm; trang hiện phục vụ 5.9, không coi log debug là cơ chế giao diện phát hành.
