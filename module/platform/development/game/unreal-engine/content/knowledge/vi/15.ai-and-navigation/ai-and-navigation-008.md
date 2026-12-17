# Tìm vị trí phù hợp bằng Environment Query System

> **Trọng tâm:** Một điểm ở gần hiện vật chưa chắc là chỗ đọc phù hợp. Trong bảo tàng ảo, vị trí đọc phải nằm trong vành khoảng cách đã chọn, ở đúng tầng và không lấn vùng lối đi được dành trống. EQS giúp tạo tập ứng viên, loại điểm không đạt và chấm điểm các điểm còn lại; ứng dụng vẫn phải xác nhận kết quả trước khi hiển thị.
>
> **Nguyên tắc cốt lõi:** Tách điều kiện bắt buộc khỏi sở thích và tách kết quả của một lần query khỏi quyền sử dụng kết quả đó. Điểm có score cao không được bù cho một điều kiện bắt buộc đã sai; callback đến muộn không được công bố lựa chọn của một lượt đã hết hạn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò riêng của Generator, Item, Context, Test, filter, score và Run Mode.
- Dựng một EQS asset tạo Actor item từ các marker đọc được đặt sẵn, thay vì giả định query tự tìm mọi chỗ đứng trong level.
- Dùng khoảng cách theo XY, độ lệch Z và phép overlap của vùng đọc để diễn đạt một hợp đồng hình học hữu hạn.
- Đổi chính sách ưu tiên gần hoặc xa mà không nới điều kiện lối đi.
- Nhận kết quả bất đồng bộ bằng Blueprint, giữ đúng quan hệ giữa wrapper, mảng Actor, chỉ số score và mã lượt.
- Phân biệt thiếu kết quả, lỗi cấu hình, kết quả không còn đúng cảnh, hết hạn và lựa chọn đã chấp nhận.
- Bàn giao một sản phẩm có dữ kiện dựng lại, bảng kiểm từng ca và giới hạn kết luận, không gọi kết quả dự kiến là bằng chứng chạy.

## 1. Bối cảnh và phạm vi của bài

Sản phẩm là **Museum Reading Spot Lab**, một bảng trong bảo tàng ảo đề xuất một marker để người dùng mở chú thích của hiện vật. Nó không điều khiển nhân vật di chuyển. Không có người thật được quan sát, không thu âm hay ghi hình; các điểm là Actor tĩnh do người dựng đặt trong cảnh. “Lối đi” ở đây là vùng hình học khai báo cho fixture, không phải chứng nhận tiếp cận hay quy chuẩn của một công trình.

Triển khai dùng Blueprint và EQS asset trong chương AI và điều hướng của module Unreal Engine. Không dùng Behavior Tree, Blackboard, AIController, NavMesh hoặc Pawn di chuyển; bài chưa kiểm chứng các tích hợp ấy.

**Giới hạn xác nhận:** đây là đặc tả để dựng lại, chưa biên dịch Blueprint, chạy Unreal Editor/PIE/Standalone hay bản đóng gói. Toàn bộ ô runtime bắt đầu bằng **NOT RUN**. Số khoảng cách tính tay là suy luận từ tọa độ, không phải số đo engine. Thời hạn hai giây và dung sai trong bài là quyết định của fixture, không phải bảo đảm tốc độ của EQS.

Đối chiếu Editor UE 5.6 và API UE 5.5; engine người học chưa biết. Kiểm version và pin node trước khi dựng. Trang Blueprint không ghim có thể ở nhánh mới hơn.

Đầu ra phải gồm:

| Thành phần | Nội dung cần bàn giao |
|---|---|
| Level | Một gốc query, tám marker, một vùng lối đi, camera tĩnh và bảng thông tin |
| Hai EQS asset | Cùng Generator và điều kiện loại, khác dấu ưu tiên khoảng cách |
| Blueprint vận hành | Kiểm cấu hình, chạy query, nhận callback, chấm kết quả và dọn vòng đời |
| Giao diện | Trạng thái rõ, snapshot của lựa chọn, không giữ Actor để tự đọc lại |
| Hồ sơ | Revision cảnh/query, mã lượt, trạng thái query, từng item/score, quyết định và giới hạn |

## 2. Mô hình tư duy: sinh, loại, xếp hạng và chấp nhận

### 2.1. Một query không bắt đầu từ “điểm tốt nhất”

EQS cần biết sẽ xem xét những gì. Trong bài, **Generator** là Actors of Class, còn **Item** là từng Actor của class BP_ReadingSpot. Tập ứng viên không phải mọi tọa độ trên mặt sàn. Nếu không đặt marker ở một khoảng trống đẹp, query không tự phát minh marker đó.

Theo [EQS Generators, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/eqs-node-reference-generators-in-unreal-engine?application_version=5.6), Actors of Class có thể giới hạn theo bán kính hoặc lấy class trong world. Fixture tắt giới hạn bán kính và kiểm đúng tám instance trước mỗi lượt. Đây là lựa chọn để dễ kiểm toán một phòng nhỏ, không phải mẫu cho world lớn.

**Context** là mốc để đánh giá Item. Khi gọi thủ công, ta truyền Actor BP_ReadingDesk làm Querier. Context Querier trong các Distance Test vì thế dùng vị trí Actor gốc của Desk, không phải camera, người chơi hoặc marker vừa chọn. Desk được đặt ở gốc hiện vật; mesh trang trí của quầy có thể đặt lệch bằng component con, không dời root.

### 2.2. Filter trả lời “có được xét nữa không?”

Hợp đồng của fixture:

1. Khoảng cách XY tới Desk nằm trong khoảng đọc.
2. Độ lệch Z đủ nhỏ để marker thuộc cùng tầng minh họa.
3. Một hộp đại diện vùng đọc đặt tại marker không overlap vùng lối đi theo channel riêng.

Các điều kiện này độc lập. S07 có thể gần khi nhìn theo XY nhưng ở tầng khác; S03 nằm trong vành đọc nhưng lấn lối đi. Một Item bị loại không trở lại nhờ score cao ở Test khác.

[EQS Tests, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/eqs-node-reference-tests-in-unreal-engine?application_version=5.6) phân biệt Filter Only, Score Only và Filter and Score. Bài dùng các Test lọc riêng với một Test chấm điểm, nhằm làm rõ lỗi nằm ở điều kiện bắt buộc hay sở thích. Không thêm Trace/Pathfinding/Project rồi ngầm mở rộng ý nghĩa của sản phẩm.

### 2.3. Score trả lời “trong những điểm còn lại, thích điểm nào?”

- **Near:** ưu tiên khoảng cách XY nhỏ hơn.
- **Far:** ưu tiên khoảng cách XY lớn hơn, vẫn ở trong vành cho phép.

Far vẫn phải qua mọi filter. Score chỉ là thứ hạng của query đã cấu hình, không có đơn vị centimet hay ý nghĩa xác suất.

Artifact lấy All Matching để đọc lại cả tập Item còn lại cùng score theo chỉ số. Nó không tin vào thứ tự sinh Actor, tên Outliner hay phần tử đầu mảng. Chính ứng dụng duyệt các chỉ số hợp lệ, tìm score lớn nhất rồi áp dụng quy tắc phá hòa đã khai báo.

Quy tắc phá hòa là chính sách của lab, không phải cam kết của EQS: tính maximum trước; các score nằm trong 0.0001 so với maximum là nhóm hòa; chọn SpotId nhỏ nhất trong nhóm ấy. Tất cả SpotId ở fixture là số nguyên dương, duy nhất. Không lấy epsilon khoảng cách thay epsilon score.

### 2.4. Chấp nhận là cổng của ứng dụng

Một wrapper có thể sống trong khi query chưa hoàn thành. Một callback có thể đến sau thời hạn UI. Một Actor trong mảng kết quả có thể đã bị hủy. Một marker có thể bị sửa transform trong lúc query được chia công việc qua nhiều frame.

Vì thế luồng không phải “Run EQS Query → Set Text”. Cần kiểm danh tính wrapper, trạng thái lượt, snapshot cảnh, loại item, từng Actor, score và toàn bộ tập chấp nhận. Chỉ đường cuối mới công bố selection. Các nhánh còn lại phải xóa nội dung cũ hoặc giữ nguyên trạng thái bận đúng hợp đồng, không để nội dung lượt trước bị gắn cho lượt mới.

```mermaid
flowchart TD
    A[Người dùng chọn Near hoặc Far] --> B{Còn wrapper đang chờ?}
    B -->|Có| C[Từ chối Busy không đổi lượt]
    B -->|Không| D[Kiểm cấu hình và snapshot cảnh]
    D --> E{Đầu vào hợp lệ?}
    E -->|Không| F[Xóa selection và báo SetupRejected]
    E -->|Có| G[Tạo RunId và gọi EQS All Matching]
    G --> H{Có wrapper?}
    H -->|Không| I[Kết thúc StartFailed]
    H -->|Có| J[Giữ wrapper và bind callback]
    J --> K{Callback đúng wrapper?}
    K -->|Không| L[Bỏ qua sự kiện không thuộc lượt]
    K -->|Có| M{Lượt còn hạn và cảnh không đổi?}
    M -->|Không| N[Kết thúc không công bố lựa chọn]
    M -->|Có| O[Đọc Actor và score cùng chỉ số]
    O --> P{Tập kết quả hợp lệ?}
    P -->|Không| Q[Xóa selection và giữ lý do]
    P -->|Có| R[Tìm maximum rồi phá hòa]
    R --> S[Công bố snapshot và hồ sơ]
    J --> T{Hết hạn trước callback?}
    T -->|Có| U[TimedOut giữ slot đến callback]
    U --> V[Callback muộn chỉ giải phóng]
```

## 3. Dữ kiện của fixture và oracle tính tay

### 3.1. Hệ tọa độ, khoảng cách và footprint

Dùng đơn vị mặc định centimet của level. Desk có location (0,0,0), rotation (0,0,0), scale (1,1,1). Sàn tại Z=0, chỉ để nhìn; các marker không cần collision và không có mô phỏng vật lý.

Mỗi điểm đọc đại diện một hộp axis-aligned dùng cho phép kiểm lối đi:

- Tâm kiểm overlap = location marker + (0,0,80).
- Half extent = (35,35,70).
- Rotation hộp kiểm = hướng trục world của fixture.
- Box vùng lối đi có tâm (450,0,80), half extent (70,80,80), rotation zero và scale một.
- Tất cả marker có rotation zero, scale một.

Mesh/capsule không tham gia overlap. Hộp 70×70×140 chỉ là dữ kiện giáo học, không chứng nhận tiếp cận hay an toàn ngoài đời.

Hợp đồng khoảng cách:

```text
Delta = SpotLocation - DeskLocation
Dxy = sqrt(Delta.X * Delta.X + Delta.Y * Delta.Y)
Dz = abs(Delta.Z)

Ring: 250 < Dxy < 700
SamePlane: Dz < 20
Clearance: không có blocking overlap của hộp tại SpotLocation + (0,0,80)
```

Fixture chủ động tránh mọi điểm ở đúng biên. Không giải bài biên từ cách hiển thị số làm tròn. Test/property giữa các bản engine cần kiểm lại; khi cần phân loại biên ở sản phẩm thật, phải định nghĩa chính sách và tạo ca kiểm riêng cho bản đang dùng.

### 3.2. Tám marker đã đặt sẵn

| SpotId | Tên instance gợi ý | World location | Dxy tính tay, xấp xỉ | Lý do trong baseline |
|---|---|---:|---:|---|
| 1 | Spot_S01 | (300,-240,0) | 384.19 | Qua cả ba filter |
| 2 | Spot_S02 | (500,-260,0) | 563.56 | Qua cả ba filter |
| 3 | Spot_S03 | (450,0,0) | 450.00 | Lấn box lối đi |
| 4 | Spot_S04 | (820,0,0) | 820.00 | Ngoài vành đọc |
| 5 | Spot_S05 | (160,-60,0) | 170.88 | Quá gần hiện vật |
| 6 | Spot_S06 | (360,320,0) | 481.66 | Qua cả ba filter |
| 7 | Spot_S07 | (420,0,180) | 420.00 | Không cùng mặt phẳng Z |
| 8 | Spot_S08 | (600,300,0) | 670.82 | Qua cả ba filter |

Baseline qua {1,2,6,8}; Near=1, Far=8. Oracle tính tay không thay kết quả EQS: tập khác thì giữ sai khác để điều tra, không thay mảng bằng oracle.

Với hai box axis-aligned, mỗi trục giao khi độ lệch tâm nhỏ hơn tổng hai extent tương ứng. S03 trùng tâm XY của box lối đi nên chắc chắn bị loại. S06 lệch Y=320, lớn hơn 35+80=115 nên không giao; S01 và S02 cũng đủ xa theo Y. S08 lệch X=150, lớn hơn 35+70=105 nên không giao. Các điểm baseline không nằm ở tiếp xúc đúng mặt.

Rotate/scale khác hợp đồng làm oracle AABB không còn phù hợp; fixture từ chối thay vì đoán theo hình vẽ.

### 3.3. Các mã ca độc lập

Không sửa cảnh giữa một query đang chờ. Mỗi ca biến thể bắt đầu từ world mới hoặc sau khi mọi wrapper đã hoàn tất và preflight mới đã xác nhận revision phù hợp.

| CaseId | Biến thể so baseline | Tập đạt dự kiến | Near / Far dự kiến |
|---|---|---|---|
| BASE | Bảng 3.2, box lối đi gốc | {1,2,6,8} | 1 / 8 |
| WIDE_AISLE | Extent Y box lối đi từ 80 thành 400 | {1,8} | 1 / 8 |
| NO_CLEARANCE | Box chặn có extent (1000,1000,80), tâm (0,0,80) | Rỗng | Không có lựa chọn |
| TIE | S06 chuyển tới (300,240,0), còn lại baseline | {1,2,6,8} | 1 / 8 |
| WRONG_CHANNEL | Chỉ cho box Ignore channel riêng, vẫn khai báo BASE | Mô hình engine có thể trả thêm 3 | Phải bị preflight từ chối, không chạy như BASE |

Ở WIDE_AISLE, S02 và S06 bị box mở rộng giao footprint; S01 còn ngoài theo X, S08 cũng ngoài theo X. TIE khiến 1 và 6 có cùng khoảng cách và điều kiện; quy tắc SpotId chọn 1. NO_CLEARANCE không có nghĩa query hỏng: đó là một đầu ra kinh doanh có thể chấp nhận nếu được báo rõ là không có đề xuất.

WRONG_CHANNEL là ca lỗi cấu hình, không phải một chính sách đọc mới. Dù Near/Far vẫn tình cờ chọn 1/8, tập ứng viên đã sai. Điều đó giải thích vì sao kiểm mỗi winner không đủ.

## 4. Sản phẩm mẫu: Museum Reading Spot Lab

### 4.1. Danh mục asset và ranh giới trách nhiệm

| Asset | Kiểu | Vai trò |
|---|---|---|
| L_ReadingSpotLab | Level | Giữ fixture tĩnh, không stream hoặc tự spawn thêm marker |
| BP_ReadingSpot | Actor Blueprint | SpotId, tên đọc và một SceneRoot; mesh chỉ để nhìn |
| BP_ReadingAisle | Actor Blueprint | Một BoxComponent diễn đạt vùng không đặt footprint |
| EQ_ReadNear | Environment Query | Bốn Test, ưu tiên khoảng cách nhỏ |
| EQ_ReadFar | Environment Query | Bản sao có kiểm soát, chỉ khác dấu scoring factor |
| BP_ReadingDesk | Actor Blueprint | Sở hữu request, wrapper, snapshot, timeout, selection và report |
| WBP_ReadingDesk | User Widget | Gửi ý định Near/Far/Clear, hiển thị dữ liệu được cấp |
| E_ReadPolicy, E_ReadState | Enum | Chính sách và trạng thái có tên |
| ST_SpotRow, ST_ReadReport | Struct | Snapshot và kết quả theo lượt |

Các tên ValidateFixture, ConsumeCompleted... là hàm Blueprint tự tạo; khối text là đặc tả graph, không phải script tự sinh asset.

### 4.2. Cấu hình BP_ReadingSpot

Component tree:

```text
BP_ReadingSpot
  SceneRoot
    MarkerMesh
    SpotLabel
```

SceneRoot ở đúng tọa độ bảng 3.2. MarkerMesh có thể là đĩa nhỏ đặt relative Z=1, scale trang trí riêng; No Collision, không tác động navigation. Text SpotLabel hiển thị S01...S08, không dùng text này làm khóa dữ liệu. Actor không Tick, không có BeginPlay thay vị trí và không có construction logic tự đổi SpotId.

Biến instance editable:

- SpotId: Integer, từ 1 tới 8 theo bảng.
- ReadableName: Text, ví dụ “Điểm đọc S01”.
- FixtureRevision: Name, ví dụ R01_BASE.

Actor root và tất cả dữ liệu hình học phải được giữ tĩnh trong một lượt. Static ở đây là hợp đồng nội dung, không có nghĩa mọi công cụ debug đều không thể làm sai hợp đồng ấy. Graph vẫn đọc lại sau callback.

SpotId là ID ổn định; thứ tự registry không được đổi kết quả.

### 4.3. Channel và BP_ReadingAisle

Trong một project thử riêng, tạo trace channel **MuseumReadClearance**, default response Ignore. Không đổi response của Visibility hay Camera của toàn dự án để phục vụ lab. Khi dùng project đang có, người dựng phải kiểm ảnh hưởng của channel mới trước khi áp dụng; không áp các thay đổi này lên project thật chỉ vì đã đọc bài.

BP_ReadingAisle gồm SceneRoot và KeepClearBox:

- Tâm relative (0,0,80); Actor ở (450,0,0) cho BASE.
- Box half extent (70,80,80), scale một, rotation zero.
- Collision Enabled = Query Only.
- Object Type = WorldStatic.
- Mọi trace channel Ignore, riêng MuseumReadClearance = Block.
- Generate Overlap Events không phải điều kiện để EQS thực hiện scene query; không dùng event BeginOverlap cho sản phẩm này.
- Không mô phỏng, không Tick, không tự đổi extent khi Play.

Sàn, marker, Desk và mesh trang trí Ignore MuseumReadClearance. Nếu một đối tượng ngoài fixture Block channel này, overlap có thể loại điểm mà oracle không biết. Vì thế level thử phải sạch, và audit channel là phần của đầu vào chứ không phải bước trang trí tùy ý.

Lưu ảnh Details của extent/transform/response. Debug box nhìn đúng không chứng minh channel đúng; kích thước đầy đủ bằng hai lần half extent.

### 4.4. Hai query có thể so sánh

Tạo EQ_ReadNear trong nhóm Artificial Intelligence/Environment Query của Content Browser theo bản Editor đang dùng; nếu chưa có, kiểm Environment Query Editor đã bật như hướng dẫn [EQS Overview 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/environment-query-system-overview-in-unreal-engine?application_version=5.6). Lưu/compile các Blueprint class trước khi chọn class trong Generator.

Root chỉ có **một option** với Generator Actors of Class. Searched Actor Class = BP_ReadingSpot. Generate Only Actors in Radius = false. Không thêm một option thứ hai làm fallback, vì nó có thể tạo tập Item khác với hợp đồng. Có thể để Auto Sort Tests bật; không phụ thuộc thứ tự hiển thị Test để quyết định correctness.

Thêm bốn Test, ghi comment ngắn giải thích:

| Test | Thiết lập của fixture |
|---|---|
| Ring | Distance, 2D, Distance To = Querier, Filter Only, Range, Min=250, Max=700 |
| Plane | Distance, Z absolute, Querier, Filter Only, Maximum, Max=20 |
| Aisle | Overlap, Filter Only, Bool Match=false; Box, extent (35,35,70), offset (0,0,80); channel MuseumReadClearance; Only Blocking Hits=true; Overlap Complex=false; Skip Overlap Querier=true |
| Preference | Distance, 2D, Querier, Score Only; Linear; Scoring Factor=-1 cho Near |

Đối với Preference, dùng normalization theo tập được test và giữ các tùy chọn clamp/default còn lại giống nhau giữa hai asset. Ghi lại giá trị thực ở Details trong hồ sơ QueryRevision. Bài chỉ nghiệm thu thứ tự tương đối, không đặt oracle score tuyệt đối 0/1 từ ảnh minh họa.

Sao chép EQ_ReadNear thành EQ_ReadFar, chỉ đổi Scoring Factor của Preference từ -1 thành +1 và comment. So sánh hai asset sau lưu để chắc Ring/Plane/Aisle không đổi. Nếu phiên bản Editor diễn đạt UI khác, đối chiếu tên thuộc tính trong tài liệu Tests và lưu mapping, không đoán dấu của score từ tên “Near”.

Bool Match=false ở Aisle nghĩa chấp nhận kết quả không có overlap theo cấu hình đã chỉ định. Đừng chỉ đổi màu hình debug để đạt mục tiêu. Muốn chứng minh Test này hoạt động, xem S03 trong bước debug và ca channel lỗi có preflight chặn.

### 4.5. Tại sao chọn thiết kế này?

| Quyết định | Lý do và đánh đổi |
|---|---|
| Marker Actor thay grid | Tám ID kiểm kê được, dễ phát hiện thiếu/thừa; không phủ mọi khoảng trống ngoài marker |
| Query thủ công từ Desk | Context cố định, không lẫn trạng thái Pawn/BT; chưa chứng minh tích hợp navigation |
| Filter riêng, score riêng | Đảo ưu tiên không nới điều kiện; asset dài hơn nhưng lỗi dễ chỉ đúng lớp |
| All Matching và đọc score theo chỉ số | Có bằng chứng về toàn tập, phát hiện winner đúng do may mắn; cần quản lý mapping cẩn thận |
| Một wrapper đang chờ | Giới hạn fan-out và đơn giản hóa thứ tự callback; query quá lâu có thể giữ bảng không nhận lượt mới |
| Timeout không giả vờ hủy engine | UI ngừng chờ kết quả sử dụng được, nhưng slot chưa được phép tái sử dụng; cần callback hoàn tất hoặc world mới |
| Widget nhận snapshot | Không dereference Actor khi vẽ giao diện; cần chủ động clear khi cảnh hết hiệu lực |

Đầu-cuối là: dựng nguồn và audit query → BeginPlay kiểm reference → request chụp snapshot → gọi đúng query → callback cùng wrapper → so cảnh → đọc mảng/score → xác nhận tập → chọn max/phá hòa → công bố snapshot và báo cáo. Nhánh lỗi phải đi tới status có tên, không quay về dữ liệu cũ.

### 4.6. Cổng bàn giao của sản phẩm đầu-cuối

Người nhận phải dựng được **cả đường từ dữ liệu nguồn tới quyết định giao diện**, không chỉ nhìn một query trả đúng S01. Đầu vào là tám marker, một box lối đi, hai query và các revision đã audit; đầu ra là level, graph Owner, Widget cùng hồ sơ từng RunId. Các mục 5–9 triển khai cùng artifact này, còn mục 10 là tiêu chí để đối chiếu, không phải kết quả chạy sẵn.

| Cổng bàn giao | Bằng chứng cần đối chiếu | Khi thiếu hoặc không khớp |
|---|---|---|
| Nguồn | Registry đúng tám ref/ID; CaseId, geometry/channel và hai query cùng revision đã ghi | Giữ SetupRejected và lý do; không chạy rồi bỏ những Item ngoài oracle |
| Nhận ý định | Click tới đúng Owner, request Busy không tăng RunId hay đổi Policy | Rà binding và guard của Owner; không dùng việc nút disabled làm bằng chứng duy nhất |
| Bắt đầu lượt | PendingReport mới có snapshot, asset, Policy, RunId và StartGameTime trước khi gọi EQS | Không ghép row cũ vào report mới; thời điểm chưa ghi không được thay bằng 0 |
| Tiêu thụ kết quả | Cùng wrapper, còn hạn, cảnh qua kiểm hai đầu, Actor và score giữ OriginalIndex | Lưu raw status cùng nhánh lỗi; không bỏ phần tử hỏng để vẫn có winner |
| Quyết định và hiển thị | Tập đúng trước, maximum/phá hòa sau; Widget nhận snapshot hoặc placeholder | Winner đúng không bù tập sai; không công bố snapshot của lượt đã Clear hoặc timeout |
| Kết thúc | Một terminal, timer/listener do Owner sở hữu được dọn, slot chỉ mở theo ReleaseWrapper | Giữ hồ sơ chưa xác nhận cleanup; chưa quan sát thì ghi NOT RUN, không suy từ nhãn đã biến mất |

Bảy lựa chọn thiết kế ở mục 4.5 cần có dấu vết tương ứng. Ví dụ, **tách filter khỏi score** được kiểm bằng cách Near/Far giữ nguyên ReturnedIds; **All Matching** được kiểm bằng bảng toàn tập và mapping OriginalIndex; **một wrapper** được kiểm bằng request Busy lẫn callback muộn. Đây là ba phép đối chiếu khác nhau, không gom thành một ảnh winner.

Trong WBP_ReadingDesk, tạo ba nút Near/Far/Clear và các TextBlock cho trạng thái, RunId, tên/ID đề xuất, score cùng reason. Biến OwnerDesk chỉ được gán khi tạo Widget. OnClicked Near hoặc Far kiểm OwnerDesk hợp lệ rồi gọi RequestRecommendation với đúng Enum; Clear gọi RequestClear. Widget không gọi Run EQS Query và không đọc Actor marker. Owner dùng cùng một hàm cập nhật view cho pending, accepted và placeholder; khi SelectionValid=false phải xóa cả tên, ID lẫn score, không chỉ đổi dòng trạng thái. Nếu Owner đã mất hiệu lực, vô hiệu hóa thao tác thay vì tìm một Desk khác trong world.

Khi dựng graph mục 7, ghi StartGameTime vào **PendingReport.StartGameTime** ngay từ cùng giá trị giờ đã lấy cho lượt; biến cục bộ hoặc biến Owner không thay được field mà callback sẽ đọc. Điều này làm rõ đích gán của đặc tả, không bổ sung một lần đọc đồng hồ thứ hai.

**Ngoại lệ đầu-cuối:** BASE/Far có winner S08 nhưng ReturnedIds chứa thêm S03. Cổng tập phải từ chối trước CommitSelection dù UI trông hợp lý. Giữ nguyên report với wrapper/RunId/revision, rà channel và cấu hình Aisle của đúng query, rồi tạo lượt đối chứng mới sau khi sửa nguồn. Không xóa S03 khỏi report, đổi oracle hay gán nhãn Accepted để làm bằng chứng khớp dự kiến.

## 5. Dữ liệu Blueprint và bất biến

### 5.1. Enum và struct

E_ReadPolicy: Near, Far.

E_ReadState: SetupError, Ready, Waiting, TimedOutWaiting, Completed, Invalidated, Closed. Đây là trạng thái vận hành, không thay thế Reason của report. Completed có thể chứa Accepted hoặc NoMatchingSpot. Invalidated có thể do SceneChanged, ResultContractMismatch hoặc QueryNotSuccessful.

ST_SpotRow:

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| SpotId | Integer | Mã được đọc từ Actor đã xác minh |
| ActorRef | BP_ReadingSpot reference | Chỉ dùng trong Owner, không gửi Widget |
| Location | Vector | Vị trí snapshot |
| ReadableName | Text | Tên được snapshot, không đọc từ Widget |
| Dxy, AbsDz | Float | Số tính lại từ snapshot và Desk |
| bAnalyticBlocked | Boolean | Oracle hai box cho fixture axis-aligned |
| bExpectedPass | Boolean | Ring và Plane và không blocked |
| ResultIndex | Integer | Chỉ số nguyên gốc nếu có trong query result, mặc định -1 |
| Score | Float | Chỉ có nghĩa khi bHasScore=true |
| bHasScore | Boolean | Tránh dùng 0 để đại diện thiếu score |

ST_ReadReport:

```text
RunId: Integer
CaseId: Name
Policy: E_ReadPolicy
SceneRevision: Name
QueryRevision: Name
QueryAsset: EnvQuery reference
StartGameTime: Float
FinishGameTime: Float
ElapsedGameTime: Float
QueryStatusText: String
Outcome: Name
Reason: Name
Rows: Array<ST_SpotRow>
ExpectedIds: Array<Integer>
ReturnedIds: Array<Integer>
ChosenId: Integer, mặc định -1
ChosenLocation: Vector, chỉ có nghĩa nếu Outcome=Accepted
ChosenScore: Float, đi với bHasChosenScore
bHasChosenScore: Boolean
bTerminalPublished: Boolean
RuntimeEvidence: String, mặc định NOT RUN trong hồ sơ chưa chạy
```

Thời gian game chỉ mô tả cùng world, bị ảnh hưởng bởi pause/time dilation. Không gọi nó là thời gian CPU EQS. Bài cấm pause hoặc thay time dilation giữa lượt nền; nếu cần đo chi phí engine cần profiling riêng.

### 5.2. Biến của BP_ReadingDesk

**Đầu vào editable:** Spots[8], AisleRef, QueryNear, QueryFar, WidgetClass; CaseId và SceneRevision; QueryRevisionNear/Far; bSourceAuditConfirmed; DeadlineSeconds=2.0; SnapshotToleranceCm=0.01; ScoreTieEpsilon=0.0001.

**Biến runtime:** State; NextRunId=0; ActiveRunId=0; ActiveWrapper kiểu EQS Query Instance; bAcceptingRequests; bDeadlineExpired; bTerminalPublished; PendingReport; CachedSpotRows; CachedDeskTransform; CachedAisleTransform; CachedBoxExtent; CachedResponse; WidgetRef; DeadlineHandle; SelectionValid; SelectionId; SelectionName; SelectionLocation; SelectionScore; SelectionRunId.

Không expose setter trực tiếp cho ActiveWrapper, ActiveRunId hoặc PendingReport từ UI. Widget chỉ được gọi RequestRecommendation(Policy) và RequestClear. Đọc QueryNear/Far không được đổi chúng trong Waiting.

### 5.3. Các bất biến phải giữ

1. ActiveWrapper khác None thì không gọi Run EQS Query lần mới.
2. Một request được chấp nhận tạo đúng một RunId; request Busy không tăng RunId.
3. Mỗi RunId chỉ công bố một terminal report; callback muộn không tạo terminal thứ hai.
4. Score ở chỉ số i đi cùng Actor nguyên gốc ở i; không lọc null, sort hay đổi mảng trước khi đọc.
5. SelectionValid=true chỉ sau ValidateResult và ChooseWinner thành công.
6. Clear chỉ xóa selection; không xóa wrapper đang chờ, không được coi là đã cancel engine.
7. Khi EndPlay, không còn timer hoặc widget do Desk sở hữu; callback không được cập nhật UI sau Closed.
8. Tập marker và nguồn geometry không đổi trong một request.

Nút disabled chỉ hỗ trợ UI; owner vẫn phải kiểm wrapper và trạng thái ở hàm nhận lệnh.

## 6. ValidateFixture và snapshot trước khi chạy

### 6.1. BeginPlay có đầu ra rõ

Tạo WBP_ReadingDesk bằng Create Widget với local PlayerController hiện tại. Nếu không có local controller hợp lệ trong level một người dùng, báo SetupError/NoLocalUI và không Enable Input. Không tự giả định Player Index 0 luôn là ngữ cảnh thích hợp cho mọi game nhiều người.

Gán OwnerDesk cho widget, Add To Viewport, Set Input Mode UI Only và Show Mouse Cursor cho local controller. Camera tĩnh có thể đặt bằng một CameraActor đã cấu hình trước trong level. Việc dựng camera chỉ nhằm xem bảng/marker, không làm Context của query đổi theo camera.

Sau đó gọi ValidateFixture. Thành công thì Ready và bAcceptingRequests=true; thất bại thì SetupError cùng Reason. Bảng ban đầu hiển thị “Chưa có đề xuất”. Không gọi query tự động từ Tick hoặc Construction Script.

### 6.2. Những gì hàm kiểm được và không kiểm được

ValidateFixture trả bValid, Reason, SnapshotRows và ExpectedIds. Nó kiểm dữ liệu runtime mà Blueprint đọc được. Nó **không** đọc ngược mọi trường bên trong EQS asset để chứng minh audit source. bSourceAuditConfirmed chỉ là yêu cầu có hồ sơ đã rà asset đúng revision, không biến thành chứng cứ tự động.

Thứ tự kiểm:

```text
ValidateFixture:
  Nếu QueryNear/QueryFar/AisleRef không valid -> MissingReference
  Nếu bSourceAuditConfirmed=false hoặc revision rỗng -> SourceNotAudited
  Nếu Desk không ở gốc/rotation zero/scale một trong dung sai -> BadDeskTransform
  Nếu CaseId không thuộc bảng dữ kiện -> UnknownCase
  Nếu Spots.Num != 8 -> RegistryCountMismatch

  Get All Actors Of Class(BP_ReadingSpot) -> Found
  Nếu Found.Num != 8 -> WorldMarkerCountMismatch
  Khởi tạo SeenIds và SeenRefs rỗng
  Với mỗi phần tử Spots:
    IsValid trước mọi getter
    Kiểm class, SpotId 1..8, ID chưa gặp và ref chưa gặp
    Kiểm có trong Found; đọc location/rotation/scale
    So với tọa độ case, không tự chỉnh Actor
    Tạo ST_SpotRow từ số đọc
  Nếu Found có ref không thuộc Spots -> UnregisteredMarker

  Kiểm AisleRef và KeepClearBox đúng scene, scale/rotation/extent
  Kiểm QueryOnly và response Block trên MuseumReadClearance
  Kiểm Box world center đúng case và nguồn audit channel không thiếu
  Cache transform/extent/response cùng các row
  Tính ExpectedPass từng row bằng mô hình box axis-aligned
  Trả bValid=true và toàn bộ snapshot, kể cả row bị loại
```

SeenIds/SeenRefs dùng mảng với Contains; tám phần tử không cần cấu trúc phức tạp.

Dữ kiện case TIE chỉ thay location S06. WIDE_AISLE chỉ thay extent Y. NO_CLEARANCE thay transform/extent box như bảng 3.3. Mọi thuộc tính khác giữ baseline. Với WRONG_CHANNEL, kiểm response phải thất bại dù tọa độ đúng.

Dùng Get Collision Enabled và Get Collision Response To Channel trên KeepClearBox; cả hai có BlueprintPure trong API UE5.5. Compile để xác nhận pin của bản đang dùng.

### 6.3. Oracle hình học dùng cùng dữ liệu

Trong BuildExpectedRows, tính Delta/Dxy/AbsDz như mục 3.1. Với box lối đi B và hộp đọc R:

```text
ReadCenter = SpotLocation + (0,0,80)
BoxCenter = KeepClearBox.GetWorldLocation
TotalExtent = ReadExtent + KeepClearBox.GetUnscaledBoxExtent

bAnalyticBlocked =
  abs(ReadCenter.X - BoxCenter.X) < TotalExtent.X
  AND abs(ReadCenter.Y - BoxCenter.Y) < TotalExtent.Y
  AND abs(ReadCenter.Z - BoxCenter.Z) < TotalExtent.Z

bExpectedPass =
  Dxy > 250 AND Dxy < 700
  AND AbsDz < 20
  AND NOT bAnalyticBlocked
```

Chỉ dùng UnscaledBoxExtent vì đã kiểm scale một; không lấy world bounding box của mesh trang trí. Đây là oracle phù hợp dữ kiện thử, không tái hiện mọi chi tiết collision engine. Tại biên tiếp xúc hoặc geometry không còn là box, không ép kết quả engine theo công thức này.

### 6.4. Snapshot sau callback

MatchesSnapshot đọc lại chính tám ref, Desk và box. Kiểm IsValid, SpotId, location, rotation, scale, center, extent và response. Mỗi giá trị phải khớp snapshot trong dung sai đã đặt. Kiểm số world marker vẫn tám và registry không đổi. Đầu vào không hợp lệ làm SceneChanged, không công bố.

Snapshot không khóa world hay tạo transaction với physics. Nó chỉ phát hiện những thay đổi được lấy mẫu ở hai đầu. Nếu một đối tượng bị dời đi rồi trở lại giữa hai lần đọc, kiểm hai đầu có thể không phát hiện. Vì vậy phạm vi tĩnh và audit không có script sửa cảnh vẫn là điều kiện bắt buộc; không quảng cáo hệ này như lời giải world động tổng quát.

## 7. RequestRecommendation: một ý định, một wrapper

### 7.1. Các node engine được dùng

[UEnvQueryManager, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/EnvironmentQuery/UEnvQueryManager?application_version=5.5) có RunEQSQuery nhận QueryTemplate, Querier và RunMode, trả wrapper. [API wrapper 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/EnvironmentQuery/UEnvQueryInstanceBlueprintWrappe-?application_version=5.5) expose sự kiện hoàn tất, hàm lấy Actor và score.

Trong Blueprint, kéo từ Return Value để giữ biến kiểu **EQS Query Instance**. Bind Event to OnQueryFinishedEvent tới một Custom Event có đúng chữ ký do Editor sinh, thường gồm QueryInstance và QueryStatus. Không tự tạo một event không có tham số rồi coi nó tương đương. Tên hiển thị có thể có khoảng trắng khác tên API.

Hàm gọi query không trả một Actor lựa chọn ngay trên đường exec Out. Nó trả đối tượng đại diện request; đọc kết quả thuộc đường callback của chính đối tượng đó.

### 7.2. RequestRecommendation

Dựng một function nhận E_ReadPolicy, trả bRequestAccepted và RequestReason. Nó không có latent node; timeout và callback là Custom Event riêng.

```text
RequestRecommendation(Policy):
  bRequestAccepted=false
  Nếu State=Closed -> Closed
  Nếu IsValid(ActiveWrapper) -> Busy
  Nếu bAcceptingRequests=false -> NotReady
  Nếu State không thuộc Ready/Completed/Invalidated -> BadState

  Gọi ValidateFixture -> Valid, Reason, Rows, ExpectedIds
  Nếu không Valid:
    ClearSelection(SetupRejected)
    State=SetupError
    Hiển thị Reason; return

  Chọn QueryAsset bằng Policy; chỉ Near hoặc Far được chấp nhận
  Nếu QueryAsset không valid -> ClearSelection(MissingQuery), return

  ClearSelection(NewRequest)
  NextRunId = NextRunId + 1
  ActiveRunId = NextRunId
  Tạo PendingReport mới; không tái dùng Rows của report cũ
  Cache snapshot và revisions từ ValidateFixture
  PendingReport.Rows=Rows; PendingReport.ExpectedIds=ExpectedIds
  Lưu Policy, QueryAsset, CaseId, revisions vào PendingReport
  Set StartGameTime = Get Game Time In Seconds
  bDeadlineExpired=false
  bTerminalPublished=false
  State=Waiting
  bAcceptingRequests=false
  PublishPending(ActiveRunId, Policy)

  Call Run EQS Query:
    WorldContext = world của Self
    QueryTemplate = QueryAsset
    Querier = Self
    RunMode = All Matching
    WrapperClass = lớp EQS Query Instance nền của node

  Lưu ReturnValue vào ActiveWrapper
  Nếu không IsValid:
    FinishLocal(StartFailed, NoWrapper)
    State=Completed
    bAcceptingRequests=true
    return

  Bind CE_OnEQSFinished vào ActiveWrapper.OnQueryFinishedEvent
  Set Timer by Event -> CE_Deadline, Time=DeadlineSeconds, Looping=false
  Lưu DeadlineHandle
  bRequestAccepted=true; RequestReason=Started
```

Đặt trạng thái pending trước Run, bind ngay khi có wrapper, không chèn Delay hay công việc nặng. Nếu bản engine khác thời điểm hoàn tất, xác minh behavior thay vì chữa bằng Delay tùy ý.

ValidateFixture kiểm DeadlineSeconds hữu hạn và dương; lab dùng 2.0. Hai asset cố định không cần named parameter.

### 7.3. Busy không phải request mới

Bấm Near rồi Far trong lúc wrapper còn chờ:

- Lệnh đầu tạo RunId.
- Lệnh sau trả Busy, không tăng NextRunId, không đổi Policy hoặc QueryAsset trong PendingReport.
- Có thể hiển thị một dòng phụ “Đang xử lý lượt hiện tại”, nhưng không xóa report pending hoặc thay nó bằng một terminal lỗi.
- Không gọi Run EQS Query lần thứ hai từ event Clicked của Widget trước khi owner kiểm Busy.

Bài không có hàng đợi. Không đổi ActivePolicy để giả lập queue trong một request đang chạy.

## 8. Callback: bảo vệ danh tính, thời hạn và kiểu dữ liệu

### 8.1. Cổng đầu của CE_OnEQSFinished

Callback chỉ có quyền giải quyết wrapper mà nó mang theo. Không dùng “callback nào tới sau cùng cũng là kết quả mới nhất”.

```text
CE_OnEQSFinished(QueryInstance, QueryStatus):
  Nếu State=Closed -> return
  Nếu QueryInstance không valid -> Ghi diagnostic NullCallback; return
  Nếu QueryInstance != ActiveWrapper -> Ghi diagnostic ForeignCallback; return

  Nếu bTerminalPublished:
    Ghi diagnostic LateCallback với ActiveRunId và QueryStatus
    ReleaseWrapper(QueryInstance)
    return

  Now = Get Game Time In Seconds
  Elapsed = Now - PendingReport.StartGameTime
  Nếu Elapsed không hợp lệ hoặc Elapsed >= DeadlineSeconds:
    bDeadlineExpired=true
    FinishLocal(TimedOut, CallbackAfterDeadline)
    ReleaseWrapper(QueryInstance)
    return

  Clear and Invalidate Timer by Handle(DeadlineHandle)

  Nếu MatchesSnapshot=false:
    FinishLocal(Invalidated, SceneChanged)
    ReleaseWrapper(QueryInstance)
    return

  Lưu QueryStatus thật vào PendingReport.QueryStatusText
  Đi tới ConsumeCompleted(QueryInstance, QueryStatus)
  ReleaseWrapper(QueryInstance) ở đường cuối, kể cả nhánh lỗi
```

ForeignCallback chỉ ghi diagnostic, không sửa selection/report. Nó không chứng minh đã thử mọi sai binding.

Mọi callback hợp lệ phải qua một đường ReleaseWrapper chung, kể cả khi ConsumeCompleted trả lỗi.

### 8.2. Trạng thái query và tập rỗng

[Enum EEnvQueryStatus, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/EnvironmentQuery/EEnvQueryStatus__Type?application_version=5.5) phân biệt Success, Failed, Aborted, OwnerLost, MissingParam và Processing. Không gộp chúng thành một Boolean “có chỗ”.

Chính sách bài này:

| Tình huống | Cách xử lý |
|---|---|
| Success và ExpectedIds không rỗng | Đọc kết quả, kiểm toàn bộ tập rồi mới xét winner |
| Failed và ExpectedIds rỗng, source/cảnh đã qua cổng | Không công bố; report NoProposalExpectedEmpty, giữ nguyên raw Failed |
| Success nhưng không có kết quả hợp lệ | Không công bố; report EmptyResultOnSuccess và lưu chênh lệch |
| Aborted/OwnerLost/MissingParam hoặc trạng thái khác | Không công bố; report QueryNotSuccessful cùng raw status |
| Failed khi ExpectedIds không rỗng | QueryNotSuccessful, không gọi đó là hết điểm đọc theo thiết kế |

NoProposalExpectedEmpty chỉ nói hai điều quan sát đồng thời: oracle fixture dự kiến rỗng và query báo Failed. Nó **không chứng minh mọi Failed đều do không có Item**, cũng không làm mất thông tin lỗi. Nếu source audit sai, vẫn phải điều tra query. Người dùng thấy “Chưa có đề xuất; xem trạng thái query”, không thấy “đã tìm được một điểm rỗng hợp lệ”.

Nếu engine biểu đạt rỗng khác, ghi raw status/getter thật rồi kiểm mapping theo bản ấy, không sửa log. BASE không rỗng là đối chứng bắt buộc để biết query nói chung có chạy được.

### 8.3. Đọc mảng Actor và score mà không làm lệch chỉ số

Gọi Get Query Results as Actors trên QueryInstance của callback. Theo [API hàm 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/EnvironmentQuery/UEnvQueryInstanceBlueprintWrappe-/GetQueryResultsA-?application_version=5.5), cách đọc này cần Actor item; bool false không cung cấp kết quả hợp lệ.

Chỉ với Success, bool true và mảng không rỗng mới đi tiếp. Kiểm Num<=8 cho fixture. Không dùng Get Query Results as Locations rồi cố khôi phục SpotId bằng “điểm nào gần tọa độ này”; nhiều Actor có thể trùng vị trí và kiểu item mang ý nghĩa identity.

```text
ValidateResult(QueryInstance):
  Get Query Results as Actors -> ResultActors, bHasResults
  Nếu không bHasResults hoặc Num=0 -> EmptyResultOnSuccess
  Nếu Num>8 -> ResultCountOutOfContract

  Tạo CandidateRows rỗng, SeenResultRefs rỗng, ReturnedIds rỗng
  For i từ 0 tới ResultActors.Num-1:
    ActorAtI = ResultActors[i]
    Nếu không IsValid(ActorAtI) -> InvalidResultActor, dừng toàn bộ
    Cast BP_ReadingSpot; nếu thất bại -> WrongItemClass
    Nếu ref không thuộc snapshot registry -> UnregisteredResult
    Nếu ref hoặc SpotId đã gặp -> DuplicateResult
    Nếu row snapshot không ExpectedPass -> UnexpectedPassingItem

    ScoreAtI = QueryInstance.GetItemScore(i)
    Nếu ScoreAtI != ScoreAtI hoặc abs(ScoreAtI)>1000000:
      -> BadScore, dừng toàn bộ
    Tạo CandidateRow {Ref, SpotId, OriginalIndex=i, ScoreAtI,
      ReadableName và Location từ row snapshot cùng ref}
    Nối CandidateRows và ReturnedIds
    Gắn ResultIndex/Score/bHasScore vào row report theo đúng ref

  Kiểm ReturnedIds có đúng cùng tập ExpectedIds, không thiếu/thừa
  Nếu sai -> ResultSetMismatch
  Nếu đúng -> ChooseWinner(CandidateRows)
```

[GetItemScore, UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/EnvironmentQuery/UEnvQueryInstanceBlueprintWrappe-/GetItemScore?application_version=5.5) đọc theo ItemIndex. Chỉ sort row sau khi gắn OriginalIndex và score.

Ngưỡng 1,000,000 chỉ là guard của lab, không phải miền score EQS. Score!=Score chặn NaN; abs quá ngưỡng chặn vô hạn/ngoài hợp đồng. Giá trị thiếu không thay bằng 0.

Một phần tử hỏng làm cả kết quả sai hợp đồng; không bỏ nó rồi chọn tiếp.

### 8.4. Chọn winner qua hai lượt duyệt

Với tối đa tám phần tử, hai lượt duyệt rõ ràng hơn một vòng có hòa theo chuỗi. Một vòng so epsilon liên tiếp có thể tạo kết quả phụ thuộc thứ tự do quan hệ “cách nhau không quá epsilon” không bắc cầu.

```text
ChooseWinner(CandidateRows):
  Nếu Num=0 -> NoCandidate, không có winner
  MaxScore = CandidateRows[0].Score
  For each row:
    MaxScore = Max(MaxScore, row.Score)

  BestId = giá trị sentinel lớn hơn mọi SpotId, ví dụ 100
  BestRowIndex = -1
  For each row:
    Nếu abs(row.Score-MaxScore) <= ScoreTieEpsilon:
      Nếu row.SpotId < BestId:
        BestId=row.SpotId
        BestRowIndex=index của CandidateRows

  Nếu BestRowIndex=-1 -> SelectionInvariantBroken
  Chọn row đó
  Kiểm Near/BASE winner=1; Far/BASE winner=8
  Với case khác, đối chiếu oracle case tương ứng
  Nếu sai -> WinnerMismatch, chưa công bố
  Nếu đúng -> CommitSelection(row, ActiveRunId)
```

Oracle winner chỉ dành cho fixture đã biết: sai thì từ chối, không ghi đè EQS. Môi trường tổng quát cần hợp đồng mới, không hardcode winner baseline.

TIE chỉ kiểm hòa ở Near; Far vẫn 8. Muốn kiểm hòa Far cần một ca độc lập khác.

## 9. Công bố, Clear, timeout và kết thúc vòng đời

### 9.1. CommitSelection và FinishLocal

CommitSelection không gửi Actor cho widget. Lấy ReadableName, Location và Score từ candidate đã xác minh thành snapshot:

```text
CommitSelection(Row, RunId):
  SelectionValid=true
  SelectionId=Row.SpotId
  SelectionName=Row.ReadableName đã đọc khi validate
  SelectionLocation=location snapshot của Row
  SelectionScore=Row.Score
  SelectionRunId=RunId
  PendingReport.ChosenId=Row.SpotId
  PendingReport.bHasChosenScore=true
  PendingReport.ChosenScore=Row.Score
  PendingReport.ChosenLocation=SelectionLocation
  FinishLocal(Accepted, PassedFixtureContract)
```

Không đọc lại text từ Actor trong Widget. Nếu cho phép đổi tên runtime, kiểm tên trong MatchesSnapshot hoặc xác định rõ nó không thuộc dữ kiện của query. Lab giữ tên tĩnh.

FinishLocal là function duy nhất đánh terminal:

- Nếu bTerminalPublished=true thì không in terminal lần hai.
- Lưu Outcome, Reason, FinishGameTime, ElapsedGameTime và raw query status nếu đã có.
- Với Outcome khác Accepted, gọi ClearSelection nhưng không làm mất Rows/ExpectedIds/ReturnedIds trong report.
- Set bTerminalPublished=true trước cập nhật Widget/in log.
- Ghi report hoàn chỉnh; State=Completed cho đường bình thường, Invalidated hoặc TimedOutWaiting theo caller.
- Không tự đặt ActiveWrapper=None ở hàm này. Terminal của giao diện và hoàn tất công việc engine là hai mốc khác nhau.

ClearSelection chỉ đặt SelectionValid=false, Id=-1, Name rỗng, Location zero, Score=0, RunId=0 và bHasChosenScore=false trong đầu ra UI. Zero ở đây có cờ false nên không bị hiểu là vị trí gốc đã được chọn. Widget hiện placeholder “Chưa có đề xuất”, không giữ tiêu đề của lần trước.

### 9.2. RequestClear có ý nghĩa gì?

Nút ghi rõ **“Xóa đề xuất / bỏ dùng lượt đang chờ”**.

- Không có wrapper: xóa selection, giữ lịch sử report; không tăng RunId, chỉ trở về Ready nếu không ở SetupError/Closed.
- Có wrapper và chưa terminal: FinishLocal(NotPublished, UserCleared), State=Invalidated, clear timer nhưng **giữ ActiveWrapper**.
- Có wrapper và đã terminal: chỉ giữ placeholder; không phát terminal mới.
- Callback sau Clear chỉ giải phóng slot, không mở lại nhãn.

Bỏ dùng đầu ra không đồng nghĩa cancel engine query. Không gọi một hàm AbortQuery C++ từ Blueprint nếu chưa có bridge được xây dựng và phê duyệt riêng; bài không thêm bridge đó. Giới hạn một outstanding wrapper vẫn giữ sau Clear.

### 9.3. CE_Deadline

```text
CE_Deadline:
  Nếu State=Closed hoặc ActiveWrapper không valid -> return
  Nếu bTerminalPublished -> return
  Elapsed = GameTimeNow - StartGameTime
  Nếu Elapsed < DeadlineSeconds:
    Đặt lại one-shot timer cho phần thời gian còn lại; return
  bDeadlineExpired=true
  FinishLocal(TimedOut, NoUsableCallbackBeforeDeadline)
  State=TimedOutWaiting
  bAcceptingRequests=false
  Giữ ActiveWrapper, không khởi chạy query thay thế
```

Nếu callback tới sau đó, CE_OnEQSFinished thấy bTerminalPublished nên không đọc/chọn lại. ReleaseWrapper gỡ slot. Nếu callback không bao giờ tới trong phiên, bảng tiếp tục giữ slot bận; người kiểm tra dừng world và điều tra. Không tạo vòng retry vô hạn để che một lỗi nền.

Timeout không bảo đảm engine dừng dùng tài nguyên. Elapsed là độ trễ quan sát theo game time, không phải CPU cost.

### 9.4. ReleaseWrapper và EndPlay

ReleaseWrapper chỉ nhận đúng ActiveWrapper. Clear timer, Unbind Event của **chính CE_OnEQSFinished** khỏi wrapper đó, rồi đặt ActiveWrapper=None. Không Unbind All nếu wrapper có listener của hệ khác. Khi chưa Closed/SetupError, cho nhận request mới; nếu trước đó TimedOutWaiting thì chuyển Completed nhưng giữ LastOutcome=TimedOut.

Event EndPlay:

1. State=Closed, bAcceptingRequests=false trước mọi cleanup.
2. Clear timer nếu có handle.
3. Nếu ActiveWrapper valid, unbind đúng event do Desk bind.
4. Bỏ reference ActiveWrapper; không gọi Destroy Actor lên UObject wrapper.
5. Clear selection, Remove From Parent widget do Desk tạo và bỏ WidgetRef.
6. Không phát report “Accepted” hoặc gọi lại query trong đường kết thúc.

Đây là dọn các tài nguyên ứng dụng sở hữu. Nó không chứng minh manager đã hủy mọi công việc nội bộ ngay tại bước 4. World cleanup và cơ chế owner của engine có trách nhiệm riêng; phần ứng dụng chỉ bảo đảm không còn cập nhật UI hoặc tạo thêm request sau Closed.

## 10. Nghiệm thu và đọc bằng chứng

Compile từng asset trước khi Play; lỗi compile phải được ghi riêng, không điền các ca runtime bằng dự đoán. Mỗi biến thể phục hồi nguồn gốc trước khi đổi đúng yếu tố của ca.

| Mã | Thao tác | Điều cần quan sát |
|---|---|---|
| Q01 | BASE/Near | Tập {1,2,6,8}; chọn 1; report cùng RunId |
| Q02 | BASE/Far | Cùng tập Q01; chọn 8 |
| Q03 | WIDE_AISLE | Tập {1,8}; không nhận lại 2 hoặc 6 |
| Q04 | NO_CLEARANCE | Không selection; giữ raw status, không giả vờ đã chọn |
| Q05 | TIE/Near | Nhóm hòa 1/6, chọn 1 không theo thứ tự registry |
| Q06 | WRONG_CHANNEL | SetupRejected trước khi tạo query |
| Q07 | Trùng SpotId hoặc thêm marker thứ chín | Preflight từ chối, không im lặng bỏ phần tử |
| Q08 | Bấm Near rồi Far khi chờ | Một wrapper, một RunId, lệnh sau Busy |
| Q09 | Clear khi chờ | Placeholder; callback không công bố lại |
| Q10 | Đổi marker trước callback bằng công cụ debug | SceneChanged nếu kiểm hai đầu phát hiện |
| Q11 | Hết hạn trước callback | Một terminal TimedOut, slot còn giữ đến callback |
| Q12 | Kết thúc world khi chờ | Không cập nhật Widget sau Closed |

Tất cả hàng là **NOT RUN**. Q10–Q11 chưa tái hiện thì ghi chưa tái hiện. Callback/dữ liệu giả chỉ kiểm logic, không phải bằng chứng engine.

Hồ sơ giữ engine/build/map, revisions, Policy/CaseId/RunId, wrapper, thời điểm, raw status, snapshot, index/score và Reason. Ảnh phải cùng RunId; ảnh Winner không thay bảng tập Item.

Khi có sai khác, giữ nguyên đầu vào và report, chỉ đổi một biến ở lượt mới. Nếu winner đúng nhưng tập sai, Q01 vẫn không đạt. Nếu tập đúng nhưng chưa kiểm vòng đời, chỉ ghi phần tập đúng, không kết luận sản phẩm đã hoàn chỉnh.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách khoanh vùng / sửa |
|---|---|---|
| Camera dời làm tưởng query đổi Context | Tính tay từ camera nhưng Querier vẫn Desk, nên lời giải và engine đang so hai khoảng cách khác nhau | In Desk location và pin Querier; giữ camera ngoài dữ kiện, đối chiếu lại một marker cố định |
| S03 được xét dù winner vẫn đúng | Channel hoặc Bool Match sai; winner tình cờ đúng che việc cho phép footprint lấn vùng đã dành trống | So toàn tập Item, kiểm channel/box và bước Aisle của đúng query; giữ report lỗi thay vì xóa S03 |
| S07 vượt qua | Dùng XY cho mọi Test bỏ mất độ cao, nên marker khác tầng được trình bày như điểm đọc hợp lệ | Kiểm riêng Plane/Z absolute và source audit; xác nhận S07 bị loại mà không đổi khoảng đọc XY |
| Far chọn điểm ngoài vành | Đổi Filter and Score hoặc bỏ Ring khi sửa asset khiến sở thích nới cả điều kiện bắt buộc | So hai asset theo QueryRevision; giữ filter bất biến và chỉ đổi dấu Preference |
| Score có vẻ thuộc Actor khác | Sort/lọc mảng trước khi đọc score ghép sai identity, có thể chọn sai dù mọi score đều là số hợp lệ | Giữ OriginalIndex; gắn score vào row trước mọi sắp xếp để hiển thị, kiểm lại bài mapping độc lập |
| Không có Actor dù nhìn thấy điểm | Generator đã đổi sang point item nên getter Actor không còn khớp, mất hợp đồng identity chứ chưa chứng minh không có điểm | Kiểm ItemType/Generator; phục hồi Actor item hoặc thiết kế hợp đồng khác, không đoán ID bằng khoảng cách gần nhất |
| Clear xong nhãn cũ hiện lại | Callback không kiểm lượt terminal nên ý định bỏ dùng bị đảo ngược bởi kết quả tới muộn | Kiểm bTerminalPublished trước tiêu thụ; giữ wrapper để callback chỉ cleanup, thử Q09 cùng report lượt |
| Bấm nhanh tăng số query | UI gọi engine trực tiếp hoặc Busy chỉ ở nút, cho phép nhiều request và báo cáo tranh nhau cập nhật view | Đưa Run về Owner, chặn ActiveWrapper trước tăng RunId; kiểm Q08 bằng số wrapper và RunId |
| Timeout liên tục tạo tải | Xóa wrapper rồi retry khi engine chưa hoàn tất làm mất giới hạn công việc đang chờ | Giữ slot và không tự retry; lưu timeout riêng, dừng world để điều tra nếu callback không tới |
| Hòa score đổi theo registry | Chọn phần tử đầu hoặc so epsilon dây chuyền khiến kết quả phụ thuộc thứ tự hơn chính sách đã công bố | Tìm maximum trước, rồi ID nhỏ nhất trong nhóm gần maximum; thử dữ liệu có ba score không bắc cầu |
| Debug đẹp nhưng Q01 sai | Preview khác runtime Querier/revision, nên ảnh đang minh họa đầu vào khác và không nghiệm thu được lượt | Ghi query/context/mode, đối chiếu report và ảnh cùng RunId; không sửa nguồn giữa lượt đang chờ |
| Bảng giữ vị trí sau khi world đổi | Widget tự đọc Actor hoặc cleanup thiếu khiến dữ liệu cũ trông như quan sát còn hiệu lực | Chỉ cấp snapshot; clear đủ trường ở lỗi/EndPlay, ghi rõ đây không phải vị trí sống được theo dõi |

Bảng chỉ nêu giả thuyết khoanh vùng; đổi từng biến ở lượt mới.

## 12. Chi phí và giới hạn mở rộng

Tám marker và một request chặn fan-out, không bảo đảm frame time. All Matching phục vụ kiểm toán; đổi mode cần sửa lại hợp đồng đầu ra.

Phân biệt số Actor/Item/Test, độ trễ callback và CPU time. Chưa đo trên build và thiết bị đích thì không kết luận chi phí tuyến tính theo marker.

EQS ở đây không bảo đảm đường đi, khoảng trống cho một Character thực, chất lượng đọc chữ hoặc khả năng đặt một camera. Muốn thêm navigation, cần agent/NavData/filter và chính sách partial path riêng; muốn world động, cần revision/invalidations phù hợp. Không cộng dồn các nghĩa này vào một score rồi gọi là “đã phù hợp mọi mặt”.

## 13. Bài thực hành

Giải trên giấy hoặc pseudocode trước khi xem đáp án. Mỗi đề là một biến thể riêng, không cộng dồn. Bài 1 nộp bảng phân loại; bài 2 nộp bảng Actor–OriginalIndex–score đúng và sai; bài 3 ghi maximum, nhóm hòa và quyết định; bài 4 nộp chuỗi trạng thái kèm quyền nhận request; bài 5 tổng hợp quyết định nghiệm thu và kế hoạch đối chứng. Không cần giả tạo callback engine để hoàn thành các bài suy luận.

1. **Lọc trước xếp hạng:** Với BASE, phân loại tám SpotId theo lý do đầu tiên không đạt. Nêu tập còn lại và winner của Near/Far; không tính score chuẩn hóa.
2. **Mapping:** Getter trả Actor [S08,S01,S06,S02] với score [0.1,0.9,0.6,0.3]. Một người sort Actor theo ID rồi mới ghép score cũ. Hãy nêu mapping đúng và lỗi đầu ra của cách làm sai.
3. **Hòa không theo chuỗi:** Candidate có (ID,score) là (5,1.00000), (2,0.99994), (1,0.99988), epsilon=0.00010. Theo quy tắc hai lượt, chọn ID nào? Vì sao không chọn ID1?
4. **Vòng đời:** Request R7 đang chờ; người dùng Clear; callback Success tới trước deadline. Viết các trạng thái/đầu ra và chỉ rõ lúc nào được nhận R8.
5. **Bằng chứng thiếu:** BASE/Far chọn S08 như dự kiến nhưng report có {1,2,3,6,8}; ảnh debug không ghi QueryRevision và chưa có bằng chứng Clear khi chờ. Có thể nghiệm thu vì winner đúng không? Nộp ba kết luận riêng cho tập Item, ảnh và vòng đời, rồi đề xuất thứ tự ba kiểm tra nguồn; không đổi nhiều biến cùng lúc hoặc gọi phần chưa chạy là FAIL runtime.

<details>
<summary>Đáp án và giải thích bài thực hành</summary>

1. S03 lấn lối đi; S04 quá xa; S05 quá gần; S07 lệch Z. Các điểm 1,2,6,8 qua; Near=1, Far=8 theo khoảng cách của bảng. “Lý do đầu tiên” trong bảng giải là cách trình bày, không khẳng định thứ tự chạy nội bộ Test.
2. Đúng: S08=0.1, S01=0.9, S06=0.6, S02=0.3. Sort Actor trước làm S01 mang 0.1, S02 mang 0.9... nên có thể chọn S02 sai. Phải gắn OriginalIndex/score vào row rồi mới sort row để hiển thị.
3. Maximum=1.00000. Chỉ ID5 và ID2 nằm trong epsilon so với maximum, nên chọn ID2. ID1 gần ID2 nhưng cách maximum 0.00012; quan hệ gần nhau theo chuỗi không phải nhóm hòa đã khai báo.
4. Clear tạo terminal NotPublished/UserCleared, xóa UI nhưng giữ wrapper R7. Callback cùng wrapper chỉ cleanup, không công bố. Sau ReleaseWrapper, R8 mới được nhận. Không được coi Clear là lệnh hủy công việc engine.
5. Tập không khớp hợp đồng BASE vì chứa S03, dù winner đúng. Ảnh thiếu QueryRevision chưa gắn được với lượt nên chưa đủ chứng cứ đối chiếu; vòng đời Clear chưa kiểm phải giữ NOT RUN, không suy từ ca query thành công cũng không tự gọi nó là FAIL. Thứ tự nguồn: kiểm response/transform box theo snapshot; kiểm Aisle/Bool Match/channel của đúng QueryRevision; rồi đối chiếu Item S03 trong debug cùng context. Lưu từng thay đổi ở lượt mới và giữ report lỗi ban đầu. Sau khi tập đạt mới nghiệm thu phần đó; Clear vẫn cần ca Q09 riêng. Không tự xóa S03 hoặc đổi score để che sai khác.

</details>

## 14. Câu hỏi tự kiểm tra

1. Generator Actors of Class khác grid ở điểm gì quan trọng cho độ phủ?
2. Tại sao thay camera không nhất thiết thay khoảng cách query?
3. Một score cao có cứu được Item đã bị filter loại không?
4. All Matching có nghĩa được tin phần tử đầu luôn là winner theo chính sách ứng dụng không?
5. Vì sao phải giữ raw Failed khi oracle dự kiến tập rỗng?
6. Timeout và Clear có bảo đảm engine đã dừng query không?
7. MatchesSnapshot có chứng minh world không đổi giữa hai lần đọc không?
8. Khi chưa chạy Unreal, có thể đánh PASS cho Q01 từ các tọa độ tính tay không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Nó chỉ xét Actor của class được sinh; không có marker thì không có Item tại chỗ ấy. Grid có cách tạo vị trí khác và hợp đồng khác.
2. Query thủ công nhận Desk làm Querier; camera chỉ là công cụ xem. Phải đọc đúng pin và vị trí Desk thay vì suy theo góc nhìn.
3. Không. Điều kiện bắt buộc quyết định quyền được xét; score chỉ xếp hạng phần qua cổng.
4. Không dựa vào thứ tự mảng hay thứ tự sinh. Artifact đọc score theo chỉ số, tìm maximum và áp dụng phá hòa ID đã công bố.
5. Vì có hai dữ kiện khác nhau: oracle dự kiến rỗng và engine trả Failed. Cùng xuất hiện không chứng minh nguyên nhân của mọi Failed là hết Item. Giữ raw status để điều tra cấu hình/đầu vào, dùng BASE không rỗng làm đối chứng và không đổi Failed thành Success trong report.
6. Không. Chúng ngừng sử dụng đầu ra của lượt. Slot vẫn giữ tới callback hoặc kết thúc world; đây là giới hạn ứng dụng, không phải xác nhận hủy engine.
7. Không. Nó chỉ so các mẫu hai đầu trong phạm vi dữ liệu đã kiểm. Hợp đồng cảnh tĩnh vẫn cần được bảo vệ.
8. Không. Có thể ghi oracle tính tay đúng với dữ kiện, còn runtime giữ NOT RUN tới khi có triển khai và bằng chứng thật.

</details>

## 15. Checklist nghiệm thu / rà soát

- [ ] Ghi engine/version và SceneRevision/QueryRevision thực.
- [ ] Tám marker đúng ID, tọa độ và registry; không có instance thừa.
- [ ] Desk là Querier tại gốc, không nhầm camera hoặc Pawn.
- [ ] Box/channel được audit, mọi đối tượng ngoài fixture Ignore channel.
- [ ] Hai query chỉ khác dấu ưu tiên, không nới filter.
- [ ] Đọc Actor/score theo chỉ số nguyên gốc, không lọc null im lặng.
- [ ] Kiểm toàn tập trước winner, áp dụng phá hòa hai lượt.
- [ ] Busy không tạo RunId hay wrapper mới.
- [ ] Clear/timeout không giả vờ hủy engine và không mở lại nội dung cũ.
- [ ] Callback/EndPlay cleanup đúng listener và timer do Owner sở hữu.
- [ ] Report giữ raw status, thiếu dữ liệu không thay bằng số 0.
- [ ] PendingReport.StartGameTime được gán từ đúng giờ đầu lượt trước khi callback dùng nó.
- [ ] Widget chỉ gọi Owner và xóa đủ tên/ID/score ở placeholder, không tự chạy EQS.
- [ ] Mỗi cổng bàn giao nêu bằng chứng hoặc trạng thái chưa xác nhận, không lấy winner đúng bù cho tập sai.
- [ ] Mọi runtime chưa thực hiện vẫn NOT RUN; không tự nhận đã đo chi phí.

## 16. Tài liệu tham khảo

- [EQS Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/environment-query-system-overview-in-unreal-engine?application_version=5.6): tra Generator/Context/Test và cách bật Environment Query Editor của đúng phiên bản.
- [Generators, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/eqs-node-reference-generators-in-unreal-engine?application_version=5.6): đối chiếu Actors of Class, giới hạn bán kính và phạm vi tập Item được sinh.
- [Tests, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/eqs-node-reference-tests-in-unreal-engine?application_version=5.6): đối chiếu thuộc tính filter/score/overlap.
- [Query Manager, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AIModule/EnvironmentQuery/UEnvQueryManager?application_version=5.5): tra chữ ký RunEQSQuery, RunMode và wrapper trả về; phân biệt request với kết quả callback.
- [Query Instance Wrapper, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/EnvironmentQuery/UEnvQueryInstanceBlueprintWrappe-?application_version=5.5): tra OnQueryFinishedEvent, GetQueryResultsAsActors và GetItemScore để giữ đúng mapping chỉ số.
- [EEnvQueryStatus, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/AIModule/EnvironmentQuery/EEnvQueryStatus__Type?application_version=5.5): giữ trạng thái engine riêng với quyết định ứng dụng.
