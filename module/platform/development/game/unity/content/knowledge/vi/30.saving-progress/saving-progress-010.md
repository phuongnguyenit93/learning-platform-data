# Kiểm thử thoát đột ngột, mất quyền truy cập và thiếu dung lượng

Một hệ thống lưu tiến trình trong **Unity** có thể hoạt động hoàn hảo khi người chơi bấm “Lưu”, nhưng vẫn làm mất dữ liệu nếu ứng dụng bị hệ điều hành kết thúc đúng lúc đang ghi, thư mục lưu không còn truy cập được hoặc ổ đĩa hết chỗ. Vì vậy, kiểm thử save game không chỉ là xác nhận `File.WriteAllText` chạy không báo lỗi: cần kiểm tra **bản lưu nào còn khôi phục được**, **người chơi nhận thông báo gì** và **lần thử lại có ghi đè dữ liệu tốt hay không**.

Bài thuộc chương **Lưu tiến trình** của module GAME_UNITY. Các ví dụ dùng C#, `MonoBehaviour`, `JsonUtility` và `Application.persistentDataPath`; có thể áp dụng khi lưu checkpoint, inventory, nhiệm vụ hoặc trạng thái cần tồn tại qua lần mở game tiếp theo. Trọng tâm là **kịch bản sự cố và kiểm chứng khả năng phục hồi**, không phải tối ưu định dạng JSON hay xây dựng hệ thống cloud save hoàn chỉnh.

## 1. Xác định hợp đồng dữ liệu trước khi thử phá luồng lưu

Giả sử game có scene `Forest` và `Dungeon`. Một slot lưu chứa:

```json
{
  "schemaVersion": 1,
  "levelId": "forest",
  "checkpointId": "camp_a",
  "coins": 85
}
```

Tại checkpoint tiếp theo, số tiền tăng lên **100**. Người chơi bấm Save, nhưng tiến trình bị kết thúc giữa chừng. **Kết quả chấp nhận được** phải được định nghĩa trước khi kiểm thử:

- Nếu bản **85 coins** là bản lưu tốt gần nhất, một sự cố trước khi commit bản mới không được phá hỏng bản 85.
- Nếu commit **100 coins** đã hoàn tất bền vững, khởi động lại nên đọc được bản 100.
- Trong các vùng thời gian không thể bảo đảm do hệ điều hành/filesystem, sau khi khôi phục phải tìm được **một bản đã xác thực** theo chính sách sản phẩm; không tự hợp thức hóa JSON ghi dở.
- Nếu cả hai bản đều không thể đọc, game phải thông báo rõ, không âm thầm tạo save mới rồi **ghi đè slot cũ**.
- Không hiển thị “Đã lưu” chỉ vì đã bắt đầu ghi. Chỉ hiển thị sau khi thao tác commit và các kiểm tra cần thiết báo thành công; ngay cả vậy, không thể hứa chống mất điện tuyệt đối trên mọi thiết bị.

Đây là những **bất biến** quan trọng hơn việc file có đúng tên `slot-01.json` hay không. Kiểm thử cần quan sát cả **độ đúng nội dung** lẫn **phản hồi của UI**.

### 1.1. Phân biệt ba nhóm lỗi

| Tình huống | Ví dụ | Đặc điểm phải kiểm tra |
| --- | --- | --- |
| **Thoát đột ngột** | OS kill, crash, mất điện, force-stop khi đang ghi | Không có cơ hội chắc chắn chạy `OnApplicationQuit`/`finally` |
| **Mất quyền truy cập** | Thư mục đọc được nhưng không ghi được; sandbox sai; file bị khóa | Lệnh đọc/ghi/move/replace có thể phát sinh exception khác nhau |
| **Thiếu dung lượng/quota** | Ghi file tạm thất bại, backup không tạo được, cloud quota đầy | Có thể còn đủ chỗ ghi ít byte nhưng không đủ để tạo bản sao hay commit |

Một thông báo lỗi kiểu “Lưu thất bại” có thể dùng cho cả ba ở mức UI, nhưng **log kỹ thuật và cách phục hồi** phải phân biệt nguyên nhân khi có thể. Không phụ thuộc cứng vào một mã lỗi `IOException.HResult` duy nhất vì nền tảng và runtime có thể báo khác nhau.

## 2. Điểm commit và cửa sổ lỗi

Không nên ghi trực tiếp vào bản lưu chính đang tốt rồi mong ứng dụng luôn hoàn thành. Một chiến lược phổ biến trên các nền tảng file system có hỗ trợ là:

```text
Gameplay state
     │ tạo DTO và kiểm tra điều kiện
     ▼
Serialize JSON trong bộ nhớ
     │
     ▼
Ghi slot-01.tmp  ──► đọc lại/kiểm tra file tạm
     │
     ▼
Thay slot-01.json bằng bản tạm
     │ đồng thời duy trì slot-01.bak theo API phù hợp
     ▼
Báo save thành công
```

**Một nguyên tắc:** trước bước commit, file chính đang tốt **không được bị sửa trực tiếp**. File tạm và file backup phải nằm trong vùng lưu do ứng dụng sở hữu; nếu có thể, nằm trên cùng volume với file chính để tránh thay thế qua nhiều filesystem. API `File.Replace` chỉ có ở các runtime/nền tảng hỗ trợ và **không mặc nhiên bảo đảm tính nguyên tử hay độ bền khi mất điện trên mọi thiết bị**. Cần kiểm tra semantics của filesystem, đồng bộ dữ liệu xuống thiết bị lưu trữ và cơ chế backup theo nền tảng đích.

### 2.1. Bảng mốc lỗi cần tiêm thử

| Thời điểm sự cố | Tệp có thể còn lại | Kỳ vọng khi khởi động lại |
| --- | --- | --- |
| Trước khi tạo file tạm | Main cũ | Nạp bản cũ |
| Trong lúc ghi `.tmp` | Main cũ, temp thiếu dữ liệu | Không nạp temp lỗi thay cho main |
| Sau khi ghi temp nhưng trước khi xác minh | Main cũ, temp chưa được chấp nhận | Nạp main cũ; temp không tự trở thành tiến trình mới |
| Sau xác minh, trước commit | Main cũ, temp hợp lệ | Theo chính sách: dùng main; chỉ phục hồi temp nếu quy trình có kiểm chứng riêng |
| Đang thay main | Main mới/cũ hoặc backup, tùy filesystem | Phải tìm bản hợp lệ; không đoán trạng thái khi chưa kiểm tra nền tảng |
| Sau commit nhưng trước thông báo UI | Main mới hoặc trạng thái chưa được xác nhận sau crash | Khởi động lại rồi kiểm tra phiên bản và giá trị thực tế |
| Main hỏng, backup tốt | Main không parse được, backup hợp lệ | Đề xuất khôi phục backup, không tự xóa main trước khi người chơi biết |
| Main và backup đều lỗi | Không có bản hợp lệ | Hiển thị lỗi/khôi phục từ cloud hoặc tạo game mới theo lựa chọn |

**File tồn tại không có nghĩa file đúng.** Kiểm tra `schemaVersion`, các trường bắt buộc, khoảng giá trị, ID scene/checkpoint hợp lệ và dung lượng tối đa trước khi áp dữ liệu lên `GameObject`. Việc đọc được JSON hợp lệ về cú pháp vẫn chưa bảo đảm tiến trình gameplay hợp lệ.

## 3. Ví dụ C#: lưu qua file tạm và có điểm tiêm lỗi

Ví dụ dưới đây nhằm cho thấy một ranh giới kiểm thử rõ ràng. Nó sử dụng `ISaveFiles` để thao tác đĩa **có thể thay bằng bản giả** trong test, thay vì yêu cầu test phải thật sự làm đầy ổ cứng hoặc thay quyền thư mục hệ thống. Phần xử lý game state/scene vẫn do hệ thống gameplay riêng đảm nhiệm.

### 3.1. DTO và hợp đồng file I/O

Tạo `SaveSlotData.cs`:

```csharp
using System;

[Serializable]
public sealed class SaveSlotData
{
    public int schemaVersion;
    public string levelId;
    public string checkpointId;
    public int coins;
}
```

Tạo `ISaveFiles.cs` và implementation cho môi trường có file system:

```csharp
using System.IO;
using System.Text;

public interface ISaveFiles
{
    void EnsureDirectory(string path);
    void WriteText(string path, string text);
    string ReadText(string path);
    long GetLength(string path);
    bool Exists(string path);
    void Move(string source, string target);
    void ReplaceWithBackup(string temp, string main, string backup);
}

public sealed class SystemSaveFiles : ISaveFiles
{
    public void EnsureDirectory(string path) =>
        Directory.CreateDirectory(path);

    public void WriteText(string path, string text) =>
        File.WriteAllText(path, text, new UTF8Encoding(false));

    public string ReadText(string path) =>
        File.ReadAllText(path, Encoding.UTF8);

    public long GetLength(string path) =>
        new FileInfo(path).Length;

    public bool Exists(string path) => File.Exists(path);

    public void Move(string source, string target) =>
        File.Move(source, target);

    public void ReplaceWithBackup(
        string temp, string main, string backup) =>
        File.Replace(temp, main, backup);
}
```

`File.Replace` thay file chính bằng file tạm và có tham số tạo backup của đích cũ **khi runtime và hệ thống lưu trữ hỗ trợ**. Nếu API báo không hỗ trợ, game nên đi theo **nhánh adapter lưu riêng cho nền tảng**, không âm thầm xóa main rồi rename temp vì có thể tạo khoảng thời gian không còn bản lưu chính hợp lệ.

`Application.persistentDataPath` là đường dẫn vùng dữ liệu ứng dụng mà Unity cung cấp theo nền tảng. **Không dùng** `Application.dataPath` để lưu tiến trình người chơi hoặc ghi vào asset trong `Resources`. Tuy nhiên, `persistentDataPath` không bảo đảm người dùng luôn có quyền ghi, còn dung lượng, chính sách gỡ ứng dụng và cách truy cập khác nhau giữa Windows, Android, iOS, WebGL hoặc console.

### 3.2. SaveStore với ghi, đọc và phục hồi có kiểm tra

Tạo `SaveStore.cs`:

```csharp
using System;
using System.IO;
using UnityEngine;

public enum SaveWriteResult
{
    Saved,
    InvalidData,
    VerifyFailed,
    AccessDenied,
    IoFailure,
    Unsupported
}

public enum SaveReadResult
{
    Primary,
    Backup,
    Missing,
    Corrupt,
    AccessDenied,
    IoFailure,
    Unsupported
}

public sealed class SaveStore
{
    private const int CurrentSchema = 1;
    private const long MaxFileBytes = 1024 * 1024;

    private readonly ISaveFiles files;
    private readonly string root;

    private string MainPath => Path.Combine(root, "slot-01.json");
    private string TempPath => Path.Combine(root, "slot-01.tmp");
    private string BackupPath => Path.Combine(root, "slot-01.bak");

    public SaveStore(string directory, ISaveFiles files)
    {
        root = directory ??
            throw new ArgumentNullException(nameof(directory));
        this.files = files ??
            throw new ArgumentNullException(nameof(files));
    }

    public SaveWriteResult Save(SaveSlotData data)
    {
        if (!IsValid(data))
            return SaveWriteResult.InvalidData;

        try
        {
            // Không ghi thẳng vào file chính đang tốt.
            files.EnsureDirectory(root);
            string json = JsonUtility.ToJson(data);

            files.WriteText(TempPath, json);

            // Xác nhận dữ liệu vừa viết là dữ liệu dự kiến.
            string roundTrip = files.ReadText(TempPath);
            if (!string.Equals(json, roundTrip, StringComparison.Ordinal)
                || !TryParse(roundTrip, out _))
            {
                return SaveWriteResult.VerifyFailed;
            }

            if (files.Exists(MainPath))
                files.ReplaceWithBackup(TempPath, MainPath, BackupPath);
            else
                files.Move(TempPath, MainPath);

            return SaveWriteResult.Saved;
        }
        catch (UnauthorizedAccessException)
        {
            return SaveWriteResult.AccessDenied;
        }
        catch (NotSupportedException)
        {
            return SaveWriteResult.Unsupported;
        }
        catch (IOException)
        {
            return SaveWriteResult.IoFailure;
        }
    }

    public SaveReadResult Load(out SaveSlotData data)
    {
        data = null;

        try
        {
            bool primaryPresent;
            if (TryReadValidated(MainPath, out data, out primaryPresent))
                return SaveReadResult.Primary;

            bool backupPresent;
            if (TryReadValidated(
                BackupPath, out data, out backupPresent))
                return SaveReadResult.Backup;

            return primaryPresent || backupPresent
                ? SaveReadResult.Corrupt
                : SaveReadResult.Missing;
        }
        catch (UnauthorizedAccessException)
        {
            data = null;
            return SaveReadResult.AccessDenied;
        }
        catch (NotSupportedException)
        {
            data = null;
            return SaveReadResult.Unsupported;
        }
        catch (IOException)
        {
            data = null;
            return SaveReadResult.IoFailure;
        }
    }

    private bool TryReadValidated(
        string path, out SaveSlotData data, out bool present)
    {
        data = null;
        present = true;

        try
        {
            // Giới hạn trước khi đọc một JSON quá lớn vào RAM.
            if (files.GetLength(path) > MaxFileBytes)
                return false;

            return TryParse(files.ReadText(path), out data);
        }
        catch (FileNotFoundException)
        {
            present = false;
            return false;
        }
        catch (DirectoryNotFoundException)
        {
            present = false;
            return false;
        }
    }

    private static bool TryParse(
        string json, out SaveSlotData data)
    {
        data = null;

        if (string.IsNullOrEmpty(json))
            return false;

        try
        {
            SaveSlotData candidate =
                JsonUtility.FromJson<SaveSlotData>(json);

            if (!IsValid(candidate))
                return false;

            data = candidate;
            return true;
        }
        catch (ArgumentException)
        {
            return false;
        }
    }

    private static bool IsValid(SaveSlotData value)
    {
        return value != null &&
            value.schemaVersion == CurrentSchema &&
            !string.IsNullOrWhiteSpace(value.levelId) &&
            !string.IsNullOrWhiteSpace(value.checkpointId) &&
            value.coins >= 0 &&
            value.coins <= 1_000_000;
    }
}
```

Trong scene bootstrap hoặc service lưu của game:

```csharp
var store = new SaveStore(
    Application.persistentDataPath, new SystemSaveFiles());

SaveWriteResult writeResult = store.Save(new SaveSlotData
{
    schemaVersion = 1,
    levelId = "forest",
    checkpointId = "camp_a",
    coins = 100
});

if (writeResult != SaveWriteResult.Saved)
{
    // Hiển thị lỗi và lựa chọn thử lại, không ghi đè save cũ.
    Debug.LogWarning("Không lưu được: " + writeResult);
}

SaveReadResult readResult = store.Load(out SaveSlotData loaded);

if (readResult == SaveReadResult.Primary)
{
    // Kiểm tra ID bằng catalog của game trước khi load scene.
}
else if (readResult == SaveReadResult.Backup)
{
    // Báo bản lưu chính lỗi và cho người chơi chọn phục hồi.
}
```

### 3.3. Những bảo đảm và giới hạn của ví dụ

**Điều ví dụ làm được:**

- File chính không bị ghi trực tiếp khi đang lưu.
- Có **temp** để kiểm tra kết quả và có **backup** từ thao tác replace được hỗ trợ.
- Khi nạp, chỉ trả một DTO có schema/phạm vi hợp lệ; **backup được báo bằng trạng thái riêng**, không tự ghi đè main lỗi.
- Có interface để mô phỏng lỗi I/O, không cần gây lỗi thật trên ổ đĩa người dùng.
- Hạn chế đọc file vượt quá 1 MiB trong ví dụ, nhằm giảm rủi ro đầu vào ngoài dự kiến.

**Điều ví dụ chưa bảo đảm:**

- `File.Replace` có mặt, hoạt động nguyên tử và bền sau mất điện trên **mọi** Unity player/platform. Cần adapter riêng hoặc API lưu chính thức trên nền tảng không tương thích; nên thử trực tiếp trên build đích.
- Bản lưu đã được flush tới **thiết bị lưu trữ vật lý** trước khi trả thành công. `WriteAllText` và kiểm tra đọc lại không phải cam kết độ bền khi mất điện; hệ thống production có thể cần chiến lược flush/sync, journal hoặc API nền tảng phù hợp.
- Nhiều lần `Save()` được gọi **đồng thời**. Cần serialize các yêu cầu ghi theo slot; nếu hai tác vụ dùng cùng `.tmp` và `.bak`, chúng có thể phá nhau.
- Một file JSON có cú pháp đúng nhưng `levelId` không tồn tại trong build. Khi khôi phục phải tra **level/checkpoint ID trong catalog**; thêm schema migration cho các phiên bản cũ.
- Phân loại chắc chắn lý do `IOException` là **hết dung lượng**. Nó còn có thể do thiết bị bị tháo, file bị khóa, đường dẫn sai hoặc lỗi filesystem. Ghi log an toàn và suy luận nguyên nhân từ thông tin nền tảng, không từ một exception chung.
- Mọi kiểu từ chối truy cập đều ném `UnauthorizedAccessException`; SDK và nền tảng có thể trả mã lỗi hoặc exception khác. Nhánh production cần bao quát đường lỗi thực tế sau khi kiểm thử.

**Đặc biệt:** `File.Exists` có thể trả `false` trong một số lỗi truy cập thay vì ném exception. Ví dụ minh họa bước phân nhánh commit; bản production nên xử lý riêng vấn đề quyền truy cập trước khi coi “chưa có main” là “được phép tạo slot mới”. Khi có nghi ngờ, **không tự xóa hay ghi đè file cũ**.

## 4. Tiêm lỗi có kiểm soát, không phá dung lượng hoặc quyền hệ thống

### 4.1. Bản giả của storage để mô phỏng chính xác bước thất bại

Vì `SaveStore` phụ thuộc `ISaveFiles`, một test có thể bọc adapter hiện tại và ném lỗi ở bước xác định:

```csharp
using System;
using System.IO;

public sealed class FaultInjectingFiles : ISaveFiles
{
    private readonly ISaveFiles inner;

    public string FailStep { get; set; }
    public bool DenyAccess { get; set; }

    public FaultInjectingFiles(ISaveFiles inner)
    {
        this.inner = inner;
    }

    private void Fail(string step)
    {
        if (FailStep != step)
            return;

        if (DenyAccess)
            throw new UnauthorizedAccessException("Injected " + step);

        throw new IOException("Injected I/O failure at " + step);
    }

    public void EnsureDirectory(string p)
    {
        Fail("CreateDirectory");
        inner.EnsureDirectory(p);
    }

    public void WriteText(string p, string s)
    {
        Fail("WriteTemp");
        inner.WriteText(p, s);
    }

    public string ReadText(string p)
    {
        Fail("Read");
        return inner.ReadText(p);
    }

    public long GetLength(string p)
    {
        Fail("GetLength");
        return inner.GetLength(p);
    }

    public bool Exists(string p)
    {
        Fail("Exists");
        return inner.Exists(p);
    }

    public void Move(string from, string to)
    {
        Fail("FirstCommit");
        inner.Move(from, to);
    }

    public void ReplaceWithBackup(
        string temp, string main, string backup)
    {
        Fail("Replace");
        inner.ReplaceWithBackup(temp, main, backup);
    }
}
```

Ví dụ test có thể tạo **thư mục test riêng** (đừng lấy slot thật của người chơi), ghi một save tốt `coins = 85`, rồi thay adapter bằng `FaultInjectingFiles` với `FailStep = "WriteTemp"` hoặc `"Replace"`. Kỳ vọng `Save()` trả `IoFailure`; khi tạo lại `SaveStore` không tiêm lỗi và gọi `Load()`, bản **85** vẫn được đọc. Với `DenyAccess = true`, kết quả khi ghi là `AccessDenied`.

Ở ví dụ, `FailStep` chỉ mô phỏng **exception trước khi thao tác tương ứng thực hiện**, chưa mô phỏng việc đã ghi **một phần dữ liệu** hoặc mất điện **giữa syscall**. Để thử các cửa sổ đó, cần adapter biết ghi nửa file/điểm dừng riêng và kiểm thử crash trên thiết bị. Đừng nhầm một unit test giả lập exception với bằng chứng chống mất điện thật.

### 4.2. Test cases quan trọng

| Test | Cách tạo lỗi an toàn | Kỳ vọng |
| --- | --- | --- |
| Không thể tạo thư mục | Injector ở `CreateDirectory` | `AccessDenied`/I/O failure, không ghi đè main |
| Hết quota khi bắt đầu ghi | Injector `WriteTemp` ném `IOException` | Báo lỗi, slot cũ đọc được |
| Temp bị cắt giữa chừng | Adapter thử nghiệm ghi JSON chưa đủ byte, hoặc sửa riêng `.tmp` trong thư mục test | Temp không hợp lệ, không trở thành main |
| Ghi được nhưng không đọc xác minh | Injector `Read` | Không commit; main cũ giữ nguyên |
| Thất bại ngay trước commit | Injector `Replace` | Main cũ và backup không bị thay ngoài dự kiến |
| Bản main bị hỏng | Cố ý sửa file test chính, giữ backup hợp lệ | `Load()` trả `Backup`, không tự xóa main |
| Main và backup hỏng | Sửa cả hai file test | `Corrupt`, UI cung cấp lựa chọn an toàn |
| Lần chơi đầu, chưa có slot | Thư mục test mới | `Missing`, UI cho phép New Game |
| File quá lớn | Tạo fixture hơn 1 MiB ở đường dẫn test | Bị coi là dữ liệu không hợp lệ, không nạp vào gameplay |
| Hai save cùng lúc | Tạo yêu cầu A/B cố tình overlap trong test integration | Coordinator ghi tuần tự, kết quả có quy tắc rõ |

**Mẹo:** đừng xóa `.tmp` quá sớm khi kiểm tra thất bại; trong môi trường test nó có giá trị để chẩn đoán. Trong bản phát hành, có thể dọn temp cũ theo chính sách đã xác định **sau khi xác minh main/backup** và không cần khôi phục temp.

## 5. Thử thoát đột ngột trên bản build thật

### 5.1. Vì sao không chỉ test bằng nút Quit?

Khi người chơi bấm `Application.Quit()` hoặc dừng Play Mode, Unity có thể thực hiện luồng kết thúc có trật tự, tạo cơ hội gọi một số callback cleanup. Nhưng crash, hệ điều hành thu hồi bộ nhớ, force-stop hoặc mất điện có thể kết thúc tiến trình **mà không chạy `OnApplicationQuit`**, `finally` hoặc callback dự định. Trên mobile, `OnApplicationPause(true)`/`OnApplicationFocus(false)` cũng **không bảo đảm** mọi lần kết thúc đều gửi đủ và có thời gian ghi xong.

Vì vậy, đừng coi lưu khi thoát là biện pháp duy nhất. Lưu ở **checkpoint, hoàn thành màn, nhận phần thưởng quan trọng** theo chính sách gameplay; khi app tạm dừng có thể kích hoạt một lần save bổ sung, nhưng phải thiết kế ngân sách thời gian và xử lý lỗi.

### 5.2. Kịch bản kiểm thử crash có thể lặp lại

1. Trên **Development Build và profile test**, tạo bản lưu có định danh: `slot=01`, `checkpoint=camp_a`, `coins=85`; khởi động lại bình thường để xác nhận nó đọc đúng.
2. Trong test build, tạo **điểm dừng có điều khiển** ở các mốc: trước `WriteText`, sau khi ghi một phần `.tmp`, sau xác minh temp, trước replace và sau replace. Điểm dừng/marker chỉ dùng để phối hợp thử nghiệm; không chứa dữ liệu nhạy cảm.
3. Yêu cầu lưu `coins=100`; tại một mốc, **kết thúc đúng tiến trình test** bằng công cụ hệ điều hành hoặc thiết bị thử nghiệm. Không force-stop một ứng dụng thật đang lưu dữ liệu của người chơi.
4. Mở lại ứng dụng, chọn Continue. Ghi nhận `SaveReadResult`, HP/coins/level/checkpoint khôi phục, thời gian mở lại và thông báo UI.
5. Lặp lại từng cửa sổ lỗi, nhiều lần, trên nền tảng đích. Phân biệt kết quả khi **force-stop** với khả năng chống **mất điện thực sự**; hai hiện tượng không tương đương về thời điểm flush dữ liệu.
6. Thử khi chuyển scene `Forest → Dungeon`, khi UI loading đang hiện và ngay sau khi bấm Save, để phát hiện bug tương tác giữa `MonoBehaviour`, scene lifecycle và I/O.

Trên Android, một ví dụ thao tác dành riêng cho **gói build thử nghiệm** là:

```text
adb shell am force-stop com.example.testgame
```

Thay tên package bằng **application ID của bản test**, thực hiện khi log/marker cho biết đã tới bước mong muốn. Đây là cách mô phỏng tiến trình bị dừng đột ngột, **không giả lập mất điện hoàn toàn** và không thay thế kiểm tra tính nguyên tử của thao tác filesystem trên thiết bị. Với iOS/console, sử dụng công cụ test và quy trình mà nền tảng cho phép.

## 6. Mất quyền truy cập, thư mục sandbox và thiết bị không đủ chỗ

### 6.1. Test mất quyền theo hai lớp

**Unit/integration test:** dùng `FaultInjectingFiles` ném `UnauthorizedAccessException` ở `CreateDirectory`, `WriteTemp` hoặc `Replace`. Lợi ích là tái hiện đúng bước và đảm bảo UI xử lý status đúng mà không phải sửa quyền hệ thống.

**Test trên thiết bị:** dùng **thư mục riêng của test** hoặc cơ chế giả lập quyền/quota do môi trường cung cấp. Có thể thử thư mục read-only, tài khoản không có quyền truy cập, thiết bị lưu dữ liệu không khả dụng hoặc sandbox policy; **không thay quyền của thư mục hệ thống**, không thay ACL vùng dữ liệu của ứng dụng khác và không dùng slot thật của người chơi.

Cần phân biệt:

- Một số nền tảng giới hạn đường dẫn trong sandbox; app không nên xin quyền lưu trữ rộng chỉ để ghi file ở vùng **app-private** hợp lệ.
- Quyền **đọc** và quyền **ghi/replace** khác nhau: có thể Load thành công nhưng Save thất bại.
- File chính có thể đang bị ứng dụng khác/antivirus hoặc cơ chế đồng bộ giữ, dẫn tới `IOException` chứ không nhất thiết `UnauthorizedAccessException`.
- `File.Exists`/kiểm tra thư mục thành công không cam kết lệnh ghi tiếp theo sẽ thành công (*time-of-check/time-of-use*). Luôn xử lý lỗi tại chính thao tác ghi.

### 6.2. Test thiếu dung lượng/quota

Cách an toàn nhất khi phát triển là **tiêm lỗi tại WriteTemp hoặc Replace**. Khi muốn kiểm chứng thực tế trên thiết bị, dùng **quota hay volume test được giới hạn riêng**, emulator hoặc môi trường cô lập do nhóm kiểm soát. **Không làm đầy ổ hệ thống hoặc bộ nhớ của người dùng** để ép lỗi.

Các tình huống cần phân biệt:

1. Dung lượng bằng không ngay từ đầu: không tạo nổi temp.
2. Còn chỗ cho JSON mới, **không đủ chỗ cho backup/commit**: temp đã đúng nhưng commit thất bại.
3. Còn chỗ sau khi ghi, nhưng **hết dung lượng trong lần save tiếp theo**: cần xác nhận main trước đó vẫn hợp lệ.
4. Phương tiện lưu có quota hoặc đồng bộ cloud báo hết chỗ bằng **API/status riêng**, không nhất thiết là `IOException`.
5. Ổ đĩa hiện đủ chỗ nhưng bị tiến trình khác sử dụng trong lúc ghi: test phải dựa vào kết quả I/O, không dựa vào kiểm tra dung lượng trước đó.

**Phản hồi UX phù hợp:** thông báo chưa lưu được, tiến trình hiện tại trong RAM vẫn còn khi app chưa bị đóng, cho phép người chơi **giải phóng dung lượng/thử lại** và tránh rời scene với thông điệp đánh lừa “đã lưu”. Nếu app buộc đóng khi chưa lưu, hiển thị mức rủi ro rõ theo khả năng thiết kế; đừng tự dọn hay ghi đè save cũ để “sửa lỗi”.

## 7. Thiết kế hành vi khi đọc lỗi và giao diện phục hồi

Một game phát hành nên phân biệt ít nhất các trạng thái sau:

| Trạng thái | Hiển thị cho người chơi | Hành động đề xuất |
| --- | --- | --- |
| `Primary` | Tiếp tục bình thường | Load đúng level/checkpoint sau khi validate ID |
| `Backup` | Phát hiện bản lưu gần nhất không đọc được; có bản khôi phục | Cho xem/khôi phục backup, không overwrite âm thầm |
| `Missing` | Chưa có tiến trình của slot này | Cho New Game; không báo file lỗi |
| `Corrupt` | Không tìm được bản lưu hợp lệ | Cho thử bản cloud/khôi phục thủ công hoặc tạo game mới có xác nhận |
| `AccessDenied` | Không thể đọc/ghi vùng lưu | Gợi ý kiểm tra quyền/thiết bị, retry sau khi người chơi xử lý |
| `IoFailure` | Có sự cố bộ nhớ lưu trữ hoặc thao tác file | Retry có giới hạn, giữ trạng thái hiện tại, ghi chẩn đoán |
| `Unsupported` | Phương thức lưu không tương thích nền tảng | Dùng backend được hỗ trợ; đây thường là lỗi cấu hình build cần sửa |

Không tự ghi bản `NewGame` lên slot khi `Load()` trả `Corrupt` hoặc `AccessDenied`. Làm vậy có thể mất cơ hội khôi phục bản người chơi đã chơi hàng chục giờ.

Khi phát hiện backup hợp lệ, nên lưu **metadata an toàn** (schema, checkpoint, thời điểm save nếu có) để người chơi hiểu bản nào đang được mở. Không tin hoàn toàn vào trường timestamp bên trong JSON hay đồng hồ thiết bị như bằng chứng duy nhất nếu có đồng bộ giữa nhiều máy.

### 7.1. Đo và ghi log có ích cho QA

Mỗi ca thử nên ghi:

- **Mã test** và nền tảng: Editor/Windows Player/Android/iOS/Web, version Unity, cấu hình backend lưu.
- **Slot, schema và snapshot kỳ vọng:** level, checkpoint, coins; không cần ghi dữ liệu cá nhân của người chơi thật.
- **Điểm dừng tiêm lỗi:** `WriteTemp`, `ReadTemp`, `Replace`, `LoadPrimary`...
- **Kết quả lệnh:** status trả về, loại exception/OS status nếu có, nhưng **không ghi toàn bộ save chứa dữ liệu nhạy cảm**.
- **Kết quả sau restart:** nạp Primary/Backup/Missing/Corrupt, trạng thái gameplay thực tế, số lần retry.
- **Chi phí:** thời gian ghi/đọc, đỉnh bộ nhớ, frame spike/GC Alloc, số request bị chồng lấn.

Không kết luận kiểm thử thành công chỉ vì UI hiện nút Continue. Cần kiểm tra **state thực tế sau khi scene/prefab đã sẵn sàng**, và nếu tiến trình đã từng lưu 85 coins thì sau sự cố chưa commit phải khôi phục đúng 85 chứ không phải 0 hoặc dữ liệu một phần.

## 8. Bài thực hành: bảng kiểm chứng khả năng phục hồi slot lưu

### 8.1. Dữ kiện

Game Unity có slot `slot-01` đang chứa bản lưu hợp lệ ở `Forest/camp_a` với **85 coins**. Người chơi đến `Forest/camp_b`, tích lũy **100 coins** rồi yêu cầu Save. Pipeline dự kiến: tạo `.tmp` → đọc lại và xác thực → `ReplaceWithBackup` → báo hoàn thành. Nếu main không hợp lệ nhưng backup hợp lệ, game sẽ trả trạng thái `Backup` và **chưa tự ghi đè file nào**.

QA có thể tiêm lỗi `IOException` trước một bước I/O, tiêm `UnauthorizedAccessException`, chỉnh sửa file **trong thư mục test** và force-stop **bản build thử nghiệm**.

**Yêu cầu:**

1. Viết bảng kỳ vọng cho ba sự cố: thiếu dung lượng khi `WriteTemp`, mất quyền khi `Replace` và force-stop sau khi temp đã xác thực nhưng trước commit. Sau restart, bản nào cần được ưu tiên?
2. Nếu file chính hỏng nhưng backup hợp lệ ghi `Forest/camp_a, 85 coins`, `Load` nên trả trạng thái gì? Có nên tự ghi 85 đè lên main ngay không?
3. Tại sao `File.Exists(main)` trả `true` không đủ để tuyên bố dữ liệu hợp lệ? Nêu ít nhất bốn điều cần validate trước khi load scene.
4. Đề xuất cách thử lỗi **hết dung lượng** và **mất quyền** mà không gây hư hại ổ đĩa hay tài khoản của người dùng.
5. Một lập trình viên chỉ lưu trong `OnApplicationQuit`. Hãy nêu hai tình huống trên mobile khiến chiến lược này không đủ.
6. Tại sao `WriteAllText(temp)` hoàn tất và đọc lại đúng JSON chưa chứng minh chắc chắn rằng mất điện ngay sau đó sẽ không làm mất dữ liệu? Những yếu tố nền tảng nào cần xác minh?

### 8.2. Tự đối chiếu

**Câu 1.** Nếu `WriteTemp` thất bại, `Replace` chưa chạy nên main cũ 85 phải được giữ. Nếu quyền bị từ chối trước `Replace`, pipeline không được đụng main đang tốt; kết quả thực tế còn phụ thuộc syscall đã thực hiện đến đâu, vì thế phải thử trên nền tảng. Nếu force-stop **trước commit**, main 85 là bản hợp lệ được ưu tiên; temp 100 chưa được xem là đã commit. Cả ba phải **không báo Saved** khi lệnh hoàn thành thất bại.

**Câu 2.** Trả `Backup` và cung cấp lựa chọn khôi phục, theo chính sách đề bài. Không tự ghi đè main hỏng trước khi người chơi hoặc quy tắc phục hồi xác nhận; việc tự save ngay có thể ghi mất bản backup tốt.

**Câu 3.** Kiểm tra JSON đọc/deserialize được, `schemaVersion` được hỗ trợ, `coins` nằm trong khoảng hợp lệ, `levelId` thuộc catalog level của bản build, `checkpointId` tồn tại trong level tương ứng, và giới hạn kích thước file. File có thể tồn tại mà trống, bị cắt hoặc chứa ID cũ.

**Câu 4.** Unit test dùng `FaultInjectingFiles` ném `IOException`/`UnauthorizedAccessException`. Integration test dùng thư mục và account test cô lập, quota volume/emulator có kiểm soát. Không làm đầy ổ hệ thống, không sửa quyền thư mục OS hoặc bản save người chơi thật.

**Câu 5.** Android/iOS có thể kết thúc tiến trình khi ứng dụng vào nền/thiếu bộ nhớ mà không chạy `OnApplicationQuit`; app cũng có thể crash hoặc bị force-stop bất ngờ. Cần lưu tại checkpoint và khi có sự kiện quan trọng, có thể kết hợp `OnApplicationPause` nhưng không dựa duy nhất vào callback thoát.

**Câu 6.** Bộ đệm của runtime, filesystem và thiết bị có thể chưa đảm bảo ghi bền; `File.Replace`/rename có semantics khác theo platform và chưa chắc bền khi mất điện. Cần xác minh hỗ trợ API, flush/sync, atomic replace, backup và hành vi khôi phục trên thiết bị đích.

### 8.3. Tiêu chí hoàn thành

- Thiết kế được **bất biến khôi phục**: không phá bản lưu hợp lệ chỉ vì một thao tác save mới thất bại.
- Có bảng điểm lỗi từ ghi temp đến commit, kể cả crash/force-stop và temp ghi dở.
- Phân biệt `Missing`, `Corrupt`, `AccessDenied`, `IoFailure`, `Backup` khi load và phản hồi UI tương ứng.
- Biết dùng **adapter/fault injection** để mô phỏng từ chối truy cập và thiếu chỗ an toàn, bên cạnh kiểm thử trên build thật.
- Không lạm dụng `OnApplicationQuit`, không tự nhận file replace là nguyên tử trên mọi nền tảng.
- Đo thời gian, trạng thái sau restart và lỗi trong luồng scene/load để bảo vệ tiến trình người chơi.

**Kết quả cần đạt:** người học xây dựng được chiến lược kiểm thử save game Unity trước các tình huống thoát đột ngột, mất quyền truy cập và thiếu dung lượng; biết xác định điểm commit, giữ bản lưu tốt trước đó, tiêm lỗi I/O có kiểm soát, khôi phục từ backup và báo lỗi có thể hành động; đồng thời hiểu giới hạn filesystem, sandbox và sự kiện vòng đời ứng dụng trên thiết bị đích.
