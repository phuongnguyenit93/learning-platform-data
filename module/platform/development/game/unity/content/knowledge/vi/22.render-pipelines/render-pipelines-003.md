# Quản lý pipeline asset, renderer và cấu hình chất lượng

> **Chương:** Render pipeline  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình C# với MonoBehaviour, tích hợp hình ảnh, ánh sáng, âm thanh, vật lý, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một scene Unity có thể chạy mượt trên PC nhưng chậm trên điện thoại, dù cả hai dùng cùng model và gameplay. Khi giảm độ phân giải kết xuất hoặc chất lượng bóng đổ, nhóm phát triển thường chỉnh nhầm chỗ: **Pipeline Asset** định nghĩa nhiều khả năng và mức chi phí toàn cục, **Renderer Data** xác định cách dựng khung hình và các Renderer Feature, còn **Quality Settings** chọn bộ cấu hình phù hợp thiết bị. Nếu chỉ đổi `QualitySettings.SetQualityLevel` mà mọi quality level cùng tham chiếu một URP asset, một số mục tiêu tối ưu có thể **không thay đổi**.

Bài này dùng **Universal Render Pipeline (URP)** làm ví dụ chính vì phù hợp nhiều dự án Unity 2D/3D. Các nguyên tắc tổ chức cấu hình, kiểm tra shader và đo trên player build cũng giúp phân biệt Built-in Render Pipeline và HDRP. Bạn sẽ thiết lập **hai mức chất lượng Low/High**, xác minh asset đang hoạt động và tránh những lỗi như chuyển quality nhưng hiệu ứng vẫn giữ nguyên hoặc camera chọn sai renderer.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **Built-in Render Pipeline**, **URP** và **HDRP**, biết vì sao không thể hoán đổi chúng như một tùy chọn đồ họa đơn giản.
2. Giải thích vai trò của `RenderPipelineAsset`, `UniversalRenderPipelineAsset`, **Universal Renderer Data**, **2D Renderer Data**, **Renderer Feature** và Camera.
3. Xác định quy tắc chọn pipeline đang hoạt động qua **Graphics Settings** và **Quality Settings**.
4. Tạo cấu hình URP **Low/High** theo thiết bị đích, không vô tình sửa chung Renderer Data của hai mức.
5. Kiểm soát Render Scale, MSAA, shadow, additional lights, HDR và post-processing theo mục tiêu chất lượng/hiệu năng.
6. Dùng C# đổi quality level theo **tên**, kiểm tra pipeline đang active, không hard-code index.
7. Chẩn đoán vật liệu màu hồng, renderer không hỗ trợ tính năng, camera stacking không đúng và khác biệt giữa Editor với bản build.
8. Lập quy trình profiling và kiểm thử trước khi áp cấu hình lên PC, mobile hoặc nền tảng khác.

## 2. Ba pipeline không phải ba cấp chất lượng

| Pipeline | Đặc điểm | Thường phù hợp với | Điều cần chú ý |
| --- | --- | --- | --- |
| **Built-in Render Pipeline** | Hệ render truyền thống của Unity; không dùng SRP asset giống URP/HDRP. | Dự án cũ hoặc hệ shader/asset đang phụ thuộc Built-in. | Không thể trực tiếp dùng nhiều shader/feature thiết kế riêng cho URP/HDRP. |
| **URP** | Scriptable Render Pipeline hướng tới nhiều nhóm phần cứng, hỗ trợ workflow 2D và 3D tùy renderer. | Mobile, PC, console và game cần kiểm soát chất lượng theo cấu hình. | Các tính năng và hiệu quả thực tế phụ thuộc phiên bản URP, renderer và phần cứng. |
| **HDRP** | Pipeline chuyên cho chất lượng hình ảnh cao với yêu cầu phần cứng/tính năng riêng. | Game/ứng dụng đặt ưu tiên cao vào đồ họa trên nền tảng HDRP hỗ trợ. | Không phải nút “High” của URP; vật liệu, shader và tính năng không thay thế qua lại tùy tiện. |

**Không nên lập bộ preset “Low = URP, High = HDRP” bằng cách đổi pipeline mỗi khi người chơi kéo thanh chất lượng.** Đây là hai hệ rendering có khác biệt về shader, post-processing, lighting và hỗ trợ platform. Chọn pipeline chính theo phạm vi sản phẩm; sau đó tạo các cấp chất lượng **bên trong pipeline ấy**.

Nếu bạn chuyển dự án từ Built-in sang URP, phải đánh giá lại **materials/shaders**, lighting, camera, post-processing và custom render code. Một shader Built-in không tương thích có thể khiến material **màu hồng**; tăng Quality Level không chữa được lỗi shader.

### 2.1. SRP và tên asset

`RenderPipelineAsset` là loại asset cấu hình pipeline trong hệ Scriptable Render Pipeline (SRP). Khi dùng URP, loại cụ thể là `UniversalRenderPipelineAsset`.

Trong một project, bạn có thể thấy nhiều tên tương tự:

```text
URP_High.asset                    ← URP Pipeline Asset
URP_Low.asset                     ← URP Pipeline Asset
Renderer_3D_High.asset            ← Universal Renderer Data
Renderer_3D_Low.asset             ← Universal Renderer Data
Renderer_2D.asset                 ← 2D Renderer Data (nếu dùng 2D)
```

Đặt tên theo **vai trò**, không chỉ “Asset 1”, “Asset 2”. Renderer Data là asset riêng được Pipeline Asset tham chiếu; nó **không tự trở thành pipeline** chỉ vì có tên “Renderer”.

## 3. Phân tầng cấu hình: Pipeline Asset, Renderer Data, Camera, Quality

```mermaid
flowchart TD
    G["Project Settings > Graphics: pipeline mặc định"] --> S{"Quality level có pipeline override?"}
    Q["Project Settings > Quality: mức Low / High"] --> S
    S -- "Có" --> P["URP Pipeline Asset theo quality"]
    S -- "Không" --> G2["Dùng pipeline mặc định ở Graphics"]
    G2 --> P
    P --> R["Renderer List: Universal / 2D Renderer Data"]
    R --> F["Renderer Features / render passes"]
    C["Camera: renderer lựa chọn, post-processing, stacking"] --> R
    P --> O["Render Scale, shadow, lights, MSAA, HDR..."]
    F --> X["Khung hình thực tế"]
    O --> X
```

Sơ đồ minh họa ưu tiên giữa Graphics và Quality. Khi pipeline mặc định ở Graphics là **null** và Quality cũng không có asset SRP, project có thể sử dụng Built-in Render Pipeline.

### 3.1. URP Pipeline Asset quản lý những gì?

Tùy phiên bản URP, Pipeline Asset cung cấp các nhóm thiết lập như:

- **Renderer List và Default Renderer:** danh sách Renderer Data có thể được Camera sử dụng.
- **Render Scale:** tỷ lệ độ phân giải render nội bộ so với độ phân giải đầu ra; giảm giá trị thường giảm lượng pixel phải xử lý, nhưng có thể giảm độ sắc nét.
- **Anti-aliasing** ở mức pipeline, ví dụ MSAA khi được hỗ trợ theo renderer/render path.
- **Lighting:** additional lights, giới hạn hoặc cách tính light, các thiết lập shadow.
- **Shadows:** khoảng cách bóng đổ, độ phân giải shadow atlas, soft shadows, cascade và các lựa chọn phụ thuộc phiên bản.
- **HDR và các tùy chọn chất lượng render** được cung cấp cho pipeline và renderer.
- **Các lựa chọn hiệu năng khác** được Unity/URP bổ sung hoặc thay đổi giữa các phiên bản.

Không giả định mọi trường đều có cùng tên hoặc cùng vị trí trên mọi Unity Editor. Unity 6 và các phiên bản URP trước đó có thay đổi Inspector, rendering path và cơ chế Render Graph; hãy dựa vào asset/phiên bản thực tế trong project.

### 3.2. Renderer Data quản lý những gì?

**Universal Renderer Data** thường quyết định cách URP render camera 3D: renderer path (ví dụ Forward hoặc Deferred khi phiên bản/nền tảng hỗ trợ), các tùy chọn renderer và danh sách **Renderer Features**.

**2D Renderer Data** được thiết kế cho workflow render 2D của URP, chẳng hạn 2D Lights và Sprite-Lit materials. Nó **không phải** một preset chất lượng 3D thấp. Không mặc định một Renderer Feature viết cho Universal Renderer sẽ chạy trên 2D Renderer.

Một Pipeline Asset có thể tham chiếu **nhiều Renderer Data**. Mỗi Camera có thể dùng renderer mặc định hoặc chọn một renderer khác **trong danh sách của URP asset đang active**, tùy hỗ trợ của renderer/camera và phiên bản URP.

### 3.3. Renderer Feature khác Renderer Data

Một **Renderer Feature** bổ sung hoặc cấu hình các bước render cho renderer cụ thể: chẳng hạn hiệu ứng outline custom, render một nhóm object hoặc một custom pass được URP hỗ trợ. Feature nằm trong **Renderer Data**; nó không tự áp dụng cho tất cả Renderer Data trong project.

Ví dụ:

```text
URP_High
  Renderer List
    [0] Renderer_3D_High
           Renderer Features: CharacterOutline
    [1] Renderer_2D

URP_Low
  Renderer List
    [0] Renderer_3D_Low
           Renderer Features: (không có CharacterOutline)
    [1] Renderer_2D
```

Nếu cả `URP_High` và `URP_Low` **tham chiếu cùng một `Renderer_3D`**, chỉnh Feature ở Renderer Data đó có thể ảnh hưởng **cả hai quality levels**. Muốn tắt Feature chỉ ở Low, dùng Renderer Data tách biệt hoặc triển khai một cơ chế bật/tắt được thiết kế và kiểm thử rõ ràng.

**Chú ý Render Graph:** ở URP mới, custom renderer features/passes có thể phải tương thích Render Graph hoặc cơ chế compatibility được phiên bản đó cung cấp. Đừng sao chép script custom pass của một tutorial URP cũ rồi coi nó chắc chắn chạy trong Unity 6.

### 3.4. Camera không quyết định tất cả

Camera có các thiết lập riêng như clear/background, projection, clipping planes, volume/post-processing và lựa chọn renderer qua URP additional camera data. Nhưng Camera **không thay thế** pipeline asset toàn cục.

Cần kiểm tra:

- Camera đang dùng **renderer nào trong danh sách của pipeline active**?
- Renderer đó có hỗ trợ camera stacking, post-processing và feature bạn định dùng không?
- Base/Overlay Camera được cấu hình đúng mô hình camera stacking của phiên bản URP chưa?
- Layer, Volume Layer Mask và Renderer Feature có lọc đúng các object cần render không?

Khi thay URP asset ở runtime, **danh sách renderer hoặc index khác nhau** có thể làm một Camera chọn renderer không như dự định. Giữ cấu trúc danh sách đồng nhất giữa Low/High hoặc kiểm tra lại mọi Camera khi thay profile.

## 4. Graphics Settings và Quality Settings: ai có hiệu lực?

### 4.1. Quy tắc ưu tiên quan trọng

Với dự án sử dụng URP:

1. **Project Settings → Graphics** chứa asset render pipeline **mặc định** (tên field tùy Unity version, ví dụ Default Render Pipeline).
2. **Project Settings → Quality** cho phép quality level có **Render Pipeline Asset** riêng.
3. Khi quality level hiện hành **có** override, URP asset trong quality level đó được sử dụng.
4. Khi quality level hiện hành **không có** override, Unity dùng pipeline mặc định tại Graphics.
5. Nếu cả hai đều không gán SRP asset, Built-in có thể là pipeline hiện hành.

Quy tắc này giải thích vì sao bạn thay `URP_High` ở Graphics nhưng Play vẫn dùng `URP_Low`: quality level hiện tại đang **override** bằng asset Low.

### 4.2. Quality Level còn quản lý nhiều thiết lập ngoài URP

Quality Settings có thể điều khiển các tham số chung của Unity, chẳng hạn giới hạn texture, v-sync hoặc thiết lập liên quan quality được hỗ trợ ở phiên bản/nền tảng đó. Mặt khác, **Render Scale**, additional lights hay shadow settings cụ thể của URP thường thuộc **URP Pipeline Asset**.

Điều đó dẫn tới hai loại thay đổi:

| Người dùng đổi | Nơi cần sửa hoặc gán | Lý do |
| --- | --- | --- |
| Render Scale từ 1.0 xuống 0.75 | URP Pipeline Asset của level Low | Thay đổi độ phân giải render nội bộ. |
| Shadow distance/resolution | URP Pipeline Asset phù hợp | Đây là chi phí shadow của URP. |
| Renderer Feature outline chỉ dành High | Renderer Data riêng của High | Feature thuộc renderer, không thuộc nút đổi quality trực tiếp. |
| Mức quality được chọn tại runtime | `QualitySettings.SetQualityLevel` | Chọn một cấu hình Quality Settings. |
| Pipeline mặc định khi level không override | Graphics Settings | Fallback của project. |
| Gợi ý render camera 2D khác camera 3D | URP Renderer List và lựa chọn Camera | Renderer type khác nhau có khả năng khác nhau. |

**Một preset chất lượng tốt là tổ hợp có chủ đích của Quality Level + URP Pipeline Asset + Renderer Data + Camera/Volume**, không phải chỉ là một tên “Ultra”.

### 4.3. Chất lượng theo từng platform

Các quality level có thể được chọn/mở cho những build target khác nhau. Project có thể đặt mặc định:

- **Mobile:** `Mobile_Low` hoặc `Mobile_Medium`.
- **Desktop:** `Desktop_High`.
- **Thiết bị yếu:** giảm render scale, shadow và số nguồn sáng bổ sung trước khi bỏ tất cả hiệu ứng.

Nhưng **tên level không phải cam kết hiệu năng**. Một điện thoại đời mới có thể chạy mức High, còn laptop dùng GPU tích hợp có thể cần Low. Cần profile trên thiết bị thật và cho người chơi chỉnh nếu sản phẩm hỗ trợ.

## 5. Thiết kế hai cấu hình URP Low/High

### 5.1. Mục tiêu thí nghiệm

Tạo **một scene 3D** gồm nền, vài Cube có material tương thích URP, một Directional Light đổ bóng, một số Point Lights và Camera. Giữ nguyên gameplay/scene; chỉ đổi cấu hình render để so sánh.

Cấu hình gợi ý minh họa:

| Thiết lập | `Mobile_Low` | `Desktop_High` | Tác động cần đo |
| --- | --- | --- | --- |
| URP Pipeline Asset | `URP_Low` | `URP_High` | Asset active có đổi đúng không? |
| Renderer Data mặc định | `Renderer_3D_Low` | `Renderer_3D_High` | Có/không có Renderer Feature riêng. |
| Render Scale | **0.75** | **1.0** | Độ nét, GPU pixel cost, memory render target. |
| MSAA | **Off/1x** | **4x** khi được hỗ trợ | Răng cưa và GPU/memory. |
| Shadow Distance | **20** world units | **60** world units | CPU/GPU shadow workload theo scene. |
| Shadow Map Resolution | Thấp, ví dụ **512** | Cao hơn, ví dụ **2048** | Chất lượng bóng, bộ nhớ và GPU. |
| Additional Lights | Giảm số lượng/cách tính | Cho phép nhiều hơn khi cần | Lighting cost và độ trung thực. |
| Post-processing | Chỉ hiệu ứng thiết yếu | Bật hiệu ứng được duyệt | Chi phí Volume/Camera/GPU. |

Các số là **dữ kiện thử nghiệm**, không phải thiết lập chuẩn cho mọi thiết bị. Chỉ bật hiệu ứng có ích đối với art direction thực tế. Trên một số cấu hình renderer, MSAA và lựa chọn rendering path/AA có hạn chế; hãy dùng tùy chọn Inspector mà pipeline cụ thể hỗ trợ.

### 5.2. Tạo đúng asset

1. Trong Package Manager, kiểm tra **Universal RP** (`com.unity.render-pipelines.universal`) đã được cài.
2. Dùng menu **Assets → Create → Rendering** tương ứng phiên bản Unity để tạo **URP Asset với Universal Renderer** hoặc tạo URP Pipeline Asset và Universal Renderer Data riêng.
3. Tạo/đặt tên `URP_Low`, `URP_High` và hai Renderer Data `Renderer_3D_Low`, `Renderer_3D_High`.
4. Với mỗi URP Pipeline Asset, mở **Renderer List** và gán Renderer Data tương ứng ở **Default Renderer**.
5. Nếu project có camera 2D, chỉ thêm `Renderer_2D` khi cần và kiểm tra khả năng tương thích. Với demo 3D, một Universal Renderer Data mỗi profile là đủ.
6. Đặt thông số Low/High theo bảng ở mục 5.1; lưu assets và tránh sửa nhầm Renderer Data của preset khác.

Có thể **duplicate** asset để nhanh tạo profile mới, nhưng phải kiểm tra cả danh sách reference sau khi duplicate: duplicate `URP_High` **không bảo đảm** đã duplicate luôn `Renderer_3D_High` mà asset đó đang tham chiếu. Nếu cả hai vẫn trỏ cùng Renderer Data, Renderer Features có thể vẫn được chia sẻ.

### 5.3. Gán Graphics và Quality

1. Mở **Edit → Project Settings → Graphics**.
2. Đặt **Default Render Pipeline** (hoặc field tương đương) là `URP_High` làm fallback.
3. Mở **Edit → Project Settings → Quality**.
4. Tạo hoặc đổi tên hai quality level: `Mobile_Low` và `Desktop_High`.
5. Gán field **Render Pipeline Asset** của `Mobile_Low` thành `URP_Low`.
6. Gán field **Render Pipeline Asset** của `Desktop_High` thành `URP_High`.
7. Xem các cột/nút chọn quality level áp dụng cho platform; đặt mặc định theo mục tiêu phát hành.
8. Thử chọn quality level trong Editor và quan sát thứ được dùng **thực tế**, không chỉ asset đang gán ở Graphics.

**Đừng xóa mọi quality level khác của dự án thật** chỉ để demo giống bảng. Nếu game đã có preset, tạo hai cấu hình thử trong project/branch phù hợp và không thay đổi ngầm setting phát hành.

## 6. Thực hành C#: chuyển Quality Level theo tên

Tạo file `Assets/Scripts/RenderQualityMenu.cs` và gắn component lên GameObject `RenderSettingsMenu` trong scene.

```csharp
using System;
using UnityEngine;
using UnityEngine.Rendering;

public sealed class RenderQualityMenu : MonoBehaviour
{
    [Header("Names must exist in Project Settings > Quality")]
    [SerializeField] private string lowLevel = "Mobile_Low";
    [SerializeField] private string highLevel = "Desktop_High";

    public void SelectLow()
    {
        TrySetQuality(lowLevel);
    }

    public void SelectHigh()
    {
        TrySetQuality(highLevel);
    }

    public bool TrySetQuality(string levelName)
    {
        if (string.IsNullOrWhiteSpace(levelName))
        {
            Debug.LogWarning("Tên quality level đang rỗng.", this);
            return false;
        }

        string[] names = QualitySettings.names;
        int index = Array.IndexOf(names, levelName);

        if (index < 0)
        {
            Debug.LogWarning(
                "Không tìm thấy quality level: " + levelName,
                this
            );
            return false;
        }

        if (QualitySettings.GetQualityLevel() != index)
        {
            // Có thể gây thay đổi tài nguyên/render state tốn chi phí.
            QualitySettings.SetQualityLevel(
                index,
                applyExpensiveChanges: true
            );
        }

        ReportActiveSettings();
        return true;
    }

    public void ReportActiveSettings()
    {
        int currentIndex = QualitySettings.GetQualityLevel();
        string[] names = QualitySettings.names;

        string currentName =
            currentIndex >= 0 && currentIndex < names.Length
                ? names[currentIndex]
                : "(unknown)";

        RenderPipelineAsset pipeline =
            GraphicsSettings.currentRenderPipeline;

        string pipelineName = pipeline != null
            ? pipeline.name
            : "(Built-in / no SRP asset)";

        Debug.Log(
            $"Quality = {currentName}; Pipeline = {pipelineName}",
            this
        );
    }

    private void Start()
    {
        ReportActiveSettings();
    }
}
```

### 6.1. Nối UI và quan sát

1. Tạo Canvas và hai Button: **Low** và **High**.
2. Gắn `RenderQualityMenu` lên `RenderSettingsMenu`.
3. Nối Button **Low → SelectLow()**, **High → SelectHigh()**.
4. Kiểm tra tên ở Inspector **khớp chính xác** hai quality levels đã tạo.
5. Nhấn Play, bấm Low/High rồi đọc Console: dòng log phải nêu đúng tên quality và pipeline đang active.
6. Quan sát bóng đổ, độ nét, ánh sáng và thông số Profiler. Nếu pipeline active đúng nhưng màn hình hầu như không đổi, có thể scene không sử dụng tính năng bạn vừa giảm (ví dụ chưa có bóng đổ hoặc additional lights).
7. Thử sửa tên Inspector thành `Mobile_Missing`. Script phải **từ chối** và giữ quality hiện tại, không đổi ngẫu nhiên sang level 0.

**Vì sao chọn bằng tên?** Chỉ số quality level có thể thay đổi khi nhóm thêm, xóa hoặc sắp xếp profile. `Array.IndexOf` giúp tránh việc “index 0” vô tình thành preset khác. Tuy nhiên, tên level vẫn phải được quản lý như một phần cấu hình dự án và được kiểm tra trong build.

### 6.2. Không gọi SetQualityLevel mỗi frame

Chuyển quality level có thể khiến engine đổi pipeline asset, tạo lại resource hoặc thay đổi trạng thái render; chi phí có thể thấy thành **frame hitch**. Chỉ đổi khi:

- Người chơi xác nhận trong menu cài đặt;
- Game bước vào màn loading/checkpoint thích hợp;
- Một hệ thống tự điều chỉnh chất lượng đã có phép đo ổn định và ngưỡng chống dao động.

Không tự động bật Low khi FPS một frame giảm rồi bật High lại ở frame kế tiếp. Nếu thiết kế adaptive quality, cần lấy mẫu qua khoảng thời gian, hysteresis, cooldown và giới hạn những thông số có thể đổi an toàn.

## 7. Renderer List, lựa chọn camera và Renderer Features

### 7.1. Kiểm tra Renderer mặc định

Trong `URP_High`:

- Renderer index mặc định phải trỏ tới `Renderer_3D_High`.
- `Main Camera` dùng **Default Renderer** trừ khi bạn chủ động override renderer trong URP Camera Inspector.
- Khi Camera chọn một renderer khác, xác minh nó hiện diện trong **Renderer List** của **cả URP_Low và URP_High** nếu game đổi quality trong runtime.

Nếu bạn có camera UI Overlay và Base Camera, hãy cấu hình **camera stacking** đúng theo loại renderer và phiên bản URP. Không giả định mọi tổ hợp 2D Renderer, Universal Renderer, Base/Overlay đều cho phép stacking giống nhau.

### 7.2. Ví dụ Renderer Feature dành riêng High

Giả sử cần một **outline hiệu ứng** cho PC:

1. Tạo hoặc sử dụng Renderer Feature **tương thích phiên bản URP hiện tại**.
2. Thêm Feature đó vào **`Renderer_3D_High`**.
3. Không thêm vào `Renderer_3D_Low` nếu muốn tiết kiệm chi phí cho Low.
4. Kiểm tra Layer Mask/Render Pass Event hoặc thiết lập tương đương của Feature; đừng mặc định Feature tự vẽ đúng đối tượng.
5. Vào Play, dùng nút Low/High và **Frame Debugger** hoặc Profiler để xác minh pass/hiệu ứng chỉ xuất hiện trong cấu hình đã định.

Cùng một **Volume Profile** có thể tồn tại ở scene cả hai mức. Nếu Low và High không muốn cùng hiệu ứng post-processing, cần điều khiển thông qua Camera/Volume/profile hoặc pipeline feature phù hợp; **chỉ đổi tên Quality Level không tự bật/tắt mọi Volume override**.

### 7.3. Render pipeline khác material và shader

Một ví dụ dễ gặp:

- Material dùng shader `Standard` dành cho Built-in.
- Project chuyển sang URP.
- Prefab vẫn còn reference đến material đó nhưng hiển thị màu hồng.

Đây là vấn đề **shader tương thích với pipeline**, không phải do `Render Scale` hay `Quality Level`. Hãy dùng công cụ chuyển đổi material tương thích URP được Unity cung cấp theo phiên bản, kiểm tra shader custom/Shader Graph, rồi thử lại trong player build.

Không thay mọi shader bằng `URP/Lit` mà bỏ qua nhu cầu **Sprite-Lit**, **Unlit**, transparency, normal maps hoặc shader riêng của nhân vật. Chọn theo loại nội dung và renderer đang dùng.

## 8. Điều chỉnh chất lượng theo ngân sách khung hình

### 8.1. Phân biệt CPU và GPU

| Thiết lập | Thường tác động chính | Cần quan sát |
| --- | --- | --- |
| **Render Scale thấp hơn** | Số pixel xử lý, GPU/RT memory | Độ nét, UI composition, GPU frame time. |
| **Shadow distance/resolution** | Shadow pass, GPU và đôi khi CPU/culling | Bóng gần/xa, độ phân giải và GPU cost. |
| **Additional lights** | Chi phí lighting, số light ảnh hưởng vật | Phản xạ/ánh sáng mất đi, GPU cost. |
| **MSAA/AA** | Chi phí xử lý răng cưa tùy renderer | Chất lượng cạnh, GPU memory/time, tương thích. |
| **Post-processing** | Các pass toàn màn hình, GPU | Bloom, color grading, blur, TAA tùy hỗ trợ. |
| **Renderer Features** | Pass vẽ thêm, lọc object, bandwidth | Feature có thực sự cần ở mọi preset? |
| **LOD/occlusion culling** | Số vật thể/vertex/draw được render | CPU culling, GPU vertex/pixel, popping. |
| **Độ phức tạp shader** | GPU fragment/vertex | Overdraw, texture sampling, bandwidth. |

Render Scale = **0.75** nghĩa là mỗi chiều render nội bộ khoảng **75%** so với full resolution khi tính năng được áp dụng. Với giả định chiều rộng và cao cùng giảm, số pixel lý tưởng khoảng \(0.75^2 = 0.5625\), tức **56,25%**. Nhưng **không suy ra FPS tăng 1/0,5625 lần**: CPU, shadows, post-processing và các pass không nhất thiết cùng scale như vậy.

Tương tự, giảm shadow resolution không chắc tăng hiệu năng nếu scene không có light đổ bóng hoặc GPU vốn đang nghẽn ở shader khác.

### 8.2. Chất lượng hình ảnh là một phần của yêu cầu

Điều chỉnh Low không nên làm game **mất gameplay readability**:

- Shadow thấp có thể làm nhân vật khó xác định vị trí so với nền;
- Render Scale quá nhỏ khiến chữ trên UI hoặc chi tiết quan trọng khó đọc;
- Tắt đèn bổ sung có thể làm vật phẩm mục tiêu không nổi bật;
- Tắt outline có thể ảnh hưởng khả năng nhận diện địch.

Đối với game 2D, Sprite-Lit materials và 2D Lights có phụ thuộc vào **2D Renderer Data**. Đổi sang Universal Renderer 3D chỉ để “nhẹ hơn” có thể làm hệ ánh sáng 2D không hoạt động đúng.

### 8.3. Chỉ số đo

- **CPU frame time (ms)** và **GPU frame time (ms)** trong Profiler.
- Thời gian cụ thể của render passes/shadows khi công cụ và nền tảng hỗ trợ.
- Số draw calls/batches, số object visible, GPU memory và render target allocation.
- Frame spike ngay khi đổi quality.
- Chất lượng hình ảnh ở cảnh **đông vật thể, nhiều đèn, bóng đổ** và cảnh **tối/sáng**.
- Độ ổn định sau vài phút trên mobile để phát hiện throttling nhiệt.

Đo bằng **Development Build/Profiler** khi cần, sau đó kiểm tra lại bản build phát hành. Editor có Scene view và nhiều công việc phụ, không đại diện đầy đủ cho hiệu năng thiết bị đích.

## 9. Kiểm thử hai chất lượng trong một scene

### 9.1. Ma trận thao tác

| Test | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **T1 — Graphics fallback** | Gỡ override pipeline của quality hiện tại, giữ Graphics = URP_High. | URP_High trở thành asset SRP đang active. |
| **T2 — Low override** | Chọn Mobile_Low, có pipeline override URP_Low. | Log pipeline active = URP_Low. |
| **T3 — High override** | Chọn Desktop_High. | Log pipeline active = URP_High. |
| **T4 — Render Scale** | So sánh Low 0.75 với High 1.0. | Khác biệt độ nét và GPU time khi cảnh có đủ tải pixel; không cam kết FPS cụ thể. |
| **T5 — Shadow** | Bố trí Directional Light, đặt object đổ bóng. | Shadow distance/quality khác theo preset, không ảnh hưởng logic di chuyển. |
| **T6 — Feature** | Feature outline chỉ có ở Renderer_3D_High. | Hiệu ứng/pass chỉ xuất hiện ở High nếu Camera dùng đúng renderer. |
| **T7 — Camera** | Chọn renderer ngoài danh sách hoặc đổi Renderer List giữa profile. | Phát hiện lựa chọn sai, sửa lại thứ tự và tham chiếu. |
| **T8 — Shader** | Thử material đúng URP và một material Built-in chưa chuyển đổi. | Phân biệt lỗi tương thích shader với chất lượng render. |
| **T9 — Tên sai** | Gọi SelectLow với tên không có trong Quality Settings. | Console cảnh báo, quality đang chạy không bị thay đổi. |
| **T10 — Build** | Chạy trên target PC/mobile đã cấu hình. | Quality mặc định, pipeline active và hình ảnh hoạt động đúng ngoài Editor. |

### 9.2. Quy trình kiểm chứng hình ảnh và chi phí

1. Lưu scene và chụp một **ảnh tham chiếu** ở cùng camera khi High.
2. Chuyển Low bằng button; quan sát trực tiếp các phần khác biệt đã cấu hình.
3. Nếu muốn so sánh chính xác, tạm giữ camera đứng yên, cùng resolution, cùng thời điểm hiệu ứng và ánh sáng.
4. Trong **Frame Debugger**, tìm những pass do Renderer Features sinh ra; trong Profiler, xem CPU/GPU time thay vì suy từ số pass.
5. Ghi lại frame spike ở thời điểm chuyển profile, không chỉ frame time ổn định sau khi chuyển.
6. Chạy cùng test trên thiết bị đích. Nếu GPU time không thay đổi khi giảm Render Scale, xem lại GPU bound/CPU bound và pipeline active.
7. Chỉ sau khi có kết quả mới điều chỉnh bảng preset, bảo đảm game vẫn dễ đọc và chơi được.

### 9.3. Bảng ghi kết quả

| Chỉ số | Mobile_Low | Desktop_High | Kết luận sau đo |
| --- | --- | --- | --- |
| Pipeline asset thực tế | Ghi tên | Ghi tên | Asset có đổi đúng? |
| Renderer Data đang dùng | Ghi tên | Ghi tên | Camera có dùng đúng renderer? |
| Render Scale | Ghi | Ghi | Khác độ phân giải nội bộ? |
| CPU frame time (ms) | Đo | Đo | Nút cổ chai CPU? |
| GPU frame time (ms) | Đo | Đo | Mức giảm chi phí pixel/light/shadow? |
| Peak render memory | Đo | Đo | Bộ nhớ render target có phù hợp? |
| Hình ảnh/độ đọc | Quan sát | Quan sát | Chấp nhận được cho gameplay? |
| Spike lúc chuyển level | Đo | Đo | Có cần chuyển trong loading screen? |

Không điền số performance giả định vào cột **Đo**. Hiệu quả thực tế phụ thuộc scene, resolution, build target, GPU và phiên bản URP.

## 10. Lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Đổi quality nhưng asset active không thay | Hai level cùng gán một URP asset, hoặc tên level không đúng. | Log `GraphicsSettings.currentRenderPipeline`; kiểm tra override ở Quality. |
| Sửa Graphics rồi Play vẫn dùng preset cũ | Quality hiện tại có pipeline override. | Kiểm tra Quality trước; nhớ Graphics là fallback. |
| Outline xuất hiện cả Low/High | Hai URP asset cùng tham chiếu một Renderer Data có Feature. | Tạo Renderer Data riêng hoặc kiểm soát Feature theo preset. |
| Đổi sang Low khiến camera mất tính năng | Renderer list/index không tương ứng hoặc renderer type không hỗ trợ tính năng. | Kiểm tra Default Renderer, camera override, camera stacking. |
| Sprite-Lit/2D Lights không đúng | Camera 2D đang dùng Universal Renderer 3D thay vì 2D Renderer. | Gán đúng 2D Renderer Data và material/shader 2D. |
| Model chuyển sang URP hiển thị màu hồng | Shader/material Built-in hoặc custom shader không tương thích. | Kiểm tra shader và workflow chuyển đổi materials. |
| Chỉnh Render Scale nhưng FPS không tăng | Nút cổ chai CPU hoặc pass chi phí không phụ thuộc pixel count. | So sánh CPU/GPU frame time trên player build. |
| Low bị răng cưa/nhòe | Render Scale thấp, AA không phù hợp hoặc upscaling bị giới hạn. | Thử độ phân giải, MSAA/post AA theo khả năng renderer. |
| Shadow biến mất quá sớm | Shadow distance hoặc shadow settings Low quá thấp. | Kiểm tra asset active, light/camera và shadow range. |
| Custom Render Feature lỗi sau nâng Unity | Khác biệt URP version/Render Graph/renderer API. | Cập nhật feature theo API version, kiểm tra console/build. |
| Play Mode đúng, build sai | Quality platform mặc định khác, asset/shader variants/build data khác. | Kiểm tra quality per-platform và build target/player logs. |
| Chuyển profile gây giật | Thay pipeline asset hoặc render resources tại runtime tốn thời gian. | Đổi trong menu/loading, hạn chế đổi thường xuyên, profile spike. |
| V-Sync và targetFrameRate gây kết quả khó so | V-Sync/giới hạn FPS vẫn chi phối fps quan sát. | Đọc CPU/GPU ms, ghi rõ V-Sync và platform frame cap. |

**Mẹo xác định lỗi:** kiểm tra theo thứ tự **Quality level → pipeline asset thực tế → Renderer Data của Camera → shader/material → hiệu ứng → Profiler**. Sửa đúng tầng trước khi tối ưu GPU.

## 11. Mở rộng cho dự án thực

### 11.1. Một Camera 3D và Camera UI

Nếu UI dùng Canvas **Screen Space Overlay**, UI có thể được render theo pipeline/compositing khác với world camera. Nếu dùng **Screen Space Camera** hoặc camera stacking, bạn phải kiểm tra renderer tương thích và thứ tự camera. Đừng dùng thêm camera chỉ vì muốn giảm chất lượng world; đôi khi tách UI bằng Canvas phù hợp đơn giản hơn.

### 11.2. Scene 2D và 3D cùng project

Với dự án có minigame 2D trong game 3D, có thể cần cả Universal Renderer Data và 2D Renderer Data trong danh sách renderer của URP asset. Tuy nhiên:

- Feature/post-processing/camera stacking không bảo đảm tương thích giống nhau.
- Dự án chuyển qua nhiều scene phải chọn camera renderer đúng với scene.
- Nếu Low/High dùng hai URP assets, cả hai phải chứa những renderer mà các scene có thể chọn.
- Sprite-Lit shader cần pipeline và renderer tương thích với 2D Lighting.

### 11.3. Lưu lựa chọn quality của người chơi

Unity quản lý quality level theo thiết lập runtime, nhưng nếu sản phẩm yêu cầu **giữ lựa chọn người chơi sau khi thoát và mở lại**, hãy có chính sách lưu riêng, chẳng hạn lưu **tên quality level** bằng `PlayerPrefs` và áp lại khi khởi tạo menu/bootstrapping sau khi danh sách quality level đã sẵn sàng.

Khi cập nhật game, một tên level cũ có thể đã bị đổi hoặc loại bỏ. Luôn có **fallback hợp lệ**; đừng load một index lưu từ bản trước rồi áp mù quáng. Không chứa thông tin bí mật trong PlayerPrefs.

### 11.4. Tối ưu quy trình nhóm

Nếu có nhiều artist, programmer và technical artist cùng sửa asset:

- Gán owner cho **Pipeline Asset**, **Renderer Data**, **Renderer Features** và **Quality presets**.
- Khi sửa Renderer Data dùng chung, ghi rõ profile/scene nào bị ảnh hưởng.
- Review shader variants, Renderer Feature mới, shadow cost, render scale và chi phí trên thiết bị đích.
- Lưu các asset cấu hình và file `.meta` trong version control.
- Dùng một scene benchmark lặp lại được để đánh giá trước/sau thay đổi.

Quản lý cấu hình có kỷ luật giúp tránh tình trạng một tính năng hình ảnh của màn chơi mới làm chậm toàn bộ thiết bị mobile ở các màn khác.

## 12. Bài tập tự luyện

### Bài 1 — Chọn đúng asset

Bạn có `URP_High` và `URP_Low`, nhưng cả hai đều tham chiếu `Renderer_Main` chứa Renderer Feature Outline. Bạn muốn outline **chỉ có ở High**. Phải sửa cấu trúc asset thế nào để không ảnh hưởng sai preset Low?

### Bài 2 — Quy tắc Graphics và Quality

Graphics đặt `URP_High`. Quality `Mobile_Low` override bằng `URP_Low` và đang active. Khi sửa Shadow Distance trên `URP_High`, hình ảnh lúc Play không đổi.

**Hỏi:** vì sao và bạn cần mở asset nào để kiểm tra Shadow Distance hiện có?

### Bài 3 — Tính số pixel theo Render Scale

Một scene render với kích thước lý tưởng **1920 × 1080** tại Render Scale 1.0. Nếu giảm hai chiều xuống 0.75 theo render scale, kích thước nội bộ xấp xỉ bao nhiêu và số pixel bằng khoảng bao nhiêu phần trăm mức gốc? Vì sao không được suy ngay FPS tăng tương ứng?

### Bài 4 — Camera 2D bị sai lighting

Scene 2D dùng Sprite-Lit material, đã bật 2D Lights, nhưng camera đang sử dụng Universal Renderer Data 3D. Hãy nêu tầng cấu hình cần kiểm tra và cách sửa có tính đến hai preset Low/High.

### Bài 5 — Khác biệt build với Editor

Trên Editor, High chạy tốt. Trên điện thoại, Build mặc định Low nhưng có bóng đổ quá xa và hiệu ứng outline vẫn xuất hiện. Hãy đề xuất thứ tự kiểm tra để phân biệt **sai quality**, **gán chung URP/Renderer Data** và **đặc tính camera**.

### Gợi ý tự đối chiếu

**Bài 1:** dùng hai Renderer Data riêng, ví dụ `Renderer_3D_High` chứa Feature và `Renderer_3D_Low` không chứa Feature; đảm bảo mỗi URP asset trỏ đúng renderer tương ứng.

**Bài 2:** `Mobile_Low` đang override pipeline của Graphics, nên pipeline active là `URP_Low`. Cần mở `URP_Low` và kiểm tra shadow settings của asset đó.

**Bài 3:** nội bộ khoảng **1440 × 810** pixel; diện tích `0.75² = 0.5625`, tức **56,25%** số pixel. GPU/CPU, shadow, shader và các pass khác không scale tuyến tính hoàn toàn, nên FPS không có hệ số tăng cố định.

**Bài 4:** kiểm tra **URP Renderer List**, 2D Renderer Data và lựa chọn renderer của camera; cả Low và High phải có renderer tương ứng nếu chuyển quality khi runtime, đồng thời dùng shader/material hỗ trợ 2D Lighting.

**Bài 5:** trước tiên log Quality Level và `GraphicsSettings.currentRenderPipeline` trên build; tiếp theo kiểm tra URP asset active, shadow settings, Renderer List và Renderer Data có bị chia sẻ không; cuối cùng kiểm tra camera, Feature và post-processing. Profile trên điện thoại thay vì suy từ Editor.

## 13. Checklist trước khi phát hành

- [ ] Đã chọn pipeline chính (Built-in/URP/HDRP) theo nền tảng và yêu cầu, không trộn như preset Low/High tùy tiện.
- [ ] Phân biệt rõ **URP Pipeline Asset**, **Renderer Data**, **Renderer Features**, **Camera** và **Quality Level**.
- [ ] Graphics default và Quality pipeline overrides có chủ đích; log xác nhận pipeline active thực tế.
- [ ] Low/High dùng những asset cần tách riêng; Renderer Data được chia sẻ chỉ khi chấp nhận chia sẻ Feature.
- [ ] Camera chọn renderer tồn tại/tương thích trong mọi URP asset có thể active.
- [ ] Thiết lập Render Scale, AA, shadows, additional lights, HDR và post-processing được kiểm tra qua hình ảnh và Profiler.
- [ ] Material/shader đúng pipeline; đã kiểm tra lỗi shader màu hồng và những feature tùy renderer.
- [ ] Có chính sách bật/tắt Renderer Feature và Volume phù hợp cho các preset.
- [ ] Nút đổi quality không hard-code index và không gọi SetQualityLevel mỗi frame.
- [ ] Đã đo **CPU/GPU frame time, memory, spike**, không chỉ FPS trong Editor.
- [ ] Kiểm tra Quality Levels mặc định theo từng build target và đã thử player build trên thiết bị đích.
- [ ] Có kế hoạch lưu lựa chọn quality người chơi, fallback khi đổi tên preset và version control asset cấu hình.

**Kết luận:** quản lý chất lượng hình ảnh trong Unity đòi hỏi hiểu đúng từng tầng cấu hình. **Graphics/Quality** xác định Pipeline Asset đang hoạt động; **Pipeline Asset** xác định ngân sách và các renderer khả dụng; **Renderer Data/Feature** quyết định nhiều bước kết xuất; còn **Camera, material và scene** quyết định những gì thực sự xuất hiện trên màn hình. Khi phân tách Low/High rõ ràng, đổi cấu hình có kiểm soát và đo trên thiết bị đích, GAME_UNITY có thể giữ hình ảnh nhất quán mà vẫn đáp ứng ngân sách hiệu năng của từng nền tảng.
