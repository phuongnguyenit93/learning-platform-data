# Theo dõi tham chiếu asset, GUID và vai trò của tệp metadata

Trong Unity, một Scene có thể tham chiếu đến Prefab, Prefab tham chiếu Material, Material tham chiếu Texture và một GameObject tham chiếu script C#. Các liên kết này cần tồn tại ngay cả khi bạn đổi tên hoặc di chuyển Asset trong Project. Khi một tệp `.meta` bị mất, hai Asset dùng chung GUID, hoặc đối tượng con bên trong Prefab bị tạo lại, Inspector có thể hiện **Missing**, mất Component hoặc dùng sai tài nguyên mà bạn không nhận ra ngay.

Bài học thuộc chương **Dữ liệu và serialization** của **GAME_UNITY**, phục vụ việc phát triển và phát hành trò chơi bằng Unity: quản lý Scene, GameObject và Prefab, lập trình C#/MonoBehaviour, kết nối vật lý, hình ảnh và âm thanh, quản lý tài nguyên và kiểm thử trên thiết bị đích. Trọng tâm là **theo dõi tham chiếu Asset**, phân biệt **GUID**, **fileID** và **đường dẫn**, hiểu vai trò của **metadata (`.meta`)**, đồng thời xây dựng quy trình kiểm tra và khắc phục an toàn.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

- Giải thích cách Unity theo dõi tài sản với tệp `.meta` và GUID ổn định, phân biệt Asset nguồn với dữ liệu import trong `Library`.
- Phân biệt **Asset path**, **GUID**, **local file ID**, **Instance ID** và các kiểu tham chiếu được serialize.
- Đọc một đoạn Unity YAML đơn giản có trường tham chiếu `fileID`/`guid`, đồng thời hiểu giới hạn của việc sửa YAML thủ công.
- Biết vì sao đổi tên hoặc di chuyển Asset khác với xóa rồi tạo lại, và vì sao phải quản lý tệp `.meta` bằng Git.
- Theo dõi Asset cùng các dependency bằng Unity Editor và API `AssetDatabase`.
- Chẩn đoán trường `None`, `Missing`, `Missing (Mono Script)` hoặc lỗi tham chiếu runtime theo đúng nguyên nhân.
- Thực hành tạo, di chuyển, nhân bản và kiểm tra một Prefab dùng Material/Texture bằng quy trình có thể lặp lại.
- Thiết lập checklist để ngăn đứt tham chiếu khi làm việc nhóm, refactor Prefab hoặc chuẩn bị build trò chơi.

## 2. Bức tranh tổng thể: Asset, metadata và serialization

Một dự án Unity thường có các lớp dữ liệu liên quan:

| Thành phần | Chứa gì? | Vai trò trong tham chiếu |
| --- | --- | --- |
| **Asset nguồn** | `.prefab`, `.unity`, `.mat`, `.png`, `.wav`, `.fbx`, `.cs`, `.asset`… | Nội dung Scene, Prefab, script, hình ảnh, âm thanh và dữ liệu trò chơi. |
| **Tệp `.meta`** | GUID cùng thông tin importer hoặc thiết lập metadata liên quan đến Asset/thư mục. | Giữ danh tính Asset qua những thay đổi đường dẫn; hỗ trợ import nhất quán. |
| **Serialized reference** | Thông tin trỏ tới Asset hay đối tượng được lưu bên trong Scene/Prefab/Asset khác. | Giữ quan hệ giữa GameObject, Component, Material, script và nhiều tài sản khác. |
| **`Library`** | Cache, artifact và dữ liệu trung gian được Unity sinh trong quá trình import. | Phục vụ Editor; thông thường được tái tạo và không commit vào Git. |
| **`ProjectSettings` / `Packages`** | Cấu hình Editor, build, package và dependency. | Ảnh hưởng cách Asset được xử lý, nhập và build trên máy đồng đội. |

Ví dụ:

```mermaid
flowchart LR
    P["Player.prefab<br/>Prefab Asset"]
    S["PlayerController.cs<br/>Script Asset"]
    M["PlayerBody.mat<br/>Material Asset"]
    T["PlayerColor.png<br/>Texture Asset"]
    PM["Player.prefab.meta<br/>GUID của Prefab"]
    SM["PlayerController.cs.meta<br/>GUID của script"]
    MM["PlayerBody.mat.meta<br/>GUID của Material"]
    TM["PlayerColor.png.meta<br/>GUID của Texture"]
    P -->|"Component tham chiếu script"| S
    P -->|"Renderer dùng Material"| M
    M -->|"Material dùng Texture"| T
    PM -.->|"định danh"| P
    SM -.->|"định danh"| S
    MM -.->|"định danh"| M
    TM -.->|"định danh"| T
```

Trong sơ đồ, các cạnh **Asset → Asset** biểu thị phụ thuộc. Mỗi tệp `.meta` cung cấp danh tính và metadata cho Asset tương ứng. **Tệp metadata không thay thế nội dung Asset**: có `.meta` mà mất `.png` thì Unity không có ảnh nguồn để import.

## 3. Vai trò thực tế của `.meta`

Khi Unity nhận một Asset mới trong thư mục `Assets`, Editor tạo hoặc cập nhật thông tin metadata cho Asset đó. Thông thường, bên cạnh mỗi Asset có một tệp cùng tên thêm đuôi `.meta`:

```text
Assets/
├── Materials/
│   ├── Floor.mat
│   └── Floor.mat.meta
├── Textures/
│   ├── Floor.png
│   └── Floor.png.meta
└── Prefabs/
    ├── FloorTile.prefab
    └── FloorTile.prefab.meta
```

Các **thư mục** trong `Assets` cũng có thể có tệp metadata của riêng chúng, chẳng hạn `Materials.meta`, `Textures.meta` và `Prefabs.meta`. Khi dùng Git, cần lưu cả metadata phù hợp của **Asset lẫn thư mục** để các danh tính được bảo toàn.

### 3.1. GUID: định danh ổn định của Asset

Một tệp `.meta` thường chứa khóa `guid` có dạng chuỗi 32 ký tự hệ thập lục phân. Ví dụ minh họa:

```yaml
fileFormatVersion: 2
guid: 0123456789abcdef0123456789abcdef
TextureImporter:
  # Các thuộc tính importer phụ thuộc loại Asset và phiên bản Unity.
  # Không dùng ví dụ này để thay thế metadata thật.
```

**GUID gắn với danh tính Asset trong database của Unity**, không có nghĩa là đường dẫn hay tên tệp. Khi bạn di chuyển `Floor.png` từ `Assets/Textures` sang `Assets/Art/Textures` bằng Unity Project window, GUID thường giữ nguyên. Các Asset đang tham chiếu đến Texture đó vì thế vẫn có thể giải quyết liên kết dù đường dẫn đã thay đổi.

Điều quan trọng:

1. **Tệp `Floor.png.meta` cần đi cùng Asset `Floor.png`.** Nếu mất `.meta`, Unity có thể tạo một metadata mới với GUID khác, làm các tham chiếu cũ không tìm được đích.
2. **Không sao chép nguyên tệp `.meta` để gán cho một Asset mới khác.** Hai Asset có cùng GUID sẽ gây xung đột danh tính; Unity có thể phát hiện và tái tạo metadata cho một phía, kéo theo nguy cơ đứt tham chiếu.
3. **Đừng dùng GUID như một tên đọc được bởi con người.** Đặt tên, folder và hợp đồng mã vẫn phải rõ ràng; GUID phục vụ nhận dạng kỹ thuật.
4. **Không đổi GUID bằng tay để “sửa” Missing.** Muốn phục hồi đúng, trước tiên cần biết GUID mà Scene/Prefab đang lưu và metadata gốc của Asset đích.

### 3.2. Metadata còn chứa gì?

Nội dung cụ thể phụ thuộc loại Asset và phiên bản Unity:

- **Texture**: thiết lập import, loại Texture/Sprite, kích thước, filtering, nén và có thể có override theo nền tảng.
- **Model**: cách nhập Mesh, rig/animation, tỉ lệ, vật liệu và các tùy chọn importer.
- **Audio**: cấu hình nhập âm thanh, nén, load type hoặc thiết lập theo nền tảng.
- **Script**: danh tính của Asset script và metadata cần thiết cho hệ import.
- **Thư mục**: định danh/thông tin cơ bản để Unity theo dõi folder.

Một Texture có thể nhìn khác trên Android và PC vì **thiết lập importer/platform override**, dù cùng tệp `.png` nguồn. Vì vậy, khi cộng tác và build trên thiết bị đích, metadata không chỉ phục vụ GUID mà còn giúp **giữ cấu hình import nhất quán**.

### 3.3. `.meta` khác với `.asset` và `Library` thế nào?

`.asset` là phần mở rộng của **một loại Asset dữ liệu** do Unity serialize, ví dụ ScriptableObject. `.meta` là **metadata gắn với Asset** đó. `Library` chứa cache và các artifact import tại máy làm việc.

Ví dụ:

```text
Assets/GameData/WeaponCatalog.asset      # Dữ liệu ScriptableObject
Assets/GameData/WeaponCatalog.asset.meta # GUID/import metadata
Library/...                             # Cache/artifact Unity tự quản lý
```

Thông thường nhóm commit **`Assets` + tệp `.meta` + `ProjectSettings` + dữ liệu package cần thiết**, còn `Library` nằm trong `.gitignore`. Không dùng việc xóa toàn bộ `Library` như biện pháp đầu tiên để chữa một tham chiếu bị mất: nếu GUID nguồn đã thay đổi, reimport lại vẫn không tự phục hồi liên kết cũ.

## 4. GUID, fileID, đường dẫn và Instance ID

Những khái niệm này dùng để nhận diện đối tượng ở các phạm vi khác nhau.

| Loại định danh | Phạm vi/đặc điểm | Ví dụ |
| --- | --- | --- |
| **Asset path** | Đường dẫn có thể đọc và thay đổi khi đổi tên/di chuyển Asset. | `Assets/Materials/Floor.mat` |
| **GUID** | Danh tính Asset trong cơ sở dữ liệu tài sản Unity, thường lưu trong `.meta`. | Chuỗi hex 32 ký tự. |
| **Local file ID / fileID** | Danh tính đối tượng được serialize bên trong tệp Asset/Scene cụ thể. | Một Component trong Prefab, một sub-asset Sprite trong Texture. |
| **Instance ID** | Định danh nội bộ của `UnityEngine.Object` trong một phiên Editor/runtime; không dùng như ID lưu trữ bền vững giữa các lần chạy. | Giá trị từ `obj.GetInstanceID()`. |
| **Tên GameObject/Asset** | Nhãn dành cho người dùng, có thể trùng hoặc đổi tên. | `Muzzle`, `Player`, `Floor`. |

### 4.1. Vì sao cần cả GUID và fileID?

Một Asset có thể chứa **nhiều đối tượng được Unity serialize**. Ví dụ:

- Prefab có GameObject root, Transform, nhiều Component và GameObject con.
- Một Texture import ở chế độ Sprite Multiple có thể chứa nhiều Sprite sub-asset.
- Một model FBX được import có thể tạo Mesh, AnimationClip và các đối tượng import liên quan.

GUID tìm **tệp Asset**; local file ID giúp xác định **đối tượng cụ thể trong tệp đó**. Tên `Muzzle` có thể trùng trong cùng một Prefab, nên nó không thay thế được fileID.

### 4.2. Đọc tham chiếu dạng Unity YAML

Khi một Prefab/Scene được Unity serialize ở dạng văn bản, bạn có thể thấy nội dung tương tự:

```yaml
# Ví dụ minh họa; không phải dữ liệu thật của một dự án.
m_Script: {fileID: 11500000, guid: 11111111111111111111111111111111, type: 3}
materialRef: {fileID: 2100000, guid: 22222222222222222222222222222222, type: 2}
muzzleRef: {fileID: 123456789}
```

- `m_Script` có thể xác định script Asset mà một Component MonoBehaviour dựa vào.
- `materialRef` là ví dụ tham chiếu tới một Asset nằm ngoài tệp đang serialize.
- `muzzleRef` minh họa tham chiếu nội bộ bằng fileID khi đối tượng đích nằm trong cùng phạm vi serialize phù hợp.
- Trường `type` và các con số fileID ở đây **chỉ mang tính minh họa**; ý nghĩa chi tiết phụ thuộc loại tham chiếu, Asset và phiên bản Unity.

**Đừng suy ra “cùng GUID là cùng GameObject”**. Cùng GUID nhưng khác fileID có thể trỏ đến các đối tượng con/sub-asset khác nhau.

### 4.3. Xóa rồi tạo lại một child không tương đương đổi tên

Giả sử `Enemy.prefab` có:

```text
Enemy
├── Visual
├── Collider
└── FirePoint    <- Transform được script Shooter tham chiếu
```

Nếu bạn đổi tên Transform `FirePoint` thành `Muzzle` ngay trên **đối tượng hiện có**, tham chiếu serialize tới Transform đó thường được giữ. Nếu bạn **xóa FirePoint**, sau đó **tạo Empty mới** cùng tên và cùng vị trí, đó có thể là một đối tượng serialize với fileID khác; field của `Shooter` cần được kiểm tra và gán lại.

Đổi tên/di chuyển **Asset** trong Project window cũng khác với xóa Asset rồi import một bản khác: Asset mới có thể được cấp GUID mới nếu không giữ metadata gốc.

## 5. Theo dõi dependency của Asset

**Dependency** là quan hệ một Asset cần hoặc tham chiếu một Asset khác để hoạt động/hiển thị như dự kiến. Ví dụ:

```mermaid
flowchart TD
    SC["Level01.unity"]
    PF["Enemy.prefab"]
    MS["EnemyAI.cs"]
    MT["EnemyBody.mat"]
    TX["EnemyAlbedo.png"]
    AU["EnemyHit.wav"]
    SC --> PF
    PF --> MS
    PF --> MT
    PF --> AU
    MT --> TX
```

Từ `Level01.unity` có thể có chuỗi phụ thuộc tới Prefab, script, Material, Texture và AudioClip. Khi thiếu Asset ở giữa chuỗi, Scene có thể vẫn mở nhưng xuất hiện **Missing**, màu vật thể sai, Component lỗi hoặc âm thanh không phát.

### 5.1. Phụ thuộc trực tiếp và gián tiếp

- **Trực tiếp:** `Enemy.prefab` lưu tham chiếu `EnemyBody.mat`.
- **Gián tiếp:** `Enemy.prefab` phụ thuộc `EnemyAlbedo.png` qua `EnemyBody.mat`.
- **Tham chiếu runtime:** script tự tra cứu và tải Asset bằng một địa chỉ, key hoặc đường dẫn khi game chạy. Loại phụ thuộc này **không nhất thiết có mặt** trong đồ thị tham chiếu serialize.

Do đó, công cụ tìm dependency không chứng minh dự án không có mọi lỗi tài nguyên. Một Texture chỉ được gọi bằng chuỗi tên trong runtime có thể không hiện trong danh sách dependency của Prefab bạn đang kiểm tra.

### 5.2. Xác định chiều quan hệ

Nếu `Enemy.prefab` sử dụng `EnemyBody.mat` thì **Enemy phụ thuộc Material**. Ngược lại, tìm **mọi Scene hoặc Prefab đang sử dụng EnemyBody.mat** là câu hỏi “**Ai phụ thuộc vào Asset này?**”, cần tìm *reverse dependencies*. Unity có API để truy xuất dependency theo một chiều; để tìm chiều ngược, bạn cần duyệt tập Asset muốn khảo sát và xây chỉ mục ngược hoặc dùng công cụ kiểm tra Asset chuyên dụng.

Ví dụ khi một nghệ sĩ muốn xóa `EnemyBody.mat`:

1. Xác định những Prefab/Scene sử dụng Material đó.
2. Thống nhất Asset thay thế.
3. Cập nhật tham chiếu hoặc thay cấu hình Renderers trước khi xóa Material gốc.
4. Mở lại các Scene/Prefab đại diện và kiểm tra kết quả thực tế.

Không nên xóa Asset rồi chờ Unity tự biết Asset nào sẽ được dùng thay thế.

## 6. Kiểm tra GUID và dependency bằng Unity Editor

Unity cung cấp `UnityEditor.AssetDatabase` cho các công cụ chạy **trong Editor**. API này giúp quy đổi **path ↔ GUID**, liệt kê dependency và lấy local file ID của đối tượng Asset.

| API | Vai trò |
| --- | --- |
| `AssetDatabase.AssetPathToGUID(path)` | Lấy GUID của Asset theo đường dẫn trong Project. |
| `AssetDatabase.GUIDToAssetPath(guid)` | Tìm đường dẫn Asset tương ứng với GUID đã biết. |
| `AssetDatabase.GetAssetPath(object)` | Tìm Asset path của Unity Object được chọn khi có Asset tương ứng. |
| `AssetDatabase.TryGetGUIDAndLocalFileIdentifier(object, out guid, out id)` | Thử lấy GUID và local file ID của đối tượng được quản lý như Asset. |
| `AssetDatabase.GetDependencies(path, recursive)` | Lấy danh sách Asset path là dependency của Asset được chỉ định, trực tiếp hoặc đệ quy. |

**Giới hạn quan trọng:** `AssetDatabase` thuộc `UnityEditor` và **không có trong Player build**. Không đưa mã Editor vào mã gameplay runtime rồi kỳ vọng build Android/iOS/PC vẫn biên dịch. Đặt công cụ audit vào thư mục `Editor` hoặc assembly Editor và chỉ chạy khi chỉnh sửa dự án.

### 6.1. Công cụ kiểm tra chỉ đọc: `AssetReferenceInspector.cs`

Trong một dự án thực hành, bạn có thể tạo tệp minh họa ở `Assets/Editor/AssetReferenceInspector.cs`. Đoạn mã dưới đây **chỉ truy vấn, không sửa Asset**, in GUID/fileID và dependency trực tiếp của Asset đang chọn trong Project:

```csharp
using UnityEditor;
using UnityEngine;

public static class AssetReferenceInspector
{
    [MenuItem("Tools/Asset References/Inspect Selection")]
    private static void InspectSelection()
    {
        foreach (Object selected in Selection.objects)
        {
            string path = AssetDatabase.GetAssetPath(selected);
            if (string.IsNullOrEmpty(path))
            {
                Debug.LogWarning(
                    "Đối tượng được chọn không có Asset path trong Project.");
                continue;
            }

            string assetGuid = AssetDatabase.AssetPathToGUID(path);
            string resolvedPath = AssetDatabase.GUIDToAssetPath(assetGuid);

            Debug.Log("Asset: " + path +
                      "\nGUID: " + assetGuid +
                      "\nGUID resolves to: " + resolvedPath, selected);

            if (AssetDatabase.TryGetGUIDAndLocalFileIdentifier(
                    selected, out string objectGuid, out long localId))
            {
                Debug.Log("Selected object GUID: " + objectGuid +
                          ", local file ID: " + localId, selected);
            }

            // false: tập trung vào các dependency trực tiếp.
            string[] dependencies =
                AssetDatabase.GetDependencies(path, false);

            foreach (string dependencyPath in dependencies)
            {
                if (dependencyPath == path)
                {
                    continue;
                }

                Debug.Log("Direct dependency: " + dependencyPath);
            }
        }
    }
}
```

**Cách sử dụng:**

1. Tạo thư mục `Assets/Editor` nếu chưa có rồi lưu script với tên `AssetReferenceInspector.cs`.
2. Đợi Unity biên dịch; xem Console để chắc không có lỗi.
3. Chọn một Material, Prefab, Texture hoặc Scene Asset trong **Project**, không chọn GameObject chỉ tồn tại trong Hierarchy.
4. Vào **Tools > Asset References > Inspect Selection**.
5. Đọc `Asset path`, GUID, local file ID (nếu API lấy được) và dependency trực tiếp trong **Console**.
6. Chọn Asset khác và so sánh kết quả. Với một Asset không có dependency trực tiếp phù hợp, danh sách có thể rỗng.

**Kết quả cần hiểu:** nếu một Material tham chiếu Texture, dòng dependency giúp xác định **đường dẫn hiện tại** của Texture; GUID của Material không thay đổi chỉ vì bạn đổi tên Material đúng cách. Local file ID chỉ có ý nghĩa khi gắn với đối tượng và tệp chứa nó.

### 6.2. Giới hạn của công cụ audit

Công cụ trên không phải hệ thống phát hiện mọi Missing Reference:

- `GetDependencies` chỉ phản ánh các dependency mà AssetDatabase xác định được; **tham chiếu đã đứt** có thể không còn đường dẫn Asset hợp lệ để liệt kê.
- Các tham chiếu dựa trên **chuỗi tên, Resources path, Addressables key hoặc dữ liệu đến từ mạng** có thể không được thể hiện đầy đủ.
- Khi chọn một **sub-asset**, local file ID có thể khác local file ID của Asset chính, dù GUID trùng.
- Nếu script hoặc Project đang có lỗi import/compile, kết quả cần được giải thích thận trọng.
- Để tìm **ai đang tham chiếu một GUID**, bạn cần duyệt các tài sản sử dụng hoặc xây công cụ tra cứu reverse dependencies riêng; đoạn script này chủ ý chỉ làm việc đọc đơn giản.

Không chỉnh trực tiếp văn bản YAML từ mã trên. Việc đọc và đối chiếu GUID bằng API của Unity an toàn và có ngữ nghĩa rõ ràng hơn việc cố đoán cấu trúc serialize.

## 7. Quy trình làm việc với Git và tệp `.meta`

Trong nhóm phát triển, nhiều lỗi GUID xảy ra do quản lý phiên bản và thao tác tệp:

- Một người commit Prefab nhưng quên commit `.meta`.
- Một người copy tệp từ thư mục ngoài Project nhưng ghi đè metadata cũ.
- Hai nhánh tạo Asset khác nhau có tệp `.meta` trùng GUID do sao chép thủ công.
- Một người xóa script rồi tạo script cùng tên, khiến Prefab vẫn trỏ GUID của script cũ.
- Một lần merge lấy `.prefab` từ nhánh A và `.meta` của Asset tương ứng từ nhánh B mà không đối chiếu.

### 7.1. Quy tắc nên thống nhất

1. Commit **Asset + metadata tương ứng**, kể cả metadata của thư mục được tạo mới khi cần.
2. Dùng **Unity Project window** để đổi tên, di chuyển, nhân bản và xóa Asset khi có thể. Nếu thao tác ngoài Editor, phải hiểu việc giữ `.meta` cùng Asset và kiểm tra import/references sau đó.
3. Giữ `ProjectSettings`, manifest và lockfile package liên quan theo chính sách dự án để máy đồng đội import theo cấu hình nhất quán.
4. Dùng `.gitignore` phù hợp cho Unity để tránh commit `Library/`, `Temp/`, `Obj/` và các cache/thư mục sinh ra.
5. Dùng **Force Text** trong cấu hình Asset Serialization nếu phù hợp với phiên bản Unity để giúp review Scene/Prefab; điều này **không khiến mọi merge tự động đúng**.
6. Khi Asset nhị phân lớn cần cộng tác, cân nhắc Git LFS/khóa tệp theo quy trình nhóm.
7. Review **cả thay đổi Asset lẫn `.meta`** trong cùng commit.

### 7.2. Bảng quyết định khi thao tác Asset

| Tình huống | Điều nên làm | Điều cần tránh |
| --- | --- | --- |
| Đổi tên `Player.prefab` | Rename trong Project, kiểm tra Prefab instance ở Scene. | Xóa Prefab rồi tạo mới chỉ để đổi tên. |
| Di chuyển `Floor.png` | Move trong Project, kiểm tra `.meta` đi cùng và Material vẫn nhận Texture. | Chỉ copy `.png` sang nơi khác rồi xóa `.meta` cũ. |
| Nhân bản Material | Duplicate trong Editor để có Asset mới với danh tính riêng. | Copy nguyên tệp `.meta` gây trùng GUID. |
| Khôi phục Asset bị xóa nhầm | Khôi phục Asset **và metadata gốc** từ lịch sử, kiểm chứng trong Unity. | Tạo tệp trùng tên nhưng giữ GUID mới rồi mặc định tham chiếu cũ hoạt động. |
| Xóa một Asset | Tìm dependency/instance đang dùng và cập nhật tham chiếu trước. | Xóa ngay chỉ vì Asset hiện không được chọn trong Editor. |
| Merge Scene/Prefab | Xem diff, dùng công cụ merge phù hợp rồi mở Unity kiểm tra. | Chỉ xóa marker conflict YAML và coi là hoàn thành. |
| Thấy GUID của Asset thay đổi không rõ lý do | Xác minh `.meta` với lịch sử trước khi sửa tiếp. | Sửa hàng loạt GUID bằng tìm-thay văn bản thiếu kiểm chứng. |

### 7.3. Force Text và UnityYAMLMerge có vai trò gì?

**Force Text** giúp nhiều Scene, Prefab và Asset serialize thành văn bản có thể diff/review. **UnityYAMLMerge (Smart Merge)** có thể được cấu hình với hệ thống version control trong các phiên bản Unity hỗ trợ, nhằm xử lý một số xung đột cấu trúc.

Tuy vậy:

- Một tệp merge không còn marker conflict **vẫn có thể mất liên kết** hoặc thay đổi không đúng ý.
- Tham chiếu trong YAML có thể dùng fileID nội bộ, nên những thay đổi tạo/xóa Component cần được kiểm tra đặc biệt.
- File nhị phân như Texture, Model, Audio không thể được hợp nhất theo nội dung giống YAML thông thường.
- Sau merge, **mở đúng Scene/Prefab trong Editor và kiểm thử thực tế** là bước bắt buộc với thay đổi quan trọng.

## 8. Nhận diện và xử lý tham chiếu bị mất

Thông báo **Missing** trong Inspector có nhiều nguyên nhân, không chỉ là mất tệp `.meta`.

| Hiện tượng | Nguyên nhân cần xét | Bước kiểm tra |
| --- | --- | --- |
| `None (Material)` | Field chưa được gán hoặc được cố ý để trống. | Xác định field có bắt buộc không. |
| `Missing (Material)` | Material từng được tham chiếu nhưng không còn giải quyết được. | Kiểm tra Material Asset, GUID, `.meta` và lịch sử thay đổi. |
| `Missing (Mono Script)` | Script Asset, metadata, class hoặc assembly không còn nạp đúng. | Xem Console, `.cs`/`.meta`, tên class/namespace/assembly, lỗi biên dịch. |
| Tham chiếu Transform con bị mất sau sửa Prefab | GameObject/Component cũ đã bị xóa, tạo lại hoặc bị thay thế. | Kiểm tra fileID của đối tượng nội bộ và gán lại bằng Inspector. |
| Script báo `NullReferenceException` | Mã truy cập đối tượng `null` tại runtime. | Đọc stack trace; xem trường đã gán và thời điểm khởi tạo. |
| Script báo `MissingReferenceException` | Unity Object có thể đã bị hủy nhưng mã vẫn giữ tham chiếu. | Kiểm tra vòng đời Spawn/Destroy/OnDisable và callback còn chạy. |
| Asset có nhưng hiển thị sai | Có thể đang trỏ một Asset khác hợp lệ hoặc cấu hình importer thay đổi. | So sánh Inspector, GUID, import settings và bản trước thay đổi. |

**`None` không luôn có nghĩa là lỗi:** một AudioClip tùy chọn để trống là hợp lệ. **`Missing` thường cần điều tra:** trước đó đã có giá trị hoặc Unity không giải quyết được đối tượng. Tuy nhiên cách Editor hiển thị có thể khác giữa phiên bản và loại tham chiếu; hãy dựa vào hành vi cùng dữ liệu thực tế để kết luận.

### 8.1. Tình huống 1: mất Material sau checkout

Giả sử `Enemy.prefab` có Mesh Renderer dùng `EnemyBody.mat`. Đồng đội checkout nhánh mới, Inspector hiện Missing Material.

Thứ tự xử lý:

1. Kiểm tra `Assets/Materials/EnemyBody.mat` và `EnemyBody.mat.meta` có tồn tại đúng tên/đường dẫn không.
2. Mở history của `.meta` để xem GUID đã thay đổi hay Asset được tạo lại.
3. Kiểm tra `Enemy.prefab` còn tham chiếu GUID cũ không bằng Inspector và diff read-only khi cần.
4. Nếu Asset bị xóa nhầm, khôi phục **bản Material và metadata đúng** từ lịch sử.
5. Nếu Material đã được thay bằng Asset mới theo chủ đích, cập nhật field Renderer/Prefab tới Asset mới qua Editor.
6. Mở lại Prefab, Scene chứa instance và chạy thử. Kiểm tra kết xuất/hình ảnh trên Renderer.

Nếu chỉ sửa lại đường dẫn mà GUID vẫn khác, liên kết trước đó có thể vẫn không phục hồi. Ngược lại, nếu Material có GUID đúng nhưng shader/Texture sai do importer hoặc Render Pipeline, lỗi không nhất thiết nằm ở GUID.

### 8.2. Tình huống 2: Missing Script

Unity serialize một liên kết đến script của Component MonoBehaviour. Nếu tệp `EnemyAI.cs` bị xóa, metadata đổi GUID, lớp không còn được nhận diện hoặc compilation bị lỗi, Component có thể hiện **Missing (Mono Script)**.

Hãy:

1. Xem Console để sửa compile/package/assembly error trước.
2. Kiểm tra `EnemyAI.cs`, class `EnemyAI : MonoBehaviour`, namespace và assembly definition.
3. So sánh `EnemyAI.cs.meta` với lịch sử trước khi rename/move/merge.
4. Nếu script và metadata gốc còn, khôi phục hoặc nối lại đúng cách.
5. Chỉ xóa Missing Script sau khi xác định dữ liệu cũ không cần khôi phục.

**Không bấm “Remove Missing Script” ngay** trên Prefab quan trọng: bạn có thể làm mất các giá trị serialize vốn gắn với Component đó, gây khó khăn khi muốn phục hồi.

### 8.3. Tình huống 3: GUID đúng nhưng fileID không còn hợp lệ

Một `Shooter` trên Prefab trỏ tới Transform `Muzzle` trong cùng Prefab. Sau khi xóa Muzzle và tạo lại một Empty cùng tên, liên kết bị mất.

Ở đây **GUID của Prefab có thể vẫn đúng**, nhưng local file ID của Transform đích đã thay đổi. Sửa bằng **khôi phục đối tượng cũ** nếu có thể hoặc **gán lại field tới Transform mới** và kiểm tra tất cả instance/Variant liên quan. Đổi tên đơn thuần và di chuyển Transform đang tồn tại thường an toàn hơn việc xóa/tạo lại.

### 8.4. Tình huống 4: runtime báo Missing sau khi Destroy

`MissingReferenceException` tại runtime có thể không liên quan gì tới `.meta`. Ví dụ một coroutine giữ tham chiếu GameObject đã bị hủy:

```csharp
if (targetRenderer != null)
{
    targetRenderer.enabled = true;
}
```

Kiểm tra theo cơ chế `UnityEngine.Object` là một lớp phòng vệ, nhưng cần sửa **quyền sở hữu/vòng đời**: hủy đăng ký event khi vô hiệu hóa, dừng coroutine hoặc kiểm tra tính hợp lệ của đối tượng sau bất đồng bộ.

> Nguyên tắc chẩn đoán: **đầu tiên xác định lỗi ở serialization/import, ở đối tượng con trong Prefab hay ở runtime lifecycle.** Cùng chữ “Missing” không đồng nghĩa cùng cách sửa.

## 9. Thực hành trong Editor: theo dõi một chuỗi tham chiếu

Mục tiêu: tự tạo một Material, gắn nó vào Prefab, xem GUID và dependency, di chuyển Asset đúng cách, quan sát khác biệt giữa đường dẫn và định danh, sau đó luyện phát hiện Missing một cách an toàn.

**Lưu ý:** các bước chỉ là thao tác học tập trong một **dự án Unity thử nghiệm**. Không thực hiện thao tác phá tham chiếu trên Prefab đang được đội dự án sử dụng. Tên menu có thể khác nhẹ giữa các phiên bản.

### Bước 1 — Tạo cấu trúc học tập

Trong Project, tạo:

```text
Assets/
└── GuidReferenceLab/
    ├── Materials/
    ├── Textures/
    ├── Prefabs/
    ├── Scenes/
    └── Editor/
```

1. Import một ảnh Texture hợp lệ vào `Textures` và đặt tên `PracticeColor.png`.
2. Tạo Material `PracticeMaterial.mat` trong `Materials`; gán Texture vào thuộc tính tương ứng của shader đang dùng. Tùy Render Pipeline (Built-in/URP/HDRP), tên ô Texture có thể khác.
3. Tạo Cube `PracticeCube` trong Hierarchy và kéo Material lên Mesh Renderer.
4. Kéo `PracticeCube` vào `Prefabs` để tạo `PracticeCube.prefab`.
5. Lưu Scene hiện tại trong `Scenes` dưới tên `GuidReferenceLab.unity`.

Sau khi Unity import xong, mỗi Asset trên thường có metadata tương ứng. Lưu ý tệp `.meta` có thể không hiển thị như Asset có thể chọn bình thường trong Project window; bạn có thể quan sát chúng qua công cụ quản lý phiên bản hoặc trình quản lý tệp.

### Bước 2 — Ghi nhận đường dẫn và GUID ban đầu

1. Đặt script `AssetReferenceInspector.cs` ở mục 6.1 vào thư mục `Assets/Editor` của dự án thử nghiệm.
2. Chọn `PracticeMaterial.mat` trong Project rồi chạy **Tools > Asset References > Inspect Selection**.
3. Ghi lại **Asset path** và **GUID** được Console in ra.
4. Chọn `PracticeCube.prefab`, chạy kiểm tra và quan sát Material là một dependency khi Asset được serialize tham chiếu tới nó.
5. Chọn `PracticeColor.png` rồi ghi nhận GUID của Texture.

Mẫu bảng tự điền:

| Asset | Đường dẫn trước thay đổi | GUID trước thay đổi | Dependency dự kiến |
| --- | --- | --- | --- |
| `PracticeColor.png` | `Assets/GuidReferenceLab/Textures/PracticeColor.png` | Tự ghi từ Console | Tùy Asset/import. |
| `PracticeMaterial.mat` | `Assets/GuidReferenceLab/Materials/PracticeMaterial.mat` | Tự ghi từ Console | Có thể tham chiếu Texture. |
| `PracticeCube.prefab` | `Assets/GuidReferenceLab/Prefabs/PracticeCube.prefab` | Tự ghi từ Console | Tham chiếu Material và các Asset khác phù hợp. |

Không bịa GUID trong bảng: hãy sử dụng giá trị Unity tạo trong **dự án của bạn**.

### Bước 3 — Di chuyển Asset và kiểm tra GUID

1. **Di chuyển `PracticeMaterial.mat` bằng Project window** sang một thư mục mới, chẳng hạn `Assets/GuidReferenceLab/Materials/Shared`.
2. Chọn Material ở đường dẫn mới rồi chạy lại công cụ kiểm tra.
3. So sánh **path trước/sau** và **GUID trước/sau**.
4. Mở `PracticeCube.prefab` trong Prefab Mode, kiểm tra Mesh Renderer còn dùng đúng Material.
5. Mở Scene đã lưu và xác minh Cube hiển thị đúng; không có Missing Material.

**Kỳ vọng:** đường dẫn Material thay đổi; GUID vẫn giữ nếu metadata của Asset được duy trì đúng; Prefab vẫn giải quyết tham chiếu. Đây là tình huống thường xuyên khi nhóm tổ chức lại thư mục tài nguyên.

### Bước 4 — Nhân bản Asset theo cách đúng

1. Chọn `PracticeMaterial.mat`, dùng **Duplicate** trong Unity Editor để tạo `PracticeMaterial_Copy.mat`.
2. Chọn từng Material và kiểm tra GUID.
3. Xác nhận **hai Material có GUID khác nhau** dù nội dung thiết lập có thể giống.
4. Chỉnh màu Material Copy, gán vào một Cube khác và quan sát hai Material độc lập.

**Kỳ vọng:** sao chép tạo Asset mới với danh tính riêng. Sao chép cả metadata cũ để ép hai Asset dùng chung GUID không phải cách nhân bản hợp lệ.

### Bước 5 — Mô phỏng sự cố bằng lịch sử thay đổi

Không cần tự xóa tệp `.meta` để học bài. Thay vào đó, thực hiện một phép kiểm tra **đọc-only** với lịch sử/diff:

1. Giả sử đồng đội báo `PracticeCube.prefab` trỏ Material không còn hợp lệ.
2. Tìm Asset Material được kỳ vọng và kiểm tra metadata của nó có trong commit không.
3. Dùng công cụ ở mục 6 kiểm tra GUID của Material đang có và đường dẫn Asset hiện tại.
4. Nếu GUID khác giá trị ban đầu đã ghi, giải thích vì sao Prefab có thể không còn giải quyết tham chiếu.
5. Nêu hai cách khắc phục: **khôi phục Asset + metadata gốc** khi bị xóa nhầm, hoặc **chủ động gán lại Prefab tới Material thay thế** khi đó là thay đổi có chủ đích.

Cách diễn tập này giúp người học hiểu cơ chế mà không buộc phải phá hỏng tệp nguồn. Nếu đã có Git, hãy xem lịch sử thay đổi thay vì sửa hàng loạt GUID bằng tay.

### Bước 6 — Kiểm tra độ bền sau khi mở lại

1. Lưu Scene và Prefab đã chỉnh trong Edit Mode.
2. Đóng Prefab Mode, mở lại Prefab và kiểm tra field Material.
3. Mở Scene `GuidReferenceLab` rồi Play để xem Cube/Material.
4. Quan sát Console: không có thông báo Missing Script/Material hoặc lỗi liên quan đến bài thực hành.
5. Nếu đang làm nhóm, nhờ một máy/checkout khác mở dự án với Asset và metadata đã commit, xác minh cùng kết quả.

**Tiêu chí đạt:** người học chỉ ra được GUID của từng Asset, mô tả thay đổi path khi di chuyển, hiểu dependency Prefab → Material → Texture và trình bày cách điều tra Missing mà không sửa metadata thủ công.

## 10. Serialization không đồng nghĩa mọi dữ liệu C# được lưu

Việc một tham chiếu Asset được lưu còn phụ thuộc **loại field**, **khả năng serialize** và **ngữ cảnh đối tượng chứa nó**.

Ví dụ:

```csharp
using UnityEngine;

public sealed class WeaponVisual : MonoBehaviour
{
    [SerializeField] private Material bodyMaterial;
    [SerializeField] private GameObject projectilePrefab;

    public Material BodyMaterial => bodyMaterial;
}
```

Hai **field** `bodyMaterial` và `projectilePrefab` có thể được gán Asset trong Inspector và được Unity serialize theo các quy tắc tương ứng. **Property** `BodyMaterial` không tự tạo thêm một ô serialized riêng.

Tham chiếu đến GameObject chỉ tồn tại trong Scene **không nên được lưu trong Prefab Asset** như một dependency Scene dùng chung; thường phải gán cho **Prefab instance khi Scene đã tải**. Nếu Asset được load ở runtime bằng `Resources.Load`, Addressables hoặc hệ quản lý Asset khác, việc tìm kiếm qua đường dẫn/key có thể cần cơ chế quản lý riêng.

### 10.1. `[SerializeField]`, `[Serializable]` và `[SerializeReference]`

| Cơ chế | Ý nghĩa ngắn gọn | Liên quan tới GUID/fileID |
| --- | --- | --- |
| `[SerializeField]` | Yêu cầu Unity serialize field private được hỗ trợ. | Field tham chiếu `UnityEngine.Object` có thể được lưu thành reference tới Asset/Object. |
| `[Serializable]` | Cho phép Unity serialize dữ liệu của kiểu class/struct được hỗ trợ khi được dùng trong field thích hợp. | Dữ liệu có thể được nhúng vào đối tượng chứa thay vì trở thành Asset có GUID riêng. |
| `[SerializeReference]` | Serialize managed object theo ngữ nghĩa tham chiếu trong phạm vi host object, hỗ trợ một số trường hợp đa hình. | Managed reference ID **khác khái niệm** GUID Asset và không biến class thành Prefab/ScriptableObject Asset. |
| `ScriptableObject` Asset | Lưu dữ liệu như một Unity Asset độc lập. | Có Asset path, `.meta` và GUID như các Asset khác. |

Ví dụ một class C# thuần được serialize **inline** không tự có tệp `.meta` của riêng từng instance; danh tính của nó gắn với dữ liệu của host. Đừng dùng giả định “mọi object C# đều có GUID” khi thiết kế hệ thống lưu game.

### 10.2. Asset tham chiếu và dữ liệu lưu game là hai vấn đề khác nhau

GUID trong `.meta` giúp Unity quản lý **Asset trong dự án**. Nó không tự giải quyết bài toán lưu trạng thái gameplay của một nhân vật sau khi người chơi thoát trò chơi.

Với save game, bạn có thể cần ID thiết kế riêng cho thực thể hoặc khóa dữ liệu có thể duy trì qua phiên chơi. `GetInstanceID()` của Unity Object không phải khóa save-game bền vững. Nếu game có nội dung cập nhật, Asset được đóng gói bằng Addressables/AssetBundles hoặc tải theo key, hãy thiết kế **định danh nội dung và migration phiên bản** theo hệ thống phân phối tài nguyên thực tế.

## 11. Các câu hỏi khi refactor dự án lớn

Trước khi đổi folder, tách Prefab, thay Asset hoặc chuyển dữ liệu sang ScriptableObject:

1. **Asset nào đang phụ thuộc Asset được đổi?** Xem dependency và reverse dependency trong phạm vi có liên quan.
2. **GUID có được giữ không?** Di chuyển/đổi tên có giữ `.meta`; thao tác xóa/tạo mới thường không.
3. **Có thay đổi local file ID không?** Xóa Component/child rồi tạo lại có thể làm đứt tham chiếu trong Prefab/Scene, dù GUID Asset giữ nguyên.
4. **Có thuộc tính importer thay đổi không?** Texture/Model/Audio có thể có kết quả khác trên thiết bị đích.
5. **Có Prefab Variant hay instance override không?** Một Asset gốc được sửa nhưng Variant/Scene vẫn giữ giá trị override cũ.
6. **Có tham chiếu bằng chuỗi trong mã không?** `Resources.Load`, Addressables key, `Transform.Find` không được bảo vệ hoàn toàn bởi GUID.
7. **Có người khác đang chỉnh cùng Asset không?** Thống nhất quyền sở hữu và tránh chồng thay đổi trên `.meta`/Prefab.
8. **Có cần migration dữ liệu không?** Đổi tên serialized field có thể dùng `[FormerlySerializedAs]` khi phù hợp, nhưng attribute này không phục hồi GUID/Component đã mất.

Một refactor tốt thường **giữ danh tính đối tượng khi còn cần tham chiếu đến nó**, sửa source asset có kiểm soát, và kiểm tra cả tình huống **instance trong Scene** lẫn **instance tạo bằng `Instantiate` tại runtime**.

## 12. Bảng chẩn đoán nhanh

| Triệu chứng | Hướng điều tra chính | Điều cần tránh |
| --- | --- | --- |
| Prefab báo Missing Material sau Git checkout | Material Asset, `.meta`, GUID cũ, lịch sử merge. | Tạo lại Material trùng tên rồi cho rằng GUID đã khớp. |
| Script tồn tại nhưng Component hiện Missing | Biên dịch, namespace/assembly, class MonoBehaviour và metadata script. | Remove Missing Script trước khi điều tra. |
| Texture đúng tên nhưng Sprite reference mất | Sprite sub-asset, importer settings, GUID và local file ID. | Chỉ so sánh tên Texture, bỏ qua sub-asset. |
| GUID đúng nhưng child Transform mất | fileID nội bộ, thao tác xóa/tạo lại child, Prefab overrides. | Sửa GUID .meta khi nguyên nhân là thay đối tượng bên trong. |
| Material vẫn được gán nhưng màu/độ nét khác | Shader, Texture, import settings và override nền tảng. | Kết luận ngay rằng reference bị đứt. |
| Inspector là `None` ở field tùy chọn | Xác định field có bắt buộc không, mặc định và hành vi khi null. | Tự động gán một Asset không có ý nghĩa. |
| Sau merge Scene mở được nhưng hành vi sai | Diff YAML, Prefab overrides, dependency và Play Mode. | Chỉ kiểm tra hết marker conflict. |
| Editor kiểm tra GUID được nhưng build lỗi biên dịch | API `UnityEditor` bị gọi từ mã runtime. | Mang `AssetDatabase` vào Player assembly. |
| Chuyển đường dẫn `Resources` làm không load được Asset | Kiểm tra chuỗi path và cấu trúc Resources. | Giả định GUID tự sửa chuỗi runtime hard-code. |
| Trên Android/iOS asset hiển thị khác PC | Importer override, compression, shader và Render Pipeline. | Chỉ so sánh tệp nguồn `.png` mà bỏ qua metadata import. |

## 13. Bài luyện tập tự kiểm tra

Hãy tự trả lời trước khi xem phần đối chiếu.

### Bài 1 — Phân biệt các định danh

Trong một dự án Unity có `Assets/Prefabs/Enemy.prefab`, bên trong có hai Component và ba Transform con.

1. GUID của Prefab nằm ở đâu?
2. Những đối tượng bên trong Prefab có nhất thiết dùng cùng local file ID không?
3. Nếu đổi tên `Enemy.prefab` qua Unity Project window thì GUID có cần đổi không?
4. Có thể dùng `GetInstanceID()` làm khóa bền vững cho save game không?

### Bài 2 — Mất metadata

Đồng đội commit `Enemy.prefab` nhưng quên `Enemy.prefab.meta`. Sau khi checkout, các Scene trên máy khác hiện Missing Prefab. Giải thích nguyên nhân có thể xảy ra và cách khôi phục đúng.

### Bài 3 — Dependency và chiều phụ thuộc

`Boss.prefab` dùng `BossBody.mat`; Material dùng `BossColor.png`. Hãy vẽ ba Asset theo chiều phụ thuộc và nêu cách trả lời câu hỏi “những Prefab nào đang dùng BossBody.mat?”.

### Bài 4 — fileID và cấu trúc Prefab

Một script tham chiếu Transform con `FirePoint`. Người lập trình xóa FirePoint rồi tạo Empty cùng tên, cùng Position. GUID của Prefab không thay đổi nhưng field trong Inspector hiện Missing. Vì sao? Có những cách sửa an toàn nào?

### Bài 5 — Nhân bản Asset

Bạn cần tạo Material `EnemyRed.mat` từ `EnemyBlue.mat` để thay màu. Bạn có nên copy cả `EnemyBlue.mat.meta` rồi đổi tên thành `EnemyRed.mat.meta`? Nếu không, cách làm phù hợp là gì?

### Bài 6 — Runtime vs Editor

Một đoạn mã gameplay muốn gọi `AssetDatabase.GUIDToAssetPath` trong bản build di động để tìm Prefab. Vì sao cách này không phù hợp? Hãy gợi ý một hướng thay thế.

### Bài 7 — Import settings

Hai thành viên có cùng file `Character.png` nhưng trên thiết bị Android hình ảnh nhìn mờ hơn so với PC. Vì sao chỉ so sánh nội dung `Character.png` có thể chưa đủ? Cần kiểm tra phần nào của dự án?

### Bài 8 — Tình huống phối hợp

Nhóm thay `AudioClip` cho Prefab vũ khí, chuyển Material sang thư mục khác và đổi tên một field trong script. Nêu các bước kiểm chứng để tránh mất tham chiếu trong Prefab gốc, Variant và Scene.

### Tự đối chiếu

1. **Bài 1:** GUID nằm trong `Enemy.prefab.meta`. Các đối tượng bên trong dùng local file ID riêng để phân biệt. Đổi tên đúng cách thường giữ GUID. `GetInstanceID()` không phải ID lưu trữ xuyên phiên chạy.
2. **Bài 2:** Unity có thể tạo metadata mới với GUID khác, khiến Scene vẫn trỏ GUID cũ. Khôi phục **đúng Prefab và `.meta` gốc** từ lịch sử, kiểm tra collision và mở lại Scene trong Unity.
3. **Bài 3:** `Boss.prefab → BossBody.mat → BossColor.png`. Để tìm những Asset tham chiếu ngược tới Material, duyệt các Prefab/Scene trong phạm vi khảo sát hoặc dùng công cụ reverse dependency.
4. **Bài 4:** Đối tượng mới có thể có fileID khác; tên và vị trí không đại diện danh tính serialize. Có thể Undo/khôi phục Transform gốc hoặc gán lại tham chiếu tới đối tượng mới, kiểm tra Base/Variant/instance.
5. **Bài 5:** Không. Duplicate Material trong Unity Editor để Unity tạo Asset mới và metadata/GUID riêng; sau đó chỉnh màu và kiểm tra những nơi sử dụng.
6. **Bài 6:** `AssetDatabase` thuộc `UnityEditor`, không có trong Player. Dùng serialized Asset reference khi phù hợp hoặc cơ chế runtime như Resources/Addressables với đường dẫn hoặc key được quản lý rõ ràng.
7. **Bài 7:** Importer metadata có thể lưu thiết lập compression, max texture size và platform overrides. Kiểm tra `Character.png.meta`/Texture Import Settings, Render Pipeline và build/device thực.
8. **Bài 8:** Xác nhận người sở hữu Asset, giữ metadata khi move, gán lại clip đúng, dùng migration field như `[FormerlySerializedAs]` nếu phù hợp; kiểm tra Prefab gốc, Variant và overrides của Scene, review Git diff, mở lại và chạy thử trên cấu hình đích.

## 14. Checklist trước khi merge hoặc phát hành

- [ ] Mọi Asset mới có tệp `.meta` phù hợp; các thư mục mới cũng có metadata cần thiết.
- [ ] Asset được đổi tên/di chuyển đúng cách; không có GUID thay đổi bất ngờ.
- [ ] Không có hai Asset vô tình dùng chung GUID do copy metadata thủ công.
- [ ] Đã phân biệt lỗi **GUID của Asset** với lỗi **fileID của child/sub-asset**.
- [ ] Đã xác định các dependency và nơi sử dụng Asset quan trọng trước khi xóa/thay thế.
- [ ] Prefab gốc, Variant và các Scene có instance được kiểm tra sau refactor.
- [ ] Console không có Missing Script, Missing Reference hoặc lỗi runtime liên quan.
- [ ] Các field cố ý để `None` có xử lý hợp lệ trong mã.
- [ ] Các tệp `.meta`, `ProjectSettings`, package manifest/lock cần thiết được quản lý trong Source Control.
- [ ] Không đưa `AssetDatabase`/`UnityEditor` vào assembly dùng cho Player build.
- [ ] Các tham chiếu tải bằng chuỗi hoặc key runtime đã được kiểm chứng ngoài dependency serialization.
- [ ] Các import settings của hình ảnh, âm thanh, model được kiểm tra theo Render Pipeline và thiết bị đích.
- [ ] Đã mở lại Scene/Prefab và test thực tế sau merge, không chỉ dựa trên diff YAML.

## 15. Ghi nhớ

**GUID** nhận diện Asset theo metadata của Unity; **fileID** nhận diện một đối tượng được serialize bên trong Asset/Scene; **Asset path** là đường dẫn có thể thay đổi, còn **Instance ID** chỉ phục vụ định danh nội bộ trong một phiên làm việc. Các tệp `.meta` vừa bảo vệ danh tính Asset vừa lưu thông tin quan trọng cho quá trình import.

Khi gặp Missing, hãy hỏi *liên kết tới Asset nguồn có sai GUID không, đối tượng con có thay fileID không, hay vấn đề nằm ở vòng đời runtime?* Sau đó kiểm tra bằng Editor, lịch sử Source Control và hành vi thực tế. Giữ metadata cùng Asset, hạn chế xóa rồi tạo lại đối tượng đang được tham chiếu và kiểm chứng trên Scene/Prefab liên quan sẽ giúp hệ thống tài nguyên của trò chơi Unity ổn định khi cộng tác, tái cấu trúc và phát hành trên thiết bị đích.
