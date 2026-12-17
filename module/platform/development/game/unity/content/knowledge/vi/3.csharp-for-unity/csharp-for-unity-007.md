# Xử lý exception và thiết kế thông báo lỗi có ngữ cảnh

Trong một trò chơi Unity, lỗi không chỉ xảy ra lúc viết mã C#. Người chơi có thể mất mạng khi tải nội dung, ứng dụng không ghi được tiến trình, một prefab thiếu tham chiếu hoặc một tài nguyên không tồn tại trong bản build. Nếu chỉ in `Something went wrong` hoặc `Debug.Log(ex.Message)`, người phát triển thường không biết **hành động nào thất bại, ở scene nào, trên thiết bị nào và cần xử lý thế nào**.

Bài này thuộc chương **C# cho Unity** của `GAME_UNITY`. Mục tiêu là dùng cơ chế exception của C# đúng phạm vi, kết hợp log Unity, scene, GameObject và ngữ cảnh tác vụ để tạo thông tin chẩn đoán hữu ích khi phát triển và phát hành trò chơi. Nội dung áp dụng cho hành vi viết bằng C#/`MonoBehaviour`, tương tác với scene, prefab, vật lý, âm thanh, tài nguyên và các bản Player trên nền tảng đích.

Sau bài học, bạn có thể:

- Phân biệt **exception**, lỗi đầu vào dự đoán được và kết quả thất bại thông thường của API.
- Dùng `try`, `catch`, `finally`, `throw` và `using` để xử lý đúng lỗi có khả năng phục hồi.
- Thiết kế log có mã lỗi, thao tác, scene, đối tượng, nền tảng và stack trace.
- Tách **thông điệp cho người chơi** khỏi **thông tin kỹ thuật cho lập trình viên**.
- Kiểm thử luồng lỗi trong Editor và Player, bao gồm các tình huống riêng của coroutine và tác vụ bất đồng bộ.

## 1. Khi nào cần exception?

**Exception** là đối tượng mô tả tình huống thực thi bất thường mà mã C# có thể `throw` và mã ở tầng phù hợp có thể `catch`. Nó thường chứa loại lỗi, `Message`, `StackTrace` và đôi khi `InnerException`. Nếu không được bắt ở nơi phù hợp, exception có thể làm gián đoạn luồng xử lý hiện tại; Unity thường ghi nhận lỗi vào hệ thống log, nhưng không nên coi việc runtime luôn tiếp tục hay luôn dừng là một hợp đồng xử lý lỗi của trò chơi.

Không phải mọi thất bại đều cần ném exception:

| Tình huống trong Unity | Cách xử lý ưu tiên | Lý do |
| --- | --- | --- |
| Người chơi chưa nhập tên nhân vật hoặc nhập tên quá dài. | Kiểm tra điều kiện, hiển thị hướng dẫn sửa. | Đầu vào không hợp lệ là tình huống dự kiến, xảy ra thường xuyên. |
| Script cần `Transform` nhưng trường trong Inspector chưa được gán. | Phát hiện sớm, ghi log có ngữ cảnh, ngăn hành vi phụ thuộc. | Đây là lỗi cấu hình scene/prefab cần sửa ở khâu phát triển. |
| Không ghi được tệp save vì hệ điều hành từ chối quyền. | Bắt exception I/O cụ thể tại ranh giới lưu dữ liệu, thông báo thất bại. | Chức năng lưu có thể thất bại vì môi trường chạy và cần phục hồi. |
| Yêu cầu mạng trả HTTP 404 hoặc timeout qua `UnityWebRequest`. | Kiểm tra `request.result`/`responseCode`, hướng dẫn thử lại nếu phù hợp. | API mạng có thể biểu diễn thất bại thành trạng thái mà không ném exception. |
| Mã truy cập đối tượng `null` không mong đợi. | Sửa lỗi tham chiếu và thứ tự khởi tạo; chỉ bắt ở ranh giới phục hồi rõ ràng. | Bắt tràn lan có thể che mất lỗi lập trình. |

Các exception thường gặp trong C# và Unity:

| Loại | Nguyên nhân ví dụ | Hướng chẩn đoán |
| --- | --- | --- |
| `NullReferenceException` | Truy cập thành viên qua tham chiếu C# đang `null`. | Xem dòng gây lỗi, đối tượng được gán ở đâu và thời điểm khởi tạo. |
| `MissingReferenceException` | Truy cập đối tượng Unity đã bị hủy nhưng vẫn còn wrapper C# tham chiếu tới. | Kiểm tra vòng đời GameObject/component và callback chạy sau `Destroy`. |
| `ArgumentException`, `ArgumentOutOfRangeException` | Đầu vào API hoặc chỉ số không hợp lệ. | Xác minh hợp đồng đầu vào và kiểm tra trước khi gọi. |
| `InvalidOperationException` | Thao tác không hợp lệ với trạng thái hiện tại của đối tượng/hệ thống. | Xem trình tự thao tác và state của đối tượng. |
| `IOException` | Đọc/ghi tệp gặp lỗi I/O. | Kiểm tra đường dẫn, dung lượng, khóa tệp và tình trạng thiết bị. |
| `UnauthorizedAccessException` | Không có quyền truy cập tệp/thư mục. | Kiểm tra vùng lưu được phép và chính sách của nền tảng. |

Thông điệp của exception (`ex.Message`) cung cấp một phần manh mối, nhưng **stack trace** mới cho biết chuỗi lời gọi dẫn tới lỗi. Vì vậy, log chỉ chứa `ex.Message` thường không đủ để điều tra.

## 2. `try`/`catch`/`finally`: bắt đúng lỗi, ở đúng chỗ

Cú pháp C# cơ bản:

```csharp
try
{
    // Thao tác có thể phát sinh exception.
}
catch (UnauthorizedAccessException ex)
{
    // Xử lý lỗi quyền truy cập.
}
catch (IOException ex)
{
    // Xử lý lỗi I/O còn lại.
}
finally
{
    // Dọn dẹp phải thực hiện sau cả thành công lẫn lỗi.
}
```

`catch` chỉ bắt exception phát sinh trong phạm vi `try` tương ứng. Với nhiều nhánh `catch`, hãy ưu tiên loại lỗi cụ thể rồi đến loại tổng quát phù hợp. `finally` được thực thi khi rời khối `try`/`catch` theo luồng thông thường, kể cả khi có `return` hoặc exception được ném tiếp; nó dùng để dọn tài nguyên chứ không nên thay thế nơi giải quyết lỗi. Đối với đối tượng triển khai `IDisposable` như luồng tệp, `using` thường ngắn gọn và an toàn hơn tự gọi `Dispose()`.

Ba nguyên tắc quan trọng:

1. **Bắt tại ranh giới có khả năng xử lý.** Ví dụ: tầng lưu tiến trình biết có thể yêu cầu người chơi thử lại; một hàm tính toán điểm không nhất thiết phải bắt lỗi tệp do tầng khác ném ra.
2. **Không bắt mọi exception rồi bỏ qua.** `catch (Exception) { }` khiến lỗi biến mất khỏi log và có thể để trò chơi ở trạng thái sai. Chỉ bắt tổng quát ở ranh giới thực sự cần cô lập lỗi, có chiến lược báo lỗi và phục hồi rõ ràng.
3. **Giữ thông tin lỗi gốc.** Khi chỉ cần chuyển exception lên tầng trên, dùng `throw;` thay cho `throw ex;` để bảo toàn stack trace gốc. Khi cần thêm ngữ cảnh giữa các tầng, có thể bọc exception gốc làm `InnerException`.

Ví dụ khác biệt khi ném tiếp:

```csharp
try
{
    LoadRequiredData();
}
catch (IOException)
{
    // Giữ lại vị trí lỗi gốc trong stack trace.
    throw;
}
```

Nếu cần bổ sung ngữ cảnh cho tầng gọi, có thể dùng `throw new IOException("Không đọc được dữ liệu của màn chơi Level02.", ex);`. Cách này tạo một exception mới với stack trace mới nhưng vẫn giữ lỗi ban đầu ở `InnerException`. Không dùng cơ chế này để che giấu lỗi lập trình hoặc tạo nhiều lớp wrapper thiếu thông tin.

## 3. Một thông báo lỗi tốt có hai người đọc

Trong trò chơi được phát hành, **người chơi** cần hiểu điều gì thất bại và có thể làm gì tiếp theo; **người phát triển** cần biết tại sao và tái hiện lỗi ở đâu.

| Trường hợp | Thông báo hiển thị cho người chơi | Log phục vụ chẩn đoán |
| --- | --- | --- |
| Lưu tiến trình thất bại | “Không lưu được tiến trình. Hãy thử lại. (Mã SAVE_IO_ERROR)” | `code=SAVE_IO_ERROR`, thao tác lưu, tên scene, tên tệp, nền tảng, exception và stack trace. |
| Tải dữ liệu qua mạng thất bại | “Chưa tải được dữ liệu. Kiểm tra kết nối rồi thử lại.” | `code=LEVEL_DOWNLOAD_FAILED`, tên tài nguyên logic, loại lỗi mạng/HTTP, mã HTTP (nếu có), số lần thử. |
| Prefab thiếu component bắt buộc | Không nhất thiết hiển thị chi tiết kỹ thuật cho người chơi; có thể chặn màn chơi lỗi hoặc dùng phương án dự phòng. | `code=MISSING_COMPONENT`, prefab/instance, scene, tên component bị thiếu, bước khởi tạo. |

Thông điệp hướng người chơi nên **ngắn, đúng sự thật, dễ hành động**. Tránh hiển thị stack trace, đường dẫn nội bộ, tên class C#, token truy cập, dữ liệu cá nhân hoặc thông điệp hệ điều hành chưa được kiểm soát. Mã lỗi ngắn, ổn định giúp người chơi báo lại sự cố và giúp nhóm phát triển đối chiếu log.

### Trường ngữ cảnh nên cân nhắc

Một bản ghi có thể dùng cấu trúc `key=value` hoặc JSON nếu dự án có logger phù hợp. Không cần mọi trường cho mọi lỗi; chọn những trường trả lời được **ai đang làm gì, ở đâu, khi nào và kết quả thế nào**:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `code` | `SAVE_IO_ERROR` | Mã sự cố ổn định để tìm kiếm và thống kê. |
| `operation` | `save_progress` | Hành động đang được thực hiện. |
| `scene` | `Level02` | Scene đang hoạt động khi xảy ra lỗi. |
| `object` | `SaveManager` | GameObject/component liên quan. |
| `resource` | `progress.json` | Tên tài nguyên logic, tránh đường dẫn chứa thông tin riêng tư. |
| `platform` | `Android` | Môi trường thực thi; kết hợp phiên bản ứng dụng nếu hữu ích. |
| `attempt` | `2` | Số lần thử trong tác vụ có retry. |
| `correlationId` | `save-42` | Ghép các log thuộc cùng một tác vụ nếu có nhiều bước bất đồng bộ. |

Ví dụ log cho lập trình viên:

```text
[SAVE_IO_ERROR] operation=save_progress scene=Level02 object=SaveManager
resource=progress.json platform=Android appVersion=1.2.0
System.IO.IOException: ...
  at ProgressSaver.TrySave(...) ...
```

Đây chỉ là **minh họa cấu trúc**, không phải stack trace được chạy thật. Khi phát hành, hãy xác định chính sách mức log, lưu giữ, gửi đi và ẩn dữ liệu nhạy cảm. Tránh ghi mật khẩu, access token, nội dung save chứa thông tin cá nhân, vị trí chính xác hoặc toàn bộ URL có query bí mật. Không dùng tên người chơi làm `correlationId`.

### Mức log trong Unity

- `Debug.Log(...)`: thông tin trạng thái hữu ích, ví dụ một thao tác lưu thành công; không nên gọi liên tục mỗi frame nếu không cần.
- `Debug.LogWarning(...)`: tình huống bất thường nhưng chương trình có thể tiếp tục theo phương án dự phòng.
- `Debug.LogError(...)`: tác vụ lỗi cần điều tra; nên có mã lỗi và ngữ cảnh rõ ràng.
- `Debug.LogException(ex, context)`: ghi exception cùng stack trace; tham số `context` là một `UnityEngine.Object`, giúp Console liên kết log với đối tượng liên quan trong Editor.

`Debug.LogError` với ngữ cảnh và `Debug.LogException` cùng một sự cố sẽ tạo **hai bản ghi**, nên có thể dùng khi cần cả dòng tìm kiếm theo mã lỗi lẫn stack trace. Với hệ thống log tập trung, có thể hợp nhất hai phần thành một sự kiện để tránh đếm trùng.

## 4. Ví dụ hoàn chỉnh: lưu tiến trình với mã lỗi và ngữ cảnh

Giả sử một trò chơi có component `ProgressSaver` trong scene `Level02`. Khi nhấn nút lưu, trò chơi ghi level hiện tại vào tệp `progress.json`. Nếu lưu thất bại, hệ thống cần trả lời người chơi bằng câu dễ hiểu, đồng thời ghi log có đủ thông tin để điều tra trên bản Player.

Tạo `ProgressSaver.cs` và gắn vào một GameObject. Ví dụ sau dùng `Application.persistentDataPath`, là vùng đường dẫn Unity cung cấp cho dữ liệu cần lưu giữa các lần chạy trên nền tảng hỗ trợ:

```csharp
using System;
using System.IO;
using UnityEngine;
using UnityEngine.SceneManagement;

public class ProgressSaver : MonoBehaviour
{
    [SerializeField, Min(1)]
    private int levelReached = 1;

    [Serializable]
    private sealed class SaveData
    {
        public int level;
    }

    // UI có thể hiển thị messageForPlayer trong hộp thông báo.
    public bool TrySave(out string messageForPlayer)
    {
        const string fileName = "progress.json";

        try
        {
            var saveData = new SaveData { level = levelReached };
            string json = JsonUtility.ToJson(saveData);
            string folder = Application.persistentDataPath;
            string filePath = Path.Combine(folder, fileName);

            Directory.CreateDirectory(folder);
            File.WriteAllText(filePath, json);

            messageForPlayer = "Đã lưu tiến trình.";
            return true;
        }
        catch (UnauthorizedAccessException ex)
        {
            LogFailure("SAVE_ACCESS_DENIED", fileName, ex);
            messageForPlayer =
                "Không có quyền lưu tiến trình. Hãy thử lại (SAVE_ACCESS_DENIED).";
            return false;
        }
        catch (IOException ex)
        {
            LogFailure("SAVE_IO_ERROR", fileName, ex);
            messageForPlayer =
                "Không lưu được tiến trình. Hãy thử lại (SAVE_IO_ERROR).";
            return false;
        }
    }

    private void LogFailure(string code, string fileName, Exception ex)
    {
        string scene = SceneManager.GetActiveScene().name;

        Debug.LogError(
            $"[{code}] operation=save_progress scene={scene} " +
            $"object={gameObject.name} resource={fileName} " +
            $"platform={Application.platform} appVersion={Application.version}",
            this);

        Debug.LogException(ex, this);
    }
}
```

**Giải thích các quyết định chính:**

1. `TrySave` trả về `bool` và `messageForPlayer`: thành công/thất bại là kết quả mà tầng UI cần xử lý. Nút lưu có thể gọi `TrySave(out var message)` rồi đưa `message` lên UI.
2. Tệp được đặt trong `Application.persistentDataPath`, tránh mặc định ghi vào thư mục `Assets` hay đường dẫn cài đặt Player vốn không bảo đảm ghi được trên thiết bị.
3. `UnauthorizedAccessException` và `IOException` là những trường hợp có thể dự kiến ở ranh giới tệp; chúng được bắt riêng để gắn mã lỗi phù hợp. Những lỗi lập trình khác không bị bắt bằng `catch (Exception)` rồi giấu đi.
4. `SceneManager.GetActiveScene().name`, `gameObject.name`, `Application.platform` và `Application.version` cung cấp ngữ cảnh để so sánh tình huống giữa Editor, Android hay desktop Player.
5. `Debug.LogException(ex, this)` giữ nguyên exception và stack trace; `this` giúp liên kết lỗi với component trong Editor. Log không ghi nội dung tiến trình của người chơi.

Ví dụ ưu tiên sự rõ ràng cho một tệp save nhỏ. `File.WriteAllText` là I/O **đồng bộ**: với dữ liệu lớn hoặc lưu liên tục, phải cân nhắc thời gian chặn main thread, tính toàn vẹn dữ liệu khi ứng dụng dừng giữa chừng và cơ chế ghi an toàn phù hợp nền tảng. Một lần ghi thành công cũng không đồng nghĩa dữ liệu luôn an toàn trước mất điện hay hỏng bộ nhớ.

**Lưu ý ranh giới:** nếu `JsonUtility.ToJson` hoặc một bước khác ném exception không nằm trong hai loại đã bắt, lỗi tiếp tục được chuyển lên. Đây là hành vi có chủ đích để lỗi lập trình không biến thành “lưu thất bại” chung chung. Ở sản phẩm thật, cần chọn nơi kiểm soát lỗi cuối cùng phù hợp với kiến trúc ứng dụng.

## 5. Những lỗi Unity cần xử lý khác exception I/O

### 5.1. Thiếu tham chiếu GameObject, component hoặc prefab

Trong Editor, `SerializeField` có thể bị bỏ trống; ở runtime, object cũng có thể bị `Destroy` trước khi script sử dụng. Unity có quy tắc so sánh `null` đặc biệt cho nhiều đối tượng kế thừa `UnityEngine.Object`, vì wrapper C# có thể còn tồn tại sau khi đối tượng native đã bị hủy. Hãy xác minh tham chiếu tại thời điểm sử dụng thay vì suy ra từ việc scene đã nạp xong.

```csharp
using UnityEngine;

public class SpawnController : MonoBehaviour
{
    [SerializeField] private Transform spawnPoint;

    private void Start()
    {
        if (spawnPoint == null)
        {
            Debug.LogError(
                $"[MISSING_SPAWN_POINT] sceneObject={gameObject.name} " +
                "operation=initialize_spawn expected=Transform",
                this);

            enabled = false;
            return;
        }

        // Chỉ dùng spawnPoint sau khi đã xác nhận hợp lệ.
    }
}
```

Đây là lỗi cấu hình cần sửa ở scene/prefab, thường **không nên** liên tục ném và bắt exception trong `Update()`. Nếu vị trí spawn thực sự có thể biến mất trong quá trình chơi, kiểm tra lại khi sử dụng hoặc xây dựng hợp đồng vòng đời rõ ràng.

### 5.2. Coroutine và yêu cầu mạng

`StartCoroutine()` khởi động một iterator, các bước có `yield return` tiếp tục ở thời điểm sau. Bọc riêng lời gọi `StartCoroutine(...)` trong `try/catch` **không bảo đảm** bắt được exception phát sinh ở phần xử lý diễn ra sau một `yield`. Nếu một thao tác mạng trả về trạng thái thất bại, hãy xử lý kết quả ngay trong coroutine:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;

public class LevelConfigLoader : MonoBehaviour
{
    public IEnumerator DownloadConfig(string url)
    {
        using (UnityWebRequest request = UnityWebRequest.Get(url))
        {
            yield return request.SendWebRequest();

            if (request.result != UnityWebRequest.Result.Success)
            {
                Debug.LogWarning(
                    $"[LEVEL_DOWNLOAD_FAILED] operation=download_config " +
                    $"result={request.result} httpStatus={request.responseCode}",
                    this);

                yield break;
            }

            // Chỉ đọc/xử lý dữ liệu thành công sau kiểm tra trạng thái.
            string configText = request.downloadHandler.text;
            Debug.Log($"Đã nhận cấu hình, độ dài={configText.Length}", this);
        }
    }
}
```

Trong ví dụ này, mạng thất bại được API báo qua `request.result`, không nhất thiết là exception C#. Đoạn code chỉ minh họa kiểm tra tải về; chưa phân tích hoặc xác thực cấu hình. Ứng dụng thực tế cần kiểm tra dữ liệu nhận được, xác định chính sách timeout/retry và hiển thị thông báo phù hợp. Không đưa toàn bộ `url` (có thể chứa token hoặc thông tin truy vấn) hay nội dung phản hồi lên log một cách mặc định.

### 5.3. `async`/`await` và callback bất đồng bộ

Nếu dự án dùng `Task`, hãy bắt exception ở nơi **`await` tác vụ có thể ném lỗi**. Lỗi bên trong một `Task` không nhất thiết xuất hiện đồng bộ tại nơi gọi hàm; `try/catch` bao quanh việc tạo tác vụ nhưng không `await` không bao phủ toàn bộ thời gian chạy của tác vụ. Tránh sử dụng `async void` cho luồng nghiệp vụ cần quan sát lỗi, trừ những callback yêu cầu chữ ký `void` và có xử lý lỗi riêng.

Trong Unity, một số Unity API yêu cầu thực hiện trên **main thread**. Không mặc định gọi `Transform`, `GameObject`, `SceneManager` hoặc UI Unity bên trong `Task.Run` chạy trên thread nền; hãy thiết kế điểm quay về main thread phù hợp với phiên bản Unity và môi trường đang dùng.

## 6. Những cách xử lý sai dễ gặp

| Cách làm gây vấn đề | Hậu quả | Cách thay thế |
| --- | --- | --- |
| `catch (Exception) { }` bao toàn bộ `Update()` | Lỗi bị nuốt, trạng thái game có thể hỏng và khó tái hiện. | Sửa nguyên nhân; chỉ bắt lỗi dự kiến tại ranh giới có phương án phục hồi. |
| `Debug.Log(ex.Message)` rồi coi như đã xử lý xong | Mất stack trace và thiếu ngữ cảnh scene/tác vụ. | Ghi exception cùng context, mã lỗi và bước thực hiện. |
| `throw ex;` khi muốn ném lại exception đang bắt | Làm lại điểm bắt đầu stack trace của exception được ném tiếp. | Dùng `throw;` nếu chỉ chuyển lỗi lên trên. |
| Hiện `ex.ToString()` cho người chơi | Lộ chi tiết kỹ thuật và gây khó hiểu; có thể chứa thông tin nhạy cảm. | Hiển thị thông báo ngắn, mã lỗi và hướng dẫn hành động. |
| Ghi log cùng một lỗi mỗi frame | Spam Console, tăng chi phí CPU/I/O, khó tìm sự kiện đầu tiên. | Ghi một lần theo lần thất bại/tác vụ; giới hạn tần suất khi lỗi lặp. |
| Mặc định Player có thể ghi vào `Assets/` | Thất bại trên nhiều nền tảng hoặc bản cài đặt. | Dùng vùng lưu phù hợp, ví dụ `persistentDataPath`. |
| Nhầm HTTP 404 thành exception được `try/catch` bắt | Bỏ sót đường lỗi mà API trả bằng trạng thái. | Kiểm tra `request.result` và mã HTTP. |
| Dựa hoàn toàn vào log Play Mode | Không phát hiện khác biệt quyền truy cập, tài nguyên, backend, driver và thiết bị. | Kiểm chứng trên Player của nền tảng đích. |

## 7. Kiểm thử tình huống lỗi từ Editor đến thiết bị đích

**Mục tiêu:** xác minh khi lưu thất bại, chương trình không tự báo đã lưu thành công; người chơi nhận được thông điệp phù hợp, còn log đủ ngữ cảnh để xác định nguyên nhân.

1. **Thiết lập bình thường.** Tạo GameObject `SaveManager`, gắn `ProgressSaver`, đặt một giá trị `levelReached` trong Inspector. Tạo một nút hoặc script thử gọi `TrySave(out string message)` và hiển thị/in `message`.
2. **Kiểm thử đường thành công.** Trong Play Mode, kích hoạt lưu và xác nhận trả về `true`, thông báo “Đã lưu tiến trình.”; quan sát tệp `progress.json` được tạo trong đường dẫn mà `Application.persistentDataPath` trỏ tới ở môi trường đang thử.
3. **Kiểm thử thiếu tham chiếu.** Thêm `SpawnController` vào GameObject khác nhưng không gán `spawnPoint`, nhấn Play. Xác nhận Console có mã `MISSING_SPAWN_POINT`, component bị tắt và không lặp lỗi mỗi frame.
4. **Kiểm thử đường thất bại lưu tệp một cách có kiểm soát.** Trong môi trường thử nghiệm, dựng tình huống không cho ghi vào thư mục lưu, hoặc thay thế tầng lưu bằng một bản giả lập có thể ném `IOException`/`UnauthorizedAccessException`. Không tự ý đổi quyền hay xóa dữ liệu của người dùng. Xác nhận `TrySave` trả về `false`, mã lỗi tương ứng được ghi, exception có stack trace và thông điệp cho người chơi không chứa đường dẫn nội bộ.
5. **Kiểm thử Player.** Tạo **Development Build** cho nền tảng đích, chạy bên ngoài Editor, quan sát Player log/Profiler theo công cụ hỗ trợ của target. Thử trường hợp bình thường và lỗi I/O đã kiểm soát; ghi lại phiên bản build, scene, loại thiết bị và các bước tái hiện.
6. **Đánh giá bản phát hành.** Lặp lại luồng trọng yếu trên cấu hình đại diện cho phát hành, bảo đảm thông báo hướng người chơi vẫn đủ rõ khi không có Console Editor. Kiểm tra số lượng log và chính sách ẩn dữ liệu nhạy cảm.

Không nên gây lỗi bằng cách cố tình phá dữ liệu lưu thật, vô hiệu hóa quyền hệ thống trên thiết bị chính hoặc đưa thao tác mô phỏng lỗi vào bản phát hành. Với dự án lớn, một interface như `ISaveStorage` có thể cho phép thay thế thao tác ghi tệp bằng fake trong môi trường kiểm thử để kiểm tra các nhánh `catch` một cách xác định.

### Mẫu ghi nhận sự cố để chuyển cho nhóm phát triển

```text
Mã lỗi: SAVE_IO_ERROR
Tác vụ: Lưu tiến trình sau khi hoàn thành màn chơi
Scene: Level02
Thiết bị/nền tảng: Android (thiết bị thử nghiệm)
Phiên bản build: 1.2.0-dev
Các bước tái hiện: Mở Level02 → hoàn thành màn → chọn Lưu
Kỳ vọng: Hiển thị xác nhận lưu, tiến trình được ghi
Thực tế: Hiển thị thất bại, TrySave=false
Thông tin đính kèm: log có mã lỗi + exception/stack trace đã loại thông tin nhạy cảm
```

Các giá trị trong mẫu là **giả định minh họa**, không phải kết quả của một lần kiểm thử thực tế.

## 8. Tự kiểm tra kiến thức

Hãy trả lời trước khi xem gợi ý:

1. Vì sao kiểm tra đầu vào trống nên dùng `if` thay vì cố tình ném và bắt exception ở mỗi lần người chơi gõ phím?
2. Lệnh `catch (Exception ex) { Debug.Log(ex.Message); }` thiếu những dữ liệu nào để điều tra lỗi trên Android Player?
3. Khi một `IOException` được bắt nhưng tầng hiện tại không thể xử lý, bạn dùng `throw;` hay `throw ex;`? Vì sao?
4. Tại sao `try/catch` chỉ bọc `StartCoroutine(DownloadConfig(...))` không bảo đảm bắt lỗi chạy sau `yield return`?
5. Nếu `UnityWebRequest` hoàn tất với `request.result` khác `Success`, có bắt buộc phải có exception C# được ném ra hay không?
6. Nếu phiên Play Mode lưu được `progress.json` nhưng Player không lưu được, cần thu thập những thông tin nào trước khi kết luận nguyên nhân?

**Gợi ý tự đối chiếu:**

1. Đầu vào trống là tình huống dự kiến; kiểm tra trực tiếp giúp điều khiển luồng rõ ràng, ít chi phí và hiển thị hướng dẫn phù hợp.
2. Thiếu mã lỗi, thao tác, scene, GameObject, nền tảng/phiên bản, stack trace và các bước tái hiện; thông điệp thuần túy thường không đủ.
3. Dùng `throw;` để giữ stack trace của exception gốc. Nếu phải chuyển ranh giới trách nhiệm và thêm thông tin, có thể tạo exception mới với `InnerException`.
4. Coroutine là iterator tiếp tục chạy ở những thời điểm sau; mã ở những bước đó không còn nằm trong phạm vi xử lý đồng bộ của lời gọi khởi động.
5. Không. Nhiều API báo lỗi bằng trạng thái hoặc giá trị trả về; phải kiểm tra `request.result`/`responseCode` và xử lý theo hợp đồng API.
6. Thu thập mã lỗi và stack trace từ Player, đường dẫn lưu phù hợp, scene/tác vụ, phiên bản build, nền tảng/thiết bị, điều kiện quyền truy cập và các bước tái hiện; sau đó mới khoanh vùng nguyên nhân.

**Nguyên tắc cốt lõi:** hãy coi exception là tín hiệu về thất bại cần được xử lý ở đúng ranh giới, còn log là dữ liệu giúp tái hiện nguyên nhân. Một thông báo lỗi hữu ích trong Unity cần gắn với **tác vụ, scene, GameObject, nền tảng, mã lỗi và hành động khắc phục**, đồng thời bảo vệ người chơi khỏi chi tiết kỹ thuật và dữ liệu nhạy cảm.
