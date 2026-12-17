# Phân biệt kiểu giá trị, kiểu tham chiếu và chi phí sao chép trong C# cho Unity

Khi phát triển trò chơi với **Unity**, bạn thường truyền dữ liệu giữa các script C#, cập nhật vị trí GameObject qua `Transform`, lưu trạng thái nhân vật và xử lý hàng nghìn phần tử mỗi khung hình. Một lỗi rất dễ gặp là nghĩ rằng gán `b = a` luôn tạo ra một bản sao độc lập, hoặc cho rằng truyền một đối tượng vào hàm đồng nghĩa với truyền biến bằng tham chiếu. Cả hai nhận định đều không đúng trong mọi trường hợp.

Bài học thuộc chương **C# cho Unity** của module **GAME_UNITY**, tập trung vào cách C# biểu diễn và sao chép dữ liệu. Kiến thức này là nền tảng để viết `MonoBehaviour` đúng hành vi, thiết kế dữ liệu cho gameplay, làm việc với GameObject/prefab và nhận diện chi phí CPU, cấp phát bộ nhớ và garbage collection (GC) trên thiết bị đích.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận biết **value type** (kiểu giá trị) và **reference type** (kiểu tham chiếu) trong C# và Unity.
2. Dự đoán điều gì xảy ra khi **gán biến**, **truyền tham số** và **sửa thuộc tính** của hai nhóm kiểu.
3. Giải thích vì sao `Vector3` nhận từ `Transform.position` cần được gán lại sau khi sửa.
4. Phân biệt sao chép dữ liệu, sao chép tham chiếu, **shallow copy**, sao chép thực sự một GameObject và **boxing**.
5. Đánh giá chi phí sao chép phù hợp với từng tình huống thay vì mặc định kiểu nào cũng nhanh hơn.

## 2. Hai nhóm kiểu dữ liệu trong C#

Trong C#, một **biến kiểu giá trị** chứa giá trị của nó; khi gán sang biến cùng kiểu, về mặt ngữ nghĩa ta nhận được một **giá trị độc lập**. Một **biến kiểu tham chiếu** giữ tham chiếu tới một đối tượng; khi gán sang biến khác, hai biến có thể cùng trỏ tới **một đối tượng**.

| Tiêu chí | Kiểu giá trị (`value type`) | Kiểu tham chiếu (`reference type`) |
| --- | --- | --- |
| Ví dụ C# | `int`, `float`, `bool`, `enum`, `struct`, `Vector3`, `Quaternion`, `Color` | `class`, `string`, mảng, `List<T>`, `GameObject`, `Transform`, `MonoBehaviour` |
| Khi thực hiện `b = a` | Sao chép **giá trị** để `b` có bản riêng | Sao chép **tham chiếu**; đối tượng gốc không được nhân bản |
| Sau khi gán, sửa dữ liệu | Sửa trường của `b` không sửa trường tương ứng của `a` | Sửa **nội dung đối tượng dùng chung** qua `b` có thể quan sát qua `a` |
| Có thể mang giá trị `null`? | Kiểu giá trị thông thường không; `Nullable<T>`/`T?` có thể biểu diễn thiếu giá trị | Có thể là `null` (với các kiểu tham chiếu thông thường) |
| Cách khai báo kiểu tự tạo | `struct`, `enum` | `class`, `interface`, `delegate`, mảng |
| Chi phí gán thường gặp | Phụ thuộc kích thước và tối ưu hóa của kiểu giá trị | Chủ yếu là sao chép một tham chiếu, không sao chép toàn bộ đối tượng |

**Không đồng nhất “value type = stack” và “reference type = heap”.** Kiểu giá trị có thể nằm trong một đối tượng nằm trên heap, trong phần tử mảng, hoặc bị *boxing* thành đối tượng; trình biên dịch/JIT cũng có thể giữ dữ liệu trong thanh ghi. Kiểu tham chiếu là cách biểu diễn **quan hệ tới đối tượng**, còn vị trí cấp phát cụ thể phụ thuộc môi trường thực thi và cách sử dụng.

**Không đồng nhất “value type = bất biến”.** Một `struct` hoàn toàn có thể có trường thay đổi được. Ý nghĩa quan trọng của phép gán là **hai bản giá trị độc lập**; bạn vẫn có thể sửa từng bản.

## 3. Phép gán: sao chép giá trị khác sao chép tham chiếu thế nào?

### 3.1. Kiểu giá trị: thay đổi bản sao không ảnh hưởng bản gốc

```csharp
using UnityEngine;

public class ValueCopyExample : MonoBehaviour
{
    private void Start()
    {
        int hpA = 100;
        int hpB = hpA; // Sao chép giá trị 100.
        hpB -= 25;

        Debug.Log($"hpA = {hpA}, hpB = {hpB}");
        // Kết quả: hpA = 100, hpB = 75.

        Vector3 posA = new Vector3(1f, 2f, 3f);
        Vector3 posB = posA; // Vector3 là struct.
        posB.x = 99f;

        Debug.Log($"posA.x = {posA.x}, posB.x = {posB.x}");
        // Kết quả: posA.x = 1, posB.x = 99.
    }
}
```

`Vector3` lưu ba thành phần `x`, `y`, `z`. Khi gán `posB = posA`, những dữ liệu đó được sao chép theo ngữ nghĩa giá trị. C# bảo đảm việc thay đổi `posB.x` sẽ không thay đổi `posA.x`.

### 3.2. Kiểu tham chiếu: hai biến cùng trỏ một đối tượng

```csharp
using UnityEngine;

public class ReferenceCopyExample : MonoBehaviour
{
    private sealed class PlayerState
    {
        public int Hp;
    }

    private void Start()
    {
        PlayerState playerA = new PlayerState { Hp = 100 };
        PlayerState playerB = playerA; // Sao chép tham chiếu.

        playerB.Hp -= 25;

        Debug.Log($"playerA.Hp = {playerA.Hp}");
        // Kết quả: 75.

        Debug.Log(ReferenceEquals(playerA, playerB));
        // Kết quả: True — cùng một đối tượng C#.
    }
}
```

Ở đây `new PlayerState` tạo **một đối tượng**; `playerA` và `playerB` chỉ là hai biến cùng tham chiếu tới nó.

```text
Kiểu giá trị:                   Kiểu tham chiếu:

posA --> [1, 2, 3]             playerA --+
                                           +--> [PlayerState: Hp = 75]
posB --> [99, 2, 3]            playerB --+

(hai bản dữ liệu riêng)         (hai tham chiếu, một đối tượng)
```

Nếu viết `playerB = new PlayerState { Hp = 50 }` sau đó, chỉ biến `playerB` trỏ sang đối tượng mới; `playerA` vẫn trỏ tới đối tượng có `Hp = 75`. **Gán lại biến tham chiếu** khác với **thay đổi trạng thái của đối tượng** mà biến đó tham chiếu.

### 3.3. `string` là tham chiếu nhưng bất biến

```csharp
string gameA = "Unity";
string gameB = gameA;

gameB += " 3D";

Debug.Log(gameA); // Unity
Debug.Log(gameB); // Unity 3D
```

`string` là kiểu tham chiếu, nhưng chuỗi C# là **immutable** (bất biến): phép ghép chuỗi tạo ra giá trị chuỗi mới rồi gán tham chiếu mới cho `gameB`. Vì vậy, việc `gameA` không thay đổi **không chứng minh** `string` là kiểu giá trị.

## 4. Truyền tham số: “tham trị” không đồng nghĩa “kiểu giá trị”

Mặc định, C# truyền tham số **theo giá trị** (*pass by value*) đối với **cả hai nhóm kiểu**:

- Với kiểu giá trị, hàm nhận **bản sao của giá trị**.
- Với kiểu tham chiếu, hàm nhận **bản sao của tham chiếu**. Hàm có thể sửa đối tượng dùng chung, nhưng gán lại biến tham số không làm biến phía gọi trỏ sang đối tượng khác.

```csharp
using UnityEngine;

public class ParameterExample : MonoBehaviour
{
    private sealed class Health
    {
        public int Value;
    }

    private static void ChangeNumber(int number)
    {
        number = 0;
    }

    private static void ChangeHealth(Health health)
    {
        health.Value = 0; // Sửa đối tượng dùng chung.
    }

    private static void ReplaceHealth(Health health)
    {
        health = new Health { Value = 999 }; // Chỉ đổi biến tham số cục bộ.
    }

    private void Start()
    {
        int hp = 100;
        ChangeNumber(hp);
        Debug.Log(hp); // 100

        Health state = new Health { Value = 100 };
        ChangeHealth(state);
        Debug.Log(state.Value); // 0

        ReplaceHealth(state);
        Debug.Log(state.Value); // Vẫn là 0, không phải 999.
    }
}
```

### `ref`, `out` và `in` làm gì?

Các từ khóa này thay đổi cách **truyền biến**:

| Cách khai báo | Ý nghĩa | Điểm cần nhớ |
| --- | --- | --- |
| `T value` | Truyền theo giá trị (mặc định) | Với class, giá trị được sao chép chính là tham chiếu. |
| `ref T value` | Truyền chính biến từ phía gọi để có thể đọc và ghi | Biến phải được khởi tạo trước khi gọi; phía gọi cũng ghi `ref`. |
| `out T value` | Hàm ghi giá trị đầu ra vào biến phía gọi | Hàm bắt buộc gán giá trị trước khi trả về; phía gọi ghi `out`. |
| `in T value` | Truyền tham số theo tham chiếu chỉ đọc ở mức tham số | Có thể hữu ích với struct lớn; mức tiết kiệm copy phụ thuộc kiểu và mã thực thi. |

Ví dụ sửa trực tiếp biến `Vector3` của phía gọi:

```csharp
using UnityEngine;

public class RefParameterExample : MonoBehaviour
{
    private static void Raise(ref Vector3 position)
    {
        position.y += 1f;
    }

    private void Start()
    {
        Vector3 spawn = Vector3.zero;
        Raise(ref spawn);
        Debug.Log(spawn); // (0.00, 1.00, 0.00)
    }
}
```

Không thể tự động thêm `ref` vào mọi lời gọi: chữ ký phương thức và đối số phải phù hợp. Cũng không thể truyền trực tiếp thuộc tính thông thường như `transform.position` bằng `ref`, vì đây là **property**, không phải một biến có thể truyền theo cách đó.

## 5. Hai tình huống đặc trưng trong Unity

### 5.1. `Transform.position` trả về `Vector3`: sửa bản sao rồi gán lại

`Transform` là một component kiểu **class**; thuộc tính `position` của nó trả về **Vector3**, một **struct**. Đọc `transform.position` tạo một giá trị `Vector3` để mã C# thao tác.

```csharp
using UnityEngine;

public class MoveUpOnce : MonoBehaviour
{
    private void Start()
    {
        Vector3 currentPosition = transform.position;
        currentPosition.y += 2f;

        // Chỉ thay đổi biến currentPosition, GameObject chưa di chuyển.
        transform.position = currentPosition; // Gán lại để cập nhật GameObject.
    }
}
```

Một cách viết ngắn tương đương:

```csharp
transform.position += Vector3.up * 2f;
```

Biểu thức này đọc `position`, tính giá trị `Vector3` mới, rồi **gán lại property**. Nhưng cách sau **không hợp lệ**:

```csharp
// LỖI C# CS1612: không thể sửa trực tiếp trường của giá trị
// struct được trả về từ property theo cách này.
transform.position.y += 2f;
```

Lỗi tương tự có thể xuất hiện khi sửa `transform.localPosition.x`, `transform.eulerAngles.y` hoặc thành phần của một property trả về struct khác. Cách giải là **đọc → sửa biến tạm → gán lại**, hoặc dùng API thích hợp như `transform.Translate` khi hành vi mong muốn là di chuyển.

### 5.2. `GameObject`, `Transform`, `MonoBehaviour` là tham chiếu

```csharp
GameObject first = gameObject;
GameObject second = first;

second.name = "Renamed";

Debug.Log(first.name); // Renamed — cùng GameObject.
```

Đoạn trên **không tạo GameObject thứ hai**. Khi cần tạo bản sao GameObject hoặc prefab trong Scene, dùng API **`Instantiate`**:

```csharp
GameObject duplicate = Instantiate(gameObject);
duplicate.name = "Clone";
```

`Instantiate` tạo đối tượng Unity mới theo bản gốc và có chi phí xây dựng/cấp phát tương ứng. Nó khác hoàn toàn phép gán tham chiếu `second = first`. Nếu một class C# của bạn chứa trường tham chiếu tới dữ liệu chia sẻ, việc nhân bản ở cấp đối tượng nào cần được xem xét theo cơ chế sao chép/serialize của trường đó; đừng mặc định mọi quan hệ tham chiếu đều trở thành một bản sao sâu độc lập.

**Lưu ý về `UnityEngine.Object`:** lớp nền của `GameObject`, `Component`, `MonoBehaviour` có cách so sánh với `null` đặc biệt. Sau `Destroy(componentOrGameObject)` và khi đối tượng native thực sự đã bị hủy, biến tham chiếu C# vẫn có thể còn tồn tại nhưng biểu thức `obj == null` của Unity trả về `true`. Vì thế **vòng đời đối tượng Unity** không thể suy luận chỉ từ cơ chế GC của class C# thông thường.

## 6. Sao chép struct chứa tham chiếu: vì sao chưa chắc là “deep copy”?

Một `struct` được sao chép theo giá trị **từng trường về mặt ngữ nghĩa**, nhưng nếu trường nào là **tham chiếu**, bản sao chỉ có **bản sao của tham chiếu đó**.

```csharp
using UnityEngine;

public struct InventorySnapshot
{
    public int Coins;
    public int[] ItemIds;
}

public class ShallowCopyExample : MonoBehaviour
{
    private void Start()
    {
        InventorySnapshot a = new InventorySnapshot
        {
            Coins = 10,
            ItemIds = new int[] { 100, 200 }
        };

        InventorySnapshot b = a; // Sao chép struct.
        b.Coins = 99;
        b.ItemIds[0] = 999;

        Debug.Log(a.Coins);      // 10: trường giá trị độc lập.
        Debug.Log(a.ItemIds[0]); // 999: cùng một mảng được tham chiếu.
    }
}
```

Nếu cần hai bản dữ liệu hoàn toàn độc lập trong ví dụ này, cần tạo mảng riêng:

```csharp
InventorySnapshot b = a;
b.ItemIds = (int[])a.ItemIds.Clone(); // Sao chép một tầng phần tử int.
```

Mảng `int[]` là một đối tượng tham chiếu, còn mỗi phần tử `int` là kiểu giá trị. `Clone()` ở đây tạo **mảng mới** với các số nguyên đã sao chép. Nếu là mảng các đối tượng class, `Clone()` chỉ sao chép **tham chiếu tới từng phần tử**, không tự nhân bản các đối tượng nằm trong mảng.

## 7. Kiểu phần tử và kiểu tập hợp là hai vấn đề khác nhau

Mọi **mảng C#** đều là kiểu tham chiếu, dù chứa phần tử kiểu giá trị:

```csharp
Vector3[] positions = { Vector3.zero };
Vector3[] alias = positions;

alias[0] = Vector3.one;
Debug.Log(positions[0]); // (1.00, 1.00, 1.00): cùng mảng.

Vector3[] separate = (Vector3[])positions.Clone();
separate[0] = Vector3.zero;
Debug.Log(positions[0]); // Vẫn (1.00, 1.00, 1.00).
```

- `Vector3` là value type, nhưng `Vector3[]` là reference type.
- `List<Vector3>` là **đối tượng class**, chứa phần tử `Vector3` theo kiểu phần tử giá trị. `List<Vector3> another = original;` khiến hai biến cùng trỏ tới một danh sách.
- `List<Transform>` lưu các **tham chiếu** tới component. Sao chép danh sách bằng `new List<Transform>(original)` tạo danh sách mới nhưng các phần tử vẫn trỏ tới những `Transform` cũ.

Ví dụ rủi ro khi đọc phần tử struct để sửa:

```csharp
Vector3[] points = { Vector3.zero };
Vector3 point = points[0];
point.x = 5f;

// Phải gán lại nếu muốn sửa phần tử mảng:
points[0] = point;
```

Với `List<Vector3>`, `var point = points[0]; point.x = 5f;` cũng chỉ sửa bản sao địa phương; cần ghi lại `points[0] = point`. Trong khi đó, với `List<MyClass>`, việc sửa một trường của **đối tượng** lấy từ danh sách sẽ ảnh hưởng tới chính đối tượng ấy.

## 8. Chi phí sao chép thực sự đến từ đâu?

**Không có quy tắc “struct luôn nhanh hơn class” hoặc ngược lại.** Kết quả phụ thuộc kích thước dữ liệu, tần suất thao tác, bố cục bộ nhớ, số cấp phát, khả năng tối ưu hóa và môi trường chạy Unity/thiết bị đích.

| Thao tác | Điều gì được sao chép/tạo mới? | Hệ quả thường gặp |
| --- | --- | --- |
| `int b = a` | Giá trị số nguyên | Chi phí rất nhỏ; tự nó không đòi hỏi đối tượng managed mới. |
| `Vector3 b = a` | Dữ liệu của struct (`Vector3` có ba `float`) | Bản độc lập; phép gán thông thường không tự gây GC allocation. |
| `LargeStruct b = a` | Các trường của struct lớn về mặt ngữ nghĩa | Có thể tăng lượng dữ liệu cần copy, nhất là trong vòng lặp nóng; trình biên dịch có thể tối ưu một phần. |
| `MyClass b = a` | Một tham chiếu | Không nhân bản đối tượng, không tự cấp phát đối tượng mới. |
| `new MyClass()` | Đối tượng class mới | Thường cấp phát managed memory, về sau có thể tạo áp lực cho GC. |
| `Instantiate(prefab)` | Tạo bản sao các đối tượng Unity theo prefab | Có chi phí phía engine/native và các phần dữ liệu/component liên quan; cần cân nhắc tần suất. |
| Chuyển value type thành `object` | Có thể phải tạo một đối tượng boxing chứa bản sao giá trị | Thường phát sinh managed allocation cần theo dõi khi lặp nhiều lần. |

Với `Vector3`, ba thành phần `float` biểu diễn khoảng **12 byte dữ liệu số học** (3 × 4 byte); đây **không** phải khẳng định mọi tình huống lưu trữ hay truyền tham số đều tiêu tốn đúng 12 byte, vì còn vấn đề căn chỉnh, cách lưu trữ và tối ưu hóa của runtime.

### 8.1. Boxing và unboxing

**Boxing** xảy ra khi một value type phải được chuyển thành dạng đối tượng tham chiếu tương ứng, ví dụ gán `int` vào `object`. **Unboxing** lấy lại giá trị theo đúng kiểu:

```csharp
int score = 42;
object boxed = score;      // Boxing: tạo đối tượng chứa bản sao số 42.
int result = (int)boxed;   // Unboxing: lấy lại giá trị int.

score = 10;
Debug.Log(result); // 42, vì boxed giữ bản sao lúc boxing.
```

Mỗi lần boxing có thể tạo chi phí cấp phát và GC nếu lặp lại ở tần suất cao. Dùng **generic** với kiểu phần tử cụ thể, chẳng hạn `List<int>` hoặc `List<Vector3>`, thường giúp tránh boxing trên các thao tác lưu/lấy giá trị kiểu đó:

```csharp
using System.Collections.Generic;

List<int> scores = new List<int>();
scores.Add(42); // Không cần boxing int thành object để lưu phần tử.
```

Không nên kết luận mọi thao tác generic hoặc mọi chuỗi log đều không cấp phát: các thao tác khác như tạo danh sách, mở rộng capacity, định dạng chuỗi và một số cách gọi API vẫn có thể cấp phát.

### 8.2. Sao chép struct lớn và truyền `in`

Nếu một struct có nhiều trường và phải đi qua một hàm hàng chục nghìn lần mỗi frame, việc truyền theo giá trị **có thể** đáng đo đạc. C# hỗ trợ `in` để nhận tham số theo tham chiếu chỉ đọc ở phía hàm:

```csharp
public struct ProjectileData
{
    public Vector3 Position;
    public Vector3 Velocity;
    public float Damage;
    public float Lifetime;
}

public static float EstimateDistance(in ProjectileData data)
{
    return data.Position.magnitude;
}
```

Đây là **một lựa chọn cần đo hiệu năng**, không phải công thức “thêm `in` sẽ luôn nhanh hơn”. Với struct có thành viên chưa được đánh dấu `readonly`, runtime/trình biên dịch có thể tạo **defensive copy** ở một số lệnh gọi thành viên khi tham số là `in`. Với dữ liệu nhỏ như `Vector3`, truyền giá trị đơn giản thường dễ hiểu và đủ tốt.

### 8.3. Cấp phát và GC trong Unity

Một phép gán `Vector3` đơn thuần thường **không tạo đối tượng managed mới**; chỉ riêng phép gán kiểu tham chiếu cũng vậy. Khi phân tích giật khung hình, hãy phân biệt:

- **CPU cost:** số lần và lượng dữ liệu cần copy, tính toán hoặc truy cập dữ liệu.
- **Managed allocations / GC:** cấp phát managed như `new` đối tượng class, boxing, tạo mảng hoặc chuỗi; các đối tượng còn sống và thời điểm GC ảnh hưởng hiệu năng.
- **Native/engine cost:** thao tác lên GameObject, Component, Asset, `Instantiate`/`Destroy` có thể có chi phí ngoài phạm vi các bản sao C# thuần túy.

Trong **Window > Analysis > Profiler**, dùng **CPU Usage** để xem thời gian thực thi, mức `GC Alloc` (khi có) và **Memory** để hiểu cấp phát/bộ nhớ. Kiểm tra trên **build chạy ở thiết bị mục tiêu** nếu vấn đề liên quan hiệu năng thực tế; kết quả trong Unity Editor có thể khác bản build. Với đoạn mã nghi ngờ, so sánh trước/sau bằng cùng tình huống, số lượng đối tượng và số khung hình đủ đại diện.

## 9. Chọn kiểu theo nhu cầu gameplay

| Tình huống | Gợi ý thiết kế | Lý do |
| --- | --- | --- |
| Tọa độ, vận tốc, góc quay, màu sắc nhỏ | `Vector3`, `Quaternion`, `Color` và các struct tương ứng | Phù hợp biểu diễn giá trị; phép gán tạo bản độc lập, thuận tiện tính toán. |
| Trạng thái dữ liệu nhỏ, cần snapshot độc lập | Một `struct` chỉ chứa trường giá trị hoặc dữ liệu bất biến phù hợp | Giúp tránh vô tình chia sẻ trạng thái; cần xem xét các trường tham chiếu lồng bên trong. |
| Đối tượng có danh tính, được nhiều script cùng truy cập/sửa | `class` hoặc `MonoBehaviour` khi cần tích hợp vòng đời Unity | Các script có thể giữ tham chiếu tới cùng đối tượng/component. |
| Mảng dữ liệu cập nhật liên tục | `T[]`/`List<T>` với kiểu phần tử rõ ràng | Dễ kiểm soát dữ liệu và thường tránh boxing không cần thiết. |
| Nhân bản một enemy prefab | `Instantiate` hoặc cơ chế pooling khi cần thiết | Phép gán `GameObject` không tạo enemy mới; pooling chỉ nên áp dụng khi đo được chi phí tạo/hủy đáng kể. |
| Truyền struct lớn vào đường xử lý nóng | Xem xét `in`/`ref`, `readonly struct` và thiết kế dữ liệu | Có thể giảm copy, nhưng phải đo trên trường hợp cụ thể. |

**Nguyên tắc thiết kế:** chọn kiểu dữ liệu trước hết theo **ý nghĩa của dữ liệu và quyền sở hữu trạng thái**; tối ưu sao chép/cấp phát dựa trên số đo thực tế. Nếu cần các bản snapshot hoàn toàn độc lập, hãy kiểm tra cả những trường tham chiếu nằm bên trong struct hoặc class.

## 10. Bài thực hành: dự đoán và kiểm chứng trong Unity

### Chuẩn bị

Tạo Scene 3D thử nghiệm, thêm một **Empty GameObject** tên `CopyLab`, tạo script C# tên `CopySemanticsLab` và gắn script vào GameObject. Dán đoạn mã sau, lưu và chạy Scene:

```csharp
using UnityEngine;

public class CopySemanticsLab : MonoBehaviour
{
    private sealed class HealthState
    {
        public int Value;
    }

    private void Start()
    {
        // Thí nghiệm A: bản sao value type.
        Vector3 a = new Vector3(1f, 2f, 3f);
        Vector3 b = a;
        b.x += 10f;
        Debug.Log($"A: {a.x}, {b.x}");

        // Thí nghiệm B: hai tham chiếu tới cùng class.
        HealthState player1 = new HealthState { Value = 100 };
        HealthState player2 = player1;
        player2.Value -= 30;
        Debug.Log($"B: {player1.Value}, {player2.Value}");

        // Thí nghiệm C: property trả về Vector3.
        transform.position = Vector3.zero;
        Vector3 temp = transform.position;
        temp.y = 5f;
        Debug.Log($"C-before: {transform.position.y}");

        transform.position = temp;
        Debug.Log($"C-after: {transform.position.y}");

        // Thí nghiệm D: struct chứa tham chiếu.
        Vector3[] points = { Vector3.zero };
        Vector3[] alias = points;
        alias[0] = Vector3.one;
        Debug.Log($"D: {points[0].x}");
    }
}
```

**Yêu cầu:** trước khi xem Console, ghi dự đoán cho bốn thí nghiệm: hai giá trị A, hai giá trị B, giá trị C trước/sau phép gán lại, và giá trị D. Sau đó xem Console, đối chiếu kết quả. Cuối cùng thử **bỏ dòng `transform.position = temp;`**, chạy lại và quan sát GameObject có di chuyển lên Y = 5 hay không. Trả lại mã gốc khi hoàn tất.

### Tự đối chiếu

| Thí nghiệm | Kết quả dự kiến | Giải thích |
| --- | --- | --- |
| A | `1, 11` | `b` giữ bản sao `Vector3`; sửa `b.x` không sửa `a.x`. |
| B | `70, 70` | `player1` và `player2` cùng tham chiếu một đối tượng `HealthState`. |
| C-before | `0` | Sửa `temp` chưa thay đổi `Transform.position`. |
| C-after | `5` | Gán lại `Transform.position` đưa giá trị `temp` lên GameObject. |
| D | `1` | Hai biến `points` và `alias` cùng tham chiếu một mảng. |

**Câu hỏi nâng cao:**

1. Nếu thay `Vector3 b = a` bằng `Transform b = transform`, việc thay đổi `b.position` có ảnh hưởng tới `transform.position` không? **Có**, vì `b` và `transform` cùng là tham chiếu tới component `Transform` của GameObject.
2. Nếu viết `HealthState player2 = new HealthState { Value = player1.Value };` thay cho `player2 = player1;`, thay đổi `player2.Value` có ảnh hưởng `player1.Value` không? **Không**, vì có hai đối tượng khác nhau.
3. Nếu `InventorySnapshot` chứa `int[] ItemIds`, có phải cứ sao chép struct là sao chép cả mảng không? **Không**, vì trường mảng giữ tham chiếu; muốn dữ liệu mảng độc lập cần tạo bản sao mảng.
4. Nếu thấy `GC Alloc` tăng trong vòng lặp, có thể kết luận nguyên nhân là gán `Vector3` không? **Không**. Cần đo những nguồn cấp phát thực tế như boxing, chuỗi, mảng mới hoặc đối tượng class mới.

## 11. Lỗi thường gặp và hướng khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Đã sửa `Vector3` nhưng GameObject không di chuyển | Chỉ sửa bản sao lấy từ `Transform.position` | Gán `transform.position = modifiedPosition`. |
| Lỗi `CS1612` khi viết `transform.position.x = ...` | Sửa trường trực tiếp trên giá trị struct trả về từ property | Dùng biến tạm rồi gán lại property. |
| Sửa biến `b` khiến dữ liệu qua `a` cũng thay đổi | `a` và `b` cùng trỏ tới class/mảng | Tạo đối tượng mới, hoặc thiết kế cơ chế sao chép dữ liệu cần độc lập. |
| Sao chép struct nhưng mảng bên trong vẫn thay đổi chung | Trường của struct là reference type | Sao chép riêng mảng/dữ liệu lồng bên trong nếu cần. |
| Truyền class vào hàm rồi gán `param = new ...` nhưng phía gọi không đổi | Tham chiếu vẫn được truyền theo giá trị mặc định | Trả về đối tượng mới hoặc dùng `ref` khi thực sự cần gán lại biến phía gọi. |
| Bản sao GameObject không xuất hiện sau `other = original` | Chỉ sao chép tham chiếu | Dùng `Instantiate(original)`. |
| Tăng GC khi xử lý dữ liệu ở mỗi frame | Có thể có boxing/cấp phát từ API hoặc tạo object/chuỗi | Dùng Profiler để khoanh vùng; loại bỏ cấp phát không cần thiết đã đo được. |

## Ghi nhớ

**Value type:** gán biến là tạo bản giá trị độc lập; ví dụ `Vector3`, `Quaternion`, `int`. **Reference type:** gán biến là sao chép tham chiếu; ví dụ `GameObject`, `Transform`, `MonoBehaviour`, mảng và `List<T>`. **Truyền tham số mặc định là theo giá trị**, dù giá trị được truyền có thể là một tham chiếu. Sửa `Transform.position` cần **đọc, sửa, gán lại** vì `position` là `Vector3`. Chi phí sao chép struct, cấp phát class, boxing và tạo/hủy đối tượng Unity là các vấn đề **khác nhau**; khi tối ưu hiệu năng, hãy đo bằng Unity Profiler trên thiết bị đích.
