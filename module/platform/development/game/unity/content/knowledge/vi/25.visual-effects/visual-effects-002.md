# Điều khiển phát hạt, hình dạng, vận tốc và vòng đời trong Unity

> **Chương:** Hiệu ứng hình ảnh  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành game bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi C# với `MonoBehaviour`, kết hợp vật lý, animation, ánh sáng, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **hệ phát hạt (Particle System)** với **hạt (particle)**, và xác định tham số nào thuộc bộ phát, tham số nào ảnh hưởng từng hạt.
2. Cấu hình **Main, Emission và Shape** để tạo hiệu ứng liên tục, phát theo quãng đường hoặc phát từng đợt (burst).
3. Kết hợp **Start Speed, Velocity over Lifetime, Force over Lifetime, Limit Velocity over Lifetime** và Simulation Space để điều khiển hướng, vận tốc và quỹ đạo.
4. Dùng **Start Lifetime, Color/Size/Rotation over Lifetime**, Sub Emitters và Stop Action để kiểm soát thời điểm hiệu ứng xuất hiện, biến đổi và kết thúc.
5. Điều khiển hiệu ứng bằng C# cho **tia lửa va chạm một lần** và **khói động cơ liên tục**, biết cách tái sử dụng prefab qua object pool.
6. Chẩn đoán tình huống particle biến mất, bay sai hướng, bị cắt hình, còn tồn tại sau khi stop và gây tăng GPU/CPU trên thiết bị đích.

## 1. Mô hình tư duy: bộ phát và từng hạt có vòng đời khác nhau

Một hiệu ứng va chạm có thể tạo 24 hạt tia lửa tại một thời điểm. Mỗi hạt có **vị trí, vận tốc, màu, kích thước, tuổi** riêng, trong khi một `ParticleSystem` giữ **quy tắc sinh hạt, mô phỏng và render**.

```text
Sự kiện gameplay: đòn đánh chạm tường
                  |
                  v
        VFX Controller / Pool
                  |
                  v
        ParticleSystem (emitter)
        ├─ Main: thời gian sống, tốc độ gốc
        ├─ Emission: số lượng/tần suất phát
        ├─ Shape: điểm và hướng sinh hạt
        ├─ Velocity / Force: chuyển động
        ├─ Color / Size: biến đổi theo tuổi
        └─ Renderer: material, texture, sorting
                  |
                  v
       N hạt tồn tại độc lập
       └─ hết Lifetime -> hạt biến mất
                  |
                  v
       Hệ đã ngừng phát + không còn hạt
       -> hiệu ứng có thể trả về pool
```

**Điểm mấu chốt:** **Emission** quyết định *khi nào và bao nhiêu hạt được tạo*. **Lifetime** quyết định *mỗi hạt sống bao lâu*. **Velocity** quyết định *hạt di chuyển như thế nào*. Lệnh ngừng phát không nhất thiết làm **những hạt đã sinh** biến mất ngay.

### 1.1. Nên dùng hệ thống nào?

| Công cụ | Phù hợp với | Cân nhắc |
| --- | --- | --- |
| **Built-in Particle System** (thường gọi Shuriken) | Tia lửa, bụi, khói nhỏ, mưa, vệt di chuyển, phép thuật quy mô vừa; điều khiển bằng `ParticleSystem` C#. | Dễ tạo prefab, nhiều module; các particle thường được mô phỏng bằng cơ chế của hệ thống tích hợp, vẫn phải đo CPU/GPU. |
| **Visual Effect Graph** | Hiệu ứng mật độ lớn và mô phỏng trên GPU khi nền tảng/render pipeline hỗ trợ. | Workflow và API khác, không thể dùng các module `ParticleSystem` của bài làm bản sao trực tiếp. |
| **Mesh/Shader/Decal/Animation** | Vết chém, bóng sáng, hiệu ứng màn hình, vết đạn cố định. | Đôi khi rẻ/dễ kiểm soát hơn việc tạo hàng trăm hạt. |

Bài này dùng **Built-in Particle System** với C# `ParticleSystem` vì phù hợp việc học Emission, Shape, Velocity và Lifecycle. Tên một số module/tuỳ chọn có thể thay đổi theo Unity Editor và render pipeline; nội dung mô phỏng hạt khác với **Visual Effect Graph**.

## 2. Tạo prefab Particle System cơ bản

1. Trong Unity Editor, tạo GameObject **Effects > Particle System** hoặc thêm component `ParticleSystem` vào một GameObject.
2. Đặt tên `FX_HitSparks`; tắt **Play On Awake** nếu chỉ muốn phát khi gameplay gọi.
3. Mở Inspector và quan sát **Main**, **Emission**, **Shape**, **Velocity over Lifetime**, **Color over Lifetime**, **Size over Lifetime** và **Renderer**.
4. Chuẩn bị material/texture phù hợp **Built-in, URP hoặc HDRP** của dự án. Một material particle không tương thích pipeline có thể hiển thị hồng hoặc không xuất hiện.
5. Lưu GameObject thành **prefab** để nhiều scene, enemy, projectile hoặc môi trường cùng sử dụng. Mỗi prefab instance sẽ có trạng thái mô phỏng riêng.

### 2.1. Main: thiết lập nền tảng

| Thuộc tính Main | Ý nghĩa | Ví dụ ứng dụng |
| --- | --- | --- |
| **Duration** | Độ dài chu kỳ phát của hệ, tính bằng giây. | Một burst được phát trong chu kỳ 0,3 s. |
| **Looping** | Lặp chu kỳ emission hay dừng sau một lượt. | Khói động cơ loop; tia lửa va chạm không loop. |
| **Start Lifetime** | Thời gian sống mỗi hạt, có thể là hằng số/khoảng/curve. | Tia lửa 0,4–0,9 s; khói 1,5–3 s. |
| **Start Speed** | Tốc độ ban đầu dọc hướng phát của Shape, trước các module bổ sung. | Tia lửa văng nhanh; khói bay chậm. |
| **Start Size / Start Color / Start Rotation** | Kích thước/màu/góc ban đầu. | Hạt khói nhỏ, mờ dần và to dần. |
| **Gravity Modifier** | Ảnh hưởng gia tốc trọng trường theo cấu hình hạt. | Tia lửa rơi xuống; khói thường không cần rơi mạnh. |
| **Simulation Space** | Toạ độ mô phỏng ở **Local, World hoặc Custom**. | Trail để lại phía sau: World; hạt bám emitter: Local. |
| **Simulation Speed** | Hệ số tốc độ mô phỏng nội bộ. | Tinh chỉnh nhịp hiệu ứng; không nhầm với Start Speed. |
| **Max Particles** | Số hạt đồng thời được hệ giữ trong mô phỏng. | Giới hạn khi game đông hiệu ứng. |
| **Play On Awake** | Có tự chạy khi được kích hoạt/khởi tạo không. | Tắt cho VFX được kích hoạt bằng sự kiện. |
| **Stop Action** | Hành động khi hệ hoàn toàn dừng. | Callback cho prefab one-shot để trả pool. |

**Duration khác Lifetime.** Giả sử hệ không loop, phát hạt tới giây 0,3 rồi dừng phát; một hạt được sinh ở giây 0,29 có lifetime 0,8 s thì có thể còn thấy đến khoảng giây **1,09**. Không nên tự trả GameObject về pool đúng tại `Duration` nếu muốn giữ đủ phần đuôi của hiệu ứng.

### 2.2. Random Between Two Constants

Với `Start Lifetime`, dùng một giá trị cố định khiến mọi hạt phát cùng thời điểm biến mất đồng loạt. Chọn **Random Between Two Constants** (ví dụ 0,4–0,9 s) cho phép các hạt có thời gian sống khác nhau; còn **Random Between Two Curves** phù hợp khi cần biến thiên phức tạp.

Chỉ thêm độ ngẫu nhiên khi nó hỗ trợ hiệu ứng: một màn đếm ngược hoặc hiệu ứng UI cần đồng bộ có thể chủ động dùng giá trị cố định. Với hiệu ứng gameplay phải tái hiện chính xác, cần kiểm soát seed/trạng thái mô phỏng và không giả định physics/particle render cho kết quả bit-for-bit giống nhau trên mọi máy.

## 3. Emission: phát theo thời gian, quãng đường và Burst

Module **Emission** có ba cách tạo hạt phổ biến:

| Cơ chế | Đơn vị/đặc điểm | Ví dụ |
| --- | --- | --- |
| **Rate over Time** | Hạt mỗi giây mô phỏng khi hệ đang phát. | Khói từ máy, tuyết rơi, bụi bay đều. |
| **Rate over Distance** | Hạt trên mỗi **đơn vị quãng đường emitter di chuyển**. | Bụi bánh xe, vệt chân, vệt chuyển động. |
| **Bursts** | Tạo một đợt hạt ở thời điểm cụ thể trong chu kỳ phát. | Tia lửa va chạm, vụ nổ, chớp phép. |

### 3.1. Ước lượng Rate over Time

Giả sử một hệ loop phát `R = 30 hạt/s`, mỗi hạt sống đúng `L = 2 s`, không có giới hạn Max Particles/culling làm thay đổi việc phát. Sau khi đạt trạng thái ổn định, số hạt sống trung bình xấp xỉ:

\[
N_{\text{alive}} \approx R \times L = 30 \times 2 = 60.
\]

Nếu tăng Lifetime từ 2 lên 4 giây mà giữ Rate, số hạt sống xấp xỉ **120**. Khi profiler báo quá nhiều hạt, chỉ giảm Rate chưa đủ; Lifetime, kích thước trên màn hình, renderer và overdraw cũng quan trọng.

**Lưu ý:** đây là phép tính kỳ vọng đơn giản cho trạng thái ổn định. Bursts, lifetime ngẫu nhiên, emission curves, Max Particles và hành vi tạm dừng khiến số hạt thật thay đổi theo thời gian.

### 3.2. Ước lượng Rate over Distance

Emitter để lại bụi với `Rate over Distance = 8 hạt/unit`. Nếu trong một đoạn di chuyển emitter đi **6 Unity unit**, tổng số hạt dự kiến khoảng:

\[
N \approx 8 \times 6 = 48 \text{ hạt}.
\]

Hệ này không phụ thuộc trực tiếp vào FPS: khi di chuyển nhanh, số hạt phát **mỗi giây** có thể tăng vì đi được nhiều quãng đường hơn; lúc đứng yên không phát thêm chỉ do khoảng thời gian trôi qua. Nếu bật **cả Rate over Time và Rate over Distance**, hai nguồn cùng đóng góp; khó hiểu mật độ vệt nếu không có chủ đích.

**Quan trọng:** Rate over Distance tính dựa trên **chuyển động của emitter/Transform**, không phải quãng đường từng particle tự bay. Một Particle System đứng yên nhưng có Start Speed lớn **không tự phát thêm hạt theo Rate over Distance**.

### 3.3. Bursts và phát thủ công

Ví dụ `Burst: Time = 0, Count = 24` trong chu kỳ đầu tạo 24 hạt tại thời điểm cấu hình, khác với `Rate over Time = 24` vì giá trị thứ hai phát **rải đều trong khoảng một giây** khi điều kiện emission cho phép.

Bạn có thể:

- **Thiết kế burst trong Inspector:** cho hiệu ứng có nhịp cố định, bắt đầu bằng `Play()`.
- **Gọi `ParticleSystem.Emit(count)` bằng C#:** cho sự kiện gameplay muốn quyết định số hạt theo loại va chạm/độ mạnh.

Không cấu hình đồng thời Burst mặc định 24 hạt **và** gọi `Emit(24)` khi bắt đầu nếu chỉ muốn đúng 24 hạt: kết quả có thể thành **hai đợt**. Khi cần điều khiển hoàn toàn bằng code, hãy đặt Rate over Time/Distance **bằng 0** và xóa các Bursts Inspector trong prefab.

## 4. Shape: nơi sinh hạt và hướng ban đầu

**Shape** xác định những điểm khởi tạo nằm trên hình nào và, với nhiều kiểu Shape, phân bố hướng phát. Nó **không** là collider vật lý, cũng không tự giải quyết việc hạt va chạm tường.

| Shape | Trực giác | Phù hợp |
| --- | --- | --- |
| **Cone** | Sinh hạt theo hình nón, có góc mở và bán kính. | Tia lửa từ một bề mặt, vòi phun, động cơ phản lực. |
| **Sphere / Hemisphere** | Phân bố trong/trên mặt cầu hoặc nửa cầu theo cấu hình. | Vụ nổ tỏa tròn, phép thuật năng lượng. |
| **Box** | Vùng hình hộp. | Mưa/bụi trên khu vực, vùng sương mỏng. |
| **Circle / Edge** | Vành/đường biên. | Vòng năng lượng, phát dọc rìa. |
| **Mesh / Mesh Renderer / Skinned Mesh Renderer** | Sinh từ bề mặt/geometry nguồn theo chế độ hỗ trợ. | Nhân vật phát lửa từ giáp, bụi từ bề mặt vật thể. |

### 4.1. Cone: góc và trục local

Giả sử `FX_HitSparks` dùng **Cone, Angle 25°, Radius 0,05**, Start Speed 4–7 unit/s. Phần lớn hạt sẽ xuất hiện gần vị trí va chạm và phóng ra trong vùng hình nón.

Đối với Particle System Shape Cone thường dùng **trục local +Z** làm hướng phát, và Transform của GameObject quyết định trục đó hướng ra đâu trong world. Khi nhận `RaycastHit.normal`, muốn vệt tia lửa bắn **ra khỏi mặt tường**, hãy định hướng prefab sao cho **trục phát thực tế** trùng normal va chạm.

Không luôn giả định **Transform.up** là trục phát. Nhiều prefab được tạo sẵn với rotation offset để phát lên trên theo world. Khi đổi rotation qua code, test một tia phát để xác minh local axis của Shape/prefab.

### 4.2. Emission shape và Simulation Space là hai việc độc lập

- **Shape:** tại **thời điểm sinh hạt**, nó bắt đầu ở đâu/hướng nào?
- **Simulation Space:** sau khi đã sinh, vị trí và vận tốc được cập nhật theo hệ toạ độ nào?

Ví dụ đuốc gắn vào một NPC chạy:

- **Local Space:** hạt đã phát tiếp tục chịu ảnh hưởng chuyển động/rotation của emitter theo local coordinates; phù hợp hiệu ứng bám theo vật thể.
- **World Space:** hạt đã phát **ở lại quỹ đạo trong thế giới** khi NPC chạy đi; phù hợp đuôi khói, mảnh vỡ, dấu vết.
- **Custom Space:** sử dụng Transform tham chiếu riêng, hữu ích khi muốn hiệu ứng tuân theo một rig/hệ tọa độ khác; cần bảo đảm transform đó còn sống đúng vòng đời.

Nếu vệt khói **di chuyển cứng cùng nhân vật** thay vì để lại phía sau, kiểm tra `Main > Simulation Space` trước khi tăng/giảm Start Speed.

## 5. Velocity: quỹ đạo không chỉ do Start Speed

Trong Unity Particle System, nhiều module có thể tác động đến chuyển động. Nên bắt đầu với **một nguồn vận tốc rõ** rồi chỉ thêm các lực/giới hạn khi cần.

| Module | Ảnh hưởng chính | Ví dụ |
| --- | --- | --- |
| **Main > Start Speed** | Vận tốc ban đầu theo hướng phát do Shape xác định. | Mảnh kim loại bắn ra khỏi điểm va chạm. |
| **Velocity over Lifetime** | Bổ sung/điều chỉnh thành phần vận tốc theo tuổi hạt, trong không gian chọn. | Khói tản ngang hoặc dòng hạt đi dọc hướng cố định. |
| **Force over Lifetime** | Áp lực/gia tốc lên hạt qua thời gian mô phỏng. | Bụi bị thổi ngang, hạt bị hút hoặc đẩy. |
| **Main > Gravity Modifier** | Ảnh hưởng trọng lực theo cấu hình Particle System. | Tia lửa rơi theo hướng xuống. |
| **Limit Velocity over Lifetime** | Giới hạn hoặc giảm vận tốc theo điều kiện/curve/dampen. | Vật bắn nhanh rồi chậm, tránh hạt đi quá xa. |
| **Inherit Velocity** | Cho hạt nhận một phần chuyển động emitter theo mode hỗ trợ. | Bụi thoát ra từ bánh xe đang chạy. |
| **Noise** | Gây nhiễu/dao động quỹ đạo để chuyển động bớt đều. | Khói, lửa, bụi xoáy tự nhiên hơn. |

### 5.1. Dự đoán khoảng cách trong trường hợp đơn giản

Nếu một hạt chuyển động thẳng đều với tốc độ `v = 4 unit/s`, sống `L = 0,75 s` và bỏ qua lực, noise, collision, damping:

\[
s = vL = 4 \times 0{,}75 = 3\ \text{unit}.
\]

Nếu Start Speed tăng thành 8 unit/s mà giữ Lifetime, hạt có thể đi **6 unit** trong mô hình đơn giản. Vì vậy một hiệu ứng “bắn quá xa” có thể được sửa bằng **Start Speed hoặc Lifetime**, thay vì phải tăng Size hay thay Shape.

Khi có `Force over Lifetime`, vận tốc không còn hằng số, không được dùng `s = vL` như công thức mô phỏng chính xác nữa. Ví dụ lực/gia tốc hướng xuống làm hạt tạo quỹ đạo cong; Unity còn có bước cập nhật mô phỏng và tuỳ chọn simulation space.

### 5.2. Velocity over Lifetime và Force over Lifetime khác nhau

**Velocity over Lifetime** điều chỉnh vận tốc theo một đường cong hoặc cấu hình thành phần; bạn thiết kế “hạt đang ở 20%/80% tuổi thì chạy theo xu hướng nào”.

**Force over Lifetime** là lực/gia tốc ảnh hưởng đến vận tốc qua các bước mô phỏng, gần trực giác “gió thổi” hơn. Hai module có thể hoạt động đồng thời và kết quả là **chuyển động tổng hợp**. Không bật Noise, Force và Velocity thật mạnh rồi dùng thử-sai mà không biết module nào chịu trách nhiệm.

**Một trình tự debug hữu ích:**

1. Tắt tất cả module chuyển động phụ; chỉ giữ Start Speed và Shape.
2. Thử hướng phát với Shape Cone/Sphere và simulation space đúng.
3. Bật một module duy nhất như Gravity Modifier hoặc Velocity over Lifetime.
4. Quan sát tốc độ/hướng khi bắt đầu và cuối Lifetime.
5. Chỉ sau khi đạt hình chính mới thêm Noise, collision, limit và trailing effects.

### 5.3. Inherit Velocity của emitter di chuyển

Một con tàu chạy 10 unit/s, xả khói phía sau. Nếu khói chỉ có vận tốc riêng theo world, đám khói có thể bị bỏ lại quá nhanh; nếu inherit toàn bộ chuyển động tàu, nó có thể “bay cùng tàu” trong lúc thoát ống. Inherit Velocity cho phép điều chỉnh mức kế thừa theo mode hỗ trợ để có cảm giác phù hợp.

Kết quả phụ thuộc cách emitter được cập nhật (Transform, Rigidbody, animation), simulation space và hệ số kế thừa. **Không dùng Inherit Velocity để sửa đường đi của emitter**: nó tác động đến particle, không thay NavMeshAgent/CharacterController/physics.

## 6. Vòng đời hạt: màu, kích thước, xoay và biến mất

Hãy xem tuổi một hạt là khoảng từ lúc phát `t = 0` đến hết `Lifetime = L`. Nhiều curve trong particle modules dùng **normalized lifetime**:

\[
u = t/L,\qquad 0 \le u \le 1.
\]

| Module | Ví dụ ý đồ | Lợi ích |
| --- | --- | --- |
| **Color over Lifetime** | Vàng sáng → cam → xám mờ, alpha giảm về 0. | Tia lửa trông tắt dần thay vì biến mất đột ngột. |
| **Size over Lifetime** | Nhỏ lúc sinh → lớn hơn → nhỏ/mờ dần. | Khói nở theo thời gian; tia lửa thu nhỏ lúc tắt. |
| **Rotation over Lifetime** | Hạt quay khi bay. | Mảnh vỡ, tro, confetti tự nhiên hơn. |
| **Texture Sheet Animation** | Chuyển frame/ô texture theo tuổi. | Lửa, khói stylized, sprite flipbook. |
| **Trails** | Vẽ vệt phía sau hạt. | Vệt tia lửa, đạn năng lượng; cần đo overdraw. |
| **Sub Emitters** | Phát hệ hạt con khi birth, collision, death hoặc trigger theo cấu hình. | Tia lửa chính nổ thành đốm nhỏ, bụi khi chạm đất. |

### 6.1. Một curve Color/Size mẫu

Với hiệu ứng va chạm `Lifetime = 0,6–0,9 s`:

| Tuổi chuẩn hoá `u` | Alpha | Size multiplier | Màu gợi ý |
| ---: | ---: | ---: | --- |
| 0,00 | 1,00 | 0,40 | Vàng trắng. |
| 0,20 | 0,95 | 1,00 | Vàng cam. |
| 0,65 | 0,45 | 0,65 | Cam đỏ. |
| 1,00 | 0,00 | 0,00 | Đỏ sẫm/mất hoàn toàn. |

Đặt keyframe trong Color over Lifetime/Size over Lifetime để tạo nhịp này. **Start Color/Start Size** và **over-lifetime curves** kết hợp theo cách module/shader định nghĩa; hãy quan sát giá trị cuối cùng thay vì coi mọi curve là thuộc tính tuyệt đối.

**Alpha = 0 khác particle hết Lifetime:** hạt có thể đã **không nhìn thấy** nhưng vẫn tồn tại đến cuối thời gian sống, ảnh hưởng đến số hạt active và lúc `Stop Action` được kích hoạt. Đừng giữ Lifetime 30 giây cho một hạt đã biến mất sau 0,3 giây nếu không có lý do.

### 6.2. Collision, Trigger và Sub Emitters

Khi tia lửa chạm nền, có thể bật **Collision module** để hạt phản ứng với mặt đất hoặc sinh bụi nhỏ qua Sub Emitters. Tuy nhiên:

- Particle Collision không tự tương đương **Rigidbody** riêng cho mỗi particle.
- Collision/Trigger checks và Sub Emitters có thể tăng chi phí đáng kể khi nhiều hạt.
- Không dùng collision của particle như nguồn sự thật cho **damage gameplay** nếu combat đã có raycast/projectile hit detection. Hạt chỉ trình diễn kết quả.
- Nếu Sub Emitters còn đang sống sau khi hệ chính hết hạt, việc **trả cả prefab về pool** cần xét các hệ con, không chỉ `isAlive()` của hệ cha.

## 7. Stop, Clear, Pause và lý do hiệu ứng “vẫn còn”

| Lời gọi/thuộc tính | Tác động | Trường hợp phù hợp |
| --- | --- | --- |
| `Play()` | Bắt đầu/tiếp tục phát và mô phỏng hệ theo cấu hình. | Bật khói liên tục hoặc bắt đầu one-shot. |
| `Pause()` | Tạm dừng mô phỏng; hạt đang có không tiến tuổi theo thời gian mô phỏng. | Pause cutscene/game theo chính sách. |
| `Stop(..., StopEmitting)` | Ngừng tạo hạt mới; những hạt đã có có thể tiếp tục sống đến hết Lifetime. | Tắt động cơ mà khói cũ vẫn bay và tan. |
| `Stop(..., StopEmittingAndClear)` | Ngừng phát và **xóa** các hạt hiện có trong phạm vi stop. | Reset prefab, đổi scene, hủy hiệu ứng ngay. |
| `Clear()` | Xóa các particle đang có; không mặc nhiên thay mọi logic loop/emit đang chạy. | Đặt lại hệ khi tái sử dụng. |
| `IsAlive(withChildren)` | Kiểm tra còn hạt/simulation hoạt động ở hệ (và con nếu chọn). | Xác định thời điểm cleanup, đặc biệt có subemitters. |
| **Stop Action = Callback** | Gọi callback khi Particle System thực sự dừng theo điều kiện vòng đời. | Trả one-shot đơn giản về pool. |

**Stop không đồng nghĩa SetActive(false).** Tắt GameObject có thể dừng/ảnh hưởng tới hiệu ứng theo cấu hình và vòng đời object, nhưng không tạo được phần “đuôi khói” tan dần như `StopEmitting`.

### 7.1. Những điều phải cấu hình để callback hoạt động

Với prefab tia lửa phát một lần:

1. **Main > Looping = off.**
2. **Main > Play On Awake = off** khi VFX owner muốn phát bằng code.
3. **Emission**: Rate over Time = 0, Rate over Distance = 0, Bursts rỗng nếu sẽ gọi `Emit(count)`.
4. **Stop Action = Callback** trên đúng Particle System.
5. Bảo đảm hạt thực sự **kết thúc Lifetime**, hệ không tiếp tục loop và không giữ effect sống bằng một nguồn emission khác.
6. Xác minh callback `OnParticleSystemStopped` nằm trên GameObject có component Particle System phù hợp.

Khi có nhiều **child Particle Systems/Trails/Sub Emitters**, một callback hệ cha đơn giản **không phải bảo đảm** tất cả phần con đã hoàn tất. Có thể dùng một owner kiểm tra `IsAlive(true)` hoặc quy trình nhóm effect chặt chẽ hơn trước khi release pool.

## 8. C# thực hành: tia lửa phát đúng một lần khi va chạm

Tạo prefab `FX_HitSparks` với **một ParticleSystem trên root**; dùng Shape Cone phát theo trục local +Z. Chọn Main: `Looping off`, `Start Lifetime 0,35–0,8 s`, `Start Speed 2–5`, `Simulation Space = World`, `Max Particles = 128`; Emission: cả hai Rate = 0, không có Bursts; Renderer dùng material particle tương thích pipeline.

Tạo file **`HitSparkEffect.cs`** và gắn vào đúng GameObject có `ParticleSystem`:

```csharp
using System;
using UnityEngine;

[RequireComponent(typeof(ParticleSystem))]
public sealed class HitSparkEffect : MonoBehaviour
{
    [SerializeField, Range(1, 128)] private int defaultCount = 24;
    [SerializeField, Range(0.1f, 3f)]
    private float defaultSpeedScale = 1f;

    private ParticleSystem system;
    private float baseStartSpeedMultiplier;
    private bool awaitingCompletion;

    // Pool/owner được đăng ký sự kiện này theo từng phiên sử dụng.
    public event Action<HitSparkEffect> Finished;

    private void Awake()
    {
        system = GetComponent<ParticleSystem>();

        var main = system.main;
        main.loop = false;
        main.playOnAwake = false;
        main.stopAction = ParticleSystemStopAction.Callback;

        baseStartSpeedMultiplier = main.startSpeedMultiplier;
    }

    public void PlayAt(
        Vector3 hitPosition,
        Vector3 outwardNormal,
        int count = -1,
        float speedScale = -1f)
    {
        if (!isActiveAndEnabled || system == null) return;

        // Reset trước khi phát lại: callback của Stop cũ
        // không được hoàn tất phiên hiệu ứng mới.
        awaitingCompletion = false;
        system.Stop(false,
            ParticleSystemStopBehavior.StopEmittingAndClear);

        Vector3 direction = outwardNormal.sqrMagnitude > 0.0001f
            ? outwardNormal.normalized
            : Vector3.up;

        transform.position = hitPosition;
        // Shape Cone được thiết kế phát dọc local +Z.
        transform.rotation =
            Quaternion.FromToRotation(Vector3.forward, direction);

        float scale = speedScale > 0f
            ? speedScale : defaultSpeedScale;
        var main = system.main;
        main.startSpeedMultiplier =
            baseStartSpeedMultiplier * Mathf.Clamp(scale, 0.1f, 3f);

        int amount = count > 0 ? count : defaultCount;
        amount = Mathf.Clamp(amount, 1, 128);

        awaitingCompletion = true;
        system.Play(false);
        system.Emit(amount);
    }

    // Unity gọi khi hệ đã ngừng theo Stop Action = Callback.
    private void OnParticleSystemStopped()
    {
        if (!awaitingCompletion) return;

        awaitingCompletion = false;
        Finished?.Invoke(this);
    }

    public void CancelImmediately()
    {
        awaitingCompletion = false;
        if (system != null)
            system.Stop(false,
                ParticleSystemStopBehavior.StopEmittingAndClear);
    }

    private void OnDisable()
    {
        // Đặc biệt quan trọng nếu prefab được dùng qua pool.
        CancelImmediately();
    }
}
```

### 8.1. Đưa dữ liệu va chạm từ gameplay vào VFX

Trong một **projectile/hit resolver** đã xác định va chạm bằng physics, sử dụng `RaycastHit.point` và `RaycastHit.normal` làm đầu vào trình diễn:

```csharp
// Snippet minh họa bên trong một component đã có
// tham chiếu effect và kết quả RaycastHit hợp lệ.
if (Physics.Raycast(origin, direction, out RaycastHit hit, 50f))
{
    hitSparkEffect.PlayAt(
        hit.point, hit.normal,
        count: 24, speedScale: 1.2f);
}
```

Đây là **đoạn ghép**, không phải script đầy đủ: `origin`, `direction` và `hitSparkEffect` cần được cấp bởi hệ gameplay thật. **Damage được xử lý trong combat/hit resolver**, còn particle chỉ trình diễn va chạm; không để màu hoặc số hạt quyết định HP của enemy.

### 8.2. Đưa hiệu ứng về pool đúng thời điểm

Khi hệ đã dừng và hạt chết hết, `OnParticleSystemStopped` phát `Finished`. Một owner/pool có thể:

```csharp
// Minh họa logic trong VFX owner; pool là hệ thống
// pooling do dự án triển khai, không phải Unity API mặc định.
effect.Finished += OnEffectFinished;
effect.PlayAt(hitPoint, hitNormal);

// Method trong cùng owner:
private void OnEffectFinished(HitSparkEffect finished)
{
    finished.Finished -= OnEffectFinished;
    finished.CancelImmediately();
    pool.Release(finished); // Phải được owner triển khai.
}
```

**Lưu ý:** đây là **snippet tích hợp**, không phải mã C# có thể dán độc lập thành file mới. Trong hệ pool thực, thêm bảo vệ **chỉ release một lần**, unsubscription khi scene unload và cơ chế hủy khi gameplay dừng ngay. Với prefab có Sub Emitters còn sống, không release chỉ vì hệ chính vừa phát callback; owner cần kiểm tra toàn bộ nhóm hạt.

### 8.3. Tại sao không `Instantiate/Destroy` mỗi đòn?

Một cú đánh nhỏ có thể sinh hàng chục effect mỗi giây. `Instantiate` và `Destroy` liên tục có thể tạo chi phí cấp phát/khởi tạo và phá vỡ nhịp frame. **Object pooling** tái sử dụng GameObject/ParticleSystem instances; nhưng pool **không làm giảm số hạt phải render**, nên vẫn cần giới hạn số effect đồng thời.

## 9. C# thực hành: khói động cơ phát liên tục

Với `FX_EngineSmoke`, chọn **Main Looping = on**, **Start Lifetime = 1,5–2,5 s**, **Simulation Space = World**, Emission Rate over Time ban đầu khoảng 8 hạt/s, Rate over Distance = 0, Shape Cone hẹp, Start Speed thấp; dùng Color/Size over Lifetime cho khói nở và mờ đi.

Tạo file **`EngineSmokeController.cs`**:

```csharp
using UnityEngine;

[RequireComponent(typeof(ParticleSystem))]
public sealed class EngineSmokeController : MonoBehaviour
{
    [SerializeField, Min(0f)]
    private float minRate = 4f;
    [SerializeField, Min(0f)]
    private float maxRate = 22f;
    [SerializeField, Min(0.01f)]
    private float maxMotorSpeed = 12f;
    [SerializeField, Min(0f)]
    private float rateChangeThreshold = 0.5f;

    private ParticleSystem system;
    private float lastAppliedRate = -1f;

    private void Awake()
    {
        system = GetComponent<ParticleSystem>();
        var main = system.main;
        main.loop = true;
        main.playOnAwake = false;
    }

    // Gọi khi trạng thái/tốc độ motor đổi hoặc trong
    // vòng update gameplay có kiểm soát.
    public void SetMotorState(bool running, float speed)
    {
        if (!isActiveAndEnabled || system == null) return;

        if (!running)
        {
            // Khói đã sinh tiếp tục bay cho tới khi hết Lifetime.
            if (system.isPlaying)
                system.Stop(false,
                    ParticleSystemStopBehavior.StopEmitting);
            return;
        }

        float ratio = Mathf.Clamp01(
            Mathf.Max(0f, speed) / Mathf.Max(0.01f, maxMotorSpeed));
        float targetRate = Mathf.Lerp(minRate, maxRate, ratio);

        if (lastAppliedRate < 0f
            || Mathf.Abs(lastAppliedRate - targetRate)
                >= rateChangeThreshold)
        {
            var emission = system.emission;
            emission.rateOverTime =
                new ParticleSystem.MinMaxCurve(targetRate);
            lastAppliedRate = targetRate;
        }

        if (!system.isPlaying)
            system.Play(false);
    }

    public void ClearImmediately()
    {
        if (system != null)
            system.Stop(false,
                ParticleSystemStopBehavior.StopEmittingAndClear);
        lastAppliedRate = -1f;
    }

    private void OnDisable()
    {
        // Khi scene unload hoặc trả emitter về pool.
        ClearImmediately();
    }
}
```

**Cách nối vào motor:** controller chuyển động hoặc animation state gửi `running` và **tốc độ thực** tới `SetMotorState`. Khi motor tắt, dùng `StopEmitting` để khói cũ còn tan; khi hủy object ngay, dùng `ClearImmediately`. Nếu khói phải còn tồn tại sau khi **cả emitter GameObject** bị hủy, cần đưa VFX sang object độc lập có vòng đời riêng hoặc pool, thay vì để nó là child bị destroy theo xe.

### 9.1. Khi nào thay bằng Rate over Distance?

Nếu muốn khói/bụi **cách đều nhau trên quãng đường xe chạy**, không phụ thuộc FPS, hãy chọn **Rate over Distance**, ví dụ 8 hạt/unit, và đưa **Rate over Time = 0**. Khi xe đứng yên thì không còn phát đám bụi mới; các hạt cũ vẫn bay trong World Space.

Trong trường hợp này **không dùng nguyên `EngineSmokeController` mà vẫn thay Rate over Time theo speed**: nếu bật cả hai chế độ, mật độ sẽ tăng thêm một nguồn phát. Hãy quyết định theo mục đích:

- **Khói động cơ:** máy chạy vẫn có khói ngay cả khi xe đứng yên → Rate over Time.
- **Bụi bánh xe/vệt cát:** xe đứng yên không có bụi quãng đường → Rate over Distance.
- **Vụ nổ bánh xe va chướng ngại:** Burst hoặc `Emit(count)` theo sự kiện.

## 10. Kết hợp Shape, Velocity và Lifetime thành một thiết kế có chủ đích

| Hiệu ứng | Emission | Shape | Chuyển động | Lifetime/Color/Size |
| --- | --- | --- | --- | --- |
| **Tia lửa va chạm** | Burst 15–30 hoặc Emit(count). | Cone hẹp theo normal của bề mặt. | Start Speed cao, Gravity Modifier vừa. | 0,3–0,8 s; nhỏ dần, vàng → cam → trong suốt. |
| **Khói động cơ** | Rate over Time khi máy chạy. | Cone/Box ở ống xả. | Start Speed nhỏ, Force/Noise nhẹ, World Space. | 1,5–3 s; nở và mờ dần. |
| **Bụi bánh xe** | Rate over Distance. | Cone/Box sát vị trí bánh xe. | Inherit Velocity có kiểm soát, Gravity nhẹ. | 0,6–1,5 s; nở thấp và mờ đi. |
| **Mưa trong vùng** | Rate over Time. | Box theo vùng camera/level. | Velocity theo trục xuống, thường World Space. | Đủ sống để rơi qua vùng nhìn; pooling/teleport volume có kiểm soát. |
| **Vòng năng lượng** | Burst hoặc Rate theo nhịp. | Circle/Edge. | Velocity/Noise hoặc không dịch chuyển, tuỳ phong cách. | Color/Size theo normalized lifetime; alpha giảm về 0. |

### 10.1. Trình tự tinh chỉnh để tránh thử-sai vô hạn

1. **Dáng tổng thể:** chọn Shape, hướng, Emission và Start Lifetime.
2. **Nhịp:** đặt Rate/Burst, Duration/Looping; kiểm tra số hạt sống.
3. **Chuyển động:** Start Speed trước, sau đó thêm một module Velocity/Force/Gravity.
4. **Kết thúc:** Size/Color over Lifetime, Stop Action/pooling.
5. **Hình ảnh:** material, flipbook, trails, noise, sorting và lighting.
6. **Hiệu năng:** benchmark ở số prefab/effect thực của gameplay, không chỉ một hiệu ứng trong scene trống.

Khi có lỗi, tắt từng module từ ngoài vào trong; đừng thay ngẫu nhiên năm tham số một lúc vì không biết điều gì thực sự giải quyết vấn đề.

## 11. Hiệu năng: phát ít hạt chưa chắc đã rẻ

Chi phí Particle System đến từ **sinh/mô phỏng particle**, render **quads/meshes**, material/shader, **transparent overdraw**, texture sampling, collision, trails, lights và draw submission. Một hạt khói lớn bán trong suốt che nửa màn hình có thể tốn GPU hơn nhiều hạt tia lửa nhỏ.

| Nút thắt | Dấu hiệu | Cách kiểm tra/tinh chỉnh |
| --- | --- | --- |
| **Số hạt sống quá lớn** | CPU simulation/particle update tăng. | Xem Rate × Lifetime, Bursts, Max Particles; giảm hạt khó nhìn thấy. |
| **Transparent overdraw** | GPU chậm khi khói/flash gần camera. | So screenshot/overdraw debug, giảm size/số lớp/opacity effect theo art direction. |
| **Collision/Trigger** | CPU physics queries tăng khi mưa/tia lửa đông. | Chỉ bật cho effect thật sự cần va chạm; giảm hạt tham gia collision. |
| **Trails/Sub Emitters** | Nhiều mesh/child particles hơn dự tính. | Kiểm tra số particle phụ, kích thước trail và điều kiện dừng. |
| **Particle Lights** | Shadow/lighting tăng đột biến. | Chỉ dùng một số lights đại diện, hạn chế realtime shadows trên mobile. |
| **Material/shader** | Overdraw, blending, depth fade/soft particles và texture samples. | Đúng shader URP/Built-in/HDRP, profile trên thiết bị; hạn chế biến thể không cần. |
| **Instantiate/Destroy** | Spike main thread/GC ở combat dày. | Dùng pool nhưng giới hạn concurrency; không giữ effect chết mãi trong pool active. |
| **Sorting/culling/bounds** | Hạt biến mất khi camera đổi góc hoặc khi emitter rời màn hình. | Kiểm tra renderer bounds/culling, Simulation Space và visibility, đừng tăng Lifetime vô hạn. |

### 11.1. Ước tính tình huống 100 effect

Mỗi `FX_Smoke` phát `20 hạt/s` với lifetime trung bình `2 s` → ổn định khoảng **40 hạt/effect**. Nếu **100 effect** đang hoạt động đồng thời:

\[
N_{\mathrm{alive}} \approx 100 \times 20 \times 2 = 4\,000\ \text{hạt}.
\]

Con số **4.000** chưa nói đủ chi phí: nếu chúng rất nhỏ, material đơn giản và ít overdraw thì một máy có thể xử lý tốt; nếu chúng là các quads khói lớn chồng lên toàn màn hình, GPU có thể bị giới hạn bởi pixel fill rate.

**Định mức không phải luật cứng:** có thể giới hạn Max Particles, giảm spawn rate theo độ xa camera, giảm lifetime/size, tắt collision hoặc dùng một cloud VFX chung. Nhưng phải tránh để VFX giảm chất lượng gây hiểu sai feedback gameplay (ví dụ đòn trúng nhưng không thấy tia lửa).

### 11.2. Quy trình đo thực nghiệm

1. Tạo scene thử có **1, 25, 100 effect** cùng loại trong điều kiện nhìn đại diện.
2. Giữ resolution, render pipeline, quality, camera route và target platform cố định.
3. Đo **CPU main/render thread**, GPU frame time (khi khả dụng), p95/p99 frame time, GC, particle count và draw/SetPass.
4. Test riêng khi effect ở xa, gần camera, và khi nhiều khói chồng lớp.
5. So bật/tắt Collision, Trails, Noise, Lights, Soft Particles và texture size từng bước.
6. Lặp lại trên **player build PC/Android**; Editor Scene View/Gizmos/Profiler overhead có thể làm số liệu khác runtime phát hành.

Game nhắm **60 FPS** có khoảng **16,67 ms cho toàn frame**; ở **30 FPS** khoảng **33,33 ms**. Đây không phải ngân sách dành riêng Particle System. Đừng cho rằng một hiệu ứng “chỉ 100 hạt” đương nhiên miễn phí.

## 12. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| Gọi Play nhưng không có hạt | Emission Rate = 0 và không có Burst/Emit; material không render; hệ không active. | Inspector Emission, `Emit(count)`, Renderer/material và GameObject active. |
| Một hit tạo gấp đôi số tia lửa | Có Burst mặc định **và** `Emit(count)`. | Tắt Bursts Inspector nếu điều khiển hoàn toàn bằng C#. |
| Hạt bay sai hướng | Shape/prefab dùng trục local khác với normal/rotation code. | Kiểm tra Shape gizmo và local +Z; test một hạt. |
| Khói di chuyển cùng xe như dải cứng | Simulation Space = Local. | Đổi World nếu muốn vệt khói ở lại phía sau. |
| Rate over Distance không phát khi emitter đứng yên | Hành vi đúng; cơ chế dùng quãng đường **emitter** đi. | Nếu cần khói khi đứng yên, dùng Rate over Time. |
| Hệ dừng nhưng còn khói | `StopEmitting` chỉ ngăn sinh hạt mới. | Chờ hết Lifetime hoặc dùng StopEmittingAndClear khi cần hủy ngay. |
| One-shot không gọi completion callback | Looping đang bật, Stop Action khác Callback hoặc hạt không kết thúc. | Main Looping, Stop Action, callback cùng GameObject; test vòng đời. |
| Tắt prefab ngay khiến đuôi effect biến mất | `SetActive(false)`/Destroy trong khi hạt còn sống. | Tách lifetime VFX khỏi actor hoặc đợi hiệu ứng kết thúc trước khi trả pool. |
| Tia lửa biến mất khi ra xa | Lifetime ngắn, tốc độ lớn, culling/bounds hoặc LOD. | Kiểm tra simulation, renderer visibility và camera. |
| Tia lửa “nhảy”/rơi quá nhanh | Gravity/Force/Velocity over Lifetime cùng tác động. | Tắt module bổ sung, bật lại lần lượt. |
| Mọi hạt mất cùng lúc rất gắt | Lifetime cố định, không có fade Color over Lifetime. | Random Between Two Constants và alpha curve. |
| Mưa vẫn phát khi nhân vật không di chuyển | Dùng Rate over Time thay vì Rate over Distance. | Chọn nguồn emission phù hợp mục tiêu. |
| VFX hồng hoặc mất trên Android | Particle shader/material không tương thích URP/HDRP hoặc variant/format. | Kiểm tra render pipeline, texture alpha, build shader errors. |
| GPU tụt mạnh khi khói gần camera | Transparent quads lớn chồng nhau. | GPU profiling, giảm overdraw/size/rate, dùng shader phù hợp. |
| Hạt child vẫn còn sau khi pool release parent | Dùng Stop Action cha mà không xét Sub Emitters/child. | Kiểm tra toàn nhóm `IsAlive(true)` trước release. |
| Sau respawn không còn phát | Pool giữ trạng thái stopped/disabled hoặc reference cũ. | Reset emitter, module override, lifecycle và subscriber. |

## 13. Bài thực hành: tia lửa va chạm và khói động cơ

**Bối cảnh giả định:** Game hành động 3D Unity có một chiếc xe dùng `Rigidbody` và khẩu súng bắn đạn. Mỗi lần đạn chạm tường, hệ combat gửi **điểm va chạm + normal** cho VFX; một prefab `FX_HitSparks` tạo **24 hạt** bay ra từ bề mặt. Xe có `FX_EngineSmoke` tạo khói khi động cơ hoạt động. Game phát hành **PC và Android**, mục tiêu **60 FPS trên PC**, **30 FPS trên Android phổ thông**.

**Cấu hình thử:**

| Hiệu ứng | Emission | Shape | Start Speed | Start Lifetime | Simulation Space |
| --- | --- | --- | --- | --- | --- |
| `FX_HitSparks` | `Emit(24)` mỗi va chạm, Rate = 0, không Bursts. | Cone 25°, Radius 0,05. | 4 unit/s (phép tính lý tưởng). | 0,75 s (cho câu tính). | World |
| `FX_EngineSmoke` | Rate over Time = 20 hạt/s khi máy chạy. | Cone hẹp ở ống xả. | 0,6 unit/s. | 2 s cố định (cho phép tính). | World |
| `FX_WheelDust` (biến thể) | Rate over Distance = 8 hạt/unit. | Box nhỏ sát bánh xe. | 1 unit/s. | 1 s. | World |

**Yêu cầu:**

1. Giải thích tại sao tia lửa dùng Burst/`Emit(count)` còn khói động cơ dùng Rate over Time; trong trường hợp nào Rate over Distance thích hợp hơn?
2. Tính quãng đường **lý tưởng** của tia lửa có speed 4 unit/s, sống 0,75 s nếu chuyển động thẳng đều, không chịu Force, Gravity, Noise hoặc va chạm.
3. Khi động cơ phát 20 hạt/s và lifetime 2 s, ước lượng số hạt sống ở trạng thái ổn định. Nếu **30 xe** đang chạy đồng thời, số hạt ước lượng là bao nhiêu?
4. Xe di chuyển 6 unit với Rate over Distance = 8 hạt/unit; tính số hạt bụi dự kiến, và giải thích vì sao đứng yên không phát theo Distance.
5. Lập phương án **StopEmitting** và **StopEmittingAndClear** riêng cho lúc tắt động cơ và lúc trả prefab về pool.
6. Mô tả cách đưa `RaycastHit.normal` vào hướng của Shape Cone và vì sao phải kiểm tra **trục phát** của prefab.
7. Đề xuất ít nhất **sáu test** gồm Start Lifetime, Simulation Space, một hit không nhân đôi hạt, Stop Action, pooled respawn, shader Android và frame time khi 30 xe cùng hoạt động.

### Gợi ý tự đối chiếu

- Tia lửa là một **sự kiện rời rạc**; khói động cơ phụ thuộc máy đang chạy; bụi bánh xe phụ thuộc **quãng đường đã đi**. Không bật cả Burst Inspector và Emit cùng count nếu không muốn hai đợt.
- Quãng đường lý tưởng: `4 × 0,75 = 3 unit`. Nếu có lực/gravity/noise, quỹ đạo không còn thẳng đều.
- Một xe: `20 × 2 = 40 hạt`; 30 xe: `30 × 40 = 1.200 hạt` ở trạng thái ổn định, trước giới hạn/culling, không nói lên GPU cost nếu chưa biết size/overdraw.
- Bụi: `8 × 6 = 48 hạt` (ước lượng). Khi không di chuyển, quãng đường emitter = 0 nên Rate over Distance không tạo thêm bụi.
- Tắt máy → `StopEmitting` để khói cũ tan; hủy scene/trả emitter vào pool ngay → `StopEmittingAndClear`. Nếu phải giữ khói sau khi actor biến mất, chuyển ownership VFX sang object độc lập.
- Hướng Cone phụ thuộc local axis/prefab; định hướng theo normal hit và kiểm tra gizmos. Gameplay hit resolver vẫn sở hữu sát thương, VFX chỉ trình diễn.
- Test đạt khi một va chạm phát đúng một nhóm hạt, không còn callback từ lượt pool cũ, đuôi khói đúng World Space và player build giữ được frame time/feedback rõ.

## 14. Checklist trước khi đưa Particle System vào prefab thật

- [ ] Đã chọn đúng cơ chế **Rate over Time, Rate over Distance, Burst hoặc Emit** cho từng hiệu ứng.
- [ ] Duration, Looping, Start Lifetime và Play On Awake phù hợp với sự kiện gameplay.
- [ ] Đã tính gần đúng số particle sống từ **Rate × Lifetime**, không chỉ nhìn Rate.
- [ ] Shape, local emission axis, rotation và Simulation Space được kiểm tra khi emitter di chuyển.
- [ ] Start Speed, Velocity/Force/Gravity/Limit Velocity được bật có chủ đích, không đẩy hạt vượt vùng cần thấy.
- [ ] Color/Size over Lifetime làm hạt kết thúc tự nhiên; không giữ hạt vô hình quá lâu.
- [ ] Nếu có Collision, Trigger, Sub Emitters, Trails hoặc Lights, đã đánh giá chi phí và vòng đời hệ con.
- [ ] `StopEmitting` dùng cho fade-out; `StopEmittingAndClear` dành cho hủy ngay/reset.
- [ ] One-shot loop off, Stop Action Callback đúng system và không release pool trước khi hạt/hệ con cần thiết đã chết.
- [ ] Gameplay/physics quyết định hit/damage, Particle System chỉ cung cấp phản hồi hình ảnh.
- [ ] Particle prefab dùng material/shader và texture tương thích Built-in/URP/HDRP của player build.
- [ ] Object pool reset velocity/emission override, callbacks, vị trí/hướng và trạng thái phiên sử dụng.
- [ ] Đã thử 1/25/100 effect, cận camera, va chạm liên tiếp, pause/scene unload và respawn.
- [ ] Đã đo CPU/GPU, transparent overdraw, memory, particle count và p95/p99 frame time trên PC/Android hoặc nền tảng đích.

**Ghi nhớ:** **Emission tạo hạt; Shape đặt vị trí và hướng phát; Velocity/Force tạo chuyển động; Lifetime và over-lifetime curves tạo nhịp biến đổi và kết thúc.** Để hiệu ứng ổn định trong game Unity, cần thêm quyền sở hữu vòng đời, Stop Action/pooling rõ ràng và kiểm thử chi phí render trong đúng scene, đúng thiết bị.

## Tài liệu tham khảo chính thức

- [Unity Manual — Particle System](https://docs.unity3d.com/Manual/class-ParticleSystem.html): tổng quan component và workflow tạo hiệu ứng.
- [Unity Manual — Main module](https://docs.unity3d.com/Manual/PartSysMainModule.html): Duration, Looping, Start Lifetime, Simulation Space và Stop Action.
- [Unity Manual — Emission module](https://docs.unity3d.com/Manual/PartSysEmissionModule.html): Rate over Time, Rate over Distance và Bursts.
- [Unity Manual — Shape module](https://docs.unity3d.com/Manual/PartSysShapeModule.html): Cone, Sphere, Box, Mesh và hướng phát.
- [Unity Manual — Velocity over Lifetime](https://docs.unity3d.com/Manual/PartSysVelOverLifeModule.html): thay đổi vận tốc theo tuổi particle.
- [Unity Manual — Force over Lifetime](https://docs.unity3d.com/Manual/PartSysForceOverLifeModule.html): lực ảnh hưởng quỹ đạo.
- [Unity Manual — Color over Lifetime](https://docs.unity3d.com/Manual/PartSysColorOverLifeModule.html): biến đổi màu/alpha theo tuổi.
- [Unity Scripting API — ParticleSystem](https://docs.unity3d.com/ScriptReference/ParticleSystem.html): `Play`, `Emit`, `Stop`, `IsAlive` và module runtime.
- [Unity Scripting API — ParticleSystemStopBehavior](https://docs.unity3d.com/ScriptReference/ParticleSystemStopBehavior.html): StopEmitting so với StopEmittingAndClear.
- [Unity Scripting API — MonoBehaviour.OnParticleSystemStopped](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnParticleSystemStopped.html): vòng đời callback khi Stop Action phù hợp.
- [Unity Manual — Visual Effect Graph](https://docs.unity3d.com/Packages/com.unity.visualeffectgraph@17.0/manual/index.html): hệ VFX Graph riêng cho các nhu cầu hiệu ứng GPU tương thích.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU/GPU, draw/rendering và frame time trên thiết bị đích.

> Tên module, khả năng Sub Emitters, Particle Renderer, shader/material và hỗ trợ Visual Effect Graph phụ thuộc Unity version, render pipeline và target platform. Khi triển khai production, đối chiếu **tài liệu đúng phiên bản Editor/package**, kiểm tra prefab và đo trên player build của thiết bị mục tiêu.
