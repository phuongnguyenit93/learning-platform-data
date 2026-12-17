# Đọc Console, stack trace và thông báo lỗi trên thiết bị trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Một lỗi có thể xuất hiện rõ trong **Console của Editor**, chỉ xảy ra khi chạy **Player build**, hoặc làm ứng dụng thoát mà không kịp ghi một ngoại lệ C#.

Bài thuộc chương **Kiểm thử và gỡ lỗi**, tập trung vào cách **đọc bằng chứng lỗi** thay vì sửa code theo suy đoán. Sau bài, bạn có thể:

1. Phân biệt **Log, Warning, Error, Exception, Assert** và sự khác nhau giữa thông báo lỗi đầu tiên với lỗi dây chuyền.
2. Sử dụng Unity Console để lọc, đếm và lần theo lỗi mà không làm mất bối cảnh.
3. Đọc **stack trace** theo thứ tự lời gọi, tìm frame thuộc dự án, phân biệt nguồn lỗi với nơi lỗi được phát hiện.
4. Phân biệt lỗi **biên dịch**, **runtime C#**, **asset/import**, **shader**, **vòng đời scene** và **crash native**.
5. Thu thập log từ **desktop Player, Android Logcat, iOS/Xcode** theo môi trường thực.
6. Hiểu tác dụng và giới hạn của **Development Build, Script Debugging, Managed Stripping, IL2CPP và symbol files**.
7. Viết C# tạo một tình huống lỗi có kiểm soát, ghi log có context và lưu một số thông báo lỗi gần nhất trong bộ nhớ.
8. Lập bug report tái hiện được, kiểm thử bản vá trên Editor và bản build thiết bị đích, tránh lộ dữ liệu nhạy cảm trong log.

## 1. Tư duy điều tra: hiện tượng, nguyên nhân và bằng chứng

Hãy xét một màn chơi có thanh máu HUD. Trong Editor, sau khi player đổi scene, Console xuất hiện:

```text
NullReferenceException: Object reference not set to an instance of an object
HealthBarView.Refresh () (at Assets/Scripts/UI/HealthBarView.cs:45)
GameHud.OnPlayerSpawned () (at Assets/Scripts/UI/GameHud.cs:72)
PlayerSpawner.Spawn () (at Assets/Scripts/Gameplay/PlayerSpawner.cs:118)
```

Điều này cho biết **một thao tác trong `HealthBarView.Refresh` cố dùng tham chiếu null** và lời gọi đi qua `GameHud.OnPlayerSpawned`, `PlayerSpawner.Spawn`. Nó **chưa chứng minh** rằng field nào null hoặc vì sao field đó chưa được gán. Có thể prefab HUD thiếu reference, scene đã unload, sự kiện bắn trước lúc khởi tạo UI hoặc script lấy sai object.

Ba lớp cần tách:

- **Triệu chứng:** thanh máu không cập nhật, nút Resume không hoạt động, nhân vật bị đứng, game crash.
- **Bằng chứng:** thông báo lỗi, stack trace, timestamp, object context, log trên thiết bị, dữ kiện scene và bước tái hiện.
- **Nguyên nhân gốc:** một reference thiếu, sai vòng đời, dữ liệu chưa load, một race, lỗi native hoặc cấu hình build.

Một cách sửa tốt xác nhận được chuỗi **nguyên nhân → lỗi cụ thể → triệu chứng**. Thêm `if (x == null) return;` đôi khi ngăn exception nhưng **che mất lỗi khởi tạo**; phải quyết định liệu null là tình huống hợp lệ hay một vi phạm hợp đồng cần báo rõ.

### Quy trình ngắn khi gặp lỗi

```mermaid
flowchart TD
    A["Thấy lỗi hoặc hành vi sai"] --> B["Ghi bước tái hiện và môi trường"]
    B --> C{"Có Console/Player log?"}
    C -->|"Có"| D["Tìm lỗi đầu tiên liên quan + stack trace"]
    C -->|"Không"| E["Thu thập log thiết bị/crash report, build có symbol"]
    D --> F["Tìm frame của dự án, dữ liệu và lifecycle"]
    E --> F
    F --> G["Tạo giả thuyết, thay một yếu tố"]
    G --> H["Tái hiện và xác minh bản vá"]
    H --> I["Regression test trên thiết bị đích"]
```

**Không chọn thông báo đỏ cuối cùng chỉ vì nó xuất hiện gần thời điểm game hỏng.** Một lỗi load prefab ban đầu có thể khiến hàng chục script khác báo NullReferenceException sau đó.

## 2. Các mức thông báo trong Unity Console

Mở **Window > General > Console** trong những phiên bản Editor có đường dẫn menu này. Console có vùng danh sách thông báo, chi tiết được chọn, bộ lọc và các lệnh hỗ trợ điều tra.

| Loại | Nguồn thường gặp | Cách hiểu |
| --- | --- | --- |
| **Log** | `Debug.Log`, thông tin trạng thái, trace | Không tự là lỗi; giúp lần theo tiến độ |
| **Warning** | `Debug.LogWarning` hoặc cảnh báo Unity/asset | Có vấn đề đáng kiểm tra, nhưng luồng chạy có thể tiếp tục |
| **Error** | `Debug.LogError`, lỗi Unity, lỗi biên dịch được liệt kê | Một hợp đồng có thể bị vi phạm; chưa chắc đã throw exception |
| **Exception** | Exception managed không xử lý hoặc `Debug.LogException` | Có loại exception và stack trace của đường gọi |
| **Assert** | `Debug.Assert` hoặc assertion khi điều kiện không đạt | Một bất biến đáng lẽ luôn đúng đã bị vi phạm |

Cùng mức **Error** có nhiều ý nghĩa: lỗi C# compiler có thể chặn vào Play/Build, còn `Debug.LogError` do gameplay phát có thể chỉ biểu thị một yêu cầu lưu không thành công. Cần đọc **nội dung và ngữ cảnh**, không chỉ màu icon.

### Những nút hữu ích trong Console

| Công cụ | Mục đích | Cảnh báo |
| --- | --- | --- |
| **Collapse** | Gộp các thông báo trùng nhau, hiển thị số lần | Có thể che các lần xuất hiện riêng và timing |
| **Clear** | Xóa danh sách hiện tại để bắt đầu một lượt kiểm thử | Không tự xóa nguyên nhân; có thể mất bằng chứng chưa lưu |
| **Clear on Play** | Dọn danh sách khi bắt đầu Play | Cẩn thận nếu cần so log trước/sau Play |
| **Error Pause** | Khi vào Play trong Editor, tạm dừng khi có error/exception theo hành vi phiên bản | Không thay thế debugger và không dừng Player build từ xa |
| **Search/Filters** | Tìm từ khóa, lọc các mức message | Tắt bộ lọc có thể làm bạn nghĩ “không có lỗi” |
| **Stack Trace Logging settings** | Chọn mức trace cho các LogType | Trace dài tăng dữ liệu và chi phí log |

Tên vị trí các nút/cài đặt có thể thay đổi theo phiên bản Unity. Nguyên tắc quan trọng là **ghi lại thông báo nguyên bản trước khi Clear**, nhất là lúc bug không tái hiện đều.

### Collapse không phải là thống kê sự kiện đáng tin

Nếu Console hiện “1 lỗi” với một con số lặp lớn khi bật Collapse, có thể **cùng một message** được in trong hàng trăm frame. Đó là tín hiệu lỗi đang được phát trong `Update`, callback lặp hoặc event subscription trùng. Tạm tắt Collapse khi cần xem thứ tự, timestamp và sự xen kẽ của các thông báo khác.

## 3. Đọc cấu trúc một thông báo lỗi và stack trace

Một thông báo điển hình gồm:

```text
[Loại lỗi]: [mô tả]
[Namespace.Class.Method] ([tham số]) (at [đường dẫn nguồn]:[dòng])
[Caller.Method] (...) (at [...]:[dòng])
[Framework/Unity internals ...]
```

Ví dụ:

```text
MissingReferenceException: The object of type 'Transform' has been destroyed...
EnemyUI.UpdateMarker () (at Assets/Scripts/UI/EnemyUI.cs:64)
EnemyUI.LateUpdate () (at Assets/Scripts/UI/EnemyUI.cs:29)
```

Đọc theo cách sau:

1. **Loại lỗi:** `MissingReferenceException` gợi ý reference Unity Object từng tồn tại nhưng đã bị Destroy; khác với reference C# chưa được gán (`NullReferenceException`), dù hành vi có thể giao nhau theo code và backend.
2. **Thông điệp:** object `Transform` đã bị destroy; tìm nơi giữ reference cũ.
3. **Frame gần nơi lỗi:** `EnemyUI.UpdateMarker` dòng 64 là ứng viên kiểm tra đầu tiên.
4. **Frame caller:** `LateUpdate` dòng 29 cho biết khi nào code gọi phương thức đó.
5. **Lifecycle:** lỗi có thể xảy ra ngay sau khi enemy chết hoặc đổi scene; kiểm tra việc unsubscribe event và dọn marker.

### Đọc stack trace theo chiều nào?

Với nhiều exception managed, frame ở **gần đầu danh sách** là nơi exception phát sinh, các frame bên dưới là các lời gọi dẫn tới nó. Nhưng không phải mọi trace đều hiển thị source lines và thứ tự giống hệt, đặc biệt khi có:

- Async/await, iterator/coroutine với tên `MoveNext`.
- Task, event dispatcher, reflection hoặc callback do Unity gọi.
- IL2CPP/native frame, stripping, release optimization và symbolication.
- Exception được wrap/throw lại; `InnerException` mới có thể giữ nguyên nhân gốc.

**Hãy tìm frame có file thuộc `Assets/Scripts` hoặc assembly của dự án**, rồi kiểm tra các frame ngay phía trên/dưới nó. Một frame `UnityEngine.Events.UnityEvent.Invoke` thường chỉ nói rằng UnityEvent **gọi** callback; lỗi thực có thể nằm trong callback của bạn.

### Nếu double-click không mở đúng dòng?

Unity Console thường cho phép nhấp đúp vào message/frame có source location để mở IDE, nhưng điều này chỉ hoạt động khi **thông tin nguồn và cấu hình external script editor** còn phù hợp. Kiểm tra:

- Script vừa đổi file/dòng, log của một build cũ.
- Source file không còn tại đường dẫn tương ứng.
- Chưa có symbol/debug metadata nên chỉ còn tên method hoặc địa chỉ.
- IDE integration không hoạt động hoặc source được chuyển sang package/assembly khác.

Không sửa “dòng 64” nếu binary đang chạy được build từ revision khác. Hãy gắn **build ID, commit hash hoặc version** cho báo cáo và map log về đúng source revision.

## 4. Lỗi biên dịch, lỗi chạy và lỗi tài nguyên khác nhau

| Nhóm | Ví dụ | Hướng điều tra đầu tiên |
| --- | --- | --- |
| **Compiler C#** | `CS0103: The name 'playerHp' does not exist...` | Dòng source, namespace, symbol, assembly definition |
| **NullReferenceException** | Gọi thuộc tính trên object null | Field Inspector, init order, lifetime, scene reference |
| **MissingReferenceException** | Dùng lại `UnityEngine.Object` đã Destroy | Event unsubscribe, coroutine, object pool, async callbacks |
| **IndexOutOfRangeException** | Truy cập mảng/list không hợp lệ | Kích thước dữ liệu, chỉ số, update danh sách |
| **ArgumentException** | Tham số sai, ví dụ truyền asset không hợp lệ | Hợp đồng API, input validation |
| **InvalidOperationException** | Trạng thái hoặc thao tác không hợp lệ | Lifecycle, collection mutation, state machine |
| **Serialization/Asset** | Prefab script missing, reference lost, cannot load file | GUID/meta, import settings, bundles/Addressables |
| **Shader/Render** | Compile variant failed, missing pass, unsupported feature | Render pipeline, graphics API, shader variants, GPU |
| **Audio/Physics** | Spatial/source warning, collider/layer setup | Asset import, component settings, scene data |
| **Native crash/hang** | Process chết, freeze, memory access error | OS crash report, native backtrace, memory, driver |

### Một số cạm bẫy trong Unity

**NullReferenceException vs MissingReferenceException:** `UnityEngine.Object` có cách so sánh null đặc thù với object native đã bị hủy. Một reference C# vẫn tồn tại nhưng object native bên dưới không còn; tùy ngữ cảnh/backend và cách truy cập mà bạn có thể thấy các kiểu lỗi khác nhau. `if (obj == null)` với Unity Object là phép kiểm tra hữu ích, nhưng không giải quyết việc **ai đang giữ reference và khi nào phải bỏ nó**.

**Lỗi component thiếu:** dòng như “There is no 'Rigidbody' attached…” thường đòi bạn kiểm tra component phụ thuộc, `GetComponent`, `RequireComponent` và prefab variant. `RequireComponent` giúp khi thêm script, nhưng không khôi phục mọi dữ liệu prefab lỗi hoặc bảo đảm một component sẽ tồn tại mãi ở runtime.

**Lỗi không hiển thị trong Console không có nghĩa game đúng:** lỗi logic như damage tính sai, AI đi xuyên tường hoặc UI gắn nhầm dữ liệu có thể không ném exception. Cần log có chủ đích, assertions, debugger và bài kiểm thử để kiểm chứng.

## 5. Tìm lỗi đầu tiên và tách lỗi dây chuyền

Một lỗi ban đầu có thể tạo hàng loạt lỗi sau:

```text
00:12.100 [LOAD-001] Addressable character prefab load failed
00:12.128 [SPAWN-002] Cannot spawn player: prefab unavailable
00:12.141 NullReferenceException in HealthBarView.Refresh
00:12.166 NullReferenceException in CameraFollow.LateUpdate
00:12.180 NullReferenceException in EnemyTargeting.Update
```

Nếu bạn chỉ sửa ba `NullReferenceException` bằng `return`, người chơi vẫn không có nhân vật. **Lỗi load prefab** là ứng viên nguyên nhân gốc.

### Cách lần theo

1. **Thu hẹp khoảng thời gian:** xác định hành động người chơi ngay trước khi phát hiện lỗi.
2. **Tìm Error/Exception đầu tiên liên quan**, không nhất thiết là thông báo đầu tiên của toàn session.
3. **Đọc message từ hệ thống có quan hệ phụ thuộc:** load → spawn → HUD/camera/AI.
4. **Kiểm tra null/invalid state tại biên hệ thống:** asset load trả lỗi có được xử lý trước khi khởi tạo dependent systems không?
5. **Sửa nguyên nhân**, sau đó tái hiện và xác nhận các lỗi sau biến mất.
6. **Thêm thông báo có context** tại ranh giới nếu lỗi trước đây chỉ hiện là `NullReferenceException` xa nguồn.

**Phân biệt correlation và causation:** thời điểm xuất hiện gần nhau là manh mối, chưa phải bằng chứng nguyên nhân. Dùng breakpoint, test với asset hợp lệ hoặc log ID giao dịch để xác nhận.

## 6. C# mẫu: tạo một lỗi có kiểm soát và đọc stack trace

Tạo GameObject `TraceLab` trong một scene test, gắn script `ConsoleStackTraceDemo.cs`. Script cung cấp một tình huống **cố ý thiếu Transform** và một phiên bản kiểm tra cấu hình an toàn.

```csharp
using System;
using UnityEngine;

public sealed class ConsoleStackTraceDemo : MonoBehaviour
{
    [SerializeField] private Transform spawnAnchor;

    [ContextMenu("Training/Reproduce NullReferenceException")]
    public void ReproduceForTraining()
    {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        Debug.Log(
            "[DBG-101] Test spawn requested; scene=" +
            gameObject.scene.name, this);

        try
        {
            Vector3 position = CalculateSpawnPosition();
            Debug.Log(
                "[DBG-102] Spawn position=" + position,
                this);
        }
        catch (Exception exception)
        {
            // Giữ stack của exception; không tự tạo
            // message gây hiểu nhầm ở caller.
            Debug.LogException(exception, this);
        }
#endif
    }

    private Vector3 CalculateSpawnPosition()
    {
        // Khi spawnAnchor chưa gán, dòng này
        // cố ý gây NullReferenceException.
        return spawnAnchor.position + Vector3.up;
    }

    public bool TryGetSpawnPosition(
        out Vector3 position)
    {
        position = default(Vector3);

        if (spawnAnchor == null)
        {
            Debug.LogError(
                "[DBG-103] SpawnAnchor is not assigned " +
                "on this component.", this);
            return false;
        }

        position =
            spawnAnchor.position + Vector3.up;
        return true;
    }
}
```

### Thử trong Editor

1. **Để trống** `spawnAnchor` trong Inspector của `TraceLab`.
2. Trong menu context của component, chọn **Training/Reproduce NullReferenceException** (trên Unity version cho phép ContextMenu).
3. Console xuất hiện `DBG-101` và một `NullReferenceException` với frame thuộc `CalculateSpawnPosition`.
4. Nhấn vào stack frame của `ConsoleStackTraceDemo.cs` để tìm dòng `spawnAnchor.position`.
5. Gán một Transform hợp lệ vào `spawnAnchor`, chạy lại và xác nhận không còn exception.
6. Gọi `TryGetSpawnPosition` trong một script kiểm thử: nếu reference thiếu, method trả false và `DBG-103` cho biết **thiếu thiết lập nào**, thay vì làm hỏng một chuỗi callback khác.

### Vì sao dùng `Debug.LogException` thay cho tự in message?

`Debug.LogError(exception.Message)` chỉ có chuỗi mô tả; bạn có thể đánh mất **kiểu exception và stack trace gốc**. `Debug.LogException(exception, this)` giữ thông tin lỗi có ích và đính kèm context GameObject/Component để chọn nhanh trong Editor.

Nếu phải throw lại sau khi catch:

```csharp
catch (Exception)
{
    // Thực hiện cleanup tối thiểu nếu cần.
    throw;   // Giữ stack trace gốc của exception.
}
```

Tránh `throw exception;` hoặc `throw ex;` nếu mục tiêu là giữ nguyên stack trace của lỗi ban đầu; cách throw lại một biến exception thường làm thay đổi thông tin nguồn.

**Giới hạn:** phần cố tình gây exception chỉ được biên dịch dưới `UNITY_EDITOR || DEVELOPMENT_BUILD`. Trên build phát hành thông thường, `ReproduceForTraining` không làm gì. Nếu test trên thiết bị, dùng **Development Build** và gọi hàm từ test harness/nút debug của bản kiểm thử, không thêm một nút public có thể kích hoạt lỗi trong sản phẩm phát hành.

## 7. Log trong Editor khác log của Player build

Console của Editor rất hữu ích để gỡ lỗi scene và C#, nhưng **không tự là nơi chứa đầy đủ log của mọi bản build**. Player có runtime, filesystem, graphics API, permissions, platform và backend scripting riêng. Một lỗi chỉ xảy ra trên Android/iOS phải được kiểm tra bằng **log của chính Player đó**.

### Development Build nên dùng khi nào?

Khi tạo bản build phục vụ QA, bật **Development Build** trong Build Profiles/Build Settings theo phiên bản Unity đang dùng. Tùy nền tảng và phiên bản, có thể bật thêm **Script Debugging** để attach debugger và thu thông tin phục vụ điều tra.

- Development Build có thể cung cấp thêm thông tin và công cụ gỡ lỗi, nhưng **thay đổi overhead và hành vi build**; không dùng FPS từ bản này làm số đo tối ưu cuối cùng.
- Script Debugging hỗ trợ debugger managed khi nền tảng/IDE/backend cho phép; **không tự cung cấp native symbols** cho mọi crash.
- Release Build có thể ít log hơn, stack trace khác và compiler optimization/stripping mạnh hơn.
- Khi lỗi **chỉ xuất hiện trong release**, cần so sánh build options, scripting backend, managed stripping, graphics API và asset variants; không kết luận rằng lỗi tự mất chỉ vì Development Build chạy đúng.

### Các vị trí Player.log desktop thường gặp

| Nền tảng | Đường dẫn mặc định thường gặp | Cần lưu ý |
| --- | --- | --- |
| **Windows** | `%USERPROFILE%\AppData\LocalLow\<CompanyName>\<ProductName>\Player.log` | Dùng Company/Product Name từ Player Settings |
| **macOS** | `~/Library/Logs/<CompanyName>/<ProductName>/Player.log` | Phụ thuộc sandbox/phiên bản/cách phát hành |
| **Linux** | `~/.config/unity3d/<CompanyName>/<ProductName>/Player.log` | Phụ thuộc $HOME/XDG và cách launch |

Đây là **đường dẫn phổ biến**, không phải hợp đồng bất biến trên mọi Unity version, storefront, sandbox hoặc cách launch. Trên một số môi trường, log có thể được chuyển hướng qua command-line, stdout/stderr hoặc dịch vụ hệ thống. Nếu không thấy file, kiểm tra **Player Settings, build version, account OS, đường dẫn chạy và hướng dẫn logging của nền tảng** trước khi kết luận “không có log”.

**Editor log và Player log là hai nguồn khác nhau.** Editor log có thể chứa quá trình import/build; Player log thể hiện phiên runtime của ứng dụng. Khi báo bug, ghi rõ bạn đang đọc nguồn nào.

### Làm báo cáo có thể tái hiện

Kèm ít nhất:

- Unity version, render pipeline, scripting backend và **build ID**.
- OS/phiên bản, GPU và thiết bị, quality level liên quan.
- Các bước tái hiện, tần suất, scene/prefab hoặc save slot test.
- Lỗi đầu tiên và **stack trace đầy đủ** cùng mốc thời gian.
- Kết quả mong đợi và thực tế; ảnh/video nếu lỗi liên quan UI/hình ảnh.
- Có xảy ra trong Editor, Development Build hay Release Build.

Nếu chia sẻ Player.log, phải **lọc token, account ID, đường dẫn cá nhân, nội dung chat, thông tin thiết bị hoặc dữ liệu người chơi** theo chính sách sản phẩm. Không gửi toàn bộ log công khai khi có thông tin nhạy cảm.

## 8. Android: đọc Logcat trên thiết bị thật

Trên Android, Unity Player thường ghi các thông báo vào **Android Logcat**; không nên mong có cùng vị trí `Player.log` như Windows.

### Phương án A — Android Logcat trong Unity Editor

Khi project đã có package/tính năng hỗ trợ và thiết bị được kết nối, mở cửa sổ **Android Logcat** qua đường menu của phiên bản, ví dụ **Window > Analysis > Android Logcat**. Lọc:

- Thiết bị đúng (serial) và process/package của game.
- Các mức Error/Warning liên quan.
- Tag `Unity` hoặc tag của hệ Android/plugin gây lỗi.
- Thời điểm và PID của phiên app hiện tại; app restart sẽ đổi PID.

Cửa sổ/tooling thay đổi theo Unity version/package; nếu không có menu như trên, dùng `adb` hoặc công cụ Android Studio.

### Phương án B — adb từ Android SDK

Các lệnh tham khảo (chạy từ máy phát triển đã có Android SDK Platform Tools):

```bash
adb devices
adb logcat -v time -s Unity
```

`adb devices` xác nhận thiết bị đã được authorize và online. `adb logcat -v time -s Unity` lọc thông báo có tag Unity để dễ đọc. Tuy nhiên **lỗi Java, plugin, hệ thống, graphics driver hoặc native crash có thể dùng tag khác**, vì vậy khi cần điều tra crash hãy thu log rộng hơn rồi lọc theo package/PID và mốc thời gian.

Ví dụ Android báo:

```text
12-15 14:03:17.208 E Unity : NullReferenceException:
12-15 14:03:17.208 E Unity :   at HUDController.Refresh() ...
12-15 14:03:17.225 E AndroidRuntime: FATAL EXCEPTION: main
```

Một lỗi có nhãn `AndroidRuntime` có thể thuộc Java/Kotlin/plugin Android chứ không nhất thiết là exception managed C# của Unity. Cần đọc **caused by**, class/package liên quan và các dòng trước đó. Nếu có `Fatal signal 11 (SIGSEGV)`, điều tra theo **native crash/tombstone** và symbol; không sửa một `NullReferenceException` C# bất kỳ rồi khẳng định crash đã hết.

### Những lưu ý khi thu Android log

- Xác nhận **đúng thiết bị, đúng lần chạy, đúng package và PID**.
- Chụp log **trước lúc app bị kill hoặc bị restart** nếu log bị đẩy khỏi bộ đệm.
- Nhắc lại thao tác kiểm thử trong bản build có build ID/symbol phù hợp.
- Nếu chỉ thấy “app closes”, cần xem cả AndroidRuntime/native/graphics driver, không chỉ lọc tag Unity.
- Thử **pause/resume**, quyền lưu trữ/microphone nếu tính năng liên quan, background/foreground và tình trạng thiếu bộ nhớ; lỗi mobile có thể do lifecycle OS khác Editor.

Không lấy tên model điện thoại làm kết luận lỗi device-specific khi chưa so API, driver, RAM, OS version và cấu hình build.

## 9. iOS: log thiết bị, Xcode và crash report

Đối với iOS, thu log qua **Xcode** trên macOS, thiết bị/simulator tương thích và công cụ xem console/crash của hệ Apple.

Quy trình thực hành:

1. Build project Unity cho iOS, mở project Xcode đã được Unity tạo, cấu hình signing/profile theo dự án.
2. Chạy từ Xcode trên thiết bị được cấp quyền, mở **Debug console** để xem log runtime.
3. Khi lỗi chỉ xảy ra ngoài Xcode, xem **Devices and Simulators**, device logs hoặc các báo cáo crash tương ứng; đường menu thay đổi theo phiên bản Xcode.
4. Tìm phần mô tả exception, thread crashed, backtrace và **địa chỉ/hàm** có liên quan.
5. Đối chiếu build version, architecture, binary UUID và **dSYM** của đúng bản build để symbolicate.
6. Thử lại trên thiết bị thật vì simulator có phần cứng/ABI/graphics khác, không thay thế kiểm thử iPhone/iPad mục tiêu.

**Managed exception C# và native crash khác nhau:** một `Debug.LogException` có thể xuất trên console Xcode nhưng không làm process chết. Ngược lại, một crash trong mã native, plugin, Metal/driver hoặc memory access có thể chỉ hiện dưới dạng **native backtrace** hoặc OS crash report.

Nếu log hiển thị nhiều dòng như `0x000000010...` nhưng thiếu tên hàm, bạn có thể cần symbolication từ build tương ứng; không tự suy tên hàm chỉ bằng địa chỉ.

## 10. IL2CPP, symbols, stripping và sự khác nhau của stack trace

Unity có thể dùng **Mono** hoặc **IL2CPP** tùy platform và cấu hình. Đường sinh code, tối ưu và khả năng hiển thị stack trace không giống nhau.

| Trường hợp | Bằng chứng thường thấy | Điều cần làm |
| --- | --- | --- |
| **Managed C# exception, đầy đủ symbol** | Class.Method, source file/line | Xem frame dự án và dữ liệu tại vị trí lỗi |
| **Managed exception thiếu line info** | Chỉ Method/assembly, có thể thiếu dòng | Giữ debug metadata phù hợp bản build, tái hiện ở dev build |
| **IL2CPP native crash** | Địa chỉ native, thư viện, thread | Giữ symbol files/Unity symbols của đúng build, symbolicate |
| **Code stripping làm thiếu hành vi** | Type/method dùng reflection không có trong build | Kiểm tra managed stripping, link configuration và reflection usage |
| **Crash do native plugin** | Frame thuộc .so/.dll/.dylib hoặc SDK plugin | Thu symbol/plugin version, kiểm tra thread và native API |
| **Graphics driver/GPU hang** | Không có C# stack hữu ích; driver/OS messages | GPU capture, graphics API, device/driver, repro scene |

### Symbols phải khớp đúng binary

Một `dSYM` iOS hoặc bộ symbol Android/native được tạo từ **bản build A** không nhất thiết dùng được cho **bản build B**, dù project cùng version string. Mỗi build phát hành nên lưu:

- **Build ID và commit/revision source**.
- Unity version, scripting backend, platform/architecture.
- Symbol files tương ứng và bản lưu an toàn của artifacts cần cho symbolication.
- Mapping các phương thức/mã nguồn theo đúng commit.
- Phiên bản native plugins, package dependencies quan trọng.

**Không đưa native symbol đầy đủ hoặc file chứa bí mật vào gói phân phối công khai** ngoài yêu cầu nền tảng. Lưu symbols ở kho build artifact được phân quyền để phục vụ crash analysis.

### Vì sao release và development khác kết quả?

Debug metadata, compiler optimization, code stripping, scripting backend và các mã `#if DEVELOPMENT_BUILD` có thể làm đường chạy khác nhau. Vì vậy:

1. Reproduce bằng bản **giống người chơi** trước.
2. Thu log/crash report của build đó.
3. Tái hiện thêm với Development Build để có trace/debugger khi cần.
4. Nếu lỗi biến mất, so thay đổi cấu hình và tạo bản thử **chỉ đổi một yếu tố** (ví dụ stripping level), tránh sửa code thiếu bằng chứng.
5. Kiểm chứng cuối bằng build tương tự phát hành trên thiết bị mục tiêu.

## 11. Cấu hình stack trace và ghi log có ích, không gây nhiễu

Unity cho phép cấu hình stack trace theo loại thông báo, qua **Player Settings / Stack Trace Logging** hoặc API theo phiên bản:

```csharp
// Ví dụ chẩn đoán trong Development Build.
#if DEVELOPMENT_BUILD || UNITY_EDITOR
Application.SetStackTraceLogType(
    LogType.Error,
    StackTraceLogType.Full);
#endif
```

Mức trace như `None`, `ScriptOnly` hay `Full` tùy LogType và phiên bản giúp cân đối lượng dữ liệu. **Full stack cho mọi Log trong Update** có thể tạo log khổng lồ, ảnh hưởng CPU/I/O và khiến bạn bỏ lỡ lỗi quan trọng.

### Ghi log theo nguyên tắc nào?

Một thông báo hữu ích trả lời:

1. **Sự kiện gì?** `[SAVE-021]`, `[SPAWN-004]`, `[UI-002]`.
2. **Đối tượng hoặc bước nào?** Scene, prefab, checkpoint ID **không nhạy cảm**.
3. **Kỳ vọng gì, thực tế gì?** “Expected player prefab, received null”.
4. **Hệ quả là gì?** Bỏ spawn, retry, fallback hoặc dừng luồng.
5. **Có link về source/object không?** Dùng tham số `context` khi debug trong Editor.

Ví dụ:

```csharp
if (playerPrefab == null)
{
    Debug.LogError(
        "[SPAWN-004] Missing player prefab; " +
        "spawn request cancelled.",
        this);
    return;
}
```

**Giới hạn của context:** `this` giúp Unity Editor chọn đúng Component/GameObject. Trong Player.log hoặc crash native, context object reference không bảo đảm cung cấp đường dẫn Hierarchy dễ đọc; nếu cần, ghi **định danh gameplay không nhạy cảm** có cấu trúc, không log access token, mật khẩu, email người chơi hay toàn bộ JSON save.

### Tránh các kiểu log làm hỏng việc chẩn đoán

- **Spam mỗi frame:** nếu lỗi xảy ra 60 lần/giây, log trong `Update` có thể làm game chậm thêm; chỉ log khi trạng thái thay đổi, hoặc dùng rate limit.
- **Bắt exception rồi bỏ qua:** `catch (Exception) { }` có thể che hẳn nguyên nhân.
- **Đổi stack bằng throw sai:** khi cần rethrow, dùng `throw;`.
- **Ghi nhận thành công quá sớm:** request async chưa hoàn tất không nên log “Save uploaded successfully”.
- **Ghi đè exception root:** nhiều tầng catch rồi log exception liên tục tạo các bản sao khó đọc; chọn boundary chịu trách nhiệm log và chính sách throw rõ.
- **Log thông tin nhạy cảm:** dữ liệu account/cloud auth, đường dẫn riêng tư, nội dung chat, thông tin thanh toán phải được lọc trước khi lưu/chia sẻ.

## 12. C# nâng cao: giữ một số lỗi gần nhất trong bộ nhớ

Khi QA phát hiện lỗi không tái hiện đều, có thể giữ một **ring buffer giới hạn** các Error/Exception gần nhất để người kiểm thử xem lại. Ví dụ chỉ dùng bộ nhớ, **không upload hoặc ghi file tự động**.

Tạo `RecentErrorBuffer.cs`:

```csharp
using System.Collections.Generic;
using System.Text;
using UnityEngine;

public sealed class RecentErrorBuffer : MonoBehaviour
{
    private const int Capacity = 32;
    private const int MaxMessageLength = 240;
    private const int MaxStackLength = 1600;

    private struct ErrorRecord
    {
        public LogType type;
        public string message;
        public string stack;
    }

    private readonly Queue<ErrorRecord> recent =
        new Queue<ErrorRecord>();

    private void OnEnable()
    {
        // Callback này dành cho luồng main của Unity.
        Application.logMessageReceived += OnLogMessage;
    }

    private void OnDisable()
    {
        Application.logMessageReceived -= OnLogMessage;
    }

    private static string Clip(string value, int maxLength)
    {
        if (string.IsNullOrEmpty(value))
            return string.Empty;

        return value.Length <= maxLength
            ? value : value.Substring(0, maxLength);
    }

    private void OnLogMessage(
        string condition,
        string stackTrace,
        LogType logType)
    {
        if (logType != LogType.Error &&
            logType != LogType.Exception &&
            logType != LogType.Assert)
            return;

        if (recent.Count >= Capacity)
            recent.Dequeue();

        recent.Enqueue(new ErrorRecord
        {
            type = logType,
            message = Clip(condition, MaxMessageLength),
            stack = Clip(stackTrace, MaxStackLength)
        });

        // Không Debug.Log trong callback:
        // tránh vòng lặp logging đệ quy.
    }

    // Chỉ gọi khi QA yêu cầu xuất summary.
    // Phải kiểm tra/redact trước khi chia sẻ.
    public string BuildSummary()
    {
        StringBuilder text = new StringBuilder();

        foreach (ErrorRecord entry in recent)
        {
            text.AppendLine(entry.type + ": " +
                entry.message);
            text.AppendLine(entry.stack);
            text.AppendLine("---");
        }

        return text.ToString();
    }
}
```

### Cách sử dụng và giới hạn

1. Gắn script lên một Debug GameObject **sống xuyên suốt lượt kiểm thử**.
2. Tái hiện lỗi; callback `Application.logMessageReceived` ghi một số Error/Exception vào hàng đợi.
3. Một debug UI/harness có thể gọi `BuildSummary()` khi tester chủ động yêu cầu và hiển thị **nội bộ**, không upload tự động.
4. Chỉ giữ tối đa **32 record**, mỗi thông điệp và stack bị giới hạn độ dài để tránh bộ nhớ tăng không kiểm soát.

**Quan trọng:** ví dụ này dùng `Application.logMessageReceived`, gắn với callback trên **main thread** theo API Unity. Nếu cần thu log từ các thread khác, Unity có `Application.logMessageReceivedThreaded`; callback có thể được gọi từ **nhiều thread**, nên phải thiết kế synchronization và **không gọi UnityEngine API không thread-safe** ở đó. Không sửa script này bằng cách chỉ thay tên event rồi giữ nguyên `Queue<>` không khóa.

**Về quyền riêng tư:** giới hạn độ dài không tương đương **redaction**. Trước khi gửi summary tới server/support phải áp dụng chính sách lọc dữ liệu nhạy cảm, xin quyền/consent theo sản phẩm và kiểm soát retention. Không đưa raw tokens, cloud save payload, đường dẫn chứa tên người dùng hoặc nội dung cá nhân vào các field được log.

**Về crash native:** buffer nằm trong RAM của process Unity; nếu ứng dụng crash, dữ liệu có thể mất. Nó **không thay thế OS crash reporting, Logcat, Xcode hay symbolication**.

## 13. Quy trình tái hiện: một lỗi, một giả thuyết, một bản vá

Với lỗi HUD sau khi đổi scene, lập bảng trước khi sửa:

| Bước | Việc làm | Bằng chứng cần giữ |
| --- | --- | --- |
| **1. Reproduce** | Vào Scene A → Spawn player → Chuyển Scene B → Mở HUD | Video, version, số lần xảy ra |
| **2. Capture** | Mở Console/Player log, tìm NullReferenceException đầu tiên | Message, stack trace đầy đủ |
| **3. Locate** | Mở frame `HealthBarView.Refresh` và quan sát reference | Source revision, line, Inspector |
| **4. Hypothesis** | HUD được dựng trước khi player reference gán | Thứ tự callback/event rõ ràng |
| **5. Isolate** | Thử gán reference đúng, không đổi shader/audio cùng lúc | Trước/sau chỉ một thay đổi |
| **6. Fix** | Đảm bảo HUD subscribe sau spawn và unsubscribe khi unload; validate reference | Test logic và lifecycle |
| **7. Verify** | Chạy lại 10 lần, kể cả scene unload và object pooling | Không còn lỗi, UI đúng |
| **8. Target** | Build trên Android/iOS/desktop được hỗ trợ | Log thiết bị và hình ảnh thực tế |

### Khi có nhiều nguyên nhân khả dĩ

Nếu stack trace cho thấy `HealthBarView.Refresh` nhưng null có thể là `player` hoặc `fillImage`:

1. Kiểm tra Inspector, prefab asset và prefab variant: field nào thực sự chưa gán?
2. Xác định field có thể thay đổi khi scene load/unload hoặc object pool trả object.
3. Tạo log/guard **tại nguồn nhận dependency**, ví dụ `Initialize(PlayerHealth health)`.
4. Nếu cần, đặt breakpoint trong Development Build/Editor và xem giá trị object tại thời điểm lỗi.
5. Không thêm `FindObjectOfType` mỗi frame để chữa mọi reference; nó có thể chọn nhầm instance và che lifecycle sai.

### Khi không có exception nhưng game vẫn sai

Một UI không hiển thị do `CanvasGroup.alpha = 0` hoặc camera culling mask không đúng thường **không tạo stack trace**. Khi ấy:

- Kiểm tra active state, hierarchy, material/render pipeline, input và scene object.
- Dùng assertions/guard cho bất biến cần thiết.
- Kết hợp Frame Debugger, Profiler, Physics Debugger hoặc công cụ phù hợp loại lỗi.
- Đưa vào một test có **expected vs actual**, không cố tạo exception chỉ để có log.

## 14. Bảng lỗi thiết bị và hướng lấy bằng chứng

| Tình huống | Nguồn log/trace ưu tiên | Điều không nên làm |
| --- | --- | --- |
| Editor không vào Play vì CS lỗi | Console, compiler message | Sửa runtime script ngẫu nhiên |
| Editor Play lỗi null trong HUD | Console + stack C# + Inspector | Chỉ đọc message mà bỏ qua call stack |
| Windows build chạy sai scene | `Player.log` + build data + scene settings | Giả định Console Editor chứa log build |
| Android app thoát khi mở camera | Logcat theo package/PID, Java/native, Unity | Chỉ lọc tag Unity rồi kết luận |
| iOS crash khi đổi scene | Xcode/device crash report, dSYM đúng build | Dùng symbol file của build khác |
| IL2CPP stack không có line | Build metadata/symbol/debug config | Đoán tên hàm chỉ từ địa chỉ |
| Crash native không có C# exception | OS/native stack, dump, memory/driver logs | Coi “không NullReferenceException” là không có lỗi |
| Phần mềm chỉ treo (hang) | Thread stacks, profiler, watchdog/ANR logs | Chờ exception tự xuất hiện |
| Lỗi sau load asset bất đồng bộ | Log load, callback state, cancellation, scene lifetime | Chỉ sửa consumer cuối cùng |
| Release lỗi nhưng Dev build không lỗi | So build options, stripping, timing, source revision | Đánh dấu bug đã hết vì Dev build chạy được |
| Thiết bị chỉ lỗi khi thiếu mạng | Timeout/auth/cloud sync log đã lọc bí mật | Ghi access token vào log để dễ kiểm tra |
| Log quá nhiều, khó thấy nguồn | Lọc theo event ID, tránh spam, tìm lỗi đầu tiên | Xóa log liên tục trước khi lưu bằng chứng |

**Lỗi hiệu năng** cũng cần điều tra bằng thời gian CPU/GPU và memory chứ không chỉ Console. Một drop từ 60 FPS xuống 20 FPS có thể không phát một dòng Error nào; đo frame time qua Unity Profiler và GPU tooling trên thiết bị đích.

## 15. Ma trận kiểm thử Console, stack trace và thiết bị

Tạo scene `DiagnosticsLab` chứa `TraceLab`, một UI/prefab đơn giản và `RecentErrorBuffer`. Dùng một **Development Build thử nghiệm** để kiểm tra phần Player.

| Mã | Phép thử | Kết quả mong đợi |
| --- | --- | --- |
| **DB-01** | Gọi `ReproduceForTraining` khi `spawnAnchor=null` | Có lỗi NullReferenceException và frame nguồn |
| **DB-02** | Gán `spawnAnchor` hợp lệ rồi chạy lại | Không còn exception |
| **DB-03** | Gọi `TryGetSpawnPosition` khi thiếu field | Trả false, có Error với context hữu ích |
| **DB-04** | Bật/tắt Collapse với một lỗi lặp | Hiểu đúng số lần và các message khác nhau |
| **DB-05** | Dùng Clear on Play, chạy hai lượt có kiểm soát | Không nhầm log cũ với lỗi mới |
| **DB-06** | Nhấn frame `Assets/Scripts` | Mở đúng source của build/source revision |
| **DB-07** | Thử lỗi load prefab và các lỗi HUD kéo theo | Phát hiện root cause sớm hơn exception sau |
| **DB-08** | Bật Stack Trace Logging phù hợp | Có mức trace mong muốn, không log spam quá nhiều |
| **DB-09** | Bật/tắt GameObject có `RecentErrorBuffer` | Không đăng ký callback hai lần |
| **DB-10** | Phát hơn 32 Error/Exception trong lab | Queue giới hạn 32 entry, không tăng vô hạn |
| **DB-11** | Build Windows/macOS/Linux nếu target | Đọc được Player log đúng build |
| **DB-12** | Android Development Build | Lấy log qua Unity Android Logcat/adb |
| **DB-13** | Android plugin/native crash test có kiểm soát | Thu được tag/thread/tombstone phù hợp; không chỉ Unity tag |
| **DB-14** | iOS device build (nếu target) | Xcode/device logs và symbols đúng binary |
| **DB-15** | IL2CPP test build thiếu line info | Ghi nhận giới hạn, symbolicate với artifacts đúng |
| **DB-16** | So Editor/Development/Release | Biết config khác nhau, không kết luận từ một môi trường |
| **DB-17** | Tắt mạng/đổi scene khi callback async đang chờ | Ghi đúng event/cancellation, không làm rò reference |
| **DB-18** | Review log trước khi chia sẻ cho support | Không lộ token, mật khẩu, PII, save payload |
| **DB-19** | Reproduce 10 lần trước và sau fix | Lỗi không tái xuất; chức năng chính vẫn đúng |
| **DB-20** | Player build trên thiết bị đích | Thu thập lỗi/hiệu năng bằng đúng công cụ nền tảng |

**Không coi các ca mobile đã PASS chỉ vì thử trong Editor.** Nếu dự án không hỗ trợ iOS hoặc Android, đánh dấu **N/A + lý do**. Với các ca cố ý gây crash/native fault, chỉ tiến hành trong **môi trường kiểm thử cô lập và có công cụ phù hợp**; không làm hỏng dữ liệu thật của người chơi.

## 16. Bài tập thực hành và đáp án tự đối chiếu

**Bối cảnh:** một game 3D **GAME_UNITY** có `PlayerSpawner`, `GameHud` và `HealthBarView`. Khi tải scene gameplay, Console báo:

```text
[SPAWN-001] Player prefab requested: Hero
NullReferenceException: Object reference not set to an instance of an object
HealthBarView.Refresh () (at Assets/Scripts/UI/HealthBarView.cs:45)
GameHud.OnPlayerSpawned () (at Assets/Scripts/UI/GameHud.cs:72)
PlayerSpawner.Spawn () (at Assets/Scripts/Gameplay/PlayerSpawner.cs:118)
```

Trong một lượt thử khác trên Android, app thoát sau khi gọi một plugin, nhưng Console Editor **không có** exception cùng thời điểm.

### Đề bài

1. Xác định **loại lỗi**, frame đáng kiểm tra trước và chuỗi caller trong log Editor.
2. Liệt kê **ít nhất ba** reference/lifecycle có thể gây null ở `HealthBarView.Refresh`; mô tả cách kiểm chứng từng giả thuyết.
3. Tạo `DiagnosticsLab`, gắn `ConsoleStackTraceDemo`, để trống `spawnAnchor` rồi chạy phép tái hiện.
4. Đọc stack trace và mở frame trong IDE, sau đó gán Transform rồi kiểm chứng lỗi biến mất.
5. Bật `RecentErrorBuffer`, phát nhiều lỗi kiểm thử và xem giới hạn 32 record; giải thích vì sao không được chia sẻ raw summary nếu chứa dữ liệu nhạy cảm.
6. Lập checklist thu log của bản **Windows Player** và bản **Android** cùng build ID tương ứng.
7. Trong tình huống Android app thoát không có C# exception, chỉ ra vì sao cần thu Logcat rộng hơn tag Unity và phân biệt native/Java managed crash.
8. Giả sử Android IL2CPP chỉ báo địa chỉ native; xác định cần những artifact nào để symbolicate đúng.
9. Thiết kế một bug report nêu môi trường, bước tái hiện, expected/actual, log và giả thuyết.
10. Chạy các ca DB-01–DB-20 phù hợp; ghi rõ chưa thể kiểm chứng nếu không có thiết bị hoặc native symbols.

### Tự đối chiếu

**A. Frame nào kiểm tra đầu tiên?**

`HealthBarView.Refresh()` tại `Assets/Scripts/UI/HealthBarView.cs:45`. Đó là nơi trace báo lỗi phát sinh; cần xem biểu thức ở dòng 45 để xác định field nào null. `GameHud.OnPlayerSpawned` và `PlayerSpawner.Spawn` cho biết đường gọi dẫn đến lỗi.

**B. Có thể có những nguyên nhân nào?**

Ví dụ `health` chưa gán khi HUD được khởi tạo, `Image fillImage` bị thiếu trong prefab variant, hoặc player đã bị Destroy/unload trước khi callback chạy. Cần kiểm tra Inspector, thứ tự sự kiện, lifetime và code cập nhật. Không kết luận “HUD hỏng” chỉ từ tên method.

**C. Vì sao dùng `Debug.LogException(ex, this)`?**

Vì nó ghi kiểu exception, stack trace và context component. Chỉ in `ex.Message` thường không cung cấp đủ đường đi để điều tra.

**D. Nếu lỗi chỉ xảy ra trên Android, tại sao Console Editor không đủ?**

Vì Player Android có runtime, plugins, permissions, graphics API và lifecycle riêng. Thu Logcat theo **đúng package/PID và mốc thời gian**, kiểm tra cả AndroidRuntime/native thay vì chỉ Unity logs.

**E. Nếu trace chỉ có địa chỉ native?**

Giữ crash report, binary và **symbol files của đúng build/architecture**, cộng build ID/source revision và plugin versions để symbolicate. Không đoán source line từ một địa chỉ không có symbol.

**F. Nếu một log báo lỗi hàng nghìn lần trong vài giây thì sao?**

Kiểm tra callback hoặc `Update` đang chạy lặp, dùng Collapse để nhận biết tần suất nhưng tắt Collapse khi cần thứ tự sự kiện. Rate limit log; không dùng log spam như một cách sửa.

**G. Khi nào một NullReferenceException biến mất vẫn chưa có nghĩa bug được sửa?**

Khi code chỉ `return` sớm làm HUD không cập nhật hoặc player vẫn không spawn. Phải xác minh **chức năng mong đợi**, không chỉ sự vắng mặt của Error.

**H. `Application.logMessageReceived` có thu mọi native crash không?**

Không. Nó là callback log trong runtime Unity; một process crash có thể không kịp chạy callback hoặc lưu buffer. Phải kết hợp Player logs, OS crash reports, Logcat/Xcode và symbols.

## 17. Ghi nhớ

- **Console là nơi đọc dấu hiệu**, không phải công cụ tự tìm nguyên nhân gốc.
- **Đọc message và stack trace cùng nhau:** loại lỗi, frame đầu tiên của dự án, caller, lifecycle và dữ liệu tại thời điểm lỗi.
- **Tìm lỗi đầu tiên liên quan**, tránh sửa hàng loạt exception dây chuyền sau một lỗi load/khởi tạo.
- **Compiler, runtime, asset, shader và native crash** cần công cụ điều tra khác nhau.
- **Editor Console không thay Player log**: desktop có log riêng; Android dùng Logcat; iOS dùng Xcode/device crash reports.
- **Development Build/Script Debugging** giúp điều tra nhưng có khác biệt với Release; **IL2CPP/native crash** có thể cần symbols khớp chính xác binary.
- **Log có context và ID sự kiện** tốt hơn thông báo chung chung, nhưng phải tránh spam và bảo vệ dữ liệu người chơi.
- **Debug.LogException** giữ stack; **rethrow bằng `throw;`** khi cần bảo toàn nguồn lỗi.
- **Không lấy việc “hết Error” làm tiêu chí duy nhất**: phải xác nhận game hoạt động đúng và test hồi quy trên thiết bị đích.

Khi xử lý lỗi trong **GAME_UNITY**, hãy giữ một nguyên tắc: **“Dữ kiện nào chỉ ra vị trí phát hiện lỗi, dữ kiện nào chứng minh nguyên nhân, và kiểm thử nào xác nhận bản vá?”** Đọc Console, stack trace và thông báo từ đúng thiết bị theo quy trình đó sẽ biến một thông báo khó hiểu thành một giả thuyết có thể kiểm chứng, thay vì một chuỗi chỉnh sửa mò mẫm.
