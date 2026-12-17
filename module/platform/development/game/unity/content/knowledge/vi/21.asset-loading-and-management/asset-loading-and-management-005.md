# Phân tích phụ thuộc và tài nguyên bị đóng gói trùng trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, bạn phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, viết C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Một prefab nhìn đơn giản có thể kéo theo texture, material, shader, animation clip, audio và nhiều tài nguyên khác. Nếu cùng một phụ thuộc được đưa vào **nhiều gói nội dung**, chi phí tải xuống, dung lượng lưu trữ và đôi khi bộ nhớ runtime có thể tăng không cần thiết.

Bài thuộc chương **Tải và quản lý tài nguyên**, tập trung vào việc **phân tích phụ thuộc** và **nhận diện tài nguyên bị đóng gói trùng**, nhất là khi dùng **Addressables/AssetBundles**. Sau bài, bạn có thể:

1. Đọc đồ thị tham chiếu từ scene và prefab đến material, texture, shader, clip và các asset con.
2. Phân biệt **tham chiếu lặp lại**, **một asset bị đóng vào nhiều bundle** và **hai asset có nội dung giống nhau**.
3. Xác định phạm vi phân tích: tài nguyên gắn với scene trong player, thư mục `Resources` và nội dung Addressables/AssetBundles.
4. Sử dụng `AssetDatabase.GetDependencies` để khoanh vùng **ứng viên có phụ thuộc chung**, rồi xác nhận bằng **Addressables Analyze** và **Build Layout** của bản build.
5. Cân nhắc đưa dependency dùng chung vào bundle riêng, gom nhóm asset hoặc giữ nguyên khi chi phí chia sẻ lớn hơn lợi ích.
6. Thiết kế phép đo dung lượng, thời gian tải và bộ nhớ trên thiết bị đích.
7. Tự xây một báo cáo Editor nhỏ để rà soát nguồn tham chiếu, có tiêu chí kiểm thử và quy trình sửa có thể lặp lại.

## 1. Dependency là gì và vì sao phát sinh ngoài dự kiến?

Một **dependency (phụ thuộc)** là asset mà một asset khác cần để hoạt động hoặc được dựng đúng. Unity có thể lần theo các liên kết được serialize trong file scene, prefab, material và một số loại asset khác.

Ví dụ:

```text
Level_A.unity
└── Guard.prefab
    ├── GuardBody.fbx
    │   ├── Mesh / Avatar
    │   └── Animation Clips
    ├── GuardBody.mat
    │   ├── T_Guard_BaseColor.png
    │   └── T_Guard_Normal.png
    ├── Guard.controller
    │   ├── Guard_Idle.anim
    │   └── Guard_Run.anim
    └── GuardAudio.asset / AudioSource reference
        └── S_Guard_Footstep.wav
```

Khi bạn tải **Guard.prefab**, những phụ thuộc cần thiết cũng phải sẵn sàng qua cơ chế đóng gói/tải mà dự án đã chọn. Từ góc nhìn gameplay, bạn có thể chỉ gọi một API để tải prefab; từ góc nhìn tài nguyên, điều đó có thể kích hoạt nhiều lần đọc và giải nén asset hoặc bundle.

### Trực tiếp và bắc cầu

- **Phụ thuộc trực tiếp:** `Guard.prefab` tham chiếu `GuardBody.mat`.
- **Phụ thuộc bắc cầu:** `Guard.prefab` cần `T_Guard_BaseColor.png` thông qua `GuardBody.mat`.
- **Phụ thuộc của nhiều gốc:** `Guard.prefab` và `Drone.prefab` cùng tham chiếu `M_Common.mat`, từ đó cùng phụ thuộc `T_Common.png`.

Một dependency xuất hiện **hai lần trong đồ thị tham chiếu** chưa đồng nghĩa bị lưu **hai lần trong một bundle**. Trong cùng một gói hoặc khi có một bundle dùng chung, nó có thể chỉ được đóng một lần và nhiều asset cùng tham chiếu đến cùng một object.

### Unity nhìn thấy những phụ thuộc nào?

`AssetDatabase.GetDependencies` rất hữu ích với **asset references mà Editor nhận diện**. Tuy nhiên, nó không chứng minh được mọi tài nguyên runtime mà game có thể tải, ví dụ:

- Đường dẫn được ghép từ chuỗi rồi gọi `Resources.Load`.
- Key hoặc label Addressables được tính động từ dữ liệu máy chủ.
- Asset tải từ hệ nội dung riêng, ngoài AssetDatabase hiện tại.
- Tài nguyên do script sinh tại runtime hoặc đến từ hệ phụ thuộc/đóng gói đặc thù.

Vì vậy, hãy xem đồ thị Editor là **một lớp bằng chứng**, không phải danh sách hoàn chỉnh cho mọi tình huống runtime.

## 2. Ba dạng “trùng” phải phân biệt

| Hiện tượng | Ví dụ | Có nhất thiết là lỗi? | Kiểm chứng bằng gì? |
| --- | --- | --- | --- |
| **Nhiều tham chiếu tới cùng asset** | Hai prefab dùng `T_Common.png` có cùng GUID | **Không**; đây là tái sử dụng bình thường | Dependency graph, GUID/path |
| **Cùng asset được đóng lặp giữa các bundle** | `T_Common.png` là implicit dependency của Bundle A và Bundle B | Có thể gây dung lượng dư | **Build Layout**, Analyze của Addressables |
| **Hai asset khác nhau nhưng nội dung giống nhau** | `T_Brick_A.png` và `T_Brick_Copy.png` có GUID khác dù pixel tương đương | Tùy mục đích; có thể là dữ liệu trùng không được chia sẻ | So asset nguồn, import settings, nội dung và layout |

**Điểm cốt lõi:** cùng GUID có thể xuất hiện nhiều lần trong báo cáo dependency mà build chỉ chứa một bản sao. Ngược lại, hai file khác GUID có nội dung gần như giống nhau **không tự được hệ thống hợp nhất** chỉ vì tên hoặc ảnh giống nhau.

Cũng đừng gộp các khái niệm **bundle trùng dữ liệu**, **asset được tải đồng thời hai lần trong bộ nhớ**, và **có hai instance GameObject**:

- Một prefab được instantiate 20 lần có 20 instance và các component của chúng; không nhất thiết nhân bản texture asset 20 lần trong GPU memory.
- Một texture xuất hiện ở hai bundle độc lập có thể gây **trùng byte trong nội dung phân phối** và có nguy cơ tạo các bản tải/đối tượng runtime riêng, nhưng mức bộ nhớ chính xác phải được đo.
- Một asset không bị đóng gói trùng vẫn có thể tốn nhiều RAM vì Read/Write texture, mipmaps, đối tượng được instantiate, cache hoặc lifetime quản lý sai.

## 3. Các nguồn nội dung ảnh hưởng đến cấu trúc đóng gói

Một dự án Unity có thể dùng nhiều cơ chế cùng lúc.

| Cơ chế | Cách tài nguyên được đưa vào/tải | Vấn đề thường gặp |
| --- | --- | --- |
| **Scene đưa vào player build** | Các asset được scene tham chiếu có thể được đưa vào player cùng dependencies | Asset lớn bị kéo vào player dù chỉ dùng một đoạn |
| **`Resources`** | Asset trong thư mục Resources được chuẩn bị để tải qua `Resources.Load`; các dependency liên quan cũng có thể được bao gồm | Nội dung không cần ngay vẫn làm player lớn; khó quản lý bản nào được dùng |
| **Addressables** | Dựa vào groups, labels, addresses, bundle build và catalog | Implicit dependency bị lặp trong nhiều bundle nếu đóng gói chưa phù hợp |
| **AssetBundles quản lý thủ công** | Build và nạp bundle trực tiếp, tự quản dependency/loading | Quên gói shared dependency, sai thứ tự nạp hoặc vòng đời unload |
| **Nội dung do package/pipeline sinh** | Asset/phụ thuộc được xử lý bởi công cụ build và renderer | Khó suy từ một prefab/path duy nhất |

### Lặp giữa built-in và nội dung phát riêng

Một texture được scene thuộc player build tham chiếu **đồng thời** là dependency trong một Addressables bundle có thể làm asset xuất hiện ở **hai phạm vi đóng gói**. Cấu trúc này khác với trường hợp hai Addressables bundles dùng chung một texture.

Addressables Analyze rất hữu ích để tìm vấn đề **giữa các bundle được quản lý bởi Addressables**. Nó **không phải bằng chứng đầy đủ cho mọi bản sao giữa player built-in, Resources và nội dung remote**. Muốn kết luận cần so sánh cấu trúc scene/player, Resources, Addressables build layout và thống kê build tương ứng.

**Đừng chọn cách “đưa mọi thứ vào Addressables” hoặc “đưa mọi thứ vào Resources” như một phép sửa chung.** Chọn một chiến lược **ownership**: nội dung nào có mặt cố định trong player, nội dung nào tải theo level/nhóm, nội dung nào cập nhật từ máy chủ.

## 4. Tình huống cụ thể: hai prefab chia sẻ material và texture

Giả sử một game arena có hai prefab:

- `Guard.prefab` thuộc nhóm `Enemy_Guard`.
- `Drone.prefab` thuộc nhóm `Enemy_Drone`.
- Cả hai cùng tham chiếu `M_CommonArmor.mat`.
- Material này tham chiếu `T_CommonArmor.png`.

```mermaid
flowchart TD
    G["Guard.prefab"] --> M["M_CommonArmor.mat"]
    D["Drone.prefab"] --> M
    M --> T["T_CommonArmor.png"]
    G --> A["Guard clips / mesh"]
    D --> B["Drone clips / mesh"]
    GA["Bundle_Guard"] -. "Có thể đóng implicit dependencies" .-> M
    DA["Bundle_Drone"] -. "Có thể đóng implicit dependencies" .-> M
```

Nếu `Guard` và `Drone` nằm trong **hai AssetBundles độc lập**, còn `M_CommonArmor` và `T_CommonArmor` không được phân tách thành nội dung dùng chung một cách có chủ đích, **mỗi bundle có thể chứa một bản sao implicit dependency**.

Ở đây, **cùng một GUID của texture** có thể xuất hiện trong hai gói khác nhau. Trong Editor chúng vẫn là một asset nguồn; sự trùng phát sinh **khi phân chia các gói**.

### So sánh hai phương án

**Phương án A — dependency được đóng lặp:**

```text
Bundle_Guard
├── Guard.prefab và dependencies riêng
├── M_CommonArmor.mat
└── T_CommonArmor.png

Bundle_Drone
├── Drone.prefab và dependencies riêng
├── M_CommonArmor.mat           ← cùng asset nhưng được đóng trong bundle khác
└── T_CommonArmor.png          ← trùng theo đóng gói
```

**Phương án B — có bundle dùng chung:**

```text
Bundle_Common
├── M_CommonArmor.mat
└── T_CommonArmor.png

Bundle_Guard
└── Guard.prefab và dependencies riêng
    └── tham chiếu tới Bundle_Common

Bundle_Drone
└── Drone.prefab và dependencies riêng
    └── tham chiếu tới Bundle_Common
```

Đặt material/texture được chia sẻ vào một **Addressables group/asset bundle** thích hợp có thể khiến hai prefab dùng **cùng một gói phụ thuộc**, thay vì hai bản implicit dependency. Trong Addressables, thường cần đánh dấu những asset dùng chung thành Addressable và tổ chức group/bundle packing sao cho chúng thực sự nằm trong gói dùng chung; **chỉ đổi tên group không đủ để chứng minh điều đó**.

**Quan trọng:** sau khi tái cấu trúc, **build lại nội dung** và xem Build Layout. Nếu shader, material khác hoặc texture được tham chiếu trực tiếp ngoài dự kiến, vẫn có thể tồn tại những phụ thuộc trùng ở gói khác.

## 5. Phép tính dung lượng và những gì phép tính không cho biết

Xét một phép đo giả định: trong mỗi bundle, tập `M_CommonArmor + T_CommonArmor` chiếm **3,0 MiB dữ liệu đóng gói**. Bỏ qua metadata bundle, header, checksum và các thay đổi tỉ lệ nén khi chia nhóm.

| Phương án | Dữ liệu riêng Guard | Dữ liệu riêng Drone | Dependency chung được đóng | Tổng ước lượng |
| --- | ---: | ---: | ---: | ---: |
| Hai bundle đều chứa dependency | 5,0 MiB | 4,0 MiB | 3,0 + 3,0 MiB | **15,0 MiB** |
| Một bundle chung | 5,0 MiB | 4,0 MiB | 3,0 MiB | **12,0 MiB** |

Dung lượng có thể giảm theo mô hình:

\[
15,0-12,0=3,0\text{ MiB}
\]

\[
\text{Tỷ lệ giảm}=\frac{3,0}{15,0}=20\%
\]

**Đây chỉ là bài toán minh họa.** Khi build thực tế, dung lượng bundle còn phụ thuộc format texture, compression của bundle, metadata, alignment, kích thước block, việc chia bundle và tính năng build. Một bundle riêng cũng có overhead và có thể cần request/download riêng.

### Dung lượng tải xuống khác bộ nhớ runtime

- **Bundle/download size:** số byte cần phân phối, lưu cache hoặc tải xuống.
- **Memory runtime:** texture sau giải mã GPU, mesh, animation, các object instance, cache bundle và một số bản sao CPU.
- **Peak memory:** thời điểm nhiều scene hoặc hai nhóm nội dung đồng thời đang tồn tại.
- **Loading cost:** I/O, giải nén, đọc dependency, tạo đối tượng và upload texture lên GPU.

Giảm 3 MiB nội dung đóng gói **không có nghĩa GPU memory tự giảm đúng 3 MiB**. Bundle dùng chung có thể làm nội dung được tái sử dụng, nhưng cũng có thể giữ texture sống lâu hơn vì một nhóm khác vẫn còn tham chiếu tới nó. Kết luận về RAM/VRAM cần **Memory Profiler và thử nghiệm lifecycle**.

## 6. Quy trình phát hiện trùng bằng Addressables Analyze và Build Layout

Đối với dự án dùng **Addressables**, nên đi theo thứ tự từ kiểm tra nhanh đến bằng chứng build.

### Bước 1 — Xác định gói và luật sở hữu

Ghi lại:

- Asset gốc được yêu cầu tải: scene, enemy prefab, UI prefab, audio bank.
- Addressables group, kiểu packing: **Pack Together**, **Pack Separately** hoặc biến thể phù hợp.
- Đường phân phối: local/built-in hay remote.
- Dependency nào có chủ sở hữu riêng (`Shared_Materials`, `Shared_Textures`, v.v.).
- Những asset có thể được tải đồng thời.

Việc chia group cần phản ánh **tần suất sử dụng và vòng đời tải/unload**, không chỉ sơ đồ thư mục trên đĩa.

### Bước 2 — Chạy công cụ Analyze

Mở giao diện Addressables/Analyze tương ứng trong phiên bản package đã cài. Công cụ thường có quy tắc liên quan đến **duplicate bundle dependencies**, chẳng hạn **Check Duplicate Bundle Dependencies**. Chạy Analyze trên cấu hình hiện tại rồi đọc danh sách asset có khả năng được đóng lặp giữa các bundle.

Đối với từng kết quả, ghi lại:

| Trường cần lưu | Ví dụ |
| --- | --- |
| Asset path / GUID | `Assets/Art/Shared/T_CommonArmor.png` |
| Bundle hoặc nhóm liên quan | `Bundle_Guard`, `Bundle_Drone` |
| Đường tham chiếu | `Guard.prefab → M_CommonArmor.mat → texture` |
| Vai trò | Cùng một texture màu dùng cho hai enemy |
| Quyết định | Đưa vào shared group hay chấp nhận trùng |
| Trạng thái xác minh | Chưa build / đã xác minh bằng Build Layout |

**Analyze là công cụ sàng lọc.** Nó có thể báo ứng viên theo cơ chế quản lý bundle, nhưng **kết quả của bản build mới là bằng chứng** để nói asset nào được đóng vào gói nào sau khi thay đổi cấu hình.

### Bước 3 — Tạo và xem Build Layout

Chạy build nội dung Addressables cho **đúng platform và profile** định phân tích. Sử dụng **Build Layout Report** hoặc tính năng báo cáo bố cục nội dung có trong phiên bản Addressables của dự án. Vị trí report và cách bật tính năng có thể đổi theo package, nên kiểm tra tùy chọn build/report của phiên bản đang dùng, không giả định tên file hoặc đường dẫn report luôn cố định.

Bản layout hữu ích để xem:

- Danh sách bundles được sinh ra.
- Các asset **explicit** và **implicit** được đưa vào từng bundle.
- Dependency/cross-bundle references.
- Tài nguyên xuất hiện trong nhiều bundle và dung lượng tương ứng theo cách báo cáo.
- Bundles quá lớn hoặc chứa asset không cần cùng vòng đời.

Đối chiếu kết quả Analyze với Build Layout và ghi lại **cặp bundle + asset GUID/path** cụ thể. Không kết luận từ việc cùng tên texture xuất hiện trong hai báo cáo vì tên file có thể trùng nhưng GUID khác.

### Bước 4 — Sửa có phạm vi và build lại

Nếu kết quả cho thấy `T_CommonArmor.png` bị đóng trong cả `Bundle_Guard` và `Bundle_Drone`:

1. Xác định dependency đó được sử dụng chung thực sự.
2. Cân nhắc đánh dấu nó (và material chung cần thiết) thành Addressable.
3. Tổ chức vào một group hoặc bundle chia sẻ theo cấu hình build phù hợp.
4. Giữ hai enemy prefab ở gói có vòng đời phù hợp.
5. Rebuild nội dung và chạy lại Analyze/Build Layout.
6. Đo dung lượng bundle, số lần tải, thời gian load và memory lúc chuyển scene.

**Không chữa bằng cách đổi cấu hình packing ngẫu nhiên.** Pack Together có thể giảm lặp phụ thuộc nằm trong **cùng bundle**, nhưng cũng tăng kích thước tải và độ kết dính khi update; Pack Separately tăng độ linh hoạt tải riêng nhưng có thể lộ phụ thuộc dùng chung cần tách. Quyết định phải dựa trên graph và vòng đời nội dung.

## 7. C# Editor: tìm các asset phụ thuộc chung giữa những prefab được chọn

Đoạn mã dưới đây giúp người học **khoanh vùng** các asset được nhiều prefab/scene **tham chiếu gián tiếp**. Nó **không tự chứng minh asset đang bị đóng vào nhiều bundle**; dùng như bước đầu trước Analyze/Build Layout.

Tạo script `SharedDependencyInspector.cs` trong thư mục **Editor** của dự án (hoặc Editor-only assembly) nếu muốn thử nghiệm:

```csharp
#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

public static class SharedDependencyInspector
{
    [MenuItem(
        "Tools/Assets/Report Shared Dependencies")]
    private static void Report()
    {
        var usage = new Dictionary<string, List<string>>(
            StringComparer.Ordinal);

        int rootCount = 0;

        foreach (UnityEngine.Object selected in Selection.objects)
        {
            string root = AssetDatabase.GetAssetPath(selected);

            if (string.IsNullOrEmpty(root) ||
                AssetDatabase.IsValidFolder(root))
                continue;

            rootCount++;

            // Bao gồm phụ thuộc bắc cầu; bỏ bản thân root.
            var uniqueDependencies = new HashSet<string>(
                AssetDatabase.GetDependencies(root, true),
                StringComparer.Ordinal);

            uniqueDependencies.Remove(root);

            foreach (string dep in uniqueDependencies)
            {
                // Loại script để báo cáo art/content dễ đọc.
                if (dep.EndsWith(
                    ".cs", StringComparison.OrdinalIgnoreCase))
                    continue;

                if (!usage.TryGetValue(dep, out var owners))
                {
                    owners = new List<string>();
                    usage.Add(dep, owners);
                }

                owners.Add(root);
            }
        }

        if (rootCount < 2)
        {
            Debug.LogWarning(
                "Select at least two project assets, " +
                "such as prefab assets, not scene instances.");
            return;
        }

        var paths = new List<string>(usage.Keys);
        paths.Sort(StringComparer.Ordinal);

        int sharedCount = 0;

        foreach (string path in paths)
        {
            List<string> owners = usage[path];

            if (owners.Count < 2)
                continue;

            sharedCount++;
            Debug.Log(
                "SHARED SOURCE DEPENDENCY: " + path +
                "\nReferenced by:\n" +
                string.Join("\n", owners));
        }

        Debug.Log(
            "Roots=" + rootCount +
            ", shared dependency paths=" + sharedCount +
            ". This is NOT a bundle duplication report.");
    }

    [MenuItem(
        "Tools/Assets/Report Shared Dependencies", true)]
    private static bool Validate()
    {
        return Selection.objects.Length > 0;
    }
}
#endif
```

### Cách chạy và diễn giải

1. Trong **Project**, chọn đồng thời `Guard.prefab` và `Drone.prefab`. Chọn **prefab asset**, không chọn hai instance trong Hierarchy.
2. Chạy menu **Tools > Assets > Report Shared Dependencies**.
3. Kiểm tra Console: nếu cả hai prefab phụ thuộc `M_CommonArmor.mat` và `T_CommonArmor.png`, các path đó có thể xuất hiện trong báo cáo.
4. Mở kết quả build Addressables để xem **chúng có bị đóng trùng thật không**.

**Giới hạn của đoạn code:**

- Dùng `AssetDatabase.GetDependencies(root, true)` để lấy **phụ thuộc được nhận diện trong Editor**; không theo được mọi key được tạo động tại runtime.
- Chỉ đếm số **root được chọn** dùng dependency. Nếu chọn hai bản asset giống tên nhưng trỏ cùng đường dẫn do công cụ selection, danh sách không đại diện hai gói khác nhau; trong thực hành nên chọn những root **khác nhau**.
- Loại `.cs` khỏi report để tập trung vào nội dung; điều này không có nghĩa script không quan trọng với asset graph.
- Những dependency xuất hiện trong nhiều root vẫn có thể nằm **chung một bundle** nên **không** bị đóng trùng.
- Đoạn code chỉ đọc và log; không chỉnh importer, group, bundle hoặc tệp nguồn.

Khi mở rộng thành công cụ team, có thể lọc theo loại asset (Texture2D, Material, AnimationClip), gắn GUID, ước lượng dung lượng và xuất report có cấu trúc. Nhưng trước khi viết logic tự sửa nhóm, phải kiểm tra **bundle layout thực tế** và quy tắc ownership.

## 8. Các trường hợp gây trùng thường gặp trong dự án

### 8.1. Prefab nhiều nhóm cùng dùng material

Một material chung không được đưa vào bundle chia sẻ, nên trở thành **implicit dependency** trong nhiều bundle enemy. Cách xử lý thường là đặt dependency vào shared bundle nếu hai nhóm hay được dùng cùng nhau và lifetime chấp nhận được.

### 8.2. Scene built-in dùng asset cũng được Addressables tải

Ví dụ `Level01.unity` là scene có trong player build, còn prefab tải từ remote Addressables lại dùng cùng texture. Tùy cách đóng gói, asset có thể có mặt trong player và trong remote bundle. Cần rà cả **scene references** và **Addressables layout**, không dựa duy nhất vào một rule của Analyze.

### 8.3. Resources và Addressables cùng giữ nội dung

Một asset dưới `Resources` có thể được đưa vào player theo cơ chế Resources, trong khi một đường tải Addressables cũng khiến nội dung tương ứng được đóng gói riêng. Cần quyết định **một chủ sở hữu phân phối** thay vì giữ hai cách tải cho cùng dữ liệu mà không có lý do.

### 8.4. Hai texture khác GUID nhưng trông giống nhau

Nhóm art có `T_Stone_A.png` và `T_Stone_A_Copy.png` với nội dung trùng hoặc gần như trùng. Hệ build không biết đó là “một nguồn logic” nếu chúng là hai asset riêng. Việc hợp nhất cần xác minh:

- Có thực sự cùng nội dung gốc và quyền sử dụng?
- Có khác import settings, alpha, mipmaps hoặc normal convention không?
- Material/Prefab nào đang dùng từng GUID?
- Có cần hai phiên bản độ phân giải/nền tảng có chủ đích không?

**Không tự xóa một file chỉ vì có cùng checksum hoặc nhìn giống nhau.** Hai texture được xử lý khác có thể tạo hiệu ứng khác dù pixel nguồn giống.

### 8.5. Shader, animation, audio và atlas

Trùng đóng gói không chỉ xảy ra với texture: material, animation clip, AudioClip, avatar, shader hoặc sprite atlas cũng có thể tham gia các dependency chains. Nội dung shader và shader variants có cơ chế build phức tạp hơn “một file = một bản copy”; báo cáo theo **asset/bundle thực tế** và kiểm tra render pipeline.

Atlas cần chú ý thêm: hai spritesheets khác nhau chứa cùng hình có thể làm dữ liệu pixel trùng ngay cả khi GUID khác; cần quyết định chiến lược atlas, lifetime và kích thước texture phù hợp. **Không giả định việc gom mọi sprite vào một atlas lớn luôn tiết kiệm**: atlas quá lớn có thể khiến một UI nhỏ kéo cả texture vào bộ nhớ.

## 9. Không phải mọi phụ thuộc chung đều nên tách thành bundle riêng

Bundle dùng chung có lợi ích nhưng cũng có **chi phí điều phối**.

| Tiêu chí | Tách `SharedBundle` | Giữ dependency cùng bundle tiêu thụ |
| --- | --- | --- |
| Trùng dung lượng giữa nhiều gói | Có thể giảm | Có thể chấp nhận trùng |
| Số bundle/request cần tải | Có thể tăng | Có thể ít hơn |
| Tính độc lập khi tải một màn chơi | Phải có shared dependency sẵn sàng | Gói có thể tự chứa hơn |
| Cập nhật asset dùng chung | Thay shared bundle có thể ảnh hưởng nhiều nhóm | Các gói riêng có thể cập nhật độc lập |
| Lifetime trong bộ nhớ | Shared asset có thể bị giữ bởi nhiều handle | Có thể giải phóng theo cả gói riêng |
| Độ phức tạp catalog/dependency | Cao hơn | Đơn giản hơn |
| Phù hợp khi | Asset lớn, nhiều nhóm cùng dùng, vòng đời tương đồng | Asset nhỏ hoặc nhóm dùng rất ít/tách biệt |

**Tình huống ví dụ:** một icon vài kilobyte được dùng trong hai bundle nhưng hai bundle không bao giờ được tải cùng lúc. Tách thành shared bundle riêng có thể không đáng thêm request và quản lý lifetime. Ngược lại, một texture lớn xuất hiện trong hàng chục bundle enemy thường xứng đáng được phân tích nghiêm túc.

Một **nguyên tắc ưu tiên**:

1. Sửa trùng asset **lớn**, xuất hiện ở **nhiều gói** và được tải **thường xuyên**.
2. Ưu tiên trường hợp vừa tăng **download size** vừa gây vấn đề **peak memory** thực đo.
3. Tránh tạo shared bundle quá lớn chỉ vì tất cả asset cùng có chữ “Shared” trong tên.
4. Sau mỗi thay đổi, đo **số bundle requests, kích thước nội dung, thời gian tải, GC và memory** thay vì chỉ so sánh số báo cáo duplicate.

## 10. Đóng gói và vòng đời tải/unload phải được kiểm thử cùng nhau

Khi dùng Addressables, bạn thường tải bằng `Addressables.LoadAssetAsync<T>` hoặc `InstantiateAsync` và giải phóng thông qua các API tương ứng như `Addressables.Release` hoặc `ReleaseInstance`. Hệ Addressables theo dõi dependency và reference counting theo cơ chế của nó.

Ví dụ **minh họa đúng nguyên tắc giải phóng handle**, không gắn với cấu hình bundle cụ thể:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class LoadedPreview : MonoBehaviour
{
    [SerializeField] private AssetReferenceGameObject prefabRef;

    private AsyncOperationHandle<GameObject> loadHandle;
    private bool hasHandle;
    private GameObject instance;

    private IEnumerator Start()
    {
        if (prefabRef == null || !prefabRef.RuntimeKeyIsValid())
        {
            Debug.LogError("Invalid prefab address.", this);
            yield break;
        }

        loadHandle =
            Addressables.LoadAssetAsync<GameObject>(prefabRef);
        hasHandle = true;

        yield return loadHandle;

        if (loadHandle.Status != AsyncOperationStatus.Succeeded)
        {
            Debug.LogError("Addressable load failed.", this);
            yield break;
        }

        instance = Instantiate(loadHandle.Result);
    }

    private void OnDestroy()
    {
        if (instance != null)
            Destroy(instance);

        if (hasHandle)
        {
            Addressables.Release(loadHandle);
            hasHandle = false;
        }
    }
}
```

**Quan trọng về ví dụ:**

- Script trên dùng **LoadAssetAsync → Instantiate thông thường**, nên giữ **load handle** trong suốt thời gian instance còn dùng tài nguyên. Khi dọn, hủy instance trước và release handle.
- Nếu chọn **`Addressables.InstantiateAsync`**, hãy dùng phương thức và **handle/release instance tương ứng**, tránh trộn hai quy trình rồi giải phóng nhầm.
- Một lần **Release** không nhất thiết lập tức làm bộ nhớ hệ điều hành hoặc GPU giảm ngay trong Profiler. Other references, cache, thời điểm cleanup và bundle lifecycle đều có ảnh hưởng.
- Ví dụ dựa trên Addressables package; cần cài package và cấu hình key/asset trước khi dùng. API hoặc typing có thể khác theo phiên bản, nên đối chiếu phiên bản dự án.
- Nếu GameObject bị disable/re-enabled, coroutine khởi tạo có thể tạo thêm handle/instance theo lifecycle; bản demo này **không** thiết kế như một pool/reuse controller. Với hệ thực, thêm state machine tải/hủy và chống yêu cầu song song.
- Không gọi `Addressables.Release` khi asset/instance khác vẫn phụ thuộc trực tiếp vào dữ liệu mà bạn đang quản lý theo một cách chưa có hợp đồng rõ; tổ chức ownership theo từng thao tác tải.

Một **shared bundle** chỉ thực sự đạt lợi ích runtime khi **cách tải và giải phóng tham chiếu** phù hợp. Nếu scene A và scene B thay phiên tải nội dung nhưng hệ manager giữ handle cũ mãi mãi, peak memory có thể tăng dù Build Layout đã hết duplication.

## 11. Quy trình điều tra một trường hợp trùng ở dự án thực

Ví dụ giả định bạn phát hiện game tải hai nhóm enemy khiến cache tăng nhanh và file nội dung remote lớn hơn dự tính.

**Bước A — ghi hiện tượng:** xác định platform/build profile, ID bundle, bước gameplay gây tải và số liệu trước khi sửa.

**Bước B — dựng graph:** dùng script Editor hoặc AssetDatabase để xem Guard/Drone cùng tham chiếu material/texture nào. Lấy path và GUID thật, không chỉ tên.

**Bước C — đối chiếu package:** chạy Addressables Analyze và Build Layout trên **đúng build** đang đo. Chứng minh cùng asset được đóng trong hai bundle chứ không phải chỉ có hai đường tham chiếu.

**Bước D — chọn chính sách:** cân nhắc tạo group dùng chung, gom hai prefab cùng bundle, hoặc giữ nguyên khi chi phí tải riêng thấp hơn và chúng ít được dùng chung.

**Bước E — đo lại:** build cùng cấu hình, kiểm tra asset chỉ được đóng tại vị trí dự kiến, đánh giá bundle size và thời gian tải, quan sát GC/CPU/Memory Profiler.

**Bước F — kiểm tra nội dung cập nhật:** nếu game dùng remote catalog/content update, xác nhận thay đổi group/bundle không khiến người chơi phải tải lại khối nội dung lớn hơn lợi ích tiết kiệm. Giữ snapshot build cũ và phân tích update theo quy trình phát hành của dự án.

### Những câu hỏi điều tra nên viết thành báo cáo

| Câu hỏi | Ví dụ câu trả lời có bằng chứng |
| --- | --- |
| Asset nào? | `Assets/Art/Shared/T_CommonArmor.png`, GUID xác định |
| Ai sử dụng? | `Guard.prefab` và `Drone.prefab` qua `M_CommonArmor.mat` |
| Ở những gói nào? | `Bundle_Guard` và `Bundle_Drone` theo Build Layout |
| Trùng loại gì? | **Cùng asset đóng trong hai bundle**, không phải hai file nguồn |
| Dung lượng ước tính? | 3,0 MiB dữ liệu đóng gói lặp theo mô hình |
| Đề xuất? | Một bundle chung với vòng đời được quản lý |
| Rủi ro? | Thêm một bundle/request, update coupling, shared lifetime |
| Kết quả sau thay đổi? | Build Layout không còn duplicate; đo size/load/memory cụ thể |

Đừng phát hành một báo cáo chỉ có dòng “đã tối ưu 20%” nếu phần trăm đó mới là **phép tính giả định**, chưa được đo trên build thật.

## 12. Các lỗi phân tích phổ biến

| Triệu chứng / kết luận sai | Nguyên nhân | Cách sửa cách nhìn |
| --- | --- | --- |
| “Hai prefab dùng cùng texture nên texture bị trùng” | Nhầm tham chiếu chung với đóng gói trùng | Kiểm tra bundle layout |
| “AssetDatabase không báo, vậy không có duplication” | Dependency có thể đến từ runtime keys, build packaging hoặc hai file khác GUID | Kết hợp runtime/build evidence |
| “Analyze không báo, vậy player không có asset trùng” | Analyze có phạm vi kiểm tra nhất định | Rà built-in scenes/Resources và nội dung bundles |
| “Chuyển vào group Shared là xong” | Cấu hình packing/bindings chưa chắc tạo một shared bundle | Rebuild, xác minh explicit/implicit assets |
| “Giảm bundle 5 MiB thì GPU tiết kiệm 5 MiB” | Storage khác decoded GPU data/lifetime | Dùng Memory Profiler |
| “Release handle thì bộ nhớ phải giảm ngay” | Reference khác/cache/cleanup trì hoãn | Xem owner/handles và đo qua nhiều frame |
| “Mọi asset chung phải gom vào một bundle” | Bundle quá lớn gây tải dư và update coupling | Nhóm theo lifecycle và tần suất sử dụng |
| “Hai file cùng ảnh có thể xóa một ngay” | GUID, import settings hoặc vai trò shader khác | So sánh đầy đủ rồi cập nhật references an toàn |
| “Chạy Editor là đủ kết luận” | Nền tảng có format/asset layout khác | Build cho target platform |
| “Sửa được một texture là xong” | Material/shader/clip khác vẫn bị lặp | Phân tích đồ thị phụ thuộc toàn nhóm |
| “Giảm size build tức giảm thời gian tải” | Thêm request, giải nén, upload và mạng có latency | Profile tải nội dung end-to-end |
| “Bundle dependency chỉ ảnh hưởng lúc load” | Ownership và release có thể giữ tài nguyên ở runtime | Kiểm tra cả unload, chuyển scene và pool |

## 13. Ma trận kiểm thử sau khi tối ưu

Thiết lập hai prefab và hai nhóm Addressables như ở mục 4. Những con số dung lượng phải được ghi từ **build của dự án**; bảng dưới là tiêu chí pass/fail, không phải báo cáo đo đã có.

| Mã | Kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| AD-01 | Chọn Guard và Drone, dùng dependency inspector | Thấy `M_CommonArmor` và `T_CommonArmor` là shared sources |
| AD-02 | Build khi dependency chưa được tách | Phân tích được implicit duplicates nếu chúng thực sự xảy ra |
| AD-03 | Đưa dependency vào shared bundle và rebuild | Layout cho thấy một bản đóng gói theo thiết kế |
| AD-04 | Load riêng Guard | Guard render đúng và load đủ dependency |
| AD-05 | Load riêng Drone | Drone render đúng và load đủ dependency |
| AD-06 | Load cả hai prefab cùng lúc | Không mất material/texture, không phát lỗi handle |
| AD-07 | Release Guard trong khi Drone còn sống | Texture/material Drone vẫn hợp lệ |
| AD-08 | Release cả Guard và Drone | Không còn owner bị bỏ quên; kiểm tra runtime memory sau cleanup |
| AD-09 | Chuyển từ scene built-in sang Addressables scene | Không bị thiếu nội dung hoặc tải trùng ngoài dự kiến |
| AD-10 | Dùng prefab trong player build trên target platform | Asset đúng format và đủ references |
| AD-11 | Thay đổi shared texture và content update | Biết bundle nào phải cập nhật và lượng dữ liệu tải thêm |
| AD-12 | Tạo thêm một copy texture khác GUID | Phân biệt duplicate file nguồn với duplicate bundle dependency |
| AD-13 | So CPU/memory/loading trước và sau | Có số đo; không suy chỉ từ dung lượng report |
| AD-14 | Asset bị bỏ khỏi scene nhưng còn trong Resources | Hiểu vì sao vẫn có nội dung trong player |
| AD-15 | Tải 30 instances của một prefab | Instance count khác shared texture/bundle count |

**Lưu ý khi test loading/unloading:** cần dùng đúng lifetime policy. Với script `LoadedPreview`, chỉ release handle khi không còn instance phụ thuộc; nếu muốn test Guard/Drone riêng, dùng hai loader/handles tách biệt và quan sát khi một loader bị hủy.

## 14. Bài tập thực hành và tự đối chiếu

**Bối cảnh:** dự án **GAME_UNITY** có hai prefab `Guard` và `Drone`. Mỗi prefab là một Addressable root khác nhau và nằm trong bundle riêng. Cả hai tham chiếu `M_CommonArmor.mat` → `T_CommonArmor.png`. Giả định phép đo dữ liệu đóng gói như sau:

- Dữ liệu riêng của Guard: **5,0 MiB**.
- Dữ liệu riêng của Drone: **4,0 MiB**.
- Tập material + texture chung: **3,0 MiB** mỗi lần bị đóng.
- Bỏ qua overhead bundle, sự khác biệt nén và cache trong **phép tính tay**.
- Hai prefab đôi lúc được tải đồng thời trong một trận arena.

### Phần thực hành

1. Vẽ đồ thị dependency cho Guard và Drone đến material và texture chung.
2. Dự đoán tình huống mà material/texture chung trở thành **implicit dependency trong hai bundles**.
3. Tính tổng dữ liệu đóng gói theo phương án mỗi bundle tự chứa bản chung; tính lại khi dùng một bundle chung.
4. Tạo một `Shared_Armor` Addressables group phù hợp, tổ chức material/texture chung và rebuild. Kiểm tra cấu hình packing thực sự tạo shared bundle.
5. Chạy **Addressables Analyze** rồi xem **Build Layout** để xác minh cùng GUID có còn xuất hiện trong nhiều bundle hay không.
6. Chạy script `SharedDependencyInspector` trên hai prefab asset; mô tả vì sao kết quả đó chưa đủ để chứng minh duplication.
7. Test load Guard, load Drone, load cả hai và release từng loader; quan sát material/texture không bị mất.
8. Đo trước/sau trên target platform: tổng bundle size, lượng download, thời gian load, RAM/VRAM và peak memory khi chuyển scene.
9. Giải thích khi nào bạn **không** chọn shared bundle dù có một dependency chung.

### Đáp án tự đối chiếu

**1. Graph phụ thuộc có dạng gì?**

Cả hai prefab đi tới **cùng** `M_CommonArmor.mat`, rồi tới `T_CommonArmor.png`. Đồ thị này chỉ chứng minh **dùng chung asset nguồn**.

**2. Dung lượng theo phương án lặp là bao nhiêu?**

\[
5,0+4,0+3,0+3,0=15,0\ \text{MiB}
\]

**3. Nếu tách bundle dùng chung, dung lượng lý thuyết là bao nhiêu?**

\[
5,0+4,0+3,0=12,0\ \text{MiB}
\]

Chênh lệch **3,0 MiB**, tương đương **20%** tổng 15,0 MiB ban đầu trong mô hình giả định.

**4. Có thể nói GPU memory giảm đúng 3,0 MiB không?**

Không. Dữ liệu bundle có thể được nén/giải mã khác; số asset instances, texture GPU, CPU copies, cache và thời gian release đều ảnh hưởng. Phải đo bằng Memory Profiler/thiết bị đích.

**5. Vì sao kết quả `AssetDatabase.GetDependencies` không đủ?**

Vì công cụ trả về **quan hệ tham chiếu source assets** chứ không cho biết các asset đã được đóng vào bao nhiêu bundles sau build. Cần Build Layout thực tế để kết luận đóng gói trùng.

**6. Nếu Shared Bundle chỉ dùng bởi một prefab, có còn lợi không?**

Có thể không. Nếu asset nhỏ hoặc hai nhóm hiếm khi được dùng cùng nhau, chi phí thêm request, quản lý bundle và update dependency có thể vượt lợi ích dung lượng. Cần đo **lifetime và tải nội dung**.

**7. Khi Drone vẫn dùng texture mà Guard được release, texture có nên bị gỡ ngay không?**

Không. Drone còn là chủ thể đang sử dụng tài nguyên. Chỉ giải phóng sau khi các owner/handle liên quan đã được release phù hợp theo cơ chế hệ tải.

## 15. Ghi nhớ

Quy trình điều tra tài nguyên bị đóng gói trùng có thể tóm tắt thành:

```text
Xác định asset nguồn (path / GUID)
                ↓
Tìm dependency trực tiếp và bắc cầu
                ↓
Xác định gói/bundle nào chứa dependency
                ↓
Analyze + Build Layout cho đúng platform
                ↓
Phân loại: tham chiếu chung / trùng bundle / file nguồn trùng
                ↓
Quyết định: shared bundle, gom nhóm hay chấp nhận trùng
                ↓
Build lại + test tải/unload + đo size, CPU và memory
```

Hãy nhớ bốn nguyên tắc:

- **Dependency graph** trả lời “ai cần asset này?”, không tự trả lời “asset đã bị đóng vào mấy gói?”.
- **Build Layout** là bằng chứng cốt lõi để kiểm tra cấu trúc Addressables bundles sau build.
- **Bundle size, download size và runtime memory là ba đại lượng khác nhau**; cần đo riêng.
- **Tối ưu phải bảo toàn chức năng và lifetime:** sau khi giảm duplicate, Guard và Drone vẫn phải tải đúng, render đúng và giải phóng tài nguyên đúng.

Với cách phân tích này, bạn có thể phát hiện nguyên nhân tài nguyên bị đóng gói trùng, cân đối shared dependencies với chi phí loading và xây dựng pipeline quản lý asset đáng tin cậy cho **GAME_UNITY**, thay vì chỉ xóa file hoặc đổi group theo cảm tính.
