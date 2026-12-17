# Sử dụng light probe và reflection probe

## Mục tiêu học tập

Trong một game Unity, nền nhà và tường có thể được chiếu sáng rất đẹp bằng **baked lighting**, nhưng nhân vật đi qua căn phòng lại trông như được chiếu bởi ánh sáng không liên quan đến môi trường. Một thanh kiếm bóng loáng có thể phản chiếu skybox ngoài trời dù đang nằm trong hầm tối. Hai vấn đề này có nguyên nhân khác nhau và được giải quyết bằng hai công cụ khác nhau: **Light Probe** và **Reflection Probe**.

Bài thuộc chương **Ánh sáng** của module **GAME_UNITY**, gắn với scene, GameObject/prefab, Material/Shader, C# và MonoBehaviour, hình ảnh và phép đo hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể:

1. Phân biệt lightmap, Light Probe và Reflection Probe theo **loại ánh sáng và đối tượng nhận**.
2. Tạo **Light Probe Group**, phân bố mẫu ánh sáng trong không gian và bake dữ liệu cho nhân vật di chuyển.
3. Gắn Renderer của prefab vào probe, kiểm soát **Light Probe Usage, Probe Anchor** và những giới hạn khi vật thể lớn.
4. Tạo Reflection Probe **Baked, Custom hoặc Realtime** để phản xạ thay đổi theo khu vực.
5. Thiết lập **box volume, blend, importance, box projection** với sự chú ý tới render pipeline.
6. Chẩn đoán probe thiếu dữ liệu, phản xạ không đúng, scene additive và các lỗi thường gặp bằng Inspector/C#.
7. Đo chi phí bake, bộ nhớ và cập nhật reflection probe trên PC/mobile thay vì mặc định mọi probe đều miễn phí.

> **Nguyên tắc:** Light Probe giúp một bề mặt nhận **ánh sáng khuếch tán gián tiếp** phù hợp vị trí; Reflection Probe cung cấp **hình ảnh môi trường phản chiếu** cho shader tương ứng. Cả hai không thay thế đèn realtime, bóng động hay phản xạ gương chính xác.

---

## 1. Lightmap, Light Probe và Reflection Probe khác gì nhau?

| Công cụ | Lưu thông tin gì? | Thường được dùng cho | Giới hạn chính |
| --- | --- | --- | --- |
| **Lightmap** | Thông tin chiếu sáng đã bake tại các bề mặt (texture theo UV lightmap). | Tường, sàn, công trình tĩnh có Contribute GI. | Không tự cập nhật khi hình học/ánh sáng thay đổi lúc chơi. |
| **Light Probe** | Ánh sáng tới từ các hướng tại **các điểm mẫu trong không gian**, biểu diễn bằng Spherical Harmonics (SH) tần số thấp. | Nhân vật/NPC/đồ vật di động cần nhận ánh sáng môi trường, đặc biệt ánh sáng dội. | Không tạo phản xạ chi tiết và không tự tạo bóng tiếp xúc động chính xác. |
| **Reflection Probe** | Ảnh môi trường nhìn theo nhiều hướng, thường là **cubemap sáu mặt**. | Vật liệu có phản xạ specular: kim loại, sơn bóng, kính được shader hỗ trợ. | Phản xạ xấp xỉ từ vị trí thu ảnh; không tương đương gương phẳng hoặc ray tracing. |
| **Realtime Light** | Chiếu sáng trực tiếp được tính trong gameplay. | Đèn pin, đèn chuyển động, bóng động. | Có chi phí theo số đèn, shader, shadow và pipeline. |

~~~mermaid
flowchart TD
    Scene["Scene: đèn, tường, đồ vật"] --> Bake["Bake lighting"]
    Bake --> LM["Lightmap: texel trên tường/sàn"]
    Bake --> LP["Light Probes: mẫu SH trong không gian"]
    Scene --> RP["Reflection Probe: cubemap môi trường"]
    LP --> Dynamic["Nhân vật Dynamic: diffuse GI"]
    RP --> Specular["Vật liệu bóng: specular phản xạ"]
    LM --> Static["Tường/sàn tĩnh"]
    Direct["Realtime/Mixed lights"] --> Dynamic
    Direct --> Static
    Dynamic --> Image["Ảnh cuối trên Camera"]
    Specular --> Image
    Static --> Image
~~~

**Ví dụ thực tế:** ánh sáng vàng từ đèn trong phòng dội lên giáp của Player là đóng góp **diffuse/indirect** mà Light Probes có thể mô phỏng. Hình tường/cửa phản chiếu lên bề mặt giáp kim loại bóng lại đến từ **Reflection Probe** hoặc một kỹ thuật reflection khác. Bật một trong hai chưa chắc khắc phục được cả hai lỗi.

### Hai loại thông tin đều bị ràng buộc bởi thời điểm thu dữ liệu

**Baked** nghĩa là cảnh được lấy mẫu khi tạo Lighting Data trong Editor; thay vị trí một bức tường hoặc đổi màu đèn sau khi bake **không tự cập nhật dữ liệu đã lưu**. Trong khi đó, Reflection Probe **Realtime** có thể thu lại cubemap lúc game chạy, nhưng phải trả chi phí render nhiều hướng. Đừng nhầm việc một đối tượng có thể *di chuyển và sử dụng dữ liệu probe* với việc *dữ liệu probe tự đổi theo mọi chuyển động*.

## 2. Light Probe lưu ánh sáng theo hướng như thế nào?

Một Light Probe **không lưu một ảnh màu đầy đủ** của phòng. Thay vào đó, Unity dùng hệ số **Spherical Harmonics bậc thấp**, biểu diễn xấp xỉ ánh sáng tới theo hướng. Với mô hình truyền thống, shader có thể đánh giá chiếu sáng khuếch tán từ các hệ số đó theo normal của bề mặt.

Ở mức trực giác:

\[
L_{\mathrm{diffuse}}(\mathbf n)
\approx \sum_{i=0}^{8} c_i\,Y_i(\mathbf n)
\]

Trong đó `Y_i` là các hàm cơ sở SH theo hướng normal `n`; các hệ số `c_i` được lưu riêng cho từng kênh màu. Đây là **mô hình minh họa khai triển SH**, không phải toàn bộ phương trình shading mà URP/HDRP thực thi. Nó lý giải vì sao Light Probe có thể thể hiện ánh sáng tới từ phía cửa sổ hoặc tường đỏ nhưng không tái hiện hình ảnh phản xạ sắc nét.

### Nội suy giữa các điểm probe

~~~text
Nhìn từ trên xuống một hành lang:

Phòng lạnh xanh       Cửa ra vào        Phòng đèn ấm
  ●     ●      ●       ●       ●      ●      ●
  ●     ●      ●    [Player]    ●      ●      ●
  ●     ●      ●       ●       ●      ●      ●

● = điểm Light Probe chứa dữ liệu đã bake.
~~~

Với **Light Probe Group truyền thống**, Unity dựng cấu trúc **tetrahedra** từ các probe được bake. Khi Player di chuyển, Renderer lấy dữ liệu tại các probe xung quanh và nội suy theo vị trí mẫu, tạo sự chuyển sắc ánh sáng.

- Nếu probe quá thưa tại cửa ngăn phòng xanh/đỏ, ánh sáng có thể chuyển quá đột ngột hoặc trộn sai.
- Nếu mọi probe đều nằm cùng một mặt phẳng trên sàn, mạng mẫu trong **không gian 3D** có thể không mô tả đúng ánh sáng ở tầng đầu/vai.
- Nếu Player rời xa vùng có mẫu phù hợp, kết quả có thể thiếu chính xác hoặc dùng phép ngoại suy/fallback tùy hệ thống.

**Giá trị tại mỗi điểm** được bake theo dữ liệu lighting hiện hành; **số lượng probe lớn** có thể tăng chi phí bake, dữ liệu lưu và công việc tái phân chia tetrahedra. Mục tiêu là đặt mẫu nơi ánh sáng **biến thiên có ý nghĩa**, không rải số lượng tối đa ở mọi góc.

Nguồn: [Light Probes](https://docs.unity3d.com/Manual/LightProbes.html), [LightProbes API](https://docs.unity3d.com/6000.0/ScriptReference/LightProbes.html).

## 3. Tạo Light Probe Group cho một scene

### 3.1. Dựng scene thực hành

Tạo scene 3D `SCN_ProbeLab` bằng URP hoặc Built-in phù hợp dự án:

~~~text
SCN_ProbeLab
├── Room_Warm
│   ├── Walls/Floor (Contribute GI, materials phù hợp)
│   └── Light_Warm (Baked hoặc Mixed)
├── Room_Cool
│   ├── Walls/Floor (Contribute GI)
│   └── Light_Cool (Baked hoặc Mixed)
├── Corridor
├── LightProbeGroup_Rooms
├── ReflectionProbe_Warm
├── ReflectionProbe_Cool
├── Player (spawned prefab, không bake vào lightmap tĩnh)
└── MainCamera
~~~

Hai phòng có **màu ánh sáng khác nhau** và nối bằng hành lang đủ dài để quan sát sự chuyển vùng. Tạo Player hoặc Sphere có **Material Lit**, còn tường/sàn dùng vật liệu tương đối sáng, không bị phủ hoàn toàn bởi các shader Unlit.

### 3.2. Đặt probe theo nơi ánh sáng biến đổi

1. Tạo Empty GameObject tên `LightProbeGroup_Rooms`.
2. Thêm **Light Probe Group** qua **Component > Rendering > Light Probe Group** (tên menu có thể khác theo phiên bản).
3. Vào chế độ **Edit Light Probes**, thêm điểm theo đường Player có thể đi qua.
4. Đặt các điểm **trong không gian trống**, không xuyên sâu vào tường, sàn, trần hoặc mesh chắn.
5. Bổ sung lớp điểm tại độ cao phù hợp thân nhân vật, chẳng hạn gần chân, ngực và đầu tùy scale scene.
6. Tăng mật độ ở **cửa ra vào, mép vùng bóng, sát cửa sổ và nơi ánh sáng đổi màu**; giảm mật độ ở vùng lớn có ánh sáng tương đối đồng đều.
7. Dùng Gizmo trong Scene view để xem điểm probe, tránh probe trùng vị trí và khoảng cách bất thường.

**Ví dụ khoảng cách thử nghiệm, không phải chuẩn Unity:** với phòng cao 3 m, thử các tầng ở `y = 0,5 m`, `1,5 m` và `2,5 m`, mật độ ngang 1–2 m ở khu chuyển màu, có thể thưa hơn ở vùng đều sáng. Đây là **tọa độ theo scale học tập**; bản cuối phải tinh chỉnh theo kích thước nhân vật, bố trí đồ vật và chất lượng bake.

### 3.3. Bake và lưu Lighting Data

1. Kiểm tra **Project Settings > Graphics/Quality** để xác định pipeline thực sự đang chạy.
2. Với bề mặt tĩnh, bật **Contribute GI** theo quy trình pipeline/Editor; chọn **Light Mode Baked hoặc Mixed** ở các đèn cần có đóng góp bake.
3. Mở **Window > Rendering > Lighting**, kiểm tra **Lighting Settings** và chế độ baked GI.
4. Chọn **Generate Lighting** (hoặc thao tác bake tương đương của phiên bản) và để quá trình hoàn thành.
5. Lưu scene cùng **Lighting Data Asset** và các tệp liên quan trong version control theo quy trình nhóm.
6. Mở Game view/Play Mode: kéo nhân vật qua cửa phòng và quan sát màu ánh sáng gián tiếp trên áo/giáp.

**Chỉ đặt các chấm probe chưa tạo dữ liệu SH hữu ích.** Nếu chưa bake, chưa có lighting data phù hợp hoặc shader không sử dụng probe, kết quả có thể chỉ là ambient chung. Đồng thời, đèn Realtime riêng vẫn có thể ảnh hưởng Player; muốn so sánh probe rõ ràng hãy giữ các thành phần ánh sáng khác cố định giữa hai lần thử.

Nguồn: [Place Light Probes with the Editor](https://docs.unity.cn/6000.6/Documentation/Manual/class-LightProbeGroup.html), [Lighting window reference](https://docs.unity.com/en-us/engine/6000.0/manual/lighting-overview/lighting-reference/lighting-window).

## 4. Cho nhân vật di động nhận ánh sáng từ Light Probe

Chọn MeshRenderer hoặc SkinnedMeshRenderer của Player, tìm mục **Light Probes/Light Probe Usage**.

| Chế độ | Ý nghĩa khái quát | Khi dùng |
| --- | --- | --- |
| **Off** | Không lấy ánh sáng từ mạng probe; shader có thể nhận ambient fallback của scene. | Đối tượng không dùng probe hoặc cần so sánh. |
| **Blend Probes** | Nội suy ánh sáng từ các Light Probes tại vị trí mẫu của Renderer. | Player, NPC, props di động kích thước thường. |
| **Use Proxy Volume** | Lấy mẫu nhiều vị trí trong một vùng 3D thay vì một điểm đại diện. | Object chuyển động rất lớn, **nếu pipeline hỗ trợ LPPV**. |
| **Custom Provided** | Dữ liệu probe do hệ thống bên ngoài cung cấp cho shader qua MaterialPropertyBlock. | Rendering tùy biến có chủ đích, không phải lựa chọn mặc định. |

**Đừng nhầm Light Probe Usage với Reflection Probe Usage:** hai property độc lập có thể đặt trên cùng một Renderer.

### 4.1. Probe Anchor và giới hạn lấy mẫu một điểm

Thông thường Unity dùng vị trí gần **tâm bounds của Renderer** để chọn probe. Với object có hình dạng dài hoặc pivot ở vị trí không phù hợp, bạn có thể gán **Probe Anchor** là một Transform khác:

~~~text
PlayerRoot
├── ProbeAnchor (Empty Transform ở vùng thân, di chuyển cùng Player)
└── Visual
    └── SkinnedMeshRenderer
        ├── Light Probe Usage = Blend Probes
        └── Probe Anchor → PlayerRoot/ProbeAnchor
~~~

**Điểm quan trọng:** Probe Anchor chỉ đổi **vị trí lấy mẫu**, không giúp Unity tự lấy nhiều probe cho mọi phần của object. Nếu một con tàu dài 20 m đi qua hai phòng, ánh sáng của toàn tàu có thể vẫn nhìn như được lấy từ một điểm ở giữa.

**Light Probe Proxy Volume (LPPV)** có thể giúp object lớn có biến thiên chiếu sáng dọc theo thể tích. Tuy nhiên **hỗ trợ LPPV tùy pipeline**, và tính năng này không nên xem là mặc định tương thích URP. Đặc biệt trong Unity 6, với URP/HDRP hãy xem **Adaptive Probe Volumes (APV)** khi cần lấy mẫu không gian chính xác hơn. Kiểm tra feature comparison của phiên bản dự án trước khi chọn LPPV.

Nguồn: [Renderer.probeAnchor](https://docs.unity3d.com/6000.0/ScriptReference/Renderer-probeAnchor.html), [LightProbeUsage](https://docs.unity3d.com/6000.0/ScriptReference/Rendering.LightProbeUsage.html), [Render pipeline feature comparison](https://docs.unity.com/en-us/engine/6000.6/manual/render-pipelines/choose-a-render-pipeline/feature-comparison).

### 4.2. Static vs Dynamic: quy tắc cần hiểu

- **Tường/sàn tĩnh** được bake lightmap nếu cấu hình đúng; chúng nhận ánh sáng theo texel của bề mặt.
- **Player di động** dùng Light Probes để hòa vào môi trường baked và có thể nhận ánh sáng trực tiếp realtime/mixed theo mode của đèn, shader và pipeline.
- Light Probes không phải **Light component** phát bóng động. Nếu Player đi sát tường mà thiếu bóng tiếp xúc, cần xem shadow settings, mixed light mode, contact shadow/SSAO hoặc giải pháp thích hợp khác.
- Đối tượng có **MeshRenderer bật Blend Probes** chưa đủ nếu không có dữ liệu bake và shader Lit phù hợp.

## 5. Reflection Probe: ảnh môi trường để tạo phản xạ

Reflection Probe ghi lại góc nhìn **toàn hướng** từ một điểm thành cubemap, thường sáu mặt ±X/±Y/±Z. Shader hỗ trợ specular/reflections sẽ dùng cubemap này để ước lượng màu môi trường được phản chiếu theo hướng nhìn, normal và mức độ nhẵn của vật liệu.

~~~text
             +Y
              ↑
      -X ← [Reflection Probe] → +X
              ↓
             -Y
      Đồng thời thu hướng +Z và -Z.

Cubemap (6 faces)
    ↓
Material Lit/Reflective: normal + view + roughness/smoothness
    ↓
Phản xạ môi trường trên giáp, kim loại, sơn bóng
~~~

Một vật liệu **Unlit** thông thường không tự phản chiếu môi trường chỉ vì bạn thêm Reflection Probe. Hãy dùng một shader **Lit/PBR** có hỗ trợ reflection probe và đủ mức Smoothness để nhìn thấy thay đổi. Normal map, metallic, smoothness, ánh sáng, tone mapping và reflection settings đều ảnh hưởng mức độ rõ nét.

### 5.1. Ba kiểu Reflection Probe

| Loại | Dữ liệu đến từ đâu? | Trường hợp điển hình | Đổi lại |
| --- | --- | --- | --- |
| **Baked** | Cubemap được tạo trước trong Editor. | Phòng tĩnh, môi trường ít thay đổi, thiết bị cần tiết kiệm GPU. | Không phản ánh chuyển động runtime mới. |
| **Custom** | Cubemap do nghệ sĩ cung cấp hoặc ảnh capture theo cấu hình. | Phong cách nghệ thuật, muốn chủ động phản xạ. | Không tự cập nhật mọi thay đổi trong scene. |
| **Realtime** | Unity thu lại cubemap khi chạy theo Refresh Mode. | Cửa lớn mở/đóng, vật phản xạ nhìn thấy thay đổi quan trọng. | Tốn CPU/GPU/bộ nhớ/render nhiều hướng; phải hạn chế cập nhật. |

Với **Baked**, nội dung captured phụ thuộc các đối tượng được đánh dấu phù hợp, thường là **Reflection Probe Static**, và các giới hạn culling của probe. **Custom** có thể lưu cubemap do bạn cung cấp hoặc một ảnh đã bake; nếu có tùy chọn thu dynamic objects khi bake, đó vẫn chỉ là **snapshot** tại thời điểm bake, không phải phản xạ realtime.

### 5.2. Tạo và bake Reflection Probe

1. Tạo một Empty GameObject tên `ReflectionProbe_Warm`, thêm **Reflection Probe** qua menu Rendering.
2. Đặt probe gần **vị trí tiêu biểu của phòng**; một vị trí sai sau bức tường có thể chụp cảnh không đại diện cho vật thể phản xạ.
3. Thiết lập **Box Size** và **Box Offset/Center** bao vùng mà probe nên ảnh hưởng.
4. Chọn **Type = Baked**, đặt cubemap resolution, HDR, Culling Mask, Near/Far và tham số theo chất lượng.
5. Bake probe trong Inspector hoặc chọn **Generate Lighting / Bake Reflection Probes** theo phiên bản Editor.
6. Tạo Sphere với Material Lit, tăng Smoothness/Metallic đủ để phản xạ rõ, rồi đặt Sphere vào box volume.
7. Lặp lại với `ReflectionProbe_Cool` trong phòng thứ hai, cho hai box có vùng chuyển tiếp phù hợp.

Reflection Probe có **culling mask riêng cho thứ được capture**; nó **không giống Camera.cullingMask** và cũng không phải điều kiện duy nhất xác định object nào được hưởng cubemap. Đồng thời, Renderer có tùy chọn **Reflection Probes/Reflection Probe Usage**; nếu đặt **Off**, shader thường dùng fallback/environment reflection thay vì local probes.

Nguồn: [Reflection Probes](https://docs.unity.com/en-us/engine/6000.6/manual/lighting-overview/reflections/reflection-probes), [Reflection Probe Inspector](https://docs.unity.com/en-us/engine/6000.5/manual/lighting-overview/reflections/class-reflection-probe).

## 6. Vùng ảnh hưởng, blending và box projection

### 6.1. Volume và Importance

Mỗi Reflection Probe có một **box volume** để đánh dấu khu vực ảnh hưởng. Khi nhiều probe chồng nhau, pipeline quyết định sự pha trộn dựa trên các tham số như **Importance, Blend Distance, mức độ phủ và các quy tắc riêng**.

Ví dụ:

~~~text
Phòng A (ánh ấm)              Phòng B (ánh lạnh)
┌──────────────────┐    ┌──────────────────┐
│ Reflection A     │    │ Reflection B     │
│   [   box A     ├────┤     box B   ]   │
└──────────────────┘    └──────────────────┘
                   ↑
          Vùng chuyển tiếp có thể blend
~~~

- **Importance** thường giúp chọn probe nào được ưu tiên trong khu vực chồng lấn.
- **Blend Distance** xác định khoảng chuyển tiếp trong box (tùy pipeline); thay đổi nó có thể làm độ phản xạ từ probe chuyển dần thay vì “bật” ngay ở mép.
- Nếu ngoài mọi local Reflection Probe, shader có thể quay về **environment/skybox reflection** theo cấu hình.
- Không bảo đảm mọi pipeline dùng chính xác cùng cách chọn probe.

**URP Unity 6:** tài liệu URP mô tả tính đóng góp local reflection probe **theo pixel** trong box volume và ảnh hưởng bởi Blend Distance. Bật/tắt **Reflection Probe Blending** và **Box Projection** ở URP Asset tương ứng. Tài liệu cũng nêu giới hạn số local probes được dùng đồng thời trong mô hình cụ thể, vì vậy không nên xếp quá nhiều box chồng nhau với mong muốn mọi probe đều cộng lại không giới hạn.

**Built-in:** cài đặt blending/box projection theo Graphics tier, cùng **Reflection Probes** trên Renderer. **HDRP:** có hệ thống reflection hierarchy, proxy volume và nhiều lựa chọn khác; kiểm tra chính sách reflection của HDRP thay vì chép nguyên các thiết lập URP.

Nguồn: [Reflection Probes in URP](https://docs.unity.com/en-us/engine/6000.0/manual/lighting-overview/lighting/reflection-probes/introduction), [ReflectionProbeUsage](https://docs.unity3d.com/6000.0/ScriptReference/Rendering.ReflectionProbeUsage.html).

### 6.2. Box Projection giúp gì trong phòng kín?

Cubemap thông thường được dùng như môi trường ở **khoảng cách vô hạn**: khi Player dịch vài mét trong phòng, hình tường trên vật bóng có thể không đổi phối cảnh đúng như thực tế.

**Box Projection** ước lượng vị trí các tường/hình học nằm trên box để tạo cảm giác phản xạ thay đổi theo vị trí đối tượng. Nó thường hữu ích cho **phòng hình hộp**, hành lang, cabin hoặc showroom.

- Điều chỉnh Box Size gần khớp không gian thật.
- Bật **Box Projection** ở Reflection Probe, và với URP phải bật tính năng tương ứng ở URP Asset.
- Không kỳ vọng mô hình này xử lý chính xác phòng cong, gương phẳng, vật thể chuyển động chi tiết hay phản xạ lồng nhau.

**Một Reflection Probe không phải planar mirror.** Với gương soi mặt, hãy xem planar reflections hoặc kỹ thuật chuyên biệt mà pipeline/hardware hỗ trợ; cubemap thu từ một điểm không thể cho phản xạ hình học chính xác ở mọi vị trí camera.

## 7. Realtime Reflection Probe: cập nhật có ngân sách

Realtime probe phải render lại môi trường theo nhiều hướng; nếu chọn **Refresh Mode = Every Frame** cho nhiều probe có độ phân giải cao, chi phí có thể tăng rất mạnh. Trong Inspector thường có:

- **On Awake:** thu một lần khi probe kích hoạt, phù hợp nội dung thay đổi rất ít sau khi scene bắt đầu.
- **Every Frame:** liên tục cập nhật; chỉ phù hợp khi thật sự cần và đã đo.
- **Via Scripting:** chỉ cập nhật khi code yêu cầu, ví dụ sau khi một cửa lớn mở.
- **Time Slicing:** chia việc cập nhật cubemap qua nhiều frame để giảm spike, đổi lại độ trễ trước khi ảnh mới hoàn thiện.

### 7.1. Ví dụ C#: cập nhật khi có sự kiện

Tạo `RealtimeReflectionRefresh.cs`, gắn cùng GameObject với Reflection Probe. Trong Inspector đặt **Type = Realtime**, **Refresh Mode = Via Scripting**, chọn Time Slicing phù hợp.

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.Rendering;

[RequireComponent(typeof(ReflectionProbe))]
public sealed class RealtimeReflectionRefresh : MonoBehaviour
{
    private ReflectionProbe probe;
    private bool refreshing;

    private void Awake()
    {
        probe = GetComponent<ReflectionProbe>();
    }

    // Có thể gắn vào UnityEvent khi cửa lớn mở xong.
    public void RequestRefresh()
    {
        if (!isActiveAndEnabled || refreshing || probe == null)
            return;

        if (probe.mode != ReflectionProbeMode.Realtime ||
            probe.refreshMode != ReflectionProbeRefreshMode.ViaScripting)
        {
            Debug.LogWarning(
                "Cần Realtime + Via Scripting ở Reflection Probe.",
                this);
            return;
        }

        StartCoroutine(RefreshRoutine());
    }

    private IEnumerator RefreshRoutine()
    {
        refreshing = true;

        int renderId = probe.RenderProbe();

        // Khi Time Slicing được bật, ảnh mới có thể cần
        // nhiều frame để hoàn thành.
        while (probe != null && !probe.IsFinishedRendering(renderId))
            yield return null;

        refreshing = false;
    }

    private void OnDisable()
    {
        StopAllCoroutines();
        refreshing = false;
        // Dừng coroutine không có nghĩa GPU capture đã bị hủy;
        // đừng tạo yêu cầu mới trùng khi chưa hiểu lifecycle.
    }
}
~~~

**Phạm vi mẫu:** đây là ví dụ cho **một** probe được quản lý bởi một owner; `RequestRefresh()` có thể được gọi từ callback animation/event sau khi cửa hoàn tất thay đổi. Mã ngăn request chồng khi component đang active; nếu disable/enable giữa một lần capture còn dang dở, dự án lớn cần state/queue để tránh khởi tạo capture mới trước khi operation cũ kết thúc. Với nhiều probe, dùng **scheduler toàn scene** và đo số lần cập nhật, tránh mọi probe cùng bắt đầu một frame.

**Không gọi `RenderProbe()` trong `Update` vô điều kiện.** Nếu capture phải nhìn thấy thay đổi tại thời điểm cụ thể, quản lý rõ lúc đổi scene, Player respawn, cửa mở và nguồn sáng thay đổi; có thể một cubemap Baked/Custom khác đã đủ đạt yêu cầu mà rẻ hơn.

Nguồn: [ReflectionProbe.RenderProbe](https://docs.unity3d.com/6000.0/ScriptReference/ReflectionProbe.RenderProbe.html), [IsFinishedRendering](https://docs.unity3d.com/6000.0/ScriptReference/ReflectionProbe.IsFinishedRendering.html).

---

## 8. C# kiểm tra một Renderer đang sử dụng probe gì

Trước khi chỉnh ngẫu nhiên ánh sáng, hãy đọc **cấu hình thực của Renderer**. Tạo `ProbeLightingAudit.cs`:

~~~csharp
using UnityEngine;
using UnityEngine.Rendering;

public sealed class ProbeLightingAudit : MonoBehaviour
{
    [SerializeField] private Renderer targetRenderer;
    [SerializeField] private ReflectionProbe localProbe;

    [ContextMenu("Audit Probe Lighting")]
    public void Audit()
    {
        Renderer r = targetRenderer != null
            ? targetRenderer
            : GetComponent<Renderer>();

        if (r == null)
        {
            Debug.LogWarning("Chưa có Renderer để kiểm tra.", this);
            return;
        }

        LightProbes baked = LightmapSettings.lightProbes;
        int probeCount = baked != null ? baked.countSelf : 0;

        Transform anchor = r.probeAnchor;
        Vector3 samplePosition = anchor != null
            ? anchor.position
            : r.bounds.center;

        Debug.Log(
            $"Renderer={r.name}; Scene={r.gameObject.scene.name}; " +
            $"LightProbeUsage={r.lightProbeUsage}; " +
            $"ReflectionProbeUsage={r.reflectionProbeUsage}; " +
            $"BakedProbeCount={probeCount}; " +
            $"SamplePosition={samplePosition}; " +
            $"Anchor={(anchor != null ? anchor.name : "(bounds center)")}",
            r);

        if (probeCount > 0 &&
            r.lightProbeUsage == LightProbeUsage.BlendProbes)
        {
            LightProbes.GetInterpolatedProbe(
                samplePosition, r,
                out SphericalHarmonicsL2 sh);

            // Ví dụ hệ số SH kênh đỏ/bậc 0, KHÔNG phải
            // giá trị độ sáng lux hay màu pixel cuối.
            Debug.Log($"Sampled SH red L0 = {sh[0, 0]:F3}", r);
        }

        if (localProbe != null)
        {
            Debug.Log(
                $"ReflectionProbe={localProbe.name}, " +
                $"Type={localProbe.mode}, " +
                $"Importance={localProbe.importance}, " +
                $"BoxProjection={localProbe.boxProjection}, " +
                $"BoxBounds={localProbe.bounds}, " +
                $"TextureReady={localProbe.texture != null}",
                localProbe);
        }
    }
}
~~~

**Cách sử dụng:**

1. Đặt script trên Player hoặc một GameObject chẩn đoán; gán Renderer của **Player instance** và một Reflection Probe trong phòng.
2. Trong Play Mode, chọn **Audit Probe Lighting** từ menu ngữ cảnh component.
3. Xem `LightProbeUsage` và `ReflectionProbeUsage`, Probe Anchor, số lượng probe đã bake và trạng thái Reflection Probe.
4. Đặt Player trong phòng xanh rồi phòng vàng, chạy lại để so sánh mẫu SH; nhìn trực tiếp vật liệu vì **một hệ số SH không phải phép đo độ sáng hoặc màu cuối cùng**.
5. Nếu không có SH samples, xác minh bake/Lighting Data, cài đặt APV/Light Probe Group và active scene trước khi sửa shader.

**Giới hạn:** script không tìm tất cả probe đang ảnh hưởng Renderer, không đánh giá chính xác cubemap blending, và chỉ báo một mẫu hệ số SH khi dùng **BlendProbes** truyền thống. Với APV, renderer/shader/pipeline có cơ chế sample khác; không dùng `countSelf` làm bằng chứng duy nhất rằng APV đã bake thành công. Script chỉ đọc trạng thái, không tự bật probe, thay material hay tạo dữ liệu lighting.

## 9. Light Probe Group truyền thống và Adaptive Probe Volumes

Trong Unity 6, URP/HDRP có thêm **Adaptive Probe Volumes (APV)**, một hệ thống ánh sáng gián tiếp dùng probe được bố trí theo cấu trúc thích ứng với scene.

| Khía cạnh | Light Probe Group truyền thống | Adaptive Probe Volumes (URP/HDRP theo hỗ trợ) |
| --- | --- | --- |
| Đặt probe | Nghệ sĩ đặt từng điểm hoặc dùng công cụ. | Hệ thống bố trí mẫu dựa trên geometry/volumes. |
| Lấy mẫu | Thường **một giá trị nội suy cho mỗi Renderer/anchor**. | Có thể lấy mẫu **theo pixel** ở các hệ thống/config phù hợp. |
| Độ chính xác qua vật lớn | Có thể bị ánh sáng không đều nếu dùng một anchor. | Mẫu theo vùng giúp chuyển ánh sáng trên bề mặt mượt hơn. |
| Vùng dữ liệu rất lớn | Cần quản lý vị trí/bake/tetrahedralization. | Hỗ trợ phân vùng/streaming và blending giữa baking scenarios theo tính năng. |
| Quy trình setup | Light Probe Group + Generate Lighting. | Bật hệ **APV** trong cấu hình pipeline, thiết lập volume/baking set và bake. |

**Không phải cùng một thao tác:** bật APV không đồng nghĩa mọi Light Probe Group thủ công tự được chuyển sang APV. Không đặt mặc định cả hai hệ thống trên một scene rồi mong dữ liệu tự hợp nhất; hãy chọn và kiểm tra **Light Probe System** thực sự của URP/HDRP Asset cùng tài liệu phiên bản.

**Chọn gì cho bài này?** Bắt đầu bằng Light Probe Group để hiểu nguyên lý ánh sáng SH, vị trí mẫu và baking. Sau đó, nếu dự án thực dùng URP/HDRP + APV, thử tạo APV theo hướng dẫn riêng rồi **so sánh chất lượng/chi phí** trên cùng scene. Reflection Probes vẫn là thành phần riêng cho phản xạ specular; APV không tự giải quyết mọi phản xạ kim loại.

Nguồn: [Introduction to Adaptive Probe Volumes](https://docs.unity.com/en-us/engine/6000.3/manual/lighting-overview/lighting/probevolumes/concept), [Use APV in URP](https://docs.unity.com/en-us/engine/6000.0/manual/lighting-overview/lighting/probevolumes/use).

## 10. Scene Additive, respawn và thay đổi môi trường

### Light Probes khi load scene cộng thêm

Các scene có Light Probe Groups khác nhau có thể được **load/unload Additive**. Unity cần một cấu trúc nội suy tetrahedra cập nhật để đưa các điểm mới vào mạng.

Điểm dễ sai:

- `SceneManager.sceneLoaded` không bảo đảm dữ liệu Light Probe của scene mới đã sẵn sàng để tetrahedralize.
- Trong Unity 6, `LightProbes.needsRetetrahedralization` cho biết cấu trúc phải được tái tính khi dữ liệu probe thay đổi do additive load/unload.
- `LightProbes.Tetrahedralize()` thực hiện đồng bộ, có thể tốn CPU; `LightProbes.TetrahedralizeAsync()` tính bất đồng bộ. Cần gọi theo chính sách **sau khi có tín hiệu dữ liệu phù hợp**, không gọi liên tục mỗi frame.
- Nếu load nhiều scene có probe cùng lúc, nên **gom các thay đổi** rồi tetrahedralize theo đợt; tính lại sau từng scene có thể gây hitch.

~~~csharp
// Minh họa đăng ký event cho hệ thống scene streaming:
// Đây KHÔNG phải script đầy đủ có cơ chế gom nhiều scene.
private void OnEnable()
{
    LightProbes.needsRetetrahedralization += HandleProbeDataChanged;
}

private void OnDisable()
{
    LightProbes.needsRetetrahedralization -= HandleProbeDataChanged;
}

private void HandleProbeDataChanged()
{
    // Với bài lab một scene, có thể cập nhật ngay.
    // Với streaming nhiều scene: debounce / batch.
    LightProbes.TetrahedralizeAsync();
}
~~~

**Không copy đoạn trên như một scheduler cho world streaming lớn.** Phải có một owner duy nhất, gỡ event đúng lúc và tránh gọi nhiều lần khi các job cập nhật chưa hoàn thành. Đặc biệt nếu đang dùng APV, **không áp đặt cơ chế tetrahedralization của Light Probe Group** lên quy trình streaming APV.

### Respawn prefab và Probe Anchor

Khi Player được Instantiate tại checkpoint mới, Renderer của prefab vẫn có thể dùng Blend Probes nhưng **Probe Anchor là một tham chiếu scene** có thể đã bị Destroy. Cách chắc chắn là để anchor làm **con của prefab** hoặc gán lại từ spawner, rồi xác minh ánh sáng tại vị trí spawn.

Với **Object Pool**, khi lấy lại vật thể ở phòng khác, kiểm tra:

- Actor có được đưa về position mới trước khi cho phép render không?
- Probe Anchor có trỏ vào Transform của **instance hiện tại** không?
- Reflection Probe vùng cũ có còn ảnh hưởng vì position/box/culling thiết lập sai không?
- Khi thay cảnh bằng scene load, bộ nhớ probe/reflection cubemap cũ có được dỡ theo vòng đời không?

### Những thay đổi ánh sáng không thể sửa bằng rebake trong Player

Baked Light Probe và Baked Reflection Probe là **snapshot**. Một cửa đóng/mở lúc chạy không làm Light Probes tự bake lại; Reflection Probe Realtime chỉ cập nhật **cubemap phản xạ**, không tự cập nhật dữ liệu diffuse SH. Nếu gameplay có chu kỳ ngày–đêm hoặc nhiều trạng thái chiếu sáng, phải chọn giải pháp có hỗ trợ trạng thái đó: realtime/mixed lighting, lighting scenarios/APV thích hợp, hoặc data đã bake thay thế theo quản lý của game.

## 11. Chi phí hiệu năng và lựa chọn theo thiết bị

| Nguồn chi phí | Tác động | Cách kiểm soát |
| --- | --- | --- |
| **Số lượng Light Probes** | Tăng thời gian bake, dữ liệu SH và chi phí cập nhật tetrahedra. | Đặt nơi ánh sáng đổi, tránh probe trùng/đặt dày vô ích. |
| **Light Probe sampling** | Có chi phí nội suy/dữ liệu shader, tùy số renderer và hệ thống. | Dùng chế độ phù hợp; thử trên scene nhiều NPC. |
| **LPPV/APV** | Cần dữ liệu/thể tích và khả năng lấy mẫu riêng, có memory/bandwidth. | Kiểm tra pipeline/platform, resolution, streaming và Debugger. |
| **Baked Reflection cubemap** | Chiếm GPU memory/disk; được dùng khi render specular. | Chọn resolution/format/HDR phù hợp, hạn chế probe dư. |
| **Realtime Reflection Probe** | Render nhiều hướng, có thể tạo spike CPU/GPU. | Via Scripting, time slicing, culling, hạn chế số lần và resolution. |
| **Nhiều probe chồng nhau** | Thêm dữ liệu, có thể tăng công việc chọn/blend. | Box/Importance/Blend Distance rõ; giảm vùng chồng không cần. |

### Ví dụ ước lượng bộ nhớ cubemap

Một cubemap có **sáu mặt 128 × 128**, giả sử **RGBA8 không nén**, chưa tính mipmaps:

\[
6 \times 128 \times 128 \times 4
= 393\,216\ \text{byte} = 384\ \text{KiB}.
\]

Với đầy đủ mip levels, con số xấp xỉ **512 KiB** cho dữ liệu RGBA8 này; các định dạng HDR, compression, bản sao tạm và thiết lập platform có thể khác đáng kể. Đây là **tính toán hình thức**, không phải đo GPU memory thực từ một Reflection Probe trong Unity.

**Một Realtime Reflection Probe 256 hoặc 512 không nhất thiết chỉ tốn tương ứng một texture:** còn có chi phí render nhiều mặt, filter/prefilter cubemap, render targets tạm và shader/scene capture. Dùng **Unity Profiler, Memory Profiler, GPU timing** trên thiết bị để đo.

### Thử nghiệm A/B có ý nghĩa

Giữ nguyên scene, camera, render scale và quality:

1. **A:** Player dùng Light Probes Off, local Reflection Probe tắt.
2. **B:** Player Blend Probes, phòng có baked Light Probe Group và 2 Baked Reflection Probes.
3. **C:** như B nhưng Reflection Probe Realtime được cập nhật theo event.
4. **D** (nếu URP/HDRP hỗ trợ): so sánh APV với Light Probe Group trên cùng scene được thiết lập tương đương.

Ghi **ánh sáng trên Player, chất lượng phản xạ, thời gian bake, GPU memory, CPU/GPU frame time p95** và chi phí cập nhật. Không thay đồng thời độ phân giải render, ánh sáng hoặc texture giữa các phép đo rồi quy sự khác biệt cho probes.

## 12. Ma trận kiểm thử và chẩn đoán

| Ca | Thao tác | PASS khi |
| --- | --- | --- |
| **L01** | Player đi từ phòng đèn xanh sang vàng. | Baked indirect trên nhân vật thay đổi phù hợp, không “nhảy màu” vô lý tại cửa. |
| **L02** | Tắt Light Probes trên Renderer. | Có khác biệt quan sát được khi giữ các nguồn chiếu sáng khác không đổi. |
| **L03** | Di chuyển một probe vào trong tường, bake lại. | Phát hiện ảnh hưởng xấu và sửa vị trí probe. |
| **L04** | Spawn Player tại checkpoint khác. | Probe Anchor hợp lệ, không trỏ Transform đã Destroy. |
| **L05** | Load/unload scene có Light Probe bằng Additive. | Mạng nội suy được cập nhật theo event/cơ chế đúng; không lỗi sáng/giật kéo dài. |
| **R01** | Sphere kim loại vào box Reflection Probe Warm. | Phản xạ gần môi trường phòng Warm. |
| **R02** | Di chuyển Sphere qua vùng chồng hai box. | Chuyển reflection đúng quy tắc blending/priority của pipeline. |
| **R03** | Bật/tắt Box Projection trong phòng vuông. | Phản xạ tường thay đổi theo vị trí hợp lý hơn khi bật, nếu pipeline hỗ trợ. |
| **R04** | Cửa lớn mở sau khi đã bake Reflection Probe. | Baked cubemap không tự cập nhật; Realtime Via Scripting có thể được refresh đúng lúc. |
| **R05** | Dùng shader Unlit cho Sphere. | Không kỳ vọng phản xạ môi trường tự xuất hiện như với Lit. |
| **P01** | Chạy trên build PC và mobile (nếu có). | Không vượt ngân sách frame/memory đã đặt; Realtime refresh không gây spike quá mức. |
| **P02** | Thử trong URP/HDRP/Built-in theo project. | Không dùng nhầm API, LPPV/APV hoặc blending setting của pipeline khác. |

### Bảng lỗi nhanh

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra |
| --- | --- | --- |
| Player sáng phẳng dù phòng bake đẹp | Renderer dùng Light Probes Off, thiếu probe/bake hoặc shader Unlit. | Light Probe Usage, Lighting Data, shader và visual compare. |
| Ánh sáng đổi đột ngột khi đi qua cửa | Probe quá thưa hoặc vị trí nằm sát vùng ánh sáng không liên tục. | Gizmos, tăng mẫu ở vùng chuyển tiếp, bake lại. |
| Nửa trên một tàu lớn sáng không hợp lý | Cả object lấy mẫu từ một anchor. | LPPV nếu được hỗ trợ; cân nhắc APV ở URP/HDRP. |
| Sphere kim loại chỉ phản chiếu bầu trời | Local Reflection Probe chưa bake, outside box, shader/material/Renderer không dùng local probe. | Cubemap texture, box volume, Reflection Probe Usage, Smoothness. |
| Tường phòng phản xạ như ở rất xa | Cubemap projection vô hạn, box không khớp phòng. | Box Projection và Box Size theo pipeline. |
| Phản xạ “pop” ở ranh giới | Hai probe không chồng vùng phù hợp, importance/blend settings. | Volume gizmos, Blend Distance, URP Asset/Renderer setting. |
| Baked reflection không có cửa mở lúc chơi | Snapshot bake không ghi biến động runtime. | Chọn Realtime/Custom/bake mới theo yêu cầu. |
| Realtime probe làm FPS giảm mạnh | Every Frame, resolution cao, nhiều mặt/chụp nhiều object. | Via Scripting + Time Slicing, Culling Mask, Profiler. |
| Light Probe Group load thêm nhưng shading lỗi | Tetrahedra chưa cập nhật sau additive load. | `needsRetetrahedralization`, batch TetrahedralizeAsync. |
| Số probe có trong scene nhưng script audit không thấy | Scene chưa bake, hệ thống APV, hoặc data chưa nạp. | Light Probe System, Lighting Data, APV Debugger và event. |

## 13. Bài thực hành: hành lang hai phòng và Player mặc giáp bóng

### Dữ kiện

Game 3D Unity 6 có một hành lang nối **Room_Warm** và **Room_Cool**:

- Room_Warm: đèn màu vàng ấm, tường kem; Room_Cool: đèn xanh, tường xám.
- Tường, sàn cố định và được thiết lập **Contribute GI** theo pipeline.
- Player prefab cao khoảng **1,8 unit**, đi xuyên qua cửa; có MeshRenderer hoặc SkinnedMeshRenderer dùng shader Lit.
- Một Sphere có Material **Metallic ≈ 1, Smoothness ≈ 0,8** để xem phản xạ.
- Dùng **một Light Probe Group** truyền thống với ít nhất hai lớp chiều cao trong lab.
- Dùng **hai Baked Reflection Probes** có box ảnh hưởng riêng và vùng chồng vừa phải ở cửa.
- Thêm một cửa trượt, mở khi người chơi tương tác.
- Mục tiêu thử **60 FPS**, ngân sách khung hình lý tưởng ≈ **16,67 ms**; mọi con số CPU/GPU thực tế phải tự đo.
- Nếu dùng URP cấu hình APV, có thể thực hành bản tương đương trong một scene/lượt thử riêng; không bắt buộc dùng cả hai hệ cùng lúc.

### Nhiệm vụ

1. Tạo scene, Camera, hai nhóm đèn, tường/sàn và Player; xác định pipeline và Lighting Settings đang active.
2. Đặt các Light Probes ở không gian trống, dọc đường Player, ở vài độ cao; tập trung quanh cửa và biên ánh sáng.
3. Bake dữ liệu. So sánh Player với `Light Probe Usage = Off` và `Blend Probes`, giữ các nguồn sáng khác như cũ.
4. Tạo `ProbeAnchor` trong prefab, thử đổi điểm lấy mẫu từ chân lên ngực; giải thích khác biệt.
5. Đặt hai Reflection Probe Baked, bake cubemap và di chuyển Sphere từ phòng ấm sang phòng lạnh.
6. Tăng/giảm **Smoothness** của Sphere; quan sát phản xạ thay đổi. So sánh material Unlit để khẳng định shader có vai trò.
7. Thử Blend Distance/Importance và **Box Projection** khi pipeline hỗ trợ. Giải thích vì sao phản xạ vẫn không phải gương phẳng chính xác.
8. Sau khi mở cửa trượt, quan sát **Baked Reflection Probe không tự phản ánh cửa mới**. Đổi một probe thử nghiệm sang Realtime Via Scripting, gọi `RequestRefresh()` một lần sau khi mở, đo độ trễ và frame time.
9. Gắn `ProbeLightingAudit` lên Player, đọc trạng thái probe và một mẫu SH; giải thích tại sao log **không phải** kết luận cuối về chất lượng hình ảnh.
10. Nếu game load Room_Cool bằng Additive, kiểm tra vòng đời dữ liệu probe và thời điểm tái tính tetrahedra phù hợp. Nếu dùng APV, dùng quy trình streaming APV riêng.
11. Thử bản build trên thiết bị đích, so Baked và Realtime: ảnh, GPU memory, CPU/GPU frame time (p95), số lần refresh và thời gian chờ.
12. Viết bảng PASS/FAIL cho L01–L05, R01–R05, P01–P02, ghi rõ cảnh, pipeline, build, bước tái hiện và expected/actual.

### Tự đối chiếu

- Player nhận **diffuse/indirect** từ Light Probes, không phải “ảnh phản chiếu” như Reflection Probes.
- Sphere kim loại nhận cubemap nếu dùng shader Lit/reflective và local probe có tác dụng.
- Light Probe cần **bake dữ liệu**, Reflection Probe Baked cần capture/bake; đặt GameObject probe chưa đủ.
- Probe Anchor chọn vị trí mẫu cho Renderer, **không** tự chiếu sáng từng phần một tàu rất dài.
- Box volume/blending chịu quy tắc pipeline; Box Projection là xấp xỉ parallax, không phải ray-traced reflections.
- Reflection Probe Realtime tốn render nhiều hướng; không kích hoạt Every Frame vô điều kiện trên mobile.
- Khi dữ liệu probe thêm/bớt trong Additive, xử lý tái chia tetrahedra đúng thời điểm; APV dùng cơ chế khác.
- Kết quả profiler là số liệu **đo**, không được lấy công thức cubemap memory làm số đo thực từ build.

## 14. Ghi nhớ và tài liệu tham khảo

**Bốn quyết định quan trọng khi sử dụng probes:**

1. **Ánh sáng nào thiếu?** Nếu nhân vật không hòa cùng nền baked, kiểm Light Probes/indirect lighting. Nếu giáp kim loại không phản chiếu căn phòng, kiểm Reflection Probes/specular.
2. **Dữ liệu đến từ đâu?** Light Probe Group hoặc APV với quy trình bake; Reflection Probe Baked/Custom/Realtime với cubemap phù hợp.
3. **Object đang lấy mẫu ở đâu?** Probe Anchor, bounds, box volume, importance, blend, pipeline settings.
4. **Chi phí trên thiết bị ra sao?** Số probe, dữ liệu/streaming, resolution cubemap, Realtime capture và frame time GPU/CPU.

**Tài liệu Unity chính thức:**

1. [Light Probes — Manual](https://docs.unity3d.com/Manual/LightProbes.html): nguyên lý ánh sáng trong không gian cho vật di động.
2. [Place Light Probes with the Editor](https://docs.unity.cn/6000.6/Documentation/Manual/class-LightProbeGroup.html): Light Probe Group và cách đặt mẫu.
3. [LightProbes — Unity 6 API](https://docs.unity3d.com/6000.0/ScriptReference/LightProbes.html): SH, cấu trúc tetrahedral và callback cập nhật.
4. [Set a GameObject to use Light Probes](https://docs.unity.com/en-us/engine/6000.3/manual/lighting-overview/direct-and-indirect-lighting/light-probes/mesh-renderer): Renderer Light Probe Usage.
5. [LightProbeUsage](https://docs.unity3d.com/6000.0/ScriptReference/Rendering.LightProbeUsage.html) và [Renderer.probeAnchor](https://docs.unity3d.com/6000.0/ScriptReference/Renderer-probeAnchor.html).
6. [Reflection Probes](https://docs.unity.com/en-us/engine/6000.6/manual/lighting-overview/reflections/reflection-probes) và [Reflection Probe Inspector](https://docs.unity.com/en-us/engine/6000.5/manual/lighting-overview/reflections/class-reflection-probe).
7. [Reflection Probes in URP](https://docs.unity.com/en-us/engine/6000.0/manual/lighting-overview/lighting/reflection-probes/introduction): blend, box volume và contribution theo pixel.
8. [ReflectionProbe.RenderProbe](https://docs.unity3d.com/6000.0/ScriptReference/ReflectionProbe.RenderProbe.html) và [IsFinishedRendering](https://docs.unity3d.com/6000.0/ScriptReference/ReflectionProbe.IsFinishedRendering.html).
9. [Introduction to Adaptive Probe Volumes](https://docs.unity.com/en-us/engine/6000.3/manual/lighting-overview/lighting/probevolumes/concept): khác biệt APV và Light Probe Group.
10. [Render pipeline feature comparison](https://docs.unity.com/en-us/engine/6000.6/manual/render-pipelines/choose-a-render-pipeline/feature-comparison): hỗ trợ LPPV, APV và reflection theo pipeline.
11. [LightProbes.needsRetetrahedralization](https://docs.unity3d.com/6000.0/ScriptReference/LightProbes-needsRetetrahedralization.html): xử lý probe data khi additive scene thay đổi.
12. [Lighting window reference](https://docs.unity.com/en-us/engine/6000.0/manual/lighting-overview/lighting-reference/lighting-window) và [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html).

> Hướng dẫn dùng Unity 6 và các khái niệm chung; menu, hỗ trợ LPPV/APV, reflection blending/box projection và cơ chế shader khác nhau giữa Built-in, URP, HDRP và phiên bản package. Cần kiểm tra bằng scene thực, compile mã và build thiết bị đích. Content QA học thuật chuyên sâu thuộc STEP 6.
