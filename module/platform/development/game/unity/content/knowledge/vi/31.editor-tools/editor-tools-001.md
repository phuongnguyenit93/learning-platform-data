# Viết custom inspector và property drawer cho dữ liệu dự án

## 1. Vì sao dự án Unity cần công cụ Inspector riêng?

Trong một game Unity, designer có thể phải chỉnh hàng trăm cấu hình: các đợt xuất hiện kẻ địch, thông số vũ khí, hiệu ứng âm thanh, cường độ ánh sáng, số lượng vật phẩm rơi và ngưỡng độ khó. Dữ liệu thường được lưu bằng `ScriptableObject`, field `[SerializeField]` trên `MonoBehaviour` hoặc các lớp `[Serializable]` nằm bên trong.

Inspector mặc định giúp hiển thị và sửa field nhanh chóng, nhưng khi dữ liệu phức tạp, nó có thể trở thành nguồn sai sót: designer quên chọn Prefab, nhập số âm, không biết trường nào liên quan nhau, hoặc khó đọc một danh sách 20 đợt spawn. **Custom Inspector** và **Property Drawer** cho phép phát triển giao diện biên tập phù hợp với nghiệp vụ mà vẫn dùng hệ thống serialization của Unity.

Bài thuộc chương **Công cụ Editor** của module `GAME_UNITY`. Nội dung nối trực tiếp với cấu trúc Scene/GameObject/Prefab, lập trình C# và `MonoBehaviour`, dùng `ScriptableObject` làm dữ liệu, đồng thời hạn chế chi phí và lỗi khi nhóm phát triển tạo nội dung cho build chạy trên thiết bị đích.

Sau bài, bạn có thể:

1. Phân biệt `Editor`/`CustomEditor` với `PropertyDrawer`/`CustomPropertyDrawer` và biết khi nào sử dụng.
2. Viết một `ScriptableObject` chứa danh sách đợt spawn, một Custom Inspector và một Property Drawer dùng chung.
3. Dùng `SerializedObject` và `SerializedProperty` để hỗ trợ **Undo/Redo, multi-object editing, Prefab overrides và dữ liệu được lưu**.
4. Kiểm tra dữ liệu bằng một hàm validation không phụ thuộc UnityEditor; có thể chạy từ Inspector và trình đơn Tools.
5. Biết những hạn chế của IMGUI, UI Toolkit, editor-only assemblies, domain reload và chi phí repaint.
6. Thiết kế các ca thử để xác nhận công cụ Editor không làm hỏng dữ liệu gameplay.

**Nguyên tắc:** công cụ Editor giúp **người tạo nội dung** làm việc chính xác và nhanh hơn; nó không thay thế logic validation ở runtime, không được làm thay đổi dữ liệu ngoài ý muốn khi Inspector chỉ được vẽ lại và không được đưa code phụ thuộc `UnityEditor` vào Player build.

## 2. Bản đồ kiến trúc: dữ liệu, nơi hiển thị và nơi sử dụng

```mermaid
flowchart TD
    Asset[EncounterDefinition ScriptableObject] --> Serialization[Unity SerializedObject / SerializedProperty]
    Serialization --> Inspector[Custom Inspector cho asset]
    Inspector --> Drawer[Property Drawer cho từng SpawnWave]
    Asset --> Game[SpawnManager runtime đọc dữ liệu]
    Validation[TryValidate - không sửa dữ liệu] --> Inspector
    Validation --> Batch[Menu Tools kiểm tra nhiều asset]
    Inspector --> Undo[Undo / Asset Save / Multi-edit]
```

| Công cụ | Phạm vi can thiệp | Trường hợp thích hợp |
| --- | --- | --- |
| **Inspector mặc định** | Field đã được Unity serialize trên Component/asset | Dữ liệu ít, cấu trúc rõ; thường là điểm khởi đầu tốt nhất. |
| **Custom Inspector** | Giao diện cho toàn bộ một loại `UnityEngine.Object`, ví dụ `MonoBehaviour` hoặc `ScriptableObject` | Nhóm field, hướng dẫn workflow, nút kiểm tra/bake hoặc cảnh báo nghiệp vụ. |
| **Property Drawer theo kiểu** | Cách hiển thị một lớp `[Serializable]` hoặc cấu trúc nested trong nhiều Inspector | Một dòng SpawnWave, cấu hình Range, các nhóm field lặp ở nhiều nơi. |
| **Property Drawer theo Attribute** | Cách hiển thị field được đánh dấu bằng một `PropertyAttribute` | Quy ước chỉnh sửa field cụ thể như ngưỡng, tham chiếu hoặc nhãn cảnh báo. |
| **EditorWindow** | Công cụ cửa sổ riêng, làm việc với nhiều asset/scene | Trình quản lý nội dung, dashboard, batch operation phức tạp. |
| **MenuItem / AssetPostprocessor** | Lệnh kiểm tra hoặc tác vụ theo sự kiện của Editor | Batch validation, import rule; không phải một trường nhập dữ liệu thay thế Inspector. |

**Khác biệt cốt lõi:** `[CustomEditor(typeof(EncounterDefinition))]` chỉ tác động Inspector của loại asset đó; `[CustomPropertyDrawer(typeof(SpawnWave))]` có thể hiển thị mọi `SpawnWave` được Unity serialize, dù nó nằm trong EncounterDefinition, một Component trên GameObject hay một asset khác.

## 3. Đặt mã đúng assembly để build không lỗi

Hãy hình dung cấu trúc tệp sau trong project của người học:

```text
Assets/
├── Scripts/
│   ├── Gameplay/
│   │   └── EncounterDefinition.cs         (runtime)
│   └── Editor/
│       ├── EncounterDefinitionEditor.cs   (editor only)
│       ├── SpawnWaveDrawer.cs             (editor only)
│       └── EncounterAssetValidator.cs     (editor only)
└── GameData/
    └── Encounters/
        ├── Forest_01.asset
        └── BossRoom.asset
```

Các đường dẫn trên là **cách tổ chức mẫu**, không phải file bắt buộc có sẵn. Trong dự án dùng Assembly Definition (`.asmdef`), thay vì chỉ dựa vào thư mục `Editor`, cần bảo đảm assembly chứa mã `UnityEditor` là **Editor-only** và tham chiếu được assembly runtime có `EncounterDefinition`. Không để assembly runtime tham chiếu ngược tới Editor assembly.

| Quy tắc | Lý do |
| --- | --- |
| `using UnityEditor;` chỉ trong mã Editor | Namespace này không có trong Player build thông thường. |
| Lớp dữ liệu và validation thuần được đặt trong runtime assembly | Cả Inspector và gameplay có thể đọc, không nhân đôi quy tắc. |
| File `.asset` chỉ chứa dữ liệu Unity serialize | Chỉnh Inspector không đồng nghĩa phải tự ghi JSON/YAML cho asset. |
| Không thêm `UnityEditor` vào ScriptableObject runtime | Tránh lỗi build và phụ thuộc giữa công cụ tác giả với gameplay. |
| Cấu hình custom drawer được kiểm tra với Prefab, list và nested field | Một drawer có thể chạy ở rất nhiều Inspector, không chỉ asset thử nghiệm. |

**Lưu ý về tên file:** Với MonoBehaviour và ScriptableObject được Unity nhận diện thông thường, tên file nên khớp tên lớp public chính để tránh vấn đề tìm script/attach trong Editor. Mỗi ví dụ đặt trong file độc lập tương ứng.

## 4. Dữ liệu runtime: `EncounterDefinition` và `SpawnWave`

Ta xây một asset mô tả một cuộc chạm trán chiến đấu. Mỗi đợt spawn có tên, Prefab kẻ địch, số lượng và thời gian giãn cách. Designer có thể sắp thứ tự các đợt mà không sửa C# gameplay.

### `EncounterDefinition.cs`

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public sealed class SpawnWave
{
    [SerializeField] private string waveName = "Wave";
    [SerializeField] private GameObject enemyPrefab;
    [SerializeField, Min(1)] private int count = 3;
    [SerializeField, Min(0f)] private float intervalSeconds = 0.5f;

    public string WaveName => waveName;
    public GameObject EnemyPrefab => enemyPrefab;
    public int Count => count;
    public float IntervalSeconds => intervalSeconds;
}

[CreateAssetMenu(
    fileName = "Encounter_",
    menuName = "GAME_UNITY/Encounter Definition")]
public sealed class EncounterDefinition : ScriptableObject
{
    [SerializeField] private string encounterId = "forest_01";
    [SerializeField] private bool repeatable;
    [SerializeField] private List<SpawnWave> waves =
        new List<SpawnWave>();

    public string EncounterId => encounterId;
    public bool Repeatable => repeatable;
    public IReadOnlyList<SpawnWave> Waves => waves;

    // Chỉ kiểm tra: KHÔNG tự sửa asset, không phụ thuộc UnityEditor.
    public bool TryValidate(out string message)
    {
        if (string.IsNullOrWhiteSpace(encounterId))
        {
            message = "Encounter ID không được rỗng.";
            return false;
        }

        if (waves == null || waves.Count == 0)
        {
            message = "Cần ít nhất một SpawnWave.";
            return false;
        }

        for (int i = 0; i < waves.Count; i++)
        {
            SpawnWave wave = waves[i];
            if (wave == null)
            {
                message = $"Wave {i + 1} là null.";
                return false;
            }

            if (string.IsNullOrWhiteSpace(wave.WaveName))
            {
                message = $"Wave {i + 1} chưa có tên.";
                return false;
            }

            if (wave.EnemyPrefab == null)
            {
                message = $"Wave {i + 1} chưa gán Enemy Prefab.";
                return false;
            }

            if (wave.Count < 1 || wave.IntervalSeconds < 0f ||
                float.IsNaN(wave.IntervalSeconds) ||
                float.IsInfinity(wave.IntervalSeconds))
            {
                message = $"Wave {i + 1} có số lượng/timing sai.";
                return false;
            }
        }

        message = "Dữ liệu encounter hợp lệ.";
        return true;
    }
}
```

**Giải thích lựa chọn:**

- `[Serializable]` cho phép Unity serialize các field đủ điều kiện của `SpawnWave` khi lớp được chứa trong `ScriptableObject`. Một lớp C# thuần **không** tự trở thành asset độc lập chỉ vì có attribute này.
- `[SerializeField] private` giúp lưu field trong asset mà không buộc public setter cho code gameplay. Các property `WaveName` và `Count` chỉ cho phần runtime đọc.
- `[Min]` hỗ trợ nhập liệu trong Inspector, nhưng không bảo đảm dữ liệu tạo từ code, deserialization cũ hoặc pipeline nhập dữ liệu bên ngoài luôn hợp lệ. Vì vậy `TryValidate` kiểm tra lại.
- `IReadOnlyList<SpawnWave>` diễn đạt ý định đọc; nó **không phải bản sao bất biến sâu**: nếu cần tuyệt đối ngăn sửa runtime, thiết kế mô hình data/command chặt chẽ hơn.
- Validation không `Instantiate`, không sửa `AssetDatabase` và không gọi `EditorUtility.SetDirty`. Đây là quy tắc nghiệp vụ có thể dùng khi build/game tải dữ liệu, trong test, hoặc khi làm công cụ Editor.

### Cách tạo asset

Trong Project Window chọn **Create → GAME_UNITY → Encounter Definition**, tạo `Forest_01.asset` và điền dữ liệu thử với hai đợt. Nếu chưa có Custom Inspector/Drawer, Unity vẫn hiển thị các field được serialize qua Inspector mặc định. Đây là **baseline cần chạy được trước** khi custom giao diện.

**Không trộn dữ liệu thiết kế với tiến độ runtime:** `EncounterDefinition` là asset dùng chung giữa các Scene/instance. Đừng lưu “đã spawn tới wave thứ mấy” bằng cách thay field trong asset. `SpawnManager` nên giữ trạng thái chạy của một encounter riêng; chỉ đọc cấu hình từ asset.

## 5. SerializedObject và SerializedProperty: đường ghi dữ liệu an toàn

Khi Inspector chỉnh một Unity object, hệ serialization cho phép Unity quản lý undo stack, multi-edit, object references, prefab override và trạng thái dirty. Những thao tác đúng nên đi theo luồng:

```mermaid
flowchart LR
    GUI[Inspector UI] --> Update[serializedObject.Update]
    Update --> Properties[Read / edit SerializedProperty]
    Properties --> Apply[ApplyModifiedProperties]
    Apply --> Unity[Undo + Serialization + Dirty Tracking]
    Unity --> Asset[Asset lưu trên đĩa theo Unity]
```

Một mẫu cơ bản:

```csharp
serializedObject.Update();
EditorGUILayout.PropertyField(
    serializedObject.FindProperty("encounterId"));
serializedObject.ApplyModifiedProperties();
```

Trong đoạn trên, `EditorGUILayout` thuộc namespace `UnityEditor`, chỉ gọi trong Editor assembly. `FindProperty("encounterId")` tham chiếu tên **serialized field**, không phải property C# `EncounterId` hay nhãn hiển thị trên Inspector.

| Cách sửa | Khi phù hợp | Điều phải kiểm soát |
| --- | --- | --- |
| `SerializedProperty.stringValue/intValue/...` | Chỉnh field đã được serialize | Gọi `Update`/`ApplyModifiedProperties`; xử lý mixed values khi multi-edit. |
| `EditorGUILayout.PropertyField` | Muốn giữ UX và drawer chuẩn cho field | Chọn `includeChildren` đúng với list/nested struct/class. |
| Ghi trực tiếp `target.someField = ...` | Phép biến đổi nghiệp vụ không qua property serialization | `Undo.RecordObject` trước khi sửa, đánh dấu dirty khi cần, xử lý Prefab instance overrides. |
| `SerializedObject` cho nhiều targets | Multi-object editing | Không giả định mọi target có danh sách cùng độ dài hoặc giá trị giống nhau. |

**Sai lầm hay gặp:** vẽ `EditorGUILayout.IntField`, ghi trực tiếp vào một field của `target` trong mỗi `OnInspectorGUI` rồi không ghi Undo. Hậu quả: `Ctrl+Z` không hoạt động đúng, asset có thể không lưu hoặc giá trị override của Prefab không được ghi nhận như mong muốn.

## 6. Viết Custom Inspector cho toàn bộ EncounterDefinition

Custom Inspector sau vẫn dùng `SerializedProperty` để vẽ những field chính, dành nút Validate và cảnh báo riêng cho nghiệp vụ. Nó không biến mọi field thành controls tự viết, vì các controls Unity chuẩn thường hỗ trợ serialization và drag/drop tốt hơn.

### `EncounterDefinitionEditor.cs`

Đặt file **trong Editor-only assembly**:

```csharp
using UnityEditor;
using UnityEngine;

[CustomEditor(typeof(EncounterDefinition))]
[CanEditMultipleObjects]
public sealed class EncounterDefinitionEditor : Editor
{
    private SerializedProperty encounterId;
    private SerializedProperty repeatable;
    private SerializedProperty waves;

    private string lastValidationMessage;
    private MessageType lastValidationType = MessageType.Info;

    private void OnEnable()
    {
        encounterId = serializedObject.FindProperty("encounterId");
        repeatable = serializedObject.FindProperty("repeatable");
        waves = serializedObject.FindProperty("waves");
    }

    public override void OnInspectorGUI()
    {
        serializedObject.Update();

        EditorGUILayout.LabelField(
            "Encounter Design", EditorStyles.boldLabel);
        EditorGUILayout.HelpBox(
            "Chỉnh cấu hình spawn. Nút Validate chỉ kiểm tra, " +
            "không tự sửa dữ liệu.",
            MessageType.Info);

        EditorGUILayout.PropertyField(encounterId);
        EditorGUILayout.PropertyField(repeatable);

        EditorGUILayout.Space();
        EditorGUILayout.LabelField(
            "Spawn Waves", EditorStyles.boldLabel);
        EditorGUILayout.PropertyField(waves, true);

        // Apply trước khi đọc target để validate phiên bản mới nhất.
        serializedObject.ApplyModifiedProperties();

        EditorGUILayout.Space();
        using (new EditorGUI.DisabledScope(
            serializedObject.isEditingMultipleObjects))
        {
            if (GUILayout.Button("Validate Encounter"))
            {
                var data = (EncounterDefinition)target;
                bool valid = data.TryValidate(out string message);
                lastValidationMessage = message;
                lastValidationType = valid
                    ? MessageType.Info : MessageType.Warning;
            }
        }

        if (serializedObject.isEditingMultipleObjects)
        {
            EditorGUILayout.HelpBox(
                "Đang chỉnh nhiều asset. Dùng lệnh batch validation " +
                "để kiểm tra từng asset riêng.",
                MessageType.Info);
        }

        if (!string.IsNullOrEmpty(lastValidationMessage))
        {
            EditorGUILayout.HelpBox(
                lastValidationMessage, lastValidationType);
        }
    }
}
```

### Vì sao cấu trúc này an toàn hơn việc tự gán field?

1. `[CustomEditor(typeof(EncounterDefinition))]` xác định đúng loại asset.
2. `[CanEditMultipleObjects]` cho Inspector hỗ trợ chọn nhiều asset; việc hiển thị/sửa những field qua `SerializedProperty` vẫn do Unity xử lý.
3. `OnEnable` cache tham chiếu property, tránh tìm bằng chuỗi trên mỗi lần vẽ. Tên field phải khớp dữ liệu runtime.
4. `serializedObject.Update()` đồng bộ snapshot serialized; `ApplyModifiedProperties()` áp dụng thay đổi và tương tác với hệ thống Undo/dirty của Unity.
5. `EditorGUILayout.PropertyField(waves, true)` vẽ list, cho phép custom drawer dành cho kiểu `SpawnWave` xuất hiện ở từng phần tử.
6. Nút Validate gọi hàm runtime **chỉ đọc** sau khi Apply; không tạo thêm bản sao Prefab, không âm thầm chỉnh asset khi Inspector repaint.

**Đừng dùng `TryValidate` để liên tục sửa count, đổi prefab hoặc xóa wave trong `OnInspectorGUI`.** IMGUI chạy qua nhiều sự kiện `Layout`/`Repaint`/input; mutation ngoài thay đổi do người dùng yêu cầu có thể lặp nhiều lần. Validation nên báo lỗi để designer quyết định sửa, hoặc cung cấp nút **Fix** riêng có Undo và phạm vi rõ.

### Multi-object editing không có nghĩa dữ liệu list luôn có thể hợp nhất

Khi chọn hai `EncounterDefinition`, `SerializedProperty.hasMultipleDifferentValues` có thể báo field đang có giá trị khác nhau; Unity cũng có các giới hạn khi chỉnh đồng thời array/list khác kích thước. Không được đọc `targets[0]` rồi âm thầm ghi toàn bộ list của asset đầu tiên sang các asset còn lại.

Ví dụ này **cho phép** chỉnh các field hỗ trợ multi-edit nhưng **khóa Validate từng asset** khi chọn nhiều đối tượng. Một công cụ chuyên nghiệp có thể cung cấp nút Validate All, lặp qua từng asset và tổng hợp kết quả; không cần sửa dữ liệu của tất cả đối tượng để chỉ hiển thị lỗi.

## 7. Property Drawer: vẽ một SpawnWave tại mọi nơi được serialize

List mặc định đã dùng được, nhưng khi mở từng đợt, designer thường muốn các field thẳng hàng, tên rõ và chiều cao gọn. Property Drawer theo kiểu `SpawnWave` giúp tập trung quy ước trình bày này vào một chỗ.

### `SpawnWaveDrawer.cs`

Mẫu dưới dùng **IMGUI**, dành cho bốn field có chiều cao một dòng. Nó tôn trọng việc mở/gấp từng phần tử và các lớp dữ liệu nested:

```csharp
using UnityEditor;
using UnityEngine;

[CustomPropertyDrawer(typeof(SpawnWave))]
public sealed class SpawnWaveDrawer : PropertyDrawer
{
    private static readonly float Line =
        EditorGUIUtility.singleLineHeight;

    private static readonly float Gap =
        EditorGUIUtility.standardVerticalSpacing;

    public override void OnGUI(
        Rect position, SerializedProperty property, GUIContent label)
    {
        EditorGUI.BeginProperty(position, label, property);

        Rect header = new Rect(
            position.x, position.y, position.width, Line);
        property.isExpanded = EditorGUI.Foldout(
            header, property.isExpanded, label, true);

        if (property.isExpanded)
        {
            int originalIndent = EditorGUI.indentLevel;
            EditorGUI.indentLevel++;

            float y = position.y + Line + Gap;
            DrawRow(position, ref y,
                property.FindPropertyRelative("waveName"));
            DrawRow(position, ref y,
                property.FindPropertyRelative("enemyPrefab"));
            DrawRow(position, ref y,
                property.FindPropertyRelative("count"));
            DrawRow(position, ref y,
                property.FindPropertyRelative("intervalSeconds"));

            EditorGUI.indentLevel = originalIndent;
        }

        EditorGUI.EndProperty();
    }

    private static void DrawRow(
        Rect area, ref float y, SerializedProperty field)
    {
        Rect row = new Rect(area.x, y, area.width, Line);
        EditorGUI.PropertyField(row, field);
        y += Line + Gap;
    }

    public override float GetPropertyHeight(
        SerializedProperty property, GUIContent label)
    {
        if (!property.isExpanded) return Line;
        // Header + bốn field; bốn khoảng cách giữa chúng.
        return 5f * Line + 4f * Gap;
    }
}
```

**Cách thử:** mở `Forest_01.asset`, vào danh sách Waves, bấm foldout của một phần tử. Bạn sẽ thấy bốn field của SpawnWave trong một nhóm. Thử tạo thêm phần tử, đổi vị trí trong list, gán Prefab và dùng Undo/Redo.

### Tại sao cần cả `OnGUI` và `GetPropertyHeight`?

- `OnGUI` tính vị trí và vẽ các field theo `Rect`; **không** nên chèn `EditorGUILayout.PropertyField` dạng GUILayout vào một drawer đang được host cấp một `Rect` cố định.
- `GetPropertyHeight` cho Inspector biết trước cần chừa bao nhiêu chiều cao. Nếu sai, field sẽ đè lên phần tử tiếp theo hoặc tạo khoảng trắng.
- `EditorGUI.BeginProperty`/`EndProperty` bao quanh nhóm dữ liệu giúp Unity gắn ngữ nghĩa prefab override/label vào property; nên dùng khi tự vẽ một composite drawer.
- `EditorGUI.PropertyField` vẫn sử dụng editor nội bộ cho `GameObject`, string, int và float, do đó tận dụng được drag/drop, type check và các attribute hỗ trợ.
- `SerializedProperty.FindPropertyRelative` tìm field **bên trong phần tử cụ thể**. Không hardcode đường dẫn `waves.Array.data[0]` vì drawer còn được dùng cho phần tử thứ hai, thứ ba và có thể ở một Component khác.

**Giới hạn chủ ý:** ví dụ tính mỗi field cao một dòng; nếu thêm một `AnimationCurve`, đối tượng có nhiều field con, một array nested hoặc custom drawer khác, phải tính chiều cao bằng `EditorGUI.GetPropertyHeight(child, true)` và cộng spacing động. Không ép fixed height cho cấu trúc thay đổi kích thước.

### Property Drawer không gọi Apply cho từng field

Drawer nhận `SerializedProperty` từ Inspector/cây serialized hiện tại; trách nhiệm của nó là **vẽ và thay đổi property**, không gọi `serializedObject.Update()`/`ApplyModifiedProperties()` tùy tiện bên trong mỗi nested drawer. Inspector host điều phối chu kỳ Apply.

Tránh lưu một `SerializedProperty` của wave trong field static và dùng cho nhiều asset: nó gắn với một `SerializedObject` và có thể mất hiệu lực sau đổi selection, reload hoặc sửa list. Cũng không cache `GameObject` reference bằng index rồi giả định index tồn tại vĩnh viễn khi reorder.

## 8. PropertyDrawer theo kiểu và theo Attribute khác nhau thế nào?

`[CustomPropertyDrawer(typeof(SpawnWave))]` nhắm **loại dữ liệu**; mọi SpawnWave được serialize sẽ sử dụng drawer đó khi Editor chọn IMGUI drawing tương ứng.

Một dạng khác là gắn `PropertyAttribute` cho **một field cụ thể**. Ví dụ tạo `[NonNegativeDelay]` cho một `float` và viết `[CustomPropertyDrawer(typeof(NonNegativeDelayAttribute))]` để thêm nhãn/cảnh báo. Cách này hữu ích khi quy tắc áp dụng cho các field cùng kiểu ở những nơi khác nhau.

| Trường hợp | Nên chọn |
| --- | --- |
| Mọi `SpawnWave` cần bố cục giống nhau | Drawer theo kiểu `SpawnWave`. |
| Chỉ một số field `float` cần đặc biệt kiểm tra thời gian | Attribute drawer. |
| Cả asset cần nút Validate/Preview và hướng dẫn nhóm | Custom Inspector. |
| Cần chọn nhiều asset rồi thống kê lỗi | EditorWindow hoặc MenuItem batch validator. |

**Không thiết kế quá nhiều tầng drawer chồng nhau** khi một field còn có `[Range]`, `[Min]` hoặc attribute drawer khác. Unity chọn renderer/drawer theo các quy tắc có thể khác giữa phiên bản; hãy thử tổ hợp thật. Mục tiêu là Inspector dễ sử dụng, không phải thay mọi field mặc định bằng code tự vẽ.

## 9. Nút kiểm tra hàng loạt asset từ trình đơn Tools

Một Custom Inspector chỉ dễ xem từng asset, nhưng khi build game, nhóm có thể muốn **quét mọi encounter definition** trước khi đưa level vào Player. Dùng cùng hàm `TryValidate` giúp không viết hai bộ quy tắc kiểm tra bị lệch nhau.

### `EncounterAssetValidator.cs`

Đặt trong Editor assembly:

```csharp
using UnityEditor;
using UnityEngine;

public static class EncounterAssetValidator
{
    [MenuItem("Tools/GAME_UNITY/Validate Encounter Assets")]
    private static void ValidateAll()
    {
        string[] guids =
            AssetDatabase.FindAssets("t:EncounterDefinition");

        int passed = 0;
        int failed = 0;

        foreach (string guid in guids)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            EncounterDefinition asset =
                AssetDatabase.LoadAssetAtPath<EncounterDefinition>(path);

            if (asset == null)
            {
                failed++;
                Debug.LogWarning(
                    $"Không load được EncounterDefinition: {path}");
                continue;
            }

            if (asset.TryValidate(out string message))
            {
                passed++;
            }
            else
            {
                failed++;
                Debug.LogWarning(
                    $"Encounter không hợp lệ: {path} - {message}",
                    asset);
            }
        }

        Debug.Log(
            $"Encounter validation: passed={passed}, " +
            $"failed={failed}, total={guids.Length}");
    }
}
```

Chạy từ **Tools → GAME_UNITY → Validate Encounter Assets**, đọc Console để biết asset nào lỗi và vì sao. Lệnh này **không tự sửa** hoặc lưu asset; vì vậy có thể chạy trước khi tạo build hay trong một quy trình kiểm tra thủ công.

Với dự án lớn, mở rộng thành báo cáo `ValidationResult` có file path, severity, line/field path và hyperlink tới asset; đừng chỉ log hàng nghìn cảnh báo không thể tìm kiếm. Nếu cần tự động chặn build, đó là một workflow CI/build validation riêng và phải có chính sách rõ để không chặn designer bởi warning không quan trọng.

## 10. Undo, dirty state và Prefab overrides: những lỗi dễ làm mất dữ liệu

Unity Inspector là một phần của **hệ thống dữ liệu dự án**; giao diện trông đúng nhưng dữ liệu không lưu/Undo không hoạt động thì công cụ chưa đạt.

### 10.1. Khi nào cần `Undo.RecordObject`?

Nếu thay đổi field thông qua `SerializedProperty` và `ApplyModifiedProperties` như các ví dụ trên, Unity thường đã tích hợp Undo và dirty tracking. Khi bạn viết **nút sửa dữ liệu trực tiếp** bên ngoài SerializedProperty, phải ghi Undo **trước** khi mutate:

```csharp
// Ví dụ minh họa đặt trong Editor-only code.
Undo.RecordObject(targetAsset, "Normalize Encounter Data");
targetAsset.NormalizeValues(); // Giả sử runtime asset có API sửa.
EditorUtility.SetDirty(targetAsset);
```

Đoạn minh họa giả định `NormalizeValues()` là một API **do dự án tự định nghĩa**, **không tồn tại trong `EncounterDefinition` ví dụ ở mục 4**. Nó minh họa thứ tự thao tác chứ không phải mã có thể chép vào project mà compile ngay.

Với **Prefab instance**, việc chỉnh trực tiếp giá trị serialized trên Component/đối tượng thuộc Prefab có thể yêu cầu ghi lại property modifications bằng `PrefabUtility.RecordPrefabInstancePropertyModifications` khi không đi qua SerializedProperty, tùy thao tác và workflow. Đừng gọi `SetDirty` lên mọi Scene object như cách thay thế Undo/Prefab handling.

### 10.2. Prefab asset và Scene instance khác nhau

| Đích chỉnh sửa | Điều phải bảo toàn |
| --- | --- |
| `ScriptableObject .asset` | Undo, dirty flag, tham chiếu asset và phiên bản dữ liệu. |
| Component trên GameObject trong Scene | Undo, scene dirty, không tự mutate khi repaint. |
| Component trong Prefab asset | Giá trị của asset gốc, không âm thầm sửa toàn bộ instance không chủ đích. |
| Component trên Prefab instance | Override được ghi, revert/apply hoạt động và hiển thị đúng. |
| Nhiều object được chọn | Mixed values và phạm vi thay đổi đúng từng target. |

Property Drawer theo `SpawnWave` có thể xuất hiện cả trong asset và trong một Component `MonoBehaviour` chứa cùng kiểu `SpawnWave`. Vì vậy phải thử Undo/Prefab override ở nhiều ngữ cảnh chứ không chỉ trên `Forest_01.asset`.

## 11. Tính đúng và an toàn khi Inspector cập nhật liên tục

### Không coi `OnInspectorGUI` là sự kiện một lần

IMGUI chạy nhiều pha `Layout`, `Repaint` và input. Inspector có thể được vẽ lại khi selection thay đổi, scene cập nhật, editor repaint hoặc Undo diễn ra. Các nguyên tắc:

- Không `Instantiate` GameObject, ghi file, randomize dữ liệu hoặc chạy một lệnh bake trong mọi lượt `OnInspectorGUI`.
- Đặt hành động gây side effect sau nút bấm có chủ đích; cho phép xác nhận nếu tác động tới nhiều asset.
- Không gọi `AssetDatabase.Refresh()`, `SaveAssets()` hoặc `SceneView.RepaintAll()` trên từng lần repaint.
- Dùng `EditorGUI.BeginChangeCheck`/`EndChangeCheck` khi cần phát hiện thay đổi thực; không dùng việc Inspector xuất hiện làm tín hiệu sửa dữ liệu.
- Không lưu tham chiếu `SerializedProperty` static qua domain reload; cache thuộc về instance editor và nên lấy lại tại `OnEnable`.
- Nếu có preview tạo resource tạm như `Texture2D`, `RenderTexture`, `Editor` con hoặc event subscription, dọn trong `OnDisable` theo owner.

### `OnValidate` và các callback khác

`OnValidate` có ích để giữ một số invariant đơn giản khi dữ liệu được sửa trong Editor, nhưng có thể được Unity gọi trong nhiều tình huống serialize/load; không nên thực hiện logic nặng, thao tác Scene phức tạp hoặc truy cập API không an toàn ngoài main thread trong đó. Nếu validation chỉ nhằm **báo lỗi**, một `TryValidate` thuần và nút kiểm tra có chủ đích thường dễ kiểm soát hơn.

Một ví dụ về invariant đơn giản là count không được âm, nhưng đừng dùng `OnValidate` để tự thêm/xóa hàng trong một list lớn đang được Property Drawer render mà chưa xét Undo, prefab overrides và thời điểm callback.

## 12. IMGUI hay UI Toolkit cho Editor hiện đại?

Hai cách triển khai Inspector thường gặp:

| Tiêu chí | IMGUI `OnInspectorGUI` | UI Toolkit `CreateInspectorGUI` |
| --- | --- | --- |
| Cách vẽ | Lệnh vẽ theo mỗi lượt event | Cây `VisualElement` giữ state giao diện |
| Điều khiển tiêu chuẩn | `EditorGUILayout.PropertyField`, `EditorGUI` | `PropertyField`, `ListView`, UXML, USS |
| Bố cục | `Rect` và Layout tự tính theo lệnh | Hệ thống style/layout của UI Toolkit |
| Dữ liệu | `SerializedObject`/`SerializedProperty` | Binding các `PropertyField` tới SerializedObject |
| Phù hợp | Inspector nhỏ, drawer dạng một vài field, code quen thuộc | Editor UI phức tạp, nhiều panel, style cần tái sử dụng |
| Rủi ro | GC trong repaint, layout height sai, side effect lặp | Binding/lifecycle, UI Toolkit API/version và virtualized row state |

Unity Editor hỗ trợ cả hai cách nhưng **mức hỗ trợ PropertyDrawer IMGUI trong các host UI Toolkit và chiều ngược lại phụ thuộc phiên bản, ngữ cảnh**. Không coi `PropertyDrawer.OnGUI` và `CreatePropertyGUI` là hai hàm luôn có thể pha trộn tự do trong mọi cửa sổ. Nếu muốn chuyển sang UI Toolkit, nên thiết kế drawer/inspector theo đúng host và kiểm thử các trường hợp list, Prefab override, multi-edit.

### Ví dụ ý tưởng với UI Toolkit

Một Custom Inspector có thể override `CreateInspectorGUI()` để trả về cây VisualElement:

```csharp
using UnityEditor;
using UnityEditor.UIElements;
using UnityEngine.UIElements;

[CustomEditor(typeof(EncounterDefinition))]
public sealed class EncounterDefinitionUIToolkitEditor : Editor
{
    public override VisualElement CreateInspectorGUI()
    {
        var root = new VisualElement();
        root.Add(new Label("Encounter Design"));
        root.Add(new PropertyField(
            serializedObject.FindProperty("encounterId")));
        root.Add(new PropertyField(
            serializedObject.FindProperty("repeatable")));
        root.Add(new PropertyField(
            serializedObject.FindProperty("waves")));
        // Inspector host tự xử lý binding cho các PropertyField
        // theo contract UI Toolkit của phiên bản Unity.
        return root;
    }
}
```

**Đây là hướng thay thế**, không phải script cài song song với `EncounterDefinitionEditor` IMGUI trước đó: cả hai đều có `[CustomEditor(typeof(EncounterDefinition))]` và sẽ tranh quyền Custom Inspector cho cùng loại. Khi dùng, **chọn một** hoặc có điều kiện/kiến trúc rõ ràng. Với bản Unity đang sử dụng, xác nhận cách host binding `SerializedObject` cho Inspector UI Toolkit; nếu bạn tự đặt cây trong EditorWindow thay vì Inspector, cần thực hiện binding rõ ràng.

## 13. Tối ưu hiệu năng và khả năng bảo trì của công cụ Editor

Một công cụ Inspector tốt cần đủ nhanh để designer duyệt hàng nghìn asset. Nếu mỗi lần chọn asset mất vài giây, người dùng có thể bỏ qua validation và sửa dữ liệu trực tiếp bằng cách khác, gây lỗi lớn hơn.

| Nút thắt | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| `FindProperty` lặp lại quá nhiều | Inspector lag khi mỗi frame vẽ hàng trăm phần tử | Cache property cấp Inspector trong `OnEnable`; Drawer dùng property tương đối phù hợp. |
| Tạo chuỗi/`GUIContent` hoặc mảng mới khi repaint | Editor GC alloc tăng khi Inspector hiển thị | Hạn chế allocation trong `OnGUI`, dùng hằng số/static khi an toàn. |
| Validate quét hàng nghìn phần tử mọi repaint | Chuyển selection chậm, CPU Editor tăng | Chỉ validate khi yêu cầu hoặc có sự kiện data change có kiểm soát. |
| Drawer lồng nhau tính height sai | Field chồng nhau, Inspector nhảy | Dùng `GetPropertyHeight` đúng độ sâu; test collapsed/expanded. |
| Editor script spawn preview không dọn | Object/RenderTexture/Editor instance tồn tại sau đổi selection | Có owner và dọn ở `OnDisable`. |
| Nhiều nút Fix sửa asset cùng lúc | Undo khó hiểu, Prefab overrides sai | Gộp transaction hợp lý, Undo group và log số asset sửa. |
| Ghi trực tiếp asset không qua serialization | Ctrl+Z và lưu thay đổi thất thường | Ưu tiên `SerializedProperty`; nếu sửa trực tiếp cần Undo/dirty đúng cách. |
| Runtime phụ thuộc UnityEditor | Player build compile thất bại | Phân assembly runtime/editor và kiểm thử build thường xuyên. |

**Lưu ý phát hành:** Custom Inspector và Property Drawer chạy **trong Unity Editor**, không tự làm tăng draw calls của game khi đóng gói Player. Tuy nhiên, dữ liệu bị nhập sai hoặc sai cấu trúc do công cụ Editor có thể ảnh hưởng trực tiếp gameplay/AI/spawn và tiêu thụ bộ nhớ trên thiết bị đích. Vì vậy, **kiểm tra tính hợp lệ dữ liệu trước build** là một lợi ích hiệu năng và độ ổn định gián tiếp.

## 14. Quy trình thực hành từ đầu đến cuối

Làm bài theo một thứ tự để dễ tìm lỗi:

1. **Dữ liệu trước:** tạo `EncounterDefinition.cs`, chờ Unity biên dịch, tạo một asset `Forest_01.asset`. Chưa thêm Editor script.
2. **Kiểm tra runtime validation:** asset với một wave hợp lệ phải trả PASS; gỡ Prefab hoặc để ID rỗng phải trả FAIL khi gọi `TryValidate`.
3. **Thêm Custom Inspector:** tạo `EncounterDefinitionEditor.cs` trong `Editor`; nhìn thấy ba field và nút Validate, xác nhận lỗi được hiển thị.
4. **Thêm Property Drawer:** tạo `SpawnWaveDrawer.cs`; mở/gấp phần tử trong list, thêm wave mới và chọn Prefab.
5. **Kiểm tra Undo/Redo:** sửa count, interval, reorder và thử `Ctrl+Z`/`Ctrl+Y` (hoặc phím tương ứng OS), lưu rồi mở lại asset.
6. **Chọn hai asset cùng lúc:** thử thay field đơn giản và xác nhận nút Validate bị khóa; không ghi đè list của asset này lên asset khác.
7. **Thêm batch validator:** tạo `EncounterAssetValidator.cs`, chạy lệnh từ Tools và đọc log cho toàn bộ asset.
8. **Đưa asset vào gameplay test:** một SpawnManager đơn giản đọc `Waves` và sinh Prefab trong Play Mode; xác nhận không có tham chiếu editor-only.
9. **Build Player:** chạy Build/Compile để chứng minh mã dùng `UnityEditor` không lọt vào runtime assembly.
10. **Thử qua domain reload/đổi selection:** không giữ property cũ, không có exception và Inspector vẫn hiển thị đúng.

### Mẹo debug khi Editor không nhận Custom Inspector

- Kiểm tra lỗi biên dịch trong Console trước; **một lỗi compile trong assembly Editor** có thể khiến Inspector custom không tải.
- Xác nhận `[CustomEditor(typeof(EncounterDefinition))]` trỏ đúng lớp runtime, không trùng CustomEditor khác.
- Kiểm tra `Editor` folder hoặc Editor-only assembly definitions và references.
- Khi Custom Inspector xuất hiện mà drawer không được dùng, kiểm tra `[Serializable]` của `SpawnWave`, attribute `CustomPropertyDrawer`, tên field và cách vẽ nested list.
- Nếu mất dữ liệu sau rename field, đó có thể là vấn đề **serialization migration**: cần thiết kế tương thích `[FormerlySerializedAs]` khi đổi tên field, không chữa bằng cách copy asset thủ công.

## 15. Ma trận kiểm thử bắt buộc

| Ca | Cách làm | Kết quả mong đợi |
| --- | --- | --- |
| A | Tạo asset mới, chưa có wave | Inspector hiển thị; Validate báo thiếu wave. |
| B | Thêm một wave có tên, Prefab, count và interval | Validate PASS, giá trị lưu sau đóng/mở project. |
| C | Bỏ Enemy Prefab | Báo lỗi đúng wave, không tự thay prefab bằng giá trị ngẫu nhiên. |
| D | Đặt count = 0 qua script/test data cũ | Validation từ chối; không dựa duy nhất vào `[Min]`. |
| E | Mở/gấp nhiều wave | Chiều cao Drawer đúng, không chồng field. |
| F | Reorder, thêm/xóa wave | Cấu trúc danh sách và dữ liệu từng phần tử khớp. |
| G | Undo/Redo sau khi chỉnh count hoặc Prefab | Phục hồi đúng giá trị, không mất tham chiếu. |
| H | Chọn hai asset, đổi field đơn giản | Multi-object editing theo Unity, không ghi đè list ngoài ý muốn. |
| I | Component có field `SpawnWave` trên Prefab instance thử nghiệm | Drawer xuất hiện, override/revert hoạt động. |
| J | Đổi từ Scene sang asset khác, domain reload | Không có SerializedProperty invalid hoặc Editor exception. |
| K | Chạy batch validator với một asset lỗi và hai asset đúng | Báo tổng đúng, log có path và nguyên nhân. |
| L | Vào Play Mode với encounter hợp lệ | SpawnManager đọc được dữ liệu, không có code Editor trong runtime. |
| M | Build Windows/Android/iOS mục tiêu (theo dự án) | Không lỗi `UnityEditor` trong Player assembly. |
| N | Mở Inspector có danh sách 100 wave | Repaint/scroll chấp nhận được; không log liên tục, không tạo object ngoài ý muốn. |

Các ca về **Prefab override** cần một đối tượng/Component thử nghiệm chứa SpawnWave, vì `EncounterDefinition` là ScriptableObject asset độc lập. Không nhận xét “Prefab overrides PASS” chỉ từ việc sửa một `.asset`.

## 16. Bài tập vận dụng: công cụ cấu hình nhiệm vụ phòng thủ

**Bối cảnh:** nhóm làm game Unity 3D với các Scene `Forest`, `Castle` và `Arena`. Designer cần chỉnh 12 asset encounter, mỗi asset có từ 3 đến 15 đợt spawn. Mỗi đợt có Enemy Prefab, số lượng và giãn cách; gameplay dùng chúng để sinh NPC theo thời gian. Hiện tại nhóm thường gặp ba lỗi: **thiếu Prefab**, **count = 0** và **interval âm** do dữ liệu cũ. Đồng thời, hai designer đôi khi chọn nhiều asset và sửa nhầm danh sách wave của tất cả.

**Yêu cầu:**

1. Giải thích vì sao `EncounterDefinition` nên là `ScriptableObject` dùng chung, còn trạng thái “đang ở wave số mấy” phải thuộc runtime manager.
2. Chọn phạm vi của `CustomEditor` và `CustomPropertyDrawer`, chỉ ra nơi code Editor và code runtime được đặt.
3. Viết sơ đồ xử lý dữ liệu từ field trong `.asset` qua `SerializedProperty` đến `ApplyModifiedProperties`; vì sao làm vậy giữ Undo tốt hơn ghi trực tiếp vào `target`?
4. Tính tổng **số đợt spawn tối đa** của 12 asset nếu mỗi asset có nhiều nhất 15 wave: không suy ra số Enemy khi chưa biết count của mỗi wave.
5. Mô tả cách Drawer xử lý trường hợp phần tử bị collapse, expanded, và thay field đơn dòng bằng field nhiều dòng.
6. Lập kế hoạch Validate cả 12 asset bằng `MenuItem` mà **không tự sửa** dữ liệu; phân biệt warning với lỗi ngăn build.
7. Thiết kế ít nhất sáu ca kiểm thử có Undo, multi-edit, Prefab instance, domain reload, Play Mode và Player build.
8. Đề xuất cách xử lý yêu cầu “Fix All” nhưng vẫn giữ Undo và không làm thay đổi dữ liệu của asset ngoài phạm vi người dùng chọn.

### Tự đối chiếu

- ScriptableObject giữ **cấu hình**, runtime manager giữ **trạng thái chạy**; không thay asset khi Player tiến sang wave kế.
- Custom Inspector nhắm EncounterDefinition; Drawer nhắm SpawnWave, sử dụng lại ở nhiều nơi.
- `SerializedObject.Update()` và `ApplyModifiedProperties()` giúp Unity theo dõi thay đổi; nút sửa trực tiếp cần `Undo.RecordObject`/dirty/prefab handling tùy đối tượng.
- Số wave tối đa là `12 × 15 = 180` **wave**; đây **không phải** 180 enemy vì mỗi wave có thể sinh nhiều enemy.
- Drawer cần tính `GetPropertyHeight` phù hợp với số field hiển thị. Field nested/multiline phải tính height thực thay vì dùng hằng số một dòng.
- Batch validator báo path và lỗi bằng cùng `TryValidate`; chỉ công cụ Fix riêng được phép sửa, phải hỗ trợ Undo và ghi nhận phạm vi thay đổi.
- Build phải không tham chiếu UnityEditor từ runtime; Inspector dùng được sau recompile/selection/Undo và các asset còn đúng dữ liệu.

## 17. Checklist hoàn thành công cụ Editor

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Dữ liệu runtime có độc lập UnityEditor không? | ScriptableObject compile trong Player build; Editor code ở đúng assembly. |
| Custom Inspector có dùng SerializedProperty không? | Update/Apply, Undo, dirty và multi-edit hoạt động. |
| Drawer có đúng scope và chiều cao không? | SpawnWave trong list/nested/Prefab hiển thị đúng khi mở/gấp. |
| Validation có báo lỗi mà không âm thầm sửa dữ liệu không? | Có PASS/FAIL và thông điệp rõ cho designer. |
| Các nút tác động dữ liệu có lưu đúng Undo/Prefab override không? | Fix/normalize có quyền sở hữu và được test trong Scene/Prefab. |
| Có tránh công việc nặng khi repaint không? | Không scan AssetDatabase, instantiate hoặc log liên tục trong OnGUI. |
| Công cụ có hỗ trợ quy trình nhóm và build không? | Có batch validator, không rò UnityEditor vào runtime. |
| Đã thử dữ liệu thật và lỗi cũ chưa? | Tạo asset, sửa/Undo, chọn nhiều asset, reload, build và verify. |

**Ghi nhớ:** Custom Inspector giúp chỉnh **một loại Unity Object**, còn Property Drawer giúp tái sử dụng cách vẽ **một kiểu dữ liệu hoặc field có Attribute**. Thiết kế Editor tốt luôn bắt đầu từ **mô hình dữ liệu runtime rõ ràng**, thay đổi qua `SerializedObject`/`SerializedProperty`, có validation tách biệt và tôn trọng **Undo, multi-object editing, Prefab overrides**. Chỉ khi công cụ giúp designer nhập đúng dữ liệu, lưu an toàn và không ảnh hưởng Player build, nó mới thực sự cải thiện tốc độ phát triển game Unity.
