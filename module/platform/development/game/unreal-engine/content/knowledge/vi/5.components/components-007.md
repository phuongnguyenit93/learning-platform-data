# Tách dữ liệu, hành vi và hiển thị giữa các Component

> **Trọng tâm bài học:** Tách cấu hình, quyền cập nhật trạng thái và biểu diễn thành các hợp đồng có thể đổi độc lập giữa các Component. **Nguyên tắc cốt lõi:** Chỉ Meter được ghi trạng thái runtime; View nhận snapshot và Host nối đúng instance, nên đổi giao diện hoặc nối lại không được phát lại lệnh hay đặt lại tiến độ.

Một bảng trưng bày có thể rất đơn giản: người chơi thêm vài mẫu vật, thanh tiến độ dài ra và nhãn đổi số. Vấn đề kiến trúc xuất hiện khi con số được giữ trong cả Component luật, widget và chiều dài của mesh. Đổi thanh đứng thành thanh ngang bỗng làm mất tiến độ; mở lại giao diện lại vô tình tính thêm một mẫu.

Bài học này xây một bàn thử nhỏ tên **SplitExhibit** để tách ba trách nhiệm: dữ liệu cấu hình nói điều gì được phép, Component hành vi quyết định trạng thái hiện tại, còn các Component trình bày chỉ biểu diễn trạng thái đã được chấp nhận. Đầu ra là một tính năng có thể đổi cách nhìn mà không viết lại luật hoặc tạo thêm một nơi giữ sự thật.

> Các bảng kết quả dưới đây là dữ kiện và kết quả suy luận của bàn thử, không phải báo cáo đã chạy Unreal. Khi thực hành, ghi kết quả quan sát riêng, kể cả NOT RUN hoặc BLOCKED; chỉ hình ảnh đúng chưa chứng minh cấu trúc phụ thuộc đúng.

## Mục tiêu học tập

Sau bài này, bạn cần làm được:

1. Chỉ ra nơi giữ cấu hình, nơi duy nhất được sửa trạng thái runtime và nơi được phép sửa phần nhìn.
2. Thiết kế API lệnh khác API đọc, kèm payload thông báo không chứa tham chiếu tới mesh hoặc widget.
3. Lắp Component bằng các tham chiếu được truyền rõ ràng, không để Component luật tự tìm một widget bất kỳ trong World.
4. Khởi tạo phần nhìn từ snapshot, sau đó cập nhật theo thay đổi mà không bỏ lỡ trạng thái đã có.
5. Thay hai bộ trình bày, ngắt và nối lại một bộ, rồi chứng minh trạng thái luật không bị đặt lại.
6. Dùng hai instance và các bộ đếm để phát hiện sửa nhầm nguồn, gọi lặp hoặc phụ thuộc ngược.

## 1. Ba trách nhiệm không đồng nghĩa với ba class bắt buộc

Tách dữ liệu, hành vi và hiển thị là cách phân công quyền thay đổi, không phải quy tắc rằng mọi tính năng luôn cần đúng ba Component. Một Struct có thể đã đủ cho cấu hình; một Actor nhỏ có thể điều phối vài Component; một hệ thống lớn có thể cần thêm một lớp lưu trữ. Chỉ tạo thêm lớp khi nó giúp xác định trách nhiệm hoặc phạm vi sử dụng.

Trong bàn thử này, ta cố ý dùng Component cấu hình riêng để dễ quan sát ranh giới. Đây là một lựa chọn sư phạm, không phải yêu cầu của engine.

| Trách nhiệm | Câu hỏi mà nó trả lời | Được ghi gì? | Không nên quyết định gì? |
|---|---|---|---|
| Cấu hình | Trạm này bắt đầu thế nào, giới hạn bao nhiêu, có các kiểu hiển thị nào? | Dữ liệu thiết kế ở thời điểm dựng bàn thử | Không tự cộng tiến độ khi được đọc |
| Hành vi | Yêu cầu này hợp lệ không, trạng thái mới là gì? | Trạng thái runtime riêng của instance | Không chọn mesh hay định dạng nhãn |
| Trình bày | Với snapshot này, cần vẽ gì? | Transform, visibility và text của các đối tượng được giao | Không tự tăng số lượng từ callback |
| Điều phối | Các đối tượng cụ thể nào được nối với nhau? | Tham chiếu và trạng thái kết nối | Không lén sửa bộ đếm để chữa lỗi hình ảnh |

Một phép thử nhanh cho thiết kế là hỏi: “Nếu bỏ phần nhìn đi, lệnh thêm mẫu còn được kiểm tra đúng không?” Nếu câu trả lời là không vì giới hạn đang nằm trong chiều dài thanh, luật đã bị đặt sai chỗ.

Phép thử ngược lại là: “Nếu dựng lại thanh từ snapshot hiện tại, có cần giả lập các lần thêm mẫu trước đây không?” Nếu có, phần nhìn đang phụ thuộc quá nhiều vào lịch sử sự kiện.

### 1.1. Component không tự tạo ranh giới chỉ vì có tên riêng

Chia một graph dài thành ba Component nhưng cho cả ba sửa biến `Current` vẫn là ba nơi sở hữu cùng trạng thái. Tách đúng cần cả:

- API cho biết đâu là đọc, đâu là yêu cầu thay đổi.
- Một điểm xác nhận và ghi trạng thái.
- Hướng phụ thuộc có thể nhìn thấy.
- Cách kiểm chứng rằng thay đổi ở một phía không làm phía khác thay đổi ngoài hợp đồng.

### 1.2. Dữ liệu cấu hình khác trạng thái runtime

Với trạm A:

- `Capacity = 10` là giới hạn của lượt thử.
- `StartAmount = 2` là đầu vào khởi tạo.
- `Current = 5` là kết quả sau các lệnh đã được chấp nhận.
- `Serial = 1` cho biết đã có một lần thay đổi trạng thái sau khởi tạo.

Không ghi `Current = 5` trở lại `StartAmount` mỗi khi thanh được vẽ. Nếu làm vậy, dữ liệu “bắt đầu” mất ý nghĩa, và một lần khởi tạo ở phiên sau có thể mang kết quả cũ mà không có quy trình lưu rõ ràng.

Bài chưa xây SaveGame, replication, tải bất đồng bộ hoặc kinh tế nhiều người chơi. Các ranh giới của bàn thử một người chơi không thay thế các hợp đồng cần có cho những hệ thống đó.

## 2. Chọn kiểu Component theo năng lực cần dùng

Theo mô hình Component của Unreal, ActorComponent phù hợp cho hành vi không cần Transform; SceneComponent có quan hệ không gian; PrimitiveComponent mở thêm khả năng biểu diễn hình học và các khả năng liên quan theo loại cụ thể. Có một PrimitiveComponent không có nghĩa nó đang hiển thị hoặc đang bật collision.

Ta dùng sự khác nhau đó có chủ đích:

- `BPC_ExhibitConfig` và `BPC_ExhibitMeter` là ActorComponent không cần vị trí.
- `TallRoot` và `BarRoot` là SceneComponent làm mốc bố trí.
- `TallFill` và `BarFill` là StaticMeshComponent để vẽ hai thanh.
- `TallLabel` và `BarLabel` là TextRenderComponent để hiện số.
- `BPC_ExhibitView` là một adapter hành vi: nó nhận các tham chiếu tới phần nhìn, không tự có Transform riêng.

Tài liệu nền: [Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6). Bài dùng giao diện và khái niệm UE 5.6 làm mốc; nếu phiên bản đang dùng khác, xác nhận tên node và pin trên đúng kiểu Target thay vì chọn một node cùng tên gần giống.

## 3. Hướng phụ thuộc và hợp đồng dữ liệu

Trong SplitExhibit, nguồn lệnh là một graph kiểm thử ở Level Blueprint. Graph đó gọi host cụ thể; host chuyển yêu cầu đến Meter. Meter phát snapshot sau khi ghi trạng thái. Host chuyển snapshot sang View đang kết nối.

```mermaid
flowchart TD
    C[Config instance] -->|Rules theo giá trị| H[Host điều phối]
    C -->|Style theo giá trị| H
    H -->|Initialize hoặc command| M[Meter sở hữu trạng thái]
    M --> V{Kiểm điều kiện}
    V -->|Từ chối hoặc không đổi| R[Trả kết quả, không phát thay đổi]
    V -->|Đổi hợp lệ| S[Ghi Current và Serial]
    S --> E[OnChanged với snapshot]
    E --> L[Handler của Host]
    L --> A[Active View adapter]
    A --> G[Scene và Primitive được giao]
    H -->|Đọc snapshot đầu hoặc nối lại| A
    I[Graph kiểm thử] -->|Yêu cầu, không sửa trực tiếp| H
    G --> O[Ảnh và dữ liệu đối chiếu]
```

Không có mũi tên từ FillMesh hoặc TextRender trở về biến `Current`. Không có mũi tên từ Meter sang một widget cụ thể.

### 3.1. Ba Struct nhỏ

Tạo các Structure asset sau trong vùng nội dung riêng của bài. Các tên là quy ước của bàn thử, không phải class có sẵn trong engine.

| Struct | Field | Kiểu | Ý nghĩa |
|---|---|---|---|
| `ST_MeterRules` | `Capacity` | Integer | Giới hạn nguyên dương |
| `ST_MeterRules` | `StartAmount` | Integer | Trạng thái bắt đầu trong [0, Capacity] |
| `ST_MeterSnapshot` | `bReady` | Boolean | Meter đã khởi tạo hợp lệ |
| `ST_MeterSnapshot` | `Capacity` | Integer | Giới hạn đã chốt cho Meter này |
| `ST_MeterSnapshot` | `Current` | Integer | Số lượng hiện tại |
| `ST_MeterSnapshot` | `Serial` | Integer | Số lần thay đổi sau khởi tạo |
| `ST_ExhibitStyle` | `Title` | Text | Nhãn hiển thị của một kiểu View |
| `ST_ExhibitStyle` | `MaxLengthCm` | Float | Chiều dài hình học khi đầy |
| `ST_ExhibitStyle` | `Mode` | `E_FillMode` | `Vertical` hoặc `Horizontal` |

`E_FillMode` là Blueprint Enumeration tự tạo với đúng hai giá trị trên.

Không đưa Actor, Widget, StaticMesh hoặc Component reference vào `ST_MeterSnapshot`. Nhờ vậy, một bản snapshot được truyền đi không kèm “đường tắt” để người nhận sửa đối tượng nội bộ của Meter.

Struct là cách gom các field liên quan; không phải mọi Struct đều bất biến. Trong bài, **hợp đồng API** quy định snapshot chỉ được đọc ở phía trình bày. Xem cách tạo, Make và Break Struct tại [Struct Variables in Blueprints](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6).

### 3.2. Kết quả lệnh phải giải thích được

Tạo enum `E_MeterResult`:

- `Changed`: trạng thái đã đổi và có một thông báo.
- `NoChange`: yêu cầu hợp lệ nhưng giá trị đã bằng giá trị đích.
- `NotReady`: chưa khởi tạo hợp lệ.
- `InvalidValue`: đầu vào không thuộc miền của lệnh.
- `CapacityExceeded`: yêu cầu thêm vượt phần còn lại.
- `Busy`: yêu cầu đến trong lúc Meter đang phát thông báo đồng bộ.

Tạo enum khác `E_InitResult` gồm `ReadyNew`, `ReadyExisting`, `InvalidRules`. Không dùng `Changed` để gọi một lần khởi tạo, vì khởi tạo và thay đổi sau đó có ý nghĩa khác nhau trong các bộ đếm.

Hàm đọc như `GetSnapshot` không đổi trạng thái. Lệnh như `TryAdd` có dây thực thi và không được đánh dấu Pure. Đây là ranh giới API quan trọng hơn việc graph có ngắn hay không; đối chiếu [Functions](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6).

## 4. Sản phẩm mẫu: hai bộ nhìn cho cùng một Meter

Tạo level thử riêng `L_SplitExhibit` và Blueprint Actor `BP_SplitExhibit`. Chỉ dùng tài nguyên cơ bản và nội dung tự tạo trong bài; không sửa asset của engine.

Cây phần không gian:

```text
BP_SplitExhibit
└─ SceneRoot
   ├─ Frame                  StaticMeshComponent, chỉ làm nền
   ├─ TallRoot               SceneComponent
   │  ├─ TallFill            StaticMeshComponent
   │  └─ TallLabel           TextRenderComponent
   └─ BarRoot                SceneComponent
      ├─ BarFill             StaticMeshComponent
      └─ BarLabel            TextRenderComponent

ActorComponent không có Transform:
- Config                     BPC_ExhibitConfig
- Meter                      BPC_ExhibitMeter
- TallAdapter                BPC_ExhibitView
- BarAdapter                 BPC_ExhibitView
```

`Frame` không tham gia luật. Hai Fill dùng Cube có kích thước nguồn 100 × 100 × 100 cm và pivot giữa. Xác nhận giả định đó trong dự án trước khi dùng công thức Scale; không áp công thức cho một mesh khác chỉ vì cũng tên Cube.

Để cô lập bài:

- Các Scene root và mốc View có Scale bằng 1.
- Không bật Simulate Physics trên các Fill.
- Collision của phần nhìn để No Collision.
- Đặt Visibility ban đầu của cả Fill và Label ở hai bộ là false; các Scene mốc vẫn có thể hiện để chỉnh bố cục. Apply hợp lệ sẽ bật lại nhãn và phần Fill cần dùng.
- Không dùng animation hoặc Construction Script tự thay Scale của Fill trong khi chạy.
- Tick của Actor và các Component tự tạo không có logic cập nhật trong fixture này.
- Không phụ thuộc Character, input hoặc camera gameplay; camera Editor chỉ giúp quan sát.

Đặt `TallRoot` ở (0, 0, 0), `BarRoot` ở (0, 120, 0) tương đối với `SceneRoot`. Nhãn đặt ở một vị trí dễ đọc, chẳng hạn (0, -30, 120) cho Tall và (0, -30, 70) cho Bar. Bố trí có thể đổi để chụp ảnh, nhưng ghi mốc mới; không lấy vị trí nhãn để tính luật.

Đặt hai instance:

| Instance | Actor Location | Rules | Tall Style | Bar Style |
|---|---|---|---|---|
| `Exhibit_A` | (0, 0, 0) | Capacity 10, StartAmount 2 | Title A, Vertical, 100 cm | Title A, Horizontal, 200 cm |
| `Exhibit_B` | (400, 0, 0) | Capacity 5, StartAmount 1 | Title B, Vertical, 100 cm | Title B, Horizontal, 200 cm |

Hai instance cùng dùng các class Component nhưng không dùng chung biến runtime. Trạng thái của A không được giữ trong class default, GameInstance hoặc một biến chung của Level Blueprint.

### 4.1. Vì sao chia như vậy?

1. **Config không chứa tiến độ đang chơi:** người sửa giới hạn không cần tìm trong graph vẽ nhãn; kết quả của một phiên cũng không tự ghi trở lại cấu hình.
2. **Meter không có reference tới phần nhìn:** cùng một chuỗi lệnh vẫn có nghĩa ngay cả khi View bị ngắt, và có thể thêm bộ trình bày khác sau này.
3. **Host truyền reference cụ thể:** hai instance không tranh nhau “Component đầu tiên tìm được”; bảng bằng chứng có thể chỉ rõ nguồn và đích.
4. **View nhận snapshot thay vì chuỗi tăng giảm:** bộ mới có thể vẽ ngay trạng thái 7/10 mà không cần phát lại bảy lần thêm.
5. **Hai View cùng một hợp đồng:** đổi kiểu hình học là một thao tác trình bày, không phải một lần Reset luật.

## 5. Config: đọc dữ liệu, không khởi động gameplay

Tạo Blueprint ActorComponent `BPC_ExhibitConfig` với ba biến cấu hình:

- `Rules: ST_MeterRules`.
- `TallStyle: ST_ExhibitStyle`.
- `BarStyle: ST_ExhibitStyle`.

Đánh dấu các field cần chỉnh là Instance Editable, thêm tooltip về miền giá trị. Không công khai một biến runtime `Current` vì Component này không sở hữu tiến độ.

Tạo hàm Pure `ReadConfig` trả ba Struct theo giá trị. Đầu ra chỉ đọc các biến, không đặt biến, không phát dispatcher và không tìm host.

Trong Blueprint của Actor, chọn đúng Config Component để nhập giá trị của A và B. Đọc cả tên instance, tên Component và loại biến; đừng sửa Class Defaults rồi tưởng chỉ sửa A. Cách hiển thị và phạm vi biến được mô tả trong [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6).

### 5.1. Chốt dữ liệu khi khởi tạo

`Meter.TryInitialize` nhận Rules theo giá trị. Nếu hợp lệ, nó sao chép Capacity và StartAmount vào trạng thái riêng. Sau đó Meter không đọc lại Config mỗi lần có lệnh.

Điều này cho một hợp đồng đơn giản: **một Meter, một bộ luật đã chốt trong lượt**. Sửa Config sau khi Meter đã sẵn sàng không tự đổi Capacity. Muốn hỗ trợ đổi luật giữa phiên cần một API riêng, quy tắc cho Current đang vượt giới hạn và các test migration; không lén thực hiện bằng getter.

Bài không dùng Data Asset chung làm nơi ghi Current. Nếu chuyển cấu hình sang asset ở bài sau, vẫn phải phân biệt asset dùng chung với trạng thái của từng instance. “Cùng nguồn dữ liệu thiết kế” không có nghĩa “cùng tiến độ”.

### 5.2. Đọc bản sao không đồng nghĩa mở quyền sửa nguồn

Một graph kiểm thử có thể gọi `ReadConfig`, lưu Rules vào biến cục bộ rồi đổi `StartAmount` trong bản cục bộ đó. Việc này không được dùng để tuyên bố Config đã đổi. Muốn biết nguồn, gọi đọc lại đúng Config instance và đối chiếu.

Các Struct của bài chỉ có scalar, Text và enum, không chứa reference tới một đối tượng mutable khác. Đây là lý do phép kiểm “đổi bản sao” có phạm vi rõ. Không tổng quát nó sang mọi cấu trúc dữ liệu có con trỏ hoặc Object reference.

## 6. Meter: một nơi xác nhận và ghi trạng thái

Tạo Blueprint ActorComponent `BPC_ExhibitMeter`. Để các biến sau ở phạm vi riêng:

| Biến | Mặc định |
|---|---:|
| `bReady` | false |
| `Capacity` | 0 |
| `Current` | 0 |
| `Serial` | 0 |
| `bDispatching` | false |
| `ModelEventCount` | 0 |

`ModelEventCount` chỉ phục vụ bằng chứng trong fixture, không phải nguồn luật. Bỏ nó khỏi API sản phẩm nếu không còn nhu cầu chẩn đoán.

Tạo Event Dispatcher `OnChanged` có một input `Snapshot: ST_MeterSnapshot`, không bật pass by reference cho payload của bàn thử. Tài liệu [Event Dispatchers](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6) mô tả cách khai báo các input.

### 6.1. GetSnapshot

Hàm Pure này tạo và trả Struct:

```text
bReady  = biến bReady của Meter instance này
Capacity = biến Capacity
Current  = biến Current
Serial   = biến Serial
```

Không tăng `Serial` và không phát sự kiện khi getter được đọc. Nếu debug code làm thay luật, bản thân phép đo sẽ làm mất mốc.

### 6.2. TryInitialize

Hàm không Pure, input Rules, output `E_InitResult`:

```text
Nếu bReady:
    trả ReadyExisting, không đổi dữ liệu

Nếu Rules.Capacity <= 0:
    trả InvalidRules

Nếu Rules.StartAmount < 0 hoặc > Rules.Capacity:
    trả InvalidRules

Capacity = Rules.Capacity
Current = Rules.StartAmount
Serial = 0
ModelEventCount = 0
bDispatching = false
bReady = true
trả ReadyNew
```

`ReadyExisting` có nghĩa Meter vẫn giữ bộ luật và trạng thái đã chốt. Nó không nhận bộ Rules mới, không Reset, cũng không xác nhận rằng bộ Rules mới giống bộ cũ. Khi nối lại View, Host nên đọc snapshot hiện có chứ không coi `TryInitialize` là cách nạp lại tiến độ.

### 6.3. TryAdd

Hàm không Pure, input Integer `Amount`, output `E_MeterResult`:

```text
Nếu chưa bReady: trả NotReady
Nếu bDispatching: trả Busy
Nếu Amount <= 0: trả InvalidValue

Remaining = Capacity - Current
Nếu Amount > Remaining: trả CapacityExceeded

NewAmount = Current + Amount
gọi CommitAmount(NewAmount)
trả Changed
```

So sánh với phần còn lại trước phép cộng giúp tránh tạo phép cộng không cần thiết ngoài miền đã xác nhận. Giữ bất biến 0 ≤ Current ≤ Capacity bằng kiểm tra đầu vào và một điểm ghi, không dựa vào Scale của thanh.

Bài chọn **nhận trọn hoặc từ chối**, không nhận một phần. Ví dụ đang có 5/10 mà thêm 6 sẽ bị từ chối, vẫn 5/10. Nếu cần nhận một phần, API phải trả lượng thực nhận và caller phải dùng lượng đó; không đổi nghĩa âm thầm.

### 6.4. TrySetAmount

Hàm này giúp đặt một trạng thái tuyệt đối cho bài thử và các đầu vào có ý nghĩa tương tự:

```text
Nếu chưa bReady: trả NotReady
Nếu bDispatching: trả Busy
Nếu NewAmount < 0 hoặc > Capacity: trả InvalidValue
Nếu NewAmount == Current: trả NoChange

gọi CommitAmount(NewAmount)
trả Changed
```

`TrySetAmount(5)` gọi nhiều lần hội tụ về cùng trạng thái. `TryAdd(5)` không có tính chất đó: hai yêu cầu thêm hợp lệ là hai thay đổi khác nhau. Không dùng kiểm số lượt render để “chống lặp” cho một lệnh có nghĩa cộng dồn.

### 6.5. CommitAmount là điểm ghi duy nhất

Đặt hàm này Private. Caller ngoài Meter không được gọi trực tiếp.

```text
Current = NewAmount
Serial = Serial + 1
ModelEventCount = ModelEventCount + 1

bDispatching = true
Payload = GetSnapshot()
Call OnChanged(Payload)
bDispatching = false
```

Tất cả điều kiện đã được hai lệnh công khai kiểm tra trước khi tới đây. Trong graph thật, giữ hàm này không latent và không có nhánh thoát giữa lúc bật/tắt `bDispatching`.

Trong một callback đồng bộ, người nghe có thể gọi lại API lệnh. Bàn thử từ chối bằng `Busy` để bảo toàn một lượt thông báo cho một thay đổi. Đây là lựa chọn của fixture, không phải đảm bảo mặc định của mọi dispatcher trong engine.

Không cho trình bày “sửa hộ” nếu nó phát hiện dữ liệu lạ. View báo lỗi và dừng vẽ snapshot không hợp lệ; quyền sửa luật vẫn thuộc Meter.

## 7. View: biến snapshot thành hình học và text

Tạo Blueprint ActorComponent `BPC_ExhibitView`. Nó không có biến `Current` dùng để quyết định lệnh. Nó có thể giữ `LastSnapshot` phục vụ đối chiếu, nhưng không công khai API cộng hoặc đặt tiến độ.

Các input cấu hình:

- `ViewRoot: SceneComponent reference`.
- `FillMesh: StaticMeshComponent reference`.
- `Label: TextRenderComponent reference`.
- `Style: ST_ExhibitStyle`.

Các trạng thái nội bộ:

- `bConfigured`.
- `ApplyCount`.
- `LastSnapshot`.
- `LastComputedLengthCm`.

### 7.1. ConfigureView

Hàm nhận ba reference và Style. Không tự tìm Actor hoặc Component theo tên.

Kiểm tra trước khi thay trạng thái của adapter:

1. Ba reference có hợp lệ không?
2. `MaxLengthCm > 0` và Mode là một trong hai giá trị của enum không?
3. Fill đang gắn vào đúng ViewRoot của fixture không?
4. Các đối tượng thuộc đúng host mà Host đã định ghép, không phải của B được kéo nhầm vào A?
5. Các giả định về mesh 100 cm, scale mốc và không physics có được người thực hành xác nhận không?

Một số điều là kiểm bằng node, một số là điều kiện nghiệm thu scene; ghi rõ cái nào đã tự động kiểm và cái nào cần người đọc đối chiếu.

Nếu thất bại, trả false, `bConfigured = false`; không thay Model và không tự thay reference bằng “kết quả đầu tiên” của một lệnh tìm toàn World. Nếu thành công, giữ reference/Style, đặt `bConfigured = true`, `ApplyCount = 0` cho adapter mới của lượt thử.

Không dùng ConfigureView để Reset Meter. Hai API không có cùng trách nhiệm.

### 7.2. ApplySnapshot

Hàm này không Pure vì nó sửa phần nhìn:

```text
Nếu chưa bConfigured: trả false
Nếu Snapshot.bReady == false: trả false
Nếu Snapshot.Capacity <= 0: trả false
Nếu Current < 0 hoặc Current > Capacity: trả false
Nếu các reference cần dùng không còn hợp lệ: trả false

Ratio = ToFloat(Current) / ToFloat(Capacity)
LengthCm = Ratio * Style.MaxLengthCm

Cập nhật toàn bộ phần nhìn từ Ratio, LengthCm và Snapshot
LastSnapshot = Snapshot
LastComputedLengthCm = LengthCm
ApplyCount = ApplyCount + 1
trả true
```

Chuyển sang Float trước phép chia. Chia Integer 2 cho 10 rồi mới đổi kiểu không phải cùng một phép tính với 2.0/10.0.

Ở mỗi lần apply hợp lệ, đặt Visibility của Label thành true và ghi lại text đầy đủ. Khi Current bằng 0, ẩn Fill và vẫn hiển thị nhãn 0 / Capacity. Không cần ép một Scale bằng 0 để chứng minh trạm rỗng. Khi Current lớn hơn 0, bật Fill và ghi Transform từ công thức, không cộng dồn Transform cũ.

Với Cube nguồn 100 cm, các công thức dưới đây dùng tọa độ **tương đối với ViewRoot**, không nhập trực tiếp vào Actor Location:

| Mode | Relative Scale của Fill khi Current > 0 | Relative Location của Fill | Khoảng hình học biểu diễn |
|---|---|---|---|
| Vertical | (0.4, 0.4, LengthCm / 100) | (0, 0, LengthCm / 2) | Z từ 0 tới LengthCm |
| Horizontal | (LengthCm / 100, 0.4, 0.4) | (LengthCm / 2, 0, 20) | X từ 0 tới LengthCm, đáy Z bằng 0 |

Rotation của Fill bằng 0 trong fixture. Không vừa xoay Cube ngang vừa dùng công thức Scale ngang, vì có thể đổi trục hai lần.

Ví dụ A ở 5/10:

- Tall dài 50 cm, Scale (0.4, 0.4, 0.5), Location (0, 0, 25).
- Bar dài 100 cm, Scale (1, 0.4, 0.4), Location (50, 0, 20).
- Hai kiểu đều ghi nhãn “A 5 / 10”; chỉ một kiểu được hiển thị ở lượt chính.

Dùng node Set Relative Location và Set Relative Scale 3D với Target là FillMesh được truyền vào adapter. Dùng Set Text trên đúng TextRenderComponent cho nhãn, không chọn node cùng tên của widget khác.

### 7.3. Không đọc ngược từ hình ảnh

Không tính Current bằng cách lấy Scale Z nhân Capacity. Hình học có thể bị artist đổi, tạm ẩn, thay mesh hoặc có mốc transform khác. Những thao tác đó không phải lệnh nghiệp vụ.

ApplySnapshot có thể được gọi lại với cùng snapshot để phục hồi hình ảnh. ApplyCount có thể tăng, nhưng Serial và Current của Meter không được đổi. Do đó không dùng ApplyCount làm số lần thu thập hoặc số lần ghi luật.

### 7.4. HideView

Hàm này ẩn Fill và Label của adapter. Nó không xóa snapshot khỏi Meter, không Unbind handler của người khác và không Destroy Component hành vi.

Khi hiện lại, Host gọi ApplySnapshot bằng snapshot hiện tại. Không cần giả lập chuỗi input cũ để “làm đầy” thanh.

## 8. Host: nối đúng instance và cấp snapshot đầu

`BP_SplitExhibit` có các biến reference:

- `Config` và `Meter` là các Component cụ thể trên chính instance.
- `TallAdapter`, `BarAdapter` cùng hai bộ reference phần nhìn.
- `ActiveView` là một BPC_ExhibitView reference.
- `bListening` mặc định false.
- `HostEventCount` mặc định 0.
- `bTallAvailable` và `bBarAvailable`.

Host không có một bản `Current` riêng để quyết định luật. Các hàm yêu cầu của Host chỉ chuyển tới đúng Meter và trả kết quả.

### 8.1. SetupExhibit

Bàn thử không tự khởi tạo trong BeginPlay của mỗi Component. Level Blueprint gọi SetupExhibit cho A và B theo thứ tự rõ ràng. Không dùng Delay cố định để đoán rằng một graph khởi tạo khác đã xong.

Recipe của Host:

1. Kiểm các reference Config, Meter và adapter.
2. Gọi ReadConfig, giữ các Struct vào biến cục bộ của lượt Setup.
3. Configure TallAdapter bằng TallRoot/TallFill/TallLabel và TallStyle.
4. Configure BarAdapter bằng BarRoot/BarFill/BarLabel và BarStyle; ghi kết quả riêng.
5. Nếu Tall không hợp lệ, báo BLOCKED, không khởi tạo Meter và không bind.
6. Chọn TallAdapter làm ActiveView, ẩn BarAdapter nếu nó được cấu hình đủ.
7. Bind handler riêng `HandleMeterChanged` vào OnChanged của **Meter instance này**.
8. Đặt bListening true.
9. Gọi TryInitialize(Rules).
10. Nếu kết quả InvalidRules, ngắt handler vừa bind, đặt bListening false và báo BLOCKED.
11. Nếu ReadyNew hoặc ReadyExisting, đọc GetSnapshot và gọi ActiveView.ApplySnapshot.
12. Chỉ trả Setup thành công nếu lần apply đầu thành công.

Các Component trong fixture không có công việc BeginPlay khác cần chờ. Nếu bản mở rộng thêm tải dữ liệu hoặc readiness riêng, đưa điều kiện đó vào Setup thay vì dựa vào thứ tự BeginPlay giữa các Actor.

Không tự lặp Setup trên cùng phiên để tăng ApplyCount rồi trộn vào bảng của lượt độc lập. Với kết nối lại, dùng API kết nối riêng ở dưới; không Reset bộ đếm chẩn đoán giữa chừng.

### 8.2. Bind đúng một handler do Host sở hữu

Trong Event Graph của BP_SplitExhibit:

- Kéo từ reference Meter, tạo Bind Event to OnChanged.
- Từ pin Event đỏ, tạo Custom Event với đúng input Snapshot.
- Đặt tên `HandleMeterChanged`.
- Handler kiểm bListening và ActiveView hợp lệ, tăng HostEventCount rồi gọi ApplySnapshot.

Giữ đúng event node đó để Unbind Event from OnChanged lúc ngắt kết nối. Không dùng Unbind All để tiện tay dọn mọi người nghe: một diagnostic listener hoặc phần khác của hệ thống có thể không thuộc quyền sở hữu của Host.

Tham khảo thao tác bind/unbind tại [Binding and Unbinding Events](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6). Event Dispatcher là cơ chế thông báo, không tự lưu lại toàn bộ lịch sử để người đến muộn nhận lại.

### 8.3. Vì sao vừa bind vừa đọc snapshot?

Trong hợp đồng này, Initialize không phát sự kiện. Nếu chỉ bind rồi chờ thay đổi, A sẽ không có nhãn 2/10 cho tới lần thêm đầu tiên.

Đường đúng là:

```text
Bind handler vào đúng nguồn
    → xác nhận Model đã sẵn sàng
    → đọc snapshot hiện tại
    → vẽ snapshot
    → nhận các thay đổi sau đó
```

Fixture chạy các bước đồng bộ, không có timer hoặc callback khác chen giữa bước bind và snapshot. Nếu đưa vào nguồn bất đồng bộ hoặc mạng, cần thêm phiên nguồn, sequence và hợp đồng nhất quán; không suy ra rằng cùng một recipe tự giải quyết mọi race condition.

### 8.4. SwitchToBar

Không đổi Meter khi người dùng chỉ muốn đổi phần nhìn.

Recipe:

1. Kiểm BarAdapter còn hợp lệ, đã cấu hình và có đủ targets.
2. Nếu không đạt, trả false, giữ nguyên ActiveView và bộ đang hiển thị.
3. Lấy snapshot hiện tại của Meter; nếu chưa Ready, dừng, không giấu phần đang còn dùng được.
4. Ẩn TallAdapter.
5. Gán ActiveView = BarAdapter.
6. Apply snapshot lên BarAdapter.
7. Nếu apply bất ngờ thất bại sau bước kiểm, báo lỗi và phục hồi Tall bằng cùng snapshot; không “chữa” bằng Reset Meter.

Đây là một giao dịch trình bày nhỏ: kiểm trước, đổi tham chiếu, apply, có đường phục hồi. Current và Serial không nằm trong tập được ghi bởi thao tác này.

Chuyển ngược về Tall dùng cùng nguyên tắc. Trước khi kết luận cả hai biến thể dùng được, phải thử cả hai chiều và kiểm chỉ một bộ đang hiện.

### 8.5. DisconnectPresentation và ConnectPresentation

Khi ngắt:

1. Đặt bListening false trước.
2. Unbind đúng HandleMeterChanged khỏi đúng Meter.
3. HideView của bộ đang dùng.
4. Không sửa Meter.

Khi nối lại:

1. Kiểm nguồn và ActiveView.
2. Bind lại handler thuộc Host nếu đang chưa kết nối.
3. Đặt bListening true.
4. Đọc snapshot và apply ngay.

Nếu Actor kết thúc phiên, Host đặt cờ đóng, dỡ handler do nó sở hữu khi nguồn còn hợp lệ và không khởi tạo lại phía trình bày trong nhánh kết thúc. Không dùng một callback muộn để tạo lại View đang được tháo.

## 9. Chạy các lượt thử độc lập

Tạo Level Blueprint của L_SplitExhibit làm bộ điều khiển thử. Từ World Outliner, tạo reference trực tiếp tới Exhibit_A và Exhibit_B.

Ở Event BeginPlay:

1. Gọi SetupExhibit của A.
2. Gọi SetupExhibit của B.
3. Chỉ tiếp tục khi cả hai trả thành công, trừ lượt cố ý kiểm dữ liệu sai.
4. Chọn một CaseId cụ thể rồi thực hiện chuỗi node tuần tự của lượt đó.
5. Đọc snapshot, counters và các kết quả lệnh sau từng bước.

Để chọn CaseId, có thể dùng Integer mặc định trong Level Blueprint và Switch on Int. Đổi mặc định, Compile rồi Stop và Play lại. Không cần thêm hệ input chỉ để chạy bài.

Không gọi mọi case liên tục rồi so kết quả với các bảng vốn bắt đầu từ baseline. Dừng phiên trước khi đổi case. Mọi bảng dưới đây giả định A bắt đầu 2/10, B bắt đầu 1/5, Serial và ModelEventCount bằng 0, HostEventCount bằng 0, Tall ApplyCount bằng 1, Bar ApplyCount bằng 0 sau Setup.

### 9.1. SE-R1: luật không lấy từ phần nhìn

| Bước | Lệnh trên A | Kết quả | A Current / Serial | ModelEventCount | Tall ApplyCount |
|---|---|---|---|---:|---:|
| 0 | Setup | ReadyNew | 2 / 0 | 0 | 1 |
| 1 | TryAdd(3) | Changed | 5 / 1 | 1 | 2 |
| 2 | TryAdd(0) | InvalidValue | 5 / 1 | 1 | 2 |
| 3 | TryAdd(6) | CapacityExceeded | 5 / 1 | 1 | 2 |
| 4 | TrySetAmount(5) | NoChange | 5 / 1 | 1 | 2 |
| 5 | TrySetAmount(0) | Changed | 0 / 2 | 2 | 3 |
| 6 | TryAdd(10) | Changed | 10 / 3 | 3 | 4 |
| 7 | TryAdd(1) | CapacityExceeded | 10 / 3 | 3 | 4 |

Ở bước 5 Fill phải ẩn nhưng nhãn vẫn ghi 0/10. Ở cuối, Tall dài 100 cm, Scale Z bằng 1. HostEventCount bằng 3 vì trong lượt này Host nghe đủ ba thay đổi.

B vẫn 1/5, Serial 0, ModelEventCount 0 và Tall ApplyCount 1. Nếu B cũng đổi, tìm reference hoặc biến dùng chung; đừng chấp nhận chỉ vì A có kết quả đúng.

### 9.2. SE-R2: đổi View không đổi luật

Bắt đầu phiên mới.

| Bước | Thao tác | A Current / Serial | ModelEventCount | Tall ApplyCount | Bar ApplyCount |
|---|---|---|---:|---:|---:|
| 0 | Setup | 2 / 0 | 0 | 1 | 0 |
| 1 | TryAdd(3) | 5 / 1 | 1 | 2 | 0 |
| 2 | SwitchToBar | 5 / 1 | 1 | 2 | 1 |
| 3 | Apply cùng snapshot lên ActiveView ba lần | 5 / 1 | 1 | 2 | 4 |
| 4 | TryAdd(2) | 7 / 2 | 2 | 2 | 5 |
| 5 | TrySetAmount(7) | 7 / 2 | 2 | 2 | 5 |

Ở cuối Bar dài 140 cm: 7.0/10.0 × 200. Relative Location X bằng 70 cm, Relative Scale X bằng 1.4; Z bằng 20 cm. Tall đã ẩn, không phải bị xóa.

Ba lần apply ở bước 3 tăng bộ đếm trình bày mà không tăng Serial. Nếu Meter tăng theo, kiểm tra đường gọi ngược từ Apply hoặc handler; không xóa bớt callback để che sai trách nhiệm.

### 9.3. SE-R3: người nghe đến lại phải nhận trạng thái hiện tại

Bắt đầu phiên mới.

| Bước | Thao tác | A Current / Serial | Model events | Host events | Tall ApplyCount |
|---|---|---|---:|---:|---:|
| 0 | Setup | 2 / 0 | 0 | 0 | 1 |
| 1 | TryAdd(1) | 3 / 1 | 1 | 1 | 2 |
| 2 | DisconnectPresentation | 3 / 1 | 1 | 1 | 2 |
| 3 | TryAdd(2), khi đang ngắt | 5 / 2 | 2 | 1 | 2 |
| 4 | ConnectPresentation | 5 / 2 | 2 | 1 | 3 |
| 5 | TrySetAmount(8) | 8 / 3 | 3 | 2 | 4 |
| 6 | TrySetAmount(8) lần nữa | 8 / 3 | 3 | 2 | 4 |

Model và Host có số sự kiện khác nhau là đúng: Host không nghe bước 3. Sau bước 4, nhãn phải hiện 5/10 nhờ snapshot, không phải do phát lại sự kiện đã mất.

Không đặt HostEventCount bằng ModelEventCount để báo cáo cho đẹp. Hai bộ đếm đo hai phạm vi khác nhau.

### 9.4. SE-R4: thiếu View phụ không được Reset trạm

Trong bản thử của lượt này, cố ý để BarFill reference là None khi Configure BarAdapter. Không xóa Component trong dữ liệu gốc; chỉ truyền None vào tham số BarFill của lần ConfigureView thuộc lượt này. Các Fill/Label thực vẫn bắt đầu ẩn theo baseline, nên adapter phụ cấu hình lỗi không để lại một bộ nhìn cũ.

- Tall configure thành công; Bar configure thất bại và được ghi không khả dụng.
- Setup dùng Tall vẫn thành công.
- TrySetAmount(6) đưa A tới 6/10, Serial 1.
- SwitchToBar trả false trước khi ẩn Tall.
- Tall vẫn hiện 6/10; Meter không đổi.
- TryAdd(1) đưa A tới 7/10, Serial 2; Tall ApplyCount bằng 3.

Nhánh riêng SE-R4B: thiếu TallFill ngay từ Setup. Setup trả BLOCKED, Meter chưa Ready, các lệnh trả NotReady. Không chạy tiếp các bảng của một phiên thành công. B có đủ dữ liệu vẫn phải kiểm riêng; lỗi của A không cấp quyền chỉnh B để làm đối chứng giống nhau.

Trả các reference về baseline trước lượt sau, đọc lại trường đã đổi.

### 9.5. SE-R5: callback không được tạo một lần cộng ngoài ý định

Đây là phép thử chẩn đoán, không phải thiết kế của View sản phẩm.

Sau Setup, từ Level Blueprint bind thêm một handler diagnostic vào OnChanged của Meter A. Trong handler đó, gọi TryAdd(1) và lưu kết quả.

- Gọi TryAdd(2) từ bộ điều khiển chính.
- A từ 2 lên 4, Serial 1.
- Lệnh TryAdd(1) bên trong callback trả Busy.
- ModelEventCount bằng 1, HostEventCount bằng 1, Tall ApplyCount bằng 2.
- Không cần giả định handler diagnostic chạy trước hay sau handler của Host: không handler nào được sửa Model trong lượt phát.

Unbind đúng handler diagnostic, không Unbind All. Sau đó gọi TrySetAmount(3). A tới 3, Serial 2, ModelEventCount 2, HostEventCount 2 và Tall ApplyCount 3.

Nếu quên tháo diagnostic, các lượt tiếp theo không còn cùng baseline về người nghe. Ghi cấu hình binding trong bằng chứng, không chỉ ghi các lệnh chính.

### 9.6. SE-R6: bản sao cấu hình không trở thành trạng thái mới

Bắt đầu phiên mới, Setup A xong.

1. ReadConfig của A vào biến cục bộ LocalRules.
2. Đổi StartAmount trong LocalRules thành 9.
3. ReadConfig của A lần nữa: nguồn vẫn StartAmount 2.
4. Gọi Meter.TryInitialize(LocalRules): nhận ReadyExisting.
5. GetSnapshot vẫn Current 2, Capacity 10, Serial 0.
6. Gọi TrySetAmount(9): nhận Changed, Current 9, Serial 1.

Lượt này kiểm hai điều khác nhau: sửa bản sao không sửa nguồn Config, và khởi tạo lặp không Reset Meter. Trạng thái chỉ đổi ở bước 6 vì đó là lệnh có quyền cập nhật.

Nếu muốn test Rules không hợp lệ, làm phiên độc lập chưa khởi tạo: Capacity 0 hoặc StartAmount lớn hơn Capacity phải trả InvalidRules và giữ bReady false. Không gọi trên Meter đã Ready rồi kết luận validator đã chấp nhận dữ liệu sai; nhánh ReadyExisting đi trước validator theo hợp đồng đã chọn.

## 10. Đầu ra và điều kiện nghiệm thu

Đầu ra không phải một ảnh thanh đẹp. Cần đủ để một người khác biết bạn đã giữ luật, đổi hình và nối đúng instance.

Bộ bàn giao tối thiểu:

- Cây Component của BP_SplitExhibit, gồm loại thực của từng Component.
- Sơ đồ API Config → Host → Meter và Meter → Host → ActiveView.
- Giá trị Rules/Style của A và B.
- Bảng từng lệnh và kết quả enum của SE-R1.
- Bảng đổi View của SE-R2 với Transform tương đối, không chỉ ảnh.
- Bảng nối lại của SE-R3 với Model events khác Host events đúng phạm vi.
- Kết quả SE-R4/4B, SE-R5 và SE-R6 tách thành các lượt độc lập.
- Dấu vết cho biết phần nào thực sự đã chạy và phần nào mới suy luận.

Ví dụ manifest tham chiếu, không phải kết quả chạy:

```json
{
  "fixture": "SplitExhibit",
  "map": "/Game/SplitExhibit/L_SplitExhibit",
  "scope": "single-player, synchronous Blueprint fixture",
  "hostClass": "BP_SplitExhibit",
  "stateOwner": "Meter: BPC_ExhibitMeter",
  "presentationRoute": "Meter.OnChanged -> Host.HandleMeterChanged -> ActiveView.ApplySnapshot",
  "actors": {
    "A": { "capacity": 10, "startAmount": 2 },
    "B": { "capacity": 5, "startAmount": 1 }
  },
  "expected": {
    "SE-R1": {
      "A": { "current": 10, "serial": 3, "modelEvents": 3, "hostEvents": 3, "tallApplies": 4 },
      "B": { "current": 1, "serial": 0, "modelEvents": 0, "tallApplies": 1 }
    },
    "SE-R2": { "current": 7, "serial": 2, "barLengthCm": 140, "barApplies": 5 },
    "SE-R3": { "current": 8, "serial": 3, "modelEvents": 3, "hostEvents": 2, "tallApplies": 4 },
    "SE-R4": { "switchToBar": false, "currentAfterNextAdd": 7, "serial": 2 },
    "SE-R4B": { "setup": "BLOCKED", "meterReady": false, "command": "NotReady" },
    "SE-R5": { "nestedCommand": "Busy", "finalCurrent": 3, "serial": 2 },
    "SE-R6": { "sourceStartAfterLocalEdit": 2, "currentBeforeRealCommand": 2, "currentAfterRealCommand": 9 }
  },
  "observed": null,
  "runStatus": { "SE-R1": "NOT RUN", "SE-R2": "NOT RUN", "SE-R3": "NOT RUN", "SE-R4": "NOT RUN", "SE-R4B": "NOT RUN", "SE-R5": "NOT RUN", "SE-R6": "NOT RUN" },
  "executionStatus": "NOT RUN"
}
```

Không chép expected sang observed để hoàn thiện báo cáo. Khi có kết quả thật, giữ lại expected làm tiêu chí và thêm ảnh/log/số đọc tương ứng vào observed.

Các cổng sau là **tiêu chí dự kiến**, không phải log đã quan sát. Với mỗi hàng, đính kèm đúng CaseId, instance nguồn/đích, snapshot và số đọc thực tế; không ghép dữ liệu cuối của hai phiên khác nhau vào một kết luận.

| Cổng | Given — điều kiện đầu | When — phép kiểm | Then — tiêu chí dự kiến và điểm dừng |
|---|---|---|---|
| SE-G0 | Scene khớp mục 4, A 2/10 và B 1/5, mỗi host giữ đúng Config/Meter/targets | Setup trong phiên mới rồi đọc source identity, snapshot và geometry | A 2/Serial 0, B 1/Serial 0; mỗi Tall apply 1, Bar apply 0. Sai reference, mesh/pivot hoặc Scale mốc: BLOCKED trước khi chạy bảng số liệu |
| SE-G1 | A mới Setup, chỉ Meter có quyền ghi Current/Serial | Chạy SE-R1, chụp trước/sau các lệnh InvalidValue, CapacityExceeded và NoChange | Lệnh bị từ chối/không đổi giữ snapshot và event count; cuối A 10/Serial 3, Model events 3, Tall applies 4. Sai: FAIL, tìm caller ngoài hợp đồng, không sửa View để che |
| SE-G2 | A và B là hai instance cùng class, không có nguồn runtime chung | Đối chiếu B sau toàn bộ lệnh trên A của SE-R1 | B vẫn 1/5, Serial 0, Model events 0, Tall applies 1. Sai: dừng nghiệm thu tính độc lập và kiểm reference/biến dùng chung |
| SE-G3 | A bắt đầu lại baseline, hai adapter cấu hình hợp lệ | Chạy SE-R2, gồm switch và ba lần apply cùng snapshot | Cuối A 7/Serial 2, Bar dài 140 cm, Scale X 1.4 và Location X 70 cm; Bar applies 5, Tall ẩn. Apply/switch không tự ghi Model; sai: FAIL nhánh trình bày, giữ nguyên chứng cứ |
| SE-G4 | A Setup Tall trong phiên riêng | Chạy SE-R3, đổi trạng thái trong lúc presentation bị ngắt rồi nối lại | Sau nối lại hiện 5/10 bằng snapshot; cuối 8/Serial 3, Model events 3, Host events 2, Tall applies 4. Sai: kiểm nguồn binding và snapshot, không phát lại lệnh đã thực hiện |
| SE-G5 | Reference chỉ bị thay theo đúng SE-R4 hoặc SE-R4B, không xóa Component gốc | Chạy hai nhánh lỗi trong hai phiên độc lập | R4 giữ Tall khi SwitchToBar false, sau Add tới 7/Serial 2; R4B Setup BLOCKED, Meter chưa Ready, lệnh NotReady. Không dùng bảng của phiên thành công để đánh PASS nhánh bị chặn |
| SE-G6 | Baseline và listener riêng đúng từng phiên | Chạy SE-R5 rồi SE-R6 độc lập | R5 lệnh callback Busy, cuối 3/Serial 2 và đã tháo đúng diagnostic handler; R6 Config vẫn StartAmount 2, Current giữ 2 trước lệnh thật rồi thành 9/Serial 1. Sai: giữ FAIL và kiểm guard/quyền cập nhật |
| SE-G7 | Đã ghi Rules/Style, reference, scene và Blueprint cần lưu | Lưu không báo lỗi, mở lại đúng map, xác nhận baseline rồi chạy lại case đã chọn | Cấu hình dựng bàn thử khớp mốc và từng run có evidence; mục chưa chạy giữ NOT RUN. Lỗi lưu hoặc source mismatch: BLOCKED; không coi đây là chứng minh đã lưu tiến độ runtime qua SaveGame |

Chỉ chốt bàn giao khi các run cần nghiệm thu có bằng chứng và từng sai lệch đã được giải thích. Nhánh cố ý làm hỏng đầu vào có thể đạt mục tiêu chẩn đoán khi trả đúng BLOCKED/NotReady, nhưng không biến thành một phiên Model đã sẵn sàng. Nếu switch/apply thất bại, giữ snapshot và dấu vết lỗi, kiểm đường phục hồi của mục 8.4; không thay Meter hoặc sao chép expected sang observed để vượt cổng.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả | Cách sửa và kiểm lại |
|---|---|---|
| Đổi thanh đứng sang ngang làm Current về StartAmount | SwitchView gọi Initialize/Reset hoặc tạo Meter mới; người chơi mất tiến độ chỉ vì đổi phần nhìn | Giữ Meter instance; Switch chỉ đổi adapter rồi apply snapshot; so Serial trước/sau |
| Vừa vẽ text vừa tăng Current | Presenter trở thành nguồn luật thứ hai; refresh lặp là một lần cộng ngoài ý định | Apply chỉ ghi phần nhìn; chạy ba lần cùng snapshot và so Meter |
| Meter có biến Widget reference | Luật bị ràng buộc với một giao diện; gỡ UI làm lệnh hỏng hoặc giữ reference không cần thiết | Truyền snapshot scalar, để Host/View lo adapter; thử lệnh khi disconnected |
| A và B cùng đổi | Tìm Component đầu tiên trong World hoặc dùng biến chung; đối chứng bị phá | Dùng Component reference của đúng host; chụp tên Owner và Target của node |
| Đọc cấu hình làm phát sự kiện | Getter có side effect; debug hoặc binding làm thay kết quả | ReadConfig chỉ trả dữ liệu, thử đọc ba lần và so trạng thái/bộ đếm |
| Khởi tạo lặp đặt lại tiến độ | Thiếu ReadyExisting hoặc trộn setup với reconnect | Tách TryInitialize khỏi ConnectPresentation; chạy SE-R6 |
| Nhãn ban đầu trống tới lần thêm đầu | Chỉ nghe event, không có snapshot đầu; người đọc thấy dữ liệu thiếu dù Model đúng | Sau ReadyNew/ReadyExisting gọi GetSnapshot và apply |
| Nối lại vẫn hiện số trước lúc ngắt | View chỉ giữ LastSnapshot cũ; thay đổi trong lúc ngắt không được biểu diễn | Pull snapshot nguồn hiện tại sau bind lại, so Model/Host events đúng phạm vi |
| Thanh hiện 0 khi Current 2/10 | Chia Integer trước khi chuyển Float; tỷ lệ bị làm tròn | Đổi từng toán hạng sang Float trước chia và kiểm Length 20 cm của Tall |
| Thanh đổi tỷ lệ kỳ lạ khi parent scale | Công thức giả định mốc unit scale nhưng scene không còn mốc đó | Xác nhận ViewRoot scale1 hoặc đổi hợp đồng toán học; không sửa Current để bù |
| Clear hết listener khi đổi View | Dùng Unbind All; diagnostic hoặc hệ thống khác cũng mất sự kiện | Unbind đúng handler do Host sở hữu, kiểm listener riêng còn hoạt động |
| Callback gây nhiều lần cộng hoặc lặp vô hạn | Người nghe gọi lệnh trở lại khi đang phát; một thay đổi kích hoạt vòng feedback | Cấm mutation trong presenter và giữ Busy guard của fixture; chạy SE-R5 |
| Không có BarFill nhưng vẫn ẩn Tall | Mutate trước khi validate; bộ đang dùng bị mất vì bộ mới chưa sẵn sàng | Kiểm adapter đích trước, giữ nguyên ActiveView khi trả false |
| Dùng Scale làm nguồn số lượng | Asset hoặc artist thay hình là luật đổi; không còn cách phân biệt dữ liệu và biểu diễn | Đọc snapshot của Meter; so hình chỉ để kiểm cách biểu diễn |
| Config nguồn bị ghi Current runtime | StartAmount không còn là đầu vào; lượt sau kế thừa trạng thái ngoài dự kiến | Giữ Config chỉ chứa thiết kế, áp SaveGame riêng nếu cần lưu tiến độ |
| Kết quả lệnh đúng nhưng manifest nói đã chạy mọi nhánh | Trộn suy luận với bằng chứng; người nhận không biết lỗ hổng kiểm thử | Giữ NOT RUN/BLOCKED từng case, chỉ đánh PASS khi có dữ kiện tương ứng |

## 12. Bài thực hành

Không thay thẳng fixture chính để trả lời bằng cảm giác. Với mỗi bài, ghi dữ kiện, kết quả dự đoán, phép kiểm và phần giải thích trước khi mở đáp án.

### Bài 1: một lệnh, hai kiểu nhìn

Một Meter mới có Capacity 8, StartAmount 2. Tall MaxLength 80 cm; Bar MaxLength 160 cm. Chạy TryAdd(3), TrySetAmount(5), TryAdd(4), rồi SwitchToBar.

1. Ghi kết quả từng lệnh, Current và Serial cuối.
2. Tính chiều dài Tall sau lệnh thêm hợp lệ và chiều dài Bar sau switch.
3. Nêu vì sao switch không được tăng Serial.
4. Nếu Bar ApplyCount tăng nhưng ModelEventCount không tăng, cần kiểm thêm điều gì trước khi gọi đó là lỗi?

### Bài 2: chọn đúng nơi sửa

Đặt từng yêu cầu vào Config, Meter, View hoặc Host và giải thích một câu:

- Giới hạn của trạm mới đổi từ 10 sang 12 ở lượt chơi sau.
- Yêu cầu thêm 4 khi Current đang là 9/10.
- Đổi chữ “A” thành một nhãn hiển thị khác.
- Chuyển từ TallAdapter sang BarAdapter.
- Kết thúc một listener do Host đã bind.
- Phát hiện một snapshot có Current lớn hơn Capacity.

Đừng trả lời “đặt ở mọi nơi để chắc chắn”. Chỉ rõ nơi xác nhận và nơi phản hồi.

### Bài 3: người nghe đến muộn

Capacity 6, StartAmount 1. Setup Tall, TryAdd(2), ngắt presentation, TryAdd(1), TrySetAmount(5), rồi nối lại. Không có lệnh nào khác.

1. Tính Current, Serial và ModelEventCount.
2. Tính HostEventCount nếu Host chỉ nghe lúc kết nối.
3. Tính Tall ApplyCount nếu mỗi kết nối lấy một snapshot và mỗi event được nghe apply một lần.
4. Vì sao không phát lại hai lệnh bị bỏ lỡ để khôi phục thanh?

### Bài 4: tìm đường phụ thuộc ngược

Bạn nhận graph mô tả sau:

```text
Meter.OnChanged(Snapshot)
    → View.ApplySnapshot(Snapshot)
        → SetText
        → Meter.TryAdd(1)
```

1. Chỉ ra trách nhiệm bị vi phạm.
2. Với guard bDispatching của bài, lệnh cuối trả gì?
3. Bỏ guard nhưng giữ graph có giải quyết vấn đề không?
4. Viết đường gọi đúng cho một nút “Thêm 1” do người chơi thực sự yêu cầu.

### Bài 5: thay View có điều kiện

A đang 4/10, Serial 2, Tall hiện đúng. BarAdapter được đánh dấu configured nhưng BarFill vừa không còn hợp lệ trước lượt chuyển.

1. Ghi các kiểm tra phải làm trước khi ẩn Tall.
2. Khi chuyển thất bại, những field nào của Meter phải giữ nguyên?
3. Nếu apply thất bại sau khi đã đổi ActiveView, nêu cách phục hồi và bằng chứng cần thu.
4. Vì sao việc dựng một Meter mới với StartAmount 4 không phải cách sửa đúng cho lỗi này?

### Bài 6: cấu hình hợp lệ và phạm vi bản sao

Một Config trả Rules (Capacity 5, StartAmount 2). Trước khi Model khởi tạo, caller đổi **bản cục bộ** StartAmount thành 7 rồi truyền bản đó vào TryInitialize.

1. Kết quả khởi tạo là gì và bReady ra sao?
2. ReadConfig lại trên cùng nguồn trả StartAmount nào?
3. Sửa bản cục bộ thành StartAmount 3 rồi khởi tạo lại trên Model vẫn chưa Ready: kết quả và snapshot là gì?
4. Sau TryAdd(1), gọi TryInitialize với bản (5, 0). Current có về 0 không? Giải thích theo đúng thứ tự nhánh của hợp đồng.

## 13. Đáp án gợi ý Bài thực hành

<details>
<summary>Mở sau khi đã viết dự đoán cho Bài 1–6</summary>

**Bài 1.** TryAdd(3) được chấp nhận: Current 5, Serial 1. TrySetAmount(5) trả NoChange; TryAdd(4) trả CapacityExceeded vì chỉ còn 3. Current/Serial cuối vẫn 5/1. Tall dài 5/8 × 80 = 50 cm; Bar dài 5/8 × 160 = 100 cm. Switch là thay biểu diễn, không ghi Model. ApplyCount tăng mà ModelEventCount không tăng có thể đúng khi lấy snapshot hoặc refresh; kiểm thao tác đang đo và snapshot trước/sau thay vì buộc hai bộ đếm bằng nhau.

**Bài 2.** Giới hạn cho lượt sau thuộc Config; Model đọc và chốt khi khởi tạo mới. Thêm 4 tại 9/10 do Meter từ chối CapacityExceeded. Nhãn thuộc Style/Config và được View biểu diễn, không cần sửa Current. Đổi adapter và tháo listener do Host điều phối. Snapshot vượt miền phải bị View từ chối/báo lỗi; kiểm nguồn của snapshot và lỗi trong Model hoặc đường giả mạo, không tự clamp rồi coi luật đã được sửa. Meter vẫn là nơi bảo vệ dữ liệu thật.

**Bài 3.** Khởi tạo 1; thêm 2 thành 3/Serial 1; thêm 1 khi ngắt thành 4/Serial 2; đặt 5 thành 5/Serial 3. ModelEventCount 3. Host nghe sự kiện đầu, không nghe hai thay đổi trong thời gian ngắt nên HostEventCount 1. Tall apply lần đầu ở Setup, lần hai do event đầu, lần ba khi nối lại: ApplyCount 3. Phát lại lệnh sẽ tạo thay đổi mới trên Model vốn đã tới 5; snapshot mới chỉ mô tả kết quả hiện có, không lặp nghiệp vụ.

**Bài 4.** Presenter đang gọi lệnh nghiệp vụ khi nhận thông báo về kết quả nghiệp vụ. Với guard, TryAdd(1) trả Busy và không đổi trạng thái. Bỏ guard không sửa trách nhiệm; có thể tạo vòng gọi lặp hoặc nhiều lần cộng. Đường đúng: input có ý định → Host chuyển TryAdd(1) tới Meter → kết quả Changed hoặc lý do từ chối → OnChanged khi thực sự đổi → View ApplySnapshot chỉ sửa phần nhìn.

**Bài 5.** Kiểm Active/đích, bConfigured, tính hợp lệ của các target, nguồn Meter Ready và snapshot hợp lệ trước khi giấu Tall. Nếu thất bại, Current 4, Capacity 10, Serial 2 cùng ModelEventCount giữ nguyên. Nếu bước apply sau mutation thất bại, ghi lỗi, đổi lại Tall và apply cùng snapshot, kiểm Tall/Bar visibility và source identity. Tạo Model mới làm mất danh tính và lịch sử Serial, đồng thời biến lỗi trình bày thành Reset luật; giữ một giá trị Current giống nhau không đủ chứng minh trạng thái đã bảo toàn.

**Bài 6.** Bản (5, 7) không hợp lệ nên trả InvalidRules, bReady false; Config nguồn vẫn StartAmount 2. Bản (5, 3) hợp lệ: ReadyNew, snapshot Ready, Capacity 5, Current 3, Serial 0. TryAdd(1) đưa Current 4, Serial 1. TryInitialize(5, 0) sau đó trả ReadyExisting và bỏ qua đầu vào mới theo hợp đồng; Current không về 0. Nếu sản phẩm cần đổi cấu hình trong phiên, phải thiết kế lệnh đổi luật riêng, không tận dụng khởi tạo lặp.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao một Struct snapshot không tự trở thành “bất biến” chỉ vì được đặt tên Snapshot?
2. Meter không biết TextRenderComponent thì phần nào của hệ thống chịu trách nhiệm tìm và truyền đúng Label?
3. Tại sao ApplySnapshot không được đánh dấu Pure dù nó không sửa Current của Meter?
4. Khác biệt giữa NoChange và Changed ảnh hưởng thế nào tới Serial và OnChanged?
5. Nếu chỉ có dispatcher mà không có getter snapshot, bộ nhìn mới thiếu điều gì?
6. Có cần tạo Config ActorComponent cho mọi tính năng không? Khi nào một Struct ở Host đã đủ?
7. Vì sao Unbind All không phải đường mặc định khi ngắt một bộ trình bày?
8. Một phép thử cho kết quả đúng trong một phiên PIE có chứng minh SaveGame, replication và bản đóng gói đã đúng không?

<details>
<summary>Đáp án tự kiểm tra 1–8</summary>

1. Struct chỉ gom dữ liệu. Quyền truy cập, việc truyền theo giá trị và API không cho người nhận sửa nguồn mới tạo ranh giới của bài; Struct có Object reference còn có thể dẫn tới đối tượng mutable bên ngoài.
2. Host ghép các Component cụ thể của instance với adapter. Config cung cấp Style; View áp Style/snapshot lên Label được truyền. Meter không tìm phần nhìn.
3. Nó thay Transform, visibility, text và counters của View. “Không sửa Model” không đồng nghĩa “không có side effect”; lệnh render vẫn cần dây thực thi.
4. Changed có một lần ghi Current và tăng Serial, rồi một OnChanged. NoChange giữ nguyên mọi trạng thái luật và không phát thay đổi mới.
5. Nó không có cách nhận đầy đủ trạng thái đã tồn tại trước lúc bind hoặc trong lúc bị ngắt. Lịch sử sự kiện không được dispatcher tự lưu để gửi lại; snapshot hiện tại giải quyết nhu cầu đồng bộ ban đầu của fixture.
6. Không. Nếu cấu hình nhỏ, một Struct Instance Editable ở Host và truyền vào Model đã đủ. Component riêng đáng dùng khi có trách nhiệm, mức tái sử dụng hoặc cách kiểm chứng cần tách rõ; không tách chỉ để đủ số lớp.
7. Nó có thể gỡ người nghe không thuộc phần đang dọn, làm lỗi hệ khác khó liên hệ với thao tác đổi UI. Host nên tháo đúng handler trên đúng nguồn mà nó đã bind.
8. Không. Bài chỉ kiểm hợp đồng đồng bộ một người chơi và cấu hình/đối tượng trong fixture. Lưu bền, authority mạng, streaming và bản đóng gói có đầu vào, vòng đời và phép kiểm riêng.

</details>

## 15. Checklist nghiệm thu

- [ ] Ghi được Config, Model, View và Host cụ thể của từng instance, không chỉ tên class.
- [ ] Chỉ Meter ghi Current và Serial; không có đường Set trực tiếp từ Host/View.
- [ ] Getter cấu hình và snapshot không phát sự kiện hoặc đổi trạng thái.
- [ ] Rules được kiểm hợp lệ và chốt theo một hợp đồng khởi tạo rõ ràng.
- [ ] Payload thông báo chỉ chứa dữ liệu cần hiển thị, không kèm reference phần nhìn.
- [ ] Presenter nhận đúng Scene/Primitive targets; không tìm đối tượng đầu tiên trong World.
- [ ] Snapshot đầu được apply sau Setup, và snapshot hiện tại được apply khi nối lại.
- [ ] Set tuyệt đối, Add cộng dồn, NoChange và từ chối có kết quả/bộ đếm đúng nghĩa.
- [ ] Thay View hoặc apply lặp không đổi Current, Capacity hay Serial.
- [ ] Hai instance giữ trạng thái riêng và được đối chiếu sau cùng một lượt thử.
- [ ] View phụ không hợp lệ được chặn trước khi che View đang dùng được.
- [ ] Handler được dỡ đúng nguồn và đúng listener do Host sở hữu.
- [ ] Giả định về Cube, pivot, relative transform, unit scale và collision được ghi rõ.
- [ ] Kết quả từng case tách expected khỏi observed, giữ NOT RUN/BLOCKED đúng thực tế.
- [ ] Các nhánh mạng, lưu bền hoặc bất đồng bộ chưa thực hiện không được báo là đã kiểm chứng.

## Tài liệu tham khảo

- [Components — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6): năng lực và vai trò của các nhóm Component.
- [Blueprint Variables — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): kiểu dữ liệu và phạm vi chỉnh biến trong Blueprint/instance.
- [Struct Variables in Blueprints — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6): Make, Break và truy cập dữ liệu Struct.
- [Functions — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): quyền truy cập, Pure và hàm có side effect.
- [Event Dispatchers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6): khai báo và truyền dữ liệu qua thông báo.
- [Binding and Unbinding Events — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/binding-and-unbinding-events-in-unreal-engine?application_version=5.6): quản lý listener theo đúng nguồn.
- [Blueprint Communication Usage — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6): lựa chọn gọi trực tiếp, thông báo hoặc interface theo nhu cầu.
- [Blueprint Best Practices — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): đóng gói hành vi tái sử dụng và chọn cập nhật theo sự kiện.
