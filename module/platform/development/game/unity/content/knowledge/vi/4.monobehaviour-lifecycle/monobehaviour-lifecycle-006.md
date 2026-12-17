# Lấy và lưu tham chiếu component thay vì tìm kiếm lặp lại trong Unity

Trong Unity, hành vi của một đối tượng được ghép từ các **component** gắn trên `GameObject`. Chẳng hạn, nhân vật 2D có thể dùng `Rigidbody2D` để chịu tác động vật lý, `Collider2D` để phát hiện va chạm, `SpriteRenderer` để hiển thị hình ảnh và một hoặc nhiều script `MonoBehaviour` để điều khiển gameplay. Khi script cần làm việc với component khác, nó phải biết **đối tượng cần gọi đang ở đâu**.

Một sai lầm phổ biến là tìm cùng một component nhiều lần trong `Update` hoặc `FixedUpdate` dù tham chiếu đó không thay đổi trong suốt vòng đời của nhân vật. Cách viết này vừa lặp công việc tìm kiếm, vừa che giấu quan hệ phụ thuộc, khiến code khó kiểm tra khi scene và prefab trở nên phức tạp.

Bài học thuộc chương **MonoBehaviour** của module **GAME_UNITY**, tập trung vào cách **lấy tham chiếu đúng thời điểm, lưu để tái sử dụng và làm mới khi đối tượng thay đổi**. Đây là kỹ năng nền tảng khi lập trình game Unity bằng C#, tích hợp vật lý, hình ảnh, âm thanh, UI và quản lý tài nguyên; nó cũng hỗ trợ đo và cải thiện hiệu năng trên thiết bị đích.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt component, `GameObject` và biến tham chiếu C# đến component.
2. Chọn giữa gán qua Inspector, `GetComponent<T>()`, `TryGetComponent<T>()`, tìm trong cha/con hoặc truyền tham chiếu khi tạo prefab.
3. Cache tham chiếu trong `Awake` hoặc một bước khởi tạo phù hợp để tránh tìm kiếm lặp lại mỗi frame.
4. Giải quyết lỗi thiếu component, tham chiếu mất hiệu lực sau khi đối tượng bị hủy và thay đổi giữa các scene.
5. Đo kiểm đúng chỗ bằng Unity Profiler, kiểm tra cả tính chính xác và tốc độ trên nền tảng đích.

## 2. Tham chiếu component là gì?

Trong C#, một biến kiểu `Rigidbody2D` có thể giữ tham chiếu đến **một instance** `Rigidbody2D` đã được Unity tạo. Script sử dụng biến đó để gọi phương thức hoặc truy cập thuộc tính, ví dụ `AddForce`. Biến tham chiếu **không tạo ra component mới**; để một `GameObject` có component, component phải được thêm trong Editor, có trên prefab, hoặc được thêm bằng API phù hợp như `AddComponent`.

Ví dụ một nhân vật:

~~~text
Player (GameObject)
├── Transform
├── SpriteRenderer
├── Rigidbody2D
├── CapsuleCollider2D
└── PlayerJump (MonoBehaviour)
       └── body ──────► Rigidbody2D trên Player
~~~

Trong ví dụ này, trường `body` của `PlayerJump` là một tham chiếu đến component `Rigidbody2D` đã tồn tại trên chính GameObject `Player`. Nếu cần nhảy mỗi lần người chơi bấm nút, script có thể gọi `body.AddForce(...)` nhiều lần mà không cần tìm lại component ở mỗi lần bấm.

Ba thao tác cần phân biệt:

- **Tìm/lấy tham chiếu:** gọi `GetComponent<Rigidbody2D>()` hoặc nhận qua Inspector để biết component nào đang cần dùng.
- **Lưu tham chiếu (cache):** giữ kết quả trong một trường, ví dụ `private Rigidbody2D body;`.
- **Sử dụng component:** gọi `body.AddForce(...)`, `audioSource.Play()` hoặc cập nhật `spriteRenderer.flipX` khi gameplay yêu cầu.

Cache là một cách **tránh làm lại việc tìm kiếm đã biết kết quả**, không có nghĩa Unity sao chép component hoặc dữ liệu của nó sang một đối tượng mới.

## 3. Vì sao nên tránh tìm kiếm lặp lại?

Hãy xem một kiểu viết chưa hợp lý:

~~~csharp
using UnityEngine;

public class PlayerVisualBad : MonoBehaviour
{
    private void Update()
    {
        // Tìm component lần nữa ở mỗi khung hình.
        GetComponent<SpriteRenderer>().flipX = transform.position.x < 0f;
    }
}
~~~

Ở đây `GetComponent<SpriteRenderer>()` được gọi mỗi frame dù `SpriteRenderer` vẫn nằm trên cùng GameObject. Nếu cảnh có nhiều nhân vật, việc tìm kiếm thừa có thể lặp lại hàng trăm hoặc hàng nghìn lần mỗi giây. Thao tác gán `flipX` cũng đang chạy mỗi frame dù trạng thái có thể không đổi; đó là một vấn đề riêng cần cân nhắc nếu đo được chi phí.

Phiên bản lưu tham chiếu:

~~~csharp
using UnityEngine;

[RequireComponent(typeof(SpriteRenderer))]
public class PlayerVisual : MonoBehaviour
{
    private SpriteRenderer spriteRenderer;

    private void Awake()
    {
        spriteRenderer = GetComponent<SpriteRenderer>();
    }

    public void FaceLeft(bool faceLeft)
    {
        spriteRenderer.flipX = faceLeft;
    }
}
~~~

`GetComponent` chỉ được gọi khi component khởi tạo; khi hướng nhìn thay đổi, script gọi `FaceLeft` với giá trị phù hợp. `[RequireComponent]` báo với Unity rằng script cần `SpriteRenderer` trên cùng GameObject và giúp bổ sung component khi gắn script. Vẫn phải kiểm tra prefab và những đối tượng có sẵn từ trước khi dự án thay đổi cấu trúc.

### Chi phí thực tế cần hiểu đúng

Không nên tuyên bố mỗi lần `GetComponent<T>()` đều tạo một đối tượng managed hoặc gây một lần garbage collection. Chi phí phụ thuộc API, cách dùng, phiên bản Unity và số component phải xét. Lợi ích chắc chắn của cache là **không phải tìm đi tìm lại cùng một quan hệ** và làm rõ dependency trong code.

Một ví dụ đơn giản: nếu 200 đối tượng gọi cùng một phép tìm trong mỗi `Update` ở tốc độ 60 FPS, ta có thể có tới **12.000 lượt gọi mỗi giây**. Đây chỉ là phép nhân số lần gọi, **không phải số đo thời gian thực thi**. Để biết có nghẽn hiệu năng hay không, cần đo bằng Profiler trên tình huống thật, nhất là khi dự án chạy trên điện thoại hoặc máy cấu hình thấp.

Nguyên tắc hữu ích: **cache tham chiếu dùng nhiều lần và có vòng đời ổn định; tránh xây hệ thống cache phức tạp chỉ vì một phép tra cứu hiếm khi xảy ra**.

## 4. Các cách lấy tham chiếu thường dùng

| Cách lấy | Tìm ở đâu? | Khi nào nên dùng? | Điểm cần lưu ý |
| --- | --- | --- | --- |
| `[SerializeField]` và kéo thả trong Inspector | Đối tượng được gán trực tiếp | Tham chiếu đến UI, âm thanh, spawn point hoặc component ở GameObject khác đã biết | Cần xác minh không bỏ trống; prefab asset có giới hạn tham chiếu đối tượng trong scene. |
| `GetComponent<T>()` | Component trên **cùng** GameObject | Dependency cố định trên nhân vật, viên đạn, prefab | Trả về `null` nếu không có component phù hợp. |
| `TryGetComponent<T>(out value)` | Component trên **cùng** GameObject | Component có thể không tồn tại; muốn xử lý nhánh thành công/thất bại | Trả về `bool` cho biết tìm được hay không. |
| `GetComponentInChildren<T>(...)` | GameObject hiện tại và cây con | Tìm `Animator`, renderer, component con đã có cấu trúc ổn định | Có thể gặp nhiều kết quả; chọn mục tiêu rõ ràng. |
| `GetComponentInParent<T>()` | GameObject hiện tại và chuỗi cha | Vật va chạm con muốn biết controller ở object cha | Phụ thuộc cấu trúc hierarchy; thay đổi cấu trúc có thể làm sai mục tiêu. |
| `GetComponents<T>()` | Nhiều component phù hợp trên GameObject | Cần thao tác trên toàn bộ các component cùng kiểu | API trả mảng thường tạo kết quả mới; cân nhắc overload dùng `List<T>` khi lặp thường xuyên. |
| Truyền qua phương thức `Initialize(...)` | Đối tượng tạo ra bằng `Instantiate` hoặc được game bootstrap quản lý | Prefab động cần biết mục tiêu hoặc service của scene | Bên tạo phải bảo đảm truyền tham chiếu hợp lệ. |
| Tìm toàn scene, ví dụ `FindFirstObjectByType<T>()` | Các object đang được tìm trong scene | Khởi tạo một lần trong tình huống thật sự không có tham chiếu trực tiếp | Không nên dùng trong `Update`; các API tìm object thay đổi theo phiên bản Unity. |

Các phương thức tìm trong con/cha có quy tắc riêng với GameObject không hoạt động; ví dụ `GetComponentInChildren<T>(true)` yêu cầu tìm cả đối tượng con inactive. Nếu muốn đúng **một** component, một trường `[SerializeField]` gán trực tiếp thường dễ kiểm soát hơn việc tùy ý chọn kết quả đầu tiên từ cây có nhiều component cùng kiểu.

## 5. Mẫu chuẩn: cache component trên chính GameObject trong Awake

Trong vòng đời `MonoBehaviour`, `Awake` thường phù hợp để lấy component ở cùng GameObject: component đã tồn tại khi script bắt đầu thực thi, và trường được chuẩn bị trước khi script nhận các tương tác gameplay sau đó.

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class PlayerImpulse : MonoBehaviour
{
    [SerializeField, Min(0f)] private float impulse = 5f;
    private Rigidbody2D body;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();

        if (body == null)
        {
            Debug.LogError("PlayerImpulse cần Rigidbody2D.", this);
            enabled = false;
        }
    }

    public void Jump()
    {
        if (!isActiveAndEnabled || body == null)
            return;

        body.AddForce(Vector2.up * impulse, ForceMode2D.Impulse);
    }
}
~~~

Để thử, tạo GameObject 2D có `Rigidbody2D` và collider, thêm `PlayerImpulse`, rồi dùng một script điều khiển input hoặc một lời gọi gameplay phù hợp để gọi `Jump()`. Việc nhân vật có “được phép nhảy” khi đang đứng trên đất, có giới hạn nhảy liên tục hay không là luật game cần triển khai riêng; ví dụ ở đây chỉ minh họa **lấy một lần và sử dụng nhiều lần**.

Giải thích:

1. `body` là trường của instance, giữ tham chiếu trong suốt vòng đời component.
2. `Awake` gọi `GetComponent<Rigidbody2D>()` đúng một lần cho mỗi lần khởi tạo component.
3. `Jump` sử dụng tham chiếu đã lưu; nếu script không hoạt động hoặc component không hợp lệ thì không tác động vật lý.
4. `[RequireComponent]` mô tả dependency bắt buộc và giúp Editor cấu hình GameObject khi thêm script.
5. Kiểm tra `null` tạo thông báo rõ khi prefab bị cấu hình sai; không nên âm thầm tiếp tục với dữ liệu thiếu.

**Lưu ý về vật lý:** dùng `Rigidbody2D` với Collider2D và hệ physics 2D; không trộn với `Rigidbody`/Collider của hệ 3D. Nếu xử lý lực liên tục, có thể gom logic áp lực vào `FixedUpdate` theo thiết kế vật lý. Phép gọi `AddForce` từ một hành động nhảy cụ thể trong ví dụ không nhằm minh họa toàn bộ hệ thống input hay motor vật lý.

### Vì sao là Awake chứ không phải Update?

`Awake` được dùng cho thiết lập tham chiếu mà bản thân component cần có trước khi chạy hành vi chính. `Update` chạy lặp theo frame; vì thế nếu tham chiếu không thay đổi, tìm lại trong `Update` chỉ thêm chi phí và che sự phụ thuộc.

Không phải mọi thứ đều phải được lấy trong `Awake`. Ví dụ, một service do GameManager tạo trong `Awake` có thể chưa sẵn sàng nếu một script khác cũng tìm nó trong `Awake`: **thứ tự `Awake` giữa các GameObject khác nhau không được mặc định bảo đảm**. Với dependency được dựng theo nhiều bước, nên dùng cách truyền tham chiếu tường minh, bootstrap có thứ tự xác định hoặc thời điểm `Start` thích hợp sau các bước `Awake`, thay vì dựa vào may rủi.

## 6. Khi tham chiếu được gán qua Inspector

Tham chiếu ngoài GameObject hiện tại thường dễ quản lý bằng `[SerializeField]`. Ví dụ, một script quản lý kết quả có một nhãn TextMeshPro để hiển thị số xu:

~~~csharp
using TMPro;
using UnityEngine;

public sealed class CoinHud : MonoBehaviour
{
    [SerializeField] private TMP_Text counterLabel;

    private void Awake()
    {
        if (counterLabel == null)
        {
            Debug.LogError("Chưa gán Counter Label trong Inspector.", this);
            enabled = false;
        }
    }

    public void ShowProgress(int current, int required)
    {
        if (!isActiveAndEnabled || counterLabel == null)
            return;

        counterLabel.text = current + "/" + required;
    }
}
~~~

Để dùng ví dụ, tạo Canvas và nhãn TextMeshPro, thêm `CoinHud` vào một GameObject phù hợp, sau đó kéo component nhãn vào trường `Counter Label` trong Inspector. Như vậy `ShowProgress` không cần gọi `GameObject.Find` hoặc tìm nhãn trên Canvas mỗi khi số xu thay đổi.

`[SerializeField]` cho phép trường `private` được Unity serialize và hiển thị trong Inspector (với kiểu trường được Unity hỗ trợ). Nó **không tự điền tham chiếu** và không biến tham chiếu thành kiểu toàn cục. Khi thiếu liên kết, chương trình cần thông báo lỗi rõ ràng hoặc sử dụng một phương án dự phòng hợp lệ.

### Prefab asset và đối tượng scene

Đây là điểm rất dễ mắc lỗi:

- Một **prefab asset** trong Project có thể lưu liên kết đến component thuộc chính prefab, object con của prefab hoặc asset hợp lệ, nhưng không lưu cố định một tham chiếu trực tiếp đến một **scene object** chỉ tồn tại trong một scene cụ thể.
- Một **prefab instance đã đặt trong scene** có thể được gán tham chiếu tới đối tượng khác cùng scene; liên kết này thuộc dữ liệu của instance/scene.
- Prefab được `Instantiate` lúc chạy thường cần nhận các tham chiếu scene như Player, camera hay điểm đích từ nơi tạo nó.

Vì vậy, nếu một Enemy prefab cần đuổi theo Player đang có trong scene, hãy dùng **dependency injection đơn giản qua phương thức khởi tạo** thay vì cố kéo scene Player vào trường của prefab asset.

## 7. Prefab động: truyền tham chiếu từ nơi tạo

Giả sử một enemy được sinh bằng `Instantiate` và phải đuổi theo Player. Thiết kế rõ ràng là để spawner cung cấp `Transform` mục tiêu cho enemy.

~~~csharp
using UnityEngine;

public sealed class TargetFollower : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 2f;
    private Transform target;

    public void Initialize(Transform newTarget)
    {
        target = newTarget;
    }

    private void Update()
    {
        if (target == null)
            return;

        transform.position = Vector3.MoveTowards(
            transform.position,
            target.position,
            speed * Time.deltaTime
        );
    }
}
~~~

Spawner được cấu hình trên một GameObject của scene:

~~~csharp
using UnityEngine;

public sealed class EnemySpawner : MonoBehaviour
{
    [SerializeField] private TargetFollower enemyPrefab;
    [SerializeField] private Transform spawnPoint;
    [SerializeField] private Transform player;

    public void SpawnEnemy()
    {
        if (enemyPrefab == null || spawnPoint == null || player == null)
        {
            Debug.LogError("EnemySpawner thiếu một tham chiếu.", this);
            return;
        }

        TargetFollower enemy = Instantiate(
            enemyPrefab,
            spawnPoint.position,
            spawnPoint.rotation
        );

        enemy.Initialize(player);
    }
}
~~~

Đoạn mã `TargetFollower` di chuyển trực tiếp `Transform`, phù hợp với minh họa chuyển động đơn giản **không sử dụng Rigidbody**. Nếu enemy có chuyển động vật lý và va chạm, cần thiết kế motor vật lý riêng phù hợp với `Rigidbody2D` hoặc `Rigidbody`.

Ưu điểm của cách này:

1. `TargetFollower` không cần `GameObject.Find("Player")` để đoán mục tiêu.
2. Prefab được tái sử dụng trong các scene có Player khác nhau.
3. Spawner chịu trách nhiệm truyền dependency và có thể kiểm tra dữ liệu thiếu trước khi tạo enemy.
4. Khi cần thay mục tiêu giữa trận, có thể gọi lại `Initialize` với `Transform` mới hoặc thiết kế một phương thức `SetTarget`.

**Giới hạn:** trong `Instantiate`, các callback như `Awake` và `OnEnable` của prefab đang active có thể chạy trước khi code bên tạo gọi `Initialize`. Vì thế, nếu enemy phải có target ngay trong `Awake` hoặc `OnEnable`, cần thiết kế khác: ví dụ tạo inactive, cấu hình rồi kích hoạt ở điểm phù hợp, hoặc tách hoạt động cần target sang bước `Initialize`/sau khởi tạo. Đừng mặc định đối tượng vừa tạo có thể dựa vào tham chiếu được truyền **sau** lệnh `Instantiate` ngay trong `Awake`.

## 8. Tìm trong cha và con: lấy một lần, hiểu rõ hierarchy

Một số prefab có cấu trúc phân cấp. Ví dụ:

~~~text
EnemyRoot
├── Rigidbody2D
├── EnemyController
└── Visual
    ├── SpriteRenderer
    └── Animator
~~~

`EnemyController` trên `EnemyRoot` không thể lấy `Animator` trên `Visual` chỉ bằng `GetComponent<Animator>()` của root. Có hai cách:

1. Kéo component `Animator` của object con vào trường `[SerializeField] private Animator animator;` trong Inspector của prefab.
2. Nếu cấu trúc chắc chắn và chỉ có một Animator phù hợp, tìm **một lần** ở `Awake` với `GetComponentInChildren<Animator>(true)`.

~~~csharp
using UnityEngine;

public sealed class EnemyPresentation : MonoBehaviour
{
    [SerializeField] private Animator animator;

    private void Awake()
    {
        if (animator == null)
            animator = GetComponentInChildren<Animator>(true);

        if (animator == null)
        {
            Debug.LogError("EnemyPresentation không tìm thấy Animator.", this);
            enabled = false;
        }
    }

    public void SetRunning(bool running)
    {
        if (isActiveAndEnabled && animator != null)
            animator.SetBool("Running", running);
    }
}
~~~

Ở ví dụ này, trường serialize là ưu tiên vì dễ nhìn thấy liên kết trong prefab. `GetComponentInChildren<Animator>(true)` chỉ là **phương án dự phòng ở bước khởi tạo**, có thể tìm cả object con inactive. Nếu prefab có nhiều Animator, không nên dựa vào thứ tự tìm để quyết định thành phần nào đúng; thay bằng gán trực tiếp hoặc một quy ước truy cập rõ ràng.

Tương tự, `GetComponentInParent<T>()` hữu ích khi một collider con cần gọi logic trên controller cha. Nhưng nếu thay đổi cấu trúc hierarchy trong Editor, kết quả tìm kiếm có thể khác. Với quan hệ nghiệp vụ quan trọng, nên ưu tiên cách gán hoặc truyền tham chiếu dễ kiểm chứng.

## 9. Khi nào cache được xem là hợp lệ?

Một tham chiếu đã lấy **không bảo đảm đúng mãi mãi**. Nó có vòng đời phụ thuộc đối tượng đang được tham chiếu. Một phép cache tốt trả lời được ba câu hỏi: **tham chiếu được lấy khi nào, dùng trong bao lâu, và khi nào phải thay mới?**

| Tình huống | Có thể dùng cache đến khi nào? | Cách xử lý |
| --- | --- | --- |
| `Rigidbody2D` trên cùng Player tồn tại suốt vòng đời Player | Thường trong vòng đời của component đó | Lấy một lần trong `Awake`; kiểm tra cấu hình prefab. |
| UI label luôn nằm trong scene và được gán qua Inspector | Khi scene và UI object còn tồn tại | Gán trực tiếp; không tìm lại theo frame. |
| Enemy được gán một Player làm target | Khi target vẫn tồn tại và không đổi | Truyền khi tạo; cập nhật khi đổi target. |
| Target bị destroy hoặc Player respawn thành object mới | Cache cũ không còn hợp lệ | Kiểm tra `null`; nhận lại target mới từ owner/spawner hoặc sự kiện respawn. |
| Chuyển sang scene khác | Tham chiếu scene cũ có thể bị hủy | Dọn state liên quan scene và thiết lập lại dependency của scene mới. |
| Đối tượng được pool và tái sử dụng | Cache nội bộ cùng GameObject có thể còn hợp lệ; mục tiêu bên ngoài có thể đã đổi | Reset các tham chiếu gameplay, subscription và state ở bước lấy từ pool/trả về pool. |
| Service hoặc singleton tĩnh | Có thể sống lâu hơn scene | Quản lý vòng đời, không giữ object đã destroy và không để lộ tham chiếu lỗi sau reload. |

### Hiểu phép so sánh null của Unity

`UnityEngine.Object` có cách xử lý đối tượng đã bị hủy khác với tham chiếu C# thuần. Một biến C# vẫn có thể giữ phần tham chiếu managed, nhưng đối tượng native Unity tương ứng đã bị destroy; toán tử `== null` trên kiểu Unity Object được thiết kế để phản ánh trạng thái này.

Vì vậy, trước khi thao tác với component có thể bị hủy hoặc thay giữa scene, kiểm tra `if (target == null)` hoặc điều kiện tương đương phù hợp với kiểu. Kiểm tra null **không tự khôi phục** tham chiếu: game vẫn phải biết nơi cấp lại đối tượng mục tiêu.

Tránh dùng một bộ tìm kiếm toàn scene mỗi frame để “chữa” vấn đề target bị mất. Thay vào đó, hệ thống chịu trách nhiệm tạo Player mới nên thông báo cho các đối tượng phụ thuộc hoặc gán lại target khi respawn.

### OnEnable, OnDisable, OnDestroy và caching

- `Awake`: phù hợp để cache component cùng GameObject hoặc tham chiếu phụ thuộc đã được gán sẵn.
- `OnEnable`: phù hợp cho đăng ký event khi component bắt đầu hoạt động; đừng tìm lại dependency không thay đổi nếu `Awake` đã xử lý.
- `Start`: phù hợp cho công việc bắt đầu sau bước `Awake`; vẫn cần làm rõ cách các hệ thống phụ thuộc được khởi tạo.
- `OnDisable`: thường dùng để hủy đăng ký event và dừng xử lý gắn với việc component hoạt động.
- `OnDestroy`: dọn tài nguyên và liên kết thuộc quyền sở hữu khi đối tượng bị hủy.

Không nên xóa mọi cache trong `OnDisable` theo thói quen: một GameObject có thể bị tắt rồi bật lại mà component tham chiếu vẫn hợp lệ. Hãy dọn những thứ thực sự gắn với vòng đời bật/tắt như event subscription, và làm mới reference khi **đối tượng nguồn thay đổi**.

## 10. Tránh phụ thuộc ẩn khi làm việc với scene và prefab lớn

Đến lúc game có nhiều scene, prefab và hệ thống, hiệu năng chỉ là một phần lợi ích. Chọn cách lấy component đúng còn làm rõ cấu trúc của dự án:

### 10.1. Ưu tiên liên kết rõ ràng

Ví dụ, một prefab cửa có `DoorAnimator` và `AudioSource` ngay trên object cửa có thể lấy bằng `GetComponent` trong `Awake`. Nhưng nếu công tắc ở scene khác cần điều khiển cửa, nên gán tham chiếu cửa qua Inspector hoặc hệ thống quản lý màn chơi, thay vì gọi `GameObject.Find("Door")` mỗi lần bấm công tắc.

Nếu thay tên GameObject, cách tìm bằng chuỗi có thể hỏng. Nếu scene có hai đối tượng cùng tên, việc chọn mục tiêu còn có thể mơ hồ. Một tham chiếu serialize hoặc một phương thức `Initialize` thường làm sự phụ thuộc dễ đọc và dễ kiểm chứng hơn.

### 10.2. Phân biệt trạng thái cấu hình và trạng thái runtime

`[SerializeField] private AudioSource pickupAudio;` biểu diễn **liên kết cấu hình** đã được đặt trong prefab hoặc scene. Trường `private Rigidbody2D body;` chỉ được gán trong `Awake` là **cache runtime**, không nhất thiết cần lưu vào asset.

Ví dụ, nếu mục tiêu của game là phát một tiếng động khi nhặt coin, có thể gán AudioSource trực tiếp vào script, sau đó dùng `pickupAudio.Play()` khi sự kiện xảy ra. Không cần tìm AudioSource bằng `GetComponent` mỗi lần nhặt; cũng không nhất thiết tạo một singleton AudioManager chỉ để phát một âm thanh đơn giản.

### 10.3. Khi cần nhiều component cùng loại

Một GameObject có thể chứa nhiều component cùng kiểu hoặc cùng interface. `GetComponent<T>()` chỉ trả về một kết quả phù hợp; nếu mục tiêu là thao tác trên **tất cả** component, hãy chọn API lấy danh sách như `GetComponents<T>()`. Việc gọi API trả mảng lặp lại ở vòng cập nhật có thể tạo thêm cấp phát cho kết quả, nên có thể lưu danh sách khi tập component ổn định hoặc dùng overload cung cấp `List<T>` tái sử dụng nếu phù hợp với phiên bản Unity.

Đừng cache danh sách rồi quên cập nhật nếu gameplay có thêm hoặc loại bỏ component động. **Cache đúng phải có chính sách làm mới phù hợp với thay đổi thực tế.**

### 10.4. Giới hạn của RequireComponent

`[RequireComponent(typeof(Rigidbody2D))]` hỗ trợ khai báo rằng script phụ thuộc vào một component trên **cùng GameObject**, và Unity có thể tự thêm dependency khi gắn script. Nó không thay cho kiểm tra mọi prefab hoặc scene vốn đã có trước khi thêm thuộc tính, cũng không tự tìm component trên con/cha hoặc gán UI ở object khác.

Đối với dependency tùy chọn, `TryGetComponent<T>(out value)` làm mã rõ ràng hơn:

~~~csharp
using UnityEngine;

public sealed class OptionalFootstepSound : MonoBehaviour
{
    private AudioSource source;

    private void Awake()
    {
        TryGetComponent<AudioSource>(out source);
    }

    public void PlayFootstep()
    {
        if (source != null)
            source.Play();
    }
}
~~~

Nếu thiếu AudioSource thì gameplay có thể vẫn chạy mà không có tiếng bước chân. Nếu âm thanh là yêu cầu bắt buộc, nên báo lỗi cấu hình rõ và sửa prefab thay vì để thiếu dependency âm thầm. Chọn chiến lược xử lý dựa trên **tính bắt buộc của chức năng**.

## 11. Đánh giá hiệu năng và kiểm thử thực tế

Giả định một game hành động có 100 enemy, mỗi enemy truy cập `Rigidbody2D` và `Animator` trong từng `Update`. Nếu các component không thay đổi, chuyển các phép tìm sang `Awake` hoặc khởi tạo prefab có thể giảm số lần tra cứu đáng kể. Tuy nhiên, để kết luận game chạy nhanh hơn cần đo được sự khác biệt trong bản chạy đại diện.

### Quy trình đo kiểm

1. **Tạo tình huống lặp lại:** scene có cùng số enemy, hiệu ứng và hành vi trong tất cả lượt thử.
2. **Đo bản ban đầu:** dùng Unity Profiler quan sát thời gian CPU, vùng mã thực thi, cấp phát GC và frame time; ghi phiên bản Unity và cấu hình build.
3. **Sửa đúng một vấn đề:** chuyển tra cứu component lặp lại thành cache trong bước khởi tạo hoặc gán tham chiếu.
4. **Đo lại cùng điều kiện:** so sánh frame time, CPU và GC. Không chỉ dựa vào FPS trung bình vì FPS có thể bị giới hạn bởi GPU hoặc target frame rate.
5. **Kiểm tra tính đúng:** Play nhiều lần, bật/tắt object, thay scene, spawn/despawn prefab; bảo đảm không giữ tham chiếu đã bị destroy.
6. **Xác minh thiết bị đích:** chạy trên PC, điện thoại hoặc nền tảng game thực sự hỗ trợ; kết quả trong Editor không phải cam kết cho bản build.

Không cần đo benchmark cho mọi biến tham chiếu. Nếu `GetComponent` chỉ chạy một lần khi spawn một enemy, tối ưu thao tác đó thường kém quan trọng hơn việc tìm kiếm toàn scene mỗi frame hoặc logic vật lý/đồ họa đang chiếm thời gian lớn. Mục tiêu là giảm công việc có ý nghĩa và giữ kiến trúc dễ bảo trì.

### Các lỗi dễ tái hiện

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `NullReferenceException` ngay khi vào Play | Chưa gán `[SerializeField]` hoặc gọi component trước khi khởi tạo | Kiểm tra Inspector và thời điểm khởi tạo; báo lỗi thiếu dependency. |
| `GetComponent` trả `null` | Script đang ở GameObject khác với component hoặc component chưa tồn tại | Xem hierarchy; dùng `GetComponentInChildren/Parent` khi đúng ý định, hoặc gán trực tiếp. |
| Enemy không theo Player sau respawn | Tham chiếu target cũ trỏ đến object đã bị destroy | Spawner/game state cập nhật target mới. |
| Script chạy đúng trong scene thử nhưng sai trên prefab | Tham chiếu chỉ được gán ở scene instance, chưa có trên prefab asset | Thiết kế tham chiếu phù hợp giữa asset, instance và lúc spawn. |
| Event được gọi nhiều lần sau khi bật/tắt object | Đăng ký callback lặp lại, không hủy tương ứng | Dùng `OnEnable/OnDisable` đối xứng; kiểm tra số lần subscription. |
| Game chậm khi nhiều enemy hoạt động | Có thể có nhiều lời gọi tìm object/component trong vòng lặp | Profile trước; cache dependency ổn định và đo lại. |
| Cache đúng ở lần Play đầu nhưng sai ở lần tiếp | State tĩnh hoặc đối tượng scene bị giữ không đúng khi cấu hình Play Mode thay đổi | Kiểm tra vòng đời cache, Domain Reload/Scene Reload, tạo lại dependency khi cần. |

Lưu ý cuối về **Enter Play Mode Options**: nếu nhóm tối ưu thời gian vào Play bằng cách bỏ Domain Reload hoặc Scene Reload, một số trạng thái tĩnh và vòng đời đối tượng có thể hành xử khác so với cấu hình tải lại đầy đủ. Cache thuộc một `MonoBehaviour` cụ thể thường gắn với vòng đời object, nhưng **static cache** và liên kết scene phải được reset hoặc làm mới đúng nơi. Hãy thử Play → Stop → Play liên tiếp mà không sửa script để lộ vấn đề trạng thái còn sót.

## 12. Bài thực hành: tối ưu component của nhân vật và UI

**Bối cảnh:** tạo một game Unity 2D đơn giản. Scene gồm Player với `Rigidbody2D`, `Collider2D` và `SpriteRenderer`; ba vật phẩm Coin; một UI hiển thị `0/3`; và một enemy được tạo từ prefab. Khi Player nhặt đủ ba coin, UI phải hiển thị `3/3`. Enemy cần nhận `Transform` của Player và di chuyển theo mục tiêu.

**Nhiệm vụ:**

1. Viết một script bất kỳ trên Player cố ý gọi `GetComponent<SpriteRenderer>()` trong mỗi `Update`; ghi lại số lần lời gọi dự kiến ở 60 FPS với một Player.
2. Chuyển script đó sang mẫu cache trong `Awake`, và chỉ gọi phương thức thay hướng khi hướng nhìn thay đổi.
3. Dùng `[SerializeField]` để gán nhãn UI; cho thấy vì sao không cần `GameObject.Find` mỗi lần cập nhật điểm.
4. Tạo enemy bằng `Instantiate` và truyền `Transform` mục tiêu qua `Initialize`; thử trường hợp Player bị hủy và respawn.
5. Thêm một component tùy chọn bằng `TryGetComponent`, ví dụ AudioSource; xác định behavior khi không có component.
6. Kiểm thử khi Player bị vô hiệu hóa/bật lại, scene được tải lại và Enemy được sinh lại; ghi các lỗi thiếu hoặc mất tham chiếu.
7. Nếu có công cụ phù hợp, dùng Profiler đo một phiên có nhiều enemy trước và sau khi bỏ tìm kiếm lặp lại; trình bày rõ thiết bị, số lượng object và kết quả thực tế.

**Mẫu bảng ghi kết quả:**

| Hạng mục | Cách làm ban đầu | Cách làm sau chỉnh sửa | Kết quả cần quan sát |
| --- | --- | --- | --- |
| Renderer của Player | Tìm trong `Update` | Cache trong `Awake` | Sprite hiển thị đúng, không tìm lặp lại mỗi frame. |
| Text UI | Tìm theo tên GameObject | Gán `TMP_Text` qua Inspector | Điểm cập nhật đúng ở `0/3` đến `3/3`. |
| Target của Enemy | Tìm Player toàn scene | Spawner gọi `Initialize` | Enemy theo đúng Player được cấp. |
| Âm thanh tùy chọn | Giả định luôn có AudioSource | `TryGetComponent` và xử lý thiếu | Không có `NullReferenceException`. |
| Respawn/Scene | Giữ tham chiếu cũ | Cấp lại target mới | Không dùng Unity Object đã bị destroy. |
| Hiệu năng | Chưa biết | Đo trước/sau cùng điều kiện | Có số liệu, không suy đoán mức cải thiện. |

### Tự đối chiếu

Một bài thực hành đạt yêu cầu khi người học giải thích được:

- Vì sao `GetComponent<T>()` thường nên đặt ở `Awake` nếu component cùng GameObject và dùng nhiều lần.
- Vì sao liên kết UI hoặc object khác scene nên được khai báo rõ ràng thay vì tìm bằng tên trong mỗi lần cập nhật.
- Vì sao enemy sinh từ prefab cần được cấp target hợp lệ từ bên tạo, và phải làm mới target sau khi respawn.
- Vì sao phải kiểm tra `null`, vòng đời instance và cách Unity quản lý đối tượng đã bị destroy.
- Vì sao một thay đổi “ít lời gọi API hơn” chưa đủ để tuyên bố tăng FPS nếu chưa đo trên thiết bị đại diện.

**Nguyên tắc thực hành cần ghi nhớ:** lấy dependency ở nơi có đủ thông tin để xác định đúng đối tượng, lưu tham chiếu khi nó ổn định, truyền lại khi nó thay đổi và chỉ tối ưu dựa trên phép đo có thể tái lập.
