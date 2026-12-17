# Nhận diện boxing, closure và cấp phát ngoài ý muốn trong Unity C#

Trong trò chơi viết bằng **Unity**, các script C# như `MonoBehaviour` thường chạy trong `Update`, `FixedUpdate`, callback vật lý, hệ thống UI hoặc vòng xử lý hàng trăm đối tượng. Nếu mỗi lần chạy lại tạo đối tượng trên **managed heap**, bộ gom rác (**garbage collector**, GC) phải theo dõi và thu hồi chúng. Chi phí này có thể không đáng kể ở một lần gọi nhưng trở thành nguyên nhân gây dao động thời gian khung hình khi lặp lại hàng chục đến hàng nghìn lần mỗi giây.

Hai nguồn cấp phát dễ bỏ sót là **boxing** (đóng gói value type thành object/interface) và **closure** (đối tượng lưu biến bị lambda hoặc hàm cục bộ bắt giữ). Ngoài ra, mảng mới, danh sách tạm, chuỗi, LINQ, iterator và một số API trả về bộ sưu tập cũng có thể sinh garbage ngoài ý muốn. Mục tiêu của bài học là **nhận diện cơ chế, đo bằng công cụ của Unity, rồi sửa phần thực sự ảnh hưởng tới thiết bị đích**; không đặt quy tắc cực đoan rằng mọi lệnh `new` đều xấu.

## 1. Phân biệt cấp phát managed, native và công việc của GC

C# sử dụng hai họ kiểu dữ liệu phổ biến:

- **Value type**: `int`, `float`, `bool`, `enum`, `struct` (ví dụ `Vector3`, `Quaternion`). Giá trị có thể nằm trong biến cục bộ, field của đối tượng khác hoặc phần tử mảng; **không mặc định mỗi biến value type đều nằm trên stack**, và việc tạo một `Vector3` không tự nó đồng nghĩa với cấp phát managed heap.
- **Reference type**: `class`, `string`, mảng, delegate và nhiều collection. Một instance của chúng thông thường được cấp phát trên managed heap, trừ các tối ưu hóa/runtime đặc biệt. Biến kiểu reference giữ tham chiếu tới đối tượng.

**Unity có cả managed memory và native memory.** Managed heap chứa nhiều đối tượng C#; các đối tượng Unity như `Texture`, `Mesh`, `GameObject`, `Component` còn có phần tài nguyên/bản thể native do engine quản lý. Vì vậy, `GC Alloc = 0 B` trong một đoạn C# không chứng minh game không tốn bộ nhớ hoặc không có chi phí CPU/GPU.

GC thu hồi đối tượng managed không còn được tham chiếu. Việc cấp phát nhanh hay chậm, thời điểm GC chạy và mức khựng phụ thuộc runtime, cấu hình GC, lượng đối tượng còn sống và nền tảng. **Incremental GC** (khi có và được bật trên phiên bản/nền tảng tương ứng) có thể chia nhỏ phần việc gom rác, nhưng không làm các cấp phát biến mất và không đảm bảo mọi frame đều không bị ảnh hưởng.

### 1.1. Vì sao cấp phát nhỏ có thể thành vấn đề lớn?

Giả sử một đoạn `Update` tạo **16 KiB dữ liệu managed mỗi frame** và trò chơi chạy ở 60 FPS:

\[
16\ \mathrm{KiB/frame} \times 60\ \mathrm{frame/s} = 960\ \mathrm{KiB/s}
\]

Trong một phút, lượng dữ liệu đã cấp phát là **57.600 KiB ≈ 56,25 MiB**. Đây là **lượng đã cấp phát tích lũy**, không phải lượng bộ nhớ còn chiếm sau một phút: đối tượng không còn dùng có thể đã được GC thu hồi nhiều lần. Mặt khác, nếu một closure giữ tham chiếu tới một danh sách lớn thì dữ liệu vẫn còn sống, khiến bộ nhớ khó giảm.

Trong game hành động có nhiều prefab đang hoạt động, chi phí từ một dòng code nhỏ có thể nhân với số đối tượng và số frame. Ví dụ **50 đối tượng × 128 B/đối tượng/frame × 60 FPS = 384.000 B/s**, chưa kể overhead của đối tượng và các cấp phát khác. Vì thế, cần xác định **tần suất × số lượng đối tượng × dung lượng mỗi lần** trước khi đánh giá rủi ro.

### 1.2. Ba câu hỏi chẩn đoán

Khi gặp một biểu thức C#, hãy tự hỏi:

1. Nó tạo **đối tượng managed mới** hay chỉ cập nhật giá trị trên đối tượng có sẵn?
2. Nó chạy một lần khi khởi tạo scene, khi người chơi bấm nút, hay **mỗi frame trên hàng trăm GameObject**?
3. Đối tượng được giải phóng sớm hay có thể **bị giữ sống ngoài dự kiến** bởi event, lambda, bộ đệm, biến static hoặc vòng đời prefab?

Không thể khẳng định mọi chi phí chỉ bằng cách nhìn cú pháp: compiler, phiên bản C#, cấu hình IL2CPP/Mono và API cụ thể có thể thay đổi cách cấp phát. **Profiler và phép đo trên build đại diện là bằng chứng quyết định.**

## 2. Boxing: khi value type bị chuyển thành đối tượng

**Boxing** là quá trình chuyển một giá trị kiểu `struct`/value type thành đối tượng thuộc `object` hoặc kiểu interface mà nó thực thi. Trong tình huống boxing thông thường, runtime tạo một hộp trên managed heap và **sao chép giá trị** vào hộp đó. **Unboxing** lấy lại giá trị từ hộp, yêu cầu kiểu phù hợp.

```csharp
int health = 100;

object boxedHealth = health;    // Boxing: tạo object chứa bản sao giá trị 100.
health = 50;                    // Thay đổi biến gốc, không sửa bản sao đã box.

int restored = (int)boxedHealth; // Unboxing rồi sao chép về int.
Debug.Log(restored);            // 100, không phải 50.
```

`boxedHealth` là tham chiếu tới bản sao đã được đóng gói. Do đó, boxing không chỉ có chi phí cấp phát mà còn mang ý nghĩa **copy**, dễ gây lỗi nếu lập trình viên tưởng đang sửa trực tiếp struct ban đầu. Khi unbox sang kiểu không tương thích, runtime có thể phát sinh lỗi ép kiểu.

### 2.1. Những nơi boxing thường xuất hiện

| Tình huống | Ví dụ | Vì sao cần chú ý |
| --- | --- | --- |
| Gán value type sang `object` | `object value = score;` với `score` là `int` | Boxing có chủ đích hoặc vô tình |
| Gán struct sang interface | `IDamageable x = state;` với `state` là struct | Có thể tạo hộp khi gọi qua interface |
| Dùng collection không generic | `ArrayList.Add(score)` | Giá trị kiểu `int` được đưa vào collection lưu `object` |
| API nhận `object` | `Debug.Log(score)` khi `score` là `int` | Chuyển value type vào tham số `object` có thể boxing; bản thân log còn có chi phí khác |
| Định dạng/ghi log | `string.Format("{0}", score)` hoặc API `params object[]` | Có thể tạo string, object[] và boxing tùy overload/runtime |
| Giá trị struct trong biểu thức generic hoặc interface phức tạp | Ép `struct` sang interface trước khi gọi | Hãy kiểm tra kiểu tĩnh và đường đi thực tế của lời gọi |

**Không nên kết luận mọi phép gọi `ToString()` trên struct hoặc mọi lệnh `foreach` đều boxing.** Compiler có thể dùng lời gọi đặc biệt cho value type, generic có thể tránh boxing, và từng collection có kiểu enumerator khác nhau. Khi nghi ngờ, kiểm tra mã thực tế và số liệu allocation.

### 2.2. Ví dụ: boxing qua interface

Giả sử trạng thái sát thương được lưu bằng một `struct` nhỏ:

```csharp
public interface IDamageCounter
{
    void AddDamage(int amount);
    int Total { get; }
}

public struct DamageCounter : IDamageCounter
{
    private int total;

    public int Total => total;

    public void AddDamage(int amount)
    {
        total += amount;
    }
}

public sealed class DamageExample
{
    public void Run()
    {
        DamageCounter counter = new DamageCounter();
        IDamageCounter boxed = counter;  // Boxing và tạo bản sao.

        boxed.AddDamage(10);

        // counter.Total vẫn bằng 0 vì sửa trên bản sao đã boxing.
        // boxed.Total bằng 10.
    }
}
```

Đây là một ví dụ có cả **cấp phát** và **rủi ro logic**. Nếu tính năng yêu cầu thay đổi cùng một trạng thái dùng chung, hãy cân nhắc một `class` được tạo có kiểm soát, hoặc giữ `struct` theo giá trị/`ref` và không boxing. **Không đổi struct sang class chỉ để tránh một boxing nhỏ** nếu thay đổi đó làm tăng số instance cấp phát và phá vỡ ý nghĩa dữ liệu.

### 2.3. Generic có ràng buộc giúp tránh boxing trong một số trường hợp

Khi thao tác với `struct` qua interface, generic có thể cho phép compiler phát sinh lời gọi trực tiếp với kiểu `T` mà không cần chuyển thành `object`:

```csharp
public static class DamageUtilities
{
    public static void Apply<T>(ref T counter, int amount)
        where T : struct, IDamageCounter
    {
        counter.AddDamage(amount);
    }
}

// Sử dụng:
DamageCounter data = new DamageCounter();
DamageUtilities.Apply(ref data, 10);
// data.Total == 10; không tạo interface box ở lời gọi này.
```

Ràng buộc `where T : struct, IDamageCounter` kết hợp `ref` vừa cho phép xử lý trực tiếp giá trị hiện có, vừa tránh sự nhầm lẫn bản sao. Điều này mô tả **đường gọi mẫu**; nếu code bên trong lại ép `T` sang `object` hoặc gọi API chỉ nhận object thì vẫn có thể cấp phát. Ngoài ra, `ref` chỉ nên dùng khi thực sự cần sửa trạng thái tại chỗ.

### 2.4. Cách sửa boxing có mục tiêu

- Dùng `List<int>`, `Dictionary<int, ...>` hoặc collection generic phù hợp thay cho `ArrayList`/collection chỉ lưu `object` khi xử lý nhiều value type.
- Tránh truyền giá trị số/struct vào API nhận `object` mỗi frame nếu chỉ để log. Khi cần log, giảm tần suất, gom thời điểm và chỉ tạo chuỗi lúc thực sự cần.
- Với struct thực thi interface, giữ kiểu cụ thể hoặc dùng generic có ràng buộc nếu đo được boxing ở vị trí nóng; cẩn trọng về copy và `ref`.
- Không áp dụng tối ưu hóa boxing tràn lan cho thao tác khởi tạo chỉ chạy một lần và chưa có bằng chứng ảnh hưởng hiệu năng.

## 3. Closure: khi lambda giữ biến ngoài phạm vi khai báo

**Closure** xuất hiện khi lambda hoặc hàm cục bộ sử dụng biến cục bộ/parameter khai báo ở phạm vi bao quanh. Compiler phải giữ các biến được **capture** sống đủ lâu để callback vẫn dùng được. Trong các trường hợp phổ biến, compiler sinh đối tượng phụ trợ (thường gọi là *display class*) và delegate trỏ tới phương thức tương ứng.

```csharp
using System;
using UnityEngine;

public static class ClosureExample
{
    public static Action CreateReporter(int startingScore)
    {
        int score = startingScore;
        return () => Debug.Log(score); // Capture biến cục bộ score.
    }
}
```

`score` không mất đi khi `CreateReporter` trả về: callback giữ trạng thái cần để in nó. Nếu tạo callback liên tục trong `Update`, có thể tạo thêm delegate và đối tượng lưu trạng thái mỗi frame.

**Phân biệt ba trường hợp thường bị đánh đồng:**

1. **Lambda capture biến cục bộ:** ví dụ `() => Handle(slot)` với `slot` là biến local; thường có closure object và delegate mới khi đánh giá biểu thức.
2. **Lambda dùng field của `this`:** ví dụ `() => Handle(currentSlot)` với `currentSlot` là field của component; thường capture `this` và có thể tạo delegate, nhưng **không nhất thiết** cần display class riêng.
3. **Lambda không capture:** ví dụ `() => DoStaticWork()` khi `DoStaticWork` là static; compiler có thể cache delegate tùy phiên bản/compiler. Không được mặc định mỗi lần đều cấp phát, cũng không được mặc định mọi trường hợp đều miễn phí.

### 3.1. Closure vô tình được tạo mỗi frame

Ví dụ code minh họa vấn đề:

```csharp
using System;
using UnityEngine;

public sealed class TargetScannerBad : MonoBehaviour
{
    [SerializeField] private int minimumScore = 10;

    private void Update()
    {
        int threshold = minimumScore;

        Func<int, bool> isMatch = score => score >= threshold;
        // Biến local threshold bị capture.
        // Mỗi lần Update có thể tạo closure + delegate.

        bool accepted = isMatch(12);

        if (accepted)
        {
            // Xử lý tiếp.
        }
    }
}
```

Ở ví dụ này, bộ lọc được tạo rồi dùng ngay trong cùng một frame. Không có nhu cầu callback tồn tại lâu hơn, nên việc tạo delegate là không cần thiết. Có thể thay bằng phép so sánh trực tiếp:

```csharp
using UnityEngine;

public sealed class TargetScanner : MonoBehaviour
{
    [SerializeField] private int minimumScore = 10;

    private void Update()
    {
        bool accepted = 12 >= minimumScore;

        if (accepted)
        {
            // Xử lý tiếp mà không tạo callback tạm.
        }
    }
}
```

Nếu một hàm API bắt buộc nhận delegate, hãy xem có thể dùng **method group** và lưu delegate dùng lại hay không; việc cache chỉ hợp lý khi ngữ cảnh/lifetime của callback ổn định.

### 3.2. Cache delegate đúng vòng đời

```csharp
using System;
using UnityEngine;

public sealed class CachedPredicateExample : MonoBehaviour
{
    [SerializeField] private int minimumScore = 10;

    private Predicate<int> isAccepted;

    private void Awake()
    {
        isAccepted = IsAccepted; // Tạo delegate một lần cho instance này.
    }

    private bool IsAccepted(int score)
    {
        return score >= minimumScore;
    }

    private void Update()
    {
        if (isAccepted(12))
        {
            // Xử lý.
        }
    }
}
```

`IsAccepted` đọc field hiện tại nên nếu thay `minimumScore` trong Inspector khi đang chạy, callback vẫn nhìn thấy giá trị mới. Cách này tránh tạo delegate cho mỗi `Update`, nhưng **delegate đã cache vẫn chiếm bộ nhớ khi component còn sống**, và việc gọi qua delegate có chi phí CPU so với gọi trực tiếp. Nếu có thể gọi `IsAccepted(12)` ngay, hãy ưu tiên mã đơn giản hơn.

### 3.3. Bẫy bắt biến trong vòng lặp tạo UI

Khi tạo các nút chọn màn, một đoạn code kiểu sau rất dễ dùng sai:

```csharp
for (int i = 0; i < buttons.Length; i++)
{
    buttons[i].onClick.AddListener(() => SelectLevel(i));
}
```

Biến `i` của vòng `for` được capture; các callback có thể quan sát **giá trị cuối của i** khi người chơi nhấn nút. Để mỗi nút giữ đúng chỉ số, tạo biến cục bộ riêng trong mỗi lượt:

```csharp
for (int i = 0; i < buttons.Length; i++)
{
    int levelIndex = i;
    buttons[i].onClick.AddListener(() => SelectLevel(levelIndex));
}
```

Giả sử `buttons` là mảng `Button` đã được gán, `SelectLevel(int)` là phương thức của script. Ở đây việc tạo closure **một lần khi dựng UI** là có chủ đích: mỗi nút cần lưu tham số khác nhau. Không nên loại bỏ tất cả closure bằng mọi giá. Điều cần tránh là **dựng lại listener trong `Update`**, gây nhiều callback, tăng cấp phát và có thể xử lý nhấp chuột nhiều lần.

Khi đăng ký event/listener, phải quản lý vòng đời. Lambda được tạo lại ở một biểu thức khác thường **không có cùng identity** với delegate đã đăng ký; `RemoveListener(() => ...)` không phải cách đáng tin cậy để xóa lambda cũ. Nếu cần tháo riêng listener, lưu `UnityAction`/delegate tham chiếu đã đăng ký hoặc dùng phương thức đặt tên. Tránh để callback giữ scene object đã hủy hoặc làm đối tượng sống lâu ngoài ý muốn.

### 3.4. Closure không chỉ tốn allocation: còn có thể giữ bộ nhớ lâu

```csharp
Action callback;

void CreateCallback()
{
    byte[] largeBuffer = new byte[1024 * 1024];
    callback = () => Debug.Log(largeBuffer.Length);
}
```

Trong tình huống này, callback lưu tham chiếu tới `largeBuffer`. Khi `callback` còn sống, mảng 1 MiB vẫn có thể được GC xem là còn sử dụng. Việc tối ưu hóa cần xem **retained memory** (bộ nhớ còn giữ), không chỉ “bao nhiêu B được tạo ở frame hiện tại”.

Trong hệ thống Unity dùng event static, singleton và callback UI, luôn có câu hỏi: **ai đăng ký, ai tháo đăng ký và đối tượng nào bị callback giữ lại?** Vòng đời `OnEnable`/`OnDisable` thường thích hợp cho đăng ký/hủy đăng ký sự kiện theo trạng thái bật/tắt component; trong một số hệ thống cần chủ động cleanup ở `OnDestroy`.

## 4. Những nguồn cấp phát ngoài ý muốn khác

| Mẫu code/hoạt động | Điều có thể cấp phát | Hướng xử lý |
| --- | --- | --- |
| `new int[256]` trong `Update` | Mảng mới mỗi frame | Tạo buffer một lần nếu dung lượng dự đoán được |
| `new List<Enemy>()` trong vòng quét | Instance danh sách; có thể còn cấp phát mảng nội bộ khi tăng `Capacity` | Tái sử dụng list, `Clear()`, đặt `Capacity` thích hợp |
| `list.ToArray()` mỗi frame | Mảng kết quả mới | Dùng trực tiếp list/đọc theo chỉ số hoặc buffer tái sử dụng |
| `"HP: " + health` mỗi frame | Chuỗi mới; có thể có chi phí chuyển đổi số | Chỉ cập nhật UI khi giá trị đổi hoặc theo nhịp hợp lý |
| LINQ như `Where(...).ToList()` trong đường nóng | Iterator/delegate/collection kết quả tùy biểu thức | Dùng vòng lặp có bộ nhớ tái sử dụng nếu profiler xác nhận tốn kém |
| `GetComponents<T>()` trả mảng | Mảng mới chứa kết quả | Cân nhắc overload điền `List<T>` có sẵn nếu API hỗ trợ |
| `Physics.OverlapSphere(...)` | Mảng `Collider[]` kết quả | Cân nhắc `Physics.OverlapSphereNonAlloc` với buffer có kích thước đủ |
| `yield return new WaitForSeconds(t)` lặp nhiều lần | Instance `WaitForSeconds` mỗi lần tạo; coroutine còn có trạng thái iterator | Chỉ cache nếu tham số và vòng đời thực sự cho phép; đo chi phí |
| Tạo string để `Debug.Log` liên tục | String, boxing tùy overload, xử lý log | Giảm log đường nóng, chỉ bật khi chẩn đoán |
| Delegate/event được đăng ký lại nhiều lần | Delegate, closure hoặc listener bị giữ | Đăng ký khi khởi tạo/bật và tháo đúng vòng đời |

Bảng trên mô tả **nguồn có khả năng cấp phát**, không ngụ ý mọi cách dùng đều xấu. Ví dụ gọi `GetComponents<T>()` một lần khi nạp scene và giữ kết quả để dùng tiếp có thể hoàn toàn chấp nhận được; vấn đề là thực hiện hàng nghìn lần trong đường cập nhật quan trọng.

### 4.1. `foreach` và enumerator: hiểu kiểu cụ thể

`foreach` tự nó không đồng nghĩa với garbage:

```csharp
int[] damages = { 1, 2, 3 };

foreach (int amount in damages)
{
    // Duyệt mảng thường không tạo enumerator managed trên heap.
}

List<int> scores = new List<int> { 10, 20, 30 };

foreach (int score in scores)
{
    // Enumerator của List<T> là struct trong trường hợp dùng kiểu cụ thể.
}
```

Nhưng nếu code chuyển danh sách sang `IEnumerable<T>`, gọi API sinh enumerator tham chiếu, hoặc dùng extension LINQ, đường thực thi có thể tạo iterator/box enumerator tùy trường hợp:

```csharp
IEnumerable<int> sequence = scores; // Interface collection.

foreach (int score in sequence)
{
    // Kiểm tra allocation thực tế trên runtime/API đang dùng.
}
```

Khi cần kiểm soát chặt hiệu năng, vòng `for` trên mảng/`List<T>` là lựa chọn dễ quan sát. Không nên sửa toàn bộ `foreach` trong project nếu không có số liệu cho thấy nó gây GC.

### 4.2. Chuỗi, nội suy và logging

Chuỗi C# là immutable (bất biến). Nối chuỗi hoặc tạo thông báo mới thường cần một chuỗi kết quả mới:

```csharp
// Không nên làm mỗi frame cho hàng trăm kẻ địch:
label.text = "Health: " + health;

// Phù hợp hơn khi health chỉ thay đổi theo sự kiện:
void RefreshHealthLabel(int newHealth)
{
    label.text = "Health: " + newHealth;
}
```

Nếu dự án dùng TextMeshPro hoặc hệ thống UI có API cập nhật nội dung bằng buffer/định dạng riêng, có thể cân nhắc API đó sau khi đo. `StringBuilder` có thể giảm việc tạo nhiều chuỗi trung gian khi ghép nội dung phức tạp, nhưng chuyển kết quả sang `string` vẫn thường tạo chuỗi mới. Với nội suy `$"HP: {health}"`, chi phí cụ thể phụ thuộc kiểu dữ liệu, overload và phiên bản compiler/runtime; **không khẳng định mọi biểu thức nội suy chắc chắn boxing**.

### 4.3. Cache kết quả đúng cách, không biến cache thành dữ liệu lỗi thời

Cache một danh sách, buffer hoặc delegate giúp giảm cấp phát, nhưng phải chú ý:

- **Dung lượng:** buffer cố định có thể bị đầy; nếu hàm trả về số lượng phần tử bị giới hạn, kết quả có thể bị cắt.
- **Vòng đời:** scene thay đổi và prefab bị hủy có thể làm tham chiếu cached không còn hợp lệ; phải kiểm tra và cập nhật.
- **Tính nhất quán:** cache kết quả của truy vấn biến đổi liên tục có thể dẫn tới AI hoặc va chạm dùng dữ liệu cũ.
- **Khả năng giữ bộ nhớ:** cache rất lớn hoặc static cache không được giải phóng khiến managed/native memory tồn tại lâu.

Tối ưu garbage mà làm sai hành vi gameplay hoặc tăng bộ nhớ đỉnh vượt ngân sách là một đánh đổi không hợp lý.

## 5. Ví dụ Unity: từ mảng cấp phát liên tục sang bộ đệm tái sử dụng

Một hệ thống dò collider quanh GameObject có thể viết nhanh như sau:

```csharp
using UnityEngine;

public sealed class ScannerAllocating : MonoBehaviour
{
    [SerializeField] private float radius = 5f;

    private void FixedUpdate()
    {
        Collider[] hits = Physics.OverlapSphere(transform.position, radius);

        for (int i = 0; i < hits.Length; i++)
        {
            if (hits[i].CompareTag("Enemy"))
            {
                // Xử lý collider mục tiêu.
            }
        }
    }
}
```

`Physics.OverlapSphere` trả về một mảng mới chứa kết quả mỗi lần gọi. Nếu có 100 scanner chạy ở nhịp vật lý, riêng các mảng kết quả cũng trở thành nguồn cấp phát lặp. Việc quét vật lý còn có chi phí native/CPU dù không tạo mảng.

Có thể giữ một mảng `Collider[]` cho mỗi scanner và dùng API điền vào buffer đã có:

```csharp
using Unity.Profiling;
using UnityEngine;

public sealed class ScannerNonAlloc : MonoBehaviour
{
    private static readonly ProfilerMarker ScanMarker =
        new ProfilerMarker("Gameplay.Scanner.PhysicsQuery");

    [SerializeField, Min(0f)] private float radius = 5f;
    [SerializeField] private LayerMask detectionLayers = ~0;
    [SerializeField, Min(1)] private int bufferSize = 64;

    private Collider[] hits;

    private void Awake()
    {
        // Cấp phát một lần cho mỗi instance ở giai đoạn khởi tạo.
        hits = new Collider[Mathf.Max(1, bufferSize)];
    }

    private void FixedUpdate()
    {
        using (ScanMarker.Auto())
        {
            int count = Physics.OverlapSphereNonAlloc(
                transform.position,
                radius,
                hits,
                detectionLayers,
                QueryTriggerInteraction.Ignore);

            for (int i = 0; i < count; i++)
            {
                Collider hit = hits[i];

                if (hit != null && hit.CompareTag("Enemy"))
                {
                    // Xử lý kết quả hợp lệ.
                }
            }

            // Nếu count == hits.Length, không biết liệu còn
            // collider khác đã bị bỏ qua do buffer đầy hay không.
            // Cần đo và quyết định tăng buffer hoặc đổi chiến lược.
        }
    }
}
```

Điểm quan trọng:

1. `new Collider[...]` **vẫn cấp phát**, nhưng chỉ một lần trong `Awake` cho mỗi component, thay vì tạo mảng mới ở mỗi lượt `FixedUpdate`.
2. `OverlapSphereNonAlloc` trả về số collider đã ghi vào buffer; chỉ duyệt các phần tử từ `0` đến `count - 1`. Các phần tử ngoài vùng này có thể còn giữ tham chiếu từ lượt truy vấn trước, nên không được xem chúng là kết quả hợp lệ.
3. Nếu số collider nhiều hơn dung lượng, kết quả có thể bị **cắt bớt**; lựa chọn 64 chỉ là tham số ví dụ. Cần đo mật độ đối tượng thực tế và thiết kế phản ứng khi đầy.
4. `CompareTag` kiểm tra tag mà không cần tự tạo chuỗi mới mỗi lần. Chuỗi literal `"Enemy"` không đồng nghĩa với việc tạo object string mới ở mọi frame; tag phải được định nghĩa đúng trong project.
5. `ProfilerMarker` giúp nhóm xem thời gian CPU dành cho vùng quét, **không tự đo riêng bytes GC**. Để xem allocation, mở CPU Usage/GC Alloc và các công cụ liên quan.
6. Gọi `FixedUpdate` phụ thuộc nhịp vật lý và có thể diễn ra nhiều lần trong một frame hiển thị. Việc giảm cấp phát không thay thế quyết định về **tần suất quét**; nhiều AI có thể chỉ cần quét mỗi vài tick.

Khi đối chiếu hai cách, đo trên **cùng số lượng scanner/collider, cùng thiết bị và cùng tần suất**. Nếu scanner vẫn quá chậm mà GC đã giảm, điểm nghẽn có thể nằm ở chính truy vấn vật lý, số đối tượng hoặc thuật toán xử lý kết quả.

## 6. Đo cấp phát bằng công cụ của Unity

### 6.1. Dùng Unity Profiler thay vì suy đoán

Quy trình đo được gợi ý:

1. Tạo một scene benchmark có lượng GameObject/prefab đại diện; cố định kịch bản người chơi và số lượng đối tượng.
2. Mở **Window → Analysis → Profiler**. Bắt đầu với **CPU Usage**, xem `GC Alloc` (nếu module/phiên bản hiển thị), Timeline/Hierarchy và các marker `GC.Alloc` hoặc thông tin cấp phát phù hợp.
3. Chạy trong **Unity Editor** để tìm nhanh nguồn lỗi. Khi cần kết luận về chi phí runtime, tạo **Development Build** và profile trên **thiết bị đích**.
4. Ghi số liệu qua một cửa sổ thời gian đủ dài: **B/frame** hoặc **B/s**, tần suất GC, frame time p50/p95/p99 và vị trí code có allocation.
5. Nếu công cụ cho phép, bật **Allocation Call Stacks** hoặc công cụ tương tự để truy dấu call site. **Deep Profiling** thường có overhead lớn; chỉ bật tạm khi cần khoanh vùng và không dùng kết quả ấy làm benchmark FPS cuối.
6. So sánh trước/sau thay đổi code trong điều kiện tương đương. Nếu cần biết đối tượng nào **bị giữ sống**, dùng **Memory Profiler** và so sánh snapshot thay vì chỉ nhìn GC Alloc tức thời.

Vị trí UI và tính năng call stack phụ thuộc phiên bản Unity; nếu không tìm thấy mục cụ thể, xem hướng dẫn tương ứng với phiên bản đang dùng. **GC Alloc hiển thị byte được cấp phát managed**, không phản ánh đầy đủ native allocations, texture GPU, I/O hoặc mọi chi phí CPU.

### 6.2. Đặt marker trong đường nóng

Mẫu marker tối giản:

```csharp
using Unity.Profiling;
using UnityEngine;

public sealed class CombatSimulation : MonoBehaviour
{
    private static readonly ProfilerMarker CombatMarker =
        new ProfilerMarker("Gameplay.Combat.Tick");

    private void Update()
    {
        using (CombatMarker.Auto())
        {
            SimulateCombat();
        }
    }

    private void SimulateCombat()
    {
        // Thay bằng logic gameplay thật để profile.
    }
}
```

Marker đặt tên cho vùng code để dễ lọc thời gian CPU. Trong ví dụ, `SimulateCombat` chưa làm việc gì nên số đo không có ý nghĩa benchmark. Đo allocation cần nhìn thêm phần **GC Alloc** của đoạn chạy tương ứng; không đồng nhất `ProfilerMarker` với công cụ đếm byte tự động.

### 6.3. Thiết kế phép thử so sánh

Ví dụ một game Unity có **40 NPC** cùng dùng hàm quét mục tiêu:

| Hạng mục | Cách đo | Câu hỏi cần trả lời |
| --- | --- | --- |
| Mẫu A: mỗi NPC tạo `Collider[]` mới | Profile 3–5 phút trong cảnh có mật độ collider cố định | Tổng GC Alloc B/s và frame spike có tăng khi nhân số NPC không? |
| Mẫu B: mỗi NPC có buffer lưu ở `Awake` | Cùng build config, cùng đường di chuyển, cùng thiết bị | GC Alloc giảm bao nhiêu? CPU truy vấn vật lý có thay đổi không? |
| Đỉnh tải | Thêm đối tượng đến mật độ cao nhất hợp lệ | Buffer có bị đầy, bỏ sót target không? |
| Chơi dài hạn | Lặp chuyển scene, spawn/despawn NPC | Buffer/callback có giữ collider, GameObject hoặc scene cũ sống lâu không? |

Khi tính **B/s**, nhớ đo cùng điều kiện tần số vật lý. Trong Unity, `FixedUpdate` được gọi theo bước thời gian vật lý, không mặc định “một lần mỗi frame”. Chỉ dùng số lượng được đo hoặc cấu hình thực tế để quy đổi.

### 6.4. Dấu hiệu phân biệt hai loại lỗi bộ nhớ

- **Nhiều allocation nhưng heap về mức ổn định sau GC:** khả năng có các đối tượng tạm tồn tại ngắn, gây công việc gom rác liên tục.
- **Managed memory tăng liên tục sau nhiều lần tải scene và không giảm hợp lý:** có thể là cache, event, closure hoặc đối tượng giữ tham chiếu lâu; cần so sánh snapshot và GC root/retaining path nếu công cụ hỗ trợ.
- **GC Alloc thấp nhưng bộ nhớ tổng tăng:** kiểm tra native allocations, asset, texture, render texture, mesh, Addressables/AssetBundle và vòng đời tài nguyên Unity.

Không kết luận “rò rỉ bộ nhớ” chỉ từ biểu đồ heap reserved tăng: runtime có thể **giữ vùng bộ nhớ dự trữ để dùng lại** dù lượng đối tượng đang sống đã giảm. Cần phân biệt **allocated, used, reserved, resident** theo định nghĩa công cụ và hệ điều hành.

## 7. Ra quyết định tối ưu theo mức độ tác động

Một cách làm hữu ích là phân loại đường code:

| Mức ưu tiên | Đặc điểm | Quyết định điển hình |
| --- | --- | --- |
| **Cao** | `Update`/`FixedUpdate` ở nhiều NPC, loop combat, rendering/UI cập nhật liên tục | Đo GC Alloc, loại boxing/closure/mảng tạm không cần thiết, xem CPU time |
| **Trung bình** | Tải scene, spawn nhiều prefab, dựng danh sách UI định kỳ | Tối ưu nếu gây spike hoặc vượt ngân sách loading/bộ nhớ |
| **Thấp** | Khởi tạo một lần, menu hiếm mở, thông báo log khi xảy ra lỗi | Giữ code dễ đọc nếu chi phí không đáng kể |

Ưu tiên theo **nút thắt thực đo**. Nếu GPU là giới hạn FPS, loại bỏ vài byte boxing trên CPU có thể không cải thiện FPS; tuy nhiên vẫn có ích nếu chúng gây GC spike. Ngược lại, nếu đã đạt ngân sách và không có giật, biến mọi lambda thành method group có thể khiến mã khó hiểu mà không mang lại lợi ích đáng kể.

Các kỹ thuật như object pooling, tái sử dụng list/buffer, cache delegate và thay đổi API giúp giảm allocation, nhưng cần làm đúng:

- **Object pooling:** hữu ích khi liên tục spawn/despawn đối tượng, nhưng phải reset state, callback, particle, physics và vòng đời prefab khi trả về pool. Pool giữ đối tượng sống, vì thế có thể làm bộ nhớ nền tăng.
- **Buffer dùng lại:** tránh mảng mới nhưng phải xử lý kích thước, tính đồng bộ nếu dùng từ nhiều luồng, và dữ liệu stale.
- **Closure được cache:** tránh tạo lặp nhưng không được giữ tham chiếu tới đối tượng đã hủy; tháo event/listener đúng lúc.
- **Generic tránh boxing:** giữ API dễ hiểu và đảm bảo copy/value semantics mong muốn.
- **Giảm log và chuỗi:** không mất thông tin chẩn đoán cần thiết; có thể bật log theo build config hoặc sự kiện.

## 8. Bài thực hành: truy tìm và khắc phục allocation

### 8.1. Đề bài

Trong một scene Unity giả định, có **50 kẻ địch** hoạt động đồng thời; tất cả dùng component sau. Game hướng tới **60 FPS** trên điện thoại đích. Để tiện tính toán, giả sử đoạn `Update` chạy một lần mỗi frame cho mỗi kẻ địch và mọi kẻ địch luôn active:

```csharp
using System;
using UnityEngine;

public sealed class EnemyHudBad : MonoBehaviour
{
    [SerializeField] private int health = 100;

    private void Update()
    {
        object boxedHealth = health;

        int snapshot = health;
        Action callback = () => Debug.Log(snapshot);

        int[] scratch = new int[256];

        // Chỉ dùng hai giá trị này trong điều kiện để ví dụ
        // thực sự có đường đọc box và buffer tạm.
        if (scratch.Length > 0 &&
            boxedHealth is int remaining && remaining <= 0)
        {
            callback();
        }
    }
}
```

Yêu cầu:

1. Chỉ ra **từng biểu thức** có khả năng tạo managed allocation, phân biệt boxing, closure/delegate, mảng và chuỗi/log.
2. Chỉ tính **phần payload `int[]`** (không tính header, padding, GC metadata): mỗi lần `new int[256]` cần bao nhiêu byte? Tổng byte payload của **50 kẻ địch** ở **60 FPS** trong một giây và một phút là bao nhiêu?
3. Đề xuất cách sửa để không tạo `int[]`, box và callback mới trong `Update` nếu chúng không cần thiết cho gameplay. Nếu thực sự phải dùng mảng, hãy chọn vòng đời cấp phát phù hợp.
4. Trình bày phép đo trên Unity Profiler để xác nhận sửa đổi; nêu lý do không thể lấy phép tính payload ở câu 2 làm **số GC Alloc chính xác**.
5. Nếu bỏ boxing và closure mà FPS vẫn giảm khi rất nhiều kẻ địch xuất hiện, cần kiểm tra những hệ thống nào tiếp theo?

### 8.2. Gợi ý tự đối chiếu

**Câu 1.** `object boxedHealth = health` boxing `int` và có thể tạo một object managed; `Action callback = () => Debug.Log(snapshot)` capture biến cục bộ `snapshot`, thường tạo closure và delegate khi `Update` chạy; `new int[256]` tạo mảng mới. Khi callback được gọi, `Debug.Log(snapshot)` còn có thể boxing và chi phí logging. Ở code giả định, việc cấp phát callback **vẫn xảy ra mỗi frame** dù điều kiện `health <= 0` hiếm khi đúng, vì callback được tạo trước câu lệnh `if`.

**Câu 2.** Payload mỗi mảng: **256 × 4 = 1.024 B**. Mỗi frame của 50 kẻ địch: **50 × 1.024 = 51.200 B**. Trong một giây ở 60 FPS: **3.072.000 B/s**, tương đương **3.000 KiB/s ≈ 2,93 MiB/s**. Trong một phút: **184.320.000 B ≈ 175,78 MiB** payload đã cấp phát tích lũy. Đây không phải lượng memory còn được giữ sau một phút, không gồm object header, alignment, closure, delegate và log, và chỉ đúng với giả định 50 `Update`/frame ở 60 FPS.

**Câu 3.** Nếu các giá trị chỉ để minh họa và không phục vụ chức năng, hãy **xóa hoàn toàn** ba biến tạm. Nếu gameplay cần buffer 256 số nguyên, tạo `private int[] scratch;` trong component và gán `scratch = new int[256];` ở `Awake`, sau đó dùng lại và reset phần tử cần thiết. Nếu cần xử lý khi máu về 0, gọi phương thức xử lý trực tiếp **ở thời điểm máu thay đổi** thay vì tạo callback mỗi frame.

**Câu 4.** Dùng CPU Usage/GC Alloc, tìm nguồn `GC.Alloc`, cân nhắc call stack hoặc Deep Profiling trong quá trình điều tra; so sánh cùng scene, máy, cấu hình build, số kẻ địch và thời lượng. Số profiler có thể lớn hơn payload tính tay do header/alignment, boxing, closure/delegate và các công việc khác, hoặc khác vì runtime/compiler tối ưu hóa một số thao tác. Phép tính chỉ là **mức dữ liệu mảng tối thiểu theo giả định**, không thay thế phép đo.

**Câu 5.** Kiểm tra main thread, vật lý/Collider, AI, animation, rendering, số renderer, GPU time và việc spawn/despawn prefab; đừng quy mọi hiện tượng giảm FPS cho GC.

### 8.3. Checklist đánh giá kết quả

- Chỉ ra được **điểm sinh allocation** thay vì phỏng đoán dựa trên từ khóa `new` đơn lẻ.
- Giải thích được **boxing sao chép giá trị**, và closure có thể giữ biến/đối tượng ngoài vòng đời dự kiến.
- Tính đúng B, KiB, MiB theo số đối tượng và nhịp cập nhật; phân biệt **allocation tích lũy** với **heap đang sử dụng**.
- Biết đo **GC Alloc**, xem call stack/marker khi cần và kiểm chứng trên thiết bị đích.
- Đề xuất tối ưu vẫn giữ hành vi gameplay, xử lý đúng buffer capacity và vòng đời event/scene.

**Kết quả cần đạt:** người học có thể đọc code Unity C#, phát hiện boxing, lambda capture, mảng và collection tạm; xác định chúng có xuất hiện trên đường cập nhật nóng hay không; dùng Unity Profiler để tìm và xác nhận nguồn managed allocation; và giảm cấp phát có căn cứ mà không tạo lỗi logic hoặc tăng bộ nhớ tồn lưu ngoài ý muốn.
