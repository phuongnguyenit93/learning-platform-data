# Hiểu vòng đời coroutine khi đối tượng bị vô hiệu hóa hoặc hủy trong Unity

Trong game Unity, nhiều hành vi không cần hoàn tất trong cùng một khung hình: chớp đỏ nhân vật khi nhận sát thương, chờ hai giây rồi hồi sinh, sinh kẻ địch theo từng đợt, đợi animation kết thúc hoặc tải một scene bất đồng bộ. **Coroutine** cho phép diễn đạt những chuỗi công việc trải qua nhiều khung hình bằng C# mà không phải tự viết một bộ đếm trong mọi `Update`.

Tuy nhiên, coroutine **không tồn tại độc lập với đối tượng chạy nó**. Một coroutine có thể tiếp tục khi chỉ tắt một component `MonoBehaviour`, nhưng sẽ bị dừng khi `GameObject` chứa component đó trở nên inactive hoặc bị hủy. Nếu nhầm những trường hợp này, người chơi có thể không hồi sinh, hiệu ứng bị kẹt ở màu đỏ, một thao tác tải tiếp tục chạy không ai kiểm soát, hoặc coroutine cũ can thiệp vào lần sử dụng tiếp theo của prefab trong object pool.

Trong module **GAME_UNITY**, việc hiểu vòng đời coroutine liên quan trực tiếp đến `MonoBehaviour`, scene, GameObject, prefab, hệ vật lý, UI, âm thanh, quản lý tài nguyên và khả năng đo hiệu năng trên thiết bị đích. Bài học thuộc chương **Thời gian và bất đồng bộ**, tập trung vào **đối tượng sở hữu coroutine, tác động của việc bật/tắt/hủy đối tượng, cách dừng và dọn trạng thái**, cùng những ví dụ có thể kiểm chứng trong Unity Editor.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích `IEnumerator`, `StartCoroutine`, `yield return` và việc coroutine thực thi qua nhiều frame.
2. Phân biệt hành vi coroutine khi đặt `MonoBehaviour.enabled = false`, gọi `GameObject.SetActive(false)`, hủy component, hủy GameObject và unload scene.
3. Sử dụng `StopCoroutine` và `StopAllCoroutines` đúng phạm vi, tránh chạy song song hai hiệu ứng không mong muốn.
4. Chọn `WaitForSeconds` hay `WaitForSecondsRealtime` theo tác động mong muốn của `Time.timeScale`.
5. Thiết kế một **coroutine host** còn hoạt động để xử lý việc bật lại một đối tượng đã bị vô hiệu hóa.
6. Đặt lại trạng thái, ngắt đăng ký sự kiện và dọn công việc khi coroutine bị dừng trước lúc kết thúc tự nhiên.
7. Phân biệt coroutine với `Task`, lệnh tải bất đồng bộ và các operation quản lý tài nguyên; viết phép thử lặp lại để xác nhận hành vi.

## 2. Coroutine là gì và không phải là gì?

Trong Unity, một phương thức C# trả về `IEnumerator` có thể được chạy bởi `StartCoroutine` của một `MonoBehaviour`. Những lệnh nằm giữa các điểm `yield` vẫn chạy trên **luồng chính của Unity**, còn `yield return` cho biết khi nào Unity có thể tiếp tục phần còn lại.

Ví dụ một hiệu ứng thông báo theo thời gian:

~~~csharp
using System.Collections;
using UnityEngine;

public sealed class SimpleCountdown : MonoBehaviour
{
    private void Start()
    {
        StartCoroutine(CountDown());
    }

    private IEnumerator CountDown()
    {
        Debug.Log("Bắt đầu đếm.", this);

        yield return new WaitForSeconds(1f);
        Debug.Log("Đã qua khoảng một giây game.", this);

        yield return null;
        Debug.Log("Tiếp tục ở một frame sau.", this);
    }
}
~~~

Khi `StartCoroutine(CountDown())` được gọi, Unity bắt đầu thực thi coroutine cho đến điểm nhường điều khiển phù hợp rồi tiếp tục ở một lần cập nhật sau đó. `WaitForSeconds(1f)` không có nghĩa tạo một thread riêng để ngủ một giây; coroutine **nhường việc thực thi** cho engine.

### Ba điểm cần ghi nhớ

- **Không phải thread nền:** một vòng lặp tính toán nặng trước `yield` vẫn chặn luồng chính và có thể làm đứng hình game. Coroutine không tự tăng tốc thuật toán xử lý CPU.
- **Không phải đồng hồ chính xác đến mili giây:** việc tiếp tục phụ thuộc các frame và lịch cập nhật của engine; một lần chờ có thể kết thúc ở frame sau thời điểm dự kiến.
- **Không phải dữ liệu bền vững:** coroutine là hoạt động runtime. Nếu đối tượng chủ sở hữu bị hủy hoặc game kết thúc, nó không thể tự tiếp tục ở lần mở ứng dụng sau.

~~~mermaid
flowchart LR
    A[StartCoroutine] --> B[Chạy đến yield đầu tiên]
    B --> C[Unity chờ điều kiện yield]
    C --> D{Host còn hoạt động?}
    D -- Có --> E[Tiếp tục IEnumerator]
    E --> F{Còn yield?}
    F -- Có --> C
    F -- Không --> G[Hoàn tất]
    D -- Không --> H[Coroutine bị dừng]
~~~

Ở đây “host” là **`MonoBehaviour` đã gọi `StartCoroutine`**, không nhất thiết là GameObject mà coroutine đang thao tác. Đây là chìa khóa để hiểu vì sao một số coroutine dừng khi đối tượng bị tắt và một số khác vẫn chạy.

## 3. Ai sở hữu một coroutine?

Một coroutine được Unity chạy thông qua một instance `MonoBehaviour`. Chính instance này là **coroutine host**.

~~~csharp
// Cả hai lệnh đều chạy IEnumerator trên "this" MonoBehaviour:
Coroutine handle = StartCoroutine(MyRoutine());
Coroutine other = StartCoroutine(AnotherRoutine());
~~~

Nếu script `PlayerVisual` gọi `StartCoroutine(Flash())`, coroutine thuộc **`PlayerVisual`**. Nếu `GameSessionController` gọi `StartCoroutine(RespawnPlayer())` và bên trong có truy cập `player.SetActive(false)`, coroutine thuộc **`GameSessionController`**, chứ không chuyển sang thuộc Player.

| Chủ sở hữu | Đối tượng coroutine thao tác | Hậu quả khi đối tượng thao tác bị tắt |
| --- | --- | --- |
| `PlayerVisual` trên Player | Chính Player/SpriteRenderer | Tắt GameObject Player khiến coroutine của PlayerVisual dừng. |
| `GameSessionController` đang active | Player | Tắt Player **không tự dừng** coroutine đang chạy trên GameSessionController. |
| `UiController` trên Canvas còn active | Popup con | Tắt popup có thể không ảnh hưởng đến coroutine của UiController nếu host vẫn active. |
| `EnemyAgent` trên prefab Enemy | Mục tiêu Player của Enemy | Hủy Player không tự dừng coroutine của Enemy; coroutine phải kiểm tra tham chiếu target còn hợp lệ. |

**Một lời gọi phương thức không chuyển quyền sở hữu.** Nếu bạn tạo `IEnumerator` từ một component rồi chạy bằng `StartCoroutine` trên **component khác**, host là component đã gọi `StartCoroutine`. Chọn host theo **vòng đời của công việc cần làm**, không chỉ theo vị trí thuận tay để viết mã.

## 4. Bảng vòng đời: khi nào coroutine tiếp tục, khi nào dừng?

Những thao tác thường bị nhầm nhất trong Unity:

| Hành động | Tác động lên coroutine do MonoBehaviour đó chạy | Điều quan trọng |
| --- | --- | --- |
| `enabled = false` trên component `MonoBehaviour` | **Không tự dừng** coroutine đã được khởi chạy | `Update` và nhiều callback thông thường ngừng, `OnDisable` được gọi, nhưng coroutine có thể tiếp tục. |
| `enabled = true` sau đó | Coroutine chưa bị dừng có thể tiếp tục; không phải tự tạo một coroutine mới | Tránh vô tình gọi `StartCoroutine` thêm lần nữa khi bật lại. |
| `gameObject.SetActive(false)` | **Dừng** coroutine trên các `MonoBehaviour` thuộc GameObject trở nên inactive | `OnDisable` được gọi; coroutine đã dừng không tự khôi phục chỉ vì bật lại. |
| Parent của GameObject bị `SetActive(false)` | Coroutine trên các đối tượng con mất `activeInHierarchy` cũng **dừng** | Con có `activeSelf == true` vẫn inactive vì parent. |
| `gameObject.SetActive(true)` | **Không tự tiếp tục** coroutine đã dừng trước đó | Cần khởi chạy một coroutine mới nếu nghiệp vụ yêu cầu. |
| `Destroy(this)` / `Destroy(component)` | Coroutine do component bị hủy chạy **dừng** | Unity quản lý việc hủy theo vòng đời; không trông chờ các lệnh sau `yield` sẽ còn thực thi. |
| `Destroy(gameObject)` | Coroutine của các component trên GameObject bị hủy **dừng** | Các object con cũng bị hủy theo hierarchy. |
| Unload scene có chứa host | Khi host bị hủy do unload, coroutine **dừng** | Ngoại lệ về vòng đời chỉ khi host thực sự được giữ lại, ví dụ root `DontDestroyOnLoad`. |
| `StopCoroutine(...)` | Dừng **coroutine được chỉ định** trên host tương ứng | Không tự dừng mọi coroutine của các component khác. |
| `StopAllCoroutines()` | Dừng **tất cả coroutine trên instance MonoBehaviour gọi lệnh** | Không dừng coroutine của mọi MonoBehaviour khác cùng GameObject. |
| `Time.timeScale = 0f` | Không tự hủy coroutine | Những yield phụ thuộc scaled time có thể chưa tiếp tục; các yield không phụ thuộc scaled time có thể vẫn chạy nếu host hợp lệ. |

Các trường hợp là hành vi vòng đời chuẩn trong Unity. Chi tiết về thứ tự callback và thời điểm hủy có thể chịu ảnh hưởng của phiên bản Unity và cách đối tượng được tạo. Khi nghi ngờ, kiểm thử trên **đúng phiên bản Editor và bản build mục tiêu**.

### 4.1. Vô hiệu hóa component không giống vô hiệu hóa GameObject

~~~csharp
myMovement.enabled = false;
~~~

Lệnh trên tắt `MonoBehaviour` `myMovement`. `OnDisable` sẽ được gọi, nhưng những coroutine do nó khởi chạy **không tự dừng** chỉ vì thuộc tính `enabled` chuyển thành `false`.

~~~csharp
player.SetActive(false);
~~~

Lệnh này khiến Player inactive nếu nó không đang ở trạng thái inactive do parent; các coroutine trên MonoBehaviour của Player bị dừng. Nếu Player nằm trong một parent inactive, chỉ `SetActive(true)` cho Player chưa đủ; cần bảo đảm toàn bộ chuỗi parent cho phép `activeInHierarchy == true`.

### 4.2. OnDisable không phải bằng chứng coroutine đã dừng

`OnDisable` chạy khi component bị vô hiệu hóa **hoặc** khi GameObject của nó không còn active. Nhưng tác động lên coroutine khác nhau:

- Tắt component: `OnDisable` xảy ra, coroutine vẫn có thể tiếp tục.
- Tắt GameObject: `OnDisable` xảy ra, coroutine do script trên GameObject đó chạy bị dừng.

Vì vậy, nếu việc thiết kế đòi hỏi “khi không hoạt động thì **mọi hiệu ứng đang chạy phải ngừng**”, hãy **chủ động `StopCoroutine` trong `OnDisable`**, thay vì dựa vào việc engine tự dừng trong mọi tình huống.

## 5. Thí nghiệm: quan sát lifecycle trong Console

Để nhìn rõ khác biệt, tạo GameObject `Probe` đang active, gắn script sau và mở Console:

~~~csharp
using System.Collections;
using UnityEngine;

public sealed class CoroutineLifecycleProbe : MonoBehaviour
{
    private IEnumerator Pulse()
    {
        int tick = 0;
        while (true)
        {
            Debug.Log(
                $"Pulse {++tick}, enabled={enabled}, " +
                $"activeInHierarchy={gameObject.activeInHierarchy}", this);

            yield return new WaitForSecondsRealtime(0.5f);
        }
    }

    private void Start()
    {
        StartCoroutine(Pulse());
    }

    private void OnEnable()
    {
        Debug.Log("OnEnable", this);
    }

    private void OnDisable()
    {
        Debug.Log("OnDisable", this);
    }

    private void OnDestroy()
    {
        Debug.Log("OnDestroy", this);
    }
}
~~~

Trong Play Mode, làm các thử nghiệm **tách biệt**, bắt đầu lại từ cấu hình sạch khi cần:

1. Để `Probe` active và script enabled: Console ghi `Pulse` khoảng mỗi 0,5 giây thực, phụ thuộc frame.
2. Chỉ bỏ chọn ô enabled của **component `CoroutineLifecycleProbe`** trong Inspector: `OnDisable` được gọi nhưng các log `Pulse` có thể **vẫn tiếp tục**, với `enabled=false`.
3. Bật lại component: coroutine cũ có thể vẫn chạy; `Start` không được gọi lại chỉ vì bật component.
4. Đưa GameObject `Probe` sang inactive bằng ô active ở đầu Inspector: coroutine **dừng**.
5. Bật lại GameObject: coroutine cũ **không tiếp tục** vì đã bị dừng. `OnEnable` xuất hiện, nhưng `Start` không tự lặp lại.
6. Thử hủy GameObject lúc chạy từ một controller khác: coroutine dừng khi host bị hủy.

**Vì sao thí nghiệm dùng `WaitForSecondsRealtime`?** Để việc điều chỉnh `Time.timeScale` không làm nhiễu kết quả quan sát vòng đời. Đây là **script chẩn đoán**, không phải mẫu quản lý coroutine hoàn chỉnh: nó không lưu handle và cố ý không dừng coroutine trong `OnDisable` để làm rõ hành vi mặc định.

### Thử thêm với parent

Tạo cấu trúc:

~~~text
ProbeGroup (GameObject)
└── Probe (GameObject + CoroutineLifecycleProbe)
~~~

Khi gọi `ProbeGroup.SetActive(false)`, `Probe.activeSelf` vẫn có thể là `true` nhưng `Probe.activeInHierarchy` trở thành `false`; coroutine của Probe sẽ dừng vì đối tượng không còn active trong hierarchy. Đây là lỗi thường gặp khi prefab đang nằm trong một object pool có parent inactive.

## 6. StartCoroutine, StopCoroutine và StopAllCoroutines

Các API liên quan:

~~~csharp
Coroutine handle = StartCoroutine(DoWork());
StopCoroutine(handle);

StopAllCoroutines();
~~~

`StartCoroutine` trả về một `Coroutine` handle có thể giữ để dừng **chính lần chạy đó**. Đây thường là cách rõ ràng khi một hiệu ứng có thể bị khởi động lại.

### 6.1. Các cách dừng không nên trộn lẫn

Unity có các dạng gọi `StopCoroutine` nhận handle `Coroutine`, instance `IEnumerator` hoặc tên method dạng chuỗi (tương ứng với cách khởi chạy). Để dễ quản lý:

- Ưu tiên lưu `Coroutine` trả về từ `StartCoroutine` rồi dừng bằng **chính handle ấy**.
- Nếu dùng `IEnumerator`, phải giữ **cùng instance IEnumerator** được khởi chạy; tạo một `IEnumerator` mới rồi truyền vào `StopCoroutine` không bảo đảm dừng được lần chạy cũ.
- Không trộn các dạng dùng chuỗi, `IEnumerator` và `Coroutine` tùy tiện trong cùng luồng nghiệp vụ.
- `StopAllCoroutines` chỉ dừng các coroutine **do MonoBehaviour hiện tại chạy**, không phải toàn bộ GameObject hoặc scene.

Ví dụ một hiệu ứng có thể được kích hoạt nhiều lần:

~~~csharp
private Coroutine currentEffect;

public void RestartEffect()
{
    if (!isActiveAndEnabled)
        return;

    if (currentEffect != null)
        StopCoroutine(currentEffect);

    currentEffect = StartCoroutine(EffectRoutine());
}
~~~

Mã minh họa chưa có `EffectRoutine` và chưa reset trạng thái ở cuối; phần sau sẽ trình bày phiên bản đầy đủ hơn.

### 6.2. Stop không đồng nghĩa chạy mọi câu lệnh dọn ở cuối

Xét một coroutine:

~~~csharp
private IEnumerator DangerousRoutine()
{
    sprite.color = Color.red;
    yield return new WaitForSeconds(1f);
    sprite.color = Color.white;
}
~~~

Nếu coroutine bị dừng trong lúc chờ, **không được dựa vào lệnh `sprite.color = Color.white` ở cuối** để khôi phục giao diện. Lệnh đó chỉ được chạy khi coroutine tiếp tục đến vị trí ấy. Hệ thống phải có đường dọn độc lập, ví dụ trong `OnDisable` hoặc phương thức `CancelAndReset`.

Một số coroutine có cấu trúc `try/finally` hoặc vòng đời của `IEnumerator` có thể tham gia vào việc giải phóng managed resource, nhưng không nên coi **mọi câu lệnh gameplay sau một yield** đều chắc chắn được chạy khi Unity dừng hoặc hủy coroutine. Quy tắc đơn giản là **dọn trạng thái gameplay tường minh khi hủy công việc**.

## 7. Mẫu thực tế: hiệu ứng nhấp nháy không bị kẹt màu

Giả sử Player có `SpriteRenderer` và cần chớp đỏ trong 0,2 giây khi nhận sát thương. Nếu Player bị tắt giữa hiệu ứng, màu phải được khôi phục để khi Player bật lại không giữ màu cũ.

~~~csharp
using System.Collections;
using UnityEngine;

[RequireComponent(typeof(SpriteRenderer))]
public sealed class DamageFlash : MonoBehaviour
{
    [SerializeField, Min(0f)] private float flashSeconds = 0.2f;
    [SerializeField] private Color flashColor = Color.red;

    private SpriteRenderer sprite;
    private Color normalColor;
    private Coroutine flashing;

    private void Awake()
    {
        sprite = GetComponent<SpriteRenderer>();
        normalColor = sprite.color;
    }

    public void Flash()
    {
        if (!isActiveAndEnabled || sprite == null)
            return;

        CancelAndRestore();
        flashing = StartCoroutine(FlashRoutine());
    }

    private IEnumerator FlashRoutine()
    {
        sprite.color = flashColor;
        yield return new WaitForSeconds(flashSeconds);
        sprite.color = normalColor;
        flashing = null;
    }

    private void OnDisable()
    {
        CancelAndRestore();
    }

    private void CancelAndRestore()
    {
        if (flashing != null)
        {
            StopCoroutine(flashing);
            flashing = null;
        }

        if (sprite != null)
            sprite.color = normalColor;
    }
}
~~~

**Cách thử:** gắn `DamageFlash` vào GameObject có SpriteRenderer, gọi `Flash()` từ sự kiện nhận sát thương hoặc nút thử nghiệm; ngay sau đó tắt riêng component hoặc GameObject, rồi bật lại và quan sát màu.

Điểm thiết kế:

1. `Awake` lấy tham chiếu SpriteRenderer một lần và ghi lại màu cơ sở.
2. `Flash` dừng hiệu ứng cũ trước khi bắt đầu hiệu ứng mới; không có hai coroutine cùng thay đổi màu.
3. `OnDisable` chủ động dừng và khôi phục màu, **kể cả khi chỉ `enabled=false`** – trường hợp mà Unity vốn không tự dừng coroutine.
4. Khi GameObject inactive, coroutine do component chạy sẽ bị dừng; đường dọn vẫn bảo đảm màu cơ sở được khôi phục.
5. Không giả định lệnh sau `WaitForSeconds` luôn được chạy.

**Giới hạn:** ví dụ giả định màu SpriteRenderer bình thường là màu đã lưu ở `Awake`. Nếu game có nhiều hệ thống thay màu đồng thời (độc, bất tử, trạng thái team), cần có một hệ thống quản lý màu hoặc phân lớp hiệu ứng để không khôi phục sai trạng thái thực.

## 8. Coroutine không thể tự bật lại GameObject đã tắt nếu host cũng bị tắt

Đây là một bẫy phổ biến:

~~~csharp
private IEnumerator DisableThenEnableSelf()
{
    gameObject.SetActive(false);
    yield return new WaitForSeconds(2f);
    gameObject.SetActive(true); // Không thể trông chờ dòng này chạy.
}
~~~

Coroutine chạy **trên MonoBehaviour thuộc chính GameObject vừa bị tắt**. Khi `gameObject.SetActive(false)` làm host inactive, coroutine dừng. Hai giây sau không có coroutine còn chạy để bật lại object.

### Giải pháp: một host khác vẫn active

Hãy tạo `RespawnCoordinator` nằm trên một GameObject **khác** luôn hoạt động trong suốt thời gian chờ. Coordinator giữ tham chiếu Player, tắt Player rồi tự chờ, sau đó bật lại Player:

~~~csharp
using System.Collections;
using UnityEngine;

public sealed class RespawnCoordinator : MonoBehaviour
{
    [SerializeField] private GameObject player;
    [SerializeField] private Transform spawnPoint;
    [SerializeField, Min(0f)] private float delaySeconds = 2f;

    private Coroutine pendingRespawn;

    public void BeginRespawn()
    {
        if (!isActiveAndEnabled ||
            pendingRespawn != null ||
            player == null ||
            spawnPoint == null)
            return;

        player.SetActive(false);
        pendingRespawn = StartCoroutine(RespawnAfterDelay());
    }

    private IEnumerator RespawnAfterDelay()
    {
        // Sử dụng thời gian thực, không bị timeScale = 0 kéo dài.
        yield return new WaitForSecondsRealtime(delaySeconds);

        if (player != null && spawnPoint != null)
        {
            player.transform.SetPositionAndRotation(
                spawnPoint.position, spawnPoint.rotation);

            // Nếu Player dùng Rigidbody2D/Rigidbody, hãy reset
            // vận tốc/trạng thái vật lý theo API của phiên bản Unity.
            player.SetActive(true);
        }

        pendingRespawn = null;
    }

    private void OnDisable()
    {
        if (pendingRespawn != null)
        {
            StopCoroutine(pendingRespawn);
            pendingRespawn = null;
        }
    }
}
~~~

**Thiết lập scene:** đặt `RespawnCoordinator` trên một GameObject gốc, độc lập với Player, đang active. Gán Player và SpawnPoint trong Inspector. Tạo một nút thử hoặc hệ thống khi Player hết máu gọi `BeginRespawn()`. Khi Player inactive, Coordinator vẫn active nên tiếp tục chờ rồi bật lại Player.

Các điều kiện:

- Nếu `RespawnCoordinator` là **con của Player**, tắt Player cũng tắt Coordinator; cách này **không giải quyết** vấn đề.
- Nếu scene chứa Coordinator bị unload trong lúc chờ, Coroutine cũng dừng khi Coordinator bị hủy. Muốn giữ qua chuyển scene, phải thiết kế chủ sở hữu phù hợp và xử lý việc Player/SpawnPoint cũ có thể bị destroy.
- `WaitForSecondsRealtime` cho phép hồi sinh theo thời gian thực khi `Time.timeScale = 0`, nhưng Unity vẫn phải tiếp tục xử lý frame; nếu ứng dụng bị hệ điều hành tạm dừng hoàn toàn, không có bảo đảm callback chạy đúng theo thời gian đồng hồ khi đang ở nền.
- Chỉ đặt `Transform` trước khi bật lại là ví dụ tối thiểu. Với Player có vật lý, Animator, camera target, vũ khí hoặc state, cần reset đầy đủ trước khi tiếp tục gameplay.

**Phân biệt hai kiểu xử lý:** Nếu chỉ muốn ẩn hình ảnh mà vẫn chạy coroutine trên Player, có thể tắt `SpriteRenderer.enabled` thay vì tắt toàn GameObject. Nhưng lựa chọn này **không tắt collider, AI, input hoặc âm thanh**; phải quyết định chính xác điều gì cần dừng trong luật game.

## 9. Coroutine và các loại thời gian trong Unity

Coroutine có thể chờ nhiều điều kiện khác nhau:

| Lệnh yield | Thời điểm tiếp tục | Phụ thuộc timeScale? | Ví dụ |
| --- | --- | --- | --- |
| `yield return null` | Một frame sau, khi host còn hoạt động | Không phải bộ đếm scaled seconds | Chia quá trình thành nhiều frame |
| `yield return new WaitForSeconds(2f)` | Sau khoảng 2 giây **thời gian game đã scale**, tại một frame phù hợp | **Có** | Chờ hiệu ứng gameplay khi game không bị pause |
| `yield return new WaitForSecondsRealtime(2f)` | Sau khoảng 2 giây **thời gian thực**, tại một frame phù hợp | **Không** | UI, hồi sinh hoặc thông báo cần tiếp tục khi pause |
| `yield return new WaitForFixedUpdate()` | Sau một bước cập nhật vật lý phù hợp | Liên quan lịch fixed timestep | Đồng bộ tác vụ với bước vật lý |
| `yield return new WaitUntil(() => ready)` | Khi điều kiện đúng ở lần Unity kiểm tra tiếp theo | Bản thân predicate không đo scaled time | Chờ trạng thái sẵn sàng |
| `yield return anotherCoroutine` | Khi coroutine được chờ hoàn thành theo cơ chế Unity | Phụ thuộc công việc bên trong | Chạy từng giai đoạn theo thứ tự |
| `yield return asyncOperation` | Khi AsyncOperation hoàn tất | Phụ thuộc loại operation | Chờ scene được tải |

Hai đặc điểm của `WaitForSeconds` cần nhớ: thời gian chờ tính theo **scaled time**, và việc đo chờ bắt đầu theo cơ chế scheduler vào cuối frame hiện tại, không phải một timer có độ chính xác tuyệt đối tại dòng `yield`. Sau khi đủ thời gian, coroutine tiếp tục trên frame phù hợp tiếp theo. Vì vậy, một frame rất dài có thể làm kết quả quan sát khác đúng số mili giây mong đợi.

### 9.1. Khi pause game

~~~csharp
Time.timeScale = 0f;
~~~

Lệnh trên không tự tắt GameObject và không tự hủy các coroutine. Nhưng một coroutine đang chờ `WaitForSeconds` có thể tiếp tục chờ vô thời hạn nếu `timeScale` vẫn là 0. Trong khi đó, một coroutine đang chờ `WaitForSecondsRealtime` có thể tiếp tục khi đến hạn và host còn hoạt động.

Điều này không có nghĩa toàn bộ game vẫn vận hành như trước: các bước vật lý `FixedUpdate` thường không tiếp tục ở `timeScale = 0`. Các đoạn cập nhật UI dựa vào `Time.unscaledDeltaTime` hoặc real time phải được thiết kế riêng.

### 9.2. Khi chờ animation hoặc âm thanh

Không nên tự giả định một clip animation/âm thanh luôn dài đúng một con số giây cố định. Clip có thể bị đổi tốc độ, bị hủy, bị dừng hoặc bị thay thế giữa chừng. Nếu nghiệp vụ cần chắc chắn một state đã kết thúc, có thể lắng nghe callback/sự kiện phù hợp từ Animator, ParticleSystem hoặc hệ thống audio, kết hợp timeout khi cần.

Với `WaitUntil`, nhớ rằng biểu thức điều kiện vẫn phải kiểm tra được: nếu đối tượng chứa điều kiện bị destroy, phải bảo vệ tham chiếu; nếu host của coroutine bị tắt, việc kiểm tra không tiếp tục.

## 10. Đừng nhầm coroutine với async/await hoặc công việc tải tài nguyên

Unity hỗ trợ nhiều cách triển khai thao tác qua thời gian:

- **Coroutine:** `IEnumerator` được Unity scheduler tiếp tục qua các frame, thuộc về host `MonoBehaviour`.
- **`async`/`await` và `Task`:** cơ chế bất đồng bộ của C#, có vòng đời và quy tắc hủy riêng; một tác vụ không tự được hủy chỉ vì GameObject liên quan bị tắt.
- **`AsyncOperation` của Unity:** biểu diễn thao tác như `SceneManager.LoadSceneAsync`, có thể được chờ từ coroutine; operation không trở thành coroutine chỉ vì bạn viết `yield return operation`.
- **Addressables operation handle:** biểu diễn yêu cầu tải và quyền tham chiếu tài nguyên; việc dừng coroutine chờ không thay thế quản lý handle/release.

### 10.1. Ví dụ chờ tải scene

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneLoadExample : MonoBehaviour
{
    [SerializeField] private string sceneName = "Level02";

    public void BeginLoad()
    {
        if (!isActiveAndEnabled)
            return;

        StartCoroutine(LoadSceneRoutine());
    }

    private IEnumerator LoadSceneRoutine()
    {
        if (!Application.CanStreamedLevelBeLoaded(sceneName))
        {
            Debug.LogError("Không tìm thấy scene trong build: "
                           + sceneName, this);
            yield break;
        }

        AsyncOperation operation = SceneManager.LoadSceneAsync(
            sceneName, LoadSceneMode.Single);

        if (operation == null)
            yield break;

        yield return operation;
        // Khi scene cũ bị unload, host đặt trong scene cũ có thể
        // bị hủy. Đừng dựa vào code sau yield trên host cũ.
    }
}
~~~

Đưa `Level02` vào danh sách scene được build (Build Profiles/Build Settings tùy phiên bản), sau đó gọi `BeginLoad` từ một nút UI. Nếu script này thuộc scene cũ và scene cũ bị dỡ khi tải `Single`, host không nhất thiết còn tồn tại để chạy code sau `yield return operation`. Nếu cần màn loading hay logic kết thúc chuyển scene, nên có **scene-transition coordinator** với vòng đời phù hợp hoặc xử lý sự kiện ở phía scene mới.

**Điểm phân biệt:** Nếu một coroutine đang chờ operation bị dừng vì host inactive, điều đó **không phải lệnh hủy operation đã bắt đầu**. Hệ thống phải quản lý operation theo chính API của nó và quyết định điều gì xảy ra khi người chơi đổi màn hoặc yêu cầu không còn hiệu lực.

### 10.2. Addressables và coroutine bị dừng

Giả sử một coroutine làm các bước:

~~~text
Addressables.LoadAssetAsync(...)
          ↓
yield return handle
          ↓
Instantiate prefab
          ↓
Release handle khi xong
~~~

Nếu host bị `SetActive(false)` giữa thời gian chờ, coroutine dừng. Tuy nhiên, **handle tải asset vẫn cần được quản lý**. Nếu chỉ đặt `Addressables.Release(handle)` ở **sau** lệnh `yield return`, mã có thể không chạy đến đó, dẫn đến tài nguyên còn được giữ.

Để tránh lỗi:

1. Quy định đối tượng nào sở hữu operation handle.
2. Lưu handle tại owner, không chỉ trong biến local của coroutine có thể bị dừng.
3. Khi host/scene bị dỡ, có bước dọn handle hoặc hoàn tất quy trình hủy theo API của Addressables.
4. Khi operation trả về sau khi owner không còn cần, không tạo prefab vào scene đã unload.
5. Chỉ `Release` theo đúng số quyền sở hữu đã nhận; tránh double release và không giải phóng asset khi pool/instance còn phụ thuộc.

Không coi `StopCoroutine` hoặc `StopAllCoroutines` là cách hủy chung cho `Task`, tải scene, tải asset hoặc yêu cầu mạng.

### 10.3. So sánh nhanh

| Đối tượng | Ai chịu trách nhiệm hủy/dọn? | Tắt GameObject có đủ không? |
| --- | --- | --- |
| Coroutine trên chính GameObject | Host MonoBehaviour; Unity tự dừng khi GameObject inactive/destroy, game cần dọn state | **Đủ để dừng coroutine**, chưa chắc đủ để hoàn nguyên gameplay state |
| Coroutine trên manager độc lập | Manager host | **Không** nếu chỉ tắt đối tượng mà manager đang thao tác |
| `Task` do code C# khởi tạo | Owner và cơ chế cancellation tương ứng | **Không**, cần thiết kế cancellation/lifetime |
| `AsyncOperation` tải scene | Hệ thống quản lý scene | **Không**, không đồng nghĩa operation bị hủy |
| Addressables handle | Owner tải asset/instance | **Không**, phải quản lý `Release` đúng API và vòng đời |

## 11. Vòng đời coroutine trong object pooling

Đạn, enemy hoặc hiệu ứng dùng object pool thường được **`SetActive(false)` khi trả về pool**, rồi bật lại khi được thuê lần tiếp theo. Điều này có nghĩa các coroutine do script trên object chạy **bị dừng khi trả về pool**. Nhưng trạng thái C# của instance vẫn còn nếu chưa reset.

Ví dụ một projectile sử dụng pool:

~~~text
Lượt bắn A:
  Get → reset → SetActive(true) → StartCoroutine(lifetime)
  Trúng mục tiêu → Release → SetActive(false)
  Coroutine dừng

Lượt bắn B:
  Get cùng instance → reset state/timer → SetActive(true)
  Bắt đầu coroutine mới
~~~

### Lưu ý khi thiết kế

- **`Awake` không chạy lại mỗi lần Get.** Hãy reset các biến như `hasHit`, target, vận tốc, timer, collider, animation ở một phương thức như `ResetForReuse`.
- **`OnEnable` có thể chạy lại** khi object active; nếu khởi chạy coroutine ở đây, phải bảo đảm state đã được gán **trước** khi `SetActive(true)`.
- **`OnDisable` nên chủ động dọn** reference và các hoạt động bên ngoài khi trả pool, không chỉ tin coroutine tự dừng.
- **Coroutine handle cũ không phải một hoạt động còn sống** sau khi GameObject bị inactive. Nếu cần điều khiển lượt mới, hãy cập nhật handle/cờ và khởi chạy lại có chủ đích.
- Không dùng `Destroy(gameObject, 2f)` như một bộ đếm thời gian sống cho object sẽ được tái sử dụng; lệnh hủy đã lên lịch không tự chuyển thành timer reset khi object bị tắt rồi bật lại.
- Nếu các công việc chậm được chạy trên **manager host bên ngoài pool**, việc trả instance về pool **không tự dừng các công việc ấy**. Manager phải theo dõi lượt sử dụng hoặc token hợp lệ để không sửa nhầm object đã được cấp cho lượt mới.

### Mẫu reset theo lượt

~~~csharp
using System.Collections;
using UnityEngine;

public sealed class PooledEffectLifetime : MonoBehaviour
{
    private Coroutine lifetimeRoutine;
    private System.Action<PooledEffectLifetime> release;

    public void BeginUse(
        float seconds,
        System.Action<PooledEffectLifetime> returnToPool)
    {
        CancelLifetime();
        release = returnToPool;

        if (!gameObject.activeInHierarchy)
            return; // Owner phải SetActive(true) trước khi gọi BeginUse.

        lifetimeRoutine = StartCoroutine(Lifetime(seconds));
    }

    private IEnumerator Lifetime(float seconds)
    {
        yield return new WaitForSeconds(Mathf.Max(0f, seconds));
        lifetimeRoutine = null;
        release?.Invoke(this);
    }

    private void OnDisable()
    {
        CancelLifetime();
        release = null;
    }

    private void CancelLifetime()
    {
        if (lifetimeRoutine != null)
        {
            StopCoroutine(lifetimeRoutine);
            lifetimeRoutine = null;
        }
    }
}
~~~

**Luồng gọi đúng cho mẫu:** owner lấy một instance từ pool, reset Transform/renderer/collider, **bật GameObject**, sau đó gọi `BeginUse(seconds, returnToPool)`. Callback `returnToPool` phải có guard tránh trả trùng, vì nhiều đường kết thúc (ví dụ chạm mục tiêu và hết timer) có thể cạnh tranh nhau.

Nếu gameplay cần dữ liệu `BeginUse` **trước `OnEnable`**, hãy tách thành `Configure(...)` khi inactive và `StartLifetime()` sau khi active. Không dùng một phương thức có thứ tự nhập nhằng cho cả hai mục tiêu.

## 12. Tránh race condition ở coroutine chạy lâu

Trong Unity, coroutine trên luồng chính vẫn có thể gặp **lỗi thứ tự sự kiện** dù không chạy song song trên các thread. Ví dụ:

1. Player nhận lệnh hồi sinh A, manager bắt đầu coroutine chờ 2 giây.
2. Một lệnh khác yêu cầu hồi sinh B trước khi A kết thúc.
3. A tiếp tục muộn và bật Player tại vị trí cũ, ghi đè kết quả B.

Có nhiều cách phòng tránh:

- **Một handle duy nhất:** nếu đã có coroutine chờ, bỏ qua yêu cầu mới hoặc `StopCoroutine` rồi tạo yêu cầu mới.
- **Generation/token:** gán số phiên cho mỗi yêu cầu. Sau `yield`, chỉ thực hiện kết quả nếu token vẫn khớp với phiên hiện tại.
- **Kiểm tra tính hợp lệ:** trước khi truy cập, bảo đảm owner còn sống, scene còn phù hợp, target chưa bị destroy.
- **Đường dọn riêng:** khi đóng màn, vô hiệu hóa tính năng hoặc trả prefab về pool, đánh dấu công việc cũ không còn hiệu lực.

Ví dụ ý tưởng bằng generation token:

~~~csharp
private int requestVersion;

public void ReplaceRequest()
{
    int myVersion = ++requestVersion;
    StartCoroutine(HandleRequest(myVersion));
}

private IEnumerator HandleRequest(int version)
{
    yield return new WaitForSecondsRealtime(1f);

    if (version != requestVersion)
        yield break; // Một yêu cầu mới đã thay thế yêu cầu này.

    // Xử lý kết quả khi yêu cầu vẫn còn hợp lệ.
}
~~~

Đây là **mảnh mã minh họa** cần đặt vào một lớp `MonoBehaviour` hợp lệ. Token ngăn **kết quả cũ tác động vào state mới**, nhưng coroutine cũ vẫn chạy đến lúc kiểm tra token. Nếu coroutine đang giữ asset handle, đăng ký event hoặc tạo đối tượng, cần bổ sung cơ chế dọn nguồn lực chứ không chỉ kiểm tra version.

## 13. Checklist thiết kế coroutine an toàn

Trước khi thêm một coroutine vào tính năng game, hãy trả lời:

- **Host là ai?** Coroutine thuộc MonoBehaviour nào? Host có còn active đủ lâu để công việc kết thúc?
- **Điều gì xảy ra nếu component disabled?** Coroutine vẫn có thể chạy; có cần chủ động dừng trong `OnDisable` không?
- **Điều gì xảy ra nếu GameObject inactive/destroy?** Có thao tác gameplay nào cần hoàn nguyên ngay cả khi code sau `yield` không chạy?
- **Ai khởi động lại?** Sau khi object bật lại hoặc được lấy từ pool, coroutine có cần chạy mới không?
- **Có nhiều lần gọi đồng thời?** Lưu một handle, dùng guard hoặc token để tránh hai lần chạy cùng ghi state.
- **Dùng loại thời gian nào?** `WaitForSeconds`, `WaitForSecondsRealtime` hay điều kiện/sự kiện?
- **Ai dọn nguồn lực ngoài coroutine?** AudioSource, event, prefab instance, tải scene, Addressables handle hoặc Task?
- **Vòng đời qua scene?** Scene unload có hủy host không? Nếu manager được giữ xuyên scene, tham chiếu target cũ có còn hợp lệ không?
- **Có kiểm thử nhiều lần?** Chạy Play → Stop → Play, tắt/bật component và GameObject, pause game và trả về pool.

### Các lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Player không bật lại sau 2 giây | Coroutine tự tắt GameObject chứa host | Đưa coroutine sang coordinator vẫn active. |
| Script `enabled=false` nhưng vẫn phát log theo chu kỳ | Coroutine chưa bị dừng bởi việc tắt component | Gọi `StopCoroutine`/`StopAllCoroutines` chủ động trong `OnDisable` nếu cần. |
| Bật lại GameObject nhưng timer không chạy | Coroutine bị dừng khi GameObject inactive, không tự khởi động lại | Khởi chạy coroutine mới ở pha thích hợp sau reset. |
| Sprite giữ màu đỏ sau khi rời scene hoặc tắt object | Lệnh khôi phục màu đặt sau `yield` không chạy | Dọn màu trong `OnDisable`/`CancelAndRestore`. |
| Nhặt vật phẩm nhiều lần sau pooling | Cờ gameplay, coroutine timer hoặc callback còn từ lượt trước | Reset state và hủy subscription mỗi lần Release/Get. |
| Pause khiến thông báo không biến mất | Dùng `WaitForSeconds` phụ thuộc `timeScale` | Cân nhắc `WaitForSecondsRealtime` cho UI thực sự cần thời gian thực. |
| Coroutine chỉ bị dừng trên một script, script khác vẫn chạy | `StopAllCoroutines` chỉ áp dụng cho host gọi lệnh | Xác định đúng MonoBehaviour sở hữu từng coroutine. |
| Tải asset xong sau khi đã rời màn | Dừng coroutine chờ nhưng operation vẫn hoàn tất | Owner quản lý lifecycle của request/handle riêng. |
| Lỗi tham chiếu sau khi target bị destroy | Coroutine của manager vẫn hoạt động, không kiểm tra target | Kiểm tra null/vòng đời, hủy yêu cầu hoặc cấp lại target. |
| Frame bị đứng dù đã dùng coroutine | Công việc nặng chạy liên tục giữa hai điểm `yield` | Chia nhỏ công việc hoặc dùng kiến trúc xử lý phù hợp và đo Profiler. |

## 14. Bài thực hành: hồi sinh, nhấp nháy và tái sử dụng prefab

**Bối cảnh:** tạo một scene Unity 2D có Player với SpriteRenderer và Collider2D, một GameObject `RespawnCoordinator` riêng, một SpawnPoint và nút UI để nhận sát thương. Player có thể bị vô hiệu hóa trong 2 giây và được bật lại. Khi nhận sát thương, Player chớp đỏ trong 0,2 giây. Có một prefab hiệu ứng được tái sử dụng bằng cơ chế pool đơn giản.

### Dữ kiện bài tập

- `DamageFlash` chạy trên Player, nhấp nháy **0,2 giây game** bằng `WaitForSeconds`.
- `RespawnCoordinator` chạy trên GameObject khác đang active, hồi sinh Player sau **2 giây thời gian thực** bằng `WaitForSecondsRealtime`.
- Thử cả `component.enabled = false` và `gameObject.SetActive(false)` để so sánh lifecycle.
- Khi hết hồi sinh, Player ở SpawnPoint; nếu có Rigidbody2D, phải kiểm tra và reset trạng thái vật lý phù hợp.
- Hiệu ứng pool có thể được dùng ít nhất **ba lượt**; mỗi lượt phải có timer mới và không bị ảnh hưởng bởi coroutine lượt trước.
- Không cần hệ thống save game hoặc mạng; đây là một bài thử vòng đời coroutine trong runtime.

### Các bước thực hiện

1. Tạo Player, gắn `DamageFlash` ở mục 7 và một SpriteRenderer. Thiết lập một nút thử gọi `Flash()`.
2. Trong lúc Player đang đỏ, tắt **chỉ component `DamageFlash`**. Ghi Console và kiểm tra màu được phục hồi nhờ `OnDisable`.
3. Bật lại component, gọi `Flash()` lần nữa; giữa lượt chớp, tắt **GameObject Player**. Bật lại từ một controller khác và xác nhận không còn coroutine cũ tác động.
4. Tạo một GameObject root `RespawnCoordinator` không phải con của Player, gắn script ở mục 8, gán Player và SpawnPoint. Gọi `BeginRespawn()` khi Player bị “hạ gục”.
5. Trong lúc đợi hồi sinh, đặt `Time.timeScale = 0f` từ một script điều khiển phù hợp. Kiểm tra coroutine vẫn hồi sinh theo real time nếu host còn active; sau phép thử phải trả `Time.timeScale = 1f` để tiếp tục gameplay bình thường.
6. Chuyển `RespawnCoordinator` thành con của Player để **chủ động tái hiện lỗi**: khi Player tắt thì host cũng inactive, coroutine không hoàn tất. Đặt lại coordinator ở root độc lập sau khi quan sát.
7. Tạo một prefab hiệu ứng với `PooledEffectLifetime`; dùng một controller giữ object inactive rồi bật nó, gọi `BeginUse`, trả object về pool khi timer kết thúc. Lặp lại ít nhất ba lần và quan sát handle/cờ trạng thái.
8. Dùng `CoroutineLifecycleProbe` ở mục 5 để tự kiểm tra khác biệt giữa tắt script, tắt GameObject, tắt parent, hủy object và bật lại.
9. Nếu có Unity Profiler, kiểm tra xem coroutine hoặc hiệu ứng có chạy thừa, có cấp phát GC không mong muốn hoặc còn object tồn tại sau khi chuyển scene không.

### Bảng ghi nhận

| Ca kiểm tra | Kết quả mong đợi | Kết quả thực tế |
| --- | --- | --- |
| Chạy Probe bình thường | Có `Pulse` sau mỗi khoảng 0,5 giây thực | … |
| Tắt `enabled` của Probe | `OnDisable` xuất hiện, `Pulse` vẫn có thể tiếp tục | … |
| Tắt GameObject Probe | Coroutine bị dừng | … |
| Bật lại GameObject Probe | Coroutine cũ không tự tiếp tục | … |
| Flash rồi disable component | Màu Sprite trở về màu cơ sở | … |
| Flash rồi disable GameObject | Không còn coroutine flash cũ | … |
| Tắt Player khi Coordinator đang chờ | Coordinator vẫn đếm, Player được bật lại sau 2 giây thực | … |
| Tạm dừng với `timeScale = 0` | Hồi sinh theo real time, không phụ thuộc scaled wait | … |
| Đặt Coordinator thành con của Player rồi tắt Player | Coroutine hồi sinh của host cũng dừng | … |
| Pool effect dùng lại ba lượt | Mỗi lượt có timer mới, không bị tác động từ lượt cũ | … |
| Hủy scene/host đang chờ | Không có gameplay callback cũ truy cập object đã bị hủy | … |

### Câu hỏi tự kiểm tra

1. Vì sao một coroutine có thể tiếp tục khi `MonoBehaviour.enabled=false` nhưng bị dừng khi `GameObject.SetActive(false)`?
2. Khi gọi `StopAllCoroutines()` trên một component, coroutine trên component khác cùng GameObject có bị dừng không?
3. Vì sao bật lại GameObject không tự khôi phục `IEnumerator` đã bị dừng?
4. Vì sao chỉ đặt lệnh phục hồi màu sau `yield return new WaitForSeconds(...)` là chưa đủ?
5. Nếu Player đã inactive, coroutine bật lại Player nên chạy trên host nào? Host phải thỏa điều kiện gì?
6. `WaitForSeconds` và `WaitForSecondsRealtime` khác nhau thế nào khi `Time.timeScale=0`?
7. Vì sao dừng coroutine chờ `Addressables.LoadAssetAsync` không tương đương với `Release` một handle tài nguyên?
8. Một projectile được trả về pool giữa lúc timer đang chạy. Trước khi dùng lại, bạn phải reset những gì và quản lý callback trả về ra sao?

**Tự đối chiếu:** Bài thực hành đạt yêu cầu khi bạn có thể giải thích **ai sở hữu coroutine**, chỉ ra đúng thời điểm coroutine bị dừng, khôi phục gameplay state dù coroutine kết thúc sớm, dùng host độc lập khi cần bật lại GameObject và không nhầm việc dừng coroutine với hủy những operation hoặc tài nguyên khác. Trong game phát hành, hãy xác minh hành vi trên bản build và thiết bị đích, không chỉ qua một lượt Play trong Editor.
