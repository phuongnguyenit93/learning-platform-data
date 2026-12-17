# Viết Edit Mode test cho logic và công cụ

> **Chương:** Kiểm thử và gỡ lỗi  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một nhân vật có 100 HP, bị trúng đòn 25 sát thương và có 5 giáp. Kết quả đúng là 80 HP. Một công cụ Editor cho phép đổi tiền tố tên các GameObject môi trường, nhưng phải **chỉ sửa những object được chọn** và không thêm tiền tố lần thứ hai. Hai yêu cầu tưởng đơn giản này có thể bị phá vỡ khi programmer sửa hệ thống combat hoặc cập nhật công cụ build level.

Thay vì khởi chạy cả game rồi bấm thử từng lần, **Edit Mode tests** của Unity cho phép kiểm tra nhiều quy tắc ngay trong Editor. Bạn sẽ viết **NUnit tests cho logic C# thuần** và **tests cho một công cụ sử dụng `Selection`, `Undo` của UnityEditor**, biết cách dựng test assembly, cô lập dữ liệu, chạy bằng Test Runner, đọc lỗi và quyết định khi nào phải chuyển sang Play Mode hoặc kiểm thử thủ công.

Bài tập sử dụng **Unity Test Framework** và giả định một project Unity C# thông thường. Tên menu/giao diện có thể hơi khác giữa các phiên bản Editor; điều quan trọng là cấu hình đúng **Edit Mode test assembly** và các dependency được test.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **Edit Mode**, **Play Mode** và test trên thiết bị/build; không dùng Edit Mode để chứng minh một hành vi vật lý runtime chưa được mô phỏng.
2. Chuẩn bị Unity Test Framework, NUnit và test assembly có tham chiếu đúng mã runtime/Editor.
3. Viết `[Test]`, `[TestCase]`, `[SetUp]`, `[TearDown]` và assertion cho một hàm có đầu ra xác định.
4. Tách quy tắc gameplay khỏi `MonoBehaviour` để test không cần scene, camera hoặc Time.
5. Viết công cụ Editor có **API xử lý riêng**, không gắn logic thực thi cứng vào `EditorWindow.OnGUI`.
6. Test công cụ trên GameObject tạm: phạm vi Selection, đổi tên đúng một lần, không sửa object ngoài phạm vi và xử lý tham số sai.
7. Khôi phục Selection và hủy các GameObject được tạo bởi test; nhận biết side effect lên scene/Undo state.
8. Đọc test failure, stack trace, expected/actual, phân biệt lỗi sản phẩm và lỗi thiết lập test.
9. Chạy Edit Mode tests trong cửa sổ Test Runner hoặc Unity batchmode/CI, lưu kết quả XML và log.
10. Xây bộ kiểm thử ngắn nhưng có ý nghĩa: trường hợp chuẩn, ranh giới, dữ liệu sai, lặp thao tác và cleanup.

## 2. Edit Mode test kiểm tra được gì?

| Đặc điểm | Edit Mode | Play Mode | Player build/thiết bị |
| --- | --- | --- | --- |
| Chạy ở đâu | Unity Editor, không cần vào chế độ Play thông thường. | Môi trường chạy game trong Editor. | Player thực tế trên nền tảng đích. |
| Thích hợp | Hàm tính toán, cấu hình dữ liệu, thuật toán, công cụ Editor, serialization và validation có kiểm soát. | `MonoBehaviour` lifecycle, coroutine, scene flow, Rigidbody/Physics, input và UI đang chạy. | Khác biệt đồ họa/âm thanh, platform APIs, timing, performance, tương thích phần cứng. |
| Thời gian | Thường nhanh và ổn định cho phép tính thuần. | Phụ thuộc player loop và frame/time. | Phụ thuộc build, thiết bị và môi trường. |
| API `UnityEditor` | Dùng được trong test assembly Editor-only. | Có thể dùng từ test Editor khi đang chạy trong Editor, nhưng không tồn tại trong player build. | **Không dùng được**. |
| Rủi ro | Test vô tình sửa Selection, asset, scene, Undo hoặc trạng thái Editor. | Test phụ thuộc frame, scene, timing, object chưa khởi tạo. | Chậm, tốn tài nguyên, khó tái lập và có khác biệt platform. |

**Edit Mode không đồng nghĩa “không có GameObject”.** Bạn vẫn có thể tạo `new GameObject(...)`, thêm component, đọc/đổi thuộc tính Editor và kiểm tra kết quả. Nhưng test đó **không tự chứng minh** rằng `FixedUpdate` chạy đúng khi vật thể chịu lực trong player.

Ví dụ lựa chọn đúng:

- Quy tắc sát thương 100 - max(0, 25 - 5) = 80 → **Edit Mode**.
- Một helper tính số tile cần sinh theo camera width → **Edit Mode**.
- `EditorWindow` đổi tên những GameObject đang chọn → **Edit Mode**, có cô lập trạng thái Editor.
- Nhân vật nhảy, va chạm nền và nhận `OnCollisionEnter2D` → **Play Mode**.
- Shader URP, FPS, audio latency trên Android → **player build/thiết bị đích**.

### 2.1. Ba tầng kiểm thử nên phối hợp

```mermaid
flowchart TD
    A["Logic C# thuần"] --> B["NUnit Edit Mode: nhanh, nhiều case"]
    C["Editor tool / asset validation"] --> D["Edit Mode integration: scene object, Selection, Undo"]
    E["Game loop: lifecycle, physics, UI, input"] --> F["Play Mode tests"]
    G["Render, audio, hiệu năng thiết bị"] --> H["Player build + profiling"]
    B --> I["CI: test results và log"]
    D --> I
    F --> I
    H --> J["Đánh giá trên target platform"]
```

Không nên chuyển mọi phép tính đơn giản thành Play Mode test vì sẽ làm bộ test chậm và khó gỡ lỗi. Ngược lại, không nên dùng một Edit Mode test không hề chạy physics để tuyên bố hệ Rigidbody hoạt động chính xác trong game thật.

## 3. Chuẩn bị Unity Test Framework và assembly

### 3.1. Kiểm tra package và Test Runner

1. Mở project Unity đang học trong GAME_UNITY.
2. Trong **Window → Package Manager**, kiểm tra **Test Framework / Unity Test Framework** (`com.unity.test-framework`) đã được cài và tương thích phiên bản Editor.
3. Mở **Test Runner** qua menu Window của phiên bản Unity (thường **Window → General → Test Runner**; vị trí có thể khác).
4. Chọn tab/chế độ **Edit Mode**; không nhầm với Play Mode.
5. Tạo thư mục test assembly bằng tiện ích của Test Runner nếu Editor cung cấp lựa chọn như **Create Edit Mode Test Assembly Folder**; nếu tạo thủ công, cấu hình file Assembly Definition tương ứng.
6. Kiểm tra Console không có compiler error. Unity phải compile xong mới tìm được các test.

**Không chạy test chỉ bằng cách đặt tên file `*Tests.cs`.** Unity Test Runner tìm test thông qua assembly được cấu hình phù hợp với Unity Test Framework và NUnit.

### 3.2. Cấu trúc project khuyến nghị

```text
Assets/
├── Game/
│   ├── Runtime/
│   │   ├── Game.Runtime.asmdef
│   │   └── DamageRules.cs
│   └── Editor/
│       ├── Game.Editor.asmdef
│       └── SceneRenameTool.cs
└── Tests/
    └── EditMode/
        ├── Game.EditModeTests.asmdef
        ├── DamageRulesTests.cs
        └── SceneRenameToolTests.cs
```

Ba assembly có vai trò riêng:

| Assembly | Loại và nội dung | Tham chiếu |
| --- | --- | --- |
| `Game.Runtime` | Logic gameplay không cần `UnityEditor`; có thể dùng khi build. | UnityEngine nếu cần, không tham chiếu Game.Editor. |
| `Game.Editor` | Mã menu và công cụ thao tác scene; **Editor only**. | Có thể tham chiếu Game.Runtime nếu công cụ cần. |
| `Game.EditModeTests` | Edit Mode tests dùng NUnit và UnityEditor. | Tham chiếu **Game.Runtime** và **Game.Editor**. |

Trong Inspector của `Game.Editor.asmdef`, giới hạn **Include Platforms = Editor**. Với `Game.EditModeTests.asmdef`, chọn **Test Assemblies** theo UI Test Runner/Assembly Definition và giới hạn **Editor** cho bài test này. Thêm hai assembly `Game.Runtime` và `Game.Editor` vào danh sách **Assembly Definition References**; tùy phiên bản, Test Runner tạo phần tham chiếu NUnit/Test Framework cần thiết khi chọn Test Assemblies.

**Lưu ý thường gặp:** một test assembly tùy chỉnh không nên trông cậy vào việc tự tham chiếu được những script nằm trong assembly mặc định `Assembly-CSharp` hoặc `Assembly-CSharp-Editor`. Dùng asmdef đặt tên cho mã cần test sẽ làm ranh giới dependency rõ hơn, nhất là khi project có nhiều package.

**Phân tách là bắt buộc về mặt kiến trúc:** script dùng `UnityEditor` không được lọt vào assembly runtime/player. Không sửa test bằng cách di chuyển `using UnityEditor` vào một script MonoBehaviour sẽ được build cho người chơi.

### 3.3. Những lỗi assembly thường xảy ra

| Lỗi khi compile/discover test | Gợi ý kiểm tra |
| --- | --- |
| `NUnit.Framework` không tìm thấy | Package Test Framework, assembly test chưa bật Test Assemblies, precompiled reference chưa đúng theo phiên bản. |
| `Game.Logic` không tìm thấy | Test assembly chưa tham chiếu `Game.Runtime` hoặc namespace/type sai. |
| `Game.EditorTools` không tìm thấy | Test assembly chưa tham chiếu `Game.Editor` hoặc mã Editor đang nằm trong assembly không được tham chiếu. |
| `UnityEditor` báo lỗi ở build player | Mã Editor chưa tách vào folder/asmdef Editor only. |
| Test không hiện trong Test Runner | Unity chưa compile, sai assembly type/platform, class/test attribute không đúng hoặc Console đang có lỗi. |

Cấu hình nên dựa trên **Inspector của đúng phiên bản Unity**, tránh chép JSON asmdef từ một tutorial cũ mà không kiểm tra tùy chọn Test Assemblies và platform.

## 4. Viết logic gameplay có thể test độc lập

### 4.1. Đề bài: HP sau khi chịu sát thương

Quy ước:

- `maxHp` phải **lớn hơn 0**; nếu không, ném `ArgumentOutOfRangeException`.
- `currentHp` được giới hạn về đoạn `[0, maxHp]`.
- `incomingDamage` âm được coi là 0, **không biến thành hồi máu**.
- `armor` âm được coi là 0.
- Sát thương thực nhận \(D = \max(0,\max(0,\text{incomingDamage})-\max(0,\text{armor}))\).
- HP mới \(HP' = \max(0, HP-D)\).

Hàm không phụ thuộc GameObject, Animator, AudioSource, `Time.deltaTime` hoặc scene; chỉ có input và output. Đây là một đơn vị test lý tưởng.

### 4.2. File `DamageRules.cs`

Đặt trong `Assets/Game/Runtime`:

```csharp
using System;

namespace Game.Logic
{
    public static class DamageRules
    {
        public static int HealthAfterHit(
            int currentHp,
            int maxHp,
            int incomingDamage,
            int armor)
        {
            if (maxHp <= 0)
            {
                throw new ArgumentOutOfRangeException(
                    nameof(maxHp),
                    "Max HP phải lớn hơn 0."
                );
            }

            int hp = Math.Max(
                0,
                Math.Min(maxHp, currentHp)
            );

            int positiveDamage = Math.Max(0, incomingDamage);
            int positiveArmor = Math.Max(0, armor);
            int effectiveDamage = Math.Max(
                0,
                positiveDamage - positiveArmor
            );

            return Math.Max(0, hp - effectiveDamage);
        }
    }
}
```

Đường tính toán tường minh giúp người viết test có một **hợp đồng** để dự đoán. Không kiểm tra dựa trên “tôi thấy HP thay đổi” mà không có giá trị expected cụ thể.

### 4.3. Mã MonoBehaviour nên gọi logic, không chứa toàn bộ quy tắc

Trong game thật, `PlayerHealth` có thể nhận event hit, gọi `DamageRules.HealthAfterHit` rồi cập nhật UI, animation, sound và save data. Những phần presentation đó có test riêng. Đừng đưa toàn bộ điều kiện HP vào `Update()` và yêu cầu tạo camera/scene phức tạp chỉ để test phép trừ.

Phân tách như sau:

```text
Combat / Collision → PlayerHealth (MonoBehaviour)
                              |
                              v
                   DamageRules.HealthAfterHit()
                              |
                              v
                 HP mới → UI / Animation / Audio
```

Hàm `DamageRules` không có side effect, vì vậy test chạy nhanh, không cần `SetUp` tạo GameObject và dễ chạy hàng trăm bộ dữ liệu.

## 5. Viết NUnit Edit Mode tests cho DamageRules

### 5.1. File `DamageRulesTests.cs`

Đặt trong `Assets/Tests/EditMode`:

```csharp
using System;
using NUnit.Framework;
using Game.Logic;

namespace Game.Tests.EditMode
{
    public sealed class DamageRulesTests
    {
        [TestCase(100, 100, 25, 5, 80)]
        [TestCase(100, 100, 25, 30, 100)]
        [TestCase(20, 100, 10, 0, 10)]
        [TestCase(3, 100, 20, 0, 0)]
        [TestCase(200, 100, 10, 0, 90)]
        [TestCase(-5, 100, 10, 0, 0)]
        [TestCase(20, 100, -10, 0, 20)]
        [TestCase(20, 100, 10, -4, 10)]
        public void HealthAfterHit_ReturnsExpectedValue(
            int currentHp,
            int maxHp,
            int damage,
            int armor,
            int expectedHp)
        {
            int actual = DamageRules.HealthAfterHit(
                currentHp,
                maxHp,
                damage,
                armor
            );

            Assert.That(actual, Is.EqualTo(expectedHp));
        }

        [Test]
        public void MaxHpZero_ThrowsArgumentOutOfRange()
        {
            Assert.Throws<ArgumentOutOfRangeException>(() =>
                DamageRules.HealthAfterHit(
                    currentHp: 20,
                    maxHp: 0,
                    incomingDamage: 5,
                    armor: 0
                )
            );
        }

        [Test]
        public void MaxHpNegative_ThrowsArgumentOutOfRange()
        {
            Assert.Throws<ArgumentOutOfRangeException>(() =>
                DamageRules.HealthAfterHit(
                    currentHp: 20,
                    maxHp: -10,
                    incomingDamage: 5,
                    armor: 0
                )
            );
        }

        [Test]
        public void FullArmor_PreventsDamage()
        {
            int actual = DamageRules.HealthAfterHit(
                currentHp: 57,
                maxHp: 100,
                incomingDamage: 12,
                armor: 100
            );

            Assert.That(actual, Is.EqualTo(57));
        }
    }
}
```

### 5.2. Vì sao dùng cả `[TestCase]` và `[Test]`?

`[TestCase]` tạo nhiều test có cùng hành vi và bộ đầu vào/đầu ra khác nhau. Với bảng sát thương:

| Input | Expected | Ý nghĩa |
| --- | ---: | --- |
| HP 100, max 100, dmg 25, armor 5 | 80 | Trường hợp chuẩn. |
| HP 100, dmg 25, armor 30 | 100 | Giáp chặn hết. |
| HP 3, dmg 20, armor 0 | 0 | Không có HP âm. |
| HP 200, max 100, dmg 10 | 90 | Giới hạn HP đầu vào. |
| HP -5, dmg 10 | 0 | Chuẩn hóa HP âm. |
| dmg -10 | Giữ HP | Damage âm không hồi máu. |
| armor -4 | Như armor = 0 | Armor âm bị chuẩn hóa. |

`[Test]` phù hợp kịch bản đặc biệt như **ném exception** hoặc khẳng định riêng mà không cần lặp bảng.

### 5.3. Những assertion cần biết

| Assertion | Khi dùng |
| --- | --- |
| `Assert.That(actual, Is.EqualTo(expected))` | So sánh kết quả hoặc trạng thái. |
| `Assert.That(list, Has.Count.EqualTo(3))` | Kiểm tra số mục trong collection. |
| `Assert.IsTrue(condition)` / `Assert.IsFalse(condition)` | Kiểm tra cờ/hợp đồng Boolean. |
| `Assert.Throws<TException>(() => ... )` | Kiểm tra xử lý input không hợp lệ. |
| `Assert.That(value, Is.EqualTo(expected).Within(tolerance))` | So sánh số thực có sai số. |

Với float/Vector/physics, so sánh bằng nhau tuyệt đối có thể gây test không ổn định. Chọn tolerance dựa trên ý nghĩa đơn vị: ví dụ vị trí 1e-3 world unit nếu hệ thống cho phép. Với kết quả **int** của `DamageRules`, so sánh chính xác là phù hợp.

### 5.4. Test phải độc lập và không phụ thuộc thứ tự

Không nên viết:

```csharp
// SAI về mặt thiết kế: test B cần test A chạy trước.
private static int sharedHp = 100;
```

rồi cho test A đổi sharedHp và test B kiểm tra tiếp. Test Runner có thể chạy một test đơn lẻ hoặc thay đổi thứ tự. Mỗi test phải tự tạo input, kiểm tra output và kết thúc không để lại trạng thái dùng chung.

## 6. Chuẩn bị công cụ Editor có lõi xử lý test được

Đối với công cụ Editor, lỗi thường xuất hiện ở việc **chọn sai đối tượng**, **thao tác lặp** hoặc **không ghi Undo**. Tránh đặt toàn bộ quy tắc trong `EditorWindow.OnGUI`; hãy tách hành động thành một phương thức tĩnh có thể gọi từ cả nút UI lẫn NUnit test.

### 6.1. Yêu cầu cho công cụ đổi tên

`SceneRenameTool.PrefixSelectedSceneObjects(prefix)` phải:

1. Từ chối prefix rỗng/toàn khoảng trắng bằng `ArgumentException`.
2. Chỉ duyệt `Selection.gameObjects` trong Editor, không quét tất cả GameObject trong project.
3. Bỏ qua prefab **asset** trong Project và đối tượng không nằm trong scene đã tải.
4. Bỏ qua đối tượng không được phép chỉnh sửa theo `HideFlags.NotEditable`.
5. Chỉ đổi tên khi **chưa bắt đầu** bằng prefix (so sánh ordinal để ổn định).
6. Ghi `Undo.RecordObject` trước khi sửa `go.name`.
7. Nếu là prefab instance trong scene, ghi prefab instance property modification theo API Editor.
8. Trả về số object **thực sự thay đổi**, không phải số object được chọn.

### 6.2. File `SceneRenameTool.cs` trong Editor assembly

Đặt trong `Assets/Game/Editor`:

```csharp
using System;
using UnityEditor;
using UnityEngine;

namespace Game.EditorTools
{
    public static class SceneRenameTool
    {
        public static int PrefixSelectedSceneObjects(string prefix)
        {
            if (string.IsNullOrWhiteSpace(prefix))
            {
                throw new ArgumentException(
                    "Prefix không được rỗng.",
                    nameof(prefix)
                );
            }

            if (EditorApplication.isPlayingOrWillChangePlaymode)
            {
                throw new InvalidOperationException(
                    "Chỉ sửa scene trong Edit Mode."
                );
            }

            int changed = 0;

            foreach (GameObject go in Selection.gameObjects)
            {
                if (go == null || EditorUtility.IsPersistent(go))
                    continue;

                if (!go.scene.IsValid() || !go.scene.isLoaded)
                    continue;

                if ((go.hideFlags & HideFlags.NotEditable) != 0)
                    continue;

                if (go.name.StartsWith(
                    prefix, StringComparison.Ordinal))
                {
                    continue;
                }

                Undo.RecordObject(
                    go, "Add prefix to selected scene objects"
                );

                go.name = prefix + go.name;

                if (PrefabUtility.IsPartOfPrefabInstance(go))
                {
                    PrefabUtility
                        .RecordPrefabInstancePropertyModifications(go);
                }

                changed++;
            }

            return changed;
        }
    }

    public sealed class RenameSelectionWindow : EditorWindow
    {
        private string prefix = "ENV_";

        [MenuItem("Tools/GAME_UNITY/Rename Scene Selection")]
        private static void Open()
        {
            GetWindow<RenameSelectionWindow>(
                "Rename Scene"
            );
        }

        private void OnGUI()
        {
            prefix = EditorGUILayout.TextField(
                "Prefix", prefix
            );

            using (new EditorGUI.DisabledScope(
                EditorApplication.isPlayingOrWillChangePlaymode))
            {
                if (GUILayout.Button("Rename Selected"))
                {
                    try
                    {
                        int count =
                            SceneRenameTool
                                .PrefixSelectedSceneObjects(prefix);

                        Debug.Log(
                            "Đổi tên " + count + " GameObject."
                        );
                    }
                    catch (ArgumentException exception)
                    {
                        EditorUtility.DisplayDialog(
                            "Prefix không hợp lệ",
                            exception.Message,
                            "OK"
                        );
                    }
                }
            }
        }
    }
}
```

**Vì sao tách công cụ và cửa sổ?** `RenameSelectionWindow` chỉ thu giá trị prefix và chuyển yêu cầu đến API có thể test. NUnit gọi thẳng `SceneRenameTool.PrefixSelectedSceneObjects` mà không cần giả lập một cú click IMGUI trong cửa sổ.

**Phạm vi demo:** chỉ đổi tên **scene object đang chọn**. Công cụ không tự thêm child, không thay prefab asset nguồn, không sửa import settings. Khi dùng vào dự án có Prefab Mode, nhiều scene và policy locking, cần bổ sung kiểm tra stage/phạm vi riêng trước khi triển khai production.

### 6.3. Về Undo và kiểm thử

`Undo.RecordObject` ghi trạng thái cho thao tác Undo ở Editor; `PrefabUtility.RecordPrefabInstancePropertyModifications` giúp lưu override khi sửa trực tiếp thuộc tính của prefab instance. Hai API này khác nhau:

- **Undo** phục vụ người dùng hoàn tác việc sửa;
- **Prefab override** giúp scene lưu sự khác biệt với prefab nguồn;
- **Edit Mode test** kiểm tra quy tắc chọn object/đổi tên trên dữ liệu giả lập;
- **Thử Undo/Redo và prefab trong scene thật** vẫn là một bước kiểm thử tích hợp riêng.

Không nên gọi `Undo.PerformUndo()` bừa bãi trong một test đang mở scene quan trọng: lịch sử Undo là trạng thái toàn cục của Editor, và `Undo.RecordObject` có cơ chế ghi nhận thay đổi theo chu kỳ Editor. Nếu cần tự động khẳng định Undo, phải cô lập nhóm Undo và nhịp cập nhật, tránh tình cờ Undo thao tác của người dùng.

## 7. Viết Edit Mode test cho SceneRenameTool

### 7.1. Test fixture phải dọn tài nguyên

Test tool tạo **GameObject tạm** và thay `Selection.objects`. Nếu không khôi phục, sau khi test kết thúc Editor có thể còn GameObject và lựa chọn sai, làm ảnh hưởng thao tác của level designer.

File `Assets/Tests/EditMode/SceneRenameToolTests.cs`:

```csharp
using System;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using Game.EditorTools;
using Object = UnityEngine.Object;

namespace Game.Tests.EditMode
{
    public sealed class SceneRenameToolTests
    {
        private Object[] selectionBefore;
        private GameObject selectedRock;
        private GameObject unrelatedPlayer;

        [SetUp]
        public void SetUp()
        {
            selectionBefore = Selection.objects;

            selectedRock = new GameObject("Rock");
            unrelatedPlayer = new GameObject("Player");

            // Công cụ chỉ được nhìn thấy selectedRock.
            Selection.objects = new Object[] { selectedRock };
        }

        [TearDown]
        public void TearDown()
        {
            // Trả lại môi trường Editor trước khi hủy object.
            Selection.objects = selectionBefore;

            if (selectedRock != null)
                Object.DestroyImmediate(selectedRock);

            if (unrelatedPlayer != null)
                Object.DestroyImmediate(unrelatedPlayer);
        }

        [Test]
        public void Selection_OnlySelectedObjectIsRenamed()
        {
            int changed =
                SceneRenameTool.PrefixSelectedSceneObjects("ENV_");

            Assert.That(changed, Is.EqualTo(1));
            Assert.That(selectedRock.name, Is.EqualTo("ENV_Rock"));
            Assert.That(unrelatedPlayer.name, Is.EqualTo("Player"));
        }

        [Test]
        public void SecondRun_DoesNotAddPrefixTwice()
        {
            int first =
                SceneRenameTool.PrefixSelectedSceneObjects("ENV_");

            int second =
                SceneRenameTool.PrefixSelectedSceneObjects("ENV_");

            Assert.That(first, Is.EqualTo(1));
            Assert.That(second, Is.EqualTo(0));
            Assert.That(selectedRock.name, Is.EqualTo("ENV_Rock"));
        }

        [Test]
        public void PrefixInsideName_DoesNotCountAsPrefix()
        {
            selectedRock.name = "My_ENV_Rock";

            int changed =
                SceneRenameTool.PrefixSelectedSceneObjects("ENV_");

            Assert.That(changed, Is.EqualTo(1));
            Assert.That(
                selectedRock.name,
                Is.EqualTo("ENV_My_ENV_Rock")
            );
        }

        [Test]
        public void EmptySelection_ReturnsZero()
        {
            Selection.objects = new Object[0];

            int changed =
                SceneRenameTool.PrefixSelectedSceneObjects("ENV_");

            Assert.That(changed, Is.EqualTo(0));
            Assert.That(selectedRock.name, Is.EqualTo("Rock"));
        }

        [Test]
        public void EmptyPrefix_IsRejected()
        {
            Assert.Throws<ArgumentException>(() =>
                SceneRenameTool.PrefixSelectedSceneObjects("   ")
            );

            Assert.That(selectedRock.name, Is.EqualTo("Rock"));
        }
    }
}
```

### 7.2. Vì sao dùng `[SetUp]` và `[TearDown]`?

NUnit gọi `[SetUp]` **trước mỗi test**, không phải chỉ một lần cho toàn bộ class. Do đó test `SecondRun` bắt đầu với tên `Rock`, dù test `Selection_OnlySelectedObjectIsRenamed` có thể vừa đổi tên một object khác trong một lượt trước đó.

`[TearDown]` được chạy sau mỗi test, kể cả khi assertion thất bại, để trả lại Selection và hủy hai GameObject thử. Không để `DestroyImmediate` trong code gameplay runtime; đây là thao tác dọn đối tượng tạm ngay trong **Edit Mode test**.

**Giới hạn thực tế:** tạo và hủy GameObject trong Edit Mode có thể làm scene hiện tại bị đánh dấu **dirty**, và `Undo.RecordObject` tác động tới lịch sử Editor. Hãy chạy các test tương tác scene trong **scene thử/tạm, không có dữ liệu chưa lưu**, hoặc cải tiến fixture thành một sandbox scene được tạo và đóng qua `EditorSceneManager` với khôi phục trạng thái chính xác. Đừng chạy bừa một test thay Selection/scene khi đang có nội dung level chưa được lưu.

### 7.3. Những lỗi mà bộ test này sẽ phát hiện

| Lỗi được đưa vào công cụ | Test có thể fail | Vì sao |
| --- | --- | --- |
| Code đổi tên cả `unrelatedPlayer` dù không được chọn | `Selection_OnlySelectedObjectIsRenamed` | Object ngoài Selection bị tác động. |
| Code luôn nối prefix bất kể tên cũ | `SecondRun_DoesNotAddPrefixTwice` | Chạy lại tạo `ENV_ENV_Rock`. |
| Code dùng `name.Contains(prefix)` thay `StartsWith(prefix)` | `PrefixInsideName_DoesNotCountAsPrefix` | Prefix nằm giữa tên không hợp lệ. |
| Code tự đổi tên một object khi Selection rỗng | `EmptySelection_ReturnsZero` | Vi phạm phạm vi thao tác. |
| Code cho phép prefix chỉ có khoảng trắng | `EmptyPrefix_IsRejected` | Thiếu validation. |

Bộ test **chưa tự động chứng minh mọi trường hợp**: prefab asset, prefab instance override, Unity Undo stack, Prefab Mode, object khóa chỉnh sửa và multi-scene editing cần test riêng. Không suy từ **5 test xanh** rằng tool production chắc chắn an toàn cho toàn bộ Project.

## 8. Kiểm thử công cụ Editor không làm hỏng môi trường

### 8.1. Các trạng thái toàn cục phải trả lại

Khi viết Edit Mode test có side effect, hãy liệt kê:

- `Selection.objects`;
- scene đang mở/scene active;
- GameObject/Component tạm tạo trong test;
- `Undo` group/history;
- `EditorPrefs` và `PlayerPrefs` nếu test thực sự dùng;
- cài đặt `QualitySettings`, timeScale hoặc static singleton;
- asset tạo trên disk, prefab và importer settings nếu test tích hợp asset pipeline.

**Quy tắc:** một test không được âm thầm thay cài đặt của người dùng rồi để nguyên sau khi nó kết thúc. Nếu cần asset tạm, hãy đặt nó trong vùng fixture có quyền ghi rõ, cleanup bằng `AssetDatabase` đúng API và kiểm tra xem file đã được xóa trong `finally`/`TearDown`. Không dùng `PlayerPrefs.DeleteAll()` hay `AssetDatabase.DeleteAsset` trên dữ liệu không do test sở hữu.

### 8.2. Khi nào nên tạo scene tạm riêng?

Fixture ở mục 7 đủ để minh họa selection và method. Với công cụ sửa nhiều object, hãy thiết kế thêm sandbox scene:

1. Lưu thông tin scene hiện hành mà test sẽ tác động;
2. Tạo **scene tạm chưa lưu** bằng API `EditorSceneManager` phù hợp;
3. Đưa các GameObject test vào scene tạm;
4. Chạy assertion chỉ trên scene tạm;
5. Hủy object, đóng scene tạm và khôi phục Selection/scene active;
6. Nếu một bước fail, `TearDown` vẫn phải dọn và không âm thầm đóng scene người dùng.

Không tùy tiện gọi `EditorSceneManager.NewScene` ở chế độ **Single** trong test vì có thể đóng scene người dùng. Nếu dùng **Additive**, phải quản lý scene handle và việc close chính xác. Đây là lý do các **logic unit tests thuần** nên chiếm phần lớn bộ kiểm thử, còn tests can thiệp Editor state cần được kiểm soát chặt hơn.

### 8.3. Test Undo nên thực hiện thế nào?

Đối với batch Editor có Undo, có thể kiểm thử thủ công trên scene thử:

1. Lưu scene ban đầu và tạo một object tên `Rock`.
2. Chọn object, chạy lệnh đổi tên bằng window; kỳ vọng `ENV_Rock`.
3. Chọn **Edit → Undo** một lần sau thao tác; kỳ vọng tên trở lại `Rock`.
4. Chọn Redo; kỳ vọng `ENV_Rock`.
5. Nếu object thuộc một prefab instance, kiểm tra tên/thuộc tính thay đổi được ghi thành override, prefab asset nguồn không bị đổi.
6. Kiểm tra scene diff trước và sau khi lưu.

Với kiểm thử tự động cho Undo, nên tạo **Undo group test riêng** và chủ động chờ Unity ghi nhận thao tác khi API/version cần. Tránh gọi `Undo.PerformUndo()` trên lịch sử thật của người dùng mà không cô lập. Nếu tool dùng `Undo.RecordObject` đúng nhưng test Undo thực thi ngay cùng call stack, kết quả phụ thuộc việc diff/Undo được Unity commit ở thời điểm nào.

## 9. Chạy test bằng Test Runner và đọc lỗi

### 9.1. Quy trình trong Editor

1. Mở **Test Runner → Edit Mode**.
2. Đợi Unity compile xong; xác nhận thấy `DamageRulesTests` và `SceneRenameToolTests`.
3. Chạy **một test** trước để kiểm tra assembly/reference.
4. Chạy cả class `DamageRulesTests`; các bộ dữ liệu `[TestCase]` thường xuất hiện thành test case riêng.
5. Mở **scene tạm** trước khi chạy `SceneRenameToolTests`; bảo đảm scene đang mở không có nội dung chưa lưu cần bảo vệ.
6. Chạy `SceneRenameToolTests`; kiểm tra Selection được phục hồi và không còn object `Rock`/`Player` thử.
7. Chạy toàn bộ **Edit Mode** suite và ghi số Passed/Failed/Skipped.
8. Nếu có Fail, xem stack trace ngay trong Test Runner/Console, không sửa mã bằng cách bỏ assertion cho test xanh.

### 9.2. Phân biệt failure và error

Ví dụ test:

```text
Expected: 80
But was: 75
at DamageRulesTests.HealthAfterHit_ReturnsExpectedValue(...)
```

Đây là **assertion failure**: kết quả không đúng quy tắc. Xem phép trừ giáp và điều kiện clamp.

Ngược lại:

```text
NullReferenceException
at SceneRenameToolTests.SetUp()
```

đây là **lỗi môi trường/test fixture** hoặc code khởi tạo. Có thể bạn đã query nhầm object, chưa gán dependency hoặc Unity đang ở trạng thái Editor không mong muốn.

Không dùng `Assert.Ignore()` bừa để biến test fail thành Skipped. Một test bị skip cần lý do rõ như nền tảng không hỗ trợ hoặc dependency tùy chọn không có, và tình trạng skip phải được theo dõi trong CI.

### 9.3. Đừng chọn expected dựa trên output sai hiện tại

Sai lầm phổ biến:

1. Chạy hàm thấy nó trả 75;
2. Test đang kỳ vọng 80 và fail;
3. Đổi expected thành 75 để màu xanh.

Kết quả expected phải xuất phát từ **đặc tả nghiệp vụ**: \(100-\max(0,25-5)=80\). Nếu thiết kế thay đổi, cập nhật **đặc tả và test có chủ đích**, không hợp thức hóa một bug chỉ vì code hiện tại đã làm vậy.

## 10. Chạy Edit Mode test trong CI/batchmode

Unity Test Framework có thể được chạy qua Unity Editor command line. Ví dụ khái quát (chỉ là lệnh minh họa, **không thực thi trong bài này**):

```text
<UnityEditorExecutable> \
  -batchmode -nographics \
  -projectPath "<UnityProjectPath>" \
  -runTests \
  -testPlatform editmode \
  -testResults "<OutputDirectory>/editmode-results.xml" \
  -logFile "<OutputDirectory>/editmode-editor.log"
```

**Trên Windows PowerShell**, ký tự `\` ở ví dụ trên chỉ minh họa tách dòng; khi chạy thực tế, dùng một dòng đầy đủ hoặc ký tự nối dòng của shell tương ứng. Cần thay executable, project path và output path bằng đường dẫn thật của máy CI. Trên một số bản Unity/Test Framework, tên option, điều kiện headless hoặc cơ chế tự thoát sau test có thể khác; đối chiếu CLI của bản Editor đang dùng.

### 10.1. Kết quả cần lưu

- File **test results XML** theo format Test Runner/NUnit của phiên bản Unity;
- File **Editor log** để tra compile errors, test setup failures và exception;
- **Phiên bản Unity Editor** và phiên bản package Test Framework;
- Số Passed, Failed, Skipped và tên những test fail;
- Commit/branch để có thể tái lập.

Không coi `exit code = 0` là bằng chứng duy nhất nếu CI chưa xác nhận XML thực sự được tạo và số lượng test mong đợi đã chạy. Trường hợp không tìm thấy test hoặc Unity lỗi trước khi chạy cũng phải được phát hiện.

### 10.2. Thứ tự pipeline khuyến nghị

```text
Checkout project
    ↓
Open/Import project bằng Unity Editor đúng phiên bản
    ↓
Compile runtime + Editor + test assemblies
    ↓
Run Edit Mode tests
    ↓
Lưu XML + log; đánh dấu build fail nếu có test fail
    ↓
Run Play Mode tests (nếu có)
    ↓
Build player
    ↓
Smoke/performance trên nền tảng đích
```

Không cần chờ build APK/Windows player mới biết một hàm DamageRules sai. Nhưng Edit Mode tests xanh cũng không thay thế bước build: lỗi shader, native plugin, scripting backend hoặc platform API vẫn có thể chỉ xuất hiện trên thiết bị.

## 11. Làm test ổn định và dễ bảo trì

### 11.1. Arrange – Act – Assert

Một test rõ ràng có ba phần:

```csharp
[Test]
public void Damage_IsReducedByArmor()
{
    // Arrange: đầu vào có ý nghĩa.
    int hp = 100;
    int incomingDamage = 25;
    int armor = 5;

    // Act: gọi một hành vi cần kiểm tra.
    int actual = DamageRules.HealthAfterHit(
        hp, 100, incomingDamage, armor
    );

    // Assert: kết quả cụ thể từ đặc tả.
    Assert.That(actual, Is.EqualTo(80));
}
```

Tên test nên nêu **điều kiện và kết quả**. Ví dụ `SecondRun_DoesNotAddPrefixTwice` truyền đạt rõ hơn `Test2`.

### 11.2. Hạn chế nguồn làm test bị flaky

| Nguồn không ổn định | Cách xử lý |
| --- | --- |
| Thời gian thực `DateTime.Now`/`Time.time` | Truyền một đồng hồ giả/lượng thời gian rõ ràng vào logic. |
| `UnityEngine.Random` không seed | Dùng seed cố định hoặc inject bộ sinh số ngẫu nhiên trong test. |
| Thứ tự chạy test | `[SetUp]` reset trạng thái cho từng test, tránh static state dùng chung. |
| Asset/scene ngoài fixture | Tạo dữ liệu tạm do test sở hữu, không lệ thuộc asset được sửa bằng tay. |
| Thứ tự enumeration | Sort trước khi assertion nếu thứ tự không thuộc đặc tả. |
| So sánh float tuyệt đối | Dùng tolerance theo domain. |
| Unity Editor compile/reload | Đảm bảo test assembly compile sạch, không giữ reference tree cũ. |
| Physics/player loop | Chuyển sang Play Mode tests với chờ frame/FixedUpdate khi cần. |
| Undo/Selection toàn cục | Khôi phục trong TearDown; tốt hơn chạy Editor integration trong scene sandbox. |

### 11.3. Test không nên khẳng định chi tiết triển khai không quan trọng

Ví dụ, `HealthAfterHit` có thể đổi từ `Math.Max` sang một công thức khác nhưng vẫn cho đúng output. Test nên kiểm tra **hợp đồng kết quả**, không tìm chuỗi tên method hoặc số lần helper nội bộ được gọi.

Ngược lại, với công cụ Editor, **không sửa object ngoài Selection** là hợp đồng rất quan trọng; test có thể và nên kiểm tra side effect đó.

### 11.4. Logging trong test

`Debug.Log` bình thường có thể giúp chẩn đoán, nhưng spam log mỗi frame làm test chậm và khó đọc. Nếu bạn **cố tình** test một đoạn code phát `Debug.LogError`, Unity Test Framework có cơ chế `LogAssert.Expect` cho log được kỳ vọng (theo package/version phù hợp); không để log lỗi không mong đợi rồi coi test là thành công.

Mặc định, nếu fixture ném exception, nên để Test Runner báo fail với stack trace, không nuốt lỗi trong một `catch (Exception)` trống.

## 12. Ma trận kiểm thử tối thiểu cho bài thực hành

| ID | Phạm vi | Tình huống | Kết quả cần xác minh |
| --- | --- | --- | --- |
| **L1** | Logic | 100 HP, damage 25, armor 5 | HP = 80. |
| **L2** | Logic | Armor lớn hơn damage | Không mất HP. |
| **L3** | Logic | Damage lớn hơn HP còn lại | HP sàn = 0. |
| **L4** | Logic | Current HP cao hơn max HP | Giá trị được clamp trước khi trừ. |
| **L5** | Logic | Damage âm/armor âm | Áp dụng quy tắc chuẩn hóa. |
| **L6** | Logic | maxHp ≤ 0 | Ném ArgumentOutOfRangeException. |
| **E1** | Editor tool | Chọn Rock, Player không chọn | Chỉ Rock đổi tên. |
| **E2** | Editor tool | Chạy hai lần cùng prefix | Lần thứ hai thay đổi 0 object. |
| **E3** | Editor tool | Prefix xuất hiện ở giữa tên | Vẫn thêm prefix ở đầu. |
| **E4** | Editor tool | Selection rỗng | Trả 0, không đổi object. |
| **E5** | Editor tool | Prefix toàn khoảng trắng | Ném ArgumentException, không đổi scene object. |
| **E6** | Integration | Prefab asset được chọn trong Project | Không sửa prefab asset nguồn. |
| **E7** | Integration | Prefab instance trong scene | Override và Undo hoạt động. |
| **E8** | Integration | Chạy khi Play Mode | Công cụ không thực thi sửa scene theo chính sách. |
| **E9** | Cleanup | Test kết thúc hoặc fail | Selection được phục hồi, GameObject test không còn. |
| **P1** | Play Mode | Event combat gọi PlayerHealth | HP/UI/Animation cập nhật trong game loop thực. |
| **B1** | Player build | Build trên platform đích | Không có dependency UnityEditor trong player. |

**Ranh giới độ bao phủ:** L1–L6/E1–E5 được minh họa bằng code NUnit; E6–E9 và P1/B1 là bước mở rộng hoặc kiểm thử tích hợp theo môi trường thích hợp. Không báo mọi trường hợp đã tự động hóa nếu bạn chưa viết test tương ứng.

## 13. Lỗi thường gặp khi viết Edit Mode tests

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Không thấy tab Edit Mode hoặc test assembly | Test Framework chưa cài/không đúng phiên bản. | Kiểm tra Package Manager và Test Runner. |
| Test class không xuất hiện | asmdef không bật Test Assemblies hoặc sai includePlatforms. | Mở Inspector asmdef, kiểm tra compilation. |
| Không tìm thấy namespace Game.Logic | Test assembly thiếu reference Game.Runtime. | Thêm Assembly Definition Reference. |
| Code UnityEditor làm build player fail | Editor script bị compile vào runtime assembly. | Tách Game.Editor asmdef, Include Platforms = Editor. |
| Test chạy riêng pass nhưng chạy cả suite fail | Dùng static state, Selection, scene hoặc dữ liệu test chung. | SetUp/TearDown, tránh phụ thuộc thứ tự. |
| Test tool rename cả object người dùng | Quét Object.FindObjects... thay vì scope Selection, hoặc test fixture không cô lập. | Kiểm tra CollectTargets và chạy trên scene tạm. |
| Test để lại Rock/Player trong Hierarchy | Không DestroyImmediate trong TearDown. | Dọn object kể cả khi assertion fail. |
| Test khiến scene thật có dấu * (dirty) | Tạo/sửa GameObject của active scene trong Edit Mode. | Chạy trong sandbox scene và khôi phục scene state. |
| Assertion float fail rất gần nhau | Dùng so sánh chính xác cho phép tính số thực. | Dùng tolerance có đơn vị hợp lý. |
| Test phụ thuộc một frame/coroutine không chạy | Đang test runtime lifecycle trong Edit Mode. | Dùng Play Mode test hoặc UnityTest phù hợp. |
| Test Undo hoạt động không ổn định | Undo global, commit diff không đồng bộ với assertion. | Dùng undo group sandbox và lịch cập nhật phù hợp; thêm manual verification. |
| Test có nhiều Debug.LogError bất ngờ | Tool đang ghi lỗi ngoài dự kiến, hoặc thiếu LogAssert. | Xem log gốc, không ẩn exception. |
| CI báo xanh dù không chạy test | Không kiểm tra XML, số lượng test hoặc log. | Validate test results và test count sau batchmode. |
| CI chỉ fail trên một máy | Unity/Test Framework version khác hoặc project settings môi trường khác. | Pin Editor/package version, dùng cấu hình test tái lập. |

## 14. Bài tập tự luyện

### Bài 1 — Chọn chế độ test

Phân loại các tình huống sau vào **Edit Mode**, **Play Mode** hoặc **player build**: (A) hàm tính sát thương, (B) công cụ Rename Selection, (C) Rigidbody2D rơi và nảy sau collision, (D) hiệu năng URP trên điện thoại, (E) kiểm tra helper tính chi phí nâng cấp vật phẩm.

### Bài 2 — Thêm NUnit test case

Bổ sung `[TestCase]` cho `DamageRules.HealthAfterHit` với dữ kiện: HP hiện tại 40, max HP 100, sát thương 60, giáp 15. Kỳ vọng HP mới là bao nhiêu? Viết một dòng TestCase đúng thứ tự tham số của bài.

### Bài 3 — Sửa test có shared state

Một class test có `static int hp = 100`. Test A trừ 10 HP, test B kỳ vọng hp = 90 mà không tự khởi tạo. Vì sao cách này sai? Đề xuất tổ chức lại test bằng input của `DamageRules` hoặc `[SetUp]`.

### Bài 4 — Kiểm thử công cụ Editor

Công cụ Prefix Selection được sửa dùng `go.name.Contains(prefix)` thay vì `StartsWith(prefix)`. Với object `My_ENV_Rock` và prefix `ENV_`, expected đúng là gì? Test nào ở mục 7 phát hiện bug?

### Bài 5 — Dọn tài nguyên và CI

Một Edit Mode test tạo 3 GameObject, đổi `Selection.objects`, rồi assertion fail giữa test. Sau đó Test Runner tiếp tục test khác và gặp lựa chọn sai. Hãy nêu cách sửa fixture. Nếu CI không sinh `editmode-results.xml`, có nên báo pipeline “PASS” chỉ vì command không hiển thị lỗi rõ ràng không?

### Gợi ý tự đối chiếu

**Bài 1:** A/B/E là **Edit Mode**; C là **Play Mode**; D cần **player build/thiết bị đích**. Bài kiểm tra tool vẫn cần scope và cleanup để không phá Editor state.

**Bài 2:** sát thương hiệu quả \(60 - 15 = 45\), HP mới \(40-45\) clamp về **0**. TestCase: `[TestCase(40, 100, 60, 15, 0)]`.

**Bài 3:** Test không được phụ thuộc thứ tự chạy hoặc trạng thái static do test khác để lại. Truyền đầy đủ `currentHp` vào hàm cho từng test; nếu dùng fixture state, reset trong `[SetUp]` trước mỗi test.

**Bài 4:** tên mới phải là **`ENV_My_ENV_Rock`** vì prefix chỉ hợp lệ khi nằm **đầu chuỗi**. Test `PrefixInsideName_DoesNotCountAsPrefix` bắt lỗi `Contains`.

**Bài 5:** dùng `[TearDown]` để restore Selection và hủy đúng các object do test tạo, kể cả khi assertion fail; với test sửa scene, dùng sandbox scene/Undo group theo chính sách. **Không** báo PASS nếu CI không tạo results XML; phải kiểm tra test count, failures và Editor log.

## 15. Checklist hoàn thành

- [ ] Unity Test Framework có trong project và Test Runner tìm thấy Edit Mode tests.
- [ ] Mã runtime, mã Editor và test assembly được tách rõ bằng asmdef; `UnityEditor` không vào player build.
- [ ] Test assembly được cấu hình Test Assemblies/Editor platform và tham chiếu đúng dependency.
- [ ] Logic gameplay quan trọng được tách thành hàm có input/output xác định, không bắt buộc scene cho mỗi phép tính.
- [ ] Có `[TestCase]` cho trường hợp chuẩn, ranh giới, input xấu và `[Test]` cho exception khi cần.
- [ ] Assertion kiểm tra expected dựa trên **đặc tả**, không dựa mù quáng vào output hiện tại.
- [ ] Công cụ Editor có lõi xử lý riêng khỏi `EditorWindow.OnGUI` để test trực tiếp.
- [ ] Tool tests kiểm tra chỉ sửa Selection, idempotency, validation và không đụng object ngoài scope.
- [ ] `[SetUp]` tạo dữ liệu cho từng test, `[TearDown]` khôi phục Selection và hủy object test.
- [ ] Test tương tác scene chạy trong môi trường an toàn; không làm dirty scene người dùng mà không được báo trước.
- [ ] Undo, prefab overrides và Prefab Mode có kế hoạch kiểm thử tích hợp riêng.
- [ ] Không dùng Edit Mode tests để thay thế Play Mode physics/lifecycle hoặc đo performance trên player build.
- [ ] Test Runner báo đúng Passed/Failed/Skipped, stack trace và thông tin để tái lập lỗi.
- [ ] CI lưu test XML và Editor log, kiểm tra có chạy đủ test trước khi kết luận PASS.
- [ ] Bộ test chạy độc lập, không phụ thuộc thứ tự, thời gian thực, Random không seed hoặc trạng thái singleton còn sót.

**Kết luận:** Edit Mode test là lớp phòng vệ nhanh cho **logic C# và công cụ Editor** của GAME_UNITY. Khi tách quy tắc ra khỏi MonoBehaviour, cấu hình đúng test assemblies, dùng NUnit assertions có expected rõ và quản lý trạng thái Selection/scene/Undo chặt chẽ, bạn sẽ phát hiện lỗi trước khi mở game hay tạo player build. Nhưng tests xanh trong Editor vẫn phải được bổ sung bằng Play Mode tests và kiểm chứng trên thiết bị đích cho những hệ thống phụ thuộc frame, physics, rendering và audio.
