# Lựa chọn PlayerPrefs, tệp cục bộ hoặc dịch vụ lưu trữ phù hợp

Một trò chơi Unity có thể cần ghi nhớ **âm lượng nhạc**, **màn chơi đang mở khóa**, **checkpoint của nhân vật**, **vật phẩm trong túi** và **tiến trình gắn với tài khoản để chơi trên nhiều thiết bị**. Những loại dữ liệu này không có cùng kích thước, độ nhạy cảm hay yêu cầu khôi phục. Lưu tất cả vào `PlayerPrefs` rất nhanh lúc làm prototype nhưng sẽ khó duy trì khi savegame có nhiều cấu trúc; ngược lại, dựng một hệ thống cloud phức tạp chỉ để ghi âm lượng cũng không cần thiết.

Bài thuộc chương **Lưu tiến trình** của module **GAME_UNITY**. Trong quá trình tổ chức scene/prefab, lập trình gameplay với C# và `MonoBehaviour`, rồi phát hành game trên thiết bị đích, bạn cần chọn **nguồn lưu trữ phù hợp với loại dữ liệu và trải nghiệm người chơi**. Bài so sánh ba lựa chọn chính: **`PlayerPrefs`**, **tệp cục bộ trong `Application.persistentDataPath`**, và **dịch vụ lưu trữ gắn tài khoản/cloud**; đồng thời giới thiệu trường hợp kết hợp local + cloud.

Sau bài học, bạn có thể:

- Chọn cơ chế lưu dựa trên **dung lượng, cấu trúc, offline, nhiều thiết bị, quyền truy cập và khả năng khôi phục**.
- Giải thích giới hạn của `PlayerPrefs` và sử dụng nó đúng cho cài đặt nhỏ.
- Tạo bản lưu JSON có **schema version, validation, tệp tạm và bản dự phòng** bằng C#.
- Phân biệt **lưu trạng thái gameplay** với **lưu tham chiếu scene, prefab hoặc GameObject**.
- Xác định lúc nên save và cách xử lý dữ liệu hỏng, mất điện, thiếu dung lượng hoặc phiên bản cũ.
- Nhận diện rủi ro khi đồng bộ cloud: offline, nhiều thiết bị, xung đột phiên bản và bảo mật.
- Kiểm thử đường lưu/tải trên Editor và Player của nền tảng thực tế.

## 1. Câu hỏi cần trả lời trước khi chọn nơi lưu

Đừng bắt đầu bằng API. Hãy viết **hợp đồng của dữ liệu**:

| Câu hỏi | Ví dụ câu trả lời | Hệ quả thiết kế |
| --- | --- | --- |
| Lưu cái gì? | Âm lượng, keybind, checkpoint, quest, inventory. | Chọn cấu trúc và quyền sở hữu dữ liệu. |
| Dữ liệu nhiều hay ít? | Một số `float` hoặc một đồ thị quest lớn. | `PlayerPrefs` hay JSON/database. |
| Mất mạng có chơi được không? | Platformer offline cần load checkpoint. | Phải có bản lưu local hoạt động độc lập. |
| Chơi trên nhiều thiết bị không? | Tiến trình theo tài khoản. | Cần dịch vụ đồng bộ và xử lý conflict. |
| Dữ liệu có nhạy cảm không? | Token đăng nhập, thông tin thanh toán. | Không lưu bừa dưới dạng PlayerPrefs/JSON thuần. |
| Nếu mất một lần ghi thì sao? | Mất 30 giây gameplay hay mất 10 giờ tiến trình? | Xác định điểm checkpoint, backup và tính an toàn. |
| Có nhiều phiên bản savegame không? | Build mới thêm loại vật phẩm. | Cần versioning và migration. |
| Ai có quyền quyết định? | Tiền premium/server-authoritative. | Không tin dữ liệu client như nguồn sự thật duy nhất. |

Ví dụ, **âm lượng SFX = 0,7** là một giá trị nhỏ và có thể khởi tạo lại nếu lỗi. **Quest tiến độ 12 nhiệm vụ** đòi hỏi cấu trúc có version; **tiền mua bằng giao dịch trực tuyến** cần hệ thống server xác minh, không thể chỉ dựa vào file JSON do người chơi kiểm soát.

## 2. So sánh ba lựa chọn chính

| Tiêu chí | `PlayerPrefs` | Tệp cục bộ JSON/binary | Dịch vụ cloud/backend |
| --- | --- | --- | --- |
| Loại dữ liệu | Cặp key–value `int`, `float`, `string`. | Cấu trúc có schema, nhiều trường và save slot. | Dữ liệu gắn tài khoản, có đồng bộ/truy cập từ xa. |
| Điểm mạnh | API đơn giản, không cần thiết kế file format. | Chủ động cấu trúc, validation, backup, migration. | Khôi phục sau đổi máy/cài lại, có thể đồng bộ đa thiết bị. |
| Điểm yếu | Không phù hợp savegame phức tạp, thiếu transaction và kiểm soát backup. | Tự quản lý corruption, quyền file, migration và giới hạn nền tảng. | Cần mạng/xác thực/chính sách đồng bộ, chi phí và vận hành. |
| Chơi offline | Có, nếu nền tảng giữ được dữ liệu. | Có, nếu nền tảng cho lưu cục bộ. | Không mặc định; cần cache/queue offline nếu game hỗ trợ. |
| Bảo mật | **Không an toàn cho bí mật/anti-cheat**. | File trên máy người dùng có thể bị sửa; mã hóa client không đủ chống gian lận. | Có thể có kiểm soát truy cập và validation phía server. |
| Nhiều thiết bị | Không tự đồng bộ. | Không tự đồng bộ. | Có thể đồng bộ khi thiết kế đúng. |
| Ví dụ nên dùng | Music/SFX volume, tùy chọn hiển thị nhỏ. | Checkpoint, progress offline, inventory, cấu hình save slot. | Save theo tài khoản, đổi thiết bị, tiến trình online đã xác thực. |

**Không có một lựa chọn luôn tốt nhất.** Nhiều game dùng đồng thời: `PlayerPrefs` cho cài đặt thiết bị, **file JSON** cho tiến trình offline, và cloud để **đồng bộ snapshot đã xác minh**. Một game chỉ có một màn chơi có thể chưa cần bất kỳ backend nào.

### Sơ đồ chọn phương án

```mermaid
flowchart TD
    A["Dữ liệu cần lưu"] --> B{"Chỉ là cài đặt nhỏ, key-value?"}
    B -->|Có| P["PlayerPrefs"]
    B -->|Không| C{"Cần khôi phục / đồng bộ qua tài khoản?"}
    C -->|Không| L["Tệp cục bộ có schema + backup"]
    C -->|Có| D{"Game phải chơi offline?"}
    D -->|Có| H["Local source/cache + Cloud sync + conflict policy"]
    D -->|Không| S["Backend/cloud có authentication + validation"]
    P --> X["Kiểm thử trên Player"]
    L --> X
    H --> X
    S --> X
```

Sơ đồ là **điểm xuất phát**, không thay cho yêu cầu sản phẩm: nếu có dữ liệu nhạy cảm hoặc kinh tế game cạnh tranh, ưu tiên **server authority** ngay cả khi giá trị nhỏ.

## 3. PlayerPrefs: thích hợp với dữ liệu cài đặt đơn giản

`PlayerPrefs` cung cấp các API cơ bản:

| API | Mục đích | Ví dụ |
| --- | --- | --- |
| `PlayerPrefs.SetInt(key, value)` | Ghi một số nguyên. | Có bật phụ đề hay không: 0/1. |
| `PlayerPrefs.SetFloat(key, value)` | Ghi một số thực. | Âm lượng nhạc từ 0 đến 1. |
| `PlayerPrefs.SetString(key, value)` | Ghi chuỗi. | Mã ngôn ngữ `vi`, `en`. |
| `GetInt/GetFloat/GetString` | Đọc key, hỗ trợ default khi chưa có. | Trả volume mặc định 0,75. |
| `PlayerPrefs.HasKey(key)` | Kiểm tra key có tồn tại. | Phân biệt chưa chọn cài đặt với đã lưu. |
| `PlayerPrefs.DeleteKey(key)` | Xóa một key. | Reset duy nhất tùy chọn cần thiết. |
| `PlayerPrefs.Save()` | Yêu cầu ghi các thay đổi xuống lưu trữ của nền tảng. | Sau khi người chơi xác nhận Settings. |

Nơi Unity lưu PlayerPrefs **khác nhau theo nền tảng** (registry/preference store/browser storage hoặc cơ chế tương ứng). Không hard-code đường dẫn hay giả định có thể mở nó như một file JSON; khi đổi OS, browser private mode hoặc uninstall, dữ liệu có thể không còn. `PlayerPrefs` **không được mã hóa để bảo mật thông tin bí mật**, và người dùng có thể chỉnh sửa bằng công cụ ngoài.

### Mã C#: lưu âm lượng nhạc

Tạo file **`MusicVolumePrefs.cs`**:

```csharp
using UnityEngine;

public static class MusicVolumePrefs
{
    // Key rõ nghĩa, có phiên bản để tránh đụng tên cũ.
    private const string VolumeKey = "settings.musicVolume.v1";
    private const float DefaultVolume = 0.75f;

    public static float Load()
    {
        return Mathf.Clamp01(
            PlayerPrefs.GetFloat(VolumeKey, DefaultVolume));
    }

    // Gọi khi người chơi xác nhận lựa chọn, không gọi mỗi frame.
    public static void Commit(float volume)
    {
        PlayerPrefs.SetFloat(VolumeKey, Mathf.Clamp01(volume));
        PlayerPrefs.Save();
    }

    public static void Reset()
    {
        PlayerPrefs.DeleteKey(VolumeKey);
        PlayerPrefs.Save();
    }
}
```

**Cách sử dụng trong menu:** ở `OnEnable` của menu Settings, đọc `MusicVolumePrefs.Load()` để đặt giá trị ban đầu cho Slider mà không kích hoạt callback không cần thiết. Khi người chơi **nhả Slider hoặc bấm Apply**, gọi `Commit(slider.value)`. Mỗi lần gọi `Save()` có thể gây I/O và không nên chạy **liên tục trong `Update()`**. Việc hiển thị âm lượng lên AudioMixer (dB) là trách nhiệm của hệ audio, không phải của PlayerPrefs.

**Không dùng `PlayerPrefs.DeleteAll()` để sửa một giá trị:** nó xóa mọi key của ứng dụng trong kho dữ liệu PlayerPrefs hiện tại, bao gồm tùy chọn khác. Khi cần “Reset Settings”, xóa đúng các key có tên rõ ràng.

### Những gì không nên để trong PlayerPrefs

- Inventory hàng trăm item, cây nhiệm vụ và quan hệ giữa object.
- Dữ liệu phiên bản phức tạp cần rollback/backup.
- Mật khẩu, token nhạy cảm, key giải mã hoặc dữ liệu thanh toán.
- Giá trị quan trọng chống gian lận như tiền premium/tài sản online.

Một score nhỏ cho game offline vẫn **có thể** được lưu dạng `int` nếu rủi ro mất/sửa chấp nhận được; hạn chế không phải “PlayerPrefs tuyệt đối cấm tiến trình”, mà là **khó kiểm soát tính đúng đắn khi save lớn và lâu dài**.

## 4. Tệp cục bộ: chọn persistentDataPath thay vì đường dẫn tùy ý

Khi cần savegame có cấu trúc, đường dẫn thường dùng là **`Application.persistentDataPath`**. Unity trả về thư mục dữ liệu bền vững dành cho ứng dụng trong điều kiện nền tảng hỗ trợ, nhưng **địa chỉ thực tế và khả năng giữ dữ liệu sau uninstall/xóa data khác nhau** theo OS.

| Đường dẫn | Khi phù hợp | Không nên dùng để |
| --- | --- | --- |
| **`Application.persistentDataPath`** | Savegame, cài đặt file, cache cần giữ giữa các lần mở game. | Cam kết tồn tại vĩnh viễn sau uninstall, xóa ứng dụng hoặc mọi chế độ browser. |
| **`Application.dataPath`** | Truy cập dữ liệu đóng trong bản build theo quy tắc từng nền tảng. | Ghi savegame runtime lên Android/iOS/Player một cách tùy tiện. |
| **`Application.streamingAssetsPath`** | Đưa file nguồn/đọc dữ liệu được đóng gói không qua cùng pipeline asset thông thường. | Ghi trực tiếp tiến trình người chơi: có thể read-only hoặc nằm trong archive/URL. |
| **`Application.temporaryCachePath`** | Cache có thể tái tạo/xóa mà không mất tiến trình. | Save bắt buộc phải sống lâu. |

**Các nền tảng đặc biệt:** WebGL lưu dữ liệu thông qua hệ file ảo/lưu trữ browser và cơ chế đồng bộ theo Unity/browser; quota và chế độ duyệt riêng có thể ảnh hưởng độ bền. Console/mobile sandbox cũng có chính sách riêng. Không lấy một đường dẫn Windows rồi mặc định có thể ghi giống hệt trên WebGL, Android hay console. Với yêu cầu nghiêm ngặt, hãy kiểm tra tài liệu/SDK của nền tảng và chạy thử **Player thật**.

### JSON hay định dạng nhị phân/database?

| Cách lưu | Lợi ích | Đánh đổi |
| --- | --- | --- |
| **JSON + `JsonUtility`** | Dễ xem trong giai đoạn học/debug, nhẹ cho DTO đơn giản. | Hạn chế kiểu dữ liệu, phải thiết kế schema và validate. |
| **JSON serializer khác** | Hỗ trợ dữ liệu phức tạp hơn khi package phù hợp. | Cần quản lý dependency, AOT/IL2CPP/linker trên thiết bị đích. |
| **Binary tự thiết kế** | Kích thước/đọc ghi có thể tối ưu theo format. | Khó debug, dễ lỗi version; không được mặc định an toàn hơn JSON. |
| **Database (ví dụ SQLite nếu tích hợp đúng)** | Truy vấn nhiều bản ghi, transaction, quan hệ và lịch sử. | Tăng độ phức tạp package/platform/migration; không cần cho một checkpoint nhỏ. |

Trong bài thực hành, chọn **JSON DTO đơn giản** để tập trung vào quản lý trạng thái và lỗi lưu. Nếu game có hàng chục nghìn item, lịch sử giao dịch hoặc cần query phức tạp, database có thể phù hợp hơn.

## 5. Lưu dữ liệu gameplay, không lưu trực tiếp GameObject

Một **save snapshot** nên gồm dữ liệu **thuần và định danh ổn định**:

```text
Session runtime
 ├── Scene đang chạy: Level01
 ├── Player GameObject → Transform (x, y)
 ├── Checkpoint hệ thống: số 3
 ├── Inventory hệ thống: 120 xu
 └── Quest hệ thống: tiến độ ...
               |
         chụp snapshot
               v
Save DTO (schemaVersion, levelId, checkpointIndex, coins, x, y)
               |
         serialize và validate
               v
File JSON ở persistentDataPath
```

**Không serialize trực tiếp** một `GameObject`, `Transform`, `MonoBehaviour` hoặc asset `AudioClip` vào JSON rồi mong Unity tái tạo đúng đối tượng và scene. Đó là object runtime hoặc reference vào Unity asset, không phải savegame bền vững theo thời gian.

Thay vào đó:

- **Level:** lưu ID bền, ví dụ `level-01`, rồi map ID sang scene phù hợp trong GameFlow.
- **Checkpoint:** lưu chỉ số/ID ổn định trong hệ checkpoint, không lưu thứ tự ngẫu nhiên của object trong Hierarchy.
- **Vị trí:** lưu số `x/y` hoặc `x/y/z`, nhưng khi load cần kiểm tra level, collider, vùng spawn hợp lệ.
- **Inventory:** lưu item ID và số lượng, không lưu trực tiếp `ScriptableObject` instance. Dữ liệu catalog map ID → asset khi load.
- **Quest:** lưu quest ID/step/flags hoặc sự kiện được xác nhận, có schema rõ ràng.

**Nguồn sự thật gameplay** phải tạo snapshot nhất quán ở một thời điểm an toàn (checkpoint, menu save, chuyển level). UI/audio/VFX không được làm nguồn xác định giá trị HP, tiền, nhiệm vụ chỉ vì chúng đang hiển thị giá trị đó.

## 6. Mã C#: save JSON có phiên bản và validation

Ví dụ sau dùng **một save slot** cho game 2D offline. Nó minh họa dữ liệu level, checkpoint, xu và vị trí nhân vật. Mọi C# code này có thể đặt ở hai file thường của dự án: `ProgressSave.cs` và `ProgressFileStore.cs`. Không dùng các API editor-only, không cần cài package bên ngoài.

### Mô hình dữ liệu

```csharp
using System;

[Serializable]
public sealed class ProgressSave
{
    public int schemaVersion = 1;
    public string levelId = "level-01";
    public int checkpointIndex;
    public int coins;
    public float playerX;
    public float playerY;
}
```

**Giải thích:** `JsonUtility` làm việc với các **field được Unity serialization hỗ trợ** (như public field của class `[Serializable]`). Nó không tự serialize mọi C# property, interface, dictionary hoặc tham chiếu Unity runtime theo cách một savegame có thể khôi phục ổn định. Nếu dữ liệu phức tạp, hãy chuyển thành **DTO** có danh sách/kiểu hỗ trợ hoặc chọn serializer phù hợp và kiểm thử trên IL2CPP.

### Bộ lưu/đọc hai bản file

Tạo file **`ProgressFileStore.cs`**:

```csharp
using System;
using System.IO;
using System.Text;
using UnityEngine;

public sealed class ProgressFileStore
{
    public enum LoadStatus
    {
        Loaded, RecoveredBackup, Missing, Invalid
    }

    private const int CurrentSchema = 1;

    private readonly string directory;
    private readonly string primary;
    private readonly string backup;
    private readonly string temporary;

    public ProgressFileStore()
    {
        directory = Path.Combine(
            Application.persistentDataPath, "Saves");
        primary = Path.Combine(directory, "slot0.json");
        backup = Path.Combine(directory, "slot0.bak.json");
        temporary = Path.Combine(directory, "slot0.tmp.json");
    }

    public bool Save(ProgressSave snapshot)
    {
        if (!IsValid(snapshot))
        {
            Debug.LogWarning(
                "[SAVE_REJECTED] Snapshot không hợp lệ.");
            return false;
        }

        try
        {
            Directory.CreateDirectory(directory);

            // Ghi thử sang file riêng; không đè file chính.
            string json = JsonUtility.ToJson(snapshot, true);
            File.WriteAllText(temporary, json, Encoding.UTF8);

            // Xác minh nội dung vừa ghi trước khi đổi bản chính.
            if (!TryRead(temporary, out ProgressSave ignored))
            {
                Debug.LogError("[SAVE_TEMP_INVALID]");
                return false;
            }

            // Luân chuyển: phiên cũ giữ ở .bak cho đến
            // khi file mới đã được đưa vào vị trí chính.
            if (File.Exists(backup))
                File.Delete(backup);
            if (File.Exists(primary))
                File.Move(primary, backup);

            File.Move(temporary, primary);
            return true;
        }
        catch (Exception error)
        {
            // Không log nội dung save hay dữ liệu nhạy cảm.
            Debug.LogError(
                "[SAVE_IO_FAILED] " + error.GetType().Name);
            return false;
        }
        finally
        {
            // Nếu luồng ghi lỗi, vẫn giữ primary/backup để cứu.
            try
            {
                if (File.Exists(temporary))
                    File.Delete(temporary);
            }
            catch (IOException)
            {
                // Dọn file tạm sẽ được thử lại ở lượt sau.
            }
        }
    }

    public LoadStatus Load(out ProgressSave result)
    {
        if (TryRead(primary, out result))
            return LoadStatus.Loaded;

        if (TryRead(backup, out result))
            return LoadStatus.RecoveredBackup;

        result = null;
        if (!File.Exists(primary) && !File.Exists(backup))
            return LoadStatus.Missing;

        return LoadStatus.Invalid;
    }

    private static bool TryRead(
        string path, out ProgressSave result)
    {
        result = null;
        if (!File.Exists(path))
            return false;

        try
        {
            string json = File.ReadAllText(path, Encoding.UTF8);
            ProgressSave candidate =
                JsonUtility.FromJson<ProgressSave>(json);

            if (!IsValid(candidate))
                return false;

            result = candidate;
            return true;
        }
        catch (Exception error)
        {
            Debug.LogWarning(
                "[SAVE_READ_FAILED] " + error.GetType().Name);
            return false;
        }
    }

    private static bool IsValid(ProgressSave value)
    {
        return value != null
            && value.schemaVersion == CurrentSchema
            && !string.IsNullOrWhiteSpace(value.levelId)
            && value.levelId.Length <= 64
            && value.checkpointIndex >= 0
            && value.checkpointIndex <= 100000
            && value.coins >= 0
            && value.coins <= 1000000000
            && !float.IsNaN(value.playerX)
            && !float.IsNaN(value.playerY)
            && !float.IsInfinity(value.playerX)
            && !float.IsInfinity(value.playerY);
    }
}
```

**Cách hiểu kết quả Load:**

| Trạng thái | Ý nghĩa | Hành động của game |
| --- | --- | --- |
| `Loaded` | File chính đọc được và dữ liệu vượt qua validation. | Kiểm tra level/checkpoint tồn tại rồi khôi phục. |
| `RecoveredBackup` | File chính thiếu/hỏng, bản dự phòng còn hợp lệ. | Thông báo nhẹ hoặc log; đề xuất xác nhận tiến trình trước khi ghi đè. |
| `Missing` | Chưa có save chính lẫn backup. | Tạo phiên New Game theo lựa chọn người chơi. |
| `Invalid` | Có file nhưng không đọc được hoặc schema chưa hỗ trợ. | Không âm thầm tạo save mới và ghi đè; báo lỗi/đường recovery. |

**Giới hạn quan trọng của ví dụ:** luân chuyển `tmp → primary` với `backup` là **best-effort**, không phải bảo đảm transaction/atomic tuyệt đối trên mọi hệ thống file. Vẫn có cửa sổ lỗi nếu ứng dụng mất điện đúng lúc đổi file, hệ điều hành chưa đồng bộ ghi xuống đĩa, hết dung lượng hoặc chương trình bị giết. Các nền tảng có API lưu an toàn/transaction riêng có thể yêu cầu cách khác. Với dữ liệu rất quan trọng, cần dùng **cơ chế commit an toàn được nền tảng hỗ trợ**, nhiều slot/backup, checksum và kiểm thử gián đoạn thực tế.

**Không ghi dữ liệu tùy tiện vào file:** `IsValid` chỉ là validation tối thiểu. Khi khôi phục, còn phải kiểm tra `levelId` nằm trong danh sách level hợp lệ, checkpoint thuộc level đó, vị trí spawn an toàn, inventory IDs tồn tại và tiền không vượt luật game. Dữ liệu từ file do người dùng kiểm soát **không tự trở thành dữ liệu đáng tin** chỉ vì JSON parse thành công.

## 7. Chụp snapshot và khôi phục đúng vòng đời scene

Các thao tác nên có **thứ tự rõ ràng**:

```mermaid
flowchart TD
    S["Gameplay đạt checkpoint"] --> A["Chụp snapshot từ hệ gameplay"]
    A --> V["Validate dữ liệu"]
    V --> F["Ghi file tạm / đọc lại"]
    F --> C["Đổi bản chính, giữ bản dự phòng"]
    L["Người chơi chọn Continue"] --> R["Load + validate + migrate nếu cần"]
    R --> SC["Nạp đúng scene/level"]
    SC --> SP["Spawn player + tạo hệ gameplay"]
    SP --> AP["Áp dụng checkpoint, tiền, vị trí"]
    AP --> UI["UI/Audio/VFX đồng bộ theo state mới"]
```

Tuyệt đối tránh mô hình **“lưu Transform rồi vào game lập tức gán Transform trước khi scene và player đã sẵn sàng”**. Khi `SceneManager.LoadSceneAsync` chưa hoàn tất, prefab player có thể chưa tồn tại; khi spawn xong, `Awake` hoặc `Start` của các component có thể đặt lại trạng thái.

Một đoạn gọi API lưu trong hệ checkpoint:

```csharp
using UnityEngine;

public sealed class CheckpointSaveController : MonoBehaviour
{
    [SerializeField] private Transform player;
    [SerializeField] private string stableLevelId = "level-01";

    private ProgressFileStore store;

    private void Awake()
    {
        // persistentDataPath chỉ được truy cập khi Unity đã khởi tạo.
        store = new ProgressFileStore();
    }

    // Hệ checkpoint/gameplay gọi khi trạng thái đã ổn định.
    public void CommitCheckpoint(int index, int currentCoins)
    {
        if (player == null)
            return;

        Vector3 position = player.position;
        ProgressSave snapshot = new ProgressSave
        {
            schemaVersion = 1,
            levelId = stableLevelId,
            checkpointIndex = index,
            coins = currentCoins,
            playerX = position.x,
            playerY = position.y
        };

        if (!store.Save(snapshot))
            Debug.LogWarning("[CHECKPOINT_NOT_SAVED]", this);
    }

    public void ReportExistingSave()
    {
        ProgressFileStore.LoadStatus status =
            store.Load(out ProgressSave snapshot);

        Debug.Log("[SAVE_LOAD_STATUS] " + status, this);
        if (snapshot != null)
        {
            Debug.Log(
                "[SAVE_LEVEL] " + snapshot.levelId +
                ", checkpoint=" + snapshot.checkpointIndex,
                this);
        }

        // Không gán player.position ngay tại đây.
        // GameFlow sẽ load level trước, rồi mới áp snapshot.
    }
}
```

**Hướng dẫn tích hợp:** gắn controller lên một GameObject trong scene và gán Player Transform. Khi hệ Checkpoint xác nhận người chơi đạt checkpoint, gọi `CommitCheckpoint(checkpointId, coinCountFromGameplay)`. Hàm `ReportExistingSave` chỉ **xem kết quả**, không tự nạp scene hoặc thay gameplay state. Việc khôi phục thực phải được một **GameFlow/SessionManager** điều phối theo thứ tự bên trên.

Không tin dữ liệu `currentCoins` được truyền từ HUD: hãy lấy từ **Inventory/CurrencySystem**. Nếu trò chơi có vật lý, sau khi áp vị trí mới cần bảo đảm Rigidbody2D/3D, CharacterController hoặc NavMeshAgent được đặt/reset theo API thích hợp để tránh nhảy vị trí không mong muốn. Một checkpoint lỗi có thể khôi phục về spawn hợp lệ thay vì đẩy người chơi vào tường.

## 8. Khi nào nên ghi: checkpoint, autosave và vòng đời ứng dụng

Lưu tiến trình là một quyết định UX. Một game platformer có thể save khi chạm checkpoint; game chiến thuật có thể save cuối lượt; game RPG có thể autosave ở vùng an toàn và cho manual save.

| Sự kiện | Có nên save? | Lý do |
| --- | --- | --- |
| Người chơi đạt checkpoint | Thường có. | Tiến trình đã được xác nhận, dễ khôi phục. |
| Hoàn thành nhiệm vụ / nhận vật phẩm quan trọng | Có thể có. | Tránh mất tiến trình quan trọng. |
| Từng frame trong `Update` | **Không.** | Tốn I/O, có thể làm tăng spike và mòn/áp lực bộ nhớ ghi. |
| Người chơi đổi âm lượng liên tục trong khi kéo Slider | Cập nhật trạng thái hiển thị, nhưng chỉ `Save()` khi xác nhận hoặc debounce. | Tránh ghi liên tục. |
| Chuyển scene | Có, nếu dữ liệu đang ở trạng thái nhất quán. | Snapshot trước khi hủy scene/đối tượng. |
| `OnApplicationPause(true)` | Có thể là cơ hội ghi nhanh dữ liệu nhỏ đã chuẩn bị. | Mobile có thể suspend/kill, thời gian thực thi có giới hạn. |
| `OnApplicationQuit()` | Chỉ dùng như đường bổ sung. | Không bảo đảm được gọi khi crash, mất điện hoặc bị hệ điều hành kill. |

**Không phụ thuộc `OnApplicationQuit` là cơ chế lưu duy nhất.** Nên save ở checkpoint/sự kiện được xác nhận và có **dirty flag** nếu dữ liệu vừa thay đổi. Với save lớn, chuẩn bị snapshot ở main thread rồi serialize/ghi ở tầng riêng có kiểm soát, tránh truy cập Unity API/`Transform` từ background thread. Khi ghi bất đồng bộ, phải quản lý thứ tự request, lỗi và ứng dụng đóng giữa chừng.

### Tránh trạng thái một nửa

Nếu vừa thưởng item, trừ tiền và hoàn thành quest, đừng save giữa bước trừ tiền và bước thêm item. Hãy:

1. Hoàn tất một **transaction gameplay về mặt logic**.
2. Chụp snapshot từ trạng thái nhất quán.
3. Validate và lưu theo một phiên bản/sequence rõ.
4. Chỉ hiển thị “Đã lưu” sau khi cơ chế ghi **báo thành công** phù hợp (và nếu cần, cloud đã xác nhận).

Với hệ kinh tế online, transaction thật phải do server quản lý. Một file local hoặc thông báo “Saved” ở client không thể tự xác nhận giao dịch trên backend.

## 9. Versioning và migration: save của bản cũ phải được xử lý

Khi game được cập nhật, bản save cũ có thể thiếu trường mới, đổi ID item hoặc cấu trúc quest. Nên lưu rõ **`schemaVersion`** trong dữ liệu, tách nó khỏi **app version** hoặc **content version**.

| Phiên bản | Dữ liệu có thể có | Khi load phiên bản mới |
| --- | --- | --- |
| v1 | level, checkpoint, coins, position. | Load trực tiếp bằng schema v1. |
| v2 | Thêm player HP và inventory IDs. | Cần quy tắc mặc định/migrate từ v1 sang v2. |
| v3 | Đổi tên level ID hoặc item catalog. | Map ID cũ sang ID mới; kiểm tra nội dung có còn tồn tại. |

**Ví dụ quy tắc migration** (mô tả, chưa phải code thực thi):

```text
Input: Save v1 {levelId="level-01", coins=120}
            ↓
MigrateV1ToV2
            ↓
Save v2 {levelId="level-01", coins=120, hp=100, inventory=[]}
            ↓
ValidateV2
            ↓
Chỉ lúc thành công mới ghi lại theo schema v2.
```

Trong code ví dụ mục 6, `IsValid` **chỉ chấp nhận schemaVersion = 1**. Điều đó là chủ đích cho bài thực hành một phiên bản: file phiên bản chưa hỗ trợ trả `Invalid`, **không được ghi đè bằng save mặc định**. Khi phát hành v2, trước tiên phải tạo một luồng nhận diện/migrate v1 (có backup và test) rồi mới đổi `CurrentSchema`.

**Không coi JSON parse thành công là migration thành công.** Các ID level, item, checkpoint và giới hạn gameplay cần được kiểm tra sau chuyển đổi. Cần giữ file cũ hoặc backup để người chơi có cơ hội khôi phục khi bản cập nhật gặp lỗi.

## 10. Dịch vụ lưu trữ cloud/backend: lợi ích và trách nhiệm

Khi người chơi có tài khoản và muốn tiếp tục trên điện thoại, máy tính hoặc sau khi cài lại, dịch vụ lưu trữ từ xa (dịch vụ sẵn có phù hợp nền tảng hoặc backend riêng) có thể lưu **snapshot tiến trình** gắn với **user ID đã xác thực**.

```mermaid
flowchart LR
    P["Player / gameplay"] --> L["Local snapshot"]
    L --> Q["Sync queue (offline-aware)"]
    Q --> N["Authenticated request"]
    N --> B["Cloud Save / Backend"]
    B --> V["Version / validation / conflict check"]
    V --> N
    N --> L
```

**Cloud không phải một lệnh gọi “SetString rồi xong”**: cần định nghĩa rõ identity, quyền truy cập, versioning, retries, xung đột, bảo mật và hành vi offline.

| Vấn đề | Câu hỏi phải quyết định |
| --- | --- |
| **Xác thực** | Ai sở hữu slot save? Tài khoản nào được đọc/ghi? |
| **Mất mạng** | Game có tiếp tục chơi local và gửi sau được không? |
| **Xung đột nhiều thiết bị** | Nếu cả A và B cùng sửa save trước khi đồng bộ, chọn bản nào? |
| **Giới hạn dung lượng/tần suất** | Backend có quota, rate limit, giới hạn payload/requests không? |
| **Tính nhất quán** | Server nhận revision/ETag hoặc kiểm soát version thế nào? |
| **Migration** | Client mới/cũ có đọc được schema của nhau không? |
| **Bảo mật** | Có kiểm tra quyền, validation dữ liệu và chống gian lận không? |
| **Quyền riêng tư** | Cần lưu gì, giữ bao lâu, cho người chơi xóa/xuất dữ liệu ra sao? |

**Tên API, quota và hành vi của một dịch vụ cụ thể có thể thay đổi theo package hoặc thời điểm phát hành.** Vì vậy bài này không giả định một endpoint hay lớp SDK cloud cố định. Khi tích hợp dịch vụ thật, đọc tài liệu đúng phiên bản package/SDK và kiểm tra **Player trên nền tảng thực**.

### Dữ liệu cloud không tự chống gian lận

Một server chỉ **cất giữ JSON do client gửi** vẫn có thể lưu số xu đã bị sửa trên máy người chơi. Với game multiplayer cạnh tranh hoặc tiền premium:

- Server phải xác nhận giao dịch/hành vi và giới hạn hợp lệ.
- Không gửi bí mật dịch vụ/backend key trong Player.
- Giao tiếp qua kênh bảo mật phù hợp và kiểm tra quyền theo user/slot.
- Log server chỉ giữ thông tin cần thiết, không ghi mật khẩu/token hoặc dữ liệu nhạy cảm không cần.

**Mã hóa** dữ liệu local có thể bảo vệ một phần nội dung ở trạng thái nghỉ theo mô hình đe dọa phù hợp, nhưng khóa giải mã nằm trong client dễ bị trích xuất; mã hóa **không thay thế** quyền sở hữu và validation phía server.

## 11. Hybrid local + cloud: xử lý offline và xung đột

Một chiến lược thực dụng cho game chơi offline nhưng đồng bộ nhiều thiết bị:

1. Luôn chụp và lưu **snapshot local** tại checkpoint.
2. Đánh dấu snapshot có **revision local / pending upload**.
3. Khi có mạng và người chơi đã đăng nhập, gửi bản thay đổi tới cloud kèm **revision server đã biết**.
4. Server chỉ chấp nhận nếu version phù hợp theo chính sách đồng bộ (optimistic concurrency) hoặc yêu cầu giải quyết conflict.
5. Khi server xác nhận, cập nhật metadata revision/đã đồng bộ và thông báo trạng thái “đã đồng bộ”.
6. Nếu mạng lỗi, giữ dữ liệu local và queue retry với giới hạn/backoff, không spam mỗi frame.

### Ví dụ xung đột giữa hai thiết bị

| Thời điểm | Thiết bị A | Thiết bị B |
| --- | --- | --- |
| T0 | Cùng tải save revision 7: level 2. | Cùng tải revision 7: level 2. |
| T1 | Offline, đạt level 3; tạo local A8. | Offline, đạt level 4; tạo local B8. |
| T2 | Online, A đẩy lên và server thành revision 8. | Vẫn offline. |
| T3 | — | B gửi bản dựa trên revision 7; server báo conflict. |

**Không âm thầm chọn bản có timestamp mới nhất** rồi xóa bản còn lại. Đồng hồ hai máy có thể lệch và “save mới hơn” chưa chắc là tiến trình người chơi muốn giữ.

Một số cách giải quyết tùy sản phẩm:

- **Cho người chơi chọn** khi hai bản tiến trình không thể merge an toàn, kèm level, checkpoint và thời điểm đã xác minh.
- **Chỉ merge dữ liệu được thiết kế có thể merge**, ví dụ một số achievement chỉ tăng theo tập hợp hoặc mốc mở khóa đã có quy tắc riêng. Không tự cộng coins/inventory từ hai thiết bị vì sẽ nhân đôi phần thưởng.
- **Server-authoritative** cho phần kinh tế/gameplay cạnh tranh; client chỉ gửi lệnh/thao tác hợp lệ.
- **Giữ hai bản và yêu cầu xác nhận** trước khi thay save chính. Chỉ ghi nhận “đã đồng bộ” sau phản hồi server thành công.

**UI cần phân biệt “đã lưu trên thiết bị” với “đã đồng bộ lên cloud”.** Nếu đang offline, một biểu tượng đồng bộ màu xanh sai có thể khiến người chơi đổi máy và mất vài giờ chơi.

## 12. Bảo vệ dữ liệu: lỗi ghi, hỏng file và giới hạn lưu trữ

Rủi ro lưu tiến trình thường không chỉ là “không tìm thấy file”:

| Sự cố | Rủi ro | Cách ứng phó |
| --- | --- | --- |
| Hết bộ nhớ lưu trữ hoặc không có quyền ghi | Không tạo được file mới. | Catch IOException/UnauthorizedAccessException (hoặc lỗi phù hợp), giữ bản cũ, báo trạng thái chưa lưu. |
| Ứng dụng bị kill khi ghi | File mới có thể thiếu/mất hoặc đang đổi tên. | Ghi file tạm, kiểm tra trước khi thay, giữ backup; test gián đoạn. |
| File JSON bị sửa/hỏng | Deserialize lỗi hoặc dữ liệu không hợp lệ. | Validate trước áp state, thử backup, không tự ghi đè. |
| Thay schema sau cập nhật game | Save cũ đọc không đúng. | Version + migration có test và backup. |
| Ghi liên tục trong `Update` | Spike I/O, nhiều lần viết không cần thiết. | Dirty flag/debounce/checkpoint, không ghi mỗi frame. |
| Người chơi gỡ app/xóa dữ liệu | Local save có thể mất. | Cloud sync/backup khi tính năng này là yêu cầu sản phẩm. |
| Xung đột 2 thiết bị | Ghi đè tiến trình. | Revision/ETag, conflict policy và UI xác nhận. |
| Save chứa input không tin cậy | Scene ID giả, item count âm, vị trí ngoài map. | Validate IDs/ranges/ownership trước khi khôi phục. |
| Dữ liệu nhạy cảm bị lộ | PlayerPrefs/JSON có thể đọc. | Không lưu secret ở đó; dùng platform secure storage phù hợp hoặc server. |

### Điều không nên hứa quá mức

- `File.WriteAllText` thành công không có nghĩa dữ liệu chắc chắn sống sót qua mọi mất điện tức thời.
- Đổi tên file cùng thư mục có thể giảm một số rủi ro nhưng không đồng nghĩa transaction đảm bảo trên mọi nền tảng.
- Có file backup không thay thế **kiểm thử** khôi phục từ backup.
- Cloud chưa xác nhận không thể được trình bày như đã đồng bộ an toàn.
- Không có định dạng file local tự thân chống được người có quyền sửa file.

Với game thương mại, có thể cần hash/checksum, nhiều bản backup/slot, chiến lược commit theo nền tảng, telemetry lỗi lưu (không tiết lộ dữ liệu cá nhân) và kiểm thử upgrade/uninstall/reinstall. Mức độ đầu tư phụ thuộc hậu quả mất save.

## 13. Quy trình lựa chọn cho ba tình huống

| Tình huống | Dữ liệu và ràng buộc | Giải pháp phù hợp ban đầu | Lý do |
| --- | --- | --- | --- |
| **A — Puzzle offline đơn giản** | Âm lượng, ngôn ngữ, số màn mở; không có tài khoản. | PlayerPrefs cho Settings, JSON file cho save tiến trình khi bắt đầu phức tạp. | Nhanh, offline; nếu tiến trình chỉ là một số level có thể dùng PlayerPrefs khi rủi ro thấp. |
| **B — Platformer có checkpoint và inventory** | Vị trí, level, item IDs, nhiều slot, dùng mobile offline. | JSON/file local với schema/backup, save checkpoint; cân nhắc DB nếu dữ liệu lớn. | Cần validate, migration và khôi phục khi crash. |
| **C — RPG đa thiết bị có tài khoản** | Nhiều màn chơi, quest, inventory, đổi máy; vẫn chơi offline. | Local snapshots + cloud sync + revision/conflict policy. | Offline vẫn tiếp tục, nhiều thiết bị có đường đồng bộ đáng tin. |

**Trường hợp khác:** game online có mua bán/tiền thật không nên tin một bản local JSON làm sự thật cuối. Giao dịch phải qua backend có authentication, authorization và validation; local chỉ phục vụ cache hiển thị/tiếp tục tạm theo chính sách.

## 14. Bài thực hành: chọn nơi lưu và kiểm thử mất tiến trình

**Bối cảnh:** tạo scene `SaveChoiceLab` trong Unity. Game 2D có nhân vật đi giữa checkpoint, tiền xu và một menu âm lượng. Yêu cầu chơi **offline**, lưu được qua lần đóng/mở ứng dụng và có thể hiển thị trạng thái khi file save hỏng. Người học dùng **cả PlayerPrefs lẫn file JSON** để thấy lý do mỗi công cụ được chọn.

### Dữ kiện ban đầu

- Volume mặc định **0,75**.
- Level ID ổn định: **`level-01`**.
- Checkpoint ban đầu **0**, khi hoàn thành thử nghiệm chuyển thành **3**.
- Người chơi có **120 xu** ở checkpoint 3.
- Vị trí tại checkpoint 3: **(12,5; 2,0)** world units (dùng dấu phẩy thập phân trong mô tả, code dùng `12.5f` và `2.0f`).
- Save schema version hiện tại **1**.

### Phần A — PlayerPrefs cho Settings

1. Tạo một Canvas có Slider Music Volume, gắn một handler đọc `MusicVolumePrefs.Load()` khi mở menu.
2. Đặt volume thành **0,4**, bấm **Apply** để gọi `MusicVolumePrefs.Commit(0.4f)`.
3. Dừng Play/đóng Player, mở lại và xác nhận Slider hiển thị **0,4** theo dữ liệu đã lưu.
4. Gọi `MusicVolumePrefs.Reset()` để thử trả về **0,75**; kiểm tra không xóa những key khác của game.

### Phần B — JSON checkpoint

5. Tạo `ProgressSave` và `ProgressFileStore` theo mục 6. Gắn `CheckpointSaveController` lên GameObject, gán Transform nhân vật.
6. Đặt `stableLevelId = "level-01"`, đưa người chơi đến `x = 12.5`, `y = 2.0`, gọi `CommitCheckpoint(3, 120)` sau khi trạng thái gameplay đã ổn định.
7. Gọi `ReportExistingSave()`: kỳ vọng `Loaded`, `checkpointIndex = 3`. Dùng Inspector/debug hoặc một điểm load riêng để kiểm tra các trường đã serialize.
8. Đóng Player, mở lại và cho GameFlow đọc save. Load đúng level `level-01` trước, spawn player rồi áp trạng thái checkpoint/position; không tự gán transform trước khi scene sẵn sàng.
9. Save lần thứ hai sau khi thay coins thành **150** để tạo cơ hội có `.bak`; xem hành vi khi file chính không đọc được.

### Phần C — lỗi và khôi phục

10. **Chỉ trong bản thử nghiệm và sau khi đã sao lưu thủ công**, sửa một giá trị trong `slot0.json` khiến dữ liệu không hợp lệ, ví dụ `"coins": -5`. Không sửa save thật của người chơi.
11. Chạy `Load()`: nếu backup hợp lệ thì kỳ vọng `RecoveredBackup`; nếu không có backup/hai bản đều lỗi thì `Invalid`. Không tự overwrite bằng save mặc định.
12. Thử chuyển `schemaVersion` từ 1 sang 2 trong một bản sao: code v1 phải báo `Invalid`; mô tả migration cần có trước khi chấp nhận v2.
13. Thử tình huống thiết bị không ghi được file (nếu môi trường test hỗ trợ) và quan sát `Save()` trả `false`; UI không được hiện “Đã lưu” khi thất bại.
14. Kiểm tra trên **Player của thiết bị đích**, không chỉ Editor: lưu, thoát, mở lại, pause/resume và xử lý khi app vào nền.

### Kết quả cần ghi

| Ca kiểm thử | Kỳ vọng | Điều cần ghi lại |
| --- | --- | --- |
| Settings chưa lưu | Volume mặc định 0,75. | Trạng thái `HasKey`/giá trị đọc. |
| Settings đã Commit | Mở lại nhận volume 0,4. | Không gọi Save mỗi frame. |
| Save checkpoint lần 1 | File chính hợp lệ, Load = `Loaded`. | Level, checkpoint, coins, vị trí. |
| Save checkpoint lần 2 | File chính là bản mới, backup chứa bản trước nếu thao tác thành công. | Đúng dữ liệu chính/backup. |
| File chính bị hỏng, backup hợp lệ | `RecoveredBackup`. | Người chơi có thông báo/đường recovery. |
| Cả hai file lỗi | `Invalid`. | Không ghi đè tự động. |
| Schema chưa hỗ trợ | `Invalid`. | Không mất file cũ, cần migration. |
| Ghi thất bại | `Save() == false`. | Game không giả báo save thành công. |

**Tiêu chí đạt:** âm lượng lưu bằng PlayerPrefs, tiến trình lưu thành JSON DTO có schema, dữ liệu bị sửa không làm crash game, backup có thể khôi phục, và mọi đường save/load đã được kiểm chứng bằng một bản Player chạy trên thiết bị đích. Ghi số liệu và log **từ lần thử thật**, không tự nhận đã kiểm thử chỉ vì code biên dịch.

### Bài tập mở rộng: chọn phương án cloud

Giả sử cùng game cần chơi trên hai điện thoại. Hãy viết chính sách giải quyết khi A và B cùng chơi offline, cùng có snapshot bắt đầu từ revision 5; A đạt checkpoint 4 và B đạt checkpoint 6. Trả lời:

- Nếu A đồng bộ trước rồi B đồng bộ sau, server phải làm gì khi B gửi revision cũ?
- Vì sao không thể cộng coins của cả hai bản?
- UI cần thể hiện khác nhau thế nào giữa “Đã lưu cục bộ” và “Đã đồng bộ”?

**Gợi ý:** từ chối ghi đè tự động khi revision không khớp, yêu cầu chọn/merge theo luật gameplay đã xác định; coins và inventory không tự cộng vì có thể nhân đôi phần thưởng; chỉ đánh dấu cloud sync khi server xác nhận.

## 15. Lỗi thường gặp và hướng khắc phục

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Settings reset sau khi mở lại | Key sai, chưa Commit/Save hoặc platform storage khác. | Kiểm tra key/version, gọi Save ở điểm hợp lý, test Player. |
| Save file không nằm cạnh executable | Dùng `persistentDataPath` được hệ điều hành cấp nơi khác. | Dùng đường dẫn Unity trả về; không hard-code thư mục build. |
| Save chạy trong Editor nhưng Player không ghi được | Dùng `dataPath/StreamingAssets` hoặc quyền sandbox không cho ghi. | Chuyển sang persistentDataPath/API phù hợp nền tảng. |
| Mở game thấy player ở (0,0) | Load Transform trước khi player/scene được tạo hoặc Awake reset state. | Load scene trước, spawn rồi áp snapshot. |
| Mất progress sau crash | Chỉ save ở OnApplicationQuit hoặc file chính bị ghi đè trực tiếp. | Save checkpoint; file tạm/backup và recovery. |
| JSON thiếu inventory dù gameplay có item | DTO không chứa trường hoặc serializer không hỗ trợ dictionary/property. | Thiết kế DTO với field/list hỗ trợ, test round-trip. |
| Save của bản cũ bị coi là “New Game” | Không có schema/migration, ghi đè khi parse thất bại. | Phân biệt Missing/Invalid, giữ backup, migrate có kiểm thử. |
| Autosave gây giật trên mobile | Serialize/file I/O quá thường xuyên hoặc trên main thread trong frame nặng. | Dirty flag, checkpoint, chia workload có kiểm soát. |
| Cloud báo conflict | Hai thiết bị viết từ cùng revision cũ. | Kiểm tra revision, giải quyết có chủ đích, không last-write-wins mù. |
| Gỡ app rồi mất save | Chỉ lưu local, chưa có cloud/backup được hỗ trợ. | Truyền đạt đúng khả năng khôi phục, cung cấp sync khi cần. |
| Người chơi sửa tiền trong file | Save local không phải nguồn tin cậy chống gian lận. | Validate phía server với kinh tế online. |
| Save hiển thị thành công nhưng chưa đồng bộ | Đồng nhất local write với cloud acknowledgment. | Tách hai trạng thái và retry/queue phù hợp. |

## 16. Tự kiểm tra kiến thức

1. Khi nào `PlayerPrefs` phù hợp hơn một file JSON?
2. Vì sao không nên lưu toàn bộ `GameObject` và `Transform` trực tiếp bằng `JsonUtility`?
3. `Application.persistentDataPath` khác `Application.streamingAssetsPath` ở mục đích nào?
4. Trong ví dụ, `Missing` và `Invalid` khác nhau ở điểm nào? Vì sao không nên tự ghi đè file khi `Invalid`?
5. File tạm và backup giúp giảm rủi ro gì? Chúng có bảo đảm tuyệt đối khi mất điện không?
6. Vì sao `OnApplicationQuit` không thể là điểm save duy nhất trên mobile?
7. Nếu JSON v1 được mở bằng code chỉ hỗ trợ v2, game nên làm gì?
8. Một backend cất JSON theo tài khoản có tự chống được người chơi sửa coins trên client không?
9. Nếu hai thiết bị offline cùng cập nhật từ revision 7, vì sao không nên dùng giờ đồng hồ của máy để luôn chọn save mới nhất?
10. Vì sao thông báo “Đã lưu cục bộ” khác “Đã đồng bộ lên cloud”?

**Gợi ý đối chiếu:**

1. Khi dữ liệu nhỏ, đơn giản theo key–value, ví dụ âm lượng hoặc tùy chọn hiển thị và không đòi backup/schema phức tạp.
2. Đó là reference/instance runtime phụ thuộc scene/prefab; nên lưu DTO với ID ổn định, số và dữ liệu gameplay cần thiết.
3. PersistentDataPath dành cho dữ liệu được ứng dụng ghi giữ qua các lần chạy; StreamingAssets chủ yếu cung cấp dữ liệu đi kèm build và có thể không ghi được.
4. Missing là chưa có bản lưu; Invalid là có dữ liệu nhưng hỏng/chưa tương thích. Ghi đè sẽ xóa cơ hội recovery/migration.
5. Giữ bản cũ nếu ghi mới thất bại hoặc bị gián đoạn; đây là best-effort, không phải transaction tuyệt đối trên mọi nền tảng.
6. Ứng dụng có thể bị kill, crash hoặc mất điện mà callback quit không chạy; cần save theo checkpoint/sự kiện.
7. Có luồng đọc/migrate phiên bản cũ có validation và backup, hoặc báo không hỗ trợ mà **không hủy file cũ**.
8. **Không.** Phải xác thực quyền và validate giao dịch/luật kinh tế ở server.
9. Đồng hồ có thể lệch và hai bản có dữ liệu không merge được; dùng revision và chính sách conflict rõ ràng.
10. Local save tồn tại trên thiết bị; cloud sync phải có server acknowledgment để bảo đảm khả năng tiếp tục ở thiết bị khác.

**Ghi nhớ:** hãy chọn nơi lưu bằng **độ phức tạp của dữ liệu, khả năng offline, tầm quan trọng của tiến trình và yêu cầu nhiều thiết bị**. Dùng `PlayerPrefs` cho cài đặt nhỏ, file trong `persistentDataPath` cho savegame có schema/backup, và backend khi cần đồng bộ hoặc quyền sở hữu dữ liệu. Đừng báo save thành công trước khi ghi được xác nhận, đừng tin dữ liệu client là chống gian lận, và luôn kiểm thử đường khôi phục trên Player của thiết bị đích.
