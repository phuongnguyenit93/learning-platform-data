# Quản lý stripping, reflection và mã cần được bảo toàn

Một trò chơi Unity chạy đúng trong Editor nhưng lỗi trên Android IL2CPP: bộ lưu tiến trình không tìm được class từ tên chuỗi, SDK báo `MissingMethodException`, hoặc một JSON serializer không tạo được đối tượng. Không phải lúc nào lỗi cũng đến từ cùng nguyên nhân: **managed stripping có thể loại type/member**, **IL2CPP AOT có thể thiếu một biến thể generic**, còn **asset hoặc native plugin** có thể chưa được đóng gói. Giảm Managed Stripping Level chưa chắc giải quyết cả ba.

Bài thuộc chương **Build và đóng gói** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene/GameObject/prefab, viết C# và MonoBehaviour, tích hợp tài nguyên/dịch vụ và đo trên thiết bị đích. Mục tiêu là giữ **đúng mã cần cho runtime**, kiểm tra những đường gọi gián tiếp mà compiler khó nhận thấy, và tránh tăng kích thước Player chỉ vì bảo toàn nguyên một thư viện.

Ví dụ xuyên suốt là một game có **rule tính điểm được tạo qua tên class từ cấu hình**. Mã minh họa giả định Unity hiện đại với `UnityEngine.Scripting.Preserve`, `UnityLinker` và IL2CPP; tên setting/cách linker xử lý có thể thay đổi theo **Unity version, package, platform và scripting backend**. Cần kiểm tra đúng cấu hình dự án khi triển khai.

**Sau bài học, bạn có thể:**

- Phân biệt **UnityLinker managed stripping**, **IL2CPP AOT/generic specialization**, **asset stripping** và **native linking**.
- Tìm các đường phụ thuộc động qua `Type.GetType`, `Activator.CreateInstance`, `MethodInfo.Invoke`, serializer, SDK và DI container.
- Dùng `[Preserve]`, `link.xml` và kiến trúc đăng ký tĩnh để giữ code một cách có chủ đích.
- Viết Player smoke probe chứng minh một type được tạo và method được gọi đúng sau khi build.
- Lập ma trận test Editor/Player, Mono/IL2CPP, stripping levels, Windows/Android/iOS và content cũ.
- Đo build size, startup, memory/frame time và kiểm tra hồi quy khi nâng Unity hoặc SDK.

## 1. Stripping là gì và không phải là gì?

**Managed code stripping** là bước linker xác định phần managed code cần tồn tại trong Player rồi loại những phần được coi là không được sử dụng. Có method trong source, DLL hoặc assembly đã được import **không bảo đảm** method ấy còn trong output khi không có đường tham chiếu/giữ mã phù hợp.

Ví dụ, lời gọi trực tiếp:

```csharp
int result = ScoreMath.ApplyBonus(10);
```

thường dễ được hệ phân tích dependency phát hiện. Nhưng nếu game dùng:

```csharp
Type ruleType = Type.GetType(
    "Learning.Stripping.DoubleRewardRule, Game.BuildRuntime");
object rule = Activator.CreateInstance(ruleType);
```

thì linker **không thể đoán an toàn mọi giá trị chuỗi có thể tới từ mạng, JSON hoặc ScriptableObject**. Type, constructor hoặc member truy cập qua reflection có nguy cơ bị loại nếu không có root/preservation phù hợp.

| Cơ chế | Công việc | Ví dụ lỗi |
| --- | --- | --- |
| **Managed code stripping / UnityLinker** | Loại managed types/members không được xác định là cần. | Reflection không tìm thấy class/constructor/method. |
| **IL2CPP AOT** | Chuyển IL sang C++ rồi build mã native trước runtime. | Một đường generic tạo động không có native instantiation cần thiết. |
| **Asset dependency/packaging** | Đưa scene, texture, prefab, Addressables/AssetBundles vào build/content. | Asset key hoặc prefab không có trên Player. |
| **Native plugins/linker** | Đóng gói AAR, framework, DLL, symbol và ABI. | `DllNotFoundException`, missing native symbols. |
| **Nén/đóng gói Player** | Tạo APK/AAB/IPA/desktop output. | Download size khác installed size và runtime memory. |

**Đừng thay một loại lỗi bằng một giả thuyết khác.** Giữ type bằng `link.xml` không tạo asset bị thiếu; bảo toàn managed method không tự thêm native library hoặc mọi tổ hợp generic IL2CPP; cũng không sửa được save data schema bị đổi.

## 2. Nhìn pipeline build theo đúng giai đoạn

```mermaid
flowchart TD
    A["Scripts, asmdef, packages"] --> B["C# compile → managed assemblies"]
    R["Roots + [Preserve] + link.xml + engine serialization"] --> C["UnityLinker / managed stripping"]
    B --> C
    C --> D["Managed code sau stripping"]
    D --> E{"Scripting backend"}
    E -->|IL2CPP| F["IL2CPP + native compiler/linker"]
    E -->|Mono khi được hỗ trợ| G["Mono Player runtime"]
    F --> H["Build package + scenes/assets/native plugins"]
    G --> H
    H --> I["Player trên thiết bị thật"]
    I --> J["Smoke tests + logs + profiling"]
```

Sơ đồ là mô hình tư duy, không mô tả chi tiết tuyệt đối mọi Unity version. **Root** có thể đến từ tham chiếu C# tĩnh, các script/serialization được Unity xác định phải giữ, cấu hình linker, attribute và những pattern mà công cụ nhận diện. Một class public hoặc một implementation của interface **không tự động là root cho mọi method**.

Khi có lỗi, hỏi tuần tự:

1. **Mã có được compile vào runtime assembly của build target không?** Hay bị `#if UNITY_EDITOR` hoặc platform filter loại?
2. **Type/member có được linker giữ không?** Có root, `[Preserve]` hoặc `link.xml` đúng scope?
3. **IL2CPP có mã native để thực thi đường gọi không?** Đặc biệt khi reflection chọn generic types ở runtime.
4. **Asset/native/plugin có thật trong Player không?** Nếu không, đó là tầng đóng gói khác.

## 3. Các đường gọi động dễ gặp trong dự án Unity

| Đường gọi | Ví dụ | Thứ cần kiểm tra |
| --- | --- | --- |
| **Type bằng chuỗi** | `Type.GetType("Namespace.Rule, Assembly")`. | Namespace/assembly đúng, type còn trong Player. |
| **Constructor phản chiếu** | `Activator.CreateInstance(type)`. | Constructor đúng visibility/chữ ký và được giữ. |
| **MethodInfo.Invoke** | Gọi method có tên từ metadata/config. | Đúng overload/BindingFlags; method còn. |
| **Quét attributes** | DI/command registry quét assemblies rồi tạo handler. | Type, attribute và method cần dùng không mất. |
| **Serializer reflection** | Đọc property/field/private ctor. | Library/AOT rules, fields và metadata cần giữ. |
| **UnityEvent / serialized callback** | Event lưu method name trong scene/prefab. | Đường serialized reference được Unity nhận diện và gọi đúng trên Player. |
| **SDK native callback** | Android/iOS code gọi C# delegate. | AOT callback attributes, lifetime, thread và native linking. |
| **Content tải ngoài** | Prefab Addressables hoặc dữ liệu server nêu tên type. | Client đã có code; content catalog và schema tương thích. |

Không phải **mọi** reflection đều bị strip; một số patterns được linker nhận diện và engine có thể root các type từ nội dung serialized. Nhưng một code path thành công trong Editor **không chứng minh** nó được giữ sau stripping ở Player.

### Một lựa chọn tốt hơn reflection khi tập type hữu hạn

Nếu chỉ có vài rule được biết trước, registry tĩnh thường dễ kiểm thử và tránh phụ thuộc vào string tên assembly:

```csharp
// Ví dụ thiết kế khi đã có các concrete rule types:
var factories = new Dictionary<string, Func<IRewardRule>>
{
    ["double"] = () => new DoubleRewardRule(),
    ["bonus"] = () => new BonusRewardRule()
};
```

Mẫu này **minh họa một đoạn mã**, cần namespace `System`/`System.Collections.Generic` và concrete types ở mục 5. Vì có lời gọi constructor trực tiếp, compiler và linker có thể thấy dependency. Nếu trò chơi thật cần tải implementation mới từ cấu hình mà client chưa biết, hãy dùng **registry/allowlist và cơ chế phát hành client tương thích**, không tùy ý gọi mọi type name do server gửi.

## 4. Triệu chứng trên Player: chẩn đoán trước khi bảo toàn

| Triệu chứng | Giả thuyết khả dĩ | Bước tiếp theo |
| --- | --- | --- |
| `Type.GetType` trả null | Tên namespace/assembly sai, type không thuộc build hoặc bị strip. | So tên thực của runtime asmdef, platform filters, preservation. |
| Type có nhưng `GetConstructor` trả null | Constructor sai visibility/chữ ký hoặc không còn. | Kiểm tra signature, bảo toàn đúng ctor. |
| `GetMethod` trả null | Member sai tên/overload/BindingFlags hoặc bị loại. | Kiểm tra API/chữ ký và preserve member. |
| `MissingMethodException` trong serializer/DI | Constructor/method thiếu hoặc API package đã đổi. | Lấy Player stack trace và kiểm tra từng member. |
| Lỗi generic reflect chỉ trên IL2CPP | AOT không tạo closed generic cần dùng. | Đăng ký/generate typed code và test trên IL2CPP. |
| `DllNotFoundException`, native symbol thiếu | Plugin sai ABI/platform hoặc không được link. | Plugin import settings, AAR/Gradle, iOS framework. |
| Addressables key/prefab không có | Content/catalog/asset dependencies lỗi. | Kiểm tra build content, **không sửa bằng link.xml**. |

**Một build IL2CPP lỗi còn Editor đúng chưa đủ kết luận stripping.** IL2CPP khác ở AOT, native toolchain, runtime và platform; Player khác Editor ở assets, define symbols và lifecycle. Mỗi phép sửa cần **minimal reproduction**, logs và một bản Player build lại để xác nhận.

## 5. [Preserve]: khai báo type/constructor/method cần tồn tại

`UnityEngine.Scripting.PreserveAttribute` là một phương tiện cho UnityLinker biết những thành phần mã cần giữ. **Scope của attribute phụ thuộc vị trí đặt**. Đánh dấu type không mặc nhiên chứng minh toàn bộ methods/fields và mọi generic specialization sẽ được bảo toàn; khi tạo object và gọi member theo reflection, nên đánh dấu đúng member cần thiết hoặc dùng quy tắc `link.xml`.

Tạo file runtime **`RuleDefinitions.cs`** trong assembly definition có tên **`Game.BuildRuntime`**:

```csharp
using UnityEngine.Scripting;

namespace Learning.Stripping
{
    public interface IRewardRule
    {
        int Apply(int basePoints);
    }

    // Rule A chỉ được tạo qua string và reflection trong lab.
    [Preserve]
    public sealed class DoubleRewardRule : IRewardRule
    {
        [Preserve]
        public DoubleRewardRule() {}

        [Preserve]
        public int Apply(int basePoints)
        {
            return checked(basePoints * 2);
        }
    }

    // Rule B được bảo toàn bằng link.xml ở mục 6.
    // Không tạo trực tiếp từ gameplay trong phép thử reflection.
    public sealed class BonusRewardRule : IRewardRule
    {
        public BonusRewardRule() {}

        public int Apply(int basePoints)
        {
            return checked(basePoints + 5);
        }
    }
}
```

Với điểm đầu vào **10**, `DoubleRewardRule.Apply` phải cho **20**; `BonusRewardRule.Apply` phải cho **15**. Việc class có mặt trong cùng source file không tự làm nó được giữ toàn bộ. Nếu tình cờ có nơi khác gọi `new BonusRewardRule()`, test “chỉ dùng qua reflection” đã mất tính cô lập.

### Khi nào không nên rải Preserve khắp dự án?

- Nếu game có thể gọi trực tiếp registry tĩnh và không cần reflection, trước tiên giảm nhu cầu truy cập động.
- Nếu một SDK do bên thứ ba quản lý, tránh chỉnh trực tiếp mã package/cache; dùng file preservation hoặc hướng dẫn chính thức.
- Không đánh dấu toàn bộ hierarchy khi chỉ một constructor và vài methods cần chạy.
- Nếu lỗi xuất phát từ IL2CPP AOT, plugin native, data schema hoặc asset, nhiều attribute hơn không giúp.
- Giữ lại comment/test giải thích **vì sao** một member cần được preserve để không bị xóa nhầm khi refactor.

## 6. link.xml: giữ mã mà không sửa source của thư viện

UnityLinker đọc các quy tắc từ file **`link.xml`** được đặt ở nơi Unity hỗ trợ, ví dụ **`Assets/link.xml`**. File dùng tên **managed assembly** và **type đầy đủ có namespace**, không dùng tên thư mục hay tên package làm thay thế.

Ví dụ `BonusRewardRule` chỉ được tạo từ tên string; tạo **`Assets/link.xml`** với:

```xml
<linker>
  <assembly fullname="Game.BuildRuntime">
    <type fullname="Learning.Stripping.BonusRewardRule"
          preserve="all" />
  </assembly>
</linker>
```

**Ý nghĩa:** giữ các members của **một type nhỏ** trong runtime assembly `Game.BuildRuntime`. Nếu không có assembly definition và script thuộc `Assembly-CSharp` thì phải sửa tên assembly cho đúng; **không chép nguyên một tên mẫu vào project khác mà không kiểm chứng**.

| Chiến lược | Khi dùng | Đánh đổi |
| --- | --- | --- |
| `[Preserve]` trên member riêng | Source thuộc sở hữu dự án, biết rõ constructor/method cần dùng. | Phải theo dõi khi đổi API. |
| `link.xml` giữ một type `preserve="all"` | SDK/serializer cần các members của một type. | Có thể giữ thừa members nếu type lớn. |
| `link.xml` giữ member được chỉ định | Đã biết chính xác chữ ký/overload và có Player tests. | Dễ quên constructor hoặc methods gọi gián tiếp. |
| Giữ cả assembly | Chẩn đoán tạm thời hoặc SDK có yêu cầu được chứng minh. | Tăng code footprint, giảm ích lợi stripping, không nên mặc định. |

Một mẫu **minh họa scope method**:

```xml
<linker>
  <assembly fullname="Game.BuildRuntime">
    <type fullname="Learning.Stripping.BonusRewardRule">
      <method name="Apply" />
    </type>
  </assembly>
</linker>
```

Mẫu **method-only chưa đủ** nếu còn dùng `Activator.CreateInstance`: phải giữ constructor theo quy tắc hỗ trợ của UnityLinker hiện tại, hoặc dùng `preserve="all"` cho type nhỏ. Khi dùng reflection overload phức tạp, kiểm tra cú pháp chữ ký đúng trong tài liệu Unity version đã chọn.

**Lỗi cấu hình hay gặp:** tên assembly trong `link.xml` là tên folder thay vì `.asmdef`, class đã đổi namespace, file bị đặt sai tên, rules không đi vào build target, hoặc chính feature chỉ tồn tại trong `UNITY_EDITOR`. Không sửa tất cả bằng `preserve="all"` trên mọi DLL.

## 7. C# Player smoke probe: tạo object và gọi method thật

Một test hữu ích phải chứng minh **type tồn tại, constructor gọi được và behavior đúng trong Player**. Chỉ kiểm tra `Type.GetType != null` vẫn có thể bỏ sót member bị loại. Tạo **`ReflectionRuleSmokeProbe.cs`** trong assembly `Game.BuildRuntime`:

```csharp
using System;
using System.Reflection;
using UnityEngine;

namespace Learning.Stripping
{
    public sealed class ReflectionRuleSmokeProbe : MonoBehaviour
    {
        // Chỉnh string này khi tên asmdef thay đổi.
        [SerializeField] private string qualifiedTypeName =
            "Learning.Stripping.DoubleRewardRule, Game.BuildRuntime";
        [SerializeField] private int inputPoints = 10;
        [SerializeField] private int expectedPoints = 20;

        private void Start()
        {
            CheckRule();
        }

        [ContextMenu("Check Reflected Rule")]
        public void CheckRule()
        {
            Type ruleType = Type.GetType(
                qualifiedTypeName, throwOnError: false);
            if (ruleType == null)
            {
                Debug.LogError(
                    "[STRIP_TEST_FAIL] Type missing: " + qualifiedTypeName);
                return;
            }

            if (ruleType.IsAbstract ||
                !typeof(IRewardRule).IsAssignableFrom(ruleType))
            {
                Debug.LogError(
                    "[STRIP_TEST_FAIL] Not an IRewardRule.");
                return;
            }

            ConstructorInfo constructor =
                ruleType.GetConstructor(Type.EmptyTypes);
            if (constructor == null)
            {
                Debug.LogError(
                    "[STRIP_TEST_FAIL] Empty public constructor missing.");
                return;
            }

            try
            {
                IRewardRule instance =
                    (IRewardRule)constructor.Invoke(null);
                int actual = instance.Apply(inputPoints);
                if (actual != expectedPoints)
                {
                    Debug.LogError(
                        "[STRIP_TEST_FAIL] Result=" + actual +
                        ", expected=" + expectedPoints);
                    return;
                }

                Debug.Log(
                    "[STRIP_TEST_PASS] " + ruleType.FullName +
                    ", score=" + actual);
            }
            catch (Exception error)
            {
                Debug.LogError(
                    "[STRIP_TEST_FAIL] Invocation: " +
                    error.GetType().Name);
            }
        }
    }
}
```

**Thiết lập:** tạo scene `ReflectionLab`, thêm GameObject với probe và đưa scene vào **Scenes In Build/Build Profiles**. Chạy thử:

1. **Rule A:** `Learning.Stripping.DoubleRewardRule, Game.BuildRuntime`; input 10, expected 20, được giữ bằng `[Preserve]`.
2. **Rule B:** `Learning.Stripping.BonusRewardRule, Game.BuildRuntime`; input 10, expected 15, được giữ bằng `link.xml`.
3. Build Player IL2CPP trên target được hỗ trợ; mở scene và xem `[STRIP_TEST_PASS]`. Không được có `[STRIP_TEST_FAIL]`.

`ContextMenu` hỗ trợ gọi tay trong Editor; **`Start()` mới là đường smoke test trong Player**. Để tự động hóa CI, runner cần thu Player logs và báo job FAIL khi thấy marker thất bại; thành công của `BuildPipeline.BuildPlayer` không thay thế kiểm tra runtime.

**Giới hạn:** hai rule PASS không chứng minh mọi serializer, SDK callback, dynamic generic type và AssetBundle đều hoạt động. Mỗi đường quan trọng phải có test riêng.

## 8. IL2CPP AOT và generic specialization: giữ metadata chưa đủ

IL2CPP thường là backend **ahead-of-time** trên thiết bị đích: phải sinh mã native tại build. Một thư viện phản chiếu có thể tìm type thành công nhưng dùng `MakeGenericMethod` với kiểu chỉ biết tại runtime. Dù method generic definition được bảo toàn, **không bảo đảm native code đã tồn tại cho mọi closed generic instantiation**.

Ví dụ **pseudocode ý tưởng**, không phải Unity script chạy độc lập:

```csharp
Type runtimeType = ResolveSaveTypeFromConfig();
MethodInfo openMethod = typeof(SaveCodec).GetMethod("Serialize");
MethodInfo typedMethod = openMethod.MakeGenericMethod(runtimeType);
object json = typedMethod.Invoke(codec, new[] { saveObject });
```

Các tên `ResolveSaveTypeFromConfig`, `SaveCodec`, `codec` và `saveObject` ở trên chưa được định nghĩa; mục tiêu là nhận diện vấn đề **reflection + closed generic type chỉ biết khi chạy**.

| Hướng xử lý | Cách làm | Điểm cần test |
| --- | --- | --- |
| **Registry tĩnh** | Liệt kê các DTO/handler được hỗ trợ và gọi typed methods thực. | Code đăng ký cũng phải được root và chạy trên Player. |
| **Source-generated/AOT serializer** | Dùng tính năng code generation theo package version. | Mọi schema/closed types phải có trong generated metadata. |
| **Reflection metadata preservation** | `link.xml`/`[Preserve]` cho type và member. | Chỉ xử lý tầng managed retention, chưa chắc xử lý generic AOT. |
| **Đổi thiết kế** | Tránh type name từ server được dùng để gọi generic không giới hạn. | Compatibility với data cũ và hành vi game. |

Một “warm-up method” **không được gọi hoặc có thể bị tối ưu mất** không đáng tin để ép AOT generation. Nếu dùng explicit registration/generation, hãy bảo đảm đường code tồn tại trong Player, thực sự có call graph đúng và có smoke test gọi **đúng type** cần hỗ trợ. Không suy từ một trường hợp `Serialize<int>` chạy được rằng `Serialize<MySave>` chắc chắn chạy được.

## 9. Serialization, prefab và nội dung nạp động: code khác asset

Khi savegame load thất bại sau build, đừng mặc định mọi trường hợp đều do linker. Kiểm tra ba lớp:

1. **Mã:** DTO, constructor, field, property hoặc serializer method còn hiện diện không?
2. **Dữ liệu:** JSON/serialized data có hợp schema, field names, version và type rules không?
3. **Tài nguyên:** ScriptableObject/prefab/asset chứa dữ liệu có nằm trong Player/Addressables catalog không?

| Dạng dữ liệu | Rủi ro | Giải pháp có chứng cứ |
| --- | --- | --- |
| **Unity JsonUtility** | Hỗ trợ quy tắc Unity serialization, chủ yếu fields được serialize; không giống mọi .NET JSON library. | Test serialize/deserialize DTO cụ thể trên Player và data schema cũ. |
| **Serializer reflection bên ngoài** | Có thể cần metadata của properties/private ctor hoặc generic types. | Dùng retention/AOT guidance của **đúng phiên bản thư viện**, source generator nếu có. |
| **[SerializeReference]** | Managed polymorphic types có thể được rename, thay namespace hoặc chỉ xuất hiện trong dữ liệu. | Test migration/serialized type references và preserve đúng classes khi cần. |
| **ScriptableObject** | Config có subclass và chỉ được load bằng path/key. | Kiểm tra asset inclusion và code retention riêng. |
| **UnityEvent** | Scene/prefab lưu target/method name; code chỉ được gọi khi sự kiện xảy ra. | Smoke test callback thật ở Player, không chỉ mở scene. |
| **Addressables/AssetBundle** | Content được đóng gói/cập nhật ngoài Player, chứa references tới types. | Bảo đảm Player đã có script cần thiết và content version tương thích. |

### Remote content không thể tự thêm C# code thiếu trong Player

Giả sử một AssetBundle mới chứa prefab gọi `Game.Bosses.NewBossLogic` nhưng Player đã phát hành **chưa từng compile class đó**. Không có lựa chọn `link.xml` nào tạo ra mã chưa tồn tại trong build. Cần phát hành client có implementation tương thích hoặc điều chỉnh content thành dạng dữ liệu được engine code hiện có giải thích.

**Tương tự**, nếu schema `coins` đổi từ `int` sang `string`, mọi method đều được giữ vẫn không bảo đảm dữ liệu cũ hợp lệ. Lập hai bài test riêng: **linker smoke** cho code và **golden save data migration** cho schema. Không dùng một test thay cho bài còn lại.

### Đừng lẫn chuyện bảo toàn type với asset references

Một `MonoBehaviour` có trong scene thường được Unity nhận diện qua hệ thống script/serialization, nhưng asset không có trong Scenes In Build/Resources/Addressables vẫn có thể không xuất hiện trong Player. Với code chỉ được remote content sử dụng, kiểm tra kỹ tình huống **Player được build trước, content được phát hành sau**: nếu type/method chỉ được nhắc đến trong remote catalog, cần chủ động bảo đảm code được giữ ở thời điểm Player build.

## 10. SDK, reflection và plugin native theo nền tảng

Các gói tích hợp analytics, cloud-save, crash reporting, ads, login, IAP, XR hoặc multiplayer có thể đưa vào Unity cả **managed assemblies, JSON/reflection logic và native libraries**. Một lần nâng SDK có thể cùng lúc đổi tên assembly, API callback, phiên bản Gradle dependency và behavior của IL2CPP.

**Checklist khi nâng package:**

- Đọc **release notes/migration guide** của đúng version; tìm hướng dẫn `link.xml`, `[Preserve]`, AOT generic support hoặc source-generated registrations.
- Xác minh tên assembly thật từ `.asmdef`/DLL; tên package khác **có thể không trùng** tên managed assembly phải ghi trong `link.xml`.
- Không chỉnh trực tiếp file trong `Library/PackageCache` làm bản vá lâu dài; quản lý phiên bản/fork theo package và version control.
- Kiểm tra **Plugin Import Settings**, Android AAR/Gradle/ABI, iOS frameworks/entitlements và WebGL restrictions nếu sản phẩm hỗ trợ.
- Với native-to-managed callbacks, theo quy tắc của plugin về **delegate lifetime, callback attributes, threading và AOT**.
- Test init → auth/consent → request → callback → logout → app pause/resume → scene unload, không chỉ test compile.
- Giữ log tối thiểu đã loại token/user data; lỗi stripping không phải lý do in toàn bộ cloud save hoặc secret.

**Kiến trúc port–adapter** giúp gameplay không phụ thuộc trực tiếp namespace SDK, nhưng adapter vẫn cần test trên Player thật. Khi lỗi chỉ xuất hiện ở một provider, tạo scene smoke với **một API SDK cần kiểm tra** thay vì vội giữ toàn bộ assembly của mọi provider.

## 11. Managed Stripping Level và cấu hình Player

Trong Unity, kiểm tra **Project Settings → Player → Other Settings → Optimization** hoặc vị trí tương ứng trong phiên bản/Build Profiles đang dùng. Xác nhận **Scripting Backend**, `Managed Stripping Level`, architecture và các scripting define symbols. Tên option/khả năng chọn mức stripping **khác nhau theo Unity version và platform**; với IL2CPP, không tự giả định có thể tắt stripping hoàn toàn.

| Lựa chọn | Tác động kỳ vọng | Rủi ro |
| --- | --- | --- |
| **Mức stripping thấp** | Giữ nhiều managed code, có thể tránh mất type chưa khai báo. | Tăng binary, dễ che vấn đề linker roots, chưa giải quyết generic AOT/native. |
| **Mức trung bình** | Cân bằng build size và bảo toàn mã. | Reflection/serializer vẫn cần preservation rõ. |
| **Mức cao** | Cho linker loại nhiều phần không dùng hơn. | Những đường gọi động không khai báo có thể bị mất. |
| **Rules nhỏ + mức mục tiêu** | Giữ chỉ những types/members game cần. | Cần inventory, smoke tests và review khi API thay đổi. |

Các mức Unity thường được mô tả là **Minimal, Low, Medium, High** ở những phiên bản/targets có hỗ trợ; hãy dùng **giá trị thực trong Player Settings của dự án** thay vì coi danh sách này là bất biến.

### Thay một biến mỗi lần

1. Ghi baseline gồm Unity Editor version, backend, target OS/CPU, Managed Stripping Level, package/SDK versions và scenes.
2. Build Player với cấu hình ban đầu; chạy cùng các smoke tests và ghi size/log/latency.
3. Chỉ thay **Managed Stripping Level**; giữ scene/content, scripting defines và SDK giống nhau.
4. Build lại và kiểm tra **type, ctor, method và behavior thật**, không chỉ xem game mở được.
5. Nếu có lỗi, thêm preservation vừa đủ hoặc đổi thiết kế; build lại **mức mục tiêu**.
6. Thử trên mọi target được cam kết hỗ trợ; không lấy kết quả Android IL2CPP làm bằng chứng cho iOS/desktop mà chưa test.

Một `Development Build` có thể có instrument/log/defines khác bản release, nên **bản release-like phải có smoke test cuối**. Việc hạ mức stripping có thể giúp khoanh vùng, nhưng không được coi là sửa lỗi cuối cùng khi chưa xác định root.

## 12. Ma trận kiểm thử: Editor PASS chưa phải Player PASS

| Môi trường | Ca cần chạy | Bằng chứng |
| --- | --- | --- |
| **Editor Play Mode** | Rule A/B qua string; logic score 20/15. | Logic phản chiếu, không chứng minh kết quả stripping. |
| **Desktop Player – Mono** nếu có hỗ trợ | Runtime reflection và serializer, plugin tương thích. | Player log và data roundtrip. |
| **Desktop Player – IL2CPP** nếu target có | Reflected constructor/method, AOT generic, native libs. | Smoke logs, backend/settings. |
| **Android IL2CPP ARM64** | Cold start, rule A/B, save, SDK callbacks, resume. | APK/AAB config, device/OS, Player logs. |
| **iOS IL2CPP** | Native linking, reflection, lifecycle và data. | Xcode/device logs, signing config, Player smoke. |
| **WebGL** nếu sản phẩm hỗ trợ | Platform capability, link/serialization và plugin phù hợp. | Build/console trên browser đích, không áp API native mobile. |
| **Build release-like** | Cùng tính năng nhưng instrumentation/defines gần phát hành. | Không có `STRIP_TEST_FAIL` và hành vi đúng. |
| **Content/save cũ** | Golden save sample, ScriptableObject, Addressables bundles. | Read/deserialize/migrate đúng, không mất dữ liệu. |

**Một lần gọi type thành công không chứng minh tất cả reflection paths.** Với game có DI/serializer/SDK, kiểm kê **các constructor, member, closed generic types, callbacks và content entries** quan trọng, rồi thiết kế test đại diện cho mỗi nhóm.

### Scripting Backend và architecture

Không phải mọi target đều hỗ trợ Mono và IL2CPP hoặc mọi CPU architecture. Chỉ so backend trên những môi trường mà Unity version/platform thực sự cho phép. Khi Android lỗi còn desktop không lỗi, xem thêm **ARM64 native libs**, CPU ABI, Gradle manifest, target SDK và threading thay vì quy tất cả về linker.

## 13. Quan sát build size, startup và chi phí bảo toàn mã

Preservation có hai phía: **thiếu → lỗi runtime**, **thừa → binary/code footprint lớn hơn**. Kích thước bản cài không đồng nghĩa RAM và cũng không bằng dung lượng tải xuống.

| Metric | Cách đo phù hợp | Điều cần tránh |
| --- | --- | --- |
| **Download/package size** | So APK/AAB/IPA/desktop package cùng kiểu phân phối. | So AAB với installed size như hai giá trị tương đương. |
| **Installed size** | Dữ liệu đã cài trên thiết bị, có decompression/asset content. | Coi kích thước managed DLL là tổng app. |
| **Native/IL2CPP binary size** | Build Report/map/symbol information khi có. | Quy thay đổi plugin/asset cho link.xml mà không tách biến. |
| **Build time** | Ghi clean/incremental, compiler cache, CI machine. | So clean build với incremental build không ghi điều kiện. |
| **Cold startup** | Từ mở app tới menu/gameplay ready trên Player. | Lấy compile time hoặc Editor domain reload làm startup. |
| **Memory/GC** | Unity Memory Profiler + platform process counters. | Suy rằng giữ +5 MiB native code = tăng +5 MiB RAM resident. |
| **CPU frame p95/p99** | Same scene/load/SDK scenario và target device. | Chỉ đọc FPS trung bình hoặc Editor Profiler. |
| **Correctness** | Rule reflection thực hiện đúng cùng dữ liệu. | Chấp nhận build nhỏ nhưng feature chưa được test. |

Ví dụ **giả định để luyện tính toán**: binary tăng từ **98 MiB** lên **103 MiB** khi giữ quá nhiều type. Chênh lệch là **5 MiB**, tương đương \(5/98 \times 100\% \approx 5{,}10\%\). Đây **không phải kết quả benchmark Unity**; chỉ cho thấy cần đo tradeoff.

Nếu một type chỉ cần constructor và một method, hãy thử giảm phạm vi `preserve="all"` trên cả assembly, nhưng **chỉ khi có Player test xác nhận mọi path dùng đến type ấy vẫn chạy**. Không xóa một preserve rule chỉ vì thấy file build nhỏ hơn; có thể feature hiếm chưa được kích hoạt.

### Đo ở đúng thời điểm

- Test **cold launch** và **warm launch** riêng để tránh cache ảnh hưởng.
- Khi serializer/SDK chỉ chạy ở menu Save, đo frame và GC **lúc mở Save**, không chỉ steady gameplay.
- Nếu cần theo dõi startup, thu latency theo **wall clock** và CPU Timeline riêng; chúng không phải cùng phép đo.
- Nếu SDK nạp native DLL lúc runtime, theo dõi load fail trên platform và thời gian init, không coi managed stripping là biến duy nhất.

## 14. Quy trình tìm nguyên nhân từ một lỗi Player

**Tình huống:** trên Android IL2CPP, một save migration handler tạo bằng tên `Game.Saves.MigrateV2` gặp lỗi. Hãy đi theo chuỗi chẩn đoán:

1. **Đóng băng testcase:** Unity/SDK versions, device/OS, backend, stripping level, build flags, scene và payload gây lỗi.
2. **Thu đúng Player logs:** exception/stack trace, tên type/assembly/member, tách thông tin nhạy cảm.
3. **Kiểm tra tên đầy đủ:** class có đổi namespace hay chuyển từ `Assembly-CSharp` sang một runtime `.asmdef` không?
4. **Kiểm tra vào build:** có bị `#if UNITY_EDITOR`, include/exclude platforms hoặc assembly constraint chặn không?
5. **Xác minh nơi gọi:** reflection tìm type, constructor, method hay serializer metadata; test từng bước.
6. **Thử preserve phạm vi nhỏ:** `[Preserve]` hoặc `link.xml` đúng type/member, build lại Player và kiểm tra cùng path.
7. **Nếu preserve không đủ:** xem IL2CPP generic AOT, plugin native, serialization schema, content catalog và callback thread.
8. **Biến lỗi thành regression test:** đưa ca này vào Player smoke/contract test để package upgrade không tái tạo lỗi.

| Câu hỏi | Nếu “Không” | Điều tra ưu tiên |
| --- | --- | --- |
| Type được tìm thấy trong Player? | `Type.GetType == null`. | Namespace, assembly, root/preserve và target filters. |
| Constructor/method có thể gọi? | Reflection metadata không thấy member. | Link.xml, [Preserve], overload, BindingFlags. |
| Method hoạt động đúng trên IL2CPP? | Exception sau khi invoke. | AOT generic, native plugin, serializer, dữ liệu. |
| Kết quả gameplay đúng? | Method chạy nhưng output sai. | Logic, schema/versioning và state, không chỉ stripping. |

**Đừng dùng một `AppDomain.GetAssemblies()` scan rồi tự kết luận đã xong.** Nó chỉ xem những assembly/type còn hiện diện, không chứng minh mọi member và tổ hợp generic đã hoạt động, lại có thể gây overhead khi startup.

## 15. Bài thực hành: ReflectionLab và ngân sách mã bảo toàn

**Bối cảnh:** game có hai rule tính điểm chỉ được chọn bằng tên trong cấu hình. Nhóm phải chứng minh chúng chạy đúng trên Player IL2CPP, rồi so kích thước build khi chỉ preserve cần thiết với khi giữ cả assembly.

### Dữ kiện của bài lab

| Thành phần | Giá trị |
| --- | --- |
| Runtime assembly | `Game.BuildRuntime`. |
| Namespace | `Learning.Stripping`. |
| Rule A | `DoubleRewardRule.Apply(10)=20`, giữ bằng `[Preserve]` trên type/constructor/method. |
| Rule B | `BonusRewardRule.Apply(10)=15`, giữ bằng `Assets/link.xml`. |
| Scene | `ReflectionLab`, có `ReflectionRuleSmokeProbe` và nằm trong build. |
| Build baseline | Ghi Unity version, backend, stripping, OS/device, packages, binary size. |
| PASS | `[STRIP_TEST_PASS]` cho hai rule trên Player, không có `[STRIP_TEST_FAIL]`. |
| Target | Một Player IL2CPP phù hợp và các target thực sự được game cam kết hỗ trợ. |

### Phần A — chạy hai rule đúng trên Player

1. Tạo `Game.BuildRuntime.asmdef` và hai C# scripts ở mục 5, 7. **Không gọi trực tiếp `new DoubleRewardRule()` hoặc `new BonusRewardRule()` trong gameplay thử nghiệm**.
2. Tạo `ReflectionLab`, gắn probe và đặt đúng tên type/assembly. Chạy A với expected 20, sau đó B với expected 15.
3. Bổ sung `Assets/link.xml` cho Rule B. Xác minh file là XML hợp lệ và tên assembly là runtime assembly thật.
4. Build Player IL2CPP theo target hỗ trợ. Đọc log khi mở scene; ghi output và lỗi theo từng rule.

### Phần B — chứng minh preservation có tác dụng

5. **Trong branch/thí nghiệm riêng**, bỏ attribute và link rule rồi build mức stripping mục tiêu. Ghi type/constructor/method có mất hay không. **Không khẳng định chắc chúng phải mất ở mọi Unity version**, vì linker roots khác nhau theo project.
6. Khôi phục `[Preserve]` cho A và `link.xml` cho B, build cùng cấu hình và so log.
7. Lập bản thử **giữ cả assembly** trong phạm vi lab để đo size, sau đó quay về bảo toàn nhỏ. Không chọn bản preserve tràn lan chỉ vì nó PASS.
8. Thử một mức stripping khác được target cho phép, giữ nguyên mọi yếu tố còn lại, so behavior và size.

### Phần C — giả lập nâng SDK/Unity

9. Ghi version cũ, package lockfile và tên assembly; chỉ nâng **một package có liên quan** trên branch mới.
10. Kiểm tra migration guide, tên type/member, các quy tắc [Preserve]/link.xml của package mới.
11. Test SDK callback/serializer hoặc một DTO đại diện trên Player, không chỉ test rule tính điểm.
12. Test golden save data và remote content độc lập; đảm bảo Player mới đọc được dữ liệu cũ.
13. Build lại tất cả target cam kết, đo size/startup/frame/memory với cùng kịch bản; nếu thiếu thiết bị hãy ghi **Not Tested**.

### Phiếu đo cần nộp

| ID | Cấu hình | Rule A | Rule B | Player log | Build size/performance |
| --- | --- | --- | --- | --- | --- |
| R01 | Editor, như mẫu | Điền | Điền | Điền | Editor không đại diện Player. |
| R02 | Player IL2CPP với preserve chính xác | Điền | Điền | Điền | Đo thực tế. |
| R03 | Player IL2CPP bỏ preserve, branch lab | Điền | Điền | Điền | Có thể khác theo UnityLinker roots. |
| R04 | Player IL2CPP giữ cả assembly | Điền | Điền | Điền | Đánh giá code footprint. |
| R05 | SDK/package mới + Player | Điền | Điền | Điền | Adapter/callback/serializer. |
| R06 | Save data cũ/remote content | Điền | Điền | Điền | Compatibility và data correctness. |

**Tiêu chí đạt:** thấy được khác biệt giữa Editor và Player, có hai rule thật sự được gọi bằng reflection sau build, giải thích được scope `[Preserve]` và `link.xml`, không nhầm generic AOT với managed stripping, và có báo cáo size/performance so cùng điều kiện. Số liệu giả định 98/103 MiB **không phải kết quả được phép điền vào phiếu đo**.

## 16. Chẩn đoán nhanh và tự kiểm tra

| Sự cố | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Editor chạy, Player `Type.GetType` null. | Sai assembly name hoặc type bị strip. | Xác minh `.asmdef` và preserve đúng type. |
| Type có nhưng thiếu constructor. | Ctor không public/không được giữ. | Giữ ctor đúng chữ ký hoặc dùng factory tĩnh. |
| Method còn trong code nhưng Invoke thất bại. | Method bị loại, sai overload hoặc lỗi runtime. | Test method reflection thật, kiểm tra flags/stripping và stack. |
| Link.xml không tác dụng. | Sai `fullname`, file name hoặc assembly. | Kiểm tra managed assembly thực và build log. |
| Preserve cả assembly mà AOT vẫn lỗi. | Không có closed generic native method. | Registration/codegen và test IL2CPP đúng type. |
| Link.xml không sửa được thiếu prefab. | Asset không có trong build/catalog. | Sửa scene/content packaging và dependencies. |
| SDK lỗi chỉ Android/iOS. | Native libs/ABI/permissions/IL2CPP specifics. | Native logs, vendor package guidance, Player smoke. |
| Build size tăng nhiều sau preserve. | Giữ thừa toàn assembly/namespace. | Thu hẹp rule với test, đo code binary trước/sau. |
| Build nhỏ hơn nhưng game đôi lúc crash. | Test chưa chạm dynamic path hiếm. | Thêm reflection/callback smoke và save migration cases. |
| Game load chậm vì reflection scanning. | Quét types/attributes lặp lại hoặc init SDK nặng. | Dùng registry/cache phù hợp, đo startup và CPU/GC. |

**Câu hỏi tự kiểm tra:**

1. Managed stripping và IL2CPP AOT khác nhau ở điều gì?
2. Vì sao `Type.GetType("...")` theo tên từ server có thể không giúp linker xác định type cần giữ?
3. `[Preserve]` trên type có bảo đảm mọi method/constructor được giữ không?
4. Trong `link.xml`, `assembly fullname` nên là tên folder, tên package hay managed assembly?
5. Vì sao `preserve="all"` ở cấp assembly không nên là lựa chọn đầu tiên?
6. Tại sao chỉ kiểm tra `type != null` không đủ xác minh Player reflection?
7. Một `MakeGenericMethod` dùng runtime type có thể lỗi trên IL2CPP dù method definition được giữ vì sao?
8. Có thể dùng `link.xml` để thêm C# class chưa được compile vào Player không?
9. Vì sao JsonUtility và serializer reflection ngoài có thể cần chiến lược bảo toàn khác?
10. Khi nâng SDK native, những rủi ro nào nằm ngoài managed stripping?
11. Khi đổi Managed Stripping Level, cần giữ cố định các biến nào?
12. Một build nhỏ hơn 5 MiB có được gọi là thành công nếu chưa test save/load không?
13. Vì sao Editor Play Mode PASS không chứng minh Android IL2CPP PASS?
14. Khi chỉ một class từ string bị mất, nên sửa theo thứ tự nào trước khi giữ cả assembly?
15. Cần những bằng chứng nào để đánh giá ảnh hưởng preservation lên Player?

**Gợi ý tự đối chiếu:**

1. Stripping quyết định code managed nào còn; AOT quyết định native code cho những đường gọi/tổ hợp generic cần thực thi.
2. Tên chuỗi động không phải compile-time reference mà linker có thể suy ra hoàn chỉnh.
3. **Không.** Phải xét scope attribute, constructor và members được gọi.
4. **Managed assembly name** thực, ví dụ `Game.BuildRuntime`.
5. Vì tăng code footprint và che việc thiếu root chính xác; chỉ dùng khi có bằng chứng.
6. Phải tạo object, gọi method và kiểm tra behavior/exception.
7. Closed generic native instantiation có thể chưa được sinh; retention metadata không tự tạo native code.
8. **Không.** Player phải đã compile implementation, cần cập nhật client nếu code mới.
9. Quy tắc serialization/metadata khác nhau, thư viện có thể cần reflection/AOT codegen.
10. ABI/AAR/Gradle/framework/native callbacks/permissions và lifecycle.
11. Unity/package versions, target/backend, scenes, define symbols, test input và build flags.
12. **Không.** Correctness của đường quan trọng là điều kiện trước khi chấp nhận tối ưu.
13. Editor không phản ánh đầy đủ UnityLinker/IL2CPP/native packaging của Player.
14. Kiểm tra đúng tên/assembly/platform, loại lỗi, thêm preserve đúng type/member và build lại Player.
15. Smoke logs trên Player, binary/installed size, startup, frame p95/p99, memory và data roundtrip.

**Kết luận:** quản lý stripping trong Unity không đơn giản là “hạ mức để khỏi crash”. Hãy xác định **mã được tham chiếu động**, dùng `[Preserve]` hoặc `link.xml` đúng phạm vi, phân biệt **managed retention với IL2CPP AOT**, asset dependency và native linking. Mỗi quy tắc bảo toàn nên có **Player smoke test thực sự tạo type/gọi method**, được chạy lại khi nâng Unity hoặc SDK. Sau khi chức năng đúng, mới tối ưu stripping để giảm code footprint và xác nhận build size, startup, memory cùng frame pacing trên thiết bị đích.
