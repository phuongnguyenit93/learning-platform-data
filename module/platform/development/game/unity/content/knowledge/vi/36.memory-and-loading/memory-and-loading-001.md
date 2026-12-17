# Phân biệt bộ nhớ managed, native và tài nguyên đồ họa

Một trò chơi Unity có thể gặp lỗi thiếu bộ nhớ dù biểu đồ **GC Used Memory** khá thấp. Ngược lại, sau khi đóng một Scene, **GC Reserved Memory** vẫn cao nhưng ứng dụng không thực sự rò rỉ. Những tình huống này xuất hiện vì bộ nhớ Unity **không phải một heap duy nhất**: có **managed heap** của C#, **native memory** do Unity/plug-in cấp phát, và **tài nguyên đồ họa** như Texture, Mesh buffer, RenderTexture hoặc GPU buffer. Một đối tượng như `Texture2D` còn có thể **liên quan nhiều vùng cùng lúc**.

Bài thuộc chương **Bộ nhớ và tải** của **GAME_UNITY** — phát triển và phát hành trò chơi bằng Unity, tổ chức Scene, GameObject và Prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Mục tiêu là **đọc đúng loại bộ nhớ, vòng đời và trách nhiệm giải phóng** trước khi quyết định tối ưu Asset, Object Pool, Addressables, GC hoặc graphics settings.

> **Nguyên tắc quan trọng:** “Không còn tham chiếu C#” không đồng nghĩa “mọi tài nguyên native/GPU đã được giải phóng”; “dung lượng Unity đã reserve” cũng không đồng nghĩa “ứng dụng đang sử dụng toàn bộ dung lượng đó cho đối tượng còn sống”.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **managed heap**, **native allocations** và **graphics/driver allocations** theo nơi dữ liệu được lưu và ai quản lý vòng đời.
- Giải thích tại sao một `GameObject`, `Texture2D` hoặc `Material` có **C# wrapper** nhưng dữ liệu engine thực tế nằm ngoài managed heap.
- Phân biệt **GC Used / GC Reserved**, **native used / reserved**, **graphics used** và **process/system memory** mà không cộng chồng các số liệu khác phạm vi.
- Giải thích `GC.Alloc`, `GC.Collect`, `Destroy`, `NativeArray.Dispose`, `RenderTexture.Release` và `Addressables.Release` giải quyết những vấn đề khác nhau.
- Tính gần đúng footprint của Texture RGBA32, mipmaps và RenderTexture, đồng thời biết vì sao bộ nhớ GPU thực tế có thể khác.
- Phát hiện **CPU readable copy** tồn tại cùng dữ liệu Texture trên GPU.
- Thiết kế một ví dụ có thể chủ động cấp phát/giải phóng từng loại bộ nhớ để xem bằng **Unity Profiler** và **Memory Profiler snapshots**.
- Phân tích bộ nhớ sau Scene unload, pool reuse, asset handle release và nhiều lần vào/ra màn.
- Đưa ra lựa chọn tối ưu dựa trên số đo của **Development Player trên thiết bị đích**, không chỉ dựa vào Editor.

## 2. Bản đồ tổng quan: ba vùng chính không tách biệt tuyệt đối

```mermaid
flowchart TD
    C["C# gameplay code<br/>MonoBehaviour / class / arrays"]
    M["Managed heap<br/>class, string, List, byte[]"]
    W["C# wrapper của UnityEngine.Object"]
    N["Unity native memory<br/>Scene, GameObject, Asset, engine subsystems"]
    X["Unmanaged C# allocations<br/>NativeArray, native containers"]
    G["Graphics resources<br/>Texture, Mesh, render target, GPU buffer"]
    D["Driver / API / operating system<br/>vùng tracked hoặc untracked"]
    C --> M
    C --> W
    W -->|"handle/engine identity"| N
    C --> X
    N --> G
    G --> D
```

| Vùng | Ví dụ | Chủ yếu được quản lý bởi | Khi không cần nữa |
| --- | --- | --- | --- |
| **Managed** | `byte[]`, `List<T>`, `string`, đối tượng C# thuần, wrapper C#. | C# runtime và **garbage collector**. | Bỏ mọi strong reference; GC thu hồi khi thích hợp. |
| **Native Unity** | Dữ liệu GameObject/Component, Asset, engine allocator, một số buffer. | Unity Engine C/C++ và hệ allocator/reference riêng. | `Destroy`, unload/release theo API, native `Dispose` nếu là container do code sở hữu. |
| **Graphics / driver** | GPU texture, render target, vertex/index buffer, compute buffer, shader resource. | Unity graphics backend + graphics driver/API. | Destroy/Release/Dispose đúng loại và khi không còn owner; driver có thể giữ pool/cache tạm. |

**Đây không phải ba hình hộp RAM hoàn toàn tách nhau.** Trên GPU rời, VRAM có không gian riêng; trên nhiều thiết bị di động dùng **unified/shared memory**, CPU và GPU cùng sử dụng bộ nhớ vật lý, nhưng hệ thống vẫn phân loại các graphics allocations theo API/owner. Dữ liệu Texture có thể có **bản CPU** *và* **bản GPU**, còn các counters Unity có phạm vi bao phủ khác nhau.

## 3. Managed memory: đối tượng C# và vòng đời GC

Managed heap chứa các đối tượng cấp phát qua runtime C#: `new byte[... ]`, class instance, string, backing array của List và nhiều cấu trúc tham chiếu. **Garbage collector (GC)** thu hồi những đối tượng managed không còn được giữ bởi **strong reference** như static field, event listener, instance field hoặc local còn sống.

```csharp
// Cấp phát xấp xỉ 4 MiB dữ liệu phần tử,
// chưa kể header và alignment của managed array.
byte[] payload = new byte[4 * 1024 * 1024];
payload[0] = 123;

// Chỉ bỏ tham chiếu hiện tại, KHÔNG buộc GC chạy ngay.
payload = null;
```

### 3.1. Những số liệu managed dễ bị đọc sai

| Chỉ số/hiện tượng | Ý nghĩa | Điều KHÔNG thể suy ra |
| --- | --- | --- |
| **GC Used Memory** | Bộ nhớ đang được sử dụng trong phần managed heap theo counter của Unity. | Không phải toàn bộ RAM process; không gồm mọi Texture/GPU resource. |
| **GC Reserved Memory** | Dung lượng managed heap đã reserve/cấp từ hệ để phục vụ cấp phát. | Không phải tất cả byte đều đang thuộc object còn sống. |
| **GC.Alloc** trong CPU Hierarchy | Cấp phát managed gắn với marker/frame/thread mà Profiler ghi nhận. | Không phải thời gian GC chạy; cũng không trực tiếp bằng mức tăng heap ròng. |
| **GC.Collect / GC spike** | Bộ gom rác thực thi, có thể gây gián đoạn CPU. | Không có nghĩa native assets/VRAM sẽ được giải phóng. |
| **Static field/event reference** | Một root có thể giữ object sống qua nhiều Scene. | Không bảo đảm Scene unload sẽ cắt các root đó. |

**Ví dụ:** `new List<int>(capacity)` cấp phát mảng backing managed; `Clear()` đặt Count về 0 nhưng **không nhất thiết giảm Capacity**. Giữ List để tái sử dụng là một chiến lược giảm cấp phát hợp lý; nếu cache lớn trở nên không cần thiết, việc giữ reference cũng có thể làm footprint tồn tại lâu hơn dự tính.

**GC Reserved cao sau khi bỏ reference chưa đủ chứng minh leak.** Runtime có thể giữ vùng heap đã reserve để tái sử dụng. Phải xem **live objects, roots và xu hướng qua nhiều vòng lặp** thay vì yêu cầu reserved memory tụt ngay lập tức.

### 3.2. Managed allocation nhỏ lặp lại vẫn đáng chú ý

- Nối string/log mỗi `Update`, LINQ tạo iterator/array, boxing, closure và tạo List lặp lại có thể phát sinh `GC.Alloc`.
- Ví dụ **4 KiB/frame × 60 FPS = 240 KiB/giây**, tương đương khoảng **14,1 MiB/phút dữ liệu được cấp phát** nếu giữ tần suất; **không phải RAM tăng ròng 14,1 MiB** vì GC có thể thu hồi.
- Không dùng `GC.Collect()` mỗi frame để “tối ưu”: thao tác thu gom có chi phí CPU và **không hủy tài nguyên native** do Unity vẫn sở hữu.

## 4. Native memory: dữ liệu Unity Engine và unmanaged C#

Nhiều đối tượng quen thuộc như `GameObject`, `Transform`, `Mesh` hoặc `Texture2D` có một **C# wrapper** để gọi API, trong khi phần dữ liệu engine thực nằm trong **native memory**. Khi gọi `Destroy(gameObject)`, Unity xử lý vòng đời đối tượng engine; C# wrapper có thể vẫn còn như một object managed cho tới khi GC thu hồi.

Điều này giải thích tại sao Unity có phép so sánh `unityObject == null` riêng cho các wrapper đã bị Destroy. **Đừng dùng việc một wrapper còn/không còn trên managed heap làm bằng chứng rằng native object vẫn tồn tại hay đã được release đúng cách.**

### 4.1. NativeArray không nằm trên managed heap

`NativeArray<T>` là một **native container** cho dữ liệu unmanaged. Bản thân struct `NativeArray<T>` trong C# là một giá trị nhỏ chứa handle/thông tin truy cập, còn vùng phần tử được allocator native cấp phát:

```csharp
using Unity.Collections;

NativeArray<byte> buffer = new NativeArray<byte>(
    4 * 1024 * 1024,
    Allocator.Persistent,
    NativeArrayOptions.ClearMemory);

try
{
    buffer[0] = 123;
    // Đọc/ghi buffer theo hợp đồng an toàn luồng.
}
finally
{
    if (buffer.IsCreated)
        buffer.Dispose();
}
```

**Mấu chốt:** gán biến `buffer = default` hoặc chờ GC **không phải cách giải phóng** memory mà container sở hữu. Với `Allocator.Persistent`, phải `Dispose()` lúc kết thúc vòng đời. Nếu buffer đang được một Job sử dụng, phải **Complete hoặc lập lịch Dispose theo JobHandle** trước khi memory có thể được giải phóng an toàn.

| Allocator | Phạm vi | Trách nhiệm |
| --- | --- | --- |
| `Allocator.Temp` | Scratch rất ngắn; không dùng làm buffer sở hữu lâu dài. | Chỉ dùng theo giới hạn API/lifetime và không truyền tùy tiện vào scheduled jobs. |
| `Allocator.TempJob` | Container ngắn hạn phục vụ job; thường phải giải phóng **trong 4 frame**. | Theo dõi JobHandle và gọi Dispose đúng hạn. |
| `Allocator.Persistent` | Buffer lâu dài qua nhiều frame. | Owner quản lý và Dispose rõ ràng, không nhờ GC. |

Các phân bổ **native từ plug-in C/C++** cũng thuộc nhóm không do C# GC tự thu hồi; tùy allocator/API mà Unity Memory Profiler có thể đánh dấu **Tracked Native** hoặc xem một phần là **Untracked**.

## 5. Graphics memory: nơi Texture, Mesh và render target sống

**Graphics memory** bao gồm vùng dùng cho Texture, RenderTexture, Mesh vertex/index buffers, ComputeBuffer/GraphicsBuffer, shader data và các allocations của driver. Nó liên quan tới native Unity nhưng có **quy tắc sở hữu và giải phóng theo GPU/graphics API**. Trên phần cứng khác nhau, hình thức cấp phát, alignment, compression, tiling, pooling và thời điểm giải phóng có thể khác.

| Tài nguyên | Dữ liệu chính | Chi phí đáng chú ý | API/vòng đời thường dùng |
| --- | --- | --- | --- |
| **Texture2D** | Mip levels, pixel data và graphics texture. | Pixel format, resolution, mipmaps; có thể có **CPU readable copy**. | Asset import / Addressables.Release / `Destroy` cho texture runtime do code tạo. |
| **Sprite** | Vùng/cấu hình sử dụng một Texture. | Nhiều Sprite có thể **chia sẻ cùng atlas/texture**. | Unload asset theo ownership; không gán mỗi Sprite một texture mới nếu không cần. |
| **Mesh** | Vertices, indices, buffers. | Read/Write CPU copy; số đỉnh/chỉ số; skinning. | `Destroy` mesh clone/runtime; giải phóng CPU copy khi API cho phép. |
| **RenderTexture** | Render target color/depth và đôi khi MSAA/mipmaps. | Độ phân giải, HDR format, depth, MSAA, buffering. | `Release` hardware resource; `Destroy` Unity object nếu runtime sở hữu. |
| **ComputeBuffer/GraphicsBuffer** | Buffer trên GPU hoặc graphics backend. | Stride × count, copies/staging. | `Release`/`Dispose` theo API; không trông chờ GC. |
| **Material** | Trạng thái render, texture refs, shader parameters. | Shader variants, instance duplication, giữ references tới assets. | `Destroy` material runtime instance do code tạo. |

**Đừng đo GPU bằng cách lấy “Texture Memory + Graphics Driver” cộng trực tiếp rồi khẳng định đó là số byte VRAM độc lập.** Cách phân loại và khả năng bao gồm/ước tính của các counters có thể chồng lấn hoặc khác giữa phiên bản/driver. Memory Profiler snapshot, GPU tools và OS memory diagnostics bổ sung cho nhau.

### 5.1. Một Texture có thể tồn tại ở cả CPU và GPU

`Texture2D` thường có dữ liệu để GPU render. Nếu bật **Read/Write Enabled** trong Texture Import Settings (hoặc runtime texture vẫn `isReadable`), Unity còn giữ một **CPU-addressable copy** cho `GetPixels`, `SetPixels`, encoding/CPU operations.

```csharp
Texture2D texture = new Texture2D(
    1024, 1024, TextureFormat.RGBA32, false);

texture.SetPixel(0, 0, Color.magenta);
texture.Apply(
    updateMipmaps: false,
    makeNoLongerReadable: false); // Giữ CPU readable copy.

// Sau khi không cần truy cập pixel bằng CPU nữa:
texture.Apply(
    updateMipmaps: false,
    makeNoLongerReadable: true);  // Bỏ CPU copy, vẫn dùng GPU texture.

// Đến khi thực sự bỏ texture runtime do mình sở hữu:
Object.Destroy(texture);
```

**Hai lưu ý:** (1) `Apply` có thể upload dữ liệu và gây chi phí đáng kể, không dùng để bật/tắt bản CPU mỗi frame; sau `makeNoLongerReadable:true`, `GetPixels/SetPixel` không còn dùng được trên texture đó. (2) `Destroy(texture)` giải phóng tài nguyên của texture runtime khi vòng đời Unity xử lý xong; đó **không phải** lời khuyên hủy Texture Asset dùng chung của nhiều Renderer/Prefab.

### 5.2. Những con số gần đúng để dự toán

Với **RGBA32 không nén**, mỗi pixel có 4 byte. Bỏ qua metadata, alignment, driver overhead:

\[
\text{base level bytes} = \text{width} \times \text{height} \times 4.
\]

| Kích thước | Base level RGBA32 | Nếu có đầy đủ mipmaps (xấp xỉ 4/3) |
| --- | ---: | ---: |
| 512 × 512 | 1 MiB | 1,33 MiB |
| 1024 × 1024 | 4 MiB | 5,33 MiB |
| 2048 × 2048 | 16 MiB | 21,33 MiB |
| 4096 × 4096 | 64 MiB | 85,33 MiB |

Với texture **1024 × 1024 RGBA32 readable** và không mipmap, có thể tồn tại dữ liệu pixel khoảng **4 MiB ở phía CPU** và **4 MiB phục vụ GPU**, cộng metadata/overhead. Không coi **8 MiB** là lượng RAM vật lý process tăng chính xác, nhất là trên hệ dùng shared memory.

**Import format quan trọng:** texture nén ASTC/ETC/BC, mip streaming, atlas, resolution và Read/Write ảnh hưởng footprint. Không mặc định file PNG 500 KiB trên ổ sẽ chỉ chiếm 500 KiB khi được giải nén/render. Texture trong build có thể sử dụng format nền tảng và tài nguyên tạm khi upload, không chỉ định dạng file nguồn.

### 5.3. RenderTexture và GPU buffer có cách dọn riêng

Một RenderTexture màu 1920 × 1080, **8 byte/pixel** ở định dạng half-float RGBA, có color buffer base khoảng:

\[
1920 \times 1080 \times 8 \approx 15{,}82\ \text{MiB},
\]

**chưa tính depth, MSAA, mipmaps, driver alignment hoặc buffer bổ sung**. Nếu vô tình giữ ba RenderTexture toàn màn và hai bản cùng kích thước, chi phí có thể đáng kể dù managed GC gần như không đổi.

- `RenderTexture.Release()` giải phóng **hardware resources** của RenderTexture nhưng **không hủy Unity RenderTexture object**; khi dùng lại, hardware resources có thể được tạo lại.
- Khi code sở hữu một `new RenderTexture(...)`, nên **gọi `Release()` và `Destroy(renderTexture)`** khi vòng đời kết thúc; bỏ reference từ Camera/Material trước nếu chúng còn giữ nó.
- `RenderTexture.GetTemporary(...)` phải ghép với **`RenderTexture.ReleaseTemporary(...)`**, **không** với `Destroy` như buffer tạm tự tạo. Unity có thể giữ texture trong pool để tái sử dụng và giảm alloc.
- `ComputeBuffer`/`GraphicsBuffer` cấp phát memory ngoài managed heap; gọi `Release/Dispose` đúng API và hoàn tất job/graphics operation có liên quan theo contract.

## 6. Managed wrapper, native object và “lưu tham chiếu” khác nhau

Một GameObject chứa MonoBehaviour có thể gồm:

```text
managed heap                  Unity native memory             GPU / driver
┌────────────────────┐       ┌────────────────────────┐      ┌──────────────┐
│ MonoBehaviour C#   │──────►│ Component engine data  │      │              │
│ C# fields          │       │ Transform/Collider     │      │              │
├────────────────────┤       ├────────────────────────┤      │              │
│ Texture2D wrapper  │──────►│ Texture object/metadata│─────►│ Pixel storage│
└────────────────────┘       └────────────────────────┘      └──────────────┘
```

Khi `Destroy(gameObject)`, Unity phá hủy đối tượng engine theo quy tắc vòng đời (thường deferred đến cuối frame). **Biến C# có thể vẫn giữ wrapper**, nhưng object native đã bị hủy; không nên truy cập nó như object còn hợp lệ. Khi managed wrapper không còn strong reference, GC có thể thu hồi lớp vỏ sau đó.

**Không hủy lung tung asset dùng chung:** `Renderer.sharedMaterial` thường trỏ tới Material được nhiều Renderer dùng; `Renderer.material` có thể tạo **Material instance** riêng, khiến memory/counter Material tăng nếu code lặp lại và không quản lý instance đó. Tương tự, việc tạo `new Texture2D`/`new Mesh` mỗi lần mở UI mà không Destroy khi đóng sẽ làm tăng native/graphics objects dù các reference C# nhỏ.

### 6.1. Khi nào gọi API nào?

| Bạn sở hữu gì? | API dọn thích hợp | API KHÔNG thay thế được |
| --- | --- | --- |
| `byte[]` hoặc class C# thuần | Bỏ strong refs; để GC hoạt động. | `Destroy`, `NativeArray.Dispose`. |
| `NativeArray<T>` do code tạo | `Dispose` khi không còn Job đang sử dụng. | `GC.Collect`. |
| Runtime GameObject/Mesh/Texture/Material **do code tạo** | `Destroy` vào thời điểm an toàn. | Chỉ set C# field = null. |
| `new RenderTexture` do code tạo | `Release` resources rồi `Destroy` object. | Chỉ `Release` khi muốn hủy hoàn toàn object. |
| `GetTemporary RenderTexture` | `ReleaseTemporary` vào pool. | `Destroy` trực tiếp trong workflow pool. |
| Addressables handle do service acquire | `Addressables.Release(handle)` theo reference count. | `GC.Collect` hoặc `Destroy` asset dùng chung. |
| `Addressables.InstantiateAsync` tracked instance | `Addressables.ReleaseInstance` khi không còn dùng instance. | Chỉ tắt GameObject/set null. |

**Ghi nhớ:** “ai cấp phát/tải” là chủ sở hữu có trách nhiệm release. Một đối tượng bị **despawn khỏi gameplay** vẫn có thể nằm trong object pool hoặc static cache, nên memory không nhất thiết giảm.

## 7. Đọc Memory Profiler mà không đánh đồng các counters

Unity có **Memory module** trong cửa sổ **Window > Analysis > Profiler** để xem xu hướng theo frame; **Memory Profiler package** cung cấp snapshot chi tiết và so sánh hai thời điểm.

| Chỉ số / giao diện | Dùng để trả lời | Hạn chế |
| --- | --- | --- |
| **Total Used Memory / Tracked in use** | Các allocations Unity theo dõi đang được sử dụng khoảng bao nhiêu. | Không nhất thiết bằng RSS/Process Memory hoặc mọi driver allocation. |
| **Total Reserved / Tracked Reserved** | Unity allocators đã reserve vùng lớn tới đâu. | Có thể gồm capacity chưa dùng, không phải leak tự động. |
| **GC Used / GC Reserved** | Managed heap live/used và dung lượng runtime đã dành. | Không mô tả GPU/native memory đầy đủ. |
| **GC Allocated In Frame** | Managed bytes cấp phát trong frame. | Không chứng minh GC thực thi ở frame đó; có thể khác tổng GC.Alloc trên Main Thread. |
| **Texture/Mesh/Graphics & Graphics Driver** | Dấu hiệu các graphic assets/buffers dùng memory. | Hỗ trợ, cách ước tính và phân loại phụ thuộc phiên bản/driver. |
| **Object/Asset Count** | Số Unity native objects/loaded assets, chẳng hạn Texture/Material. | Đếm object không phải bằng chứng duy nhất của tổng memory bytes. |
| **Untracked Memory / System Used** | Chênh lệch với memory Unity theo dõi, có thể gồm plug-in/driver/OS. | Không tự kết luận “untracked = rò rỉ”. |
| **Snapshot Managed Objects/Native Objects/Allocations** | Object còn sống, đường tham chiếu và phân loại native. | Snapshot capture có overhead, và mức hiển thị chi tiết phụ thuộc platform. |

**Một đồ thị không đủ để chứng minh leak.** Khi `GC Reserved` giữ nguyên nhưng `GC Used` giảm sau khi bỏ reference, có thể đơn giản là runtime giữ vùng đã reserve để cấp phát lần sau. Khi số **RenderTexture/Texture native objects** tăng mỗi lượt vào/ra Scene, cần kiểm cả owners/handles.

### 7.1. Hai công cụ, hai nhịp điều tra

1. **CPU Usage / GC.Alloc**: tìm chỗ **cấp phát managed theo từng frame**, ví dụ `new List<T>` mỗi `Update`.
2. **Memory module**: xem **xu hướng Used/Reserved/Texture/Graphics** theo thời gian và sau chuyển Scene.
3. **Memory Profiler snapshot**: chụp ở một số **mốc trạng thái ổn định**, so hai ảnh chụp để truy **object type/size/root references**.
4. **GPU/system tools**: khi Unity counters không giải thích đầy đủ GPU/driver/OS pressure, dùng công cụ của thiết bị/graphics backend tương ứng.

**Quan trọng:** trong Editor, các đối tượng phục vụ Inspector/Scene View hoặc bản CPU texture có thể khiến memory lớn hơn bản Player. Hãy dùng **Development Build chạy trên thiết bị đích** cho kết luận về giới hạn bộ nhớ và OOM.

## 8. Bài thực hành: cấp phát từng loại và quan sát snapshot

### 8.1. Cấu trúc Scene

Tạo Scene `MemoryKindsLab`:

```text
MemoryKindsLab
├── Main Camera
├── MemoryOwner           (MemoryKindsLab component)
└── Canvas                (Screen Space - Overlay)
    ├── ButtonManagedAllocate
    ├── ButtonManagedRelease
    ├── ButtonNativeAllocate
    ├── ButtonNativeDispose
    ├── ButtonTextureCreate
    ├── ButtonTextureDropCpuCopy
    ├── ButtonTextureDestroy
    ├── ButtonRenderTargetCreate
    └── ButtonRenderTargetDestroy
```

Tạo một Canvas/uGUI đơn giản, dùng chín Button để gọi các public method tương ứng trong script dưới đây qua `Button.onClick`. Không thêm Image/Renderer tham chiếu tới texture demo; bài này đo **tài nguyên do script sở hữu**, không đo ảnh hiển thị.

Script không có `Update` và **không dùng `OnGUI`**, để hạn chế cấp phát ngoài ý muốn trong quá trình đọc `GC.Alloc`. Các nút tác động có chủ đích; giữa mỗi bước hãy để gameplay chạy ổn định vài frame trước khi chụp Memory snapshot.

### 8.2. Code hoàn chỉnh — `MemoryKindsLab.cs`

Tạo `Assets/Scripts/MemoryKindsLab.cs`:

```csharp
using Unity.Collections;
using UnityEngine;

public sealed class MemoryKindsLab : MonoBehaviour
{
    private const int BufferBytes = 4 * 1024 * 1024;
    private const int TextureSize = 1024;

    private byte[] managedBuffer;
    private NativeArray<byte> nativeBuffer;
    private Texture2D runtimeTexture;
    private RenderTexture runtimeTarget;

    // Nút 1: Managed array thuộc heap của C#.
    public void AllocateManaged()
    {
        if (managedBuffer != null)
            return;

        managedBuffer = new byte[BufferBytes];
        managedBuffer[0] = 123;
    }

    // Nút 2: Chỉ bỏ strong reference; GC tự thu hồi sau.
    public void ReleaseManagedReference()
    {
        managedBuffer = null;
    }

    // Nút 3: NativeArray sử dụng unmanaged memory.
    public void AllocateNative()
    {
        if (nativeBuffer.IsCreated)
            return;

        nativeBuffer = new NativeArray<byte>(
            BufferBytes,
            Allocator.Persistent,
            NativeArrayOptions.ClearMemory);
        nativeBuffer[0] = 123;
    }

    // Nút 4: Phải Dispose rõ ràng.
    public void DisposeNative()
    {
        if (nativeBuffer.IsCreated)
            nativeBuffer.Dispose();
    }

    // Nút 5: Texture có dữ liệu CPU có thể đọc
    // và graphics resource sau khi Apply.
    public void CreateReadableTexture()
    {
        if (runtimeTexture != null)
            return;

        runtimeTexture = new Texture2D(
            TextureSize, TextureSize,
            TextureFormat.RGBA32, mipChain: false);
        runtimeTexture.name = "Lab.ReadableTexture";

        // Minh họa nội dung; không SetPixel trên mọi pixel.
        runtimeTexture.SetPixel(0, 0, Color.magenta);
        runtimeTexture.Apply(
            updateMipmaps: false,
            makeNoLongerReadable: false);
    }

    // Nút 6: Bỏ bản pixel mà CPU đọc được,
    // vẫn giữ Texture có thể dùng để render.
    public void DropTextureCpuCopy()
    {
        if (runtimeTexture == null ||
            !runtimeTexture.isReadable)
            return;

        runtimeTexture.Apply(
            updateMipmaps: false,
            makeNoLongerReadable: true);
    }

    // Nút 7: Hủy Texture runtime mình tạo.
    public void DestroyRuntimeTexture()
    {
        if (runtimeTexture == null)
            return;

        Destroy(runtimeTexture);
        runtimeTexture = null;
    }

    // Nút 8: Tạo một graphics render target.
    public void CreateRenderTarget()
    {
        if (runtimeTarget != null)
            return;

        runtimeTarget = new RenderTexture(
            TextureSize, TextureSize,
            24, RenderTextureFormat.ARGB32);
        runtimeTarget.name = "Lab.RuntimeTarget";

        if (!runtimeTarget.Create())
        {
            Debug.LogWarning(
                "Thiết bị không tạo được RenderTexture.");
            Destroy(runtimeTarget);
            runtimeTarget = null;
        }
    }

    // Nút 9: Release hardware, Destroy object.
    public void DestroyRenderTarget()
    {
        if (runtimeTarget == null)
            return;

        runtimeTarget.Release();
        Destroy(runtimeTarget);
        runtimeTarget = null;
    }

    private void OnDisable()
    {
        // Owner kết thúc vòng đời; không giữ native/GPU leaks.
        ReleaseManagedReference();
        DisposeNative();
        DestroyRuntimeTexture();
        DestroyRenderTarget();
    }
}
```

**Điều kiện:** có package/modules `Unity.Collections` theo phiên bản Unity đang dùng; dùng `Allocator.Persistent` nên phải `Dispose`. Texture/RenderTexture có kích thước cố định để so trước/sau; các method trả về sớm nếu tài nguyên đã tồn tại nên không cấp phát trùng khi double-click.

**Lưu ý về code:** thay đổi `Texture2D.Apply` và `RenderTexture.Create` có thể gây upload/rebuild và spike CPU/GPU **trong frame nhấn nút**. Để đo footprint ổn định, hãy ghi snapshot **sau khi thao tác hoàn tất**. Code demo không tự gọi `GC.Collect`, `Resources.UnloadUnusedAssets` hoặc ép graphics driver nhả cache; đó là lựa chọn có chủ đích để quan sát sự khác biệt giữa **used, reserved và resource lifetime**.

### 8.3. Thứ tự thử nghiệm

| Bước | Thao tác | Bộ nhớ liên quan | Dấu hiệu cần tìm |
| --- | --- | --- | --- |
| A | Khởi động Player, để qua khởi tạo Canvas. | Baseline các vùng. | Snapshot **S0**. |
| B | `AllocateManaged`. | Managed. | GC Used/Managed Objects có `byte[]` lớn; snapshot **S1**. |
| C | `ReleaseManagedReference`. | Managed (GC). | Object có thể chỉ biến mất sau GC; GC Reserved có thể còn cao. |
| D | `AllocateNative`. | Native/Unity.Collections. | Native allocations tăng; snapshot **S2**. |
| E | `DisposeNative`. | Native. | Allocation của buffer không còn; allocator reserved có thể chưa giảm. |
| F | `CreateReadableTexture`. | Native object + CPU readable data + GPU resource. | Texture count/graphics/cpu data thay đổi; snapshot **S3**. |
| G | `DropTextureCpuCopy`. | CPU-readable data. | Bản CPU copy giảm khi công cụ hỗ trợ phân tách; GPU texture vẫn tồn tại. |
| H | `DestroyRuntimeTexture`. | Native/graphics. | Texture object/runtime resource bị hủy khi Unity xử lý; không bắt buộc OS memory giảm tức thì. |
| I | `CreateRenderTarget` rồi `DestroyRenderTarget`. | Graphics render target/depth. | RenderTexture/driver tracked memory thay đổi; so snapshot **S4** sau cleanup. |

**Không thực hiện cả chín bước liên tục rồi chỉ chụp một lần**: bạn sẽ không biết allocation đến từ đâu. Sau từng bước, chọn frame bình thường, ghi các counters cùng phiên bản build/thiết bị.

### 8.4. Đọc kết quả đúng

- Nếu `byte[]` được bỏ tham chiếu nhưng **GC Reserved** không giảm, **chưa phải bằng chứng leak**.
- Nếu `NativeArray` không được Dispose và native allocations còn tăng qua nhiều lượt, đó là **nghi vấn leak có chủ sở hữu rõ**.
- Nếu readable texture được bỏ CPU copy nhưng **GPU texture vẫn còn**, đây là **đúng hành vi mong đợi**.
- Nếu `RenderTexture.Release()` làm graphics memory giảm nhưng Unity RenderTexture object vẫn còn trong managed/native object view, đó cũng có thể là **đúng API contract**; bài lab gọi thêm `Destroy`.
- Nếu native/graphics **Reserved** không giảm ngay sau destroy, cần phân biệt **cache/pool** với **live object retention** bằng snapshot/object roots.

## 9. So sánh Memory Profiler snapshots và truy nguồn giữ object

Một phép đo có ích thường cần hai hoặc ba ảnh chụp:

```text
S0: Scene menu ổn định
  └── Load Level / tạo resource
S1: Level hoạt động ổn định
  └── Unload Level / cleanup / vài frame
S2: Trở lại menu ổn định

Lặp lại lần 2 và 3 nếu nghi rò memory theo mỗi lần vào Level.
```

### 9.1. Phân biệt tăng “live objects” và tăng “reserved capacity”

| Quan sát S0 → S1 → S2 | Giải thích có thể | Kiểm tra tiếp |
| --- | --- | --- |
| Managed objects giữ tăng đều sau nhiều vòng. | Static List/event/cache giữ references hoặc session không clear. | **Managed roots/retained references**, type/count, chuỗi chủ sở hữu. |
| Native Object Count tăng mỗi lần mở Scene. | Runtime Material/Texture/Mesh/GameObject không Destroy. | Type, Unity Object references, Scene/asset roots. |
| Graphics allocation tăng nhưng managed ít đổi. | RenderTexture/ComputeBuffer/Texture GPU resource chưa release hoặc driver pool. | RenderTexture owner, driver tracking, graphics profiler. |
| Managed Used giảm, Reserved không giảm. | Heap giữ capacity để tái sử dụng. | Lặp workload, xem used plateau hay tăng mãi. |
| Native Used giảm, System Used gần như không đổi. | Allocator/driver giữ pool hoặc memory ngoài Unity tracking. | Native allocator/Untracked/OS counters qua nhiều chu kỳ. |
| S2 gần S0 sau vài vòng. | Có thể cleanup đúng, memory ổn định. | Vẫn cần test stress và giới hạn thiết bị. |

### 9.2. Root ownership mới cho thấy vì sao object còn sống

Một reference chain có thể là:

```text
DontDestroyOnLoad GameSession
   └── LoadedLevelData
       └── List<Texture2D>
           └── runtime texture / asset reference

Static event publisher
   └── delegate target
       └── Scene controller
           └── cached prefab/texture
```

Để giải phóng đúng, phải **gỡ reference gốc hoặc release đúng handle**, không chỉ hủy một GameObject bất kỳ rồi gọi GC. **Snapshot là bằng chứng về những thứ còn giữ ở thời điểm chụp**, không phải bản đồ hoàn hảo của mọi driver allocation.

Trong phiên bản Memory Profiler mới, giao diện tên gọi như **All Of Memory / Unity Objects / Managed Objects / Roots & Impact** có thể khác theo package; kiểm phiên bản cài đặt trước khi dùng tên tab làm hướng dẫn tự động.

## 10. Tải Asset, đổi Scene và Object Pool tác động gì đến memory?

**Scene unload không luôn có nghĩa toàn bộ Asset liên quan được unload ngay lập tức.** Asset có thể còn được giữ bởi Scene khác, static reference, Addressables handle, cache hoặc pool.

| Hệ thống | Dữ liệu còn sống khi nào? | Hành động cần làm |
| --- | --- | --- |
| `SceneManager.LoadScene(..., Single)` | Các Unity Objects của Scene trước bị unload theo quy tắc; Asset có thể còn references/cache. | Kiểm Asset refs, dùng API unload phù hợp khi cần. |
| `SceneManager.UnloadSceneAsync` (Additive) | Dỡ GameObject/Scene content theo API, nhưng không bắt buộc unload mọi asset ngoài Scene. | Release Addressables/asset handles và runtime resources do service khác sở hữu. |
| `Addressables.LoadAssetAsync<T>` | Handle còn reference count tới asset/dependencies. | `Addressables.Release(handle)` đúng số lần acquire sau khi không còn dùng. |
| `Addressables.InstantiateAsync` | Instance và handle được Addressables track theo API. | `Addressables.ReleaseInstance` theo tracking/ownership. |
| `Object.Instantiate(prefab)` từ prefab Addressable đã load | Clone GameObjects còn sống riêng; prefab asset handle còn giữ dependency. | Destroy clones theo vòng đời, **sau đó** release prefab handle; không nhầm clone với tracked Addressables instance. |
| `ObjectPool<GameObject>` | Inactive instances **vẫn giữ native/graphics references**. | Giới hạn capacity, clear/destroy theo contract, release shared assets khi toàn pool kết thúc. |

**Addressables.Release không luôn đồng nghĩa “VRAM giảm ngay trong frame đó”**: reference counting chỉ cho phép Unity cân nhắc giải phóng khi mọi owner đã release, còn graphics driver/allocator có thể tái sử dụng memory. Xem Memory Profiler và tham chiếu còn sống.

### 10.1. Hai nút “clear” dễ nhầm

- `GC.Collect()`: thu hồi **managed objects không còn reachable**, không tự Destroy GameObject/Texture/RenderTexture/NativeArray native buffer.
- `Resources.UnloadUnusedAssets()`: xem xét giải phóng **asset native không còn references** theo điều kiện Unity; tương đối tốn CPU và không thay thế việc Destroy runtime objects, Release Addressables handles hoặc Dispose native buffer.

Không gọi cả hai mỗi khi đóng một popup. Đó có thể gây frame hitch lớn và không giải quyết nguyên nhân giữ memory. Chỉ thử chúng ở **ranh giới load/unload được kiểm soát**, có đo trước/sau và đã xử lý references/owners trước.

## 11. Khi nào memory được “giải phóng” nhưng biểu đồ chưa giảm?

**Allocated/used, reserved/committed, resident và GPU driver** là những khái niệm khác nhau:

- **Used/in use:** allocations hiện đang phục vụ dữ liệu cụ thể theo hệ thống đếm của công cụ.
- **Reserved:** capacity allocator giữ sẵn để cấp phát lại mà không gọi hệ điều hành mỗi lần.
- **Committed / resident / working set:** memory theo cách OS và allocator quản lý, tùy nền tảng; không mặc định bằng số Unity tracked.
- **Driver/GPU allocations:** có thể dùng pool, staging resources, deferred destruction theo GPU fences, và chia sẻ bộ nhớ vật lý.

```mermaid
flowchart TD
    A["Resource không còn cần dùng"]
    B{"Owner có release đúng API?"}
    C["Live reference / leak<br/>sửa ownership"]
    D["Unity/driver có thể free<br/>hoặc giữ pool/cache"]
    E{"Used/Object count<br/>giảm sau ổn định?"}
    F["Có thể chỉ Reserved/RSS<br/>chưa giảm: đo vòng lặp"]
    G["Kiểm roots, untracked,<br/>platform-specific GPU data"]
    A --> B
    B -->|"Chưa"| C
    B -->|"Có"| D --> E
    E -->|"Có"| F
    E -->|"Không"| G
```

**Không ép GC/UnloadUnusedAssets chỉ để làm biểu đồ trông đẹp**. Mục tiêu thực tế là **không vượt memory budget, không tăng live resources vô hạn và không gây stutter/OOM** khi lặp gameplay.

## 12. Dự toán memory và chiến lược giảm footprint

| Nguồn chi phí | Đòn bẩy trước tiên | Trade-off |
| --- | --- | --- |
| Managed objects cấp phát mỗi frame | Tái sử dụng List/array, cache kết quả, giảm string/LINQ hot path. | Cần quản lý capacity và không giữ cache khổng lồ vô thời hạn. |
| Managed large object graphs | Giảm số wrapper/duplicate data, bỏ static references, chia profile/save cache. | Thêm công việc khi cần tái tạo dữ liệu. |
| NativeArray/Collections | Pool buffers, capacity hợp lý, Dispose khi kết thúc service, tránh copy thừa. | Native memory vẫn chiếm RAM trong lúc buffer giữ capacity. |
| Texture import | Giảm resolution, compression theo target, Read/Write off khi không cần CPU, mipmaps/streaming phù hợp. | Chất lượng hình ảnh, upload/stutter và giới hạn platform format. |
| Mesh | Đơn giản hóa mesh, nén dữ liệu, Read/Write off nếu không sửa runtime, dùng chung mesh. | Không truy cập/chỉnh data CPU sau khi upload. |
| RenderTexture | Chọn HDR/MSAA/depth cần thiết, giảm resolution/render scale, dùng pool/temporary RT đúng API. | Độ sắc nét, hiệu ứng và tốc độ tạo/reuse. |
| Object Pool | Giới hạn số inactive instances, phân cấp ưu tiên VFX/SFX, clear theo Scene owner. | Reinstantiate gây CPU spike nếu pool quá nhỏ. |
| Addressables/AssetBundles | Tải theo Scene/feature, release handles khi không dùng, tránh reference root thừa. | Thời gian tải lại và asset dependency shared. |
| Audio | Chọn PCM/ADPCM/Vorbis và Load Type/Streaming phù hợp. | CPU decode, độ trễ, kích thước dữ liệu. |

**Ngân sách phải theo thiết bị đích**, không chỉ theo máy dev. Một texture 4K RGBA32 có thể dùng khoảng **64 MiB base level** trước mipmaps; vài texture hoặc render targets tương tự đã là mức đáng kể trên thiết bị RAM thấp. Nhưng không thể quyết định chỉ từ pixel count: **GPU compression, stream mips, format, shared textures và lifetime thực tế** mới quyết định bộ nhớ đang giữ.

### 12.1. Ưu tiên giảm tải trong đúng vùng

Nếu **GC Used** tăng do một static cache, giảm texture resolution có thể không giải quyết vấn đề. Nếu **graphics allocations** tăng mỗi lần mở pause menu do mỗi lần tạo RenderTexture mới, thay `List<T>` bằng array không giúp. Mọi tối ưu phải nối được:

```text
Triệu chứng → counter → snapshot/owner → API cấp phát
           → sửa lifecycle/data/format → đo lại trên target
```

## 13. Thiết kế kiểm thử memory sau nhiều vòng vào/ra Scene

### 13.1. Một kịch bản lặp có kiểm soát

1. Khởi chạy Player, ghi **S0** tại menu sau warm-up.
2. Vào Level 1, tải Texture/Audio/Prefab cần thiết, ghi **S1** sau khi ổn định.
3. Quay menu, đóng pool dùng riêng cho Level, destroy runtime resources và release Addressables handles, ghi **S2**.
4. Lặp **5–10 chu kỳ** với cùng thao tác, ghi trend giữa các lần quay menu (S2, S4, S6...).
5. Nếu dùng debug build có nhiều logging/profiler data, giảm chúng về cấu hình tương đương trước khi kết luận.
6. Khi live resource count tăng không có giới hạn, chụp snapshots để tìm **owner giữ reference**. Nếu chỉ reserved plateau, kiểm khả năng tái sử dụng cache.

### 13.2. Ma trận chấp nhận

| Ca | Tình huống | Kỳ vọng chính |
| --- | --- | --- |
| M1 | `new byte[4 MiB]` rồi bỏ reference. | Managed live object không còn khi GC thu hồi, reserved có thể ở lại. |
| M2 | `NativeArray<byte>` tạo và Dispose. | Native buffer không còn là allocation sống; không double Dispose. |
| M3 | Texture runtime readable rồi `Apply(false,true)`. | Bản CPU readable bị bỏ; Texture vẫn dùng cho render. |
| M4 | Destroy runtime Texture sau vài frame. | Texture object/native resource được dọn theo owner; không cần GPU RSS giảm ngay. |
| M5 | Create/Destroy RenderTexture nhiều lần. | Không tăng số live RT vô hạn; kiểm graphics/cache behavior. |
| M6 | Unload Scene Additive. | GameObjects bị dỡ; assets do service khác giữ phải release riêng. |
| M7 | Addressables handle còn sống. | Asset/dependencies có thể tiếp tục ở memory. |
| M8 | Release Addressables handle, clone pool vẫn sống. | Phải xét ownership và destroy clones đúng trình tự; không dựa release sớm. |
| M9 | Static event vẫn giữ Scene Controller. | Snapshot roots cho thấy reference; unsubscribe khi owner kết thúc. |
| M10 | GC Used giảm, GC Reserved không giảm. | Chưa coi là leak; kiểm live managed objects và reuse. |
| M11 | Đổi texture import sang Read/Write disabled. | CPU readable copy giảm trên build thích hợp; verify bằng snapshot. |
| M12 | Chạy bản Player trên Android/iOS/desktop. | Counters/giới hạn khác nhau; không dùng Editor làm số liệu đích. |

**Một phép thử PASS không nhất thiết là “mọi counter trở về đúng số trước khi chạy”**. Dấu hiệu đáng tin hơn là **không tăng live roots/objects/allocations ngoài chủ đích** sau nhiều chu kỳ và **peak memory ở trong giới hạn an toàn** của platform.

## 14. Troubleshooting: đọc dấu hiệu từ loại memory

| Triệu chứng | Nguyên nhân có thể | Kiểm trước |
| --- | --- | --- |
| GC Used thấp nhưng app bị OOM. | Texture/RT/audio/native hoặc driver memory lớn. | Memory snapshot native/graphics + OS memory. |
| GC Reserved cao dù đã xóa List. | Runtime giữ managed heap capacity. | Live objects/count, gọi lại workload, không ép GC như giải pháp mặc định. |
| GC.Alloc mỗi frame cao. | Cấp phát List/string/closure/LINQ hoặc log. | CPU Usage Hierarchy sort GC.Alloc, profiler markers. |
| Native memory tăng khi dùng Job System. | NativeArray Persistent không Dispose, container capacity tăng. | IsCreated, owner lifecycle, Memory Profiler native allocations. |
| GPU memory tăng mỗi lần chụp ảnh. | Tạo RenderTexture/Texture2D/ComputeBuffer rồi quên Release/Destroy. | Ràng buộc owner, Object count, RT/Buffer APIs. |
| Texture cùng hình nhưng footprint đôi. | Read/Write enabled giữ CPU copy. | Import settings, Texture.isReadable, build target. |
| Texture file PNG nhỏ nhưng RAM lớn. | Runtime format giải nén thành RGBA32, mipmaps và CPU copy. | Texture format/mips/streaming/resolution. |
| Scene unload mà asset vẫn còn. | Static refs, AssetBundle/Addressables handles, pool, Scene khác. | Asset references/Memory Profiler roots. |
| Destroy GameObject nhưng Texture Asset vẫn được load. | Shared assets/handle chưa release hoặc resource còn owner khác. | Ownership giữa instances và asset handle. |
| Memory đã release nhưng process RSS không tụt. | Allocator/driver cache, fragmentation, deferred reclaim. | Live allocations, reserved/tracked/untracked, lặp chu kỳ. |
| Tắt Read/Write rồi `GetPixels` lỗi. | CPU pixel copy không còn. | Dùng GPU copy API hoặc giữ readable nếu yêu cầu CPU hợp lệ. |
| `RenderTexture.Release()` xong mà object vẫn tồn tại. | Release chỉ bỏ hardware resource, không Destroy Unity object. | `Destroy` khi owner không dùng RT nữa. |
| Pool VFX inactive vẫn ăn memory. | Inactive GameObject/Particle/Mesh/Texture refs còn trong pool. | Pool size/capacity, destroy idle instances, release shared assets. |
| `Resources.UnloadUnusedAssets` không giảm như mong đợi. | Assets còn reference hoặc memory cache/reserved. | Static references, Addressables handles, native object roots. |
| Memory snapshot không cho thấy driver allocation đầy đủ. | Driver/external plug-in memory untracked hoặc giới hạn profiler/platform. | GPU tool/OS metrics và plugin allocator tracking. |
| Editor dùng nhiều memory hơn Player. | EditorLoop, Inspector/Scene view, readable textures/Profiler overhead. | Development Player trên thiết bị đích. |

**Trình tự debug:** **xác định counter tăng → phân biệt managed/native/graphics → chụp và so snapshots → tìm root/owner → xác định API cấp phát và release → lặp workflow trên Player target**. Đừng khắc phục OOM GPU bằng cách chỉ chạy `GC.Collect`.

## 15. Bài tập tự kiểm tra

Các bài là **tình huống độc lập**. Hãy trả lời trước khi xem phần tự đối chiếu.

### Bài 1 — Phân loại

Phân loại nơi lưu phần dữ liệu chính và cách cleanup: `byte[]`, `NativeArray<byte>` Persistent, runtime `Texture2D`, `RenderTexture.GetTemporary` và `ComputeBuffer`.

### Bài 2 — Heap chưa giảm

Một script bỏ reference tới `byte[4 MiB]`, sau đó **GC Used** giảm nhưng **GC Reserved** vẫn giữ nguyên. Đây có phải leak 4 MiB không? Cần xem thêm gì?

### Bài 3 — Texture RGBA32

Một Texture2D **2048 × 2048, RGBA32, không mipmaps** có base pixel bytes xấp xỉ bao nhiêu MiB? Nếu còn bản CPU readable đầy đủ và dữ liệu GPU tương tự, footprint dữ liệu pixel tổng gần bao nhiêu MiB, chưa xét overhead?

### Bài 4 — RenderTexture

Một RenderTexture color-only **1920 × 1080, 8 byte/pixel**, không MSAA/mipmaps, cần base color storage bao nhiêu MiB? Vì sao hình thực tế có thể tốn hơn?

### Bài 5 — Khác API

Người học viết `new RenderTexture(...)`, rồi chỉ gọi `Release()` và không `Destroy()`. Còn tồn tại loại resource nào? Nếu dùng `RenderTexture.GetTemporary` thay vì `new` thì phải gọi API nào?

### Bài 6 — NativeArray leak

Một MonoBehaviour mỗi lần bật tạo `new NativeArray<float>(100000, Allocator.Persistent)`, tắt component chỉ set biến về default và không Dispose. GC có xử lý không? Cần sửa vòng đời ra sao?

### Bài 7 — Addressables và Object Pool

Pool chứa 50 NPC clone từ Prefab được tải bằng `Addressables.LoadAssetAsync<GameObject>`. Khi unload Level, dev gọi `Addressables.Release(handle)` nhưng vẫn giữ 50 NPC inactive trong pool. Vì sao memory chưa về mức cũ và thứ tự cleanup an toàn hơn?

### Bài 8 — Hai counters

Sau khi đóng Scene, **Native Used** giảm nhưng **System Used Memory/RSS** không đổi. Nêu hai giả thuyết không phải leak và một cách kiểm tiếp.

### Bài 9 — CPU readable

Một texture import bật Read/Write vì hệ cần `GetPixels` lúc load. Sau khi texture đã được upload, game không bao giờ cần GetPixels nữa. Có thể tối ưu thế nào? Điều gì sẽ không còn làm được với texture sau khi bỏ CPU copy?

### Bài 10 — Điều tra OOM

Game mobile bị OOM sau khi vào/ra một màn ba lần; **GC Used** giữ gần như không đổi, còn số RenderTexture native objects tăng mỗi vòng. Nên ưu tiên kiểm loại bộ nhớ/owner/API nào? Tại sao giảm List allocation chưa phải hướng chính?

### Tự đối chiếu

1. **Bài 1:** `byte[]` là managed/GC; `NativeArray` có dữ liệu native cần Dispose; runtime Texture2D có wrapper/native và graphics (có thể CPU copy) cần Destroy khi owner kết thúc; GetTemporary RT cần ReleaseTemporary; ComputeBuffer graphics/native cần Release/Dispose đúng API.
2. **Bài 2:** Chưa. Used giảm nghĩa managed objects có thể đã được thu hồi; Reserved là capacity runtime giữ lại. So live objects và xem reserved/used ổn định qua nhiều vòng.
3. **Bài 3:** `2048 × 2048 × 4 = 16.777.216 byte = **16 MiB**`. Hai bản CPU+GPU tương đương khoảng **32 MiB dữ liệu pixel**, không phải RAM OS thực tế chính xác.
4. **Bài 4:** `1920 × 1080 × 8 = 16.588.800 byte ≈ **15,82 MiB**`. Depth, MSAA, alignment, staging/driver và buffers phụ có thể tăng chi phí.
5. **Bài 5:** Hardware resource đã Release nhưng Unity RenderTexture object vẫn còn; dùng `Destroy` khi không còn sở hữu. GetTemporary phải ghép với `ReleaseTemporary`.
6. **Bài 6:** Không. Native container không được GC tự giải phóng; giữ một owner reference, Dispose trong OnDisable/OnDestroy sau khi bảo đảm job pending đã Complete, không reset struct trước Dispose.
7. **Bài 7:** 50 clone vẫn là GameObject/native state sống và còn dependencies/refs; nên stop spawn, thu hồi/destroy mọi clone và pool instance, đợi điểm dọn phù hợp, sau đó release asset handle do pool sở hữu.
8. **Bài 8:** Allocator còn reserved capacity hoặc graphics driver/cache/deferred reclaim; kiểm Object Count/native allocations và lặp chu kỳ, đối chiếu OS/driver counters.
9. **Bài 9:** Tắt Read/Write nếu chỉ cần CPU ở import workflow, hoặc với runtime texture gọi `Apply(..., true)` sau xử lý; sau đó `GetPixels/SetPixel` không còn dùng được trên texture đó.
10. **Bài 10:** Ưu tiên **native/graphics RenderTexture**: xem chỗ `new RenderTexture`, owner còn giữ reference, `Release/Destroy`, Camera/Material bindings và snapshots; List/GC không giải thích số RT tăng.

## 16. Checklist và tài liệu tham khảo

- [ ] Phân biệt **managed heap, native Unity/NativeArray và graphics/driver memory** trước khi tối ưu.
- [ ] Không coi **GC Used/Reserved** là tổng bộ nhớ ứng dụng; biết cách xem process/OS counters.
- [ ] Không cộng các counter có phạm vi giao nhau mà chưa hiểu cách Unity phiên bản đó thống kê.
- [ ] Managed objects được giải phóng khi hết strong refs và GC thu hồi; không ép GC từng frame.
- [ ] Native containers có owner và Dispose rõ, hoàn tất jobs trước khi giải phóng.
- [ ] Runtime `GameObject/Texture/Mesh/Material` được Destroy đúng lúc; không hủy shared assets tùy tiện.
- [ ] `RenderTexture.Release` khác `Destroy`; GetTemporary/ReleaseTemporary có cặp API riêng.
- [ ] ComputeBuffer/GraphicsBuffer được Release/Dispose theo vòng đời owner.
- [ ] Đã xét CPU-readable copy của Texture/Mesh, import formats, compression, resolution và mipmaps.
- [ ] Memory Profiler module dùng theo dõi trend, snapshot dùng so live objects/roots.
- [ ] Profiler capture được thực hiện trên **Player thiết bị đích** khi đánh giá memory budget.
- [ ] Scene/Addressables/Object Pool có hợp đồng ownership; unload/destroy/release đúng thứ tự.
- [ ] Không coi `Resources.UnloadUnusedAssets`/`GC.Collect` là giải pháp thay thế release đúng API.
- [ ] Đã thử nhiều vòng vào/ra Scene và so **live allocations** với reserved/cache.
- [ ] Khi nghi graphics OOM đã đối chiếu graphics/driver/OS tools ngoài managed heap.
- [ ] Mọi tối ưu phải được đo lại về peak RAM, frame stutter và chất lượng hình ảnh/gameplay.

### Tài liệu Unity chính thức (đối chiếu theo Editor/package version)

- [Unity — Memory in Unity introduction](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/performance-memory/overview): managed, unmanaged C# và native memory.
- [Unity — Managed memory introduction](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/performance-memory/managed-memory/introduction): GC, native objects và `UnloadUnusedAssets`.
- [Unity — Tracking garbage collection allocations](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/performance-memory/managed-memory/track-garbage-collection): `GC.Alloc` và Profiler.
- [Unity — Memory Profiler module introduction](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/visualizing-data/memory/introduction): overview và snapshots qua package.
- [Unity — Memory Profiler module reference](https://docs.unity.com/en-us/engine/6000.7/manual/analysis/profiler/visualizing-data/memory/memory): Memory/Texture/Graphics/GC counters.
- [Unity — Unmanaged C# memory](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/performance-memory/unmanaged-memory): NativeArray/Allocator.
- [Unity — Texture.isReadable](https://docs.unity3d.com/kr/current/ScriptReference/Texture-isReadable.html): CPU-addressable texture data.
- [Unity — Texture2D.Apply](https://docs.unity3d.com/kr/6000.0/ScriptReference/Texture2D.Apply.html): `makeNoLongerReadable`.
- [Unity — RenderTexture.Release](https://docs.unity3d.com/cn/6000.0/ScriptReference/RenderTexture.Release.html): giải phóng hardware resources.
- [Unity — RenderTexture.ReleaseTemporary](https://docs.unity3d.com/cn/current/ScriptReference/RenderTexture.ReleaseTemporary.html): trả temporary render target cho pool.
- [Unity — NativeArray.Dispose](https://docs.unity3d.com/cn/6000.0/ScriptReference/Unity.Collections.NativeArray_1.Dispose.html): giải phóng native allocation.

**Ghi nhớ:** **Managed** thuộc quyền quản lý của GC và có các chỉ số Used/Reserved; **native** thuộc vòng đời của Unity Object/allocator/NativeContainer; **graphics** gắn với GPU resources, driver và có thể có bản dữ liệu CPU tương ứng. Một `Texture2D` hay `RenderTexture` vì vậy không thể được giải thích trọn vẹn bằng `GC Used`.

Trong **GAME_UNITY**, hãy đi từ **triệu chứng → nhóm bộ nhớ → owner và API release → Memory Profiler snapshot → kiểm tra theo nhiều chu kỳ trên build thiết bị đích**. Chỉ khi biết tài nguyên nào đang thật sự còn sống và vì sao, bạn mới quyết định đúng nên bỏ CPU copy, giảm texture format, clear pool, Dispose NativeArray hay Release Addressables handle — thay vì thử gọi GC và hy vọng toàn bộ bộ nhớ biến mất.
