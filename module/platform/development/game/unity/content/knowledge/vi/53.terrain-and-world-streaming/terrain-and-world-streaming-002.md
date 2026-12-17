# Tô lớp đất đá theo độ dốc và kiểm tra tỷ lệ lặp của họa tiết trên đường mòn trong Unity

> **Chương:** Địa hình và tải vùng chơi  
> **Phạm vi GAME_UNITY:** Xây dựng địa hình, scene, GameObject, prefab, C#/MonoBehaviour, vật liệu/ánh sáng và nội dung của thế giới game; đánh giá hiển thị, va chạm và hiệu năng ở thiết bị đích. Bài tập trung vào **Unity Terrain + Terrain Layers + alphamap/splatmap** cho đất/đá và đường mòn. Việc tải địa hình theo vùng chỉ được xét ở chỗ liên quan đến đường nối giữa các Terrain tiles, bộ nhớ và cấu hình vật liệu; bài không triển khai hệ world streaming hoàn chỉnh.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **heightmap/độ dốc hình học**, **Terrain Layer** (texture/material data) và **alphamap** (trọng số trộn lớp) khi tạo bề mặt địa hình.
2. Tạo các layer cỏ/đất/đá trong Terrain Inspector, dùng **Paint Texture** và hiểu giới hạn khi tô tay bằng brush.
3. Tính độ dốc từ `TerrainData.GetSteepness(u, v)` theo độ, thiết kế ngưỡng đất → đá có vùng chuyển tiếp thay vì một ranh giới sắc.
4. Tạo mask đường mòn từ một polyline trên mặt phẳng XZ, trộn với slope mask nhưng **không làm đường đất chạy xuyên vách đứng**.
5. Sử dụng Editor C# để ghi `TerrainData.SetAlphamaps` an toàn, kiểm thứ tự layers, số chiều mảng, shared asset và Undo.
6. Hiểu `TerrainLayer.tileSize` theo **đơn vị thế giới**, ước lượng số lần texture lặp và phát hiện pattern quá dày, quá lớn, trượt hướng ở đoạn cua.
7. Kiểm đường nối giữa Terrain tiles, độ phân giải alphamap, shader/normal/mask và GPU/memory trên PC, Android.
8. Hoàn thành một bài thực hành có tọa độ, độ dốc, bán kính đường mòn, kích thước tile và các phép tính tự đối chiếu.

## 1. Bức tranh tổng thể: hình học, lớp bề mặt và đường đi

Giả sử người chơi băng qua một dãy đồi: mặt đồi thoải phủ cỏ và đất; phần sườn đá dốc cần nhiều đá lộ ra; đường mòn hẹp có lớp đất đậm hơn để **định hướng thị giác**. Cùng lúc, texture đất không được phóng to đến mức từng viên sỏi lớn bằng nhân vật, cũng không lặp dày tạo họa tiết “bàn cờ”.

Trong Unity Terrain, có ít nhất ba hệ quyết định kết quả:

```text
                    Heightmap / Terrain Geometry
                             |
                     Surface normal / slope
                             |
                 Slope mask: đất ↔ đá
                             |
    World XZ polyline ---> Trail distance / edge mask
                             |
            Trộn trọng số Grass / Dirt / Rock
                             |
                   Terrain alphamap weights
                             |
       Terrain Layers (albedo, normal, mask, tileSize)
                             |
               Terrain material / render pipeline
                             |
                  Pixels ở camera / thiết bị
```

**Tô texture không thay đổi hình học.** Nếu đường mòn cắt ngang vách 65°, việc sơn Dirt không làm mặt đất bớt dốc cho người chơi. Cần sửa heightmap, chọn tuyến khác, thêm bậc thang/cầu hoặc thay thiết kế di chuyển; texture chỉ giải quyết việc biểu diễn bề mặt.

### 1.1. Những thành phần cần phân biệt

| Thành phần | Dữ liệu | Tác động |
| --- | --- | --- |
| **Heightmap** | Lưới cao độ, TerrainData heightmap resolution. | Hình học, normals/độ dốc, vật lý địa hình. |
| **Terrain Layer** | Asset gắn diffuse/albedo, normal/mask map, `tileSize` và `tileOffset`. | Một loại bề mặt và cách UV lặp. |
| **Alphamap/splatmap** | Trọng số pha của mỗi layer tại một ô bề mặt. | Cỏ/đất/đá xuất hiện ở đâu và pha bao nhiêu. |
| **Texture import settings** | Số pixel, compression, mipmaps, sRGB/normal map. | Độ sắc nét, artifact, RAM/VRAM. |
| **Terrain material/shader** | Built-in/URP/HDRP Terrain shader phù hợp. | Cách trộn layer, lighting, normal/mask. |
| **Trail path** | Polyline/Bezier/spline world XZ và bề rộng hành lang. | Nơi muốn có đất đường mòn, không phải collider tự động. |

Lưu ý: một *Terrain Layer* không phải một *Unity Layer* dùng cho Physics.Raycast hay culling mask. `TerrainLayer` mô tả **bề mặt**, còn GameObject Layer dùng cơ chế lọc khác.

### 1.2. Kết quả mong đợi

- Chỗ bằng/thoải ưu tiên **Grass**.
- Sườn bắt đầu dốc: pha **Rock** dần, tránh đường biên hình răng cưa.
- Đường mòn trên độ dốc đi lại hợp lý: **Dirt** ở tâm, chuyển mềm ra lớp bên ngoài.
- Ở vách đứng: **Rock** giữ vai trò chính ngay cả khi đường path giả định đi ngang.
- Texture Dirt lặp theo tỉ lệ thế giới đã chọn; khi nhìn gần có chi tiết phù hợp với bước chân/đá vụn.
- Hai Terrain tiles liền kề không lộ sọc hoặc vết đổi màu ở đường nối.

## 2. Thiết lập Terrain và Terrain Layers trong Editor

### 2.1. Chuẩn bị địa hình

1. Tạo Scene thử `HillTrailLab`, thêm Terrain bằng **GameObject > 3D Object > Terrain** (tên menu có thể khác phiên bản).
2. Chọn Terrain, mở **Terrain Inspector > Paint Terrain**. Dùng Raise/Lower/Smooth Height để tạo sườn thoải, đồi đá và một hành lang đủ rộng để đi.
3. Kiểm **TerrainData.size**. Ví dụ `(256 m, 50 m, 256 m)` có nghĩa bề mặt rộng 256 m theo X, 256 m theo Z và chiều cao theo Y tối đa tương ứng với thông số thiết lập.
4. Gắn **Terrain Collider** phù hợp nếu game dùng physics; kiểm nhân vật thực sự đi được trên hành lang, đừng suy từ màu lớp đất.
5. Thống nhất **Terrain material** theo render pipeline của dự án (Built-in, URP, HDRP) trước khi đánh giá texture.

### 2.2. Tạo layer cỏ, đất và đá

Trong **Paint Terrain > Paint Texture**, dùng chức năng **Edit Terrain Layers > Create Layer/Add Layer** để tạo hoặc gắn:

| Thứ tự trong ví dụ | Asset | Texture gợi ý | `tileSize` ban đầu |
| --- | --- | --- | --- |
| **0** | `TL_Grass` | cỏ/đất tự nhiên phủ nền. | `(6, 6) m` |
| **1** | `TL_DirtTrail` | đất nâu, sỏi nhỏ cho đường mòn. | `(4, 4) m` |
| **2** | `TL_Rock` | đá khối/đá vụn ở sườn dốc. | `(5, 5) m` |

`tileSize` là kích thước thế giới dùng cho **một lần lặp texture theo hai trục của Terrain**, không phải kích thước ảnh nguồn theo pixel. `(4,4)` nghĩa là texture Dirt lặp với chu kỳ khoảng **4 m theo X và 4 m theo Z** trên mặt phẳng địa hình. Texture trải trên dốc có thể bị biến dạng khi nhìn theo **chiều dài bề mặt** do Terrain UV thường dựa vào tọa độ XZ phẳng.

Tạo đủ ba Terrain Layer assets và gán vào **đúng thứ tự 0 Grass, 1 Dirt, 2 Rock** nếu muốn chạy mã ở phần 6. Nếu asset đã có nhiều lớp khác, **đừng chạy tool 3 lớp** và vô tình ghi đè snow/mud/moss.

### 2.3. Phần nào tô tay, phần nào tự động?

**Tô tay** phù hợp khi cần:

- Vết bánh xe, đất ở chân cầu, bãi cắm trại và chi tiết kể chuyện.
- Sửa một đoạn dốc có ngữ cảnh nghệ thuật riêng mà công thức slope chưa biết.
- Đẩy nhẹ độ tương phản mép đường mòn hoặc mảng đá vỡ.

**Tự động** hợp lý với:

- Quy tắc phủ đá thống nhất trên sườn có độ dốc cao.
- Nhiều terrain tiles rộng, cần tái sinh bản đồ trọng số cùng tham số.
- Một tuyến đường định nghĩa bằng path/waypoints cần độ rộng nhất quán.
- Kiểm soát chất lượng procedural để artist chỉ retouch sau.

**Luồng khuyến nghị:** sculpt Terrain → tạo layer/scale → procedural pass → artist retouch → QA/Profiler. Một lần chạy procedural lại sau artist retouch có thể **xóa công sửa tay** nếu thuật toán ghi toàn bộ alphamap; phải lưu source, Undo/backup và có kế hoạch chỉ ghi mask riêng hoặc blend với dữ liệu trước nếu dự án yêu cầu.

## 3. Độ dốc từ hình học và ngưỡng phủ đá

### 3.1. Độ dốc nghĩa là gì?

Với vector pháp tuyến đơn vị `n` trên mặt đất, độ dốc so với mặt phẳng ngang có thể viết:

\[
\theta = \arccos(\operatorname{clamp}(n\cdot \hat{y},-1,1))\cdot\frac{180}{\pi}.
\]

`0°` là mặt phẳng ngang, `45°` là sườn nghiêng đáng kể và gần `90°` là vách đứng. Trong Unity Terrain, `TerrainData.GetSteepness(xNormalized, yNormalized)` trả về **góc dốc theo độ** tại vị trí chuẩn hóa trên bề mặt; tham số thứ hai đặt tên `y` trong API nhưng về mặt địa hình tương ứng hướng **Z thế giới**.

```csharp
TerrainData data = terrain.terrainData;
Vector3 origin = terrain.transform.position;

// Ví dụ điểm worldXZ nằm trên Terrain này.
float u = Mathf.Clamp01(
    (worldX - origin.x) / data.size.x);
float v = Mathf.Clamp01(
    (worldZ - origin.z) / data.size.z);

float steepnessDegrees = data.GetSteepness(u, v);
```

**Không truyền world X/Z trực tiếp** vào `GetSteepness`. Hàm mong `u, v` nằm khoảng `0..1`. `TerrainData.size.y` là thang cao độ, không phải tọa độ Z; dùng sai trục là lỗi rất hay gặp.

### 3.2. Ngưỡng đá có vùng hòa trộn

Quy tắc ví dụ:

| Độ dốc | Ý đồ |
| --- | --- |
| **≤ 25°** | Ưu tiên Grass/Dirt, hầu như không có Rock do slope. |
| **25–45°** | Rock tăng dần bằng `SmoothStep`. |
| **≥ 45°** | Rock chiếm phần lớn/hoàn toàn theo mask slope. |

Đặt:

\[
t=\operatorname{clamp01}\left(\frac{\theta-25}{45-25}\right),
\qquad
s=t^2(3-2t).
\]

Trong đó `s` là **trọng số đá theo độ dốc**, từ 0 tới 1. Dùng `SmoothStep` thay vì câu `if(angle>35) Rock=1` giúp bề mặt chuyển tiếp mềm và ít lộ răng cưa khi dữ liệu alphamap có độ phân giải hữu hạn.

Ví dụ theo giả định này:

| `θ` | `t` | `s = 3t²−2t³` |
| ---: | ---: | ---: |
| 20° | 0 | 0 |
| 25° | 0 | 0 |
| 30° | 0,25 | 0,15625 |
| 35° | 0,5 | 0,5 |
| 40° | 0,75 | 0,84375 |
| 45° | 1 | 1 |
| 60° | 1 | 1 |

**Không suy “độ dốc 45° luôn phải là đá” như định luật vật lý.** Đây là quy tắc mỹ thuật của level. Độ dốc cần chơi được còn phụ thuộc character controller, movement speed, friction, camera và ý đồ gameplay. Tách **slope mask để tô** khỏi **walkability mask** để AI/nhân vật di chuyển.

## 4. Mask đường mòn từ path và thứ tự ưu tiên

### 4.1. Đường mòn là một dải trên mặt phẳng XZ

Cho hai waypoint `A=(x₁,z₁)` và `B=(x₂,z₂)`. Với điểm bề mặt `P=(x,z)`, khoảng cách tới đoạn thẳng:

\[
\lambda=\operatorname{clamp01}
\left(\frac{(P-A)\cdot(B-A)}{\|B-A\|^2}\right),
\quad Q=A+\lambda(B-A),
\quad d=\|P-Q\|.
\]

Với nhiều waypoints, lấy `d` nhỏ nhất tới từng đoạn. Điều này tạo đường **gấp khúc theo polyline**; nếu muốn uốn lượn mượt cần thêm điểm hoặc sample spline thành polyline, không mặc định hai điểm tạo đường cong.

### 4.2. Tâm đường, mép mềm và phạm vi

Giả sử đường mòn có:

- **`innerRadius=1,2 m`**: từ tâm tới vùng Dirt gần đầy.
- **`outerRadius=2,0 m`**: qua khoảng 2 m từ tâm, Dirt do path giảm về 0.

Mask:

\[
q(d)=1-\operatorname{SmoothStep}
\left(0,1,\operatorname{InverseLerp}(1{,}2,2{,}0,d)\right).
\]

`q=1` ở tâm/vùng trong, `q=0` ngoài mép; phần giữa được chuyển mềm. Đây là **bề rộng nửa đường**: dải ảnh hưởng toàn phần tối đa `2×2,0=4,0 m`, không phải đường rộng 2 m.

### 4.3. Trộn đất, đá, cỏ không để tổng vượt 1

Nếu chỉ cộng mask `Rock=s` và `Dirt=q`, có chỗ `s+q>1`. Alphamap cần trọng số không âm và nên **chuẩn hóa tổng bằng 1**.

Một phương án đơn giản ưu tiên Rock trên sườn cực dốc:

\[
w_R=s,\qquad
w_D=(1-s)q,\qquad
w_G=(1-s)(1-q).
\]

Ta có:

\[
w_R+w_D+w_G=s+(1-s)(q+1-q)=1.
\]

Ưu điểm: khi `s=1` (vách dốc), `w_D=0`; khi `s=0` và `q=1` (đường đi thoải), `w_D=1`. Ở sườn trung bình, Dirt và Rock pha theo slope; không tạo đường đất vô lý chạy dọc vách.

| Góc dốc | `s` | Path mask `q` | Grass `w_G` | Dirt `w_D` | Rock `w_R` |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 15° | 0 | 1 | 0 | 1 | 0 |
| 15° | 0 | 0 | 1 | 0 | 0 |
| 35° | 0,5 | 0,8 | 0,1 | 0,4 | 0,5 |
| 45° | 1 | 1 | 0 | 0 | 1 |

**Tình huống gameplay:** nếu path phải vượt vách 45°, điều cần sửa là tuyến/hình học (ramp, switchback, cầu), không “ép” lớp Dirt thành 100% trên cliff. Có thể thêm quy tắc cảnh báo waypoint ở slope vượt ngưỡng đi lại để level designer sửa.

## 5. Hiểu alphamap và chi phí chỉnh sửa

### 5.1. Alphamap không phải heightmap

`TerrainData.alphamapWidth` và `alphamapHeight` mô tả số ô trọng số phủ texture theo X và Z. Chúng có thể **khác** độ phân giải heightmap. Một Terrain 256 m với alphamap 512×512 có bước phủ bề mặt xấp xỉ:

\[
\Delta x=\Delta z=\frac{256}{512}=0{,}5\ \mathrm{m/ô}
\]

theo giả định kích thước X/Z bằng nhau. Đây là độ phân giải **pha lớp**, không phải độ phân giải hình học hay kích thước texel trong ảnh Albedo 1024×1024.

```text
TerrainData
├── Heightmap: cao độ tại grid riêng
├── Alphamaps: [Z, X, TerrainLayerIndex]
│     cell [25, 40, 0] = Grass 0.2
│     cell [25, 40, 1] = Dirt  0.7
│     cell [25, 40, 2] = Rock  0.1
└── TerrainLayers:
      0 -> TL_Grass
      1 -> TL_DirtTrail
      2 -> TL_Rock
```

Trong C#, `GetAlphamaps(x,y,width,height)` và `SetAlphamaps(x,y,map)` dùng mảng ba chiều theo **`[y, x, layer]`**. Biến `y` trong API alphamap ở đây chỉ **hướng địa hình Z**, không phải độ cao thế giới.

### 5.2. Đọc/ghi an toàn

Ví dụ minh họa đọc ô ở đầu bản đồ:

```csharp
TerrainData data = terrain.terrainData;
float[,,] weights = data.GetAlphamaps(0, 0, 1, 1);

float grass = weights[0, 0, 0];
float dirt  = weights[0, 0, 1];
float rock  = weights[0, 0, 2];

// Kỳ vọng sau quá trình paint được chuẩn hóa:
float total = grass + dirt + rock;
Debug.Log($"Weights total = {total:F4}");
```

**Không** lấy `GetAlphamaps` rồi quên các layers ngoài [0..2], tạo mảng mới 3 channels và ghi vào Terrain 5 layers. Hợp đồng mảng phải đúng số layer; tool ở phần 6 **cố tình từ chối mọi Terrain không có đúng ba layers**. Dự án có nhiều lớp cần một thuật toán giữ nguyên/trộn phần còn lại với trọng số thích hợp.

### 5.3. Alphamap có độ phân giải và giới hạn hiệu năng

- Alphamap càng cao thì cạnh đường mòn có thể mịn hơn, nhưng tốn memory/CPU khi tạo và xử lý, số texels/splatmaps và upload GPU theo pipeline.
- Terrain Layer quá nhiều có thể tăng shader passes, texture sampling, material variants và bandwidth tùy Built-in/URP/HDRP/platform.
- Màu được tô theo slope ở mỗi texel alphamap chỉ là **mẫu rời rạc**. Mép sắc ở độ dốc hoặc bề rộng path nhỏ hơn 1–2 ô có thể bị rung/răng cưa.
- Dùng **brush falloff/slope blend** thay một ngưỡng nhị phân; khi cần mép cực sắc hoặc vệt đường hẹp, cân nhắc mesh/decal thay vì đẩy alphamap resolution vô hạn.
- Gọi `SetAlphamaps` trên một vùng lớn có thể gây **CPU work và đồng bộ/upload texture đáng kể**; công cụ bài này chạy ở **Editor**, không gọi mỗi `Update()` trong gameplay.

## 6. Công cụ Editor: tô đất/đá theo slope và đường mòn

Ví dụ gồm **một component cấu hình** và **một công cụ Editor chạy thủ công**. Không tự tạo MonoBehaviour cho từng ô địa hình. Thuật toán này **ghi lại toàn bộ alphamap của Terrain được chọn**, nên hãy backup/commit `TerrainData` trước khi chạy; Undo là lớp bảo vệ bổ sung, không phải hệ versioning đáng tin cho cả team.

### 6.1. Component cấu hình `TrailSlopePaintSettings.cs`

Đặt trong thư mục runtime `Assets/Scripts`. Người dùng kéo Terrain, ba Terrain Layers và danh sách waypoints vào Inspector. Dùng waypoint positions ở **world space**, lấy hình chiếu lên XZ để tạo mask.

```csharp
using UnityEngine;

public sealed class TrailSlopePaintSettings : MonoBehaviour
{
    [Header("Target Terrain and layer order")]
    [SerializeField] private Terrain targetTerrain;
    [SerializeField] private TerrainLayer grass;
    [SerializeField] private TerrainLayer dirt;
    [SerializeField] private TerrainLayer rock;

    [Header("Polyline in world XZ")]
    [SerializeField] private Transform[] waypoints;

    [Header("Trail half-width, in world metres")]
    [SerializeField, Min(0f)] private float innerRadius = 1.2f;
    [SerializeField, Min(0f)] private float outerRadius = 2f;

    [Header("Rock mask slope, in degrees")]
    [SerializeField, Range(0f, 90f)] private float rockStart = 25f;
    [SerializeField, Range(0f, 90f)] private float rockFull = 45f;

    public Terrain TargetTerrain => targetTerrain;
    public TerrainLayer Grass => grass;
    public TerrainLayer Dirt => dirt;
    public TerrainLayer Rock => rock;
    public Transform[] Waypoints => waypoints;
    public float InnerRadius => innerRadius;
    public float OuterRadius => outerRadius;
    public float RockStart => rockStart;
    public float RockFull => rockFull;
}
```

**Chú ý:** component này chỉ chứa parameters, không tự paint trong `Awake/Start/Update`. Có thể đặt object `TrailPaintAuthoring` bên cạnh Terrain, không cần giữ object đó trong player phát hành nếu workflow bake alphamap vào asset.

### 6.2. `Assets/Editor/TrailSlopeAlphamapPainter.cs`

Script sau giả định Terrain **không bị xoay hoặc scale phi chuẩn**, vì `TerrainData.size` thường diễn giải theo các trục XZ của Terrain. Nếu dự án dùng world origin shifting, floating origin hoặc điều khiển transform đặc biệt, phải chuyển waypoint sang **tọa độ Terrain phù hợp** trước khi tính.

```csharp
using System;
using UnityEditor;
using UnityEngine;

public static class TrailSlopeAlphamapPainter
{
    [MenuItem("Tools/Terrain/Paint Slope and Trail")]
    public static void PaintSelected()
    {
        GameObject selected = Selection.activeGameObject;
        TrailSlopePaintSettings settings =
            selected != null
                ? selected.GetComponent<TrailSlopePaintSettings>()
                : null;

        if (settings == null)
            throw new InvalidOperationException(
                "Select a GameObject with TrailSlopePaintSettings.");

        Terrain terrain = settings.TargetTerrain;
        if (terrain == null || terrain.terrainData == null)
            throw new InvalidOperationException(
                "Target Terrain/TerrainData is missing.");

        TerrainData data = terrain.terrainData;
        TerrainLayer[] layers = data.terrainLayers;

        // Hợp đồng phá hủy dữ liệu cũ: chỉ xử lý đúng
        // 3 layers, đúng thứ tự được người tạo chỉ định.
        if (layers == null || layers.Length != 3 ||
            layers[0] != settings.Grass ||
            layers[1] != settings.Dirt ||
            layers[2] != settings.Rock)
        {
            throw new InvalidOperationException(
                "Require exactly three Terrain Layers in order: " +
                "Grass, Dirt, Rock. Existing other layers are not safe.");
        }

        if (settings.OuterRadius <= settings.InnerRadius ||
            settings.InnerRadius < 0f ||
            settings.RockFull <= settings.RockStart)
            throw new InvalidOperationException(
                "Invalid trail radii or slope thresholds.");

        Transform[] transforms = settings.Waypoints;
        if (transforms == null || transforms.Length < 2)
            throw new InvalidOperationException(
                "Provide at least two path waypoints.");

        var path = new Vector2[transforms.Length];
        for (int i = 0; i < transforms.Length; i++)
        {
            if (transforms[i] == null)
                throw new InvalidOperationException(
                    "Path waypoint is null at " + i);
            Vector3 p = transforms[i].position;
            path[i] = new Vector2(p.x, p.z);
        }

        int width = data.alphamapWidth;
        int height = data.alphamapHeight;
        if (width <= 0 || height <= 0)
            throw new InvalidOperationException(
                "Invalid alphamap dimensions.");

        // Khóa giới hạn cho ví dụ: tránh tạo mảng rất lớn
        // trên máy Editor thiếu RAM. Production có thể
        // xử lý theo từng block/region thay vì toàn bản đồ.
        if ((long)width * height > 2048L * 2048L)
            throw new InvalidOperationException(
                "Alphamap too large for this demo tool.");

        var weights = new float[height, width, 3];
        Vector3 origin = terrain.transform.position;
        Vector3 size = data.size;

        if (size.x <= 0f || size.z <= 0f)
            throw new InvalidOperationException(
                "Terrain world XZ size must be positive.");

        bool cancelled = false;
        try
        {
            for (int z = 0; z < height; z++)
            {
                if (EditorUtility.DisplayCancelableProgressBar(
                    "Paint slope and trail",
                    "Building alphamap row " + (z + 1),
                    (float)(z + 1) / height))
                {
                    cancelled = true;
                    break;
                }

                // Sample at alphamap cell centre.
                float v = (z + 0.5f) / height;
                float worldZ = origin.z + v * size.z;

                for (int x = 0; x < width; x++)
                {
                    float u = (x + 0.5f) / width;
                    float worldX = origin.x + u * size.x;

                    float slopeDegrees =
                        data.GetSteepness(u, v);

                    float slopeT = Mathf.InverseLerp(
                        settings.RockStart,
                        settings.RockFull,
                        slopeDegrees);
                    float rockWeight =
                        Mathf.SmoothStep(0f, 1f, slopeT);

                    float distance = DistanceToPolyline(
                        new Vector2(worldX, worldZ), path);
                    float edgeT = Mathf.InverseLerp(
                        settings.InnerRadius,
                        settings.OuterRadius,
                        distance);
                    float trailWeight =
                        1f - Mathf.SmoothStep(0f, 1f, edgeT);

                    // Tổng chính xác bằng 1 theo đại số.
                    float available = 1f - rockWeight;
                    weights[z, x, 0] =
                        available * (1f - trailWeight);
                    weights[z, x, 1] =
                        available * trailWeight;
                    weights[z, x, 2] = rockWeight;
                }
            }

            if (cancelled)
            {
                Debug.LogWarning(
                    "Paint cancelled: TerrainData unchanged.");
                return;
            }

            // Chỉ commit sau khi đã tính xong TẤT CẢ.
            Undo.RegisterCompleteObjectUndo(
                data, "Paint terrain slope and trail");
            data.SetAlphamaps(0, 0, weights);
            EditorUtility.SetDirty(data);

            Debug.Log(
                "Painted TerrainData=" + data.name +
                " alphamap=" + width + "x" + height);
        }
        finally
        {
            EditorUtility.ClearProgressBar();
        }
    }

    private static float DistanceToPolyline(
        Vector2 point, Vector2[] path)
    {
        float minDistanceSquared = float.PositiveInfinity;

        for (int i = 0; i < path.Length - 1; i++)
        {
            Vector2 a = path[i];
            Vector2 ab = path[i + 1] - a;
            float lengthSq = ab.sqrMagnitude;

            // Tránh chia cho 0 khi hai waypoint trùng.
            float t = lengthSq > 0.0001f
                ? Mathf.Clamp01(
                    Vector2.Dot(point - a, ab) / lengthSq)
                : 0f;

            Vector2 nearest = a + ab * t;
            float d2 = (point - nearest).sqrMagnitude;
            if (d2 < minDistanceSquared)
                minDistanceSquared = d2;
        }

        return Mathf.Sqrt(minDistanceSquared);
    }
}
```

### 6.3. Cách chạy và thứ tự an toàn

1. Tạo `TrailPaintAuthoring`, gắn `TrailSlopePaintSettings`, gán Terrain và đúng ba layer assets.
2. Tạo waypoints dọc đường mòn; nên đặt transform Y trên Terrain để dễ chỉnh bằng Scene View, nhưng thuật toán chỉ đọc **X/Z**.
3. Kiểm `InnerRadius < OuterRadius` và `RockStart < RockFull`, chọn vùng dốc mục tiêu; xem lại chiều rộng ảnh hưởng `2×OuterRadius`.
4. **Lưu version control/backup TerrainData**, vì tool **thay toàn bộ trọng số** của ba layers. Nếu terrain asset được nhiều Terrain objects cùng dùng, thao tác sẽ thay ở **tất cả đối tượng dùng chung TerrainData**.
5. Chọn GameObject chứa settings, chạy **Tools > Terrain > Paint Slope and Trail**; xem Console và terrain dưới ánh sáng đại diện.
6. Nếu path không đẹp, Undo hoặc điều chỉnh waypoints/ngưỡng rồi paint lại; với project nhiều artist, không dùng re-paint lên bản họ đã retouch mà không thống nhất quy trình.
7. Lưu TerrainData asset và commit cùng scene/waypoints được chấp thuận. Nếu scene khác không cần waypoint authoring component, đừng xóa source path trước khi lưu dữ liệu để tái dựng.

**Giới hạn triển khai:** đây là **bake Editor**, không phải runtime streaming paint. Tính khoảng cách polyline theo từng ô và từng đoạn mất khoảng `O(alphamapWidth × alphamapHeight × số_đoạn)`. Với 512×512 và 10 đoạn, khoảng **2,6 triệu phép so đoạn** (chưa tính phép tính thành phần); không nên gọi lại mỗi frame. Nếu thế giới có hàng trăm Terrain tiles, chia vùng được sửa, dùng spatial indexing hoặc precomputed masks.

### 6.4. Tình huống nào cần cách khác?

- Artist cần giữ lớp snow/mud đã vẽ: không ghi đè mọi channels; dùng mask compositing có contract, hoặc xuất splatmap ra source riêng.
- Cần đường cong mượt: lấy samples dọc **Unity Splines hoặc hệ spline dự án**, rồi dùng polyline dày hơn.
- Cần đường lún/mặt đất phẳng ở giữa: chỉnh **heightmap/mesh geometry**, có thể dùng Terrain Tools hoặc spline stamping trước khi paint.
- Đường mòn có chuyển vật liệu theo từng đoạn: tăng dữ liệu authoring để mỗi segment có loại dirt/gravel và local mask; không chỉ một layer dirt toàn tuyến.
- Nhiều TerrainData tiles: thực hiện từng tile nhưng dựa **cùng world-space path** và thông số để mép seamless; kiểm layer array/shader/tile UV offset ở đường nối.

## 7. Kiểm tỷ lệ lặp texture của đường mòn theo mét thế giới

### 7.1. TileSize là mét, không phải pixel ảnh nguồn

Giả sử Dirt texture có độ phân giải `1024×1024 px`, Terrain Layer đặt `tileSize=(4 m, 4 m)`. Theo hướng X của bề mặt ngang, một mẫu texture được lặp sau **4 m**; mật độ nguồn tương đương khoảng:

\[
\frac{1024\ \mathrm{pixels}}{4\ \mathrm{m}}=256\ \mathrm{pixels/m}
\]

**trước** mipmapping, nén texture, anisotropic filtering và lấy mẫu camera. Đây là tỉ lệ UV/world, không có nghĩa GPU lúc nào cũng hiển thị đủ 256 pixel trên một mét trên màn hình. Khi camera ra xa, mipmaps làm giảm độ phân giải cần lấy.

Nếu thay `tileSize`:

| Dirt `tileSize` | UV trên đoạn thẳng 80 m theo X | Diễn giải |
| --- | ---: | --- |
| `(2, 2) m` | **40 vòng lặp U** | Chi tiết nhỏ, lặp rất dày, dễ nhận pattern. |
| `(4, 4) m` | **20 vòng lặp U** | Mức trung gian để test thực tế. |
| `(5, 5) m` | **16 vòng lặp U** | Chi tiết lớn hơn; kiểm sỏi không phóng đại. |
| `(8, 8) m` | **10 vòng lặp U** | Chi tiết lớn, có thể thiếu tần số và bị “overscale”. |

**Không có số tileSize tối ưu cho mọi texture.** Texture có hạt sỏi 2 cm ở nguồn phải được so với chiều rộng bàn chân/đường, trong khi texture có vết đá 0,5 m cần scale khác. Đánh giá **thực tế từ camera gameplay**, không chỉ từ Scene View nhìn từ trên cao.

### 7.2. Công thức số vòng lặp theo world axes

Với một đoạn đường từ `(x_0,z_0)` đến `(x_1,z_1)`, kích thước lặp Dirt `(T_x,T_z)`:

\[
N_U=\frac{|x_1-x_0|}{T_x},\qquad
N_V=\frac{|z_1-z_0|}{T_z}.
\]

**Ví dụ thẳng theo X:** A=(10,40), B=(82,40) mét, `tileSize=(4,4) m` ⇒ đoạn dài **72 m**, `N_U=72/4=18` vòng U, `N_V=0`. Với dải đất đầy đủ rộng **3 m theo Z**, có `3/4=0,75` vòng V qua bề rộng.

**Ví dụ đường chéo:** A=(0,0), B=(48,36) mét ⇒ độ dài đường `√(48²+36²)=60 m`. Với `tileSize=(4,4) m`:

\[
N_U=48/4=12,\qquad N_V=36/4=9.
\]

**Không** gọi `60/4=15` là “15 lần texture lặp dọc đường” một cách chính xác: UV của Terrain thường gắn vào **trục XZ**, không tự xoay theo tiếp tuyến đường mòn. Trên một đường chéo, hình vuông của texture bị nhìn theo hai tọa độ U/V thay đổi đồng thời; chu kỳ thị giác dọc tuyến phụ thuộc hướng và nội dung texture.

### 7.3. Đường cong không tự xoay texture theo đường

Khi đường mòn rẽ trái/phải, mesh Terrain vẫn dùng bề mặt UV chung (theo cách renderer hiện tại triển khai). Các sọc sỏi hoặc vết bánh xe trong texture có thể **đâm xiên qua đường** ở một đoạn cua.

Có ba lựa chọn:

1. Dùng **texture đất/sỏi gần isotropic**, ít chi tiết có hướng; tô bằng alphamap đủ đẹp cho đường tự nhiên.
2. Thêm **decal, path mesh hoặc spline mesh** có UV theo chiều dài đường, để vệt bánh xe/đá lát đi theo tangent; bảo đảm Z-fighting và shadow/collider đúng.
3. Dùng **custom Terrain shader/triplanar/projection** có cơ chế UV theo path; tốn công và shader complexity, phải đo GPU ở target.

Với **đường lát gạch hoặc vết bánh xe dài có hướng rõ**, chỉ tăng alphamap resolution hoặc đổi `tileSize` không giải quyết vấn đề hướng UV.

### 7.4. Đường dốc có thể bị kéo giãn texture

Nếu projected horizontal distance là 4 m ở sườn `45°`, chiều dài đo dọc bề mặt xấp xỉ:

\[
\frac{4}{\cos45^\circ}\approx5{,}66\ \mathrm{m}.
\]

Một lần lặp UV theo horizontal X có thể trải trên quãng bề mặt **dài hơn 4 m**. Đó là lý do texture đá trên vách nhìn bị kéo/phẳng dù tileSize trên nền bằng trông đúng. Các giải pháp gồm tri-planar/world-space rock shader, cliff meshes hoặc điều chỉnh geometry/material, chứ không chỉ thay một con số tileSize cho mọi slope.

## 8. Công cụ Editor kiểm tiling theo từng đoạn đường

`TrailTextureTilingAudit` dưới đây đọc settings của phần 6, tính khoảng cách X/Z cho từng đoạn polyline và dự đoán **số vòng lặp U/V** cùng độ rộng vùng Dirt. Nó **không chỉnh `TerrainLayer.tileSize`**, không paint, không đọc pixels texture. Hãy dùng song song với ảnh chụp từ camera player, vì tỷ lệ lặp số học không đủ kết luận mỹ thuật.

### 8.1. `Assets/Editor/TrailTextureTilingAudit.cs`

```csharp
using System;
using UnityEditor;
using UnityEngine;

public static class TrailTextureTilingAudit
{
    [MenuItem("Tools/Terrain/Audit Trail Texture Tiling")]
    public static void AuditSelected()
    {
        GameObject selected = Selection.activeGameObject;
        TrailSlopePaintSettings settings =
            selected != null
                ? selected.GetComponent<TrailSlopePaintSettings>()
                : null;

        if (settings == null || settings.Dirt == null)
            throw new InvalidOperationException(
                "Select TrailSlopePaintSettings with Dirt layer.");

        Transform[] points = settings.Waypoints;
        if (points == null || points.Length < 2)
            throw new InvalidOperationException(
                "Need at least 2 trail waypoints.");

        Vector2 tile = settings.Dirt.tileSize;
        if (tile.x <= 0f || tile.y <= 0f)
            throw new InvalidOperationException(
                "TerrainLayer.tileSize must be positive.");

        float totalLength = 0f;
        float totalAbsU = 0f;
        float totalAbsV = 0f;
        float fullDirtWidth = 2f * settings.InnerRadius;
        float affectedWidth = 2f * settings.OuterRadius;

        for (int i = 0; i < points.Length - 1; i++)
        {
            if (points[i] == null || points[i + 1] == null)
                throw new InvalidOperationException(
                    "Null waypoint at segment " + i);

            Vector3 worldA = points[i].position;
            Vector3 worldB = points[i + 1].position;
            Vector2 delta = new Vector2(
                worldB.x - worldA.x,
                worldB.z - worldA.z);

            float length = delta.magnitude;
            if (length <= 0.001f)
            {
                Debug.LogWarning(
                    "Zero-length trail segment " + i);
                continue;
            }

            float uCycles = Mathf.Abs(delta.x) / tile.x;
            float vCycles = Mathf.Abs(delta.y) / tile.y;
            totalLength += length;
            totalAbsU += uCycles;
            totalAbsV += vCycles;

            Vector2 tangent = delta / length;
            Vector2 perpendicular =
                new Vector2(-tangent.y, tangent.x);

            // UV variation across the fully dirt-centre width.
            float widthUCycles =
                Mathf.Abs(perpendicular.x * fullDirtWidth)
                / tile.x;
            float widthVCycles =
                Mathf.Abs(perpendicular.y * fullDirtWidth)
                / tile.y;

            Debug.Log(
                "Trail segment " + i +
                ": length=" + length.ToString("F2") + " m" +
                ", Ucycles=" + uCycles.ToString("F2") +
                ", Vcycles=" + vCycles.ToString("F2") +
                ", across-centre U=" +
                widthUCycles.ToString("F2") +
                ", across-centre V=" +
                widthVCycles.ToString("F2"));
        }

        Debug.Log(
            "Trail total length=" +
            totalLength.ToString("F2") + " m" +
            ", sum abs U changes=" +
            totalAbsU.ToString("F2") +
            ", sum abs V changes=" +
            totalAbsV.ToString("F2") +
            ", fully dirt width=" +
            fullDirtWidth.ToString("F2") + " m" +
            ", soft affected width=" +
            affectedWidth.ToString("F2") + " m" +
            ", TerrainLayer tileSize=" + tile);
    }
}
```

### 8.2. Diễn giải kết quả đúng

- `Ucycles/Vcycles` theo từng đoạn là **tổng số chu kỳ UV qua trục X/Z** trên đoạn đó, không phải “bao nhiêu viên đá” người chơi sẽ nhìn thấy.
- `sum abs U/V changes` là **tổng biến thiên tuyệt đối**, không phải UV net change giữa waypoint đầu và cuối. Nếu đường đi quay lại, tổng vẫn tăng nhưng texture có thể chạy ngược qua mẫu cũ.
- `across-centre U/V` là biến thiên ở bề rộng dirt gần đầy (inner radius), **không** tính chính xác hình ảnh ở vùng fade mềm hoặc sự thay đổi hướng của đường tại mối nối.
- Texture UV không nhất thiết **bắt đầu lại tại mỗi waypoint**, vì điểm gốc nằm theo mapping địa hình; offset và shader quyết định pha UV. Công cụ chỉ báo số cycles, không báo pha texture tại một điểm.
- Nếu dùng **per-terrain tileOffset**, nhớ rằng offset đổi pha UV nhưng không đổi `tileSize`/số chu kỳ. Cần kiểm pha giữa hai Terrain tiles bằng ảnh player.

### 8.3. Checklist thị giác ở ba khoảng cách

| Camera | Kiểm cái gì? | Lỗi thường thấy |
| --- | --- | --- |
| **Gần** (nhân vật đứng trên đường) | Sỏi nhỏ/vết đất có đúng kích thước so với giày và bước chân? Normal/mask có bị quá mạnh? | Texture phóng to, sỏi “to bằng đầu người”, tile seam. |
| **Trung bình** (camera gameplay) | Đường mòn đọc được, mép mềm nhưng không nhòe; pattern lặp có lộ ngay không? | Vết giống nhau lặp hàng chục lần, chuyển Dirt/Rock quá đều. |
| **Xa** (camera cao/minimap) | Màu đường rõ so với nền mà không nhấp nháy; từng Terrain tile có khớp nhau? | Mip shimmer, moiré, vùng đường mỏng biến mất. |

**Mẹo:** thử tạm đặt một vật chuẩn có chiều dài **1 m** (Cube có scale theo Unity world unit) cạnh đường. Nếu game dùng thang tỷ lệ khác 1 unit = 1 m, mọi diễn giải tileSize bằng “mét” trong bài phải điều chỉnh theo **đơn vị thế giới mà dự án đã quy ước**.

## 9. Texture import, shader và hiệu năng render

### 9.1. Albedo, normal, mask map có vai trò khác nhau

Một `TerrainLayer` có thể tham chiếu diffuse texture, normal map và mask map tùy version/pipeline:

- **Albedo/Diffuse:** màu nền của đất, cỏ, đá; kiểm đúng sRGB theo loại dữ liệu và color space.
- **Normal map:** bổ sung cảm giác gồ ghề chi tiết nhỏ; phải import là Normal Map, không coi ảnh màu RGB bình thường là normal tự động.
- **Mask map** (khi pipeline hỗ trợ): có thể mã hóa metallic/AO/height/smoothness theo quy ước shader; **đọc tài liệu của đúng URP/HDRP version** thay vì tự đoán kênh.
- **TileSize/TileOffset:** UV bề mặt, không thay geometry heightmap.

**Splatmap weight và mask map không cùng khái niệm:** splatmap chọn tỷ lệ **giữa các Terrain Layers**, còn mask map là **texture vật liệu** mang thông số PBR (nếu shader dùng).

### 9.2. Đừng dùng một shader/asset import policy cho mọi target

| Yếu tố | PC | Android |
| --- | --- | --- |
| Texture compression | BCn và biến thể theo GPU/format được hỗ trợ. | Thường ASTC/ETC2 theo thiết bị và build setting. |
| Filtering/mipmaps | Anisotropic/mipmaps theo GPU và camera. | Phải xét bandwidth, nhiệt, VRAM và thiết bị thấp nhất. |
| Terrain Layers | Có thể đủ ngân sách cho nhiều sampling. | Hạn chế số layers active per pixel/chunk tùy shader/pipeline. |
| Normal/mask | Detail rõ ở cự ly gần. | Kiểm texture bandwidth và áp dụng chất lượng theo tier. |
| Culling/LOD | Camera tầm xa, chất lượng bóng khác. | Cần đo draw calls, CPU/GPU và memory thật. |

Nếu texture đá trên Android nhìn bệt hoặc nhấp nháy khác Editor, kiểm **import overrides, mipmaps, compression, anisotropy, texture streaming/memory budgets, render scale và graphics API** trước khi thay `tileSize`.

### 9.3. Layer count và shader pass

Unity Terrain dùng một hoặc nhiều texture control/splat maps và Terrain shader để kết hợp layers; số lượng supported active layers/pass/optimization phụ thuộc pipeline. Ở một số phiên bản **Built-in Terrain** nhiều layer có thể cần pass bổ sung; với URP/HDRP quy tắc khác và có giới hạn riêng. Do đó:

1. Xác định renderer/pipeline đang dùng, không áp máy móc quy tắc 4-layer cho mọi pipeline.
2. Xem Frame Debugger và GPU Profiler để biết number of passes/draw calls khi tăng từ 3 lên 5–8 layers.
3. Tránh một layer riêng cho mỗi sắc độ đất nhỏ nếu có thể giải quyết bằng texture variation/vertex data hoặc macro-detail.
4. Có **quality tiers** cho địa hình, shadow distance, normal/mask và terrain detail density theo target.

**Tô một Terrain Layer mới không miễn phí:** nó có thể tăng VRAM, shader variants và chi phí lấy mẫu dù dữ liệu alphamap trong vùng chỉ có trọng số rất nhỏ. Xem build layout và metrics thực tế, không chỉ size của file PNG trong Assets.

## 10. Terrain nhiều vùng: biên tiếp giáp và streaming

Trong thế giới lớn, địa hình có thể được chia thành nhiều `Terrain` objects/tiles được tải theo vùng. Đường mòn chạy qua biên tile cần nhất quán ở cả **hình học, alphamap, Terrain Layers, tile UV, collider, LOD và thời điểm tải**.

### 10.1. Hai tile cạnh nhau cần gì?

```text
     Tile West, world X: 0..256
  +------------------------------+
  |     Grass      Trail ->->->->|\
  |    Rock / slope              | \ Seam X = 256
  +------------------------------+  \
                                     +-----------------------------+
                                     |-> Trail ->->    Grass       |
                                     |      Rock                  |
                                     +-----------------------------+
                                       Tile East, X: 256..512
```

Khi đường mòn đi qua biên X=256 m:

- **Heightmap edge:** mép tile phải khớp cao độ/normals để không xuất hiện khe hoặc vách đột ngột. Dùng công cụ nối Terrain/Terrain neighbors theo Unity Terrain workflow.
- **World-space path:** waypoint/tuyến đường phải không bị cắt thành hai đường không gặp nhau; thuật toán mask dùng cùng tọa độ thế giới và radius.
- **TerrainData riêng:** mỗi tile nên có TerrainData asset riêng để không paint nhầm cùng một data ở hai vị trí.
- **Layers và thứ tự:** các tiles phải gắn Grass/Dirt/Rock tương ứng và cấu hình material giống nhau nếu muốn cùng quy tắc.
- **Texture scale/phase:** tileSize bằng nhau chưa đảm bảo UV ở biên khớp nếu mapping/offset reset trên từng Terrain. Kiểm cạnh biên bằng ảnh thực và chỉnh `tileOffset` hoặc shader coordinate policy khi cần.
- **Alphamap sampling:** mỗi tile lấy mẫu texel centre riêng; có thể có **độ lệch nhỏ ở biên**. Khi cần seamless tuyệt đối, dùng sampling policy world-coordinate nhất quán, overlapped border baking hoặc bước stitching.
- **Colliders/streaming:** khi tile bên kia chưa load, player không được bước vào vùng thiếu nền; world streamer cần prefetch, safety margin và unloading policy.

### 10.2. Vì sao streaming không giải quyết hết texture tiling?

World streaming giảm **số tiles đang cư trú**, không tự làm Dirt texture có tỉ lệ đúng hoặc nối alphamap đẹp. Một tile được nạp mới vẫn có thể mang:

- Layer bị thiếu vì asset/dependency không đi cùng build/Addressables catalog.
- `TerrainLayer.tileSize` khác tile hàng xóm.
- Đường path bị chấm dứt giữa biên do bake mỗi tile từ dữ liệu local không nhất quán.
- Collider chưa sẵn khi player vào, hoặc shader/texture phải upload trong frame gây hitch.

Trong dự án có Addressables scene/terrain tiles, xử lý asset references và dependencies theo **load/unload handles** và đo **memory/IO spike** khi tile vào ra; bài này chỉ xây bề mặt được bake, không thay hệ điều phối tải vùng.

## 11. Ma trận kiểm thử đất/đá và đường mòn

### 11.1. Thử từ dữ liệu tới kết quả thị giác

| Mã | Điều kiện | Thao tác | Tiêu chí đạt |
| --- | --- | --- | --- |
| **T01** | Terrain có đúng Grass/Dirt/Rock ở indices 0/1/2. | Chạy tool paint. | Không lỗi, alphamap 3 layers, tổng weights xấp xỉ 1. |
| **T02** | Terrain có 4+ layers đang dùng. | Chạy tool. | Từ chối và giữ dữ liệu cũ; không xóa Snow/Mud. |
| **T03** | Thứ tự layers đổi thành Rock/Dirt/Grass. | Chạy tool. | Từ chối do thứ tự asset references sai. |
| **T04** | Waypoint array có null hoặc chỉ 1 waypoint. | Chạy tool. | Từ chối, không sửa TerrainData. |
| **T05** | Hai waypoints trùng vị trí. | Tính mask. | Không chia cho 0/NaN; báo hoặc xử lý đoạn có độ dài 0. |
| **T06** | `InnerRadius ≥ OuterRadius`. | Chạy tool. | Từ chối, không commit alphamap. |
| **T07** | `RockStart ≥ RockFull`. | Chạy tool. | Từ chối threshold không hợp lệ. |
| **T08** | Pixel ở slope nhỏ hơn rockStart, ngoài path. | Kiểm alphamap cell. | Grass≈1, Dirt≈0, Rock≈0. |
| **T09** | Pixel ở slope nhỏ hơn rockStart, tâm path. | Kiểm alphamap cell. | Dirt≈1, Grass/Rock≈0. |
| **T10** | Pixel ở slope giữa hai thresholds. | Tính sample dốc 35° với 25–45°. | Rock≈0,5; Dirt/Grass chia theo mask. |
| **T11** | Pixel ở slope lớn hơn rockFull, trên path. | Kiểm weights và khả năng đi. | Rock≈1, Dirt≈0; cảnh báo nếu path trên vách không thể đi. |
| **T12** | Người dùng bấm Cancel khi tool tính. | Hủy progress bar. | Không `SetAlphamaps` dở dang; giữ data cũ. |
| **T13** | Paint xong rồi Undo. | Undo một bước. | TerrainData quay về cấu hình trước khi paint theo Editor Undo. |
| **T14** | Hai terrains dùng chung TerrainData. | Review trước paint. | Phát hiện ownership risk; duplicate TerrainData nếu muốn khác nhau. |
| **T15** | Terrain 256 m, alphamap 512. | Tính độ rộng 1 pixel. | Khoảng 0,5 m/ô theo trục tương ứng. |
| **T16** | Đường thẳng 72 m theo X, Dirt tileSize 4 m. | Chạy tiling audit. | Khoảng 18 vòng U, 0 vòng V theo trục đường. |
| **T17** | Đường chéo 48 m X, 36 m Z. | Chạy tiling audit với tileSize 4×4. | 12 vòng U, 9 vòng V; không kết luận 15 vòng dọc đường. |
| **T18** | Hai Terrain tiles cạnh nhau. | Chụp border ở gần và xa. | Height/alphamap/layer/UV phase khớp theo yêu cầu; không sọc rõ. |
| **T19** | TerrainLayer được share giữa nhiều tiles. | Đổi `tileSize` trên asset. | Nhận biết tất cả terrains tham chiếu layer bị đổi scale. |
| **T20** | Camera đứng gần/trung bình/xa. | So Dirt 2 m/4 m/8 m tileSize. | Quyết định dựa kích thước sỏi và repetition thật, không chỉ số vòng UV. |
| **T21** | Build URP Android. | Test albedo/normal/mask. | Shader đúng, không pink, không shimmer bất thường. |
| **T22** | Đường trên sườn dốc 45–60°. | Chạy character controller trên tuyến. | Không lấy lớp Dirt làm bằng chứng walkable; sửa hình học nếu cần. |
| **T23** | Tải Terrain tile qua world streamer. | Đi qua biên khi tile được nạp/loại. | Collider và layers sẵn, không rơi xuyên đất/nháy asset. |
| **T24** | Chuyển quality tier trên điện thoại. | Đo CPU/GPU/memory/frame p95–p99. | Không vượt ngân sách mục tiêu của dự án do layers/texture. |

### 11.2. Bằng chứng tối thiểu

Mỗi lần đánh giá nên lưu:

- **TerrainData ID**, kích thước X/Y/Z, alphamap width/height, heightmap resolution và đường dẫn scene/terrain tile.
- Danh sách **TerrainLayers theo thứ tự** và references, tileSize/tileOffset, texture dimensions/compression/normal import.
- Tham số paint: rockStart, rockFull, inner/outer radius, waypoint path (bản version-controlled).
- Vùng kiểm tra và các mẫu **GetSteepness + alphamap weights** tại tâm path, mép path, sườn bằng và cliff.
- Screenshot từ **camera gameplay** ở ba khoảng cách; nếu cần so pixel, cố định lighting, time of day, resolution và graphics quality.
- Build/platform/render pipeline, frame CPU/GPU p95/p99, peak graphics memory và kết quả collider/movement.

Không chỉ báo “texture quá to” mà thiếu **tileSize, kích thước thế giới, camera khoảng cách và texture import settings**. Một texture bị nén quá mạnh hoặc thiếu mipmaps có thể trông như vấn đề tileSize nhưng nguyên nhân khác.

### 11.3. Đo performance đúng chỗ

Tách ít nhất hai giai đoạn:

1. **Thời gian Editor bake:** `GetSteepness + O(cells × segments)` và `SetAlphamaps`. Ghi số ô, số đoạn, thời gian bake; đây là **authoring cost**, thường không nằm trong gameplay frame.
2. **Runtime render cost:** Terrain shader passes, diffuse/normal/mask samplers, texture bandwidth, terrain LOD, detail grass, GPU overdraw và memory. Đây là **chi phí player** cần đo trên PC/Android.

**Không kết luận** việc tool bake chậm 2 giây có nghĩa mỗi frame game chậm 2 giây. Ngược lại, bake nhanh không chứng minh Terrain shader với 8 layers và normal/mask chạy tốt trên mobile.

## 12. Bài thực hành định lượng: đường mòn Pine Ridge

**Tình huống giả định:** nhóm tạo scene `PineRidgeTrail` bằng Unity Terrain cho game khám phá. Nhân vật đi trên đường mòn có lớp Dirt, ngoài đường là Grass, sườn dốc chuyển sang Rock. Artist dùng Terrain Layers và tool Editor ở phần 6; shader được chọn đúng cho render pipeline của dự án.

### 12.1. Dữ liệu cố định

| Thuộc tính | Giá trị |
| --- | --- |
| Kích thước TerrainData (X,Y,Z) | **(240 m, 60 m, 160 m)** |
| Alphamap | **480 × 320**, 3 layers: Grass index 0, Dirt index 1, Rock index 2 |
| Độ dốc bắt đầu Rock | **20°** |
| Độ dốc đầy Rock | **40°** |
| Inner/Outer Radius | **1 m / 2 m** (bán kính từ tâm đường) |
| Dirt Terrain Layer tileSize phương án A | **(5 m, 5 m)** |
| Dirt Terrain Layer tileSize phương án B | **(2,5 m, 2,5 m)** |
| Dirt albedo source | **1024 × 1024 pixels** |
| Đường thử thẳng | A=(20,30), B=(95,30) theo world XZ, dài **75 m** |
| Đường thử chéo **độc lập** | C=(0,0), D=(48,36) theo world XZ, dài **60 m** |
| Các góc mẫu | 10°, 30° và 50° |
| Mẫu tại biên mềm | Khoảng cách đến tâm đường **1,5 m** |
| Mẫu ngoài đường | Khoảng cách đến tâm **2,5 m** |

**Giả định thực hành:** các tọa độ đều thuộc cùng hệ world-space, Terrain không xoay/scale đặc biệt, từng phép tính chỉ xét một điểm/đoạn được cho; hai đường thử **không cộng dồn** và hai phương án tileSize **không đồng thời áp dụng**. Các số là dữ liệu học tập, không phải benchmark thiết bị.

### 12.2. Câu hỏi

1. Với kích thước Terrain và alphamap, một ô alphamap bao nhiêu mét theo X và Z? Nó có phải kích thước texel albedo hay kích thước heightmap cell không?
2. Với `rockStart=20°`, `rockFull=40°`, tính `s` cho các góc **10°, 30°, 50°** bằng `SmoothStep`. Tại sao `s` không được tính bằng `angle/90`?
3. Với góc **30°** tại **tâm đường mòn** (`q=1`), tính ba trọng số Grass/Dirt/Rock. Tổng có bằng 1 không?
4. Vẫn ở góc **30°**, điểm cách đường **1,5 m** có `q` bằng bao nhiêu? Tính ba trọng số và chỉ rõ chúng có pha mượt không.
5. Tại điểm **30°**, khoảng cách **2,5 m** ngoài vùng path, ba trọng số là bao nhiêu? Với điểm **50° ngay tâm path**, có nên vẫn tô Dirt 100% không?
6. Đường thẳng AB dài 75 m theo X, tileSize A=(5,5) m. Có bao nhiêu vòng U theo tuyến? Bề rộng đầy Dirt `2×innerRadius` tương đương bao nhiêu vòng V?
7. Đổi sang tileSize B=(2,5;2,5) m trên **cùng đoạn AB**, số vòng U và V qua bề rộng đầy Dirt thay đổi ra sao? Phương án nào dễ lộ repetition pattern hơn, có cần xem texture thật để kết luận đẹp/xấu không?
8. Đường chéo CD có `Δx=48 m`, `Δz=36 m` với tileSize A=(5,5) m. Tính chu kỳ UV theo **U và V**. Tại sao `60/5=12` không mô tả chính xác một chu kỳ duy nhất dọc đường?
9. Dirt texture nguồn có 1024 pixels mỗi chiều. Với tileSize A, mật độ source là bao nhiêu **pixels/m**, trước mipmapping? Khi camera ra xa, có nên cố dùng ảnh gốc full resolution tại mọi pixel màn hình không?
10. Tính memory của **một mảng `float[320,480,3]`** lưu alphamap trong tool C# (4 bytes/float), theo bytes và xấp xỉ MiB. Số này có phải tổng RAM và VRAM Terrain trong player không?
11. Một đường mòn đặt waypoint chạy ngang vách **50°** nhưng nhân vật chỉ đi lên dốc tối đa **35°**. Tô Dirt có sửa được lỗi đi lại không? Đề xuất cách sửa đúng.
12. Lập ít nhất **8 ca test** gồm: layer order sai, Undo, slope giữa ngưỡng, đường gấp khúc, tileSize quá nhỏ, đường nối Terrain tiles, shader trên Android, collider/khả năng đi.

### 12.3. Gợi ý tự đối chiếu

- **Câu 1:** mỗi ô alphamap theo X là `240/480=0,5 m` và theo Z là `160/320=0,5 m`. Khác grid cao độ và pixels ảnh texture.
- **Câu 2:** tại 10° ⇒ `s=0`; tại 30° ⇒ `t=(30−20)/(40−20)=0,5` và `s=0,5`; tại 50° ⇒ `s=1`. Ngưỡng 20–40° là thiết kế, không phải tỷ số góc/90°.
- **Câu 3:** tại tâm đường `q=1`, `s=0,5` ⇒ `Grass=0`, `Dirt=0,5`, `Rock=0,5`; tổng bằng 1.
- **Câu 4:** `d=1,5` nằm giữa 1 và 2 m ⇒ `edgeT=0,5` và `q=1−SmoothStep(0,5)=0,5`. Kết quả `Grass=0,25`, `Dirt=0,25`, `Rock=0,5`; tổng bằng 1.
- **Câu 5:** ngoài đường `q=0` với slope 30° ⇒ `Grass=0,5`, `Dirt=0`, `Rock=0,5`. Ở 50° ⇒ `s=1` nên `Rock=1`, `Dirt=0` ngay cả ở tâm đường; phải xem lại tuyến/geometry.
- **Câu 6:** AB thẳng theo X nên `N_U=75/5=15` vòng. Bề rộng đầy Dirt là `2 m` theo Z nên `N_V=2/5=0,4` vòng.
- **Câu 7:** tileSize 2,5 m ⇒ `N_U=75/2,5=30` vòng và `N_V=2/2,5=0,8` vòng qua bề rộng Dirt. Phương án B lặp nhiều gấp đôi theo trục X trong ví dụ, có thể dễ lộ pattern hơn nhưng cần nhìn texture/camera.
- **Câu 8:** `N_U=48/5=9,6`, `N_V=36/5=7,2`. Câu `60/5=12` chỉ là chiều dài/scale, không thể thay hai biến thiên UV của đường chéo khi texture không tự xoay theo tangent.
- **Câu 9:** `1024/5=204,8 pixels/m` của **ảnh nguồn** trước mip/anisotropic sampling. Camera xa cần mip/filter hợp lý; không ép texture full-res nếu footprint màn hình nhỏ.
- **Câu 10:** `320×480×3×4=1.843.200 bytes`, xấp xỉ `1,76 MiB`. Chỉ tính một mảng float trong Editor; không bao gồm GC overhead, command buffers, TerrainData storage hoặc GPU texture allocations.
- **Câu 11:** texture không thay physics geometry; đổi đường vòng/switchback, chỉnh heightmap tạo ramp hoặc xây cầu/thang và kiểm CharacterController/collider.

## 13. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm hoặc sửa |
| --- | --- | --- |
| Đất xuất hiện trên vách đứng | Tô Dirt chỉ theo path mà không xét slope. | Dùng `Dirt=(1−Rock)×Path`; kiểm ngưỡng và walkability. |
| Đá tạo biên sắc/răng cưa | Dùng `if(angle>threshold)` hoặc alphamap quá thô. | SmoothStep, vùng chuyển tiếp đủ rộng tính theo ô alphamap. |
| Grass/Dirt/Rock tổng trọng số không đúng | Cộng mask trực tiếp hoặc quên chuẩn hóa. | Công thức phối có tổng 1, kiểm mẫu số học. |
| Tô sai màu ở layer | Thứ tự index không đúng hoặc asset reference nhầm. | Kiểm TerrainData.terrainLayers và thứ tự gán. |
| Mất lớp Snow/Mud đã tô | Tool chỉ biết ba layers nhưng ghi đè alphamap nhiều layers. | Từ chối sai số layer hoặc viết compositing bảo tồn layers. |
| Paint một tile làm tile khác đổi | Hai Terrain objects cùng tham chiếu TerrainData asset. | Duplicate TerrainData riêng cho từng tile, review references. |
| Đổi Dirt tileSize ở một tile làm các tile khác thay | TerrainLayer asset được share giữa nhiều Terrain. | Quyết định đồng bộ scale hay tạo TerrainLayer asset riêng theo policy. |
| Đường mòn quá hẹp/đứt đoạn | Alpha cells lớn hơn vùng fade, ít waypoint. | Tăng width phù hợp, kiểm alphamap resolution, thêm path samples. |
| Đường mòn bị gãy ở góc cua | Polyline quá thưa hoặc hai đoạn tạo góc nhọn. | Sample spline dày hơn, sửa waypoint và blend junction. |
| Đường đi trông đúng nhưng nhân vật không leo được | Chỉ đổi texture, không sửa độ dốc/collider. | Tính slope và giới hạn nhân vật, sửa geometry. |
| Texture đất nhỏ li ti/lộ pattern | `tileSize` quá nhỏ theo kích thước ảnh. | So vật chuẩn 1 m, thay scale và chụp từ camera gameplay. |
| Texture sỏi bị phóng rất lớn | `tileSize` quá lớn. | Giảm tileSize theo kích thước chi tiết thực tế. |
| Texture chạy ngang đường ở góc cua | UV world XZ, không theo tiếp tuyến path. | Isotropic texture, path mesh/decal UV theo spline. |
| Đá bị kéo dài trên vách | Horizontal UV projection trên sườn dốc. | Triplanar/world-space rock mapping hoặc cliff meshes. |
| Albedo mờ trên Android | Compression, mip/filter, quality hoặc memory budget. | So texture import overrides và device GPU, không chỉ tileSize. |
| Terrain hồng hoặc thiếu detail | Shader/Pipeline và TerrainLayer maps không tương thích. | Kiểm Built-in/URP/HDRP terrain shader, material và variants. |
| Đường nối hai Terrain tiles có sọc | Khác data/layer order/tileOffset, normal/height seam. | Kiểm cả height và alphamap, so UV phase bằng ảnh thật. |
| Terrain layer nhiều làm GPU chậm | Nhiều sampling/pass, normal/mask textures, detail grass. | Frame Debugger, Profiler, giảm active layers và texture budget. |
| Editor đứng khi bấm Paint | O(alphamap cells × path segments), SetAlphamaps quá lớn. | Cancel, xử lý theo region/chunk, tối ưu path lookup. |
| Texture đẹp ở Editor nhưng run time nhấp nháy | Camera LOD/mipmaps, anisotropy, resolution và quality. | Test player build, mip/filter/texture settings, giảm tương phản quá gắt. |
| Streaming tile vào chậm và nhân vật rơi | Terrain Collider hoặc tile chưa load trước player. | Prefetch/collision safety margin và load owner rõ. |

## 14. Checklist nghiệm thu bài học

- [ ] Terrain heightmap được sculpt trước; tuyến đường mòn có hình học đi được, không chỉ màu Dirt.
- [ ] Terrain Layers Grass/Dirt/Rock gán đúng thứ tự và có albedo/normal/mask phù hợp render pipeline.
- [ ] Đã thống nhất **world unit scale** và `TerrainData.size` cho các phép tính tileSize.
- [ ] `TerrainData.GetSteepness(u,v)` được gọi bằng tọa độ **chuẩn hóa**, không phải world X/Z.
- [ ] Mask Rock dùng vùng chuyển `rockStart → rockFull` có SmoothStep, không gây ranh giới quá sắc.
- [ ] Path mask dùng khoảng cách tới polyline/spline, phân biệt **innerRadius, outerRadius và bề rộng tổng**.
- [ ] Trọng số `Grass/Dirt/Rock` không âm và tổng bằng 1 ở các vùng kiểm tra.
- [ ] Không tô Dirt 100% trên cliff dốc mà nhân vật không thể đi; có bài kiểm physics/walkability riêng.
- [ ] Editor tool kiểm số lượng/thứ tự layers, waypoints, radius/slope ranges trước khi paint.
- [ ] Có Undo/backup/version control TerrainData; không ghi lại alphamap trên retouch của artist khi chưa thống nhất.
- [ ] Không dùng shared TerrainData của hai tiles khi muốn paint khác nhau; hiểu ảnh hưởng khi sửa shared TerrainLayer.
- [ ] Đã tính texture Dirt `N_U=|ΔX|/tileSize.x` và `N_V=|ΔZ|/tileSize.y` cho những đoạn tiêu biểu.
- [ ] Đường cong/đường chéo được đánh giá theo UV world XZ, không tự gọi `length/tileSize` là chính xác.
- [ ] Tỉ lệ chi tiết đất được so với vật 1 m, ảnh gần/trung bình/xa và camera gameplay.
- [ ] Đã kiểm mipmaps, compression, shader/normal/mask/texture import overrides ở PC và Android.
- [ ] Nếu nhiều terrain tiles, đã xem height seam, alphamap/layer order, UV phase và collider khi streaming.
- [ ] Đã phân biệt **thời gian Editor bake** với **chi phí GPU/CPU ở runtime**, có profiler tại target.
- [ ] Có ít nhất các test T01–T24 quan trọng và ghi tham số/ảnh/số liệu đủ để tái hiện.

**Ghi nhớ:** Terrain tự nhiên đẹp cần **đúng hình học, đúng trọng số layer và đúng scale texture**. Hãy xác định slope trên heightmap, phủ Rock theo ngưỡng có chuyển tiếp; tô Dirt trong đường mòn theo khoảng cách nhưng tôn trọng độ dốc; rồi dùng `TerrainLayer.tileSize` để kiểm **chu kỳ texture theo X/Z thế giới**. Chỉ sau khi nhìn từ camera thật, xử lý đường nối tiles và đo hiệu năng trên thiết bị mới kết luận đường mòn đã đạt yêu cầu.

## Tài liệu tham khảo chính thức

- [Unity Manual — Terrain](https://docs.unity3d.com/Manual/script-Terrain.html): tổng quan thành phần Terrain và TerrainData.
- [Unity Manual — Paint Texture](https://docs.unity3d.com/Manual/terrain-PaintTexture.html): tạo/gắn Terrain Layers và brush paint trên địa hình.
- [Unity Manual — Terrain Layers](https://docs.unity3d.com/Manual/class-TerrainLayer.html): diffuse/normal/mask và các tham số tile.
- [Unity Scripting API — TerrainLayer.tileSize](https://docs.unity3d.com/ScriptReference/TerrainLayer-tileSize.html): kích thước lặp bề mặt.
- [Unity Scripting API — TerrainData.GetSteepness](https://docs.unity3d.com/ScriptReference/TerrainData.GetSteepness.html): góc dốc tại tọa độ Terrain chuẩn hóa.
- [Unity Scripting API — TerrainData.GetAlphamaps](https://docs.unity3d.com/ScriptReference/TerrainData.GetAlphamaps.html): đọc trọng số splatmap.
- [Unity Scripting API — TerrainData.SetAlphamaps](https://docs.unity3d.com/ScriptReference/TerrainData.SetAlphamaps.html): ghi mảng trọng số của các Terrain Layers.
- [Unity Scripting API — TerrainData.alphamapWidth](https://docs.unity3d.com/ScriptReference/TerrainData-alphamapWidth.html): kích thước lưới alphamap.
- [Unity Scripting API — Undo.RegisterCompleteObjectUndo](https://docs.unity3d.com/ScriptReference/Undo.RegisterCompleteObjectUndo.html): tích hợp Undo khi chỉnh asset trong Editor.
- [Unity Manual — Terrain Neighbors](https://docs.unity3d.com/Manual/terrain-CreateNeighborTerrains.html): tạo/nối các Terrain tiles trong thế giới lớn.
- [Unity Manual — Texture Import Settings](https://docs.unity3d.com/Manual/class-TextureImporter.html): mipmaps, filtering, compression và cấu hình theo platform.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html) và [Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html): đo chi phí render địa hình, textures và frame.

> **Lưu ý phiên bản:** tên nút Paint Terrain/Terrain Layers, cấu hình mask map, Terrain material, cách UV được renderer xác định và performance của các layer phụ thuộc **Unity Editor, Built-in/URP/HDRP và platform**. Các scripts trong bài là **công cụ Editor minh họa**, chưa được biên dịch/chạy trên một dự án cụ thể; hãy backup TerrainData, kiểm tool trước trên bản sao của Terrain thử nghiệm, rồi đối chiếu shader/tiling/collider trên player build PC và Android.
