# Thiết lập quy ước tên, thư mục và nguồn gốc tài nguyên

## Mục tiêu học tập

Một dự án Unity có thể import thành công hàng trăm texture, model, sprite, âm thanh và prefab nhưng vẫn khó bảo trì: hai file cùng tên khác chữ hoa/thường, sprite được lưu rải rác, texture gốc bị thay bằng bản nén, prefab mất tham chiếu sau khi đổi tên ngoài Editor, hoặc một âm thanh không còn xác định được **ai tạo, lấy từ đâu và có được phép phát hành hay không**.

Trong chương **Import tài nguyên** của module **GAME_UNITY**, bài này xây dựng quy ước để nhóm phát triển Unity có thể tìm, thay thế, tái sử dụng và phát hành asset nhất quán. Quy ước áp dụng cho asset dùng bởi **scene, GameObject, prefab, C# và MonoBehaviour, hệ vật lý, đồ họa, âm thanh**; đồng thời hỗ trợ kiểm soát dung lượng và hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể:

1. Phân biệt **tệp nguồn**, **asset được Unity import**, **cấu hình import**, **prefab/asset phát sinh** và **nguồn gốc pháp lý**.
2. Đặt quy tắc tên thể hiện **loại asset, vai trò, đối tượng và biến thể** nhưng không phụ thuộc tuyệt đối vào tên file.
3. Tổ chức thư mục theo tính năng và quyền sở hữu, tách nội dung của dự án với gói bên thứ ba.
4. Giữ nguyên quan hệ **asset–`.meta`–GUID** khi đổi tên, chuyển thư mục và làm việc với Git/Unity Version Control.
5. Lập bảng provenance ghi tác giả, nguồn, giấy phép, bản gốc và những thay đổi được thực hiện.
6. Chạy một công cụ **Editor C# chỉ kiểm tra, không tự đổi tên** để phát hiện tài nguyên sai quy ước.
7. Kiểm thử import, tham chiếu prefab/scene, thông số thiết bị đích và khả năng phát hành trước khi chấp nhận asset.

> **Nguyên tắc:** tên và thư mục giúp con người nhận diện; **GUID và `.meta`** giúp Unity duy trì tham chiếu; **provenance và giấy phép** giúp nhóm biết có quyền sử dụng/phân phối nội dung hay không. Ba việc này liên quan nhưng không thay thế nhau.

---

## 1. Hiểu đúng các lớp của một tài nguyên

Khi đưa `Hero_Run.png` hoặc `Dungeon.fbx` vào thư mục `Assets`, Unity tạo/duy trì metadata và import dữ liệu để dùng trong Editor hoặc build. Cần phân biệt:

| Lớp | Ví dụ | Mục đích |
| --- | --- | --- |
| **Tệp tạo tác nguồn** (*authoring source*) | `Hero.psd`, `Character.blend`, bản ghi WAV gốc, project DAW. | Chỉnh sửa nghệ thuật, giữ layer/rig/tín hiệu gốc. |
| **Tệp trao đổi/import** | `SPR_Hero_Run_01.png`, `FBX_Dungeon_Gate.fbx`, `SFX_UI_Click_01.wav`. | Đầu vào mà Unity đọc và chuyển thành dữ liệu sử dụng được. |
| **Metadata import** | `SPR_Hero_Run_01.png.meta`. | Lưu GUID và import settings, ví dụ texture type, compression, platform overrides. |
| **Kết quả import/cache** | Dữ liệu trong `Library`. | Bản chuyển đổi để Editor sử dụng; **không phải nguồn gốc cần chỉnh sửa thủ công**. |
| **Asset do Unity tạo** | Material, AnimationClip, AnimatorController, Prefab, ScriptableObject. | Tài nguyên có tham chiếu được serialize trong scene/prefab. |
| **Provenance** | Bảng nguồn gốc, license, chứng từ mua/quyền sử dụng, phiên bản gói. | Trả lời ai tạo, được phép dùng thế nào và có phải ghi công không. |

Unity có thể giữ nguyên tệp nguồn trong `Assets` trong khi tạo dữ liệu đã import vào `Library`. Xóa hoặc commit `Library` để giải quyết tên file không phải quy trình quản lý asset. Ngược lại, **mất `.meta`** có thể làm Unity xem một asset quen thuộc như asset mới vì GUID thay đổi.

**Ví dụ phân biệt:** `Hero.psd` có thể là file gốc để sửa, còn `SPR_Hero_Run_01.png` là sprite xuất từ PSD; `PF_Hero.prefab` tham chiếu tới sprite đã import. Cả ba cần một quan hệ nguồn–sản phẩm rõ ràng. Tên giống nhau không bảo đảm chúng có cùng GUID hoặc phiên bản.

## 2. Đặt quy tắc tên có thể thực hiện được

Một quy ước nên trả lời **đây là loại gì**, **thuộc đối tượng/tính năng nào** và **khác biến thể khác ở đâu**. Đặt tên cho người dùng nội bộ tìm nhanh, không biến tên file thành một câu quá dài.

### 2.1. Mẫu đề xuất

~~~text
<TYPE>_<SUBJECT>_<ROLE>[_<VARIANT>][_<NN>]
~~~

Trong đó:

- `TYPE`: mã loại như `SPR`, `TEX`, `FBX`, `MAT`, `PF`, `SFX`.
- `SUBJECT`: nhân vật/hệ thống/khu vực: `Hero`, `Goblin`, `Forest`, `UI`.
- `ROLE`: hành động/công dụng: `Idle`, `Run`, `Albedo`, `Click`, `Door`.
- `VARIANT`: trạng thái/đặc điểm chỉ khi cần: `Blue`, `Night`, `Damaged`, `Mobile`.
- `NN`: thứ tự có độ rộng cố định như `01`, `02` khi thực sự có nhiều phiên bản **cùng vai trò**.

Ví dụ:

| Loại | Tên rõ nghĩa | Ghi chú |
| --- | --- | --- |
| Sprite | `SPR_Hero_Run_01.png` | Một frame/chunk sprite thuộc hoạt ảnh Run. |
| Texture | `TEX_Forest_Rock_Albedo.png` | Texture vật liệu, không phải prefab. |
| Normal map | `TEX_Forest_Rock_Normal.png` | Biến thể theo vai trò kênh hình ảnh. |
| Model | `FBX_Goblin_Body.fbx` | Model/rig nhập từ DCC. |
| Material | `MAT_Forest_Rock.mat` | Material được tạo trong Unity. |
| Prefab | `PF_Enemy_Goblin.prefab` | Prefab gameplay có script/collider. |
| Animation clip | `ANIM_Hero_Attack_01.anim` | Animation tương ứng state/tấn công. |
| Animator Controller | `AC_Hero.controller` | Bộ trạng thái animation. |
| Sound effect | `SFX_UI_Click_01.wav` | Âm thanh hiệu ứng giao diện. |
| Music | `MUS_Boss_Theme.ogg` | Nhạc theo chủ đề màn/boss. |
| Scene | `SCN_Forest_01.unity` | Scene được đưa vào quy trình build. |
| ScriptableObject data | `CFG_Enemy_Goblin.asset` | Cấu hình enemy, không nhầm với Prefab. |
| Timeline | `TL_Boss_Intro.playable` | Cinematic Timeline Asset. |
| VFX prefab | `PF_VFX_Explosion_Blue.prefab` | Prefab hiệu ứng được spawn. |

**Đây là quy ước mẫu của nhóm, không phải cú pháp tên bắt buộc của Unity.** Khi dự án có quy ước khác đã ổn định, nên đồng bộ có kế hoạch thay vì đổi hàng loạt ngay lập tức.

### 2.2. Quy tắc tính nhất quán

1. Dùng **ASCII không dấu** cho tên file/path kỹ thuật, `PascalCase` cho các phần nội dung và dấu `_` ngăn phần. Tên hiển thị cho người chơi vẫn có thể là tiếng Việt và được quản lý riêng trong hệ localization.
2. Không dùng khoảng trắng đầu/cuối, các ký tự khó xử lý trong đường dẫn hoặc tên quá dài. Tránh khác nhau chỉ bởi **chữ hoa/chữ thường** vì hệ thống file trên các nền tảng có hành vi khác nhau.
3. Không dùng `final`, `new`, `latest`, `final_final2` làm mô tả phiên bản. Lịch sử thay đổi thuộc **version control**; chỉ dùng số khi là biến thể gameplay thật.
4. Phân biệt **tên tệp** với **tên sub-asset**. Một FBX có thể chứa nhiều animation clip hoặc mesh, không được mặc định rằng đổi tên tệp sẽ đổi đồng bộ mọi sub-asset.
5. Không sửa tên prefab, ScriptableObject hoặc scene theo cảm tính nếu chúng đang được tìm bằng **chuỗi path/address**. Ưu tiên tham chiếu serialize, Addressables address/label có quản lý và kiểm thử sau rename.
6. **File C#** là ngoại lệ: tên như `EnemyHealth.cs` nên khớp tên class `EnemyHealth` theo quy tắc script Unity, không bắt chúng phải có prefix `SCR_` nếu điều đó gây bất tiện hoặc không tương thích.
7. **Bên thứ ba** có thể được giữ nguyên tên theo cấu trúc vendor để cập nhật package an toàn; không ép đổi tên toàn bộ nội dung của plugin/asset pack.

**Lựa chọn prefix cần dựa vào vai trò.** Cùng tệp `.png` có thể là Texture hoặc Sprite; chỉ nhìn phần mở rộng không đủ biết import type. Nếu nhóm dùng `SPR`, đừng tự động đổi mọi PNG thành SPR: cần xem `TextureImporter.textureType` và tác dụng trong gameplay.

## 3. Tổ chức thư mục theo ownership và tính năng

Có hai cách phổ biến:

- **Theo loại:** `Art/Textures`, `Audio/SFX`, `Prefabs/`. Dễ thấy toàn bộ asset cùng loại nhưng tài nguyên của một tính năng nằm nhiều nơi.
- **Theo tính năng:** `Features/Combat`, `Features/Inventory`, `Levels/Forest`. Thuận tiện cho owner/công việc và di chuyển tính năng, nhưng có thể lặp cấu trúc theo từng vùng.

Đối với game có nhiều scene và prefab, thường phù hợp một **mô hình lai**: nội dung dùng chung ở `Shared`, nội dung riêng của gameplay ở `Features`/`Levels`, cùng các thư mục loại nhỏ bên trong mỗi nhóm.

~~~text
Assets/
├── _Game/
│   ├── Shared/
│   │   ├── Art/
│   │   │   ├── Materials/
│   │   │   └── Textures/
│   │   ├── Audio/
│   │   │   ├── Music/
│   │   │   └── SFX/
│   │   └── Prefabs/
│   ├── Features/
│   │   ├── Combat/
│   │   │   ├── Art/
│   │   │   ├── Prefabs/
│   │   │   ├── Scripts/
│   │   │   └── Data/
│   │   └── Inventory/
│   │       ├── Art/
│   │       ├── Prefabs/
│   │       └── Scripts/
│   ├── Levels/
│   │   ├── Forest/
│   │   │   ├── Scenes/
│   │   │   ├── Art/
│   │   │   ├── Audio/
│   │   │   └── Prefabs/
│   │   └── Dungeon/
│   ├── Cinematics/
│   ├── Editor/
│   └── Tests/
└── _ThirdParty/
    ├── VendorA/
    │   └── ForestKit/
    └── VendorB/
        └── UIIcons/
~~~

**Các thư mục trong sơ đồ là ví dụ**, không phải yêu cầu phải tạo tất cả dù chưa sử dụng. Một asset chỉ nên có **một nơi được coi là nguồn sự thật**: prefab Goblin dùng trong nhiều màn có thể thuộc `Shared/Prefabs` hoặc `Features/Combat/Prefabs` thay vì sao chép bản tương tự sang mỗi level.

### Tránh nhầm tên thư mục đặc biệt

| Tên/thư mục Unity | Cần biết |
| --- | --- |
| `Assets` | Nơi chứa phần lớn tài nguyên của project; Unity tự import khi tệp được thêm/sửa. |
| `Packages` | Phụ thuộc được Package Manager quản lý; path package có dạng `Packages/<package-name>/...`. Không tự coi package cache là nơi chỉnh sửa asset sản phẩm. |
| `Editor` | Dùng để đặt mã dành riêng cho **Unity Editor**; mã `UnityEditor` không chạy trong player build. |
| `Resources` | Asset trong thư mục mang tên này có quy tắc đóng gói và load riêng. **Không tạo chỉ vì muốn dễ tìm asset**; nội dung Resources có thể làm tăng build/memory nếu lạm dụng. |
| `StreamingAssets` | Dành cho dữ liệu cần giữ và truy cập theo cơ chế file/raw đặc thù của platform; không thay thế hệ thống texture/model import. |
| `Plugins` | Thư mục có thể mang ý nghĩa đặc biệt với plugin/native dependency. Chỉ dùng khi tích hợp thật sự cần. |
| `Library`, `Temp` | Dữ liệu tạm/cache của Editor; không để asset nguồn hay provenance tại đây. |

**Không tạo thư mục `Resources` một cách vô thức** khi chỉ muốn sắp xếp, vì nó ảnh hưởng cách Unity đóng gói. Với nội dung nạp động lớn, có thể cân nhắc Addressables theo kiến trúc dự án; Addressables dùng **address và labels** riêng, không đồng nhất với path hoặc tên file trên ổ đĩa.

**Thư mục bên thứ ba:** Giữ vendor name, tên gói, phiên bản và tệp license/notice theo chính sách hợp đồng. Khi cần thay đổi nội dung cho game, cân nhắc tạo **bản phái sinh trong `_Game`** với provenance trỏ về bản gốc, thay vì chỉnh sửa trực tiếp toàn bộ gói khiến lần cập nhật sau khó hợp nhất.

## 4. GUID, .meta và tham chiếu asset trong Unity

Unity tạo tệp `.meta` cho asset và thư mục. Trong đó có **GUID** và nhiều thông tin import. Scene/prefab/asset serialize có thể tham chiếu tới asset khác thông qua GUID (và khi cần, định danh sub-asset). Vì vậy giữ nguyên GUID là yêu cầu quan trọng khi dọn cấu trúc project.

### Đổi tên/move an toàn

1. Commit trạng thái ổn định trước khi đổi cấu trúc lớn.
2. **Đổi tên hoặc di chuyển trong Unity Project window** để Unity tự di chuyển `.meta` đi kèm. Nếu dùng script Editor, ưu tiên `AssetDatabase.MoveAsset` thay vì lệnh di chuyển file tùy ý.
3. Nếu **buộc phải thao tác ngoài Unity**, phải di chuyển/đổi tên asset **cùng tệp `.meta` tương ứng**; không xóa rồi để Unity tạo GUID mới.
4. Kiểm tra scene/prefab sau khi thay đổi: không có `Missing Script`, Missing Sprite/Material, prefab override lạ hoặc AnimationClip mất reference.
5. Commit cả **asset và `.meta`** trong version control. Đối với Unity Project tích hợp external VCS, kiểm tra metadata được hiển thị/quản lý theo cấu hình Editor đang dùng.
6. Khi merge conflict trên `.meta`, không tùy tiện chép GUID từ asset khác. Phải xác định file nào là bản gốc và tham chiếu nào cần bảo toàn.

~~~text
Trước:
Assets/_Game/Shared/Art/TEX_Forest_Rock_Albedo.png
Assets/_Game/Shared/Art/TEX_Forest_Rock_Albedo.png.meta   (GUID A)

Sau khi MOVE đúng:
Assets/_Game/Levels/Forest/Art/TEX_Forest_Rock_Albedo.png
Assets/_Game/Levels/Forest/Art/TEX_Forest_Rock_Albedo.png.meta
                                                           (vẫn GUID A)
~~~

**Ví dụ lỗi:** bạn chỉ copy file PNG từ Explorer rồi xóa file cũ, không giữ `.meta`. Unity có thể tạo GUID mới; prefab/material vốn tham chiếu GUID A có thể mất liên kết dù PNG trông y hệt.

**Đừng tự nhân bản `.meta` để “giữ liên kết” cho hai asset khác nhau**: hai asset không được dùng chung một GUID. Nếu cần tạo bản mới độc lập, để Unity tạo GUID riêng và quản lý việc đổi tham chiếu có chủ đích.

### Git/Unity Version Control

- Thường commit `Assets` và metadata, `Packages/manifest.json` và `Packages/packages-lock.json` khi dùng UPM, cùng các `ProjectSettings` cần thiết. Quy tắc cụ thể phụ thuộc nhóm và plugin.
- Loại `Library`, `Temp`, phần lớn cache/build output khỏi version control theo mẫu `.gitignore` phù hợp Unity.
- File nhị phân nguồn (PSD, FBX, WAV lớn) có thể cần Git LFS hoặc cơ chế quản lý binary phù hợp; **đừng xóa bản gốc chỉ vì file lớn** trước khi xác định nơi lưu bền và quyền truy cập.
- Kiểm thử checkout trên một máy sạch: import lại project, các scene/prefab còn tham chiếu, không phải vô tình dựa vào `Library` của máy trước.

Tài liệu: [Asset workflow](https://docs.unity3d.com/Manual/AssetWorkflow.html), [Importing assets](https://docs.unity3d.com/Manual/ImportingAssets.html), [Version control integration](https://docs.unity3d.com/Manual/Versioncontrolintegration.html).

## 5. Ghi nguồn gốc và quyền sử dụng: không chỉ ghi URL

Một tên file đúng quy ước **không chứng minh nhóm có quyền phân phối asset**. Một URL tải về có thể thay đổi, bị xóa hoặc không ghi điều kiện cấp phép. Nên có **bảng provenance/asset registry** thuộc quy trình dự án; tên tệp và nơi lưu registry do nhóm quyết định, không cần nhúng thông tin pháp lý dài vào mỗi filename.

### 5.1. Các trường cần có

| Trường | Dữ liệu cần ghi |
| --- | --- |
| **Asset ID nội bộ** | Mã riêng của nhóm, ví dụ `ART-0042`; không dùng Unity instance ID. |
| **Đường dẫn asset import** | `Assets/_Game/Levels/Forest/Art/SPR_Forest_Bush_01.png`. |
| **Tên/bản gốc** | Tên từ DCC/nhà cung cấp và đường dẫn hoặc mã SKU bản gốc. |
| **Tác giả/nhà cung cấp** | Thành viên studio, vendor, nghệ sĩ thuê ngoài, cộng đồng. |
| **Nguồn và thời điểm nhận** | URL chính thức/kho nội bộ, ngày lấy, đơn hàng/gói/phiên bản. |
| **Giấy phép/quyền sử dụng** | Tên license, bản điều khoản/URL đáng tin, phạm vi thương mại, sửa đổi, phân phối, ghi công và hạn chế. |
| **Minh chứng** | Bản license/receipt/contract hoặc dấu vết phê duyệt từ người có trách nhiệm, lưu nơi nhóm được phép truy cập. |
| **Tệp nguồn/đạo xuất** | Tệp PSD/Blender/DAW gốc, script export, bản biến thể đã sửa. |
| **Thay đổi** | Crop, recolor, compression, remix, rig mới, retarget; ai/commit nào thực hiện. |
| **Trạng thái** | `PendingReview`, `Approved`, `Rejected`, `Replaced`. |

**`.meta` không phải manifest bản quyền.** GUID giúp Unity xác định asset, nhưng không chứa đủ tác giả, license, quyền sửa hoặc bằng chứng mua. Ngược lại, bảng provenance không thay thế `.meta` khi Unity cần giữ tham chiếu.

### 5.2. Ví dụ registry (dữ kiện minh họa)

| Asset ID | Asset path | Nguồn | License | Trạng thái |
| --- | --- | --- | --- | --- |
| ART-0001 | `Assets/_Game/Shared/Art/SPR_Hero_Idle_01.png` | Nhân sự studio; file PSD nội bộ | Theo quyền sở hữu/hợp đồng nội bộ đã xác minh | Approved |
| ART-0002 | `Assets/_ThirdParty/VendorA/ForestKit/rock.fbx` | Gói VendorA, phiên bản X **giả định** | **Chưa xác minh** | PendingReview |
| AUD-0003 | `Assets/_Game/Shared/Audio/SFX/SFX_UI_Click_01.wav` | Người thiết kế âm thanh nội bộ | Điều khoản của studio đã xác minh | Approved |

Đây là **bảng minh họa**, không khẳng định bất kỳ gói thật nào có quyền sử dụng cụ thể. Asset ở trạng thái `PendingReview` **không được đưa vào bản phát hành** cho tới khi người có trách nhiệm xác nhận quyền và hoàn thành nghĩa vụ ghi công/notice.

### 5.3. Các câu hỏi bắt buộc khi nhận asset bên ngoài

- Đây là asset **mua, cấp phép miễn phí, tự tạo, do freelancer bàn giao, hay tạo bằng công cụ AI**? Mỗi nguồn có điều khoản khác nhau; không tự suy rằng “miễn phí tải” là được phép dùng thương mại.
- Có được **sửa đổi, phối hợp vào trò chơi, phát hành bản build, tạo nội dung quảng cáo** và đưa asset vào SDK/AssetBundle hay không?
- Có yêu cầu **attribution**, kèm tên tác giả, URL/license, thông báo bản sửa hoặc giới hạn tái phân phối file nguồn?
- Bằng chứng cấp phép thuộc **tài khoản cá nhân** hay công ty/team? Có được dùng trong dự án này không?
- Nếu asset từng được chỉnh sửa, còn truy vết được **bản gốc và các phiên bản trung gian** không?
- Với asset **AI-generated**, cần ghi công cụ/nguồn và chính sách sử dụng, nội dung nguồn tham chiếu hoặc hạn chế quyền liên quan theo quy định áp dụng; không mặc định mọi output đều có quyền sở hữu đầy đủ.
- Với audio, cần phân biệt quyền với **bản ghi âm** và **tác phẩm** nếu dùng nhạc bên ngoài; sở hữu một tệp không tự chứng minh đủ quyền.

Đây là checklist quản trị tài nguyên; với điều khoản phức tạp cần chủ thể có chuyên môn pháp lý/được ủy quyền trong tổ chức đánh giá, không suy diễn từ một biểu tượng license hoặc mô tả ngắn trên trang web.

## 6. Quy trình tiếp nhận asset: từ nguồn đến prefab

Một pipeline đơn giản giúp nhóm không trộn tài nguyên chưa kiểm duyệt vào gameplay:

~~~mermaid
flowchart TD
    A["Nhận source / asset pack"] --> B["Ghi provenance + quyền sử dụng"]
    B --> C{"Được phê duyệt?"}
    C -- Không --> Q["Quarantine / không đưa vào build"]
    C -- Có --> D["Đặt tên + folder ownership"]
    D --> E["Đưa vào Assets bằng Unity"]
    E --> F["Kiểm tra import settings + .meta GUID"]
    F --> G["Gắn Material/Prefab/Scene"]
    G --> H["Kiểm thử trên thiết bị mục tiêu"]
    H --> I["Commit asset + .meta + provenance"]
~~~

### Bước 1 — Chọn nơi lưu nguồn và bản import

- Nguồn PSD/Blender/DAW có thể nằm ở **kho nguồn nghệ thuật riêng** nếu nhóm cần tránh import nhiều dữ liệu thừa vào Unity; phải ghi đường dẫn/commit/bản bàn giao trong provenance.
- Nếu lưu trực tiếp source vào `Assets`, Unity có thể import chúng. Cân nhắc thời gian import, khả năng tái lập trên máy khác và công cụ DCC cần thiết.
- Không tự ý chỉnh sửa trực tiếp vendor package/plugin đã quản lý qua Package Manager; tạo bản biến thể theo cơ chế phù hợp và ghi provenance.

### Bước 2 — Import và đối chiếu cài đặt

| Nhóm asset | Cần kiểm trước khi chấp nhận |
| --- | --- |
| **Sprite/UI** | Texture Type là Sprite khi phù hợp; Pixels Per Unit, Sprite Mode (Single/Multiple), pivot, mesh, alpha, filter mode. |
| **Texture 3D/terrain** | sRGB/Linear đúng mục đích, normal map type, mipmaps, max size và compression theo nền tảng. |
| **Model/FBX** | Scale, trục, materials, normals/tangents, rig/Avatar, animation clips và import mesh collider nếu cần. |
| **Audio** | Load Type, compression, quality, sample rate, mono/stereo, streaming cho file dài và memory trên thiết bị. |
| **Prefab** | Không có Missing Script, material/mesh/sprite missing, layer/tag đúng, component runtime phù hợp. |
| **Animation/Timeline** | Clip/Animator/rig hợp lệ, reference vào prefab/scene không bị mất, root motion đúng. |

Unity có thể dùng **platform override** trong Import Settings: cùng texture gốc có bản nén/kích thước khác trên Android/iOS/PC. **Nguồn và tên file vẫn chỉ là một asset**, không nên tạo tràn lan các bản `_Android_FINAL` và `_PC_FINAL` nếu importer đáp ứng được. Với trường hợp buộc phải tạo asset riêng theo nền tảng, đặt tên có chủ đích và ghi lý do.

### Bước 3 — Chấp nhận trên scene thật

- Kéo prefab vào scene test, chạy Play Mode, kiểm tra sprite, material, collision, animation và audio.
- Chạy lại sau khi **đổi folder** có kiểm soát: reference serialize còn nguyên, không có Missing Script/Texture/Material.
- Kiểm tra bộ nhớ, thời gian import/build và chi phí CPU/GPU nếu asset ảnh hưởng hiệu năng. Một texture 4K có thể đúng tên nhưng không phù hợp điện thoại cấu hình thấp.
- Chạy trên **thiết bị đích** khi cần xác nhận compression, font, màu, audio codec hoặc frame time; Editor không phản ánh toàn bộ giới hạn thiết bị.

## 7. Công cụ Editor C# kiểm tra tên mà không tự đổi asset

Đổi tên tự động hàng loạt nguy hiểm vì có thể làm gián đoạn quy trình nghệ thuật, path-based loading và package của bên thứ ba. Hãy bắt đầu bằng **công cụ audit chỉ đọc**, có thể chạy trước khi merge.

Tạo file `Assets/_Game/Editor/AssetNamingAudit.cs` (ví dụ cho cấu trúc thư mục ở mục 3):

~~~csharp
using System;
using System.IO;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEngine;

public static class AssetNamingAudit
{
    private const string Root = "Assets/_Game";

    // TYPE_PascalCase[_Role][_01], ví dụ SPR_Hero_Run_01
    private static readonly Regex NameRule = new Regex(
        @"^[A-Z]{2,6}_[A-Za-z0-9]+(?:_[A-Za-z0-9]+)*$",
        RegexOptions.Compiled);

    // Bài kiểm tra dành cho các định dạng nội dung có prefix;
    // Script C# và tệp dữ liệu khác có quy ước riêng.
    private static bool ShouldInspect(string path)
    {
        string ext = Path.GetExtension(path).ToLowerInvariant();

        switch (ext)
        {
            case ".png":
            case ".jpg":
            case ".jpeg":
            case ".tga":
            case ".psd":
            case ".fbx":
            case ".wav":
            case ".ogg":
            case ".mp3":
            case ".prefab":
            case ".mat":
            case ".unity":
            case ".anim":
            case ".controller":
            case ".playable":
                return true;
            default:
                return false;
        }
    }

    [MenuItem("Tools/Content/Audit Asset Names")]
    public static void Run()
    {
        if (!AssetDatabase.IsValidFolder(Root))
        {
            Debug.LogWarning(
                "Chưa có folder " + Root +
                ". Hãy chỉnh Root theo cấu trúc dự án.");
            return;
        }

        string[] guids = AssetDatabase.FindAssets(
            string.Empty, new[] { Root });

        int scanned = 0;
        int violations = 0;

        foreach (string guid in guids)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);

            if (string.IsNullOrEmpty(path) ||
                AssetDatabase.IsValidFolder(path) ||
                !ShouldInspect(path))
                continue;

            scanned++;

            string name = Path.GetFileNameWithoutExtension(path);
            if (NameRule.IsMatch(name))
                continue;

            violations++;

            Debug.LogWarning(
                $"Tên asset chưa đúng: {path} (GUID={guid})");
        }

        Debug.Log(
            $"Asset naming audit: kiểm {scanned} asset; " +
            $"{violations} tên cần xem lại. Không sửa file.");
    }
}
~~~

### Cách sử dụng và giới hạn

1. Vì code dùng namespace `UnityEditor`, phải để trong **folder Editor** hoặc Editor-only assembly; không đặt trong runtime assembly được đưa vào build.
2. Trong Editor, mở **Tools > Content > Audit Asset Names**. Lệnh quét riêng `Assets/_Game`; không động đến `Assets/_ThirdParty`.
3. Ví dụ `SPR_Hero_Run_01.png` hợp lệ; `hero run final.png` bị cảnh báo. **Cảnh báo không có nghĩa asset chắc chắn sai** nếu nhóm đang thay đổi quy ước.
4. Công cụ **không đổi tên, không ghi `.meta`, không kiểm tra license và không phân biệt sprite/texture theo importer**. Nó chỉ kiểm tra cú pháp cho một số phần mở rộng.
5. Regex cho phép prefix `ABCDEF` dù prefix đó chưa được định nghĩa; muốn kiểm chặt, thêm danh sách prefix hợp lệ, thư mục loại, importer type và kiểm tra case-insensitive collision trong một bước mở rộng có test.
6. Sau khi nhóm chấp nhận quy tắc, có thể tích hợp validation vào CI/AssetPostprocessor **chỉ để báo lỗi rõ ràng**. Không tự rename asset trong vòng import callback nếu chưa thiết kế chống import loop và thay đổi GUID/path ngoài ý muốn.
7. Với asset count rất lớn, audit toàn bộ sau mỗi lần import có thể tốn thời gian; quét asset mới/đổi trong CI hoặc review định kỳ sẽ hợp lý hơn.

**Lý do dùng `GUIDToAssetPath`:** AssetDatabase đã có GUID cho asset import. Đọc path bằng API giúp kiểm tra asset thực sự nằm ở đâu mà không dựa vào tên GameObject ở scene. Nhưng **GUID không thay cho provenance**: khi thấy GUID của một WAV, bạn vẫn phải tra bảng nguồn gốc để biết quyền phân phối.

## 8. Kiểm thử di chuyển/đổi tên mà không phá tham chiếu

Giả sử `PF_Enemy_Goblin.prefab` đang tham chiếu `MAT_Goblin_Body.mat`, texture `TEX_Goblin_Albedo.png` và script `EnemyHealth.cs`. Bạn muốn chuyển toàn bộ art của Goblin từ `Shared/Art` sang `Features/Combat/Art`.

**Quy trình an toàn:**

1. Xác định asset đang được những scene/prefab nào sử dụng; có thể dùng tìm tham chiếu của Editor/AssetDatabase hoặc công cụ dependency của dự án.
2. Commit baseline rồi **move từ Unity Project window**, giữ cặp asset–`.meta`.
3. Kiểm tra GUID trước/sau bằng công cụ Editor/`AssetDatabase.AssetPathToGUID`; cùng asset nên vẫn có GUID cũ.
4. Mở prefab/scene; xác nhận texture/material/script không Missing và các prefab overrides không ngoài dự kiến.
5. Chạy Play Mode ở một scene có Goblin, kiểm tra sprite/model, va chạm và audio.
6. Nếu hệ thống load bằng chuỗi path (Resources/Addressables/custom), kiểm tra việc đổi path/address hoặc policy alias. GUID ổn định **không tự bảo đảm mọi chuỗi path vẫn đúng**.
7. Kiểm tra lại asset trên bản build nếu change chạm đường nạp nội dung ở runtime.
8. Merge với change khác và thử checkout/import trên máy sạch hoặc CI để bảo đảm `.meta`/manifest/import settings được đồng bộ.

**Không dùng tên để xác nhận GUID:** hai prefab cùng tên ở hai folder khác nhau có thể có GUID khác nhau; một asset đổi tên đúng cách vẫn giữ GUID. Kiểm thử phải xem **tham chiếu** chứ không chỉ so đường dẫn văn bản.

## 9. Lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Prefab báo Missing Texture/Material sau khi đổi tên | Di chuyển ngoài Editor nhưng bỏ quên `.meta` hoặc GUID thay đổi. | Kiểm tra asset–`.meta`, lịch sử commit, phục hồi đúng GUID trước khi sửa tham chiếu hàng loạt. |
| Hai asset giống nhau nhưng reference trỏ sai | Copy kèm `.meta` hoặc nhân bản asset không kiểm soát. | Để mỗi asset độc lập có GUID riêng, xác định bản canonical và rebind. |
| Build PC được nhưng Android thiếu asset | Khác biệt case/path, Resources/Addressables hoặc platform importer. | Kiểm tra case-sensitive collision, address và build profile/overrides. |
| Không biết ai tạo âm thanh | Tên SFX đúng nhưng không có provenance. | Tra giấy phép, tác giả, chứng từ; đánh dấu PendingReview nếu chưa xác minh. |
| Mở scene thấy Missing Script | Script đổi tên/đường dẫn không đúng hoặc metadata/assembly thay đổi. | Kiểm tra file class/assembly/meta và prefab/scene refs. |
| Import mất nhiều thời gian hoặc build quá lớn | Tệp nguồn thừa trong Assets, texture/audio chưa tối ưu. | Rà lại nguồn lưu, import settings, platform override và kích thước nội dung. |
| Vendor update phá dự án | Đã sửa và đổi tên mọi file trong plugin/vendor pack. | Tách vendor folder, giữ version, tạo adaptation ở `_Game` khi phù hợp. |
| Không tải được asset qua chuỗi | Code tìm `Resources.Load("OldPath")` hoặc address cũ. | Dùng API/path chính xác và kiểm thử rename, ưu tiên reference có quản lý. |
| Scene có nhiều bản asset khác nhau | Sao chép prefab/texture qua mỗi level không có canonical owner. | Chuyển nội dung dùng chung về Shared, kiểm tra và xóa các bản sao theo kế hoạch. |
| Tên file không nói lên nội dung | Chỉ dùng `final_v9` hoặc `texture_23`. | Đặt type, subject, role, variant; dùng version control để ghi lịch sử. |

---

## 10. Bài thực hành: chuẩn hóa gói asset cho màn Forest

### Bối cảnh

Một nhóm làm game hành động Unity chuẩn bị màn `Forest` chạy trên PC và Android. Nhóm nhận các tài nguyên sau:

| Tệp đầu vào | Nguồn | Vấn đề cần xử lý |
| --- | --- | --- |
| `hero_idle_final2.png` | Nghệ sĩ nội bộ, source `Hero.psd`. | Tên không nhất quán; cần rõ là sprite Idle. |
| `rock_color.PNG` và `rock_normal.png` | Được xuất từ bộ texture do nhóm tự tạo. | Phân vai trò Albedo/Normal, kiểm tra importer. |
| `forest-gate.FBX` | Gói VendorA **giả định**. | License chưa được xác minh; không được vội phát hành. |
| `UI click 01.wav` | Được freelancer bàn giao. | Chưa rõ giấy tờ chuyển giao quyền; tên chứa khoảng trắng. |
| `Enemy Goblin.prefab` | Tạo trong Unity. | Cần đặt theo naming convention và chuyển về feature Combat. |

**Dữ kiện:** game có một prefab Player, một prefab Goblin và một scene Forest; dự án có `Assets/_Game` và `Assets/_ThirdParty`. Cả hai build PC/Android đều phải giữ đúng texture, âm thanh, Collider/MonoBehaviour và không được Missing reference.

### Yêu cầu

1. Chọn quy ước tên; đề xuất tên mới rõ vai trò cho năm nhóm asset, kể cả trường hợp đặt trong vendor folder.
2. Vẽ cây thư mục rút gọn gồm `Shared`, `Features/Combat`, `Levels/Forest` và `_ThirdParty/VendorA`; giải thích asset nào thuộc feature và asset nào dùng chung.
3. Viết bảng provenance tối thiểu cho mỗi asset: ID, path, tác giả/vendor, nguồn, license/điều khoản, trạng thái phê duyệt, bản gốc và bản sửa.
4. Với `forest-gate.FBX` chưa rõ license, nêu cách cách ly và điều kiện trước khi được dùng trong bản phát hành. Với audio freelancer, nêu chứng từ cần hỏi.
5. Import texture/sprite/model/audio và kiểm tra **Texture Type, normal map, model scale, audio Load Type và platform overrides**.
6. Chạy `AssetNamingAudit` và sửa tên sai **bằng Unity Project window**. Đọc GUID trước/sau một thao tác đổi tên; xác minh không làm mất `.meta`.
7. Mở Forest, spawn Player/Goblin, kiểm tra tất cả sprite/material/script/Collider hoạt động. Thử move một material trong `Assets/_Game` và xác nhận prefab không mất reference.
8. Kiểm tra chuỗi path/Addressables address/Resources nếu game dùng, rồi chạy lại trên bản build Android và PC.
9. Lập biên bản PASS/FAIL: tên, folder ownership, provenance approved, không Missing reference, build size, texture/audio và frame time của màn.
10. Tạo một checklist review để thành viên khác có thể tiếp nhận một asset mới mà không cần hỏi từng thao tác.

### Gợi ý tự đối chiếu

- `hero_idle_final2.png` có thể thành `SPR_Hero_Idle_01.png`; `rock_color.PNG` thành `TEX_Forest_Rock_Albedo.png`, `rock_normal.png` thành `TEX_Forest_Rock_Normal.png`.
- `Enemy Goblin.prefab` có thể thành `PF_Enemy_Goblin.prefab` trong `Features/Combat/Prefabs`.
- Vendor pack có thể giữ tên file gốc trong `_ThirdParty/VendorA` để cập nhật dễ; một bản phái sinh đã được phê duyệt có thể dùng tên project ở `_Game` với provenance liên kết nguồn.
- `forest-gate.FBX` chưa xác minh license phải giữ `PendingReview`; không được biến thành `Approved` chỉ vì đã import.
- Với audio freelancer, cần xác nhận hợp đồng/quyền sử dụng, sửa đổi, phân phối và credit nếu có yêu cầu.
- Đổi tên/move không làm GUID thay đổi; scene/prefab vẫn tham chiếu asset.
- Nguồn gốc, Unity GUID và tên file là ba nhóm dữ liệu khác nhau.
- Có kiểm thử kết quả trên **bản build** chứ không chỉ xem thumbnail trong Editor.

## 11. Checklist thực hành trước khi chấp nhận asset

- [ ] Tên có type/subject/role/variant rõ ràng, không chứa `final` hoặc path khó kiểm soát.
- [ ] Asset nằm trong thư mục owner đúng; shared không bị nhân bản tùy tiện.
- [ ] Third-party package được tách, giữ được bản gốc và cơ chế cập nhật.
- [ ] Provenance có tác giả/nguồn/license/chứng từ và trạng thái được phê duyệt.
- [ ] Không có asset chưa rõ quyền sử dụng được đưa vào bản phát hành.
- [ ] Asset và `.meta` cùng được quản lý trong version control; GUID ổn định sau đổi tên/move.
- [ ] Import settings đúng loại: sprite/texture/model/audio và platform overrides.
- [ ] Prefab/scene không có Missing Script, Material, Sprite hoặc các tham chiếu khác.
- [ ] Resource/Addressables/custom path còn hoạt động sau khi đổi cấu trúc.
- [ ] Có thử trên nền tảng đích, kiểm tra bộ nhớ, kích thước build và frame time khi cần.
- [ ] Tên/file source và asset phái sinh có truy vết rõ; bản cache `Library` không bị coi là nguồn.
- [ ] Kết quả review được ghi để lần cập nhật asset sau có thể lặp lại quy trình.

## 12. Ghi nhớ và tài liệu tham khảo

**Quy ước tài nguyên tốt gồm ba hợp đồng:**

- **Quy ước đặt tên và thư mục:** giúp nhóm nhìn vào là hiểu loại, vai trò, nơi sở hữu và biến thể.
- **Định danh Unity:** giữ `.meta`/GUID, tham chiếu scene/prefab và import settings ổn định khi di chuyển hoặc đổi tên.
- **Provenance/quyền phát hành:** biết ai tạo, xuất xứ, điều kiện sử dụng, phiên bản và người phê duyệt.

Không có một “bộ tên asset chuẩn Unity” bắt buộc mọi dự án phải áp dụng. Chọn quy ước **đủ rõ, nhất quán, có thể kiểm bằng công cụ** và không làm mất khả năng tái nhập/tái phát hành nội dung.

**Tài liệu chính thức:**

1. Unity, [Asset workflow](https://docs.unity3d.com/Manual/AssetWorkflow.html): asset, import và dữ liệu metadata.
2. Unity, [Importing assets](https://docs.unity3d.com/Manual/ImportingAssets.html): thêm tài nguyên vào Assets, import settings và kết quả cache.
3. Unity, [Version control integration](https://docs.unity3d.com/Manual/Versioncontrolintegration.html): quản lý tệp metadata trong version control.
4. Unity, [Special folder names](https://docs.unity3d.com/Manual/SpecialFolders.html): ý nghĩa của Editor, Resources, StreamingAssets và những folder đặc biệt.
5. Unity, [Accessing package assets](https://docs.unity3d.com/Manual/upm-assets.html): phân biệt đường dẫn Assets và Packages.
6. Unity, [AssetDatabase.FindAssets](https://docs.unity3d.com/ScriptReference/AssetDatabase.FindAssets.html): truy vấn GUID asset trong Editor.
7. Unity, [AssetDatabase.GUIDToAssetPath](https://docs.unity3d.com/ScriptReference/AssetDatabase.GUIDToAssetPath.html) và [AssetPathToGUID](https://docs.unity3d.com/ScriptReference/AssetDatabase.AssetPathToGUID.html): tra mapping GUID/path.
8. Unity, [AssetDatabase.MoveAsset](https://docs.unity3d.com/ScriptReference/AssetDatabase.MoveAsset.html): di chuyển/đổi tên asset qua Editor API.
9. Unity, [TextureImporter](https://docs.unity3d.com/ScriptReference/TextureImporter.html): định dạng, type và cấu hình texture.
10. Unity, [Audio Import Settings](https://docs.unity3d.com/Manual/class-AudioClip.html): load type và compression.
11. Unity, [Unity Asset Store Terms](https://unity.com/legal/as-terms): tham khảo điều khoản liên quan đến asset từ Asset Store; luôn kiểm tra bản điều khoản/loại license áp dụng cho gói cụ thể.

> Các đường dẫn, tiền tố và mẫu registry trong bài là quy ước nội bộ **đề xuất**, không phải yêu cầu bắt buộc của Unity. Hãy kiểm tra tên menu/API theo phiên bản Editor, quy định license của nguồn tài nguyên và kết quả build trên nền tảng đích. Nội dung sẽ được kiểm định chuyên môn sâu ở STEP 6.
