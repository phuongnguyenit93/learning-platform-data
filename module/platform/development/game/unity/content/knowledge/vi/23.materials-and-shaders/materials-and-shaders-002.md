# Thiết kế vật liệu PBR và các thông số bề mặt trong Unity

> **Chương:** Vật liệu và shader  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành game Unity bằng scene, GameObject, prefab và C#/MonoBehaviour; kết hợp đồ họa, ánh sáng, animation, vật lý, tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **Physically Based Rendering (PBR)** và quan hệ giữa màu bề mặt, phản xạ khuếch tán, phản xạ gương và độ nhám.
2. Cấu hình một vật liệu theo workflow **Metallic + Smoothness** phổ biến trong Unity; phân biệt cách hiểu cùng một tham số trên kim loại và phi kim.
3. Chọn đúng **albedo/base color, metallic, smoothness/roughness, normal, occlusion, emission** và các texture maps tương ứng.
4. Tránh sai sót do **sRGB vs Linear**, normal map import, đóng gói kênh texture và khác biệt giữa Built-in, URP, HDRP.
5. Thử biến thể vật liệu bằng C# mà không vô tình sửa **Material asset dùng chung** hoặc tạo hàng trăm bản sao runtime.
6. Kiểm tra tính hợp lý vật liệu dưới nhiều môi trường ánh sáng, ghi nhận thông số và đo GPU/memory trên PC/Android.

## 1. PBR là mô hình phản xạ có ràng buộc, không phải nút “làm đẹp”

Khi nhìn một quả bóng nhựa, một viên đá và một quả cầu thép dưới cùng nguồn sáng, chúng khác nhau không chỉ ở màu. **Bề mặt** quyết định ánh sáng phản xạ theo góc nào, mạnh hay yếu, rộng hay sắc; **môi trường** quyết định có gì để phản chiếu.

PBR là cách thiết kế shader/vật liệu nhằm mô phỏng những tính chất cơ bản của ánh sáng và vật liệu tương đối nhất quán, để một asset không cần chỉnh lại quá nhiều khi chuyển sang cảnh khác.

```text
Ánh sáng trực tiếp + ánh sáng/phản xạ môi trường
                          |
                          v
           Bề mặt có Normal + Base Color
                 /                  \
                v                    v
       Phần khuếch tán         Phần phản xạ gương
        (diffuse)                (specular)
                \                    /
                 \--- PBR shader ---/
                          |
                          v
                 Pixel trên màn hình
```

Các ý tưởng quan trọng:

- **Bảo toàn năng lượng:** mô hình phản xạ không được tạo ra nhiều năng lượng ánh sáng hơn đầu vào một cách vô lý; shader PBR có các ràng buộc để cân đối phần phản xạ.
- **Fresnel:** độ phản xạ thay đổi theo góc quan sát, thường mạnh hơn khi nhìn bề mặt ở góc xiên.
- **Microfacet:** bề mặt được mô hình hóa bởi vô số mặt nhỏ với hướng khác nhau; mức thô/nhẵn ảnh hưởng độ rộng vùng highlight.
- **Phân loại vật liệu:** kim loại và phi kim có đáp ứng phản xạ khác nhau; metallic map giúp phân biệt ngay trên từng pixel.

**PBR không có nghĩa photorealistic bắt buộc.** Game stylized vẫn hưởng lợi từ cách biểu diễn vật liệu nhất quán; nhà thiết kế có thể chủ động chọn màu, độ nhẵn và phong cách ánh sáng ngoài thực tế, miễn hiểu đánh đổi hình ảnh.

## 2. Các tham số cốt lõi

| Tham số | Điều khiển | Điều **không** nên nhầm |
| --- | --- | --- |
| **Base Color / Albedo** | Màu nền của vật liệu; ảnh hưởng diffuse ở phi kim và màu phản xạ kim loại tùy shader. | Không phải màu cuối cùng trong mọi ánh sáng. |
| **Metallic** | Mức biểu diễn tính chất kim loại (thường 0 phi kim, 1 kim loại). | Không phải slider “tăng độ bóng” cho nhựa. |
| **Smoothness** | Độ nhẵn của phân bố phản xạ: cao → highlight thường sắc/hẹp hơn. | Không phải độ sáng tổng thể hoặc độ phản chiếu môi trường có sẵn. |
| **Roughness** | Độ nhám: cao → phản xạ thường trải rộng hơn. | Không dùng trực tiếp như Smoothness nếu shader chờ phép đảo. |
| **Normal Map** | Thay đổi normal dùng khi shading, tạo cảm giác chi tiết lồi lõm nhỏ. | Không tự làm thay đổi silhouette hoặc collider 3D. |
| **Ambient Occlusion (AO)** | Mô tả che khuất môi trường tại những vùng lõm/khe. | Không thay shadow map cho vật thể khác hoặc chứng minh bề mặt thực sự gồ ghề. |
| **Emission** | Màu/cường độ bề mặt tự phát sáng trong shading. | Không tự động chiếu sáng mọi vật thể xung quanh trong mọi pipeline. |
| **Alpha / Surface Type** | Vật liệu đục, cắt alpha hoặc trong suốt theo shader. | Transparent không luôn có depth/sorting và chi phí giống Opaque. |

### 2.1. Màu của cùng một vật liệu không cố định

Một vật liệu nhựa trắng có `Base Color = white` vẫn có thể trông xám nếu thiếu ánh sáng, hoặc vàng dưới ánh đèn ấm. Một vật liệu kim loại đen mờ có thể gần như vô hình trong một môi trường không có gì để phản xạ. Vì thế hãy phân biệt:

- **Dữ liệu vật liệu:** base color, metallic, smoothness, normal.
- **Ánh sáng/cảnh:** light intensity, shadow, ambient lighting, reflection probes, skybox.
- **Hiển thị:** color space, exposure, tonemapping, post-processing, màn hình thiết bị.

Không sửa màu base color chỉ để “chữa” mọi hiện tượng quá tối khi nguyên nhân là thiếu reflection/environment lighting.

## 3. Metallic và Smoothness: hai trục độc lập

### 3.1. Metallic = 0 hay 1?

Trong workflow **metallic**, hai đầu mút đại diện cho:

| Metallic | Loại bề mặt điển hình | Hành vi khái quát |
| --- | --- | --- |
| `0` | Gỗ, nhựa, vải, gốm, đá, da. | Có phản xạ khuếch tán, đồng thời có phản xạ gương phi kim. |
| `1` | Nhôm, thép, đồng, vàng không phủ lớp phi kim. | Phản xạ chủ yếu theo kiểu kim loại; màu base đóng góp vào màu phản xạ. |
| Giữa `0` và `1` | Vùng chuyển mask, phủ bẩn, pixel đã được lọc hoặc blend. | Có thể dùng theo nhu cầu texture workflow, nhưng vật liệu thực đồng nhất hiếm khi là “nửa kim loại”. |

Ở góc nhìn gần trực diện, nhiều bề mặt **phi kim** có hệ số phản xạ gương xấp xỉ **4%** (F0 ≈ 0,04) trong mô hình PBR phổ biến, dù chi tiết phụ thuộc vật liệu/shader. **Phi kim không có nghĩa phản xạ gương bằng 0.** Kim loại có phản xạ màu và hệ số phản xạ khác; không nên biến một vật gỗ thành metallic 1 chỉ để nhìn bóng hơn.

**Ví dụ:** Một thanh kiếm có lưỡi thép, cán gỗ và lớp sơn. Metallic map của lưỡi có thể gần 1; cán gỗ và sơn gần 0. Một mesh/model dùng **nhiều vật liệu hoặc texture mask** có thể thể hiện cả hai nhóm trên những vùng khác nhau.

### 3.2. Smoothness đối ứng với Roughness

Với workflow Unity dựa trên Smoothness, quy tắc ý niệm thường là:

\[
\text{Smoothness} \approx 1 - \text{Roughness}
\]

| Roughness đầu vào | Smoothness tương ứng | Cảm giác highlight |
| ---: | ---: | --- |
| 0,10 | 0,90 | Sắc, hẹp, như bề mặt đánh bóng. |
| 0,35 | 0,65 | Bề mặt khá mịn, highlight vừa. |
| 0,70 | 0,30 | Thô, phản xạ trải rộng, ít sắc. |
| 0,90 | 0,10 | Rất nhám. |

Phép đảo này là **quy ước chuyển dữ liệu thường gặp**, không khẳng định mọi shader có cùng hàm remap microfacet hoặc texture sampling. **Không đưa roughness map từ phần mềm DCC vào ô Smoothness rồi mong kết quả giống nhau** nếu shader yêu cầu giá trị đảo. Cần kiểm tra cách alpha/mask được đóng gói trong pipeline đang dùng.

### 3.3. Cùng metallic nhưng smoothness khác nhau

Một quả cầu kim loại có `Metallic = 1`:

- `Smoothness = 0,15`: phản chiếu môi trường mờ, trải rộng; cảm giác kim loại bị chà nhám hoặc oxy hóa.
- `Smoothness = 0,85`: highlight sắc, phản chiếu vật xung quanh rõ hơn nếu có reflection data.

Một quả cầu nhựa có `Metallic = 0` cũng có thể `Smoothness = 0,85`: nhựa bóng **vẫn là phi kim**. Đó là minh chứng metallic và smoothness không nên dùng thay nhau.

**Cẩn thận với kim loại trơn trong scene tối:** tăng Smoothness có thể làm bề mặt trông **tối hơn ở một số góc** nếu phần highlight trở nên hẹp và không có reflection probe/sky sáng để phản chiếu. Không gọi hiện tượng đó là shader hỏng trước khi kiểm tra ánh sáng môi trường.

## 4. Các texture maps và cách import chính xác

Một vật liệu PBR thường nhận nhiều texture hơn ảnh màu. Nhầm **color texture** với **data texture** là nguồn lỗi phổ biến.

| Map | Nội dung | Kiểu xử lý/import cần lưu ý |
| --- | --- | --- |
| **Base Color / Albedo** | Màu nhìn thấy, thường không chứa bóng đổ/ánh sáng đã bake trực tiếp. | Texture màu thường dùng **sRGB**; kiểm tra alpha và tính chất shader. |
| **Metallic** | Độ kim loại tại pixel, chủ yếu vùng 0/1. | **Data map**: không áp phép biến đổi sRGB như màu thông thường. |
| **Smoothness / Roughness** | Mức nhẵn/nhám tại pixel. | **Data map**; nếu nguồn roughness thì chuyển phù hợp workflow. |
| **Normal** | Hướng normal được mã hóa trong tangent space hoặc format shader quy định. | Chọn **Normal Map** trong importer, đảm bảo tangent và strength đúng. |
| **Occlusion / AO** | Mức che khuất ở khe/lỗ/bề mặt gần nhau. | **Data map**; mức ảnh hưởng phụ thuộc shader/pipeline. |
| **Height / Parallax** | Thông tin độ cao tương đối. | Chỉ có tác dụng khi shader/hệ hiệu ứng hỗ trợ; không tự đổi collider. |
| **Emission Map** | Vùng nào phát sáng và màu phát sáng. | Là dữ liệu màu/emission theo shader, HDR intensity và pipeline. |

### 4.1. sRGB vs Linear: sai nhỏ trong Inspector, khác lớn trên hình

Texture **màu** thường được lưu dưới mã hóa sRGB để phù hợp ảnh quan sát; pipeline trong **Linear Color Space** sẽ xử lý chuyển đổi phù hợp khi sampling. Texture **dữ liệu số học** (metallic, roughness, AO, mask) phải giữ ý nghĩa giá trị của từng kênh.

**Ví dụ trực giác:** Một texel giá trị mã hóa `0,5` trong texture sRGB được decode sang linear thành khoảng **0,214** (theo hàm chuyển sRGB chuẩn), không còn `0,5`. Nếu người tạo map muốn mức roughness thực là 0,5 mà dữ liệu bị decode như ảnh màu, vật liệu có thể nhẵn bất thường.

Do đó khi import:

- Base color/albedo color image: thông thường bật tùy chọn **sRGB (Color Texture)**.
- Metallic, AO, roughness/smoothness và generic mask: **data map**, thường tắt sRGB nếu importer/format cho phép.
- Normal: đặt **Texture Type = Normal map** để Unity xử lý format/giải mã normal phù hợp; đừng mặc định chỉnh như albedo.

Không tắt sRGB của **mọi** texture một cách máy móc: emission color và base color cần được thiết lập đúng workflow. Với data map được **đóng gói chung các kênh**, tất cả kênh cần thống nhất cách xử lý dữ liệu; không pack một kênh base color sRGB vào cùng texture dữ liệu mask trừ khi shader tự xử lý thật rõ.

### 4.2. Normal Map không phải Height Map

Normal map làm thay đổi **hướng normal cho phép tính ánh sáng**, thường giúp viên gạch trông có rãnh khi nhìn gần. Nó **không tăng số polygon** và không làm mép ngoài của viên gạch gồ ghề. Với góc nhìn xiên, thiếu hình học thật có thể khiến normal map trông phẳng.

Kiểm tra:

1. Texture được import là **Normal map**, không phải Default color texture.
2. Phần mềm tạo normal map xuất đúng **hệ trục/kênh xanh lục** mà shader mong đợi; nếu rãnh bị đảo thành gờ, cần xác minh quy ước chứ không chỉ đổi hướng ánh sáng.
3. Mesh có **UV và tangent** hợp lệ cho tangent-space normal map.
4. Normal strength không quá lớn gây highlight lố, nhất là khi kết hợp smoothness cao.
5. Khi scale mesh không đều, normal/tangent và hình học có thể cho cảm giác khác dự kiến.

### 4.3. Channel packing: không có một sơ đồ chung cho mọi pipeline

Để giảm số texture được sampling và lượng dữ liệu, các mask thường được **đóng gói** vào nhiều kênh R/G/B/A của một texture. Nhưng **sơ đồ kênh phụ thuộc shader/pipeline**:

| Pipeline/shader mẫu | Quy ước phổ biến cần xác minh | Cảnh báo |
| --- | --- | --- |
| **Built-in Standard (Metallic workflow)** | Metallic thường ở **R**, Smoothness ở **A** của MetallicGlossMap. | Nếu texture không có alpha đúng, mức smoothness có thể sai. |
| **URP Lit (Metallic workflow)** | Metallic có thể ở kênh **R** và Smoothness đọc từ alpha của texture hoặc nguồn khác theo Inspector. | Kiểm tra lựa chọn **Smoothness Source** và asset/shader version; AO thường là map riêng. |
| **HDRP Lit** | Mask Map phổ biến: **R = Metallic**, **G = AO**, **B = Detail Mask**, **A = Smoothness**. | Đây **không phải** cấu trúc tương đương hoàn toàn với URP/Built-in. |

**Ví dụ lỗi migration:** dùng trực tiếp HDRP Mask Map trong URP Lit mà không đổi shader/mapping có thể khiến AO và smoothness không còn đúng. Cần kiểm tra Inspector của shader **đang được material sử dụng**, không suy tên file `_mask` là mọi thứ sẽ khớp.

### 4.4. Compression cũng làm sai thông số bề mặt

Metallic và smoothness rất nhạy với dải giá trị và lỗi nén: mảng roughness chuyển sắc có thể xuất hiện **banding**, normal map có thể sinh artefact trên mobile do texture compression không phù hợp. Cần kiểm tra:

- Texture format cho **PC/Android**, hỗ trợ GPU và alpha channel nếu Smoothness nằm ở A.
- Độ phân giải map tương ứng **mật độ texel** trên vật thể, không luôn cần 4K.
- Mipmap/filtering cho normal và roughness: nhìn từ xa có thể biến đổi cảm giác phản xạ.
- Không dùng alpha của base color cho roughness nếu shader/asset đang cần alpha để tạo cutout/transparent mà không có thiết kế packing rõ.

## 5. Ánh sáng và reflection quyết định chất lượng PBR

Shader PBR cần dữ liệu để phản xạ. Nếu đặt một quả cầu kim loại vào scene trống không có skybox/reflection probe hoặc ánh sáng môi trường hợp lý, nó khó thể hiện kim loại dù **Metallic = 1**.

### 5.1. Ba nguồn quan trọng

| Nguồn | Tác động | Kiểm tra |
| --- | --- | --- |
| **Direct Lighting** | Highlight từ Directional/Point/Spot Light, bóng và hình dạng vùng sáng. | Cường độ, màu, shadow, normal và vị trí đèn. |
| **Ambient/GI** | Chiếu sáng gián tiếp và phần khuếch tán môi trường. | Lighting Settings, baked/real-time GI theo pipeline. |
| **Environment Reflection** | Phản chiếu môi trường đặc biệt quan trọng với kim loại. | Skybox/reflection probe, độ phân giải cubemap và blending. |

**Reflection Probe** có thể hỗ trợ vật liệu phản chiếu cảnh, nhưng probe không tự phản ánh mọi thay đổi động nếu không được cập nhật theo quy trình phù hợp. Phản xạ dựa trên probe thường là xấp xỉ; với gương/kim loại rất nhẵn có thể lộ sai lệch vị trí so với phản xạ chính xác.

### 5.2. Emission không đồng nghĩa “đèn”

Tăng emission khiến mặt vật liệu trông tự sáng. Với **Bloom** được thiết lập đúng, nó có thể tạo quầng sáng trên ảnh. Tuy nhiên:

- Không mặc định vật phát emission sẽ tự chiếu sáng các vật xung quanh theo thời gian thực.
- Tác động lên **GI/baking** phụ thuộc shader, pipeline, lighting settings và cách cập nhật.
- Emission HDR với cường độ lớn có thể tăng vùng sáng mạnh sau tonemapping, nhưng không bảo đảm môi trường sáng thực sự.

Khi làm đèn neon, nên tách **phần bề mặt tự sáng**, **nguồn light chiếu môi trường** (nếu cần), và **hậu kỳ Bloom**. Ba thứ phục vụ các mục tiêu khác nhau.

### 5.3. Exposure và tonemapping

Màu Base Color nhập trong Inspector không nhất thiết xuất ra màn hình với cùng RGB. Trong pipeline có HDR/exposure/tonemapping, giá trị vật liệu sẽ trải qua quá trình ánh sáng và hiển thị. Nếu cần so sánh hai vật liệu công bằng, đặt chúng trong **cùng scene, cùng camera, cùng exposure**.

## 6. Thực hành tạo Material PBR trên URP

Ví dụ dùng **URP Lit** để dễ quan sát; phần bên dưới chỉ rõ sự khác biệt khi dùng Built-in Standard hoặc HDRP Lit.

### 6.1. Chuẩn bị scene đo

```text
PbrMaterialLab
├── Lighting
│   ├── DirectionalLight
│   ├── ReflectionProbe
│   └── Environment (skybox / lighting)
├── MaterialSamples
│   ├── Sphere_Plastic
│   ├── Sphere_PaintedMetal
│   ├── Sphere_BrushedMetal
│   ├── Sphere_PolishedMetal
│   └── Sphere_Stone
├── GrayFloor
└── MainCamera
```

Các sphere có **cùng mesh, scale, UV**, đặt cạnh nhau và nhận nguồn sáng giống nhau. Camera đứng yên để tiện chụp screenshot. Một Reflection Probe có nội dung hợp lý giúp dễ đánh giá smoothness. Nếu không dùng probe, hãy đảm bảo môi trường phản chiếu thực sự có dữ liệu phù hợp.

### 6.2. Tạo và cấu hình

1. Mở Project ở **URP** đã thiết lập đúng trong Graphics/Quality; shader **Universal Render Pipeline/Lit** cần pipeline tương thích.
2. Tạo Material asset `M_Plastic`, chọn URP Lit, đặt Surface Type **Opaque**.
3. Đặt Base Map/Base Color phù hợp (ví dụ nhựa đỏ), **Metallic = 0**, Smoothness = 0,75.
4. Nhân bản material thành `M_BrushedMetal`; đổi Base Color sang màu xám sáng/chất liệu tham chiếu, **Metallic = 1**, Smoothness ≈ 0,3.
5. Nhân bản thành `M_PolishedMetal`, giữ Metallic = 1, tăng Smoothness ≈ 0,9.
6. Tạo `M_Stone`, Metallic = 0, Smoothness ≈ 0,15, thêm normal/AO nếu nguồn dữ liệu có.
7. Kéo từng material lên sphere, quan sát **vùng highlight, phản chiếu, độ tối và cảm giác bề mặt**. Không đổi light/camera giữa các lần so sánh.

| Material thử | Base Color (minh họa) | Metallic | Smoothness | Mục tiêu quan sát |
| --- | --- | ---: | ---: | --- |
| Nhựa đỏ bóng | Đỏ | 0 | 0,75 | Diffuse có màu và highlight phi kim. |
| Kim loại chà | Xám | 1 | 0,30 | Phản chiếu rộng/mờ. |
| Kim loại đánh bóng | Xám | 1 | 0,90 | Phản chiếu sắc trong môi trường đủ sáng. |
| Đá | Xám nâu | 0 | 0,15 | Diffuse rõ, ít highlight sắc. |

**Chú ý:** đây chỉ là dải số để học quan sát; vật liệu chính xác như thép không gỉ, đồng, vàng, nhựa phủ sơn phải dựa vào ảnh tham chiếu và workflow art. Một quả cầu “kim loại được sơn” có **lớp sơn phi kim ở bề mặt**, vì vậy không nên tự đặt Metallic = 1 chỉ vì lõi bên trong bằng kim loại.

### 6.3. Nếu dùng Built-in hoặc HDRP

| Việc cần làm | Built-in Standard | URP Lit | HDRP Lit |
| --- | --- | --- | --- |
| Chọn shader | `Standard` với Metallic workflow. | `Universal Render Pipeline/Lit`. | `HDRP/Lit` hoặc shader phù hợp HDRP. |
| Nhập Base Color/Map | Albedo. | Base Map/Base Color. | Base Color/Map theo Inspector. |
| Nhập Metallic/Smoothness | Metallic slider hoặc MetallicGlossMap; Smoothness có nguồn/kênh tùy cấu hình. | Metallic/Smoothness và source theo URP Lit. | Metallic, Smoothness và Mask Map theo HDRP Lit. |
| Normal/AO | Normal Map và Occlusion tương ứng. | Normal Map và Occlusion Map. | Normal Map, AO thường nằm trong Mask Map. |
| Lighting/reflections | Reflection Probe, baked/real-time theo Built-in. | Lighting/Reflection Probe/Volumes theo URP. | Lighting/Volumes/reflections theo HDRP. |

**Đừng chuyển shader bằng cách chỉ đổi dropdown rồi giữ nguyên mọi texture slot**. Một material cần được **chuyển và kiểm tra lại** vì texture packing, shader properties, ánh sáng và tính năng của các pipeline không hoàn toàn giống nhau.

## 7. C# thay tham số của một Renderer mà không sửa Material asset

Một nhu cầu gameplay phổ biến là đổi màu/độ nhẵn của vật khi được nhặt, bị bẩn hoặc kích hoạt skill. Sai lầm thường gặp là:

```csharp
// Tránh dùng nếu không chủ đích sửa asset dùng chung:
renderer.sharedMaterial.SetFloat("_Metallic", 1f);
```

`sharedMaterial` có thể trỏ đến **Material asset chung của nhiều prefab/Renderer**. Thay trực tiếp thuộc tính của đối tượng đó sẽ ảnh hưởng tất cả những nơi sử dụng và trong Editor có rủi ro để lại thay đổi ngoài ý định.

### 7.1. Demo material instance riêng

Tạo file **`PbrSurfaceRuntimeDemo.cs`**, gắn vào sphere có **một material slot**. Script tự tạo một material runtime từ template/asset, gán cho riêng Renderer này rồi hủy khi GameObject bị destroy.

```csharp
using UnityEngine;

[RequireComponent(typeof(Renderer))]
public sealed class PbrSurfaceRuntimeDemo : MonoBehaviour
{
    private static readonly int BaseColorId =
        Shader.PropertyToID("_BaseColor");
    private static readonly int LegacyColorId =
        Shader.PropertyToID("_Color");
    private static readonly int MetallicId =
        Shader.PropertyToID("_Metallic");
    private static readonly int SmoothnessId =
        Shader.PropertyToID("_Smoothness");
    private static readonly int GlossinessId =
        Shader.PropertyToID("_Glossiness");

    [Header("Optional: leave empty to copy current material")]
    [SerializeField] private Material template;

    [Header("Surface")]
    [SerializeField] private Color baseColor = Color.gray;
    [SerializeField, Range(0f, 1f)] private float metallic;
    [SerializeField, Range(0f, 1f)] private float smoothness = 0.65f;

    private Renderer targetRenderer;
    private Material originalMaterial;
    private Material runtimeMaterial;

    private void Awake()
    {
        targetRenderer = GetComponent<Renderer>();
        originalMaterial = targetRenderer.sharedMaterial;

        Material source = template != null
            ? template : originalMaterial;

        if (source == null)
        {
            Debug.LogError("Renderer cần Material nguồn.", this);
            enabled = false;
            return;
        }

        // Bản sao không ghi lên Material asset trong Project.
        runtimeMaterial = new Material(source);
        runtimeMaterial.name = source.name + " (Runtime)";
        targetRenderer.material = runtimeMaterial;

        ApplySurface();
    }

    [ContextMenu("Apply PBR Surface")]
    public void ApplySurface()
    {
        if (runtimeMaterial == null) return;

        // Built-in Standard thường là _Color;
        // URP/HDRP Lit thường có _BaseColor.
        if (runtimeMaterial.HasProperty(BaseColorId))
            runtimeMaterial.SetColor(BaseColorId, baseColor);
        else if (runtimeMaterial.HasProperty(LegacyColorId))
            runtimeMaterial.SetColor(LegacyColorId, baseColor);

        if (runtimeMaterial.HasProperty(MetallicId))
            runtimeMaterial.SetFloat(MetallicId, metallic);

        if (runtimeMaterial.HasProperty(SmoothnessId))
            runtimeMaterial.SetFloat(SmoothnessId, smoothness);
        else if (runtimeMaterial.HasProperty(GlossinessId))
            runtimeMaterial.SetFloat(GlossinessId, smoothness);
    }

    // Gameplay/UI gọi khi muốn đổi bề mặt tạm thời.
    public void SetSurface(float newMetallic, float newSmoothness)
    {
        metallic = Mathf.Clamp01(newMetallic);
        smoothness = Mathf.Clamp01(newSmoothness);
        ApplySurface();
    }

    private void OnDestroy()
    {
        if (runtimeMaterial == null) return;

        // Trả reference cũ trước khi hủy material runtime.
        if (targetRenderer != null)
            targetRenderer.sharedMaterial = originalMaterial;

        Destroy(runtimeMaterial);
        runtimeMaterial = null;
    }
}
```

**Cách thử:** gán `M_Plastic` vào sphere, kéo script vào cùng object; Play và gọi `SetSurface(0f, 0.2f)` hay `SetSurface(1f, 0.9f)` từ một nút UI/gameplay controller. Trong Editor có thể dùng **Apply PBR Surface** từ context menu khi Play để áp lại các field thay đổi qua Inspector. Khi thoát Play, asset `M_Plastic` không được bị thay thuộc tính vì script chỉ thao tác với bản sao runtime.

### 7.2. Những giới hạn của ví dụ

- Ví dụ giả định **một material slot** trên Renderer; nếu mesh có nhiều submeshes/materials, cần lấy, quản lý và khôi phục đúng từng slot.
- Tên shader property khác nhau giữa các shader. `HasProperty` cho phép code bỏ qua property không có, nhưng **không bảo đảm** kết quả hình ảnh đúng nếu shader sử dụng một **metallic map/mask** hoặc keyword/cấu hình khác. Demo nên dùng material **không gán metallic mask map** để thấy tác động slider rõ.
- `_Smoothness` trong URP/HDRP và `_Glossiness` trong Built-in Standard là tên phổ biến, **không phải hợp đồng cho mọi custom Shader Graph**.
- Nếu object từ pool **chỉ OnDisable rồi OnEnable**, `Awake` không chạy lại; cần thêm cơ chế reset thuộc tính theo session nếu game muốn trở về preset cũ ở mỗi lượt spawn.
- Tạo một Material instance **tốn memory và có thể tăng số biến thể batching**. Đừng tạo mới trong `Update` hay mỗi lần nhận damage; reuse cùng instance cho đến lúc destroy.
- `Destroy` phù hợp khi chạy trong Play Mode. Công cụ Editor chạy ngoài Play Mode phải có vòng đời riêng và API hủy phù hợp, không sao chép nguyên ví dụ runtime vào Editor script.

### 7.3. MaterialPropertyBlock và SRP Batcher

Một lựa chọn khác là **MaterialPropertyBlock (MPB)**: đưa một số giá trị **theo Renderer** mà không nhân bản Material asset. Tuy nhiên không thể kết luận “MPB luôn tối ưu hơn tạo material”:

| Cách | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| **Dùng chung Material asset** | Ít bản sao, dễ quản lý các đối tượng giống nhau. | Không được đổi trực tiếp asset trong runtime nếu chỉ muốn tác động một instance. |
| **Material instance riêng** | Giá trị độc lập, dễ test; phù hợp ít biến thể. | Tốn memory nếu quá nhiều; có thể tăng state changes/material variants. |
| **MaterialPropertyBlock** | Ghi per-renderer data mà không clone material cho mỗi object. | **Có thể làm Renderer không tương thích SRP Batcher** trong URP/HDRP; phải benchmark cách này với GPU Instancing và shader thực tế. |

Nếu hàng trăm NPC chỉ đổi màu áo, hãy cân nhắc **palette/material variants giới hạn**, GPU instancing, texture lookup hoặc MPB theo cấu hình pipeline. Chọn dựa trên Profiler/Frame Debugger, không dựa vào tên API “PropertyBlock” nghe có vẻ nhẹ hơn.

## 8. Quy trình tạo texture PBR từ phần mềm DCC

Một asset 3D điển hình có thể được làm trong Blender/Substance Painter hoặc công cụ tương đương. Đường đi hợp lý:

```text
Mesh + UV + Tangents
        |
        v
Author textures (BaseColor, Metallic, Roughness, Normal, AO)
        |
        v
Export với preset đúng mục tiêu (URP/HDRP/Built-in)
        |
        v
Unity Import Settings: sRGB / Normal / Compression
        |
        v
Material + Shader đúng pipeline
        |
        v
Calibration scene -> Prefab -> Device build
```

### 8.1. Checklist bàn giao artist → Unity developer

| Dữ liệu bàn giao | Cần ghi rõ |
| --- | --- |
| **Shader target** | URP Lit, HDRP Lit, Built-in Standard hay Shader Graph custom. |
| **Texture packing** | Kênh R/G/B/A mang thông tin nào? Roughness có cần invert? |
| **Color space** | Map nào là màu, map nào là dữ liệu? |
| **Normal convention** | Tangent-space format; có cần invert green channel hay không? |
| **Scale/UV** | Kích thước vật, UV seams, texel density và tile/repeat. |
| **Lighting assumptions** | Ảnh tham chiếu chụp dưới điều kiện nào? |
| **Supported platforms** | Compression/alpha/normal formats dành cho PC/Android. |

Nếu shader Graph custom có property reference khác `_Metallic` hay `_BaseColor`, hãy cung cấp **tên reference chính xác** và tài liệu sử dụng; không dựa vào label hiển thị trong Inspector.

### 8.2. Vì sao không bake mọi bóng vào Base Color?

Nếu texture albedo đã vẽ bóng đậm theo một hướng, khi nhân vật quay hoặc scene đổi ánh sáng sẽ xảy ra hiện tượng **double lighting**: bóng được sơn sẵn cộng thêm bóng runtime. Trong workflow PBR thông thường, base color nên mô tả màu bề mặt, không chứa ánh sáng trực tiếp đã đóng băng, trừ khi art direction hoặc shader được thiết kế có chủ đích cho điều đó.

AO dùng để biểu diễn che khuất ở khe hẹp, **không** dùng như bản đồ bóng hướng mặt trời. Với game stylized, có thể cố ý thêm gradient màu và shadow painted, nhưng cần ghi rõ để việc kiểm tra vật liệu không áp sai tiêu chí photorealistic.

## 9. Đo tính nhất quán bằng Material Calibration Scene

Trước khi duyệt một material cho prefab, hãy thử với **ba điều kiện ánh sáng**:

1. **Neutral daylight:** đèn trắng, sky/reflection sáng, exposure chốt.
2. **Warm indoor:** đèn vàng/ít ánh sáng tự nhiên, có reflection hợp lý.
3. **Low-light:** ít direct light, nhưng vẫn có môi trường phản xạ xác định để không đánh đồng “thiếu probe” với “material sai”.

Giữ **cùng renderer, mesh, camera/lens, texture import và pipeline**. Nếu phải đổi exposure giữa các scene, ghi giá trị để không so một ảnh sáng/ảnh tối một cách thiếu công bằng.

### 9.1. Ma trận thử các tham số

| Mẫu | Metallic | Smoothness | Kết quả cần quan sát |
| --- | ---: | ---: | --- |
| A | 0 | 0,2 | Phi kim nhám, phản xạ gương rộng/yếu hơn. |
| B | 0 | 0,9 | Phi kim bóng, highlight sắc và Fresnel. |
| C | 1 | 0,2 | Kim loại nhám, phản xạ mờ/trải rộng. |
| D | 1 | 0,9 | Kim loại bóng, rõ môi trường nếu reflection hợp lệ. |

**Không chỉ nhìn một góc:** xoay camera hoặc đối tượng để xem Fresnel và phản xạ. Kiểm tra từ gần và xa để phát hiện artefact mipmap/normal/compression. Với nhiều material gần giống, tạo screenshot cùng góc camera và đánh giá bởi art lead theo reference.

### 9.2. Ghi thông số dùng để tái lập

```text
MaterialId: M_GuardArmor_01
Shader: Universal Render Pipeline/Lit
Pipeline: URP (đúng package version của dự án)
Base Color: từ art reference
Metallic: 0.85 (mask/giá trị hiệu lực cần xác định)
Smoothness: 0.55
Normal Map: T_Armor_N, normal import
AO: T_Armor_AO, data map
Lighting Test: PbrMaterialLab, NeutralDaylight
Device Test: PC + Android target
Status: cần kiểm tra visual + performance
```

Các số trên là **dữ kiện ghi mẫu**, không phải bộ giá trị vật lý chuẩn của “armor”. Nếu là **sơn phủ trên giáp kim loại**, bề mặt nhìn thấy thường nên được mô tả là phi kim đối với lớp sơn; metallic map có thể phân tách vùng kim loại bị trầy lộ ra.

## 10. Hiệu năng: vật liệu PBR có giá bao nhiêu?

Chi phí không nằm ở một slider Metallic. Nó phụ thuộc shader variants, texture fetches, độ phân giải, overdraw, ánh sáng, reflection, shadow và phần cứng.

| Thành phần | Chi phí có thể phát sinh | Hướng đo/cải thiện |
| --- | --- | --- |
| **Texture maps** | VRAM, băng thông, sampling, load/streaming. | Dùng resolution đủ, compression theo platform, packing thích hợp. |
| **Normal/height effects** | Thêm phép tính shader và texture lookup. | Chỉ dùng khi asset/camera distance cần; không áp parallax mạnh lên vật nhỏ. |
| **Ánh sáng/bóng** | Shading nhiều lights, shadow maps và passes. | Giảm lights/shadow theo giá trị thị giác; đo trong scene thật. |
| **Reflection** | Cubemap/probe memory, cập nhật probe runtime, đôi khi hiệu ứng screen-space bổ sung. | Chọn probe tĩnh/baked khi phù hợp; tránh cập nhật mọi frame. |
| **Transparency** | Overdraw, sorting, đôi khi không có depth write. | Ưu tiên opaque/cutout khi đúng hình ảnh và đo GPU. |
| **Material variants** | State changes, shader variants, batching kém. | Dùng chung material nơi có thể; hạn chế tạo nhiều instance không cần. |
| **Shader complexity** | ALU/sampling cost, shader compilation/variants. | Xem shader graph, pass và GPU profile trên thiết bị. |

### 10.1. Phép tính bộ nhớ đơn giản

Texture RGBA32 kích thước `1024 × 1024` không nén chứa:

\[
1024 \times 1024 \times 4 = 4\,194\,304\ \text{bytes}
\approx 4\ \text{MiB}
\]

Nếu material dùng **BaseColor + Normal + Metallic/Roughness mask + AO**, cả bốn texture đều là RGBA32 1024² không nén, riêng pixel cấp cao nhất đã khoảng **16 MiB** trước mipmaps, overhead và tài nguyên render khác. Có mipmaps đầy đủ, tổng số pixel mỗi texture 2D thường tăng thêm khoảng **một phần ba**. Đây là **ước lượng lý thuyết**, không phải dung lượng luôn có trong build/runtime vì định dạng nén, channel packing, texture streaming và thiết bị khác nhau.

**Bài học:** map chất lượng cao không miễn phí. Một vật thể nhỏ chỉ chiếm 40 pixel trên màn hình có thể không cần bốn map 2K độc lập. Trước khi xóa map để tiết kiệm, hãy thử screenshot chất lượng chấp nhận được trên target.

### 10.2. Phương pháp profile

1. Dùng scene đại diện với **nhiều prefab cùng loại**, camera distance và ánh sáng thực của game.
2. Chạy **player build** trên PC/Android mục tiêu; Editor không thay thế đo trên thiết bị.
3. Sử dụng **Profiler (CPU/GPU/Memory)**, Frame Debugger và công cụ GPU platform khi có.
4. Ghi p95/p99 frame time, GPU frame time, số passes/SetPass, texture memory, render target memory.
5. Thay **một biến**: normal on/off, smoothness mask on/off, shader variant, texture resolution, reflection probe update.
6. So sánh **hình ảnh + hiệu năng** cùng lúc. Không chấp nhận giảm 2 ms nhưng làm mất vùng bóng đặc trưng của art direction.

Với game nhắm **60 FPS**, ngân sách trung bình **toàn frame** khoảng `1000 / 60 = 16,67 ms`. Không có một con số “material PBR được dùng tối đa 1 ms” áp dụng mọi game. CPU và GPU có thể làm việc chồng nhau; không cộng tùy tiện thời gian của các thread/marker.

## 11. Lỗi thường gặp và cách điều tra

| Hiện tượng | Nguyên nhân thường gặp | Kiểm tra trước |
| --- | --- | --- |
| Material hồng | Shader không tương thích pipeline hoặc compile lỗi. | Pipeline đang dùng, shader target, Console, material converter. |
| Metal trông đen trong scene | Thiếu environment reflection/probe hoặc lighting không có vật để phản chiếu. | Skybox, Reflection Probe, camera exposure. |
| Nhựa quá bóng như kim loại | Metallic bị đặt 1 hoặc mask map đọc nhầm kênh. | Metallic value/map và shader workflow. |
| Highlight quá mờ/sắc | Nhầm roughness với smoothness hoặc mask alpha sai. | Kiểm tra phép đảo, map packing và source field. |
| Normal map nổi ngược | Green channel/convention không phù hợp hoặc import sai kiểu. | Normal Map import, shader normal strength, kiểm tra dưới ánh sáng đổi hướng. |
| Bề mặt xỉn/tối bất thường | AO quá mạnh, texture sRGB data map sai, ánh sáng yếu. | Texture Import sRGB, AO, lighting exposure. |
| Cùng material nhìn khác giữa scene | Light, reflection, exposure, color grading hoặc pipeline khác. | Đặt vào calibration scene, so Lighting/Volume. |
| Metallic mask biến dạng trên mobile | Compression/alpha channel và texture format không phù hợp. | Android override, mask A, device screenshot. |
| Vật nhìn phẳng dù có normal map | Normal quá nhẹ, thiếu tangent, UV sai hoặc nhìn rất xa. | Mesh tangent/UV, normal strength, mipmaps. |
| Emission sáng nhưng không rọi lên tường | Bề mặt tự phát sáng không tự tạo dynamic GI/light. | Kiểm tra GI/baking/Light/Volume Bloom. |
| Vật xuyên suốt/lỗi sorting | Đặt Transparent nhầm với Opaque/Cutout; depth/sorting khác. | Surface Type, alpha, Render Queue và shader pass. |
| Một NPC đổi màu thì mọi NPC đổi | Script sửa trực tiếp `renderer.sharedMaterial`. | Tách material instance hoặc thiết kế per-renderer data. |
| Đổi material tạo giật và memory tăng | Tạo `new Material` liên tục hoặc không hủy instance. | Profiler Memory, lifecycle/pooling, reuse. |
| MPB làm CPU render chậm trong URP | Renderer mất khả năng dùng SRP Batcher theo cấu hình shader. | SRP Batcher/Frame Debugger, so phương án material/instancing. |

## 12. Bài thực hành: giáp, nhựa và đá trong một scene

**Bối cảnh giả định:** Game Unity 3D có ba prefab: `GuardArmor` (giáp với phần thép trần và phần sơn phủ), `HealthPickup` (viên nhựa đỏ phát sáng nhẹ khi được nhặt) và `CaveStone` (đá bề mặt nhám). Game dự định phát hành PC và Android dùng URP. Scene `PbrMaterialLab` có một Directional Light, skybox, Reflection Probe và camera cố định. Nhóm muốn tạo vật liệu PBR hợp lý **mà không vô tình sửa asset dùng chung** khi bật/tắt hiệu ứng pickup.

### 12.1. Dữ kiện thí nghiệm

| Mẫu | Metallic vùng bề mặt | Roughness tác giả cung cấp | Smoothness cần dùng theo phép đảo minh họa |
| --- | ---: | ---: | ---: |
| Cán nhựa pickup | 0 | 0,25 | ? |
| Thép giáp bị chà nhám | 1 | 0,65 | ? |
| Phần sơn phủ của giáp | 0 | 0,40 | ? |
| Đá hang | 0 | 0,85 | ? |

Texture `T_Guard_MRA` do artist xuất chứa kênh **R = Metallic, G = Roughness, B = AO** (không có alpha Smoothness), trong khi material URP Lit đang dùng workflow metallic/smoothness. Bộ art muốn thử shader theo chuẩn URP và giới hạn texture memory trên Android.

**Yêu cầu:**

1. Tính Smoothness cho bốn mẫu theo `1 - Roughness` và giải thích khi nào phép đảo cần kiểm tra lại trong shader thực tế.
2. Giải thích vì sao **sơn phủ** nằm trên kim loại nhưng vùng nhìn thấy vẫn có thể Metallic = 0; Metallic map cần phản ánh vùng lộ thép ra sao?
3. Với `T_Guard_MRA`, bạn cần làm gì trước khi dùng như metallic/smoothness mask trong URP Lit? Vì sao không kéo thẳng map này vào mọi ô texture?
4. Phân loại BaseColor, Metallic/Roughness/AO, Normal và Emission theo **sRGB hoặc data map**.
5. Dựng scene so sánh hai sphere metallic = 1 nhưng smoothness 0,2 và 0,9; mô tả hiệu ứng khi **có** và **không có** reflection environment.
6. Dùng `PbrSurfaceRuntimeDemo` để đổi Smoothness của một HealthPickup instance; chứng minh asset nguồn và những pickup khác không thay đổi.
7. Đề xuất tối thiểu **sáu test** gồm mask alpha, normal orientation, scene ánh sáng khác, shader migration, pool/respawn, Build Android, texture memory và p95 GPU frame time.

### 12.2. Gợi ý tự đối chiếu

- Nhựa: `1 - 0,25 = 0,75`; thép chà: `1 - 0,65 = 0,35`; sơn phủ: `1 - 0,40 = 0,60`; đá: `1 - 0,85 = 0,15`.
- Sơn phủ là **bề mặt phi kim** dù vật liệu bên dưới bằng thép. Chỉ vùng thép lộ ra mới gần Metallic = 1; vùng sơn còn nguyên gần 0.
- Map `R = Metallic, G = Roughness, B = AO` cần **chuyển/đóng gói lại theo shader mục tiêu**: Smoothness có thể phải là `1 - G` vào kênh A phù hợp, AO vào map riêng nếu shader URP Lit yêu cầu. Kiểm tra Inspector/source của phiên bản URP; không coi MRA là MetallicGlossMap giống hệt.
- BaseColor và màu Emission thông thường là **color data**; Metallic/Roughness/AO là **linear data maps**; Normal phải import đúng **Normal Map**. Kiểm tra color space/format theo shader thật.
- Smoothness 0,9 tạo phản xạ sắc hơn 0,2 **khi có môi trường phản chiếu**; thiếu reflection data khiến kết quả tối hoặc khó phân biệt.
- Thay material instance riêng, đo Profiler và test trên Android; không chỉ xem màn hình Editor.

## 13. Checklist trước khi chốt vật liệu PBR

- [ ] Đã xác định shader/pipeline **Built-in Standard, URP Lit, HDRP Lit hay Shader Graph custom**.
- [ ] Base Color phản ánh màu bề mặt; không vô tình bake bóng trực tiếp vào albedo nếu không có chủ ý.
- [ ] Phân biệt **kim loại/phi kim**; không dùng Metallic thay cho Smoothness.
- [ ] Roughness và Smoothness được chuyển đúng chiều theo workflow của shader.
- [ ] Texture data map không bị sampling với chuyển đổi sRGB như texture màu.
- [ ] Normal map được import đúng type, có UV/tangent và kiểm tra hướng normal.
- [ ] Channel packing R/G/B/A đúng shader đang dùng, đặc biệt khi chuyển URP ↔ HDRP.
- [ ] AO, emission, transparency được sử dụng có chủ đích và có giới hạn.
- [ ] Đã kiểm tra direct lighting, GI/ambient, Reflection Probe, exposure và tonemapping.
- [ ] Đã so vật liệu dưới nhiều ánh sáng và góc camera trong calibration scene.
- [ ] Không chỉnh `sharedMaterial` asset dùng chung trong runtime khi chỉ muốn đổi một đối tượng.
- [ ] Material instances/MPB được dùng theo lifecycle, pooling và batching phù hợp.
- [ ] Shader/material đạt chất lượng sau build đúng render pipeline trên PC/Android.
- [ ] Texture memory, shader complexity, GPU frame time và visual quality đạt ngân sách thiết bị đích.

**Ghi nhớ:** PBR là cách mô tả phản xạ bề mặt **có quy luật**, không phải một bộ slider tăng “độ đẹp”. Muốn một material ổn định giữa nhiều scene, phải hiểu **Metallic, Smoothness/Roughness, BaseColor, Normal, AO**, nhập đúng dữ liệu màu và mask, bố trí môi trường phản xạ phù hợp, rồi kiểm tra trên pipeline và thiết bị phát hành. **Cùng một giá trị trong Inspector không bảo đảm cùng hình ảnh** khi shader, ánh sáng, tonemapping hoặc nền tảng khác nhau.

## Tài liệu tham khảo chính thức

- [Unity Manual — Physically Based Shading](https://docs.unity3d.com/Manual/StandardShaderMaterialCharts.html): biểu đồ và giá trị tham khảo của Standard Shader.
- [Unity Manual — Standard Shader (Metallic workflow)](https://docs.unity3d.com/Manual/StandardShaderMetallic.html): Metallic và Smoothness của Built-in.
- [Unity Manual — Standard Shader Normal Map](https://docs.unity3d.com/Manual/StandardShaderMaterialParameterNormalMap.html): ý nghĩa normal map và quy trình sử dụng.
- [Unity URP — Lit Shader](https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.0/manual/lit-shader.html): thuộc tính Lit, metallic/smoothness và texture maps.
- [Unity HDRP — Lit Shader](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/Lit-Shader.html): HDRP Lit, Mask Map, vật liệu và các thuộc tính.
- [Unity Manual — Linear or Gamma Color Space](https://docs.unity3d.com/Manual/LinearLighting.html): xử lý dữ liệu màu và lighting.
- [Unity Scripting API — Renderer.material](https://docs.unity3d.com/ScriptReference/Renderer-material.html): bản material của Renderer và vòng đời instance.
- [Unity Scripting API — Renderer.sharedMaterial](https://docs.unity3d.com/ScriptReference/Renderer-sharedMaterial.html): phân biệt asset dùng chung.
- [Unity Scripting API — MaterialPropertyBlock](https://docs.unity3d.com/ScriptReference/MaterialPropertyBlock.html): truyền dữ liệu per-renderer và các lưu ý hiệu năng.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU/GPU/memory trên thiết bị đích.

> Tên shader property, texture packing, SRP Batcher và công cụ chuyển material phụ thuộc Unity/URP/HDRP version. Trước khi áp dụng vào sản phẩm thật, cần đối chiếu tài liệu **đúng phiên bản Editor/package**, kiểm tra shader đang dùng và xác minh bằng player build trên nền tảng mục tiêu.
