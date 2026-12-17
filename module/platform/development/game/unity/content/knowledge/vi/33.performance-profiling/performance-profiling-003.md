# Sử dụng Profiler để phân tích các module runtime

Một trò chơi Unity bị giật khi có nhiều kẻ địch, nóng máy sau vài phút hoặc mất tiếng khi hàng chục hiệu ứng cùng phát. Nhìn vào `Update()` và đoán nguyên nhân thường dẫn tới tối ưu sai chỗ: giảm số polygon khi thực ra CPU đang tạo quá nhiều object, hoặc viết lại AI khi GPU đang chờ xử lý hiệu ứng hậu kỳ. **Unity Profiler** cung cấp các nhóm số liệu (*modules*) cho CPU, GPU, rendering, bộ nhớ, vật lý, âm thanh và UI để trả lời: **frame chậm ở đâu, trong điều kiện nào và phần nào cần sửa trước?**

Bài thuộc chương **Đo hiệu năng** của module GAME_UNITY: phát triển game bằng Unity với scene, GameObject/prefab, C#/`MonoBehaviour`, physics, hình ảnh, audio và đo trên thiết bị đích. Trọng tâm là quy trình dùng **Profiler để phân tích các module runtime**, đọc bằng chứng trước khi tối ưu và kiểm tra lại hiệu quả sau thay đổi. Tên module, counter và tính năng lấy mẫu có thể khác giữa phiên bản Unity, render pipeline và nền tảng Player; luôn đối chiếu giao diện đang sử dụng.

## 1. Hiểu mục tiêu: frame time trước, FPS sau

**FPS** mô tả số khung hình hiển thị trong một giây; **frame time** là thời gian để tạo và đưa một frame tới hệ thống hiển thị. Với mục tiêu cố định:

```text
60 FPS: 1000 / 60 ≈ 16,67 ms/frame
30 FPS: 1000 / 30 ≈ 33,33 ms/frame
120 FPS: 1000 / 120 ≈ 8,33 ms/frame
```

Đây là **ngân sách tổng cho frame**, không phải mức CPU hoặc GPU nào cũng được phép dùng hết độc lập. CPU và GPU có thể làm việc chồng lấp theo pipeline, còn đồng bộ, đợi VSync, driver và giới hạn thiết bị ảnh hưởng tới thời gian trình bày frame. Vì vậy, không được cộng máy móc thời gian CPU với GPU rồi gọi tổng đó là frame time.

Ví dụ ở mục tiêu 60 FPS:

- Một frame mất **23 ms** ⇒ tương đương khoảng **43,5 FPS** nếu tình trạng ổn định và không có yếu tố giới hạn khác.
- Một frame mất **11 ms** trong khi game khóa ở 60 FPS ⇒ game vẫn có thể trình bày ở 60 FPS, phần thời gian còn lại là đợi.
- Trung bình 16 ms nhưng thỉnh thoảng 60 ms ⇒ cảm giác giật rõ, dù FPS trung bình trông tương đối tốt.

Khi phân tích, ghi tối thiểu **trung vị (median hoặc p50)**, **p95/p99 frame time** và các spike đáng kể, chứ không chỉ ảnh chụp một FPS tức thời. Các phân vị này đo **phân bố độ trễ**: p95 là mức thời gian mà khoảng 95% số frame không vượt quá trong tập mẫu đang xét.

### 1.1. Thí nghiệm hiệu năng phải có điều kiện cố định

Trước khi mở Profiler, xác định:

1. **Thiết bị đích:** PC cấu hình nào, điện thoại Android/iOS nào, backend Mono/IL2CPP, độ phân giải và tần số màn hình.
2. **Build:** Editor Play Mode, Development Build hoặc build phát hành; các cấu hình này có overhead khác nhau.
3. **Kịch bản:** scene nào, số NPC, camera nhìn đâu, có combat/UI/audio/particle hay không.
4. **Chế độ đồ họa:** render pipeline, quality level, VSync, target frame rate, render scale và dynamic resolution.
5. **Thời gian chạy:** giai đoạn vừa load, sau warm-up hay sau chơi lâu; điện thoại có thể nóng lên và giảm xung.
6. **Phép đo trước–sau:** cùng thiết bị, cùng kịch bản và cùng cấu hình; thay **một nhóm yếu tố** mỗi lần để biết cải thiện đến từ đâu.

Nếu đem kết quả Editor Play Mode so trực tiếp với Android Release Build, khó kết luận do mã hay do môi trường. **Đo trên thiết bị đích** là bằng chứng chính khi quyết định tối ưu phát hành.

## 2. Mở Profiler, kết nối Player và ghi mẫu

### 2.1. Quy trình trong Unity Editor

1. Mở **Window → Analysis → Profiler** (tên menu có thể thay đổi theo phiên bản).
2. Chọn **Active Profiler**: Editor hoặc một Player đang chạy trên thiết bị. Chọn Editor để tìm lỗi nhanh; chọn Player khi cần dữ liệu đại diện.
3. Với Player, tạo **Development Build** và bật tùy chọn kết nối profiler phù hợp, ví dụ **Autoconnect Profiler** nếu phiên bản/nền tảng hỗ trợ; khởi chạy build rồi xác nhận kết nối.
4. Bật **Record** để thu các frame cần phân tích; chọn những module cần quan sát thay vì bật tất cả bằng thói quen.
5. Tạo kịch bản có thể tái hiện: chẳng hạn vào scene `Forest`, chờ 5 giây để ổn định, sau đó cho 60 enemy cùng đuổi người chơi trong 20 giây.
6. Dừng ghi khi đủ mẫu; chọn **frame chậm** và xem chi tiết theo module tương ứng.
7. Ghi cấu hình, số liệu và nguyên nhân nghi ngờ; thử sửa rồi **đo lại cùng kịch bản**.

**Development Build có overhead**, và việc kết nối Profiler/truyền dữ liệu cũng có thể thay đổi frame time. Dùng Development Build để xác định hotspot; khi chốt hiệu năng, kiểm tra thêm **build cấu hình phát hành** bằng các chỉ số và công cụ đo phù hợp mà nền tảng cho phép. Không coi số liệu profile bằng con số FPS tuyệt đối của Release Build.

### 2.2. Những công tắc cần dùng đúng lúc

| Tùy chọn/cách xem | Lợi ích | Chi phí hoặc giới hạn |
| --- | --- | --- |
| **CPU Usage – Timeline** | Thấy main thread, render thread, jobs, waits và vị trí marker trong frame | Phải đọc đúng thread và quan hệ chờ |
| **CPU Usage – Hierarchy** | Xếp mẫu CPU theo thời gian, tìm nhóm hàm tốn kém | Gộp call stack có thể che trình tự hoặc ngữ cảnh |
| **Deep Profile** | Gắn mẫu chi tiết vào nhiều lời gọi C# | Overhead lớn, làm thay đổi timing/GC; chỉ dùng trong vùng điều tra hẹp |
| **Call Stacks cho allocation** | Tìm nguồn tạo GC Alloc khi bản Unity hỗ trợ | Tốn overhead, không phải cấu hình benchmark thường trực |
| **GPU Usage** | Phân rã thời gian GPU khi backend/thiết bị hỗ trợ | Không phải thiết bị, graphics API hoặc pipeline nào cũng trả dữ liệu giống nhau |
| **ProfilerMarker tự đặt** | Khoanh vùng một thuật toán gameplay cụ thể | Marker cho biết thời gian tại vùng code, không tự chứng minh root cause |
| **Profile Analyzer** (gói/công cụ tương ứng) | So sánh tập frame, median và phân bố các marker | Cần cùng điều kiện đo, và có thể phải cài package phù hợp |

Nếu bản Unity không có module/counter mong muốn, không tự đoán giá trị bằng 0. Hãy ghi **“không có dữ liệu”** và dùng công cụ tương thích khác trên nền tảng đích.

## 3. Đọc bản đồ các module runtime

Trong Profiler, **module** là nhóm biểu đồ và counters phục vụ một khía cạnh của ứng dụng. Chọn module theo giả thuyết chẩn đoán, không coi mỗi biểu đồ là một lỗi cần tối ưu.

| Module | Quan sát chính | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **CPU Usage** | Main thread, render thread, PlayerLoop, script, jobs, GC và thời gian chờ | CPU làm việc thực ở đâu? Spike thuộc callback nào? |
| **GPU Usage** (nếu có) | Thời gian render GPU theo pass/stage có hỗ trợ | Có đang bị giới hạn bởi shading, post-process, shadow hay fill rate? |
| **Rendering** | Số batches/draw calls, SetPass, triangles/vertices và các số liệu render hỗ trợ | Có quá nhiều material switch, mesh hoặc object được gửi đi vẽ? |
| **Memory** | Managed/Native/graphics-related memory, reserved/used counters tùy Unity | Bộ nhớ tăng theo scene hay tích tụ sau nhiều lần load? |
| **Physics / Physics 2D** | Thời gian mô phỏng, bodies/colliders, contacts hoặc queries tùy module | Vật lý 2D/3D, contact hay truy vấn đang chiếm frame? |
| **Audio** | Voices, nguồn phát, load/decode, audio system counters tùy phiên bản | Có quá nhiều âm chồng, tiếng bị mất hay audio CPU tăng? |
| **UI / UI Toolkit** (nếu có) | Canvas/layout/batching, style/layout/render updates và event tùy hệ UI | UI có rebuild thường xuyên hoặc tạo quá nhiều element không? |
| **Animation, Video, VFX, Networking hoặc module bổ sung** | Số liệu chuyên hệ thống khi Unity/package hỗ trợ | Nút thắt có nằm trong hệ thống chuyên biệt không? |

**Quan hệ giữa module:** một lần `Instantiate` 50 prefab có thể tạo spike **CPU**, đồng thời làm số object trong **Rendering**, dữ liệu trong **Memory**, và số collider trong **Physics 2D** tăng. Các module cho những góc nhìn khác nhau về **cùng một nguyên nhân**, không phải bốn lỗi độc lập.

Ví dụ một Canvas hiển thị 300 health bar có thể vừa tăng thời gian layout/UI trên CPU vừa tăng batches và GPU overdraw. Nếu chỉ nhìn số draw calls mà không xem CPU/UI và nội dung hiển thị, ta có thể sửa sai lớp.

## 4. CPU Usage: tìm tác vụ nặng, GC và thời gian chờ

### 4.1. Đọc Timeline trước khi kết luận

Chọn một frame chậm trong **CPU Usage → Timeline** và lần lượt xem:

- **Main Thread**: các nhóm `PlayerLoop`, `Update`, `FixedUpdate`, `LateUpdate`, animation callbacks, UI processing, C# scripts.
- **Render Thread** và threads/jobs khác: phần việc render submission và worker; thời gian job không nhất thiết là thời gian chặn main thread.
- **Waits**: các vùng như `WaitForTargetFPS`, `Gfx.WaitForPresentOnGfxThread` hoặc marker tương đương theo phiên bản. Đây là **thời gian chờ**, không nên coi toàn bộ là CPU tính toán nặng.
- **GC.Collect/GC Alloc**: lượng managed memory được cấp phát và các lần thu gom làm gián đoạn frame.

Trong **Hierarchy**, xem **Total Time** (gồm các hàm con) và **Self Time** (không gồm phần con) rồi mở call stack đến hàm ứng dụng. Đừng chỉ sắp xếp theo số lần gọi: một hàm được gọi 1.000 lần nhưng tổng 0,2 ms có thể ít quan trọng hơn một thao tác mất 8 ms.

**Ví dụ:** frame 24 ms, `PlayerLoop` chứa `Gameplay.TargetScan` 9 ms và `GC.Collect` 3 ms. Nếu main thread làm việc thực chiếm phần lớn frame còn GPU khoảng 10 ms, giả thuyết hợp lý là **CPU-side bottleneck**. Nhưng nếu 10 ms trong marker CPU là thời gian đợi GPU hoặc VSync, không thể kết luận như thế; phải xem chi tiết Timeline và GPU trước.

### 4.2. Các dạng hotspot phổ biến

| Marker/dấu hiệu | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `ScriptRunBehaviourUpdate` và marker gameplay lớn | Nhiều `Update`, thuật toán `O(n²)`, `Find*` lặp | Khoanh vùng bằng marker tự đặt, xem tần suất gọi |
| `GC.Alloc` tăng mỗi frame | String formatting/log, tạo collection/LINQ/closure, boxing | Bật thông tin allocation phù hợp, đo vùng code |
| `GC.Collect` spike | Nhiều rác managed tích lũy, thời điểm GC | So sánh tốc độ cấp phát và tần suất GC; không chỉ “ép GC” |
| `Instantiate`/`Destroy` dày | Spawn/projectile/UI notification liên tục | Cân nhắc pool có chính sách reset và giới hạn object |
| `Physics.Simulate` hoặc `Physics2D.Simulate` tốn thời gian | Collider/contact/rigidbody/solver, nhiều fixed steps | Chuyển sang module vật lý, xem fixed timestep |
| `Canvas.BuildBatch`/UI layout | Layout rebuild hoặc thay nội dung thường xuyên | Xem UI module, tần suất text/layout thay đổi |
| `WaitForTargetFPS` lớn | Frame rate target/VSync đang giới hạn | Không tối ưu mã dựa chỉ trên thời gian chờ này |
| `Gfx.WaitForPresent...` lớn | Có thể đợi GPU/hiển thị hoặc pipeline đồng bộ | So GPU timing và rendering trên nền tảng thực |

Tên marker có thể thay đổi; quan trọng là **ý nghĩa thời gian thực thi so với thời gian chờ**. Một vùng chờ dài không luôn là lỗi; đôi khi đó là dấu hiệu CPU có dư ngân sách.

### 4.3. Tự đặt marker cho code C#

Đối với hệ thống AI, nhiệm vụ, inventory hay tìm mục tiêu, bạn có thể gắn `ProfilerMarker` ở **ranh giới nghiệp vụ** thay vì bật Deep Profile trên toàn bộ dự án:

```csharp
using Unity.Profiling;
using UnityEngine;

public sealed class NearbyEnemyScanner : MonoBehaviour
{
    private static readonly ProfilerMarker ScanMarker =
        new ProfilerMarker("Gameplay.ScanNearbyEnemies");

    [SerializeField] private Transform[] enemies;
    [SerializeField, Min(0f)] private float scanRadius = 8f;

    private int lastNearbyCount;

    private void Update()
    {
        int count = CountNearby(transform.position);

        // Chỉ thông báo hệ thống khác khi kết quả thực sự đổi.
        if (count != lastNearbyCount)
        {
            lastNearbyCount = count;
            // Ví dụ: presenter hoặc gameplay AI xử lý thay đổi.
        }
    }

    private int CountNearby(Vector3 center)
    {
        using (ScanMarker.Auto())
        {
            if (enemies == null)
                return 0;

            int count = 0;
            float radiusSquared = scanRadius * scanRadius;

            for (int i = 0; i < enemies.Length; i++)
            {
                Transform enemy = enemies[i];

                if (enemy == null)
                    continue;

                Vector3 difference = enemy.position - center;

                if (difference.sqrMagnitude <= radiusSquared)
                    count++;
            }

            return count;
        }
    }
}
```

Mẫu dùng namespace `Unity.Profiling` ở các phiên bản Unity hỗ trợ. Với môi trường cũ chưa có `ProfilerMarker`, có thể dùng API profiler cũ tương ứng sau khi đối chiếu phiên bản, ví dụ `UnityEngine.Profiling.Profiler.BeginSample`/`EndSample` trong cặp cân bằng.

**Điều cần đọc:** marker `Gameplay.ScanNearbyEnemies` giúp biết hàm quét này chiếm bao nhiêu **CPU time**, không đo GPU trực tiếp. Thuật toán duyệt tất cả enemy mỗi `Update`; khi số lượng enemy lớn, nên thử giảm tần suất scan, spatial partitioning hoặc truy vấn có lọc phù hợp. Nhưng **đừng tối ưu trước khi có baseline**: nếu scan chỉ 0,03 ms thì việc viết grid/quadtree có thể làm code phức tạp mà không cải thiện frame thực tế.

Đoạn `sqrMagnitude` tránh tính căn bậc hai cho từng khoảng cách; đó là cải thiện cục bộ, nhưng tổng chi phí vẫn phụ thuộc số enemy và tần suất quét. Nếu có 200 enemy và 50 agent đều scan 200 target ở mỗi frame, thuật toán có thể tạo **10.000 phép so khoảng cách mỗi frame** trước cả các chi phí Transform/property access khác.

## 5. GPU Usage và Rendering: phân biệt GPU-bound với CPU render submission

**GPU Usage** và **Rendering** không phải cùng một module. Rendering thường cho biết bao nhiêu công việc được gửi vào pipeline; GPU Usage đo thời gian GPU thực thi những phần mà profiler/backend hỗ trợ.

### 5.1. GPU-bound thường biểu hiện thế nào?

Một phép đo có thể gợi ý giới hạn GPU khi GPU xử lý gần hoặc vượt ngân sách frame và CPU có thời gian chờ render/present, **đồng thời** giảm độ phân giải/effect chất lượng giúp frame time cải thiện rõ. Tuy nhiên, các hệ thống có pipelining nên frame được CPU và GPU xử lý có thể lệch thời điểm; cần xem capture nhiều frame, không so tùy tiện một số CPU và một số GPU không khớp.

Các nguyên nhân cần khảo sát:

- Render độ phân giải cao, render scale cao, fill rate/overdraw lớn.
- Transparent sprites/particles/UI phủ nhiều lớp.
- Shadow map, nhiều đèn, post-processing, shader phức tạp.
- Quá nhiều pass hoặc material khiến render state switching tốn chi phí.
- Skinned mesh/VFX và chất lượng texture/mesh vượt ngân sách thiết bị.

Không có GPU timing trong Unity Profiler **không có nghĩa GPU đang rảnh**. Nếu platform không hỗ trợ module đầy đủ, dùng công cụ profiling GPU của nền tảng cùng phép so sánh chất lượng/độ phân giải có kiểm soát.

### 5.2. Đọc các counters Rendering

| Counter | Diễn giải | Cảnh báo khi kết luận |
| --- | --- | --- |
| **Batches/draw calls** | Số nhóm lệnh vẽ được gửi hoặc ghi nhận theo cách của pipeline | Ít batches hơn không tự động đồng nghĩa GPU nhanh hơn |
| **SetPass Calls** | Số lần thiết lập pass/material state ở phía render | Phụ thuộc pipeline và kỹ thuật batching |
| **Triangles/Vertices** | Khối lượng hình học được gửi theo các counters khả dụng | Không đo trực tiếp overdraw, shader hoặc bandwidth |
| **Render targets/passes** (khi có) | Những bước render/intermediate textures | Cần kiểm tra thực tế bằng Frame Debugger/profiler GPU |
| **Frame timing** | Thời gian liên quan tới dựng frame | Phân biệt CPU render submission và GPU execution |

**Frame Debugger** giúp xem thứ tự các draw calls/pass và lý do đối tượng không được batch; nó là **công cụ khác**, bổ sung cho Unity Profiler. Một scene có 100 sprite dùng chung atlas có thể batch tốt hơn scene có 100 material khác nhau, nhưng kết quả phụ thuộc URP/built-in/HDRP và cách cấu hình shader, sorting, transparency.

**Thử giả thuyết:** nếu giảm render scale từ 1,0 xuống 0,75 làm GPU frame time giảm mạnh trong khi CPU gameplay gần như không đổi, có bằng chứng nghiêng về giới hạn pixel/shading. Nếu không đổi, kiểm tra tiếp CPU submission, vật lý hoặc bottleneck khác; đừng kết luận chỉ từ số polygon.

## 6. Memory: nhìn xu hướng sống lâu và nguyên nhân cấp phát

Bộ nhớ cần được đánh giá theo **nhiều lớp**:

- **Managed memory**: object C# như list, string, closure, task state, dữ liệu trong GC heap.
- **Native memory**: dữ liệu engine, các tài nguyên nội bộ, mesh, animation, audio và các đối tượng native tương ứng.
- **Graphics memory**: texture, RenderTexture, buffer và những tài nguyên liên quan GPU; cách thống kê phụ thuộc nền tảng và phiên bản.
- **Reserved vs Used**: vùng đã được hệ thống cấp/giữ cho allocator khác với phần thực sự đang dùng; không nên xem `Reserved` lớn hơn `Used` là leak ngay.

Trong Profiler, **Memory module** cho biết counters theo thời gian; **Memory Profiler package** (khi cài và tương thích) có thể tạo snapshot chi tiết để so **danh sách object và chuỗi tham chiếu**. Một số snapshot gây gián đoạn đáng kể; nên chụp ở mốc có kiểm soát và lưu ý overhead.

### 6.1. Phép thử qua nhiều lần tải scene

Giả sử mở `Forest` rồi quay `MainMenu` năm lần. Thu memory ở các thời điểm:

```text
M0: MainMenu sau warm-up
M1: Forest đã tải và ổn định
M2: MainMenu sau unload Forest lần 1
M3: MainMenu sau unload Forest lần 3
M4: MainMenu sau unload Forest lần 5
```

Nếu bộ nhớ tăng từ `M0 → M1` do asset màn chơi là bình thường. Nếu ở `M2, M3, M4` mức **used memory** tăng liên tục và cùng loại texture/GameObject vẫn được giữ qua các snapshot, cần điều tra ai còn tham chiếu: static collection, event subscriber, `DontDestroyOnLoad` manager, Addressables handle chưa release hoặc asset còn được sử dụng hợp lệ.

Không kết luận **memory leak** chỉ từ một đường biểu đồ đi lên. Unity có allocator/cache giữ vùng nhớ để tái sử dụng, GC không chạy ngay khi bạn unload scene, và một số asset còn hợp lệ trong cache. Cần so **số object sống, loại tài nguyên và đường sở hữu**, rồi xác nhận lặp lại qua nhiều chu kỳ.

### 6.2. GC Alloc mỗi frame khác với tổng RAM

Ví dụ script UI cập nhật chuỗi mỗi `Update`:

```csharp
private void Update()
{
    scoreLabel.text = "Score: " + score.ToString();
}
```

Nếu điểm chỉ thay khi người chơi nhặt coin, việc format/assign mỗi frame có thể tạo allocation và làm UI rebuild không cần thiết. Có thể cập nhật khi `score` đổi, hoặc dùng cách format/khả năng cập nhật widget phù hợp. Nhưng **đừng cho rằng chỉ cần xóa GC Alloc là hết lag**: thời gian CPU physics và GPU vẫn có thể vượt ngân sách.

Dùng CPU Usage để tìm `GC.Alloc`/GC spike, Memory để xem xu hướng và Memory Profiler snapshot để xác minh lifetime. Những công cụ đó trả lời **ba câu hỏi khác nhau**.

## 7. Physics, Audio và UI: đọc module chuyên biệt

### 7.1. Physics/Physics 2D

Với scene `Dungeon` có 100 `Rigidbody2D`, nhiều `Collider2D` và truy vấn hitbox:

1. Trong CPU Usage, tìm khung có thời gian physics cao; kiểm tra có bao nhiêu **fixed steps** trong frame đó.
2. Sang module **Physics 2D** nếu phiên bản hỗ trợ, xem lượng bodies, contacts, queries hoặc counters tương ứng.
3. Kiểm tra `Physics 2D` collision matrix, trigger/contact, `CompositeCollider2D`/Tilemap, số object động và tần suất truy vấn.
4. Nếu code tạo/hủy collider hoặc thay transform của rigidbody hàng loạt mỗi frame, đo chi phí riêng.
5. Thử một thay đổi có kiểm soát, như giảm cặp layer được phép va chạm, giảm truy vấn trùng hoặc pool projectile; đo lại correctness và frame time.

**2D và 3D là hai hệ vật lý khác nhau**, dù cùng được quan sát trong Profiler. `Fixed Timestep` mặc định phổ biến là 0,02 giây (50 bước/giây), nhưng cấu hình project có thể khác. Khi game bị hitch, một frame render có thể phải xử lý nhiều bước physics để bắt kịp. **Không vội tăng timestep** chỉ để giảm CPU vì nó thay đổi độ chính xác và cảm giác va chạm; cần test gameplay/physics sau thay đổi.

### 7.2. Audio

Khi âm thanh bị cắt hoặc CPU tăng vào trận chiến:

- Mở **Audio module**, quan sát số voices đang phát, nguồn phát và các counters audio có sẵn; phiên bản có thể hiển thị virtual/real voices khác nhau.
- Kiểm tra `AudioSource.PlayOneShot` có đang được gọi từ nhiều collision/Animation Events trong cùng frame không.
- Phân loại clip: footstep/hit ngắn, nhạc dài, clip streaming, audio decode/load; xem lựa chọn compression/load type.
- Dùng `AudioMixer` để điều khiển nhóm nhạc, SFX, UI; đừng giải quyết một lỗi spam bằng cách giảm âm lượng toàn bộ.
- Nếu thiếu voice, thử giới hạn tần suất sự kiện, priority và pooling; sau đó đo lại CPU/memory và kiểm tra người chơi vẫn nhận được âm thanh gameplay quan trọng.

Audio module cho biết **mức hoạt động của hệ thống**, nhưng không phải mọi lỗi âm thanh đều do AudioSource: có thể callback bị phát hai lần hoặc một object bị `Destroy` quá sớm. Liên hệ dữ liệu profiler với sự kiện gameplay thực tế.

### 7.3. UI (uGUI và UI Toolkit)

Nếu mở inventory làm frame chậm, kiểm tra:

- **uGUI**: Canvas rebuilding, layout processing, canvas batching, thay đổi `TMP_Text`, `LayoutGroup` và đối tượng UI động.
- **UI Toolkit**: các bước style/layout/repaint, thay đổi visual tree, danh sách `ListView` hoặc binding data nếu module/profiler tương ứng có sẵn.
- **CPU Usage**: marker UI có phải thời gian chính hay công việc gameplay xảy ra cùng lúc?
- **Rendering/GPU**: nhiều lớp UI transparent/overdraw có làm GPU-bound không?
- **Memory/GC Alloc**: tạo `VisualElement`, chuỗi, icon, listener hoặc prefab cell mỗi lần thay danh sách?

Ví dụ một thanh máu chạy mượt ở 60 FPS có thể nội suy giá trị hiển thị theo thời gian mà không cần tái tạo cả Canvas hoặc danh sách widget mỗi frame. Với inventory, **chỉ cập nhật ô thay đổi** hoặc dùng virtualization/pooling ở bảng lớn có thể hữu ích, nhưng cần profile trước và kiểm tra callback được unsubscribe khi tái sử dụng view.

**Lưu ý:** tên module UI hoặc UI Toolkit và độ sâu số liệu có thể khác theo Unity/package version. Nếu thiếu module UI chuyên dụng, dùng marker CPU, Rendering, ProfilerMarker tự đặt quanh code binding và công cụ UI Debugger để phân tích bổ sung.

## 8. Ví dụ phân tích một trận combat: từ dữ liệu tới quyết định

Giả sử một **Development Build Android** của game 2D có mục tiêu 60 FPS. Cùng thiết bị, cùng cảnh `Forest`, chạy trận có 60 enemy trong 30 giây sau warm-up. Dưới đây là **bộ số liệu giả định để luyện đọc**:

| Quan sát | Kết quả trước sửa | Ý nghĩa ban đầu |
| --- | ---: | --- |
| Frame time p50 | 21 ms | Phần lớn frame đã vượt mục tiêu 16,67 ms |
| Frame time p95 | 31 ms | Người chơi dễ thấy các frame chậm |
| Main thread làm việc thực (frame đại diện) | 19 ms | Cần xem hotspot trong CPU Timeline |
| GPU time (frame đại diện, có hỗ trợ đo) | 11 ms | Chưa phải bằng chứng GPU là nút thắt chính |
| `Gameplay.ScanNearbyEnemies` | 7,5 ms | Nghi ngờ quét mục tiêu quá thường xuyên |
| `Physics2D.Simulate` | 3 ms | Có chi phí physics nhưng thấp hơn scan |
| GC Alloc/frame trong pha combat | 0,8 MB | Nhiều cấp phát; có nguy cơ GC spike |
| Audio voices | 24 | Theo dõi để tránh spam nhưng chưa tự kết luận vượt ngưỡng |
| Rendering batches | 110 | Chưa thể kết luận batching là vấn đề chính |

**Thứ tự điều tra:**

1. CPU Usage Timeline cho thấy `Gameplay.ScanNearbyEnemies` là 7,5 ms ở frame đại diện; mở Hierarchy/marker để xem caller và tần suất.
2. Xác minh mỗi enemy đang quét tất cả enemy khác trong `Update`, tạo các mảng tạm từ API tìm mục tiêu. Nếu đúng, vừa có CPU `O(n²)` vừa có GC Alloc không cần thiết.
3. Chọn **một giả thuyết có thể đo**: hạn chế việc quét, chỉ quét khi cần và tái sử dụng buffer/nguồn target theo scope, không đổi đồng thời shader, audio và physics.
4. Kiểm thử logic chọn mục tiêu sau refactor: enemy vẫn nhận diện đúng khoảng cách, không bỏ sót target khi di chuyển nhanh; cân nhắc chi phí cập nhật danh sách target.
5. Chạy lại cùng build/thiết bị/kịch bản, so sánh p50/p95, marker và GC Alloc; kiểm tra thêm GPU/physics có xuất hiện nút thắt mới không.

Giả sử số đo **sau sửa** là p50 = 14 ms, p95 = 20 ms, marker scan = 1,4 ms và GC Alloc/frame = 0,08 MB.

- p50 giảm `21 - 14 = 7 ms` (khoảng `33,3%`).
- p95 giảm `31 - 20 = 11 ms` (khoảng `35,5%`).
- Thời gian scan giảm `7,5 - 1,4 = 6,1 ms` ở frame được quan sát.
- GC Alloc giảm từ 0,8 xuống 0,08 MB/frame, tức giảm khoảng **90%** theo phép đo giả định.

Tuy nhiên, **p95 = 20 ms vẫn vượt 16,67 ms**. Không thể tuyên bố “đạt 60 FPS ổn định” chỉ vì p50 đã dưới ngân sách. Bước tiếp theo là xem 5% frame chậm còn lại thuộc physics, render, loading/GC hay thermal throttling. Cũng không được lấy giảm marker scan 6,1 ms trừ cứng vào mọi frame vì marker và frame time có phân bố khác nhau.

## 9. Lập báo cáo Profiler có thể kiểm chứng

Một báo cáo ngắn cho đội Unity nên có:

| Mục | Ví dụ cách ghi |
| --- | --- |
| Thiết bị/build | Android máy thử nghiệm A, Unity/version/package, Development Build, URP, độ phân giải thực |
| Kịch bản | Forest: 60 enemy, combat 30 giây, sau warm-up 5 giây |
| Mục tiêu | p95 frame time ≤ 16,67 ms cho mục tiêu 60 FPS, hoặc ngân sách nội bộ đã được định nghĩa |
| Dữ liệu chính | p50/p95, CPU Timeline, GPU time (nếu có), GC Alloc, Rendering, Physics, Memory |
| Hotspot | `Gameplay.ScanNearbyEnemies` 7,5 ms trong frame đại diện |
| Giả thuyết | Quét toàn bộ enemy ở mỗi Update và tạo collection tạm |
| Thay đổi | Giảm tần suất, cache target/buffer theo hệ thống, giữ kết quả gameplay đúng |
| Kết quả | p50 21 → 14 ms; p95 31 → 20 ms; chưa đạt p95 mục tiêu |
| Bước tiếp | Bắt thêm frame spike, kiểm tra CPU/physics và thử phiên bản phát hành |

**Lưu cả dữ liệu Profiler khi được phép** (capture hoặc xuất theo công cụ của phiên bản), thông tin thiết bị và bước tái hiện. Một ảnh chụp không có cấu hình/điểm đo thường khó so sánh trong sprint sau. Nếu dùng Profile Analyzer, so sánh nhiều frame hoặc nhiều capture cùng điều kiện thay vì chọn ngẫu nhiên một frame đẹp nhất.

### 9.1. Những sai lầm cần tránh

- **Dùng FPS trung bình làm bằng chứng duy nhất:** bỏ qua p95, giật khi load và thời gian phản hồi input.
- **Profile chỉ trong Editor:** EditorLoop và chi phí công cụ không phản ánh toàn bộ Player trên mobile/console.
- **Bật Deep Profile toàn thời gian:** overhead làm thay đổi thứ tự ưu tiên hotspot và gây spike do công cụ đo.
- **Đọc Wait như CPU đang tính toán:** khiến đội tối ưu sai module.
- **Không xét GPU khi CPU chờ:** CPU thấp không bảo đảm GPU không nghẽn.
- **Coi mọi Reserved Memory là leak:** bỏ qua allocator/cache và số object sống.
- **Chỉ giảm batches:** có thể tốn CPU hơn hoặc GPU vẫn nghẽn shader/overdraw.
- **Tối ưu nhiều hệ thống cùng lúc:** không biết bước nào thực sự mang lại cải thiện.
- **Quên kiểm tra chất lượng gameplay:** giảm tần suất physics/AI quá mức có thể làm va chạm và phản hồi kém chính xác.
- **Không chạy lại trên thiết bị đích:** thay đổi tốt trên PC có thể làm mobile tiêu tốn thêm RAM hoặc nóng hơn.

## 10. Bài thực hành: chọn module và xác minh một tối ưu

### 10.1. Dữ kiện

Bạn đang phát triển game Unity 3D với scene `Dungeon` có **40 enemy**, mỗi enemy có `MonoBehaviour` AI, `Rigidbody`, hiệu ứng trúng đòn và một UI thanh máu. Máy phát hành mục tiêu là Android 60 FPS; bài thực hành dùng **dữ liệu giả định** từ một capture đã chạy trong 20 giây sau warm-up.

| Chỉ số | Trước tối ưu |
| --- | ---: |
| Frame time p50 | 18 ms |
| Frame time p95 | 29 ms |
| Main thread work, frame đại diện | 20 ms |
| GPU time, frame đại diện | 10 ms |
| Marker `AI.FindNearestTarget` | 6 ms |
| `Physics.Simulate` | 3,5 ms |
| GC Alloc/frame | 0,6 MB |
| Rendering batches | 145 |
| Audio voices ở đoạn combat cao điểm | 32 |
| Managed used memory sau unload Dungeon lần 1 | 110 MB |
| Managed used memory sau unload Dungeon lần 5 | 134 MB |

Sau một thay đổi **chỉ đối với cơ chế tìm target**, nhóm ghi thêm dữ liệu cùng điều kiện: p50 = **14 ms**, p95 = **21 ms**, `AI.FindNearestTarget` = **1,5 ms**, GC Alloc/frame = **0,1 MB**. Những chỉ số khác chưa có phép đo lại.

**Yêu cầu:**

1. Tính ngân sách ms/frame ở 60 FPS; trước/sau có thể kết luận đã đạt p95 mục tiêu chưa?
2. Chọn module và cách xem cần mở **đầu tiên** để kiểm tra `AI.FindNearestTarget` chiếm CPU. Vì sao không bắt đầu bằng việc giảm texture resolution?
3. Nêu hai nguyên nhân kỹ thuật có thể khiến cả CPU marker và GC Alloc cao trong một phương thức tìm target; mô tả cách đo để phân biệt.
4. Đọc chênh lệch managed used memory giữa unload lần 1 và lần 5. Có đủ chứng minh leak không? Nên dùng công cụ nào để tìm object bị giữ?
5. Nếu GPU time cao khi bật bloom/post-process nhưng CPU giảm, cần xem module nào và thử thay đổi nào có kiểm soát?
6. Tính phần trăm giảm thời gian marker AI và GC Alloc, rồi nêu một bài test đảm bảo AI không chọn sai target sau tối ưu.
7. Viết một báo cáo ngắn gồm **thiết bị, build, kịch bản, hotspot, thay đổi, kết quả và phần chưa kết luận**.

### 10.2. Tự đối chiếu

**Câu 1.** `1000/60 ≈ 16,67 ms`. Trước p95 = 29 ms và sau p95 = 21 ms đều vượt ngân sách. Sau tối ưu p50 = 14 ms đã thấp hơn ngưỡng nhưng **chưa đủ kết luận đạt 60 FPS ổn định theo p95**.

**Câu 2.** Mở **CPU Usage → Timeline**, chọn frame chậm, xác định `AI.FindNearestTarget` nằm trên main thread hay trong worker, xem thời gian làm việc thực và những vùng chờ. Dùng **Hierarchy** để mở đường gọi tới C# AI. GPU time đang là 10 ms ở frame đại diện, nên chưa có bằng chứng texture resolution là nguyên nhân chính; cần đối chiếu thêm trước khi quyết định.

**Câu 3.** Có thể mỗi enemy duyệt toàn bộ target mỗi `Update`, thực hiện nhiều phép tính; đồng thời tạo `List`/mảng, LINQ hoặc string log làm tăng GC Alloc. Dùng `ProfilerMarker` quanh phép tìm, xem số lần gọi và CPU time; dùng allocation/call stack khi phiên bản hỗ trợ để tìm nơi cấp phát. Sau đó test giảm tần suất/caching và so dữ liệu.

**Câu 4.** Chênh lệch `134 - 110 = 24 MB`; chưa chứng minh leak vì GC/allocator/cache có thể giữ bộ nhớ. Thu **Memory Profiler snapshots** tại cùng điểm MainMenu ổn định sau các lần unload, so loại object/đường tham chiếu và kiểm tra có `DontDestroyOnLoad`, static event hoặc asset handle chưa release không.

**Câu 5.** Xem **GPU Usage** khi hỗ trợ cùng Rendering và Frame Debugger để xác định pass hậu kỳ/overdraw. Thử tắt **riêng bloom** hoặc giảm render scale trên cùng scene/camera, so GPU time và frame time; nếu giảm rõ thì có bằng chứng giới hạn GPU, vẫn phải xét chất lượng hình ảnh.

**Câu 6.** Marker giảm `6 - 1,5 = 4,5 ms`, tức **75%**. GC Alloc giảm `0,6 - 0,1 = 0,5 MB/frame`, tương đương khoảng **83,3%**. Test AI với nhiều target ở khoảng cách khác nhau, target di chuyển/biến mất, enemy spawn/despawn, so target được chọn với logic gốc.

**Câu 7.** Báo cáo cần ghi chính xác Android device/build, scene `Dungeon` 40 enemy/20 giây, baseline p50/p95, hotspot `AI.FindNearestTarget`, thay đổi tìm target, số đo sau tối ưu và **phần còn thiếu**: GPU/physics/memory sau thay đổi chưa được đo, p95 vẫn vượt mục tiêu. Không khẳng định rendering hoặc memory đã được cải thiện khi chưa đo.

### 10.3. Tiêu chí hoàn thành

- Sử dụng được **Unity Profiler trên Editor và Development Player**, hiểu sự khác biệt về overhead.
- Đọc đúng **CPU Usage Timeline/Hierarchy**, nhận diện work, wait, GC và marker tự tạo.
- Chọn đúng **GPU Usage, Rendering, Memory, Physics, Audio hoặc UI** theo biểu hiện lỗi.
- Không nhầm FPS trung bình với p95, không kết luận leak từ Reserved/Used của một snapshot.
- Biết thiết kế thí nghiệm trước–sau, chỉ thay đổi yếu tố có kiểm soát và kiểm tra correctness.
- Biết ghi kết quả có điều kiện thiết bị/build/scene để nhóm có thể tái hiện.

**Kết quả cần đạt:** người học sử dụng Unity Profiler để phân tích các module runtime một cách có phương pháp, tìm hotspot thực sự trong CPU/GPU/rendering/memory/physics/audio/UI, gắn marker cho code C#, xác định giả thuyết tối ưu, đo lại p50/p95 và xác minh cải thiện trên Player build ở thiết bị đích thay vì tối ưu theo cảm tính.
