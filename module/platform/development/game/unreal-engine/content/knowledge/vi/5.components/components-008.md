# Truy cập Owner và giao tiếp mà không phụ thuộc cứng vào một lớp Actor

> **Trọng tâm bài học:** Truy đúng Actor sở hữu Component, rồi giao tiếp bằng Interface có kết quả kiểm chứng thay vì phụ thuộc lớp host. **Nguyên tắc cốt lõi:** tách identity, capability, readiness và trạng thái cổng; chỉ chốt cache hoặc phát notification sau reply hợp lệ, còn listener tự quản lý đúng binding của mình.

## Mục tiêu học tập

1. Phân biệt ba đường tra cứu Component Owner, Actor Owner và attachment parent bằng Target type cùng ref instance.
2. Thiết kế Interface có output, readiness và outcome rõ ràng cho hai host không chung Blueprint gameplay cha.
3. Xây BPC dùng GetOwner và Interface không cast Card/Beacon, đồng thời chặn host không hỗ trợ hoặc chưa ready.
4. Kiểm chứng Level, Revision, số lần gọi setter và notification để phân biệt Applied, NoChange và dữ liệu cache.
5. Bind/unbind đúng handler trên từng Port và chứng minh observer đổi nguồn mà không làm mất Audit listener.
6. Đối chiếu kết quả callback lồng, Close và reply sai hợp đồng với bằng chứng; giữ NOT RUN khi chưa thực hiện lượt thử.

## 1. Bối cảnh và điều kiện thực hành

Một Component gắn lên bảng thông tin không nhất thiết phải biết bảng đó là `BP_ExhibitCard`, `BP_GuideBeacon` hay một lớp khác được thêm sau này. Nó cần biết một Actor cụ thể để gửi yêu cầu, nhưng có thể chỉ phụ thuộc vào một hợp đồng nhỏ thay vì toàn bộ cấu trúc của Actor ấy.

Bài này xây dựng **OwnerPort**, một cổng điều khiển mức hiển thị dùng được trên hai host không kế thừa từ cùng một Blueprint tùy chỉnh. Cổng tìm đúng Actor sở hữu nó, kiểm tra khả năng hỗ trợ giao thức, nhận kết quả rõ ràng và phát thông báo cho người quan sát tùy chọn. Một Actor không hỗ trợ giao thức là ca đối chứng bắt buộc, không phải lỗi để lờ đi.

Các bảng kết quả bên dưới là kết quả **suy ra từ hợp đồng và graph được mô tả**, không phải log đã thu từ Unreal. Bạn cần dựng, chạy và điền cột quan sát trước khi công nhận sản phẩm của mình đạt. Ví dụ là trò chơi một người chơi, luồng đồng bộ trên game thread; không có RPC, streaming, save game hay xử lý mạng.

Dùng dự án Blueprint thử riêng, Level trống có ánh sáng. Bài hướng tới UE 5.6; đọc Target/tooltip của node trong bản cài thay vì chỉ đoán theo tên. Cần biết tạo Actor, ActorComponent, enum, struct, function và custom event; không cần C++ hoặc asset ngoài. Cube/Scene/Text Render đủ cho minh họa.

Tạo asset trong `/Game/OwnerPortLab`, không sửa asset engine. Mỗi lượt PIE mới có baseline riêng; không dùng Keep Simulation Changes để giữ số đếm runtime. Nếu chưa dựng phần nhìn, ghi chưa nghiệm thu UI thay vì coi log là giao diện hoàn chỉnh.

## 2. Ba quan hệ thường bị gọi chung là “Owner”

### 2.1. Owner của Actor Component

Với Target là ActorComponent, GetOwner tìm Actor sở hữu nó; kiểu Actor không bảo đảm host thuộc lớp gameplay nào.

```text
Card_A : BP_ExhibitCard
  SceneRoot
  Body
  ReadoutText
  OwnerPort : BPC_OwnerPort

OwnerPort.GetOwner() → Card_A
```

Đọc dòng Target của node, chẳng hạn “Target is Actor”. Dây từ Component khác dây từ Actor tới node cùng tên. [UActorComponent::GetOwner](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/GetOwner?application_version=5.5) còn có biến thể template C++; lọc kiểu không tự làm thiết kế hết phụ thuộc lớp. Đây là API 5.5, không cam kết vị trí menu mọi bản Editor.

### 2.2. Owner của Actor

Actor có quan hệ Owner riêng, API mô tả chủ yếu phục vụ network replication. Không đi GetOwner thêm lần nữa chỉ để tìm “người quản lý”.

```text
Port_A.GetOwner() → Card_A
Card_A.GetOwner() → Driver_C, nếu đã Set Owner rõ ràng
Driver_C ≠ Card_A
```

Set Owner trên Card_A không chuyển Port_A sang Driver_C. Ca kiểm dưới chỉ phân biệt identity, không thiết kế quyền mạng. Đối chiếu [AActor::GetOwner](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/GetOwner/1?application_version=5.5) và [Set Owner](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Actor/SetOwner); trang node hiện mở theo 5.9, cần kiểm bản cài.

### 2.3. Attachment parent

Root Card_A có thể gắn vào root Platform_P để đi theo nền; Port_A vẫn thuộc Card_A. ActorComponent không có transform nên không dùng attachment parent làm đường tìm host.

| Câu hỏi | Bắt đầu từ | Phép đọc |
|---|---|---|
| Component thuộc Actor nào? | Port_A | Get Owner, Target ActorComponent |
| Actor có Owner được gán nào? | Card_A | Get Owner, Target Actor |
| Root gắn vào Component nào? | Card_A.SceneRoot | Get Attach Parent |
| Component cha thuộc Actor nào? | Parent hợp lệ | Get Owner, Target ActorComponent |

[Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6) và [USceneComponent](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/USceneComponent?application_version=5.5) phân biệt quan hệ sở hữu với cây không gian. “Ai quyết định Level hợp lệ” là hợp đồng của bài, không được suy từ vị trí trên Outliner.

## 3. Giảm phụ thuộc bằng hợp đồng, không bằng cách bỏ kiểm tra

Cần một ref cụ thể để gửi yêu cầu. Điều cần giảm là hiểu biết về lớp host:

```text
Khó dùng lại: BPC → Cast BP_ExhibitCard → Body → sửa Scale
Có ranh giới: BPC → Actor ref → BPI_ReadoutHost → reply + snapshot
Host tự quyết định sửa Text hoặc Marker của nó
```

BPC vẫn phụ thuộc Interface/struct. Interface không tự xóa ref package hoặc làm dự án nhẹ hơn; bài kiểm ranh giới giao tiếp, không đo loading.

| Nhu cầu | Cơ chế | Nghĩa |
|---|---|---|
| Đổi mức | TrySetReadoutLevel qua Interface | Có thể bị từ chối |
| Đọc trạng thái | QueryReadout qua Interface | Có readiness, không mutation |
| Báo thay đổi | Dispatcher của Port | Observer tùy chọn, không cấp quyền |

Interface có chữ ký, không giữ biến Level/Revision thay host. Dùng function có output và đường thực thi; không nhét mutation vào truy vấn pure. Đối chiếu [Blueprint Interface](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-interface-in-unreal-engine?application_version=5.6) và [Implement Interface](https://dev.epicgames.com/documentation/en-us/unreal-engine/implementing-blueprint-interfaces-in-unreal-engine?application_version=5.6).

Message tới object không hỗ trợ có thể thất bại im lặng. Exec đi tiếp không phải xác nhận nghiệp vụ: kiểm Implements rồi đọc output. Đặt Unknown đầu enum để output bỏ sót không trông như Applied.

Không có observer thì lệnh vẫn phải đúng; có ba observer thì host cũng chỉ đổi một lần. Luồng là kiểm → host đổi → kiểm reply → chốt cache → notification. Giữ Busy qua callback để chặn Request lồng; đây là luật riêng của bài, không phải mọi dispatcher tự chống reentrancy. [Communication Usage](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6) giúp chọn cơ chế phù hợp.

## 4. Đặc tả dữ liệu và kết quả của OwnerPort

### 4.1. Snapshot chỉ chứa giá trị

Tạo `ST_ReadoutSnapshot`:

| Field | Kiểu Blueprint | Nghĩa trong bàn thử |
|---|---|---|
| HostId | Name | ID cố định trong một phiên, không dùng nhãn Outliner làm khóa |
| Level | Integer | Mức nguyên trong 0..3 |
| Revision | Integer | Bắt đầu 0, tăng 1 khi Level thực sự thay đổi |

Snapshot không chứa ref mesh, ref widget hay ref host. Observer biết mình đang nghe Port nào qua kết nối riêng; dữ liệu event không cấp quyền sửa host. HostId chỉ giúp đối chiếu, không thay `Is Valid` hoặc kiểm tra instance.

Tạo `E_HostReply` theo thứ tự:

```text
Unknown = giá trị đầu tiên
Applied
NoChange
NotReady
InvalidInput
Busy
```

Tạo `E_PortOutcome`:

```text
Unknown = giá trị đầu tiên
Initialized
Refreshed
Applied
NoChange
NotReady
InvalidInput
Busy
NotInitialized
UnsupportedOwner
OwnerUnavailable
Closed
ContractMismatch
```

Đây là enum do bạn tạo, không phải enum engine. Tên outcome phải xuất hiện đúng trong bảng kiểm, tránh quy tất cả về một boolean “Success”.

### 4.2. Hai function trong BPI_ReadoutHost

| Function | Input | Output | Hợp đồng |
|---|---|---|---|
| QueryReadout | Không | bReady Boolean; Snapshot struct | Không sửa Level, Revision, số lệnh hoặc phần nhìn |
| TrySetReadoutLevel | DesiredLevel Integer | Reply E_HostReply; Snapshot struct | Chỉ sửa khi ready, không bận, input hợp lệ; snapshot mô tả trạng thái trả về |

Với `Applied`, Snapshot có Level bằng DesiredLevel và Revision tăng đúng 1 so với trạng thái trước lệnh. Với `NoChange`, Level và Revision giữ nguyên. `NotReady`, `InvalidInput`, `Busy` không cấp quyền dùng output mặc định như snapshot đã xác minh.

Giao thức không có latent action, Delay, tải asset hoặc HTTP. Không mở rộng chữ ký này thành một thao tác bất đồng bộ bằng cách trả `Applied` trước rồi đổi dữ liệu sau. Nếu cần bất đồng bộ, phải bổ sung trạng thái pending, request identity và cơ chế hoàn tất riêng.

### 4.3. Public API của BPC_OwnerPort

| Function | Kết quả | Trách nhiệm |
|---|---|---|
| InitializePort | Outcome và bInitialized | Tìm Owner, kiểm Interface/readiness, lấy snapshot ban đầu |
| RequestLevel(DesiredLevel) | Outcome; bHasVerifiedReply; ReplySnapshot | Gửi đúng một lệnh hoặc từ chối có lý do |
| RefreshFromOwner | Outcome; bAvailable; Snapshot | Đọc mới trạng thái qua Interface, không yêu cầu thay Level |
| ReadCachedSnapshot | bAvailable; Snapshot | Đọc giá trị cuối đã xác minh, không gọi host |
| ClosePort | Không cần success giả định | Đóng cổng, bỏ ref/cache, gọi lại không đổi host |

Dispatcher `OnLevelChanged` có một input `Snapshot`. Chỉ phát sau reply `Applied` đã được xác minh. `NoChange`, `RefreshFromOwner` và `InitializePort` không phát event này. Người nghe cần một snapshot ban đầu riêng.

`ReadCachedSnapshot` là cache, không phải phép hỏi trạng thái live. Nếu một đường hợp lệ khác sửa host, cache chỉ được cập nhật khi Refresh hoặc lệnh kế tiếp đọc lại. Bàn thử kiểm soát đường sửa để kết quả xác định; trong dự án có nhiều nguồn cập nhật, phải thiết kế thêm notification hoặc lịch refresh theo nhu cầu.

### 4.4. Các bất biến phải giữ

1. Host là nơi duy nhất giữ Level và Revision nghiệp vụ.
2. Port không chứa cast tới hai Blueprint host.
3. Port không gửi lệnh nếu chưa khởi tạo hợp lệ.
4. Mỗi Request chỉ có tối đa một lần gọi `TrySetReadoutLevel`.
5. Event thông báo không làm đổi kết quả host vừa chấp nhận.
6. Cổng đã Closed không được mở lại bằng Initialize; mở phiên mới bằng instance mới hoặc một thiết kế reset khác đã được đặc tả.
7. Hỗ trợ Interface và readiness là hai điều kiện khác nhau.
8. Cache chưa xác minh phải đi cùng `bAvailable=false`; không hiển thị mặc định “Level 0” như dữ liệu thật.

## 5. Tạo hai host không cần chung một Blueprint cha

### 5.1. Asset và bố cục tối thiểu

Tạo hai Actor Blueprint trực tiếp từ Actor: `BP_ExhibitCard` và `BP_GuideBeacon`. Không tạo một Blueprint cha gameplay chung giữa chúng. Mỗi lớp thêm `BPC_OwnerPort` bằng Components panel; lấy ref chính xác từ biến Component có sẵn, không gọi Get All Actors Of Class để tìm “cái đầu tiên”.

| Host | ID phiên | Level đầu | Phần nhìn riêng |
|---|---|---:|---|
| Card_A : BP_ExhibitCard | CARD_A | 0 | Một tấm thông tin với Text Render |
| Beacon_B : BP_GuideBeacon | BEACON_B | 1 | Khối marker đổi chiều cao và Text Render |
| Decoy_D : BP_DecoyReadout | Không hỗ trợ | Không áp dụng | Một Cube đối chứng, có Port nhưng không thêm Interface |

Với Card, tạo SceneRoot, Body Cube và Text Render. Với Beacon, tạo SceneRoot, Body Cube, Marker Cube và Text Render; Marker dùng mobility Movable nếu bạn sẽ cập nhật transform khi chơi. Tắt physics và collision trên các mesh của ca chính. Chỉ để phần nhìn khác nhau, không thêm chuyển động nhân vật hoặc collision làm nhiễu câu hỏi về giao thức.

Đối với hai host hợp lệ, thêm `BPI_ReadoutHost` ở Class Settings → Interfaces, compile rồi triển khai đủ hai function. Đối với Decoy, cố ý không thêm Interface. Cube của Decoy nhìn giống một bảng không làm nó hỗ trợ hợp đồng.

### 5.2. Biến và PrepareHost

Hai host có các biến tương ứng:

| Biến | Mặc định runtime trước PrepareHost |
|---|---|
| bReadoutReady | false |
| bHostCommandBusy | false |
| CurrentLevel | 0 trên Card; 1 trên Beacon |
| CurrentRevision | 0 |
| HostId | CARD_A hoặc BEACON_B |

Viết `PrepareHost` làm function thường trên từng host. Function này phục vụ việc lắp ráp bàn thử; Component dùng lại không gọi nó và không biết tên nó.

```text
PrepareHost:
  nếu bReadoutReady: trả về, không reset
  nếu HostId là None hoặc CurrentLevel ngoài 0..3:
      ghi lỗi cấu hình; giữ bReadoutReady=false; kết thúc
  đặt CurrentRevision=0
  cập nhật phần nhìn từ CurrentLevel
  đặt bReadoutReady=true
```

Mặc định dữ liệu của asset là đầu vào. BeginPlay không tự gọi Request hoặc tự đoán panel đã sẵn sàng. Bộ điều khiển thử gọi PrepareHost rồi InitializePort theo đường thực thi rõ ràng. Nhờ đó ca “host chưa ready” có thể được tái hiện, không phụ thuộc thứ tự BeginPlay giữa các Actor.

### 5.3. QueryReadout không được có tác dụng phụ

Trong function Interface `QueryReadout` của từng host:

1. Đặt output `bReady=false` và Snapshot về struct rỗng trước nhánh kiểm.
2. Nếu chưa ready hoặc ID cấu hình không hợp lệ, trả các output đó.
3. Nếu ready, tạo snapshot từ ba giá trị hiện tại, đặt `bReady=true` rồi Return.
4. Không gọi PrepareHost, không tăng Revision, không đổi Text và không phát dispatcher tại đây.

Dùng một graph có đường thực thi để khi điều tra bạn thấy đúng một lượt query. Tính không thay đổi trạng thái là nghĩa của hợp đồng, không được “bù” bằng việc đánh dấu một function có tác dụng phụ là pure.

### 5.4. TrySetReadoutLevel và phần nhìn do host sở hữu

Triển khai cùng luật trong hai host, nhưng mỗi host gọi function phần nhìn riêng:

```text
TrySetReadoutLevel(DesiredLevel):
  Reply=Unknown; Snapshot=rỗng
  nếu chưa ready: Reply=NotReady; Return
  nếu bHostCommandBusy: Reply=Busy; Return
  nếu DesiredLevel <0 hoặc >3: Reply=InvalidInput; Return

  nếu DesiredLevel==CurrentLevel:
      Reply=NoChange
      Snapshot=trạng thái hiện tại
      Return

  bHostCommandBusy=true
  CurrentLevel=DesiredLevel
  CurrentRevision=CurrentRevision+1
  ApplyOwnPresentation(CurrentLevel)
  Snapshot=trạng thái hiện tại
  Reply=Applied
  bHostCommandBusy=false
  Return
```

Không clamp một input như 8 thành 3 mà vẫn trả Applied trong ca này; luật đã chọn là từ chối. Không tăng Revision cho NoChange. Không để một nhánh Return quên hạ Busy sau khi đã mở guard.

Card hiển thị text `CARD_A | level=2 | rev=1` khi Level 2 được nhận lần đầu. Beacon đặt Marker ở vị trí tương đối `(0,0,20+20×Level)` với root riêng, và hiển thị ID/Level/Revision. Level đầu của Beacon là 1 nên Marker Z=40; khi nhận Level 3, Marker Z=80. Đây là số thiết kế của bài, không suy từ kích thước Cube hoặc collision.

`ApplyOwnPresentation` chỉ đọc snapshot của chính host. Không gọi Port.RequestLevel, không phát lệnh trở lại và không đặt CurrentLevel lần nữa từ Text. Phần nhìn có thể bị thiếu hoặc chưa đạt điều kiện nghiệm thu dù luật dữ liệu đúng; không dùng ảnh đẹp thay cho việc đọc các giá trị. Cấu hình ref mesh/text phải được kiểm trước PrepareHost; nếu thiếu, giữ host chưa ready và báo rõ thay vì tiếp tục rồi nói sản phẩm đã đạt.

## 6. Xây Component dùng Owner mà không cast host

### 6.1. Biến riêng trên từng Port

Tạo Actor Component Blueprint `BPC_OwnerPort`, không phải Scene Component. Bỏ Tick vì ca chính hoạt động theo yêu cầu, không cần hỏi host mỗi frame.

| Biến | Kiểu | Mặc định |
|---|---|---|
| OwnerRef | Actor Object Reference | None |
| bBound | Boolean | false |
| bHasSnapshot | Boolean | false |
| bClosed | Boolean | false |
| bBusy | Boolean | false |
| CachedSnapshot | ST_ReadoutSnapshot | Struct mặc định |
| RequestCalls | Integer | 0 |
| HostSetCalls | Integer | 0 |
| AppliedReplies | Integer | 0 |
| EmitCount | Integer | 0 |

Các số đếm là chẩn đoán của mỗi instance Port, không phải nguồn trạng thái của host. Không public một setter để panel sửa chúng. Khi tạo hai host với hai Port, hai bộ số đếm phải tách biệt.

Tạo helper thuần `IsSnapshotWellFormed`, input Snapshot, output Boolean:

```text
HostId khác None
AND 0 <= Level <= 3
AND Revision >= 0
```

Helper này không chứng minh host hỗ trợ Interface hoặc đang ready; nó chỉ kiểm hình dạng giá trị của snapshot. Một struct trông hợp lệ nhưng đến từ object sai vẫn phải bị chặn bằng kiểm identity riêng.

Tạo helper thực thi `InvalidateBinding`: `bBound=false`, `bHasSnapshot=false`, `OwnerRef=None`, cache về struct rỗng. Nó không đổi bClosed, không reset các số đếm và không sửa host. Dùng nó khi mất Owner/readiness hoặc phát hiện reply sai hợp đồng.

### 6.2. InitializePort: kiểm khả năng trước khi tin dữ liệu

Lắp graph theo từng Return có nghĩa:

```text
InitializePort:
  output bInitialized=false; Outcome=Unknown

  nếu bClosed: Outcome=Closed; Return
  nếu bBusy: Outcome=Busy; Return

  bBusy=true
  Candidate = Get Owner [Target Self của BPC_OwnerPort]

  nếu Candidate không Is Valid:
      InvalidateBinding
      Outcome=OwnerUnavailable
      bBusy=false; Return

  nếu Candidate không Does Implement Interface BPI_ReadoutHost:
      InvalidateBinding
      Outcome=UnsupportedOwner
      bBusy=false; Return

  QueryReadout [Message, Target Candidate]
      → local Ready, local S

  nếu Ready=false:
      InvalidateBinding
      Outcome=NotReady
      bBusy=false; Return

  nếu S không WellFormed:
      InvalidateBinding
      Outcome=ContractMismatch
      bBusy=false; Return

  nếu bBound và Candidate==OwnerRef và S.HostId!=CachedSnapshot.HostId:
      InvalidateBinding
      Outcome=ContractMismatch
      bBusy=false; Return

  OwnerRef=Candidate
  CachedSnapshot=S
  bBound=true
  bHasSnapshot=true
  Outcome=Initialized
  bInitialized=true
  bBusy=false
  Return
```

Chọn `Does Implement Interface` với ref Actor Candidate và asset Interface đã tạo. Nếu phiên bản Editor cung cấp đường gọi Interface typed, vẫn phải giữ các bước xác nhận trạng thái và reply; kiểu ref không tự chứng minh phần triển khai đã đúng.

Initialize gọi lại khi chưa Closed chỉ thực hiện lại phép kiểm/query, không reset Level hoặc Revision của host và không phát OnLevelChanged. Không gán bBound=true ngay sau node Message. Cả ready lẫn snapshot phải được đọc trước.

Một host đã thêm Interface nhưng bỏ trống phần triển khai thường không thỏa readiness của bàn thử. Phải ghi “đã khai báo Interface nhưng chưa cung cấp trạng thái hợp lệ”, không đánh đồng với Actor hoàn toàn không hỗ trợ.

### 6.3. RequestLevel: kết quả phải đi từ host trở về

Ở đầu function, tạo các biến local: Before, After, HostReply, FinalOutcome và bVerified. Khởi tạo bHasVerifiedReply output=false, ReplySnapshot=rỗng. Đừng để output của một lần gọi trước làm dữ liệu cho lần sau.

Đường kiểm theo thứ tự:

1. Tăng RequestCalls đúng một lần ngay khi function được gọi.
2. Nếu Closed, trả Closed. Không giảm số đếm chỉ vì lệnh bị từ chối.
3. Nếu Busy, trả Busy. Không gọi host và không phát dispatcher.
4. Nếu chưa Bound, trả NotInitialized.
5. Kiểm Is Valid của OwnerRef, lấy lại Get Owner từ Component và so object identity. Chúng phải là cùng Actor; kiểm Interface trên đúng object đó.
6. Nếu Owner không còn hợp lệ hoặc identity sai, InvalidateBinding và trả OwnerUnavailable. Nếu mất hỗ trợ Interface, InvalidateBinding và trả UnsupportedOwner.
7. Nếu DesiredLevel ngoài 0..3, trả InvalidInput. Cache cũ vẫn là last-known snapshot, nhưng output của lệnh này không phải reply đã xác minh.
8. Mở bBusy=true; mọi Return từ đây phải hạ guard.
9. QueryReadout trên OwnerRef vào Before. Nếu chưa ready, InvalidateBinding rồi trả NotReady. Nếu snapshot sai hình dạng hoặc HostId khác ID của binding hiện tại, trả ContractMismatch sau InvalidateBinding.
10. Tăng HostSetCalls một lần, gọi TrySetReadoutLevel đúng một lần.
11. Kiểm HostReply và After theo bảng dưới.
12. Chỉ sau khi PASS, cập nhật CachedSnapshot, bHasSnapshot và các số đếm cần thiết.
13. Với Applied, giữ bBusy=true trong khi phát OnLevelChanged.
14. Hạ bBusy=false ở cuối, Return kết quả đã ghi bằng biến local.

Điểm 5 không đi qua Actor.GetOwner lần thứ hai để tìm host. Nó chỉ xác nhận Owner của Component còn là object đã được khởi tạo. Không dùng tên Actor hoặc HostId để thay phép so hai ref.

Bảng kiểm reply:

| HostReply | Điều kiện phải đúng | Port outcome | Phát OnLevelChanged? |
|---|---|---|---|
| Applied | After hợp lệ; HostId giống Before; After.Level bằng DesiredLevel; Before.Level khác DesiredLevel; After.Revision=Before.Revision+1 | Applied, verified=true | Có, đúng một lần |
| NoChange | After hợp lệ; HostId giống Before; Level bằng cả Before.Level lẫn DesiredLevel; Revision không đổi | NoChange, verified=true | Không |
| NotReady | Không công nhận Snapshot output mặc định | NotReady, verified=false; bỏ binding/cache | Không |
| InvalidInput | Không dùng Snapshot output làm dữ liệu thật | InvalidInput, verified=false | Không |
| Busy | Không có xác nhận cập nhật mới | Busy, verified=false | Không |
| Unknown hoặc nội dung không thỏa dòng tương ứng | Không suy thành success từ bool hoặc dây exec | ContractMismatch, verified=false; bỏ binding/cache | Không |

Trong fixture, Port đã kiểm input nên host bình thường không trả InvalidInput ở bước 10. Nếu điều ấy xảy ra, ghi lại vì sao hai phía không thống nhất; không sửa DesiredLevel rồi gửi lại âm thầm. Host Busy cũng là một kết quả có thể quan sát, không phải lý do loop cho đến khi được chấp nhận.

Với Applied hợp lệ: tăng AppliedReplies và EmitCount trước khi gọi dispatcher, chép After vào cache và vào output local. Với NoChange: cache được cập nhật theo After nhưng không tăng hai số này. Các số đếm khác không tăng bởi Query hoặc Initialize.

**Không thể đảm bảo rollback bằng cách phát hiện ContractMismatch.** Host có thể đã thay đổi rồi mới trả sai reply. Vì vậy dừng lượt, đọc trạng thái độc lập và kiểm tra phần triển khai; không tự đảo Level hay lặp lại một lệnh chưa hiểu kết quả. Cổng là nơi kiểm hợp đồng, không phải giao dịch có hoàn tác tự động.

### 6.4. Giữ kết quả khỏi callback gọi lồng

Sau khi cache và output local đã được chốt, một observer có thể phản ứng đồng bộ với dispatcher. Vì bBusy còn true, RequestLevel gọi lồng trả Busy ngay ở bước 3; nó vẫn tăng RequestCalls nhưng HostSetCalls không tăng.

Bất biến quan trọng:

```text
Reply của Request ngoài = kết quả host đã thực hiện
Request lồng = một yêu cầu riêng, bị từ chối Busy
Đếm event ngoài = 1
Không dùng reply của Request lồng ghi đè output local của Request ngoài
```

Trong Blueprint, biến local của function thuộc lần thực thi của function; đừng dùng một biến member `LastReply` làm cả vùng làm việc lẫn output của các lời gọi chồng nhau. Cache là member có kiểm soát, nhưng Before/After/FinalOutcome phải được phân biệt.

Nếu một callback đóng Port, ClosePort phải làm cổng đóng thực sự. Function ngoài không được khôi phục OwnerRef hoặc bBound sau khi callback trả về. Kết quả lệnh đã áp dụng vẫn là Applied; trạng thái cổng hiện tại có thể đã Closed. Fixture thường không đóng từ callback, nhưng thứ tự ghi cache trước event và không khôi phục binding sau event giữ được giới hạn đó.

### 6.5. Refresh và đọc cache có hai nghĩa khác nhau

`RefreshFromOwner` kiểm Closed, Busy, Bound và Owner identity như Request. Sau đó đặt Busy, gọi QueryReadout, kiểm readiness/hình dạng và HostId khớp binding đã xác minh. Nếu PASS, cập nhật cache, trả Refreshed và snapshot, không phát OnLevelChanged. Nếu readiness mất, bỏ binding/cache và yêu cầu Initialize lại khi host sẵn sàng.

Không dùng Refresh như vòng lặp vô hạn che lỗi. Bài gọi nó ở các điểm kiểm có mục đích; nếu thật sự cần polling trong sản phẩm, hãy chọn nhịp và ngân sách riêng.

`ReadCachedSnapshot` không gọi Interface. Nó trả Available=true chỉ khi chưa Closed, Bound, có cache và Owner còn hợp lệ, đồng thời ref Owner hiện tại của Component khớp OwnerRef. Trong callback của Applied, việc đọc cache được phép và thấy After vừa xác minh; đây không phải một Request hay Refresh lồng.

Giá trị cache hợp lệ có thể đã cũ nếu host được một đường khác cập nhật. Tên function và nhãn UI phải phản ánh nghĩa ấy. Không ghi “trạng thái live của server” lên một giá trị local chưa có giao thức mạng.

### 6.6. ClosePort và kết thúc vòng đời

ClosePort làm những việc sau, theo thứ tự:

```text
bClosed=true
bBound=false
bHasSnapshot=false
OwnerRef=None
CachedSnapshot=struct rỗng
```

Gọi lần hai không sửa host và không phát event đổi Level. Không reset RequestCalls, HostSetCalls hoặc EmitCount; các số chẩn đoán cần tồn tại để giải thích vì sao một Request sau Close bị chặn. Khi Component nhận EndPlay, gọi ClosePort; không từ hàm này gửi lệnh mới vào Owner đang kết thúc.

Cổng này không bind vào host và không sở hữu timer, nên không có một timer ẩn để dọn. Nó chỉ phát dispatcher của mình. Observer tự chịu trách nhiệm ngừng nghe; đóng một cổng không được quét Unbind All làm mất các listener mà một hệ khác vẫn đang quản lý.

Nếu động cơ tạo/hủy Component khác với bàn thử static subobject, phải thiết kế thêm thời điểm đăng ký và khởi tạo. Không suy ra rằng một Component đã có Owner là đã ready hoặc đã được đăng ký để thực hiện mọi hành vi.

## 7. Người quan sát tùy chọn và vòng đời binding

Tạo `BP_PortPanel` là một Actor nhỏ có Text Render. Panel biết kiểu public `BPC_OwnerPort` nhưng không biết hai Blueprint host. Các biến:

- PortRef: BPC_OwnerPort Object Reference.
- bListening: Boolean, mặc định false.
- EventCount và SnapshotPaintCount: Integer, mặc định 0.
- bProbeReenter: Boolean, mặc định false; chỉ bật trong lượt thử R5.
- LastPainted: ST_ReadoutSnapshot; dùng cho bằng chứng.

### 7.1. ConnectToPort không được “bind rồi hy vọng”

Viết ConnectToPort(NewPort):

1. Gọi StopListening để bỏ handler của kết nối cũ nếu có.
2. Nếu NewPort không Is Valid, để PortRef=None, hiển thị trạng thái disconnected và kết thúc.
3. Gán PortRef=NewPort, bind **đúng custom event HandlePortChanged của Panel này** vào OnLevelChanged của ref ấy.
4. Đặt bListening=true.
5. Gọi ReadCachedSnapshot. Nếu Available=true, PaintSnapshot; nếu false, hiển thị “chưa có snapshot xác minh”, không giả Level 0.
6. Không gọi RequestLevel từ bước vẽ ban đầu.

Bind trước khi lấy snapshot giúp có giao thức kết nối dễ giải thích. Với thao tác đồng bộ của fixture, không có một khoảng chờ bất đồng bộ giữa hai bước. Trong một hệ có cập nhật song song hoặc event theo hàng đợi, phải thiết kế revision/epoch và quy tắc chống snapshot cũ ghi đè; không lấy recipe ngắn này làm bảo đảm cho mọi kiến trúc.

### 7.2. Handler và PaintSnapshot

HandlePortChanged(S):

- Chỉ xử lý nếu bListening và PortRef còn hợp lệ.
- Tăng EventCount một lần.
- PaintSnapshot(S): tăng SnapshotPaintCount, lưu LastPainted, hiển thị HostId/Level/Revision.
- Trong ca bình thường, kết thúc; không yêu cầu host đổi lại.
- Nếu bProbeReenter=true trong R5, đặt cờ này false **trước**, gọi PortRef.RequestLevel(3), ghi riêng reply Busy và kết thúc.

Một Panel có thể ngừng lắng nghe nhưng vẫn là UObject hợp lệ. Vì vậy Is Valid của Panel không thay cờ trạng thái kết nối. Panel đổi Target phải hiển thị rõ HostId mới, không chỉ nhìn một số Level tình cờ bằng nhau.

### 7.3. Unbind đúng phần mình sở hữu

StopListening:

1. bListening=false trước để handler không áp một cập nhật mới lên panel đã ngắt.
2. Nếu PortRef còn Is Valid, dùng Unbind Event from OnLevelChanged với chính ref và chính HandlePortChanged đã bind.
3. Bỏ PortRef, bỏ LastPainted dùng cho hiển thị và vẽ nhãn disconnected.
4. Không tăng SnapshotPaintCount cho nhãn disconnected; số này chỉ đếm lần vẽ snapshot thật.

Trong EndPlay của Panel, gọi StopListening. Khi chuyển từ A sang B, luôn ngắt A trước rồi mới nối B. Không dùng Unbind All Events để tiện tay, vì Port_A có thể còn Audit listener của bộ điều khiển thử. [Binding and Unbinding Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6) mô tả event list và ảnh hưởng của việc tháo listener; recipe ở đây luôn giữ ref của từng instance.

Trong Blueprint, lưu đúng delegate/cùng custom event được dùng lúc bind. Nếu bạn dùng Create Event trong function, phải trỏ về cùng function signature và đúng object Panel khi unbind; đừng tạo một custom event khác chỉ có tên gần giống rồi nghĩ đã ngắt handler cũ.

## 8. Sản phẩm mẫu: OwnerPortLab từ baseline tới kết quả

### 8.1. Danh mục và trách nhiệm

| Asset | Loại | Trách nhiệm |
|---|---|---|
| ST_ReadoutSnapshot | Struct | Dữ liệu giá trị |
| E_HostReply | Enum | Kết quả host |
| E_PortOutcome | Enum | Kết quả cổng |
| BPI_ReadoutHost | Blueprint Interface | Hai chữ ký có output |
| BPC_OwnerPort | Actor Component | Owner lookup, kiểm hợp đồng, cổng/notification |
| BP_ExhibitCard | Actor Blueprint | Host A, text |
| BP_GuideBeacon | Actor Blueprint | Host B, marker |
| BP_DecoyReadout | Actor Blueprint | Đối chứng không Interface |
| BP_PortPanel | Actor Blueprint | Observer tùy chọn |
| BP_OwnerProbe | Actor Blueprint | Actor Owner đối chứng, không triển khai Interface |
| BP_DisplayPlatform | Actor Blueprint | Nền attachment có SceneRoot |
| L_OwnerPortLab | Level | Lắp đặt ref và chọn lượt thử |

Tạo Card_A, Beacon_B, Decoy_D, Panel_U, Driver_C và Platform_P trong Level. Các ref dùng trong bộ điều khiển được kéo trực tiếp từ instance đặt trong Level. Kiểm tra tên trên đầu Details để không gán asset class vào một ô cần ref instance.

Bộ điều khiển có thể nằm trong Level Blueprint để nối rõ các đối tượng. Nó được phép biết Card và Beacon khi gọi PrepareHost; đây là **composition root của bàn thử**, không phải dependency bị giấu trong Component dùng lại. Không đưa những ref cụ thể ấy trở vào BPC.

### 8.2. Giao thức baseline

Mỗi lượt bắt đầu PIE mới và chỉ chạy nhánh của lượt đã chọn:

1. Các host giữ mặc định CurrentLevel: A=0, B=1; Revision=0; ready=false.
2. Các Port chưa Closed, chưa Bound, mọi số đếm bằng 0.
3. Panel chưa nghe; EventCount=0, SnapshotPaintCount=0.
4. Trừ R2 được mô tả khác, bộ điều khiển gọi PrepareHost A, PrepareHost B.
5. InitializePort Port_A và Port_B; ghi outcome Initialized và snapshot. Initialize Port_D để có UnsupportedOwner khi lượt cần đối chứng.
6. Không có BeginPlay khác tự phát Request, không Tick tự đổi Level, không graph test còn nối ở một nhánh cũ.
7. Connect Panel tới Port cần quan sát nếu lượt chỉ định; snapshot đầu không tăng EventCount.

Tạo một biến CaseId trong Level Blueprint hoặc một selector điều khiển nhánh; không nối cả sáu lượt sau nhau. Không dùng Reset trong cùng phiên để xóa các bằng chứng mà chưa đặc tả. Dừng PIE rồi chạy lại là cách đơn giản nhất để giữ baseline của bài.

### 8.3. R1: hai host, một API, dữ liệu độc lập

Sau baseline, Panel_U nghe Port_A.

| Bước | Lời gọi | Outcome kỳ vọng | Snapshot xác minh |
|---|---|---|---|
| 1 | Port_A.RequestLevel(2) | Applied | CARD_A, 2, 1 |
| 2 | Port_A.RequestLevel(2) | NoChange | CARD_A, 2, 1 |
| 3 | Port_A.RequestLevel(-1) | InvalidInput | bHasVerifiedReply=false |
| 4 | Port_B.RequestLevel(3) | Applied | BEACON_B, 3, 1 |

Cuối R1:

| Chỉ số | Port_A | Port_B |
|---|---:|---:|
| RequestCalls | 3 | 1 |
| HostSetCalls | 2 | 1 |
| AppliedReplies | 1 | 1 |
| EmitCount | 1 | 1 |
| Level host | 2 | 3 |
| Revision host | 1 | 1 |

Panel_U nhận một event đổi Level, không nhận event của B. SnapshotPaintCount của panel là 2: một snapshot đầu A0/0 và một snapshot A2/1. Marker của B ở relative Z=80 theo công thức phần nhìn, còn text của A ghi CARD_A/2/1. Không suy ra điều gì về replication hoặc packaged build từ kết quả PIE này.

### 8.4. R2: chưa ready và không hỗ trợ không được trông như success

Lượt này thay baseline: **chưa gọi PrepareHost A**. B có thể được Prepare bình thường nhưng không được phát lệnh trong lượt.

| Bước | Hành động | Kết quả kỳ vọng |
|---|---|---|
| 1 | Initialize Port_A khi A chưa ready | NotReady; bInitialized=false; cache unavailable |
| 2 | RequestLevel(2) trên Port_A | NotInitialized; không gọi TrySet |
| 3 | Gọi PrepareHost A rồi Initialize Port_A | Initialized; A0/0 |
| 4 | RequestLevel(2) trên Port_A | Applied; A2/1 |
| 5 | Initialize Port_D trên Decoy | UnsupportedOwner |
| 6 | RequestLevel(1) trên Port_D | NotInitialized; không gọi host |

Port_A có RequestCalls=2, HostSetCalls=1, AppliedReplies=1. Port_D có RequestCalls=1, HostSetCalls=0, EmitCount=0. Text mặc định trên Decoy không phải dữ liệu nghiệp vụ.

Không “sửa” R2 bằng cách để Component gọi PrepareHost qua cast. Mục tiêu là thấy readiness được truyền bằng hợp đồng; việc ai chuẩn bị host thuộc phía lắp ráp.

### 8.5. R3: thay Actor Owner và attachment không đổi host của Component

Từ baseline mới:

1. Dùng Set Owner, Target Card_A, New Owner Driver_C. Driver_C không triển khai BPI_ReadoutHost.
2. Gắn root Card_A vào SceneRoot của Platform_P bằng Keep World để lượt này không cố ý đổi vị trí.
3. Ghi ba ref riêng: Port_A.GetOwner; Card_A.GetOwner; Card_A.SceneRoot.GetAttachParent.
4. Gọi Port_A.RequestLevel(3).
5. Đọc lại snapshot, CurrentLevel và CurrentRevision của A và B.

Bộ bằng chứng kỳ vọng:

| Quan hệ | Kết quả |
|---|---|
| Owner của Port_A | Card_A |
| Actor Owner của Card_A | Driver_C |
| Attachment parent của root Card_A | SceneRoot của Platform_P |
| Owner của parent Component | Platform_P |
| Snapshot sau yêu cầu | CARD_A, 3, 1 |
| Host B đối chứng | BEACON_B, 1, 0 |

Nếu Port đi tới Driver_C hoặc Platform_P để gọi Interface, bạn đang đi sai đường chứ không phải Interface “không linh hoạt”. Không cần sửa hai Actor đối chứng để chúng hỗ trợ giao thức; sửa Target/đường tra cứu tại cổng.

Ca này không kiểm network ownership, physics welding hoặc tất cả attachment rules. Chỉ giữ đủ thay đổi để phân biệt identity.

### 8.6. R4: chuyển observer và giữ listener khác

Từ baseline mới, tạo thêm handler `Audit_A` trong Level Blueprint bind cụ thể vào Port_A.OnLevelChanged. Audit chỉ tăng AuditCount_A, không gọi bất cứ lệnh nào.

| Bước | Thao tác | Panel nhận gì? |
|---|---|---|
| 1 | Panel.ConnectToPort(Port_A) | Snapshot CARD_A/0/0 |
| 2 | A.RequestLevel(1) | Event CARD_A/1/1 |
| 3 | Panel.ConnectToPort(Port_B) | Ngắt riêng A rồi vẽ BEACON_B/1/0 |
| 4 | A.RequestLevel(2) | Không nhận event A |
| 5 | B.RequestLevel(3) | Event BEACON_B/3/1 |

Cuối lượt, Panel.EventCount=2, SnapshotPaintCount=4, LastPainted là B3/1. AuditCount_A=2 vì Audit nghe cả hai Applied của A. A có Level2/Revision2, B có Level3/Revision1. Giữ hai revision độc lập; không cộng thành một revision của toàn Level.

Nếu AuditCount_A chỉ còn 1, kiểm tra StopListening có dùng Unbind All hay không. Nếu panel vẽ A ở bước 4, kiểm tra target/delegate lúc unbind. Nếu chỉ hiển thị số “1” ở bước 3, bạn chưa có bằng chứng panel đã đổi sang B.

### 8.7. R5: callback gọi lại phải bị chặn có thể giải thích

Từ baseline mới, nối Panel tới A và bật bProbeReenter đúng một lần. Gọi A.RequestLevel(2). Trong callback của Applied, panel hạ bProbeReenter rồi thử A.RequestLevel(3).

Kết quả suy ra:

| Dữ kiện | Kỳ vọng |
|---|---|
| Lệnh ngoài | Applied, CARD_A/2/1 |
| Lệnh lồng | Busy, verified=false |
| RequestCalls của A | 2 |
| HostSetCalls của A | 1 |
| AppliedReplies / EmitCount của A | 1 / 1 |
| EventCount của panel | 1 |
| Host cuối | Level2, Revision1 |

Không đặt một Delay để tình cờ né vòng lặp rồi báo đã xử lý reentrancy. Ca này cố ý là gọi đồng bộ, và Busy chỉ chặn lời gọi lồng trong giao thức ấy. Nó không phải lock đa luồng hoặc giải pháp chống lặp yêu cầu qua mạng.

### 8.8. R6: đóng cổng không đồng nghĩa hủy host

Từ baseline mới, Panel nghe A:

1. A.RequestLevel(1): Applied, A1/1.
2. Panel.StopListening: bỏ đúng handler và hiển thị disconnected.
3. ClosePort A hai lần.
4. A.RequestLevel(3): Closed, không gọi host.
5. ReadCachedSnapshot: Available=false.
6. Đọc host A bằng điểm kiểm riêng của bàn thử: vẫn Level1/Revision1.

A có RequestCalls=2, HostSetCalls=1, AppliedReplies=1, EmitCount=1. Host A có thể vẫn Is Valid, nhưng cổng đã đóng. InitializePort sau Close trả Closed; không mở lại âm thầm rồi gửi yêu cầu cũ.

Sau đó Stop PIE để quan sát EndPlay nếu bạn đang kiểm thêm. Trật tự log EndPlay giữa các Actor không phải điều kiện chứng minh R6; không dereference một object đã mất tính hợp lệ để cố hoàn thành một bảng log. Lượt PIE mới có baseline mới, không chứng minh game đã lưu Level1 vào đĩa.


## 9. Luồng điều khiển và lý do thiết kế

```mermaid
flowchart TD
    A["Request: tăng số yêu cầu"] --> B{"Closed hoặc Busy?"}
    B -- Có --> X["Trả lỗi, không gọi host"]
    B -- Không --> C{"Bound và Owner đúng?"}
    C -- Không --> Y["Bỏ binding/cache khi cần, trả lỗi"]
    C -- Có --> D{"Input trong 0..3?"}
    D -- Không --> Z["InvalidInput"]
    D -- Có --> E["Mở Busy, query Before"]
    E --> F{"Ready và snapshot hợp lệ?"}
    F -- Không --> Y
    F -- Có --> G["Gọi TrySet đúng một lần"]
    G --> H{"Reply và After khớp Before?"}
    H -- Không --> I["ContractMismatch, dừng điều tra"]
    H -- Có --> J["Chốt cache và output local"]
    J --> K{"Applied?"}
    K -- Có --> L["Phát event khi vẫn Busy"]
    K -- Không --> M["NoChange, không phát"]
    L --> N["Hạ Busy, Return"]
    M --> N
```

Ba quyết định đáng giữ:

1. **GetOwner cho identity, Interface cho capability.** Cách này không cần gán host thủ công hoặc suy từ attachment, nhưng vẫn từ chối một host không hỗ trợ.
2. **Host sở hữu state, Port giữ cache có nhãn.** Card và Beacon thay phần nhìn riêng; Component không cần biết cây mesh/text bên trong. Cache không được gọi là trạng thái live.
3. **Thông báo đi sau mutation, guard còn mở khi callback chạy.** Không có observer thì lệnh vẫn đúng; có nhiều observer cũng không tăng số lần mutation. Lời gọi lồng được trả Busy thay vì tạo vòng phản hồi.

Unknown/NotReady trước mutation khác ContractMismatch sau TrySet. Ở ca sau, host có thể đã đổi; không tự retry, tự đặt Revision hoặc rollback cho đẹp bảng. Thu Before, input, reply, After và state đọc độc lập rồi kiểm phần triển khai. Nếu đổi sang tải bất đồng bộ hoặc có nhiều nguồn tự sửa host, giao thức hiện tại phải được thiết kế lại, không chỉ thêm Delay.

## 10. Sản phẩm bàn giao và tiêu chí chấp nhận

Giao cùng map, các asset và bảng sáu lượt. Mỗi lượt ghi phiên bản engine, CaseId, ref instance, Expected, Observed và Status. Ảnh Class Settings/graph chứng minh cấu hình, không thay số liệu quan sát.

Phiếu chưa chạy mẫu:

```json
{
  "fixture": "OwnerPortLab",
  "map": "/Game/OwnerPortLab/L_OwnerPortLab",
  "scope": "single player, synchronous, game thread",
  "executionStatus": "NOT RUN",
  "runStatus": {"R1": "NOT RUN", "R2": "NOT RUN", "R3": "NOT RUN", "R4": "NOT RUN", "R5": "NOT RUN", "R6": "NOT RUN"},
  "R1": {
    "expectedA": {"level": 2, "revision": 1, "requests": 3, "hostSets": 2, "emits": 1},
    "expectedB": {"level": 3, "revision": 1, "requests": 1, "hostSets": 1, "emits": 1},
    "observed": null
  },
  "R2": {
    "expectedA": {"initialInitialize": "NotReady", "firstRequest": "NotInitialized", "afterPrepare": "Initialized", "finalLevel": 2, "finalRevision": 1, "requests": 2, "hostSets": 1},
    "expectedDecoy": {"initialize": "UnsupportedOwner", "request": "NotInitialized", "hostSets": 0, "emits": 0},
    "observed": null
  },
  "R3": {
    "expectedComponentOwner": "Card_A",
    "expectedActorOwner": "Driver_C",
    "expectedAttachParent": "Platform_P.SceneRoot",
    "expectedA": {"hostId": "CARD_A", "level": 3, "revision": 1},
    "expectedUnchangedB": {"hostId": "BEACON_B", "level": 1, "revision": 0},
    "observed": null
  },
  "R4": {
    "expectedPanelEvents": 2,
    "expectedSnapshotPaints": 4,
    "expectedAuditEventsA": 2,
    "observed": null
  },
  "R5": {
    "expectedOuter": "Applied",
    "expectedNested": "Busy",
    "expectedHostSets": 1,
    "observed": null
  },
  "R6": {
    "expectedAfterClose": "Closed",
    "expectedCachedAvailable": false,
    "expectedHostLevel": 1,
    "expectedHostRevision": 1,
    "observed": null
  }
}
```

### 10.1. Cổng nghiệm thu theo từng lượt

Đối chiếu đúng ref, session và thứ tự của mỗi lượt, không nối R1–R6 thành một phiên. Các ô Expected của phiếu là dữ kiện thiết kế; Observed chỉ được điền từ lần chạy thật. Bảng sau chỉ ra điều cần chứng minh, không phải biên bản PASS đã thực hiện.

| Cổng | Given — điều kiện đầu | When — thao tác | Then — bằng chứng cần đối chiếu |
|---|---|---|---|
| OP-G0 | Đủ asset mục 8.1, hai host trực tiếp từ Actor và Decoy không Interface | Compile, đọc graph/Component ref và khóa CaseId | BPC không cast hai host hoặc truy cập mesh/text cụ thể; thiếu ref, sai signature hay lỗi compile thì BLOCKED, chưa chạy R1 |
| OP-G1 | Baseline R1, panel nghe A | Thực hiện đúng bốn Request mục 8.3 | A ở 2/1 với requests=3, hostSets=2, emits=1; B ở 3/1 với 1/1/1; panel có 1 event và 2 snapshot paints, không nhận event B |
| OP-G2 | R2 chưa Prepare A; Decoy không hỗ trợ | Thử trước readiness, Prepare rồi thử lại, sau đó thử Decoy | Trước Prepare không có setter; sau Prepare A đạt 2/1; Decoy UnsupportedOwner rồi NotInitialized, hostSets=0 và emits=0; không dùng text mặc định làm success |
| OP-G3 | Baseline R3, Driver_C và Platform_P là hai đối chứng | Đổi Actor Owner, attach root rồi Request A=3 | Lưu ba ref riêng khớp bảng 8.5; Component Owner vẫn Card_A, A3/1, B1/0; mọi ref lookup sai phải được xử lý trước khi công nhận kết quả |
| OP-G4 | Baseline R4, Audit_A nghe Port_A độc lập | Panel chuyển A→B, rồi A và B tiếp tục thay đổi | Panel events=2, paints=4, LastPainted B3/1; Audit_A=2, A2/2 và B3/1; mất Audit hoặc nhận nhầm A là FAIL, không dùng Unbind All để sửa |
| OP-G5 | Baseline R5, cờ reenter chỉ bật một lần | Request ngoài A=2 kích callback thử A=3 | Ngoài Applied, lồng Busy/verified=false; requests=2 nhưng hostSets=1, emit=1, A2/1; giữ riêng output hai lần gọi |
| OP-G6 | Baseline R6, A đã nhận 1 | Ngắt panel, Close hai lần rồi Request 3 và đọc cache | Request sau Close là Closed; cache unavailable, A vẫn1/1; requests=2 và hostSets=1; ref Actor còn sống không được mở lại cổng |
| OP-G7 | Một reply không thỏa bảng 6.3 hoặc dữ kiện của một cổng không khớp | Kiểm Before, input, reply, After và state độc lập | Giữ FAIL cùng bằng chứng; reply sai trả ContractMismatch, không phát event và không retry/rollback mù. Thiếu điều kiện đo là BLOCKED; chưa chạy giữ NOT RUN |

Chỉ chốt bài thực hành của mình khi OP-G0–G6 có quan sát phù hợp và nhánh sai hợp đồng đã được đối chiếu bằng bảng quyết định hoặc lượt thử riêng có ghi rõ cách tạo lỗi. Không cố ý làm hỏng asset nguồn để ép có FAIL. Nếu host đã bị gọi trước khi phát hiện reply sai, lưu trạng thái thực tế và dừng điều tra; một bảng đẹp không chứng minh đã hoàn tác.

`null` nghĩa chưa có quan sát, không phải 0. Nghiệm thu khi:

- Hai host trực tiếp từ Actor dùng cùng Component, không thêm cast host vào BPC.
- R1 đúng state và số đếm riêng; R2 không cấp snapshot/success giả.
- R3 có ba loại ref độc lập, không chỉ ảnh cây Outliner.
- R4 panel ngắt riêng handler nhưng Audit vẫn nhận đủ hai thay đổi của A.
- R5 có hai Request nhưng một hostSet; R6 cổng Closed dù host còn sống.
- Query, phần nhìn và callback không tạo một đường mutation khác.
- Lỗi reply hoặc cấu hình giữ FAIL/BLOCKED; chưa chạy giữ NOT RUN.
- PIE mới tái lập baseline; không coi đó là bằng chứng đã chạy packaged build hoặc đã đo hiệu năng.

## 11. Giới hạn của ref, Interface và observer

[Is Valid](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid) kiểm object có thể dùng theo engine, không thay readiness, Closed hay capability. Trang node hiện mở theo 5.9; đối chiếu bản cài. Actor sống nhưng Port đóng không mâu thuẫn.

Message gửi tới Actor không tự tìm mọi Component bên trong để gọi thay. Nếu capability nằm trên provider Component, chọn một trong hai cách: Actor triển khai Interface và forward có kiểm soát, hoặc truyền ref provider qua giao thức cấu hình rõ ràng. Đừng lấy Component đầu tiên khi có nhiều provider rồi báo thành công.

Một cast cụ thể có thể hợp lý cho API chuyên biệt; mục tiêu ở đây là bỏ hiểu biết về hai lớp host khỏi Component dùng lại, không cấm mọi ref concrete. Composition root vẫn phải chọn đối tượng. Interface/struct cũng là dependency asset; không hứa tự giảm loading hay dung lượng.

Actor Owner không làm Interface local thành RPC. Async/mạng cần authority, request/session identity và kết quả hoàn tất riêng. Unbind cũng không hủy công việc mà listener đã tự lên lịch; observer phải có cờ đóng hoặc generation nếu cần. Không đưa ref tùy ý sang một thread khác rồi áp dụng recipe Blueprint đồng bộ như bảo đảm an toàn.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Hệ quả / nguyên nhân cần kiểm | Cách sửa và bằng chứng |
|---|---|---|
| Port tìm Driver_C hoặc Platform_P | Nhầm Actor Owner hoặc attachment với Component Owner | R3 ghi Target type và ba ref; không thêm Interface lên object sai để che lỗi |
| Dây exec qua Message được coi là success | Target không hỗ trợ có thể bị bỏ qua im lặng | Kiểm validity, Implements, readiness và reply; chạy Decoy |
| Interface có nhưng output mặc định | Phần triển khai chưa đủ, dữ liệu rỗng bị dùng như thật | Unknown đầu enum; mọi Return có output và snapshot check |
| Query tăng Revision | Đọc làm mutation, sai số đếm | Tách query khỏi setter và phần nhìn; query hai lần không đổi host |
| NoChange vẫn phát event | UI/audit đếm thừa chuyển đổi | R1 A có 2 hostSet nhưng chỉ 1 emit |
| Cache được gọi là live | Hiển thị dữ liệu cũ như hiện tại | Đặt tên last-known, Refresh có mục đích và ghi nguồn dữ liệu |
| BPC thêm cast cho mỗi host | Dùng lại bằng danh sách ngoại lệ, biết chi tiết mesh/text | Đẩy khác biệt vào phần triển khai Interface của host |
| Panel unbind sai ref/delegate | Event A còn vẽ sau chuyển B | Lưu ref cũ, ngắt cùng handler rồi đổi Target |
| Dùng Unbind All cho tiện | Mất listener của hệ khác | R4 AuditCount_A vẫn bằng 2 sau khi panel chuyển |
| Observer gọi lồng không guard | Vòng phản hồi hoặc output ngoài bị ghi đè | Giữ Busy qua dispatcher, dùng local outputs; R5 hostSet=1 |
| Close chỉ bỏ OwnerRef | Cache/Initialize có thể mở lại đường dùng cũ | Closed terminal, cache unavailable và Request sau Close bị chặn |
| Retry ngay khi ContractMismatch | Host có thể đã đổi; lần gửi mới che bằng chứng | Dừng, đọc host độc lập, không sửa state/Revision mù |
| Tìm host bằng tên/cái đầu tiên | Nhầm instance hoặc World | GetOwner và ref lắp ráp cụ thể; HostId không thay ref validity |
| Is Valid được coi là ready | Object sống nhưng không được dùng | Kiểm riêng Closed, Bound, Interface, Ready và input |

## 13. Bài thực hành

Mỗi bài có dữ kiện riêng, không nối state từ lượt thực hành trước.

**Bài 1 — Identity.** Panel_K sở hữu Port_K; root Panel_K gắn vào SceneRoot của Stand_S; Actor Owner của Panel_K là Manager_M. Chỉ Panel_K hỗ trợ Interface. Viết kết quả ba phép tra cứu tương ứng và Target Query đúng. Thêm Interface lên Manager_M có sửa nguyên nhân của đường lookup sai không?

**Bài 2 — Xác nhận giả.** Deco_X không triển khai Interface. Graph gửi Message, dùng enum có Applied ở đầu rồi thấy exec đi tiếp nên hiện thành công. Thiết kế ba điểm kiểm tối thiểu. Vì sao chỉ đổi enum hoặc chỉ kiểm ref khác None đều chưa đủ?

**Bài 3 — Số đếm.** Host H ready, Level2/Revision4; Port initialized, counters=0, observer vẽ snapshot đầu một lần. Gọi lần lượt 2, 0, 7, 3 với miền 0..3. Điền outcome/state từng bước, RequestCalls, HostSetCalls, EmitCount, EventCount và SnapshotPaintCount cuối lượt.

**Bài 4 — Reply sai.** Before=K/1/5, DesiredLevel=2, HostReply=Applied, After=K/2/8. Chỉ ra vi phạm, quyết định có phát event không và bằng chứng cần giữ. Có được tự đặt Revision về 5 rồi retry không?

**Bài 5 — Callback.** Host V bắt đầu 0/0, counters=0. Ngoài gọi Request(1); callback đầu tiên hạ cờ thử rồi gọi Request(3) khi Busy còn true. Tính hai outcomes/state/counters. Trong sản phẩm bình thường, sửa handler tối thiểu thế nào để chỉ trình bày?

**Bài 6 — Provider.** Host_Z không triển khai Interface nhưng Provider_Z bên trong có. Port gọi Message vào GetOwner rồi mong provider tự nhận. Đề xuất hai kiến trúc hợp lệ không phụ thuộc lớp host cụ thể; nêu Target, xử lý thiếu/nhiều provider và cách kiểm bằng reply/state thay vì ảnh text.

## 14. Câu hỏi tự kiểm tra

1. Owner hợp lệ có đồng nghĩa host ready không?
2. Tại sao Interface có output vẫn cần Unknown và kiểm readiness?
3. Dispatcher có phải phiếu chấp thuận duy nhất của lệnh không?
4. Interface có xóa mọi ref concrete/dependency package không?
5. Vì sao cache đọc được trong callback nhưng Refresh lồng bị Busy?
6. Port Closed nhưng Actor Is Valid có mâu thuẫn không?
7. Level Blueprint biết hai host cụ thể có phá mục tiêu dùng lại của BPC không?
8. Interface local có tự trở thành yêu cầu server được xác nhận không?

<details>
<summary>Gợi ý đối chiếu sáu bài thực hành</summary>

**Bài 1.** Port_K.GetOwner=Panel_K; Panel_K.GetOwner=Manager_M; root.GetAttachParent=Stand_S.SceneRoot. Gửi Query tới Panel_K. Thêm Interface lên Manager_M chỉ làm lookup sai có vẻ chạy được; cần sửa Target/đường đi.

**Bài 2.** Kiểm Is Valid của Target, kiểm Implements đúng Interface, rồi kiểm readiness/outcome/snapshot. Unknown giúp bắt output bị bỏ sót nhưng không thay capability; ref tồn tại không đảm bảo hỗ trợ hoặc ready.

**Bài 3.**

| Request | Outcome | Level/Revision sau | HostSet | Event |
|---|---|---|---|---|
| 2 | NoChange | 2/4 | Có | Không |
| 0 | Applied | 0/5 | Có | Có |
| 7 | InvalidInput | 0/5 | Không | Không |
| 3 | Applied | 3/6 | Có | Có |

Cuối lượt RequestCalls=4, HostSetCalls=3, EmitCount=2, EventCount=2, SnapshotPaintCount=3. Ba lần vẽ là snapshot đầu và hai Applied; NoChange vẫn gọi host setter nhưng không đổi state.

**Bài 4.** Revision sau phải là 6, không phải 8. Port trả ContractMismatch, verified=false, bỏ binding/cache và không phát event. Không tự rollback/retry vì host đã được gọi. Giữ Before/input/reply/After, ref/HostId, session/CaseId và state đọc độc lập để điều tra.

**Bài 5.** Ngoài Applied với V/1/1, lồng Busy. RequestCalls=2, HostSetCalls=1, EmitCount=1. Bỏ Request khỏi handler bình thường, chỉ PaintSnapshot; ý định mới của người dùng đi từ luồng input riêng.

**Bài 6.** Actor triển khai và forward có kiểm soát: Target là Actor, phần triển khai báo provider thiếu/mơ hồ. Hoặc Port được cấu hình ref provider rõ ràng: Target là Provider_Z, kiểm capability/identity của chính nó. Không âm thầm chọn cái đầu tiên. Cả hai cần ca thiếu/nhiều provider và NotReady/reply sai, kiểm state thay vì chỉ chữ trên màn hình.

</details>

<details>
<summary>Gợi ý trả lời tám câu tự kiểm tra</summary>

1. **Không:** ownership/validity khác readiness; R2 có Actor sống nhưng chưa Prepare.
2. **Output không tự là bằng chứng:** một nhánh chưa triển khai có thể để mặc định. Kiểm Unknown, Ready và bất biến dữ liệu.
3. **Không:** không có listener thì host vẫn phải xử lý đúng. Notification chỉ đi sau kết quả đã xác minh.
4. **Không:** Interface/struct cũng là dependency; nơi lắp ráp vẫn biết ref concrete. Không hứa tự giảm loading.
5. **Khác operation:** cache không gọi host, đã chốt trước event; Refresh là tương tác mới nên chịu Busy.
6. **Không:** Closed là trạng thái sử dụng của cổng, không phải tuyên bố host đã bị hủy.
7. **Không:** composition root phải chọn đối tượng; chi tiết ấy không được giấu trong BPC dùng lại.
8. **Không:** authority, RPC và xác nhận mạng phải được thiết kế riêng; bài chỉ có kết quả local.

</details>

## 15. Checklist nghiệm thu OwnerPort

- [ ] Ghi đúng Target type/ref của GetOwner và phân biệt ba quan hệ bằng R3.
- [ ] BPC không cast Card/Beacon hoặc truy cập mesh/text cụ thể.
- [ ] Host triển khai đủ chữ ký, Unknown mặc định và output mọi nhánh.
- [ ] Initialize kiểm readiness, không gọi Prepare thay host.
- [ ] Query không mutation; Revision chỉ tăng khi Level đổi.
- [ ] Request gọi host setter tối đa một lần và giữ output local qua callback.
- [ ] NoChange/input từ chối không phát event; cache có nhãn last-known.
- [ ] Panel ngắt đúng handler, Audit giữ đủ event ở R4.
- [ ] R5 hai Request/một hostSet; không dùng Delay né ca reentrancy.
- [ ] Close gọi lại an toàn, cache unavailable và Request sau Close bị chặn.
- [ ] ContractMismatch không bị retry/rollback mù.
- [ ] Mỗi lượt độc lập, Observed/Status đúng thực tế; chưa chạy giữ NOT RUN.
- [ ] Không coi PIE là bằng chứng đã kiểm mạng, packaged build hay hiệu năng.

Thử một host thứ ba có cùng nghĩa Level nhưng phần nhìn khác. Nếu phải thêm cast/kiểm tên vào BPC, xem lại hợp đồng trước khi mở rộng.

## Tài liệu tham khảo

- [Component GetOwner — API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/GetOwner?application_version=5.5): identity Actor sở hữu Component.
- [Actor GetOwner — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/GetOwner/1?application_version=5.5): quan hệ Actor Owner riêng.
- [Implement Interface — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/implementing-blueprint-interfaces-in-unreal-engine?application_version=5.6): cách gọi/triển khai và Message thất bại im lặng.
- [Blueprint Communication Usage — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6): chọn cơ chế theo nhu cầu.
- [Event Dispatchers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6): notification và input.
- [Binding and Unbinding Events — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6): quản lý handler; các nguồn Components, Interface, SceneComponent, Set Owner và Is Valid được dẫn cạnh phần lý thuyết liên quan.
