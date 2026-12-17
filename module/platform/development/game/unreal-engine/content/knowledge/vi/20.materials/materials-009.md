# Tạo vật liệu phản hồi trạng thái cho công tắc, lối đi và vật phẩm

Trong trò chơi làm bằng Unreal Engine, người chơi cần nhận biết ngay một công tắc đã bật hay chưa, lối đi có an toàn không và vật phẩm còn có thể nhặt hay đã bị vô hiệu hóa. Chỉ thay đổi logic mà không cập nhật hình ảnh khiến người chơi phải đoán trạng thái. **Vật liệu phản hồi trạng thái** giải quyết vấn đề này bằng cách biến dữ liệu gameplay thành tín hiệu thị giác nhất quán: màu, độ sáng phát quang, vùng nhấn và chuyển động nhịp nhàng.

Bài học thuộc chương **Vật liệu** của lộ trình **GAME_UNREAL_ENGINE**: phát triển và phát hành trò chơi với Unreal Engine bằng Blueprint và C++, tổ chức Actor, Component và Gameplay Framework, xây dựng màn chơi, hiệu ứng Niagara và hoạt ảnh, kiểm thử, đo hiệu năng và đóng gói cho nền tảng đích. Trọng tâm ở đây là **Material, Material Instance và cách Actor cập nhật tham số vật liệu khi gameplay đổi trạng thái**. Ví dụ thực hiện được trong Unreal Engine 5.x bằng Blueprint; phần cuối có mẫu C++ tương đương.

## 1. Mục tiêu và tình huống thực hành

Sau bài này, bạn có thể:

1. Phân biệt trạng thái gameplay với cách hiển thị bằng Material.
2. Thiết kế một **Material gốc** có các tham số màu, độ phát quang và trạng thái.
3. Tạo **Material Instance** để tinh chỉnh giao diện, rồi tạo **Dynamic Material Instance** để đổi tham số lúc chạy.
4. Kết nối công tắc, lối đi và vật phẩm với dữ liệu gameplay mà không làm lệch logic tương tác, va chạm hoặc thu thập vật phẩm.
5. Kiểm tra hiệu ứng ở môi trường sáng/tối, nhiều Actor cùng loại, khi đóng gói và khi chơi mạng.

**Tình huống xuyên suốt:** Trong một phòng giải đố có công tắc cấp nguồn, một dải sàn dẫn đến cửa và một vật phẩm năng lượng. Công tắc phát ánh sáng xanh khi bật, cam khi bị khóa. Dải sàn xanh khi đi được, cam khi nguy hiểm. Vật phẩm sáng nhẹ và dao động khi sẵn sàng nhặt; sau khi được nhặt, gameplay vô hiệu hóa tương tác và hiệu ứng hình ảnh được xử lý phù hợp.

Quy ước tín hiệu:

| Trạng thái | Ý nghĩa | Phản hồi đề xuất | Điều kiện gameplay |
| --- | --- | --- | --- |
| Không hoạt động | Chưa bật hoặc chưa sẵn sàng | Màu trung tính, emissive rất thấp | Công tắc tắt; đường chưa mở |
| Hoạt động | Đang bật hoặc sử dụng được | Xanh lục lam, emissive rõ; có thể nhấp nháy nhẹ | Công tắc bật; đường mở; vật phẩm nhặt được |
| Bị chặn / nguy hiểm | Bị khóa, chưa đủ điều kiện hoặc không an toàn | Cam, thêm biểu tượng/vân cảnh báo | Công tắc bị khóa; đường có rủi ro; vật phẩm không cho nhặt |

Màu sắc chỉ là một kênh thông tin: kết hợp thêm biểu tượng khóa, hình dạng, hoa văn, chữ hoặc âm thanh để người chơi khó phân biệt màu vẫn hiểu trạng thái. Tránh nhấp nháy nhanh và ánh sáng quá mạnh.

## 2. Hiểu đúng ba lớp: Gameplay, Material và Instance

**Gameplay là nguồn sự thật.** Boolean hay enum trên Actor quyết định công tắc có bật, va chạm có mở, vật phẩm có nhặt được. Material chỉ **biểu diễn** những trạng thái đó; đổi màu Material không tự mở cửa, đổi Collision hay xác nhận vật phẩm được thu thập.

**Material gốc** chứa mạng node tính Base Color, Roughness, Metallic, Emissive Color… từ texture và các tham số. **Material Instance (MI)** kế thừa Material gốc để thiết lập các giá trị mặc định theo loại đối tượng, chẳng hạn MI_Switch, MI_Path, MI_Pickup. **Dynamic Material Instance (MID)** là instance được tạo hoặc lấy ở thời điểm chạy để Blueprint/C++ đổi các tham số cho **một đối tượng cụ thể**.

~~~text
Trạng thái gameplay (bIsOn, bIsBlocked, bCanCollect)
                 |
                 v
       Hàm RefreshVisualState() của Actor
                 |
          Set Scalar/Vector Parameter
                 |
                 v
    Dynamic Material Instance riêng cho Actor
                 |
                 v
  Base Color + Emissive + hoa văn / nhịp sáng
~~~

Phân biệt các cách cấu hình:

| Cơ chế | Công dụng | Khi nào chọn |
| --- | --- | --- |
| Material gốc | Định nghĩa công thức tạo bề mặt và hiệu ứng | Tạo chung một lần rồi tái sử dụng |
| Material Instance (MI) | Giá trị mặc định cho một kiểu công tắc, đường hoặc vật phẩm | Tinh chỉnh trong editor, không cần logic chạy |
| Dynamic Material Instance (MID) | Tham số riêng cho từng Actor lúc gameplay thay đổi | Một công tắc bật trong khi công tắc khác tắt |
| Material Parameter Collection (MPC) | Giá trị chia sẻ cho nhiều Material | Cả màn chơi cùng bị mất điện, đổi thời gian/nguy cơ toàn cục |

Không dùng MPC để điều khiển riêng từng công tắc: khi đổi một tham số chung, mọi Material đọc tham số ấy sẽ cùng phản ứng. Với nhiều instance mesh cùng loại ở quy mô lớn, **Per Instance Custom Data** của ISM/HISM là một hướng tối ưu nâng cao, cần thiết kế Material và cách truyền dữ liệu riêng.

## 3. Thiết kế Material gốc có thể tái sử dụng

### 3.1. Tạo tài nguyên

Trong Content Browser, tạo thư mục gợi ý:

~~~text
Content/GameplayFeedback/
  Materials/M_StateFeedback
  Materials/MI_Switch
  Materials/MI_Path
  Materials/MI_Pickup
  Blueprints/BP_InteractSwitch
  Blueprints/BP_PathSegment
  Blueprints/BP_EnergyPickup
~~~

Tạo Material **M_StateFeedback** rồi đặt:

- **Material Domain = Surface**; **Blend Mode = Opaque**; **Shading Model = Default Lit** cho vật thể 3D thông thường.
- **Two Sided** chỉ bật khi mesh thật sự cần hiển thị hai mặt.
- Bắt đầu với Base Color, Roughness và Emissive Color. Nếu bề mặt có texture PBR, giữ thông tin chất liệu từ texture và chỉ trộn màu tại vùng đèn báo hoặc lớp phủ.

Với vật liệu giao diện/phần tử tự phát sáng hoàn toàn, có thể dùng **Unlit**, nhưng khi đó cách xử lý ánh sáng và kênh đầu ra khác Default Lit. Ví dụ dưới đây dùng Default Lit để mặt công tắc và mặt đường vẫn phản ứng với ánh sáng môi trường.

### 3.2. Khai báo tham số

Trong Material Editor, thêm **Vector Parameter** cho màu và **Scalar Parameter** cho cường độ/điều khiển. Các tên phải được dùng nhất quán ở Material và Blueprint/C++.

| Tên tham số | Loại | Ví dụ mặc định | Vai trò |
| --- | --- | --- | --- |
| IdleColor | Vector | Xám xanh tối | Bề mặt ở trạng thái không hoạt động |
| ActiveColor | Vector | Xanh lục lam | Bề mặt đang hoạt động |
| BlockedColor | Vector | Cam | Bị khóa / nguy hiểm |
| IsActive | Scalar | 0 | Mức chuyển sang trạng thái hoạt động, khoảng 0–1 |
| IsBlocked | Scalar | 0 | Mức chuyển sang cảnh báo, khoảng 0–1 |
| IdleGlow | Scalar | 0.05 | Cường độ emissive khi không hoạt động |
| ActiveGlow | Scalar | 2.0 | Cường độ emissive khi hoạt động |
| BlockedGlow | Scalar | 1.2 | Cường độ emissive khi bị chặn |
| PulseEnabled | Scalar | 0 | Cho phép hiệu ứng nhịp sáng, khoảng 0–1 |
| PulseAmount | Scalar | 0.15 | Biên độ hiệu ứng nhịp sáng |
| PulseSpeed | Scalar | 1.0 | Tốc độ đầu vào cho hiệu ứng nhịp |

Các giá trị màu là **Linear Color**, có thể chọn bằng Color Picker; số emissive là điểm xuất phát để điều chỉnh theo exposure của cảnh, không phải một chuẩn độ sáng phù hợp mọi dự án. Tên tham số nên gọn, có nghĩa; nếu nhóm làm việc dùng tiền tố như **State_**, hãy đổi đồng bộ trong mọi nơi gọi.

Với mesh có vùng đèn hoặc hoa văn phát sáng, chuẩn bị texture mask trắng/đen: **trắng** là vùng cho phép phát quang, **đen** là vùng giữ nguyên. Có thể dùng Texture Sample riêng hoặc kênh của texture mask đóng gói sẵn. Chọn đúng UV cho loại mesh đang dùng. Trong bản thử nghiệm chưa có texture, dùng Constant **1** thay GlowMask để kiểm chứng trước, nhưng cả bề mặt sẽ phát sáng.

### 3.3. Ghép node đổi màu

Tạo hai node **LinearInterpolate (Lerp)** và hai node **Saturate**:

~~~text
IdleColor ---- A
                Lerp #1 ---------------- A
ActiveColor -- B           |              Lerp #2 ---> StateColor ---> Base Color
IsActive -> Saturate ------ Alpha         |               ^
                                         BlockedColor --- B
IsBlocked -> Saturate ----------------------------------- Alpha
~~~

Công thức tương ứng:

~~~text
active  = saturate(IsActive)
blocked = saturate(IsBlocked)
color1  = lerp(IdleColor, ActiveColor, active)
color2  = lerp(color1, BlockedColor, blocked)
~~~

Khi **IsBlocked = 1**, màu cảnh báo được ưu tiên dù **IsActive = 1**. Cách làm này cho phép dùng **IsActive** từ 0 đến 1 để chuyển màu mượt bằng Timeline, đồng thời vẫn có trạng thái khóa rõ ràng. Nếu đối tượng có texture chi tiết, trộn **StateColor** với màu texture theo một mask phù hợp; không nhất thiết nhuộm màu toàn bộ vật thể.

### 3.4. Tạo Emissive Color và nhịp sáng

Dùng Lerp theo thứ tự ưu tiên như phần màu:

~~~text
glow1    = lerp(IdleGlow, ActiveGlow, saturate(IsActive))
glow     = lerp(glow1, BlockedGlow, saturate(IsBlocked))
pulse    = (Sine(Time * PulseSpeed) + 1) * 0.5
factor   = 1 + saturate(PulseEnabled) * PulseAmount * pulse
emissive = StateColor * GlowMask * glow * factor
~~~

Lắp bằng các node **Time**, **Multiply**, **Sine**, **Add**, **Constant(0.5)**, **Lerp** và **Multiply**; nối kết quả vào **Emissive Color**. Nên clamp hoặc giới hạn **PulseAmount** ở phía gameplay nếu giá trị có thể đến từ dữ liệu ngoài thiết kế. Nếu muốn phát sáng chỉ ở phần đang hoạt động, thêm mask đèn báo hoặc tách riêng material slot cho đèn.

Một chuỗi ví dụ về output:

~~~text
IsActive --- Lerp(IdleGlow, ActiveGlow) --- Lerp(BlockedGlow) ---+
IsBlocked --------------------------------- Alpha               * ---> Emissive Color
Time -> PulseSpeed -> Sine -> Normalize -> PulseAmount -> Factor+
StateColor * GlowMask ------------------------------------------+
~~~

Biểu thức trong sơ đồ chỉ mô tả các nhánh nhân với nhau, không phải một node có ba đầu vào. Trong Material Editor, dùng các node Multiply hai đầu vào nối tiếp để nhân đủ ba giá trị.

**Emissive không đồng nghĩa có ánh sáng động chiếu sang vật xung quanh.** Nó làm bề mặt tự sáng; halo phụ thuộc Bloom, exposure và hậu xử lý. Nếu công tắc cần chiếu sáng vật thể khác, dùng thêm Point Light/Spot Light hoặc một giải pháp ánh sáng riêng phù hợp dự án, đồng bộ với trạng thái gameplay.

### 3.5. Hoàn thiện bề mặt

Đặt **Roughness** trong khoảng phù hợp với vật liệu thật (ví dụ 0.45 cho nhựa nhám, cao hơn với bê tông); **Metallic = 0** cho nhựa/gốm/bê tông, tăng với vùng kim loại thật. Các con số là điểm xuất phát để xem thử, không phải hằng số phải áp cho mọi mesh. Hãy lưu Material và kiểm tra kết quả trên mesh thực trong level, vì preview sphere không có UV, kích thước và ánh sáng giống công tắc hoặc đường đi.

Tạo ba Material Instance có Parent là **M_StateFeedback**. Gợi ý:

- **MI_Switch:** IdleGlow thấp, ActiveGlow rõ, PulseEnabled thường bằng 0 để tránh đèn công tắc luôn nhấp nháy.
- **MI_Path:** dùng GlowMask dạng vạch kẻ hoặc mũi tên, ActiveGlow vừa đủ để không lấn át bề mặt sàn.
- **MI_Pickup:** PulseEnabled bằng 1, PulseAmount nhỏ để vật phẩm thu hút chú ý; giữ một hình dáng/biểu tượng nhận diện riêng.

MI là nơi lưu phong cách mặc định. Khi gameplay chạy, MID được tạo từ material slot đang sử dụng MI tương ứng.

## 4. Kết nối Material với công tắc trong Blueprint

### 4.1. Chuẩn bị Actor

Tạo **BP_InteractSwitch** (Actor) gồm:

| Component / biến | Gợi ý | Công dụng |
| --- | --- | --- |
| SwitchBody (StaticMeshComponent) | Mesh công tắc | Hình học, va chạm |
| IndicatorMesh (StaticMeshComponent) | Đèn báo; slot 0 dùng MI_Switch | Vùng đổi màu / phát quang |
| InteractionVolume (BoxCollision) | Bao quanh vùng sử dụng | Xác định người chơi có thể tương tác |
| bIsOn (Boolean) | false | Trạng thái cấp nguồn |
| bIsLocked (Boolean) | false | Điều kiện khóa tương tác |
| MID_Indicator (MaterialInstanceDynamic reference) | Chưa gán | MID riêng của công tắc |

Nếu chỉ có một mesh nhiều material slot, gán **MI_Switch** cho đúng slot đèn và nhớ **Element Index** của slot đó. Điều này quan trọng vì thay nhầm slot có thể khiến cả thân công tắc đổi màu hoặc không có gì xảy ra.

### 4.2. Tạo MID một lần

Trong **Event BeginPlay** của BP_InteractSwitch:

~~~text
Event BeginPlay
  -> IndicatorMesh: Create Dynamic Material Instance
       Element Index = 0
  -> Promote Return Value to variable MID_Indicator
  -> RefreshVisualState
~~~

**Create Dynamic Material Instance** trên Mesh Component tạo một MID và gắn nó vào element tương ứng. Giữ reference trả về ở biến; không gọi Create Dynamic Material Instance mỗi lần nhấn công tắc hoặc mỗi frame.

Trong Function **RefreshVisualState**:

~~~text
Nếu MID_Indicator không hợp lệ: Return

MID_Indicator -> Set Scalar Parameter Value
  Parameter Name = "IsActive"
  Value = (bIsOn ? 1.0 : 0.0)

MID_Indicator -> Set Scalar Parameter Value
  Parameter Name = "IsBlocked"
  Value = (bIsLocked ? 1.0 : 0.0)

MID_Indicator -> Set Scalar Parameter Value
  Parameter Name = "PulseEnabled"
  Value = 0.0
~~~

Trong Blueprint, hai giá trị có thể tạo từ **Select Float**, chọn theo Boolean, hoặc **Branch**. Đặt tên tham số đúng như Material; node Set Scalar Parameter Value gọi trên **MID_Indicator** chứ không nhầm với node cập nhật **Material Parameter Collection**.

### 4.3. Xử lý tương tác và cập nhật hình ảnh

Ví dụ logic sự kiện do hệ thống tương tác của trò chơi gọi:

~~~text
Interact(Player)
  -> Kiểm tra Player trong phạm vi và các điều kiện gameplay
  -> Branch(bIsLocked)
       True:  thông báo "Công tắc bị khóa"; không đổi bIsOn
       False: bIsOn = NOT bIsOn
              -> RefreshVisualState
              -> OnSwitchChanged(bIsOn) / điều khiển cửa, đường...
~~~

**OnSwitchChanged** có thể là Event Dispatcher để những Actor khác đăng ký nhận sự kiện. Nếu công tắc cấp nguồn cho lối đi, lối đi nhận giá trị đã được gameplay xác định. Tránh cho lối đi đọc màu xanh của công tắc để suy luận rằng nó đã mở.

Khi có hoạt ảnh gạt công tắc, có thể đồng bộ mesh transform, âm thanh và phản hồi Material trong cùng hàm đổi trạng thái hoặc tại mốc animation hợp lý. Nếu công tắc đang chuyển động, có thể sử dụng Timeline đưa **IsActive** từ 0 đến 1; trạng thái logic vẫn nên được quyết định rõ tại thời điểm tương tác thành công.

## 5. Phản hồi trạng thái cho lối đi

Lối đi cần đặc biệt rõ ràng vì tín hiệu thị giác có thể ảnh hưởng trực tiếp đến việc người chơi quyết định bước lên mặt sàn.

### 5.1. Thiết kế BP_PathSegment

Tạo Actor **BP_PathSegment**, với **PathMesh** (slot đèn/vạch dẫn đường dùng MI_Path), **BlockingVolume** nếu có rào cản, và các biến **bIsOpen**, **bIsHazardous**. Có thể dùng từng segment riêng nếu muốn hiệu ứng kích hoạt theo trình tự. Tạo **MID_Path** trong BeginPlay theo đúng mẫu của công tắc.

Quy ước:

| bIsOpen | bIsHazardous | IsActive | IsBlocked | Phản hồi |
| --- | --- | --- | --- | --- |
| false | false | 0 | 0 | Đường chưa mở, đèn tắt / trung tính |
| true | false | 1 | 0 | Đường mở, vạch dẫn xanh |
| false | true | 0 | 1 | Cảnh báo không an toàn |
| true | true | 1 | 1 | Cảnh báo ưu tiên hơn tín hiệu mở |

Hàm **SetPathState(NewIsOpen, NewIsHazardous)** cần:

1. Ghi giá trị vào biến gameplay của Actor.
2. Cập nhật **Collision/BlockingVolume** và logic di chuyển theo thiết kế level. Ví dụ, một barrier độc lập bật **Query and Physics** khi đường bị khóa và **No Collision** khi đường mở. Với sàn có thể rơi, quyết định có giữ collision hay không phải dựa trên gameplay thực tế.
3. Gọi **RefreshVisualState** cập nhật **IsBlocked**, **IsActive** trên MID.

Không dùng màu của material để điều khiển collision. Một lối đi sáng xanh nhưng collision chưa mở, hoặc cảnh báo màu cam nhưng gameplay vẫn coi là an toàn, đều gây lỗi trải nghiệm.

### 5.2. Hiệu ứng mở đường dần bằng Timeline

Để tạo hiệu ứng ánh sáng chạy dọc từng ô, cho mỗi segment nhận tín hiệu mở theo thứ tự. Khi nhận tín hiệu, chạy **Timeline** có Float Track từ 0 đến 1 trong khoảng ví dụ 0.35 giây; ở mỗi **Update**, gọi **MID_Path.SetScalarParameterValue("IsActive", TrackValue)**. Khi xong, giữ giá trị 1. Với nhiều segment, kích hoạt lệch thời điểm bằng Timer hoặc sự kiện tuần tự. Khi đóng đường, đảo chiều Timeline và đổi barrier theo đúng quy tắc an toàn đã chọn.

Đây là **chuyển tiếp thị giác**. Nếu gameplay yêu cầu người chơi chỉ được đi khi toàn bộ quá trình mở hoàn tất, chỉ thay collision tại mốc Completed; nếu cho phép đi ngay, cập nhật collision lúc bắt đầu. Sự lựa chọn phải thống nhất với animation và âm thanh.

Với đường dài gồm nhiều mảnh, hãy ưu tiên **một Material gốc dùng chung** và chỉ tạo MID cho những mảnh thật sự cần đổi giá trị độc lập. Không chạy Tick chỉ để đặt lặp lại cùng một giá trị; Timeline/Timer chỉ hoạt động trong thời gian chuyển tiếp. Nếu toàn bộ đoạn đường thay đổi cùng lúc, có thể dùng một Actor quản lý và một tham số chung trong MPC, miễn là mọi đối tượng chịu tác động đều có chủ đích.

## 6. Phản hồi trạng thái cho vật phẩm

Tạo **BP_EnergyPickup** với **PickupMesh** dùng MI_Pickup, **SphereCollision** kiểm tra người nhặt, và các biến gameplay:

- **bCanCollect**: vật phẩm đang sẵn sàng để nhặt.
- **bIsDisabled**: vật phẩm bị khóa bởi điều kiện nào đó.
- **bWasCollected**: vật phẩm đã được thu thập.

Tạo **MID_Pickup** một lần trong BeginPlay. Khi còn xuất hiện và nhặt được, đặt **IsActive = 1**, **IsBlocked = 0**, **PulseEnabled = 1**. Khi bị khóa, đặt **IsBlocked = 1**, **PulseEnabled = 0**. Khi chưa sẵn sàng nhưng không bị khóa, đặt **IsActive = 0**, **IsBlocked = 0**.

Trong sự kiện overlap/tương tác thu thập:

~~~text
OnPickupRequested(Player)
  -> Branch(bCanCollect AND NOT bIsDisabled AND NOT bWasCollected)
       False: từ chối, có thể báo lý do
       True:  cấp vật phẩm/phần thưởng theo luật gameplay
              bWasCollected = true
              bCanCollect = false
              SphereCollision -> Set Collision Enabled(No Collision)
              phát âm thanh/VFX nhận vật phẩm
              PickupMesh -> Set Visibility(false)
              hoặc chạy animation biến mất rồi ẩn / Destroy Actor
~~~

**Đừng chỉ đặt IsActive = 0 khi vật phẩm đã được nhặt** rồi để collision tiếp tục cấp phần thưởng. Luôn vô hiệu hóa khả năng nhặt trong logic gameplay trước hoặc cùng thời điểm bắt đầu hiệu ứng biến mất. Nếu vật phẩm cần respawn, giữ Actor và khôi phục trạng thái/collision tại sự kiện respawn; không Destroy Actor khi còn cần tái sử dụng.

### Vật phẩm biến mất mượt

Material Opaque không có một kênh alpha để biến mất mượt chỉ bằng cách kéo Opacity. Có ba hướng:

1. Dùng **animation scale** thu nhỏ hoặc animation mesh, sau đó ẩn đối tượng; dễ làm và không đòi hỏi đổi blend mode.
2. Tạo biến thể Material **Masked** có **Opacity Mask** điều khiển bằng **DitherTemporalAA** và Scalar Parameter cho độ hiện; có thể có hạt/nhấp nháy trong chuyển động tùy tính năng khử răng cưa của dự án.
3. Dùng Material **Translucent** nếu cần trong suốt thật, nhưng cần cân nhắc sorting, ánh sáng và chi phí render; đây không phải lựa chọn mặc định cho nhiều pickup.

Nếu chọn phương án 2 hoặc 3, thiết kế một Material gốc/biến thể hỗ trợ blend mode phù hợp từ trước. Đổi một Scalar Parameter trên MID **không** tự chuyển Material Opaque thành Translucent.

## 7. Mẫu C++ cập nhật tham số tương đương

Trong dự án dùng C++, cách làm tương đương Blueprint là tạo MID trong **BeginPlay**, lưu vào thuộc tính có quản lý tham chiếu, rồi cập nhật tham số khi trạng thái gameplay thay đổi. Ví dụ tối giản cho một Actor có Static Mesh Component tên **IndicatorMesh**:

~~~cpp
// Trong header của Actor (lược bỏ include/khai báo lớp khác).
UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Visual")
TObjectPtr<UStaticMeshComponent> IndicatorMesh;

UPROPERTY(Transient)
TObjectPtr<UMaterialInstanceDynamic> IndicatorMID;

UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "State")
bool bIsActive = false;

UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "State")
bool bIsBlocked = false;

void RefreshVisualState();
~~~

~~~cpp
// Trong .cpp: include "Components/StaticMeshComponent.h"
// và "Materials/MaterialInstanceDynamic.h".

void AStatusFeedbackActor::BeginPlay()
{
    Super::BeginPlay();

    if (IndicatorMesh)
    {
        // Slot 0 phải đang dùng một Material/MI chứa các tham số bên dưới.
        IndicatorMID = IndicatorMesh->CreateDynamicMaterialInstance(0);
    }

    RefreshVisualState();
}

void AStatusFeedbackActor::RefreshVisualState()
{
    if (!IndicatorMID)
    {
        return;
    }

    IndicatorMID->SetScalarParameterValue(
        TEXT("IsActive"), bIsActive ? 1.0f : 0.0f);

    IndicatorMID->SetScalarParameterValue(
        TEXT("IsBlocked"), bIsBlocked ? 1.0f : 0.0f);
}
~~~

Đoạn trên giả định lớp **AStatusFeedbackActor** đã được khai báo kế thừa **AActor**, có constructor tạo/gán **IndicatorMesh**, các header cần thiết đã được include, và mesh đã được gán Material Instance đúng slot. Nó minh họa vòng đời MID; muốn dùng trong dự án cần bổ sung mã lớp, thiết lập component và xử lý logic tương tác. Nếu dùng C++ đặt biến trạng thái là replicated hoặc quản lý từ server, hãy cập nhật hiển thị sau khi trạng thái được xác nhận.

## 8. Tình huống chơi mạng và nhiều Actor

Material Parameter trên MID là **dữ liệu hiển thị cục bộ**, bản thân lời gọi **SetScalarParameterValue** không tự đồng bộ qua mạng. Với trò chơi nhiều người:

1. Server xác thực hành động bật công tắc, mở đường hoặc nhặt vật phẩm.
2. Server thay đổi trạng thái gameplay có cơ chế replication thích hợp, chẳng hạn thuộc tính **ReplicatedUsing** và hàm **OnRep**.
3. Mỗi client gọi **RefreshVisualState** trên MID của mình khi nhận trạng thái mới; server cũng cập nhật hình ảnh cục bộ nếu cần vì **OnRep** không phải cách để thay thế cập nhật trực tiếp trên server.
4. Khi người chơi vào muộn, trạng thái hiện tại của Actor phải được áp dụng sau khi MID sẵn sàng. Gọi Refresh trong BeginPlay và trong OnRep với kiểm tra MID hợp lệ; nếu thứ tự khởi tạo khác dự kiến, làm mới sau khi cả state và MID đã sẵn sàng.

Với vật phẩm được nhặt, quyền cấp thưởng/đổi inventory phải nằm ở logic gameplay có thẩm quyền; hiệu ứng biến mất ở client chỉ phản ánh kết quả đó. Không dùng hiệu ứng đổi màu trên máy client làm bằng chứng vật phẩm đã được thu thập.

Nếu nhiều công tắc dùng chung **MI_Switch**, mỗi Actor cần MID riêng để công tắc A bật không làm công tắc B đổi màu. Mỗi Actor tạo MID từ material slot của chính nó, sau đó cập nhật đúng biến tham chiếu. Không ghi giá trị riêng từng công tắc vào MPC toàn cục.

## 9. Hiệu năng, khả năng đọc và tổ chức nội dung

Vật liệu trạng thái đơn giản thường rẻ hơn việc tạo nhiều Material gốc riêng biệt cho từng trạng thái. Tuy nhiên chi phí vẫn tăng nếu có hàng trăm vật thể sử dụng hiệu ứng phức tạp, texture mask kích thước lớn, translucency hoặc update tham số liên tục.

Các nguyên tắc thực hành:

- **Dùng chung Material gốc**, tạo MI để cấu hình mặc định theo nhóm, MID riêng khi cần thay đổi độc lập.
- **Tạo MID một lần** trong BeginPlay hoặc thời điểm khởi tạo hợp lý, lưu biến reference; tránh tạo liên tục mỗi tương tác hoặc Tick.
- **Chỉ cập nhật khi state thay đổi**; dùng Timeline cho chuyển tiếp ngắn, Event Dispatcher khi một Actor cần báo Actor khác.
- **Ưu tiên Opaque** cho mặt sàn và công tắc; cân nhắc Masked/Translucent chỉ khi có nhu cầu thật.
- **Giữ nhịp hiệu ứng vừa phải**; Time/Sine trong shader có thể chạy liên tục dù gameplay không update. Đặt PulseEnabled = 0 cho đối tượng không cần nhịp, và kiểm tra tổng chi phí khi lặp lại nhiều lần.
- **Phân biệt thông tin bằng hình dạng/vân và âm thanh** cùng với màu. Vạch đường phải nhìn rõ dưới độ sáng ban ngày, trong bóng tối, khi camera ở xa.
- **Material không thay thế collision, navigation hay UX thông báo**. Actor cần công bố trạng thái tương tác rõ ràng qua hệ thống gameplay/UI.

**Static Switch Parameter** hữu ích để bật/tắt nhánh shader ở cấp Material Instance khi xây dựng biến thể cố định; nhưng nó tạo permutation shader và không phù hợp để thay đổi trạng thái theo tương tác liên tục lúc chạy. Hãy dùng **Scalar/Vector Parameter** qua MID cho công tắc bật/tắt trong gameplay.

Khi cần đo hiệu năng, so sánh level trước/sau khi thêm hiệu ứng bằng công cụ profiling của Unreal như **Stat GPU**, **GPU Visualizer** hoặc **Unreal Insights** tùy nền tảng. Đo trên phần cứng đích và build phù hợp; không kết luận shader “nhẹ” chỉ vì editor chạy mượt.

## 10. Bài thực hành: một công tắc điều khiển đường và vật phẩm

**Yêu cầu:** Tạo một phòng nhỏ gồm một công tắc, ba ô lối đi và một vật phẩm ở cuối đường. Công tắc ban đầu tắt; ba ô đường chưa mở. Khi tương tác hợp lệ với công tắc, đường chuyển dần sang màu hoạt động theo thứ tự. Vật phẩm chỉ có thể nhặt khi đường đã mở. Thêm một tình huống công tắc bị khóa và bảo đảm tín hiệu cảnh báo được ưu tiên.

**Trình tự thực hiện:**

1. Tạo **M_StateFeedback**, các tham số trong bảng và kết nối Base Color/Emissive Color. Kiểm tra trực tiếp IsActive 0→1, IsBlocked 0→1 trong MI.
2. Tạo MI_Switch, MI_Path, MI_Pickup; gán chúng vào những mesh/slot tương ứng.
3. Tạo BP_InteractSwitch, tạo MID ở BeginPlay, viết RefreshVisualState và sự kiện Interact.
4. Tạo ba BP_PathSegment; mỗi segment có MID riêng, trạng thái mở/khóa và Timeline chuyển tiếp.
5. Tạo BP_EnergyPickup; chỉ bật điều kiện nhặt khi nhận sự kiện đường đã mở. Khi nhặt thành công, vô hiệu hóa collision và cho biến mất.
6. Nối sự kiện công tắc tới bộ điều phối đường/vật phẩm; kiểm tra chiều tắt→bật, bật→tắt và khóa. Làm rõ nếu đường có người đứng trên đó thì gameplay xử lý đóng đường ra sao.
7. Chạy **Play In Editor (PIE)**, kiểm tra hình ảnh và collision thực tế, rồi thử nhiều Actor cùng dùng MI để phát hiện lỗi tham chiếu MID.

**Tiêu chí tự nghiệm thu:**

| Tình huống thử | Kết quả cần quan sát |
| --- | --- |
| Vào màn chơi, không tương tác | Công tắc tắt, đường trung tính, vật phẩm chưa được nhặt nếu luật chưa cho phép |
| Bật công tắc hợp lệ | Công tắc xanh, từng ô đường đổi màu đúng thứ tự, collision/luật đi lại khớp |
| Công tắc đang khóa | Công tắc hiện cảnh báo cam; người chơi không thể kích hoạt đường |
| Đường có trạng thái nguy hiểm | Màu/cảnh báo ưu tiên; collision và luật sát thương/an toàn khớp |
| Nhặt vật phẩm một lần | Inventory/phần thưởng cập nhật một lần; collision nhặt bị vô hiệu hóa, vật phẩm biến mất |
| Nhấn tương tác liên tục | Không tạo MID mới liên tục, trạng thái cuối đúng, không tích lũy lỗi |
| Hai công tắc dùng chung MI | Đổi trạng thái công tắc A không tự đổi công tắc B |
| Đổi điều kiện sáng/tối và khoảng cách | Vạch/màu/trạng thái vẫn nhận biết được, không quá chói |

Nếu dự án có multiplayer, bổ sung thử nghiệm một máy chủ và ít nhất một client: bật công tắc, vào muộn, nhặt vật phẩm và kiểm tra tất cả người chơi thấy kết quả nhất quán.

## 11. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có khả năng | Cách kiểm tra / sửa |
| --- | --- | --- |
| Gọi Set Scalar nhưng bề mặt không đổi | Sai tên Parameter; material slot không dùng đúng Material; MID null | So khớp tên chữ; mở mesh kiểm tra Element Index; in trạng thái hợp lệ của MID |
| Toàn bộ công tắc đổi màu cùng lúc | Dùng MPC chung hoặc cập nhật nhầm tài nguyên dùng chung | Tạo/cập nhật MID riêng từ Mesh Component mỗi Actor |
| Vật thể chói trắng | Emissive quá lớn, mask phủ toàn vật thể, exposure/Bloom của cảnh | Giảm ActiveGlow, dùng GlowMask, xem ở ánh sáng thực |
| Vật phẩm vẫn nhặt được sau khi biến mất | Chỉ tắt hình ảnh nhưng giữ collision hoặc cờ gameplay | Vô hiệu hóa tương tác/collision trong luồng xác nhận nhặt |
| Đường hiện “mở” nhưng vẫn bị chặn | Material đổi trước hoặc không đồng bộ với logic collision | Đưa cập nhật collision và visual về cùng hàm đổi trạng thái |
| IsActive không có hiệu ứng | Chưa nối Scalar vào Alpha của Lerp; clamp hoặc ưu tiên IsBlocked đang bằng 1 | Xem preview bằng giá trị 0/1 và kiểm tra thứ tự hai Lerp |
| Hiệu ứng fade không xuất hiện | Material Opaque, Opacity chưa được hỗ trợ | Dùng animation transform hoặc Material biến thể Masked/Translucent |
| Client nhìn khác server | Tham số MID không replicate; state chưa được đồng bộ | Replicate state gameplay; RefreshVisualState ở client khi nhận state |
| Hiệu ứng nhấp nháy khó chịu | PulseAmount/Speed quá lớn hoặc nhiều vật thể đồng pha | Giảm cường độ/tốc độ, chỉ giữ nhịp ở đối tượng quan trọng |

## 12. Câu hỏi tự kiểm tra

1. Vì sao không nên dùng màu của Material làm điều kiện quyết định lối đi có va chạm?
2. Khi hai công tắc cùng dùng MI_Switch nhưng có trạng thái khác nhau, bạn cần cơ chế nào?
3. Trong mạng node hai Lerp, tại sao **IsBlocked** được áp dụng sau **IsActive**?
4. Khác biệt giữa **Emissive Color** và nguồn sáng thật chiếu lên môi trường là gì?
5. Tại sao **SetScalarParameterValue** trên MID không đủ để đồng bộ trạng thái một vật phẩm trong multiplayer?
6. Nếu phải tạo 200 đoạn sàn, bạn sẽ giảm số lần tạo MID/cập nhật mỗi frame như thế nào?

**Gợi ý tự đối chiếu:** (1) Collision thuộc logic gameplay, material chỉ hiển thị; (2) MID riêng theo Actor; (3) để trạng thái cảnh báo có quyền ưu tiên; (4) emissive làm bề mặt sáng nhưng không bảo đảm chiếu sáng môi trường; (5) MID không replicate, cần đồng bộ state có thẩm quyền; (6) dùng chung parent/MI, chỉ tạo MID cho phần cần điều khiển độc lập, cập nhật theo sự kiện hoặc dùng kỹ thuật instancing nếu số lượng lớn.

## 13. Kết luận

Một hệ thống vật liệu phản hồi trạng thái tốt bắt đầu từ **state gameplay đáng tin cậy**, chuyển state thành tham số của **MID** và hiển thị bằng màu, vân, emissive hoặc chuyển động có chủ đích. Công tắc cần phản hồi thao tác, lối đi cần khớp luật di chuyển, còn vật phẩm cần khớp quyền thu thập. Khi ba loại Actor cùng dùng một cấu trúc Material thống nhất nhưng có MID và logic độc lập, dự án dễ điều chỉnh thẩm mỹ, kiểm thử và mở rộng sang các màn chơi khác.
