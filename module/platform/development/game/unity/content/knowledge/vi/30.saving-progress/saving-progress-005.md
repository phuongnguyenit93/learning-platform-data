# Ghi an toàn, lưu tạm và phục hồi khi dữ liệu bị hỏng trong Unity

> **Chương:** Lưu tiến trình  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi Unity: tổ chức scene, GameObject và prefab, lập trình bằng C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích vì sao `File.WriteAllText` ghi thẳng vào save chính có thể làm mất cả bản lưu khi game đóng đột ngột.
2. Thiết kế quy trình **snapshot → temporary file → kiểm tra → thay thế bản chính → giữ backup**; phân biệt tính nguyên vẹn logic và tính bền vững sau mất điện.
3. Lưu dữ liệu vào `Application.persistentDataPath` với đường dẫn an toàn, biết giới hạn của `JsonUtility`, file system và nền tảng phát hành.
4. Tạo **envelope** gồm phiên bản dữ liệu, payload và SHA-256 để nhận biết dữ liệu bị cắt, đổi byte hoặc không đúng cấu trúc.
5. Xây quy trình **load bản chính → fallback bản backup → phục hồi có kiểm chứng**, không tự ý ghi đè bản backup tốt bằng dữ liệu hỏng.
6. Xử lý các tình huống thực tế: lưu trùng thời điểm, autosave, thay đổi schema, hết dung lượng, app bị kill, nhiều slot và cloud sync.
7. Lập bảng thử nghiệm lỗi có chủ đích trên PC/Android và báo rõ trạng thái cho người chơi.

## 1. Vì sao game cần ghi an toàn?

Giả sử người chơi đã hoàn thành 12 màn, có 2.500 đồng vàng. Game đang ghi file `save_0.json` thì điện thoại hết pin hoặc hệ điều hành đóng ứng dụng. Nếu code **mở chính file cũ bằng chế độ ghi đè** và quá trình viết mới dừng ở giữa, file có thể chỉ còn:

```json
{"levelId":"level_12","coins":2500,"inventory":
```

Chuỗi trên **không phải JSON hợp lệ**, và bản lưu cũ cũng đã bị ghi đè. Khi vào lại game, `JsonUtility.FromJson` có thể ném lỗi hoặc dữ liệu rỗng; nếu xử lý không cẩn thận, game lại lưu một bản mặc định lên file hỏng, làm mất cơ hội khôi phục.

Mục tiêu không phải “chắc chắn không bao giờ mất một giây tiến trình”, mà là:

- **Không phá hủy bản lưu tốt đã commit** khi lần lưu mới thất bại giữa chừng.
- **Phát hiện dữ liệu không đầy đủ hoặc bất hợp lý** trước khi áp vào gameplay.
- **Có điểm phục hồi** nếu file chính bị hỏng.
- **Không báo Save success** trước khi thao tác ghi và thay thế hoàn tất theo hợp đồng đã định.
- **Nêu rõ những giới hạn** của platform, file system, mất điện hoặc cloud synchronization.

```text
Game state trên Main Thread
             |
             v
     Snapshot SaveData
             |
       Serialize + Checksum
             |
             v
        save.tmp (mới)
             |
       Readback + Validate
             |
             v
      Commit vào save.json
       /                 \
   Bản chính mới      save.bak cũ
       |
       v
  Load ở lần chạy sau:
  primary hợp lệ? -> dùng
  primary lỗi? -> thử backup -> khôi phục an toàn
```

**Định nghĩa quan trọng:**

- **Snapshot:** ảnh chụp logic của trạng thái tại một thời điểm.
- **Temporary file:** file trung gian chưa được cam kết là bản lưu chính.
- **Commit:** thao tác công bố dữ liệu mới là bản chính sau khi đã ghi/kiểm tra.
- **Backup:** bản đã từng hợp lệ, dùng khi primary lỗi.
- **Recovery:** xác minh, chọn và/hoặc phục hồi bản dữ liệu tốt; không được âm thầm làm mất bằng chứng lỗi.

## 2. Ba cấp độ an toàn cần phân biệt

| Cấp độ | Bảo đảm mong muốn | Điều kiện/giới hạn |
| --- | --- | --- |
| **Serialization hợp lệ** | Đọc được JSON, field đúng, dữ liệu hợp lệ. | Không chứng minh file được ghi hết hay người chơi thực sự có số tiền đó. |
| **Transaction-like replacement** | Bản chính cũ còn nguyên nếu ghi temp thất bại; commit tránh trạng thái ghi dở. | Dựa vào thao tác replace/rename trên **cùng file system** có hỗ trợ. |
| **Durability sau crash/mất điện** | Dữ liệu đã báo thành công còn tồn tại sau khởi động lại. | Phụ thuộc flush dữ liệu, metadata thư mục, OS, thiết bị lưu và hệ file; không thể cam kết chỉ bằng một lệnh C# cho mọi nền tảng. |

**Atomic không đồng nghĩa durable.** Một thao tác đổi tên file có thể là atomic trong phạm vi file system nhưng dữ liệu vừa được ghi chưa chắc tồn tại sau khi mất điện. `FileStream.Flush(true)` có thể yêu cầu hệ thống đẩy dữ liệu xuống thiết bị nếu runtime/file system hỗ trợ; tuy nhiên việc flush file **không mặc nhiên** bảo đảm metadata/thư mục hoặc storage controller đã bền vững trên mọi platform.

**Backup không đồng nghĩa cloud backup.** Bản `.bak` trong cùng thư mục thường nằm trên cùng thiết bị. Nếu người chơi gỡ ứng dụng, bộ nhớ hỏng hoàn toàn, điện thoại mất hoặc cloud sync đẩy dữ liệu cũ lên, backup tại chỗ có thể không giúp được. Cần thiết kế chiến lược riêng cho từng rủi ro.

## 3. Lưu ở đâu trong dự án Unity?

### 3.1. Application.persistentDataPath

Unity cung cấp `Application.persistentDataPath` để lưu **dữ liệu có thể ghi giữa các phiên chạy** theo nền tảng. Ví dụ tạo thư mục:

```text
<Application.persistentDataPath>/
└── Saves/
    ├── slot-0.json
    ├── slot-0.json.tmp
    └── slot-0.json.bak
```

Các tên file chỉ là quy ước; không phụ thuộc tên thư mục chính xác do Windows, macOS, Linux, Android hoặc iOS sinh ra. **Không viết tiến trình vào `Assets/`, `Resources/` hay `StreamingAssets/` trong player build**: chúng phục vụ tài nguyên đóng gói, không phải nơi ghi save runtime.

### 3.2. Khác biệt giữa nền tảng

| Môi trường | Điểm cần kiểm tra |
| --- | --- |
| **Unity Editor** | Có thể dùng persistentDataPath của project, nhưng không nhầm dữ liệu thử nghiệm Editor với slot phát hành thật. |
| **Windows/macOS/Linux standalone** | Quyền ghi, thư mục người dùng, antivirus/file lock và hành vi `File.Replace`/rename. |
| **Android/iOS** | Sandbox app, app pause/killed, dung lượng hạn chế, quy định lưu ứng dụng. Không nên dựa hoàn toàn vào `OnApplicationQuit`. |
| **WebGL** | Hệ lưu trữ ảo/đồng bộ với browser khác file system desktop; phải kiểm chứng API lưu/flush và giới hạn quota. |
| **Console/các nền tảng đặc thù** | Có save APIs/điều khoản hệ thống riêng; không mặc định `System.IO.File.Replace` được hỗ trợ hoặc được phép dùng. |

**Nguyên tắc:** Ví dụ `File.Replace` trong bài là **mẫu cho file system/runtime đã xác minh hỗ trợ**, không phải hứa “atomic write đa nền tảng Unity”. Nếu nền tảng không hỗ trợ, **dừng commit và giữ file cũ**, sau đó xây adapter khác phù hợp; tuyệt đối không dùng `File.Delete(primary)` rồi `File.Move(temp, primary)` như một “fallback an toàn” giả.

### 3.3. Không ghép tên slot từ đầu vào không tin cậy

Tránh:

```csharp
// Sai nếu name do client/người chơi truyền tự do:
string path = Path.Combine(
    Application.persistentDataPath, playerEnteredFileName);
```

Đường dẫn có thể chứa `../` hoặc ký tự đặc biệt gây truy cập sai chỗ. Thay bằng **ID slot giới hạn** như 0, 1, 2; app tự xây filename cố định, chỉ ghi dưới `Saves/`. Với cloud/online ID nên có bảng ánh xạ sang tên file an toàn, không dùng trực tiếp chuỗi remote làm path.

## 4. Thiết kế dữ liệu lưu: tách trạng thái khỏi GameObject

Một sai lầm phổ biến là cố serialize toàn bộ scene, `MonoBehaviour` hoặc tham chiếu runtime vào file. Tốt hơn là thiết kế một **SaveData DTO** đơn giản, chỉ chứa dữ liệu cần khôi phục.

Ví dụ dữ liệu cho game hành động:

```json
{
  "schemaVersion": 1,
  "levelId": "level.forest_02",
  "coins": 125,
  "health": 75,
  "playerX": 12.5,
  "playerY": 0.0,
  "playerZ": -3.0
}
```

Trong Unity, `JsonUtility` hỗ trợ những field được Unity serialization hỗ trợ trên các class/struct đánh dấu `[Serializable]`; nó **không** là JSON serializer tổng quát cho mọi `Dictionary`, property, reference vòng hoặc cấu trúc đa hình. Vì thế DTO nên dùng **public fields, string/int/float và những kiểu dữ liệu được hỗ trợ**, thay vì lưu object graph chứa `Transform` hay `GameObject`.

### 4.1. Dữ liệu nên và không nên lưu

| Nên lưu | Không nên lưu nguyên dạng |
| --- | --- |
| Stable level ID, checkpoint ID, quest flags. | Tên scene theo index build nếu index dễ đổi mà không có migration. |
| HP, coin count, inventory item IDs/counts. | Tham chiếu GameObject/Component sống chỉ có nghĩa trong một phiên. |
| Transform position/rotation dưới dạng giá trị đơn giản khi cần. | Toàn bộ hierarchy prefab cùng các cache/animation states không cần. |
| World state theo entity/cell ID bền vững. | InstanceID runtime hoặc HashCode không ổn định qua lần chạy. |
| Schema/version để migrate dữ liệu cũ. | Dữ liệu UI hiển thị dẫn xuất có thể tính lại từ state. |

**Snapshot trên main thread:** Unity API như `Transform.position`, scene object và đa số component không được truy cập tùy tiện từ background thread. Hãy đọc dữ liệu gameplay trên **Unity main thread**, tạo DTO thuần C#, rồi mới cân nhắc đưa phần **serialize/I/O** sang worker riêng để tránh frame spike.

### 4.2. Validate trước khi apply

Một file JSON hợp lệ vẫn có thể chứa:

```json
{"schemaVersion":1,"levelId":"","coins":-900,"health":99999}
```

Do đó nên kiểm tra:

- `schemaVersion` có được hỗ trợ không.
- `levelId` là ID hợp lệ trong danh mục level.
- Tiền và HP trong giới hạn nghiệp vụ; không làm tràn số khi cộng.
- Tọa độ finite (không NaN/Infinity) và vị trí spawn không ở bên ngoài map hoặc trong vật cản.
- Inventory item IDs tồn tại, số lượng hợp lệ; không duplicate sai quy tắc.
- Tính nhất quán giữa quest stage/checkpoint/unlocks nếu có.

Không **tự động sửa dữ liệu nghi ngờ** bằng cách âm thầm đặt mọi field về mặc định rồi save lại lên bản chính. Điều đó có thể làm mất tiến trình. Nếu cần migration/repair, làm **trên bản sao trong bộ nhớ**, ghi log và chỉ commit sau validate.

## 5. Envelope: phiên bản, payload và checksum

Thay vì chỉ ghi `SaveData` thẳng ra file, ta bao bên ngoài bằng **SaveEnvelope**:

```json
{
  "formatVersion": 1,
  "createdUtc": "2026-12-15T03:00:00.0000000Z",
  "payloadJson": "{\"schemaVersion\":1,\"levelId\":\"level.forest_02\",\"coins\":125,\"health\":75,\"playerX\":12.5,\"playerY\":0.0,\"playerZ\":-3.0}",
  "payloadSha256": "<64 ký tự hex SHA-256 của UTF-8 payloadJson>"
}
```

**Trường mang ý nghĩa khác nhau:**

- `formatVersion`: cấu trúc **envelope**, ví dụ sau này đổi cách đóng gói hoặc hash.
- `schemaVersion`: cấu trúc **dữ liệu gameplay** trong payload.
- `createdUtc`: thời điểm ghi để hỗ trợ chẩn đoán và giao diện; **không đủ để quyết định bản nào thật sự mới nhất** nếu đồng hồ thiết bị sai.
- `payloadSha256`: hash SHA-256 của bytes UTF-8 từ **chính chuỗi payload**; khi load tính lại và so sánh.

Checksum giúp phát hiện **truncation, byte bị thay đổi hoặc serialization sai ngoài ý muốn** với xác suất bỏ sót rất nhỏ. Nhưng một người chủ động sửa file có thể tính lại SHA-256; **checksum không xác thực người chơi, không ngăn cheat và không bảo mật save**. Với game cạnh tranh, giá trị tài sản/điểm số quan trọng cần được kiểm tra hoặc sở hữu bởi server, không chỉ dựa vào save cục bộ.

**Thứ tự đọc:** parse envelope → kiểm formatVersion → kiểm payload không rỗng → tính hash → so hash → parse payload → kiểm schema và nghiệp vụ → mới apply vào thế giới game.

## 6. Thuật toán ghi an toàn với temp, readback và backup

### 6.1. Luồng commit

```text
          Capture DTO (main thread)
                   |
         Validate gameplay state
                   |
             Serialize UTF-8
                   |
                   v
            Write save.tmp
                   |
            Flush and close
                   |
       Readback + Checksum + Validate
                /         \
              FAIL        PASS
              /            |
        Không commit        |
                            v
               Primary đã tồn tại?
                  /           \
                Không         Có
                 |            |
        Move(temp,primary)    Kiểm primary cũ hợp lệ?
                               /       \
                              Không    Có
                               |        |
                        Chặn Save      Replace(temp,
                        và Recovery    primary,backup)
```

**Tại sao xác minh primary cũ trước khi Replace?** `File.Replace(temp, primary, backup)` thường dùng file **primary cũ** làm backup. Nếu primary đã hỏng mà `.bak` vẫn tốt, việc Replace bừa có thể khiến **backup mới trở thành bản chính hỏng cũ**, làm mất đường cứu hộ. Vì vậy nếu phát hiện primary hỏng, **dừng save**, chọn phục hồi backup trước, hoặc yêu cầu người chơi xác nhận cách xử lý.

### 6.2. Những điều cần giữ bất biến

1. File temp phải nằm **cùng thư mục/file system** với primary để dùng rename/replace phù hợp.
2. **Không ghi trực tiếp primary** trong lúc đang chuẩn bị snapshot mới.
3. **Không xóa primary để dọn đường** trước commit.
4. Không tin file temp chỉ vì `WriteAllText` không ném exception: cần **đọc lại và validate**.
5. Nếu commit thất bại, giữ primary/backup đã có và **báo lỗi**; file temp có thể còn lại để chẩn đoán.
6. Không ghi cùng slot **đồng thời** từ hai luồng/autosave/manual save; cần queue/lock.
7. Sau khi commit thành công, **backup thường là phiên bản trước**, không mặc nhiên là bản mới nhất.
8. Nếu cần đảm bảo chống mất điện ở mức nghiêm ngặt, cần đánh giá guarantee của OS/FS và xác nhận thực nghiệm trên platform đích.

## 7. C# mẫu: SafeSaveStore chỉ ghi và đọc dữ liệu thuần

Ví dụ dưới đây minh họa **một slot duy nhất** để giữ phần cốt lõi dễ kiểm tra. Dùng `System.IO` và `File.Replace` nên phải **xác minh hỗ trợ trên target/runtime Unity**; nếu platform không hỗ trợ replace, mã **thất bại an toàn** thay vì xóa primary. Đây là mã tham khảo, chưa là thư viện transaction đa nền tảng.

Tạo file `SafeSaveStore.cs`:

```csharp
using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

[Serializable]
public sealed class ProgressData
{
    public int schemaVersion = 1;
    public string levelId = "level.forest_01";
    public int coins;
    public int health = 100;
    public float playerX;
    public float playerY;
    public float playerZ;
}

[Serializable]
internal sealed class SaveEnvelope
{
    public int formatVersion;
    public string createdUtc;
    public string payloadJson;
    public string payloadSha256;
}

public static class SafeSaveStore
{
    private const int FormatVersion = 1;
    private const int DataVersion = 1;

    private static string Root =>
        Path.Combine(Application.persistentDataPath, "Saves");
    private static string Primary =>
        Path.Combine(Root, "slot-0.json");
    private static string Temp => Primary + ".tmp";
    private static string Backup => Primary + ".bak";
    private static string RestoreTemp => Primary + ".restore.tmp";

    private static bool Validate(ProgressData data)
    {
        return data != null
            && data.schemaVersion == DataVersion
            && !string.IsNullOrWhiteSpace(data.levelId)
            && data.coins >= 0
            && data.coins <= 1000000
            && data.health >= 0
            && data.health <= 100
            && IsFinite(data.playerX)
            && IsFinite(data.playerY)
            && IsFinite(data.playerZ);
    }

    private static bool IsFinite(float value)
    {
        return !float.IsNaN(value)
            && !float.IsInfinity(value);
    }

    private static string Sha256(string payloadJson)
    {
        byte[] bytes = Encoding.UTF8.GetBytes(payloadJson);

        using (SHA256 sha = SHA256.Create())
        {
            byte[] hash = sha.ComputeHash(bytes);
            // Uppercase hex do BitConverter.ToString tạo ra.
            return BitConverter.ToString(hash).Replace("-", "");
        }
    }

    private static bool TryRead(
        string path, out ProgressData data, out string reason)
    {
        data = null;
        reason = "";

        if (!File.Exists(path))
        {
            reason = "File không tồn tại.";
            return false;
        }

        try
        {
            string json = File.ReadAllText(path, Encoding.UTF8);
            SaveEnvelope envelope =
                JsonUtility.FromJson<SaveEnvelope>(json);

            if (envelope == null
                || envelope.formatVersion != FormatVersion
                || string.IsNullOrEmpty(envelope.payloadJson)
                || string.IsNullOrEmpty(envelope.payloadSha256))
            {
                reason = "Envelope thiếu hoặc sai version.";
                return false;
            }

            string actualHash = Sha256(envelope.payloadJson);
            if (!string.Equals(
                actualHash, envelope.payloadSha256,
                StringComparison.Ordinal))
            {
                reason = "Checksum SHA-256 không khớp.";
                return false;
            }

            ProgressData parsed =
                JsonUtility.FromJson<ProgressData>(
                    envelope.payloadJson);

            if (!Validate(parsed))
            {
                reason = "Schema hoặc gameplay state không hợp lệ.";
                return false;
            }

            data = parsed;
            return true;
        }
        catch (Exception ex) when (
            ex is IOException
            || ex is UnauthorizedAccessException
            || ex is ArgumentException
            || ex is NotSupportedException)
        {
            reason = ex.GetType().Name + ": " + ex.Message;
            return false;
        }
    }

    // Giữ một writer tại một thời điểm cho slot này.
    // Hàm sync: gọi tại checkpoint phù hợp; với file lớn,
    // cần queue/I/O worker và chiến lược ứng phó app pause.
    public static bool TrySave(
        ProgressData snapshot, out string status)
    {
        status = "";
        if (!Validate(snapshot))
        {
            status = "Snapshot không hợp lệ; không ghi.";
            return false;
        }

        try
        {
            if (string.IsNullOrWhiteSpace(
                Application.persistentDataPath))
                throw new NotSupportedException(
                    "Nền tảng không có persistentDataPath hợp lệ.");

            Directory.CreateDirectory(Root);

            // Không thay thế primary hỏng bằng bản mới;
            // tránh ghi primary hỏng vào backup tốt.
            if (File.Exists(Primary)
                && !TryRead(
                    Primary, out ProgressData previous,
                    out string oldReason))
            {
                status = "Primary đang lỗi: " + oldReason
                    + " Cần recovery trước khi save tiếp.";
                return false;
            }

            string payload = JsonUtility.ToJson(snapshot);
            var envelope = new SaveEnvelope
            {
                formatVersion = FormatVersion,
                createdUtc = DateTime.UtcNow.ToString("o"),
                payloadJson = payload,
                payloadSha256 = Sha256(payload)
            };

            string fullJson = JsonUtility.ToJson(envelope);
            byte[] buffer = Encoding.UTF8.GetBytes(fullJson);

            using (var fs = new FileStream(
                Temp, FileMode.Create, FileAccess.Write,
                FileShare.None))
            {
                fs.Write(buffer, 0, buffer.Length);
                // Có thể yêu cầu flush dữ liệu xuống OS/thiết bị
                // nếu runtime/FS hỗ trợ; không là bảo đảm tuyệt đối.
                fs.Flush(true);
            }

            if (!TryRead(
                Temp, out ProgressData verified,
                out string tempReason))
            {
                status = "Temp readback FAIL: " + tempReason;
                return false;
            }

            // Temp và primary cùng thư mục.
            if (File.Exists(Primary))
            {
                // Hỗ trợ theo file system/runtime; nếu không
                // hỗ trợ phải trả lỗi, KHÔNG xóa primary.
                File.Replace(Temp, Primary, Backup);
            }
            else
            {
                // Lần lưu đầu tiên: không có destination.
                File.Move(Temp, Primary);
            }

            status = "Save đã commit; path=" + Primary;
            return true;
        }
        catch (Exception ex) when (
            ex is IOException
            || ex is UnauthorizedAccessException
            || ex is ArgumentException
            || ex is NotSupportedException)
        {
            status = "Save FAILED: " + ex.GetType().Name
                + ": " + ex.Message;
            return false;
        }
    }

    public static bool TryLoad(
        out ProgressData data,
        out string source,
        out string diagnostics)
    {
        if (TryRead(Primary, out data, out string primaryReason))
        {
            source = "Primary";
            diagnostics = "Đọc bản chính hợp lệ.";
            return true;
        }

        if (TryRead(Backup, out data, out string backupReason))
        {
            source = "Backup";
            diagnostics = "Primary lỗi: " + primaryReason
                + ". Đang dùng bản backup; chưa thay file.";
            return true;
        }

        data = null;
        source = "None";
        diagnostics = "Không thể load primary ("
            + primaryReason + ") hoặc backup ("
            + backupReason + ").";
        return false;
    }

    // Chỉ gọi khi chủ sở hữu save đã xác nhận backup hợp lệ,
    // và khi không có save operation khác đang chạy.
    public static bool TryRestoreBackup(out string status)
    {
        status = "";
        if (!TryRead(Backup, out ProgressData backupData,
            out string reason))
        {
            status = "Backup không hợp lệ: " + reason;
            return false;
        }

        try
        {
            // Copy backup sang temp RIÊNG, không đụng .tmp
            // còn lại từ một lần save chưa commit.
            File.Copy(Backup, RestoreTemp, true);

            if (!TryRead(
                RestoreTemp, out ProgressData verified,
                out string copiedReason))
            {
                status = "Restore temp lỗi: " + copiedReason;
                return false;
            }

            if (File.Exists(Primary))
            {
                // Không dùng Backup làm backup của primary
                // đang hỏng: Backup phải được giữ nguyên.
                File.Replace(RestoreTemp, Primary, null);
            }
            else
            {
                File.Move(RestoreTemp, Primary);
            }

            status = "Đã phục hồi primary từ backup hợp lệ.";
            return true;
        }
        catch (Exception ex) when (
            ex is IOException
            || ex is UnauthorizedAccessException
            || ex is ArgumentException
            || ex is NotSupportedException)
        {
            status = "Restore FAILED: " + ex.GetType().Name
                + ": " + ex.Message;
            return false;
        }
    }
}
```

### 7.1. Phạm vi và giả định của code

- Mẫu dùng **một slot `slot-0`**, một writer, và chỉ nhận `schemaVersion = 1`/`formatVersion = 1`. Chưa hỗ trợ di trú dữ liệu cũ.
- `File.Replace` với `Backup` chỉ sử dụng khi primary **đã đọc và xác minh hợp lệ**. Khi primary hỏng, dùng `TryLoad` lấy dữ liệu từ backup rồi `TryRestoreBackup` nếu muốn phục hồi file trước khi lưu tiếp.
- Mã giữ `.tmp` sau lỗi để chẩn đoán. **Không tự chọn file .tmp như bản chính khi khởi động**, bởi lần save đó có thể **chưa commit**, dù payload đã ghi xong.
- `File.Replace` và `FileStream.Flush(true)` **không có bảo đảm đồng nhất trên mọi nền tảng Unity**. Nếu không hỗ trợ, script trả lỗi thay vì phá hủy primary; trước khi ship cần test trên từng runtime/FS.
- Mẫu **không khóa đa luồng**; một worker queue/`SemaphoreSlim` hoặc game save coordinator phải bảo đảm không có hai `TrySave` hoặc `TryRestoreBackup` cho cùng slot cùng lúc. Cờ bool thông thường không đủ nếu nhiều thread cùng truy cập không có đồng bộ.
- `JsonUtility.FromJson` có thể ném `ArgumentException` cho JSON lỗi, nhưng cũng có thể tạo object với field mặc định khi thiếu dữ liệu. Vì thế `Validate` là bắt buộc; với schema phức tạp cần validator chặt hơn.
- `SHA256` là cơ chế phát hiện lỗi ngẫu nhiên, không chống cố ý chỉnh save rồi tính lại hash. Không đặt bí mật hoặc quyền sở hữu server trong file local.
- Bản ghi trước đó có thể **chưa có backup** (lần lưu đầu). Nếu primary đầu tiên lỗi và không có backup, cách xử lý phải thông báo rõ; không giả tạo một bản tiến trình đã phục hồi.

### 7.2. Một điểm chuyên môn: các hàm còn cần hợp đồng lỗi rộng hơn

Mã minh họa bắt các lỗi I/O, quyền, argument và API không hỗ trợ. Với sản phẩm lớn, cần phân loại **disk full, device unavailable, JSON serialization exception, quota exceeded, cancellation, process kill**, đồng thời xác định hành động UI/telemetry phù hợp. Không nên biến mọi `Exception` thành “corrupt save”: ví dụ **không có quyền ghi** không có nghĩa payload đã bị hỏng.

## 8. Tích hợp với MonoBehaviour và quy trình scene

`SafeSaveStore` chỉ thao tác dữ liệu. Một `SaveCoordinator` ở gameplay cần quyết định **khi nào snapshot hợp lệ**, ai được gọi I/O và áp kết quả lên Player/world sau khi load.

Ví dụ gọi ở checkpoint:

```csharp
using UnityEngine;

public sealed class CheckpointSaveExample : MonoBehaviour
{
    [SerializeField] private Transform player;
    [SerializeField] private string levelId = "level.forest_02";
    [SerializeField] private int coins = 125;
    [SerializeField] private int health = 75;

    [ContextMenu("Save Checkpoint")]
    public void SaveCheckpoint()
    {
        if (player == null)
        {
            Debug.LogError("Thiếu Player transform.", this);
            return;
        }

        // Lấy Transform trên Unity main thread.
        Vector3 position = player.position;
        var snapshot = new ProgressData
        {
            schemaVersion = 1,
            levelId = levelId,
            coins = coins,
            health = health,
            playerX = position.x,
            playerY = position.y,
            playerZ = position.z
        };

        if (SafeSaveStore.TrySave(snapshot, out string status))
            Debug.Log(status);
        else
            Debug.LogError(status);
    }

    [ContextMenu("Read Saved Checkpoint")]
    public void LoadPreview()
    {
        if (SafeSaveStore.TryLoad(
            out ProgressData saved, out string source,
            out string diagnostics))
        {
            Debug.Log(
                "Load " + source
                + " | " + diagnostics
                + " | level=" + saved.levelId
                + " | coins=" + saved.coins
                + " | health=" + saved.health);

            // Ví dụ chỉ preview; KHÔNG teleport Player hay
            // load scene ngay nếu thế giới chưa sẵn sàng.
        }
        else
        {
            Debug.LogWarning(diagnostics);
        }
    }
}
```

### 8.1. Thứ tự load vào gameplay

1. Xác định slot, đọc và **validate** file; nhận biết đang dùng Primary hay Backup.
2. Nếu dùng backup, hiển thị thông báo **“Đã tìm thấy bản phục hồi”**, tránh ghi đè vội.
3. Resolve `levelId` sang scene/level definition được phép dùng; nếu ID không còn tồn tại sau bản update, chạy migration/compatibility logic.
4. Load scene/prefabs và đợi các hệ thống gameplay cần thiết sẵn sàng.
5. Áp state vào Player, quest/inventory/world state bằng stable IDs; đặt position hợp lệ, tránh teleport vào collider.
6. Hoàn thành initialization của AI, physics, camera và UI sau khi world state đã khôi phục.
7. Chỉ mở gameplay/input bình thường khi scene và dữ liệu đã nhất quán; tránh ghi autosave mặc định vào slot trước bước load hoàn tất.

**Không dùng `OnEnable` của 20 component khác nhau để tự đọc save và chỉnh một phần state độc lập.** Nếu không có thứ tự khởi tạo, prefab có thể bắt đầu logic bằng dữ liệu mặc định, phát animation/AI sai hoặc lưu một snapshot chưa load xong. Dùng một **load coordinator** rõ pha.

### 8.2. Thời điểm autosave thích hợp

| Thời điểm | Có nên autosave? | Lý do |
| --- | --- | --- |
| Vừa hoàn thành checkpoint/quest | **Có** khi gameplay state ổn định. | Snapshot có ý nghĩa, dễ thông báo thành công. |
| Trong loading scene khi world chưa sẵn sàng | **Không** | Trạng thái đang chuyển tiếp có thể thiếu prefab/quest. |
| Mỗi `Update()` hoặc mỗi lần di chuyển | **Không** | I/O, CPU, storage wear và race quá lớn. |
| Khi app vào background | **Có thể** như phương án hỗ trợ, nhưng phải có budget/rủi ro. | Mobile có thể suspend/kill nhanh; không bảo đảm hoàn tất. |
| Khi game kết thúc an toàn | **Có** | Nhưng không phụ thuộc chỉ vào `OnApplicationQuit`. |
| Sau khi load backup nhưng chưa chọn recovery | **Không tự động** | Nguy cơ xoá cơ hội cứu dữ liệu hoặc làm sai thứ tự commit. |

**Throttling/coalescing:** nếu có ba yêu cầu autosave liên tiếp trong một giây, coordinator có thể hợp nhất thành **snapshot mới nhất** và cho một writer duy nhất commit. Đừng chạy ba `File.Replace` song song cùng slot; xử lý thứ tự yêu cầu và cảnh báo nếu save bị từ chối.

## 9. Phục hồi dữ liệu hỏng: ưu tiên bảo toàn bằng chứng

### 9.1. Load theo mức độ tin cậy

```text
Mở slot
   |
   v
Primary tồn tại và đạt envelope/hash/schema/rules?
   | YES
   +------> Dùng Primary
   |
   NO
   |
   v
Backup tồn tại và đạt đầy đủ validate?
   | YES
   +------> Dùng Backup trong RAM
   |         + log + thông báo
   |         + restore có kiểm chứng nếu được chấp nhận
   |
   NO
   |
   +------> Không tự coi là New Game
              |
              +-- Cho tạo game mới bằng slot mới
              +-- Đề xuất export/diagnostics (nếu hợp lệ)
              +-- Hỗ trợ người chơi khôi phục qua cloud
```

Nếu primary hỏng và backup hợp lệ, **đọc backup để tiếp tục chơi không đồng nghĩa đã thay file chính**. Bài mẫu `TryLoad` báo `source = "Backup"` nhưng giữ nguyên file hỏng để game có cơ hội hỗ trợ/chẩn đoán. Chỉ khi lựa chọn recovery được thông qua và `TryRestoreBackup` hoàn tất mới coi primary được phục hồi.

### 9.2. Có nên tự khôi phục từ save.tmp?

File `.tmp` có thể:

- Bị cắt nửa chừng do app crash, checksum không đạt.
- Đã ghi và checksum đạt, nhưng **chưa tới bước commit**.
- Là tàn dư từ lần save thất bại vì không có quyền/không đủ dung lượng.

Vì thế không mặc định `.tmp` mới hơn là **progress được chấp nhận**. Có thể triển khai **chế độ salvage thủ công**: validate như primary, hiển thị thời điểm và lựa chọn khôi phục cho người chơi, giữ bản sao các file cũ. Đây là chính sách dữ liệu của game, không phải hành vi nên làm tự động mà không báo.

### 9.3. Nếu cả primary và backup đều hỏng?

Giữ file, không xóa/ghi mặc định ngay. Hiển thị thông báo rõ:

> “Không thể đọc dữ liệu tiến trình trong thiết bị. Trò chơi sẽ không tự ghi đè bản lưu này. Bạn có thể thử khôi phục từ cloud hoặc bắt đầu ở slot mới.”

Nếu tạo **New Game** trong cùng slot, yêu cầu **xác nhận rõ** và có thể giữ file cũ trong vùng quarantine/export theo chính sách privacy và nền tảng. **Không giả vờ đã load thành công rồi cho game ghi autosave mới**.

## 10. Schema migration và tương thích sau khi cập nhật game

Giả sử phiên bản đầu lưu:

```json
{"schemaVersion":1,"levelId":"level.forest_02","coins":125}
```

Sang phiên bản sau, `SaveData` có thêm `unlockedAbilities`, `difficulty` hoặc đổi ý nghĩa `coins`. Một file **cũ hợp lệ** không nên bị hiểu như “dữ liệu hỏng” chỉ vì thiếu field mới.

### 10.1. Quy trình migration có kiểm soát

1. Đọc envelope đúng `formatVersion` và xác thực checksum.
2. Dựa trên **schemaVersion**, parse bằng DTO cũ phù hợp (ví dụ `ProgressV1`).
3. Chuyển sang DTO mới trong RAM bằng hàm `MigrateV1ToV2`.
4. Gán giá trị mặc định hợp lý cho field chưa tồn tại, ghi rõ ý nghĩa thay đổi.
5. **Validate** DTO sau migration theo luật phiên bản mới.
6. Giữ nguyên bản trước migration; chỉ commit bản mới qua temp/backup sau khi qua cổng an toàn.
7. Kiểm thử save được tạo bởi các bản release cũ trên build mới; không chỉ kiểm tra save mới.

**Không nâng schema bằng cách chỉ sửa `schemaVersion = 2`** trong khi các field chưa đổi. Mọi biến đổi dữ liệu cần có định nghĩa, test và rollback. Ngược lại, nếu gặp file **schemaVersion cao hơn app hiện tại**, đó là trường hợp **không tương thích phiên bản**, không được mặc định coi là corrupt hoặc âm thầm xóa tiến trình.

### 10.2. Bẫy checksum khi migration

Nếu migration thay payload, **checksum cũ không còn đúng**. Không được chỉ sửa payload JSON trong envelope và giữ hash cũ. Quy trình đúng: đọc/validate bản cũ → migrate → serialize payload mới → tính hash mới → ghi temp mới → commit theo chính sách.

## 11. Nhiều slot, cloud sync và tiến trình xung đột

### 11.1. Nhiều slot

Với 3 slot, mỗi slot có tập file riêng:

```text
Saves/
├── slot-0.json
├── slot-0.json.bak
├── slot-1.json
├── slot-1.json.bak
├── slot-2.json
└── slot-2.json.bak
```

**Không dùng chỉ một `.bak` dùng chung cho mọi slot.** Đầu vào `slotId` phải được kiểm tra trong phạm vi `0..2` (hoặc danh sách được cấp quyền) trước khi xây path. Trong game có profile/account, thêm ID profile được quản lý ổn định, không ghép trực tiếp đường dẫn từ text người dùng.

### 11.2. Cloud sync không phải lựa chọn “file mới nhất” đơn giản

Thiết bị A và B có thể offline:

| Thiết bị | Tiến trình | Thời điểm thiết bị tự báo |
| --- | --- | --- |
| A | Level 8, 900 coins | 20:00 |
| B | Level 9, 700 coins | 19:50 |

Nếu đồng hồ A chạy nhanh, chọn **timestamp cao nhất** có thể làm mất Level 9 của B. Nếu tiền/đồ đã tiêu trên B, **merge coin bằng max** cũng có thể tạo tài sản bất hợp lệ.

Giải pháp tùy trò chơi:

- **Version/revision do server quản lý** hoặc sequence có thứ tự đáng tin cậy.
- Detect **conflict** và đưa người chơi chọn slot/progress (có preview rõ).
- Merge **theo luật nghiệp vụ** chỉ với dữ liệu thực sự có tính hợp nhất, ví dụ achievements “đã mở khóa”; không áp generic merge cho currency/inventory.
- Giữ backup **của mỗi nhánh** trong giai đoạn giải quyết xung đột.

Checksum local không giải quyết cloud conflicts. Một file hợp lệ SHA-256 vẫn có thể chứa trạng thái cũ hoặc trái quy tắc kinh tế game.

### 11.3. Khi backup bị ghi đè qua nhiều lần lưu

Với thiết kế giữ **một** bản backup, sau mỗi save thành công backup thường là **primary của lần trước**. Nếu logic game ghi một trạng thái sai nhưng vẫn qua Validator, rồi autosave thêm nhiều lần, bản tốt trước lỗi có thể bị loại khỏi vòng backup.

Đối với game dài hoặc nhiều giờ chơi, cân nhắc thêm:

- **Checkpoint rotation** (3–5 bản gần nhất có giới hạn dung lượng).
- **Save metadata**: build version, checkpoint name, sequence, hash và thời điểm.
- **Retention policy** phù hợp thời lượng chơi và bộ nhớ thiết bị.
- **Explicit manual save slots** bên cạnh autosave, để người chơi có đường lùi.

Không dùng **một checksum** thay thế cho **lịch sử backup**.

## 12. Bảng kiểm thử lỗi có chủ đích

Đừng chỉ test một save thành công. Một hệ save đáng tin cần **fault injection**: cho phép chủ động dừng hoặc làm lỗi từng giai đoạn trong **test build**, không làm trên dữ liệu thật của người chơi.

| Thử nghiệm | Cách tạo điều kiện trong test | Kết quả kỳ vọng |
| --- | --- | --- |
| **A. Save mới lần đầu** | Chưa có primary/backup, snapshot hợp lệ. | Temp ghi/validate, move thành primary, load thành công; chưa bắt buộc có backup. |
| **B. Lỗi giữa lúc ghi temp** | Dừng tiến trình hoặc giả lập exception khi viết temp. | Primary cũ còn nguyên; không báo thành công. |
| **C. Ghi temp xong nhưng chưa commit** | Inject failure trước `File.Replace`. | Primary cũ được ưu tiên; temp dù có checksum vẫn chưa mặc nhiên được load. |
| **D. Replace thành công** | Save phiên bản B sau primary A hợp lệ. | Primary B và backup A có thể đọc/validate. |
| **E. Primary bị cắt/corrupt** | Sửa byte/cắt đuôi primary trong **bản test**. | Detect hash/JSON/schema lỗi, fallback backup, không overwrite backup. |
| **F. Backup corrupt, primary tốt** | Sửa byte backup. | Load primary; báo backup không dùng được nếu kiểm backup. |
| **G. Cả hai corrupt** | Làm hỏng primary và backup. | Không auto-newgame/auto-save; cho phép recovery khác hoặc slot mới. |
| **H. Thiếu quyền ghi** | Dùng folder test không writable theo môi trường. | Báo I/O failure; primary tốt không bị xóa. |
| **I. Hết dung lượng** | Test trên thiết bị/sandbox giả lập disk full. | Không báo Saved; primary cũ vẫn hợp lệ khi khả năng FS cho phép. |
| **J. Platform không hỗ trợ Replace** | Chạy trên target thực hoặc adapter thử ném NotSupported. | Commit bị chặn, không dùng Delete+Move phá primary. |
| **K. Hai Save liên tiếp** | Manual + autosave cùng lúc. | Coordinator serialize/coalesce; không ghi temp đồng thời. |
| **L. Schema cũ** | Save v1 từ build cũ đưa vào build v2. | Migration có kiểm tra, giữ backup trước commit. |
| **M. Tọa độ/coin sai** | JSON hợp lệ với coin âm, position NaN/ngoài map. | Validation từ chối; không áp vào gameplay. |
| **N. Mobile suspend/kill** | Background/kill tại checkpoint nhiều thời điểm. | Sau restart chọn primary/backup hợp lệ theo chính sách. |
| **O. Cloud conflict** | Hai thiết bị offline tiến triển khác nhau. | Phát hiện xung đột, không silently overwrite chỉ bằng timestamp. |

**Mỗi thử nghiệm cần ghi lại** file nào tồn tại, checksum PASS/FAIL, schema, nguồn load (Primary/Backup/None), trạng thái Save call và thời điểm fault. Không thực hiện phá hỏng bằng byte editor trên dữ liệu tiến trình thật của người chơi; dùng **test profile/slot riêng**.

### 12.1. Tại sao “tôi không tái hiện được crash” chưa đủ?

Một lần test bình thường chưa chạm thời điểm sau khi file cũ bị mở truncate hoặc giữa `File.Replace`. Hãy mô phỏng lỗi ở **ranh giới từng pha**. Với các sự kiện như mất điện thật, không phải mọi cách injection trong Editor mô phỏng được thiết bị lưu; vẫn cần kiểm thử nền tảng và nêu giới hạn của bảo đảm.

## 13. Hiệu năng, UX và quyền riêng tư

### 13.1. Save trên main thread có thể gây giật

Nếu payload chỉ vài KB và lưu ở checkpoint thưa, code đồng bộ đơn giản có thể đủ. Khi save có nhiều entity/quest/map state, serialize, hash, ghi/flush và thay file có thể tạo **spike** trên main thread.

Gợi ý xử lý theo mức độ:

1. **Snapshot Unity state trên main thread** trong thời gian ngắn, không kéo dài qua nhiều frame nếu state có thể đổi.
2. Chuyển DTO sang lớp dữ liệu chỉ chứa giá trị đơn giản, không chứa `UnityEngine.Object`.
3. Với payload lớn, đưa serialize/hash/I/O sang worker có **một hàng đợi theo slot**, đảm bảo không dùng Unity API không thread-safe ở worker.
4. Khi app suspend, hạn chế dựa vào job chưa hoàn thành; có chiến lược checkpoint kịp thời và cảnh báo nếu Save chưa commit.
5. Đo p95/p99 frame time, CPU, thời gian `Serialize / WriteTemp / Flush / Replace` và dung lượng tệp.

**Không hứa autosave “đã xong” khi mới enqueue**. UI có thể hiển thị “Đang lưu…” khi yêu cầu được nhận, và chỉ hiển thị “Đã lưu” sau khi nhận **commit success**. Nếu flush/commit thất bại, hiển thị trạng thái rõ và giữ biểu tượng chưa hoàn tất theo thiết kế.

### 13.2. Giới hạn dung lượng và chi phí flash

Ghi snapshot 10 MB mỗi 0,5 giây là quá mức cho nhiều game mobile, đồng thời tăng chi phí serialize/GC/I/O. Có thể:

- Chỉ lưu ở checkpoint hoặc định kỳ hợp lý.
- Lưu **state tối thiểu cần khôi phục**, không lưu cache/texture/mesh/derived data.
- Nén payload nếu có bằng chứng dung lượng thực sự là vấn đề, đồng thời tính CPU, memory và việc checksum áp trên dữ liệu **trước hay sau nén**.
- Dùng journal/delta log **nếu** game thật sự cần; phương án này phức tạp hơn snapshot+backup, cần test crash recovery riêng.

### 13.3. Dữ liệu người chơi

Không đưa token đăng nhập, mật khẩu, dữ liệu nhạy cảm không cần thiết vào save JSON. `JsonUtility.ToJson` và SHA-256 **không mã hóa thông tin**; người có quyền đọc local files có thể xem nội dung. Nếu phải lưu dữ liệu nhạy cảm, dùng storage/keystore hoặc API bảo mật phù hợp nền tảng và phạm vi dữ liệu. Những quy tắc server authority cho tiền/đồ không thể được thay bằng một checksum client-side.

## 14. Bài thực hành: cứu save khi game bị đóng đột ngột

**Bối cảnh giả định:** Game Unity `ForestRunner` có một slot chơi, lưu dữ liệu `levelId`, `coins`, `health` và vị trí Player. Build phát hành trên **PC và Android**, dùng `Application.persistentDataPath`. Đội muốn người chơi không mất toàn bộ tiến trình nếu app bị kill ở lúc autosave.

**Trạng thái ban đầu:** Primary A hợp lệ lưu `level.forest_03`, `coins = 140`, `health = 80`; Backup cũ hơn lưu `level.forest_02`, `coins = 90`, `health = 100`. Game vừa đạt checkpoint mới: Snapshot B chứa `level.forest_04`, `coins = 175`, `health = 60`.

**Các sự kiện test tách biệt:** Mỗi test **khởi tạo lại** từ trạng thái ban đầu trên, không nối tiếp kết quả của test trước.

| Test | Sự kiện giả định | Trạng thái mong đợi |
| --- | --- | --- |
| **T1** | Game dừng khi `save.tmp` mới ghi một nửa. | Primary A còn nguyên, Backup cũ còn nguyên; không commit B. |
| **T2** | Temp B đã ghi và validate nhưng app dừng **trước Replace**. | Primary A vẫn là bản đã commit; Temp B chưa mặc định được công nhận. |
| **T3** | Replace B thành công với backup A. | Primary B là bản chính, backup là A theo semantics hỗ trợ. |
| **T4** | Sau T3, primary B bị hỏng byte khi lưu trên thiết bị. | TryLoad fallback backup A; không tự ghi đè A bằng B hỏng. |
| **T5** | Primary A bị hỏng trong khi backup cũ vẫn tốt, rồi game nhận yêu cầu Save B. | TrySave phải **từ chối commit** cho tới khi recovery được xử lý, không làm hỏng backup tốt. |

### Yêu cầu

1. Vẽ sơ đồ ghi temp, flush, readback, commit và tạo backup cho `slot-0`. Giải thích tại sao **ghi thẳng lên primary** là không an toàn.
2. Với năm test T1–T5, nêu **bản nào được load** và bản nào cần giữ lại để cứu hộ. Vì sao không tự tin cậy file `.tmp` ở T2?
3. Thiết kế envelope có `formatVersion`, `createdUtc`, `payloadJson` và `payloadSha256`; mô tả thứ tự validate.
4. Nếu file có JSON hợp lệ nhưng `coins = -50`, tại sao không được apply? Nếu người chơi cố ý sửa coins và tính lại checksum, SHA-256 có bảo đảm chống cheat không?
5. Giải thích **khác nhau giữa atomic replacement và durability sau mất điện**.
6. Thiết kế UI khi load từ backup: thông báo thế nào, có tự restore không, khi nào được autosave lại?
7. Đề xuất cách migrate save v1→v2 khi thêm field `difficulty` và đổi cách đặt `levelId`. Cần làm gì với checksum/backup?
8. Xây test matrix ít nhất **tám trường hợp** gồm disk full, app kill trên Android, quyền ghi, corruption, backup, save trùng thời điểm, schema version và cloud sync.

### Gợi ý tự đối chiếu

- T1, T2 → Load **Primary A**; Temp B chưa commit dù checksum T2 có thể đúng. T3 → Load **B**, backup **A**. T4 → fallback **A**. T5 → **chặn Save B**; backup cũ vẫn giữ để phục hồi.
- Checksum xác nhận payload không bị thay đổi ngoài ý muốn nhưng không phải chữ ký/xác thực; JSON hợp lệ với coins âm vẫn cần business validation.
- `File.Replace`/rename có thể giúp tránh file chính bị ghi dở trên file system hỗ trợ, nhưng không bảo đảm toàn bộ dữ liệu đã bền trên flash khi mất điện.
- Với save v2, parse v1 theo schema cũ, chuyển trong RAM, validate v2, tạo **hash mới**, ghi temp mới và commit; giữ đường rollback.
- Không auto-overwrite save khi fallback; người chơi cần có lựa chọn phục hồi rõ hoặc chính sách đã được công bố; không báo “Saved” trước commit.

## 15. Checklist trước khi phát hành hệ lưu tiến trình

- [ ] Chọn `Application.persistentDataPath` và xác minh quyền ghi/hành vi FS trên mọi nền tảng dự kiến.
- [ ] Game state được snapshot vào DTO thuần, không serialize bừa GameObject/MonoBehaviour.
- [ ] Có `formatVersion` và `schemaVersion` độc lập, cùng validator theo luật game.
- [ ] Payload có checksum để phát hiện lỗi ngẫu nhiên; không nhầm checksum với chống cheat.
- [ ] Ghi **temp cùng thư mục**, flush/close, **readback** và validate trước commit.
- [ ] Không truncate primary; không Delete+Move nếu mục tiêu là atomic replacement.
- [ ] Primary cũ được xác minh trước khi tạo backup mới; không làm mất backup tốt bằng primary hỏng.
- [ ] Commit lỗi thì không báo Save thành công, giữ bản cũ và lưu thông tin lỗi phù hợp.
- [ ] Có đúng **một writer mỗi slot**, không để autosave/manual/scene unload ghi chồng nhau.
- [ ] Load theo thứ tự Primary → Backup; temp chưa commit không tự được công nhận.
- [ ] Recovery kiểm tra backup, không xóa dữ liệu có thể còn cứu được; có trạng thái UI và đường hồi phục rõ.
- [ ] Migration từ schema cũ được thử trên save của bản release cũ; không sửa version suông.
- [ ] Slot ID/path được whitelist, không ghép path từ input không tin cậy.
- [ ] Save lifecycle hợp lý với checkpoint, pause, mobile suspend/kill và scene loading.
- [ ] Có test fault injection cho temp, replace, disk full, quyền ghi, corruption, schema và cả primary+backup hỏng.
- [ ] Có test PC/Android player build, ghi thời gian serialize/flush/commit và kiểm tra frame spikes.
- [ ] Có chính sách cloud conflict, retention/backup và data privacy phù hợp sản phẩm.

**Ghi nhớ:** Hệ save an toàn không phải chỉ có `JsonUtility.ToJson` và `File.WriteAllText`. Cần một **snapshot hợp lệ**, **temporary file được ghi và kiểm tra**, **commit không phá bản chính**, **backup đủ tin cậy** và **recovery có điều kiện**. Bất kỳ lỗi ghi, thay file hay đọc dữ liệu nào cũng phải được báo thật; tiến trình người chơi quan trọng hơn việc hiển thị biểu tượng “Đã lưu” quá sớm.

## Tài liệu tham khảo chính thức

- [Unity Scripting API — Application.persistentDataPath](https://docs.unity3d.com/ScriptReference/Application-persistentDataPath.html): vị trí lưu dữ liệu theo nền tảng.
- [Unity Scripting API — JsonUtility](https://docs.unity3d.com/ScriptReference/JsonUtility.html): `ToJson`, `FromJson` và giới hạn serialization.
- [Unity Manual — Script serialization](https://docs.unity3d.com/Manual/script-serialization.html): field types được Unity serialization hỗ trợ.
- [Unity Scripting API — MonoBehaviour.OnApplicationPause](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnApplicationPause.html): xử lý ứng dụng được đưa vào nền.
- [Unity Scripting API — MonoBehaviour.OnApplicationQuit](https://docs.unity3d.com/ScriptReference/MonoBehaviour.OnApplicationQuit.html): các giới hạn khi ứng dụng đóng.
- [Microsoft .NET — File.Replace](https://learn.microsoft.com/dotnet/api/system.io.file.replace): thay file đích và tạo backup khi runtime/FS hỗ trợ.
- [Microsoft .NET — File.Move](https://learn.microsoft.com/dotnet/api/system.io.file.move): di chuyển/đổi tên file với lưu ý về destination.
- [Microsoft .NET — FileStream.Flush](https://learn.microsoft.com/dotnet/api/system.io.filestream.flush): flush dữ liệu và phụ thuộc nền tảng.
- [Microsoft .NET — SHA256](https://learn.microsoft.com/dotnet/api/system.security.cryptography.sha256): tính checksum cho dữ liệu đã serialize.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU, memory và frame time trong player build.

> Các API file system, atomic rename, `File.Replace`, `Flush(true)`, WebGL/console storage và vòng đời ứng dụng có khác biệt quan trọng theo Unity version và OS. Trước khi phát hành, thử **các tình huống lỗi thực sự trên target platform** và dùng API lưu được nền tảng bảo đảm; không tự tuyên bố một hàm ghi file C# có thể bảo vệ dữ liệu khỏi mọi kiểu mất điện hoặc hỏng thiết bị.
