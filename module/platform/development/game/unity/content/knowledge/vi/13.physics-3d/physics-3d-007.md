# Thiết kế layer collision matrix và lọc kết quả truy vấn trong Unity 3D

Trong một game 3D, nhân vật cần đứng trên mặt đất, đạn của người chơi cần trúng kẻ địch nhưng không trúng chính người bắn, vật phẩm cần được nhặt mà không chặn đường di chuyển, còn AI cần dò mục tiêu mà không nhìn xuyên tường. Nếu mọi Collider đều tương tác với mọi Collider khác, dự án dễ xuất hiện va chạm không mong muốn và phải xử lý quá nhiều điều kiện trong mã.

Unity Physics 3D cung cấp **Layer Collision Matrix** để kiểm soát **cặp layer nào được phép tương tác vật lý**, và các API như `Physics.Raycast`, `Physics.OverlapSphere` để **truy vấn những Collider cần quan tâm**. Hai cơ chế bổ trợ nhau nhưng không giống nhau: **ma trận điều khiển các cặp va chạm của mô phỏng**, còn **layer mask của một truy vấn quyết định đối tượng nào được xem xét trong truy vấn đó**.

Bài thuộc chương **Vật lý 3D** của module **GAME_UNITY** – phát triển trò chơi Unity với scene, GameObject, prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Ví dụ dùng **Physics 3D** (`Collider`, `Rigidbody`), không trộn với `Physics2D`.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **Layer**, **Tag**, **Layer Collision Matrix** và **LayerMask**.
2. Thiết kế ma trận va chạm có chủ đích cho Player, Enemy, World, Projectile và Pickup.
3. Cấu hình đúng **Project Settings → Physics → Layer Collision Matrix** và kiểm chứng bằng va chạm thực tế.
4. Tạo mask qua Inspector, `LayerMask.GetMask` hoặc phép dịch bit; tránh nhầm **layer index** với **layer bitmask**.
5. Lọc `Raycast` và `OverlapSphere` theo layer và chính sách trigger, sau đó áp dụng bộ lọc gameplay.
6. Hiểu khi nào `OnCollisionEnter`/`OnTriggerEnter` hoạt động và ảnh hưởng của `Rigidbody`, kinematic, collider, scene và layer.
7. Kiểm soát thay đổi layer runtime, projectile ownership, object pooling và các ngoại lệ có chủ đích.
8. Đo và kiểm thử cấu hình vật lý trong Editor lẫn bản build trên thiết bị đích.

## 2. Layer, Tag và hai kiểu bộ lọc

Mỗi `GameObject` có **một layer** (chỉ số trong phạm vi 0–31) và có thể có **một tag**. Layer thường dùng để phân nhóm đối tượng theo vai trò kỹ thuật như `Player`, `Enemy`, `World`; tag thường dùng để định danh mục đích gameplay, ví dụ `Damageable` hoặc `Checkpoint`.

| Công cụ | Câu hỏi mà nó trả lời | Ví dụ |
| --- | --- | --- |
| **Layer** | GameObject thuộc nhóm vật lý/truy vấn nào? | `Enemy`, `World`, `PlayerProjectile` |
| **Tag** | Đối tượng mang nhãn gameplay nào? | `Collectible`, `Boss` |
| **Layer Collision Matrix** | Hai nhóm có được mô phỏng tương tác vật lý với nhau không? | PlayerProjectile **không** va với Player |
| **LayerMask** trong query | Truy vấn này cần xét collider thuộc nhóm nào? | Raycast bắn súng chỉ xét World và Enemy |
| **Bộ lọc sau query** | Collider đã trúng có đúng mục tiêu theo luật game không? | Không gây sát thương cho đồng đội |

Một đối tượng có thể mang layer `Enemy` nhưng vẫn cần kiểm tra component như `Health` hoặc `Damageable` trước khi nhận sát thương. **Layer là bộ lọc thô**, không nên biến nó thành toàn bộ mô hình luật chơi.

### Một phân biệt rất quan trọng

Giả sử Layer Collision Matrix tắt va chạm giữa `Player` và `Pickup`. Điều này không có nghĩa mọi `Physics.Raycast` từ Player cũng tự bỏ qua Pickup. Raycast có **tham số layerMask và QueryTriggerInteraction riêng**. Ngược lại, một mask Raycast chỉ chọn `Enemy` không làm vật lý giữa Player và World ngừng hoạt động.

~~~mermaid
flowchart TD
    A[Collider / Rigidbody trong scene] --> B[Đường mô phỏng vật lý]
    A --> C[Đường truy vấn Physics API]
    B --> D[Layer Collision Matrix + trạng thái body/collider]
    D --> E[Contact / Trigger events phù hợp]
    C --> F[LayerMask + QueryTriggerInteraction]
    F --> G[RaycastHit / Collider results]
    G --> H[Kiểm tra team, component, khoảng cách, line of sight]
~~~

**Không áp dụng máy móc kết luận từ đường mô phỏng sang đường truy vấn.** Hãy cấu hình và kiểm thử từng đường theo đúng API được sử dụng.

## 3. Thiết kế layer theo vai trò, không theo từng prefab

Với game bắn súng 3D nhỏ, một bộ layer ví dụ có thể là:

| Layer đề xuất | Đối tượng | Mục đích |
| --- | --- | --- |
| `World` | Địa hình, tường, vật cản cố định | Chặn chuyển động, chắn đạn và tia nhìn |
| `Player` | Collider thân nhân vật | Tương tác với World, Enemy và đạn địch |
| `Enemy` | Collider thân địch | Tương tác với World, Player và đạn người chơi |
| `PlayerProjectile` | Đạn do người chơi bắn | Xét World và Enemy, bỏ qua Player |
| `EnemyProjectile` | Đạn do kẻ địch bắn | Xét World và Player, bỏ qua Enemy |
| `Pickup` | Collider trigger của vật phẩm | Chỉ cần phát hiện người chơi phù hợp |
| `Sensor` | Vùng dò trigger chuyên dụng | Chỉ tương tác với các nhóm mục tiêu đã định |

Tên layer là **ví dụ**: cần tạo chúng trong dự án trước khi dùng. Layer của Unity là tài nguyên hữu hạn; các nhóm nên phản ánh **quan hệ tương tác ổn định**, không tạo layer riêng cho từng loại enemy, từng viên đạn hay từng level nếu không có lý do mạnh.

### 3.1. Bảng quyết định va chạm

Trước khi chạm Project Settings, viết ra các cặp tương tác mong muốn:

| Cặp layer | Cho phép? | Giải thích |
| --- | :---: | --- |
| Player ↔ World | Có | Nhân vật đứng trên nền, va vào tường |
| Enemy ↔ World | Có | Kẻ địch bị vật cản chặn |
| Player ↔ Enemy | Có | Tiếp xúc thân đối tượng có thể cần va chạm |
| Player ↔ PlayerProjectile | Không | Tránh đạn của Player trúng chính Player theo layer |
| Enemy ↔ EnemyProjectile | Không | Tránh đạn của địch chạm cơ thể địch cùng nhóm |
| PlayerProjectile ↔ Enemy | Có | Đạn người chơi có thể trúng địch |
| EnemyProjectile ↔ Player | Có | Đạn địch có thể trúng người chơi |
| Mỗi loại Projectile ↔ World | Có | Đạn trúng tường |
| Player ↔ Pickup | Có | Cho phép trigger nhặt vật phẩm |
| Enemy ↔ Pickup | Không | Địch không cần kích hoạt vật phẩm |

**Lưu ý về Pickup:** “Có” ở đây nghĩa là cặp layer không bị lọc bỏ khỏi mô phỏng. Nếu Collider của Pickup có `Is Trigger`, tương tác phù hợp thường tạo **trigger event** thay vì phản ứng đẩy vật thể như va chạm rắn.

Không phải trò chơi nào cũng nên cho Enemy ↔ Enemy hay PlayerProjectile ↔ PlayerProjectile va chạm. Chọn chính sách theo luật chơi; để phần lớn các cặp **không cần thiết** ở trạng thái bị loại bỏ.

### 3.2. Mức độ lọc: layer không thay thế team ownership

Nếu game có nhiều phe, PvP hoặc friendly fire, một layer `PlayerProjectile` chung có thể không đủ biểu diễn “đạn của Player A không gây sát thương cho Player A nhưng có thể gây sát thương cho Player B”. Khi đó:

- Dùng layer để bỏ qua **những nhóm chắc chắn không liên quan**.
- Lưu `owner` hoặc `teamId` trong component Projectile.
- Sau khi truy vấn/trúng collider, kiểm tra owner và luật gây sát thương.
- Nếu có ngoại lệ va chạm cụ thể giữa hai collider, cân nhắc `Physics.IgnoreCollision` với quản lý vòng đời rõ ràng.

Đừng tạo 32 layer cho 32 người chơi chỉ để giải quyết một quan hệ sở hữu có thể kiểm tra trong mã.

## 4. Cấu hình Layer Collision Matrix trong Editor

Thực hiện lần lượt:

1. Trong **Inspector → Layer → Add Layer…** (hoặc giao diện quản lý Layers tương đương), tạo các layer cần thiết.
2. Gán layer cho **GameObject chứa Collider** của prefab Player, Enemy, Projectile, World và Pickup. Nếu một prefab có nhiều Collider nằm ở **các child khác nhau**, kiểm tra layer của từng child: layer không tự đồng bộ với parent trong mọi trường hợp.
3. Mở **Edit → Project Settings → Physics** và tìm **Layer Collision Matrix** của Physics **3D**.
4. Bật các cặp cần tương tác theo bảng ở mục 3; tắt những cặp không cần. Ma trận được thiết kế theo cặp layer, không phải theo từng prefab instance.
5. Lưu scene/prefab và chạy thử va chạm. Bắt đầu từ các tình huống đơn giản: Player đứng trên World, PlayerProjectile đi xuyên Player nhưng trúng Enemy, Pickup kích hoạt với Player.
6. Kiểm tra lại **Physics 3D** nếu dự án cũng có thành phần 2D: **Physics 2D** có ma trận và các API riêng, không chia sẻ hoàn toàn với 3D.

Việc tắt một cặp trong ma trận có thể giảm số cặp đối tượng phải được xử lý bởi mô phỏng, nhưng **không mặc định mọi khung hình sẽ nhanh hơn đáng kể**. Chi phí còn phụ thuộc số collider, hình dạng, Rigidbody, broadphase, solver và cách đặt chúng trong scene.

### 4.1. Cách kiểm tra cặp layer bằng API

~~~csharp
using UnityEngine;

public sealed class LayerMatrixProbe : MonoBehaviour
{
    [SerializeField] private string first = "Player";
    [SerializeField] private string second = "PlayerProjectile";

    [ContextMenu("Check Pair")]
    private void CheckPair()
    {
        int a = LayerMask.NameToLayer(first);
        int b = LayerMask.NameToLayer(second);

        if (a < 0 || b < 0)
        {
            Debug.LogError("Một layer chưa được tạo.", this);
            return;
        }

        bool ignored = Physics.GetIgnoreLayerCollision(a, b);
        Debug.Log(
            $"{first} / {second}: " +
            (ignored ? "bị bỏ qua" : "được phép tương tác"), this);
    }
}
~~~

`GetIgnoreLayerCollision` nhận **chỉ số layer**, không nhận LayerMask. Trường `ignored == true` cho biết cặp layer đang được cấu hình bỏ qua tương tác; vẫn cần kiểm tra Rigidbody/Collider/trigger để biết callback thực tế có được phát hay không.

## 5. LayerMask là bitmask, không phải chỉ số layer

Một `LayerMask` biểu diễn tập hợp layer bằng các bit trong một số nguyên 32-bit. Nếu một GameObject nằm ở **layer index 8**, bit đại diện của nó là:

\[
\mathrm{mask} = 1 \ll 8 = 256
\]

Hai biểu thức sau **không tương đương**:

~~~csharp
int index = LayerMask.NameToLayer("Enemy"); // Ví dụ trả về 8
int wrongMask = index;                       // Sai nếu dùng làm layerMask
int correctMask = 1 << index;                // Chọn layer có index 8
~~~

Với hai hoặc nhiều layer, nên dùng API biểu đạt rõ ý định:

~~~csharp
int targetMask = LayerMask.GetMask("World", "Enemy");
~~~

`LayerMask.GetMask` lấy **tên layer** và trả về mask phù hợp. Những layer phải tồn tại đúng tên. Nếu nhận tên layer từ dữ liệu động, hãy kiểm tra kết quả và tránh ngầm coi mask 0 là “mọi layer” – mask 0 có nghĩa **không chọn layer nào**.

### 5.1. Inspector LayerMask

~~~csharp
using UnityEngine;

public sealed class MaskConfigExample : MonoBehaviour
{
    [SerializeField] private LayerMask hittableLayers;
}
~~~

Trong Inspector, bạn có thể tick nhiều layer cho `hittableLayers` mà không cần tự tính bit. Đây thường là cách tốt khi level designer cần chọn các nhóm mục tiêu khác nhau theo từng prefab hoặc scene.

### 5.2. Các hằng số mặc định

- `Physics.DefaultRaycastLayers` thường được dùng làm layer mask mặc định cho một số phép raycast; nó **loại trừ layer Ignore Raycast**.
- `Physics.AllLayers` đại diện cho tập các layer có thể xét theo mask.
- `QueryTriggerInteraction.UseGlobal` sử dụng cài đặt truy vấn trigger chung của Physics.

Đừng dựa vào default mask khi game có yêu cầu rõ ràng “chỉ trúng World và Enemy”. Truyền **mask tường minh** để người đọc mã hiểu đúng loại Collider được tìm.

## 6. Raycast: lọc đối tượng theo layer và trigger

`Physics.Raycast` bắn một tia từ điểm bắt đầu theo hướng chỉ định; `RaycastHit` cho biết collider bị trúng, vị trí, pháp tuyến và khoảng cách nếu có kết quả.

~~~csharp
using UnityEngine;

public sealed class HitscanWeapon3D : MonoBehaviour
{
    [SerializeField] private Transform muzzle;
    [SerializeField] private LayerMask hitMask;
    [SerializeField, Min(0f)] private float range = 50f;

    public void Fire()
    {
        if (muzzle == null)
            return;

        Ray ray = new Ray(muzzle.position, muzzle.forward);
        if (Physics.Raycast(
                ray,
                out RaycastHit hit,
                range,
                hitMask,
                QueryTriggerInteraction.Ignore))
        {
            Debug.DrawLine(ray.origin, hit.point, Color.red, 1f);
            Debug.Log(
                $"Trúng {hit.collider.name}, cách {hit.distance:F2}m",
                hit.collider);

            // Phần gây sát thương được xử lý sau khi xác nhận
            // team/owner và component gameplay phù hợp.
        }
        else
        {
            Debug.DrawRay(ray.origin, ray.direction * range, Color.green, 1f);
        }
    }
}
~~~

**Thiết lập:** gán `muzzle` theo local +Z của nòng súng, đặt `hitMask` gồm `World` và `Enemy`, để Collider vật cản ở layer World và đối tượng mục tiêu ở Enemy. Gọi `Fire()` từ một input action hoặc nút thử; quan sát tia debug trong Scene View.

### 6.1. Các tham số cần hiểu

| Tham số | Mục đích |
| --- | --- |
| `Ray` hoặc `origin, direction` | Điểm bắt đầu và hướng truy vấn |
| `maxDistance` | Giới hạn khoảng cách; tránh truy vấn xa vô hạn không cần thiết |
| `layerMask` | Chỉ xét Collider trên các layer được chọn |
| `QueryTriggerInteraction.Ignore` | Bỏ qua trigger trong truy vấn này |
| `QueryTriggerInteraction.Collide` | Cho phép xét trigger trong truy vấn này |
| `QueryTriggerInteraction.UseGlobal` | Theo cấu hình Physics queriesHitTriggers toàn cục |

**QueryTriggerInteraction không thay đổi Layer Collision Matrix.** Nó chỉ điều khiển cách **truy vấn này** xử lý Collider có `Is Trigger`.

### 6.2. Tại sao vật trúng đầu tiên quan trọng?

Nếu súng bắn qua một bức tường tới Enemy, mask cần bao gồm **World lẫn Enemy** để tường có thể chặn tia. Nếu mask chỉ gồm Enemy, Raycast có thể “nhìn xuyên” World dù World vẫn chặn vật lý của nhân vật. Đây là lỗi lọc query rất phổ biến.

Một bộ lọc trúng đích thường có hai bước:

1. **Hình học:** tìm vật gần nhất trên đường bắn trong nhóm **vật cản + mục tiêu**.
2. **Gameplay:** nếu collider đầu tiên là Enemy phù hợp, mới áp dụng sát thương; nếu là World, tạo hiệu ứng trúng tường.

Nếu dùng `Physics.RaycastAll` hoặc `Physics.RaycastNonAlloc` để lấy nhiều kết quả, **không giả định thứ tự kết quả được sắp theo khoảng cách**. Hãy sắp xếp hoặc tự tìm hit hợp lệ gần nhất khi luật game đòi hỏi.

### 6.3. Bẫy về điểm bắt đầu và collider bản thân

Theo hành vi raycast chuẩn của Unity, một tia có điểm bắt đầu **nằm bên trong Collider** có thể không phát hiện chính Collider đó. Nếu muzzle nằm trong tường, bạn có thể nhận kết quả khác điều mong muốn. Hãy thử các vị trí muzzle gần vật cản và cân nhắc quy trình xử lý bắn từ camera so với nòng súng.

Ngoài ra, nếu nhân vật có nhiều Collider trên các child cùng layer được chọn, tia có thể trúng chính người bắn. Bạn có thể tách layer, đặt muzzle hợp lý hoặc xác định collider chủ sở hữu và bỏ qua nó trong bước lọc gameplay; khi cần, dùng phương thức truy vấn phù hợp để tìm ứng viên khác thay vì mặc định Raycast đầu tiên không bao giờ trúng self.

## 7. OverlapSphere và lọc kết quả theo gameplay

Không phải tương tác nào cũng là một tia. Để phát hiện kẻ địch trong bán kính, có thể dùng `Physics.OverlapSphere` hoặc `Physics.OverlapSphereNonAlloc`.

~~~csharp
using UnityEngine;

public sealed class NearbyEnemyScan : MonoBehaviour
{
    [SerializeField] private LayerMask enemyLayers;
    [SerializeField, Min(0f)] private float radius = 5f;
    [SerializeField, Min(0.02f)] private float scanInterval = 0.2f;

    private readonly Collider[] buffer = new Collider[32];
    private float nextScanTime;

    private void Update()
    {
        if (Time.time < nextScanTime)
            return;

        nextScanTime = Time.time + scanInterval;

        int count = Physics.OverlapSphereNonAlloc(
            transform.position,
            radius,
            buffer,
            enemyLayers,
            QueryTriggerInteraction.Ignore
        );

        if (count == buffer.Length)
            Debug.LogWarning("Bộ đệm scan có thể bị đầy.", this);

        for (int i = 0; i < count; i++)
        {
            Collider candidate = buffer[i];
            if (candidate == null)
                continue;

            // Ví dụ lọc gameplay: tìm component EnemyTarget trên
            // chính GameObject hoặc một parent của collider.
            EnemyTarget target = candidate.GetComponentInParent<EnemyTarget>();
            if (target == null || !target.isActiveAndEnabled)
                continue;

            Debug.DrawLine(
                transform.position,
                target.transform.position,
                Color.yellow,
                scanInterval
            );
        }
    }
}

public sealed class EnemyTarget : MonoBehaviour
{
    // Marker tối giản cho bài thực hành.
}
~~~

Ví dụ này minh họa hai cấp lọc:

1. **LayerMask + query policy** chọn Collider mà API vật lý có thể trả về.
2. **Component gameplay** xác định Collider đó có thuộc EnemyTarget hợp lệ hay không.

`OverlapSphereNonAlloc` dùng mảng kết quả có sẵn để tránh tạo một mảng mới sau mỗi lần quét. Nhưng nếu có hơn 32 Collider phù hợp, mảng **không chứa toàn bộ kết quả**. Khi `count == buffer.Length`, hãy coi đó là dấu hiệu có thể tràn; cần tăng kích thước, chia không gian, giới hạn mật độ hoặc chuyển sang truy vấn có khả năng lấy đủ kết quả theo yêu cầu game.

**Một đối tượng có thể có nhiều Collider:** vòng lặp trên có thể xử lý cùng một EnemyTarget nhiều lần. Nếu cần “mỗi enemy nhận sát thương đúng một lần”, hãy dùng `HashSet<EnemyTarget>` hoặc một cơ chế dedup theo identity trước khi áp dụng hiệu ứng. Nếu cần **line of sight**, sau OverlapSphere vẫn cần raycast để kiểm tra tường chắn, không mặc định mọi đối tượng trong bán kính đều nhìn thấy nhau.

### Khi nào dùng OverlapSphere có cấp phát?

~~~csharp
Collider[] hits = Physics.OverlapSphere(
    center,
    radius,
    enemyMask,
    QueryTriggerInteraction.Ignore
);
~~~

Phiên bản trả mảng thuận tiện trong logic chạy không thường xuyên. Với nhiều cảm biến gọi mỗi frame, cân nhắc phiên bản không cấp phát và đo bằng **Profiler**; đừng hy sinh tính đầy đủ của kết quả chỉ để tránh một lượng nhỏ cấp phát ở những truy vấn rất hiếm.

## 8. Trigger và collision callback: yêu cầu về Rigidbody

Layer matrix **không tự tạo sự kiện va chạm**. Để Unity phát callback vật lý 3D, phải có Collider và cấu hình body phù hợp.

| Trường hợp | Cấu hình điển hình | Callback mong đợi |
| --- | --- | --- |
| Player đi vào tường | Collider + Rigidbody của Player; Collider của World | `OnCollisionEnter(Collision)` nếu đáp ứng điều kiện collision |
| Player vào vùng nhặt Coin | Collider của Player, trigger Collider của Pickup; ít nhất một physics body phù hợp | `OnTriggerEnter(Collider)` |
| Hai Collider tĩnh không có Rigidbody | Cả hai chỉ là static colliders | Không nên kỳ vọng chúng phát callback chuyển động như hai body động |
| Collider tắt hoặc GameObject inactive | Collider không tham gia mô phỏng như khi active | Không có contact/query bình thường từ Collider inactive |
| Layer pair bị tắt trong matrix | Cặp bị loại khỏi tương tác theo cấu hình | Không trông chờ callback contact/trigger của cặp đó |

Ví dụ Pickup:

~~~csharp
using UnityEngine;

public sealed class PickupTrigger3D : MonoBehaviour
{
    private bool taken;

    private void OnTriggerEnter(Collider other)
    {
        if (taken || !other.CompareTag("Player"))
            return;

        taken = true;
        Debug.Log("Player đã nhặt vật phẩm.", this);
        gameObject.SetActive(false);
    }
}
~~~

**Thiết lập đúng:** Pickup có Collider bật `Is Trigger`, Player có collider và Rigidbody 3D hoặc một cấu hình physics body phù hợp; layer Player ↔ Pickup được cho phép trong matrix. Nếu Player là root còn Collider nằm trên child, kiểm tra tag được gán ở đúng GameObject mà callback đang nhận hoặc tìm owner có chủ đích thay vì giả định mọi child đều có tag Player.

**Lưu ý:** các quy tắc về callback giữa dynamic/kinematic/static Rigidbody và trigger có chi tiết phụ thuộc kiểu body, trạng thái sleep và cách di chuyển. Khi callback không chạy, đừng chỉ sửa script; kiểm tra **layer pair → collider/trigger → rigidbody → trạng thái active → chuyển động thực tế**.

## 9. Thay đổi cấu hình va chạm lúc chạy

Ma trận trong Project Settings là chính sách mặc định của dự án. Khi gameplay có trạng thái đặc biệt (ví dụ chế độ luyện tập hay tạm thời tắt tương tác hai nhóm), có thể dùng:

~~~csharp
int player = LayerMask.NameToLayer("Player");
int projectile = LayerMask.NameToLayer("PlayerProjectile");

if (player >= 0 && projectile >= 0)
{
    Physics.IgnoreLayerCollision(player, projectile, true);
}
~~~

`Physics.IgnoreLayerCollision(layer1, layer2, true)` thay đổi trạng thái bỏ qua va chạm cho **cặp layer trên toàn bộ Physics scene tương ứng**, không phải chỉ cho một viên đạn. Không dùng cách này để tạm miễn va chạm **một instance** nếu các instance khác cần tương tác bình thường.

Đối với cặp Collider cụ thể, có thể dùng:

~~~csharp
Physics.IgnoreCollision(projectileCollider, ownerCollider, true);
~~~

Ví dụ này phù hợp khi một viên đạn không được va vào người tạo ra nó nhưng vẫn có thể va vào đồng đội hoặc người chơi khác theo luật game.

### Vòng đời và hệ quả của ignore

- Việc bật/tắt ignore có thể thay đổi trạng thái những contact/trigger đang tồn tại; không nên mặc định mọi callback Enter/Exit sẽ xuất hiện theo đúng chuỗi ban đầu.
- Cơ chế ignore giữa **hai Collider cụ thể** cần được quản lý lại khi object bị vô hiệu hóa, bị hủy hoặc được lấy từ object pool. Đừng coi cặp ignore cũ là cấu hình vĩnh viễn sau mọi lần tắt/bật.
- Với object pool, mỗi lần spawn Projectile phải gán owner mới, reset state và khôi phục hoặc thiết lập lại các cặp IgnoreCollision cần thiết. Khi trả pool, dọn những quan hệ đặc thù của lượt bắn.
- Nếu dùng `IgnoreLayerCollision` cho một trạng thái tạm thời, xác định ai có quyền đổi lại và lúc nào; nhiều hệ thống cùng đổi chính sách toàn cục có thể gây lỗi khó dự đoán.

### Đổi GameObject.layer ở runtime

~~~csharp
int invulnerableLayer = LayerMask.NameToLayer("InvulnerablePlayer");
if (invulnerableLayer >= 0)
    gameObject.layer = invulnerableLayer;
~~~

Đổi layer có thể làm đối tượng nhận quy tắc khác trong ma trận và trong các query. Nhưng **chỉ GameObject được gán** thay đổi layer; collider nằm trên child không tự đổi layer theo parent. Nếu muốn đổi theo cả hierarchy, cần quy trình áp dụng có kiểm soát, tránh chuyển cả những child đáng ra thuộc layer `Sensor` hoặc `Ignore Raycast`.

Với một trạng thái bất tử ngắn, đôi khi giải pháp đơn giản hơn là **giữ nguyên layer** và cho `DamageReceiver` bỏ qua sát thương trong thời gian bất tử. Chọn theo yêu cầu: có cần xuyên vật lý, tránh raycast, tránh nhận damage hay chỉ thay hình ảnh?

## 10. Tối ưu và kiểm thử hiệu năng

Thiết kế layer giúp loại bỏ tương tác không cần thiết, nhưng hiệu năng vẫn phụ thuộc mật độ Collider, mesh/primitive collider, Rigidbody, tần suất truy vấn và số lượng callback.

Một quy trình đo có ý nghĩa:

1. **Đặt baseline:** một scene với số lượng Player, Enemy, Collider và Projectile xác định.
2. **Đo Physics:** quan sát CPU dành cho Physics simulation, số contact và các bước xử lý liên quan bằng Unity Profiler.
3. **Đo query:** so sánh Raycast/OverlapSphere ở tần suất hiện tại với tần suất giảm xuống (ví dụ scan AI mỗi 0,2 giây thay vì mỗi frame).
4. **Đo GC:** nếu có nhiều query trả mảng mới, so sánh với bộ đệm tái sử dụng; kiểm tra trường hợp bộ đệm đầy.
5. **Đo kết quả gameplay:** tường phải chặn tia, đạn bỏ qua owner, Pickup vẫn nhận đúng Player. Tối ưu không được làm sai luật chơi.
6. **Chạy build trên thiết bị đích:** so sánh frame time và bộ nhớ thực tế, không chỉ kết luận từ Editor.

Để giảm số query đắt, có thể dùng **lọc hai giai đoạn**: một OverlapSphere tìm ứng viên theo khoảng cách/layer ở chu kỳ thấp, rồi chỉ Raycast line of sight cho những ứng viên cần kiểm tra. Không phải lúc nào tổng chi phí cũng nhỏ hơn; đo trên tình huống game thật.

### Bảng kiểm tra lỗi ngắn

| Triệu chứng | Kiểm tra trước tiên |
| --- | --- |
| Đạn xuyên qua tường | Layer World có trong hit mask không? Tia có bắt đầu trong Collider không? |
| Đạn trúng người bắn | Layer của collider owner? Cặp matrix? Owner-filter hoặc IgnoreCollision đã cấu hình chưa? |
| Không nhận OnTriggerEnter | Layer pair, Is Trigger, Rigidbody, enabled/active, tag và vị trí Collider |
| Raycast vẫn thấy vật dù matrix tắt cặp | LayerMask của query đang cho phép; hai cơ chế lọc khác nhau |
| Truy vấn trả rỗng | Sai layer index/mask, mask 0, collider inactive, khoảng cách hoặc trigger bị Ignore |
| AI dò thiếu Enemy ở khu đông | Mảng NonAlloc bị đầy hoặc chưa lọc nhiều collider trên cùng target |
| Lỗi chỉ xuất hiện khi lấy đạn từ pool | Chưa reset owner, layer, ignore pair, collider và state của lượt bắn |
| Unity 2D hoạt động khác 3D | Đang dùng Physics2D/Collider2D/Rigidbody2D, không phải API và matrix 3D |

## 11. Bài thực hành: hai phe, vật cản và vùng nhặt vật phẩm

**Bối cảnh:** tạo scene 3D có Player, hai Enemy, một bức tường, một Pickup trigger và một súng hitscan. Chỉ dùng các layer do bạn tạo trong mục 3.

### Dữ kiện yêu cầu

- `Player` và `Enemy` bị chặn bởi `World`.
- `PlayerProjectile` không tương tác vật lý với `Player`, nhưng được phép trúng `Enemy` và `World`.
- `EnemyProjectile` được phép trúng `Player` và `World`, nhưng không tương tác vật lý với `Enemy`.
- Pickup chỉ phản hồi đúng Player; không chặn Player về mặt va chạm rắn.
- Súng hitscan có **range = 30 m**, query mask gồm `World` và `Enemy`, bỏ qua trigger.
- Sensor tìm Enemy trong **bán kính 5 m**, kiểm tra mỗi **0,2 giây**; có bộ đệm đủ cho ít nhất hai Enemy.
- Khi tường nằm giữa súng và Enemy, hit đầu tiên phải là tường.

### Quy trình thực hiện

1. Tạo layer và thiết lập Layer Collision Matrix theo bảng ở mục 3. Gán layer chính xác trên GameObject **chứa Collider**, bao gồm các child collider nếu có.
2. Dựng mặt sàn/tường bằng BoxCollider; tạo Player và Enemy với Collider và Rigidbody phù hợp. Kiểm chứng Player không xuyên tường.
3. Tạo một pickup với Collider bật `Is Trigger`, gắn `PickupTrigger3D`. Đưa Player qua vùng trigger và xác nhận chỉ Player kích hoạt một lần.
4. Tạo muzzle hướng local +Z và gắn `HitscanWeapon3D`. Đặt `hitMask` gồm World và Enemy, `range = 30`; lần lượt bắn Enemy không có tường, Enemy sau tường và bề mặt World.
5. Gắn `NearbyEnemyScan` lên đối tượng dò, gán mask Enemy, bán kính 5, chu kỳ 0,2 giây. Quan sát tia debug, di chuyển Enemy ra/vào phạm vi.
6. Thử thêm Collider cho child của Enemy nhưng đặt layer sai. Quan sát kết quả query; sửa lại layer và ghi nguyên nhân lỗi.
7. Tạo projectile vật lý nếu muốn mở rộng; gắn owner, dùng layer và `Physics.IgnoreCollision` cho ngoại lệ giữa hai Collider. Lặp spawn/despawn nếu dùng pool.
8. Dùng `LayerMatrixProbe` kiểm tra trạng thái cặp layer. Sau đó đối chiếu bằng va chạm thật để phân biệt **ma trận được bật** với **callback có điều kiện Rigidbody/Collider**.
9. Dùng Unity Profiler khi tăng số lượng Enemy/Projectile, đo sự khác nhau giữa query mỗi frame và query theo khoảng thời gian. Chạy một bản build trên thiết bị mục tiêu.

### Bảng tự đối chiếu

| Phép thử | Kết quả mong đợi |
| --- | --- |
| Player tiếp xúc World | Bị tường/sàn chặn theo vật lý |
| PlayerProjectile và Player | Không sinh tương tác vật lý ngoài ý muốn |
| PlayerProjectile gặp Enemy | Có thể phát hiện/va chạm đúng luật |
| PlayerProjectile gặp World | Tường chặn đường bắn |
| Pickup và Player | Callback trigger xảy ra đúng một lần |
| Hitscan có Enemy phía sau World | Raycast gần nhất trúng World |
| Hitscan bỏ trigger | Collider trigger không được chọn bởi query |
| Sensor bán kính 5 m | Chỉ báo các Enemy phù hợp trong phạm vi query |
| OverlapSphereNonAlloc đầy buffer | Có cảnh báo và chính sách xử lý kết quả thiếu |
| Đổi layer của parent nhưng không đổi child collider | Phát hiện sự khác biệt và sửa cấu hình |
| Chạy build trên thiết bị đích | Không sai luật va chạm, thời gian frame trong mục tiêu |

## 12. Câu hỏi ôn tập

1. Vì sao tắt Player ↔ Pickup trong Layer Collision Matrix khác với bỏ layer Pickup khỏi mask của một Raycast?
2. Với `LayerMask.NameToLayer("Enemy") == 8`, vì sao truyền thẳng số 8 làm layerMask có thể lọc sai? Mask đúng cho layer 8 là bao nhiêu?
3. Tại sao raycast bắn súng cần xét **cả World và Enemy** nếu tường phải chặn đạn?
4. `QueryTriggerInteraction.Ignore` làm gì? Nó có tắt trigger event của mọi Collider trong game không?
5. Khi nào chỉ cần layer, khi nào phải kiểm tra thêm owner, team hoặc component `Health`?
6. Vì sao `OnCollisionEnter` hoặc `OnTriggerEnter` có thể không chạy dù layer pair đã bật?
7. `Physics.OverlapSphereNonAlloc` giải quyết vấn đề gì và có thể gây mất kết quả trong trường hợp nào?
8. Vì sao `Physics.IgnoreLayerCollision` không phù hợp để tắt va chạm chỉ giữa một viên đạn và người bắn?
9. Khi một prefab có Collider trên child, thay đổi `parent.gameObject.layer` có đủ để thay đổi quy tắc của mọi Collider không?
10. Những số liệu và tình huống gameplay nào phải đo để đánh giá một cấu hình layer matrix là vừa đúng vừa hiệu quả?

**Kết luận:** Thiết kế collision bắt đầu từ **bảng quan hệ giữa các nhóm**, không bắt đầu từ một chuỗi `if` trong callback. Dùng **Layer Collision Matrix** để giới hạn tương tác vật lý giữa nhóm, dùng **LayerMask và QueryTriggerInteraction** cho từng phép truy vấn, rồi áp dụng **quy tắc gameplay** cho kết quả. Sau cùng, kiểm thử Collider/Rigidbody/trigger và đo trên bản build thiết bị đích để xác nhận cả tính đúng đắn lẫn hiệu năng.
