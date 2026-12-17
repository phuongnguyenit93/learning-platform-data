# Tổ chức đối tượng theo mô hình component

> **Chương:** GameObject và Transform  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab; lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao Unity tổ chức đối tượng theo mô hình **GameObject chứa nhiều Component**, thay vì đặt mọi khả năng của đối tượng vào một lớp lớn.
2. Phân biệt trách nhiệm của **GameObject**, **Transform**, các component dựng sẵn, component C# tự viết và **Prefab**.
3. Phân tích cách **Hierarchy** và quan hệ cha–con của Transform ảnh hưởng đến tọa độ, phép quay, tỷ lệ và trạng thái hoạt động.
4. Ghép các component có trách nhiệm rõ ràng để tạo một đối tượng tương tác; cho các component liên lạc bằng tham chiếu và phương thức có kiểu.
5. Biết cách thêm, lấy, kiểm tra, bật/tắt và cấu hình component, đồng thời tránh các lỗi thường gặp khi sắp xếp scene hoặc prefab.
6. Đề xuất cách chia component cho một tình huống gameplay và kiểm tra được kết quả trong Unity Editor và bản build.

## 1. Mô hình component giải quyết vấn đề gì?

Trong một trò chơi, nhân vật có thể cần hiển thị hình ảnh, di chuyển, va chạm, nhận sát thương, phát âm thanh và tương tác với giao diện. Nếu gom toàn bộ vào một script `PlayerController` dài hàng nghìn dòng, mỗi lần sửa hiệu ứng âm thanh hay quy tắc máu có thể ảnh hưởng tới chuyển động và các tính năng khác. Việc tái sử dụng một khả năng cho kẻ địch hoặc vật phẩm cũng khó hơn.

Unity dùng cách tiếp cận **composition**: một **GameObject** đại diện cho đối tượng ở mức scene và tập hợp các **Component** đảm nhiệm những phần khác nhau của đối tượng. Có thể thay đổi hành vi bằng cách thêm, bỏ hoặc cấu hình thành phần, trong khi các script tự viết chủ yếu chứa logic của từng trách nhiệm.

Ví dụ, một chiếc rương có thể gồm:

| Component | Trách nhiệm |
| --- | --- |
| `Transform` | Vị trí, góc quay, kích thước tương đối của rương trong không gian. |
| `MeshFilter` + `MeshRenderer` hoặc `SpriteRenderer` | Lưu tham chiếu hình học và hiển thị rương 3D, hoặc hiển thị sprite rương 2D. |
| `BoxCollider` hoặc `BoxCollider2D` | Xác định vùng va chạm/tương tác đúng với hệ vật lý được chọn. |
| `Animator` | Điều khiển animation mở/đóng nếu sản phẩm cần. |
| `AudioSource` | Phát âm thanh thao tác mở rương. |
| `ChestInteraction : MonoBehaviour` | Kiểm tra điều kiện mở và điều phối hành vi khi người chơi tương tác. |
| `LootContainer : MonoBehaviour` | Quản lý danh sách vật phẩm có thể nhận từ rương. |

Không phải mọi rương đều cần tất cả các component. Một hộp quà tĩnh chỉ cần hiển thị; rương tương tác mới cần logic tương ứng. Mục tiêu là **chọn đúng năng lực cần có** và phân công rõ chủ sở hữu dữ liệu.

```mermaid
flowchart TD
    G[GameObject: Chest]
    G --> T[Transform]
    G --> R[Renderer / hình ảnh]
    G --> C[Collider / vùng tương tác]
    G --> A[AudioSource]
    G --> I[ChestInteraction]
    G --> L[LootContainer]
    I -. gọi API .-> L
    I -. điều khiển .-> A
```

**Cần phân biệt:** mô hình component ở đây là **composition trong hệ GameObject** quen thuộc của Unity. Nó không đồng nghĩa với kiến trúc **Entity Component System (ECS)/DOTS** riêng, vốn dùng cơ chế lưu trữ và xử lý dữ liệu khác. Để xây dựng một trò chơi Unity thông thường, hiểu GameObject–MonoBehaviour–Component là nền tảng trước khi cân nhắc công nghệ khác.

## 2. GameObject, Component, Transform và Prefab khác nhau thế nào?

| Khái niệm | Nó là gì? | Điều cần nhớ |
| --- | --- | --- |
| **GameObject** | Đơn vị đối tượng của scene, chứa danh sách component, tên, tag, layer và trạng thái active. | Chỉ tạo GameObject chưa đồng nghĩa có hình ảnh hoặc hành vi mong muốn. |
| **Component** | Chức năng hoặc dữ liệu gắn vào GameObject. | Mỗi component thuộc về một GameObject cụ thể và có thể đọc `gameObject`, `transform`. |
| **Transform** | Component đặc biệt biểu diễn vị trí, quay, tỷ lệ và quan hệ cha–con. | GameObject thông thường luôn có một Transform; UI có thể dùng `RectTransform` kế thừa Transform. |
| **MonoBehaviour** | Lớp nền để lập trình component hành vi bằng C#. | Chỉ file `.cs` trong Project không tự tạo component trong scene; cần gắn lên GameObject. |
| **Scene** | Tập các GameObject và cấu hình tạo nên một không gian/menu/màn chơi. | Hierarchy của scene hiển thị quan hệ cha–con giữa GameObject. |
| **Prefab** | Mẫu GameObject/hệ phân cấp component dùng lại nhiều lần. | Prefab asset và các instance của nó có quan hệ mẫu–bản dùng; instance có thể có override. |

Một **script asset** như `HealthComponent.cs` là mã nguồn chứa định nghĩa kiểu. Khi gắn vào hai nhân vật `Player` và `Enemy`, Unity tạo **hai component instance** có trạng thái riêng, dù chúng dùng chung một định nghĩa lớp. Giá trị máu, tham chiếu và tùy chọn trong Inspector có thể khác nhau cho mỗi instance.

Component không nhất thiết phải có script tự viết. `Camera`, `Light`, `AudioSource`, `Rigidbody2D`, `BoxCollider`, `Animator` là các component dựng sẵn. Nhiều khả năng chỉ cần cấu hình các component ấy, không phải tạo một lớp bao lại tất cả chúng.

## 3. Thiết kế từ trách nhiệm, không từ tên đối tượng

Khi chuẩn bị tạo một GameObject, trước tiên hãy đặt câu hỏi: **đối tượng này sở hữu dữ liệu nào, thực hiện những hành vi nào và phản ứng với hệ thống nào?**

Với một nhân vật đi cảnh 2D, có thể chia như sau:

| Đơn vị | Vai trò | Dữ liệu thường sở hữu |
| --- | --- | --- |
| `PlayerMovement2D` | Nhận điều khiển và yêu cầu di chuyển. | Tốc độ, lực nhảy hoặc thông số vận động. |
| `HealthComponent` | Quản lý máu và trạng thái sống/chết. | Máu hiện tại, máu tối đa. |
| `PlayerAnimationPresenter` | Chuyển trạng thái gameplay thành hoạt ảnh. | Tham chiếu `Animator`, một vài trạng thái hiển thị. |
| `PlayerAudioFeedback` | Phát âm thanh khi nhận sự kiện cần thiết. | `AudioSource`, `AudioClip`. |
| `HealthBarPresenter` ở Canvas | Hiển thị máu lên giao diện. | Tham chiếu tới Health và UI Slider/Image. |

Khi nhân vật mất máu, logic quản lý máu chỉ xử lý **trạng thái máu**; component UI cập nhật thanh máu; component âm thanh quyết định hiệu ứng. Nhờ vậy, một kẻ địch dùng `HealthComponent` có thể có UI và hiệu ứng riêng mà không phải nhân bản toàn bộ logic của Player.

Ba nguyên tắc thực tế:

1. **Một component có một trách nhiệm chính.** Nếu một script vừa điều khiển va chạm, tính điểm, lưu tệp, phát audio và cập nhật UI, hãy xem xét tách các phần độc lập.
2. **Một trạng thái có một chủ sở hữu rõ ràng.** Ví dụ máu thuộc `HealthComponent`, giao diện **đọc** trạng thái thay vì tự giữ một bộ đếm máu khác.
3. **Giao tiếp bằng API có chủ đích.** Dùng `ApplyDamage(25)` thay vì để hệ thống bẫy trực tiếp gán `currentHealth = 0` vào trường dữ liệu nội bộ.

Không nên tách mỗi phép tính thành một MonoBehaviour chỉ vì có thể. Hàm tính toán thuần túy, cấu trúc dữ liệu và quy tắc độc lập scene có thể ở trong lớp C# thông thường. Component phù hợp khi hành vi cần thuộc một GameObject, có dữ liệu Inspector hoặc tham gia vòng đời Unity.

## 4. Transform: nền tảng bố trí và phân cấp đối tượng

Mọi GameObject đều có **Transform** (hoặc dạng `RectTransform` cho đối tượng giao diện phù hợp), dùng để mô tả vị trí, phép quay, tỷ lệ và mối quan hệ giữa các GameObject trong Hierarchy.

| Thuộc tính/API | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `transform.position` | Vị trí trong **world space**. | Đặt NPC tại `(5, 0, 2)` trong thế giới. |
| `transform.localPosition` | Vị trí so với **Transform cha**. | Đặt vũ khí lệch `(0.5, 0, 0)` so với tay nhân vật. |
| `transform.rotation` | Góc quay ở world space, biểu diễn bằng `Quaternion`. | Hướng nhìn của camera trong thế giới. |
| `transform.localRotation` | Góc quay tương đối với cha. | Định hướng đèn pin theo tay cầm. |
| `transform.localScale` | Tỷ lệ cục bộ so với cha. | Một mô hình nhỏ bằng nửa kích thước gốc. |
| `transform.parent`, `SetParent(...)` | Quan hệ Transform cha–con. | Đặt vũ khí dưới `WeaponSocket` trên nhân vật. |
| `transform.TransformPoint(...)` | Chuyển một điểm từ local space sang world space. | Xác định vị trí đầu nòng súng trên thế giới. |
| `transform.InverseTransformPoint(...)` | Chuyển một điểm world space về local space. | Xác định người chơi ở đâu so với một căn phòng. |

**Ví dụ tọa độ dễ kiểm tra:** một GameObject `Parent` có `position = (10, 0, 0)`, `rotation` bằng góc quay 0 và `localScale = (1, 1, 1)`. Một `Child` nằm dưới `Parent` với `localPosition = (2, 0, 0)` sẽ có world `position = (12, 0, 0)`. Nếu cha bị xoay hoặc thay đổi tỷ lệ, không thể cộng vị trí thành phần một cách đơn giản: phép biến đổi của cha ảnh hưởng lên hệ tọa độ của con.

```mermaid
flowchart TD
    A[PlayerRoot - world position]
    A --> B[Visual - local position / local rotation]
    A --> C[WeaponSocket - local offset]
    C --> D[Sword - theo WeaponSocket]
    A --> E[AudioSource]
```

### Khi nào cần parent–child?

- **Trang bị:** `Sword` là con của `WeaponSocket`; khi nhân vật hoặc điểm gắn di chuyển, kiếm theo cùng.
- **Cụm vật thể:** GameObject cha `EnvironmentGroup` giúp di chuyển cả bộ cây, đá, đèn theo nhóm; từng cây có vị trí cục bộ riêng.
- **Camera:** camera làm con của đối tượng/rig trong một số thiết kế; nhưng camera theo nhân vật có thể cần nội suy hoặc thuật toán riêng để tránh giật.
- **UI:** `RectTransform` trong Canvas sử dụng anchor, pivot và kích thước; quan hệ cha–con vẫn quan trọng nhưng cách định vị giao diện khác với object 3D thông thường.

**Thận trọng:** thay đổi parent có thể làm thay đổi vị trí, góc quay và tỷ lệ nhìn thấy trong thế giới. `transform.SetParent(newParent, true)` cố giữ vị trí/quay/tỷ lệ world theo khả năng của phép biến đổi, trong khi `SetParent(newParent, false)` giữ cách biểu diễn local theo cha mới. Với hệ phân cấp có scale không đồng đều kết hợp quay, phép biến đổi có thể phức tạp; nên kiểm tra trong Scene View. Tránh scale cha bằng `(0, 0, 0)` hoặc tạo scale phi lý trên các đối tượng cần vật lý, ánh sáng và animation chính xác.

### Ví dụ code thao tác Transform

Script sau di chuyển một đối tượng theo trục X của chính nó khi chạy; chủ yếu dùng cho vật trang trí hoặc nguyên mẫu đơn giản:

```csharp
using UnityEngine;

public class LocalMover : MonoBehaviour
{
    [SerializeField, Min(0f)] private float speed = 2f;

    private void Update()
    {
        transform.Translate(Vector3.right * (speed * Time.deltaTime), Space.Self);
    }
}
```

`Time.deltaTime` chuyển đơn vị tốc độ **đơn vị/giây** thành quãng đường trong frame. `Space.Self` biểu diễn hướng theo trục local; nếu object xoay, hướng di chuyển trong thế giới cũng thay đổi. Với vật thể được điều khiển bằng vật lý (như `Rigidbody` hoặc `Rigidbody2D` động), cần chọn đúng API/bước vật lý thay vì tự ý liên tục thay Transform.

## 5. Tạo một đối tượng bằng cách ghép component trong Editor

Tình huống: cần một **vật phẩm năng lượng** có hình ảnh, vùng nhặt và âm thanh. Ví dụ 2D dưới đây cho thấy cách phân trách nhiệm giữa component dựng sẵn và component tự viết.

1. Tạo GameObject `EnergyPickup` trong Hierarchy. Thêm `SpriteRenderer` và gán sprite phù hợp.
2. Thêm `CircleCollider2D`; bật **Is Trigger** để dùng vùng nhặt mà không tạo phản ứng va chạm vật lý kiểu chắn đường.
3. Tạo component tự viết `PickupItem2D` để quyết định điều gì xảy ra khi người chơi đi vào vùng nhặt. Có thể thêm component xoay/nhấp nháy riêng chỉ để tạo hiệu ứng hình ảnh.
4. Chuẩn bị GameObject `Player` có `Collider2D`, `Rigidbody2D` và tag `Player` được gán đúng. Ít nhất một phía trong cặp trigger 2D cần `Rigidbody2D`, và cấu hình layer phải cho phép tương tác.
5. Nếu sử dụng âm thanh, gắn `AudioSource` lên đối tượng có vòng đời phù hợp hoặc phát âm bằng một hệ thống âm thanh riêng; không đặt kỳ vọng âm thanh tiếp tục chạy nếu nguồn âm thuộc GameObject vừa bị hủy.

```mermaid
flowchart TD
    P[EnergyPickup GameObject]
    P --> T[Transform]
    P --> S[SpriteRenderer]
    P --> C[CircleCollider2D: Is Trigger]
    P --> L[PickupItem2D: kiểm tra người nhặt]
    L -. gọi .-> H[Player: HealthComponent]
    L -. thông báo .-> F[UI / Audio / hiệu ứng]
```

Trong mô hình này, `CircleCollider2D` **không biết** phần thưởng là máu hay điểm; nó chỉ hỗ trợ phát hiện sự kiện va chạm/trigger. `PickupItem2D` xử lý quy tắc nhặt vật phẩm. `HealthComponent` sở hữu dữ liệu máu, trong khi phần âm thanh và giao diện có thể được xử lý bởi các listener độc lập. Cơ chế tương tác trong game 3D dùng `Collider`, `Rigidbody` và callback không có hậu tố `2D`.

## 6. Ví dụ C#: một HealthComponent dùng chung cho nhiều GameObject

Ta sẽ tách **quy tắc máu** khỏi các hệ thống phát hiện tương tác. File `HealthComponent.cs` dưới đây có thể gắn lên Player, Enemy hoặc đối tượng có thể bị phá hủy.

```csharp
using System;
using UnityEngine;

[DisallowMultipleComponent]
public class HealthComponent : MonoBehaviour
{
    [SerializeField, Min(1)] private int maxHealth = 100;

    public int MaxHealth => Mathf.Max(1, maxHealth);
    public int CurrentHealth { get; private set; }

    public event Action<int, int> HealthChanged;
    public event Action Died;

    private void Awake()
    {
        CurrentHealth = MaxHealth;
    }

    public void ApplyDamage(int amount)
    {
        if (amount <= 0 || CurrentHealth <= 0) return;

        int nextHealth = Mathf.Max(0, CurrentHealth - amount);
        if (nextHealth == CurrentHealth) return;

        CurrentHealth = nextHealth;
        HealthChanged?.Invoke(CurrentHealth, MaxHealth);

        if (CurrentHealth == 0)
        {
            Died?.Invoke();
        }
    }

    public void Heal(int amount)
    {
        if (amount <= 0 || CurrentHealth <= 0) return;

        int nextHealth = Mathf.Min(MaxHealth, CurrentHealth + amount);
        if (nextHealth == CurrentHealth) return;

        CurrentHealth = nextHealth;
        HealthChanged?.Invoke(CurrentHealth, MaxHealth);
    }
}
```

**Các điểm cần hiểu:**

- `HealthComponent` nhận trách nhiệm quản lý dữ liệu máu; mã bên ngoài chỉ gọi `ApplyDamage` hoặc `Heal`, thay vì sửa trực tiếp trạng thái.
- `[SerializeField] private` cho phép cấu hình máu tối đa trong Inspector nhưng vẫn giữ quyền truy cập C# ở mức `private`.
- `[DisallowMultipleComponent]` ngăn thêm nhiều `HealthComponent` cùng kiểu vào một GameObject theo cơ chế thông thường. Nếu ứng dụng cần nhiều nhóm máu, hãy thiết kế đối tượng chủ sở hữu riêng hoặc mô hình dữ liệu phù hợp.
- `HealthChanged` và `Died` là C# event tùy chọn để UI/âm thanh phản ứng; `HealthComponent` không cần giữ tham chiếu cứng tới HUD hoặc `AudioSource`.
- `Awake()` khởi tạo máu cho **instance** đang hoạt động. Nếu dự án cần lưu/khôi phục máu, hồi sinh hay dùng object pooling, phải thêm logic quản lý trạng thái tương ứng. Ví dụ hiện tại không hỗ trợ hồi sinh sau khi máu bằng 0.

## 7. Ví dụ C#: component tương tác chỉ sử dụng API của component khác

File `PickupItem2D.cs` nhận trigger từ vật phẩm, tìm `HealthComponent` ở GameObject của người nhặt (hoặc ở cha phù hợp), rồi đề nghị hồi máu. Không cần cho component vật phẩm biết cách HUD hay âm thanh hoạt động.

```csharp
using UnityEngine;

[RequireComponent(typeof(Collider2D))]
public class PickupItem2D : MonoBehaviour
{
    [SerializeField, Min(1)] private int healAmount = 25;

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (!other.CompareTag("Player")) return;

        HealthComponent health = other.GetComponent<HealthComponent>();
        if (health == null) return;

        health.Heal(healAmount);
        Destroy(gameObject);
    }
}
```

**Thiết lập để chạy được:**

1. Tạo `Player` với `Rigidbody2D`, một `Collider2D` và `HealthComponent`; gán tag `Player` cho **GameObject chứa Collider2D** mà trigger sẽ nhận. Nếu collider của nhân vật nằm trên GameObject con, cần điều chỉnh cách xác thực tag và tìm component ở cha; đoạn mẫu giả định collider nằm ngay trên `Player`.
2. Tạo `EnergyPickup`, thêm `CircleCollider2D` và bật **Is Trigger**, sau đó gắn `PickupItem2D` và nhập **Heal Amount = 25**.
3. Để có thể kiểm chứng hồi máu, cần một thao tác thử gây sát thương trước khi nhặt. Chẳng hạn dùng script thử ở mục 8 làm máu giảm từ 100 xuống 60 rồi di chuyển Player vào vùng nhặt.
4. Kiểm tra layer collision matrix trong phần Physics 2D và các component có enabled phù hợp. Khi Player đi vào trigger, `Heal` tăng máu lên tối đa 85 và vật phẩm bị hủy.

`[RequireComponent(typeof(Collider2D))]` hỗ trợ bảo đảm có một component tương thích khi thêm script bằng Editor; nó không tự bật **Is Trigger**, không tạo `Rigidbody2D` ở nhân vật và cũng không thiết lập layer. Việc phát `OnTriggerEnter2D` phụ thuộc vào cấu hình va chạm 2D và trạng thái đối tượng thực tế.

### Khi nào không nên Destroy ngay?

Trong trò chơi có nhiều vật phẩm tái xuất hiện, có thể dùng pooling: tắt GameObject, phục hồi trạng thái rồi bật lại sau. Khi đó cần một thành phần điều phối rõ cơ chế tái sử dụng. Ngoài ra, đoạn ví dụ nhặt vật phẩm ngay cả khi máu đã đầy; trò chơi thực tế có thể kiểm tra `CurrentHealth < MaxHealth` trước khi tiêu thụ hoặc phát hồi phục.

## 8. Thử giao tiếp giữa các component mà chưa cần viết gameplay đầy đủ

Tạo file `HealthDebugActions.cs`, gắn lên GameObject `Player` đang có `HealthComponent`:

```csharp
using UnityEngine;

[RequireComponent(typeof(HealthComponent))]
public class HealthDebugActions : MonoBehaviour
{
    private HealthComponent health;

    private void Awake()
    {
        health = GetComponent<HealthComponent>();
    }

    [ContextMenu("Take 40 Damage (Play Mode)")]
    private void TakeTestDamage()
    {
        if (!Application.isPlaying || health == null) return;

        health.ApplyDamage(40);
        Debug.Log($"Máu còn: {health.CurrentHealth}", this);
    }

    [ContextMenu("Heal 25 (Play Mode)")]
    private void HealTest()
    {
        if (!Application.isPlaying || health == null) return;

        health.Heal(25);
        Debug.Log($"Máu còn: {health.CurrentHealth}", this);
    }
}
```

Sau khi vào **Play Mode**, mở menu ngữ cảnh của component `HealthDebugActions` trong Inspector, chọn **Take 40 Damage (Play Mode)** để đưa máu từ **100 xuống 60**, rồi chọn **Heal 25 (Play Mode)** để tăng lên **85**. Nếu muốn thử nhặt vật phẩm thay cho nút Heal, hãy gây sát thương trước rồi điều khiển Player đi vào vùng trigger; sẽ nhận kết quả tương tự khi cấu hình vật lý đúng.

### Các API thường dùng để kết nối component

| API / cơ chế | Ý nghĩa | Khi dùng |
| --- | --- | --- |
| `GetComponent<T>()` | Tìm component kiểu `T` **trên cùng GameObject**. | `HealthDebugActions` lấy `HealthComponent` ở Player. |
| `TryGetComponent<T>(out var value)` | Kiểm tra có component trên cùng GameObject và lấy tham chiếu nếu tồn tại. | Khả năng là tùy chọn, cần xử lý trường hợp vắng mặt. |
| `[SerializeField] private T reference` | Gán tham chiếu qua Inspector theo kiểu mạnh. | UI nằm ở GameObject khác cần biết Player/Health nào. |
| `GetComponentInParent<T>()` | Tìm component trên GameObject hiện tại hoặc theo hướng cha. | Collider đặt ở con nhưng Health nằm ở gốc nhân vật. |
| `GetComponentInChildren<T>()` | Tìm component theo hướng con, có thể có nhiều ứng viên. | Tìm renderer/điểm gắn trong cấu trúc đã quy ước. |
| `gameObject.AddComponent<T>()` | Thêm component instance lúc chạy. | Tạo khả năng mới bằng mã khi thực sự cần. |
| `GetComponents<T>()` | Lấy các component kiểu `T` trên cùng GameObject. | Có nhiều component cùng nhóm chức năng. |
| `[RequireComponent(typeof(T))]` | Hỗ trợ bổ sung component phụ thuộc khi thêm script. | Script cần có collider, renderer hoặc component khác trên cùng GameObject. |

Đừng gọi `GetComponent<T>()` trong mọi frame chỉ vì tiện nếu tham chiếu không đổi: thường có thể lấy và lưu trong `Awake()`/`Start()` hoặc cấu hình sẵn. Ngược lại, không nên lưu một tham chiếu rồi dùng mãi nếu đối tượng đích có thể bị thay thế khi đổi scene hoặc dùng pooling; cần cập nhật tham chiếu đúng lúc.

## 9. Trạng thái active của GameObject và enabled của Component

**GameObject** có cờ `activeSelf` (trạng thái do chính đối tượng đặt) và `activeInHierarchy` (trạng thái hoạt động thực tế tính cả các cha). **Behaviour** như `MonoBehaviour`, `Renderer` và nhiều component khác có thuộc tính enabled phù hợp với loại component, nhưng **không phải mọi Component** đều có cùng cơ chế bật/tắt riêng. Đặc biệt, `Transform` không có hộp enabled độc lập kiểu MonoBehaviour.

```csharp
// Trong một MonoBehaviour, tắt riêng script hiện tại:
enabled = false;

// Tắt GameObject hiện tại (và ảnh hưởng các đối tượng con theo hierarchy):
gameObject.SetActive(false);

// Kiểm tra trạng thái thực tế trong hierarchy:
bool isActive = gameObject.activeInHierarchy;
```

Nếu GameObject cha bị tắt, các con dù có `activeSelf == true` vẫn có `activeInHierarchy == false`. Khi bật lại cha, các con có `activeSelf == true` sẽ có thể hoạt động trở lại. Một `MonoBehaviour` bị disabled sẽ không chạy `Update()` của nó; các component khác trên cùng GameObject như renderer vẫn có thể hoạt động nếu điều kiện của chúng cho phép. Nếu tắt toàn GameObject, các callback như `OnDisable()` sẽ được gọi trên các MonoBehaviour đang hoạt động bị ảnh hưởng theo quy tắc vòng đời Unity.

### Quan hệ giữa Hierarchy và thành phần

`SetActive(false)` không đơn thuần ẩn hình ảnh: nó ảnh hưởng đến nhiều hệ thống của đối tượng, như logic script, collider, renderer và các đối tượng con. Nếu chỉ muốn tạm thời ẩn sprite mà vẫn giữ phần logic, có thể tắt **renderer** phù hợp thay vì tắt toàn GameObject. Nếu chỉ muốn dừng AI mà vẫn hiển thị kẻ địch, tắt riêng component AI có thể đúng hơn. Quyết định dựa trên **điều gì cần ngừng hoạt động**.

## 10. Prefab giúp nhân bản tổ hợp component một cách nhất quán

Khi một loại đối tượng xuất hiện nhiều lần, prefab giúp lưu **cấu trúc GameObject + các component + cấu hình** thành mẫu tái sử dụng.

Ví dụ với prefab `EnergyPickup`:

1. Chuẩn bị GameObject `EnergyPickup` chứa `SpriteRenderer`, `CircleCollider2D` (Is Trigger) và `PickupItem2D`.
2. Kéo `EnergyPickup` từ **Hierarchy** vào thư mục phù hợp trong **Project** để tạo prefab asset.
3. Kéo prefab vào scene nhiều lần; mỗi **prefab instance** có cùng cấu trúc và giá trị mặc định.
4. Đổi `Heal Amount` thành 50 trên một instance. Đây là một override của instance, không nhất thiết thay đổi những instance còn lại.
5. Khi sửa giá trị mặc định hoặc cấu trúc trên prefab asset, các instance có thể nhận thay đổi tương ứng, trừ những giá trị/thuộc tính đang được ghi đè. Kiểm tra override trong Inspector trước khi kết luận việc sửa prefab chưa có tác dụng.

Các GameObject con của prefab cũng được lưu trong cấu trúc mẫu. Một mô hình 3D có `PlayerRoot` làm cha của `VisualRoot`, `WeaponSocket`, `AudioSource` và nhiều script sẽ giữ được tổ chức phân cấp khi tạo instance từ prefab. Tuy nhiên, **prefab asset không lưu được tham chiếu trực tiếp tới một GameObject thuộc riêng scene** theo cách của một scene instance. Hãy nối các tham chiếu như UI→Player ở mức scene hoặc runtime phù hợp.

Với sản phẩm có nhiều màn chơi, quản lý asset/prefab cùng hệ kiểm soát phiên bản giúp giảm trùng lặp cấu hình. Khi build lên thiết bị đích, vẫn phải kiểm tra hiệu năng của số lượng object/component thực tế; việc dùng prefab không tự loại bỏ chi phí cập nhật, vẽ hoặc vật lý của các instance.

## 11. Các lỗi thiết kế và vận hành thường gặp

| Hiện tượng | Vì sao xảy ra? | Hướng xử lý |
| --- | --- | --- |
| GameObject có tên `Enemy` nhưng không hiển thị | GameObject chỉ là vật chứa; chưa có renderer/asset phù hợp, hoặc camera/layer/active sai. | Kiểm tra Renderer, sprite/mesh, camera, layer và trạng thái active. |
| `GetComponent<HealthComponent>()` trả về `null` | Health nằm trên GameObject khác, cha/con hoặc chưa được gắn. | Kiểm tra vị trí component trong Hierarchy; dùng tham chiếu Inspector hoặc API tìm phù hợp. |
| Vũ khí lệch vị trí khi gắn vào nhân vật | Nhầm `position` và `localPosition`, hoặc parent có rotation/scale. | Kiểm tra trục local, vị trí điểm gắn và `SetParent` với tham số `worldPositionStays` hợp lý. |
| Collider 2D không phát trigger | Thiếu điều kiện Rigidbody2D/Collider2D, chưa bật Is Trigger hoặc layer lọc va chạm. | Kiểm tra đúng hệ Physics 2D, collider trên đối tượng nào và thiết lập layer. |
| Tắt một script nhưng object vẫn hiện | `enabled = false` thường chỉ dừng logic của Behaviour đó. | Nếu chỉ cần ẩn hình, tắt Renderer; nếu cần tắt toàn đối tượng, dùng `SetActive(false)` có chủ đích. |
| Thay đổi prefab không cập nhật một instance | Instance giữ override. | Xem danh sách override và quyết định giữ/revert/apply phù hợp. |
| Script ngày càng chứa nhiều `GetComponent` và điều khiển quá nhiều hệ thống | Các trách nhiệm bị gom vào một thành phần. | Xác định chủ sở hữu dữ liệu, tách hành vi và định nghĩa API/event rõ ràng. |
| Scene có hàng nghìn object cập nhật mỗi frame bị chậm | Chi phí callback, vật lý, render và tài nguyên tăng theo cấu hình thực tế. | Đo bằng Profiler trên bản build, cân nhắc giảm cập nhật không cần, pooling, tổ chức asset. |

**Một thói quen hữu ích:** đặt tên GameObject theo vai trò rõ ràng như `PlayerRoot`, `PlayerVisual`, `WeaponSocket`, `HUD`, `AudioController`; đặt tên component theo **năng lực** như `HealthComponent`, `DamageDealer`, `PickupItem2D`. Tên chỉ giúp tìm hiểu, còn chức năng thực sự đến từ component và dữ liệu gắn lên đối tượng.

## 12. Bài thực hành: tổ chức một Scene bằng component

**Tình huống:** xây dựng scene nhỏ gồm một nhân vật 2D có 100 máu, hai vật phẩm hồi máu 25 và 50, một HUD hoặc Console theo dõi máu, cùng một đối tượng `VisualRoot` có thể di chuyển theo trục local để quan sát quan hệ Transform. Người học cần chứng minh mô hình component giúp dùng lại logic và cấu hình từng đối tượng.

### Đề bài

1. Tạo GameObject `Player` với `Rigidbody2D`, `Collider2D`, `HealthComponent` và `HealthDebugActions`. Gán tag `Player` đúng đối tượng có Collider2D.
2. Tạo `EnergyPickup` với `SpriteRenderer`, `CircleCollider2D` bật **Is Trigger** và `PickupItem2D`; tạo prefab từ đối tượng này.
3. Đặt hai instance prefab vào scene; sửa `Heal Amount` thành **25** và **50**. Ghi nhận component giống nhau nhưng dữ liệu khác nhau như thế nào.
4. Trong Play Mode, gây sát thương 40 cho Player để máu còn **60**. Cho Player đi vào vật phẩm hồi 25; kết quả kỳ vọng **85**. Sau đó đi vào vật phẩm hồi 50; máu bị giới hạn ở **100**, không phải 135. Nếu chưa thiết lập thao tác di chuyển, có thể dùng Scene View hoặc mã thử nghiệm phù hợp để kiểm chứng collider/trigger, nhưng cần thực sự để hai collider tương tác trong Play Mode.
5. Tạo GameObject `VisualRoot` ở vị trí world `(10, 0, 0)`, rotation 0 và scale `(1, 1, 1)`. Tạo GameObject con `Marker` với local position `(2, 0, 0)`. Quan sát `Marker` có world position `(12, 0, 0)`; xoay `VisualRoot` quanh trục Z 90 độ và dự đoán vị trí world mới của Marker trước khi kiểm tra (với quy ước trục XY thông thường, gần `(10, 2, 0)`).
6. Thử `VisualRoot.SetActive(false)` qua Inspector, rồi bật lại; so sánh trạng thái active của cha và con. Nếu gắn `LocalMover`, thử tắt riêng component để quan sát khác biệt.
7. Mô tả bằng sơ đồ hoặc bảng trách nhiệm: thành phần nào quản lý máu, thành phần nào phát hiện nhặt, thành phần nào hiển thị, thành phần nào chịu trách nhiệm vị trí và quan hệ cha–con.

### Tiêu chí tự đánh giá

- Hai vật phẩm dùng **cùng một prefab/script** nhưng có tham số riêng; không cần tạo hai lớp `Pickup25` và `Pickup50`.
- `HealthComponent` duy trì đúng giới hạn 0…`MaxHealth` và chỉ thay đổi máu qua API có ý nghĩa.
- Người học phân biệt được **GameObject**, **component**, **Transform cha–con**, **prefab asset** và **instance override**.
- Giải thích được lý do `GetComponent<T>()` có thể trả về `null` và cách nối tham chiếu khi component nằm ở GameObject khác.
- Biết cách xác minh bằng Play Mode, Console, Scene/Inspector; nhận thức cần build và đo trên thiết bị đích khi tính năng hoàn thiện.

### Câu hỏi ôn tập

1. Tại sao một GameObject trống thường chưa có hình ảnh, chuyển động hay âm thanh dù đã có `Transform`?
2. Vì sao nên tách `HealthComponent` và `HealthBarPresenter` thay vì để một script quản lý máu đồng thời điều khiển toàn bộ UI?
3. `transform.position` khác `transform.localPosition` thế nào khi GameObject có cha?
4. Gọi `gameObject.SetActive(false)` khác tắt riêng một `MonoBehaviour` ra sao?
5. `GetComponent<T>()` và `[SerializeField] T reference` giải quyết những nhu cầu tham chiếu nào?
6. Khi một prefab instance đang override `Heal Amount`, sửa prefab asset có nhất thiết đổi tham số của instance ấy không?
7. Trong ví dụ nhặt vật phẩm, vì sao `CircleCollider2D` không nên trực tiếp lưu và cộng máu?

**Định hướng trả lời:** (1) Transform chỉ quản lý phép biến đổi/hierarchy; cần các component hiển thị, âm thanh và hành vi phù hợp. (2) Tách chủ sở hữu trạng thái khỏi cách trình bày để dễ thay UI và tái sử dụng. (3) World space và tọa độ so với cha khác nhau, đặc biệt khi cha di chuyển, xoay hoặc scale. (4) Một lệnh ảnh hưởng riêng component, lệnh kia làm cả đối tượng và các con ngừng active theo hierarchy. (5) Lấy component cùng GameObject so với gán tham chiếu có kiểu từ Inspector tới instance cần dùng. (6) Không; phải kiểm tra override. (7) Collider đảm nhiệm phát hiện tương tác; quy tắc hồi máu thuộc script gameplay, còn trạng thái máu thuộc `HealthComponent`.

## Kết luận

Tổ chức đối tượng theo mô hình component trong Unity nghĩa là dùng **GameObject** để ghép các năng lực riêng biệt, dùng **Transform** để quản lý không gian và phân cấp, và dùng **Prefab** để tái sử dụng cấu trúc đã cấu hình. Các component dựng sẵn đảm nhận hình ảnh, vật lý và âm thanh; component C# kế thừa MonoBehaviour quản lý hành vi và dữ liệu gameplay qua API rõ ràng. Khi tách đúng trách nhiệm, nối tham chiếu đúng instance và kiểm tra world/local space cùng trạng thái active, người phát triển có thể xây dựng trò chơi 2D, 3D và ứng dụng tương tác dễ mở rộng hơn, đồng thời có cơ sở quản lý tài nguyên và đo hiệu năng trên thiết bị đích.
