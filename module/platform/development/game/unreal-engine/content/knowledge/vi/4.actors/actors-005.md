# Spawn Actor với tham số khởi tạo và chính sách xử lý va chạm

> **Trọng tâm bài học:** Spawn một Actor với dữ liệu khởi tạo đến đúng lúc, policy rõ ràng và kết quả được đọc từ chính instance trả về. **Nguyên tắc cốt lõi:** Khóa baseline trước khi so sánh, tách đầu vào được nhận, object được tạo và placement được chấp nhận; ref tồn tại hoặc AlwaysSpawn không thay cho bằng chứng vị trí hợp lệ.

## Mục tiêu học tập

- Phân biệt class dùng để tạo, dữ liệu truyền vào và instance thực sự nhận được.
- Truyền hai giá trị khởi tạo qua pin spawn, rồi đối chiếu chúng với dữ liệu mà Actor nhận khi bắt đầu chơi.
- Chọn chính sách khi vị trí bị chặn mà không nhầm “tạo được” với “đặt được đúng nơi”.
- Tách Transform yêu cầu khỏi Transform thực tế, nhất là khi cho phép điều chỉnh vị trí.
- Giữ nhánh trả về không hợp lệ an toàn: không truy cập instance, không giữ tham chiếu cũ và không ghi nhận thành công giả.
- Giải thích khi nào C++ cần deferred spawn, cùng trách nhiệm hoàn tất quá trình tạo.

## 1. Bối cảnh và phạm vi thực hành

Một ô trưng bày đang trống có thể nhận một vật phẩm mới. Ô bên cạnh có thể đã bị chiếm. Trong cả hai trường hợp, yêu cầu “tạo vật phẩm ở đây” cần mang theo dữ liệu của vật phẩm, cách giải quyết vị trí bị chặn và một nhánh xử lý kết quả. Nếu chỉ nối tiếp sau node spawn rồi tăng bộ đếm, giao diện có thể báo đã tạo trong khi không có Actor sử dụng được. Ngược lại, một Actor tồn tại chưa chứng minh rằng nó đã nằm đúng ô.

Bài học xây một bàn thử nhỏ tên **TokenDock**. Nó chỉ sinh một khối trưng bày không chuyển động trong mỗi phiên thử. Ta cố định hình va chạm, thay một yếu tố giữa các phiên và đọc lại dữ liệu từ chính instance trả về. Những bảng “mong đợi” bên dưới là đặc tả để bạn thực hành, không phải kết quả đã chạy Unreal Engine. Bài không giả định đã build, chạy PIE hay kiểm tra bản đóng gói.

Phạm vi chuẩn là dự án thử một người chơi, một World đang chơi, các khối không mô phỏng vật lý, Scale bằng 1 và Rotation bằng 0. Không có replication, SaveGame, pooling, tải class bất đồng bộ hay cơ chế tính tiền. Những chủ đề đó có thêm hợp đồng riêng, không được suy ra là đã giải quyết chỉ vì bàn thử hoạt động.

Ví dụ lấy UE 5.6 làm mốc khái niệm. Một số trang API chính thức được dẫn ở phiên bản 5.5 hoặc đường dẫn API hiện hành do trang tương ứng không có bản 5.6 đọc được. Khi áp dụng, đối chiếu tên pin, tooltip, enum và chữ ký overload trong bản engine của bạn; không chép một chữ ký cũ từ trang tổng quan rồi coi đó là API hiện hành.

## 2. Đọc một yêu cầu spawn như một hợp đồng

### 2.1. Class không phải instance

`Spawn Actor from Class` nhận một class kế thừa Actor để tạo một instance trong World. Class trả lời câu hỏi “loại đối tượng nào”; tham chiếu trả về trả lời “đối tượng cụ thể nào vừa được tạo”. Nếu cần hai bệ độc lập, bạn tạo hai instance của cùng class, không tạo hai asset Blueprint chỉ để giữ hai bộ trạng thái.

Trong TokenDock:

| Vai trò | Danh tính | Điều cần đọc |
|---|---|---|
| Class vật phẩm | `BP_DockToken` | Component, mặc định và graph của loại vật phẩm |
| Class bàn thử | `BP_SpawnDesk` | Quy trình gửi một yêu cầu và ghi kết quả |
| Class vật cản | `BP_DockBlocker` | Hình va chạm đã biết, không có gameplay |
| Instance bàn thử | `Desk_Main` | Đầu vào của lượt thử hiện tại |
| Instance vật phẩm | `Return Value` của lần gọi | Transform, ID, giá trị và dấu vết khởi tạo thật |
| Mã lượt thử | `TD-01`, `TD-02` và các mã lượt còn lại | Khóa cho bằng chứng, không phải object name của engine |

Giữ mã lượt thử và ID vật phẩm riêng; không dùng object name tự sinh như `BP_DockToken_C_0` làm mã nghiệp vụ.

### 2.2. Bốn phần không nên gộp

Một yêu cầu có thể được mô tả như sau:

```text
Class          = BP_DockToken
Requested      = Location(0, 0, 100), Rotation(0, 0, 0), Scale(1, 1, 1)
InitialData    = ExhibitId "T-031", UnitValue 7
CollisionRule  = DontSpawnIfColliding
```

Đó là **đầu vào**, chưa phải biên bản thực hiện. Đầu ra tối thiểu cần có:

```text
RequestAcceptedByDesk : true/false
SpawnAttempted       : true/false
ReturnUsable         : true/false
ActualTransform      : có giá trị chỉ khi ReturnUsable
InitialDataReadback   : có giá trị chỉ khi ReturnUsable
PlacementReview      : NOT_RUN / MATCHES_REQUEST / ADJUSTED / BLOCKED_OR_UNRESOLVED
```

`RequestAcceptedByDesk` là kết quả kiểm tra dữ liệu của bàn thử. Nó khác việc engine tạo instance. `PlacementReview` là phần đối chiếu kết quả với ý định đặt vật; nó cũng không phải một giá trị tự động do mọi node spawn cung cấp.

Nếu dùng Boolean `Success`, phải định nghĩa rõ nó đại diện tầng nào.

### 2.3. Guard trước engine

TokenDock từ chối ID rỗng sau trim và UnitValue ngoài 1–99. Đó là quy tắc của fixture, không phải mặc định Unreal. Nó tạo nhánh thất bại rõ ràng trước khi cấp instance; đừng cố làm hỏng class/Transform để thay cho kiểm tra dữ liệu ứng dụng.

## 3. Tham số khởi tạo phải đến đúng lúc

### 3.1. Đưa cấu hình cần sớm vào pin spawn

Với Blueprint, biến được cấu hình `Expose on Spawn` có thể xuất hiện trên node tạo instance. Trong bài, `ExhibitId` và `UnitValue` được đánh dấu Instance Editable, Expose on Spawn, không để Private. Sau khi Compile, chọn class cụ thể `BP_DockToken` trên node spawn và kiểm tra hai pin đã hiện.

Không chỉ nhìn checkbox rồi cho rằng graph gọi đã nhận cấu trúc mới. Kiểm tra chính node đang được thực thi. Khi đổi kiểu biến, class hoặc metadata, node có thể cần được refresh hay tạo lại bằng thao tác của Editor; ghi nhận việc đó nếu các pin không khớp.

Các giá trị này được dùng để dựng nhãn lúc khởi tạo. Vì vậy chúng thuộc hợp đồng “đến trước phần dựng nhãn”, không phải “sửa lúc nào cũng như nhau”.

### 3.2. Vì sao setter sau spawn có thể là quá muộn?

Xét hai đường gọi về mặt ý định:

```text
Đường A:
Spawn(Class, ExhibitId="T-031", UnitValue=7)
→ nhận instance
→ đọc dữ liệu instance

Đường B:
Spawn(Class, ExhibitId="UNSET", UnitValue=0)
→ nhận instance
→ Set ExhibitId="T-031"
→ Set UnitValue=7
```

Nếu Actor đã ghi nhận dữ liệu trong `BeginPlay`, đường B không thể quay ngược thời gian và thay dấu vết đã ghi trước đó. Một setter cũng không tự thực thi lại mọi công việc dựng hình hay khởi tạo mà tác giả từng viết.

Đây là vấn đề **thời điểm tiêu thụ dữ liệu**, không phải kết luận setter luôn sai. Setter sau tạo phù hợp với dữ liệu được thiết kế cho cập nhật runtime và có function cập nhật tương ứng. Với dữ liệu bắt buộc trước construction, dùng đường truyền phù hợp trước construction.

Trong bài, graph của Token không tự xóa mình, không gọi lại bàn thử và không thay collision trong `BeginPlay`. Giới hạn đó giúp ta quan sát rõ khác biệt giữa truyền sớm và sửa muộn, không lẫn với những side effect khác.

### 3.3. Dữ liệu đầu vào và dữ liệu ghi nhận khác nhau

`BP_DockToken` có các biến:

| Tên | Kiểu | Mặc định | Vai trò |
|---|---|---|---|
| `ExhibitId` | String | `UNSET` | Đầu vào, Expose on Spawn |
| `UnitValue` | Integer | 0 | Đầu vào, Expose on Spawn |
| `IdSeenAtBeginPlay` | String | rỗng | Chụp lại ID khi bắt đầu chơi |
| `ValueSeenAtBeginPlay` | Integer | 0 | Chụp lại giá trị khi bắt đầu chơi |
| `bBeginPlaySeen` | Boolean | false | Bằng chứng graph đã đi qua điểm ghi nhận |
| `LabelText` | Text | rỗng | Chuỗi nhãn do graph dựng từ đầu vào |

Hai biến “SeenAtBeginPlay” không được Expose on Spawn. Bàn thử chỉ đọc chúng; nó không tự gán để làm cho báo cáo đẹp. Nếu Actor chưa qua điểm ghi nhận, báo “chưa có bằng chứng”, không tự đổi cờ thành true ở bên gọi.

Không dùng số lần Construction Script chạy để làm số lượt tạo trong gameplay. Các lần chạy phục vụ Editor có thể khác các lần bạn kỳ vọng trong phiên chơi.

## 4. Chọn chính sách khi vị trí bị chặn

### 4.1. Năm lựa chọn và câu hỏi thiết kế

Những tên enum dưới đây tương ứng với nhóm lựa chọn spawn collision của Actor. Nhãn trong Blueprint có thể dài hơn tên C++. Bảng mô tả **phần va chạm** của quyết định, không bảo đảm mọi nguyên nhân thất bại khác đều bị loại bỏ.

| Lựa chọn | Ý định xử lý chỗ bị chặn | Câu hỏi cần trả lời sau gọi |
|---|---|---|
| `Undefined` / Default | Theo thiết lập mặc định của class Actor | Class nào và mặc định nào thực sự có hiệu lực? |
| `AlwaysSpawn` | Không dùng va chạm ở điểm tạo để từ chối | Instance có đang xuyên vật cản và có được phép trong luật của bạn không? |
| `AdjustIfPossibleButAlwaysSpawn` | Thử đổi vị trí; vẫn cho tạo nếu không tìm ra chỗ phù hợp | Vị trí thực tế là gì; vì sao không được coi “có object” là bằng chứng đã hết chồng lấn? |
| `AdjustIfPossibleButDontSpawnIfColliding` | Thử tìm vị trí không bị chặn; nếu không giải quyết được thì từ chối | Có instance sử dụng được không; nếu có thì đã bị dời bao xa? |
| `DontSpawnIfColliding` | Không chấp nhận chỗ tạo bị chặn | Nhánh không có instance có được xử lý mà không báo thành công giả không? |

Không chọn bằng cách hỏi “option nào ít báo lỗi nhất”. Chọn bằng ràng buộc sản phẩm. Một vật trang trí không có luật ô có thể chấp nhận vị trí điều chỉnh. Một trò chơi xếp ô có thể yêu cầu từ chối nếu không ở đúng ô, ngay cả khi engine tìm được chỗ gần đó.

### 4.2. Default là một sự phụ thuộc

Trong bàn thử chuẩn, đặt **Spawn Collision Handling Method** của `BP_DockToken` ở Class Defaults thành `DontSpawnIfColliding`. Lượt dùng Default sẽ dựa vào mốc đó. Đây là lựa chọn chủ động của bài, không phải lời khẳng định mọi class của mọi engine đều có cùng mặc định.

Sau khi thay class ở pin spawn, đọc lại thiết lập của class mới. Nếu mặc định đổi theo class mà báo cáo không ghi class path, hai người có thể chạy “cùng node Default” nhưng thực ra thử hai hợp đồng khác nhau.

Lượt so sánh override và Default cần giữ nguyên class, geometry và Transform. Chỉ đổi lựa chọn ở node. Nếu vừa đổi root vừa đổi policy thì không xác định được điều gì đã gây kết quả.

### 4.3. Điều chỉnh không phải tìm đường đi hoặc cấp ô

Các lựa chọn Adjust không thay thế thuật toán tìm ô hợp lệ trong luật trò chơi. Bài không quy định chúng phải đẩy về +X, phải chọn ô gần nhất hay phải nằm trên mặt sàn. Không ghi một tọa độ dự đoán thành kết quả đạt cho các lượt này.

Nếu sản phẩm yêu cầu một trong ba ô đã định nghĩa, một cách rõ nghĩa hơn là chọn lần lượt các **ứng viên do sản phẩm quản lý**, dùng policy từ chối trên từng ứng viên và có giới hạn số lần thử. Đó là một thuật toán của bên gọi; cần kiểm tra riêng việc trùng yêu cầu, giữ ô và dọn instance không nhận. Bài hiện tại chỉ quan sát một yêu cầu, chưa xây bộ cấp ô nhiều tác nhân.

### 4.4. Chính sách spawn không theo dõi suốt vòng đời

Một instance tạo ở vị trí không bị chặn vẫn có thể bị vật khác đi vào sau đó, bị dịch bằng code hoặc đổi collision. Policy lúc tạo không là bộ giám sát vĩnh viễn. Không dùng kết quả của TD-01 để kết luận toàn bộ gameplay sau đó không có chồng lấn.

Tương tự, `AlwaysSpawn` không có nghĩa tắt mọi collision của Actor về sau. Nó mô tả lựa chọn lúc tạo, không tự biến class thành một Actor NoCollision.

## 5. Khóa geometry trước khi thử policy

### 5.1. Nhìn thấy mesh chưa đủ

Bàn thử dùng **Box Collision làm root**, còn Cube chỉ để nhìn. Root có kích thước cố định ngay trong cấu hình class. Construction Script không đổi extent, scale, vị trí root hoặc thêm Component va chạm. Nhờ vậy, dữ liệu hình học không thay đổi theo ID hay giá trị truyền vào.

Không tổng quát hóa rằng mọi tổ hợp Component tùy ý đều được kiểm tra như hình bạn đang nhìn. Hình va chạm, trạng thái query, Object Type và response phải được xác nhận. Nếu đổi sang mesh lõm, collision phức tạp, Component được tạo muộn hoặc scale không đồng đều, bạn đã rời điều kiện của bàn thử.

### 5.2. Cấu hình cố định của TokenDock

`BP_DockToken`:

```text
BoxRoot (Box Collision, root)
├── Body (Static Mesh, Cube)
└── Label (Text Render)
```

| Thành phần | Thiết lập của bài |
|---|---|
| `BoxRoot` extent | (25, 25, 25) cm, không phải kích thước đầy đủ |
| `BoxRoot` relative transform | Location 0, Rotation 0, Scale 1 |
| `BoxRoot` collision | Query Only, Object Type WorldDynamic, response Block với WorldStatic và WorldDynamic |
| `BoxRoot` simulation | Không Simulate Physics, không gravity |
| `Body` | Cube kích thước gốc đã kiểm là 100 cm mỗi cạnh; relative Scale 0.5 |
| `Body` collision | NoCollision; không tạo thêm hình chặn thứ hai |
| `Label` | Relative Location (0, 0, 40); NoCollision |
| Actor scale/rotation | Scale (1, 1, 1), Rotation (0, 0, 0) ở toàn bộ lượt chuẩn |
| Tick | Không cần dùng để spawn hay ghi nhận lần gọi |

Query Only vẫn có vai trò trong spatial query; không đồng nghĩa “không có va chạm để xét”. Bài không cần mô phỏng vật lý để so sánh các policy. Không thêm Hit hoặc Overlap Event chỉ để chứng minh một lượt spawn bị chặn; một sự kiện không xuất hiện không tự chứng minh không có blocking geometry.

`BP_DockBlocker` có Box Collision root extent (60, 60, 60) cm, Query Only, Object Type WorldStatic và response Block với WorldDynamic. Một Cube nhìn thấy được đặt làm con, Scale 1.2, NoCollision. Không để physics bật trên nó.

### 5.3. Tính khoảng hình học độc lập

Vật cản chuẩn có tâm `B = (200, 0, 100)`, nên hộp của nó phủ:

- X từ 140 đến 260 cm.
- Y từ -60 đến 60 cm.
- Z từ 40 đến 160 cm.

Token tại điểm `F = (0, 0, 100)` phủ X từ -25 đến 25, Y từ -25 đến 25, Z từ 75 đến 125. Nó tách khỏi blocker theo X, dù có phần Y và Z cùng khoảng.

Token tại điểm `O = (200, 0, 100)` có hình cùng tâm với blocker và xuyên vào nó. Đây không phải ca chỉ chạm mép, nên tránh được việc dùng sai số tiếp xúc nhỏ làm kết luận chính.

Nếu một Token được điều chỉnh đến `A = (x, y, z)`, với **chính các giả định không xoay, không scale** trên, kiểm tra xuyên nội thất hai hộp bằng:

```text
dx = abs(x - 200)
dy = abs(y - 0)
dz = abs(z - 100)

InteriorOverlap =
    (dx < 25 + 60)
AND (dy < 25 + 60)
AND (dz < 25 + 60)
```

Ví dụ giả lập, không phải kết quả thuật toán Adjust:

| Actual center | Kết quả phép tính | Diễn giải giới hạn |
|---|---|---|
| (200, 0, 100) | 0 < 85 ở cả ba trục | Xuyên nội thất blocker |
| (290, 0, 100) | dx = 90 > 85 | Tách ít nhất 5 cm theo X |
| (285, 0, 100) | dx = 85 | Chạm biên trong mô hình lý tưởng; không dùng làm ca chuẩn |
| (200, 90, 100) | dy = 90 > 85 | Tách theo Y nhưng chưa biết có đúng ô sản phẩm hay không |

Phép tính này là đối chứng hình học cho **một blocker của fixture**, không phải thay thế toàn bộ truy vấn collision của engine. Nếu có thêm sàn, Pawn, vật cản ẩn hoặc Actor từ lượt trước, phép tính chỉ với B không thể chứng minh toàn cảnh an toàn.

## 6. Sản phẩm mẫu: bàn thử TokenDock

### 6.1. Đầu ra bàn giao

Tạo nội dung riêng trong dự án thử, chẳng hạn `/Game/SpawnLab`:

```text
/Game/SpawnLab/Blueprints/BP_DockToken
/Game/SpawnLab/Blueprints/BP_DockBlocker
/Game/SpawnLab/Blueprints/BP_SpawnDesk
/Game/SpawnLab/Maps/L_TokenDock
```

Trong `L_TokenDock` chỉ có một `Desk_Main`, một `Blocker_Main` ở B và các thành phần quan sát cần thiết. Ánh sáng, camera và một mặt sàn nhìn thấy được có thể thêm để dễ đọc, nhưng đặt collision của phần trang trí/sàn thành NoCollision cho bàn thử. Tránh để Pawn chặn các vị trí F/O; đặt vùng thử cách PlayerStart hoặc dùng góc quan sát không thêm vật chặn vào vùng.

Không chỉnh asset Engine gốc. Cube có thể được dùng làm nguồn nhìn thấy; các transform và collision của instance/component được cấu hình trong Blueprint của bài.

Sản phẩm bàn giao gồm các Blueprint, map, bảng cấu hình mỗi lượt, bản ghi trước/sau và kết luận tách ba tầng: đầu vào bàn thử, instance tạo được, vị trí có đáp ứng yêu cầu hay không. Một ảnh có khối mới xuất hiện là chưa đủ.

### 6.2. Biến của bàn thử

`BP_SpawnDesk` dùng Scene Component root không có collision; nó không phải vật cản.

| Biến | Kiểu | Mặc định lượt TD-01 | Quyền chỉnh |
|---|---|---|---|
| `CaseId` | String | `TD-01` | Instance Editable |
| `RequestedLocation` | Vector | (0, 0, 100) | Instance Editable |
| `Policy` | ESpawnActorCollisionHandlingMethod | DontSpawnIfColliding | Instance Editable |
| `RequestedId` | String | `T-031` | Instance Editable |
| `RequestedValue` | Integer | 7 | Instance Editable |
| `AttemptCount` | Integer | 0 | Nội bộ, không Expose on Spawn |
| `CreatedCount` | Integer | 0 | Nội bộ |
| `LastSpawn` | BP_DockToken Object Reference | None | Nội bộ |
| `ResultCode` | String | `NOT_RUN` | Nội bộ |
| `RequestedTransform` | Transform | tạo từ Location, Rotation 0, Scale 1 | Nội bộ |
| `ActualTransform` | Transform | chưa có nghĩa khi không có instance | Nội bộ |
| `bHasActualTransform` | Boolean | false | Nội bộ |

Class pin ở node chính **được chọn cố định** là `BP_DockToken`. Chưa chuyển nó thành một biến Actor Class chung, vì bài cần nhìn rõ pin dữ liệu của class cụ thể. Thiết kế class động phải xử lý kiểu và dữ liệu chung khác; không hứa rằng mọi class lấy từ một mảng sẽ tự có cùng pin.

### 6.3. Các quyết định thiết kế

1. **Một collision root cố định:** policy được so trên cùng hình, không để UnitValue vô tình thay kích thước collision sau bước xét đặt.
2. **Một yêu cầu mỗi phiên PIE:** không có Token của lượt trước chiếm chỗ; số đếm kỳ vọng là 0 hoặc 1, dễ bắt lỗi gọi lặp.
3. **Hai vị trí cách biệt rõ:** F chắc chắn tách và O xuyên rõ trong mô hình đã khai báo, không lấy tiếp xúc biên làm nền.
4. **Ghi dữ liệu từ Return Value:** tránh tìm “Actor đầu tiên cùng class” rồi đọc nhầm một instance cũ.
5. **Không tự commit phần thưởng hoặc trừ kho:** bàn thử chỉ chứng minh cơ chế tạo và vị trí. Giao dịch gameplay cần điều kiện thành công riêng, không được nối tắt vào dây sau spawn.

### 6.4. Điểm dừng của fixture

Nếu Token bị dịch bởi physics, Construction Script thay geometry, có nhiều Desk hoặc blocker khác xuất hiện, dừng bảng so sánh. Ghi `BASELINE_MISMATCH`, phục hồi bản thử theo mốc và chạy lại; không “bù” kết quả bằng cách đổi policy sang AlwaysSpawn.

Nếu pin hai biến đầu vào chưa hiện, dừng trước khi thử collision. Sửa hợp đồng class/node trước, vì bảng policy không có ý nghĩa khi mỗi lượt lại tiêu thụ dữ liệu khởi tạo khác nhau.

## 7. Xây graph nhận và gửi tham số

### 7.1. Graph của Token

Tạo `BP_DockToken` từ Actor. Đổi root thành Box Collision đã cấu hình ở mục 5, thêm Body và Label. Tạo các biến ở mục 3.3, Compile rồi đọc lại Class Defaults.

Viết function `RefreshLabel`, không có đầu vào hay giá trị trả về:

```text
RefreshLabel:
    Format Text: "{Id} / {Value}"
        Id    ← ExhibitId
        Value ← UnitValue
    Set LabelText = kết quả
    Set Text
        Target = Label
        Value  = LabelText
```

Construction Script chỉ gọi `RefreshLabel`. Không spawn Actor, không tăng CreatedCount, không ghi vào bàn thử. Đây là graph dựng phần nhìn từ dữ liệu đã có.

Event Graph:

```text
Event BeginPlay
    Set IdSeenAtBeginPlay = ExhibitId
    Set ValueSeenAtBeginPlay = UnitValue
    Set bBeginPlaySeen = true
    Print String
        In String = "[TokenDock][BEGIN] id=" + ExhibitId
                    + " value=" + UnitValue
        Print to Log = true
```

Chuỗi log là định dạng tự đặt cho bài. `[BEGIN]` không phải một mức severity của engine. Ghi cả dữ liệu và instance name nếu cần phân biệt, nhưng không đưa nội dung riêng tư hay đường dẫn máy cá nhân vào bản bàn giao công khai.

### 7.2. Luồng RunCase của Desk

Trong `BP_SpawnDesk`, để `Event BeginPlay` gọi function `RunCase` đúng một lần. Không thêm một đường gọi thứ hai từ Level Blueprint, Tick hoặc timer.

`RunCase` có một luồng thực thi, đọc các biến đầu vào trên chính instance Desk:

```text
RunCase
    Set LastSpawn = None
    Set bHasActualTransform = false
    Set ResultCode = "NOT_RUN"

    CleanId = Trim(RequestedId)
    If CleanId is empty OR RequestedValue < 1 OR RequestedValue > 99:
        Set ResultCode = "INPUT_REJECTED"
        Print case + result + AttemptCount + CreatedCount
        Return

    RequestedTransform =
        Make Transform(RequestedLocation, Rotation(0,0,0), Scale(1,1,1))

    Set AttemptCount = AttemptCount + 1

    Spawn Actor from Class
        Class                       = BP_DockToken
        Spawn Transform             = RequestedTransform
        Collision Handling Override = Policy
        ExhibitId                   = CleanId
        UnitValue                   = RequestedValue
        Owner                       = None ở lượt chuẩn
        Instigator                  = None ở lượt chuẩn

    LocalResult = Return Value
    Is Valid? LocalResult
        Not Valid:
            ResultCode = "SPAWN_FAILED"
            LastSpawn = None
            bHasActualTransform = false
            Print case + result + AttemptCount + CreatedCount
            Return

        Valid:
            LastSpawn = LocalResult
            CreatedCount = CreatedCount + 1
            ActualTransform = Get Actor Transform(LocalResult)
            bHasActualTransform = true
            ResultCode = "CREATED"
            Print case + result + RequestedLocation + ActualLocation
            Read initial fields and begin-play snapshot from LocalResult
```

Đây là sơ đồ nối node để bạn triển khai, không phải cú pháp có thể dán vào Event Graph như source code. `LocalResult` có thể là local variable trong function hoặc tham chiếu đi trực tiếp từ Return Value tới nhánh Is Valid. Các phép ghép chuỗi/chuyển kiểu dùng node tương ứng trong Editor.

Điểm quan trọng là **dây thực thi** đi qua guard trước khi gọi getter trên instance. Đừng đặt một pure getter đọc `LastSpawn` ở node log chung của cả hai nhánh; dù bạn nghĩ chỉ log chuỗi, getter vẫn cần một đối tượng sử dụng được.

### 7.3. Không đem tham chiếu lượt trước vào nhánh thất bại

Trong thiết kế một yêu cầu mỗi phiên, `LastSpawn` mặc định đã là None. Việc xóa nó đầu function vẫn làm rõ hợp đồng và giúp phát hiện nếu bạn mở rộng cho nhiều yêu cầu sau này.

Nếu lần A thành công, lần B thất bại mà `LastSpawn` vẫn trỏ A, một nút UI có thể thay nhãn hoặc xóa nhầm A khi người dùng nghĩ đang thao tác B. Kết quả của B phải là “B không có instance”; không dùng sự tồn tại của A để lấp vào chỗ trống.

Bài không xây retry tự động. Khi thêm retry, mỗi lần gọi cần có khóa yêu cầu, bộ đếm và chính sách đối với Actor đã tạo nhưng chưa được sản phẩm chấp nhận. Vòng lặp thử lại mỗi frame là một thay đổi phạm vi, không phải “sửa nhanh” cho nhánh None.

### 7.4. Sơ đồ quyết định

```mermaid
flowchart TD
    A[Đọc cấu hình một lượt] --> B{Baseline đúng?}
    B -- Không --> C[Ghi BASELINE_MISMATCH và dừng]
    B -- Có --> D{ID và giá trị hợp lệ?}
    D -- Không --> E[Ghi INPUT_REJECTED, chưa spawn]
    D -- Có --> F[Khóa Requested Transform và policy]
    F --> G[Tăng AttemptCount rồi gọi spawn]
    G --> H{Return Value sử dụng được?}
    H -- Không --> I[Xóa LastSpawn, không tăng CreatedCount]
    I --> J[Ghi SPAWN_FAILED]
    H -- Có --> K[Giữ đúng instance và tăng CreatedCount]
    K --> L[Đọc Actual Transform cùng dữ liệu khởi tạo]
    L --> M[Đối chiếu vị trí, hình học và điều kiện ô]
    M --> N{Bằng chứng đủ?}
    N -- Không --> O[Giữ NOT_RUN hoặc BLOCKED ở phần placement]
    N -- Có --> P[Ghi kết luận giới hạn của lượt]
```

## 8. Chạy các lượt độc lập và đọc bằng chứng

### 8.1. Chuẩn bị trước lượt đầu

1. Lưu map và hai Blueprint của bài sau khi Compile không có lỗi.
2. Xác nhận đúng một `Desk_Main` và một `Blocker_Main`.
3. Ghi vị trí/extent của blocker, root Token, Scale và response hai chiều.
4. Ghi phiên bản engine, map, class path và chế độ chạy.
5. Xác nhận không có Token đặt sẵn trong map.
6. Xác nhận Collision Handling Method mặc định của Token là DontSpawnIfColliding.
7. Đặt input trên Desk theo đúng hàng test; đừng nhập lúc đang PIE rồi tưởng đó là baseline đã lưu.
8. Chạy một phiên PIE mới. Sau quan sát, Stop hoàn toàn trước khi cấu hình hàng tiếp theo.

Mỗi hàng bắt đầu với AttemptCount = 0, CreatedCount = 0, LastSpawn = None. Không chạy TD-01 rồi chuyển Desk sang TD-02 trong cùng World mà giữ Token cũ; điều đó tạo ca tích lũy khác với bảng.

### 8.2. Bảng test nền

Trong TD-01 tới TD-07, ID là `T-031` và UnitValue là 7. Các điều kiện class, World, Component và graph phải đúng như đã khóa.

| Lượt | Requested Location | Policy trên node | Điều mong đợi cần kiểm |
|---|---|---|---|
| TD-01 | F = (0, 0, 100) | DontSpawnIfColliding | Một instance sử dụng được ở F; ID/value nhận đúng |
| TD-02 | O = (200, 0, 100) | DontSpawnIfColliding | Từ chối do blocking trong fixture; không có instance mới sử dụng được |
| TD-03 | O | AlwaysSpawn | Chỉ riêng blocker không làm policy từ chối; nếu tạo được thì vẫn xuyên blocker trong mốc cố định |
| TD-04 | O | AdjustIfPossibleButDontSpawnIfColliding | Có thể tạo ở chỗ điều chỉnh hoặc từ chối; bắt buộc ghi actual nếu có, không đoán hướng |
| TD-05 | O | AdjustIfPossibleButAlwaysSpawn | Không xem việc tạo được là bằng chứng đã hết chồng lấn; ghi actual và kiểm vị trí riêng |
| TD-06 | O | Default | Theo mặc định Token đã khóa là DontSpawnIfColliding; so với TD-02 |
| TD-07 | O | AlwaysSpawn, class vẫn mặc định strict | So với TD-06 để thấy override khác Default; không đổi geometry |

Các hàng TD-04/05 không cho một tọa độ “chuẩn đáp án”. Kết quả chấp nhận của bài là báo cáo đúng điều quan sát và ràng buộc, không phải ép Adjust chạy theo một hướng mình muốn.

Nếu TD-01 không tạo được, chưa kết luận TD-02 đã chứng minh collision. Cần sửa mốc class, graph, World hoặc Component trước; một nguyên nhân chung khiến mọi lượt đều fail sẽ làm phép so sánh bị vô nghĩa.

### 8.3. TD-01: chứng minh đường thành công

Ở lượt này, tìm đúng instance qua `LastSpawn` hoặc dấu vết Return Value khi debug, không chọn bằng cảm giác “khối đó chắc vừa sinh”.

Ghi:

- `AttemptCount = 1` và `CreatedCount = 1`.
- `ResultCode = CREATED`.
- `ActualLocation` khớp F trong dung sai ghi rõ, ví dụ 0,1 cm cho bàn thử này.
- `ExhibitId = T-031` và `UnitValue = 7` trên instance.
- `LabelText` thể hiện cùng dữ liệu.
- `bBeginPlaySeen = true` cùng hai snapshot tương ứng khi điểm quan sát đã tới.
- Không có Token thứ hai do đường gọi lặp.

Dung sai 0,1 cm là tiêu chí sư phạm của TokenDock, không phải epsilon được bảo đảm cho mọi phép tính Unreal. Rotation và Scale phải được đọc lại, không chỉ Location.

Nếu chụp ở thời điểm chưa tới phần ghi nhận, đánh dấu snapshot chưa xác minh và tiếp tục tới điểm quan sát phù hợp. Không dùng thứ tự log giữa các Actor khác nhau làm bằng chứng duy nhất.

### 8.4. TD-02: chứng minh thất bại không lan thành lỗi tiếp theo

Ở nhánh không hợp lệ, không gọi `Get Actor Transform`, đọc ID hay gọi function trên Return Value. Báo cáo giữ ActualTransform là “không có dữ liệu”, không ghi (0, 0, 0) như thể đó là vị trí thất bại.

Kỳ vọng:

```text
case              TD-02
desk-input         ACCEPTED
AttemptCount       1
CreatedCount       0
ResultCode         SPAWN_FAILED
LastSpawn          None
HasActualTransform false
ActualTransform    null / N/A
```

Dòng “không có Actor” chỉ có nghĩa trong lượt này và với cơ chế quan sát đã dùng. Nếu log engine chỉ ra class/World lỗi chứ không phải blocking, lưu nguyên nguyên nhân đó; không gán nhãn collision chỉ vì bạn đã chọn ô O.

### 8.5. TD-03 và TD-07: tách đối tượng tồn tại khỏi ô hợp lệ

Khi các điều kiện còn lại cho phép tạo, AlwaysSpawn làm lộ điều rất quan trọng: CreatedCount có thể bằng 1 trong khi phần nhìn đang nằm trong blocker.

Với geometry không bị graph thay đổi, ActualLocation ở O có ba độ chênh bằng 0 so với blocker; đối chứng AABB báo xuyên nội thất. Ghi kết luận “instance tồn tại; vị trí không đạt luật ô trống của bàn thử”. Không sửa nhãn ResultCode từ CREATED thành FAILED theo nghĩa engine; thêm đánh giá placement riêng để không làm mất thông tin.

Không bật physics để mong solver tự đẩy khối ra rồi dùng ảnh sau đó chứng minh spawn đã tìm chỗ hợp lệ. Đó là một cơ chế khác, khác điều kiện thử.

### 8.6. TD-04/05: đọc vị trí thực, không viết trước kết quả

Nếu Return Value hợp lệ:

1. Ghi Requested Transform đã khóa trước gọi.
2. Ghi Actual Transform từ instance.
3. Tính `Delta = ActualLocation - RequestedLocation` và độ dài Delta.
4. Dùng hình học cố định để đối chiếu blocker, đồng thời quan sát collision/cảnh cho vật cản ngoài fixture.
5. Ghi riêng việc vị trí có nằm trong ô được sản phẩm cho phép hay không.
6. Nếu thiếu bước kiểm, giữ placement là NOT_RUN.

Ví dụ số để luyện đọc, không phải kết quả thật:

```text
Requested = (200, 0, 100)
Actual    = (290, 0, 100)
Delta     = (90, 0, 0)
Distance  = 90 cm
```

Token ở đây tách blocker theo X nhưng không ở đúng tâm ô O. Nếu luật yêu cầu tâm ô cách tối đa 1 cm, “tạo được và hết xuyên” vẫn không đạt luật đó. Nếu luật cho phép dời trong bán kính 100 cm và vị trí không có vật cản khác, nó có thể đạt sau kiểm tra tương ứng. Không tráo hai luật giữa các lượt để làm kết quả có vẻ thành công.

### 8.7. TD-08: dữ liệu bị từ chối trước engine

Đặt RequestedId là ba dấu cách, RequestedValue = 7, location F. Graph trim chuỗi và từ chối trước spawn.

Mong đợi AttemptCount = 0, CreatedCount = 0, LastSpawn = None, ResultCode = INPUT_REJECTED. Đây là bằng chứng của guard đầu vào; không gọi nó là collision failure. Làm thêm lượt giá trị 0 hoặc 100 để đối chiếu hai điều kiện ngoài khoảng, nhưng mỗi lượt vẫn là phiên mới.

### 8.8. TD-09: truyền sớm và sửa muộn

Dùng bản sao Blueprint bàn thử, location F, policy strict và geometry cũ. Nối pin ExhibitId/UnitValue của node spawn là `UNSET`/0; sau Return Value hợp lệ mới Set thành `T-031`/7. Đọc cả giá trị hiện tại và snapshot BeginPlay, không sửa snapshot từ bàn thử.

Với Token đơn giản trong World đang chơi, snapshot có thể đã ghi dữ liệu trước setter. Dùng breakpoint/dấu vết để chứng minh thứ tự tại điểm ghi nhận; nếu có cơ chế trì hoãn khác, ghi thứ tự thực tế, không suy thành bảo đảm toàn cục.

Setter không tự gọi RefreshLabel: nhãn có thể còn UNSET/0. Gọi function đó để cập nhật phần nhìn runtime là hợp lệ, nhưng không đổi được bằng chứng thời điểm khởi tạo. Giữ nhánh chuẩn truyền qua pin làm đối chứng.

## 9. Khi chuyển sang C++ và deferred spawn

### 9.1. Tra đúng API

C++ dùng overload `UWorld::SpawnActor` cùng `FActorSpawnParameters` của bản engine đang dùng. `SpawnCollisionHandlingOverride` mang policy. Chỉ gán Owner, Instigator, Template hoặc OverrideLevel khi thiết kế có ý nghĩa; chúng không thay nhau. Không dùng `NewObject` thay trực tiếp cho đường đưa Actor vào gameplay World.

Đối chiếu header/API thực tế, nhất là khi trang tổng quan còn chữ ký cũ.

### 9.2. Hợp đồng deferred

Nếu lớp C++/Blueprint cần dữ liệu trước Blueprint construction, deferred spawn chia công việc thành một instance đang tạo, thiết lập đầu vào và bước hoàn tất. Instance ở giữa chưa phải sản phẩm hoàn chỉnh để đem đăng ký như vật phẩm đang chơi.

Sơ đồ sau là **pseudocode thiết kế**, không phải đoạn C++ tự chứa có thể compile:

```text
CreateTokenDeferred(Class, RequestedTransform, InitialData, Policy):
    kiểm tra Class, World và dữ liệu của ứng dụng
    Candidate = SpawnActorDeferred(Class, RequestedTransform, Policy)

    nếu Candidate không hợp lệ:
        trả kết quả không có instance

    gán những property được thiết kế để đọc trước construction
    FinishSpawning(Candidate, RequestedTransform)

    kiểm tra instance còn sử dụng được
    đọc dữ liệu và ActualTransform
    trả kết quả có bằng chứng
```

Lời gọi thật có Owner, Instigator và các tham số/overload liên quan trong API; pseudocode bỏ chúng vì đang chỉ ra trách nhiệm, không đưa một chữ ký rút gọn giả thành code compile được.

Không quên bước FinishSpawning. Không gọi bước đó hai lần như cơ chế “đảm bảo xong”. Không công bố Candidate qua UI, registry hoặc hệ thống tính điểm trước khi hoàn tất và kiểm kết quả theo hợp đồng. Nếu ứng dụng hủy giữa chừng, phải có đường xử lý instance đang tạo rõ ràng thay vì giữ một tham chiếu lơ lửng.

### 9.3. Geometry được tạo hoặc đổi muộn

Nếu collision chỉ xuất hiện sau construction hoặc extent đổi giữa hai giai đoạn, xác minh khi nào hình cuối tham gia phép xét đặt của engine đang dùng. Không coi policy là bằng chứng mọi geometry dựng muộn đều đã được kiểm. TokenDock khóa shape để tránh điểm mơ hồ đó. Với kích thước động, thiết kế thêm bước chấp nhận bằng geometry cuối; không dùng AlwaysSpawn để che ràng buộc chưa kiểm.

## 10. Viết kết luận có thể sử dụng

### 10.1. Phiếu một lượt

Dưới đây là mẫu đã điền **ý định và kết quả mong đợi**, chưa có dữ liệu chạy:

```json
{
  "fixture": "TokenDock",
  "caseId": "TD-02",
  "engineVersionObserved": null,
  "executionStatus": "NOT RUN",
  "classPath": "/Game/SpawnLab/Blueprints/BP_DockToken",
  "requested": {
    "locationCm": [200, 0, 100],
    "rotationDeg": [0, 0, 0],
    "scale": [1, 1, 1],
    "exhibitId": "T-031",
    "unitValue": 7,
    "collisionPolicy": "DontSpawnIfColliding"
  },
  "baseline": {
    "rootBoxExtentCm": [25, 25, 25],
    "blockerCenterCm": [200, 0, 100],
    "blockerExtentCm": [60, 60, 60],
    "physicsSimulation": false,
    "oneRequestPerSession": true
  },
  "expected": {
    "attemptCount": 1,
    "createdCount": 0,
    "returnUsable": false,
    "resultCode": "SPAWN_FAILED"
  },
  "observed": {
    "attemptCount": null,
    "createdCount": null,
    "returnUsable": null,
    "actualTransform": null,
    "resultCode": null,
    "placementReview": "NOT RUN"
  },
  "evidence": [],
  "decision": "Chua ket luan truoc khi chay dung baseline"
}
```

Không thay tất cả null bằng số mong đợi rồi đổi executionStatus thành PASS. Mỗi mục observed cần đến từ lượt thật. Nếu chưa thể mở đúng dự án, dùng BLOCKED và lý do, không viết “đã test logic” chỉ vì đã đọc graph.

### 10.2. Điều kiện nghiệm thu sản phẩm nhỏ

| Mã | Điều kiện cần chứng minh | Dấu hiệu không đủ |
|---|---|---|
| AC-01 | F không có blocker ngoài fixture và TD-01 tạo đúng một Token | Chỉ chụp một khối không rõ thuộc lượt nào |
| AC-02 | ID/value trên instance, nhãn và snapshot được đối chiếu đúng điểm quan sát | Bàn thử tự gán snapshot |
| AC-03 | TD-02 không truy cập Return Value ở nhánh không hợp lệ | Không có hình trên màn hình nhưng log có Accessed None |
| AC-04 | AttemptCount và CreatedCount có nghĩa khác nhau, số đúng theo từng lượt | Mỗi yêu cầu đều tăng CreatedCount |
| AC-05 | Default được so với class-default strict trên cùng geometry | Ghi “Default an toàn” mà không ghi class/mặc định |
| AC-06 | Các lượt Adjust ghi actual, Delta và giới hạn kết luận | Điền sẵn hướng điều chỉnh |
| AC-07 | AlwaysSpawn không được dùng làm bằng chứng ô không bị chặn | Created = true được coi là placement accepted |
| AC-08 | Guard dữ liệu đầu vào từ chối trước engine và không sinh vật | Gọi spawn rồi xóa vật để giả bộ chưa gọi |
| AC-09 | Nhánh setter muộn được đối chiếu với snapshot, không làm hỏng nhánh chuẩn | Chỉ xem giá trị hiện tại rồi nói truyền sớm/muộn như nhau |
| AC-10 | Mỗi hàng có phiên mới, mốc cấu hình và kết quả thật/NOT RUN rõ ràng | Cộng dồn Token nhưng vẫn so bảng một yêu cầu |

### 10.3. Cổng bàn giao đầu-cuối

Bộ bàn giao không ghép observed của nhiều phiên thành một lượt thành công. Với mỗi cổng dưới đây, ghi CaseId, cấu hình đã lưu, bằng chứng của đúng phiên và trạng thái `PASS`, `FAIL`, `BLOCKED` hoặc `NOT RUN`. Các ô “đầu ra cần đối chiếu” là đặc tả tham chiếu; tại thời điểm viết bài, toàn bộ lượt thực thi vẫn là **NOT RUN**.

| Cổng | Given / When | Đầu ra cần đối chiếu | Khi chưa đủ bằng chứng |
|---|---|---|---|
| TD-G0 — mốc | Một Desk, root extent (25,25,25) cm, blocker tại B với extent (60,60,60) cm và response đã khóa; khi chuẩn bị từng phiên | Map/class path, class-default, pin, hình root và input của hàng đều được ghi trước gọi | Thiếu pin hoặc geometry/World sai: `BLOCKED` với lý do, không thử đổi policy để vượt mốc |
| TD-G1 — hai lớp từ chối | Lượt TD-08 có ID trắng; lượt TD-02 riêng có dữ liệu hợp lệ và ô O bị chặn; khi chạy guard rồi đọc nhánh kết quả | TD-08 chưa gọi engine, đếm 0/0; TD-02 thử một lần, không tăng CreatedCount ở nhánh ref không hợp lệ, Actual không bị ghi thành vector giả | Nếu graph đọc getter ở nhánh fail hoặc log cho thấy nguyên nhân khác blocking: `FAIL` phần graph hoặc giữ nguyên nguyên nhân, không gán thành collision đã đạt |
| TD-G2 — đối chứng thành công | Lượt TD-01 ở F từ phiên mới; khi nhận và quan sát đúng Return Value | Một instance, đếm 1/1, Requested/Actual trong dung sai đã chốt, ID/value/nhãn và snapshot tại điểm quan sát khớp hợp đồng | Chưa chứng minh đường F tạo được: dừng diễn giải các lượt O; không coi mọi lần fail là thành công của policy |
| TD-G3 — mặc định và override | Cùng class/geometry ở O, TD-06 và TD-07 chạy độc lập; khi chỉ đổi lựa chọn trên node | TD-06 được đối chiếu với strict của class; TD-07 giữ riêng kết luận object tồn tại và kiểm placement, không lấy CreatedCount làm chứng nhận ô trống | Class-default hoặc geometry khác: `BLOCKED` phép so sánh; đọc lại đầu vào trước khi kết luận override |
| TD-G4 — điều chỉnh có giới hạn | TD-04/05 ở O với luật placement được ghi trước; khi có instance sử dụng được | Requested, Actual, Delta, phép đối chiếu blocker và luật ô được bàn giao riêng; không có tọa độ đẩy được điền trước | Không có instance thì không có Actual; thiếu kiểm vị trí thì placement còn `NOT RUN`, không nâng thành PASS chỉ nhờ ref |
| TD-G5 — thời điểm dữ liệu | TD-09 trên bản Desk thử riêng, nhánh truyền sớm giữ làm đối chứng; khi đọc snapshot và giá trị hiện tại đúng điểm | Bằng chứng chỉ ra ID/value nào đã có tại điểm tiêu thụ, setter nào xảy ra sau và nhãn đã được refresh hay chưa | Thiếu dấu vết thứ tự: ghi chưa xác minh; không sửa snapshot, không suy thứ tự của tất cả Actor từ một log |

Chỉ chốt phần tương ứng khi cổng trước đã có cơ sở: TD-G0 khóa điều kiện, TD-G2 làm đối chứng tạo được, còn từng policy và dữ liệu có cổng kiểm riêng. Một lỗi ở TD-G4 không xóa mất bằng chứng TD-G1 đã xử lý ref thất bại an toàn; nó giữ kết luận placement chưa đạt. Bàn giao ghi rõ phần nào được sửa và phải chạy lại trên phiên mới, thay vì đổi cả báo cáo thành PASS.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả cần kiểm | Cách sửa và bằng chứng |
|---|---|---|
| Sau spawn tăng điểm dù không thấy vật | Dây tiếp tục chưa kiểm instance, tạo thành công giả | Tách Attempt/Created, guard Return Value trước mọi getter và cập nhật |
| Log báo Accessed None | Một nhánh hoặc pure getter vẫn đọc ref không hợp lệ; log hoặc xử lý sau đó có thể lỗi thay vì ghi được nguyên nhân ban đầu | Lần theo node log, tách nhánh fail khỏi dữ liệu instance và chạy lại TD-02 |
| Lượt fail nhưng LastSpawn vẫn có object | Giữ tham chiếu thành công cũ; UI có thể sửa hoặc xóa nhầm Actor của lượt khác | Xóa ref cho kết quả mới; ghi CaseId cùng instance thực tế |
| TD-02 vẫn tạo dù nhìn xuyên blocker | Query/collision response/hình hoặc policy không khớp baseline; phép so sánh không còn cô lập lựa chọn spawn | Đọc cả hai object type/response, root extent và override; không chỉ nhìn mesh |
| Tưởng AlwaysSpawn đã tắt collision | Nhầm lựa chọn lúc tạo với cấu hình Component suốt vòng đời; kết luận về blocking về sau bị sai | Đọc collision settings sau tạo và giữ kết luận ở phạm vi spawn |
| Adjust trả vật lệch ô | Cho engine điều chỉnh rồi vẫn coi Requested là Actual; vị trí vượt luật ô có thể bị ghi nhận đạt | Đọc Transform thực, Delta và xét luật ô riêng |
| Không thấy pin ID/value | Node chưa biết class cụ thể hoặc biến chưa được exposed/Compile; dữ liệu mong muốn không đến đúng điểm khởi tạo | Xác nhận class cố định, metadata và refresh node đúng Editor |
| Giá trị hiện tại đúng nhưng nhãn/snapshot cũ | Setter chạy sau điểm tiêu thụ; không tự gọi RefreshLabel | Dùng pin khởi tạo khi cần sớm; cập nhật phần nhìn qua function riêng cho runtime |
| Kết quả policy đổi sau sửa UnitValue | Construction đang dùng dữ liệu để đổi collision; thay UnitValue đồng thời đổi geometry, làm mất đối chứng policy | Cố định geometry cho bàn thử; tách thử kích thước ra case khác |
| Mỗi lần Play có hai Token | Có hai Desk hoặc hai đường gọi; một hàng test chứa nhiều yêu cầu và CreatedCount không còn thuộc một lần thử | Kiểm Actor count, Event BeginPlay/LevelBP/Tick và CaseId trong log |
| TD-04 khác hình đáp án tưởng tượng | Đã giả định hướng hoặc độ dời không được hợp đồng bảo đảm; báo cáo loại bỏ kết quả hợp lệ hoặc ép điền bằng chứng giả | Bỏ tọa độ đoán, giữ tập điều kiện và ghi Actual của phiên đang dùng |
| Deferred có ref nhưng hệ thống khác dùng không đúng | Đăng ký Candidate chưa hoàn tất hoặc quên FinishSpawning; UI hoặc registry có thể tiêu thụ dữ liệu đang dở | Xác định điểm hoàn tất duy nhất rồi mới công bố; kiểm đường hủy |
| Bản test sau khác vì Pawn hoặc Token cũ | Baseline bị thêm vật cản hay tích lũy trong cùng World; kết quả mới bị quy nhầm cho policy | Phiên mới mỗi hàng, loại collision ngoài fixture hoặc ghi nó như biến mới |
| Đọc Owner như quan hệ attach | Quyền sở hữu Actor và cây Transform bị nhập làm một; vị trí thực tế không đi theo quan hệ mà bên gọi đang giả định | Không dùng Owner thay cho attachment; lượt chuẩn để None và giữ root world Transform |
| Xử lý thất bại bằng retry liên tục | Không có giới hạn, phát sinh nhiều request/instance | Dừng một lượt có lý do; thiết kế retry như hợp đồng riêng có khóa và giới hạn |

Một triệu chứng có nhiều nguyên nhân: giữ giả thuyết nhỏ, đổi một yếu tố rồi đối chiếu lại TD-01/02.

## 12. Bài thực hành

Các bài dùng đầy đủ dữ kiện ngay trong đề. Chỉ mở đáp án sau khi đã ghi cách làm và lý do.

### Bài 1. Phân loại bốn kết quả

Một bàn thử mới, một yêu cầu duy nhất, class đúng và geometry đã khóa:

- A: ID ba dấu cách, value 7, vị trí F, policy strict.
- B: ID `T-100`, value 7, vị trí F, policy strict.
- C: ID `T-100`, value 7, vị trí O, policy strict.
- D: ID `T-100`, value 7, vị trí O, AlwaysSpawn.

Với A–D, hãy ghi AttemptCount, CreatedCount mong đợi; phân biệt “input bị từ chối”, “spawn bị từ chối” và “object có thể tồn tại nhưng vị trí không đạt ô trống”. Nêu điều kiện khiến kết luận phải giữ BLOCKED thay vì đoán.

### Bài 2. Đọc một kết quả Adjust

Token có root extent (25,25,25), Scale 1, Rotation 0. Blocker tâm (200,0,100), extent (60,60,60). Một **bản ghi giả lập** cho biết Requested = (200,0,100), Actual = (200,90,100), ReturnUsable = true. Luật sản phẩm cho phép lệch tâm không quá 50 cm.

Tính Delta, khoảng lệch, kết quả đối chiếu nội thất hai hộp và kết luận theo luật sản phẩm. Vì sao không được sửa Requested để nó khớp Actual trong báo cáo?

### Bài 3. Tìm lỗi truyền tham số

Một class ghi `IdSeenAtBeginPlay = ExhibitId` trong BeginPlay. Đường gọi truyền pin ExhibitId = `UNSET`, sau đó khi spawn trả về hợp lệ mới Set ExhibitId = `MUSEUM-4`. Log tại điểm ghi nhận có `IdSeenAtBeginPlay = UNSET`; giá trị hiện tại cuối graph là `MUSEUM-4`.

Giải thích hai giá trị khác nhau. Thiết kế lại đường gọi để construction/BeginPlay nhận ID cuối cùng, đồng thời nêu khi nào setter runtime vẫn hợp lý. Không thay snapshot ở bên gọi để “sửa” test.

### Bài 4. Kiểm tra Default thay vì đoán

Hai nhóm dùng cùng graph có Collision Handling Override = Default. Nhóm A dùng `BP_CardToken` có class-default DontSpawnIfColliding, nhóm B dùng `BP_CloudToken` có class-default AlwaysSpawn. Cả hai yêu cầu ô bị một blocker giống nhau chiếm.

Viết kế hoạch tối thiểu để chứng minh khác biệt có thể do class-default chứ không do algorithm ngẫu nhiên. Nêu dữ liệu phải giữ và một lượt override làm đối chứng.

### Bài 5. Sửa báo cáo có thành công giả

Bản ghi sau được gửi để nghiệm thu:

```text
Case = TD-02
AttemptCount = 1
CreatedCount = 1
ReturnUsable = false
LastSpawn = token_tu_luot_TD01
Actual = (0,0,0)
Status = PASS
Ghi chu: Khong thay vat nen chac bi collision, da tru 7 diem kho.
```

Chỉ ra ít nhất năm lỗi và viết lại cấu trúc bản ghi không bịa observed. Nêu phần nào phải chạy lại. Không được lấy Actor của TD-01 làm kết quả TD-02.

### Bài 6. Thiết kế biên deferred an toàn

Một function C++ tạo Candidate bằng deferred spawn, thêm Candidate vào danh sách vật phẩm ngay, gọi UI cập nhật rồi return trước FinishSpawning vì một nhánh xác thực thất bại.

Hãy vẽ lại các giai đoạn “xác thực – tạo đang dở – gán dữ liệu – hoàn tất – kiểm lại – công bố”, chỉ ra nhánh hủy và điều kiện không tăng bộ đếm. Giải thích vì sao ref khác null ở giữa không chứng minh Actor đã hoàn tất khởi tạo.

## 13. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án gợi ý Bài 1–6</summary>

### Bài 1

| Ca | AttemptCount | CreatedCount | Ý nghĩa |
|---|---:|---:|---|
| A | 0 | 0 | Guard trim ID từ chối trước gọi engine |
| B | 1 | 1 | Với điều kiện hợp lệ của fixture, tạo ở F và đối chiếu instance |
| C | 1 | 0 | Blocking ở O được policy strict từ chối trong baseline đã khóa |
| D | 1 | 1 khi không có nguyên nhân thất bại khác | Được tạo dù blocker; chưa đạt luật ô trống |

Không biến D thành cam kết mọi lần gọi AlwaysSpawn đều thành công. Nếu class/World không đúng, graph tự Destroy hoặc geometry sai mốc, giữ kết quả chưa xác định theo test và sửa baseline trước. Cần đọc kết quả thật, không thay bảng mong đợi thành observed.

### Bài 2

Delta = (0,90,0), khoảng lệch 90 cm. Chênh Y với blocker là 90 > 85 nên hai hộp tách theo Y trong mô hình không xoay của đề. Tuy nhiên 90 > 50, nên vị trí không đạt giới hạn lệch tâm của sản phẩm. Một instance sử dụng được và không xuyên blocker không đủ để đạt mọi ràng buộc.

Requested là ý định đầu vào đã khóa. Sửa nó thành Actual sẽ xóa bằng chứng điều chỉnh và che việc vượt giới hạn 50 cm. Giữ cả hai, thêm kết luận lý do không nhận placement. Bài toán thật còn phải kiểm những vật cản ngoài blocker của đề.

### Bài 3

Snapshot phản ánh dữ liệu tại điểm BeginPlay đã ghi; setter về sau chỉ thay biến hiện tại. Hai giá trị có thể đồng thời đúng theo thời gian. Đưa `MUSEUM-4` vào pin Expose on Spawn và xác nhận class/node/metadata thích hợp; với C++ có nhu cầu trước construction, dùng quy trình deferred đúng chữ ký của phiên bản và hoàn tất một lần.

Setter runtime vẫn thích hợp nếu đó là một thay đổi runtime có chủ đích, có API cập nhật những phần phụ thuộc và không bị giả làm dữ liệu đã có lúc khởi tạo. Gọi lại RefreshLabel có thể đổi nhãn hiện tại; không nên đổi snapshot để làm như quá khứ chưa xảy ra.

### Bài 4

Ghi class path, class-default, root shape/extent, query/response và input Transform của cả hai. Thử từng class trong phiên mới với Default, ghi ReturnUsable và Actual. Sau đó giữ mỗi class cùng geometry nhưng override DontSpawnIfColliding để so trên blocker; thêm lượt F không bị chặn để kiểm đường tạo.

Khác biệt giữa Default và override trên cùng class là bằng chứng hữu ích hơn việc hai class khác nhau cho hai kết quả. Nếu geometry giữa hai class không giống, chưa cô lập được mặc định; phải tạo đối chứng chung hoặc ghi đó là biến chưa kiểm soát.

### Bài 5

Các lỗi gồm: CreatedCount tăng khi ReturnUsable false; giữ ref TD-01; Actual 0 bị trình bày như dữ liệu thật; PASS không có cơ sở; tự quy collision mà thiếu nguyên nhân; trừ điểm kho không thuộc bằng chứng tạo; trộn hai phiên; thiếu baseline/engine/class.

Bản ghi hợp lý có các trường expected riêng và observed giữ những gì xác minh được. Nếu chỉ biết ref không hợp lệ, đặt ActualTransform null, LastSpawn None cho **kết quả mới**, CreatedCount chưa thể chấp nhận vì bộ đếm sai; đánh dấu FAIL hoặc cần chạy lại sau sửa graph. Không tự “sửa observed CreatedCount = 0” nếu chưa có bằng chứng của graph đã chỉnh.

Chạy lại từ phiên mới sau khi guard và bộ đếm đúng. Giao dịch kho phải được dừng/thiết kế lại theo hợp đồng riêng, không nối dây sau node spawn như test này.

### Bài 6

Xác thực dữ liệu ứng dụng trước khi cấp tài nguyên nếu có thể. Tạo Candidate deferred; nếu không hợp lệ thì trả fail không công bố. Gán dữ liệu cần trước construction; nếu nhánh hủy phát sinh, giải quyết Candidate theo đường cleanup đã thiết kế và không công bố. Khi hợp lệ, FinishSpawning một lần, kiểm instance/kết quả cần thiết rồi mới đăng ký và thông báo UI.

Ref đang dở chỉ cho thấy đã có đối tượng trong quá trình tạo, chưa chứng minh construction/component initialization và phần khởi động cần thiết đã hoàn tất. Bộ đếm “đã tạo sẵn sàng” không tăng tại điểm cấp Candidate. Bộ đếm thử có thể tăng theo định nghĩa riêng, nhưng phải khác bộ đếm thành công.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao Actor Class Reference và Actor Object Reference không thể dùng thay nhau trong báo cáo spawn?
2. Expose on Spawn giải quyết điều gì về hợp đồng dữ liệu, và không tự giải quyết điều gì về kiểm tra giá trị?
3. Khi nào Default tạo một sự phụ thuộc mà báo cáo phải ghi lại?
4. Hai lựa chọn Adjust khác nhau ở nhánh không giải quyết được blocking ra sao?
5. Vì sao AlwaysSpawn không phải giấy chứng nhận vị trí hợp lệ của luật trò chơi?
6. Một Query Only root có thể dùng trong bàn thử không mô phỏng vật lý không; vì sao không nên dùng sự vắng mặt Hit Event làm kết luận duy nhất?
7. Những dữ kiện nào bị mất nếu bạn chỉ lưu ActualLocation mà không lưu RequestedLocation?
8. Vì sao Candidate deferred không nên được công bố cho hệ thống tính điểm trước bước hoàn tất và kiểm lại?

<details>
<summary>Gợi ý trả lời 8 câu tự kiểm tra</summary>

1. Class xác định loại để tạo; object ref xác định một instance cụ thể. Có class đúng không chứng minh lượt gọi đã trả instance, còn đọc một instance bất kỳ không chứng minh nó thuộc yêu cầu mới.
2. Nó cho đường gọi truyền cấu hình tại lúc tạo theo cơ chế Blueprint tương ứng. Nó không thay guard của ứng dụng, không tự chứng minh ID hợp lệ, không là giao dịch lưu dữ liệu và không bảo đảm mọi class động có cùng pin.
3. Khi node lấy lựa chọn từ class thay vì chỉ định tường minh. Class path và default thực tế là một phần đầu vào; đổi class có thể đổi hành vi mà graph bề ngoài vẫn ghi Default.
4. Cả hai có ý định thử điều chỉnh; bản Always vẫn cho tạo theo lựa chọn collision khi không giải quyết được, còn bản DontSpawn từ chối nếu không tìm được vị trí phù hợp. Trong cả hai, phải đọc kết quả thật và xử lý nguyên nhân thất bại khác.
5. Nó có thể tạo instance ở nơi chồng blocker. Luật ô, khoảng lệch, mặt sàn và quyền cấp vật phẩm là những điều kiện riêng; ReturnUsable không gộp tất cả thành một kết quả.
6. Có, bàn thử cần query chứ không cần lực/vận tốc. Hit notification là một đường thông báo có điều kiện khác; không nhận sự kiện không đủ để bác bỏ blocking geometry đã cấu hình.
7. Mất ý định ban đầu, độ dời và cơ sở đánh giá giới hạn lệch. Không thể phân biệt spawn đúng nơi yêu cầu với spawn đã bị điều chỉnh hoặc dữ liệu đầu vào nhập sai.
8. Đối tượng ở giai đoạn giữa chưa có đầy đủ bằng chứng sẵn sàng. Công bố sớm có thể làm UI hoặc registry dùng trạng thái chưa hoàn tất và làm cleanup nhánh hủy không còn khép kín.

</details>

## 15. Checklist nghiệm thu

- [ ] Ghi được class path và instance thực tế nhận từ lượt gọi, không chỉ một tên nhìn thấy trong Outliner.
- [ ] Xác nhận hình root, extent, Scale, Rotation và collision response hai chiều đúng baseline.
- [ ] Giữ collision của phần nhìn riêng khỏi Box root; không để dữ liệu ID/value đổi geometry trong Construction Script.
- [ ] Kiểm tra các pin Expose on Spawn trên chính node đang được thực thi.
- [ ] Tách đầu vào từ chối, spawn attempt, instance tạo được và đánh giá placement thành các kết quả có nghĩa.
- [ ] Không có getter hay cập nhật gameplay nào dùng Return Value ở nhánh không hợp lệ.
- [ ] LastSpawn không dùng ref của lượt thành công cũ để đại diện lượt fail mới.
- [ ] Mỗi lượt TD dùng World thử mới, không còn Token hoặc đường gọi lặp của lượt trước.
- [ ] Ghi cả Requested và Actual, Delta cùng dung sai/luật áp dụng cho từng ca.
- [ ] Đối chiếu dữ liệu khởi tạo hiện tại với snapshot đúng thời điểm, không sửa snapshot từ bên gọi.
- [ ] Không dùng Default mà bỏ qua class-default; không dùng AlwaysSpawn để che baseline lỗi.
- [ ] Với Adjust, ghi vị trí thật và giới hạn kết luận, không điền hướng hoặc tọa độ đoán trước.
- [ ] Phân biệt pseudocode với đoạn compile được; đối chiếu overload/API theo phiên bản trước khi triển khai C++.
- [ ] Nếu dùng deferred, có một điểm FinishSpawning và đường hủy, kiểm lại trước công bố.
- [ ] Giữ expected, observed và NOT RUN/BLOCKED trung thực; chưa chạy bản đóng gói thì không ghi đã nghiệm thu bản đóng gói.

## Tài liệu tham khảo

Các tài liệu sau dùng để đối chiếu khái niệm/API. Ví dụ TokenDock, số liệu, graph, mã test và quyết định của bài là tình huống tự xây; chúng không phải kết quả chạy được công bố bởi Epic.

1. [Actor Lifecycle — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): vị trí construction, BeginPlay và đường deferred trong vòng đời.
2. [Blueprint Variables — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-variables-in-unreal-engine?application_version=5.6): biến Blueprint và Expose on Spawn.
3. [Collision Response Reference — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6): query, Object Type và response.
4. [Collision Overview — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-in-unreal-engine---overview?application_version=5.6): phân biệt cấu hình tương tác và các điều kiện thông báo.
5. [ESpawnActorCollisionHandlingMethod — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/ESpawnActorCollisionHandlingMeth-?application_version=5.5): nhóm policy; đối chiếu tên enum và tooltip trong bản đang dùng.
6. [FActorSpawnParameters — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/FActorSpawnParameters?application_version=5.5): cấu trúc tham số bổ sung, override collision và các trường có phạm vi khác nhau.
7. [UWorld::SpawnActorDeferred — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/UWorld/SpawnActorDeferred?application_version=5.5): dữ liệu trước construction và trách nhiệm hoàn tất.
8. [AActor::FinishSpawning — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AActor/FinishSpawning?application_version=5.5): bước hoàn tất trong đường deferred.
9. [Is Valid — Blueprint API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Utilities/IsValid): kiểm tra đối tượng sử dụng được; cần đối chiếu node tương ứng trong phiên bản dự án.
