# Xử lý nhiều camera, render texture và nhu cầu hiển thị đặc biệt

## 1. Khi một camera không còn đáp ứng đủ

Trong game Unity, một camera chính thường đủ để vẽ thế giới. Nhưng nhiều trò chơi cần đồng thời hiển thị **minimap**, màn hình giám sát trong cảnh, gương, góc nhìn ngắm bắn, hai người chơi chia màn hình, UI được vẽ độc lập hoặc một camera dùng riêng cho cutscene. Khi đó, bài toán không chỉ là thêm GameObject có Component `Camera`: mỗi góc nhìn có thể tạo thêm lượt culling, dựng hình, render target, post-processing và bộ nhớ GPU.

Bài học thuộc chương **Render pipeline** của module `GAME_UNITY`, gắn với cách tổ chức Scene, GameObject/Prefab, lập trình `MonoBehaviour`, texture và đánh giá hiệu năng trên thiết bị đích. Sau bài, bạn có thể:

1. Phân biệt **nhiều camera độc lập**, **camera stacking**, **viewport** và **RenderTexture**.
2. Tạo camera phụ vẽ ra RenderTexture để hiện trong `RawImage` hoặc trên bề mặt 3D.
3. Quản lý vòng đời RenderTexture sinh bằng C#, tránh giữ tài nguyên GPU không cần thiết khi đổi Scene.
4. Chẩn đoán lỗi render sai layer, mất UI, feedback lặp, sai màu hoặc mất hình trên mobile.
5. Đặt ngân sách render/bộ nhớ và kiểm thử các trường hợp split-screen, minimap và nội dung ngoài màn hình.

**Giới hạn phiên bản:** Built-in Render Pipeline, Universal Render Pipeline (**URP**) và High Definition Render Pipeline (**HDRP**) có cơ chế camera và các API mở rộng khác nhau. Các mục Inspector hoặc tính năng như URP Camera Stack, Renderer Feature và HDRP Custom Pass phụ thuộc phiên bản Unity/package, renderer được chọn và nền tảng. Hãy xác nhận trên project đang dùng trước khi triển khai hàng loạt.

## 2. Bốn hình thức tổ chức góc nhìn

| Hình thức | Kết quả hiển thị | Trường hợp phù hợp | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **Hai camera vẽ vào cùng màn hình** | Kết quả được phối theo thứ tự, vùng vẽ và quy tắc clear của pipeline | Camera gameplay + lớp vũ khí/hiệu ứng riêng | Depth/priority, clear, culling mask và cơ chế pipeline. |
| **Camera stacking (URP)** | Camera `Overlay` góp hình vào đầu ra của camera `Base` | Thế giới + lớp phủ 3D hoặc UI theo camera | Chỉ hoạt động trong cấu hình URP/renderer được hỗ trợ. |
| **Viewport chia màn hình** | Mỗi camera chiếm một hình chữ nhật trên cùng màn hình | Local co-op, split-screen | `Camera.rect`, aspect, UI và người chơi tương ứng. |
| **Camera → RenderTexture** | Camera vẽ vào một texture để nơi khác dùng | Minimap, camera an ninh, màn hình TV, preview vật phẩm | Kích thước target, RAM/VRAM, vòng đời, tần suất render. |

Một camera có thể có đồng thời **viewport** và **culling mask**, nhưng không nên nhầm vai trò: viewport quyết định vùng đầu ra trên màn hình, còn culling mask xác định **những layer nào được camera xem xét để vẽ**. Khi camera gán `targetTexture`, nó render tới texture đó thay vì vùng màn hình thông thường; cách bố trí đầu ra là việc của đối tượng sử dụng texture.

```mermaid
flowchart LR
    Scene[Scene + GameObjects] --> Main[Gameplay Camera]
    Scene --> Mini[Minimap Camera]
    Scene --> Preview[Item Preview Camera]
    Main --> Screen[Màn hình người chơi]
    Mini --> RT1[RenderTexture: Minimap]
    Preview --> RT2[RenderTexture: Preview]
    RT1 --> HUD[RawImage trên Canvas]
    RT2 --> Surface[Mesh/RawImage xem vật phẩm]
```

**Lưu ý hiệu năng:** ba camera không nhất thiết có chi phí gấp ba trong mọi Scene. Các camera có thể nhìn số lượng đối tượng khác nhau, dùng shader/độ phân giải khác nhau và chia sẻ một số tài nguyên. Tuy nhiên, thêm camera **có thể tạo thêm** các lượt render; phải đo thực tế thay vì chỉ đếm Component.

## 3. Hiểu Camera trong từng render pipeline

### 3.1. Built-in: nhiều camera, depth và clear

Trong Built-in Render Pipeline, các camera có thể được bố trí theo `Depth`, `Viewport Rect`, `Clear Flags` và `Culling Mask`. Camera vẽ sau có thể chồng lên kết quả trước nếu thiết lập buffer/clear phù hợp. Sai `Clear Flags` dễ khiến lớp vẽ sau xóa mất hình ảnh từ camera trước.

Ví dụ lớp súng góc nhìn thứ nhất có thể dùng một camera riêng cho vũ khí để xử lý FOV/clip plane khác gameplay; nhưng điều đó vẫn cần xét depth, clear, layer, post-processing và khả năng tương thích với pipeline. Không sao chép hướng dẫn Built-in sang URP rồi mặc định `Depth` sẽ tổ chức camera giống hệt.

### 3.2. URP: Base, Overlay và Camera Stack

Một phương án phổ biến của URP là:

1. Tạo **Base Camera** vẽ thế giới; bảo đảm nó dùng renderer hỗ trợ camera stacking.
2. Tạo **Overlay Camera**, chọn `Render Type = Overlay` trong cấu hình Additional Camera Data, và giới hạn culling mask cho lớp cần chồng.
3. Trên Base Camera, thêm Overlay Camera vào **Camera Stack** theo thứ tự mong muốn.
4. Kiểm tra clear/depth behavior, post-processing, anti-aliasing và camera output theo phiên bản URP.

**Điểm phân biệt:** một Overlay Camera trong stack **không phải camera độc lập luôn có target texture riêng**. Nó góp phần vào đầu ra của Base Camera; nếu cần **minimap/preview độc lập**, cấu hình một camera render tới RenderTexture có thể hợp lý hơn việc chỉ thêm Overlay vào stack.

Không phải mọi renderer URP đều hỗ trợ cùng kiểu stacking, đặc biệt với một số cấu hình **2D Renderer** hoặc camera đặc thù. Nếu Inspector không cho chọn Overlay hoặc camera không xuất hiện trong stack, hãy kiểm tra renderer/URP version thay vì cố chỉnh `targetTexture` trong code để vượt giới hạn thiết kế.

### 3.3. HDRP: camera và các điểm can thiệp khác URP

HDRP có pipeline camera, custom pass, volume và post-processing riêng. Không giả định các script thao tác URP `UniversalAdditionalCameraData` hoặc Renderer Feature có thể dùng thẳng trong HDRP. Với nhu cầu lớp vẽ đặc biệt, HDRP **Custom Pass** hay cơ chế compositor phù hợp phiên bản có thể thích hợp hơn việc xếp nhiều camera như Built-in.

**Một nguyên tắc cho cả ba:** hệ thống camera (bao gồm Cinemachine nếu dùng) phải có **chủ sở hữu rõ ràng**. Cinemachine có thể điều khiển transform/lens của camera đang xuất hình; nó không tự biến camera ấy thành một render target mới. Tránh để camera manager, Timeline và script tự viết cùng thay đổi thứ tự/render target một cách không kiểm soát.

## 4. Bốn thuộc tính quyết định camera nhìn thấy gì

| Thuộc tính | Ý nghĩa | Khi cấu hình sai |
| --- | --- | --- |
| **Culling Mask** | Chỉ render đối tượng trên những Layer được chọn | Minimap thấy luôn model màn hình giám sát, hoặc camera preview hiện cả level. |
| **Near/Far Clipping Planes** | Giới hạn khoảng cách hình học được đưa vào phép render | Mặt gần bị cắt; far quá lớn ảnh hưởng độ chính xác depth ở một số cấu hình. |
| **Projection / FOV / Orthographic Size** | Quyết định lượng không gian nhìn được và phối cảnh | Minimap bị méo phối cảnh; vật phẩm hiện quá nhỏ. |
| **Clear/background và depth** | Khởi tạo màu/depth trước lượt render theo pipeline | Màn hình đen, nền sai, overlay mất hình hoặc vẽ chồng không đúng. |

Camera còn có các thông số ảnh hưởng chi phí như **HDR, MSAA, post-processing, shadows, occlusion culling, renderer lựa chọn và resolution**. Camera phụ không nhất thiết cần chất lượng giống camera chính. Một minimap với biểu tượng đơn giản có thể không cần bóng động, motion blur hay texture độ phân giải cao.

### Layer, Sorting Layer và UI khác nhau thế nào?

`GameObject.layer` được camera lọc bằng `Camera.cullingMask`; **Sorting Layer** giúp sắp thứ tự hiển thị của SpriteRenderer/Canvas trong các chế độ thích hợp, không tự thay thế culling mask. Đối với Canvas:

- **Screen Space – Overlay** thường được hiển thị trực tiếp bởi hệ UI, **không phải nội dung world do camera phụ quay lại**. Vì thế một camera preview không tự ghi được HUD Overlay lên RenderTexture của nó.
- **Screen Space – Camera** gắn với một camera cụ thể và cấu hình plane distance/sorting.
- **World Space** là UI nằm trong thế giới; camera có thể render nếu layer, vị trí, khoảng cách và culling phù hợp.

Nếu cần chèn UI vào một feed video, cân nhắc UI gắn với camera phụ hoặc compositing UI có chủ đích. Đừng đợi camera phụ “nhìn thấy” tất cả phần tử của Canvas Overlay mặc định.

## 5. Thực hành: camera minimap vẽ ra RenderTexture

Giả sử trò chơi 3D top-down có Player di chuyển trên mặt phẳng **XZ**. Ta muốn một ô minimap ở góc màn hình, cập nhật theo Player nhưng không làm thay đổi camera gameplay.

### 5.1. Dựng Scene và Canvas

1. Trong Scene, tạo `MinimapCamera` với Component `Camera` riêng, không gắn `AudioListener` thứ hai.
2. Đặt `Projection = Orthographic`, xoay camera nhìn từ trên xuống (ví dụ Euler `(90, 0, 0)` khi không có parent xoay).
3. Chọn `Culling Mask` chỉ gồm những Layer phục vụ bản đồ, ví dụ `MapWorld` và `MapIcons`. Các icon/minimap marker cần được tổ chức riêng nếu model gốc quá phức tạp.
4. Tạo Canvas UI và `RawImage` tại góc màn hình; dùng anchor để giao diện đúng trên nhiều tỷ lệ màn hình.
5. Tạo GameObject `MinimapFeed` chứa script cấp RenderTexture ở phần 6; gán `MinimapCamera` và `RawImage`.
6. Gắn `MinimapCameraFollower` ở phần dưới lên camera phụ, chọn Player và điều chỉnh độ cao.

Lúc này, camera chính vẫn render gameplay lên màn hình; camera phụ render vào texture, còn `RawImage` dùng texture đó để vẽ khung bản đồ.

### 5.2. C# giữ camera ở trên Player

```csharp
using UnityEngine;

public sealed class MinimapCameraFollower : MonoBehaviour
{
    [SerializeField] private Transform player;
    [SerializeField, Min(1f)] private float height = 30f;
    [SerializeField] private Vector2 offsetXZ;

    private void LateUpdate()
    {
        if (player == null) return;

        transform.position = new Vector3(
            player.position.x + offsetXZ.x,
            player.position.y + height,
            player.position.z + offsetXZ.y);

        // Góc nhìn xuống XZ: forward của camera là -Y.
        transform.rotation = Quaternion.Euler(90f, 0f, 0f);
    }
}
```

Đây là mẫu **bản đồ cố định hướng Bắc** theo quy ước level. Nếu cần minimap quay theo hướng Player, thay quy tắc rotation có chủ đích và kiểm tra icon/UI cùng xoay hay vẫn phải luôn hướng lên màn hình. Không đặt camera làm con của Player rồi lại thay world rotation trong một hierarchy có scale/rotation phức tạp nếu chưa kiểm tra sai số.

## 6. RenderTexture: tạo, dùng và giải phóng đúng vòng đời

**RenderTexture** là tài nguyên render target có phần lưu trữ đồ họa. Khác với texture ảnh thông thường, nó có thể nhận kết quả từ Camera, shader hoặc các phép render khác. Trong Unity, có hai cách phổ biến:

- Tạo `RenderTexture` **asset** trong Project, cấu hình sẵn và gán trong Inspector. Phù hợp với các feed cố định và dùng lại theo Scene/Prefab với owner rõ ràng.
- Tạo `new RenderTexture(...)` trong runtime. Phù hợp khi độ phân giải thay đổi hoặc nhiều camera feed được tạo động, nhưng **phải release/destroy đúng lúc**.

Khi Camera đã có `targetTexture`, không nên để một script khác tự đổi target mà không có phối hợp. Trên thiết bị, mỗi RenderTexture có thể cấp phát thêm color buffer, depth/stencil, MSAA buffer hoặc các tài nguyên trung gian tùy pipeline.

### 6.1. `CameraRenderTextureFeed.cs`

Gắn script lên GameObject quản lý feed, **khác với camera chính**. Dùng một camera phụ chuyên biệt và một `RawImage`:

```csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class CameraRenderTextureFeed : MonoBehaviour
{
    [SerializeField] private Camera sourceCamera;
    [SerializeField] private RawImage output;
    [SerializeField, Min(16)] private int width = 512;
    [SerializeField, Min(16)] private int height = 512;

    private RenderTexture ownedTexture;
    private RenderTexture previousCameraTarget;
    private Texture previousOutputTexture;

    private void OnEnable()
    {
        if (sourceCamera == null)
        {
            Debug.LogError("Chưa gán camera cho RenderTexture.", this);
            enabled = false;
            return;
        }

        int w = Mathf.Max(16, width);
        int h = Mathf.Max(16, height);

        // RGBA8-like target, depth buffer theo tham số của ctor.
        ownedTexture = new RenderTexture(
            w, h, 16, RenderTextureFormat.ARGB32)
        {
            name = "RuntimeCameraFeed",
            useMipMap = false,
            autoGenerateMips = false,
            antiAliasing = 1
        };

        if (!ownedTexture.Create())
        {
            Debug.LogError("Không cấp phát được RenderTexture.", this);
            Destroy(ownedTexture);
            ownedTexture = null;
            enabled = false;
            return;
        }

        // Chỉ script này sở hữu target trong thời gian hoạt động.
        previousCameraTarget = sourceCamera.targetTexture;
        sourceCamera.targetTexture = ownedTexture;

        if (output != null)
        {
            previousOutputTexture = output.texture;
            output.texture = ownedTexture;
        }
    }

    private void OnDisable()
    {
        if (ownedTexture == null) return;

        // Gỡ mọi tham chiếu của những Component do ta điều khiển.
        if (sourceCamera != null &&
            sourceCamera.targetTexture == ownedTexture)
        {
            sourceCamera.targetTexture = previousCameraTarget;
        }

        if (output != null && output.texture == ownedTexture)
            output.texture = previousOutputTexture;

        ownedTexture.Release();
        Destroy(ownedTexture);
        ownedTexture = null;
    }
}
```

**Cách chạy:** gán camera phụ vào `Source Camera`, RawImage vào `Output`, để `512 × 512` và Play. Camera phụ sẽ vẽ tới texture thay vì vẽ trực tiếp lên màn hình; `RawImage` hiển thị kết quả. Khi tắt Component hoặc dỡ Scene chứa manager, script khôi phục các reference do nó quản lý rồi release/destroy RenderTexture.

**Giới hạn của ví dụ:**

- Script dành cho **một chủ sở hữu duy nhất** của `sourceCamera.targetTexture` và `output.texture`. Nếu một hệ khác thay chúng trong khi feed đang chạy, cần resource manager để thương lượng quyền sở hữu.
- `OnDisable` không tự giải phóng một RenderTexture đã được script khác giữ tham chiếu; đừng chia sẻ texture sinh runtime cho các Component sống lâu hơn owner mà không quản lý lifetime.
- Thay `width/height` trong Inspector khi Play **không** tự resize texture. Muốn resize runtime, phải gỡ tham chiếu, hủy target cũ rồi tạo và gán target mới ở thời điểm an toàn.
- `RenderTexture.Create()` báo thành công về cấp phát nhưng không chứng minh pipeline camera đang render nội dung đúng. Kiểm tra thêm camera enabled, renderer, target format và shader trên build.
- Khi cần chống lỗi do nhiều camera/cảnh cùng truy cập, tạo lớp quản lý feed với reference counting hoặc API đăng ký owner; không coi đoạn demo này là hệ thống RenderTexture pool hoàn chỉnh.

Trong URP, một camera `Base` độc lập có `targetTexture` là mẫu thực hành phù hợp hơn là cố gán texture riêng cho từng camera `Overlay` của cùng stack. Nếu dùng custom renderer/scriptable render pass, điểm cấp phát và thời điểm release tài nguyên có thể khác với đoạn `MonoBehaviour` trên.

## 7. Tính ngân sách bộ nhớ của RenderTexture

Ước lượng tối thiểu cho một color buffer không nén:

```text
colorBytes ≈ width × height × bytesPerPixel
```

Với `RGBA8` thường là **4 byte/pixel** và `RGBAHalf` thường là **8 byte/pixel**. Ví dụ:

| Kích thước | RGBA8 color buffer | RGBAHalf color buffer |
| --- | ---: | ---: |
| 256 × 256 | 0,25 MiB | 0,50 MiB |
| 512 × 512 | 1,00 MiB | 2,00 MiB |
| 1024 × 1024 | 4,00 MiB | 8,00 MiB |
| 1920 × 1080 | ≈ 7,91 MiB | ≈ 15,82 MiB |

*MiB = 1.048.576 byte. Bảng chỉ tính một color buffer; chưa tính depth/stencil, MSAA, mip levels, resolve buffer, render-pipeline intermediate targets, tile memory hay overhead của driver.*

Ví dụ **hai feed 1024 × 1024 RGBA8** cần ít nhất **8 MiB color** (2 × 4 MiB) trước khi tính các buffer khác. Nếu thêm depth 16-bit giả định một surface 2 byte/pixel, mỗi feed tăng xấp xỉ 2 MiB nữa; tổng color + depth khoảng **12 MiB** cho hai feed theo mô hình lý tưởng. Dung lượng thực do GPU/format/pipeline quyết định và có thể cao hơn.

Khi tăng độ phân giải mỗi chiều lên gấp đôi, diện tích pixel tăng **4 lần**. Vì vậy, tăng feed từ 512² lên 1024² không phải tăng bộ nhớ gấp đôi. Với MSAA, bộ nhớ và chi phí resolve thường cũng tăng; không nên nhân một hệ số cứng để dự đoán chính xác mọi thiết bị.

### Chọn kích thước theo mục đích

- Minimap hiển thị 200 × 200 pixel UI thường không cần RenderTexture 2048 × 2048.
- Preview vật phẩm có thể cần 512² hoặc độ phân giải khác dựa trên kích thước thực trong UI.
- Camera an ninh đặt xa trong Scene có thể dùng target nhỏ và cập nhật ít thường xuyên hơn.
- Hiệu ứng phản chiếu hoặc portal yêu cầu nhiều chi tiết hơn, nhưng nên có giới hạn chất lượng trên mobile.

Lưu ý **dynamic resolution**, HDR/MSAA, color format và mipmaps nếu pipeline/texture được cấu hình hỗ trợ. Điều quan trọng là đo **GPU memory và frame time trên build** chứ không chỉ dựa trên số byte lý thuyết.

## 8. Những nhu cầu hiển thị đặc biệt và cách chọn giải pháp

### 8.1. Split-screen cho hai người chơi

Nếu hai người chơi cần góc nhìn khác nhau trên một màn hình, không nhất thiết tạo RenderTexture:

```csharp
// Camera dành cho người chơi 1, nửa trái màn hình.
player1Camera.rect = new Rect(0f, 0f, 0.5f, 1f);

// Camera dành cho người chơi 2, nửa phải màn hình.
player2Camera.rect = new Rect(0.5f, 0f, 0.5f, 1f);
```

Trong đoạn minh họa này, `player1Camera`/`player2Camera` là hai biến `Camera` đã được gán sẵn. Mỗi Camera có thể có target/follow riêng và culling mask thích hợp. Cần xem renderer/clear mode của pipeline để hai camera không xóa mất vùng của nhau.

Với local multiplayer, còn phải phân chia **UI input, AudioListener, ánh xạ tay cầm, aspect camera và Canvas** cho từng người. `Camera.rect` chỉ phân chia vùng hình, không tự tách quyền điều khiển.

### 8.2. Camera an ninh và màn hình TV trong thế giới

Tạo camera phụ hướng tới hành lang, render vào RenderTexture, rồi gán texture vào Material của mặt màn hình. Nếu dùng URP Lit, slot màu có thể là `_BaseMap`; Built-in thường dùng `_MainTex`; shader tùy chỉnh/HDRP có thể khác. Tốt nhất tạo **material màn hình riêng** có tham số texture được xác định rõ rồi gán vào Renderer tương ứng.

Tránh vô tình tạo **vòng lặp phản hồi**: camera an ninh nhìn thấy chính màn hình đang hiển thị RenderTexture của nó hoặc nhìn vào camera khác đang phát texture phản hồi. Hãy loại layer `MonitorScreen` khỏi culling mask của camera an ninh hoặc thiết kế pipeline compositing riêng. Vòng lặp kiểu này có thể cho hình ảnh lặp vô hạn, trễ một frame hoặc kết quả không xác định tùy cách render.

### 8.3. Preview vật phẩm trong inventory

Thay vì render toàn level thêm một lần, đặt model preview trong một Layer riêng, dùng một camera orthographic/perspective với `Culling Mask` chỉ gồm Layer đó, một nguồn sáng phù hợp, và nền trong suốt nếu renderer/shader hỗ trợ. Camera vẽ ra RenderTexture hiển thị trong RawImage.

Nếu model được tạo runtime và **chỉ dùng cho preview**, quản lý vòng đời Prefab preview và Texture cùng một owner khi đóng inventory. Đừng Instantiate bản gameplay đầy đủ có AI, collider, âm thanh chỉ để quay hình vật phẩm nếu có thể dùng prefab trình diễn nhẹ.

### 8.4. Scope, portal, reflection và mirror

Một scope có thể dùng camera có FOV khác để quay riêng vùng ngắm, nhưng thêm camera FOV hẹp không tự bảo đảm hiệu ứng ống ngắm có phân giải hoặc chi phí tối ưu. Portal/gương cần transform góc nhìn **tương đối theo mặt portal/gương**, clipping plane phù hợp, xử lý thứ tự và thường cần custom render pass hoặc cơ chế render camera riêng.

Không coi một RenderTexture tự động có hành vi “gương”. Đặt camera thứ hai ở vị trí giống camera chính sẽ tạo **một góc nhìn thứ hai**, không phải phản xạ hình học đúng. Đối với phản chiếu môi trường tĩnh hoặc tương đối tĩnh, cân nhắc **Reflection Probe** khi phù hợp thay vì render mọi gương bằng camera riêng mỗi frame.

### 8.5. Cutscene và Cinemachine

Timeline/Cinemachine thường điều phối **góc nhìn và thời điểm blend**, không mặc nhiên cần RenderTexture. Với cutscene full-screen, chuyển camera/lens bằng hệ camera hiện có thường đơn giản hơn duy trì thêm render target. Chỉ thêm RenderTexture khi cần phát cutscene trong một panel, TV trong game hoặc hiệu ứng hình-trong-hình.

## 9. Quản lý tần suất camera phụ và vòng đời Scene

Camera phụ **không bắt buộc** phải render 60 lần/giây nếu kết quả hiển thị nhỏ và không đòi hỏi phản hồi thời gian thực. Ví dụ camera an ninh có thể dùng feed cập nhật thưa hơn; minimap tĩnh có thể thay thế bằng hình ảnh bản đồ và các marker UI.

Khi giảm tần suất, phải xác định cơ chế render tương thích pipeline. **Không mặc định `Camera.Render()` sẽ hoạt động trong URP/HDRP như Built-in**: API render thủ công của Camera có những giới hạn với Scriptable Render Pipeline. Với SRP, cân nhắc lịch bật/tắt camera được kiểm chứng, cơ chế request render hoặc custom pass thích hợp với phiên bản và mục tiêu hiệu năng. Nếu dùng phương án bật camera trong một số frame, cần kiểm thử chính xác thời điểm camera được pipeline thu nhận trong Player Loop.

Những tình huống vòng đời:

| Tình huống | Quy tắc cần giữ |
| --- | --- |
| Đóng inventory | Bỏ tham chiếu RawImage, ngừng camera preview và release texture khi không còn ai dùng. |
| Unload Scene chứa minimap | Bỏ feed và camera; nếu UI nằm Scene persistent, phải gắn lại target instance mới hoặc ẩn nó. |
| Đổi độ phân giải / UI scale | Xem lại kích thước RenderTexture theo kích thước hiển thị, tránh cấp phát quá lớn. |
| Hai UI cùng cần một feed | Một owner giữ RenderTexture và ref-count/lifetime của nhiều consumer. |
| Camera bị Destroy khi feed còn sống | Phát hiện reference Unity không còn hợp lệ, dọn target và UI; không tiếp tục gọi camera cũ. |
| Pipeline đổi từ URP sang HDRP | Rà lại Renderer Features, shader và cơ chế stacking; không coi tất cả cấu hình camera được chuyển tự động. |

**Không nhầm giữa `Release()` và `Destroy()`.** Với RenderTexture tạo bằng `new`, `Release()` giải phóng phần tài nguyên đồ họa mà object đang giữ; `Destroy()` hủy Unity object theo vòng đời engine. Với `RenderTexture.GetTemporary`, phải trả bằng `RenderTexture.ReleaseTemporary` thay vì quản lý như asset/runtime RenderTexture thông thường. Không release một texture khi camera/material/UI khác vẫn đang sử dụng.

## 10. Chẩn đoán khi màn hình phụ trống hoặc sai hình

| Hiện tượng | Nguyên nhân khả dĩ | Kiểm tra đầu tiên |
| --- | --- | --- |
| RawImage toàn đen | Camera chưa bật, `targetTexture` chưa gán, layer rỗng hoặc góc nhìn sai | Camera enabled, targetTexture, culling mask, clip planes, vị trí và rotation. |
| Minimap chỉ có nền | Camera không nhìn thấy Layer MapWorld/MapIcons | Kiểm tra GameObject Layer thay vì chỉ xem Sorting Layer. |
| HUD không xuất hiện trong feed | HUD dùng Screen Space – Overlay | Chuyển loại Canvas phù hợp hoặc compositing theo yêu cầu. |
| Hình bị lật / méo tỷ lệ | UV, pipeline color/texture orientation, RawImage aspect | Kiểm tra kích thước target, aspect, UV Rect và shader trên thiết bị. |
| Màu feed khác camera chính | HDR, tonemapping, sRGB/Linear, post-process, shader/format | So cấu hình pipeline/camera, texture format và color space. |
| Camera phụ làm mất hình camera chính | Clear/depth/stack hoặc camera priority cấu hình sai | Kiểm tra Built-in vs URP/HDRP và thứ tự render thực. |
| Hình bị “lặp vô tận” trên TV | Camera quay vào chính bề mặt dùng RenderTexture | Dùng Layer/Culling Mask để loại màn hình khỏi feed. |
| GPU time tăng khi mở inventory | Camera preview render thêm full scene/độ phân giải cao | Giới hạn culling mask, RT size, lights/shadows/post-processing. |
| Đổi Scene rồi UI còn hiện hình cũ | RawImage giữ reference RT hoặc camera cũ | Dọn reference, quản lý owner khi unload và rebinding khi load. |
| Feed biến mất chỉ trên mobile | Graphics API, format target, shader variant, renderer hoặc áp lực memory | Thử format được thiết bị hỗ trợ, xem log Player và Profiler GPU/memory. |
| Cảnh có hai AudioListener | Camera phụ được tạo với AudioListener | Chỉ giữ AudioListener chủ đạo hoặc quản lý hệ audio theo thiết kế. |

### Kiểm tra bằng công cụ

- **Frame Debugger**: quan sát những draw call/render passes được gửi theo camera, xem chúng có vẽ đúng đối tượng vào target mong muốn không. Phạm vi hiển thị phụ thuộc pipeline/nền tảng.
- **Unity Profiler (CPU/GPU/Rendering/Memory)**: so thời gian render với một camera và khi bật camera phụ. Không chỉ đếm FPS trung bình; xem frame time, spike và GPU busy.
- **Rendering Debugger/Render Graph tools** (nếu pipeline/phiên bản cung cấp): xem RT trung gian, pass, format và cách buffer được tái sử dụng.
- **RenderDoc, Android GPU Inspector, Xcode GPU tools** hoặc công cụ vendor phù hợp: khi cần xác minh GPU, buffer hay color format trên thiết bị thật.

Khi debug, hãy tắt từng lớp: chỉ camera chính, thêm camera phụ chưa có hậu xử lý, thêm RenderTexture, rồi thêm UI/material, cuối cùng bật post-processing. Thay một biến mỗi lần giúp tìm đúng tầng lỗi.

## 11. Ma trận kiểm thử và ngân sách hiệu năng

Tạo một Scene có camera gameplay, minimap, một màn hình giám sát và inventory preview. Ghi baseline trên build với **chỉ camera chính**, sau đó bật từng camera phụ để biết chi phí tăng riêng.

| Ca thử | Thiết lập | Điều phải đạt |
| --- | --- | --- |
| A | Chỉ gameplay camera | Baseline FPS/frame time, CPU/GPU/memory được ghi. |
| B | Bật minimap 256² | Map đúng layer/hướng, không xuất hiện feedback loop. |
| C | Minimap 512² rồi 1024² | Chất lượng và GPU/memory tăng có thể giải thích, không vượt budget. |
| D | Camera an ninh → màn hình trong thế giới | Đúng góc nhìn, không quay vào màn hình của chính nó. |
| E | Mở/đóng inventory preview 20 lần | Không còn RenderTexture/runtime Prefab dư hoặc resource giữ sai owner. |
| F | Unload/reload Scene chứa camera phụ | UI không giữ tham chiếu camera/RT đã bị hủy; feed được gắn lại đúng. |
| G | Split-screen hai camera | Đúng hai viewport, mỗi Player nhìn đúng vùng, UI/gamepad phù hợp. |
| H | UI Overlay và World Space | Camera feed chỉ bắt nội dung đúng mô hình Canvas, không kỳ vọng sai. |
| I | 30/60/120 FPS thực tế | Thời gian camera phụ, thời gian frame, target refresh theo thiết kế. |
| J | Màn hình 16:9, 4:3 và mobile dọc | RawImage không kéo giãn sai, aspect/FOV/anchors hợp lý. |
| K | Render pipeline/graphics API của build đích | Texture format và shader hiển thị đúng, không bị thiếu pass. |
| L | Thiết bị yếu, nhiệt cao | Frame time/peak memory không vượt ngân sách dự án; có cấu hình chất lượng thấp. |

Một **ngân sách minh họa** cho game 60 FPS là giữ tổng frame time dưới khoảng 16,67 ms ở phần lớn frame và giới hạn GPU memory cho camera phụ theo tài nguyên thiết bị. Đây là mục tiêu do dự án tự đặt, **không** phải bảo đảm của Unity. Với mobile, cần đo các điều kiện nhiệt, OS và graphics API thực tế thay vì kết luận từ Editor.

### Quy trình đo A/B thực hành

1. Chạy baseline **camera chính**, ghi median/P95 frame time, CPU/GPU, bộ nhớ native/graphics theo cùng một công cụ.
2. Bật đúng **một** camera phụ, ghi chênh lệch so baseline.
3. Đổi riêng độ phân giải RT, color format, MSAA/shadows/post-process; không đổi tất cả cùng lúc.
4. Chụp snapshot Memory Profiler trước/sau khi mở và đóng feed; lặp nhiều lần để phân biệt allocator cache với tài nguyên bị giữ sai.
5. Xác minh hình ảnh trên build thiết bị đích, không dùng Profiler/editor preview làm bằng chứng duy nhất cho màu sắc và độ ổn định.

Đối với việc đo VRAM, **con số màu RGBA8 lý thuyết không phải tổng footprint GPU**. Render pipeline có thể dùng buffer trung gian và depth/MSAA riêng. Hãy so với số liệu GPU được thiết bị/công cụ hỗ trợ, và phân biệt reserved memory với tài nguyên thực sự đang được dùng.

## 12. Bài tập: minimap và màn hình giám sát trên mobile

Một game Unity 3D dùng **URP** có:

- Camera gameplay full-screen, hiển thị người chơi và môi trường.
- Minimap ở góc UI kích thước hiển thị `256 × 256`, cần nhìn xuống mặt phẳng XZ.
- Hai màn hình camera an ninh đặt trong level, mỗi màn hình hiển thị một hành lang khác nhau.
- Inventory preview chỉ cần hoạt động khi mở menu.
- Thiết bị đích RAM hạn chế, mục tiêu **30 FPS**.

**Yêu cầu:**

1. Chọn nơi dùng URP **Base/Overlay stack**, nơi cần **camera độc lập → RenderTexture**, và giải thích khác biệt quyền sở hữu đầu ra.
2. Đề xuất kích thước RT cho minimap và hai camera an ninh. Tính riêng **color buffer RGBA8 tối thiểu** ở độ phân giải đã chọn.
3. Dựng hierarchy Camera/GameObject, culling mask và Canvas để camera minimap không quay thấy màn hình an ninh hoặc HUD overlay.
4. Nêu cách quản lý feed inventory khi mở/đóng, chuyển Scene và khi người dùng thay độ phân giải.
5. Tạo ít nhất sáu ca thử có memory/CPU/GPU, một ca màn hình đen, một ca camera quay vào TV và một ca unload/reload.
6. Nếu GPU time vượt ngân sách 30 FPS khi cả bốn camera phụ hoạt động, hãy liệt kê ba thay đổi có thể thử **từng bước** và cách đo tác dụng.

### Tự đối chiếu

- Minimap và hai camera giám sát cần **texture độc lập** để xuất ra RawImage hoặc Material; việc chỉ thêm Overlay Camera vào stack gameplay không tự tạo ra ba output độc lập.
- Ví dụ chọn minimap `256²` (color ~0,25 MiB), mỗi camera giám sát `512²` (~1,00 MiB), tổng ba color buffer RGBA8 tối thiểu khoảng **2,25 MiB**. Chưa bao gồm depth, MSAA, buffer trung gian và inventory preview; các số này chỉ là ước lượng.
- Culling mask của camera minimap chỉ gồm `MapWorld`/`MapIcons`; camera an ninh nên loại Layer `MonitorScreen` để tránh tự quay lại texture. HUD Overlay thường không nằm trong kết quả camera phụ.
- Khi inventory đóng, ngừng nhu cầu render, gỡ UI/material reference và giải phóng texture runtime của feed sau khi hết người dùng. Khi đổi Scene, cần bind camera/target của instance mới.
- Mỗi phép thử chỉ thay một yếu tố, ví dụ giảm RT từ 512² xuống 256², tắt shadows/post-processing của camera phụ hoặc giảm nhịp cập nhật feed theo cơ chế pipeline hỗ trợ; đo frame time và memory trước/sau.

## 13. Checklist tích hợp

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Mỗi camera có mục đích và đầu ra rõ không? | Biết camera nào vẽ trực tiếp, camera nào vẽ vào RT, camera nào là Overlay. |
| Có đúng renderer/pipeline không? | Không dùng cấu hình Built-in như thể nó là URP/HDRP. |
| Layer, clipping, clear, UI có đúng không? | Không mất đối tượng, không render HUD ngoài ý muốn hoặc feedback loop. |
| RenderTexture có owner và thời điểm giải phóng không? | Không giữ target/material/UI reference sau khi cần dọn. |
| Độ phân giải/color/depth/MSAA có được cân nhắc không? | Có ước lượng color buffer và đo GPU/memory thực trên thiết bị. |
| Nhiều Scene/Prefab có làm hỏng binding không? | Camera/RT được gắn theo instance và dọn khi unload. |
| Có kiểm thử cả hình ảnh lẫn hiệu năng chưa? | Đã dùng Frame Debugger/Profiler trên build, so baseline và camera phụ. |

**Ghi nhớ:** nhiều camera là một **quyết định về cách dựng hình và phân phối đầu ra**, không chỉ thêm vài Component. Hãy chọn đúng giữa **stacking, viewport và RenderTexture**, tổ chức camera theo Layer, xác định chủ sở hữu và vòng đời texture, rồi đo thật trên thiết bị đích. Một minimap hay camera an ninh có giá trị khi nó giúp người chơi quan sát tốt hơn **mà không vô tình chiếm ngân sách GPU và bộ nhớ của toàn bộ game**.
