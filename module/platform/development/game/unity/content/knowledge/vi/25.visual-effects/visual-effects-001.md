# Thiết kế hiệu ứng bằng Particle System

Khi nhân vật chạm kiếm vào giáp, người chơi cần thấy **một chớp sáng, vài tia lửa và làn khói ngắn** ở đúng điểm va chạm. Với Unity, hiệu ứng đó có thể được dựng bằng **Particle System** (*Shuriken*) mà không phải tạo animation riêng cho từng tia lửa. Tuy nhiên, chỉ bật một prefab có nhiều hạt chưa đủ: hiệu ứng phải đúng thời điểm, dễ đọc giữa các chuyển động gameplay, phù hợp camera/render pipeline và không làm giảm FPS trên thiết bị đích.

Bài thuộc chương **Hiệu ứng hình ảnh** của module **GAME_UNITY**. Mục tiêu là thiết kế một Particle System từ ý đồ thị giác đến prefab, điều khiển bằng C# và `MonoBehaviour`, phối hợp với collider/âm thanh và đo chi phí CPU/GPU khi phát hành Player. Ví dụ chính là **tia lửa va chạm 3D**, sau đó mở rộng sang khói/lửa và hiệu ứng môi trường.

Sau bài này, bạn có thể:

- Giải thích vòng đời hạt, sự khác biệt giữa hệ **phát liên tục** và **phát theo đợt** (*burst*).
- Cấu hình những module quan trọng: **Main**, **Emission**, **Shape**, **Color/Size over Lifetime**, **Velocity**, **Noise**, **Collision** và **Renderer**.
- Chọn **Local/World simulation space** và định hướng hiệu ứng theo điểm/normal va chạm.
- Đóng gói hiệu ứng thành prefab dùng lại bằng **object pool** thay vì Instantiate/Destroy mỗi lần trúng đòn.
- Tách **va chạm gameplay** khỏi **va chạm hạt dùng cho hình ảnh**.
- Kiểm tra overdraw, texture, số lượng hạt, culling và kết quả trên URP/HDRP/Built-in.

## 1. Particle System mô phỏng điều gì?

Một Particle System quản lý nhiều phần tử có vòng đời riêng. Mỗi hạt có thể mang vị trí, vận tốc, màu, kích thước, rotation và tuổi. Unity phát hạt theo cấu hình; khi tuổi vượt `Start Lifetime`, hạt biến mất khỏi hệ.

```text
Gameplay event: va chạm
           |
           v
Particle System prefab
  ├── Emission      → sinh 10–18 hạt tại t = 0
  ├── Shape         → phân bố hướng ban đầu
  ├── Main          → lifetime, speed, simulation space
  ├── Color/Size    → sáng rồi mờ, to rồi nhỏ
  ├── Velocity/Noise→ hướng bay và độ ngẫu nhiên
  └── Renderer      → billboard/mesh và material
           |
           v
Camera nhìn thấy tia lửa; gameplay vẫn do hệ va chạm quyết định.
```

Đây là **hệ mô phỏng hình ảnh**, không tự thay thế hệ vật lý của nhân vật hay hệ gây sát thương. Một hạt chạm tường trong Particle System không đồng nghĩa một viên đạn gameplay đã gây damage, trừ khi bạn **chủ đích thiết kế** gameplay đọc kết quả đó và kiểm chứng đủ độ tin cậy.

### Hạt riêng lẻ và hệ phát hạt

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Particle** | Một tia lửa nhỏ | Có lifetime, color, position, velocity riêng. |
| **Emitter/Particle System** | Prefab tạo tia lửa khi va chạm | Quy định lúc nào, bao nhiêu và cách hạt xuất hiện. |
| **Module** | Emission, Shape, Noise | Nhóm quy tắc tác động lên hạt. |
| **Renderer/Material** | Billboard sáng màu vàng cam | Quyết định hình hạt và cách blend với cảnh. |
| **Prefab** | `ImpactSparks.prefab` | Cấu hình tái sử dụng trong scene và từ code. |
| **Pool** | 12 instance của prefab đã tạo sẵn | Giảm tạo/hủy GameObject trong lúc combat. |

## 2. Thiết kế từ tín hiệu gameplay và silhouette

Trước khi thay số trong Inspector, hãy mô tả hiệu ứng bằng **ba lớp thời gian**:

1. **Impact (0–0,08 s):** chớp sáng ngắn cho biết đã trúng mục tiêu.
2. **Motion (0,08–0,35 s):** tia lửa tỏa theo normal tiếp xúc, có hướng và mức phân tán.
3. **Fade (0,25–0,60 s):** tia lửa nhỏ/mờ dần; nếu cần, một làn khói mảnh còn lại lâu hơn.

Đối với game tốc độ cao, tín hiệu va chạm phải **nhận ra trong vài frame đầu**, không buộc người chơi nhìn một màn khói lớn mới biết đã trúng đòn. Độ sáng, hướng tỏa và màu giúp phân biệt **trúng giáp**, **trúng đất**, **đỡ đòn** hoặc **bị hạ gục**.

| Ý đồ | Quyết định thị giác | Cần tránh |
| --- | --- | --- |
| Tia lửa kim loại | Hạt ngắn, sáng, bay nhanh theo mặt tiếp xúc. | Kích thước quá lớn khiến giống vụ nổ. |
| Bụi đất | Nhiều hạt mờ, nở rộng chậm, có gravity nhẹ. | Dùng additive sáng như tia lửa. |
| Khói tồn dư | Hạt lớn dần, giảm alpha, di chuyển nhẹ theo gió. | Alpha chồng quá dày che mục tiêu. |
| Lửa trại | Emission liên tục, màu từ nóng đến nguội, chuyển động hướng lên. | Dùng một burst rồi tưởng rằng ngọn lửa sẽ cháy mãi. |
| Hiệu ứng heal | Hạt hướng vào/bao quanh nhân vật, màu rõ với UI. | Chỉ dựa màu để báo thành công khi cần hỗ trợ người chơi khó phân biệt màu. |

**Một hiệu ứng nhỏ, rõ ngữ nghĩa thường tốt hơn nhiều module được bật mà không có lý do.** Đánh giá hiệu ứng cả khi đứng yên và khi camera/nhân vật chuyển động.

## 3. Main và Emission: kiểm soát vòng đời, không chỉ số hạt

Trong Inspector, tạo **GameObject → Effects → Particle System** (tên menu có thể thay đổi theo phiên bản), sau đó kiểm tra các thông số cơ bản:

| Main | Công dụng | Chú ý |
| --- | --- | --- |
| **Duration** | Khoảng thời gian chạy của một chu kỳ hệ. | Không phải lifetime của từng hạt. |
| **Looping** | Lặp chu kỳ phát. | Tắt cho tia lửa một lần; bật cho khói/lửa liên tục. |
| **Start Lifetime** | Thời gian mỗi hạt tồn tại. | Hạt vẫn có thể sống sau khi hệ đã ngừng phát. |
| **Start Speed** | Vận tốc ban đầu theo hướng sinh hạt. | Kết hợp Shape và Gravity/Velocity/Force. |
| **Start Size / Rotation / Color** | Trạng thái ban đầu của mỗi hạt. | Có thể dùng random between two constants/curves để bớt đồng đều. |
| **Simulation Space** | Hạt di chuyển trong Local, World hoặc Custom space. | Ảnh hưởng khi emitter di chuyển sau lúc phát. |
| **Max Particles** | Giới hạn số hạt sống trong hệ. | Là một chốt an toàn, không phải “số hạt nên cố phát”. |
| **Play On Awake** | Tự phát khi GameObject hoạt động. | Với prefab impact dùng từ code, thường tắt. |
| **Stop Action** | Phản ứng khi hệ dừng hoàn toàn. | Có thể dùng Callback/Disable/Destroy tùy lifecycle; với pool phải tránh tự Destroy. |

Trong **Emission**:

- **Rate over Time:** số hạt trung bình phát mỗi giây; phù hợp lửa, mưa, khói liên tục.
- **Rate over Distance:** phát theo quãng đường emitter di chuyển; phù hợp vệt bụi bánh xe/chân chạy trong trường hợp được cấu hình đúng.
- **Bursts:** phát một số hạt ở thời điểm xác định trong chu kỳ; phù hợp chớp sáng, vụ nổ, impact.

### Ước lượng số hạt đang tồn tại

Với hệ phát ổn định và lifetime gần cố định:

```text
Số hạt sống trung bình ≈ Rate over Time × Lifetime

Ví dụ: 40 hạt/giây × 1,5 giây ≈ 60 hạt đang sống.
```

Đây là phép tính **ước lượng** khi hệ đã ổn định và không bị giới hạn bởi Max Particles. Burst, lifetime ngẫu nhiên, sub-emitter và các trạng thái stop có thể khiến số sống thực tế khác. Nếu 20 vụ nổ cùng diễn ra, đừng chỉ tính 60 hạt của **một** prefab rồi đánh giá toàn scene.

**Quy tắc đặt Max Particles:** chọn theo số lượng hạt **thật sự cần trong trường hợp nhiều hiệu ứng chồng lên nhau**, kiểm tra chất lượng khi đạt giới hạn. Đặt quá thấp làm hiệu ứng mất hạt; đặt cực cao không giải quyết nút nghẽn GPU do overdraw.

## 4. Shape, chuyển động và mô hình ngẫu nhiên có kiểm soát

**Shape** quyết định nơi hạt bắt đầu và hướng phát ban đầu. Một số dạng phổ biến:

| Shape | Khi dùng | Lưu ý định hướng |
| --- | --- | --- |
| **Cone** | Tia lửa, vòi phun, vệt khói có hướng. | Đặt trục local của emitter theo hướng muốn bắn. |
| **Sphere/Hemisphere** | Nổ tỏa tròn, phép thuật bao quanh mục tiêu. | Cân nhắc không phát vào bên trong mặt đất. |
| **Box** | Mưa/tuyết trong vùng, bụi theo dải. | Tránh phát ngoài vùng camera cần quan sát. |
| **Mesh / Skinned Mesh Renderer** | Hạt sinh trên bề mặt vật thể hoặc nhân vật. | Chi phí và độ chính xác phụ thuộc mesh, trạng thái rig/skin. |

Sau Shape, các module có thể thay đổi quỹ đạo:

- **Velocity over Lifetime:** thay đổi vận tốc theo từng trục theo tuổi hạt; có thể tạo quỹ đạo bay ra rồi chậm lại.
- **Force over Lifetime:** thêm gia tốc/lực theo thời gian, ví dụ gió thổi khói sang phải.
- **Limit Velocity over Lifetime:** giới hạn/làm chậm vận tốc để hạt không bay quá xa.
- **Noise:** làm chuyển động bớt đều, hợp với lửa/khói; không nên thêm cường độ mạnh cho tia lửa cần cảm giác va chạm dứt khoát.
- **Gravity Modifier (Main):** tạo xu hướng rơi, hữu ích với bụi và mảnh vụn.

**Ngẫu nhiên nên có giới hạn.** Chọn khoảng tốc độ/size/lifetime có lý do; nếu một tia lửa sống 0,1 s và hạt khác 6 s thì cùng một burst có thể mất sự thống nhất. Dùng hai giá trị hoặc curve cho mục tiêu rõ ràng, không bật tất cả random chỉ để “trông tự nhiên”.

## 5. Color, Size và Rotation over Lifetime: kể chuyện trong vài phần giây

Không nhất thiết dùng animation clip để mô tả một tia lửa nhỏ dần:

| Module | Cách chỉnh cho tia lửa va chạm | Tác dụng |
| --- | --- | --- |
| **Color over Lifetime** | Ban đầu vàng sáng/alpha cao, về cuối cam tối/alpha gần 0. | Tạo cảm giác nguội và biến mất. |
| **Size over Lifetime** | Curve từ khoảng 1 xuống 0. | Tia lửa teo dần thay vì biến mất đột ngột. |
| **Rotation over Lifetime** | Nhẹ nếu texture/mảnh vụn cần lăn xoay. | Tăng sự sống động, không cần cho chấm sáng tròn đều. |
| **Texture Sheet Animation** | Flipbook của ngọn lửa/khói nhiều frame. | Đổi hình particle theo tuổi; cần atlas đúng thứ tự frame. |
| **Trails** | Vệt sáng theo tia lửa bay nhanh. | Có thể tăng geometry và số pixel; chỉ bật khi cần nhìn rõ hướng. |

Khi kết hợp **Start Color** và **Color over Lifetime**, màu cuối thường được tính từ các thành phần theo cơ chế module; hãy kiểm tra kết quả thực trên material/shader. Nếu particle material dùng **additive blending**, thay alpha có thể cho cảm giác khác so với **alpha blended**; đừng chỉ nhìn curve mà suy ra độ mờ cuối cùng.

**Ví dụ tạo chiều sâu:** spark cần hạt nhỏ sáng và nhanh, còn smoke cần hạt to hơn, mờ hơn, sống lâu hơn. Tách chúng thành **hai Particle System con** sẽ dễ kiểm soát thời gian/Material hơn việc ép một hệ làm mọi thứ.

## 6. Local và World Space: lỗi phổ biến khi nhân vật di chuyển

Giả sử người chơi bị bắn rồi chạy sang bên phải ngay sau va chạm:

- **Local Space:** vị trí hạt được mô phỏng tương đối với hệ transform emitter; khi emitter di chuyển hoặc xoay, các hạt có thể dịch theo nó. Hợp với lửa gắn cố định trên vũ khí/đuốc.
- **World Space:** các hạt đã phát giữ quỹ đạo trong không gian thế giới khi emitter di chuyển. Hợp với tia lửa tại điểm va chạm hoặc bụi chân rơi lại phía sau.
- **Custom Space:** dùng Transform được chọn làm tham chiếu mô phỏng; hữu ích khi effect phải đi theo một vùng/đối tượng trung gian.

| Hiệu ứng | Simulation Space thường hợp lý |
| --- | --- |
| Tia lửa va chạm trên tường | **World**. |
| Lửa cháy gắn trên đầu vũ khí | **Local** hoặc hệ riêng theo vũ khí. |
| Bụi giày để lại khi chạy | **World**, emission có thể theo quãng đường. |
| Hiệu ứng năng lượng bao quanh nhân vật | **Local** nếu toàn bộ đám hạt cần đi cùng nhân vật. |

Ngoài Simulation Space còn có **Scaling Mode**: thay đổi scale của prefab/parent có thể ảnh hưởng kích thước hạt, hình phát hoặc cả hai tùy cấu hình. Để tái sử dụng effect trên nhiều prefab, thử các scale khác nhau hoặc giữ VFX root theo quy ước scale 1 và điều chỉnh thông số kích thước có chủ đích.

**Mẹo prefab:** hiệu ứng impact nên được spawn ở **world position** của va chạm và định hướng theo normal bề mặt. Không đặt tia lửa là child của viên đạn bị Destroy ngay khi va chạm, vì cùng lúc xóa đạn có thể khiến hạt biến mất trước khi chạy hết lifetime.

## 7. Renderer và material: ảnh đẹp nhưng vẫn phải phù hợp pipeline

Particle System Renderer quyết định cách mỗi hạt được vẽ:

| Render Mode | Cách dùng thường gặp | Lưu ý |
| --- | --- | --- |
| **Billboard** | Khói, lửa, bụi, chấm sáng luôn hướng về camera. | Các quad trong suốt có thể tạo overdraw lớn. |
| **Stretched Billboard** | Tia lửa/vệt tốc độ. | Chiều kéo dãn phụ thuộc vận tốc và thiết lập; dễ quá dài. |
| **Mesh** | Mảnh vỡ, lá, đá nhỏ có hình học thật. | Tốn vertex/mesh/material và có thể cần xử lý rotation/shadow phù hợp. |
| **Horizontal/Vertical Billboard** | Hiệu ứng mặt đất hoặc vệt hướng cố định. | Kiểm tra góc camera thay đổi. |

**Material và shader** phải tương thích với render pipeline thực:

- **URP:** dùng shader particle được URP hỗ trợ, ví dụ các biến thể Particle Unlit/Lit thích hợp; không mặc định shader Built-in sẽ hiện đúng sau khi chuyển pipeline.
- **HDRP:** chọn shader/material/feature hỗ trợ HDRP và cấu hình render phù hợp.
- **Built-in:** có lựa chọn particle shader truyền thống riêng; không gán nhầm material SRP rồi kỳ vọng nó tự chuyển.

**Alpha Blend** phù hợp khói mềm; **Additive** hay dùng cho tia lửa/phép thuật sáng; các blend mode khác tùy shader. Additive có thể làm vùng sáng bị cháy trắng khi nhiều hạt chồng lên nhau. Không nên bật bóng đổ hoặc nhận bóng cho mọi hạt nếu không có mục đích thị giác rõ.

### Cẩn thận với sorting, depth và camera

Nhiều hạt trong suốt có thể gặp lỗi **sorting** hoặc bị vật thể khác che theo depth; chỉnh Sorting Fudge, Sorting Layer/Order và queue chỉ khi hiểu pipeline đang dùng. Nếu muốn tia lửa không xuyên qua tường, hãy kiểm tra origin/normal va chạm, depth test và hướng phát trước khi thử tắt depth test. Với game split-screen hoặc camera cinematic, kiểm tra hiệu ứng trên **từng camera**, không mặc định camera chính luôn là góc nhìn cần tối ưu.

## 8. Collision, Triggers và Sub Emitters: dùng đúng trách nhiệm

**Particle System → Collision** cho phép hạt phản ứng với bề mặt (ví dụ tia lửa nảy nhẹ), có các chế độ như **Planes/World**, chất lượng kiểm tra và các tham số dampen, bounce, lifetime loss tùy cấu hình.

**Particle System → Triggers** cho phép phát hiện hạt ở trong/ngoài vùng Collider được chọn và xử lý theo chính sách. **Sub Emitters** có thể phát hạt phụ tại mốc như khi sinh, chết hoặc va chạm; ví dụ tia lửa biến mất rồi tạo một chấm khói nhỏ.

| Nhu cầu | Nên dùng gì? | Lưu ý |
| --- | --- | --- |
| Tia lửa nảy khỏi tường | Particle Collision nếu hiệu ứng thật sự cần. | Phát sinh chi phí kiểm tra nhiều hạt; đo trên thiết bị đích. |
| Tia lửa chết tạo khói | Sub Emitter, loại Death/Collision phù hợp. | Tăng số hệ và hạt sống đồng thời. |
| Viên đạn gameplay gây sát thương | Collider/Rigidbody/raycast của hệ chiến đấu. | Không phụ thuộc việc hạt có va chạm thành công. |
| Khi hạt chạm vùng đặc biệt, đổi trạng thái VFX | Particle Trigger/Collision callback có kiểm soát. | Không dùng callback hiển thị để thay nguồn sự thật gameplay một cách vô ý. |

Khi bật **Send Collision Messages** cho Particle System, Unity có thể gọi callback `OnParticleCollision` theo điều kiện hỗ trợ; nếu cần danh sách sự kiện tiếp xúc cụ thể, có thể truy vấn qua API tương ứng. Đây **khác** với `OnCollisionEnter` của Rigidbody 3D. Chỉ dùng collision hạt khi người chơi thật sự nhìn thấy lợi ích: một burst tia lửa ngắn có thể không cần kiểm tra va chạm cho từng chấm sáng.

Sub Emitters có thể giúp dựng VFX phong phú hơn nhưng dễ làm phình **tổng hạt phát**: một burst 20 tia lửa mà mỗi hạt sinh thêm 5 hạt khói sẽ có khả năng tạo thêm khoảng 100 hạt con, tùy quy tắc kích hoạt thực tế.

## 9. Dựng prefab ImpactSparks từng bước

Để có một hiệu ứng nhỏ, dễ kiểm soát, tạo prefab **`ImpactSparks.prefab`** trong dự án thực hành. Không cần sẵn một bộ asset phức tạp; chỉ cần particle material tương thích pipeline của dự án.

| Module/thuộc tính | Giá trị khởi đầu gợi ý | Lý do |
| --- | --- | --- |
| **Main → Duration** | 0,25 giây | Một đợt phát rất ngắn. |
| **Main → Looping** | Off | Hiệu ứng chỉ chạy một lần. |
| **Main → Play On Awake** | Off | Để gameplay chủ động phát. |
| **Main → Start Lifetime** | Random 0,25–0,55 giây | Tia lửa tồn tại ngắn, không che cảnh. |
| **Main → Start Speed** | Random 2–5 đơn vị/giây | Tia lửa tỏa nhanh. |
| **Main → Start Size** | Random 0,035–0,08 đơn vị | Hạt nhỏ, cần điều chỉnh theo scale scene. |
| **Main → Simulation Space** | World | Hạt không bị kéo theo emitter sau khi phát. |
| **Main → Max Particles** | 128 | Giới hạn có dư cho một burst. |
| **Emission → Rate over Time** | 0 | Không tự phát liên tục. |
| **Emission → Burst** | Tại 0 giây, ngẫu nhiên 10–18 hạt | Một cú impact rõ ràng. |
| **Shape → Cone** | Angle khoảng 25–35°, radius khoảng 0,02 | Tỏa tương đối theo pháp tuyến va chạm. |
| **Color over Lifetime** | Vàng sáng → cam/alpha thấp | Hạt nguội dần. |
| **Size over Lifetime** | Đầu gần 1, cuối về 0 | Biến mất mềm. |
| **Renderer** | Billboard/Stretched Billboard với particle material | Hiển thị theo phong cách đã chọn. |

**Các bước thao tác:**

1. Tạo Particle System, đặt tên `ImpactSparks`. Tắt Looping/Play On Awake, đặt các giá trị Main và Emission.
2. Bật Shape Cone theo trục local +Z của prefab; kiểm tra mũi hướng bằng Scene View và một tia normal thử.
3. Thêm Color/Size over Lifetime; không bật Noise, Collision hoặc Trails ngay. Đầu tiên xem hiệu ứng cơ bản có rõ không.
4. Tạo material particle tương thích URP/HDRP/Built-in đang dùng; gán vào Particle System Renderer. Chọn blending có chủ đích.
5. Play hiệu ứng bằng nút preview/Play Mode; quan sát từ khoảng cách camera thật, không chỉ zoom sát trong Scene View.
6. Kéo GameObject vào Project để tạo prefab. Giữ **Looping = Off**, **Play On Awake = Off** để dùng với pool ở mục sau.
7. Thử đặt 5–10 effect cạnh nhau, chụp screenshot. Nếu vùng sáng che người chơi hoặc chi phí cao, giảm số hạt/kích thước/brightness trước khi thêm module.

**Đây là thông số điểm xuất phát**, không phải chuẩn cho mọi scale. Nếu một đơn vị Unity trong game không tương đương một mét hoặc camera ở rất xa, Start Size 0,05 có thể quá nhỏ; hãy điều chỉnh theo **kích thước trên màn hình** và khả năng đọc combat.

## 10. Ví dụ C#: phát hiệu ứng đúng điểm va chạm bằng pool

Instantiate/Destroy một prefab mỗi hit có thể tạo thêm công việc CPU, allocation và spike dọn bộ nhớ khi combat dày. Với effect dùng lặp lại, một **pool cố định** là cách đơn giản để tái sử dụng Particle System.

Tạo file **`ImpactParticlePool.cs`** và gắn lên một GameObject `VfxPool` trong scene:

```csharp
using UnityEngine;

public sealed class ImpactParticlePool : MonoBehaviour
{
    [SerializeField] private ParticleSystem effectPrefab;
    [SerializeField, Range(1, 64)] private int capacity = 12;
    [SerializeField, Min(0f)] private float surfaceOffset = 0.02f;

    private ParticleSystem[] systems;

    private void Awake()
    {
        if (effectPrefab == null)
        {
            Debug.LogError("[VFX_PREFAB_MISSING]", this);
            enabled = false;
            return;
        }

        systems = new ParticleSystem[capacity];
        for (int i = 0; i < systems.Length; i++)
        {
            // Tạo sẵn trong giai đoạn khởi tạo scene.
            ParticleSystem ps = Instantiate(effectPrefab, transform);

            var main = ps.main;
            main.loop = false;
            main.playOnAwake = false;
            main.stopAction = ParticleSystemStopAction.None;

            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            systems[i] = ps;
        }
    }

    public bool TryPlay(Vector3 worldPoint, Vector3 worldNormal)
    {
        if (!isActiveAndEnabled || systems == null)
            return false;

        Vector3 normal = worldNormal.sqrMagnitude > 0.000001f
            ? worldNormal.normalized : Vector3.up;

        for (int i = 0; i < systems.Length; i++)
        {
            ParticleSystem ps = systems[i];
            if (ps == null || ps.IsAlive(true))
                continue;

            // Prefab phát theo +Z; quay trục đó theo pháp tuyến.
            ps.transform.SetPositionAndRotation(
                worldPoint + normal * surfaceOffset,
                Quaternion.LookRotation(normal));

            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            ps.Play(true);
            return true;
        }

        // Pool đầy: bỏ bớt VFX, không ảnh hưởng sát thương gameplay.
        return false;
    }

    private void OnDisable()
    {
        if (systems == null)
            return;

        foreach (ParticleSystem ps in systems)
        {
            if (ps != null)
                ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
        }
    }
}
```

**Vì sao giữ một pool sống trong scene?** Một viên đạn có thể bị Destroy ngay sau va chạm nhưng tia lửa vẫn phải tiếp tục phát. `VfxPool` là GameObject độc lập, không đặt dưới đạn. Với hiệu ứng không loop, `IsAlive(true)` cho biết hệ/hạt con còn hoạt động hay không; slot chỉ được dùng lại khi effect cũ đã kết thúc.

**Giới hạn có chủ đích:** `capacity = 12` nghĩa là tối đa 12 effect hoạt động đồng thời trong pool; vượt giới hạn thì **bỏ qua phản hồi hình ảnh**, không tạo burst thứ 13. Nếu gameplay cần nhiều hơn, hãy đo cao điểm và tăng dung lượng có kiểm soát. Đoạn này không dùng policy ưu tiên thay thế effect cũ hoặc pool mở rộng tự động; với bản phát hành lớn, một VFX service có thể quản lý nhiều loại prefab/budget.

### Script gọi từ va chạm Rigidbody 3D

Tạo file **`ImpactOnCollision3D.cs`** trên vật thể có Collider và tương tác va chạm 3D phù hợp:

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class ImpactOnCollision3D : MonoBehaviour
{
    [SerializeField] private ImpactParticlePool pool;
    [SerializeField, Min(0f)] private float minImpactSpeed = 1f;
    [SerializeField, Min(0f)] private float visualCooldown = 0.05f;

    private float lastEffectAt = float.NegativeInfinity;

    private void OnCollisionEnter(Collision collision)
    {
        if (pool == null || collision.contactCount == 0)
            return;

        if (collision.relativeVelocity.sqrMagnitude
            < minImpactSpeed * minImpactSpeed)
            return;

        if (Time.time - lastEffectAt < visualCooldown)
            return;

        ContactPoint contact = collision.GetContact(0);
        if (pool.TryPlay(contact.point, contact.normal))
            lastEffectAt = Time.time;
    }
}
```

**Thiết lập scene:** vật có Collider không trigger và ít nhất một Rigidbody tham gia tương tác theo quy tắc Physics 3D; layer collision matrix phải cho phép va chạm. Gán `VfxPool` vào field `pool`. Kiểm tra Contact Normal thực tế với vật/bề mặt và góc nhìn đang dùng; nếu tia lửa hướng sai, xem trục prefab và dấu của normal trước khi đổi thuật toán.

Trong game có raycast/đạn hitscan, **không cần đợi `OnCollisionEnter`**: hệ chiến đấu có thể gọi `pool.TryPlay(hit.point, hit.normal)` ngay sau khi một `Physics.Raycast` hợp lệ. Đây là ví dụ phân tách **nguồn phát sự kiện** khỏi **dịch vụ trình bày**. Mã va chạm ở trên **không quyết định damage**, nên dù pool đầy và trả `false`, HP/đòn đánh vẫn phải do hệ gameplay xử lý đúng.

## 11. Phối hợp VFX với âm thanh, UI và trạng thái gameplay

Một hit có thể tạo nhiều phản hồi:

```mermaid
flowchart LR
    C["Combat xác nhận hit"] --> G["Gameplay: damage / trạng thái"]
    C --> V["VfxPool.TryPlay(point, normal)"]
    C --> A["Audio: tiếng chạm"]
    C --> U["UI: số damage / hit marker"]
    G --> D["Health / death event"]
```

**Sự kiện dùng chung nên mang dữ liệu cần thiết**, chẳng hạn:

| Dữ liệu | Dùng cho |
| --- | --- |
| `worldPoint` | Đặt Particle System đúng vị trí. |
| `worldNormal` | Hướng tia lửa/decal theo bề mặt. |
| `surfaceType` | Chọn tia lửa kim loại, bụi đất hoặc giọt nước. |
| `damageAmount` | Popup số sát thương hoặc biến thể hit mạnh. |
| `target/source` | Phản hồi đúng player, camera và nguồn âm thanh. |

Không bắt `HealthState` phải biết tên Particle System prefab hay AudioClip. Hệ gameplay phát ra kết quả có cấu trúc; VFX/Audio/UI là subscriber hoặc được điều phối qua presentation service. Với local multiplayer, phản hồi trên HUD và camera phải gắn đúng player; không mặc định `Camera.main` là nguồn nhận hiệu ứng duy nhất.

**Quan trọng về pooling:** nếu pool VFX được đặt trong scene và scene bị unload, các effect trong pool cũng biến mất. Đó có thể là chính sách đúng. Nếu cần hiệu ứng sống qua scene transition, phải đưa chúng vào một manager có vòng đời rõ và xử lý cleanup; không dùng `DontDestroyOnLoad` cho mọi particle prefab không có kế hoạch.

## 12. Tối ưu CPU, GPU, overdraw và bộ nhớ

Chi phí VFX có thể đến từ nhiều phía:

| Nguồn chi phí | Dấu hiệu | Hướng tối ưu |
| --- | --- | --- |
| **CPU simulation** | Nhiều particle systems/sub-emitters, collision, noise và update đắt. | Giảm số hệ hoạt động, module không cần, collision quality; kiểm tra CPU Profiler. |
| **GPU fragment/overdraw** | Khói/additive quad lớn chồng nhiều lớp làm GPU time tăng khi camera nhìn thẳng. | Giảm diện tích màn hình, số lớp, opacity, kích thước và số hạt. |
| **GPU vertex/trails/mesh** | Nhiều trails hoặc mesh particles có hình học đáng kể. | Giảm trail geometry, mesh complexity và lifetime. |
| **Instantiate/Destroy & GC** | Spike CPU khi combat đông đúc. | Pool effect phù hợp, không tạo/destroy mỗi hit. |
| **Texture/bandwidth** | Atlas lớn, shader nhiều texture samples, blending nhiều lớp. | Mipmap/compression/phân tầng VFX theo thiết bị. |
| **Lights/shadows** | Hạt hoặc hệ đèn của VFX tạo thêm lighting/shadow work. | Không dùng dynamic light cho mọi tia lửa; giới hạn số light quan trọng. |
| **Off-screen work** | Hệ tiếp tục phát ở ngoài camera. | Xem culling/stop policy, tầm nhìn và vòng đời hệ. |

### Vì sao ít hạt chưa chắc rẻ?

Giả sử một màn hình 1920×1080 có khói che khoảng **25% diện tích**, trung bình **4 lớp transparent quad** phủ cùng vùng:

```text
Pixel màn hình              = 1920 × 1080 = 2.073.600
Pixel vùng khói (ước tính)  = 2.073.600 × 25% = 518.400
Lượt phủ ước lượng          = 518.400 × 4 = 2.073.600
```

Đây là **ước lượng số lượt phủ theo diện tích và số lớp**, không phải số fragment shader invocations thực tế do GPU còn early-Z, culling, blending và kiến trúc riêng. Nó giải thích vì sao **10 hạt rất lớn** có thể đắt hơn **100 hạt nhỏ**. Giảm `Max Particles` chỉ có ích khi đó thật sự là nguồn chi phí; không tự sửa overdraw do từng quad quá lớn.

### Cách lập ngân sách theo nền tảng

- Xác định FPS mục tiêu: **30 FPS ≈ 33,33 ms/frame**, **60 FPS ≈ 16,67 ms/frame**.
- Đo **baseline** của scene khi tắt VFX đang thử.
- Bật hiệu ứng trong ca nặng nhất hợp lý, ví dụ 10 impact đồng thời và khói môi trường.
- Ghi **CPU/GPU frame time**, số hệ/hạt sống, overdraw và memory trên Player.
- Tạo mức **Low/Medium/High** bằng giảm emission/burst/lifetime, bỏ Collision/Sub Emitters/Trails hoặc dùng material đơn giản hơn, nhưng vẫn giữ một tín hiệu va chạm rõ ràng.

Ví dụ **số liệu giả định để luyện phân tích**: baseline GPU p95 là 12,3 ms, với 10 impact đồng thời tăng lên 14,0 ms. Chênh lệch quan sát là **1,7 ms**. Muốn giữ dự phòng 2 ms ở 60 FPS, ngưỡng GPU p95 đặt ra là **14,67 ms**; cấu hình đo này đạt ngưỡng đó nhưng chỉ còn khoảng **0,67 ms** tới ngưỡng dự phòng, cần thử cảnh nặng khác và kiểm tra CPU trước khi chốt.

Không cộng dồn nhiều ca benchmark độc lập như thể tất cả hiệu ứng luôn xuất hiện cùng một lúc. Nếu hệ thời tiết, vụ nổ và lửa trại thực sự hoạt động đồng thời trong game, hãy tạo **một ca tải kết hợp riêng** và đo lại.

### Particle System hay Visual Effect Graph?

**Particle System (Shuriken)** phù hợp nhiều hiệu ứng 2D/3D, đặc biệt khi bạn cần thao tác nhanh bằng Inspector, callback và tương tác gameplay ở quy mô vừa. **Visual Effect Graph** hướng tới các hệ mô phỏng GPU lớn trên những render pipeline/API/thiết bị được hỗ trợ; có thể hữu ích khi cần số lượng hạt rất cao, nhưng quy trình authoring, tính tương thích và khả năng đọc dữ liệu hạt từ CPU khác Particle System.

Không nên kết luận VFX Graph **luôn nhanh hơn** chỉ vì xử lý trên GPU. Với một cú hit 15 hạt, overhead và tính đơn giản của Particle System có thể hợp lý hơn. Khi chọn VFX Graph, cần kiểm tra **phiên bản package, URP/HDRP, graphics API và thiết bị đích** trước khi chuyển pipeline.

## 13. Debug và kiểm thử trong Editor/Player

### Khi hiệu ứng không xuất hiện

Kiểm tra theo thứ tự:

1. **GameObject/ParticleSystem có active và được Play không?** Prefab impact cố ý tắt Play On Awake.
2. **Emission có Burst không?** Nếu Rate over Time = 0 và không có Burst, Play vẫn có thể không thấy hạt.
3. **Main lifetime/size/Max Particles có hợp lý không?** Lifetime quá ngắn hoặc Max Particles = 0 khiến hiệu ứng khó quan sát.
4. **Simulation Space, Shape, Transform và hướng normal** có đặt hạt ngoài camera hoặc nằm trong tường không?
5. **Renderer và Material** có tương thích URP/HDRP/Built-in, alpha, HDR, depth test và sorting không?
6. **Culling Mask/Layer, camera clipping planes và Scene View/Game View** có hiển thị đúng các hạt không?
7. Nếu phát bằng code, **prefab và pool reference** đã gán, pool có slot còn trống không, object có bị disable/destroy ngay không?

### Khi chỉ lỗi trong Player

Kiểm tra build target, render pipeline asset/quality, shader stripping/variants, texture compression, camera, GPU feature support và thời gian tải effect. Shader hồng hoặc hạt biến mất sau build là dấu hiệu cần xem **material/shader compatibility và build log**, không chỉ tăng Emission Rate.

Khi nghi ngờ ngẫu nhiên gây khó tái hiện, có thể điều khiển **random seed** của Particle System trong bài test và giữ nguyên camera/điều kiện; không suy từ một lượt Play. Đừng bật log cho mọi hạt ở bản phát hành. Dùng **Unity Profiler (CPU/GPU)**, **Frame Debugger** để xem draw/pass, và **GPU capture** khi cần phân tích overdraw/shader. Frame Debugger giúp xem lệnh render, **không tự đo chính xác chi phí GPU bằng mili giây**.

### Ma trận thử nhanh

| Ca | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| A | Phát 1 impact lên tường | Tia lửa xuất hiện đúng world point và tỏa theo normal. |
| B | Emitter/viên đạn di chuyển ngay sau hit | Hạt World Space không bị kéo theo đạn. |
| C | 12 impact đồng thời, pool capacity 12 | Tối đa 12 effect chạy; không Instantiate giữa combat. |
| D | Impact thứ 13 khi tất cả slot còn sống | Pool từ chối VFX mới, gameplay không mất damage. |
| E | Disable pool giữa khi hạt đang bay | Các hệ dừng/clear theo chính sách; không phát sinh callback lỗi. |
| F | Nhìn effect qua nhiều góc camera | Không mất sáng hoặc sorting bất ngờ; dễ nhận biết hit. |
| G | Thử Low quality/mobile Player | GPU/CPU trong ngân sách, tín hiệu hit vẫn rõ. |
| H | Reload scene nhiều lần | Không có instance pool còn sót hoặc giữ resource không mong muốn. |

## 14. Bài thực hành: tia lửa kim loại và khói nhẹ

**Đề bài:** tạo một scene `ParticleImpactLab` có mặt sàn, tường, một quả cầu mang Rigidbody 3D và một khu vực bắn raycast (tùy chọn). Mỗi va chạm đủ mạnh làm phát tia lửa trong **0,6 giây trở xuống**, không thay đổi kết quả va chạm gameplay. Khi có 12 va chạm gần đồng thời, hệ thống không phát sinh Instantiate ngoài lúc khởi tạo pool.

**Dữ kiện khởi đầu:**

- `ImpactSparks.prefab`: non-loop, burst 10–18 hạt ở t = 0; lifetime 0,25–0,55 s; Start Speed 2–5; size 0,035–0,08; World Space.
- `ImpactParticlePool`: capacity 12, surfaceOffset 0,02.
- `ImpactOnCollision3D`: minImpactSpeed 1 đơn vị/giây, visualCooldown 0,05 s.
- Target: thử ít nhất một lượt ở **60 FPS** trên thiết bị đích, rồi thử ở quality thấp hơn.

### Các bước thực hiện

1. Tạo scene và cấu hình Particle System theo mục 9; lưu prefab.
2. Tạo `VfxPool` trong scene, gắn script `ImpactParticlePool` và gán prefab `ImpactSparks`.
3. Gắn `ImpactOnCollision3D` lên Sphere có Rigidbody và Collider, gán pool; dùng tường có Collider không trigger để tạo va chạm.
4. Thử ở tốc độ thấp hơn ngưỡng 1 và cao hơn ngưỡng 1; kiểm tra effect chỉ xuất hiện khi đạt điều kiện.
5. Quan sát khi viên đạn/quả cầu đổi hướng hoặc bị Destroy sau hit. Vì VFX nằm ở pool độc lập và mô phỏng World Space, hạt không phải biến mất theo vật thể gây va chạm.
6. Tạo một Particle System **Smoke** riêng nếu muốn: dùng alpha blending, hạt lớn hơn, lifetime dài hơn, movement chậm và ít hạt. Chỉ bật Sub Emitter sau khi phiên bản spark cơ bản đã đạt yêu cầu.
7. Tạo nhiều lần va chạm trong khoảng ngắn để thử pool capacity, quan sát quy tắc **bỏ VFX khi đầy**, không để code gameplay phụ thuộc vào `TryPlay` trả true.
8. Dùng Profiler và ảnh chụp cùng camera để so sánh: Spark-only, Spark + Smoke, phiên bản Low. Ghi GPU/CPU frame time nếu có số liệu, số Particle Systems còn sống và lỗi hình ảnh.

### Phiếu kết quả tự ghi

| Cấu hình | Burst và lifetime | Camera/cảnh thử | GPU p95 / CPU p95 | Khả năng đọc hit |
| --- | --- | --- | --- | --- |
| Spark-only | 10–18; 0,25–0,55 s | Một va chạm | Tự đo | Tự ghi |
| Spark + Smoke | Ghi cả hai hệ | Nhiều va chạm | Tự đo | Tự ghi |
| Low | Burst/lifetime giảm có chủ đích | Cùng cảnh nhiều va chạm | Tự đo | Tự ghi |

**Tự đối chiếu:** Spark-only phải rõ điểm và hướng va chạm; thêm Smoke chỉ hợp lệ nếu giúp đọc kết quả, không che mục tiêu. Khi pool đầy, phản hồi có thể bị lược bỏ nhưng logic gameplay vẫn đúng. Mọi giá trị GPU/CPU phải **lấy từ Player/thí nghiệm thực**, không tự điền số giả định làm kết quả đo.

**Bài tập mở rộng:** tạo biến thể `ImpactWood` dùng bụi/mảnh gỗ thay tia lửa, thêm enum/material surface type từ hit data của CombatService. Một bộ phân phối VFX chọn prefab phù hợp nhưng giữ **cùng API yêu cầu hiệu ứng**; không biến Particle System thành nơi quyết định vũ khí gây bao nhiêu sát thương.

## 15. Sai lầm thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Bấm Play nhưng không có hạt | Play On Awake off, Emission Rate = 0 mà Burst chưa cấu hình, size/lifetime quá nhỏ. | Kiểm tra Main, Emission, Renderer và thử Burst đơn. |
| Tia lửa bị kéo theo đạn | Simulation Space = Local hoặc VFX là child của đạn. | Dùng World Space và pool độc lập. |
| Hạt bay vào trong tường | Prefab/Shape không cùng trục normal hoặc điểm spawn quá sâu. | Kiểm tra normal, hướng +Z, surfaceOffset và cone angle. |
| Va chạm có damage nhưng không có VFX | Pool thiếu reference/hết slot hoặc material không hiển thị. | Tách kiểm tra gameplay hit khỏi TryPlay và render. |
| Khói che cả màn hình | Quad lớn, alpha dày, nhiều lớp overdraw. | Giảm kích thước, emission, lifetime, số lớp và opacity. |
| FPS tụt khi nhiều hit | Instantiate/Destroy, CPU simulation, particle collision hoặc GPU overdraw. | Pool, giảm module/hạt/diện tích, profile để xác định nút nghẽn. |
| Effect dừng ngay khi đạn bị Destroy | Particle System nằm dưới hierarchy đạn. | Dùng VFX manager có vòng đời độc lập. |
| Shader hồng trên URP/HDRP | Material dùng shader khác pipeline hoặc variant build thiếu. | Dùng shader particle đúng pipeline, kiểm tra Player. |
| Sau reload scene còn hiệu ứng “ma” | Manager persistent không cleanup hoặc callback cũ còn chạy. | Xác định scene ownership, stop/destroy đúng vòng đời. |
| Hạt nảy không đúng | Particle Collision config/planes/world/quality hoặc collider layer sai. | Kiểm tra chỉ khi thật sự cần particle collision, không lẫn Rigidbody collision. |
| Spark trông đẹp trong Scene View nhưng không thấy khi chơi | Camera quá xa, HDR/exposure, UI/cảnh lấn át. | Quan sát Game View/Player cùng camera và art direction thực. |

## 16. Tự kiểm tra

1. `Start Lifetime` khác `Duration` của Particle System thế nào?
2. Khi nào chọn **Bursts** thay vì **Rate over Time**?
3. Vì sao một effect impact nên ưu tiên **World Simulation Space** và không nằm dưới đạn bị Destroy?
4. `Color over Lifetime` và `Size over Lifetime` giúp thể hiện giai đoạn nào của tia lửa?
5. Vì sao 10 hạt transparent lớn có thể tốn GPU hơn 100 hạt nhỏ?
6. Particle Collision và `OnCollisionEnter` của Rigidbody khác nhau về trách nhiệm nào?
7. Khi pool 12 effect đã đầy, hành động nào an toàn cho hệ gameplay?
8. Vì sao không nên bật Sub Emitters, Trails, Lights và Collision cho mọi Particle System?
9. Khi chuyển từ Built-in sang URP, phải xác minh điều gì về Particle Renderer/Material?
10. Với 40 hạt/giây, lifetime 1,5 s, số hạt sống trung bình ước tính là bao nhiêu trong hệ phát ổn định không bị cap?

**Gợi ý tự đối chiếu:**

1. Lifetime là thời gian **một hạt tồn tại**; Duration là độ dài **một chu kỳ của hệ phát**.
2. Bursts dùng cho sự kiện ngắn như impact/nổ; Rate over Time cho lửa/khói/mưa phát liên tục.
3. Để hạt đã phát không bị kéo theo/biến mất cùng đạn; cần parent có vòng đời độc lập.
4. Giai đoạn tỏa sáng, nguội dần và biến mất sau cú hit.
5. Overdraw và số pixel/lớp được shader/blending xử lý có thể lớn hơn nhiều; số hạt không phải chỉ số GPU duy nhất.
6. Particle Collision xử lý đường đi/hình ảnh hạt; Rigidbody collision thuộc hệ vật lý gameplay 3D theo luật tương tác collider.
7. **Bỏ bớt VFX** hoặc áp chính sách ưu tiên có kiểm soát, **không bỏ damage**.
8. Các module đó có thêm chi phí CPU/GPU, phức tạp hóa trạng thái và đôi khi không tăng độ rõ.
9. Shader particle phải tương thích pipeline và render settings; kiểm tra blend/depth/sorting/camera cùng build target.
10. Khoảng `40 × 1,5 = 60` hạt sống trung bình, chưa kể Burst/sub-emitter.

**Kết luận:** thiết kế hiệu ứng bằng Particle System bắt đầu từ **tín hiệu gameplay cần truyền đạt**, rồi mới chọn module và texture/material để hiện thực hóa. Tách VFX khỏi nguồn sự thật gameplay, dùng World/Local Space đúng ngữ cảnh, tái sử dụng prefab qua pool, và đánh giá chi phí dựa trên **số hạt, diện tích phủ, overdraw, CPU/GPU frame time** trên Player của thiết bị đích. Một hiệu ứng đơn giản, đúng lúc và rõ ràng thường tốt hơn một hiệu ứng phức tạp nhưng làm người chơi mất thông tin.
