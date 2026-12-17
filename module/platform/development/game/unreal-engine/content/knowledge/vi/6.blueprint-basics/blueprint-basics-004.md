# Tổ chức dữ liệu bằng array, map, set và cấu trúc tùy chỉnh

> **Trọng tâm bài học:** Chọn Array, Map, Set và Struct theo câu hỏi dữ liệu, rồi kiểm chứng danh tính, thứ tự và nguồn ghi bằng cùng một fixture. **Nguyên tắc cốt lõi:** Kiểm đầu vào trên vùng tạm trước khi công bố, phân biệt copy với nguồn và đọc lại đúng container sau cập nhật; một Set không trùng hay một ảnh danh sách đúng không tự chứng minh cả phiên nhất quán.

Một tủ quà lưu niệm trong trò chơi cần hiện các gian theo thứ tự người thiết kế chọn, tìm nhanh gian bằng mã, ghi nhận gian đã nhận quà và giữ các thuộc tính của một gian đi cùng nhau. Bốn yêu cầu nghe gần giống nhau nhưng không nên bị nhét vào cùng một danh sách rồi giải quyết bằng những index ghi nhớ từ trước.

Bài học xây dựng **ExhibitLedger**, một bàn thử Blueprint quản lý số tờ giới thiệu ở ba gian trưng bày. Không cần tải asset bên ngoài, viết C++ hoặc làm giao diện hoàn chỉnh. Đầu ra chính là một mô hình dữ liệu, các function có hợp đồng rõ ràng và bảng đối chiếu trước/sau. Các giá trị mong đợi bên dưới được suy ra từ luật của fixture; chúng không phải kết quả đã chạy trong Unreal Engine.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chọn Array cho một trình tự, Map cho quan hệ khóa–giá trị, Set cho quan hệ thuộc/không thuộc và Struct cho một bản ghi nhiều trường.
- Định nghĩa mã nhận diện khác với nhãn hiển thị, rồi dùng cùng một kiểu mã xuyên qua các container.
- Đọc phần tử có kiểm tra index hoặc khóa; phân biệt dữ liệu rỗng hợp lệ với kết quả không tìm thấy.
- Thực hiện chu trình lấy bản sao, sửa bản ghi cục bộ, ghi trở lại đúng container và đọc lại nguồn.
- Giữ thứ tự trình bày độc lập với thứ tự duyệt Map/Set, kiểm tra dữ liệu đầu vào trước khi công bố trạng thái mới.
- Tạo một bộ thử có ca trùng, thiếu, rỗng và hai instance độc lập; ghi bằng chứng mà không nhầm bản sao chụp với nguồn đang hoạt động.

## 1. Đặt câu hỏi dữ liệu trước khi chọn container

| Câu hỏi của ExhibitLedger | Hợp đồng dữ liệu | Lựa chọn trong bài |
|---|---|---|
| Gian nào xuất hiện trước? | Trình tự mã có chủ đích | Array `ShelfOrder` |
| Gian E02 còn bao nhiêu tờ? | Mã gắn với một bản ghi | Map `Catalog` |
| Đã nhận tờ ở E02 chưa? | Thuộc/không thuộc tập | Set `VisitedIds` |
| Một gian gồm những thuộc tính nào? | Các trường liên quan đi cùng nhau | Struct `ST_ExhibitRow` |
| Nhận thành công theo thứ tự nào? | Lịch sử theo thời điểm chấp nhận | Array `ClaimOrder` |

Một Array chứa Struct có thể giải một mô hình nhỏ; không cần dùng cả ba container trong mọi tính năng. Bàn thử dùng cả ba để làm rõ ba hợp đồng khác nhau: trình tự, định danh và tính duy nhất. Với ba gian, lý do dùng Map là API nhận mã, không phải một tuyên bố hiệu năng chưa đo.

Chỉ ra nguồn của từng sự thật: Catalog giữ Stock đang hoạt động; ShelfOrder giữ thứ tự thiết kế; VisitedIds và ClaimOrder giữ lịch sử phiên; snapshot trả về chỉ là dữ liệu đọc. `Expected` trong bài là dự đoán, còn `Observed` phải đến từ lần thực hành. Nếu mọi bản sao cùng được phép ghi lại lẫn nhau, bạn sẽ không biết nguồn nào đúng khi lỗi xuất hiện.

## 2. Struct: thiết kế một bản ghi có ý nghĩa

Struct gom các trường liên quan thành một giá trị có kiểu; nó không tự kiểm dữ liệu, tạo giao dịch hoặc lưu game. Tạo Structure asset `/Game/ContainerLab/Data/ST_ExhibitRow` trong vùng thử riêng. Tên menu có thể khác theo bản Editor; tìm loại Structure, không tạo Blueprint Class rồi đổi tên để thay thế.

| Trường | Kiểu Blueprint | Ý nghĩa | Điều kiện của fixture |
|---|---|---|---|
| `Id` | Name | Mã ổn định của gian | Khác None, ví dụ E01 |
| `DisplayName` | Text | Nhãn người chơi đọc | Không dùng làm khóa |
| `Stock` | Integer | Số tờ còn lại | 0 đến Capacity |
| `Capacity` | Integer | Giới hạn chứa | 0 đến 100 |

Giới hạn 100 là luật của fixture, không phải giới hạn container. Pin có kiểu Integer vẫn nhận được số âm; điều kiện `0 <= Stock <= Capacity <= 100` phải được kiểm ở cổng cấu hình và cập nhật. Không tự sửa số âm thành 0 rồi báo đầu vào hợp lệ.

Name dành cho mã; Text dành cho nhãn có thể bản địa hóa. Đổi nhãn không được đổi danh tính. Không dùng biến thể hoa/thường của Name để làm hai mã khác nhau; bài luôn dùng mã chuẩn E01/E02/E03.

### 2.1. Tạo, đọc và sửa một bản ghi

- `Make ST_ExhibitRow` tạo giá trị từ các trường.
- `Break ST_ExhibitRow` hoặc Split Struct Pin giúp đọc từng trường.
- `Set Members in ST_ExhibitRow` sửa các trường được expose trên node của Struct được đưa vào nó.

Không nhầm thao tác trên LocalRow với thao tác trên nơi lưu Row. Quy trình cập nhật của bài là lấy Row, gán vào biến cục bộ, đổi Stock, ghi lại đúng khóa/index và đọc nguồn sau đó. Khi dùng Set Members chỉ expose Stock; khi dùng Make hãy nối đủ cả bốn trường. Để mặc định những trường còn lại có thể làm nhãn rỗng hoặc Capacity về 0.

Fixture không đặt Actor/Widget/Texture reference trong Row, để phép copy dễ quan sát. Nếu thêm Object Reference, copy Struct vẫn có thể trỏ cùng object; Actor không được nhân bản theo. [Struct Variables, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6) mô tả các công cụ đọc/sửa này; luật hợp lệ và nguồn ghi là thiết kế của bạn.

## 3. Array: vị trí có thứ tự nhưng không phải danh tính vĩnh viễn

Array lưu chuỗi phần tử cùng kiểu. `ShelfOrder` là Array of Name:

```text
ShelfOrder = [E02, E01, E03]
Index           0    1    2
Length = 3
```

E02 phải xuất hiện trước E01, nhưng không vì vậy mà E02 là phần tử 0 của mọi container khác. Index hợp lệ là 0,1,2; Length=3 không phải index cuối. Array rỗng không có index hợp lệ.

Tạo function `TryGetShelfId(Index)` của riêng bài: kiểm Is Valid Index trước; false trả Found=false/Id=None; true mới Get a copy và trả Found=true/Id. Caller xét Found trước khi dùng mã. Đừng giữ một index qua các lần cấu trúc danh sách thay đổi rồi coi nó vẫn nhận diện cùng gian.

### 3.1. Phép xóa nhỏ làm lộ sự khác biệt

Chỉ sửa bản sao cục bộ ScratchOrder:

| Bước | ScratchOrder | Index 1 |
|---|---|---|
| Sao baseline | E02,E01,E03 | E01 |
| Remove Index 0 | E01,E03 | E03 |
| Insert E02 tại 0 | E02,E01,E03 | E01 |

Nếu ý định chọn cùng gian E01, lưu SelectedId rồi tìm vị trí hiện tại. Nếu ý định chọn vị trí thứ hai bất kể gian nào, lưu index có thể đúng. Phải chọn hợp đồng, không để thao tác trên Array quyết định ngầm.

`ShelfOrder` do designer cấp, `ClaimOrder` do các lần nhận thành công nối vào. Nhận E01 rồi E02 cho ClaimOrder=[E01,E02], trong khi ShelfOrder vẫn [E02,E01,E03]. Cả hai đúng vì trả lời câu hỏi khác nhau.

[TArray UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/array-containers-in-unreal-engine?application_version=5.6) giải thích mô hình chuỗi ở tầng C++; node Blueprint vẫn cần được đối chiếu riêng theo kiểu pin của graph.

## 4. Map: tra theo khóa, tách tồn tại khỏi giá trị

Catalog là Map có Key kiểu Name và Value kiểu ST_ExhibitRow. Bảng sau chỉ là cách viết dễ đọc, không cam kết thứ tự duyệt Map:

| Key | Value.Id | DisplayName | Stock | Capacity |
|---|---|---|---:|---:|
| E01 | E01 | Mây | 3 | 5 |
| E02 | E02 | Sóng | 2 | 4 |
| E03 | E03 | Lá | 0 | 3 |

### 4.1. Giữ cờ tìm thấy, không đoán từ Stock

Map Find trả Value và Boolean tìm thấy. Không thấy khóa thì Value mặc định không phải một Row mới được đăng ký trong nguồn.

| Truy vấn baseline | Found | Cách diễn giải |
|---|---:|---|
| E03 | true | Row tồn tại, Stock=0: hết tờ |
| E99 | false | Không có Row; không dùng Stock mặc định để báo hết tờ |

Recipe: Find theo RequestedId, chụp Found và gán Value vào LocalRow; false thì return UnknownId, true mới kiểm Row.Id/Stock. Trong lệnh thay đổi nguồn, các biến có tên tạo mốc quan sát rõ hơn việc nối một output pure qua nhiều thời điểm rồi đoán đó là một snapshot duy nhất.

### 4.2. Thêm cùng Key là thay Value, không tạo khóa trùng

Nếu Catalog có E02, Add(E02, Row mới) thay Value của E02; Length không tăng vì gọi Add lần nữa. Vì vậy:

- Nạp cấu hình phải kiểm Id trùng trước Add, không để hàng cuối âm thầm thắng.
- Cập nhật Stock tự Find Row hiện tại, sửa bản sao rồi Add cùng Key có chủ đích.
- Đăng ký gian mới là API khác, không tự làm trong TryClaim khi Find thất bại.

Bài không dựa vào Boolean “chèn mới” của Add. API Map Add hiện hành chỉ nối exec qua thao tác; một số tài liệu cũ mô tả output khác, nên kiểm pin bản cài trước khi dùng. [Map Add](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Map/Add) và [Map Find](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Map/Find) được tra ở tài liệu 5.9 hiện hành; hợp đồng nguồn/đích của bài không phụ thuộc layout node giống ảnh cũ.

### 4.3. Key và Id trong Value cần khớp

Fixture giữ Id trong Row để snapshot mang danh tính, nên phải giữ `Catalog[Key].Id == Key`. Engine không tự thực thi luật này. API nhận tờ tự Find Row rồi chỉ sửa Stock, không nhận một Row tùy ý từ caller. Nếu không cần Id lặp trong Value, thiết kế khác có thể bỏ nó và truyền Key cùng Row ở ranh giới đọc.

## 5. Set: tính duy nhất không đồng nghĩa với lịch sử

VisitedIds là Set of Name. Tên biến trong fixture có nghĩa cụ thể: những gian đã nhận tờ **thành công trong phiên**. Đến gian hết tờ không ghi vào Set. Nếu sản phẩm cần “đã nhìn thấy”, hãy tạo một trạng thái khác thay vì đổi nghĩa giữa chừng.

Với tập {E02,E01}, Contains Item E02=true, E03=false; Add E02 lần nữa không tạo phần tử thứ ba. Length=2 không cho biết mã nào đến trước. Set cũng không hoàn tác Stock đã bị giảm sai ở nơi khác; lệnh phải kiểm membership trước cập nhật.

### 5.1. To Array không sắp xếp cho bạn

Muốn hiện dấu đã nhận theo gian, duyệt ShelfOrder, Find Catalog theo Id rồi kiểm VisitedIds.Contains(Id). Muốn hiện lịch sử, duyệt ClaimOrder. Không lấy phần tử 0 của Set.ToArray làm “lần nhận đầu”. [TSet UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/set-containers-in-unreal-engine?application_version=5.6) và [To Array, UE 4.27](https://dev.epicgames.com/documentation/unreal-engine/to-array?application_version=4.27) làm rõ giới hạn thứ tự ở hai tầng tài liệu.

Fixture dùng Set cho membership và Array cho chronology, nên sau mỗi lệnh phải giữ: ClaimOrder không trùng; các mã trong nó đúng bằng VisitedIds; Length hai phía bằng nhau; mọi mã lịch sử có trong Catalog. Chỉ một lệnh đồng bộ được sửa cả hai, không có callback ngoài xen giữa. Reset thành công bắt đầu phiên mới và xóa cả hai; bài chưa có API xóa gian giữa phiên.

## 6. Sản phẩm mẫu: đặc tả ExhibitLedger

Bàn thử chỉ quản lý dữ liệu. Bạn có thể thêm phần nhìn sau khi các bảng đạt, nhưng một chiếc tủ 3D đẹp không thay cho việc đọc lại Stock và lịch sử.

### 6.1. Asset và lớp thử

Trong một dự án thực hành hoặc bản sao an toàn, tạo vùng riêng:

```text
/Game/ContainerLab/
    Data/ST_ExhibitRow
    Data/ST_ClaimReceipt
    Data/E_ClaimResult
    Blueprints/BP_ExhibitLedger
    Maps/L_ExhibitLedger
```

`BP_ExhibitLedger` kế thừa Actor, không cần Mesh. Tắt Tick của Actor cho bàn thử; mọi lệnh được bộ điều khiển gọi theo thứ tự xác định. Đặt hai instance trong Level, đổi Actor label thành `Ledger_A` và `Ledger_B`. Hai instance là đối chứng trạng thái riêng, không phải hai nguồn cùng ghi vào một Catalog.

Tạo Enum `E_ClaimResult` với các giá trị:

`NotReady`, `InvalidId`, `UnknownId`, `AlreadyVisited`, `OutOfStock`, `Accepted`, `InvalidState`.

Tạo `ST_ClaimReceipt`:

| Trường | Kiểu | Mục đích |
|---|---|---|
| `RequestNo` | Integer | Số thứ tự yêu cầu trong phiên |
| `RequestedId` | Name | Mã caller gửi |
| `Outcome` | E_ClaimResult | Kết quả đã xác định |
| `HasRow` | Boolean | Có bản ghi hợp lệ để diễn giải Stock không? |
| `StockBefore` | Integer | Số lượng trước lệnh, chỉ diễn giải khi HasRow=true |
| `StockAfter` | Integer | Số lượng sau lệnh, chỉ diễn giải khi HasRow=true |

Receipt mô tả một lệnh. Nó không phải nguồn tồn kho. Caller không sửa receipt rồi đưa ngược lại để yêu cầu engine cập nhật Catalog.

### 6.2. Biến của BP_ExhibitLedger

| Biến | Kiểu | Nguồn/khởi đầu |
|---|---|---|
| `SeedRows` | Array of ST_ExhibitRow | Cấu hình; ba Row trong bảng dưới |
| `SeedOrder` | Array of Name | Cấu hình: E02, E01, E03 |
| `Catalog` | Map Name → ST_ExhibitRow | Runtime, bắt đầu rỗng |
| `ShelfOrder` | Array of Name | Runtime, bắt đầu rỗng |
| `VisitedIds` | Set of Name | Runtime, bắt đầu rỗng |
| `ClaimOrder` | Array of Name | Runtime, bắt đầu rỗng |
| `RequestNo` | Integer | Runtime, 0 |
| `Ready` | Boolean | Runtime, false |

Không expose biến runtime để widget hoặc Level Blueprint tự sửa. Cấu hình Seed có thể Instance Editable trong bàn thử, nhưng biến cấu hình và runtime vẫn là hai biến khác nhau. Runtime chỉ được nạp từ Seed khi lệnh reset thành công.

SeedRows có thứ tự riêng **E01, E02, E03**, khác SeedOrder:

| Seed index | Id | DisplayName | Stock | Capacity |
|---:|---|---|---:|---:|
| 0 | E01 | Mây | 3 | 5 |
| 1 | E02 | Sóng | 2 | 4 |
| 2 | E03 | Lá | 0 | 3 |

Chính sự khác nhau này giúp phát hiện graph vô tình dùng Array SeedRows như thứ tự giao diện.

### 6.3. Hợp đồng của phiên thử

- Mỗi gian cho nhận tối đa một tờ thành công trong một phiên.
- Lệnh được chấp nhận giảm đúng một Stock, thêm mã vào VisitedIds và nối mã vào ClaimOrder.
- Lệnh bị từ chối không đổi ba container đó.
- RequestNo tăng một lần cho mỗi lời gọi `TryClaim`, kể cả bị từ chối. Nó không đếm số lần nhận thành công.
- Mọi lệnh là function đồng bộ, không Delay, không timer, không network và không gọi code bên ngoài trong khi đang thay trạng thái.
- Seed và Stock dùng số nhỏ trong bảng. Không có cộng/trừ không giới hạn hay phép đo hiệu năng trong bài.
- Reset hợp lệ thay cả cấu hình phiên và xóa lịch sử; reset không hợp lệ giữ nguyên trạng thái đang có.

Khả năng nhận lại sau đổi phiên là luật của fixture. Nó không phải cơ chế chống nhận thưởng lặp trên máy chủ và không bảo đảm dữ liệu sống qua tắt ứng dụng.

### 6.4. Luồng xử lý nhìn từ nguồn dữ liệu

```mermaid
flowchart TD
    A[Nhận RequestedId] --> B[Tăng RequestNo và tạo receipt]
    B --> C{Ready?}
    C -- Không --> D[NotReady và không đổi container]
    C -- Có --> E{Id khác None?}
    E -- Không --> F[InvalidId]
    E -- Có --> G[Find Catalog và chụp LocalRow]
    G --> H{Found và Row đúng hợp đồng?}
    H -- Không tìm thấy --> I[UnknownId]
    H -- Dữ liệu sai --> J[InvalidState và dừng cập nhật]
    H -- Hợp lệ --> K{VisitedIds chứa Id?}
    K -- Có --> L[AlreadyVisited]
    K -- Không --> M{Stock lớn hơn 0?}
    M -- Không --> N[OutOfStock]
    M -- Có --> O[Giảm Stock của LocalRow]
    O --> P[Map Add cùng khóa để ghi trở lại]
    P --> Q[Thêm Id vào Set và ClaimOrder]
    Q --> R[Đọc lại và trả Accepted receipt]
```

Sơ đồ mô tả luật của bài, không phải lời hứa giao dịch ACID hay xử lý cạnh tranh. Nếu bổ sung callback, latent operation hoặc máy chủ, phải xem lại ranh giới kiểm tra và cập nhật.

## 7. Nạp cấu hình qua vùng tạm trước khi công bố

Tạo function không Pure:

`ResetFromSeed(Rows: Array<ST_ExhibitRow>, Order: Array<Name>) → Success: Boolean, Error: String`

Trong hợp đồng của bài, Rows và Order là đầu vào chỉ đọc: không nối chúng vào node thay đổi container, dù cách biểu diễn pin của phiên bản đang dùng là gì. Dựng các biến Candidate riêng để kiểm tra. Function này chỉ ghi runtime sau khi kiểm tra xong.

### 7.1. Kiểm từng Row trước khi Add

Dùng các biến cục bộ `CandidateCatalog` và `CandidateOrderIds` kiểu Set of Name. Bắt đầu rỗng. Với mỗi Row trong Rows:

1. `Id == None` thì trả false với Error nêu index và lỗi mã trống.
2. Nếu Stock < 0, Capacity < 0, Stock > Capacity hoặc Capacity > 100, trả false.
3. Nếu CandidateCatalog đã chứa Id, trả false với mã trùng.
4. Chỉ sau các kiểm tra trên mới Add(Id, Row) vào CandidateCatalog.

Bài cho phép danh mục rỗng **khi Order cũng rỗng**. Số Row tối đa là 32 để fixture có giới hạn đầu vào rõ; nếu vượt, từ chối từ đầu. Đây là luật phục vụ bài thực hành, không phải giới hạn Blueprint Map.

Nếu dùng ForEachLoopWithBreak thay vì return trực tiếp từ một function con, giữ một biến cục bộ `ValidationFailed` và Error đầu tiên. Khi đi ra Completed, kiểm cờ đó trước phần commit. Completed của loop không tự có nghĩa mọi Row hợp lệ.

### 7.2. Kiểm Order có đúng tập mã của Catalog

Không chỉ so Length. `[E01, E01, E03]` có độ dài 3 nhưng thiếu E02 và trùng E01.

Sau khi kiểm Rows:

```text
Nếu Length(Order) != Length(CandidateCatalog): fail
ForEach Id trong Order:
    nếu Id == None: fail
    nếu CandidateCatalog không chứa Id: fail
    nếu CandidateOrderIds đã chứa Id: fail
    Add Id vào CandidateOrderIds
Sau vòng lặp và không có lỗi: toàn bộ Order hợp lệ
```

Vì các khóa của CandidateCatalog duy nhất, độ dài bằng nhau, từng Id trong Order tồn tại và Order không trùng, hai phía có đúng cùng tập mã. Không cần lấy Keys của Map rồi giả định hai Array phải có cùng thứ tự.

### 7.3. Commit ở cuối một function đồng bộ

Chỉ khi validation thành công:

```text
Set Catalog = CandidateCatalog
Set ShelfOrder = Order
Clear VisitedIds
Clear ClaimOrder
Set RequestNo = 0
Set Ready = true
Return Success = true, Error = chuỗi rỗng
```

Không gọi dispatcher hoặc widget từ giữa các Set này. Bộ điều khiển chỉ đọc snapshot sau khi function trả về. “Commit” ở đây là tên một ranh giới thiết kế cho graph đồng bộ, không phải cơ chế database do engine tự cấp.

Nếu validation thất bại, không sửa Catalog, ShelfOrder, lịch sử, RequestNo hoặc Ready. Khi chưa có phiên tốt, chúng vẫn ở trạng thái ban đầu. Khi đã có phiên tốt, caller có thể tiếp tục phiên đó và thấy rõ Error của cấu hình bị từ chối; không có nửa danh mục mới trộn với nửa danh mục cũ.

### 7.4. Một kiểm tra thất bại có sức phân biệt

Trên Ledger_A đã khởi tạo tốt, tạo `BadRows` cục bộ bằng SeedRows rồi Add thêm Row Id E02, Stock 4, Capacity 4. Gọi ResetFromSeed(BadRows, SeedOrder).

Kết quả mong đợi: false, Error nêu E02 bị trùng; Catalog vẫn có đúng 3 khóa với Stock E02 bằng giá trị trước lệnh reset. Nếu E02 thành 4, graph đã Add vào nguồn quá sớm hoặc để hàng trùng ghi đè trước khi kiểm tra.

Map ghi đè đúng hợp đồng; function nạp phải giữ luật từ chối mã trùng.

## 8. Viết một lệnh cập nhật có kết quả rõ ràng

Tạo function không Pure:

`TryClaim(RequestedId: Name) → Receipt: ST_ClaimReceipt`

Không đưa Row vào như input để caller tự quyết StockAfter. Không đặt `TryClaim` trong binding UI có thể được đánh giá nhiều lần. Caller gọi một lần cho một ý định, lưu receipt rồi hiển thị kết quả.

### 8.1. Các nhánh trước cập nhật

1. Tăng RequestNo lên 1. Tạo receipt mặc định với số này, RequestedId, HasRow=false, StockBefore=0, StockAfter=0.
2. Nếu Ready=false: Outcome=NotReady, return.
3. Nếu RequestedId=None: Outcome=InvalidId, return.
4. Map Find(Catalog, RequestedId), chụp Found và Value vào biến cục bộ.
5. Nếu Found=false: Outcome=UnknownId, return.
6. Kiểm LocalRow.Id == RequestedId và `0 <= Stock <= Capacity <= 100`. Nếu sai: Outcome=InvalidState, return, không nhận tờ.
7. Khi Row hợp lệ, đặt receipt.HasRow=true, StockBefore=LocalRow.Stock và StockAfter=LocalRow.Stock.
8. Nếu VisitedIds chứa Id: Outcome=AlreadyVisited, return.
9. Nếu LocalRow.Stock == 0: Outcome=OutOfStock, return.

Thứ tự nhánh 8 trước 9 là một lựa chọn về thông điệp. Nếu một gian đã nhận và cũng vừa hết tờ, bài trả AlreadyVisited. Thay thứ tự có thể hợp lý ở sản phẩm khác, nhưng bảng expected phải đổi tương ứng; không để kết quả phụ thuộc vào dây nào thuận tiện nối trước.

Với InvalidState, HasRow giữ false vì không có bản ghi **hợp lệ** để trình bày tồn kho. Nhật ký có thể ghi Error riêng cho dữ kiện bị hỏng, nhưng giao diện không dùng StockBefore mặc định để báo gian hết tờ.

### 8.2. Cập nhật đúng một nơi rồi trả dữ liệu

Nhánh chấp nhận:

```text
Set Members trên LocalRow: Stock = LocalRow.Stock - 1
Map Add:
    Target Map = Catalog
    Key = RequestedId
    Value = LocalRow
Set Add:
    Target Set = VisitedIds
    Item = RequestedId
Array Add:
    Target Array = ClaimOrder
    Item = RequestedId
Find Catalog lần nữa để ghi bằng chứng sau cập nhật
receipt.Outcome = Accepted
receipt.StockAfter = LocalRow.Stock
Return receipt
```

Pin Target Map phải lấy từ biến thành viên Catalog của đúng instance. Đừng đưa một output Map do function trả về vào node rồi tưởng đó là nguồn đang hoạt động. Nếu node yêu cầu tham chiếu container có thể sửa mà graph không nối đúng, dừng và sửa graph thay vì đổi kiểu biến để compiler im lặng.

Bài không phát event bên ngoài trong chuỗi cập nhật. Nếu sau này cần phát OnClaimed, hoàn tất trạng thái trước rồi gửi receipt bất biến cho người nghe. Cần thêm guard nếu người nghe có thể gọi lại vào cùng chức năng và hợp đồng chưa cho phép tái nhập.

### 8.3. Phần nhìn không phải bằng chứng nguồn

Màu nút có thể chưa khởi tạo hoặc được dựng lại. Sau lệnh, đọc Stock, membership và ClaimOrder; một ảnh “đã nhận” không chứng minh cả ba cập nhật đúng.

### 8.4. Kiểm invariant ở ranh giới lệnh

Tạo function `CheckLedger` trả Passed và Error, không chỉnh dữ liệu:

- Catalog và ShelfOrder vẫn có cùng số phần tử và đúng cùng tập mã.
- Mỗi Row hợp lệ và Key khớp Row.Id.
- ClaimOrder không có mã trùng; dùng một Set cục bộ để kiểm.
- Mỗi mã trong ClaimOrder có trong VisitedIds và Catalog.
- Length(ClaimOrder) bằng Length(VisitedIds).

Không biến hàm kiểm thành hàm tự sửa lỗi. Nếu nó thấy lịch sử có E99, thông tin hữu ích nhất là lỗi nào và sau bước nào; xóa E99 âm thầm làm mất bằng chứng nguyên nhân.

## 9. Đọc snapshot và thử phép sao chép có kiểm soát

Tạo function không Pure `GetShelfRows` trả Success, Error và Rows:Array<ST_ExhibitRow>. Ready=false thì trả false/Rows rỗng. Ready=true thì duyệt ShelfOrder, Find từng Id và kiểm Row; nối vào ResultRows cục bộ. Nếu có lỗi, trả false/Rows rỗng và Error, không đưa ra một bảng đã âm thầm bỏ hàng hỏng. Chỉ trả Success=true ở cuối.

Baseline phải cho Rows lần lượt E02 Stock=2, Capacity=4, E01 Stock=3, Capacity=5, E03 Stock=0, Capacity=3. Như vậy thứ tự đến từ ShelfOrder, không từ SeedRows hoặc hash layout. Một function báo cáo có thể chụp thêm Ready, RequestNo, ClaimOrder, VisitedCount sau mỗi lệnh. Đây là mốc logic đồng bộ của fixture, không phải một lời hứa snapshot đa luồng.

### 9.1. Array: sửa copy rồi ghi lại vào đúng Array

Tạo RunArrayCopyProbe chỉ dùng biến cục bộ:

1. GetShelfRows, kiểm Success rồi Set ScratchRows=Rows.
2. Kiểm index 0; Get **a copy** từ ScratchRows[0], gán vào ScratchRow.
3. Set Members của ScratchRow: Stock từ 2 lên 3.
4. Đọc lại ScratchRows[0]: vẫn 2.
5. Set Array Elem vào ScratchRows, Index=0, Item=ScratchRow, Size to Fit=false.
6. Đọc ScratchRows[0]: 3; Find E02 trong Catalog gốc: vẫn 2.

| Mốc | Local Stock | ScratchRows[0] Stock | Catalog E02 Stock |
|---|---:|---:|---:|
| Sau lấy copy | 2 | 2 | 2 |
| Sửa Local | 3 | 2 | 2 |
| Ghi lại ScratchRows | 3 | 3 | 2 |

[Get a copy](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Array/Get_acopy) và [Set Array Elem](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Array/SetArrayElem) hiện hành được tra ở 5.9; đối chiếu pin bản cài. Cách viết cố ý chọn copy và write-back rõ ràng, không giả định mọi Get có cùng hành vi. Không bật Size to Fit để che lỗi index của danh sách đã tồn tại: tự mở rộng có thể tạo Row mặc định ở giữa.

### 9.2. Map: giá trị cục bộ không phải nơi lưu

RunMapCopyProbe bắt đầu baseline, không sửa nguồn:

```text
ScratchCatalog = Catalog
Find(ScratchCatalog, E01), kiểm Found
LocalRow = Value
LocalRow.Stock = 1
Đọc ScratchCatalog E01: vẫn 3
Add(ScratchCatalog, E01, LocalRow)
Đọc ScratchCatalog E01: 1, Length vẫn 3
Đọc Catalog gốc E01: vẫn 3
```

Giữ LocalRow.Id=E01. Lệnh thật dùng cùng mô hình lấy/sửa/ghi, nhưng Target Map là Catalog của đúng instance và chỉ function sở hữu cập nhật được làm vậy. Các CopyProbe là công cụ thử, không phải đường gameplay.

### 9.3. Snapshot cũ giữ mốc trước, reference không clone object

Từ baseline, lưu BeforeRows trước TryClaim(E02), rồi chụp AfterRows. BeforeRows[0].Stock vẫn 2; AfterRows và Catalog E02 bằng 1. Nối Get nguồn vào hai Print ở hai thời điểm không thay thế việc lưu giá trị Before.

Với Row chỉ có giá trị, kết quả này dễ kiểm. Nếu thêm Object Reference, cả hai snapshot có thể vẫn trỏ cùng object; Actor không tự clone. Đừng mở rộng kết luận của fixture thành “mọi snapshot đều sao chép sâu toàn bộ thế giới”.

Khi cần lọc hoặc sửa cấu trúc trong lúc duyệt, cách rõ ràng là duyệt nguồn chỉ đọc, tạo Result mới, rồi mới thay nguồn nếu hợp đồng cho phép. Xóa Array theo index đang duyệt tiến có thể làm phần tử dịch và bị bỏ qua. Bài ưu tiên copy–lọc–commit để giải thích luật, không khẳng định ít cấp phát nhất.

## 10. Sáu nhóm ca thử độc lập

Các nhóm EL-R1 đến EL-R6 không cộng dồn với nhau. Mỗi nhóm bắt đầu từ một lượt Play mới hoặc reset hợp lệ đúng baseline được chỉ ra. Chỉ những bước được ghi là cùng một nhóm mới chạy nối tiếp.

### 10.1. Điều khiển có nguồn reference rõ ràng

Trong Level Blueprint, tạo reference trực tiếp tới Ledger_A và Ledger_B đã đặt; thêm Integer CaseSelector mặc định 1. BeginPlay của Ledger không tự nhận tờ. Level Blueprint kiểm A/B hợp lệ và khác nhau, gọi ResetFromSeed với Seed của từng Actor, kiểm hai kết quả rồi Switch on Int CaseSelector để chạy đúng một nhóm dưới đây. Default chỉ chụp baseline.

Không tìm “Actor đầu tiên” từ một danh sách toàn cục. Reset được gọi rõ trước ca nên không phụ thuộc thứ tự BeginPlay của hai Ledger. Ở mỗi lệnh, Set receipt vào biến trước khi Format/Print; không gọi TryClaim thêm lần nữa chỉ để in. Ghi ca, instance, RequestedId và RequestNo. CopyProbe giữ toàn bộ sửa đổi trong biến cục bộ, rồi được gỡ khỏi đường gameplay sau bài.

### 10.2. EL-R1: thành công, lặp, hết tờ và không có mã

Bắt đầu baseline cho cả A và B. Chỉ gọi A theo bảng sau:

| Bước | RequestedId | RequestNo | Outcome mong đợi | HasRow | Before → After |
|---:|---|---:|---|---:|---|
| 1 | E02 | 1 | Accepted | true | 2 → 1 |
| 2 | E02 | 2 | AlreadyVisited | true | 1 → 1 |
| 3 | E03 | 3 | OutOfStock | true | 0 → 0 |
| 4 | E99 | 4 | UnknownId | false | Không diễn giải |
| 5 | E01 | 5 | Accepted | true | 3 → 2 |
| 6 | None | 6 | InvalidId | false | Không diễn giải |

Kết quả cuối của A:

```text
Ready = true
RequestNo = 6
Catalog theo ShelfOrder:
    E02 Stock=1 Capacity=4
    E01 Stock=2 Capacity=5
    E03 Stock=0 Capacity=3
VisitedIds có đúng E02 và E01, Length=2
ClaimOrder = [E02, E01]
CheckLedger = Passed
```

Set có thể được in theo E01, E02 hoặc thứ tự khác; kiểm tập thành viên, không kiểm chuỗi raw của Set. ClaimOrder phải đúng E02, E01. B không được thay đổi: RequestNo=0, Stock E01/E02/E03 vẫn 3/2/0, lịch sử rỗng.

Nếu Stock E02 thành 0, kiểm xem TryClaim có bị gọi hai lần cho một thao tác, nhánh AlreadyVisited có return đúng không và node tăng Stock có nằm ngoài nhánh chấp nhận không. Chưa có bằng chứng để đổ lỗi cho Set chỉ vì trong Set còn một E02.

### 10.3. EL-R2: nạp sai phải giữ lại phiên tốt

Mỗi nhánh R2a, R2b, R2c bắt đầu lại baseline, sau đó gọi A.TryClaim(E01) một lần. Mốc trước thử cấu hình sai vì vậy là RequestNo=1, Stock E01=2, E02=2, E03=0; VisitedIds={E01}, ClaimOrder=[E01].

| Nhánh độc lập | Đầu vào reset sai | Lý do từ chối |
|---|---|---|
| R2a | SeedRows cộng thêm E02 Stock=4 Capacity=4 | Hai Row cùng Id E02 |
| R2b | Rows baseline, Order=[E01,E01,E03] | Order trùng E01, thiếu E02 |
| R2c | Rows baseline nhưng E01 Stock=-1 | Vi phạm miền số lượng |

Sau ResetFromSeed thất bại, các giá trị ở mốc trước phải giữ nguyên, kể cả RequestNo và Ready. Ghi Error đủ để biết nhánh nào sai. Không chỉ kiểm Length(Catalog)=3; một graph đã ghi đè E02 thành 4 vẫn có đúng Length đó.

### 10.4. EL-R3: rỗng là một trạng thái có hợp đồng

Gọi A.ResetFromSeed với Rows rỗng và Order rỗng. Theo luật bài, Success=true, Ready=true; cả bốn container rỗng và RequestNo=0.

Sau đó:

- TryGetShelfId(0) trả Found=false, không tăng RequestNo.
- GetShelfRows trả Success=true và Array rỗng: danh mục rỗng hợp lệ.
- TryClaim(E01) trả UnknownId với RequestNo=1 và HasRow=false.
- CheckLedger vẫn Passed.

So sánh với Actor mới chưa reset: Ready=false và GetShelfRows trả false, không phải true+rỗng. Hai màn hình đều không có hàng nhưng nguyên nhân khác nhau. Giao diện có thể cần “chưa sẵn sàng” ở một trường hợp và “không có gian” ở trường hợp kia.

### 10.5. EL-R4: copy, write-back và lịch sử snapshot

R4a bắt đầu baseline, chỉ chạy RunArrayCopyProbe và RunMapCopyProbe ở phần 9. Không gọi TryClaim. Catalog gốc vẫn Stock 3/2/0, RequestNo=0, lịch sử rỗng. Các con số thay đổi chỉ nằm ở biến Scratch và LocalRow.

R4b bắt đầu lại baseline. Chụp BeforeRows, gọi A.TryClaim(E02), chụp AfterRows. Expected:

| Dữ liệu được đọc | Stock E02 |
|---|---:|
| BeforeRows lưu trước lệnh | 2 |
| Receipt.StockBefore | 2 |
| Receipt.StockAfter | 1 |
| AfterRows chụp sau lệnh | 1 |
| Catalog đọc sau lệnh | 1 |

Không dùng ScratchRows của R4a làm BeforeRows của R4b; phải reset độc lập.

### 10.6. EL-R5: vị trí thay đổi, tập vẫn không có thứ tự

Từ baseline, sao chép ShelfOrder vào ScratchOrder. Ghi index 1 ban đầu là E01, Remove Index 0 rồi ghi index 1 bây giờ là E03. Không đưa ScratchOrder bị thiếu vào nguồn. Thử ResetFromSeed(Rows baseline, ScratchOrder): phải bị từ chối và nguồn giữ đủ ba mã.

Tiếp theo tạo Set cục bộ TestVisited rỗng, Add lần lượt E02, E01, E02. Expected Length=2 và Contains cả E01/E02. Có thể in kết quả To Array để xem, nhưng không dùng thứ tự in làm điều kiện đạt.

Muốn xuất một danh sách đã nhận ổn định theo gian, duyệt **baseline ShelfOrder** và chỉ Add Id vào Result nếu TestVisited.Contains(Id). Kết quả của phép lọc này là [E02,E01], vì thứ tự đến từ Array đang duyệt. Nó không phải bằng chứng Set đã nhớ thứ tự chèn.

### 10.7. EL-R6: hai instance không chung nguồn runtime

Reset cả A và B đúng baseline. Chụp báo cáo B. Gọi A.TryClaim(E02), chụp báo cáo cả hai.

| Trục đối chiếu | Ledger_A | Ledger_B |
|---|---|---|
| RequestNo | 1 | 0 |
| Stock E02 | 1 | 2 |
| ClaimOrder | [E02] | [] |
| Visited Length | 1 | 0 |
| ShelfOrder | E02,E01,E03 | E02,E01,E03 |

Dùng cùng Struct asset hoặc cùng Blueprint Class không làm hai biến runtime của hai instance trở thành một. Nếu B đổi theo A, kiểm Target gọi function, ref A/B có trỏ cùng Actor không, dữ liệu có bị đẩy qua một singleton hay biến khác ngoài mô hình không. Trong fixture không có object reference chia sẻ trong Row để tạo ngoại lệ đó.

## 11. Nghiệm thu bằng hợp đồng và bằng chứng

Không cần tất cả ảnh chụp đều đẹp. Cần biết dữ kiện nào đã được kiểm và dữ kiện nào mới chỉ là dự đoán. Một ca có thể bị chặn vì không tạo được node đúng kiểu; ghi BLOCKED cùng lỗi cụ thể còn hữu ích hơn đổi expected để ca trông đạt.

### 11.1. Tiêu chí chấp nhận

| Mã / ca độc lập | Given — mốc đầu vào | When — thao tác | Then — bằng chứng cần đạt |
|---|---|---|---|
| EL-01 / baseline | A/B là hai instance khác nhau, SeedRows và SeedOrder đúng phần 6 | Reset từng instance rồi chụp nguồn | Cả hai trả true; Catalog đúng E01/E02/E03, Key khớp Row.Id, Stock 3/2/0 và RequestNo=0 |
| EL-02 / baseline | Phiên tốt với SeedOrder=[E02,E01,E03] | Gọi GetShelfRows một lần và lưu output | Success=true; Rows đúng E02,E01,E03, dù thứ tự nạp Row là E01,E02,E03 |
| EL-03 / truy vấn biên riêng | Baseline có ShelfOrder.Length=3 | Gọi TryGetShelfId(-1) rồi TryGetShelfId(3) | Cả hai Found=false; nhánh Get không chạy, RequestNo và nguồn vẫn baseline |
| EL-04 / EL-R1 bước 3–4 | A đã nhận E02 một lần, RequestNo=2 | Gửi E03 rồi E99 theo R1 | E03: OutOfStock/HasRow=true/0→0; E99: UnknownId/HasRow=false; không tạo Key E99 |
| EL-05 / EL-R1 bước 1 | A ở baseline, chưa nhận gian nào | Gửi E02 đúng một lần | Accepted, receipt 2→1; Catalog E02=1, Set có E02 và ClaimOrder=[E02], RequestNo=1 |
| EL-06 / EL-R1 bước 2 | Nguồn sau bước 1 | Gửi lại E02 và lưu receipt | AlreadyVisited, 1→1; RequestNo=2 nhưng lịch sử vẫn một mã, không giảm Stock lần hai |
| EL-07 / EL-R2a–c | Mỗi nhánh reset baseline rồi claim E01 như phần 10.3 | Nạp riêng từng cấu hình trùng Id, sai Order hoặc Stock âm | false và Error đúng nhánh; toàn bộ nguồn giữ mốc trước: Stock 2/2/0, RequestNo=1, Ready=true và lịch sử chỉ E01 |
| EL-08 / EL-R4a | Baseline mới, chưa TryClaim | Chạy hai CopyProbe | Local/Scratch đổi đúng bảng phần 9; Catalog vẫn 3/2/0, RequestNo=0 và lịch sử rỗng |
| EL-09 / EL-R4b | Baseline mới, BeforeRows đã lưu trước lệnh | Claim E02 rồi lưu AfterRows và đọc Catalog | BeforeRows E02=2; receipt 2→1; AfterRows và nguồn E02=1, không lấy Scratch của R4a |
| EL-10 / EL-R5 | Baseline và TestVisited cục bộ rỗng | Xóa index0 trên ScratchOrder; Add E02,E01,E02 vào Set rồi lọc theo baseline ShelfOrder | Index1 chuyển E01→E03; reset thiếu mã bị từ chối; Set.Length=2, Result=[E02,E01]; không dùng raw Set order làm tiêu chí |
| EL-11 / EL-R6 | A/B reset cùng baseline, đã chụp B | Chỉ A.TryClaim(E02), đọc cả hai | A: RequestNo1/E02=1/lịch sử E02; B: RequestNo0/E02=2/lịch sử rỗng; danh tính Target khác nhau |
| EL-12 / EL-R3 và ranh giới lệnh | R3 reset Rows/Order đều rỗng; các ca khác giữ đúng baseline riêng | Chụp output query/claim và chạy CheckLedger sau bước cần kiểm | R3 Ready=true, query Rows thành công+rỗng, claim E01 là UnknownId/RequestNo1; CheckLedger Passed và báo cáo đúng instance/ca |

Các điều kiện trên cần dữ liệu đọc lại, không chỉ một Print cuối nói “success”. Nếu check nguồn thất bại, đừng phát tiếp hiệu ứng nhận tờ dựa trên một receipt tự tạo ở caller.

Mỗi hàng trên ghi `Observed`, receipt/snapshot liên quan và trạng thái riêng: **NOT RUN** khi chưa thực hành; **BLOCKED** khi thiếu node đúng kiểu hoặc không dựng được baseline; **FAIL** khi dữ kiện đọc lại khác Then; chỉ **PASS** khi đã đối chiếu đủ. Nếu ResetFromSeed trả false ở bước dựng baseline, hai ref A/B trùng nhau hoặc CheckLedger không Passed, dừng ca đó trước lệnh kế tiếp, giữ lỗi/nguồn hiện tại và sửa graph trên bản thử. Không đổi expected, ép thêm Row mặc định hay reset xóa bằng chứng để biến một lỗi thành PASS; lỗi chủ động của EL-R2 là expected từ chối, không phải baseline thất bại.

### 11.2. Những lựa chọn cần giải thích

1. **Array order riêng với Map:** đổi thứ tự không đổi Id/tồn kho; chi phí là validation hai phía ở reset.
2. **Set membership cùng Array chronology:** mỗi câu hỏi được diễn đạt trực tiếp; chi phí là invariant và một cổng cập nhật đồng bộ.
3. **Id lặp trong Row:** snapshot tự mang danh tính; chi phí là kiểm Key==Row.Id. Thiết kế khác có thể bỏ trường nếu luôn truyền Key kèm Row.
4. **Nạp qua CandidateCatalog:** Row cuối sai không phá phiên tốt; ưu tiên khả năng giải thích lỗi hơn tối thiểu copy ở bộ ba gian.
5. **Snapshot thuần giá trị:** sửa bản chụp không sửa nguồn; nếu thêm reference phải nêu lại giới hạn, không hứa clone object.

Đó là thiết kế của fixture, không phải framework bắt buộc. Nhu cầu nhỏ hơn có thể bỏ một container; mạng, lưu bền và version schema cần hợp đồng khác.

### 11.3. Phiếu bàn giao chưa chạy

Mẫu sau điền sẵn các danh tính và expected baseline, còn kết quả thực tế để null. Nó là mẫu ghi nhận cho người thực hành, không phải file phải đặt trong dự án:

```json
{
  "fixture": "ExhibitLedger",
  "engineVersionObserved": null,
  "map": "/Game/ContainerLab/Maps/L_ExhibitLedger",
  "blueprint": "/Game/ContainerLab/Blueprints/BP_ExhibitLedger",
  "rowStruct": "/Game/ContainerLab/Data/ST_ExhibitRow",
  "receiptStruct": "/Game/ContainerLab/Data/ST_ClaimReceipt",
  "resultEnum": "/Game/ContainerLab/Data/E_ClaimResult",
  "expectedInstanceLabels": ["Ledger_A", "Ledger_B"],
  "observedInstancePaths": null,
  "baseline": {
    "shelfOrder": ["E02", "E01", "E03"],
    "stockById": {"E01": 3, "E02": 2, "E03": 0},
    "capacityById": {"E01": 5, "E02": 4, "E03": 3},
    "visitedCount": 0,
    "claimOrder": [],
    "requestNo": 0
  },
  "expectedR1": {
    "stockById": {"E01": 2, "E02": 1, "E03": 0},
    "visitedMembers": ["E01", "E02"],
    "claimOrder": ["E02", "E01"],
    "requestNo": 6
  },
  "runStatus": {
    "EL-R1": "NOT RUN",
    "EL-R2a": "NOT RUN",
    "EL-R2b": "NOT RUN",
    "EL-R2c": "NOT RUN",
    "EL-R3": "NOT RUN",
    "EL-R4a": "NOT RUN",
    "EL-R4b": "NOT RUN",
    "EL-R5": "NOT RUN",
    "EL-R6": "NOT RUN"
  },
  "expectedIndependentChecks": {
    "EL-R2a_R2b_R2c": {"resetAccepted": false, "stockById": {"E01": 2, "E02": 2, "E03": 0}, "requestNo": 1, "claimOrder": ["E01"]},
    "EL-R3": {"resetAccepted": true, "ready": true, "rows": [], "claimE01": "UnknownId", "requestNo": 1},
    "EL-R4a": {"sourceStockById": {"E01": 3, "E02": 2, "E03": 0}, "requestNo": 0},
    "EL-R4b": {"beforeE02": 2, "afterE02": 1, "sourceE02": 1},
    "EL-R5": {"scratchIndex1Before": "E01", "scratchIndex1After": "E03", "testSetCount": 2, "filteredOrder": ["E02", "E01"]},
    "EL-R6": {"aRequestNo": 1, "aStockE02": 1, "bRequestNo": 0, "bStockE02": 2}
  },
  "observed": null,
  "acceptanceObserved": null,
  "stopReasonObserved": null,
  "overallStatus": "NOT RUN"
}
```

Trong JSON, danh sách visitedMembers được viết E01,E02 để đọc gọn theo mã; đó là ký hiệu **tập**, không phải thứ tự từ Set. Khi thu bằng chứng, so membership hai chiều và Length. Đối với ClaimOrder, thứ tự là một phần của điều kiện đúng nên phải so từng vị trí.

Không đổi `overallStatus` thành PASS nếu chỉ mới tạo asset. Ghi engine/build đang dùng, lỗi Compile nếu có, input ca đã chọn, receipt từng bước và source readback. Bản Map/Blueprint lưu được không có nghĩa trạng thái runtime nhận tờ đã được SaveGame; tính năng lưu game nằm ngoài phạm vi.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Điều cần kiểm tra / hệ quả | Cách sửa và phép kiểm lại |
|---|---|---|
| Hàng giao diện đổi vị trí sau thêm/xóa | Duyệt Map Keys rồi coi đó là thứ tự thiết kế; thứ tự không có hợp đồng | Duyệt ShelfOrder, Find theo Id; đổi thứ tự Add vào CandidateCatalog rồi đối chiếu cùng output |
| Index selection trỏ gian khác | Giữ vị trí qua lần Remove Index; danh tính bị dịch theo Array | Giữ SelectedId khi cần chọn theo gian; tìm lại index hoặc báo gian không còn trong view |
| E99 bị báo hết tờ | Bỏ cờ Found và dùng Stock mặc định; mã không tồn tại bị coi là Row thật | Chụp Found, return UnknownId trước nhánh Stock; thử cặp E03/E99 |
| Nạp hai E02 mà chỉ thấy một hàng | Add Map đã ghi đè Value; Length không phát hiện đầu vào trùng | Kiểm Contains trước Add trên CandidateCatalog; R2a phải false và nguồn không đổi |
| Chỉnh LocalRow nhưng số lượng vẫn cũ | Chỉ sửa bản sao, thiếu bước ghi trở lại đúng nơi | Với Scratch Array dùng Set Array Elem; với lệnh thật dùng Add cùng khóa vào Catalog rồi Find lại |
| Chỉnh một trường làm mất nhãn | Make Struct bỏ trống trường khác hoặc expose nhầm pin | Chụp nguyên Row trước; Set Members chỉ Stock hoặc Make đầy đủ bốn trường; so nhãn/Capacity sau lệnh |
| Thêm index xa làm xuất hiện hàng Id=None | Size to Fit che lỗi truy cập và tạo giá trị mặc định | Tắt Size to Fit cho cập nhật đã tồn tại, kiểm Is Valid Index; thêm dữ liệu qua API khác |
| Nhận E02 hai lần nhưng Set chỉ có một mã | Set ngăn duplicate item chứ không hoàn tác Stock đã bị giảm | Contains trước cập nhật; chỉ một cổng lệnh được quyền giảm Stock; receipt thứ hai phải AlreadyVisited |
| UI báo số lượt nhận bằng RequestNo | Đếm số yêu cầu thay cho số lần chấp nhận | Dùng Length(ClaimOrder) cho accepted count; R1 có RequestNo=6 nhưng accepted count=2 |
| Reset lỗi lại mất lịch sử | Clear hoặc Set runtime trước khi validation hoàn tất | Nạp vùng tạm, commit cuối; R2 phải giữ cả Stock lẫn lịch sử/RequestNo |
| Set To Array cho thứ tự “lúc được lúc không” | Tập không lưu chronology; ảnh một lần không xác lập thứ tự | Duyệt ClaimOrder cho lịch sử hoặc lọc theo ShelfOrder cho thứ tự gian |
| B thay đổi theo A | Ref điều khiển trỏ cùng Actor hoặc có nguồn dùng chung ngoài fixture | Đọc đường dẫn instance và Target function; lặp R6 với hai ref khác nhau |
| Snapshot Before cũng mang số mới | Không lưu output trước lệnh, hoặc snapshot chứa reference tới object đang đổi | Set BeforeRows trước lệnh; thử với Row chỉ có giá trị; nêu riêng reference nếu schema mở rộng |
| Mất phần tử khi lọc danh sách | Xóa trong Array đang duyệt tiến, index dịch và bỏ sót | Duyệt nguồn sang Result mới; chỉ thay nguồn sau khi duyệt xong và kiểm hợp đồng |
| Key là E01 nhưng Row.Id là E02 | API cho ghi Row tùy ý, thiếu ràng buộc danh tính | Nguồn cập nhật tự Find Row theo Key và chỉ sửa Stock; CheckLedger trả lỗi thay vì tự sửa |
| Đổi Text nhãn làm tra cứu hỏng | Dùng nhãn hiển thị làm định danh | Tách Name Id khỏi Text; đổi nhãn Mây và xác nhận Find(E01) vẫn đúng |

Đừng sửa nhiều lỗi cùng lúc bằng cách xóa toàn bộ container rồi chạy lại. Chụp trước/sau của một lệnh nhỏ thường xác định đúng nơi ghi hơn. Mỗi lần reset để bắt đầu ca mới cũng phải ghi rõ, nếu không một kết quả đúng sau reset có thể bị hiểu nhầm là lệnh trước đã khôi phục nguồn.

## 13. Bài thực hành

Làm mỗi bài từ dữ kiện riêng trong đề. Không lấy biến đang còn ở cuối EL-R1 để giải một đề ghi “baseline”. Ghi dự đoán trước khi chạy, rồi nếu có thực hành thì thêm kết quả quan sát ở một cột riêng.

### Bài 1. Ba câu hỏi, bốn cấu trúc

Một bảo tàng có các gian R01, R02, R03. Designer muốn hiện R03,R01,R02. Mỗi gian có nhãn và số brochure. Người chơi có thể xem một gian nhiều lần nhưng chỉ cần đánh dấu “đã xem”; một báo cáo khác cần ghi trình tự lần xem đầu tiên. Hãy chọn kiểu cho bốn dữ liệu này, chỉ ra dữ liệu nào có thứ tự và ghi hai invariant nếu giữ Set cùng Array lịch sử.

### Bài 2. Theo dõi sáu lệnh từ một baseline mới

Rows: X01 Stock=1 Capacity=2, X02 Stock=0 Capacity=3. Order=[X02,X01]. Quy tắc TryClaim giống bài. Gọi lần lượt X01, X01, X02, X99, None, X01. Viết Outcome, HasRow, Before/After khi hợp lệ, RequestNo cuối, Stock cuối, VisitedIds và ClaimOrder. Vì sao lần X01 thứ hai không nhất thiết báo OutOfStock dù Stock đang là 0?

### Bài 3. Sửa copy của một Struct trong Array

Array A có hai Row: Y01 Stock=2 Capacity=4 và Y02 Stock=3 Capacity=5. Gán B=A. Từ B lấy Get a copy index 1, gán vào LocalRow rồi đặt Stock=4. Trước khi Set Array Elem, A[1] và B[1] là bao nhiêu? Sau khi Set Array Elem vào B index 1 với LocalRow, chúng là bao nhiêu? Nếu Item có trường Actor reference, việc gán B=A có nhân bản Actor đích không?

### Bài 4. Phát hiện lỗi nạp mà không phá nguồn

Phiên tốt hiện có Catalog Z01 Stock=2 Capacity=5, Z02 Stock=1 Capacity=3, ShelfOrder=[Z02,Z01], VisitedIds={Z01}, ClaimOrder=[Z01], RequestNo=4. Caller đề nghị reset bằng ba Row Z01 Stock=5/Capacity5, Z02 Stock=2/Capacity3 và Z01 Stock=1/Capacity5; Order=[Z01,Z02]. Nêu lỗi đầu vào, trạng thái phải giữ sau false và một thao tác sai có thể làm test chỉ nhìn Length vẫn bỏ sót lỗi.

### Bài 5. Tập, trình tự và index sau xóa

Array Order=[A03,A01,A02]. Set Seen được Add theo A02,A03,A02,A01. Dự đoán Length(Seen); có thể kết luận Seen.ToArray()[0] là A02 không? Nếu cần xuất những mã đã thấy theo Order, kết quả là gì? Trên bản sao của Order, Remove Index 0 rồi đọc index 1: mã nào? Có còn hợp lý dùng index1 để nhận diện mã từng nằm ở vị trí đó trước xóa không?

### Bài 6. Thiết kế bộ bằng chứng cho một sửa lỗi

Bug report chỉ ghi: “Sau khi đổi thứ tự gian, nút chọn hàng thứ hai nhận nhầm gian; màn hình còn hiển thị số cũ.” Hãy đề xuất ít nhất sáu dữ kiện cần chụp, tách hai giả thuyết index-drift và snapshot-stale. Viết một ca đơn giản cho mỗi giả thuyết và điều kiện nào sẽ khiến bạn dừng thay vì ép graph ghi một Row mặc định vào Map.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** Dùng Array of Name cho thứ tự R03,R01,R02; Map Name→Struct cho nhãn/số lượng theo mã; Set of Name cho đã xem; Array of Name cho trình tự lần xem đầu. Struct giữ các trường của một gian. Hai invariant phù hợp: Array lịch sử không trùng và tập các mã trong nó đúng bằng Set; có thể thêm Length bằng nhau và mọi mã lịch sử tồn tại trong danh mục của phiên. Chọn Set cho lịch sử sẽ mất thứ tự, còn chọn index giao diện làm mã sẽ đổi nghĩa sau sắp lại.

**Bài 2.** RequestNo lần lượt 1 đến 6. Kết quả là Accepted, AlreadyVisited, OutOfStock, UnknownId, InvalidId, AlreadyVisited. X01 lần đầu HasRow=true 1→0; các lần X01 sau HasRow=true 0→0. X02 HasRow=true 0→0. X99/None HasRow=false, không diễn giải Stock mặc định. Cuối X01=0, X02=0; VisitedIds={X01}; ClaimOrder=[X01]; RequestNo=6. AlreadyVisited được kiểm trước OutOfStock theo hợp đồng, vì vậy cùng một trạng thái Stock=0 không quyết định toàn bộ thông điệp.

**Bài 3.** Sau sửa LocalRow nhưng trước write-back, A[1]=3 và B[1]=3. Sau Set Array Elem vào B, A[1]=3, B[1]=4. LocalRow là 4 ở cả hai mốc sau sửa, nhưng nó không đại diện cho container nguồn. Nếu Struct chứa Actor reference thì copy trường reference vẫn trỏ tới object đó; Actor không tự được nhân bản. Đây là lý do test snapshot chỉ có giá trị và test clone object là hai bài toán khác nhau.

**Bài 4.** Z01 xuất hiện hai lần nên dữ liệu reset bị từ chối. Nguồn phải giữ Stock Z01=2/Z02=1, Order Z02,Z01, Set và lịch sử chỉ Z01, RequestNo=4 và Ready của phiên tốt. Nếu graph Add vào Catalog thật ngay khi duyệt, Row Z01 Stock=5 hoặc Stock=1 có thể ghi đè tồn kho trong khi Length vẫn 2. Ghi đầy đủ cả giá trị lẫn lịch sử, không chỉ số khóa, mới bắt được lỗi này.

**Bài 5.** Seen có 3 phần tử duy nhất A01,A02,A03. Không được kết luận phần tử 0 của Array chuyển từ Set là A02. Lọc theo Order cho [A03,A01,A02], vì Array đó cấp thứ tự. Remove index 0 trên bản sao Order làm nó thành [A01,A02], index1 là A02; trước xóa index1 là A01. Nếu ý định chọn cùng mã A01, phải giữ Id và tìm lại, không giữ index một cách mù quáng.

**Bài 6.** Bộ dữ kiện có thể gồm Actor/phiên, ShelfOrder trước/sau, SelectedIndex, SelectedId đã lưu, RequestedId thực gửi, receipt của một lời gọi, source Stock sau lệnh, thời điểm chụp BeforeRows/AfterRows và trạng thái Found. Test index-drift dùng Order [E02,E01,E03], chọn E01 rồi xóa phần tử trước trên danh sách view; so Id gửi với Id đã chọn. Test snapshot-stale giữ nguyên Order, chụp Rows trước khi claim E02 và kiểm nguồn/new snapshot sau lệnh. Found=false hoặc CheckLedger sai là điểm dừng; không Add Row mặc định để làm UI có hàng. Hai lỗi có thể cùng tồn tại, nên thay một yếu tố mỗi test và không sửa selection lẫn refresh trong cùng một bước điều tra đầu tiên.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao Array index không phải một mã gian ổn định khi danh sách có Insert/Remove?
2. Found=false của Map Find khác Found=true với Stock=0 ở thông điệp và quyền cập nhật thế nào?
3. Tại sao Add cùng Key có ích cho cập nhật nhưng lại cần guard khi nạp SeedRows?
4. Set bảo đảm không trùng có tự ngăn lệnh gameplay trừ Stock hai lần không?
5. Set Members sửa một LocalRow có đồng nghĩa phần tử của Map hoặc Array đã đổi chưa? Cần chỉ ra bước nào để chứng minh?
6. Khi copy Struct có Object Reference, điều gì được copy và điều gì không được tạo mới?
7. Vì sao reset thất bại phải giữ cả lịch sử và RequestNo chứ không chỉ Catalog?
8. Một lần Print danh sách Map theo đúng mong muốn có đủ để bỏ ShelfOrder không? Cần nguồn thứ tự nào nếu giao diện có hợp đồng ổn định?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. Index đo vị trí trong trạng thái hiện tại của Array. Chèn/xóa phía trước làm phần tử dịch vị trí. Nếu cần giữ cùng gian, lưu Id và tra lại vị trí hoặc xác nhận nó không còn trong view.
2. Found=false nghĩa là không có Key đó; Value mặc định không được dùng như một Row thật. Found=true/Stock=0 nghĩa gian tồn tại nhưng không còn tờ. Nhánh đầu trả UnknownId và không tự tạo dữ liệu; nhánh sau trả OutOfStock nếu chưa nhận trước đó.
3. Add ghi lại Row mới cho một Key đã xác định giúp biểu diễn cập nhật Stock. Nhưng trong cấu hình, hai hàng cùng Id là dữ kiện mâu thuẫn của bài; để Add tự ghi đè sẽ che lỗi và biến thứ tự Rows thành một quy tắc thắng không được duyệt.
4. Không. Nếu giảm Stock trước rồi Add Set ở hai lần gọi, Set vẫn chỉ có một mã nhưng Stock có thể giảm hai. Kiểm nghiệp vụ phải diễn ra trước cập nhật và nằm trong cùng một cổng sở hữu trạng thái.
5. Chưa. LocalRow có thể chỉ là giá trị sao chép. Cần Set Array Elem vào đúng Array/index hoặc Add cùng Key vào đúng Map rồi đọc lại nguồn. Màu pin hay tên Struct không thay cho việc xác định vùng lưu được sửa.
6. Các trường giá trị/reference của Struct được sao chép; reference đó vẫn có thể chỉ cùng object. Không có Actor mới chỉ vì bạn gán một Array/Struct. Muốn clone object cần một thiết kế và thao tác khác, không suy từ phép copy của container.
7. Lịch sử cùng Stock mô tả một phiên nhất quán. Nếu chỉ giữ Catalog nhưng xóa Set, lần nhận lại có thể đi qua; nếu đổi RequestNo, bằng chứng của phiên mất liên hệ. Từ chối cấu hình phải không công bố một phần phiên mới.
8. Không. Lần in đó chỉ là một quan sát, không cấp hợp đồng thứ tự cho Map. Dùng Array cấu hình như ShelfOrder, hoặc một bước sắp xếp có quy tắc rõ ở dữ liệu đầu ra; lịch sử nhận vẫn lấy từ ClaimOrder, không tráo hai mục tiêu này.

</details>

## 15. Checklist nghiệm thu mô hình dữ liệu

- [ ] Ghi được từng câu hỏi của tính năng và container nào sở hữu câu trả lời.
- [ ] Phân biệt Id kiểu Name với nhãn kiểu Text, không dùng nhãn đã dịch làm khóa.
- [ ] Tạo đúng Struct và các biến Array/Map/Set có kiểu, compile trước khi nhập dữ liệu thử.
- [ ] Đọc Array qua nhánh Is Valid Index; không lấy Length làm index cuối.
- [ ] Giữ cờ Found của Map Find; thử riêng một Row Stock=0 và một Key không tồn tại.
- [ ] Chặn Seed Id trùng trước Add và kiểm Order bằng membership cùng uniqueness, không chỉ Length.
- [ ] Chỉ công bố runtime ở cuối reset thành công; reset false giữ nguyên mọi trạng thái của phiên tốt.
- [ ] Xác định rõ LocalRow, Scratch container và nguồn Catalog; mỗi phép ghi trở lại có Target và Key/index đã kiểm.
- [ ] Không mở rộng Array tùy tiện bằng Size to Fit trong một lệnh cập nhật hàng đã có.
- [ ] Không dùng Set/Map iteration order làm lịch sử hoặc thứ tự giao diện.
- [ ] Kiểm Set và ClaimOrder nhất quán sau lệnh, đồng thời không gọi TryClaim lần nữa chỉ để Print.
- [ ] Lưu BeforeRows trước lệnh và AfterRows sau lệnh; ghi riêng giới hạn nếu schema có Object Reference.
- [ ] Chạy ca rỗng, trùng, thiếu, copy và hai instance từ các baseline độc lập.
- [ ] Ghi expected khác observed, giữ NOT RUN/BLOCKED khi chưa có bằng chứng và không suy runtime persistence từ việc Save asset.
- [ ] Gỡ đường chẩn đoán hoặc giữ nó trong vùng thử rõ ràng trước khi đưa chức năng vào gameplay.

Một mô hình dữ liệu dễ bảo trì không được đo bằng số container dùng trong graph. Nó được nhận ra ở chỗ người đọc chỉ được nguồn dữ liệu, điều kiện hợp lệ, nơi cập nhật và cách kiểm chứng. Array giữ trình tự, Map giữ quan hệ khóa–giá trị, Set giữ membership và Struct giữ ý nghĩa của một bản ghi; function của bạn chịu trách nhiệm nối những phần đó thành luật nhất quán.

## Tài liệu tham khảo

Các ví dụ ExhibitLedger, bảng số liệu và ca thử là thiết kế minh họa của bài. Các trang khái niệm chính chọn UE 5.6; một số API node Epic được cung cấp ở tài liệu hiện hành 5.9 và một trang node Set ở 4.27. Những trang khác phiên bản chỉ dùng để tra hợp đồng hẹp đã nêu; hãy đọc tooltip và pin ở bản engine thực hành, không coi ảnh/menu/API C++ là bằng chứng đã chạy graph Blueprint của mình.

- [Blueprint Variables, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): kiểu biến, Name/Text, Get/Set và phạm vi giá trị mặc định.
- [Struct Variables in Blueprints, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-struct-variables-in-unreal-engine?application_version=5.6): Make/Break, Split pin, Set Members và Struct tùy chỉnh.
- [TArray, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/array-containers-in-unreal-engine?application_version=5.6): mô hình chuỗi có thứ tự, index và bản sao container ở tầng C++.
- [TMap, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/map-containers-in-unreal-engine?application_version=5.6): khóa duy nhất, cập nhật Key và giới hạn thứ tự duyệt ở tầng container.
- [TSet, UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/set-containers-in-unreal-engine?application_version=5.6): membership duy nhất mặc định và thứ tự không ổn định.
- [Map Find, Blueprint API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Map/Find): Value mặc định và cờ tìm thấy cần được phân biệt.
- [Map Add, Blueprint API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Map/Add): cùng Key sẽ thay Value và ý nghĩa của bước ghi trở lại.
- [Set Contains Item, Blueprint API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Set/ContainsItem): phép kiểm thuộc tập.
- [Get a copy, Blueprint API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Array/Get_acopy): ranh giới giữa phần tử sao chép và nguồn trong Array.
- [Set Array Elem, Blueprint API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/Array/SetArrayElem): ghi một phần tử tại index và tham số Size to Fit.
- [Blueprint Map Nodes, UE 4.27](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-map-nodes?application_version=4.27): tên nhóm thao tác cổ điển để đối chiếu, không giả định mọi pin còn giống phiên bản này.
- [To Array cho Blueprint Set, UE 4.27](https://dev.epicgames.com/documentation/unreal-engine/to-array?application_version=4.27): phép chuyển container không tạo một thứ tự phần tử được bảo đảm.
