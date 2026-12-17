# Xử lý parallax, lớp nền và chuyển động camera

> **Chương:** Phát triển 2D  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Trong một game 2D màn hình ngang, nhân vật chạy qua khu rừng. Các thân cây gần máy ảnh trượt nhanh, đồi phía xa trượt chậm, còn bầu trời hầu như đứng yên trên màn hình. Cảm giác có chiều sâu này là **parallax**. Nếu tất cả Sprite đều di chuyển theo cùng vận tốc, khung cảnh sẽ giống một tấm ảnh phẳng. Nhưng nếu layer chỉ được kéo theo camera mà không xử lý lặp texture, khi người chơi đi xa sẽ lộ mép hoặc xuất hiện một đường nối dài giữa các mảnh nền.

Bài học xây dựng scene 2D có ba lớp parallax, **Camera orthographic theo Player**, **lớp nền có thứ tự vẽ rõ ràng** và **ba Sprite lặp ngang**. Phần thực hành dùng C# và MonoBehaviour, có quy tắc về `LateUpdate`, `Rigidbody2D`, kích thước màn hình, giới hạn camera, pixel art và Cinemachine. Mục tiêu là tạo cảm giác chiều sâu **mà không làm sai vị trí gameplay hoặc gây giật hình**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Sorting Layer**, **Order in Layer**, tọa độ Z và vị trí world khi tổ chức các lớp ảnh trong Unity 2D.
2. Giải thích parallax bằng chênh lệch giữa **chuyển động camera** và **chuyển động nền trên màn hình**, thay vì đoán hệ số tùy ý.
3. Điều chỉnh hệ số parallax cho bầu trời, đồi và cây gần; bảo toàn tính độc lập của các nền với Player và camera shake.
4. Tính bề rộng camera orthographic và kích thước Sprite theo **Pixels Per Unit (PPU)**.
5. Tạo camera follow mượt, giữ Z ổn định, tính giới hạn camera theo kích thước khung nhìn và xử lý teleport.
6. Lặp một dải nền ngang bằng **ba tile** có UV/hình vẽ nối liền, không Instantiate/Destroy liên tục.
7. Đồng bộ chuyển động `Rigidbody2D` trong `FixedUpdate` với camera theo dõi trong `LateUpdate`.
8. Nhận biết khi nào cần **Pixel Perfect Camera**, SpriteRenderer Tiled, Tilemap hoặc Cinemachine thay vì script parallax thủ công.
9. Kiểm thử camera ở mép level, thay đổi tỷ lệ màn hình, đổi scene và theo dõi chi phí render trên thiết bị đích.

## 2. Parallax là chuyển động tương đối, không phải chỉ đổi vị trí nền

### 2.1. Công thức cơ bản

Gọi:

- \(C_0\): tọa độ X ban đầu của camera;
- \(C\): tọa độ X camera hiện tại;
- \(L_0\): tọa độ X gốc của layer nền;
- \(f\): **tỷ lệ chuyển động nền theo camera** (`cameraFollowRatio`), lấy trong khoảng 0–1.

Ta đặt:

\[
L = L_0 + f(C - C_0)
\]

Vị trí nền **tương đối với camera** thay đổi một lượng:

\[
\Delta(L-C) = -(1-f)\,\Delta C
\]

Vì vậy, nếu camera đi sang phải 10 world units:

| Layer | Tỷ lệ `f` | Layer đi sang phải trong world | Hình trượt sang trái trên màn hình |
| --- | ---: | ---: | ---: |
| Đất/tile gameplay cố định | 0 | 0 | 10 units |
| Cây gần | 0,25 | 2,5 units | 7,5 units |
| Đồi giữa | 0,65 | 6,5 units | 3,5 units |
| Núi/sky rất xa | 0,90 | 9 units | 1 unit |
| Nền cố định vào khung nhìn | 1 | 10 units | 0 units |

**Quy ước của bài:** `f` càng **gần 1**, nền càng **ít trượt trên màn hình**, phù hợp layer xa. Một số tutorial đặt tên biến `parallaxFactor` cho phần \(1-f\) và diễn giải ngược. Hai quy ước đều có thể đúng; phải nhìn **công thức**, không chỉ tên biến.

Đừng nhân thêm `Time.deltaTime` vào công thức vị trí ở trên: \(C-C_0\) đã là **độ dời**, không phải vận tốc. Nhân thêm deltaTime sẽ làm hiệu ứng quá nhỏ và phụ thuộc FPS.

### 2.2. Vì sao dùng độ dời tuyệt đối?

Cách dễ sai:

```csharp
// Không nên dùng kiểu tích lũy này khi có thể tính trực tiếp.
transform.position += Vector3.right *
    cameraDeltaX * followRatio;
```

Nếu có hai script cùng cập nhật layer, hoặc layer được reset/teleport, các phép cộng có thể tạo trạng thái khó theo dõi. Công thức tuyệt đối từ \(C_0,L_0\) giúp kết quả tại cùng vị trí camera **không phụ thuộc số frame đã chạy**.

Thử ở mức khái niệm:

```csharp
float deltaX = cameraTransform.position.x - cameraStartX;
float layerX = layerStartX + deltaX * followRatio;
```

Bài thực hành dùng đúng công thức này cho từng dải nền, sau đó xử lý các tile lặp phía trong dải.

### 2.3. Parallax không làm thay đổi gameplay world

Trong game platformer, **Ground Collider2D**, Enemy, Player và các điểm tương tác vẫn thuộc không gian gameplay thực. Background parallax là lớp **trình bày**:

- Không đặt Collider2D của nền trang trí làm mặt đất nếu nền còn trượt theo camera.
- Không để AI dùng vị trí núi parallax làm waypoint world.
- Không parent Player vào background hoặc parent background vào camera mà lại cộng thêm cùng công thức parallax.
- Đừng điều khiển camera theo nền; camera theo Player/đối tượng gameplay rồi nền mới nhận vị trí camera.

## 3. Phân biệt lớp vẽ và độ sâu chuyển động

### 3.1. Sorting Layer và Order in Layer

`SpriteRenderer` có **Sorting Layer** và **Order in Layer**. Chúng quyết định thứ tự vẽ tương đối trong workflow Sprite 2D. Một thứ tự gợi ý:

| Sorting Layer | Order in Layer | Đối tượng |
| --- | ---: | --- |
| Background | -100 | Sky |
| Background | -60 | FarMountains |
| Background | -20 | MidHills |
| Background | 0 | NearTrees |
| Gameplay | 0 | Tilemap Ground |
| Gameplay | 10 | Player, Enemy |
| Foreground | 20 | Tán cây che nhẹ tiền cảnh |
| UI | Theo Canvas | HUD/menu |

Tạo các Sorting Layer trong **Project Settings → Tags and Layers** (hoặc giao diện tương đương), rồi gán cho SpriteRenderer/TilemapRenderer. Tên và order nên thống nhất giữa scene và prefab.

**Sorting Layer không phải hệ số parallax.** Hai Sprite cùng Sorting Layer vẫn có thể di chuyển với tỷ lệ khác nhau. Ngược lại, hai layer có tỷ lệ bằng nhau vẫn có thể được vẽ phía trước/sau tùy sorting.

### 3.2. Z có tác dụng khác

Với camera **Orthographic**, hình không tự nhỏ đi chỉ vì Sprite ở Z xa hơn như phối cảnh. Z vẫn liên quan tới clipping, khoảng cách camera, culling và một số trường hợp sắp xếp/rendering.

Trong bài:

- Main Camera ở **Z = -10**, nhìn theo trục +Z;
- các Sprite nền và gameplay gần **Z = 0**;
- thứ tự lớp dựa trên Sorting Layer/Order;
- parallax di chuyển **X**, tùy chọn **Y**, **không tự sửa Z**.

Đừng dùng Z để “sửa” mọi thứ tự vẽ khi SpriteRenderer đã có sorting cấu hình rõ. Với game isometric/top-down có sắp xếp theo Y, có thể dùng Transparency Sort Axis, Sorting Group hoặc quy tắc sorting chuyên biệt — đó là bài toán khác với parallax màn hình ngang.

### 3.3. Bố cục scene đề xuất

```text
ParallaxDemo
├── Level
│   ├── GroundTilemap (TilemapRenderer + TilemapCollider2D)
│   └── Boundaries / Platforms
├── Player (SpriteRenderer + Rigidbody2D + Collider2D + DemoMover2D)
├── BackgroundRoot
│   ├── FarMountains (ParallaxBand2D)
│   │   ├── TileLeft  (SpriteRenderer)
│   │   ├── TileCenter(SpriteRenderer)
│   │   └── TileRight (SpriteRenderer)
│   ├── MidHills (ParallaxBand2D)
│   │   └── 3 Sprite tương tự
│   └── NearTrees (ParallaxBand2D)
│       └── 3 Sprite tương tự
└── Main Camera (Camera Orthographic + CameraFollow2D)
```

**Không parent BackgroundRoot vào Main Camera.** Các band nhận vị trí camera qua reference và tự tính tỷ lệ di chuyển. Nếu muốn trời luôn cố định theo khung hình, đặt tỷ lệ rất gần 1 hoặc dùng một layer UI/Quad cố định có chủ đích.

## 4. Chuẩn bị ảnh nền và tính kích thước world

### 4.1. Pixels Per Unit và camera orthographic

Với Sprite chưa bị scale:

\[
\text{Chiều rộng world} =
\frac{\text{chiều rộng pixel của Sprite}}{\text{Pixels Per Unit}}
\]

Ví dụ file ảnh **1024 × 512 pixel**, import **PPU = 50**, tạo Sprite rộng:

\[
1024/50 = 20{,}48\ \text{world units}
\]

Camera orthographic có **Orthographic Size = 5**, nên nửa chiều cao world = 5, toàn bộ chiều cao = 10. Với tỷ lệ khung hình **16:9**:

\[
W_{\text{camera}} =
2 \times 5 \times \frac{16}{9}
\approx 17{,}78\ \text{world units}
\]

Trong trường hợp này, một tile rộng **20,48** đủ lớn so với bề rộng viewport **17,78** để cách lặp ba tile ở mục 7 luôn có vùng phủ ngang. Nếu tăng Orthographic Size hoặc chuyển sang màn hình rất rộng, phải kiểm tra lại điều kiện này.

### 4.2. Seamless quan trọng hơn số lượng tile

Để ảnh lặp không lộ đường nối:

1. **Mép phải và mép trái phải nối được về màu/hình dạng.** Việc đặt hai Sprite sát nhau không tự biến một bức ảnh không seamless thành seamless.
2. Tạo các Sprite có cùng bề rộng world, cùng PPU, cùng scale X, không bị offset/pivot khác nhau.
3. Với pixel art, cân nhắc **Filter Mode = Point**, compression phù hợp, PPU nhất quán và Pixel Perfect Camera.
4. Với ảnh vẽ mềm, thử **Bilinear** và kiểm tra đường nối ở nhiều độ phân giải.
5. Cẩn thận khi dùng Sprite Atlas, Sprite Mesh Type Tight/Full Rect và texture padding; hình học/UV bị crop có thể làm mép tile không còn đúng chiều rộng dự tính.

Trong scene mẫu, dùng **một ảnh seamless riêng cho mỗi band**: `T_FarMountains`, `T_MidHills`, `T_NearTrees`. Mỗi band lặp **ba instance cùng một Sprite**, không tạo thêm texture khác cho từng tile.

### 4.3. Khi nào dùng SpriteRenderer Draw Mode = Tiled?

Nếu mục tiêu là phủ dài một mặt phẳng với pattern lặp, `SpriteRenderer` có **Draw Mode = Tiled** trong những cấu hình Sprite thích hợp. Nhưng **mở rộng một Sprite Tiled không tự tạo parallax theo camera**. Nó cũng không thay thế giải pháp tái bố trí tile nếu bạn muốn một cửa sổ lặp nhỏ theo nhân vật trong level rất dài.

Với một background cố định hữu hạn, SpriteRenderer Tiled hoặc Tilemap có thể đơn giản hơn quản lý ba Sprite. Bài này chọn **ba tile tái sử dụng** để luyện quan hệ camera–layer và kiểm soát vùng phủ.

## 5. Camera 2D: theo mục tiêu, làm mượt và giới hạn biên

### 5.1. Nên cập nhật camera sau Player

Với một Player dùng `Rigidbody2D`:

- **`Update`** đọc input;
- **`FixedUpdate`** điều khiển Rigidbody2D bằng API vật lý;
- **`LateUpdate`** cho camera theo dõi Player sau các bước cập nhật gameplay đã hoàn tất trong frame.

Bật **Rigidbody2D → Interpolate** khi thấy camera rung theo bước FixedUpdate. Interpolation giúp vị trí render của Rigidbody2D mượt hơn giữa các bước vật lý. Không vừa gọi `Rigidbody2D.MovePosition` trong FixedUpdate vừa sửa trực tiếp `transform.position` của Player trong Update.

Với Sprite animation, nếu camera bám trực tiếp một bone hoặc child Visual nhấp nhô theo clip, camera có thể rung theo đầu nhân vật. Hãy theo **Player root** hoặc **CameraTarget** ổn định.

### 5.2. Camera follow bằng tốc độ phản hồi mũ

Dùng:

\[
t = 1 - e^{-k\Delta t}
\]

và `Vector3.Lerp(current, desired, t)`. Tham số \(k\) lớn khiến camera bám nhanh hơn. Công thức có phụ thuộc thời gian nên ít nhạy với FPS hơn một hệ số Lerp cố định mỗi frame.

Nếu muốn camera phản hồi tức thì, có thể snap; nếu muốn kiểu platformer có vùng chết (dead zone), look-ahead hoặc camera chuyển vùng, dùng cơ chế mục tiêu phức tạp hơn/Cinemachine. Đừng tăng smoothing vô hạn rồi bỏ qua cảm giác điều khiển của người chơi.

### 5.3. Giới hạn camera không phải Clamp tọa độ Player

Nếu vùng gameplay có biên X từ -40 đến 40, **camera center** không được tới -40 hoặc 40 khi viewport còn rộng: ở sát mép sẽ thấy khoảng trống ngoài level.

Với camera orthographic:

\[
\text{halfHeight} = \text{orthographicSize}
\]

\[
\text{halfWidth} = \text{halfHeight} \times \text{aspect}
\]

Camera center X được giới hạn trong:

\[
[\text{worldMinX}+\text{halfWidth},\ 
 \text{worldMaxX}-\text{halfWidth}]
\]

Y tương tự với halfHeight. Nếu cả level **hẹp hơn viewport**, không có vị trí camera nào lấp đầy khung bằng level: hãy cố định center ở giữa, mở rộng background hoặc thiết kế letterbox/biên riêng.

## 6. Script 1 — CameraFollow2D.cs

Tạo file **`Assets/Scripts/CameraFollow2D.cs`**, gắn lên **Main Camera**:

```csharp
using UnityEngine;

[RequireComponent(typeof(Camera))]
[DefaultExecutionOrder(100)]
public sealed class CameraFollow2D : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private Vector2 offset =
        new Vector2(0f, 1f);

    [Header("Motion")]
    [SerializeField, Min(0f)]
    private float followSharpness = 10f;

    [Header("World bounds (optional)")]
    [SerializeField] private bool limitToWorld = true;
    [SerializeField] private Vector2 worldMin =
        new Vector2(-40f, -6f);
    [SerializeField] private Vector2 worldMax =
        new Vector2(40f, 12f);

    private Camera viewCamera;

    private void Awake()
    {
        viewCamera = GetComponent<Camera>();
    }

    private void Start()
    {
        SnapToTarget();
    }

    private void LateUpdate()
    {
        if (target == null)
            return;

        Vector3 destination = GetDesiredPosition();

        float blend = followSharpness <= 0f
            ? 1f
            : 1f - Mathf.Exp(
                -followSharpness * Time.deltaTime
            );

        Vector3 next = Vector3.Lerp(
            transform.position,
            destination,
            blend
        );

        transform.position = ClampCamera(next);
    }

    public void SnapToTarget()
    {
        if (target == null)
            return;

        transform.position = GetDesiredPosition();
    }

    private Vector3 GetDesiredPosition()
    {
        Vector3 current = transform.position;

        Vector3 wanted = new Vector3(
            target.position.x + offset.x,
            target.position.y + offset.y,
            current.z
        );

        return ClampCamera(wanted);
    }

    private Vector3 ClampCamera(Vector3 position)
    {
        if (!limitToWorld || !viewCamera.orthographic)
            return position;

        float halfHeight = viewCamera.orthographicSize;
        float halfWidth = halfHeight * viewCamera.aspect;

        position.x = ClampAxis(
            position.x,
            worldMin.x, worldMax.x,
            halfWidth
        );

        position.y = ClampAxis(
            position.y,
            worldMin.y, worldMax.y,
            halfHeight
        );

        return position;
    }

    private static float ClampAxis(
        float wanted,
        float minimum,
        float maximum,
        float halfExtent)
    {
        if (maximum < minimum)
            return wanted; // Bounds chưa hợp lệ.

        if (maximum - minimum <= 2f * halfExtent)
            return (minimum + maximum) * 0.5f;

        return Mathf.Clamp(
            wanted,
            minimum + halfExtent,
            maximum - halfExtent
        );
    }
}
```

**Cấu hình:** Main Camera đặt **Projection = Orthographic**, Size khoảng `5`, Z = `-10`, gán **Target** là Player hoặc CameraTarget. Với scene thử, `worldMin = (-40,-6)`, `worldMax = (40,12)`; chỉ bật `limitToWorld` khi level thật đã có biên tương ứng.

**`[DefaultExecutionOrder(100)]`** giúp script CameraFollow chạy `LateUpdate` trước script parallax bên dưới có order 200. Đây là lựa chọn cho demo **dùng camera tự viết**, không phải lời bảo đảm về thứ tự mọi package/camera controller. Nếu dùng Cinemachine, hãy chọn **một** hệ thống sở hữu Main Camera và kiểm tra thứ tự cập nhật thực tế.

**`SnapToTarget()`** dành cho lúc spawn, teleport hoặc đổi scene không muốn camera bay qua một quãng dài. Sau khi Player bị teleport, gọi phương thức này theo owner camera thay vì sửa cả camera và các layer nền thủ công.

## 7. Script 2 — ParallaxBand2D.cs với ba tile lặp ngang

### 7.1. Ý tưởng tái bố trí ba mảnh

Một band dùng ba Sprite giống nhau, tâm tile ở các vị trí X tương đối:

```text
               Camera nhìn thấy vùng ở giữa
                        ↓
    Tile Left       Tile Center       Tile Right
  [-------------][-------------][-------------]
        -W               0               +W
```

Khi camera tiến đủ xa, ta **dịch vị trí ba tile trên một lưới có bước W**, để chúng luôn bao quanh khung nhìn. Không Instantiate/Destroy mới trong lúc Play. Nếu tile có độ rộng ít nhất bằng viewport width, ba tile là đủ cho trường hợp camera 2D không xoay và lặp theo X.

Cần hai điều kiện:

1. **Mỗi tile có cùng Sprite seamless và cùng chiều rộng world.**
2. **`tileWidth >= 2 × camera.orthographicSize × camera.aspect`** tại mọi độ phân giải/tỷ lệ camera sẽ hỗ trợ.

Nếu viewport có thể rộng hơn tile, tăng số tile hoặc dùng cách render tiled tương ứng. Đừng chỉ tăng `tileWidth` trong Inspector khi Sprite thực tế không rộng bằng giá trị đó: nó sẽ tạo khoảng hở.

### 7.2. Script hoàn chỉnh

Tạo file **`Assets/Scripts/ParallaxBand2D.cs`**, gắn lên mỗi GameObject band:

```csharp
using UnityEngine;

[DefaultExecutionOrder(200)]
public sealed class ParallaxBand2D : MonoBehaviour
{
    [Header("Camera and tracking")]
    [SerializeField] private Camera gameplayCamera;

    // Để rỗng => theo transform của Gameplay Camera.
    // Có thể dùng một CameraAnchor không chứa shake.
    [SerializeField] private Transform trackingAnchor;

    [Header("Parallax: 0=world fixed, 1=screen fixed")]
    [SerializeField, Range(0f, 1f)]
    private float cameraFollowRatioX = 0.7f;

    [SerializeField] private bool followVertical;

    [SerializeField, Range(0f, 1f)]
    private float cameraFollowRatioY = 0.9f;

    [Header("Seamless horizontal tiles")]
    [SerializeField, Min(0.01f)]
    private float tileWidth = 20.48f;

    // Bắt buộc đúng thứ tự: trái, giữa, phải.
    [SerializeField] private Transform[] tiles =
        new Transform[3];

    private Transform referenceTransform;
    private Vector3 cameraOrigin;
    private Vector3 bandOrigin;
    private int lastCenterIndex = int.MinValue;

    private void Start()
    {
        if (gameplayCamera == null ||
            !gameplayCamera.orthographic ||
            tiles == null || tiles.Length != 3)
        {
            Debug.LogError(
                "ParallaxBand2D cần Camera Orthographic "
                + "và đúng 3 tiles.", this
            );
            enabled = false;
            return;
        }

        for (int i = 0; i < tiles.Length; i++)
        {
            if (tiles[i] == null ||
                tiles[i].parent != transform)
            {
                Debug.LogError(
                    "Tile phải là child trực tiếp của band.",
                    this
                );
                enabled = false;
                return;
            }
        }

        referenceTransform = trackingAnchor != null
            ? trackingAnchor
            : gameplayCamera.transform;

        cameraOrigin = referenceTransform.position;
        bandOrigin = transform.position;

        // Script giả định root band không bị scale/rotate.
        if (transform.lossyScale != Vector3.one ||
            transform.rotation != Quaternion.identity)
        {
            Debug.LogWarning(
                "Để band root scale (1,1,1), "
                + "rotation (0,0,0).", this
            );
        }

        float viewportWidth =
            2f * gameplayCamera.orthographicSize *
            gameplayCamera.aspect;

        if (tileWidth < viewportWidth)
        {
            Debug.LogWarning(
                "Ba tile có thể không phủ kín viewport: "
                + "tăng số tile/độ rộng Sprite.", this
            );
        }

        RefreshBand();
    }

    private void LateUpdate()
    {
        if (referenceTransform == null)
            return;

        RefreshBand();
    }

    private void RefreshBand()
    {
        // Parallax tính từ vị trí gốc, không cộng dồn frame.
        Vector3 delta =
            referenceTransform.position - cameraOrigin;

        Vector3 next = bandOrigin;
        next.x += delta.x * cameraFollowRatioX;

        if (followVertical)
        {
            next.y += delta.y * cameraFollowRatioY;
        }

        transform.position = next;

        // Chọn tile giữa ở gần tâm camera hiện tại nhất.
        int centerIndex = Mathf.RoundToInt(
            (gameplayCamera.transform.position.x -
             transform.position.x) / tileWidth
        );

        if (centerIndex == lastCenterIndex)
            return;

        for (int i = 0; i < tiles.Length; i++)
        {
            Vector3 local = tiles[i].localPosition;

            local.x = (
                centerIndex + i - 1
            ) * tileWidth;

            // Giữ nguyên local Y và Z do artist thiết lập.
            tiles[i].localPosition = local;
        }

        lastCenterIndex = centerIndex;
    }
}
```

### 7.3. Cấu hình ba lớp

Tạo ba GameObject band làm child của BackgroundRoot. Mỗi band có **3 child SpriteRenderer** sử dụng cùng ảnh seamless tương ứng; gán mảng Tiles theo thứ tự **Left, Center, Right**. Root của mỗi band giữ **Scale = (1,1,1)**, Rotation = `(0,0,0)`. Child Sprite cũng dùng scale thống nhất và cùng Y/Z.

| Band | Sorting | `cameraFollowRatioX` | `followVertical` |
| --- | --- | ---: | --- |
| `FarMountains` | Background / -100 | **0.90** | Có thể bật 0.95 để bầu trời theo Y |
| `MidHills` | Background / -60 | **0.65** | Tùy level |
| `NearTrees` | Background / -20 | **0.25** | Thường tắt nếu chân cây phải giữ vị trí Y |

Với ảnh 1024 px rộng, PPU 50, **`tileWidth = 20.48`**. Cả ba band gán Gameplay Camera là Main Camera. Nếu mỗi band dùng ảnh khác PPU/scale, **đo lại chiều rộng world** và nhập đúng giá trị riêng.

**Vì sao không cần `Time.deltaTime` trong ParallaxBand2D?** Script lấy **camera delta từ gốc**, nên mức trượt phụ thuộc độ dời world chứ không phụ thuộc tốc độ gọi Update. Nếu camera nhảy 5 units vì teleport, dải nền lập tức đi đến vị trí parallax mới.

**Giới hạn có chủ đích:** script lặp **theo X**, không lặp theo Y; yêu cầu **ba Sprite giống nhau** để đổi vị trí tile mà không đổi hình ảnh. Nó không phải hệ tile stream cho level vô hạn có các đoạn núi khác nhau. Nếu muốn nền dài với nhiều đoạn không giống nhau, cần danh sách tile/biome và thuật toán chọn nội dung tương ứng.

### 7.4. Kiểm tra đường nối

Nếu nhìn thấy khe mảnh giữa hai tile:

- Kiểm tra `tileWidth` khớp đúng bề rộng Sprite theo PPU và scale, không phải số pixel của file được viết thẳng vào Inspector.
- Kiểm tra texture seamless, pivot/crop/UV, padding của atlas, Filter Mode và compression.
- Đặt cả ba tile cùng Y/Z, không để scale khác nhau hoặc một SpriteRenderer chọn sorting/material khác.
- Với Pixel Perfect Camera, kiểm tra sprite có subpixel sampling, không dịch tile theo giá trị pixel lẻ khi art yêu cầu lưới pixel.
- Nếu Camera chạy qua ranh giới mà một Tile “nhảy” rõ, kiểm tra ba child có **đúng một mẫu lặp giống nhau**, không phải ba ảnh khác nội dung.

## 8. Script 3 — Player bay thử bằng Rigidbody2D và Input System

Để tự di chuyển camera trong scene demo, tạo một nhân vật thử nghiệm đi bốn hướng. Script này **chỉ dành cho môi trường kiểm chứng parallax**: game platformer thật cần gravity, grounded, jump và motor riêng.

Cài **Input System** (`com.unity.inputsystem`) và chọn **Active Input Handling** tương thích trong Player Settings. Ví dụ đọc bàn phím trực tiếp để tránh phải tạo asset Input Actions cho bài tập camera.

Tạo file `Assets/Scripts/DemoMover2D.cs`:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(Rigidbody2D))]
public sealed class DemoMover2D : MonoBehaviour
{
    [SerializeField, Min(0f)]
    private float moveSpeed = 5f;

    private Rigidbody2D body;
    private Vector2 moveInput;

    private void Awake()
    {
        body = GetComponent<Rigidbody2D>();
    }

    private void Update()
    {
        Keyboard keyboard = Keyboard.current;

        if (keyboard == null)
        {
            moveInput = Vector2.zero;
            return;
        }

        float x =
            (keyboard.dKey.isPressed ||
             keyboard.rightArrowKey.isPressed ? 1f : 0f) -
            (keyboard.aKey.isPressed ||
             keyboard.leftArrowKey.isPressed ? 1f : 0f);

        float y =
            (keyboard.wKey.isPressed ||
             keyboard.upArrowKey.isPressed ? 1f : 0f) -
            (keyboard.sKey.isPressed ||
             keyboard.downArrowKey.isPressed ? 1f : 0f);

        moveInput = Vector2.ClampMagnitude(
            new Vector2(x, y), 1f
        );
    }

    private void FixedUpdate()
    {
        body.MovePosition(
            body.position +
            moveInput * moveSpeed * Time.fixedDeltaTime
        );
    }

    private void OnDisable()
    {
        moveInput = Vector2.zero;
    }
}
```

Gắn `Rigidbody2D` lên Player, đặt **Body Type = Dynamic**, **Gravity Scale = 0**, **Freeze Rotation Z**, **Interpolation = Interpolate**. Gắn `Collider2D` nếu level có vật cản. Demo không tự đổi gravity nếu prefab Player có gameplay khác; hãy dùng một Player thử riêng.

Trong Game view, nhấn **W/A/S/D** hoặc phím mũi tên:

- Player đi theo world; camera bám sau;
- các lớp nền trượt theo tỷ lệ khác nhau;
- khi nhả phím, camera tiếp tục bám ngắn theo smoothing;
- khi ra gần giới hạn world, camera dừng trong phạm vi cấu hình.

Nếu muốn giữ mô hình input action map chung của game, thay phần đọc `Keyboard.current` bằng `InputAction.ReadValue<Vector2>()` trong Update; phần `FixedUpdate` và camera không cần thay về bản chất.

## 9. Lắp scene và thử theo thứ tự

### 9.1. Các bước

1. Tạo **2D/URP 2D** project hoặc scene 2D trong dự án hiện có. Chọn Sprite material/shader tương thích render pipeline đang active.
2. Đặt Main Camera Orthographic Size = **5**, Z = **-10**, tạo CameraFollow2D và gán Player làm Target.
3. Tạo Player Sprite tại `(0,0,0)`, Rigidbody2D + Collider2D + DemoMover2D. Gán Sorting Layer Gameplay.
4. Tạo Ground Tilemap hoặc nền Gameplay cố định; không gắn ParallaxBand2D lên nền Collider2D.
5. Chuẩn bị **ba ảnh seamless** cùng chiều rộng dự kiến `20.48 units`, gán PPU = `50` cho ảnh 1024 px.
6. Tạo BackgroundRoot và ba band Far/Mid/Near; ở mỗi band tạo ba child SpriteRenderer với cùng Sprite. Gán đúng thứ tự Tiles vào ParallaxBand2D.
7. Đặt Sorting Layer/Order theo bảng mục 3.1, thiết lập `cameraFollowRatioX` theo mục 7.3, gán Gameplay Camera.
8. Trong CameraFollow2D, thử `followSharpness = 10`, `limitToWorld = true` và world bounds theo level.
9. Chạy Play, dịch Player theo X khoảng 10 units; quan sát và so sánh lượng trượt của ba lớp.
10. Thử cùng một đoạn nhưng thay các tỷ lệ về **0**, rồi **1**; so sánh trực tiếp với công thức ở mục 2.
11. Dịch Player đến gần biên và theo Y để kiểm tra camera clamp, vị trí nền và vùng phủ dọc.
12. Lưu scene/prefab khi đã xác nhận thứ tự lớp, seamless và input đúng.

**Thứ tự kiểm thử giúp tìm lỗi nhanh:** trước hết xem **một band** với một camera, sau đó thêm hai band; cuối cùng mới bật smoothing, camera bounds và Player Rigidbody2D.

### 9.2. Dự đoán số liệu

Với camera dịch **+10 units** từ điểm ban đầu, ta dự đoán:

| Band | World displacement | Screen-relative displacement |
| --- | ---: | ---: |
| FarMountains, f = 0.90 | +9 | -1 |
| MidHills, f = 0.65 | +6.5 | -3.5 |
| NearTrees, f = 0.25 | +2.5 | -7.5 |

Nếu NearTrees di chuyển **chậm hơn** FarMountains trên màn hình, bạn có thể đã đảo nghĩa hệ số hoặc áp công thức nhiều lần. Nếu nền di chuyển cùng chiều Player trên màn hình khi camera bám, kiểm tra parent và dấu trừ trong tính tương đối.

## 10. Camera follow và parallax cần cùng nhịp cập nhật

### 10.1. Tránh độ trễ một frame

Một lỗi thường gặp là camera di chuyển ở `LateUpdate` nhưng parallax layer lại cập nhật ở `Update`. Khi đó parallax đọc vị trí camera **của frame trước**; khi chạy nhanh, nền có thể giật hoặc tạo cảm giác chậm theo.

Trong bài:

- `DemoMover2D.Update` đọc phím;
- `DemoMover2D.FixedUpdate` di chuyển Rigidbody2D;
- `CameraFollow2D.LateUpdate` theo Player (execution order 100);
- `ParallaxBand2D.LateUpdate` đọc camera **sau** CameraFollow2D (execution order 200).

`DefaultExecutionOrder` không thay thế kiểm tra khi dự án dùng package/Script Execution Order override khác. Có thể cần điều phối riêng sau khi Cinemachine Brain đã cập nhật camera.

### 10.2. Smoothing, dead zone và look-ahead

Với game hành động:

- **FollowSharpness cao:** camera ít trễ, dễ định vị nhưng có thể khó chịu nếu Player đổi hướng rất nhanh.
- **FollowSharpness thấp:** chuyển động mềm, nhưng người chơi có thể thấy camera “đuổi không kịp”.
- **Dead zone:** Player được đi trong một vùng khung hình trước khi camera bắt đầu theo.
- **Look-ahead:** camera nhìn về hướng Player đang chạy để cho thấy chướng ngại sắp tới.
- **Camera bounds/confiner:** camera không ra ngoài vùng thiết kế.

Các tính năng dead zone/look-ahead phức tạp có thể dễ cấu hình hơn bằng **Cinemachine**. Khi dùng Cinemachine, hãy **tắt/bỏ CameraFollow2D trên Main Camera** để hai hệ thống không tranh quyền ghi Transform.

### 10.3. Camera shake không phải chuyển động thế giới

Nếu camera rung khi bị đánh và ParallaxBand2D theo **đúng Camera Transform đang rung**, mọi layer cũng sẽ chuyển theo tỷ lệ riêng, có thể tạo hiệu ứng không mong muốn.

Một cách tổ chức:

```text
CameraTrackingAnchor      (vị trí follow Player, không shake)
└── Main Camera           (local shake nhỏ theo camera)
BackgroundRoot
└── ParallaxBands         (trackingAnchor = CameraTrackingAnchor)
```

Trong `ParallaxBand2D`, field `trackingAnchor` cho phép dùng một Transform **không chứa rung** để tính parallax. Script vẫn dùng vị trí Main Camera để quyết định **ba tile nào đang ở quanh viewport**. Nếu chọn mô hình này, camera follow và hệ shake cần được tổ chức riêng; không gắn đồng thời nhiều script tự ghi cùng Transform camera.

## 11. Pixel art, Pixel Perfect Camera và Cinemachine

### 11.1. Pixel art dễ bị rung hơn nền vẽ mượt

Với pixel art, Sprite có thể bị lấy mẫu ở tọa độ pixel lẻ khi camera smooth theo world unit liên tục, gây **shimmering** hoặc nhấp nháy đường viền.

Hướng xử lý:

- Dùng **Pixel Perfect Camera** trong workflow/2D Pixel Perfect package được phiên bản Unity hỗ trợ.
- Giữ **PPU** và reference resolution nhất quán giữa nhân vật, Tilemap và các layer.
- Kiểm tra camera orthographic size có thể được Pixel Perfect Camera quản lý; tránh script khác liên tục ghi đè giá trị ấy.
- Dùng Filter Mode Point khi phong cách yêu cầu nét pixel cứng, hạn chế texture compression làm bẩn viền.
- Nếu smoothing và parallax tạo dịch chuyển subpixel, thử giảm follow smoothing, chốt (snap) vị trí hiển thị theo lưới pixel hoặc cấu hình pixel snapping tương ứng.

**Đánh đổi:** chuyển động được snap hoàn toàn có thể xuất hiện các bước pixel nhỏ, nhất là khi tốc độ thấp. Mục tiêu pixel perfect là **giữ hình pixel rõ và ổn định**, không phải cam kết mọi chuyển động mượt như ảnh vector.

### 11.2. Cinemachine không tự làm parallax

Cinemachine hỗ trợ theo dõi camera, dead zone, damping, confiner và chuyển camera tùy package/version. Nhưng background **không tự có hệ số parallax** chỉ vì camera được Cinemachine điều khiển.

Nếu chọn Cinemachine:

1. Bỏ hoặc disable `CameraFollow2D` để Cinemachine Brain sở hữu Main Camera.
2. Thiết lập follow target và confiner theo **Cinemachine 2.x** hoặc **3.x** đang dùng; tên component khác giữa các phiên bản.
3. Giữ `ParallaxBand2D` để tính lớp nền dựa theo camera, nhưng bảo đảm nó đọc **vị trí đã được Cinemachine cập nhật**.
4. Kiểm tra khi blend giữa camera, thay đổi orthographic size và kích thước viewport: số tile và tileWidth có còn đủ phủ?
5. Nếu camera đổi mục tiêu/teleport, thiết lập chính sách snap hoặc warp tương ứng để tránh chuyển cảnh dài không mong muốn.

Một hệ thống camera ổn định quan trọng hơn việc dùng nhiều package cùng lúc.

## 12. Các giới hạn và lựa chọn triển khai khác

### 12.1. Nền hữu hạn và nền vô hạn khác nhau

| Kiểu level | Gợi ý |
| --- | --- |
| Màn ngắn, chỉ có một bức tranh nền | Một SpriteRenderer được di chuyển theo công thức parallax, **không cần lặp**. |
| Màn side-scrolling dài, nền seamless | Ba tile tái bố trí như demo, nếu một tile đủ rộng so với viewport. |
| Level có nhiều biome, ảnh nền thay đổi theo đoạn | Hệ thống streaming/chọn tile theo chỉ số và khu vực, không dùng một Sprite lặp mãi. |
| Hình học gameplay phức tạp hoặc tile tương tác | Tilemap/Collider2D thuộc world gameplay, không parent vào nền parallax. |
| Nền rất nhiều lớp/hiệu ứng đặc biệt | Có thể xét shader UV scrolling, SpriteRenderer Tiled hoặc giải pháp render theo pipeline; đo chi phí thật. |

Shader scroll UV có thể làm texture chuyển động mà không di chuyển GameObject, nhưng không tự giải quyết **độ rộng/culling Collider2D**, sorting và yêu cầu texture wrap. Khi gameplay cần tọa độ layer thật (ví dụ object trang trí có vị trí world rõ), biến đổi Transform minh bạch hơn.

### 12.2. Không đổi thời gian bằng hai hệ khác nhau

Nếu camera follow dùng `Time.deltaTime`, còn một script parallax sử dụng `Time.unscaledDeltaTime` để cộng dồn vị trí, pause/resume có thể khiến layer lệch nhau. Mô hình vị trí tuyệt đối của bài tránh lỗi này vì layer chỉ theo **camera displacement**.

Khi game pause bằng `Time.timeScale = 0`, Player Rigidbody2D không tiếp tục di chuyển ở fixed step thông thường, và camera follow không tiến nếu deltaTime = 0. Nếu UI/menu cần animation chạy lúc pause, dùng unscaled time cho **UI**, không tự buộc nền gameplay chạy tiếp.

### 12.3. Hiệu năng và quản lý tài nguyên

- Ba tile mỗi band × ba band = **9 SpriteRenderer** trong demo. Đây là con số nhỏ, nhưng thêm 30 band và nhiều material có thể tăng draw calls/overdraw.
- Texture rộng, alpha nhiều lớp và sprite phủ toàn màn hình có thể làm **GPU fragment cost/bandwidth** tăng dù Sprite chỉ là quad vài tam giác.
- Dùng Sprite Atlas/packing và material hợp lý nếu có lợi, nhưng kiểm tra bleeding/alpha và phụ thuộc khi build.
- Tránh Instantiate/Destroy tile mỗi frame: script demo chỉ **đổi vị trí ba Transform** khi cần.
- Không dùng physics/collider cho background thuần trang trí.
- Với màn hình mobile có aspect ratio khác, thử độ rộng viewport và mức độ phủ nền trước khi tối ưu draw calls.

## 13. Ma trận kiểm thử

| Test | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| T1 — Sorting | Đổi Sorting Layer/Order của NearTrees | NearTrees xuất hiện trước/sau đúng lớp, không đổi parallax speed. |
| T2 — Parallax | Camera dịch +10 units | Far/Mid/Near lần lượt trượt -1/-3.5/-7.5 units trên màn hình theo demo. |
| T3 — f = 0 | Đặt followRatioX = 0 | Background đứng yên trong world, trượt đầy đủ ngược camera trên màn hình. |
| T4 — f = 1 | Đặt followRatioX = 1 | Background cố định tương đối theo camera (trừ khác biệt Y/sorting). |
| T5 — Seamless | Camera đi sang phải/trái hàng chục tile | Không có khe/đường nối rõ, số child không tăng. |
| T6 — Viewport | Đổi Game view sang ultrawide/mobile portrait | Kiểm tra điều kiện viewportWidth <= tileWidth; nếu sai, dùng thêm tile hoặc giải pháp khác. |
| T7 — Player physics | Di chuyển Player với Rigidbody2D | Camera không giật rõ giữa các FixedUpdate; kiểm tra Interpolate. |
| T8 — Camera bounds | Player đi tới mép level | Camera center bị clamp, không mở khoảng trống ngoài level nếu level đủ rộng. |
| T9 — Vertical | Player bay lên, bật/tắt followVertical | Layer Y chỉ thay đổi theo chính sách đã chọn. |
| T10 — Teleport | Chuyển Player từ x=0 sang x=30, gọi SnapToTarget | Camera theo mục tiêu ngay; parallax tính vị trí mới không tích lũy sai. |
| T11 — Pixel art | Bật Pixel Perfect Camera | Đường pixel rõ, tránh shimmering/seam tại các vị trí camera thực tế. |
| T12 — Build | Chạy trên thiết bị đích | Sprite/PPU/sorting/shader/camera và hiệu năng đúng khác biệt aspect/quality. |

**Đặc biệt kiểm thử ở ranh giới tile.** Một nền có thể trông đúng ở camera x = 0 nhưng hở khi x = 10.24, 20.48 hoặc khi chuyển tỷ lệ màn hình. Tính đúng phải được xác nhận bằng di chuyển dài, không chỉ screenshot ban đầu.

## 14. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Tất cả nền trượt nhanh như nhau | Cùng `cameraFollowRatioX` hoặc bị parent vào camera. | Chia tỷ lệ theo độ xa, bỏ parent trực tiếp vào camera. |
| Nền xa trượt nhanh hơn nền gần | Đang dùng quy ước `1-f` nhưng gán theo quy ước `f` của bài. | Kiểm tra công thức và lượng trượt relative camera. |
| Nền giật sau camera một frame | Parallax cập nhật Update trước camera LateUpdate. | Cập nhật sau camera, kiểm tra Script Execution Order. |
| Nền xuất hiện một đường nối | Sprite không seamless, tileWidth sai, pivot/PPU/UV không đồng nhất. | Kiểm tra ảnh gốc, importer, world width và vị trí child. |
| Hở nền khi đổi aspect ratio | Viewport rộng hơn tileWidth, ba tile không đủ phủ. | Tăng số tile hoặc thay giải pháp tiling; kiểm tra trên các tỷ lệ màn hình. |
| Pixel art nhấp nháy khi camera di chuyển | Vị trí subpixel/filtering, PPU không nhất quán. | Pixel Perfect Camera, Point sampling và kiểm tra pixel snapping. |
| Camera rung khi Player di chuyển bằng Rigidbody2D | Camera và physics có nhịp khác, thiếu interpolation hoặc nhiều script cùng ghi Transform. | Bật Rigidbody2D Interpolate; một motor, một owner camera. |
| Camera thấy khoảng trống ở mép level | Clamp center mà không tính halfWidth/halfHeight. | Giới hạn theo orthographic size × aspect, kiểm tra level nhỏ hơn viewport. |
| Camera không bao giờ chạm tới mục tiêu | Follow sharpness quá thấp hoặc world bounds sai. | Điều chỉnh smoothing; kiểm tra vùng worldMin/worldMax và offset. |
| Tạo thêm tile liên tục làm scene nặng | Instantiate/Destroy mỗi khi scroll. | Tái dùng ba Sprite, chỉ cập nhật vị trí khi centerIndex thay đổi. |
| Background che Player dù ở Z tương tự | Sorting Layer/Order sai hoặc material custom có render queue đặc biệt. | Kiểm tra SpriteRenderer sorting, shader và camera renderer. |
| Nền di chuyển khi rung camera | Parallax lấy Camera Transform có shake làm nguồn. | Dùng trackingAnchor ổn định, tách shake khỏi camera-follow logic. |
| Cinemachine và camera script tranh quyền | Hai hệ cùng chỉnh Main Camera. | Chọn một owner camera và kiểm tra update order sau đó. |
| Parallax trong Editor đẹp nhưng build khác | PPU, texture compression, aspect, render pipeline hoặc Pixel Perfect config khác. | Thử player build/thiết bị đích với Game view đúng resolution. |

## 15. Bài tập tự luyện

### Bài 1 — Tính lượng trượt

Camera tăng X từ 4 lên 16; layer có `cameraFollowRatioX = 0.75`. Tính layer đã dịch bao nhiêu world units và hình nền trượt bao nhiêu trên màn hình. Nếu muốn nền trượt **nhanh hơn**, cần tăng hay giảm tỷ lệ?

### Bài 2 — Kiểm tra độ phủ

Camera Orthographic Size = **6**, Game view aspect **16:9**. Sprite 1200 pixel rộng, PPU = 60, scale X = 1. Một tile rộng bao nhiêu world units? Ba tile lặp theo chiến lược bài có đáp ứng điều kiện tileWidth >= viewportWidth không?

### Bài 3 — Sửa lỗi jitter

Player dùng `Rigidbody2D.MovePosition` trong FixedUpdate, camera theo trong LateUpdate; nền parallax lại tính camera position ở Update. Nêu hai bước sửa ưu tiên và vì sao chỉ tăng `followSharpness` không giải quyết chắc chắn.

### Bài 4 — Teleport và pooling

Nhân vật được chuyển từ x=0 tới x=50. Camera muốn snap ngay; nền phải tiếp tục seamless mà không Instantiate thêm. Hãy mô tả cách dùng `SnapToTarget`, công thức absolute parallax và tái bố trí ba tile.

### Bài 5 — Chọn giải pháp

Một game có ba màn: (A) nền một bức ảnh không lặp, (B) rừng dài dùng cùng texture seamless, (C) thành phố thay đổi biome từng khu. Bạn sẽ dùng một Sprite di chuyển, ba tile lặp hay hệ stream tile theo dữ liệu riêng cho mỗi màn? Giải thích tại sao.

### Gợi ý tự đối chiếu

**Bài 1:** Camera dịch `12`, layer dịch `12 × 0.75 = 9` world units; relative màn hình dịch `9 - 12 = -3`. Muốn nền trượt nhanh hơn trên màn hình thì **giảm** `cameraFollowRatioX` theo quy ước bài.

**Bài 2:** Tile rộng `1200/60 = 20` world units. Camera rộng `2 × 6 × 16/9 ≈ 21.33` units. **20 < 21.33**, nên điều kiện của script ba tile không được bảo đảm; tăng số tile hoặc thiết kế Sprite đủ rộng, không chỉ khai tileWidth sai.

**Bài 3:** Bật **Rigidbody2D Interpolate** nếu vật lý giật theo FixedUpdate; chuyển parallax sang **LateUpdate sau camera**. Smoothing cao/thấp có thể che hoặc làm rõ rung nhưng không chữa sai thời điểm đọc vị trí.

**Bài 4:** Đổi Player position bằng API phù hợp với motor/physics, camera `SnapToTarget()`, band đặt lại world X từ \(L_0 + f(C-C_0)\), và chuyển ba child tile tới chỉ số lưới quanh camera. Không tích lũy cameraDelta và không tạo mới tile.

**Bài 5:** (A) một SpriteRenderer hữu hạn với công thức parallax; (B) ba tile tái dùng nếu mỗi tile đủ rộng cho viewport; (C) hệ streaming/biome theo vùng, vì lặp cùng một hình có thể làm cảnh không đúng nội dung thiết kế.

## 16. Checklist trước khi tích hợp

- [ ] Sprite/Tilemap gameplay và background trang trí có **Sorting Layer/Order rõ ràng**, không dựa hoàn toàn vào Z.
- [ ] Parallax tính từ **độ dời camera so với gốc**, không nhân thêm deltaTime và không cộng dồn sai.
- [ ] Hệ số layer xa/gần phù hợp công thức; đã kiểm chứng bằng quãng dịch camera xác định.
- [ ] Background thuần hình ảnh không chứa collider gameplay sẽ trượt theo camera.
- [ ] PPU, kích thước world, seamless texture, scale và pivot đồng nhất giữa các tile trong một band.
- [ ] Với script ba tile: `tileWidth` phản ánh đúng Sprite thực tế và đủ lớn cho viewport rộng nhất cần hỗ trợ.
- [ ] Camera theo mục tiêu trong LateUpdate, giữ Z ổn định và không có script thứ hai tranh ghi Transform.
- [ ] Rigidbody2D được điều khiển ở FixedUpdate; bật Interpolate khi cần để render mượt.
- [ ] Camera bounds đã tính halfWidth/halfHeight; level nhỏ hơn viewport có chính sách riêng.
- [ ] Khi Player teleport/spawn/đổi scene, camera và parallax không tạo quãng di chuyển hay vệt sai.
- [ ] Pixel art dùng PPU/Pixel Perfect/filtering phù hợp; không có shimmering ở ranh giới tile.
- [ ] Nếu dùng Cinemachine, đã bỏ custom camera follow và xác minh thời điểm parallax đọc camera.
- [ ] Đã thử nhiều aspect ratio, camera zoom, giới hạn level và quãng đi dài.
- [ ] Đã đo CPU/GPU, texture memory, overdraw/draw calls trên player build và thiết bị đích.

**Kết luận:** trong game 2D Unity, **Sorting Layer** giải quyết thứ tự vẽ, **parallax** giải quyết chuyển động tương đối tạo chiều sâu, còn **camera follow** quyết định khung nhìn và nhịp phản hồi. Khi dùng hệ số rõ ràng, tính từ vị trí gốc, cập nhật nền sau camera và tái sử dụng tile seamless đúng kích thước, một scene cuộn ngang có thể giữ hình ảnh ổn định mà không tạo tải thừa cho CPU/GPU hay ảnh hưởng collider và gameplay.
