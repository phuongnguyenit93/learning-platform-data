# Quản lý bóng đổ, khoảng cách và độ phân giải trong Unity

Một nhân vật đứng cách camera 10 m có bóng đổ sắc nét, nhưng khi chạy thêm 20 m bóng biến mất; một cảnh nội thất có nhiều đèn trông đẹp trong Editor nhưng tụt FPS trên điện thoại; hoặc tăng độ phân giải shadow map mà bóng vẫn răng cưa và xuất hiện vệt đen trên mặt đất. Những hiện tượng này liên quan đến **loại nguồn sáng, phạm vi tạo bóng, kích thước shadow map, số lần render shadow casters và kỹ thuật lọc bóng** – không chỉ một thanh trượt “Shadow Quality”.

Bài thuộc chương **Ánh sáng** của module **GAME_UNITY**: xây dựng scene, GameObject và prefab, viết hành vi C#/MonoBehaviour, phối hợp vật lý, hình ảnh, âm thanh và quản lý tài nguyên, rồi đo hiệu năng trên thiết bị phát hành. Mục tiêu là thiết kế bóng đổ **đủ rõ để người chơi đọc không gian và nhận biết vật cản**, nhưng không vượt ngân sách CPU, GPU và bộ nhớ.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **ánh sáng** với **bóng đổ**, bóng realtime với baked/mixed.
2. Hiểu **shadow distance** khác **Light.range**, camera far clip và khoảng cách LOD.
3. Chọn số **shadow cascades**, ranh giới cascade và khoảng cách bóng cho Directional Light.
4. Giải thích **shadow map resolution**, shadow atlas, độ nét theo texel và chi phí bộ nhớ.
5. Điều chỉnh **Bias**, **Normal Bias**, Near Plane và Shadow Strength để giảm acne, peter-panning và rò sáng.
6. Chọn đối tượng cast/receive shadow và Light Layer/culling phù hợp theo pipeline.
7. Thiết kế **quality tiers**, kiểm soát bóng của đèn trang trí qua C# và quản lý vòng đời.
8. Đánh giá đúng cấu hình **Built-in/URP/HDRP** theo phiên bản, không suy nhầm API.
9. Dùng Profiler/Frame Debugger và bản build thiết bị đích để kiểm chứng chất lượng và chi phí.

## 2. Một bóng realtime được tạo như thế nào?

Với kỹ thuật **shadow mapping**, Unity render những bề mặt chắn sáng (*shadow casters*) từ góc nhìn của nguồn sáng vào một **depth texture – shadow map**. Khi tô bóng một điểm trên vật nhận sáng (*receiver*), shader so độ sâu của điểm đó với dữ liệu shadow map để quyết định có bị che ánh sáng không.

~~~mermaid
flowchart LR
    L[Light + shadow settings] --> C[Render shadow casters]
    C --> M[Shadow map / Atlas]
    M --> S[Shadow sampling + filtering]
    R[Receiver surface] --> S
    S --> O[Pixel sáng hoặc nằm trong bóng]
~~~

Có ít nhất **hai nhóm chi phí**:

- **Tạo shadow maps:** CPU gửi draw calls, GPU render caster geometry; phụ thuộc số đèn, số cascade, số caster và vật liệu/shader passes.
- **Lấy mẫu khi render scene:** shader tra shadow maps, lọc hard/soft, blend cascade; phụ thuộc số pixel nhận ánh sáng, số đèn ảnh hưởng và kiểu lọc.

Một shadow map có độ phân giải lớn hơn **không tự giảm số draw calls của caster**; nó tăng số texel và có thể tăng chi phí rasterization/bandwidth. Ngược lại, tắt bóng của nhiều point lights có thể giảm cả việc tạo map lẫn số lần lấy mẫu.

### Cast và receive là hai vai trò

- **Cast Shadows:** Renderer có thể chắn sáng và ghi vào shadow map.
- **Receive Shadows:** vật liệu/renderer có thể nhận thông tin bóng từ nguồn sáng.
- Một MeshRenderer có thể **chỉ cast**, **chỉ receive**, **cả hai** hoặc **không cái nào**, tùy thiết lập và pipeline.

Ví dụ một biển quảng cáo không cần tạo bóng phức tạp, nhưng mặt đường dưới nó vẫn cần nhận bóng của nhân vật. Không nên tắt Receive Shadows của cả sàn chỉ để giảm chi phí từ một vật trang trí.

## 3. Realtime, Baked và Mixed: chọn theo tính động

| Chế độ | Điểm mạnh | Giới hạn | Dùng khi |
| --- | --- | --- | --- |
| **Realtime** | Bóng cập nhật khi light/caster di chuyển | Chi phí shadow map theo frame/việc cập nhật | Nhân vật, cửa động, đèn pin |
| **Baked** | Bóng/chiếu sáng tĩnh lưu vào lightmap hoặc dữ liệu bake | Không tự phản ánh caster tĩnh đã di chuyển | Nhà cửa, nền, vật thể môi trường tĩnh |
| **Mixed** | Kết hợp phần tĩnh được bake với phần động realtime | Phức tạp hơn; quy tắc phụ thuộc pipeline, lighting mode | Level có kiến trúc tĩnh và nhân vật động |

**Ví dụ:** trong một ngôi làng có nhiều ngôi nhà đứng yên, bake phần ánh sáng/bóng của kiến trúc có thể tiết kiệm hơn bắt mọi tòa nhà cast realtime từ mọi nguồn sáng. Nhưng Player chạy dưới đèn vẫn cần cơ chế bóng hoặc occlusion động phù hợp.

Không phải cứ đặt `Light.mode = Mixed` thì Unity tự bake lại dữ liệu khi runtime. Phải có lightmap/lighting data được tạo trong workflow build, static contribution phù hợp và chế độ mixed lighting tương thích pipeline/phiên bản.

### Baked không đồng nghĩa hoàn toàn miễn phí

Baked lightmaps sử dụng bộ nhớ texture, bandwidth và thời gian tải; nhiều lightmap độ phân giải quá cao vẫn có thể gây áp lực trên mobile. Đổi một phần shadow realtime sang baked phải đo **runtime memory và asset size** bên cạnh GPU time.

## 4. Ba phạm vi dễ nhầm: Light Range, Shadow Distance và Camera Far Clip

| Tham số | Điều nó chủ yếu kiểm soát | Không đồng nghĩa |
| --- | --- | --- |
| **Light.range** của Point/Spot | Bán kính/tầm ảnh hưởng ánh sáng cục bộ | Khoảng cách camera thấy bóng của mọi đèn |
| **Shadow Distance / Max Shadow Distance** | Phạm vi tính bóng realtime theo góc nhìn camera hoặc cấu hình pipeline | Tầm sáng của Point/Spot Light |
| **Camera.farClipPlane** | Mặt phẳng cắt xa của camera khi render scene | Chính sách LOD hay chất lượng bóng |
| **LOD / Culling Distance** | Lưới/đối tượng nào còn được render và ở mức chi tiết nào | Độ phân giải shadow map |

**Directional Light** biểu diễn nguồn sáng ở rất xa, không có một `range` hữu hạn giống Point/Spot. Với ánh sáng mặt trời, **Shadow Distance** quyết định khu vực gần camera cần bóng realtime. Vì thế nhà ở xa có thể còn được chiếu sáng nhưng **không còn bóng động** sau giới hạn bóng.

Với Point/Spot Light, **Light.range** giới hạn vùng đèn có ảnh hưởng. Nếu một đèn chỉ sáng 8 m, đặt shadow distance của camera 80 m **không làm đèn sáng tới 80 m**; vùng nhận bóng vẫn phụ thuộc phạm vi chiếu sáng, phạm vi caster và khả năng renderer.

### Khoảng cách bóng chọn theo gameplay

- Game platformer cần đọc **vị trí chân và mép vực**: ưu tiên bóng rõ quanh Player.
- Game stealth cần nhận biết **vùng sáng/tối của đèn**: các đèn có gameplay significance phải có bóng đáng tin cậy trong tầm hoạt động.
- Game open world: shadow distance xa hơn nhưng phải đi kèm cascade, LOD và ngân sách caster.
- Mobile puzzle: có thể dùng **contact/blob shadow** giả lập cho một số vật thay vì realtime shadow map độ phân giải cao.

**Đừng kéo Shadow Distance quá xa chỉ vì muốn thấy bóng của một chiếc cây ở cuối bản đồ.** Một khoảng cách lớn khiến shadow texels bị trải rộng, tăng số caster cần xét và có thể làm bóng **mờ/răng cưa hơn** nếu không tăng chất lượng tương ứng.

## 5. Cascaded Shadow Maps cho Directional Light

Với Directional Light, một shadow map duy nhất phải phục vụ diện tích lớn từ gần tới xa, nên phần sát camera dễ thiếu chi tiết. **Cascaded Shadow Maps (CSM)** chia phạm vi nhìn thành các dải khoảng cách, mỗi dải dùng shadow projection riêng.

~~~text
Camera
  |-- Cascade 0 --|-- Cascade 1 --|------ Cascade 2 ------|
  gần, cần nét     trung bình        xa, ít chi tiết hơn
                          Shadow Distance
~~~

Ví dụ **minh họa** với Shadow Distance 60 m:

| Dải | Phạm vi minh họa | Mục đích |
| --- | --- | --- |
| Cascade gần | 0–10 m | Bóng chân và đồ vật gần Player |
| Cascade giữa | 10–28 m | Đối tượng trong khoảng tương tác |
| Cascade xa | 28–60 m | Bóng khối lớn ở trung và xa cảnh |

Các ranh giới này là **ví dụ thiết kế**, không phải tỷ lệ split mặc định của Unity. Tỷ lệ cascade, số cascade và thuật toán culling phụ thuộc render pipeline/phiên bản.

### Cascade count và cascade splits

- **Ít cascade**: ít lượt render shadow depth hơn, giảm overhead nhưng bóng gần có thể thiếu chi tiết khi phạm vi lớn.
- **Nhiều cascade**: phân bổ shadow texels tốt hơn theo khoảng cách, nhưng tăng số lần render caster và quản lý atlas.
- **Split quá rộng ở dải gần**: Player đứng sát camera vẫn thấy bóng bậc thang.
- **Split quá hẹp ở dải gần**: bóng sắc gần camera nhưng nhanh giảm chất lượng khi tiến ra xa.
- **Chuyển cascade**: có thể thấy đường ranh hoặc chuyển độ nét; thử cascade blending nếu pipeline hỗ trợ và kiểm tra chi phí.

**Không có quy tắc “luôn dùng 4 cascades”.** Mobile yếu có thể bắt đầu với 1–2, PC/console có thể thử 2–4 hoặc cấu hình khác theo pipeline. Đo shadow caster passes và chất lượng thật ở khoảng cách người chơi thường sử dụng.

## 6. Độ phân giải shadow map và texel density

Một shadow map \(N \times N\) có \(N^2\) texels. Khi tăng chiều từ **1024 lên 2048**, số texels tăng **4 lần**, không phải 2 lần:

\[
1024^2 = 1\,048\,576,\qquad
2048^2 = 4\,194\,304.
\]

Tăng lên 4096 so với 2048 cũng tăng số texels 4 lần. Điều đó **không có nghĩa mọi chi phí GPU chính xác tăng 4 lần**: còn format depth, atlas packing, caster count, shadow passes, cache, filtering và GPU architecture.

### Vì sao độ nét còn phụ thuộc vùng bao phủ?

Giả sử một phép chiếu shadow trực giao lý tưởng có cạnh vùng bao phủ \(W\) mét và dùng map độ phân giải \(N\):

\[
\text{Kích thước texel xấp xỉ} = \frac{W}{N}
\quad \text{mét/texel}.
\]

Nếu \(W=40\) m và \(N=2048\), kích thước minh họa khoảng **0,0195 m/texel**, tức gần **2 cm/texel**. Nếu mở vùng thành 80 m mà giữ 2048, kích thước xấp xỉ **4 cm/texel**; chi tiết bóng gần có thể giảm.

**Đây là mô hình lý tưởng hóa**, không phải công thức đọc trực tiếp từ thanh Shadow Distance trong Unity. Với cascades, shadow atlas, perspective, camera rotation, cascade split và padding, diện tích chiếu thực có thể khác đáng kể.

### Shadow atlas

Một số pipeline đặt bản đồ bóng của nhiều đèn/cascade vào một **shadow atlas**. Kích thước atlas đặt giới hạn dung lượng phân bổ:

- Atlas lớn hơn có thể cho phép nhiều shadow maps hoặc maps có độ phân giải cao.
- Nhiều đèn spot/point có thể tranh diện tích atlas; hệ thống có thể **giảm độ phân giải tile** theo số lượng và cấu hình.
- **Point Light** thường cần nhiều hướng (thường là sáu mặt cubemap), nên có thể đắt hơn Spot Light với một shadow view.
- Một shadow resolution per-light đặt quá cao không bảo đảm mọi đèn đồng thời giữ được độ phân giải đó nếu atlas/renderer giới hạn.

**Quy tắc:** kiểm tra cả **resolution của shadow map/atlas** lẫn **diện tích hình học bao phủ trên màn hình**. Đừng tăng atlas từ 2048 lên 4096 trước khi biết bóng xấu vì thiếu texel hay vì bias/cascade/normal/shader.

## 7. Hard và Soft Shadows: chất lượng đổi lấy số lần lấy mẫu

**Hard Shadows** thường có ranh bóng sắc; **Soft Shadows** tạo rìa mềm bằng các phép lọc shadow map (ví dụ các biến thể PCF/PCSS hoặc kỹ thuật khác theo pipeline).

| Yếu tố | Tác động thị giác | Chi phí cần đo |
| --- | --- | --- |
| Hard shadow | Rìa sắc, có thể răng cưa khi thiếu texel | Ít taps/filtering hơn trong nhiều cấu hình |
| Soft shadow | Rìa mềm, bớt aliasing, trông tự nhiên hơn | Thường tăng số lần lấy mẫu shadow/chi phí shader |
| Shadow resolution cao | Chi tiết rìa tăng khi texel density hợp lý | Bộ nhớ, bandwidth, shadow map fill |
| Shadow distance lớn | Bóng động tồn tại xa hơn | Diện tích caster/cascade lớn, độ nét có thể giảm |

**Bóng mềm không giống bóng độ phân giải thấp.** Nếu tăng độ mềm quá mức để che aliasing, hình ảnh có thể như bị nhòe và mất thông tin tiếp xúc. Trong game cần đọc chân nhân vật hoặc vật phẩm trên mặt đất, có thể ưu tiên bóng rõ ở gần và mềm vừa phải.

Một `Light` có thuộc tính `shadows = LightShadows.Soft` không đảm bảo soft filtering được bật nếu **pipeline asset/device** đang giới hạn hoặc không hỗ trợ tính năng đó. Kiểm tra thực tế trên build.

## 8. Bias, Normal Bias và Near Plane: sửa lỗi bóng đúng nguyên nhân

Shadow mapping phải so sánh depth từ hai góc nhìn khác nhau. Sai số số học, độ phân giải hoặc mô hình bề mặt có thể tạo artefacts.

| Lỗi | Biểu hiện | Hướng xử lý ban đầu |
| --- | --- | --- |
| **Shadow acne** | Các vệt sọc/chấm đen lốm đốm trên chính mặt được chiếu | Tăng bias vừa đủ, kiểm tra normals/quality |
| **Peter-panning** | Bóng tách khỏi chân hoặc vật thể trông lơ lửng | Giảm bias quá lớn; xem texel density |
| **Light leaking** | Ánh sáng xuyên qua tường mỏng hoặc góc không kín | Kiểm tra mesh/caster, bias, normal bias |
| **Cascade seam** | Ranh giới độ nét/độ tối theo khoảng cách | Xem split, cascade blending nếu hỗ trợ |
| **Shimmering** | Bóng rung khi camera di chuyển nhẹ | CSM stabilization, texel snapping/quality, camera jitter |
| **Low-res jaggies** | Rìa bóng có bậc thang lớn | Tăng texel density ở vùng quan trọng |

### Bias

**Depth Bias** dịch phép so/độ sâu để giảm self-shadow artifacts. **Quá thấp** dễ acne; **quá cao** dễ làm bóng mất tiếp xúc. Điều chỉnh trên một scene thử với mặt nghiêng, sàn, chân nhân vật và tường mỏng.

### Normal Bias

Normal Bias dùng hướng pháp tuyến bề mặt trong phép tính bóng. Giá trị quá cao có thể gây **rụng bóng ở mép, ánh sáng rò qua tường mỏng hoặc silhouette sai**. Đừng tăng đồng thời Bias và Normal Bias một cách mù quáng; sửa từng tham số rồi so ảnh.

### Near Plane của Shadow Camera

Một số Light/renderer cho phép điều chỉnh **shadow near plane** hoặc tham số tương tự. Cấu hình near plane và clipping không phù hợp có thể làm caster bị cắt hoặc giảm độ chính xác. Không nhầm shadow near plane với `Camera.nearClipPlane` của camera gameplay.

**Không nên dùng bias như cách bù cho mesh sai.** Nếu tường chỉ có một mặt, collider/geometry không kín hoặc renderer bị tắt Cast Shadows, tăng độ phân giải/bias sẽ không sửa đúng gốc vấn đề.

## 9. Caster, Receiver, Layers, LOD và vật thể nhỏ

Mọi object có MeshRenderer/SkinnedMeshRenderer phù hợp đều có thể tạo chi phí shadow caster. Một prefab nhiều mesh nhỏ có thể làm nhiều shadow draw calls dù trên màn hình nó chỉ chiếm ít pixel.

### Các quyết định giảm chi phí

1. **Tắt Cast Shadows** cho vật trang trí không cần bóng riêng (cỏ/đồ vật vụn/hạt particle theo thiết kế).
2. Giữ Cast Shadows cho **vật ảnh hưởng gameplay**: Player, vật chắn tầm nhìn, cánh cửa cần thể hiện trạng thái, landmark quan trọng.
3. Dùng **LOD Group** và caster meshes đơn giản hơn ở xa nếu pipeline/setting hỗ trợ; cần kiểm tra bóng không bật/tắt đột ngột khi chuyển LOD.
4. Dùng baked occlusion/shadow cho kiến trúc tĩnh thay vì tái render mọi thứ bằng realtime.
5. Giảm **số nguồn sáng có bóng** thay vì chỉ giảm độ phân giải mỗi đèn.
6. Cân nhắc **shadow caster proxies** đơn giản cho cây/đạo cụ phức tạp, nhưng kiểm tra bóng proxy có tương ứng hình dáng chính.
7. Tránh đèn point trong từng vật nhỏ cùng bật shadow khi camera không nhìn hoặc người chơi quá xa.

### Layers và phạm vi cast shadow

- `Light.cullingMask` ảnh hưởng lớp object mà ánh sáng render/chiếu tới theo quy tắc Unity và pipeline; không coi nó là cơ chế lọc mọi shadow caster ở mọi renderer.
- **Light Layers/Rendering Layers** trong URP/HDRP có thể giới hạn quan hệ giữa Light và Renderer, nhưng khả năng và tên UI thay đổi theo package version.
- `Renderer.shadowCastingMode` có thể chọn Off/On/TwoSided/ShadowsOnly theo renderer và loại shader/mesh; cần kiểm tra kết quả từng trường hợp.

**Đừng đặt cả scene vào một layer chỉ để tắt bóng.** Nên tách đối tượng theo gameplay/art và quan hệ với các Light cụ thể, tránh làm sai physics collision matrix hoặc culling camera do dùng chung một layer cho quá nhiều mục đích.

## 10. Khoảng xa: phối hợp baked lighting, Shadowmask và realtime shadows

Khi shadow distance kết thúc, bóng realtime thường ngừng hoặc được giảm theo cơ chế renderer. Điều đó không nhất thiết nghĩa vật thể ở xa không còn tối dưới mái nhà: **baked lighting, lightmaps hoặc shadowmask** có thể tiếp tục biểu diễn phần bóng tĩnh.

### Ví dụ ngoài trời

- **Gần Player:** realtime directional shadow cho nhân vật, vật động và tương tác quan trọng.
- **Trung cảnh:** cascades giữ silhouette của nhà/cây tương đối rõ nếu còn trong shadow distance.
- **Xa:** bóng của môi trường tĩnh dựa vào bake, ambient occlusion hoặc giải pháp LOD phù hợp.
- **Rất xa:** terrain texture/lighting art có thể biểu diễn khối sáng tối, không cần mọi cây cast shadow realtime.

### Mixed + Shadowmask

Với **Mixed Lighting**, các chế độ như Shadowmask và Distance Shadowmask (khi pipeline và phiên bản hỗ trợ) có thể dùng dữ liệu baked occlusion/shadows của static objects để duy trì cảm giác bóng ngoài khoảng realtime. Nhưng:

- Không tự bảo đảm **mọi vật động** tiếp tục cast bóng ở xa.
- Phụ thuộc cách bake, Renderer/Light Mode, Lighting Settings và pipeline.
- Bóng gần/xa có thể khác sắc độ hoặc hiện seam; phải test quá trình chuyển trên camera di chuyển.
- Ánh sáng baked không cập nhật cùng animation mở cửa hay đèn di chuyển như realtime.

**Kết luận:** giảm shadow distance có thể tiết kiệm đáng kể nếu phần xa đã có dữ liệu ánh sáng tĩnh tốt. Không cần buộc shadow realtime phủ toàn bộ địa hình chỉ để tránh một vùng tối bị mất từ bản bake chưa hoàn chỉnh.

## 11. Cấu hình theo Built-in, URP và HDRP

Tên trường và nơi đặt setting thay đổi theo render pipeline và phiên bản. Không chép nguyên cấu hình từ một ảnh tutorial thuộc phiên bản khác.

| Nội dung | Built-in Render Pipeline | URP | HDRP |
| --- | --- | --- | --- |
| Khoảng cách bóng | Thường qua **Quality Settings / Shadow Distance**, API `QualitySettings.shadowDistance` | **URP Asset / Shadows / Max Distance** theo phiên bản, quality asset có thể override | **Volume/HD Shadow Settings** và pipeline/quality settings theo version |
| Cascades | Quality Settings và Directional Light | URP Asset cascades/splits | HDRP Volume/config directional shadow quality |
| Shadow map/atlas | Quality Shadow Resolution, per-light overrides | Main Light shadow map, Additional Lights shadow atlas/tier | Directional/Punctual shadow atlases và quality tiers riêng |
| Soft shadows | Quality/Light settings | URP Asset + Light settings theo version | HDRP quality/light filtering theo version |
| Contact/micro shadows | Các kỹ thuật thay thế tùy setup | Tính năng/Renderer Feature tùy bản URP | HDRP có kỹ thuật contact/micro shadow theo cấu hình |
| Debug | Frame Debugger, Profiler | Frame Debugger, URP debug tools theo version | HDRP Rendering Debugger/Profiler |

### Built-in

`QualitySettings.shadowDistance` có thể được dùng để chỉnh giới hạn bóng realtime trong Built-in. `QualitySettings.shadowCascades` và các quality shadow parameters có thể liên quan tới cascaded shadows. Tuy nhiên, **chỉnh QualitySettings trong C# không bảo đảm thay đúng Max Shadow Distance của URP/HDRP**, vì SRP quản lý shadow settings theo pipeline asset hoặc volume của chính nó.

### URP

Với **Universal Renderer** trong URP, cần xem:
- URP Asset đang active theo **Graphics/Quality**.
- Main Light Shadows và Shadow Resolution.
- Additional Lights, Additional Lights Shadows và atlas resolution/quality tier.
- Max Shadow Distance, Cascade Count/Splits và Soft Shadows.
- Các light với shadows enabled và shadow resolution settings của phiên bản.
- Rendering Path (Forward, Forward+ hoặc Deferred) vì một số tính năng/performance tương tác với path.

**Độ phân giải từng Additional Light có thể bị giới hạn bởi atlas**, không phải chỉ giá trị gán trong Light Inspector. Nếu các point/spot lights cạnh tranh atlas, hãy dùng Frame Debugger/profiling để biết việc render thực tế.

### HDRP

HDRP thường có hệ quality/shadow atlas và **HD Shadow Settings Volume** riêng. Những kỹ thuật như contact shadows, micro shadows hoặc ray-traced shadows cần xét hardware, graphics API và HDRP version. Đừng coi giá trị bóng của URP Asset là một API chỉnh được trực tiếp trên HDRP.

**Quy tắc version:** ghi chính xác Editor, pipeline package, Renderer Data, graphics API và thiết bị; nếu một setting không có ở bản đang dùng, ghi nhận giới hạn và chọn phương án tương ứng.

## 12. Điều chỉnh bóng theo người chơi ở runtime

Một cách tối ưu thực dụng là **giữ bóng của đèn gameplay**, nhưng chỉ cho các **đèn trang trí Point/Spot** cast realtime khi Player ở gần. Script dưới đây bật/tắt `Light.shadows` cho **danh sách đèn do component sở hữu**, kiểm tra mỗi 0,25 giây và dùng hai ngưỡng khác nhau để tránh bật/tắt liên tục ở ranh giới.

### DecorativeShadowBudget.cs

~~~csharp
using UnityEngine;

public sealed class DecorativeShadowBudget : MonoBehaviour
{
    [SerializeField] private Transform player;
    [SerializeField] private Light[] decorativeLights;

    [SerializeField, Min(0f)] private float enableWithin = 12f;
    [SerializeField, Min(0f)] private float disableBeyond = 18f;
    [SerializeField, Min(0.05f)] private float checkInterval = 0.25f;

    private LightShadows[] originalModes;
    private float elapsed;

    private void OnValidate()
    {
        disableBeyond = Mathf.Max(disableBeyond, enableWithin);
        checkInterval = Mathf.Max(0.05f, checkInterval);
    }

    private void OnEnable()
    {
        int count = decorativeLights != null
            ? decorativeLights.Length : 0;

        originalModes = new LightShadows[count];

        for (int i = 0; i < count; i++)
        {
            Light light = decorativeLights[i];
            originalModes[i] = light != null
                ? light.shadows : LightShadows.None;
        }

        elapsed = 0f;
        Evaluate();
    }

    private void Update()
    {
        elapsed += Time.unscaledDeltaTime;

        if (elapsed < checkInterval)
            return;

        elapsed = 0f;
        Evaluate();
    }

    private void Evaluate()
    {
        if (player == null || decorativeLights == null)
            return;

        float enableSq = enableWithin * enableWithin;
        float disableSq = disableBeyond * disableBeyond;

        for (int i = 0; i < decorativeLights.Length; i++)
        {
            Light light = decorativeLights[i];

            if (light == null ||
                originalModes[i] == LightShadows.None)
                continue;

            float distanceSq =
                (light.transform.position - player.position)
                .sqrMagnitude;

            bool currentlyCasting =
                light.shadows != LightShadows.None;

            bool shouldCast = currentlyCasting
                ? distanceSq < disableSq
                : distanceSq <= enableSq;

            light.shadows = shouldCast
                ? originalModes[i] : LightShadows.None;
        }
    }

    private void OnDisable()
    {
        if (decorativeLights == null || originalModes == null)
            return;

        int count = Mathf.Min(
            decorativeLights.Length, originalModes.Length);

        for (int i = 0; i < count; i++)
        {
            Light light = decorativeLights[i];

            if (light != null)
                light.shadows = originalModes[i];
        }
    }
}
~~~

### Cách dùng và phạm vi

1. Tạo một GameObject `DecorativeShadowBudget` trong Level. Gán Player và các **Point/Spot Lights trang trí** do component này có toàn quyền quản lý.
2. Đặt `enableWithin = 12` m, `disableBeyond = 18` m. Trong 12 m bóng được bật; ra ngoài 18 m bóng tắt; vùng giữa giữ trạng thái trước đó.
3. Chạy Player qua lại biên 12–18 m và quan sát bóng không nhấp nháy liên tục.
4. Kiểm tra trên Profiler xem việc tắt shadow map của các đèn đó có giảm chi phí khi Player ở xa không.
5. Khi script bị disable, setting `Light.shadows` ban đầu được phục hồi.

**Đây là một bộ điều tiết bóng**, không tắt **ánh sáng** của Light: vùng chiếu sáng vẫn có thể tồn tại, chỉ không render bóng realtime của đèn đó. Nó đo khoảng cách **Light–Player**, không phải khoảng cách Light–Camera và không tự tính camera visibility; với game có spectator/split-screen, cần policy theo camera thay vì áp dụng nguyên mẫu.

**Quyền sở hữu:** không để script khác cùng chỉnh `Light.shadows` của các đèn này; `OnDisable` sẽ phục hồi giá trị từ lúc enable. Danh sách Light nên ổn định trong một lifetime; nếu tự thay mảng runtime, cần xây lại cache snapshot. Với game dừng bằng `Time.timeScale = 0`, mẫu vẫn kiểm tra theo `unscaledDeltaTime`; nếu không muốn thay bóng lúc pause, có thể dùng scaled deltaTime.

### Runtime shadow distance khác theo pipeline

Khi muốn thay **global shadow distance theo quality tier**:
- Với **Built-in**, dùng `QualitySettings.shadowDistance` trong owner chất lượng phù hợp.
- Với **URP**, chọn/cấu hình URP Asset/quality variant tương ứng hoặc API **được phiên bản URP của bạn hỗ trợ**; đừng giả định ghi `QualitySettings.shadowDistance` sẽ đổi Max Distance thực của URP.
- Với **HDRP**, thiết kế quality/Volume settings theo HDRP version.

Đừng tạo một menu UI có cùng tên “Shadow Distance” rồi âm thầm chỉnh ba API khác nhau không tương đương. Cần xác nhận bằng ảnh/Frame Debugger rằng bóng thật sự thay đổi.

## 13. Xây các mức chất lượng theo thiết bị

Một bảng cấu hình khởi đầu **để thử nghiệm**, không phải benchmark hay quy tắc cố định:

| Tham số | Mobile thấp | Mobile/PC trung bình | PC/console cao |
| --- | --- | --- | --- |
| Directional shadow distance | 15–30 m | 35–60 m | 70–120 m |
| Directional cascades | 1–2 | 2 | 4 (nếu cần) |
| Main shadow map | 1024 | 2048 | 2048–4096 |
| Additional Light Shadows | Tắt phần lớn | Chọn vài đèn quan trọng | Có chọn lọc theo atlas/budget |
| Soft Shadows | Tắt hoặc lọc nhẹ | Có chọn lọc | Theo yêu cầu hình ảnh và GPU |
| Static environment | Ưu tiên baked | Baked/mixed kết hợp realtime | Baked/mixed, realtime cho vùng cần |
| Điểm nghiệm thu | Đọc rõ Player, FPS ổn định | Không đổi bóng gây khó chịu | Chi tiết gần và bóng xa cân bằng |

**Các số chỉ là giả định để bắt đầu test**, không phải thông số Unity khuyến nghị cho mọi game. Với game nhìn từ trên cao ở scale rất lớn, 30 m có thể quá gần; với phòng nhỏ, 120 m có thể thừa.

### Thứ tự giảm chi phí khuyến nghị

1. Xác nhận light nào **thực sự cần cast shadow** theo gameplay.
2. Giảm **số Point/Spot Lights cast shadow** trước khi hạ đồng loạt mọi map resolution.
3. Chỉnh **Shadow Distance** về tầm quan sát cần thiết.
4. Giảm cascade count hoặc chỉnh splits sau khi xem rìa bóng gần.
5. Giảm atlas/resolution có kiểm chứng độ nét; cân nhắc giảm soft filtering.
6. Dùng baked/mixed cho môi trường tĩnh và proxy/LOD cho caster xa.
7. Sau mỗi thay đổi, so cả **ảnh và frame time**; nếu bóng chân người chơi biến mất, chất lượng gameplay có thể kém dù FPS tăng.

## 14. Profiler và Frame Debugger: đo đúng nút thắt

Một lần test có ích phải giữ **scene, camera pose, resolution, số đèn, pipeline, quality tier và thiết bị** giống nhau, chỉ đổi một tham số mỗi vòng.

### Các chỉ số cần xem

| Công cụ | Dữ liệu | Ý nghĩa |
| --- | --- | --- |
| **Unity Profiler – CPU Rendering** | Batches, main/render thread work, shadow-related markers | Có quá nhiều caster draw calls hoặc culling overhead không? |
| **GPU Profiler / công cụ GPU nền tảng** | Shadow passes, lighting cost, GPU frame time | Shadow maps hay sampling thực sự tốn GPU bao nhiêu? |
| **Frame Debugger** | Thứ tự shadow map passes, từng light/cascade/renderer | Đèn nào đang tạo bóng; có caster không cần thiết? |
| **Memory Profiler** | Render textures, lightmaps, texture memory | Atlas/map tăng đột biến sau khi nâng resolution? |
| **Rendering Debugger theo pipeline** | Shadow cascades/visualization khi khả dụng | Cascade seam, coverage và độ phân giải nhìn thấy |
| **Player build** | FPS/frame time, nhiệt/điện năng, stutter | Editor có che giấu vấn đề trên GPU đích không? |

**Cách đọc một frame:** nếu bật thêm một Point Light có bóng khiến số shadow caster passes tăng mạnh, giảm độ mềm của Directional Light có thể không phải nơi bắt đầu tối ưu. Dùng Frame Debugger để xác nhận thực tế light/pass trước khi chỉnh ngẫu nhiên.

### Phép đo minh họa

| Thử nghiệm trên một thiết bị giả định | GPU ms | Shadow quality |
| --- | ---: | --- |
| 4 đèn Point có bóng, main shadow 2048 | 11,8 | Chi tiết cao, nhiều shadow passes |
| Chỉ 1 Point quan trọng có bóng | 9,1 | Vẫn đọc rõ vùng tương tác |
| Như trên, giảm shadow distance 60 → 35 m | 8,6 | Bóng xa mất sớm hơn |
| Như trên, tăng resolution 2048 → 4096 | 9,5 | Một số cạnh bóng nét hơn |

**Đây là dữ liệu giả định để luyện phân tích, không phải kết quả đo Unity.** Với mục tiêu 60 FPS, ngân sách trung bình một frame là khoảng **16,67 ms**; không được dành toàn bộ ngân sách đó cho shadow, vì vật lý, animation, UI, shading và các hệ khác cũng cần thời gian.

### Khi so shadow resolution

Nên giữ số light/cascade không đổi, tăng 1024 → 2048, quan sát **một vùng cụ thể** ở khoảng cách quan trọng và ghi GPU ms/memory. Nếu chất lượng không tăng rõ, nhiều khả năng lỗi thuộc **bias, projection, cascade splits hoặc bóng mềm**, không chỉ thiếu texels.

## 15. Chẩn đoán các lỗi điển hình

| Hiện tượng | Nguyên nhân cần kiểm tra | Hành động |
| --- | --- | --- |
| Bóng biến mất khi camera lùi | Shadow Distance quá gần, cascade/culling | Xem Max Distance thực của pipeline |
| Point Light chiếu sáng nhưng không có bóng | Light.shadows = None, atlas/quality tắt additional shadows | Kiểm tra Light và pipeline Asset |
| Bóng có sọc đen trên bề mặt | Bias quá thấp, normal/depth precision | Tăng Bias vừa đủ, thử mesh/normal |
| Chân nhân vật “bay” khỏi bóng | Bias quá lớn, contact thiếu | Giảm bias, kiểm tra texel density |
| Ánh sáng xuyên tường mỏng | Normal Bias cao, mesh một mặt, caster thiếu | Kiểm tra geometry và normal bias |
| Rìa bóng răng cưa | Thiếu shadow texels hoặc lọc không phù hợp | Xem vùng phủ, cascades, resolution |
| Chỗ chuyển cascade bị đường nét | Split/blend cấu hình chưa phù hợp | Debug cascade, thử tỷ lệ split |
| Bóng nhấp nháy khi camera đi | Shadow projection/CSM stability và camera jitter | Kiểm tra stabilized shadows, phiên bản |
| Nhiều đèn cục bộ làm FPS giảm | Quá nhiều shadow maps/caster passes | Chỉ giữ bóng đèn cần gameplay |
| Tăng shadow resolution mà hết VRAM | Atlas/map tăng số texel và bandwidth | Giảm map/atlas, đo memory |
| Static object vẫn không có bóng baked | Lightmapping/bake/static contribution chưa đúng | Kiểm tra Lighting Settings và bake |
| Editor đúng, build mobile sai | Quality override, graphics API, URP/HDRP feature support | Xác minh pipeline asset của build |
| LOD chuyển làm bóng bật/tắt | LOD Shadow Casting/mesh thay không phù hợp | Xem từng LOD và thử các khoảng |
| Tắt GameObject vẫn giữ shadow cũ trong bake | Baked lighting không cập nhật realtime | Phân biệt baked với realtime shadow |

### Cách gỡ lỗi theo thứ tự

1. Xác minh **Light type, mode, shadows và intensity/range**.
2. Xác minh **Renderer Cast/Receive Shadows** cùng shader pass.
3. Kiểm tra **đúng pipeline/quality asset đang active**.
4. Xem **Shadow Distance, cascades, atlas/resolution**.
5. Chỉnh **Bias/Normal Bias** từng giá trị trên scene thử.
6. Dùng Frame Debugger/Profiler rồi mới quyết định sửa art, shader hay cấu hình quality.

## 16. Bài thực hành: bóng mặt trời và đèn hành lang

**Bối cảnh:** dựng scene Unity 3D có sân ngoài trời dài 80 m, hành lang với 4 Point Lights, Player di chuyển từ vị trí 5 m đến 70 m tính từ camera ban đầu. Dự án có Directional Light mặt trời, vài cây, tường và một Enemy sử dụng SkinnedMeshRenderer.

### Dữ kiện

| Tham số | Cấu hình thử |
| --- | --- |
| Sân ngoài trời | Chiều dài 80 m; ít nhất 10 vật thể cast bóng |
| Mặt trời | 1 Directional Light realtime |
| Đèn hành lang | 4 Point Lights; ít nhất 2 có thể cast shadow |
| Bóng của Player | Phải nhìn rõ trong vùng tương tác 0–15 m |
| Shadow Distance thử | 20 m, 40 m, 70 m |
| Cascades thử | 1, 2, 4 **nếu phiên bản hỗ trợ** |
| Main shadow resolution | 1024, 2048; 4096 nếu thiết bị đáp ứng |
| Đèn trang trí | Enable dưới 12 m, disable trên 18 m |
| Thiết bị | Một PC và một thiết bị mobile hoặc build tier thấp khả dụng |
| Tiêu chí | Không acne/peter-panning đáng chú ý; frame time đạt mục tiêu |

### Phần A – Cấu hình và quan sát

1. Tạo scene với Player, tường, cây, mặt sàn và đèn; bảo đảm các Renderer có Cast/Receive Shadows đúng.
2. Ghi Editor version, pipeline (Built-in/URP/HDRP), package version, graphics API, quality tier và camera.
3. Chọn shadow distance **20 m**, chạy camera/Player để xác định điểm bóng realtime bắt đầu biến mất. Lặp lại với 40 m và 70 m.
4. Giữ distance 40 m, thử 1/2/4 cascades khi hợp lệ; chụp ảnh bóng chân Player tại 5 m, 15 m, 35 m. Ghi hiện tượng chuyển cascade.
5. Giữ distance và cascade cố định, đổi shadow resolution 1024 → 2048 → 4096 nếu hỗ trợ. Ghi chất lượng và GPU time.
6. Đặt một đèn gần tường mỏng và một vật có mặt nghiêng; điều chỉnh Bias/Normal Bias từng lần, chụp lỗi acne và peter-panning trước/sau.
7. Tạo vài vật tĩnh có baked lighting, so phần bóng tĩnh với realtime khi camera ra ngoài shadow distance.

### Phần B – Giảm chi phí có kiểm chứng

8. Dùng `DecorativeShadowBudget` chỉ cho 4 Point Lights trang trí. Giữ Directional Light và light gameplay quan trọng ngoài danh sách.
9. Di chuyển Player qua lại biên 12–18 m; kiểm tra hysteresis và không có nhấp nháy khi đứng gần biên.
10. Tắt bóng của vật trang trí không quan trọng và đo lại shadow caster passes; không tắt bóng của Player nếu nó cần giúp định vị.
11. Tạo **quality preset thấp/cao** theo pipeline version; so GPU/CPU frame time, VRAM và hình ảnh tại cùng vị trí.
12. Chạy Player build trên thiết bị đích, lưu bảng đo và kết luận cấu hình phù hợp.

### Bảng ghi kết quả

| Thử nghiệm | Khoảng cách | Cascade | Độ phân giải | GPU ms | Bóng gần/xa |
| --- | ---: | ---: | ---: | ---: | --- |
| A | 20 m | 1 | 1024 | … | … |
| B | 40 m | 2 | 2048 | … | … |
| C | 70 m | 4 hoặc N/A | 2048 | … | … |
| D | 40 m | 2 | 4096 hoặc N/A | … | … |
| E | 40 m | 2 | 2048, tắt 3 bóng Point | … | … |

**Đây là bảng thí nghiệm, không có số đo thực tế sẵn.** Cần điền bằng kết quả của chính dự án; nếu một lựa chọn không hỗ trợ, ghi N/A và lý do.

### Tự đối chiếu

Một bài làm đạt khi chỉ ra được:

- Vì sao bóng realtime biến mất theo **shadow distance** nhưng ánh sáng của Point Light vẫn phụ thuộc **range**.
- Tăng cascade/resolution làm thay đổi độ nét và chi phí, không mặc nhiên “càng cao càng tốt”.
- Đã phân biệt lỗi **bias** với thiếu texel hoặc mesh/caster sai.
- Có kế hoạch sử dụng **baked/mixed** cho tĩnh và realtime cho vật tương tác.
- Dữ liệu Profiler/Frame Debugger chứng minh đèn nào tạo chi phí lớn.
- Preset được chọn dựa trên **ảnh và frame time trên thiết bị đích**, không chỉ Editor.

## 17. Câu hỏi ôn tập

1. Realtime shadow khác baked shadow ở cách cập nhật và chi phí nào?
2. Shadow Distance khác `Light.range` của Point/Spot như thế nào?
3. Vì sao tăng Shadow Distance có thể **giảm độ nét bóng gần** nếu shadow map không đổi?
4. Cascaded Shadow Maps giải quyết điểm yếu nào của một shadow map duy nhất?
5. Dùng thêm cascade có thể tăng chi phí ở giai đoạn nào của render?
6. Tại sao shadow map 2048×2048 có số texels gấp 4 lần 1024×1024?
7. Shadow atlas khác shadow map của một đèn ra sao? Vì sao Point Light có thể chiếm nhiều vùng atlas?
8. Hard/Soft Shadows khác gì so với độ phân giải map?
9. Shadow acne và peter-panning khác nhau thế nào; Bias/Normal Bias ảnh hưởng gì?
10. Nếu vật có bóng ở gần nhưng không ở xa, ngoài distance còn nên kiểm tra hệ nào?
11. Vì sao thay `QualitySettings.shadowDistance` không phải cách chung để điều chỉnh URP/HDRP?
12. Trong C# mẫu, tại sao dùng hai ngưỡng 12 m và 18 m thay vì một ngưỡng?
13. Vì sao tắt bóng của vài Point Lights có thể hiệu quả hơn giảm resolution của Directional Light?
14. Baked Shadowmask có bảo đảm mọi dynamic object cast bóng vô hạn ở xa không?
15. Những số liệu nào cần đo để kết luận việc tăng resolution hoặc cascade là đáng giá?
16. Nếu một game 2D dùng URP 2D Renderer, vì sao không thể áp nguyên cấu hình shadow map 3D này mà không kiểm tra lại tính năng?

**Kết luận:** Bóng đổ chất lượng là sự cân bằng giữa **phạm vi cần quan sát, texel density, số cascade, loại nguồn sáng, caster geometry và filtering**, chứ không chỉ một giá trị resolution. Ưu tiên các bóng mang thông tin gameplay, tận dụng bake cho môi trường tĩnh, quản lý bóng realtime của đèn trang trí và đo bằng Profiler/Frame Debugger trên bản build thực. Chọn đúng nơi đặt setting của Built-in/URP/HDRP theo phiên bản để tránh tối ưu “trên giấy” mà không thay đổi kết quả render.

