# Phân biệt realtime, baked và mixed lighting theo pipeline

> **Chương:** Ánh sáng  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một căn phòng trong game có tường và sàn cố định, một cánh cửa có thể mở, nhân vật chạy qua lại và một ngọn đèn bật/tắt khi người chơi tương tác. Nếu mọi nguồn sáng đều tính lại cùng bóng đổ mỗi frame, chi phí GPU có thể cao. Nếu mọi thứ đều được **bake** trước, căn phòng trông đẹp nhưng bóng của cửa mở vẫn nằm trên sàn. **Mixed lighting** là một lựa chọn trung gian: giữ một phần thông tin ánh sáng đã tính sẵn, đồng thời cho phép những thành phần cần thiết tiếp tục cập nhật ở runtime.

Bài này giải thích **Realtime**, **Baked** và **Mixed** theo ba góc nhìn: dữ liệu nào được tính trước, vật nào nhận ánh sáng/bóng đổ, và render pipeline nào hỗ trợ cơ chế đó. Sau đó bạn sẽ dựng một scene kiểm chứng trên **URP**, thử các chế độ Lighting và đo sự khác biệt bằng Profiler trên thiết bị đích.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **direct lighting**, **indirect lighting/GI**, bóng đổ realtime và dữ liệu chiếu sáng bake.
2. Chọn `Light Mode = Realtime`, `Baked` hoặc `Mixed` theo sự thay đổi của nguồn sáng và vật thể trong game.
3. Giải thích vai trò của **lightmap**, **Light Probe**, **Reflection Probe** và **shadowmask** đối với vật tĩnh và vật động.
4. Xác định những cài đặt liên quan trong **Lighting Settings**, MeshRenderer, Light và Render Pipeline Asset.
5. Hiểu vì sao hỗ trợ **Mixed Lighting Mode** khác nhau giữa **Built-in**, **URP** và **HDRP** cũng như giữa các phiên bản Unity.
6. Bake ánh sáng cho một phòng tĩnh, giữ một Sphere di động được chiếu sáng bằng probes và so sánh kết quả với đèn realtime.
7. Dùng C# thay đổi cường độ một đèn tại runtime để kiểm chứng phần nào cập nhật ngay, phần nào vẫn là dữ liệu bake.
8. Chẩn đoán lightmap sai, bóng đổ không đổi khi mở cửa, vật động quá tối và chi phí shadow/GI vượt ngân sách.

## 2. Ba chế độ Light: ý nghĩa thực tế

| Light Mode | Dữ liệu chiếu sáng chính | Khi đổi đèn ở runtime | Dùng khi |
| --- | --- | --- | --- |
| **Realtime** | Đèn tính tác động trực tiếp khi game chạy, theo khả năng pipeline. | Màu, hướng, vị trí, cường độ và shadow realtime có thể cập nhật. | Đèn pin, đèn chớp, ánh sáng thay đổi liên tục, vật động cần phản ứng trực tiếp. |
| **Baked** | Ánh sáng/bóng đổ được tính trước và lưu trong lightmap/probe theo cấu hình bake. | Thay đổi cường độ/hướng của đèn **không tự cập nhật** dữ liệu bake. | Kiến trúc tĩnh, cảnh nền cố định, tiết kiệm chi phí đèn và bóng realtime. |
| **Mixed** | Kết hợp dữ liệu bake với thành phần chiếu sáng/bóng đổ realtime; chi tiết phụ thuộc **Mixed Lighting Mode** và pipeline. | Một phần phản ứng realtime; phần đã bake vẫn cố định tới lần bake/cập nhật dữ liệu tiếp theo. | Phòng tĩnh có nhân vật động; đèn cần ảnh hưởng vật động nhưng vẫn tận dụng GI/bóng tĩnh. |

**Không thể suy rằng “Baked = không có bóng” hoặc “Mixed = Realtime cộng Baked không có giới hạn”.** Baked có thể lưu bóng tĩnh rất rõ; Mixed cần lựa chọn mode phụ và phải tránh cộng sáng hai lần hoặc dùng bóng sai phạm vi.

### 2.1. Direct và indirect là hai loại đóng góp khác nhau

- **Direct lighting (ánh sáng trực tiếp):** nguồn sáng tác động trực tiếp lên bề mặt, có thể bị che và tạo shadow.
- **Indirect lighting / Global Illumination (GI):** ánh sáng phản xạ từ bề mặt này tới bề mặt khác. Ví dụ đèn vàng chiếu vào tường rồi làm nền gần đó hơi vàng.
- **Baked GI:** kết quả của một phần tính toán ánh sáng được lưu trước khi game chạy, thường qua lightmaps và dữ liệu probes.
- **Realtime GI:** cập nhật chiếu sáng gián tiếp theo sự thay đổi runtime **chỉ khi pipeline và hệ GI tương ứng thực sự hỗ trợ, được bật và cấu hình**.

Đặc biệt: **chuyển một Light sang Realtime không tự động khiến mọi ánh sáng phản xạ trong cảnh được cập nhật theo thời gian thực**. Nhiều cấu hình URP sử dụng baked GI cho phần gián tiếp, trong khi các kỹ thuật GI động của HDRP hoặc những hệ khác cần cài đặt riêng.

### 2.2. Một Light Mode không đủ mô tả cả scene

Trong cùng một scene có thể có:

- **Directional Light Mixed** mô tả mặt trời;
- **Point Light Baked** dành cho đèn trần cố định;
- **Spot Light Realtime** là đèn pin trên tay Player;
- **Light Probes** hỗ trợ nhân vật động nhận chiếu sáng gián tiếp đã bake;
- **Reflection Probe** cung cấp phản xạ môi trường cho vật liệu bóng.

Sự phối hợp này thường hợp lý hơn ép mọi Light về cùng một mode.

```mermaid
flowchart TD
    L["Light trong scene"] --> M{"Nguồn có đổi vị trí / hướng / cường độ?"}
    M -- "Đổi liên tục" --> R["Realtime cho đóng góp cần cập nhật"]
    M -- "Cố định" --> G{"Cảnh có nhiều bề mặt tĩnh cần GI?"}
    G -- "Có" --> B["Baked + lightmaps/probes"]
    G -- "Có vật động cần direct realtime" --> X["Đánh giá Mixed theo pipeline/mode"]
    R --> T["Đo GPU shadows và additional lights"]
    B --> U["Đo bake time, lightmap memory và artifacts"]
    X --> V["Kiểm tra static/dynamic shadows và shadowmask"]
```

Sơ đồ là hướng chọn **để bắt đầu thử nghiệm**, không phải quy tắc tuyệt đối: một ngọn đèn cố định vẫn có thể đặt Realtime nếu gameplay phụ thuộc việc bật/tắt tức thì mà pipeline không có giải pháp bake phù hợp.

## 3. Vật tĩnh và vật động nhận dữ liệu gì?

### 3.1. Lightmap chủ yếu dành cho bề mặt cố định

Khi một MeshRenderer được cấu hình **Contribute Global Illumination** và nhận **Lightmaps**, Unity có thể bake thông tin GI vào texture theo UV dành cho lightmap.

Lightmap thường lưu thông tin ánh sáng trên **bề mặt cố định trong thế giới**. Nếu bạn bake bóng cánh cửa vào nền, rồi xoay cửa ở runtime, **bóng đã bake không tự di chuyển** theo cửa.

Để có kết quả đúng:

1. Tách những đối tượng thực sự **cố định** (sàn, tường, cột) khỏi đối tượng động (Player, cửa có thể mở, thùng bị đẩy).
2. Với mesh đóng góp GI, bật **Contribute Global Illumination** theo Inspector; kiểm tra **Receive Global Illumination = Lightmaps** nếu muốn nhận lightmap theo workflow đang sử dụng.
3. Bảo đảm mesh có **UV lightmap** phù hợp, thường là một kênh UV riêng không chồng lấn với các phần khác khi cần.
4. Bake dữ liệu và kiểm tra thực tế Renderer có nhận lightmap hay không.

Đừng bật mọi cờ **Static** cho cửa động chỉ để nó tham gia bake: cờ Static có nhiều ý nghĩa khác nhau và có thể mâu thuẫn với hành vi runtime.

### 3.2. Light Probe hỗ trợ vật động

Vật động không thể luôn dùng lightmap gắn cố định theo tọa độ bề mặt trong scene. **Light Probes** lưu mẫu chiếu sáng tại các vị trí trong không gian; Renderer có thể nội suy dữ liệu giữa các probe để nhận ánh sáng gián tiếp đã bake khi di chuyển.

Ví dụ:

- Sàn và tường nhận lightmap;
- Sphere di động **không** được đánh dấu Contribute GI;
- Đặt nhiều Light Probe quanh đường di chuyển của Sphere;
- Trên MeshRenderer của Sphere, chọn **Light Probes = Blend Probes** (hoặc chế độ phù hợp);
- Bake lại và quan sát Sphere đi từ vùng sáng sang vùng tối.

Đây là **nội suy dữ liệu bake**, không có nghĩa probes tự cập nhật mỗi frame khi đèn Baked thay đổi. Vị trí probe quá thưa, nằm xuyên tường hoặc phủ không đều có thể khiến vật động nhận màu sáng sai.

Trong một số phiên bản URP/HDRP, dự án có thể dùng **Adaptive Probe Volumes (APV)** hoặc hệ probe khác thay workflow Light Probe Group thủ công. Hãy chọn hệ được pipeline và phiên bản dự án hỗ trợ; không giả định tất cả đều có cùng giao diện.

### 3.3. Reflection Probe không thay Light Probe

| Dữ liệu | Dùng cho | Không thay thế |
| --- | --- | --- |
| **Lightmap** | Ánh sáng và bóng đã bake trên bề mặt tĩnh. | Bóng realtime của vật động. |
| **Light Probe / Probe Volume** | Chiếu sáng gián tiếp trên đối tượng động và vùng không có lightmap phù hợp. | Chi tiết phản xạ sắc nét trên kim loại/bề mặt bóng. |
| **Reflection Probe** | Phản xạ môi trường, đặc biệt cho vật liệu có độ bóng/metallic. | Lightmap và direct light; không làm đèn Baked tự đổi sáng. |
| **Shadowmask** | Thông tin che khuất/bóng tĩnh đã bake cho Mixed mode phù hợp. | Một bản lightmap màu hoàn chỉnh hoặc hệ vật lý va chạm. |

Một vật liệu kim loại có thể trông tối dù GI bake đúng nếu reflection/environment chưa phù hợp. Khi chẩn đoán, kiểm tra material, lightmap và Reflection Probe **riêng biệt** thay vì tăng cường độ đèn đến mức cháy sáng.

## 4. Realtime lighting: linh hoạt nhưng phải trả chi phí

### 4.1. Những gì thay đổi tại runtime

Với Light Mode **Realtime**, bạn có thể điều khiển `Light.intensity`, `Light.color`, `Light.range` (đối với loại có range), vị trí/hướng hoặc bật/tắt Light bằng C#. Nếu pipeline hỗ trợ thành phần tương ứng, những bề mặt đang nhận direct light sẽ phản ứng trong lúc chạy.

Ví dụ:

- Đèn pin Spot Light quay theo camera.
- Đèn cảnh báo chuyển đỏ rồi tắt khi Player kích hoạt công tắc.
- Directional Light đổi hướng theo chu kỳ ngày/đêm.
- Đèn phát sáng khi một đòn đánh xảy ra.

**Nhưng:** ánh sáng phản xạ nhiều lần, lightmap đã bake, Light Probe đã bake và bóng được lưu trước **không tự cập nhật** khi bạn thay một đèn realtime.

### 4.2. Vì sao nhiều realtime shadows tốn tài nguyên?

Chi phí phụ thuộc:

- Số Light có **Shadows** đang bật;
- Loại Light: Directional, Spot và Point có nhu cầu shadow map khác nhau;
- Shadow resolution, khoảng cách, cascade và soft shadow filtering;
- Số vật thể đổ bóng/nhận bóng, lớp render, culling và rendering path;
- Chi phí GPU, CPU culling và băng thông của platform.

Một **Point Light có bóng realtime** thường có chi phí đáng kể hơn cùng Point Light không đổ bóng do phải bao phủ nhiều hướng. Đừng mặc định bật shadow realtime cho mọi đèn trang trí nhỏ.

### 4.3. Khi nào nên dùng?

Chọn Realtime khi **đèn phải thay đổi liên tục và ảnh hưởng tức thời rõ ràng**. Với đèn nền không bao giờ đổi, hãy thử bake hoặc mixed để giảm công việc realtime; nhưng đo trên scene và thiết bị thật trước khi kết luận.

## 5. Baked lighting: hiệu quả cho môi trường cố định

### 5.1. Bake tạo dữ liệu gì?

Trong workflow lightmapping, Unity tính toán một phần hoặc toàn bộ đóng góp ánh sáng theo cấu hình và ghi dữ liệu để runtime sử dụng:

- **Lightmaps** chứa thông tin chiếu sáng cho bề mặt tĩnh;
- **Light Probes** chứa mẫu chiếu sáng không gian;
- **Baked shadow/occlusion** ở dạng phù hợp với chế độ ánh sáng;
- **Lighting Data Asset** và các dữ liệu bake liên quan được scene/pipeline tham chiếu.

Bạn có thể dùng Light Mode **Baked** cho đèn trần cố định và bake căn phòng. Sau đó game không phải tính lại direct light/shadow của đèn ấy theo cùng cách realtime trên mọi frame.

### 5.2. Điểm đánh đổi của baked

- **Tốn thời gian xử lý trong Editor/CI:** lightmap có thể mất thời gian bake, đặc biệt scene lớn/nhiều bounce.
- **Tốn dung lượng và bộ nhớ lightmap:** resolution, atlas, compression, directional information và số scene đều ảnh hưởng.
- **Không tự cập nhật theo gameplay:** cửa mở, tường bị phá hoặc đèn đổi màu có thể làm ánh sáng/bóng tĩnh bị lỗi logic.
- **Cần UV và hình học phù hợp:** UV chồng lấn, texel density không đều, lightmap seam và bóng răng cưa có thể gây artifacts.
- **Vật động cần dữ liệu chiếu sáng phù hợp:** probes không đủ có thể khiến NPC sáng/tối lệch môi trường.

### 5.3. Bake không làm cả scene đứng yên

Vật động vẫn được script/physics điều khiển bình thường. Bake chỉ liên quan đến **dữ liệu chiếu sáng**. Ví dụ Player chạy xuyên qua vùng sáng có thể nhận ánh sáng gián tiếp từ probes; nhưng không tự tạo bóng đổ mới từ một đèn **Baked-only** như thể đèn đang tính shadow realtime.

Nếu muốn Player có bóng động sắc nét trên nền, cân nhắc **Realtime** hoặc **Mixed** theo cấu hình hỗ trợ, hoặc một kỹ thuật bóng riêng có kiểm chứng. Không cố biến Light Mode Baked thành hệ shadow động qua một checkbox trên MeshRenderer.

## 6. Mixed lighting: phần nào bake, phần nào realtime?

Mixed là chế độ dễ hiểu sai nhất. Một `Light.mode = Mixed` chưa đủ để dự đoán kết quả: cách phân phối direct/indirect light và shadow phụ thuộc **Lighting Mode**, render pipeline và phiên bản Unity.

### 6.1. Các Mixed Lighting Mode phổ biến

| Mixed Lighting Mode | Ý tưởng chính | Kịch bản và lưu ý |
| --- | --- | --- |
| **Baked Indirect** | Giữ **indirect lighting** được bake cho bề mặt tĩnh; phần **direct lighting** của Mixed Light chủ yếu được tính realtime theo hỗ trợ pipeline. | Đèn cần thay đổi direct/shadow khi chạy, nhưng vẫn tận dụng bounce đã bake; phần bounce vẫn cũ khi đèn đổi. |
| **Shadowmask** | Lưu thông tin che khuất của vật tĩnh trong shadowmask, kết hợp với ánh sáng/bóng realtime theo khoảng cách và đối tượng. | Môi trường lớn có nhiều bóng tĩnh, nhân vật động; cần kiểm tra **Shadow Distance**, Distance Shadowmask và giới hạn light. |
| **Subtractive** | Trên workflow hỗ trợ, static lighting/shadow được bake nhiều hơn; realtime phần lớn phục vụ vật động với nhiều giới hạn shadow. | Hệ cũ hoặc thiết bị/cấu hình tối giản; không mặc định pipeline mới có đầy đủ hay cho kết quả như Shadowmask. |

Trong **Shadowmask**, bề mặt tĩnh có thể dùng thông tin bóng đã bake ở xa, trong khi phần bóng realtime ở gần và bóng liên quan đối tượng động được xử lý theo thiết lập pipeline. Quy tắc chi tiết phụ thuộc việc project dùng **Shadowmask** hay **Distance Shadowmask** (nếu có), Shadow Distance và số Light Mixed.

**Không được suy:** “Đã chọn Shadowmask thì tất cả bóng đều bake” hoặc “đèn Mixed có thể đổi màu/hướng mà bounce GI cập nhật đúng theo màu/hướng mới”. Phần dữ liệu bake phải được cập nhật qua lần bake mới hoặc kỹ thuật GI tương ứng.

### 6.2. Ví dụ mặt trời Mixed

Trong cảnh có phố tĩnh và NPC chuyển động:

- **Directional Light Mixed**: cho phép một phần tương tác realtime với NPC và thông tin chiếu sáng/bóng static bake theo Mixed mode.
- **Tường/sàn tĩnh**: đóng góp GI và nhận lightmap.
- **NPC**: dùng probes để nhận GI bake, đồng thời nhận direct light/shadow realtime khi phù hợp.
- **Cửa mở được**: không cố bake bóng của cửa vào nền nếu cửa sẽ đổi vị trí liên tục.

Nếu muốn có hệ **ngày/đêm hoàn toàn động**, chỉ Mixed + một bộ lightmap bake ban ngày không đủ cho bóng/ánh sáng phản xạ ban đêm. Có thể cần dynamic GI được pipeline hỗ trợ, giải pháp chuyển trạng thái lighting có quản lý hoặc thiết kế art hướng realtime hơn.

## 7. Khác biệt theo Built-in, URP và HDRP

### 7.1. Pipeline ảnh hưởng những gì?

| Pipeline | Hướng tiếp cận lighting | Điều cần xác minh |
| --- | --- | --- |
| **Built-in Render Pipeline** | Workflow legacy lighting window, lightmaps, Light Probes, nhiều dự án cũ dùng Mixed modes như Baked Indirect/Shadowmask/Subtractive. | Tên field theo phiên bản, shadowmask, realtime GI đời cũ và giới hạn platform. |
| **URP** | Hỗ trợ lightmapping/probes, realtime main/additional lights và Mixed Lighting theo tính năng URP hỗ trợ. | Bản URP, URP Asset có bật hỗ trợ light/shadow cần thiết, có dùng APV không, Mixed mode nào được hỗ trợ. |
| **HDRP** | Có hệ lighting, lightmap/probe và shadow chất lượng cao hơn theo nền tảng hỗ trợ; các kỹ thuật GI khác có thể có. | Phiên bản HDRP, Volume, shadow/indirect lighting settings, Mixed mode thực sự có và chi phí GPU. |

**Lưu ý phiên bản:** không giả định **Subtractive** hiện diện hoặc hoạt động giống nhau trong URP/HDRP mới; cũng không mặc định **Realtime GI kiểu Enlighten** có ở mọi phiên bản Unity. Khi bài thực hành chạy trên một phiên bản cụ thể, hãy xem mục Mixed Lighting trong Lighting Settings và tài liệu của **đúng phiên bản package**, thay vì sao chép menu của hướng dẫn cũ.

### 7.2. Đừng nhầm Light Mode với Render Pipeline Asset

URP Pipeline Asset có các cài đặt như:

- Main Light / Additional Lights;
- Shadow support, resolution, cascade và shadow distance theo phiên bản;
- Lighting/camera rendering features và renderer selection.

Chọn **Light Mode = Mixed** trên một Light **không tự bật** mọi shadow hoặc additional lights trong URP Asset. Ngược lại, bật Additional Light Shadows trong URP Asset không tự chuyển các đèn Baked thành realtime shadow lights.

Ở HDRP, **Volume/indirect lighting/shadow** có thể quyết định thêm kết quả. Nhưng pipeline asset, Lighting Settings và Light component vẫn là **ba tầng riêng**, không được gộp tất cả thành một “quality high/low”.

### 7.3. Quy trình xác nhận pipeline đang hoạt động

1. Kiểm tra pipeline **mặc định** trong `Edit → Project Settings → Graphics`.
2. Kiểm tra pipeline **override** tại quality level hiện hành trong `Edit → Project Settings → Quality`.
3. Mở đúng Render Pipeline Asset đang active và kiểm tra tùy chọn light/shadow.
4. Mở `Window → Rendering → Lighting`, chọn Lighting Settings của scene.
5. Trên Light component, xem `Mode` và các cài đặt shadow.
6. Bake, thử một vật tĩnh và một vật động, rồi kiểm tra kết quả trong **player build**.

Nếu asset đổi theo quality level, hiệu ứng ánh sáng có thể khác nhau dù scene và các Light object không đổi.

## 8. Thực hành: phòng tĩnh, Sphere di động và đèn đổi cường độ

### 8.1. Mục tiêu và scene mẫu

Tạo scene `Assets/Scenes/LightingModesLab.unity` trong project **3D URP**. Mục tiêu là có:

- Sàn/tường tĩnh tạo bounce và bóng bake;
- Một Cube tĩnh để so sánh bóng đổ;
- Một Sphere **động về mặt vị trí**, nhận ánh sáng từ probes;
- Một Point Light làm đèn thử;
- Một Directional Light làm ánh sáng phụ, có thể giảm cường độ để dễ nhìn phần đèn thử.

Bố trí gợi ý:

| Đối tượng | Vị trí/thiết lập | Ghi chú |
| --- | --- | --- |
| Floor (Cube) | Position `(0,-0.15,0)`, Scale `(10,0.3,10)` | Bề mặt cố định, Contribute GI. |
| BackWall (Cube) | Position `(0,1.5,4.8)`, Scale `(10,3,0.3)` | Thử ánh sáng phản xạ. |
| SideWall (Cube) | Position `(-4.8,1.5,0)`, Scale `(0.3,3,10)` | Thêm bề mặt tĩnh. |
| StaticCrate (Cube) | Position `(1,0.6,1)`, Scale `(1.2,1.2,1.2)` | Tạo bóng tĩnh và vùng bị che. |
| ProbeSphere (Sphere) | Position `(-2,1,0)`, Scale `(1,1,1)` | **Không** Contribute GI; di chuyển trong Play. |
| TestPointLight | Position `(0,2.5,0)`, Range khoảng `7` | Đặt Mode theo lượt thử. |
| Main Camera | Nhìn xuống phòng và Sphere | Giữ góc cố định khi so sánh. |

Vật liệu sàn/tường có màu trung tính; một tường có thể hơi đỏ để quan sát **color bleeding** khi bake GI. Dùng vật liệu tương thích URP. Các tọa độ chỉ là gợi ý; điều chỉnh sao cho ánh sáng đủ tương phản nhưng không cháy sáng.

### 8.2. Chuẩn bị tĩnh/động

1. Tạo scene và các GameObject theo bảng.
2. Với Floor, BackWall, SideWall, StaticCrate: bật **Contribute Global Illumination**; chọn receive GI/lightmap theo workflow của Renderer.
3. Kiểm tra mesh có UV lightmap phù hợp. Cube primitive Unity thường thuận tiện cho demo; với mesh nhập từ DCC, cần kiểm tra UV2/generate lightmap UV.
4. Với ProbeSphere: **không** bật Contribute GI, giữ MeshRenderer với chế độ **Light Probes = Blend Probes**.
5. Thêm **Light Probe Group**, bố trí probes ở khoảng không Sphere sẽ đi qua, có điểm gần vùng sáng và vùng bị che; tránh đặt probe xuyên tường.
6. Với TestPointLight, bật/tắt **Shadows** theo từng test cần so sánh; giữ cùng Range/Intensity khi chuyển mode.
7. Mở **Lighting Window**, tạo/gán Lighting Settings asset nếu workflow Editor yêu cầu.

**Không gắn Rigidbody động hoặc script vật lý khác lên ProbeSphere** trong demo di chuyển đơn giản: ta chỉ muốn kiểm chứng cách lighting thay đổi, không lẫn va chạm với vấn đề shading.

### 8.3. Thiết lập bake

Trong `Window → Rendering → Lighting` (đường menu có thể thay đổi theo phiên bản):

1. Xem **Lighting Settings** đang gán cho scene.
2. Bật/cấu hình **Baked Global Illumination** khi pipeline và phiên bản cung cấp.
3. Chọn lightmapper tương thích (ví dụ **Progressive CPU/GPU Lightmapper**, tùy thiết bị hỗ trợ).
4. Đặt Lightmap Resolution/Samples ở mức vừa đủ cho scene nhỏ; tránh preset quá cao trước khi có kết quả.
5. Tắt **Auto Generate** khi muốn chạy các lượt thử có kiểm soát, sau đó dùng **Generate Lighting** theo nhu cầu.
6. Sau bake, quan sát lightmaps và kiểm tra các bề mặt tĩnh thực sự nhận dữ liệu.

Cần **bake lại** sau khi đổi từ Baked sang Mixed hoặc chỉnh những cài đặt ảnh hưởng dữ liệu bake. Không đánh giá một chế độ mới dựa trên lightmap cũ còn sót; hãy tạo bản bake tương ứng và ghi lại cấu hình.

## 9. Thực hành ba lượt so sánh

### 9.1. Lượt A — Realtime

1. Đặt TestPointLight `Mode = Realtime`, Shadows = Soft/Hard nếu cần kiểm chứng.
2. Để mọi thứ khác giữ nguyên. Với scene mới, có thể **Clear Baked Data** hoặc loại bỏ dữ liệu bake không còn liên quan theo workflow Editor để phép thử dễ hiểu.
3. Nhấn Play; di chuyển TestPointLight trong Editor (khi Play) hoặc chỉnh Intensity.
4. Quan sát ánh sáng trực tiếp và shadow realtime trên các vật trong phạm vi đèn.
5. Không kết luận ánh sáng phản xạ trên tường sẽ đổi theo đèn nếu pipeline không có realtime GI tương ứng.

**Dự đoán:** đổi cường độ/đặt lại vị trí đèn có thể thay direct light và shadow realtime. Vùng bounce GI **không nhất thiết** đổi nếu không có hệ GI runtime được cấu hình.

### 9.2. Lượt B — Baked

1. Thoát Play, đặt TestPointLight `Mode = Baked`.
2. Đảm bảo tường/sàn/Cube tĩnh có Contribute GI, Light Probe Group đủ mẫu.
3. **Generate Lighting** cho cấu hình Baked.
4. Nhấn Play, di chuyển ProbeSphere và thử thay Intensity của TestPointLight.
5. Quan sát nền tĩnh giữ ánh sáng/bóng bake; Sphere lấy mẫu chiếu sáng gián tiếp từ probes ở vùng đi qua.

**Dự đoán:** dữ liệu bake **không tự thay đổi** theo runtime intensity. Đừng nhầm việc Sphere vẫn được chiếu sáng thông qua probes với việc đèn đang chiếu trực tiếp realtime.

### 9.3. Lượt C — Mixed

1. Thoát Play, chọn TestPointLight `Mode = Mixed`.
2. Trong Lighting Settings, chọn **Baked Indirect** hoặc **Shadowmask** nếu pipeline/phiên bản hỗ trợ; không cố chọn một mode không có trong Inspector.
3. Bake lại.
4. Nhấn Play; quan sát bề mặt static, Sphere động và shadow theo từng vị trí.
5. Thay đổi Intensity tại runtime. So sánh phần **direct** phản ứng và phần **indirect/shadow đã bake** giữ nguyên.
6. Nếu có Shadowmask, so sánh vùng gần/xa theo Shadow Distance và biến thể Distance Shadowmask khi khả dụng.

**Dự đoán:** Mixed phản ứng khác Baked vì giữ phần realtime theo mode. Nhưng bạn vẫn có thể thấy một số ánh sáng/bóng **cũ** sau khi đổi Intensity vì dữ liệu bake chưa được cập nhật.

### 9.4. Ghi kết quả

| Quan sát | Realtime | Baked | Mixed |
| --- | --- | --- | --- |
| StaticCrate đổ bóng với đèn thử | Kiểm tra shadow realtime | Bóng bake nếu được cấu hình | Tùy mode, shadowmask và shadow distance |
| ProbeSphere nhận ánh sáng | Direct realtime | Probe/baked GI khi có dữ liệu | Direct realtime + probe GI tùy mode |
| Đổi Intensity tại runtime | Direct thường đổi | Dữ liệu bake giữ nguyên | Phần realtime đổi; phần bake giữ nguyên |
| Bounce màu từ tường đỏ | Cần hệ GI hỗ trợ | Có thể xuất hiện trong GI bake | Baked indirect thường giữ bounce ban đầu |
| GPU shadow cost | Có thể cao nếu bật shadows | Thường giảm phần shadow realtime của đèn đó | Ở giữa, phụ thuộc mode và cấu hình |
| Lightmap memory | Không bắt buộc do đèn realtime | Có dữ liệu bake | Có thể gồm lightmaps/shadowmask |

**Công bằng khi đo:** giữ nguyên camera, resolution, intensity, chất lượng shadow và số Light khác; chỉ thay **một biến** hoặc ghi rõ thay đổi kèm theo. Lightmap/phép bake nên được tạo riêng cho lượt tương ứng.

## 10. C# minh họa: đèn thay đổi và Sphere di chuyển

### 10.1. Script `RealtimeLampPulse.cs`

Tạo file `Assets/Scripts/RealtimeLampPulse.cs`, gắn lên TestPointLight:

```csharp
using UnityEngine;

[RequireComponent(typeof(Light))]
public sealed class RealtimeLampPulse : MonoBehaviour
{
    [SerializeField, Min(0f)] private float baseIntensity = 2f;
    [SerializeField, Min(0f)] private float amplitude = 0.75f;
    [SerializeField, Min(0f)] private float cyclesPerSecond = 0.5f;

    private Light lightSource;

    private void Awake()
    {
        lightSource = GetComponent<Light>();
    }

    private void Update()
    {
        // Time.time dùng scaled time; khi pause bằng
        // Time.timeScale = 0, xung cũng dừng.
        float phase = Time.time * cyclesPerSecond *
                      Mathf.PI * 2f;

        float intensity = baseIntensity +
                          amplitude * Mathf.Sin(phase);

        lightSource.intensity = Mathf.Max(0f, intensity);
    }

    private void OnDisable()
    {
        if (lightSource != null)
        {
            lightSource.intensity = baseIntensity;
        }
    }
}
```

Đây là script **điều khiển giá trị của Light**, không tự tính GI. Kết quả phụ thuộc Mode:

- **Realtime:** direct light/shadow phù hợp pipeline có thể thay ngay.
- **Baked:** Light đổi intensity trong Inspector khi chạy nhưng **không làm lightmap hoặc Light Probe đã bake đổi**.
- **Mixed:** thành phần realtime đổi, nhưng phần đã bake vẫn giữ dữ liệu bake cũ.

Nếu cần ánh sáng gián tiếp cập nhật liên tục theo đèn chớp, phải chọn giải pháp GI/rendering khác có hỗ trợ, không chỉ sửa code Update.

### 10.2. Script `ProbeTraveller.cs`

Tạo file `Assets/Scripts/ProbeTraveller.cs`, gắn lên ProbeSphere:

```csharp
using UnityEngine;
using UnityEngine.Rendering;

[RequireComponent(typeof(Renderer))]
public sealed class ProbeTraveller : MonoBehaviour
{
    [SerializeField] private Vector3 travelAxis = Vector3.right;
    [SerializeField, Min(0f)] private float distance = 2f;
    [SerializeField, Min(0f)] private float cyclesPerSecond = 0.15f;

    private Vector3 origin;
    private Renderer meshRenderer;

    private void Awake()
    {
        origin = transform.position;
        meshRenderer = GetComponent<Renderer>();

        // Dành cho đối tượng không nhận lightmap tĩnh.
        meshRenderer.lightProbeUsage = LightProbeUsage.BlendProbes;
    }

    private void Update()
    {
        Vector3 axis = travelAxis.sqrMagnitude > 0f
            ? travelAxis.normalized
            : Vector3.right;

        float phase = Time.time * cyclesPerSecond *
                      Mathf.PI * 2f;

        transform.position = origin + axis *
                             (Mathf.Sin(phase) * distance);
    }

    private void OnDisable()
    {
        transform.position = origin;
    }
}
```

Sphere chỉ di chuyển để thử **cách Renderer nhận sáng qua không gian**. Script không dùng Rigidbody, do đó không nên coi chuyển động này là lời giải điều khiển nhân vật vật lý.

**Quan sát cần có:**

1. Bake dữ liệu và bố trí Light Probes ở cả vùng sáng/tối.
2. Sphere có thể thay đổi độ sáng khi di chuyển giữa các vùng được probes lấy mẫu.
3. Nếu Sphere vẫn quá tối hoặc không đổi, kiểm tra bake/probes, phạm vi nội suy, Light Probe Usage và vật liệu.
4. Nếu đổi Intensity của một Light Baked lúc Play, probes không tự được bake lại — đó là **hành vi dự kiến**, không phải lỗi script.

## 11. Cửa động, nhân vật và bóng đổ trong game thật

### 11.1. Cửa mở nhưng còn bóng trên nền

Giả sử một Door được đánh dấu Contribute GI và ở vị trí **đóng** khi bake. Sau đó C# xoay cửa sang trạng thái mở. Bóng tĩnh đã ghi vào lightmap của nền **không di chuyển** theo cửa.

Cách xử lý thực tế:

- Không bake đóng góp bóng **cần di chuyển** của cửa vào nền nếu người chơi nhìn thấy trạng thái đổi thường xuyên.
- Dùng một Light realtime/mixed và cài shadow caster/renderer phù hợp để cửa có bóng động khi cần.
- Nếu cửa chỉ thay đổi ở các mốc cố định, cân nhắc thiết kế ánh sáng/bake theo các trạng thái riêng nhưng phải quản lý dữ liệu và chuyển trạng thái đúng phiên bản; đây không phải nút đổi Light Mode runtime đơn giản.
- Với scene nhỏ hoặc game stylized, có thể chấp nhận bóng giả/đơn giản hơn nếu phù hợp thẩm mỹ và hiệu năng.

### 11.2. NPC nhận direct và indirect khác nhau

Một NPC chạy gần tường nhận:

- **Direct realtime:** từ đèn realtime hoặc phần realtime của mixed light;
- **Indirect bake:** từ Light Probes/Probe Volumes;
- **Reflection:** từ Reflection Probe hoặc môi trường;
- **Shadow:** theo shadow caster/receiver, light mode và hỗ trợ pipeline.

Khi NPC đi vào khu vực hẹp, các probe xuyên tường có thể nội suy ánh sáng từ phòng bên cạnh. Đặt/tổ chức probes theo không gian và bề mặt ngăn cách; đừng giải quyết bằng cách tăng intensity toàn bộ scene.

### 11.3. Animation và gameplay phải độc lập dữ liệu bake

Baked lighting là dữ liệu render; nó **không khóa Transform, Animator hoặc Physics**. Nếu Player cần đèn pin, gameplay gửi trạng thái bật/tắt tới Light realtime. Nếu vũ khí phát sáng và cần tác động GI, phải có lựa chọn rendering phù hợp thay vì giả định material Emission tự làm cả phòng sáng lên.

Material emission **có thể tham gia baked GI** khi cấu hình tương ứng, nhưng đổi màu emission tại runtime không có nghĩa bounce đã bake tự cập nhật.

## 12. Đo hiệu năng và dung lượng

### 12.1. Chi phí thường dịch chuyển, không biến mất

| Lựa chọn | Chi phí giảm thường thấy | Chi phí phát sinh/cần lưu ý |
| --- | --- | --- |
| **Realtime** | Ít dữ liệu lightmap bake nếu không dùng GI bake. | GPU lighting/shadows và CPU culling mỗi frame; nhiều light/shadow đắt. |
| **Baked** | Giảm công tính lại direct lighting/shadow của bề mặt tĩnh đối với đèn được bake. | Lightmaps/probes chiếm storage/RAM, thời gian bake, chi phí lấy mẫu texture. |
| **Mixed** | Có thể giữ GI/bóng tĩnh đã bake và giảm một phần realtime work. | Vẫn có realtime light/shadow, cộng lightmaps/shadowmask/probes và giới hạn mode. |

Baked **không miễn phí ở runtime**: texture lightmap vẫn cần tải và được shader lấy mẫu. Mixed có thể **tốn nhiều bộ nhớ hơn dự kiến** do phải giữ cả baked data và realtime shadow resources.

### 12.2. Quy trình profiling có thể lặp

1. Dùng một scene, camera path và cùng resolution trên **player build**; cố định thời điểm/giá trị Intensity khi đo.
2. Đo **CPU frame time** và **GPU frame time** (ms), không chỉ FPS. Với mobile, quan sát thermal throttling sau nhiều phút.
3. Bật/tắt **Shadows** của realtime/mixed light theo từng lượt để cô lập chi phí shadow map.
4. So sánh số Light tác động lên vật, shadow distance, resolution, soft shadows và additional lights trong URP Asset.
5. Với baked/mixed, ghi **lightmap count**, atlas resolution, dung lượng build và memory snapshots.
6. Dùng **Frame Debugger** để quan sát render passes; dùng **Profiler** cho CPU/GPU, **Memory Profiler** nếu nghi lightmaps/probes giữ bộ nhớ ngoài dự kiến.
7. Kiểm tra chất lượng: ranh giới lightmap, bóng đổ, color bleeding, vật di động và trường hợp bật/tắt đèn.

Ở 60 FPS, toàn bộ frame có ngân sách xấp xỉ **16,7 ms**; một shadow pass chiếm 4 ms đã là phần đáng kể. Các con số phải đo trên phần cứng mục tiêu, không lấy giá trị trong Editor làm cam kết phát hành.

### 12.3. Quy tắc tối ưu theo ngữ cảnh

- **Mobile:** thử bake đèn nền và hạn chế additional lights có shadow realtime; xem render scale/shadow distance của URP.
- **PC/console:** có thể dùng nhiều realtime lights hơn nhưng vẫn phải đo CPU/GPU, GI và chi phí shadow.
- **Cảnh trong nhà:** thường hưởng lợi từ lightmap cho kiến trúc tĩnh và probes cho NPC.
- **Cảnh phá hủy/ngày đêm động:** cần cân nhắc kỹ giữa realtime, GI động được hỗ trợ, art direction và pipeline.
- **Scene lớn:** chia bối cảnh/probe/lightmap hợp lý, tránh bake độ phân giải quá cao cho vật nhỏ không cần thiết.

Không có bảng “Realtime = x ms, Baked = y ms” áp dụng cho mọi game. Số Light, kích thước khung hình, shadow, mesh, shader và pipeline quyết định chi phí.

## 13. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Đổi intensity của đèn Baked nhưng tường không sáng hơn | Lightmap đã bake, không tự cập nhật runtime. | Dùng Realtime/Mixed nếu cần direct runtime; bake lại khi thay dữ liệu tĩnh. |
| Bóng cửa còn trên nền sau khi mở | Cửa đã đóng góp bóng tĩnh vào lightmap. | Không bake bóng của vật cần di chuyển; dùng shadow động khi cần. |
| Đèn Mixed trông giống Baked | Lighting Mode, bake data, URP Asset/shadow settings hoặc đối tượng nhận sáng chưa phù hợp. | Kiểm tra mode phụ và phần direct/indirect riêng. |
| Nhân vật động tối bất thường | Thiếu Light Probes/Probe Volumes, renderer không dùng probes, nằm ngoài mẫu phù hợp. | Bố trí/bake probes, kiểm tra Light Probe Usage. |
| Bóng realtime không xuất hiện | Light Shadows tắt, URP Asset không hỗ trợ, quality/shadow distance hoặc renderer không cast/receive. | Kiểm tra từng tầng Light → Pipeline Asset → Renderer → Camera. |
| Bake xong cảnh có vệt đen hoặc rách sáng | UV lightmap chồng lấn, ít sample, texel density thấp hoặc seam. | Kiểm tra Generate Lightmap UVs, atlas, resolution/samples; bake lại. |
| Chỉ một số mesh nhận lightmap | Chưa bật Contribute GI/Receive GI hoặc mesh không có UV hợp lệ. | Kiểm tra MeshRenderer, Lightmapping visualization và bake output. |
| Baked GI trông đúng ở Editor nhưng sai trong build | Lighting Data Asset, scene/bake data, pipeline settings hoặc build target khác. | Kiểm tra scene saved và player build, assets/cài đặt cùng phiên bản. |
| Chuyển quality khiến bóng/đèn khác | Quality override pipeline asset, shadow distance hoặc lighting feature khác. | Xác minh Graphics và Quality hiện hành. |
| Thay emission làm mesh sáng nhưng tường không sáng | Emission/indirect GI đã bake hoặc realtime GI chưa được thiết lập. | Phân biệt emission shader với cập nhật GI môi trường. |
| FPS giảm sau khi bật Mixed | Realtime shadows vẫn chạy, lightmaps/shadowmask vẫn tốn bộ nhớ. | Profile CPU/GPU/Memory, chỉnh shadow và lightmap có kiểm chứng. |
| Bóng Shadowmask khác kỳ vọng ở xa | Shadow Distance, Distance Shadowmask/mode và pipeline support khác. | Thử gần/xa, kiểm tra Lighting Settings và supported features. |
| Menu Mixed Lighting khác bài hướng dẫn cũ | Phiên bản Unity/URP/HDRP có khác biệt tính năng. | Xem Inspector/tài liệu của đúng phiên bản project; không ép mode không hỗ trợ. |

**Mẹo chẩn đoán:** thử lần lượt **một đèn, một cube tĩnh, một Sphere động**. Khi ba thành phần đã đúng, mới thêm nhiều light, cửa động và hiệu ứng. Đừng đổi toàn bộ lighting/render pipeline cùng lúc rồi cố suy nguyên nhân.

## 14. Bài tập tự luyện

### Bài 1 — Chọn Light Mode

Chọn chế độ phù hợp và giải thích:

- A. Đèn trần của một phòng cố định, không bao giờ tắt.
- B. Đèn pin Player quay theo camera và có thể bật/tắt.
- C. Ánh sáng mặt trời của phố tĩnh, NPC di chuyển; muốn giữ một phần GI/bóng tĩnh bake nhưng có direct realtime.
- D. Hệ ngày/đêm đổi màu, hướng và cường độ, cần cả ánh sáng phản xạ môi trường thay đổi.

### Bài 2 — Bóng cửa mở

Một cửa ở vị trí đóng khi bake, được đánh dấu Contribute GI. Người chơi mở cửa nhưng bóng của cửa vẫn nằm trên sàn. Hãy giải thích **dữ liệu nào không đổi** và đề xuất cách xử lý nếu cửa mở thường xuyên.

### Bài 3 — Static và dynamic

Tường nhận lightmap, Sphere di động không nhận lightmap. Trong cảnh đã bake Baked Point Light, Sphere nhìn rất tối dù tường sáng. Nêu ít nhất **ba** mục cần kiểm tra trước khi tăng intensity của mọi Light.

### Bài 4 — Mixed và pipeline

Project URP đặt Directional Light Mixed; sau khi bake, static geometry có bóng nhưng NPC không có bóng như mong muốn. Vì sao chỉ đổi Mode = Mixed chưa đủ? Nêu các tầng cấu hình cần kiểm tra.

### Bài 5 — Đo hiệu năng

Một level mobile có 20 Point Lights, trong đó 8 đèn có realtime shadows, 12 đèn chiếu cố định. FPS thấp và lightmap memory chưa rõ. Đề xuất **ba lượt thử có kiểm soát** nhằm phân biệt chi phí shadow realtime và chi phí baked data.

### Gợi ý tự đối chiếu

**Bài 1:** A thường thử **Baked**; B dùng **Realtime**; C thử **Mixed** với Baked Indirect/Shadowmask theo pipeline; D không thể chỉ dựa một lightmap bake, cần chiến lược realtime/dynamic GI hoặc chuyển đổi dữ liệu lighting phù hợp sản phẩm. Không nhất thiết mọi trường hợp chỉ có một đáp án.

**Bài 2:** bóng static và GI trong lightmap đã bake không đổi khi Transform của cửa đổi. Bỏ đóng góp bake của cửa động, dùng realtime/mixed shadow cho cửa nếu cần, sau đó bake lại phần tĩnh phù hợp.

**Bài 3:** kiểm tra **Light Probe Group/Probe Volume** và bake data, `Renderer.lightProbeUsage`, vị trí probe có phủ đường đi không, vật liệu Sphere, Lighting Settings và Light Mode. Baked Point Light không tự chiếu direct realtime lên Sphere động.

**Bài 4:** kiểm tra **Mixed Lighting Mode** trong Lighting Settings, URP Asset có hỗ trợ shadow tương ứng không, Light Shadows, Renderer cast/receive shadows, Shadow Distance, Light Probes và phiên bản URP. Không đồng nhất baked static shadow với bóng động của NPC.

**Bài 5:** (1) Baseline đo CPU/GPU frame time và memory; (2) tắt shadows của 8 Point Lights, giữ các yếu tố khác cố định; (3) thử bake 12 đèn cố định và đo lại GPU time + lightmap memory/build size; (4) thử Mixed có chọn lọc khi thật sự cần. Giữ camera/resolution/số NPC giống nhau.

## 15. Checklist trước khi tích hợp vào GAME_UNITY

- [ ] Phân biệt rõ direct light, indirect GI, realtime shadow và dữ liệu lightmap/probe/shadowmask.
- [ ] Chọn Realtime/Baked/Mixed theo **sự thay đổi thật ở runtime**, không theo tên “chất lượng cao/thấp”.
- [ ] Lighting Mode phụ của Mixed đã được kiểm tra trong **đúng pipeline và Unity version**.
- [ ] Bề mặt cố định được cấu hình Contribute GI/Receive GI, có lightmap UV phù hợp.
- [ ] Không bake bóng tĩnh của những đối tượng sẽ chuyển động gây lỗi rõ ràng.
- [ ] Nhân vật động có cấu hình Light Probes/Probe Volumes phù hợp; Reflection Probe được dùng đúng mục đích.
- [ ] Đã kiểm tra URP/HDRP asset, Light shadow settings, Camera, Shadow Distance và quality overrides.
- [ ] Bake xong đã lưu scene/Lighting Data Asset, kiểm tra kết quả và thử player build.
- [ ] Đèn Baked thay đổi runtime **không** được coi là đã cập nhật lightmap/GI.
- [ ] Với Mixed, đã thử vật tĩnh, vật động, bóng gần/xa và dữ liệu bake sau khi đổi light.
- [ ] Đã kiểm tra artifacts UV, seams, texel density, probe placement và lightmap memory.
- [ ] Đã đo CPU/GPU frame time, shadow workload, build size, memory và độ ổn định trên thiết bị đích.
- [ ] Script/Gameplay bật/tắt đèn không mâu thuẫn với giới hạn của phương pháp lighting đã chọn.

**Kết luận:** **Realtime** ưu tiên phản ứng tức thời của ánh sáng trực tiếp nhưng có chi phí tính toán; **Baked** chuyển công việc chiếu sáng tĩnh sang dữ liệu đã tính sẵn; **Mixed** kết hợp cả hai theo chế độ phụ và khả năng của render pipeline. Khi phân biệt lightmaps, probes, shadowmask và realtime shadows, bạn có thể chiếu sáng scene Unity đẹp hơn mà vẫn giữ logic cửa/nhân vật đúng, tài nguyên hợp lý và hiệu năng phù hợp thiết bị đích.
