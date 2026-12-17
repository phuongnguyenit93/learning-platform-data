# Tối ưu số collider, collision matrix và bước mô phỏng

> **Chương:** Tối ưu CPU  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một level Unity chứa 150 thùng đổ xuống sàn, hàng trăm cành cây trang trí có Collider, projectile và vùng trigger phát hiện người chơi. Khi game bị tụt khung hình, đội phát triển thử xóa bớt Collider hoặc tăng `Fixed Timestep`. FPS có thể cải thiện, nhưng đạn xuyên tường, người chơi đi qua vật cản hoặc va chạm bị phát hiện chậm. **Tối ưu vật lý phải giữ đúng quy tắc gameplay**, không chỉ giảm con số trong Profiler.

Bài học này tập trung vào ba đòn bẩy có quan hệ chặt chẽ:

1. **Giảm hoặc đơn giản hóa Collider** không cần tham gia va chạm;
2. **Collision matrix** chỉ cho các nhóm layer thật sự cần tương tác;
3. **Bước mô phỏng vật lý** cân bằng độ chính xác, độ ổn định và chi phí CPU.

Bạn sẽ dựng một bài thử 3D dùng `Rigidbody` và `BoxCollider`, đo số lần `FixedUpdate`, thử giới hạn cặp layer trong **Physics Layer Collision Matrix** và xem CPU Profiler trước/sau. Một phần riêng giải thích các API tương ứng của **Physics 2D** để tránh nhầm hệ 3D với `Rigidbody2D`, `Collider2D` và `Physics2D`.

## 1. Kết quả học tập

Hoàn thành bài, bạn có thể:

1. Mô tả những bước cơ bản của một lượt vật lý: phát hiện cặp có khả năng va chạm, kiểm tra hình dạng và giải contact/ràng buộc.
2. Phân biệt **Collider**, **Trigger**, **Rigidbody**, **static/kinematic/dynamic body** trong hệ vật lý 3D và 2D.
3. Xác định Collider nào thật sự cần cho gameplay; lựa chọn primitive, compound collider, Tilemap/CompositeCollider2D hoặc mesh collider đúng ngữ cảnh.
4. Cấu hình **Physics Layer Collision Matrix** và **Physics 2D Layer Collision Matrix** để bỏ những cặp tương tác không có ý nghĩa.
5. Hiểu sự khác nhau giữa **collision matrix**, **LayerMask của physics query**, `Physics.IgnoreCollision` và kiểm tra layer trong callback.
6. Giải thích tác dụng của `Time.fixedDeltaTime` và `Time.maximumDeltaTime` đối với tần suất `FixedUpdate`, physics cost và sự ổn định mô phỏng.
7. Đo thời gian CPU trong **Physics/Physics2D**, nhận biết chi phí callback script, contacts, FixedUpdate và trường hợp CPU chỉ đang chờ GPU/VSync.
8. Thiết kế thử nghiệm A/B giữ nguyên thiết bị, camera, số vật thể và kịch bản, đồng thời kiểm tra không có lỗi va chạm mới.
9. Tránh tối ưu sai như bỏ collider gameplay, đặt timestep quá lớn hoặc tăng solver quality khi chưa có bằng chứng.
10. Tạo bảng kiểm nghiệm có số đo và checklist trước khi đưa thay đổi vào bản build.

## 2. Vì sao Collider có thể làm CPU tăng?

### 2.1. Chu trình vật lý, ở mức cần biết để tối ưu

Một bước mô phỏng vật lý 3D thường bao gồm các loại công việc sau, tùy loại body và cấu hình:

```mermaid
flowchart LR
    A["Cập nhật transform và trạng thái Rigidbody"] --> B["Broadphase: tìm cặp có khả năng giao nhau"]
    B --> C["Layer filtering và điều kiện loại trừ"]
    C --> D["Narrowphase: kiểm tra hình dạng thật"]
    D --> E["Tạo contact / trigger events"]
    E --> F["Solver: xử lý contact và constraint"]
    F --> G["Cập nhật Rigidbody / gửi callbacks"]
```

Đây là sơ đồ khái niệm, không khẳng định thứ tự nội bộ tuyệt đối của mọi phiên bản PhysX/Unity. Unity có thể tối ưu bằng sleeping, islands, caching, job scheduling và các bộ lọc trước khi xử lý sâu.

- **Broadphase:** loại phần lớn cặp vật thể ở xa nhau bằng cấu trúc dữ liệu không gian, thường dựa trên bounding volume.
- **Narrowphase:** kiểm tra hình học cụ thể của những cặp còn có thể tiếp xúc.
- **Contact solver:** tính phản ứng để vật cứng không xuyên nhau theo thiết lập solver, vận tốc và constraints.
- **Trigger:** có thể tạo thông báo overlap nhưng không giải phản ứng contact vật lý giống collider không phải trigger.
- **Callbacks:** `OnCollisionEnter/Stay/Exit` hoặc `OnTriggerEnter/Stay/Exit` chạy logic của game khi sự kiện phù hợp xảy ra.

**Bẫy suy luận:** với \(N\) Collider, số cặp lý thuyết tối đa là \(N(N-1)/2\), nhưng **không** có nghĩa Unity kiểm tra tất cả cặp ở narrowphase mỗi fixed step. Broadphase, layer filtering và trạng thái ngủ giúp loại nhiều cặp. Vì vậy tăng collider từ 100 lên 200 không cho phép suy CPU tự động tăng bốn lần.

### 2.2. Collider không đồng nghĩa với contact

| Đối tượng | Có Collider? | Có Rigidbody? | Kết quả cần cân nhắc |
| --- | --- | --- | --- |
| Tường cố định | Có | Không | Collider tĩnh; phù hợp nếu tường không di chuyển. |
| Thùng rơi | Có | Dynamic Rigidbody | Tham gia mô phỏng, contact và solver khi cần. |
| Cửa di động có vật lý điều khiển | Có | Kinematic/Dynamic tùy thiết kế | Chọn cách điều khiển và tương tác hợp lý. |
| Vùng nhận vật phẩm | Trigger Collider | Có Rigidbody ở ít nhất một phía theo quy tắc sự kiện 3D tương ứng | Có overlap events, nhưng không đẩy Player như tường. |
| Lá/cỏ chỉ để vẽ | Thường **không cần** | Không | Không nên thêm collider nếu không tham gia gameplay. |
| Mesh VFX trong suốt | Thường **không cần** | Không | Đừng để collider theo prefab chỉ vì có MeshRenderer. |

Đối với static collider, Unity thường không tính phần tích phân vận tốc như một Rigidbody dynamic. Nhưng chúng vẫn có thể tham gia broadphase và contact khi vật động đến gần. **Hàng trăm static collider đứng rất xa nhau có thể khá rẻ**, còn một chồng Rigidbody đang tương tác dày đặc có thể tốn nhiều hơn.

### 2.3. Khi vật ngủ, chi phí có thể giảm

Rigidbody Dynamic có thể chuyển sang trạng thái **sleeping** khi đủ ổn định. Một chồng hộp đứng yên sau vài giây có thể ít tốn CPU hơn lúc chúng vừa đổ xuống, dù số Collider không thay đổi.

Vì vậy cần đo tách:

- **Giai đoạn hoạt động:** hộp vừa spawn/rơi/va chạm;
- **Giai đoạn ổn định:** hộp nằm yên, phần lớn có thể sleep;
- **Giai đoạn được đánh thức lại:** projectile hoặc lực mới làm hộp chuyển động.

Nếu chỉ đo sau khi mọi Rigidbody đã ngủ, bạn dễ bỏ lỡ nút cổ chai lúc chiến đấu.

## 3. Tối ưu số lượng và hình dạng Collider

### 3.1. Bắt đầu bằng câu hỏi gameplay

Trước khi sửa scene, chia object thành ba nhóm:

| Nhóm | Ví dụ | Quyết định thường hợp lý |
| --- | --- | --- |
| **Phải cản chuyển động / chịu va chạm** | Sàn, tường, platform, Player, thùng có thể đẩy | Giữ collider chính xác đủ dùng. |
| **Chỉ cần phát hiện vùng** | Pickup, cửa tương tác, vùng gây sát thương | Dùng trigger có phạm vi tối thiểu hợp lý, không thay bằng collider rắn nếu không cần. |
| **Chỉ để hiển thị** | Đá trang trí nhỏ, cây nền, VFX, mảnh bụi | Bỏ collider trừ khi game thực sự cần tương tác. |

Đừng xóa collider khỏi một prefab dùng chung mà không kiểm tra tất cả scene. Một tảng đá có thể là vật trang trí trong scene A nhưng là cover chắn đạn trong scene B. Với prefab tái sử dụng, có thể tách **Visuals** khỏi **CollisionRoot** hoặc tạo variant có quyền va chạm rõ ràng.

### 3.2. Hình đơn giản thường là điểm bắt đầu tốt

- **BoxCollider:** phù hợp hộp, tường, thùng và vùng tương tác hình hộp.
- **SphereCollider:** phù hợp vật gần dạng cầu và vùng bán kính.
- **CapsuleCollider:** thường hợp với nhân vật/đối tượng thuôn dài; không tự thay CharacterController trong mọi motor.
- **Compound Collider:** nhiều primitive collider làm child của một Rigidbody root để xấp xỉ hình phức tạp. Vẫn có nhiều collider shape, nhưng có thể rẻ và ổn định hơn một lựa chọn mesh phức tạp.
- **MeshCollider:** dùng khi thật sự cần độ khớp hình học, nhất là môi trường static; cần xét `convex`, kết hợp Rigidbody và hạn chế của Unity/PhysX.

**MeshCollider không mặc nhiên luôn chậm hơn một tập primitive**, vì chi phí phụ thuộc geometry, overlap/contact pattern và cấu hình; nhưng tạo nhiều MeshCollider chi tiết trên vật dynamic mà không đo và không cần thiết là rủi ro CPU rõ ràng.

Một Collider rất lớn bao hết cả level cũng không phải tối ưu mặc định: bounding volume lớn có thể tạo nhiều **candidate pairs** với vật ở gần, dù cuối cùng không va chạm thật.

### 3.3. Compound collider và Rigidbody parent

Ví dụ một xe có thân và bốn phần nhô ra:

```text
VehicleRoot (Rigidbody)
├── MainBody (BoxCollider)
├── FrontBumper (BoxCollider)
├── RearBumper (BoxCollider)
└── RoofSensor (BoxCollider, Is Trigger)
```

Rigidbody trên root giữ body là một đối tượng động học, còn các collider child định nghĩa hình dạng. Đừng thêm Rigidbody Dynamic riêng cho từng child nếu mục tiêu là **một chiếc xe nguyên khối**; điều đó tạo nhiều body và constraint/phản ứng khó quản hơn.

Với vật liệu 2D, hãy dùng `Rigidbody2D` + nhiều `Collider2D`, không trộn `Rigidbody` 3D với `BoxCollider2D` rồi kỳ vọng cùng một solver.

### 3.4. Đừng di chuyển static collider liên tục bằng Transform

Một GameObject có Collider nhưng **không có Rigidbody** được coi là static collider trong hệ vật lý tương ứng. Nếu bạn di chuyển nó mỗi frame để làm platform hoặc cửa:

- Physics phải cập nhật thông tin vị trí/broadphase;
- Hành vi contact với vật dynamic có thể không giống body di chuyển đúng cách;
- Chi phí và độ ổn định có thể xấu hơn mô hình phù hợp.

Với **moving platform/door**, cân nhắc **Rigidbody Kinematic** và API di chuyển vật lý như `MovePosition`/`MoveRotation` theo fixed step nếu phù hợp cơ chế. Dynamic Rigidbody để solver điều khiển thì dùng force/velocity/cơ chế motor được thiết kế. Không vừa sửa Transform ở `Update` vừa điều khiển Rigidbody ở `FixedUpdate` mà không có hợp đồng rõ.

## 4. Collision Layer Matrix: loại cặp va chạm không cần thiết

### 4.1. Layer là nhóm hành vi, không chỉ nhóm render

Unity có **Layer** trên GameObject. Khi thiết kế physics, một layer nên đại diện cho chính sách tương tác có ý nghĩa, không chỉ tên tiện tay.

Ví dụ dùng các layer (tạo trong **Edit → Project Settings → Tags and Layers**):

| Layer | Vai trò |
| --- | --- |
| `WorldSolid` | Tường, sàn, cover cứng của level. |
| `PlayerBody` | Collider chính của Player. |
| `EnemyBody` | Collider chính của Enemy. |
| `PlayerProjectile` | Projectile từ Player. |
| `EnemyProjectile` | Projectile từ Enemy. |
| `Debris` | Mảnh vật lý hoặc thùng/rác đổ. |
| `PickupSensor` | Vùng trigger phát hiện nhặt đồ. |
| `Decoration` | Phần trang trí; lý tưởng không có collider. |

Một **ma trận va chạm minh họa**:

| Cặp | Cho tương tác? | Lý do |
| --- | --- | --- |
| PlayerBody ↔ WorldSolid | Có | Player không đi xuyên nền. |
| EnemyBody ↔ WorldSolid | Có | Enemy phải đứng trên sàn. |
| PlayerProjectile ↔ EnemyBody | Có | Đạn Player trúng Enemy. |
| EnemyProjectile ↔ PlayerBody | Có | Đạn Enemy trúng Player. |
| PlayerProjectile ↔ PlayerBody | Thường không | Tránh đạn vừa spawn đã trúng chủ sở hữu theo luật game. |
| EnemyProjectile ↔ EnemyBody | Tùy thiết kế | Friendly fire hoặc không. |
| Debris ↔ WorldSolid | Có | Debris nằm trên sàn. |
| Debris ↔ Debris | Có hoặc không | Chỉ tắt nếu các mảnh không cần đẩy/chồng lên nhau. |
| PickupSensor ↔ PlayerBody | Có | Trigger phát hiện người chơi. |
| Decoration ↔ mọi nhóm | Không nếu chỉ là hình | Tốt nhất bỏ collider trang trí ngay từ thiết kế. |

**Đây không phải ma trận mặc định của Unity.** Là đề xuất ban đầu để quyết định policy cho game. Trong game có friendly fire hoặc vật phá hủy, phải điều chỉnh theo đặc tả gameplay.

### 4.2. Vị trí cấu hình và 2D khác 3D

- **3D:** `Edit → Project Settings → Physics`, tìm **Layer Collision Matrix**.
- **2D:** `Edit → Project Settings → Physics 2D`, tìm **Layer Collision Matrix** của hệ 2D.

Tên nhóm và vị trí giao diện có thể khác theo phiên bản Unity Editor. Hai ma trận **không thay thế nhau**: thay dấu tích ở **Physics 3D** không tự tắt tương tác của `BoxCollider2D` hoặc `Rigidbody2D`.

Khi cấu hình từ code runtime, API tương ứng:

```csharp
// 3D: áp dụng cho cặp layer trong Physics 3D.
Physics.IgnoreLayerCollision(layerA, layerB, true);

// 2D: áp dụng cho cặp layer trong Physics 2D.
Physics2D.IgnoreLayerCollision(layerA, layerB, true);
```

Đây là **snippet minh họa**, không phải script nên chạy trong mọi `Update`. Các lời gọi này thay chính sách va chạm trong phiên chạy cho cặp layer; nếu project cần policy ổn định, ưu tiên cấu hình trong **Project Settings** và quản lý bằng version control. Nếu thay động ở runtime, phải hiểu tác động **toàn bộ object trên hai layer**, không chỉ hai object bạn đang cầm.

### 4.3. Collision matrix khác LayerMask của raycast

Một hiểu lầm hay gặp: đã tắt `Debris × Debris` trong Layer Collision Matrix thì một `Physics.Raycast` tự động bỏ qua mọi vật thuộc layer Debris. Không nên suy như vậy.

- **Collision Matrix** điều khiển những cặp **Collider** được xét cho tương tác vật lý trong hệ tương ứng.
- **Physics Query** như `Raycast`, `OverlapSphere`, `SphereCast` thường có **LayerMask riêng** quyết định kết quả query được phép nhận.
- **Trigger query** còn chịu cấu hình `QueryTriggerInteraction` hoặc thiết lập tương ứng.

Ví dụ raycast chỉ tìm vật cản level:

```csharp
using UnityEngine;

public sealed class WallProbe3D : MonoBehaviour
{
    [SerializeField] private LayerMask solidLayers;
    [SerializeField, Min(0.1f)] private float distance = 5f;

    public bool HasWallAhead()
    {
        return Physics.Raycast(
            transform.position,
            transform.forward,
            out RaycastHit hit,
            distance,
            solidLayers,
            QueryTriggerInteraction.Ignore
        );
    }
}
```

Gán `solidLayers = WorldSolid` trong Inspector. Query này không kiểm tra tất cả layer, nhưng nó vẫn là **một physics query được gọi khi HasWallAhead chạy**. Đừng gọi Raycast mỗi frame cho hàng nghìn object nếu gameplay không cần; cân nhắc lịch kiểm tra phù hợp.

### 4.4. Bỏ va chạm của đúng hai object

Nếu một viên đạn chỉ cần bỏ va chạm với collider của **người bắn**, không nhất thiết tắt cặp `PlayerProjectile × PlayerBody` cho mọi nhân vật:

```csharp
// 3D: bỏ tương tác giữa đúng hai Collider.
Physics.IgnoreCollision(projectileCollider, ownerCollider, true);
```

Cách này có phạm vi **theo cặp Collider**. Với 2D, sử dụng `Physics2D.IgnoreCollision` và hai `Collider2D`. Theo phiên bản và vòng đời, trạng thái ignore có thể không được duy trì sau disable/enable collider; kiểm tra lúc reuse projectile/pool và thiết lập lại nếu cần. Tránh lặp API bỏ va chạm trong mọi frame.

**Lưu ý trigger:** thay đổi bộ lọc có thể làm các cặp overlap hiện tại được đánh giá lại hoặc phát sinh sự kiện Enter/Exit khác kỳ vọng. Khi đổi matrix giữa gameplay, phải test trạng thái trigger, projectile và đối tượng đang tiếp xúc.

## 5. Trigger, callback và logic gameplay cũng tốn CPU

### 5.1. Trigger không đồng nghĩa miễn phí

Một Trigger Collider không dùng contact solver để đẩy vật theo cách collider rắn thông thường, nhưng vẫn cần phát hiện overlap phù hợp và có thể sinh callback.

Ví dụ một vùng trigger rộng bao cả map, đặt trên layer nhận mọi enemy và projectile, có thể tạo nhiều cặp **mặc dù nó không chặn chuyển động**. Nên thu hẹp vùng trigger, chia khu vực hoặc giới hạn layer tương tác.

### 5.2. Lọc ở callback không giảm toàn bộ chi phí Physics

```csharp
private void OnCollisionEnter(Collision hit)
{
    if (!hit.gameObject.CompareTag("Enemy"))
        return;

    // Xử lý gameplay khi đã có callback.
}
```

Kiểm tra Tag ở đây ngăn xử lý gameplay không mong muốn, nhưng **Physics đã phải phát hiện và tạo sự kiện** trước khi callback chạy. Muốn giảm cặp vật lý không cần thiết, hãy dùng **Layer Collision Matrix** hoặc cấu hình collider ở tầng engine thay vì chỉ `return` trong callback.

Vẫn nên giữ validation trong callback vì layer và tag phục vụ các hợp đồng khác nhau. Layer filtering **không phải** cơ chế chống dữ liệu gameplay sai hoặc quyền sở hữu hit.

### 5.3. Tránh việc nặng và cấp phát trong OnCollisionStay

`OnCollisionStay` có thể chạy theo các bước mô phỏng khi vật còn tiếp xúc. Đừng:

- `FindObjectOfType`, tìm tên string hoặc quét scene trong mọi callback;
- `Instantiate` hàng chục VFX cho cùng contact mỗi fixed step;
- Gọi `Debug.Log` dày ở mỗi điểm tiếp xúc trong bản build;
- Tạo list/string không cần trong vòng lặp nhiều contact;
- Tính lại pathfinding hoặc hệ AI nặng từ mọi `OnCollisionStay`.

Với phản ứng hit **một lần**, ưu tiên `OnCollisionEnter` và có guard theo sự kiện. Với sát thương **mỗi giây khi đứng trong vùng**, nên có một timer/cooldown và hợp đồng tick rõ ràng; không dựa vào “mỗi callback = một lần trừ HP” vì thay timestep có thể thay số lần xử lý.

## 6. Fixed Timestep và Maximum Allowed Timestep

### 6.1. FixedUpdate không nhất thiết chạy một lần mỗi frame

Unity thường dùng thời gian bước cố định cho physics và `FixedUpdate`. Gọi:

- \(\Delta t_f = \text{Time.fixedDeltaTime}\);
- Tần suất lý thuyết \(\approx 1/\Delta t_f\) khi game chạy ở timeScale bình thường và đủ khả năng xử lý.

| Fixed Timestep | Số fixed steps lý thuyết mỗi giây game | So với 0,02 s |
| --- | ---: | --- |
| **0,01 s** | 100 | Khoảng gấp đôi số bước. |
| **0,02 s** | 50 | Mốc tham khảo phổ biến. |
| **0,025 s** | 40 | Ít hơn khoảng 20% số bước. |
| **0,033333 s** | Khoảng 30 | Ít hơn khoảng 40% số bước. |

Tần suất thực tế có thể thay đổi do `Time.timeScale`, tải CPU, giới hạn `Maximum Allowed Timestep`, pause và cách phiên bản Unity lên lịch. Bảng **không** phải con số bảo đảm được đo từ một device.

**Không đồng nghĩa giảm 40% số bước là giảm 40% tổng CPU.** Nếu physics chỉ chiếm 2 ms trong một frame 20 ms, giảm chi phí physics cũng không tự giải quyết shader/rendering, AI và các thread khác.

### 6.2. Nếu CPU tụt nhịp, physics có thể chạy bù

Ví dụ game render một frame mất khoảng **80 ms**, `fixedDeltaTime = 0.02 s`. Về khái niệm, engine có thể phải làm khoảng **4 fixed steps** để bắt kịp thời gian mô phỏng trong khoảng frame ấy (trước khi xét giới hạn thời gian bước và scheduling).

Nếu công việc Physics và `FixedUpdate` nặng, nhiều bước bù có thể khiến frame sau càng chậm. Đây là cơ chế dễ dẫn đến vòng xoáy **frame chậm → chạy nhiều bước Physics → frame chậm hơn**.

### 6.3. Maximum Allowed Timestep dùng để giới hạn bắt kịp

Trong **Edit → Project Settings → Time**, thường có:

- **Fixed Timestep:** khoảng thời gian mục tiêu cho fixed step.
- **Maximum Allowed Timestep:** giới hạn thời gian mà physics/fixed scheduling được phép dùng để bắt kịp theo chính sách thời gian của Unity.

Trong C# có `Time.fixedDeltaTime` và `Time.maximumDeltaTime`, nhưng không nên sửa chúng mỗi frame. Khi engine chậm nghiêm trọng, giới hạn catch-up giúp tránh cố chạy một số lượng bước vật lý vô hạn; đánh đổi là **thời gian mô phỏng có thể tụt so với thời gian thực**.

Nếu gameplay phụ thuộc đồng hồ thực (ví dụ đồng hồ giải đấu hoặc đồng bộ server), phải tách khái niệm simulated time và wall-clock. Không “sửa” vấn đề thời gian bằng cách thay timestep tùy tiện trong từng script.

### 6.4. Timestep lớn có thể làm gì sai?

Tăng `fixedDeltaTime` từ 0,02 lên 0,0333 giúp ít bước vật lý hơn, nhưng có thể:

- Giảm độ mịn của va chạm và thay contact/solver behavior;
- Khiến vật nhanh vượt qua collider mỏng giữa các bước, tùy collision detection mode;
- Làm controller động lực học phản hồi chậm hoặc rung;
- Thay số lần chạy `FixedUpdate`, timer/damage logic nếu code ngầm dựa vào “mỗi lần FixedUpdate”;
- Tạo cảm giác render giật nếu Rigidbody Interpolation không phù hợp.

Vì vậy hãy thử **0,02 → 0,025** trước khi thay mạnh, đo CPU và kiểm tra lại tất cả hành vi gameplay quan trọng. Không có một fixed timestep tối ưu chung cho game 2D, game đua xe và VR.

## 7. Một số knobs Physics khác, chỉ điều chỉnh khi có bằng chứng

| Thiết lập | Tác động chính | Rủi ro nếu giảm sai |
| --- | --- | --- |
| **Solver iterations / velocity iterations** (3D hoặc 2D theo loại physics) | Độ ổn định contact và constraint theo solver. | Stack rung, xuyên nhẹ, joint thiếu ổn định. |
| **Collision Detection Mode**: Discrete/Continuous... | Cách phát hiện vật nhanh hoặc collider mỏng. | Projectile xuyên vật nếu đặt Discrete không phù hợp. |
| **Rigidbody Interpolation** | Làm mượt vị trí render giữa các fixed steps. | Thêm overhead/bộ nhớ nhất định; không tăng độ chính xác mô phỏng. |
| **Sleep thresholds** | Quy tắc Rigidbody ngừng mô phỏng khi đủ đứng yên. | Vật cần chuyển động có thể ngủ sớm hoặc không được đánh thức đúng. |
| **Fixed Timestep** | Số lần Physics/FixedUpdate chạy theo thời gian. | Độ chính xác thấp, phản hồi chậm, tunneling. |
| **Collision Matrix** | Loại cặp layer không nên tương tác. | Bỏ va chạm/hit/trigger hợp lệ. |

Một số tùy chọn ở **Physics** hoặc **Physics 2D Project Settings**, một số nằm trên từng Rigidbody. Tên và phạm vi thay đổi theo Unity version. **Đừng giảm đồng thời solver iterations, timestep và collision detection**: khi hành vi game thay đổi, bạn sẽ không biết biến nào gây lỗi.

## 8. Bài thực hành: scene stress Physics 3D

### 8.1. Dữ kiện và scene mẫu

Tạo scene `Assets/Scenes/PhysicsCpuLab.unity` trong project 3D Unity. Mục tiêu đo **một nhóm hộp Rigidbody động** có nhiều contact khi rơi, không cần camera, AI hay âm thanh phức tạp.

Hierarchy:

```text
PhysicsCpuLab
├── Main Camera
├── Directional Light
├── Ground           (Cube; BoxCollider; scale = 20, 1, 10)
├── PhysicsLabRoot   (PhysicsStressSetup.cs)
└── FixedStepMeter   (FixedStepMeter.cs)
```

Chuẩn bị:

1. Ground đặt `Position = (0, -0.5, 0)`, Scale `(20, 1, 10)`, **không thêm Rigidbody Dynamic**.
2. Tạo user layers `WorldSolid` và `Debris`; gán Ground vào `WorldSolid`.
3. Trong **Project Settings → Physics**, giữ `Debris × WorldSolid` **bật** để mọi hộp vẫn nằm trên sàn.
4. Lượt A bật `Debris × Debris`; lượt B tắt **chỉ khi mục tiêu đo là xác nhận hiệu quả lọc cặp**, không coi bản B là gameplay đúng nếu thiết kế cần thùng chồng nhau.
5. Camera nhìn vào khu xếp hộp; giữ camera, quality, shadows, resolution không đổi.
6. Tạo `PhysicsLabRoot` tại gốc world với scale (1,1,1), gắn script bên dưới.

Hộp được tạo **một lần ở Start** để bài thử không đốt CPU vào Instantiate trong mỗi frame. Script không được dùng làm hệ spawn production: nó chỉ tạo một tập vật thể xác định cho **A/B profiling**.

### 8.2. Script `PhysicsStressSetup.cs`

```csharp
using UnityEngine;

public sealed class PhysicsStressSetup : MonoBehaviour
{
    [SerializeField, Range(1, 300)]
    private int boxCount = 120;

    [SerializeField, Range(1, 20)]
    private int columns = 12;

    [SerializeField, Min(1f)]
    private float horizontalSpacing = 1.10f;

    [SerializeField, Min(1f)]
    private float verticalSpacing = 1.10f;

    [SerializeField, Min(0.5f)]
    private float bottomHeight = 2f;

    [SerializeField] private string debrisLayerName = "Debris";

    private void Start()
    {
        int debrisLayer = LayerMask.NameToLayer(debrisLayerName);

        if (debrisLayer < 0)
        {
            Debug.LogError(
                "Chưa tạo layer " + debrisLayerName
                + " trong Tags and Layers.", this
            );
            enabled = false;
            return;
        }

        int columnCount = Mathf.Max(1, columns);
        float halfWidth = (columnCount - 1) * 0.5f;

        for (int i = 0; i < boxCount; i++)
        {
            int col = i % columnCount;
            int row = i / columnCount;

            GameObject box =
                GameObject.CreatePrimitive(PrimitiveType.Cube);

            box.name = "Debris_" + i;
            box.layer = debrisLayer;

            // Mỗi box có BoxCollider từ CreatePrimitive.
            box.transform.SetParent(transform, false);
            box.transform.localPosition = new Vector3(
                (col - halfWidth) * horizontalSpacing,
                bottomHeight + row * verticalSpacing,
                0f
            );

            Rigidbody body = box.AddComponent<Rigidbody>();
            body.mass = 1f;
            body.collisionDetectionMode =
                CollisionDetectionMode.Discrete;
            body.interpolation = RigidbodyInterpolation.None;
        }

        // Không log ở từng vòng lặp, chỉ ghi cấu hình.
        Debug.Log(
            "PhysicsLab: " + boxCount + " Rigidbody + "
            + boxCount + " BoxCollider, timestep = "
            + Time.fixedDeltaTime,
            this
        );
    }
}
```

**Kiểm tra trước khi chạy:** `GameObject.CreatePrimitive(Cube)` tạo Renderer và `BoxCollider`. Script sau đó thêm `Rigidbody`; do đó mỗi Debris là **dynamic body có collider riêng**, không phải chỉ một GameObject con của Rigidbody cha.

**Các giá trị tham khảo:** 120 hộp, 12 cột, khoảng cách 1,10 world units, tạo nhiều tầng. Vì hộp bắt đầu cách nhau một chút, chúng sẽ rơi và tiếp xúc với sàn/các hộp khác nếu Debris × Debris được bật. Vào Play, để mô phỏng ổn định rồi đo **giai đoạn va chạm** và **giai đoạn sleeping** riêng.

**Không áp dụng ý tưởng “120 colliders phải chậm” như kết luận sẵn.** Nếu hộp đứng yên, Broadphase và sleeping có thể khiến chi phí thấp. Giá trị thực phải lấy từ Profiler trên thiết bị đích.

### 8.3. Vì sao script không tự sửa collision matrix?

Cấu hình layer trong **Project Settings** là chính sách dự án, không phải chi tiết nên một script benchmark ghi đè âm thầm trong `Awake`. Người học phải chủ động ghi “lượt A Debris×Debris = On” và “lượt B = Off”.

Nếu dùng `Physics.IgnoreLayerCollision` trong script, phải xác định thứ tự khởi tạo và đảm bảo không làm thay đổi tương tác của object khác đang dùng layer đó. Trong game thật, collision policy nên được review như một phần gameplay architecture.

## 9. Đếm số FixedUpdate để hiểu bước mô phỏng

### 9.1. Script `FixedStepMeter.cs`

Tạo `Assets/Scripts/FixedStepMeter.cs` và gắn lên GameObject `FixedStepMeter`:

```csharp
using UnityEngine;

public sealed class FixedStepMeter : MonoBehaviour
{
    [SerializeField, Min(1f)]
    private float reportInterval = 5f;

    private int fixedCalls;
    private int updateCalls;
    private float windowStart;

    private void OnEnable()
    {
        fixedCalls = 0;
        updateCalls = 0;
        windowStart = Time.realtimeSinceStartup;
    }

    private void FixedUpdate()
    {
        fixedCalls++;
    }

    private void Update()
    {
        updateCalls++;

        float now = Time.realtimeSinceStartup;
        float elapsed = now - windowStart;

        if (elapsed < reportInterval)
            return;

        float fixedPerSecond = fixedCalls / elapsed;
        float renderedPerSecond = updateCalls / elapsed;

        Debug.Log(
            "Fixed calls/s = " + fixedPerSecond.ToString("F1")
            + " | Update calls/s = "
            + renderedPerSecond.ToString("F1")
            + " | fixedDeltaTime = "
            + Time.fixedDeltaTime.ToString("F4"),
            this
        );

        fixedCalls = 0;
        updateCalls = 0;
        windowStart = now;
    }
}
```

Trong **Project Settings → Time**, thử `Fixed Timestep` lần lượt:

1. **0,02 s** → kỳ vọng gần 50 fixed calls/s nếu mô phỏng theo kịp thời gian thực.
2. **0,01 s** → kỳ vọng gần 100 fixed calls/s; workload physics có thể tăng.
3. **0,033333 s** → kỳ vọng gần 30 fixed calls/s; cần kiểm tra gameplay không xuyên vật.

Đây là **bộ đếm `FixedUpdate`**, không phải bộ đo chính xác thời gian CPU vật lý. `Time.realtimeSinceStartup` là đồng hồ wall-clock, phù hợp quan sát tần suất trong cửa sổ 5 giây, nhưng con số có thể lệch khi game chậm, pause hoặc bị giới hạn catch-up.

**Khi thu profile chính thức, tắt `FixedStepMeter` hoặc ít nhất tắt log định kỳ** vì chuỗi `ToString` và `Debug.Log` tạo overhead có thể làm sai số đo. Dùng script để hiểu cơ chế, dùng **Profiler** để lấy thời gian CPU.

### 9.2. Không dùng số FixedUpdate làm đồng hồ gameplay tuyệt đối

Nếu hệ sát thương độc mỗi `FixedUpdate` trừ 1 HP, đổi timestep từ 0,02 sang 0,01 sẽ khiến mức sát thương lý thuyết tăng gấp đôi mỗi giây.

Sai:

```csharp
private void FixedUpdate()
{
    health -= 1f; // Mỗi bước, không phải mỗi giây.
}
```

Tốt hơn cho cơ chế giảm theo thời gian:

```csharp
private void FixedUpdate()
{
    health -= damagePerSecond * Time.fixedDeltaTime;
}
```

Ví dụ chỉ minh họa phép tính; trong gameplay thật cần giới hạn HP, phát event và đảm bảo ai có quyền sửa Health. Lưu ý `Time.timeScale` cũng ảnh hưởng thời gian gameplay theo thiết kế Unity, nên cần chính sách cụ thể khi pause/slow-motion.

## 10. Phân biệt chi phí Physics engine và callback script

### 10.1. Marker chỉ đo đoạn bạn bọc

Nếu `Physics.Simulate` (tên mẫu có thể khác theo version) chiếm phần CPU lớn, cần xem solver, contacts, broadphase và lượng fixed steps. Nếu phần lớn thời gian nằm trong các callback `OnCollisionStay` của game, tối ưu script trước có thể hiệu quả hơn thay collision settings.

Có thể dùng `ProfilerMarker` để gắn nhãn phần **xử lý gameplay sau va chạm**. Marker **không đo toàn bộ collision detection/solver** do engine chạy trước callback.

### 10.2. Script `ContactGameplayProbe.cs`

```csharp
using UnityEngine;
using Unity.Profiling;

public sealed class ContactGameplayProbe : MonoBehaviour
{
    private static readonly ProfilerMarker ContactMarker =
        new ProfilerMarker("GAME_UNITY.ContactGameplay");

    [SerializeField] private LayerMask relevantLayers;
    [SerializeField, Min(0f)]
    private float minimumImpactSpeed = 2f;

    private int acceptedHits;

    public int AcceptedHits => acceptedHits;

    private void OnCollisionEnter(Collision other)
    {
        using (ContactMarker.Auto())
        {
            int layerBit = 1 << other.gameObject.layer;

            if ((relevantLayers.value & layerBit) == 0)
                return;

            float minimumSq =
                minimumImpactSpeed * minimumImpactSpeed;

            if (other.relativeVelocity.sqrMagnitude < minimumSq)
                return;

            acceptedHits++;

            // Không Instantiate VFX hoặc Debug.Log dày
            // trong callback của benchmark.
        }
    }
}
```

Gắn script lên một hoặc nhiều Debris thử nghiệm nếu muốn kiểm tra chi phí **logic OnCollisionEnter**; gán `relevantLayers` trong Inspector. Script không tự tăng solver cost đáng kể bằng logic phức tạp, nhưng nếu bạn thêm thực tế các thao tác cấp phát/AI/VFX thì marker giúp quan sát **phần CPU của chính callback**.

**Cảnh báo:** đoạn filter `relevantLayers` chỉ bỏ qua **xử lý C#**, **không** ngăn engine xét Collider trước khi phát event. Muốn bỏ một nhóm va chạm không hợp lệ từ sớm, phải sửa Collider/Layer Collision Matrix.

Với `OnCollisionStay`, callback có thể xảy ra nhiều fixed steps; nếu dùng marker như trên, hãy theo dõi **số cuộc gọi** và tổng thời gian, không chỉ Self Time của một lần.

## 11. Thiết lập 2D: không sao chép máy móc từ 3D

### 11.1. Physics 2D là hệ riêng

| 3D | 2D |
| --- | --- |
| `Rigidbody` | `Rigidbody2D` |
| `BoxCollider`, `SphereCollider`, `CapsuleCollider` | `BoxCollider2D`, `CircleCollider2D`, `CapsuleCollider2D` |
| `MeshCollider` | `PolygonCollider2D`, `EdgeCollider2D`, `CompositeCollider2D` |
| `Physics.Raycast` | `Physics2D.Raycast` |
| `Physics.IgnoreLayerCollision` | `Physics2D.IgnoreLayerCollision` |
| `OnCollisionEnter(Collision)` | `OnCollisionEnter2D(Collision2D)` |
| `OnTriggerEnter(Collider)` | `OnTriggerEnter2D(Collider2D)` |

Cả hai hệ có thể dùng **Time.fixedDeltaTime** theo mô hình fixed update thông thường, nhưng **setting solver, contact, query và simulation mode là riêng**. Kiểm tra trong Profiler module **Physics** hoặc **Physics 2D** tương ứng.

### 11.2. Tilemap và CompositeCollider2D

Trong một game đi cảnh 2D, Tilemap có hàng nghìn ô nền. Nếu mỗi ô có một collider độc lập, số shape/edges và contacts có thể cao. Một workflow thường phù hợp:

1. Dùng `TilemapCollider2D` trên Tilemap vật lý;
2. Thêm `CompositeCollider2D` và `Rigidbody2D` phù hợp (thường body **Static** cho nền tĩnh);
3. Cấu hình TilemapCollider2D được kết hợp vào Composite theo **Used By Composite** hoặc **Composite Operation**, tùy phiên bản Unity;
4. Kiểm tra collider outline được gộp hợp lý, không tạo khe ảnh hưởng Player;
5. Đo Physics2D CPU và kiểm thử đường đi ở mép tile, bậc thang, dốc và platform.

Không phải cứ thêm CompositeCollider2D là luôn giảm chi phí: với bản đồ nhỏ, collider rời đôi khi đã đủ. Cấu hình merge/geometry type có thể thay hình học va chạm, nên phải kiểm tra gameplay.

### 11.3. Tránh ghép 3D và 2D trong cùng bài toán

Một Player có `Rigidbody2D` sẽ không được mô phỏng va chạm như một `Rigidbody` 3D. Nếu Scene có cả `BoxCollider` và `BoxCollider2D`, chúng thuộc **hai hệ vật lý tách biệt**, không tự tạo contact với nhau.

Khi thấy Player đi xuyên “tường”, kiểm tra đầu tiên là **cả hai có dùng cùng hệ 2D hay cùng hệ 3D không**, trước khi sửa Layer Matrix hoặc timestep.

## 12. Đo bằng Unity Profiler trên development build

### 12.1. Chuẩn bị phép thử

Để kết luận hiệu năng trên thiết bị đích:

1. Dùng **Development Build** với Profiler attach trên thiết bị mục tiêu; tránh mặc định bật **Deep Profiling** vì overhead có thể làm méo số.
2. Xác nhận Profiler đang chọn **player trên thiết bị**, không phải Unity Editor.
3. Cố định scene, camera, `boxCount`, columns, quality, frame cap và Time settings.
4. Thu **hai capture riêng**: lúc các hộp đang rơi/tiếp xúc, và lúc đã ổn định/sleeping.
5. Ghi CPU Usage Timeline/Hierarchy và module **Physics** hoặc **Physics 2D** được hỗ trợ.
6. Đọc các marker tương ứng `Physics.Simulate`/`Physics2D.Simulate` và `FixedUpdate` theo phiên bản Unity; không xem tên sample là bất biến.
7. Nếu physics callback có marker, xem `GAME_UNITY.ContactGameplay` và số lần gọi tương ứng.
8. Lưu profile data, ghi thiết bị, Unity version, build flags, timestep, collision matrix và số object.

Nếu Physics module/counter nào đó không có ở backend/phiên bản, đừng điền giá trị bịa đặt. Dùng CPU Timeline và công cụ platform phù hợp để xác minh.

### 12.2. CPU Main Thread, Render Thread và chờ frame

Một sự khác biệt quan trọng:

- **Physics/Physics2D work thực sự:** bước mô phỏng và callback có thể chiếm CPU.
- **Script FixedUpdate:** code gameplay chạy ở fixed step, có thể tạo chi phí ngoài engine Physics.
- **WaitForTargetFPS:** CPU có thể đang chờ giới hạn FPS/VSync.
- **Gfx.WaitForPresent...:** có thể liên quan GPU/frame pacing.

Nếu tổng frame time là 20 ms nhưng Physics chỉ chiếm 0,5 ms, thay timestep không phải ưu tiên đầu tiên. Ngược lại, nếu Physics và `FixedUpdate` chiếm phần lớn CPU ở frame có nhiều lần catch-up, khảo sát collider/contact/filter/timestep có cơ sở.

### 12.3. Bảng thu A/B: không điền số đo tưởng tượng

| Lượt | Collider / Matrix / Fixed Timestep | CPU Physics (ms) | Fixed calls/s | p95 frame (ms) | Test gameplay |
| --- | --- | --- | --- | --- | --- |
| **A — baseline** | 120 Debris, Debris×Debris On, 0,02 s | Đo | Đo | Đo | Hộp chồng/va chạm đúng. |
| **B — layer filter** | 120 Debris, Debris×Debris Off, 0,02 s | Đo | Đo | Đo | Hộp **không chồng**; chỉ là phép cô lập chi phí. |
| **C — timestep** | Giữ matrix A, Fixed Timestep 0,025 s | Đo | Đo | Đo | Kiểm tra contact, penetration, phản hồi. |
| **D — ít body** | Cấu hình A nhưng 60 Debris | Đo | Đo | Đo | Khác workload; ghi rõ không so như cùng gameplay. |
| **E — bỏ collider trang trí** | Giữ body động và hình ảnh như A, tắt collider của decor không tương tác | Đo | Đo | Đo | Đảm bảo không mất tương tác mong đợi. |

**Điểm then chốt:** B và D có thể giảm CPU nhưng **thay đổi mô phỏng**. Chỉ coi đó là lựa chọn tối ưu game thật nếu thiết kế xác nhận Debris không cần đẩy nhau hoặc không cần 120 vật động. Cặp “tắt hết collider thì nhanh” không chứng minh engine có bug, cũng không tạo bản game đúng.

Để đánh giá **một thay đổi không làm sai gameplay**, hãy ưu tiên lượt E với decor vốn không cần collider, hoặc bỏ cặp layer mà gameplay chắc chắn không dùng.

### 12.4. Vì sao phải đo nhiều lượt?

Số contact thay đổi theo quỹ đạo và thời điểm; Box dynamic có thể sleep sau vài giây, làm CPU giảm dù code không thay. GPU, background tasks và nhiệt cũng thay đổi frame time trên mobile.

Nên:

- Reset scene cho mỗi lượt, dùng cùng vị trí hộp và cùng thời điểm bắt đầu đo;
- Thu cả **median** và **p95** frame time, không chỉ một frame đẹp;
- Lặp mỗi cấu hình vài lần;
- Thử trên device có cấu hình thấp trong nhóm thiết bị được hỗ trợ;
- Sau khi chọn tối ưu, xác minh cả Development Build và release build với gameplay thực tế.

**Không cộng CPU Physics time với GPU time rồi coi là frame time**: nhiều công việc có thể diễn ra chồng lấp, còn VSync và giới hạn FPS ảnh hưởng khung thời gian.

## 13. Chọn thứ tự tối ưu theo số liệu

```mermaid
flowchart TD
    A["Có spike hoặc CPU Physics cao?"] --> B{"Mô phỏng nào tốn: 3D hay 2D?"}
    B --> C["Thống kê body/collider/contact/query và callback"]
    C --> D{"Có collider hoặc pair không cần thiết?"}
    D -- "Có" --> E["Bỏ collider trang trí / chỉnh Matrix"]
    D -- "Không" --> F{"Có nhiều bước fixed / solver quá nặng?"}
    F -- "Có" --> G["Thử timestep/solver cẩn thận"]
    F -- "Không" --> H["Xem callbacks, query, body wake, CCD"]
    E --> I["Đo lại CPU + kiểm tra gameplay"]
    G --> I
    H --> I
    I --> J{"Đúng gameplay và nhanh hơn rõ ràng?"}
    J -- "Có" --> K["Giữ thay đổi, test release"]
    J -- "Không" --> L["Hoàn tác hoặc đổi giả thuyết"]
```

Một quy trình ưu tiên thường hiệu quả:

1. **Loại collider trang trí không có ý nghĩa gameplay**.
2. **Chặn cặp layer không bao giờ cần tương tác**.
3. **Giảm collider shape phức tạp** khi có thể bằng primitive/compound phù hợp.
4. **Tách script callback nặng** khỏi hot path, gộp/giới hạn công việc mỗi tick.
5. **Tối ưu số body dynamic thật sự hoạt động**, giữ static/kinematic đúng bản chất.
6. **Chỉ sau đó** thử tăng `Fixed Timestep` hoặc giảm solver quality với test phản hồi/độ chính xác rõ ràng.

**Không phải luật tuyệt đối:** nếu profile chỉ ra chính `FixedUpdate` của AI đang gọi raycast hàng nghìn lần, cần tối ưu query/AI trước, dù có nhiều collider trong scene.

## 14. Lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Physics CPU tăng khi hàng chục hộp vừa rơi | Nhiều active dynamic bodies, contacts, solver và callback. | Đo phase rơi/ổn định riêng; xem Physics Timeline. |
| Vẫn lag dù đã xóa nhiều collider | GPU/AI/script khác mới là bottleneck, hoặc collider bị xóa vốn không tạo contacts. | Đọc lại CPU/GPU Profiler, không suy từ số collider. |
| Đạn xuyên Enemy sau khi chỉnh matrix | Tắt nhầm Projectile×Enemy. | Bảng layer policy và test hit/friendly fire. |
| Player xuyên Ground | Tắt PlayerBody×WorldSolid hoặc hệ collider 2D/3D bị trộn. | Kiểm tra layer, collider và body đúng hệ. |
| Pickup không phát trigger | Sensor×Player bị lọc, body/collider không đủ điều kiện sự kiện. | Kiểm tra Physics 2D/3D matrix và trigger setup. |
| Raycast vẫn trúng Debris đã lọc trong matrix | Query có LayerMask riêng. | Gán query layer mask/trigger interaction chính xác. |
| Tăng fixed timestep làm projectile xuyên tường | Bước lớn so với vận tốc/bề dày vật, detection không phù hợp. | Thử timestep nhỏ hơn, Continuous Collision Detection khi cần. |
| Camera giật sau khi giảm fixed steps | Rigidbody render cần interpolation; movement/script update lệch nhịp. | Kiểm tra Rigidbody Interpolate và camera follow LateUpdate. |
| FixedUpdate chạy nhiều lần trong frame chậm | Engine catch-up fixed time. | Đo số steps, Maximum Allowed Timestep và nguồn frame chậm. |
| CPU giảm nhưng Player phản hồi chậm | Timestep quá lớn so với yêu cầu điều khiển. | Thử gameplay cảm giác điều khiển, latency, contact. |
| Trigger vẫn nặng dù không có solver push | Overlap pairs/callback nhiều, vùng trigger quá rộng. | Thu nhỏ vùng và giới hạn matrix, kiểm tra callback work. |
| Moving platform làm Physics tốn CPU | Collider static bị di chuyển liên tục bằng Transform. | Dùng body/MovePosition phù hợp khi cần. |
| 2D không thay đổi sau khi sửa Physics 3D matrix | Hai ma trận riêng. | Chỉnh **Physics 2D** settings và test Collider2D. |
| Tắt solver iterations làm stack rung | Contact/joint không được giải đủ ổn định. | Hoàn tác, dùng test stack/joints, đo từng biến. |
| Đo xong thấy physics nhẹ vì hộp đã ngủ | Chỉ capture giai đoạn idle. | Capture lúc rơi/va chạm và lúc wake-up. |
| Inspector có nhiều Collider child sau khi gộp Rigidbody | Compound collider vẫn có nhiều shapes. | Đo contact workload; không đếm chỉ số Rigidbody thay cho Collider. |
| Test trong Editor nhanh nhưng điện thoại chậm | Phần cứng, build flags, platform physics và tải khác. | Profile Development Build trên thiết bị đích. |

## 15. Bài tập tự luyện

### Bài 1 — Chọn collider đúng nhu cầu

Scene có: 300 bụi cỏ chỉ vẽ, 40 hộp có thể đẩy, một sàn rất lớn, 12 vùng pickup, 20 mảnh VFX chỉ để nhìn. Hãy đề xuất loại Collider/Trigger hoặc **không collider** cho từng nhóm và giải thích tại sao “mọi vật đều có BoxCollider” không phải quy tắc tốt.

### Bài 2 — Ma trận va chạm

Project có `PlayerBody`, `EnemyBody`, `PlayerProjectile`, `WorldSolid` và `PickupSensor`. Đạn Player phải trúng Enemy và tường nhưng không trúng chủ sở hữu, Player phải nhặt pickup. Liệt kê ít nhất bốn cặp **bật** và một cặp **tắt**, phân biệt matrix với LayerMask của raycast.

### Bài 3 — Tính số fixed steps

Với `Time.fixedDeltaTime = 0.02` và sau đó đổi sang `0.025`, tần suất lý thuyết thay đổi như thế nào? Nếu mỗi fixed step Physics tốn **0,8 ms CPU** trong điều kiện đơn giản hóa, tính CPU physics mỗi giây theo hai cấu hình và nêu ít nhất một lý do kết quả thực tế có thể khác.

### Bài 4 — Sát thương phụ thuộc bước mô phỏng

Một script trừ 2 HP mỗi lần `FixedUpdate` khi Player đứng trong vùng độc. Ở timestep 0,02 s, mức sát thương lý thuyết là bao nhiêu HP mỗi giây? Nếu đổi timestep 0,01 s mà không đổi code, chuyện gì xảy ra? Viết cách tính để giữ 100 HP/s độc lập tần suất bước.

### Bài 5 — Đọc profile và chọn tối ưu

Giả sử một Development Build trên thiết bị có:

- CPU main thread median 18 ms;
- physics + FixedUpdate 7 ms;
- GPU median 12 ms;
- 120 Debris đang rơi, 500 Collider cỏ trang trí không cần tương tác;
- projectile đôi khi xuyên vật mỏng.

Bạn nên **thử thay đổi nào trước**, và vì sao không tăng Fixed Timestep mạnh ngay từ đầu? Những phép kiểm thử gameplay nào bắt buộc sau tối ưu?

### Gợi ý tự đối chiếu

**Bài 1:** bụi cỏ/VFX chỉ vẽ nên bỏ collider nếu không có gameplay; hộp đẩy dùng Collider + Dynamic Rigidbody; sàn dùng collider tĩnh phù hợp; pickup dùng Trigger Collider và body/cặp layer đủ điều kiện phát sự kiện. Không thể mặc định BoxCollider giải quyết mọi silhouette, vật lý và nhu cầu tương tác.

**Bài 2:** bật PlayerBody↔WorldSolid, EnemyBody↔WorldSolid, PlayerProjectile↔EnemyBody, PlayerProjectile↔WorldSolid, PickupSensor↔PlayerBody; tắt PlayerProjectile↔PlayerBody khi không cho tự trúng. **Layer Collision Matrix không thay Raycast layerMask**; query phải có filter riêng.

**Bài 3:** `0,02` tương ứng khoảng **50 steps/s**, `0,025` khoảng **40 steps/s**, giảm **20% số bước**. Với giả định chi phí không đổi mỗi bước: `50 × 0,8 = 40 ms CPU/s`; `40 × 0,8 = 32 ms CPU/s`. Thực tế contacts/sleeping/callback, thời gian bước và scheduling có thể khác, nên cần đo.

**Bài 4:** ở `0,02`: \(2 \times 50 = 100\) HP/s. Đổi `0,01`: \(2 \times 100 = 200\) HP/s nếu không sửa code. Dùng `health -= 100f * Time.fixedDeltaTime` mỗi fixed step, kèm giới hạn HP/event phù hợp.

**Bài 5:** trước hết kiểm tra **bỏ 500 Collider cỏ không có gameplay**, giữ mesh/visual như cũ để cô lập physics cost, đồng thời xem callback/query; dùng Profile đo lại. Vì projectile đã có tunneling, tăng fixed timestep có thể làm xuyên vật tệ hơn. Kiểm tra Player/Enemy đứng trên sàn, đạn trúng đúng nhóm, trigger pickup, vật có thể đẩy, cảm giác điều khiển và cả CPU p95 trên thiết bị.

## 16. Checklist trước khi tích hợp vào GAME_UNITY

- [ ] Đã xác định Physics 3D hay Physics 2D; không trộn Collider/Rigidbody của hai hệ.
- [ ] Có bảng quy tắc gameplay cho **những nhóm nào phải va chạm** và nhóm nào không.
- [ ] Đã rà Collider của background, VFX, decor và loại bỏ những Collider không có chức năng.
- [ ] Đối tượng động dùng Dynamic/Kinematic Rigidbody phù hợp; không di chuyển static collider liên tục khi không cần.
- [ ] Collider primitive/compound được chọn theo hình học gameplay, MeshCollider chỉ khi thật sự cần.
- [ ] Trigger được đặt vừa đủ phạm vi, không dùng trigger cực lớn nhận mọi đối tượng nếu không có nhu cầu.
- [ ] Layer Collision Matrix 3D/2D đúng từng hệ; query LayerMask và trigger query được cấu hình riêng.
- [ ] Không dùng filter trong callback như vật thay thế cho collision filtering ở tầng Physics.
- [ ] Không log, Instantiate, tìm scene hoặc cấp phát nặng trong callback hot path.
- [ ] Timestep/Maximum Allowed Timestep được hiểu rõ; không coi số FixedUpdate bằng số render frames.
- [ ] Các hiệu ứng theo giây dùng `Time.fixedDeltaTime`/đồng hồ đúng thiết kế, không phụ thuộc số lần callback.
- [ ] Đã kiểm tra Continuous Collision Detection/Interpolation cho vật nhanh và chuyển động render khi cần.
- [ ] Đã profile CPU Physics/Physics2D và Script FixedUpdate, phân biệt giai đoạn va chạm với sleeping.
- [ ] Có baseline và A/B trên **cùng thiết bị đích**, cùng scene, camera, build flags và số object.
- [ ] Có test Player/Enemy/Projectile/Pickup/trigger/moving platform sau mọi thay đổi layer/timestep.
- [ ] Không giữ một thay đổi chỉ vì FPS tăng nếu nó phá logic va chạm hoặc phản hồi điều khiển.
- [ ] Đã kiểm tra release build và ghi lại số liệu CPU frame, p95, physics step count cùng trade-off.

**Kết luận:** tối ưu CPU vật lý trong Unity là bài toán **giảm đúng công việc** chứ không phải xóa càng nhiều Collider hoặc tăng `Fixed Timestep` càng tốt. Khi dùng Collider có ý nghĩa gameplay, lọc cặp layer không cần thiết, đo contact/solver/callback trong Profiler và thử thay timestep có kiểm soát, bạn có thể giảm tải CPU mà vẫn giữ Player, Enemy, projectile và trigger hoạt động đúng trên thiết bị đích.
