# Giảm chi phí animation, UI layout và sự kiện trong Unity

Một scene Unity có 150 kẻ địch, thanh máu trên màn hình và hàng trăm sự kiện va chạm mỗi giây. Khi FPS giảm, nguyên nhân không nhất thiết là AI hay physics: **Animator vẫn đánh giá state/pose của nhiều nhân vật**, **Canvas phải tính lại layout** khi text thay đổi và **một sự kiện gameplay có thể kích hoạt nhiều callback trùng lặp**. Những chi phí nhỏ nhưng chạy thường xuyên dễ cộng thành spike CPU.

Bài thuộc chương **Tối ưu CPU** của module **GAME_UNITY**, tập trung phát triển và phát hành game bằng Unity với scene, GameObject, prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Mục tiêu là biết **đo đúng**, giảm số việc cần làm và bảo toàn hành vi gameplay thay vì tắt bừa tính năng để lấy FPS.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện chi phí CPU của **Animator/state machine, clip sampling, rig/IK và animation events**.
2. Áp dụng **Animator culling/LOD**, giảm tần suất công việc khi hợp lý mà không làm sai logic gameplay.
3. Hiểu vì sao **uGUI Canvas rebuild, LayoutGroup và ContentSizeFitter** gây CPU spike.
4. Giảm thay đổi layout không cần thiết, tách Canvas theo tần suất cập nhật và tối ưu **UI Toolkit visual tree**.
5. Thiết kế sự kiện **chỉ phát khi giá trị thực sự đổi**, đăng ký và hủy đăng ký callback đối xứng.
6. Tránh callback trùng, closure allocation trong hot path và event cascade gây tính toán lặp.
7. Xây ví dụ **CombatantState → EnemyAnimationView / Health HUD** với C# và MonoBehaviour.
8. Biết khi nào nên cập nhật ngay theo event, khi nào nên **gộp các thay đổi theo frame**.
9. Đọc Unity Profiler theo **CPU Timeline, Hierarchy, Calls, Total/Self Time và GC Alloc**.
10. Thiết kế thử nghiệm A/B trên **Development Player build** và kiểm tra animation/UI vẫn đúng.

## 2. Xác định CPU đang tốn ở đâu trước khi sửa

Đừng mặc định “Animator chậm” chỉ vì có nhiều nhân vật. Mục tiêu đầu tiên là tách **thời gian CPU**, **số lần gọi** và **khối lượng công việc**.

| Nhóm chi phí | Hoạt động điển hình | Công cụ/đầu mối |
| --- | --- | --- |
| **Animation** | Đánh giá Animator state machine, blend tree, pose, IK, rigging | CPU Usage → Timeline/Hierarchy; animation-related samples |
| **UI layout** | Đổi text/size, tính layout, rebuild Canvas, bố trí elements | CPU Usage, UI profiler module nếu phiên bản có |
| **UI rendering** | Tạo geometry/batches, mask, raycast trên graphics | CPU Usage, Frame Debugger, GPU profiling |
| **Sự kiện** | C# delegates, UnityEvents, nhiều listeners, UI value callbacks | CPU Timeline, Calls, custom ProfilerMarker |
| **GC** | Tạo string, List, lambda/closure, boxing, Instantiate UI | CPU GC Alloc, Memory Profiler |
| **Công việc khác** | Physics, spawn, AI, audio, GPU/VSync waiting | CPU/GPU frame metrics và Timeline |

Một mục tiêu 60 FPS tương ứng khoảng **16,67 ms/frame**, nhưng **không phải toàn bộ thời gian này dành cho animation/UI**. Nếu render thread/GPU đang nghẽn, giảm CPU UI có thể chưa làm FPS tăng dù vẫn giúp giảm thời gian CPU. Nếu `WaitForTargetFPS` hoặc VSync chi phối, hãy đọc wait samples trước khi kết luận.

### Phương pháp tìm nút thắt

1. Ghi một tình huống có thể tái lập: ví dụ 150 enemy, 30 thanh HP, 20 damage events trong một giây.
2. Capture trong **Profiler → CPU Usage → Timeline**; xem chi phí rơi vào animation, UI, script events hay chờ thread.
3. Đổi sang **Hierarchy**, xem Total/Self Time, số Calls và GC allocations.
4. Ghi lại cùng lúc **số Animator đang hoạt động**, số layout elements và số game events.
5. Đặt custom marker nếu các callback chung tên khó phân biệt.
6. Chỉ thay **một nhóm nguyên nhân mỗi lượt** rồi đo lại.

Tên samples nội bộ thay đổi theo Unity version, pipeline và module. Có thể gặp mẫu liên quan `Animator.Update`, `Animation.Update`, `Canvas.SendWillRenderCanvases`, `LayoutRebuilder.Rebuild` hay `UIElements`; **đừng phụ thuộc cứng vào một chuỗi tên nội bộ** thay cho việc đọc cây Timeline thực tế.

## 3. Chi phí CPU của animation đến từ nhiều lớp

Một nhân vật được animate có thể tiêu tốn CPU ở nhiều bước:

~~~mermaid
flowchart TD
    A[Gameplay movement / state] --> B[Animator parameters]
    B --> C[State machine / transitions]
    C --> D[Clip sampling / blending]
    D --> E[Humanoid retarget / layer masks nếu dùng]
    E --> F[IK / Animation Rigging nếu dùng]
    F --> G[Transform/bone updates]
    G --> H[SkinnedMeshRenderer / rendering]
~~~

Không phải mọi bước đều xuất hiện ở mọi prefab. **Skinned mesh rendering** còn liên quan GPU, skinning và shader; marker quanh `Animator.SetBool` chỉ đo chi phí lệnh gọi/thao tác đồng bộ, **không đo toàn bộ Animator evaluation ở giai đoạn khác trong frame**.

| Nguồn chi phí | Khi đáng xem xét | Biện pháp cần thử |
| --- | --- | --- |
| Nhiều Animator cùng hoạt động | NPC đông, crowd, pet, ragdoll | Culling/LOD, giảm số Animator phải đánh giá |
| Nhiều animation layers/transitions | Controller phức tạp, nhiều layer blend | Loại state/layer không dùng, giảm transition thừa |
| Humanoid retarget/Avatar | Nhiều character có rig phức tạp | Đo với Generic/Humanoid phù hợp; không chuyển tùy tiện |
| Clip sampling và blend | Nhiều clip blend mỗi frame | Giảm complexity, điều chỉnh controller theo nhu cầu |
| Animation Rigging / IK constraints | Tay cầm súng, chân đặt lên địa hình, head aim | Tắt/giảm constraints theo khoảng cách nếu cho phép |
| Animation Events | Clip nhiều sự kiện gọi MonoBehaviour | Giảm callback thừa, tránh logic nặng trong event |
| Root motion / bone transforms | Rất nhiều transform được cập nhật | Xem nhu cầu root motion và rig hierarchy |
| Triggers/parameters viết lặp | Nhiều scripts liên tục SetBool cùng giá trị | Cập nhật theo thay đổi trạng thái khi phù hợp |

**Đừng giảm số bones hay bỏ animation layers chỉ vì trực giác**: cần xem hệ nào chiếm chi phí thực và ảnh hưởng tới biểu cảm nhân vật. Chỉnh import Rig/Animation có thể ảnh hưởng gameplay, root motion, hitbox và đồng bộ network.

## 4. Animator culling: giảm việc cho nhân vật không nhìn thấy

`Animator.cullingMode` hỗ trợ những chính sách phổ biến:

| Chế độ | Ý nghĩa tổng quát | Tình huống |
| --- | --- | --- |
| `AlwaysAnimate` | Tiếp tục đánh giá animation dù renderer không hiển thị | Player, nhân vật cần animation liên tục cho gameplay |
| `CullUpdateTransforms` | Giảm một số công việc cập nhật pose/transform khi renderer không hiển thị | NPC ngoài camera nhưng còn yêu cầu xử lý state nhất định |
| `CullCompletely` | Cắt đánh giá animation khi renderer không hiển thị | NPC trang trí, animation không giữ vai trò gameplay authoritative |

**Không nên mặc định `CullCompletely` cho mọi enemy.** Nếu hệ sát thương dựa vào Animation Events để bật hitbox, hoặc trạng thái di chuyển dựa vào root motion/animation state, enemy ngoài camera có thể bị đứng logic. **Gameplay phải có owner độc lập**, còn animation là phần biểu diễn khi có thể.

### Ví dụ chọn chính sách theo prefab

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Animator))]
public sealed class NpcAnimationCulling : MonoBehaviour
{
    [SerializeField] private bool requiresAnimationOffscreen;

    private Animator animator;

    private void Awake()
    {
        animator = GetComponent<Animator>();
        animator.cullingMode = requiresAnimationOffscreen
            ? AnimatorCullingMode.AlwaysAnimate
            : AnimatorCullingMode.CullUpdateTransforms;
    }
}
~~~

**Ý nghĩa:** đây là một **điểm cấu hình**, không phải quyết định tự động “xa hơn X mét thì tắt”. Nếu thêm khoảng cách camera/LOD, hãy xác minh camera gameplay, cinematic, minimap, shadow visibility và nhiều renderers có ảnh hưởng tới culling như thế nào trong phiên bản dự án.

### Checklist trước khi bật culling mạnh

- AI/movement/HP có còn cập nhật khi enemy ngoài camera?
- Root motion có cần di chuyển enemy ngoài màn hình không?
- Animation Events có tham gia logic combat/quest không? Nếu có, phải **chuyển luật ra hệ gameplay** trước.
- Khi NPC quay lại camera, pose có giật, IK bị trễ, hitbox/Animator transition bị sai?
- Pool respawn có reset Animator triggers, culling state, playback state và controller state?
- Các camera khác (minimap, cutscene, spectator) có yêu cầu nhìn thấy nhân vật ngoài camera chính?

**Quy tắc ưu tiên:** giảm chi phí animation của NPC ít quan trọng, nhưng không cắt dữ liệu gameplay vì renderer đang invisible. Culling chỉ là một kỹ thuật, không thay phép đo.

## 5. Cân nhắc animation LOD, rig, IK và tần suất

Ngoài culling, game có thể có các cấp biểu diễn:

| Nhân vật | Biểu diễn | Điểm cần kiểm tra |
| --- | --- | --- |
| Player/cinematic foreground | Rig đầy đủ, các layer/IK cần thiết | Mượt, chính xác, không sai input/hit |
| Enemy gần camera | Đầy đủ locomotion, hit reaction, IK quan trọng | CPU, animation readability |
| Enemy xa nhưng còn nhìn thấy | Giảm chi tiết animation/rig nếu pipeline cho phép | Chuyển LOD không popping hoặc lệch hitbox |
| Enemy ngoài camera, không cần animation gameplay | Culling hoặc tạm dừng pose | AI vẫn đúng, trở lại màn hình ổn định |
| Crowd trang trí | Animation đơn giản hoặc giải pháp crowd chuyên dụng | Đồng bộ chuyển động/độ đa dạng và budget |

### Các phép thử thường hữu ích

1. Đo chi phí **IK Pass** và các constraints của **Animation Rigging package** nếu được sử dụng. Tắt những constraints không cần cho enemy xa **khi hệ đã được thiết kế để bật lại an toàn**.
2. Giảm số **Animator layers**, transitions và blend trees có tác dụng thực tế thấp; không xóa máy trạng thái chiến đấu đang dùng.
3. Xem clip import settings như compression, curve fidelity, rig type và bộ keyframes theo target; xác minh quality và CPU/memory.
4. Tránh mỗi script tự `SetTrigger("Hit")` cùng một lần damage; một **animation presenter** nên sở hữu các triggers.
5. Tách **physics/movement state** khỏi animation state; enemy không được mất quyền tấn công chỉ vì animation bị cull.
6. Nếu có hàng nghìn đơn vị crowd, cân nhắc kiến trúc animation/rendering chuyên dụng sau khi profile; không vội chuyển toàn bộ gameplay sang giải pháp mới.

**Đánh đổi:** đổi Generic/Humanoid, giảm bone count, thay clip compression hoặc bỏ IK có thể tạo khác biệt chất lượng lớn và yêu cầu chỉnh asset. Thử trên bộ nhân vật đại diện, không áp hàng loạt trước khi so sánh hình ảnh.

## 6. uGUI: vì sao layout gây CPU spike?

uGUI dựa trên GameObject, `Canvas`, `RectTransform` và các UI Components. Khi text, rect, hierarchy hoặc các giá trị ảnh hưởng layout thay đổi, Unity có thể phải đánh dấu phần liên quan là dirty và **tính lại layout/geometry/batching** trước khi render.

~~~text
Gameplay thay đổi HP
    |
    +-- HealthText.text đổi
            |
            +-- Text geometry / preferred size có thể đổi
            +-- LayoutGroup / ContentSizeFitter nếu liên quan
            +-- Canvas rebuild / batching ở phạm vi bị ảnh hưởng
            +-- Rendering UI
~~~

Một lần cập nhật text không có nghĩa **mọi Canvas luôn rebuild toàn bộ**; phạm vi chi phí phụ thuộc hierarchy, layout components, text, batching và phiên bản. Nhưng một Canvas lớn chứa cả **background tĩnh** lẫn **đồng hồ và thanh máu đổi liên tục** có thể khiến những phần không thay đổi bị kéo vào công việc cập nhật lớn hơn cần thiết.

### Các thành phần cần quan sát

| Thành phần | Rủi ro khi lạm dụng | Cách thử |
| --- | --- | --- |
| `HorizontalLayoutGroup` / `VerticalLayoutGroup` | Nhiều tính toán layout với hierarchy sâu | Giảm nested groups, bố cục cố định phần ổn định |
| `ContentSizeFitter` | Size thay đổi dây chuyền, đặc biệt khi kết hợp Layout Groups | Xác định rõ ai điều khiển kích thước |
| `LayoutElement` | Preferred/min sizes ảnh hưởng layout | Chỉ thay khi dữ liệu thực sự khác |
| `TextMeshProUGUI` | Text/mesh và kích thước thay đổi khi số liệu cập nhật | Cập nhật theo event, thử fixed-size container |
| `Image`/`Mask` | Geometry, masking, material/rendering cost | Đo CPU batching và GPU overdraw riêng |
| `GraphicRaycaster` | Raycast qua các interactive graphics cần thiết | Tắt Raycast Target trên decoration |
| `Canvas` | Rebuild và batch khi nội dung trong phạm vi thay đổi | Tách theo update frequency có cơ sở |

### Chia Canvas theo tần suất thay đổi

~~~text
UIRoot
├── StaticCanvas
│   ├── FrameDecoration
│   ├── StaticBackground
│   └── LevelTitle khi hiếm đổi
├── DynamicHudCanvas
│   ├── HpBar
│   ├── AmmoCounter
│   └── Timer
└── ModalCanvas
    └── Inventory/Menu chỉ bật khi dùng
~~~

Tách Canvas có thể giúp cô lập cập nhật, nhưng **mỗi Canvas cũng có overhead** và có thể ảnh hưởng batching, sorting, raycasting. **Không tạo một Canvas cho từng label** mà không profile; đặc biệt hàng trăm world-space enemy health bars có thể cần giải pháp batching/visibility riêng.

## 7. Giảm thay đổi layout không cần thiết trong uGUI

### Thay giá trị chỉ khi thật sự đổi

Không nên liên tục viết:

~~~csharp
// Ví dụ không cần thiết nếu HP ít thay đổi.
private void Update()
{
    healthText.text = $"HP: {player.Health}/{player.MaxHealth}";
}
~~~

Ngay cả khi UI hệ thống có tối ưu skip vài trường hợp không thay đổi, việc lấy dữ liệu, format string và gọi setter mỗi frame vẫn là công việc không cần thiết. Chuyển sang **event theo thay đổi** hoặc cache giá trị cuối.

~~~csharp
private int lastHp = -1;

private void UpdateIfChanged(int hp, int maxHp)
{
    if (lastHp == hp)
        return;

    lastHp = hp;
    healthText.SetText("HP: {0} / {1}", hp, maxHp);
}
~~~

Đoạn trên chỉ cache HP để minh họa. Nếu `maxHp` cũng có thể thay đổi, phải cache **cả hai giá trị**; trong bài ví dụ đầy đủ phía dưới, model gửi sự kiện chứa HP và MaxHP, còn view dựng từ snapshot hiện tại.

### Đừng ép rebuild thủ công mỗi frame

- Tránh gọi `LayoutRebuilder.ForceRebuildLayoutImmediate` trong `Update` để “chắc chắn layout đúng”; dùng khi có nhu cầu rõ và sau khi đã đo.
- Tránh cập nhật `RectTransform.sizeDelta`/anchoredPosition của hàng trăm element nếu chúng không di chuyển.
- Với UI animation, thay đổi **layout properties** mỗi frame có thể tốn hơn animation ở lớp biểu diễn ít ảnh hưởng layout (ví dụ alpha hoặc shader property), nhưng **chi phí vẫn cần profile**.
- Tắt `raycastTarget` cho Image/TMP dùng làm trang trí hoặc nội dung không cần click.
- Dùng sprite/font assets và prefab phù hợp, hạn chế Instantiate/Destroy UI liên tục; với damage numbers/hit popups có thể dùng pool.
- Đừng sửa `transform.SetParent`, sibling order hay active state nhiều lần mỗi frame nếu không cần, vì có thể gây invalidation.

**Một UI vẫn phải đúng:** cập nhật theo event không cho phép hiển thị HP cũ khi scene load, respawn hoặc view mới enable. Trong `OnEnable`, **đăng ký callback rồi render một snapshot hiện tại**.

## 8. UI Toolkit: giảm style/layout và truy vấn cây UI

UI Toolkit dựa trên `UIDocument`, `VisualElement`, UXML/USS và hệ layout kiểu flex. Nó không dùng uGUI Canvas rebuild theo cùng mô hình, nhưng vẫn có chi phí **style recalculation, layout, repaint, event propagation và geometry generation**.

| Hành vi | Chi phí/rủi ro | Thay thế |
| --- | --- | --- |
| Tạo lại toàn `VisualElement` tree mỗi frame | Allocations, event binding, style/layout work | Giữ tree, thay nội dung có thay đổi |
| `root.Q<Label>()` liên tục trong Update | Truy vấn lặp | Cache reference trong OnEnable/bind phase |
| Đổi `style.width` / `style.height` mỗi frame | Kích hoạt layout thay đổi | Chỉ chỉnh khi cần, tránh phụ thuộc dây chuyền |
| Đổi nhiều USS class cùng lúc | Style recalculation và repaint | Chỉ áp class khi state đổi |
| Đăng ký callbacks khi mở popup mà không gỡ | Nhiều listeners sau mỗi lần mở | Register/Unregister đối xứng |
| Danh sách dài tự tạo nghìn elements | Memory/layout/repaint lớn | `ListView`/virtualization khi phù hợp |
| `GeometryChangedEvent` tự sửa geometry liên tục | Có thể tạo vòng lặp layout | Guard giá trị, tránh hồi tiếp không giới hạn |

### Mẫu cập nhật theo snapshot

~~~csharp
using UnityEngine;
using UnityEngine.UIElements;

[RequireComponent(typeof(UIDocument))]
public sealed class SimpleToolkitCounter : MonoBehaviour
{
    private Label counterLabel;
    private int lastValue = int.MinValue;

    private void OnEnable()
    {
        UIDocument doc = GetComponent<UIDocument>();
        VisualElement root = doc != null
            ? doc.rootVisualElement : null;
        if (root == null)
        {
            Debug.LogWarning("UIDocument chưa có Visual Tree.", this);
            counterLabel = null;
            return;
        }
        counterLabel = root.Q<Label>("counter");
        lastValue = int.MinValue;
    }

    public void Render(int value)
    {
        if (counterLabel == null || value == lastValue)
            return;

        lastValue = value;
        counterLabel.text = $"Coins: {value}";
    }

    private void OnDisable()
    {
        counterLabel = null;
    }
}
~~~

`Render` chỉ được gọi từ gameplay/UI presenter khi data thay đổi. **Chú ý:** mẫu trên không tự subscribe, để tập trung vào việc giữ `VisualElement`. Trong sản phẩm, phải đảm bảo UIDocument tree đã được khởi tạo trước khi query; nếu UXML source/panel được rebuild, **rebind references** và callbacks theo vòng đời mới.

### Với danh sách item lớn

Một inventory có 2.000 item không nên tạo 2.000 nút/label chỉ để hiện 20 hàng trên màn hình. Khi dùng `ListView`, thiết kế `makeItem`/`bindItem`/`unbindItem` theo API của phiên bản Unity: **tái sử dụng item visuals, cập nhật dữ liệu và dọn listener** khi một visual được gán cho item khác. Đừng bind lambda mới vào Button mỗi lần scroll mà không tháo callback cũ, vì một lần click có thể kích hoạt hành động của nhiều item.

## 9. Sự kiện: số lần gọi quan trọng hơn tên API

Một hệ gameplay có thể phát các event:

~~~text
DamageApplied
    |
    +-- Update HP HUD
    +-- Trigger Hit animation
    +-- Play hit VFX
    +-- Play SFX
    +-- Check quest progress
~~~

Điều này hợp lý nếu mỗi handler có owner, nhưng có thể tốn CPU khi:

- Một đòn chạm **nhiều child Colliders**, khiến damage event lặp.
- Một panel gắn `AddListener` mỗi lần mở và không gỡ khi đóng.
- `UnityEvent` hoặc `Action` được invoke mỗi frame dù dữ liệu không đổi.
- Handler A phát event B, B lại đổi cùng state rồi phát A, tạo **event cascade**.
- Callback dùng LINQ, string interpolation, `GameObject.Find` hay Instantiate UI ở hot path.
- Tạo lambda/closure theo từng lượt gọi hoặc đăng ký lặp, làm tăng allocations và khó unsubscribe.

**Không khẳng định mọi C# event đều nhanh hơn UnityEvent trong mọi trường hợp.** C# `event Action` thường phù hợp giao tiếp nội bộ được định kiểu rõ; `UnityEvent` tiện cho Inspector wiring. Quyết định dựa trên **số listeners, số invokes, cấp phát, khả năng gỡ listener và trải nghiệm biên tập**.

### Mẫu đăng ký an toàn

~~~csharp
private void OnEnable()
{
    state.HealthChanged += HandleHealthChanged;
    button.onClick.AddListener(HandleClick);
}

private void OnDisable()
{
    state.HealthChanged -= HandleHealthChanged;
    button.onClick.RemoveListener(HandleClick);
}
~~~

Chỉ minh họa vòng đời, giả định `state` và `button` đã được gán. Thực tế cần guard null và không quên listener trong popup pooling.

**Tránh:**

~~~csharp
private void OnEnable()
{
    button.onClick.AddListener(() => Buy(itemId));
}

private void OnDisable()
{
    // Đây là delegate mới, KHÔNG gỡ được lambda đã đăng ký:
    button.onClick.RemoveListener(() => Buy(itemId));
}
~~~

Hai lambda trong ví dụ là **hai delegate instances**, không thể giả định `RemoveListener` sẽ gỡ đúng callback trước đó. Hãy cache delegate ở field hoặc dùng một **named handler**; với `ListView` còn cần cập nhật itemId khi visual được tái sử dụng.

## 10. Kiến trúc ví dụ: một gameplay state, hai lớp biểu diễn

Ta dùng một Enemy có HP và trạng thái đang di chuyển. Gameplay owner cập nhật khi damage hợp lệ hoặc chuyển trạng thái movement; Animator và HUD chỉ lắng nghe sự kiện.

~~~mermaid
flowchart TD
    A[Combat / Movement / AI] --> B[CombatantState: nguồn sự thật]
    B --> C[HealthChanged]
    B --> D[MovingChanged]
    B --> E[Damaged]
    C --> F[HealthHudUgui hoặc HealthHudToolkit]
    D --> G[EnemyAnimationView]
    E --> G
    F --> H[Text/Bar đổi khi HP đổi]
    G --> I[Animator parameters / triggers]
~~~

**Điểm khác biệt với code đặt mọi thứ trong Update:**

- HP không đổi thì **không format text và không cập nhật thanh HP**.
- IsMoving vẫn `true` qua 200 frames thì **không lặp `Animator.SetBool(true)` vô ích**.
- Animation hit/death được kích hoạt bởi **damage đã chấp nhận**, không bởi việc Player đứng gần Collider.
- Mỗi view subscribe ở `OnEnable`, unsubscribe ở `OnDisable` và lấy snapshot khi bật.
- Nếu gameplay cần một **Speed float cho Blend Tree thay đổi liên tục**, vẫn phải cập nhật đúng tần suất để giữ chất lượng; không thay `Speed` bằng boolean chỉ để tối ưu khi thiết kế yêu cầu chuyển động mượt.

## 11. CombatantState: phát event chỉ khi có thay đổi thật

### CombatantState.cs

~~~csharp
using System;
using UnityEngine;

public sealed class CombatantState : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 5;

    private int currentHealth;
    private bool isMoving;

    public int MaxHealth => maxHealth;
    public int Health => currentHealth;
    public bool IsMoving => isMoving;
    public bool IsDead => currentHealth <= 0;

    public event Action<int, int> HealthChanged;
    public event Action<bool> MovingChanged;
    public event Action<bool> Damaged; // bool: cú đánh chí mạng

    private void Awake()
    {
        currentHealth = Mathf.Max(1, maxHealth);
        isMoving = false;
    }

    private void Start()
    {
        // Đồng bộ snapshot sau giai đoạn Awake của scene.
        HealthChanged?.Invoke(currentHealth, maxHealth);
        MovingChanged?.Invoke(isMoving);
    }

    public bool TakeDamage(int amount)
    {
        if (amount <= 0 || IsDead)
            return false;

        currentHealth =
            Mathf.Max(0, currentHealth - amount);

        if (currentHealth == 0 && isMoving)
        {
            isMoving = false;
            MovingChanged?.Invoke(false);
        }

        HealthChanged?.Invoke(currentHealth, maxHealth);
        Damaged?.Invoke(IsDead);
        return true;
    }

    public void SetMoving(bool moving)
    {
        if (IsDead)
            moving = false;

        if (isMoving == moving)
            return;

        isMoving = moving;
        MovingChanged?.Invoke(moving);
    }

    // Gọi đúng lúc object pool thuê Enemy cho lượt sống mới.
    public void ResetForSpawn()
    {
        currentHealth = Mathf.Max(1, maxHealth);
        isMoving = false;
        HealthChanged?.Invoke(currentHealth, maxHealth);
        MovingChanged?.Invoke(false);
    }
}
~~~

### Bất biến gameplay

- `TakeDamage` trả `false` nếu amount không hợp lệ hoặc Enemy đã chết; không phát `Damaged`.
- `HealthChanged` phản ánh giá trị mới; `Damaged` phân biệt **hit thường** với **fatal hit**.
- `SetMoving` chỉ phát `MovingChanged` khi boolean thực sự thay đổi.
- `Start` gửi trạng thái đầu sau các `Awake` trong scene, phòng khi view đăng ký trước khi gameplay model được khởi tạo. View vẫn tự render snapshot trong `OnEnable` khi bật lại giữa trận.
- `ResetForSpawn` là **một thao tác lifecycle rõ ràng**, không tự reset HP mỗi `OnEnable`. Đây là điểm quan trọng nếu view bị ẩn trong lúc Enemy vẫn sống.
- Scene khác và prefab khác dùng cùng model, nhưng **state vẫn thuộc gameplay**; nếu Animator bị cull, HP và movement rules không biến mất.

**Lưu ý:** reset ở sample phát lại snapshot ngay cả nếu HP/movement không đổi, vì đây là **một lượt spawn mới**. Event ít xảy ra này có ý nghĩa khác một giá trị bị ghi lặp mỗi frame. Nếu game có buff/healing, nên thêm event tương ứng, không gọi `Damaged` khi heal chỉ để kích hoạt UI.

## 12. EnemyAnimationView: đẩy thay đổi vào Animator

### EnemyAnimationView.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Animator))]
public sealed class EnemyAnimationView : MonoBehaviour
{
    [SerializeField] private CombatantState state;

    private static readonly int MovingId =
        Animator.StringToHash("IsMoving");
    private static readonly int HitId =
        Animator.StringToHash("Hit");
    private static readonly int DieId =
        Animator.StringToHash("Die");

    private Animator animator;

    private void Awake()
    {
        animator = GetComponent<Animator>();
    }

    private void OnEnable()
    {
        if (state == null)
        {
            Debug.LogError("Thiếu CombatantState.", this);
            return;
        }

        state.MovingChanged += HandleMovingChanged;
        state.Damaged += HandleDamaged;

        // Đồng bộ snapshot khi view xuất hiện trở lại.
        animator.SetBool(MovingId, state.IsMoving);
    }

    private void OnDisable()
    {
        if (state == null)
            return;

        state.MovingChanged -= HandleMovingChanged;
        state.Damaged -= HandleDamaged;
    }

    private void HandleMovingChanged(bool moving)
    {
        animator.SetBool(MovingId, moving);
    }

    private void HandleDamaged(bool fatal)
    {
        if (fatal)
        {
            animator.ResetTrigger(HitId);
            animator.SetTrigger(DieId);
        }
        else
        {
            animator.SetTrigger(HitId);
        }
    }
}
~~~

**Cấu hình Animator Controller:** tạo bool `IsMoving` và triggers `Hit`, `Die` cùng transitions tương ứng. Nếu không có state/transition, `SetTrigger` không tự tạo animation. Mẫu này chỉ minh họa animation theo **trạng thái rời rạc**; với locomotion dùng `Speed`, `Direction` hoặc aim blend tree, vẫn cần feed các tham số liên tục hoặc định lượng thay đổi phù hợp.

**Pooling/death:** gọi `CombatantState.ResetForSpawn` và reset Animator triggers/state theo chính sách của prefab **trước lượt sống mới**. Nếu Animator bị disable/culled khi death, death animation có thể không hoàn tất; hệ despawn/loot không được phụ thuộc duy nhất vào Animation Event. Việc `OnEnable` đồng bộ IsMoving **không tự khôi phục toàn bộ Animator pose/state**: owner cần reset hoặc replay state phù hợp với gameplay.

### Tối ưu ở đây đến từ đâu?

Không phải `Animator.StringToHash` “làm animation rẻ đi” – nó chỉ giúp tránh việc liên tục xử lý tên tham số bằng string trong hot path. Lợi ích chính đến từ **ít lần gọi setter hơn**, **ít callback trùng**, và khả năng **cull/giảm animation của NPC xa** mà gameplay vẫn chạy độc lập. Phải đo tổng Animator update để biết mức giảm thực.

## 13. Health HUD: uGUI và UI Toolkit đều đọc cùng state

Có thể dùng **một trong hai view** sau; không cần bật đồng thời trong bản phát hành. Mỗi view render một snapshot khi enable và render tiếp khi `HealthChanged`.

### HealthHudUgui.cs

~~~csharp
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public sealed class HealthHudUgui : MonoBehaviour
{
    [SerializeField] private CombatantState state;
    [SerializeField] private TMP_Text healthText;
    [SerializeField] private Image fillImage;

    private void OnEnable()
    {
        if (state == null)
            return;

        state.HealthChanged += RenderHealth;
        RenderHealth(state.Health, state.MaxHealth);
    }

    private void OnDisable()
    {
        if (state != null)
            state.HealthChanged -= RenderHealth;
    }

    private void RenderHealth(int hp, int maximum)
    {
        if (healthText != null)
            healthText.SetText(
                "HP: {0} / {1}", hp, maximum);

        if (fillImage != null)
            fillImage.fillAmount =
                maximum > 0 ? (float)hp / maximum : 0f;
    }
}
~~~

`TMP_Text.SetText` với numeric placeholders có thể giảm cấp phát string so với dựng chuỗi qua interpolation trong mỗi Update; đây không phải bảo đảm zero-GC cho mọi tính năng TMP. `Image` cần `Type = Filled` để `fillAmount` biểu diễn thanh HP. Nếu HealthChanged xảy ra nhiều lần cùng frame, cân nhắc gộp update theo mục 14.

### HealthHudToolkit.cs

UXML giả định có `<Label name="health-label"/>` và `<ProgressBar name="health-bar"/>` bên dưới root của UIDocument.

~~~csharp
using UnityEngine;
using UnityEngine.UIElements;

[RequireComponent(typeof(UIDocument))]
public sealed class HealthHudToolkit : MonoBehaviour
{
    [SerializeField] private CombatantState state;

    private Label healthLabel;
    private ProgressBar bar;

    private void OnEnable()
    {
        UIDocument doc = GetComponent<UIDocument>();
        VisualElement root = doc.rootVisualElement;

        if (root == null)
        {
            Debug.LogError("UIDocument chưa có Visual Tree.", this);
            return;
        }

        healthLabel = root.Q<Label>("health-label");
        bar = root.Q<ProgressBar>("health-bar");

        if (state == null)
            return;

        state.HealthChanged += RenderHealth;
        RenderHealth(state.Health, state.MaxHealth);
    }

    private void OnDisable()
    {
        if (state != null)
            state.HealthChanged -= RenderHealth;

        healthLabel = null;
        bar = null;
    }

    private void RenderHealth(int hp, int maximum)
    {
        if (healthLabel != null)
            healthLabel.text = $"HP: {hp}/{maximum}";

        if (bar != null)
        {
            bar.lowValue = 0;
            bar.highValue = Mathf.Max(1, maximum);
            bar.value = hp;
        }
    }
}
~~~

**Lưu ý về UI Toolkit:** `Label.text` có thể tạo string ở mỗi lần render, nhưng model chỉ thông báo khi HP đổi. Tham chiếu được `Q<T>()` một lần mỗi lần enable; nếu `UIDocument` thay UXML/panel, phải **hủy đăng ký cũ và bind lại**. API `ProgressBar`/USS/input có thể khác giữa các Unity versions; kiểm tra đúng version dự án.

**Hai view dùng chung state** giúp so sánh hiệu năng uGUI và UI Toolkit mà không thay logic damage. Đừng chọn framework chỉ bằng một chỉ số; còn phải xét layout phức tạp, world-space UI, input navigation, visual quality và tool workflow.

## 14. Khi nhiều event đến cùng frame: coalesce cập nhật UI

Ví dụ 20 viên đạn gây damage trong một frame: `CombatantState` có thể phát 20 `HealthChanged` (nếu HP đủ) nhưng UI chỉ cần **hiển thị giá trị cuối cùng của frame đó**. Với HUD thanh máu, đây là một cơ hội gộp sự kiện; với hit reaction/SFX nguy hiểm, không được tùy tiện xóa 19 sự kiện gameplay.

### DeferredHealthHud.cs – cập nhật tối đa một lần mỗi frame

~~~csharp
using TMPro;
using UnityEngine;

public sealed class DeferredHealthHud : MonoBehaviour
{
    [SerializeField] private CombatantState state;
    [SerializeField] private TMP_Text healthText;

    private bool dirty;

    private void OnEnable()
    {
        if (state != null)
        {
            state.HealthChanged += OnHealthChanged;
            dirty = true; // Snapshot khi view vừa enable.
        }
    }

    private void OnDisable()
    {
        if (state != null)
            state.HealthChanged -= OnHealthChanged;
    }

    private void OnHealthChanged(int hp, int maximum)
    {
        // Không render ngay trong mỗi callback.
        dirty = true;
    }

    private void LateUpdate()
    {
        if (!dirty || state == null)
            return;

        dirty = false;

        if (healthText != null)
            healthText.SetText(
                "HP: {0} / {1}",
                state.Health, state.MaxHealth);
    }
}
~~~

**Đánh đổi:** `LateUpdate` đọc snapshot và cập nhật tối đa một lần mỗi frame dù có nhiều damage events. Nó vẫn có **một check trong mỗi LateUpdate**, và có thể làm UI chậm tối đa tới lần LateUpdate kế tiếp. Với HP bar thông thường điều này ổn; với hiển thị cảnh báo frame-perfect cần policy riêng.

### Phân loại event theo ý nghĩa

| Sự kiện | Có nên gộp? | Lý do |
| --- | --- | --- |
| HP bar cuối frame | Thường có | Chỉ cần trạng thái mới nhất |
| Position của minimap icons | Có thể theo chu kỳ/LOD | Không phải mọi entity cần cập nhật 60 Hz |
| Inventory count label | Có | Render giá trị cuối trong frame |
| Một cú hit gây knockback | Không tùy ý | Mỗi hit có luật gameplay cần xử lý |
| Nhận thưởng/quest complete | Không làm mất sự kiện | Cần idempotency, không được bỏ |
| UI damage number | Có thể giới hạn/gộp **presentation** | Không được làm mất damage thật |
| Audio warning quan trọng | Không bỏ theo chính sách UI thông thường | Tác động tới khả năng phản ứng người chơi |

**Không dùng `dirty` để che lỗi event duplication**. Nếu projectile thực sự trừ HP hai lần do hai colliders, HUD chỉ render một lần không sửa được gameplay. Lỗi đó phải được xử lý tại combat/hit identity layer.

## 15. Gắn Profiler Marker để xem chi phí trước/sau

Đừng chỉ nhìn FPS; thêm marker ở **những điểm có ý nghĩa**. Ví dụ:

~~~csharp
using Unity.Profiling;

public static class GameplayCpuMarkers
{
    public static readonly ProfilerMarker Damage =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Gameplay.DamageResolve");

    public static readonly ProfilerMarker UiRefresh =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Gameplay.UI.Refresh");

    public static readonly ProfilerMarker EventDispatch =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Gameplay.EventDispatch");
}
~~~

Sử dụng ở nơi xử lý công việc thực:

~~~csharp
using (GameplayCpuMarkers.Damage.Auto())
{
    // Validate hit, áp damage và ghi trạng thái.
}

using (GameplayCpuMarkers.UiRefresh.Auto())
{
    // Format nội dung, cập nhật Label/Image cần thiết.
}
~~~

**Chú ý:** marker quanh `HealthChanged?.Invoke(...)` đo CPU của **các listeners chạy đồng bộ trong scope**, không có nghĩa mọi GPU redraw/UI layout đã hoàn tất ngay tại đó. Profiler sẽ hiển thị thêm các samples của Canvas/UI layout ở giai đoạn riêng. Với UI Toolkit, style/layout có thể được tính ở một thời điểm khác trong panel update.

### Cách đọc số liệu

| Chỉ số | Ý nghĩa khi so A/B |
| --- | --- |
| **Total Time** | Chi phí tổng trong phạm vi marker, gồm các child samples |
| **Self Time** | Thời gian không tính child samples trong cùng cây đo |
| **Calls** | Số lần scope được gọi; kiểm tra có giảm event lặp không |
| **GC Alloc** | Allocations do code/UI logic; không phải tổng memory của scene |
| **CPU frame time** | Hệ còn CPU-bound hay không |
| **GPU frame time** | Thay UI shader/overdraw có ảnh hưởng GPU không |
| **p95/p99** | Phát hiện spike thay vì chỉ nhìn frame trung bình |

Ví dụ số học **giả định**: trước tối ưu, `Gameplay.UI.Refresh` chạy 120 lần/giây, trung bình 0,08 ms/call → xấp xỉ 9,6 ms CPU work/giây. Sau khi dùng event + dirty, nó chỉ chạy 12 lần/giây, cùng 0,08 ms/call → khoảng 0,96 ms/giây. **Không suy ra FPS tăng đúng 8,64**; đây là tổng CPU thời gian tích lũy mỗi giây, không phải số ms của một frame riêng.

**Đừng cộng chồng Total Time của marker cha và con**, vì child time đã nằm trong thời gian của marker cha. Đo cùng số enemy, cùng số event/scene và cùng thiết bị trước khi kết luận thuật toán nhanh hơn.

## 16. Quy trình tối ưu có kiểm soát trên Player build

### Tạo baseline

1. Dựng một scene test có Player, 150 Enemy với Animator, một HUD và vài UI panels. Bật đúng Quality/Render Pipeline dùng khi phát hành.
2. Ghi Unity version, CPU/GPU, thiết bị, resolution, backend Mono/IL2CPP, VSync/targetFrameRate.
3. Chạy Development Player và kết nối Profiler; warm-up đủ để tránh nhầm chi phí load lần đầu.
4. Capture **trận chiến bình thường** và **đợt burst damage/spawn** riêng.
5. Lưu duration và Calls của Animation, Canvas/UI, event dispatch, GC; đồng thời ghi FPS/CPU/GPU frame time.

### Thử từng giả thuyết

| Giả thuyết | Thay đổi duy nhất | Kiểm tra không suy giảm gameplay |
| --- | --- | --- |
| NPC ngoài camera tốn animation | Dùng culling có kiểm soát cho NPC không quan trọng | AI, hitbox, root motion, death vẫn đúng |
| IK quá tốn ở enemy xa | Giảm/tắt constraint ngoài khoảng cách | Không giật khi NPC quay lại gần |
| HUD text cập nhật quá nhiều | Chuyển từ Update polling sang event | HP ngay sau hit/respawn đúng |
| Canvas tĩnh bị rebuild theo HUD | Tách Static/Dynamic Canvas | Sorting, batching, input và visual đúng |
| Nhiều nested layout gây CPU | Giảm LayoutGroups ở vùng ổn định | Responsive, localization, safe area đúng |
| UI Toolkit tree bị dựng lại | Giữ tree/cache refs, chỉ sửa value | Tooltip/list scrolling và focus đúng |
| Event listeners đăng ký trùng | Subscribe/Unsubscribe đối xứng | Mở popup 50 lần chỉ có một callback/click |
| Burst damage khiến UI rebuild liên tục | Gộp refresh HUD vào LateUpdate | Không mất damage hoặc hit feedback |

### Cách so kết quả

- **Giữ cùng workload**: số enemy, số Animator visible/offscreen, số UI elements, số damage events.
- Thu **nhiều frame** và tính median/p95/max; một spike bất thường cần được phân tích riêng.
- So **Calls và cost/call**, không chỉ Total. Total có thể giảm vì ít event hơn, không phải thuật toán từng event nhanh hơn.
- Đo **CPU + GPU + GC**, vì giảm layout CPU có thể làm thay đổi batching/draw calls.
- Tránh dùng **Deep Profiling** cho benchmark cuối nếu overhead của nó làm sai thời gian; dùng khi cần xác định điểm gọi cụ thể.
- Khi có thể, đo lại bản build có profiling tối thiểu để kiểm tra overhead instrumentation.

### Mục tiêu và giới hạn

Một game chạy 60 FPS có frame budget ~16,67 ms; các nhóm gameplay, physics, animation, UI, audio và render phải chia ngân sách. Chỉ đặt **ngưỡng cụ thể** sau khi có dữ liệu trên thiết bị đích: ví dụ “CPU animation p95 không vượt 2,0 ms” là **mục tiêu do dự án tự chọn**, không phải giới hạn Unity quy định cho mọi game.

## 17. Lỗi thường gặp và cách kiểm chứng

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Đứng ngoài camera, enemy ngừng đánh | `CullCompletely` làm mất animation event dùng như luật combat | Chuyển luật sang gameplay owner, chỉnh culling |
| Enemy từ ngoài camera xuất hiện giật | Animator/rig/culling reactivation không được xử lý | Test pose/state on re-entry, reset phù hợp |
| Giảm SetBool nhưng Animator CPU không đổi | Bottleneck nằm trong clip sampling, rig/IK | Đo animation samples, giảm việc thật |
| UI HP vẫn rebuild mỗi frame | Polling trong Update hoặc layout phụ thuộc text | Gắn event/dirty, kiểm tra LayoutGroup |
| Tách Canvas khiến draw calls tăng | Nhiều Canvas làm mất batching | So CPU rebuild và GPU/draw calls |
| Thanh HP World Space quá nặng | Mỗi enemy một Canvas/Animator cho UI | Culling UI, batching, pool và giảm chi tiết |
| Tooltip vừa mở đã giật | Instantiate nhiều elements, calculate layout | Pool/recycle, profile cold/warm |
| Nhấn một nút chạy 5 lần | Callback AddListener nhiều lần | Gỡ listener ở OnDisable hoặc bind một lần |
| RemoveListener không hoạt động | Hai lambdas khác instance | Named method/cache delegate |
| UI Toolkit scroll gây nhiều sự kiện | ListView bind lại mà không unbind callback | Lifecycle `bindItem`/`unbindItem` |
| Event storm tạo GC | Closure/strings/LINQ/allocations trong handlers | Profiler GC Alloc, giảm allocations |
| Gộp event khiến mất damage | Dùng dirty thay luật gameplay | Chỉ gộp **render**, không gộp authoritative hits |
| Thay đổi HP nhưng HUD không cập nhật | View quên snapshot khi OnEnable | Subscribe + Render từ state hiện tại |
| Có marker CPU thấp mà FPS vẫn thấp | GPU/VSync/Render thread là bottleneck | GPU Profiler và Timeline |
| Test Editor tốt, Android giật | Thiết bị CPU/GPU/thermal khác | Build Player trên target và stress test |

**Quy trình debug:** xác định spike tại Animation, UI layout hay event dispatch → xem Calls/GC → tìm event hoặc property đang thay đổi liên tục → sửa một nguyên nhân → kiểm tra lại hành vi gameplay → đo A/B trên build.

## 18. Bài thực hành: tối ưu một scene có 150 enemy và HUD

**Bối cảnh:** scene 3D có Player, 150 enemy prefab dùng Animator, một HUD uGUI, màn inventory và animation hit/death. Mỗi enemy có HP 5; Player có thể gây burst damage lên 20 enemy. Mục tiêu là giảm CPU do animation, layout và callback **mà không thay kết quả combat**.

### Dữ kiện

| Hạng mục | Giá trị |
| --- | --- |
| Enemy | 150, thử thêm 50 và 300 |
| Mỗi Enemy | HP 5, Animator có `IsMoving`, `Hit`, `Die` |
| Camera | Một tập enemy visible, một tập offscreen |
| HUD | HP/đạn, event cập nhật khi data đổi |
| Inventory | 60 item visual, popup mở/đóng nhiều lần |
| Burst damage | 20 damage events trong một frame thử |
| Profile markers | `Gameplay.DamageResolve`, `Gameplay.UI.Refresh`, `Gameplay.EventDispatch` |
| Test platform | Editor để debug; Development Player để đo |
| Chỉ số | CPU animation/UI p50/p95, Calls, GC/frame, GPU/frame |
| Ràng buộc | Không sai HP, AI, hitbox, focus, input hay animation khi hiện lại |

### Phần A – Baseline

1. Tạo scene test và ghi phiên bản Unity, device, quality, VSync, resolution.
2. Bật đúng lượng enemy; ghi có bao nhiêu Animator được nhìn thấy và bao nhiêu bị cull.
3. Mở Profiler CPU Timeline/Hierarchy và chạy warm-up trước khi capture.
4. Ghi thời gian CPU animation, UI layout, event callbacks; xem GC allocation trong burst.
5. Dùng 20 damage events vào 20 target khác nhau và xác nhận HP từng target giảm đúng 1.

### Phần B – Thử tối ưu có kiểm soát

6. Triển khai `CombatantState`, `EnemyAnimationView`. Thay việc ghi bool animator liên tục bằng `MovingChanged`; đo lại Setter Calls và Animator evaluation.
7. Thử `AnimatorCullingMode.CullUpdateTransforms` với enemy ngoài camera theo policy; không dùng `CullCompletely` nếu logic vẫn phụ thuộc animation.
8. Tạo `HealthHudUgui`; thử update theo event. So với bản polling mỗi frame, đo number of text updates và layout rebuild.
9. Tách **Canvas tĩnh/động** nếu profiler cho thấy rebuild lây sang phần không đổi; so CPU với draw calls mới.
10. Mở/đóng inventory 50 lần; kiểm tra một click chỉ gọi handler một lần. Nếu dùng UI Toolkit `ListView`, thử scroll/recycle item và kiểm tra callback.
11. Với burst damage trên cùng một HUD, thử `DeferredHealthHud`; xác nhận damage vẫn được xử lý từng hit trong gameplay.
12. Đo lại trên Player build, giữ workload; so median, p95 và spike. Quay lại nếu visual/input sai.

### Bảng báo cáo tự điền

| Ca | Enemy | Animator policy | HUD mode | Animation CPU p95 | UI CPU p95 | Callback Calls | GC/frame |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: |
| A – Baseline | 150 | AlwaysAnimate | Poll mỗi frame | … | … | … | … |
| B – State events | 150 | AlwaysAnimate | Event | … | … | … | … |
| C – Culling | 150 | Culling an toàn | Event | … | … | … | … |
| D – Canvas/layout | 150 | Culling an toàn | Event, Canvas split | … | … | … | … |
| E – Stress test | 300 | Culling an toàn | Event + optional batch | … | … | … | … |

Các ô “…” phải được **đo bằng Profiler**, không phải số chuẩn hoặc benchmark sẵn.

### Nghiệm thu

- Các chỉ số **CPU, Calls và GC** cho thấy công việc giảm ở đúng nhóm đã định.
- Damage/HP của cả 20 target vẫn chính xác sau burst, không bị event coalescing làm mất kết quả.
- NPC ngoài camera vẫn thực hiện logic AI/combat theo yêu cầu; quay lại camera không giật sai state.
- HUD vừa bật trở lại thể hiện HP hiện tại, không cần đợi cú đánh mới.
- Mở/đóng inventory 50 lần không làm số callbacks cho một click tăng lên.
- Responsive layout, localization, UI input và visual effects vẫn đạt yêu cầu.
- Tối ưu không đánh đổi tăng GPU overdraw/draw calls vượt ngân sách.
- Kết quả được ghi từ **Player build và thiết bị đích**, có baseline/after và quy trình tái lập.

## 19. Câu hỏi ôn tập

1. Vì sao CPU marker quanh `Animator.SetBool` không đo được toàn bộ chi phí Animator evaluation?
2. `CullUpdateTransforms` khác `CullCompletely` thế nào đối với NPC ngoài camera?
3. Vì sao không được để Animation Event là nguồn duy nhất quyết định enemy gây damage?
4. Những phần nào của một Animator có thể tạo CPU cost ngoài clip sampling?
5. Điều gì khiến `ContentSizeFitter` và Layout Groups lồng nhau tốn CPU?
6. Tách Canvas tĩnh/động có lợi và có rủi ro gì?
7. Vì sao `Graphic.raycastTarget` cần tắt với decoration không tương tác?
8. UI Toolkit tạo chi phí gì khi liên tục thay style dimensions hoặc dựng lại visual tree?
9. Vì sao một `Button` có thể chạy callback năm lần sau khi popup được mở năm lần?
10. Hai lambda trong AddListener và RemoveListener có thực sự là cùng delegate không?
11. Khi nào nên dùng event thay polling, và khi nào polling định kỳ vẫn phù hợp?
12. Tại sao một lượt `LateUpdate` coalesce HP HUD không đồng nghĩa có thể bỏ 19 hit events gameplay?
13. Vì sao `CombatantState.ResetForSpawn` phải là thao tác lifecycle chứ không tự chạy trong mọi OnEnable?
14. Khi nào `TMP_Text.SetText` numeric overload giúp giảm allocations so với string interpolation?
15. Total/Self Time và Calls giúp phân biệt hai kiểu bottleneck như thế nào?
16. Vì sao giảm CPU UI có thể không tăng FPS khi GPU đang chậm?
17. Cần đo gì trên Android/iOS/PC Player build trước khi áp Animator culling cho toàn bộ prefab?
18. Một thử nghiệm A/B tốt cần giữ những biến nào không đổi để so kết quả?

**Kết luận:** Tối ưu CPU cho animation, UI layout và sự kiện không bắt đầu bằng việc tắt Animator, xóa LayoutGroup hay thay hết UnityEvent. Hãy **đo bằng Profiler**, giữ gameplay state độc lập với biểu diễn, giảm animation work có chọn lọc, chỉ cập nhật UI khi dữ liệu thật sự thay đổi và quản lý callback theo vòng đời. Khi có nhiều event trong một frame, có thể gộp **phần render** nhưng không được bỏ **quyết định gameplay**. Chốt mọi thay đổi bằng A/B trên **Player build của thiết bị đích**, đối chiếu cả CPU, GPU, GC và chất lượng tương tác.

