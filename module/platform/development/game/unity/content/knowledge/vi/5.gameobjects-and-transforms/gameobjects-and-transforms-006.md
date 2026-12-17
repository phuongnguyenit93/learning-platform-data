# Tạo, sao chép, kích hoạt và hủy đối tượng lúc chạy trong Unity

Một màn chơi Unity hiếm khi chỉ có những đối tượng đã được đặt sẵn trong Scene trước khi nhấn **Play**. Đạn được bắn ra, kẻ địch xuất hiện, vật phẩm rơi xuống, hiệu ứng va chạm phát rồi biến mất, menu tạm mở và đóng: tất cả đều liên quan đến **vòng đời của GameObject lúc chạy (runtime)**.

Trong module **GAME_UNITY**, việc tạo, sao chép, kích hoạt và hủy đối tượng phải phối hợp đúng với `Transform`, prefab, component C#/`MonoBehaviour`, hệ vật lý, hình ảnh, âm thanh và tài nguyên. Dùng sai API có thể khiến đối tượng xuất hiện sai vị trí, tự hoạt động trước khi được cấu hình, không nhận tương tác hoặc tiêu tốn bộ nhớ không cần thiết.

Bài này thuộc chương **GameObject và Transform**. Trọng tâm là lựa chọn và dùng đúng `new GameObject`, `Instantiate`, `SetActive` và `Destroy`; hiểu sự khác nhau giữa **vô hiệu hóa** với **hủy**, đồng thời quản lý đối tượng có thể được sử dụng lại.

## 1. Kết quả cần đạt

Sau khi học, bạn có thể:

1. Tạo `GameObject` đơn giản bằng C# và thêm component cần thiết.
2. Sinh instance từ prefab, lựa chọn vị trí/hướng quay/cha và phân biệt tọa độ local với world.
3. Giải thích `activeSelf`, `activeInHierarchy`, `SetActive` và khác biệt với `Behaviour.enabled`.
4. Hủy GameObject hoặc component đúng lúc; phòng tránh xử lý trùng và tham chiếu tới đối tượng đã bị hủy.
5. Quyết định khi nào nên `Instantiate`/`Destroy`, khi nào nên tái sử dụng bằng **object pooling**.
6. Xây dựng và kiểm tra một tình huống game có spawn vật phẩm, nhặt vật phẩm và tạo hiệu ứng ngắn hạn.

## 2. Mô hình vòng đời của GameObject

`GameObject` là đối tượng chứa các component. Bản thân `Transform` cũng là một component; mọi GameObject đều có Transform để xác định vị trí, góc quay, tỷ lệ và quan hệ cha/con. Một GameObject có thể tồn tại nhưng **không hoạt động**, hoặc đang hoạt động rồi được **hủy**.

~~~mermaid
flowchart TD
    A[Tạo GameObject mới hoặc Instantiate prefab] --> B[Thiết lập Transform, tham chiếu, trạng thái]
    B --> C{Cần hiển thị/hoạt động ngay?}
    C -- Có --> D[Hoạt động trong hierarchy]
    C -- Chưa --> E[Tạm không hoạt động]
    E -->|SetActive true khi phù hợp| D
    D -->|SetActive false| E
    D --> F{Không còn cần nữa?}
    E --> F
    F -- Dùng lại --> G[Reset state, trả về pool]
    G --> E
    F -- Hủy --> H[Destroy GameObject hoặc component]
    H --> I[Tham chiếu runtime không còn hợp lệ]
~~~

Các khái niệm cốt lõi:

| Thao tác | API thường dùng | Điều gì xảy ra? | Ví dụ |
| --- | --- | --- | --- |
| **Tạo mới** | `new GameObject(...)` | Tạo GameObject mới trong runtime, có Transform; thêm component theo nhu cầu | Tạo điểm đánh dấu hoặc một đối tượng điều khiển đơn giản |
| **Sao chép** | `Instantiate(prefab)` | Tạo instance dựa trên prefab hoặc một đối tượng mẫu | Sinh enemy, projectile, hiệu ứng |
| **Kích hoạt/tắt** | `SetActive(true/false)` | Đổi trạng thái active cục bộ của GameObject | Mở/tắt bảng menu, cất object vào pool |
| **Bật/tắt component** | `component.enabled = ...` | Đổi trạng thái của component hỗ trợ thuộc tính `enabled` | Tắt script di chuyển hoặc Collider |
| **Hủy** | `Destroy(object)` | Yêu cầu Unity loại bỏ GameObject/component khi xử lý hủy | Xóa đạn trúng mục tiêu hoặc vật phẩm đã nhặt |

**Đừng nhầm:** `SetActive(false)` giữ lại GameObject để có thể bật lại. `Destroy(gameObject)` loại bỏ GameObject; không thể chỉ gọi `SetActive(true)` trên chính đối tượng đó để khôi phục.

## 3. Tạo một GameObject trực tiếp bằng C#

Trong một số tình huống, bạn chỉ cần tạo đối tượng trống hoặc ít component, không cần prefab. Ví dụ sau tạo một điểm đánh dấu khi bắt đầu game:

~~~csharp
using UnityEngine;

public sealed class MarkerCreator : MonoBehaviour
{
    private GameObject marker;

    private void Start()
    {
        marker = new GameObject("RuntimeMarker");
        marker.transform.position = new Vector3(2f, 1f, 0f);
        marker.transform.rotation = Quaternion.identity;
        marker.transform.localScale = Vector3.one;
    }

    private void OnDestroy()
    {
        // Nếu MarkerCreator không còn được dùng, có thể thu dọn đối tượng
        // do nó tạo ra, miễn là marker chưa bị hủy ở nơi khác.
        if (marker != null)
            Destroy(marker);
    }
}
~~~

Thêm `MarkerCreator` vào một GameObject tồn tại trong scene rồi vào Play Mode. Trong Hierarchy, bạn sẽ thấy `RuntimeMarker` được tạo ra. Nó **chưa hiển thị hình ảnh**: chỉ có Transform không đủ để vẽ một sprite hoặc mesh. Nếu cần đối tượng xuất hiện trên màn hình, hãy thêm `SpriteRenderer`, `MeshFilter`/`MeshRenderer` hoặc dùng một prefab đã cấu hình sẵn.

Có thể bổ sung component bằng `AddComponent<T>()`:

~~~csharp
GameObject actor = new GameObject("PhysicsActor");
Rigidbody2D body = actor.AddComponent<Rigidbody2D>();
actor.AddComponent<BoxCollider2D>();
body.gravityScale = 0f;
~~~

Đối tượng ví dụ trên tham gia hệ vật lý 2D nhưng vẫn không có hình ảnh vì chưa có renderer. Để chạy đúng, đoạn code phải được đặt trong một phương thức C# được gọi lúc runtime, chẳng hạn `Start` của một `MonoBehaviour`.

**Điều không nên làm:** dùng `new MyMonoBehaviour()` để tạo script Unity. `MonoBehaviour` phải là component gắn với GameObject; hãy dùng `AddComponent<MyMonoBehaviour>()` hoặc tạo từ một prefab đã gắn sẵn script. Với đối tượng gameplay có nhiều component, prefab thường dễ bảo trì và kiểm thử hơn việc thêm từng component bằng mã.

## 4. Sinh đối tượng từ prefab bằng Instantiate

**Prefab** lưu một cấu hình tái sử dụng của GameObject và các component. Khi gọi `Instantiate`, Unity tạo một instance mới dựa trên mẫu. Các instance có thể nhận trạng thái runtime khác nhau mà không phải sửa prefab asset gốc.

Ví dụ cấu trúc prefab vật phẩm:

~~~text
CoinPrefab (GameObject)
├── Transform
├── SpriteRenderer
├── CircleCollider2D (Is Trigger)
└── CoinPickup (MonoBehaviour)
~~~

Thay vì viết mã tạo lại sprite, collider và script mỗi lần, chỉ cần tham chiếu đến prefab và tạo instance.

### 4.1. Ví dụ spawner hoàn chỉnh

~~~csharp
using UnityEngine;

public sealed class CoinSpawner : MonoBehaviour
{
    [SerializeField] private GameObject coinPrefab;
    [SerializeField] private Transform spawnPoint;
    [SerializeField] private Transform coinContainer;

    public GameObject SpawnCoin()
    {
        if (coinPrefab == null || spawnPoint == null)
        {
            Debug.LogError("CoinSpawner thiếu prefab hoặc spawn point.", this);
            return null;
        }

        GameObject coin = Instantiate(
            coinPrefab,
            spawnPoint.position,
            spawnPoint.rotation,
            coinContainer
        );

        coin.name = "Coin_Runtime";
        return coin;
    }
}
~~~

**Cách thiết lập trong Editor:**

1. Tạo GameObject mang tên `Coin`, thêm `SpriteRenderer`, `CircleCollider2D` và script nhặt xu nếu có.
2. Kéo Coin từ Hierarchy vào Project để tạo prefab, rồi xóa đối tượng mẫu khỏi scene nếu không muốn đặt sẵn.
3. Tạo một GameObject `SpawnPoint`, đặt nó ở vị trí mong muốn. Nếu cần gom các coin vào một nhánh của Hierarchy, tạo `CoinContainer`.
4. Gắn `CoinSpawner` vào GameObject điều phối màn chơi; kéo prefab vào `Coin Prefab`, SpawnPoint vào `Spawn Point` và (tùy chọn) CoinContainer vào `Coin Container`.
5. Từ nút bấm UI hoặc một script điều khiển luồng game, gọi `SpawnCoin()`. Sau mỗi lần gọi, kiểm tra Hierarchy để thấy một instance mới.

`coinContainer` có thể để `null`, khi đó overload được dùng sẽ tạo đối tượng không có cha. Phải lưu ý: nếu `coinContainer` đang inactive, một instance có `activeSelf == true` vẫn có thể không hoạt động trong hierarchy do cha đang inactive.

### 4.2. Các overload Instantiate phổ biến

| Cách gọi | Ý nghĩa chính |
| --- | --- |
| `Instantiate(original)` | Tạo một bản sao của đối tượng mẫu. |
| `Instantiate(original, position, rotation)` | Tạo bản sao và chỉ định vị trí cùng hướng quay trong **world space**. |
| `Instantiate(original, position, rotation, parent)` | Tạo bản sao tại world position/rotation đã chọn và đặt dưới parent được truyền. |
| `Instantiate(original, parent)` | Tạo bản sao cùng parent; cách diễn giải Transform phụ thuộc overload và trạng thái mẫu. |
| `Instantiate(original, parent, instantiateInWorldSpace)` | Cho biết khi có parent mới thì giữ cách định vị theo **world** hay dùng quan hệ **local**. |

Các ví dụ trong bảng biểu thị ý định sử dụng API; khi cần giữ chính xác vị trí world hoặc local, hãy chọn overload rõ ràng và kiểm tra `position`, `localPosition`, `rotation`, `localRotation` sau khi tạo. Đừng chỉ dựa vào hình ảnh đang thấy trong Scene View để kết luận tọa độ đúng.

### 4.3. Sao chép từ prefab và từ instance khác nhau thế nào?

~~~csharp
GameObject a = Instantiate(coinPrefab);
GameObject b = Instantiate(a);
~~~

`a` và `b` là hai GameObject runtime khác nhau. Cả hai tồn tại độc lập và có thể thay đổi trạng thái riêng. `Instantiate(a)` dùng **trạng thái hiện tại của đối tượng mẫu `a`** để tạo bản sao; nếu `a` đã được đổi màu, tắt component hoặc chỉnh một giá trị trước khi clone, bản sao có thể phản ánh trạng thái đó. Trong khi đó, `Instantiate(coinPrefab)` lấy cấu hình từ tham chiếu prefab.

Với mã gameplay lâu dài, nên dùng một nguồn mẫu rõ ràng để tránh việc “nhân bản nhầm” một instance đã biến đổi trong lúc chơi. Đối tượng sinh từ prefab có thể được hiển thị là instance trong Editor, nhưng việc chỉnh instance runtime thông thường **không tự ghi ngược** vào prefab asset.

## 5. Transform: đúng tọa độ và đúng quan hệ cha/con

`Transform` xác định vị trí, góc quay và tỷ lệ của một GameObject, cùng mối quan hệ với parent. Khi tạo đối tượng runtime, cần biết ta muốn thao tác theo **world space** hay **local space**.

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `transform.position` | Vị trí của đối tượng theo hệ tọa độ thế giới. |
| `transform.localPosition` | Vị trí tương đối với parent; nếu không có parent thì tương ứng với vị trí world trong tình huống thông thường. |
| `transform.rotation` | Hướng quay trong world space, biểu diễn bằng quaternion. |
| `transform.localRotation` | Hướng quay tương đối với parent. |
| `transform.localScale` | Tỷ lệ tương đối với parent. |
| `transform.parent` | Transform của đối tượng cha; thay đổi cha làm thay đổi quan hệ phân cấp. |

Ví dụ:

~~~text
LevelRoot                     world x = 10
└── SpawnPoint                local x = 2  → world x = 12
    └── Item                  local x = 1  → world x = 13
~~~

Các số trên minh họa trường hợp **không có rotation và scale khác 1**. Khi parent bị xoay hoặc scale, chuyển đổi local/world sẽ phức tạp hơn, nên tránh suy luận rằng world position luôn chỉ là phép cộng từng trục.

### 5.1. Đặt parent khi chạy

~~~csharp
item.transform.SetParent(coinContainer, true);
~~~

Tham số `true` yêu cầu Unity cố gắng **giữ nguyên vị trí/hướng quay/scale world** khi đổi parent, đồng thời điều chỉnh local transform tương ứng. Ngược lại:

~~~csharp
item.transform.SetParent(coinContainer, false);
~~~

`false` giữ các giá trị local transform khi đổi parent, nên world transform có thể đổi theo parent mới. Với các đối tượng UI dưới Canvas hoặc một hệ thống inventory, lựa chọn `true`/`false` có thể dẫn đến kết quả khác hẳn. Nếu cần đặt local position chính xác, có thể gọi `SetParent(..., false)` rồi gán `localPosition`/`localRotation` rõ ràng.

### 5.2. Transform và Rigidbody

Nếu GameObject tham gia vật lý, không nên tùy tiện thay đổi Transform liên tục trong `Update` rồi mong hệ vật lý xử lý như một chuyển động đúng quy tắc. Với đối tượng dùng `Rigidbody2D` hoặc `Rigidbody`, hãy chọn cách di chuyển phù hợp với kiểu body và phiên bản Unity, chẳng hạn đặt vận tốc, tác dụng lực hoặc dùng `MovePosition` theo `FixedUpdate` trong tình huống thích hợp.

Đặt vị trí sinh ban đầu bằng `Instantiate(prefab, spawnPosition, spawnRotation)` là thao tác hợp lý. Phần **chuyển động sau khi sinh** cần thống nhất với hệ vật lý 2D hay 3D của game.

## 6. Kích hoạt, vô hiệu hóa: SetActive không phải Destroy

`gameObject.SetActive(false)` thay đổi trạng thái **active cục bộ** của GameObject, khiến đối tượng không còn hoạt động trong hierarchy nếu các điều kiện khác thỏa mãn. Đối tượng vẫn tồn tại và có thể bật lại sau đó.

~~~csharp
gameObject.SetActive(false); // Tạm dừng/ẩn đối tượng
gameObject.SetActive(true);  // Cho đối tượng hoạt động trở lại
~~~

Hai thuộc tính quan trọng:

- `activeSelf`: giá trị active được đặt trực tiếp cho GameObject bằng Inspector hoặc `SetActive`.
- `activeInHierarchy`: GameObject có **thực sự hoạt động trong toàn bộ cây cha/con** hay không.

Nếu một parent inactive, con dù có `activeSelf == true` vẫn có `activeInHierarchy == false`.

~~~text
EnemyGroup            activeSelf = false
└── Enemy              activeSelf = true
                      activeInHierarchy = false
~~~

Khi bật lại `EnemyGroup`, `Enemy` có thể hoạt động trở lại nếu bản thân nó và các parent khác cho phép. Bật `Enemy` bằng `SetActive(true)` trong khi parent vẫn inactive **không làm parent bật lên**.

### 6.1. SetActive và enabled

| Thao tác | Phạm vi ảnh hưởng | Ví dụ |
| --- | --- | --- |
| `gameObject.SetActive(false)` | Toàn GameObject và các con phụ thuộc trạng thái hierarchy | Tạm cất enemy hoặc toàn bộ popup UI |
| `myBehaviour.enabled = false` | Một component `Behaviour` cụ thể | Dừng script điều khiển nhưng giữ đối tượng |
| `collider.enabled = false` | Một Collider cụ thể | Ngừng nhận va chạm từ collider đó |
| `renderer.enabled = false` | Khả năng hiển thị của renderer cụ thể | Ẩn sprite nhưng có thể vẫn giữ vật lý và logic |
| `canvasGroup.interactable = false` | Tương tác UI tùy cấu hình | Chặn thao tác ở một nhóm UI, không đồng nghĩa tắt toàn GameObject |

Lựa chọn phụ thuộc **ý đồ gameplay**. Nếu muốn một kẻ địch tạm ngừng AI nhưng vẫn hiển thị và có thể bị trúng đạn, thường nên tắt script AI hoặc thay đổi state của nó, thay vì tắt toàn bộ GameObject.

### 6.2. Tác động lên MonoBehaviour và coroutine

Khi trạng thái `activeInHierarchy` chuyển đổi, Unity thông thường gọi `OnEnable`/`OnDisable` cho các `MonoBehaviour` có liên quan đến trạng thái hoạt động. Tắt GameObject bằng `SetActive(false)` cũng dừng coroutine đang chạy trên các MonoBehaviour của GameObject đó. Bật lại đối tượng **không tự tiếp tục coroutine đã dừng**.

Ngược lại, chỉ đặt `myBehaviour.enabled = false` không nhất thiết dừng coroutine mà `MonoBehaviour` đó đã khởi chạy. Nếu tính năng cần tạm dừng chính xác, hãy quản lý coroutine và state một cách tường minh.

~~~csharp
using UnityEngine;

public sealed class SimpleVisibility : MonoBehaviour
{
    public void Hide()
    {
        gameObject.SetActive(false);
    }

    public void Show()
    {
        gameObject.SetActive(true);
    }

    private void OnEnable()
    {
        Debug.Log("Đối tượng bắt đầu hoạt động.", this);
    }

    private void OnDisable()
    {
        Debug.Log("Đối tượng ngừng hoạt động.", this);
    }
}
~~~

Để gọi `Show`, cần có một đối tượng **khác đang hoạt động** giữ tham chiếu đến GameObject bị tắt, ví dụ controller của scene. Nếu chính script trên GameObject đã inactive đang chờ `Update` hoặc input của nó để gọi `Show`, callback đó sẽ không chạy như mong muốn.

## 7. Khởi tạo instance trước khi cho hoạt động

Một prefab enemy có thể cần biết **mục tiêu di chuyển** ngay khi được sinh. Nếu sử dụng một prefab đang active, các callback như `Awake` và `OnEnable` có thể chạy trong lúc gọi `Instantiate`, **trước** khi bên tạo có cơ hội gọi phương thức `Initialize` trên instance vừa trả về.

Ví dụ dễ lỗi:

~~~csharp
EnemyAI enemy = Instantiate(enemyPrefab, spawnPosition, Quaternion.identity);
enemy.Initialize(playerTransform);
~~~

Đoạn mã trên có thể hợp lý nếu `EnemyAI` chỉ cần `playerTransform` ở `Start` hoặc sau bước `Initialize`. Nhưng nếu `Awake`/`OnEnable` đã truy cập mục tiêu, logic có thể chạy quá sớm.

### Mẫu khởi tạo với prefab ban đầu inactive

Để bảo đảm đối tượng **chưa active trong hierarchy khi đang gán dữ liệu**, có thể cấu hình root của prefab là inactive trong Inspector:

~~~csharp
using UnityEngine;

public sealed class EnemyFactory : MonoBehaviour
{
    [SerializeField] private EnemyAgent enemyPrefab;
    [SerializeField] private Transform player;
    [SerializeField] private Transform spawnPoint;

    public void CreateEnemy()
    {
        if (enemyPrefab == null || player == null || spawnPoint == null)
        {
            Debug.LogError("EnemyFactory thiếu tham chiếu.", this);
            return;
        }

        // Yêu cầu: root prefab enemyPrefab được cấu hình inactive.
        EnemyAgent enemy = Instantiate(
            enemyPrefab,
            spawnPoint.position,
            spawnPoint.rotation
        );

        enemy.Initialize(player);
        enemy.gameObject.SetActive(true);
    }
}

public sealed class EnemyAgent : MonoBehaviour
{
    private Transform target;

    public void Initialize(Transform newTarget)
    {
        target = newTarget;
    }

    private void Update()
    {
        if (target == null)
            return;

        // Tại đây có thể dùng target để tính chuyển động hợp lệ.
    }
}
~~~

Khi prefab được cấu hình inactive, bản sao lúc tạo cũng inactive, cho phép cấp dependency trước khi bật. Hãy kiểm tra **trạng thái của instance sau Instantiate** trong phiên bản Unity đang dùng và bảo đảm không có script khác kỳ vọng nhân vật sẽ tự hoạt động ngay khi spawn.

**Đừng dùng cách sau với prefab active:** tạo instance active rồi lập tức gọi `SetActive(false)` để “trì hoãn” `Awake`/`OnEnable`. Các callback đó có thể đã chạy trước khi `Instantiate` trả về. Ngoài ra, không nên coi thứ tự gọi `Awake` giữa các GameObject trong scene là cố định nếu không có hợp đồng khởi tạo rõ ràng.

## 8. Hủy đối tượng đúng lúc bằng Destroy

`Destroy` là thao tác yêu cầu Unity loại bỏ GameObject hoặc component. Hai ví dụ:

~~~csharp
Destroy(gameObject);    // Hủy GameObject này cùng các component/con của nó.
Destroy(myComponent);  // Chỉ hủy component được chỉ định.
~~~

Unity thực hiện việc hủy theo vòng đời engine; `Destroy` **không đồng nghĩa xóa ngay lập tức tại chính dòng lệnh**. Một lệnh hủy thông thường được xử lý sau vòng cập nhật hiện tại, trước khi render. Vì vậy, mã vẫn cần có trạng thái đánh dấu để tránh một sự kiện xử lý nhiều lần trong thời gian yêu cầu hủy chưa hoàn tất.

Có thể hẹn hủy sau một khoảng thời gian tính bằng giây:

~~~csharp
Destroy(gameObject, 2f); // Yêu cầu hủy sau khoảng 2 giây.
~~~

Trong API trên, thời gian chờ chịu ảnh hưởng của game time và `Time.timeScale`. Nếu game đang tạm dừng với `Time.timeScale = 0`, một lệnh hủy có delay phụ thuộc scaled time có thể không diễn ra theo thời gian thực người dùng mong đợi.

### 8.1. Ví dụ viên đạn tự hủy sau thời gian tồn tại

~~~csharp
using UnityEngine;

public sealed class ProjectileLifetime : MonoBehaviour
{
    [SerializeField, Min(0.1f)] private float lifetimeSeconds = 3f;

    private void Start()
    {
        Destroy(gameObject, lifetimeSeconds);
    }
}
~~~

Gắn `ProjectileLifetime` vào prefab đạn dùng `Instantiate`. Sau khi đối tượng được tạo và active, `Start` lên lịch cho nó bị hủy sau khoảng thời gian chỉ định, kể cả nếu đạn không chạm mục tiêu.

**Chú ý:** Mẫu trên phù hợp với **đạn dùng một lần**. Nếu chuyển prefab sang object pooling và tắt/bật lại nhiều lần, một lệnh `Destroy` đã đặt lịch không trở thành bộ đếm reset khi kích hoạt lại; đối tượng có thể bị hủy ngoài ý muốn. Với pooling, dùng bộ đếm thời gian và cơ chế trả về pool có thể reset được.

### 8.2. Ví dụ nhặt xu, ngăn xử lý va chạm trùng

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public sealed class CoinPickup : MonoBehaviour
{
    private Collider2D triggerCollider;
    private bool collected;

    private void Awake()
    {
        triggerCollider = GetComponent<Collider2D>();
    }

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (collected || !other.CompareTag("Player"))
            return;

        collected = true;

        if (triggerCollider != null)
            triggerCollider.enabled = false;

        Debug.Log("Đã nhặt xu.", this);
        // Tại đây có thể thông báo bộ đếm điểm/âm thanh/UI.
        Destroy(gameObject);
    }
}
~~~

**Điều kiện chạy ví dụ:** gắn tag `Player` cho GameObject phù hợp; coin có Collider2D được bật **Is Trigger**; cặp va chạm 2D có cấu hình hợp lệ, thường ít nhất một phía có `Rigidbody2D`. Hai bên phải dùng component **2D** nhất quán; `Collider`/`Rigidbody` 3D không phát sự kiện `OnTriggerEnter2D`.

Cờ `collected` ngăn tính điểm hoặc thông báo nhặt xu nhiều lần trước khi lệnh hủy hoàn tất. Khi gameplay cần phát âm thanh, tạo hiệu ứng và tăng điểm, nên thực hiện hoặc phát sự kiện **một lần** trước khi hủy; không để UI giữ tham chiếu trực tiếp vào Coin đã bị hủy.

### 8.3. Destroy so với DestroyImmediate

Unity còn có `DestroyImmediate`, nhưng đây chủ yếu là công cụ cho tình huống **chỉnh sửa trong Editor**. Trong gameplay runtime thông thường, nên dùng `Destroy` để Unity quản lý việc hủy theo vòng đời an toàn. Không thay `Destroy` bằng `DestroyImmediate` trong logic Play Mode chỉ để “hết thấy đối tượng ngay”.

Khi hủy cha của một hierarchy, các con của cha cũng bị hủy. Khi hủy **một component** bằng `Destroy(component)`, GameObject và những component khác có thể vẫn tồn tại.

## 9. Vòng đời, callback và tham chiếu sau khi hủy

Lúc spawn, active/inactive và destroy, các callback `MonoBehaviour` có thể ảnh hưởng trực tiếp đến hành vi game:

| Sự kiện/vòng đời | Callback thường liên quan | Cần lưu ý |
| --- | --- | --- |
| Instance active được tạo | `Awake`, `OnEnable`, rồi `Start` trước lần cập nhật đầu | Đừng đặt dependency sau `Instantiate` nếu `Awake`/`OnEnable` đã cần dependency ấy. |
| GameObject được bật trở lại | `OnEnable` | Có thể dùng để khởi tạo vòng hoạt động mới, nhưng phải tránh đăng ký event trùng. |
| GameObject bị tắt | `OnDisable` | Dọn đăng ký sự kiện; coroutine gắn với GameObject bị dừng. |
| Component bị tắt | `OnDisable` của component đó | Không đồng nghĩa tất cả component/GameObject đều dừng. |
| GameObject bị hủy | `OnDisable` và `OnDestroy` trong điều kiện thích hợp | Dọn liên kết, nhưng không thiết kế hệ thống lệ thuộc mù quáng vào một callback. |

Đáng chú ý, tài liệu Unity lưu ý `OnDestroy` chỉ được gọi cho những GameObject đã từng active. Vì thế, nếu tạo một object inactive rồi hủy mà không bao giờ kích hoạt, không nên dựa vào `OnDestroy` như cơ chế **duy nhất** để hoàn tất nghiệp vụ hoặc giải phóng một tài nguyên thuộc chủ sở hữu khác.

### Tham chiếu tới Unity Object đã bị destroy

~~~csharp
GameObject spawned = Instantiate(coinPrefab);
Destroy(spawned);
// Không tiếp tục coi spawned là GameObject đang sống.
~~~

Biến C# `spawned` có thể vẫn giữ một tham chiếu managed sau khi đối tượng native của Unity đã được hủy. `UnityEngine.Object` có hành vi so sánh `== null` riêng để biểu thị object đã bị destroy. Trước khi truy cập một đối tượng có khả năng bị hủy hoặc chuyển scene, hãy kiểm tra tính hợp lệ phù hợp:

~~~csharp
if (spawned != null)
{
    spawned.SetActive(true);
}
~~~

Kiểm tra null không biến một object đã hủy thành object sống; nếu cần dùng lại, phải **spawn object mới** hoặc dùng một object còn tồn tại trong pool. Tránh dùng các tham chiếu scene cũ trong static cache hoặc singleton sau khi scene bị unload.

### Cảnh và đối tượng tồn tại xuyên scene

Theo vòng đời thông thường, GameObject trong một scene sẽ bị hủy khi scene đó được unload. Một số đối tượng cần sống qua nhiều màn, chẳng hạn dịch vụ âm thanh hoặc GameSession; Unity cung cấp `DontDestroyOnLoad` để giữ chúng xuyên các lần tải scene.

~~~csharp
private void Awake()
{
    DontDestroyOnLoad(gameObject);
}
~~~

Mẫu trên chỉ nên dùng khi GameObject thực sự có vòng đời cấp ứng dụng; lời gọi áp dụng phù hợp cho GameObject root hoặc component thuộc root. Nếu mỗi lần trở về menu lại tạo một service mới mà không kiểm tra instance hiện có, game có thể tích lũy nhiều AudioManager, đăng ký event hoặc UI. Cần có chiến lược tạo một instance, tránh nhân bản và dọn tài nguyên khi ứng dụng kết thúc.

## 10. Object pooling: tái sử dụng thay vì tạo rồi hủy liên tục

Spawn và hủy một vài object là bình thường. Nhưng với hàng trăm viên đạn, hạt hiệu ứng, vật phẩm hay enemy xuất hiện và biến mất liên tục, việc gọi `Instantiate`/`Destroy` quá thường xuyên có thể gây chi phí khởi tạo, cấp phát bộ nhớ và garbage collection.

**Object pool** duy trì một tập các instance để sử dụng lại:

~~~mermaid
flowchart LR
    A[Pool chứa object inactive] -->|Lấy một instance| B[Reset vị trí và gameplay state]
    B --> C[SetActive true]
    C --> D[Đối tượng hoạt động]
    D -->|Hết thời gian/trúng mục tiêu| E[Reset và SetActive false]
    E -->|Trả về pool| A
~~~

Thay vì hủy, một viên đạn có thể gọi cơ chế `Release` của pool khi trúng mục tiêu; pool tắt object và giữ lại để lần bắn sau tái sử dụng. Unity có API `UnityEngine.Pool.ObjectPool<T>` ở những phiên bản hỗ trợ; với dự án cũ hơn có thể dùng cấu trúc quản lý riêng phù hợp.

### 10.1. Những gì phải reset khi dùng pool

| Loại state | Ví dụ cần làm mới khi lấy từ pool |
| --- | --- |
| Transform | Vị trí spawn, rotation, scale cần thiết |
| Vật lý | Vận tốc, trạng thái rigidbody, lực còn dư |
| Gameplay | Máu, mục tiêu, chủ sở hữu, số lần va chạm, bộ đếm thời gian |
| Collider | Bật trở lại nếu trước đó bị vô hiệu hóa |
| Hiệu ứng | Dừng hoặc phát lại ParticleSystem/Animator đúng trạng thái |
| Audio | Âm thanh trước đó có cần dừng hay không |
| Event | Hủy listener cũ và đăng ký listener mới đúng một lần |

Một ví dụ rút gọn về luồng tái sử dụng:

~~~csharp
// Ý tưởng bên trong hệ thống quản lý pool:
// 1. Nhận GameObject inactive từ pool.
// 2. Đặt lại Transform, vận tốc, mục tiêu, timer, event.
// 3. Gọi gameObject.SetActive(true).
// 4. Khi xong: gameObject.SetActive(false), reset và trả về pool.
~~~

**Lưu ý thứ tự:** Nếu `OnEnable` của object cần sử dụng target, vị trí hoặc state đã reset, hãy thiết lập các dữ liệu ấy **trước khi** bật object. Không đặt phương thức `SetActive(true)` lên đầu rồi mới cập nhật trạng thái nếu gameplay có callback phụ thuộc vào trạng thái khởi tạo.

### 10.2. Khi nào pooling không đáng làm?

Object pooling tiêu tốn bộ nhớ vì giữ các instance không hoạt động. Pool quá lớn còn khiến quản lý state và debug phức tạp. Nếu một boss xuất hiện một lần hoặc một bảng popup được tạo rất ít, `Instantiate`/`Destroy` có thể đủ đơn giản và hiệu quả.

Hãy dùng Unity Profiler để đo số lượng object đang được tạo/hủy, CPU time, GC allocation, frame time và dung lượng bộ nhớ trên thiết bị đích. Chỉ chuyển sang pooling khi tần suất hoặc chi phí thực sự đáng kể và có thể kiểm soát tốt việc reset.

**Sai lầm cần tránh:** thêm `Destroy(gameObject, 2f)` vào prefab rồi mang prefab đó vào pool. Lệnh hủy đã được lên lịch không tự bị hủy bỏ chỉ vì GameObject bị disable; một object tái sử dụng có thể bất ngờ bị hủy giữa lượt tiếp theo. Hãy thiết kế timer có thể reset và trả object về pool thay vì đặt lệnh Destroy có delay.

## 11. Tình huống hoàn chỉnh: vật phẩm và hiệu ứng nhặt xu

Giả sử bạn xây dựng một scene 2D:

~~~text
GameplayScene
├── Player (tag Player, Rigidbody2D, Collider2D, PlayerController)
├── CoinSpawner (CoinSpawner.cs)
├── SpawnPoint
├── CoinContainer
├── UI/ScoreLabel
└── GameSession

CoinPrefab
├── SpriteRenderer
├── CircleCollider2D (Is Trigger)
└── CoinPickup
~~~

Luồng gameplay:

1. Controller của màn gọi `CoinSpawner.SpawnCoin()` để tạo một Coin tại world position của SpawnPoint.
2. Coin xuất hiện với renderer và trigger collider đã được cấu hình trong prefab.
3. Player đi qua collider, `OnTriggerEnter2D` kiểm tra tag `Player` và đánh dấu Coin đã được nhặt.
4. Logic điểm tăng **một lần**, UI hiển thị số xu mới; có thể tạo hiệu ứng từ một prefab khác và phát âm thanh một lần.
5. Coin bị `Destroy`. Nếu có nhiều Coin được tạo lặp lại với tần suất cao, nhóm có thể chuyển sang trả Coin về pool sau khi thiết kế bước reset.

Có thể ghi sự kiện nhặt xu bằng C# event để tách logic vật phẩm khỏi UI:

~~~csharp
using System;
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public sealed class CoinWithEvent : MonoBehaviour
{
    public static event Action CoinCollected;

    private bool collected;
    private Collider2D ownCollider;

    private void Awake()
    {
        ownCollider = GetComponent<Collider2D>();
    }

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (collected || !other.CompareTag("Player"))
            return;

        collected = true;
        ownCollider.enabled = false;
        CoinCollected?.Invoke();
        Destroy(gameObject);
    }
}
~~~

Một `GameSession` còn hoạt động có thể đăng ký `CoinWithEvent.CoinCollected` để cập nhật điểm và UI, đăng ký ở thời điểm thích hợp và hủy đăng ký tương ứng khi vòng đời kết thúc. Vì đây là **static event**, nếu tắt Domain Reload trong Enter Play Mode Options mà không reset subscription hoặc quản lý vòng đời, handler có thể còn qua nhiều lượt Play. Bài ví dụ dùng event để minh họa luồng thông báo; trong game thực tế cần quyết định rõ **ai là chủ sở hữu điểm, ai reset điểm, ai cập nhật HUD**.

Đối với hiệu ứng nhặt xu, có thể `Instantiate` một prefab ParticleSystem tại vị trí Coin **trước khi hủy Coin**, đồng thời quy định cơ chế hủy hoặc trả hiệu ứng về pool khi hoàn thành. Không đặt hiệu ứng làm **con của Coin** nếu cần nó tiếp tục hiển thị sau khi Coin bị hủy, vì hủy cha sẽ hủy cả con.

## 12. Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Hướng khắc phục |
| --- | --- | --- |
| Gọi `new GameObject` nhưng không thấy gì | Object chỉ có Transform, chưa có renderer | Thêm renderer/asset hoặc tạo từ prefab có hình ảnh |
| Coin xuất hiện lệch chỗ | Nhầm `localPosition` và `position` hoặc đổi parent không phù hợp | Kiểm tra world/local và `SetParent` |
| `Instantiate` chạy nhưng object không hiện | Prefab hoặc parent inactive; renderer tắt; camera không nhìn tới | Kiểm tra `activeSelf`, `activeInHierarchy`, renderer và camera |
| `Awake`/`OnEnable` bị lỗi null lúc spawn | Dependency được truyền sau `Instantiate`, callback đã chạy trước | Khởi tạo theo pha, dùng prefab inactive khi phù hợp hoặc thiết kế callback không cần dữ liệu chưa có |
| Nhặt một Coin bị cộng điểm hai lần | Va chạm/callback trùng trước khi lệnh hủy hoàn tất | Cờ `collected` và tắt collider sau lần xử lý đầu |
| Object tắt rồi không tự bật lại | Script trên chính object inactive không còn được cập nhật | Để một controller đang active gọi `SetActive(true)` |
| Đạn bị xóa khi đang dùng lại từ pool | Lệnh `Destroy` với delay cũ còn hiệu lực | Không lên lịch Destroy cho object được tái sử dụng; dùng timer reset và pool Release |
| Tắt object nhưng vẫn nghe âm thanh hoặc callback | AudioSource hay listener được quản lý ngoài object, subscription chưa được dọn | Xem ai sở hữu âm thanh/event; dọn đúng vòng đời |
| Sau đổi scene, tham chiếu cũ lỗi | Scene object bị hủy nhưng field/static cache còn giữ | Xóa hoặc nhận lại tham chiếu khi tạo scene mới |
| Game giật khi bắn nhiều | Sinh/hủy nhiều object, có thể GC hoặc CPU spike | Profile rồi cân nhắc object pooling |

## 13. Thực hành từng bước

**Bài tập:** Tạo game thu thập vật phẩm ngắn bằng Unity 2D. Mục tiêu là có thể sinh ba Coin khi chạy, nhặt đủ ba xu và cập nhật bộ đếm. Sau đó thử nghiệm tắt/bật đối tượng và so sánh `Destroy` với tái sử dụng.

**Yêu cầu dữ kiện của bài tập:**

- Một scene 2D với một Player, một SpawnPoint, một CoinContainer và một nhãn hiển thị tiến độ.
- Một Coin prefab chứa SpriteRenderer, Collider2D dạng trigger và script nhặt xu.
- Player có tag `Player` và một cấu hình Collider2D/Rigidbody2D hợp lệ.
- Khi chưa nhặt: điểm `0/3`; sau mỗi Coin khác nhau: `1/3`, `2/3`, `3/3`.
- Mỗi Coin chỉ làm tăng bộ đếm **một lần**.

**Các bước triển khai:**

1. Tạo một GameObject trống bằng `new GameObject` khi Play và xác nhận nó có Transform trong Hierarchy.
2. Tạo prefab Coin, dùng `CoinSpawner` để `Instantiate` ba Coin ở các vị trí world khác nhau.
3. Đặt CoinContainer dưới một GameObject cha dịch chuyển được. Quan sát giá trị `position` và `localPosition` trước/sau khi đổi cha.
4. Tắt CoinContainer bằng `SetActive(false)`. Kiểm tra sự khác nhau giữa `activeSelf` và `activeInHierarchy` của một Coin con; bật lại và xác nhận Coin hoạt động.
5. Cho Player nhặt từng Coin; đánh dấu đã nhặt, tăng điểm một lần, sau đó `Destroy` Coin. Theo dõi chúng biến mất khỏi Hierarchy sau khi Unity xử lý hủy.
6. Tạo một prefab hiệu ứng ngắn khi nhặt. Thử tạo hiệu ứng làm con của Coin rồi hủy Coin để quan sát vì sao hiệu ứng cũng biến mất; sau đó tạo effect ở parent độc lập.
7. Thử làm một phiên bản dùng pool: tắt Coin đã nhặt, reset vị trí/collider/cờ `collected` khi lấy lại, rồi bật đối tượng. So sánh tính đúng qua ba lượt nhặt liên tiếp.
8. Nếu có điều kiện, tăng số lượng vật phẩm và ghi Profiler trước/sau pooling. Nêu rõ số lượng object, thiết bị/Editor và kết quả đo thực tế.

**Bảng tự ghi nhận:**

| Phép thử | Kết quả mong đợi | Kết quả thực tế |
| --- | --- | --- |
| `new GameObject` | Tồn tại object với Transform nhưng không tự có sprite | … |
| `Instantiate` ba Coin | Có ba instance độc lập | … |
| `SetParent` và di chuyển cha | Tọa độ local/world đổi theo cách đã chọn | … |
| Tắt CoinContainer | Coin con có `activeInHierarchy == false` | … |
| Bật CoinContainer | Các Coin có `activeSelf == true` hoạt động trở lại | … |
| Nhặt một Coin | Cộng điểm một lần; Coin bị hủy | … |
| Hủy parent đang chứa effect | Effect con cũng bị hủy | … |
| Dùng lại object từ pool | State/collider/hiệu ứng được reset đúng | … |

### Câu hỏi tự kiểm tra

1. Khi nào nên dùng `new GameObject`, khi nào nên dùng `Instantiate(prefab)`? Hãy so sánh bằng ví dụ Coin và UI popup.
2. Một child có `activeSelf == true` nhưng `activeInHierarchy == false`. Điều này chứng tỏ điều gì về trạng thái parent?
3. Vì sao `Destroy(gameObject)` không hoàn toàn tương đương với `SetActive(false)`? Trường hợp nào việc vô hiệu hóa tốt hơn?
4. Nếu một enemy cần target ngay trong `OnEnable`, tại sao `Initialize` gọi sau `Instantiate` có thể quá muộn? Nêu cách xử lý.
5. Một hiệu ứng ParticleSystem cần tiếp tục phát sau khi Coin biến mất. Bạn nên tạo hiệu ứng ở đâu trong Hierarchy?
6. Những trạng thái nào phải reset trước khi tái sử dụng một projectile từ pool?

**Tự đối chiếu:** Người học đạt mục tiêu khi có thể giải thích chính xác vòng đời GameObject và các component; thao tác đúng Transform world/local, active của parent/child; tránh xử lý lặp trước khi Destroy hoàn tất; sử dụng prefab hợp lý và chỉ chuyển sang pooling khi đã kiểm tra lợi ích, chi phí và cách reset state.
