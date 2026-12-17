# Tạo lưới mặt đường dọc theo spline và xử lý đoạn cong gấp làm các tam giác chồng nhau

Trong một game lái xe làm bằng Unity, nhà thiết kế dùng **Spline** để kéo dài đường nhựa qua địa hình. Khi đường gần thẳng, mesh có hai dải mép trái/phải rất đẹp. Nhưng ở góc cua gấp hoặc đoạn quay đầu, vài tam giác **lật mặt, chồng lên nhau**, vệt texture bị kéo thành hình nhọn và collider xuất hiện chỗ lõm khiến xe vấp. Nếu chỉ tăng số đoạn chia spline, đôi khi lỗi còn xuất hiện ở nhiều tam giác hơn.

Đây là bài thuộc chương **Địa hình và tải vùng chơi** của **GAME_UNITY**: phát triển/phát hành game bằng Unity, tổ chức Scene, GameObject và Prefab, viết C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Mục tiêu là **tạo mặt đường dạng dải mesh theo spline, phát hiện chỗ cong không thể extrude an toàn và xử lý bằng miter/bevel, chỉnh bán kính cua hoặc tái tạo topology đúng**.

**Ranh giới kỹ thuật:** Bài dùng Unity 6 và Unity Splines **2.7–2.8** theo tài liệu package; đây là một **đường mở** (open spline), nằm gần mặt phẳng **XZ**, chiều rộng cố định, không hỗ trợ nút giao nhiều đường hoặc đường thắt nút như cầu vượt. Mã thực hành có bộ **kiểm tra fail-safe**: trường hợp giao cắt hoặc đoạn cua quá gấp sẽ **từ chối phát sinh mesh sai**, kèm hướng sửa hình học. Nó **không tự biến mọi vòng chữ U thành một road polygon hợp lệ**. Các số chiều rộng, khoảng cách, góc và tiêu chí PASS được đặt riêng cho bài học, không phải giá trị mặc định của Unity.

> **Nguyên tắc:** Một đoạn cua có bán kính nhỏ hơn **nửa bề rộng mặt đường** có thể khiến đường offset ở phía trong tạo nếp gấp/giao nhau. **Lấy mẫu nhiều hơn không thay đổi hình học bất khả thi**. Cần sửa đường tâm, độ rộng hoặc dùng thuật toán hợp nhất/triangulate polygon có xử lý self-intersection, không chỉ gọi `Mesh.RecalculateNormals()`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Spline centerline**, cặp **rail trái/phải**, **ribbon mesh**, UV, triangle winding, normals và MeshCollider.
2. Dùng **SplineContainer.CalculateLength** và **EvaluatePosition** lấy mẫu đường tâm trong world space, rồi chuyển về local space của mesh owner.
3. Hiểu sự khác biệt giữa tham số spline **t∈[0,1]** và **khoảng cách theo cung**, tránh giả định lấy bước đều theo t sẽ cho spacing đều theo mét.
4. Tạo hai điểm trái/phải tại mỗi mẫu bằng **tangent trên XZ và vector vuông góc**, rồi nối hai mặt cắt bằng hai tam giác đúng winding.
5. Giải thích vì sao đổi hướng 90°, 150° hoặc gần 180° làm **miter length** tăng, hai rail gập lại hoặc tam giác đảo chiều.
6. Phân biệt **miter join**, **bevel join**, **round join**, smoothing path và **boolean union + polygon triangulation** khi xử lý góc cua.
7. Viết C# tạo mesh có **miter giới hạn, bevel tại chỗ quá nhọn, kiểm tra winding và giao cắt rail** để không đưa mesh lỗi vào Scene.
8. Hiểu **đâu là giới hạn của bevel**: một join có thể làm mặt đường hẹp cục bộ; geometry tự giao nhau trên phạm vi rộng cần chuyển sang sửa spline hoặc polygon-union.
9. Kiểm tra UV theo **khoảng cách tích lũy**, normals, bank/slope, collider và chuyện seam khi chia thành nhiều vùng streaming.
10. Biết chọn **Spline Extrude Road preset** của Unity khi yêu cầu chỉ là extrude cơ bản, và khi nào cần mesh generator tùy biến.
11. Lập ma trận thử cho đường thẳng, cua chữ S, cua chữ U, chỗ gần trùng điểm, overpass, winding, collider và tải/unload vùng.
12. Dùng Profiler, Scene Gizmos, Mesh Inspector và kiểm thử trên thiết bị đích để đưa ra giới hạn width, sample density và chi phí rebuild.

## 2. Bức tranh: từ spline tới mặt đường có hai rail

Spline xác định **đường tâm liên tục** `C(t)`. Chúng ta lấy chuỗi điểm `P0,P1,...,Pn` theo nó. Ở mỗi điểm có hướng đi gần đúng `T_i` và hướng ngang mặt đường `R_i`; từ đó dựng hai rail:

\[
L_i = P_i - \frac{w}{2}R_i,\qquad
R^{edge}_i = P_i + \frac{w}{2}R_i
\]

Trong đó `w` là **tổng bề rộng** và `R_i` là vector đơn vị **bên phải** đường, nằm trên XZ.

```text
              đường tâm (Spline)
                    P0 ---- P1 ---- P2
                L0   |      |      |   L2
   rail trái -------/-------/-------/
   rail phải -------\\------\\------\\
                R0          R1      R2

Mỗi mặt cắt là 2 vertices [Left, Right].
Mỗi cặp mặt cắt liên tiếp tạo 1 quad = 2 triangles.
```

Sơ đồ chỉ minh họa ý niệm, không tỉ lệ. Với `N` mặt cắt đơn giản, ta có:

- **2N vertices** (chưa tính phần đỉnh thêm cho bevel, đường nối, lề đường).
- **2(N−1) triangles** cho spline **mở**.
- Số indices: **6(N−1)**.
- UV: `u=0` ở rail trái, `u=1` ở rail phải; `v` tăng theo **độ dài đường tâm**.

### 2.1. Hướng trái/phải trên mặt phẳng XZ

Nếu hướng đi chuẩn hóa là `T=(tx,0,tz)` thì:

\[
R = \operatorname{normalize}(\mathrm{Up}\times T)=(tz,0,-tx)
\]

Dùng `Vector3.Cross(Vector3.up, tangent)`; với tuyến đường đi về `+Z`, rail phải nằm về `+X`. Hệ trục cần nhất quán. Nếu đổi `Cross(tangent, Vector3.up)` thì hai rail bị đảo, kéo theo **winding** của triangles và mặt nhìn thấy.

### 2.2. Winding để mặt đường hướng lên

Cho face đầu gồm `L_i, L_{i+1}, R_i` và face sau gồm `R_i, L_{i+1}, R_{i+1}`. Trên mặt phẳng XZ với hướng đi `+Z`, chúng có normal **+Y**:

```csharp
// Each ring contains [Left, Right].
int a = 2 * i;
int b = a + 1;
int c = 2 * (i + 1);
int d = c + 1;

triangles.Add(a);
triangles.Add(c);
triangles.Add(b);

triangles.Add(b);
triangles.Add(c);
triangles.Add(d);
```

Nếu `Vector3.Cross(v1-v0, v2-v0).y < 0`, triangle có **winding quay xuống** theo XZ; vật liệu có back-face culling có thể khiến nó biến mất khi nhìn từ trên. `RecalculateNormals` tính lại normal **theo triangles đã có**, không đổi winding hoặc sửa giao nhau.

## 3. Ba nguồn lỗi khi qua góc cua gấp

### 3.1. Dùng normal theo từng sample mà không xây join

Phương pháp sơ khai dựng rail bằng `normal(T_i)` tại từng vị trí rồi nối quad. Khi hướng T quay rất nhanh giữa hai điểm, rail bên trong có thể chạy lùi hoặc **hai quads liên tiếp cắt nhau**. Trường hợp spline tự gấp chữ U, đường tâm **không tự giao nhau** vẫn có thể sinh **dải mặt đường tự đè** vì hai bên cách nhau quá gần so với chiều rộng.

### 3.2. Miter không giới hạn tạo mũi nhọn

Với hai đoạn đường tâm nối tại góc đổi hướng `θ`, nửa bề rộng `h=w/2`. Nếu kéo dài hai đường offset của chúng tới điểm giao, độ dài miter lý tưởng là:

\[
m = \frac{h}{\cos(\theta/2)}
\]

| Góc đổi hướng | Hệ số `m/h` | Nếu tổng width = 6 m, h = 3 m |
| ---: | ---: | ---: |
| 0° | 1,000 | 3,00 m |
| 45° | ≈1,082 | ≈3,25 m |
| 90° | ≈1,414 | ≈4,24 m |
| 120° | 2,000 | 6,00 m |
| 150° | ≈3,864 | ≈11,59 m |
| 170° | ≈11,474 | ≈34,42 m |
| 180° | Không xác định | Không thể miter hữu hạn |

Vì thế một road rộng 6 m với góc 150° có thể sinh đầu miter dài gần **11,6 m** ở rail! Nếu khoảng cách hai điểm lấy mẫu kề nhau ngắn hơn đoạn miter, triangle **tự giao**, normals bị đảo hoặc UV bị kéo dài.

### 3.3. Bán kính cong nhỏ hơn nửa width

Với offset lý tưởng của một đường cong phẳng có bán kính cong `ρ`, rail phía trong có bán kính xấp xỉ `ρ−h`. Khi `ρ≤h`, offset trong xuất hiện chỗ suy biến/gập, cho dù lấy mẫu vô hạn.

**Ví dụ do bài đặt:**

- Tổng width `w=6 m` → `h=3 m`.
- Đường tâm rẽ theo cung bán kính `ρ=2 m` → rail trong có `ρ−h=-1 m` theo phép tính local: **không còn một offset thông thường hợp lệ**.
- Tăng density từ 1 sample/m lên 10 sample/m **không tạo lại được 1 m bán kính bị thiếu**.
- Cách an toàn: **tăng bán kính rẽ**, **thu hẹp mặt đường trong khu vực đó** nếu thiết kế cho phép, hoặc đưa vùng này vào **road junction/boolean polygon triangulation** riêng.

## 4. Ba chiến lược hình học: chọn đúng trước khi viết code

| Chiến lược | Tác dụng | Khi phù hợp | Giới hạn |
| --- | --- | --- | --- |
| **Miter join** | Giao hai đường offset kéo dài ở một góc. | Góc vừa, miter không quá dài so với segment. | Góc quay đầu tạo mũi nhọn dài vô hạn. |
| **Bevel join** | Cắt mũi nhọn bằng đoạn nối xiên. | Góc nhọn vừa, muốn tránh spike, chấp nhận bo mép kiểu chamfer. | Có thể thu hẹp mặt đường tại đỉnh; không tự sửa self-crossing xa nhau. |
| **Round join** | Dùng cung hoặc nhiều triangles tạo mép ngoài bo tròn. | Đường/viền cần chất lượng silhouette cao. | Cần thêm vertices, UV và robust corner topology. |
| **Tăng bán kính / sửa spline** | Làm đường tâm mượt và rộng góc hơn. | Cua có curvature quá lớn so với width. | Đổi level layout/gameplay, cần QA xe/camera. |
| **Thu nhỏ width có kiểm soát** | Giảm `h`, tránh offset trong singular. | Đường có đoạn thắt hợp lý theo thiết kế. | Có thể ảnh hưởng va chạm và luật giao thông. |
| **Polygon union + triangulation** | Hợp nhất footprint dải đường giao nhau, rồi tam giác hóa miền hợp lệ. | Đoạn giao chữ X/Y/T, vòng chữ U chồng, nút giao, đường ôm sát. | Cần thuật toán polygon 2D robust và xử lý vật liệu/UV/collider riêng. |

**Quy tắc của lab:** miter khi `m/h≤2`; khi vượt giới hạn, chèn **bevel wedge có cảnh báo**; nếu validator phát hiện tam giác đảo hoặc rail cắt nhau, **không publish mesh đó**. Đây là thiết kế **fail closed**: không hứa mọi góc đều tự sửa bằng bevel.

### 4.1. Bevel trong mã demo có đổi bề rộng không?

Có. Ở fallback cho góc gấp, demo đưa điểm **rail phía trong** về gần **tâm cua**, giữ mép phía ngoài thành hai đầu nối xiên. Điều này tránh miter nhọn nhưng làm **bề rộng cục bộ giảm** tại cua. Nếu bài thiết kế đòi giữ đúng **6 m mặt đường ở mọi nơi**, phải áp dụng giải pháp khác: tăng bán kính, thay hình học path hoặc tạo road polygon/offset với xử lý topology thật.

### 4.2. Giao nhau của hai đoạn không kề nhau

Một đường đi kiểu chữ S gấp hoặc U có thể khiến **segment 10 gần segment 50**. Dù **mọi miter tại các điểm mẫu đều ngắn**, hai đoạn ribbon vẫn có thể trùng footprint. Bộ kiểm **giao cắt rail không kề nhau** ở mục 9 có ích để chặn ca này. Nhưng kiểm giao cắt cạnh đơn thuần **không phát hiện hết** trường hợp polygon **nằm hoàn toàn bên trong polygon khác** hoặc chồng các dải phẳng có rail trùng nhau; production cần polygon intersection/union và test hình học mạnh hơn.

## 5. Dùng Unity Splines: Road preset hay mesh generator riêng?

Unity Splines hiện có **SplineContainer**, **Spline Extrude** và **SplineMesh**. Trong Splines 2.7–2.8, **Spline Extrude > Shape Extrude > Road** tạo cross-section phẳng có gờ nhỏ (lip), **Segments Per Unit** điều khiển mật độ mesh; bạn có thể dùng cùng một Spline Container để tạo cả mặt đường/lề đường. Đây là điểm khởi đầu hợp lý nếu không có góc cua đặc biệt. Tài liệu chính thức: [Splines 2.8 Road shape](https://docs.unity.cn/Packages/com.unity.splines%402.8/manual/extrude-component.html), [SplineMesh API](https://docs.unity.cn/Packages/com.unity.splines%402.7/api/UnityEngine.Splines.SplineMesh.html).

**Tuy nhiên:** preset Road không thay thế việc kiểm **giao nhau của offset polygon** ở hairpin, ngã ba hoặc đường rộng hơn bán kính. Với nhu cầu **chặn mesh đảo, thay join policy, điều chỉnh UV, chia chunk và biết vì sao reject**, ta tạo generator riêng trong bài.

### 5.1. Setup Scene để thực hành

Tạo trong **một Unity test project**; đây là hướng dẫn người học, **không phải file mới worker sẽ tạo**:

```text
Assets/
├── Scripts/Roads/
│   ├── RoadRibbonGeometry.cs
│   └── SplineRoadMeshBuilder.cs
├── Materials/
│   └── RoadAsphalt.mat
└── Scenes/
    └── RoadCurveLab.unity
        ├── SplineRoad
        │   └── SplineContainer (1 open spline)
        ├── RoadMesh
        │   ├── MeshFilter
        │   ├── MeshRenderer
        │   ├── SplineRoadMeshBuilder
        │   └── MeshCollider (optional)
        ├── Ground
        └── Camera
```

1. Mở **Window > Package Manager**, cài **Splines** tương thích Editor. Tạo GameObject có `SplineContainer`, **một Spline mở** với vài knot; không dùng spline closed ở lab này.
2. Tạo đường tâm với các vị trí minh họa trên XZ: `(0,0,0) → (0,0,10) → (8,0,16) → (16,0,16)`; dùng tangent handles để tạo cua cong.
3. Đặt **RoadMesh root scale = (1,1,1)** và không dùng non-uniform scale. Đặt `SplineRoad` và `RoadMesh` dưới cùng world origin nếu có thể.
4. Tạo Material asphalt đơn giản (URP Lit/Built-in Standard tùy pipeline); `MeshRenderer` dùng Material đó, shader hai mặt **không** phải cách sửa winding.
5. Gắn `SplineRoadMeshBuilder`, kéo `SplineContainer` vào Source, `MeshFilter` vào Target. Đặt **width=6m**, khoảng lấy mẫu khoảng **0,6m**, miter ratio **2**, giới hạn góc quay đầu **160°**.
6. Nhấn **Context Menu → Rebuild Road** để tạo mesh. Nếu xảy ra validation failure, generator giữ **không có mesh/collider** và log lý do; thay đổi Spline/width/geometry rồi rebuild.
7. Dùng Scene view **Wireframe**, bật Gizmos và Frame Debugger để xem rail/các tam giác, không dựa hoàn toàn vào texture.

**Phiên bản API:** `SplineContainer.EvaluatePosition(int splineIndex,float t)` trả về vị trí **world space** theo tài liệu Splines 2.8; `CalculateLength(int)` trả chiều dài **world space**. Nếu bạn đọc `SplineContainer.Spline` trực tiếp, dữ liệu knot thuộc **local space của container**. **Không trộn tọa độ local của spline với world của mesh owner**.

## 6. Lấy mẫu spline mà không lẫn tham số t với khoảng cách mét

`SplineContainer.EvaluatePosition(0,t)` với `t∈[0,1]` có thể lấy mẫu:

```csharp
using Unity.Mathematics;
using UnityEngine.Splines;

float3 p = splineContainer.EvaluatePosition(0, t);
Vector3 worldPoint = new Vector3(p.x, p.y, p.z);

// Chuyển world -> local của GameObject chứa Road Mesh.
Vector3 roadLocal = roadMeshRoot.InverseTransformPoint(worldPoint);
```

**Cẩn thận:** `t=0.5` là tham số ratio của spline, không luôn đúng **nửa chiều dài cung** đối với mọi curve/parameterization. Thí nghiệm của bài đặt số mẫu từ `CalculateLength/targetSpacing` nhưng vẫn phân bố đều theo t. Do đó **khoảng cách thực giữa các samples có thể không đều**.

### 6.1. Quy trình sampling đủ dùng cho lab

- Ước tính `N = ceil(splineLength / targetSpacing) + 1`, giới hạn số samples để không vượt memory/index budget.
- Duyệt `t=i/(N−1)`, gọi `EvaluatePosition`.
- Bỏ những điểm liền kề quá gần nhau (độ dài XZ dưới epsilon), vì chúng làm phép chuẩn hóa tangent chia gần 0.
- Tính `arcDistance[i]` bằng tổng độ dài `Vector3.Distance(P_i,P_{i−1})` của **dây cung đã lấy mẫu**, dùng UV `v=distance/textureRepeatMeters`.
- Nếu góc giữa hai chord liên tiếp quá lớn, tăng sampling/adaptive subdivision **để mô tả độ cong chính xác hơn**; nhưng nếu bán kính nhỏ hơn half width, tăng sample vẫn không giải quyết self-intersection.
- Khi cần spacing **xấp xỉ theo mét** ổn định, xây **bảng tích lũy độ dài cung** bằng dense samples rồi nội suy ngược từ mục tiêu `s` sang `t`. Đó là cải tiến của mục 13, không ngầm giả định trong code cơ bản.

### 6.2. Vì sao sample theo tangent có thể tạo rail nhấp nhô?

`EvaluateTangent(t)` là đạo hàm spline ở t (world space ở SplineContainer), nhưng nếu spline tạo một cusp hoặc vector tangent gần 0, việc lấy hướng ngang có thể **không ổn định**. Bài dùng hướng **chord trước và chord sau** tại mỗi điểm mẫu để tạo join miter; đây là cách phù hợp cho ribbon tạo từ polyline. Muốn smooth normals trên curve đủ mịn, có thể so với tangent spline và dùng parallel transport frame cho đường 3D.

## 7. Hình học của miter join trên XZ

Tại mẫu nội bộ `i`, đặt:

- `d_prev` = hướng chuẩn hóa từ `P_{i−1}` đến `P_i` trên XZ.
- `d_next` = hướng chuẩn hóa từ `P_i` đến `P_{i+1}` trên XZ.
- `n_prev = Up × d_prev`, `n_next = Up × d_next`: hai vector phải.
- `b = normalize(n_prev + n_next)`: hướng miter hai phía.
- `q = dot(b, n_next)`, khi `q>0`, dịch offset chuẩn theo `h/q`.

\[
R_i^{edge}=P_i+b\cdot \frac{h}{q},\quad
L_i=P_i-b\cdot \frac{h}{q}
\]

Khi `q≈0`, hai đoạn gần quay ngược: hệ số trở nên rất lớn, **không được chia trực tiếp**. Mã dùng threshold và fallback; với góc gần 180° còn có **hard reject**, yêu cầu nhà thiết kế sửa đường.

### 7.1. Vì sao cần giới hạn miter theo cả bề rộng và chiều dài segment?

Giới hạn `m/h≤2` bảo đảm không có đầu mũi quá **hai lần nửa đường**. Nhưng một miter 5 m vẫn có thể vượt qua đoạn chord dài 1 m và chồng tam giác ở join kế tiếp. Vì vậy sau khi dựng strips, cần **kiểm winding và rail crossing**. Có thể thêm guard dạng:

\[
\text{miterLength} < \min(\text{adjacentChordLengths})\times k
\]

với `k` phù hợp layout. Tuy nhiên chỉ một bất đẳng thức cục bộ không thay kiểm overlap toàn dải; bài dùng validator riêng để quyết định PASS/REJECT.

### 7.2. Khi bevel, rail ngoài tạo một tam giác nối

Với góc trái gấp, **rail phải là mép ngoài**. Ta tạo hai mặt cắt tại cùng tâm `P_i`:
- Face A có Left = `P_i` (rail trong được thu về tâm), Right = `P_i+n_prev×h`.
- Face B có Left = `P_i`, Right = `P_i+n_next×h`.
- Nối hai mặt cắt bằng một **triangle wedge** bên ngoài, một triangle suy biến bỏ qua.

Với cua phải, đảo vai trò Left/Right. Cách này **cắt mũi nhọn miter**, nhưng tạo **đoạn đường bị hẹp ở đỉnh cua**. Khi đường phải giữ nguyên chiều rộng để xe chạy, không coi bevel-demo là lời giải cuối.

## 8. Code 1 — `RoadRibbonGeometry.cs`: tạo dải miter/bevel và từ chối hình học nguy hiểm

Tạo script `Assets/Scripts/Roads/RoadRibbonGeometry.cs`. Đây là **hàm geometry thuần C# dùng UnityEngine vectors**, không phụ thuộc Splines package; nhờ vậy có thể test bằng các tọa độ tay. Đầu vào là **danh sách điểm local-space của mesh root** đã được lấy mẫu trên **mặt phẳng gần XZ**.

### 8.1. Kết quả có cả chẩn đoán

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class RoadMeshData
{
    public Vector3[] Vertices;
    public Vector2[] Uvs;
    public int[] Triangles;
    public int BevelCount;
    public int RingCount;
}

public static class RoadRibbonGeometry
{
    private const float MinChord = 0.001f;
    private const float AreaEpsilon = 0.00001f;

    private struct Ring
    {
        public Vector3 Left;
        public Vector3 Right;
        public float Distance;

        public Ring(Vector3 left, Vector3 right, float distance)
        {
            Left = left;
            Right = right;
            Distance = distance;
        }
    }

    public static float MiterFactorDegrees(float angleDegrees)
    {
        float halfRadians =
            0.5f * angleDegrees * Mathf.Deg2Rad;
        float cosine = Mathf.Cos(halfRadians);

        return cosine > 0.00001f
            ? 1f / cosine : float.PositiveInfinity;
    }

    public static bool TryBuild(
        IReadOnlyList<Vector3> centers,
        float roadWidth,
        float miterLimitRatio,
        float uvRepeatMeters,
        out RoadMeshData result,
        out string error)
    {
        result = null;
        error = "";

        if (centers == null || centers.Count < 2 ||
            !FinitePositive(roadWidth) ||
            !FinitePositive(uvRepeatMeters) ||
            !FinitePositive(miterLimitRatio) ||
            miterLimitRatio < 1f)
        {
            error = "Need >=2 points, width>0, repeat>0, miter>=1.";
            return false;
        }

        int n = centers.Count;
        float half = roadWidth * 0.5f;
        var directions = new Vector3[n - 1];
        var distances = new float[n];

        // Validate every chord before normalizing directions.
        for (int i = 0; i < n - 1; i++)
        {
            if (!Finite(centers[i]) || !Finite(centers[i + 1]))
            {
                error = "Non-finite spline sample.";
                return false;
            }

            Vector3 chord = centers[i + 1] - centers[i];
            Vector3 planar = new Vector3(chord.x, 0f, chord.z);
            if (planar.sqrMagnitude < MinChord * MinChord)
            {
                error = "Near-duplicate samples on XZ; merge points.";
                return false;
            }

            directions[i] = planar.normalized;
            distances[i + 1] =
                distances[i] + chord.magnitude;
        }

        // Reject non-neighbor centerline crossings.
        for (int i = 0; i < n - 1; i++)
        for (int j = i + 2; j < n - 1; j++)
        {
            if (ProperCrossXZ(
                centers[i], centers[i + 1],
                centers[j], centers[j + 1]))
            {
                error = "Centerline crosses itself in XZ.";
                return false;
            }
        }

        var rings = new List<Ring>(n * 2);
        int bevelCount = 0;

        for (int i = 0; i < n; i++)
        {
            Vector3 dPrev = directions[Mathf.Max(0, i - 1)];
            Vector3 dNext = directions[Mathf.Min(n - 2, i)];
            Vector3 rPrev = RightOf(dPrev);
            Vector3 rNext = RightOf(dNext);
            Vector3 sum = rPrev + rNext;

            float dot = Mathf.Clamp(
                Vector3.Dot(dPrev, dNext), -1f, 1f);
            float turnAngle = Mathf.Acos(dot) * Mathf.Rad2Deg;

            // Near-180-degree reversal: not a valid ribbon join.
            if (turnAngle >= 160f || sum.sqrMagnitude < 0.001f)
            {
                error = "Hairpin >=160 deg at point " + i +
                        ". Smooth curve/increase radius or split junction.";
                return false;
            }

            Vector3 miterDirection = sum.normalized;
            float divisor = Vector3.Dot(miterDirection, rNext);
            if (divisor < 0.0001f)
            {
                error = "Invalid miter divisor at point " + i;
                return false;
            }

            float miterRatio = 1f / divisor;
            Vector3 center = centers[i];

            if (i == 0 || i == n - 1 ||
                miterRatio <= miterLimitRatio)
            {
                Vector3 side = miterDirection * (half * miterRatio);
                rings.Add(new Ring(
                    center - side,
                    center + side,
                    distances[i]));
                continue;
            }

            // Bevel fallback on strong but not reversed turns.
            // This pinches the INNER rail toward the center.
            // It does NOT preserve the true constant road width.
            float turn = dPrev.x * dNext.z -
                         dPrev.z * dNext.x;
            float chordMin = Mathf.Min(
                (centers[i] - centers[i - 1]).magnitude,
                (centers[i + 1] - centers[i]).magnitude);

            float uvNudge = Mathf.Min(
                0.05f * roadWidth, 0.20f * chordMin);

            if (Mathf.Abs(turn) < 0.0001f)
            {
                error = "Ambiguous turn near point " + i;
                return false;
            }

            if (turn > 0f)
            {
                // Positive turn on XZ -> outside is RIGHT.
                rings.Add(new Ring(
                    center,
                    center + rPrev * half,
                    distances[i] - uvNudge));
                rings.Add(new Ring(
                    center,
                    center + rNext * half,
                    distances[i] + uvNudge));
            }
            else
            {
                // Negative turn -> outside is LEFT.
                rings.Add(new Ring(
                    center - rPrev * half,
                    center,
                    distances[i] - uvNudge));
                rings.Add(new Ring(
                    center - rNext * half,
                    center,
                    distances[i] + uvNudge));
            }

            bevelCount++;
        }

        // Reject proper intersections between non-adjacent rails.
        // This does not replace general 2D polygon union.
        if (HasNonNeighborRailCrossing(rings))
        {
            error = "Offset rails cross away from a join. " +
                    "Reduce width, smooth spline or use polygon union.";
            return false;
        }

        var verts = new List<Vector3>(rings.Count * 2);
        var uv = new List<Vector2>(rings.Count * 2);
        var tris = new List<int>(rings.Count * 6);

        foreach (Ring ring in rings)
        {
            verts.Add(ring.Left);
            verts.Add(ring.Right);

            float v = ring.Distance / uvRepeatMeters;
            uv.Add(new Vector2(0f, v));
            uv.Add(new Vector2(1f, v));
        }

        for (int i = 0; i < rings.Count - 1; i++)
        {
            int a = i * 2;
            int b = a + 1;
            int c = a + 2;
            int d = a + 3;

            if (!AddTriangleSafe(verts, tris, a, c, b,
                                out error) ||
                !AddTriangleSafe(verts, tris, b, c, d,
                                out error))
            {
                error += " (between rings " + i +
                         " and " + (i + 1) + ")";
                return false;
            }
        }

        if (tris.Count == 0)
        {
            error = "All triangles are degenerate.";
            return false;
        }

        result = new RoadMeshData
        {
            Vertices = verts.ToArray(),
            Uvs = uv.ToArray(),
            Triangles = tris.ToArray(),
            BevelCount = bevelCount,
            RingCount = rings.Count
        };
        return true;
    }

    private static bool AddTriangleSafe(
        List<Vector3> vertices, List<int> indices,
        int a, int b, int c, out string error)
    {
        error = "";
        float normalY = Vector3.Cross(
            vertices[b] - vertices[a],
            vertices[c] - vertices[a]).y;

        if (normalY < -AreaEpsilon)
        {
            error = "Triangle winding flipped on XZ.";
            return false;
        }

        // The bevel's pinched inner corner can create
        // exactly one zero-area triangle: skip it.
        if (normalY > AreaEpsilon)
        {
            indices.Add(a);
            indices.Add(b);
            indices.Add(c);
        }
        return true;
    }

    private static bool HasNonNeighborRailCrossing(
        List<Ring> rings)
    {
        for (int i = 0; i < rings.Count - 1; i++)
        for (int j = i + 2; j < rings.Count - 1; j++)
        {
            Ring a0 = rings[i], a1 = rings[i + 1];
            Ring b0 = rings[j], b1 = rings[j + 1];

            if (ProperCrossXZ(a0.Left, a1.Left, b0.Left, b1.Left) ||
                ProperCrossXZ(a0.Right, a1.Right, b0.Right, b1.Right) ||
                ProperCrossXZ(a0.Left, a1.Left, b0.Right, b1.Right) ||
                ProperCrossXZ(a0.Right, a1.Right, b0.Left, b1.Left))
                return true;
        }
        return false;
    }

    private static bool ProperCrossXZ(
        Vector3 a, Vector3 b, Vector3 c, Vector3 d)
    {
        float abC = OrientXZ(a, b, c);
        float abD = OrientXZ(a, b, d);
        float cdA = OrientXZ(c, d, a);
        float cdB = OrientXZ(c, d, b);

        // Strict crossing, excludes touch/collinear overlap.
        return Opposite(abC, abD) && Opposite(cdA, cdB);
    }

    private static bool Opposite(float a, float b)
    {
        return (a > AreaEpsilon && b < -AreaEpsilon) ||
               (a < -AreaEpsilon && b > AreaEpsilon);
    }

    private static float OrientXZ(Vector3 a, Vector3 b, Vector3 c)
    {
        return (b.x - a.x) * (c.z - a.z) -
               (b.z - a.z) * (c.x - a.x);
    }

    private static Vector3 RightOf(Vector3 direction)
    {
        return new Vector3(direction.z, 0f, -direction.x);
    }

    private static bool FinitePositive(float x)
    {
        return x > 0f &&
               !float.IsNaN(x) && !float.IsInfinity(x);
    }

    private static bool Finite(Vector3 v)
    {
        return !float.IsNaN(v.x) && !float.IsInfinity(v.x) &&
               !float.IsNaN(v.y) && !float.IsInfinity(v.y) &&
               !float.IsNaN(v.z) && !float.IsInfinity(v.z);
    }
}
```

### 8.2. Ba kiểm tra trong builder có mục đích khác nhau

- **Centerline crossing**: không cho phép một spline **cắt chính nó trên XZ** trong chế độ single road ribbon. Đường cầu vượt có hai độ cao khác nhau **vẫn cắt trên XZ** và bị bài lab từ chối; đây là lựa chọn bảo thủ, không phải kết luận 3D roads không thể có cầu vượt.
- **Rail crossing**: phát hiện **giao cắt đúng nghĩa (proper intersection)** giữa các rail ở những segment không kề nhau. Nó giúp bắt chữ U có hai dải mép xuyên nhau ngay cả khi centerline chưa cắt.
- **Triangle winding**: loại các faces bị lật xuống theo phép chiếu XZ. Bevel có một face suy biến diện tích 0 nên builder chủ động bỏ face đó, thay vì đưa triangle không có area vào Mesh.

**Validator không hoàn chỉnh cho mọi polygon:** nó **không xử lý collinear overlaps, cạnh chỉ chạm, triangle containment hoặc mọi numeric degeneracy**; validator đơn giản còn có chi phí `O(N²)` ở pha kiểm giao nhau. Vì vậy bài **chỉ cam kết không tạo mesh khi những lỗi đã kiểm được phát hiện**, không cam kết mọi mesh PASS đều không self-overlap trong mọi hình học 3D. Trước production, dùng **2D polygon intersection/boolean triangulation** đã được kiểm thử và kiểm chuẩn trên level thật.

### 8.3. Vì sao không thêm một vòng kiểm tam giác-tam giác O(N²) ở mọi rebuild?

Trong game có hàng nghìn mẫu và nhiều đoạn streaming, kiểm từng cặp face không liền kề có thể rất đắt. Bắt đầu bằng **line segment intersection** và **bounding box/grid spatial hash** để lọc cặp gần nhau; chỉ khi cần mới kiểm triangle overlap chi tiết. Nếu phải phát hiện toàn bộ footprint self-overlap, triển khai preprocessing geometry offline bằng polygon boolean, thay vì mỗi frame rebuild rồi chạy phép tính O(N²) trên Main Thread.

## 9. Code 2 — `SplineRoadMeshBuilder.cs`: lấy mẫu spline, tạo Mesh và tùy chọn collider

Tạo `Assets/Scripts/Roads/SplineRoadMeshBuilder.cs`. Script dựa trên `SplineContainer`, kiểm **open spline**, độ dài, scale của mesh owner, số điểm và status geometry; chỉ gán mesh/collider **khi TryBuild thành công**.

```csharp
using System.Collections.Generic;
using Unity.Mathematics;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Splines;

[RequireComponent(typeof(MeshFilter), typeof(MeshRenderer))]
public sealed class SplineRoadMeshBuilder : MonoBehaviour
{
    [SerializeField] private SplineContainer source;
    [SerializeField, Min(0)] private int splineIndex;

    [Header("Road ribbon")]
    [SerializeField, Min(0.1f)] private float roadWidth = 6f;
    [SerializeField, Min(0.1f)] private float sampleSpacing = 0.6f;
    [SerializeField, Range(1.0f, 4.0f)]
    private float miterLimitRatio = 2f;
    [SerializeField, Min(0.1f)] private float uvRepeatMeters = 4f;
    [SerializeField, Range(16, 20000)] private int maxSamples = 3000;

    [Header("Optional static collision")]
    [SerializeField] private MeshCollider roadCollider;

    private MeshFilter filter;
    private Mesh generatedMesh;

    private void Awake()
    {
        filter = GetComponent<MeshFilter>();
    }

    private void Start()
    {
        RebuildRoad();
    }

    [ContextMenu("Rebuild Road")]
    public void RebuildRoad()
    {
        if (filter == null)
            filter = GetComponent<MeshFilter>();

        if (source == null || source.Splines == null ||
            splineIndex >= source.Splines.Count ||
            source.Splines[splineIndex] == null)
        {
            Reject("Assign a valid SplineContainer/splineIndex.");
            return;
        }

        if (source.Splines[splineIndex].Closed)
        {
            Reject("Lab supports open splines only. " +
                   "Closed loops require seam join handling.");
            return;
        }

        Vector3 scale = transform.lossyScale;
        if ((scale - Vector3.one).sqrMagnitude > 0.0001f)
        {
            Reject("RoadMesh transform scale must be (1,1,1). " +
                   "Use geometry width in world meters.");
            return;
        }

        float length = source.CalculateLength(splineIndex);
        if (float.IsNaN(length) ||
            float.IsInfinity(length) || length < 0.01f)
        {
            Reject("Spline length invalid or nearly zero.");
            return;
        }

        int sampleCount = Mathf.Clamp(
            Mathf.CeilToInt(length / sampleSpacing) + 1,
            2,
            Mathf.Max(16, maxSamples));

        var points = new List<Vector3>(sampleCount);

        for (int i = 0; i < sampleCount; i++)
        {
            float t = i / (float)(sampleCount - 1);
            float3 p = source.EvaluatePosition(splineIndex, t);

            Vector3 world =
                new Vector3(p.x, p.y, p.z);
            Vector3 local = transform.InverseTransformPoint(world);

            // Skip only very close consecutive points;
            // sample spacing is an estimate, not exact arc length.
            if (points.Count == 0 ||
                (local - points[points.Count - 1]).sqrMagnitude >
                    0.001f * 0.001f)
                points.Add(local);
        }

        if (points.Count < 2)
        {
            Reject("No usable samples after de-duplication.");
            return;
        }

        bool ok = RoadRibbonGeometry.TryBuild(
            points,
            roadWidth,
            miterLimitRatio,
            uvRepeatMeters,
            out RoadMeshData data,
            out string error);

        if (!ok)
        {
            Reject(error);
            return;
        }

        if (data.Vertices.Length > 60000)
        {
            Reject("Too many vertices for 16-bit-friendly " +
                   "single mesh; split road into chunks.");
            return;
        }

        Mesh newMesh = new Mesh { name = "RoadRibbon_Runtime" };
        newMesh.hideFlags = HideFlags.DontSave;
        newMesh.indexFormat = IndexFormat.UInt16;

        newMesh.vertices = data.Vertices;
        newMesh.uv = data.Uvs;
        newMesh.triangles = data.Triangles;
        newMesh.RecalculateNormals();
        newMesh.RecalculateBounds();

        Mesh oldMesh = generatedMesh;
        generatedMesh = newMesh;
        filter.sharedMesh = newMesh;

        if (roadCollider != null)
        {
            // Only update during explicit rebuild.
            roadCollider.sharedMesh = null;
            roadCollider.sharedMesh = newMesh;
        }

        DestroyOwned(oldMesh);

        Debug.Log("ROAD_OK samples=" + points.Count +
                  " rings=" + data.RingCount +
                  " bevels=" + data.BevelCount +
                  " triangles=" + data.Triangles.Length / 3,
                  this);
    }

    private void Reject(string reason)
    {
        Debug.LogWarning("ROAD_REJECT: " + reason, this);
        ClearOwnedMesh();
    }

    private void ClearOwnedMesh()
    {
        if (roadCollider != null)
            roadCollider.sharedMesh = null;

        if (filter != null && filter.sharedMesh == generatedMesh)
            filter.sharedMesh = null;

        Mesh old = generatedMesh;
        generatedMesh = null;
        DestroyOwned(old);
    }

    private static void DestroyOwned(Mesh mesh)
    {
        if (mesh == null)
            return;

        if (Application.isPlaying)
            Object.Destroy(mesh);
        else
            Object.DestroyImmediate(mesh);
    }

    private void OnDestroy()
    {
        ClearOwnedMesh();
    }
}
```

### 9.1. Vòng đời đối tượng mesh không được bỏ qua

- `new Mesh` tạo tài nguyên **native**. Khi rebuild, cần thay mesh mới rồi **Destroy** mesh do builder sở hữu, không tạo thêm mesh mỗi lần mà không dọn.
- `filter.sharedMesh` được gán thẳng **mesh do builder tạo**. Script chỉ Destroy biến `generatedMesh`, **không** Destroy một imported mesh asset do người khác quản lý.
- `roadCollider.sharedMesh = null; roadCollider.sharedMesh = newMesh` sẽ khiến collider được cập nhật/cook, có thể đắt. **Không rebuild collider mỗi frame** trong một game nhiều xe đang chạy.
- `Mesh.RecalculateNormals()` giúp shading phản ánh faces mới, nhưng **không sửa đảo winding**, và **không tự tạo tangents** cho normal-map material. Với shader cần tangents, gọi `RecalculateTangents()` hoặc tự cấp tangent phù hợp.
- Dùng `IndexFormat.UInt16` để giữ compatibility tốt; giới hạn **60.000 vertices** là guard của bài. Unity cũng hỗ trợ `UInt32` nhưng một số GPU cũ không hỗ trợ, nên với world streaming nên **chia chunk** thay vì một mega-mesh.
- `RoadMesh transform scale=(1,1,1)` bảo đảm width 6 nghĩa là **6 world units** trong lab. Với non-uniform scale, các phép đo XZ và width bị méo; nếu cần hỗ trợ, sinh mesh bằng tọa độ world rồi thiết kế quy tắc transform/normal đầy đủ.
- Bản này **không tự theo dõi thay đổi Spline mỗi frame**. Nhấn Context Menu rebuild trong Editor hoặc gọi `RebuildRoad()` khi đường thực sự thay đổi. Khi tool production cần live preview, đánh dấu dirty/debounce và rebuild sau, không tạo Mesh mới ở mọi `Update`.
- `hideFlags=DontSave` nghĩa là mesh tạm của test **không được lưu thành asset**. Khi cần lưu authored road vào Scene/build/Addressables, hãy **bake mesh thành asset có GUID** bằng quy trình Editor riêng; **không coi mesh sinh trong editor là artifact build bền vững**.

### 9.2. MeshCollider cần được QA khác MeshRenderer

Một đường nhìn đúng không bảo đảm xe đi đúng. Với MeshCollider tĩnh/non-convex, Unity physics dùng triangles và có thể xuất hiện seam hoặc collider khác render nếu cập nhật lệch frame. Các lỗi gấp cạnh có thể khiến bánh xe **vấp gờ nhỏ hoặc xuyên đường**. Sau khi rebuild, chạy xe ở tốc độ vừa/cao, thăm dò Raycast xuống mặt đường, kiểm collision materials và thời điểm collider được cook. Nếu đường thuộc vùng unload, phải Destroy/cập nhật đúng cả **mesh lẫn collider** trước khi hủy tile.

## 10. Code 3 — NUnit kiểm thuật toán theo các ca độc lập

Đặt `Assets/Tests/EditMode/RoadRibbonGeometryTests.cs` vào test assembly có Unity Test Framework và reference tới assembly chứa `RoadRibbonGeometry`. Test pure geometry không cần camera, collider hay Splines Editor.

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class RoadRibbonGeometryTests
{
    private const float Eps = 0.001f;

    [Test]
    public void StraightRoad_HasUpwardFacesAndExpectedCount()
    {
        var path = new[]
        {
            new Vector3(0, 0, 0),
            new Vector3(0, 0, 5),
            new Vector3(0, 0, 10)
        };

        bool ok = RoadRibbonGeometry.TryBuild(
            path, 4f, 2f, 4f,
            out RoadMeshData mesh, out string error);

        Assert.IsTrue(ok, error);
        Assert.AreEqual(6, mesh.Vertices.Length);
        Assert.AreEqual(4, mesh.Triangles.Length / 3);
        Assert.AreEqual(0, mesh.BevelCount);

        for (int t = 0; t < mesh.Triangles.Length; t += 3)
        {
            Vector3 a = mesh.Vertices[mesh.Triangles[t]];
            Vector3 b = mesh.Vertices[mesh.Triangles[t + 1]];
            Vector3 c = mesh.Vertices[mesh.Triangles[t + 2]];
            Assert.Greater(Vector3.Cross(b - a, c - a).y, 0f);
        }
    }

    [Test]
    public void NinetyDegreeMiter_IsSquareRootOfTwo()
    {
        Assert.AreEqual(Mathf.Sqrt(2f),
            RoadRibbonGeometry.MiterFactorDegrees(90f),
            Eps);
        Assert.Greater(
            RoadRibbonGeometry.MiterFactorDegrees(150f),
            3.8f);
    }

    [Test]
    public void NinetyDegreeTurn_WillPassWithRoom()
    {
        var path = new[]
        {
            new Vector3(0, 0, 0),
            new Vector3(0, 0, 10),
            new Vector3(10, 0, 10)
        };

        bool ok = RoadRibbonGeometry.TryBuild(
            path, 2f, 2f, 4f,
            out RoadMeshData mesh, out string error);

        Assert.IsTrue(ok, error);
        Assert.AreEqual(0, mesh.BevelCount);
    }

    [Test]
    public void CompleteReversal_IsRejected()
    {
        var path = new[]
        {
            new Vector3(0, 0, 0),
            new Vector3(0, 0, 10),
            new Vector3(0, 0, 2)
        };

        bool ok = RoadRibbonGeometry.TryBuild(
            path, 6f, 2f, 4f,
            out _, out string error);

        Assert.IsFalse(ok);
        StringAssert.Contains("Hairpin", error);
    }

    [Test]
    public void CenterlineXCrossing_IsRejected()
    {
        var path = new[]
        {
            new Vector3(0, 0, 0),
            new Vector3(5, 0, 5),
            new Vector3(0, 0, 5),
            new Vector3(5, 0, 0)
        };

        bool ok = RoadRibbonGeometry.TryBuild(
            path, 1f, 2f, 4f,
            out _, out string error);

        Assert.IsFalse(ok);
        StringAssert.Contains("Centerline", error);
    }

    [Test]
    public void DuplicateAdjacentPoint_IsRejected()
    {
        var path = new[]
        {
            Vector3.zero,
            Vector3.zero,
            new Vector3(0f, 0f, 5f)
        };

        bool ok = RoadRibbonGeometry.TryBuild(
            path, 2f, 2f, 4f,
            out _, out string error);

        Assert.IsFalse(ok);
        StringAssert.Contains("Near-duplicate", error);
    }

    [Test]
    public void InvalidWidth_IsRejected()
    {
        var path = new[]
        {
            Vector3.zero,
            new Vector3(0f, 0f, 5f)
        };

        bool ok = RoadRibbonGeometry.TryBuild(
            path, 0f, 2f, 4f,
            out _, out string error);

        Assert.IsFalse(ok);
    }
}
```

**NUnit test chỉ khẳng định những ca hình học được dựng trong bài**, không chứng minh mọi spline Bezier với banking, 3D crossing hoặc triangle containment đều an toàn. Phần còn thiếu phải được kiểm bằng **Spline-integrated Play Mode tests**, Scene view wireframe và công cụ kiểm polygon của production.

### 10.1. Test nào cần chạy trong Play Mode/Player?

- Chạy từ **SplineContainer** thật sau khi Edit knots: kiểm t=0/t=1, world↔local transform và clone/Prefab.
- Rebuild với **material shader** dùng culling; xác nhận hướng face lên, UV không giật tại bevel.
- Đặt MeshCollider và chạy xe qua đoạn cong, kiểm collision seam, physic frame và latency của collider cooking.
- Khi chuyển Scene/tile, xác nhận mesh native cũ được Destroy, không leak vào Memory Profiler.
- Test trên thiết bị đích: CPU spikes lúc rebuild, GPU triangles/draw calls, collider cost và LOD.

## 11. Thí nghiệm cua 90°, 150° và quay đầu gần 180°

Một thí nghiệm có ích cần **giữ cùng width=6 m**, sau đó chỉ đổi hình học cua. Quan sát cả Scene Wireframe, log của builder và MeshCollider; không chỉ nhìn texture.

| Ca | Góc đổi hướng ở polyline | Miter lý thuyết (`h=3m`) | Mục tiêu xử lý |
| --- | ---: | ---: | --- |
| **A — cua vừa** | 45° | ≈3,25 m | Miter ngắn, rail và winding hợp lệ nếu các chord đủ dài. |
| **B — góc vuông** | 90° | ≈4,24 m | Miter ratio ≈1,414; với limit 2 vẫn giữ miter. |
| **C — góc gấp** | 150° | ≈11,59 m | Vượt limit 2; chuyển bevel, kiểm hẹp mép trong/rail crossing. |
| **D — gần quay đầu** | 170° | ≈34,42 m | **Reject** vì vượt guard 160°; phải sửa spline/width. |
| **E — quay đầu đúng** | 180° | Không hữu hạn | **Không tạo mesh bằng ribbon thông thường**. |

### 11.1. Tạo các điểm đường tâm có thể tái hiện

Để tách phép thử join khỏi Bezier interpolation, tạo polyline tay dùng trực tiếp `RoadRibbonGeometry.TryBuild`. Ví dụ cua 90° trên XZ:

```csharp
Vector3[] path90 =
{
    new Vector3(0, 0, 0),
    new Vector3(0, 0, 10),
    new Vector3(10, 0, 10)
};

// Full width 6m, half-width 3m, miter limit 2.
bool ok = RoadRibbonGeometry.TryBuild(
    path90, 6f, 2f, 4f,
    out RoadMeshData mesh, out string error);
```

**Nếu `ok=false`**, không ép render để “xem thử”; in `error` rồi giảm width, tăng độ dài đoạn thẳng giữa các join hoặc đổi path. Spline Bezier thật được lấy mẫu dày hơn có thể sinh góc rẽ **phân bố trên nhiều samples**, vì vậy tỷ lệ bevel của một đường spline mượt không giống một polyline góc vuông.

### 11.2. Không nên giảm width âm thầm khi phát hiện góc 150°

Một pipeline tự ý thu hẹp 6 m xuống còn 2 m ở cua trong khi collider/AI/NavMesh vẫn giả sử 6 m sẽ gây xe va lề hoặc NPC chọn đường đi ngoài mặt đường. Nếu thiết kế cho phép **width profile**, phải có **authoring metadata** cho đoạn thắt, dùng cùng profile cho **renderer, collider, decal, navigation và spawn placement**. Một **bevel** tự động là chẩn đoán/sửa topology sơ cấp, không phải quyết định gameplay độc lập.

## 12. UV, normals và mép đường ở các đoạn nối

### 12.1. UV theo chiều dài đường tâm

Dùng `u∈[0,1]` từ trái sang phải và `v = accumulatedDistance / textureRepeatMeters`. Với `textureRepeatMeters=4`:

- Mỗi **4 m dọc đường** tăng `v` lên **1**.
- UV của dải đường dài 20 m sẽ có `v=5` ở cuối, nếu Material Texture Wrap Mode cho phép Repeat.
- Khi sample t không đều, `v` theo tích lũy dây cung giúp mật độ texture gần đều hơn so với `v=t×constant`.

**Nhược điểm bevel trong lab:** hai face cắt góc được tạo tại cùng center nhưng có `v` xê dịch nhỏ (`uvNudge`) để tránh UV area bằng 0 ở tam giác ngoài. Texture vẫn có thể bị **kéo/chụm** gần join. Nếu phải sơn làn đường hoặc đặt road marking chính xác, hãy tạo **UV theo ranh giới polygon offset** hoặc tách asphalt, shoulder và decals thành các pass/mesh riêng.

### 12.2. `RecalculateNormals` không thay việc sửa triangles

- Nếu winding của triangle bị đảo, normal được tính có thể quay xuống; bật shader **double sided** chỉ che phần mất mặt, không giải quyết collision hoặc UV.
- Mặt đường phẳng có normal gần +Y; với độ dốc y thay đổi, normal nên nghiêng theo surface. Khi nhiều materials hoặc UV seam tách vertex, `RecalculateNormals` có thể tạo vệt shading ở seam.
- Với normal-mapped asphalt, `RecalculateNormals` **không tạo tangents**. Dùng `mesh.RecalculateTangents()` hoặc cung cấp tangent tự tính, rồi test shader pipeline thực.

### 12.3. Lề đường, vỉa hè và kẻ làn

Không nên chỉ nới width của asphalt để tạo shoulder rồi tin rằng thứ tự rail phù hợp. Một cross-section có thể có nhiều vertices:

```text
left shoulder   lane left     center     lane right   right shoulder
     |              |            |            |             |
     v0             v1           v2           v3            v4
```

Mỗi sample sẽ có 5 vertices thay vì 2; thuật toán join phải xử lý **nhiều offset distances** và cùng guard về curvature. Những rail ở phía xa tâm hơn có nguy cơ tự giao nhau **sớm hơn**. Khi có curb, guard cần dùng **max lateral offset** chứ không chỉ half width asphalt.

### 12.4. Các biện pháp tránh z-fighting

Nếu mặt đường nằm đúng độ cao với Terrain, GPU có thể vẽ các pixel nhấp nháy do **z-fighting**. Không chữa bằng cách bật `ZTest Always` cho đường; như vậy đường có thể vẽ xuyên vật thể. Chọn một offset Y nhỏ có kiểm thử, hoặc **terrain cut/flatten** và xử lý material/decal phù hợp. Offset **không** sửa triangle tự chồng do lưới đường.

## 13. Bám địa hình, độ nghiêng và thế giới nhiều cao độ

### 13.1. Dùng Terrain height đúng hệ tọa độ

Với Terrain thông thường, có thể dùng `Terrain.SampleHeight(worldPosition)` để lấy **chiều cao tương đối theo Terrain data**, rồi **cộng `terrain.transform.position.y`** nếu dùng kết quả này làm world Y. Với địa hình có Terrain transform/yaw/scale bất thường, xác minh API/coordinate convention của version Unity.

Ví dụ minh họa **trước khi gửi điểm vào RoadRibbonGeometry**:

```csharp
using UnityEngine;

public static class RoadTerrainProjector
{
    public static Vector3 ProjectWorldPoint(
        Terrain terrain, Vector3 pointWorld, float clearance)
    {
        if (terrain == null)
            return pointWorld;

        // Terrain.SampleHeight returns height relative to Terrain.
        float worldY =
            terrain.SampleHeight(pointWorld) +
            terrain.transform.position.y;

        return new Vector3(
            pointWorld.x,
            worldY + clearance,
            pointWorld.z);
    }
}
```

**Không áp phép chiếu height cho cầu vượt/hầm**: điểm spline trên cầu phải giữ cao độ riêng, không kéo xuống mặt Terrain. Với game có nhiều Terrain tiles, chọn **đúng Terrain chứa pointWorld**, không gọi `Terrain.activeTerrain` cho mọi điểm rồi giả sử nó bao toàn thế giới.

### 13.2. Chọn frame khi đường có độ dốc hoặc banking

Bài code dùng `Up=Vector3.up` để tạo width trên **mặt phẳng ngang XZ**, giữ mỗi cặp rail cùng Y; mặt đường có thể nghiêng theo hướng tiến do thay đổi center Y, nhưng **chưa có superelevation/banking ngang**.

Với đường 3D phải nghiêng theo mặt dốc và bank:

1. Lấy `tangent` 3D hợp lệ của spline.
2. Chọn `up` ổn định từ Terrain normal hoặc `SplineContainer.EvaluateUpVector`, **không** suy từ cross product gây flip khi tangent gần thẳng đứng.
3. Trực giao hóa: `right = normalize(cross(up, tangent))`, `correctedUp = normalize(cross(tangent, right))` theo quy ước chiều đã chọn.
4. Dùng một **parallel-transport frame** hoặc kỹ thuật chống twist khi đi qua đoạn độ dốc cao để không lật rail/texture.
5. Kiểm thanh giằng của road cross-section và độ xuyên Terrain/collider trên nhiều độ dốc.

**Không đổi một mình right vector thành Terrain normal** rồi giữ validator XZ như cũ mà tuyên bố đã hỗ trợ đường 3D. Với đường thẳng đứng, loop trong không gian 3D, hoặc bridge overpass, phép chiếu XZ có thể tự giao dù mesh không giao trong 3D. Cần phương pháp **3D triangle collision/adjacency** và phân loại cầu vượt riêng.

### 13.3. Chiều cao mép đường tại cua gấp

Ở một con dốc có cua gấp, việc ép **inner bevel rail về center** làm biến đổi không chỉ bề rộng mà cả bề mặt tiếp xúc bánh xe. Vì vậy sau khi rebuild phải:
- kiểm `MeshCollider` có mặt phẳng liền, không có chỗ võng tại pinched join;
- đo độ dốc dọc/ngang tối đa;
- chạy xe qua corner ở các vận tốc dự kiến;
- nếu có guardrails, đồng bộ vị trí/lifetime của chúng với road mesh.

## 14. Kết hợp lưới đường với world streaming theo chunk

Khi thế giới lớn, không nên gộp toàn bộ 100 km đường vào **một MeshFilter**. Tại vùng unload, bạn phải hủy/cất geometry, collider, material references và các đối tượng giao thông chỉ thuộc vùng đó.

```mermaid
flowchart LR
    S["Spline source + authored knots"]
    P["Stable sample table<br/>arc-distance + tangents"]
    C1["Chunk 0: s=0..100m"]
    C2["Chunk 1: s=100..200m"]
    C3["Chunk 2: s=200..300m"]
    R1["Mesh + Collider 0"]
    R2["Mesh + Collider 1"]
    R3["Mesh + Collider 2"]
    S --> P --> C1 --> R1
    P --> C2 --> R2
    P --> C3 --> R3
```

### 14.1. Seam giữa hai chunk

Nếu chunk A kết thúc ở vị trí `s=100m` còn chunk B bắt đầu từ một lần EvaluatePosition khác hoặc nội suy sample riêng, có thể xuất hiện:
- **khe hở** do hai điểm biên khác nhau;
- **phần chồng** do miter/normal tính chỉ với điểm thuộc từng chunk;
- **UV reset** tại `v=0` làm vệt texture đứt;
- **normal seam** khiến ánh sáng tạo đường sọc ở ranh giới;
- **collider seam** làm bánh xe giật khi đi qua.

**Quy tắc:** chia chunk theo **cùng một bảng sample toàn tuyến**. Hai chunk dùng **cùng tọa độ biên, cùng frame/rail, cùng cumulative distance và cùng policy join**; khi tính miter ở seam, cần **ghost samples** của chunk liền kề để biết dPrev/dNext đầy đủ.

### 14.2. Gợi ý kỹ thuật seam

| Dữ liệu | Trước split | Sau split |
| --- | --- | --- |
| Vị trí tâm | `P_i` duy nhất ở global path. | Cùng world position ở A cuối/B đầu. |
| Frame/normal | Tính từ P_{i−1},P_i,P_{i+1}. | Cache frame tại seam hoặc dùng ghost points. |
| L/R rails | Tính một lần với width/profile tương ứng. | Reuse đúng hai rail positions tại biên. |
| UV v | `accumulatedDistance/textureRepeatMeters`. | Không đặt lại về 0 tùy tiện nếu texture phải liên tục. |
| Triangles | Không tạo face nối qua chunk bị unload. | Mỗi chunk kết thúc/bắt đầu ở cross-section đã chia sẻ. |
| Collider | Cùng hình học biên và layer. | Không có khe do cả hai collider ở hai tọa độ khác nhau. |
| Lifetime | Owner chunk giữ Mesh/Collider. | Unload chunk Destroy Mesh/Collider của chính nó. |

**Điểm khác biệt quan trọng:** nếu bạn **gọi lại `RoadRibbonGeometry.TryBuild` độc lập** trên danh sách điểm bị cắt thô của mỗi chunk, thuật toán xem hai đầu mỗi chunk là endpoint, từ đó **miter ở seam khác**. Cần **tính road cross-sections toàn cục rồi chia list rings/quads thành chunks**, hoặc thêm ghost samples và chỉ xuất triangles thuộc miền core của chunk.

### 14.3. Unload, async và camera di chuyển nhanh

- Cho một **chunk owner ID** để tránh callback rebuild cũ gắn Mesh vào GameObject đã unload; cơ chế giống stale-request guard.
- Nếu dùng Addressables/Scenes để stream, **Release handle/UnloadSceneAsync** theo đúng ownership; Destroy mesh runtime khác với Release asset handle.
- Tránh unload chunk ngay dưới bánh xe: dùng **load radius, hysteresis và unload delay**, ưu tiên collider vùng đang có xe/camera.
- Đối với CPU-intensive rebuild, tính sample/mesh data ở Jobs/Burst nếu cần, nhưng **không gọi UnityEngine.Mesh API tùy ý từ worker thread**. Có thể dùng **MeshData** và apply trên main thread theo API hợp lệ.
- Không tạo collider hàng trăm lần mỗi giây; ưu tiên **bake offline** cho đường tĩnh và load baked mesh/collider theo tile.

## 15. Hiệu năng, memory và giới hạn trên thiết bị đích

### 15.1. Chi phí mesh đơn giản

Với `N=1.000` mặt cắt, không bevel:
- **2.000 vertices**;
- **1.998 triangles**;
- **5.994 indices**.

Ước tính dữ liệu GPU thuần nếu mỗi vertex chứa position(12 bytes), normal(12), UV0(8) = **32 bytes/vertex**, index 16-bit = **2 bytes/index**:

\[
M \approx 2000\times32 + 5994\times2
=75\,988\text{ bytes}\approx74.2\text{ KiB}.
\]

Đây là **ước tính cấu trúc đệm** chưa tính alignment, mesh API overhead, collider cooking, tangent, extra UV, memory fragmentation hoặc driver allocations. Trong C# ví dụ, `List<>/ToArray` và `mesh.RecalculateNormals()` còn tạo **CPU allocations/copy work**. Với 100 chunks, chi phí native mesh/collider, overhead GameObject và material state có thể quan trọng hơn mỗi chunk riêng lẻ.

### 15.2. Vì sao không rebuild mọi frame?

| Công đoạn | Tốn ở đâu | Cách giảm |
| --- | --- | --- |
| `EvaluatePosition` hàng nghìn lần | CPU spline evaluation. | Cache bảng sample, chỉ update khi knot đổi. |
| Miter/bevel/validator | CPU geometry O(N), giao cắt naïve O(N²). | AABB/spatial hash, chunk cục bộ, kiểm offline. |
| `List.ToArray` và new `Mesh` | Managed allocations, native memory. | Reuse buffers, MeshData, pooling đúng lifetime. |
| `RecalculateNormals/Bounds` | CPU processing/copy. | Tính normals/tangents có kiểm chứng, incremental updates. |
| `MeshCollider.sharedMesh` update | Physics mesh cooking. | Bake collider, update theo batch/điểm an toàn. |
| Material/meshes mỗi chunk | GPU draw calls. | Batch/LOD/merge có kiểm, tránh overdraw seam. |
| Road vs Terrain quá gần | GPU depth/z-fighting. | Terrain cut/offset, depth phù hợp. |

**Không tối ưu theo FPS trung bình**. Dùng Unity Profiler CPU Timeline tìm `SplineRoadMeshBuilder.RebuildRoad`, Memory Profiler đếm `Mesh`/collider còn sống, Frame Debugger/GPU profiler kiểm draw calls, vertex count và overdraw. Đo **p95/p99 frame time** của việc stream qua ranh giới nhiều chunks trên thiết bị thấp nhất còn hỗ trợ.

### 15.3. Đường dài và 16-bit index limits

`Mesh.indexFormat` mặc định `UInt16`; 16-bit index hỗ trợ khoảng **65.535 vertices/mesh**, còn `UInt32` lớn hơn nhưng GPU cũ có thể không hỗ trợ. Với streaming, thường **chia nhiều chunks** hợp lý hơn dồn mọi road vào một mesh 32-bit; cần kiểm target API/device thực. Bài đặt guard 60.000 vertices để tránh sát ngưỡng.

## 16. Ma trận kiểm thử chấp nhận

Các ca sau **độc lập**: mỗi case ghi spline, width, targetSpacing, miterLimit và trạng thái địa hình/graphics riêng. Không coi sự thất bại ở ca U-turn là lỗi của thuật toán khi bài **cố ý reject một hình học không phù hợp**.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **R01** | Đường thẳng 3 samples trên +Z, width 4. | 6 vertices, 4 triangles, normal +Y. |
| **R02** | Cua 45° với chord đủ dài. | Miter ổn, không rail crossing/winding flip. |
| **R03** | Cua 90° width 2, segments 10m. | Miter factor≈1,414, pass. |
| **R04** | Cua 120° với limit 2. | Biên miter; kiểm precision và geometry không giao. |
| **R05** | Cua 150° limit 2, chord dài. | Bevel được chọn hoặc reject nếu hình học tổng thể không an toàn. |
| **R06** | Cua 170°/180°. | Hard reject, không render mesh/collider lỗi. |
| **R07** | Đoạn U-turn radius 2m, width 6m. | Nhận diện offset h>radius; sửa centerline/width. |
| **R08** | Đường tâm tự giao kiểu X trên XZ. | Reject, chuyển sang junction/union. |
| **R09** | Hai đoạn rail giao dù centerline chưa giao. | Validator báo `Offset rails cross` hoặc kiểm polygon mạnh hơn. |
| **R10** | Hai điểm kề nhau trùng/chênh dưới epsilon. | Bỏ duplicate lúc sampling hoặc reject geometry nếu gọi trực tiếp. |
| **R11** | Spline open chỉ có một điểm. | Reject vì không có đoạn đường hợp lệ. |
| **R12** | Spline đóng vòng; code chỉ hỗ trợ open. | Reject rõ, không tạo seam sai. |
| **R13** | UV theo 20m, repeat mỗi 4m. | `v(end)≈5`, không phụ thuộc số lượng samples. |
| **R14** | Material asphalt cần normal map. | Normals/tangents đủ dùng, không rely RecalculateNormals tạo tangents. |
| **R15** | Đổi Spline container position/rotation. | World→local đúng, đường nằm đúng world path. |
| **R16** | Mesh root có non-uniform scale. | Guard reject; không âm thầm thay width. |
| **R17** | Width 0/âm hoặc UV scale 0. | Reject, không chia 0 hoặc tạo NaN. |
| **R18** | 1.000 samples, material single. | Vertex/index counts hợp lý, có profile CPU/RAM. |
| **R19** | >60.000 vertices trong một mesh. | Guard yêu cầu chunk split, tránh vượt 16-bit budget. |
| **R20** | Rebuild 20 lần sau sửa knot. | Old Mesh Destroy, không leak native Mesh. |
| **R21** | MeshCollider theo mesh mới. | Collision phù hợp renderer, xe không vấp cạnh/gap. |
| **R22** | Terrain gần trùng mặt đường. | Không z-fighting đáng kể; có offset/cut. |
| **R23** | Đường dốc nhưng chưa bank. | Width ngang đúng XZ theo giới hạn lab; ghi nhận yêu cầu frame 3D. |
| **R24** | Cầu vượt trên đường bên dưới (XZ giao, Y khác). | Bài lab reject bảo thủ; thiết kế 3D crossing riêng. |
| **R25** | Chunk A/B chia ở 100m. | Cùng rings/UV/seam normals, không hở mesh/collider. |
| **R26** | B unload khi xe ở sát seam. | Hysteresis giữ collider cần thiết, không có floor disappearing. |
| **R27** | Streaming callback cũ đến sau unload. | Không gắn Mesh vào chunk owner đã mất hiệu lực. |
| **R28** | Nhiều road chunks trên Android RAM thấp. | Frame p95/CPU rebuild/mesh memory trong budget đã đặt. |
| **R29** | Đường cong mật độ mẫu rất cao. | Không dùng “đẹp hơn” để thay kiểm offset self-intersection. |
| **R30** | Shader double-sided che mặt đảo. | Validator vẫn phát hiện lỗi winding/collider, không đánh PASS giả. |

### 16.1. Kế hoạch kiểm thử thực tế

1. Dựng **3 Spline test scenes**: thẳng/90°, S cong, U-turn gấp; ghi width, control points, tension/tangents.
2. Ở Edit Mode chạy NUnit, ở Play Mode chạy generator thực với SplineContainer và Material.
3. Dùng **Scene View Wireframe/Gizmos** để xem rails, chỗ bevel và triangles. Khi builder reject, lưu error và ảnh đường tâm; không ép xuất mesh.
4. Tạo MeshCollider, thử xe hoặc Rigidbody test đi qua vùng join với vật lý/Fixed Timestep như bản game thật.
5. Cắt đường thành chunks, kiểm seam và unload/reload bằng Camera di chuyển nhanh.
6. So Profiler CPU/GPU/memory của **build Player** trên thiết bị đích, không chỉ Editor.
7. Lưu report có `splineId, width, sampleSpacing, bevelCount, ringCount, triangleCount, validationResult, platform, frameTimeP95`.

## 17. Troubleshooting: tìm lỗi đúng tầng

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Mặt đường bị xoắn/lật ở cua gấp. | Rail offset vượt qua nhau, miter quá dài. | Kiểm miter ratio, normals signed Y, sửa curvature/width. |
| Tăng sampling vẫn còn tam giác chồng. | Bán kính centerline nhỏ hơn half width hoặc các đoạn xa tự giao. | Không tiếp tục tăng density; sửa spline hoặc polygon union. |
| Một tam giác biến mất nhìn từ trên. | Winding đảo/culling, face degeneracy. | Kiểm indices/normalY trước RecalculateNormals. |
| Phần cua có mũi nhọn dài. | Miter không giới hạn. | Miter cap/bevel; test 150° và đoạn chord. |
| Cua bị thu hẹp đột ngột. | Bevel demo ép rail trong về center. | Chấp nhận có chủ đích hoặc tăng bán kính/triangulate road polygon. |
| Lề đường cắt ngang làn. | Dùng nhiều offset vượt giới hạn curvature. | Guard theo max lateral offset, topology nhiều rail. |
| UV tạo tam giác méo ở chỗ bevel. | Hai rings cùng tâm, UV v thay nhỏ, texture stretching. | Re-map UV/road markings, custom join mesh. |
| Texture lặp khác nhau giữa đoạn thẳng/cong. | UV theo t thay vì arc distance. | Dùng cumulative chord distance/arc-length lookup. |
| Shader sáng tối ngược. | Normals/winding sai hoặc Material pipeline khác. | Validate triangle winding, normals và shader. |
| Bánh xe giật nhưng đường nhìn không lỗi. | MeshCollider cũ, seam/cooking, winding collider. | Gán sharedMesh mới theo batch, thử Raycast/physics. |
| Đường cao hơn/thấp hơn địa hình. | Quên Terrain world Y offset, dùng nhầm tile. | Kiểm SampleHeight và Terrain.transform.position.y. |
| Đường xuyên cầu vượt vì project xuống Terrain. | Chiếu tất cả points xuống ground. | Giữ authored Y cho bridges/tunnels. |
| Đường cong tăng dốc bị méo rail. | XZ-only right vector, thiếu 3D bank frame. | Thiết kế parallel-transport/terrain normals cho production. |
| Spawn nhiều chunks có khe. | Tính miter tại seam như endpoint không có ghost neighbors. | Tạo global ring table, chia chunks sau. |
| Rebuild làm đứng frame. | Nhiều EvaluatePosition + O(N²) crossing/collider cook. | Debounce, cache, spatial hash, Jobs/Burst, offline bake. |
| Memory tăng theo lần rebuild. | Không Destroy runtime Mesh/collider hoặc giữ old refs. | Kiểm owned Mesh lifetime và Memory Profiler. |
| Hình road sai sau thay Source Spline transform. | Trộn world EvaluatePosition với local Mesh vertices. | InverseTransformPoint theo road root, kiểm scale. |
| Đường chỉ lỗi trên một thiết bị cũ. | 32-bit indices/shader/mesh format không hỗ trợ. | Giữ chunk 16-bit và test graphics backend. |
| Đường tự đè ở ngã ba chữ Y/T. | Ribbon theo một tâm không có junction topology. | Tách junction polygon, Boolean union và triangulate. |
| Cảnh có cầu chéo nhưng bị reject. | Validator 2D cố tình không phân biệt độ cao. | Dùng 3D overpass tagging/vertical separation, validator riêng. |

## 18. Bài tập tự kiểm tra

Tất cả số liệu trong bài tập là **giả định đào tạo**, không phải kết quả test thực tế.

### Bài 1 — Đếm vertices/triangles

Một đường **mở** lấy 101 mặt cắt, mỗi mặt cắt hai vertices và không bevel. Có bao nhiêu vertices, triangles và indices?

### Bài 2 — Hướng rail

Trên XZ, tangent chuẩn hóa đi về `+Z=(0,0,1)`. Với `Right=Cross(Up,T)`, rail phải nằm theo trục nào?

### Bài 3 — Tính miter

Mặt đường width 6m, góc đổi hướng 90°. Hãy tính nửa width, hệ số miter và chiều dài miter theo công thức.

### Bài 4 — Cua gấp 150°

Cũng width 6m nhưng cua 150°. `miterLimitRatio=2`. Vì sao code chọn bevel? Bevel có chắc giữ width đúng 6m ở đỉnh cua không?

### Bài 5 — Bán kính cong

Một hairpin có bán kính centerline 2m, road width 6m. Rail trong có bán kính offset lý thuyết là bao nhiêu? Tăng từ 2 samples/m lên 20 samples/m có giải quyết được không?

### Bài 6 — Spline tham số t

Bài dùng `t=0,0.1,...,1` để EvaluatePosition. Điều này có bảo đảm mỗi đoạn dài bằng nhau theo world meters không? Nếu không, làm sao có spacing 1m gần chính xác?

### Bài 7 — Winding

Bạn dùng các vertices `Left_i,Right_i,Left_{i+1},Right_{i+1}`. Viết thứ tự hai tam giác để normals hướng +Y cho road đi về +Z.

### Bài 8 — MeshCollider

Sau khi cập nhật road mesh, renderer đã thấy mặt đường mới nhưng xe đi theo collider cũ. Cần đồng bộ thao tác gì và vì sao không nên rebuild mỗi frame?

### Bài 9 — World streaming seam

Chunk A và B cùng đi qua điểm s=100m, nhưng mỗi chunk tự xây tangent từ điểm cuối của mình. Có thể xảy ra vấn đề nào? Cách loại trừ?

### Bài 10 — Vượt giới hạn của bài lab

Một cầu vượt 3D cắt hình chiếu XZ của đường dưới, nhưng Y cao hơn 15m. Vì sao validator của bài reject? Cần làm gì để hỗ trợ thiết kế này mà không phá kiểm lỗi đường phẳng?

### Tự đối chiếu

1. **Bài 1:** 101×2 = **202 vertices**, 100×2 = **200 triangles**, 200×3 = **600 indices**.
2. **Bài 2:** `Cross((0,1,0),(0,0,1))=(1,0,0)`, rail phải là **+X**.
3. **Bài 3:** Half width **3m**; hệ số `1/cos45°≈1,414`; miter ≈**4,24m**.
4. **Bài 4:** Hệ số `1/cos75°≈3,864>2`, nên **bevel**. **Không** giữ width đúng 6m ở đỉnh; inner rail bị thu về center trong demo.
5. **Bài 5:** `ρ−h=2−3=−1m`, offset trong bị suy biến/gập; **không** thể sửa chỉ bằng tăng sample, cần tăng bán kính/giảm width hoặc polygon topology khác.
6. **Bài 6:** **Không**. `t` thường không phải khoảng cách theo cung; dựng **arc-length lookup table** rồi nội suy t theo s, hoặc dùng tính toán spline-distance có kiểm soát.
7. **Bài 7:** `(Left_i,Left_{i+1},Right_i)` và `(Right_i,Left_{i+1},Right_{i+1})` cho convention của bài.
8. **Bài 8:** Reset/gán `MeshCollider.sharedMesh` theo Mesh mới và kiểm physics cooking; thực hiện lúc có thay đổi/qua batch, không mỗi frame vì đắt CPU.
9. **Bài 9:** **Khe seam/normal/UV** và miter khác. Tạo **global sample/ring table** hoặc dùng ghost samples để 2 chunk chia sẻ cùng mặt cắt biên.
10. **Bài 10:** Validator chỉ xét **XZ**, nên không thấy 15m vertical separation. Dùng **3D overpass metadata + collision-aware intersection handling** và test 3D riêng; không tắt toàn bộ validation.

## 19. Checklist, tài liệu tham khảo và tổng kết

### 19.1. Checklist trước khi giao một đoạn đường cho game

- [ ] `SplineContainer` đã được kiểm version/package; dùng đúng open/closed và spline index.
- [ ] Có bảng phân biệt **Spline centerline, rails trái/phải, ribbon mesh, UV, MeshCollider**.
- [ ] Có chính sách **roadWidth, targetSpacing, miterLimit, maximum turn angle** theo target game.
- [ ] `EvaluatePosition` world space được chuyển đúng về road mesh local space; root scale ổn định.
- [ ] Tính tangent/chord trên XZ với epsilon hợp lý; bỏ samples trùng hoặc từ chối degeneracy.
- [ ] Mesh dùng **triangle winding** hướng lên; không dùng double-sided shader để che lỗi.
- [ ] Miter có giới hạn; bevel là biện pháp fallback với **cảnh báo width pinch**.
- [ ] Có **hard reject** cho hairpin gần 180°, centerline crossing và rail crossing phát hiện được.
- [ ] Không coi một validator 2D đơn giản đã giải quyết tất cả polygon containment/touch/overlap.
- [ ] Với road width lớn hơn bán kính cong, sửa spline/width hoặc dùng **polygon union + triangulation** chuyên dụng.
- [ ] UV v tăng theo chiều dài tích lũy, texture repeat ổn định; bevel mapping đã được xem ở Wireframe.
- [ ] Normals/tangents và shader material phù hợp render pipeline đang dùng.
- [ ] Terrain sampling đúng world height; bridges/tunnels không bị kéo xuống địa hình.
- [ ] Độ dốc/banking được xác định là tính năng riêng khi triển khai road 3D.
- [ ] MeshRenderer và MeshCollider cùng dùng geometry phù hợp; collider recook có scheduling.
- [ ] Rebuild/unload có owner, Destroy mesh cũ và không leak native resource.
- [ ] Nếu dùng chunks, hai đầu vùng chia sẻ **mặt cắt, frame, UV và collider seam**.
- [ ] Lấy mẫu và validator không chạy mỗi frame nếu không có sửa đổi thực; cache/bake khi có thể.
- [ ] Đã kiểm NUnit, Play Mode, Scene Wireframe, MeshCollider và Player trên thiết bị đích.
- [ ] Có report **bevelCount, error reason, triangle count, CPU cost, memory, test scene và platform**.
- [ ] Không báo PASS chỉ vì render nhìn được; phải kiểm tam giác đảo/giao nhau và xe chạy qua.

### 19.2. Tài liệu Unity chính thức

- [Unity Splines 2.8 — SplineContainer API](https://docs.unity.cn/Packages/com.unity.splines%402.8/api/UnityEngine.Splines.SplineContainer.html): `CalculateLength`, `EvaluatePosition`, `EvaluateTangent`, `EvaluateUpVector` và local/world-space semantics.
- [Unity Splines 2.8 — Spline Extrude component](https://docs.unity.cn/Packages/com.unity.splines%402.8/manual/extrude-component.html): Shape Extrude **Road**, Segments Per Unit, mesh generation và collider.
- [Unity Splines 2.7 — SplineMesh API](https://docs.unity.cn/Packages/com.unity.splines%402.7/api/UnityEngine.Splines.SplineMesh.html): spline mesh extrusion theo code.
- [Unity Splines 2.7 — Spline class](https://docs.unity.cn/Packages/com.unity.splines%402.7/api/UnityEngine.Splines.Spline.html): `Closed` và knot structure.
- [Unity 6 — Mesh.indexFormat](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/mesh/indexformat): 16/32-bit vertex index capacity và hạn chế GPU cũ.
- [Unity 6 — Mesh.RecalculateNormals](https://docs.unity.cn/6000.7/Documentation/ScriptReference/Mesh.RecalculateNormals.html): recompute normals, không tự tạo tangents.
- [Unity 6 — MeshCollider.sharedMesh](https://docs.unity.cn/6000.1/Documentation/ScriptReference/MeshCollider-sharedMesh.html): collider update/cooking khi mesh thay.
- [Unity — Terrain.SampleHeight](https://docs.unity3d.com/ScriptReference/Terrain.SampleHeight.html): sampled Terrain height.
- [Unity — Mesh API](https://docs.unity3d.com/ScriptReference/Mesh.html): vertices, triangles, UV, bounds.
- [Unity — Profiler overview](https://docs.unity3d.com/Manual/Profiler.html): CPU/GPU/Memory theo Player build.
- [Unity — MeshData workflow](https://docs.unity3d.com/ScriptReference/Mesh.MeshData.html): job-friendly mesh data cho generator quy mô lớn.

**Ghi nhớ:** Một road mesh theo spline là **dải nối các mặt cắt trái/phải**. Ở cua gấp, **miter** phát triển theo `1/cos(θ/2)` và offset rail phía trong có thể suy biến khi **bán kính < half width**. Giới hạn miter, dùng bevel đúng chỗ và **kiểm winding/giao cắt** giúp giảm lỗi; khi footprint thật sự tự đè, phải **đổi đường tâm/width hoặc tạo polygon union/triangulation**.

Trong **GAME_UNITY**, chu trình đáng tin là **thiết kế spline và bề rộng → lấy mẫu có kiểm soát → tính mặt cắt/rail → xử lý join miter/bevel → validate topology → tạo Mesh/UV/Collider → kiểm Scene Wireframe + lái xe qua cua → bake/stream chunks có seam ổn định → đo CPU/GPU/memory trên thiết bị đích**. Một đoạn đường cong không được coi là hoàn chỉnh chỉ vì shader hiển thị kín màu: **tam giác đúng hướng, không giao nhau ngoài ý định, collision liên tục và không tạo spike khi rebuild** mới là tiêu chí nghiệm thu.




