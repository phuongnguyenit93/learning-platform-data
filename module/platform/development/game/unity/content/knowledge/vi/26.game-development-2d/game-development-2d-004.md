# Xây dựng màn chơi bằng tilemap, palette và dữ liệu ô trong Unity 2D

> **Chương:** Phát triển 2D  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình C#/`MonoBehaviour`, kết hợp vật lý 2D, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mối quan hệ giữa **Grid**, **Tilemap**, **Tilemap Renderer**, **Tile asset** và **Tile Palette**.
2. Chuẩn bị sprite sheet, Pixels Per Unit, slicing và palette để vẽ một màn chơi 2D nhiều lớp dễ bảo trì.
3. Dùng brush, fill, erase, tile dạng RuleTile (khi cài gói phù hợp) và kiểm soát thứ tự render/va chạm của các lớp.
4. Thiết kế **dữ liệu ô tĩnh** như loại địa hình, đi được, chi phí di chuyển, vùng nguy hiểm; tách dữ liệu đó khỏi **trạng thái runtime theo tọa độ**.
5. Chuyển đổi chính xác giữa vị trí thế giới và tọa độ ô bằng `WorldToCell`, `GetCellCenterWorld`; đọc/ghi tile bằng C# mà không sửa Tile asset dùng chung.
6. Xây checklist kiểm thử logic, TilemapCollider2D và đo hiệu năng trên PC/Android.

## 1. Khi nào nên xây màn chơi bằng Tilemap?

Một level platformer hoặc top-down có hàng trăm ô đất, tường, nước và đồ trang trí. Nếu tạo **một GameObject + SpriteRenderer + Collider2D cho từng ô**, Hierarchy sẽ rất dài, nhiều component phải cập nhật và khó thay hàng loạt. Tilemap cho phép tổ chức nhiều tile trong **một cấu trúc lưới**, vẽ nhanh bằng công cụ Editor, và kết hợp collider theo nhóm phù hợp.

```text
                  Grid GameObject
                        |
           +------------+-------------+
           |            |             |
      Ground Tilemap  Walls Tilemap  Detail Tilemap
      TilemapRenderer TilemapRenderer TilemapRenderer
           |            |
      Tile assets    Tile assets
           |            |
          Sprite / Collider Type / Tint ...
                        |
        Tile Palette: công cụ chọn & vẽ tile
                        |
     Game logic: đọc tọa độ và metadata của ô
```

**Tile Palette không phải bản đồ**. Palette là **công cụ/thư viện tile để tác giả vẽ**; dữ liệu ô được đặt ở vị trí nào nằm trong Tilemap của scene hoặc prefab. Một **Tile asset** được nhiều vị trí sử dụng chung; sửa chính asset đó có thể ảnh hưởng đến mọi ô tham chiếu.

### 1.1. Các khái niệm không được nhầm

| Thành phần | Chứa gì? | Trách nhiệm |
| --- | --- | --- |
| **Grid** | Cell size, cell gap, cell layout, swizzle và Transform. | Hệ tọa độ lưới dùng chung cho các Tilemap con. |
| **Tilemap** | Tập ô với tọa độ nguyên và TileBase tham chiếu tại từng ô. | Lưu bố cục của một lớp, cho phép truy vấn/đặt tile. |
| **Tilemap Renderer** | Cấu hình sorting, material và chế độ render tile. | Vẽ những sprite ở các ô. |
| **Tile asset / TileBase** | Sprite, color, collider type, transform và/hoặc quy tắc. | Mẫu tile được chia sẻ ở nhiều ô. |
| **Tile Palette** | Danh sách và cách sắp xếp tile cho brush. | Hỗ trợ tác giả thiết kế level trong Editor. |
| **TilemapCollider2D** | Hình dạng va chạm sinh từ các tile có collider. | Kết hợp hình học Tilemap vào physics 2D. |
| **Gameplay cell data** | Walkable, movement cost, hazard, region... do game định nghĩa. | Để AI/nhân vật/logic hiểu ý nghĩa ô, tách khỏi hình ảnh. |

**Tilemap không thay thế tất cả GameObject.** Kẻ địch có AI, cửa có animation và vật phẩm nhặt được thường vẫn nên là prefab/GameObject riêng; Tilemap phù hợp hơn với **nền và cấu trúc ô lặp lại**.

## 2. Chuẩn bị Unity project và sprite

Các phiên bản Unity gần đây dùng công cụ **2D Tilemap Editor**; tùy template Editor, package có thể đã được cài. Nếu không thấy mục **2D Object > Tilemap** hoặc cửa sổ **Tile Palette**, mở **Window > Package Manager**, tìm gói `2D Tilemap Editor` (`com.unity.2d.tilemap`) tương thích với Editor đang dùng.

### 2.1. Sprite sheet và Pixels Per Unit

Giả sử artist cung cấp một ảnh `Terrain_16px.png` gồm các tile kích thước **16 × 16 pixel**. Dự án quy ước **mỗi ô Grid rộng 1 Unity unit**, nên chọn **Pixels Per Unit (PPU) = 16** cho sprite kích thước 16 pixel. Khi đó phần hình tile chiếm một khoảng tương ứng **1 unit** theo kích thước tự nhiên của sprite, trước scaling của Transform/Tile/renderer.

Quy trình import tham khảo:

1. Chọn ảnh trong Project, đặt **Texture Type = Sprite (2D and UI)**.
2. Nếu là sprite sheet nhiều ô, đặt **Sprite Mode = Multiple**; nếu mỗi file chỉ có một tile, chọn Single.
3. Đặt **Pixels Per Unit = 16**, xác định **Filter Mode** (Pixel Art thường dùng Point) và compression thích hợp nền tảng.
4. Mở **Sprite Editor** nếu đã có gói hỗ trợ, dùng **Slice** theo lưới 16 × 16; kiểm tra padding/margin của sheet thay vì cắt lệch.
5. **Apply** để tạo các sprite con; đặt tên mô tả như `GrassCenter`, `GrassEdgeN`, `WallSolid`, `Water`.

**Không trộn PPU tùy tiện.** Một sprite 16 px với PPU 16 và một sprite 32 px với PPU 16 sẽ có kích thước tự nhiên 1 unit và 2 units, trừ khi cấu hình render/cell transform khác. Nếu Tilemap có Cell Size (1,1), việc lẫn PPU có thể làm hình tile vượt ô, tạo khe hoặc chồng nhau.

### 2.2. Kích thước lưới và tỷ lệ camera

Ví dụ level rộng **20 ô × 12 ô**, mỗi ô kích thước **1 × 1 world unit**, tương ứng khoảng **20 × 12 world units** nếu Grid và các Tilemap đều dùng transform không scale. Với camera **Orthographic Size = 6**, chiều cao khung hình theo world units khoảng **12 units** (trước ảnh hưởng aspect ratio), phù hợp thấy gần trọn chiều cao level.

Với Pixel Art, có thể dùng **2D Pixel Perfect** và Pixel Perfect Camera khi phù hợp. Camera orthographic cùng PPU **không tự đảm bảo pixel-perfect** ở mọi độ phân giải/màn hình: cần kiểm tra cách upscale, reference resolution, filtering và vị trí camera trên thiết bị đích.

## 3. Tạo Grid và nhiều lớp Tilemap

Trong Hierarchy, tạo **2D Object > Tilemap > Rectangular** hoặc mục tương đương của phiên bản Unity. Unity thường tạo một Grid cha và một Tilemap con.

Ví dụ:

```text
Level01
├── GridLevel                (Grid, cellSize 1×1)
│   ├── Ground               (Tilemap + TilemapRenderer)
│   ├── Obstacles            (Tilemap + TilemapRenderer
│   │                         + TilemapCollider2D)
│   ├── HazardVisual         (Tilemap + TilemapRenderer)
│   ├── AboveCharacters      (Tilemap + TilemapRenderer)
│   └── Decoration           (Tilemap + TilemapRenderer)
├── Player                   (Rigidbody2D/Collider2D/Motor)
├── Enemies
├── Items
└── MainCamera               (Camera Orthographic)
```

### 3.1. Vì sao tách lớp?

| Lớp | Chức năng | Có collider? | Trật tự hình ảnh đề xuất |
| --- | --- | --- | --- |
| **Ground** | Đất, cỏ, đường đi. | Thường không cần collider trong game top-down. | Sau nhân vật. |
| **Obstacles** | Tường, đá chặn đường. | Có `TilemapCollider2D` theo thiết kế. | Phụ thuộc vị trí/Sorting Layer. |
| **HazardVisual** | Lava, bẫy, vùng độc. | Theo gameplay; có thể chỉ là dữ liệu/trigger riêng. | Giữa ground và nhân vật hoặc theo art. |
| **AboveCharacters** | Mái nhà, tán cây, cầu vượt hiển thị trên nhân vật. | Tùy gameplay, tránh collider che vô lý. | Trước nhân vật khi cần. |
| **Decoration** | Hoa, sỏi, ánh sáng trang trí. | Thường không hoặc collider chọn lọc. | Theo bố cục. |

Ở game **platformer ngang**, Ground thường có collider để nhân vật đứng; ở game **top-down**, Ground thường là nền **không va chạm** còn Walls/Obstacles mới chặn di chuyển. Vì vậy không áp một preset collider cho mọi thể loại.

### 3.2. Sorting Layer và Order in Layer

Thiết lập các **Sorting Layer** như `Background`, `Ground`, `Characters`, `Foreground` và điều chỉnh `Order in Layer` của Tilemap Renderer/SpriteRenderer. Một thứ tự minh họa:

```text
Foreground / AboveCharacters:  30
Characters:                   20
HazardVisual:                 15
Obstacles:                    10 hoặc xử lý y-sort
Ground:                        0
Background:                  -10
```

Các số là **quy ước trong dự án**, không phải quy tắc Unity cố định. Với game top-down có nhân vật **đi sau/trước cây tùy tọa độ Y**, chỉ Order in Layer cố định thường chưa đủ; có thể cần custom axis sorting, sorting group, tách sprite foreground hoặc logic y-sort. Với **isometric/hexagonal** cần xem thêm Cell Layout, transparency sorting axis và hướng phối cảnh.

## 4. Tạo Tile Palette và vẽ level

1. Mở **Window > 2D > Tile Palette** (đường dẫn menu có thể khác giữa các phiên bản).
2. Tạo palette, chọn **Grid/Layout** phù hợp, ví dụ `Rectangular`, đặt tên `Palette_Level01`.
3. Kéo các sprite đã slice từ Project vào palette. Khi Unity yêu cầu nơi lưu Tile assets, đặt trong thư mục rõ ràng như `Assets/GameArt/Tiles/Terrain/`.
4. Chọn đúng **Active Tilemap** trong Tile Palette để tránh vẽ tường vào Ground.
5. Dùng công cụ Brush, Eraser, Box Fill, Flood Fill, Select/Move khi được hỗ trợ; quan sát Scene View để biết đang sửa layer nào.
6. Lưu scene và Tile assets. Kiểm tra prefab/scene/asset changes trong version control, không chỉ nhìn một ảnh chụp của palette.

### 4.1. Tile Palette không lưu runtime state

Một ô đang có sprite `GrassCenter` ở tọa độ `(3, 4, 0)` không trở thành “đã được người chơi khám phá” chỉ vì artist đánh dấu nó trong palette. **Fog of war**, điểm có thể đi, lượng quặng còn lại hoặc bẫy đã kích hoạt là dữ liệu gameplay/phiên chơi cần quản lý riêng.

Một Tile asset có thể được vẽ **200 lần**. Nếu sửa tài nguyên Tile đó để đổi màu hoặc collider type, **cả 200 ô** có thể thay đổi khi Tilemap refresh. Nếu muốn sửa riêng **một vị trí**, hãy thao tác lên **Tilemap/cell state** hoặc tạo tile variant đúng mục đích; không sửa Tile asset chung ở runtime.

### 4.2. Vùng ô, cọ và thao tác hàng loạt

Với level nhỏ, brush và fill đủ nhanh. Với level lớn hoặc sinh theo thuật toán, có thể dùng API:

- `Tilemap.SetTile(cell, tile)`: đặt một tile ở một ô.
- `Tilemap.GetTile(cell)` và `Tilemap.HasTile(cell)`: truy vấn.
- `Tilemap.SetTilesBlock(bounds, tiles)`: ghi một vùng ô trong một lần gọi theo thứ tự dữ liệu mà API yêu cầu.
- `Tilemap.ClearAllTiles()`: xóa toàn bộ tile khỏi **Tilemap được gọi**, không phải mọi Tilemap con của Grid.

Nếu dùng `SetTilesBlock`, phải đảm bảo mảng tile có độ dài phù hợp **bounds.size.x × bounds.size.y × bounds.size.z**, và ánh xạ đúng thứ tự ô theo tài liệu API. Tránh gọi `SetTile` hàng nghìn lần mỗi `Update` khi một lần dựng map có thể được batch.

## 5. Tile asset, collider type và RuleTile

### 5.1. Tile asset thường chứa gì?

Một `Tile` thông thường có thể định nghĩa Sprite, Tint Color, Transform, Flags và **Collider Type**. Những field này là **mẫu cách tile được thể hiện** trên từng ô. Một số hệ tile động có thể thay đổi sprite tuỳ hàng xóm hoặc thời gian, nhưng vẫn cần phân biệt **tài nguyên thiết kế** và **trạng thái ô runtime**.

| Collider Type của Tile | Ý nghĩa phổ biến | Ví dụ |
| --- | --- | --- |
| **None** | Không sinh collider từ tile đó. | Ground hoặc hoa lá chỉ để vẽ. |
| **Sprite** | Dùng hình dạng vật lý 2D liên quan sprite nếu phù hợp. | Đá có viền phức tạp nhưng cần cân nhắc cost. |
| **Grid** | Collider theo hình dạng ô lưới của loại cell. | Tường/khối đặc hình ô. |

Chỉ đặt `Tile.ColliderType = Grid` **chưa tạo ra va chạm** nếu GameObject Tilemap không có `TilemapCollider2D` hoặc hệ va chạm tương ứng. Ngược lại, `TilemapCollider2D` không thể tự chặn tại những tile đang chọn `ColliderType = None`.

### 5.2. RuleTile và AnimatedTile

Những loại tile tiện ích như **RuleTile** và **AnimatedTile** thường đến từ gói **2D Tilemap Extras** (`com.unity.2d.tilemap.extras`) hoặc gói liên quan, **không nên mặc định** đã cài trong mọi bản Unity.

- **RuleTile:** chọn sprite, rotation/transform hoặc hành vi theo **ô lân cận** và luật đã định nghĩa. Giúp nối mép cỏ/đường/tường mà không phải chọn tay từng góc.
- **AnimatedTile:** thay đổi sprite theo thời gian để mô tả nước chảy, lava, đuốc 2D.

**Lưu ý thiết kế:** RuleTile giỏi tạo **hình ảnh tự nối**; nó không mặc định là công cụ quản lý HP của tường, độ nguy hiểm hay nhiệm vụ. Nếu một tile nước phải gây sát thương, cần **dữ liệu gameplay** nêu rõ hazard thay vì đoán từ sprite đang được chọn.

Khi test RuleTile, hãy vẽ một vùng 3 × 3 và xoá ô giữa/cạnh để kiểm tra luật trên **biên, góc và ô trống**. Mỗi lần đổi luật/nhóm hàng xóm, kiểm tra xem tile có refresh đúng không.

## 6. Collider2D và vật lý: kết hợp nhiều ô thành hình học hợp lý

Đối với Tilemap chứa tường/đất cần chặn Player, gắn **TilemapCollider2D**. Khi nhiều ô Grid đặc nằm sát nhau, chúng có thể tạo nhiều cạnh collider nhỏ; dùng **CompositeCollider2D** theo cấu hình phù hợp để gộp đường biên, giảm cạnh nội bộ và giúp chuyển động ổn định hơn.

### 6.1. Thiết lập gợi ý

1. Chọn `Obstacles` có Tilemap chứa các tile tường.
2. Kiểm tra tile tường có `Collider Type = Grid` (hoặc Sprite khi cần hình học theo ảnh).
3. Gắn **TilemapCollider2D**.
4. Nếu dùng **CompositeCollider2D**, gắn thêm **Rigidbody2D** vào GameObject tương ứng và đặt **Body Type = Static** cho môi trường không di chuyển.
5. Cấu hình TilemapCollider2D **Composite Operation** phù hợp trong Unity mới hoặc **Used By Composite** trong phiên bản cũ; lựa chọn thao tác hợp nhất/geometry type theo mục tiêu.
6. Mở Physics 2D Debugger/Gizmos để quan sát hình collider kết quả; thử di chuyển Player sát góc/đường nối giữa hai tile.

**Không nhầm Rigidbody2D với Rigidbody 3D.** `TilemapCollider2D` tham gia **vật lý 2D**, tương tác `Rigidbody2D`/`Collider2D`, không tự va chạm với `Rigidbody`/`BoxCollider` 3D.

**CompositeCollider2D không phải phép màu giảm chi phí trong mọi map.** Nó có thể cải thiện collider cho các vùng liền kề, nhưng nếu liên tục thay đổi hàng nghìn ô có collider, hệ vẫn phải cập nhật hình học. Cần đo bằng Profiler và kiểm tra độ chính xác tại các hình thể phức tạp.

### 6.2. Visual và collision có thể tách lớp

Ví dụ một ô cầu gỗ được vẽ trên Ground nhưng lối đi bị chặn bởi một cánh cửa có prefab `Door`. Cấu trúc phù hợp:

- **Ground Tilemap:** hình ván gỗ.
- **Walls/Obstacles Tilemap:** chặn những phần tường tĩnh.
- **Door prefab:** SpriteRenderer, Collider2D và logic mở cửa/animation riêng.

Như vậy cửa mở **không cần xóa mọi sprite nền**. Với một cửa hoàn toàn theo ô, có thể dùng `SetTile` trên Tilemap; nhưng game vẫn cần nơi giữ trạng thái mở/đóng, save data và sự kiện.

### 6.3. Layer Collision Matrix

Ngoài collider hình học, thiết lập **Physics 2D Layer Collision Matrix** sao cho các layer Player, Enemy, Wall và Trigger tương tác đúng. Kiểm tra callback `OnCollisionEnter2D`/`OnTriggerEnter2D` theo loại Collider2D và Rigidbody2D liên quan; không dùng callback 3D tương ứng. Để kiểm tra ô gây sát thương, có thể truy vấn grid ở vị trí chân/center Player **hoặc** dùng trigger collider, tùy kiến trúc game.

## 7. Hệ tọa độ: world position không đồng nhất cell coordinate

Tilemap lưu cell bằng **`Vector3Int(x, y, z)`**. Transform world của Player dùng **`Vector3`**. Dù Rectangular Grid có Cell Size = 1, không nên tự lấy `Mathf.FloorToInt(player.position.x)` khi Grid/Tilemap có offset, scale, anchor hoặc Cell Layout khác.

```text
World position của nhân vật / chuột
                 |
          Tilemap.WorldToCell
                 |
                 v
         Vector3Int cell (x,y,z)
                 |
         Tilemap.GetTile / HasTile
                 |
                 v
      TileBase + gameplay metadata
                 |
      Tilemap.GetCellCenterWorld
                 |
                 v
       Tâm ô trong world space
```

**Ví dụ quy ước:** Grid Rectangular ở gốc, Cell Size (1,1), các Transform không scale/rotate, Player đứng world `(3,4; 5,7; 0)` thì cell thường là `(3,5,0)`. Nhưng nếu Grid dịch `(10,0)` hoặc Tilemap có offset, công thức tự floor thế giới sẽ trả sai, trong khi `WorldToCell` xử lý transform/layout của Tilemap.

### 7.1. Tâm ô và nơi đặt nhân vật

`tilemap.GetCellCenterWorld(cell)` trả vị trí world của **tâm ô** theo Tilemap/Grid. Dùng khi đặt marker, spawn VFX hay chọn vị trí gần đúng cho NPC bước qua ô. Tuy nhiên sprite có pivot lệch, tile anchor và collider shape có thể khiến vị trí **hình vẽ/chân nhân vật** không trùng tâm hình học mong đợi; kiểm tra bằng gizmo/Scene View.

### 7.2. Bounds không bằng số ô đã vẽ

`tilemap.cellBounds` cho vùng bounds dạng hình hộp chứa các ô mà Tilemap quản lý; **có thể bao gồm nhiều ô rỗng**. Đừng tính số ô đất bằng `cellBounds.size.x * cellBounds.size.y` nếu level có lỗ/đường chéo.

Khi cần duyệt vùng, xét `tilemap.HasTile(cell)`/`GetTile(cell)` từng ô; với level rất lớn, tránh quét lại toàn bộ bounds mỗi frame. API `CompressBounds` có thể thay đổi bounds của Tilemap theo nội dung; **không nên coi cellBounds.origin là ID gameplay ổn định** khi map được sửa.

## 8. Tách dữ liệu tĩnh của Tile với trạng thái runtime của từng ô

Giả sử toàn bộ ô **lava** đều gây 10 sát thương mỗi giây. Đó là **quy tắc của loại ô**, có thể lưu trong một `ScriptableObject`. Nhưng việc **ô lava ở (8,4) đã nguội**, hay một ô đã được đào hết quặng, là **trạng thái của vị trí cụ thể trong trận/save game**.

| Dữ liệu | Ví dụ | Nơi sở hữu phù hợp |
| --- | --- | --- |
| **Tile asset** | Sprite lava, collider type, tint. | Project asset dùng chung. |
| **Tile definition** | `id="terrain.lava"`, `walkable=false`, `damagePerSecond=10`. | ScriptableObject metadata của loại tile. |
| **Cell runtime state** | Lava ở ô `(8,4)` đã nguội hoặc cầu ở ô `(3,6)` đang bị khóa. | Dictionary/grid state thuộc một level instance. |
| **Dynamic actor state** | HP hiện tại của Player, vị trí enemy. | Actor/component của gameplay, không đặt trong Tile asset. |
| **Scene placement** | Ở `(8,4)` có tile nào; lớp Ground/Obstacles nào chứa nó. | Tilemap scene/prefab hoặc level data được tải. |

**Không ghi** `lavaDefinition.damagePerSecond = 0` khi một ô nguội: thao tác đó có thể khiến **mọi ô lava** đổi behavior. Thay vào đó, đổi **cell state**, đổi tile trong một Tilemap layer hoặc lưu một override theo tọa độ.

### 8.1. Cấu hình metadata bằng ScriptableObject

Tạo file **`TileCellDefinition.cs`** trong project học tập:

```csharp
using UnityEngine;
using UnityEngine.Tilemaps;

public enum CellTerrainKind
{
    Ground,
    Water,
    Lava,
    Wall
}

[CreateAssetMenu(
    fileName = "TileCellDefinition",
    menuName = "Game 2D/Tile Cell Definition")]
public sealed class TileCellDefinition : ScriptableObject
{
    [SerializeField] private string stableId = "terrain.ground";
    [SerializeField] private TileBase tileAsset;
    [SerializeField] private CellTerrainKind kind;
    [SerializeField] private bool walkable = true;
    [SerializeField, Min(1)] private int movementCost = 1;
    [SerializeField, Min(0f)] private float damagePerSecond;

    public string StableId => stableId;
    public TileBase TileAsset => tileAsset;
    public CellTerrainKind Kind => kind;
    public bool Walkable => walkable;
    public int MovementCost => movementCost;
    public float DamagePerSecond => damagePerSecond;

    private void OnValidate()
    {
        movementCost = Mathf.Max(1, movementCost);
        damagePerSecond = Mathf.Max(0f, damagePerSecond);
    }
}
```

Ví dụ tạo các asset:

| Definition | Tile Asset | Walkable | Movement Cost | Damage/s |
| --- | --- | --- | ---: | ---: |
| `D_Grass` | `T_Grass` | true | 1 | 0 |
| `D_Mud` | `T_Mud` | true | 3 | 0 |
| `D_Water` | `T_Water` | false | 1 | 0 |
| `D_Lava` | `T_Lava` | false | 1 | 10 |
| `D_Wall` | `T_Wall` | false | 1 | 0 |

**Dữ kiện trên chỉ để minh họa.** Một game cho phép đi trong nước/lava có thể đặt Walkable true và dùng hazard/damage riêng; `Walkable` không phải thuộc tính có sẵn của `TileBase`. Hơn nữa **damage/s theo tên** cần có logic thời gian thực chính xác; metadata tự nó **không gây damage**.

### 8.2. Một loại Tile asset nên có một định nghĩa cơ bản

Trong mô hình này, quan hệ **`TileBase -> TileCellDefinition`** là một-một ở cấp dữ liệu mặc định. Nếu hai ô cùng dùng `T_Grass` nhưng một ô là “đường an toàn” còn ô kia là “bẫy ẩn”, không thể suy hai ý nghĩa khác nhau chỉ từ `T_Grass`. Dùng thêm **overlay gameplay Tilemap**, cell overrides hoặc một nguồn level data theo tọa độ.

Nếu game dùng **RuleTile** để đổi sprite theo hàng xóm, `GetTile(cell)` thường trả lại **TileBase asset** đại diện cho RuleTile, không phải sprite cuối đang được chọn. Logic phải dựa trên **metadata của loại tile** hoặc lớp dữ liệu riêng; không suy behavior bằng tên Sprite sau khi RuleTile tự nối cạnh.

## 9. C# truy vấn Tilemap và metadata theo vị trí world

Tạo file **`TilemapCellQuery.cs`** và gắn trên GameObject `Level01`. Mẫu này đọc hai Tilemap: `Ground` là lớp có metadata; `Obstacles` là lớp đặt tường chặn đi, kể cả khi Ground bên dưới vẫn có grass.

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Tilemaps;

public sealed class TilemapCellQuery : MonoBehaviour
{
    [Header("Scene")]
    [SerializeField] private Tilemap groundMap;
    [SerializeField] private Tilemap obstaclesMap;

    [Header("Tile definitions")]
    [SerializeField] private TileCellDefinition[] definitions;

    private readonly Dictionary<TileBase, TileCellDefinition>
        definitionsByTile = new Dictionary<TileBase, TileCellDefinition>();

    private void Awake()
    {
        BuildLookup();
    }

    private void BuildLookup()
    {
        definitionsByTile.Clear();
        if (definitions == null) return;

        foreach (TileCellDefinition definition in definitions)
        {
            if (definition == null || definition.TileAsset == null)
                continue;

            TileBase tile = definition.TileAsset;
            if (definitionsByTile.ContainsKey(tile))
            {
                Debug.LogError(
                    "Một TileAsset có nhiều definition: " +
                    tile.name, this);
                continue;
            }

            definitionsByTile.Add(tile, definition);
        }
    }

    // Trả false khi không có Ground Tile hoặc chưa được khai báo
    // definition. Không tự coi ô không biết là ô có thể đi.
    public bool TryGetAtWorld(
        Vector3 worldPosition,
        out Vector3Int cell,
        out TileCellDefinition definition)
    {
        cell = default;
        definition = null;

        if (groundMap == null)
            return false;

        cell = groundMap.WorldToCell(worldPosition);
        TileBase tile = groundMap.GetTile(cell);
        if (tile == null)
            return false;

        return definitionsByTile.TryGetValue(tile, out definition);
    }

    public bool CanEnterAtWorld(Vector3 worldPosition)
    {
        if (!TryGetAtWorld(worldPosition,
                out Vector3Int cell,
                out TileCellDefinition definition))
            return false;

        if (!definition.Walkable)
            return false;

        // Chỉ đúng khi Ground và Obstacles chia sẻ cùng Grid
        // và phép ánh xạ cell của hai Tilemap tương thích.
        return obstaclesMap == null || !obstaclesMap.HasTile(cell);
    }

    public bool TryGetCellCenter(
        Vector3 worldPosition,
        out Vector3 centerWorld)
    {
        centerWorld = default;
        if (groundMap == null) return false;

        Vector3Int cell = groundMap.WorldToCell(worldPosition);
        if (!groundMap.HasTile(cell)) return false;

        centerWorld = groundMap.GetCellCenterWorld(cell);
        return true;
    }

    [ContextMenu("Rebuild Tile Definitions")]
    private void RebuildLookup() => BuildLookup();
}
```

### 9.1. Kiểm tra kết quả bằng script nhỏ

Tạo file **`TileCellProbe.cs`**:

```csharp
using UnityEngine;

public sealed class TileCellProbe : MonoBehaviour
{
    [SerializeField] private TilemapCellQuery level;
    [SerializeField] private Transform marker;

    [ContextMenu("Inspect Marker Cell")]
    public void InspectCell()
    {
        if (level == null || marker == null)
        {
            Debug.LogWarning(
                "Cần gán Level và Marker.", this);
            return;
        }

        if (!level.TryGetAtWorld(
                marker.position, out Vector3Int cell,
                out TileCellDefinition definition))
        {
            Debug.LogWarning(
                "Ô chưa có Ground tile/definition.", this);
            return;
        }

        Debug.Log(
            "Cell=" + cell +
            "; type=" + definition.Kind +
            "; id=" + definition.StableId +
            "; walkable=" + level.CanEnterAtWorld(marker.position) +
            "; moveCost=" + definition.MovementCost +
            "; damagePerSecond=" + definition.DamagePerSecond,
            this);
    }
}
```

**Cách chạy thử:**

1. Gán `Ground`, `Obstacles` và danh sách definitions cho `TilemapCellQuery`.
2. Đảm bảo mỗi TileBase trên Ground cần kiểm tra đều có **một definition** tương ứng, không trùng.
3. Tạo GameObject `Marker`, kéo `TileCellProbe` và gán reference.
4. Trong Play Mode, đặt Marker lên grass, mud, lava và một ô có wall phủ lên Ground; chạy **Inspect Marker Cell** từ context menu.
5. Kiểm tra `Walkable`/`MoveCost` của Ground và việc `Obstacles.HasTile(cell)` chặn đường theo dữ liệu level.

**Giới hạn của demo:** `CanEnterAtWorld` là **truy vấn logic ô**, không phải hệ collision, pathfinding hay health component hoàn chỉnh. Nó không xét actor khác đang chiếm ô, dynamic door, Rigidbody2D, diện tích collider của nhân vật hoặc các luật như nhân vật biết bơi/đi trên lava. Combat/hazard system vẫn phải quyết định khi nào trừ HP và phải kiểm tra quyền di chuyển cuối cùng.

### 9.2. Đồng bộ tọa độ của nhiều Tilemap

Code demo dùng cùng một `Vector3Int cell` để truy vấn Ground và Obstacles. Điều này **chỉ đúng** khi hai Tilemap có mapping cell tương thích (thường là cùng Grid, cùng Cell Size/Layout, child Transform không offset/rotate/scale bất thường).

Nếu hai map **khác Grid/Transform hoặc hệ ô**, phải chuyển **vị trí world** qua `obstaclesMap.WorldToCell(worldPosition)` trước khi `HasTile`; không chia sẻ nguyên cell key một cách mù quáng.

### 9.3. Lỗi vì vị trí lấy mẫu sai

Với game top-down, điểm thích hợp có thể là **vị trí chân nhân vật hoặc điểm gameplay anchor**, không phải center sprite có độ lệch lớn. Với platformer, muốn biết chân đứng trên đất, một cell center test có thể chưa đủ: cần Physics2D ground check/collider và các ô cạnh nhau. Dùng Tilemap query để xác định **loại địa hình**, Physics2D để xác nhận **tiếp xúc và va chạm**.

## 10. Thay một ô ở runtime mà không sửa Tile asset

Khi Player phá một bức tường ở ô `(7, 3, 0)`, thay đổi thuộc **level instance**, không thuộc tài nguyên mẫu `T_Wall`. API đúng là `obstaclesMap.SetTile(cell, null)` hoặc `SetTile(cell, replacementTile)`; không sửa `T_Wall.sprite`/`T_Wall.colliderType` lúc game đang chạy.

Tạo file **`TilemapRuntimeEditor.cs`** trong dự án học tập:

```csharp
using UnityEngine;
using UnityEngine.Tilemaps;

public sealed class TilemapRuntimeEditor : MonoBehaviour
{
    [SerializeField] private Tilemap editableMap;
    [SerializeField] private TileBase replacementTile;
    [SerializeField] private Transform marker;

    [ContextMenu("Replace Marker Cell")]
    public void ReplaceAtMarker()
    {
        if (editableMap == null || marker == null
            || replacementTile == null)
        {
            Debug.LogWarning(
                "Thiếu Tilemap, marker hoặc replacement.", this);
            return;
        }

        Vector3Int cell =
            editableMap.WorldToCell(marker.position);

        editableMap.SetTile(cell, replacementTile);
        // Chỉ thay placement trong Tilemap scene instance.
    }

    [ContextMenu("Erase Marker Cell")]
    public void EraseAtMarker()
    {
        if (editableMap == null || marker == null)
            return;

        Vector3Int cell =
            editableMap.WorldToCell(marker.position);
        editableMap.SetTile(cell, null);
    }
}
```

**Kết quả mong đợi:** khi thay một tile ở một cell, các cell khác vẫn giữ tile cũ. Nếu tile mới/ô bị xóa có collider type khác và Tilemap có `TilemapCollider2D`, Unity sẽ cần cập nhật collider theo cơ chế runtime; không xem đây là thao tác miễn phí nếu thay hàng nghìn ô mỗi frame.

**Bản đồ save game:** việc dùng `SetTile` khi chơi **không tự lưu bền** sang lần chạy sau. Nếu cần lưu một cánh cửa đã bị phá, lưu **level ID + layer/Tilemap ID + cell coordinate + tile/state ID** vào hệ save/load, rồi áp lại sau khi load scene. Không dựa vào index của `TileBase` trong Inspector như một ID bền vững nếu thứ tự asset có thể đổi.

### 10.1. Trạng thái ô runtime theo tọa độ

Một cấu trúc riêng cho trạng thái động có thể là:

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class LevelCellRuntimeState
{
    // Mẫu cho MỘT Tilemap/lớp cụ thể trong một level instance.
    private readonly HashSet<Vector3Int> cooledLavaCells =
        new HashSet<Vector3Int>();

    public bool IsLavaCooled(Vector3Int cell)
        => cooledLavaCells.Contains(cell);

    public void SetLavaCooled(Vector3Int cell, bool cooled)
    {
        if (cooled) cooledLavaCells.Add(cell);
        else cooledLavaCells.Remove(cell);
    }
}
```

Đây là **class dữ liệu C#** minh họa, không tự được Unity serialize thành save file. Với nhiều Tilemap khác nhau có thể cùng coordinate `(3, 5, 0)`, cần thêm **layer/level key** khi gom vào chung một database. **Không lưu trực tiếp runtime state vào ScriptableObject asset** như một cách làm save bền vững.

## 11. Sinh level, địa hình nhiều lớp và RuleTile

Một màn chơi lớn có thể được tác giả vẽ tay hoặc sinh bằng thuật toán. Quy trình kết hợp:

```text
Level seed / authored layout
          |
          v
  Dữ liệu ô địa hình (Ground)
          |
          +--> Tilemap Ground (visual)
          +--> Tilemap Obstacles (collision)
          +--> Tilemap Decorations (visual)
          +--> Runtime cell state / spawn markers
          |
          v
     Kiểm tra đi lại + gameplay + build
```

Để sinh theo dữ liệu:

1. Tạo mảng/grid ID địa hình dưới dạng cấu trúc dữ liệu thuần (ví dụ `Grass`, `Wall`, `Lava`).
2. Ánh xạ ID tới TileBase hợp lệ ở từng **lớp**; không dựa vào Sprite name để suy loại.
3. Ghi tile hàng loạt bằng `SetTilesBlock` hoặc batch thích hợp.
4. Dựng/đặt prefab actor, item, door và trigger sau khi biết cấu trúc tĩnh.
5. Chạy kiểm tra connectivity/đường đi, vùng spawn hợp lệ, vị trí exit, hazard và collider trước khi bắt đầu gameplay.
6. Lưu seed/config ID để tái hiện map, đồng thời xác định thay đổi runtime nào phải được save riêng.

### 11.1. Không dùng RuleTile thay thế thuật toán layout

RuleTile giải quyết việc **vẽ mép/góc theo hàng xóm**; nó không tự bảo đảm đường nối giữa spawn và exit. Nếu level sinh ngẫu nhiên, cần một **bước kiểm tra gameplay**: có đường đi hợp lệ? Không có tường chắn cửa? Các hazard có đặt trên lối buộc phải đi mà chưa có cơ chế vượt qua không?

### 11.2. Tilemap và prefab cùng tồn tại

Vật thể tương tác phức tạp có thể đặt bằng **prefab** ở vị trí tâm ô; Tilemap vẫn lưu nền/đường và thông tin loại địa hình. Với một cây chỉ là hình trang trí, Tilemap tiết kiệm hierarchy; với cây có HP, loot, animation và âm thanh khi bị chặt, prefab thường rõ vòng đời hơn. Tránh tạo GameObject cho từng cell chỉ để truy vấn walkable: dữ liệu ô là đủ.

## 12. Hiệu năng và giới hạn trên thiết bị đích

Tilemap thường giúp giảm số GameObject/SpriteRenderer so với cách đặt từng sprite, nhưng **không biến level thành miễn phí**.

| Chi phí | Tình huống làm nặng | Cách đánh giá/tối ưu |
| --- | --- | --- |
| **TilemapRenderer** | Nhiều layer, vật liệu/atlas khác nhau, transparent overdraw. | Profiler/Frame Debugger, Sprite Atlas và sorting hợp lý. |
| **Collider2D** | Hàng nghìn ô chặn và cập nhật liên tục. | TilemapCollider2D + CompositeCollider2D khi phù hợp, kiểm tra hình học. |
| **Runtime SetTile** | Sửa nhiều ô mỗi frame, phát sinh refresh/collider rebuild. | Batch thay đổi, chỉ cập nhật vùng bẩn, không thay tile khi không đổi. |
| **Tile assets/Textures** | Nhiều texture nhỏ riêng lẻ, format/nén không phù hợp. | Sprite Atlas/packing, texture import theo PC/Android. |
| **Animation/RuleTile** | Tile tự động cập nhật hoặc rules phức tạp với nhiều ô. | Đo thời điểm refresh, giới hạn vùng cần thay. |
| **CPU Query** | Quét toàn bộ bounds mỗi Update để tìm địa hình dưới chân. | Chỉ truy vấn khi actor chuyển cell, cache và invalidation khi thay map. |
| **Sorting/Transparency** | Nhiều sprite lớn/đồ trang trí che nhau. | Giảm overdraw, chia layer có mục đích, kiểm tra GPU. |
| **Memory/Load** | Level quá lớn, atlas chưa phù hợp, nhiều scene nạp đồng thời. | Memory Profiler, phân chia level/streaming nếu cần. |

### 12.1. Một phép ước lượng đơn giản

Giả sử một level có **200 × 100 = 20.000 ô** địa hình. Nếu mỗi ô là một GameObject với SpriteRenderer và Collider2D riêng, Hierarchy có thể lên tới **20.000 GameObject** trước cả Player/NPC. Tilemap tránh mô hình “mỗi tile một GameObject” cho những ô đơn giản, nhưng vẫn phải xử lý số tile, mesh/texture, cập nhật collider và nội dung màn hình.

**Không suy rằng 20.000 tile luôn nhanh trên mọi Android.** Cảnh có nhiều tile không nằm trong camera, vật liệu và texture atlas hợp lý sẽ khác cảnh đầy sprite trong suốt phủ màn hình.

### 12.2. Kiểm thử hiệu năng có giá trị

1. Dựng **scene đại diện** với số tile/layer, camera và sprite thực tế.
2. Chạy **player build PC/Android**; giữ cố định resolution, render pipeline, quality và tuyến camera.
3. Đo **CPU main/render thread**, GPU frame time khi khả dụng, p95/p99 frame, Draw Calls/SetPass, memory và vật lý 2D.
4. Thử **TilemapRenderer** ở chế độ phù hợp với pipeline/sorting hiện tại; không tuyên bố một mode luôn nhanh hơn.
5. Bật/tắt composite collider có kiểm soát, so collider geometry và chi phí Physics2D.
6. Đặt bài test thay đổi 100 ô trong một frame so với 100 ô chia thành nhiều frame hoặc batch, đo spike/collider update.
7. Test trên **máy thấp nhất phải hỗ trợ**, không chỉ Unity Editor và máy dev.

Game nhắm **60 FPS** có khoảng **16,67 ms/frame**; 30 FPS khoảng **33,33 ms/frame** cho **toàn bộ** render, physics, gameplay, UI và audio. Không lấy toàn bộ ngân sách đó làm ngân sách Tilemap.

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Không thấy cửa sổ Tile Palette | Chưa cài **2D Tilemap Editor** hoặc menu khác theo phiên bản. | Package Manager, Window > 2D > Tile Palette. |
| Kéo sprite vào Palette bị lệch ô | PPU, cell size, sprite slicing/pivot hoặc sheet padding sai. | Sprite Editor, Grid, Transform, Tile Anchor. |
| Vẽ vào nhầm layer | Active Tilemap trong Tile Palette không phải Ground/Obstacles mong muốn. | Chọn lại Active Tilemap và kiểm tra Hierarchy. |
| Tile không xuất hiện | Tilemap Renderer, Sprite, Sorting Layer/Order, camera culling mask hoặc material. | Kiểm tra render pipeline, camera, renderer settings. |
| Nhân vật bị tile “chui qua” | Tile collider type None, thiếu TilemapCollider2D hoặc layer matrix sai. | Physics 2D Debugger, Rigidbody2D/Collider2D. |
| Player vướng cạnh giữa hai tile | Nhiều collider cạnh rời hoặc hình học sprite không đều. | CompositeCollider2D, Geometry Type, Collider Type và shape. |
| Nước/lava có sprite nhưng không gây hiệu ứng | Chỉ có visual tile, chưa có hazard metadata/gameplay logic. | Mapping definition/cell state, trigger/hit logic. |
| WorldToCell trả ô lệch | Dùng floor manual, sai Grid transform/Cell Size/Layout hoặc sampling point. | Dùng API của Tilemap đúng, kiểm tra anchor. |
| Vẽ lại 1 ô làm toàn bộ ô đổi màu | Sửa Tile asset dùng chung hoặc material shared. | Chỉ sửa Tilemap cell hoặc dùng tile variant/override. |
| RuleTile không tự nối góc | Luật neighbor/refresh bị thiếu hoặc dùng sai loại Tile. | RuleTile Rules, Tilemap refresh, phiên bản Extras. |
| GetTile trả null mặc dù “nhìn thấy đất” | Đang đọc sai Tilemap layer; tile hiện trên một Tilemap khác. | Xác nhận map reference và cell trong từng layer. |
| AI bị chặn dù trên hình là grass | Obstacles layer có tile ẩn hoặc metadata walkable=false. | Log Ground/Obstacles theo cell và kiểm tra collider. |
| Ô mới chưa cập nhật Physics2D ngay | Collider rebuild có thể chờ bước xử lý hoặc cần làm tươi theo API tương ứng. | Kiểm tra physics step, TilemapCollider2D/Composite update. |
| Game lag khi đào 500 ô | Rebuild Tilemap/collider quá nhiều lần. | Batch changes, cache/invalidation, profile. |
| Save load làm cửa “đóng lại” | Chỉ dùng SetTile runtime mà không lưu state. | Save layer + cell + tile/state ID, replay khi load. |
| Android vẽ sai/sprite nhòe | Texture filtering/PPU/atlas, camera pixel-perfect, compression hoặc graphics settings. | Player build, ảnh so sánh và import overrides. |

## 14. Bài thực hành: xây màn hang động 20 × 12 ô

**Bối cảnh giả định:** Nhóm đang làm game Unity 2D kiểu top-down. Level `Cave01` có **20 cột × 12 hàng**, mỗi ô **1 × 1 world unit**; sprite sheet có tile **16 × 16 px**, PPU = **16**, Grid Rectangular đặt tại world origin, Cell Size (1,1), Tilemap child không bị offset/scale khác. Camera Orthographic Size 6. Player bắt đầu ở cell `(2, 2, 0)`, cửa thoát ở `(18, 9, 0)`. Có nền đất/cỏ, tường đá, bùn giảm tốc và lava gây sát thương theo logic game. Game nhắm **60 FPS trên PC** và **30 FPS trên Android**.

**Giả định dữ liệu:**

| Tile ID | Walkable | MoveCost | Damage/s | Lớp đề xuất |
| --- | --- | ---: | ---: | --- |
| `terrain.grass` | true | 1 | 0 | Ground |
| `terrain.mud` | true | 3 | 0 | Ground |
| `terrain.lava` | false | 1 | 10 | Ground/HazardVisual |
| `terrain.wall` | false | 1 | 0 | Obstacles |

Các ô Ground còn có thể bị Obstacles phủ lên. Lava trong bài này **không cho đi vào**, vì thế `Damage/s` của lava là dữ liệu được dùng khi một actor **có cơ chế đặc biệt đi vào hoặc chạm vùng lava**; không có nghĩa mọi Player đang đứng ngoài lava tự mất máu.

**Yêu cầu:**

1. Vẽ hierarchy có Grid và ít nhất **Ground, Obstacles, HazardVisual, AboveCharacters**; mô tả Tilemap nào cần TilemapCollider2D và Sorting Order.
2. Nêu quy trình import `Terrain_16px.png`, Sprite Mode, Slice, PPU, tạo Tile Palette và cách dùng brush/fill để vẽ.
3. Với Grid giả định ở origin, xác định cell của world position `(7,4; 3,2; 0)` và giải thích vì sao code thật vẫn phải dùng `WorldToCell`.
4. Cấu hình `TileCellDefinition` cho grass/mud/lava; giải thích vì sao `CurrentHP` hoặc “lava ở ô (8,4) đã nguội” không nên đặt trong Tile asset.
5. Mô tả cách truy vấn có thể đi từ world position qua `Ground.GetTile`, `definitionsByTile` và `Obstacles.HasTile`.
6. Giả sử Player tiêu tốn **1 điểm thể lực cho mỗi MoveCost** của ô bước vào: đi qua **4 ô grass** và **3 ô mud**, tổng chi phí là bao nhiêu? Đây là **luật giả định riêng của bài**, không phải tính năng tự có của Tilemap.
7. Khi bức tường ở cell `(7,3,0)` bị phá, mô tả cách đổi scene placement và lưu trạng thái để load game đúng.
8. Đề xuất ít nhất **sáu test** gồm collider, RuleTile, sprite sorting, tile data lookup, đổi runtime tile, save/load và hiệu năng ở 20.000 cell trên Android.

### Gợi ý tự đối chiếu

- `Terrain_16px.png` nhập Sprite Multiple, Slice 16 × 16, PPU 16. Grid Cell Size (1,1) giúp một tile tự nhiên chiếm một cell khi không có scale/anchor khác.
- Với giả định world/cell chuẩn, `(7,4; 3,2; 0)` nằm trong cell `(7,3,0)`; thực tế dùng `WorldToCell` vì Grid có thể dịch, scale, rotate hoặc dùng layout khác.
- `MoveCost = 4×1 + 3×3 = 13` điểm thể lực; chi phí này do game sử dụng `TileCellDefinition`, không do Tilemap tự tính.
- Phá tường: `Obstacles.SetTile(new Vector3Int(7,3,0), null)`, xác minh collider mới và lưu một sự kiện/override theo LevelID+LayerID+Cell+TileID/State.
- Tile asset giữ sprite/collider defaults, definition giữ quy tắc loại địa hình, runtime state giữ thay đổi riêng của từng ô. Player HP và cooldown do actor systems sở hữu.
- Test đạt khi Wall chặn di chuyển, Ground không vô tình chặn, Tile Palette không vẽ nhầm layer, query đúng tại các ô biên, runtime change không sửa Tile asset và player build đạt ngân sách.

## 15. Checklist trước khi đưa Tilemap vào game thật

- [ ] Sprite sheet được cắt đúng, PPU và Grid Cell Size nhất quán, không tạo khe/tile chồng nhau.
- [ ] Có Tile Palette và folder lưu Tile assets rõ ràng; không nhầm palette với scene Tilemap.
- [ ] Grid và các Tilemap được tách lớp có chủ đích: nền, tường, foreground, trang trí/hazard.
- [ ] Sorting Layer/Order (hoặc y-sort) phù hợp camera 2D top-down/platformer/isometric của game.
- [ ] Tile.ColliderType, TilemapCollider2D, Rigidbody2D/CompositeCollider2D và Physics 2D Layer Matrix được kiểm tra.
- [ ] RuleTile/AnimatedTile chỉ được dùng nếu package tương thích đã được cài; tile rules không thay metadata gameplay.
- [ ] Code dùng `WorldToCell`, `GetCellCenterWorld`/`GetTile` thay vì floor tọa độ world bằng tay.
- [ ] Không tính số tile bằng diện tích cellBounds khi còn ô rỗng; không dùng CompressBounds làm thay đổi ID gameplay.
- [ ] Dữ liệu tĩnh của loại tile tách khỏi runtime state theo vị trí, đồng thời actor HP/inventory nằm ở owner phù hợp.
- [ ] Các loại TileBase có metadata được ánh xạ nhất quán; khi thiếu dữ liệu, hệ thống fail-safe thay vì tự coi ô trống là đi được.
- [ ] Thao tác runtime dùng `Tilemap.SetTile`/batch, không sửa shared Tile asset khi chỉ đổi một cell.
- [ ] Save/load lưu LevelID, layer, cell và state/TileID bền vững; thay tile trong Play Mode không tự được lưu.
- [ ] Các prefab gameplay (door, enemy, item) có vòng đời riêng; Tilemap dùng cho cấu trúc lặp lại.
- [ ] Có test biên/corner, khoảng trống, nhiều Tilemap, sorting, RuleTile, collider và runtime updates.
- [ ] Đã đo CPU/GPU/Physics2D, memory, texture atlas và p95/p99 frame time trên PC/Android hoặc thiết bị phát hành.

**Ghi nhớ:** **Grid** quyết định hệ tọa độ, **Tilemap** giữ vị trí các ô, **Tile Palette** giúp vẽ, còn **Tile asset** chứa mẫu hình ảnh/collider. Khi gameplay cần biết ô nào đi được, nguy hiểm hoặc đã thay đổi, hãy đưa logic đó vào **metadata và trạng thái runtime riêng**, truy vấn bằng API Tilemap và kiểm tra với Physics2D. Cách tổ chức này giúp level dễ mở rộng, prefab không bị sửa ngoài ý muốn và hiệu năng có thể đo/kiểm soát trên thiết bị đích.

## Tài liệu tham khảo chính thức

- [Unity Manual — Tilemaps](https://docs.unity3d.com/Manual/Tilemap.html): tổng quan hệ thống Tilemap 2D.
- [Unity Manual — Creating Tilemaps](https://docs.unity3d.com/Manual/Tilemap-CreatingTilemaps.html): tạo Grid, Tilemap và Tile Palette.
- [Unity Manual — Tile Palette](https://docs.unity3d.com/Manual/Tilemap-Palette.html): công cụ tác giả tile trong Editor.
- [Unity 2D Tilemap Editor package](https://docs.unity3d.com/Packages/com.unity.2d.tilemap@1.0/manual/index.html): công cụ Grid/Tilemap/Palette theo package.
- [Unity 2D Tilemap Extras](https://github.com/Unity-Technologies/2d-extras): RuleTile, AnimatedTile và các công cụ mở rộng.
- [Unity Scripting API — Tilemap](https://docs.unity3d.com/ScriptReference/Tilemaps.Tilemap.html): `GetTile`, `SetTile`, `HasTile`, `cellBounds` và các API thao tác ô.
- [Unity Scripting API — GridLayout.WorldToCell](https://docs.unity3d.com/ScriptReference/GridLayout.WorldToCell.html): chuyển đổi tọa độ world sang cell.
- [Unity Manual — Tilemap Collider 2D](https://docs.unity3d.com/Manual/class-TilemapCollider2D.html): va chạm từ hình dạng ô.
- [Unity Manual — Composite Collider 2D](https://docs.unity3d.com/Manual/class-CompositeCollider2D.html): gộp collider, cấu hình geometry/composite.
- [Unity Manual — Sprite Editor](https://docs.unity3d.com/Manual/SpriteEditor.html): slicing, pivot và import Sprite.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU/GPU/physics/memory trên thiết bị mục tiêu.

> Menu công cụ 2D, package và trường **Composite Operation/Used By Composite** có thể khác theo phiên bản Unity. Trước khi dùng trong dự án thật, hãy đối chiếu tài liệu đúng **Editor và package version**, kiểm tra dữ liệu tile/collider bằng scene thực tế và xác minh hiệu năng với player build trên thiết bị đích.
