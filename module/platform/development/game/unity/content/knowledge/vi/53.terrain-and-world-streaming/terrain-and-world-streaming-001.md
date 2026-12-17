# Chia bản đồ thành các ô Terrain và đối chiếu độ cao ở mép hai ô liền nhau

> **Chương:** Địa hình và tải vùng chơi  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một thế giới mở có núi, đường mòn và sông trải dài hàng kilômét. Khi dùng một Terrain duy nhất, bạn gặp giới hạn về độ phân giải, thời gian chỉnh sửa, vùng nhìn thấy và khả năng tải từng khu vực. Giải pháp phổ biến là chia thế giới thành nhiều **Terrain tile**. Nhưng nếu mỗi tile được tạo hoặc chỉnh độ cao độc lập, đường ranh giữa hai ô có thể xuất hiện **khe hở, vách nhỏ hoặc đường sáng tối** dù các ô đứng sát nhau trong Scene.

Bài học này xây một lưới Terrain **2×2**, mỗi ô rộng **256×256 world units**, có heightmap **257×257 samples** và dải độ cao **120 units**. Ta tạo địa hình bằng một hàm lấy mẫu **theo tọa độ thế giới**, xác định đúng mép chung của hai ô, dùng mã Editor để **đo độ lệch cao độ theo mét**, phân biệt lỗi hình học với lỗi LOD/normal/material, và đưa ra quy trình sửa có thể kiểm chứng. Cuối bài, ta xem cách giữ các điều kiện này khi tải/unload các vùng trong game.

**Đây là bài thực hành về dữ liệu và kiểm chứng, không phải một hệ world streaming hoàn chỉnh.** Số liệu, tọa độ và tiêu chuẩn sai số dưới đây là giả định của phòng thí nghiệm, không phải quy chuẩn bắt buộc cho mọi game. Script ví dụ dành cho Unity có `Terrain`, `TerrainData`, Editor API và các chức năng Terrain neighbors; tên menu/thuộc tính có thể thay đổi ở các phiên bản Unity/Terrain Tools package, cần đối chiếu với project đang dùng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tại sao chia Terrain thành các ô có ích cho chỉnh sửa, streaming, culling và quản lý bộ nhớ.
2. Phân biệt **tọa độ thế giới X–Z**, **độ cao thế giới Y**, **tọa độ local Terrain** và **heightmap normalized [0,1]**.
3. Tính khoảng cách giữa các mẫu heightmap từ `TerrainData.size` và `heightmapResolution`.
4. Bố trí một lưới 2×2 đúng vị trí, kích thước và chiều cao gốc.
5. Chọn đúng cặp **cột cuối–cột đầu** cho hai ô kề đông–tây.
6. Chọn đúng cặp **hàng cuối–hàng đầu** cho hai ô kề bắc–nam.
7. Đọc `TerrainData.GetHeights` đúng thứ tự [hàng Z, cột X], không nhầm với world Y.
8. Đánh giá mép bằng **độ cao thế giới**, kể cả hai Terrain có offset Y hoặc `size.y` khác.
9. Tạo các ô từ một hàm độ cao liên tục theo tọa độ thế giới bằng Editor C#.
10. Viết công cụ Editor chỉ đọc để báo **max gap, mean gap, số mẫu vượt ngưỡng**.
11. Hiểu `Terrain.SetNeighbors` / Auto Connect hỗ trợ LOD giữa các ô nhưng **không tự sửa giá trị heightmap sai**.
12. Đề xuất cách chỉnh seam có kiểm soát, bảo vệ `TerrainData` và các góc chung bốn ô.
13. Kiểm tra thêm normals, textures, holes, vegetation, camera và chuyển vùng.
14. Dựng checklist QA/performance để mở rộng lưới Terrain và world streaming.

## 2. Terrain tile là gì và phải nhất quán những gì?

### 2.1. Mô hình 2×2

Nhìn từ trên xuống, trục **+X về phía đông**, **+Z về phía bắc**:

```text
                      +Z (Bắc)
                         ^
           x=0           |          x=256          x=512
             +-----------+-----------+
 z=512       | T(0,1)    | T(1,1)    |
             | Tây-Bắc   | Đông-Bắc  |
             +-----------+-----------+  z=256
             | T(0,0)    | T(1,0)    |
             | Tây-Nam   | Đông-Nam  |
             +-----------+-----------+  z=0
             x=0         x=256       x=512  -> +X
```

Mỗi ô có `TerrainData.size = (256, 120, 256)`, `heightmapResolution = 257`, terrain transform scale 1, rotation identity và cùng world base Y = 0. Vị trí của chúng:

| Tile | World position của Terrain GameObject | Chiếm miền X | Chiếm miền Z |
| --- | --- | --- | --- |
| `T(0,0)` | `(0,0,0)` | [0, 256] | [0, 256] |
| `T(1,0)` | `(256,0,0)` | [256, 512] | [0, 256] |
| `T(0,1)` | `(0,0,256)` | [0, 256] | [256, 512] |
| `T(1,1)` | `(256,0,256)` | [256, 512] | [256, 512] |

Các miền của hai ô kề **cùng chứa đường ranh**. Đây là điều chủ đích: hai tile có hai bộ mẫu riêng ở cùng world coordinates dọc seam, và các cặp mẫu này cần có world height phù hợp.

**Lưu ý Unity:** `TerrainData.size.x` và `size.z` định nghĩa chiều rộng/dài của một Terrain; `size.y` là **thang độ cao**, không phải độ dài theo chiều Z. GameObject Terrain có origin ở một góc của patch, không phải mặc định nằm giữa nó như Cube.

### 2.2. Khi nào việc chia ô giúp ích?

- **World streaming:** tải/unload additive scenes hoặc dữ liệu/props theo vùng hoạt động.
- **Authoring:** nhiều vùng địa hình/biome có thể được chỉnh và kiểm độc lập.
- **LOD/culling:** hệ Terrain có thể đổi mức chi tiết và bỏ qua vùng không nhìn thấy theo camera.
- **Tài nguyên:** giới hạn số lượng textures, trees, details và các thành phần đang hiện diện.
- **Quản lý phiên bản:** thay đổi TerrainData ở một vùng thay vì reserialize toàn thế giới.

**Không suy rằng chia nhiều Terrain tự động làm FPS tăng.** Nhiều tile làm tăng số Terrain renderers, culling/LOD, draw calls và overhead tải/chuyển vùng. Dùng Unity Profiler và frame time trên thiết bị đích để xác nhận lợi ích.

### 2.3. Những bất biến của một lưới không có khe hở

1. Mỗi tile có **world footprint** dự kiến, không cách nhau/đè nhau ngoài đường ranh.
2. Hai tile kề có **cùng thế giới tọa độ** cho từng điểm ở mép chung.
3. Các world heights tại mỗi cặp điểm mép khớp trong ngưỡng cho phép.
4. Sampling grid hoặc phương pháp nội suy ở đường ranh khớp; nếu resolution khác nhau, không thể so đơn giản từng index.
5. Thông tin neighbor/LOD, normal, texture, holes và props được xem xét sau khi height đã đúng.
6. Asset identity của từng `TerrainData` được quản lý; không vô ý để nhiều tile dùng chung một TerrainData nếu cần chỉnh riêng.
7. Khi streaming, chỉ nối neighbor tới các tile **đang hiện diện**; khi unload phải cập nhật topology.

## 3. Heightmap: các công thức cần nắm chắc

### 3.1. Resolution N không có nghĩa N ô vuông

Với `heightmapResolution = N`, mỗi chiều heightmap có **N mẫu** nhưng chỉ có **N−1 đoạn** giữa các mẫu. Khoảng cách world-space giữa hai mẫu kề nhau là:

\[
\Delta x = \frac{\text{TerrainData.size.x}}{N-1},\qquad
\Delta z = \frac{\text{TerrainData.size.z}}{N-1}.
\]

Với `size.x = size.z = 256` và `N = 257`:

\[
\Delta x = \Delta z = \frac{256}{256} = 1\ \text{world unit}.
\]

Ở tile `T(0,0)`, chỉ số cột `x=0` tương ứng world X=0, `x=256` tương ứng world X=256. Ở tile `T(1,0)`, `x=0` **cũng** tương ứng world X=256. **Không dịch 257 đơn vị theo X** chỉ vì resolution là 257; origin của tile bên phải phải ở **256**.

### 3.2. Normalized height và world height

Mỗi height sample do `TerrainData.GetHeights` trả về thường nằm trong miền **[0, 1]**. Trong giả định Terrain không xoay/scale và trục local Y trùng world Y:

\[
Y_{\text{world}} =
  Y_{\text{terrain origin}} + h_{\text{normalized}}\cdot\text{TerrainData.size.y}.
\]

Với `size.y = 120`, height `0.25` tương ứng **30 world units** cao hơn world base Y. Nếu ô A có `0.250` và ô B có `0.253` tại cùng điểm mép, độ lệch là:

\[
|0.253-0.250|\times120=0.36\ \text{world units}.
\]

Nếu một Unity unit được dự án quy ước bằng 1 mét, đây là khe lệch **0,36 m**. Bài dùng “mét” theo quy ước đó; dự án dùng scale đơn vị khác phải đổi tên đơn vị/ngưỡng.

Nếu hai tile có `transform.position.y` hoặc `TerrainData.size.y` khác nhau, **so trực tiếp hai hNormalized là sai**. Phải đổi cả hai sang world Y rồi lấy độ lệch.

### 3.3. Hai chiều mảng GetHeights không phải X–Y thế giới

Unity dùng:

```csharp
float[,] heights = terrainData.GetHeights(
    xBase, yBase, width, height);
```

Ở API heightmap, `xBase` là **cột local X**, còn `yBase` là **hàng thứ hai của heightmap**, tương ứng **local Z** của Terrain trong mô hình phẳng X–Z. Kết quả có kích thước `[height, width]` — truy cập:

```csharp
float sample = heights[rowZ, columnX];
```

Không hiểu `rowZ` là độ cao world Y. Chiều đứng thế giới Y nằm trong **giá trị float của mẫu**, được nhân với `TerrainData.size.y`.

### 3.4. Chỉ số của hai mép tiếp giáp

Với hai tile A và B có cùng N, vị trí/world footprint phù hợp:

| Hướng từ A sang B | Mẫu mép của A | Mẫu mép của B | Số cặp |
| --- | --- | --- | --- |
| **Đông–Tây**: B nằm bên **phải (+X)** | `A.GetHeights(N−1, 0, 1, N)` | `B.GetHeights(0, 0, 1, N)` | N cặp theo hàng Z |
| **Bắc–Nam**: B nằm **trên (+Z)** | `A.GetHeights(0, N−1, N, 1)` | `B.GetHeights(0, 0, N, 1)` | N cặp theo cột X |

Kết quả:

- Đông–Tây: hai mảng `[N,1]`; phần tử `[i,0]` là một cặp cùng world Z.
- Bắc–Nam: hai mảng `[1,N]`; phần tử `[0,i]` là một cặp cùng world X.

**Không so cột cuối A với cột cuối B** khi B nằm bên phải: chúng cách nhau nguyên chiều rộng B. Tương tự, không so hàng `N−2` với hàng đầu chỉ vì nghĩ “tránh trùng mẫu biên”: mẫu chung ở index **N−1 và 0**.

### 3.5. Khi resolution khác nhau

Tile A N=257, B N=513 có \(\Delta z\) khác nhau dù hai ô rộng 256. Không thể so `A[i,0]` với `B[i,0]` theo từng index, vì hai samples đó **không cùng world Z**.

Hai hướng xử lý:

1. **Bài cơ bản:** thống nhất heightmap resolution và footprint cho mọi tile cần nối, rồi so từng cặp mẫu trực tiếp.
2. **Bài nâng cao:** so theo các **world-space sample positions chung**, dùng interpolation hợp lý trên hai height fields và đo sai số theo cùng tọa độ. Sau đó còn phải kiểm seam ở mức độ chi tiết mesh/LOD giữa các tập sampling không trùng nhau.

Một kết quả max gap = 0 trên các điểm thưa **chưa bảo đảm** hai đường nội suy giữa chúng giống hoàn toàn; kiểm cả mẫu dày và kết quả render trên camera gần seam.

## 4. Chia bản đồ bằng Unity Editor: phương pháp thủ công

### 4.1. Tạo và đặt 4 Terrain tiles

Trong một scene thử nghiệm riêng:

1. Tạo Terrain `T(0,0)` bằng menu tương ứng **GameObject → 3D Object → Terrain**.
2. Chọn Terrain và xác định `TerrainData` độc lập của nó.
3. Đặt Terrain Width/Length/Height tương đương `TerrainData.size = (256,120,256)`.
4. Chọn `heightmapResolution = 257` (nếu package/version hỗ trợ cấu hình này).
5. Tạo thêm ba Terrain riêng (hoặc dùng công cụ Create Neighbor Terrains của Terrain Tools nếu có).
6. Bố trí origins theo bảng mục 2.1: (0,0,0), (256,0,0), (0,0,256), (256,0,256).
7. Giữ scale (1,1,1), rotation identity và base Y=0 trong demo.
8. Đặt tên rõ theo tọa độ `Terrain_x_z` để không đảo nhầm +X/+Z.
9. Kiểm từng Terrain GameObject đang trỏ **đúng TerrainData asset** nếu cần chỉnh riêng.
10. Lưu scene/prefab/asset theo quy trình version control của dự án.

**Quan trọng:** Duplicate GameObject rồi sửa TerrainData có thể vẫn khiến hai Terrain **tham chiếu cùng một asset** trong vài workflow. Khi đó sửa heightmap của “một tile” sẽ ảnh hưởng tile kia. Hãy kiểm Inspector và asset references; khi tách tile cần TerrainData **riêng** nếu thiết kế yêu cầu.

### 4.2. Kết nối neighbor trong Inspector

Một số phiên bản Unity có công cụ **Create Neighbor Terrains**, **Auto Connect**, **Grouping ID** hoặc Terrain Tools để giúp tạo/bố trí neighboring terrains. Nếu có:

- Đặt các terrains cùng nhóm kết nối dự kiến.
- Kiểm vị trí và world footprint trước khi kết nối.
- Bật Auto Connect hoặc dùng `SetNeighbors` thủ công **một cách nhất quán**, không để hai cơ chế tranh nhau thay topology.
- Kiểm LOD/edge behavior khi camera tiến gần đường ranh.

**Kết nối neighbors không tự sửa giá trị hNormalized sai.** Nếu mép A cao 30,00 còn mép B cao 30,36 world units, thông tin neighbor/LOD không biến hai số đó thành giống nhau. Đầu tiên phải sửa **dữ liệu cao độ**, rồi mới đánh giá khe do LOD.

### 4.3. Điều khiển camera kiểm seam

Tạo các vị trí kiểm:

- **Top-down:** camera nhìn xuống world X–Z để phát hiện lệch tile origins, gaps và overlaps.
- **Grazing angle:** camera nhìn dọc seam ở góc thấp để thấy vách hoặc khe nhỏ.
- **Walk-across:** nhân vật/camera di chuyển liên tục từ A sang B; kiểm camera height, physics collision và điều kiện tải tile.
- **Near/far:** đứng gần và rất xa seam, đổi Terrain pixel error/LOD theo các mức quality để kiểm cracks do LOD.

Nếu chỉ quan sát từ trên cao, một lỗi 0,36 m có thể khó thấy trên bề mặt cỏ; vì vậy phải **đo heightmap** thay vì chỉ dựa vào mắt.

## 5. Tạo 2×2 Terrain từ một hàm độ cao world-space

### 5.1. Lý do dùng tọa độ thế giới thay vì local noise

Đoạn mã **sai về tính liền mạch**:

```csharp
// Chạy độc lập trên mỗi tile, dùng lại local (0..1).
float height = Mathf.PerlinNoise(
    localX * frequency,
    localZ * frequency);
```

Cột cuối của tile A lấy noise tại local X=1, trong khi cột đầu của tile B lấy noise tại local X=0. Hai điểm này **không có lý do gì phải bằng nhau**, dù Terrain GameObjects đặt đúng vị trí.

Đúng hơn, dùng cùng **world-space X/Z** cho các mẫu trùng nhau:

\[
h = f(X_{\text{world}},Z_{\text{world}}).
\]

Ở seam world X=256:

- tile A: local cột N−1 → world X=256;
- tile B: local cột 0 → world X=256;
- cùng world Z và cùng hàm `f` → cùng normalized height theo điều kiện demo.

### 5.2. Editor script tạo TerrainData riêng, không ghi đè file có sẵn

Tạo `Assets/Editor/CreateTerrainGridDemo.cs` trong **project thực hành của người học**. Đây là **mã ví dụ**, không được chạy trên dự án production đang có TerrainData quan trọng.

```csharp
#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

public static class CreateTerrainGridDemo
{
    private const int TilesPerAxis = 2;
    private const int Resolution = 257; // 2^8 + 1
    private const float TileSize = 256f;
    private const float HeightRange = 120f;
    private const string Folder = "Assets/TerrainGridDemo";

    [MenuItem("Tools/GAME_UNITY/Create 2x2 Terrain Grid")]
    private static void Create()
    {
        if (!AssetDatabase.IsValidFolder(Folder))
        {
            AssetDatabase.CreateFolder(
                "Assets", "TerrainGridDemo");
        }

        // Kiểm trước tất cả các file để không tạo nửa chừng
        // rồi mới phát hiện một TerrainData cũ bị trùng tên.
        for (int z = 0; z < TilesPerAxis; z++)
        for (int x = 0; x < TilesPerAxis; x++)
        {
            string path = TileAssetPath(x, z);

            if (AssetDatabase.LoadMainAssetAtPath(path) != null)
            {
                Debug.LogError(
                    "Dừng để tránh ghi đè TerrainData: " + path);
                return;
            }
        }

        Terrain[,] tiles =
            new Terrain[TilesPerAxis, TilesPerAxis];

        // x là cột Đông-Tây; z là hàng Nam-Bắc.
        for (int z = 0; z < TilesPerAxis; z++)
        for (int x = 0; x < TilesPerAxis; x++)
        {
            TerrainData data = new TerrainData();
            data.heightmapResolution = Resolution;
            data.size = new Vector3(
                TileSize, HeightRange, TileSize);

            float[,] heights =
                new float[Resolution, Resolution];

            float sampleStep = TileSize / (Resolution - 1);

            for (int rowZ = 0; rowZ < Resolution; rowZ++)
            for (int colX = 0; colX < Resolution; colX++)
            {
                // Cùng tọa độ world X/Z cho hai mẫu ở seam.
                float worldX = x * TileSize + colX * sampleStep;
                float worldZ = z * TileSize + rowZ * sampleStep;

                float noise = Mathf.PerlinNoise(
                    worldX * 0.02f + 5f,
                    worldZ * 0.02f + 10f);

                heights[rowZ, colX] = 0.20f + 0.15f * noise;
            }

            data.SetHeights(0, 0, heights);
            AssetDatabase.CreateAsset(data, TileAssetPath(x, z));

            GameObject go =
                Terrain.CreateTerrainGameObject(data);

            go.name = "Terrain_" + x + "_" + z;
            go.transform.position = new Vector3(
                x * TileSize, 0f, z * TileSize);

            Undo.RegisterCreatedObjectUndo(
                go, "Create 2x2 Terrain Grid");

            Terrain terrain = go.GetComponent<Terrain>();

            // Trong bài dùng SetNeighbors thủ công,
            // không đồng thời dùng Auto Connect.
            terrain.allowAutoConnect = false;
            tiles[x, z] = terrain;
        }

        // Unity SetNeighbors(left, top, right, bottom):
        // left=-X, top=+Z, right=+X, bottom=-Z.
        for (int z = 0; z < TilesPerAxis; z++)
        for (int x = 0; x < TilesPerAxis; x++)
        {
            Terrain left = x > 0
                ? tiles[x - 1, z] : null;
            Terrain top = z < TilesPerAxis - 1
                ? tiles[x, z + 1] : null;
            Terrain right = x < TilesPerAxis - 1
                ? tiles[x + 1, z] : null;
            Terrain bottom = z > 0
                ? tiles[x, z - 1] : null;

            tiles[x, z].SetNeighbors(
                left, top, right, bottom);
        }

        AssetDatabase.SaveAssets();
        Debug.Log(
            "Đã tạo 4 TerrainData assets và 4 GameObjects. " +
            "Hãy lưu scene, so sánh seams và kiểm Frame/Scene view.");
    }

    private static string TileAssetPath(int x, int z)
    {
        return Folder + "/Terrain_" + x + "_" + z + ".asset";
    }
}
#endif
```

### 5.3. Cách chạy và cảnh báo

1. Tạo scene lab riêng và **lưu scene trước**.
2. Đặt file C# trong folder `Editor` để không biên dịch `UnityEditor` vào player.
3. Chờ Unity compile, chạy `Tools → GAME_UNITY → Create 2x2 Terrain Grid`.
4. Trong Hierarchy phải có bốn Terrain có origins (0,0), (256,0), (0,256), (256,256) theo X–Z.
5. Trong Project phải có **bốn TerrainData assets khác nhau**, không phải bốn GameObjects cùng trỏ một asset.
6. Chọn từng Terrain kiểm `size`, `heightmapResolution` và neighbor connections.
7. Lưu scene; commit `.unity`, TerrainData `.asset` và `.meta` theo quy tắc version control.
8. Nếu muốn chạy lại, **không dùng menu này để ghi đè** các .asset hiện có; tạo scene/folder demo mới theo ý đồ của bạn.

`Undo.RegisterCreatedObjectUndo` ở đây hỗ trợ Undo GameObjects trong Scene, **không bảo đảm thao tác Undo cũng xóa toàn bộ TerrainData assets do AssetDatabase tạo**. Muốn dọn demo cần kiểm và xóa đúng các assets trong `Assets/TerrainGridDemo`, không xóa thư mục TerrainData của dự án thật.

### 5.4. Tại sao ví dụ có thể khớp biên?

Với `TileSize = 256` và `Resolution = 257`, `sampleStep=1`. Tại cặp ô `T(0,0)` và `T(1,0)`:

- cột cuối A: `x=0×256+256×1=256`;
- cột đầu B: `x=1×256+0×1=256`;
- mọi hàng có cùng `worldZ=rowZ` ở cả hai tile;
- `Mathf.PerlinNoise` nhận cùng đầu vào X/Z → `hNormalized` bằng nhau trong điều kiện số học giống nhau.

Tương tự, A `T(0,0)` và C `T(0,1)` khớp trên world Z=256. Bốn góc chung tại world (X=256,Z=256) đều lấy cùng hàm thế giới.

**Đây không phải lời hứa khớp tuyệt đối với mọi kiểu noise/float trên mọi thiết bị.** Nếu dùng heightmap source phân mảnh, quantization, smoothing, erosion, import khác nhau hoặc stitch theo sampling grid khác, cần đo seam ở đơn vị world. Kết quả của script tạo chỉ là **đầu vào để kiểm**, không phải chứng minh đã chạy trong Unity.

## 6. Editor validator: đối chiếu cao độ theo mét tại mép chung

### 6.1. Yêu cầu của phép đo

Công cụ kiểm phải trả lời được bốn câu hỏi:

1. **Hai tile có thực sự kề nhau** theo world X/Z không?
2. Hai tile có **cùng footprint/resolution** để so theo từng index không?
3. **Độ cao thế giới** của hai samples ở từng vị trí chung chênh bao nhiêu?
4. Có bao nhiêu cặp samples vượt **ngưỡng chấp nhận** của dự án?

Ở bài này, chọn ngưỡng `0.02 world unit`, tương đương **2 cm nếu 1 Unity unit = 1 m**. Đây là **ngưỡng minh họa dùng để phân loại kiểm thử**, không phải chuẩn chính thức Unity. Một quy trình chia từ master heightmap thường kỳ vọng khe hình học **gần 0**, nhưng dữ liệu thực có quantization, sai số float hoặc yêu cầu art riêng.

### 6.2. Tạo công cụ chỉ đọc

Tạo `Assets/Editor/TerrainSeamAuditWindow.cs` trong project thực hành:

```csharp
#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

public sealed class TerrainSeamAuditWindow : EditorWindow
{
    private enum SeamDirection
    {
        EastWest,   // Tile B ở +X so với tile A.
        SouthNorth  // Tile B ở +Z so với tile A.
    }

    private Terrain a;
    private Terrain b;
    private SeamDirection direction;
    private float toleranceMeters = 0.02f;

    [MenuItem("Tools/GAME_UNITY/Audit Terrain Seam")]
    private static void Open()
    {
        GetWindow<TerrainSeamAuditWindow>(
            "Terrain Seam Audit");
    }

    private void OnGUI()
    {
        EditorGUILayout.HelpBox(
            "A là ô phía Tây/Nam; B là ô phía Đông/Bắc. " +
            "Công cụ chỉ đọc TerrainData.",
            MessageType.Info);

        a = (Terrain)EditorGUILayout.ObjectField(
            "Tile A (Tây hoặc Nam)", a,
            typeof(Terrain), true);

        b = (Terrain)EditorGUILayout.ObjectField(
            "Tile B (Đông hoặc Bắc)", b,
            typeof(Terrain), true);

        direction = (SeamDirection)EditorGUILayout.EnumPopup(
            "Hướng kề nhau", direction);

        toleranceMeters = Mathf.Max(
            0f, EditorGUILayout.FloatField(
                "Cho phép chênh (world units)",
                toleranceMeters));

        if (GUILayout.Button("Đối chiếu mép hai ô"))
        {
            Compare();
        }
    }

    private void Compare()
    {
        if (!ValidatePair(out int n))
            return;

        TerrainData da = a.terrainData;
        TerrainData db = b.terrainData;

        // Unity GetHeights trả mảng [rowZ, colX].
        float[,] edgeA;
        float[,] edgeB;

        if (direction == SeamDirection.EastWest)
        {
            edgeA = da.GetHeights(n - 1, 0, 1, n);
            edgeB = db.GetHeights(0, 0, 1, n);
        }
        else
        {
            edgeA = da.GetHeights(0, n - 1, n, 1);
            edgeB = db.GetHeights(0, 0, n, 1);
        }

        float maxGap = 0f;
        double sumGap = 0.0;
        int overTolerance = 0;
        int worstIndex = 0;

        for (int i = 0; i < n; i++)
        {
            float hA = direction == SeamDirection.EastWest
                ? edgeA[i, 0] : edgeA[0, i];

            float hB = direction == SeamDirection.EastWest
                ? edgeB[i, 0] : edgeB[0, i];

            // So world Y, không so hNormalized trực tiếp.
            float worldA =
                a.transform.position.y + hA * da.size.y;

            float worldB =
                b.transform.position.y + hB * db.size.y;

            float gap = Mathf.Abs(worldA - worldB);
            sumGap += gap;

            if (gap > toleranceMeters)
                overTolerance++;

            if (gap > maxGap)
            {
                maxGap = gap;
                worstIndex = i;
            }
        }

        float along =
            worstIndex *
            (direction == SeamDirection.EastWest
                ? da.size.z : da.size.x) / (n - 1);

        float worldX =
            direction == SeamDirection.EastWest
                ? a.transform.position.x + da.size.x
                : a.transform.position.x + along;

        float worldZ =
            direction == SeamDirection.EastWest
                ? a.transform.position.z + along
                : a.transform.position.z + da.size.z;

        string report =
            "Terrain seam A=" + a.name +
            ", B=" + b.name +
            ", direction=" + direction +
            ", samples=" + n +
            ", maxGap=" + maxGap.ToString("F4") +
            ", meanGap=" + (sumGap / n).ToString("F4") +
            ", overTolerance=" + overTolerance +
            ", worstIndex=" + worstIndex +
            ", worstWorldXZ=(" +
            worldX.ToString("F2") + ", " +
            worldZ.ToString("F2") + ")";

        if (overTolerance > 0)
            Debug.LogWarning("[Seam FAIL] " + report, this);
        else
            Debug.Log("[Seam PASS] " + report, this);
    }

    private bool ValidatePair(out int n)
    {
        n = 0;

        if (a == null || b == null ||
            a == b ||
            a.terrainData == null || b.terrainData == null)
        {
            Debug.LogError(
                "Cần chọn 2 Terrain riêng có TerrainData.");
            return false;
        }

        TerrainData da = a.terrainData;
        TerrainData db = b.terrainData;
        n = da.heightmapResolution;

        if (n < 2 || db.heightmapResolution != n)
        {
            Debug.LogError(
                "Hai tile phải có cùng heightmap resolution.");
            return false;
        }

        const float eps = 0.001f;

        if (Mathf.Abs(da.size.x - db.size.x) > eps ||
            Mathf.Abs(da.size.z - db.size.z) > eps ||
            da.size.y <= 0f || db.size.y <= 0f)
        {
            Debug.LogError(
                "Footprint X/Z phải trùng và Height > 0.");
            return false;
        }

        // Demo giả định cả hai Terrain không xoay/scale.
        if (Quaternion.Angle(
                a.transform.rotation, Quaternion.identity) > eps ||
            Quaternion.Angle(
                b.transform.rotation, Quaternion.identity) > eps ||
            Vector3.Distance(
                a.transform.lossyScale, Vector3.one) > eps ||
            Vector3.Distance(
                b.transform.lossyScale, Vector3.one) > eps)
        {
            Debug.LogError(
                "Chỉ kiểm Terrain không xoay, scale = 1.");
            return false;
        }

        Vector3 pa = a.transform.position;
        Vector3 pb = b.transform.position;
        bool adjacent;

        if (direction == SeamDirection.EastWest)
        {
            adjacent =
                Mathf.Abs(pb.x - (pa.x + da.size.x)) <= eps &&
                Mathf.Abs(pb.z - pa.z) <= eps;
        }
        else
        {
            adjacent =
                Mathf.Abs(pb.z - (pa.z + da.size.z)) <= eps &&
                Mathf.Abs(pb.x - pa.x) <= eps;
        }

        if (!adjacent)
        {
            Debug.LogError(
                "Sai vị trí/lựa chọn hướng: tile B " +
                "không kề +X hoặc +Z của A.");
            return false;
        }

        return true;
    }
}
#endif
```

### 6.3. Diễn giải kết quả mà không nhầm index

Chọn `T(0,0)` là A và `T(1,0)` là B, đặt hướng `EastWest`. Công cụ:

- đọc cột `N−1=256` của A và cột `0` của B;
- so từng cặp theo **rowZ=0…256**;
- đổi cả hai normalized heights sang **world Y**;
- tính max, mean và số mẫu có gap vượt 0,02 world unit;
- báo `worstWorldXZ` theo tọa độ thế giới.

Đối với `T(0,0)` và `T(0,1)`, chọn `SouthNorth`. Công cụ đọc hàng `N−1` của A và hàng `0` của B; vòng lặp ở đây duyệt **cột X**.

**Ví dụ log tưởng tượng:**

```text
[Seam PASS] Terrain seam A=Terrain_0_0,
B=Terrain_1_0, direction=EastWest,
samples=257, maxGap=0.0000,
meanGap=0.0000, overTolerance=0,
worstIndex=0, worstWorldXZ=(256.00, 0.00)

[Seam FAIL] Terrain seam A=Terrain_0_0,
B=Terrain_1_0, direction=EastWest,
samples=257, maxGap=0.3600,
meanGap=0.1200, overTolerance=42,
worstIndex=123, worstWorldXZ=(256.00, 123.00)
```

Đây là **số liệu minh họa, không phải kết quả đã chạy công cụ**. Khi các cặp độ cao giống hoàn toàn, `worstIndex` sẽ giữ 0 theo code vì `maxGap` bắt đầu bằng 0; nó không phải “điểm lỗi” nếu `overTolerance=0`.

### 6.4. Giới hạn công cụ

Validator trên cố ý:

- **không sửa TerrainData**;
- **không kiểm texture/splatmap, normals, holes, trees/detail props**;
- chỉ so khi **N và footprint X/Z giống nhau**;
- giả định Terrain transforms không xoay, scale 1;
- không xác định nguyên nhân khi các height values giống nhau nhưng render vẫn có khe do LOD;
- không kiểm đoạn seam nơi **một tile chưa được load**;
- không đọc mesh của một Terrain được chuyển thành **MeshRenderer** khác;
- chưa so toàn bộ những **góc giao nhau của bốn tile** trong một lượt batch.

Với thế giới hàng trăm ô, nâng cấp bằng **tile registry và batch validator** lặp tất cả cặp +X/+Z duy nhất, xuất kết quả CSV/JSON hoặc CI report. Khi đó các kiểm tra vị trí/hai trục và provenance TerrainData là bước đầu tiên, rồi mới tính gap.

## 7. Phân tích sai số và quyết định cách sửa seam

### 7.1. Tách ba nhóm lỗi

| Nhóm | Bằng chứng | Hành động |
| --- | --- | --- |
| **Layout gap/overlap** | Origin B không bằng A origin + `size.x/z`. | Sửa vị trí/footprint, chưa sửa normalized heights. |
| **Heightmap geometric mismatch** | World positions ở ranh khớp, validator báo max gap > tolerance. | Sửa **height data** bằng nguồn chung/stitch có kiểm soát. |
| **Visual LOD/shading seam** | Validator PASS nhưng đường ranh vẫn có vệt sáng/khe ở LOD nào đó. | Kiểm neighbor LOD, normal, textures, material, holes và camera/render setup. |

Đừng chỉnh một mép heightmap chỉ để che **đường sáng do normals hoặc terrain layers khác nhau**: cách này có thể tạo vách hình học mới.

### 7.2. Ưu tiên tạo lại từ heightmap thế giới gốc

Cách bền vững nhất khi team có **master heightmap hoặc hàm height(worldX,worldZ)** là:

1. Chốt độ phân giải và kích thước world tile.
2. Chia heightmap lớn theo **các vùng có chung một hàng/cột ở biên**.
3. Bảo đảm hai mẫu trùng world coords lấy **cùng giá trị gốc**.
4. Không smoothing/erosion từng tile độc lập mà bỏ qua vùng lân cận.
5. Kiểm lại bằng validator và Scene/Game view ở nhiều LOD.
6. Lưu source heightmap và dữ liệu chia ô để có thể tái tạo.

Ví dụ: nếu mỗi tile có N=257, tile A lấy các cột master `0…256`, tile B lấy `256…512` — **cột 256 được dùng ở cả hai**. Nếu cắt B từ cột 257, sẽ tạo lệch sampling ở đường ranh.

### 7.3. Nếu phải sửa mép đã tách

Với hai tile kề đông–tây, có thể lấy world Y ở cột cuối của A và **chuyển sang normalized height cho cột đầu B**:

\[
h_{B,\text{new}}(i)=
 \frac{Y_{A,\text{world}}(i)-Y_{B,\text{origin}}}
 {\text{TerrainData}_B.\text{size.y}}.
\]

Không chỉ sao chép `hNormalized` nếu hai tile có origin Y hoặc height range khác. Giá trị mới phải trong [0,1]; nếu vượt, cần sửa height range/origin/nguồn terrain theo thiết kế, không clamp bừa làm biến dạng đường ranh.

**Ví dụ một thao tác Editor được kiểm soát** cho **B = phía đông của A**:

```csharp
#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

public static class TerrainEdgeRepairExample
{
    public static bool CopyEastEdgeToWest(
        Terrain west, Terrain east)
    {
        if (west == null || east == null ||
            west == east ||
            west.terrainData == null ||
            east.terrainData == null)
            return false;

        TerrainData a = west.terrainData;
        TerrainData b = east.terrainData;
        int n = a.heightmapResolution;

        // Không sửa khi dùng chung TerrainData asset.
        if (a == b ||
            n != b.heightmapResolution ||
            b.size.y <= 0f)
            return false;

        const float eps = 0.001f;

        if (Mathf.Abs(
                east.transform.position.x -
                (west.transform.position.x + a.size.x)) > eps ||
            Mathf.Abs(
                east.transform.position.z -
                west.transform.position.z) > eps ||
            Mathf.Abs(a.size.z - b.size.z) > eps)
            return false;

        // Bài demo yêu cầu Terrain không xoay/scale.
        if (Quaternion.Angle(
                west.transform.rotation,
                Quaternion.identity) > eps ||
            Quaternion.Angle(
                east.transform.rotation,
                Quaternion.identity) > eps ||
            Vector3.Distance(
                west.transform.lossyScale,
                Vector3.one) > eps ||
            Vector3.Distance(
                east.transform.lossyScale,
                Vector3.one) > eps)
            return false;

        float[,] source =
            a.GetHeights(n - 1, 0, 1, n);

        float[,] target = new float[n, 1];

        // Tính hết trước rồi mới sửa asset để tránh
        // cập nhật nửa chừng khi có giá trị không hợp lệ.
        for (int row = 0; row < n; row++)
        {
            float worldY =
                west.transform.position.y +
                source[row, 0] * a.size.y;

            float normalizedB =
                (worldY - east.transform.position.y) /
                b.size.y;

            if (float.IsNaN(normalizedB) ||
                normalizedB < 0f || normalizedB > 1f)
            {
                Debug.LogError(
                    "Không thể biểu diễn world height " +
                    "trong dải độ cao tile B.");
                return false;
            }

            target[row, 0] = normalizedB;
        }

        Undo.RegisterCompleteObjectUndo(
            b, "Repair Terrain East-West Edge");

        // Chỉ sửa cột x=0 của TerrainData B.
        b.SetHeights(0, 0, target);
        EditorUtility.SetDirty(b);
        Debug.Log(
            "Đã sao mép East của A sang West của B. " +
            "Hãy kiểm lại seam, góc bốn tile và shading.");
        return true;
    }
}
#endif
```

Đoạn này **chỉ minh họa sửa một cột theo nguồn A → B**, không tạo menu và không được chạy hàng loạt mà thiếu review. Trong thực tế, cần gọi nó qua một Editor tool có **xác nhận rõ tile pair, sao lưu TerrainData, diff/before-after và kiểm lại toàn lưới**. Vì gọi `SetHeights` có thể tái tính LOD/collider và làm chậm Editor, chỉ chạy khi cần; với thao tác realtime thường có các API defer/sync riêng theo Unity version.

**Cẩn trọng với góc chung:** sửa cột tây của B cũng sửa hai góc của B; góc này có thể đồng thời thuộc ô bắc/nam khác. Một quy trình stitch đúng phải bảo đảm **cả bốn tile tại giao điểm X=256,Z=256** có cùng world height, không chỉ kiểm hai cạnh độc lập sau sửa.

### 7.4. Không nên “sửa” bằng cách

- Dịch nguyên tile lên/xuống vài centimet để khớp **một điểm**, khiến các điểm mép khác lệch.
- Thêm một mesh che khe nhưng không sửa collider/height data.
- Chỉnh Terrain transform scale khác 1 như một cách ép khớp bề mặt.
- Gọi `SetNeighbors` rồi tin nó tự hợp nhất heightmap.
- Copy toàn bộ normalized border giữa hai tile có **base Y/height range khác**.
- Clamp mọi normalized target vượt [0,1] về 0/1 mà không báo lỗi.
- Smoothing từng tile độc lập sát seam sau khi đã stitch.
- Chạy script sửa tự động trên TerrainData asset được nhiều tile chia sẻ khi chưa biết phụ thuộc.

## 8. LOD seam, normal seam và texture seam khác khe độ cao

### 8.1. Heightmap PASS nhưng mắt vẫn thấy ranh giới

Khi max world height gap ≈ 0 mà đường ranh vẫn nổi bật, các nguyên nhân có thể là:

- **LOD mismatch:** hai tile dùng lưới render khác mật độ khi camera thay đổi; cần neighbor topology/LOD stitching thích hợp.
- **Normals:** dù hai border heights giống nhau, độ dốc các hàng/cột **bên trong** hai tile khác nhau, tạo normal shading discontinuity.
- **Terrain Layers:** splatmap/texture blend weights ở hai mép không khớp, làm một bên đất đá, bên kia cỏ.
- **Holes:** một tile có Terrain holes ở biên mà tile kia không.
- **Trees/Details:** phân bố vegetation khác tạo một đường thẳng bất thường.
- **Materials/Lighting:** shader, tile-specific triplanar/UV scale, light probes hoặc baked lighting khác nhau.
- **Floating-point precision:** ở world coordinates rất lớn, chuyển động camera và sampling có thể rung; xem floating origin/world partition strategy.
- **Camera clipping/far terrain:** geometry/occlusion/streaming không được đồng bộ ở thời điểm chuyển vùng.

**Đối chiếu world heights là phép đo điều kiện hình học**, không phải chứng nhận chất lượng hình ảnh cuối cùng.

### 8.2. SetNeighbors hỗ trợ điều gì?

Ở lưới 2×2 được tạo ở mục 5, mã gọi:

```csharp
terrain.SetNeighbors(left, top, right, bottom);
```

Theo convention Terrain của Unity:

- `left` = ô -X;
- `top` = ô +Z;
- `right` = ô +X;
- `bottom` = ô -Z.

Thông tin neighbor giúp hệ Terrain quản lý **tương tác LOD giữa các tile kề nhau** để giảm những vấn đề ở đường tiếp giáp khi render. Nó **không thay thế các mẫu heightmap** của bạn; max gap vẫn có thể >0 nếu source height khác nhau.

Một số phiên bản có `Auto Connect` và `Grouping ID` để tự liên kết. Chọn **một cơ chế nhất quán**: tự động kết nối đúng group khi project hỗ trợ, hoặc quản lý `SetNeighbors` thủ công khi tile load/unload. Nếu cả hai cùng thay topology, khó xác định nguyên nhân một neighbor bị trỏ sai.

### 8.3. Kiểm normals và shading có hệ thống

1. Xác nhận validator **PASS** với cả cạnh đông–tây và bắc–nam.
2. Tạm dùng một Terrain Layer/material **đồng nhất** trên hai ô để loại yếu tố texture.
3. Chuyển camera đến seam góc thấp, đổi ánh sáng/giờ trong ngày.
4. Kiểm có đường tối sáng còn lại khi heights khớp.
5. So các sample **hàng/cột kề mép** ở cả hai tile; đạo hàm bên trong ảnh hưởng normals.
6. Nếu tạo từ master heightmap, dùng phương pháp smoothing có **padding/chồng lấn vùng xử lý** rồi cắt kết quả, tránh erosion riêng rẽ theo tile.
7. Kiểm neighbor LOD ở cả góc gần và xa; chụp bằng Frame Debugger nếu cần kiểm draw/render geometry.
8. Trước khi áp giải pháp shader, xác định đây là **normal seam**, không phải delta height.

Một đường gãy về **độ dốc** có thể xuất hiện dù hai mép cao độ giống nhau. Sửa duy nhất border heights không làm slope hai phía liên tục; có thể phải điều chỉnh vùng lân cận seam hoặc cách tính normals/material.

### 8.4. Texture UV/alphamap cũng cần world continuity

Splatmap/alphamap dùng độ phân giải và cách nội suy riêng, **khác heightmap resolution**. Không dùng `GetHeights` để suy texture blend weights; đây là hai loại dữ liệu. Cần kiểm:

- mỗi tile có Terrain Layers giống hoặc phù hợp quy tắc biome;
- texture tiling dùng **world scale** tương thích;
- blend weights ở đường ranh không nhảy đột ngột;
- không có texture seam do wrap mode/normal map/lighting;
- thông số material/shader cho tất cả tile khớp trong vùng liền mạch.

**Đừng yêu cầu mọi biome đều cùng một texture ở biên**: một ranh giới biome có thể có chủ đích, nhưng cách chuyển tiếp cần được thiết kế; khác với khe hình học không mong muốn.

## 9. Đánh giá seam giữa các ô có heightmap gốc khác nhau

### 9.1. Heightmap chia từ ảnh lớn

Nếu world được tạo từ một ảnh heightmap độ phân giải cao, cần giữ **một sample chung** khi cắt. Với 2 tile, mỗi tile 257 samples theo X, master cần **513 samples** dọc X cho hai ô:

\[
(257-1) \cdot 2 + 1 = 513.
\]

Với lưới 2×2, master heightmap cần **513×513 samples** cho toàn bộ mặt phẳng 512×512 units ở spacing 1 unit. Các vùng cắt:

| Tile | Dải cột X master | Dải hàng Z master |
| --- | --- | --- |
| `T(0,0)` | 0–256 | 0–256 |
| `T(1,0)` | 256–512 | 0–256 |
| `T(0,1)` | 0–256 | 256–512 |
| `T(1,1)` | 256–512 | 256–512 |

Các dải này **bao gồm chung hàng/cột 256**, không phải loại bỏ một bên để tránh duplicate. Các mẫu biên được duplicate **về lưu trữ** nhưng đại diện cho **cùng tọa độ thế giới**.

### 9.2. Nguồn DEM/height data có đơn vị khác

Với dữ liệu địa hình ngoài đời thực:

- DEM thường cung cấp elevations trong hệ tọa độ/đơn vị riêng; cần chuyển về world X/Z và Y của Unity.
- Kiểm datum, scale, height range, negative altitudes và offset Y.
- Đừng normalize **riêng từng tile theo min/max cục bộ** rồi kỳ vọng các normalized heights sẽ cùng có ý nghĩa. Cần một **hệ độ cao thế giới chung**, hoặc ghi rõ origin/size.y để chuyển đổi.
- Nếu có no-data vùng rìa DEM, phải lấp/chặn đúng trước khi chia ô.
- Khi resample, dùng bộ lọc phù hợp và xử lý overlap ở biên để tránh stair-step.
- Ghi provenance: nguồn DEM, phép chuyển hệ tọa độ, cell size, filter và version.

Ví dụ hai tile dùng normalized h=0.4 nhưng tile A có base Y=0, size.y=100 còn B có base Y=20, size.y=100: world heights **40 và 60**, lệch **20 units**. Kiểm hNormalized đơn lẻ sẽ báo nhầm PASS.

### 9.3. Ưu tiên thống nhất grid trong giai đoạn đầu

Nếu một tile là N=257, tile kế là N=513, bộ kiểm trực tiếp trong mục 6 **cố ý dừng** để tránh so index không tương ứng. Khi thật sự muốn hỗ trợ LOD tài nguyên nhiều resolution:

1. Chọn một bộ **world-space sample positions** trên đường seam.
2. Nội suy height từ cả hai tile ở **cùng world coordinates**, không cùng chỉ số.
3. Chọn bước đo đủ nhỏ để thấy sai lệch giữa các samples.
4. Kiểm geometry ở nhiều Terrain LOD trong player/Editor.
5. Tách sai số do **height field** với sai số do mesh stitching.
6. Ghi rõ tolerance và cách nội suy để reviewer có thể lặp phép đo.

Đừng đơn giản upsample một tile bằng nhân bản hàng/cột nếu mục tiêu là địa hình mượt; có thể sinh terraces và normals không liên tục.

## 10. QA bằng Scene View và Game View sau kiểm dữ liệu

### 10.1. Bốn vị trí camera nên có

- **Top-down tile layout:** nhìn toàn lưới 2×2; kiểm tile origin và diện tích phủ.
- **Along X seam:** camera sát mép world X=256, nhìn về phía +Z; kiểm ranh T(0,0)–T(1,0).
- **Along Z seam:** camera sát world Z=256, nhìn về phía +X; kiểm ranh T(0,0)–T(0,1).
- **Center four-corner:** camera nhìn điểm (X=256,Z=256), nơi cả bốn tiles gặp nhau; kiểm height và normals đồng thời.

Tại mỗi điểm, thử góc nhìn thấp/vừa/cao và nhiều chất lượng Terrain LOD. Nếu dùng camera nhân vật, cho nhân vật đi qua seam liên tục để phát hiện va chạm/độ cao không mượt.

### 10.2. Một bảng evidence cho QA

| Ca | Cặp tile | Điều đo dữ liệu | Điều quan sát | Kết quả cần ghi |
| --- | --- | --- | --- | --- |
| S1 | T(0,0) → T(1,0) | Max/mean world-Y gap đông–tây. | Camera dọc X=256. | PASS/FAIL với giá trị và ảnh. |
| S2 | T(0,0) → T(0,1) | Max/mean world-Y gap nam–bắc. | Camera dọc Z=256. | PASS/FAIL với giá trị và ảnh. |
| S3 | T(1,0) → T(1,1) | Seam theo +Z bên phải. | Camera top-down/góc thấp. | PASS/FAIL. |
| S4 | T(0,1) → T(1,1) | Seam theo +X bên trên. | Camera top-down/góc thấp. | PASS/FAIL. |
| S5 | Giao 4 tile | Bốn world heights tại X/Z=256. | Đường gãy normal/góc. | Sai số max của 4 giá trị. |
| S6 | LOD gần | So khi Terrain ở LOD chi tiết. | Có crack/đổi normal không? | Capture/notes. |
| S7 | LOD xa | So khi Terrain giảm mức chi tiết. | Crack xuất hiện ở khoảng cách nào? | Capture/notes. |
| S8 | Texture seam | So Terrain Layer blend và tiling. | Vệt màu/dirt/grass không hợp? | Capture/notes. |
| S9 | Collision | Đi nhân vật qua đường ranh. | Có bị hụt/bật lên? | Steps/device. |
| S10 | Player build | Camera đi qua lưới trên target. | Frame time, tải dữ liệu và memory. | Build ID/profiler evidence. |

Giá trị `PASS` chỉ được ghi **sau khi chạy thật**, không lấy ví dụ `maxGap=0` làm bằng chứng. Ghi cả kích thước tile, resolution, world offsets và tolerance để người khác tái hiện.

### 10.3. Không dùng riêng Frame Debugger làm phép đo cao độ

Unity Frame Debugger hữu ích để kiểm draw calls, culling, material/terrain shader pass và render targets. Nhưng nó **không phải công cụ chính xác nhất để so 257 cặp world heights**; dùng `GetHeights`/validator. Nếu validator PASS mà hình ảnh vẫn có crack, hãy dùng Frame Debugger/Scene View và Terrain neighbors để tìm **lỗi hiển thị, LOD hoặc normal**.

Ngược lại, Profiler/Memory Profiler trả lời liệu một lưới 4 tile có tăng chi phí render/streaming; chúng không chỉ ra trực tiếp **cột sai index** của heightmap.

## 11. Chỉ số seam cần lưu khi mở rộng lên hàng trăm tile

### 11.1. Định nghĩa ba chỉ số

Với N cặp samples ở một seam, gọi \(\delta_i = |Y_{A,i}-Y_{B,i}|\):

\[
\text{maxGap}=\max_i \delta_i,
\qquad
\text{meanGap}=\frac{1}{N}\sum_i\delta_i,
\qquad
\text{failCount}=\sum_i[\delta_i>\varepsilon].
\]

Ngưỡng \(\varepsilon\) là **tolerance theo world units** do dự án chọn. Trong bài: \(\varepsilon=0.02\). Nếu `maxGap=0.36`, `meanGap=0.12` và `failCount=42` trên N=257, có **42 vị trí vượt 2 cm**; hai con số max/mean giúp phân biệt **một điểm lỗi sắc nhọn** với **cả dải seam lệch nhẹ**.

**Max gap chưa nói lỗi kéo dài bao nhiêu mét.** Có 42 mẫu vượt ngưỡng tại spacing 1 m không nhất thiết tạo một đoạn liên tục dài 42 m; phải xem **vị trí các indices fail và nhóm các đoạn liên tiếp**.

### 11.2. Độ dài seam và số lượng phép đo

Với lưới \(\text{tilesX} \times \text{tilesZ}\), số **cặp tile kề nhau** khi kiểm mỗi cặp một lần là:

\[
E = (\text{tilesX}-1)\,\text{tilesZ}
  + \text{tilesX}\,(\text{tilesZ}-1).
\]

Ví dụ lưới 2×2:

\[
E=(2-1)\cdot2 + 2\cdot(2-1)=4\ \text{seams}.
\]

Với lưới 10×10, số seam là \(9\cdot10 + 10\cdot9 = 180\). Nếu mỗi seam dùng N=257 samples, batch validator thực hiện \(180\cdot257 = 46\,260\) cặp so. Số này đủ nhỏ cho một **Editor validation pass** đọc border arrays, thay vì quét mọi sample của toàn bộ 100 TerrainData.

### 11.3. Gắn chỉ số với asset/revision

Một dòng kết quả batch nên có:

```text
scene=WorldPrototype
tileA=Terrain_0_0
tileB=Terrain_1_0
direction=EastWest
resolution=257
tileSizeXZ=256x256
toleranceWorldUnits=0.02
maxGap=0.00
meanGap=0.00
failCount=0
sourceCommit=<git-commit>
terrainDataAssets=<asset-paths-or-GUIDs>
```

Các số trong ví dụ là **minh họa**. CI có thể chuyển bất kỳ `failCount>0` thành lỗi với link đến tile/asset. Nếu tolerance bằng 0, cần cân nhắc sai số float/compression và chọn cách xác minh exact bytes phù hợp; một ngưỡng quá nhỏ có thể tạo false positives mà không giúp chất lượng render.

Đừng cho validator tự sửa mọi TerrainData sau khi báo lỗi: kết quả fail là **bằng chứng để điều tra**; việc thay thế dữ liệu art phải được review và bảo đảm source heights không mất.

## 12. Giữ hai mép liền nhau khi world streaming

### 12.1. Từ lưới tĩnh tới các ô được tải theo vùng

Trong một game lớn, bạn có thể đặt từng Terrain tile và props/collider của nó trong **additive scene**, hoặc quản lý assets bằng Addressables theo khu vực. Khi player di chuyển, một hệ thống streaming chọn tập tile cần load.

Một luồng tối thiểu:

```mermaid
flowchart TD
    A["Player ở world X/Z"] --> B["Xác định tile coordinate"]
    B --> C["Chọn vùng cần load / vùng cần giữ"]
    C --> D["Tải TerrainData, scene, collider, props"]
    D --> E["Đặt tile đúng world origin"]
    E --> F["Kiểm data/registry, nối neighbors đang hiện diện"]
    F --> G["Cho phép player đi qua seam"]
    G --> H["Khi rời xa: tháo neighbors / unload an toàn"]
    H --> B
```

Chỉ thay thời điểm load/unload **không làm dữ liệu seam tốt hơn**. Nếu hai tile vốn có world heights lệch, stream chúng vào/ra chỉ khiến lỗi **xuất hiện tại thời điểm người chơi đến gần**. Vì vậy seam validation nên là một bước **authoring/build-time**, còn runtime stream manager chịu trách nhiệm topology/availability.

### 12.2. Tính tile coordinate theo world position

Với world origin của bản đồ ở `(originX, originZ)` và tile size 256, chỉ số nguyên:

\[
i_x = \left\lfloor \frac{X_{\text{world}}-\text{originX}}{256} \right\rfloor,\qquad
i_z = \left\lfloor \frac{Z_{\text{world}}-\text{originZ}}{256} \right\rfloor.
\]

C# tương ứng:

```csharp
Vector2Int GetTileIndex(
    Vector3 worldPosition,
    Vector2 worldOriginXZ,
    float tileSize)
{
    return new Vector2Int(
        Mathf.FloorToInt(
            (worldPosition.x - worldOriginXZ.x) / tileSize),
        Mathf.FloorToInt(
            (worldPosition.z - worldOriginXZ.y) / tileSize));
}
```

Dùng `Mathf.FloorToInt`, **không ép kiểu `(int)`** cho tọa độ âm, vì ép kiểu về 0 khác floor. Ví dụ world X = −0,1 và originX=0 phải cho tile index −1, không phải 0.

Ở điểm seam world X=256, công thức chọn tile index 1. Chọn tile bên phải hay bên trái cho **tọa độ đúng trên ranh** đều có thể được, nhưng phải có **quy tắc nhất quán** cho ownership, physics query và loading. Không để cùng một object bị spawn hai lần chỉ vì cả hai tile nhận ownership của border point.

### 12.3. Nối lại neighbors khi tile xuất hiện hoặc biến mất

Một registry đơn giản lưu các Terrain đã load theo `Vector2Int(x,z)`. Khi tập loaded thay đổi, có thể cập nhật neighbors **cho tất cả tile đang hiện diện**:

```csharp
using System.Collections.Generic;
using UnityEngine;

public static class LoadedTerrainNeighborLinker
{
    // Dùng riêng khi hệ thống chọn manual SetNeighbors.
    // Registry chỉ chứa Terrain đã được đặt đúng grid.
    public static void Refresh(
        IReadOnlyDictionary<Vector2Int, Terrain> loaded)
    {
        foreach (KeyValuePair<Vector2Int, Terrain> pair
                 in loaded)
        {
            Vector2Int key = pair.Key;
            Terrain current = pair.Value;

            if (current == null)
                continue;

            current.allowAutoConnect = false;

            Terrain left = Find(
                loaded, key + Vector2Int.left);
            Terrain top = Find(
                loaded, key + Vector2Int.up);
            Terrain right = Find(
                loaded, key + Vector2Int.right);
            Terrain bottom = Find(
                loaded, key + Vector2Int.down);

            current.SetNeighbors(
                left, top, right, bottom);
        }
    }

    private static Terrain Find(
        IReadOnlyDictionary<Vector2Int, Terrain> loaded,
        Vector2Int key)
    {
        return loaded.TryGetValue(key, out Terrain result)
            ? result : null;
    }
}
```

**Giới hạn:** code này chỉ nối các **đối tượng đã có**; nó không tải scene, không tạo TerrainData và không kiểm tile positions. Streaming manager cần gọi `Refresh` **sau khi load/đặt đúng tile** và **sau khi loại tile sắp unload khỏi registry**, trước khi phá object để tránh neighbor cũ trỏ tới đối tượng đã bị hủy.

Nếu dự án dùng Auto Connect/Grouping ID của Unity, đừng chạy bộ SetNeighbors thủ công đồng thời nếu chưa xác định cách hai cơ chế phối hợp. Code này cũng không bảo đảm Terrain physics collider của một tile đã sẵn sàng cho player ngay tức thì.

### 12.4. Đừng unload nền ngay dưới chân người chơi

Một chiến lược đơn giản dùng **hai ngưỡng**:

- **Load radius:** tải vùng player sắp tới (chẳng hạn các tile cách player tối đa một ô theo chỉ số grid).
- **Unload radius:** chỉ tháo vùng khi player ở xa hơn (chẳng hạn hơn hai ô), tránh liên tục load/unload khi player đi ngang ranh.

Hai giá trị này là **ví dụ chiến lược hysteresis**, không phải con số tối ưu. Nhu cầu preload phụ thuộc tốc độ di chuyển, latency ổ đĩa/mạng, kích thước bundle/scene và bộ nhớ thiết bị.

Trình tự an toàn khi player đi từ A sang B:

1. Xác định B và các tile quanh B là **vùng sắp cần**, bắt đầu load trước khi đến mép.
2. Chờ B có **TerrainData, TerrainCollider và props cần thiết** được thiết lập.
3. Đặt B đúng world origin; xác minh seams/neighbor topology theo dữ liệu đã duyệt.
4. Thêm B vào registry, cập nhật `SetNeighbors` cho cả A và B.
5. Chỉ cho phép player đi qua khi collision/scene content của B đủ điều kiện.
6. Giữ A trong vùng đệm trong một khoảng phù hợp; khi tháo A, cập nhật registry/neighbors.
7. Unload additive scene/Addressables handles theo ownership; kiểm memory và reference leaks.

Nếu địa hình **chưa sẵn** lúc player tiến tới, thay vì cho nhân vật rơi xuống khoảng trống, game có thể giảm tốc/giới hạn chuyển vùng/hiển thị loading phù hợp thiết kế. Cần test điều này trên **thiết bị đích**, không chỉ máy Editor có SSD nhanh.

### 12.5. Lưu ý NavMesh, vegetation và chi tiết vùng

Height seam khớp chưa đủ cho hệ gameplay nhiều vùng:

- **TerrainCollider:** kiểm player/rigidbody đi qua seam mà không giật/rơi, nhất là khi đổi scene/physics world.
- **NavMesh:** các vùng navigation cần liên kết hợp lệ; không suy NavMesh tự nối vì Terrain khớp.
- **Trees/details:** spawn/despawn theo ownership để tránh double vegetation ở ranh.
- **Audio zones/VFX:** vùng âm thanh và particle có thể cắt đột ngột khi unload tile.
- **Lighting/occlusion:** các probe, baked data hoặc lightmap variants cần đồng bộ theo scene.
- **Save state:** dữ liệu nhân vật/nhiệm vụ trong tile unload phải được giữ bởi hệ thống độc lập, không nằm duy nhất trong GameObject bị hủy.
- **Multiplayer:** server authority/interest management cho phép client tải vùng khác nhau nhưng vẫn dùng thế giới tọa độ nhất quán.

Những hệ này nằm ngoài bài kiểm border heights; chúng là lý do **tile grid registry và dữ liệu world coordinate** cần được thiết kế ngay từ đầu.

## 13. Profiling: nhiều tile có thật sự cải thiện hiệu năng?

### 13.1. So ba biến thể có kiểm soát

| Biến thể | Thiết kế | Câu hỏi |
| --- | --- | --- |
| **A — Single Terrain** | Một patch Terrain lớn với chất lượng phù hợp. | Chi phí gốc, culling, memory? |
| **B — Four loaded tiles** | Lưới 2×2 luôn hiện diện. | Nhiều Terrain GameObjects làm CPU/render tăng hay giảm? |
| **C — Streamed tiles** | Chỉ load tile theo vùng gần player. | Có giảm memory/draw nhưng tạo streaming hitch không? |

Để so công bằng, cần khống chế:

- tổng **diện tích world** được hỗ trợ, diện tích camera thực nhìn thấy;
- độ phân giải heightmap/mật độ hình học tương đương theo world distance;
- terrain layers, textures, vegetation, detail density và shadow distance;
- quality, Terrain pixel error/LOD, render pipeline, resolution và camera path;
- build type, máy/thiết bị, Unity version và thermal state;
- số lần chạy, đoạn đi qua seam và thời điểm thực hiện load.

**Không so một Terrain 512×512 có 513 samples với bốn Terrain 256×256 có mỗi tile 513 samples rồi kết luận vì nhiều tile mà chất lượng/FPS khác** — mật độ heightmap đã thay đổi, không cùng workload.

### 13.2. Chỉ số nên ghi

- **CPU Timeline:** culling, Terrain update, scene load/unload và job scheduling.
- **GPU frame time:** địa hình, shadows, terrain textures và vegetation (nếu backend hỗ trợ).
- **Frame time p50/p95/p99:** đặc biệt lúc camera/player băng qua seam.
- **Memory:** TerrainData, textures, trees/details, loaded scenes, peak khi hai vùng chồng thời gian load.
- **GC.Alloc:** streaming scripts/registry/logging, không chỉ render.
- **Physics:** spikes khi TerrainCollider được load, rebuild hoặc kích hoạt.
- **I/O/network:** asset download/load, deserialization và time-to-visible của tile.
- **Correctness:** max/mean height gap, LOD cracks, collider pass, terrain layer continuity.

Frame Debugger giúp xem terrain render passes/targets; **Unity Profiler và công cụ GPU/Memory trên player** mới phù hợp để kết luận hiệu năng. Đừng benchmark FPS khi Frame Debugger đang step draw calls.

### 13.3. Một ví dụ phân tích số liệu giả định

Giả sử trên một thiết bị mục tiêu, camera path đi 60 giây qua ba tile, sau khi warm-up và thử nhiều lượt:

| Biến thể | p95 frame time | Peak memory | Hitch lúc vào tile |
| --- | ---: | ---: | --- |
| A — Single Terrain | 19,2 ms | 820 MiB | Không có load tile |
| B — Four loaded | 18,0 ms | 910 MiB | Không có load tile |
| C — Streaming | 17,1 ms | 680 MiB | Một số spike 44 ms |

**Đây hoàn toàn là số giả định**, không phải đo trên Unity. Nó minh họa: biến thể C có p95/peak memory tốt hơn nhưng vẫn có hitch 44 ms lúc load. Cần xem **distribution/time series theo sự kiện streaming**, không chỉ p95 trung bình, và kiểm nhận thức người chơi. Nếu game target 60 FPS, ngân sách mỗi frame khoảng \(1000/60≈16,67\) ms; cả ba ví dụ có p95 cao hơn mức đó.

### 13.4. Phân biệt nguyên nhân hở seam và hitch

Một cú giật khi vượt ranh có thể do:

- chậm **load additive scene/Addressables**;
- tạo/chuyển TerrainData/Collider;
- phân bổ texture/meshes và GPU upload;
- shader variants/compilation hoặc materials mới;
- instantiation trees/details;
- GC allocations;
- frame pacing/thermal throttling;
- **thay đổi world position** do floating origin không được xử lý nhất quán.

Độ cao tại seam **có thể khớp** mà hitch vẫn xảy ra. Ngược lại, FPS rất ổn nhưng max height gap 0,36 m vẫn là lỗi hình học. Cần đánh giá **chất lượng seam** và **performance streaming** độc lập rồi đối chiếu chúng.

## 14. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân | Kiểm và khắc phục |
| --- | --- | --- |
| Hai ô có khe liên tục | Origin B lệch khỏi A + size.x/z. | Đo world footprint trước, sửa transform. |
| Hai ô đặt đúng nhưng thành vách | Border hNormalized/world height không khớp. | So đúng cột cuối–cột đầu/hàng cuối–hàng đầu. |
| Validator báo lỗi resolution | N khác nhau hoặc tile width/length khác. | Thống nhất grid hoặc dùng world-space interpolation validator. |
| Validator PASS nhưng có đường tối | Normals/lighting/texture seam. | Xem slope lân cận biên và materials. |
| Chỉ hở khi LOD xa | Neighbors không đúng, mesh LOD mismatch. | SetNeighbors/Auto Connect đúng nhóm, kiểm pixel error. |
| Vùng góc giữa 4 tiles bị hở | Stitch từng cặp gây corner mismatch. | So bốn world heights tại giao điểm. |
| Khe biến mất khi kéo tile lên | Dịch origin che một vị trí nhưng làm lệch nơi khác. | Hoàn nguyên, sửa source height data. |
| Cùng normalized height mà khác world Y | Base Y hoặc size.y khác. | Đổi worldY rồi mới so/repair. |
| Copy edge vào B tạo đỉnh/đáy phẳng | normalizedB vượt [0,1] rồi bị clamp. | Dừng, chọn height range/origin/source hợp lệ. |
| Sửa một tile làm tile khác đổi | Hai Terrain dùng chung TerrainData asset. | Kiểm asset identity, tách dữ liệu khi cần. |
| Noisy seam sau erosion | Xử lý noise/erosion độc lập trên từng tile. | Erosion với padding trên nguồn thế giới, chia sau. |
| Splatmap/grass có vệt thẳng | Alphamap/TerrainLayer/detail masks khác. | Kiểm texture/world-scale và blend dọc biên. |
| Có lỗ nhìn xuyên Terrain | Terrain holes không khớp tại biên. | Kiểm holes maps và collider theo vùng. |
| Player bị rơi khi qua seam | Tile B chưa load/Collider chưa sẵn. | Preload, giữ tile A và state gating. |
| Vùng được load nhưng neighbor chỉ một chiều | Registry/SetNeighbors không refresh toàn tập. | Cập nhật cả hai phía theo 4 hướng. |
| Chuyển ranh bị load/unload liên tục | Không có hysteresis. | Dùng load radius/unload radius riêng. |
| Terrain mới hiện nhưng bóng/texture sai | Shader/material/lightmap phụ thuộc scene chưa load. | Kiểm dependencies, render pipeline và quality. |
| Far world rung/nứt dù source đúng | Precision/floating origin/transform mismatch. | Kiểm tọa độ lớn và chiến lược origin shift. |
| Sửa heightmap rồi scene vẫn chưa cập nhật | TerrainData/Collider/LOD cần được refresh tùy API. | Dùng API update đúng Unity version, kiểm Editor/Player. |
| Kiểm ngoài Editor không giống | Build settings, assets/streaming quality khác. | Player build trên thiết bị đích, ghi build ID. |

## 15. Bài tập tự luyện

### Bài 1 — Tính khoảng cách mẫu

Hai ô Terrain A và B cùng có `size.x=256`, `size.z=256`, `heightmapResolution=257`. Tính \(\Delta x,\Delta z\). Nếu B nằm bên phải A tại X=256, cột cuối của A và cột đầu B có cùng world X bằng bao nhiêu?

### Bài 2 — Index khi đọc mép

Hãy điền chính xác bốn đối số `GetHeights(xBase,yBase,width,height)` để so mép **đông–tây** giữa A và B, mỗi ô N=257. Mảng trả về có shape gì? Phần tử nào ứng với world Z tại hàng i?

### Bài 3 — So theo world Y

Tile A có origin world Y=10, `size.y=100`, mẫu normalized `0.25`. Tile B có origin world Y=−5, `size.y=160`, normalized `0.25`. Hai world heights là bao nhiêu và max gap tại điểm này? Phép so hNormalized có phát hiện lỗi không?

### Bài 4 — Trường hợp 0,36 m

Hai tile cùng origin Y=0 và `size.y=120`. Tại một cặp mẫu biên A có h=0.250, B có h=0.253. Tính world Y hai phía, gap và so với tolerance 0,02 world unit. Nếu 1 unit=1 m thì đổi ra centimet.

### Bài 5 — Master heightmap cho lưới 2×2

Mỗi tile có `N=257` samples trên một cạnh. Với world grid liên tục, master heightmap tối thiểu cần bao nhiêu samples mỗi chiều để chia thành **2×2 tiles** với một hàng/cột được dùng chung? Ghi dải chỉ số cho T(1,1).

### Bài 6 — SetNeighbors không sửa cao độ

Sau khi gọi `SetNeighbors` đúng, QA vẫn thấy một bờ cao 0,4 m giữa A và B ngay cả ở LOD gần. Validator cũng báo max gap 0,4. Nên xử lý bằng TerrainData hay bằng thông tin neighbor? Vì sao?

### Bài 7 — Bốn ô chung một góc

Một lưới 2×2 có 4 tile đang gặp nhau tại world (X=256,Z=256). Hãy nêu bốn vị trí index trên các heightmap 257×257 tương ứng điểm chung đó. Nếu ba tile cao 35 m còn tile thứ tư cao 35,08 m, kết quả với tolerance 0,02 m ra sao?

### Bài 8 — Streaming xuyên biên

Player ở gần X=255 và sẽ sang tile B bắt đầu tại X=256. Tile B chưa load collider, còn A sắp bị unload do manager chỉ kiểm “tile index hiện tại”. Nêu ít nhất 5 bước sửa workflow để tránh rơi nhân vật, hở seam tạm thời và neighbor reference lỗi.

### Bài 9 — Tìm lỗi từ bằng chứng

Validator báo `maxGap=0.0000`, nhưng Scene View góc thấp thấy đường gãy tối kéo dài theo seam; lúc camera rời xa còn xuất hiện một khe chớp nháy. Hãy đề xuất cách phân biệt **normal/material seam** với **LOD crack** và công cụ phù hợp.

### Gợi ý tự đối chiếu

**Bài 1:** \(\Delta x=\Delta z=256/(257-1)=1\) unit. A cột 256 có world X=256 và B cột 0 cũng X=256.

**Bài 2:** `A.GetHeights(256,0,1,257)` và `B.GetHeights(0,0,1,257)`. Mảng mỗi bên `[257,1]`, phần tử `[i,0]` tương ứng cùng world Z.

**Bài 3:** A: \(10+0.25\cdot100=35\). B: \(−5+0.25\cdot160=35\). Gap **0** dù origins/scales khác. Đây là ví dụ **normalized heights giống nhau và world heights cũng giống nhau một cách tình cờ**; chỉ so normalized không chứng minh mọi điểm seam khớp vì ở những h khác, world heights có thể lệch. Chẳng hạn với h=0.5 cả hai: A=60, B=75, gap=15.

**Bài 4:** A world Y=30, B world Y=30,36, gap=0,36 world unit = **36 cm** nếu 1 unit=1m. Vượt tolerance 0,02 m, **FAIL**.

**Bài 5:** \(2\cdot(257-1)+1=513\) samples theo mỗi chiều. Tile T(1,1) lấy master X **256–512** và Z **256–512**; hàng/cột 256 trùng các tile kế.

**Bài 6:** Max gap 0,4 m có nghĩa dữ liệu/transform thế giới không khớp; `SetNeighbors` hỗ trợ **LOD edge topology**, không chỉnh height values. Kiểm layout/height nguồn, sửa height data rồi chạy validator lại.

**Bài 7:** T(0,0) index `[256,256]`; T(1,0) index `[256,0]`; T(0,1) index `[0,256]`; T(1,1) index `[0,0]` theo dạng `[rowZ,colX]`. Một giá trị cao 35,08 so ba giá trị 35,00 tạo max pair gap **0,08m**, vượt 0,02m → FAIL.

**Bài 8:** Tính tile index + preload tiles lân cận; chờ TerrainData/Collider của B sẵn; đặt origin chính xác; xác minh dữ liệu seams; add B vào registry và refresh neighbors; giữ A tới khi player qua an toàn; dùng hysteresis load/unload; unload với release handles/cleanup đúng.

**Bài 9:** Dùng validator + Scene View để xác nhận hình học khớp; thử material/Terrain Layer đồng nhất và ánh sáng khác để phân biệt **normal/material**; kiểm slope sample sát biên. Sau đó đổi khoảng cách camera/LOD, kiểm `SetNeighbors`/Auto Connect, pixel error và render geometry/Frame Debugger để xác định **LOD crack**. Không sửa heightmap khi validator đã chứng minh gap ≈0.

## 16. Checklist nghiệm thu chia ô Terrain

### Thiết kế world grid

- [ ] Đã xác định world origin, tile size, grid indices và quy tắc +X/+Z.
- [ ] Tất cả tiles trong nhóm có footprint/resolution tương thích với phép so seam.
- [ ] Heightmap spacing dùng `size.x/(N−1)`, `size.z/(N−1)`.
- [ ] Terrain transforms không xoay/scale ngoài thiết kế; origins đặt đúng multiples của tile size.
- [ ] Từng tile có `TerrainData` identity/asset path đúng, không vô ý dùng chung asset khi cần chỉnh riêng.
- [ ] Mỗi tile dùng height samples từ cùng hệ world coordinate/master data.
- [ ] Các hàng/cột chung được giữ khi cắt master heightmap.
- [ ] Dữ liệu TerrainData, .asset/.meta, scene và source heightmap có phiên bản/backup.

### So sánh và sửa đường ranh

- [ ] Cặp tile được chọn đúng hướng: B +X hoặc +Z của A.
- [ ] `GetHeights` được truy cập theo `[rowZ,colX]`, không nhầm với world Y.
- [ ] So **world Y**, không chỉ normalized height nếu origin/range khác.
- [ ] Max/mean/failCount được ghi theo tolerance thống nhất.
- [ ] Đã chạy đủ các seam trong lưới (lưới 2×2 có **4 cạnh giữa tile**).
- [ ] Bốn tile ở giao điểm chung có cùng world height theo tolerance.
- [ ] Mọi chỉnh sửa edge có backup/Undo/bản nguồn, không tự clamp dữ liệu ngoài miền.
- [ ] Sau repair đã re-run validator và kiểm corners/neighbor seams liên quan.
- [ ] `SetNeighbors`/Auto Connect được dùng đúng cơ chế, không bị hiểu là công cụ sửa heightmap.
- [ ] Nếu height data PASS nhưng còn vệt, đã kiểm normals, Terrain Layers, holes, LOD.

### QA, streaming và hiệu năng

- [ ] Scene/Game View được kiểm từ trên xuống, góc thấp, gần/xa và góc 4 tile.
- [ ] Nhân vật/collider đi qua seam ổn, không hụt/hụt bước khi tile load.
- [ ] Tile được preload trước khi player vào vùng, không unload nền dưới chân.
- [ ] Registry/neighbor topology cập nhật khi load/unload, không giữ reference tới Terrain đã hủy.
- [ ] Đã đánh giá texture/vegetation/Audio/NavMesh continuity ở biên theo yêu cầu gameplay.
- [ ] Có log/QA capture với Scene revision, target, height resolution, tolerance.
- [ ] Không suy FPS tăng chỉ do chia Terrain; có baseline/Profiler trên player khi cần.
- [ ] Đã đo CPU/GPU frame time, memory và streaming hitch với workload nhất quán.
- [ ] Trên thiết bị đích, không có seam phát sinh do quality/LOD/precision khác Editor.
- [ ] Các giới hạn chưa triển khai (streaming system đầy đủ, multi-resolution interpolation, large-world origin) được ghi rõ.

**Kết luận:** chia bản đồ thành nhiều ô Terrain chỉ an toàn khi **world layout và dữ liệu cao độ có chung hệ tham chiếu**. Trên mỗi seam, hãy so cặp mẫu **cột cuối–cột đầu** hoặc **hàng cuối–hàng đầu**, tính sai số bằng **world Y**, rồi phân biệt lỗi heightmap với **LOD, normals, textures và streaming topology**. Trong GAME_UNITY, bộ kiểm seam chạy ở Editor cùng quy trình đặt tile/neighbor rõ ràng là nền tảng để mở rộng thế giới, tải các vùng chơi theo nhu cầu và đo hiệu năng trên thiết bị đích mà không gây ra những đường nứt khó truy tìm.
