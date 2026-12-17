# Tạo công cụ sinh dữ liệu hoặc nội dung lặp lại trong Unity Editor

## 1. Tại sao cần công cụ sinh nội dung?

Giả sử game Unity có 30 đợt quái (**waves**) và mỗi đấu trường cần 12 điểm spawn. Nếu lập trình viên tạo từng `ScriptableObject`, kéo prefab, điền số lượng quái và đặt từng điểm spawn bằng tay, công việc lặp lại dễ gây lỗi: thiếu wave, đặt nhầm tọa độ, trùng ID hoặc chỉnh xong một bản nhưng quên bản khác. Khi thiết kế cân bằng thay đổi, thao tác thủ công lại phải làm từ đầu.

Trong chương **Công cụ Editor** của module **GAME_UNITY**, bài này hướng dẫn viết công cụ C# để sinh **dữ liệu** và **nội dung scene** có quy tắc, phù hợp quá trình xây scene, GameObject, prefab và thử nghiệm gameplay, nhưng không mang logic Editor vào bản phát hành. Hai ví dụ xuyên suốt:

1. Sinh nhiều asset `WaveDefinition` từ một công thức: wave số 1 có 2 quái, các wave sau tăng theo bước định sẵn.
2. Đặt lưới spawn point **3 hàng × 4 cột** từ một prefab trong scene, có khóa nhận diện và có thể chạy lại mà không tạo bản sao trùng.

Sau bài học, bạn sẽ:

- Phân biệt **editor-time generation** với tạo object trong runtime; chọn `EditorWindow`, `MenuItem` và API phù hợp.
- Thiết kế đầu vào, đầu ra, quy tắc đặt tên và **ID ổn định** trước khi viết nút Generate.
- Tạo asset bằng `ScriptableObject.CreateInstance` và `AssetDatabase.CreateAsset`, xử lý trường hợp file đích đã tồn tại.
- Tạo scene object bằng `PrefabUtility.InstantiatePrefab`, giữ liên kết prefab và hỗ trợ **Undo**.
- Hiểu **idempotency** (chạy lại không sinh trùng), kiểm tra đầu vào, preview/dry-run và khả năng hủy/khôi phục.
- Thử nghiệm tool với Unity Editor, kiểm tra asset/scene sau domain reload và đo hiệu quả trên dự án thật.

**Phạm vi:** Các đoạn mã dùng Unity 6, C# và namespace `UnityEditor`. Những script Editor **phải đặt dưới thư mục `Editor` hoặc assembly chỉ dành cho Editor**; ví dụ `WaveDefinition` và marker có dữ liệu runtime nằm ngoài thư mục Editor. Tool chỉ phục vụ tác giả nội dung, **không** tự chạy khi người chơi mở game.

## 2. Hai kiểu generation và API cốt lõi

| Kiểu công việc | Dữ liệu đầu vào | Đầu ra | API Editor điển hình |
| --- | --- | --- | --- |
| **Data generation** | Công thức, bảng cân bằng, CSV/JSON được kiểm tra | `.asset` chứa `ScriptableObject` | `AssetDatabase.CreateAsset`, `LoadAssetAtPath`, `SaveAssets` |
| **Scene generation** | Prefab, kích thước lưới, khoảng cách, scene đích | Các prefab instance đã bố trí trong scene | `PrefabUtility.InstantiatePrefab`, `Undo`, `EditorSceneManager` |
| **Prefab generation** | GameObject mẫu, quy tắc tạo cấu trúc | Prefab asset | `PrefabUtility.SaveAsPrefabAsset` |
| **Import automation** | Ảnh/model/âm thanh từ DCC | Thiết lập import được kiểm soát | `AssetPostprocessor`, importer, `AssetDatabase` |

Các cách tạo dữ liệu không thay thế nhau. `AssetDatabase.CreateAsset` dùng để tạo asset native như `ScriptableObject`, **không** tạo prefab từ GameObject; với prefab phải dùng `PrefabUtility`. Ngược lại, `Object.Instantiate` trong Play Mode không tự tạo asset trên đĩa và không bảo đảm prefab connection trong Editor.

### 2.1. Vòng đời của công cụ

```text
Tác giả chọn config trong EditorWindow
                |
                v
        Validate đầu vào
                |
                v
   Preview: số asset/object sẽ tạo,
   tên/đường dẫn/ID và xung đột
                |
                v
   Người dùng bấm Generate
                |
                +---- Data ----> CreateAsset ----> SaveAssets
                |
                +---- Scene ---> InstantiatePrefab + Undo
                                  |
                                  v
                             Save scene
                |
                v
     Readback / test / version control diff
```

**Nguyên tắc:** xác định **ai sở hữu đầu ra** và điều kiện **không được ghi đè** ngay từ đầu. Một tool tốt phải giúp nhóm kiểm soát kết quả sau khi chạy, chứ không chỉ rút ngắn số lần bấm chuột.

## 3. Thiết kế contract trước khi sinh nội dung

### 3.1. Contract cho `WaveDefinition`

| Trường | Ví dụ | Quy tắc |
| --- | --- | --- |
| `waveId` | `wave.001` | Ổn định giữa các lần build; không sinh ID ngẫu nhiên mỗi lần Generate |
| `waveIndex` | 1 | Bắt đầu từ 1, không trùng trong cùng bộ wave |
| `enemyCount` | 2 | Số nguyên dương; công thức xác định |
| `spawnInterval` | 0,8 giây | Không nhỏ hơn mức tối thiểu do gameplay quy định |
| `enemyPrefab` | `PFB_Enemy_Grunt` | Prefab asset hợp lệ, được kéo trong Inspector Editor |
| **Đường dẫn** | `Assets/Generated/Waves/Wave_001.asset` | Dự đoán được; không ghi đè asset hiện có |

Đối với wave số `n`, chọn quy tắc minh họa:

\[
\text{enemyCount}(n) = 2 + 2(n-1)
\]

\[
\text{spawnInterval}(n) =
\max(0{,}1;\ 0{,}8 - 0{,}05(n-1))
\quad\text{giây}.
\]

Wave 1 có **2 quái**, `0,8 s`; Wave 10 có **20 quái**, `0,35 s`. **Đây là bộ dữ liệu thực hành**, không phải công thức cân bằng được khuyên dùng cho mọi thể loại.

### 3.2. Contract cho lưới spawn point

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `generatorKey` | `arena.main.spawn-grid` | Phân biệt bộ nội dung do tool quản lý |
| `row` / `column` | 0 / 3 | Khóa ô lưới **bắt đầu từ 0** |
| `spacing` | 2,5 Unity units | Khoảng cách theo trục X/Z |
| `parent` | `SpawnPoints_Generated` | Container trong scene đích |
| `prefab` | `PFB_SpawnPoint` | Khuôn mẫu giữ prefab connection |

Với **3 hàng × 4 cột**, vị trí tương đối:

\[
\text{localPosition}(r,c)=(2{,}5c,\ 0,\ 2{,}5r).
\]

Vị trí cuối là **r = 2**, **c = 3**, tức `(7,5; 0; 5)` so với parent. Vị trí world còn phụ thuộc Transform của parent. Đặt parent riêng để tool không tác động các object do level designer dựng thủ công.

## 4. Cấu trúc thư mục và ranh giới Editor/runtime

Cấu trúc **được tạo thủ công khi làm lab**, không phải yêu cầu sinh file ngoài hai tệp Knowledge của bài này:

```text
Assets/
├── Game/
│   ├── Scripts/
│   │   ├── WaveDefinition.cs
│   │   └── GeneratedSpawnMarker.cs
│   └── Prefabs/
│       ├── PFB_Enemy_Grunt.prefab
│       └── PFB_SpawnPoint.prefab
├── Editor/
│   ├── WaveAssetGeneratorWindow.cs
│   └── SpawnGridGeneratorWindow.cs
└── Generated/
    └── Waves/
        ├── Wave_001.asset
        └── ...
```

- `WaveDefinition` và `GeneratedSpawnMarker` chứa **dữ liệu** mà game có thể đọc khi chạy, nên nằm trong assembly runtime.
- `EditorWindow`, `AssetDatabase`, `Undo` và `PrefabUtility` là API chỉ cho **Unity Editor**, nên file dùng chúng nằm trong `Assets/Editor` hoặc asmdef Editor-only.
- Nếu dùng **Assembly Definition**, assembly Editor tham chiếu assembly runtime chứa hai lớp dữ liệu. Unity package không được giải quyết bằng việc bỏ `using UnityEditor` trong mọi file runtime.
- Folder `Assets/Generated` là **đầu ra thuộc sở hữu tool**. Đưa các asset cần dùng vào version control cùng `.meta` nếu team muốn chúng có GUID ổn định.

## 5. Ví dụ 1 — ScriptableObject chứa dữ liệu wave

Tạo file `Assets/Game/Scripts/WaveDefinition.cs`:

```csharp
using UnityEngine;

namespace MiniRunner.GeneratedContent
{
    [CreateAssetMenu(menuName = "MiniRunner/Wave Definition")]
    public sealed class WaveDefinition : ScriptableObject
    {
        [SerializeField] private string _waveId;
        [SerializeField, Min(1)] private int _waveIndex;
        [SerializeField, Min(1)] private int _enemyCount;
        [SerializeField, Min(0.1f)]
        private float _spawnIntervalSeconds;
        [SerializeField] private GameObject _enemyPrefab;

        public string WaveId => _waveId;
        public int WaveIndex => _waveIndex;
        public int EnemyCount => _enemyCount;
        public float SpawnIntervalSeconds => _spawnIntervalSeconds;
        public GameObject EnemyPrefab => _enemyPrefab;

#if UNITY_EDITOR
        // Chỉ tool authoring được dùng; player build không có setter.
        public void Configure(
            string id, int index, int count,
            float intervalSeconds, GameObject prefab)
        {
            _waveId = id;
            _waveIndex = index;
            _enemyCount = count;
            _spawnIntervalSeconds = intervalSeconds;
            _enemyPrefab = prefab;
        }
#endif
    }
}
```

`WaveDefinition` là **data asset**, không tự spawn Enemy trong `Awake` và không chứa một `Transform` scene. Một hệ `WaveSpawner` runtime riêng có thể đọc `EnemyPrefab` và `EnemyCount` để tạo quái trong scene. Vì authoring tool chỉ **sinh data**, ta dễ thay đổi logic spawn sau này mà không sửa các asset đã tạo.

`waveId` không nên là tên hiển thị được bản địa hóa. Nếu quest/save trỏ tới `wave.003`, ID này phải được quản lý ổn định qua các bản phát hành; đổi tên asset trong Project Window không mặc định làm thay đổi `waveId`.

## 6. Ví dụ 1 — EditorWindow sinh nhiều asset có kiểm tra xung đột

Tạo file `Assets/Editor/WaveAssetGeneratorWindow.cs`. Tool tạo `Wave_001.asset` đến `Wave_0NN.asset` trong folder cố định. **Nếu file đã tồn tại, tool bỏ qua** thay vì ghi đè.

```csharp
using System;
using System.IO;
using MiniRunner.GeneratedContent;
using UnityEditor;
using UnityEngine;

public sealed class WaveAssetGeneratorWindow : EditorWindow
{
    private const string OutputFolder = "Assets/Generated/Waves";

    private GameObject _enemyPrefab;
    private int _waveCount = 10;
    private int _firstEnemyCount = 2;
    private int _increasePerWave = 2;
    private float _firstIntervalSeconds = 0.8f;

    [MenuItem("Tools/MiniRunner/Generate Wave Assets")]
    private static void Open()
    {
        GetWindow<WaveAssetGeneratorWindow>("Wave Generator");
    }

    private void OnGUI()
    {
        EditorGUILayout.LabelField(
            "Sinh dữ liệu wave", EditorStyles.boldLabel);

        _enemyPrefab = (GameObject)EditorGUILayout.ObjectField(
            "Enemy prefab", _enemyPrefab,
            typeof(GameObject), false);

        _waveCount = EditorGUILayout.IntSlider(
            "Wave count", _waveCount, 1, 50);
        _firstEnemyCount = EditorGUILayout.IntSlider(
            "First enemy count", _firstEnemyCount, 1, 100);
        _increasePerWave = EditorGUILayout.IntSlider(
            "Increase per wave", _increasePerWave, 0, 20);
        _firstIntervalSeconds = EditorGUILayout.Slider(
            "First interval (s)", _firstIntervalSeconds, 0.1f, 5f);

        EditorGUILayout.HelpBox(
            "Existing Wave_NNN.asset files are skipped, not overwritten.",
            MessageType.Info);

        if (GUILayout.Button("Generate Missing Wave Assets"))
            Generate();
    }

    private void Generate()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode)
        {
            Debug.LogWarning("Chỉ chạy tool ngoài Play Mode.");
            return;
        }

        if (_enemyPrefab == null ||
            !PrefabUtility.IsPartOfPrefabAsset(_enemyPrefab))
        {
            EditorUtility.DisplayDialog(
                "Thiếu prefab",
                "Chọn prefab asset trong Project, không chọn scene instance.",
                "OK");
            return;
        }

        if (!EditorUtility.DisplayDialog(
            "Sinh wave",
            $"Tạo tối đa {_waveCount} asset mới trong {OutputFolder}?",
            "Generate", "Cancel"))
            return;

        EnsureOutputFolder();
        if (!AssetDatabase.IsValidFolder(OutputFolder))
        {
            Debug.LogError("Không tạo được output folder.");
            return;
        }

        int created = 0;
        int skipped = 0;
        string projectRoot =
            Directory.GetParent(Application.dataPath).FullName;

        for (int i = 0; i < _waveCount; i++)
        {
            int waveNumber = i + 1;
            string name = $"Wave_{waveNumber:000}";
            string path = $"{OutputFolder}/{name}.asset";

            // Kiểm tra cả file vật lý lẫn asset do Unity đã import.
            string physicalPath = Path.Combine(
                projectRoot,
                path.Replace('/', Path.DirectorySeparatorChar));

            if (File.Exists(physicalPath) ||
                AssetDatabase.LoadMainAssetAtPath(path) != null)
            {
                skipped++;
                continue;
            }

            var definition =
                ScriptableObject.CreateInstance<WaveDefinition>();
            definition.Configure(
                $"wave.{waveNumber:000}",
                waveNumber,
                _firstEnemyCount + i * _increasePerWave,
                Mathf.Max(0.1f,
                    _firstIntervalSeconds - 0.05f * i),
                _enemyPrefab);

            // CreateAsset có thể ghi đè nếu trùng path:
            // đoạn kiểm tra phía trên là yêu cầu bắt buộc.
            AssetDatabase.CreateAsset(definition, path);
            created++;
        }

        AssetDatabase.SaveAssets();
        Debug.Log(
            $"Wave generation: created={created}, skipped={skipped}.");
    }

    private static void EnsureOutputFolder()
    {
        if (!AssetDatabase.IsValidFolder("Assets/Generated"))
            AssetDatabase.CreateFolder("Assets", "Generated");

        if (!AssetDatabase.IsValidFolder(OutputFolder))
            AssetDatabase.CreateFolder(
                "Assets/Generated", "Waves");
    }
}
```

### 6.1. Cách chạy và kết quả

1. Tạo prefab `PFB_Enemy_Grunt` trong `Assets/Game/Prefabs`.
2. Mở **Tools → MiniRunner → Generate Wave Assets**.
3. Gán **prefab asset** (kéo từ Project, không kéo GameObject trong Hierarchy).
4. Giữ `Wave count=10`, `First enemy count=2`, `Increase=2`, `First interval=0,8`; nhấn Generate.
5. Kiểm tra `Assets/Generated/Waves`: có 10 asset, `Wave_001` có 2 Enemy, `Wave_010` có 20 Enemy và thời gian giữa lần spawn là **0,35 s**.
6. Chạy **lần thứ hai** không chỉnh gì: console báo `created=0, skipped=10`; không xuất hiện `Wave_001 1.asset` hoặc asset mới khác.

**Điểm quan trọng:** `AssetDatabase.CreateAsset` có thể **ghi đè** nếu đường dẫn đã có asset, theo tài liệu Unity. Bảo vệ bằng kiểm tra tồn tại trước khi gọi; không dựa vào thao tác Save của Editor để tự phát hiện lỗi. `AssetDatabase.GenerateUniqueAssetPath` hữu ích nếu bạn muốn **tạo bản khác**, nhưng nó có thể tự thêm hậu tố `1`, `2` — không phù hợp mục tiêu **chạy lại không tạo trùng** của bài này.

### 6.2. Tool “bỏ qua” khác tool “đồng bộ lại”

Nếu đã tạo wave 1–10 rồi chỉnh `Increase per wave` từ 2 sang 3, chạy lại tool **không cập nhật** các file cũ. Đó là **chính sách an toàn cố ý**:

- **Generate Missing:** chỉ tạo asset mới, giữ nguyên thay đổi thủ công của designer.
- **Validate/Diff:** đọc asset hiện có, so với giá trị theo công thức, báo danh sách khác biệt.
- **Regenerate/Overwrite:** chỉ làm khi người dùng đã xem preview, xác nhận mục tiêu và có version control/backup.

Trong pipeline production, **cần triển khai nút Validate trước khi thêm Overwrite**, không dùng `DeleteAsset` rồi `CreateAsset` mặc định: thao tác xóa/tạo lại có thể đổi `.meta` GUID, làm hỏng reference trong scene/prefab và save pipeline. Nếu cần cập nhật asset hiện có, dùng `Undo.RecordObject(asset, "...")` trước khi thay field, `EditorUtility.SetDirty(asset)` khi phù hợp và `AssetDatabase.SaveAssets()`. Với dữ liệu serialized phức tạp, ưu tiên `SerializedObject/SerializedProperty` để có Undo và xử lý prefab override đúng hơn.

## 7. Ví dụ 2 — Marker để nhận diện spawn point đã sinh

Chạy lại một công cụ đặt prefab mà chỉ dựa vào **tên GameObject** không đủ an toàn: level designer có thể đổi tên `Spawn_R00_C00` để dễ nhớ hoặc duplicate object. Vì vậy ta thêm component ghi **generator key + hàng/cột** để tool biết chính xác ô nào đã được tạo.

Tạo file `Assets/Game/Scripts/GeneratedSpawnMarker.cs`:

```csharp
using UnityEngine;

namespace MiniRunner.GeneratedContent
{
    [DisallowMultipleComponent]
    public sealed class GeneratedSpawnMarker : MonoBehaviour
    {
        [SerializeField] private string _generatorKey;
        [SerializeField] private int _row;
        [SerializeField] private int _column;

        public string GeneratorKey => _generatorKey;
        public int Row => _row;
        public int Column => _column;

#if UNITY_EDITOR
        public void Configure(string key, int row, int column)
        {
            _generatorKey = key;
            _row = row;
            _column = column;
        }
#endif
    }
}
```

Đây là **dấu nhận diện của nội dung được sinh**. Script runtime được phép đọc nó, nhưng không được tự đổi `_generatorKey` khi Play Mode. Khi duplicate một prefab instance đã có marker, **cả hai có thể có cùng key/hàng/cột**: tool phải **phát hiện trùng và dừng**, không tự xóa hay đổi ID của đối tượng đang tồn tại.

Marker này là dữ liệu scene, **không phải mã định danh gameplay lưu qua các bản phát hành** nếu bạn chưa định nghĩa và bảo vệ contract tương ứng. Muốn lưu trạng thái spawn point xuyên nhiều bản build, hãy áp dụng cơ chế ID persistent có migration riêng.

## 8. Ví dụ 2 — EditorWindow tạo lưới prefab có Undo

Tạo prefab `PFB_SpawnPoint` (ví dụ có Gizmo hiển thị điểm spawn khi chọn, hoặc chỉ là GameObject đơn giản). Tạo một **GameObject trống trong scene** tên `SpawnPoints_Generated` để làm parent.

Tạo file `Assets/Editor/SpawnGridGeneratorWindow.cs`:

```csharp
using System.Collections.Generic;
using MiniRunner.GeneratedContent;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

public sealed class SpawnGridGeneratorWindow : EditorWindow
{
    private GameObject _prefab;
    private Transform _parent;
    private string _generatorKey = "arena.main.spawn-grid";
    private int _rows = 3;
    private int _columns = 4;
    private float _spacing = 2.5f;

    [MenuItem("Tools/MiniRunner/Generate Spawn Grid")]
    private static void Open()
    {
        GetWindow<SpawnGridGeneratorWindow>("Spawn Grid");
    }

    private void OnGUI()
    {
        EditorGUILayout.LabelField(
            "Sinh prefab trong scene", EditorStyles.boldLabel);

        _prefab = (GameObject)EditorGUILayout.ObjectField(
            "Spawn prefab", _prefab, typeof(GameObject), false);
        _parent = (Transform)EditorGUILayout.ObjectField(
            "Scene parent", _parent, typeof(Transform), true);
        _generatorKey = EditorGUILayout.TextField(
            "Generator key", _generatorKey);
        _rows = EditorGUILayout.IntSlider("Rows", _rows, 1, 20);
        _columns = EditorGUILayout.IntSlider("Columns", _columns, 1, 20);
        _spacing = EditorGUILayout.FloatField(
            "Spacing (units)", _spacing);

        if (GUILayout.Button("Generate Missing Spawn Points"))
            Generate();
    }

    private void Generate()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode ||
            _parent == null || !_parent.gameObject.scene.isLoaded ||
            _prefab == null ||
            !PrefabUtility.IsPartOfPrefabAsset(_prefab) ||
            string.IsNullOrWhiteSpace(_generatorKey) ||
            _spacing <= 0f || float.IsNaN(_spacing) ||
            float.IsInfinity(_spacing))
        {
            Debug.LogError(
                "Cần prefab asset, parent trong scene đã load, " +
                "generatorKey và spacing hợp lệ.");
            return;
        }

        if (_prefab.GetComponent<GeneratedSpawnMarker>() != null)
        {
            Debug.LogError(
                "Prefab nguồn phải không có GeneratedSpawnMarker.");
            return;
        }

        // Kiểm tra TOÀN BỘ marker trước khi tạo bất kỳ object.
        var occupied = new HashSet<string>();
        var markers = _parent.GetComponentsInChildren<
            GeneratedSpawnMarker>(true);

        foreach (GeneratedSpawnMarker marker in markers)
        {
            if (marker.GeneratorKey != _generatorKey) continue;

            string cell = $"{marker.Row}:{marker.Column}";
            if (!occupied.Add(cell))
            {
                Debug.LogError(
                    "Marker trùng ô: " + cell, marker);
                return;
            }
        }

        int missing = 0;
        for (int r = 0; r < _rows; r++)
            for (int c = 0; c < _columns; c++)
                if (!occupied.Contains($"{r}:{c}")) missing++;

        if (!EditorUtility.DisplayDialog(
            "Tạo spawn grid",
            $"Sẽ tạo {missing} object còn thiếu trong " +
            $"scene '{_parent.gameObject.scene.name}'.",
            "Generate", "Cancel"))
            return;

        Undo.IncrementCurrentGroup();
        int undoGroup = Undo.GetCurrentGroup();
        Undo.SetCurrentGroupName("Generate spawn grid");
        int created = 0;

        try
        {
            for (int r = 0; r < _rows; r++)
            {
                for (int c = 0; c < _columns; c++)
                {
                    if (occupied.Contains($"{r}:{c}"))
                        continue;

                    // Giữ kết nối với prefab gốc.
                    var instance = (GameObject)
                        PrefabUtility.InstantiatePrefab(
                            _prefab, _parent.gameObject.scene);

                    Undo.RegisterCreatedObjectUndo(
                        instance, "Create spawn point");
                    Undo.SetTransformParent(
                        instance.transform, _parent,
                        "Parent spawn point");

                    Undo.RecordObject(
                        instance.transform, "Position spawn point");
                    instance.transform.localPosition = new Vector3(
                        c * _spacing, 0f, r * _spacing);
                    instance.transform.localRotation =
                        Quaternion.identity;

                    Undo.RecordObject(
                        instance, "Name spawn point");
                    instance.name = $"Spawn_R{r:00}_C{c:00}";

                    var marker =
                        Undo.AddComponent<GeneratedSpawnMarker>(
                            instance);
                    Undo.RecordObject(marker, "Tag spawn point");
                    marker.Configure(_generatorKey, r, c);

                    // Lưu các override trên instance prefab.
                    PrefabUtility
                        .RecordPrefabInstancePropertyModifications(
                            instance.transform);
                    PrefabUtility
                        .RecordPrefabInstancePropertyModifications(
                            marker);

                    created++;
                }
            }
            EditorSceneManager.MarkSceneDirty(
                _parent.gameObject.scene);
        }
        finally
        {
            Undo.CollapseUndoOperations(undoGroup);
        }

        Debug.Log($"Spawn grid: created={created}, " +
                  $"already present={_rows * _columns - created}.");
    }
}
```

### 8.1. Kết quả cần quan sát

1. Tạo `SpawnPoints_Generated` trong **scene đang mở**, chọn làm `Scene parent`.
2. Gán **prefab asset** `PFB_SpawnPoint`, không gán scene instance.
3. Giữ `rows=3`, `columns=4`, `spacing=2,5` và một `generatorKey` không rỗng.
4. Nhấn **Generate Missing Spawn Points**: Hierarchy xuất hiện **12 instance**, mỗi instance có marker với key, row và column đúng.
5. Nhấn lại ngay: hộp xác nhận báo **0 object còn thiếu**, không tạo thêm 12 instance.
6. Đổi tên một instance đã sinh, chạy lại: marker còn nguyên nên **không bị nhân bản** chỉ vì tên thay đổi.
7. Duplicate một instance: hai marker cùng key/hàng/cột; lần Generate tiếp theo **báo trùng và dừng**. Xử lý thủ công bản duplicate theo chủ ý trước khi chạy lại.
8. Dùng **Edit → Undo** để hoàn tác nhóm object mới tạo; lưu scene sau khi kiểm tra kết quả.

**Tại sao dùng `PrefabUtility.InstantiatePrefab`?** Nó tạo một **Prefab Instance còn kết nối với prefab nguồn**. Dùng `GameObject.Instantiate`/`Object.Instantiate` trong tool Editor có thể không giữ prefab connection như mong muốn.

**Tại sao có Undo và scene dirty?** `Undo.RegisterCreatedObjectUndo` cho Unity biết object mới được tạo để có thể hoàn tác; `Undo.RecordObject` ghi thay đổi Transform/marker. `EditorSceneManager.MarkSceneDirty` làm scene hiển thị trạng thái chưa lưu để người dùng quyết định **Save Scene**. Với những thay đổi scene thông thường, thao tác Undo đã giúp đánh dấu dirty; gọi rõ ở đây để minh họa hợp đồng lưu.

**Giới hạn thao tác:** Ví dụ chỉ **thêm ô còn thiếu**; không tự xóa object nằm ngoài kích thước lưới khi giảm rows/columns, không tự dời marker đã được designer di chuyển, không đồng bộ spacing mới cho các ô cũ. Đây là chính sách bảo vệ chỉnh sửa thủ công. Muốn regenerate toàn bộ, trước hết phải thêm **Preview Changes** với danh sách create/update/delete, xác nhận riêng cho delete và dựa trên generatorKey + marker thay vì tên.

## 9. Bảo vệ dữ liệu: chạy lại, Undo, Git và lỗi giữa chừng

### 9.1. Đừng nhầm Undo scene với lịch sử tạo asset

| Tác vụ | Công cụ hỗ trợ | Phương án khôi phục |
| --- | --- | --- |
| Thêm prefab instance vào scene | `Undo.RegisterCreatedObjectUndo` | **Edit → Undo** trước khi lưu nếu chưa có thao tác khác làm mất nhóm |
| Chỉnh Transform của instance | `Undo.RecordObject` | Undo và lưu scene |
| Tạo `.asset` mới bằng `AssetDatabase.CreateAsset` | Tạo file native asset trên đĩa | **Không giả định** scene Undo hoàn tác việc tạo file; Git/backup là lối an toàn |
| Sửa asset hiện có | `Undo.RecordObject`, `SerializedObject` và lưu asset | Undo có thể hỗ trợ; version control để so và khôi phục |
| Xóa/đổi tên/move asset | `AssetDatabase.DeleteAsset/MoveAsset` | Preview + xác nhận + version control |

**Lưu cả `.meta` trong Git:** prefab, ScriptableObject và scene thường liên kết asset qua **GUID**. Xóa rồi tạo lại một asset có cùng tên **không bảo đảm giữ GUID**. Khi đối tượng được hệ khác tham chiếu, thao tác regeneration có thể làm mất reference dù Inspector trông giống ban đầu.

### 9.2. Idempotency phải có định nghĩa kiểm thử được

Gọi tool là **idempotent** khi chạy nhiều lần với **cùng input và cùng state đã tạo** không sinh thêm thay đổi ngoài dự kiến.

- Dữ liệu wave: file `Wave_001.asset` đã tồn tại → **skip**, không sửa và không tạo `Wave_001 1.asset`.
- Spawn grid: marker `(generatorKey,row,column)` đã có → **skip**, không tạo thêm.
- File/chest có ID trùng → **báo lỗi**, không tự đoán đối tượng nào là “bản chính”.

Chính sách “skip existing” **không đồng nghĩa reconcile**: nó không tự cập nhật asset cũ khi công thức thay đổi. Mỗi tool cần ghi rõ có **Generate Missing**, **Validate**, **Update Existing** hay **Replace All**, và chỉ cấp quyền hủy/ghi đè ở chế độ có xác nhận rõ.

### 9.3. Thế nào là Preview/Dry-run hữu ích?

Trước khi cho phép Generate ở dự án lớn, nên hiện:

```text
Wave Generator Preview
Output folder: Assets/Generated/Waves
Requested waves: 10
New assets:       6
Existing/skipped: 4
Conflicts:        0
Will overwrite:   0

Scene Grid Preview
Generator key: arena.main.spawn-grid
Requested cells: 12
New prefab instances: 3
Existing/skipped:     9
Duplicate marker IDs: 0
Will delete:          0
```

Các số trên **chỉ là ví dụ preview**. Công cụ demo ở mục 6 và 8 có bước đếm/check và confirmation đơn giản; **chưa xây một cửa sổ Preview/Diff đầy đủ**. Đừng mô tả bước chưa có trong code như một tính năng đã hoàn thành.

## 10. Sinh dữ liệu từ CSV/JSON: cách mở rộng an toàn

Khi designer chỉnh balancing qua bảng dữ liệu, có thể đọc một **TextAsset CSV/JSON đã đưa vào project** hoặc nguồn đã được kiểm soát rồi tạo các `WaveDefinition` theo key. Trước khi thêm import tự động, xác định:

| Trường nguồn | Kiểu/giới hạn | Hành động khi sai |
| --- | --- | --- |
| `waveId` | Chuỗi key duy nhất, không chứa dấu phân cách path tùy ý | Từ chối dòng và nêu số dòng |
| `waveIndex` | Số nguyên 1..N, không trùng | Báo lỗi |
| `enemyCount` | Số nguyên dương theo giới hạn gameplay | Báo lỗi hoặc clamp **theo policy được duyệt** |
| `spawnInterval` | Số hữu hạn, ít nhất 0,1 s | Báo lỗi |
| `enemyPrefabKey` | Key nằm trong danh sách prefab được cho phép | Báo thiếu reference; không tự load path tùy ý |

**Luồng đề xuất:** parse toàn bộ file → **validate toàn bộ** → tạo preview → người dùng xác nhận → ghi file/asset. Không nên sinh 70 asset rồi phát hiện lỗi ở dòng 71 và bỏ dở pipeline mà không có manifest để phục hồi.

Với CSV có dấu phẩy trong tên hoặc dấu nháy, **không** dùng `line.Split(',')` làm parser production. Hãy dùng parser CSV đúng chuẩn (escaping, encoding, newline), hoặc một format dữ liệu rõ schema và validation. `JsonUtility` có hạn chế với top-level array/Dictionary; thiết kế **wrapper [Serializable]** khi dùng nó thay vì cố serialize mọi collection tùy ý.

**Không đặt đường dẫn file từ dữ liệu chưa tin cậy trực tiếp vào `AssetDatabase.CreateAsset`.** Giữ output root cố định, chuyển ID thành tên an toàn hoặc dùng mapping nội bộ; đối chiếu mọi đường dẫn đều nằm trong folder được phép. Điều này giúp tránh ghi nhầm asset ngoài phạm vi tác giả nội dung dự kiến.

## 11. Hiệu năng Editor và xử lý batch lớn

Một tool tạo 10 asset có thể dùng vòng `for` đơn giản. Với hàng nghìn asset hoặc hàng loạt import, các lần reimport/refresh và repaint có thể làm Editor chậm đáng kể. Nhưng **tối ưu batch trước khi đo** có thể làm khó tìm lỗi.

### 11.1. AssetDatabase.StartAssetEditing có điều kiện

Unity hỗ trợ `AssetDatabase.StartAssetEditing`/`StopAssetEditing` để **tạm dừng import tự động** và xử lý nhóm thay đổi. Tài liệu Unity 6 khuyến nghị nhóm các API như `ImportAsset`, `MoveAsset`, `CopyAsset`, `AddObjectToAsset`, đồng thời cảnh báo một số API cần asset đã import sẽ không hoạt động như mong đợi trong trạng thái pause.

```csharp
using UnityEditor;

public static class BatchAssetMoveExample
{
    // Minh họa pattern; chỉ gọi khi source/destination
    // đã được validate, không dùng trên đường dẫn bất kỳ.
    public static void RunValidatedMoves()
    {
        AssetDatabase.StartAssetEditing();
        try
        {
            // AssetDatabase.MoveAsset(sourceA, destinationA);
            // AssetDatabase.MoveAsset(sourceB, destinationB);
        }
        finally
        {
            // BẮT BUỘC, kể cả khi MoveAsset báo exception.
            AssetDatabase.StopAssetEditing();
        }
    }
}
```

**Không chép đoạn trên rồi bỏ `finally`**: nếu không gọi `StopAssetEditing`, asset import có thể bị treo và cần khắc phục Editor. Với ví dụ sinh `WaveDefinition`, ta **không** mặc định bọc `CreateAsset` trong một đợt import pause dài; hãy đo trên phiên bản Editor thực, vì một số API cần asset mới đã được import sẽ cho kết quả bất ngờ trong lúc pause. `AssetDatabase.AssetEditingScope` là một lựa chọn tương đương có phạm vi tự đóng khi dispose.

### 11.2. Tiến trình và khả năng hủy

Với công việc dài, dùng `EditorUtility.DisplayCancelableProgressBar` hoặc UI Toolkit progress display, kiểm tra kết quả cancel theo từng lô và **luôn dọn progress bar trong `finally`**. Nếu người dùng hủy giữa chừng, phải có báo cáo **đã tạo bao nhiêu, còn bao nhiêu**; không thông báo “thành công toàn bộ” khi chỉ tạo một phần.

Khi một lượt có thể mất hàng chục giây, cân nhắc chia batch bằng `EditorApplication.update` hoặc cơ chế editor task phù hợp; tránh chặn UI Editor quá lâu. Nhưng không được gọi Unity Editor API trên background thread tùy ý: nhiều API Unity yêu cầu main thread.

### 11.3. Seed ngẫu nhiên và tính tái lập

Nếu tạo địa hình/loot theo random, **ghi seed và phiên bản thuật toán** vào config/manifest. Tạo seed mới trong mỗi `Generate` làm tool khó tái lập; cùng input không còn cho cùng output. `System.Random(seed)` cho chuỗi xác định trong môi trường dùng chung thuật toán, nhưng với yêu cầu giống hệt **qua nhiều phiên bản runtime**, nên dùng PRNG có thuật toán do dự án định nghĩa và kiểm thử.

Ví dụ lưới spawn trong bài **không dùng random**: vị trí được tính từ row/column/spacing nên có thể kiểm tra chính xác bằng công thức. Với wave data, công thức tăng số Enemy cũng xác định và dễ viết test.

## 12. Kiểm thử công cụ thay vì chỉ nhìn scene có vẻ đúng

### 12.1. Ma trận kiểm thử bắt buộc

| Ca | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| A | Generate 10 wave khi folder trống | Có 10 asset; Wave_001 = 2 Enemy; Wave_010 = 20 |
| B | Chạy lại 10 wave không đổi input | `created=0, skipped=10`; không thêm file |
| C | Chỉ tạo sẵn Wave_001, chạy tool | Wave_001 giữ nguyên, chỉ thêm 9 asset |
| D | Đổi công thức sau khi đã tạo | Asset hiện có **không bị ghi đè**; cần Validate/Diff nếu muốn so dữ liệu |
| E | Không gán prefab hoặc chọn scene instance | Tool từ chối trước khi tạo asset |
| F | Scene grid 3×4, spacing 2,5 | Tạo 12 prefab instance; vị trí cuối local = (7,5; 0; 5) |
| G | Chạy lại grid cùng generatorKey | Không thêm instance |
| H | Đổi tên một spawn point rồi chạy lại | Không bị tạo trùng vì marker giữ identity |
| I | Duplicate một spawn point đã tạo | Tool phát hiện trùng marker và dừng |
| J | Nhấn Undo sau khi tạo grid | Nhóm instance vừa thêm được hoàn tác |
| K | Thử Generate trong Play Mode | Bị chặn, không tạo asset/scene content |
| L | Mở lại scene/Unity Editor sau Save | Asset, marker và prefab connection còn nguyên |
| M | Đặt parent trong scene khác | Object được tạo vào **scene của parent**, không nhầm active scene |
| N | File/asset do team khác đang dùng | Không ghi đè; review version control và collision policy |
| O | Nhân nhiều dataset lớn | Profile asset import/Editor responsiveness, có báo cáo khi bị hủy |

### 12.2. Unit test EditMode cho dữ liệu

Khi đã tạo `WaveDefinition`, có thể kiểm tra contract mà không cần chạy cả level. Tạo EditMode Test Assembly có reference tới runtime assembly chứa `MiniRunner.GeneratedContent`:

```csharp
using MiniRunner.GeneratedContent;
using NUnit.Framework;
using UnityEngine;

public sealed class WaveDefinitionTests
{
    [Test]
    public void ConfiguredWave_HasExpectedValues()
    {
        var data = ScriptableObject.CreateInstance<WaveDefinition>();
        try
        {
            data.Configure("wave.010", 10, 20, 0.35f, null);

            Assert.AreEqual("wave.010", data.WaveId);
            Assert.AreEqual(10, data.WaveIndex);
            Assert.AreEqual(20, data.EnemyCount);
            Assert.AreEqual(
                0.35f, data.SpawnIntervalSeconds, 0.0001f);
        }
        finally
        {
            Object.DestroyImmediate(data);
        }
    }
}
```

Test này chạy **EditMode**, nơi code `#if UNITY_EDITOR` được biên dịch. Nó kiểm tra dữ liệu trên một `ScriptableObject` tạm, **không ghi asset**. Cần thêm test khác cho `AssetDatabase`/scene prefab để xác minh chạy lại không trùng; nên đặt test trên **scene/folder tạm có cleanup**, không chạy tool thử nghiệm trên scene production.

## 13. Thực hành MiniRunner: từ tool tới nội dung gameplay

**Đề bài:** Bạn xây một prototype Arena có **10 wave** và một đấu trường với **3×4 spawn points**. Mỗi wave dùng cùng prefab Grunt, số lượng tăng **2 quái/wave** từ 2 và khoảng cách spawn giảm **0,05 s/wave** từ 0,8 s, không thấp hơn 0,1 s. Spawn point được sắp theo lưới X/Z, cách nhau 2,5 units. Cần sinh dữ liệu/scene bằng Editor và giữ được prefab connection.

**Các bước:**

1. Tạo `WaveDefinition.cs` và `GeneratedSpawnMarker.cs` dưới folder runtime; tạo hai EditorWindow trong `Assets/Editor`.
2. Tạo hai prefab `PFB_Enemy_Grunt` và `PFB_SpawnPoint`. Không gán `GeneratedSpawnMarker` trước vào prefab nguồn.
3. Mở Wave Generator, đặt `Wave count=10`, `First enemy count=2`, `Increase=2`, `First interval=0,8`; chạy và kiểm tra folder `Assets/Generated/Waves`.
4. Mở Scene Spawn Grid Generator, đặt parent `SpawnPoints_Generated` trong scene, key `arena.main.spawn-grid`, grid 3×4, spacing 2,5. Nhấn Generate.
5. Save scene và lưu cả `.asset`/`.meta` trong version control. Kiểm tra Console không có trùng ID hoặc prefab mất kết nối.
6. **Chạy lại cả hai tool**; xác nhận không có nội dung mới. Thử đổi tên một object và duplicate một object để kiểm tra marker.
7. Dùng một `WaveSpawner` runtime do bạn tự xây dựng để đọc `WaveDefinition`, chọn spawn point từ danh sách marker và Instantiate Enemy theo wave; **không gọi `AssetDatabase` trong player**.
8. Kiểm tra sau khi build: dữ liệu waves phải được tham chiếu từ scene/catalog/Addressables hoặc cơ chế tải phù hợp; **asset được tạo trên disk chưa có nghĩa nó tự được đưa vào build**.

### 13.1. Câu hỏi tính toán

1. Wave 1 và Wave 10 có bao nhiêu Enemy? Khoảng cách giữa lượt spawn là bao nhiêu?
2. Tổng số Enemy cần sinh qua 10 wave là bao nhiêu, giả định không có cơ chế nhân thêm?
3. Grid 3×4 có bao nhiêu điểm? Điểm `row=2, column=3` có localPosition bằng bao nhiêu?
4. Nếu folder đã có 4 file wave hợp lệ, chạy Generate cho 10 wave tạo bao nhiêu file mới?
5. Nếu một Visual Marker có key đúng nhưng tên bị đổi, khi chạy lại tool có sinh thêm marker ở cùng ô không? Nếu marker bị duplicate thì khác gì?
6. Vì sao không nên dùng `GenerateUniqueAssetPath` để chữa trùng tên trong lần regenerate, và tại sao scene Undo không thể coi là backup của những `.asset` đã ghi?

### 13.2. Tự đối chiếu

- Wave 1: `2 + 2×0 = 2` Enemy, `0,8s`. Wave 10: `2 + 2×9 = 20` Enemy, `max(0,1; 0,8-0,05×9)=0,35s`.
- Tổng `2+4+6+...+20 = 10(2+20)/2 = 110` Enemy.
- `3×4=12` spawn points. Điểm cuối có `localPosition=(3×2,5;0;2×2,5)=(7,5;0;5)`.
- Có 4 file đúng tên đã có → tạo **6 file mới**, giữ 4 file cũ nguyên vẹn.
- Đổi tên không thay marker nên **skip**. Duplicate sao chép key/row/column nên tool **phát hiện trùng và dừng**, không đoán bản nào cần giữ.
- `GenerateUniqueAssetPath` có thể tạo `Wave_001 1.asset` làm trùng wave logic. Scene Undo hỗ trợ object/scene, còn tạo asset mới cần version control/backup rõ ràng.

## 14. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Script không compile ở player build | `using UnityEditor` nằm trong runtime assembly | Đặt tool vào `Editor` hoặc asmdef Editor-only |
| Tool không xuất hiện trong menu | Sai `[MenuItem]`, compilation error hoặc file Editor chưa compile | Kiểm tra Console/assembly |
| Tạo asset nhưng bị mất reference | Xóa rồi tạo lại làm đổi GUID/.meta | Giữ asset/.meta và cập nhật có kiểm soát |
| Lần hai sinh thêm Wave_001 1.asset | Dùng `GenerateUniqueAssetPath` cho regenerate | ID/path ổn định + skip/validate |
| Wave cũ không nhận công thức mới | Generate Missing cố ý bỏ qua file đã có | Thêm Validate/Diff, update có confirmation |
| Object được tạo sai scene | InstantiatePrefab không chỉ định scene parent | Dùng overload có `destinationScene` |
| Prefab instance mất kết nối | Dùng cách clone không giữ prefab link | `PrefabUtility.InstantiatePrefab` |
| Không Undo được grid | Quên `Undo.RegisterCreatedObjectUndo` | Tạo Undo group và ghi thay đổi trước khi mutate |
| Chạy lại spawn grid bị nhân đôi | Chỉ so tên object hoặc không có marker | Dùng key + row/column ổn định |
| Duplicate marker làm tool không chạy | Hai object mang cùng identity | Giữ bản chính, xóa/đổi marker của bản copy có chủ ý |
| Chỉnh spacing nhưng ô cũ không dời | Tool chỉ Generate Missing | Tạo workflow Update Existing có preview riêng |
| Tạo nhầm khi đang Play Mode | Không kiểm tra trạng thái Editor | Chặn `isPlayingOrWillChangePlaymode` |
| Asset import bị treo sau lỗi | Thiếu `StopAssetEditing` khi có exception | Bọc trong `try/finally` |
| Asset mới không xuất hiện trong build | Chưa có reference hoặc chưa được catalog hóa | Gán/đăng ký qua scene, Addressables hay hệ tải phù hợp |
| 500 asset làm Editor giật | Import/refresh quá nhiều, thiếu batching/progress | Profile và batch những API hỗ trợ, chia nhỏ công việc |

## 15. Tổng kết và tài liệu Unity chính thức

**Sinh dữ liệu và nội dung lặp lại là bài toán tính đúng và khả năng lặp lại, không chỉ tốc độ thao tác.** Một công cụ Editor tin cậy cần:

1. **Input contract rõ**: công thức, prefab asset, output folder, generatorKey, kích thước/đơn vị.
2. **Validation trước write**: không ghi khi thiếu prefab, trùng identity hoặc xung đột đường dẫn.
3. **Output dự đoán được**: tên file và ID ổn định, parent riêng, giữ prefab connection.
4. **Chạy lại an toàn**: Generate Missing/Validate/Update/Replace là các chế độ khác nhau, không âm thầm ghi đè.
5. **Có đường phục hồi**: Undo cho scene, version control cho asset, `.meta` được giữ.
6. **Editor-only sạch**: không có API `UnityEditor` trong player build và không sinh dữ liệu lúc Play Mode trừ khi được thiết kế cho runtime.
7. **Kiểm thử sau khi sinh**: đọc lại asset và scene, kiểm tra số lượng, identity, prefab overrides, build inclusion và hiệu năng Editor.

### Tài liệu Unity chính thức

- [Unity 6 — EditorWindow](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityeditor/editorwindow)
- [Unity 6 — AssetDatabase.CreateAsset](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityeditor/assetdatabase/createasset)
- [Unity 6 — AssetDatabase.GenerateUniqueAssetPath](https://docs.unity.com/en-us/engine/6000.6/script-reference/unityeditor/assetdatabase/generateuniqueassetpath)
- [Unity 6 — AssetDatabase.IsValidFolder](https://docs.unity.com/en-us/engine/6000.6/script-reference/unityeditor/assetdatabase/isvalidfolder)
- [Unity 6 — PrefabUtility.InstantiatePrefab](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityeditor/prefabutility/instantiateprefab)
- [Unity 6 — Undo.RegisterCreatedObjectUndo](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityeditor/undo/registercreatedobjectundo)
- [Unity 6 — EditorSceneManager.MarkSceneDirty](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityeditor/scenemanagement/editorscenemanager/markscenedirty)
- [Unity 6 — EditorUtility.SetDirty](https://docs.unity.com/en-us/engine/6000.6/script-reference/unityeditor/editorutility/setdirty)
- [Unity 6 — AssetDatabase.StartAssetEditing](https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/assetdatabase/startassetediting)
