# Sử dụng Memory Profiler và so sánh snapshot

## 1. Vì sao nhìn thấy bộ nhớ tăng chưa đủ để kết luận rò rỉ?

Một game Unity chạy ổn ở Scene menu với mức sử dụng bộ nhớ vừa phải. Sau khi vào level có nhiều Prefab, texture, animation và AudioClip, bộ nhớ tăng mạnh. Khi trở về menu, một phần bộ nhớ không giảm về đúng mức ban đầu. Đây có phải **memory leak**?

Câu trả lời có thể là **có**, **không**, hoặc **chưa đủ dữ liệu**. Unity và hệ điều hành dùng các allocator, vùng heap dự phòng, bộ nhớ GPU/driver và cơ chế cache. Một đối tượng có thể đã được hủy nhưng vùng nhớ vẫn được allocator giữ lại để sử dụng lần sau. Ngược lại, một đối tượng không còn hiển thị trong Scene vẫn có thể được giữ sống bởi static event, singleton, AssetBundle/Addressables handle hoặc một danh sách không được dọn.

Để phân biệt, ta cần **Memory Profiler**: chụp trạng thái bộ nhớ tại các mốc có kiểm soát, so sánh snapshot, truy vết object/reference còn tồn tại và đối chiếu với mức sử dụng tiến trình trên **thiết bị đích**.

Bài thuộc chương **Bộ nhớ và tải** của module `GAME_UNITY`. Kiến thức gắn với Scene, GameObject/Prefab, C# và `MonoBehaviour`, quản lý texture/mesh/audio, Addressables/AssetBundle, vòng đời tài nguyên và đo hiệu năng của Player build.

Sau bài học, bạn có thể:

1. Phân biệt **managed heap**, **native allocations**, **graphics memory** và **dung lượng tiến trình do OS báo**, không cộng nhầm các chỉ số chồng lấp.
2. Thiết lập và sử dụng gói **Memory Profiler** của Unity để chụp snapshot trên Editor hoặc Player.
3. So sánh các mốc **baseline → load → release → unload → lặp lại**, tìm loại object còn giữ và đường tham chiếu giữ nó sống.
4. Nhận ra sự khác nhau giữa **leak thực sự**, **cache/pool có chủ đích**, **heap reserved** và **độ trễ giải phóng**.
5. Viết một Scene thử nghiệm C# có vòng đời RenderTexture và Prefab rõ ràng để tạo dữ liệu đo lặp lại.
6. Lập báo cáo có số liệu, bằng chứng và hành động sửa đúng owner thay vì gọi GC hay unload bừa bãi.

## 2. Mô hình bộ nhớ cần hiểu trước khi mở Profiler

```mermaid
flowchart TD
    Load[Scene / Prefab / Addressables / Resources] --> Managed[Managed C# objects & references]
    Load --> Native[Unity native objects & allocations]
    Native --> Graphics[Textures / Mesh / RenderTexture / GPU resources]
    Managed --> Ownership[Static fields / events / collections / handles]
    Ownership --> Reachable{Còn reference hợp lệ?}
    Reachable -->|Có| Retained[Object tiếp tục được giữ]
    Reachable -->|Không| Eligible[Có thể được thu gom theo cơ chế phù hợp]
    Native --> Allocator[Allocator reserved / free blocks]
    Graphics --> Driver[Graphics driver / OS memory]
    Retained --> Snapshot[Memory Profiler snapshot]
    Eligible --> Snapshot
    Allocator --> Snapshot
```

| Tầng | Chứa gì? | Rủi ro hiểu sai |
| --- | --- | --- |
| **Managed memory** | Object C# thuần, array, string, collection và wrapper managed của Unity Object | GC chỉ thu gom thứ không còn reachable theo managed references; không trực tiếp giải phóng mọi tài nguyên native/GPU. |
| **Native memory** | Unity engine objects, native arrays, allocator blocks, dữ liệu của một số asset/engine systems | Một `GameObject` có cả phần managed và native, không thể chỉ nhìn C# heap để biết tổng chi phí. |
| **Graphics memory** | Texture, RenderTexture, mesh buffers, render targets và tài nguyên GPU tùy nền tảng | Một texture có thể có bản CPU-readable và GPU copy; memory accounting khác nhau giữa API/driver. |
| **Reserved vs Allocated/Used** | Vùng allocator giữ trước và phần đang dùng trong vùng đó | Reserved không giảm sau Destroy chưa chắc là leak; allocator có thể giữ lại capacity. |
| **OS process memory** | Mức tiến trình do Android/iOS/PC đo, cùng các vùng hệ thống/driver theo định nghĩa công cụ | Không nhất thiết khớp số Unity tracked; RSS, PSS, footprint và committed memory không đồng nghĩa. |
| **Disk/asset size** | File texture, bundle, AudioClip hoặc dữ liệu trên đĩa | Kích thước nén trên disk không bằng kích thước sau giải nén trong RAM/VRAM. |

**Không cộng tùy tiện** các cột “Unity allocated”, “managed”, “textures” và “graphics” thành tổng ứng dụng: một số mục là **tập con** của mục khác hoặc được thống kê ở phạm vi khác nhau. Hãy đọc định nghĩa từng biểu đồ/counter trong chính phiên bản Unity Memory Profiler đang dùng.

### 2.1. Texture và RenderTexture: tính sơ bộ trước khi đo

Với texture RGBA 8-bit, **một mặt ảnh không nén** kích thước `1024 × 1024` có dữ liệu màu cơ sở:

```text
1024 × 1024 × 4 byte = 4.194.304 byte = 4 MiB
16 texture cùng cấu hình ≈ 64 MiB dữ liệu màu cơ sở
```

Đây chỉ là **ước lượng tầng dữ liệu màu**, chưa bao gồm mipmaps, MSAA, depth/stencil, row alignment, driver, CPU copies, compression, copy tạm hay render pass phụ. Nếu texture được nén bằng ASTC/BC/ETC phù hợp platform thì footprint khác; còn `RenderTexture` thường cần vùng ảnh ghi được với cấu hình riêng.

**Bộ nhớ 4 MiB không phải “file PNG phải nặng 4 MiB”**. Dung lượng file phụ thuộc nén trên đĩa, trong khi runtime resource được biểu diễn theo định dạng do engine và graphics API sử dụng.

### 2.2. Destroy object không đồng nghĩa giải phóng ngay mọi byte

- `Destroy(gameObject)` hủy Unity Object theo vòng đời engine; việc hủy thường được hoàn tất vào thời điểm thích hợp trong frame, không phải mọi cấp phát đều được trả về OS tức thì.
- GC thu gom managed objects **khi không còn managed reference hợp lệ** và theo thời điểm GC chạy. Cần phân biệt object đã không còn native instance nhưng wrapper managed vẫn được event/list giữ.
- `Resources.UnloadUnusedAssets()` có thể dọn asset không còn được sử dụng theo quy tắc của Unity, nhưng có chi phí và không thể thay một cơ chế release reference sai. Nó không nên bị gọi mỗi frame.
- Memory allocator có thể giữ **reserved capacity** để tránh cấp phát lại; sau cleanup, OS memory vẫn cao hơn baseline là điều cần điều tra, **không tự động là leak**.

## 3. Công cụ đo: mỗi công cụ trả lời một câu hỏi khác nhau

| Công cụ | Khi dùng | Kết quả nên tìm |
| --- | --- | --- |
| **Unity Profiler → Memory module** | Theo dõi xu hướng bộ nhớ theo thời gian và nhận diện mốc tăng đột biến | Unity allocated/reserved, managed heap, GC, texture/mesh khi phiên bản hỗ trợ các counter đó. |
| **Unity Memory Profiler package** | Chụp và phân tích snapshot, so sánh danh mục và object/reference | Managed/Native/Unity Objects, Assets, allocations, tên/type, reference chain và diff. |
| **Memory Profiler comparison view** | Đặt hai snapshot cùng điều kiện cạnh nhau | Object/type nào tăng giảm, nhóm nào vẫn còn sau unload. |
| **Unity Profiler CPU/Timeline** | Tìm thời điểm tăng GC, deserialize/load, `UnloadUnusedAssets`, cleanup spike | Thời gian CPU, không phải chỉ số dung lượng bộ nhớ. |
| **Android Studio/ADB, Xcode Instruments, OS diagnostics** | Xác nhận footprint tiến trình, memory pressure và OS termination trên thiết bị | Process-level PSS/RSS/footprint theo định nghĩa OS; không thay thế đồ thị object của Unity. |
| **Frame Debugger/GPU tooling** | Khi nghi render target/texture và graphics API | Tài nguyên render, pass, draw/attachments; chi phí GPU riêng. |

Gói **Memory Profiler** thường được cài qua **Window → Package Manager**, tìm package Memory Profiler chính thức; mở công cụ ở **Window → Analysis → Memory Profiler** trên các phiên bản hỗ trợ. Tên menu, bảng như `All Of Memory`, `Unity Objects`, `Managed Objects`, `References`, `Compare` hoặc `Diff` có thể thay đổi theo phiên bản package; **làm theo giao diện phiên bản project**, không dựa máy móc vào tên nút từ một video cũ.

**Unity Profiler Memory module ≠ Memory Profiler snapshot package.** Module Profiler theo dõi các counter liên tục; package chụp một lát cắt chi tiết hơn về các object/references. Cả hai bổ sung cho nhau.

## 4. Chụp ở Editor hay Player build?

Một snapshot trong Editor chứa tài nguyên của chính Editor, cửa sổ Scene, Inspector, preview asset, editor-only code và cache có thể không tồn tại ở build phát hành. Vì vậy:

- Dùng **Editor snapshot** để debug nhanh cấu trúc reference khi đang phát triển.
- Dùng **Player snapshot** trên Android/iOS/PC đúng cấu hình để xác nhận bộ nhớ thực tế của game.
- Dùng **OS tools** để theo dõi footprint/peak và memory pressure vì không phải mọi vùng driver/graphics được Unity liệt kê đầy đủ.

### Thiết lập để phép đo so được

Trước khi chụp, ghi:

| Thông tin | Ví dụ trường cần giữ |
| --- | --- |
| Build | Commit, build ID, Development/Release, IL2CPP/Mono, scripting backend, stripping. |
| Unity | Editor version, Memory Profiler package version, URP/HDRP/Built-in. |
| Thiết bị | Model, OS, RAM, graphics API, resolution/render scale. |
| Scene | Scene nào đang loaded (kể cả additive), số Enemy/Prefab active, UI hiện/ẩn. |
| Trạng thái cache | Vừa cold-start hay đã warm, Addressables/bundles còn handle nào, texture streaming. |
| Thời điểm | Sau load bao nhiêu frame/giây, có GC/unload hoặc OS interruption không. |
| Quality | Texture quality/compression, mipmap streaming, shadow, MSAA, render target size. |

**Không so trực tiếp** một snapshot lấy trong Editor Windows và một snapshot trên Player Android để kết luận có leak. Bối cảnh và bộ nhớ nền của hai tiến trình khác nhau.

### Chi phí của việc chụp snapshot

Việc capture có thể **tạm dừng/hitch**, sử dụng thêm bộ nhớ để tập hợp dữ liệu, tác động GC hoặc trạng thái hệ thống tùy Unity/package/platform. Trên thiết bị đang gần giới hạn RAM, **chụp snapshot có thể làm crash/OOM**, dù game ở trạng thái bình thường vẫn đủ RAM.

Vì vậy, có hai phép đo độc lập:

1. **Snapshot để phân tích ownership/references** trong môi trường có thể chụp an toàn.
2. **Peak process memory trong bài chơi không capture** để kiểm tra ngân sách RAM thực tế và crash risk.

Không dùng FPS hoặc peak footprint đúng lúc Memory Profiler đang capture làm kết luận về gameplay bình thường.

## 5. Quy trình chuẩn: baseline → load → release → unload → lặp lại

Một snapshot đơn lẻ không thể cho biết đối tượng đang tăng hay giảm. Hãy xây **chuỗi mốc có cùng điều kiện**.

```mermaid
flowchart TD
    A[A - Menu baseline, warm-up ổn định]
    B[B - Đã tải gameplay/asset, các đối tượng sống]
    C[C - Hủy instance / unload Scene, đợi lifecycle]
    D[D - Release handle và optional unused-asset unload]
    E[E - Lặp load/release 10-20 vòng]
    A --> B --> C --> D --> E
    E --> Compare[So A-B, B-C, C-D và D sau các vòng]
    Compare --> Roots[Truy tìm reference owner của phần còn giữ]
```

### Mỗi mốc đặt một câu hỏi

| Mốc | Hành động thực | Câu hỏi snapshot |
| --- | --- | --- |
| **A — Baseline** | Khởi động, mở menu, warm-up đủ để ổn định | Những tài nguyên **hợp lệ** của menu/bootstrap là gì? |
| **B — Loaded** | Nạp level, spawn Enemy/UI, texture/audio, RenderTexture | Có bao nhiêu object/resource tăng khi nội dung đang dùng? |
| **C — Instances released** | Destroy/return pool theo chính sách, unload gameplay Scene, đợi ít nhất frame kết thúc | Object nào đã giảm? Object nào vẫn còn vì asset/handle/reference? |
| **D — Asset release/cleanup** | Release đúng owner, tùy phép thử gọi unused-asset unload ở mốc riêng | Bộ nhớ nào là asset có thể giải phóng, bộ nhớ nào vẫn bị giữ? |
| **E — Repeated cycle** | Lặp 10–20 lần cùng đường load/release, chụp sau vòng 1, 5, 10, 20 | Mức bộ nhớ **hội tụ đến plateau** hay tăng dần sau mỗi vòng? |

**Chụp A và D trong cùng trạng thái logic**: cùng Scene menu, cùng camera, cùng UI hiện, cùng số NPC, cùng trạng thái Addressables/bundles theo hợp đồng. So A (menu) với B (level đầy đồ) chỉ cho biết **chi phí nội dung đang dùng**, chưa phải leak.

### Dòng thời gian kiểm thử gợi ý

1. Tắt những hệ không nằm trong phép thử; ghi chất lượng, Scene và build.
2. Chạy Player build, vào menu, đợi warm-up. Chụp **A**.
3. Load Scene gameplay và spawn số object xác định. Đợi khởi tạo/streaming ổn định. Chụp **B**.
4. Destroy hoặc return pool đúng theo thiết kế, unload Scene theo code, đợi các callback hủy/cleanup chạy. Chụp **C**.
5. Release handle Addressables/AssetBundle/RenderTexture và nếu cần, gọi `Resources.UnloadUnusedAssets()` trong **một nhánh thử riêng**. Đợi hoàn tất. Chụp **D**.
6. Lặp và chụp **D5/D10/D20** sau từng nhóm vòng; kiểm tra có tăng theo số vòng hay không.
7. Lưu snapshot cùng ảnh trạng thái game và log ownership (số handle, instance, resource còn sống).

**Tránh “dọn sạch trước mọi snapshot” một cách vô điều kiện:** nếu muốn đo memory khi gameplay thực đang chạy, đừng tự gọi GC.Collect hoặc UnloadUnusedAssets cho tất cả các mốc mà bản game không bao giờ gọi. Có thể thiết kế thêm nhánh “sau explicit cleanup” để phân biệt nguyên nhân, nhưng phải gắn nhãn để không trộn hai chế độ.

## 6. So sánh snapshot bằng một câu hỏi cụ thể

Trong Memory Profiler package, mở snapshot A và B rồi dùng tính năng **Compare**/so sánh của phiên bản đang dùng. Sau đó lặp cho B–C và C–D. Đừng chỉ nhìn một con số tổng rồi kết luận.

### 6.1. Bảng đọc diff

| So sánh | Kỳ vọng | Nếu khác kỳ vọng, điều tra |
| --- | --- | --- |
| **B − A** | Texture/mesh/audio/Prefab tăng tương ứng nội dung được load | Tăng lớn hơn dự toán: trùng asset, clone Material, RenderTexture, bản CPU texture đọc được. |
| **C − B** | Số GameObject/Component sống giảm; một số asset vẫn giữ do reference hoặc cache | GameObject đáng lẽ Destroy nhưng còn trong pool/singleton, static event, UI references hoặc Scene chưa unload. |
| **D − C** | Các asset thực sự unused có cơ hội được dọn sau release/unload | Addressables handle chưa release, texture vẫn gắn Material, ScriptableObject vẫn được root giữ, AssetBundle còn owner. |
| **D10 − D1** | Sau các vòng warm-up, số retained objects/tài nguyên chính **ổn định** theo cache policy | Tăng đều mỗi vòng: listener không gỡ, RenderTexture không Release/Destroy, instance dồn, handle bị mất. |

Lưu ý: khi compare, các phiên bản Memory Profiler có thể biểu diễn diff ở mức **type count/size**, object instances hoặc nhóm allocator. Nếu tool không có kiểu diff mong muốn, tự lập bảng từ số liệu từng snapshot với **cùng bộ lọc và đơn vị**.

### 6.2. Quy trình đi từ số tổng tới một reference gây giữ

Giả sử **D10** còn nhiều `Texture2D` hơn **D1**:

1. Lọc theo **Texture2D** và xem số lượng/size tăng thuộc asset nào, không chỉ tổng textures.
2. Chọn một texture “đáng lẽ đã unload”; kiểm tra **References/Referenced By/Shortest Path to Root** hoặc tính năng tương đương.
3. Xác định owner: `Material`, `SpriteAtlas`, `RenderTexture` dependency, `ScriptableObject`, singleton, collection hay AssetBundle/Addressables handle.
4. Truy tới **Component/Scene/asset** hoặc managed collection đang giữ owner. Ghi path/instance ID (nếu có), không chỉ tên chung như `Material (Instance)`.
5. So với mốc B: texture còn sống ở D vì **có chủ ý** (cache menu) hay vì một reference lẽ ra đã được release?
6. Sửa đúng owner, chụp lại D1/D10 và đo trên Player build. Không dùng một lệnh unload cưỡng bức làm “fix” khi reference sai vẫn tồn tại.

**Không phải mọi native allocation đều có chuỗi managed reference hoàn chỉnh.** Driver memory, một số native subsystem hoặc buffer/allocator có thể không hiện đầy đủ owner trong snapshot. Khi không tìm được root, ghi rõ **phần đo chưa được Unity giải thích** và đối chiếu Profiler/OS tools thay vì suy đoán.

## 7. Managed Objects, Unity Objects và reference chain

### 7.1. Một Unity Object có thể có hai mặt

Trong C#, `UnityEngine.Object` có **wrapper managed** và phần đối tượng native do Unity quản lý. Khi dùng `Destroy`, Unity có thể giải phóng native side trong khi một **managed wrapper** vẫn còn được một List/event giữ.

```csharp
// Ví dụ minh họa nguy cơ quản lý ownership.
private static readonly List<GameObject> AllEnemies =
    new List<GameObject>();

// Nếu Add mỗi lần spawn mà không Remove khi despawn/Destroy,
// collection có thể giữ wrapper/reference của object cũ.
AllEnemies.Add(enemy);
```

Ở đây, danh sách static vẫn tồn tại qua nhiều Scene hoặc phiên gameplay theo lifetime của domain/session. Dù GameObject native đã bị Destroy, wrapper hoặc các object managed liên quan có thể còn reachable. **Giá trị hiển thị “null” của một UnityEngine.Object bị Destroy không đảm bảo mọi managed reference đã biến mất**.

### 7.2. Những roots dễ bị bỏ quên

| Root/owner | Ví dụ giữ reference | Cách sửa đúng |
| --- | --- | --- |
| Static field | `static List<Enemy>` hoặc dictionary không xóa key | Remove khi despawn/unload, thiết lập lifetime session. |
| Static event | Subscriber `MonoBehaviour` quên `-=` | Subscribe ở `OnEnable`, unsubscribe ở `OnDisable`/`OnDestroy` đúng hợp đồng. |
| Persistent singleton | HUD/AudioManager `DontDestroyOnLoad` giữ reference Scene cũ | Clear/bind lại khi Scene unload hoặc session kết thúc. |
| Object pool | Pool giữ các Prefab inactive để tái dùng | Có **giới hạn kích thước** và lý do cache; pool memory tồn tại có thể là thiết kế. |
| Coroutine/async closure | Task/coroutine giữ reference asset/Component khi chờ | Hủy tác vụ, token và release theo owner khi Scene đóng. |
| Addressables handle | Mất reference tới `AsyncOperationHandle` hoặc không gọi Release | Theo dõi acquire/release và số owner; không Release quá sớm. |
| AssetBundle | Bundle/data asset còn được giữ | `Unload` đúng thời điểm, phân biệt assets còn đang sử dụng. |
| RenderTexture/ComputeBuffer | Tài nguyên tạo runtime nhưng không được release/dispose | `Release`/`Dispose` và `Destroy` tùy loại; owner rõ. |
| Texture readable/copy | Texture2D có bản CPU copy hoặc clone runtime | Import/readability, asset lifecycle và Destroy clone đúng cách. |

### 7.3. Ví dụ tránh static event giữ listener

```csharp
using System;
using UnityEngine;

public static class InventorySignals
{
    public static event Action InventoryChanged;

    public static void RaiseChanged()
    {
        InventoryChanged?.Invoke();
    }
}

public sealed class InventoryCounterView : MonoBehaviour
{
    private void OnEnable()
    {
        InventorySignals.InventoryChanged += Refresh;
    }

    private void OnDisable()
    {
        InventorySignals.InventoryChanged -= Refresh;
    }

    private void Refresh()
    {
        // Cập nhật UI từ model hiện tại.
    }
}
```

Nếu thiếu `OnDisable`, một Publisher static có thể tiếp tục giữ delegate trỏ tới listener dù Scene đã unload. Khi chụp snapshot, hãy lọc `InventoryCounterView`/managed delegates và xem root; kiểm tra lại sau 10 vòng mở/đóng inventory. Nếu listener đăng ký khi `Awake` thay vì `OnEnable`, quy tắc unsubscribe phải tương ứng (ví dụ `OnDestroy`), không đổi tùy tiện.

## 8. Native/graphics memory: texture, mesh, RenderTexture và AudioClip

### 8.1. Texture2D

Texture có thể chiếm:

- **GPU texture data** với kích thước và định dạng phụ thuộc platform import settings.
- **CPU-readable copy** khi cấu hình `Read/Write Enabled` hoặc runtime cần truy cập pixel, tùy API/workflow.
- Mipmaps, streaming residency và phụ phí/allocator/driver.

Khi Memory Profiler thấy nhiều Texture2D tăng, hãy kiểm tra asset name, kích thước, format và nơi được tham chiếu. Đừng chỉ giảm `maxTextureSize` của toàn bộ project; texture quan trọng như UI và font atlas có thể bị giảm chất lượng quá mức.

### 8.2. RenderTexture và GPU buffers

Một `RenderTexture` tạo bằng `new RenderTexture(...)` và `Create()` giữ tài nguyên graphics theo cấu hình. Khi không còn dùng, owner cần **`Release()`** và **`Destroy()`** object đã tạo runtime theo vòng đời tương ứng; với các buffer như `ComputeBuffer`/`GraphicsBuffer` dùng `Release`/`Dispose` theo API.

**Không áp dụng `Destroy()` cho một RenderTexture asset dùng chung do project cung cấp** nếu code không sở hữu nó. Phân biệt **tài nguyên tạo runtime** với **asset được gán Inspector**.

Với RenderTexture có depth, MSAA hoặc HDR, chỉ tính `width × height × 4` có thể đánh giá thấp footprint lớn. Kiểm tra actual format, depth buffer, anti-aliasing, mipmaps, số camera và render passes.

### 8.3. Mesh, animation và audio

- Mesh có vertex/index buffers và đôi khi **CPU-accessible data**, có thể bị giữ khi `Read/Write` bật hoặc khi code cần truy cập mesh. Mesh runtime được clone bằng `meshFilter.mesh`/`Instantiate` có quyền sở hữu khác Mesh asset dùng chung.
- Animator/animation có state, clip data và buffer theo hệ runtime; khi Scene unload, các object hoạt động biến mất nhưng clip assets vẫn có thể được tham chiếu bởi AnimatorController/prefab cached.
- AudioClip dài có load type như `Decompress On Load`, `Compressed In Memory`, `Streaming`. Memory footprint không thể suy từ dung lượng WAV/MP3 trên disk; streaming có buffer riêng và I/O. Kiểm tra Audio Profiler bên cạnh Memory snapshots.

Nếu một subsystem có bộ nhớ không được snapshot thống kê đầy đủ, dùng OS process footprint/GPU tools để xác định xu hướng; đừng áp kết luận từ một danh sách Unity Objects lên toàn bộ process.

## 9. Script thực hành: tạo tải rồi giải phóng có chủ sở hữu

Để thực hành snapshot, tạo một Scene `MemorySnapshotLab` gồm:

```text
MemorySnapshotLab
├── MainCamera (một AudioListener nếu cần)
├── SnapshotController
│   └── MemorySnapshotScenario.cs
├── TestSpawnPoint
└── DebugUI
    ├── Allocate Test Load
    ├── Release Test Load
    ├── Report Unity Counters
    └── Optional unused-asset cleanup toggle
```

Dùng một Prefab Enemy đơn giản được giao vào `samplePrefab`. Script tạo một số instance GameObject và nhiều **RenderTexture runtime**; sau đó giải phóng chúng với thứ tự có thể quan sát bằng Memory Profiler.

### `MemorySnapshotScenario.cs`

```csharp
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Profiling;

public sealed class MemorySnapshotScenario : MonoBehaviour
{
    [SerializeField] private GameObject samplePrefab;
    [SerializeField, Range(1, 500)] private int prefabCount = 100;
    [SerializeField, Range(1, 64)] private int renderTargetCount = 12;
    [SerializeField, Min(64)] private int renderTargetSize = 512;
    [SerializeField] private bool unloadUnusedAfterRelease;

    private readonly List<GameObject> instances =
        new List<GameObject>();
    private readonly List<RenderTexture> renderTargets =
        new List<RenderTexture>();
    private bool releasing;

    public void AllocateTestLoad()
    {
        if (releasing || instances.Count != 0 ||
            renderTargets.Count != 0) return;

        if (samplePrefab == null)
        {
            Debug.LogWarning("Chưa gán samplePrefab.", this);
            return;
        }

        for (int i = 0; i < prefabCount; i++)
        {
            Vector3 pos = transform.position +
                new Vector3(i % 10, 0f, i / 10);
            instances.Add(Instantiate(
                samplePrefab, pos, Quaternion.identity));
        }

        for (int i = 0; i < renderTargetCount; i++)
        {
            var rt = new RenderTexture(
                renderTargetSize, renderTargetSize,
                0, RenderTextureFormat.ARGB32)
            {
                name = $"MemoryLab_RT_{i}"
            };

            if (!rt.Create())
            {
                Destroy(rt);
                continue;
            }

            renderTargets.Add(rt);
        }

        LogCounters("B: allocated");
    }

    public void ReleaseTestLoad()
    {
        if (!releasing)
            StartCoroutine(ReleaseRoutine());
    }

    private IEnumerator ReleaseRoutine()
    {
        releasing = true;

        foreach (GameObject go in instances)
            if (go != null) Destroy(go);
        instances.Clear();

        foreach (RenderTexture rt in renderTargets)
        {
            if (rt == null) continue;
            rt.Release();
            Destroy(rt);
        }
        renderTargets.Clear();

        // Destroy được hoàn tất theo vòng đời của frame.
        yield return null;
        LogCounters("C: instances released");

        if (unloadUnusedAfterRelease)
        {
            AsyncOperation operation =
                Resources.UnloadUnusedAssets();
            yield return operation;
        }

        yield return null;
        LogCounters("D: optional unload finished");
        releasing = false;
    }

    [ContextMenu("Report Unity Memory Counters")]
    public void ReportCounters()
    {
        LogCounters("Manual");
    }

    private void OnDestroy()
    {
        // Fallback dọn tài nguyên runtime khi Scene/controller bị hủy.
        foreach (GameObject go in instances)
            if (go != null) Destroy(go);
        instances.Clear();

        foreach (RenderTexture rt in renderTargets)
        {
            if (rt == null) continue;
            rt.Release();
            Destroy(rt);
        }
        renderTargets.Clear();
    }

    private static void LogCounters(string stage)
    {
        Debug.Log(
            $"[MEMORY] {stage}; " +
            $"UnityAllocated={MiB(Profiler.GetTotalAllocatedMemoryLong())}; " +
            $"UnityReserved={MiB(Profiler.GetTotalReservedMemoryLong())}; " +
            $"ManagedUsed={MiB(Profiler.GetMonoUsedSizeLong())}; " +
            $"ManagedHeap={MiB(Profiler.GetMonoHeapSizeLong())}");
    }

    private static string MiB(long bytes)
    {
        return $"{bytes / 1048576.0:F1} MiB";
    }
}
```

**Cách sử dụng:**

1. Gắn `MemorySnapshotScenario` lên `SnapshotController`; gán một Prefab thử nghiệm. Đảm bảo Prefab có thể Instantiate độc lập và không có script tự tạo tài nguyên không được dọn.
2. Giữ `renderTargetSize = 512` và `renderTargetCount = 12` lúc đầu. Một RenderTexture ARGB32 512 × 512 không có depth có dữ liệu màu cơ sở khoảng **1 MiB**; 12 ảnh khoảng **12 MiB**, chưa tính overhead. Đây là số dự toán, không phải Memory Profiler result.
3. Vào Player, đợi ổn định, gọi `ReportCounters()` và chụp snapshot **A**.
4. Nhấn **Allocate Test Load**, đợi ít nhất vài frame, chụp **B**.
5. Nhấn **Release Test Load** khi `unloadUnusedAfterRelease = false`, chờ log C/D, chụp **C**.
6. Tạo lại load, bật `unloadUnusedAfterRelease = true` cho vòng riêng; release và chờ coroutine hoàn tất, chụp **D**.
7. Lặp các vòng tương tự và chụp sau vòng 5/10/20. Không gọi Allocate lần nữa khi release đang chạy.

**Các giới hạn cần ghi:**

- Prefab được tham chiếu qua field `samplePrefab` của Component đang sống. Vì reference này còn tồn tại, chính **Prefab asset và các dependency của nó** có thể vẫn được giữ sau cleanup. Đó là hành vi hợp lệ; đừng yêu cầu snapshot D “không còn asset Prefab nào”.
- Đường `OnDestroy` chỉ là fallback; với coroutine bị dừng khi controller bị destroy, đừng dựa vào thông báo D để chứng minh cleanup đã kết thúc. Snapshot sau Scene unload cần đợi Unity hoàn tất unload theo test harness riêng.
- Code không gọi `GC.Collect()` vì muốn thấy hành vi runtime tự nhiên. Có thể tạo **một phép thử riêng** buộc GC để phân biệt managed garbage, nhưng phải ghi rõ can thiệp và không đưa forced GC vào gameplay mỗi frame.
- `Profiler.GetTotalAllocatedMemoryLong` và các counter chỉ phản ánh **phạm vi Unity theo API**, không phải mọi native/OS/graphics allocation. Một số backend/platform có khác biệt hoặc số liệu không đầy đủ. Chúng không thay snapshot/reference graph.
- `RenderTexture.Create()` tạo tài nguyên phục vụ phép thử nhưng bộ nhớ graphics có thể chịu ảnh hưởng của driver và điều kiện render; so GPU/process footprint khi cần.
- Không kéo `renderTargetCount`/size quá lớn trên điện thoại ít RAM rồi cố capture snapshot lúc sát ngưỡng OOM; tăng tải theo bậc có giám sát.

## 10. Từ snapshot đến nguyên nhân: một quy trình chẩn đoán

Giả sử sau 10 vòng, báo cáo cho thấy **RenderTexture tăng 12 object mỗi vòng** dù Scene đã trở lại trạng thái menu. Quy trình:

1. Chọn snapshot **D1** và **D10**, lọc `RenderTexture` theo tên/prefix và so count/native size.
2. Tìm các object `MemoryLab_RT_...` tồn tại trong snapshot cuối, xác định chúng đang được giữ bởi **Camera.targetTexture**, `RawImage.texture`, singleton, RenderTexture pool hay object runtime nào.
3. Nếu Reference view có đường tới một static List hoặc persistent manager, kiểm tra nơi thêm và nơi remove.
4. Nếu không còn owner rõ, xem object có đang ở native allocation/group cache hoặc driver resource mà snapshot không có reference đầy đủ không.
5. Sửa **owner** đang giữ RT, đảm bảo `Release/Destroy` đúng lúc; nếu pool giữ RT theo chủ đích, ghi **mức cache tối đa** trong tiêu chí chấp nhận.
6. Lặp D1/D10 và xác nhận **count ổn định**. Chỉ khi đó mới báo đã khắc phục, kèm OS process memory để tránh tăng trưởng ngoài Unity-tracked.

Với **Managed Objects** như `InventoryCounterView`, static event hoặc closure, đọc path về GC root; với **Texture2D** được Addressables load, kiểm tra handle và asset dependencies; với **Mesh** runtime, kiểm tra clone mesh/`MeshFilter.mesh` và owner dọn.

### Bảng triệu chứng → phép kiểm tra

| Triệu chứng | Giả thuyết ưu tiên | Dữ liệu cần tìm |
| --- | --- | --- |
| Unity Objects/Component count tăng sau mỗi load | GameObject chưa Destroy hoặc pool không giới hạn | Object instances, Scene ownership, inactive objects. |
| Managed heap used tăng đều | List/dictionary/static event/closure/coroutine giữ data | Managed Objects, GC roots, delegate targets. |
| Reserved heap tăng nhưng managed live ổn định | Heap capacity/fragmentation/cache | Used vs reserved qua nhiều vòng và mức OS. |
| Texture2D tăng sau Scene unload | Asset handle hoặc Material/ScriptableObject vẫn tham chiếu | Texture instances, referenced by, Addressables ownership. |
| RenderTexture/native graphics tăng | RT không Release/Destroy hoặc camera giữ target | RenderTexture list, camera/RawImage refs, GPU tools. |
| Nhiều Material (Instance) xuất hiện | `renderer.material` tạo bản runtime | Material instances, shader, script ownership. |
| AudioClip/native size tăng | Clip load type, stream/cache hoặc handle giữ | AudioClip và owner/source, Audio Profiler. |
| Unity tracked ổn nhưng OS footprint tăng | Graphics driver, memory mapped, native plugins, cache khác | OS PSS/RSS/footprint, GPU tool, plugin diagnostics. |
| Chỉ tăng ở lần đầu vào Scene rồi ổn định | Warm-up/shader/font/allocator/pool | Snapshot sau vòng 1 so với vòng 5/10/20. |
| Crash/OOM lúc chụp snapshot | Peak RAM capture quá cao | OS memory pressure, snapshot overhead; giảm scope hoặc dùng thiết bị nhiều RAM. |

## 11. Những lỗi quản lý tài nguyên hay gặp khi tải Scene

### 11.1. Unload Scene không tự gỡ mọi reference ngoài Scene

`SceneManager.UnloadSceneAsync` giải phóng các GameObject thuộc Scene theo vòng đời Unity, nhưng **không bảo đảm mọi asset được dùng trong Scene lập tức biến mất khỏi RAM**. Singleton persistent hoặc asset reference từ Scene khác có thể giữ chúng. Nếu tải additive, Scene A và B có thể cùng tham chiếu một Material/Texture; unload A không được dọn asset mà B vẫn cần.

Khi so snapshot sau unload, kiểm tra **Scene ownership, DontDestroyOnLoad objects, ScriptableObject và asset handle**. Nếu UI persistent giữ icon của level cũ, cần xóa binding đúng lúc.

### 11.2. Addressables và quyền sở hữu handle

Với Addressables (chỉ khi project cài package này), những cặp thao tác cần phân biệt:

- `Addressables.LoadAssetAsync<T>` → giữ handle đúng vòng đời → `Addressables.Release(handle)` khi không còn owner cần asset.
- `Addressables.InstantiateAsync` → `Addressables.ReleaseInstance` cho instance được hệ Addressables theo dõi, theo điều kiện overload/track handle tương ứng.
- Nếu load asset rồi **`Object.Instantiate` thủ công**, phải `Destroy` các instance trước và đảm bảo tài nguyên không còn được instance dùng trước khi release handle gốc. Không coi `Release(handle)` là lệnh Destroy mọi GameObject clone.
- Handle có **reference-count/dependency semantics**: release quá sớm có thể làm nội dung đang dùng gặp sự cố; quên release có thể giữ bundle/asset quá lâu.

**Không dùng riêng `Resources.UnloadUnusedAssets` thay cho `Addressables.Release`.** Hệ Addressables quản lý quyền sở hữu qua các handle; muốn chẩn đoán, đối chiếu snapshot với số handle/instance còn owner và công cụ theo dõi Addressables nếu package cung cấp.

### 11.3. AssetBundle/Resources

`Resources.Load` lấy asset từ Resources; object reference giữ asset sống, còn việc dọn asset không dùng phụ thuộc Unity lifetime và các API unload đúng trường hợp. `AssetBundle.Unload(false)` và `Unload(true)` có ý nghĩa khác nhau đối với nội dung đã load: chọn sai có thể làm mất tài nguyên đang được sử dụng. Không viết một wrapper chung “UnloadEverything()” áp vào mọi tài nguyên mà không xét cách load và dependency.

### 11.4. Object pooling và cache

Pool giữ GameObject inactive để tránh Instantiate/Destroy khi gameplay lặp. Snapshot có thể cho thấy 200 viên đạn inactive sau khi trận chiến kết thúc. Nếu thiết kế pool tối đa 200 và số lượng **không tăng sau các vòng**, đây có thể là cache hợp lệ.

Ngược lại, một pool **không giới hạn** nhận thêm 50 viên mỗi lần vào Scene và không thu gọn có thể gây memory growth. Quyết định đúng là chọn **max pool size**, preload budget và cách clear khi thay session. Không tuyên bố mọi object inactive là leak.

## 12. Phân biệt retained, leaked, garbage và fragmented

| Khái niệm | Đặc trưng | Cần làm gì? |
| --- | --- | --- |
| **Retained có chủ đích** | Có reference sống, phục vụ cache/pool hoặc gameplay | Đặt trần bộ nhớ và kiểm tra lợi ích thời gian tải. |
| **Retained ngoài ý muốn** | Reference giữ object sau khi owner đáng lẽ đã dọn | Truy GC root/owner; unsubscribe, clear collection, release handles. |
| **Managed garbage chưa collect** | Không còn reference nhưng heap used/reserved chưa giảm ngay | Quan sát sau GC tự nhiên hoặc nhánh test forced GC, không tự gán leak. |
| **Reserved allocator capacity** | Runtime giữ vùng memory để tái sử dụng | So used vs reserved/OS, xem có plateau hay tăng vô hạn. |
| **Native/graphics leak** | Buffer/Texture/RenderTexture không release, allocation tăng qua vòng | Kiểm tra native object/resource lifetime và GPU tooling. |
| **Fragmentation** | Free blocks phân mảnh, khó đáp ứng allocation lớn dù tổng free còn | Theo dõi allocator/peak, giảm churn và kích thước cấp phát đa dạng khi có chứng cứ. |

**Quan sát được một đường tham chiếu không luôn đồng nghĩa leak.** Một `GameManager` persistent giữ `AudioMixer` suốt game là hợp lệ; `GameManager` giữ mọi Texture của các level cũ dù không có cơ chế cache mới là cần giải thích.

### Nguyên tắc đặt tiêu chí leak

Không dùng một điều kiện thô kiểu “D phải bằng A từng byte”. Thay vào đó:

1. Xác định những object phải **không còn sống** sau release (ví dụ các RenderTexture `MemoryLab_RT_*` và Enemy instance tạm).
2. Xác định những object **được phép giữ** (Prefab asset reference, bootstrap, pool tối đa N).
3. Đặt **baseline ổn định sau warm-up** và so nhiều lần cùng trạng thái.
4. Nếu một loại object tăng gần tuyến tính theo số vòng, truy ownership; chưa có root thì báo **nghi ngờ**, không tuyên bố leak đã xác minh.
5. Đối chiếu OS footprint trên thiết bị thấp RAM; memory growth dù không tìm được Unity Object vẫn có thể gây OOM thật.

## 13. Ví dụ bảng số liệu giả định và cách tính diff

Giả sử nhóm thử một Scene có Prefab, texture và RT trên cùng một Player Android. Sau mỗi mốc, nhóm ghi các số liệu **minh họa** dưới đây; đây **không phải benchmark thực**:

| Mốc | Unity tracked allocated | Managed live theo snapshot | Textures/RT trong báo cáo phân loại | OS process footprint |
| --- | ---: | ---: | ---: | ---: |
| **A — menu baseline** | 310 MiB | 30 MiB | 130 MiB | 510 MiB |
| **B — gameplay loaded** | 434 MiB | 37 MiB | 202 MiB | 658 MiB |
| **C — instances destroyed** | 370 MiB | 32 MiB | 142 MiB | 626 MiB |
| **D — optional cleanup finished** | 329 MiB | 31 MiB | 132 MiB | 590 MiB |
| **D10 — sau 10 vòng** | 334 MiB | 31 MiB | 133 MiB | 596 MiB |

**Cách đọc:**

- B so với A: `434 − 310 = 124 MiB` tăng ở **Unity tracked allocated** khi nội dung đang dùng; đây là **chi phí load**, không phải bằng chứng leak.
- D so với A: `329 − 310 = 19 MiB` vẫn cao hơn baseline; cần xem object còn được giữ hợp lệ, allocator/cache và khác biệt trạng thái đo.
- D10 so D: `334 − 329 = 5 MiB` sau 10 vòng có thể là cache warm-up hoặc leak nhỏ; **chưa thể kết luận** chỉ từ hai mốc. Chụp D15/D20, phân loại object mới và tìm reference.
- OS footprint ở D10 vẫn `596 MiB`, cao hơn A `86 MiB`. Vì cơ chế quản lý heap/driver/OS khác thống kê Unity, **không coi 86 MiB là 86 MiB tài nguyên Unity còn leak**.
- “Managed live”, “Textures/RT” và “Unity tracked allocated” trong bảng có thể bao hàm/chéo phạm vi nhau. **Không lấy 334 + 31 + 133** để tính tổng.

Đặt ngân sách RAM theo **thiết bị và OS**. Nếu một thiết bị chỉ có ngưỡng ứng dụng thực tế thấp, peak `658 MiB` ở B có thể nguy hiểm dù D về mức ổn. Cần ghi riêng **peak khi load**, **steady-state gameplay** và **memory after unload**; snapshot không thể thay các biểu đồ peak theo thời gian.

## 14. Ma trận kiểm thử Memory Profiler

| Mã | Tình huống | Dấu hiệu đạt |
| --- | --- | --- |
| M01 | Mở menu lần đầu, chụp A sau warm-up | Snapshot có build/device/config rõ ràng. |
| M02 | Tải 100 Prefab và 12 RT | B tăng theo nội dung dự kiến, không crash. |
| M03 | Destroy Prefab rồi đợi frame kết thúc | Số instance giảm; không nhầm managed wrapper với native object. |
| M04 | Release/Destroy RT theo owner | `MemoryLab_RT_*` không còn native resource ngoài dự kiến. |
| M05 | So C trước và D sau `UnloadUnusedAssets` | Biết asset nào được dọn, thời gian unload và asset nào còn reference. |
| M06 | Lặp load/unload 20 vòng | Retained object count hội tụ hoặc tăng có nguyên nhân rõ. |
| M07 | Scene additive dùng chung Texture với Scene khác | Unload một Scene không làm mất asset đang được Scene kia dùng. |
| M08 | Persistent singleton giữ reference Scene cũ | Snapshot nhận diện đường reference và sau sửa reference được xóa. |
| M09 | Static event listener quên unsubscribe trong bản test lỗi | Managed roots giải thích listener sống, bản sửa không giữ listener. |
| M10 | Addressables load/release handle đúng | Asset/bundle giảm khi không còn owner và không mất asset dùng chung. |
| M11 | Object pool với giới hạn 200 instance | Memory plateau, pool count không tăng vô hạn sau nhiều vòng. |
| M12 | Texture Read/Write bật/tắt theo build variant | So RAM/quality cùng import settings, không kết luận từ disk size. |
| M13 | Camera dùng RenderTexture HDR/MSAA | Ước lượng buffer khác RGBA8; snapshot/GPU tool xác nhận. |
| M14 | AudioClip Streaming và Decompress On Load | Nhận biết memory/buffer/I-O riêng, không suy từ file size. |
| M15 | Editor vs Player cùng Scene | Biết vì sao số bộ nhớ khác, chỉ Player làm tiêu chí phát hành. |
| M16 | Snapshot trên mobile sát memory limit | Có chính sách tránh capture OOM, dùng OS memory trace bổ sung. |
| M17 | Unity allocated giảm nhưng OS footprint không giảm | Phân biệt allocator reserved/driver memory với retained objects. |
| M18 | Build release sau sửa leak | Peak/process footprint, frame pacing và gameplay vẫn đạt. |

Mỗi ca cần ghi **snapshot label, build ID, Unity/package version, thiết bị, cảnh, số instance, số lần load/unload, chính sách GC, asset handle state, source counters và kết quả PASS/FAIL/N/A**. Nếu chưa thể truy root vì thiếu thông tin native/platform, ghi **chưa đủ bằng chứng** thay vì báo PASS.

## 15. Quy trình chẩn đoán khi memory tăng giữa lúc load level

Một nhóm gặp lỗi: cứ đi qua cửa sang Scene khác thì memory tăng 40–70 MiB, sau vài lần ứng dụng Android bị hệ điều hành đóng.

### Các bước xử lý có thứ tự

1. **Xác minh hiện tượng:** theo dõi process footprint/OS memory pressure trong Player build **không capture**, tái tạo cảnh crash theo cùng đường di chuyển.
2. **Đóng băng điều kiện:** build, texture settings, số NPC, pipeline, độ phân giải, thứ tự Scene và trạng thái cache.
3. **Chụp A/B/C/D:** nếu thiết bị dễ OOM khi snapshot, dùng thiết bị nhiều RAM hơn nhưng cùng kiến trúc để truy reference, rồi xác minh nguyên nhân trên thiết bị đích bằng trace nhẹ.
4. **Lọc diff theo type:** texture, mesh, RenderTexture, Material instance, AudioClip, GameObject và managed collections.
5. **Lần tới root:** vì sao object vẫn được giữ? static event, Scene persistent UI, Addressables handle, AudioSource/Camera, pool hoặc clone runtime?
6. **Sửa quyền sở hữu**, không chỉ thêm `UnloadUnusedAssets` vào mọi lần qua cửa. Nếu root là persistent UI giữ icon level cũ, hủy binding đúng thời điểm.
7. **Chụp lại và chạy nhiều vòng:** số object không còn tăng theo vòng, OS footprint/peak nằm trong ngân sách, gameplay không mất texture/âm thanh.
8. **Kiểm tra tải và hiệu năng:** việc release quá mạnh có thể làm Scene kế tiếp load chậm, GC hitch hoặc re-download/re-decode asset; tối ưu memory phải đi cùng ngân sách loading.

### Những kết luận không hợp lệ

- “Memory trong Task Manager còn cao nên chắc chắn leak.” — Chưa đủ; phải phân biệt reserved, cache, driver và live objects.
- “Không có Managed Objects tăng nên không thể leak.” — Sai; native/graphics/plugin allocations có thể tăng.
- “Snapshot B gấp đôi A, cần giảm một nửa texture.” — B đang ở Scene gameplay nhiều nội dung hơn A; cần so với thiết kế và budget.
- “GC.Collect làm số used giảm, vậy đã sửa leak.” — Không; GC chỉ dọn garbage mà reference đã không còn, không chứng minh ownership của mọi asset.
- “`Resources.UnloadUnusedAssets` giải phóng mọi thứ.” — Không; asset có reference sống hoặc được quản lý bởi cơ chế khác có thể vẫn được giữ.

## 16. Bài tập: điều tra 16 RenderTexture sau 12 lần đổi Scene

**Bối cảnh:** một game Unity 3D có menu, Camera gameplay, Camera minimap và bảng UI hiển thị feed từ RenderTexture. Để hiển thị hiệu ứng đặc biệt, mỗi lần vào Arena code tạo **16 RenderTexture 1024 × 1024 ARGB32 không depth/MSAA/mipmap**. Khi ra Arena, Scene gameplay unload nhưng một `HUDManager` persistent có thể còn giữ các reference của minimap hoặc feed. Build Android mục tiêu bị giới hạn RAM, nên nhóm muốn kiểm tra leak.

Hai lần đo chính:

| Mốc | Số RenderTexture runtime đang sống trong snapshot | Unity tracked allocated | OS footprint |
| --- | ---: | ---: | ---: |
| **A — menu trước khi vào Arena** | 2 | 280 MiB | 460 MiB |
| **B — trong Arena** | 18 | 370 MiB | 580 MiB |
| **C — ra menu sau lần thứ nhất** | 6 | 310 MiB | 520 MiB |
| **D12 — ra menu sau 12 vòng** | 50 | 480 MiB | 720 MiB |

Số liệu ở bảng là **giả định để học phân tích**, không phải kết quả đo Unity. Giả định 2 RT baseline của menu vẫn cần sống, và mỗi lần Arena đáng lẽ chỉ tạm thêm 16 RT rồi phải dọn trước khi trở lại menu.

### Yêu cầu

1. Tính **dữ liệu màu cơ sở** của một RT và 16 RT ở kích thước/format trên. Nêu vì sao GPU footprint thực có thể lớn hơn phép tính.
2. So **C − A** và **D12 − A** về số RenderTexture sống. Những mức tăng đó có đủ để điều tra leak không? Cần tìm bằng chứng gì về owner?
3. Vì sao không thể lấy chênh lệch OS footprint `720 − 460` để tuyên bố đúng bằng số MB RenderTexture bị leak?
4. Tại mốc D12, mô tả cách dùng Memory Profiler lọc `RenderTexture`, chọn instance còn sống và truy đường `Referenced By` tới HUDManager/Camera/RawImage hoặc static registry.
5. Đề xuất **hợp đồng ownership** cho RT tạo runtime, nêu khi nào gọi `Release()`, `Destroy()`, hủy binding trên camera/UI.
6. Thiết kế chuỗi A/B/C/D1/D5/D12/D20 cùng trạng thái menu, thêm test có/không dùng `Resources.UnloadUnusedAssets` ở nhánh riêng.
7. Nếu bộ nhớ sau sửa **Unity tracked giảm về gần A nhưng OS vẫn giữ 520 MiB**, cần kiểm tra gì trước khi kết luận fix thất bại?
8. Nêu ít nhất sáu ca regression có: Camera đổi, Scene additive, pooling, static event, texture asset dùng chung, và Player build khi sát giới hạn RAM.

### Tự đối chiếu

- Một RT `1024 × 1024 × 4 byte = 4 MiB` dữ liệu màu cơ sở; **16 RT ≈ 64 MiB**. Có thể thêm alignment/driver/attachments/double buffering hoặc resource phụ theo thực tế.
- C so A: `6 − 2 = 4` RT dư. D12 so A: `50 − 2 = 48` RT dư. Xu hướng tăng rất đáng nghi, nhưng phải truy reference/owner và xác định có pool/cache được phép giữ không.
- OS footprint tăng `720 − 460 = 260 MiB`, **không đồng nghĩa 260 MiB đều do RT**, vì các allocator/driver/asset khác cũng thay đổi.
- Nếu owner là HUDManager, cần gỡ `RawImage.texture`/`Camera.targetTexture`/danh sách manager đúng lúc rồi Release/Destroy RT do hệ tạo; không Destroy RT asset chung ngoài phạm vi.
- Sau sửa, không chỉ kiểm tra một lần `C≈A`; chạy nhiều chu kỳ và kiểm tra **object count không tăng**, footprint peak trong budget, hình minimap/feed và âm thanh/gameplay vẫn đúng.

## 17. Checklist trước khi đóng một lỗi bộ nhớ

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Có baseline và các mốc load/release tương ứng không? | A/B/C/D cùng build, thiết bị, quality và state logic. |
| Đã phân biệt managed/native/graphics/OS memory chưa? | Không cộng trùng category, không coi reserved là leak. |
| Có tìm type và reference owner của phần còn giữ không? | Không kết luận chỉ từ tổng MB. |
| Đã kiểm tra Scene unload, pool và static references chưa? | Owner và lifecycle được giải thích cụ thể. |
| Addressables/bundle/RT có release theo hợp đồng không? | Không release thiếu hoặc sớm gây mất asset đang dùng. |
| Snapshot có gây overhead/OOM không? | Biết chi phí capture và có OS trace trong Player không capture. |
| Có đo lại nhiều vòng sau sửa không? | Count/size hội tụ; không tăng đều theo số lần load. |
| Có kiểm tra memory peak và tải cảnh không? | Không đánh đổi leak fix lấy hitch hoặc asset missing. |
| Có bằng chứng trên thiết bị đích không? | Build ID, Unity/package, snapshot, log, VCS change, OS footprint. |

**Ghi nhớ:** Memory Profiler không chỉ dùng để hỏi “game đang chiếm bao nhiêu MB”, mà còn để trả lời **“những object nào còn sống, ai đang giữ chúng và chúng có nên còn sống ở mốc này không?”**. Hãy chụp snapshot ở các mốc tương đương, so sự thay đổi theo vòng đời, truy reference owner và đối chiếu với bộ nhớ tiến trình của thiết bị. Chỉ kết luận đã khắc phục khi tài nguyên thực sự được quản lý đúng, mức tăng không tiếp diễn và game vẫn tải, render, phát âm thanh và hoạt động ổn định.
