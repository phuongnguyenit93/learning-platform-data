# Tạo khớp và giới hạn chuyển động bằng Physics Constraint

> **Trọng tâm:** Dựng một bảng nhãn trưng bày ảo có một bậc tự do quay, giữ đúng vị trí khớp và chỉ cho nhãn xoay trong một góc nhỏ. Ta bắt đầu từ hợp đồng chuyển động, chọn hai body, đặt hệ trục khớp rồi mới quan sát mô phỏng. Một vật trông giống bản lề chưa chắc đã có ràng buộc vật lý đúng.
>
> **Nguyên tắc cốt lõi:** Nghiệm thu quan hệ giữa đúng hai body tại đúng frame, không nghiệm thu từ hình dáng hoặc một con số góc đứng riêng. Tách cấu hình, mẫu quan sát và kết luận; giữ bằng chứng thiếu là thiếu thay vì tăng dung sai hoặc ghi transform để làm hình ảnh trông đúng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuyển mô tả “chỉ được xoay nhẹ quanh mép đứng” thành các bậc tự do cần khóa hoặc giới hạn.
- Phân biệt attachment của component, collision, mô phỏng body và Physics Constraint.
- Dựng Blueprint một bảng nhãn ảo gồm body neo, body động và một Physics Constraint Component có tên rõ ràng.
- Giải thích vì sao vị trí và hướng của reference frame quyết định chuyển động, không phải tên trục của Actor.
- Tổ chức một lượt quan sát hữu hạn, đọc sai số hình học và phân biệt bằng chứng thật với kết quả dự kiến.
- Khoanh vùng trường hợp nhãn không chuyển động, quay sai trục, bị dịch khỏi mép hoặc bị kẹt mà không sửa hàng loạt thông số.

## 1. Bối cảnh: bảng nhãn nhỏ trong bảo tàng ảo

Trong một cảnh Unreal Engine, một bảng nhãn đặt cạnh mô hình nghệ thuật có thể xoay rất nhẹ để người xem nhận ra đây là vật thể tương tác. Nhãn không cần bay, rơi, va đập hoặc quay toàn vòng. Yêu cầu sản phẩm là bảng chỉ đổi hướng quanh một đường đứng cố định ở mép trái, trong khoảng đối xứng nhỏ quanh tư thế nghỉ.

Đây là tình huống **thuần ảo trong Editor**, không phải hướng dẫn chế tạo bản lề hay xác nhận khả năng chịu lực của vật thật. Kích thước và số đo bên dưới chỉ là dữ kiện cho cảnh học tập. Không suy diễn các giá trị mô phỏng thành thông số cơ khí thực.

Đội nội dung đưa ra ba phát biểu tưởng giống nhau:

1. “Nhãn là con của chân đế.”
2. “Nhãn có collision.”
3. “Nhãn bị ràng buộc tại mép.”

Chúng giải quyết ba vấn đề khác nhau. Hierarchy quản lý quan hệ transform và tổ chức component; collision xác định hình học và phản ứng khi các body gặp nhau; constraint mô tả quan hệ chuyển động giữa hai body. Bật một mục không tự tạo hai mục còn lại. Đặc biệt, không coi đường nối trong Components panel là một khớp vật lý đã hoạt động.

Bản học này dùng **một body neo không mô phỏng và một body nhãn mô phỏng**, cùng một Physics Constraint Component. Ta không dựng chuỗi nhiều khớp, không thêm mạng, không dùng Skeletal Mesh, không thay engine solver và không dùng motor trong bài nền. Cách giới hạn phạm vi này giúp mọi sai khác đều quay lại vài đầu vào cụ thể.

### 1.1. Hợp đồng cần giao trước khi mở Details

| Câu hỏi | Quyết định cho sản phẩm mẫu |
|---|---|
| Hai đối tượng nào được nối? | `AnchorMesh` và `PanelMesh` trong cùng một Actor |
| Vị trí khớp ở đâu? | Đường đứng đi qua mép trái của nhãn, tại điểm chuẩn H |
| Được tịnh tiến không? | Không; ba chuyển động thẳng đều Locked |
| Được quay theo mấy bậc tự do? | Một; twist của hệ trục khớp |
| Góc cho phép là bao nhiêu? | Limited 15 độ mỗi phía quanh tư thế tham chiếu |
| Hai swing ra sao? | Cả hai Locked |
| Tác động mở đầu? | Một lần đặt vận tốc góc nhỏ trong ca quan sát, không ghi lại ở Tick |
| Trọng lực và motor? | Tắt trong fixture nền để cô lập quan hệ khớp |
| Khi hết lượt? | Dừng lấy mẫu, giữ kết quả, không tự nhận ca khác |
| Cần reset? | Kết thúc PIE rồi mở một lượt mới từ tư thế nguồn |

“Limited 15 độ” ở đây không có nghĩa được quay từ 0 đến 15 độ rồi tự đóng. Nó mô tả giới hạn hai phía quanh frame tham chiếu trong cấu hình đối xứng của fixture. Chuyển động tự trở về cần một cơ chế khác; bản nền cố ý không thêm cơ chế đó.

### 1.2. Điều bài học chưa xác nhận

Tài liệu cung cấp recipe Blueprint và tiêu chí quan sát, **không kèm bằng chứng đã biên dịch hoặc chạy project**. Mọi ô thực nghiệm ban đầu là NOT RUN. Các ví dụ bảng tính hình học là suy luận từ dữ kiện, không phải log đo từ Chaos. Người triển khai phải ghi phiên bản Unreal, project, platform và kết quả thật trước khi đánh PASS.

## 2. Tư duy bằng bậc tự do, không bằng hình dáng

Hai rigid body chưa bị ràng buộc có thể thay đổi vị trí và hướng tương đối. Để nói về một khớp, ta tách phần tịnh tiến và phần góc. Mục tiêu không phải học thuộc “bản lề bằng checkbox nào”, mà là nêu được chuyển động nào bị cấm, chuyển động nào được phép và chuyển động được phép đo trong hệ trục nào.

Với bảng nhãn, tâm nhãn có thể đi thành một cung nhỏ mặc dù ba chuyển động thẳng tại **khung khớp** đều bị khóa. Không có mâu thuẫn: điểm nối tại mép bị giữ, còn tâm nhãn cách mép một khoảng nên đổi vị trí khi body quay. Khóa tịnh tiến của khớp không có nghĩa tọa độ world của mọi điểm trên nhãn đều không đổi.

Hãy dùng hình dung đơn giản: đánh dấu một chấm tại mép nhãn và một chấm giữa nhãn. Khi nhãn xoay đúng, chấm mép gần như đứng yên trong sai số quan sát, chấm giữa chạy thành cung. Nếu bạn kiểm tra nhầm tâm nhãn và kết luận “khóa XYZ không hoạt động”, bạn đang đo sai đại lượng.

### 2.1. Ba chế độ chuyển động

Theo [Physics Constraint Reference, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-constraint-reference-in-unreal-engine?application_version=5.5), các chuyển động có ba lựa chọn Free, Limited và Locked. Hiểu thực hành ngắn gọn:

- **Free:** bỏ giới hạn của chính bậc tự do đó, không đồng nghĩa toàn body bỏ mọi ràng buộc.
- **Limited:** cho thay đổi trong một phạm vi đã chọn.
- **Locked:** giữ quan hệ của bậc tự do ấy quanh frame tham chiếu.

Một cấu hình có hai trục Free vô tình còn lại sẽ khác hẳn bản lề một trục, dù ảnh ở trạng thái nghỉ trông giống nhau. Ngược lại, khóa toàn bộ phần góc tạo một mối nối không cho đổi hướng tương đối; đó không phải bản lề để kiểm tra góc.

### 2.2. Chọn bảng chế độ trước, chọn số sau

| Mẫu quan hệ ảo | Linear X/Y/Z | Phần góc | Dấu hiệu phân biệt |
|---|---|---|---|
| Bảng nhãn của bài | Đều Locked | Twist Limited, hai swing Locked | Chỉ đổi hướng quanh đường mép |
| Mối nối giữ nguyên tư thế | Đều Locked | Đều Locked | Không có chuyển động tương đối dự kiến |
| Thanh trượt giao diện 3D | Một Limited, hai Locked | Đều Locked | Dịch dọc một đường, không quay |
| Vật treo linh hoạt | Đều Locked | Nhiều chuyển động góc được phép | Không thể giải thích bằng một góc duy nhất |

Bảng chỉ giúp phân loại. Các ví dụ ngoài bảng nhãn không phải cấu hình để cài đồng thời vào sản phẩm. Trong ca nền, không hoán đổi sang thanh trượt hoặc vật treo rồi tiếp tục dùng cùng tiêu chí nghiệm thu.

### 2.3. Giới hạn khác với cách tạo chuyển động

Constraint không phải lệnh “hãy mở nhãn”. Nó quy định quan hệ cần được duy trì khi mô phỏng giải chuyển động. Nếu mọi thứ bắt đầu đứng yên, trọng lực tắt, không motor và không có tác động ban đầu, đứng yên là kết quả hợp lý. Không thấy xoay không đủ để kết luận Locked và Limited có cùng ý nghĩa.

Vì vậy fixture tách hai bước: **cấu hình quan hệ** và **một yêu cầu quan sát có tác động mở đầu nhỏ**. Chỉ bước thứ hai tạo vận tốc ban đầu. Không đặt vận tốc mỗi frame, không dùng Timeline ghi rotation lên body đang mô phỏng, không kéo bằng gizmo rồi coi đó là cùng một thí nghiệm.

## 3. Reference frame: điểm nối và hướng trục phải cùng đúng

Physics Constraint có các frame tham chiếu gắn với hai body. Vị trí xác định chỗ nối; hướng xác định các trục mà linear và angular motion sử dụng. Không nên suy ra trục của khớp từ trục của camera, từ yaw của Actor hoặc từ hình vẽ trang trí.

Trong sản phẩm mẫu, **trục X cục bộ của khớp được đặt dọc đường đứng của nhãn**. [FTwistConstraint, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/PhysicsEngine/FTwistConstraint?application_version=5.5) mô tả twist quanh trục X; trong fixture, hai swing bị khóa. Ta dùng `Make Rot from X` với hướng đứng của Actor để dựng orientation, thay vì ghi nhớ một bộ Euler có dấu dễ nhầm.

Quy tắc thực hành: bật hiển thị local axes của constraint, kiểm mũi tên trục chính dọc mép rồi mới đặt nhãn. Đổi một giá trị góc không thể bù cho frame đặt sai vị trí. Giảm damping không sửa được việc hai component bị bind nhầm.

### 3.1. Hai sai lệch độc lập

**Sai vị trí:** khớp nằm tại tâm nhãn thay vì mép. Nhãn có thể vẫn quay rất mượt quanh trục đứng, nhưng sản phẩm sai vì đường mép không cố định.

**Sai hướng:** khớp ở đúng mép nhưng trục chính nằm ngang. Nhãn sẽ có xu hướng đổi hướng theo mặt phẳng khác với ý định, hoặc vận tốc đặt theo hướng đứng bị phần Locked loại đi.

Hai lỗi cần hai bằng chứng khác nhau. Đặt thêm đường đứng màu vàng tại H giúp nhìn vị trí; đọc vector `HingeAxisWorld` giúp kiểm hướng. Một screenshot có vòng cung không đủ chứng minh cả hai.

### 3.2. Khi bind diễn ra cũng là dữ kiện

[SetConstrainedComponents, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/PhysicsEngine/UPhysicsConstraintComponent/SetConstrainedCo-?application_version=5.5) cho phép chỉ định component trực tiếp và cập nhật frame từ tư thế hiện tại. Vì vậy bản học bind **một lần khi nhãn đang ở tư thế nguồn**, trước ca chuyển động. Gọi lại sau khi nhãn đã xoay có thể thay đổi mốc tham chiếu mà người quan sát tưởng còn giữ nguyên.

Trong recipe, Component Name 1/2 không phải chuỗi lấy từ tên Actor trong Outliner. Ta kéo reference của component thật vào node. Tên `AnchorMesh` và `PanelMesh` vẫn phải thống nhất trong tài liệu để người review kiểm được binding. `Bone Name` để None vì cả hai đều là Static Mesh Component, không phải body của một Skeletal Mesh.

### 3.3. Attachment không thay thế frame vật lý

`PanelMesh` có thể xuất hiện dưới một Scene Component trong cây Blueprint. Khi bật mô phỏng cho một body đơn, cần đọc transform world của body thực và không giả định mọi thay đổi relative transform sau đó vẫn điều khiển như lúc đang ở Editor. Bài này tránh tranh chấp bằng cách hoàn tất vị trí nguồn trước PIE và không di chuyển Actor hoặc root trong lượt quan sát.

Từ đó có một quy tắc review hữu ích: nếu graph vừa sử dụng solver cho Panel vừa gọi SetWorldTransform lên Panel ở Tick để “giữ bản lề”, hãy dừng. Bạn chưa biết hình ảnh đến từ constraint hay từ lệnh ghi transform. Cần bỏ tác nhân chồng lấn trước khi đánh giá quan hệ vật lý.

## 4. Sản phẩm mẫu: GalleryPlacardJoint

Đầu ra là một Blueprint Actor `BP_GalleryPlacardJoint` đặt trong level rỗng `L_GalleryPlacardJoint`. Người học tạo được một ca không tác động và hai ca quay nhỏ trái/phải, mỗi ca chạy trong PIE mới. Một bảng report ghi góc có dấu, sai số điểm mép, sai lệch trục và trạng thái ca. Không cần plugin điều khiển, không cần C++, không cần thiết bị ngoài.

### 4.1. Dữ kiện hình học

Dùng đơn vị Unreal thông thường cm và độ. Tạo hai Static Mesh box với kích thước đã bake vào asset, để scale của Actor và mọi component đều là `(1,1,1)`. Nếu dùng công cụ Modeling để tạo box, kiểm kích thước asset trong Editor; không để component scale không đồng nhất thay cho bước bake.

| Tên | Kích thước đầy đủ X/Y/Z | Tâm trong không gian Actor | Vai trò |
|---|---:|---:|---|
| `SM_GalleryAnchor` | 6 / 6 / 36 | Mesh có pivot ở tâm | Hình khối neo đơn giản |
| `SM_GalleryPanel` | 40 / 2 / 28 | Mesh có pivot ở tâm | Hình khối nhãn |
| `AnchorMesh` | Dùng asset Anchor, scale 1 | `(-4,0,100)` | Body không mô phỏng |
| `PanelMesh` | Dùng asset Panel, scale 1 | `(20,0,100)` | Body mô phỏng |
| `Hinge` | Physics Constraint Component | `(0,0,100)` | Điểm H của khớp |

Ở tư thế nguồn, Panel trải từ X=0 đến X=40; mép trái đi qua H và song song Z. Anchor trải từ X=-7 đến X=-1, chừa khoảng hở 1 cm tới mép Panel. Hình học không cần chạm nhau để constraint nối hai body.

Tạo simple box collision cho từng asset; không dùng lựa chọn lấy triangle mesh phức tạp thay simple của body mô phỏng trong fixture. Cả hai asset có collision thực, không chỉ có hình render. Nhãn văn bản có thể dùng một Text Render riêng để trang trí nhưng không có collision, không mô phỏng và không tham gia binding. Chưa cần thêm text khi đang nghiệm thu bước đầu.

### 4.2. Cây component

```text
BP_GalleryPlacardJoint
└── SceneRoot
    ├── AnchorMesh   : StaticMeshComponent
    ├── PanelMesh    : StaticMeshComponent
    ├── Hinge        : PhysicsConstraintComponent
    └── LabelTitle   : TextRenderComponent (optional, no collision)
```

Giữ `SceneRoot` cố định trong suốt một lượt. Đặt Mobility phù hợp cho các component vật lý; trong fixture, Anchor và Panel đều Movable nhưng chỉ Panel bật Simulate Physics. “Không mô phỏng” ở Anchor không có nghĩa Actor sẽ tự đứng yên nếu graph vẫn di chuyển root; vì vậy việc không có lệnh di chuyển root là một phần hợp đồng.

Với Hinge, đặt relative location `(0,0,100)`. Đặt relative rotation bằng kết quả `Make Rot from X` cho vector local `(0,0,1)`, hoặc xoay trong Editor rồi kiểm vector trục chính tương đương. Cách thứ hai chỉ được nghiệm thu khi đã đối chiếu trục; không ghi một bộ Euler chưa kiểm vào tài liệu bàn giao.

### 4.3. Cấu hình body và constraint

Đây là bảng giá trị của **fixture học tập**, không phải preset phổ quát cho mọi project:

| Nhóm | Thuộc tính | Giá trị nền |
|---|---|---|
| Panel | Simulate Physics | True |
| Panel | Enable Gravity | False |
| Panel | Mass override | 1 kg, ghi rõ đã bật override |
| Panel | Linear Damping | 0.2 |
| Panel | Angular Damping | 0.15 |
| Panel | Scale | 1 / 1 / 1 |
| Anchor | Simulate Physics | False |
| Anchor | Scale | 1 / 1 / 1 |
| Cả hai | Collision Enabled | Query and Physics |
| Cả hai | Body collision | Simple box |
| Hinge | Linear X / Y / Z Motion | Locked / Locked / Locked |
| Hinge | Swing 1 / Swing 2 Motion | Locked / Locked |
| Hinge | Twist Motion | Limited |
| Hinge | Twist Limit Angle | 15 độ |
| Hinge | Twist Soft Constraint | False cho ca nền |
| Hinge | Disable Collision | True, chỉ cho cặp bị nối |
| Hinge | Linear / Angular Breakable | False / False |
| Hinge | Linear / Angular Plasticity | False / False |
| Hinge | Orientation / Velocity Drive | Tắt mọi drive |
| Hinge | Projection | Tắt trong fixture nền |
| Hinge | Shock Propagation | Tắt trong fixture nền |

Nếu phiên bản Editor trình bày projection thành hai lựa chọn linear/angular, tắt cả hai. Không sửa biến console toàn project để đạt bảng trên. Nếu project đang có một quy ước vật lý tùy biến không xác định, hãy ghi ngoại lệ thay vì ngầm giả định preset là mặc định engine.

`Disable Collision` chỉ loại tương tác collision giữa hai component nối trong constraint; nó không biến Panel thành vật không có collision với phần còn lại của level. Vì vậy level nền phải trống quanh quỹ đạo nhỏ của nhãn. Camera, Pawn và hình trang trí cũng cần tránh tác động vật lý lên nhãn trong các ca nguồn.

Một số mục nâng cao không phải “nút ổn định miễn phí”. Bản nền tắt chúng để không che một frame sai. Chỉ mở rộng từng mục trong một bản sao có mã ca riêng sau khi baseline có bằng chứng. Việc solver có sai số hữu hạn không cho phép bỏ qua mọi lệch vị trí dưới tên “đặc tính vật lý”.

### 4.4. Vì sao chọn thiết kế này?

1. **Một body động và một body neo:** số quan hệ phải quan sát ít, không có chuyển động của cả cụm làm người học nhầm sai lệch tương đối với chuyển động world. Đổi lại, bài chưa đại diện chuỗi nhiều body.
2. **Chọn twist và khóa hai swing:** góc có dấu của nhãn có thể đo từ hai vector trên một mặt phẳng. Đổi lại, không mô tả được vật treo xoay tự do.
3. **Tắt trọng lực và drive:** cô lập việc khớp có đúng hay không trước khi thêm quy tắc điều khiển. Đổi lại, nhãn không tự trở về tư thế nghỉ; đó là hành vi có chủ ý.
4. **Khởi tạo mỗi ca bằng PIE mới:** tránh reset nửa vời để lại vận tốc, reference frame hoặc state từ ca trước. Đổi lại, người học mất thêm một thao tác mở lượt.
5. **Dùng điểm mép tái dựng từ transform Panel:** kiểm được điều sản phẩm thật sự yêu cầu, thay vì chỉ nhìn tâm body có dịch hay không. Đổi lại, phải giữ đúng dữ kiện pivot asset.

### 4.5. Ngưỡng kiểm của bài học

| Đại lượng | Ngưỡng quan sát mẫu |
|---|---:|
| Độ lệch điểm mép `EdgeErrorCm` | Không vượt 0.5 cm trong các mẫu hợp lệ |
| Độ lệch trục đứng `AxisTiltDeg` | Không vượt 1 độ trong các mẫu hợp lệ |
| Góc twist suy ra `SignedAngleDeg` | Trong [-16,16] độ ở các mẫu hợp lệ |
| Dấu chuyển động khi khởi đầu dương/âm | Có mẫu vượt +2 / dưới -2 độ tương ứng |
| Chu kỳ lấy mẫu mong muốn | 0.1 giây |
| Cửa sổ ca | 4 giây thời gian game, ghi thời điểm thực tế |
| Mức tiếp cận biên để xem là đã quan sát biên | Có mẫu đạt ít nhất +14 / nhiều nhất -14 độ |
| Thay đổi vị trí H so với đầu ca | Không vượt 0.01 cm trong fixture cố định |
| Thay đổi hướng trục H so với đầu ca | Không vượt 0.1 độ |

Các dung sai là **tiêu chí được đề xuất cho cảnh cụ thể**, không phải bảo đảm của Epic hoặc kết quả benchmark. Nếu vượt dung sai, ghi FAIL cho kiểm tra tương ứng rồi điều tra. Nếu không có mẫu tiếp cận biên trong bốn giây, chỉ kết luận phần tiếp cận biên chưa đủ dữ liệu, không tự tăng vận tốc hoặc kéo nhãn tới biên khi ca đang chạy.

Lấy mẫu 0.1 giây chỉ xác nhận các điểm đã quan sát. Không được tuyên bố liên tục không vượt giới hạn giữa hai mẫu. Muốn chứng minh mạnh hơn cần một kế hoạch đo khác và ghi rõ phạm vi. Bài nền không tuyên bố độ chính xác liên tục hoặc tính lặp lại bit-for-bit.

### 4.6. Đường bàn giao đầu-cuối và nhánh ngoại lệ

Recipe ở các mục 5–7 là phần triển khai đầy đủ của cùng sản phẩm, không phải những snippet cho các cảnh khác nhau. Đầu vào bàn giao gồm hai asset đã bake, đúng transform và bảng 4.3; đầu ra gồm Blueprint, level, bộ đo và hồ sơ J01–J12. Người nhận có thể lần một mã ca từ audit đến report thay vì chỉ nhận ảnh của nhãn.

| Cổng bàn giao | Dữ liệu phải có | Không đạt thì xử lý thế nào? |
|---|---|---|
| Nguồn trước PIE | Asset/pivot, collision, bảng mode và revision đã audit | Sửa nguồn và tạo lượt mới; không gọi kết quả cũ là của revision đã sửa |
| Khởi tạo | Preflight hợp lệ, binding đọc lại đúng AnchorMesh/PanelMesh và trạng thái READY | Giữ INIT_REJECT cùng lý do; chưa có một ca động thành công |
| Nhận một ca | REST/PLUS/MINUS với tốc độ đúng bảng, state Ready và frame nguồn hợp lệ | COMMAND_REJECT không được thay CaseSerial, timer hoặc mẫu của ca đang có |
| Quan sát hữu hạn | Snapshot gắn Serial/CaseId, giá trị hợp lệ, thời điểm game thật và điều kiện cảnh cố định | Lưu mẫu lỗi riêng; đóng lượt không đầy đủ nếu mất hợp đồng, không thay bằng góc 0 |
| Kết luận từng tiêu chí | Dữ liệu mép, trục, dấu góc, cửa sổ và điều kiện tiếp cận biên | Tách PASS/FAIL/INCONCLUSIVE theo từng hàng, không bỏ hàng chưa đủ chứng cứ |
| Chuyển giao | Graph/asset đúng revision, hồ sơ đầu vào, report và giới hạn lấy mẫu | Giữ NOT RUN cho phần chưa thực hiện; ảnh không có mã ca không thay được report |

Ví dụ ngoại lệ: PLUS có các mẫu hợp lệ nhưng chỉ đạt +6 độ. Dữ liệu ấy vẫn hữu ích để xét chiều quay và sai số mép; nó không kiểm tra được vùng gần biên +15 độ. Bàn giao report nguyên vẹn với J05 INCONCLUSIVE, cùng kế hoạch một lượt mới nếu muốn khảo sát thêm. Không kéo nhãn bằng tay, bind lại hay tăng tốc ngay giữa lượt để biến report hiện tại thành một phép thử khác.

## 5. Hợp đồng dữ liệu và vòng đời Blueprint

Một graph có các node đúng nhưng không có vòng đời rõ ràng vẫn dễ gây kết quả sai: bind lại sau chuyển động, nhận lệnh thứ hai trong ca đầu, dùng lại log cũ sau lỗi hoặc tiếp tục timer khi Actor kết thúc. Ta dùng state và dữ liệu hữu hạn trước khi nối graph.

### 5.1. Enum và biến

Tạo enum `EPlacardRunState`:

```text
NotReady
Ready
Observing
Finished
Rejected
```

Các biến trong `BP_GalleryPlacardJoint`:

| Biến | Kiểu | Giá trị ban đầu / ý nghĩa |
|---|---|---|
| `RunState` | EPlacardRunState | NotReady |
| `CaseId` | Name | None |
| `CaseSerial` | Integer | 0, tăng đúng lúc nhận ca |
| `RunStartTime` | Float | 0 |
| `LastSampleTime` | Float | 0 |
| `HingeOriginWorld` | Vector | Vị trí H ở đầu ca |
| `HingeAxisWorld` | Vector | Trục chính normalized đầu ca |
| `ReferenceDirWorld` | Vector | Hướng ngang nguồn của Panel sau chiếu |
| `AnchorTransformAtStart` | Transform | Dùng phát hiện nguồn bị di chuyển |
| `PanelEdgeLocal` | Vector | (-20,0,0), gắn với pivot asset Panel |
| `SampleHandle` | TimerHandle | Handle timer lấy mẫu |
| `MinAngleDeg` / `MaxAngleDeg` | Float | 0 / 0 |
| `MaxEdgeErrorCm` | Float | 0 |
| `MaxAxisTiltDeg` | Float | 0 |
| `bAllSamplesValid` | Boolean | True khi nhận ca |
| `SampleCount` | Integer | 0 |
| `LastError` | String | Rỗng |
| `bEvidenceWindowComplete` | Boolean | False |

Thêm Blueprint struct `FPlacardSample` gồm `Serial`, `CaseId`, `Elapsed`, `SignedAngleDeg`, `EdgeErrorCm`, `AxisTiltDeg`, `bValid`, `Reason`. Struct là bản ghi của một mẫu, không trộn với kết quả tổng của cả ca. `SampleCount` chỉ đếm mẫu hợp lệ nếu bạn định nghĩa như vậy; trong bài này ta dùng tổng số mẫu và duy trì thêm `ValidSampleCount` để không mất thông tin lỗi.

Thêm `ValidSampleCount` kiểu Integer ban đầu 0. Mảng `Samples` kiểu `FPlacardSample Array` có tối đa 64 phần tử. Bốn giây ở chu kỳ 0.1 giây thông thường tạo ít hơn 64 mẫu; nếu chạm trần, ghi lỗi `SampleCapacity` và kết thúc với dữ liệu không đầy đủ, không âm thầm xóa mẫu đầu.

### 5.2. State chuyển như thế nào?

```mermaid
flowchart TD
    A[BeginPlay] --> B[Kiểm component và body]
    B -->|Không hợp lệ| R[Rejected và ghi lý do]
    B -->|Hợp lệ| C[Bind Anchor và Panel ở tư thế nguồn]
    C --> D[Đọc lại component đã nối]
    D -->|Không khớp| R
    D -->|Khớp| E[Ready]
    E --> F[Nhận đúng một CaseId hợp lệ]
    F --> G[Lưu frame và mốc thời gian]
    G --> H[Tạo mẫu đầu tại tư thế nguồn]
    H -->|Không hợp lệ| R
    H -->|Hợp lệ| I[Đặt vận tốc góc một lần nếu ca cần]
    I --> J[Observing bằng timer hữu hạn]
    J --> K[Đọc một snapshot và cập nhật thống kê]
    K -->|Lỗi dữ liệu| R
    K -->|Chưa hết cửa sổ| J
    K -->|Đủ thời gian| L[Finished và tổng kết]
    L --> M[Chờ kết thúc PIE]
    R --> M
```

Lệnh gửi khi Observing hoặc Finished trả `CommandRejected` nhưng **không đổi state của ca đang có**. `Rejected` trong sơ đồ là lỗi khởi tạo hoặc lỗi khiến ca không còn đo được, không phải mọi lần người dùng bấm thừa. Tách hai khái niệm này giúp một lần bấm nhầm không xóa bộ dữ liệu hợp lệ.

### 5.3. Hàm Preflight

Tạo function `Preflight`, output `bOk:Boolean` và `Reason:String`. Kiểm theo thứ tự, dừng ở lỗi đầu:

1. Reference `AnchorMesh`, `PanelMesh`, `Hinge` đều valid.
2. Hai component mesh khác nhau, có Static Mesh asset và là hai body mong muốn.
3. Scale world mỗi component bằng 1 trong sai số nhỏ đã chọn; Actor không có scale âm.
4. Panel `Is Simulating Physics` là True; Anchor là False.
5. Panel gravity tắt và cả hai đang có physics collision phù hợp.
6. Tư thế nguồn đúng: H gần `(0,0,100)` trong không gian Actor, tâm Panel ở `(20,0,100)`, không có rotation nguồn ngoài hợp đồng.
7. Constraint được cấu hình theo bảng 4.3, đặc biệt không còn drive bật.
8. Level không có body ngoài dự kiến chặn đường xoay nhỏ của Panel.
9. Không có graph khác ghi transform, vận tốc hoặc bind lại trong lượt.

Một số mục là kiểm tra thủ công trong Editor chứ không phải node Blueprint có thể xác nhận hết ý định. Lập một bool `bEditorAuditConfirmed` chỉ để ghi người triển khai đã rà bảng trước lượt, **không gọi bool này là tự động chứng minh cấu hình đúng**. Nếu audit chưa làm, từ chối ca bằng `EditorAuditRequired`. Với sản phẩm thật, audit có thể thay bằng tooling phù hợp, ngoài phạm vi bài.

Không tự sửa các lỗi preflight rồi tiếp tục dưới cùng mã ca. Ví dụ thấy Panel chưa simulate thì bật nó trong graph và báo “đã qua” sẽ làm đầu vào thực khác hồ sơ. Hãy sửa Blueprint, mở PIE mới, tăng mã revision của fixture rồi chạy lại.

### 5.4. BeginPlay và binding

Recipe dưới đây là mô tả nối Blueprint, không phải chuỗi có thể dán thành mã C++:

```text
Event BeginPlay
  Set RunState = NotReady
  Clear Samples
  Set LastError = ""
  Call Preflight
  Branch bOk
    false:
      Set LastError = Reason
      Set RunState = Rejected
      Print "INIT_REJECT reason=<Reason>"
      Return
    true:
      Hinge -> Set Constrained Components
        Component 1 = AnchorMesh
        Bone Name 1 = None
        Component 2 = PanelMesh
        Bone Name 2 = None
      Hinge -> Get Constrained Components
      Compare returned references with AnchorMesh and PanelMesh
      Branch exact match
        false: set Rejected; reason = BindingMismatch; Return
        true: Set RunState = Ready
              Print "READY fixture=GalleryPlacardJoint revision=R1"
```

Kết quả `Get Constrained Components` khớp chứng minh **đúng reference đã được ghi nhận**, không tự chứng minh toàn bộ solver đang giữ khớp đúng. Mẫu động và kiểm điểm mép còn cần thiết. Tương tự, `Is Broken=False` không đủ chứng minh joint được khởi tạo, vì một trạng thái chưa tạo khớp không nên bị đọc thành “đang hoạt động tốt”.

Nếu dùng Details để khai báo Component Name thay cho bind bằng reference, không đồng thời giữ cả hai đường như nguồn chân lý cạnh tranh. Bài mẫu chọn đường reference ở BeginPlay và ghi nó trong report; sau đổi tên component, compile Blueprint rồi chạy lại preflight, không chỉ đổi tên chuỗi trong log.

## 6. Đo chuyển động đúng thứ cần giữ

Ta không lấy yaw world của Panel trừ yaw world của Actor. Phép trừ đó phụ thuộc tư thế nguồn và có thể nhầm điểm gián đoạn góc. Thay vào đó, dựng một góc có dấu trong mặt phẳng vuông góc trục khớp. Với góc nhỏ 15 độ, phép đo này dễ kiểm bằng hình học.

### 6.1. Chụp mốc đầu ca

Trong function `CaptureReference`:

- `HingeOriginWorld = Hinge.GetWorldLocation()`.
- `HingeAxisWorld = Normalize(Hinge.GetForwardVector())`.
- Lấy `D0 = PanelMesh.GetForwardVector()`.
- Chiếu `D0` lên mặt phẳng vuông góc `HingeAxisWorld`.
- Nếu chiều dài vector chiếu quá nhỏ, trả lỗi `ReferenceDirectionDegenerate`.
- Normalize vector chiếu thành `ReferenceDirWorld`.
- Lưu `AnchorTransformAtStart`.
- Xác minh điểm mép nguồn bằng phương pháp mục 6.2, không chỉ bằng tọa độ tâm.

Mọi vector ở đây đều là world vector sau khi component đã có transform nguồn. `PanelEdgeLocal=(-20,0,0)` lại là điểm trong local asset Panel, không phải world. Sự khác biệt này phải xuất hiện ngay trong tên biến và cách dùng node.

### 6.2. Đọc một mẫu

Dùng `Get World Transform` của Panel tại thời điểm lấy mẫu, lưu thành biến local `PanelSnapshot`; từ đó suy ra vị trí, rotation, vector và điểm mép. Đừng gọi nhiều getter rời rạc rồi tự nói tất cả là một thời điểm solver chính xác. Blueprint chạy tuần tự trên game thread cho ta snapshot dùng trong lần gọi, không cung cấp bảo đảm đồng bộ vật lý mạnh hơn những gì project thiết lập.

Định nghĩa:

```text
A  = HingeAxisWorld
R  = ReferenceDirWorld
D  = forward unit vector derived from PanelSnapshot rotation
Q  = Normalize(D - A * Dot(D, A))
C  = Clamp(Dot(R, Q), -1, 1)
S  = Dot(A, Cross(R, Q))
SignedAngleDeg = RadiansToDegrees(Atan2(S, C))

EdgeWorld  = TransformLocation(PanelSnapshot, PanelEdgeLocal)
EdgeErrorCm = Length(EdgeWorld - HingeOriginWorld)

PanelUpWorld = up unit vector from PanelSnapshot rotation
AxisTiltDeg  = RadiansToDegrees(
                 Acos(Clamp(Dot(PanelUpWorld, A), -1, 1)))
```

`Atan2` trong công thức là phiên bản trả radian; nếu bạn chọn node có tên Degrees rõ ràng thì không chuyển thêm lần nữa. Tương tự `Acos` cần thống nhất đơn vị với node đang dùng. Ghi lựa chọn vào comment graph để tránh một người sửa node mà giữ chuyển đổi cũ.

Góc dương tương ứng `Cross(R,Q)` cùng chiều A. Với tư thế nguồn identity, A=(0,0,1), R=(1,0,0), hướng gần (cos α,sin α,0) cho góc α dương. Đây là **oracle toán học** để kiểm graph bằng dữ liệu giả, không phải chứng nhận hướng chuyển động thật đã quan sát.

`AxisTiltDeg` chỉ có ý nghĩa trong fixture giữ PanelUp ban đầu song song A. Nếu bạn dựng nhãn có hướng up asset khác, phải đổi hợp đồng và cách đo; không bê nguyên công thức rồi tăng dung sai đến khi xanh.

### 6.3. Kiểm điểm mép bằng số nhỏ

Nếu Panel vẫn ở tư thế nguồn, tâm là (20,0,100) và rotation identity, điểm local (-20,0,0) biến thành (0,0,100). Sai số mép là 0 trong mô hình toán.

Nếu nhãn quay 10 độ đúng quanh mép, tâm world dự kiến theo hình học là:

```text
Center = (20*cos(10 deg), 20*sin(10 deg), 100)
       ≈ (19.6962, 3.4730, 100)
```

Rotation cũng phải quay 10 độ. Khi transform lại điểm local mép, nó vẫn về (0,0,100) trong tính toán lý tưởng. Nếu bạn giữ tâm ở (20,0,100) rồi chỉ đổi rotation 10 độ, điểm mép sẽ lệch; đó là khác biệt giữa quay quanh tâm asset và quay quanh H.

Không điền các con số này vào log runtime như đã đo. Chúng dùng để người học tự kiểm graph bằng một transform giả trong một function test độc lập, không tác động body đang mô phỏng.

### 6.4. Mẫu không hợp lệ là dữ liệu, không phải số 0

Nếu vector chiếu có độ dài gần 0, nếu component đã invalid, nếu Anchor/Hinge di chuyển ngoài hợp đồng hoặc giá trị không hữu hạn, không ghi góc 0 rồi tiếp tục. Một số 0 hợp lệ có nghĩa nhãn gần tư thế nguồn; một phép đo không thể tính là trạng thái khác.

`TryReadSample` trả `bValid=False` cùng `Reason`, lưu mẫu lỗi vào mảng với `bValid=False` và kết thúc ca không đầy đủ. Không cập nhật min/max từ trường góc của mẫu lỗi. Nếu bằng chứng nền bị mất, mọi tiêu chí cần dữ liệu đó phải là INCONCLUSIVE hoặc FAIL có giải thích, không được dùng lại sample của lần gọi trước.

Quy ước trạng thái báo cáo:

- **PASS:** đã có quan sát đáp ứng đúng tiêu chí được nêu và phạm vi lấy mẫu.
- **FAIL:** có quan sát hợp lệ trái tiêu chí, hoặc kiểm tra cấu hình bắt buộc sai.
- **INCONCLUSIVE:** đã bắt đầu nhưng thiếu điều kiện hoặc bằng chứng để quyết định một tiêu chí.
- **NOT RUN:** ca chưa được triển khai/chạy.
- **REJECT:** lệnh không được nhận; không tính thành một lượt thử thành công.

Một ca có thể PASS phần giữ điểm mép nhưng INCONCLUSIVE phần tiếp cận biên. Tránh nén cả hai thành nhãn “khớp chạy tốt”.

## 7. Nhận lệnh, tạo chuyển động nhỏ và thu thập mẫu

Để không phụ thuộc template input, fixture nhận một custom event `StartCase` có input `RequestedCase:Name`, `InitialSpeedDegPerSec:Float`. Với Blueprint instance đang được debug, có thể nối các lời gọi từ Level Blueprint khi bấm các phím riêng trong level học tập. Mỗi phiên PIE chỉ gọi một ca. Input của project thật có thể dùng Enhanced Input sau; điều đó không thay đổi hợp đồng của event.

Ba case hợp lệ:

| CaseId | InitialSpeedDegPerSec | Mục đích |
|---|---:|---|
| `REST` | 0 | Xác minh không tự tạo chuyển động đáng kể |
| `PLUS` | +8 | Quan sát chiều dương và giới hạn phía dương |
| `MINUS` | -8 | Quan sát chiều âm và giới hạn phía âm |

Không cho người dùng tùy nhập số rất lớn để ép nhãn đập tới giới hạn. Giá trị khác bảng là `InvalidCaseContract`. Đây là guard của fixture, không phải cơ chế bảo mật tổng quát. Nếu cần một ca khác, sửa dữ kiện nguồn trong bản sao có revision mới, không thay đầu vào đang được báo cáo như R1.

### 7.1. Recipe StartCase

Tạo function `ValidateCase` so khớp cả tên và tốc độ trong bảng, cho phép sai số số thực nhỏ nếu input được truyền qua biến. Event thực hiện theo thứ tự:

```text
StartCase(RequestedCase, InitialSpeedDegPerSec)
  If RunState != Ready:
    Print "COMMAND_REJECT reason=StateNotReady state=<RunState>"
    Return without replacing old evidence

  ValidateCase
  If invalid:
    Print "COMMAND_REJECT reason=InvalidCaseContract"
    Return; remain Ready

  Recheck component validity and fixed scene audit
  CaptureReference
  If reference invalid:
    Set RunState = Rejected
    Set LastError
    Return

  Increment CaseSerial
  Set CaseId = RequestedCase
  Clear Samples
  Reset SampleCount, ValidSampleCount, extrema and maxima
  Set bAllSamplesValid = true
  Set bEvidenceWindowComplete = false
  Set RunStartTime = GetGameTimeInSeconds
  Set LastSampleTime = RunStartTime

  TryReadSample -> append baseline sample
  Set SampleCount = 1
  If valid: Set ValidSampleCount = 1 and initialize extrema from baseline
  If invalid:
    Reject current run; Return

  Set RunState = Observing

  If CaseId != REST:
    PanelMesh -> Wake Rigid Body (Bone Name None)
    PanelMesh -> Set Physics Angular Velocity in Degrees
      New Ang Vel = HingeAxisWorld * InitialSpeedDegPerSec
      Add to Current = false
      Bone Name = None

  Set Timer by Event
    Event = ObserveSample
    Time = 0.1
    Looping = true
  Store returned TimerHandle in SampleHandle
```

Node [Set Physics Angular Velocity in Degrees](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Physics/SetPhysicsAngularVelocityinDegre-) nhận vector độ/giây. Trong fixture, nó được dùng **một lần làm điều kiện đầu đã kiểm soát**, không phải bộ điều khiển liên tục. Sau đó solver xử lý chuyển động và constraint. Bài không tuyên bố đây là cách phù hợp cho mọi tương tác gameplay.

Với REST, không đặt vận tốc để che một chuyển động nền đang có. Nếu sample nguồn đã lộ sai tư thế hoặc vận tốc bất thường, ghi lại vấn đề của fixture. Không sửa bằng lệnh “zero mỗi Tick” vì nó sẽ che lỗi mà ca REST cần tìm.

### 7.2. Recipe ObserveSample

```text
ObserveSample
  If RunState != Observing:
    Clear and Invalidate Timer by Handle
    Return

  Now = GetGameTimeInSeconds
  Elapsed = Now - RunStartTime

  If Samples.Length >= 64:
    Finish with bEvidenceWindowComplete=false
    LastError = SampleCapacity
    Return

  Verify Anchor and Hinge have not moved outside contract
  TryReadSample
  Attach CaseSerial, CaseId and Elapsed to this sample
  Append sample
  Increment SampleCount

  If sample invalid:
    Set bAllSamplesValid=false
    Set LastError=sample.Reason
    Clear and Invalidate Timer by Handle
    Set RunState=Rejected
    Print final report with INCONCLUSIVE evidence
    Return

  Increment ValidSampleCount
  MinAngleDeg = Min(MinAngleDeg, sample.SignedAngleDeg)
  MaxAngleDeg = Max(MaxAngleDeg, sample.SignedAngleDeg)
  MaxEdgeErrorCm = Max(MaxEdgeErrorCm, sample.EdgeErrorCm)
  MaxAxisTiltDeg = Max(MaxAxisTiltDeg, sample.AxisTiltDeg)
  LastSampleTime = Now

  If Elapsed >= 4.0:
    bEvidenceWindowComplete = true
    Clear and Invalidate Timer by Handle
    Set RunState=Finished
    Print final report
```

Trong recipe, nhánh “Finish with bEvidenceWindowComplete=false” khi chạm SampleCapacity là một đường đóng lượt, không phải return trần. Phải đặt LastError, giữ cờ cửa sổ False, clear và invalidate SampleHandle, chuyển RunState khỏi Observing sang Rejected, rồi in report thiếu bằng chứng. Nếu không dọn timer, callback sau vẫn có thể tiếp tục gọi vào bộ mẫu đã đầy. Nhánh “Reject current run” ở StartCase cũng lưu lý do và không tạo timer khi baseline invalid; đây là lỗi ca, khác với COMMAND_REJECT của một lệnh thừa. Không bổ sung sample giả để đạt số lượng mong muốn.

Timer không bảo đảm callback đúng từng 0.100000 giây. Lưu `Elapsed` thực tế, số mẫu và khoảng cách giữa các mốc; đừng suy thời gian bằng `SampleCount*0.1`. Khi game tạm dừng, game time cũng ảnh hưởng đến kế hoạch quan sát; report phải ghi có pause hay không. Không so trực tiếp ca pause với ca không pause như hai đầu vào đồng nhất.

Nếu callback cuối tới sau mốc 4.0 một chút, vẫn ghi đúng thời điểm đó thay vì sửa thành 4.0 trong log. Tiêu chí “cửa sổ đủ” trong bài nghĩa là đã quan sát tới ít nhất bốn giây game và không có lỗi dữ liệu đã biết; không có nghĩa khoảng cách giữa các mẫu hoàn hảo.

### 7.3. EndPlay và vòng đời bằng chứng

Event EndPlay phải clear timer nếu handle còn valid. Nếu đang Observing, ghi `ABORT reason=EndPlay elapsed=...` và không tự đánh `bEvidenceWindowComplete=True`. Nếu ca đã Finished thì EndPlay không sửa report thành lỗi chỉ vì người học thoát PIE sau đó.

### 7.4. Mẫu log cần triển khai

```text
READY fixture=GalleryPlacardJoint revision=R1 engine=<actual version>
START serial=1 case=PLUS initialSpeedDegPerSec=8
SAMPLE serial=1 case=PLUS elapsed=<actual>
       angleDeg=<actual> edgeCm=<actual> axisTiltDeg=<actual>
       valid=true reason=None
FINISH serial=1 case=PLUS samples=<actual> validSamples=<actual>
       minDeg=<actual> maxDeg=<actual>
       maxEdgeCm=<actual> maxTiltDeg=<actual>
       completeWindow=<actual> error=<actual>
```

Các dấu `<actual>` là chỗ dành cho dữ liệu thật, không phải log đã chạy. Tránh viết một mẫu log với số “đẹp” rồi giữ nguyên khi bàn giao. Nếu đưa ảnh, tên ảnh cần có CaseId và Serial; ảnh không có mã ca rất dễ bị gắn nhầm vào report của lần khác.

## 8. Kế hoạch nghiệm thu: từ cấu hình đến hành vi

Đừng kiểm chỉ một ảnh ở góc cuối. Bốn lớp chứng cứ tương ứng bốn câu hỏi: đang nối đúng body không, đang giữ đúng điểm không, đang đổi hướng đúng trục không và đang giới hạn đúng phạm vi quan sát không.

### 8.1. Hồ sơ trước lượt

Ghi các mục sau trong một ghi chú kiểm thử của người triển khai:

| Mục | Dữ liệu cần ghi |
|---|---|
| Project / map | Tên bản dựng học tập và `L_GalleryPlacardJoint` |
| Engine | Phiên bản đầy đủ, không ghi mỗi “UE5” |
| Fixture revision | R1 hoặc mã sửa đổi thực tế |
| Component pair | AnchorMesh / PanelMesh, hai asset đúng |
| Transform nguồn | Actor rotation/scale, Panel/Hinge local transform |
| Audit | Ảnh/ghi chú bảng 4.3, simple collision và graph không ghi Tick |
| Ca | REST, PLUS hoặc MINUS; mỗi ca một phiên PIE mới |
| Quan sát | Log, bảng sample và ảnh nếu có |
| Tình trạng | NOT RUN trước khi thử, sau đó PASS/FAIL/INCONCLUSIVE có lý do |

Trong bản nháp bài học hiện tại, mọi hàng runtime dưới đây giữ NOT RUN. Số đo hình học mục 6.3 không được chuyển thành kết quả runtime.

### 8.2. Ma trận ca cơ sở

| ID | Ca / bước | Tiêu chí cần đối chiếu | Trạng thái ban đầu |
|---|---|---|---|
| J01 | Audit nguồn | Đúng hai body, collision đơn giản, scale 1, đúng frame và mọi drive tắt | NOT RUN |
| J02 | BeginPlay | READY, binding reference đọc lại đúng cặp | NOT RUN |
| J03 | REST 4 giây | Mẫu hợp lệ, không có chuyển động nền đáng kể, điểm mép/trục trong ngưỡng | NOT RUN |
| J04 | PLUS | Có mẫu góc > +2 độ, không có độ lệch trục/mép ngoài ngưỡng | NOT RUN |
| J05 | PLUS gần biên | Có mẫu ≥ +14 độ rồi đối chiếu các mẫu vẫn ≤ +16 độ | NOT RUN |
| J06 | MINUS | Có mẫu góc < -2 độ, không có độ lệch trục/mép ngoài ngưỡng | NOT RUN |
| J07 | MINUS gần biên | Có mẫu ≤ -14 độ rồi đối chiếu các mẫu vẫn ≥ -16 độ | NOT RUN |
| J08 | Bấm lặp lúc Observing | COMMAND_REJECT, Serial và bộ sample hiện tại không bị thay | NOT RUN |
| J09 | CaseId/tốc độ sai lúc Ready | COMMAND_REJECT, vẫn Ready, không đặt vận tốc | NOT RUN |
| J10 | Kết thúc PIE sớm | Có ABORT cho lượt dở; không gọi cửa sổ đầy đủ | NOT RUN |
| J11 | Mất hợp đồng frame trong bản sao | Ca bị từ chối/kết thúc thiếu bằng chứng, không trả góc 0 giả | NOT RUN |
| J12 | Actor yaw 90 độ trong ca riêng | Vector đo được xây từ world frame, không phụ thuộc yaw world tuyệt đối | NOT RUN |

Với J03, thêm tiêu chí fixture `MaxAbsAngle<=1 độ` cho REST, sau khi đã xác nhận tư thế nguồn. Nó không phải sai số ổn định cho mọi constraint. Nếu không đạt, kiểm đầu vào trước khi tăng dung sai. Nếu nhãn đứng yên vì Panel chưa mô phỏng, J03 có vẻ “đẹp” nhưng J01/J02 phải FAIL; không được xem đây là bằng chứng quan hệ đang hoạt động.

J05/J07 gồm **điều kiện đã tiếp cận biên** và **kết quả mẫu gần biên**. Nếu lực cản hoặc sleep khiến nhãn chỉ đi 6 độ, bạn chưa quan sát đủ để khẳng định giới hạn 15 độ được thực thi. J04/J06 có thể PASS còn J05/J07 phải INCONCLUSIVE.

### 8.3. Bản sao lỗi có kiểm soát

Để luyện tìm nguyên nhân, tạo bản sao Blueprint tên có hậu tố `_Fault`, chỉ thay một dữ kiện mỗi lần, và **không dùng nó làm nguồn J01–J10**:

- Đặt Hinge từ mép vào tâm Panel: quan sát trục vẫn đúng nhưng điểm mép không còn được giữ theo hợp đồng.
- Xoay Hinge để trục chính nằm ngang: so hướng vận tốc ban đầu với bậc tự do thực sự mở.
- Đổi binding Component 2 sang component không mong muốn: xác minh đọc lại pair phát hiện sai.
- Đặt Angular Damping cao trong ca mới: phân biệt ít chuyển động với giới hạn hình học nhỏ hơn.
- Cố tình bật một graph ghi rotation ở Tick: nhận diện hai hệ điều khiển tranh chấp trước khi nhìn hình.

Không tạo lỗi bằng cách tăng vận tốc đột ngột hoặc đẩy vật vào vùng va chạm dày đặc. Bài cần lỗi dễ diễn giải, không cần cảnh động hỗn loạn.

## 9. Lỗi thường gặp và cách sửa

Các nguyên nhân trong bảng là giả thuyết cần đối chiếu với dữ kiện của đúng ca, không phải chẩn đoán đã được chạy. Sửa một lớp ở một revision mới, ghi điều thay đổi và giữ report cũ để tránh nhầm việc hình đẹp hơn với việc đã giải thích được lỗi.

| Biểu hiện | Nguyên nhân cần kiểm / hệ quả | Cách khoanh vùng và sửa |
|---|---|---|
| Nhãn đứng yên ở mọi ca | Panel chưa simulate, sleep, vận tốc chưa được đặt, trục đặt vận tốc bị khóa hoặc damping quá lớn; không đủ để gọi là constraint đúng | Đọc preflight, state, CaseId, binding và vận tốc đầu; kiểm từng điều kiện trước khi sửa limit |
| Nhãn quay quanh tâm | Hinge nằm ở pivot giữa hoặc bind khi vị trí nguồn sai; mép không được giữ | Kiểm H và điểm mép bằng transform; sửa vị trí nguồn rồi mở PIE mới |
| Nhãn nghiêng thay vì xoay ngang | Trục constraint không dọc đường đứng, hoặc một swing bị mở; đổi dáng ngoài hợp đồng | Hiển thị local axis, kiểm hướng X của Hinge và bảng angular motion |
| Tâm nhãn thay đổi vị trí nên bị báo lỗi | Đang đo tâm thay vì điểm mép; tạo false positive | Dùng Transform Location của PanelEdgeLocal, giữ kiểm tâm chỉ như dữ liệu phụ |
| Góc âm/dương đảo so với công thức | Đổi thứ tự Cross hoặc hướng A; report không còn cùng quy ước | Chạy oracle vector giả +10/-10 độ, sửa công thức hoặc ghi quy ước mới nhất quán |
| Góc khoảng 0.26 bị đọc là độ | Trộn radian/độ, làm ngưỡng sai | Ghi node Atan2/Acos đang dùng, chuyển đơn vị đúng một lần |
| Có giật hoặc lệch ở đầu ca | Tư thế nguồn, frame hoặc geometry không khớp; có thể bị sửa cưỡng bức ngay bước đầu | Bỏ tác động mở đầu, kiểm REST, simple collision, scale và frame nguồn |
| Nhãn chạm phần trang trí rồi dừng | Body ngoài fixture tương tác, không phải limit dự kiến | Tách level nền trống, kiểm collision của trang trí và Pawn; không tắt collision toàn project |
| Cài limit 15 nhưng không tới 15 | Damping, điều kiện đầu hoặc sleep làm thiếu dữ liệu biên | Ghi INCONCLUSIVE cho kiểm biên; kiểm ca riêng có dữ kiện rõ, không đổi số giữa lượt |
| Góc hiển thị đúng nhưng sai số mép cao | Frame đặt sai, biến local/world dùng lẫn hoặc geometry pivot sai | Kiểm điểm nguồn ở góc 0 và test transform giả 10 độ; sửa loại không gian trước solver |
| Bấm lần hai làm mất log đầu | StartCase clear state trước guard; ca mới ghi đè ca đang chạy | Đặt StateNotReady guard lên đầu, không sửa Serial/Samples khi reject |
| Ca lỗi lại báo góc 0 và PASS | Mẫu invalid được thay bằng số mặc định; mất phân biệt dữ liệu và lỗi | Lưu bValid/Reason, không cập nhật thống kê từ mẫu lỗi, dùng INCONCLUSIVE đúng chỗ |
| Sau reset ca sau có mốc khác | Đang teleport/rebind body trong trạng thái mô phỏng cũ | Dùng PIE mới cho mỗi ca; thiết kế reset runtime thành công việc riêng nếu thật sự cần |
| Chỉ khi bật projection mới trông ổn | Có thể đang che frame/geometry sai; hình đẹp chưa giải thích nguyên nhân | Quay lại fixture nền, kiểm cấu hình trước; không coi projection là sửa thay mọi lỗi |
| Tick vẫn gọi SetWorldRotation | Transform script tranh quyền với physics; kết quả không còn cô lập | Bỏ đường ghi transform trong bản kiểm, giữ node quan sát không sửa body |
| Report có mẫu sau EndPlay | Timer/đăng ký chưa được dọn, hoặc đang ghép log của instance khác | Clear handle, gắn Serial/instance và kiểm nguồn log trước khi kết luận |

## 10. Bài thực hành

Mỗi bài dưới đây bắt đầu từ dữ kiện riêng. Không cộng các thay đổi của bài trước sang bài sau. Viết lập luận và kết quả cần kiểm trước khi mở đáp án; khi bài chỉ cho report giả, không cần chạy engine và không được gọi câu trả lời là kết quả thực nghiệm.

### Bài 1 — Kiểm hợp đồng của một bảng nhãn

Một người cấu hình Linear X/Y/Z đều Locked, Swing1 Limited 15, Swing2 Free, Twist Locked. Họ nói: “Đã có một số 15 nên đây chính là bảng nhãn của bài.” Liệt kê hai khác biệt quan trọng và mô tả lớp dữ liệu cần kiểm trước khi sửa hướng constraint.

### Bài 2 — Góc đúng nhưng vị trí sai

Trong một ca giả, nhãn có góc +10 độ, tâm world vẫn là (20,0,100), rotation là quay +10 độ quanh Z; pivot asset ở tâm và PanelEdgeLocal=(-20,0,0). Tính vị trí điểm mép và sai số so với H=(0,0,100). Nêu vì sao một ảnh nhìn đúng góc không đủ nghiệm thu.

### Bài 3 — Dữ liệu chưa chạm biên

Một report giả có 39 mẫu hợp lệ trong 4.02 giây, MaxAngle=6.1 độ, MaxEdge=0.12 cm, MaxTilt=0.09 độ. PLUS được nhận đúng, không có lỗi audit. Phân loại J04 và J05, rồi đề xuất bước kiểm tiếp theo không thay đổi ca đã kết thúc.

### Bài 4 — State và timer

Một người gọi StartCase(PLUS,8), sau 0.7 giây lại gọi StartCase(MINUS,-8). Ở đầu event họ clear Samples, tăng Serial, rồi mới kiểm state. Hãy viết lại thứ tự guard tối thiểu và chỉ ra dữ liệu nào không được sửa khi từ chối lệnh thứ hai.

### Bài 5 — Đổi tư thế của cả Actor

Ở một ca riêng, Actor quay yaw 90 độ so với world, scale vẫn 1; hình học local, trục Hinge và Panel được dựng cùng Actor. Một graph đo góc bằng yaw world của Panel, graph còn lại dùng A/R/Q của mục 6. Graph nào có cơ sở giữ quy ước góc tương đối? Cần giữ nguyên điều kiện gì để dùng công thức AxisTiltDeg? Thiết kế thêm một bảng bàn giao ba hàng: điều kiện nguồn cần xác nhận, phép đo cần đối chiếu và cách xử lý nếu Actor bị di chuyển sau khi đã CaptureReference. Mỗi hàng phải có bằng chứng cần lưu và quyết định hợp lệ, không chỉ tên node.

<details>
<summary>Đáp án và cách tự đối chiếu bài thực hành</summary>

**Bài 1:** Cấu hình không còn một twist bị giới hạn và hai swing bị khóa. Swing2 Free mở thêm tự do, còn Twist Locked cấm chính chuyển động bài yêu cầu. Một giá trị 15 trên Swing1 không biến toàn hệ thành tương đương. Kiểm bảng mode và frame thực, nhất là hướng trục chính; sau đó mới đưa về hợp đồng fixture trong phiên mới. Không chỉ xoay Hinge để bù một bảng mode vẫn sai.

**Bài 2:** Điểm local (-20,0,0) sau rotation là khoảng (-19.6962,-3.4730,0). Cộng tâm cho EdgeWorld≈(0.3038,-3.4730,100). EdgeError≈3.4862 cm, vượt ngưỡng 0.5 của fixture. Nhãn đang quay quanh tâm cố định chứ không giữ mép ở H. Một ảnh đúng góc chỉ chứng minh hướng trong khoảnh khắc ấy, không chứng minh vị trí nối.

**Bài 3:** J04 có cơ sở PASS về hướng dương và phần mép/trục trong các mẫu, nếu các điều kiện khác được xác nhận. J05 INCONCLUSIVE vì chưa có mẫu ≥14 độ. Kiểm lại setup damping, sleep và đầu vào đã ghi; nếu cần khảo sát điều kiện khác, tạo ca/revision mới từ tư thế nguồn và giữ report cũ. Không sửa MaxAngle, không coi 6.1 là giới hạn hình học thật.

**Bài 4:** Kiểm RunState và hợp đồng input trước mọi thay đổi Serial/Samples hoặc tác động body. Khi đang Observing, in COMMAND_REJECT và return. CaseId, Serial, mốc thời gian, mảng mẫu, timer hiện tại và vận tốc không được thay. Lệnh thừa không làm RunState của ca đầu biến thành Rejected; lỗi lệnh và lỗi bộ đo là hai lớp riêng.

**Bài 5:** Graph dùng A/R/Q đo quan hệ với mốc nguồn nên có cơ sở không phụ thuộc yaw tuyệt đối. Graph yaw world đơn thuần dễ báo gần 90 độ ngay khi nhãn chưa mở. Công thức tilt yêu cầu PanelUp ban đầu song song cùng chiều HingeAxisWorld; mọi vector phải ở world cùng quy ước. Nếu asset up khác hoặc Actor bị xoay trong lúc ca chạy, cần đổi hợp đồng hoặc từ chối dữ liệu, không chỉ trừ một hằng số tùy ý.

| Hàng bàn giao | Bằng chứng cần giữ | Quyết định |
|---|---|---|
| Nguồn trước ca | Yaw Actor 90 độ, scale 1, PanelUp cùng chiều A, frame H và revision | Chấp nhận làm ca riêng khi audit đúng; không ghi đè hồ sơ ca identity |
| Đối chiếu phép đo | Mốc A/R, transform snapshot, góc tương đối cùng mép/trục, Serial và thời điểm | Kiểm điểm nguồn/góc theo quy ước tương đối; không lấy yaw world gần 90 làm góc mở |
| Actor đổi sau mốc nguồn | Transform nguồn và transform hiện tại khác ngoài ngưỡng | Đóng lượt thiếu bằng chứng, giữ lý do; mở PIE mới để khảo sát nguồn mới, không cập nhật mốc ngầm |

Lý do của ba hàng là tách tính bất biến theo tư thế ban đầu khỏi tính bất biến theo thời gian: đổi tư thế toàn fixture trước lượt không đồng nghĩa được di chuyển nó trong lúc đang đo.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao khóa ba chuyển động thẳng không đồng nghĩa tâm Panel phải đứng yên khi nhãn quay?
2. Khác biệt giữa trục world Z và trục twist của constraint là gì?
3. Vì sao binding đúng component và IsBroken=False vẫn chưa đủ chứng minh khớp đang giữ đúng mép?
4. Limited 15 độ có tự tạo chuyển động hoặc làm nhãn tự trở về không?
5. Vì sao không nên sửa frame bằng cách gọi lại SetConstrainedComponents mỗi Tick?
6. Một timer 0.1 giây đã đủ để khẳng định không vượt biên ở mọi thời điểm chưa?
7. Khi vector chiếu để tính góc gần 0, tại sao không trả góc 0 như giá trị dự phòng?
8. Disable Collision của constraint khác tắt collision toàn bộ Panel như thế nào?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

**1.** Khóa tịnh tiến áp dụng quan hệ tại frame khớp. Tâm body cách khớp một đoạn nên đi thành cung khi body đổi hướng; điểm mép mới là đại lượng cần gần như cố định trong fixture.

**2.** World Z là một hướng toàn cảnh, còn twist theo trục chính của frame constraint. Chúng chỉ trùng nếu ta chủ ý dựng như vậy. Xoay constraint hoặc thay hướng Actor có thể làm quan hệ khác đi; phải đọc vector thực.

**3.** Binding kiểm danh tính đầu nối; IsBroken nói một trạng thái của constraint. Cả hai không thay cho kiểm frame nguồn, body simulation, điểm mép và chuyển động quan sát được. Cần chuỗi chứng cứ, không một bool duy nhất.

**4.** Không. Nó là giới hạn, không phải lệnh tạo vận tốc hay cơ chế hồi vị. Trong fixture không trọng lực/drive, đứng yên hoặc dừng ở một góc nhỏ đều có thể hợp lý tùy điều kiện đầu.

**5.** Node cập nhật frame từ tư thế hiện tại. Bind lại liên tục có thể làm mốc mà người học tưởng cố định bị thay đổi, đồng thời phá khả năng giải thích ca. Đặt nguồn đúng, bind một lần rồi quan sát.

**6.** Chưa. Ta mới có bằng chứng tại các mẫu. Khoảng giữa hai mẫu có thể chứa diễn biến không được ghi; phải nêu rõ phạm vi kết luận và dùng kế hoạch đo khác nếu cần chứng minh mạnh hơn.

**7.** Góc 0 là một quan sát có ý nghĩa, còn vector suy biến khiến phép tính không xác định theo hợp đồng. Gộp chúng tạo PASS giả. Trả bValid=False và lý do để hệ thống giữ đúng mức độ chắc chắn.

**8.** Lựa chọn trên constraint chỉ áp dụng cặp component nối. Panel vẫn có thể va chạm phần khác của scene. Tắt physics collision của Panel thay đổi khả năng tham gia tương tác và không phải cách tương đương để dựng fixture.

</details>

## 12. Checklist nghiệm thu / rà soát

- [ ] H1, mục tiêu và sản phẩm đều nói đúng một khớp giới hạn chuyển động trong cảnh ảo.
- [ ] Hai component được nối là AnchorMesh và PanelMesh, không nhầm Actor hoặc body khác.
- [ ] Panel có simple collision và đang mô phỏng; Anchor không mô phỏng.
- [ ] Actor/component scale 1; pivot asset và PanelEdgeLocal thống nhất.
- [ ] H nằm ở mép, trục chính dọc đường đứng; không suy trục từ camera.
- [ ] Ba linear Locked, hai swing Locked, twist Limited 15 độ.
- [ ] Không còn drive, breakability, plasticity hoặc projection ngoài hợp đồng nền.
- [ ] Graph không ghi transform, bind lại hoặc đặt vận tốc liên tục trong Tick.
- [ ] Một ca chỉ được nhận ở Ready; lệnh bị reject không phá bằng chứng cũ.
- [ ] Snapshot đo góc, điểm mép và tilt cùng quy ước không gian/đơn vị.
- [ ] Mẫu invalid có lý do và không được thay bằng góc 0.
- [ ] Kết luận tách giữ mép, hướng chuyển động và tiếp cận biên.
- [ ] Timer dọn ở Finished, Rejected và EndPlay; ca dở không được gọi đầy đủ.
- [ ] Report có engine, map, revision, CaseId/Serial và thời điểm thật.
- [ ] Mọi hàng chưa chạy vẫn NOT RUN; ví dụ toán học không được ghi thành log runtime.
- [ ] Nhánh SampleCapacity clear timer, đóng lượt không đầy đủ và không ghi đè mẫu cũ.

**Kết luận:** Một constraint tốt bắt đầu từ hợp đồng chuyển động rõ ràng và hai frame đúng, không từ hình ảnh trông giống khớp. Với GalleryPlacardJoint, phép đo điểm mép, góc tương đối và trục giúp phân biệt lỗi hình học, lỗi binding và dữ liệu chưa đủ. Chỉ mở rộng thêm điều khiển hoặc nhiều body sau khi baseline có bằng chứng, và giữ nguyên giới hạn của kết luận đã đo.

## 13. Tài liệu tham khảo

Các trang API 5.5 dưới đây dùng để đối chiếu tên và ý nghĩa; hướng dẫn Blueprint 5.6 bổ sung hình thao tác. Ghi phiên bản project thật khi triển khai, vì cách nhóm thuộc tính và tên hiển thị có thể thay đổi. Không lấy ví dụ nguồn làm bằng chứng fixture đã chạy.

- [Physics Constraint Component User Guide, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-constraint-component-user-guide-in-unreal-engine?application_version=5.6): hình dung việc thêm component, đặt vị trí/hướng khớp và chỉ định đầu nối trong Blueprint.
- [Physics Constraint Reference, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/physics-constraint-reference-in-unreal-engine?application_version=5.5): tra các nhóm mode, giới hạn và lựa chọn nâng cao của constraint.
- [UPhysicsConstraintComponent, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/PhysicsEngine/UPhysicsConstraintComponent?application_version=5.5): tra GetConstrainedComponents, IsBroken và các hàm đặt cấu hình; không suy trạng thái vật lý từ một getter duy nhất.
- [SetConstrainedComponents, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/PhysicsEngine/UPhysicsConstraintComponent/SetConstrainedCo-?application_version=5.5): đối chiếu kiểu component/bone input và việc cập nhật frame theo tư thế hiện tại.
- [FTwistConstraint, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/PhysicsEngine/FTwistConstraint?application_version=5.5): đối chiếu twist là quay quanh trục X và giới hạn đối xứng theo độ.
- [Set Physics Angular Velocity in Degrees](https://dev.epicgames.com/documentation/unreal-engine/BlueprintAPI/Physics/SetPhysicsAngularVelocityinDegre-): kiểm đơn vị độ/giây và Add to Current của tác động mở đầu một lần.
