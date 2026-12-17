# Transform của Actor và quan hệ với Root Component

> **Trọng tâm bài học:** Chọn mốc Transform đúng bằng cách truy Actor tới root và lần theo attachment parent của từng Scene Component. **Nguyên tắc cốt lõi:** Chốt điều kiện trước, chọn đúng Target và không gian, rồi đối chiếu world, relative cùng các mốc bất biến; một phần nhìn di chuyển không tự chứng minh cả Actor đã đổi vị trí.

## Mục tiêu học tập

1. Xác định Root Component và phân biệt vị trí Actor với vị trí phần hình học đang nhìn thấy.
2. Đọc và ghi World Transform cùng Relative Transform của một Component với đúng attachment parent.
3. Tính kết quả của việc dịch Actor, dịch một nhánh con và đặt một Component vào tọa độ thế giới theo dữ kiện đã giới hạn.
4. Giải thích phạm vi Sweep bằng loại root, collision response và hit của chính lệnh di chuyển.
5. Chỉ ra giả định bị phá khi physics, absolute flags hoặc scale phức tạp làm bảng dự đoán không còn áp dụng.

## 1. Bối cảnh và điều kiện thực hành

Một mô hình hiển thị đã đi sang bên phải, nhưng `Get Actor Location` vẫn trả tọa độ cũ. Điều đó chưa chứng minh Unreal Engine tính sai. Bạn có thể vừa dịch một Component con, trong khi gốc của Actor không đổi.

Bài này giải thích **mốc nào đại diện cho Actor**, cách tọa độ đi qua cây Component và vì sao lựa chọn Root Component liên quan trực tiếp tới thao tác di chuyển. Ta dùng một cụm trưng bày nhỏ, không có mạng, animation hay mô phỏng vật lý trong lượt chuẩn.

Các bảng số dưới đây là **kết quả suy luận từ dữ kiện đã chốt**, không phải nhật ký chạy Unreal. Khi tự thực hành, hãy ghi kết quả quan sát riêng; không đổi nhãn “chưa chạy” thành “đạt” chỉ vì bảng dự đoán hợp lý.

Chuẩn bị một dự án thử, một map riêng và quyền tạo Blueprint Actor. Các thao tác minh họa lấy UE 5.6 làm mốc giao diện; tên nhóm điều khiển có thể khác theo phiên bản hoặc bố cục. Các trang API được liên kết ở cuối có ghi riêng phiên bản khi khác mốc này.

Chỉ dùng tài nguyên hình học cơ bản có sẵn mà bạn được phép sử dụng. Không cần plugin, không cần sửa mesh nguồn và không thay đổi cấu hình dự án đang làm việc thật.

## 2. Actor không phải một khối hình học duy nhất

### 2.1. Một Actor, nhiều mốc

Theo tài liệu [Actors của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine?application_version=5.6), thông tin Transform mà ta gọi là “của Actor” được lấy từ Root Component, nếu Actor có gốc đó. `AActor` là lớp quản lý đối tượng; không nên tưởng tượng Actor giữ một bộ tọa độ độc lập cạnh bộ tọa độ của root.

Trong một cụm trưng bày, ba vị trí sau có thể khác nhau:

- **Gốc Actor:** điểm dùng để đặt cả cụm vào map.
- **Tâm mesh:** điểm gốc của Component hiển thị, còn chịu ảnh hưởng của pivot trong asset.
- **Điểm gắn nhãn:** một mốc có chủ ý ở phía trên hoặc bên cạnh mesh.

Vì thế, “tâm vật trông ở X = 500” không tự suy ra “Actor Location phải là X = 500”.

Thử đặt tên rõ cho các câu hỏi:

| Câu hỏi | Dữ liệu nên đọc |
|---|---|
| Cả cụm được đặt ở đâu? | Actor World Transform và Root World Transform |
| Nhánh trưng bày lệch gốc bao nhiêu? | Relative Transform của `Frame` so với root |
| Phần thân thực sự nằm ở đâu trong map? | World Transform của `Body` |
| Điểm nhãn nằm ở đâu? | World Location của `LabelAnchor` |
| Hình học có chạm mặt sàn không? | Transform kết hợp kích thước, pivot, rotation và collision thích hợp |

Không dùng một getter để trả lời tất cả các câu hỏi này.

### 2.2. Component có Transform không đồng nghĩa có va chạm

Bốn đối tượng cần phân biệt:

| Thành phần | Vai trò trong bài |
|---|---|
| Actor | Sở hữu cụm và các function điều khiển lượt thử |
| Scene Component | Giữ một mốc không gian; có thể làm root hoặc điểm trung gian |
| Static Mesh Component | Hiển thị mesh và có các khả năng collision tùy cấu hình |
| Actor Component thông thường | Có thể giữ hành vi trừu tượng, nhưng không tự có Transform không gian như Scene Component |

Một `SceneComponent` thuần có thể là root rất phù hợp để tổ chức hình học, nhưng **không tự tạo một khối va chạm**. API [USceneComponent](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USceneComponent?application_version=5.5) mô tả rõ giới hạn đó. Tên biến `Root` không biến một mốc trống thành collider.

Đây là lý do cần chọn root theo trách nhiệm của đối tượng thay vì chỉ để cây trông gọn.

## 3. Cây Component là một chuỗi quan hệ không gian

### 3.1. Cây của RootRig

Ta xây cụm `BP_RootRig` như sau:

```text
BP_RootRig — Actor
└── Root — Scene Component, Root Component
    ├── OriginViz — Static Mesh Component, chỉ đánh dấu gốc
    └── Frame — Scene Component, mốc của cụm trưng bày
        ├── Body — Static Mesh Component, thân hộp
        └── LabelAnchor — Scene Component, điểm gắn nhãn
            └── AnchorViz — Static Mesh Component, chỉ đánh dấu điểm nhãn
```

`Body` và `LabelAnchor` là hai con của `Frame`. Nhãn không làm con của `Body`, vì việc đổi kích thước phần thân không nên vô tình dời hoặc kéo giãn mốc nhãn.

Hãy phân biệt hai quan hệ:

- **Ownership:** Actor nào sở hữu Component?
- **Attachment:** Component đang lấy mốc tương đối theo Component cha nào?

Trong cấu trúc trên, tất cả Component thuộc `BP_RootRig`, nhưng cha trực tiếp của `LabelAnchor` là `Frame`, không phải root.

Epic mô tả Scene Component là cây có quan hệ attachment; việc gắn hai Actor cũng có thể được biểu diễn bằng root của Actor này gắn vào Component của Actor kia. Xem [Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6).

### 3.2. Không nhầm folder Outliner với attachment

Folder giúp sắp xếp Actor trong Editor. Đưa hai Actor vào cùng một folder không định nghĩa phép biến đổi cha–con.

Ngược lại, khi root của Actor A thực sự attach vào Component của Actor B, thay đổi B có thể ảnh hưởng World Transform của A. Một ảnh cây trong Outliner chưa đủ để biết bạn đã tạo loại quan hệ nào.

Khi điều tra một sai lệch, ghi **tên Component cha thực tế** hoặc kết quả `Get Attach Parent`, không chỉ chụp tên folder.

### 3.3. Root của Actor cũng có thể có cha

“Root” trong bài nghĩa là gốc đại diện cho **Actor này**, không có nghĩa chắc chắn không gắn vào bất kỳ thứ gì trong thế giới.

Nếu `BP_RootRig` được attach vào một ray trưng bày khác:

- `Root` vẫn là Root Component của `BP_RootRig`.
- World Transform của Actor vẫn được đọc theo root.
- Relative Transform của root lúc đó liên quan tới Component trên ray mà root đang attach.
- Các Component trong RootRig không vì thế đổi sang được sở hữu bởi Actor ray.

Đọc `Relative Location` của root mà không đọc attachment parent là một nguồn lỗi rất phổ biến.

## 4. World, Relative và hướng thao tác không phải cùng một lựa chọn

### 4.1. Một điểm, hai cách mô tả

**World Location** trả lời vị trí trong hệ tọa độ chung của map.

**Relative Location** trả lời độ lệch so với mốc cha trực tiếp, trong các điều kiện attachment và absolute flags đang áp dụng.

Đổi cách mô tả không nhất thiết đổi điểm trong thế giới. Ví dụ, một Component ở world X = 700 có thể có relative X = 200 nếu cha nằm tại world X = 500 và hai hệ trục trùng nhau.

Cũng đừng đổi “độ lệch 200” thành “đi thêm 200”:

- `Set Relative Location(200, 0, 0)` đặt tọa độ tương đối đích.
- Một phép cộng offset là một ý định khác.
- Gọi lặp một setter với cùng dữ kiện không có nghĩa mỗi lần lại đi thêm quãng đó.

### 4.2. Local gizmo không chứng minh các ô số đang là world hay relative

Gizmo World/Local chọn hướng trục cho thao tác trong viewport. Relative Transform của một Component lại gắn với parent.

Ví dụ, một Component có rotation riêng so với cha: hướng Local X của chính nó có thể không trùng hướng X của cha dùng để mô tả Relative Location.

Trong bài, hãy ghi đủ:

```text
Đang chọn: Frame
Attachment parent: Root
Đang đọc: Relative Location
Lệnh thực hiện: Set Relative Location
Hướng của parent ở world: Yaw 90°
```

Chỉ ghi “đang ở Local” sẽ thiếu thông tin để người khác tính lại kết quả.

Tài liệu [Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine?application_version=5.6) giúp đối chiếu các hệ trục và hướng gizmo. Tuy vậy, khi chọn node, vẫn cần đọc loại Target và không gian mà node đó nhận.

### 4.3. Đặt world có thể làm thay đổi số relative

Node [Set World Location](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetWorldLocation) đưa một Scene Component tới vị trí thế giới yêu cầu, đồng thời cập nhật tọa độ tương đối cần thiết.

Vì vậy, sau khi đặt world, nếu Relative Location đổi từ `(100,0,0)` sang một bộ số khác, điều đó có thể hoàn toàn đúng.

Ngược lại, đặt relative giữ nguyên bộ số cũng không giữ nguyên world khi parent bị dịch hoặc xoay.

Quy tắc thực hành là:

1. Chọn điều cần giữ: vị trí thế giới hay quan hệ với cha.
2. Chọn setter tương ứng.
3. Đọc lại cả relative và world.
4. Không kết luận chỉ từ một nhóm ô trong Details.

## 5. Tính vị trí qua cây bằng dữ kiện có giới hạn

### 5.1. Công thức cho lượt chuẩn

Lượt chuẩn dùng:

- Scale của root và `Frame` bằng `(1,1,1)`.
- Không có scale âm, scale bằng 0 hoặc scale không đều trên các mốc cha.
- Không dùng absolute transform.
- Không socket, không animation, không physics.
- Các Component đã thuộc cùng cây ổn định.

Khi ấy, vị trí một con có thể hiểu bằng:

```text
Điểm con trong world =
    vị trí cha trong world
    + độ lệch tương đối của con sau khi xoay theo cha
```

Đây là công thức vị trí của **ca đã giới hạn**, không phải lời khuyên cộng từng trường Location, Rotation, Scale cho mọi hierarchy.

Khi có scale của cha, độ lệch con còn chịu scale đó. Khi có rotation qua nhiều tầng, phải ghép đúng chuỗi; không cộng các góc Euler tùy ý để thay cho phép hợp thành Transform.

### 5.2. Dữ kiện ban đầu

Đặt Actor A tại:

```text
Actor A / Root:
World Location = (300, 200, 0) cm
World Rotation = Pitch 0°, Yaw 90°, Roll 0°
World Scale    = (1, 1, 1)

Frame, con của Root:
Relative Location = (100, 0, 0) cm
Relative Rotation = (0, 0, 0)
Relative Scale    = (1, 1, 1)

Body, con của Frame:
Relative Location = (0, 0, 25) cm
Relative Rotation = (0, 0, 0)
Relative Scale    = (1, 1, 0.5)

LabelAnchor, con của Frame:
Relative Location = (0, 40, 100) cm
Relative Rotation = (0, 0, 0)
Relative Scale    = (1, 1, 1)
```

Trong ca chỉ có yaw dương 90°, hướng +X của cha quay về +Y world; +Y của cha quay về −X world. Z không đổi.

Do đó:

| Mốc | Relative Location so với cha | World Location suy ra |
|---|---|---|
| Root của A | Không dùng cột này để suy luận một cha ngoài | (300, 200, 0) |
| Frame | (100, 0, 0) | (300, 300, 0) |
| Body | (0, 0, 25) | (300, 300, 25) |
| LabelAnchor | (0, 40, 100) | (260, 300, 100) |

Điểm nhãn không phải `(300,340,100)`: độ lệch +40 theo Y của `Frame` đã bị quay thành −40 theo X world.

### 5.3. Vì sao Body không kéo giãn mốc nhãn?

Body có Scale Z = 0.5. Nhưng `LabelAnchor` là **anh em** của Body trong cây, không phải con của Body.

Do vậy, scale của Body không nằm trên đường từ root tới `LabelAnchor`. Mốc nhãn vẫn cao 100 cm so với `Frame` trong lượt chuẩn.

Nếu bạn kéo `LabelAnchor` làm con Body mà giữ cùng số relative, bạn đã thay đổi chuỗi mốc. Không nên quy một kết quả mới cho lỗi số học trước khi kiểm tra cấu trúc cây.

## 6. Sản phẩm mẫu: dựng RootRig

### 6.1. Tạo vùng thử riêng

1. Tạo folder nội dung `/Game/RootRigLab`.
2. Tạo một map thử `L_RootRigLab`.
3. Tạo Blueprint kế thừa Actor, tên `BP_RootRig`.
4. Thêm Scene Component, đặt tên `Root` và biến nó thành root thay cho `DefaultSceneRoot`.
5. Tạo các Component theo đúng cây ở mục 3.1.
6. Kiểm tra cây bằng cách chọn từng Component và xác nhận parent trực tiếp.

Không dùng việc đặt tất cả tên trong một folder làm thay thế bước dựng hierarchy.

### 6.2. Thiết lập phần nhìn

Dùng Cube cơ bản cho `Body` và các dấu nhỏ nếu tài nguyên đó có trong bản engine của bạn:

| Component | Mesh và Transform tương đối | Collision / physics |
|---|---|---|
| OriginViz | Cube; Location (0,0,0), Rotation 0, Scale (0.1,0.1,0.1) | No Collision, Simulate Physics tắt |
| Body | Cube; Location (0,0,25), Rotation 0, Scale (1,1,0.5) | No Collision, Simulate Physics tắt |
| AnchorViz | Cube; Location (0,0,0), Rotation 0, Scale (0.1,0.1,0.1) | No Collision, Simulate Physics tắt |

`AnchorViz` là con của `LabelAnchor`, không phải của Body. Nó chỉ đánh dấu mốc, không thể hiện một hệ thống nhãn giao diện đã hoàn thiện.

Nếu dùng Cube có cạnh gốc 100 cm, Body cao 50 cm; tâm cao 25 cm so với `Frame` tạo đáy ở cùng độ cao với `Frame`. Nếu mesh khác kích thước hoặc pivot khác, bỏ kết luận hình học đó và đo lại. Không thay dữ kiện Transform để làm ảnh giống bảng rồi bỏ qua khác biệt asset.

Đặt các Component của lượt di chuyển runtime thành `Movable`. Không dùng “kéo được trong Editor” làm bằng chứng cho phép di chuyển trong game. Xem [Actor Mobility](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-mobility-in-unreal-engine?application_version=5.6).

### 6.3. Đặt hai instance

Đặt hai instance độc lập, không attach vào nhau:

| Instance | World Location | Yaw | CaseId ban đầu |
|---|---|---:|---:|
| Rig_A | (300, 200, 0) | 90° | 0 |
| Rig_B | (900, 200, 0) | 0° | 0 |

Cả hai Scale bằng 1, Pitch/Roll bằng 0. Frame và các con dùng các mặc định ở mục 5.2.

Rig_B là đối chứng. Với các phép thử chỉ nhắm Rig_A, B không được đổi. Nếu cả hai thay đổi ngoài dự kiến, kiểm tra bạn sửa Class Defaults hay một instance, chọn nhiều hay gọi nhầm danh sách Actor.

### 6.4. Chuẩn bị bộ đọc trạng thái

Trong `BP_RootRig`, tạo function `ReportRig` với đầu vào chuỗi `Stage`.

Function không sửa Transform. Nó chỉ thu và hiển thị:

```text
Stage
Self name
Actor Location
Root Component World Location
Frame Relative Location
Frame World Location
Body World Location
LabelAnchor World Location
Root Attach Parent name, hoặc None
```

Cách nối bằng Blueprint:

- Dùng `Get Actor Location` cho Self.
- Kéo reference `Root`, `Frame`, `Body`, `LabelAnchor` từ Components vào graph.
- Với Component, dùng các getter tương đối hoặc world tương ứng; một số phiên bản hiển thị tên như `Get World Location` hoặc `Get Component Location`.
- Đọc Relative Location từ đúng `Frame`, không từ một Actor reference.
- Dùng Format Text/Format String hoặc nối chuỗi có nhãn trường, rồi `Print String` với `Print to Log` bật.
- Nếu parent không hợp lệ, xuất `None` thay vì gọi lấy tên trên reference rỗng.

Ghi đầy đủ tên trường để hai bộ `(300,300,0)` và `(100,0,0)` không bị nhập nhằng.

Bạn không cần Tick để đọc trạng thái của năm phép thử này. Một lần báo trước và một lần báo sau thao tác đủ cho ca không animation/physics.

### 6.5. Chọn một ca cho mỗi lượt

Tạo biến Integer `CaseId`, bật Instance Editable, mặc định 0. Trong Event Graph:

```text
Event BeginPlay
  → ReportRig("Before")
  → Switch on Int: CaseId
      0: Không sửa Transform
      1: Set Actor Location, Self, New Location (400,200,0), Sweep false
      2: Set Relative Location, Frame, New Location (150,0,0), Sweep false
      3: Set World Location, Frame, New Location (600,400,0), Sweep false
      4: Set Actor Rotation, Self, Pitch 0 / Yaw 0 / Roll 0
      Default: In "Invalid CaseId", không di chuyển
  → ReportRig("After")
```

Trong graph thực, nối các nhánh hợp lệ tới lời gọi ReportRig sau thao tác hoặc đặt lời gọi ở cuối từng nhánh. Đừng ghép nhiều đầu ra execution bằng một dây không tồn tại; sơ đồ trên mô tả ý định, không phải file Blueprint đã nhập được.

Đối với các node có Teleport, giữ cùng thiết lập trong các lượt và ghi lại. Vì ca chuẩn không có physics, ta không dùng khác biệt Teleport để giải thích kết quả.

Không thêm Construction Script tự đặt lại vị trí, Timeline, Tick hay một component chuyển động khác. Chúng sẽ làm thay đổi bài toán trước khi bạn kịp so sánh.

### 6.6. Vì sao chọn cấu trúc và cách chạy này?

1. **Scene root giữ mốc đặt, Frame giữ offset trưng bày:** tách hai trách nhiệm giúp RR-02 thay một nhánh mà không đổi Actor Location. Đây là lựa chọn cho cụm hiển thị không physics, không phải lời khuyên dùng Scene root cho mọi vật cần blocking movement; bàn thử Sweep ở mục 9 kiểm tra riêng nhu cầu đó.
2. **Body và LabelAnchor là anh em:** scale của phần nhìn không nằm trên chuỗi tổ tiên của nhãn. Khi thay chiều cao Body, bạn có thể kiểm chứng yêu cầu “giữ mốc nhãn” mà không bù một offset tùy ý sau mỗi lần đổi mesh.
3. **CaseId chọn đúng một thao tác cho mỗi phiên:** các hàng RR-00–04 có cùng Before, nên khác biệt After có thể quy về thao tác đang xét. Ghép cả năm lệnh trong một phiên sẽ đổi đầu vào của các hàng sau và làm bảng đích mất ý nghĩa.
4. **Rig_B giữ vai trò đối chứng, ReportRig chỉ đọc:** B giúp phát hiện sửa sai phạm vi, còn function báo cáo không tự làm thay trạng thái đang cần giải thích. Log Before/After có nhãn trường hữu ích hơn một ảnh đẹp vì người nhận tính lại được từng mốc.

Nếu không xác nhận được parent, scale mốc hoặc trạng thái không physics, **dừng ca và đánh dấu BLOCKED**. Không nắn tọa độ con cho khớp ảnh, không bật Tick ép số và không thay root của Blueprint đang dùng thật để bỏ qua điều kiện chưa rõ.

## 7. Chạy năm lượt từ cùng một mốc

### 7.1. Nguyên tắc reset

Trước mỗi lượt:

1. Dừng Play nếu còn chạy.
2. Xác nhận map Editor vẫn có Rig_A tại mốc gốc, không lấy dữ liệu của phiên Play làm mặc định mới.
3. Chọn Rig_A và đặt đúng CaseId.
4. Giữ Rig_B ở CaseId = 0.
5. Bắt đầu phiên Play mới.
6. Thu Before/After của đúng instance A và trạng thái B.
7. Dừng và ghi kết luận; không dùng Keep Simulation Changes trong loạt thử này.

Nếu Before không đúng bảng gốc, đánh dấu lượt đó chưa hợp lệ. Không “sửa tiếp từ trạng thái hiện tại” rồi so với dự đoán của một mốc khác.

### 7.2. Kết quả đích của Rig_A

Các hàng dưới độc lập, không cộng dồn:

| Ca | Thao tác duy nhất | Actor/Root world | Frame relative | Frame world | Body world | LabelAnchor world |
|---|---|---|---|---|---|---|
| RR-00 | Giữ mốc | (300,200,0) | (100,0,0) | (300,300,0) | (300,300,25) | (260,300,100) |
| RR-01 | Đặt Actor Location (400,200,0) | (400,200,0) | (100,0,0) | (400,300,0) | (400,300,25) | (360,300,100) |
| RR-02 | Đặt Frame Relative Location (150,0,0) | (300,200,0) | (150,0,0) | (300,350,0) | (300,350,25) | (260,350,100) |
| RR-03 | Đặt Frame World Location (600,400,0) | (300,200,0) | (200,-300,0) | (600,400,0) | (600,400,25) | (560,400,100) |
| RR-04 | Đặt Actor Yaw = 0° | (300,200,0) | (100,0,0) | (400,200,0) | (400,200,25) | (400,240,100) |

RR-01 tới RR-03 giữ Actor Yaw = 90°. RR-04 đổi Yaw thành 0°. Các Scale của mốc cha vẫn bằng 1.

Trong RR-04, `Set Actor Rotation` chỉ đổi rotation; location vẫn là `(300,200,0)`, không phải `(400,200,0)` của RR-01.

### 7.3. Tính lại RR-03

Frame cần ở world `(600,400,0)`, trong khi root ở `(300,200,0)`:

```text
Delta world = (600,400,0) - (300,200,0)
            = (300,200,0)

Parent Yaw = 90°
Chuyển delta về hệ của parent:
Relative X = 200
Relative Y = -300
Relative Z = 0
```

Đặt relative `(300,200,0)` ở đây sẽ sai vì bạn mới trừ vị trí, chưa đảo phép xoay của parent.

Đây cũng là bằng chứng vì sao không nên “tự sửa Relative Location về số đẹp” sau khi một node world đã làm đúng công việc.

### 7.4. Bảng đối chứng

Rig_B không được nhắm bởi graph thao tác của A, nên kết quả đích ở mọi lượt:

```text
Actor / Root = (900,200,0)
Frame        = (1000,200,0)
Body         = (1000,200,25)
LabelAnchor  = (1000,240,100)
```

Nếu B đổi, ưu tiên điều tra phạm vi thao tác trước khi tranh luận về hệ tọa độ.

### 7.5. Phiếu bàn giao trung thực

Lưu một bản ghi theo mẫu:

```json
{
  "case": "RR-03",
  "engineVersion": null,
  "mapPackage": "/Game/RootRigLab/L_RootRigLab",
  "blueprintPackage": "/Game/RootRigLab/BP_RootRig",
  "measurementUnit": "cm",
  "actorYawDegrees": 90,
  "caseScope": "RR-03 độc lập từ mốc gốc, không physics, không absolute flags",
  "rootParentExpected": null,
  "instance": "Rig_A",
  "baselineValidated": false,
  "expected": {
    "actorWorldLocation": [300, 200, 0],
    "frameRelativeLocation": [200, -300, 0],
    "rootWorldLocation": [300, 200, 0],
    "frameWorldLocation": [600, 400, 0],
    "bodyWorldLocation": [600, 400, 25],
    "labelWorldLocation": [560, 400, 100],
    "controlRigBActorWorldLocation": [900, 200, 0],
    "controlRigBFrameWorldLocation": [1000, 200, 0],
    "controlRigBBodyWorldLocation": [1000, 200, 25],
    "controlRigBLabelWorldLocation": [1000, 240, 100]
  },
  "observed": null,
  "executionStatus": "NOT RUN"
}
```

Đây là mẫu đã điền **dữ kiện dự đoán**, không phải bằng chứng chạy. Sau khi thực hành, thay trường phiên bản, ghi Before/After thật và đặt trạng thái:

- PASS: dữ kiện đầu vào đúng và đầu ra được đối chiếu.
- FAIL: đầu vào đúng nhưng kết quả sai điều kiện đã chốt.
- BLOCKED: thiếu khả năng chạy hoặc thiết lập không đáp ứng ca.
- NOT RUN: chưa thực hiện.

Đầu ra tối thiểu của sản phẩm gồm ảnh hierarchy, bảng cài đặt A/B, log có nhãn trường của các ca đã chạy và một kết luận phân biệt “Actor đổi” với “một nhánh con đổi”.

### 7.6. Bộ bàn giao và điều kiện nghiệm thu

Một bộ RootRig hoàn chỉnh gồm `BP_RootRig`, map có A/B, function chỉ đọc `ReportRig`, graph CaseId và phiếu cho từng lượt. Đối chiếu trạng thái Editor sau lưu/mở lại để kiểm tra dữ liệu baseline đã ghi; các After runtime vẫn thuộc phiên Play và không được âm thầm lưu thành baseline mới. Người chưa thực hiện bước nào giữ `NOT RUN` ở bước đó.

| Cổng | Given — đầu vào | When — thao tác | Then — điều kiện cần đạt và bằng chứng |
|---|---|---|---|
| RR-G0 | Map đã lưu; A/B chưa attach; scale/rotation con và physics đúng mốc | Mở lại map, kiểm hierarchy rồi gọi ReportRig trước thao tác | Root là Scene; Frame là cha trực tiếp của Body/LabelAnchor; Before A khớp mục 5.2 và B khớp mục 7.4. Ghi phiên bản, parent và ảnh cây; thiếu một điều kiện thì không tiếp tục so After |
| RR-G1 | RR-G0 hợp lệ; A chọn CaseId = 1, B = 0 | Chạy một phiên mới | Actor/root A đổi tới (400,200,0), Frame relative vẫn (100,0,0); Frame/Body/LabelAnchor khớp hàng RR-01, toàn bộ mốc B giữ nguyên. Lưu cặp Before/After có tên instance |
| RR-G2 | Khôi phục mốc gốc; A chọn CaseId = 2, B = 0 | Chạy một phiên mới | Actor/root A vẫn (300,200,0), chỉ nhánh Frame đổi theo RR-02; ghi cả getter world và relative, không lấy ảnh thân hộp làm bằng chứng Actor đã dời |
| RR-G3 | Khôi phục mốc gốc; A chọn CaseId = 3, B = 0 | Đặt Frame world tới (600,400,0) | Phiếu JSON có dữ liệu observed thật khớp expected và Before hợp lệ; relative phải là (200,-300,0), không phải delta world (300,200,0). B không đổi |
| RR-G4 | Khôi phục mốc gốc; A chọn CaseId = 4, B = 0 | Đổi riêng Yaw A về 0° | Actor Location không đổi; mốc nhãn tới (400,240,100) cùng các mốc RR-04. Log phải tách location, rotation và CaseId để không lẫn kết quả RR-01 |
| RR-G5 | Bất kỳ lượt nào có Before lệch, root bị attach, absolute bật hoặc physics đang điều khiển Body | Kiểm điều kiện trước khi diễn giải kết quả | Đánh dấu BLOCKED cho phép so bảng chuẩn, giữ log sai lệch và lý do, đưa bản thử về mốc rồi tạo lượt mới. Không sửa observed hay nắn After để đạt bảng |
| RR-G6 | Nhánh Sweep được chọn riêng và hai biến thể S/C không cản nhau | Chạy từng biến thể theo mục 9 rồi đối chiếu root, actual location và hit | C phải có blocking hit trong điều kiện đã chốt; không ép tâm đúng tuyệt đối 270 cm. Báo cáo S/C tách khỏi RR-00–04; chưa thử nhánh này thì giữ NOT RUN, không suy từ ca không collision |

Dấu vết suy luận đầy đủ cho RR-03 là: baseline A (300,200,0), Yaw 90° → yêu cầu Frame world (600,400,0) → delta world (300,200,0) → đảo yaw thành relative (200,-300,0) → Actor/root giữ nguyên, Body world (600,400,25), LabelAnchor world (560,400,100). Chuỗi này giải thích **kết quả mong đợi**; chỉ log thực tế cùng Before hợp lệ mới quyết định PASS hay FAIL.

## 8. Actor attach vào Actor khác: số relative phải được đọc lại

Tạo nhánh thử riêng, không xen vào các lượt RR-00–04. Dùng Actor ray `BP_DisplayRail` với Scene root, không physics, World Location `(1000,0,0)`, rotation 0 và scale 1.

Lấy một RootRig A đúng mốc ban đầu. Khi dùng Attach Actor To Component, Target là A, Parent là root của ray; không đảo ngược hai đầu.

Các quy tắc Location/Rotation/Scale phải được chọn rõ. Epic giải thích [Keep Relative, Keep World và Snap to Target](https://dev.epicgames.com/documentation/en-us/unreal-engine/skeletal-mesh-sockets-in-unreal-engine?application_version=5.6) trong phần Dynamic Attachment; ở đây không dùng socket hay skeletal mesh.

| Quy tắc độc lập từ mốc A chưa attach | World Location của root A sau attach | Relative Location của root A sau attach |
|---|---|---|
| Keep World cho cả ba nhóm | (300,200,0) | (-700,200,0) |
| Keep Relative cho cả ba nhóm | (1300,200,0) | (300,200,0) |
| Snap to Target cho cả ba nhóm | (1000,0,0) | (0,0,0) |

Với Keep World, Yaw world vẫn 90°. Với Snap cả rotation, A nhận hướng của ray, nên Yaw world thành 0° trong dữ kiện này.

Bảng giả định root A trước attach chưa có parent, các số relative ban đầu trùng với world, và không có scale khác 1. Không dùng bảng cho một Actor đã bị attach hoặc có absolute flags mà không dựng lại mốc.

Sau nhánh Keep World, dịch ray từ X = 1000 tới 1100:

- Actor A tới world `(400,200,0)`.
- Relative Location của root A vẫn `(-700,200,0)`.
- Bạn không cần đổi quyền sở hữu Component để có sự kế thừa chuyển động này.

Nếu detach để giữ nguyên chỗ đang đứng, chọn quy tắc giữ world tương ứng và đọc lại. Không cho rằng tắt một liên kết ở giao diện bất kỳ sẽ tự bảo toàn cùng một ý nghĩa số học.

## 9. Root và Sweep: hình đang thấy không quyết định toàn bộ phép kiểm tra va chạm

### 9.1. Phạm vi của một lệnh di chuyển Actor

Theo tham số `bSweep` của [SetActorLocation](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/SetActorLocation?application_version=5.5), phép di chuyển Actor quét root để tìm blocking collision; các con không được quét riêng như một tập hình ghép chỉ vì chúng đi cùng Actor.

Điều này không có nghĩa “Component con không bao giờ có collision”. Nó có thể tham gia các cơ chế khác, nhưng không nên gán cho một lệnh di chuyển root khả năng mà lệnh đó không hứa.

Cần đọc cùng ba dữ kiện:

1. Root thực tế là loại gì?
2. Hình root có collision phù hợp không?
3. Đối tượng cản có phản hồi Block với kênh của phép thử không?

`Sweep = true` không bù được việc thiếu một hình va chạm phù hợp ở root.

### 9.2. Bàn thử phụ, không sửa RootRig chuẩn

Nếu muốn kiểm tra, tạo Actor mới trong vùng thử, không thay root của Blueprint đang có instance quan trọng.

**Biến thể S:** Scene root; một Box Collision con có half extent `(20,20,20)`.

**Biến thể C:** Box Collision đó là root.

Cả hai:

- Không Simulate Physics.
- Movable.
- Hình hộp tại local origin; không có offset hoặc scale khác 1.
- Box dùng Query collision phù hợp, Object Type WorldDynamic và phản hồi Block WorldStatic.
- Phần mesh minh họa dùng No Collision.
- Không movement component, không Tick hoặc animation di chuyển.
- Mỗi lượt chỉ dùng một Actor, không để hai biến thể cản nhau.

Đặt tường Cube thử tại `(300,-500,100)`, kích thước `(20,400,400)` cm, với collision chặn WorldDynamic. Nếu mesh Cube nguồn không cạnh 100 cm, tính Scale từ kích thước thật. Xác nhận tường là WorldStatic và có hình collision, không chỉ có mặt nhìn thấy.

Đặt root của biến thể ở `(0,-500,100)`; gọi một lần Set Actor Location tới `(600,-500,100)` với Sweep bật. Ghi Before, vị trí thực tế After và `Sweep Hit Result`.

Kỳ vọng để đối chiếu:

- C có hình root quét qua tường, nên phải phát hiện blocking hit và không tới đích ở phía sau trong điều kiện đã chốt.
- Theo hình học lý tưởng, tâm hộp chạm mặt gần tường quanh X = 270 cm: mặt tường ở X = 290, bán kính hộp theo X là 20.
- Không buộc một hệ vật lý phải trả đúng số 270.000000. Có thể có khoảng lùi và sai số tiếp xúc; đọc hit, tọa độ và sự xuyên hình thay vì chỉ so một số thập phân.
- S không được xem là có cùng phép quét hộp như C. Box ở con không tự biến thành hình được Set Actor Location quét cho root Scene; có thể thấy cả cụm tới đích dù đường đi cắt tường.

Nếu C cũng xuyên, trước tiên kiểm tra collision response, hình root và có thực sự bật Sweep. Nếu kết quả khác khi thêm physics hoặc movement component, bài thử đã đổi điều kiện, chưa phải bằng chứng phản bác kết quả của ca tối giản.

Không dùng Sweep như lời cam kết chống mọi xuyên vật trong game hoàn chỉnh. Tốc độ, rotation, nhiều hình collision và cơ chế di chuyển cần thiết kế/kiểm tra riêng.

## 10. Những giới hạn cần giữ rõ

### 10.1. Simulate Physics có thể đổi quan hệ attachment

Đối với một Primitive Component có một rigid body đơn giản, bật mô phỏng có thể tách nó khỏi attachment; tắt mô phỏng không có nghĩa tự gắn trở lại. Xem mô tả [PrimitiveComponent của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PrimitiveComponent?application_version=5.6), phần Set Simulate Physics. Đây là tài liệu API tham khảo hành vi, không phải yêu cầu chạy Python.

Hậu quả có thể thấy: mesh di chuyển do physics nhưng root Scene và Actor Location không đi theo mesh như bạn tưởng. Đừng sửa bằng cách chép tọa độ mesh vào Actor mỗi Tick mà chưa chọn rõ ai là chủ chuyển động.

Cần quyết định:

- Đối tượng được điều khiển bằng các lệnh Transform không mô phỏng?
- Hay một body vật lý là mốc đại diện thích hợp?
- Khi chuyển trạng thái, ai giữ attachment, velocity và dữ liệu bàn giao?

Bài này không thiết kế cơ chế chuyển qua lại giữa kinematic và physics. Giữ simulation tắt trong RootRig chuẩn.

### 10.2. Absolute flags là ngoại lệ có chủ ý

Scene Component có các lựa chọn giữ riêng Location, Rotation hoặc Scale theo world thay vì kế thừa theo cách thông thường; API SetAbsolute mô tả ba cờ riêng.

Nếu một con không đi theo cha, đừng lập tức bật/tắt hàng loạt. Ghi cờ nào đang khác mốc và xem đó có phải chủ ý của camera, nhãn hoặc cơ chế khác không.

Một Component có thể kế thừa rotation nhưng không theo location như bạn đang dự đoán. Khi ấy, công thức đơn giản của mục 5 không còn đủ dữ kiện. Không “chữa” bằng tăng offset cho đến khi nhìn đúng.

### 10.3. Non-uniform scale và rotation cần được kiểm tra riêng

Scale `(2,1,1)` ở cha không giống scale đều `(2,2,2)`. Nếu phối với rotation ở nhiều tầng, đừng giả định mọi hình học mong muốn đều biểu diễn chính xác bằng một bộ Translation–Rotation–Scale đơn giản; shear là một vấn đề khác.

Trong học tập:

- Dùng scale 1 cho root và các mốc trung gian trước.
- Thay kích thước phần nhìn ở Component dành cho phần nhìn.
- Đặt điểm nhãn là anh em của phần nhìn nếu không muốn nó thừa kế scale của mesh.
- Nếu phải dùng scale không đều trên cha, thiết kế thêm ca đo world/relative và kiểm chứng hình học, không tái dùng bảng cũ.

Scale bằng 0 cũng làm việc chuyển ngược giữa các không gian không còn là một phép chia hợp lệ như bạn đang mong đợi. Không lấy scale âm hoặc 0 làm đầu vào “thử nhanh” cho bài chuẩn.

### 10.4. Đổi root là thay cấu trúc, không phải chỉnh giao diện

Khi đổi Root Component của một class đã có instance, cần xem lại:

- Quan hệ attachment và các offset đã lưu.
- Các node đang tham chiếu Component cũ.
- Hình va chạm đại diện cho di chuyển.
- Các biến thể Blueprint con và dữ liệu instance.
- Các ca save/reopen và runtime.

Không kéo một mesh lên root trong dự án thật chỉ vì muốn Actor Location bằng tâm mesh. Có thể mốc root hiện tại đang giữ một hợp đồng thiết kế đúng.

## 11. Chọn thao tác theo điều cần thay đổi

| Ý định | Đích hợp lý trong bài | Điều cần đọc lại |
|---|---|---|
| Dịch cả cụm RootRig theo world | Actor / root | Actor world, root world và các mốc con |
| Dịch cụm hình học nhưng giữ mốc đặt Actor | Frame relative | Actor không đổi; Frame relative và world |
| Đưa điểm trung gian tới một tọa độ map cụ thể | Frame world | Relative mới và các mốc phụ thuộc |
| Đổi kích thước thân nhưng không dời nhãn | Body scale | Kích thước thân; LabelAnchor world không đổi nếu các mốc khác giữ nguyên |
| Gắn cả cụm lên ray mà không nhảy vị trí | Root A attach với Keep World | Parent mới, world giữ nguyên, relative tính lại |
| Di chuyển có blocking sweep đại diện bằng một hộp | Root collision được thiết kế phù hợp | Hit result và vị trí root thực tế, không chỉ lệnh đích |

Không có quy tắc “luôn chỉnh Actor” hoặc “luôn chỉnh mesh”. Một bước đúng phải phục vụ đúng hợp đồng: mốc nào được phép đổi, mốc nào phải giữ.

```mermaid
flowchart TD
    A[Xác định thay đổi cần có] --> B{Cả đối tượng hay một nhánh?}
    B -->|Cả đối tượng| C[Đọc Root Component và parent ngoài]
    B -->|Một nhánh| D[Chọn Scene Component đúng]
    C --> E{Di chuyển có kiểm tra cản?}
    E -->|Có| F[Kiểm root collision và response]
    E -->|Không| G[Chọn world hoặc relative theo ý định]
    F --> G
    D --> H[Đọc parent và absolute flags]
    H --> G
    G --> I[Chụp mốc trước]
    I --> J[Thực hiện một thay đổi]
    J --> K[Đọc world và relative sau]
    K --> L{Giả định còn đúng?}
    L -->|Không| M[Dừng và tách physics hoặc scale phức tạp]
    L -->|Có| N[Đối chiếu mốc bất biến và ghi bằng chứng]
```

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Hệ quả nếu sửa theo cảm giác | Cách xử lý có bằng chứng |
|---|---|---|---|
| Mesh đi nhưng Actor Location không đổi | Đang sửa Body hoặc Frame, không sửa root | Dời Actor thêm lần nữa làm cả cụm lệch | Đọc root world và Body world; xác định mốc nào thật sự phải đổi |
| Root đi nhưng nhãn không theo như dự đoán | Nhãn khác parent, có absolute flag hoặc physics | Chồng thêm offset che nguyên nhân | Ghi chain cha và cờ kế thừa, đưa về đúng điều kiện trước khi tính |
| Relative “bị đổi số” sau lệnh world | Node world tính lại relative để đạt đích | Ép số relative cũ làm sai world vừa đặt | So world đích và parent; coi relative mới là kết quả cần giải thích |
| Cộng 100 vào world X nhưng vật đi hướng khác | Đang dùng setter/offset ở không gian khác | Sửa liên tiếp và mất mốc | Ghi tên node, Target, space và rotation của parent |
| Scale thân kéo nhãn méo | LabelAnchor làm con Body | Nhãn phụ thuộc kích thước phần nhìn | Chuyển trách nhiệm sang mốc trung gian thích hợp trên bản thử rồi nghiệm thu lại |
| Hai rig cùng đổi | Sửa class hoặc chọn/gọi nhiều instance | Mất đối chứng, hiểu sai inheritance | Giữ B mốc, ghi rõ tên Self và nơi sửa mặc định/instance |
| Sweep bật nhưng xuyên tường | Root Scene không có hình, collision sai hoặc đang đọc con | Thêm nhiều collider con mà không đổi phép quét | Kiểm root thực tế, responses và hit của lệnh di chuyển |
| Cube dừng khác 270 cm một chút | Contact margin hoặc dữ kiện kích thước khác | Chốt sai thất bại hoặc nắn vị trí bằng tay | Xác nhận hình/scale, hit blocking, độ xuyên và sai số trước khi kết luận |
| Actor attach vào ray bị nhảy | Chọn Keep Relative khi muốn giữ world | Sửa local số tùy ý, khó bàn giao | Tái lập mốc rồi chọn rule đúng, ghi world và relative trước/sau |
| Dừng physics nhưng body không trở lại cây cũ | Bắt đầu simulation đã đổi attachment | Bật/tắt lặp lại và nhân thêm trạng thái khó hiểu | Dừng ca chuẩn, ghi attachment thật; thiết kế chuyển trạng thái riêng |
| Nhìn trong Editor đúng nhưng runtime không đổi | Mobility không phù hợp hoặc logic khác ghi đè | Dùng Tick ép Transform, tạo tranh chấp | Kiểm mobility và nơi cập nhật, thu Before/After của một lệnh |
| Bảng dự đoán không khớp từ hàng đầu | Before sai, mesh/pivot khác hoặc cha ngoài chưa ghi | Tiếp tục chạy rồi gán mọi sai lệch cho engine | Đánh dấu baseline chưa đạt, sửa đầu vào rồi chạy lại ca độc lập |

## 13. Bài thực hành

Các bài dưới có đủ dữ kiện độc lập. Viết kết quả trước khi xem phần gợi ý.

### Bài 1. Tính ba mốc

Actor A có root world `(200,100,0)`, Yaw 0°, Scale 1. Frame là con root, relative `(80,20,0)`. Body là con Frame, relative `(0,0,30)`. LabelAnchor cũng là con Frame, relative `(0,-40,100)`. Các rotation con bằng 0, scale mốc bằng 1, không physics/absolute.

1. Tính world của Frame, Body và LabelAnchor.
2. Đặt Frame relative thành `(120,20,0)`. Actor Location và ba mốc world đổi thế nào?
3. Giải thích vì sao không cần đổi Actor Location để thực hiện yêu cầu ở câu 2.

### Bài 2. Đặt world dưới cha xoay

Root world `(500,300,0)`, Yaw 90°, Scale 1. Một Scene Component con cần world `(650,500,40)`; không có tầng trung gian hoặc absolute flags.

1. Tính Relative Location cần có.
2. Nếu lập trình viên chỉ lấy world con trừ world cha rồi đưa kết quả vào Set Relative Location, world nào sẽ xuất hiện?
3. Chọn node phù hợp nếu đầu vào nghiệp vụ vốn là tọa độ world đích.

### Bài 3. Chọn hierarchy cho nhãn

Một bảng trưng bày có:

```text
Root: world (0,0,0), rotation 0, scale 1
Body: con Root, relative location (0,0,50), scale (1,1,2)
LabelAnchor: cần giữ ở world (0,0,180) khi chiều cao Body thay đổi
```

Nhóm đề xuất đặt LabelAnchor làm con Body với relative `(0,0,65)`, vì hiện tại `50 + 2 × 65 = 180`.

1. Sau khi Body đổi Scale Z từ 2 xuống 1, LabelAnchor world sẽ ở đâu nếu giữ cấu trúc đó?
2. Đề xuất một cấu trúc khác phù hợp yêu cầu mốc nhãn cố định.
3. Nêu một phép kiểm chứng để phân biệt “nhìn tạm đúng” với “đúng trách nhiệm”.

### Bài 4. Đọc một báo cáo Sweep

Một Actor có Scene root, Box Collision con ở relative origin, không physics. Hộp con và tường có response Block đúng, nhưng một lệnh Set Actor Location với Sweep bật vẫn đưa Actor qua tường.

Một bạn kết luận: “Chỉ cần thêm Static Mesh thứ hai có collision là chắc chắn hết lỗi.”

1. Điều gì trong kết luận chưa có cơ sở?
2. Cần ghi thêm hai loại bằng chứng nào?
3. Nêu phương án thiết kế thử trên Actor mới để kiểm tra vai trò root mà không phá Actor hiện có.

### Bài 5. Keep World và trách nhiệm của root

Ray có world `(800,100,0)`, Yaw 0°, Scale 1. Root của Actor A chưa attach, world `(100,300,0)`, Yaw 0°, Scale 1.

1. Attach root A vào root ray với Keep World: relative location mới là gì?
2. Ray đi tới `(850,100,0)`; A world tới đâu nếu không có yếu tố khác?
3. Một mesh con của A có relative `(40,0,20)`. World của mesh sau bước 2 là gì?
4. Actor Location có buộc phải bằng vị trí mesh đó không?

## 14. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án Bài 1–5</summary>

**Bài 1**

1. Frame = `(280,120,0)`; Body = `(280,120,30)`; LabelAnchor = `(280,80,100)`.
2. Frame = `(320,120,0)`; Body = `(320,120,30)`; LabelAnchor = `(320,80,100)`. Actor vẫn `(200,100,0)`.
3. Yêu cầu thay quan hệ của một nhánh với root, không thay mốc đặt cả Actor. Không có rotation hoặc scale cha phức tạp nên các phép cộng ở bài này hợp lệ.

**Bài 2**

1. Delta world = `(150,200,40)`. Đảo yaw 90° cho relative `(200,-150,40)`.
2. Nếu đặt nhầm relative `(150,200,40)`, nó quay thành delta world `(-200,150,40)`; con tới `(300,450,40)`.
3. Dùng Set World Location của đúng Scene Component. Vẫn đọc relative sau lệnh để giải thích kết quả; không đổi nó về bộ số vừa trừ theo world.

**Bài 3**

1. Với hierarchy cũ, nhãn tới `(0,0,115)`, vì 50 + 1 × 65 = 115.
2. Đặt LabelAnchor làm con Root, relative `(0,0,180)`, hoặc làm con một mốc trung gian không chịu scale của Body. Đây là lựa chọn theo yêu cầu nhãn cố định, không phải quy tắc mọi nhãn đều phải độc lập thân.
3. Giữ root, đổi Body Scale Z qua 1 và 2 rồi đọc LabelAnchor world; nhãn phải giữ 180. Đo ở hai trạng thái giúp phát hiện phụ thuộc bị ẩn trong một ảnh duy nhất.

**Bài 4**

1. Lệnh di chuyển Actor không tự quét tất cả hình con. Thêm mesh con không chứng minh đã thay đổi hình root được lệnh dùng; chữ “chắc chắn” bỏ qua cơ chế.
2. Ghi hierarchy/loại root và cấu hình collision; ghi Before/After kèm Sweep Hit Result của chính lệnh. Một ảnh tường có mesh chưa đủ.
3. Tạo hai Actor thử tối giản: một Scene root + Box con, một Box root. Dùng cùng kích thước, response, vị trí và lệnh, chạy riêng từng lượt không physics. Không đổi root Blueprint sản xuất ngay trong khi điều tra.

**Bài 5**

1. Relative = `(-700,200,0)`, vì world cần giữ nguyên tại `(100,300,0)`.
2. A tới `(150,300,0)`; ray tăng 50 theo X và relative giữ nguyên.
3. Mesh tới `(190,300,20)`, vì mọi rotation/scale cha đều đơn giản ở bài này.
4. Không. Actor world theo root là `(150,300,0)`; mesh có offset riêng. Hai số khác nhau đúng với thiết kế đã nêu.

</details>

## 15. Câu hỏi tự kiểm tra

Trước khi chuyển sang spawn, hủy hoặc vòng đời Actor, hãy tự trả lời:

1. Vì sao một Actor có thể chứa nhiều Scene Component mà chỉ có một mốc root đại diện?
2. Đọc Relative Location mà không biết parent thiếu điều gì?
3. Vì sao đổi World/Local gizmo không thay thế việc đọc tên node và loại Target?
4. Set World Location có thể làm relative đổi mà không phải lỗi ở đâu?
5. Sweep của một lệnh di chuyển Actor cho bạn kết luận gì về các collider con?
6. Khi mesh bắt đầu Simulate Physics, hai dữ kiện nào phải kiểm tra lại trước khi dùng công thức hierarchy cũ?
7. Trường “expected” trong phiếu JSON có đủ làm bằng chứng PASS không?

<details>
<summary>Gợi ý cho 7 câu tự kiểm tra</summary>

1. Actor quản lý nhiều bộ phận nhưng các API Transform ở cấp Actor cần một mốc nhất quán. Root đại diện mốc đó, còn các bộ phận có offset/hành vi riêng.
2. Thiếu điểm gốc, hướng trục, scale và các ngoại lệ kế thừa. Cùng một vector relative có thể cho world khác ở hai parent.
3. Gizmo là điều khiển thao tác; node có hợp đồng không gian riêng và Target có thể là Actor hoặc Component. Một icon không xác nhận cả hai điều đó.
4. Node tính lại tọa độ trong hệ cha để đạt điểm world đích. Phải đối chiếu world với yêu cầu và giải thích relative mới, không ép giữ cả hai khi điều kiện không cho phép.
5. Nó không chứng minh mọi collider con đã được quét độc lập. Phải xem root có hình phù hợp và lệnh đã trả hit gì.
6. Kiểm lại attachment parent và ai đang điều khiển world transform. Physics có thể làm giả định “con còn theo root như cũ” không đúng.
7. Không. Expected chỉ nêu kết quả cần đạt; phải có dữ kiện đầu vào hợp lệ và observed thật của lượt chạy tương ứng.

</details>

## Checklist nghiệm thu

- [ ] Chụp hierarchy có tên root và parent trực tiếp của Frame, Body, LabelAnchor.
- [ ] Ghi world của Actor và root để xác định mốc đại diện, không nhầm tâm Body.
- [ ] Ghi Scale/Rotation/absolute flags của root và Frame; chỉ dùng bảng số khi các giá trị khớp điều kiện chuẩn.
- [ ] Tách tên getter world với getter relative trong log.
- [ ] Chạy từng RR-00–04 từ mốc độc lập, hoặc giữ NOT RUN nếu chưa chạy.
- [ ] Giữ Rig_B làm đối chứng và kiểm nó không bị thay đổi ngoài ý muốn.
- [ ] Đối chiếu riêng ca Set World Location với relative được tính lại.
- [ ] Khi thử attachment ngoài, ghi rule và parent trước/sau.
- [ ] Khi thử Sweep, ghi loại root, collision response, actual location và hit.
- [ ] Không trộn kết quả không physics với kết quả đã bật simulation.
- [ ] Không đổi root của class đang dùng thật chỉ để làm các số “trông giống nhau”.
- [ ] Mở lại map đã lưu, xác nhận baseline A/B còn đúng; bàn giao expected và observed riêng, chưa kiểm bước nào thì giữ NOT RUN cho bước đó.

Kết luận ngắn: **Actor Transform là mốc của root, không phải lời hứa rằng mọi phần nhìn đều nằm ngay tại mốc đó.** Đọc đúng cây, đúng không gian và đúng thành phần chịu trách nhiệm chuyển động sẽ giúp bạn chọn thao tác trước khi phải chữa các offset khó hiểu.

## Tài liệu tham khảo

- [Actors, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine?application_version=5.6): vai trò Actor và dữ liệu Transform lấy từ root.
- [Components, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6): loại Component, hierarchy và attachment.
- [Coordinate System and Spaces, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine?application_version=5.6): hệ tọa độ và hướng gizmo.
- [Actor Mobility, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-mobility-in-unreal-engine?application_version=5.6): giới hạn di chuyển theo mobility.
- [USceneComponent, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USceneComponent?application_version=5.5): mốc Scene không có collision riêng; các lựa chọn world/relative và SetAbsolute. Trang API này có mốc khác tài liệu khái niệm; kiểm lại chữ ký trong bản engine bạn dùng.
- [Set World Location, Blueprint API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Transformation/SetWorldLocation): đặt world và cập nhật relative; các tham số Sweep/Teleport.
- [AActor::SetActorLocation, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/SetActorLocation?application_version=5.5): phạm vi quét root và thông tin trả về. Xem tooltip/chữ ký của bản engine thực tế khi triển khai.
- [Skeletal Mesh Sockets, UE 5.6, mục Dynamic Attachment](https://dev.epicgames.com/documentation/en-us/unreal-engine/skeletal-mesh-sockets-in-unreal-engine?application_version=5.6): ý nghĩa các quy tắc giữ relative/world hoặc snap. Bài này chỉ dùng phần quy tắc, không yêu cầu dựng socket.
- [PrimitiveComponent, API UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/PrimitiveComponent?application_version=5.6): tham khảo hành vi Set Simulate Physics; không chạy Python trong bài.
