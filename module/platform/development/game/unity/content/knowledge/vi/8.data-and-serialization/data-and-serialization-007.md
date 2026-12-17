# Quản lý đổi tên trường, thay đổi kiểu và di chuyển dữ liệu cũ trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, bạn phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình hành vi với C# và `MonoBehaviour`; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Khi dự án phát triển, dữ liệu của các component, prefab, `ScriptableObject` và tệp save game cũng thay đổi. Một thay đổi nhỏ như đổi tên `hitPoints` thành `currentHealth` có thể làm giá trị đã thiết lập trong Inspector bị mất nếu không quản lý quá trình nâng cấp.

Bài học thuộc chương **Dữ liệu và serialization** này giúp bạn:

1. Phân biệt **dữ liệu Unity serialization** trong scene/prefab/`ScriptableObject` với **dữ liệu save game** do ứng dụng tự lưu.
2. Đổi tên field đã serialize bằng `FormerlySerializedAs` và hiểu chính xác phạm vi hỗ trợ của thuộc tính này.
3. Thay đổi kiểu dữ liệu bằng quy trình **giữ dữ liệu cũ → chuyển đổi → ghi lại → kiểm tra → loại bỏ phần cũ**, thay vì chỉ sửa kiểu trong mã.
4. Thiết kế phiên bản schema và hàm migration để đọc bản save cũ vào mô hình hiện tại.
5. Kiểm tra ảnh hưởng lên prefab variants, nested prefabs, scene instance overrides, asset tham chiếu và runtime.
6. Xây dựng phương án backup, migration có thể chạy lại an toàn, kiểm thử hồi quy và phát hành có khả năng phục hồi.

## 1. Serialization thực sự lưu những gì?

**Serialization** là quá trình chuyển trạng thái dữ liệu sang dạng có thể lưu, truyền hoặc dựng lại. Trong Unity, có ít nhất hai con đường cần xét riêng:

| Nơi có dữ liệu | Ai điều khiển định dạng và vòng đời? | Ví dụ | Rủi ro khi sửa code |
| --- | --- | --- | --- |
| **Unity serialized data** | Hệ thống serialize của Unity | Giá trị component trong scene `.unity`, prefab `.prefab`, `ScriptableObject` `.asset`, prefab overrides | Đổi field hoặc cấu trúc làm Unity không khôi phục giá trị đã lưu |
| **Save game của ứng dụng** | Mã lưu game và format bạn chọn | JSON trong `Application.persistentDataPath`, bản lưu cloud, hồ sơ người chơi | Save phiên bản cũ không khớp schema mới hoặc bị ghi đè khi đọc lỗi |
| **Dữ liệu bên ngoài** | Server, pipeline nội dung hoặc thư viện thứ ba | JSON từ API, bảng cấu hình, database, Addressables metadata | Không thể giả định Unity tự đổi tên field hoặc chuyển kiểu cho mọi định dạng |

```mermaid
flowchart TD
    Code["C# field / DTO mới"] --> UnityData["Unity serialization"]
    Code --> SaveCode["Mã đọc/ghi save riêng"]
    UnityData --> Editor["Scene / Prefab / ScriptableObject"]
    SaveCode --> OldSave["Save JSON v1"]
    OldSave --> Migration["Migration v1 → v2"]
    Migration --> NewSave["Đối tượng Save v2"]
    Editor --> Test["Kiểm tra Editor và player"]
    NewSave --> Test
```

**Điểm cốt lõi:** `[FormerlySerializedAs]` hỗ trợ nhận diện **tên field cũ trong quy trình Unity serialization**, nhưng **không phải** giải pháp tổng quát cho việc đổi kiểu, nâng cấp mọi JSON bên thứ ba, thay tên key trong `PlayerPrefs` hoặc thay đổi cấu trúc dữ liệu trên server.

### Những gì Unity thường serialize

Đối với field của `MonoBehaviour`, `ScriptableObject` và các lớp dữ liệu được hỗ trợ, Unity thường serialize **instance field** public hoặc private có `[SerializeField]` nếu kiểu được hệ thống hỗ trợ. Các điều kiện cụ thể phụ thuộc phiên bản Unity và kiểu dữ liệu.

Ví dụ:

```csharp
using System;
using UnityEngine;

[Serializable]
public class WeaponStats
{
    public int damage = 10;
    [SerializeField] private float cooldown = 0.5f;
}

public sealed class PlayerConfiguration : MonoBehaviour
{
    [SerializeField] private int hitPoints = 100;
    [SerializeField] private WeaponStats weapon = new WeaponStats();

    public int HitPoints => hitPoints;
}
```

Trong ví dụ này, `hitPoints` là field private nhưng được Unity serialize vì có `[SerializeField]`. `HitPoints` là **property chỉ đọc** và bản thân nó không phải một serialized field thông thường. Những field `static`, `const` hoặc `readonly` không được lưu như field Unity serialized thông thường. Kiểu dữ liệu cũng phải được Unity hỗ trợ; ví dụ `Dictionary<TKey, TValue>` không được bộ serializer cơ bản hỗ trợ như một field thông thường.

Không nên cho rằng mọi thứ xuất hiện trong debugger đều được Unity tự lưu. **Trạng thái runtime** như máu hiện tại của nhân vật có thể cần được chuyển rõ ràng sang một mô hình save game thay vì lưu bằng prefab asset.

## 2. Đổi tên serialized field an toàn với `FormerlySerializedAs`

### Vấn đề khi đổi tên trực tiếp

Giả sử prefab `Player.prefab` đang lưu `hitPoints = 75` trong Inspector:

```csharp
using UnityEngine;

public sealed class PlayerStats : MonoBehaviour
{
    [SerializeField] private int hitPoints = 100;
}
```

Nếu thay tên field trong script thành `currentHealth` mà không khai báo mapping, Unity có thể không còn ghép được dữ liệu có khóa `hitPoints` trong prefab/scene với field mới. Kết quả thường thấy là field mới nhận giá trị khởi tạo/default thay vì giá trị đã cấu hình.

### Giải pháp khi **chỉ đổi tên, giữ nguyên kiểu**

```csharp
using UnityEngine;
using UnityEngine.Serialization;

public sealed class PlayerStats : MonoBehaviour
{
    [FormerlySerializedAs("hitPoints")]
    [SerializeField] private int currentHealth = 100;

    public int CurrentHealth => currentHealth;
}
```

`FormerlySerializedAs` thuộc namespace `UnityEngine.Serialization`. Tên chuỗi trong attribute phải là **tên field serialized trước đây**, đúng chính tả và phân biệt trường hợp cần thiết. Khi Unity deserialize dữ liệu cũ có field `hitPoints`, hệ thống có thể ánh xạ nó vào `currentHealth`.

**Điều kiện:** đây là đổi tên **field**, không thay đổi kiểu hoặc diễn giải ý nghĩa dữ liệu. `FormerlySerializedAs` không cần dùng cho một property C# chỉ được tính từ field.

### Cách triển khai có kiểm soát

1. Tạo branch/version control checkpoint; sao lưu scene, prefab, `ScriptableObject` và tệp liên quan.
2. Xác định **field cũ**, kiểu cũ và mọi nơi đã serialize nó (scene, prefab asset, variant, ScriptableObject).
3. Đổi tên trong mã, thêm `[FormerlySerializedAs("hitPoints")]` vào field mới **trước khi để Unity ghi lại dữ liệu**.
4. Đợi Unity biên dịch lại; mở các scene và prefab đại diện, so sánh giá trị trong Inspector với bản trước sửa.
5. Kiểm tra **Prefab Overrides**: base, variant, nested prefab và scene instance đều có thể có giá trị riêng cần giữ.
6. Lưu những asset/scene đã được nâng cấp và xác nhận dữ liệu vẫn đúng sau khi đóng/mở lại Editor hoặc tải lại scene.
7. Chỉ cân nhắc bỏ attribute sau khi chắc chắn **mọi dữ liệu cũ cần hỗ trợ đã được chuyển hoặc không còn được mở lại**. Giữ attribute thêm các phiên bản khi còn tài nguyên cũ thường an toàn hơn việc xóa quá sớm.

`FormerlySerializedAs` hỗ trợ ánh xạ tên, **không bảo đảm mọi prefab override hoặc cấu trúc serialization phức tạp đều được nâng cấp đúng mà không kiểm chứng**. Cần so sánh giá trị thực tại các tầng prefab.

### Đổi tên qua nhiều lần

Ví dụ một dự án từng dùng `hp`, sau đó `hitPoints`, cuối cùng `currentHealth`. Mỗi lần đổi phải bảo toàn đường nâng cấp tương ứng; Unity hỗ trợ việc khai báo những tên cũ qua các attribute phù hợp, nhưng **không được giả định chỉ tên mới nhất là đủ** cho những asset đã bỏ qua vài phiên bản và chưa từng được mở/lưu lại.

```csharp
[FormerlySerializedAs("hp")]
[FormerlySerializedAs("hitPoints")]
[SerializeField] private int currentHealth = 100;
```

Hãy thử với bản scene/prefab thật được tạo từ **từng phiên bản nguồn**, thay vì chỉ kiểm tra prefab vừa được lưu bằng phiên bản Editor hiện tại.

## 3. Thay đổi kiểu dữ liệu: cần migration tường minh

### Vì sao đổi `int` sang `float` nguy hiểm hơn đổi tên?

Phiên bản đầu lưu `hitPoints` là `int`, ví dụ 75. Phiên bản mới muốn `healthPoints` là `float` để hỗ trợ máu lẻ. Nếu bạn chỉ thay:

```csharp
[SerializeField] private int hitPoints = 100;
```

thành:

```csharp
[SerializeField] private float healthPoints = 100f;
```

thì đã **đổi cả tên lẫn kiểu**. Không có lý do để chắc chắn Unity tự bảo toàn giá trị cũ trên mọi scene, prefab, override và phiên bản Unity. Kể cả giữ tên và đổi kiểu, không nên coi mọi phép chuyển kiểu tự động đều an toàn: còn có làm tròn, mất chính xác, mảng/list, tham chiếu, cách lưu của hệ thống serialization và những ngữ nghĩa gameplay khác nhau.

### Quy trình hai giai đoạn

**Giai đoạn A — đổi tên nhưng giữ kiểu:** dùng `FormerlySerializedAs` để nâng field `hitPoints` kiểu `int` lên `currentHealth` cũng kiểu `int`; mở và lưu các asset cần chuyển.

**Giai đoạn B — giữ field trung gian, thêm field kiểu mới:** đừng xóa dữ liệu cũ ngay. Thay bằng một field legacy vẫn nhận dữ liệu `int`, và một field mới `float`:

```csharp
using UnityEngine;
using UnityEngine.Serialization;

public sealed class PlayerStats : MonoBehaviour
{
    // Đọc các dữ liệu đã được lưu dưới tên currentHealth (kiểu int).
    [FormerlySerializedAs("currentHealth")]
    [SerializeField] private int legacyCurrentHealth = 100;

    [SerializeField] private float healthPoints = 100f;

    // Không đặt giá trị khởi tạo = 2: asset cũ chưa có field này.
    [SerializeField, HideInInspector] private int serializedVersion;

    public float HealthPoints => healthPoints;

    public bool UpgradeToV2()
    {
        if (serializedVersion >= 2)
            return false;

        healthPoints = legacyCurrentHealth;
        serializedVersion = 2;
        return true;
    }
}
```

**Giả định bắt buộc của đoạn mã:** toàn bộ asset cần nâng đã được lưu sau **giai đoạn A**, nên tên serialized cũ hiện là `currentHealth`. Nếu có asset vẫn giữ `hitPoints`, phải hỗ trợ thêm đường đổi tên cũ và **thử trên dữ liệu thật trước khi triển khai hàng loạt**. Đừng xóa `legacyCurrentHealth` khi chưa xác minh tất cả đối tượng đã nâng cấp.

Trong ví dụ:

- Giá trị cũ `75` (kiểu `int`) được đọc vào `legacyCurrentHealth`.
- `UpgradeToV2()` chuyển thành `healthPoints = 75f` (kiểu `float`), sau đó đánh dấu `serializedVersion = 2`.
- Gọi `UpgradeToV2()` lần thứ hai **không** ghi đè giá trị mới nếu version đã là 2. Đây là tính **idempotent** cần có của migration.
- Field `serializedVersion` **không có initializer đặt thành 2** để dữ liệu chưa từng có version field có thể được phân loại là cũ (0) trong quy trình này.
- Khi tạo object hoàn toàn mới, cũng cần bảo đảm schema của nó được khởi tạo/ghi là phiên bản hiện hành trước khi dùng; đây là trách nhiệm của công cụ tạo nội dung hoặc logic khởi tạo.

**Không nên dùng `Awake` để âm thầm tuyên bố đã nâng cấp toàn bộ asset.** Chạy một phép chuyển đổi lúc runtime chỉ thay đổi instance trong bộ nhớ; nó **không tự lưu lại scene/prefab asset trong Project**. Migration bền vững cho nội dung Editor cần một bước lưu asset/scene được kiểm soát.

### Lưu dữ liệu Editor đã chuyển đổi

Đối với scene hoặc prefab/`ScriptableObject`, quy trình có thể là:

1. Mở scene/prefab cần chuyển; kiểm tra component có giá trị legacy không.
2. Chạy `UpgradeToV2()` qua **công cụ Editor có chủ đích** hoặc thao tác tương đương trên đối tượng cần nâng.
3. Đánh dấu đối tượng/scene đã thay đổi và lưu bằng API Unity Editor phù hợp; với **prefab instance**, cần ghi nhận thay đổi như **prefab instance property modifications** để không mất override khi lưu.
4. Đối với **prefab asset**, có thể dùng quy trình `PrefabUtility.LoadPrefabContents`, sửa các component, `PrefabUtility.SaveAsPrefabAsset`, rồi `PrefabUtility.UnloadPrefabContents` (trong mã đặt dưới thư mục Editor hoặc được biên dịch chỉ trong Editor).
5. Với **scene asset**, mở scene qua `EditorSceneManager`, nâng component có liên quan, mark dirty và save scene có kiểm soát.
6. Với `ScriptableObject`, sửa asset qua Editor, mark dirty và lưu asset qua cơ chế Editor tương ứng.

Đây là **hướng triển khai công cụ migration**, không phải hướng dẫn chạy tùy ý trên toàn Project. Đặc biệt, xử lý **base prefab, prefab variant, nested instance và scene instance** cần kế hoạch thứ tự rõ ràng; một tool chỉ nâng prefab gốc mà bỏ qua overrides vẫn có thể làm mất dữ liệu trường hợp đặc biệt.

### Khi nào có thể xóa field legacy?

Chỉ sau khi đã:

- Chuyển đổi và **ghi lại** toàn bộ asset/scene nằm trong phạm vi hỗ trợ.
- Kiểm tra ít nhất một ví dụ từ từng loại: prefab source, prefab variant, nested prefab, instance trong scene, ScriptableObject (nếu có).
- Chạy lại migration một lần và xác minh nó **không làm thay đổi dữ liệu đã ở v2**.
- So sánh giá trị trước/sau, đặc biệt các giá trị không mặc định.
- Giữ bản backup để phục hồi khi có lỗi hoặc khi cần mở nhánh dự án cũ.

Nếu còn bản save hoặc asset cũ được phát hành bên ngoài, việc xóa field legacy của nội dung Editor **không có nghĩa có thể bỏ luôn bộ chuyển đổi save game**.

## 4. Đổi tên kiểu, namespace, assembly và cấu trúc dữ liệu

Đổi tên field chỉ là một trong các thay đổi có thể ảnh hưởng đến serialization.

| Thay đổi | Cơ chế hoặc chiến lược cần xem xét | Điều không được giả định |
| --- | --- | --- |
| Đổi tên field, **giữ nguyên kiểu** | `FormerlySerializedAs` | Không tự đổi key của mọi hệ lưu dữ liệu |
| `int` thành `float`, `string` thành enum | Field legacy + mã chuyển đổi rõ ràng + version | Không tự bảo toàn ý nghĩa dữ liệu khi ép kiểu |
| Một field thành nhiều field | Chuyển đổi logic: ví dụ `fullName` thành `firstName`/`lastName` | Không thể suy mọi giá trị khi thiếu dữ kiện |
| Nhiều field thành một field | Quy tắc merge và xử lý xung đột | Không được xóa field nguồn trước khi kiểm chứng |
| Đổi tên class/namespace/assembly | Kiểm tra liên kết script, metadata và cơ chế như `MovedFrom` khi phù hợp | `FormerlySerializedAs` không đổi tên type |
| Thay cấu trúc của `[SerializeReference]` | Migration kiểu managed reference, xử lý tên type/assembly | Không phải dữ liệu luôn là field inline thông thường |
| Đổi `List<T>` thành `Dictionary<K,V>` | Thiết kế định dạng trung gian được Unity hỗ trợ và phép chuyển đổi | Unity serializer cơ bản không serialize Dictionary field như List |
| Đổi asset reference | Công cụ remap reference có kiểm tra GUID/local ID | Đổi tên đường dẫn không tự khôi phục asset bị mất `.meta` |

**`MovedFrom`** nằm trong hệ hỗ trợ cập nhật API/serialization của Unity và có thể giúp bảo toàn dữ liệu khi di chuyển tên class, namespace hoặc assembly trong những trường hợp được hỗ trợ. Nhưng nó **không thay thế** việc kiểm tra `.meta`, tham chiếu script, managed reference hay quá trình migration schema. Khi có `[SerializeReference]` với kiểu đa hình, cần kiểm thử riêng vì tên kiểu và assembly là một phần quan trọng của cách Unity nhận diện dữ liệu.

### Về `ISerializationCallbackReceiver`

`OnBeforeSerialize` và `OnAfterDeserialize` cho phép xử lý một số chuyển đổi dữ liệu có kiểm soát. Tuy nhiên callback serialization có thể xảy ra ở thời điểm đặc biệt và trên thread khác main thread. Không gọi API scene/GameObject, tạo/xóa object hay thao tác I/O không an toàn trong callback. Nếu cần migration nội dung Editor phức tạp, ưu tiên **công cụ migration tường minh** chạy trong ngữ cảnh Editor thay vì giấu các tác động lớn trong callback.

Tương tự, `OnValidate` hữu ích để kiểm tra/chuẩn hóa giá trị trong Editor, nhưng không nên dựa vào nó như quy trình **duy nhất** để nâng cấp hàng loạt dữ liệu versioned hoặc lưu dữ liệu bền vững.

## 5. Save game cần version độc lập với serialized component

Prefab hoặc scene thuộc **nội dung dự án**. Một save game trong máy người chơi có vòng đời khác: người chơi có thể nâng trực tiếp từ game phiên bản 1 lên phiên bản 4 mà không từng chạy phiên bản 2 hay 3. Vì vậy, mã đọc save phải hiểu **schema version**, không dựa vào việc Unity Editor đã mở lại các asset.

Ví dụ schema:

**V1** đã được game cũ phát hành:

```json
{
  "version": 1,
  "playerName": "Linh",
  "hp": 75,
  "coins": 12
}
```

Trong **V2**, hệ thống đổi tên `hp` thành `healthPoints`, đổi kiểu `int` sang `float`, đồng thời thêm field `difficulty`:

```json
{
  "version": 2,
  "playerName": "Linh",
  "healthPoints": 75.0,
  "coins": 12,
  "difficulty": "Normal"
}
```

**Quy tắc chuyển đổi của bài:**

- `playerName`: giữ nguyên chuỗi, không tự đổi tên nhân vật.
- `hp` nguyên kiểu `int`: đưa sang `healthPoints` kiểu `float` bằng phép chuyển `75 → 75f`.
- `coins`: giữ nguyên số lượng `12`; không nhân đôi, không reset.
- `difficulty`: dữ liệu v1 không có thông tin này, nên **quy ước migration rõ ràng** mặc định `"Normal"`.
- `version`: nâng lên `2` sau khi dữ liệu đã chuyển thành công.

Đây là dữ liệu giả định dành cho bài học; quy tắc chuyển đổi trong game thật phải theo yêu cầu gameplay và có thể cần biện pháp xử lý khác với số âm, lỗi giá trị hoặc dữ liệu thiếu.

## 6. Ví dụ C#: DTO và migration từ save V1 sang V2

### Khai báo các model cho từng schema

Ví dụ dùng `JsonUtility` của Unity. Các class đều là dữ liệu thường, có `[Serializable]` và field được hỗ trợ; không sử dụng `Dictionary<TKey,TValue>` hay mã sinh kiểu động.

```csharp
using System;

[Serializable]
public sealed class SaveHeader
{
    public int version;
}

[Serializable]
public sealed class SaveV1
{
    public int version;
    public string playerName;
    public int hp;
    public int coins;
}

[Serializable]
public sealed class SaveV2
{
    public int version;
    public string playerName;
    public float healthPoints;
    public int coins;
    public string difficulty;
}
```

`SaveHeader` chỉ đọc phần `version`, nên không cần biết trước toàn bộ dữ liệu của schema cũ. Lưu ý `JsonUtility` có quy tắc serialization riêng của Unity; nếu JSON ở server có field dạng tùy ý, dictionary, polymorphism hoặc cú pháp cần xử lý đặc biệt, phải cân nhắc serializer phù hợp với runtime và IL2CPP của project.

### Hàm nâng phiên bản và kiểm tra giá trị

```csharp
using System;
using UnityEngine;

public static class SaveMigration
{
    public const int CurrentVersion = 2;

    public static SaveV2 ReadAsCurrent(string json)
    {
        if (string.IsNullOrWhiteSpace(json))
            throw new ArgumentException("Save JSON is empty.", nameof(json));

        SaveHeader header = JsonUtility.FromJson<SaveHeader>(json);

        if (header == null)
            throw new FormatException("Cannot read save header.");

        SaveV2 current;

        switch (header.version)
        {
            case 1:
                SaveV1 old = JsonUtility.FromJson<SaveV1>(json);
                if (old == null)
                    throw new FormatException("Cannot read v1 save.");

                current = new SaveV2
                {
                    version = CurrentVersion,
                    playerName = old.playerName,
                    healthPoints = old.hp,
                    coins = old.coins,
                    difficulty = "Normal"
                };
                break;

            case CurrentVersion:
                current = JsonUtility.FromJson<SaveV2>(json);
                break;

            default:
                throw new NotSupportedException(
                    "Unsupported save version: " + header.version);
        }

        Validate(current);
        return current;
    }

    public static string WriteCurrent(SaveV2 current)
    {
        Validate(current);
        current.version = CurrentVersion;
        return JsonUtility.ToJson(current, true);
    }

    private static void Validate(SaveV2 state)
    {
        if (state == null)
            throw new FormatException("Save data is null.");

        if (string.IsNullOrWhiteSpace(state.playerName))
            throw new FormatException("Missing playerName.");

        if (state.coins < 0 ||
            float.IsNaN(state.healthPoints) ||
            float.IsInfinity(state.healthPoints) ||
            state.healthPoints < 0f)
        {
            throw new FormatException("Invalid stats values.");
        }

        if (string.IsNullOrWhiteSpace(state.difficulty))
            throw new FormatException("Missing difficulty.");
    }
}
```

**Phân tích kỹ:**

- `ReadAsCurrent` luôn trả về **`SaveV2`** để gameplay chỉ xử lý mô hình hiện hành.
- Chỉ khi `version == 1` mới đọc `SaveV1` và gọi quy tắc chuyển đổi. Không đổi tên field trong JSON bằng tìm/thay chuỗi vì có thể ảnh hưởng tới giá trị chuỗi hoặc cấu trúc khác.
- Với `version == 2`, đọc trực tiếp schema hiện tại rồi validate.
- Version **0 hoặc lớn hơn 2** bị từ chối. Version 0 có thể là dữ liệu không có header, hỏng hoặc đến từ bản game cổ hơn; phải thiết kế importer riêng nếu bạn thực sự cần hỗ trợ.
- `WriteCurrent` đặt `version = 2` trên đối tượng truyền vào. Nếu không muốn làm thay đổi đối tượng đầu vào, hãy tạo bản sao trước khi gọi hoặc sửa hàm để tạo DTO mới.
- `JsonUtility` có thể cho giá trị mặc định đối với field bị thiếu, đặc biệt field số là `0`; một phép `Validate` đơn giản **không nhận diện mọi trường hợp thiếu field**. Hệ thống production nên kiểm tra định dạng chặt hơn, checksum hoặc schema validation phù hợp khi dữ liệu không tin cậy.

**Không tự động ghi đè file cũ trong `ReadAsCurrent`.** Hàm đọc chỉ tạo dữ liệu đã chuyển trong bộ nhớ; chỉ khi game xác nhận dữ liệu hợp lệ, có backup và chính sách ghi mới nên lưu thành phiên bản hiện tại.

### Kiểm tra bằng một MonoBehaviour

Có thể gắn `SaveMigrationDemo.cs` vào GameObject của scene thử:

```csharp
using UnityEngine;

public sealed class SaveMigrationDemo : MonoBehaviour
{
    [ContextMenu("Test V1 to V2 Migration")]
    private void RunExample()
    {
        string oldJson =
            "{\"version\":1,\"playerName\":\"Linh\",\"hp\":75,\"coins\":12}";

        SaveV2 upgraded = SaveMigration.ReadAsCurrent(oldJson);

        Debug.Assert(upgraded.version == 2);
        Debug.Assert(upgraded.playerName == "Linh");
        Debug.Assert(Mathf.Approximately(upgraded.healthPoints, 75f));
        Debug.Assert(upgraded.coins == 12);
        Debug.Assert(upgraded.difficulty == "Normal");

        string newJson = SaveMigration.WriteCurrent(upgraded);
        SaveV2 secondRead = SaveMigration.ReadAsCurrent(newJson);

        Debug.Assert(secondRead.version == 2);
        Debug.Assert(Mathf.Approximately(secondRead.healthPoints, 75f));
        Debug.Assert(secondRead.coins == 12);

        Debug.Log("Migrated save: " + newJson);
    }
}
```

Chọn **Test V1 to V2 Migration** từ menu ngữ cảnh của component trong Editor hoặc gọi `RunExample` theo một đường kiểm thử phù hợp. `Debug.Assert` phù hợp minh họa trong Editor/Development Build; không nên phụ thuộc vào assert hoặc log để bảo vệ dữ liệu của bản phát hành. Với dữ liệu lưu thật, dùng kiểm thử tự động và xử lý lỗi chủ động.

**Kết quả mong đợi:** phiên bản 2, tên Linh, máu 75, 12 xu, độ khó Normal. Đọc lại JSON v2 phải cho cùng dữ liệu logic; điều kiện này được gọi là **round-trip test**.

## 7. Di chuyển tệp save cũ an toàn trên thiết bị

Mã migration đúng vẫn có thể làm mất tiến trình nếu quy trình đọc/ghi file thiếu biện pháp an toàn. Nơi lưu phổ biến của Unity là `Application.persistentDataPath`, nhưng đường dẫn và cơ chế lưu khác nhau theo Windows, Android, iOS, WebGL và các nền tảng khác.

### Quy trình nâng save có backup

1. **Không mở file theo chế độ ghi ngay lập tức.** Đọc toàn bộ dữ liệu cũ ở chế độ đọc.
2. Tạo **bản sao lưu hoặc giữ nguyên file gốc**, đặc biệt khi version không nhận diện được.
3. Đọc version và thử chuyển đổi bằng hàm thuần dữ liệu.
4. Validate những bất biến cần thiết (ví dụ máu không âm, số xu không âm, tên nhân vật hợp lệ).
5. Nếu thành công, ghi dữ liệu mới ra **file tạm** trong vùng lưu được phép; xác nhận nội dung có thể đọc lại.
6. Dùng phương pháp thay thế/đổi tên file phù hợp với nền tảng và quy tắc backup để đưa bản mới thành file chính. Đừng mặc định mọi filesystem có thao tác rename/replace nguyên tử giống nhau.
7. Nếu quá trình thất bại, **giữ lại bản cũ** và báo lỗi để người chơi có thể thử lại hoặc được phục hồi; không tạo một save mới rỗng rồi ghi đè âm thầm.
8. Chỉ khi đã xác minh migration bền vững mới cân nhắc dọn bản backup theo chính sách của ứng dụng.

```mermaid
flowchart TD
    A["Đọc save gốc, không ghi đè"] --> B{"Version được hỗ trợ?"}
    B -->|Không| Keep["Giữ file cũ, báo lỗi rõ ràng"]
    B -->|Có| C["Chuyển dữ liệu lên schema hiện tại"]
    C --> D{"Validate thành công?"}
    D -->|Không| Keep
    D -->|Có| E["Giữ backup + ghi file tạm"]
    E --> F{"Đọc/kiểm tra file tạm OK?"}
    F -->|Không| Keep
    F -->|Có| G["Thay file chính theo cơ chế an toàn của nền tảng"]
    G --> H["Ghi nhận kết quả, tiếp tục gameplay"]
```

Với **WebGL**, lưu trữ trong trình duyệt có đặc thù về đồng bộ và quota; với mobile, hệ điều hành có thể ngắt ứng dụng. Nên test cả khi **đang ghi mà ứng dụng bị thoát**, bộ nhớ gần đầy và người chơi cập nhật qua nhiều phiên bản. Đừng hứa một phương thức ghi đơn giản là “an toàn tuyệt đối” trên mọi nền tảng.

### Di chuyển bản lưu cloud

Nếu có đồng bộ cloud, cần xác định rõ **nguồn nào là mới nhất** và ai có quyền ghi. Hai thiết bị có thể chạy phiên bản game khác nhau, nên không thể luôn lấy dữ liệu cũ rồi ghi đè bản mới. Nên giữ version, revision/timestamp đáng tin cậy do hệ thống quản lý, chính sách xử lý xung đột, và tương thích ngược được định nghĩa. Nếu game mới đã ghi schema v2 thì client cũ chỉ hiểu v1 cần được chặn, nâng cấp hoặc dùng cơ chế chuyển đổi an toàn; không cho phép client cũ âm thầm làm mất field mới.

## 8. Prefab variants, nested prefab và scene overrides khi migration

Thay đổi serialized field có thể ảnh hưởng khác nhau ở mỗi tầng prefab:

```text
PlayerBase.prefab                 [hitPoints = 100]
└── PlayerFast.prefab (variant)   [hitPoints override = 60]
    └── Level01 instance         [hitPoints override = 75]
```

Mỗi giá trị có thể nằm tại một lớp serialize/override riêng. Khi đổi tên `hitPoints` hoặc thay kiểu, cần giữ lại **100**, **60** và **75** đúng chỗ, không chỉ sửa prefab gốc.

| Dữ liệu cần kiểm tra | Ví dụ | Rủi ro nếu chỉ migrate một nơi |
| --- | --- | --- |
| Prefab base asset | `PlayerBase.hitPoints = 100` | Giá trị nguồn đổi nhưng variant vẫn chứa đường property cũ |
| Prefab variant | `PlayerFast.hitPoints = 60` | Mất override; variant kế thừa sai giá trị nguồn |
| Nested prefab instance | `PlayerFast` nằm trong prefab đội hình | Override trong prefab chứa có thể không được nâng cấp |
| Instance trong scene | `Level01.PlayerFast.hitPoints = 75` | Vị trí chơi có giá trị cục bộ không còn được khôi phục |
| ScriptableObject asset | `PlayerBalance.asset` chứa thông số | Giá trị trong asset riêng bị đặt lại hoặc không được đọc |
| Runtime save file | `hp = 75` của người chơi đã lưu | Không thể sửa bằng cách mở Prefab Mode |

**Thứ tự nâng cấp đề xuất:** snapshot dữ liệu, cập nhật mã hỗ trợ tên cũ, thử prefab base, các variant, nested instances, scene instances, ScriptableObject, cuối cùng kiểm thử runtime và save file. Với bộ công cụ tự động, cần đảm bảo nó không **Apply** một override ở scene vào prefab source ngoài ý muốn.

### Quy trình kiểm chứng trước khi lưu

Dùng bảng so sánh có giá trị không mặc định:

| Đối tượng | V1 trước sửa | V2 sau migration | Điều kiện PASS |
| --- | ---: | ---: | --- |
| `PlayerBase` | `hitPoints = 100` | `healthPoints = 100f` | Giá trị nguồn đúng |
| `PlayerFast` variant | `hitPoints = 60` | `healthPoints = 60f` | Override variant vẫn độc lập |
| `Level01` instance | `hitPoints = 75` | `healthPoints = 75f` | Override scene không bị mất |
| `PlayerBalance.asset` | `hitPoints = 120` | `healthPoints = 120f` | Asset riêng được nâng và lưu |
| Save JSON V1 | `hp = 75`, `coins = 12` | `healthPoints = 75f`, `coins = 12`, version 2 | Không mất dữ liệu người chơi |

Các giá trị này là **dữ kiện minh họa** cho bài tập, không phải một bộ dữ liệu production đã được phát hành. Trong dự án thật, cần có sample đã lưu từ **phiên bản cũ thực sự** để kết luận migration thành công.

## 9. Kiểm thử thay đổi dữ liệu bằng ma trận hồi quy

### Kiểm thử kỹ thuật tối thiểu

| Mã | Đầu vào / hoàn cảnh | Thao tác | Kỳ vọng |
| --- | --- | --- | --- |
| DS-01 | Prefab cũ lưu `hitPoints = 75` | Chỉ đổi tên bằng `FormerlySerializedAs` | Inspector hiện `currentHealth = 75` |
| DS-02 | Prefab base 100, variant 60, scene 75 | Đổi tên và mở lại tất cả tầng | Mỗi giá trị vẫn ở đúng tầng |
| DS-03 | Asset sau giai đoạn A: `currentHealth = 75` | Gọi `UpgradeToV2()` | `healthPoints = 75f`, version 2 |
| DS-04 | Asset đã ở version 2 | Gọi lại `UpgradeToV2()` | Không thay đổi giá trị đã nâng |
| DS-05 | Save JSON V1 hợp lệ | `ReadAsCurrent` | V2: Linh, 75f, 12 xu, Normal |
| DS-06 | Save JSON V2 hợp lệ | Đọc rồi ghi lại | Dữ liệu logic giữ nguyên qua round-trip |
| DS-07 | Save có version **lớn hơn** version hỗ trợ | Thử đọc | Báo không hỗ trợ; không ghi đè file |
| DS-08 | Save version 0/không có header | Thử đọc | Không âm thầm coi là V1 nếu chưa có quy tắc |
| DS-09 | Save V1 `coins = -1` hoặc tên trống | Chuyển và validate | Báo dữ liệu không hợp lệ, giữ bản gốc |
| DS-10 | Dữ liệu scene/prefab có override lồng | Migrate rồi đóng/mở lại Editor | Không mất override hoặc reference |
| DS-11 | Player build trên thiết bị đích | Mở save cũ, vào scene, thoát/mở lại | Đọc được dữ liệu đã nâng, không crash |
| DS-12 | Tác vụ nâng bị ngắt trước khi hoàn tất ghi | Khởi động lại | File gốc/backup vẫn có thể phục hồi |
| DS-13 | Đổi kiểu với giá trị ở ranh giới | Test `0`, giá trị lớn, số thập phân ở schema mới | Không làm tròn/cắt xén ngoài quy tắc đã duyệt |
| DS-14 | Save tạo trên phiên bản 1, game cập nhật lên phiên bản 3 | Chạy chuỗi migration nếu có | Dữ liệu không cần người chơi từng chạy phiên bản 2 |

Đối với DS-14, khi sau này có schema v3, nên xây dựng đường chuyển rõ ràng `V1 → V2 → V3` hoặc cơ chế chuyển trực tiếp đã được chứng minh tương đương; không chỉ giữ hàm đọc bản ngay trước đó.

### Điều gì cần đo ngoài giá trị?

- **Độ toàn vẹn:** field không bị reset về default, prefab override vẫn chính xác, tham chiếu component/asset còn hợp lệ.
- **Khả năng hồi phục:** bản backup đọc được sau lỗi, không bị tự động thay bằng save trống.
- **Tính lặp lại:** migration chạy lần hai không nhân đôi xu, cấp thêm vật phẩm hay giảm máu thêm lần nữa.
- **Thời gian:** nếu xử lý nhiều file save hoặc asset lớn, đo thời gian đọc/parse/chuyển đổi/ghi.
- **Thiết bị:** các nền tảng có hệ thống file, quyền truy cập, dung lượng và cách tạm dừng khác nhau.
- **Phiên bản cũ:** file cũ thật được giữ làm test fixture, không chỉ JSON bạn tự viết ngay trên mã hiện tại.

## 10. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Đổi tên field xong Inspector về mặc định | Thiếu/sai `FormerlySerializedAs`; dữ liệu đã ghi lại bằng schema mới quá sớm | Khôi phục từ backup, thêm mapping trước khi mở/lưu lại, kiểm thử |
| Field đổi từ `int` sang `float` bị reset hoặc sai | Không có kế hoạch chuyển kiểu, tên field không còn khớp | Giữ field legacy và chuyển rõ ràng, xác minh nhiều giá trị |
| Prefab base đúng nhưng variant sai | Override ở variant/scene chưa migrate hoặc bị Apply nhầm | Kiểm tra Overrides ở từng tầng, giữ source/variant đúng phạm vi |
| Tên class mới làm mất dữ liệu managed reference | Thay namespace/assembly/type identity | Xem `MovedFrom`, dữ liệu `SerializeReference` và phiên bản Unity |
| Save v1 đọc thành v2 nhưng số xu = 0 | Field thiếu/đổi tên, parser trả default, mapping bỏ sót | Dùng DTO versioned và kiểm thử giá trị không mặc định |
| Game mới không đọc được save game tương lai | Save có version cao hơn code hỗ trợ | Không ghi đè; giữ file, thông báo cần nâng cấp |
| Mở save hỏng khiến người chơi mất tiến trình | Catch lỗi rồi luôn tạo save trống và ghi đè | Giữ backup, báo lỗi, có luồng phục hồi riêng |
| Nâng cấp lại cộng thêm vật phẩm | Migration không idempotent hoặc không đánh version | Ghi version sau khi chuyển xong, kiểm tra chạy lại |
| Mất liên kết script/asset sau di chuyển file | `.meta`/GUID hoặc tên/assembly thay đổi | Duy trì metadata trong version control, kiểm tra reference |
| Chạy được trong Editor nhưng lỗi trên IL2CPP | Serializer/plugin dựa vào reflection/dynamic code, stripping hoặc API không hỗ trợ | Test player, xem AOT/stripping và tài liệu package |
| Dữ liệu load từ cloud ghi đè tiến trình mới | Không xử lý revision/version/xung đột thiết bị | Quy định rõ nguồn ưu tiên và chiến lược hợp nhất |
| Migration Editor chạy trong callback làm lỗi khó tái hiện | Gọi Unity API từ `OnAfterDeserialize`/`OnValidate` không đúng ngữ cảnh | Chuyển sang công cụ Editor có hành động rõ ràng |

## 11. Tình huống thực hành: nâng cấu hình nhân vật và save cũ

**Bối cảnh:** game trước đây lưu `PlayerStats.hitPoints` kiểu `int` trong prefab/scene và lưu JSON save phiên bản 1 bằng khóa `hp`. Bạn cần đổi hệ thống thành `healthPoints` kiểu `float`, giữ nguyên máu đang có của người chơi và không làm mất prefab overrides.

**Dữ liệu cho bài:**

- Prefab `PlayerBase` có `hitPoints = 100`.
- Prefab variant `PlayerFast` có override `hitPoints = 60`.
- Một instance `PlayerFast` trong `Level01` có override `hitPoints = 75`.
- Save JSON cũ: `{"version":1,"playerName":"Linh","hp":75,"coins":12}`.
- Schema mới: `{"version":2,"playerName":"Linh","healthPoints":75.0,"coins":12,"difficulty":"Normal"}`.
- Trò chơi chưa yêu cầu quy tắc cân bằng làm thay đổi số máu cũ: **giá trị số phải được giữ nguyên** khi nâng cấp.

### Yêu cầu thực hiện

1. **Sao lưu:** tạo checkpoint của scene, base prefab, variant, script và mẫu JSON cũ trong hệ thống version control/backup của dự án.
2. **Đổi tên không đổi kiểu:** chỉnh `hitPoints` thành `currentHealth` kiểu `int`, gắn `[FormerlySerializedAs("hitPoints")]`; kiểm tra 100/60/75 ở từng tầng, rồi lưu dữ liệu đã kiểm tra.
3. **Chuyển kiểu:** dùng mẫu giữ `legacyCurrentHealth` ở mục 3, thêm `healthPoints` kiểu `float`, chạy migration tường minh và ghi lại prefab/scene theo đúng phạm vi sở hữu.
4. **Kiểm tra lặp:** chạy hàm nâng cấp trên đối tượng đã có `serializedVersion = 2`; bảo đảm `healthPoints` không bị đặt lại.
5. **Nâng save:** dùng `SaveMigration.ReadAsCurrent` để đọc JSON V1, ghi ra JSON V2 sau khi validate; so sánh đầy đủ field.
6. **Kiểm tra tham chiếu:** bảo đảm `MonoBehaviour`, prefab variant, scene và những component C# sử dụng field mới vẫn hoạt động.
7. **Hồi quy:** thử thêm một JSON có version không hỗ trợ hoặc số xu âm; xác nhận không ghi đè dữ liệu gốc.
8. **Player:** nếu có thiết bị đích, chạy bản build và thử tải save cũ, chuyển scene, lưu lại, rồi khởi động lại ứng dụng.

### Tự đối chiếu

**Câu 1. Vì sao thêm `FormerlySerializedAs` mà không đổi kiểu là bước đầu?**

Để giữ phép ánh xạ tên trong cùng kiểu dữ liệu trước khi giải quyết thay đổi biểu diễn. Nó làm giảm số biến thay đổi cùng lúc, giúp xác định lỗi thuộc rename hay type migration.

**Câu 2. Sau khi chỉ sửa prefab base, liệu variant và scene instance luôn đúng?**

Không. Variant/nested instance/scene instance có thể lưu override riêng. Phải xác minh `100`, `60` và `75` ở đúng các tầng trước và sau chuyển.

**Câu 3. Kết quả migration save V1 trong dữ kiện bài là gì?**

`version = 2`, `playerName = "Linh"`, `healthPoints = 75f`, `coins = 12`, `difficulty = "Normal"`. Giá trị máu và xu không bị thay đổi.

**Câu 4. Nếu save có version 3 nhưng game chỉ biết v1 và v2, có nên tạo save mới và ghi đè?**

Không. Phải giữ bản gốc và báo chưa hỗ trợ/đề nghị nâng ứng dụng hoặc sử dụng chính sách tương thích đã thiết kế.

**Câu 5. Nếu migration chạy hai lần, có nên chuyển và cộng xu hai lần?**

Không. Migration phải dựa trên version và hoạt động an toàn khi được thử lại; các quy tắc làm thay đổi tổng xu hoặc vật phẩm chỉ được áp dụng đúng một lần nếu có trong schema.

**Câu 6. Tại sao runtime `Awake` nâng được một đối tượng nhưng không chứng minh prefab asset đã được cập nhật?**

Vì thay đổi trên instance trong Play Mode không tự ghi lại nội dung prefab/scene asset đã được serialize trong Project. Cần quy trình Editor migration, save và readback riêng.

**Câu 7. Vì sao không thể dùng `FormerlySerializedAs` để sửa mọi save file?**

Vì ứng dụng có thể dùng JSON/PlayerPrefs/backend với schema và parser riêng, không phải mọi hệ lưu đều được Unity field serializer điều khiển. Save game versioned cần mapping rõ ràng và kiểm thử riêng.

## 12. Quy tắc ghi nhớ khi thay đổi dữ liệu của dự án Unity

Mỗi khi muốn thay đổi một field đã có dữ liệu, hãy tự hỏi:

1. **Dữ liệu sống ở đâu?** Trong prefab, scene, ScriptableObject, save game, tài nguyên nhập từ ngoài hay backend?
2. **Tôi chỉ đổi tên hay đang đổi cả kiểu/ý nghĩa?** Rename giữ nguyên kiểu thường dùng `FormerlySerializedAs`; thay kiểu cần mã chuyển đổi.
3. **Có bao nhiêu phiên bản cũ phải hỗ trợ?** Người chơi có thể nhảy nhiều phiên bản khi nâng cấp.
4. **Có override hoặc tham chiếu nào bị ảnh hưởng?** Kiểm tra base/variant/nested/scene, `.meta` và các kiểu serialize đặc biệt.
5. **Migration có chạy lại an toàn không?** Luôn version, validate, backup và kiểm tra readback.
6. **Nếu xảy ra lỗi thì sao?** Không ghi đè save không hiểu được; giữ cách phục hồi.
7. **Đã xác minh trên player chưa?** Editor không thay thế việc kiểm thử file, bộ nhớ, runtime và thiết bị đích.

**Đổi tên field là vấn đề ánh xạ; đổi kiểu là vấn đề chuyển đổi dữ liệu; giữ được tiến trình người chơi là vấn đề quản lý phiên bản và phục hồi.** Khi tách rõ ba công việc này, dự án GAME_UNITY có thể tiến hóa script, prefab, gameplay và nội dung mà vẫn giữ được cấu hình đã thiết lập và dữ liệu cũ trong quá trình phát hành.
