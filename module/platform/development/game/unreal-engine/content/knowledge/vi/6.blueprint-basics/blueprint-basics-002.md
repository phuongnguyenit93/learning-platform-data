# Khai báo biến, kiểu dữ liệu và giá trị mặc định

> **Trọng tâm bài học:** Khai báo biến bằng ý nghĩa, kiểu, đơn vị và phạm vi ghi, rồi phân biệt default của class, override của instance và giá trị hiệu lực sau khởi tạo. **Nguyên tắc cốt lõi:** Kiểu pin đúng chưa bảo đảm dữ liệu hợp lệ; chốt mốc nhận cấu hình, kiểm đầu vào trước commit và đối chiếu snapshot của đúng instance thay vì suy từ nhãn hoặc một lần Compile.

## Mục tiêu học tập

1. Chọn Boolean, Integer, Float, Name, Text, String và reference theo ý nghĩa của dữ liệu thay vì chỉ theo việc pin có nối được hay không.
2. Khai báo biến trong My Blueprint, Compile rồi xác nhận kiểu, default, category, tooltip và những quyền chỉnh cần thiết.
3. Phân biệt giá trị nền của class, override ở một instance, tham số khởi tạo khi spawn và giá trị runtime đã được graph cập nhật.
4. Đọc một phép tính tỉ lệ để tìm lỗi chia nguyên hoặc đổi kiểu sai vị trí.
5. Dùng hai đối tượng đối chứng cùng một class để chứng minh thao tác chỉ thay đúng trạng thái được giao.
6. Bàn giao bảng schema, graph và các mốc bằng chứng mà không nhầm Save asset với lưu tiến trình trò chơi.

## 1. Bối cảnh, phạm vi và điều kiện thực hành

Một Blueprint có thể Compile nhưng diễn đạt sai dữ liệu. Bài dựng **CardSchema**: hai thẻ dùng chung class, có cấu hình và state riêng để kiểm chứng kiểu, default, override, tham số spawn và phạm vi ghi.

Bảng số là **kỳ vọng từ đặc tả**, chưa phải kết quả chạy Unreal. Người viết chưa Compile, Play hay đóng gói fixture. Ghi observed của bạn và giữ `NOT RUN` cho phần chưa thực hiện.

### 1.1. Chuẩn bị và giới hạn

Dùng project thực hành riêng hoặc bản sao được phép sửa. Mốc thuật ngữ là Unreal Engine 5.6; ghi engine thực tế và đọc kiểu pin/tooltip nếu giao diện khác. Cần biết tạo Actor Blueprint, đặt instance, thêm Scene/Text Render Component và chạy PIE.

Chỉ một World, không Tick, timer, replication, plugin ngoài hay SaveGame. Không đổi kiểu dữ liệu dự án thật hoặc sửa Engine asset. Bài không chứng minh hiệu năng/đóng gói. Tên field, giới hạn Capacity 20 và luật từ chối toàn bộ là quy ước riêng của CardSchema, không phải yêu cầu chung của engine.

## 2. Biến là hợp đồng gồm nhiều phần

Một khai báo cần tên, kiểu và hợp đồng:

```text
Tên: Capacity
Kiểu: Integer
Ý nghĩa: số ô tối đa của riêng thẻ này
Đơn vị: ô
Nguồn cấu hình: Class Defaults hoặc instance override trước khi InitializeCard
Miền hợp lệ của fixture: 1 tới 20
Ai được ghi: người dựng nội dung trước init; runtime không sửa trực tiếp
Ai dùng: InitializeCard chép sang EffectiveCapacity
Bằng chứng: schema + snapshot của đúng instance
```

Hai biến cùng kiểu `Integer` chưa chắc thay được cho nhau. `Capacity` là giới hạn, `CurrentCount` là trạng thái, còn `MutationCount` là số lần cập nhật được chấp nhận. Dùng một biến cho cả ba khiến graph ngắn nhưng làm mất nghĩa.

Có bốn câu hỏi cần trả lời trước khi tạo biến:

1. Dữ liệu là cấu hình, trạng thái hay kết quả tính tạm?
2. Nó thuộc một instance, một lượt gọi function hay tài nguyên dùng chung?
3. Giá trị nào là hợp lệ và chỗ nào kiểm tra?
4. Ai được ghi và khi nào được ghi?

Nếu chưa trả lời được, thêm một ô trên Details chỉ làm cho sai lệch dễ nhập hơn.

`0` đúng kiểu Integer nhưng sai miền Capacity của CardSchema; Compile không thay validation. Dùng tên có nghĩa như InitialCount, CurrentCount, FillRatio và LabelLocalTransform để người đọc không nhầm đầu vào, trạng thái, tỉ lệ và không gian.

## 3. Chọn kiểu theo câu hỏi mà dữ liệu trả lời

Tài liệu [Blueprint Variables](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6) mô tả các kiểu và cách truy cập biến. Bảng dưới áp dụng chúng vào bài toán thẻ, không phải một danh mục đầy đủ của engine.

| Dữ liệu cần diễn đạt | Kiểu chọn trong CardSchema | Câu hỏi kiểm tra |
|---|---|---|
| Có nhận yêu cầu trong phiên này không | Boolean | Chỉ có hai giá trị hay thật ra có nhiều trạng thái? |
| Có bao nhiêu ô đang dùng | Integer | Có nghĩa gì với 2,5 ô không? |
| Chiều dài tham chiếu và tỉ lệ | Float hoặc kiểu Real tương ứng | Có phần lẻ, đơn vị và miền hợp lệ nào? |
| Mã thẻ do fixture quản lý | Name | Đây là danh tính hay câu hiển thị? |
| Tiêu đề cho người học nhìn | Text | Có cần giữ khả năng địa phương hóa không? |
| Dòng chẩn đoán tạm | String | Chỉ ghép/ghi chẩn đoán, không dùng làm luật? |
| Biến đổi tương đối của nhãn | Transform | Được hiểu so với parent nào? |
| Một thẻ khác đang tồn tại | BP_SchemaCard Object Reference | Đang giữ instance nào và còn dùng được không? |
| Loại thẻ để tạo thêm | BP_SchemaCard Class Reference | Đây là class, không phải Actor đã đặt trong Level? |

### 3.1. Boolean và số nguyên có nghĩa riêng

`bAllowRequests = false` đóng cổng lệnh, không làm count về 0. Thẻ đầy vẫn có thể mở cổng và trả NoRoom; thẻ chưa đầy có thể trả Closed. Nếu nghiệp vụ cần nhiều trạng thái, chọn enum thay vì nhiều Boolean mâu thuẫn.

CurrentCount là số ô nguyên, không parse Text làm luật. Fixture giới hạn Capacity/Delta trong 1..20 và chỉ cộng sau kiểm Room; đây là cách thu hẹp đầu vào, không bảo đảm mọi phép cộng Integer an toàn.

### 3.2. Float dùng để diễn đạt tỉ lệ, không thay luật đếm

Ở A có `CurrentCount = 3` và `EffectiveCapacity = 5`:

```text
FillRatio = ToFloat(3) / ToFloat(5) = 0.6
FilledLengthCm = 200.0 * 0.6 = 120.0 cm
```

Nếu chia hai số nguyên rồi mới đổi kết quả sang Float:

```text
ToFloat(3 / 5) = ToFloat(0) = 0.0
```

Phần lẻ đã mất trước khi conversion. Một node chuyển kiểu ở cuối graph không phục hồi được nó.

Hãy kiểm tra hai pin đầu vào của phép chia và pin output. Với node toán có type promotion, đừng chỉ đọc ký hiệu `/`. Muốn chia thực thì chọn đúng kiểu của phép toán, không dựa vào màu pin trong một ảnh chụp.

Tỉ lệ `0.6` là một số thực cần đối chiếu bằng dung sai trong phép thử. Fixture dùng dung sai tuyệt đối `0.0001` cho FillRatio và `0.01 cm` cho FilledLengthCm. Các phép so luật số lượng vẫn dùng Integer chính xác. Không đổi `CurrentCount` thành Float chỉ vì phần trình bày cần phần lẻ.

## 4. Name, Text và String không phải ba cách viết cùng một việc

CardSchema tách ba vai trò:

- `CardKey: Name` là mã ổn định trong dữ liệu fixture.
- `DisplayTitle: Text` là tiêu đề nhìn thấy.
- Một dòng `String` chỉ được tạo khi xuất chẩn đoán.

Theo [String Handling](https://dev.epicgames.com/documentation/en-us/unreal-engine/string-handling-in-unreal-engine?application_version=5.6), Name có so sánh không phân biệt hoa thường. Vì vậy bài **không** cho dùng `Card_A` và `card_a` để biểu diễn hai mã khác nhau. Name cũng không tự bảo đảm tính duy nhất; bài gán mã khác nhau và người dựng bàn thử phải kiểm tra danh mục.

Text dành cho câu trình bày cần giữ ngữ cảnh ngôn ngữ. [Text Localization](https://dev.epicgames.com/documentation/en-us/unreal-engine/text-localization-in-unreal-engine?application_version=5.6) giải thích vai trò FText và Format Text. Chọn Text không tự dịch nội dung; nó chỉ tránh tự loại bỏ cơ sở của quy trình địa phương hóa.

### 4.1. Một tiêu đề đổi được, danh tính không được đổi theo

Giả sử A có:

```text
CardKey = CS_A
DisplayTitle = Bộ sưu tập lá
```

Đổi tiêu đề thành `Lá trong vườn` thì mã vẫn là `CS_A`. Dữ liệu đối chiếu không dùng câu hiển thị làm khóa.

Ngược lại, đổi nhãn Actor trong Outliner thành `Card_A_Test` cũng không tự đổi `CardKey`. Nhãn giúp người dựng cảnh tìm instance, không thay thế field nghiệp vụ.

### 4.2. Format Text cho sản phẩm; String cho dấu vết

Mẫu trình bày của thẻ:

```text
{Title}
{Current} / {Capacity}
```

Tạo node `Format Text` với literal pattern và nối `EffectiveTitle`, `CurrentCount`, `EffectiveCapacity` vào đúng pin. Đầu ra Text đi vào `Set Text` của Text Render Component.

Dòng chẩn đoán có thể bao gồm `CardKey`, tên instance và các số bằng String. Không lấy dòng đã ghép để phân tích ngược ra trạng thái. Ví dụ, không tìm ký tự `"5 / 5"` trên nhãn để quyết định thẻ đầy.

### 4.3. Giới hạn conversion

Không tạo ID bằng Text → String → Name từ tiêu đề. Giữ Name cho phép so mã, Text cho giao diện và chỉ chuyển thành String ở rìa chẩn đoán. Conversion có chủ đích không thay hợp đồng danh tính.

## 5. Default, override và giá trị runtime nằm ở các mốc khác nhau

Đọc bốn mốc sau:

```text
Class Defaults của BP_SchemaCard
    ↓ tạo instance hoặc làm nền cho field chưa override
Details của Card_A trong Level đã lưu
    ↓ đầu vào được InitializeCard đọc tại phiên thử
EffectiveCapacity và CurrentCount của runtime Card_A
    ↓ TryAdd ghi trạng thái được chấp nhận
Kết quả GetSnapshot tại một mốc cụ thể
```

### 5.1. Chốt đúng nguồn cấu hình

Compile biến mới rồi đọc Class Defaults, chốt nền trước khi đặt A/B. Giá trị sửa riêng A phải ghi ở bảng override A, không sửa class để đạt một ngoại lệ.

Không giả định đổi class default sẽ cập nhật mọi instance: cần đọc từng field, override và phiên bản engine. Fixture tránh phụ thuộc giả định đó bằng cách chốt nền trước rồi kiểm instance.

### 5.2. Quyền nhập không thay validation

Cấu hình mở Instance Editable; CurrentCount, bReady, MutationCount giữ nội bộ. Kiểm các Set node thực tế, vì ẩn một field trên Details không chứng minh không graph nào ghi nó. Bên ngoài chỉ gọi TryAdd, không có setter tùy ý cho count.

### 5.3. Field đầu vào và field hiệu lực được cố ý tách

`Capacity` là đầu vào trước khởi tạo. `EffectiveCapacity` là giá trị đã nhận cho một phiên. Nếu graph chẩn đoán sửa `Capacity` sau Initialize, nó không được tự thay đổi mẫu số đang dùng.

Đây là cơ chế **chép cấu hình một lần** do bạn thiết kế, không phải tính năng tự có của Blueprint variable. Nếu một tính năng cần đổi capacity lúc chơi, nó phải có API mới với luật xử lý CurrentCount và bằng chứng riêng. Không sửa trực tiếp EffectiveCapacity để né API.

### 5.4. Save không phải một nghĩa duy nhất

Save Blueprint lưu nội dung class; Save Level lưu dữ liệu màn chơi và các thay đổi phù hợp trong Editor. Việc runtime CurrentCount tăng không tự tạo bản lưu tiến trình.

Bài không có SaveGame class, không có slot và không gọi hàm ghi/đọc tiến trình. Theo [Saving and Loading Your Game](https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine?application_version=5.6), lưu game cần luồng dữ liệu và thao tác lưu riêng. Vì vậy không đánh dấu SaveGame rồi tuyên bố fixture đã lưu được số lượng giữa hai phiên.

## 6. Sản phẩm mẫu: schema và graph CardSchema

### 6.1. Nội dung phải tạo trong vùng riêng

Tạo folder `/Game/CardSchemaLab` trong project thực hành:

```text
/Game/CardSchemaLab
├── Blueprints
│   └── BP_SchemaCard
└── Maps
    └── L_CardSchemaLab
```

Đây là tên dự kiến của sản phẩm tự dựng, không phải các file đã có sẵn trong project. Không chỉnh asset trùng tên của người khác. Nếu folder hoặc asset đã tồn tại với nội dung khác, chọn vùng thực hành mới và ghi đường dẫn thật trong manifest.

`BP_SchemaCard` kế thừa Actor. Cây Component:

```text
DefaultSceneRoot
└── CardLabel : Text Render Component
```

Không cần mesh, material, collision hoặc pawn. Đặt `CardLabel` tương đối với root, dùng chữ dễ đọc và kiểm tra từ một góc nhìn phù hợp. Bản số liệu vẫn là bằng chứng chính nếu font chưa hiện đầy đủ ký tự tiếng Việt.

Tắt Actor Tick cho fixture nếu đang bật và không tạo graph Tick. Không cần cập nhật nhãn mỗi frame vì chỉ Initialize và TryAdd có thể đổi nội dung.

### 6.2. Bảng cấu hình của class

Mọi biến trong bảng này là member của `BP_SchemaCard`, không phải biến Level Blueprint. Mở Instance Editable cho các field được đánh `Có`; thêm tooltip có nghĩa và category `Card|Config`. Compile để xác nhận loại.

| Biến | Kiểu | Class default | Instance Editable | Expose on Spawn trong lượt spawn |
|---|---|---|---|---|
| `CardKey` | Name | `CS_Default` | Có | Có |
| `DisplayTitle` | Text | `Thẻ trưng bày` | Có | Có |
| `Capacity` | Integer | `5` | Có | Có |
| `InitialCount` | Integer | `1` | Có | Có |
| `bAllowRequests` | Boolean | `true` | Có | Có |
| `ReferenceLengthCm` | Float/Real | `200.0` | Có | Có |
| `LabelLocalTransform` | Transform | Location `(0,0,140)`, Rotation `(0,0,0)`, Scale `(1,1,1)` | Có | Có |
| `LinkedCard` | BP_SchemaCard Object Reference | `None` | Có | Không |

ReferenceLengthCm không phải kích thước mesh. Nó là chiều dài tham chiếu dùng để diễn giải phần lấp theo tỉ lệ; fixture chỉ xuất số `FilledLengthCm`, không dựng thanh hình học. Nhờ vậy bạn kiểm phép tính mà không lẫn với asset scale.

Không bật Expose on Spawn cho LinkedCard ở lượt này, để nhánh spawn tập trung vào **dữ liệu giá trị**. Reference tại runtime sẽ được gán bởi function liên kết riêng ở phần sau.

### 6.3. Trạng thái nội bộ

Không mở Instance Editable hoặc Expose on Spawn cho các biến sau. Đặt category `Card|Runtime` và không mở đường ghi tùy ý từ Blueprint khác.

| Biến | Kiểu | Giá trị nền | Ai được ghi |
|---|---|---|---|
| `bReady` | Boolean | `false` | InitializeCard |
| `bEffectiveAllowRequests` | Boolean | `false` | InitializeCard |
| `EffectiveKey` | Name | `None` | InitializeCard |
| `EffectiveTitle` | Text | rỗng | InitializeCard |
| `EffectiveCapacity` | Integer | `0` | InitializeCard |
| `EffectiveReferenceLengthCm` | Float/Real | `0.0` | InitializeCard |
| `CurrentCount` | Integer | `0` | InitializeCard, TryAdd |
| `MutationCount` | Integer | `0` | InitializeCard, TryAdd |
| `EffectiveLabelLocalTransform` | Transform | Identity | InitializeCard |
| `EffectiveLinkedCard` | BP_SchemaCard Object Reference | `None` | InitializeCard, TryLinkCard |
| `LastResult` | Name | `NotInitialized` | Các lệnh có kết quả |

`MutationCount` chỉ tính lần TryAdd thành công. Chép InitialCount trong Initialize không tăng bộ đếm này. Phép đọc snapshot, so reference và RefreshLabel cũng không tăng.

`FillRatio` và `FilledLengthCm` là **output tính từ trạng thái**, không cần thêm member lưu một bản sao có thể bị cũ. Một function trả hai số hoặc hai output của snapshot đủ cho fixture.

### 6.4. Phạm vi local

Trong TryAdd, `Room: Integer` là local của lượt gọi, không phải state dùng chung. Phần khác cần Room thì tính từ snapshot ở mốc của nó. [Blueprint Best Practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6) phân biệt local và member; bài chọn theo việc có cần nhớ dữ liệu sau function không.

## 7. Dựng graph và chốt đường ghi

Các khối sau là recipe logic, không phải mã để dán vào Blueprint Editor. Tạo đúng input/output, exec và Target; đọc kiểu pin của bản engine đang dùng.

### 7.1. InitializeCard: kiểm đầu vào trước khi chép

Tạo function **impure**, không input, output:

```text
bSuccess : Boolean
Result   : Name
```

Giá trị output trên mọi nhánh phải được nối rõ, không để một nhánh dựa vào default tình cờ của pin.

Thứ tự quyết định:

```text
InitializeCard
  nếu bReady:
    bSuccess = false
    Result = AlreadyInitialized
    LastResult = AlreadyInitialized
    return

  nếu CardKey == None:
    Result = InvalidKey
    bSuccess = false
    LastResult = InvalidKey
    return

  nếu Capacity < 1 hoặc Capacity > 20:
    từ chối InvalidCapacity

  nếu InitialCount < 0 hoặc InitialCount > Capacity:
    từ chối InvalidInitialCount

  nếu ReferenceLengthCm không thỏa 1.0 <= value <= 1000.0:
    từ chối InvalidReferenceLength

  chép CardKey sang EffectiveKey
  chép DisplayTitle sang EffectiveTitle
  chép Capacity sang EffectiveCapacity
  chép bAllowRequests sang bEffectiveAllowRequests
  chép ReferenceLengthCm sang EffectiveReferenceLengthCm
  chép LabelLocalTransform sang EffectiveLabelLocalTransform
  đặt CurrentCount = InitialCount
  đặt MutationCount = 0
  đặt EffectiveLinkedCard = None
  đặt bReady = true
  đặt LastResult = Initialized
  gọi RefreshLabel
  bSuccess = true
  Result = Initialized
```

“Không thỏa” ở kiểm chiều dài có nghĩa lấy kết quả của hai phép so `>= 1` và `<= 1000`, AND chúng rồi Branch. Không đảo thành cách kiểm lỏng có thể cho qua dữ liệu lạ. Bộ đề chỉ nhập số hữu hạn đã biết; việc tiếp nhận giá trị từ file hoặc mạng không thuộc fixture.

Các nhánh từ chối không chép nửa cấu hình. Thẻ chưa ready vẫn có thể sửa đầu vào rồi gọi Initialize lại. Khi đã ready, function từ chối lần gọi lặp để không âm thầm reset CurrentCount.

Không cần kiểm LinkedCard trong Initialize vì liên kết chưa là phần bắt buộc của luật đếm. Dữ liệu cấu hình `LinkedCard` được giải quyết ở luồng riêng, không dereference khi nó có thể None.

### 7.2. TryAdd: đầu vào Integer, một chỗ ghi số lượng

Tạo function impure:

```text
Input:
  Delta : Integer

Outputs:
  bAccepted    : Boolean
  Result       : Name
  NewCount     : Integer
```

Mọi return đều xuất `NewCount = CurrentCount` tại thời điểm trả. Không trả giá trị default `0` trên nhánh lỗi khi count thực tế đang là `3`.

```text
TryAdd(Delta)
  bAccepted = false
  NewCount = CurrentCount

  nếu chưa bReady: trả NotReady
  nếu không bEffectiveAllowRequests: trả Closed
  nếu Delta < 1 hoặc Delta > 20: trả InvalidDelta

  local Room = EffectiveCapacity - CurrentCount
  nếu Delta > Room: trả NoRoom

  CurrentCount = CurrentCount + Delta
  MutationCount = MutationCount + 1
  LastResult = Accepted
  gọi RefreshLabel
  bAccepted = true
  Result = Accepted
  NewCount = CurrentCount
  return
```

Mỗi nhánh trả cũng đặt LastResult đúng mã. Không có nhánh “nhận một phần”. Nếu còn 1 ô mà yêu cầu 2, toàn bộ yêu cầu bị từ chối. Hợp đồng ấy làm các bảng kỳ vọng rõ ràng.

Phép tính `Room` chỉ chạy sau ready. Mẫu số EffectiveCapacity chỉ được dùng cho tỉ lệ khi ready. Không dựa vào short-circuit của một biểu thức Boolean để che một phép chia không hợp lệ.

### 7.3. GetSnapshot: một phép đọc không sửa luật

Tạo function impure để dễ chụp một mốc qua exec khi thực hành, không input, output:

```text
Ready, EffectiveKey, EffectiveTitle,
CurrentCount, EffectiveCapacity, MutationCount,
FillRatio, FilledLengthCm, LinkedValid, LinkedKey,
LastResult
```

Các output có kiểu tương ứng với bảng schema. `LinkedKey` là Name, không phải Text.

Khi chưa ready, xuất Ready false, Ratio `0.0` và Length `0.0` như sentinel được ghi rõ trong contract, không chia cho EffectiveCapacity = 0. Người đọc phải dùng Ready để biết số 0 đó **không phải** phần lấp đã được nghiệm thu.

Khi ready:

1. Chụp CurrentCount và EffectiveCapacity vào hai local Integer.
2. Chuyển cả hai local sang kiểu số thực trước node chia.
3. Tính FillRatio.
4. Tính FilledLengthCm bằng EffectiveReferenceLengthCm nhân FillRatio.
5. Xuất các output còn lại.
6. Chỉ kiểm reference bằng `Is Valid`; nếu không hợp lệ thì LinkedValid false và LinkedKey None.
7. Nếu ref hợp lệ, gọi một getter nhỏ `GetEffectiveKey` trên đúng EffectiveLinkedCard; getter trả Key cùng Ready của thẻ đích. Nếu đích chưa ready, LinkedValid trong snapshot liên kết coi là false và LinkedKey None theo contract của bài.

`GetEffectiveKey` chỉ đọc chính nó và không truy tiếp liên kết của đích. Vì vậy hai thẻ liên kết vòng cũng không làm snapshot gọi đệ quy.

Một snapshot là ảnh của mốc bạn gọi, không phải cấu trúc tự cập nhật khi một biến khác thay đổi. Dù function được đánh impure để chụp mốc qua exec, nó vẫn phải giữ hợp đồng không ghi dữ liệu luật.

### 7.4. RefreshLabel: dữ liệu đi ra phần nhìn

Tạo function nội bộ, không gọi TryAdd:

1. Nếu chưa ready, `Set Text` trên CardLabel thành `Chưa khởi tạo`, rồi return.
2. Nối `EffectiveLabelLocalTransform` vào `Set Relative Transform`, Target là **CardLabel**, Sweep false. Đây là transform của Component so với root, không phải SetActorTransform.
3. Dùng Format Text với tiêu đề, số lượng và capacity.
4. Gọi Set Text trên CardLabel.
5. Không đổi CurrentCount, Capacity hoặc MutationCount.

Function có thể được gọi lại hai lần mà không cộng thêm ô. CardSchema không dựa vào số lần render hoặc số lần refresh để ghi luật.

Tài liệu API hiện hành [Set Text](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText) và [Set Relative Transform](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetRelativeTransform) được hiển thị ở phiên bản mới hơn mốc 5.6 khi tra cứu. Kiểm Target/kiểu pin trong engine của bạn; không suy rằng ảnh API hiện hành là bằng chứng đã thực thi ở 5.6.

### 7.5. TryLinkCard: reference cần hợp đồng riêng

Tạo function impure với input `Candidate: BP_SchemaCard Object Reference`, outputs `bSuccess: Boolean`, `Result: Name`.

Quy tắc:

- Self chưa ready: từ chối `NotReady`.
- Candidate không valid: từ chối `InvalidReference`.
- Candidate là Self: từ chối `SelfReference`.
- Gọi GetEffectiveKey của Candidate; nếu đích chưa ready: từ chối `TargetNotReady`.
- Khi đạt, đặt EffectiveLinkedCard = Candidate và trả `Linked`.
- Mọi nhánh từ chối giữ nguyên liên kết hiệu lực đang có.
- Lệnh liên kết không sửa count hoặc MutationCount.

Lúc init xong, bộ điều khiển có thể truyền giá trị cấu hình LinkedCard vào function này. Sau đó nó truyền Candidate runtime mới để đổi liên kết, không cần mở CurrentCount cho graph ngoài ghi.

`Is Valid` là điều kiện dùng reference tại mốc gọi, không phải chứng nhận “thẻ này được phép thao tác” hoặc “thẻ đích đã sẵn sàng”. Các kiểm tra nghiệp vụ vẫn tách riêng. Không giữ kết quả valid từ đầu phiên để dùng mãi về sau.

### 7.6. Sơ đồ đi từ schema tới bằng chứng

```mermaid
flowchart TD
    A[Chốt nghĩa và kiểu biến] --> B[Compile và nhập class defaults]
    B --> C[Đặt instance và ghi override]
    C --> D[Kiểm cấu hình qua InitializeCard]
    D --> E{Đầu vào hợp lệ}
    E -->|Không| F[Giữ chưa ready và ghi mã từ chối]
    E -->|Có| G[Chép cấu hình hiệu lực một lần]
    G --> H[Khởi tạo count và refresh nhãn]
    H --> I[Gửi TryAdd với Integer]
    I --> J{Hợp đồng cho phép}
    J -->|Không| K[Giữ count và trả nguyên trạng]
    J -->|Có| L[Cập nhật count tại một nơi]
    K --> M[Chụp snapshot đúng instance]
    L --> M
    M --> N[Đối chiếu tỉ lệ số thực và liên kết]
    N --> O[Ghi expected khác observed]
```

Sơ đồ không có nhánh “Compile thành công → mặc nhiên đúng dữ liệu”. Bằng chứng sau mỗi lớp mới nối được lời khai báo với hành vi.

## 8. Lắp hai instance và một bộ điều khiển thử

### 8.1. Mốc A và B trước khi Play

Trong Level riêng, đặt hai instance của đúng BP_SchemaCard. Root không parent, Rotation `(0,0,0)`, Scale `(1,1,1)`.

| Trường | Card_A | Card_B |
|---|---|---|
| Actor Location | `(0,0,0)` | `(400,0,0)` |
| CardKey | `CS_A` | `CS_B` |
| DisplayTitle | `Bộ sưu tập lá` | `Bộ sưu tập đá` |
| Capacity | `5` | `8` |
| InitialCount | `1` | `2` |
| bAllowRequests | `true` | `false` |
| ReferenceLengthCm | `200.0` | `160.0` |
| LabelLocalTransform | L `(0,0,140)`, R `(0,0,0)`, S `(1,1,1)` | L `(0,0,160)`, R `(0,0,0)`, S `(1,1,1)` |
| LinkedCard cấu hình | tham chiếu Card_B | `None` |

Chọn từng Actor, đọc đúng tên và Details, rồi chụp bảng. Không sửa class defaults để B đạt Capacity 8.

Theo giả định root/world đơn giản của bài, vị trí world của CardLabel là A `(0,0,140)` và B `(400,0,160)` khi RefreshLabel đã áp dụng transform. Phép cộng này không dùng cho parent xoay, nonuniform scale hoặc absolute transform. Đó là điều kiện fixture, không phải công thức chung của mọi cây Component.

### 8.2. Không tự gọi init trong BeginPlay của từng thẻ

Để thứ tự thử không phụ thuộc hai BeginPlay của A/B, BP_SchemaCard không tự Initialize trong BeginPlay. Level Blueprint làm bộ điều khiển độc lập.

Trong Level Blueprint:

1. Tạo reference tới Card_A và Card_B bằng cách chọn đúng Actor rồi tạo reference trong Level Blueprint.
2. Dùng Event BeginPlay → Sequence với các nhánh **đồng bộ** hoặc nối exec thành một dãy trực tiếp.
3. Gọi InitializeCard(A), kiểm bSuccess.
4. Gọi InitializeCard(B), kiểm bSuccess.
5. Nếu một init lỗi, Print String mã và không chạy chuỗi TryAdd của lượt chính.
6. Khi cả hai đạt, gọi A.TryLinkCard với input lấy từ A.LinkedCard cấu hình.
7. Chạy các lời gọi của đúng một case.
8. Chụp snapshot ngay sau mỗi lệnh và in một dòng gắn tên case, bước và key.

Không Delay, không timer, không dựa vào event input chạy ngầm. Thứ tự chính là đường exec trong bộ điều khiển. Nếu đổi sang UI, mạng hoặc async, phải thiết kế mốc readiness khác chứ không giữ nguyên lời chứng minh này.

### 8.3. Chọn case để tránh cộng dồn

Tạo biến `CaseId: Integer` trong Level Blueprint, default `1`. Dùng Switch on Int ở đầu đoạn thử sau init. Chỉ nối các case dưới đây. Nhánh Default chỉ ghi `UnsupportedCase` rồi dừng, không chạy lượt chính.

Các case phải bắt đầu bằng phiên PIE mới từ cấu hình Level đã ghi. Case 1 có các bước liên tiếp rõ ràng trong chính nó. Không lấy count cuối Case 1 làm đầu vào Case 2.

Level Blueprint phù hợp cho bộ thử một Level ở đây; không phải cách ép logic dùng lại của thẻ vào mọi màn chơi. Class giữ luật, Level chỉ điều khiển bằng chứng.

## 9. Các lượt kiểm tra độc lập và kết quả mong đợi

### 9.1. CS-R1: kiểu số và đường từ chối

Dùng cấu hình A/B ở bảng trên. Sau init và liên kết:

| Bước | Lệnh | Kết quả | A Count | A MutationCount | A Ratio | A Length cm |
|---|---|---|---:|---:|---:|---:|
| 0 | Init và snapshot | Initialized | 1 | 0 | 0.2 | 40 |
| 1 | A.TryAdd(2) | Accepted | 3 | 1 | 0.6 | 120 |
| 2 | A.TryAdd(3) | NoRoom | 3 | 1 | 0.6 | 120 |
| 3 | A.TryAdd(0) | InvalidDelta | 3 | 1 | 0.6 | 120 |
| 4 | A.TryAdd(2) | Accepted | 5 | 2 | 1.0 | 200 |
| 5 | A.TryAdd(1) | NoRoom | 5 | 2 | 1.0 | 200 |

B là đối chứng:

- B luôn giữ Count `2`, MutationCount `0`, Ratio `0.25`, Length `40 cm` trong các bước A.
- Thử thêm `B.TryAdd(1)` trả `Closed`, vẫn giữ các số ấy.
- Cờ false không tự biến count thành 0.
- A.GetSnapshot cho LinkedValid true và LinkedKey `CS_B` khi B còn ready và valid.

Một phép kiểm mạnh phải xem cả giá trị trả lẫn state sau lệnh. Nếu NoRoom trả NewCount 0 nhưng snapshot A vẫn 3, API trả sai dù biến nội bộ chưa hỏng.

### 9.2. CS-R2: cấu hình sai không được thành dữ liệu hiệu lực

Trước phiên mới, trên A đổi Capacity thành `0`; giữ B đúng. Các bước:

1. Gọi A.InitializeCard → false/InvalidCapacity.
2. Snapshot A → Ready false; không chia cho 0, ratio và length sentinel bằng 0.
3. Gọi A.TryAdd(1) → NotReady; CurrentCount và MutationCount vẫn 0.
4. Bộ thử không gọi liên kết hoặc thực hiện thao tác hiển thị như một thẻ đã sẵn sàng.
5. B.InitializeCard vẫn có thể đạt trong ca kiểm riêng để chứng minh lỗi thuộc A, nhưng không tiếp tục CS-R1 từ ca lỗi này.

Dừng PIE, phục hồi Capacity A = 5 và đọc lại trước lượt khác. Không “sửa” bằng cách đổi phép chia để trả 0 cho mọi trường hợp mà bỏ mất Ready.

### 9.3. CS-R3: đọc default và override sau lưu

Đóng PIE. Xác nhận class Capacity = 5, InitialCount = 1 rồi đặt instance C mới từ đúng class. C phải bắt đầu 5/1; gán Key CS_C và tiêu đề riêng. B vẫn có override 8/2.

Sửa riêng C.Capacity thành 6, lưu đúng Blueprint nếu sửa class và đúng Level nếu sửa instance; dừng khi Save lỗi. Mở lại Level an toàn, đọc C = 6 và B = 8. Trong PIE mới, Initialize C phải cho EffectiveCapacity 6.

Đây là kiểm nguồn và dữ liệu Editor đã lưu, không là SaveGame hoặc lời hứa về mọi thao tác đổi class default. Chỉ dọn C nếu đó là instance thực hành do bạn tạo.

### 9.4. CS-R4: latching là luật của graph

Bắt đầu phiên mới chuẩn A. Sau Initialize:

1. Snapshot A: EffectiveCapacity 5, CurrentCount 1.
2. Dùng **graph chẩn đoán riêng** trong chính A, chỉ cho case này, Set đầu vào Capacity = 9. Không Set EffectiveCapacity.
3. Snapshot A: cấu hình Capacity đầu vào là 9 nếu xuất thêm ở trace; EffectiveCapacity vẫn 5.
4. A.TryAdd(5) → NoRoom vì Room hiện bằng 4.
5. Gọi InitializeCard lần hai → AlreadyInitialized, count vẫn 1.
6. Kết thúc phiên, không giữ graph chẩn đoán ở đường sản phẩm chính.

Lượt thử chỉ minh họa việc graph có thể ghi một cấu hình public sau init nhưng luật hiệu lực đã chép một lần. Nó **không** chứng minh mọi field sẽ tự bị đóng băng. Nếu coder khác nối trực tiếp Capacity vào TryAdd, test này sẽ phát hiện vì yêu cầu 5 có thể bị nhận theo 9.

### 9.5. CS-R5: Expose on Spawn khác Set muộn

Để có một phép so tập trung, bộ điều khiển dùng class **cố định BP_SchemaCard** trên Spawn Actor from Class. Các pin Expose on Spawn cần hiện sau khi Compile class và refresh node nếu phù hợp.

Chọn một vị trí trống `(800,0,0)`. Fixture không có collision nên không dùng ca này để đánh giá spawn policy. Nối đầy đủ:

| Pin khởi tạo | Giá trị |
|---|---|
| CardKey | `CS_Spawn` |
| DisplayTitle | `Thẻ tạo trong phiên` |
| Capacity | `7` |
| InitialCount | `3` |
| bAllowRequests | `true` |
| ReferenceLengthCm | `210.0` |
| LabelLocalTransform | L `(0,0,180)`, R `0`, S `1` |

Sau return:

1. Is Valid Return Value; không valid thì ghi SpawnFailed và dừng, không gọi function.
2. Gọi InitializeCard trực tiếp trên return value, không tìm bằng Actor label.
3. Snapshot đích: Capacity hiệu lực 7, Count 3, Ratio khoảng `0.428571`, Length `90 cm`.
4. Gọi TryAdd(4): Accepted, Count 7, MutationCount 1, Ratio 1, Length 210.
5. Gọi TryAdd(1): NoRoom, count/mutation không đổi.

Pin Expose on Spawn cung cấp đầu vào lúc tạo. Trong fixture, chỉ Initialize sau Return mới chép trạng thái luật. Bài **không** cần suy từ điểm này rằng mọi callback hay mọi geometry đã được kiểm chứng theo những pin đó trước đó.

Nhánh so sánh Set muộn phải là **phiên độc lập**: spawn bằng defaults, Initialize rồi mới Set Capacity = 7 qua graph chẩn đoán. Nó vẫn có EffectiveCapacity = 5. Điểm khác là mốc chép, không phải việc “Set node không có tác dụng”.

Một Class Reference nói bạn định tạo loại nào; Return Value là Object Reference tới instance vừa có. Đừng thay biến để giữ đối tượng vừa tạo bằng một biến Class Reference rồi nghĩ nó sẽ nhớ count của Actor đó.

### 9.6. CS-R6: reference không phải bản sao trạng thái

Phiên chuẩn, A đã link B:

1. Snapshot A ghi LinkedKey CS_B, Count của A = 1.
2. Trên B gọi function chẩn đoán đọc snapshot, không thay biến count qua A.
3. Thử A.TryLinkCard(None) → InvalidReference; link hiệu lực tới B được giữ.
4. Thử A.TryLinkCard(A) → SelfReference; link B vẫn giữ.
5. Tạo C trong phiên bằng nhánh spawn nhưng **chưa Initialize**. A.TryLinkCard(C) → TargetNotReady; link B vẫn giữ.
6. Initialize C đúng, A.TryLinkCard(C) → Linked, LinkedKey thành mã C.
7. Snapshot của A vẫn Count 1/5, MutationCount 0.

Việc ref chuyển từ B sang C không tự chép count C vào A. Reference là đường tới object, không phải một member Integer được sao chép.

Không cần Destroy object để chứng minh ý này. Nếu quan sát thấy ref invalid ở thời điểm gọi, giữ nhánh từ chối. Không force garbage collection hoặc dùng giữ reference để suy một Actor chắc chắn còn hoạt động.

## 10. Đọc lại kiểu, pin và giá trị mà không nhầm mốc

### 10.1. Bốn nơi kiểm khác nhau

| Câu hỏi | Nơi đọc | Bằng chứng cần giữ |
|---|---|---|
| Biến được khai báo loại gì | My Blueprint và Details của biến | Tên class, tên field, kiểu đầy đủ |
| Giá trị nền class là gì | Class Defaults sau Compile | Field và default đã chốt |
| A/B được cấu hình gì | Level Editor Details của đúng instance | Actor identity và override cụ thể |
| Runtime dùng gì | Debug Object + snapshot sau lệnh | Case, bước, instance runtime, output |
| Đã giữ dữ liệu sau lưu chưa | Mở lại nội dung đã lưu | Trạng thái trước/sau và lỗi Save nếu có |

Nếu CurrentCount trên watch hiện 0 nhưng nhãn hiển thị 3, chưa có cơ sở kết luận biến “không cập nhật”. Bạn có thể đang debug B, một instance khác hoặc pin chưa chạy ở mốc đó.

### 10.2. Chọn đúng Debug Object

Theo [Blueprint Debugging Example](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6), việc quan sát gắn với instance đang debug. Ở CS-R1:

1. Chọn runtime A trong danh sách Debug Object.
2. Đặt breakpoint ở function TryAdd sau nhánh kiểm Room, hoặc ở Set CurrentCount.
3. Gửi một yêu cầu duy nhất từ bộ điều khiển.
4. Đọc Delta, Room và giá trị trước Set.
5. Step tới sau Set rồi lấy snapshot mới.
6. Ghi từng mốc, không gộp ảnh pin trước và sau thành một trạng thái duy nhất.

Watch của pin là dữ liệu tại lần node tương ứng đã được đánh giá; một pin chưa thực thi không phải bằng chứng biến bằng 0. Tắt hoặc gỡ breakpoint của fixture khi xong, để không tưởng game bị treo ở lượt kế tiếp.

### 10.3. Kiểu đầy đủ và phạm vi bằng chứng

Đọc tooltip của conversion và kiểu Object/Class, không dựa riêng vào màu dây. Không đổi typed reference thành Object chỉ để bỏ qua lỗi pin.

Watch đúng chỉ chứng minh mốc runtime, không chứng minh dữ liệu đã lưu. Print String là kênh chẩn đoán; màn hình có thể thay dòng theo Key hoặc hết thời gian dù model vẫn giữ dữ liệu. Không đếm số dòng đang nhìn thấy thay MutationCount.

## 11. Nghiệm thu và lý do thiết kế

### 11.1. Phiếu sản phẩm

Bàn giao đường dẫn class/Level thật, schema và quyền ghi, bảng class defaults/A/B/C override, năm graph chính, expected/observed từng case, engine version và bằng chứng đúng instance. Giữ mã lỗi/blocker, không sửa kỳ vọng để hợp kết quả.

Ví dụ manifest **tham chiếu chưa chạy**:

```json
{
  "fixture": "CardSchema",
  "engineBaseline": "5.6",
  "blueprint": "/Game/CardSchemaLab/Blueprints/BP_SchemaCard",
  "level": "/Game/CardSchemaLab/Maps/L_CardSchemaLab",
  "declaredScope": {
    "singlePlayer": true,
    "tick": false,
    "replication": false,
    "saveGame": false
  },
  "expectedR1": {
    "A": {
      "effectiveCapacity": 5,
      "finalCount": 5,
      "mutations": 2,
      "fillRatio": 1.0,
      "filledLengthCm": 200.0
    },
    "B": {
      "effectiveCapacity": 8,
      "finalCount": 2,
      "mutations": 0,
      "fillRatio": 0.25,
      "filledLengthCm": 40.0
    }
  },
  "expectedSpawn": {
    "effectiveCapacity": 7,
    "initialCount": 3,
    "initialFilledLengthCm": 90.0,
    "finalCount": 7,
    "mutations": 1
  },
  "expectedArtifacts": {
    "memberSchema": "Card|Config, Card|Runtime, local Room và hợp đồng output",
    "graphs": ["InitializeCard", "TryAdd", "GetSnapshot", "GetEffectiveKey", "RefreshLabel", "TryLinkCard"],
    "placedInstances": ["Card_A: CS_A", "Card_B: CS_B"],
    "savedOverrideCheck": "CS-R3: C.Capacity 6 và B.Capacity 8 sau mở lại Level"
  },
  "independentRunStatus": {
    "CS-R1": "NOT RUN",
    "CS-R2": "NOT RUN",
    "CS-R3": "NOT RUN",
    "CS-R4": "NOT RUN",
    "CS-R5": "NOT RUN",
    "CS-R6": "NOT RUN"
  },
  "observedR1": null,
  "observedSpawn": null,
  "observedArtifacts": null,
  "executionStatus": "NOT RUN",
  "packagedVerification": "OUT OF SCOPE"
}
```

Tên asset/package là mục tiêu dự kiến. Thay bằng đường dẫn thật nếu bạn dùng vùng khác, nhưng giữ cùng ranh giới fixture và ghi thay đổi. Null ở observed là chưa có dữ liệu, không phải kết quả “thẻ không tồn tại”.

### 11.2. Tiêu chí chấp nhận

| Mã | Điều cần chứng minh | Kết quả đủ để đánh đạt |
|---|---|---|
| CS-01 | Schema đúng nghĩa và kiểu | Capacity/Count là Integer; ratio chia thực; Title là Text; Key là Name |
| CS-02 | Địa chỉ cấu hình rõ | Class default Capacity 5, A = 5, B override = 8 có ảnh đúng instance |
| CS-03 | Validation có điểm dừng | Capacity 0 bị từ chối, Ready false, không chia cho 0 |
| CS-04 | API không nhận một phần | Delta 3 khi A còn 2 ô bị NoRoom, count/mutations không đổi |
| CS-05 | Phạm vi instance độc lập | Lệnh lên A không sửa B |
| CS-06 | Tỉ lệ đúng đơn vị | A 3/5 cho 0.6 và 120 cm, không phải 0 hoặc 60 |
| CS-07 | Mốc khởi tạo rõ | Sửa Capacity đầu vào sau init không đổi EffectiveCapacity của ca latching |
| CS-08 | Spawn đúng đầu vào | Return valid, Initialize nhận 7/3, length 90 cm trước yêu cầu |
| CS-09 | Reference không bị hiểu nhầm | Link không hợp lệ không xóa link cũ; link mới không chép count |
| CS-10 | Presentation không ghi luật | Refresh hai lần không tăng MutationCount |
| CS-11 | Lưu Editor được xác minh | Mở lại Level giữ C.Capacity 6 và B.Capacity 8 |
| CS-12 | Kết luận đúng phạm vi | Không tuyên bố replication, SaveGame hoặc đóng gói đã đạt |

Nếu class không Compile, Save lỗi hoặc kiểu pin thực tế khác mô tả, đánh BLOCKED ở tiêu chí liên quan và ghi điều kiện. Không chạy tiếp bằng một cast hay conversion bất kỳ để làm mất lỗi chưa giải thích.

### 11.3. Lý do thiết kế và giới hạn

1. **Một class, hai instance:** graph giống nhau để khác biệt cấu hình không bị lẫn với khác biệt thuật toán. B là đối chứng khi sửa A.
2. **Chép đầu vào sang cấu hình hiệu lực:** có mốc nhận dữ liệu rõ; CS-R4 phát hiện việc đọc nhầm public field sau init. Đây là thiết kế graph, không phải cơ chế đóng băng tự động.
3. **Count nguyên, ratio thực:** luật đếm chính xác trong miền thử; conversion nằm trước phép chia và sai số chỉ dùng ở output trình bày.
4. **Key khác Title:** đổi câu hiển thị không đổi danh tính. Chưa triển khai dịch, save hay mạng.
5. **Link được thử riêng:** không tìm Actor đầu tiên để che lỗi None; validation không hợp lệ phải giữ link cũ.

Không Tick hoặc SaveGame để giới hạn nguồn thay đổi. Thêm thời gian, mạng hay lưu tiến trình cần hợp đồng và bài kiểm khác, không tự kế thừa lời chứng minh của fixture.

### 11.4. Cổng bàn giao gắn với đúng lượt thử

Dùng bảng này để nối từng tiêu chí ở trên với trạng thái nguồn và mốc đọc thực tế, không gộp các CS-R vào một phiên dài. Người thử điền observed, trạng thái và tham chiếu ảnh/trace của mình; kết quả dự đoán không tự tạo một dòng PASS.

| Cổng và tiêu chí | Given — đầu vào của lượt riêng | When — thao tác cần giữ dấu vết | Then — expected và điều kiện dừng |
|---|---|---|---|
| CS-G0 / CS-01–02 | Class/Level thực hành đúng đường dẫn, chưa PIE | Đối chiếu schema, Compile và đọc A/B theo identity | Kiểu, default 5 và override B = 8 khớp bảng; thiếu pin hoặc Compile lỗi thì BLOCKED, chưa chạy chuỗi lệnh |
| CS-G1 / CS-04–06,10 | CS-R1 từ baseline A 5/1, B 8/2, cả hai ready | Chụp sau từng TryAdd; gọi thêm hai lần RefreshLabel ở cùng mốc | A kết thúc 5/2 mutations, B giữ 2/0; NoRoom không nhận một phần; ở A 3/5 có ratio 0.6/length 120; refresh không đổi count/mutations |
| CS-G2 / CS-03 | CS-R2 có A.Capacity 0, B không đổi | Initialize A rồi thử TryAdd(1) và snapshot | InvalidCapacity rồi NotReady, Ready false, count/mutations 0; ratio 0 là sentinel chưa init, không phải một thẻ rỗng đã đạt |
| CS-G3 / CS-11 | CS-R3 có C mới từ default, sau đó riêng C.Capacity 6 | Lưu đúng nội dung rồi mở lại và init C trong phiên mới | C giữ 6, B giữ 8 và C.EffectiveCapacity 6; Save lỗi thì dừng, giữ lỗi thay vì chốt “đã lưu” |
| CS-G4 / CS-07 | CS-R4: A đã init 5/1, chưa TryAdd | Set đầu vào Capacity 9 ở graph chẩn đoán, gọi TryAdd(5), rồi init lại | NoRoom, AlreadyInitialized, EffectiveCapacity 5/count 1; Set có tác dụng ở đầu vào nhưng không tự đổi bản đã nhận |
| CS-G5 / CS-08 | CS-R5: Return Value hợp lệ và các pin 7/3/210 đúng kiểu | Initialize trực tiếp return, snapshot rồi TryAdd(4), TryAdd(1) | Đầu lượt length 90 cm; sau đó Accepted → NoRoom, count 7/mutations 1; return invalid thì BLOCKED SpawnFailed, không gọi tiếp |
| CS-G6 / CS-09,12 | CS-R6: A link B ready, C valid nhưng chưa init | Thử None/Self/C chưa ready, sau đó init C đúng và link lại | Các từ chối giữ B; chỉ lần Linked thành công đổi key đích, A vẫn 1/0 mutations; ref không chép count và không chứng minh save/replication |

Với mọi cổng, chỉ ghi PASS khi observed cùng identity, case và mốc đáp ứng expected. Dữ liệu thực tế khác dự đoán là FAIL cần khoanh vùng; chưa thể Compile, tạo đúng pin, Save hoặc lấy bằng chứng là BLOCKED; chưa thực hiện giữ NOT RUN. Giữ đường chẩn đoán Set muộn riêng, dừng nó sau phép so và phục hồi đầu vào trước lượt khác; không đổi dữ liệu mong đợi để che lỗi.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân cần kiểm | Hệ quả nếu bỏ qua | Cách sửa và phép xác nhận |
|---|---|---|---|
| Default mới không xuất hiện | Chưa Compile hoặc đang nhìn Details của instance | Nhập ở sai mốc, tưởng giá trị bị mất | Compile, ghi class đang mở, rồi đọc lại Class Defaults |
| Sửa B nhưng A đổi | Đang sửa class hoặc chọn nhiều Actor | Hai thẻ mất cấu hình độc lập | Undo trong vùng thử, chọn đúng B, đọc identity và ảnh A đối chứng |
| Ratio bằng 0 khi count 3/5 | Node chia đang là Integer | Nhãn phần lấp sai dù count đúng | Chuyển toán hạng trước phép chia, kiểm output Real và đối chiếu 0.6 |
| Ratio thành 60 | Nhầm 0–1 với 0–100 | Chiều dài nhân tiếp bị lớn gấp 100 | Chốt tên FillRatio, chỉ nhân 100 tại đầu ra phần trăm nếu cần |
| Capacity 0 gây lỗi | Phép chia chạy trước kiểm Ready | Snapshot lỗi che nguyên nhân cấu hình | Tách nhánh chưa ready, không tính ratio khi mẫu số chưa hợp lệ |
| NoRoom trả NewCount 0 | Output nhánh lỗi chưa nối | Caller hiển thị count khác model | Nối NewCount = CurrentCount trên mọi return, test ở count 3 |
| Nhấn thử hai lần làm mất số lượng cũ | Initialize bị gọi lại và reset | Lượt mới ghi đè trạng thái đã chơi | Guard bReady, trả AlreadyInitialized, test init lần hai |
| Sửa Capacity sau init đổi cả luật | TryAdd đọc Capacity đầu vào | Cơ chế latching chỉ tồn tại trong tài liệu | Dùng EffectiveCapacity đúng chỗ, chạy CS-R4 |
| Đổi tiêu đề làm lệch mã | Lấy DisplayTitle chuyển thành Name | Nội dung ngôn ngữ trở thành khóa nghiệp vụ | Dùng CardKey độc lập, đổi Title và so Key |
| Hai ID khác hoa/thường bị coi trùng | Dùng Name nhưng đòi phân biệt case | Danh mục có collision khó nhận | Đổi quy tắc ID hoặc chọn kiểu phù hợp, không gán ý nghĩa chưa có |
| Có reference nhưng gọi lỗi | Không kiểm validity hoặc Target chưa ready | Graph đi vào object không dùng được | Is Valid tại mốc gọi, rồi kiểm readiness của Candidate |
| Chọn class mà mong thấy count | Class Reference thay Object Reference | Không có instance runtime để đọc trạng thái | Dùng Return Value hoặc placed actor ref và xác nhận danh tính |
| Link None làm mất link đang có | Setter gán trước validation | Thử thất bại vẫn đổi trạng thái | Validate trước commit; CS-R6 phải giữ B sau yêu cầu lỗi |
| Nhãn đúng nhưng count ở watch sai | Debug nhầm runtime instance hoặc mốc pin | Sửa thuật toán vốn đúng | Chọn Debug Object A, chụp snapshot cùng bước |
| Watch chưa có dữ liệu bị hiểu là 0 | Pin chưa được thực thi | Kết luận sai về default | Cho đúng path chạy, ghi mốc rồi đọc output |
| Đặt SaveGame rồi mong tự khôi phục | Không có luồng lưu/đọc tiến trình | Mất trạng thái giữa phiên nhưng tưởng đã có save | Ghi ngoài phạm vi; chỉ báo SaveGame sau khi có cơ chế và test riêng |
| RefreshLabel cộng thêm ô | UI gọi lại TryAdd | Refresh hoặc mở UI biến thành lệnh gameplay | Một chiều model → view; gọi refresh hai lần, mutations giữ nguyên |
| Dời cả Actor để sửa offset nhãn | Nhầm Transform instance với Component local | Thay vị trí nguồn thay vì vị trí chữ | Set Relative Transform đúng CardLabel và kiểm root không đổi |

Một cách sửa chỉ được công nhận sau khi chính phép thử tái hiện được lỗi đã chạy lại. “Đổi node khác và chữ trông ổn” không đủ cho lỗi kiểu số hoặc nhầm instance.

## 13. Bài thực hành

Các đề sau có đủ dữ kiện riêng. Làm trước rồi mới mở phần gợi ý; không cần chạy CS-R1 để suy đáp án.

### Bài 1. Thiết kế một schema nhỏ

Một kệ có mã `SHELF_P`, tiêu đề `Góc lá`, tối đa 12 ô, đang dùng 4 ô, cổng nhận lệnh đóng và nhãn cao 150 cm so với root. Kệ cần giữ reference tới một BP_SchemaCard đã đặt trong Level. Chọn kiểu cho từng dữ liệu, ghi cái nào là cấu hình, trạng thái hoặc reference. Vì sao không dùng String cho mọi trường?

### Bài 2. Tỉ lệ và thứ tự conversion

Card X ready với Capacity hiệu lực 8, CurrentCount 3, ReferenceLengthCm 240. Hai graph:

- G1: Integer divide `3 / 8` rồi chuyển sang Float, nhân 240.
- G2: đổi hai toán hạng sang Real, chia, nhân 240.

Tính ratio và length của mỗi graph. Ghi vì sao conversion cuối G1 không giải quyết lỗi. Dùng dung sai nào của fixture để đối chiếu G2?

### Bài 3. Đường từ chối có giữ đúng state?

Card D ready, cổng mở, Capacity 6, CurrentCount 2, MutationCount 0. Gọi liên tiếp TryAdd với Delta `3, 2, -1, 1`. Hợp đồng nhận toàn bộ hoặc từ chối toàn bộ; đầu vào chỉ nhận 1..20. Lập kết quả, NewCount và MutationCount sau từng lời gọi.

### Bài 4. Truy nguồn một giá trị

Class default Capacity 5. Instance E đã cấu hình Capacity 9 và InitialCount 2 trước init. Initialize thành công, rồi graph chẩn đoán Set đầu vào Capacity 12 và gọi Initialize lần hai. TryAdd(8) được gửi sau đó.

Ghi EffectiveCapacity, kết quả init lần hai và kết quả TryAdd. Một ảnh Class Defaults = 5 có đủ để kết luận snapshot EffectiveCapacity = 9 sai không?

### Bài 5. Reference và class

A ready đang link B ready. A.Count 1; B.Count 4. C là một instance valid nhưng chưa ready. Có thêm biến `CardType` là Class Reference BP_SchemaCard.

Đánh giá bốn yêu cầu độc lập từ trạng thái A link B: TryLinkCard(None), TryLinkCard(A), TryLinkCard(C), và dùng CardType thay Candidate object. Trường hợp nào bị từ chối theo luật, trường hợp nào sai loại dữ liệu ở graph? A.Count có đổi thành 4 vì A giữ reference B không?

### Bài 6. Chọn bằng chứng thay vì chọn kết luận

Một báo cáo ghi:

- Blueprint Compile không lỗi.
- A hiển thị “3 / 5” trong PIE.
- Watch CurrentCount đang là 0 nhưng không ghi Debug Object.
- Người thử bấm Save All rồi khẳng định lần Play tiếp theo sẽ bắt đầu từ 3.
- Không có SaveGame class hoặc lệnh lưu slot.

Chỉ ra ít nhất bốn kết luận chưa có cơ sở. Viết lại một kết luận ngắn đúng với bằng chứng đang có và nêu hai phép kiểm tiếp theo phù hợp.

<details>
<summary>Gợi ý đối chiếu sáu bài thực hành</summary>

**Bài 1.** SHELF_P dùng Name theo quy ước ID không phân biệt case; tiêu đề dùng Text; Capacity và CurrentCount dùng Integer; cổng dùng Boolean. Offset có thể là Vector nếu chỉ cần vị trí, hoặc Transform như fixture nếu quản lý cả hướng/tỷ lệ. Reference tới một thẻ đang có là BP_SchemaCard Object Reference, không phải Class Reference. Capacity, title và offset là cấu hình; count là runtime state. String cho mọi thứ làm mất ràng buộc kiểu, cần parse số/boolean và dễ trộn văn bản hiển thị với danh tính.

**Bài 2.** G1 ratio 0, length 0 cm. G2 ratio 0.375, length 90 cm. Conversion sau chia chỉ đổi cách biểu diễn số nguyên 0, không tái hiện phần lẻ đã bỏ. So G2 trong dung sai ratio 0.0001 và length 0.01 cm. Các giá trị mong đợi này là phép tính từ đề, không phải kết quả đã đo engine.

**Bài 3.** Delta 3: Accepted, NewCount 5, mutations 1. Delta 2: NoRoom vì chỉ còn 1 ô; NewCount 5, mutations 1. Delta -1: InvalidDelta, vẫn 5/1. Delta 1: Accepted, count 6, mutations 2. Không có lần nhận 1 trong yêu cầu 2 và không trừ vì Delta âm.

**Bài 4.** EffectiveCapacity được nhận là 9. Gọi init lặp trả AlreadyInitialized, không reset count hoặc chép 12. Room hiện 7, nên Delta 8 bị NoRoom. Ảnh class default không nói về override của E hoặc mốc runtime đã chép. Muốn kết luận phải có Details E trước init và snapshot sau init.

**Bài 5.** None bị InvalidReference; Self bị SelfReference; C chưa ready bị TargetNotReady. Các thất bại giữ link B. CardType sai loại dữ liệu cho pin Candidate object, không phải một target đã tồn tại để gọi TryLinkCard. A.Count vẫn 1; ref tới B không tự sao chép Integer count của B. Nếu muốn hiển thị count đích, cần getter rõ và phân biệt nó với count của A.

**Bài 6.** Compile chưa chứng minh đúng miền dữ liệu; nhãn chưa chứng minh đúng model; watch thiếu identity chưa chứng minh A bằng 0; Save All không tự triển khai save tiến trình; PIE chưa chứng minh build đóng gói. Có thể viết: “Graph biên dịch và một nhãn trong PIE hiển thị 3/5; chưa xác minh model đúng instance hoặc khả năng khôi phục tiến trình.” Hai phép kiểm tiếp theo: chọn runtime A và chụp snapshot cùng mốc; dừng/mở phiên mới để xác nhận quy tắc init từ Level đã lưu, ghi rõ đây không phải SaveGame.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao Capacity và CurrentCount cùng là Integer nhưng không được dùng thay nhau?
2. Nếu một field có default đúng, có thể bỏ validation của Initialize không? Nêu một đầu vào fixture làm lộ lỗi.
3. Instance Editable, Expose on Spawn và biến runtime đã nhận có phải cùng một mốc hay không?
4. Vì sao Name phù hợp cho CardKey nhưng không được hứa rằng CardKey sẽ tự duy nhất?
5. Khi ref còn valid, vì sao vẫn phải kiểm readiness hoặc quyền gọi của tính năng?
6. Một getter trả FillRatio 0 có đủ phân biệt thẻ rỗng với thẻ chưa init không?
7. Tại sao nên lưu Room thành local thay vì một member public?
8. Muốn chứng minh nhãn không tự ghi luật, bạn sẽ dùng giá trị nào làm đối chứng?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Capacity là giới hạn cấu hình đã nhận, CurrentCount là trạng thái thay đổi. Đổi giới hạn không tự là một lượt thêm ô và số ô hiện tại không tự quyết định capacity. Tách hai field giữ được hợp đồng và đường validation.
2. Không. Instance hoặc pin spawn có thể đưa Capacity 0 dù default class là 5. Validation phải từ chối đầu vào ấy trước khi chép hiệu lực và trước phép chia.
3. Không. Instance Editable mở chỗ nhập cấu hình ở instance; Expose on Spawn cho đường truyền lúc tạo; trạng thái hiệu lực là kết quả graph nhận tại Initialize. Sửa một field sau mốc chép không tự đổi member hiệu lực trong thiết kế này.
4. Name biểu diễn mã và có so sánh không phân biệt case. Nó không tự quản lý danh mục ID; người dựng fixture vẫn phải gán và kiểm uniqueness theo quy ước. Card_A và card_a không là cách tạo hai mã phân biệt ở đây.
5. Valid chỉ nói object dùng được theo kiểm tra tại mốc đó. Nó chưa biết Initialize có đạt, cổng có đóng hay đối tượng có được chọn theo luật không. Những điều kiện ấy phải được kiểm riêng.
6. Không. Khi chưa ready, 0 là sentinel; khi ready và count 0, 0 là tỉ lệ có nghĩa. Output Ready và capacity hiệu lực làm rõ hai trường hợp.
7. Room là kết quả tính của một lượt gọi. Local giới hạn điểm sử dụng và tránh để graph khác đọc giá trị cũ như state. Nếu cần số ô trống ở mốc khác, tính lại từ snapshot tương ứng.
8. Chụp CurrentCount và MutationCount, gọi RefreshLabel hai lần rồi chụp lại. Cả hai phải giữ nguyên; chỉ đánh giá chữ đúng không phát hiện được UI âm thầm cộng rồi che lại.

</details>

## 15. Checklist nghiệm thu

- [ ] Ghi engine version thực tế và tách rõ expected suy luận với observed do mình chạy.
- [ ] Kiểm tên, kiểu đầy đủ, đơn vị và quyền ghi của từng field trong schema.
- [ ] Chốt Class Defaults trước khi đặt mốc A/B, Compile và kiểm trường còn lỗi.
- [ ] Đọc đúng Actor instance trước khi nhập override; giữ A/B làm đối chứng.
- [ ] Không mở CurrentCount hoặc MutationCount như cấu hình nhập tự do.
- [ ] Initialize kiểm miền hợp lệ trước commit, không chia khi chưa ready.
- [ ] TryAdd dùng Integer, không nhận một phần và trả NewCount đúng trên mọi nhánh.
- [ ] Hai toán hạng được chuyển trước phép chia thực; ratio và length đúng đơn vị.
- [ ] CardKey là Name riêng, DisplayTitle là Text, chẩn đoán String không điều khiển luật.
- [ ] RefreshLabel chỉ áp dụng transform/text, không gọi TryAdd.
- [ ] Object Reference trỏ đúng instance; Class Reference chỉ định loại; không đánh đồng hai thứ.
- [ ] LinkedCard được kiểm validity/readiness tại mốc gọi; thất bại không phá link đang có.
- [ ] Chạy từng CS-R từ baseline mới, không cộng dồn các case độc lập.
- [ ] Tắt graph chẩn đoán sửa cấu hình runtime khỏi đường sản phẩm khi hoàn tất phép thử.
- [ ] Kiểm Save Blueprint/Level bằng readback sau mở lại, không gọi đó là SaveGame.
- [ ] Gắn PASS, FAIL, BLOCKED hoặc NOT RUN với từng tiêu chí và bằng chứng cụ thể.

Một schema tốt giúp graph diễn đạt đúng câu hỏi trước khi graph làm được nhiều việc. Nếu người nhận nhìn vào một field mà biết nó nghĩa gì, ai ghi, mốc nào nhận giá trị và phép kiểm nào bảo vệ nó, bạn đã tạo được nền để tiếp tục học điều kiện, vòng lặp và cấu trúc dữ liệu mà không kéo theo những nhầm lẫn từ bước khai báo.

## Tài liệu tham khảo

- [Blueprint Variables — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6) — Kiểu biến, My Blueprint, Get/Set, Class Defaults và quyền Instance Editable/Expose on Spawn.
- [Blueprint Best Practices — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6) — Chọn member hay local, phạm vi Level Blueprint và logic dùng lại trong class.
- [Functions — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6) — Tạo input/output, cách gọi và phân biệt pure với impure cho các API của thẻ.
- [String Handling — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/string-handling-in-unreal-engine?application_version=5.6) — Đối chiếu FName, FText, FString và rủi ro mất nghĩa khi conversion.
- [Text Localization — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/text-localization-in-unreal-engine?application_version=5.6) — Vai trò của Text, lịch sử văn bản và Format Text cho câu hiển thị.
- [Blueprint Debugging Example — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-debugging-example-in-unreal-engine?application_version=5.6) — Chọn Debug Object, breakpoint và thời điểm dữ liệu watch có ý nghĩa.
- [Coordinate System and Spaces — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine?application_version=5.6) — Phân biệt không gian thế giới với không gian tương đối khi áp dụng LabelLocalTransform.
- [Saving and Loading Your Game — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine?application_version=5.6) — Ranh giới giữa lưu asset/Level và luồng SaveGame có thao tác ghi/đọc riêng.
- [Is Valid — Blueprint API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid) — Validity của object tại mốc gọi; không thay readiness của CardSchema.
- [Print String — Blueprint API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Development/PrintString) — Kênh chẩn đoán và Key thay dòng trên màn hình; không phải bộ đếm model.
- [Set Text — Blueprint API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Rendering/Components/TextRender/SetText) — Target Text Render Component và input Text; đối chiếu pin của bản engine thực tế.
- [Set Relative Transform — Blueprint API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetRelativeTransform) — Target Scene Component và transform tương đối với parent, không phải Actor world transform.
- [UKismetMathLibrary — API 5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/UKismetMathLibrary?application_version=5.8) — Tra kiểu phép chia/conversion số; API 5.8 là nguồn đối chiếu, không chứng minh graph 5.6 đã chạy.
