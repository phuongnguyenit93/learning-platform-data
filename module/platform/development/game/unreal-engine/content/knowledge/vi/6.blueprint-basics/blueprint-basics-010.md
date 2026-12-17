# Giữ đồ thị dễ đọc bằng tên biến, nhóm trách nhiệm và luồng sự kiện gọn

> **Trọng tâm bài học:** Tổ chức tên, trách nhiệm và điểm vào để người đọc tìm được dữ liệu được ghi, chủ sở hữu và điều kiện cho phép từng nhánh chạy. **Nguyên tắc cốt lõi:** Khóa hợp đồng trước khi dọn, giữ mốc BEFORE rồi so từng snapshot và tác động sau mỗi thay đổi; ảnh graph gọn hoặc Count cuối bằng nhau không thay cho bằng chứng refactor tương đương.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Đặt tên biến, tham số và hàm theo ý nghĩa, đơn vị, phạm vi và quyền thay đổi.
- Chọn giữa comment, reroute, collapsed graph và function theo nhu cầu tổ chức hoặc dùng lại.
- Thu gọn Event Graph thành các điểm vào gọi những trách nhiệm có tên, không làm mất thứ tự kiểm tra.
- Chuyển một graph có các đoạn lặp sang cấu trúc dễ đọc hơn mà giữ nguyên kết quả, số lần cập nhật và phạm vi instance.
- Lập bộ bằng chứng trước/sau, nhận ra một thay đổi ngoài phạm vi và dừng refactor khi chưa chứng minh được tính tương đương.
- Dùng tìm tham chiếu, breakpoint và snapshot để trả lời một câu hỏi cụ thể thay vì thêm log vào mọi node.

## 1. Đọc được ý định quan trọng hơn ảnh graph gọn

Graph rộng không tự chứng minh thiết kế kém; một node DoEverything cũng không chứng minh thiết kế tốt. Người đọc cần tìm được điểm vào, input/Target, nơi ghi và lý do từ chối mà không đoán theo màu comment.

Phân biệt ba lớp thay đổi:

| Lớp | Ví dụ | Bằng chứng cần có |
|---|---|---|
| Trình bày | Di chuyển, comment, reroute | Kết nối và literal không đổi |
| Cấu trúc giữ hành vi | Tách helper có tham số rõ | Snapshot, thứ tự tác động và kết quả tương đương |
| Tính năng | Đổi giới hạn, thêm chống lặp | Hợp đồng mới, không gọi là chỉ dọn graph |

Nếu phát hiện lỗi cũ, ghi riêng và giữ baseline. Đừng sửa âm thầm rồi mất khả năng biết sự khác biệt đến từ refactor hay thay luật.

Bài lấy UE5.6, Windows PIE một người chơi, xử lý đồng bộ; không có mạng, latent/timer, physics hay lưu tiến trình. Menu/phím có thể khác theo phiên bản. Mọi bảng dưới là kỳ vọng suy ra từ hợp đồng, **không phải kết quả chạy Unreal**. Kết quả thực tế chưa có phải giữ NOT RUN.

## 2. Tên tốt phải giúp tìm đúng dữ liệu và đúng thời điểm

Tên biến là một phần của giao diện giữa người đọc và graph. `Value` không cho biết đó là số lượng, số centimet hay một giá trị đã chuẩn hóa. `CurrentCount` nói rõ hơn nhưng vẫn cần biết ai được ghi và nó thuộc phiên nào.

Những quy ước trong bảng sau là đề xuất cho bàn thử, không phải quy tắc bắt buộc của Unreal Engine.

| Loại | Quy ước của bài | Ví dụ |
|---|---|---|
| Trạng thái đang có | Danh từ thể hiện ý nghĩa | `CurrentCount` |
| Giới hạn theo số lượng | Nêu đại lượng | `CapacityCount` |
| Khoảng cách | Gắn đơn vị vào tên | `DetectionRadiusCm` |
| Thời lượng | Gắn đơn vị thời gian | `PreviewDurationSeconds` |
| Tỷ lệ không có đơn vị | Nêu miền ý nghĩa trong tooltip | `FillRatio`, miền dự kiến 0..1 |
| Boolean | Một mệnh đề có thể trả lời đúng/sai | `bIsReady`, `bCanAcceptStep` |
| Lệnh có thể thay trạng thái | Động từ và đối tượng | `ApplyCountStep` |
| Phép đọc | Nêu nội dung trả về | `GetPlaqueSnapshot` |
| Định dạng | Nêu dữ liệu đầu vào và đầu ra | `FormatCountCaption` |
| Biến chỉ dùng trong hàm | Tên có mốc hoặc vai trò cục bộ | `CountBeforeLocal` |

Không thêm hậu tố đơn vị vào đại lượng không mang đơn vị đó. `OpacityCm` gây hại hơn `Opacity`. Một tên dài nhưng sai ý nghĩa vẫn sai.

### 2.1. Tên Boolean phải giảm phủ định chồng nhau

So sánh hai điều kiện:

```text
Branch NOT NotDisabled
Branch bIsReady
```

Điều kiện thứ hai dễ trả lời hơn nếu “sẵn sàng” thực sự là ý nghĩa cần kiểm tra. Tuy nhiên, không được đổi `bNotDisabled` thành `bIsReady` chỉ bằng Rename khi hai khái niệm không tương đương. Một đối tượng không bị khóa vẫn có thể chưa khởi tạo xong.

Nếu cần đổi từ trạng thái âm sang dương, đó là thay đổi biểu diễn: phải đảo tất cả mặc định, nơi ghi và điều kiện sử dụng có liên quan. Bàn thử bên dưới chỉ đổi tên một biến đang mang nghĩa dương sang `bIsReady`, không đổi phép phủ định.

### 2.2. Mốc dữ liệu, category và tooltip

`CountBeforeLocal` giữ trạng thái trước một lần gọi; `CurrentCount` là trạng thái đang có. Không thay bản chụp Before bằng getter đọc lại sau commit. Chỉ tạo cache khi đã rõ thời điểm cập nhật và nguồn ghi, không phải vì dây đang dài.

Fixture dùng category `Config`, `Runtime|State`, `Runtime|Diagnostics`, `View`. Đây là quy ước tìm kiếm, không cấp hay chặn quyền ghi. Tooltip của CapacityCount cần nêu miền 1..8, đọc khi khởi tạo và không đổi giữa một lượt thử. [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6) mô tả các thuộc tính tổ chức này.

## 3. Gom theo trách nhiệm, không gom theo hình dạng

Ba cụm `Kiểm tra dữ liệu`, `Cập nhật trạng thái` và `Hiển thị trạng thái` có ích hơn ba cụm `Bên trái`, `Bên giữa` và `Bên phải`. Nhóm theo trách nhiệm cho biết khi cần sửa một quy tắc thì nên vào đâu.

Một ranh giới tốt thường có:

- Đầu vào có tên, kiểu và ý nghĩa rõ.
- Một câu mô tả điều cụm làm.
- Tác động có thể liệt kê.
- Một đầu ra hoặc trạng thái kết thúc có thể kiểm tra.
- Không âm thầm lấy thêm dữ liệu từ một nơi không thể hiện ở giao diện.

Nếu mô tả phải dùng “và sau đó còn làm vài việc khác”, thử chia lại. Ngược lại, không tách mỗi phép cộng thành một hàm riêng chỉ để tăng số hộp. Việc mở thêm graph cũng có chi phí nhận thức.

### 3.1. Phân biệt điểm vào với chủ sở hữu trạng thái

Hai sự kiện có thể cùng biểu đạt một ý định, chẳng hạn nút trên bảng và phím thử đều yêu cầu tăng một đơn vị. Hai điểm vào không nhất thiết cần hai bộ luật.

Cấu trúc mong muốn của fixture là:

```text
StepFromButton ─┐
               ├─ ApplyCountStep ─ kiểm tra ─ commit hoặc từ chối
StepFromKey ───┘

ResetFromController ─ ResetCount ─ giữ nguyên hoặc commit về 0

BeginPlay ─ InitializePlaque ─ khởi tạo và hiển thị lần đầu
```

Nhóm sự kiện không có nghĩa là tất cả event gọi một hàm tên `HandleEvent` rồi dùng chuỗi tên sự kiện để đoán việc cần làm. Tham số `DeltaCount` thể hiện rõ ý định hơn một chuỗi `"ButtonPlus"` được phân tích ở nhiều nơi.

### 3.2. Nhìn thấy được chủ sở hữu

AFTER chỉ ghi Count runtime trong CommitCount, còn InitializePlaque đặt baseline. RefreshPlaqueView chỉ ghi phần nhìn và chẩn đoán render, không tăng nghiệp vụ. Mở helper phải kiểm được ranh giới này; tên hàm không tự bảo đảm nó. Chưa cần thêm Component hay class khi một class với hợp đồng rõ đã đủ.

## 4. Comment, reroute, collapsed graph và function không thay thế nhau

Các công cụ tổ chức có ích khác nhau. Chọn công cụ theo điều cần giải quyết, không theo công cụ tạo ra node nhỏ nhất.

| Công cụ | Dùng để làm gì trong bài | Không nên suy ra |
|---|---|---|
| Comment box | Đặt vùng giải thích ý định hoặc bất biến | Node trong cùng hộp tự thành một giao dịch |
| Reroute | Làm đường kết nối dễ lần theo | Dữ liệu được lưu lại hoặc tính đúng một lần |
| Collapsed graph | Gom một phần graph vào subgraph để tổ chức | Các bản sao của cụm tự dùng chung một định nghĩa |
| Function | Đặt hợp đồng gọi lại, tham số và phạm vi rõ | Bất kỳ cụm node nào cũng chuyển hợp lệ mà không cần kiểm |
| Macro | Gói mẫu node có đặc điểm thực thi phù hợp | Macro là function có cùng mọi giới hạn và cách debug |

Epic mô tả collapsed graph thiên về tổ chức; function còn tạo một điểm gọi có thể dùng ở nơi khác. Vì vậy, việc lặp cùng luật ở nhiều nơi không được giải quyết chỉ bằng bọc mỗi bản lặp vào một collapsed graph riêng. Xem [Collapsing Graphs](https://dev.epicgames.com/documentation/en-us/unreal-engine/collapsing-graphs-in-unreal-engine?application_version=5.6).

### 4.1. Dùng công cụ với một câu hỏi cụ thể

Comment nên giải thích bất biến, chẳng hạn “không render trên lệnh từ chối vì parity kiểm số lần render”, thay vì lặp lại “cộng một”. Kèm nhãn chữ, không chỉ dựa màu.

Reroute giúp lần một kết nối đang bị che, không giữ dữ liệu quá khứ hay tạo cache. Kiểm lại cả nguồn và đầu nhận sau di chuyển; xem [Connecting Nodes](https://dev.epicgames.com/documentation/en-us/unreal-engine/connecting-nodes-in-unreal-engine?application_version=5.6).

Trước khi tách function, liệt kê input từ event, dữ liệu tạm, state cần tồn tại, ý nghĩa Self, thứ tự ghi và mọi đường từ chối. Fixture chỉ dùng xử lý đồng bộ không latent. Hàm ghi state để impure, formatter không mutation. Không sửa hành vi để ép một cụm không hợp lệ vào function; xem [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6).

## 5. Sản phẩm mẫu: khóa hợp đồng ReadablePlaque

Sản phẩm mẫu là một bảng đếm số vật mẫu đã trưng bày. Bảng có thể nhận một bước `+1` hoặc `-1` từ hai nguồn thử và có thể reset về 0. Không có logic gameplay khác.

Mục đích là so bản BEFORE dễ rối với bản AFTER rõ trách nhiệm. Hai bản phải trả cùng bộ snapshot khi nhận cùng chuỗi lệnh từ cùng trạng thái ban đầu.

### 5.1. Asset và đối tượng

Dựng trong một thư mục thử riêng:

```text
/Game/Learning/ReadablePlaque/
  E_PlaqueOutcome
  ST_PlaqueSnapshot
  BP_PlaqueBefore
  BP_PlaqueAfter
  BP_ReadabilityDriver
  L_ReadablePlaque
```

`BP_PlaqueAfter` được duplicate từ bản BEFORE đã có baseline, không dựng lại bằng trí nhớ. Không thay những Blueprint hiện có của dự án thật. Không di chuyển hoặc đổi tên asset đang được nơi khác dùng trong lúc làm bài.

Cây Component của mỗi plaque:

```text
SceneRoot
├─ BoardMesh       Static Mesh Component
├─ FullMarker      Static Mesh Component
└─ CounterText     Text Render Component
```

- `BoardMesh` dùng Cube có sẵn làm nền; collision tắt trong fixture.
- `FullMarker` dùng một mesh dễ nhận ra, nằm phía trên bảng; collision tắt, mặc định ẩn.
- `CounterText` có text mặc định `NOT INITIALIZED`, được đặt để camera đọc được.
- Tất cả giữ cùng hình học, vị trí tương đối và material giữa BEFORE/AFTER.
- `FullMarker` là dấu hiệu phụ cho trạng thái đầy; text vẫn nói số lượng để không chỉ dựa vào hình hoặc màu.

Không cần đếm chính xác kích thước mesh để kiểm hợp đồng. Đặt hai bảng cách nhau đủ xa để đọc nhãn instance. Nhãn thử là `Before_A` và `After_A`; hai bảng đối chứng thứ hai là `Before_B` và `After_B`.

### 5.2. Enum kết quả

Tạo `E_PlaqueOutcome` gồm:

| Giá trị | Ý nghĩa |
|---|---|
| `Ready` | Khởi tạo hợp lệ, chưa nhận lệnh |
| `NotReady` | Từ chối vì bảng chưa sẵn sàng |
| `InvalidStep` | Bước không phải +1 hoặc -1 |
| `AtLimit` | Bước hợp lệ nhưng vượt miền 0..CapacityCount |
| `Applied` | Có thay đổi số lượng |
| `Unchanged` | Reset được yêu cầu khi số lượng đã là 0 |

`AtLimit` không phân biệt trần và sàn trong bài này. Không tách thêm hai mã khi refactor vì đó là đổi hợp đồng. `Unchanged` không phải lỗi và không làm tăng `RejectedCount`.

### 5.3. Quyền ghi và dữ liệu

| Trường sau refactor | Kiểu | Mặc định | Nguồn ghi được cho phép |
|---|---|---:|---|
| `CapacityCount` | Integer | 4 | Class Defaults hoặc override trước PIE |
| `CurrentCount` | Integer | 0 | Khởi tạo; `CommitCount` khi thay đổi |
| `bIsReady` | Boolean | false | `InitializePlaque` |
| `CommandCount` | Integer | 0 | Đầu mỗi lệnh bước hoặc reset |
| `AppliedCount` | Integer | 0 | `CommitCount` |
| `RejectedCount` | Integer | 0 | `RejectCommand` |
| `StateRevision` | Integer | 0 | `CommitCount` |
| `ViewRefreshCount` | Integer | 0 | `RefreshPlaqueView` |
| `LastOutcome` | E_PlaqueOutcome | NotReady | Khởi tạo; đường trả kết quả của lệnh |
| `LastSourceId` | Name | None | Đầu mỗi lệnh |
| `LastRenderedCount` | Integer | 0 | `RefreshPlaqueView` |
| `LastRenderedCapacity` | Integer | 0 | `RefreshPlaqueView` |
| `LastRenderedCaption` | Text | NOT INITIALIZED | `RefreshPlaqueView` |
| `bLastRenderedFull` | Boolean | false | `RefreshPlaqueView` |

`CapacityCount` chỉ hợp lệ trong miền 1..8. Các ca của bài nhỏ nên phép cộng số nguyên bị chặn ở miền này, không đưa bài toán tràn số tùy ý vào refactor.

`SourceId` chỉ là nhãn chẩn đoán như `Button`, `Key` hoặc `Controller`. Nó **không phải mã chống gửi lặp**. Hai lệnh cùng SourceId vẫn là hai lệnh.

### 5.4. Snapshot để so sánh

`ST_PlaqueSnapshot` chứa đúng các trường trong bảng trạng thái, gồm `CapacityCount` và cả dấu vết render. Không đưa object reference vào struct này; mỗi bảng xuất bản sao các giá trị vô hướng/Text/Name để driver ghi nhận.

Bổ sung `InstanceTag` ở báo cáo của driver, không dùng nhãn Actor làm khóa luật. Khi so tính tương đương, bỏ qua tag BEFORE/AFTER nhưng giữ việc mỗi snapshot được lấy từ đúng đối tượng.

Bất biến của phiên đã sẵn sàng:

```text
0 <= CurrentCount <= CapacityCount
StateRevision == AppliedCount
ViewRefreshCount == AppliedCount + 1
CommandCount == AppliedCount + RejectedCount + số Reset Unchanged
LastRenderedCount == CurrentCount
LastRenderedCapacity == CapacityCount
bLastRenderedFull == (CurrentCount == CapacityCount)
```

## 6. Dựng BEFORE đầy đủ để có mốc đối chiếu

BEFORE cố ý dùng tên ngắn và lặp đoạn xử lý ở hai điểm vào. Nó không cố ý sai luật. Muốn kiểm refactor, cần một phiên bản cũ có thể giải thích, không chỉ một ảnh dây rối.

### 6.1. Đặt tên cũ theo bảng ánh xạ

| Tên cũ ở BEFORE | Tên rõ nghĩa dự kiến ở AFTER |
|---|---|
| `m` | `CapacityCount` |
| `x` | `CurrentCount` |
| `r` | `bIsReady` |
| `n` | `CommandCount` |
| `a` | `AppliedCount` |
| `e` | `RejectedCount` |
| `v` | `StateRevision` |
| `p` | `ViewRefreshCount` |

Các trường `LastOutcome`, `LastSourceId` và dấu vết render giữ tên từ đầu để báo cáo đỡ mơ hồ. Không có yêu cầu tạo tên xấu trong một dự án thật; đây là dữ liệu bài tập để người học thực hành Rename có kiểm soát.

Snapshot của BEFORE vẫn dùng field có tên đầy đủ. Khi Make Struct, nối `x` vào `CurrentCount`, `m` vào `CapacityCount`, các trường khác theo bảng. Nhờ vậy, hai phiên bản có cùng định dạng báo cáo dù thành viên bên trong khác tên.

### 6.2. Khởi tạo

Dựng `Event BeginPlay` trong BEFORE theo thứ tự sau:

```text
r = false
x = 0
n = 0
a = 0
e = 0
v = 0
p = 0
LastSourceId = None
LastOutcome = NotReady
LastRenderedCount = 0
LastRenderedCapacity = 0
LastRenderedCaption = NOT INITIALIZED
bLastRenderedFull = false

Nếu m < 1 hoặc m > 8: kết thúc, r vẫn false.
Nếu CounterText không hợp lệ: kết thúc, r vẫn false.
Nếu FullMarker không hợp lệ: kết thúc, r vẫn false.

r = true
LastOutcome = Ready
Thực hiện cụm RenderInline bên dưới đúng một lần.
```

Kiểm từng reference bằng nhánh exec trước khi gọi lên reference đó; không giả định một toán tử Boolean kết hợp sẽ bảo vệ mọi lời gọi dữ liệu như short-circuit của một ngôn ngữ khác.

`RenderInline` là tên mô tả trong tài liệu, **chưa phải function của BEFORE**. Dựng các node trực tiếp tại chỗ:

```text
CaptionLocal = Format Text "{Count} / {Capacity}" với Count=x, Capacity=m
FullLocal = (x == m)
CounterText.SetText(CaptionLocal)
FullMarker.SetVisibility(FullLocal, PropagateToChildren=false)
LastRenderedCount = x
LastRenderedCapacity = m
LastRenderedCaption = CaptionLocal
bLastRenderedFull = FullLocal
p = p + 1
```

Trong Event Graph, nếu cần giữ `CaptionLocal` ở bản BEFORE, có thể đi dây kết quả Format Text tới các nơi tiêu thụ vì nó chỉ định dạng từ dữ liệu không đổi trong cụm này. Không tạo một biến class mang tên “Local”. Ở AFTER, formatter và biến cục bộ của function sẽ cho ranh giới rõ hơn.

Node `Set Text` có Target là Text Render Component, không phải TextBlock của UMG. Node `Set Visibility` phải nhận chính `FullMarker`, không phải `Self`. Các trang API hiện hành cho [Set Text](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText) và [Set Visibility](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/SetVisibility) được hiển thị ở bản 5.9 khi tra cứu; đối chiếu pin thực tế trong editor 5.6, không suy rằng mọi màn hình giao diện giống nhau.

### 6.3. Hai điểm vào cho bước đếm

Tạo hai Custom Event, mỗi event có `DeltaCount` Integer và `SourceId` Name:

- `StepFromButton`.
- `StepFromKey`.

Dựng hai chuỗi node tương đương nhưng riêng biệt, không cho một event gọi event còn lại. Mỗi chuỗi thực hiện:

```text
LastSourceId = SourceId
n = n + 1

Nếu r == false:
    e = e + 1
    LastOutcome = NotReady
    kết thúc event

Nếu DeltaCount không bằng 1 VÀ không bằng -1:
    e = e + 1
    LastOutcome = InvalidStep
    kết thúc event

Candidate = x + DeltaCount
Nếu Candidate < 0 HOẶC Candidate > m:
    e = e + 1
    LastOutcome = AtLimit
    kết thúc event

x = Candidate
v = v + 1
a = a + 1
LastOutcome = Applied
RenderInline
kết thúc event
```

Đặt một Branch cho từng cổng theo đúng thứ tự. Không dùng `Clamp` để âm thầm giữ trong miền: ở bài này, bước vượt giới hạn phải bị từ chối và không refresh. Clamp sẽ biến nó thành hợp đồng khác.

### 6.4. Reset

Tạo `ResetFromController` với `SourceId` Name:

```text
LastSourceId = SourceId
n = n + 1

Nếu r == false:
    e = e + 1
    LastOutcome = NotReady
    kết thúc event

Nếu x == 0:
    LastOutcome = Unchanged
    kết thúc event

x = 0
v = v + 1
a = a + 1
LastOutcome = Applied
RenderInline
```

Reset không xóa lịch sử chẩn đoán. Nó không đưa `CommandCount`, `AppliedCount`, `RejectedCount` hay `StateRevision` về 0. Mốc mới chỉ có khi bắt đầu phiên PIE mới.

### 6.5. Đọc snapshot mà không thêm hành vi

Tạo `GetPlaqueSnapshot` trả `ST_PlaqueSnapshot`, Pure, chỉ Make Struct từ field của chính instance. Không dùng function này để tăng số lần “được đọc”.

Một pure getter không phải bản chụp lịch sử tự động. Driver lấy kết quả sau một lệnh đồng bộ rồi ghi nó vào biến snapshot của mình. Nếu để getter đọc lại sau lệnh tiếp theo, dữ liệu sẽ là thời điểm mới.

Không dùng số lần pure getter được đánh giá làm bộ đếm kiểm thử. Các thao tác có ý nghĩa đếm đều có exec và trường chẩn đoán riêng.

## 7. Bộ điều khiển và các ca parity độc lập

Tạo `BP_ReadabilityDriver` với reference Instance Editable:

| Biến | Kiểu |
|---|---|
| `BeforeTarget` | BP_PlaqueBefore Object Reference |
| `AfterTarget` | BP_PlaqueAfter Object Reference |
| `BeforeControl` | BP_PlaqueBefore Object Reference |
| `AfterControl` | BP_PlaqueAfter Object Reference |
| `CaseIndex` | Integer |
| `bCaseStarted` | Boolean, mặc định false |
| `ObservedRows` | Array của struct báo cáo do bạn định nghĩa |

Trong driver, không lưu hoặc đổi count trực tiếp trên plaque. Nó chỉ gọi ba Custom Event công khai và lấy snapshot.

### 7.1. Cách kích hoạt có thể lặp lại

Bàn thử dùng Windows PIE một người chơi. Ở driver:

1. `BeginPlay → Get Player Controller(0) → Enable Input(Self, PlayerController)`.
2. Thêm sự kiện phím `R Pressed`.
3. Nếu `bCaseStarted` true thì bỏ qua, không gửi lại chuỗi.
4. Kiểm các reference cần cho CaseIndex bằng nhánh exec.
5. Kiểm snapshot cả hai target cho biết Ready, trừ ca cố ý cấu hình không hợp lệ.
6. Nếu chưa đủ điều kiện, in `BLOCKED: TARGET_NOT_READY` và không đánh dấu case đã chạy.
7. Khi đủ điều kiện, đặt `bCaseStarted=true` rồi thực hiện case đã chọn một lần.

Click vào cửa sổ PIE trước khi nhấn R. Nếu project đã dùng R hoặc input bị nơi khác consume, chọn một phím thử khác, ghi lại lựa chọn và không thay input sản phẩm. Chỉ driver nhận input, các plaque không tự nhận phím. Đây là harness của bài, không phải thiết kế input nhiều người chơi. Cơ chế Enable Input được minh họa trong [Setting Up Input on an Actor](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-input-on-an-actor-in-unreal-engine?application_version=5.6).

Không dựa vào thứ tự BeginPlay giữa các Actor. Readiness được kiểm khi người thử kích hoạt. Không thêm Delay rồi gọi nó là bằng chứng rằng mọi đối tượng luôn sẵn sàng.

### 7.2. Ghi từng hàng trước khi chạy lệnh tiếp

Với một bước, driver làm tuần tự:

```text
Gọi event được chỉ định trên BeforeTarget.
Chụp snapshot BEFORE vào một biến báo cáo.
Gọi cùng event và cùng input trên AfterTarget.
Chụp snapshot AFTER vào một biến báo cáo.
So các field theo hợp đồng.
Append một hàng đã chứa cả hai bản giá trị vào ObservedRows.
Chỉ sau đó chuyển sang bước tiếp.
```

Hai lệnh không đồng thời. Case không có callback giữa hai lần gọi và không dùng thời gian làm đầu vào. Vì vậy, so trạng thái sau từng bước là có nghĩa trong phạm vi fixture.

Đừng chỉ so cuối chuỗi. Một bản sai có thể tăng thừa rồi reset, khiến số cuối bằng nhau nhưng `CommandCount` hoặc `ViewRefreshCount` khác nhau.

### 7.3. R1: đường thường, reset và reset không đổi

Cả hai target có CapacityCount = 4. Mỗi phiên bắt đầu Count = 0, Applied = Rejected = Revision = Command = 0, ViewRefresh = 1.

| Bước | Nguồn và lệnh | Count | Command | Applied | Rejected | Revision | Refresh | Outcome |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 1 | Button, +1 | 1 | 1 | 1 | 0 | 1 | 2 | Applied |
| 2 | Key, +1 | 2 | 2 | 2 | 0 | 2 | 3 | Applied |
| 3 | Button, -1 | 1 | 3 | 3 | 0 | 3 | 4 | Applied |
| 4 | Controller, reset | 0 | 4 | 4 | 0 | 4 | 5 | Applied |
| 5 | Controller, reset | 0 | 5 | 4 | 0 | 4 | 5 | Unchanged |

Cả hai bảng hiển thị `0 / 4` ở cuối, FullMarker ẩn. `LastSourceId=Controller`. Một bản gọi refresh sau reset không đổi sẽ có Refresh = 6, nên không đạt parity dù ảnh cuối đúng.

### 7.4. R2: trần và sàn, không clamp

Dừng PIE, đặt CapacityCount = 2 cho cả target, mở phiên mới. Không dùng R2 nối tiếp R1.

| Bước | Lệnh | Count | Command | Applied | Rejected | Revision | Refresh | Outcome |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 1 | Button, +1 | 1 | 1 | 1 | 0 | 1 | 2 | Applied |
| 2 | Key, +1 | 2 | 2 | 2 | 0 | 2 | 3 | Applied |
| 3 | Key, +1 | 2 | 3 | 2 | 1 | 2 | 3 | AtLimit |
| 4 | Button, -1 | 1 | 4 | 3 | 1 | 3 | 4 | Applied |
| 5 | Button, -1 | 0 | 5 | 4 | 1 | 4 | 5 | Applied |
| 6 | Key, -1 | 0 | 6 | 4 | 2 | 4 | 5 | AtLimit |

Ở bước 2 và bước 3, FullMarker đều hiện. Bước 3 không được phát sinh lần render mới. Ở bước 6, dữ liệu vẫn 0 và last caption vẫn `0 / 2`.

### 7.5. R3: bước không hợp lệ

Phiên mới, CapacityCount = 4:

| Bước | Lệnh | Count | Command | Applied | Rejected | Revision | Refresh | Outcome |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 1 | Button, 0 | 0 | 1 | 0 | 1 | 0 | 1 | InvalidStep |
| 2 | Key, +2 | 0 | 2 | 0 | 2 | 0 | 1 | InvalidStep |
| 3 | Button, -3 | 0 | 3 | 0 | 3 | 0 | 1 | InvalidStep |
| 4 | Key, +1 | 1 | 4 | 1 | 3 | 1 | 2 | Applied |

Đây là phép kiểm chống “làm gọn” sai bằng cách bỏ cổng `DeltaCount ∈ {-1,+1}`. Bài không hỗ trợ lệnh tăng tùy ý, dù biến đầu vào là Integer.

### 7.6. R4: không làm thay đổi instance đối chứng

Phiên mới, bốn bảng đều CapacityCount = 4. Chỉ gửi hai lệnh Button +1 tới Before_A và After_A. Không gọi vào Before_B hoặc After_B.

Kỳ vọng:

- A của cả hai bản: Count = 2, Command = 2, Applied = 2, Rejected = 0, Revision = 2, Refresh = 3.
- B của cả hai bản: Count = 0, Command = 0, Applied = 0, Rejected = 0, Revision = 0, Refresh = 1.
- RenderedCount của B vẫn 0; LastSourceId của B vẫn None.
- Các reference Component của A phải là Component thuộc A, không phải các đối tượng lấy từ B khi copy graph.

Nếu sau khi tách function bạn kéo nhầm reference từ driver vào thay `Self`, case này sẽ bắt được lỗi phạm vi.

### 7.7. R5: ưu tiên NotReady trước bước sai

Dừng PIE, đặt CapacityCount = 0 trên cả hai target. Đây là đầu vào cố ý không hợp lệ, chạy độc lập.

Khởi tạo phải giữ Ready=false, Command=Applied=Rejected=Revision=Refresh=0, caption vẫn `NOT INITIALIZED`, FullMarker mặc định ẩn.

| Bước | Lệnh | Count | Command | Applied | Rejected | Revision | Refresh | Outcome |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 1 | Key, +2 | 0 | 1 | 0 | 1 | 0 | 0 | NotReady |
| 2 | Controller, reset | 0 | 2 | 0 | 2 | 0 | 0 | NotReady |

`+2` cũng sai loại bước, nhưng hợp đồng kiểm Ready trước. Đảo thứ tự cổng có thể cho InvalidStep ở bước 1. Đó là thay đổi kết quả quan sát được, không phải chỉ sắp lại node.

Sau ca này, dừng PIE và trả CapacityCount = 4 trước ca khác. Không sửa biến hiệu lực giữa một phiên rồi gọi nó là cùng baseline.

### 7.8. R6: cùng nhãn nguồn không phải cùng yêu cầu

Phiên mới, CapacityCount = 4. Gọi `StepFromButton(+1, Button)` hai lần liên tiếp, cùng dữ liệu đầu vào.

Kỳ vọng Count = 2, Command = 2, Applied = 2, Rejected = 0, Revision = 2, Refresh = 3. Không loại lần thứ hai chỉ vì SourceId giống nhau.

## 8. Refactor AFTER theo từng bước nhỏ

Duplicate BP_PlaqueBefore thành BP_PlaqueAfter bằng Editor sau khi baseline giải thích được. Không dựng lại từ trí nhớ hoặc đổi caller thật của dự án.

### 8.1. Bố cục và tên trước, cấu trúc sau

Thêm comment theo bốn điểm vào, di chuyển node và reroute vừa đủ nhưng không đổi dây/literal. Compile rồi kiểm parity. Nếu khác, khoanh thao tác vừa làm trước khi tiếp tục.

Rename từng thành viên trong My Blueprint theo bảng cũ/mới. Không xóa rồi tạo field mới để giả Rename. Kiểm Class Defaults, override A/B, mọi Get/Set, Compile và phạm vi caller; giữ kiểu, mặc định, payload event, schema snapshot và thứ tự cổng. Category không cấp quyền ghi. Không dùng lệnh xóa biến unused toàn class để dọn.

### 8.2. Tạo hợp đồng helper trong cùng class

| Function | Giao diện | Trách nhiệm |
|---|---|---|
| InitializePlaque | Impure | Baseline, kiểm input/ref, Ready và render đầu |
| ApplyCountStep | Impure: DeltaCount, SourceId → Outcome | Xác nhận một lệnh bước |
| ResetCount | Impure: SourceId → Outcome | Reset hoặc Unchanged |
| RejectCommand | Impure: Outcome | Tăng Rejected, ghi kết quả |
| CommitCount | Impure: NewCount | Một nơi ghi thay đổi runtime |
| RefreshPlaqueView | Impure | Phần nhìn và chẩn đoán render |
| FormatCountCaption | Pure: CountValue, CapacityValue → Text | Chỉ định dạng |
| GetPlaqueSnapshot | Pure → Snapshot | Chỉ đọc instance |

Helper nội bộ để Private khi phù hợp; giữ điểm vào/getter caller cần. Không chuyển helper đang ghi state sang Function Library: cần giữ đúng Self. Trong ApplyCountStep, dùng CountBeforeLocal và CandidateLocal kiểu Integer để chụp mốc của một lần gọi, không biến chúng thành state class.

### 8.3. Chuyển từng đoạn và gỡ đường cũ

Tách render trước, giữ đúng Format Text/Target; thay từng bản inline bằng call. Sau mỗi thay đổi, Compile và kiểm. Tách luật rồi nối hai event adapter độc lập, mỗi event chỉ gọi ApplyCountStep một lần.

Không giữ cụm cũ còn exec “để đề phòng”. Giữ mốc bằng asset BEFORE/revision, không bằng hai đường cùng mutation. Event Graph cuối chỉ có BeginPlay→Initialize, hai nguồn→Apply và reset→ResetCount. Cả hai bản không dùng Tick để giữ text.

Không chuyển latent node vào function rồi đổi hành vi để hết lỗi Compile. Pure formatter không có log hoặc counter; ViewRefreshCount trên exec là bằng chứng render. Chi tiết helper ở mục9 là giả mã nối node, không phải đoạn có thể dán trực tiếp vào Editor.

## 9. Đọc graph AFTER như một hợp đồng

Dưới đây là giả mã chỉ dẫn nối node, không phải code có thể dán trực tiếp vào Blueprint. `return` tương ứng đường exec kết thúc tại Return Node của function.

### 9.1. ApplyCountStep

```text
ApplyCountStep(DeltaCount, SourceId) -> Outcome
    LastSourceId = SourceId
    CommandCount = CommandCount + 1

    nếu bIsReady == false:
        RejectCommand(NotReady)
        return NotReady

    nếu DeltaCount != 1 VÀ DeltaCount != -1:
        RejectCommand(InvalidStep)
        return InvalidStep

    CountBeforeLocal = CurrentCount
    CandidateLocal = CountBeforeLocal + DeltaCount

    nếu CandidateLocal < 0 HOẶC CandidateLocal > CapacityCount:
        RejectCommand(AtLimit)
        return AtLimit

    CommitCount(CandidateLocal)
    return Applied
```

`RejectCommand` chỉ tăng RejectedCount và gán LastOutcome. Nó không tăng CommandCount vì đầu lệnh đã làm việc đó. Nó không đổi LastSourceId vì nguồn cũng đã được ghi một lần ở đầu lệnh.

Tên `RejectCommand` không cho phép caller tùy ý gọi nó để sửa số liệu. Chỉ hai function lệnh dùng helper này trong fixture.

### 9.2. ResetCount và CommitCount

```text
ResetCount(SourceId) -> Outcome
    LastSourceId = SourceId
    CommandCount = CommandCount + 1

    nếu bIsReady == false:
        RejectCommand(NotReady)
        return NotReady

    nếu CurrentCount == 0:
        LastOutcome = Unchanged
        return Unchanged

    CommitCount(0)
    return Applied

CommitCount(NewCount)
    CurrentCount = NewCount
    StateRevision = StateRevision + 1
    AppliedCount = AppliedCount + 1
    LastOutcome = Applied
    RefreshPlaqueView()
```

`CommitCount` giả định caller đã kiểm hợp lệ và NewCount thực sự khác CurrentCount. Đó là precondition được ghi rõ trong tooltip/helper comment. Không mở helper này thành API cấu hình chung rồi cho caller ngoài truyền số tùy ý.

Nếu muốn `CommitCount` tự kiểm thêm và trả lỗi, cần lập hợp đồng mới cho helper và kiểm những caller hiện có. Đừng thêm nhánh mà để caller luôn return Applied dù commit đã từ chối.

### 9.3. RefreshPlaqueView không được ghi luật

```text
RefreshPlaqueView()
    CaptionLocal = FormatCountCaption(CurrentCount, CapacityCount)
    FullLocal = (CurrentCount == CapacityCount)
    CounterText.SetText(CaptionLocal)
    FullMarker.SetVisibility(FullLocal, false)

    LastRenderedCount = CurrentCount
    LastRenderedCapacity = CapacityCount
    LastRenderedCaption = CaptionLocal
    bLastRenderedFull = FullLocal
    ViewRefreshCount = ViewRefreshCount + 1
```

Trong function này, tạo `CaptionLocal` Text và `FullLocal` Boolean là local thật. Getter của model chỉ cấp dữ liệu. Không nối setter `CurrentCount` vào nhánh “nếu text trống” hoặc “nếu marker chưa hiện”.

Việc thêm log vào formatter pure sẽ phá ranh giới theo dõi. Nếu cần biết RefreshPlaqueView chạy bao nhiêu lần, đã có ViewRefreshCount trên đường exec.

### 9.4. Sơ đồ quyết định của phép refactor

```mermaid
flowchart TD
    A["Chọn graph và khóa phạm vi"] --> B["Đọc hợp đồng và snapshot BEFORE"]
    B --> C{"Baseline có giải thích được?"}
    C -- Không --> D["Ghi lỗi hoặc thiếu dữ kiện; dừng"]
    C -- Có --> E["Chỉ sửa bố cục và tên"]
    E --> F["Compile và đối chiếu ca thử"]
    F --> G{"Kết quả còn tương đương?"}
    G -- Không --> H["Khoanh thay đổi nhỏ nhất; phục hồi"]
    G -- Có --> I["Tách một trách nhiệm với input rõ"]
    I --> J["Gỡ đường cũ khỏi AFTER"]
    J --> K["So từng snapshot và side effect"]
    K --> L{"Có nhánh thiếu hoặc tác động thừa?"}
    L -- Có --> H
    L -- Không --> M["Lặp cho trách nhiệm tiếp theo"]
    M --> N["Kiểm cả hai nguồn và instance B"]
    N --> O["Lưu, mở lại và chạy lại"]
    O --> P["Bàn giao parity cùng giới hạn chưa thử"]
```

Sơ đồ có đường dừng. Nếu baseline đang không hợp lệ hoặc một lần đổi tên làm mất override, không đi thẳng tới “đã gọn” để che kết quả chưa hiểu.

## 10. Bố cục và tìm kiếm phải hỗ trợ câu hỏi đang đọc

Ở mức zoom vừa, Event Graph nên lộ bốn điểm vào; ApplyCountStep lộ ba cổng và một commit; RefreshPlaqueView lộ đúng Target của hai setter. Giữ nhánh lỗi sát điều kiện, chọn hướng exec nhất quán và đặt nguồn dữ liệu gần nơi dùng. Không đặt mục tiêu số pixel hoặc số node chung cho mọi graph.

Các lệnh comment quanh selection, zoom và tìm trong Blueprint có trong [Blueprint Editor Cheat Sheet](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-editor-cheat-sheet-in-unreal-engine?application_version=5.6). Bộ phím cá nhân có thể khác.

Find References giúp kiểm writer/caller, nhưng phải đọc đúng member/class và phạm vi. Kết quả rỗng không chứng minh không còn consumer ngoài phạm vi hoặc chuỗi tên ở dữ liệu khác. Không resave hàng loạt hay xóa mọi biến “unused” chỉ để dọn fixture. Xem [Blueprint Editor Menu](https://dev.epicgames.com/documentation/en-us/unreal-engine/menu-for-the-blueprints-visual-scripting-editor-in-unreal-engine?application_version=5.6).

Dây ngắn hoặc ít node top-level không phải số đo CPU. Bài chỉ kiểm khả năng đọc, số nơi cần sửa và parity. Chưa có phép đo riêng thì không báo FPS, thời gian thực thi hoặc memory đã cải thiện.

## 11. Kiểm chứng, debug vừa đủ và bàn giao

Bộ kiểm trước/sau cần đọc cả dữ liệu lẫn tác động. Compile thành công chỉ là một cổng, không thay cho chạy những ca đã khóa.

Ba lựa chọn thiết kế cần giữ khi bàn giao:

1. **Snapshot giá trị sau từng lệnh:** cùng Count cuối có thể che một lần commit hoặc render thừa rồi reset. Dữ liệu vô hướng/Text/Name đã chụp giúp so hai phiên bản mà không vô tình đọc lại state mới qua object reference.
2. **Adapter mỏng, một đường commit trong AFTER:** Button và Key vẫn là hai nguồn nhưng dùng cùng thứ tự xác nhận. Tách phần nhìn khỏi CommitCount giúp tìm writer và giới hạn phạm vi sửa, không phải lời hứa rằng function ít node sẽ nhanh hơn.
3. **Ca độc lập kèm control B:** cap 2, cap 0 và cap 4 kiểm các hợp đồng khác nhau. Phiên mới cho từng ca và đối chứng B giúp phân biệt thay luật, sai khởi tạo và ghi nhầm instance; không ghép kết quả từ các baseline khác nhau thành một lượt PASS.

### 11.1. Bảng nghiệm thu RP-01 đến RP-12

| Mã | Given — mốc đầu vào | When — phép kiểm | Then — đầu ra cần đối chiếu |
|---|---|---|---|
| RP-01 | Map và bốn plaque đúng mục 5, mỗi ref có danh tính riêng | Đọc các ref của driver trước R | Trỏ đúng BEFORE/AFTER; control B khác target A và không có ref trống; sai thì BLOCKED trước gửi lệnh |
| RP-02 | Phiên mới với cap 4, chưa gửi lệnh | Chụp cả hai target sau khởi tạo | Ready, Count 0, Command/Applied/Rejected/Revision 0, Refresh 1, caption `0 / 4`; không suy Ready từ một khoảng Delay |
| RP-03 | Baseline RP-02 | Gửi năm lệnh R1, chụp sau từng bước | Mọi field so sánh khớp; cuối Count0/Command5/Applied4/Rejected0/Revision4/Refresh5, Unchanged; hai nguồn đi cùng luật |
| RP-04 | Phiên mới, cap 2 | Gửi sáu lệnh R2 | Hai nhánh AtLimit không render thêm; cuối Count0/Command6/Applied4/Rejected2/Revision4/Refresh5; không clamp để che khác biệt |
| RP-05 | Phiên mới, cap 4 | Gửi bốn lệnh R3 | Ba lệnh đầu InvalidStep, không render; lệnh cuối Applied, Count1/Command4/Applied1/Rejected3/Revision1/Refresh2 |
| RP-06 | Bốn plaque cùng baseline cap 4 | R4 chỉ gửi hai Button +1 tới A | Cả hai A Count2/Command2/Applied2/Revision2/Refresh3; cả hai control B giữ nguyên toàn snapshot, kể cả LastSourceId=None |
| RP-07 | Phiên mới, cap 0 nên chưa Ready | R5 gửi Key +2 rồi reset | Cả hai kết quả NotReady, không InvalidStep; cuối Count0/Command2/Applied0/Rejected2/Revision0/Refresh0, caption `NOT INITIALIZED` |
| RP-08 | Phiên mới, cap 4 | R6 gửi cùng Button +1 hai lần | Cả hai lần Applied; Count2/Command2/Applied2/Revision2/Refresh3, không loại lệnh theo SourceId |
| RP-09 | AFTER đã tách helper | Tìm mọi writer Count và lần theo đường chấp nhận | Runtime Count chỉ ghi ở CommitCount; InitializePlaque là ngoại lệ baseline; ba cổng từ chối không commit |
| RP-10 | Các nhánh reject/Unchanged và Apply đã có snapshot | Mở RefreshPlaqueView, đối chiếu writer và số lần gọi | Không Set Count/Revision/Applied trong view; chỉ cập nhật phần nhìn/chẩn đoán render, giữ mọi số của R1–R6 |
| RP-11 | Đã Compile và Save đúng asset/map | Mở lại, đọc overrides/ref rồi lặp từng ca với baseline riêng | Cấu hình và snapshot vẫn khớp; thiếu lần chạy lại giữ NOT RUN, lỗi lưu hoặc ref giữ BLOCKED |
| RP-12 | Có snapshot từng bước và danh sách phần chưa thử | Chốt báo cáo theo từng RP và R | PASS chỉ khi có bằng chứng quan sát; khác field là FAIL; chưa có baseline/input/Target là BLOCKED, chưa thực hiện là NOT RUN |

### 11.2. Debug vừa đủ

Nếu R1 có Refresh6 thay vì5, chọn Debug Object After_A, đặt breakpoint ở call RefreshPlaqueView, ghi bước lệnh/Outcome/call stack mỗi lần dừng. Reset thứ hai là ứng viên vì Unchanged không render theo hợp đồng; sửa counter cuối phiên chỉ che tác động thừa.

Watch thuộc lần node đã thực thi; pin chưa chạy có thể chưa có dữ liệu. Không đọc Watch cũ hoặc sai instance như bằng chứng lệnh hiện tại. Tra [Blueprint Debugging Example](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6). Sau điều tra chỉ tắt breakpoint chẩn đoán của fixture, không xóa breakpoint Blueprint khác.

### 11.3. Mẫu bàn giao trung thực

Mẫu sau là cấu trúc đã điền danh tính và kỳ vọng của bài, chưa có kết quả chạy:

```json
{
  "fixture": "ReadablePlaque",
  "engineTarget": "Unreal Engine 5.6",
  "level": "/Game/Learning/ReadablePlaque/L_ReadablePlaque",
  "beforeClass": "/Game/Learning/ReadablePlaque/BP_PlaqueBefore",
  "afterClass": "/Game/Learning/ReadablePlaque/BP_PlaqueAfter",
  "driverClass": "/Game/Learning/ReadablePlaque/BP_ReadabilityDriver",
  "outcomeEnum": "/Game/Learning/ReadablePlaque/E_PlaqueOutcome",
  "snapshotStruct": "/Game/Learning/ReadablePlaque/ST_PlaqueSnapshot",
  "instanceRoles": {
    "targets": ["Before_A", "After_A"],
    "controls": ["Before_B", "After_B"]
  },
  "comparison": "after-each-command-value-snapshot",
  "stateChangesInScope": false,
  "expectedR1Final": {
    "capacityCount": 4,
    "currentCount": 0,
    "commandCount": 5,
    "appliedCount": 4,
    "rejectedCount": 0,
    "stateRevision": 4,
    "viewRefreshCount": 5,
    "lastOutcome": "Unchanged",
    "lastSourceId": "Controller",
    "caption": "0 / 4",
    "fullMarkerVisible": false
  },
  "expectedIndependentFinals": {
    "counterOrder": ["count", "command", "applied", "rejected", "revision", "refresh"],
    "R2": {"capacity": 2, "counters": [0, 6, 4, 2, 4, 5], "outcome": "AtLimit", "source": "Key", "caption": "0 / 2", "fullMarker": false},
    "R3": {"capacity": 4, "counters": [1, 4, 1, 3, 1, 2], "outcome": "Applied", "source": "Key", "caption": "1 / 4", "fullMarker": false},
    "R4Targets": {"capacity": 4, "counters": [2, 2, 2, 0, 2, 3], "outcome": "Applied", "source": "Button", "caption": "2 / 4", "fullMarker": false},
    "R4Controls": {"capacity": 4, "counters": [0, 0, 0, 0, 0, 1], "outcome": "Ready", "source": "None", "caption": "0 / 4", "fullMarker": false},
    "R5": {"capacity": 0, "ready": false, "counters": [0, 2, 0, 2, 0, 0], "outcome": "NotReady", "source": "Controller", "caption": "NOT INITIALIZED", "fullMarker": false},
    "R6": {"capacity": 4, "counters": [2, 2, 2, 0, 2, 3], "outcome": "Applied", "source": "Button", "caption": "2 / 4", "fullMarker": false}
  },
  "observedAcceptance": null,
  "handoffStatus": "NOT RUN",
  "runStatus": {
    "R1": "NOT RUN",
    "R2": "NOT RUN",
    "R3": "NOT RUN",
    "R4": "NOT RUN",
    "R5": "NOT RUN",
    "R6": "NOT RUN",
    "saveReopenRepeat": "NOT RUN"
  },
  "observedRows": null,
  "unverified": [
    "multiplayer",
    "save-game persistence",
    "async callbacks",
    "packaged build",
    "performance"
  ]
}
```

Trường `stateChangesInScope=false` nghĩa là yêu cầu refactor không chủ ý đổi hành vi trạng thái, không có nghĩa object không được phép tăng count khi chơi. `expectedIndependentFinals` là dữ liệu tham chiếu cho hai phiên bản, không phải observed; R4 tách riêng target và control. Các số cuối chỉ giúp rà nhanh, không thay bảng snapshot sau từng lệnh hoặc các giá trị khởi tạo chưa render ở R5.

Bộ bàn giao tối thiểu gồm:

- Ảnh BEFORE và AFTER ở mức tổng quan.
- Ảnh ba function quan trọng: ApplyCountStep, CommitCount, RefreshPlaqueView.
- Bảng ánh xạ tên cũ/mới và danh sách helper.
- Snapshot từng bước của sáu ca.
- Kết quả Compile, Save và mở lại đúng map.
- Lỗi còn mở, điều chưa chạy, phiên bản engine và cấu hình input của harness.
- Một câu mô tả thay đổi không được làm trong lượt này.

Nếu bất kỳ field của cặp trước/sau khác nhau, đánh FAIL cho ca đó và dừng chốt refactor; giữ hàng đầu tiên khác cùng thay đổi nhỏ nhất để điều tra hoặc phục hồi. Nếu chưa lấy được target, input không tới driver, baseline không giải thích được hoặc Save lỗi, đánh BLOCKED; không gửi tiếp chuỗi để tạo một báo cáo trông đủ hàng. Ca chưa thực hiện giữ NOT RUN, `observedRows`/`observedAcceptance` chỉ được điền từ quan sát thật. Không sửa báo cáo kỳ vọng để khớp graph mới trước khi hiểu sự khác biệt.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân cần kiểm | Hệ quả | Cách sửa và bằng chứng |
|---|---|---|---|
| Graph còn một hộp DoEverything | Chỉ collapse toàn bộ, không có hợp đồng con | Người đọc phải mở sâu mới biết nơi ghi | Chia theo input, quyết định, commit, view; tìm được writer từ tên và call site |
| Comment đẹp nhưng luật vẫn lặp | Mỗi nguồn có bản thuật toán riêng | Lần sửa sau chỉ cập nhật một nguồn | Gom hai adapter vào ApplyCountStep; chạy R1 với cả nguồn |
| Một input tăng hai lần | Đường cũ còn exec hoặc Button gọi cả Key và helper | Command/Applied tăng thừa | Giữ một route mỗi event; kiểm snapshot sau từng lệnh |
| Số cuối đúng nhưng Refresh dư | Render ở cuối mọi nhánh | Side effect khác baseline, có thể gây hiệu ứng lặp | Không refresh trên reject/Unchanged trong fixture; R1/R2 kiểm số lần |
| Xóa x rồi tạo CurrentCount mới | Nhầm thay schema với Rename | Mất giá trị hoặc consumer vẫn giữ field cũ | Rename trong Editor và kiểm Defaults, instance overrides, Get/Set |
| Đổi NotDisabled thành IsReady | Đồng nhất hai nghĩa khác nhau | Nhánh vốn cho phép nay bị chặn hoặc ngược lại | Viết bảng chân trị trước; coi đổi biểu diễn Boolean là thay đổi riêng |
| Tách helper nhưng Candidate đọc lại Count sau commit | Mất mốc Before | Bằng chứng nói sai trạng thái đầu | Lưu CountBeforeLocal và CandidateLocal trước mutation |
| Pure formatter có Print hay tăng counter | Dùng pure như event | Số log/lần gọi khó dự đoán từ exec | Formatter chỉ trả Text; đo ViewRefresh trên đường impure |
| Kiểm InvalidStep trước Ready | Đảo cổng vì thích bố cục | R5 trả mã khác baseline | Khôi phục thứ tự hợp đồng; không chỉ kiểm Count |
| Clamp thay nhánh AtLimit | Muốn ít node hơn | Lệnh vượt giới hạn bị coi đã xử lý | Giữ reject rõ và đối chiếu R2 |
| Reset được sửa thành khởi tạo lại | Dùng lại helper sai trách nhiệm | Xóa chẩn đoán, Revision lùi về 0 | Reset chỉ commit Count=0 khi cần, không gọi Initialize |
| Dùng SourceId để loại lệnh lặp | Tự thêm cơ chế ngoài phạm vi | R6 không còn tương đương | Giữ SourceId là nhãn; yêu cầu dedupe thật phải có hợp đồng mới |
| Nhìn Watch ở Before_A khi đang thử After_A | Debug Object sai | Điều tra một lỗi không tồn tại ở target | Ghi instance vào báo cáo và chọn đúng Debug Object |
| Chỉ Save mà chưa Compile, hoặc ngược lại | Gộp hai cổng xác minh | Bản mở lại không như trạng thái vừa xem | Compile, Save đúng asset/map rồi mở lại và chạy lại |
| Tuyên bố nhanh hơn vì graph ngắn | Không có phép đo runtime | Quyết định tối ưu không có cơ sở | Báo lợi ích đọc/kiểm; nếu cần hiệu năng thì tạo phép đo riêng |

## 13. Bài thực hành

Mỗi bài dưới đây có dữ kiện riêng. Làm trước khi mở đáp án. Không cần chạy các bài theo thứ tự để có đầu vào cho bài sau.

### Bài 1: đổi tên mà không đổi đại lượng

Một Blueprint có:

- `t` Float: thời gian chờ, giá trị 0,5 giây.
- `d` Float: bán kính tìm mục tiêu, giá trị 250 centimet.
- `done` Boolean: true chỉ khi đã hoàn thành khởi tạo.
- `val` Integer: số lượng hiện tại, miền 0..6.
- Một biến class `tmp` dùng duy nhất để giữ giá trị trước trong function `ApplyStep`, không được truy cập ở nơi khác.

Hãy đặt tên mới, chỉ rõ đơn vị, quyết định scope của tmp và ghi hai thứ không được thay trong lượt Rename. Không yêu cầu đổi mọi biến thành public.

### Bài 2: phát hiện parity giả

Hai bản nhận cùng chuỗi năm lệnh ở R1 với cap 4. Cả hai cuối cùng hiển thị `0 / 4`.

Báo cáo BEFORE: Command 5, Applied 4, Rejected 0, Revision 4, Refresh 5.

Báo cáo AFTER: Command 5, Applied 4, Rejected 0, Revision 4, Refresh 6.

1. Có đạt refactor giữ hành vi không?
2. Nhánh nào trong R1 đáng điều tra đầu tiên?
3. Đặt một breakpoint ở đâu và cần ghi thêm dữ liệu gì?
4. Vì sao không giảm Refresh đi 1 ở cuối phiên để báo cáo khớp?

### Bài 3: chọn công cụ đúng việc

Bạn có bốn vấn đề độc lập:

A. Một dây SourceId đi sau các node che đầu nhận, thuật toán không lặp.

B. Ba nguồn yêu cầu có cùng một luật xác nhận số lượng và cùng tác động.

C. Một cụm 12 node chỉ dùng tại một chỗ, cần đặt tên một giai đoạn nội bộ, không cần API dùng lại.

D. Cần giải thích vì sao nhánh từ chối không phát hiệu ứng.

Chọn công cụ phù hợp cho từng vấn đề và một điều công cụ đó không tự bảo đảm. Không coi bọc thành một hộp là giải quyết mọi vấn đề.

### Bài 4: kiểm thứ tự cổng

Một plaque có CapacityCount=0 nên chưa Ready. Trạng thái ban đầu: Count 0, Command 0, Rejected 0, Refresh 0, LastOutcome NotReady. Gửi một lệnh Key với DeltaCount=+2.

Bản mới kiểm loại bước trước rồi mới Ready. Hãy ghi outcome và các số cuối của bản đúng và bản mới. Chỉ ra field nào phát hiện khác biệt và vì sao việc Count không đổi chưa đủ.

### Bài 5: tìm đường chạy thừa

Một graph AFTER có:

```text
StepFromButton → ApplyCountStep
              → StepFromKey → ApplyCountStep
```

Hai đường đều đang có exec hoạt động từ cùng event. Cap 4, baseline Count0/Command0/Applied0/Revision0/Refresh1. Gửi một lần Button +1.

1. Ghi kết quả khi cả hai lời gọi chạy.
2. Ghi kết quả mong muốn theo hợp đồng.
3. Đề xuất cấu trúc adapter đúng.
4. Nêu cách giữ bản cũ để phục hồi mà không để hai đường cùng ghi trạng thái.

### Bài 6: lập phiếu refactor nhỏ

Một bảng trước refactor có hai event tăng và giảm, cả hai lặp đoạn định dạng và Set Text. Luật tăng/giảm đã có test. Nhóm muốn “dọn cho đẹp”, đồng thời đề nghị bỏ giới hạn tối đa vì ít node hơn.

Hãy lập phiếu gồm:

- Phạm vi được làm ngay.
- Một thay đổi phải tách ra.
- Tên một helper cho phần nhìn và quyền ghi của nó.
- Ba ca kiểm trước/sau tối thiểu.
- Điều kiện đánh FAIL hoặc BLOCKED.
- Một phát biểu về hiệu năng mà bạn không được đưa ra khi chưa đo.

Không cần tạo thêm Component, interface hoặc hệ thống framework cho bài này.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Có thể dùng `WaitDurationSeconds`, `TargetRadiusCm`, `bIsInitialized` và `CurrentCount`. Giá trị vẫn là 0,5 giây, 250 centimet và cùng miền số lượng; không biến 250 thành 2,5 chỉ vì tên trông quen hơn. `tmp` có thể trở thành `CountBeforeLocal` trong ApplyStep nếu nó thực sự chỉ là dữ liệu tạm của một lần gọi. Hai thứ phải giữ gồm kiểu/mặc định và quan hệ caller/override; thay scope cần kiểm graph không dùng nó sau function hoặc qua các lần gọi.

**Bài 2.** Không đạt vì tác động render khác baseline. Reset thứ hai khi Count đã 0 là ứng viên đầu vì Outcome Unchanged không được refresh trong hợp đồng. Đặt breakpoint ở call RefreshPlaqueView, ghi số thứ tự lệnh, Outcome, instance và call stack. Giảm số chẩn đoán cuối phiên chỉ che tác động đã xảy ra; nếu render phát âm thanh hay animation thì tác động đó cũng không được hoàn tác bằng sửa counter.

**Bài 3.** A dùng reroute hoặc di chuyển vùng để thấy dây, nhưng không tạo cache. B dùng function có hợp đồng rõ để các nguồn gọi chung, nhưng vẫn phải kiểm các input và phạm vi Self. C có thể dùng collapsed graph nếu chỉ cần tổ chức, nhưng copy cụm đó không tự tạo định nghĩa dùng chung. D dùng comment giải thích ý định, không có khả năng ngăn nhánh chạy nếu dây sai.

**Bài 4.** Bản đúng trả NotReady; Count0, Command1, Rejected1, Refresh0. Bản mới trả InvalidStep với cùng bốn số này. LastOutcome phát hiện khác biệt. Nếu UI hoặc caller dùng mã kết quả để hướng dẫn người chơi, hai bản không còn cùng hành vi dù Count đều không đổi.

**Bài 5.** Nếu cả hai gọi tăng hợp lệ, kết quả là Count2, Command2, Applied2, Revision2, Refresh3. Mong muốn là Count1, Command1, Applied1, Revision1, Refresh2. Button và Key phải là hai adapter độc lập, mỗi adapter gọi ApplyCountStep đúng một lần; Button không gọi Key. Giữ asset BEFORE hoặc revision đã khóa, không giữ đường cũ còn exec trong AFTER.

**Bài 6.** Phạm vi hợp lý là đổi tên có kiểm, chỉnh bố cục/comment và gom render thành `RefreshPanelView` chỉ đọc state và ghi thuộc tính hiển thị. Bỏ giới hạn tối đa là đổi luật phải tách. Ba ca tối thiểu gồm tăng/giảm thường, chạm giới hạn bị từ chối và đối tượng thứ hai không bị sửa. FAIL khi snapshot hoặc số lần render khác hợp đồng; BLOCKED khi không tạo được baseline hoặc target/input chưa đúng. Chưa đo thì không nói “ít node hơn nên nhanh hơn” hay cam kết FPS tăng.

</details>

## 14. Câu hỏi tự kiểm tra

1. Một collapsed graph và một function giải quyết cùng mọi vấn đề dùng lại không? Điểm khác nào quan trọng với ba bản luật giống nhau?
2. Vì sao tooltip cần nói ai được ghi và thời điểm nhận cấu hình, dù tên biến đã có nghĩa?
3. CurrentCount trước và sau một lệnh có thể lấy bằng cùng một pure getter được đọc ở hai thời điểm không? Cần làm gì nếu phải giữ mốc trước?
4. Một dây qua reroute có trở thành snapshot không? Nó có thay đổi ý nghĩa của SourceId không?
5. Vì sao kiểm cả AppliedCount, Revision và ViewRefreshCount có ích hơn chỉ so Count cuối?
6. Tắt Tick sau refactor có nằm trong phạm vi “chỉ đổi bố cục” không?
7. Một hàm tên RefreshPlaqueView nhưng có Set CurrentCount là vấn đề gì? Chỉ đổi tên hàm có đủ không?
8. Khi kết quả tìm tham chiếu trong Blueprint hiện tại rỗng, bạn có thể khẳng định không còn caller hoặc consumer ngoài dự án con đó không?

<details>
<summary>Đáp án gợi ý cho tám câu tự kiểm tra</summary>

1. Không. Collapsed graph giúp tổ chức một vùng; các bản sao không tự thành một định nghĩa chung. Function tạo một hợp đồng có điểm gọi dùng lại, phù hợp khi muốn sửa một luật ở một nơi, nhưng vẫn phải đáp ứng giới hạn node và scope của function.
2. Tên khó thể hiện hết vòng đời, precondition và quyền ghi. Một cấu hình đọc một lần khi khởi tạo khác trạng thái được cập nhật mỗi lệnh; tooltip bổ sung hợp đồng đó, category không thay nó.
3. Getter đọc state tại lúc dữ liệu được yêu cầu, không tự giữ quá khứ. Nếu cần Before, chụp vào biến local hoặc struct giá trị trước commit rồi dùng chính bản đó trong báo cáo.
4. Không cho cả hai. Reroute là cách trình bày kết nối; SourceId vẫn chỉ là nhãn chẩn đoán của fixture, không thành mã chống lặp hay vùng lưu vì dây đi qua một điểm trung gian.
5. Một chuỗi sai có thể tăng thừa rồi reset về cùng Count. Các số chẩn đoán bộc lộ lệnh chạy hai lần, commit dư hoặc render trên nhánh bị từ chối mà ảnh cuối không nói được.
6. Không. Thay cơ chế cập nhật cần kiểm hợp đồng thời điểm và tác động; nó có thể là thay đổi tốt nhưng không được giấu trong lượt di chuyển node.
7. Ranh giới giữa trình bày và luật không đúng với ý định thiết kế. Cần xác định lại nơi sở hữu state, chuyển tác động về đường được xác nhận và kiểm parity; đổi tên chỉ làm lời mô tả khớp lỗi, không sửa trách nhiệm.
8. Không. Bạn chỉ có kết luận trong phạm vi và dữ liệu tìm đã sử dụng. Cần kiểm đúng member/class và các consumer thuộc phạm vi thay đổi, không suy “không tìm thấy” thành “an toàn để xóa mọi thứ”.

</details>

## 15. Checklist nghiệm thu refactor

- [ ] Ghi một câu phạm vi, chỉ rõ hành vi nào không được thay trong lượt này.
- [ ] Giữ một mốc BEFORE có thể mở, Compile và đối chiếu độc lập.
- [ ] Có bảng tên cũ/mới, kiểu, đơn vị, default và scope của từng trường bị tác động.
- [ ] Đổi tên bằng công cụ Editor, không giả Rename bằng xóa rồi tạo biến khác.
- [ ] Xác nhận Class Defaults và override của từng instance sau thay đổi.
- [ ] Nhận ra mọi nơi ghi CurrentCount, kể cả ngoại lệ khởi tạo.
- [ ] Hai nguồn bước chỉ làm adapter tới cùng một chủ sở hữu, không gọi lẫn nhau.
- [ ] Các nhánh NotReady, InvalidStep và AtLimit giữ đúng thứ tự và tác động.
- [ ] Function thuần không ghi state, log nghiệp vụ hoặc phụ thuộc số lần đánh giá.
- [ ] RefreshPlaqueView chỉ cập nhật phần nhìn và chẩn đoán render theo hợp đồng.
- [ ] Comment nói ý định/bất biến, reroute chỉ hỗ trợ lần dây và không che dữ liệu mơ hồ.
- [ ] Bộ so ghi snapshot sau từng lệnh, không chỉ ảnh hoặc số cuối chuỗi.
- [ ] R1–R6 đều bắt đầu đúng baseline riêng; control B không bị thay ngoài ý muốn.
- [ ] Compile, Save, mở lại asset/map và chạy lại được ghi theo kết quả thực tế.
- [ ] Breakpoint/watch chẩn đoán được để lại có chủ ý, không làm phiền consumer khác.
- [ ] Báo NOT RUN/BLOCKED/FAIL trung thực, không nói đã kiểm bản đóng gói, mạng hoặc hiệu năng khi chưa có bằng chứng.

Một refactor tốt không chỉ cho ảnh tổng quan sạch hơn. Người tiếp theo phải tìm được nơi đổi luật, hiểu vì sao nhánh lỗi dừng và dùng bộ ca đã bàn giao để phát hiện một thay đổi ngoài ý muốn.

## Tài liệu tham khảo

- [Blueprint Best Practices, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): local/class scope và tổ chức graph.
- [Blueprint Variables, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): tooltip, category và thuộc tính biến.
- [Functions, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): pure/impure, input/output và access.
- [Collapsing Graphs, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collapsing-graphs-in-unreal-engine?application_version=5.6): subgraph khác function/macro.
- [Connecting Nodes, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/connecting-nodes-in-unreal-engine?application_version=5.6): pin và reroute.
- [Blueprint Debugging Example, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6): đúng instance, breakpoint, watch.
- [Blueprint Editor Cheat Sheet, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-editor-cheat-sheet-in-unreal-engine?application_version=5.6): thao tác tổ chức và điều hướng.
- [Flow Control, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/flow-control-in-unreal-engine?application_version=5.6): các nhánh exec.
- [Blueprint Editor Menu, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/menu-for-the-blueprints-visual-scripting-editor-in-unreal-engine?application_version=5.6): tìm, Compile/Save và debug.
- [Setting Up Input on an Actor, UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-input-on-an-actor-in-unreal-engine?application_version=5.6): Enable Input của driver.
- [Set Text](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText) và [Set Visibility](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/SetVisibility): API hiện hành hiển thị UE5.9; đối chiếu Target/pin với engine đang dùng.
