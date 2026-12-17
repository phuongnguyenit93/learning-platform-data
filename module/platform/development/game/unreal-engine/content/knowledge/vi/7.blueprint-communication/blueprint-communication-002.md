# Dùng casting để truy cập khả năng cụ thể và xử lý khi cast thất bại

> **Trọng tâm bài học:** Kiểm tra khả năng chuyên biệt trên một reference đã xác định, rồi theo riêng đường cast thành công, thất bại và kết quả lệnh của đúng instance. **Nguyên tắc cốt lõi:** Lớp phù hợp không thay cho danh tính, readiness hoặc Applied; khởi tạo receipt mới, dùng kết quả cast hiện tại và loại cache cũ khi lựa chọn thất bại.

## Mục tiêu học tập

Sau bài này, bạn cần:

- Phân biệt kiểu khai báo của một reference với lớp thực tế của object mà reference đang trỏ tới.
- Đọc được đầu vào `Object`, đường thành công, `Cast Failed` và đầu ra `As …` của một node Cast có exec.
- Dùng một API chuyên biệt sau cast mà không viết trực tiếp trạng thái riêng của đối tượng đích.
- Tách kết quả kiểm tra kiểu khỏi kết quả kiểm tra danh tính và kết quả áp dụng luật.
- Xử lý tham chiếu không dùng được, sai lớp và kết quả từ chối mà không gọi lại instance đã chọn trước đó.
- Chọn typed reference hoặc Interface khi đó là hợp đồng phù hợp hơn một chuỗi cast theo tên lớp.

## 1. Bối cảnh, điều kiện thực hành và đầu ra

Casting trả lời một câu hỏi về **đối tượng mà bạn đã có tham chiếu**: instance này có thuộc lớp cần dùng, hoặc một lớp con của lớp đó, hay không? Nó không tự tìm đúng instance trong Level, không đổi một Actor thành loại Actor khác và cũng không xác nhận rằng yêu cầu gameplay đã được chấp nhận.

Bàn thử **CastDesk** nhận Actor reference, kiểm khả năng rồi đổi mức nhấn của bệ. Cùng một graph được thử với class đúng, class con, đối tượng chỉ giống hình thức, None và instance đúng kiểu nhưng sai danh tính.

### 1.1. Điều bài này làm và không làm

Bài dùng Blueprint Actor và chức năng đồng bộ, một người chơi, không replication và không tác vụ latent trong hàm yêu cầu. Đây là bài về giao tiếp giữa instance, không phải bài tìm mục tiêu bằng trace hoặc overlap.

Bộ điều khiển lấy các reference qua trường Instance Editable đã được gán trên chính instance của nó. Không dùng `Get All Actors Of Class` rồi lấy phần tử số 0 để thay cho bước xác định mục tiêu. Không dùng tên Actor trên Outliner làm phép thử kiểu.

Mỗi ca có baseline riêng, không Tick. Dùng receipt và snapshot đúng instance làm bằng chứng; hình bệ chỉ hỗ trợ quan sát.

Các bảng bên dưới là **kết quả mong đợi suy ra từ hợp đồng và dữ kiện tự chứa của CastDesk**. Chúng không phải log đã chạy trong Unreal. Khi thực hành, bạn tự điền observed, phiên bản engine và trạng thái PASS/FAIL/BLOCKED/NOT RUN. Không chép bảng mong đợi sang cột observed.

### 1.2. Chuẩn bị một vùng thử riêng

Dùng dự án học tập/bản sao, folder `/Game/CastDesk`, Level `L_CastDesk`; không cần asset ngoài, plugin hoặc mạng.

Có thể dùng Cube có sẵn của engine làm hình bệ, nhưng ghi rõ đường dẫn mesh bạn thực sự chọn. Không sửa mesh engine gốc. Mọi biến đổi hình học ở đây là trên Component của instance trong fixture.

Cần biết tạo class/biến/function/enum/struct và gán reference trong Details. Dựng lần lượt theo phần5–7, không thêm hệ thống tương tác.

### 1.3. Đầu ra cuối bài

Bàn giao cây class, Driver nhận Actor và có hai nhánh cast, probe chỉ đọc nhận Object, receipt/snapshot của từng ca và quyết định khi nào typed injection hoặc Interface phù hợp hơn. Compile thành công chưa chứng minh đúng Target hay đúng luật; bài không đo hiệu năng hoặc đóng gói.

## 2. Đọc ba thông tin: reference, lớp thực tế và danh tính

### 2.1. Kiểu khai báo không đổi lớp của object

Một biến kiểu `Actor Object Reference` có thể giữ một instance của lớp Actor hoặc lớp con phù hợp. Khi reference đang trỏ tới `Stand_A`, kiểu rộng trên pin không làm `Stand_A` mất hành vi của class chuyên biệt. Nó chỉ giới hạn những gì graph có thể gọi trực tiếp qua pin đó.

Giả sử `BP_AccentStand` kế thừa `BP_GalleryUnit`, còn `BP_GalleryUnit` kế thừa Actor. Một reference khai báo là Actor vẫn có thể trỏ tới instance `BP_AccentStand`. Để gọi API chỉ có ở `BP_AccentStand` từ reference rộng đó, graph có thể kiểm tra kiểu bằng cast.

Phải phân biệt:

| Thông tin | Ví dụ ở CastDesk | Câu hỏi nó trả lời |
|---|---|---|
| Kiểu biến/pin | Actor Object Reference | Graph biết chắc những thao tác nào trước khi kiểm tra thêm? |
| Lớp thực tế của instance | BP_AccentStand | Object này được tạo từ lớp nào và có hành vi kế thừa nào? |
| Reference cụ thể | Stand_A thay vì Stand_B | Lệnh đang nhắm instance nào? |
| ID nghiệp vụ của fixture | A01 | Dữ liệu khai báo của instance có khớp điều caller mong đợi? |
| Trạng thái hiện tại | Ready, Locked, AccentLevel | Một lệnh hợp lệ về kiểu có được phép áp dụng lúc này? |

Cast chỉ kiểm quan hệ class, không thay các cổng còn lại.

### 2.2. Cùng kiểu không có nghĩa cùng instance

`Stand_A` và `Stand_B` đều có thể là `BP_AccentStand`. Cast cả hai sang `BP_AccentStand` đều thành công, nhưng chúng có `AccentLevel` và `Revision` riêng.

Nếu caller định đổi A mà truyền reference B, cast không phát hiện được ý định sai. Bài thêm `ExpectedId` để báo một trường hợp chọn nhầm có thể quan sát được. Tuy vậy, ID vẫn là dữ liệu do fixture quy ước; nó không phải bằng chứng tuyệt đối về object identity nếu bạn gán trùng ID.

Khi cần chứng minh cùng object trước và sau cast, dùng phép so sánh object reference. Không so chuỗi `Get Display Name` để làm kết luận đó. Trong receipt, `bSameObject` được tính từ reference đầu vào và đầu ra cast đã được đưa về cùng kiểu so sánh.

### 2.3. Object reference khác class reference

Object Reference trỏ tới instance; Class Reference mô tả lớp để tạo object phù hợp. Blueprint asset trong Content Browser cũng không phải Actor đã đặt trong Level. Nếu pin không nối được vì khác loại, đó là lỗi hợp đồng graph, không phải một nhánh Cast Failed đã chạy.

Phần9 dùng Static Mesh asset qua Object reference rộng để kiểm một object hợp lệ nhưng không có capability. Không ép nối class pin để giả tạo instance.

## 3. Cây kế thừa và điều một cast có thể chứng minh

Cây lớp của CastDesk được thiết kế như sau:

```text
Actor
├── BP_GalleryUnit
│   └── BP_AccentStand
│       └── BP_CompactAccentStand
├── BP_DecoyPlate
└── BP_CastDeskDriver
```

`BP_GalleryUnit` là lớp parent có định danh chung. `BP_AccentStand` thêm khả năng đổi mức nhấn. `BP_CompactAccentStand` chỉ thay hình mặc định, không override API trong bài. `BP_DecoyPlate` không nằm trong nhánh GalleryUnit, dù có thể trông rất giống một bệ.

Khi target thực tế là instance `BP_CompactAccentStand`, cast sang `BP_AccentStand` vẫn có thể thành công vì nó thuộc nhánh kế thừa đó. Ngược lại, instance chỉ của `BP_GalleryUnit` không tự có hành vi bổ sung của lớp con.

Bảng sau giả định reference đầu vào đang dùng được và fixture chưa thay đổi cây lớp:

| Lớp thực tế | Cast To BP_GalleryUnit | Cast To BP_AccentStand | Lý do |
|---|---|---|---|
| BP_GalleryUnit | Thành công | Thất bại | Parent không tự trở thành class con |
| BP_AccentStand | Thành công | Thành công | Có cả hợp đồng parent lẫn phần chuyên biệt |
| BP_CompactAccentStand | Thành công | Thành công | Kế thừa nhánh AccentStand |
| BP_DecoyPlate | Thất bại | Thất bại | Class độc lập với GalleryUnit |
| BP_CastDeskDriver | Thất bại | Thất bại | Cũng là Actor nhưng không thuộc nhánh đó |

Bảng này nói về quan hệ class, không nói rằng lời gọi thay đổi mức sẽ được nhận. Một `BP_AccentStand` đang Locked vẫn đúng kiểu.

Đổi parent hoặc override function thì phải kiểm lại hợp đồng và ca liên quan.

Tài liệu [Unreal Object Handling](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6) mô tả hỗ trợ thông tin kiểu của UObject và cast từ base sang derived. Trong bài, cây lớp và các kết quả numeric là thiết kế riêng để quan sát nguyên lý đó, không phải ví dụ sao chép từ trang tài liệu.

## 4. Đọc node Cast có exec và tách ba loại kết quả

### 4.1. Bốn phần cần nhìn trên node

Trong Driver, dùng phiên bản Cast có exec để thấy rõ đường điều khiển:

- `Object`: reference cần kiểm tra, không phải class muốn tạo.
- Exec vào: thời điểm phép kiểm tra thực sự được dùng trong luồng lệnh.
- Exec thành công và `As BP_AccentStand`: đường có reference dưới kiểu chuyên biệt.
- `Cast Failed`: đường không có kết quả chuyên biệt để gọi API đó.

Tên và bố cục pin có thể thay đổi theo giao diện phiên bản hoặc node được chọn. Xác nhận node có exec phù hợp trong engine đang dùng. Bài không chuyển nó sang pure cast, vì mục tiêu là ghi nhận riêng cả hai nhánh.

Các trang API [Cast To Object](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Casting/CastToObject) và [Cast To PlayerStart](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Casting/CastToPlayerStart) là ví dụ chính thức về dạng đầu vào/đầu ra. Hai URL API hiện hành này đang hiển thị nhánh 5.9 tại thời điểm đối chiếu Phase 2; dùng để hiểu tên pin, không thay cho việc kiểm node Blueprint do bạn tạo trong 5.6.

### 4.2. Kiểm tra hợp lệ trước hay sau cast?

CastDesk kiểm tra `Is Valid(TargetActor)` trước cast, để chia kết quả thành hai nhóm dễ điều tra:

1. `InvalidTarget`: chưa có một target dùng được.
2. `TypeMismatch`: có object dùng được nhưng không thuộc khả năng mà Driver yêu cầu.

Đây là **chính sách phân loại lỗi của fixture**, không phải yêu cầu rằng mọi graph đều phải có cùng một node kiểm tra. Nó giúp ta không sửa class khi vấn đề thật là reference chưa được cấp.

Trang API [Is Valid](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid) mô tả phép kiểm tra object dùng được, không rỗng và không pending kill. Trang node hiện hành ở nhánh 5.9; kiểm lại hành vi hiển thị trong engine của bạn. Không hiểu một lần Is Valid là bảo đảm đối tượng sẽ sống mãi hoặc gameplay cho phép thao tác.

### 4.3. Cast thành công, đúng danh tính, lệnh được nhận

Ba cổng của lời gọi:

```mermaid
flowchart TD
    A["Nhận TargetActor và ý định"] --> B["Khởi tạo receipt lỗi mặc định"]
    B --> C{"Target đang dùng được?"}
    C -- Không --> D["InvalidTarget: không gọi API"]
    C -- Có --> E{"Cast To BP_AccentStand"}
    E -- Thất bại --> F["TypeMismatch: không dùng ref cũ"]
    E -- Thành công --> G["Đọc snapshot trên đúng As Stand"]
    G --> H{"UnitId khớp ExpectedId?"}
    H -- Không --> I["IdentityMismatch: giữ nguyên target"]
    H -- Có --> J["Gọi TrySetAccentLevel"]
    J --> K["Đọc Applied, Unchanged hoặc từ chối"]
    K --> L["Ghi receipt và đối chiếu A, B, C"]
```

Một `bCastSucceeded=true` không phải là cờ `bApplied=true`. Để gọi một bước là Applied, phải đọc kết quả mà hàm chuyên biệt trả về sau kiểm tra luật.

Một object đúng kiểu cũng không thay thế quyền truy cập. Khả năng gọi function còn phụ thuộc API công khai và cách bạn thiết kế class. Cast không phải cách vượt qua private/protected hoặc quyền của hệ thống mạng.

## 5. Sản phẩm mẫu: đặc tả CastDesk

### 5.1. Asset, instance và thư mục

Tạo các asset dưới `/Game/CastDesk`:

| Asset | Loại | Vai trò |
|---|---|---|
| E_CastDeskResult | Blueprint Enum | Kết quả duy nhất của đường yêu cầu |
| ST_AccentSnapshot | Blueprint Struct | Dữ liệu đọc được của một bệ |
| ST_CastDeskReceipt | Blueprint Struct | Bằng chứng cho một lời gọi |
| E_CastDeskCase | Blueprint Enum | Chọn ca thử độc lập |
| BP_GalleryUnit | Actor Blueprint | Parent có UnitId |
| BP_AccentStand | Child Blueprint của BP_GalleryUnit | Khả năng chuyên biệt |
| BP_CompactAccentStand | Child Blueprint của BP_AccentStand | Kiểm kế thừa sâu hơn |
| BP_DecoyPlate | Actor Blueprint độc lập | Hình tương tự nhưng sai class |
| BP_CastDeskDriver | Actor Blueprint | Nhận reference, cast và ghi receipt |

Dùng một Level `/Game/CastDesk/L_CastDesk`. Đặt sáu Actor theo bảng:

| Nhãn ở Outliner | Class thực tế | UnitId hoặc nhãn dữ liệu | Location gợi ý |
|---|---|---|---|
| Parent_P | BP_GalleryUnit | P01 | (-300, 0, 0) |
| Stand_A | BP_AccentStand | A01 | (-150, 0, 0) |
| Stand_B | BP_AccentStand | B01 | (0, 0, 0) |
| Compact_C | BP_CompactAccentStand | C01 | (150, 0, 0) |
| Decoy_D | BP_DecoyPlate | DecoyId=D01 | (300, 0, 0) |
| Driver | BP_CastDeskDriver | không cần UnitId | (0, -300, 0) |

Location chỉ hỗ trợ nhìn. Các Actor không attach, không physics/Tick; khoảng cách không quyết định kiểu.

Baseline có ID khác nhau. Nhãn Outliner không phải ID hoặc API.

### 5.2. Enum và snapshot

Tạo `E_CastDeskResult` theo đúng danh sách:

```text
InvalidTarget
TypeMismatch
IdentityMismatch
NotReady
Locked
OutOfRange
Unchanged
Applied
```

Tạo `ST_AccentSnapshot`:

| Field | Kiểu | Nghĩa |
|---|---|---|
| UnitId | Name | ID cấu hình của bệ |
| AccentLevel | Integer | Mức hiện tại, 0–3 |
| Revision | Integer | Số lần Applied từ baseline |
| bReady | Boolean | Bệ đã được mở để nhận lệnh trong fixture |
| bLocked | Boolean | Bệ đang khóa chỉnh mức hay không |

Snapshot chỉ chứa dữ liệu, không là quyền sửa state hoặc lưu game.

Tạo `ST_CastDeskReceipt` với các field:

| Field | Kiểu | Giá trị mặc định cho lời gọi mới |
|---|---|---|
| Result | E_CastDeskResult | InvalidTarget |
| bCastSucceeded | Boolean | false |
| bSameObject | Boolean | false |
| bHasSnapshot | Boolean | false |
| ResolvedId | Name | None |
| AccentLevel | Integer | -1 |
| Revision | Integer | -1 |

Các giá trị -1 là sentinel trong receipt **không có snapshot**, không phải state hợp lệ của bệ. Khi `bHasSnapshot=false`, không trình bày hai số đó như trạng thái đọc được từ một Actor.

RunId/Step/InputTag là metadata log, không quyết định class.

### 5.3. Luật của khả năng chuyên biệt

Hàm `TrySetAccentLevel(NewLevel)` của bệ thực hiện theo thứ tự:

1. Chưa Ready → `NotReady`.
2. Đang Locked → `Locked`.
3. NewLevel ngoài [0,3] → `OutOfRange`.
4. NewLevel bằng mức hiện tại → `Unchanged`.
5. Còn lại: đổi mức, tăng Revision đúng một và trả `Applied`.

Mọi nhánh đều trả snapshot hiện tại. Không nhánh từ chối nào sửa mức hoặc tăng Revision. Bài không có tăng tiền, thưởng, vật phẩm tiêu hao hay giao dịch; đây chỉ là state của một vật trưng bày.

Thứ tự ưu tiên là một phần hợp đồng. Nếu cùng lúc chưa Ready và NewLevel sai, kết quả là NotReady. Khi muốn đổi ưu tiên, phải sửa đặc tả, graph và ca thử cùng lúc.

## 6. Dựng parent, bệ chuyên biệt và đối tượng đối chứng

### 6.1. BP_GalleryUnit: parent không biết khả năng đổi mức

Tạo Actor Blueprint `BP_GalleryUnit`. Giữ một Scene root, đặt biến `UnitId` kiểu Name, Instance Editable, mặc định `Unit_Unknown`. Trong fixture, gán ID cụ thể trên từng instance sau khi đặt vào Level.

Thêm function công khai `ReadUnitId`, trả UnitId. Có thể dùng một function query không sửa state. Không thêm `AccentLevel` hoặc `TrySetAccentLevel` vào parent chỉ để làm node cast hết lỗi.

Nếu đưa khả năng chuyên biệt lên parent, bạn đã thay câu hỏi của bài: một reference parent lúc đó có thể gọi phần chung mà không cần downcast. Đây có thể là một kiến trúc tốt cho nhu cầu khác, nhưng không còn là ca so sánh đang đặc tả.

Parent không có logic BeginPlay; Driver mở state rõ ràng, không dựa thứ tự khởi chạy Actor.

### 6.2. BP_AccentStand: state riêng và hai phần nhìn

Tạo child Blueprint từ `BP_GalleryUnit`, đặt tên `BP_AccentStand`. Thêm hai StaticMeshComponent:

- `PedestalMesh`: hình bệ đứng yên.
- `IndicatorMesh`: một Cube nhỏ biểu diễn mức, attach vào root.

Dùng Cube nguồn có kích thước gốc 100 cm cho ví dụ hình học này. Nếu mesh khác kích thước, đo hoặc thay đúng mesh trước khi dùng Scale bên dưới. Cả hai Component không simulate physics, không cần collision trong bài.

Đặt PedestalMesh có Scale (1,1,0.2), Relative Location (0,0,10), khiến bệ chiếm từ Z=0 đến Z=20 theo dữ kiện Cube đã chốt. Đặt IndicatorMesh Scale X,Y bằng 0.25. Chiều cao và vị trí Z của IndicatorMesh do một function trình bày tính từ AccentLevel:

```text
HeightCm = 20 + 10 * AccentLevel
Indicator.Scale = (0.25, 0.25, HeightCm / 100.0)
Indicator.RelativeLocation = (0, 0, 20 + HeightCm / 2.0)
```

Ở mức 0, indicator cao 20 cm, tâm Z=30. Ở mức 3, cao 50 cm, tâm Z=45. Đáy indicator luôn ở Z=20, nên thay mức không làm nó xuyên xuống bệ.

Không AddLocalOffset tích lũy: refresh cùng state phải cho cùng Transform.

### 6.3. Biến của BP_AccentStand

Tạo các biến state nội bộ:

| Biến | Kiểu | Mặc định | Đường ghi trong fixture |
|---|---|---:|---|
| AccentLevel | Integer | 0 | ResetForTest, nhánh Applied |
| Revision | Integer | 0 | ResetForTest, nhánh Applied |
| bReady | Boolean | false | ResetForTest, SetTestGates |
| bLocked | Boolean | false | ResetForTest, SetTestGates |

Đừng cho Driver Set trực tiếp những biến này. Nó cần gọi các function công khai có hợp đồng. Các function mang tên Test chỉ để tạo baseline và nhánh kiểm tra trong dự án học tập; không coi chúng là API phát hành.

Tạo `RefreshPresentation`: đọc AccentLevel, tính công thức ở trên rồi Set Scale/Relative Location trên **IndicatorMesh của Self**. Hàm này không đổi AccentLevel, Revision hoặc gọi lại TrySetAccentLevel.

Tạo `ResetForTest`, impure:

```text
Set AccentLevel = 0
Set Revision = 0
Set bReady = true
Set bLocked = false
Call RefreshPresentation on Self
Return
```

Tạo `SetTestGates(NewReady, NewLocked)`, impure, chỉ ghi hai Boolean. Không tự thay mức, Revision hay reset dữ liệu. Fixture không yêu cầu một hình khóa riêng; khi đọc kết quả, snapshot phải chứa cả hai cờ.

### 6.4. Query và lệnh chuyên biệt

Tạo `ReadAccentSnapshot`, public, có output `Snapshot` kiểu ST_AccentSnapshot. Trong bài, giữ nó là function có exec để người mới đọc được thời điểm lấy mẫu. Hàm dùng Make ST_AccentSnapshot từ state hiện tại và UnitId, không sửa biến.

Tạo `TrySetAccentLevel`, public, **Pure không được bật**, input NewLevel Integer, output Result và Snapshot. Dựng các Branch theo thứ tự ở phần 5.3. Mọi nhánh gán Result riêng rồi lấy snapshot tại cuối nhánh đó.

Pseudocode dưới đây diễn tả hợp đồng; hãy dựng bằng Branch/Set/Return node trong Blueprint:

```text
TrySetAccentLevel(NewLevel):
    if not bReady:
        return NotReady, ReadAccentSnapshot()

    if bLocked:
        return Locked, ReadAccentSnapshot()

    if NewLevel < 0 or NewLevel > 3:
        return OutOfRange, ReadAccentSnapshot()

    if NewLevel == AccentLevel:
        return Unchanged, ReadAccentSnapshot()

    AccentLevel = NewLevel
    Revision = Revision + 1
    RefreshPresentation()
    return Applied, ReadAccentSnapshot()
```

Không đặt đọc snapshot trên một nhánh chưa chạy rồi dùng output cũ làm kết quả mới. Bạn có thể tạo một helper kết thúc nhận Result, nhưng phải giữ đường exec rõ ràng và không chia sẻ một struct mutable giữa hai lời gọi.

### 6.5. Child và decoy

Tạo `BP_CompactAccentStand` từ BP_AccentStand. Trong bài, chỉ thay Scale X,Y mặc định của PedestalMesh hoặc màu material riêng nếu đã có; **không override ResetForTest, ReadAccentSnapshot, TrySetAccentLevel**. Giữ IndicatorMesh và công thức của nó để so sánh hành vi kế thừa.

Tạo `BP_DecoyPlate` từ Actor, không phải từ GalleryUnit. Thêm Cube trông tương tự bệ. Có thể tạo biến DecoyId Name=D01 và một biến minh họa AccentLevel Integer=0 để chứng minh **trùng tên biến không tạo quan hệ class**. Không thêm function điều khiển đặc biệt, và không cho Driver sửa biến minh họa đó.

Cuối cùng, đặt instance Parent_P, A, B, C, D và Driver như bảng phần 5. Dùng Class Settings/parent class để xác nhận cây thực tế; đừng đoán bằng thumbnail.

## 7. Dựng Driver: reference rộng đi qua cổng có kết quả

### 7.1. Các trường đầu vào của Driver

Tạo `BP_CastDeskDriver` có các biến Instance Editable:

| Biến | Kiểu | Gán trên instance Driver |
|---|---|---|
| ParentRef | BP_GalleryUnit Object Reference | Parent_P |
| ARef | BP_AccentStand Object Reference | Stand_A |
| BRef | BP_AccentStand Object Reference | Stand_B |
| CRef | BP_AccentStand Object Reference | Compact_C |
| DecoyRef | BP_DecoyPlate Object Reference | Decoy_D |
| ProbeMeshAsset | Static Mesh Object Reference | Cube asset dùng trong bài |
| SelectedCase | E_CastDeskCase | R1 hoặc ca cần chạy |

Kiểu CRef là AccentStand vẫn nhận được instance của class con CompactAccentStand. Nếu không thể gán, kiểm lại bạn tạo child từ đúng parent hay chưa; không đổi sang một class khác để che lỗi.

Các field typed này dùng để **lắp fixture và baseline**, không làm mất ý nghĩa của seam nhận Actor. Hàm RequestAccent bên dưới cố ý nhận kiểu rộng để mô phỏng kết quả từ một nguồn chọn mục tiêu không biết capability.

Hãy kiểm IsValid riêng cho ParentRef/ARef/BRef/CRef/DecoyRef ở đầu lượt. Nếu thiếu bất kỳ Actor bắt buộc nào, ghi BLOCKED và dừng ca. Không tự chọn Actor khác trong Level. Với ProbeMeshAsset, chỉ bắt buộc ở ca ObjectProbe.

### 7.2. Chuẩn bị baseline

Tạo function `PrepareBaseline`, impure, output bPrepared Boolean:

1. Khởi tạo bPrepared=false.
2. Kiểm đủ năm Actor ref bắt buộc.
3. So sánh ARef, BRef và CRef là các object khác nhau; gán nhầm cùng một bệ cho hai ô là lỗi fixture.
4. Đọc UnitId của từng bệ bằng ReadUnitId, đối chiếu A01/B01/C01; Parent_P là P01.
5. Gọi ResetForTest lần lượt trên ARef, BRef, CRef.
6. Chụp snapshot A/B/C; cả ba phải là Level0/Revision0/Ready=true/Locked=false.
7. bPrepared=true và Return.

Không dùng `Delay(0.2)` làm điều kiện “chắc mọi Actor đã sẵn sàng”. Fixture không có loading async hoặc phụ thuộc BeginPlay của bệ. Ready trong bài được mở bằng lệnh ResetForTest có đường gọi nhìn thấy được.

Nếu bạn thêm logic tự chạy vào BeginPlay của class, bạn đã thay baseline; phải loại nó khỏi fixture hoặc mô tả lại điều kiện. Không thể vừa để state tự chạy vừa dùng bảng ca cố định dưới đây.

### 7.3. RequestAccent: chỉ một phép cast trên đường thường

Tạo function public `RequestAccent`, Pure=false, input:

- TargetActor: Actor Object Reference.
- ExpectedId: Name.
- NewLevel: Integer.

Output: Receipt kiểu ST_CastDeskReceipt.

Dùng một biến local ReceiptLocal, khởi tạo bằng Make ST_CastDeskReceipt với các mặc định phần 5.2 ở **mỗi lời gọi**. Không dùng một receipt cũ lưu ở member làm mặc định ngầm.

Graph đi theo trình tự:

```text
Entry
  Make default ReceiptLocal
  Is Valid(TargetActor)?
    Invalid:
      Return ReceiptLocal
    Valid:
      Cast To BP_AccentStand(Object = TargetActor)
        Cast Failed:
          ReceiptLocal.Result = TypeMismatch
          Return ReceiptLocal
        Success:
          ReceiptLocal.bCastSucceeded = true
          ReceiptLocal.bSameObject = Equal(Object)(AsStand, TargetActor)
          ReadAccentSnapshot(Target = AsStand) -> Before
          Copy Before into receipt fields
          ReceiptLocal.bHasSnapshot = true
          if Before.UnitId != ExpectedId:
            ReceiptLocal.Result = IdentityMismatch
            Return ReceiptLocal
          TrySetAccentLevel(Target = AsStand, NewLevel) -> Result, After
          Copy Result and After into receipt
          Return ReceiptLocal
```

“Copy snapshot vào receipt” nghĩa là gán ResolvedId, AccentLevel, Revision từ struct vừa trả về. Không lấy lại dữ liệu từ một target do Driver đang chọn ở một biến khác.

Quan trọng nhất là **Target của TrySetAccentLevel phải là AsStand của chính phép cast đang thành công**. Nó không phải Self của Driver và không phải ARef luôn cố định.

### 7.4. Đặt logging ngoài quyết định

Tạo function `RecordReceipt(RunId, Step, InputTag, Receipt)` trên Driver. Nó chỉ Format Text/String hoặc Append vào một danh sách receipt theo thứ tự. Có thể dùng Print String trong bản thử để nhìn Output Log; không dùng nội dung chuỗi làm đầu vào luật.

Một dòng dự kiến theo cấu trúc:

```text
Run=CD-R1 Step=1 Input=A01 Result=Applied
Cast=true SameObject=true HasSnapshot=true Id=A01 Level=2 Revision=1
```

Đây là mẫu định dạng do bài tự đặt, không phải thông báo gốc của engine. Nếu muốn báo lớp thực tế, dùng thông tin class hoặc cửa sổ debug; nhãn InputTag vẫn chỉ là dữ liệu caller, không thể tự chứng minh object thật.

Đừng Print String mỗi frame để tạo cảm giác có bằng chứng nhiều hơn. Một receipt đúng instance cùng snapshot đối chứng có giá trị hơn hàng nghìn dòng giống nhau.

## 8. Các lượt chính: thành công về kiểu không đồng nghĩa Applied

Mỗi lượt bắt đầu một phiên PIE mới hoặc gọi PrepareBaseline rồi xác nhận đủ các điều kiện trước khi chạy. Các lượt không cộng dồn. Trong một lượt, thứ tự các bước bên trong bảng là cố ý nối tiếp.

Driver chỉ chạy một SelectedCase trong BeginPlay sau PrepareBaseline hoặc qua một nút thử thủ công đã chọn rõ. Không gọi cùng Run hai lần ở cả BeginPlay và một input mà không ghi nhận.

### 8.1. CD-R1: ma trận class và luật trong tám lời gọi

Giữ UnitId đúng baseline. Gọi RequestAccent rồi RecordReceipt từng bước:

| Bước | Target | ExpectedId | NewLevel | Result mong đợi | Cast | Snapshot Level/Revision |
|---|---|---|---:|---|---|---|
| 1 | ARef | A01 | 2 | Applied | true | A01: 2/1 |
| 2 | BRef | B01 | 1 | Applied | true | B01: 1/1 |
| 3 | CRef | C01 | 3 | Applied | true | C01: 3/1 |
| 4 | ParentRef | P01 | 2 | TypeMismatch | false | Không có |
| 5 | DecoyRef | D01 | 2 | TypeMismatch | false | Không có |
| 6 | None | A01 | 2 | InvalidTarget | false | Không có |
| 7 | ARef | A01 | 2 | Unchanged | true | A01: 2/1 |
| 8 | ARef | A01 | 4 | OutOfRange | true | A01: 2/1 |

Ở bước 6, tạo một local Actor reference không gán làm đầu vào None; không xóa một Actor thật để tạo reference rỗng.

Tổng: 8 lời gọi, 5 cast thành công, 2 TypeMismatch, 1 InvalidTarget; 3 Applied, 1 Unchanged, 1 OutOfRange; 5 snapshot. `bSameObject=true` ở năm receipt đó.

Cuối lượt A=2/1, B=1/1, C=3/1. Parent không có state AccentStand và Decoy không bị thay đổi. Nếu A nhận cả lệnh dành cho B/C, kiểm Target call node trước khi chỉnh logic cast.

### 8.2. CD-R2: cố tình truyền sai instance nhưng đúng class

Chuẩn bị baseline mới. Gọi:

| Bước | Target | ExpectedId | NewLevel | Kết quả |
|---|---|---|---:|---|
| 1 | BRef | A01 | 3 | IdentityMismatch |
| 2 | BRef | B01 | 3 | Applied |
| 3 | ARef | A01 | 1 | Applied |

Bước 1 phải cho `bCastSucceeded=true`, `bSameObject=true`, `bHasSnapshot=true`, ResolvedId=B01, Level0, Revision0. Cast đã làm đúng nhiệm vụ của nó: B là AccentStand. Caller mới là bên truyền target không khớp ý định A01.

Cuối lượt A=1/1, B=3/1, C=0/0. Đây là lý do không gọi cờ Cast thành công là “đã chọn đúng bệ”.

Nguồn chọn mục tiêu phải cấp đúng reference; cast không làm nhiệm vụ discovery.

### 8.3. CD-R3: kiểm thứ tự từ chối của API

Từ baseline mới, gọi SetTestGates trên A theo bảng rồi RequestAccent:

| Bước | Thay gate trước yêu cầu | ExpectedId/NewLevel | Result | A Level/Revision sau |
|---|---|---|---|---|
| 1 | Ready=true, Locked=true | A01 / 1 | Locked | 0/0 |
| 2 | Ready=true, Locked=false | A01 / 1 | Applied | 1/1 |
| 3 | Ready=false, Locked=false | A01 / 2 | NotReady | 1/1 |
| 4 | Ready=true, Locked=false | A01 / 2 | Applied | 2/2 |
| 5 | Không đổi gate | B01 / 3 | IdentityMismatch | 2/2 |

Cả năm lần cast thành công và có cùng reference A. Chỉ hai lần Applied. B/C phải giữ 0/0.

Bước5 dừng ở cổng ID của Driver trước API; state không đổi.

Thử thêm một ca độc lập: Ready=false, Locked=true, NewLevel=9. Kết quả phải là NotReady theo ưu tiên đã chốt. Không đổi kết quả thành OutOfRange chỉ vì dễ thấy số 9 trên pin.

### 8.4. CD-R4: giới hạn của ID

Ca này chỉ chạy trong bản sao Level riêng. Gán UnitId của B thành A01 giống A: PrepareBaseline chuẩn phải BLOCKED vì mong B01. Ghi nhận cổng đó, không sửa nó để gọi toàn bộ fixture đã đạt.

Để khảo sát riêng giới hạn, tạo nhánh DuplicateIdProbe có ghi rõ điều kiện nới lỏng: reset A/B, truyền BRef với ExpectedId=A01 và NewLevel=2. Nó có thể Applied trên B vì ID là dữ liệu trùng; không có lệnh nào biến reference B thành A. Sau khảo sát, bỏ bản sao thử và trở lại baseline có ID duy nhất.

Đổi nhãn Outliner không đổi class hay reference. Object equality, nguồn cấp ref và quy tắc duy nhất của ID là các bằng chứng riêng.

## 9. Probe Object: asset hợp lệ cũng có thể sai khả năng

### 9.1. Tại sao cần hàm khác với RequestAccent?

RequestAccent nhận Actor reference nên không nhận một Static Mesh asset trực tiếp. Đây là một giới hạn tốt của kiểu pin. Để khảo sát một nguồn trả Object rộng hơn, thêm một hàm **chỉ đọc** `ProbeAccentObject`, không nới kiểu của API đổi mức.

Input: Candidate Object Reference. Outputs:

- bUsable Boolean.
- bMatches Boolean.
- bSameObject Boolean.
- ResolvedId Name.
- ProbeResult Name với một trong InvalidObject/WrongType/Matched.

Không output typed reference để giữ bên ngoài trong bài probe này, và không gọi TrySetAccentLevel.

### 9.2. Graph probe

Khởi tạo mọi output false/None/InvalidObject. Kiểm IsValid(Candidate). Nếu false, Return. Nếu true, bUsable=true rồi Cast To BP_AccentStand với Object=Candidate.

Ở Cast Failed, ProbeResult=WrongType và Return. Ở success, bMatches=true, bSameObject so Candidate với AsStand, đọc ReadUnitId từ AsStand, ProbeResult=Matched và Return. Không sửa bất kỳ state target nào.

Chạy CD-R5 từ baseline mới:

| Candidate | bUsable | bMatches | ProbeResult | State của A/B/C |
|---|---|---|---|---|
| ARef đưa qua Object | true | true | Matched, A01 | 0/0 mỗi bệ |
| CRef đưa qua Object | true | true | Matched, C01 | 0/0 mỗi bệ |
| ParentRef đưa qua Object | true | false | WrongType | 0/0 mỗi bệ |
| DecoyRef đưa qua Object | true | false | WrongType | 0/0 mỗi bệ |
| ProbeMeshAsset | true nếu asset đã được gán đúng | false | WrongType | 0/0 mỗi bệ |
| None | false | false | InvalidObject | 0/0 mỗi bệ |

ProbeMeshAsset chưa gán thì BLOCKED, không phải WrongType.

CRef là class con vẫn Matched. Bằng chứng này không dựa vào việc compact mesh có nhỏ hơn hay không.

### 9.3. Đừng thêm cast để sửa sai hợp đồng pin

Caller đã có typed AccentStand reference thì gọi API trực tiếp. Caller chỉ có class để spawn phải tạo instance, xử lý kết quả rồi cấp reference. Không dùng cast để thay cả hai đường này.

## 10. Reference lưu lại: đừng để lần cast thất bại dùng target cũ

### 10.1. Lỗi cache điển hình

Một graph “chọn target rồi áp dụng” có thể vô tình làm thế này:

```text
TrySelect(Candidate):
    Cast Candidate to BP_AccentStand
      Success: CachedStand = AsStand
      Failed: không làm gì

ApplySelection(Level):
    CachedStand.TrySetAccentLevel(Level)
```

Sau khi chọn A thành công, thử chọn Decoy thất bại không xóa CachedStand. Nếu caller vẫn bấm Apply, lệnh mới đi vào A. Đây không phải cast biến Decoy thành A; graph đã giữ một reference cũ.

Đừng đọc pin As của một node từng chạy thành công ở đường exec khác để suy rằng lần thử hiện tại có target hợp lệ. Dữ liệu và thời điểm phải đi cùng nhau.

### 10.2. Ca CD-R6 có lựa chọn và invalidation rõ ràng

Trong một nhánh Driver riêng dành cho R6, tạo CachedStand kiểu BP_AccentStand Object Reference, mặc định None. Thêm function `SelectForTest(CandidateActor)` output bSelected Boolean và SelectionReason Name.

Hợp đồng SelectForTest:

1. Ngay đầu hàm: CachedStand=None; bSelected=false; SelectionReason=InvalidTarget.
2. IsValid(CandidateActor) false → Return.
3. CastTo AccentStand thất bại → SelectionReason=TypeMismatch, Return.
4. Cast thành công → CachedStand=AsStand; bSelected=true; SelectionReason=Selected.
5. Hàm không đổi state target.

Thêm `ApplySelectedForTest(ExpectedId, NewLevel)`. Nó **không gọi TrySetAccentLevel trực tiếp trên CachedStand mà bỏ receipt**. Nó chuyển CachedStand về Actor input của RequestAccent, rồi trả nguyên receipt. Như vậy None đi vào InvalidTarget theo cùng hợp đồng đã có.

Từ baseline mới, chạy nối tiếp:

| Bước | Hành động | Kết quả chọn/lệnh | A Level/Revision |
|---|---|---|---|
| 1 | SelectForTest(ARef) | Selected=true | 0/0 |
| 2 | ApplySelectedForTest(A01,1) | Applied | 1/1 |
| 3 | SelectForTest(DecoyRef) | Selected=false, TypeMismatch; cache=None | 1/1 |
| 4 | ApplySelectedForTest(A01,3) | InvalidTarget | 1/1 |
| 5 | SelectForTest(BRef) | Selected=true | 1/1 |
| 6 | ApplySelectedForTest(B01,2) | Applied trên B | A vẫn 1/1, B=2/1 |

Bước 4 là điểm quyết định. Không có command mới được phép áp dụng lên A. C giữ 0/0.

Khi Driver EndPlay, xóa cache của nó; không hứa rằng thao tác đó tự xóa mọi reference ở nơi khác. Nếu bổ sung timer hoặc callback, phải thiết kế quyền sở hữu/cancel hoặc token riêng, không coi một lần cast là giấy phép cho callback tương lai.

### 10.3. Validity không phải hợp đồng sống mãi

Các lệnh chính của fixture đồng bộ, không chờ giữa kiểm tra và áp dụng. Nếu thêm Delay hoặc công việc bất đồng bộ, kiểm điều kiện tại lúc nhận kết quả, cùng token/owner phù hợp. Cast trước khoảng chờ không bảo đảm target còn sống, Ready, thuộc lựa chọn hiện tại hoặc được phép sửa.

Bài không dùng C++ trong sản phẩm thực hành. Khi chuyển sang native code, đối chiếu Cast/IsA và cách quản lý reference theo tài liệu UObject, không dùng raw pointer hoặc thời điểm GC theo phỏng đoán.

## 11. Nghiệm thu, bằng chứng và quyết định kiến trúc

### 11.1. Ma trận nghiệm thu Given–When–Then

Mỗi ca có một bộ output riêng. Không cộng Revision của R1 với R3 vì chúng khởi đầu baseline độc lập. Các cột Then là kỳ vọng; ghi observed và trạng thái của từng mã từ phiên thực hành, không suy PASS chỉ vì đã có bảng.

| Mã | Given — điều kiện | When — thao tác | Then — bằng chứng đạt |
|---|---|---|---|
| CD-01 | Asset đã tạo dưới /Game/CastDesk | Đọc Parent Class của bốn class target trước khi chạy | Cây khớp phần 3; Decoy độc lập, Compact là child của AccentStand |
| CD-02 | Driver được gán đủ reference | Chạy PrepareBaseline trước mỗi R1–R3/R5/R6 | A/B/C khác object, ID A01/B01/C01 và state0/0; thiếu hoặc sai thì BLOCKED, không search phần tử0 |
| CD-03 | R1 có baseline hợp lệ | Đọc năm receipt cast thành công | bSameObject=true, mỗi snapshot đến từ AsStand của chính lời gọi, không từ ref chọn trước |
| CD-04 | Compact_C không override API | Gọi R1 bước3 rồi đọc A/B/C | C=3/1; A=2/1 và B=1/1 vẫn khớp bước trước, không bị lệnh cho C sửa theo |
| CD-05 | Parent_P và Decoy_D đang dùng được | Gọi R1 bước4/5 | Cả hai TypeMismatch, cast=false, không snapshot; state A/B/C không đổi |
| CD-06 | Local Actor ref mới chưa gán | Gọi R1 bước6 sau một receipt thành công | InvalidTarget; ba cờ false, ResolvedId=None, Level/Revision=-1; không mang snapshot trước |
| CD-07 | R2 bắt đầu baseline riêng | Truyền BRef với ExpectedId=A01 ở bước1 | cast=true, SameObject=true nhưng IdentityMismatch; snapshot B01=0/0, A/B/C không đổi |
| CD-08 | R3 thực hiện đúng thứ tự gate | Ghi năm receipt và ca ưu tiên độc lập | Chuỗi Locked, Applied, NotReady, Applied, IdentityMismatch; chỉ hai Applied, A=2/2, B/C=0/0; ca Ready=false/Locked=true/9 trả NotReady |
| CD-09 | R5 có ProbeMeshAsset được gán | Probe asset, các Actor và None, chỉ đọc | Asset usable nhưng WrongType; A/C Matched, Parent/Decoy WrongType, None InvalidObject; A/B/C đều0/0 |
| CD-10 | R6 đã Apply A mức1 | Select Decoy rồi Apply ở bước4; sau đó chọn B và Apply | Cache=None tại bước4, InvalidTarget và A vẫn1/1; cuối B=2/1, C=0/0 |
| CD-11 | R4 chỉ có trong bản sao Level | Gán B trùng A01, thử baseline chuẩn rồi probe nới lỏng đã ghi rõ | Baseline chuẩn BLOCKED; probe riêng có thể Applied trên B=2/1, không biến B thành A hoặc được ghi PASS cho baseline chuẩn |
| CD-12 | Có receipt, snapshot và identity của đúng Run/Step | Đối chiếu toàn bộ hồ sơ trước bàn giao | Mỗi mã có PASS/FAIL/BLOCKED/NOT RUN kèm bằng chứng; chỉ ghi PASS cho phần đã quan sát, không dùng ảnh sáng thay kết quả API |

**Cổng dừng:** Không Compile được, thiếu ref/asset bắt buộc hoặc baseline không khớp thì ghi BLOCKED và dừng lượt đó trước command; không thay Actor hoặc nới kiểm tra để lấy số đẹp. Baseline hợp lệ nhưng observed khác Then thì ghi FAIL, giữ receipt và khoanh đúng lời gọi trước khi sửa. Phần chưa chạy giữ NOT RUN; ca DuplicateIdProbe có điều kiện nới lỏng phải lưu riêng, không được dùng để công nhận fixture chuẩn đã đạt.

### 11.2. Mẫu hồ sơ đầu ra

Sau khi tự chạy, bàn giao map/class/driver path và bảng kết quả. Một manifest tham chiếu trước khi chạy có thể là:

```json
{
  "fixture": "CastDesk",
  "map": "/Game/CastDesk/L_CastDesk",
  "driverClass": "/Game/CastDesk/BP_CastDeskDriver",
  "targetClasses": {
    "parent": "/Game/CastDesk/BP_GalleryUnit",
    "specific": "/Game/CastDesk/BP_AccentStand",
    "child": "/Game/CastDesk/BP_CompactAccentStand",
    "unrelated": "/Game/CastDesk/BP_DecoyPlate"
  },
  "dataAssets": {
    "resultEnum": "/Game/CastDesk/E_CastDeskResult",
    "caseEnum": "/Game/CastDesk/E_CastDeskCase",
    "snapshotStruct": "/Game/CastDesk/ST_AccentSnapshot",
    "receiptStruct": "/Game/CastDesk/ST_CastDeskReceipt"
  },
  "instanceIds": {
    "Parent_P": "P01",
    "Stand_A": "A01",
    "Stand_B": "B01",
    "Compact_C": "C01",
    "Decoy_D": "D01"
  },
  "expectedR1": {
    "requestCount": 8,
    "castSucceeded": 5,
    "applied": 3,
    "unchanged": 1,
    "outOfRange": 1,
    "typeMismatch": 2,
    "invalidTarget": 1,
    "finalA": {"level": 2, "revision": 1},
    "finalB": {"level": 1, "revision": 1},
    "finalC": {"level": 3, "revision": 1}
  },
  "expectedR2": {
    "firstResult": "IdentityMismatch",
    "firstResolvedId": "B01",
    "finalA": {"level": 1, "revision": 1},
    "finalB": {"level": 3, "revision": 1},
    "finalC": {"level": 0, "revision": 0}
  },
  "expectedR3": {
    "results": ["Locked", "Applied", "NotReady", "Applied", "IdentityMismatch"],
    "castSucceeded": 5,
    "applied": 2,
    "finalA": {"level": 2, "revision": 2, "ready": true, "locked": false},
    "finalB": {"level": 0, "revision": 0},
    "finalC": {"level": 0, "revision": 0}
  },
  "expectedR3PrioritySeparateBaseline": {
    "ready": false,
    "locked": true,
    "newLevel": 9,
    "result": "NotReady",
    "finalA": {"level": 0, "revision": 0}
  },
  "expectedR4SeparateCopy": {
    "BUnitId": "A01",
    "standardPrepareBaseline": "BLOCKED",
    "relaxedProbe": {
      "targetInstance": "Stand_B",
      "expectedId": "A01",
      "result": "Applied",
      "finalA": {"level": 0, "revision": 0},
      "finalB": {"level": 2, "revision": 1}
    }
  },
  "expectedR5": {
    "probeResultsInOrder": ["Matched", "Matched", "WrongType", "WrongType", "WrongType", "InvalidObject"],
    "allStandStates": {"level": 0, "revision": 0},
    "missingProbeMeshAsset": "BLOCKED"
  },
  "expectedEmptyReceipt": {
    "castSucceeded": false,
    "sameObject": false,
    "hasSnapshot": false,
    "resolvedId": "None",
    "accentLevel": -1,
    "revision": -1
  },
  "expectedR6": {
    "applyAfterFailedSelection": "InvalidTarget",
    "finalA": {"level": 1, "revision": 1},
    "finalB": {"level": 2, "revision": 1},
    "finalC": {"level": 0, "revision": 0}
  },
  "observed": null,
  "runStatus": {
    "CD-R1": "NOT RUN",
    "CD-R2": "NOT RUN",
    "CD-R3": "NOT RUN",
    "CD-R3PrioritySeparateBaseline": "NOT RUN",
    "CD-R4DuplicateIdSeparateCopy": "NOT RUN",
    "CD-R5": "NOT RUN",
    "CD-R6": "NOT RUN"
  },
  "acceptanceObserved": null,
  "handoffStatus": "NOT RUN"
}
```

Trong hồ sơ thật, ghi engine version và phiên bản fixture cùng các observed lấy từ thực hành. Manifest không chứa khóa bí mật hoặc đường dẫn tài khoản cá nhân. Nếu bạn dùng asset khác Cube mặc định, ghi rõ khác biệt đó thay vì giấu trong ảnh.

### 11.3. Vì sao chọn thiết kế này?

1. **Seam nhận Actor rộng:** mô phỏng nơi caller chưa biết capability. Khi đã biết receiver cụ thể, nhận typed reference rõ hơn downcast thừa.
2. **Một API ghi state:** cast chỉ mở khả năng gọi; Ready/Locked/range vẫn do target quyết định. Driver không Set biến riêng để bypass.
3. **A/B/C và các đối chứng:** hai instance cùng class phát hiện gọi nhầm Target; child C kiểm kế thừa; Parent/Decoy/None tách các kiểu thất bại.
4. **Receipt mới, baseline riêng:** nhánh lỗi không mang snapshot cũ, Revision giải thích được bằng lệnh Applied, không cần cố định frame rate.

### 11.4. Khi nên đổi cách giao tiếp

Nếu một receiver luôn được cấp một BP_AccentStand cụ thể và đó là phần được chấp nhận của thiết kế, nhận thẳng typed reference thường rõ hơn nhận Actor rồi cast ở mỗi node gọi.

Nếu nhiều class không cùng họ hàng đều cần khả năng “đặt mức nhấn” nhưng làm khác nhau, một Interface với kết quả rõ ràng có thể hợp lý hơn chuỗi Cast To Stand, Cast To Panel, Cast To Light. Interface không tự chọn đúng instance và cũng cần xử lý object không hỗ trợ hợp đồng.

Nếu nhiều listener chỉ cần biết một thay đổi đã được chấp nhận, một dispatcher có thể phục vụ thông báo. Đừng đổi request cần kết quả đồng bộ thành một broadcast rồi đoán rằng listener đã thành công.

Không xếp hạng “cast luôn xấu” hay “Interface miễn phí”. Bài chưa đo dependency hoặc thời gian; cần phép đo riêng cho quyết định đó.

Tài liệu [Blueprint Communication Usage](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6) phân loại các phương thức. Quyết định typed reference/Interface/dispatcher ở đây xuất phát từ hợp đồng của fixture, không phải một bảng xếp hạng chung.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Điều cần kiểm tra và hệ quả | Cách sửa, rồi xác minh |
|---|---|---|
| Cast luôn thất bại với một bệ trông đúng | Mesh không nói class; có thể là Decoy hoặc parent, nên nguồn hiện tại không mở API cần gọi | Đọc Parent Class/class thực tế, thử đúng reference A và ca Decoy riêng |
| Cast thành công nhưng bệ khác đổi | AsStand không được dùng làm Target hoặc nguồn ref chọn nhầm instance; lệnh hợp lệ về kiểu vẫn sửa nhầm state | Theo dây Target của command, chạy R2 và xem A/B đối chứng |
| Tham chiếu None bị báo sai lớp | Graph gộp missing reference và incompatible type vào một tên lỗi | Tách IsValid theo chính sách bài; ghi InvalidTarget trước cast |
| Dùng class pin làm instance | Caller có lớp để tạo, chưa có object trong scene; graph có thể không nối được | Lấy instance qua reference được cấp hoặc kết quả spawn hợp lệ, không ép nối sai loại |
| Cast xong vẫn không thấy function | Function nằm ở class khác, private hoặc bạn đang kéo từ pin sai | Kéo từ As đúng class, kiểm API/access và Compile các class liên quan |
| Locked mà vẫn hiện “thành công” | Driver dùng bCastSucceeded làm kết quả nghiệp vụ, khiến phần nhìn báo đã áp dụng dù API từ chối và state không đổi | Hiển thị enum từ TrySetAccentLevel; chạy R3 Locked/NotReady |
| Mức không đổi nhưng Revision tăng | Nhánh Unchanged đi qua đường Applied; số Revision không còn phản ánh lần thay đổi được chấp nhận | Return trước Set/Increment, chạy R1 bước7 và so Revision |
| Chọn Decoy thất bại nhưng Apply sửa A | CachedStand chưa bị xóa trước lần chọn mới | Clear cache đầu Select, chạy R6 và xác nhận bước4 InvalidTarget |
| Receipt lỗi vẫn có ID của lần trước | Member receipt được dùng lại mà không reset hoặc đọc output impure cũ; báo cáo gán nhầm snapshot cũ cho một lời gọi thất bại | Local mặc định mới mỗi lời gọi, bHasSnapshot=false ở invalid/type mismatch |
| Cùng ID nên tưởng cùng object | ID bị gán trùng; kiểm dữ liệu không chứng minh identity | Chặn baseline ID trùng, dùng object equality và kiểm đúng source ref |
| Chờ sau cast rồi gọi không kiểm lại | Reference/state có thể thay đổi trong khoảng chờ | Dùng cổng áp dụng tại thời điểm cuối, token/owner cho tác vụ chờ; không tái dùng giấy phép từ quá khứ |

Bảng không khuyên xóa asset hoặc ép sửa parent trong dự án thật. Khi không biết nguồn reference do hệ thống nào sở hữu, dừng và ghi lại đường cấp trước khi thay đổi class.

## 13. Bài thực hành

Làm các bài sau bằng dữ kiện ngay trong từng đề. Không cần chạy các ca CastDesk trước để biết đáp án suy luận. Khi thực hành trong Unreal, phần quan sát vẫn cần được ghi riêng.

### Bài 1. Phân loại cây class

Có cây `Actor → BP_BaseExhibit → BP_LevelStand → BP_SmallStand`; `BP_FlatSign` kế thừa Actor độc lập. Các reference đều đang dùng được:

- X trỏ instance BP_BaseExhibit.
- Y trỏ instance BP_LevelStand.
- Z trỏ instance BP_SmallStand.
- W trỏ instance BP_FlatSign.

Với từng reference, dự đoán Cast To BP_BaseExhibit và Cast To BP_LevelStand thành công hay thất bại. Giải thích tại sao Z đi qua một cast mà X không qua, dù cả hai có thể dùng cùng mesh Cube.

### Bài 2. Không nhầm Cast với Applied

Một bệ đúng lớp có baseline Level0, Revision0, Ready=true, Locked=false. API kiểm theo thứ tự Ready → Locked → range[0,3] → bằng mức → Applied. Driver không có mismatch ID.

Thực hiện nối tiếp NewLevel=2, NewLevel=2, NewLevel=-1, rồi đặt Locked=true và gọi NewLevel=3. Mọi lần đều truyền cùng instance dùng được. Điền Result, bCastSucceeded và Level/Revision sau mỗi bước. Có bao nhiêu cast thành công, bao nhiêu Applied?

### Bài 3. Chọn nhầm nhưng đúng kiểu

A và B là hai instance cùng class chuyên biệt, ID A01 và B01, state mỗi cái 0/0. Hàm nhận TargetActor, ExpectedId và NewLevel; sau cast thành công nó đọc ID rồi chặn mismatch trước API.

Caller truyền B, ExpectedId=A01, NewLevel=3; sau đó truyền A, ExpectedId=A01, NewLevel=1. Dự đoán hai receipt và state cuối A/B. Nếu bỏ cổng ID thì bước đầu có thể sửa gì? Phép cast có làm sai không?

### Bài 4. Điều tra target cũ

Graph Select chỉ gán Cached khi cast thành công, không clear trên lỗi. Cache ban đầu None. Chọn A thành công; áp mức1. Chọn Decoy thất bại; áp mức3. API của A cho phép cả1 và3.

Mô tả state A cuối nếu Apply gọi thẳng Cached; nêu lỗi thiết kế. Viết lại hợp đồng Select tối thiểu để lần chọn thất bại không dùng target cũ. Đưa một assertion cụ thể cho ca sau khi sửa.

### Bài 5. Chọn kiểu hợp đồng phù hợp

Ba tình huống độc lập:

1. Controller chỉ được phép điều khiển một instance BP_TicketPanel được cấp khi khởi tạo.
2. Một kết quả overlap đã được lọc theo kênh nhưng có thể là Actor khác nhau; riêng nhánh chức năng này cần API của BP_TicketPanel.
3. Cửa, bảng thông tin và đèn từ các nhánh class không liên quan đều cần phản hồi “CanUse/TryUse” có kết quả, mỗi loại làm khác nhau.

Chọn typed reference, cast có xử lý thất bại hoặc Interface cho từng tình huống. Nêu một điều mà lựa chọn đó **không tự bảo đảm**.

### Bài 6. Đọc một báo cáo thiếu bằng chứng

Một người báo: “Có object hợp lệ và Cast=true, vậy đã đổi đúng bảng. Tôi chỉ chụp ảnh một bảng sáng; không ghi reference đầu vào, ID hay result API. Lệnh thực tế trả Locked. Trước đó Driver từng chọn A, lần này người dùng chọn B.”

Tách các điều đã biết, điều chưa chứng minh và kết luận sai. Đề xuất ba bằng chứng tối thiểu cần bổ sung để xác nhận một lệnh đúng instance được áp dụng, không yêu cầu họ ghi log mỗi frame.

<details>
<summary>Gợi ý đối chiếu sáu bài thực hành</summary>

**Bài 1.** Cast BaseExhibit: X/Y/Z thành công, W thất bại. Cast LevelStand: Y/Z thành công, X/W thất bại. Z là class con của LevelStand nên đáp ứng kiểm tra; X chỉ là parent. Mesh không thiết lập quan hệ kế thừa hoặc thêm API.

**Bài 2.** Lần1 Applied, Cast=true, state2/1. Lần2 Unchanged, true, state2/1. Lần3 OutOfRange, true, state2/1. Lần4 Locked, true, state2/1. Có4 cast thành công nhưng1 Applied. Giá trị ngoài range hoặc gate khóa là quyết định nghiệp vụ, không làm object đổi class.

**Bài 3.** Bước1 IdentityMismatch, Cast=true, snapshot B01=0/0; không sửa cả A lẫn B. Bước2 Applied trên A, snapshot A01=1/1. Cuối A1/1, B0/0. Bỏ cổng ID thì B có thể nhận mức3 dù ý định caller là A. Cast vẫn đúng, vì reference B thực sự là instance đúng class.

**Bài 4.** Với graph lỗi, A đi từ0/0 sang1/1 rồi3/2. Lần chọn Decoy thất bại không thay cache nên Apply tiếp tục gọi A. Sửa Select bằng clear cache và kết quả lỗi mặc định ngay đầu hàm, kiểm Candidate, chỉ gán cache ở nhánh cast hiện tại thành công. Assertion: sau Select(Decoy), Cached=None; Apply trả InvalidTarget/NoSelection theo hợp đồng và A vẫn1/1.

**Bài 5.** (1) Typed BP_TicketPanel reference: hợp đồng đã biết rõ receiver; vẫn cần đúng instance và validity/readiness. (2) Cast đến BP_TicketPanel với nhánh Invalid/Failed rõ: nguồn rộng, capability cụ thể; không bảo đảm overlap chọn đúng target theo ý định hoặc command được nhận. (3) Interface chung với kết quả cụ thể: nhiều class độc lập đáp ứng cùng hợp đồng; vẫn cần reference và xử lý object không hỗ trợ/không sẵn sàng, không coi việc gửi Message là Applied.

**Bài 6.** Biết rằng đã có một object dùng được ở mốc kiểm và nó qua phép kiểm class; API đã từ chối với Locked. Chưa chứng minh object đó là B, state nào đổi hay ảnh có cùng thời điểm. Kết luận “đã đổi đúng bảng” sai. Bổ sung receipt của đúng lời gọi gồm Target identity/ExpectedId/ResolvedId, enum result cùng before/after snapshot Revision, và đối chứng A/B với mốc Run/Step. Với Locked đúng hợp đồng, tiêu chí là state không đổi, không phải ảnh sáng.

</details>

## 14. Câu hỏi tự kiểm tra

1. Đầu vào Object của node Cast là instance đang có hay class cần được tạo?
2. Một reference Actor trỏ tới BP_AccentStand có làm instance đó mất API chuyên biệt không? Vì sao graph chưa gọi được API đó trực tiếp?
3. Parent instance có tự qua cast sang child không? Child của child có thể qua cast sang parent trung gian không?
4. Cast=true có chứng minh đúng A thay vì B, Ready=true và Result=Applied không?
5. Tại sao RequestAccent khởi tạo receipt local mới ở mỗi lời gọi và dùng bHasSnapshot?
6. Nếu lần chọn target mới thất bại, một typed reference lưu từ lần cũ có tự bị thay thế không?
7. Một Static Mesh asset có thể là object dùng được mà vẫn không phải Actor chuyên biệt không?
8. Khi nào nên nhận typed reference thay vì nhận Actor rồi cast; khi nào Interface giúp tránh chuỗi tên lớp?

<details>
<summary>Gợi ý trả lời tám câu tự kiểm tra</summary>

1. Là object reference mà caller đã có. Cast không phải Spawn hoặc một lệnh tìm trong Level.
2. Không. Lớp thực tế vẫn giữ hành vi; kiểu khai báo rộng chỉ giới hạn những gì graph biết chắc. Cast kiểm tra thêm khả năng trước khi dùng pin typed.
3. Parent không tự qua downcast nếu object không thuộc lớp con. Child sâu hơn vẫn có thể qua cast sang parent trung gian vì kế thừa nhánh đó.
4. Không. Nó kiểm tra class của object được truyền. Identity, readiness và kết quả lệnh là các cổng riêng.
5. Để nhánh lỗi không mang dữ liệu cũ; bHasSnapshot phân biệt số -1 sentinel với state đã đọc từ target cụ thể.
6. Không. Cached variable có quy tắc ghi riêng; cần clear/invalidate theo hợp đồng, không giả định Cast Failed tự xóa biến ngoài node.
7. Có. Validity và class là hai câu hỏi; asset hợp lệ không tự có các Component hoặc state của Actor scene.
8. Dùng typed khi receiver cụ thể là hợp đồng đã được chấp nhận và cấp rõ. Dùng Interface khi các class không liên quan cần cùng khả năng có định nghĩa; cả hai vẫn cần đúng instance và xử lý thất bại/readiness.

</details>

## 15. Checklist nghiệm thu và giới hạn cần giữ

- [ ] Đọc được cây parent/child thực tế từ asset, không suy theo mesh, tên hoặc vị trí.
- [ ] Gán đầy đủ các reference fixture và xác nhận A/B/C là ba object khác nhau.
- [ ] Mở baseline bằng lệnh rõ ràng, không dùng Delay để đoán readiness.
- [ ] Nối TargetActor thật vào Object của Cast và dùng AsStand hiện tại làm Target của command.
- [ ] Ghi riêng InvalidTarget, TypeMismatch, IdentityMismatch và enum do API chuyên biệt trả về.
- [ ] Mọi receipt mới bắt đầu với bHasSnapshot=false và sentinel, không tái dùng snapshot cũ.
- [ ] R1 có5 cast thành công nhưng chỉ3 Applied; các số còn lại khớp từng dòng.
- [ ] R2 chứng minh đúng kiểu nhưng sai instance không tự được chấp nhận theo ExpectedId.
- [ ] R3 chứng minh Ready/Locked/range và Revision thuộc hợp đồng API, không thuộc phép cast.
- [ ] R5 kiểm asset hợp lệ và Actor con mà không thay state của các bệ.
- [ ] R6 xóa cache ngay khi bắt đầu lựa chọn mới, Apply sau lựa chọn thất bại không sửa target cũ.
- [ ] Các lượt thử độc lập, duy nhất chuỗi bước trong một lượt mới được cộng dồn.
- [ ] Bàn giao expected và observed riêng; phần chưa chạy giữ NOT RUN.
- [ ] Quyết định typed injection/cast/Interface dựa trên hợp đồng receiver, không theo khẩu hiệu.
- [ ] Không tuyên bố đã đo hiệu năng, đã hỗ trợ mạng hay đã kiểm chứng vòng đời async từ bàn thử đồng bộ này.

Cast là một cổng giữa nguồn reference và API; giữ cả đường nhận/từ chối và bằng chứng của từng lời gọi.

## Tài liệu tham khảo

Nội dung khái niệm được đối chiếu UE5.6; API khác phiên bản được ghi riêng. CastDesk và số liệu là thiết kế tự chứa, chưa chạy Unreal.

- [Casting Quick Start — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/casting-quick-start-guide-in-unreal-engine?application_version=5.6): reference và khả năng chuyên biệt.
- [Communication Usage — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communication-usage-in-unreal-engine?application_version=5.6): các kiểu giao tiếp.
- [Variables — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): kiểu reference và thuộc tính biến.
- [Functions — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/functions-in-unreal-engine?application_version=5.6): access, inputs/outputs, pure/impure.
- [Object Handling — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6): class, cast và reference.
- [Implement Interface — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/implementing-blueprint-interfaces-in-unreal-engine?application_version=5.6): triển khai hợp đồng chung.
- [Blueprint Best Practices — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine?application_version=5.6): local/member và hành vi dùng lại.
- [Is Valid — API5.9](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid): điều kiện object dùng được.
- [Cast To Object — API5.9](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Casting/CastToObject): các pin có exec.
- [Cast To PlayerStart — API5.9](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Casting/CastToPlayerStart): kiểm instance theo class.
