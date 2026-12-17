# Xử lý độ chính xác khi thế giới lớn hoặc tọa độ xa gốc

## Mục tiêu học tập

Khi game có bản đồ trải dài nhiều kilomet, thế giới vô tận, mô phỏng phương tiện hoặc cảnh không gian, nhân vật có thể bắt đầu **rung nhẹ khi di chuyển**, camera giật dù FPS ổn định, vật thể va chạm không khớp hoặc hai vị trí rất gần nhau bị coi như trùng nhau. Một nguyên nhân quan trọng là **giới hạn độ chính xác số thực dấu phẩy động** ở các tọa độ lớn.

Bài thuộc chương **Toán chuyển động** của module **GAME_UNITY**. Nội dung tập trung vào `Transform`, `Vector3`, phép tính vị trí, chuyển động với C#, quan hệ giữa scene/GameObject/prefab, vật lý, camera, rendering và việc đo hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể:

1. Giải thích tại sao độ phân giải của `float` giảm khi độ lớn tọa độ tăng.
2. Ước tính sai số do biểu diễn số thực trước khi quyết định kích thước thế giới và ngưỡng dịch gốc.
3. Phân biệt **tọa độ toàn cục độ chính xác cao** với **tọa độ cục bộ Unity**.
4. Thiết kế kỹ thuật **floating origin / origin rebasing**, tránh sai lầm dịch chuyển parent đến tọa độ ngày càng lớn.
5. Giữ đúng vị trí tương đối của nhân vật, camera, collider, hiệu ứng, scene tải thêm và nội dung lưu game khi dịch gốc.
6. Kiểm thử rung hình, đường đi, vật lý, hiệu ứng và phép đo trước/sau trên bản build mục tiêu.

**Ý chính:** Dùng tọa độ đủ chính xác để mô tả *thế giới lớn*, nhưng để các đối tượng cần mô phỏng/vẽ trong Unity ở gần gốc tọa độ đang hoạt động.

---

## 1. Vì sao xa gốc lại mất chính xác?

`Transform.position` sử dụng `Vector3`; các thành phần `x`, `y`, `z` của `Vector3` là số `float` 32 bit. `float` theo chuẩn IEEE 754 có **24 bit độ chính xác phần định trị** (tính cả bit ẩn), tương đương khoảng **6–7 chữ số thập phân có nghĩa**. Nó không có một độ chính xác tuyệt đối cố định cho mọi khoảng tọa độ.

Khoảng cách giữa hai giá trị `float` liên tiếp xấp xỉ:

\[
\operatorname{ULP}(x) = 2^{\lfloor\log_2 |x|\rfloor-23},
\]

với `x` hữu hạn, đã chuẩn hóa và khác 0. ULP (*unit in the last place*) cho biết **bước biểu diễn** cỡ bao nhiêu quanh tọa độ đó; đây không phải công thức đo trực tiếp sai số cuối cùng của mọi phép tính.

### Bảng độ phân giải tọa độ

Giả sử game quy ước **1 Unity unit = 1 mét** và đang xét một thành phần tọa độ `x`:

| `|x|` (Unity unit) | Khoảng cách xấp xỉ giữa hai số `float` liên tiếp | Nếu quy đổi sang mét |
| ---: | ---: | ---: |
| 1 | `0.0000001192` | khoảng 0,00012 mm |
| 1.000 | `0.0000610` | khoảng 0,061 mm |
| 10.000 | `0.0009766` | khoảng 0,98 mm |
| 100.000 | `0.0078125` | khoảng 7,81 mm |
| 1.000.000 | `0.0625` | khoảng 6,25 cm |

Các trị số được làm tròn để dễ đọc. Đây là **độ phân giải của một thành phần tọa độ** gần các giá trị nêu ra, không phải cam kết sai số vị trí sau nhiều phép toán; kết quả thực còn phụ thuộc vào cộng/trừ, scale, rotation, shader, physics và cách hệ thống lấy mẫu.

**Ví dụ:** tại `x = 1.000.000`, một dịch chuyển `0.01` unit (1 cm nếu quy ước trên) nhỏ hơn nửa bước ULP `0.03125`. Phép cộng bằng `float` có thể làm tròn về chính tọa độ cũ. Lệnh nhân vật dịch 1 cm không còn biểu diễn đúng.

~~~csharp
using UnityEngine;

public sealed class FloatPrecisionProbe : MonoBehaviour
{
    private void Start()
    {
        float far = 1_000_000f;
        float moved = far + 0.01f;

        Debug.Log($"far={far:R}, moved={moved:R}");
        Debug.Log($"delta float={(moved - far):R}");

        double farD = 1_000_000.0;
        double movedD = farD + 0.01;

        Debug.Log($"delta double={movedD - farD:R}");
    }
}
~~~

Tại điểm xa trên, `delta float` trong tình huống này bằng `0`; với `double`, phép trừ trả về giá trị rất gần `0.01` (không nhất thiết biểu diễn chính xác tuyệt đối số 0,01). **Không diễn giải điều này là chỉ cần chuyển mọi nơi sang `double`:** `Transform`, nhiều API physics và pipeline render của Unity vẫn vận hành trên `float`.

### Sai số xuất hiện từ những đâu?

- **Lượng tử hóa tọa độ:** nhiều vị trí gần nhau được làm tròn về cùng giá trị `float`.
- **Triệt tiêu chữ số khi trừ hai số lớn gần nhau:** ví dụ lấy hai world position rất xa gốc rồi trừ để tìm vector có độ dài nhỏ.
- **Biến đổi qua hierarchy:** parent có tọa độ lớn, rotation/scale và ma trận biến đổi có thể làm sai số quan sát rõ hơn.
- **Physics/camera/shader:** mỗi hệ thống có dữ liệu và thời điểm cập nhật riêng; giá trị đã mất khi chuyển sang `float` không thể khôi phục bằng cách làm tròn thêm.
- **Tích lũy qua nhiều bước:** cộng từng dịch chuyển nhỏ vào một tọa độ `float` rất lớn có thể khác đáng kể với cộng vào một giá trị gần gốc.

> **Không có mốc lỗi tuyệt đối kiểu “đi quá 5.000 unit là hỏng”.** Ngưỡng có thể chấp nhận phụ thuộc kích thước vật nhỏ nhất, camera, tốc độ, camera FOV, độ phân giải màn hình và yêu cầu vật lý. Bảng ULP là công cụ ước tính ban đầu; quyết định cuối cần đo trên scene thật.

## 2. Dấu hiệu thường gặp và cách phân biệt nguyên nhân

| Hiện tượng | Có thể liên quan đến độ chính xác? | Phép kiểm tra nhanh |
| --- | --- | --- |
| Camera hoặc vật thể rung khi di chuyển đến tọa độ rất xa | Có; `Transform`/ma trận chuyển đổi thiếu độ phân giải. | Dùng cùng prefab và chuyển vị trí thử từ gần `(0,0,0)` ra xa; giữ nguyên FPS và chuyển động. |
| Nhân vật dịch theo nấc khi tốc độ thấp | Có; bước dịch nhỏ hơn độ phân giải `float` ở tọa độ đó. | So sánh `position` trước/sau và khoảng cách ULP. |
| Collider chạm sai hoặc jitter khi xa gốc | Có thể; còn có thể do timestep, solver, collision setup. | Kiểm tra trên scene đơn giản gần gốc; thử cùng cấu hình physics. |
| Camera giật ngay cả khi ở gốc | Chưa đủ kết luận do float. | Kiểm tra `Update/FixedUpdate/LateUpdate`, Rigidbody interpolation, frame pacing. |
| Hiệu ứng nước/particle bị lệch sau khi dịch cả thế giới | Có thể do dữ liệu world-space không được rebase. | Kiểm tra `ParticleSystemSimulationSpace.World`, trail, shader và hệ thống VFX. |
| Bóng đổ, ánh sáng hoặc hiệu ứng screen-space nhảy khi shift | Có thể do render history, motion vectors, dữ liệu ánh sáng giữ theo world space. | So sánh frame trước/sau shift, kiểm tra pipeline/camera. |
| Game bị lag khi tải vùng xa | Không mặc định do float. | Đo CPU, GPU, GC, IO và memory; tách vấn đề streaming khỏi precision. |

**Bước chẩn đoán ưu tiên:** tạo bản test tối giản chỉ gồm một camera, một object chạy theo quỹ đạo cố định và nền có vạch chia nhỏ. Chạy cùng quỹ đạo gần gốc và xa gốc. Nếu rung chỉ xuất hiện khi tọa độ tăng, khả năng cao là vấn đề độ chính xác; nếu ở đâu cũng rung, tìm thêm lỗi lịch cập nhật và frame time.

## 3. Chọn giải pháp theo kích thước và nhu cầu thế giới

Không phải game nào cũng cần xây floating origin.

| Chiến lược | Phù hợp | Giới hạn |
| --- | --- | --- |
| **Đặt gameplay gần gốc, tổ chức scene hợp lý** | Màn chơi nhỏ/trung bình, bản đồ tách bằng nhiều level. | Không đại diện hành trình liên tục rất dài trong một hệ tọa độ. |
| **Thiết kế tỉ lệ đơn vị hợp lý** | Dự án có quy ước kích thước quá lớn hoặc quá nhỏ không cần thiết. | Phải đồng bộ gravity, speed, collider, camera và nội dung asset. |
| **Chia thế giới thành chunk/sector** | Open world, địa hình vô tận, tải theo vùng. | Cần quản lý ID chunk và biến đổi local/global. |
| **Floating origin (dịch gốc)** | Người chơi/nhóm camera di chuyển liên tục qua khoảng cách lớn. | Phải dịch đúng những object và dữ liệu world-space; chú ý physics và render history. |
| **Tọa độ toàn cục bằng `double`/sector + local `float`** | Cần save/load, định vị bản đồ, streaming và khoảng cách dài. | Phải chuyển sang tọa độ Unity cục bộ **trước** khi gửi cho `Transform`/physics/render. |
| **Camera-relative rendering / pipeline chuyên dụng** | Cảnh khổng lồ, shader hoặc engine subsystem được kiểm soát sâu. | Cần giải quyết phối hợp CPU/physics, không chỉ trừ camera position trong shader. |

Phần tiếp theo dùng tổ hợp **tọa độ toàn cục `double` + cục bộ `float` + dịch gốc theo ngưỡng**. Đây là một phương án thiết kế, không phải tính năng bảo đảm hoạt động tự động cho mọi package hoặc mọi loại scene.

---

## 4. Hai hệ tọa độ: global để lưu, local để mô phỏng

Định nghĩa rõ hai hệ:

- **Global position:** tọa độ mang ý nghĩa trong toàn bộ bản đồ, lưu bằng `double` hoặc cặp `chunk ID + local offset`. Dùng cho save/checkpoint, streaming, server và khoảng cách liên vùng.
- **Unity-local position:** tọa độ `Vector3` gần gốc mà `Transform`, camera và physics sử dụng trong một thời điểm.
- **Origin offset:** vị trí toàn cục tương ứng với gốc Unity cục bộ hiện hành.

Quan hệ theo từng trục:

\[
\text{local} = \text{global} - \text{origin}, \qquad
\text{global} = \text{origin} + \text{local}.
\]

**Điểm dễ sai:** phép trừ nên được thực hiện ở độ chính xác `double` **trước khi ép sang `float`**.

~~~csharp
// Sai: đã mất chữ số khi ép các giá trị lớn sang float.
float localXWrong = (float)globalX - (float)originX;

// Đúng hướng: trừ bằng double rồi mới chuyển sang float.
float localX = (float)(globalX - originX);
~~~

Nếu `globalX = 1_000_000.01` và `originX = 1_000_000.00`, cách thứ nhất có thể trả `0`; cách thứ hai giữ phần chênh `0.01` ở gần gốc (với sai số float nhỏ quanh 0,01).

### 4.1. Kiểu tọa độ toàn cục tối giản

~~~csharp
using System;
using UnityEngine;

[Serializable]
public struct GlobalPoint
{
    public double X;
    public double Y;
    public double Z;

    public GlobalPoint(double x, double y, double z)
    {
        X = x;
        Y = y;
        Z = z;
    }
}

public static class CoordinateMath
{
    public static Vector3 ToLocal(
        GlobalPoint global,
        GlobalPoint origin)
    {
        return new Vector3(
            (float)(global.X - origin.X),
            (float)(global.Y - origin.Y),
            (float)(global.Z - origin.Z));
    }

    public static GlobalPoint ToGlobal(
        Vector3 local,
        GlobalPoint origin)
    {
        return new GlobalPoint(
            origin.X + local.x,
            origin.Y + local.y,
            origin.Z + local.z);
    }
}
~~~

**Giới hạn:** khi `ToLocal` tạo `Vector3`, độ chính xác lại trở về float. Vì vậy phải **đảm bảo khoảng cách `global - origin` đủ nhỏ** để biểu diễn chính xác theo yêu cầu; `double` chỉ bảo vệ phần lưu trữ và tính toán toàn cục, không làm camera/physics mặc định chuyển sang 64 bit.

Với bản đồ cực lớn, có thể lưu `long chunkX, chunkZ` và tọa độ trong chunk (float hoặc double) thay vì một global position duy nhất. Cần quy ước kích thước chunk, cách xử lý tọa độ âm và ranh giới, đặc biệt nếu đồng bộ qua mạng.

## 5. Floating origin / origin rebasing là gì?

**Origin rebasing** là thao tác dịch mọi đối tượng cần tồn tại trong không gian thế giới một vector `-shift` sao cho player/camera quay về gần `(0,0,0)`, trong khi **tọa độ global** của chúng không thay đổi.

Ví dụ:

~~~text
Trước khi rebase:
  Origin global       = (100 000, 0, 0)
  Player Unity local  = (2 000, 0, 0)
  Player global       = (102 000, 0, 0)

Chọn shift = (2 000, 0, 0)

Sau khi rebase:
  Origin global       = (102 000, 0, 0)
  Player Unity local  = (0, 0, 0)
  Player global       = (102 000, 0, 0)
~~~

Toàn bộ nền, vật thể, camera trong thế giới phải được dịch **đồng nhất** để người chơi không cảm nhận một dịch chuyển không gian thực tế. Với object cố định có global position độc lập, bạn cũng có thể **tính lại local từ global trừ origin mới**, thay vì liên tục cộng bù trực tiếp vào float.

### 5.1. Sai lầm phổ biến khi dịch parent

Ví dụ đặt cả bản đồ dưới một `WorldRoot` rồi mỗi lần người chơi ra xa lại làm:

~~~csharp
worldRoot.position -= shift;
~~~

Điều này **có thể không giải quyết triệt để** vấn đề nếu `WorldRoot.position` liên tục tích lũy thành một con số rất lớn, còn tọa độ local của child bù ngược bằng một số lớn khác. Các phép tính biến đổi world-space của hierarchy vẫn có thể làm việc với những giá trị lớn và mất độ phân giải.

Cách tổ chức dễ kiểm soát cho bài học là một danh sách **các root thực thể thế giới độc lập**, mỗi root được dịch trực tiếp và giữ vị trí gần gốc. Một hệ thống chunk lớn có thể triển khai cơ chế rebase/streaming riêng nhưng phải tuân thủ cùng nguyên tắc.

### 5.2. Ví dụ C#: dịch các root khi player vượt ngưỡng

Ví dụ sau dành cho **một scene 3D đơn giản** có camera, player và vài object nền, **chưa có Rigidbody động, NavMesh, world-space particles hoặc scene tải cộng dồn**. Nó minh họa phần toán học và hợp đồng owner trước khi mở rộng.

Tạo `FloatingOrigin3D.cs`:

~~~csharp
using System;
using UnityEngine;

public sealed class FloatingOrigin3D : MonoBehaviour
{
    [SerializeField] private Transform focus;

    // Chỉ chứa các top-level Transform cần rebase.
    // Không thêm cả parent và child vào danh sách.
    [SerializeField] private Transform[] shiftRoots;

    [SerializeField, Min(1f)]
    private float shiftThreshold = 1500f;

    private GlobalPoint currentOrigin =
        new GlobalPoint(0.0, 0.0, 0.0);

    public GlobalPoint CurrentOrigin => currentOrigin;
    public event Action<Vector3> OriginShifted;

    private void LateUpdate()
    {
        if (focus == null)
            return;

        Vector3 shift = focus.position;
        float threshold = Mathf.Max(1f, shiftThreshold);

        if (shift.sqrMagnitude < threshold * threshold)
            return;

        // shiftRoots phải chứa đúng một ancestor hoặc
        // chính Transform của focus, không dịch focus 2 lần.
        foreach (Transform root in shiftRoots)
        {
            if (root == null)
                continue;

            root.position -= shift;
        }

        currentOrigin.X += shift.x;
        currentOrigin.Y += shift.y;
        currentOrigin.Z += shift.z;

        OriginShifted?.Invoke(shift);

        // Nếu cần raycast/collider query NGAY sau khi đổi
        // Transform trong cùng frame và Auto Sync tắt,
        // hệ thống vật lý 3D có thể cần Physics.SyncTransforms().
        // Không gọi vô điều kiện ở mỗi frame.
    }

    public GlobalPoint GetGlobal(Vector3 localPosition)
    {
        return CoordinateMath.ToGlobal(
            localPosition, currentOrigin);
    }

    public Vector3 GetLocal(GlobalPoint globalPosition)
    {
        return CoordinateMath.ToLocal(
            globalPosition, currentOrigin);
    }
}
~~~

**Cấu hình để code hoạt động đúng:**

1. Tạo GameObject `OriginController` ở root scene và gắn script trên đó; **không đưa chính OriginController vào `shiftRoots`** nếu nó chỉ lưu offset.
2. Tạo các root độc lập: `PlayerRoot`, `CameraRig`, `TerrainChunk_A`, `TerrainChunk_B`. Gán mỗi root **một lần** vào `shiftRoots`; không thêm parent và child đồng thời.
3. Kéo `PlayerRoot` hoặc một Transform con của nó vào `focus`, và **đảm bảo focus nằm trong một root được dịch**.
4. Trong scene test, cho player di chuyển dọc trục X. Khi vượt ngưỡng, quan sát `focus.position` trở về gần 0, còn `GetGlobal(focus.position)` vẫn tiếp tục tăng.
5. Khi tạo chunk/prefab mới **sau thời điểm rebase**, tính tọa độ local bằng `GetLocal(globalPoint)` và đưa root mới vào danh sách được rebase. Trong sản phẩm thật, nên quản lý danh sách động bằng một registry thay vì mảng Inspector cố định.

**Vì sao đây là bản mẫu chứ chưa phải hệ thống production?** Nó dịch `Transform` trực tiếp trong `LateUpdate`. Với Rigidbody đang mô phỏng, CharacterController, camera interpolation, NavMesh, particle ở World Space, animation root motion, terrain lớn hoặc các scene additive, bạn cần một **điểm đồng bộ dịch gốc** và adapter xử lý riêng từng subsystem. Dịch mọi thứ bất ngờ trong `LateUpdate` có thể gây teleports, trễ trạng thái physics hoặc lỗi hình ảnh. Chi tiết kiểm tra ở phần 6.

### 5.3. Thời điểm shift và thông báo cho các hệ thống

Chọn điểm áp dụng shift theo vòng đời gameplay:

~~~text
Player đi xa khỏi gốc
       │
       ▼
OriginCoordinator nhận yêu cầu shift
       │
       ▼
Tạm khóa những bước đọc/ghi world-space liên quan
       │
       ├─ Cập nhật origin global bằng double
       ├─ Rebase các root / Rigidbody / camera / chunk
       ├─ Cập nhật các cache vị trí world-space
       ├─ Đồng bộ physics nếu cần truy vấn ngay
       └─ Cập nhật VFX, trail, path, render history
       │
       ▼
Tiếp tục simulation/render theo lịch đã thống nhất
~~~

**Đừng chỉ dịch player mà quên camera hoặc terrain**, cũng đừng dịch một object **hai lần** vì vừa là con của root được dịch vừa được registry dịch riêng. Hệ thống cần có một **nguồn sự thật** về transform nào thuộc trách nhiệm rebase.

## 6. Các hệ thống phải kiểm tra khi dịch gốc

Floating origin ảnh hưởng không chỉ tới `Transform`. Bảng dưới đây giúp tổ chức công việc theo subsystem.

| Hệ thống | Vấn đề có thể xảy ra | Hướng xử lý/kiểm tra |
| --- | --- | --- |
| **Rigidbody 3D / Rigidbody2D** | Di chuyển Transform có thể không đồng bộ tức thì với dữ liệu physics; interpolation và contacts có thể hiển thị giật. | Đặt điểm rebase hợp lý trong chu kỳ physics; kiểm tra vận tốc, joints, collider và cache; dùng API `Rigidbody.position`/`Rigidbody2D.position` hoặc cơ chế teleport phù hợp cho các thể động theo thiết kế. |
| **Physics raycast/overlap** | Query ngay sau khi đổi Transform có thể đọc collider ở vị trí cũ nếu auto sync tắt. | Gọi `Physics.SyncTransforms()` hoặc `Physics2D.SyncTransforms()` trước query cần dữ liệu mới, **chỉ khi cần**, tránh gọi mỗi frame không kiểm soát. |
| **Camera / Cinemachine** | Follow offset hoặc history/interpolation có thể hiểu rebase là một bước nhảy vật lý. | Rebase camera và target cùng một offset; xem cơ chế warp/correction của package camera đang dùng, kiểm tra frame ngay tại shift. |
| **Particle System / VFX Graph / TrailRenderer** | Hạt được mô phỏng ở world space, vị trí hạt cũ/trail có thể không đi cùng Transform của emitter. | Dịch dữ liệu particle/trail hoặc reset hiệu ứng theo API phù hợp; kiểm tra `Simulation Space` và cache trong shader/VFX. |
| **Animation / root motion** | Delta motion hoặc vị trí tích lũy không đồng nhất với offset. | Kiểm tra animator/rig/IK và bước cập nhật; không coi rebase là hành động di chuyển nhân vật. |
| **NavMesh / AI path** | Path corners, target world positions hoặc dữ liệu NavMesh cũ không theo offset. | Rebase/tái tạo dữ liệu đường đi và NavMesh theo cơ chế runtime hỗ trợ; tránh dùng path cache từ tọa độ cũ. |
| **Shader / decal / world-space effect** | Shader dùng `World Position` hoặc texture mapping theo tọa độ lớn, gây nhảy mẫu hoặc seam. | Truyền offset global/high-low theo thiết kế shader, dùng camera-relative coordinates hoặc reset history có kiểm soát. |
| **Audio 3D** | Emitter và listener bị dịch lệch khiến suy giảm âm lượng/panning thay đổi đột ngột. | Rebase `AudioListener` và các emitter world-space đồng nhất, kiểm tra frame dịch gốc. |
| **World streaming / additive scenes** | Chunk mới tạo theo tọa độ cũ hoặc bị dịch hai lần. | Tính spawn local từ global và origin hiện tại; registry theo scene/chunk, remove khi unload. |
| **Save/network** | Lưu `Transform.position` sau shift thành một vị trí khác lần trước. | Lưu **global double** hoặc `chunk ID + offset`; trên mỗi client quy đổi về local theo origin riêng. |

### Physics.SyncTransforms có tác dụng gì?

Unity 6 ghi rõ: nếu thay đổi `Transform` có Rigidbody/Collider, engine có thể cần đồng bộ các thay đổi này với physics world. Khi **Auto Sync Transforms** tắt (cấu hình thông thường và được khuyến nghị cho hiệu năng), một raycast được gọi **ngay sau khi đổi Transform trong cùng frame** có thể đọc trạng thái collider chưa cập nhật. `Physics.SyncTransforms()` thực hiện đồng bộ thủ công; `Physics2D.SyncTransforms()` là API tương đương cho 2D. <https://docs.unity3d.com/Manual/physics-optimization-cpu-transform-sync.html>

Điều này **không có nghĩa cứ gọi SyncTransforms là giải quyết mọi lỗi rebasing của Rigidbody**: contacts, joints, interpolation, velocity history và những hệ thống chạy ngoài Physics vẫn cần được kiểm thử. Cũng không nên bật `Physics.autoSyncTransforms` toàn cục chỉ để “chắc chắn”, vì đồng bộ trước nhiều query có thể tốn CPU.

### Hiệu ứng world-space và motion vectors

Hệ thống VFX có thể giữ **vị trí hạt trên thế giới**, không chỉ Transform của emitter. Khi dịch emitter `-shift`, hạt đã phát trong world-space vẫn giữ vị trí cũ nếu không được bù. Trong Unity Particle System, cách bù cụ thể phải xét `simulationSpace`; có thể thao tác dữ liệu particle qua API nếu hiệu ứng cần giữ liên tục. Với TrailRenderer, motion blur hoặc TAA/motion vectors, một cú nhảy tọa độ rất lớn có thể bị hiểu nhầm là chuyển động thật, tạo vệt và ghosting. Cân nhắc API warp/reset lịch sử của đúng render/camera package và kiểm tra frame ngay sau shift.

---

## 7. Khoảng cách, hướng chuyển động và các phép toán an toàn

### 7.1. Tính khoảng cách lớn bằng double trước khi đổi hệ tọa độ

Nếu đang so khoảng cách giữa hai checkpoint global, đừng làm:

~~~csharp
// Không phù hợp với tọa độ cực lớn:
Vector3 a = new Vector3((float)ax, (float)ay, (float)az);
Vector3 b = new Vector3((float)bx, (float)by, (float)bz);
float distance = Vector3.Distance(a, b);
~~~

Sử dụng trực tiếp chênh lệch `double`:

~~~csharp
public static double DistanceGlobal(
    GlobalPoint a, GlobalPoint b)
{
    double dx = b.X - a.X;
    double dy = b.Y - a.Y;
    double dz = b.Z - a.Z;

    return System.Math.Sqrt(dx * dx + dy * dy + dz * dz);
}
~~~

Đây là cách phù hợp khi giá trị vẫn trong dải an toàn của `double`; với hệ thiên văn hoặc số lớn đến mức bình phương có nguy cơ overflow, cần thuật toán khoảng cách được scale phù hợp. Trong game thường gặp, `double` đã mở rộng đáng kể miền biểu diễn chính xác so với `float`.

### 7.2. Chuyển động theo time step không thay thế precision

Công thức chuyển động cơ bản:

\[
p_{\text{new}} = p_{\text{old}} + v\,\Delta t
\]

là đúng về mặt mô hình nhưng nếu `p_old` đang cực lớn còn `v Δt` rất nhỏ, phép cộng bằng float có thể không đổi kết quả do làm tròn. Chuyển từ `Update` sang `FixedUpdate` hoặc tăng tốc độ không phải giải pháp tổng quát.

Khi mô phỏng di chuyển, hãy:

- Giữ `Transform.position` gần gốc trong tọa độ Unity.
- Lưu global position đủ chính xác nếu cần lịch sử/chuyển vùng.
- Dùng `Time.deltaTime` cho chuyển động kinematic theo frame, `Time.fixedDeltaTime`/API Rigidbody trong chu kỳ vật lý theo đúng kiến trúc.
- Tránh cộng liên tục số rất nhỏ vào giá trị world-position float rất lớn; không nhân bừa tốc độ lên để “thấy vật thể đi”.

### 7.3. Dùng khoảng cách tương đối khi có thể

Nếu hai đối tượng cùng nằm trong một vùng gần gốc, phép tính `enemy.position - player.position` trong hệ local có độ phân giải tốt hơn so với trừ hai tọa độ toàn cục đã bị ép về float. Với shader, tư duy tương tự là **camera-relative coordinates**: trừ vị trí tham chiếu đủ chính xác trước khi đưa dữ liệu có biên độ lớn cho pipeline sử dụng float. Một số render pipeline có cơ chế riêng; cần đối chiếu tài liệu pipeline đang dùng, không tự cho rằng mọi shader mặc định đã giải quyết hết vấn đề.

### 7.4. Chunk ID và phép chia với tọa độ âm

Khi chia thế giới thành ô vuông cạnh `L`, chỉ số chunk nên tính bằng **floor**:

\[
\text{chunkX}=\left\lfloor\frac{\text{globalX}}{L}\right\rfloor.
\]

Ví dụ `L = 1000`:

| `globalX` | `chunkX` đúng |
| ---: | ---: |
| `250` | `0` |
| `1500` | `1` |
| `-250` | `-1` |
| `-1250` | `-2` |

Nếu ép trực tiếp kết quả phép chia sang `int`, C# cắt về 0, khiến tọa độ âm `-250` bị phân vào chunk 0 thay vì -1. Hãy dùng `Math.Floor`, kiểm tra tràn kiểu nếu world quá lớn, và định nghĩa rõ vị trí biên giữa hai chunk.

~~~csharp
public static long ChunkIndex(double globalX, double chunkSize)
{
    if (chunkSize <= 0.0)
        throw new System.ArgumentOutOfRangeException(
            nameof(chunkSize));

    return checked((long)System.Math.Floor(globalX / chunkSize));
}
~~~

**Lưu ý thêm:** tọa độ nguyên cực lớn yêu cầu cách lưu riêng, nhưng game thông thường chỉ cần xác định giới hạn ID/chunk có thể xảy ra. Khi chuyển chunk vào scene mới, tính **local position** bằng phép trừ global-origin trong double rồi ép sang float; tránh tạo một prefab ở thế giới float cách gốc hàng triệu unit rồi mới dịch nó về.

## 8. Thiết kế theo scene, prefab và tài nguyên

### 8.1. Scene streaming cần một giao thức thống nhất

Một hệ thống stream chunk đơn giản có thể thực hiện:

~~~text
Global player position (double / sector)
         │
         ├─ Xác định chunk cần nạp
         ├─ Nạp prefab/scene asset
         ├─ Tạo root chunk từ global - currentOrigin
         ├─ Đăng ký root với OriginCoordinator
         └─ Khi unload: hủy đăng ký và release asset handle
~~~

Tại thời điểm tải bất đồng bộ hoàn tất, **origin có thể đã đổi**. Vì thế, đừng tính local position ở thời điểm bắt đầu request rồi dùng lại nhiều giây sau. Hãy giữ **global position/ID**, và thực hiện `ToLocal` với **origin mới nhất ngay trước khi đặt prefab**. Nếu scene bị unload hoặc request bị hủy, tránh instantiate chunk không còn cần; cần cleanup tài nguyên theo API quản lý asset.

### 8.2. Tọa độ cần lưu vào save game

Không lưu một giá trị `Transform.position` như tọa độ tuyệt đối của bản đồ lớn nếu origin có thể đổi. Ví dụ cùng checkpoint global `(102000, 0, 0)`:

~~~text
Phiên A: origin = (100000, 0, 0)
         local = (2000, 0, 0)

Phiên B: origin = (102000, 0, 0)
         local = (0, 0, 0)
~~~

Nếu save `local`, hai phiên sẽ lưu hai tọa độ khác nhau cho một nơi. Save **global position** hoặc cặp `chunk ID + offset`, version schema và quy tắc quy đổi. Khi load, đặt origin hiện hành rồi chuyển global về local đúng vùng.

### 8.3. Multiplayer và nhiều camera

Không nhất thiết mọi người chơi/observer phải chia sẻ **cùng một origin local**:

- Server có thể giữ tọa độ global/sector và xác nhận tương tác ở độ chính xác phù hợp.
- Mỗi client có thể dùng origin cục bộ quanh nhân vật/camera của chính mình.
- Gói tin mạng nên có tọa độ/ID trong **hệ quy chiếu được thỏa thuận**, không gửi `Vector3` local mà thiếu thông tin origin tương ứng.
- Khi hai người chơi ở hai vùng rất xa nhau, một hệ origin chung cho cả hai có thể không đủ giữ cả hai gần gốc; cần thiết kế rendering/simulation theo vùng hoặc nhiều hệ quy chiếu.

Với split-screen hoặc nhiều camera cách nhau rất xa, “giữ camera A ở gốc” có thể làm camera B nhìn nội dung ở khoảng cách rất xa. Đây là bài toán kiến trúc lớn hơn một script floating origin.

## 9. Kiểm thử, ngưỡng và tiêu chí chấp nhận

### 9.1. Ba phép thử có ích nhất

1. **Thử chuyển động nhỏ tại nhiều khoảng cách:** cho cùng prefab đi quãng nhỏ với cùng tốc độ ở `x=0`, `x=10.000`, `x=100.000` và `x=1.000.000`. So sánh bước dịch quan sát được với bảng ULP, đo jitter camera/video hoặc log vị trí có độ phân giải đủ.
2. **Thử trước/sau rebase:** đo khoảng cách tương đối Player–Camera và Player–Ground ngay trước/sau shift; chúng phải gần như không đổi trong sai số chấp nhận, không có dịch chuyển vật lý thực tế.
3. **Thử hệ thống xung quanh:** cho Rigidbody đang chuyển động, trigger, raycast, particle world-space, audio emitter, camera follow và chunk mới load cùng tồn tại vào thời điểm shift; kiểm tra lỗi từng nhóm.

### 9.2. Checklist đo sau mỗi lần shift

| Chỉ số | Cách đo / mục tiêu |
| --- | --- |
| `focus.position.magnitude` | Phải trở về vùng gần gốc theo thiết kế; không liên tục tăng tới hàng triệu unit. |
| Global position trước/sau | Chênh lệch trong ngưỡng sai số số học đã quy định; không mất checkpoint hoặc đổi vùng đột ngột. |
| Khoảng cách tương đối Player–Camera | Giữ ổn định trong ngưỡng, không nhảy camera/follow offset. |
| Vận tốc Rigidbody | Không bị cộng “vận tốc giả” do dịch chuyển gốc; không phát sinh contact lực bất thường. |
| Raycast/collider | Kết quả tương đương khi chưa shift, đã đồng bộ physics đúng thời điểm. |
| Hiệu ứng world-space | Không để lại trail/particle lơ lửng ở tọa độ cũ; không nhảy texture hoặc motion vector. |
| Chunk mới tải và vừa unload | Đặt đúng local theo origin mới; không bị dịch hai lần hay quên đăng ký. |
| CPU/GC tại frame shift | Chi phí dịch hàng nghìn object không tạo hitch vượt ngân sách FPS. |

Ngưỡng “chấp nhận” cần dựa trên thể loại game và thiết bị; ví dụ một game bắn súng góc nhìn gần yêu cầu cao hơn game bản đồ chiến thuật nhìn xa. Không ấn định ngưỡng `1500` của ví dụ thành chuẩn Unity áp dụng cho mọi dự án.

### 9.3. Theo dõi tính bất biến của global position

Đối với một object có `GlobalPoint globalBefore = GetGlobal(localBefore)`, sau khi shift hãy tính `globalAfter = GetGlobal(localAfter)`. Kiểm tra:

\[
\lVert\text{globalAfter} - \text{globalBefore}\rVert
\le \varepsilon
\]

với `ε` là ngưỡng kiểm thử phù hợp (ví dụ nhỏ hơn một phần đáng kể kích thước collider nhỏ nhất). Không dùng phép so sánh `==` của float/double để xác nhận phép toán hình học có sai số; chọn **ngưỡng trên khoảng cách có đơn vị rõ**.

## 10. Lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Sửa thế nào |
| --- | --- | --- |
| Chuyển toàn bộ gameplay sang `double` nhưng vẫn gửi tọa độ rất lớn vào `Transform.position` | Unity vẫn lượng tử hóa float; rung hình còn nguyên. | Tính local bằng double trước, chỉ gửi tọa độ nhỏ tới Unity. |
| Dịch parent `WorldRoot.position -= shift` mãi mà không kiểm soát giá trị world/local | Parent âm rất lớn, child dương rất lớn, mất chính xác trong hierarchy. | Dịch/định vị lại các root hoặc chunk gần gốc; lưu global origin riêng. |
| Chỉ dịch player, không dịch camera và nền | Góc nhìn/va chạm bị nhảy thực tế. | Rebase đồng nhất các đối tượng thuộc cùng hệ quy chiếu. |
| Dịch cả root và từng child cùng lúc | Object bị dịch hai lần. | Registry có một chủ sở hữu cho mỗi subtree. |
| Dịch Transform rồi raycast ngay | Physics có thể chưa đồng bộ collider. | `Physics.SyncTransforms`/`Physics2D.SyncTransforms` khi cần, không lạm dụng. |
| Quên particle/VFX/TrailRenderer | Hiệu ứng để lại dấu vết ở tọa độ trước shift. | Rebase/reset dữ liệu world-space của từng hệ thống. |
| Load chunk ở local position đã tính từ vài giây trước | Origin đã đổi, chunk xuất hiện sai nơi. | Giữ global, tính `ToLocal` lúc instantiate/bind. |
| Lưu tọa độ local trong save/network | Load lại/remote client xuất hiện sai vị trí. | Lưu global/sector và chuyển đổi ở ranh giới. |
| Áp một ngưỡng origin nhỏ quá | Rebase liên tục, tốn CPU và gây hitch. | Đo ULP và ngân sách frame để chọn ngưỡng phù hợp. |
| Áp ngưỡng quá lớn | Camera/physics rung trước khi rebase. | Hạ ngưỡng hoặc dùng mô hình chunk/relative phù hợp. |
| Xem `Mathf.Approximately` là giải pháp precision | Không khôi phục các chữ số đã mất. | Giải quyết biểu diễn tọa độ và phép toán trước khi so sánh. |

---

## 11. Bài thực hành: đường chạy dài 120 km

### Bối cảnh

Game 3D có nhân vật điều khiển phương tiện đi trên đường dài **120 km**. Nhóm thiết kế quy ước **1 Unity unit = 1 m**. Camera theo sau xe, có Rigidbody, Collider, đèn đường, bụi từ Particle System (một số hạt ở World Space) và âm thanh môi trường. Các khúc đường được tải theo **chunk dài 1.000 m**. Người chơi có thể lưu game tại checkpoint.

Thông số cho bài:

- Vùng cần camera và physics ổn định quanh xe có bán kính khoảng **200 m**.
- Test rebase khi xe ở quá **1.500 m** tính từ gốc Unity hiện tại.
- Một số điểm kiểm thử toàn cục: **0 m, 10.000 m, 100.000 m, 120.000 m** theo trục X.
- Có tối đa 12 chunk gần xe được giữ trong bộ nhớ; chunk ở xa được tải/unload theo vùng.
- Không có số đo giật hình hoặc FPS được cung cấp; các số đó phải được thu từ Unity Editor và thiết bị test.

**Nhiệm vụ:**

1. Tính ULP xấp xỉ cho `x=10.000` và `x=100.000` bằng công thức/bảng ở mục 1; giải thích vì sao điều khiển tinh có thể khác nhau.
2. Đề xuất kiểu lưu tọa độ global và định nghĩa phép chuyển `global ↔ Unity-local`.
3. Thiết kế một `OriginCoordinator` chỉ rebase khi vượt ngưỡng, và chỉ rõ **các root nào phải dịch**. Không dịch hai lần một GameObject.
4. Nêu cách giữ vận tốc Rigidbody và vị trí tương đối Camera–Car, cùng cách kiểm tra `Physics.SyncTransforms` nếu có raycast ngay sau shift.
5. Xử lý hạt bụi World Space và một TrailRenderer sao cho không để lại dấu vết ở gốc cũ.
6. Cho xe đi từ chunk 99 sang chunk 100 tại vị trí `99.999 m → 100.001 m`; kiểm tra quy đổi ID chunk và vị trí local, kể cả khi rebase diễn ra đúng lúc chunk được tải xong.
7. Lưu checkpoint ở `globalX = 100.000 m`, thoát Play rồi nạp lại. Chứng minh vị trí toàn cục không phụ thuộc origin hiện hành.
8. Tạo bảng thử **trước/sau shift**: vị trí global, Unity-local, khoảng cách Camera–Car, hit raycast xuống đất và thời gian xử lý frame shift.
9. Thử trên build thiết bị đích, xác định FPS/p95 frame time và số lần shift; nếu có hitch, xem chi phí cập nhật nhiều root và các hệ thống được thông báo.

### Gợi ý tự đối chiếu

- ULP tại `10.000` xấp xỉ **0,0009766 m**, tại `100.000` xấp xỉ **0,0078125 m** với quy ước unit của bài.
- Vị trí toàn cục của xe tại `100.000 m` không thay đổi dù local position được rebase thành một giá trị nhỏ.
- Tính `(global - origin)` trong double **trước** khi cast sang `Vector3`.
- Camera/Car/collider, hiệu ứng và chunk cùng được cập nhật nhất quán; không chỉ chỉnh một Transform.
- `Physics.SyncTransforms` được gọi khi cần truy vấn physics ngay sau cập nhật Transform, không được xem là cách chữa mọi lỗi Rigidbody.
- Chunk đang tải khi origin đổi dùng **origin mới nhất lúc được đặt vào scene**.
- Checkpoint được lưu bằng global position hoặc chunk ID/offset, không phụ thuộc `Transform.position` nhất thời.
- Các con số latency/hitch trong báo cáo là **kết quả đo**, không phải số giả định tự bịa.
- Ngưỡng 1.500 m được đánh giá bằng dữ liệu thực tế; không mặc định phù hợp cho mọi game.

## 12. Kết luận

Khi một thế giới Unity phát triển quá xa gốc, nguyên nhân căn bản của nhiều lỗi rung và lệch vị trí là **độ phân giải hữu hạn của `float`**. Tăng FPS, chuyển mọi phép tính sang `double` hoặc thay đổi `Mathf.Approximately` không tự giải quyết vấn đề nếu vị trí cuối cùng đưa vào `Transform` vẫn rất lớn.

Giải pháp thực dụng là phân tách **global position có độ chính xác cao** khỏi **Unity-local position gần gốc**, dùng **origin rebasing** có một chủ sở hữu rõ ràng, tích hợp physics/camera/VFX/streaming, và giữ global/sector ID cho save hoặc network. Mọi quyết định về ngưỡng rebase, cách đồng bộ và chất lượng phải dựa trên **đo đạc ở quy mô thật, trên thiết bị đích**.

## Tài liệu tham khảo

1. Unity, [Transform.position](https://docs.unity3d.com/ScriptReference/Transform-position.html): giá trị vị trí trong world space.
2. Unity, [Vector3](https://docs.unity3d.com/ScriptReference/Vector3.html): tọa độ ba chiều và các phép toán Vector3.
3. Unity, [Physics.SyncTransforms](https://docs.unity3d.com/ScriptReference/Physics.SyncTransforms.html): áp dụng thay đổi Transform vào Physics.
4. Unity, [Physics2D.SyncTransforms](https://docs.unity3d.com/ScriptReference/Physics2D.SyncTransforms.html): đồng bộ collider/Rigidbody2D khi cần.
5. Unity, [Optimize transform value syncing](https://docs.unity3d.com/Manual/physics-optimization-cpu-transform-sync.html): lý do không bật Auto Sync mọi lúc, các phép raycast sau khi thay Transform.
6. Unity, [Rigidbody interpolation](https://docs.unity3d.com/Manual/rigidbody-interpolation.html): hạn chế rung do sự khác biệt giữa physics timestep và render.
7. Unity, [ParticleSystem.MainModule.simulationSpace](https://docs.unity3d.com/ScriptReference/ParticleSystem.MainModule-simulationSpace.html): phân biệt Local/World/custom simulation space.
8. Unity, [SceneManager.GetSceneAt](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.GetSceneAt.html) và [Scene.GetRootGameObjects](https://docs.unity3d.com/ScriptReference/SceneManagement.Scene.GetRootGameObjects.html): quản lý root khi scene additive được nạp.
9. Microsoft, [System.Single](https://learn.microsoft.com/en-us/dotnet/api/system.single): độ chính xác và cách biểu diễn số thực 32 bit.
10. Microsoft, [System.Double](https://learn.microsoft.com/en-us/dotnet/api/system.double): số thực 64 bit và giới hạn biểu diễn.
11. Unity Discussions, [Floating Origin in large worlds](https://discussions.unity.com/t/addressing-the-floating-origin-issue-in-large-worlds/923943): trao đổi thực tế về giới hạn precision và những lựa chọn kiến trúc; dùng như tham khảo cộng đồng, **không phải cam kết hỗ trợ chính thức** của một phiên bản Unity.

> Các ví dụ là khung tư duy và bản demo. Với project có nhiều Rigidbody động, NavMesh, Cinemachine, VFX Graph, Netcode hoặc scene streaming phức tạp, phải kiểm thử và triển khai adapter theo đúng phiên bản Unity/package; vòng Content QA chuyên môn sẽ được thực hiện riêng ở STEP 6.
