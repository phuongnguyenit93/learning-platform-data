# Sử dụng Physics Material để kiểm soát ma sát và độ nảy

> **Trọng tâm:** Physical Material mô tả phản ứng tiếp xúc, không phải màu sắc hay độ bóng của bề mặt. Muốn giải thích một khối đồ chơi ảo trượt hoặc nảy, cần biết cả hai vật liệu đang tiếp xúc, cách kết hợp hệ số và điều kiện mô phỏng. Bài này xây một bàn thử nhỏ trong bảo tàng ảo, dùng dữ liệu cấu hình và quan sát có giới hạn để so sánh, không đoán từ vẻ ngoài.

> **Nguyên tắc cốt lõi:** Kiểm đúng cặp bề mặt và quy tắc kết hợp trước khi giải thích chuyển động. Tách số tính từ cấu hình, trạng thái body và số lấy mẫu thành ba loại bằng chứng; thiếu một mắt xích thì thu hẹp kết luận, không điền số 0 hoặc sửa dữ liệu cho khớp dự đoán.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt Material hiển thị, Physical Material, collision shape và thiết lập riêng của body.
- Tạo bộ Physical Material có ma sát, restitution và combine mode được khai báo rõ.
- Gắn vật liệu vào đúng đường simple collision của một Static Mesh mô phỏng.
- Giải thích kết quả tiếp xúc từ hai vật liệu thay vì chỉ nhìn hệ số của khối đang chuyển động.
- Dựng một phép so sánh đầu-cuối, tách dự đoán cấu hình khỏi quan sát trong Unreal.
- Khoanh vùng hiện tượng không trượt hoặc không nảy mà không tùy tiện thay nhiều thiết lập cùng lúc.

## 1. Bối cảnh: hai khối giống hình nhưng khác phản ứng

Một góc bảo tàng ảo cho khách quan sát khối xốp đồ chơi trên mặt bàn. Người thiết kế muốn có hai trải nghiệm: khối lướt nhẹ một đoạn ngắn để minh họa ma sát, và khối rơi thấp rồi nảy để minh họa restitution. Mesh, kích thước, màu sắc và khối lượng của khối không đổi. Chỉ bộ vật liệu tiếp xúc thay đổi theo ca.

Nếu đổi màu sơn xanh thành đỏ rồi chờ khối nảy cao hơn, bạn mới đổi tín hiệu thị giác. Nếu đổi Friction của khối nhưng mặt bàn có hệ số khác và hai phía dùng Average, bạn chưa thể giải thích tiếp xúc bằng riêng giá trị trên khối. Nếu khối được kéo về vị trí cũ mỗi Tick, chuyển động không còn là kết quả tự do của mô phỏng để so sánh vật liệu.

Bài học giới hạn ở **đồ vật ảo đơn giản trong Unreal Engine**, không phải thí nghiệm vật liệu ngoài đời, không phải chứng nhận an toàn và không phải mô hình kỹ thuật cho một sản phẩm vật lý. Khối chỉ lướt chậm trên bàn rộng hoặc rơi từ độ cao 30 cm trong thế giới game. Không có cơ chế phá hủy, sát thương hay tình huống nguy hiểm.

### 1.1. Ba lớp câu hỏi cần tách

| Lớp | Câu hỏi đúng | Bằng chứng phù hợp |
|---|---|---|
| Cấu hình | Hai phía được yêu cầu dùng vật liệu nào? | Asset đã lưu, component override, cấu hình ca |
| Mô phỏng | Shape có thật sự tiếp xúc và body có được mô phỏng không? | Simple collision, trạng thái simulate, sự kiện của đúng component |
| Quan sát | Trong lượt này khối dịch bao xa hoặc đạt độ cao nào? | Chuỗi mẫu có thời gian, ca, trạng thái hợp lệ và giới hạn lấy mẫu |

Một cấu hình đẹp không phải là một phép chạy đã đạt. Một dòng Hit cũng không chứng minh đúng vật liệu được dùng cho mọi kiểu collision. Một ảnh khối nằm yên chỉ nói về thời điểm chụp, không tự chỉ ra ma sát hay nguyên nhân dừng.

### 1.2. Phạm vi phiên bản

Tên thuộc tính và API chính được đối chiếu với tài liệu Epic cho UE 5.5. Giao diện có thể sắp xếp nhóm Details khác theo bản engine. Khi triển khai, ghi đúng phiên bản đang dùng và đối chiếu nhãn tương ứng; không sao chép thiết lập toàn cục từ một dự án khác chỉ để bảng kết quả giống nhau.

Các thông số và tiêu chí dưới đây là **thiết kế bài thực hành**, không phải giá trị mặc định do Epic đảm bảo và không phải kết quả đã chạy. Người viết chưa biên dịch hay chạy level này. Toàn bộ ô kết quả thực nghiệm ban đầu phải giữ NOT RUN.

## 2. Mô hình tư duy của một tiếp xúc

Hãy tưởng tượng một lượt chạy theo chuỗi sau:

```mermaid
flowchart TD
    A[Chọn một ca] --> B[Kiểm asset và body]
    B --> C{Đầu vào hợp lệ?}
    C -- Không --> D[Ghi REJECT và không thả khối]
    C -- Có --> E[Reset trạng thái]
    E --> F[Gán vật liệu khối và bàn]
    F --> G[Chụp cấu hình của ca]
    G --> H[Bật mô phỏng và điều kiện đầu]
    H --> I[Shape tiếp xúc]
    I --> J[Hai vật liệu và combine mode]
    J --> K[Solver cập nhật chuyển động]
    K --> L[Lấy mẫu theo thời gian]
    L --> M{Bằng chứng đủ điều kiện?}
    M -- Không --> N[Ghi INVALID hoặc INCONCLUSIVE]
    M -- Có --> O[So sánh cùng baseline]
    O --> P[Lưu nhận xét có giới hạn]
```

Hai lớp ở giữa rất dễ bị bỏ qua: hình học tiếp xúc và quy tắc kết hợp. Bạn không điều khiển một hệ số đơn lẻ trong chân không. Bạn cấu hình một cặp bề mặt nằm trong một thế giới có gravity, timestep, damping và trạng thái ngủ của body.

### 2.1. Material không đồng nghĩa Physical Material

Material hoặc Material Instance quyết định cách mesh được vẽ. Physical Material cung cấp dữ liệu vật lý cho những đường tiếp xúc phù hợp. Có thể dùng cùng một Material màu kem cho mọi ca, nhưng gán Physical Material khác qua component override.

Trong sản phẩm mẫu, màu khối cố ý giữ nguyên. Nhãn giao diện hiển thị mã ca, tên asset và chế độ kết hợp. Cách này buộc người quan sát đọc cấu hình thay vì học nhầm quy tắc “đỏ thì nảy, xanh thì trơn”.

Surface Type là nhãn phân loại để ứng dụng lựa chọn âm thanh hoặc hiệu ứng, không tự biến thành một bộ thông số ma sát. Cũng không nên dùng tên PM_Soft làm bằng chứng rằng nội dung asset mềm hay có restitution thấp: tên chỉ giúp tổ chức; giá trị đã lưu mới là đầu vào.

### 2.2. Friction và restitution giải quyết hai phần khác nhau

Friction liên quan đến xu hướng trượt tương đối tại tiếp xúc. Restitution liên quan đến phản ứng nảy khi có tiếp xúc theo phương pháp tuyến. Trong bộ ca dưới đây, một nhóm chỉ thay ma sát với restitution bằng 0; nhóm khác chỉ thay restitution trong một lần thả thẳng đứng. Việc tách nhóm giúp tránh quy một thay đổi tổng hợp cho sai tham số.

[Physical Materials Reference của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/physical-materials-reference-for-unreal-engine?application_version=5.5) mô tả các thuộc tính và bốn phép kết hợp. Ta dùng đúng các phép đó để lập bảng cấu hình; phần thiết kế level, bộ thu mẫu và quy tắc nghiệm thu là lựa chọn riêng của bài.

Không gọi restitution là “phần trăm độ cao được giữ lại”. Trong mô hình lý tưởng đơn giản, quan hệ độ cao còn có bình phương hệ số vận tốc. Trong Chaos thực tế, hình dạng, xoay, tiếp xúc, ngưỡng nảy và cách lấy mẫu tiếp tục ảnh hưởng quan sát. Bài dùng công thức lý tưởng chỉ làm công cụ phát hiện suy luận sai, không làm oracle số học tuyệt đối cho solver.

## 3. Hai giá trị đầu vào và một quy tắc kết hợp

Gọi a và b là giá trị cùng loại của vật liệu khối và bàn. Với một chế độ chung đã xác định:

| Chế độ | Biểu thức | Dùng để đọc cấu hình |
|---|---|---|
| Average | (a + b) / 2 | Giá trị nằm giữa hai phía |
| Min | min(a, b) | Phía có giá trị thấp hơn quyết định số kết hợp |
| Multiply | a × b | Phải xét cả hai; một phía bằng 0 làm tích bằng 0 |
| Max | max(a, b) | Phía có giá trị cao hơn quyết định số kết hợp |

Cùng công thức có thể áp dụng riêng cho ma sát hoặc restitution, nhưng không được trộn ma sát của khối với restitution của bàn. Hai nhóm thuộc tính có cờ override và lựa chọn riêng.

### 3.1. Tính tay trước khi chạy

Giả sử ma sát khối là 0,05 và ma sát bàn là 0,85. Average cho 0,45; Min cho 0,05; Multiply cho 0,0425; Max cho 0,85. Đây là bốn số của một bài tính cấu hình, không phải bốn quãng đường đã đo.

Với restitution khối là 0,8 và bàn là 0,0, Average cho 0,4; Min cho 0; Multiply cho 0; Max cho 0,8. Vì vậy, gán restitution 0,8 cho khối không đủ để kết luận tiếp xúc có hệ số 0,8.

Ở bài thử này, **cả hai asset của một cặp đều bật cùng cờ override và chọn cùng combine mode**. Như vậy không cần dựa vào một quy tắc ưu tiên ngầm khi hai phía chọn khác nhau. Nếu gặp dự án có hai combine mode khác nhau, dừng việc suy luận từ bảng trên, kiểm tài liệu và hành vi của đúng bản engine trước; không tự chọn mode thuận lợi cho kết luận.

### 3.2. Tránh đọc nhầm ô chọn

Một ô Combine Mode đã đổi nhưng cờ Override vẫn tắt không phải là một cấu hình được kiểm soát như yêu cầu. Ngược lại, đổi cờ trong Project Settings có thể ảnh hưởng nhiều asset không thuộc bàn thử. Ta dùng override ở các asset riêng của fixture để phạm vi thay đổi rõ ràng.

Khi bàn giao, ghi cả tên mode lẫn trạng thái override. Ví dụ “Friction=0,05 / Average” còn thiếu một thông tin quan trọng nếu không biết liệu lựa chọn Average đó có đang có hiệu lực theo cấu hình hay không.

### 3.3. Không dùng hệ số để thay thế bằng chứng

Số kết hợp giúp bạn dự đoán chiều hướng và phát hiện lỗi cấu hình. Nó không chứng minh một body đã chạm bàn, không phát hiện khối đang bị script khóa vị trí, và không cho biết người lấy mẫu đã bỏ qua đỉnh nảy. Với mỗi kết luận, hỏi lại: đây là điều suy ra từ asset hay điều đã quan sát trong lượt chạy?

## 4. Gán Physical Material vào đúng đường sử dụng

Trong lab, cả bàn và khối đều dùng Static Mesh có simple box collision. Khối mô phỏng bằng shape đơn giản, không lấy một mesh per-poly bất kỳ làm body động. Mục tiêu là có đường tiếp xúc dễ giải thích, không phải khảo sát mọi cơ chế chọn vật liệu của Unreal.

[Hướng dẫn gán vật liệu trong Static Mesh Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/assign-a-physical-material-in-the-static-mesh-editor-in-unreal-engine) phân biệt Simple Collision Physical Material với vật liệu theo phần mesh cho complex collision. Vì thế, ảnh một slot Material màu sắc không đủ thay cho kiểm tra đường simple collision.

### 4.1. Hai nơi cần đọc trong fixture

1. **Asset mesh:** mở Static Mesh Editor, kiểm simple collision và Physical Material dùng cho đường simple khi không có override.
2. **Component trong level hoặc Blueprint:** kiểm Phys Material Override. Fixture luôn truyền asset tường minh vào đúng component trước lượt chạy; không trông chờ một giá trị None được giải thích giống nhau ở mọi trường hợp.

Sản phẩm không đổi material slot trong lúc thu mẫu. Không dùng trace complex làm oracle cho vật liệu simple của body đang mô phỏng. Nếu sau này mở rộng sang nhiều slot hoặc complex trace, đó là một trường hợp kiểm chứng riêng.

### 4.2. Đổi override lúc runtime không phải đổi toàn bộ body

Node Blueprint **Set PhysicalMaterial Override** có đích là Primitive Component. [API UPrimitiveComponent::SetPhysMaterialOverride của UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetPhysMaterialOverride?application_version=5.5) ghi rõ: đổi override khi physics đang chạy không tự cập nhật mass hoặc inertia; nó thay thuộc tính bề mặt như ma sát.

Do đó, lab đặt khối lượng riêng ở component và giữ khối lượng mục tiêu 0,25 kg trong mọi ca. Không dùng việc đổi Density của asset giữa lượt để tạo một “thử nghiệm ma sát” mà khối lượng không còn được kiểm soát. Snapshot vẫn ghi Get Mass thực tế thay vì chỉ chép số đã yêu cầu.

### 4.3. Thứ tự cập nhật là một phần của thiết kế

Ta không thay override giữa một pha nảy rồi ghép nửa trước và nửa sau thành một mẫu. Mỗi lượt bắt đầu khi body đã tắt mô phỏng, về đúng transform, gán đủ hai vật liệu, xóa bộ thu cũ và chụp cấu hình mới. Sau đó mới bật mô phỏng và đặt điều kiện đầu.

Việc cấu hình lại bàn cũng chỉ xảy ra khi body chưa chạy. Bàn không đổi mobility hay transform trong ca. Bất kỳ thay đổi nào giữa lượt đều làm lượt đó không còn hợp lệ cho so sánh A/B đã định nghĩa.

## 5. Sản phẩm mẫu: Museum Contact Material Lab

Sản phẩm bàn giao là một level, bộ Physical Material, một Actor chứa fixture và bảng ghi nhận kết quả. Người học có thể dựng hoàn toàn bằng Blueprint. Các đoạn dưới đây là **đặc tả graph đầy đủ theo luồng**, không phải một tệp có thể dán vào Editor để tự sinh node.

**Hợp đồng đầu-cuối:** đầu vào là năm mã ca cố định cùng tám Physical Material đã audit, một cube và một bàn đúng kích thước. Người dựng tạo asset ở mục 5, nối RequestRun–Hit–Tick–FinishRun ở mục 6, rồi dùng driver 15 lượt và schema ở mục 7. Đầu ra gồm level có thể mở để kiểm cấu hình, Blueprint đã dựng từ recipe, snapshot từng lượt, chuỗi mẫu và summary gắn cùng SessionId/Revision/RunId. Đây là bộ sản phẩm cần triển khai và thu bằng chứng, không phải xác nhận rằng level đã chạy.

Đường ngoại lệ là một phần của sản phẩm: ca không tồn tại phải REJECT trước khi tăng RunId; thiếu contact phải INCONCLUSIVE thay vì suy ma sát hay độ nảy; sample gap phải INVALID và làm driver dừng. Người nhận cần lần theo được từng đường từ request tới trạng thái cuối, không chỉ xem một khối chuyển động đẹp. Ba quyết định thiết kế và đánh đổi ở mục 7.4 giải thích vì sao sản phẩm cố ý nhỏ và có giới hạn.

### 5.1. Cây asset

```text
/Game/MuseumContactLab/
    Maps/L_ContactMaterialLab
    Blueprints/BP_ContactMaterialLab
    Meshes/SM_LabCube
    Materials/M_Cream
    Physics/PM_Table_Avg
    Physics/PM_BlockLow_Avg
    Physics/PM_BlockHigh_Avg
    Physics/PM_BlockBounce_Avg
    Physics/PM_Table_Min
    Physics/PM_BlockBounce_Min
    Physics/PM_Table_Max
    Physics/PM_BlockBounce_Max
```

SM_LabCube là bản sao mesh cube đơn giản với pivot ở tâm và kích thước asset 100 × 100 × 100 cm. Kiểm kích thước trong Editor; nếu dùng nguồn khác, phải dựng lại fixture theo kích thước đã xác nhận, không áp nguyên scale bên dưới.

Một simple box phải khớp cube. Mục đích là tránh collision asset không giống hình đang quan sát. Không cần tải asset ngoài hay bật plugin bổ sung cho ví dụ này.

### 5.2. Cấu trúc Actor và tọa độ

BP_ContactMaterialLab có:

```text
BP_ContactMaterialLab
    DefaultSceneRoot
    Table        : StaticMeshComponent
    Block        : StaticMeshComponent
    MarkerStart  : SceneComponent
```

Table và Block là hai component ngang hàng dưới DefaultSceneRoot, không gắn Block làm con của Table. Khi mô phỏng, engine có thể tách một component đơn khỏi attachment để nó di chuyển tự do; graph reset vì vậy thao tác **world transform của Block**, không giả định relative transform vẫn mang nghĩa như lúc dựng Blueprint.

Đặt Actor tại world origin, rotation bằng 0 và scale bằng 1. Đây là ràng buộc của fixture, không phải giới hạn chung của Physical Material.

| Component | World location ban đầu | Scale từ cube 100 cm | Kích thước |
|---|---|---|---|
| Table | (0, 0, -2) cm | (10, 3, 0,04) | 1000 × 300 × 4 cm |
| Block | Tùy chế độ | (0,1; 0,1; 0,1) | 10 × 10 × 10 cm |
| MarkerStart | (-150, 0, 5,5) cm | (1,1,1) | Chỉ đánh dấu |

Mặt trên bàn có Z=0, nửa chiều cao Block là 5 cm. Slide đặt tâm Block tại (-150,0,5,5): đáy cách mặt bàn 0,5 cm để không bắt đầu chồng shape. Bounce đặt tâm tại (0,0,35): đáy cách mặt bàn 30 cm. Bàn đủ rộng để các chuyển động ngắn trong bài không tới mép.

Không thêm khối khác, tường hoặc props có collision trong vùng thử. Màu sắc, ánh sáng và camera quan sát có thể thiết lập riêng nhưng không được chạm vào vật lý của hai component.

### 5.3. Thiết lập component cố định

| Thuộc tính | Table | Block |
|---|---|---|
| Mobility | Movable, nhưng không di chuyển lúc chạy | Movable |
| Simulate Physics | Tắt | Tắt khi khởi tạo, bật khi release |
| Enable Gravity | Không có vai trò với body không simulate | Bật |
| Collision Enabled | Query and Physics | Query and Physics |
| Collision response | Block PhysicsBody | Block WorldDynamic |
| Object Type | WorldDynamic | PhysicsBody |
| Simulation Generates Hit Events | Không cần dùng callback từ Table | Bật |
| Simple collision | Một box đã kiểm | Một box đã kiểm |
| Linear Damping | Không dùng cho bàn tĩnh | 0 trong lab |
| Angular Damping | Không dùng cho bàn tĩnh | 0 trong lab |
| Mass override | Không thuộc biến so sánh | 0,25 kg |
| Khóa rotation X/Y/Z | Không cần | Bật cả ba |
| Khóa translation Y | Không cần | Bật |
| Khóa translation X/Z | Không cần | Tắt |

Khóa rotation là lựa chọn cố ý để khối không đổi hướng, làm chiều cao đáy luôn bằng Z tâm trừ 5 cm. Nó cũng loại một phần hành vi của đồ vật tự do, nên kết quả không được quảng bá như hành vi của mọi cube không ràng buộc. Khi bỏ khóa xoay, cần một phiên bản fixture khác và cách đo độ cao khác.

Nếu cấu hình preset không khớp bảng, tạo Custom response rõ ràng ở hai component. Không chỉ chọn một preset có tên gần đúng rồi bỏ qua response thực tế. Kiểm cả hai phía block nhau; một phía ignore sẽ phá giả định tiếp xúc.

Giữ gravity, substepping, solver settings, sleep settings và ngưỡng nảy của dự án không đổi giữa các ca. Chụp các cấu hình liên quan vào hồ sơ trước khi chạy. Bài không yêu cầu thay một ngưỡng toàn cục để buộc ra kết quả mong muốn.

### 5.4. Bộ Physical Material

Các ô Density giữ cùng giá trị trong toàn bộ asset lab; khối lượng body đã được cố định tường minh. Hai cột Override dưới đây đều phải bật. Các giá trị là dữ kiện thiết kế của ví dụ.

| Asset | Friction | Restitution | Friction Combine | Restitution Combine |
|---|---:|---:|---|---|
| PM_Table_Avg | 0,05 | 0,0 | Average | Average |
| PM_BlockLow_Avg | 0,05 | 0,0 | Average | Average |
| PM_BlockHigh_Avg | 0,85 | 0,0 | Average | Average |
| PM_BlockBounce_Avg | 0,05 | 0,8 | Average | Average |
| PM_Table_Min | 0,05 | 0,0 | Min | Min |
| PM_BlockBounce_Min | 0,05 | 0,8 | Min | Min |
| PM_Table_Max | 0,05 | 0,0 | Max | Max |
| PM_BlockBounce_Max | 0,05 | 0,8 | Max | Max |

Bảng chỉ có các asset cần để chạy năm ca. Không tạo sẵn hàng chục bản gần giống rồi dùng tên để đoán. Với mỗi asset, mở và kiểm giá trị, bật Override Friction Combine Mode và Override Restitution Combine Mode, lưu rồi kiểm lại. Tên asset cần xuất hiện nguyên vẹn trong snapshot của ca.

Trong nhóm Bounce, ma sát kết hợp không đổi giữa Average/Min/Max vì hai phía đều là 0,05: cả ba cho 0,05. Như vậy biến ma sát không đổi khi ta so restitution. Đây là lý do chọn hai giá trị ma sát bằng nhau cho nhóm này.

### 5.5. Năm ca có chủ đích

| CaseId | Mode | Table material | Block material | Điều kiện đầu |
|---|---|---|---|---|
| S01 | Slide | PM_Table_Avg | PM_BlockLow_Avg | Tâm (-150,0,5,5), vận tốc (35,0,0) cm/s |
| S02 | Slide | PM_Table_Avg | PM_BlockHigh_Avg | Giống S01 |
| B01 | Bounce | PM_Table_Avg | PM_BlockBounce_Avg | Tâm (0,0,35), vận tốc (0,0,0) |
| B02 | Bounce | PM_Table_Min | PM_BlockBounce_Min | Giống B01 |
| B03 | Bounce | PM_Table_Max | PM_BlockBounce_Max | Giống B01 |

Mỗi lượt chỉ có một Block. Không chạy S01 và S02 cạnh nhau trong cùng scene rồi để hai khối va vào nhau. Mỗi ca được reset độc lập. Kết quả một ca không trở thành điều kiện đầu cho ca sau.

S01 và S02 là đối chứng ma sát với restitution=0 ở cả hai phía. B01–B03 giữ hình học, height và các điều kiện body, chỉ đổi cặp mode cho restitution. Không đưa S02 vào cùng nhóm với B03 để kết luận “ma sát cao làm nảy hơn”; đó là hai câu hỏi khác nhau.

## 6. Thiết kế graph để phép so sánh có thể lặp lại

Không cần một hệ thống tổng quát cho mọi body. Một Actor, một Block và một Table là đủ. Giá trị của bài nằm ở luồng có thể kiểm tra, không phải số lượng node.

### 6.1. Kiểu dữ liệu và biến

Tạo enum EContactLabMode gồm Slide và Bounce. Tạo enum EContactLabState gồm Idle, Preparing, Running và Finished. Trạng thái kết quả tách khỏi State để có thể Finished với một lỗi hợp lệ.

ST_ContactLabCase có các field:

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| CaseId | Name | S01, S02, B01, B02 hoặc B03 |
| Mode | EContactLabMode | Chọn logic tổng hợp |
| TablePM | Physical Material object reference | Asset cần gán cho Table |
| BlockPM | Physical Material object reference | Asset cần gán cho Block |
| StartLocation | Vector | Tọa độ world theo bảng ca |
| StartVelocity | Vector | Chỉ dùng khi release |
| DeclaredFriction | Float | Số kết hợp tính tay, không giả làm giá trị solver trả |
| DeclaredRestitution | Float | Số kết hợp tính tay |
| ConfigRevision | String | Ví dụ LAB-R01, thay khi sửa dữ kiện |

ST_ContactLabSample có RunId, CaseId, ElapsedSeconds, Position, LinearVelocity, ContactSeen, RiseSeen và FirstApexClosed. Đây là một hàng quan sát, không chứa kết luận PASS.

Các biến Actor:

```text
State = Idle
ActiveCase : ST_ContactLabCase
RunId : Integer = 0
Samples : Array<ST_ContactLabSample>
DurationSeconds = 2.0
MaxFrameGapSeconds = 0.05
RiseVelocityThreshold = 2.0      // cm/s, quy tắc quan sát của lab
BlockHalfHeight = 5.0           // cm, chỉ đúng khi rotation đã khóa
ContactSeen = false
FirstContactElapsed = -1
RiseSeen = false
FirstApexClosed = false
PeakBottomHeight = 0.0
MaxPostContactVz = 0.0
UnexpectedContact = false
SamplingGap = false
Elapsed = 0.0
SlideStartX = 0.0
LastPosition : Vector
LastVelocity : Vector
CompletionReason : String
```

Bật Actor Tick và đặt Tick Group là Post Physics để đọc pose sau bước physics của frame. Điều này không biến Tick thành từng substep của solver. Ta vẫn có chuỗi mẫu theo frame, không phải bản ghi tiếp xúc liên tục. Nếu dự án dùng async physics hay kiến trúc cập nhật khác, ghi điều đó vào hồ sơ và xác nhận lại cách lấy mẫu trước khi so sánh.

Giới hạn mảng Samples ở 1000 hàng cho một lượt. Với thời lượng hai giây, đây là chặn bảo vệ chứ không phải kỳ vọng bình thường. Nếu vượt, kết thúc với INVALID/SAMPLE_LIMIT thay vì xóa âm thầm các mẫu đầu.

### 6.2. ResolveCase: tạo dữ liệu, không đọc tên để đoán

Tạo function ResolveCase nhận CaseId dạng Name và trả Found cùng cấu trúc ca. Dùng Switch on Name với năm nhánh cố định. Mỗi nhánh Make ST_ContactLabCase với đúng reference asset từ bảng ở mục 5.5.

```text
ResolveCase(S01):
    Mode = Slide
    TablePM = PM_Table_Avg
    BlockPM = PM_BlockLow_Avg
    StartLocation = (-150, 0, 5.5)
    StartVelocity = (35, 0, 0)
    DeclaredFriction = 0.05
    DeclaredRestitution = 0.0

ResolveCase(S02):
    như S01, trừ:
    BlockPM = PM_BlockHigh_Avg
    DeclaredFriction = 0.45

ResolveCase(B01):
    Mode = Bounce
    TablePM = PM_Table_Avg
    BlockPM = PM_BlockBounce_Avg
    StartLocation = (0, 0, 35)
    StartVelocity = (0, 0, 0)
    DeclaredFriction = 0.05
    DeclaredRestitution = 0.4

ResolveCase(B02):
    như B01, trừ:
    TablePM = PM_Table_Min
    BlockPM = PM_BlockBounce_Min
    DeclaredRestitution = 0.0

ResolveCase(B03):
    như B01, trừ:
    TablePM = PM_Table_Max
    BlockPM = PM_BlockBounce_Max
    DeclaredRestitution = 0.8

Default:
    Found = false
```

Mọi nhánh hợp lệ đặt ConfigRevision=LAB-R01. DeclaredFriction và DeclaredRestitution là dữ liệu tính toán đã đối chiếu asset, không đọc từ Hit và cũng không phải một API lấy hệ số cuối cùng của solver. Nếu sửa asset, phải sửa revision và tính lại bảng trước lượt mới.

Dùng enum thay Name cũng được nếu muốn tránh chuỗi sai; chỉ cần đầu vào không hợp lệ dẫn tới REJECT rõ ràng, không tự rơi về S01 rồi báo đã chạy ca được yêu cầu.

### 6.3. Preflight: kiểm trước khi cho chuyển động

Tạo function ValidateSetup trả Valid và ErrorReason. Kiểm bằng các node đọc component, transform và giá trị đã cấu hình. Các điều kiện Editor không có node thuận tiện có thể được kiểm trong checklist dựng level; snapshot cần ghi ai kiểm và revision nào.

Danh sách guard:

1. State không phải Preparing hoặc Running; không cho hai request chồng nhau.
2. ResolveCase tìm thấy ca và cả hai reference Physical Material đều valid.
3. Table và Block là đúng hai component, có Static Mesh và chưa bị component khác thay thế.
4. Actor ở world origin, không xoay và scale bằng 1; Table có đúng world transform.
5. Block có world scale 0,1 đều ba trục và shape box đã được audit cho revision này.
6. Collision hai phía và constraints khớp bảng; không có script khác kéo Block.
7. Gravity đang bật cho Block; damping, mass override và thiết lập world khớp snapshot baseline.
8. Chỉ có một instance fixture trong level và không có props collision khác trong vùng bàn.
9. DurationSeconds, MaxFrameGapSeconds và ngưỡng rise đều dương, đúng baseline của bộ ca.
10. Bộ asset đã được lưu; revision cấu hình có ảnh hoặc bảng kiểm tương ứng.

Đừng viết một bool SetupVerified=true vĩnh viễn trong Blueprint rồi coi đó là kiểm tự động. Nếu bước nào dựa vào người kiểm, ghi thành điều kiện vận hành của fixture. Một guard tự động chỉ chứng minh đúng những giá trị nó thực sự đọc.

Preflight không cần kiểm mọi khả năng lỗi của một dự án lớn. Nó cần chặn các biến làm mất ý nghĩa của phép so sánh nhỏ này. Khi thay bản engine hoặc mesh, audit lại thay vì tái sử dụng một dấu kiểm cũ.

### 6.4. RequestRun: một cổng duy nhất để bắt đầu

Thêm Custom Event RequestRun có input RequestedCaseId. Đánh dấu Call In Editor để có thể gọi khi phù hợp với cách điều khiển của bạn, hoặc gọi qua Level Blueprint khi đang PIE. Để tránh phụ thuộc vào việc nút Details có dùng được trong phiên đang chạy hay không, phần driver ở mục 7 dùng lời gọi tường minh trong game world.

Thứ tự graph:

```text
RequestRun(RequestedCaseId)
    nếu State là Preparing hoặc Running:
        Print REJECT/BUSY với RunId hiện tại
        return

    ResolveCase(RequestedCaseId)
    nếu Found = false:
        Print REJECT/UNKNOWN_CASE
        return

    ValidateSetup cho ca mới
    nếu Valid = false:
        Print REJECT/<ErrorReason>
        return

    State = Preparing
    RunId = RunId + 1
    ActiveCase = ca đã resolve
    Block -> Set Simulate Physics(false)
    Block -> Set World Transform:
        Location = ActiveCase.StartLocation
        Rotation = (0, 0, 0)
        Scale = (0.1, 0.1, 0.1)
        Sweep = false
        Teleport = true

    Table -> Set PhysicalMaterial Override(ActiveCase.TablePM)
    Block -> Set PhysicalMaterial Override(ActiveCase.BlockPM)

    Clear Samples
    reset các flag và accumulator theo mục 6.1
    SlideStartX = ActiveCase.StartLocation.X
    LastPosition = ActiveCase.StartLocation
    LastVelocity = ActiveCase.StartVelocity

    ghi snapshot cấu hình, reference được yêu cầu gán và revision
    Block -> Set Simulate Physics(true)
    Block -> Set Physics Linear Velocity(ActiveCase.StartVelocity,
                                         Add to Current = false)
    Block -> Set Physics Angular Velocity in Degrees((0,0,0),
                                                     Add to Current = false)
    Block -> Wake All Rigid Bodies
    State = Running
    Print START/RunId/CaseId/ConfigRevision
```

Reset các flag nghĩa là ContactSeen, RiseSeen, FirstApexClosed, UnexpectedContact và SamplingGap về false; FirstContactElapsed về -1; PeakBottomHeight, MaxPostContactVz và Elapsed về 0. CompletionReason để rỗng. Không bỏ bước này chỉ vì đây là lượt đầu tiên trong phiên PIE.

Lời gọi đặt vận tốc là điều kiện đầu của ca Slide, không được lặp lại trong Tick. Nếu mỗi frame đều đặt Vx=35, bạn đang bổ sung chuyển động liên tục và làm hỏng phép so sánh ma sát. Hai node đặt vận tốc cần Target=Block, không phải Table hay Actor root.

Các node gán override không cung cấp một giấy chứng nhận rằng solver đã dùng đúng cặp vật liệu ở mọi shape. Snapshot ghi **requested assignment** cùng kiểm tra cấu hình đã thực hiện. Hành vi được kiểm tiếp bằng các ca đối chứng, không được đổi chữ Requested thành Measured.

### 6.5. OnComponentHit: chỉ nhận đúng tiếp xúc của lượt

Bind OnComponentHit từ Block. Không dùng Hit của bất kỳ Actor nào trong level. Xử lý chỉ khi State=Running.

```text
OnComponentHit(Block, OtherActor, OtherComp, NormalImpulse, Hit)
    nếu State != Running: return

    nếu OtherComp != Table:
        UnexpectedContact = true
        FinishRun("INVALID/UNEXPECTED_CONTACT")
        return

    nếu ContactSeen = false:
        ContactSeen = true
        FirstContactElapsed = Elapsed
        Print CONTACT/RunId/CaseId/OtherCompName

    // Các contact tiếp theo với Table không reset first-contact,
    // không reset peak và không tạo một RunId mới.
```

Callback là dấu hiệu đúng component đã phát sinh sự kiện tiếp xúc, không phải mốc thời gian liên tục chính xác của solver. FirstContactElapsed dùng đồng hồ lấy mẫu của lab, có độ hạt theo frame. Không lấy NormalImpulse ở callback để tự suy ra trực tiếp một hệ số restitution hoặc chứng nhận năng lượng.

Bật Simulation Generates Hit Events trên Block như yêu cầu. Nếu không có event, kết quả ca được ghi INCONCLUSIVE/NO_CONTACT_EVENT theo quy tắc bên dưới; không ngầm coi “không event” là “ma sát bằng không”.

### 6.6. Tick Post Physics: chụp dữ liệu, không điều khiển vật

Graph Tick có thể viết từ đặc tả sau. Dùng Delta Seconds của Tick, Get World Location và Get Physics Linear Velocity trên Block. Không gọi Set World Location trong nhánh Running.

```text
Event Tick(DeltaSeconds)
    nếu State != Running: return

    nếu DeltaSeconds <= 0:
        FinishRun("INVALID/NONPOSITIVE_SAMPLE_DELTA")
        return
    nếu DeltaSeconds > MaxFrameGapSeconds:
        SamplingGap = true
        FinishRun("INVALID/SAMPLING_GAP")
        return

    Elapsed = Elapsed + DeltaSeconds
    P = Block -> Get World Location
    V = Block -> Get Physics Linear Velocity
    LastPosition = P
    LastVelocity = V

    nếu Abs(P.Y) > 1 hoặc Abs(P.X) > 450 hoặc P.Z < -10:
        FinishRun("INVALID/OUTSIDE_FIXTURE")
        return

    nếu ActiveCase.Mode = Bounce và ContactSeen:
        MaxPostContactVz = Max(MaxPostContactVz, V.Z)

        nếu FirstApexClosed = false:
            nếu V.Z > RiseVelocityThreshold:
                RiseSeen = true

            nếu RiseSeen:
                BottomHeight = Max(0, P.Z - BlockHalfHeight)
                PeakBottomHeight = Max(PeakBottomHeight, BottomHeight)

                nếu V.Z <= 0:
                    FirstApexClosed = true

    tạo ST_ContactLabSample từ RunId, CaseId, Elapsed, P, V và flag
    Add vào Samples
    nếu Samples.Length > 1000:
        FinishRun("INVALID/SAMPLE_LIMIT")
        return

    nếu Elapsed >= DurationSeconds:
        FinishRun("WINDOW_COMPLETE")
```

Lấy mẫu hầu như luôn bỏ lỡ đúng đỉnh liên tục. PeakBottomHeight là **độ cao đáy lớn nhất trong các mẫu của pha nảy đầu đã nhận diện**, không phải đỉnh tuyệt đối đã giải bằng solver. MaxFrameGap giúp loại một số dữ liệu quá thưa, không biến sai số thành bằng không.

Nếu callback contact được giao sau thời điểm khối đã bắt đầu đi lên, vài mẫu sớm có thể không thuộc đoạn thu sau ContactSeen. Vì vậy kết quả là một phép quan sát có giới hạn. Muốn dùng cho phân tích chính xác hơn phải thiết kế bộ đo khác; không được nâng cấp ngôn từ của bộ đo hiện tại.

Nhánh OutsideFixture dùng biên rộng hơn vùng chuyển động dự kiến và nhỏ hơn mép bàn. Nó chỉ bảo vệ dữ liệu của ví dụ, không phải một công thức vật lý. Nếu vượt biên, ghi INVALID rồi kiểm transform, initial velocity và collision; không dịch khối trở lại trong lúc vẫn coi lượt hợp lệ.

### 6.7. FinishRun: đóng lượt một lần

Tạo function FinishRun nhận Reason. Cho phép gọi chỉ khi State=Running; nếu đã Finished thì return ngay. Thứ tự:

```text
FinishRun(Reason)
    nếu State != Running: return
    State = Finished
    CompletionReason = Reason

    chụp LastPosition và LastVelocity hiện có
    ghi Summary trước khi tắt simulate
    Block -> Set Simulate Physics(false)
    Print SUMMARY của đúng RunId
```

Không đọc vận tốc sau Set Simulate Physics(false) để làm số đo cuối, vì bạn vừa thay trạng thái body. LastPosition và LastVelocity được cập nhật ở Tick; nếu lý do kết thúc phát sinh từ callback giữa hai Tick, summary phải ghi thời điểm mẫu cuối chứ không giả rằng đó là pose chính xác của callback.

Summary bao gồm:

| Field | Quy tắc |
|---|---|
| RunId, CaseId, ConfigRevision | Khớp toàn bộ mẫu của lượt |
| Reason | WINDOW_COMPLETE hoặc lỗi cụ thể |
| SampleCount, LastSampleTime | Không giả bằng số mẫu dự kiến |
| ContactSeen | Có callback của đúng Table hay chưa |
| SlideDisplacementX | LastPosition.X - SlideStartX khi Mode=Slide |
| MaxPostContactVz | Chỉ có nghĩa sau một contact đã nhận diện |
| RiseSeen, FirstApexClosed | Trạng thái nhận diện pha nảy đầu |
| SampledFirstPeakCm | PeakBottomHeight nếu có rise và apex closed |
| ObservedResult | Phân loại theo bảng ở dưới |

Phân loại ObservedResult:

- Reason bắt đầu bằng INVALID: INVALID, không dùng cho bảng so sánh vật liệu.
- WINDOW_COMPLETE nhưng ContactSeen=false: INCONCLUSIVE/NO_CONTACT_EVENT.
- Slide hợp lệ, có contact: OBSERVED/SLIDE_WINDOW, báo độ dịch theo X và dữ liệu cuối.
- Bounce có RiseSeen và FirstApexClosed: OBSERVED/FIRST_APEX_SAMPLED.
- Bounce không có RiseSeen: OBSERVED/NO_RISE_ABOVE_THRESHOLD; không gán một đỉnh chính xác bằng 0.
- Bounce có rise nhưng chưa đóng apex: INCONCLUSIVE/APEX_NOT_CLOSED.

Một lượt có ContactSeen nhưng chỉ có một mẫu không tự được chấp nhận như đo đỉnh tốt. Kiểm SampleCount, thời gian và cờ trước khi suy luận. Với một lỗi bất thường trong hệ thống thu, giữ INCONCLUSIVE hoặc INVALID thay vì tạo số mặc định đẹp.

### 6.8. Vì sao thiết kế này tách nhiều trạng thái?

BUSY là yêu cầu bị từ chối, không phải một lượt vật lý mới. INVALID là dữ liệu không còn đáp ứng hợp đồng. INCONCLUSIVE là phép quan sát chưa trả lời được câu hỏi. OBSERVED mới nói dữ liệu đủ điều kiện để phân tích trong phạm vi fixture; nó vẫn chưa đồng nghĩa mọi dự đoán đều được xác nhận.

Tách các trạng thái ngăn một lỗi phổ biến: mảng rỗng được chuyển thành khoảng cách 0, rồi “0 cm” được giải thích là ma sát rất cao. Dữ liệu không tồn tại không phải một phép đo bằng 0.

Việc chốt state trước khi in summary cũng ngăn Tick và Hit cùng đóng một lượt hai lần. Một RunId có nhiều SAMPLE nhưng chỉ có một SUMMARY. Driver không bắt đầu lượt sau trước khi state của lượt trước đã Finished.

## 7. Chạy bộ ca và lưu hồ sơ

### 7.1. Driver hữu hạn trong Level Blueprint

Thêm hai Event Dispatcher vào BP_ContactMaterialLab:

- OnRunFinished có RunId, CaseId và ObservedResult. Broadcast ở cuối FinishRun, sau khi summary đã được tạo và Block đã tắt simulate.
- OnRequestRejected có RequestedCaseId và ErrorReason. Broadcast trong mọi nhánh REJECT của RequestRun. Nhánh này không tăng RunId.

Level Blueprint giữ một reference Fixture duy nhất, mảng Queue và NextIndex. Bắt đầu bằng Get All Actors Of Class cho BP_ContactMaterialLab, yêu cầu độ dài đúng 1; khác 1 thì in DRIVER_REJECT/INSTANCE_COUNT và dừng.

Queue gồm S01 ba lần, S02 ba lần, B01 ba lần, B02 ba lần và B03 ba lần. Đây là 15 lượt độc lập, không phải 15 khối đồng thời. Mỗi hàng có RunId riêng. Ba lần lặp giúp nhìn mức biến thiên ban đầu, không đủ để tuyên bố thống kê phổ quát.

```text
BeginPlay:
    tìm đúng một Fixture
    bind OnRunFinished -> HandleFinished
    bind OnRequestRejected -> HandleRejected
    Queue = [S01,S01,S01,S02,S02,S02,
             B01,B01,B01,B02,B02,B02,B03,B03,B03]
    NextIndex = 0
    DriverStopped = false
    gọi RunNext qua timer một lần sau 0.2 s

RunNext:
    nếu DriverStopped: return
    nếu NextIndex >= Queue.Length:
        Print DRIVER_DONE
        return
    Fixture -> RequestRun(Queue[NextIndex])

HandleRejected:
    DriverStopped = true
    Print DRIVER_STOP/RequestedCaseId/ErrorReason

HandleFinished:
    lưu RunId, CaseId, ObservedResult
    nếu ObservedResult bắt đầu INVALID hoặc INCONCLUSIVE:
        DriverStopped = true
        Print DRIVER_STOP/RunId/ObservedResult
        return
    NextIndex = NextIndex + 1
    gọi RunNext qua timer một lần sau 0.2 s
```

Timer nghỉ giữa lượt chỉ để tách thao tác và bản ghi, không được dùng thay trạng thái Finished. Không bắt đầu ca sau chỉ vì đã qua đúng hai giây trên một timer khác; ca trước có thể đã bị reject hoặc kết thúc sớm do lỗi.

Nếu bộ ca dừng ở một lượt, sửa vấn đề rồi bắt đầu một series mới với revision hoặc mã phiên mới. Không ghép lặng lẽ ba hàng đẹp của phiên trước với ba hàng đẹp của phiên sau. Tắt PIE giữa lượt nghĩa là lượt đó chưa hoàn thành; ghi ABORTED_BY_OPERATOR trong hồ sơ, không tự tạo summary giả.

### 7.2. Snapshot trước chuyển động

Ghi một khối cấu hình gồm:

```text
SessionId=do người chạy đặt
EngineVersion=phiên bản thực tế
ConfigRevision=LAB-R01
RunId=<số của lượt>
CaseId=<ca>
TablePMRequested=<object name>
BlockPMRequested=<object name>
FrictionOverrideReviewed=<true/false>
RestitutionOverrideReviewed=<true/false>
CombineModesReviewed=<hai mode của từng asset>
DeclaredCombinedFriction=<tính tay>
DeclaredCombinedRestitution=<tính tay>
BlockMassObservedKg=<Get Mass sau khi body được chuẩn bị phù hợp>
StartLocationRequested=<vector>
StartVelocityRequested=<vector>
DurationSeconds=2.0
MaxFrameGapSeconds=0.05
RotationLocksReviewed=XYZ
ConfigEvidence=<ảnh/bảng kiểm và người kiểm>
RuntimeStatus=NOT RUN cho tới khi thực sự release
```

Get Mass là một quan sát về mass ở thời điểm đọc, không phải quan sát trực tiếp hệ số tiếp xúc. Đọc lại sau khi bật simulate và trước mẫu đầu nếu muốn kiểm body đã được khởi tạo theo cấu hình; nếu không khớp 0,25 kg trong sai số hiển thị đã khai báo, đánh dấu cấu hình cần điều tra.

Các field Reviewed là bằng chứng kiểm cấu hình, không phải field do node gán override trả về. Nếu người chạy chưa audit asset, để false và không dùng series để kết luận vật liệu. Đừng điền true mặc định chỉ để driver không dừng.

### 7.3. Bảng kết quả không trộn với dự đoán

Bảng chuẩn bị trước khi chạy:

| CaseId | Số kết hợp từ cấu hình | Giả thuyết cần quan sát | Kết quả thực tế |
|---|---|---|---|
| S01 | Friction 0,05; restitution 0 | Khối có thể lướt xa hơn S02 trong cùng cửa sổ | NOT RUN |
| S02 | Friction 0,45; restitution 0 | Khối có thể giảm chuyển động nhanh hơn S01 | NOT RUN |
| B01 | Restitution 0,4 | Có thể xuất hiện pha nảy khác B02/B03 | NOT RUN |
| B02 | Restitution 0 | Có thể không thấy rise vượt ngưỡng | NOT RUN |
| B03 | Restitution 0,8 | Có thể có đỉnh mẫu đầu cao hơn B01 | NOT RUN |

Đây là giả thuyết có điều kiện, không phải kết quả mẫu của Unreal. Nếu quan sát không theo chiều hướng dự kiến, kiểm lại cấu hình, bằng chứng tiếp xúc và giới hạn bộ đo. Không sửa số liệu cho phù hợp bảng.

Bảng ghi mỗi lượt:

```csv
session,revision,run,case,result,samples,last_time,contact,slide_dx_cm,rise,apex_closed,peak_sample_cm,notes
demo,LAB-R01,1,S01,NOT_RUN,,,,,,,,
demo,LAB-R01,2,S01,NOT_RUN,,,,,,,,
demo,LAB-R01,3,S01,NOT_RUN,,,,,,,,
```

Ba hàng trên chỉ là mẫu schema rỗng, không phải log đã chạy. Điền các ca khác tương tự. Ô không áp dụng để trống hoặc NA theo quy ước đã ghi, không thay bằng 0 vì 0 có thể là giá trị đo hợp lệ.

Đối với nhóm Slide, so ba lượt S01 với ba lượt S02 bằng khoảng biến thiên và một số tóm tắt như trung vị. Đối với nhóm Bounce, tách NO_RISE_ABOVE_THRESHOLD khỏi hàng có apex mẫu. Không tính trung bình các ô rỗng, không đổi một trạng thái inconclusive thành 0 cm.

### 7.4. Ba quyết định thiết kế cần giải thích khi bàn giao

**Giữ shape và body đơn giản:** cùng cube, mass và khóa xoay giúp liên hệ thay đổi với cấu hình tiếp xúc. Đổi lại, fixture không đại diện đồ vật tự do có nhiều mặt và xoay.

**Đặt cùng combine mode ở hai phía:** loại một câu hỏi ưu tiên không thuộc mục tiêu bài. Đổi lại, bạn phải tạo vài asset riêng và quản lý revision, thay vì một asset dùng chung được sửa giữa các lượt.

**Đo theo frame nhưng ghi rõ giới hạn:** Blueprint dễ kiểm tra và đủ cho bài nhập môn. Đổi lại, đỉnh mẫu không phải đỉnh liên tục. Nếu camera thấy một chuyển động rất nhỏ mà bộ thu không nhận rise, ghi khác biệt và giới hạn ngưỡng, không kết luận camera hoặc solver sai.

Ba lựa chọn đó liên quan trực tiếp đến câu hỏi học tập. Nếu muốn thay một lựa chọn, mô tả câu hỏi mới rồi tạo revision mới; không thay ngầm trong một series đang so sánh.

### 7.5. Cổng nghiệm thu và bàn giao có thể đối chiếu

Không gộp “graph đã dựng”, “lượt đã chạy” và “giả thuyết được ủng hộ” thành một dấu PASS. Với mỗi cổng, giữ đường dẫn tới snapshot, log hoặc bảng kiểm tương ứng; nếu chưa có thì ghi NOT RUN hoặc chưa đủ bằng chứng, không dùng sơ đồ dự kiến thay chứng cứ.

| Cổng | Điều kiện chấp nhận trong fixture | Khi chưa đạt |
|---|---|---|
| Cấu hình | Đúng shape, hai reference asset, hai mode/cờ override và revision; mass được đọc lại riêng | Sửa cấu hình và audit lại trước series mới; không diễn giải khoảng trượt |
| Vòng đời | Mỗi request được nhận tạo một RunId, reset đủ và chỉ một SUMMARY; REJECT không tạo lượt | Giữ log request để chỉ rõ nhánh lỗi, không tính request bị từ chối là một mẫu |
| Quan sát | Sample cùng RunId, thời gian hữu hạn và khoảng frame không vượt giới hạn; contact đúng Table | Giữ INVALID/INCONCLUSIVE đúng nguyên nhân; không chuyển ô thiếu thành 0 |
| Phân loại | Slide và Bounce dùng đúng nhánh; NO_RISE_ABOVE_THRESHOLD không có peak giả | Đối chiếu cờ RiseSeen/FirstApexClosed và lý do đóng lượt trước khi báo số |
| So sánh | Chỉ ghép lượt hợp lệ cùng revision và cùng nhóm đối chứng; giữ cả ba lần lặp | Chạy series mới khi thay biến kiểm soát, không ghép hàng đẹp từ phiên khác |
| Kết luận | Nhận xét nêu phạm vi bảng ảo, cách lấy mẫu và điều chưa chứng minh | Thu hẹp phát biểu; không suy thành hành vi mọi body hoặc số đo liên tục |

Một kết quả hợp lệ nhưng không theo chiều hướng dự đoán vẫn cần được lưu. Khi ấy, phần thu mẫu có thể đáp ứng hợp đồng trong khi giả thuyết chưa được ủng hộ; không được đổi kết quả thành INVALID chỉ vì nó bất tiện. Ngược lại, cấu hình đúng không cứu được một lượt bị sample gap. Khi bàn giao, đặt ảnh cấu hình, log và bảng kết luận cạnh nhau bằng cùng mã phiên để người khác phân biệt hai tình huống đó.

## 8. Đọc kết quả mà không suy diễn quá mức

### 8.1. Ma sát cao không giải thích mọi trường hợp đứng yên

Một khối đứng yên có thể chưa bật simulate, đang ngủ, bị khóa translation, kẹt trong hình học hoặc đang bị script kéo lại. Chỉ sau khi những điều kiện đó được kiểm mới dùng sự khác biệt giữa S01 và S02 để bàn về ma sát.

Vì cả hai ca đặt cùng vận tốc đầu một lần, so độ dịch X trong cửa sổ có ý nghĩa hơn so ảnh vị trí ngẫu nhiên. Tuy nhiên, nếu một ca thiếu contact hoặc bị sample gap, không còn cơ sở A/B tương đương. Hai ảnh “trước và sau” không thay thế được nhật ký reset và mốc thời gian.

Không dùng giá trị Friction để tự quy ra số cm dừng trong Chaos mà bỏ qua bước giải mô phỏng. Một phép tính cơ học đơn giản có thể cho trực giác, nhưng không phải lời hứa về sai số hoặc kết quả của engine.

### 8.2. Restitution không phải độ cao theo phần trăm

Với một mô hình lý tưởng một chiều, mặt bàn cố định, không có mất mát khác và một hệ số vận tốc e, độ cao nảy xấp xỉ e² nhân độ cao rơi. Đây là suy luận toán học của mô hình đơn giản, không phải định nghĩa đầy đủ của mọi tiếp xúc trong Unreal.

Trong mô hình đó, từ 30 cm với e=0,4 cho 4,8 cm; e=0,8 cho 19,2 cm. Không ghi hai số ấy vào cột đo. Chúng chỉ giúp nhận ra vì sao “e=0,8 thì nảy lại 24 cm” là một suy luận không đúng ngay cả trong mô hình lý tưởng.

Trong lab thật, khóa xoay giảm một nguồn phân tán nhưng không loại mọi khác biệt số học. Ngưỡng nảy có thể ảnh hưởng tiếp xúc rất chậm, và bộ thu theo frame có thể bỏ đỉnh. Cách bàn giao đúng là giữ cả giá trị dự đoán có giả định lẫn quan sát có giới hạn ở hai cột riêng.

### 8.3. Không dùng CharacterMovement làm phép thử thay thế

Nếu một Character đi qua sàn có Physical Material khác mà tốc độ không đổi như cube, đó chưa phải lỗi của asset. Movement Component có mô hình di chuyển và tham số riêng; một nhân vật điều khiển không tương đương một rigid body tự do.

Bài chỉ kết luận về Block trong fixture đã mô tả. Muốn kiểm hành vi của nhân vật phải đặt một bài thử riêng, xác định đường movement và chính sách đọc surface. Không mở rộng kết luận bằng một ví dụ ngoài hợp đồng.

### 8.4. Vật liệu dùng chung là dữ liệu dùng chung

Sửa một Physical Material asset có thể làm đổi nhiều nơi đang tham chiếu nó. Vì thế các asset lab nằm trong thư mục riêng và có revision kiểm. Khi đưa ý tưởng vào game, tách asset dùng cho thiết kế đã phát hành khỏi bản đang thử.

Nếu cùng một asset được gán cho cả khối và bàn, sửa một phía trên thực tế có thể là sửa cả hai. Dùng hai reference khác tên chưa chắc đủ nếu chúng cùng trỏ đến một object. Kiểm object reference, không chỉ nhãn hiển thị trên giao diện tự làm.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân có thể có và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đổi màu mà khối không khác hành vi | Chỉ đổi Material hiển thị, chưa đổi đường vật liệu simple; hình đẹp bị nhầm với cấu hình tiếp xúc | Giữ màu cố định, mở đúng asset và kiểm Phys Material Override trên cả Table lẫn Block |
| Friction khối rất thấp nhưng kết quả chưa như dự đoán | Bỏ qua phía bàn hoặc combine mode khiến số tiếp xúc khác số trên khối | Ghi hai hệ số, cờ override và tính lại cùng thuộc tính bằng mode đã kiểm |
| Chọn Max nhưng số quan sát không đổi | Cờ override tắt, asset chưa lưu hoặc reference nhầm khiến ca không nhận thay đổi dự kiến | Mở asset từ reference ca, kiểm cờ/revision, lưu rồi chạy series mới; không sửa kết quả cũ |
| Khối không hề đi | Simulate tắt, translation X bị khóa hoặc Target sai làm chuyển động không có điều kiện đầu đúng | Kiểm trạng thái Block, locks, Target node và sample đầu; không vội tăng tác động |
| Khối đi đều mãi ở cùng tốc độ | Set Physics Linear Velocity chạy mỗi Tick, liên tục bù chuyển động nên che tác dụng tiếp xúc | Chỉ gọi một lần khi release; Tick chỉ đọc, rồi thu lại cả cặp S01/S02 |
| Lượt hai bắt đầu giữa không trung | Reset relative transform sau khi component tách do simulate khiến vị trí đầu sai baseline | Tắt simulate, đặt world transform và reset cờ trước lượt mới; đọc lại vị trí được đặt |
| Hình khối chạm bàn nhưng không có contact event | Shape, response hoặc event generation chưa đúng; ảnh không đủ làm mốc contact cho bộ thu | Kiểm simple box, block hai phía, cờ Hit và binding; giữ INCONCLUSIVE nếu chưa có sự kiện đúng Table |
| Đổi vật liệu nhưng mass không đổi | Kỳ vọng override runtime tính lại mass/inertia, rồi coi việc mass giữ nguyên là lỗi bề mặt | Giữ mass như biến kiểm soát, đọc Get Mass; tách bài thay mass khỏi so sánh vật liệu này |
| Khối nảy nhưng peak bằng 0 | Bỏ pha rise, cờ từ ca cũ hoặc thiếu contact làm số mặc định bị hiểu thành đỉnh thật | Kiểm reset, delta và chuỗi cờ; chỉ báo peak khi rise và apex closed, còn lại giữ trạng thái tương ứng |
| B02 dao động nhỏ quanh bàn | Tiếp xúc số học và dữ liệu theo frame không đồng nghĩa một pha nảy đã được nhận diện | Giữ ngưỡng rise đã khai báo, báo NO_RISE_ABOVE_THRESHOLD khi đúng quy tắc; không đặt lại ngưỡng sau khi thấy dữ liệu |
| Một lượt khác hẳn hai lượt còn lại | Điều kiện đầu, timestep hoặc revision khác làm đối chứng không còn tương đương | Giữ cả ba hàng, ghi ngoại lệ và điều tra từng biến; không xóa hàng xấu hoặc ghép revision |
| Số đo đẹp nhưng không giải thích được | Điền dự đoán vào thực nghiệm hoặc gộp nhiều RunId khiến không truy được nguồn số | Đối chiếu snapshot và sample từng lượt; phần chưa xác minh không dùng cho kết luận, ca chưa chạy giữ NOT RUN |

Bảng này là hướng điều tra, không phải chẩn đoán sẵn cho mọi dự án. Ví dụ “không đi” không chứng minh body đang ngủ. Hãy kiểm trạng thái thay vì bật tắt nhiều tùy chọn cho tới khi thấy chuyển động.

Khi sửa một nguyên nhân, tạo một lượt mới. Không tiếp tục dùng cùng RunId sau khi đổi collision hay material giữa chừng. Lịch sử thay đổi là phần giúp người khác hiểu bạn đã thử điều gì.

## 10. Bài thực hành

Mỗi bài bắt đầu từ fixture nền LAB-R01, không cộng dồn thay đổi của bài trước. Viết lời giải trước khi mở phần đối chiếu.

### Bài 1 — Tính cặp hệ số, không đoán từ một phía

Một khối có Friction=0,2, bàn có Friction=0,6. Cả hai bật override và dùng cùng một mode. Tính giá trị kết hợp cho Average, Min, Multiply và Max. Nếu người thiết kế chỉ nói “khối có ma sát 0,2”, còn thiếu thông tin nào để giải thích tiếp xúc? Không cần chạy Unreal cho câu này.

### Bài 2 — Tách cấu hình khỏi độ cao

Một ca thả thấp dùng restitution khối 0,6 và bàn 0,2, cả hai chọn Average. Độ cao rơi lý tưởng là 30 cm. Tính hệ số kết hợp và độ cao theo mô hình lý tưởng e²h. Nêu hai lý do không được điền số tính được vào cột SampledFirstPeakCm của một lượt NOT RUN.

### Bài 3 — Xử lý log thiếu bằng chứng

Một hàng có CaseId=B01, Reason=WINDOW_COMPLETE, ContactSeen=false, RiseSeen=false, SampleCount=120. Người học muốn báo “độ nảy bằng 0 vì restitution Average không hoạt động”. Hãy phân loại đúng kết quả, liệt kê ba nơi cần kiểm trước lượt mới và giải thích vì sao số mẫu nhiều không đủ.

### Bài 4 — Thiết kế sửa lỗi không đổi nhiều biến

Ở S01, log cho thấy khối có Vx gần 35 cm/s ở mọi frame và cứ đi đều. Bạn phát hiện Set Physics Linear Velocity nằm trên Tick. Đề xuất bản sửa nhỏ nhất, dữ liệu cần xóa/reset, cách chạy lại S01/S02 và kết luận nào vẫn chưa được phép nói khi chưa có kết quả mới.

### Bài 5 — Quyết định tập dữ liệu có thể so sánh

Bảng dưới là **dữ liệu giả định để đọc hồ sơ**, không phải lượt Unreal đã chạy. Các hàng đều được ghi là đã kết thúc cửa sổ, trừ khi Reason nêu lỗi.

| Hàng | CaseId / Revision | Thông tin quyết định |
|---|---|---|
| A | S01 / LAB-R01 | ContactSeen=true, OBSERVED/SLIDE_WINDOW |
| B | S02 / LAB-R02 | ContactSeen=true, OBSERVED/SLIDE_WINDOW; revision đã đổi damping |
| C | S02 / LAB-R01 | Reason=INVALID/SAMPLING_GAP |
| D | B02 / LAB-R01 | ContactSeen=true, OBSERVED/NO_RISE_ABOVE_THRESHOLD |

Lập bảng chọn/loại cho phép so ma sát S01–S02 trên cùng baseline. Nêu vì sao không được dùng D làm “đỉnh nảy 0 cm”, và đề xuất kế hoạch thu lại tối thiểu theo quy ước ba lần lặp của bài. Đầu ra là quyết định có lý do và một câu kết luận được phép nói ngay, không cần dựng thêm cơ chế.

<details>
<summary>Đối chiếu bài thực hành</summary>

**Bài 1:** Average=0,4; Min=0,2; Multiply=0,12; Max=0,6. Còn thiếu ít nhất vật liệu của phía bàn, mode/cờ override có hiệu lực theo cấu hình và đường collision đang sử dụng. Kết quả tính chỉ nói về cặp tham số; chưa nói body thực sự trượt trong một lượt.

**Bài 2:** e=(0,6+0,2)/2=0,4; mô hình lý tưởng cho 0,4²×30=4,8 cm. Đây là dự đoán của một mô hình có giả định, chưa có lượt chạy. Bộ đo Blueprint lấy mẫu theo frame, còn solver và ngưỡng tiếp xúc có thể tạo khác biệt; SampledFirstPeakCm chỉ được điền từ mẫu thực sự có rise và apex closed. Giữ NOT RUN khi chưa chạy.

**Bài 3:** INCONCLUSIVE/NO_CONTACT_EVENT, không phải đỉnh bằng 0. Kiểm Block có simulate và xuống đúng bàn; kiểm simple shape/response hai phía; kiểm Simulation Generates Hit Events và binding đúng component. Có 120 lần đọc vị trí không chứng minh đã nhận đúng tiếp xúc cần làm mốc.

**Bài 4:** Bỏ lời gọi đặt vận tốc khỏi Tick, giữ đúng một lần ở release của RequestRun. Tạo series mới, reset samples, cờ, transform và initial velocity cho từng lượt. Chạy lại cả S01 và S02 dưới cùng revision đã sửa; không lấy S02 cũ ghép với S01 mới. Chưa thể tuyên bố khoảng cách dừng, mức chênh hoặc asset đã đúng chỉ nhờ sửa graph.

**Bài 5:** A là một lượt có thể xét trong nhóm Slide nhưng chưa đủ bộ ba. B không ghép với A vì damping và revision khác; C cùng revision nhưng INVALID nên không dùng làm số quan sát; D thuộc nhóm Bounce, không phải đối chứng ma sát. NO_RISE_ABOVE_THRESHOLD chỉ nói bộ thu không nhận rise vượt ngưỡng, không cung cấp một đỉnh chính xác bằng 0. Kế hoạch rõ ràng là chọn một revision đã audit, giữ cùng damping và toàn bộ baseline rồi thu ba S01 và ba S02 độc lập, giữ cả ngoại lệ. Chỉ có thể tận dụng A nếu xác minh được đầy đủ hồ sơ, baseline và tính tương đương của series; không mặc định tận dụng từ bảng tóm tắt này. Câu được phép nói ngay: “Bảng hiện tại chưa đủ bộ dữ liệu tương đương để kết luận chênh lệch ma sát giữa S01 và S02.” Không được khẳng định S02 dừng sớm hơn khi chưa có dữ liệu phù hợp.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao cùng một khối restitution=0,8 có thể cho số kết hợp khác nhau trên hai bàn?
2. Tại sao lab khóa rotation, và giới hạn nào đi kèm lựa chọn đó?
3. Set PhysicalMaterial Override lúc đang chạy có tự tính lại toàn bộ mass/inertia không?
4. Phân biệt NOT RUN, INVALID và OBSERVED/NO_RISE_ABOVE_THRESHOLD.
5. Vì sao replay một ảnh chụp khối trên bàn không thay cho snapshot vật liệu và RunId?
6. Nếu hai material có combine mode khác nhau, có thể tự lấy mode từ phía khối không?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Cần giá trị restitution phía bàn và mode chung. Với bàn 0 và Average, số kết hợp là 0,4; đổi bàn hoặc mode có thể đổi số. Không suy ra trực tiếp một độ cao đã đo.
2. Để chiều cao đáy tính được bằng Z tâm trừ 5 cm và giảm biến xoay. Nó không còn đại diện cho cube xoay tự do; bỏ khóa đòi hỏi fixture và cách đo khác.
3. Không. Tài liệu API nêu giới hạn này. Lab giữ mass riêng và ghi Get Mass để tránh coi một thay đổi bề mặt là thay đổi toàn bộ body.
4. NOT RUN là chưa có lượt quan sát. INVALID là lượt vi phạm hợp đồng, như sample gap. NO_RISE_ABOVE_THRESHOLD là quan sát hợp lệ không nhận rise theo ngưỡng đã khai báo, không khẳng định chuyển động đúng bằng 0.
5. Ảnh không cho biết asset nào được yêu cầu gán, revision, reset hay thời điểm dữ liệu. Một ảnh có thể thuộc lượt khác; cần liên kết chứng cứ.
6. Không. Bài cố ý đặt cùng mode hai phía. Ngoài hợp đồng này cần kiểm quy tắc của đúng engine, không chọn tùy tiện.

</details>

## 12. Checklist nghiệm thu / rà soát

- [ ] H1, mục tiêu và các ca chỉ nói về Physical Material cho đồ vật ảo đơn giản.
- [ ] Simple collision của cube, kích thước asset, scale và tọa độ bàn đã được kiểm.
- [ ] Hai phía có đúng asset, hai cờ override bật và mode được ghi rõ.
- [ ] Mass, damping, constraints và cấu hình world giữ nguyên trong series.
- [ ] Mỗi lượt có reset, RunId và snapshot riêng; không điều khiển vị trí trên Tick.
- [ ] Callback chỉ nhận đúng Table và không reset pha nảy bởi contact tiếp theo.
- [ ] Bộ thu ghi thời gian, cờ và giới hạn; không biến dữ liệu thiếu thành số 0.
- [ ] Mọi số dự đoán tách khỏi quan sát, mọi ca chưa chạy vẫn NOT RUN.
- [ ] Có bảng riêng từng lượt và giữ lại các ngoại lệ thay vì xóa hàng xấu.
- [ ] Hồ sơ bàn giao ghi phiên bản, revision, giới hạn lấy mẫu và điều chưa chứng minh.
- [ ] Mỗi cổng nghiệm thu chỉ rõ bằng chứng tương ứng, không gộp cấu hình đúng với giả thuyết đã được xác nhận.
- [ ] Tập so sánh không trộn revision, nhóm Slide/Bounce hoặc trạng thái INVALID với các số quan sát hợp lệ.

**Kết luận:** Kiểm soát phản ứng tiếp xúc không chỉ là kéo một thanh Friction hoặc Restitution. Một ví dụ có thể giải thích được cần đúng shape, đúng hai vật liệu, đúng mode và đúng bằng chứng. Khi tách cấu hình khỏi quan sát, bạn vừa điều chỉnh trải nghiệm game có chủ đích vừa tránh biến một chuyển động nhìn có vẻ hợp lý thành một kết luận vượt quá dữ liệu.

## 13. Tài liệu tham khảo

Ba nguồn ghim phiên bản dưới đây được đọc ở nhánh UE 5.5; hai hướng dẫn không ghim được website trả về ở nhánh 5.9 lúc đối chiếu. Đây là phiên bản tài liệu, không xác nhận engine đang cài của người học. Đối chiếu lại giao diện và header đúng bản project trước khi triển khai; không lấy nhánh mặc định website làm bằng chứng cho một lượt chạy.

- [Physical Materials Reference, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/physical-materials-reference-for-unreal-engine?application_version=5.5): tra thuộc tính và bốn phép combine, không dùng thay số đo.
- [UPhysicalMaterial, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/PhysicsCore/PhysicalMaterials/UPhysicalMaterial?application_version=5.5): đối chiếu kiểu asset và các cờ override.
- [UPrimitiveComponent::SetPhysMaterialOverride, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UPrimitiveComponent/SetPhysMaterialOverride?application_version=5.5): kiểm node gán và giới hạn cập nhật mass/inertia.
- [Assign a Physical Material in the Static Mesh Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/assign-a-physical-material-in-the-static-mesh-editor-in-unreal-engine): phân biệt nơi gán vật liệu simple với vật liệu theo mesh.
- [Simple versus Complex Collision](https://dev.epicgames.com/documentation/unreal-engine/simple-versus-complex-collision-in-unreal-engine?lang=en-US): kiểm lựa chọn hình học cho phạm vi collision, không trộn trace khác đường với phép thử body.
