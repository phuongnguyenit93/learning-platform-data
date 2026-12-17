# Gieo cây theo hạt giống cố định và chừa khoảng trống cho lối đi cùng điểm hồi sinh

> **Chương:** Địa hình và tải vùng chơi  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; viết hành vi C# với MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **gieo cây xác định** (*deterministic placement*) và lý do không nên phụ thuộc vào thứ tự tải chunk, số lần gọi `UnityEngine.Random` hoặc trạng thái frame.
2. Chia thế giới thành **ô lưới tọa độ toàn cục**, sinh một ứng viên cây từ `worldSeed` và tọa độ ô để khi tải lại đúng vùng sẽ có cùng cây.
3. Tính **hành lang không trồng cây** theo khoảng cách từ tâm cây đến *đoạn thẳng của lối đi*, đồng thời bảo vệ **đĩa an toàn quanh điểm hồi sinh** bằng bán kính cây và khoảng đệm.
4. Đặt cây lên `Terrain` theo **độ cao và độ dốc**, đồng thời tránh cây nằm ngoài tile, trên mặt đường, sát điểm hồi sinh hoặc tạo chướng ngại không đi qua được.
5. Phân biệt lựa chọn **prefab cây GameObject** với **TreeInstance của Unity Terrain**, cân nhắc LOD, collider, bộ nhớ và streaming.
6. Viết ví dụ C# gồm dữ liệu vùng cấm, hàm sinh ứng viên thuần và MonoBehaviour quản lý cây theo tile; kiểm thử seed, ranh giới chunk, khoảng cách và phép lọc bằng NUnit.
7. Đo kết quả bằng **bản đồ debug, kiểm tra đường đi thực tế, tải/nhả nhiều chunk** và Profiler trên thiết bị đích, không chỉ nhìn một screenshot đẹp.

## 1. Bài toán: cây phải ngẫu nhiên về hình thức nhưng ổn định về kết quả

Giả sử thế giới Unity có nhiều **terrain tile/chunk**. Khi nhân vật đi xa, game dỡ tile phía sau và tải tile phía trước. Nếu mỗi lần `Start()` lại gọi `Random.Range` không kiểm soát, các cây có thể đổi chỗ, chặn lối đi hoặc xuất hiện ngay tại điểm người chơi hồi sinh. Khi người chơi quay lại một vùng, họ trông đợi **cùng bố cục đã thấy**, trừ khi gameplay có lý do làm cây thay đổi.

**Đầu vào nên quyết định kết quả:** bộ `(worldSeed, thuật toán gieo cây, tọa độ ô thế giới, dữ liệu đường đi/điểm hồi sinh, địa hình, tham số vùng trồng)` phải dẫn đến **cùng danh sách vị trí hợp lệ**. Không phụ thuộc tile A được tải trước hay sau tile B.

```mermaid
flowchart TD
    A[worldSeed + cellX/cellZ] --> B[Hash xác định từng ô]
    B --> C[Ứng viên XZ + xác suất xuất hiện]
    C --> D{Trong bounds chunk hiện tại?}
    D -->|Không| X[Bỏ qua ứng viên]
    D -->|Có| E{Giao hành lang đường đi hoặc vùng hồi sinh?}
    E -->|Có| X
    E -->|Không| F{Địa hình hợp lệ: slope, cao độ, nước?}
    F -->|Không| X
    F -->|Có| G[Đặt prefab/TreeInstance và gắn ID ô]
    G --> H[Quản lý vòng đời theo chunk]
```

### Tách ba loại dữ liệu

| Loại | Ví dụ | Nơi quyết định |
| --- | --- | --- |
| **Nguồn tạo cây** | `worldSeed`, kích thước ô, jitter, mật độ, phiên bản thuật toán. | Cấu hình thế giới; không đổi tùy tiện giữa các lần load. |
| **Ràng buộc bố trí** | Đường đi, vị trí hồi sinh, bán kính cây, mặt nước, độ dốc, khu xây dựng. | Dữ liệu thiết kế toàn cục hoặc vùng, phải có trước khi gieo. |
| **Trạng thái gameplay** | Cây đã chặt, đang cháy, đã loot, công trình mới đặt lên ô. | Save theo ID cây/ô hoặc server authority; **không** được giải quyết chỉ bằng seed. |

Một hạt giống cố định tạo lại **bố cục ban đầu**, chứ không tự lưu việc người chơi đã chặt cây. Nếu cây được khai thác, cần lưu thêm **danh sách cây đã thay đổi** để áp vào bố cục xác định sau khi tải chunk.

## 2. Vì sao không gọi `Random.InitState(seed)` trong `OnEnable` của từng chunk?

Hãy tưởng tượng mỗi chunk gọi:

```csharp
// Ví dụ KHÔNG NÊN dùng làm thiết kế streaming toàn thế giới:
UnityEngine.Random.InitState(worldSeed);
float x = UnityEngine.Random.Range(0f, 64f);
float z = UnityEngine.Random.Range(0f, 64f);
```

Vấn đề là chunk nào cũng có thể sinh cùng tọa độ cục bộ; kết quả thực tế dễ đổi khi thêm/bớt một lời gọi random, thứ tự load chunk thay đổi hoặc một hệ thống khác dùng chung `UnityEngine.Random.state`. Dù kết quả có thể lặp lại cho một chuỗi thao tác nhất định, đó **không phải hợp đồng xác định theo vị trí thế giới**.

### Giải pháp: hàm giả ngẫu nhiên không có trạng thái toàn cục

Với mỗi ô lưới toàn cục `(cellX, cellZ)`, sinh:

```text
H = Hash(worldSeed, cellX, cellZ, streamId)
0 <= u = Float01(H) < 1

candidateX = (cellX + 0.5) * cellSize + jitterX
candidateZ = (cellZ + 0.5) * cellSize + jitterZ
```

Mỗi giá trị có một `streamId` khác nhau: một luồng cho quyết định có cây, hai luồng cho jitter X/Z, một luồng cho góc quay. **Thêm một phép lấy góc quay** không làm đổi vị trí cây đã sinh từ stream khác.

Không dùng `GetHashCode()` trên chuỗi hoặc đối tượng làm seed lưu trữ xuyên phiên; các runtime/phiên bản có thể dùng cách hash khác nhau. Ví dụ ở mục 4 dùng phép băm **trên số nguyên 32-bit** với hằng số rõ ràng, không cần `UnityEngine.Random`.

### Lưới thưa và bảo đảm khoảng cách tối thiểu

Mỗi ô có **tối đa một ứng viên cây**. Nếu cạnh ô là `S` và tâm cây dịch ngẫu nhiên trong khoảng `[-jS, +jS]` trên mỗi trục với `0 <= j <= 0,25`, thì hai tâm thuộc hai ô kề nhau có khoảng cách ít nhất theo một trục:

\[
d_{\min} \geq S - 2jS = S(1-2j).
\]

Ví dụ chọn `S = 8 m`, `j = 0,2`: **khoảng cách tâm cây tối thiểu là 4,8 m**. Đây là cận dưới hình học từ jittered grid, không phải một thuật toán Poisson-disk tổng quát; phân bố có thể nhìn ra hàng lưới khi mật độ cao. Nếu mỗi cây cần ít nhất 5 m giữa các tâm, **bộ tham số 8 m/0,2 chưa bảo đảm yêu cầu đó**: giảm jitter hoặc tăng cạnh ô.

Vì tọa độ ô được tính từ **world XZ**, ranh giới giữa hai chunk không làm sinh ra hai cây khác nhau ở cùng một vị trí. Ví dụ tile `[0,64) × [0,64)` và tile `[64,128) × [0,64)` dùng quy ước **biên trái/dưới bao gồm, biên phải/trên loại trừ**.

### Các quy tắc xác định cần giữ

- `worldSeed` không được đổi giữa các lần mở cùng world/save.
- Dùng **world coordinates ổn định**, không băm từ vị trí local đã dịch bởi floating origin mà quên offset toàn cục.
- Không gọi RNG theo thứ tự duyệt chunk để quyết định nội dung; băm từng tọa độ ô.
- Cùng `worldSeed` nhưng đổi `cellSize`, thuật toán hash, `density` hoặc dữ liệu cấm trồng cây sẽ tạo **bố cục khác**. Lưu **phiên bản thuật toán và dữ liệu thiết kế** vào metadata/save.
- Nếu cần kết quả bit-for-bit giống nhau trên nhiều runtime, tránh dùng các phép toán float dễ khác tại ranh giới và cân nhắc **tọa độ nguyên/fixed-point hoặc authority của server**. Ví dụ float trong bài nhắm tới bố cục ổn định trong cùng project/cấu hình, không tuyên bố tái lập tuyệt đối trên mọi nền tảng.

## 3. Chừa lối đi và vòng an toàn quanh điểm hồi sinh

Một cây có thân nhỏ nhưng tán rộng, collider hoặc các nhánh vươn ra đường. Vì vậy chỉ cấm **tâm cây nằm trên tim đường** là chưa đủ. Cần tính khoảng đệm gồm *nửa bề rộng lối đi*, *bán kính chiếm chỗ của cây* và *phần dự phòng cho người chơi/NPC*.

### Lối đi là một polyline thế giới

Cho các điểm world-space `P0, P1, ..., Pn` tạo các đoạn `Pi → Pi+1`. Với vị trí ứng viên `Q` trên mặt phẳng XZ:

\[
t=\operatorname{clamp}\left(\frac{(Q-A)\cdot(B-A)}{\lVert B-A\rVert^2},0,1\right),
\quad N=A+t(B-A),\quad d(Q,\overline{AB})=\lVert Q-N\rVert.
\]

Với đoạn suy biến `A=B`, lấy khoảng cách đến điểm A. Khoảng cách đến **polyline** là **nhỏ nhất** trong các khoảng cách đến từng đoạn.

Một ứng viên bị loại nếu:

\[
d_{\text{road}} \leq \text{roadHalfWidth}+\text{treeFootprintRadius}+\text{safetyMargin}.
\]

`treeFootprintRadius` đại diện cho bán kính vùng phải chừa cho thân/collider/tán tùy thiết kế; không tự đồng nhất nó với kích thước mesh visual. Một cây cao có tán rộng có thể cần clearance lớn hơn bán kính thân, nhất là khi camera/người chơi cần tầm nhìn sạch.

### Điểm hồi sinh là đĩa an toàn

Mỗi điểm hồi sinh có tâm `S` và bán kính khu vực trống `spawnRadius`. Loại cây nếu:

\[
\lVert Q-S\rVert \leq \text{spawnRadius}+\text{treeFootprintRadius}+\text{safetyMargin}.
\]

Vùng này phải đủ cho **vị trí spawn, capsule người chơi, hướng di chuyển vài bước đầu và camera**, không chỉ để cây không chồng đúng tọa độ spawn. Đối với những vùng chật, có thể dùng polygon, capsule hoặc nhiều đĩa để mô tả lối thoát thay vì một hình tròn duy nhất.

### Ví dụ hình học

Cho đường thẳng từ `(0,32)` đến `(192,32)` (tọa độ **XZ**), `roadHalfWidth = 2 m`, `treeFootprintRadius = 1 m`, `safetyMargin = 0,5 m`. Tâm cây phải cách tim đường **lớn hơn 3,5 m**.

Cho điểm hồi sinh ở `(96,12)` với `spawnRadius = 6 m`. Tâm cây phải cách điểm này **lớn hơn 7,5 m**. Khi hai vùng cấm chồng nhau, điều kiện vẫn là **chỉ nhận cây nếu qua cả hai**, không trừ diện tích hay nhân đôi bán kính theo cảm tính.

| Ứng viên XZ | Khoảng cách đường | Khoảng cách điểm hồi sinh | Quyết định theo hình học |
| --- | ---: | ---: | --- |
| `(96,35)` | `3 m` | `23 m` | **Loại** vì gần đường (`3 <= 3,5`). |
| `(100,14)` | `18 m` | `sqrt(20) ≈ 4,47 m` | **Loại** vì gần điểm hồi sinh (`4,47 <= 7,5`). |
| `(96,24)` | `8 m` | `12 m` | **Đạt hai khoảng cách**, còn phải kiểm tra địa hình/mật độ. |
| `(10,10)` | `22 m` | `sqrt(86²+2²) ≈ 86,02 m` | **Đạt hai khoảng cách**, còn điều kiện khác. |

Các điểm trên là **tọa độ minh họa để kiểm tra công thức**, không khẳng định bộ gieo cây sẽ sinh đúng các điểm ấy. Việc quyết định có cây còn phụ thuộc `worldSeed`, hash, density, độ dốc, vị trí tile và các quy tắc khác.

## 4. Biểu diễn lối đi và vùng hồi sinh trong dữ liệu chung

Trong thế giới streaming, một đoạn đường đi có thể chạy xuyên ba chunk. Nếu mỗi chunk chỉ lấy đường từ những GameObject **đang được tải**, kết quả sẽ đổi khi tile láng giềng bị dỡ: cây có thể mọc lên một bên lối đi do thiếu một đoạn polyline. Giải pháp đơn giản là giữ **dữ liệu đường và điểm hồi sinh theo tọa độ thế giới ổn định**, có thể truy cập trước khi tạo cây của bất kỳ chunk nào.

Ví dụ dưới đây dùng `ScriptableObject`; trong production có thể thay bằng dữ liệu quy hoạch theo world, manifest/streamed metadata hoặc hệ thống phân vùng không gian, miễn là truy vấn đủ tất cả vùng cấm có ảnh hưởng tới chunk đang tạo. **Đừng bắt đầu gieo cây trước khi metadata vùng cấm đã sẵn sàng.**

### `TreeExclusionMap.cs`

```csharp
using System;
using UnityEngine;

[Serializable]
public sealed class TreeRoad
{
    // Các điểm WORLD XZ theo thứ tự, không phải local tile XZ.
    public Vector2[] pointsXZ = new Vector2[0];
    [Min(0f)] public float halfWidth = 2f;
}

[Serializable]
public struct TreeRespawnZone
{
    public Vector2 centerXZ;
    [Min(0f)] public float radius;
}

[CreateAssetMenu(menuName = "World/Tree Exclusion Map")]
public sealed class TreeExclusionMap : ScriptableObject
{
    [SerializeField] private TreeRoad[] roads =
        new TreeRoad[0];
    [SerializeField] private TreeRespawnZone[] respawns =
        new TreeRespawnZone[0];

    public bool IsBlocked(
        Vector2 pointXZ, float treeRadius, float safetyMargin)
    {
        float clearance =
            Mathf.Max(0f, treeRadius) +
            Mathf.Max(0f, safetyMargin);

        if (roads != null)
        {
            foreach (TreeRoad road in roads)
            {
                if (road == null || road.pointsXZ == null ||
                    road.pointsXZ.Length < 2)
                    continue;

                for (int i = 0; i < road.pointsXZ.Length - 1; i++)
                {
                    if (BlocksRoadSegment(
                            pointXZ, road.pointsXZ[i],
                            road.pointsXZ[i + 1],
                            road.halfWidth, clearance))
                        return true;
                }
            }
        }

        if (respawns != null)
        {
            foreach (TreeRespawnZone zone in respawns)
            {
                if (BlocksRespawn(
                        pointXZ, zone.centerXZ,
                        zone.radius, clearance))
                    return true;
            }
        }

        return false;
    }

    public static bool BlocksRoadSegment(
        Vector2 point, Vector2 a, Vector2 b,
        float roadHalfWidth, float clearance)
    {
        float r = Mathf.Max(0f, roadHalfWidth) +
                  Mathf.Max(0f, clearance);
        return DistanceSquaredToSegment(point, a, b) <= r * r;
    }

    public static bool BlocksRespawn(
        Vector2 point, Vector2 spawnCenter,
        float spawnRadius, float clearance)
    {
        float r = Mathf.Max(0f, spawnRadius) +
                  Mathf.Max(0f, clearance);
        return (point - spawnCenter).sqrMagnitude <= r * r;
    }

    public static float DistanceSquaredToSegment(
        Vector2 point, Vector2 a, Vector2 b)
    {
        Vector2 direction = b - a;
        float lengthSq = direction.sqrMagnitude;

        if (lengthSq <= 0.000001f)
            return (point - a).sqrMagnitude;

        float t = Mathf.Clamp01(
            Vector2.Dot(point - a, direction) / lengthSq);
        Vector2 nearest = a + t * direction;
        return (point - nearest).sqrMagnitude;
    }
}
```

### Tạo asset dữ liệu trong Unity Editor

1. Chọn **Assets > Create > World > Tree Exclusion Map**.
2. Nhập từng road bằng ít nhất **hai điểm XZ**, kèm `halfWidth` bằng **nửa bề rộng cần đi thông thoáng của đường trước khi cộng bán kính cây và safety margin**.
3. Nhập mỗi điểm hồi sinh bằng `centerXZ` và `radius` theo kích thước thực của khu có thể spawn/di chuyển; chuyển vị trí transform `(x,y,z)` thành `Vector2(x,z)`.
4. Gán cùng asset vào các chunk cùng world, hoặc cấp qua dịch vụ dữ liệu vùng có version; **không** sửa asset dùng chung trong lúc runtime như một cách lưu tiến trình gameplay.
5. Vẽ Gizmos/debug overlay của đường, tâm spawn và ranh giới clearance để người làm level kiểm tra trực quan; không bắt người làm level đo bằng mắt.

Ở ví dụ này một đường là tập **đoạn thẳng**; curve/spline phải được sample thành đủ đoạn trước khi kiểm tra, hoặc sử dụng phép khoảng cách chuyên dụng cho spline. Khi road uốn khúc mạnh nhưng sample quá thưa, cây có thể lọt vào chỗ đáng ra phải chừa. Nếu bản đồ có đường giao nhau, chỉ cần cho mỗi đoạn đường được xét; logic `IsBlocked` áp dụng **hợp của các vùng cấm**.

**Đặc biệt với streaming:** nếu một đường đi dài vượt quá chunk hiện tại, hệ thống cấp dữ liệu phải cung cấp **các đoạn có vùng ảnh hưởng giao với chunk**, kể cả đoạn có hai đầu mút nằm ngoài tile. Không có dữ liệu đủ thì nên trì hoãn gieo cây, không được diễn giải `road == null` thành “đã xác nhận không có đường”.

## 5. Sinh ứng viên cây theo tọa độ ô thế giới, không theo thứ tự load

Lớp sau **không** tạo GameObject, không truy cập Terrain và **không dùng UnityEngine.Random**. Nó chỉ trả về một ứng viên mỗi ô đủ điều kiện xác suất, kèm **ID ô toàn cục**. Cùng seed + tham số + world rectangle luôn duyệt các ô theo quy tắc rõ ràng.

### `DeterministicTreeLayout.cs`

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public readonly struct TreeCellCandidate
{
    public readonly int cellX;
    public readonly int cellZ;
    public readonly Vector2 worldXZ;

    public TreeCellCandidate(int x, int z, Vector2 pos)
    {
        cellX = x;
        cellZ = z;
        worldXZ = pos;
    }
}

public static class DeterministicTreeLayout
{
    // Trộn số nguyên 32-bit, không dựa vào string.GetHashCode.
    private static uint Hash(
        int seed, int x, int z, uint stream)
    {
        unchecked
        {
            uint h = 2166136261u;
            h = (h ^ (uint)seed) * 16777619u;
            h = (h ^ (uint)x) * 16777619u;
            h = (h ^ (uint)z) * 16777619u;
            h = (h ^ stream) * 16777619u;
            h ^= h >> 16;
            h *= 0x7feb352du;
            h ^= h >> 15;
            h *= 0x846ca68bu;
            h ^= h >> 16;
            return h;
        }
    }

    // Lấy 24 bit cao để tạo float trong khoảng [0, 1).
    private static float Unit(uint bits)
    {
        return (bits >> 8) * (1f / 16777216f);
    }

    public static float YawDegrees(
        int seed, int cellX, int cellZ)
    {
        return 360f * Unit(
            Hash(seed, cellX, cellZ, 0x44u));
    }

    public static List<TreeCellCandidate> Generate(
        Rect chunkWorldXZ, int worldSeed,
        float cellSize, float jitterFraction,
        float treeProbability)
    {
        if (float.IsNaN(cellSize) ||
            float.IsInfinity(cellSize) || cellSize <= 0f)
            throw new ArgumentOutOfRangeException(
                nameof(cellSize));

        var result = new List<TreeCellCandidate>();
        if (chunkWorldXZ.width <= 0f ||
            chunkWorldXZ.height <= 0f)
            return result;

        float jitter =
            Mathf.Clamp(jitterFraction, 0f, 0.25f) *
            cellSize;
        float probability =
            Mathf.Clamp01(treeProbability);

        // Thêm 1 ô ở mỗi phía để bắt cả ứng viên jitter
        // từ một ô liền kề vượt qua biên chunk.
        int firstX = Mathf.FloorToInt(
            chunkWorldXZ.xMin / cellSize) - 1;
        int lastX = Mathf.CeilToInt(
            chunkWorldXZ.xMax / cellSize) + 1;
        int firstZ = Mathf.FloorToInt(
            chunkWorldXZ.yMin / cellSize) - 1;
        int lastZ = Mathf.CeilToInt(
            chunkWorldXZ.yMax / cellSize) + 1;

        for (int cx = firstX; cx <= lastX; cx++)
        {
            for (int cz = firstZ; cz <= lastZ; cz++)
            {
                // Luồng xác suất, jitterX, jitterZ độc lập.
                if (Unit(Hash(worldSeed, cx, cz, 0x11u))
                    >= probability)
                    continue;

                float offsetX =
                    (2f * Unit(Hash(
                        worldSeed, cx, cz, 0x22u)) - 1f)
                    * jitter;
                float offsetZ =
                    (2f * Unit(Hash(
                        worldSeed, cx, cz, 0x33u)) - 1f)
                    * jitter;

                Vector2 pos = new Vector2(
                    (cx + 0.5f) * cellSize + offsetX,
                    (cz + 0.5f) * cellSize + offsetZ);

                // Hợp đồng biên nửa mở: mỗi cây chỉ
                // thuộc đúng MỘT chunk trong phân hoạch.
                if (pos.x < chunkWorldXZ.xMin ||
                    pos.x >= chunkWorldXZ.xMax ||
                    pos.y < chunkWorldXZ.yMin ||
                    pos.y >= chunkWorldXZ.yMax)
                    continue;

                result.Add(
                    new TreeCellCandidate(cx, cz, pos));
            }
        }

        return result;
    }
}
```

### Các tính chất và giới hạn

- **Tách ô toàn cục:** tile `[0,64)` và `[64,128)` gọi cùng `Generate` với `worldSeed` như nhau, kết quả mỗi ô được xác định bằng `cx,cz` và chỉ được gán cho chunk có rectangle chứa vị trí của nó.
- **Không tiêu thụ RNG toàn cục:** thay đổi thứ tự load các tile không đổi vị trí và góc quay của ô khác. `YawDegrees` dùng `stream=0x44`, không làm đổi vị trí.
- **Một cây mỗi ô** là cận trên. `treeProbability` điều chỉnh mật độ mong muốn nhưng **không bảo đảm đúng một số lượng cố định**, vì các ứng viên còn bị chặn bởi đường đi, điểm hồi sinh và địa hình.
- **Bảo đảm khoảng cách:** với `cellSize = 8 m` và `jitterFraction = 0,2`, tâm các ứng viên khác ô cách nhau ít nhất **4,8 m** trong mô hình lưới toàn cục, ngay cả khi ở hai chunk khác nhau.
- **Không tối ưu cho thế giới vô hạn bằng một vòng lớn:** `Generate` quét số ô tỷ lệ diện tích rectangle; chỉ gọi theo tile nhỏ, giới hạn phạm vi và ưu tiên sinh/bộ nhớ có ngân sách. Tại tọa độ thế giới rất lớn, phép nhân float có thể mất độ chính xác và chỉ số ô nguyên có thể tràn; dùng tọa độ nguyên/64-bit/fixed-point và streaming origin management khi game thực sự cần thế giới cực lớn.
- **Ổn định theo thuật toán:** các hằng số hash là một phần của “generator version”. Nếu đổi hash, cell size hoặc jitter, **cùng seed không còn đồng nghĩa cùng thế giới**. Không tự ghi đè save của người chơi cũ bằng layout mới.

## 6. Đặt ứng viên lên Terrain và quản lý cây theo vòng đời chunk

Ứng viên ở mục 5 mới có `XZ`. Một cây hợp lệ còn cần vị trí **Y theo Terrain**, **độ dốc phù hợp** và không va chạm các vùng cấm đã quy hoạch. Trong Unity Terrain, tọa độ cho các truy vấn độ dốc thường được chuẩn hóa về khoảng `[0,1]` trên tile; đừng nhầm world XZ với normalized XZ.

### Quy trình cho một ứng viên

1. Dữ liệu `Terrain` đang tải có vị trí world `terrainOrigin` và kích thước `terrain.terrainData.size`.
2. Tính `normalizedX = (candidate.x - origin.x) / size.x`, `normalizedZ = (candidate.z - origin.z) / size.z`.
3. Kiểm tra `normalizedX/Z` thuộc tile; dùng `TerrainData.GetSteepness(normalizedX, normalizedZ)` để tránh cây trên vách quá dốc.
4. Lấy chiều cao bằng `Terrain.SampleHeight(worldPosition)` rồi quy đổi về **world Y** theo vị trí terrain. Với kiểu sử dụng Unity Terrain thông dụng, lấy `sampleHeight + terrain.GetPosition().y`; đối chiếu hành vi tại Unity version cụ thể trước khi vận hành sản xuất.
5. Trước khi instantiate, áp dụng `TreeExclusionMap.IsBlocked(worldXZ, treeFootprintRadius, safetyMargin)`.
6. Gán ID bền vững cho ứng viên từ **tọa độ ô** `(cellX,cellZ)` và generator version; nếu cây đã bị chặt trong save, **không spawn lại**.

### `TerrainTreeChunkSpawner.cs`

Ví dụ dùng **GameObject prefab** để dễ quan sát collider, tác động gameplay và lifecycle. Chạy ở **Play Mode**, gắn lên một GameObject thuộc scene chunk; cả `Terrain`, `TreeExclusionMap` và `treePrefab` phải được gán trong Inspector. Prefab nên có pivot ở chân cây, tỉ lệ được kiểm soát và collider phù hợp.

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class TerrainTreeChunkSpawner : MonoBehaviour
{
    [Header("Chunk")]
    [SerializeField] private Terrain terrain;
    [SerializeField] private TreeExclusionMap exclusionMap;
    [SerializeField] private GameObject treePrefab;

    [Header("Stable world layout")]
    [SerializeField] private int worldSeed = 12345;
    [SerializeField, Min(1f)] private float cellSize = 8f;
    [SerializeField, Range(0f, 0.25f)]
    private float jitterFraction = 0.2f;
    [SerializeField, Range(0f, 1f)]
    private float treeProbability = 0.75f;

    [Header("Clearance and terrain")]
    [SerializeField, Min(0f)]
    private float treeFootprintRadius = 1f;
    [SerializeField, Min(0f)]
    private float safetyMargin = 0.5f;
    [SerializeField, Range(0f, 70f)]
    private float maxSlopeDegrees = 28f;

    private readonly List<GameObject> spawnedTrees =
        new List<GameObject>();
    private bool generated;

    private void Start()
    {
        GenerateForLoadedChunk();
    }

    public void GenerateForLoadedChunk()
    {
        if (generated)
            return;

        // Không đoán "không có đường đi" khi chưa nạp metadata.
        if (terrain == null || terrain.terrainData == null ||
            exclusionMap == null || treePrefab == null)
        {
            Debug.LogError(
                "Chunk chưa đủ Terrain, map hoặc treePrefab.", this);
            return;
        }

        TerrainData data = terrain.terrainData;
        Vector3 origin = terrain.GetPosition();
        Vector3 size = data.size;
        if (size.x <= 0f || size.y <= 0f || size.z <= 0f)
            return;

        // Rect.y là world Z: toàn bộ generator làm việc trên XZ.
        var rect = new Rect(
            origin.x, origin.z, size.x, size.z);
        List<TreeCellCandidate> candidates =
            DeterministicTreeLayout.Generate(
                rect, worldSeed, cellSize,
                jitterFraction, treeProbability);

        foreach (TreeCellCandidate candidate in candidates)
        {
            Vector2 xz = candidate.worldXZ;

            if (exclusionMap.IsBlocked(
                    xz, treeFootprintRadius, safetyMargin))
                continue;

            float nx = (xz.x - origin.x) / size.x;
            float nz = (xz.y - origin.z) / size.z;
            if (nx < 0f || nx >= 1f ||
                nz < 0f || nz >= 1f)
                continue;

            float slope = data.GetSteepness(nx, nz);
            if (slope > maxSlopeDegrees)
                continue;

            var samplePoint =
                new Vector3(xz.x, origin.y, xz.y);
            float y = terrain.SampleHeight(samplePoint) +
                      origin.y;
            Vector3 worldPosition =
                new Vector3(xz.x, y, xz.y);

            float yaw = DeterministicTreeLayout.YawDegrees(
                worldSeed, candidate.cellX, candidate.cellZ);
            GameObject tree = Instantiate(
                treePrefab, worldPosition,
                Quaternion.Euler(0f, yaw, 0f),
                transform);

            tree.name =
                $"Tree_cell_{candidate.cellX}_{candidate.cellZ}";
            spawnedTrees.Add(tree);
        }

        generated = true;
    }

    private void OnDestroy()
    {
        // Tất cả cây được tạo là con của chunk spawner;
        // ghi rõ cleanup nếu manager sau này chuyển chúng
        // sang một owner khác.
        foreach (GameObject tree in spawnedTrees)
        {
            if (tree != null)
                Destroy(tree);
        }
        spawnedTrees.Clear();
    }
}
```

**Lưu ý về vòng đời:** phiên bản demo chỉ sinh một lần trong `Start`, không chạy mỗi `Update`. `generated` ngăn gọi trùng trong cùng instance; muốn **tạo lại** sau khi dữ liệu thiết kế thay đổi, phải dọn owner/nhả cây cũ theo một quy trình riêng (và áp lại save) thay vì đổi seed rồi bấm `GenerateForLoadedChunk` lần nữa. Trong workflow scene streaming, khi dỡ scene chunk, các cây con thuộc chunk cũng được dỡ; `OnDestroy` có tính minh họa cleanup, không thay thế quản lý instance/handle nếu chuyển sang Addressables/pooling.

### Những điều cần bổ sung cho game thực

- **Mặt nước/đường có cầu:** `Terrain.SampleHeight` chỉ theo địa hình, không biết cầu/mesh thủ công, sông/hồ hoặc navmesh area. Bổ sung **height/water masks, physics queries hoặc dữ liệu quy hoạch** để tránh cây xuất hiện dưới nước/đi xuyên công trình.
- **Vật cản động và prefab cây lớn:** khoảng cách tới đường chỉ kiểm tra tâm và bán kính đã khai báo. Nếu cây có collider bất thường, phải đo lại footprint từ asset; cây có tán rộng có thể che camera dù thân ngoài đường.
- **Sinh bất đồng bộ:** ví dụ instantiate tất cả trong một frame. Trên mobile/console, nên chia ngân sách theo frame, chạy job tính ứng viên khi thích hợp, pool instance và đo spike. Chỉ gọi các Unity API không thread-safe (như `Instantiate`, nhiều truy vấn Terrain) trên main thread theo quy định API cụ thể.
- **Không đọc save trạng thái cây:** mã tập trung vào **layout ban đầu**. Với hệ chặt cây, áp danh sách ID đã chặt **trước khi instantiate**, không lưu mỗi vị trí float làm định danh duy nhất.
- **Địa hình có offset Y hoặc floating origin:** ví dụ xử lý Y của `Terrain` đặt tĩnh. Nếu hệ world origin shifting, chuyển cả generator/XZ đường/spawn theo **tọa độ thế giới logic** và ánh xạ sang tọa độ Unity đang hiển thị.

## 7. Prefab GameObject hay TreeInstance của Unity Terrain?

Một khu rừng dày hàng nghìn cây **không nên mặc định** được biểu diễn bằng hàng nghìn GameObject riêng biệt ở mọi tile. Unity Terrain có hệ thống **Tree Prototypes/TreeInstances**, có thể render số lượng lớn cây theo cơ chế được engine tối ưu hơn cho từng nền tảng/phiên bản. Tuy nhiên **khả năng tương tác, collider, chặt cây, networking** thường cần kiến trúc bổ sung.

| Tiêu chí | GameObject prefab (mẫu mục 6) | `TerrainData` + `TreeInstance` |
| --- | --- | --- |
| Quan sát/điều chỉnh từng cây | Dễ truy cập `Transform`, component/MonoBehaviour. | Chủ yếu qua dữ liệu instance, prototype và API Terrain; không luôn có GameObject riêng. |
| Số lượng cây lớn | Chi phí GameObject, component, memory/physics có thể cao. | Thường phù hợp hơn cho cây trang trí số lượng lớn; cần đo thực tế. |
| Collider/tương tác chặt cây | Dễ có collider và script trên prefab. | Tùy thiết lập Terrain tree collider và workflow; thường cần hệ logic tương tác riêng. |
| Streaming | Owner là scene chunk hoặc pool. | TreeInstances gắn với `TerrainData` của tile; phải giữ đúng vòng đời TerrainData. |
| Phân bố xác định | Từ global cell XZ và worldSeed, như ví dụ. | Vẫn sinh **cùng ứng viên XZ**, sau đó đổi thành normalized instance positions. |
| LOD/GPU | Thiết lập LODGroup/instancing theo shader/prefab. | Dựa vào tree rendering/LOD của Terrain và giới hạn pipeline. |

### Nếu sử dụng `TreeInstance`

1. Khai báo `TreePrototype`/prototype index được hỗ trợ trong `TerrainData` của tile.
2. Chạy **cùng phép sinh ứng viên và vùng cấm** trước khi thêm instance.
3. Quy đổi world XZ về normalized XZ: `x = (worldX - terrainOrigin.x)/terrainSize.x`, `z = (worldZ - terrainOrigin.z)/terrainSize.z`; vị trí `TreeInstance` dùng normalized coordinates theo TerrainData. Thành phần Y cần theo quy ước normalized height/snap-to-heightmap của API được chọn.
4. Thêm vào danh sách instance thuộc **đúng TerrainData/tile**; dùng `TerrainData.SetTreeInstances` hoặc API phù hợp phiên bản theo cách **batch**, tránh cập nhật cả dữ liệu cây trên mỗi frame.
5. Nếu TerrainData asset **được chia sẻ giữa nhiều Terrain hoặc lưu trong project**, thao tác sửa dữ liệu runtime có thể ảnh hưởng những nơi dùng chung và trạng thái Editor. Cần dùng bản dữ liệu runtime/ownership riêng khi cần và bảo đảm không ghi thay đổi không mong muốn vào asset nguồn.
6. Trước khi phát hành, đo memory, draw calls, LOD và chi phí collider/interactions cho cấu hình TreeInstance so với prefab trên **thiết bị đích**.

Không đồng nhất “TreeInstance nhanh hơn” với “không mất chi phí”: nhiều prototype, shadow, wind animation, alpha overdraw và camera distance vẫn ảnh hưởng GPU. Khi người chơi chặt một cây Terrain, game cần một bản ghi ID và cách cập nhật instance tương ứng; **seed không tự biết cây đã bị loại khỏi gameplay**.

## 8. Kết nối với world streaming, lưu game và điều hướng

Một hệ streaming tốt không đặt cây ngay khi có tile heightmap mà còn thiếu **quy hoạch đường đi, vùng hồi sinh hoặc thông tin gameplay**. Hãy thiết kế các giai đoạn rõ ràng cho mỗi chunk.

```mermaid
flowchart TD
    A[Nhân vật tới gần vùng] --> B[Load terrain + dữ liệu quy hoạch]
    B --> C{Dữ liệu đường và spawn đã đủ?}
    C -->|Chưa| D[Chờ metadata hoặc báo vùng chưa sẵn sàng]
    C -->|Đủ| E[Generate ứng viên theo global cells]
    E --> F[Lọc vùng cấm, height, slope, water]
    F --> G[Áp trạng thái đã chặt cây từ save/server]
    G --> H[Tạo cây, collider, LOD theo ngân sách]
    H --> I[Kiểm tra đường đi và vị trí spawn]
    I --> J[Đánh dấu chunk có thể sử dụng]
    J --> K[Người chơi rời xa vùng]
    K --> L[Nhả instances/handles theo owner, giữ dữ liệu save]
```

### Tại sao phải gắn ID toàn cục cho cây?

Ví dụ cây được chọn từ ô `(-2,17)` với `worldSeed=2026`, generator version `3`. Có thể đặt khóa logic:

```text
worldId=world-07
generatorVersion=3
cellX=-2
cellZ=17
treeId=world-07/v3/-2/17
```

Đừng lưu duy nhất tên GameObject dạng `Tree(Clone)` hoặc chỉ float position để xác định cây đã chặt: thứ tự instantiate và sai số float có thể thay đổi. **ID ô là duy nhất trong mô hình một ứng viên/ô**; nếu sau này có nhiều loại/cây trong một ô, thêm `slotId` hoặc `kind`.

Khi nhân vật chặt cây: ghi `treeId` vào save trước khi dỡ chunk. Khi nạp lại: sinh cùng ứng viên, rồi bỏ qua những ID nằm trong trạng thái đã chặt. Với game nhiều người, cần quyết định **server authority** và cách đồng bộ thay đổi; cùng seed giúp các máy dự đoán bố cục, nhưng **không thay thế xác thực trạng thái chung**.

### Đường đi và điểm hồi sinh phải có trước cây

Thứ tự khuyến nghị:

1. Tạo/đọc đường, khu hồi sinh, vùng nước và các vùng chức năng từ **dữ liệu thiết kế**.
2. Chốt seed/algorithm version/terrain revision mà save hoặc session được phép dùng.
3. Sinh ứng viên và lọc các khoảng trống theo metadata đầy đủ.
4. Tạo cây/collider theo ngân sách; cập nhật hệ **navigation** nếu có.
5. Trước khi người chơi được spawn, chạy kiểm tra **vị trí đứng hợp lệ**, lối ra khu spawn và tuyến tới mục tiêu. Dù không có thân cây trong đĩa, địa hình dốc, nước hoặc cầu bị khóa vẫn có thể chặn người chơi.

**Đừng suy “lối đi thông” chỉ từ khoảng cách tâm cây.** Một capsule nhân vật còn cần độ rộng đi được, độ dốc cho phép, khoảng hở trên đầu, va chạm công trình và đường nối giữa các tile. Với AI NavMesh, phải thiết kế chiến lược build/update navmesh phù hợp streaming và kiểm thử connectivity thực tế.

### Đồng bộ tile và dữ liệu đường ở ranh giới

| Rủi ro | Nguyên nhân | Giải pháp |
| --- | --- | --- |
| Hai chunk sinh trùng cây sát biên | Hash theo chunk-local và hai tile cùng nhận điểm ở cạnh phải/trái. | Global cell ID, world XZ, rectangle **nửa mở**, ownership một tile. |
| Đường xuyên biên bỗng bị cây chắn | Tile chỉ có dữ liệu đoạn road nằm trong chính scene của nó. | Truy vấn **mọi đoạn có vùng ảnh hưởng** tới tile trước khi gieo. |
| Reload làm cây đã chặt mọc lại | Chỉ dùng seed, không áp thay đổi từ save. | Stable tree ID + trạng thái đã chặt được tải trước spawn. |
| Floating origin làm layout thay đổi | Dùng tọa độ local sau dịch origin để tính cell index. | Dùng **tọa độ thế giới logic** không dịch để hash; ánh xạ sang scene hiện tại để instantiate. |
| Camera chạy nhanh làm giật khung hình | Instantiate/SetTreeInstances quá nhiều trong một frame. | Streaming budget, pooling, giảm mật độ xa, LOD; profile main thread. |
| Hai tile hiển thị đường cao độ khác nhau | Terrain tile origins hoặc heightmaps không liền nhau. | Căn chỉnh Terrain positions/heightmap biên; kiểm tra prefab chân cây và collider. |
| Đổi đường trong bản cập nhật khiến cây cũ nằm giữa lối đi | Layout version hoặc exclusion map thay đổi không migration. | Tăng revision, giữ backward compatibility và dọn/cập nhật cây bị xung đột theo save. |

## 9. NUnit: kiểm tra seed, chia chunk và clearance độc lập

Tạo file **`DeterministicTreeLayoutTests.cs`** trong **Edit Mode test assembly** có reference tới code runtime. Các bài test dưới đây **không cần dựng Terrain**, chỉ xác minh phép tính thuần, tính độc lập của chunk và quy tắc khoảng cách. Chúng không bảo đảm prefab có collider đúng, địa hình hợp lệ hoặc NavMesh đi qua được.

```csharp
using System.Collections.Generic;
using NUnit.Framework;
using UnityEngine;

public sealed class DeterministicTreeLayoutTests
{
    private const int Seed = 2026;
    private const float CellSize = 8f;
    private const float Jitter = 0.2f;

    private static List<TreeCellCandidate> Generate(Rect rect,
        int seed = Seed)
    {
        return DeterministicTreeLayout.Generate(
            rect, seed, CellSize, Jitter, 1f);
    }

    private static string Id(TreeCellCandidate candidate)
    {
        return candidate.cellX + ":" + candidate.cellZ;
    }

    [Test]
    public void SameSeedSameArea_ProducesIdenticalCandidates()
    {
        Rect area = new Rect(0, 0, 64, 64);
        var a = Generate(area);
        var b = Generate(area);

        Assert.IsNotEmpty(a);
        Assert.AreEqual(a.Count, b.Count);
        for (int i = 0; i < a.Count; i++)
        {
            Assert.AreEqual(Id(a[i]), Id(b[i]));
            Assert.AreEqual(a[i].worldXZ, b[i].worldXZ);
        }
    }

    [Test]
    public void SplitChunks_HasSameSetAsCombinedArea()
    {
        // Hai tile [0,64) và [64,128): không thêm/bớt cây.
        var whole = Generate(new Rect(0, 0, 128, 64));
        var left = Generate(new Rect(0, 0, 64, 64));
        var right = Generate(new Rect(64, 0, 64, 64));

        var expected = new Dictionary<string, Vector2>();
        foreach (var candidate in whole)
            expected.Add(Id(candidate), candidate.worldXZ);

        var actual = new Dictionary<string, Vector2>();
        foreach (var candidate in left)
            actual.Add(Id(candidate), candidate.worldXZ);
        foreach (var candidate in right)
            actual.Add(Id(candidate), candidate.worldXZ);

        Assert.AreEqual(expected.Count, actual.Count);
        foreach (var pair in expected)
        {
            Assert.IsTrue(actual.TryGetValue(
                pair.Key, out Vector2 found), pair.Key);
            Assert.AreEqual(pair.Value, found, pair.Key);
        }
    }

    [Test]
    public void DifferentSeed_ChangesAtLeastOnePosition()
    {
        var a = Generate(new Rect(0, 0, 64, 64), 2026);
        var b = Generate(new Rect(0, 0, 64, 64), 2027);

        Assert.AreEqual(a.Count, b.Count);
        bool foundChange = false;
        for (int i = 0; i < a.Count; i++)
        {
            if (a[i].worldXZ != b[i].worldXZ)
            {
                foundChange = true;
                break;
            }
        }
        Assert.IsTrue(foundChange);
    }

    [Test]
    public void JitteredGrid_KeepsFourPointEightMetresGap()
    {
        var trees = Generate(new Rect(-32, -32, 64, 64));
        float minGap = CellSize * (1f - 2f * Jitter);

        for (int i = 0; i < trees.Count; i++)
        {
            for (int j = i + 1; j < trees.Count; j++)
            {
                float distance = Vector2.Distance(
                    trees[i].worldXZ, trees[j].worldXZ);
                Assert.GreaterOrEqual(
                    distance + 0.0002f, minGap);
            }
        }
    }

    [Test]
    public void RoadCorridor_KeepsEnoughSpace()
    {
        Vector2 a = new Vector2(0, 32);
        Vector2 b = new Vector2(192, 32);
        const float roadHalfWidth = 2f;
        const float treeAndMargin = 1.5f;

        Assert.IsTrue(TreeExclusionMap.BlocksRoadSegment(
            new Vector2(96, 35), a, b,
            roadHalfWidth, treeAndMargin));
        Assert.IsFalse(TreeExclusionMap.BlocksRoadSegment(
            new Vector2(96, 24), a, b,
            roadHalfWidth, treeAndMargin));
    }

    [Test]
    public void RespawnRadius_KeepsEnoughSpace()
    {
        Vector2 center = new Vector2(96, 12);
        const float radius = 6f;
        const float treeAndMargin = 1.5f;

        Assert.IsTrue(TreeExclusionMap.BlocksRespawn(
            new Vector2(100, 14), center,
            radius, treeAndMargin));
        Assert.IsFalse(TreeExclusionMap.BlocksRespawn(
            new Vector2(96, 24), center,
            radius, treeAndMargin));
    }
}
```

### Đọc kết quả NUnit đúng phạm vi

- `SameSeedSameArea` kiểm tra **lặp lại trên cùng diện tích và cấu hình**, không chứng minh kết quả không đổi khi thay thuật toán/hash.
- `SplitChunks` kiểm tra **tập cell ID và tọa độ XZ** của `[0,128)` giống hợp hai chunk `[0,64)` và `[64,128)`; test này kiểm soát một lỗi streaming phổ biến.
- `DifferentSeed` kiểm tra **có thay đổi vị trí** khi đổi seed trong mẫu với probability = 1, không chứng minh phân bố ngẫu nhiên có chất lượng thống kê cao.
- `JitteredGrid` kiểm tra cận dưới 4,8 m trong mẫu, không đại diện cho bán kính collider/tán cây thật.
- `RoadCorridor`/`RespawnRadius` kiểm tra công thức hình học cho các điểm đã cho; **chưa** kiểm tra slope, heightmap, prefab footprint hay NavMesh.

Không chạy NUnit thay cho **Play Mode/thiết bị đích**. Cần test tích hợp để xác minh `Terrain.GetSteepness`, height placement, chunk lifecycle, collider và đường đi có thể sử dụng sau khi cây xuất hiện.

## 10. Thực hành: gieo rừng qua ba chunk, chừa lối đi và chỗ hồi sinh

### Tình huống và dữ kiện cố định

Một màn Unity 3D có ba tile Terrain vuông cạnh 64 m, đặt liền nhau trên trục X. Nhân vật đi dọc một lối rộng 4 m từ trái sang phải và có một điểm hồi sinh ở tile giữa. Tất cả tọa độ trong bài thực hành là **world XZ**; các số liệu là **giả định của bài học**, không phải kết quả đo thực.

| Thành phần | Dữ kiện |
| --- | --- |
| `Tile-0` | `x ∈ [0,64)`, `z ∈ [0,64)` |
| `Tile-1` | `x ∈ [64,128)`, `z ∈ [0,64)` |
| `Tile-2` | `x ∈ [128,192)`, `z ∈ [0,64)` |
| `worldSeed` | `2026` cho cả ba tile |
| `cellSize` / `jitterFraction` | `8 m` / `0,2` |
| Xác suất có cây | `treeProbability = 0,75` |
| Footprint cây / đệm | `treeFootprintRadius = 1 m`, `safetyMargin = 0,5 m` |
| Lối đi | Polyline hai điểm `(0,32) → (192,32)`, `roadHalfWidth = 2 m` |
| Điểm hồi sinh | `centerXZ = (96,12)`, `spawnRadius = 6 m` |
| Địa hình | Ba Terrain có scale/height data phù hợp, `maxSlopeDegrees = 28°` |
| Prefab | Cây có pivot ở chân, collider/LOD được kiểm tra |
| Quy ước ID | `world-07/v3/<cellX>/<cellZ>` cho một ứng viên/ô |

Đường có bề rộng thực 4 m vì `halfWidth=2 m`. Phần hành lang **không đặt tâm cây** là `2 + 1 + 0,5 = 3,5 m` tính từ tim đường. Vùng không đặt tâm cây quanh hồi sinh là `6 + 1 + 0,5 = 7,5 m`. Khoảng cách giữa tâm của các ứng viên ở hai ô khác nhau được chặn dưới bởi `8 × (1 − 2×0,2) = 4,8 m`.

### Phần A — Tạo và quan sát

1. Tạo scene ba tile `Tile-0`, `Tile-1`, `Tile-2` với world XZ như bảng. Căn các mối nối heightmap ở hai biên `x=64` và `x=128`, ghi rõ TerrainData size, resolution, phiên bản Unity và platform thử.
2. Tạo một `Tree Exclusion Map`: nhập đường `(0,32) → (192,32)` và điểm hồi sinh `(96,12)` với các bán kính đã cho. **Gán cùng dữ liệu quy hoạch vào cả ba spawner**.
3. Gắn `TerrainTreeChunkSpawner` vào mỗi tile, thiết lập **cùng `worldSeed`, cell size, jitter, density, footprint, margin và slope limit**, nhưng `Terrain` tham chiếu đúng tile tương ứng. Gán prefab cây có collider kiểm thử được.
4. Mở scene và để hệ sinh cây. Ghi số ứng viên trước lọc, số bị loại bởi đường/spawn, số bị loại do slope và số instantiate (muốn có từng thống kê này thì cần thêm counters ở chỗ lọc; code cơ bản không tự log các count).
5. Quan sát từ trên cao: lối đi phải có khoảng trống xuyên cả ba tile, vùng hồi sinh quanh `(96,12)` không có thân/collider cây chiếm chỗ. Chạy controller thực theo lối và thử spawn/di chuyển vài bước đầu.
6. Ghi một vài cây gần đường bằng `cellX,cellZ,worldXZ`; dùng công thức hoặc gizmo đo khoảng cách thật tới polyline, không chỉ nhìn ảnh.

### Phần B — Tải/nhả trong hai thứ tự độc lập

- **Tuyến S1:** tải tile theo thứ tự `0 → 1 → 2`, chụp danh sách ID/position/collider của cây ở từng tile. Dỡ cả ba scene chunk sau khi bảo đảm state gameplay đã được lưu.
- **Tuyến S2:** trong một phiên thử sạch nhưng **cùng seed/algorithm/terrain/metadata**, tải tile theo thứ tự `2 → 0 → 1`. So cây theo **ID ô** với S1.
- **Tuyến S3:** trên `Tile-1`, chặt một cây đang hợp lệ, lưu `treeId`, dỡ rồi tải lại tile. Áp trạng thái “đã chặt” trước khi instantiate; cây đó phải tiếp tục vắng mặt, các cây khác không tự đổi chỗ.

**S1 và S2 phải cho cùng tập cây ban đầu**, không phụ thuộc thứ tự tải. **S3 phải giữ thay đổi gameplay**; bố cục xác định và save trạng thái là hai trách nhiệm khác nhau. Không gộp số cây của S1 và S2 để báo là một lượt sinh 2 lần nhiều cây.

### Phần C — Những ca kiểm tra độc lập

Mỗi ca bắt đầu lại từ cấu hình ban đầu, chỉ đổi một thông số/điều kiện được chỉ rõ:

| Ca | Can thiệp | Cần kết luận |
| --- | --- | --- |
| **T1 — seed thay đổi** | Đổi `worldSeed` của cả ba tile thành `2027`. | Các vị trí ứng viên có thể đổi; vì sao đây là **world khác** nếu save cũ còn dùng 2026? |
| **T2 — tile giữa thiếu đường** | Không cung cấp dữ liệu road cho `Tile-1`, dù Tile-0 và Tile-2 có đủ. | Có được gieo cây ở Tile-1 rồi báo hoàn thành không? |
| **T3 — sát đường** | Kiểm tra tâm giả định `(96,35)` so với polyline. | Nằm cách đường 3 m: nhận hay loại? |
| **T4 — sát hồi sinh** | Kiểm tra tâm giả định `(100,14)` với điểm hồi sinh. | Khoảng cách `sqrt(20)≈4,47 m`: nhận hay loại? |
| **T5 — ra ngoài hai vùng cấm** | Kiểm tra `(96,24)` nhưng terrain có độ dốc 35°. | Qua khoảng cách chưa có nghĩa được trồng; xét slope thế nào? |
| **T6 — thay footprint** | Tăng `treeFootprintRadius` từ 1 m lên 2 m. | Khoảng chừa đường/spawn thay đổi bao nhiêu? |
| **T7 — reload cây đã chặt** | Bỏ bước áp save mà chỉ gọi generator cùng seed. | Điều gì xảy ra với cây đã bị chặt? |
| **T8 — ô cục bộ** | Hash bằng `(localCellX,localCellZ)` riêng cho từng tile thay vì global cell ID. | Rủi ro bố cục trùng và thay đổi khi repartition tile? |

Đây là **các ca độc lập**, không cộng các thay đổi của T1–T8 vào cùng một lượt rồi suy đáp án.

### Bảng tự đối chiếu

| Ca | Đáp án |
| --- | --- |
| **T1** | Seed khác làm thay vị trí/hướng/xác suất theo ô. Nếu game đã lưu ID/đồ vật của thế giới 2026, đổi seed phải là **tạo world mới hoặc migration có kế hoạch**, không lặng lẽ thay trong cùng save. |
| **T2** | **BLOCKED dữ liệu quy hoạch**; chờ metadata road đầy đủ. “Không biết có đường” không bằng “không có đường”. |
| **T3** | **Loại** vì `3 ≤ 3,5 m`. |
| **T4** | **Loại** vì `4,47 ≤ 7,5 m`. |
| **T5** | Hai khoảng cách lần lượt 8 m và 12 m đều đạt, nhưng **35° > 28°**, nên **loại theo slope**. |
| **T6** | Khoảng chừa từ đường tăng `2+2+0,5 = 4,5 m` (từ 3,5 m, tăng 1 m); quanh hồi sinh tăng `6+2+0,5 = 8,5 m` (tăng 1 m). |
| **T7** | Cây **mọc lại** dù seed/layout đúng, vì trạng thái đã chặt chưa được áp. Phải lưu/đọc ID cây thay đổi. |
| **T8** | Local IDs có thể trùng giữa các tile và bố cục phụ thuộc chia tile; cần **tọa độ ô toàn cục và thế giới logic**. |
| **S1 so S2** | Cùng bộ seed/thuật toán/dữ liệu → **cùng tập ID và vị trí cây ban đầu**; thứ tự tải không được ảnh hưởng. |
| **S3** | Cây đã chặt **vẫn vắng mặt** nhờ save theo ID; các cây chưa tác động giữ bố cục. |

**Không tự suy được chính xác bao nhiêu cây xuất hiện trong ba tile chỉ từ `treeProbability=0,75`.** Số cây thực phải lấy từ hàm hash với seed thật, địa hình, exclusion map và tình trạng save; density là xác suất, không phải số lượng cam kết.

## 11. Quan sát trong Unity và đo hiệu năng trên thiết bị

Một ảnh khu rừng có lối đi trống **chưa đủ** để kết luận hệ gieo cây hoàn thành. Người chơi phải di chuyển qua được, hồi sinh an toàn, quay lại chunk vẫn thấy bố cục ổn định và không gặp spike khi instantiate/dỡ nhiều cây cùng lúc.

| Lớp kiểm tra | Bằng chứng cần thu | Giới hạn |
| --- | --- | --- |
| **Tái lập** | So `cellX,cellZ,worldXZ` giữa hai thứ tự load. | Không tự chứng minh collider và chân cây đúng. |
| **Khoảng trống** | Gizmos đường, corridor 3,5 m, đĩa hồi sinh 7,5 m và số cây bị loại. | Cần thêm test kích thước capsule/camera, không chỉ hình học tâm cây. |
| **Địa hình** | World XZ, normalized XZ, SampleHeight, slope, chân cây/pivot. | Chưa biết cầu, nhà, mặt nước và navmesh có tương thích. |
| **Điều hướng** | Chạy nhân vật đầu-cuối đường; spawn và di chuyển khỏi khu hồi sinh. | Một đường đi qua được không bảo đảm mọi đường phụ đều thông. |
| **Vòng đời** | Load/dỡ chunk nhiều lần, cây đã chặt không mọc lại, không trùng instances. | Phải đo bộ nhớ/references để phân biệt cache với leak. |
| **Hiệu năng** | Profiler CPU/GPU, P50/P95, GC, peak memory, draw/SetPass, collider count. | Số cây ít hơn không tự bảo đảm GPU nhanh hơn. |

### Kịch bản đo và ghi log

1. Chốt **thiết bị, OS, Unity version, render pipeline, variant build, camera, đường đi, worldSeed và số tile đang mở**.
2. Đo mốc **bắt đầu tải tile → đủ metadata → tạo ứng viên → lọc → instantiate → playable** bằng bộ đếm/timestamp. Không gộp thời gian tải TerrainData với chi phí hash.
3. Trong Unity Profiler, so CPU Timeline, GC Alloc, Rendering/GPU khi thiết bị hỗ trợ. **Không** ghi log từng cây mỗi frame khi đo hiệu năng.
4. Dỡ và tải lại các tile nhiều chu kỳ; so số GameObject/collider còn sống và memory sau ổn định. Không tự gọi đó là “memory leak” chỉ vì allocator giữ bộ nhớ đã cấp phát.
5. Chạy một cấu hình thưa (ví dụ xác suất 0,35) và cấu hình dày (0,75) **trong hai lượt riêng**, giữ cùng điều kiện khác. Đo lại main-thread spike, draw calls và alpha overdraw.
6. Tại điểm hồi sinh, dùng controller thật và nếu có AI thì kiểm tra đường NavMesh **qua ranh giới tile**. Lối đi trống cây không đủ để bảo đảm đường đi có thể sử dụng.

Đặt ngân sách riêng cho **thiết bị đích**: thời gian load chunk tối đa, số cây/collider active, peak memory, P95 frame time và khoảng nhìn cây. Không có một con số chuẩn đúng cho mọi game: bóng đổ, shader lá, alpha overdraw và LOD khác nhau có thể chi phối hiệu năng hơn bản thân phép hash.

### Mẫu log chỉ dùng với số đo thật

```text
chunkId=tile-1
worldSeed=2026
generatorVersion=3
candidateCells=<đếm sau probability>
rejectedByExclusion=<đếm sau IsBlocked>
rejectedBySlope=<đếm sau GetSteepness>
rejectedByOtherRules=<đếm sau water/save/obstacles>
spawned=<đếm instance thực>
elapsedGenerateMs=<số đo thật>
elapsedInstantiateMs=<số đo thật>
```

Đoạn code mẫu ở mục 6 **chưa tự ghi những số liệu này**; muốn có counters phải thêm tại các bước lọc. `IsBlocked` hiện chỉ trả boolean, nên chưa phân biệt nguyên nhân do đường hay do khu hồi sinh khi cả hai vùng cấm chồng lên nhau.

## 12. Troubleshooting và checklist trước khi dùng trong gameplay

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| Cây đổi vị trí khi tải chunk theo thứ tự khác | Dùng RNG toàn cục, seed theo thứ tự tải hoặc tọa độ cục bộ. | Hash từ seed và **global cell X/Z**; so ID ở hai lượt load. |
| Sinh trùng cây sát biên tile | Hai tile đều nhận điểm ở biên phải/trái hoặc ID ô local trùng. | Quy ước rectangle **nửa mở**, test phân chia tile. |
| Cây chắn đường xuyên hai tile | Chưa có đoạn road từ tile hàng xóm trong exclusion map. | Cung cấp dữ liệu mọi đoạn có ảnh hưởng trước khi gieo. |
| Tâm cây ngoài điểm hồi sinh nhưng tán/collider che lối | Bỏ qua footprint của cây hoặc safety margin. | Cộng bán kính chiếm chỗ của cây vào bán kính spawn và đường. |
| Cây mọc trên vách dốc | Không lọc GetSteepness hoặc dùng sai normalized XZ. | Tính normalized coordinates đúng với Terrain origin và size. |
| Chân cây lơ lửng/chìm | Sai world Y, prefab pivot, scale hoặc TerrainData không đồng bộ. | So SampleHeight, Terrain origin Y, collider và mesh. |
| Cây mọc trên nhà, cầu hoặc mặt nước | Chỉ sample heightmap, thiếu metadata/physics mask. | Thêm water/building exclusions, height/clearance query phù hợp. |
| Cây đã chặt mọc lại | Seed tái tạo bố cục ban đầu, không áp save. | Lưu Tree ID và bỏ qua khi tải lại. |
| Cùng seed nhưng bản cập nhật đổi cả khu rừng | Đã đổi hash, cellSize, Terrain revision hoặc exclusion map. | Version hóa generator và dữ liệu; chuẩn bị migration. |
| Mobile giật khi vào vùng mới | Instantiate/collider/LOD/alpha overdraw hoặc GC quá nhiều. | Sinh theo ngân sách frame, pooling/TreeInstance, giảm mật độ, profile thiết bị. |
| Dỡ vùng nhưng bộ nhớ chưa giảm | Pool/cache, reference còn giữ hoặc asset handles chưa nhả. | So ownership và memory qua nhiều chu kỳ, không tự xóa save để thử. |
| AI vẫn kẹt trên đường trống cây | Dốc/chiều rộng/navmesh/cầu/obstacle khác. | Thử NavMesh path, capsule và lối nối giữa tile bằng tác nhân thật. |
| Đổi seed nhưng spawner không gieo lại | Cờ `generated` ngăn tạo trùng trong cùng instance. | Dùng một lượt load mới hoặc quy trình rebuild có cleanup và áp lại save. |
| Kết quả rất xa gốc thế giới khác PC và mobile | Float precision hoặc floating origin thay tọa độ băm. | Dùng tọa độ logic ổn định, số nguyên hoặc authority khi cần. |

### Checklist nghiệm thu

1. [ ] Lưu `worldSeed`, generator version, cell size, jitter, density và Terrain revision.
2. [ ] Mọi chunk dùng **tọa độ ô toàn cục**, không phụ thuộc thứ tự tải.
3. [ ] Metadata **đường và điểm hồi sinh đầy đủ** trước khi bắt đầu gieo cây.
4. [ ] Kiểm tra khoảng cách có cộng **footprint + margin** cho cả road và respawn.
5. [ ] Kiểm tra slope, height, water, building và các vùng cấm khác theo yêu cầu level.
6. [ ] Có quy trình owner/unload, không instantiate trùng, và áp trạng thái cây đã chặt theo stable ID.
7. [ ] NUnit kiểm tra seed/biên/chừa khoảng trống; Play Mode kiểm tra Terrain, collider, NavMesh.
8. [ ] Chạy hai thứ tự load, so **cùng tập ID và vị trí** của cây chưa bị tác động.
9. [ ] Đi trọn lối qua ba tile, hồi sinh và thoát khu spawn không kẹt hoặc che camera quá mức.
10. [ ] Đo CPU/GPU/P95 và memory qua nhiều chu kỳ trên thiết bị đích, tắt debug logging trước khi đo.

Nếu metadata chưa được tải hoặc một test còn thiếu, đánh dấu **BLOCKED/NOT_TESTED** chứ không suy PASS vì bố cục trông hợp lý trong Editor.

## 13. Câu hỏi tự kiểm tra

1. Vì sao gọi `UnityEngine.Random.InitState(worldSeed)` độc lập ở mỗi chunk chưa đủ để tạo bố cục ổn định cho cả thế giới?
2. Những dữ liệu nào phải giữ cố định để một chunk tái tạo đúng các cây ban đầu?
3. Vì sao ID cây nên dựa trên `worldId/generatorVersion/cellX/cellZ` thay vì tên prefab hay một vị trí float?
4. Khi tải theo `2→0→1` thay vì `0→1→2`, kết quả nào cần giữ nguyên?
5. Quy ước rectangle nửa mở `[xMin,xMax)` giúp tránh lỗi nào ở biên chunk?
6. Với cạnh ô 8 m và jitter fraction 0,2, khoảng cách tâm cây tối thiểu theo lưới bằng bao nhiêu?
7. Nếu yêu cầu ít nhất 5 m giữa mọi tâm cây, cấu hình trên có đủ không? Phải thay gì?
8. Vì sao tính khoảng cách tới đoạn thẳng gần nhất của polyline thay vì chỉ tới waypoint?
9. Đường tim z=32, nửa đường 2 m, bán kính cây 1 m, margin 0,5 m: tâm `(96,35)` có được nhận không?
10. Hồi sinh `(96,12)`, radius 6 m, clearance cây 1,5 m: tâm `(100,14)` có hợp lệ không?
11. Vì sao đổi world XZ sang normalized XZ trước khi dùng `GetSteepness`?
12. GameObject cây và TreeInstance Terrain có gì khác về chi phí và khả năng tương tác?
13. Sau khi người chơi chặt cây, chỉ dùng seed gốc có bảo đảm nó không mọc lại không?
14. Vì sao thay đường đi ở bản cập nhật có thể cần generator/exclusion revision và migration?
15. Vì sao một đường trống cây chưa chứng minh NPC/người chơi có thể đi qua?
16. Cần đo gì khi tải/nhả nhiều chunk liên tiếp trên điện thoại?

**Gợi ý đáp án:** (1) RNG có trạng thái phụ thuộc thứ tự lời gọi, còn local seed có thể tạo mẫu trùng. (2) Seed, phiên bản hash/thuật toán, ô toàn cục, mật độ/jitter, Terrain và dữ liệu cấm. (3) ID bền vững để lưu trạng thái cây đã chặt. (4) Cùng tập ID và vị trí các cây ban đầu. (5) Không sinh trùng ở ranh giới. (6) **4,8 m**. (7) **Chưa**; cần tăng cell size hoặc giảm jitter cho đến khi S(1−2j) ít nhất 5. (8) Điểm gần nhất có thể nằm giữa hai waypoint. (9) **Loại** vì 3 ≤ 3,5 m. (10) **Loại** vì căn bậc hai của 20 ≈ 4,47 ≤ 7,5 m. (11) API đọc độ dốc theo tọa độ normalized trên TerrainData. (12) GameObject dễ gắn script/collider nhưng tốn thành phần; TreeInstance thường phù hợp cho cây trang trí số lượng lớn, cần hệ tương tác riêng. (13) **Không**, phải áp save theo ID. (14) Đổi quy hoạch làm cây hợp lệ thay đổi, ảnh hưởng đường đi/save cũ. (15) Còn dốc, nước, cầu, collider, độ rộng cho capsule và NavMesh. (16) CPU/GPU, GC, P95, memory peak, số cây/collider và thời gian load/unload qua nhiều chu kỳ.

## Kết luận

**Gieo cây bằng hạt giống cố định** trong Unity streaming không chỉ là gọi random với cùng seed. Cần **hash theo tọa độ ô thế giới toàn cục**, quy ước mỗi cây thuộc đúng một chunk và giữ **generator version** khi thế giới đã có save. Trước khi đặt cây lên Terrain, phải loại ứng viên giao **hành lang đường đi** hoặc **vùng an toàn của điểm hồi sinh**, trong đó khoảng cấm đã cộng **footprint của cây và safety margin**; sau đó xét tiếp **độ cao, độ dốc, nước và công trình**. Hãy kiểm tra cả hai thứ tự tải chunk, lưu cây đã chặt theo ID, đo chi phí runtime và thử controller/NavMesh thực tế. Làm đúng những bước này giúp khu rừng vừa trông tự nhiên, vừa tái lập được, vừa không chặn người chơi tại những vị trí quan trọng.






