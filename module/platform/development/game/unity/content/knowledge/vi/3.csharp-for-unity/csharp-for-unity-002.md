# Thiết kế class, struct, interface và quan hệ giữa các kiểu

Trong **C# cho Unity**, thiết kế kiểu dữ liệu quyết định cách bạn tổ chức mã cho nhân vật, vật phẩm, đạn, hệ thống máu, âm thanh và các tính năng khác của trò chơi. Một thiết kế tốt giúp mỗi kiểu có trách nhiệm rõ ràng, giữ dữ liệu hợp lệ và cho phép thay đổi hành vi mà không sửa hàng loạt script liên quan.

Bài học thuộc chương **C# cho Unity** của **GAME_UNITY**, trong bối cảnh xây dựng và phát hành trò chơi bằng Unity: tổ chức Scene, GameObject, Prefab; lập trình bằng C# và MonoBehaviour; phối hợp với vật lý, hình ảnh, âm thanh và quản lý tài nguyên. Trọng tâm của bài này là **class**, **struct**, **interface** và các quan hệ giữa chúng. Các nguyên tắc sẽ được áp dụng vào ví dụ hệ thống nhận sát thương có thể chạy trong Unity Editor.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **class** (kiểu tham chiếu), **struct** (kiểu giá trị) và **interface** (hợp đồng hành vi).
- Thiết kế trường dữ liệu, thuộc tính, constructor, phương thức và mức truy cập phù hợp với trách nhiệm của kiểu.
- Chọn đúng quan hệ **kế thừa** (*is-a*), **thực thi interface** (*can-do*), **thành phần** (*has-a*) và **phụ thuộc sử dụng** (*uses-a*).
- Hiểu **đa hình**: nhiều kiểu khác nhau cùng được sử dụng qua một interface hoặc lớp cơ sở.
- Biết khi nào dùng class C# thuần, `MonoBehaviour`, `ScriptableObject` hoặc struct trong một dự án Unity.
- Tạo ví dụ Unity có `IDamageable`, `DamageInfo`, `Health`, `BreakableCrate` và `DamageTester`, kiểm thử trong Play Mode và giải thích luồng gọi.
- Tránh những lỗi thiết kế phổ biến: lạm dụng kế thừa, đặt dữ liệu mutable vào struct lớn, gắn trách nhiệm không liên quan và kỳ vọng Unity tự serialize mọi kiểu.

## 2. Bắt đầu từ trách nhiệm và dữ liệu của trò chơi

Giả sử bạn đang phát triển trò chơi có người chơi, kẻ địch và các thùng có thể phá hủy. Khi vật thể bị tấn công, mỗi loại đối tượng có thể xử lý khác nhau:

- Nhân vật có **máu (HP)** và trừ một lượng HP theo sát thương.
- Thùng gỗ có thể chỉ cần chịu một lần đánh hợp lệ là vỡ, bất kể lượng sát thương.
- Bẫy hoặc cánh cửa đặc biệt có thể phản ứng khi bị đánh mà không cần quản lý HP.

Nếu script gây sát thương phải viết riêng `if` cho từng loại đối tượng, mỗi lần thêm loại mục tiêu mới bạn lại phải sửa script tấn công. Ta có thể tách thiết kế thành:

1. **Dữ liệu của một lần sát thương**: lượng sát thương, đối tượng gây ra → `struct DamageInfo`.
2. **Khả năng nhận sát thương**: hợp đồng có phương thức `ApplyDamage` → `interface IDamageable`.
3. **Hành vi của từng mục tiêu**: `class Health` và `class BreakableCrate` thực thi hợp đồng theo cách riêng.
4. **Nơi phát sinh sát thương**: `class DamageTester` chỉ tìm và gọi mục tiêu nhận sát thương thông qua hợp đồng.

Cách tách này minh họa câu hỏi cốt lõi khi thiết kế: **Kiểu này lưu dữ liệu gì, đảm nhiệm hành vi gì và cần biết bao nhiêu về các kiểu khác?**

## 3. Class — kiểu tham chiếu biểu diễn thực thể và hành vi

**Class** định nghĩa kiểu tham chiếu (*reference type*). Một đối tượng được tạo từ class có danh tính riêng; các biến kiểu class có thể cùng tham chiếu tới một đối tượng. Thay đổi đối tượng qua một biến có thể được nhìn thấy qua biến khác đang trỏ tới chính đối tượng đó.

### 3.1. Một class C# thuần

```csharp
public class ScoreCounter
{
    private int points;

    public int Points => points;

    public ScoreCounter(int initialPoints)
    {
        points = initialPoints < 0 ? 0 : initialPoints;
    }

    public void Add(int amount)
    {
        if (amount > 0)
        {
            points += amount;
        }
    }
}
```

Phân tích:

| Thành phần | Vai trò |
| --- | --- |
| `public class ScoreCounter` | Khai báo kiểu có thể được mã khác sử dụng. |
| `private int points` | Giữ trạng thái bên trong; bên ngoài không được tùy ý gán giá trị sai. |
| `public int Points => points` | Cung cấp thuộc tính chỉ đọc từ bên ngoài. |
| `ScoreCounter(int initialPoints)` | Constructor khởi tạo đối tượng ở trạng thái hợp lệ. |
| `Add(int amount)` | Phương thức thể hiện hành vi và kiểm soát quy tắc cập nhật. |

Đây là **class C# thuần**, có thể tạo bằng `new` trong mã C#:

```csharp
ScoreCounter first = new ScoreCounter(10);
ScoreCounter second = first;

second.Add(5);

// first.Points == 15
// second.Points == 15: cả hai biến tham chiếu cùng một đối tượng
```

Trong ví dụ, `ScoreCounter` không kế thừa `MonoBehaviour` nên không thể kéo nó vào GameObject như một Unity Component. Bạn có thể dùng nó như một đối tượng nghiệp vụ bên trong script khác.

### 3.2. Encapsulation — kiểm soát dữ liệu

Các mức truy cập thường gặp:

| Từ khóa | Phạm vi cơ bản |
| --- | --- |
| `public` | Mã bên ngoài có quyền truy cập nếu kiểu chứa cũng truy cập được. |
| `private` | Chỉ truy cập được trong kiểu khai báo (và trong các trường hợp ngôn ngữ cho phép với thành viên lồng nhau). |
| `protected` | Trong kiểu khai báo và các kiểu dẫn xuất hợp lệ. |
| `internal` | Trong cùng assembly. |

Trong thiết kế Gameplay, một cách dùng phổ biến là **giữ trường dữ liệu ở `private`, cho phép đọc bằng property, sửa qua phương thức có kiểm tra điều kiện**. Ví dụ `Add` ngăn việc cộng số âm. Cách này giúp đối tượng luôn tuân thủ các quy tắc nghiệp vụ, tránh phải tìm mọi vị trí có thể sửa dữ liệu.

Với Unity, thuộc tính C# và dữ liệu hiển thị trong **Inspector** là hai khái niệm khác nhau: Unity thường serialize **field** phù hợp, không tự động serialize mọi **property**. Chi tiết ở mục 8.

## 4. Struct — kiểu giá trị cho nhóm dữ liệu nhỏ

**Struct** là kiểu giá trị (*value type*). Khi gán một biến struct cho biến khác hoặc truyền struct theo giá trị vào phương thức, bạn thường nhận **bản sao của chính giá trị đó**. Sửa bản sao không sửa giá trị gốc.

### 4.1. So sánh ngữ nghĩa sao chép

```csharp
public struct CellPosition
{
    public int X;
    public int Y;
}

CellPosition a = new CellPosition { X = 2, Y = 3 };
CellPosition b = a;
b.X = 9;

// a.X == 2; b.X == 9
```

Đối chiếu với `ScoreCounter` ở mục trước: sao chép biến class thường sao chép **tham chiếu**, còn gán struct thông thường sao chép **giá trị**.

| Tiêu chí | `class` | `struct` |
| --- | --- | --- |
| Phân loại C# | Kiểu tham chiếu. | Kiểu giá trị. |
| Khi gán `b = a` | Hai biến có thể trỏ cùng đối tượng. | Sao chép giá trị của struct. |
| Có thể kế thừa một class ứng dụng khác? | Có, nhưng C# chỉ cho một class cơ sở trực tiếp. | Không; struct không kế thừa class/struct tùy ý. |
| Có thể thực thi interface? | Có. | Có. |
| Có thể là `null` mặc định? | Có với kiểu tham chiếu cho phép null. | Không, trừ khi dùng `Nullable<T>` hoặc `T?`. |
| Phù hợp | Đối tượng có danh tính, trạng thái và vòng đời. | Nhóm dữ liệu nhỏ, mang ý nghĩa như một giá trị. |

**Không nên ghi nhớ máy móc "class luôn nằm trên heap, struct luôn nằm trên stack".** Vị trí lưu trữ thực tế phụ thuộc bối cảnh: struct có thể nằm trong trường của một class, trong mảng, trong đối tượng được boxing... Điều bạn cần dựa vào khi thiết kế là **ngữ nghĩa tham chiếu/giá trị và cách sử dụng**, không phải lời khẳng định tuyệt đối về vùng nhớ.

### 4.2. Dùng struct bất biến cho thông tin sát thương

Một lần sát thương là một **thông điệp dữ liệu**: số điểm sát thương và nguồn gây ra. Nếu không cần thay đổi nó sau khi tạo, `readonly struct` giúp diễn đạt rõ ý định đó:

```csharp
using UnityEngine;

public readonly struct DamageInfo
{
    public int Amount { get; }
    public GameObject Source { get; }

    public DamageInfo(int amount, GameObject source)
    {
        Amount = Mathf.Max(0, amount);
        Source = source;
    }
}
```

Trong ví dụ:

- `DamageInfo` có ý nghĩa như **một giá trị của lần gây sát thương**, không có vòng đời độc lập như GameObject.
- Constructor chặn lượng sát thương âm bằng `Mathf.Max(0, amount)`.
- `readonly struct` không cho đổi các trường instance sau khi khởi tạo; các property ở đây chỉ có `get`.
- `Source` vẫn là **tham chiếu đến GameObject**. Sao chép struct sao chép tham chiếu này, **không nhân bản** GameObject. Đây là ví dụ struct có thể chứa dữ liệu tham chiếu.

Struct nên giữ kích thước vừa phải và hành vi nhất quán. Với những dữ liệu phức tạp, biến đổi thường xuyên, cần chia sẻ danh tính hoặc chứa cây quan hệ lớn, class có thể rõ ràng hơn. Struct không mặc nhiên nhanh hơn class trong mọi trường hợp; sao chép struct lớn hoặc boxing qua interface/object có thể tốn chi phí.

> `DamageInfo` trong ví dụ là dữ liệu **runtime**. Unity không tự hiển thị hai property `Amount` và `Source` của một `readonly struct` trong Inspector. Nếu cần cấu hình một loại dữ liệu qua Inspector, hãy thiết kế các **field** serializable phù hợp hoặc một Asset cấu hình riêng.

## 5. Interface — hợp đồng hành vi, không phải vật thể của Scene

**Interface** mô tả những thành viên mà một kiểu cam kết cung cấp. Nó cho phép mã gọi quan tâm tới **khả năng** của đối tượng, không cần biết kiểu cụ thể của đối tượng.

```csharp
public interface IDamageable
{
    void ApplyDamage(DamageInfo damage);
}
```

`IDamageable` nêu một quy tắc: đối tượng nhận sát thương phải biết xử lý `ApplyDamage(DamageInfo)`. Interface **không tạo ra HP**, **không tự thêm Component** vào GameObject và **không chỉ định** mục tiêu phải giảm HP, vỡ hay phát hiệu ứng.

Ví dụ hai kiểu khác nhau có thể cùng thực thi `IDamageable`:

- `Health` trừ `damage.Amount` khỏi HP.
- `BreakableCrate` đếm số lần bị đánh hợp lệ.

Mã tấn công chỉ cần có tham chiếu kiểu `IDamageable` để gọi:

```csharp
void Hit(IDamageable target, DamageInfo damage)
{
    target.ApplyDamage(damage);
}
```

Lúc thực thi, C# gọi đúng phiên bản `ApplyDamage` của đối tượng thực tế. Đó là **đa hình thông qua interface**.

**Quy ước đặt tên:** interface C# thường bắt đầu bằng chữ `I`, chẳng hạn `IDamageable`, `IInteractable`, `ISaveable`. Đây là quy ước giúp người đọc nhận diện nhanh, không phải yêu cầu cú pháp bắt buộc.

## 6. Các quan hệ giữa các kiểu

Trong một dự án Unity, bốn quan hệ thường gặp có ý nghĩa khác nhau:

| Quan hệ | Câu hỏi thiết kế | Ví dụ | Cú pháp/biểu hiện |
| --- | --- | --- | --- |
| **Kế thừa (inheritance)** | A **là một loại** B? | `Health : MonoBehaviour`: Health là một Component Unity. | `class A : B` |
| **Thực thi interface (implementation)** | A **có khả năng** X? | `Health : IDamageable`: Health nhận được sát thương. | `class A : IX` |
| **Thành phần (composition)** | A **có / sử dụng như một bộ phận** B? | GameObject người chơi có Component Health và các Component điều khiển, hiển thị, âm thanh. | Trường tham chiếu, Component gắn trên GameObject, gọi hành vi của bộ phận. |
| **Phụ thuộc (dependency)** | A **dùng** B để hoàn thành một thao tác? | `DamageTester` tạo `DamageInfo` và gọi `IDamageable`. | Tham số, biến cục bộ, lời gọi phương thức. |

### 6.1. Kế thừa: is-a

`MonoBehaviour` là một lớp cơ sở của nhiều script trong Unity. Khi viết:

```csharp
public class Health : MonoBehaviour
{
    // Hành vi của Component Health.
}
```

`Health` kế thừa hành vi và tích hợp vòng đời mà Unity hỗ trợ cho Component. Bạn có thể gắn script `Health` vào GameObject; Unity gọi các phương thức vòng đời phù hợp như `Awake` hoặc `Start`.

Trong C#, một class chỉ có **một class cơ sở trực tiếp**, nhưng có thể thực thi **nhiều interface**:

```csharp
public class ExampleActor : MonoBehaviour, IDamageable
{
    public void ApplyDamage(DamageInfo damage)
    {
        // Xử lý sát thương.
    }
}
```

Ở đây `MonoBehaviour` là class cơ sở, còn `IDamageable` là interface được thực thi. **Đừng dùng kế thừa chỉ để chia sẻ vài dòng mã** nếu quan hệ "là một loại" không hợp lý; cách tách Component hoặc lớp hỗ trợ riêng thường linh hoạt hơn.

Nếu cần tùy biến một hành vi trong cây kế thừa, C# có `virtual` ở lớp cơ sở và `override` ở lớp con. Tuy nhiên, mỗi tầng kế thừa tạo thêm sự phụ thuộc vào thiết kế tầng trên. Các cây kế thừa sâu có thể khó kiểm soát hơn các Component nhỏ, rõ trách nhiệm.

### 6.2. Thực thi interface: can-do

`Health` và `BreakableCrate` không cần cùng một class nghiệp vụ cơ sở; chúng chỉ cần cùng thực thi `IDamageable`. Khả năng chung là "**có thể nhận sát thương**", còn cơ chế nội bộ do mỗi lớp tự quyết định.

Một struct cũng có thể thực thi interface, ví dụ `struct GridCell : IEquatable<GridCell>`, dù struct không thể kế thừa class do bạn định nghĩa. Sử dụng struct qua interface có thể gây **boxing** trong một số ngữ cảnh (ví dụ chuyển struct thành giá trị interface), cần cân nhắc trong những vòng lặp rất thường xuyên.

### 6.3. Composition: has-a

Unity khuyến khích tổ chức hành vi bằng các **Component** nhỏ gắn vào GameObject:

```text
Player (GameObject)
├── Transform
├── Health (MonoBehaviour)
├── PlayerMovement (MonoBehaviour)
├── AudioSource
└── SpriteRenderer / MeshRenderer
```

`Player` có nhiều khả năng khác nhau mà không cần class `Player` kế thừa đồng thời từ `Health`, `PlayerMovement` và `AudioSource`. Thực tế C# cũng không hỗ trợ đa kế thừa nhiều class như vậy.

Một Component có thể giữ tham chiếu tới Component khác:

```csharp
using UnityEngine;

public class HealthDisplay : MonoBehaviour
{
    [SerializeField] private Health health;

    private void Start()
    {
        if (health != null)
        {
            Debug.Log($"HP hiện tại: {health.CurrentHealth}", this);
        }
    }
}
```

Trong Inspector của `HealthDisplay`, bạn gán Component `Health` vào trường `Health`. Đây là ví dụ quan hệ sử dụng thành phần qua tham chiếu; **không cần** cho `HealthDisplay` kế thừa `Health`.

Lưu ý về thuật ngữ: trong UML, *composition* theo nghĩa chặt còn hàm ý quan hệ sở hữu/vòng đời. Khi nói về Unity, lập trình viên thường dùng "composition over inheritance" theo nghĩa **ghép các hành vi từ Component**. Không nên suy ra cứ có trường tham chiếu thì đối tượng chứa luôn sở hữu vòng đời của đối tượng được tham chiếu.

### 6.4. Dependency: uses-a và giảm phụ thuộc

So sánh hai cách viết mã gây sát thương:

```csharp
// Gắn chặt vào một kiểu cụ thể.
void HitOnlyHealth(Health target, DamageInfo damage)
{
    target.ApplyDamage(damage);
}

// Phụ thuộc vào khả năng nhận sát thương.
void HitAnyDamageable(IDamageable target, DamageInfo damage)
{
    target.ApplyDamage(damage);
}
```

Hàm thứ nhất chỉ làm việc với `Health` hoặc lớp dẫn xuất tương thích. Hàm thứ hai làm việc được với mọi kiểu thực thi `IDamageable`. Đó là nguyên tắc "**phụ thuộc vào hợp đồng khi nhiều cách triển khai thực sự cùng hợp lý**". Không cần tạo interface cho mọi class nhỏ; nên dùng khi có nhiều cách triển khai, cần kiểm thử độc lập hoặc muốn hạn chế sự phụ thuộc giữa các hệ thống.

### 6.5. Sơ đồ quan hệ của ví dụ

```mermaid
classDiagram
    class MonoBehaviour
    class IDamageable {
        <<interface>>
        +ApplyDamage(DamageInfo damage)
    }
    class DamageInfo {
        <<struct>>
        +int Amount
        +GameObject Source
    }
    class Health {
        -int maxHealth
        -int currentHealth
        +ApplyDamage(DamageInfo damage)
    }
    class BreakableCrate {
        -int hitsLeft
        +ApplyDamage(DamageInfo damage)
    }
    class DamageTester {
        -GameObject target
        +Start()
    }
    MonoBehaviour <|-- Health
    MonoBehaviour <|-- BreakableCrate
    MonoBehaviour <|-- DamageTester
    IDamageable <|.. Health
    IDamageable <|.. BreakableCrate
    DamageTester ..> IDamageable : gọi qua hợp đồng
    DamageTester ..> DamageInfo : tạo dữ liệu
    IDamageable ..> DamageInfo : nhận tham số
```

Mũi tên đường liền với tam giác thể hiện **kế thừa**; đường nét đứt với tam giác thể hiện **thực thi interface**; đường nét đứt có mũi tên thường thể hiện **phụ thuộc**. Sơ đồ giúp phát hiện chỗ nào một kiểu đang biết quá nhiều về kiểu khác.

## 7. Thực hành Unity: một hệ thống sát thương nhỏ

Bạn sẽ tạo hai loại mục tiêu cùng nhận sát thương, nhưng xử lý khác nhau. Ví dụ **không cần Input System** hay hệ thống vật lý: `DamageTester` tự gây một lần sát thương khi Scene bắt đầu Play, giúp tập trung vào thiết kế kiểu.

**Chuẩn bị:** một dự án Unity sử dụng C# và Scene với GameObject để gắn script. Trong **Project**, tạo thư mục `Assets/Scripts`. Mỗi đoạn script bên dưới phải được lưu trong tệp `.cs` có tên như tiêu đề đoạn. Nếu dự án dùng namespace riêng, hãy đặt các kiểu liên quan cùng namespace và bổ sung `using` cần thiết.

### Bước 1 — Tạo `DamageInfo.cs` (struct giá trị)

```csharp
using UnityEngine;

public readonly struct DamageInfo
{
    public int Amount { get; }
    public GameObject Source { get; }

    public DamageInfo(int amount, GameObject source)
    {
        Amount = Mathf.Max(0, amount);
        Source = source;
    }
}
```

Trong bài thực hành, ta tạo `DamageInfo` bằng `new DamageInfo(25, gameObject)` để gửi thông tin đến mục tiêu. **Đây là cách tạo giá trị struct hợp lệ**; nó không tạo GameObject mới.

### Bước 2 — Tạo `IDamageable.cs` (interface)

```csharp
public interface IDamageable
{
    void ApplyDamage(DamageInfo damage);
}
```

Một kiểu thực thi `IDamageable` phải cung cấp phương thức tương thích. Interface không giữ HP hoặc trạng thái phá hủy; đó là trách nhiệm của class thực thi.

### Bước 3 — Tạo `Health.cs` (class và MonoBehaviour)

```csharp
using UnityEngine;

public sealed class Health : MonoBehaviour, IDamageable
{
    [SerializeField, Min(1)] private int maxHealth = 100;

    private int currentHealth;
    public int CurrentHealth => currentHealth;

    private void Awake()
    {
        currentHealth = Mathf.Max(1, maxHealth);
    }

    public void ApplyDamage(DamageInfo damage)
    {
        if (currentHealth <= 0 || damage.Amount <= 0)
        {
            return;
        }

        currentHealth = Mathf.Max(0, currentHealth - damage.Amount);
        Debug.Log($"{name}: HP = {currentHealth}/{Mathf.Max(1, maxHealth)}", this);

        if (currentHealth == 0)
        {
            Debug.Log($"{name} đã hết máu.", this);
        }
    }
}
```

Giải thích các quyết định thiết kế:

- `Health : MonoBehaviour, IDamageable`: class vừa là Component Unity, vừa đáp ứng khả năng nhận sát thương.
- `sealed`: ví dụ này không cho lớp khác kế thừa `Health`; điều đó **không ảnh hưởng** tới việc gắn nhiều Component khác nhau lên cùng GameObject.
- `[SerializeField] private int maxHealth`: có thể cấu hình lượng HP tối đa trên Inspector mà giữ trường ở mức `private`.
- `currentHealth`: trạng thái đang chạy, không serialize và không cần chỉnh trực tiếp trong Inspector.
- `CurrentHealth`: property chỉ đọc bên ngoài, cho UI hoặc mã khác truy vấn. Unity không tự serialize property này để hiển thị như một trường Inspector.
- `Awake`: khởi tạo trạng thái khi Component được Unity nạp và kích hoạt theo vòng đời.
- `ApplyDamage`: giữ luật "không nhận sát thương không dương, HP không âm", giúp dữ liệu hợp lệ.

Vì `Health` kế thừa `MonoBehaviour`, **không tạo bằng `new Health()`**. Hãy gắn nó vào GameObject bằng **Add Component** trong Inspector hoặc dùng `AddComponent<Health>()` trên GameObject ở runtime.

### Bước 4 — Tạo `BreakableCrate.cs` (cùng hợp đồng, hành vi khác)

```csharp
using UnityEngine;

public sealed class BreakableCrate : MonoBehaviour, IDamageable
{
    [SerializeField, Min(1)] private int hitsToBreak = 1;
    private int hitsLeft;

    private void Awake()
    {
        hitsLeft = Mathf.Max(1, hitsToBreak);
    }

    public void ApplyDamage(DamageInfo damage)
    {
        if (hitsLeft <= 0 || damage.Amount <= 0)
        {
            return;
        }

        hitsLeft--;
        Debug.Log($"{name}: còn {hitsLeft} lần chịu đòn.", this);

        if (hitsLeft == 0)
        {
            Debug.Log($"{name} đã vỡ (mô phỏng).", this);
        }
    }
}
```

`BreakableCrate` **không kế thừa `Health`**. Nó chỉ dùng chung `IDamageable`. Trong bản demo, mỗi đòn có lượng sát thương dương tính là **một lần trúng đòn**; thuộc tính `Amount` không quyết định số lần trừ. Như vậy cùng một lời gọi `ApplyDamage` có thể có ý nghĩa khác nhau ở các class thực thi.

Để tập trung vào luồng xử lý, bản demo chỉ ghi Log khi thùng "vỡ", **không xóa GameObject, không tắt Collider và không phát hiệu ứng**. Các bước đó có thể bổ sung trong hệ thống gameplay hoàn chỉnh.

### Bước 5 — Tạo `DamageTester.cs` (phụ thuộc vào interface)

```csharp
using UnityEngine;

public sealed class DamageTester : MonoBehaviour
{
    [SerializeField] private GameObject target;
    [SerializeField, Min(0)] private int damageAmount = 25;

    private void Start()
    {
        if (target == null)
        {
            Debug.LogWarning("Chưa gán Target cho DamageTester.", this);
            return;
        }

        // Tìm MonoBehaviour trên mục tiêu có thực thi IDamageable.
        MonoBehaviour[] behaviours = target.GetComponents<MonoBehaviour>();

        foreach (MonoBehaviour behaviour in behaviours)
        {
            if (behaviour != null &&
                behaviour.isActiveAndEnabled &&
                behaviour is IDamageable damageable)
            {
                var damage = new DamageInfo(damageAmount, gameObject);
                damageable.ApplyDamage(damage);
                return;
            }
        }

        Debug.LogWarning(
            $"{target.name} không có Component IDamageable đang hoạt động.",
            this);
    }
}
```

Đây là một cách truy xuất dễ hiểu, hoạt động với các lớp triển khai `IDamageable` là **MonoBehaviour** trong ví dụ. Với một GameObject, `GetComponents<MonoBehaviour>()` lấy các MonoBehaviour được gắn trực tiếp lên đối tượng đó; vòng lặp kiểm tra từng Component có thực thi interface không. Nó **không tìm Component trên đối tượng con** và **chỉ gọi Component phù hợp đầu tiên**. Trong dự án thật, hãy xác định rõ chính sách khi một mục tiêu có nhiều Component nhận sát thương hoặc khi cần tìm trên cây đối tượng.

Khi C# gặp `behaviour is IDamageable damageable`, nó kiểm tra object thực tế có thực thi interface không. Biến `damageable` có kiểu interface, nhưng lời gọi `damageable.ApplyDamage(damage)` được chuyển tới mã của `Health` hoặc `BreakableCrate` tương ứng. `DamageTester` không cần tự phân nhánh theo loại mục tiêu.

### Bước 6 — Gắn Component và chạy kiểm thử

Trong **Hierarchy**, tạo các GameObject và cấu hình:

| GameObject | Component cần thêm | Cấu hình trong Inspector |
| --- | --- | --- |
| `PlayerTarget` (Cube hoặc Empty) | `Health` | `Max Health = 100`. |
| `CrateTarget` (Cube hoặc Empty) | `BreakableCrate` | `Hits To Break = 1`. |
| `AttackSource` (Empty) | `DamageTester` | `Target = PlayerTarget`, `Damage Amount = 25`. |

1. Lưu bốn script vào đúng bốn tệp đã nêu và **đợi Unity biên dịch**. Nếu Console có lỗi C#, sửa trước khi tiếp tục.
2. Tạo ba GameObject, gắn Component và đặt các giá trị như bảng. Kéo `PlayerTarget` từ Hierarchy vào trường `Target` của `DamageTester`.
3. Nhấn **Play**. Khi `DamageTester.Start()` chạy, Console dự kiến ghi: `PlayerTarget: HP = 75/100`.
4. Nhấn **Stop**. Trong **Edit Mode**, đổi trường `Target` của `AttackSource` thành `CrateTarget`. Không sửa mã `DamageTester`.
5. Nhấn **Play** lần nữa. Console dự kiến ghi hai thông báo: `CrateTarget: còn 0 lần chịu đòn.` và `CrateTarget đã vỡ (mô phỏng).`.
6. Dừng Play; thử đặt `Damage Amount = 0`, chạy lại. Vì cả hai class kiểm tra sát thương phải dương, không có thông báo giảm HP hoặc thùng vỡ.
7. Dừng Play, hoàn nguyên giá trị bạn muốn giữ và **lưu Scene**. Thao tác thay đổi Inspector khi đang Play thường chỉ là thay đổi tạm thời.

**Giải thích vòng đời:** `Health.Awake()` và `BreakableCrate.Awake()` khởi tạo trạng thái; `DamageTester.Start()` gửi một lần sát thương. Với các Component đang hoạt động và được nạp sẵn trong Scene, Unity thực hiện các lời gọi `Awake` trước các lời gọi `Start` của lần khởi tạo Scene tương ứng. Vì vậy trong demo, HP và số lần chịu đòn đã được khởi tạo trước khi DamageTester xử lý. Nếu dự án tạo đối tượng hoặc bật Component động trong runtime, bạn cần thiết kế và kiểm tra vòng đời theo trường hợp cụ thể.

**Điểm cần nhận ra:** cùng một `DamageTester` có thể gửi dữ liệu tới hai loại đối tượng khác nhau nhờ `IDamageable`. Bạn thay đổi **tham chiếu trong Inspector**, không sửa câu lệnh tấn công khi đổi đối tượng nhận sát thương.

## 8. C# thuần và Unity Component: thiết kế để dùng đúng Inspector

Các kiểu trong C# không có cùng quy tắc tạo đối tượng và serialization trong Unity.

| Kiểu | Cách khởi tạo/sử dụng điển hình | Có thể gắn trực tiếp làm Component? | Lưu ý với Inspector |
| --- | --- | --- | --- |
| **Class C# thuần** | `new ScoreCounter(0)`. | Không. | Class chứa dữ liệu có thể được Unity serialize inline nếu được đánh dấu và có field hỗ trợ; không tự trở thành Asset/Component. |
| **Struct C#** | `new DamageInfo(...)`, gán/truyền theo giá trị. | Không. | Struct serializable với các field được Unity hỗ trợ có thể hiện khi là field của đối tượng Unity được serialize; `readonly struct` trong ví dụ chỉ dùng runtime. |
| **Interface** | Được class/struct thực thi; dùng làm kiểu tham số hoặc tham chiếu. | Không. | Field interface thông thường không được Unity serialize/gán trực tiếp như một tham chiếu Component thông dụng. |
| **MonoBehaviour** | Gắn vào GameObject bằng Editor hoặc `AddComponent<T>()`. | Có, nếu là Component cụ thể và hợp lệ. | Các field phù hợp có thể được serialize và chỉnh trên Inspector. |
| **ScriptableObject** | Tạo Asset qua Editor hoặc instance runtime với `ScriptableObject.CreateInstance<T>()`. | Không. | Hữu ích để tách dữ liệu cấu hình dùng chung thành Asset, ví dụ cấu hình vũ khí/địch. |

### 8.1. Unity serialize field nào?

Một ví dụ cấu hình được hiển thị trong Inspector:

```csharp
using UnityEngine;

public class WeaponSettings : MonoBehaviour
{
    [SerializeField, Min(0)] private int baseDamage = 10;

    public int BaseDamage => baseDamage;
}
```

`baseDamage` là field `private` được đánh dấu `[SerializeField]` nên Unity có thể serialize và hiển thị trên Inspector. `BaseDamage` là property đọc dữ liệu từ field; property này **không tự động** trở thành field để nhập trong Inspector.

Đối với cấu trúc dữ liệu tùy chỉnh được nhúng trong Component, bạn có thể viết:

```csharp
using System;
using UnityEngine;

[Serializable]
public struct AttackStats
{
    public int Damage;
    public float Range;
}

public class AttackConfig : MonoBehaviour
{
    [SerializeField] private AttackStats stats;
}
```

Khi gắn `AttackConfig` vào GameObject, Inspector thường cho chỉnh `Damage` và `Range` bên trong `stats`. Lưu ý `[Serializable]`, `[SerializeField]` và các kiểu field được Unity hỗ trợ là các điều kiện liên quan; **không phải mọi kiểu C# đều có thể serialize bằng cách chỉ thêm attribute**.

Unity serialize class C# thuần theo cách nhúng dữ liệu mặc định và có các quy tắc riêng với **tham chiếu đối tượng, vòng tham chiếu và tính đa hình**. Trong trường hợp cần lưu tham chiếu tới những kiểu managed đa hình, `[SerializeReference]` là cơ chế nâng cao đáng nghiên cứu riêng. Nó không có nghĩa là có thể tùy ý kéo mọi Component thực thi interface vào một field interface qua Inspector.

### 8.2. Gắn interface với GameObject trong thực tế

Trong script `DamageTester`, trường gán qua Inspector có kiểu:

```csharp
[SerializeField] private GameObject target;
```

Ta gán một GameObject, rồi **tìm Component đáp ứng `IDamageable` lúc chạy**. Cách này hữu ích khi Unity Inspector cần một đối tượng có thể kéo thả mà interface không được serialize theo cơ chế Unity Object reference thông thường.

Khi đã có tham chiếu Component cụ thể, bạn vẫn có thể đưa nó vào một biến kiểu interface trong mã:

```csharp
IDamageable receiver = GetComponent<Health>();
if (receiver != null)
{
    receiver.ApplyDamage(new DamageInfo(10, gameObject));
}
```

Đoạn này minh họa phép gán hợp lệ từ `Health` sang `IDamageable`; nó chỉ chạy đúng khi GameObject có Component `Health` phù hợp. Đây là ví dụ phụ, không cần thêm vào `DamageTester` của bài thực hành.

### 8.3. Quản lý vòng đời và dữ liệu chung

- **Dữ liệu chỉ thuộc một lần tính toán**, ví dụ `DamageInfo`, thường phù hợp với struct nhỏ, rõ ý nghĩa.
- **Trạng thái của một đối tượng trong Scene**, ví dụ HP đang còn, phù hợp với Component `Health` gắn lên GameObject.
- **Cấu hình dùng chung giữa nhiều đối tượng**, ví dụ thông số loại vũ khí, có thể được đóng gói trong `ScriptableObject` Asset; các instance dùng chung Asset phải được thiết kế cẩn thận nếu có mã định sửa cấu hình khi chạy.
- **Logic thuần không cần GameObject**, ví dụ tính điểm hay công thức sát thương độc lập, có thể là class C# thuần để dễ kiểm thử.

Không gọi `new` để tự tạo một `MonoBehaviour` hoặc `ScriptableObject` theo cùng cách tạo class thuần. Với `MonoBehaviour`, dùng hệ thống Component của Unity; với `ScriptableObject`, dùng cơ chế tạo Asset hoặc `CreateInstance` thích hợp.

## 9. Chọn class, struct và interface bằng tiêu chí rõ ràng

### 9.1. Cây quyết định thực dụng

```mermaid
flowchart TD
    A["Bạn cần mô hình hóa điều gì?"]
    A --> B{"Một khả năng chung<br/>cho nhiều kiểu?"}
    B -->|"Có"| I["interface<br/>Ví dụ: IDamageable"]
    B -->|"Không"| C{"Trạng thái/hành vi cần<br/>gắn GameObject?"}
    C -->|"Có"| MB["class : MonoBehaviour<br/>Ví dụ: Health"]
    C -->|"Không"| D{"Là gói dữ liệu nhỏ,<br/>ngữ nghĩa giá trị?"}
    D -->|"Có"| ST["struct<br/>Ví dụ: DamageInfo"]
    D -->|"Không"| E{"Là cấu hình Asset<br/>dùng chung?"}
    E -->|"Có"| SO["class : ScriptableObject<br/>Ví dụ: WeaponDefinition"]
    E -->|"Không"| CL["class C# thuần<br/>Ví dụ: ScoreCounter"]
```

Đây là **quy tắc gợi ý**, không phải bộ luật bắt buộc. Chẳng hạn một class C# thuần cũng có thể được Unity serialize như dữ liệu, và một kiểu có thể vừa có trách nhiệm chính vừa thực thi nhiều interface.

### 9.2. Các câu hỏi thiết kế nên tự hỏi

1. **Một lý do để thay đổi:** loại dữ liệu và hành vi này có cùng mục đích không? `Health` không nên đồng thời điều khiển Camera và phát nhạc.
2. **Danh tính hay giá trị:** bạn cần chia sẻ một object có trạng thái lâu dài hay chỉ truyền một giá trị của một sự kiện?
3. **Có hợp đồng chung không:** nhiều mục tiêu có thật sự chia sẻ khả năng `ApplyDamage` mà không chia sẻ cách thực hiện?
4. **Ai sở hữu trạng thái:** dữ liệu đang nằm trong Component của GameObject, trong Asset cấu hình hay trong đối tượng C# thuần?
5. **Giảm phụ thuộc:** thay một kiểu triển khai có buộc bạn sửa mã gọi không? Nếu có, interface hoặc phân tách trách nhiệm có giúp ích không?
6. **Vòng đời:** đối tượng do Unity tạo/gọi vòng đời hay do mã C# tạo bằng `new`?
7. **Serialization:** dữ liệu cần thiết kế để xuất hiện trong Inspector hay chỉ tồn tại khi chạy?

Đừng tạo interface chỉ vì "mọi class phải có interface". Hãy dùng khi nó thể hiện một hợp đồng có ý nghĩa và giúp mã gọi không bị gắn cứng vào chi tiết không cần biết.

## 10. Những lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| `new Health()` không tạo được Component hoạt động đúng. | `Health` là `MonoBehaviour`, Unity quản lý vòng đời Component. | Gắn bằng **Add Component** hoặc `gameObject.AddComponent<Health>()`. |
| Không kéo được `IDamageable` vào Inspector như một Component. | Interface C# không phải Unity Object reference field được serialize trực tiếp theo cách thông thường. | Serialize `GameObject`/`MonoBehaviour` thích hợp, rồi kiểm tra interface trong mã, hoặc dùng giải pháp serialization chuyên biệt khi thật sự cần. |
| `CurrentHealth` không xuất hiện như ô sửa giá trị trên Inspector. | Đó là property chỉ đọc, còn `currentHealth` là trường `private` runtime không đánh dấu serialize. | Chỉnh `maxHealth` trong Inspector; xem trạng thái runtime bằng Debugger, mã hiển thị hoặc công cụ debug phù hợp. |
| Script không thêm được vào GameObject. | Lỗi biên dịch, class không kế thừa `MonoBehaviour`, tên lớp/tệp MonoBehaviour không khớp hoặc kiểu không hợp lệ để gắn. | Đọc **Console**, sửa lỗi C#, kiểm tra tên tệp và class. |
| Không thấy Log từ `DamageTester`. | GameObject/Component không hoạt động, đang không Play, hoặc bộ lọc Console ẩn Log/Warning. | Kiểm tra **Hierarchy**, **Inspector**, **Console** và chạy lại. |
| Console báo chưa gán `Target`. | Trường GameObject `target` chưa được nối tham chiếu. | Kéo đúng GameObject mục tiêu từ Hierarchy vào Inspector. |
| Báo không có Component `IDamageable` đang hoạt động. | Target không có Component thực thi interface, Component đang tắt, hoặc Component nằm ở GameObject con. | Kiểm tra đúng mục tiêu và vị trí Component; ví dụ chỉ tìm trên chính Target. |
| Thấy nhiều Component nhận sát thương nhưng chỉ một cái phản ứng. | `DamageTester` cố ý `return` sau khi gọi Component đầu tiên phù hợp. | Thiết kế lại quy tắc chọn mục tiêu hoặc duyệt tất cả nếu gameplay yêu cầu. |
| Copy một struct rồi sửa bản sao, dữ liệu gốc không đổi. | Struct là kiểu giá trị. | Gán giá trị mới trở lại nơi lưu hoặc cân nhắc dùng class nếu cần danh tính/trạng thái chia sẻ. |
| Hai biến class thay đổi cùng một object. | Chúng cùng tham chiếu một instance. | Tạo bản sao thực sự nếu muốn đối tượng độc lập; không nhầm gán tham chiếu với clone. |
| Sửa `Max Health` khi đang Play, thoát Play mất thay đổi. | Thay đổi Inspector trong Play Mode thông thường là tạm thời. | Chỉnh giá trị cần giữ ở **Edit Mode**, sau đó lưu Scene/Prefab. |

## 11. Bài luyện tập tự kiểm tra

Hãy tự trả lời hoặc thực hiện trước khi xem phần tự đối chiếu.

### Bài 1 — Chọn loại kiểu

Một trò chơi cần:

1. Thông tin một lần bắn: lượng sát thương, vị trí va chạm.
2. Một Component theo dõi lượng HP hiện tại của nhân vật trong Scene.
3. Một khả năng chung cho cửa, NPC và vật phẩm khi người chơi bấm tương tác.
4. Một bộ tính điểm chỉ dùng trong mã C#, không cần gắn GameObject.

Hãy chọn **struct**, **class C# thuần**, **interface** hoặc **class : MonoBehaviour** phù hợp nhất cho từng nhu cầu và giải thích ngắn gọn.

### Bài 2 — Phân biệt tham chiếu và giá trị

Dự đoán kết quả:

```csharp
ScoreCounter a = new ScoreCounter(4);
ScoreCounter b = a;
b.Add(3);

CellPosition x = new CellPosition { X = 1, Y = 2 };
CellPosition y = x;
y.X = 7;

// a.Points = ?
// x.X = ?
// y.X = ?
```

### Bài 3 — Phân biệt quan hệ

Xác định quan hệ chính trong từng câu:

1. `Health` kế thừa `MonoBehaviour`.
2. `BreakableCrate` thực thi `IDamageable`.
3. GameObject `Player` gắn nhiều Component để ghép hành vi.
4. `DamageTester` tạo `DamageInfo` rồi gọi `ApplyDamage`.

### Bài 4 — Mở rộng ví dụ Unity

Giả sử bạn muốn thêm **bia tập bắn** có thể nhận sát thương và chỉ ghi số lần trúng đòn. Không muốn thay mã `DamageTester`. Hãy nêu interface cần thực thi, phương thức bắt buộc, vị trí gắn script và cách kết nối vào trường `Target` của `DamageTester`.

### Bài 5 — Tìm lỗi thiết kế

Một script `PlayerEverything` vừa điều khiển di chuyển, tính sát thương, quản lý âm thanh, theo dõi HP và vẽ UI. Khi cần thay đổi âm thanh, người lập trình liên tục sửa chính script này. Hãy đề xuất cách chia trách nhiệm và quan hệ giữa các Component sao cho mỗi phần dễ thay đổi.

### Tự đối chiếu

1. **Bài 1:** (1) Có thể là **struct** nhỏ cho dữ liệu sự kiện; (2) **MonoBehaviour** cho Component HP trong Scene; (3) **interface** như `IInteractable`; (4) **class C# thuần** như `ScoreCounter`. Câu trả lời có thể khác nếu yêu cầu vòng đời hoặc lưu trữ thay đổi, nhưng phải giải thích lý do.
2. **Bài 2:** `a.Points = 7` vì `a` và `b` cùng tham chiếu đối tượng; `x.X = 1`, `y.X = 7` vì `y` nhận bản sao giá trị struct.
3. **Bài 3:** (1) Kế thừa (*is-a*); (2) thực thi interface (*can-do*); (3) ghép Component (*has-a*); (4) phụ thuộc sử dụng (*uses-a*).
4. **Bài 4:** Tạo class `TargetDummy : MonoBehaviour, IDamageable` và hiện thực `ApplyDamage(DamageInfo damage)` để tăng biến đếm lần trúng hợp lệ. Gắn Component vào GameObject `DummyTarget`; gán GameObject đó vào `DamageTester.Target` trong Inspector rồi Play. `DamageTester` không cần sửa vì chỉ biết `IDamageable`.
5. **Bài 5:** Tách các trách nhiệm thành các Component như `PlayerMovement`, `Health`, `DamageDealer`, `PlayerAudio` và `HealthUI`. Giao tiếp bằng tham chiếu Component, phương thức, event hoặc interface có ý nghĩa. Tránh để mọi Component cùng sửa trực tiếp trạng thái nội bộ của nhau.

## 12. Ghi nhớ và hướng phát triển

**Class** phù hợp cho đối tượng có danh tính, trạng thái và hành vi. **Struct** phù hợp cho gói giá trị nhỏ được truyền và sao chép theo ngữ nghĩa giá trị. **Interface** diễn đạt một khả năng chung để nhiều kiểu khác nhau hợp tác qua cùng hợp đồng.

Để thiết kế dễ bảo trì, hãy phân biệt **kế thừa** với **thực thi interface**, và ưu tiên ghép các Component có trách nhiệm rõ ràng trong Unity. Dữ liệu nên có nơi sở hữu và quy tắc cập nhật nhất quán; mã gọi chỉ nên biết những gì cần thiết.

Trong các hệ thống lớn hơn, cùng tư duy này có thể áp dụng cho `IInteractable` (vật thể tương tác), `IPickup` (vật phẩm thu nhặt), `IDamageable` (mục tiêu nhận sát thương), dữ liệu đòn đánh, AI, hiệu ứng âm thanh/hình ảnh, Prefab và các lớp xử lý tài nguyên. Khi dự án tiến tới nhiều GameObject hoạt động cùng lúc, bạn còn cần đo chi phí cấp phát, boxing, độ phức tạp tìm Component và hiệu năng trên **thiết bị đích** thay vì chỉ giả định một kiểu luôn hiệu quả hơn kiểu khác.
