# Tổ chức assembly definition và ranh giới giữa các module

## 1. Vì sao kiến trúc mã Unity cần ranh giới?

Một dự án Unity ban đầu thường có vài script C# kế thừa `MonoBehaviour`: điều khiển Player, nhặt vật phẩm, cập nhật HUD hoặc phát âm thanh. Khi game lớn hơn, những script này tương tác với nhiều Scene, GameObject, Prefab, hệ thống vật lý, tài nguyên và package bên ngoài. Nếu mã gameplay gọi trực tiếp lớp UI, lớp UI lại gọi ngược gameplay, và tất cả cùng truy cập các singleton dùng chung, mỗi thay đổi nhỏ có thể làm nhiều khu vực phải sửa theo.

Unity có **Assembly Definition** (tệp `.asmdef`) để nhóm script thành những **assembly C#** có danh sách tham chiếu riêng. Đây là công cụ để diễn đạt và thực thi một phần ranh giới biên dịch: module nào được phép biết kiểu dữ liệu của module nào, module nào chỉ chạy trong Editor, và module nào cần package ngoài.

Ví dụ, nếu hệ thống điểm chỉ phát ra “điểm vừa đổi” qua một giao diện ổn định, HUD có thể cập nhật mà không phải tham chiếu lớp quản lý Player. Ngày mai thay HUD TextMeshPro bằng cách hiển thị khác, phần tính điểm không cần biết.

Sau bài này, bạn có thể:

1. Giải thích assembly, `.asmdef` và sự khác nhau giữa ranh giới assembly với namespace/thư mục.
2. Lập sơ đồ phụ thuộc không vòng cho những module Unity như Core, Content, Gameplay, UI và Editor.
3. Tạo và cấu hình các Assembly Definition Reference trong Inspector.
4. Viết ví dụ C# để UI nghe điểm từ gameplay **qua hợp đồng ở Core**, tránh phụ thuộc hai chiều.
5. Chẩn đoán lỗi reference, mã Editor lọt vào build, cyclic dependency và ảnh hưởng khi sửa assembly dùng chung.

Lưu ý phạm vi: `.asmdef` giúp tổ chức mã và quá trình biên dịch; **không tự động** phân tách Scene, tạo hệ thống dependency injection, tối ưu FPS hoặc giải phóng asset. Những việc đó vẫn phải thiết kế và kiểm thử riêng trên thiết bị đích.

## 2. Unity biên dịch script thành assembly như thế nào?

**Assembly** là đơn vị biên dịch .NET chứa các kiểu C# như class, struct và interface. Unity biên dịch script thành assembly để dùng trong Editor và đóng gói mã phù hợp vào bản build.

Khi chưa có `.asmdef`, script runtime thông thường trong `Assets` được biên dịch vào các **predefined assemblies** của Unity, quen thuộc nhất là `Assembly-CSharp`. Các quy tắc đặc biệt dành cho `Editor` và phần mã cũ có thể tạo những assembly mặc định khác. Khi đặt một asset `Game.Gameplay.asmdef` vào thư mục, các script trong phạm vi mà định nghĩa đó quản lý được biên dịch vào assembly `Game.Gameplay` thay vì `Assembly-CSharp`.

| Khái niệm | Ý nghĩa đối với dự án |
| --- | --- |
| `.asmdef` | Tạo một assembly cho các script thuộc phạm vi thư mục; chỉ định tên, references, platforms và các lựa chọn biên dịch. |
| **Assembly Definition References** | Danh sách assembly khác mà assembly hiện tại được phép sử dụng kiểu `public` của chúng. |
| `.asmref` | Cho phép thư mục script ở nơi khác tham gia một assembly **đã có**, thay vì tạo assembly mới. |
| Namespace C# | Tổ chức tên như `SampleGame.Core` và `SampleGame.UI`; **không** cấp quyền tham chiếu giữa các assembly. |
| `public` / `internal` | Quyền truy cập kiểu/thành viên trong C#; một `public` type vẫn cần assembly reference mới được sử dụng từ assembly khác. |
| Precompiled assembly / plugin | DLL bên ngoài được Unity nạp hoặc tham chiếu theo cấu hình plugin và assembly. |

**Ví dụ khác biệt:** hai script cùng khai báo namespace `SampleGame.Gameplay` nhưng nằm dưới hai `.asmdef` khác nhau vẫn thuộc **hai assembly khác nhau**. Ngược lại, các script ở các namespace khác nhau có thể thuộc **cùng một assembly** nếu nằm trong phạm vi của cùng `.asmdef`.

### Lợi ích và giới hạn về tốc độ biên dịch

Khi thay một script trong assembly nhỏ, Unity thường chỉ cần biên dịch lại assembly đó và những assembly phụ thuộc cần thiết, thay vì toàn bộ mã nằm chung một predefined assembly lớn. Đây là một lợi ích đáng kể trong dự án nhiều mã C#.

Tuy nhiên, nếu mọi module đều tham chiếu một `Game.Core` thay đổi liên tục, sửa API trong Core vẫn có thể kéo theo nhiều assembly phải biên dịch lại. Chia quá vụn (mỗi vài class một `.asmdef`) cũng làm tăng công việc quản lý reference mà không tạo lợi ích tương xứng. **Ranh giới nên theo trách nhiệm và mức ổn định của API**, không theo số lượng tệp đơn thuần.

## 3. Xác định các module theo trách nhiệm và chiều phụ thuộc

Một cách chia tham khảo cho game Unity 2D có Player, vật phẩm, điểm và HUD:

| Assembly | Trách nhiệm | Có thể tham chiếu |
| --- | --- | --- |
| `Game.Core` | Interface, quy tắc C# thuần, định danh dùng chung và hợp đồng dữ liệu nhỏ | .NET cơ bản; trong ví dụ không cần `UnityEngine`. |
| `Game.Content` | Định nghĩa tài nguyên, `ScriptableObject` mô tả item, vũ khí, dữ liệu cấu hình | `Game.Core` và Unity Engine. |
| `Game.Gameplay` | `MonoBehaviour` cho Player, trigger, va chạm, trạng thái và quy tắc chơi | `Game.Core`, `Game.Content` và Unity Engine. |
| `Game.UI` | HUD, menu, cách hiển thị và nhận input giao diện | `Game.Core`, Unity Engine và assembly UI cần thiết. |
| `Game.Bootstrap` | Nối các thành phần khi khởi động, điều phối tạo Scene/đối tượng, cung cấp tham chiếu runtime | Những module cần khởi tạo/nối, ví dụ Gameplay và UI. |
| `Game.Editor` | Custom Inspector, công cụ kiểm tra asset và tiện ích soạn game | Assembly được công cụ cần truy cập; chỉ chạy trong Editor. |
| `Game.Core.Tests` | Kiểm thử quy tắc Core tách khỏi Scene | `Game.Core` và test framework. |

Hướng mũi tên dưới đây là **“assembly ở đầu mũi tên tham chiếu assembly ở cuối mũi tên”**:

```mermaid
flowchart TD
    Boot[Game.Bootstrap] --> Gameplay[Game.Gameplay]
    Boot --> UI[Game.UI]
    Gameplay --> Content[Game.Content]
    Gameplay --> Core[Game.Core]
    Content --> Core
    UI --> Core
    Editor[Game.Editor - Editor only] --> Content
    Tests[Game.Core.Tests] --> Core
```

Không có mũi tên từ `Game.Core` tới Gameplay/UI, và không có mũi tên qua lại giữa `Game.Gameplay` với `Game.UI`. Đồ thị tham chiếu assembly phải **không có chu trình**.

Trong thực tế, `Game.UI` còn cần một assembly cung cấp component hiển thị, chẳng hạn `Unity.TextMeshPro` nếu dùng TextMeshPro. Phụ thuộc package phải được khai báo/cấu hình theo API thực tế; không vì muốn sơ đồ gọn mà bỏ một assembly cần để biên dịch.

### Tại sao chọn chiều từ tầng ngoài vào tầng trong?

Core định nghĩa hợp đồng ngắn và ổn định. Gameplay triển khai hành vi theo hợp đồng đó; UI chỉ biết hợp đồng để đọc trạng thái hoặc nhận thông báo. Bootstrap (hay lớp composition) là nơi **biết cả hai phía và nối chúng**. Khi có một cơ chế gameplay mới, UI vẫn có thể hoạt động nếu hợp đồng được giữ; khi thay UI, logic điểm vẫn chạy.

Không nhất thiết phải có đủ bảy assembly cho game rất nhỏ. Có thể khởi đầu với `Game.Runtime`, `Game.Editor` và `Game.Tests`, rồi tách Core/GamePlay/UI khi đã có nhu cầu thật. Sơ đồ trên là một **mẫu minh họa** để học cách quyết định ranh giới.

## 4. Bố trí thư mục và tạo `.asmdef`

Gợi ý tổ chức trong `Assets`:

```text
Assets/
  Game/
    Core/
      Runtime/
        Game.Core.asmdef
        IScoreSource.cs
        ScoreRules.cs
    Content/
      Runtime/
        Game.Content.asmdef
        ItemDefinition.cs
    Gameplay/
      Runtime/
        Game.Gameplay.asmdef
        ScoreController.cs
      Editor/
        Game.Gameplay.Editor.asmdef
    UI/
      Runtime/
        Game.UI.asmdef
        ScoreLabel.cs
    Bootstrap/
      Runtime/
        Game.Bootstrap.asmdef
  Tests/
    EditMode/
      Game.Core.Tests.asmdef
      ScoreRulesTests.cs
```

Tên thư mục `Runtime`/`Editor` là quy ước để người đọc hiểu phạm vi; **asset `.asmdef` và cấu hình Inspector** mới quyết định scripts thuộc assembly nào, compile trên nền tảng nào.

Trong Unity Editor:

1. Tạo các thư mục cần thiết, đặt mã vào đúng nơi dự định.
2. Chọn thư mục chứa script, dùng **Create > Assembly Definition** để tạo tệp `.asmdef`; nhập tên assembly duy nhất, ví dụ `Game.Core`. Giao diện có thể khác giữa các phiên bản Unity.
3. Chọn asset `Game.Content.asmdef` trong Inspector, thêm `Game.Core` vào **Assembly Definition References**.
4. Chọn `Game.Gameplay.asmdef`, tham chiếu `Game.Core` và `Game.Content`.
5. Chọn `Game.UI.asmdef`, tham chiếu `Game.Core`; nếu UI dùng TextMeshPro, cấu hình tham chiếu tới assembly của TextMeshPro và đảm bảo package có sẵn.
6. Chọn `Game.Bootstrap.asmdef`, tham chiếu những module cần nối trong bước khởi tạo, ví dụ `Game.Gameplay` và `Game.UI`.
7. Để các runtime assembly áp dụng cho nền tảng cần phát hành. Với assembly chỉ dùng trong Editor, cấu hình **Include Platforms = Editor** hoặc lựa chọn tương đương của phiên bản đang dùng.
8. Đợi Unity biên dịch lại, kiểm tra Console và sửa reference còn thiếu trước khi viết thêm gameplay.

### Một định nghĩa không tự tham chiếu module khác

Tạo `Game.Gameplay.asmdef` **không** có nghĩa script trong đó tự thấy `ItemDefinition` chỉ vì cùng nằm dưới `Assets/Game`. Nếu `ItemDefinition` thuộc `Game.Content`, Game.Gameplay cần khai báo reference tới Game.Content, đồng thời kiểu cần dùng phải có mức truy cập cho phép, ví dụ `public sealed class ItemDefinition`.

Ngược lại, không nên thêm reference tới mọi assembly chỉ để “hết lỗi compile”. Điều đó có thể phá vỡ ranh giới đã thiết kế và khiến phụ thuộc quay vòng.

### Script nằm dưới `Assembly-CSharp` cần lưu ý gì?

Đây là tình huống hay gặp khi đưa `.asmdef` vào project Unity đang hoạt động:

- Script chưa được một `.asmdef` nào quản lý thường vẫn thuộc predefined assembly như `Assembly-CSharp`.
- Một assembly tùy chỉnh do `.asmdef` tạo **không thể tham chiếu ngược các kiểu chỉ nằm trong `Assembly-CSharp`** theo cách tham chiếu module asmdef thông thường.
- Ngược lại, predefined assemblies thường có thể dùng các asmdef được bật **Auto Referenced**. Tắt Auto Referenced sẽ thay đổi cách predefined assembly truy cập assembly đó, không tự tạo reference từ assembly này sang assembly khác.

Ví dụ `Game.Gameplay` cần `PlayerData` mà `PlayerData` còn nằm trong `Assembly-CSharp`: cách đúng là **chuyển PlayerData tới một assembly phù hợp** (ví dụ Core) rồi tham chiếu Core từ Gameplay, không cố thêm `Assembly-CSharp` làm vòng phụ thuộc.

## 5. Ví dụ C# đầy đủ: Gameplay phát điểm, UI chỉ biết hợp đồng

Ta thực hành một Scene gồm GameObject `GameSession` chứa `ScoreController`, Canvas có TextMeshPro chứa `ScoreLabel`. Khi cộng điểm bằng Context Menu trong Inspector lúc Play, HUD cập nhật. Mục tiêu là chứng minh **Game.UI không tham chiếu Game.Gameplay**.

### 5.1. Core định nghĩa hợp đồng và quy tắc thuần C#

**`IScoreSource.cs`** trong `Game.Core`:

```csharp
using System;

namespace SampleGame.Core
{
    public interface IScoreSource
    {
        int Score { get; }
        event Action<int> ScoreChanged;
    }
}
```

**`ScoreRules.cs`** trong `Game.Core`:

```csharp
namespace SampleGame.Core
{
    public static class ScoreRules
    {
        public static int AddPositive(int current, int amount)
        {
            return amount > 0 ? current + amount : current;
        }
    }
}
```

Hai file chỉ dùng ngôn ngữ C# và thư viện `System`; không khai báo `using UnityEngine;`. Vì vậy ta **có thể** bật tùy chọn **No Engine References** cho `Game.Core.asmdef` nếu toàn bộ Core thực sự không dùng UnityEngine/UnityEditor. Đây không phải yêu cầu bắt buộc cho mọi Core: nếu kiểu Core cần `Vector3` hoặc `ScriptableObject` thì phải cân nhắc lại ranh giới/tùy chọn này.

### 5.2. Gameplay thực thi hợp đồng trên MonoBehaviour

**`ScoreController.cs`** trong `Game.Gameplay`:

```csharp
using System;
using UnityEngine;
using SampleGame.Core;

namespace SampleGame.Gameplay
{
    public sealed class ScoreController : MonoBehaviour, IScoreSource
    {
        public int Score { get; private set; }
        public event Action<int> ScoreChanged;

        public void AddScore(int amount)
        {
            int next = ScoreRules.AddPositive(Score, amount);
            if (next == Score) return;

            Score = next;
            ScoreChanged?.Invoke(Score);
        }

        [ContextMenu("Demo/Add 10 points")]
        private void AddTenForDemo()
        {
            if (Application.isPlaying)
                AddScore(10);
        }
    }
}
```

Ở đây `Game.Gameplay` tham chiếu `Game.Core` để biết `IScoreSource` và `ScoreRules`. `ScoreController` vẫn dùng `MonoBehaviour` vì nó thuộc GameObject. Nơi phát điểm có thể là trigger vật lý 2D, nhiệm vụ hoặc input; ví dụ chỉ đưa lệnh thử vào Context Menu để giữ tập trung ở kiến trúc.

Nếu sản phẩm cần tránh tràn số nguyên ở những giá trị điểm rất lớn, quy tắc cộng điểm có thể bổ sung giới hạn hoặc phép toán có kiểm tra. Prototype hiện tại giả định tổng điểm nằm trong miền hợp lệ của `int`.

### 5.3. UI phụ thuộc vào interface, không phụ thuộc lớp Gameplay

**`ScoreLabel.cs`** trong `Game.UI`:

```csharp
using TMPro;
using UnityEngine;
using SampleGame.Core;

namespace SampleGame.UI
{
    public sealed class ScoreLabel : MonoBehaviour
    {
        [SerializeField] private MonoBehaviour sourceComponent;
        [SerializeField] private TMP_Text scoreText;

        private IScoreSource subscribedSource;

        private void OnEnable()
        {
            Bind(sourceComponent);
        }

        private void OnDisable()
        {
            Unbind();
        }

        // Có thể gọi khi đổi Player/nguồn điểm ở runtime.
        public void SetSource(MonoBehaviour nextSource)
        {
            sourceComponent = nextSource;
            if (isActiveAndEnabled)
                Bind(sourceComponent);
        }

        private void Bind(MonoBehaviour component)
        {
            Unbind();

            subscribedSource = component as IScoreSource;
            if (subscribedSource == null)
            {
                if (scoreText != null) scoreText.text = "Điểm: --";
                Debug.LogWarning(
                    "ScoreLabel cần MonoBehaviour thực thi IScoreSource.",
                    this);
                return;
            }

            subscribedSource.ScoreChanged += Refresh;
            Refresh(subscribedSource.Score); // snapshot khi bắt đầu nghe
        }

        private void Unbind()
        {
            if (subscribedSource == null) return;

            subscribedSource.ScoreChanged -= Refresh;
            subscribedSource = null;
        }

        private void Refresh(int current)
        {
            if (scoreText != null)
                scoreText.text = $"Điểm: {current}";
        }
    }
}
```

Tại sao `[SerializeField] private MonoBehaviour sourceComponent;` thay vì `ScoreController`? Unity không serialize trực tiếp một trường interface kiểu `IScoreSource` bằng Inspector theo cách tham chiếu Component đơn giản ở đây, còn nếu UI khai báo field `ScoreController`, assembly Game.UI phải tham chiếu Game.Gameplay. Dùng một `MonoBehaviour` làm **điểm nối trong Inspector**, rồi kiểm tra `as IScoreSource` lúc runtime, cho phép UI chỉ phụ thuộc `Game.Core`. Trong dự án lớn, lớp Bootstrap hoặc cơ chế composition có thể cung cấp tham chiếu bằng `SetSource` khi Scene được tải.

**Yêu cầu thư viện:** `TMP_Text` thuộc TextMeshPro. Trong project có TextMeshPro, Game.UI phải tham chiếu assembly tương ứng (thường là `Unity.TextMeshPro`). Nếu chưa có package hoặc reference, `using TMPro;` sẽ lỗi compile dù Game.Core/Game.Gameplay đã đúng. Như vậy, một asmdef cần khai báo **cả phụ thuộc nội bộ lẫn phụ thuộc từ package** mà mã thật đang dùng.

### 5.4. Lắp Scene để thử

1. Tạo `Game.Core`, `Game.Gameplay` và `Game.UI` như phần 4; thêm references đúng sơ đồ.
2. Đặt hai file hợp đồng/quy tắc trong `Core/Runtime`, `ScoreController.cs` trong `Gameplay/Runtime` và `ScoreLabel.cs` trong `UI/Runtime`.
3. Tạo GameObject `GameSession` trong Scene và gắn `ScoreController`.
4. Tạo Canvas, thêm TextMeshPro UI text (nhập TMP Essential Resources nếu dự án yêu cầu), gắn `ScoreLabel` lên GameObject phù hợp.
5. Trong Inspector của ScoreLabel, kéo **component ScoreController** vào `Source Component` và TMP text vào `Score Text`. Bản demo này dùng các đối tượng **cùng một Scene** để lưu reference trực tiếp được.
6. Nhấn Play: text hiển thị `Điểm: 0`. Trên component ScoreController trong Inspector, chạy `Demo/Add 10 points` hai lần: text lần lượt `Điểm: 10`, `Điểm: 20`.
7. Tắt GameObject chứa ScoreLabel, cộng thêm 10 điểm và bật lại: UI đọc snapshot và hiện `Điểm: 30`. Lặp lại bật/tắt nhiều lần để kiểm tra không đăng ký event trùng.

Không thêm namespace hoặc reference từ Game.UI sang Game.Gameplay trong ví dụ này. Nhờ hợp đồng `IScoreSource`, một lớp ScoreController mới có thể thay thế lớp cũ miễn vẫn thực thi interface và được cấp vào UI.

### 5.5. Nếu UI ở Scene additive thì sao?

Một Scene `GameplayUI` được nạp riêng thường **không có sẵn reference trong asset của nó** tới GameObject runtime ở một Scene gameplay khác. Khi đó, lớp composition hoặc hệ thống điều phối sau khi nạp hai Scene cần lấy nguồn và gọi `ScoreLabel.SetSource(scoreController)` tại runtime, rồi quản lý lúc đổi Player, unload Scene và hủy đăng ký event.

Đây là vấn đề **nối các instance qua ranh giới Scene**, không phải vấn đề tham chiếu assembly: thư viện Game.UI có thể biên dịch hoàn hảo nhưng UI vẫn báo thiếu nguồn nếu không ai cấp nguồn khi chạy.

## 6. ScriptableObject và asset cũng cần ranh giới module

Các asset định nghĩa dữ liệu (vật phẩm, vũ khí, config âm thanh) thường ở `Game.Content`, ví dụ:

**`ItemDefinition.cs`** trong `Game.Content`:

```csharp
using UnityEngine;

namespace SampleGame.Content
{
    [CreateAssetMenu(
        fileName = "Item_New",
        menuName = "Game Data/Item")]
    public sealed class ItemDefinition : ScriptableObject
    {
        [SerializeField] private string itemId;
        [SerializeField, Min(0)] private int points;

        public string ItemId => itemId;
        public int Points => points;
    }
}
```

Game.Gameplay có thể tham chiếu Game.Content để xử lý item và cập nhật điểm; UI thường chỉ cần snapshot/notification của điểm chứ không cần biết lớp `ItemDefinition`. Nếu UI cần hiển thị tên/icon vật phẩm, cân nhắc để UI nhận một **view model/hợp đồng trình bày** từ Core hoặc chủ đích thêm reference tới Content. Cả hai đều là lựa chọn thiết kế hợp lệ; điều cần tránh là dependency phát sinh tùy tiện và kéo theo cả hệ thống gameplay vào UI.

Chia assembly **không tách vật lý các asset theo vòng đời tải**. `ScriptableObject`, Sprite, AudioClip và Prefab vẫn cần được tham chiếu/đóng gói và giải phóng bằng cơ chế Unity/Addressables đang dùng. Không suy rằng đặt hai asset vào hai assembly khác nhau sẽ tự động giảm memory hoặc thời gian tải.

## 7. Assembly Editor, Tests và package bên ngoài

### 7.1. Cô lập code chỉ dùng trong Editor

Custom Inspector, menu biên tập, `AssetDatabase` và phần lớn API trong namespace `UnityEditor` không chạy trong Player build. Hãy tạo assembly Editor riêng, chẳng hạn `Game.Gameplay.Editor.asmdef` ở `Gameplay/Editor` với:

- **Include Platforms: Editor** (hoặc cấu hình nền tảng chỉ Editor tương đương).
- Assembly references tới module runtime cần kiểm tra hoặc mở rộng, ví dụ `Game.Gameplay` và `Game.Content`.
- Script dùng `using UnityEditor;` chỉ nằm ở assembly được cấu hình cho Editor.

Không chỉ dựa vào tên thư mục `Editor` khi đã dùng assembly definition: hãy kiểm tra **asmdef thực sự đang quản lý file** và cấu hình platform. Mã Editor không được vô tình biên dịch cùng runtime assembly chỉ vì đặt dưới một cây thư mục có tên “Editor”. Dùng `#if UNITY_EDITOR` có thể là giải pháp cục bộ cho đoạn nhỏ, nhưng với công cụ biên tập dài hạn, tách Editor assembly thường rõ ràng và dễ kiểm soát hơn.

### 7.2. Assembly kiểm thử riêng

Unity Test Framework hỗ trợ kiểm thử Edit Mode và Play Mode. Với quy tắc C# thuần trong Core, một test Edit Mode có thể kiểm tra nhanh mà không dựng Scene.

**`ScoreRulesTests.cs`** trong `Game.Core.Tests`:

```csharp
using NUnit.Framework;
using SampleGame.Core;

public sealed class ScoreRulesTests
{
    [Test]
    public void AddPositive_IgnoresNegativeAmount()
    {
        Assert.AreEqual(10, ScoreRules.AddPositive(10, -3));
    }

    [Test]
    public void AddPositive_IncreasesScore()
    {
        Assert.AreEqual(13, ScoreRules.AddPositive(10, 3));
    }
}
```

Trong Inspector của `Game.Core.Tests.asmdef`, bật chế độ **Test Assemblies** hoặc cấu hình dành cho test tương ứng của phiên bản Unity/Test Framework; thêm reference `Game.Core` và các reference test framework theo yêu cầu của Unity. Đặt Edit Mode tests chỉ chạy trên môi trường cần thiết. Nếu test cần kiểm tra `MonoBehaviour`, vật lý hoặc Scene, hãy dùng Play Mode tests và setup/teardown tài nguyên phù hợp; đừng làm Core phụ thuộc Gameplay chỉ để test dễ hơn.

Khi chuyển code sang asmdef, các test trước đây ở predefined assemblies có thể cần cập nhật references; quan sát Console và cửa sổ Test Runner thay vì cho rằng Test Framework tự thấy mọi kiểu trong project.

### 7.3. Tham chiếu package và DLL bên ngoài

Một module dùng API của Input System, TextMeshPro, Addressables hoặc DLL bên ngoài cần **assembly chứa API đó** có mặt khi biên dịch. Các package thường đi kèm asmdef riêng; tên package trong Package Manager và tên assembly cần tham chiếu có thể khác nhau.

Trong Inspector của asmdef, các tùy chọn thường gặp gồm:

| Tùy chọn | Ý nghĩa thực tế |
| --- | --- |
| **Assembly Definition References** | Chọn các asmdef khác mà mã hiện tại được dùng. |
| **Auto Referenced** | Ảnh hưởng việc predefined assemblies tự tham chiếu assembly này; không thay thế explicit references giữa các asmdef. |
| **Override References** / precompiled references | Cho phép chỉ định các DLL đã biên dịch mà assembly cần tham chiếu, tùy cấu hình plugin. |
| **No Engine References** | Không tự thêm các tham chiếu Unity Engine thông thường; phù hợp khi assembly chỉ có C#/.NET và thật sự không dùng Unity API. |
| **Define Constraints** | Điều kiện symbol để assembly được biên dịch trong cấu hình phù hợp. |
| **Version Defines** | Tạo symbol theo phiên bản Unity/package/assembly để viết mã tích hợp có điều kiện. |
| **Include/Exclude Platforms** | Giới hạn assembly được biên dịch cho Editor hoặc những nền tảng được hỗ trợ. |

Không nên dùng mọi tùy chọn ngay khi tạo asmdef đầu tiên. Bắt đầu bằng **tên, references và platforms**, rồi thêm điều kiện version/define chỉ khi có package tùy chọn hoặc nhu cầu hỗ trợ nhiều phiên bản Unity. Nếu dùng `Version Defines`/`Define Constraints`, cần thử cả khi điều kiện **đúng và sai**, vì mã có thể bị loại khỏi build một cách khó nhận biết.

## 8. Assembly Definition Reference (`.asmref`) dùng khi nào?

`.asmref` **không** tạo một assembly mới. Nó chỉ định rằng script trong một thư mục khác sẽ được biên dịch chung với assembly đã có `.asmdef`. Điều này hữu ích khi dự án có mã cùng trách nhiệm nhưng không nằm gọn trong một nhánh thư mục.

Ví dụ một project có thư mục `Assets/Features/Combat/SharedRules` nhưng các script quy tắc đó cần thuộc `Game.Core` thay vì tạo `CombatRules` riêng. Có thể tạo **Assembly Definition Reference** trong thư mục đó, chọn target là `Game.Core`, rồi kiểm tra các script được gán vào đúng assembly.

Cần phân biệt:

- **Assembly Definition References trong Inspector asmdef:** A **dùng** kiểu của B; A và B vẫn là hai assembly khác nhau.
- **Asset `.asmref`:** script ở một vị trí khác **tham gia trực tiếp** assembly B; không tồn tại assembly thứ hai cho thư mục đó.

Không dùng `.asmref` như cách che một module có ranh giới sai. Nếu script gameplay đòi hỏi truy cập UI, chuyển cả script đó vào UI chỉ để qua lỗi compile có thể làm kiến trúc khó hiểu hơn. Hãy xem lại trách nhiệm và hợp đồng trước khi đổi assembly sở hữu.

## 9. Cách phá vòng phụ thuộc mà vẫn cho các module giao tiếp

### Ví dụ phụ thuộc vòng

Một thiết kế thiếu ranh giới:

```text
Game.Gameplay -> Game.UI       (Gameplay gọi Hud.ShowDamage)
Game.UI       -> Game.Gameplay (HUD đọc PlayerHealth)
```

Hai assembly không thể khai báo tham chiếu vòng như trên để biên dịch thành công. Đổi namespace hoặc đổi tên folder **không giải quyết** vì dependency thực vẫn tồn tại.

### Cách tách bằng hợp đồng

```text
Game.Gameplay -> Game.Core      (triển khai IHealthSource)
Game.UI       -> Game.Core      (lắng nghe IHealthSource)
Game.Bootstrap -> Game.Gameplay
Game.Bootstrap -> Game.UI       (nối hai instance)
```

Gameplay có thể phát `HealthChanged(current, max)`; UI nhận event và vẽ thanh máu. Tại runtime, bootstrap cấp một instance đáp ứng `IHealthSource` cho HUD. Nếu cần thay hình ảnh/âm thanh khi Player mất máu, một subscriber chuyên trách thực hiện phản hồi đó; `PlayerHealth` chỉ chịu trách nhiệm cập nhật dữ liệu và phát sự kiện.

**Quy tắc quyết định nơi đặt interface:** đặt hợp đồng trong module đủ ổn định và được cả hai phía phép tham chiếu. Tránh dồn tất cả class, DTO, sự kiện và utility vào Core chỉ để “ai cũng dùng được”, vì Core quá lớn lại trở thành trung tâm thay đổi kéo theo biên dịch lại mọi nơi.

### Giao tiếp khi một module tạm không có mặt

UI có thể bị dỡ khi chuyển Scene; Player có thể bị hủy lúc respawn. Vì vậy sau khi nối qua interface/event, vẫn phải quản lý vòng đời: đăng ký trong `OnEnable`, hủy trong `OnDisable` khi chỉ cần lắng nghe lúc active; cấp nguồn mới sau khi Scene load; hiển thị snapshot hiện tại ngay khi đăng ký. Ranh giới assembly không tự gỡ delegate C# hay tự giải quyết tham chiếu đã bị Unity hủy.

## 10. Lộ trình chuyển một dự án đang có sang asmdef

Việc chia assembly trong project có nhiều script nên làm từng bước nhỏ, có cách kiểm chứng:

1. **Vẽ phụ thuộc hiện tại:** xác định nhóm script Core, gameplay, UI, data và Editor. Đánh dấu những lớp hiện đang gọi qua lại; xem đâu là hợp đồng chung ổn định.
2. **Tạo một assembly nền nhỏ:** chuyển một nhóm C# thuần sang `Game.Core`. Giữ API rõ ràng, không kéo `UnityEngine` vào chỉ để thuận tiện.
3. **Tách data và gameplay:** đưa `ScriptableObject` vào Content, `MonoBehaviour` gameplay vào Gameplay; thêm references theo đúng chiều. Không sửa cơ chế game khi không cần thiết.
4. **Tách UI và tạo nơi nối:** thay phụ thuộc trực tiếp từ UI đến Gameplay bằng interface/event hoặc một DTO trình bày; đặt code nối ở Bootstrap/Scene composition.
5. **Tách Editor và Tests:** đặt chúng vào assembly chuyên dụng, giới hạn Editor platform, cấu hình test đúng framework.
6. **Biên dịch và chạy hành vi đại diện:** mở Scene gameplay, nhặt item, cập nhật HUD, chuyển Scene, chạy build và kiểm tra script/asset references còn hợp lệ.
7. **Đo lại khi cần:** ghi thời gian biên dịch sau các thay đổi thường gặp; với bản build, đo FPS, tải Scene, bộ nhớ và GC trên thiết bị đích nếu có thay đổi đáng kể đến asset hoặc mã runtime.

Khi di chuyển tệp script Unity, hãy bảo đảm **metadata/GUID của asset script** được giữ theo cách thao tác trong Editor hoặc quản lý phiên bản; nếu tạo script mới rồi xóa file cũ mà mất liên kết, các Component trên Prefab/Scene có thể hiện `Missing Script`. Đưa C# vào assembly khác cũng có thể ảnh hưởng cách Unity resolve một số serialized managed types; kiểm tra dữ liệu Inspector/Prefab thực tế.

Không cần giải quyết mọi vấn đề kiến trúc trước khi game chạy lại. Sau mỗi bước, dừng ở trạng thái biên dịch thành công và các chức năng tối thiểu còn hoạt động, rồi mới tiếp tục tách module khác.

## 11. Lỗi thường gặp với assembly definition

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `CS0246`: không tìm thấy kiểu dù file tồn tại | Assembly hiện tại chưa reference assembly chứa kiểu; hoặc kiểu không `public` | Xác định assembly sở hữu, thêm đúng reference, xem access modifier. |
| Mã Gameplay muốn dùng kiểu trong `Assembly-CSharp` | Script chia sẻ chưa được chuyển ra asmdef phù hợp | Chuyển kiểu sang Core/Content thích hợp thay vì cố tham chiếu ngược predefined assembly. |
| Unity báo **cyclic assembly references** | Hai hoặc nhiều asmdef phụ thuộc vòng | Vẽ đường references; đưa hợp đồng vào assembly thấp hơn và nối ở Bootstrap. |
| Namespace đúng nhưng vẫn không compile | Namespace không thay thế quyền truy cập assembly | Kiểm tra `.asmdef` và `public`/`internal`. |
| `UnityEditor` không có trong Player build | Mã Editor nằm trong runtime assembly hoặc platform filter sai | Chuyển sang Editor-only asmdef, kiểm tra Include Platforms. |
| `TMPro` hoặc Input System không tìm thấy | Thiếu package, asmdef reference hoặc version/define condition | Kiểm tra package đã cài, tên assembly và cấu hình tham chiếu/điều kiện. |
| Hai file `.asmdef` có cùng assembly name | Tên assembly trùng gây xung đột | Đặt tên duy nhất, cập nhật references có liên quan. |
| Test Runner không thấy test hoặc test không compile | Test asmdef thiếu framework/reference hoặc thiết lập nền tảng sai | Cấu hình Test Assemblies, reference đến module cần test và test framework. |
| Sau khi đổi folder, Prefab báo `Missing Script` | GUID metadata bị thay hoặc serialized type không resolve | Giữ file `.meta` khi move; kiểm tra script trên Prefab/Scene và thay đổi API. |
| Tắt `Auto Referenced` làm script cũ không thấy kiểu | Script trong predefined assembly không còn tự tham chiếu asmdef | Xem quyết định Auto Referenced; di chuyển script cũ vào asmdef có explicit references nếu hợp lý. |
| Sau khi tách nhiều asmdef, thời gian compile không cải thiện | Core quá rộng hoặc nhiều reference lan truyền | Đo đúng thao tác sửa, phân tích dependency graph trước khi chia nhỏ hơn. |
| Build có lỗi dù Editor chạy được | Assembly bị exclude khỏi nền tảng, symbol/define khác hoặc Editor API lọt runtime | Kiểm tra Include/Exclude Platforms, Define Constraints, asmdef và log build. |

### Cách xác minh một lỗi reference theo thứ tự

Khi Console báo `The type or namespace name ... could not be found`:

1. Tìm **script khai báo kiểu**, xác định `.asmdef` gần nhất quản lý script đó hoặc predefined assembly nếu không có asmdef.
2. Tìm assembly đang **dùng** kiểu, kiểm tra nó có reference đúng assembly sở hữu không.
3. Kiểm tra kiểu có `public` khi cần dùng từ assembly khác và có namespace phù hợp trong `using` không.
4. Nếu là package/DLL, xem package thực sự có mặt và precompiled assembly được Unity cho phép tham chiếu không.
5. Chỉ sau khi hiểu phụ thuộc mới quyết định thêm reference hay chuyển một hợp đồng sang Core; tránh thêm tham chiếu hai chiều.

Đừng xóa `Library` hoặc tái tạo toàn bộ project như phản xạ đầu tiên khi lỗi chỉ là thiếu reference. Những thao tác đó mất thời gian, trong khi lỗi kiến trúc vẫn giữ nguyên.

## 12. Bài tập: tổ chức game bắn đạn theo module

Giả sử project Unity có các lớp:

- `WeaponDefinition` (ScriptableObject mô tả sát thương, cooldown, Sprite/AudioClip);
- `PlayerShoot` và `Projectile` (MonoBehaviour xử lý input, spawn và vật lý);
- `AmmoHud` (TextMeshPro hiển thị số đạn);
- `AudioSettingsTool` (công cụ Editor kiểm tra cấu hình âm thanh);
- `WeaponBalanceTests` (kiểm thử quy tắc sát thương/cooldown).

**Yêu cầu:**

1. Phân các lớp vào Core, Content, Gameplay, UI, Editor và Tests; có thể đề xuất thêm lớp hợp đồng/điều phối khi cần.
2. Vẽ sơ đồ reference có hướng, không vòng. Chỉ rõ một đường kết nối khiến `AmmoHud` nhận số đạn mà không cần Game.UI tham chiếu toàn bộ Game.Gameplay.
3. Đề xuất các `.asmdef` cần tạo, chỉ ra assembly nào phải **Editor-only** và assembly nào dùng Test Framework.
4. Mô tả chuyện gì xảy ra khi `WeaponDefinition` đổi từ sát thương 10 sang 12: phần nào cần đọc asset mới, phần nào giữ trạng thái runtime riêng.
5. Nêu tối thiểu bốn ca kiểm thử: build Player, HUD cập nhật, tool Editor không lọt build, test quy tắc chạy được.

### Gợi ý tự đối chiếu

Một lời giải hợp lý đặt `WeaponDefinition` ở Content, hành vi bắn/đạn ở Gameplay, HUD ở UI, công cụ ở Editor, phép tính thuần và interface dữ liệu đạn ở Core. Gameplay triển khai nguồn đạn, UI lắng nghe interface; Bootstrap hoặc bước bind runtime cấp nguồn. Editor assembly chỉ Include Platforms = Editor, test assembly tham chiếu Core và test framework. Nếu Projectile cần vật lý Unity, đừng ép mã MonoBehaviour vào một assembly Core được đánh dấu No Engine References.

Thay số sát thương trong asset có thể ảnh hưởng các hành vi đọc định nghĩa đó, nhưng không nên tự thay **máu hiện tại** của kẻ địch hoặc **số đạn hiện có** nếu hai trạng thái này được thiết kế riêng. Cần kiểm chứng tương tác thật và tài nguyên đã đóng gói trong build, chứ không kết luận chỉ từ việc mọi assembly đã compile.

## 13. Checklist trước khi đưa kiến trúc vào dự án thật

| Câu hỏi tự kiểm | Dấu hiệu đạt |
| --- | --- |
| Mỗi assembly có trách nhiệm rõ không? | Có thể giải thích bằng một câu module sở hữu loại mã nào. |
| Dependency graph có chu trình không? | Không có A → B → A hay vòng dài hơn. |
| Core có giữ API gọn và ổn định không? | Không chứa lớp UI/MonoBehaviour chỉ để các module khác truy cập tiện hơn. |
| UI và gameplay giao tiếp thế nào? | Có interface/event/dữ liệu rõ ràng và nơi bind instance runtime. |
| Script Editor và test được cô lập không? | Có assembly/cấu hình dành riêng và Player build không chứa mã Editor. |
| Prefab, Scene, ScriptableObject còn đúng không? | Không mất script, reference serialized hoặc dữ liệu cấu hình sau khi chuyển file/asmdef. |
| Reference package cần thiết đã khai báo không? | Compile trong Editor và build trên các nền tảng mục tiêu. |
| Có bằng chứng thực nghiệm không? | Chạy ca gameplay đại diện, test, đo biên dịch và đo hiệu năng khi cần. |

Assembly Definition mang lại **ranh giới biên dịch và tham chiếu** cho mã C# của Unity. Hiệu quả kiến trúc đến từ cách đặt trách nhiệm và hướng phụ thuộc: Core cung cấp hợp đồng, Gameplay/Content thực thi dữ liệu và hành vi, UI trình bày, Bootstrap nối các đối tượng, Editor/Tests có môi trường riêng. Khi các module giao tiếp bằng hợp đồng rõ ràng và chỉ tham chiếu theo một chiều, việc thêm Scene, Prefab, hệ thống âm thanh, vật lý hoặc cách hiển thị mới trở nên dễ kiểm soát hơn; quá trình phát hành và kiểm thử trên thiết bị đích cũng có ranh giới trách nhiệm để truy vết lỗi.
