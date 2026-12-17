# Xử lý transparency, alpha clipping và thứ tự hiển thị trong Unity

## 1. Tình huống và mục tiêu

Trong game Unity, cửa kính cần nhìn xuyên qua được, lá cây phải có viền theo kênh alpha của texture, hiệu ứng khói phải nằm trước hoặc sau nhân vật đúng lúc, còn các sprite 2D phải chồng lớp hợp lý. Chỉ đổi alpha của một màu từ 1 xuống 0,5 **không đủ** để giải quyết mọi trường hợp: kết quả còn phụ thuộc shader, **Surface Type**, depth buffer, render queue, cách sort và render pipeline.

Bài thuộc chương **Vật liệu và shader** của module **GAME_UNITY**. Nội dung gắn với quy trình xây scene, đặt GameObject/prefab, tạo Material, viết C# trên MonoBehaviour, kiểm tra GPU và tối ưu cho thiết bị đích.

Sau bài học, bạn có thể:

- Phân biệt **Opaque**, **Transparent/alpha blending** và **Alpha Clipping**.
- Hiểu ý nghĩa **Render Queue**, **ZWrite**, **ZTest**, **Blend**, **Cull** và tại sao vật trong suốt dễ bị sai thứ tự.
- Thiết lập vật liệu **URP Lit** và **Shader Graph** cho kính, lá cây, khói hoặc hiệu ứng biến mất.
- Biết khi nào dùng **Sorting Layer/Order in Layer**, **SortingGroup** thay vì chỉ tăng render queue.
- Điều khiển alpha trong runtime mà không vô tình sửa shared Material asset.
- Chẩn đoán vật liệu hồng, viền đen, vật thể tự che sai, mặt trong biến mất, nhấp nháy và overdraw bằng **Frame Debugger** và **Profiler**.

**Phạm vi:** Các thao tác Inspector ưu tiên **Unity 6 + Universal Render Pipeline (URP)**. Built-in Render Pipeline và HDRP có những chế độ/tên thiết lập khác; không áp shader hoặc vật liệu của một pipeline vào pipeline khác mà chưa chuyển đổi.

## 2. Opaque, Transparent và Alpha Clipping khác nhau thế nào?

### 2.1. Opaque — bề mặt đặc

Material **Opaque** thường được vẽ trong nhóm hình học đặc, sử dụng **depth test** và **ghi depth** để những bề mặt gần camera che bề mặt xa hơn. Ví dụ: tường đá, sàn, thùng gỗ đặc. Alpha trong Base Color **không tự biến vật liệu Opaque thành kính**.

### 2.2. Transparent — trộn màu với nền

Với **alpha blending kiểu straight alpha** thông thường, màu kết quả một lớp được tính gần như:

\[
C_{\text{out}} = \alpha C_{\text{source}}+(1-\alpha)C_{\text{background}}
\]

Trong đó `α` nằm trong khoảng 0–1; `α=0` hoàn toàn trong suốt, `α=1` hoàn toàn đặc. Công thức trên diễn giải cho **màu RGB của một lượt phối trộn**, giả định không xét chi tiết HDR/linear–gamma, alpha tích lũy hay blend state khác.

Ví dụ một lớp **đỏ (1,0,0)** alpha **0,25** trên nền **xanh dương (0,0,1)**:

\[
C_{\text{out}} = 0{,}25(1,0,0)+0{,}75(0,0,1)
=(0{,}25,0,0{,}75).
\]

Nếu trộn **đỏ 50% rồi xanh 50%** trên nền đen, kết quả là **(0,25; 0; 0,5)**; nếu đảo thứ tự, là **(0,5; 0; 0,25)**. **Thứ tự vẽ ảnh hưởng màu sau cùng**. Đây là gốc rễ của nhiều lỗi kính và khói chồng nhau.

Unity/URP còn hỗ trợ các kiểu **Premultiply**, **Additive** và **Multiply** cho vật liệu trong suốt:

| Blending | Ý nghĩa trực quan | Tình huống thường gặp |
| --- | --- | --- |
| **Alpha** | Trộn source với nền theo độ trong suốt | Kính nhuộm màu, nhân vật fade, khói mềm |
| **Premultiply** | RGB được biểu diễn/điều chỉnh theo alpha trước blend | Một số trường hợp trong suốt có highlights/đường viền |
| **Additive** | Cộng màu sáng vào ảnh phía sau | Lửa, phép thuật, chớp sáng |
| **Multiply** | Nhân màu source với nền để làm tối/nhuộm | Hiệu ứng bóng hoặc decal đặc thù |

Chọn blend mode cần đồng nhất với **dữ liệu texture** và **shader**. Không giả định Additive mô phỏng kính hay Premultiply sẽ luôn chữa mọi viền đen.

### 2.3. Alpha Clipping — chỉ giữ hoặc loại pixel

**Alpha Clipping** (còn gọi **alpha test/cutout**) so sánh alpha của pixel với ngưỡng:

\[
\text{visible}=
\begin{cases}
0,&\alpha < \text{threshold}\\
1,&\alpha \geq \text{threshold}
\end{cases}
\]

Với threshold **0,5**, pixel alpha **0,3** bị loại; pixel alpha **0,8** được giữ **như phần đặc** nếu Material là **Opaque + Alpha Clipping**, không trở thành kính mờ 80%. Cách này phù hợp **lá cây, hàng rào lưới, giấy cắt hình, tóc dạng thẻ (hair cards)** khi muốn biên dạng cắt sắc.

```text
Nguồn texture alpha:  0.0 ── 0.3 ── 0.49 │ 0.5 ── 0.8 ── 1.0
                                       │
Alpha Clip threshold = 0.5:
                        LOẠI PIXEL     │     GIỮ PIXEL

Alpha blending:
                       MỜ TĂNG DẦN TỪ 0 ĐẾN 1
```

**Quan trọng:** URP có thể cho phép **Transparent + Alpha Clipping** đồng thời: clip loại các pixel dưới ngưỡng, còn pixel được giữ **vẫn có thể blend**. Khi muốn cutout đi vào đường xử lý opaque/depth thông thường, hãy chọn **Surface Type = Opaque và bật Alpha Clipping**.

### 2.4. Bảng quyết định nhanh

| Vật liệu | Cấu hình khởi đầu | Đổi lại |
| --- | --- | --- |
| Tường, đá, kim loại đặc | Opaque, không clip | Depth ổn định, thường ít overdraw hơn |
| Lá cây/thẻ tóc có viền rõ | Opaque + Alpha Clipping | Dễ tạo răng cưa ở mép nhỏ; cần kiểm thử bóng đổ |
| Kính nhuộm màu, màn chắn mềm | Transparent + Alpha Blend | Phụ thuộc thứ tự render, thường không ghi depth |
| Khói, bụi và VFX mềm | Transparent; Alpha/Additive tùy thiết kế | Overdraw lớn, giao nhau dễ sai |
| Sprite pixel art | Sprite shader phù hợp + Sorting Layer | Có thể dùng texture alpha, nhưng phụ thuộc pipeline 2D |
| HUD uGUI fade | `CanvasGroup.alpha` hoặc `Graphic.color.a` | UI có hệ sorting/raycast riêng, không phải MeshRenderer thông thường |

## 3. Depth buffer và Render Queue quyết định điều gì?

### 3.1. ZWrite, ZTest, Blend và Cull

| Trạng thái | Vai trò | Hệ quả nếu dùng sai |
| --- | --- | --- |
| **ZWrite On/Off** | Có ghi độ sâu pixel mới vào depth buffer không? | Transparent ghi depth có thể che oan lớp kính/khói vẽ sau |
| **ZTest LEqual** (thường gặp) | Pixel chỉ được vẽ nếu depth đủ gần so với độ sâu hiện có | Vật sau tường không vẽ dù color alpha = 0,5 |
| **Blend SrcAlpha OneMinusSrcAlpha** | Quy tắc trộn straight alpha | Khác premultiplied alpha, cần texture và state nhất quán |
| **Cull Back/Front/Off** | Loại mặt tam giác theo hướng nhìn | Mặt sau lá hoặc mặt trong kính biến mất nếu cull sai |
| **Render Queue** | Chọn nhóm và thứ tự cơ bản giữa các material | Không giải được mọi thứ tự tam giác giao nhau |

Với các shader phổ biến, **Opaque thường ZWrite On**, còn **Transparent thường ZWrite Off** nhưng vẫn **ZTest** với depth của môi trường. Đây là cấu hình mặc định phổ biến, **không phải luật cứng**: Shader Graph hay shader tùy chỉnh có thể override depth state.

Nếu tường Opaque ghi depth trước, một tấm kính Transparent nằm **sau tường** vẫn có thể không xuất hiện: depth test loại pixel khuất. **Transparent không có nghĩa được nhìn xuyên qua mọi vật phía trước**.

### 3.2. Các queue chuẩn

| Queue | Giá trị chuẩn | Công dụng |
| --- | ---: | --- |
| Background | 1000 | Đối tượng nền đặc biệt |
| Geometry | 2000 | Hình học Opaque |
| AlphaTest | 2450 | Hình học dạng cutout/alpha-tested |
| Transparent | 3000 | Kính, khói, particle alpha-blended |
| Overlay | 4000 | Một số hiệu ứng phủ, không đồng nghĩa UI Overlay Canvas |

Thông thường nhóm **Opaque được sort gần → xa** để tận dụng depth/early-Z; nhóm **Transparent được sort xa → gần** để phép blend cho kết quả hợp lý. Các giá trị và quy tắc có thể bị ảnh hưởng bởi pipeline, render pass, render queue override và sorting settings. Mốc **2500/2501** thường dùng để phân ranh vùng sort opaque/transparent theo queue.

`Material.renderQueue` cho biết queue đang dùng của Material; ShaderLab `Tags { "Queue" = "Transparent" }` hoặc thuộc tính **Render Queue / Sorting Priority** trên Material có thể tác động thứ tự. Không tăng queue sang 4000 chỉ để “chữa” một vật liệu giao nhau: điều đó có thể khiến nó xuất hiện không đúng trước các lớp khác.

### 3.3. Vì sao Transparent thường khó hơn Opaque?

Depth buffer giải quyết pixel nào **gần nhất**, phù hợp với bề mặt đặc. Với kính, GPU cần **giữ màu của nhiều lớp** và blend theo đúng thứ tự. Khi shader không ghi depth, hệ thống thường sắp xếp theo **Renderer/object**, không thể bảo đảm thứ tự chính xác cho **từng tam giác của hai mesh cắt nhau**.

```text
Camera ───► [Tấm kính A] ── [Tấm kính B] ──► Nền
             \  tại một vùng A nằm sau B  /
              \  nhưng ở vùng khác A nằm trước B

Một thứ tự draw A→B hoặc B→A không thể đúng ở mọi pixel.
```

Đổi `sortingOrder`/queue có thể sửa **một cặp đối tượng tách rời** nhưng không đủ cho hai mặt kính **giao cắt hoặc tự chồng lên nhau**. Cần cân nhắc tách mesh, thay thiết kế vật liệu, depth prepass, shader đặc biệt hoặc kỹ thuật **Order-Independent Transparency (OIT)** nếu chất lượng yêu cầu cao và thiết bị hỗ trợ.

## 4. Thiết lập URP Lit trong Inspector

Để học theo một scene cụ thể, tạo ba Material:

- `MAT_Wall_Opaque` — tường.
- `MAT_Leaf_Clipped` — tấm lá dùng texture RGBA.
- `MAT_Glass_Transparent` — kính nhuộm màu.

Chọn Shader `Universal Render Pipeline/Lit` cho từng Material (tên hiển thị có thể khác theo package). Trong **Surface Options**:

| Material | Surface Type | Alpha Clipping | Blending | Tác dụng dự kiến |
| --- | --- | --- | --- | --- |
| Wall | Opaque | Off | Không áp dụng | Bề mặt đặc |
| Leaf | Opaque | On; Threshold = 0,5 | Không áp dụng | Chỉ giữ vùng alpha đủ lớn |
| Glass | Transparent | Off | Alpha | Nhìn màu nền xuyên qua |

Với **Leaf**, dùng texture có alpha (hoặc alpha từ màu đầu vào), và kiểm tra `Alpha Clipping Threshold` bằng các mốc **0,2 / 0,5 / 0,8**. Ngưỡng cao làm diện tích lá nhỏ đi; ngưỡng thấp có thể giữ cả vùng viền alpha thấp.

Với **Glass**, chỉnh alpha của **Base Color** hoặc input liên quan (ví dụ 0,35), xác nhận shader đang là **Transparent**. Nếu chỉ đổi `Color.a` mà Material vẫn là Opaque thì không có fade blend như mong muốn.

### 4.1. Mặt trước, mặt sau và bóng đổ

URP Lit có **Render Face**: Front, Back hoặc Both. Lá mỏng được nhìn từ hai phía thường cần Both, nhưng điều này có thể tăng chi phí rasterization; chọn theo mô hình thực. Nếu mesh có normals không đúng, bật Both không sửa được ánh sáng/normal một cách tự động.

**Alpha Clip và shadow:** cutout có thể tạo bóng theo hình lá nếu shader có pass shadow phù hợp và Renderer bật Cast Shadows. Transparent alpha blending **không tự bảo đảm tạo bóng bán trong suốt chính xác**; tính năng shadow của transparent phụ thuộc shader, pipeline và render feature. Kiểm thử dưới ánh sáng thực của scene.

### 4.2. Kính hai lớp và Sorting Priority

Đặt hai Quad trong suốt cắt nhau; quay camera quanh chúng. Trong URP Lit, bạn có thể thử **Sorting Priority** hoặc **Render Queue override** tùy Inspector/phiên bản, nhưng cần hiểu:

1. Thay đổi priority chỉ tác động thứ tự đối tượng/queue, **không giải quyết chia theo pixel**.
2. Priority đủ lớn có thể kéo kính vào/ra khỏi thứ tự mong muốn với particle, nước, VFX.
3. Nếu cả hai kính có queue và khoảng cách tương đương, thứ tự có thể thay đổi khi camera di chuyển.

Ưu tiên **thiết kế lại geometry** hoặc chọn hiệu ứng không cần hai lớp alpha-blended giao nhau trước khi tạo shader phức tạp.

## 5. Shader Graph: kiểm soát Alpha và Alpha Clip Threshold

Với URP, **Shader Graph** là cách trực quan để tạo hiệu ứng và kiểm soát trạng thái. Ví dụ tạo shader lá có cạnh cắt:

1. Trong Project window, tạo **Shader Graph → URP → Lit Shader Graph** (tên menu tùy phiên bản).
2. Mở graph; trong **Graph Inspector** đặt **Surface Type = Opaque** và bật **Alpha Clipping**.
3. Tạo Texture2D property (ví dụ `_MainTex`) và node **Sample Texture 2D**; nối RGB đến **Base Color**, alpha đến **Alpha** của Fragment.
4. Tạo Float property `_Cutoff` trong khoảng 0–1, giá trị mặc định `0.5`; nối vào **Alpha Clip Threshold**.
5. Lưu graph, tạo Material từ graph và gán texture RGBA của lá.
6. Đặt Quad lá cạnh tường Opaque, thử thay ngưỡng cắt. Bật shadow pass/cast shadow theo shader và pipeline, kiểm tra bóng trên sàn.

Khi đổi sang **Surface Type = Transparent**, Shader Graph có các lựa chọn **Blending Mode** và, tùy phiên bản, **Override Depth/Depth Write/Depth Test**. Nếu vừa Transparent vừa bật Alpha Clipping, clip vẫn loại pixel dưới ngưỡng, còn phần được giữ có thể tiếp tục blend.

### 5.1. Công thức node xử lý alpha minh họa

Giả sử texture chứa `alphaTex` và có một tham số `_Opacity`:

\[
\alpha_{\text{final}}=\operatorname{Saturate}(
\alpha_{\text{tex}}\times \_Opacity).
\]

Đối với kính mờ `_Opacity = 0.4`, alpha cuối giảm theo độ phủ texture. Đối với cutout, alpha cuối được đưa vào **Alpha**, còn threshold được đưa vào **Alpha Clip Threshold**. Để tránh mờ bị răng cưa, có thể nghiên cứu **dithering** hoặc **alpha-to-coverage** với MSAA nếu pipeline/shader/hardware hỗ trợ; các kỹ thuật đó có đánh đổi về nhiễu, chất lượng bóng và hiệu năng.

### 5.2. Vì sao không copy shader Built-in sang URP?

ShaderLab `Tags`, pass `LightMode`, hệ ánh sáng và các include HLSL khác nhau giữa các pipeline. Shader `Standard` của Built-in có **Rendering Mode = Opaque/Cutout/Fade/Transparent**, nhưng không thay thế trực tiếp `Universal Render Pipeline/Lit`. Với HDRP, shader Lit lại có các tùy chọn transparency/depth/sorting riêng. Nếu vật liệu chuyển pipeline bị hồng hoặc render sai, hãy kiểm tra **shader compatibility** và dùng công cụ chuyển đổi đúng pipeline thay vì chỉ sửa màu alpha.

## 6. Thứ tự hiển thị 2D: Sorting Layer không phải Render Queue

`SpriteRenderer`, `TilemapRenderer` và `SortingGroup` thường có hai thông số:

- **Sorting Layer:** lớp lớn như `Background`, `Characters`, `Foreground`.
- **Order in Layer:** thứ tự trong lớp đó. Trong trường hợp sprite thông thường, **giá trị lớn hơn được ưu tiên vẽ về phía trước**.

Ví dụ:

| Đối tượng | Sorting Layer | Order in Layer |
| --- | --- | ---: |
| Nền núi | Background | 0 |
| Tilemap nền | Characters | -10 |
| Player | Characters | 0 |
| Hiệu ứng đánh trúng | Characters | 20 |
| Tán cây ở tiền cảnh | Foreground | 0 |

Các giá trị trên là **quy ước minh họa**, không phải layer Unity tạo sẵn. Tạo Sorting Layer trong **Project Settings → Tags and Layers → Sorting Layers**. Đừng nhầm chúng với **GameObject Layer** được `Camera.cullingMask` dùng.

### 6.1. Khi hai sprite có Sorting Layer/Order giống nhau

Unity còn xét render queue, khoảng cách tới camera, Transparency Sort Mode, Sprite Sort Point và các tiêu chí khác; không dựa vào thứ tự GameObject trong Hierarchy. Nếu vật thể cần sắp theo chân trong game top-down/isometric, dùng **pivot/sort point ở chân** và chính sách sorting theo Y phù hợp.

Đối với nhân vật ghép nhiều bộ phận, `SortingGroup` có thể giữ tay sau, thân và vũ khí của **mỗi prefab** là một nhóm sắp xếp tương đối với prefab khác. Nếu không, hai prefab chồng nhau có thể bị xen kẽ từng SpriteRenderer.

### 6.2. Ví dụ C#: sorting theo độ cao chân trong top-down

Gắn `SpriteYSortOrder.cs` lên root có `SortingGroup`. Sort point đặt tại chân nhân vật:

```csharp
using UnityEngine;
using UnityEngine.Rendering;

namespace MiniRunner.Rendering
{
    [RequireComponent(typeof(SortingGroup))]
    public sealed class SpriteYSortOrder : MonoBehaviour
    {
        [SerializeField] private Transform _feet;
        [SerializeField, Min(1f)] private float _unitsToOrder = 100f;

        private SortingGroup _group;

        private void Awake()
        {
            _group = GetComponent<SortingGroup>();
        }

        private void LateUpdate()
        {
            float y = _feet != null
                ? _feet.position.y : transform.position.y;

            // Y thấp hơn => order lớn hơn, nhìn ở phía trước.
            int order = -Mathf.RoundToInt(y * _unitsToOrder);
            _group.sortingOrder = Mathf.Clamp(order, -32768, 32767);
        }
    }
}
```

**Điều kiện:** các prefab so sánh nên thuộc cùng Sorting Layer và camera/sprite pipeline đã được cấu hình đúng để Y thể hiện “gần mắt người xem hơn”. Không dùng công thức này cho platformer nhìn ngang nơi các nhân vật không cần sort theo vị trí Y; cũng không sửa `transform.position.z` chỉ để chữa một lỗi Order in Layer nếu đã có hệ sorting riêng.

## 7. Transparent 3D bị sai thứ tự: xử lý có nguyên tắc

### 7.1. Những nguyên nhân dễ gặp

| Triệu chứng | Vì sao xảy ra? | Phương án |
| --- | --- | --- |
| Hai tấm kính cắt nhau vẽ sai khi quay camera | Sort theo Renderer, không theo từng tam giác/pixel | Tách geometry, giảm chồng lớp hoặc kỹ thuật OIT chuyên biệt |
| Một mesh kính tự che mặt trước bằng mặt sau | Các mặt nằm trong cùng một draw call, không sort từng triangle | Tách mặt trước/sau, cân nhắc depth prepass hoặc thiết kế mesh |
| Cỏ với alpha blend bị loạn thứ tự | Nhiều quad transparent chồng lên nhau | Dùng **Opaque + Alpha Clip** nếu thiết kế chấp nhận mép cắt |
| Khói đi xuyên tường hoặc cắt cạnh quá gắt | Depth test đúng nhưng không có soft particles / depth fade | Dùng soft particles/depth fade nếu pipeline hỗ trợ |
| Sprite và particle đảo thứ tự | Sorting Layer/Order, Render Queue, distance mode không nhất quán | Kiểm tra cả Renderer, Material và Camera sorting |
| Trong suốt nhưng không thấy mặt sau | Backface culling còn bật | Render Face Both nếu thực sự cần vẽ cả hai phía |
| Bật ZWrite On cho kính rồi lớp sau biến mất | Kính đã ghi depth che pixel transparent phía sau | Trở về depth policy phù hợp; cân nhắc depth prepass có chủ đích |
| Thay queue mà lỗi vẫn còn | Lỗi do **intersecting transparent geometry** | Không thể sửa hoàn toàn bằng queue của toàn Renderer |

### 7.2. Trình tự xử lý cho một vật trong suốt

1. **Xác nhận shader và pipeline:** URP Lit/Shader Graph phù hợp, Surface Type là Transparent, Blend đúng.
2. **Xác nhận dữ liệu alpha:** kiểm tra texture import, Base Color alpha và các tham số Opacity.
3. **Xác nhận culling:** Camera Culling Mask, Render Face và Renderer enabled; cần thấy đúng mặt trước/sau.
4. **Xác nhận depth:** vật bị tường Opaque che là bình thường nếu ở phía sau; nếu cần soft intersection, dùng depth fade.
5. **Xác nhận queue và sort:** xem Material.renderQueue, Sorting Layer/Order (nếu có), camera transparency sorting.
6. **Xem Frame Debugger:** kiểm tra draw call thực và thứ tự đối tượng. Chỉ sau đó mới thử queue offset hoặc chỉnh mesh.

Không lấy “Always On Top” làm hướng giải mặc định. ZTest Always hoặc Queue Overlay có thể làm kính/khói xuyên tường một cách sai gameplay; nó phù hợp cho một vài hiệu ứng x-ray, **không phải transparency thông thường**.

### 7.3. Kính vật lý, alpha và bóng đổ

Một cửa kính vật lý vẫn có thể có `BoxCollider` và cản nhân vật, dù material là Transparent. Ngược lại, lá clip bỏ pixel nhưng **Collider không bị cắt theo alpha texture**; Physics vẫn dùng hình học Collider. Nếu muốn đạn xuyên đúng “lỗ” của lưới, phải tạo collider hoặc logic hit thích hợp, không hy vọng `Alpha Clip Threshold` thay đổi hình dạng Collider.

## 8. C# runtime: fade một mesh mà không sửa Material dùng chung

Ví dụ một cửa kính mờ đi khi camera bị cản. **Quan trọng:** Material phải được đặt **Transparent + Alpha Blend trong Inspector trước**; chỉ đổi `_BaseColor.a` trên material Opaque không tự thay đổi render state.

### 8.1. Tạo instance Material có owner rõ

File `RuntimeTransparentFade.cs` dưới đây dành cho một `Renderer` dùng **một material** với shader URP Lit có thuộc tính `_BaseColor`. Nó tạo material instance một lần rồi hủy khi đối tượng bị hủy; không thay shared asset của prefab khác.

```csharp
using System.Collections;
using UnityEngine;

namespace MiniRunner.Rendering
{
    public sealed class RuntimeTransparentFade : MonoBehaviour
    {
        [SerializeField, Min(0.01f)]
        private float _duration = 0.35f;
        [SerializeField, Range(0f, 1f)]
        private float _hiddenAlpha = 0.15f;

        private static readonly int BaseColorId =
            Shader.PropertyToID("_BaseColor");

        private Renderer _renderer;
        private Material _original;
        private Material _instance;
        private Coroutine _fade;
        private Color _baseColor;
        private float _currentAlpha;

        private void Awake()
        {
            _renderer = GetComponent<Renderer>();
            if (_renderer == null)
            {
                Debug.LogWarning("Thiếu MeshRenderer/SkinnedMeshRenderer.", this);
                enabled = false;
                return;
            }

            _original = _renderer.sharedMaterial;

            if (_original == null ||
                !_original.HasProperty(BaseColorId))
            {
                Debug.LogWarning(
                    "Thiếu material hoặc _BaseColor.", this);
                enabled = false;
                return;
            }

            // Chỉ gán cho Renderer này; không sửa asset gốc.
            _instance = new Material(_original);
            _renderer.sharedMaterial = _instance;

            _baseColor = _instance.GetColor(BaseColorId);
            _currentAlpha = _baseColor.a;
        }

        public void FadeOut()
        {
            StartFade(_hiddenAlpha);
        }

        public void FadeIn()
        {
            StartFade(_baseColor.a);
        }

        private void StartFade(float target)
        {
            if (!isActiveAndEnabled || _instance == null)
                return;

            if (_fade != null)
                StopCoroutine(_fade);

            _fade = StartCoroutine(FadeTo(target));
        }

        private IEnumerator FadeTo(float target)
        {
            float begin = _currentAlpha;
            float elapsed = 0f;

            while (elapsed < _duration)
            {
                elapsed += Time.unscaledDeltaTime;
                float t = Mathf.Clamp01(elapsed / _duration);
                ApplyAlpha(Mathf.Lerp(begin, target, t));
                yield return null;
            }

            ApplyAlpha(target);
            _fade = null;
        }

        private void ApplyAlpha(float alpha)
        {
            if (_instance == null) return;

            _currentAlpha = Mathf.Clamp01(alpha);
            Color color = _baseColor;
            color.a = _currentAlpha;
            _instance.SetColor(BaseColorId, color);
        }

        private void OnDisable()
        {
            if (_fade != null)
            {
                StopCoroutine(_fade);
                _fade = null;
            }
        }

        private void OnDestroy()
        {
            if (_renderer != null &&
                _renderer.sharedMaterial == _instance)
                _renderer.sharedMaterial = _original;

            if (_instance != null)
                Destroy(_instance);
        }
    }
}
```

Gọi `FadeOut()` khi camera cần nhìn xuyên vật cản và `FadeIn()` khi hết cản. Dùng `Time.unscaledDeltaTime` để hoạt ảnh tiếp tục ngay cả khi gameplay pause; nếu hiệu ứng phải dừng theo `Time.timeScale`, đổi thành `Time.deltaTime`.

**Các giới hạn cần giữ rõ:**

- Ví dụ này quản lý **một material slot** và tạo **một runtime material** cho mỗi Renderer được gắn script. Với nhiều submesh/material slot, cần quản lý từng slot bằng `sharedMaterials` và ownership tương ứng.
- Dù tạo instance giúp tránh sửa asset chung, số lượng material instance lớn có thể tăng bộ nhớ và cản một số kiểu batching. Với hàng trăm/khoảng nghìn đối tượng fade, cần chiến lược dùng chung/giới hạn số material variant và profile.
- `MaterialPropertyBlock` có thể điều chỉnh `_BaseColor` trên từng Renderer mà không tạo Material instance, nhưng **trong URP/HDRP nó làm Renderer không phù hợp SRP Batcher**. Không mặc định đó luôn là cách tối ưu nhất trên URP; phải đo.
- Đổi `_BaseColor` **không biến shader Opaque thành Transparent**. Tránh sửa `_Surface`/keywords/render queue bằng script một cách rời rạc vì trạng thái shader, variant, depth và Material Inspector có thể không đồng bộ.
- Khi disable giữa fade, coroutine dừng và material giữ alpha hiện tại. Nếu cần reset khi object pool tái sử dụng, thêm phương thức reset theo policy pool thay vì phụ thuộc `Awake` chạy lại.

### 8.2. UI và SpriteRenderer có con đường đơn giản hơn

Với **SpriteRenderer**, có thể đổi `spriteRenderer.color.a` khi shader sprite hỗ trợ alpha; thứ tự vẫn do Sorting Layer/Order quyết định. Với **uGUI Image**, đổi `Image.color.a` hoặc `CanvasGroup.alpha` để fade nhiều UI con cùng lúc.

```csharp
// Đặt trong một phương thức của UI controller có CanvasGroup group.
group.alpha = 0.25f;
group.interactable = false;
group.blocksRaycasts = false;
```

**UI vẫn có thể chặn input dù nhìn trong suốt** nếu `blocksRaycasts` và các Raycast Target còn bật theo cấu hình. Alpha của UI không thay collider thế giới và không tự giải quyết thứ tự transparent mesh trong scene 3D.

## 9. C# chẩn đoán Material và Renderer chỉ đọc

Thay vì đổi queue ngẫu nhiên, hãy xem các giá trị thật đang dùng. Gắn `MaterialRenderAudit.cs` lên một GameObject chứa `MeshRenderer` hoặc `SkinnedMeshRenderer`:

```csharp
using UnityEngine;

namespace MiniRunner.Rendering
{
    public sealed class MaterialRenderAudit : MonoBehaviour
    {
        [ContextMenu("Audit Material Render State")]
        public void Audit()
        {
            Renderer renderer = GetComponent<Renderer>();
            if (renderer == null)
            {
                Debug.LogWarning("GameObject không có Renderer.", this);
                return;
            }

            Material[] materials = renderer.sharedMaterials;

            for (int i = 0; i < materials.Length; i++)
            {
                Material mat = materials[i];
                if (mat == null) continue;

                string renderType = mat.GetTag(
                    "RenderType", false, "(none)");

                string surfaceInfo = mat.HasProperty("_Surface")
                    ? mat.GetFloat("_Surface").ToString("F0")
                    : "(shader-specific)";

                string alphaClipInfo = mat.HasProperty("_AlphaClip")
                    ? mat.GetFloat("_AlphaClip").ToString("F0")
                    : "(shader-specific)";

                Debug.Log(
                    $"Slot={i}, Shader={mat.shader.name}, " +
                    $"Queue={mat.renderQueue}, " +
                    $"RenderType={renderType}, " +
                    $"_Surface={surfaceInfo}, " +
                    $"_AlphaClip={alphaClipInfo}, " +
                    $"Sorting={renderer.sortingLayerName}/" +
                    $"{renderer.sortingOrder}", this);
            }
        }
    }
}
```

`_Surface` và `_AlphaClip` là **thuộc tính triển khai của một số shader URP**, không phải API chung của mọi shader. Giá trị số từ audit phải được đối chiếu với **Inspector/shader đang dùng**; chúng không mô tả toàn bộ Blend, ZWrite, ZTest hay các shader pass khác.

`sharedMaterials` chỉ được **đọc** trong script này. Nếu bạn sửa `renderer.sharedMaterial.SetColor(...)`, bạn có thể thay màu của **asset được dùng chung** ở nhiều prefab. Nếu dùng `renderer.material`, Unity có thể tạo bản sao material khi truy cập; cách đó cần cleanup và kiểm tra batching. Audit chỉ đọc để tránh các tác động ngoài ý muốn.

## 10. Debug bằng Frame Debugger và Rendering Debugger

**Quy trình tái hiện:** tạo một tường Opaque, một Quad lá có alpha cutout và hai Quad kính Transparent cắt nhau. Di chuyển camera qua lại. Ghi lại hiện tượng rồi mới chỉnh vật liệu.

1. Mở **Window → Analysis → Frame Debugger** (vị trí menu tùy phiên bản), nhấn **Enable** và chọn frame tương ứng.
2. Xem nhóm render pass: opaque, cutout/alpha-tested, transparent, post-process và UI theo pipeline.
3. Chọn draw call của kính; kiểm tra **render queue, material/shader, depth test/write, blend state** và thứ tự draw được hiển thị.
4. Quan sát kính A/B khi camera đổi góc: thứ tự object thay đổi có tương ứng lỗi màu không?
5. Tắt vật liệu kính, bật riêng từng Quad; so sánh với trường hợp cả hai chồng nhau.
6. Với URP, dùng **Rendering Debugger**/debug mode phù hợp để quan sát overdraw, depth hoặc rendering settings nếu phiên bản có.
7. Dùng **Profiler** để đo GPU time, draw calls, SetPass, SRP Batcher, overdraw và các chi phí liên quan trên **build/thiết bị đích**; Editor không phản ánh đầy đủ performance cuối cùng.

**Một draw call có thể chứa nhiều triangle** nhưng Frame Debugger không tự giải quyết thứ tự *bên trong* mesh. Nếu bạn cần thứ tự per-pixel chính xác, đó là bài toán thuật toán transparency chứ không phải thiếu một thao tác sort trong Inspector.

### 10.1. Khi vật liệu hồng/mất shader

Material hồng (magenta) thường chỉ ra shader bị thiếu/không tương thích hoặc lỗi biên dịch, **không đơn thuần do alpha = 0**. Kiểm tra Console, shader variants, gói URP/HDRP và pipeline asset. Nếu đổi Built-in sang URP, cần chuyển vật liệu/shader đúng cách; không sửa Render Queue để chữa shader không compile.

## 11. Hiệu năng và chất lượng hình ảnh

| Kỹ thuật | Chi phí/rủi ro | Lời khuyên |
| --- | --- | --- |
| **Opaque + depth** | Thường tận dụng early-Z và batch phù hợp | Ưu tiên khi không cần nhìn xuyên qua |
| **Alpha Clipping** | Pixel bị discard, viền có thể alias, ảnh hưởng shadow/batching | Dùng cho lá/lưới; kiểm tra MSAA, shadow và góc xa |
| **Alpha Blend** | Có overdraw; transparent objects thường khó sort | Giảm số lớp chồng, kích thước particle, vùng phủ màn hình |
| **Transparent Render Face Both** | Hai mặt có thể tăng số pixel được vẽ | Chỉ bật với mesh thật sự cần cả hai mặt |
| **Depth prepass/custom pass** | Thêm lượt vẽ/depth complexity | Chỉ áp khi có artifact cụ thể và đã profile |
| **Material instance per object** | Thêm memory/material variation | Dùng có kiểm soát, hủy runtime instance khi hết vòng đời |
| **MaterialPropertyBlock trên URP** | Mất tương thích SRP Batcher đối với renderer dùng block | Benchmark thực tế; tránh sử dụng tràn lan |
| **Dithering/alpha-to-coverage** | Nhiễu, phụ thuộc AA/pipeline và shadow | Thử trên GPU, MSAA và độ phân giải đích |

**Overdraw** là việc nhiều fragment đóng góp hoặc xử lý trên cùng vùng pixel. Ba lớp khói toàn màn hình có thể tốn GPU đáng kể dù scene có ít GameObject. Khi thử tối ưu, đo **GPU frame time** thay vì chỉ tổng số GameObject hoặc CPU FPS.

Đừng chuyển mọi leaf texture thành Transparent để “làm viền đẹp”; đây có thể là quyết định đắt trên mobile. Với đám cỏ dày đặc, clip + shader được tối ưu có thể phù hợp hơn, nhưng cần quan sát aliasing và shadow ở khoảng cách xa.

## 12. Thực hành: MiniRunner — lá cây, cửa kính và khói

**Scene `TransparencyLab`:** dùng Unity 6 + URP. Tạo một `Plane` làm sàn, `Cube` tường Opaque, một `Quad` lá có texture RGBA, hai `Quad` kính cắt nhau và Particle System khói. Đặt Camera nhìn qua kính về phía lá/tường.

### 12.1. Thực hiện

1. Tạo ba Material `MAT_Wall`, `MAT_Leaf`, `MAT_Glass` theo mục 4. Gán đúng cho các mesh. Xác nhận tường Opaque, lá Opaque + Alpha Clipping threshold 0,5 và kính Transparent + Alpha Blend alpha 0,4.
2. Với lá, thử threshold `0.2`, `0.5`, `0.8`. Quan sát diện tích còn lại và bóng đổ nếu có; chụp lại ba kết quả.
3. Đặt kính A và B cắt nhau, xoay camera quanh. Ghi lại khi nào thứ tự blend sai; thử đổi Sorting Priority/Render Queue nhỏ và giải thích **giới hạn** của cách sửa.
4. Thử Render Face Front/Both cho Quad; phân biệt mất mặt sau do culling với lỗi alpha hoặc thứ tự.
5. Tạo Shader Graph lá: Texture2D → Base Color/Alpha; Float `_Cutoff` → Alpha Clip Threshold. So sánh với URP Lit Alpha Clipping.
6. Gắn `RuntimeTransparentFade` lên **một** Quad kính, gọi `FadeOut` rồi `FadeIn` từ Button/debug controller. Đảm bảo Material nguồn vẫn giữ màu/alpha như trước và không ảnh hưởng Quad kính khác.
7. Gắn `MaterialRenderAudit` và kiểm tra queue/material/shader trước–sau thay đổi; dùng Frame Debugger để quan sát thứ tự draw.
8. Với một nhóm SpriteRenderer nhỏ, tạo Sorting Layer `Background`/`Characters`/`Foreground`; thử `SpriteYSortOrder` trên prefab có SortingGroup. Đừng dùng kết quả 2D này để giải thích hai mặt kính 3D giao nhau.
9. Tạo `CanvasGroup` cho một bảng HUD. Đặt alpha = 0 và kiểm tra có còn chặn raycast UI không; thay đổi `blocksRaycasts`/`interactable` theo chính sách.
10. Bật nhiều particle khói, đo GPU trên thiết bị đích. Thay đổi số lớp và kích thước particle để xem ảnh hưởng overdraw.

### 12.2. Ma trận kiểm thử

| Ca | Thay đổi | Kết quả mong đợi |
| --- | --- | --- |
| A | Wall Opaque, Base Color alpha = 0,2 | Không tự thành kính do shader vẫn Opaque |
| B | Glass Transparent alpha = 0,4 | Có thể thấy nền qua kính |
| C | Leaf Opaque + Clip threshold = 0,5 | Pixel alpha 0,3 bị loại; 0,8 được giữ như phần đặc |
| D | Hai tấm kính giao nhau, quay camera | Có thể xuất hiện artifact sort dù tăng queue |
| E | Glass nằm sau tường Opaque | Depth test thường ngăn phần kính khuất tường |
| F | Bật Render Face Both cho lá | Có thể thấy mặt sau lá, nhưng cần đo GPU |
| G | Bật ZWrite cho vật liệu Transparent | Có nguy cơ che oan các transparent layer vẽ sau |
| H | Đặt Order in Layer của sprite lên 20 | Sprite ưu tiên trước sprite cùng Sorting Layer có order thấp hơn |
| I | UI CanvasGroup alpha = 0 nhưng blocksRaycasts vẫn true | UI có thể chặn tương tác dù không nhìn thấy |
| J | Dùng script fade trên một kính | Một Renderer đổi alpha; shared material của kính khác giữ nguyên |
| K | Tăng số particle lớp chồng lên nhau | GPU overdraw/frame time có thể tăng |

### 12.3. Bài tập suy luận và tính toán

**Đề:** Một cửa kính có màu đỏ `(1,0,0)`, alpha `0,25`, nằm trước nền xanh `(0,0,1)`; một lá cây dùng alpha clipping threshold `0,5`, có hai pixel alpha `0,3` và `0,8`. Hai tấm kính A/B chồng nhau và có thể đổi thứ tự khi camera xoay.

1. Tính màu kính khi blend theo straight alpha lên nền xanh. Vì sao đổi sang Additive không cho cùng kết quả?
2. Pixel nào của lá bị loại khi dùng **Opaque + Alpha Clipping**? Pixel còn lại có “mờ 80%” không?
3. Nếu một tấm kính có `renderQueue = 3000` và tấm khác `3001`, có bảo đảm hai tấm kính đang **cắt nhau** luôn blend đúng không?
4. Trong scene có hai SpriteRenderer cùng Sorting Layer, Order `-2` và `15`. Sprite nào thường ở trước? `Camera.cullingMask` có xét Sorting Layer không?
5. Khi kính vẫn hiện qua tường Opaque do shader `ZTest Always`, bạn sẽ sửa gì trước? Tại sao chỉ sửa alpha không chữa đúng?
6. Với 1.000 Renderer đều fade riêng trong URP, hãy so sánh đổi `Renderer.material`, dùng `MaterialPropertyBlock` và thiết kế chung theo data/pipeline. Chỉ ra trade-off về memory, SRP Batcher và draw calls.

**Tự đối chiếu:**

- Alpha blend: `0,25 × (1,0,0) + 0,75 × (0,0,1) = (0,25,0,0,75)`, trong giả định màu tuyến tính. Additive cộng năng lượng màu theo blend state khác nên không giống.
- Pixel `0,3` bị loại; `0,8` được giữ và **vẽ như phần đặc** với Opaque + Clip, không tự trở thành kính alpha 0,8.
- `3000` và `3001` có thể ép thứ tự draw **theo vật thể/material**, nhưng không sắp xếp được đúng mọi pixel của hai mesh giao nhau.
- Order `15` được ưu tiên vẽ trước phía người xem so với `-2` (với sprite sort thông thường); Camera Culling Mask lọc **GameObject Layer**, không phải Sorting Layer.
- ZTest Always bỏ kiểm tra độ sâu cần thiết; nên trả về depth test phù hợp như **LEqual** trước khi điều chỉnh màu trong suốt.
- Material instance tăng bộ nhớ/batching variability; MaterialPropertyBlock không tạo material instance nhưng loại renderer khỏi SRP Batcher trong URP; giải pháp production cần thiết kế shader/data và benchmark.

## 13. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Hạ alpha của Material nhưng không trong suốt | Surface Type vẫn Opaque | Chuyển sang Transparent và chọn Blend Mode phù hợp |
| Lá cây có viền vuông/đen | Texture alpha/import hoặc shader alpha sai; blending premultiply mismatch | Kiểm tra texture RGB ở vùng alpha thấp, alpha channel và blend |
| Rìa cỏ bị răng cưa | Alpha clip ngưỡng cứng, texture/LOD nhỏ | Điều chỉnh threshold, mipmaps/AA, xem dithering hoặc alpha-to-coverage |
| Hai kính giao nhau sai thứ tự | Sort theo Renderer, không theo triangle/pixel | Chỉnh geometry/giải pháp transparency, không chỉ queue |
| Vật Transparent bị ẩn sau tường | Depth test với tường Opaque | Đây thường là đúng; chỉ đổi với hiệu ứng x-ray có chủ đích |
| Các lớp khói phía sau mất không hợp lý | Transparent shader đang ghi depth | Kiểm tra ZWrite/Depth Override và thứ tự draw |
| Mặt sau lá mất | Backface culling | Render Face Both nếu cần, kiểm tra normals |
| Material bị hồng sau chuyển URP | Shader Built-in không tương thích hoặc compile lỗi | Chuyển shader/material theo pipeline, xem Console |
| UI mờ nhưng vẫn chặn click | CanvasGroup.blocksRaycasts hoặc Graphic Raycast Target còn bật | Điều chỉnh interaction độc lập alpha |
| Đổi Sorting Layer không chữa kính 3D | Sorting Layer giải quyết 2D và một số Renderer, không thể sort mesh giao nhau | Chẩn đoán depth/queue/geometry qua Frame Debugger |
| C# fade một object khiến nhiều object cùng đổi | Script sửa `sharedMaterial` hoặc asset dùng chung | Tạo material instance theo owner, cleanup; hoặc thiết kế override được kiểm soát |
| Nhiều transparent VFX khiến GPU chậm | Overdraw và blend nhiều lớp trên cùng pixel | Giảm kích thước/vùng phủ/số lớp, profile trên thiết bị |

## 14. Kết luận và tài liệu Unity

Hãy chọn kỹ thuật theo **đặc tính bề mặt**, không chọn chỉ vì muốn “ẩn hiện vật thể”:

1. **Opaque:** bề mặt đặc, ghi và dùng depth để che khuất ổn định.
2. **Opaque + Alpha Clipping:** bề mặt có lỗ/viền cắt, giữ hoặc loại pixel theo threshold; có thể viết depth cho vùng còn lại.
3. **Transparent + Alpha Blend:** bề mặt mờ/kính/khói, yêu cầu xử lý depth, Render Queue và sort. Khi mesh trong suốt giao nhau, không có một queue offset đơn giản chữa được mọi pixel.

Trong 2D, ưu tiên **Sorting Layer / Order in Layer / SortingGroup** cho bố cục Sprite; với UI, dùng **Canvas** và interaction riêng. Khi kết quả sai, kiểm tra **shader → alpha → depth → queue/sort → geometry**, rồi đo trên GPU bằng Frame Debugger/Profiler trước khi viết shader tùy chỉnh.

### Tài liệu Unity chính thức

- [Unity 6 — URP Lit material Inspector: Surface Type, Blending, Alpha Clipping](https://docs.unity.com/en-us/engine/6000.0/manual/materials-and-shaders/built-in/shaders-in-universalrp/reference/lit-shader)
- [Unity 6 — URP Lit Shader Graph settings](https://docs.unity.com/en-us/engine/6000.7/manual/materials-and-shaders/built-in/shaders-in-universalrp/prebuilt-shader-graphs-urp/lit)
- [Unity 6 — Render queues and sorting behaviors](https://docs.unity.com/en-us/engine/6000.7/manual/cameras/built-in-rendering-order)
- [Unity 6 — RenderQueue.Transparent API](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/rendering/renderqueue/transparent)
- [Unity 6 — SortingCriteria API](https://docs.unity.com/en-us/engine/6000.6/script-reference/unityengine/rendering/sortingcriteria)
- [Unity 6 — 2D rendering order](https://docs.unity.com/en-us/engine/6000.6/manual/unity2d/sprite/sort-sprites/sort-sprites)
- [Unity 6 — Renderer.sortingOrder](https://docs.unity.com/en-us/engine/6000.6/script-reference/unityengine/renderer/sortingorder)
- [Unity 6 — SRP Batcher and MaterialPropertyBlock](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/graphics-performance-profiling/in-urp/reduce-draw-calls-urp/srpbatcher/srpbatcher-materials)
- [Unity 6 — Set shader render queue and pipeline tags](https://docs.unity.com/en-us/engine/6000.0/manual/materials-and-shaders/shaders/writing-custom/shader-writing/writing-shader-tags/introduction)
