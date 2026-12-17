# Tạo công cụ Editor kiểm tra prefab và cấu hình nội dung trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, dự án game được ghép từ scene, GameObject, prefab, hành vi C# và `MonoBehaviour`, hệ vật lý, hình ảnh, âm thanh, tài nguyên và cấu hình phát hành. Khi số lượng nội dung tăng, lỗi thường không xuất hiện ngay lúc lập trình: prefab mất script, reference bị bỏ trống, hai vật phẩm có cùng ID, catalog trỏ nhầm prefab hoặc dữ liệu stack/giá bán không hợp lệ có thể chỉ lộ ra khi người chơi vào scene hoặc khi build.

Bài thuộc chương **Thực hành tổng hợp**, tập trung vào yêu cầu: **“Tạo công cụ Editor kiểm tra prefab và cấu hình nội dung”**. Ta xây một cửa sổ Editor để quét thư mục prefab, phát hiện missing scripts, kiểm tra identity và required references, sau đó đối chiếu catalog nội dung với prefab được tham chiếu. Công cụ báo lỗi/cảnh báo kèm đường dẫn asset để người phát triển mở đúng đối tượng và sửa trong Inspector.

Sau bài, bạn có thể:

1. Phân biệt **runtime data validation** với **Editor asset validation**.
2. Đặt schema cho prefab và nội dung bằng `PrefabIdentity`, `ContentDefinition` và `ContentCatalog`.
3. Đánh dấu reference bắt buộc bằng attribute để tool kiểm tra tự động.
4. Quét prefab assets đệ quy bằng `AssetDatabase.FindAssets`.
5. Dùng `PrefabUtility.LoadPrefabContents` và luôn giải phóng bằng `UnloadPrefabContents` trong `finally`.
6. Phát hiện missing MonoBehaviour scripts trên root và child GameObjects.
7. Kiểm tra stable ID rỗng/trùng, content ID trùng và prefab reference sai.
8. Kiểm tra cấu hình nội dung như localization key, icon, category, max stack và giá trị kinh tế.
9. Hiển thị lỗi/cảnh báo theo asset, đếm tổng và Ping asset trong Project window.
10. Tổ chức code runtime và code `UnityEditor` đúng assembly/folder.
11. Kiểm thử prefab variant, nested prefab, reference bị xóa, asset thiếu và dữ liệu biên.
12. Mở rộng tool theo dự án mà không biến một lần bấm Validate thành thao tác sửa asset hàng loạt thiếu kiểm soát.

**Giới hạn:** ví dụ là công cụ Editor thủ công cho một thư mục **content prefabs** và một `ContentCatalog`. Nó kiểm tra những quy tắc đã khai báo; không thể tự hiểu mọi quy ước thiết kế của game, không thay playtest, không chứng minh prefab hoạt động đúng trong mọi scene và không tự động sửa dữ liệu. API Editor có thể thay đổi giữa các Unity version; xác minh package/Editor version của dự án trước khi dùng.

## 1. Vì sao dự án cần một prefab/content validator?

Hãy tưởng tượng game phiêu lưu có 120 prefab vật phẩm và pickup, 45 NPC/interactable prefabs, 300 definition assets trong catalog và 6 scene gameplay dùng những prefab này. Nếu mỗi người chỉ kiểm tra prefab khi kéo vào scene, lỗi có thể nằm im trong asset hàng tháng. Một công cụ Editor tạo ra **một điểm kiểm tra có thể chạy lặp lại**, nhất là trước khi merge nội dung hoặc tạo build.

| Lỗi | Hậu quả khi chạy game | Có thể phát hiện tĩnh? |
| --- | --- | --- |
| Missing MonoBehaviour script | Logic pickup/NPC không chạy | Có |
| Required reference bị null | NullReferenceException hoặc object vô hình | Có nếu đánh dấu required |
| Prefab không có identity | Save/load không biết đối tượng nào | Có |
| Hai prefab trùng stable ID | Ghi đè world state hoặc restore nhầm | Có |
| Hai content definitions trùng content ID | Inventory/catalog lookup mơ hồ | Có |
| Icon bị null | UI thiếu hình | Có |
| Localization key rỗng | Hiển thị key mặc định/blank | Có |
| maxStack <= 0 | Logic inventory sai | Có |
| Giá âm | Economy cấp/ghi nợ sai | Có |
| Prefab reference không phải prefab asset | Spawn/serialization không như mong đợi | Có |
| Prefab thiếu Collider đúng loại | Gameplay không tương tác được | Cần rule cụ thể |
| Animator state sai | Animation không chạy đúng | Cần test chuyên biệt |
| NavMesh không kết nối | NPC không tìm được đường | Cần validation/runtime test |
| Shader hồng hoặc thiếu variant | Visual lỗi trên target | Cần graphics/build test |

Một validator tốt **không chỉ tìm null**. Nó cần biết null nào là hợp lệ, asset nào phải có identity và nội dung nào phải đáp ứng quy tắc domain.

## 2. Thiết kế phạm vi và hợp đồng dữ liệu

Trong bài lab, thư mục được quét là `Assets/Game/Content/Prefabs`. Đây là nơi chỉ chứa **prefab đại diện cho nội dung có ID** như item, pickup và interactable. Không nên quét cả thư mục UI, environment và VFX nếu chúng không tuân theo cùng schema.

Ta xác định ba lớp:

| Lớp | Nhiệm vụ | Có được ghi runtime state? |
| --- | --- | --- |
| `PrefabIdentity` | Stable ID của prefab/đối tượng mẫu | Không |
| `ContentDefinition` | Định nghĩa vật phẩm/nội dung có thể dùng trong game | Không |
| `ContentCatalog` | Danh sách definitions được phép dùng | Không |

**Editor validator** đọc những asset này và báo lỗi. Runtime game đọc catalog để tạo inventory/spawn content. Save game lưu **state của instance** theo ID, không sửa asset definition.

### Hợp đồng ví dụ

- Mỗi content prefab trong thư mục được quét có một `PrefabIdentity` trên root.
- `stableId` không rỗng và không trùng trong phạm vi quét.
- Mỗi `ContentDefinition` có `contentId` duy nhất, `displayNameKey`, `category`, icon, world prefab, `prefabId`, `maxStack` và `basePrice`.
- `prefabId` trong definition phải khớp `PrefabIdentity.stableId` của prefab được tham chiếu.
- `maxStack >= 1`; `basePrice >= 0`.
- Những reference được đánh dấu `[RequiredReference]` không được null.

Đây là **quy ước của bài lab**, không phải Unity tự yêu cầu mọi prefab đều có stable ID. Với dự án có prefab môi trường không thuộc catalog, hãy dùng profile/rule set riêng hoặc quét folder riêng.

## 3. Cấu trúc thư mục đề xuất

```text
Assets/Game/
├── Runtime/
│   ├── Content/
│   │   ├── RequiredReferenceAttribute.cs
│   │   ├── PrefabIdentity.cs
│   │   ├── ContentDefinition.cs
│   │   └── ContentCatalog.cs
│   └── Interactables/
│       └── WorldPickupView.cs
├── Content/
│   ├── Prefabs/
│   │   ├── Items/
│   │   ├── Pickups/
│   │   └── Interactables/
│   └── Catalogs/
│       └── MainContentCatalog.asset
└── Editor/
    └── PrefabContentValidatorWindow.cs
```

Có thể đặt thư mục `Editor` ở bất kỳ vị trí phù hợp; điều quan trọng là script dùng `UnityEditor` chỉ được compile trong **Editor-only assembly**. Nếu dự án dùng Assembly Definition:

- Runtime assembly không tham chiếu `UnityEditor`.
- Editor assembly bật platform Editor và tham chiếu runtime assembly.
- Test assembly tham chiếu validator/rules theo cách dự án cho phép.
- Không đưa editor script vào assembly runtime chỉ để tiện gọi.

## 4. Runtime schema A — RequiredReferenceAttribute

Một reference null có thể là hợp lệ: ví dụ NPC không có portrait hoặc item không có world prefab vì chỉ tồn tại trong UI. Vì vậy tool không nên tự coi **mọi object reference null là lỗi**.

Tạo file `RequiredReferenceAttribute.cs`:

```csharp
using System;
using UnityEngine;

[AttributeUsage(AttributeTargets.Field, Inherited = true)]
public sealed class RequiredReferenceAttribute : PropertyAttribute
{
}
```

Sử dụng trên field được Unity serialize:

```csharp
[SerializeField, RequiredReference]
private Transform visualRoot;
```

Quy tắc sử dụng:

- Attribute dành cho **field tham chiếu trực tiếp tới `UnityEngine.Object`** như Transform, GameObject, Sprite, Material, AudioClip, Collider.
- Field phải public hoặc có `[SerializeField]`.
- Không đánh dấu field optional.
- Không dùng trực tiếp trên property; Unity serializer không serialize property theo mặc định.
- Ví dụ validator kiểm tra direct fields, **chưa duyệt reference trong list/array hoặc nested serializable classes**.
- Nếu dự án cần `[SerializeReference]`, list, dictionary wrapper hoặc nested objects, hãy xây bộ duyệt `SerializedObject/SerializedProperty` có quy tắc rõ thay vì giả định đoạn reflection đơn giản bao phủ tất cả.

Attribute này không tự tạo validation trong Player. Nó chỉ là metadata để Editor tool đọc.

## 5. Runtime schema B — PrefabIdentity

Mỗi prefab content có một ID ổn định để catalog và save system nhận diện.

Tạo file `PrefabIdentity.cs`:

```csharp
using UnityEngine;

[DisallowMultipleComponent]
public sealed class PrefabIdentity : MonoBehaviour
{
    [SerializeField]
    private string stableId;

    public string StableId => stableId;
}
```

Ví dụ ID: `item_iron_ore`, `pickup_health_small`, `interactable_ancient_chest`.

Không dùng `GetInstanceID()` làm stable ID vì giá trị đó thuộc runtime instance và không phải khóa dữ liệu bền vững. Cũng không dùng `GameObject.name` làm ID vì người phát triển có thể đổi tên để dễ tìm trong Project.

### Quy tắc duplicate

- Một prefab root trong phạm vi folder có một `PrefabIdentity`.
- ID phải khác rỗng và duy nhất theo `StringComparer.Ordinal`.
- Khi tạo prefab variant, quyết định variant có dùng ID riêng hay kế thừa identity theo quy ước project.
- Một definition có thể tham chiếu cùng prefab với definition khác nếu thiết kế cho phép; `prefabId` là khóa prefab, còn `contentId` là khóa định nghĩa nội dung.
- Không tự sinh GUID mỗi lần bấm Validate; như vậy report sẽ không ổn định và có thể phá save references.

## 6. Runtime schema C — ContentDefinition và ContentCatalog

Một content definition mô tả một vật phẩm hoặc nội dung có thể được inventory/spawn system sử dụng.

Tạo file `ContentDefinition.cs`:

```csharp
using UnityEngine;

public enum ContentCategory
{
    Consumable = 0,
    Equipment = 1,
    QuestItem = 2,
    WorldProp = 3
}

[CreateAssetMenu(
    menuName = "GAME_UNITY/Content/Content Definition")]
public sealed class ContentDefinition : ScriptableObject
{
    [Header("Identity")]
    [SerializeField] private string contentId;
    [SerializeField] private string prefabId;
    [SerializeField] private string displayNameKey;

    [Header("Presentation")]
    [SerializeField] private ContentCategory category;

    [SerializeField, RequiredReference]
    private Sprite icon;

    [SerializeField, RequiredReference]
    private GameObject worldPrefab;

    [Header("Rules")]
    [SerializeField, Min(1)]
    private int maxStack = 1;

    [SerializeField, Min(0)]
    private int basePrice;

    public string ContentId => contentId;
    public string PrefabId => prefabId;
    public string DisplayNameKey => displayNameKey;
    public ContentCategory Category => category;
    public Sprite Icon => icon;
    public GameObject WorldPrefab => worldPrefab;
    public int MaxStack => maxStack;
    public int BasePrice => basePrice;
}
```

Tạo file `ContentCatalog.cs`:

```csharp
using UnityEngine;

[CreateAssetMenu(
    menuName = "GAME_UNITY/Content/Content Catalog")]
public sealed class ContentCatalog : ScriptableObject
{
    [SerializeField]
    private ContentDefinition[] entries;

    public ContentDefinition[] Entries => entries;
}
```

### Vì sao tách definition và catalog?

- `ContentDefinition` là một asset đơn, có thể được tham chiếu từ UI, inventory và spawn system.
- `ContentCatalog` xác định tập nội dung mà một mode/build được phép sử dụng.
- Có thể tạo catalog khác cho demo, tutorial, DLC hoặc test.
- Validator kiểm tra cả asset đơn lẫn quan hệ giữa catalog và prefab.
- Save data lưu `contentId` và runtime quantity, không serialize toàn bộ ScriptableObject thành dữ liệu tiến trình.

### Ví dụ cấu hình trong Inspector

| Trường | Ví dụ | Rule |
| --- | --- | --- |
| `contentId` | `item_iron_ore` | Không rỗng, duy nhất trong catalog |
| `prefabId` | `pickup_iron_ore` | Khớp `PrefabIdentity.stableId` |
| `displayNameKey` | `item.iron_ore.name` | Không rỗng |
| `category` | `QuestItem` | Nằm trong enum đã hỗ trợ |
| `icon` | `UI_Icon_IronOre` | Bắt buộc |
| `worldPrefab` | `PF_IronOrePickup` | Bắt buộc, là prefab asset |
| `maxStack` | `99` | Từ 1 trở lên |
| `basePrice` | `12` | Không âm |

`[Min]` giúp Inspector hiển thị giới hạn nhập liệu, nhưng **không thay validation**: giá trị có thể đến từ YAML, merge conflict, code hoặc asset cũ. Tool cần kiểm tra bằng C# trước khi nội dung được chấp nhận.

## 7. Ví dụ component có required references

Để minh họa validator trên prefab, tạo component pickup.

File `WorldPickupView.cs`:

```csharp
using UnityEngine;

public sealed class WorldPickupView : MonoBehaviour
{
    [SerializeField, RequiredReference]
    private Transform visualRoot;

    [SerializeField, RequiredReference]
    private Collider pickupCollider;

    [SerializeField]
    private AudioSource pickupAudio; // optional

    public Transform VisualRoot => visualRoot;
    public Collider PickupCollider => pickupCollider;
}
```

Trong Inspector, `visualRoot` phải gán child chứa mesh/visual; `pickupCollider` phải gán collider tương tác; `pickupAudio` là optional nên không có `[RequiredReference]`.

Nếu xóa `visualRoot` reference, tool phải báo lỗi. Nếu không gán `pickupAudio`, tool không báo vì schema cho phép null.

**Lưu ý:** validator kiểm tra reference có tồn tại; nó chưa xác minh collider đúng kích thước, trigger mode hoặc layer. Những yêu cầu đó cần thêm rule riêng hoặc runtime tests.

## 8. Quy trình hoạt động của Editor tool

Cửa sổ validator thực hiện theo thứ tự:

```mermaid
flowchart TD
    A["Open Tools / GAME_UNITY / Prefab & Content Validator"] --> B["Chọn prefab folder + ContentCatalog"]
    B --> C["Validate input paths"]
    C --> D["AssetDatabase.FindAssets: t:Prefab"]
    D --> E["LoadPrefabContents từng prefab"]
    E --> F["Missing scripts + identity + required refs"]
    F --> G["UnloadPrefabContents trong finally"]
    G --> H["Validate catalog IDs and values"]
    H --> I["Render report: errors / warnings"]
    I --> J["Ping asset để sửa trong Inspector"]
```

### Vì sao dùng LoadPrefabContents?

`PrefabUtility.LoadPrefabContents(path)` tải nội dung prefab vào một môi trường tạm dành cho chỉnh sửa/kiểm tra, không cần instantiate prefab vào scene gameplay đang mở. Sau khi kiểm tra phải gọi `PrefabUtility.UnloadPrefabContents(root)`.

**Luôn đặt unload trong `finally`** để khi validator gặp exception vẫn giải phóng prefab contents đã load.

Không dùng `Instantiate(prefab)` trong scene người chơi chỉ để kiểm tra; nó có thể tạo side effects, chạy `Awake/OnEnable` hoặc làm bẩn scene. Không ghi ngược thay đổi vào prefab trong validator.

## 9. Editor tool — giao diện cửa sổ và báo cáo

Tạo file `PrefabContentValidatorWindow.cs` trong `Assets/Game/Editor/` hoặc một Editor-only assembly. Script dưới đây gồm quét prefab, kiểm tra catalog, thu lỗi/cảnh báo và Ping asset.

```csharp
using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEditor;
using UnityEngine;

public sealed class PrefabContentValidatorWindow : EditorWindow
{
    private enum Severity
    {
        Info,
        Warning,
        Error
    }

    private sealed class Issue
    {
        public Severity severity;
        public string assetPath;
        public string message;
    }

    [SerializeField] private DefaultAsset prefabFolder;
    [SerializeField] private ContentCatalog catalog;
    [SerializeField] private bool requireIdentityOnEveryPrefab = true;

    private readonly List<Issue> _issues = new List<Issue>();
    private Vector2 _scroll;

    [MenuItem("Tools/GAME_UNITY/Prefab & Content Validator")]
    private static void Open()
    {
        GetWindow<PrefabContentValidatorWindow>(
            "Prefab Validator");
    }

    private void OnGUI()
    {
        EditorGUILayout.LabelField(
            "Prefab and Content Validation",
            EditorStyles.boldLabel);

        prefabFolder = EditorGUILayout.ObjectField(
            "Prefab folder",
            prefabFolder,
            typeof(DefaultAsset),
            false) as DefaultAsset;

        catalog = EditorGUILayout.ObjectField(
            "Content catalog",
            catalog,
            typeof(ContentCatalog),
            false) as ContentCatalog;

        requireIdentityOnEveryPrefab =
            EditorGUILayout.Toggle(
                "Require identity on every prefab",
                requireIdentityOnEveryPrefab);

        EditorGUILayout.Space();

        if (GUILayout.Button("Validate"))
            RunValidation();

        DrawSummary();
        DrawIssues();
    }

    private void RunValidation()
    {
        _issues.Clear();

        string folderPath = prefabFolder != null
            ? AssetDatabase.GetAssetPath(prefabFolder)
            : null;

        bool validFolder =
            !string.IsNullOrWhiteSpace(folderPath) &&
            AssetDatabase.IsValidFolder(folderPath);

        if (!validFolder)
        {
            Add(
                Severity.Error,
                "",
                "Select a valid project folder.");
        }
        else
        {
            ValidatePrefabFolder(folderPath);
        }

        if (catalog == null)
        {
            Add(
                Severity.Error,
                "",
                "Assign a ContentCatalog asset.");
        }
        else
        {
            ValidateCatalog(
                catalog,
                validFolder ? folderPath : null);
        }

        Debug.Log(
            "[CONTENT-VALIDATOR] " +
            "Errors=" + Count(Severity.Error) +
            " Warnings=" + Count(Severity.Warning) +
            " Infos=" + Count(Severity.Info),
            this);
    }

    private void ValidatePrefabFolder(string folderPath)
    {
        string[] guids = AssetDatabase.FindAssets(
            "t:Prefab",
            new[] { folderPath });

        Array.Sort(guids, StringComparer.Ordinal);

        if (guids.Length == 0)
        {
            Add(
                Severity.Warning,
                folderPath,
                "No prefab assets found in this folder.");
            return;
        }

        var firstPathById =
            new Dictionary<string, string>(
                StringComparer.Ordinal);

        foreach (string guid in guids)
        {
            string path =
                AssetDatabase.GUIDToAssetPath(guid);

            ValidatePrefab(
                path,
                firstPathById);
        }
    }

    private void ValidatePrefab(
        string path,
        Dictionary<string, string> firstPathById)
    {
        GameObject root = null;

        try
        {
            root = PrefabUtility.LoadPrefabContents(path);

            if (root == null)
            {
                Add(
                    Severity.Error,
                    path,
                    "Prefab contents could not be loaded.");
                return;
            }

            ValidateMissingScripts(path, root);
            ValidateRequiredReferences(path, root);

            PrefabIdentity identity =
                root.GetComponent<PrefabIdentity>();

            if (identity == null)
            {
                if (requireIdentityOnEveryPrefab)
                {
                    Add(
                        Severity.Error,
                        path,
                        "Root is missing PrefabIdentity.");
                }

                return;
            }

            string id = identity.StableId;

            if (string.IsNullOrWhiteSpace(id))
            {
                Add(
                    Severity.Error,
                    path,
                    "PrefabIdentity.stableId is empty.");
                return;
            }

            if (firstPathById.TryGetValue(
                id, out string firstPath))
            {
                Add(
                    Severity.Error,
                    path,
                    "Duplicate stableId '" + id +
                    "'. First used by: " + firstPath);
            }
            else
            {
                firstPathById.Add(id, path);
            }
        }
        catch (Exception exception)
        {
            Add(
                Severity.Error,
                path,
                "Prefab validation threw " +
                exception.GetType().Name + ": " +
                exception.Message);
        }
        finally
        {
            if (root != null)
                PrefabUtility.UnloadPrefabContents(root);
        }
    }

    private void ValidateMissingScripts(
        string path,
        GameObject root)
    {
        Transform[] transforms =
            root.GetComponentsInChildren<Transform>(true);

        foreach (Transform current in transforms)
        {
            int missing =
                GameObjectUtility
                    .GetMonoBehavioursWithMissingScriptCount(
                        current.gameObject);

            if (missing > 0)
            {
                Add(
                    Severity.Error,
                    path,
                    GetHierarchyPath(current) +
                    " has " + missing +
                    " missing MonoBehaviour script(s).");
            }
        }
    }

    private void ValidateRequiredReferences(
        string path,
        UnityEngine.Object owner)
    {
        if (owner == null)
            return;

        string ownerPrefix = owner is Component component
            ? GetHierarchyPath(component.transform) + " / "
            : owner.name + " / ";

        for (Type type = owner.GetType();
             type != null &&
             type != typeof(UnityEngine.Object);
             type = type.BaseType)
        {
            FieldInfo[] fields = type.GetFields(
                BindingFlags.Instance |
                BindingFlags.Public |
                BindingFlags.NonPublic |
                BindingFlags.DeclaredOnly);

            foreach (FieldInfo field in fields)
            {
                if (!Attribute.IsDefined(
                    field,
                    typeof(RequiredReferenceAttribute),
                    true))
                {
                    continue;
                }

                bool isSerialized =
                    (field.IsPublic ||
                     Attribute.IsDefined(
                         field, typeof(SerializeField), true)) &&
                    !Attribute.IsDefined(
                        field, typeof(NonSerializedAttribute), true);

                if (!isSerialized)
                {
                    Add(
                        Severity.Warning,
                        path,
                        ownerPrefix + type.Name + "." +
                        field.Name +
                        " has RequiredReference but is not serialized.");
                    continue;
                }

                if (!typeof(UnityEngine.Object)
                    .IsAssignableFrom(field.FieldType))
                {
                    Add(
                        Severity.Error,
                        path,
                        ownerPrefix + type.Name + "." +
                        field.Name +
                        " uses RequiredReference on a non-Unity object field.");
                    continue;
                }

                object value = field.GetValue(owner);

                bool missing =
                    value == null ||
                    (value is UnityEngine.Object unityObject &&
                     unityObject == null);

                if (missing)
                {
                    Add(
                        Severity.Error,
                        path,
                        ownerPrefix + type.Name + "." +
                        field.Name +
                        " is a required reference but is null.");
                }
            }
        }
    }

    private void ValidateCatalog(
        ContentCatalog target,
        string prefabFolderPath)
    {
        ContentDefinition[] entries = target.Entries;

        if (entries == null || entries.Length == 0)
        {
            Add(
                Severity.Error,
                AssetDatabase.GetAssetPath(target),
                "ContentCatalog has no entries.");
            return;
        }

        string catalogPath =
            AssetDatabase.GetAssetPath(target);

        var firstPathByContentId =
            new Dictionary<string, string>(
                StringComparer.Ordinal);

        for (int i = 0; i < entries.Length; i++)
        {
            ContentDefinition definition = entries[i];

            if (definition == null)
            {
                Add(
                    Severity.Error,
                    catalogPath,
                    "Entry " + i + " is null.");
                continue;
            }

            string definitionPath =
                AssetDatabase.GetAssetPath(definition);

            ValidateRequiredReferences(
                definitionPath,
                definition);

            string contentId = definition.ContentId;

            if (string.IsNullOrWhiteSpace(contentId))
            {
                Add(
                    Severity.Error,
                    definitionPath,
                    "ContentDefinition.contentId is empty.");
            }
            else if (firstPathByContentId.TryGetValue(
                contentId, out string firstPath))
            {
                Add(
                    Severity.Error,
                    definitionPath,
                    "Duplicate contentId '" + contentId +
                    "'. First used by: " + firstPath);
            }
            else
            {
                firstPathByContentId.Add(
                    contentId, definitionPath);
            }

            if (string.IsNullOrWhiteSpace(
                definition.DisplayNameKey))
            {
                Add(
                    Severity.Error,
                    definitionPath,
                    "displayNameKey is empty.");
            }

            if (string.IsNullOrWhiteSpace(
                definition.PrefabId))
            {
                Add(
                    Severity.Error,
                    definitionPath,
                    "prefabId is empty.");
            }

            if (!Enum.IsDefined(
                typeof(ContentCategory),
                definition.Category))
            {
                Add(
                    Severity.Error,
                    definitionPath,
                    "Unsupported content category.");
            }

            if (definition.MaxStack < 1)
            {
                Add(
                    Severity.Error,
                    definitionPath,
                    "maxStack must be at least 1.");
            }

            if (definition.BasePrice < 0)
            {
                Add(
                    Severity.Error,
                    definitionPath,
                    "basePrice cannot be negative.");
            }

            GameObject prefab = definition.WorldPrefab;

            if (prefab == null)
                continue;

            if (!PrefabUtility.IsPartOfPrefabAsset(prefab))
            {
                Add(
                    Severity.Error,
                    definitionPath,
                    "worldPrefab is not a prefab asset.");
                continue;
            }

            string prefabPath =
                AssetDatabase.GetAssetPath(prefab);

            if (!string.IsNullOrEmpty(prefabFolderPath) &&
                !prefabPath.StartsWith(
                    prefabFolderPath + "/",
                    StringComparison.Ordinal))
            {
                Add(
                    Severity.Warning,
                    definitionPath,
                    "worldPrefab is outside the scanned folder: " +
                    prefabPath);
            }

            PrefabIdentity identity =
                prefab.GetComponent<PrefabIdentity>();

            if (identity == null)
            {
                Add(
                    Severity.Error,
                    definitionPath,
                    "Referenced worldPrefab has no root PrefabIdentity.");
            }
            else if (!string.Equals(
                definition.PrefabId,
                identity.StableId,
                StringComparison.Ordinal))
            {
                Add(
                    Severity.Error,
                    definitionPath,
                    "prefabId does not match referenced prefab stableId.");
            }
        }
    }

    private static string GetHierarchyPath(Transform current)
    {
        string result = current.name;

        while (current.parent != null)
        {
            current = current.parent;
            result = current.name + "/" + result;
        }

        return result;
    }

    private void Add(
        Severity severity,
        string assetPath,
        string message)
    {
        _issues.Add(new Issue
        {
            severity = severity,
            assetPath = assetPath,
            message = message
        });
    }

    private int Count(Severity severity)
    {
        int result = 0;

        foreach (Issue issue in _issues)
        {
            if (issue.severity == severity)
                result++;
        }

        return result;
    }

    private void DrawSummary()
    {
        EditorGUILayout.Space();

        EditorGUILayout.LabelField(
            "Errors: " + Count(Severity.Error) +
            "   Warnings: " + Count(Severity.Warning) +
            "   Info: " + Count(Severity.Info),
            EditorStyles.boldLabel);
    }

    private void DrawIssues()
    {
        _scroll = EditorGUILayout.BeginScrollView(_scroll);

        foreach (Issue issue in _issues)
        {
            EditorGUILayout.BeginHorizontal();

            MessageType type =
                issue.severity == Severity.Error
                    ? MessageType.Error
                    : issue.severity == Severity.Warning
                        ? MessageType.Warning
                        : MessageType.Info;

            EditorGUILayout.HelpBox(
                issue.message + "\n" + issue.assetPath,
                type);

            if (!string.IsNullOrEmpty(issue.assetPath) &&
                GUILayout.Button("Ping", GUILayout.Width(48f)))
            {
                UnityEngine.Object asset =
                    AssetDatabase.LoadMainAssetAtPath(
                        issue.assetPath);

                if (asset != null)
                {
                    Selection.activeObject = asset;
                    EditorGUIUtility.PingObject(asset);
                }
            }

            EditorGUILayout.EndHorizontal();
        }

        EditorGUILayout.EndScrollView();
    }
}
```

### Cách mở cửa sổ

Trong Unity Editor, chọn `Tools > GAME_UNITY > Prefab & Content Validator`.

1. Kéo folder `Assets/Game/Content/Prefabs` vào trường **Prefab folder**.
2. Kéo `MainContentCatalog.asset` vào **Content catalog**.
3. Giữ **Require identity on every prefab** bật nếu folder chỉ chứa content prefabs có ID.
4. Nhấn **Validate**.
5. Đọc số Errors/Warnings và bấm **Ping** để tìm asset.
6. Sửa asset trong Inspector/Prefab Mode, lưu thay đổi, chạy Validate lại.

## 10. Giải thích những phần quan trọng trong validator

### A. AssetDatabase.FindAssets

`AssetDatabase.FindAssets("t:Prefab", new[] { folderPath })` trả về GUID của prefab assets trong folder và các thư mục con. Sau đó chuyển GUID thành asset path.

- Không quét scene instances đang chạy.
- Không tìm prefab ngoài folder đã chọn.
- Folder rỗng cần được báo rõ.
- Nên sắp xếp GUID để kết quả ổn định hơn giữa các lần chạy.

### B. LoadPrefabContents / UnloadPrefabContents

Prefab contents được nạp để đọc hierarchy và components. Cặp load/unload phải được bảo vệ bởi `try/finally`.

Nếu validator quên unload, các prefab contents tạm có thể giữ tài nguyên/editor objects lâu hơn dự kiến và làm kết quả các lần chạy sau khó kiểm soát.

### C. Missing scripts

`GameObjectUtility.GetMonoBehavioursWithMissingScriptCount` kiểm tra từng GameObject trong hierarchy. Không chỉ kiểm tra root: script bị mất ở child có thể làm prefab vẫn nhìn bình thường nhưng chức năng phụ không hoạt động.

### D. RequiredReference reflection

Validator duyệt field trong class và các base classes. Với field có `[RequiredReference]`, nó xác nhận:

- Field được Unity serialize (public hoặc `[SerializeField]`, không có `[NonSerialized]`).
- Kiểu field là `UnityEngine.Object`.
- Giá trị tham chiếu không null theo quy tắc null của Unity.

Cách này cố ý chỉ hỗ trợ **direct object-reference fields**. Nếu attribute đặt trên list hoặc nested data, tool cần một rule riêng; không được báo PASS vì chưa quét tới.

### E. Catalog validation

- `contentId` duy nhất trong catalog.
- `displayNameKey` và `prefabId` không rỗng.
- `maxStack` và `basePrice` hợp lệ.
- `worldPrefab` thực sự là prefab asset.
- Prefab nằm trong folder dự kiến (warning nếu ngoài folder).
- Prefab có `PrefabIdentity` và stable ID khớp `prefabId`.

`contentId` khác `prefabId`: một definition là một khóa nội dung logic, còn prefab ID nhận diện prefab vật lý. Một prefab có thể được dùng bởi nhiều definition nếu thiết kế cho phép.

## 11. Tạo asset và chạy lần đầu

### Tạo prefab mẫu

1. Tạo GameObject `PF_IronOrePickup`.
2. Thêm `PrefabIdentity` và đặt `stableId = pickup_iron_ore`.
3. Thêm `WorldPickupView`.
4. Tạo child `VisualRoot`, thêm MeshRenderer/MeshFilter hoặc model prefab.
5. Tạo Collider trên root hoặc child theo cấu trúc dự án.
6. Gán `visualRoot` và `pickupCollider`.
7. Kéo GameObject vào `Assets/Game/Content/Prefabs/Pickups` để tạo prefab.
8. Xóa scene instance nếu không còn cần.

### Tạo definition

1. Chọn `Assets > Create > GAME_UNITY > Content > Content Definition`.
2. Đặt `contentId = item_iron_ore`.
3. Đặt `prefabId = pickup_iron_ore`.
4. Đặt `displayNameKey = item.iron_ore.name`.
5. Chọn category `QuestItem`.
6. Gán icon và `PF_IronOrePickup`.
7. Đặt `maxStack = 99`, `basePrice = 12`.
8. Lưu asset trong `Assets/Game/Content/Definitions`.

### Tạo catalog

1. Chọn `Assets > Create > GAME_UNITY > Content > Content Catalog`.
2. Đặt tên `MainContentCatalog`.
3. Thêm definition vừa tạo vào Entries.
4. Kéo folder Prefabs và catalog vào Editor tool.
5. Chạy Validate; kết quả mong đợi **0 Errors**.

Công cụ mẫu không tự tạo asset hay sửa reference. Việc tạo asset vẫn do người phát triển thực hiện trong Editor.

## 12. Phân biệt lỗi, cảnh báo và thông tin

Một validator tốt không nên coi mọi bất thường là lỗi build.

| Mức | Dùng khi | Ví dụ |
| --- | --- | --- |
| **Error** | Vi phạm hợp đồng bắt buộc, có nguy cơ làm game sai | Missing script, ID trùng, required reference null |
| **Warning** | Có thể hợp lệ nhưng cần người kiểm tra | Prefab ngoài folder, identity không bắt buộc |
| **Info** | Thông tin hỗ trợ review | Tổng prefab được quét, catalog entry count |

Trong code lab, danh sách hiện chủ yếu phát sinh **Error/Warning**; `Info` được giữ trong enum để mở rộng. Nếu nhóm muốn kiểm soát build, có thể đặt chính sách **Error block build**, Warning cần review hoặc cho phép theo whitelist.

### Tránh false positive

Một `WorldProp` chỉ dùng làm decoration có thể không cần `PrefabIdentity`. Nếu tool bắt buộc identity cho mọi prefab trong folder chung, team sẽ nhận cảnh báo sai liên tục.

Giải pháp:

- Quét các folder có schema rõ, hoặc
- Thêm `ValidationProfile` ScriptableObject với các rule per category, hoặc
- Cho phép chọn `Require identity` theo folder/loại asset, hoặc
- Tạo nhiều validator profile cho item/NPC/environment/UI.

Không giảm severity của lỗi thật chỉ để bảng report xanh.

## 13. Vì sao validator không tự sửa asset?

Một nút **Auto Fix All** nghe hấp dẫn nhưng dễ gây hỏng dữ liệu:

- Tự sinh stable ID có thể làm save reference cũ không còn khớp.
- Tự gán icon mặc định có thể che mất lỗi content authoring.
- Tự tạo Collider không biết hình dạng gameplay mong muốn.
- Tự xóa component bị missing có thể làm mất dữ liệu serialized quan trọng.
- Tự đổi `maxStack` hoặc `basePrice` là thay đổi luật game.
- Tự sửa catalog có thể làm thay đổi thứ tự hiển thị hoặc nội dung release.

Bài lab chỉ **đọc, báo và Ping asset**. Nếu sau này thêm auto-fix:

1. Mỗi rule phải có một fix cụ thể, có thể giải thích.
2. Hiển thị preview/diff trước khi apply.
3. Dùng Undo/SerializedObject/AssetDatabase APIs đúng cách.
4. Không ghi đè stable IDs hay economy values tự động.
5. Ghi asset paths đã thay đổi và cung cấp cách rollback.
6. Chạy validator lại sau khi apply.
7. Đặt auto-fix trong hành động riêng, không gắn vào nút Validate.

## 14. Mở rộng rule theo loại prefab

Khi dự án lớn hơn, ngoài `PrefabIdentity` và references, có thể thêm các profile kiểm tra chuyên môn:

| Loại prefab | Rule gợi ý | Lý do |
| --- | --- | --- |
| Pickup | Collider tồn tại, trigger policy đúng | Có thể nhặt |
| NPC | Animator/interaction anchor có mặt | Điều khiển/đối thoại |
| Weapon | Muzzle/hand socket tồn tại | Gắn đúng vị trí |
| Projectile | Rigidbody/collider/lifetime | Vật lý và cleanup |
| UI item icon | RectTransform/Image có mặt | Hiển thị |
| Audio emitter | AudioSource/clip theo category | Phát âm thanh |
| VFX | ParticleSystem và bounds hợp lý | Không bị cắt |
| Terrain prop | Static/LOD/collider policy | Streaming và performance |
| Network entity | Network identity/component đúng phiên bản | Đồng bộ multiplayer |
| Saveable chest | Stable ID, reward config, opened state adapter | Không cấp thưởng lặp |

Một rule nên được viết thành hàm có tên rõ, ví dụ `ValidatePickupPrefab`, thay vì dồn hàng trăm `if` vào `OnGUI`.

### Đừng nhầm validator asset với validator runtime

- Editor validator kiểm tra **cấu hình asset đã lưu**.
- Runtime guard kiểm tra dữ liệu có hợp lệ ở thời điểm game đang chạy.
- Integration test kiểm tra các object thực sự hoạt động trong scene.
- Build validation kiểm tra nội dung sau stripping/packaging/target-specific import.

Bốn lớp bổ trợ nhau; một công cụ Editor xanh không chứng minh game không có NullReferenceException.

## 15. Kiểm tra nested prefab và prefab variant

Unity hỗ trợ nested prefabs và variants. Validator cần hiểu phạm vi quét:

- Khi `LoadPrefabContents` một prefab, hierarchy có thể chứa nested prefab instances.
- Tool kiểm tra components trong hierarchy đã load, nhưng stable ID duplicate ở đây chỉ được thu cho **root prefab đang quét**.
- Một nested prefab cũng có thể xuất hiện như một asset riêng trong kết quả `FindAssets`.
- Prefab variant có thể kế thừa components/references từ base prefab; field override ở variant có thể thay đổi giá trị.
- Nếu base prefab thiếu reference nhưng variant override reference, cần test rule trên **prefab variant đã resolve** và xác định severity phù hợp.
- Một root prefab không có identity nhưng nested prefab có identity **không thỏa** hợp đồng root identity của bài lab.

### Chính sách ID cho variant

Chọn một trong hai cách và ghi rõ:

1. **Variant là một nội dung riêng:** đặt stable ID riêng trên root/override và kiểm tra duplicate toàn folder.
2. **Variant chỉ là biến thể hình thức của cùng nội dung:** dùng ID logic của definition ở catalog và không coi mỗi variant là một content entity mới.

Không để một nửa dự án dùng ID riêng, nửa còn lại dựa vào base prefab mà không có quy tắc.

## 16. Dùng kết quả validator trước khi build

Một workflow nội dung tích hợp:

```mermaid
flowchart TD
    A["Author edits prefab / definition"] --> B["Save assets"]
    B --> C["Run Prefab & Content Validator"]
    C --> D{"Errors?"}
    D -->|"Có"| E["Ping asset, sửa trong Inspector"]
    E --> C
    D -->|"Không"| F["Review warnings"]
    F --> G["Run scene/playmode smoke tests"]
    G --> H["Build target"]
    H --> I["Device QA"]
```

Nếu muốn gọi từ CI/build pipeline:

- Tách logic kiểm tra khỏi UI `EditorWindow` thành service có đầu vào rõ.
- Tạo `ValidationProfile` asset lưu folder/catalog/rules.
- Tạo static method được gọi bằng Unity batch mode/`-executeMethod` hoặc build preprocessor.
- Nếu có Error, trả exit code/build failure phù hợp pipeline.
- Lưu report vào artifact CI; không sửa source assets trong CI.
- Chạy cùng Unity version và packages với build agent.

**Không chạy batch method dựa vào trạng thái UI chưa được lưu**; CI cần profile/config asset tường minh để tái lập.

## 17. Kiểm thử chính công cụ Editor

Để chứng minh validator hoạt động, hãy cố tình tạo dữ liệu hợp lệ và không hợp lệ trong **QA copy** của project.

### Bộ fixture mẫu

- `PF_ValidPickup`: identity hợp lệ, references đủ.
- `PF_MissingIdentity`: thiếu component identity.
- `PF_EmptyIdentity`: có component nhưng stable ID rỗng.
- `PF_DuplicateIdentityA/B`: hai prefab trùng stable ID.
- `PF_MissingScript`: một component script đã bị xóa/đổi tên trong QA fixture.
- `PF_MissingVisual`: `visualRoot` null.
- `PF_OptionalAudioEmpty`: audio null nhưng không có RequiredReference.
- `DEF_Valid`: definition hợp lệ.
- `DEF_DuplicateContentId`: content ID trùng.
- `DEF_BadStack`: maxStack = 0.
- `DEF_NegativePrice`: basePrice âm.
- `CAT_InvalidPrefabId`: prefabId không khớp identity.

Không xóa script khỏi project production để tạo fixture missing-script. Dùng bản QA hoặc một project test.

### Kết quả mong đợi

| Fixture | Kết quả |
| --- | --- |
| `PF_ValidPickup` | Không có Error |
| `PF_MissingIdentity` | Error nếu require identity bật |
| `PF_EmptyIdentity` | Error |
| `PF_DuplicateIdentityA/B` | Asset được quét sau báo duplicate và chỉ đường dẫn asset đầu tiên |
| `PF_MissingScript` | Error với số missing scripts |
| `PF_MissingVisual` | Error đúng hierarchy/component/field |
| `PF_OptionalAudioEmpty` | Không có Error |
| `DEF_Valid` | Không có Error |
| `DEF_DuplicateContentId` | Error |
| `DEF_BadStack` | Error |
| `DEF_NegativePrice` | Error |
| `CAT_InvalidPrefabId` | Error |

## 18. Ma trận kiểm thử PCV-01 đến PCV-30

Mỗi ca ghi Unity version, Editor platform, asset folder, catalog asset, trạng thái fixture và report. Chỉ đánh **PASS** khi kết quả thực tế khớp expected.

| Mã | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **PCV-01** | Mở menu validator | Cửa sổ hiển thị |
| **PCV-02** | Chọn folder prefab hợp lệ | Folder path được chấp nhận |
| **PCV-03** | Không chọn folder | Error, không quét path rỗng |
| **PCV-04** | Chọn một asset không phải folder | Error rõ ràng |
| **PCV-05** | Folder không có prefab | Warning “No prefab assets” |
| **PCV-06** | Folder có nhiều subfolders | Prefab trong subfolders được quét |
| **PCV-07** | Prefab root có identity hợp lệ | Không báo missing identity |
| **PCV-08** | Prefab thiếu root identity khi rule bật | Error |
| **PCV-09** | Identity có stable ID rỗng | Error |
| **PCV-10** | Hai prefab trùng stable ID | Error chỉ ra đường dẫn asset đầu tiên |
| **PCV-11** | Missing script trên root | Error |
| **PCV-12** | Missing script trên child | Error |
| **PCV-13** | RequiredReference Transform null | Error đúng field |
| **PCV-14** | RequiredReference Collider null | Error đúng field |
| **PCV-15** | Optional AudioSource null | Không báo lỗi required |
| **PCV-16** | RequiredReference đặt trên field không serialize | Warning |
| **PCV-17** | RequiredReference đặt trên field không phải Unity Object | Error |
| **PCV-18** | Prefab có nested child references hợp lệ | Không false positive |
| **PCV-19** | Prefab variant override required ref | Đánh giá giá trị resolved theo policy |
| **PCV-20** | Không gán catalog | Error |
| **PCV-21** | Catalog entries null/empty | Error |
| **PCV-22** | Catalog có entry null | Error và tiếp tục kiểm tra entry khác |
| **PCV-23** | Hai definitions trùng contentId | Error |
| **PCV-24** | displayNameKey rỗng | Error |
| **PCV-25** | Icon null | Error từ RequiredReference |
| **PCV-26** | worldPrefab không phải prefab asset | Error |
| **PCV-27** | prefabId không khớp stableId | Error |
| **PCV-28** | maxStack = 0 hoặc basePrice âm | Error |
| **PCV-29** | Bấm Ping ở một issue | Asset tương ứng được chọn và ping |
| **PCV-30** | Chạy Validate nhiều lần liên tiếp | Không sửa asset, không tăng object count do prefab contents bị giữ lại |

### Bằng chứng

Lưu ảnh cửa sổ validator với Errors/Warnings, asset path và fixture ID, Console summary, trạng thái trước/sau khi sửa fixture, và bằng chứng `LoadPrefabContents` luôn được `UnloadPrefabContents`.

Nếu chạy CI, lưu report và exit status.

## 19. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Menu Tools không xuất hiện | Script không compile hoặc nằm trong assembly sai | Console compile errors, Editor folder/asmdef |
| Không kéo được folder vào field | Dùng sai object type hoặc folder không nằm trong Assets | Kiểm tra DefaultAsset và Project path |
| FindAssets không tìm thấy prefab | Folder path sai hoặc prefab ở folder khác | GetAssetPath, folder scope |
| LoadPrefabContents throw | Prefab/import/dependency lỗi | Asset path, Console, try/finally |
| Prefab không unload sau exception | Thiếu finally hoặc root reference mất | Kiểm tra code cleanup |
| Missing script không báo | Chỉ kiểm tra root hoặc API count sai vị trí | Duyệt mọi Transform con |
| Required reference optional bị báo | Attribute đặt sai field | Chỉ đánh dấu field thực sự bắt buộc |
| RequiredReference không thấy null | Field không serialized/nested data | Kiểm tra contract, mở rộng SerializedProperty traversal |
| Duplicate ID false positive | Variant policy chưa rõ | Xác định identity theo root/variant |
| Catalog báo prefab ngoài folder | Asset nằm ngoài phạm vi scan | Sửa reference hoặc folder policy |
| Prefab identity đúng nhưng catalog mismatch | prefabId nhập sai | Đối chiếu stableId và content definition |
| Ping không chọn đúng asset | Asset path rỗng hoặc subasset path | Load main asset at path và kiểm tra result |
| Validate chậm | Quét quá rộng, nhiều nested assets, reflection | Chia folder/profile, cache có invalidation |
| Validate làm scene đang mở thay đổi | Dùng Instantiate/modify scene objects | Chuyển sang LoadPrefabContents và không ghi |
| Tool không thấy lỗi runtime | Rule chưa bao phủ hành vi | Bổ sung PlayMode/Integration tests |
| CI pass nhưng máy dev fail | Khác Unity/package/version hoặc asset import | Đồng bộ Editor và build agent |
| Build vẫn có missing shader | Validator chỉ kiểm tra prefab/content schema | Thêm shader/build validation riêng |

## 20. An toàn, hiệu năng và độ tin cậy của Editor tool

### Nguyên tắc an toàn

- **Read-only mặc định:** Validate không sửa prefab, catalog hoặc scene.
- **Try/finally:** luôn unload prefab contents.
- **Scope rõ:** chỉ quét folder người dùng chọn.
- **Không chạy trong Player:** editor code nằm trong Editor-only assembly.
- **Không sinh ID tự động:** tránh phá save compatibility.
- **Không xóa missing components:** chỉ báo để người phát triển quyết định.
- **Không giữ GameObject tạm:** không cache loaded prefab roots qua nhiều lượt validate.
- **Báo lỗi có path:** người dùng tìm được asset gây lỗi.
- **Không chặn thao tác Editor vô hạn:** nếu folder lớn, có thể thêm progress bar/cancel có cleanup an toàn.

### Tối ưu khi có hàng nghìn prefab

- Chia folder theo domain và validation profile.
- Lưu kết quả theo asset GUID + dependency hash nếu thật sự cần cache.
- Invalidation cache khi asset hoặc dependency thay đổi; cache sai nguy hiểm hơn scan chậm.
- Có thể chuyển sang `EditorApplication.update` để xử lý theo batch, giữ Editor responsive.
- Dùng `AssetDatabase.StartAssetEditing` chỉ khi thật sự có batch asset writes; validator read-only **không cần** gọi.
- Không gọi `AssetDatabase.Refresh()` sau mỗi prefab.
- Tránh log từng field hợp lệ; chỉ log summary và issues.
- Nếu có 10.000 prefab, đo thời gian quét và profile Editor trước khi tối ưu.

## 21. Mở rộng sang rule profiles và kiểm tra cấu hình build

Khi game có nhiều nhóm nội dung, một bộ rule chung có thể quá cứng. Có thể thêm `PrefabValidationProfile` ScriptableObject với folder scope, component bắt buộc theo category, required fields theo type, rule layer/tag/collider, ID allowlist có lý do, catalog liên quan và severity per rule.

| Profile | Scope | Rule đặc trưng |
| --- | --- | --- |
| `ItemsProfile` | `Content/Prefabs/Items` | PrefabIdentity, icon, worldPrefab, stack/price |
| `NpcProfile` | `Content/Prefabs/NPCs` | Animator, interaction point, dialogue config |
| `PickupsProfile` | `Content/Prefabs/Pickups` | Collider, pickup script, visual root |
| `UiProfile` | `Content/Prefabs/UI` | Canvas hierarchy, TMP references |
| `WorldPropsProfile` | `Content/Prefabs/Environment` | LOD/collider/static flags |

Có thể thêm validation theo target:

- Android không dùng texture vượt max size theo policy.
- Addressables group/labels hợp lệ.
- Shader variant có trong build.
- Scene references nằm trong Build Profiles.
- Localization keys tồn tại trong table.
- Audio clips có compression/load type phù hợp.
- Prefab không phụ thuộc asset chỉ tồn tại trong Editor.

Đây là **các rule mở rộng**, không có sẵn trong code mẫu. Không tuyên bố validator hiện tại đã kiểm tra shader stripping, Addressables catalog hay localization database.

## 22. Từ Editor validation đến build pipeline

Một workflow tích hợp:

1. Content author tạo prefab và definition.
2. Người phát triển chạy Editor validator trước khi mở Pull Request.
3. Review issues, sửa trong Inspector/Prefab Mode.
4. Chạy validator lại để xác nhận không còn Error.
5. Chạy scene/PlayMode smoke tests.
6. CI chạy cùng validation profile ở batch mode.
7. Build target.
8. Device QA xác minh nội dung thực tế sau import/stripping.
9. Release lưu manifest/version của catalog và content assets.

Nếu muốn gọi từ CI/build pipeline:

- Tách logic kiểm tra khỏi UI `EditorWindow` thành service có đầu vào rõ.
- Tạo `ValidationProfile` asset lưu folder/catalog/rules.
- Tạo static method được gọi bằng Unity batch mode/`-executeMethod` hoặc build preprocessor.
- Nếu có Error, trả exit code/build failure phù hợp pipeline.
- Lưu report vào artifact CI; không sửa source assets trong CI.
- Chạy cùng Unity version và packages với build agent.

**Không chạy batch method dựa vào trạng thái UI chưa được lưu**; CI cần profile/config asset tường minh để tái lập.

## 23. Bài tập tổng hợp

### Bối cảnh GAME_UNITY

Một dự án game có thư mục `Assets/Game/Content/Prefabs` chứa pickup, item và interactable prefabs; catalog `MainContentCatalog` chứa các `ContentDefinition`.

Quy ước nhóm:

- Mỗi content prefab có `PrefabIdentity` trên root.
- `stableId` duy nhất, không rỗng.
- `ContentDefinition.contentId` duy nhất trong catalog.
- `prefabId` phải khớp `PrefabIdentity.stableId`.
- Icon và world prefab bắt buộc.
- `displayNameKey` bắt buộc.
- `maxStack >= 1`, `basePrice >= 0`.
- `pickupAudio` là optional; `visualRoot` và `pickupCollider` là required.
- Validator chỉ được đọc asset và báo lỗi; không được tự sửa.

Fixture QA được tạo trong bản test:

| Fixture | Trạng thái |
| --- | --- |
| `PF_Ore_A` | Identity `pickup_ore_a`, required refs đủ |
| `PF_Ore_B` | Identity `pickup_ore_b`, required refs đủ |
| `PF_NoIdentity` | Không có PrefabIdentity |
| `PF_EmptyId` | stableId rỗng |
| `PF_DuplicateId` | stableId `pickup_ore_a` |
| `PF_MissingVisual` | `visualRoot` null |
| `PF_OptionalAudio` | `pickupAudio` null |
| `DEF_Ore_A` | contentId `item_ore_a`, prefabId `pickup_ore_a`, stack 99, price 12 |
| `DEF_Ore_B` | contentId `item_ore_b`, prefabId `pickup_ore_b`, stack 50, price 8 |
| `DEF_DuplicateContent` | contentId `item_ore_a` |
| `DEF_BadStack` | maxStack = 0 |
| `DEF_BadPrice` | basePrice = -5 |
| `DEF_MismatchPrefab` | prefabId không khớp prefab stableId |

### Nhiệm vụ

1. Vẽ luồng từ EditorWindow đến AssetDatabase, PrefabUtility, component validation và catalog validation.
2. Giải thích vì sao runtime state không được ghi vào `ContentDefinition`.
3. Nêu cách xác định required reference mà không coi mọi null là lỗi.
4. Viết `PrefabIdentity` có stable ID và giải thích vì sao không dùng `GetInstanceID()`.
5. Xác định những fixture nào cần Error, Warning hoặc không có issue.
6. Giải thích vì sao `PF_OptionalAudio` không được báo lỗi.
7. Thiết kế `ContentDefinition` có contentId, prefabId, localization key, icon, prefab, stack và price.
8. Dùng `AssetDatabase.FindAssets` quét thư mục và subfolders.
9. Nêu lý do `LoadPrefabContents` phải đi cùng `UnloadPrefabContents` trong `finally`.
10. Mở rộng validator để báo missing scripts ở child GameObjects.
11. Phân biệt duplicate `contentId` với duplicate `PrefabIdentity.stableId`.
12. Giải thích vì sao prefab ngoài folder nên là Warning hoặc Error tùy policy.
13. Viết test xác minh validator không làm thay đổi asset khi bấm nhiều lần.
14. Chọn ít nhất 15 ca trong PCV-01–PCV-30 và ghi expected/actual/evidence.
15. Đề xuất một validation profile riêng cho NPC hoặc UI prefab.
16. Giải thích những lỗi nào cần PlayMode/Player test thay vì Editor asset scan.

## 24. Đáp án tự đối chiếu

### A. Fixture dự kiến

| Fixture | Kết quả mong đợi |
| --- | --- |
| `PF_Ore_A` | Không lỗi |
| `PF_Ore_B` | Không lỗi |
| `PF_NoIdentity` | Error nếu yêu cầu identity trên mọi prefab |
| `PF_EmptyId` | Error |
| `PF_DuplicateId` | Error trùng `pickup_ore_a` |
| `PF_MissingVisual` | Error required reference null |
| `PF_OptionalAudio` | Không lỗi về audio |
| `DEF_Ore_A` | Không lỗi nếu prefab/icon hợp lệ |
| `DEF_Ore_B` | Không lỗi nếu prefab/icon hợp lệ |
| `DEF_DuplicateContent` | Error trùng content ID |
| `DEF_BadStack` | Error |
| `DEF_BadPrice` | Error |
| `DEF_MismatchPrefab` | Error |

`PF_NoIdentity` có thể là Warning/không lỗi nếu folder chứa nhiều loại prefab và policy không yêu cầu identity. **Expected phụ thuộc validation profile**, phải ghi trước khi chạy.

### B. Hai loại ID

- `contentId` định danh một nội dung logic trong catalog.
- `stableId` định danh prefab vật lý.
- `prefabId` trong definition liên kết hai loại dữ liệu.
- Hai definitions có thể cùng tham chiếu một prefab nếu game hỗ trợ nhiều biến thể logic; khi đó content IDs khác nhau nhưng prefabId có thể giống.

### C. Required reference

Dùng `[RequiredReference]` trên field serialized thực sự bắt buộc. `visualRoot` và `pickupCollider` null là lỗi; `pickupAudio` optional nên không bị báo. Nếu một field list hoặc nested object cần rule, phải mở rộng validator; code hiện tại không tự bao phủ.

### D. Asset scan và cleanup

`FindAssets("t:Prefab", folder)` tìm prefab trong scope; mỗi path được load bằng `PrefabUtility.LoadPrefabContents`. Dù validation pass hay exception, `UnloadPrefabContents` trong `finally` phải chạy. Tool không instantiate vào scene đang mở và không ghi asset.

### E. Vì sao Editor validation chưa đủ?

Một prefab có thể không missing scripts nhưng collider đặt sai layer, NPC không tìm được NavMesh, animation controller thiếu state hoặc shader bị strip trên Android. Các trường hợp đó cần rule chuyên môn, PlayMode tests, build validation hoặc test trên thiết bị đích.

### F. Quyết định release

Chỉ cho nội dung qua static validation khi các lỗi theo hợp đồng đã được xử lý. Sau đó vẫn phải chạy gameplay tests, build target và device QA. **Không có Error không đồng nghĩa không có bug.**

## 25. Ghi nhớ

- **Editor validator kiểm tra asset đã lưu**, còn runtime validation và PlayMode test kiểm tra hành vi khi game chạy.
- **Xác định schema và folder scope trước khi viết tool** để tránh false positives.
- **`PrefabIdentity` dùng stable ID**, không dùng instance ID hoặc tên GameObject làm khóa lưu lâu dài.
- **`ContentDefinition` và `ContentCatalog` chứa cấu hình**, không chứa tiến trình runtime của người chơi.
- **`RequiredReferenceAttribute` phân biệt reference bắt buộc và optional**, tránh báo lỗi mọi trường null.
- **`AssetDatabase.FindAssets` quét prefab assets**, không phải các instance đang tồn tại trong scene.
- **`PrefabUtility.LoadPrefabContents` luôn phải được giải phóng trong `finally`**.
- **Missing scripts phải được kiểm tra cả root lẫn child GameObjects**.
- **Catalog validator cần kiểm tra ID, reference, localization key, category và giới hạn số liệu**.
- **Một content ID khác một prefab ID**; definition liên kết chúng theo quy tắc rõ.
- **Tool nên read-only mặc định**; không tự xóa script, tạo ID, sửa giá hoặc thay reference.
- **Nested prefab và variant cần policy ID rõ ràng**, tránh false positives và restore nhầm.
- **Kết quả phải có severity, asset path và cách mở đúng asset** để người phát triển xử lý nhanh.
- **CI nên dùng chung validation service/profile** với EditorWindow để kết quả nhất quán.
- **Static validation PASS không thay scene integration, Player build và device QA**.

Câu hỏi quyết định của bài **GAME_UNITY** là: **“Trước khi nội dung đi vào scene và bản build, công cụ Editor có phát hiện được prefab thiếu thành phần, reference bắt buộc bị bỏ trống, identity trùng và catalog sai cấu hình — đồng thời chỉ ra đúng asset để sửa mà không tự làm thay đổi dữ liệu không?”** Một validator hữu ích không cố dự đoán mọi lỗi gameplay; nó biến các quy ước nội dung quan trọng thành **quy tắc kiểm tra lặp lại được**, để team phát hiện lỗi sớm và phát hành nội dung có kiểm soát.
