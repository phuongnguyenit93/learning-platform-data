# Phân tách mã runtime, mã Editor và mã kiểm thử

> **Chương:** Kiến trúc mã  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một dự án Unity ban đầu có thể chỉ chứa vài script đặt chung dưới `Assets/Scripts`. Khi trò chơi lớn dần, cùng một thư mục dễ chứa lẫn logic tính điểm, component điều khiển GameObject, cửa sổ tùy chỉnh của Unity Editor và code kiểm thử. Kết quả là code khó tái sử dụng, build sang thiết bị đích có nguy cơ lỗi do tham chiếu `UnityEditor`, còn một thay đổi nhỏ có thể kéo theo biên dịch lại quá nhiều mã.

Bài này xây dựng ranh giới rõ ràng giữa **runtime code** (chạy cùng trò chơi), **Editor code** (chỉ phục vụ công cụ biên tập) và **test code** (kiểm tra hành vi). Bạn sẽ thực hành một tính năng tính điểm có lớp C# độc lập, component `MonoBehaviour`, Inspector tùy chỉnh và hai nhóm kiểm thử **EditMode**/**PlayMode**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt trách nhiệm và thời điểm chạy của mã runtime, mã Editor và mã kiểm thử.
2. Sắp xếp thư mục Unity để mỗi loại mã nằm đúng phạm vi, kể cả khi dùng `Assembly Definition`.
3. Thiết lập các `.asmdef` với **hướng phụ thuộc một chiều**, không để runtime tham chiếu Editor hay test assembly.
4. Tách phép tính nghiệp vụ khỏi `MonoBehaviour` để có thể kiểm thử nhanh mà không phải dựng scene.
5. Viết một script Editor chỉ dùng `UnityEditor`, không lọt vào player build.
6. Viết test **EditMode** bằng NUnit và test **PlayMode** sử dụng `UnityTest` cho component trên GameObject.
7. Biết nên kiểm thử phần nào bằng EditMode, PlayMode và bằng bản build trên thiết bị đích.
8. Nhận diện và khắc phục lỗi namespace, assembly reference, thiếu test package, thứ tự vòng đời và dữ liệu scene/prefab.

## 2. Ba nhóm mã và trách nhiệm

| Nhóm | Chạy ở đâu? | Thường chứa | Ví dụ |
| --- | --- | --- | --- |
| **Runtime** | Trong Editor khi Play và trong bản game được build. | Cơ chế gameplay, quản lý trạng thái, `MonoBehaviour`, logic vật lý, UI runtime, âm thanh, quản lý tài nguyên. | `ScoreRules`, `ScoreCounter`, `PlayerMovement`. |
| **Editor** | Trong tiến trình Unity Editor để hỗ trợ người tạo game. | Custom Inspector, EditorWindow, menu thao tác asset, validation công cụ, import processor, gizmo/editor utilities. | `ScoreCounterEditor`, trình kiểm tra prefab. |
| **Tests** | Trong môi trường Test Runner của Editor hoặc player test build theo chế độ được hỗ trợ. | NUnit assertions, fixture, dữ liệu test, mô phỏng scene nhỏ, kiểm tra hồi quy. | `ScoreRulesTests` và `ScoreCounterPlayModeTests`. |

**Một đoạn code chỉ thuộc runtime khi nó có thể được biên dịch và thực thi trong player** với các dependency phù hợp. Việc script chạy được trong Play Mode của Editor chưa đủ chứng minh nó build được cho Android, iOS hoặc Windows: Editor có các API đặc biệt và môi trường file/asset khác bản game đã phát hành.

Ví dụ phân biệt:

- Tính `3` đồng xu, mỗi đồng `10` điểm → **runtime business logic**.
- Đặt field “Points Per Coin” trong Inspector và hiển thị tổng điểm khi đang Play → phần tính điểm thuộc runtime; phần giao diện Inspector tùy chỉnh thuộc **Editor**.
- Khẳng định `3 × 10 = 30` hoặc kiểm tra component cộng đúng điểm → **test**.
- Người chơi bấm nút, nhặt vật phẩm, vật lý phát hiện va chạm, `AudioSource` phát âm thanh → logic tương tác thuộc **runtime**. Việc chọn prefab/clip để gắn vào Inspector có thể là cấu hình; một công cụ giúp người thiết kế gán hàng loạt là **Editor**.

### 2.1. Nguyên tắc phụ thuộc

Những dependency được phép trong ví dụ:

```mermaid
flowchart TD
    R["GameUnity.Runtime"]
    U["UnityEngine / thư viện C# runtime"]
    E["GameUnity.Editor"]
    UE["UnityEditor"]
    T1["GameUnity.Tests.EditMode"]
    T2["GameUnity.Tests.PlayMode"]
    TF["NUnit + Unity Test Framework"]

    R -->|dùng| U
    E -->|tham chiếu| R
    E -->|dùng| UE
    T1 -->|kiểm tra| R
    T1 -->|dùng| TF
    T2 -->|kiểm tra| R
    T2 -->|dùng| TF
```

Mũi tên chỉ chiều **một assembly cần loại mã khác**, không phải thứ tự các hàm được gọi. **Runtime không được yêu cầu Editor hoặc Tests để hoạt động**. Editor và test assembly là các **consumer** của runtime, nên thay đổi công cụ Inspector không buộc gameplay phải import namespace `UnityEditor`.

Với một tính năng đủ nhỏ, mọi lớp runtime có thể nằm cùng một assembly. Khi dự án lớn, ta có thể tách thêm `GameUnity.Core` (logic C# thuần), `GameUnity.Gameplay`, `GameUnity.UI`, v.v. Tuy nhiên, chỉ tách khi ranh giới và lợi ích rõ; tạo quá nhiều assembly cho vài file cũng làm tăng công quản lý.

## 3. Cấu trúc thư mục đề xuất

Ví dụ một cách tổ chức tệp trong dự án Unity:

```text
Assets/
└── GameUnity/
    ├── Runtime/
    │   ├── GameUnity.Runtime.asmdef
    │   ├── ScoreRules.cs
    │   └── ScoreCounter.cs
    ├── Editor/
    │   ├── GameUnity.Editor.asmdef
    │   └── ScoreCounterEditor.cs
    └── Tests/
        ├── EditMode/
        │   ├── GameUnity.Tests.EditMode.asmdef
        │   └── ScoreRulesTests.cs
        └── PlayMode/
            ├── GameUnity.Tests.PlayMode.asmdef
            └── ScoreCounterPlayModeTests.cs
Assets/
├── Scenes/
│   └── Main.unity
└── Prefabs/
    └── Pickup.prefab
```

Các tên thư mục và assembly ở trên chỉ là **quy ước của bài thực hành**, không phải tên bắt buộc của Unity. Tạo các script và `.asmdef` thông qua Editor hoặc IDE, để Unity có thể nhận diện asset và quản lý file `.meta` của chúng.

Có hai yếu tố độc lập cần hiểu:

- **Thư mục `Editor`**: Unity có quy tắc biên dịch đặc biệt dành cho các script Editor nằm trong thư mục mang tên `Editor` khi không bị một cấu hình assembly khác chi phối. Đây là cách quen thuộc để cô lập công cụ Editor.
- **Assembly Definition (`.asmdef`)**: xác lập ranh giới assembly C# và các reference được phép. Khi đã tạo `.asmdef`, cần **thiết lập rõ platform của assembly Editor**. Đừng chỉ đặt mã trong một folder tên Editor rồi mặc định cấu hình platform của asmdef sẽ tự đúng.

Thư mục `Tests` có tác dụng tổ chức. **Khả năng được Test Runner nhận diện phụ thuộc test assembly**, package và cấu hình phù hợp; đặt một file tên `SomethingTests.cs` vào thư mục bất kỳ không tự khiến nó trở thành test.

## 4. Cấu hình Assembly Definition

### 4.1. Assembly Definition giải quyết vấn đề gì?

Mặc định, nhiều script Unity có thể được biên dịch vào các assembly định trước. `Assembly Definition` cho phép nhóm script vào **assembly có tên riêng** và khai báo reference giữa chúng. Việc này hữu ích để:

- **Giới hạn phụ thuộc:** script runtime không thấy loại chỉ có trong Editor nếu không tham chiếu tới assembly ấy.
- **Cô lập biên dịch:** khi chỉ sửa phần Editor hoặc test, có thể giảm phạm vi code phải biên dịch lại so với một assembly khổng lồ; lợi ích cụ thể còn tùy đồ thị phụ thuộc.
- **Gói hóa tính năng:** dễ nhận biết API/assembly nào được phép dùng từ tính năng khác.
- **Đặt giới hạn platform:** assembly Editor chỉ có mặt trong Unity Editor, tránh tham chiếu `UnityEditor` từ bản build thông thường.
- **Tổ chức kiểm thử:** test assembly tham chiếu runtime được kiểm tra và framework test; không đưa test vào gameplay chính.

Một file `.asmdef` xác định assembly cho các script trong phạm vi folder và folder con của nó, **trừ nơi có assembly definition khác phù hợp**. Vì vậy, nên đặt `GameUnity.Runtime.asmdef` trong `Runtime`; `GameUnity.Editor.asmdef` ở `Editor` và test asmdef riêng tại hai folder test.

### 4.2. Thiết lập bốn assembly

Trong cửa sổ **Project**, có thể chọn **Create → Assembly Definition** ở thư mục tương ứng (tên menu phụ thuộc bản Unity), rồi chọn asset `.asmdef` để chỉnh Inspector.

| Assembly | Nơi đặt | Platform | Assembly Definition References | Yêu cầu khác |
| --- | --- | --- | --- | --- |
| `GameUnity.Runtime` | `Assets/GameUnity/Runtime` | Any Platform hoặc tất cả nền tảng mục tiêu được hỗ trợ | Không tham chiếu Editor/Test | Dùng `UnityEngine` và thư viện runtime phù hợp. |
| `GameUnity.Editor` | `Assets/GameUnity/Editor` | **Editor only** | `GameUnity.Runtime` | Chứa code `using UnityEditor;`. |
| `GameUnity.Tests.EditMode` | `Assets/GameUnity/Tests/EditMode` | **Editor only** | `GameUnity.Runtime` | Đánh dấu là **Test Assembly**/bật test references theo UI Unity. |
| `GameUnity.Tests.PlayMode` | `Assets/GameUnity/Tests/PlayMode` | Theo môi trường chạy PlayMode Test Runner (thường Any Platform nếu cần player tests) | `GameUnity.Runtime` | Đánh dấu là **Test Assembly** và cấu hình platform theo nơi sẽ chạy test. |

**Tên assembly phải khớp với reference bạn cấu hình.** Ví dụ nếu `GameUnity.Tests.EditMode` dùng lớp `ScoreRules` trong `GameUnity.Runtime`, nó phải có **Assembly Definition Reference đến `GameUnity.Runtime`**, dù hai file cùng nằm dưới thư mục `Assets`.

Đối với test assembly, Unity thường có tùy chọn tạo **Test Assembly Folder** hoặc lựa chọn tương tự trong Inspector của `.asmdef`, giúp thêm reference tới framework test cần thiết. Tên tùy chọn và dạng serialization bên trong asset có thể thay đổi theo phiên bản; hãy dùng chức năng trong Editor khi tạo các assembly của bài.

**Chú ý namespace:** tên assembly `GameUnity.Runtime` không tự bắt buộc tên namespace C# cũng phải như vậy. Trong ví dụ, ta **chủ động viết namespace `GameUnity.Runtime`** để code dễ phân loại. Nếu bạn đổi tên namespace, cần cập nhật các câu lệnh `using`; nếu đổi assembly name, cần cập nhật các assembly references.

### 4.3. Phân biệt folder, namespace và assembly

| Khái niệm | Mục đích | Ví dụ |
| --- | --- | --- |
| **Folder** | Tổ chức asset/file trong Project. | `Assets/GameUnity/Runtime`. |
| **Namespace** | Phân loại tên kiểu C# và tránh đụng tên lớp. | `GameUnity.Runtime.ScoreRules`. |
| **Assembly** | Đơn vị biên dịch và ranh giới reference. | `GameUnity.Runtime.dll` khi Unity biên dịch thành assembly tương ứng. |

Đặt file dưới folder `Runtime` chưa tạo ranh giới assembly nếu chưa có `.asmdef`. Cùng namespace nhưng thuộc hai assembly khác nhau cũng không tự cho phép sử dụng kiểu của nhau: assembly gọi phải có reference phù hợp. Ngược lại, một assembly có thể chứa nhiều namespace.

### 4.4. Tránh phụ thuộc vòng

Không cấu hình kiểu:

```text
GameUnity.Runtime → GameUnity.Editor → GameUnity.Runtime
```

Đồ thị tham chiếu assembly có vòng sẽ không biên dịch đúng. Với tính năng chung cần dùng từ cả hai phía, hãy đưa **hợp đồng hoặc logic dùng chung vào runtime/core** rồi để Editor tham chiếu một chiều xuống lớp đó, hoặc tổ chức một abstraction assembly phù hợp. Tuyệt đối không bắt runtime phụ thuộc Editor chỉ để gọi một cửa sổ công cụ hay thao tác asset.

Một lưu ý khác: kiểu `internal` của C# **không tự public cho assembly khác**. Trong bài này, lớp mà test/Editor cần đọc được khai báo `public` để minh họa. Trong dự án thực tế, nếu muốn kiểm thử API nội bộ, cân nhắc thiết kế hợp đồng phù hợp hoặc dùng `InternalsVisibleTo` có kiểm soát, thay vì mở toàn bộ dữ liệu gameplay công khai.

## 5. Runtime code: tách logic thuần khỏi MonoBehaviour

Ví dụ tính điểm được chia làm hai lớp: `ScoreRules` thực hiện phép tính và `ScoreCounter` giữ trạng thái của một GameObject. Cả hai đều là **runtime**, nhưng chỉ lớp thứ hai phụ thuộc `UnityEngine`.

### 5.1. `ScoreRules.cs` — logic C# thuần

Tạo file `Assets/GameUnity/Runtime/ScoreRules.cs`:

```csharp
namespace GameUnity.Runtime
{
    public static class ScoreRules
    {
        // Số xu hoặc điểm mỗi xu không dương thì không cộng điểm.
        public static int PointsFromCoins(int coinCount, int pointsPerCoin)
        {
            if (coinCount <= 0 || pointsPerCoin <= 0)
            {
                return 0;
            }

            // Quyết định rõ: báo lỗi khi nhân số nguyên bị tràn.
            return checked(coinCount * pointsPerCoin);
        }
    }
}
```

Lớp này không biết gì về GameObject, Transform, scene hoặc Inspector. Đầu vào là hai số nguyên, đầu ra là một số nguyên; với cùng đầu vào, hàm cho cùng kết quả. Do đó, ta có thể kiểm tra các trường hợp `(3, 10) → 30`, `(0, 10) → 0` hoặc số lượng âm mà không cần chạy vòng đời Unity.

`checked` là một quyết định minh bạch khi số nguyên tràn phạm vi: C# sẽ ném `OverflowException` trong trường hợp phép nhân bị overflow. Trong sản phẩm thật, bạn có thể thay chiến lược bằng `long`, giới hạn tối đa hoặc quy tắc nghiệp vụ riêng. Test có thể bảo vệ quyết định đó.

### 5.2. `ScoreCounter.cs` — adapter với Unity

Tạo file `Assets/GameUnity/Runtime/ScoreCounter.cs`:

```csharp
using UnityEngine;

namespace GameUnity.Runtime
{
    public class ScoreCounter : MonoBehaviour
    {
        [SerializeField, Min(1)]
        private int pointsPerCoin = 10;

        public int CurrentScore { get; private set; }

        public void CollectCoins(int count)
        {
            int awardedPoints =
                ScoreRules.PointsFromCoins(count, pointsPerCoin);

            CurrentScore = checked(CurrentScore + awardedPoints);
        }

        public void ResetScore()
        {
            CurrentScore = 0;
        }
    }
}
```

Script được gắn lên một GameObject để hệ thống nhặt xu, UI hoặc gameplay gọi `CollectCoins`. Component chỉ làm nhiệm vụ **giữ trạng thái và nối dữ liệu Unity với logic thuần**; quy tắc nhân điểm đặt trong `ScoreRules`.

**Phân biệt cấu hình và trạng thái:**

- `pointsPerCoin` là giá trị **serialized** có thể chỉnh trên prefab/scene instance.
- `CurrentScore` là **property runtime** trong ví dụ, không phải một field `[SerializeField]` trực tiếp để người thiết kế sửa. Nó được khởi tạo về 0 khi instance C# mới được tạo.
- `ResetScore()` phục vụ việc bắt đầu một lượt chơi mới hoặc reset object khi tái sử dụng.

Nếu game dùng **object pooling**, một instance `ScoreCounter` có thể được dùng lại mà không qua quá trình tạo object mới. Khi đó, spawner/pool phải gọi `ResetScore` ở thời điểm phù hợp; không nên giả định `Awake` hoặc field initializer tự chạy lại sau mỗi lần bật object.

### 5.3. Vì sao không đặt hết vào MonoBehaviour?

Một component có thể vừa đọc input, vừa tính điểm, vừa thao tác UI, vừa truy cập AssetDatabase để tạo bảng dữ liệu Editor. Cách trộn này làm hành vi khó kiểm thử, tăng số dependency và khiến người sửa UI dễ ảnh hưởng tính điểm.

Phân tách theo **trách nhiệm** giúp:

- Thử tính toán `ScoreRules` nhanh bằng NUnit mà không tạo GameObject.
- Đổi cách nhận input/va chạm mà không sửa thuật toán tính điểm.
- Thay UI HUD mà không yêu cầu thuật toán biết `TextMeshPro` hoặc Canvas.
- Viết công cụ Editor để xem cấu hình mà không đưa `UnityEditor` vào runtime.
- Theo dõi lỗi dễ hơn: sai số điểm nằm ở quy tắc, sai thời điểm nhận xu nằm ở adapter/input/scene.

Không nhất thiết mọi phép cộng hai số phải có một class riêng. Trong ví dụ, việc tách `ScoreRules` có giá trị vì đây là **quy tắc có thể thay đổi và cần kiểm thử độc lập**.

## 6. Editor code: công cụ chỉ chạy trong Unity Editor

### 6.1. Vì sao `UnityEditor` không thuộc runtime?

Namespace `UnityEditor` cung cấp API cho **công cụ biên tập** như `Editor`, `EditorWindow`, `EditorGUILayout`, `AssetDatabase`, `PrefabUtility` và các thao tác Inspector/Project. Các API này không thuộc runtime của bản game build thông thường.

Ví dụ một runtime script có:

```csharp
using UnityEditor; // Không đặt ở runtime code cho player build.

public class BadRuntimeDependency : MonoBehaviour
{
    // ...
}
```

Ngoài vấn đề thiếu `using UnityEngine;` trong snippet cố ý minh họa lỗi, bản build player có thể không biên dịch vì `UnityEditor` không có sẵn trong target. Việc script trùng tên namespace hoặc lệnh điều kiện biên dịch bị thiếu còn có thể làm lỗi khó truy vết.

Với một đoạn nhỏ phục vụ debug Editor nằm trong runtime, có thể dùng `#if UNITY_EDITOR` trong trường hợp được cân nhắc kỹ; tuy nhiên, **công cụ Editor thực thụ nên nằm trong assembly Editor riêng** để dependency rõ ràng, tránh tăng code có điều kiện trong gameplay.

### 6.2. Custom Inspector mẫu

Tạo file `Assets/GameUnity/Editor/ScoreCounterEditor.cs`:

```csharp
using GameUnity.Runtime;
using UnityEditor;
using UnityEngine;

namespace GameUnity.EditorTools
{
    [CustomEditor(typeof(ScoreCounter))]
    public sealed class ScoreCounterEditor : Editor
    {
        public override void OnInspectorGUI()
        {
            // Hiển thị các field serialized như pointsPerCoin.
            DrawDefaultInspector();

            if (Application.isPlaying)
            {
                ScoreCounter counter = (ScoreCounter)target;
                EditorGUILayout.LabelField(
                    "Điểm runtime",
                    counter.CurrentScore.ToString()
                );
            }
            else
            {
                EditorGUILayout.HelpBox(
                    "Điểm hiện tại được tạo và thay đổi khi chạy game.",
                    MessageType.Info
                );
            }
        }
    }
}
```

Editor script biết kiểu `ScoreCounter` nhờ **assembly reference tới `GameUnity.Runtime`**, và biết `Editor`/`EditorGUILayout` nhờ `UnityEditor`. Nó không chứa quy tắc nhân điểm và không được dùng như nguồn lưu điểm.

Các thao tác trong code có mục đích rõ:

- `[CustomEditor(typeof(ScoreCounter))]` chọn loại component được hiển thị bằng custom Inspector.
- `DrawDefaultInspector()` giữ nguyên các field serialized được Unity hỗ trợ.
- `Application.isPlaying` chỉ hiển thị tổng điểm trong Play Mode; trước khi Play, thông báo nhắc đây là dữ liệu runtime.
- `EditorGUILayout.LabelField` chỉ **đọc** và hiển thị dữ liệu. Nó không biến `CurrentScore` thành một field serialized.

Nếu viết công cụ cho người thiết kế **chỉnh dữ liệu serialized**, cần sử dụng `SerializedObject`/`SerializedProperty` và cơ chế Undo/prefab override phù hợp. Sửa trực tiếp field của đối tượng bằng một custom Inspector rồi bỏ qua Undo hoặc đánh dấu thay đổi asset có thể tạo lỗi khó nhận thấy.

### 6.3. Những thứ khác nên đặt trong Editor assembly

- `EditorWindow` nhập/bổ sung asset từ một bảng dữ liệu.
- Công cụ kiểm tra scene xem prefab nào thiếu `Rigidbody`/`AudioSource`.
- Menu tạo cấu trúc thư mục chuẩn hoặc chuyển đổi asset.
- Asset importer/editor workflow có dùng `AssetDatabase`.
- Công cụ vẽ Inspector cho data `ScriptableObject`, kiểm tra reference trên prefab.

**Đừng chuyển logic gameplay vào Editor assembly** chỉ vì nó được kích hoạt qua nút trong Inspector. Editor nên gọi API runtime đã công khai có kiểm soát hoặc thao tác dữ liệu asset qua Unity Editor API; thuật toán cần chạy trên thiết bị đích vẫn phải thuộc runtime.

## 7. Tests: EditMode và PlayMode kiểm tra những gì?

Unity có hệ sinh thái **Unity Test Framework** dựa trên NUnit và tích hợp Test Runner. Tùy phiên bản Unity, package/tên menu hoặc các tùy chọn chạy test có thể khác; cần đảm bảo project đã cài thành phần Test Framework phù hợp trước khi tạo và chạy test.

### 7.1. So sánh hai chế độ

| Tiêu chí | **EditMode tests** | **PlayMode tests** |
| --- | --- | --- |
| Môi trường | Chạy trong Editor khi không cần vào chế độ Play thông thường cho mỗi test. | Chạy trong Play Mode hoặc player test build theo cấu hình hỗ trợ. |
| Phù hợp | Hàm tính toán thuần, validation dữ liệu, quy tắc xử lý, một số thao tác Editor/asset có chủ đích. | `MonoBehaviour`, vòng đời GameObject, coroutine, scene, vật lý, input mô phỏng và tích hợp gameplay. |
| Cấu trúc thường gặp | `[Test]`, `[TestCase]` và NUnit `Assert`. | `[Test]` hoặc `[UnityTest]` với `IEnumerator` và yield khi cần qua frame. |
| Tốc độ/chi phí | Thường nhanh khi chỉ kiểm tra logic thuần. | Thường cần thêm thiết lập và thời gian chạy frame/physics. |
| Rủi ro thiết kế | Test quá gắn vào Editor/asset state, không còn kiểm tra logic độc lập. | Test phụ thuộc FPS, chờ thời gian thực, scene ngầm hoặc dữ liệu cũ. |

**Không nên chọn PlayMode cho mọi phép tính**, cũng không thể coi một EditMode unit test là đủ chứng minh toàn bộ gameplay tương tác với Rigidbody, prefab, animation hay UI chạy đúng.

### 7.2. Cấu hình test assembly

Khi tạo các assembly test:

1. Xác nhận **Test Framework** đã hiện diện trong Package Manager ở phiên bản được dự án hỗ trợ.
2. Trong `Assets/GameUnity/Tests/EditMode`, tạo `GameUnity.Tests.EditMode.asmdef` có cấu hình **Test Assembly**, platform **Editor**, reference tới `GameUnity.Runtime`.
3. Trong `Assets/GameUnity/Tests/PlayMode`, tạo `GameUnity.Tests.PlayMode.asmdef` có cấu hình **Test Assembly**, reference tới `GameUnity.Runtime` và platform tương thích chế độ test bạn muốn chạy.
4. Mở **Test Runner** qua menu **Window** tương ứng phiên bản Editor, kiểm tra hai nhóm **EditMode/PlayMode** và danh sách fixture.
5. Nếu test không xuất hiện, kiểm tra cấu hình asmdef/test references, package, lỗi Console, namespace, tên assembly và dấu hiệu script đã được compile.

Các test assembly thường nhận reference tới NUnit/Unity Test Framework qua cơ chế cấu hình **Test Assemblies** của Unity. Không nên tự thêm assembly framework bằng đường dẫn DLL tùy ý khi chưa biết chính xác phiên bản package đang dùng.

## 8. Viết EditMode test cho logic thuần

Tạo file `Assets/GameUnity/Tests/EditMode/ScoreRulesTests.cs`:

```csharp
using GameUnity.Runtime;
using NUnit.Framework;

namespace GameUnity.Tests.EditMode
{
    public class ScoreRulesTests
    {
        [TestCase(3, 10, 30)]
        [TestCase(1, 25, 25)]
        [TestCase(0, 10, 0)]
        [TestCase(-2, 10, 0)]
        [TestCase(3, 0, 0)]
        public void PointsFromCoins_ReturnsExpectedValue(
            int coins,
            int pointsEach,
            int expected)
        {
            int actual = ScoreRules.PointsFromCoins(
                coins,
                pointsEach
            );

            Assert.AreEqual(expected, actual);
        }

        [Test]
        public void PointsFromCoins_ThrowsWhenIntOverflows()
        {
            Assert.Throws<System.OverflowException>(() =>
                ScoreRules.PointsFromCoins(int.MaxValue, 2));
        }
    }
}
```

Đây là **unit test**: kiểm tra trực tiếp đầu vào/đầu ra của `ScoreRules`, không cần GameObject hay scene. Test dùng `[TestCase]` để gom các trường hợp đầu vào vào cùng một phương thức kiểm thử.

Những điều được kiểm tra:

- Số xu dương × điểm mỗi xu dương → điểm tương ứng.
- Số xu không dương hoặc điểm mỗi xu không dương → 0 theo quy tắc ví dụ.
- Tràn số nguyên trong nhánh dương → `OverflowException` do dùng `checked`.

Nếu sau này game quyết định số lượng âm là **dữ liệu lỗi cần ném exception**, cần đổi cả **hợp đồng nghiệp vụ** và test, chứ không giữ test cũ rồi sửa code vô nghĩa chỉ để cho test xanh.

### 8.1. Chạy và hiểu kết quả

Mở Test Runner, chọn **EditMode**, chạy `ScoreRulesTests`. Khi môi trường Unity đã cấu hình đúng và code biên dịch, các test có thể chạy mà không dựng scene mẫu. Dấu xanh biểu thị kết quả đạt trong lần chạy đó; khi test fail, đọc **assertion message** và stack trace để phân biệt sai logic với sai setup assembly.

Không cần thêm `Debug.Log` vào mỗi nhánh chỉ để kiểm tra phép toán. Một assertion với expected/actual rõ nghĩa thường tốt hơn khi test thất bại.

## 9. Viết PlayMode test cho MonoBehaviour

Tạo file `Assets/GameUnity/Tests/PlayMode/ScoreCounterPlayModeTests.cs`:

```csharp
using System.Collections;
using GameUnity.Runtime;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

namespace GameUnity.Tests.PlayMode
{
    public class ScoreCounterPlayModeTests
    {
        [UnityTest]
        public IEnumerator CollectCoins_UpdatesComponentState()
        {
            GameObject host = new GameObject("TestScoreCounter");

            try
            {
                ScoreCounter counter =
                    host.AddComponent<ScoreCounter>();

                counter.CollectCoins(3);

                Assert.AreEqual(30, counter.CurrentScore);

                counter.ResetScore();

                Assert.AreEqual(0, counter.CurrentScore);
            }
            finally
            {
                // Destroy được Unity xử lý theo vòng đời runtime.
                Object.Destroy(host);
            }

            // Cho Unity một frame để xử lý việc hủy object.
            yield return null;
        }
    }
}
```

Test tạo **một GameObject độc lập ngay trong test**, gắn `ScoreCounter`, thử cộng 3 xu (với cấu hình mặc định 10 điểm/xu) rồi gọi `ResetScore`. Không cần người học thiết lập scene cụ thể trước.

Một số lưu ý:

- `[UnityTest]` hỗ trợ test trả về `IEnumerator` và `yield return` để đi qua frame/chu kỳ phù hợp. Nó hữu ích khi cần đợi `Start`, thao tác coroutine, physics hoặc kết quả hiển thị.
- `Object.Destroy` trong PlayMode lên lịch hủy object theo vòng đời Unity; `yield return null` cho hệ thống cơ hội xử lý thay đổi.
- `try/finally` giúp lệnh dọn dẹp được gọi kể cả khi assertion ném exception. Nếu một test tạo nhiều object, nên dùng fixture cleanup chung hoặc cơ chế hủy đối tượng rõ ràng.
- `ScoreCounter` hiện không đợi `Start` để khởi tạo field nên test gọi `CollectCoins` ngay sau `AddComponent`. Với component khác cần chờ một frame hoặc bước vật lý, thiết kế test theo vòng đời thực sự của component đó.
- Test gắn với **giá trị mặc định serialized** của component `pointsPerCoin = 10`. Nếu có thay đổi quy tắc mặc định, cần cập nhật test hoặc cung cấp cấu hình tường minh để test không phụ thuộc ngầm.

**Quan trọng:** test này xác minh component và logic cộng điểm. Nó **chưa kiểm tra sự kiện nhặt xu bằng Collider, âm thanh, animation hoặc UI**. Những phần đó cần integration test hoặc kiểm tra thực tế riêng, tùy phạm vi tính năng.

### 9.1. Với test vật lý, đừng dùng thời gian tùy ý

Nếu test sự kiện `OnCollisionEnter` hoặc `Rigidbody`, bạn có thể phải đợi bước vật lý bằng `WaitForFixedUpdate` trong `UnityTest`. Khi đó:

- Tạo collider, rigidbody và vị trí có ý nghĩa ngay trong test.
- Tính rõ số bước hoặc điều kiện dừng; không mặc định một frame là một bước vật lý.
- Có giới hạn thời gian/số lượt chờ để test không treo khi sự kiện không xuất hiện.
- Dọn dẹp các object tạo trong test, kể cả khi assertion fail.
- Tránh dựa vào FPS máy chạy hoặc một scene đang mở sẵn trong Editor.

Khi kiểm tra tính đúng trên thiết bị đích, PlayMode test trong Editor chỉ là một phần bằng chứng: tính năng vật lý, rendering, input hay audio vẫn cần được chạy trên bản build và cấu hình mục tiêu khi phù hợp.

## 10. Thực hành từng bước: từ mã trộn lẫn đến các assembly tách biệt

### 10.1. Đề bài

Bạn được giao chức năng **tính điểm thu thập đồng xu** trong game Unity:

- Mỗi xu trị giá mặc định **10 điểm**.
- Nhặt **3 xu** phải tăng **30 điểm**.
- Số xu không dương **không cộng điểm**.
- Người thiết kế có thể thay `Points Per Coin` trên component trong Inspector.
- Trong Editor, khi Play, Inspector hiển thị **Điểm runtime** để tiện kiểm tra.
- Có test cho quy tắc nhân điểm và test cho component trong Play Mode.
- Các script Editor và test không trở thành dependency của runtime khi phát hành game.

Hãy tạo đúng các folder, script và assembly theo cấu trúc ở phần 3, không dùng `UnityEditor` trong bất kỳ file Runtime nào.

### 10.2. Tạo code và lắp ráp

1. Tạo `Assets/GameUnity/Runtime`, `Editor`, `Tests/EditMode` và `Tests/PlayMode`.
2. Tạo từng `.asmdef`; chọn tên assembly và cấu hình reference/platform đúng bảng ở mục 4.
3. Tạo `ScoreRules.cs` và `ScoreCounter.cs` trong Runtime, dùng code ở mục 5.
4. Tạo `ScoreCounterEditor.cs` trong Editor, dùng code ở mục 6.
5. Tạo `ScoreRulesTests.cs` trong Tests/EditMode và `ScoreCounterPlayModeTests.cs` trong Tests/PlayMode.
6. Mở **Console**; giải quyết mọi lỗi compile trước khi thử Play hoặc Test Runner.
7. Đảm bảo Editor assembly chỉ build cho Editor; đảm bảo hai test assembly được đánh dấu test và có reference tới Runtime.

### 10.3. Kiểm tra thủ công trong scene

1. Tạo scene mới, lưu thành `Assets/Scenes/ScoreDemo.unity`.
2. Trong Hierarchy, tạo Empty GameObject tên `ScoreSystem`.
3. Gắn component `ScoreCounter`. Nếu tùy chỉnh Inspector đúng, khi chưa Play bạn thấy field `Points Per Coin` cùng thông báo dữ liệu runtime.
4. Đặt `Points Per Coin = 10` và lưu scene.
5. Nhấn **Play**. Mở Inspector trên `ScoreSystem` để thấy mục `Điểm runtime` hiện 0.
6. Để gọi thử `CollectCoins` bằng thao tác gameplay, có thể dùng một nút UI/callback hoặc một script runtime nhỏ đã được liên kết rõ. Nếu chưa tạo đầu vào, phần này **chưa tự phát sinh xu**, nên bạn chỉ cần dùng test PlayMode ở mục 9 để xác minh hành vi cộng điểm.
7. Dừng Play. Các giá trị runtime không tự được lưu như trạng thái vĩnh viễn của scene.

**Không kỳ vọng component tự tăng điểm chỉ nhờ gắn lên GameObject.** Ví dụ đã tách trách nhiệm: một hệ thống khác phải gọi `CollectCoins` khi có sự kiện nhặt xu. Đây là cách giữ logic tính điểm độc lập với cơ chế va chạm/input.

### 10.4. Chạy test và kiểm tra build

1. Trong Test Runner → **EditMode**, chạy `ScoreRulesTests`, xác minh các trường hợp theo bảng dữ liệu.
2. Trong Test Runner → **PlayMode**, chạy `ScoreCounterPlayModeTests`, xem assertion và Console.
3. Kiểm tra các `.asmdef` vẫn đúng sau khi chạy, không vô tình thêm reference từ Runtime tới Editor hay Tests.
4. Chọn một **player build** đơn giản phù hợp với hệ điều hành và module đã cài, rồi thử build. Nếu dùng script `UnityEditor` trực tiếp trong runtime, build sẽ là nơi phát lộ ranh giới sai trong nhiều trường hợp.
5. Với một dự án cần phát hành trên Android/iOS/Web, tiếp tục kiểm tra build ở **đúng nền tảng đích**; không coi thành công trong Editor là bảo đảm tuyệt đối.
6. Chỉ khi có bộ test và bản build phù hợp đều chạy được mới có cơ sở cho kết luận tích hợp đã đạt trong môi trường kiểm tra đó.

### 10.5. Tình huống thay đổi yêu cầu

Giả sử thiết kế muốn **một loại xu đặc biệt có giá trị gấp đôi**. Trước khi sửa mã, hãy cân nhắc:

- Đặt hệ số nhân và quy tắc tính thưởng trong lớp runtime thuần.
- Để component hoặc sự kiện gameplay truyền số xu/loại xu khi nhặt.
- Thêm các `[TestCase]` kiểm tra kết quả mới, kể cả input lỗi.
- Nếu Inspector cần field mới, để nó là field cấu hình trong runtime, Editor chỉ **hiển thị/kiểm tra** giá trị.
- Không chuyển thuật toán nhân hệ số vào `ScoreCounterEditor` vì build của người chơi không chạy script Editor.

## 11. Lỗi thường gặp khi phân tách mã

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/xử lý |
| --- | --- | --- |
| Build player báo không tìm thấy `UnityEditor` | Script runtime có `using UnityEditor` hoặc assembly chứa mã Editor được đưa vào nền tảng player. | Chuyển mã Editor vào `Editor`/Editor-only asmdef; bỏ dependency ngược từ Runtime. |
| `ScoreCounterEditor` không thấy kiểu `ScoreCounter` | Editor asmdef thiếu reference tới Runtime hoặc namespace chưa `using` đúng. | Thêm Assembly Definition Reference tới `GameUnity.Runtime`, kiểm tra namespace/kiểu `public`. |
| EditMode/PlayMode test không xuất hiện | Test Framework hoặc cấu hình test asmdef chưa đúng; có compile error. | Kiểm tra Package Manager, test assembly option, platforms, references và Console. |
| Test báo không tìm thấy `NUnit.Framework` | Assembly chưa được cấu hình là Test Assembly hoặc thiếu reference/test package phù hợp. | Tạo/cấu hình test assembly qua Unity và cài package đúng phiên bản. |
| Runtime tham chiếu Editor tạo lỗi vòng dependency | Hai asmdef cùng tham chiếu lẫn nhau. | Chỉnh chiều thành Editor → Runtime; chuyển hợp đồng dùng chung về runtime/core. |
| File trong folder `Editor` vẫn có lỗi khi build | Có asmdef bao phủ folder nhưng không giới hạn platform Editor, hoặc reference lẫn sai. | Kiểm tra assembly chứa file và phần **Include Platforms** của asmdef. |
| Sau khi đổi tên assembly, test không compile | Reference cũ trỏ tới tên/asset không còn phù hợp. | Cập nhật Assembly Definition References; giữ file `.meta` khi di chuyển/đổi tên asset. |
| Test chạy được riêng lẻ nhưng fail khi chạy toàn bộ | Dữ liệu static, scene, object hoặc asset không được dọn; test có thứ tự ngầm. | Cô lập fixture, reset state và cleanup; không phụ thuộc thứ tự chạy. |
| PlayMode test hay fail trên máy chậm | Dựa vào số frame/timing thực không ổn định hoặc chờ sự kiện mà không đặt timeout. | Dùng điều kiện và thời gian mô phỏng có kiểm soát; chờ đúng vòng đời cần thiết. |
| Test đúng nhưng gameplay vẫn sai | Unit test không bao phủ input/va chạm/scene/prefab/UI hoặc cấu hình thiết bị đích. | Bổ sung integration test và kiểm tra bản build theo phạm vi chức năng. |
| Chỉnh `CurrentScore` từ Inspector không lưu | Đây là property runtime, không phải serialized field. | Chỉnh `pointsPerCoin` nếu muốn thay cấu hình; dùng save game riêng nếu cần lưu điểm khi thoát. |
| Cấu hình Prefab bị đổi khi sửa asset dùng chung | Editor tool/Inspector thao tác trực tiếp trên shared asset mà không kiểm soát. | Sử dụng Undo, serialized properties, kiểm tra phạm vi prefab override và review thay đổi trong version control. |

### 11.1. Dấu hiệu kiến trúc đang bị trộn

Nếu phát hiện một trong những biểu hiện sau, nên kiểm tra lại trách nhiệm từng phần:

- Script gameplay chứa `using UnityEditor;` để dùng `AssetDatabase` khi người chơi nhặt vật phẩm.
- Một class logic tính thưởng phải có GameObject trong scene mới chạy được, dù phép tính chỉ cần số nguyên.
- UI runtime tạo hoặc sửa prefab asset trực tiếp thông qua Editor API.
- Test chứa giá trị cấu hình cứng của scene hiện đang mở hoặc chọn object bằng tên Hierarchy.
- Runtime assembly reference thẳng tới assembly `Tests` hoặc `Editor` để gọi một helper.
- Mỗi lần sửa cửa sổ Editor lại phải rebuild một phần gameplay quá lớn do các assembly phụ thuộc không được tách hợp lý.

Không cần biến dự án thành nhiều lớp abstraction phức tạp ngay lập tức. Hãy tách theo **nhu cầu biên dịch, vòng đời và trách nhiệm thực tế**, với một quy tắc dễ nhớ: **runtime chạy độc lập; Editor hỗ trợ tạo/chỉnh; tests xác minh kết quả**.

## 12. Kiểm thử trong quy trình phát triển và phát hành

### 12.1. Kết hợp ba mức xác minh

| Mức | Ví dụ trong GAME_UNITY | Điều kiểm tra được |
| --- | --- | --- |
| **Unit/EditMode** | `ScoreRules.PointsFromCoins`, validation cấu hình item, tính toán cooldown | Quy tắc C# nhanh, rõ đầu vào/đầu ra. |
| **PlayMode/integration** | `ScoreCounter` trên GameObject, prefab spawn, logic va chạm, coroutine | Tương tác với `MonoBehaviour`, vòng đời scene và một số API Unity. |
| **Player build/thiết bị đích** | Nhặt xu trên Android, UI cập nhật điểm, âm thanh, FPS/bộ nhớ | Tính đúng và hiệu năng trong môi trường người chơi thực sự sử dụng. |

Hai mức đầu hỗ trợ phát hiện lỗi sớm, nhưng không thể thay thế việc chạy trên thiết bị mục tiêu. Một API hoặc package có thể hoạt động khác nhau giữa Editor và bản build; shader, âm thanh, tài nguyên, input và vật lý cũng có khác biệt theo platform và cấu hình dự án.

### 12.2. Tự động hóa kiểm thử

Khi đã có test assembly được Test Runner nhận diện, đội có thể đưa bước test vào CI bằng **chế độ dòng lệnh của Unity** (ví dụ `-batchmode`, `-runTests`, `-testPlatform`, `-testResults`, `-projectPath` theo phiên bản được hỗ trợ), lấy báo cáo kết quả và đánh dấu pipeline lỗi khi test fail.

Một luồng CI phổ biến:

```mermaid
flowchart LR
    A["Nhận code và asset"] --> B["Mở Unity đúng Editor version"]
    B --> C["Import/biên dịch assembly"]
    C --> D["Chạy EditMode tests"]
    D --> E["Chạy PlayMode tests phù hợp"]
    E --> F["Build target"]
    F --> G["Smoke test / đo thiết bị đích"]
```

Thứ tự và cách chạy thực tế có thể thay đổi theo dự án, thời lượng test và khả năng runner. Khi chạy CI, hãy lưu **test report, log và thông tin phiên bản Editor** để có thể tái hiện lỗi. Không đặt các test cần tương tác chuột/bàn phím thủ công vào một pipeline không có điều kiện mô phỏng thích hợp.

### 12.3. Đảm bảo source control giữ được ranh giới

Khi đưa dự án lên Git:

- Commit script C#, file `.asmdef` và file `.meta` tương ứng.
- Commit scene, prefab, `Packages` và `ProjectSettings` cần thiết cho người khác mở lại.
- Thông thường bỏ qua cache như `Library`, `Temp`, `Logs` và output build không cần đưa vào repo.
- Thống nhất tên assembly/namespace; khi đổi chúng, kiểm tra toàn bộ reference bị ảnh hưởng.
- Đưa test của tính năng vào cùng pull request với thay đổi runtime có liên quan, để reviewer hiểu **hành vi và cách xác minh**.

Prefab/scene lưu reference tới script và asset theo cơ chế serialization của Unity. Việc di chuyển, đổi tên hoặc tạo lại file từ bên ngoài Editor mà làm mất `.meta` có thể khiến reference thành Missing, dù code C# nhìn qua không sai.

## 13. Bài tập vận dụng

### Bài 1 — Phân loại file

Nhóm có các script:

- A. `PlayerJump.cs`, gọi `Rigidbody.AddForce` để nhảy.
- B. `PrefabAuditWindow.cs`, dùng `EditorWindow` và `AssetDatabase` quét prefab thiếu Collider.
- C. `DamageFormula.cs`, tính sát thương từ chỉ số tấn công và phòng thủ.
- D. `DamageFormulaTests.cs`, chứa `[TestCase]` kiểm tra kết quả tính toán.
- E. `JumpIntegrationTests.cs`, tạo GameObject/Rigidbody rồi chờ bước vật lý để kiểm tra hành vi.

Hãy phân loại Runtime/Editor/EditMode Test/PlayMode Test và vẽ chiều dependency đúng.

### Bài 2 — Đọc một đồ thị sai

Giả sử dự án đang có:

```text
Gameplay.Runtime  →  LevelTools.Editor
LevelTools.Editor →  Gameplay.Runtime
Gameplay.Tests  →  Gameplay.Runtime
```

Hỏi: quan hệ nào cần sửa, vì sao xảy ra lỗi biên dịch/vòng dependency và nên đặt hợp đồng dùng chung ở đâu?

### Bài 3 — Xử lý yêu cầu mới

Điểm mỗi xu mặc định đổi từ 10 thành 15 cho một level, nhưng level khác vẫn giữ 10. Bạn chọn cách nào để biểu diễn giá trị này mà không sửa `ScoreRules` chỉ vì một level khác? Viết thêm hai trường hợp kiểm thử cho các kết quả `3 × 15` và `3 × 10`.

### Bài 4 — Kiểm tra ranh giới

Một lập trình viên muốn đưa `AssetDatabase.LoadAssetAtPath` vào `ScoreCounter.Start` để load bảng cấu hình từ đường dẫn Project. Hãy giải thích vì sao cách này không phù hợp cho player build, rồi đề xuất cách cung cấp reference asset ở runtime.

### Bài 5 — Test độc lập

Một PlayMode test chỉ hoạt động khi mở đúng scene `Level01` và có GameObject tên `Player`. Hãy đề xuất cách viết lại test để giảm phụ thuộc scene/tên Hierarchy và đảm bảo dọn dẹp object sau test.

### Gợi ý tự đối chiếu

**Bài 1:** A/C thuộc Runtime; B thuộc Editor; D là EditMode Test; E là PlayMode Test. Editor → Runtime khi cần kiểm tra component, Test → Runtime; Runtime không phụ thuộc Editor/Test.

**Bài 2:** Phải bỏ chiều `Gameplay.Runtime → LevelTools.Editor`. Thuật toán/hợp đồng dùng chung nên sống ở Runtime/Core, rồi Editor tham chiếu nó. Hai assembly tham chiếu vòng không phải một đồ thị hợp lệ.

**Bài 3:** Giữ quy tắc `ScoreRules.PointsFromCoins(count, pointsPerCoin)`. Dùng cấu hình field `pointsPerCoin` trên scene instance hoặc một config asset phù hợp từng level. EditMode test `(3,15) → 45` và `(3,10) → 30`; PlayMode test có thể kiểm tra giá trị của từng instance được cấu hình khác nhau.

**Bài 4:** `AssetDatabase` thuộc `UnityEditor`, không dùng được như API runtime trên player. Dùng reference tới `ScriptableObject`/Prefab asset được serialize, hoặc tải qua cơ chế runtime phù hợp như Resources/Addressables khi dự án đã lựa chọn chúng, thay vì gọi Editor API lúc chơi.

**Bài 5:** Test tự tạo GameObject, gắn component cần thiết, cấu hình dependency qua reference trực tiếp và assert kết quả, rồi hủy các object trong cleanup; không tìm `"Player"` qua Hierarchy ngầm. Nếu test buộc cần scene, hãy nạp scene kiểm thử riêng, xác định rõ fixture và dọn trạng thái sau khi kết thúc.

## 14. Checklist hoàn thành

- [ ] Mã runtime chạy được trong Editor Play Mode và không chứa reference bắt buộc tới `UnityEditor` hoặc test assembly.
- [ ] Script Editor nằm trong folder/assembly **Editor-only**, dùng `UnityEditor` cho công cụ biên tập thay vì logic gameplay.
- [ ] Assembly Definition có **đúng tên, platform và chiều reference**; không có chu kỳ.
- [ ] Đã tạo `ScoreRules` (logic thuần) và `ScoreCounter` (MonoBehaviour giữ trạng thái) trong Runtime.
- [ ] Đã tạo custom Inspector `ScoreCounterEditor` trong Editor và thử xem component trong Inspector.
- [ ] Có EditMode test kiểm tra các ca tính điểm và overflow theo quy tắc.
- [ ] Có PlayMode test tạo GameObject riêng, gọi phương thức component, assert và cleanup.
- [ ] Test Runner nhận diện các test assembly và kết quả chạy được xem trong Console/ báo cáo test.
- [ ] Có bước xác minh bản build trên platform đích; không đánh đồng test Editor với kiểm tra hiệu năng thiết bị thật.
- [ ] Đã phân biệt config serialize, trạng thái runtime, asset prefab/scene và dữ liệu save game.
- [ ] Khi chuyển thư mục hoặc đổi assembly, các file `.asmdef`, `.meta` và assembly references vẫn được bảo toàn.
- [ ] Biết bổ sung test theo trách nhiệm của thay đổi thay vì đưa mọi kiểm tra vào một fixture lớn.

**Kết quả mong đợi:** bạn tổ chức được một tính năng Unity có biên giới rõ giữa **mã runtime**, **công cụ Editor** và **kiểm thử**. Logic gameplay có thể chạy trên thiết bị đích mà không cần UnityEditor; công cụ Inspector phát triển độc lập; unit test và PlayMode test cung cấp bằng chứng về các hành vi đã kiểm tra. Cách tổ chức này giúp bảo trì scene, prefab, gameplay C#, vật lý, UI, âm thanh và tài nguyên hiệu quả hơn khi GAME_UNITY mở rộng.
