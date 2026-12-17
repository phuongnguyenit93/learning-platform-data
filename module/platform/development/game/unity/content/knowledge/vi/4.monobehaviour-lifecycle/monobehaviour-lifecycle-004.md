# Quản lý OnDisable, OnDestroy và dọn tài nguyên

Trong Unity, một `MonoBehaviour` có thể được bật, tắt, đưa vào một GameObject không hoạt động, hủy khỏi Scene hoặc bị ảnh hưởng bởi việc tải lại script. Mỗi chuyển đổi có thể khiến những công việc đang chạy — đăng ký sự kiện, coroutine, tác vụ bất đồng bộ, tài nguyên được tạo trong lúc chơi — cần được dừng hoặc thu hồi đúng thời điểm. Nếu bỏ qua, trò chơi có thể gọi callback trên đối tượng không còn hoạt động, tạo các subscription trùng lặp, giữ tài nguyên lâu hơn cần thiết hoặc gặp lỗi khi chuyển Scene.

Bài thuộc chương **MonoBehaviour** của **GAME_UNITY**. Bối cảnh là phát triển và phát hành trò chơi với Unity: tổ chức Scene, GameObject và Prefab; lập trình C#; sử dụng vật lý, đồ họa và âm thanh; quản lý Asset và đo hiệu năng trên thiết bị đích. Trọng tâm ở đây là phân biệt **`OnDisable`, `OnDestroy`** và xác định **ai chịu trách nhiệm dọn tài nguyên nào**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khi nào `OnDisable()` và `OnDestroy()` được gọi, điểm giống/khác và giới hạn của từng callback.
- Phân biệt tắt riêng `MonoBehaviour.enabled`, tắt `GameObject.SetActive(false)` và hủy bằng `Destroy`.
- Đăng ký sự kiện trong `OnEnable` và hủy đăng ký tương ứng trong `OnDisable`, tránh callback thừa khi bật/tắt liên tục.
- Quản lý coroutine, timer, task bất đồng bộ và các tham chiếu tới đối tượng có vòng đời ngắn.
- Thu hồi đúng tài nguyên do Component **sở hữu** bằng `Destroy` hoặc `Dispose`; tránh hủy nhầm Asset hay tài nguyên dùng chung.
- Thực hành trên Unity Editor, kiểm tra thứ tự callback và nhận diện lỗi khi chuyển Scene, thoát Play Mode hoặc tái sử dụng đối tượng.

## 2. Đặt `OnDisable` và `OnDestroy` vào vòng đời MonoBehaviour

Một luồng phổ biến với GameObject đang hoạt động là:

```mermaid
flowchart TD
    A["GameObject/Component được tạo và kích hoạt"] --> B["Awake()"]
    B --> C["OnEnable()"]
    C --> D["Start() và các lượt Update()"]
    D --> E{"Điều gì xảy ra tiếp?"}
    E -->|"Component hoặc GameObject bị tắt"| F["OnDisable()"]
    F -->|"Được bật lại"| C
    E -->|"Component/GameObject bị hủy"| G["OnDisable() nếu đang enabled/active"]
    G --> H["OnDestroy() khi đối tượng bị hủy"]
```

Sơ đồ biểu diễn **trường hợp điển hình**, không phải lời hứa về thứ tự mọi callback trong mọi hoàn cảnh. Có thể có đối tượng bắt đầu ở trạng thái không hoạt động, Component chưa từng được bật, đối tượng được tạo động, Scene được tải/giải phóng, hoặc Editor đang reload script. Với các GameObject khác nhau, **không nên giả định một thứ tự tuyệt đối** giữa callback của chúng.

### 2.1. Các callback liên quan

| Callback | Vai trò chính | Gợi ý công việc |
| --- | --- | --- |
| `Awake()` | Khởi tạo nội bộ khi Unity nạp instance script trong vòng đời thích hợp. | Thiết lập trạng thái, tìm Component bắt buộc, tạo tài nguyên cần sống suốt vòng đời instance. |
| `OnEnable()` | Script trở thành enabled **và** hoạt động trong Hierarchy. Có thể được gọi nhiều lần. | Đăng ký event, bắt đầu công việc cần chạy **chỉ lúc hoạt động**. |
| `Start()` | Thực thi một lần trước lần cập nhật đầu tiên của script khi nó enabled, theo vòng đời thông thường. | Khởi động gameplay phụ thuộc vào những thiết lập ban đầu. |
| `OnDisable()` | Script không còn enabled/active; còn có thể được gọi khi đối tượng bị hủy hoặc script reload. | Hủy đăng ký event, dừng công việc gắn với trạng thái hoạt động. |
| `OnDestroy()` | Đối tượng/Component đi tới cuối vòng đời và bị hủy. | Dọn tài nguyên riêng còn thuộc quyền sở hữu instance. |

**Điểm mấu chốt:** `OnDisable` có thể xảy ra **nhiều lần** theo chu kỳ bật/tắt; `OnDestroy` gắn với **kết thúc vòng đời** và không có chuyện khôi phục chính instance đã bị hủy để bật lại.

### 2.2. Hai cách tắt khác nhau

```csharp
// Chỉ tắt một Behaviour cụ thể:
myComponent.enabled = false;

// Tắt GameObject và toàn bộ cây con trong Hierarchy:
gameObject.SetActive(false);
```

- Khi gán `myComponent.enabled = false`, Component đó ngừng được Unity gọi các callback cập nhật thông thường như `Update`; các Component khác trên GameObject vẫn có thể tiếp tục chạy.
- Khi gọi `gameObject.SetActive(false)`, GameObject không còn active trong Hierarchy, khiến các Component phụ thuộc trạng thái hoạt động bị vô hiệu hóa; đối tượng con cũng chịu ảnh hưởng của trạng thái cha.
- `activeSelf` là trạng thái Active **được đặt trên chính GameObject**; `activeInHierarchy` phản ánh trạng thái thực tế sau khi xét cả cha. Chúng có thể khác nhau.
- `OnDisable` xảy ra khi MonoBehaviour chuyển từ trạng thái hoạt động sang không hoạt động. Nếu một Component vốn đã disabled hoặc chưa từng enabled, không nên giả định mọi thao tác tắt cha sẽ tạo thêm một callback `OnDisable` mới.

> Tắt GameObject không đồng nghĩa hủy GameObject. Nếu dự định bật lại, hãy giữ các tài nguyên cần dùng lại theo vòng đời đó; dọn quá mức trong `OnDisable` có thể khiến việc tái kích hoạt lỗi hoặc phải tạo lại tài nguyên liên tục.

## 3. OnDisable — đóng những công việc chỉ cần khi đang hoạt động

`OnDisable()` là một phương thức vòng đời của `MonoBehaviour`. Unity gọi nó khi Behaviour bị vô hiệu hóa, GameObject không còn active trong Hierarchy hoặc trong những tình huống như chuẩn bị hủy đối tượng và reload script. Đây thường là nơi **ngắt các mối liên hệ tạm thời**:

1. **Hủy đăng ký sự kiện** từ đối tượng khác để đối tượng đã tắt không còn nhận thông báo.
2. **Dừng coroutine/timer** được tạo để phục vụ hoạt động hiện tại.
3. **Hủy hoặc báo hủy tác vụ bất đồng bộ** do lần bật hiện tại khởi chạy.
4. **Bỏ đăng ký callback** với hệ thống đầu vào, UI, gameplay hoặc một dịch vụ lâu sống hơn.
5. **Đưa trạng thái tạm thời về an toàn**, ví dụ ngừng hiệu ứng hoặc trả các khóa điều khiển do Component đang giữ.

Đối xứng thường gặp:

```csharp
private void OnEnable()
{
    source.Damaged += HandleDamage;
}

private void OnDisable()
{
    source.Damaged -= HandleDamage;
}
```

Đoạn trên minh họa ý tưởng, chỉ an toàn khi `source` luôn tồn tại và không bị thay đổi trong khoảng thời gian đã đăng ký. Bài thực hành ở mục 7 sẽ kiểm tra `null` và giữ lại nguồn thực sự đã được đăng ký để tránh hủy nhầm ở một nguồn khác.

### 3.1. Tại sao phải hủy đăng ký event?

Một C# event thông thường giữ tham chiếu đến delegate/callback đã đăng ký. Nếu **nguồn phát sự kiện còn sống lâu hơn** người nghe, subscription có thể khiến đối tượng nghe vẫn bị tham chiếu từ managed code, hoặc khiến callback được gọi ngay khi Component đã bị tắt. Với static event hoặc dịch vụ tồn tại qua Scene, hậu quả càng dễ thấy.

Ví dụ sai:

```csharp
private void OnEnable()
{
    GameEvents.ScoreChanged += UpdateScoreUI;
}

// Thiếu OnDisable để hủy đăng ký.
```

Nếu UI được bật/tắt nhiều lần, một số thiết kế sai còn đăng ký thêm lần nữa mà không hủy lần trước. Khi sự kiện xảy ra, UI có thể cập nhật nhiều lần hoặc cố dùng tham chiếu tới đối tượng đã bị hủy.

Việc `OnDisable` hủy đăng ký không phải là hình thức "xóa event"; nó **gỡ đúng handler của instance này** khỏi nguồn sự kiện. Đừng tùy tiện xóa toàn bộ người nghe mà hệ thống khác đã đăng ký.

### 3.2. Đừng làm việc nặng khi bật/tắt liên tục

Một đối tượng được dùng theo mô hình pool có thể bị `SetActive(false)` rồi `SetActive(true)` hàng trăm lần. Nếu mỗi lần `OnDisable` đều `Destroy` một Material và mỗi lần `OnEnable` lại tạo Material mới, bạn sẽ tạo áp lực cấp phát và giải phóng không cần thiết.

Hãy phân biệt:

- **Tài nguyên chỉ cần khi active:** subscription, vòng lặp mô phỏng, tác vụ liên quan tới hiệu ứng đang phát → bắt đầu ở `OnEnable`, đóng ở `OnDisable`.
- **Tài nguyên thuộc vòng đời instance:** Material runtime riêng, bộ đệm native, dữ liệu đã cấp phát để tái sử dụng khi bật lại → tạo một lần theo nhu cầu, thu hồi ở `OnDestroy` hoặc tại một điểm đóng vòng đời được kiểm soát.

Không có quy tắc "mọi thứ phải dọn trong `OnDisable`": thời điểm dọn phụ thuộc **ý nghĩa sở hữu** và nhu cầu tái sử dụng.

## 4. OnDestroy — dọn tài nguyên khi đối tượng kết thúc vòng đời

`OnDestroy()` được Unity gọi khi Component hoặc GameObject bị hủy, chẳng hạn sau yêu cầu `Destroy` hoặc trong quá trình unload Scene chứa đối tượng. Đây là nơi thích hợp để **giải phóng tài nguyên do chính instance sở hữu** mà không cần giữ lại cho lần bật tiếp theo.

Ví dụ các tài nguyên cần đánh giá:

- Material/Texture/Mesh tạo động bằng `new Material(...)`, `new Texture2D(...)` hoặc `new Mesh()` cho riêng instance.
- Buffer native, `NativeArray<T>`, `NativeList<T>` và tài nguyên dạng `IDisposable` do script cấp phát.
- Handle tải Asset, phiên làm việc hoặc native handle mà script đã nhận **quyền sở hữu** và phải release.
- Tác vụ còn đang chạy, event còn đăng ký, callback với dịch vụ bên ngoài — nếu chưa đóng ở `OnDisable` hoặc cần phương án dự phòng.

### 4.1. Phân biệt `Destroy` và `Dispose`

| Thao tác | Đối tượng phù hợp | Ý nghĩa |
| --- | --- | --- |
| `Destroy(gameObject)` | `GameObject` trong runtime | Yêu cầu Unity hủy GameObject và Component của nó. |
| `Destroy(component)` | Component có thể hủy | Yêu cầu Unity gỡ/hủy Component đó; không mặc định hủy toàn bộ GameObject. |
| `Destroy(materialInstance)` | `UnityEngine.Object` tạo động và sở hữu | Trả lại tài nguyên Unity native đã cấp phát cho instance đó. |
| `resource.Dispose()` | Tài nguyên .NET/native implement `IDisposable` | Gọi giao thức giải phóng của chính kiểu tài nguyên. |
| `Addressables.Release(handle)` | Handle Addressables thuộc trách nhiệm release của chủ sở hữu | Trả tham chiếu tới tài nguyên được quản lý bằng cơ chế Addressables. |

Không dùng `Dispose` một cách máy móc cho mọi Unity Object. Ngược lại, không dùng `Destroy` để thay thế `Dispose` cho một `NativeArray` hay đối tượng .NET thực thi `IDisposable`.

`Destroy` trong Play Mode thường được Unity xử lý **sau vòng cập nhật hiện tại**, trước khi dựng hình, nên đừng giả định đối tượng biến mất tức thời ngay trong cùng câu lệnh. `DestroyImmediate` chủ yếu phục vụ ngữ cảnh chỉnh sửa trong Editor và có các rủi ro riêng; không dùng nó như lựa chọn mặc định để dọn đối tượng gameplay.

### 4.2. Giới hạn không thể bỏ qua của `OnDestroy`

Unity chỉ bảo đảm gọi `OnDestroy` cho những GameObject **đã từng active** trong vòng đời tương ứng. Vì thế, không nên dựa vào `OnDestroy` của GameObject **chưa từng active** như một cơ chế giải phóng duy nhất cho tài nguyên được cấp phát từ bên ngoài vòng đời MonoBehaviour.

Ngoài ra, đừng coi `OnDestroy` là nơi duy nhất **lưu dữ liệu quan trọng**. Trên thiết bị di động, việc ứng dụng bị hệ điều hành kết thúc đột ngột có thể không cho các callback thoát/chấm dứt chạy đầy đủ. Dữ liệu cần duy trì lâu dài nên được checkpoint tại những thời điểm phù hợp; ở mobile có thể kết hợp với `OnApplicationPause` và chiến lược lưu riêng.

**Không phụ thuộc vào thứ tự hủy giữa các GameObject.** Khi unload Scene, các đối tượng có thể cùng bị hủy; trong `OnDestroy` của một đối tượng, một dịch vụ khác mà bạn muốn gọi có thể đã bị hủy hoặc đang hủy. Tốt hơn nên tháo subscription trước, kiểm tra đối tượng còn hợp lệ và gom trách nhiệm giải phóng tài nguyên vào nơi sở hữu rõ ràng.

## 5. Bảng chọn thời điểm dọn tài nguyên

| Tài nguyên / công việc | Tạo hoặc đăng ký | Dọn hoặc ngắt | Vì sao? |
| --- | --- | --- | --- |
| Event handler từ nguồn gameplay bên ngoài | `OnEnable` | `OnDisable` | Chỉ nhận sự kiện khi Component hoạt động; tránh subscriber trùng lặp. |
| Coroutine chỉ phục vụ hiệu ứng đang active | `OnEnable` | `OnDisable` | Hiệu ứng không tiếp diễn sau khi bị tắt. |
| Listener Input System/UI hay callback của dịch vụ còn sống | `OnEnable` hoặc lúc bắt đầu sử dụng | `OnDisable` hoặc khi không còn sử dụng | Ngăn callback chạy trên đối tượng không còn nhận input. |
| Task tải dữ liệu gắn với lần bật hiện tại | Khi bắt đầu yêu cầu | Hủy ở `OnDisable`; kết thúc/thu hồi sau khi task dừng | Tránh kết quả đến muộn ghi vào UI/Component đã tắt. |
| Material runtime riêng được dùng qua nhiều lần bật/tắt | `Awake` hoặc tạo theo nhu cầu | `OnDestroy` | Giữ lại cho lần bật kế tiếp; giải phóng khi hết vòng đời. |
| `NativeArray` cấp phát `Allocator.Persistent` cho instance | Khi cần, thường trong `Awake` | Khi chủ sở hữu kết thúc, thường `OnDestroy` | Native memory không được quản lý tự động như đối tượng C# thông thường. |
| Material/Prefab/AudioClip/ScriptableObject **Asset dùng chung** | Tham chiếu từ Project/Inspector | Thường **không `Destroy` bởi từng subscriber** | Từng người dùng không sở hữu Asset gốc. |
| GameObject được `Instantiate` để dùng tạm | Khi spawn | `Destroy` hoặc trả về pool khi hết sử dụng | Cần chọn rõ cơ chế sở hữu và tái sử dụng. |

Với **object pooling**, "trả về pool" thường là kết thúc một **phiên sử dụng** chứ không phải hủy instance. `OnDisable` có thể dùng để dừng các hoạt động của phiên đó. `OnDestroy` chỉ chạy nếu instance thực sự bị hủy.

## 6. Coroutine, async và tài nguyên: những bẫy dễ bỏ sót

### 6.1. Coroutine không tự dừng chỉ vì `MonoBehaviour.enabled = false`

Đây là điểm thường gây nhầm:

- Khi **GameObject** bị `SetActive(false)`, coroutine đang chạy trên MonoBehaviour thuộc GameObject đó sẽ bị Unity dừng.
- Khi **MonoBehaviour bị hủy**, coroutine của nó bị dừng.
- Khi **chỉ đặt `component.enabled = false`**, coroutine đã khởi chạy trên Component đó **không mặc nhiên dừng**.

Vì vậy, nếu coroutine phải dừng khi Component không còn active, hãy **giữ handle và dừng rõ ràng trong `OnDisable`**, không chỉ dựa vào cách Unity dừng coroutine khi GameObject inactive.

```csharp
using System.Collections;
using UnityEngine;

public class BlinkExample : MonoBehaviour
{
    private Coroutine blinkRoutine;

    private void OnEnable()
    {
        blinkRoutine = StartCoroutine(BlinkLoop());
    }

    private void OnDisable()
    {
        if (blinkRoutine != null)
        {
            StopCoroutine(blinkRoutine);
            blinkRoutine = null;
        }
    }

    private IEnumerator BlinkLoop()
    {
        while (true)
        {
            Debug.Log("Đang nhấp nháy...", this);
            yield return new WaitForSeconds(1f);
        }
    }
}
```

`StopCoroutine(blinkRoutine)` chỉ dừng coroutine mà handle này đại diện. `StopAllCoroutines()` dừng mọi coroutine chạy **trên MonoBehaviour hiện tại**, nên có thể làm gián đoạn các công việc khác không liên quan nếu dùng bừa bãi.

### 6.2. Tác vụ `async/await` cần cơ chế hủy riêng

Một `Task` C# không giống coroutine Unity. Tắt GameObject không tự động hủy mọi task bất đồng bộ đã chạy. Nếu task tải dữ liệu rồi cập nhật UI, kết quả có thể đến sau khi UI đã bị tắt hoặc hủy.

Hướng thiết kế:

1. Tạo một `CancellationTokenSource` cho **phiên hoạt động** ở `OnEnable` hoặc trước khi bắt đầu task.
2. Truyền `CancellationToken` vào những API hỗ trợ cancellation.
3. Trong `OnDisable`, yêu cầu hủy; khi tác vụ hoàn tất hoặc đã xử lý hủy, giải phóng nguồn token đúng cách.
4. Sau mỗi `await` có thể trả kết quả muộn, kiểm tra cancellation/vòng đời trước khi động tới Unity Object.
5. Luôn xử lý ngoại lệ, kể cả `OperationCanceledException`; không để task bị bỏ quên hoặc cập nhật Unity API từ thread không phù hợp.

`CancellationToken` chỉ **phát tín hiệu yêu cầu hủy**; thư viện hoặc đoạn mã đang thực thi phải hợp tác với yêu cầu đó. `Cancel()` không bảo đảm công việc đã dừng hoàn toàn tại thời điểm phương thức trả về.

### 6.3. Tham chiếu Unity Object đã bị hủy

Các đối tượng kế thừa `UnityEngine.Object` có cách so sánh với `null` đặc biệt. Một tham chiếu C# vẫn có thể còn tồn tại sau khi đối tượng native phía Unity đã bị hủy; trong trường hợp đó toán tử so sánh `object == null` của Unity có thể cho biết đối tượng đã bị hủy.

```csharp
if (targetRenderer != null)
{
    targetRenderer.enabled = false;
}
```

Kiểm tra này hữu ích với đối tượng Unity có thể đã bị hủy. Nhưng một lần kiểm tra `null` không giải quyết mọi tình huống vòng đời: tốt hơn hãy tránh giữ tham chiếu lâu không cần thiết, ngắt callback khi tắt và xác định ai chịu trách nhiệm tạo/hủy đối tượng.

### 6.4. Dọn sạch khi reload script và khi tắt Domain Reload

Trong Editor, `OnDisable` cũng có thể được gọi trong chu kỳ **biên dịch/tải lại script**, sau đó `OnEnable` được gọi lại khi thích hợp. Vì vậy, mã đăng ký/hủy đăng ký phải đủ an toàn để chạy qua nhiều chu kỳ.

Khi bật tùy chọn **Enter Play Mode Options** và vô hiệu hóa **Domain Reload**, trạng thái `static` có thể còn tồn tại qua các lần vào Play Mode. Một static event không được reset có thể giữ handler không còn hợp lệ hoặc khiến số người nghe tích lũy. Các hệ thống dùng static event nên có **chiến lược reset và đăng ký lại rõ ràng**, chẳng hạn khởi tạo lại state khi vào Play Mode bằng cơ chế phù hợp (`RuntimeInitializeOnLoadMethod` với `RuntimeInitializeLoadType.SubsystemRegistration`) và hủy đăng ký có đối xứng.

Đừng dựa vào giả định "mỗi lần Play thì tất cả static state tự trở về mặc định" khi dự án đã thay đổi cấu hình Play Mode.

## 7. Thực hành: dừng nhận sự kiện khi tắt, dọn đúng khi hủy

Trong phần này, ta tạo **một nguồn phát sát thương định kỳ** và **một người nghe**. Nguồn dùng coroutine, người nghe đăng ký C# event. Bạn sẽ thấy:

- `OnEnable` bắt đầu việc cần làm lúc hoạt động.
- `OnDisable` dừng coroutine và hủy đăng ký event.
- `OnDestroy` được gọi khi GameObject thực sự bị hủy, khác với chỉ tắt/bật nó.

**Yêu cầu:** mở một dự án Unity C#, tạo Scene thử nghiệm, mở **Hierarchy**, **Inspector**, **Project** và **Console**. Tạo thư mục `Assets/Scripts` nếu chưa có. Dùng hai script riêng bên dưới; tên tệp phải khớp tên class MonoBehaviour.

### Bước 1 — Viết `DamageEmitter.cs`

```csharp
using System;
using System.Collections;
using UnityEngine;

public sealed class DamageEmitter : MonoBehaviour
{
    public event Action<int> DamageProduced;

    [SerializeField, Min(0.1f)]
    private float intervalSeconds = 1f;

    private Coroutine emitRoutine;

    private void OnEnable()
    {
        Debug.Log("Emitter: OnEnable", this);
        emitRoutine = StartCoroutine(EmitLoop());
    }

    private void OnDisable()
    {
        if (emitRoutine != null)
        {
            StopCoroutine(emitRoutine);
            emitRoutine = null;
        }

        Debug.Log("Emitter: OnDisable", this);
    }

    private IEnumerator EmitLoop()
    {
        while (true)
        {
            yield return new WaitForSeconds(
                Mathf.Max(0.1f, intervalSeconds));

            Debug.Log("Emitter phát 10 sát thương", this);
            DamageProduced?.Invoke(10);
        }
    }

    private void OnDestroy()
    {
        Debug.Log("Emitter: OnDestroy", this);
    }
}
```

Lý do có từng phần:

- `event Action<int> DamageProduced` là kênh thông báo **tới người nghe**, mang theo số sát thương.
- `OnEnable` tạo coroutine và giữ `Coroutine` handle.
- `OnDisable` dừng **đúng coroutine được khởi chạy**, rồi xóa handle để lần bật sau tạo coroutine mới.
- `DamageProduced?.Invoke(10)` phát sự kiện nếu có subscriber. Toán tử `?.` không cần người nghe phải tồn tại.
- `OnDestroy` chỉ ghi Log để quan sát thời điểm hủy; không có tài nguyên riêng nào khác phải giải phóng trong script này.

**Trong một dự án thật**, nếu người nghe có thể ném exception, luồng phát sự kiện cần có chính sách xử lý lỗi phù hợp. Ví dụ giữ đơn giản để minh họa vòng đời.

### Bước 2 — Viết `DamageObserver.cs`

```csharp
using UnityEngine;

public sealed class DamageObserver : MonoBehaviour
{
    [SerializeField] private DamageEmitter emitter;

    private DamageEmitter subscribedEmitter;
    private int totalDamage;

    private void OnEnable()
    {
        // Nhớ chính xác nguồn đã đăng ký trong lần bật này.
        subscribedEmitter = emitter;

        if (subscribedEmitter == null)
        {
            Debug.LogWarning("Observer chưa được gán Emitter.", this);
            return;
        }

        subscribedEmitter.DamageProduced += HandleDamage;
        Debug.Log("Observer: OnEnable, đã đăng ký event", this);
    }

    private void OnDisable()
    {
        if (subscribedEmitter != null)
        {
            subscribedEmitter.DamageProduced -= HandleDamage;
        }

        subscribedEmitter = null;
        Debug.Log("Observer: OnDisable, đã hủy đăng ký", this);
    }

    private void HandleDamage(int amount)
    {
        totalDamage += amount;
        Debug.Log($"Observer nhận {amount}, tổng = {totalDamage}", this);
    }

    private void OnDestroy()
    {
        Debug.Log($"Observer: OnDestroy, tổng cuối = {totalDamage}", this);
    }
}
```

**Vì sao dùng `subscribedEmitter` thay cho hủy đăng ký trực tiếp trên `emitter`?** Trường `emitter` trong Inspector có thể bị thay đổi trong khi Component còn active. Người nghe phải nhớ **đúng nguồn** đã đăng ký để tháo handler ở nguồn đó. Tuy nhiên, ví dụ **không tự chuyển đăng ký khi chỉnh Inspector giữa Play**: nếu bạn muốn đổi nguồn ngay khi đang active, hãy viết phương thức đổi nguồn thực hiện "unsubscribe nguồn cũ → gán nguồn mới → subscribe nguồn mới". Ở bài này, hãy đổi tham chiếu khi **không Play**.

Lưu ý các Component bị hủy vẫn phải tuân theo kiểm tra vòng đời của Unity; nếu nguồn đã bị hủy trước người nghe, không nên cố gọi API native của nó. Khi dùng event từ một nguồn sống lâu như singleton hoặc static bus, hủy đăng ký càng cần được thực hiện khi người nghe tắt.

### Bước 3 — Lắp Scene

1. Trong **Hierarchy**, tạo hai GameObject rỗng: `SignalSource` và `SignalObserver`.
2. Gắn `DamageEmitter` vào `SignalSource`. Đặt **Interval Seconds = 1**.
3. Gắn `DamageObserver` vào `SignalObserver`.
4. Kéo `SignalSource` từ Hierarchy thả vào trường **Emitter** của Component `DamageObserver` trên `SignalObserver`.
5. Lưu Scene ở Edit Mode, chẳng hạn `LifecycleCleanupPractice.unity` trong thư mục `Assets/Scenes`. Đảm bảo **Console** hiển thị Log và Warning.

Sơ đồ tham chiếu:

```mermaid
flowchart LR
    E["SignalSource<br/>DamageEmitter<br/>OnEnable: chạy coroutine"]
    O["SignalObserver<br/>DamageObserver<br/>OnEnable: subscribe"]
    E -->|"DamageProduced(10)"| O
    O -.->|"OnDisable: unsubscribe"| E
    E -->|"OnDisable: StopCoroutine"| C["Không phát thêm sự kiện"]
```

### Bước 4 — Kiểm thử theo tình huống

| Thao tác trong Unity Editor | Kết quả cần quan sát |
| --- | --- |
| Nhấn **Play**, để Scene chạy vài giây. | Console ghi `Emitter: OnEnable`, `Observer: OnEnable`, rồi các thông báo phát/nhận sát thương định kỳ; tổng tăng mỗi lần 10. |
| Trong Play, bỏ chọn ô **Enabled** của **DamageObserver** trong Inspector. | `Observer: OnDisable` xuất hiện. Emitter tiếp tục phát, nhưng **không có Log nhận sát thương mới** của Observer. |
| Bật lại Component **DamageObserver**. | `Observer: OnEnable` xuất hiện; mỗi lần Emitter phát chỉ có **một Log nhận mới**, không bị nhân đôi subscription. |
| Trong Play, gọi `SignalSource.SetActive(false)` bằng ô Active ở Inspector của GameObject. | `Emitter: OnDisable`; coroutine ngừng phát. Observer có thể vẫn active và còn đăng ký, nhưng không có sự kiện mới từ nguồn đã tắt. |
| Bật lại `SignalSource`. | `Emitter: OnEnable`; coroutine mới chạy và sự kiện tiếp tục phát. |
| Trong Play, xóa `SignalObserver` khỏi Hierarchy (GameObject đã từng active). | Observer trải qua xử lý vô hiệu hóa rồi hủy; Console ghi `OnDisable` và `OnDestroy` cho đối tượng này. Không thể bật lại cùng instance đã hủy. |
| Thoát **Play Mode**. | Unity kết thúc trạng thái chạy và khôi phục Scene về phiên bản trước khi Play; kiểm tra Log khi dừng Play tùy các đối tượng còn tồn tại và cấu hình Editor. |

**Cách đọc kết quả:** Nếu Console có nhiều Log cùng nội dung, dùng **Collapse** để phân biệt số lần lặp hợp lệ từ coroutine với hiện tượng subscription nhân đôi. Khi kiểm thử việc dừng, bạn có thể bật **Clear on Play** để dễ đọc Log của một lần chạy; nút Clear chỉ dọn màn hình, không sửa lỗi.

**Không suy ra thứ tự callback toàn cục từ Log của một lần chạy.** Callback trên từng Component giúp quan sát vòng đời của nó; Unity không cam kết mọi GameObject được gọi `OnDisable` hoặc `OnDestroy` theo thứ tự trong Hierarchy.

### Bước 5 — Tự tạo và sửa lỗi đăng ký trùng

Để hiểu vấn đề, hãy **đọc mô phỏng** sau (không cần sửa mã thực hành nếu chưa muốn thử):

```csharp
// Mẫu sai: mỗi lần bật thêm một handler nhưng không tháo khi tắt.
private void OnEnable()
{
    emitter.DamageProduced += HandleDamage;
}

private void OnDisable()
{
    // Bỏ trống: sẽ giữ handler cũ.
}
```

Sau vài vòng bật/tắt, mỗi lần Emitter phát có thể gọi `HandleDamage` nhiều lần. Mẫu đúng trong `DamageObserver` dùng `+=` ở `OnEnable`, `-=` ở `OnDisable` và giữ `subscribedEmitter`. Ngay cả khi bạn có thể thấy một handler chỉ gọi một lần trong một lần chạy, vẫn phải kiểm tra nhiều chu kỳ bật/tắt để chứng minh code không tích lũy subscription.

## 8. Ví dụ độc lập: sở hữu và giải phóng Material runtime

Sự kiện và coroutine phù hợp để dừng trong `OnDisable`. Nhưng một Material **được tạo riêng** để gắn lên Renderer có thể cần tồn tại qua nhiều lần bật/tắt cùng GameObject. Khi đó, tạo trong `Awake` và hủy trong `OnDestroy` là một chiến lược rõ ràng.

### 8.1. `RuntimeMaterialOwner.cs`

Đây là ví dụ riêng, có thể gắn vào một GameObject chứa Renderer có Material gốc (chẳng hạn Cube). Nó dành cho Renderer **một Material**, không xử lý danh sách nhiều Material.

```csharp
using UnityEngine;

public sealed class RuntimeMaterialOwner : MonoBehaviour
{
    [SerializeField] private Renderer targetRenderer;

    private Material originalMaterial;
    private Material ownedMaterial;

    private void Awake()
    {
        if (targetRenderer == null)
        {
            targetRenderer = GetComponent<Renderer>();
        }

        if (targetRenderer == null ||
            targetRenderer.sharedMaterial == null)
        {
            Debug.LogWarning("Thiếu Renderer hoặc Material gốc.", this);
            return;
        }

        originalMaterial = targetRenderer.sharedMaterial;
        ownedMaterial = new Material(originalMaterial);
        ownedMaterial.name = "RuntimeMaterial (Owned)";

        // Gán instance riêng cho Renderer này, không sửa Asset gốc.
        targetRenderer.sharedMaterial = ownedMaterial;
    }

    private void OnDestroy()
    {
        // Khôi phục tham chiếu khi Renderer còn tồn tại.
        if (targetRenderer != null &&
            ownedMaterial != null &&
            targetRenderer.sharedMaterial == ownedMaterial)
        {
            targetRenderer.sharedMaterial = originalMaterial;
        }

        if (ownedMaterial != null)
        {
            Destroy(ownedMaterial);
            ownedMaterial = null;
        }
    }
}
```

Phân tích:

- `originalMaterial` là **tham chiếu tới Material hiện có** (có thể là Asset gốc). Script **không sở hữu** nó, vì vậy **không gọi `Destroy(originalMaterial)`**.
- `ownedMaterial = new Material(originalMaterial)` tạo một Material **riêng** để dùng ở runtime; script sở hữu và chịu trách nhiệm hủy nó.
- `targetRenderer.sharedMaterial = ownedMaterial` gán tham chiếu Material cho Renderer mà không chỉnh nội dung của Asset gốc. Đừng dùng thuộc tính `sharedMaterial` để thay đổi trực tiếp màu, texture hay shader trên Asset dùng chung nếu bạn không muốn tất cả Renderer khác bị ảnh hưởng.
- `OnDisable` không hủy Material vì GameObject có thể bật lại và cần dùng tiếp.
- `OnDestroy` khôi phục tham chiếu của Renderer nếu còn hợp lệ rồi `Destroy(ownedMaterial)`. Tham chiếu riêng được giải phóng khi chủ sở hữu kết thúc vòng đời.

**Lưu ý phiên bản/Renderer:** Unity có nhiều cơ chế truy cập Material, ví dụ `renderer.material` có thể tự tạo instance riêng trong một số tình huống. Nếu sử dụng cơ chế này mà không theo dõi instance đã tạo, rất dễ làm mất dấu tài nguyên cần giải phóng. Trong ví dụ, việc tạo bằng `new Material(originalMaterial)` giúp **quyền sở hữu** dễ nhận biết.

### 8.2. Khi tài nguyên implement `IDisposable`

Một số tài nguyên không phải Unity Object, chẳng hạn `NativeArray<T>` cấp phát với `Allocator.Persistent`, cần gọi `Dispose`:

```csharp
using Unity.Collections;
using UnityEngine;

public sealed class SampleBufferOwner : MonoBehaviour
{
    private NativeArray<float> samples;

    private void Awake()
    {
        samples = new NativeArray<float>(
            1024, Allocator.Persistent);
    }

    private void OnDestroy()
    {
        if (samples.IsCreated)
        {
            samples.Dispose();
        }
    }
}
```

Trong ví dụ này, bộ đệm không dùng từ Jobs và không có tác vụ đọc/ghi chạy song song. Nếu bạn dùng `NativeArray` với C# Job System hoặc Burst, phải **đợi các Job phụ thuộc hoàn tất** hoặc dùng cơ chế dispose có dependency hợp lệ trước khi thu hồi vùng nhớ. Không `Dispose` trong khi Job khác vẫn đang truy cập dữ liệu.

Đây là **hai cách dọn khác nhau**: `Destroy(ownedMaterial)` xử lý Unity Object được tạo, còn `samples.Dispose()` giải phóng bộ nhớ native của container.

## 9. Tình huống thực tế: chuyển Scene, pool và phát hành trên thiết bị

### 9.1. Chuyển Scene

Khi unload một Scene, các GameObject nằm trong Scene thường được hủy nếu không được giữ lại bởi cơ chế đặc biệt. Các Component trên chúng đi qua quá trình vô hiệu hóa và hủy phù hợp. Do đó:

- UI đang nghe event của dịch vụ tồn tại xuyên Scene cần tháo handler ở `OnDisable`.
- Đối tượng tạo Material/buffer riêng cần giải phóng ở điểm kết thúc quyền sở hữu.
- Đừng gọi dịch vụ ở một GameObject khác trong `OnDestroy` rồi mặc định dịch vụ ấy còn sống; thứ tự hủy giữa các GameObject không được bảo đảm.

Đối tượng dùng `DontDestroyOnLoad` có thể **không bị hủy khi đổi Scene**. Hãy đặt cơ chế dọn tương ứng với vòng đời thực tế của nó, tránh vừa giữ đối tượng qua Scene vừa giả định `OnDestroy` sẽ chạy ở mỗi lần chuyển Scene.

### 9.2. Tái sử dụng bằng object pool

Một viên đạn được trả về pool bằng `SetActive(false)` thường **chưa bị hủy**:

- Ở `OnDisable`: bỏ đăng ký event va chạm/đích, dừng coroutine hiệu ứng, đưa trạng thái cho lần thuê kế tiếp về an toàn.
- Khi lấy từ pool và bật lại: khởi động công việc cần thiết tại `OnEnable` hoặc phương thức khởi tạo phiên sử dụng.
- Ở `OnDestroy`: chỉ dọn tài nguyên riêng còn lại khi pool thực sự hủy viên đạn.

Nếu tài nguyên có kích thước lớn và không cần giữ qua thời gian nhàn rỗi dài, bạn có thể chọn dọn sớm hơn `OnDestroy` bằng API quản lý vòng đời riêng. Điều quan trọng là thiết kế **ai tạo, ai sở hữu, ai dọn** và tránh hai nơi cùng hủy một tài nguyên.

### 9.3. Tác động tới hiệu năng

Lỗi vòng đời không phải lúc nào cũng lộ ra ngay. Trong game chạy lâu:

- Subscription trùng có thể làm một đòn đánh kích hoạt nhiều hiệu ứng, tăng số lần xử lý CPU.
- Material/Texture tạo mới mà không giải phóng có thể tăng dùng bộ nhớ.
- Tạo/hủy tài nguyên liên tục khi bật/tắt có thể tăng CPU/GPU overhead và gây giật.
- Coroutine hoặc task tồn tại ngoài thời gian cần thiết có thể tiếp tục công việc không có ích.

Hãy dùng **Profiler**, **Memory Profiler** khi có và thử trên **thiết bị đích** để đánh giá hiện tượng thực tế. Không nên suy ra có memory leak chỉ từ một con số tăng tức thời; cần quan sát sau các chu kỳ tạo/hủy, sau GC thích hợp và dưới kịch bản sử dụng lặp lại.

## 10. Bảng chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra và sửa |
| --- | --- | --- |
| Event gọi hai, ba lần sau mỗi lần tắt/bật UI. | `OnEnable` đăng ký lặp nhưng `OnDisable` thiếu unsubscribe hoặc unsubscribe sai nguồn. | Lưu đúng source đã đăng ký; ghép `+=` và `-=` đối xứng. |
| Component disabled mà coroutine vẫn ghi Log. | Chỉ gán `enabled = false`, coroutine không tự dừng. | Giữ `Coroutine` handle, `StopCoroutine` trong `OnDisable`. |
| Tắt GameObject rồi bật lại, script mất Material. | Hủy Material trong `OnDisable` dù vẫn cần tái dùng. | Chuyển cleanup về nơi kết thúc quyền sở hữu, thường `OnDestroy`. |
| Chuyển Scene vẫn gọi callback vào UI cũ. | UI cũ chưa gỡ event từ dịch vụ lâu sống. | Unsubscribe trong `OnDisable`; kiểm tra cả static event. |
| Console có `MissingReferenceException` khi task hoàn tất. | Task bất đồng bộ trả kết quả sau khi Unity Object đã bị hủy. | Cancellation, kiểm tra vòng đời sau `await`, bảo đảm cập nhật trên ngữ cảnh phù hợp. |
| Dung lượng bộ nhớ tăng sau nhiều lần spawn/hủy. | Có thể có Material/Texture/buffer/handle bị giữ lại hoặc không release. | Kiểm tra quyền sở hữu và đường dọn; quan sát Memory Profiler qua nhiều chu kỳ. |
| Đã gọi `Destroy(gameObject)` nhưng mã ngay sau vẫn chạy. | `Destroy` là yêu cầu hủy được xử lý theo lịch của Unity, không kết thúc phương thức hiện tại. | Sau khi gửi yêu cầu hủy, `return`/điều chỉnh luồng mã nếu không muốn chạy tiếp. |
| `OnDestroy` không xuất hiện cho một GameObject chưa từng active. | `OnDestroy` chỉ được gọi với GameObject từng active. | Không đặt tài nguyên cấp phát bên ngoài vòng đời Unity vào cleanup duy nhất tại đây. |
| Static event nhận subscriber từ lần Play trước. | Domain Reload bị tắt và static state chưa reset. | Thiết kế reset static khi vào Play Mode, đồng thời unsubscribe theo vòng đời. |
| Khi unload Scene, `OnDestroy` gọi sang Manager thì báo lỗi. | Manager có thể đã hủy hoặc chưa còn hợp lệ. | Tránh phụ thuộc thứ tự hủy; tháo liên kết sớm và kiểm tra sở hữu. |

## 11. Bài luyện tập tự kiểm tra

Hãy tự trả lời trước khi xem phần đối chiếu.

### Bài 1 — Chọn callback phù hợp

Một Component đăng ký sự kiện `EnemyDied` khi được bật; đối tượng này thường xuyên bị tắt và bật bằng pool. Bạn đặt lệnh `+=` ở đâu và `-=` ở đâu? Vì sao chỉ dùng `OnDestroy` để hủy event là không phù hợp?

### Bài 2 — Phân biệt tắt và hủy

Một GameObject có `DamageEmitter` đang phát Log mỗi giây. Dự đoán điều gì xảy ra khi:

1. Gán `emitter.enabled = false`.
2. Gọi `emitter.gameObject.SetActive(false)`.
3. Gọi `Destroy(emitter.gameObject)` trên GameObject đang hoạt động.

Với mã ví dụ ở bài này, trường hợp nào dừng phát sự kiện, trường hợp nào có `OnDestroy`?

### Bài 3 — Tài nguyên có chủ sở hữu

Một script được gắn trên Cube tạo `new Material(baseMaterial)` ở `Awake` rồi gắn Material mới cho Renderer. Nếu Cube thường xuyên inactive rồi active lại, nên gọi `Destroy` đối với Material mới trong `OnDisable` hay `OnDestroy`? Có được `Destroy(baseMaterial)` không?

### Bài 4 — Chẩn đoán callback thừa

Trong `OnEnable`, một UI subscribe `GlobalEvents.InventoryChanged += Refresh`; trong `OnDisable` nó không làm gì. Sau ba chu kỳ tắt/bật, một sự kiện thay đổi kho đồ dẫn đến nhiều lần `Refresh`. Hãy chỉ ra nguyên nhân, đề xuất cách sửa và mô tả bước kiểm thử chứng minh lỗi đã hết.

### Bài 5 — Giải phóng buffer

Một Component sở hữu `NativeArray<float>` cấp phát `Allocator.Persistent`. Vì sao `Destroy(gameObject)` không thay thế cho `samples.Dispose()`? Nếu một Job đang ghi vào mảng, bạn phải làm gì trước khi dispose?

### Bài 6 — Kiểm tra sau chuyển Scene

Một HUD đăng ký event vào Manager `DontDestroyOnLoad`. Khi Scene cũ unload, Manager tiếp tục tồn tại nhưng còn gọi callback vào HUD bị hủy. Bạn sẽ đặt cleanup ở đâu? Có nên kỳ vọng Manager luôn bị hủy cùng HUD?

### Tự đối chiếu

1. **Bài 1:** `OnEnable` đăng ký, `OnDisable` hủy đăng ký; pool tắt đối tượng mà không hủy nó nên chỉ dùng `OnDestroy` sẽ để lại handler khi đối tượng không active.
2. **Bài 2:** Cả ba trường hợp khiến script ngừng hoạt động và `OnDisable` dừng coroutine theo mã mẫu. (1) Chỉ Component bị tắt, GameObject còn sống; (2) cả GameObject inactive, vẫn có thể bật lại; (3) đối tượng đã từng active bị hủy, `OnDestroy` được gọi trong quy trình hủy. Không dựa vào thứ tự callback giữa những GameObject khác nhau.
3. **Bài 3:** Với Material instance sống cùng Cube, `OnDestroy` phù hợp hơn để tái sử dụng khi bật lại. `baseMaterial` thuộc quyền sở hữu của hệ thống khác hoặc Asset gốc; không hủy nó từ Component này.
4. **Bài 4:** Lỗi do đăng ký mà không unsubscribe. Thêm `GlobalEvents.InventoryChanged -= Refresh` trong `OnDisable`. Test nhiều lần bật/tắt UI, phát một event và xác nhận đúng một callback khi active, không có callback khi inactive.
5. **Bài 5:** `Destroy` hủy Unity Object/Component, không tự thay bạn thực hiện giao thức dispose của bộ đệm native thuộc quyền sở hữu. Đợi Job hoàn tất hoặc sử dụng cơ chế dispose với dependency đúng.
6. **Bài 6:** HUD hủy đăng ký trong `OnDisable` (và dọn tài nguyên riêng nếu có). Manager `DontDestroyOnLoad` tiếp tục sống qua Scene nên không tự mất subscription chỉ vì HUD đã bị hủy.

## 12. Checklist trước khi kết thúc một Scene hoặc tính năng

- [ ] Mỗi `+=` event có một `-=` tương ứng đúng source và đúng handler.
- [ ] Coroutine/timer cần dừng khi Component tắt được quản lý tại `OnDisable`.
- [ ] Task bất đồng bộ có cơ chế cancellation và xử lý kết quả đến muộn.
- [ ] Mỗi tài nguyên tự tạo có **một chủ sở hữu** chịu trách nhiệm release.
- [ ] Tài nguyên dùng chung (Material Asset, Prefab, ScriptableObject Asset...) không bị một consumer tùy tiện hủy.
- [ ] `OnDestroy` chỉ dọn những gì thuộc vòng đời instance và không dựa vào thứ tự hủy của đối tượng khác.
- [ ] Kịch bản bật/tắt, chuyển Scene, tái sử dụng pool và thoát Play Mode đã được quan sát bằng Console.
- [ ] Các hiện tượng hiệu năng/bộ nhớ quan trọng đã được đánh giá bằng profiler trên cấu hình thiết bị đích phù hợp.

**Ghi nhớ:** `OnDisable` thường là điểm kết thúc **một giai đoạn đang hoạt động**; `OnDestroy` là điểm kết thúc **vòng đời instance**. Khi quyết định dọn ở đâu, hãy bắt đầu từ câu hỏi: *Tài nguyên này được tạo bởi ai, còn cần khi bật lại không và ai có trách nhiệm thu hồi?* Tư duy sở hữu và vòng đời nhất quán sẽ giúp hệ thống sự kiện, hiệu ứng, âm thanh, vật lý và tài nguyên trong trò chơi Unity ổn định hơn khi Scene, GameObject và Prefab liên tục được tạo, tái sử dụng hoặc hủy.
