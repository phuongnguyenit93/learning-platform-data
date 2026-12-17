# Thiết kế một công tắc có trạng thái và phản hồi rõ ràng

> **Trọng tâm bài học:** Thiết kế công tắc có một nơi giữ trạng thái, nhiều nguồn yêu cầu nhưng phản hồi luôn đọc từ dữ liệu đã được chấp nhận. **Nguyên tắc cốt lõi:** phân biệt ý định Set với Toggle, kiểm quyền trước cập nhật và khởi tạo phần nhìn bằng snapshot; không lấy số lần nhận input hoặc một ảnh đèn sáng làm bằng chứng đã có chuyển đổi đúng.

Một công tắc trong trò chơi không chỉ là một phím làm đèn đổi màu. Người chơi cần biết nó đang bật hay tắt, có nhận thao tác không và vì sao một lần nhấn có thể không đổi kết quả. Người làm nội dung cũng cần đổi màu, vị trí tay gạt hoặc câu chữ mà không vô tình tạo thêm một đường thay trạng thái.

Bài này xây một công tắc đèn cho khu trưng bày bằng Blueprint Actor. Phần quan trọng là hợp đồng giữa yêu cầu, trạng thái và phản hồi: một nơi giữ sự thật, mọi nguồn thao tác đi qua cùng quy tắc, phần nhìn chỉ biểu diễn dữ liệu đã được chấp nhận. Các bảng kết quả dưới đây là suy luận từ đặc tả để người học đối chiếu, không phải báo cáo đã chạy Unreal Engine.

## Mục tiêu học tập

Sau khi tự thực hiện bài, bạn có thể:

1. Phân biệt trạng thái bật/tắt với khả năng nhận thao tác và trạng thái hiển thị.
2. Tạo một Actor có API đặt trạng thái, đảo trạng thái và đọc trạng thái với hợp đồng rõ ràng.
3. Dựng phản hồi bằng ánh sáng, vị trí tay gạt và chữ, không phụ thuộc duy nhất vào màu.
4. Chứng minh lệnh đặt trạng thái lặp lại không tạo chuyển đổi hoặc thông báo lặp.
5. Kiểm tra hai nguồn yêu cầu, hai instance và một callback có nguy cơ gọi ngược.
6. Bàn giao bảng dự đoán, bằng chứng quan sát và phần chưa kiểm tra mà không gộp chúng thành “đã đạt”.

## 1. Bắt đầu bằng hợp đồng, chưa bắt đầu bằng FlipFlop

### 1.1. Ba câu hỏi cho mỗi lần thao tác

Một yêu cầu thay công tắc phải trả lời ba câu hỏi riêng:

- **Ý định là gì?** Muốn bật, muốn tắt hay muốn đảo trạng thái hiện tại?
- **Có được phép thực hiện không?** Actor đã khởi tạo chưa, có bị khóa hoặc đang xử lý lệnh khác không?
- **Điều gì thật sự thay đổi?** Giá trị đã khác, hay yêu cầu chỉ lặp lại trạng thái đang có?

Nếu trộn ba câu hỏi thành “cứ nhấn là chạy hiệu ứng”, bạn sẽ khó xử lý một bảng điều khiển khác cùng bật đèn, việc khôi phục giao diện hoặc hai đường input vô tình gọi cùng lúc.

Trong bài, công tắc điều khiển **đèn trình bày nằm trong chính Actor**. Không có mạng, lưu tiến trình, thiết bị điện thật hay quyền điều khiển ngoài trò chơi. Từ “chủ sở hữu trạng thái” ở đây nói về thiết kế local của một instance, không có nghĩa là đã triển khai server authority hoặc replication.

### 1.2. Một ví dụ cho thấy Toggle không thay cho Set

Giả sử đèn đang tắt:

| Thứ tự | Lệnh | Trạng thái sau lệnh |
|---:|---|---|
| 1 | SetOn(true) | Bật |
| 2 | SetOn(true) | Vẫn bật |
| 3 | Toggle | Tắt |
| 4 | Toggle | Bật |

Hai yêu cầu “hãy bật” nên dẫn tới một kết quả bật. Hai yêu cầu “hãy đảo” là hai thao tác có nghĩa khác nhau, nên có thể đưa trạng thái trở lại điểm đầu.

Vì vậy, một nguồn gửi lại ý định cũ nên dùng **Set**, không tự đổi nó thành Toggle. Trong bài, lệnh Set lặp với cùng giá trị không tăng số lần chuyển đổi và không phát lại thông báo đổi trạng thái. Điều đó không biến toàn bộ hệ thống thành cơ chế chống trùng yêu cầu qua mạng; nó chỉ là tính lặp an toàn của API local trong các điều kiện đã nêu.

### 1.3. Vì sao không lấy trạng thái bóng đèn làm dữ liệu luật?

Không dùng “đèn có đang nhìn thấy không?” để quyết định công tắc đang bật. Đèn có thể bị che, nằm ngoài khung nhìn hoặc chịu cấu hình render khác. Tương tự, chữ “ON” trên một bảng có thể chưa được cập nhật sau khi bảng được tạo lại.

Quy ước của bài là:

```text
bIsOn là dữ liệu trạng thái.

LampLight.Visibility
LeverMesh.RelativeLocation
StateText.Text

đều được tính từ bIsOn và bCanOperate.
Không suy ngược bIsOn từ ba phần trình bày đó.
```

Epic mô tả biến Blueprint và khả năng giới hạn truy cập trong [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6). Bài dùng cơ chế ấy để không cho Blueprint gọi từ ngoài ghi thẳng biến runtime; bảng điều khiển phải gọi function theo hợp đồng.

## 2. Tách ba trục trạng thái

### 2.1. Bật/tắt không phải mở khóa/khóa

Một công tắc đang bật vẫn có thể bị khóa thao tác. Đèn khi đó vẫn bật; khóa chỉ ngăn yêu cầu đổi trạng thái. Nếu bạn đặt “bị khóa” đồng nghĩa với “tắt”, một màn chơi có thể vô tình làm tắt nguồn sáng chỉ vì giao diện tạm thời không cho tương tác.

Bảng đích của LampSwitchLab:

| bIsOn | bCanOperate | Ánh sáng | Tay gạt | Nhãn |
|---|---|---|---|---|
| false | true | Không hiển thị | Vị trí OFF | OFF — READY |
| true | true | Hiển thị | Vị trí ON | ON — READY |
| false | false | Không hiển thị | Vị trí OFF | OFF — LOCKED |
| true | false | Hiển thị | Vị trí ON | ON — LOCKED |

READY trong nhãn nghĩa là đã cho phép thao tác sau khởi tạo. Nó không phải cam kết có kết nối mạng hay mọi hệ thống khác đã sẵn sàng.

### 2.2. Sẵn sàng khởi tạo là một điều kiện khác

Biến nội bộ `bReady` chỉ được bật sau khi Actor kiểm tra đủ Component và dựng phản hồi ban đầu. Một nguồn gọi quá sớm nhận `NOT_READY` thay vì âm thầm sửa trạng thái rồi để phần nhìn theo sau.

Không dựa vào một giả định rằng BeginPlay của Level Blueprint luôn chạy sau mọi Actor cần dùng. Bộ điều khiển thử của bài kiểm tra `IsReady` tại thời điểm nhận phím. Nó không dùng một Delay tùy ý để tuyên bố “chắc là đã sẵn sàng”.

### 2.3. Đang xử lý một lệnh không phải khóa người chơi

Biến `bApplyingCommand` bảo vệ đoạn cập nhật đồng bộ. Nó ngăn một listener của thông báo đổi trạng thái gọi ngược ngay vào cùng công tắc trong lúc lệnh cũ chưa trả về.

Đây là guard chống **gọi lồng trong cùng luồng xử lý**, không phải mutex cho nhiều thread và không giải quyết tranh chấp giữa server với client. Ở bài này, xử lý lệnh không có Delay, Timeline hoặc tác vụ chờ nằm giữa bước ghi trạng thái và thông báo.

Nếu listener thật sự muốn gửi một ý định khác, nó phải thực hiện trong một thao tác về sau theo hợp đồng mới, không biến callback thông báo thành vòng lặp tự đổi luật.

## 3. Đặc tả API của công tắc

### 3.1. Dữ liệu cấu hình và dữ liệu runtime

Tạo Blueprint Actor `BP_ExhibitSwitch`. Đặt tên biến như bảng để người học dễ đối chiếu; đây là quy ước của fixture, không phải tên bắt buộc của Unreal Engine.

| Tên | Kiểu | Mặc định | Phạm vi |
|---|---|---|---|
| SwitchId | Name | SW | Instance Editable, định danh để ghi bằng chứng |
| bStartsOn | Boolean | false | Instance Editable, chỉ dùng khi khởi tạo phiên |
| bCanOperate | Boolean | true | Cấu hình instance; khi đang chạy chỉ đổi qua API |
| bIsOn | Boolean | false | Private, không Instance Editable |
| bReady | Boolean | false | Private, không Instance Editable |
| bApplyingCommand | Boolean | false | Private |
| RequestCount | Integer | 0 | Private, phục vụ bàn thử |
| ChangeCount | Integer | 0 | Private, phục vụ bàn thử |
| PresentationCount | Integer | 0 | Private, phục vụ bàn thử |
| LastResult | E_SwitchResult | NOT_READY | Private, phục vụ chẩn đoán |

Tạo User Defined Enum `E_SwitchResult` với năm giá trị: `NOT_READY`, `BUSY`, `LOCKED`, `UNCHANGED`, `CHANGED`. Đây là mã kết quả của bài, không phải enum có sẵn của engine.

`RequestCount` tính mọi lần đi vào `RequestSetOn`, kể cả bị từ chối. `ChangeCount` chỉ tính lần `bIsOn` thực sự đổi. `PresentationCount` tính lần gọi `ApplyPresentation`, gồm lần khởi tạo, lần thay trạng thái, đổi khóa có hiệu lực và yêu cầu refresh thủ công.

Không dùng ba bộ đếm này làm cơ chế gameplay ở sản phẩm thật. Chúng là dụng cụ quan sát để phân biệt “đã nhận một lời gọi” với “đã có một chuyển đổi”.

### 3.2. Các function cần có

| Function | Input | Output | Tác dụng |
|---|---|---|---|
| RequestSetOn | DesiredOn: Boolean | Result: E_SwitchResult | Yêu cầu đặt đúng một trạng thái |
| RequestToggle | Không | Result: E_SwitchResult | Tính NOT bIsOn rồi gọi RequestSetOn đúng một lần |
| SetInteractionEnabled | NewEnabled: Boolean | Accepted: Boolean | Đổi quyền thao tác, không đổi bIsOn |
| RefreshPresentation | Không | Accepted: Boolean | Áp lại phản hồi từ dữ liệu hiện có |
| GetIsOn | Không | Boolean | Đọc trạng thái |
| IsReady | Không | Boolean | Đọc điều kiện khởi tạo |
| GetDiagnostics | Không | Các trường chẩn đoán | Trả snapshot dữ liệu để ghi báo cáo |
| ApplyPresentation | Không | Không | Private, chỉ dựng phần nhìn |

Đặt các function thay đổi dữ liệu là **impure**, có dây thực thi. Getter chỉ đọc mới phù hợp với Pure. Các thiết lập truy cập và input/output function được mô tả trong [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6).

Không gắn Pure cho `RequestToggle` để graph trông gọn hơn. Một truy vấn trạng thái không được có ý nghĩa “mỗi lần hỏi thì đảo đèn”.

### 3.3. Kết quả của RequestSetOn

Kiểm tra theo thứ tự cố định:

1. Tăng `RequestCount`.
2. Nếu chưa sẵn sàng, trả `NOT_READY`.
3. Nếu đang áp dụng một lệnh khác, trả `BUSY`.
4. Nếu không cho thao tác, trả `LOCKED`.
5. Nếu giá trị đích bằng giá trị hiện có, trả `UNCHANGED`.
6. Nếu còn lại, ghi trạng thái, dựng phản hồi và phát thông báo rồi trả `CHANGED`.

Bị khóa nhưng nhận lại cùng giá trị vẫn trả `LOCKED`, vì hợp đồng kiểm quyền trước khi kiểm “có cần đổi hay không”. Một thiết kế khác có thể chọn thứ tự khác; điều bắt buộc là tài liệu, graph và phép thử phải thống nhất.

```mermaid
flowchart TD
    A[RequestSetOn nhận DesiredOn] --> B[Tăng RequestCount]
    B --> C{bReady?}
    C -- Không --> D[Trả NOT_READY]
    C -- Có --> E{bApplyingCommand?}
    E -- Có --> F[Trả BUSY]
    E -- Không --> G{bCanOperate?}
    G -- Không --> H[Trả LOCKED]
    G -- Có --> I{DesiredOn bằng bIsOn?}
    I -- Có --> J[Trả UNCHANGED]
    I -- Không --> K[Đặt guard true và ghi bIsOn]
    K --> L[Tăng ChangeCount]
    L --> M[ApplyPresentation]
    M --> N[Phát OnStateChanged]
    N --> O[Đặt guard false]
    O --> P[Trả CHANGED]
```

Sơ đồ là đặc tả của fixture. Các nhánh có thể dựng bằng Branch và Return Node; không cần một graph FlipFlop thứ hai để nhớ trạng thái.

## 4. Sản phẩm mẫu: dựng bàn thử LampSwitchLab

### 4.1. Điều kiện và giới hạn

Dùng một dự án thử Blueprint trên desktop, một người chơi local. Lưu Level riêng `L_LampSwitchLab` và các asset do bạn tạo trong `/Game/LampSwitchLab/`. Không làm thí nghiệm bằng cách sửa Blueprint đang được nhiều map thật sử dụng.

Bài tập trung vào trạng thái và phản hồi, không yêu cầu nhân vật đi tới gần công tắc. Input của bàn thử đi qua Level Blueprint, còn Actor công tắc không tự bật input. Khi đem vào trò chơi, bạn có thể thay nguồn gọi bằng hệ thống tương tác của Pawn hoặc Player Controller mà giữ hợp đồng của công tắc.

Các tài liệu tham chiếu chính dùng UE 5.6. Một trang API nút Text Render hiện hiển thị tài liệu mới hơn; cần đối chiếu tên pin và Target trong bản engine bạn đang dùng. Không áp một vị trí menu cũ như điều kiện bắt buộc của mọi phiên bản.

### 4.2. Cây Component

Tạo `BP_ExhibitSwitch` từ Actor. Thêm và đặt tên:

```text
SceneRoot              Scene Component, root
├── BaseMesh            Static Mesh Component
├── LeverMesh           Static Mesh Component
├── LampLight           Point Light Component
└── StateText           Text Render Component
```

Dùng mesh Cube có sẵn của engine làm hình minh họa, không sửa asset engine gốc. Base và tay gạt chỉ là hình học không có physics; đặt Collision Preset là NoCollision cho hai Component trong fixture này.

| Component | Relative Location | Relative Scale | Thiết lập chính |
|---|---|---|---|
| SceneRoot | (0, 0, 0) | (1, 1, 1) | Không parent vào Actor khác |
| BaseMesh | (0, 0, 10) | (0.8, 0.4, 0.2) | Cube, nếu Cube gốc 100 cm |
| LeverMesh | (0, 0, 40) | (0.12, 0.12, 0.4) | Cube, Mobility Movable |
| LampLight | (0, 30, 110) | (1, 1, 1) | Mobility Movable, Visibility do graph đặt |
| StateText | (0, -35, 95) | (1, 1, 1) | Text màu sáng, đủ lớn để đọc |

Với Cube gốc 100 cm, Base dày 20 cm, có mặt trên Z = 20. Tay gạt cao 40 cm. Phần trình bày sau đây chỉ dịch tay gạt giữa hai độ cao; nó không mô phỏng một cơ cấu điện hay vật lý.

Đặt `LampLight` có Attenuation Radius khoảng 250 cm, màu sáng trung tính. Ghi Intensity và đơn vị đang dùng vào phiếu thử; chọn một giá trị nhìn được trên mặt đón sáng trong cảnh của bạn, không dùng một số cường độ như bảo đảm độ sáng trên mọi cấu hình render.

Epic phân biệt mobility và thuộc tính ánh sáng trong [Point Lights](https://dev.epicgames.com/documentation/en-us/unreal-engine/point-lights-in-unreal-engine?application_version=5.6). Fixture dùng Visibility cho bật/tắt runtime, không cố thay `Affects World` trong graph.

### 4.3. Hai instance và một vật đối chứng

Đặt hai instance:

| Actor label | SwitchId | World Location | bStartsOn | bCanOperate |
|---|---|---|---|---|
| Switch_A | A | (-150, 0, 0) | false | true |
| Switch_B | B | (150, 0, 0) | true | true |

Giữ Rotation bằng 0, Scale bằng 1 và không attach chúng vào nhau. Tạo một mặt sàn sáng trung tính để nhìn được ảnh hưởng đèn. Nếu dùng Cube làm sàn, có thể đặt tâm (0, 0, -10), Scale (8, 5, 0.2), sau khi xác nhận kích thước Cube nguồn.

Xoay StateText từng Component sao cho chữ đọc được từ góc quan sát đã chọn. Đây là điều chỉnh trình bày; không xoay Actor chỉ để sửa hướng chữ rồi làm thay đổi điều kiện bố cục. Ghi góc StateText và ảnh baseline trong phiếu của bạn.

Đèn B ban đầu bật là một phép đối chứng quan trọng: nếu mọi công tắc đều bắt đầu từ false trong graph, bạn sẽ bỏ qua cấu hình của instance. Nó cũng giúp phát hiện lệnh gửi nhầm cả hai Actor.

## 5. Dựng graph theo trách nhiệm

### 5.1. Khởi tạo một lần cho phiên runtime

Trong Event Graph của `BP_ExhibitSwitch`, nối Event BeginPlay theo thứ tự:

```text
Event BeginPlay
  -> Set bReady = false
  -> Set bApplyingCommand = false
  -> kiểm IsValid(LampLight), IsValid(LeverMesh), IsValid(StateText)
  -> nếu thiếu: ghi lỗi fixture, giữ bReady=false, kết thúc nhánh
  -> Set RequestCount = 0
  -> Set ChangeCount = 0
  -> Set PresentationCount = 0
  -> Set bIsOn = bStartsOn
  -> ApplyPresentation
  -> Set LastResult = UNCHANGED
  -> Set bReady = true
```

Đây là graph khởi tạo, không phải một yêu cầu của người chơi. Nó không tăng ChangeCount và không gọi OnStateChanged. Đối với A, kết quả sau khởi tạo là OFF; đối với B là ON, nhưng cả hai có ChangeCount bằng 0.

Không đưa lệnh đảo trạng thái vào Construction Script. Bạn có thể chọn không có graph Construction Script trong fixture. Ảnh trước Play vì vậy không phải bằng chứng runtime; phần nhìn được đồng bộ tại BeginPlay.

Nếu bạn bổ sung preview sau này, preview chỉ nên tính phần nhìn từ cấu hình và không dùng để tăng bộ đếm phiên. Không dùng số lần construction chạy để suy ra số lần người chơi thao tác.

### 5.2. ApplyPresentation chỉ đọc trạng thái

Tạo private function `ApplyPresentation`, không Pure. Nó không nhận giá trị bật/tắt từ caller; đọc `bIsOn` đã được chủ sở hữu chốt.

```text
ApplyPresentation
  -> PresentationCount = PresentationCount + 1
  -> LampLight.SetVisibility(NewVisibility = bIsOn,
                             PropagateToChildren = false)
  -> nếu bIsOn:
       LeverMesh.SetRelativeLocation((0, 0, 48))
       StateWord = "ON"
     ngược lại:
       LeverMesh.SetRelativeLocation((0, 0, 32))
       StateWord = "OFF"
  -> nếu bCanOperate:
       AccessWord = "READY"
     ngược lại:
       AccessWord = "LOCKED"
  -> Format Text: "{Id}: {State} — {Access}"
  -> StateText.SetText(kết quả Format Text)
```

Các biến StateWord và AccessWord ở đây có thể là local Text của function. Dùng Select theo Boolean hoặc Branch; không đặt lại `bIsOn` từ một local text. Khi dùng Set Visibility, kéo từ đúng reference `LampLight` để nhận node có Target phù hợp; không dùng nhầm Set Actor Hidden In Game trên toàn công tắc.

Tay gạt được đặt tới **tọa độ đích tuyệt đối trong không gian relative**, không Add Relative Location ±8 mỗi lần refresh. Vì thế, gọi refresh thêm hai lần vẫn để tay gạt ở cùng vị trí. Không cần Tick để giữ trạng thái này.

Để đổi chữ, [Set Text cho Text Render Component](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText) nhận Text và Target là Component. Trang API đang ở bản mới hơn tài liệu khái niệm UE 5.6; kiểm tra node thực tế của dự án trước khi nối.

### 5.3. RequestSetOn là cổng cập nhật duy nhất

Tạo public impure function `RequestSetOn` có một input Boolean DesiredOn và một output enum Result. Có thể dùng Return Node ở từng nhánh từ chối để graph không cuộn quá dài.

```text
RequestSetOn(DesiredOn)
  RequestCount += 1

  if not bReady:
      LastResult = NOT_READY
      return NOT_READY

  if bApplyingCommand:
      LastResult = BUSY
      return BUSY

  if not bCanOperate:
      LastResult = LOCKED
      return LOCKED

  if DesiredOn == bIsOn:
      LastResult = UNCHANGED
      return UNCHANGED

  bApplyingCommand = true
  bIsOn = DesiredOn
  ChangeCount += 1
  ApplyPresentation()
  Call OnStateChanged(bIsOn, ChangeCount)
  bApplyingCommand = false

  LastResult = CHANGED
  return CHANGED
```

Đây là mã giả mô tả thứ tự node, không phải đoạn C++ có thể dán để biên dịch. Đừng thêm Delay vào function rồi dựa vào guard để giữ trạng thái “bận” qua nhiều frame; thiết kế bất đồng bộ cần một hợp đồng khác.

LastResult là kết quả lệnh hoàn tất sau cùng. Trong một callback gọi lồng, lệnh lồng có thể tạm ghi BUSY, nhưng lệnh ngoài khi kết thúc sẽ ghi CHANGED. Nếu cần xem từng kết quả, ghi log tại chính call site và lưu Return Value của nó; không dùng LastResult để tái dựng toàn bộ lịch sử.

### 5.4. RequestToggle không được có đường ghi thứ hai

Tạo public impure function `RequestToggle`:

```text
DesiredLocal = NOT GetIsOn()
ResultLocal = RequestSetOn(DesiredLocal)
return ResultLocal
```

Nó không tự tăng RequestCount, không tự bật đèn, không gọi lại ApplyPresentation. Một lần Toggle hợp lệ phải chỉ đi vào RequestSetOn một lần.

Bạn có thể dùng Branch theo state thay cho NOT, nhưng không dùng một FlipFlop riêng làm bộ nhớ thứ hai. Node FlipFlop luân phiên các đầu ra theo số lần kích hoạt của chính node; điều đó không tự biết một nguồn khác đã SetOn. Hành vi node điều khiển được trình bày trong [Flow Control](https://dev.epicgames.com/documentation/en-us/unreal-engine/flow-control-in-unreal-engine?application_version=5.6).

### 5.5. Đổi khóa và refresh không được đổi bật/tắt

Tạo `SetInteractionEnabled(NewEnabled)`:

```text
if not bReady or bApplyingCommand:
    return false

if NewEnabled != bCanOperate:
    bCanOperate = NewEnabled
    ApplyPresentation()

return true
```

Việc đặt cùng giá trị khóa trả true nhưng không gọi ApplyPresentation thêm. Nó không tăng RequestCount hay ChangeCount và không phát OnStateChanged.

Tạo `RefreshPresentation`:

```text
if not bReady or bApplyingCommand:
    return false

ApplyPresentation()
return true
```

Một Refresh thành công tăng PresentationCount vì thực sự đã chạy function dựng phần nhìn, nhưng giữ nguyên RequestCount, ChangeCount và số lần thông báo đổi trạng thái.

Hai function trả Accepted=false cũng phải để caller ghi nhận. Đừng biến một lệnh bị từ chối thành “đã cập nhật” chỉ vì caller đã phát animation nhấn nút.

### 5.6. Thông báo thay đổi và truy vấn trạng thái

Tạo Event Dispatcher `OnStateChanged` có hai input: NewIsOn Boolean và Revision Integer. Khi commit thành công, truyền `bIsOn` và `ChangeCount`. Revision ở đây chỉ là số chuyển đổi trong phiên của một instance, không phải mã giao dịch toàn cục.

Listener không được nhận thông báo rồi gọi ngược Toggle để “đồng bộ”. Nó dùng NewIsOn để dựng phản hồi của mình. Một listener mới gắn vào phải **đọc trạng thái hiện tại** để khởi tạo, vì thông báo của bài chỉ mô tả chuyển đổi về sau.

[Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6) cung cấp cách bind, call và unbind event. Trong bàn thử, chỉ bind một handler của Level Blueprint cho A và một handler khác cho B; dùng đúng Target instance, không bind lại sau mỗi lần nhấn.

## 6. Tạo bộ điều khiển thử có hai nguồn yêu cầu

### 6.1. Vì sao đặt input ngoài Actor công tắc?

Mỗi công tắc tự Enable Input rồi cùng nghe một phím dễ tạo một thiết kế phụ thuộc thứ tự nhận input. Chọn duy nhất một bộ điều khiển thử giúp tách “ai phát ý định” khỏi “ai sở hữu trạng thái”.

Fixture dùng Level Blueprint vì cần hai instance cố định trong một map thử. Với tính năng tái sử dụng ở nhiều màn, nên chuyển phần chọn mục tiêu sang hệ thống tương tác phù hợp; không sao chép cả Level Blueprint như logic của mỗi công tắc.

Epic trình bày cách tạo reference từ Actor được chọn vào graph trong [Level Blueprint](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-blueprint-in-unreal-engine?application_version=5.6). Tạo reference rõ ràng tới `Switch_A` và `Switch_B`; không lấy Get All Actors of Class rồi chọn index 0 mà không có tiêu chí.

### 6.2. Thiết lập bàn phím thử

Trong Level Blueprint của `L_LampSwitchLab`:

1. Tạo reference A và B từ đúng hai Actor trong Outliner.
2. Trong BeginPlay của Level Blueprint, dùng Get Player Controller với index 0 và Enable Input cho Self của Level Blueprint, nếu đường input của dự án cần thiết lập này.
3. Tạo một nhánh `PrepareObservers` trong cùng BeginPlay: xác nhận reference hợp lệ, Bind Event vào OnStateChanged của A và B đúng một lần.
4. Tạo hai custom event handler `HandleAChanged` và `HandleBChanged`, nhận đúng chữ ký NewIsOn, Revision; mỗi handler chỉ tăng bộ đếm quan sát tương ứng và ghi một dòng.
5. Không gọi RequestToggle từ handler.
6. Với mọi Key Event trong bảng dưới, dùng chân Pressed, không nối cả Pressed lẫn Released.
7. Trước khi thao tác, xác nhận target IsValid và IsReady. Nếu không, ghi BLOCKED/NOT_READY tại bộ thử rồi dừng nhánh đó.

Bộ đếm `ObservedA`, `ObservedB` nằm trong Level Blueprint, mặc định 0. Một thông báo initialization không tồn tại theo hợp đồng, nên không bù thêm 1 khi bind. Nếu bạn bind sau một chuyển đổi đã xảy ra, bộ đếm quan sát sẽ thiếu; tạo phiên mới và dựng lại phép thử thay vì sửa số bằng tay.

Input routing phụ thuộc Pawn, Player Controller và cấu hình dự án. [Setting Up Input on an Actor](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-input-on-an-actor-in-unreal-engine?application_version=5.6) giải thích Enable Input, người nhận và tiêu thụ input. Nếu phím không tới graph thử, kiểm tra focus và input stack trước; không thay logic trạng thái để che một lỗi input.

### 6.3. Bản đồ phím của fixture

| Phím, chân Pressed | Nguồn ý định ghi trong log | Đích | Thao tác |
|---|---|---|---|
| 1 | Panel | A | RequestSetOn(true) |
| 2 | Panel | A | RequestSetOn(false) |
| 3 | Hand | A | RequestToggle |
| 4 | Panel | B | RequestSetOn(false) |
| 5 | Hand | B | RequestToggle |
| 6 | Maintenance | A | RefreshPresentation |
| 7 | Maintenance | A | SetInteractionEnabled(false) |
| 8 | Maintenance | A | SetInteractionEnabled(true) |
| 9 | TwoSources | A | RequestSetOn(true), rồi RequestSetOn(true) theo hai dây tuần tự |
| 0 | Diagnostic | A và B | Đọc GetDiagnostics, không gửi lệnh đổi trạng thái |

Panel và Hand là nhãn hai nguồn ý định của bài, không phải hai controller vật lý. Phím 9 mô phỏng hai lời gọi tuần tự cùng đích, không phải hai thread hay hai gói tin đồng thời.

Khi nhấn phím 9, dùng Sequence hoặc nối hai lời gọi bằng dây exec. Lưu Result thứ nhất vào local hoặc biến báo cáo trước khi thực hiện lời gọi thứ hai. Ghi hai dòng riêng; đừng chỉ in Result cuối rồi nói đã kiểm cả hai.

### 6.4. Đọc snapshot mà không làm đổi kết quả

GetDiagnostics trả các trường:

```text
SwitchId, bReady, bIsOn, bCanOperate, bApplyingCommand,
RequestCount, ChangeCount, PresentationCount, LastResult
```

Nó không tăng bộ đếm. Nếu bạn dùng function này để cập nhật một bảng báo cáo, bảng báo cáo phải coi snapshot là dữ liệu để hiển thị, không phản hồi bằng một lệnh SetOn.

Luồng truyền dữ liệu trực tiếp, dispatcher và interface phục vụ những nhu cầu khác nhau; [Blueprint Communication Usage](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6) là tài liệu để chọn. Fixture chọn reference trực tiếp cho lời gọi và dispatcher cho thông báo; chưa cần thêm interface chỉ để làm ví dụ có nhiều lớp hơn.

## 7. Chạy các lượt thử từ cùng một baseline

Mỗi lượt R dưới đây là một phiên Play mới, bắt đầu với A OFF/READY và B ON/READY. Không cộng bộ đếm của lượt trước vào lượt sau.

Sau khi Play, chờ tới khi cả IsReady trả true, nhấn 0 để ghi snapshot. Nếu ánh sáng không rõ do cảnh, vẫn kiểm chữ và tay gạt, đồng thời ghi cấu hình quan sát; không tự đổi đặc tả bật/tắt giữa một lượt.

### 7.1. R1: Set lặp và hai nguồn cùng ý định

Thứ tự phím: `1, 1, 2, 9`.

Bảng dưới là **expected**, với A có PresentationCount ban đầu bằng 1:

| Bước | Lệnh tới A | Result | bIsOn | RequestCount | ChangeCount | PresentationCount | ObservedA |
|---:|---|---|---|---:|---:|---:|---:|
| 0 | Khởi tạo | Không có request | false | 0 | 0 | 1 | 0 |
| 1 | SetOn(true) | CHANGED | true | 1 | 1 | 2 | 1 |
| 2 | SetOn(true) | UNCHANGED | true | 2 | 1 | 2 | 1 |
| 3 | SetOn(false) | CHANGED | false | 3 | 2 | 3 | 2 |
| 4a | SetOn(true), Panel | CHANGED | true | 4 | 3 | 4 | 3 |
| 4b | SetOn(true), Hand | UNCHANGED | true | 5 | 3 | 4 | 3 |

B sau toàn lượt vẫn ON/READY, RequestCount 0, ChangeCount 0, PresentationCount 1, ObservedB 0. Nếu B thay đổi, kiểm Target của từng node trước khi nghi engine không giữ được biến instance.

Kết luận đúng cho R1 là “hai nguồn cùng yêu cầu bật chỉ tạo một chuyển đổi khi trạng thái trước đó đang tắt”. Không kết luận “mọi thao tác trùng đều tự được loại”, vì Toggle có hợp đồng khác.

### 7.2. R2: Toggle hai lần là hai ý định

Phiên mới, thứ tự `3, 3`:

| Bước | bIsOn A | RequestCount | ChangeCount | PresentationCount | ObservedA |
|---:|---|---:|---:|---:|---:|
| 0 | false | 0 | 0 | 1 | 0 |
| 1 | true | 1 | 1 | 2 | 1 |
| 2 | false | 2 | 2 | 3 | 2 |

Nếu cả Pressed và Released đều nối RequestToggle, một lần nhấn/thả có thể tạo đúng hai lần đảo giống hàng 1 rồi hàng 2. Người chơi thấy “nhấn mà không đổi”, nhưng dữ liệu cho thấy hai chuyển đổi. Sửa nguồn gọi, không thêm một FlipFlop nữa vào Actor.

### 7.3. R3: khóa không tắt đèn và refresh không phải chuyển đổi

Phiên mới, thứ tự `1, 7, 2, 6, 8, 2`:

| Bước | Thao tác | Kết quả | A On | A cho thao tác | Requests | Changes | Presentation | ObservedA |
|---:|---|---|---|---|---:|---:|---:|---:|
| 0 | Khởi tạo | — | false | true | 0 | 0 | 1 | 0 |
| 1 | SetOn(true) | CHANGED | true | true | 1 | 1 | 2 | 1 |
| 2 | SetInteractionEnabled(false) | Accepted=true | true | false | 1 | 1 | 3 | 1 |
| 3 | SetOn(false) | LOCKED | true | false | 2 | 1 | 3 | 1 |
| 4 | RefreshPresentation | Accepted=true | true | false | 2 | 1 | 4 | 1 |
| 5 | SetInteractionEnabled(true) | Accepted=true | true | true | 2 | 1 | 5 | 1 |
| 6 | SetOn(false) | CHANGED | false | true | 3 | 2 | 6 | 2 |

Đèn vẫn sáng ở bước 2–5; chữ phải nêu ON — LOCKED hoặc ON — READY tương ứng. Nếu không nhìn được màu, người đọc vẫn phân biệt trạng thái bằng chữ và vị trí tay gạt. Đây mới là một bước hỗ trợ đọc trạng thái; chưa phải kiểm thử khả năng tiếp cận đầy đủ.

### 7.4. R4: không bỏ qua trạng thái ban đầu

Phiên mới, không nhấn phím đổi trạng thái. Đọc A và B:

- A phải hiển thị OFF — READY, tay gạt ở relative Z = 32.
- B phải hiển thị ON — READY, tay gạt ở relative Z = 48.
- Cả hai ChangeCount = 0, PresentationCount = 1.
- Cả hai bộ đếm quan sát thông báo bằng 0.

Sau đó nhấn 4 hai lần để tắt B. Lần thứ nhất CHANGED, lần thứ hai UNCHANGED. B cuối OFF, RequestCount 2, ChangeCount 1, PresentationCount 2, ObservedB 1. A giữ nguyên.

Nếu B chỉ hiện đúng sau lần thao tác đầu, bạn đã quên dựng phản hồi khởi tạo. Phát một thông báo đổi trạng thái giả lúc BeginPlay không thay cho việc đọc và biểu diễn cấu hình ban đầu.

### 7.5. R5: callback gọi ngược có guard

Đây là lượt chẩn đoán riêng, chỉ làm trên map thử. Tạm bổ sung vào cuối HandleAChanged một lời gọi `A.RequestSetOn(false)`, lưu Result của chính lời gọi lồng và ghi rõ `Nested`. Không sửa graph của B.

Phiên mới, nhấn 1 đúng một lần. Suy luận đích:

1. Lệnh ngoài tăng Requests từ 0 tới 1.
2. Nó bật A, Changes = 1, Presentation = 2.
3. Dispatcher gọi handler; ObservedA tăng tới 1.
4. Handler yêu cầu tắt A trong khi bApplyingCommand vẫn true.
5. Lệnh lồng tăng Requests tới 2 nhưng trả BUSY; không tắt A.
6. Lệnh ngoài hoàn tất, guard false, Result ngoài CHANGED; LastResult cuối CHANGED.

Cuối lượt A vẫn ON, Requests = 2, Changes = 1, Presentation = 2, ObservedA = 1. Hai Result tại hai call site khác nhau là bằng chứng quan trọng; một LastResult duy nhất không đủ thể hiện cả hai.

Gỡ lời gọi ngược sau thử. Guard là một hàng rào phát hiện thiết kế listener sai, không phải lời khuyên giữ vòng gọi ngược trong tính năng thật. Không thay BUSY bằng một vòng tự thử lại ngay trong handler.

### 7.6. R6: refresh phần nhìn bị lệch có kiểm soát

Phiên mới; dùng một nhánh chẩn đoán riêng trong Level Blueprint để đặt Visibility của riêng LampLight A bằng true mà **không** gọi API trạng thái. Ghi rằng đây là lỗi được chủ động gây trên fixture, không phải đường gameplay được phép dùng.

Đọc snapshot: A vẫn bIsOn=false, ChangeCount=0. Sau đó nhấn 6. Ánh sáng phải trở về trạng thái ẩn, tay gạt OFF, nhãn OFF — READY. RequestCount và ChangeCount vẫn 0, PresentationCount từ 1 lên 2, ObservedA vẫn 0.

Xóa nhánh gây lỗi khỏi phiên bản bàn giao. Lượt này chứng minh phần nhìn được dựng từ dữ liệu, không chứng minh mọi Component tự sửa sau mọi lỗi trong sản phẩm.

## 8. Sản phẩm bàn giao và tiêu chí chấp nhận

### 8.1. Bộ đầu ra tối thiểu

Bàn giao một nhóm rõ ràng:

- Level thử và Blueprint công tắc đúng package path.
- Enum kết quả của lệnh.
- Sơ đồ function hoặc ảnh graph thể hiện cổng cập nhật duy nhất.
- Bảng R1–R6 tách expected với observed.
- Ảnh A/B ban đầu và ảnh A ON — LOCKED.
- Log có Id, lượt, nguồn, Result và snapshot trước/sau.
- Danh sách nhánh chẩn đoán đã gỡ cùng phần chưa kiểm.

Mẫu ghi từng lệnh, không phải output mặc định của engine:

```text
run=R1 actor=A source=Panel command=SetOn desired=true
before: on=false requests=0 changes=0 presentation=1
result: CHANGED
after: on=true requests=1 changes=1 presentation=2
observer: A changed=true revision=1 total=1
```

Không cần thời gian thực tuyệt đối để chứng minh bảng đích của fixture. Nếu bạn ghi timestamp, giữ nó như dữ kiện quan sát, không thay số bước và Id bằng một chuỗi không thể đối chiếu.

### 8.2. Mười hai điều kiện nghiệm thu

| Mã | Điều kiện | Bằng chứng cần thu |
|---|---|---|
| AC01 | Khởi tạo A OFF và B ON đúng cấu hình | Snapshot và ảnh sau Ready, trước lệnh đầu |
| AC02 | Lệnh đổi trạng thái có hiệu lực đúng một lần | ChangeCount, Result và thông báo khớp |
| AC03 | Set cùng giá trị không phát chuyển đổi lặp | Hai dòng lệnh R1, counter và ObservedA |
| AC04 | Hai Toggle hợp lệ tạo hai chuyển đổi | R2, hai call site và state cuối |
| AC05 | Khóa không tự tắt đèn | R3 bước 2, ON — LOCKED |
| AC06 | Yêu cầu bị khóa bị từ chối rõ ràng | Result LOCKED, bộ đếm và state giữ nguyên |
| AC07 | Refresh không đổi dữ liệu bật/tắt | R3 hoặc R6, counter phân biệt |
| AC08 | A và B độc lập | Snapshot B trong R1, snapshot A trong R4 |
| AC09 | Chỉ bind listener một lần cho mỗi instance | Graph và Observed không tăng gấp đôi |
| AC10 | Gọi lồng bị BUSY, không tự lặp vô hạn | R5, hai Return Value riêng |
| AC11 | Trạng thái đọc được không chỉ bằng màu | Chữ, tay gạt và ánh sáng tại cùng mốc |
| AC12 | Bản bàn giao không còn nhánh phá phần nhìn/callback thử | Kiểm graph và chạy lại baseline trên bản bàn giao |

Một ảnh sáng đẹp không đủ cho AC02–AC10. Ngược lại, bảng counter đúng nhưng nhãn LOCKED không nhìn thấy vẫn chưa đạt AC11.

### 8.3. Vì sao chọn cách thiết kế này?

**Một state owner, nhiều caller.** Khi Panel và Hand cùng yêu cầu bật, caller không cần đoán phần nhìn hiện tại. Quyết định có đổi state hay không được giữ tại đúng instance. Đổi phím hay thêm một nút UI không mở thêm đường sửa biến.

**Set là API nền, Toggle là lớp tiện dụng.** Đây là cách giữ một bộ luật kiểm quyền và một điểm phát thông báo. Nó cũng làm rõ nguồn nào đang gửi ý định đặt trạng thái và nguồn nào thực sự yêu cầu đảo.

**Dựng phần nhìn bằng giá trị đích.** Set Visibility, Set Text và Set Relative Location theo state giúp refresh không tích lũy độ dời. Nếu thay tay gạt bằng animation, cần giữ cùng nguyên tắc: đi tới pose mục tiêu và xử lý đoạn chuyển động riêng, không để animation completion tự đảo state.

**Thông báo sau commit, không giả lập lịch sử.** Listener của một chuyển đổi đọc trạng thái đã chốt. Listener mới đọc snapshot để khởi tạo; không dùng một event giả như bằng chứng đã có thao tác.

**Tách khóa với bật/tắt.** Điều này giữ nguyên quyết định ánh sáng trong lúc tạm chặn tương tác. Sau này có trạng thái đang chuyển động hoặc chờ xác nhận, nó cũng cần được thiết kế rõ thay vì ghép vào Boolean bật/tắt một cách ngầm định.

### 8.4. Ranh giới cần dừng hoặc thiết kế lại

- Nếu phải điều khiển một Actor đèn độc lập, thêm reference và kiểm vòng đời mục tiêu. Không giữ nguyên lời hứa “đổi state đồng nghĩa phần nhìn đã cập nhật” khi mục tiêu có thể mất.
- Nếu có multiplayer, thêm mô hình quyền, xác nhận và đồng bộ. Bộ đếm trong bài không phải bảo đảm đúng một lần qua mạng.
- Nếu Set cần chờ animation hoặc tác vụ khác, định nghĩa Pending/Cancelled/Completed và chính sách yêu cầu mới; không kéo một Delay vào giữa commit.
- Nếu cần lưu qua phiên, tách đọc dữ liệu lưu với init và kiểm migration. bStartsOn chỉ là cấu hình ban đầu của bài.
- Nếu chữ hoặc ánh sáng không thể đọc trên nền cảnh, ghi AC11 chưa đạt và sửa phản hồi; không gắn PASS vì biến Boolean đúng.
- Nếu callback gọi lồng trả BUSY, sửa trách nhiệm listener trước khi thêm cơ chế tự thử lại.

### 8.5. Phiếu bàn giao tham chiếu và cổng dừng

Dùng phiếu dưới để chốt dữ kiện đích trước khi chạy, không sao chép nó như kết quả quan sát. Các package path là vị trí bàn giao quy ước cho asset tự tạo của fixture; nếu bạn dùng folder con, sửa phiếu theo đường dẫn thực tế trong Editor và kiểm lại đúng map, đúng class. Mỗi lượt R mở phiên mới, nên các bộ đếm không được cộng ngang giữa các dòng.

```json
{
  "fixture": "LampSwitchLab",
  "packages": {
    "map": "/Game/LampSwitchLab/L_LampSwitchLab",
    "switchClass": "/Game/LampSwitchLab/BP_ExhibitSwitch",
    "resultEnum": "/Game/LampSwitchLab/E_SwitchResult"
  },
  "counterOrder": ["RequestCount", "ChangeCount", "PresentationCount", "Observed"],
  "expectedR1": {
    "A": {"on": true, "canOperate": true, "counters": [5, 3, 4, 3]},
    "B": {"on": true, "canOperate": true, "counters": [0, 0, 1, 0]}
  },
  "expectedR5": {
    "A": {"on": true, "counters": [2, 1, 2, 1]},
    "outerResult": "CHANGED",
    "nestedResult": "BUSY"
  },
  "observed": null,
  "runStatus": {"R1": "NOT RUN", "R2": "NOT RUN", "R3": "NOT RUN", "R4": "NOT RUN", "R5": "NOT RUN", "R6": "NOT RUN"},
  "diagnosticCleanup": "NOT RUN",
  "handoffStatus": "NOT RUN"
}
```

Khi chạy thực tế, lưu snapshot và từng Return Value vào phần observed có Id/lượt tương ứng, kèm ảnh hoặc graph giải thích được kết quả. Bảng cổng dưới đây nối đầu vào tới điều kiện đạt; tất cả hàng vẫn là **NOT RUN** cho tới khi có bằng chứng của dự án thử.

| Cổng | Given — điều kiện vào | When — thao tác | Then — kết quả cần đối chiếu |
|---|---|---|---|
| LS-G0 | Phiên mới, reference A/B đúng và listener chuẩn bị đúng một lần | Đọc Ready và snapshot trước input | A OFF, B ON, mỗi instance 0/0/1/0; nếu thiếu target hoặc chưa Ready thì BLOCKED, không phát lệnh để ép khởi tạo |
| LS-G1 | Baseline của R1 | Chạy 1, 1, 2, 9 và lưu hai Result ở phím 9 | A ON với 5/3/4/3, B giữ baseline; lần Set cuối UNCHANGED chứ không tạo thông báo thứ tư |
| LS-G2 | Baseline riêng của R2 | Toggle hai lần | A trở lại OFF với 2/2/3/2; không thay trace này bằng kết luận rằng Toggle có tính lặp an toàn như Set |
| LS-G3 | Baseline riêng của R3 | Chạy 1, 7, 2, 6, 8, 2 | A cuối OFF/READY với 3/2/6/2; tại bước khóa, đèn vẫn ON và lệnh tắt trả LOCKED |
| LS-G4 | Baseline riêng của R4, B cấu hình bStartsOn=true | Quan sát trước lệnh rồi SetOff B hai lần | B có phần nhìn ON ngay từ init; cuối OFF với 2/1/2/1, A không đổi |
| LS-G5 | Baseline riêng của R5, chỉ thêm callback chẩn đoán đã mô tả | Gửi một SetOn(true) ngoài | A ON với 2/1/2/1; Outer CHANGED, Nested BUSY; giữ cả hai kết quả, không chỉ LastResult |
| LS-G6 | Baseline riêng của R6 và lỗi Visibility chỉ trên LampLight A | Đọc state rồi Refresh | A giữ OFF, phần nhìn được phục hồi; bộ đếm 0/0/2/0, không có notification giả |
| LS-G7 | Đã thu riêng bằng chứng R1–R6 | Gỡ nhánh chẩn đoán, mở phiên mới và kiểm baseline/đường gọi | Không còn lệnh ngược từ listener hoặc đường ghi Component ngoài API trong bản bàn giao; AC12 chỉ PASS khi đã kiểm lại bản này |

Nếu bất kỳ cổng nào sai expected, ghi **FAIL** cùng snapshot trước/sau và dừng công nhận nhóm AC liên quan. Không chỉnh bộ đếm hay đổi expected cho vừa một ảnh; kiểm Target, đường input, số binding và thứ tự guard theo đúng triệu chứng. Nếu không có điều kiện chạy, giữ **BLOCKED** hoặc **NOT RUN**, không đổi thành PASS vì đã có graph. Một bản fixture đúng trong PIE vẫn chưa đủ bằng chứng cho multiplayer, lưu game hoặc bản đóng gói; các phạm vi đó nằm ngoài phiếu này.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc hệ quả cần xem xét | Cách sửa và kiểm chứng |
|---|---|---|
| Một lần nhấn làm đèn bật rồi tắt | Cả Pressed và Released hoặc hai đường input cùng Toggle; người chơi không thấy state trung gian | Chỉ nối Pressed, ghi từng request; chạy R2 và đọc RequestCount |
| Panel báo bật nhưng tay gạt báo tắt | Hai nơi giữ Boolean hoặc caller sửa Component trực tiếp | Giữ bIsOn tại Actor, gỡ setter bên ngoài, refresh từ snapshot |
| Hai lần SetOn(true) phát hai tiếng xác nhận | Hiệu ứng gắn với “nhận lệnh”, không gắn với CHANGED | Tách phản hồi nhận lệnh khỏi phản hồi state; chỉ hiệu ứng đổi state khi Result CHANGED |
| Bắt đầu Play thì B trống nhãn | Chỉ cập nhật từ dispatcher; chưa có chuyển đổi để phát event | ApplyPresentation trong init, chạy R4 trước lệnh đầu |
| Khóa công tắc làm tắt đèn | Cùng dùng một Boolean cho “đang bật” và “có quyền dùng” | Tách hai biến và chạy ON — LOCKED ở R3 |
| Nhãn nói LOCKED nhưng state vẫn đổi | Caller ghi thẳng bIsOn hoặc guard đặt sau commit | Chỉ gọi RequestSetOn, kiểm thứ tự nhánh; đối chiếu Result và ChangeCount |
| Nhấn công tắc A nhưng B đổi | Reference hoặc Target sai; có thể gây điều khiển nhầm nội dung | Dùng Id riêng và snapshot hai instance ở mỗi lượt |
| Refresh khiến tay gạt trôi cao dần | Dùng Add Relative Location thay vì đặt vị trí đích | Chuyển sang Set Relative Location theo state, refresh ba lần và so mốc |
| Thông báo tăng gấp đôi sau vài lần dùng | Bind lại handler trong mỗi request; listener bị lặp | Bind một lần ở init của bộ thử, giữ một handler/instance và tạo phiên mới |
| Gọi getter làm số chuyển đổi tăng | Function truy vấn có side effect hoặc Toggle đánh Pure | Tách getter chỉ đọc, đọc snapshot ba lần mà các counter không đổi |
| Graph gọi qua lại không dừng | Listener phát lại lệnh sửa cùng state hoặc đảo state | Listener chỉ trình bày; dùng BUSY để chẩn đoán, bỏ đường gọi ngược sau R5 |
| Đèn đúng nhưng hình công tắc biến mất | Dùng Set Actor Hidden In Game hoặc propagate trên cả cây | Target đúng LampLight, PropagateToChildren=false, giữ StateText và BaseMesh |
| Bật/tắt không có tác dụng runtime | Đã chọn property không đổi runtime hoặc light setup không phù hợp | Dùng Visibility, kiểm mobility và tài liệu phiên bản; tách lỗi render khỏi state |
| Nhấn phím không có request | Chưa focus viewport, routing hoặc input tiêu thụ ở nơi khác | Ghi tại đầu Key Event trước; sửa input stack, không sửa state để bù |
| Log cuối chỉ thấy CHANGED nhưng đã có BUSY | LastResult bị lệnh ngoài ghi khi hoàn tất | Ghi Return Value tại từng call site, phân biệt Outer và Nested |
| Hai nguồn Set vẫn bị xem là hai lần thưởng | Dùng RequestCount làm số lần chuyển đổi | Dùng ChangeCount hoặc thông báo CHANGED cho phép thử, không lấy lượng input làm kết quả |
| Màu đúng nhưng không hiểu đèn đang bị khóa | Phản hồi chỉ dựa vào màu hoặc tiếng | Thêm chữ và pose khác biệt, kiểm cả bốn tổ hợp state/permission |
| Ghi “đã hỗ trợ mọi người chơi” sau một lần xem chữ | Đánh đồng có nhãn với QA khả năng tiếp cận | Giữ giới hạn thử, bổ sung kiểm nền/độ đọc/input theo nhu cầu sản phẩm |

Bảng lỗi không nói mọi triệu chứng đều có đúng một nguyên nhân. Mỗi hàng đưa một giả thuyết có thể kiểm bằng dữ liệu, không phải giấy phép sửa hàng loạt thiết lập trong dự án thật.

## 10. Bài thực hành

Mỗi bài có đủ dữ kiện riêng. Tự giải trước khi mở phần gợi ý.

### Bài 1: tính trace của lệnh đặt trạng thái

Một instance đã Ready, cho thao tác, bắt đầu OFF. Requests = 0, Changes = 0, Presentation = 1 và số thông báo = 0. Không có callback gọi ngược.

Thực hiện tuần tự: SetOn(true), SetOn(true), SetOn(false), SetOn(false), Toggle.

Lập bảng Result, state và cả bốn bộ đếm sau từng lệnh. Cho biết vì sao số request khác số thông báo.

### Bài 2: phân biệt khóa với state

Instance bắt đầu ON, cho thao tác, đã Ready. Requests = 0, Changes = 0, Presentation = 1, số thông báo = 0.

Thực hiện: SetInteractionEnabled(false), SetOn(true), SetOn(false), RefreshPresentation, SetInteractionEnabled(true), SetOn(false).

Nêu chữ và trạng thái ánh sáng ở từng bước; tính bộ đếm cuối. Nhớ thứ tự kiểm khóa trước kiểm bằng nhau.

### Bài 3: sửa thiết kế có hai bộ nhớ

Một Blueprint dùng FlipFlop để đổi tay gạt và một Boolean bPanelOn để cập nhật ánh sáng. Người chơi nhấn dùng một lần, sau đó bảng điều khiển đặt bPanelOn=true, rồi người chơi nhấn dùng một lần nữa. Không có tài liệu nào chỉ ra FlipFlop đang ở đầu ra nào.

Không cần đoán kết quả hình ảnh. Hãy vẽ lại trách nhiệm và đề xuất bốn phép thử đủ để phát hiện mất đồng bộ. Nêu nguồn dữ liệu mà mỗi phần trình bày phải đọc.

### Bài 4: chẩn đoán callback gọi lồng

Một instance bắt đầu OFF, Ready và được thao tác, counters 0/0/1, observer 0. Handler của OnStateChanged tăng observer rồi gọi Toggle vào chính instance. Người thử gọi SetOn(true) một lần.

Theo guard của bài, tính Requests, Changes, Presentation, observer và state cuối. Result của lệnh lồng là gì? Nếu bỏ guard và cứ Toggle trong handler, vì sao “thêm DoOnce ở input” không giải quyết đúng trách nhiệm?

### Bài 5: bàn giao phản hồi có bằng chứng

Một nhóm báo: “Công tắc hoạt động vì nhìn thấy đèn sáng.” Không có log, chữ luôn là READY, và hai instance dùng cùng SwitchId. Trạng thái khóa chưa từng thử; build đóng gói chưa chạy.

Viết phiếu nhận xét tối đa tám mục, phân loại điều đã có bằng chứng, điều chưa biết và việc phải kiểm tiếp. Thiết kế ba ca thử dùng cả state, permission và phản hồi; không tự điền PASS cho ca chưa chạy.

### Bài 6: thêm một nguồn gọi mà không thêm luật

Một nút UI mới cần “tắt đèn A khi người chơi chọn chế độ yên tĩnh”. Nó có thể được bấm nhiều lần. Công tắc A có thể đang ON hoặc OFF và có thể LOCKED.

Chọn API, cách xử lý từng Result và cách khởi tạo UI mới. Nêu ít nhất hai việc UI không được làm. Bài không yêu cầu triển khai widget thực tế.

## 11. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án Bài 1–6, mở sau khi tự giải</summary>

**Bài 1.** Với counters theo thứ tự Requests/Changes/Presentation/Notifications:

| Lệnh | Result | State | Bộ đếm |
|---|---|---|---|
| SetOn(true) | CHANGED | ON | 1 / 1 / 2 / 1 |
| SetOn(true) | UNCHANGED | ON | 2 / 1 / 2 / 1 |
| SetOn(false) | CHANGED | OFF | 3 / 2 / 3 / 2 |
| SetOn(false) | UNCHANGED | OFF | 4 / 2 / 3 / 2 |
| Toggle | CHANGED | ON | 5 / 3 / 4 / 3 |

Hai lệnh lặp vẫn là hai lần đi vào API nên Requests tăng. Chúng không thay bIsOn, vì thế Changes và thông báo không tăng; trình bày cũng không cần dựng lại ở nhánh UNCHANGED theo hợp đồng này.

**Bài 2.** Sau khóa, đèn vẫn ON và nhãn ON — LOCKED, Presentation = 2. Cả SetOn(true) lẫn SetOn(false) trả LOCKED; Requests lần lượt 1 rồi 2, state giữ ON. Refresh tăng Presentation lên 3. Mở khóa tăng Presentation lên 4, nhãn ON — READY. SetOn(false) cuối trả CHANGED, đèn OFF, nhãn OFF — READY. Bộ đếm cuối Requests = 3, Changes = 1, Presentation = 5, Notifications = 1. Không trả UNCHANGED cho SetOn(true) đang khóa, bởi kiểm khóa đứng trước kiểm bằng nhau.

**Bài 3.** Tạo một bIsOn runtime tại công tắc; người chơi dùng RequestToggle, panel dùng RequestSetOn. Tay gạt, ánh sáng và chữ chỉ đọc bIsOn trong ApplyPresentation. Bốn ca nên có: khởi tạo ON trước input; SetOn(true) hai lần từ OFF; Toggle sau một Set từ nguồn khác; Refresh sau khi cố ý làm lệch một Component trên bản thử. So cả state và hình, không chỉ số lần input. FlipFlop không thể tự tái đồng bộ với một Boolean mà nó không đọc; thêm thêm Boolean ở widget sẽ làm nhiều bộ nhớ hơn.

**Bài 4.** Requests = 2 vì lệnh lồng vẫn vào RequestSetOn qua RequestToggle. Lệnh ngoài tạo đúng một chuyển đổi: Changes = 1, Presentation = 2, observer = 1, state cuối ON. Lệnh lồng trả BUSY vì guard đang true; không có chuyển đổi thứ hai. Nếu bỏ guard, mỗi notification lại dẫn tới một chuyển đổi và notification tiếp theo. DoOnce ở đầu input chỉ chặn đường input ấy, không đổi việc listener tự gửi lệnh. Sửa listener thành nơi tiêu thụ dữ liệu, không nơi tạo ý định đảo trong callback.

**Bài 5.** Một phiếu đủ chặt có thể ghi: (1) ảnh chỉ chứng minh ánh sáng được nhìn thấy tại một mốc; (2) chưa chứng minh state nguồn; (3) READY cố định không thể hiện permission; (4) Id trùng làm bằng chứng A/B không phân biệt; (5) chưa thử Set lặp; (6) chưa thử ON — LOCKED; (7) chưa thử độc lập A/B và refresh; (8) đóng gói giữ NOT RUN. Ba ca: init A OFF/B ON rồi snapshot riêng; A ON→khóa→SetOff bị LOCKED, chữ ON — LOCKED; A SetOn lặp từ hai nguồn, chỉ một chuyển đổi và B không đổi. Chỉ điền quan sát sau khi thực hiện, nếu không giữ NOT RUN hoặc BLOCKED.

**Bài 6.** UI dùng RequestSetOn(false), không Toggle. CHANGED nghĩa là đã có chuyển đổi; UNCHANGED nghĩa là ý định tắt đã được thỏa trong điều kiện được phép; LOCKED/NOT_READY/BUSY cần được thể hiện hoặc trì hoãn có chủ ý, không thông báo đã tắt. Khi UI được tạo, kiểm target hợp lệ và đọc state/permission hiện tại trước khi nghe các thay đổi sau. UI không được tự sửa bIsOn, không tắt riêng LampLight để giả kết quả và không phát lại Toggle từ notification. Nếu cần phản hồi khóa thay đổi tự động, thiết kế thêm thông báo permission hoặc cơ chế refresh rõ ràng; OnStateChanged của bài không đại diện mọi thay đổi quyền.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao nhìn thấy LampLight không đủ để kết luận bIsOn=true?
2. SetOn(true) hai lần và Toggle hai lần khác nhau về ý định lẫn state cuối như thế nào khi ban đầu OFF?
3. Vì sao khóa không nên ngầm tắt đèn trong hợp đồng của bài?
4. Một listener gắn sau khi công tắc đã bật cần làm gì để hiển thị đúng ngay?
5. Nếu gọi RefreshPresentation ba lần mà tay gạt trôi dần, graph có thể đang dùng thao tác nào sai?
6. Tại sao RequestSetOn không được đánh Pure?
7. BUSY bảo vệ trường hợp nào, và vì sao nó không phải giải pháp multiplayer?
8. Nếu LastResult cuối là CHANGED, có thể vẫn đã xảy ra một lời gọi trả BUSY trong quá trình xử lý không?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–8</summary>

1. Phần nhìn có thể bị sửa riêng, bị che hoặc chịu cấu hình render; bIsOn là dữ liệu luật được API sở hữu. Cần đối chiếu snapshot với phần trình bày, không suy ngược luật từ hình.
2. Hai Set cùng giá trị diễn đạt cùng đích ON, nên chỉ lần đầu từ OFF tạo chuyển đổi. Hai Toggle là hai lần đảo, lần lượt ON rồi OFF; không được thay một ý định gửi lại bằng Toggle.
3. Khóa chỉ nói có nhận yêu cầu thay đổi hay không. Tắt đèn là thay trạng thái nội dung; gộp chúng làm mất trường hợp ON — LOCKED và có thể phá bố cục ánh sáng.
4. Đọc snapshot hiện tại để khởi tạo, sau đó tiêu thụ notification về sau. Thông báo không phải lịch sử đầy đủ và init của bài không phát một chuyển đổi giả.
5. Có thể đang Add Relative Location trong mỗi refresh thay vì Set Relative Location tới vị trí mục tiêu. Đặt lại từ state khiến refresh không cộng dồn hình học.
6. Nó sửa state, tăng counters và phát notification; cần dây exec cho một lệnh có chủ đích. Getter Pure không được mang hiệu ứng thay đổi dữ liệu như vậy.
7. Nó chặn lời gọi lồng khi callback đang xử lý một lệnh đồng bộ của cùng instance. Nó không xác nhận quyền từ server, chống trùng gói tin hoặc điều phối nhiều máy.
8. Có. Lệnh lồng ghi BUSY rồi trả về; lệnh ngoài sau đó hoàn tất và ghi CHANGED. Phải lưu Return Value ở mỗi call site để thấy đầy đủ hai kết quả.

</details>

## 13. Checklist nghiệm thu

- [ ] Có một biến runtime bIsOn làm dữ liệu nguồn và không bị caller bên ngoài ghi trực tiếp.
- [ ] Tách bStartsOn, bCanOperate và bReady, không gộp chúng thành một Boolean.
- [ ] RequestSetOn có đủ nhánh NOT_READY, BUSY, LOCKED, UNCHANGED và CHANGED theo đúng thứ tự.
- [ ] RequestToggle chỉ tính giá trị đích và gọi cổng Set đúng một lần.
- [ ] ApplyPresentation chỉ dựng phần nhìn, không đổi state hoặc phát notification đổi state.
- [ ] Visibility chỉ đặt trên LampLight, tay gạt đi tới vị trí đích và chữ thể hiện cả state lẫn permission.
- [ ] A và B có Id, cấu hình ban đầu và reference phân biệt được.
- [ ] Khởi tạo state và phần nhìn đúng trước input, không giả lập một thao tác để làm nhãn xuất hiện.
- [ ] Listener bind một lần, đọc snapshot khi khởi tạo và không phát ngược ý định đổi state.
- [ ] Set lặp, hai Toggle, khóa, refresh và callback gọi lồng đều có bảng expected/observed riêng.
- [ ] Có bằng chứng ON — LOCKED và phản hồi không phụ thuộc duy nhất vào màu.
- [ ] Nhánh chẩn đoán gây lỗi phần nhìn và gọi lồng đã gỡ khỏi bản bàn giao.
- [ ] Kết quả chạy thật, suy luận fixture, BLOCKED và NOT RUN được phân biệt trong báo cáo.
- [ ] Không tuyên bố đã kiểm mạng, lưu game, đóng gói hoặc khả năng tiếp cận đầy đủ khi chưa thực hiện.

Một công tắc tốt không cần một graph khổng lồ. Nó cần ít trạng thái nhưng có nghĩa rõ, ít điểm cập nhật nhưng có kiểm quyền, và phản hồi đủ để người chơi cùng người phát triển biết điều gì thực sự xảy ra.

## Tài liệu tham khảo

- [Blueprint Variables — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): biến, khả năng chỉnh instance và giới hạn truy cập.
- [Functions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): input/output, quyền gọi và Pure/Impure.
- [Flow Control — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/flow-control-in-unreal-engine?application_version=5.6): Branch, Sequence, FlipFlop và các node kiểm luồng.
- [Point Lights — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/point-lights-in-unreal-engine?application_version=5.6): mobility và thuộc tính bật/tắt ánh sáng runtime.
- [Event Dispatchers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6): khai báo, bind và call thông báo.
- [Level Blueprint — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-blueprint-in-unreal-engine?application_version=5.6): reference tới Actor instance trong map thử.
- [Blueprint Communication Usage — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6): chọn hình thức giao tiếp theo quan hệ gọi/nhận.
- [Setting Up Input on an Actor](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-input-on-an-actor-in-unreal-engine?application_version=5.6): enable/disable input, controller và input priority; đối chiếu phiên bản engine.
- [Set Text — Text Render Component](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText): API Target/Text; trang nút có thể hiển thị phiên bản mới hơn các trang khái niệm của bài.
