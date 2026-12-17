# Sử dụng joint, effector và ràng buộc chuyển động trong Unity 2D

Một game đi cảnh có thể cần cánh cửa đung đưa quanh bản lề, cây cầu ghép từ nhiều tấm ván, dây treo vật nặng, băng chuyền đẩy thùng hàng và nền một chiều cho phép nhân vật nhảy xuyên từ dưới lên. Nếu cố điều khiển mọi thứ bằng cách gán `Transform.position` hoặc `Transform.rotation`, bạn dễ làm đối tượng xuyên collider, rung giật hoặc không phản ứng đúng khi va chạm.

**Unity Physics 2D** giải quyết các bài toán này bằng ba nhóm công cụ: **Rigidbody2D** chịu trách nhiệm mô phỏng chuyển động; **Joint2D** đặt quan hệ ràng buộc giữa các body hoặc với một điểm cố định; **Effector2D** thay đổi phản ứng vật lý tại vùng có collider. Ngoài ra, **RigidbodyConstraints2D** khóa bớt bậc tự do khi thiết kế yêu cầu.

Bài thuộc chương **Vật lý 2D** của module **GAME_UNITY**, hướng đến việc phát triển và phát hành game Unity bằng scene, GameObject/prefab, C# và MonoBehaviour, kết hợp vật lý, hình ảnh, âm thanh và đo hiệu năng trên thiết bị đích. Các ví dụ sử dụng **Rigidbody2D, Collider2D, Joint2D và Physics2D**, không trộn với hệ vật lý 3D.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ràng buộc chuyển động của Rigidbody2D** với **joint kết nối các vật thể** và **effector tác động lên collider**.
2. Chọn `HingeJoint2D`, `DistanceJoint2D`, `SpringJoint2D`, `SliderJoint2D` hoặc loại joint phù hợp với thiết kế.
3. Thiết lập `anchor`, `connectedAnchor`, `connectedBody`, motor, limit và các thông số đứt joint.
4. Sử dụng `PlatformEffector2D`, `SurfaceEffector2D`, `AreaEffector2D` và `PointEffector2D` theo vai trò gameplay.
5. Dùng `RigidbodyConstraints2D` đúng mục đích, tránh khóa một trục mà joint cần di chuyển.
6. Viết các script C# tối giản để điều khiển bản lề và băng chuyền; tổ chức prefab có nhiều Rigidbody2D.
7. Chẩn đoán rung, sai trục, trigger không hoạt động, joint đứt ngoài ý muốn và chi phí Physics2D.

## 2. Mô hình: body, collider, joint và effector

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `Rigidbody2D` | Body tham gia mô phỏng: vận tốc, khối lượng, lực, trọng lực, quay quanh Z | Một cánh cửa động |
| `Collider2D` | Hình dạng dùng để nhận biết tiếp xúc/va chạm | `BoxCollider2D` của cánh cửa |
| `Joint2D` | Ràng buộc chuyển động của một Rigidbody2D với body khác hoặc điểm cố định | `HingeJoint2D` ở bản lề |
| `Effector2D` | Tạo hành vi vật lý đặc biệt qua vùng Collider2D | Nền một chiều, băng chuyền |
| `RigidbodyConstraints2D` | Khóa dịch chuyển X/Y hoặc khóa quay của một body | Thùng hàng chỉ trượt ngang |

~~~mermaid
flowchart TD
    A[Rigidbody2D: mô phỏng body] --> B{Thiết kế cần gì?}
    B --> C[Khóa trục riêng lẻ: Constraints]
    B --> D[Liên kết với body hoặc điểm: Joint2D]
    B --> E[Hành vi vùng tiếp xúc: Effector2D + Collider2D]
    C --> F[Physics2D solver và bước Fixed Timestep]
    D --> F
    E --> F
    F --> G[Chuyển động và callback tiếp xúc]
~~~

**Joint không phải “ghim cứng Transform”.** Nó là một ràng buộc do bộ giải vật lý xử lý theo từng bước mô phỏng; khi chịu lực lớn hoặc cấu hình không hợp lý, hệ có thể rung, lệch nhẹ hoặc đứt nếu đã đặt ngưỡng. **Effector không phải joint**: một băng chuyền đẩy vật đang chạm bề mặt nhưng không nối lâu dài vật đó vào băng chuyền.

## 3. Điều kiện nền trước khi cấu hình ràng buộc

Ví dụ một vật động có thể chịu trọng lực:

~~~text
Crate
├── Transform
├── SpriteRenderer
├── Rigidbody2D    (Body Type: Dynamic)
└── BoxCollider2D  (Is Trigger: false)
~~~

### Chọn Body Type

- **Dynamic:** chịu trọng lực, lực, va chạm và các ràng buộc động; thường phù hợp cho vật thể được joint điều khiển.
- **Kinematic:** chuyển động theo điều khiển của game; cách nó tham gia contact/joint phụ thuộc cấu hình body và cơ chế physics hiện dùng. Phù hợp cho một số nền di động được điều khiển có chủ đích.
- **Static:** dùng cho nền/tường không tự chuyển động trong mô phỏng; không cần Rigidbody2D động chỉ để tạo mặt sàn.

Đối tượng có joint thường cần **Rigidbody2D gắn trên chính GameObject của joint**. Collider phải tồn tại khi thiết kế cần tiếp xúc; bản thân một joint không tự tạo ra hình học để các object khác va vào.

**Bước mô phỏng:** công việc vật lý thường được xử lý theo **Fixed Timestep**. Với Rigidbody2D, tránh đặt lại vị trí hoặc rotation bằng Transform trong mỗi `Update` rồi mong solver joint không phản ứng. Điều khiển body bằng lực, vận tốc, motor, joint hoặc `Rigidbody2D.MovePosition/MoveRotation` khi phù hợp; kiểm tra phiên bản Unity trước khi chọn thuộc tính vận tốc.

### Ba câu hỏi trước khi thêm joint

1. Hai vật cần **kết nối với nhau**, hay chỉ cần giới hạn một vật trên một trục?
2. Liên kết được phép xoay, trượt, giãn như lò xo hay phải giữ khoảng cách?
3. Khi va chạm với bên ngoài, cần cho phép joint chịu lực hay chỉ phát animation trực quan?

Trả lời những câu hỏi này giúp tránh lắp quá nhiều joint chỉ để đạt một chuyển động đơn giản.

## 4. RigidbodyConstraints2D: khóa bớt bậc tự do

Một Rigidbody2D có các bậc tự do chính trong mặt phẳng XY: dịch chuyển theo X, Y và xoay quanh Z. Unity cung cấp các cờ `RigidbodyConstraints2D` để khóa chúng.

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class HorizontalCrateConstraint : MonoBehaviour
{
    private Rigidbody2D body;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();

        // Chỉ cho trượt dọc X, không đi lên/xuống và không xoay.
        body.constraints =
            RigidbodyConstraints2D.FreezePositionY |
            RigidbodyConstraints2D.FreezeRotation;
    }
}
~~~

### Các cờ thường dùng

| Cờ | Tác dụng | Cần tránh khi |
| --- | --- | --- |
| `FreezePositionX` | Không cho dịch chuyển theo X do solver | Nhân vật cần di chuyển ngang |
| `FreezePositionY` | Không cho dịch chuyển theo Y do solver | Vật cần rơi dưới trọng lực |
| `FreezeRotation` | Khóa quay của Rigidbody2D | Cửa đang cần quay bằng HingeJoint2D |
| `FreezeAll` | Khóa cả dịch chuyển và quay | Vật đang cần mô phỏng chuyển động động |
| `None` | Không áp các khóa trên | Khi gameplay thực sự cần hạn chế một trục |

Việc dùng toán tử bit `|` giúp kết hợp nhiều ràng buộc. Khi thay constraints lúc chạy, hãy cân nhắc trạng thái body đang di chuyển, các joint liên quan và yêu cầu gameplay sau khi mở khóa.

**Ví dụ xung đột:** một GameObject vừa có `HingeJoint2D` để xoay quanh bản lề, vừa bị `FreezeRotation` sẽ không quay như dự định. Giải pháp không phải tăng motor torque vô hạn, mà là bỏ khóa rotation không phù hợp.

## 5. Các Joint2D thường gặp và cách chọn

| Loại joint | Ràng buộc đặc trưng | Ví dụ |
| --- | --- | --- |
| **FixedJoint2D** | Giữ hai body với nhau bằng ràng buộc có thể điều chỉnh độ cứng/độ giảm chấn tùy loại joint | Ghép hai mảnh vật thể |
| **HingeJoint2D** | Cho phép quay quanh điểm bản lề, có thể dùng motor và giới hạn góc | Cửa, bánh quay, cầu xoay |
| **DistanceJoint2D** | Duy trì khoảng cách giữa hai anchor; có tùy chọn khoảng cách tối đa ở cấu hình phù hợp | Dây treo không co giãn theo luật đơn giản |
| **SpringJoint2D** | Tạo liên kết có tính đàn hồi/giảm chấn giữa các anchor | Dây kéo, hệ treo mềm |
| **SliderJoint2D** | Cho phép trượt dọc một trục; có thể dùng motor và limit | Cửa trượt, bệ chuyển động theo ray |
| **WheelJoint2D** | Kết hợp chuyển động kiểu bánh xe và hệ treo | Xe 2D với bánh chủ động |
| **TargetJoint2D** | Kéo một body về vị trí đích bằng lực ràng buộc | Kéo vật bằng chuột, thao tác vật lý |
| **FrictionJoint2D** | Hạn chế chuyển động tương đối qua ma sát/giới hạn lực, mô-men | Phanh chuyển động tương đối |
| **RelativeJoint2D** | Duy trì offset tuyến tính và góc giữa các body | Các bộ phận cần giữ vị trí tương đối |

Tên và thuộc tính xuất hiện trong Inspector có thể khác đôi chút theo phiên bản Unity; hãy dựa vào **dạng chuyển động cần tạo** trước khi tinh chỉnh tham số.

### Joint có thực sự cần một connected body?

Nhiều joint có trường `Connected Rigidbody`. Nếu không gán, một số joint kiểu neo có thể nối body tới **điểm cố định trong thế giới** theo quy tắc của loại joint. Điều này phù hợp với cánh cửa gắn tường. Nếu muốn nối hai vật thể đều chuyển động, hãy gán đúng `Rigidbody2D` thứ hai.

Không sử dụng một Rigidbody 3D làm connected body cho Joint2D: hai hệ vật lý này là **riêng biệt**.

## 6. Anchor và Connected Anchor: đặt điểm liên kết

Giả sử cánh cửa rộng 2 đơn vị, pivot Transform ở tâm nhưng bản lề phải nằm ở mép trái. Cấu hình cơ bản:

~~~text
Wall:  [điểm bản lề]
Door:  [ mép trái |------ tâm ------| mép phải ]
                  ^
               Hinge anchor
~~~

- `anchor`: vị trí neo **trong local space của GameObject mang joint**.
- `connectedAnchor`: vị trí neo **theo không gian của connected body** nếu có; khi không có connected body, nó biểu diễn điểm neo trong thế giới theo cách loại joint xử lý.
- `connectedBody`: Rigidbody2D bên kia liên kết.
- `autoConfigureConnectedAnchor`: tùy chọn để Unity tự tính neo bên kia từ cấu hình hiện có.

Nếu cả hai anchor đặt ở tâm nhưng bạn muốn cửa quay quanh mép trái, cửa sẽ quay sai. Vì vậy **chọn vị trí anchor trước khi tăng lực motor**.

### Ví dụ sơ đồ bố trí dây treo

~~~text
Ceiling / Anchor World
          ●
          │  DistanceJoint2D hoặc SpringJoint2D
          │
        [Box]
     Rigidbody2D
     Collider2D
~~~

Với `DistanceJoint2D`, khoảng cách mục tiêu được xác định bởi `distance` (hoặc tính tự động nếu bật Auto Configure Distance). Với `SpringJoint2D`, cùng khoảng cách đó có thể có phản ứng đàn hồi thay vì giữ cứng như khoảng cách cố định. Chọn theo cảm giác chơi và yêu cầu vật lý, sau đó thử nghiệm trực tiếp.

### Thói quen debug

Mở **Scene View** và bật Gizmos để quan sát điểm neo; dùng một Sprite/LineRenderer tạm thời nếu cần. Kiểm tra anchor khi thay đổi scale, rotation và cấu trúc parent của prefab. Đối với prefab ghép nhiều body, hãy thiết lập liên kết trên các instance đúng scene; đừng để một prefab asset phụ thuộc vào body chỉ tồn tại trong scene khác.

## 7. HingeJoint2D: làm cửa quay bằng motor và giới hạn góc

### 7.1. Thiết lập trong Inspector

1. Tạo `Door` gồm SpriteRenderer, `BoxCollider2D` và `Rigidbody2D` kiểu **Dynamic**.
2. Thêm `HingeJoint2D` vào Door; đặt `Anchor` ở vị trí mép bản lề theo local space.
3. Nếu bản lề gắn với tường cố định, cấu hình connected anchor tương ứng với vị trí cố định và không gán connected body khi phù hợp. Nếu tường là một body mô phỏng, gán `Connected Rigidbody`.
4. Bật **Use Limits** và đặt giới hạn góc tương đối hợp lý, ví dụ **-90° tới 0°** cho cửa mở về một phía.
5. Bật **Use Motor** nếu muốn chủ động xoay; bắt đầu từ một motor speed và max motor torque vừa phải.
6. Đảm bảo Door **không** bị `FreezeRotation`, rồi nhấn Play để kiểm tra.

Giới hạn góc của HingeJoint2D được biểu diễn tương đối với hệ tham chiếu của joint, **không đơn giản là giá trị `transform.eulerAngles.z` tuyệt đối**. Nếu hướng đóng của prefab khác hướng ban đầu, phải kiểm tra dấu góc và phía mở trong Inspector.

### 7.2. Điều khiển motor bằng C#

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D), typeof(HingeJoint2D))]
public sealed class DoorHingeMotor2D : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speedDegrees = 90f;
    [SerializeField, Min(0f)] private float maxTorque = 100f;

    private HingeJoint2D hinge;

    private void Awake()
    {
        hinge = GetComponent<HingeJoint2D>();
    }

    public void Open()
    {
        Drive(Mathf.Abs(speedDegrees));
    }

    public void Close()
    {
        Drive(-Mathf.Abs(speedDegrees));
    }

    public void Stop()
    {
        if (hinge != null)
            hinge.useMotor = false;
    }

    private void Drive(float signedSpeed)
    {
        if (hinge == null)
            return;

        JointMotor2D motor = hinge.motor;
        motor.motorSpeed = signedSpeed;
        motor.maxMotorTorque = maxTorque;
        hinge.motor = motor;
        hinge.useMotor = true;
    }
}
~~~

**Cách dùng:** gắn script lên Door, nối nút/tương tác gọi `Open()`, `Close()`, `Stop()`. Motor speed dùng đơn vị **độ/giây**. Dấu dương/âm quyết định chiều quay theo cấu hình joint; nếu cửa quay ngược hướng bạn gọi là “mở”, đổi dấu trong hai hàm hoặc sửa orientation/anchor của prefab.

**Motor không phải animation quay chính xác theo timeline.** Khi cửa chạm limit hoặc chịu vật cản, motor có thể tiếp tục cố tạo mô-men; tốc độ thực phụ thuộc khối lượng, lực, contact và giới hạn torque. Muốn tự dừng motor tại góc mong muốn, cần quan sát trạng thái joint như `hinge.jointAngle` (theo phiên bản API) và dùng một bộ điều khiển có ngưỡng, không chỉ bật motor rồi mặc định nó tự tắt.

## 8. Spring, Distance, Slider và Wheel: chọn tham số đúng ý định

### DistanceJoint2D so với SpringJoint2D

- **Distance:** phù hợp khi muốn giữ độ dài/độ vươn theo một ràng buộc khoảng cách. Với tùy chọn kiểu khoảng cách tối đa, liên kết có thể giống dây chỉ ngăn hai điểm đi xa quá mức.
- **Spring:** có tính đàn hồi; các tham số như **Frequency** và **Damping Ratio** quyết định cách hệ dao động và triệt tiêu dao động. Damping quá thấp có thể rung lâu, quá cao có thể làm phản hồi nặng và chậm.

**Ví dụ:** vật nặng treo bằng SpringJoint2D có `Gravity Scale > 0`. Tăng damping ratio theo từng bước và ghi lại mức dao động; không coi một giá trị “chuẩn” duy nhất là phù hợp cho mọi khối lượng và tần số.

### SliderJoint2D

Slider giới hạn chuyển động tương đối theo một hướng, có thể thêm **Use Limits** để đặt biên hành trình và **Use Motor** để đẩy dọc ray. Nó phù hợp cho một cửa trượt hoặc nền di động theo cơ chế vật lý.

Hãy xác định **Angle** và các anchor trước khi đặt motor speed. Nếu thanh trượt lại xoay lệch hoặc đi theo hướng không mong muốn, kiểm tra local angle, giới hạn và connected body.

### WheelJoint2D

WheelJoint2D hỗ trợ cơ chế treo/bánh với motor. Trong mô hình xe 2D, wheel nên là **Rigidbody2D riêng** và có collider phù hợp, joint nối bánh với khung xe. Điều chỉnh suspension và motor torque cùng mass của khung/bánh; đừng ép Transform bánh chạy bằng animation đồng thời với solver nếu bánh còn phải chịu lực vật lý.

### Joint đứt khi quá tải

Nhiều loại Joint2D hỗ trợ ngưỡng đứt như `breakForce` và/hoặc `breakTorque`, tùy loại joint. Khi lực/mô-men vượt giới hạn, kết nối có thể bị phá vỡ. Chọn ngưỡng dựa trên gameplay (dây đứt khi kéo mạnh, cầu sập khi quá tải) và kiểm tra callback như `OnJointBreak2D` theo API của phiên bản Unity.

Với trò chơi cần *đứt có kiểm soát*, không nên chỉ đặt ngưỡng rất thấp và hy vọng hiện tượng luôn lặp lại giống nhau; hãy thử nhiều khối lượng, tốc độ va chạm và Fixed Timestep.

## 9. Effector2D: tác động vật lý qua Collider2D

Khác với joint, **effector** làm thay đổi cách một vùng collider gây tác động tới các body phù hợp. Một số loại thường dùng:

| Effector | Hành vi chính | Tình huống |
| --- | --- | --- |
| **PlatformEffector2D** | Nền một chiều, kiểm soát góc bề mặt và phản ứng cạnh | Nhảy xuyên từ dưới lên rồi đứng trên sàn |
| **SurfaceEffector2D** | Truyền lực/tốc độ tiếp tuyến trên bề mặt | Băng chuyền, dòng nước trên bề mặt |
| **AreaEffector2D** | Tạo lực theo hướng trong một vùng | Gió, dòng nước, vùng đẩy liên tục |
| **PointEffector2D** | Hút hoặc đẩy theo quan hệ với một điểm | Nam châm, vùng hút |
| **BuoyancyEffector2D** | Mô phỏng lực nổi và lực cản trong một vùng chất lỏng | Nước, hồ, môi trường nổi |

### Điều kiện chung để effector có tác dụng

1. GameObject có **Effector2D phù hợp**.
2. Có **Collider2D dùng cho vùng/bề mặt hiệu ứng**.
3. Collider đó bật tùy chọn **Used By Effector** (hoặc `Collider2D.usedByEffector = true` nếu cấu hình bằng code).
4. Các đối tượng nhận lực có `Rigidbody2D` và Collider2D phù hợp; layer, trạng thái active và điều kiện contact/trigger phải cho phép tương tác.
5. Thiết lập **Is Trigger** theo loại effector: vùng Area/Point/Buoyancy thường dùng trigger để tác động khi đi vào vùng; Platform/Surface thường cần bề mặt collider không phải trigger.

Chỉ thêm Effector2D mà quên nối collider qua **Used By Effector** là một nguyên nhân phổ biến khiến không có hiệu ứng.

## 10. PlatformEffector2D: nền một chiều

Đây là trường hợp dễ dùng sai nhất vì yêu cầu vừa **đi xuyên từ phía dưới**, vừa **đứng được trên bề mặt từ phía trên**.

### Cấu hình một prefab OneWayPlatform

~~~text
OneWayPlatform
├── SpriteRenderer
├── BoxCollider2D
│   ├── Is Trigger = false
│   └── Used By Effector = true
└── PlatformEffector2D
    └── Use One Way = true
~~~

Trong Inspector, kiểm tra:

- **Surface Arc:** vùng góc của bề mặt được xem là mặt tiếp xúc cho phép.
- **Rotational Offset:** xoay hướng quy ước bề mặt khi platform không nằm ngang.
- **Use One Way Grouping:** hữu ích khi cần xử lý nhiều collider theo nhóm tương tác; thử với cấu hình Player có nhiều Collider2D.
- **Layer Collision Matrix của Physics 2D:** Player và Platform phải được cho phép tương tác theo chính sách lớp vật lý.

Đặt Player có Rigidbody2D Dynamic, Collider2D và gravity phù hợp; kiểm tra lần lượt:

1. Player đứng trên platform từ phía trên: có thể được đỡ.
2. Player nhảy từ dưới qua platform: không bị chặn sai chiều.
3. Player rơi từ trên xuống: có contact với bề mặt theo cấu hình.

**Drop-through có chủ đích** (người chơi bấm xuống để rơi xuyên nền) là một tính năng bổ sung: có thể tạm bỏ qua cặp collider cụ thể bằng `Physics2D.IgnoreCollision` hoặc thiết kế lớp điều khiển riêng, rồi **khôi phục trạng thái** đúng lúc. Không tắt toàn bộ Layer Collision Matrix chỉ để một Player rơi xuyên một nền, vì sẽ ảnh hưởng mọi object có cặp layer ấy.

## 11. SurfaceEffector2D: băng chuyền đẩy vật thể

Một băng chuyền cần bề mặt có collider và khả năng truyền chuyển động khi thùng hàng tiếp xúc. Cấu hình cơ bản:

~~~text
Conveyor
├── SpriteRenderer
├── BoxCollider2D (Is Trigger = false, Used By Effector = true)
└── SurfaceEffector2D
    └── Speed = 2

Crate
├── BoxCollider2D
└── Rigidbody2D (Dynamic)
~~~

Tốc độ và hướng hiệu ứng chịu ảnh hưởng orientation của bề mặt, thuộc tính `speed` và các thiết lập effector. Băng chuyền không cần tự kéo `crate.transform.position` mỗi `Update`.

### Script thay đổi tốc độ băng chuyền

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D), typeof(SurfaceEffector2D))]
public sealed class ConveyorController2D : MonoBehaviour
{
    [SerializeField] private float forwardSpeed = 2f;

    private SurfaceEffector2D surface;

    private void Awake()
    {
        surface = GetComponent<SurfaceEffector2D>();
        GetComponent<Collider2D>().usedByEffector = true;
    }

    public void RunForward()
    {
        surface.speed = Mathf.Abs(forwardSpeed);
    }

    public void RunBackward()
    {
        surface.speed = -Mathf.Abs(forwardSpeed);
    }

    public void Pause()
    {
        surface.speed = 0f;
    }
}
~~~

Gắn script vào Conveyor, đặt một Crate có Rigidbody2D lên bề mặt, gọi ba phương thức bằng nút UI hoặc gameplay events. Nếu thùng không chuyển động, kiểm tra Collider2D **Used By Effector**, layer pair, mass, friction/material, orientation của effector và các constraints trên Crate.

**Không nhầm SurfaceEffector2D với di chuyển nền:** Surface Effector truyền chuyển động qua tiếp xúc; nó không tự thay đổi vị trí GameObject Conveyor. Nếu muốn nền di động mang nhân vật từ A đến B, cần thêm cơ chế di chuyển nền (thường là kinematic body và cách xử lý vận tốc tiếp xúc phù hợp).

## 12. Area, Point và Buoyancy: vùng lực

Đối với vùng gió hoặc lực hút, cách bố trí thường là một GameObject có Collider2D dạng **Is Trigger**, bật **Used By Effector**, rồi gắn effector phù hợp.

### AreaEffector2D

Area Effector tác động theo **hướng và độ lớn lực** trong vùng, có thể chỉnh các tham số lực và lực cản. Ví dụ vùng gió đẩy Player sang phải: dùng BoxCollider2D trigger rộng, thêm AreaEffector2D, đặt lực hướng sang phải theo góc tham chiếu của effector. Thử với một Rigidbody2D Dynamic có gravity.

### PointEffector2D

Point Effector tạo lực theo quan hệ giữa đối tượng và một điểm, phù hợp cho **nam châm hút** hoặc **vùng đẩy ra**. Các thuộc tính về độ lớn và cách suy giảm lực theo khoảng cách ảnh hưởng rõ tới trải nghiệm. Không mặc định dấu lực và phương tác dụng giống Area Effector; quan sát hướng lực thực tế khi thay đổi cấu hình.

### BuoyancyEffector2D

Buoyancy Effector mô phỏng tác động nổi/chìm của vật trong vùng chất lỏng qua các thông số mật độ, mặt chất lỏng và lực cản. Điều chỉnh theo kiểu body, mass và collider; không chỉ tăng lực nổi vô hạn khi object chìm mà chưa kiểm tra density hay vị trí vùng.

**Chọn effector thay vì viết lực thủ công khi** nhiều đối tượng đi qua cùng một vùng và có thể dùng cấu hình vật lý chung. Nếu luật game yêu cầu lực thay đổi theo team, cooldown, trạng thái hay loại vật, có thể kết hợp với code hoặc áp lực bằng `Rigidbody2D.AddForce` trong một hệ riêng.

## 13. Ràng buộc, joint, effector và object pooling

Một prefab có nhiều joint hoặc effector thường có **state vật lý** ngoài các biến C#:

- Vận tốc tịnh tiến và vận tốc góc của Rigidbody2D.
- Rotation, vị trí anchor và connected body.
- Trạng thái motor và limits đang bật/tắt.
- Cặp IgnoreCollision được thiết lập ở lượt chơi trước.
- Trạng thái joint bị đứt, body đã bị hủy hoặc đang inactive.
- Tương tác với parent/scene khi di chuyển prefab giữa các level.

### Nguyên tắc lifecycle

**Khi sinh prefab:** đảm bảo các Rigidbody2D cần nối cùng thuộc scene/vòng đời phù hợp, cấu hình joint sau khi các body đã tồn tại, rồi cho gameplay bắt đầu.

**Khi đưa về pool:** dừng hành vi điều khiển, dọn joint/target liên quan tới owner cũ, reset vận tốc và các trạng thái cần thiết, đưa GameObject vào inactive. Một joint đã bị phá vỡ thường cần được tạo/cấu hình lại theo chính sách pool; không tự coi việc `SetActive(true)` sẽ phục hồi nó.

**Khi lấy lại từ pool:** khôi phục vị trí, rotation, body state, connectedBody và cấu hình motor/effector trước khi vật trở lại mô phỏng đầy đủ. Không để joint của đối tượng mới nối nhầm với Rigidbody2D của một scene đã unload.

**Khi đổi scene:** những body hoặc joint thuộc scene bị unload thường bị hủy theo scene. Nếu giữ một Physics controller xuyên scene, kiểm tra references đến body/collider cũ trước khi áp lệnh.

## 14. Gỡ lỗi: ràng buộc không hoạt động hoặc vật lý rung

| Hiện tượng | Khả năng thường gặp | Kiểm tra |
| --- | --- | --- |
| Cửa không quay dù bật motor | Rigidbody2D bị `FreezeRotation`; motor torque quá thấp | Gỡ khóa rotation, kiểm tra body Dynamic/motor |
| Cửa quay quanh tâm | `anchor` không nằm tại bản lề | Di chuyển anchor tới mép đúng trong local space |
| Cửa quay ngược chiều | Dấu motor speed hoặc orientation prefab | Thử đổi dấu có kiểm soát và xem giới hạn góc |
| Joint giật mạnh khi Play | Anchors lệch; hai body chồng collider; khối lượng chênh lớn | Kiểm tra gizmos, collider, mass và solver |
| Dây/lò xo rung mãi | Damping thấp hoặc lực thường xuyên thay đổi | Tăng damping hợp lý, xem frequency/mass |
| Joint đứt bất ngờ | Ngưỡng break thấp, xung lực va chạm lớn | Quan sát lực/va chạm, nâng ngưỡng nếu phù hợp |
| Nền một chiều vẫn chặn từ dưới | Thiếu Used By Effector, Surface Arc không đúng | Kiểm tra PlatformEffector2D và góc bề mặt |
| Player rơi xuyên mọi phía | Sai Surface Arc/Rotational Offset hoặc layer pair | Xem orientation và Physics 2D collision matrix |
| Băng chuyền không đẩy thùng | Collider chưa Used By Effector hoặc không tiếp xúc | Kiểm tra contact, layer, Rigidbody2D và speed |
| Vùng gió không tác dụng | Collider không trigger/Used By Effector, sai force | Kiểm tra Effector2D, vùng ảnh hưởng và body |
| Body trượt lệch dù khóa trục | Khóa nhầm trục, Transform bị sửa bên ngoài | Xác định ai điều khiển body và giới hạn |
| Physics ổn trong Editor nhưng rung ở máy khác | Tải CPU/FPS, Fixed Timestep và cấu hình solver | Profile bản build và thử cấu hình mô phỏng |

### Quy trình chẩn đoán ngắn

1. Xem đúng **Rigidbody2D/Collider2D/Joint2D** hay vô tình trộn API 3D.
2. Kiểm tra body type, active state, constraints, gravity scale, collider và layer.
3. Bật Gizmos để quan sát anchor và hướng effector.
4. Tạm bỏ motor/effector để xem joint cơ bản đã ổn chưa; sau đó bật từng tính năng.
5. Kiểm tra mass ratio, va chạm ban đầu, vật bị kẹt, trạng thái ngủ (*sleep*) và việc sửa Transform ngoài solver.
6. Dùng **Physics 2D Debugger**, Unity Profiler và phép thử trong build để xác nhận, không chỉ chỉnh thông số bằng cảm giác.

Để ổn định mô phỏng, ưu tiên sửa **hình học/anchor/mass/constraints** trước khi tăng số lần lặp solver hoặc giảm Fixed Timestep. Các thay đổi ở mức engine có thể tăng chi phí CPU và ảnh hưởng toàn bộ scene.

## 15. Bài thực hành: cửa bản lề, băng chuyền và nền một chiều

**Bối cảnh:** xây một scene 2D có Player, cửa quay, thùng hàng, băng chuyền và nền một chiều. Mục tiêu là phân biệt kết nối bằng joint, chuyển động từ effector và khóa tự do bằng constraints.

### Dữ kiện

| Bộ phận | Yêu cầu |
| --- | --- |
| Player | `Rigidbody2D Dynamic`, Collider2D, gravity phù hợp |
| Door | `HingeJoint2D` ở mép trái; limit góc **-90° đến 0°**; motor speed **90 độ/giây** |
| Crate | `Rigidbody2D Dynamic`, `BoxCollider2D` |
| Conveyor | `SurfaceEffector2D` trên BoxCollider2D; speed ban đầu **2** (theo đơn vị cấu hình của effector) |
| OneWayPlatform | `PlatformEffector2D`, `Use One Way` bật |
| Extra test | Một Crate thứ hai bị `FreezePositionY \| FreezeRotation` để chỉ trượt dọc X |

Các số trên chỉ là cấu hình **bài tập**, không phải khuyến nghị cố định cho mọi game.

### Các bước

1. Tạo scene 2D và nền có collider; tạo Player và hai thùng có Rigidbody2D/Collider2D. Xác nhận chúng rơi dưới trọng lực và dừng trên nền.
2. Tạo prefab Door: pivot Transform ở giữa, gắn HingeJoint2D và đặt anchor ở mép trái. Cấu hình limits -90°/0° và motor theo yêu cầu. Gắn `DoorHingeMotor2D`; thử Open/Close và đảo chiều nếu cần.
3. Chọn một Crate, đặt constraints chỉ cho trượt X. Để Crate khác không có FreezePositionY và so sánh khi chịu lực hoặc rơi.
4. Tạo Conveyor, bật Used By Effector cho Collider2D, gắn SurfaceEffector2D và `ConveyorController2D`. Quan sát Crate được đẩy khi chạm bề mặt; thử đảo chiều và tạm dừng.
5. Tạo OneWayPlatform có BoxCollider2D non-trigger, bật Used By Effector và PlatformEffector2D với Use One Way. Thử Player đi từ dưới lên và đáp từ trên xuống.
6. Thêm một SpringJoint2D giữa một vật treo và điểm neo/connected body thích hợp. Thay đổi damping ratio và ghi lại mức rung.
7. Chủ động thử sai: bật FreezeRotation trên Door, tắt Used By Effector trên Conveyor, thay đổi anchor Door, rồi khôi phục cấu hình đúng.
8. Mở Physics 2D Debugger và Unity Profiler; thử nhiều crate hơn, quan sát frame time và số body/joint đang mô phỏng.
9. Chạy build trên thiết bị mục tiêu, thử các tương tác ở tải CPU cao và ghi nhận khác biệt với Editor.

### Bảng đối chiếu

| Phép thử | Kết quả mong đợi |
| --- | --- |
| Door có anchor mép trái | Quay quanh bản lề thay vì tâm |
| Door bật motor và limits | Quay theo chiều cấu hình, không vượt giới hạn theo solver |
| Door bị FreezeRotation | Không còn quay theo motor như dự định |
| Crate bị FreezePositionY | Không rơi theo Y như Crate không khóa |
| Conveyor speed dương/âm | Crate tiếp xúc được đẩy theo hai chiều tương ứng |
| Conveyor bỏ Used By Effector | Không còn hiệu ứng băng chuyền như cũ |
| Platform từ phía dưới | Cho đi qua theo quy tắc one-way |
| Platform từ phía trên | Đỡ Player trên bề mặt phù hợp |
| Spring thay damping | Dao động và tốc độ tắt dao động thay đổi |
| Kiểm tra build | Không lỗi tham chiếu/physics; hiệu năng trong mục tiêu |

## 16. Câu hỏi tự kiểm tra

1. Khác biệt giữa `RigidbodyConstraints2D.FreezeRotation` và `HingeJoint2D` là gì? Vì sao dùng cả hai cho một cánh cửa có thể xung đột?
2. `anchor` và `connectedAnchor` nằm trong những hệ tọa độ nào?
3. Khi nào nên dùng DistanceJoint2D, khi nào dùng SpringJoint2D?
4. Motor speed và max motor torque của HingeJoint2D ảnh hưởng tới chuyển động thế nào? Tại sao không phải cứ tăng torque là có kết quả ổn định?
5. Tại sao SurfaceEffector2D cần Collider2D được đánh dấu **Used By Effector**?
6. PlatformEffector2D với Use One Way giải quyết vấn đề gì? Nó khác collider trigger thông thường thế nào?
7. Nếu muốn nam châm hút đối tượng trong một vùng, PointEffector2D hoặc một lực được điều khiển bằng code có ưu và nhược điểm gì?
8. Một object trong pool có joint nối tới body thuộc scene cũ. Cần dọn những tham chiếu và trạng thái nào trước khi dùng lại?
9. Khi một hệ joint bị rung, bạn nên kiểm tra anchor/mass/collider trước hay tăng solver iteration trước? Vì sao?
10. Dùng những số liệu nào trong Unity Profiler để xác nhận hiệu năng của scene nhiều joint/effector trên thiết bị phát hành?

**Kết luận:** Dùng **RigidbodyConstraints2D** để khóa bậc tự do đơn lẻ, **Joint2D** để mô tả liên kết giữa body và điểm neo, và **Effector2D** để tạo tương tác qua vùng/bề mặt collider. Thiết lập đúng Rigidbody2D, collider, anchor, motor/limits và quyền sở hữu prefab; sau đó kiểm thử va chạm và đo trên bản build của thiết bị đích.
