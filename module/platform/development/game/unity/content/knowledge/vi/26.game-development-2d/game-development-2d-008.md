# Kết hợp tilemap với vật lý và điều hướng phù hợp

Một bản đồ 2D vẽ bằng Tilemap có thể gồm nền, tường, nước, cửa và các ô nguy hiểm. **Nhìn thấy một Tile trên màn hình không có nghĩa Tile đó tự tạo va chạm**; ngược lại, một Tilemap đã có Collider cũng **không tự sinh đường đi cho NPC**. Nếu nhầm ba lớp này, nhân vật có thể đi xuyên tường, va vào đường nối giữa hai ô liền kề hoặc đứng im vì thuật toán chỉ biết điểm đến nhưng không biết ô nào đi được.

Bài thuộc chương **Phát triển 2D** của **GAME_UNITY** — phát triển và phát hành trò chơi bằng Unity, tổ chức Scene, GameObject và Prefab, viết C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là kết hợp **Tilemap để biểu diễn bản đồ**, **Physics 2D để thực thi va chạm**, và **thuật toán điều hướng phù hợp loại trò chơi**. Ví dụ chạy được trong bài là một **game top-down 2D**: NPC tìm đường A* trên ô vuông rồi di chuyển bằng Rigidbody2D. Phần platformer được phân tích riêng vì nhảy/rơi không thể giải đúng chỉ bằng A* bốn hướng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **tile hiển thị**, **tile tạo Collider 2D** và **ô có thể đi** trong dữ liệu điều hướng.
- Cấu hình `Grid`, `Tilemap`, `TilemapRenderer`, `TilemapCollider2D`, `CompositeCollider2D` và `Rigidbody2D` đúng vai trò.
- Chọn `Collider Type = None / Sprite / Grid`, `Geometry Type = Outlines / Polygons`, collision layers và `PhysicsMaterial2D` theo gameplay.
- Giải thích sự khác nhau giữa **đường đi logic trên grid** và **khả năng di chuyển thực tế của một Collider có kích thước**.
- Dùng `Tilemap.WorldToCell` và `Tilemap.GetCellCenterWorld` để chuyển tọa độ.
- Xây dựng A* bốn hướng với heuristic Manhattan, chặn ô tường và giới hạn phạm vi tìm kiếm.
- Điều khiển NPC bằng `Rigidbody2D` trong `FixedUpdate`, không xuyên tường bằng cách dịch Transform trực tiếp.
- Cập nhật Tilemap động và đồng bộ **ô đi được → Collider → đường đi đã tính**.
- Biết khi nào chọn grid A*, waypoint graph, flow field, nền tảng điều hướng 2D chuyên dụng hoặc giải pháp riêng cho platformer.
- Kiểm thử và profile bản đồ nhiều Tile/NPC trên thiết bị đích.

## 2. Ba lớp dữ liệu phải nhất quán

Trong ví dụ, ta dùng **hai Tilemap khác nhau**:

- `Ground`: ô có thể đi, dùng để vẽ nền và xác định phạm vi đường đi. Tile của Ground có `Collider Type = None`.
- `Walls`: ô cản trở, dùng để vẽ tường và cung cấp Collider 2D. Tile của Walls có `Collider Type = Grid` hoặc hình collision phù hợp.

```mermaid
flowchart LR
    T["Tilemap: Ground + Walls<br/>tọa độ cell, nội dung Tile"]
    V["TilemapRenderer<br/>hiển thị Sprite"]
    P["TilemapCollider2D<br/>CompositeCollider2D<br/>Physics 2D"]
    N["Grid A*<br/>Ground.HasTile & !Walls.HasTile"]
    M["Rigidbody2D NPC<br/>velocity trong FixedUpdate"]
    T --> V
    T --> P
    T --> N
    N -->|"danh sách cell"| M
    P -->|"collision thật"| M
```

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Hiển thị** | Tile nào hiện màu/hình gì? | Cỏ ở ô (2,1), đá ở ô (3,1). |
| **Vật lý** | Collider nào chặn Rigidbody2D? | Tường đá có hình chữ nhật; player không đi xuyên. |
| **Điều hướng** | Ô nào có thể là bước tiếp theo trong đường đi? | Ô có Ground và không có Wall → ứng viên đi được. |

**Một Tile vẽ tường có thể không có Collider nếu Tile Asset đặt Collider Type = None.** Và nếu người lập trình chỉ bật TilemapCollider2D mà không tạo dữ liệu điều hướng, một NPC không tự biết phải đi vòng. Hai hệ cùng dựa trên bản đồ nhưng **không thay thế nhau**.

### 2.1. Tách mặt đất khỏi vật cản

Không nên gán `TilemapCollider2D` cho **mọi ô cỏ** trong một game top-down rồi mong nhân vật di chuyển trên chúng. Collider trên cả sàn có thể khiến Player/NPC Dynamic bị xem như đang nằm trong **khối chặn**. Với top-down XY, nền là vùng có thể đi; collider thường chỉ dành cho **tường/địa hình chắn** và những nơi cần trigger.

Trong platformer nhìn ngang, **Ground lại cần Collider** để Player đứng trên sàn; cùng dữ liệu Tile nhưng **ý nghĩa gameplay khác**. Do đó quyết định Collider phải dựa trên **kiểu di chuyển** chứ không chỉ dựa trên hình Tile.

## 3. Dựng Tilemap 2D trong Unity

### 3.1. Cấu trúc Scene đề xuất

```text
TopDownTilemapLab
├── Grid                       (Grid)
│   ├── Ground                 (Tilemap, TilemapRenderer)
│   ├── Walls                  (Tilemap, TilemapRenderer,
│   │                           TilemapCollider2D, Rigidbody2D Static,
│   │                           CompositeCollider2D)
│   └── Decoration             (Tilemap, TilemapRenderer)
├── NPC                        (SpriteRenderer, Rigidbody2D Dynamic,
│                               CircleCollider2D, GridNpcMotor2D)
├── Navigation                 (TileGridAStar2D)
├── Input                     (ClickToNavigate2D)
└── Main Camera               (Orthographic, AudioListener)
```

Tạo **GameObject > 2D Object > Tilemap > Rectangular** hoặc đường menu tương đương. Unity tạo `Grid` và Tilemap con. Nhân bản/tạo thêm Tilemap để chia lớp. Sử dụng **Tile Palette** vẽ một bản đồ khoảng 12 × 8 ô, có đường vòng quanh tường và một lối đi rộng một hoặc hai ô.

Giữ Cell Layout là **Rectangle**, Cell Size khoảng `(1,1,0)`, không xoay/skew Grid trong bài lab. Đặt GameObject `Grid` tại world `(0,0,0)` và Scale `(1,1,1)` cho phép thử ban đầu. Nếu đổi Tile Anchor, Cell Size hoặc Grid Transform, **đừng tự cộng 0,5 world unit**: hãy dùng API chuyển tọa độ ở mục 6.

### 3.2. Tile Asset và Collider Type

Tùy phiên bản và loại Tile Asset, Inspector có thuộc tính **Collider Type**:

| Giá trị | Dữ liệu vật lý | Ví dụ |
| --- | --- | --- |
| **None** | Tile không sinh shape Collider từ TilemapCollider2D. | Cỏ, đường, lớp trang trí, ký hiệu. |
| **Grid** | Hình collision theo hình học ô của Grid. | Tường vuông, khối đất đặc. |
| **Sprite** | Dùng Physics Shape của Sprite hoặc hình ước lượng được Unity tạo. | Góc dốc hoặc tảng đá có hình đặc biệt. |

Khi chọn `Sprite`, có thể chỉnh **Custom Physics Shape** qua Sprite Editor (theo package/version). Một sprite có nhiều pixel trong suốt **không bảo đảm** collider tự khớp chính xác pixel; cần kiểm đường viền physics của sprite.

**Sprite Sort Layer / Order in Layer chỉ quyết định thứ tự hiển thị**, không điều khiển cặp Collider nào được va chạm. Physics 2D dùng **Layer Collision Matrix** và những filter vật lý tương ứng.

## 4. Nối TilemapCollider2D với CompositeCollider2D

Nếu mỗi ô tường có một shape riêng, tiếp xúc với hàng dài ô kề nhau có thể sinh **nhiều cạnh nối**. Một Rigidbody2D chạy sát bề mặt có thể kẹt/rung ở đường nối, và physics phải xét nhiều shape không cần thiết. CompositeCollider2D có thể hợp nhất hình học của các Collider 2D cùng Rigidbody2D để đơn giản hóa biên.

### 4.1. Cấu hình tường top-down

Trên GameObject `Walls`, thêm lần lượt:

1. **TilemapCollider2D** để sinh shape từ Tile có Collider Type khác None.
2. **Rigidbody2D** đặt **Body Type = Static** (tường không di chuyển trong mô phỏng).
3. **CompositeCollider2D** trên cùng GameObject/Rigidbody2D.
4. Trong TilemapCollider2D, chọn **Composite Operation = Merge** (các phiên bản cũ hiển thị checkbox **Used By Composite**).
5. Trên CompositeCollider2D, thử **Geometry Type = Polygons** cho những khối vật cản có **vùng bên trong** cần được xem là đặc.
6. Để **Is Trigger = false**. Gán Layer `Solid2D` cho Walls, kiểm **Project Settings > Physics 2D > Layer Collision Matrix** cho phép Layer NPC/Player va chạm với Solid2D.

Một số phiên bản tự tạo/đòi Rigidbody2D khi gắn Composite; hãy kiểm rõ **các component cùng thuộc Rigidbody2D thích hợp**. Khi Composite đã nhận geometry, các thiết lập như Material/Trigger có thể chuyển quyền điều khiển sang **CompositeCollider2D** chứ không còn nằm ở TilemapCollider2D.

| Geometry Type | Cách hiểu | Trường hợp thường hợp |
| --- | --- | --- |
| **Outlines** | Tạo các chuỗi cạnh bao, giống hành vi các EdgeCollider2D nối nhau; bên trong không là vùng trigger/collision đặc. | Sàn platformer, đường biên địa hình, đường chạy cần bề mặt mượt. |
| **Polygons** | Tạo các polygon kín, phần bên trong được tính là vùng collider. | Vật cản top-down đặc, vùng trigger đặc nếu thiết kế cần. |

**Không có lựa chọn cố định cho mọi Scene.** Outlines thường giảm hình học hơn cho các mặt sàn/chướng ngại dạng đường biên; Polygons phù hợp khi cần kiểm soát **vùng đặc**. Kiểm tra hình collider bằng **Scene view Gizmos/Physics 2D Debugger**, không chỉ nhìn sprite.

### 4.2. Extrusion Factor, Vertex Distance và PhysicsMaterial2D

- **TilemapCollider2D.Extrusion Factor** mở rộng shape của từng Tile một lượng nhỏ trước khi compositing, giúp các ô sát nhau có thể được hợp nhất thay vì có khe hở cực nhỏ.
- **CompositeCollider2D.Vertex Distance** giúp hợp nhất/lược bớt các đỉnh quá gần nhau; chỉnh quá mạnh có thể làm mất chi tiết góc nhỏ.
- **PhysicsMaterial2D** kiểm soát **friction** và **bounciness** khi va chạm. Với nhân vật top-down trượt dọc tường, có thể thử vật liệu friction thấp nếu hiện tượng dính góc là vấn đề.

Đừng tăng Extrusion/Vertex Distance tùy tiện để che lỗi hình học. Nếu tường chỉ dày một ô nhưng collider bị “phình” ra quá mức, lối đi hẹp có thể bị khóa.

### 4.3. Trigger và nền một chiều: phải tách mục đích

Đặt `Is Trigger = true` làm Collider **không chặn chuyển động như vật cản rắn**; nó phục vụ phát hiện ra/vào vùng. Tránh gắn trigger logic lên cùng Composite dùng để chắn toàn bộ tường. Với bẫy, cổng hoặc vùng nước, tạo **Tilemap riêng** hoặc Collider2D riêng theo nhu cầu.

Trong platformer, **PlatformEffector2D** có thể tạo nền một chiều, nhưng cần cấu hình **Used By Effector/Collider** đúng phiên bản, hướng của collider và Layer/Physics Material. Đối với nền một chiều, nên thử trên Tilemap riêng để không vô tình làm mọi mặt tường của một Composite cũng thành nền một chiều.

## 5. Chọn điều hướng phù hợp loại trò chơi

| Kiểu trò chơi | Đặc tính đường đi | Giải pháp thường hợp lý |
| --- | --- | --- |
| **Top-down ô vuông** | NPC đi trên mặt phẳng XY, tường chiếm cell, 4/8 hướng. | Grid A*, BFS nếu mọi bước đồng giá; flow field nếu nhiều NPC cùng đích. |
| **Top-down tự do** | NPC có kích thước khác nhau, khoảng trống không khớp cell. | Waypoint graph, navigation mesh 2D chuyên dụng hoặc grid kèm clearance/physics query. |
| **Platformer 2D** | Nhảy, rơi, bám thang, xuyên nền một chiều, độ cao/đà. | Đồ thị platform/jump links dựa trên quỹ đạo vật lý và khả năng nhân vật. |
| **Game chiến thuật theo lượt** | Chi phí terrain/move points, ô bị chiếm, lượt đi. | A*/Dijkstra trên grid, tile cost + occupancy theo lượt. |
| **Hàng trăm đơn vị cùng mục tiêu** | Chia sẻ mục tiêu, nhiều truy vấn đường đi. | Flow field, hierarchical grid, batch/caching và hạn chế tần suất replan. |

**Unity AI Navigation/NavMeshAgent chủ yếu là workflow điều hướng NavMesh theo không gian 3D**. Nó **không tự xem TilemapCollider2D trong mặt phẳng XY là một bản đồ 2D đã bake**. Có các giải pháp/adapter chuyển đổi trục hoặc nguồn hình học cho NavMesh 2D, nhưng cần setup, kiểm phiên bản/package và collision riêng; không nên nói “chỉ thêm NavMeshAgent là NPC 2D đi được”.

**A* trên grid không giải hộ Physics.** Nó tạo một đường đi *logic* qua các ô; Collider2D và Rigidbody2D mới xử lý tiếp xúc thật. Đường gồm các ô trống chưa chắc đủ rộng cho một NPC có đường kính lớn hơn độ rộng hành lang.

## 6. Tọa độ grid, tính đi được và đường A*

### 6.1. Cell và world không dùng chung đơn vị

| API | Kết quả | Khi dùng |
| --- | --- | --- |
| `ground.WorldToCell(worldPosition)` | `Vector3Int` — tọa độ ô của Tilemap. | Xác định NPC/đích đang ở cell nào. |
| `ground.GetCellCenterWorld(cell)` | `Vector3` — tâm logic của ô theo Tile Anchor. | Chuyển waypoint về tọa độ để Rigidbody2D đi tới. |
| `ground.HasTile(cell)` | `bool` — ô có Tile ở Ground. | Xác minh có mặt nền trong demo. |
| `walls.HasTile(cell)` | `bool` — ô có Tile ở Walls. | Chặn ô khi tìm đường, theo quy ước dữ liệu. |
| `ground.CellToWorld(cell)` | Tọa độ world tại điểm gốc ô của layout. | Không mặc định là tâm ô. |

Ví dụ với Grid vuông 1 × 1 đặt tại gốc, Tile Anchor mặc định ở giữa, cell `(3,2,0)` thường có tâm world `(3.5,2.5,0)`. **Đừng hardcode công thức đó** nếu Grid đã dịch, scale, đổi layout hoặc Tile Anchor.

### 6.2. Luật walkability cho demo

```text
IsWalkable(cell)
    = Ground.HasTile(cell)
      AND NOT Walls.HasTile(cell)
```

Quy tắc này giả định **hai Tilemap chia sẻ cùng một Grid, layout, transform và tọa độ cell**. Nếu Walls bị offset hoặc dùng Grid khác, phải chuyển qua world rồi `WorldToCell` của từng Tilemap. Tile “nước chảy chậm” có thể đi được nhưng cần **cost cao**; Tile “cửa đang đóng” có thể không đi được dù vẫn hiển thị như sàn. Những trường hợp đó cần thêm dữ liệu navigation riêng, không dựa mãi vào `HasTile`.

Với **4 hướng** (trên/dưới/trái/phải), mỗi bước có cost = 1. Heuristic Manhattan:

\[
h(n) = |n_x - g_x| + |n_y - g_y|,
\]

trong đó `g` là ô đích. Với mọi bước cùng cost = 1 và không đi chéo, Manhattan **không đánh giá quá chi phí còn lại**, nên phù hợp cho A* tìm đường ngắn nhất trên lưới tĩnh khi được triển khai đúng.

### 6.3. Ví dụ đi vòng tường

```text
y=2   .  .  .  .  .
y=1   .  #  #  .  .
y=0   S  #  #  .  G
       0  1  2  3  4   (x)

S = (0,0), G = (4,0)
# = ô Walls, . = ô có Ground và không có Walls
```

Vì hai ô `(1,0)` và `(2,0)` bị chặn, NPC không thể đi thẳng. Một đường hợp lệ là đi lên hai ô, sang phải bốn ô, xuống hai ô — **8 bước**. Với trọng số đồng đều, A* phải trả một đường ngắn nhất, nhưng có thể có nhiều đường tối ưu bằng nhau.

## 7. Thực hành: Scene top-down và NPC đi tới điểm được click

### 7.1. Thiết lập vật lý và bản đồ

1. Tạo Grid Rectangular và Tilemap **Ground/Walls/Decoration** như mục 3. Vẽ một vùng Ground liền mạch có đủ ô, Walls tạo các chướng ngại và **ít nhất một đường vòng**.
2. Tile dùng cho Ground/Decoration đặt **Collider Type = None**. Tile Wall đặt **Collider Type = Grid**; Walls có TilemapCollider2D + Rigidbody2D Static + CompositeCollider2D như mục 4.
3. Tạo Layer `Solid2D` gán cho Walls. Kiểm Layer Collision Matrix cho `NPC` (hoặc Default) va chạm với `Solid2D`.
4. Tạo một Sprite làm **NPC**, thêm **CircleCollider2D** kích thước nhỏ hơn ô (ví dụ đường kính 0,5 world unit khi cell 1 × 1).
5. Thêm **Rigidbody2D: Body Type = Dynamic, Gravity Scale = 0, Freeze Rotation Z**, Interpolate nếu cần hiển thị mượt; Collider **Is Trigger = false**.
6. Đặt NPC tại tâm một ô có Ground và không có Wall. Không thêm `Rigidbody` 3D, `BoxCollider` 3D hoặc `NavMeshAgent` vào demo này.
7. Main Camera đặt **Orthographic**, nhìn theo trục Z vào mặt phẳng XY, ví dụ camera world `(5,3,-10)`, Rotation `(0,0,0)`.
8. Thêm các script ở mục 8–10 và gán đúng tham chiếu Inspector.

**Chúng ta chọn Rigidbody2D Dynamic** để collision với tường Static được giải quyết bởi Physics 2D, trong khi lệnh điều hướng chỉ đặt **vận tốc mong muốn** trong `FixedUpdate`. Tránh đồng thời chỉnh `transform.position` cho NPC mỗi `Update`, vì việc đó bỏ qua quy trình tính vận tốc/va chạm mong đợi.

## 8. Code 1 — `TileGridAStar2D.cs`: đường đi logic qua các ô

Gắn Component lên `Navigation`. A* minh họa dùng **4 hướng**, terrain cost bằng nhau và cấu trúc `List` cho open set để mã dễ đọc; đây **không phải thuật toán tối ưu cho bản đồ khổng lồ**.

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Tilemaps;

public sealed class TileGridAStar2D : MonoBehaviour
{
    [SerializeField] private Tilemap ground;
    [SerializeField] private Tilemap walls;
    [SerializeField, Min(1)] private int maxExploredCells = 4096;

    private static readonly Vector3Int[] Directions =
    {
        Vector3Int.up, Vector3Int.right,
        Vector3Int.down, Vector3Int.left
    };

    public bool IsWalkable(Vector3Int cell)
    {
        return ground != null &&
               ground.HasTile(cell) &&
               (walls == null || !walls.HasTile(cell));
    }

    public Vector3Int WorldToCell(Vector3 world)
    {
        return ground.WorldToCell(world);
    }

    public Vector2 CellCenter(Vector3Int cell)
    {
        return ground.GetCellCenterWorld(cell);
    }

    private static int Manhattan(Vector3Int a, Vector3Int b)
    {
        return Mathf.Abs(a.x - b.x) +
               Mathf.Abs(a.y - b.y);
    }

    public List<Vector3Int> FindPath(
        Vector3 startWorld, Vector3 goalWorld)
    {
        if (ground == null || walls == null)
        {
            Debug.LogWarning(
                "Chưa gán Ground/Walls Tilemap.", this);
            return null;
        }

        Vector3Int start = WorldToCell(startWorld);
        Vector3Int goal = WorldToCell(goalWorld);

        if (!IsWalkable(start) || !IsWalkable(goal))
            return null;

        if (start == goal)
            return new List<Vector3Int>();

        var open = new List<Vector3Int> { start };
        var closed = new HashSet<Vector3Int>();
        var cost = new Dictionary<Vector3Int, int>
        {
            { start, 0 }
        };
        var previous = new Dictionary<Vector3Int, Vector3Int>();
        int explored = 0;

        while (open.Count > 0 &&
               explored < maxExploredCells)
        {
            int best = 0;
            int bestScore = int.MaxValue;

            // Dễ hiểu, nhưng O(n) mỗi lần chọn node.
            for (int i = 0; i < open.Count; i++)
            {
                Vector3Int candidate = open[i];
                int score = cost[candidate] +
                            Manhattan(candidate, goal);

                if (score < bestScore)
                {
                    bestScore = score;
                    best = i;
                }
            }

            Vector3Int current = open[best];
            open.RemoveAt(best);

            if (current == goal)
                return Reconstruct(previous, start, goal);

            closed.Add(current);
            explored++;

            foreach (Vector3Int direction in Directions)
            {
                Vector3Int next = current + direction;

                if (closed.Contains(next) || !IsWalkable(next))
                    continue;

                int nextCost = cost[current] + 1;

                if (!cost.TryGetValue(next, out int knownCost) ||
                    nextCost < knownCost)
                {
                    cost[next] = nextCost;
                    previous[next] = current;

                    if (!open.Contains(next))
                        open.Add(next);
                }
            }
        }

        return null; // Không tìm được hoặc chạm giới hạn.
    }

    private static List<Vector3Int> Reconstruct(
        Dictionary<Vector3Int, Vector3Int> previous,
        Vector3Int start, Vector3Int goal)
    {
        var result = new List<Vector3Int>();
        Vector3Int cell = goal;

        while (cell != start)
        {
            result.Add(cell);
            cell = previous[cell];
        }

        result.Reverse();
        // Bỏ ô start, chỉ trả những tâm ô cần đi tới.
        return result;
    }
}
```

### 8.1. Vì sao code có thể trả null?

- NPC bắt đầu **ngoài Ground**, hoặc bắt đầu ngay trong một ô Wall.
- Người dùng click vào Wall/ngoài bản đồ.
- Lối đi đã bị chặn hoàn toàn, nên không có đường hợp lệ.
- `maxExploredCells` quá nhỏ so với vùng cần tìm.
- Ground và Walls không có cùng hệ cell, nên `HasTile` không kiểm đúng ô.

Trong sản phẩm, không nên tự động **teleport** NPC qua tường khi A* trả null. Hãy giữ mục tiêu cũ/báo “không thể tới”, tìm ô đích lân cận hợp lệ hoặc đổi chính sách gameplay.

### 8.2. Ranh giới của thuật toán

- `List`/`Contains` ở open set là cách viết dễ đọc nhưng có độ phức tạp cao khi số ô lớn. Có thể thay bằng **binary heap / priority queue**, tìm đường theo vùng phân cấp hoặc flow field.
- Mã dùng **4 hướng và cost 1**; nếu cho phép chéo, phải có chi phí phù hợp và ngăn **cắt góc chéo giữa hai ô tường**.
- Một ô không có Wall **không bảo đảm NPC đủ chỗ đi qua**: bán kính CircleCollider2D, tường Sprite với physics shape thò ra ô kề, và dynamic obstacles phải được xét thêm.
- Mã không tự cập nhật đường khi một Tile động thay đổi; mục 11 giải thích cách đồng bộ.

## 9. Code 2 — `GridNpcMotor2D.cs`: đi theo waypoint bằng Physics 2D

Gắn script lên NPC có Rigidbody2D Dynamic. Script gọi `TileGridAStar2D.FindPath` khi nhận mục tiêu, sau đó điều khiển vận tốc ở **FixedUpdate**. Bản Unity 6 dùng `Rigidbody2D.linearVelocity`, còn nhiều bản Unity 2022/2023 dùng `Rigidbody2D.velocity`; nhánh biên dịch dưới đây hỗ trợ cả hai.

```csharp
using System.Collections.Generic;
using UnityEngine;

[RequireComponent(typeof(Rigidbody2D), typeof(Collider2D))]
public sealed class GridNpcMotor2D : MonoBehaviour
{
    [SerializeField] private TileGridAStar2D navigator;
    [SerializeField, Min(0.1f)] private float moveSpeed = 2.5f;
    [SerializeField, Min(0.02f)] private float arrivalRadius = 0.08f;

    private Rigidbody2D body;
    private List<Vector3Int> path;
    private int nextIndex;
    private Vector3 lastGoal;
    private bool hasGoal;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
    }

    public bool SetDestination(Vector3 worldDestination)
    {
        if (navigator == null)
            return false;

        List<Vector3Int> candidate =
            navigator.FindPath(body.position, worldDestination);

        if (candidate == null)
        {
            Stop();
            return false;
        }

        path = candidate;
        nextIndex = 0;
        lastGoal = worldDestination;
        hasGoal = true;
        return true;
    }

    public void Repath()
    {
        if (hasGoal)
            SetDestination(lastGoal);
    }

    private void FixedUpdate()
    {
        if (navigator == null || path == null)
        {
            SetVelocity(Vector2.zero);
            return;
        }

        // Bỏ những waypoint đã tới.
        while (nextIndex < path.Count)
        {
            Vector2 point = navigator.CellCenter(path[nextIndex]);
            if ((point - body.position).sqrMagnitude >
                arrivalRadius * arrivalRadius)
                break;

            nextIndex++;
        }

        if (nextIndex >= path.Count)
        {
            SetVelocity(Vector2.zero);
            return;
        }

        Vector2 destination =
            navigator.CellCenter(path[nextIndex]);
        Vector2 delta = destination - body.position;

        // Không yêu cầu nhảy quá tâm ô trong một physics step.
        float step = moveSpeed * Time.fixedDeltaTime;
        Vector2 velocity = delta.magnitude <= step
            ? delta / Time.fixedDeltaTime
            : delta.normalized * moveSpeed;

        SetVelocity(velocity);
    }

    public void Stop()
    {
        path = null;
        nextIndex = 0;
        hasGoal = false;

        if (body != null)
            SetVelocity(Vector2.zero);
    }

    private void SetVelocity(Vector2 value)
    {
#if UNITY_6000_0_OR_NEWER
        body.linearVelocity = value;
#else
        body.velocity = value;
#endif
    }

    private void OnDisable()
    {
        Stop();
    }
}
```

**Điểm thiết kế:**

- Logic chọn đường và logic xử lý collision tách nhau: A* chỉ trả các **cell**, còn Rigidbody2D thực hiện chuyển động.
- Sử dụng **Dynamic + velocity + Gravity Scale 0** phù hợp với NPC top-down muốn bị tường Static chặn. Không cần `MovePosition` hoặc `transform.Translate` trong cùng script.
- `arrivalRadius` tránh yêu cầu NPC đến đúng một tọa độ với sai số 0. Một ô có tâm khác nhau vì Tile Anchor vẫn được chuyển đổi bằng API.
- `SetDestination` thành công chỉ nghĩa **A* tìm được đường trên dữ liệu tile tĩnh**. Collider vật lý lớn, NPC khác hoặc vật thể chuyển động vẫn có thể chặn đường thực.
- Khi `Repath` thất bại, demo **Stop**. Game thực cần chọn thêm cách phản ứng: tìm ô lân cận, đợi cửa mở hoặc tìm mục tiêu khác.

**Không dùng velocity trong `Update`** nếu game cần mô phỏng Physics nhất quán. `FixedUpdate` chạy theo bước vật lý; đặt vận tốc hợp lệ giúp collision solver tham gia thay vì dịch Transform bỏ qua va chạm.

## 10. Code 3 — `ClickToNavigate2D.cs`: click vị trí trên Tilemap

Script này đọc vị trí chuột trong `Update` và chuyển tia Camera thành điểm trên **mặt phẳng XY**, sau đó yêu cầu NPC đi đến ô tương ứng. Có hai nhánh: **Input System** nếu package được bật, hoặc **Legacy Input Manager**.

```csharp
using UnityEngine;

#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

public sealed class ClickToNavigate2D : MonoBehaviour
{
    [SerializeField] private Camera worldCamera;
    [SerializeField] private GridNpcMotor2D npc;
    [SerializeField] private float tilemapWorldZ = 0f;

    private void Update()
    {
        if (worldCamera == null || npc == null)
            return;

        Vector2 screenPosition;

#if ENABLE_INPUT_SYSTEM
        if (Mouse.current == null ||
            !Mouse.current.leftButton.wasPressedThisFrame)
            return;
        screenPosition = Mouse.current.position.ReadValue();
#elif ENABLE_LEGACY_INPUT_MANAGER
        if (!Input.GetMouseButtonDown(0))
            return;
        screenPosition = Input.mousePosition;
#else
        return; // Dự án chưa có nguồn input chuột hợp lệ.
#endif

        Ray ray = worldCamera.ScreenPointToRay(screenPosition);
        Plane plane = new Plane(
            Vector3.forward, new Vector3(0f, 0f, tilemapWorldZ));

        if (!plane.Raycast(ray, out float distance))
            return;

        Vector3 point = ray.GetPoint(distance);

        if (!npc.SetDestination(point))
        {
            Debug.Log(
                "Ô đích bị chặn, ngoài Ground hoặc không có đường.",
                this);
        }
    }
}
```

Trong Inspector, gán **Main Camera** và **NPC**, giữ `tilemapWorldZ = 0` nếu Tilemap ở mặt phẳng world Z = 0. Nếu bạn đổi vị trí/rotation của Grid, hãy đặt giá trị mặt phẳng phù hợp hoặc xây quy trình ray–plane theo hệ tọa độ của Grid.

**Những lưu ý đầu vào:**

- Các định nghĩa `ENABLE_INPUT_SYSTEM`/`ENABLE_LEGACY_INPUT_MANAGER` phụ thuộc Active Input Handling/package; nếu chỉ có touch, dùng Touchscreen/Input Actions thay vì click chuột.
- Khi có uGUI/UI Toolkit, cần **bỏ qua click trên UI** trước khi đặt destination. Demo chưa triển khai UI blocking.
- Đối với game top-down, click lên sprite của một NPC chưa chắc là lệnh “đi đến NPC”: cần raycast/selection gameplay riêng nếu click có nhiều ý nghĩa.
- Không nên gọi `Camera.ScreenToWorldPoint(Input.mousePosition)` thiếu depth khi Camera ở Z = -10 và đối tượng ở Z = 0; dùng ray giao mặt phẳng như trên tránh nhầm khoảng cách Z.

## 11. Tilemap động: cửa mở phải đồng bộ ba lớp

Nếu một cửa được biểu diễn bằng Tile trong `Walls`, khi mở cửa bạn có thể dùng `walls.SetTile(cell, null)`. Lúc này cần đồng bộ:

1. **Tile data** đã đổi: `Walls.HasTile(cell)` có thể trả false ngay sau `SetTile`.
2. **Collider geometry** cập nhật theo cơ chế của `TilemapCollider2D` (thường gom thay đổi và xử lý ở **LateUpdate**).
3. **Đường đi A*** cũ có thể không còn hợp lệ hoặc chưa tận dụng được lối mới: NPC cần **Repath**.

Nếu gameplay bắt buộc query Physics ngay trong cùng frame sau khi đổi Tile, có thể dùng `TilemapCollider2D.hasTilemapChanges` và `ProcessTilemapChanges()`. **Đừng gọi xử lý thủ công cho từng Tile mỗi Update**; thay đổi hàng loạt nên được batch, và khi Composite generation đặt **Manual** có thể cần yêu cầu rebuild geometry của Composite riêng.

### 11.1. Code 4 — `TileDoor2D.cs`

Đây là ví dụ mở/đóng **một ô cửa** dùng TileAsset đã gán trong Inspector. Đặt Composite generation theo chế độ cập nhật thông thường/Synchronous cho demo.

```csharp
using UnityEngine;
using UnityEngine.Tilemaps;

public sealed class TileDoor2D : MonoBehaviour
{
    [SerializeField] private Tilemap walls;
    [SerializeField] private TilemapCollider2D wallCollider;
    [SerializeField] private TileBase closedDoorTile;
    [SerializeField] private Vector3Int doorCell;
    [SerializeField] private GridNpcMotor2D npc;

    [ContextMenu("Toggle Door")]
    public void Toggle()
    {
        if (walls == null || closedDoorTile == null)
            return;

        bool isClosed = walls.HasTile(doorCell);
        walls.SetTile(
            doorCell, isClosed ? null : closedDoorTile);

        // Chỉ buộc xử lý ngay nếu cần collision cập nhật
        // trước physics query của chính frame này.
        if (wallCollider != null &&
            wallCollider.hasTilemapChanges)
        {
            wallCollider.ProcessTilemapChanges();
        }

        if (npc != null)
            npc.Repath();
    }
}
```

**Cấu hình:** đặt một ô **Wall** làm cửa, gán chính ô đó vào `doorCell`, gán `closedDoorTile` có Collider Type = Grid, và gán tham chiếu Walls/wallCollider/NPC. Từ menu ngữ cảnh Component, gọi **Toggle Door** trong Play Mode. Đóng cửa khi NPC đang đứng trong ô cửa có thể tạo **overlap vật lý**; game thật phải kiểm ô có người trước khi đóng hoặc có luật đẩy/hoãn đóng.

**Giới hạn quan trọng:** `HasTile` là quy ước logic của demo. Nếu cửa có **Tile mở khác** vẫn nằm trên Walls, thuật toán đang coi cửa mở là bị chặn; nên tách **Visual Tilemap** khỏi **Collision/Navigation Tilemap** hoặc dùng metadata/tile state rõ ràng thay vì suy từ hình ảnh.

### 11.2. Vật cản động không phải Wall Tile

Một thùng có `Rigidbody2D` hoặc một NPC khác có thể chắn lối nhưng **không nằm trên Walls Tilemap**. A* vẫn xem ô đó đi được; Physics 2D cản chuyển động khi nhân vật đến gần. Đối với game cần đi vòng vật cản:

- Xây **occupancy grid** cho vật thể động, cập nhật theo event/interval chứ không quét toàn bộ Physics mỗi frame.
- Thêm **replan có cooldown**, phát hiện stuck nếu NPC đứng im dù có velocity mong muốn.
- Dùng **local avoidance/steering** hoặc giữ khoảng cách giữa các NPC khi nhiều tác nhân đi cùng lối.
- Nếu cần đường đi bảo đảm cho NPC kích thước lớn, **nới vật cản theo bán kính** hoặc xây walkability theo clearance; cell trống không đủ chứng minh cả Collider đi qua được.

## 12. Kiểm thử và tối ưu

### 12.1. Bảng ca kiểm thử

| Ca | Dữ liệu/thao tác | Kỳ vọng | Kiểm tra hệ |
| --- | --- | --- | --- |
| 1 | NPC click ô Ground trống gần đó. | A* trả path, Rigidbody2D tới tâm ô đích. | Tọa độ + motor. |
| 2 | Click vào ô Wall. | `FindPath` trả null, NPC dừng/không xuyên. | Walkability. |
| 3 | Tường chắn đường thẳng nhưng có lối vòng. | NPC đi qua các tâm ô vòng quanh tường. | A* 4 hướng. |
| 4 | Tường dài với nhiều Tile liền nhau. | Collider composite liền mạch, không kẹt bất thường tại đường nối. | Physics 2D + Composite. |
| 5 | Walls Layer không va chạm NPC Layer. | NPC có thể xuyên tường dù path logic tránh ô Wall. | Layer Collision Matrix. |
| 6 | NPC có Collider lớn hơn lối một ô. | Có thể kẹt dù A* tìm được path. | Clearance/Collider shape. |
| 7 | Mở Tile cửa rồi gọi Repath. | Xuất hiện đường đi mới qua ô vừa mở. | Tilemap + path invalidation. |
| 8 | Đóng cửa khi NPC đang đi. | Repath phải tránh cửa; không dịch xuyên collider mới. | Tile changes + Physics. |
| 9 | Nhiều NPC cùng click đích. | Không tụt FPS nghiêm trọng; xử lý chen lấn có chính sách. | Pathfinding + avoidance + Profiler. |
| 10 | Thay đổi Grid Transform hoặc Tile Anchor. | NPC vẫn đi qua tâm cell đúng với vị trí mới. | WorldToCell / GetCellCenterWorld. |
| 11 | Chuyển sang platformer với nền một chiều. | Không tái sử dụng A* 4 hướng như thể nhân vật bay tự do. | Mô hình điều hướng. |

**Quy trình debug gợi ý:** **Tile Asset Collider Type → TilemapCollider2D/Composite → Physics 2D layer → ô walkable → danh sách A* → waypoint world → Rigidbody2D FixedUpdate**. Nếu path tìm được nhưng NPC bị chặn, chưa chắc A* sai; hãy kiểm hình Collider, kích thước và dynamic obstacles.

### 12.2. Đo đúng ngân sách

| Hạng mục | Rủi ro khi scale | Cách đo/tối ưu |
| --- | --- | --- |
| **TilemapCollider2D** | Thay đổi hàng nghìn Tile gây cập nhật collider nặng. | Batch SetTiles, theo dõi Physics2D CPU, hạn chế rebuild ngay nhiều lần. |
| **CompositeCollider2D** | Geometry phức tạp, quá nhiều điểm, generation quá thường xuyên. | Kiểm shape/vertex, điều chỉnh extrusion/vertex distance có kiểm soát. |
| **A* List open set** | Tìm ô tốt nhất O(n) mỗi vòng, tốn CPU khi map lớn. | Dùng binary heap, vùng phân cấp, cache đường đi, giới hạn số truy vấn/frame. |
| **Nhiều NPC** | Mỗi NPC tìm đường đồng thời tạo spike và cấp phát List/Dictionary. | Chia tải qua nhiều frame, pool buffers, giảm replan, flow field cùng mục tiêu. |
| **Physics 2D** | Nhiều Collider tiếp xúc và NPC dynamic va nhau. | Layer matrix, collider đơn giản, giới hạn solver/contact đúng thiết kế. |
| **Visual Tilemap** | Nhiều Tile/Sorting Layers/chunk updates. | Tilemap Renderer, Sprite Atlas, profile Rendering riêng. |

Trong Unity, mở **Window > Analysis > Profiler** và xem **CPU Usage**, **Physics 2D** (nếu module hiện có), **Rendering**, **Memory/GC**. Đánh giá **Development Build trên thiết bị đích**, không chỉ FPS trong Editor. Thử đổi một tham số tại một thời điểm: bật/tắt Composite, thay số NPC, đổi kích thước map hoặc tần suất Repath.

**Ví dụ định lượng:** 50 NPC cùng gọi A* 10 lần/giây có thể tạo **500 lượt tìm đường mỗi giây**. Nếu thực tế NPC chỉ đổi mục tiêu mỗi giây, việc giới hạn replan có thể giảm công việc mà không làm NPC chậm phản ứng đáng kể. Đây là phép tính yêu cầu, **không phải benchmark**: kết quả CPU phụ thuộc kích thước map, tỷ lệ tường, số node mở và cách triển khai thuật toán.

## 13. Bài tập tự kiểm tra

Các ca độc lập. Hãy trả lời trước khi đọc phần tự đối chiếu.

### Bài 1 — Collider và hiển thị

Một Tile tường hiện rõ trong Game view nhưng NPC có Rigidbody2D đi xuyên qua. Nêu ít nhất bốn nơi phải kiểm trước khi sửa script A*.

### Bài 2 — Collider Type

Với game top-down, vì sao Ground thường dùng Collider Type None còn Walls dùng Grid? Nếu chuyển sang platformer, điều gì thay đổi ở vai trò Ground?

### Bài 3 — Composite

Một dãy 50 Tile mặt đất sát nhau tạo các mép Collider khiến Player hơi khựng ở đường nối. Bạn sẽ thử component và hình học nào? Vì sao Geometry Type không phải lúc nào cũng là Polygons?

### Bài 4 — Tọa độ

Với Grid vuông 1 × 1 ở world origin, Tile Anchor mặc định giữa ô, cell `(3,2)` có tâm world gần giá trị nào? Nếu Grid được dịch đi `(10,0,0)`, có nên giữ công thức x+0,5 không?

### Bài 5 — A* bốn hướng

Trong lưới mô tả ở mục 6, từ `S=(0,0)` đến `G=(4,0)`, đường đi ngắn nhất cần ít nhất bao nhiêu bước? Heuristic Manhattan tại Start bằng bao nhiêu? Vì sao heuristic thấp hơn tổng đường đi thực?

### Bài 6 — NPC lớn

A* trả path qua hành lang rộng 1 cell, nhưng CircleCollider2D của NPC có đường kính 1,2 world unit, cell 1 world unit. Đây là lỗi pathfinding hay physics? Nên bổ sung dữ liệu/điều kiện nào?

### Bài 7 — Cửa mở

`Walls.SetTile(doorCell, null)` đã được gọi. Vì sao NPC đang đi vẫn có thể dùng đường vòng cũ? Vì sao physics query ngay trong cùng frame có thể còn thấy Collider cũ?

### Bài 8 — Top-down và platformer

Với một game có nhân vật nhảy qua hố rộng 2 m rồi rơi xuống sàn thấp hơn, tại sao A* bốn hướng qua ô trống không mô tả đủ khả năng di chuyển? Mỗi cạnh điều hướng cần thông tin gì?

### Bài 9 — Nhiều NPC

100 NPC đều chạy A* 5 lần/giây. Có bao nhiêu lượt tìm đường tối đa mỗi giây? Nêu ba cách giảm tải mà không sửa thiết kế level.

### Bài 10 — Một chiều

Bạn muốn nhân vật nhảy xuyên lên một platform từ dưới và đứng trên mặt trên. Bật `Is Trigger` cho toàn bộ Walls Composite có phải giải pháp đúng không? Giải pháp hợp lý hơn?

### Tự đối chiếu

1. **Bài 1:** Kiểm Tile Asset **Collider Type**, TilemapCollider2D/Composite, Rigidbody2D Static của Walls, Layer Collision Matrix, Is Trigger, Collider2D của NPC, Body Type/Gravity và vị trí Sprite/Physics Shape.
2. **Bài 2:** Top-down Ground là mặt phẳng đi được, không phải khối chắn; Walls cản đường. Platformer cần collider cho sàn để trọng lực/va chạm giữ Player đứng trên nền.
3. **Bài 3:** Thử `TilemapCollider2D + CompositeCollider2D` với **Outlines** cho đường bề mặt liền nhau; Polygons phù hợp khi cần phần bên trong là vùng đặc, có thể tốn shape hơn.
4. **Bài 4:** Gần `(3.5,2.5,0)`. Khi Grid đổi Transform, phải gọi `GetCellCenterWorld`; cộng 0,5 world unit thủ công không còn đúng tổng quát.
5. **Bài 5:** **8 bước** theo đường đi vòng lên hai ô, sang phải bốn ô, xuống hai ô; Manhattan ở Start là `|4−0|+|0−0| = 4`, nhỏ hơn vì không xét vật cản.
6. **Bài 6:** Path hợp lệ **cho tâm của một điểm** nhưng không có clearance cho thân NPC; cần nới vùng blocked theo bán kính hoặc kiểm swept collider/độ rộng lối trước khi nhận path.
7. **Bài 7:** Path là danh sách đã tính, không tự đổi sau `SetTile`; cần `Repath`. TilemapCollider2D có thể gom đổi geometry tới LateUpdate; nếu cần ngay, `ProcessTilemapChanges` và xử lý Composite generation tương ứng.
8. **Bài 8:** Điều hướng platformer cần cạnh **jump/drop/ladder** với vận tốc, trọng lực, độ cao, khoảng cách và luật one-way; ô trống không đồng nghĩa có thể đi ngang hoặc bay tới.
9. **Bài 9:** **500** lượt/giây; giảm bằng cooldown + chỉ replan khi mục tiêu/ô thay đổi, phân pha yêu cầu qua nhiều frame, cache/flow field/priority queue theo mục tiêu.
10. **Bài 10:** Không. Làm vậy toàn bộ tường mất khả năng chắn đúng thiết kế. Tạo **Tilemap/platform riêng** kết hợp PlatformEffector2D và Collider2D Used By Effector, kiểm hướng mặt trên và physics layers.

## 14. Checklist và tài liệu tham khảo

- [ ] Đã phân biệt **đồ họa Tilemap**, **collision 2D** và **dữ liệu điều hướng**, không xem một hệ thay thế hai hệ còn lại.
- [ ] Với top-down, Ground walkable và Walls blocked có quy ước rõ; Decoration không tự tạo collider ngoài ý muốn.
- [ ] Tile có Collider Type None/Grid/Sprite đúng mục đích; physics shape của Sprite đã được kiểm khi cần.
- [ ] Walls có TilemapCollider2D, Rigidbody2D Static, CompositeCollider2D cùng đối tượng/hệ Rigidbody phù hợp.
- [ ] Composite Operation Merge/Used By Composite, Geometry Type, Extrusion và PhysicsMaterial2D được thiết lập có chủ đích.
- [ ] Layer Collision Matrix, Collider2D.isTrigger và Rigidbody2D Body Type được kiểm độc lập với Sprite Sorting Layer.
- [ ] `WorldToCell`/`GetCellCenterWorld` được dùng thay vì hardcode tâm ô khi Grid Transform/Layout thay đổi.
- [ ] A* chọn luật walkability/diagonal/cost đúng gameplay; đường đi không cắt góc và có giới hạn tài nguyên.
- [ ] NPC dùng Rigidbody2D/FixedUpdate; không tự dịch Transform xuyên collider.
- [ ] Đã xét **bán kính NPC, chướng ngại động và clearance** ngoài danh sách Wall Tile.
- [ ] Khi thay Tile runtime, cập nhật tile data, collider geometry và yêu cầu path mới đúng thời điểm.
- [ ] Với platformer, đã mô hình **jump/drop/ladder/one-way** riêng thay vì sao chép A* top-down.
- [ ] Không mặc định NavMeshAgent 3D hỗ trợ trực tiếp TilemapCollider2D trên XY.
- [ ] Đã thử click ô hợp lệ/bị chặn, lối vòng, cửa mở, nhiều NPC và kiểm hỏng lối.
- [ ] Đã đo Physics 2D, script pathfinding, GC và Rendering trên build thiết bị đích.

### Tài liệu Unity chính thức để đối chiếu phiên bản

- [Tilemap Collider 2D — Unity Manual](https://docs.unity3d.com/cn/2023.2/Manual/class-TilemapCollider2D.html): Collider Type, Composite và cập nhật Tile động.
- [Composite Collider 2D — Unity Manual](https://docs.unity3d.com/cn/2023.2/Manual/class-CompositeCollider2D.html): Merge, Polygons/Outlines, generation.
- [TilemapCollider2D — Unity 6 Scripting API](https://docs.unity3d.com/kr/6000.0/ScriptReference/Tilemaps.TilemapCollider2D.html): `hasTilemapChanges`, `ProcessTilemapChanges` và `extrusionFactor`.
- [Tilemap.GetCellCenterWorld — Unity 6 Scripting API](https://docs.unity3d.com/cn/6000.0/ScriptReference/Tilemaps.Tilemap.GetCellCenterWorld.html): tâm cell và Tile Anchor.
- [Rigidbody2D.MovePosition — Unity 6 Scripting API](https://docs.unity3d.com/ja/current/ScriptReference/Rigidbody2D.MovePosition.html): đối chiếu cách di chuyển Kinematic khi chọn kiến trúc khác.
- [CompositeCollider2D.GeometryType — Unity 6 Scripting API](https://docs.unity3d.com/cn/6000.0/ScriptReference/CompositeCollider2D.GeometryType.html): phân biệt Outlines và Polygons.

**Ghi nhớ:** Tilemap trả lời “ô nào tồn tại”, Physics 2D trả lời “thân nhân vật có thể va chạm như thế nào”, còn điều hướng trả lời “nên đi qua những ô hoặc kết nối nào”. Đối với top-down, **TilemapCollider2D + CompositeCollider2D** cho hình va chạm liền mạch, **A*** chọn đường, và **Rigidbody2D** thực thi chuyển động với collision. Nhưng với platformer, mô hình điều hướng phải bổ sung quỹ đạo nhảy/rơi, one-way platform và luật vận tốc thay vì chỉ kiểm ô trống.

Trong GAME_UNITY, một hệ 2D bền vững cần **dữ liệu tile nhất quán, hình collider khớp thiết kế, đường đi có kiểm tra clearance, cập nhật khi bản đồ đổi và đo hiệu năng trên thiết bị đích**. Khi tách rõ ba lớp đó, việc mở cửa, thêm vật cản, tăng số NPC hoặc đổi Tilemap không phải đánh đổi giữa nhân vật xuyên tường và AI không tìm được đường.
