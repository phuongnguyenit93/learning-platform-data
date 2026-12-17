# Lựa chọn loại đèn, phạm vi và cách suy giảm ánh sáng trong Unity

> **Chương:** Ánh sáng  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành game bằng Unity, tổ chức scene, GameObject/prefab và C# với MonoBehaviour; phối hợp ánh sáng với vật liệu, camera, vật lý, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Chọn **Directional, Point, Spot hoặc Area Light** theo hình học nguồn sáng và yêu cầu của cảnh.
2. Phân biệt **Range**, **Spot Angle**, **Intensity**, vùng chiếu sáng, **độ suy giảm theo khoảng cách** và giới hạn của giả định nghịch đảo bình phương.
3. Hiểu sự khác nhau giữa **lux, lumen, candela**, màu đèn, vật liệu PBR, môi trường, exposure và những thiết lập Unity không nhất thiết cùng đơn vị giữa các render pipeline.
4. Quyết định đèn nên **Realtime, Baked hay Mixed** theo tính động của cảnh và đối tượng.
5. Tạo scene thử để điều chỉnh đèn một cách đo được, phát hiện lỗi phạm vi, bóng, phản xạ và quá sáng/cháy màu.
6. Đo chi phí **lights, shadows và overdraw** trên PC/Android thay vì chọn bằng cảm tính từ Editor.

## 1. Vấn đề: một nguồn sáng không thể đại diện cho mọi tình huống

Trong một trò chơi 3D, ánh mặt trời, bóng đèn trần, đèn pin của người chơi và cửa sổ phát sáng có hình học khác nhau. Nếu tất cả đều được làm bằng một **Point Light** tăng Range rất lớn, kết quả thường thiếu tự nhiên, thừa vùng chiếu sáng và khó tối ưu.

**Bốn câu hỏi trước khi thêm đèn:**

- **Nguồn sáng có hình dạng gì?** Ánh sáng đến gần như song song, tỏa mọi hướng, có hình nón hay phát ra từ một bề mặt?
- **Đèn và các vật nhận sáng có chuyển động không?** Có cần cập nhật ánh sáng/bóng ở thời gian thực không?
- **Vùng thực sự cần sáng ở đâu?** Toàn cảnh, một căn phòng, một hành lang hay chỉ vùng trước mặt Player?
- **Thiết bị đích chịu được bao nhiêu?** Game mobile 30/60 FPS và game PC đồ họa cao thường có ngân sách khác nhau.

```text
Nguồn sáng trong thiết kế level
         |
         +--> Hướng gần như song song? --> Directional
         |
         +--> Tỏa quanh một vị trí? ----> Point
         |
         +--> Có vùng chiếu hình nón? --> Spot
         |
         +--> Từ cửa sổ/tấm phát sáng? -> Area (theo pipeline)
         |
         v
  Xác định: phạm vi, hướng, bóng, trạng thái động/tĩnh
         |
         v
  So dưới ánh sáng thực + đo player build
```

**Ánh sáng không đồng nghĩa màu cuối cùng của vật thể.** Một thanh kiếm dùng material metallic cao có thể trông tối khi thiếu dữ liệu reflection, dù đèn trong scene rất mạnh. Shader, base color, normal, roughness/smoothness, reflection probe, ambient light và exposure cùng ảnh hưởng kết quả.

## 2. So sánh các loại Light chính

| Loại đèn | Hình học gần đúng | Điều khiển chính | Trường hợp tiêu biểu | Điểm cần cẩn thận |
| --- | --- | --- | --- | --- |
| **Directional Light** | Tia sáng gần như song song trên toàn scene. | Rotation, intensity, color, shadows. | Mặt trời, ánh trăng, nguồn sáng rất xa. | **Range/position không tạo suy giảm theo khoảng cách** như đèn cục bộ. |
| **Point Light** | Nguồn phát gần một điểm, tỏa nhiều hướng. | Position, range, intensity, color, shadows. | Bóng đèn, nến, quả cầu năng lượng. | Có thể chiếu xuyên sang phòng bên nếu tường/bóng/layer không được cấu hình đúng. |
| **Spot Light** | Nguồn có hướng và vùng chiếu dạng nón. | Position, rotation, range, spot angle, intensity, shadows. | Đèn pin, đèn sân khấu, đèn an ninh. | Góc nón, phần rìa và suy giảm theo khoảng cách là **hai khái niệm khác nhau**. |
| **Area Light** | Ánh sáng phát từ một vùng có diện tích. | Hình dạng/kích thước, hướng, intensity và chế độ hỗ trợ. | Cửa sổ, tấm LED lớn, softbox. | **Realtime Area Light không được hỗ trợ như nhau trong mọi pipeline**; phải xem phiên bản. |

### 2.1. Directional Light

Một Directional Light mô phỏng ánh sáng đến từ rất xa, như mặt trời. Thông thường, **rotation** xác định hướng tia tới, còn **position** của GameObject không điều khiển vị trí chiếu như Point/Spot.

Ứng dụng: một scene ngoài trời có thể dùng **một Directional Light chủ đạo** để tạo hướng sáng nhất quán và bóng của môi trường. Nếu game có chu kỳ ngày/đêm, có thể thay đổi rotation, intensity và color theo thời gian nhưng phải xem cách baked lighting tương tác với phần thay đổi đó.

**Không đặt Range = 500 để tạo nắng:** Directional Light không dùng phạm vi cắt cục bộ theo cách Point/Spot làm. Vùng có bóng mà người chơi nhìn thấy còn phụ thuộc **shadow distance/cascades** và camera/quality; đó **không phải attenuation của nguồn sáng**.

### 2.2. Point Light

Point Light tỏa sáng quanh vị trí của nó. Về trực giác, đứng gần bóng đèn sẽ sáng hơn đứng xa. Đèn có tham số **Range** để Unity giới hạn vùng ảnh hưởng, phù hợp những nguồn như đèn treo, đuốc hoặc hiệu ứng phép thuật.

Ví dụ một phòng nhỏ rộng 5 m, dài 6 m: một Point Light gần trần giữa phòng có thể là điểm khởi đầu. Nhưng Range lớn đến mức trùm hai căn phòng **không tự động** là đúng. Chỉ khi có shadow/occlusion phù hợp, tường mới cản được ánh sáng theo cách người chơi mong đợi.

### 2.3. Spot Light

Spot Light giống nguồn sáng cục bộ nhưng chỉ phát ánh sáng trong một **vùng hình nón** hướng theo rotation. Các tham số quan trọng:

- **Range:** giới hạn khoảng cách ảnh hưởng.
- **Spot Angle:** **góc mở toàn phần** của nón chiếu sáng trong cách dùng Unity phổ biến; không phải bán kính tại đầu nón.
- **Inner Spot Angle/penumbra** (nếu shader/pipeline có tùy chọn): điều khiển vùng sáng mạnh ở giữa và chuyển mềm ra mép nón.
- **Shadow:** cho phép đồ vật trong nón tạo bóng nếu mode và cấu hình render hỗ trợ.

Ví dụ **Spot Angle = 60°** nghĩa là **nửa góc khoảng 30°** mỗi phía trục trước. Nếu đặt đèn ở độ cao `h = 3 m` chiếu thẳng xuống mặt sàn phẳng, **bán kính hình học của tiết diện nón** tại mặt sàn xấp xỉ:

\[
r = h\tan(\theta/2)
  = 3\tan(30^\circ)
  \approx 1{,}73\ \text{m}
\]

Đường kính xấp xỉ **3,46 m**, *nếu Range đủ lớn để tới sàn*, đèn hướng vuông góc sàn và không có vật cản. Đây là **hình học nón**, không phải lời hứa rằng ánh sáng sẽ mạnh/đều trong toàn hình tròn; cường độ còn suy giảm theo khoảng cách và góc mép nón.

### 2.4. Area Light

Area Light dùng hình học vùng phát sáng để mô phỏng nguồn như cửa sổ hay tấm đèn lớn. Vùng phát sáng thường đem lại **highlight rộng và bóng mềm** hơn nguồn điểm nhỏ, nhưng cách Unity thực hiện thay đổi theo pipeline:

- **Built-in Render Pipeline:** Area Light truyền thống thường phục vụ **baked lighting**, không được coi là realtime light tương đương Point/Spot.
- **URP:** không nên mặc định có cùng tập **realtime Area Lights** như HDRP; thường cần giải pháp baked, emissive material kết hợp Light, hoặc tính năng shader cụ thể của phiên bản.
- **HDRP:** có nhiều loại **area/shape lights** cho những use case realtime phù hợp; giới hạn kỹ thuật, shadow và chất lượng phụ thuộc cấu hình.

**Không chuyển vật thể sang HDRP chỉ để có một cửa sổ sáng.** Một **baked Area Light** hoặc mặt phẳng emissive kết hợp GI/bóng tĩnh có thể đạt yêu cầu với chi phí thấp hơn, nhất là trên mobile.

## 3. Range không đồng nghĩa “ánh sáng giữ nguyên rồi dừng đột ngột”

### 3.1. Mô hình suy giảm nghịch đảo bình phương

Với **nguồn điểm lý tưởng** phát đều vào mọi hướng trong không gian tự do, cường độ chiếu sáng lên bề mặt **vuông góc tia tới** có dạng:

\[
E(r) = \frac{I}{r^2}
\]

Trong đó:

- `E`: illuminance, đơn vị **lux** (lumen/m²).
- `I`: luminous intensity theo hướng đó, đơn vị **candela (cd)**.
- `r`: khoảng cách đến nguồn, tính bằng **mét** theo quy ước vật lý.

Nếu nguồn điểm phát tổng luminous flux `\Phi` lumen **đều khắp hình cầu**, ta có:

\[
I = \frac{\Phi}{4\pi}
\qquad\Rightarrow\qquad
E(r) = \frac{\Phi}{4\pi r^2}
\]

**Ví dụ số:** nguồn lý tưởng `800 lm` phát đẳng hướng; giả sử không có vật cản, ánh sáng môi trường hay phản xạ:

| Khoảng cách `r` | Phép tính `800/(4πr²)` | Illuminance lý tưởng |
| --- | --- | ---: |
| 1 m | `800/(4π)` | ≈ 63,66 lux |
| 2 m | `800/(16π)` | ≈ 15,92 lux |
| 4 m | `800/(64π)` | ≈ 3,98 lux |

Tăng khoảng cách **gấp đôi** làm illuminance lý tưởng còn **1/4**. Nếu bề mặt nghiêng, còn xét góc giữa tia và normal (nhân hệ số cosine khi phù hợp); nếu có tường che hoặc phản xạ gián tiếp, ánh sáng thực trên bề mặt sẽ khác.

**Quan trọng:** phép tính trên **không phải công thức Unity dùng nguyên xi cho mọi Point Light**. Shader/pipeline có thể dùng hàm attenuation, làm mềm vùng rất gần đèn hoặc **cắt/giảm về 0 ở cuối Range** theo cách khác nhau. Không dùng `E(r)` ở trên để đoán chính xác pixel brightness của URP/HDRP/Built-in.

### 3.2. Ý nghĩa thực tế của Range

Trong Point/Spot Light của Unity, Range thường xác định **vùng ảnh hưởng tối đa được xử lý**. Range lớn có thể làm nhiều vật thể nằm trong vùng của light hơn; tùy renderer và shadow settings, điều này cũng có thể tăng chi phí.

Không nên hiểu:

- Range 10 nghĩa là **cường độ ở mọi nơi 0–10 m giống nhau**.
- Range 10 nghĩa là **vật cách đèn đúng 10 m có illuminance vật lý cố định** bất kể pipeline.
- Range 10 nghĩa là **bóng chắc chắn được vẽ đến 10 m**; shadow distance, shadow map, layer và light mode còn ảnh hưởng.
- Range 10 nghĩa là **một đèn nhìn thấy được xuyên tường**; muốn tường chắn ánh sáng cần hình học/bóng hoặc chiến lược baked phù hợp.

Trong thiết kế level, **Range là công cụ giới hạn vùng cần quan tâm**, còn attenuation và nguồn sáng quyết định **độ sáng thay đổi ra sao bên trong vùng đó**.

### 3.3. Spot có hai loại suy giảm

```text
                    Spot Light
                        \|/
                      /  |  \
                    /    |    \
                  /      |      \
                /        |        \
          ngoài nón    tâm nón   mép nón
                    |<--Range--> theo tia
```

Với Spot Light, tại một điểm bề mặt có thể có:

1. **Distance attenuation:** xa nguồn hơn thường nhận ít ánh sáng hơn.
2. **Angular attenuation:** gần mép nón nhận ít ánh sáng hơn so với gần trục nếu shader có vùng chuyển mềm.
3. **Occlusion/shadow:** collider/hình học chắn tia sáng theo cơ chế render/shadow.

Một đèn pin có **Spot Angle lớn** nhưng Range nhỏ sẽ sáng rộng ở gần và không tới xa; đèn có **Spot Angle nhỏ** và Range lớn tạo chùm hẹp đi xa hơn. Chỉnh Spot Angle và Range riêng, đừng dùng tăng Intensity để “sửa” mọi vấn đề bố cục.

## 4. Đơn vị cường độ: lux, lumen, candela và con số Inspector

| Đại lượng | Ký hiệu | Đơn vị | Hiểu đơn giản |
| --- | --- | --- | --- |
| **Luminous flux** | `\Phi` | **lumen (lm)** | Tổng lượng ánh sáng theo cách đo quang học của nguồn. |
| **Luminous intensity** | `I` | **candela (cd)** | Lượng sáng phát theo **một hướng**, trên mỗi steradian. |
| **Illuminance** | `E` | **lux (lx)** | Lượng sáng rơi lên một diện tích bề mặt, `1 lx = 1 lm/m²`. |
| **Color temperature** | `T` | **kelvin (K)** | Mô tả xu hướng màu nóng/lạnh của ánh sáng; không phải độ sáng. |

Một bóng đèn phát **800 lm** không có nghĩa vật thể ở bất kỳ vị trí nào đều nhận **800 lux**. Lumen thuộc **nguồn**, lux thuộc **bề mặt tại một vị trí**.

### 4.1. Light.intensity trong Unity không luôn cùng đơn vị

- Ở **Built-in** và một số workflow URP, `Light.intensity` mang ý nghĩa **giá trị cường độ theo cách pipeline/shader của Unity định nghĩa**, không tự được coi là lumen hoặc lux khi không có xác nhận.
- **HDRP** hỗ trợ workflow sử dụng **đơn vị vật lý** thích hợp loại đèn như lux, lumen, candela hoặc nits theo khả năng/tùy chọn phiên bản. Cùng một con số `intensity = 100` có thể mang ý nghĩa khác khi đổi unit/type.
- Các phiên bản Unity/URP về sau có thể thay đổi lựa chọn đơn vị và Inspector. Cần đối chiếu **đúng pipeline version** trước khi chuyển thông số từ tài liệu vật lý thành giá trị trong Editor.

**Không dùng C# `light.intensity = 800f` rồi kết luận đó chắc chắn là bóng đèn 800 lumen** trên mọi pipeline. Nếu dùng HDRP và unit vật lý, phải kiểm tra **đơn vị hiện tại của Light**, sự phụ thuộc vào loại đèn/shape và exposure trong camera.

### 4.2. Intensity, Color, Temperature và Exposure là bốn điều khác nhau

Ví dụ ánh sáng buổi tối màu cam:

- **Intensity** điều chỉnh lượng sáng phát theo mô hình đèn.
- **Color** thay đổi phổ màu xấp xỉ/RGB của ánh sáng.
- **Color Temperature** (nếu có và được bật) điều khiển xu hướng ấm/lạnh theo Kelvin.
- **Exposure/Tonemapping** ảnh hưởng cách camera ánh xạ các giá trị ánh sáng thành hình cuối.

Đừng tăng Intensity để bù cho một camera đang underexposed mà không ghi nhận. Một thiết lập sáng đẹp trên camera có exposure động có thể cháy trắng khi camera đổi cảnh, dù light parameters không đổi.

## 5. Realtime, Baked và Mixed: chọn cách cập nhật ánh sáng

Loại **Directional/Point/Spot/Area** trả lời **hình học nguồn sáng**. Chế độ **Realtime/Baked/Mixed** trả lời **khi nào dữ liệu ánh sáng được tính và có thể thay đổi**. Đây là hai trục lựa chọn độc lập.

| Chế độ | Đặc điểm chủ đạo | Hợp với | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Realtime** | Ánh sáng và các ảnh hưởng được tính/cập nhật lúc chạy theo renderer. | Đèn pin di chuyển, đèn nhấp nháy, chu kỳ ngày/đêm. | Đèn, shadow caster, số vật thể và pass có thể làm tăng CPU/GPU. |
| **Baked** | Đóng góp ánh sáng được tính trước vào dữ liệu baked cho hình học phù hợp. | Đèn phòng tĩnh, ánh sáng kiến trúc trong level ít thay đổi. | Không tự cập nhật nếu đổi vị trí/độ sáng, khả năng nhận sáng của object động phụ thuộc probes/cấu hình. |
| **Mixed** | Kết hợp đóng góp baked và một số đóng góp realtime theo **Mixed Lighting Mode** và pipeline. | Cảnh tĩnh nhưng có nhân vật/vật động cần bóng/ánh sáng phù hợp. | Shadowmask/Subtractive/Baked Indirect và hỗ trợ có khác biệt theo phiên bản/pipeline. |

### 5.1. Khi Baked có lợi

Một hành lang có 12 bóng đèn trần **không chuyển động** có thể dùng baked lighting để giảm một phần chi phí chiếu sáng realtime. Nhưng “đã bake” không đồng nghĩa mọi hiệu ứng miễn phí:

- Lightmap sử dụng **bộ nhớ và dung lượng build**.
- Đối tượng cần được đặt đúng chế độ nhận baked lighting; cần UV lightmap và cấu hình bake hợp lệ.
- **Nhân vật/NPC động** thường cần Light Probes hoặc cơ chế lấy ánh sáng gián tiếp phù hợp để không trông tách rời khỏi môi trường.
- Nếu cửa mở và ánh sáng phòng thay đổi theo gameplay, lightmap tĩnh có thể không phản ánh thay đổi đó; cần thiết kế trạng thái/bake variants hoặc nguồn động khác.

**Bóng của Player** trước đèn tĩnh không tự được bảo đảm chỉ bằng baked lightmap. Muốn bóng động, phải xem Mixed mode hoặc realtime shadow bổ sung theo điều kiện render pipeline.

### 5.2. Khi Realtime cần thiết

Đèn pin gắn với nhân vật hoặc hiệu ứng phép thuật di chuyển cần cập nhật hướng/vị trí ngay lúc chơi. Realtime Spot Light hợp lý hơn bake, nhưng phải giới hạn Range, Spot Angle, số bóng, cường độ và cách đèn tác động đến những renderer liên quan.

Ví dụ một game hành động Android có **20 NPC**, mỗi NPC cầm một đèn pin có shadow riêng: ngay cả khi hình ảnh đẹp, số shadow maps/passes có thể quá tốn. Có thể chỉ cho **đèn pin của Player** đổ bóng realtime; NPC xa dùng light rẻ hơn hoặc visual cone giả lập, tùy gameplay và art direction.

### 5.3. Light Probes và Reflection Probes không phải cùng một thứ

- **Light Probes:** cung cấp dữ liệu chiếu sáng gián tiếp/ánh sáng đã bake cho những đối tượng động theo workflow hỗ trợ.
- **Reflection Probes:** cung cấp thông tin môi trường để vật liệu phản xạ, đặc biệt rõ trên kim loại bóng.

Một vật thể có normal/metallic/smoothness đúng nhưng không có Reflection Probe/skybox phù hợp có thể trông tối hoặc thiếu bóng gương. Đừng tăng đèn Point để thay một dữ liệu reflection còn thiếu.

## 6. Lựa chọn theo bối cảnh game

| Bối cảnh | Đèn ưu tiên | Chế độ cần thử | Vì sao |
| --- | --- | --- | --- |
| **Mặt trời ngoài trời** | Directional | Realtime/Mixed/Baked tùy ngày đêm và vật động. | Hướng sáng nhất quán trên diện rộng. |
| **Phòng tĩnh nhiều bóng trần** | Point/Spot; Area khi pipeline hỗ trợ. | Baked hoặc Mixed. | Ánh sáng kiến trúc ít thay đổi; tiết kiệm realtime cost. |
| **Đèn pin Player** | Spot | Realtime. | Hướng/range thay đổi theo nhân vật. |
| **Nến/đuốc gần tường** | Point | Baked nếu hoàn toàn tĩnh, realtime nếu chuyển động/nhấp nháy có ảnh hưởng thực. | Phát sáng quanh vị trí nhỏ. |
| **Đèn sân khấu** | Spot | Realtime hoặc Mixed theo chuyển động. | Chùm sáng hẹp, có hướng. |
| **Cửa sổ/tấm LED lớn** | Area hoặc kết hợp emissive+baked lighting. | Baked ở mobile; HDRP tùy use case. | Mô tả nguồn có diện tích. |
| **UI hoặc VFX phát sáng** | Emissive/Unlit + post-process tùy thiết kế. | Không nhất thiết cần Light component. | Tránh đèn thật cho mỗi hiệu ứng nhỏ. |

**Lưu ý:** Emissive material làm một bề mặt tự sáng nhưng không mặc định tạo **chiếu sáng realtime lên cả scene**. Bloom tạo quầng sáng trên ảnh; nó không tự thay thế Point Light/Spot Light. Nếu game cần quả cầu phép thuật chiếu sáng tường, phải có đóng góp lighting phù hợp.

## 7. Cách làm một cảnh thử ánh sáng có thể tái lập

Tạo scene `LightingRangeLab` với mặt phẳng `Ground`, một vách tường, hai sphere **PBR** (phi kim và kim loại), một NPC thử bóng, và **ba đèn có thể bật/tắt độc lập**.

```text
LightingRangeLab
├── Environment
│   ├── Ground (10 m × 10 m, collider)
│   ├── Wall (che tầm nhìn ánh sáng)
│   └── DistanceMarkers (1 m, 2 m, 4 m, 6 m)
├── Materials
│   ├── Sphere_Dielectric (metallic 0)
│   └── Sphere_Metal      (metallic 1)
├── CharacterDummy (mesh + shadow caster)
├── Lighting
│   ├── Sun_Directional
│   ├── Bulb_Point
│   └── Flashlight_Spot
├── LightRangeDiagnostic
└── MainCamera
```

### 7.1. Chuẩn bị công bằng

1. Chọn **pipeline đang dùng** (Built-in/URP/HDRP) và ghi rõ Unity/package version.
2. Cố định camera, FOV, resolution, **exposure**, ambient/reflection environment và quality preset.
3. Dùng cùng vật liệu khi so **Range/Intensity**; không thay base color hay smoothness giữa hai lần.
4. Bật **chỉ một loại đèn** để quan sát vùng ảnh hưởng, sau đó bật kết hợp như scene thật.
5. Đặt các điểm đo/đánh dấu cách Point Light **1, 2, 4 và 6 unit**; nếu quy ước 1 unit = 1 m thì có thể so với bảng inverse-square **như tham chiếu định tính**.
6. Dùng tường và CharacterDummy để xem bóng; tách lỗi light range khỏi việc shadow casting bị tắt.
7. Chụp screenshot từ cùng camera cho từng biến thể; ghi lại Light type, range, spot angle, intensity, shadows và pipeline.

**Giá trị demo** để bắt đầu, chưa chuẩn hóa giữa mọi pipeline:

| Đèn | Transform | Thiết lập thử | Mục đích |
| --- | --- | --- | --- |
| Sun | Rotation chiếu chéo xuống Ground. | Directional, intensity theo workflow project. | So ánh sáng không giảm theo khoảng cách. |
| Bulb | Position `(0, 3, 0)`. | Point, Range `4` → `8`, Shadow None → Soft. | Quan sát vùng nhận sáng và bóng từ Wall. |
| Flashlight | Position `(0, 1,5, -3)`, hướng về tường. | Spot, Range `7`, Spot Angle `30°` → `65°`. | So diện tích nón, hotspot và penumbra. |

Không so Intensity = 1 giữa các pipeline rồi kết luận URP tối hơn HDRP: đơn vị/cường độ, exposure và shader có thể khác. Phép thử tốt đo **cùng mục tiêu hình ảnh**, không đòi mọi Inspector giống hệt.

### 7.2. Quy trình quan sát

**Thử A — Directional:** di chuyển GameObject light về vị trí khác nhưng giữ rotation; vùng sáng chính không thay theo vị trí nguồn. Xoay light để thấy hướng bóng đổi. Nếu đổi vị trí làm toàn cảnh thay đổi bất thường, xem script constraint hoặc hệ thống day/night khác.

**Thử B — Point:** giữ intensity, đổi Range 4 → 8. Vùng influence xa hơn nhưng **không giả định độ sáng tại r = 2 m tăng đúng tỷ lệ cố định** vì attenuation implementation và cutoff có thể khác. Bật Shadow để tường che vùng phía sau; quan sát noise/aliasing của bóng.

**Thử C — Spot:** giữ Range 7, đổi Spot Angle 30° → 65°. Quan sát vùng sáng rộng hơn nhưng không tự kết luận “tổng lumen giữ nguyên” trừ khi shader/đơn vị photometric quy định. Thêm vật cản trong nón và xem bóng.

**Thử D — Materials:** so sphere metallic với dielectric. Nếu metallic quá tối nhưng dielectric đủ sáng, kiểm tra reflection environment; không chỉ tăng intensity của mọi light.

## 8. Ví dụ C#: chẩn đoán loại đèn, Range và góc chiếu

Tạo file `LightRangeDiagnostic.cs` trong dự án thử, gắn vào `LightRangeDiagnostic` và cấp các Light references cùng một `samplePoint`. Script này **không tự tính màu pixel** và **không thay shader attenuation**: nó chỉ giúp nhận biết điểm đang nằm trong vùng hình học lý thuyết của từng loại đèn.

```csharp
using UnityEngine;

public sealed class LightRangeDiagnostic : MonoBehaviour
{
    [SerializeField] private Light[] sceneLights;
    [SerializeField] private Transform samplePoint;

    [ContextMenu("Report Light Influence")]
    public void Report()
    {
        if (samplePoint == null)
        {
            Debug.LogWarning("Chưa gán Sample Point.", this);
            return;
        }

        if (sceneLights == null || sceneLights.Length == 0)
        {
            Debug.LogWarning("Chưa gán Lights.", this);
            return;
        }

        foreach (Light source in sceneLights)
        {
            if (source == null) continue;

            bool enabledInScene = source.isActiveAndEnabled;
            string description = source.name +
                " | type=" + source.type +
                " | enabled=" + enabledInScene +
                " | intensity=" + source.intensity +
                " | shadows=" + source.shadows;

            if (source.type == LightType.Directional)
            {
                Debug.Log(
                    description +
                    " | nguồn vô hướng khoảng cách (Directional)",
                    source);
                continue;
            }

            if (source.type == LightType.Point
                || source.type == LightType.Spot)
            {
                Vector3 toPoint =
                    samplePoint.position - source.transform.position;
                float distance = toPoint.magnitude;
                bool insideRange = distance <= source.range;

                bool insideCone = true;
                float axisAngle = 0f;

                if (source.type == LightType.Spot
                    && distance > 0.0001f)
                {
                    axisAngle = Vector3.Angle(
                        source.transform.forward, toPoint);
                    insideCone = axisAngle <=
                        source.spotAngle * 0.5f;
                }

                Debug.Log(
                    description +
                    " | distance=" + distance.ToString("F2") +
                    " | range=" + source.range +
                    " | insideRange=" + insideRange +
                    " | spotAxisAngle=" + axisAngle.ToString("F1") +
                    " | insideSpotCone=" + insideCone +
                    " | potentialGeometryInfluence=" +
                        (enabledInScene && insideRange && insideCone),
                    source);
            }
            else
            {
                Debug.Log(
                    description +
                    " | Area/shape light: dùng kiểm tra riêng " +
                    "theo render pipeline và phiên bản.",
                    source);
            }
        }
    }

    private void OnDrawGizmosSelected()
    {
        if (sceneLights == null) return;

        Gizmos.color = Color.yellow;
        foreach (Light source in sceneLights)
        {
            if (source == null || !source.isActiveAndEnabled)
                continue;

            if (source.type == LightType.Point)
                Gizmos.DrawWireSphere(
                    source.transform.position, source.range);
        }
    }
}
```

### 8.1. Giới hạn không được bỏ qua

- `insideRange == true` chỉ nói **khoảng cách** nằm trong bán kính khai báo; nó không bảo đảm nguồn thực sự đóng góp đủ ánh sáng có thể nhìn thấy.
- `insideSpotCone == true` chỉ kiểm tra **hướng và góc**; ánh sáng ở gần mép nón có thể gần như không thấy do angular attenuation.
- Script **không raycast shadow/occlusion**. Bức tường có thể chắn ánh sáng khi shadow được render, nhưng kết quả log vẫn báo nằm trong cone/range.
- Với **Directional**, vị trí samplePoint không dùng để xác định phạm vi nguồn; kết quả shadow còn tùy camera và quality.
- Với **Area/shape lights**, phép kiểm tra cầu/nón không phù hợp; phải dùng cơ chế đúng loại nguồn và pipeline.
- `light.intensity` được in ra như giá trị **Inspector/runtime**, không tự chuyển thành lux/lumen.
- Nếu scene có nhiều **Quality Settings** hoặc pipeline asset khác, phải log pipeline đang active khi so trên thiết bị khác.

**Về hiệu năng:** gọi `Report()` từ menu context khi thử hoặc khi nhấn nút debug; **không gọi và Debug.Log cho hàng trăm Light mỗi Update**. Logs và Gizmos là công cụ chẩn đoán, không phải renderer runtime.

### 8.2. Hàm tham chiếu vật lý độc lập

Để đối chiếu với bài tính `E(r)`, có thể viết một hàm **chỉ mô phỏng nguồn điểm đẳng hướng lý tưởng**, không dùng nó như API tái hiện attenuation của Unity:

```csharp
using UnityEngine;

public static class IdealPointLightMath
{
    // Giả định phát đều khắp mặt cầu, không có Range cutoff,
    // không vật cản; khoảng cách tính bằng mét.
    public static float LuxFromLumens(
        float luminousFluxLumens, float distanceMeters)
    {
        if (luminousFluxLumens <= 0f || distanceMeters <= 0f)
            return 0f; // Dữ liệu không hợp lệ cho phép tính demo.

        float area = 4f * Mathf.PI *
            distanceMeters * distanceMeters;
        return luminousFluxLumens / area;
    }
}
```

**Không dùng hàm này ngay tại r = 0:** mô hình nguồn điểm lý tưởng có điểm kỳ dị ở gốc; hàm demo trả 0 với đầu vào không hợp lệ để tránh chia cho 0, **không phải** định luật vật lý cho khoảng cách bằng 0. Với nguồn thực có kích thước hữu hạn và shader Unity, phải dùng mô hình khác.

## 9. Chi phí render và cách kiểm soát

Đèn realtime có thể tạo chi phí ở **CPU render preparation**, **GPU shading** và đặc biệt ở **shadow rendering**. Một light mới không chỉ có giá “một component”.

| Thành phần | Có thể tăng khi nào? | Cách thử tối ưu |
| --- | --- | --- |
| **Additional Lights** | Nhiều Point/Spot ảnh hưởng cùng đối tượng/pixel. | Giới hạn vùng, số đèn cùng lúc, light layers hoặc chế độ render phù hợp. |
| **Shadow Map** | Nhiều đèn đổ bóng, caster phức tạp, resolution cao. | Tắt shadow của đèn không quan trọng; giảm resolution/distance hợp lý. |
| **Directional Shadows** | Shadow distance lớn, nhiều cascades, scene rộng. | Điều chỉnh distance/cascades theo camera và platform. |
| **Per-pixel light shading** | Nhiều light phủ screen area lớn. | Giảm Range hoặc chuyển đèn phụ sang baked/fake lighting. |
| **Baked lightmaps/probes** | Nhiều texel, resolution bake lớn, scene nặng. | Điều chỉnh lightmap resolution, compression và vùng cần GI. |
| **Post-processing/Bloom** | Nhiều pixel sáng và nhiều pass. | Tối ưu effect/quality, không nhầm emissive với đèn thật. |
| **VFX/transparent surfaces** | Light và particle chồng nhiều lớp. | Kiểm tra overdraw, shader, lights trên VFX material. |

### 9.1. Đặc điểm URP và HDRP cần kiểm tra theo phiên bản

Trong **URP**, giới hạn/số lượng Additional Lights, cơ chế per-object/per-pixel hoặc Forward/Forward+/Deferred, shadow support và SRP settings thay đổi theo phiên bản và renderer. Không lấy một con số **“tối đa N đèn”** từ dự án cũ rồi dùng cho mọi URP build. Kiểm tra **URP Asset, Renderer Asset, Quality Settings** và documentation đúng package.

Trong **HDRP**, nhiều tính năng đèn, shadow và volumetric có khả năng tinh chỉnh sâu nhưng cũng có chi phí. Dùng **HD light settings, quality tier, frame settings và debug views** phù hợp để tìm bottleneck; không mặc định HDRP luôn chậm hơn URP trong mọi scene/quality.

**Mobile:** Một cảnh có nhiều Spot Light chồng vùng có thể rất nặng dù mỗi đèn Range chỉ 5 m. **PC:** tăng shadow distance quá lớn có thể tốn hơn tăng số đèn không đổ bóng. Hãy đo đúng scene và hardware.

### 9.2. Quy trình Profiler có thể lặp lại

1. Tạo hai cấu hình cùng camera/scene: **A = đèn quan trọng**, **B = thêm đèn phụ**.
2. Cố định resolution, pipeline, quality, shadow settings và thời gian quan sát.
3. Profile trong **player build** trên thiết bị đích; với Android cần kiểm tra GPU timing support.
4. Ghi CPU frame time, GPU frame time (nếu có), p50/p95/p99, draw calls/SetPass, shadow passes và memory.
5. Dùng **Frame Debugger** để xem pass/shadow/lighting và công cụ GPU của nền tảng để xem chi phí pixel/bandwidth.
6. So **ảnh + thời gian**: nếu tắt 3 đèn phụ giảm GPU 2 ms mà chất lượng không đổi đáng kể, đó là cơ sở tinh chỉnh.

Ở **60 FPS**, ngân sách lý tưởng toàn frame khoảng **16,67 ms**; ở **30 FPS** khoảng **33,33 ms**. Đây là ngân sách **cho cả game** gồm render, AI, physics, animation, UI, không phải phần ngân sách được dành toàn bộ cho đèn.

## 10. Khắc phục lỗi theo triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Việc kiểm tra |
| --- | --- | --- |
| Point Light trông sáng như nhau gần/xa | Exposure, ambient quá mạnh, vật liệu/emission, khoảng cách nhìn hoặc attenuation chưa rõ. | Tắt các nguồn khác, cố định exposure và test các marker khoảng cách. |
| Tăng Range nhưng vùng xa vẫn tối | Độ sáng suy giảm trước khi tới rìa; shader/pipeline có cutoff. | Thử thay Intensity và vị trí sau khi cố định ánh sáng môi trường. |
| Spot không chiếu vào Player | Rotation/forward, Spot Angle quá hẹp, Range chưa tới mục tiêu. | Quan sát gizmos, thử `LightRangeDiagnostic`. |
| Đèn chiếu xuyên tường | Không bật shadow, tường không cast shadow hoặc light layers/material/shader chưa phù hợp. | Shadow Type, cast/receive shadows, renderer và geometry. |
| Directional Light đổi vị trí không tác dụng | Hành vi đúng của nguồn sáng có hướng ở vô cực. | Xoay rotation để thay hướng chiếu. |
| Bóng mất từ xa | Shadow Distance/cascades/quality chứ không nhất thiết Light Range. | Quality/pipeline asset, camera và shadow map. |
| Bóng nhiều răng cưa | Shadow map resolution, bias/normal bias, cascade, khoảng cách. | Tinh chỉnh có kiểm soát; tránh bias lớn gây bóng tách chân. |
| Nhân vật động không ăn sáng giống môi trường | Baked GI nhưng thiếu/đặt sai Light Probes hoặc shader không nhận dữ liệu. | Light Probes, lightmap, material và renderer settings. |
| Kim loại tối dù đèn rất mạnh | Thiếu Reflection Probe/skybox hoặc exposure khác. | Reflection environment, metallic/smoothness và camera. |
| Area Light không có tác dụng lúc Play | Pipeline chỉ hỗ trợ bake hoặc loại Area/shape không hỗ trợ realtime. | Kiểm tra Built-in/URP/HDRP version và light mode. |
| Emission sáng nhưng không rọi tường | Emission/Bloom không tự tương đương realtime GI. | Thêm light thực hoặc baked GI theo yêu cầu. |
| Đèn trông khác trong Android build | Quality/pipeline asset, shadow settings, shader variants, GPU/light limits. | Log build/settings, so screenshot và Profile thiết bị. |
| FPS tụt khi bật bóng | Shadow maps/casters quá nhiều hoặc resolution lớn. | GPU Profiler/Frame Debugger; so on/off riêng shadow. |
| Đèn mới không ảnh hưởng vật thể | Culling mask, rendering layer, limit Additional Lights, shader hoặc vật ngoài Range. | Các mask, renderer, asset/pipeline, camera và sample point. |

## 11. Bài thực hành: chiếu sáng hành lang và đèn pin

**Tình huống giả định:** Game Unity 3D có một sân ngoài trời nối với hành lang dài **12 m**, rộng **4 m**, cao **3 m**. Sân dùng một Directional Light làm mặt trời; hành lang có **6 bóng đèn trần tĩnh** cách đều nhau; Player có một đèn pin xoay theo camera. Game nhắm **60 FPS trên PC** và **30 FPS trên Android phổ thông**, dùng URP. Quy ước **1 Unity unit = 1 mét**.

**Thông số thử ban đầu:** mỗi đèn trần được biểu diễn bằng Point Light, Range `4 m`, bóng Realtime đang bật; đèn pin là Spot Light Range `8 m`, Spot Angle `50°`. Nhóm muốn giảm chi phí bóng nhưng vẫn đảm bảo Player nhìn thấy cửa cuối hành lang. Các số chỉ là đầu bài thực hành, không phải đề xuất mặc định cho production.

### Yêu cầu

1. Chọn loại Light cho **mặt trời, bóng trần, đèn pin**; giải thích tại sao không dùng cùng Point Light cho tất cả.
2. Nếu nguồn điểm lý tưởng `800 lm` phát đẳng hướng, tính illuminance tham khảo tại `2 m` và `4 m`, cùng tỷ lệ giữa hai giá trị. Nêu ít nhất **ba lý do** Pixel trong URP không nhất thiết theo đúng hai số lux này.
3. Với đèn pin Spot Angle `50°` và khoảng cách vuông góc trục `h = 3 m`, ước lượng **bán kính vùng nón** tại mặt phẳng vuông góc trục đó, giả sử Range đủ lớn.
4. Đề xuất lựa chọn **Realtime/Baked/Mixed** cho sáu bóng trần và cho đèn pin; nếu NPC động đi qua vùng baked, cần chuẩn bị dữ liệu gì để NPC không bị tách khỏi ánh sáng?
5. Lập hai cấu hình A/B nhằm giảm shadow cost trên Android nhưng giữ được định hướng ánh sáng; liệt kê ít nhất **sáu metric/test**.
6. Khi bật Spot Light mà tường không tạo bóng, hãy kiểm tra theo thứ tự: Light range/cone, Shadow Type, mesh cast/receive shadows, pipeline/quality và shader/camera.
7. Thiết kế một bảng log có **Unity/URP version, target platform, quality, resolution, lights active, shadow settings, p95 frame, GPU time, screenshot reference**.

### Gợi ý tự đối chiếu

- Directional mô phỏng mặt trời không suy giảm theo khoảng cách; Point hợp nguồn trần tỏa quanh vị trí; Spot hợp đèn pin có hướng và hình nón.
- Với nguồn lý tưởng `800 lm`: `E(2) = 800/(4π×4) ≈ 15,92 lux`; `E(4) = 800/(4π×16) ≈ 3,98 lux`. Xa gấp đôi nhận **1/4** trong mô hình. URP có thể có attenuation cutoff, ánh sáng môi trường, bóng, normal/góc bề mặt, exposure khác, và Intensity trong Inspector không tự là lumen.
- `r = 3 × tan(25°) ≈ 1,40 m`; đường kính tiết diện khoảng **2,80 m**. Đây là hình học Spot, không đồng nghĩa độ sáng đều.
- Bóng trần tĩnh nên thử **Baked/Mixed** (theo yêu cầu bóng trên NPC); đèn pin quay theo camera cần **Realtime**. NPC dùng **Light Probes** hoặc giải pháp nhận gián tiếp thích hợp; nếu cần bóng động của NPC từ đèn trần, xem Mixed mode/shadow giải pháp theo URP version.
- Phương án A: sáu Point realtime có shadows. Phương án B: bóng trần đóng góp baked, chỉ đèn pin của Player realtime đổ bóng; hoặc giữ một vài light quan trọng realtime và tắt shadow những light phụ. Giữ scene/camera/quality tương đương và đo lại.
- Nếu số liệu FPS tốt nhưng cửa cuối hành lang tối khiến gameplay khó, chưa thể chốt cấu hình B; phải đạt cả **mục tiêu thị giác/gameplay** lẫn ngân sách kỹ thuật.

## 12. Checklist thiết kế ánh sáng trước khi phát hành

- [ ] Mỗi nguồn sáng đã có **ý định rõ ràng**: Directional, Point, Spot hoặc Area đúng hình học.
- [ ] Range của Point/Spot được dùng để giới hạn ảnh hưởng, không nhầm là intensity hoặc shadow distance.
- [ ] Spot Angle được hiểu là góc mở; kiểm tra vùng rìa nón và khoảng cách đến mục tiêu.
- [ ] Biết **nghịch đảo bình phương là mô hình nguồn điểm lý tưởng**, không phải cam kết kết quả shader Unity ở mọi khoảng cách.
- [ ] Đã xác định đơn vị cường độ theo **pipeline/phiên bản**; không nhầm lumen, candela và lux.
- [ ] Color, temperature và exposure được tách khỏi thao tác tăng intensity.
- [ ] Realtime/Baked/Mixed được chọn theo tính động và khả năng nhận sáng/bóng của object.
- [ ] Light Probes, Reflection Probes, GI/ambient được cấu hình phù hợp với vật liệu và NPC.
- [ ] Shadow Type, distance, bias, resolution, cascades và quality được thử trên scene thực.
- [ ] Emission/VFX không bị giả định thay thế đèn thật hoặc tự tạo dynamic GI.
- [ ] Các Light Layers/Culling Mask và Additional Lights settings đúng pipeline/target.
- [ ] Đã so ảnh với cùng exposure, vật liệu, camera và ánh sáng môi trường, không sửa nhiều biến cùng lúc.
- [ ] Đã đo CPU/GPU, p95/p99 frame time, shadow passes và memory trong player build trên PC/Android.
- [ ] Có phương án fallback cho máy thấp và quy trình test regression ánh sáng sau mỗi thay đổi lớn.

**Ghi nhớ:** **Loại đèn** xác định hình học và hướng phát sáng; **Range/Spot Angle** xác định vùng ảnh hưởng; **attenuation** xác định ánh sáng giảm theo khoảng cách/góc như thế nào; **Realtime/Baked/Mixed** xác định phần tính toán xảy ra khi chơi hay khi build. Một cấu hình tốt phải phù hợp bố cục, vật liệu và gameplay, rồi được xác nhận bằng ánh sáng thực và số đo trên thiết bị đích.

## Tài liệu tham khảo chính thức

- [Unity Manual — Lighting](https://docs.unity3d.com/Manual/Lighting.html): khái niệm và các thành phần chiếu sáng của Unity.
- [Unity Manual — Light component](https://docs.unity3d.com/Manual/class-Light.html): loại đèn, màu, intensity, range và shadows của Built-in/Editor.
- [Unity Scripting API — Light](https://docs.unity3d.com/ScriptReference/Light.html): `Light.type`, `range`, `spotAngle`, `intensity`, `shadows`.
- [Unity Manual — Lightmapping](https://docs.unity3d.com/Manual/Lightmapping.html): baked lightmaps và cách sử dụng.
- [Unity Manual — Light Probes](https://docs.unity3d.com/Manual/LightProbes.html): dữ liệu chiếu sáng cho vật thể di động.
- [Unity Manual — Reflection Probes](https://docs.unity3d.com/Manual/ReflectionProbes.html): phản xạ môi trường trên vật liệu.
- [Unity URP Manual](https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.0/manual/index.html): Additional Lights, shadows, lighting và renderer settings.
- [Unity HDRP Manual](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/index.html): shape lights, photometric units và lighting features.
- [Unity Manual — Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html): kiểm tra lighting/shadow passes.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU/GPU và frame time trên thiết bị đích.

> Tên tùy chọn Light, đơn vị intensity, area-light support, mixed lighting modes và giới hạn Additional Lights thay đổi theo Unity/URP/HDRP version. Khi triển khai game thật, đọc tài liệu **đúng phiên bản Editor và package**, thử trong scene đại diện và xác minh trên player build của nền tảng phát hành.
