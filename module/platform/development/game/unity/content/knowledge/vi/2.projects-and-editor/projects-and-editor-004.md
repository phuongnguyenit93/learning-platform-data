# Quản lý thư mục Assets, Packages và cấu hình dự án trong Unity

## 1. Vì sao cần quản lý cấu trúc dự án?

Khi phát triển trò chơi bằng **Unity**, bạn không chỉ viết C# và gắn các thành phần `MonoBehaviour` vào `GameObject`. Dự án còn chứa scene, prefab, hình ảnh, âm thanh, thiết lập vật lý, cấu hình build và những gói mở rộng. Nếu đặt mọi thứ lẫn lộn hoặc chỉ sao chép một phần dự án, nhóm có thể gặp lỗi mất tham chiếu prefab, thiếu package, khác cấu hình đầu ra hoặc phải nhập lại tài nguyên trên từng máy.

Sau bài học thuộc chương **Dự án và Editor**, bạn có thể:

- Phân biệt dữ liệu nguồn trong `Assets`, khai báo phụ thuộc trong `Packages` và thiết lập chung trong `ProjectSettings`.
- Tổ chức scene, prefab, script C#, vật liệu và tài nguyên thành các thư mục dễ tìm, dễ mở rộng.
- Cài đặt, cập nhật, kiểm tra package bằng Unity Package Manager; hiểu vai trò của `manifest.json` và `packages-lock.json`.
- Chia sẻ dự án qua Git hoặc hệ thống quản lý phiên bản khác mà vẫn giữ GUID, tham chiếu và cấu hình cần thiết.

Đường dẫn và tên menu có thể thay đổi nhẹ giữa các phiên bản Unity Editor; các nguyên tắc về dữ liệu nguồn, tham chiếu và quản lý phụ thuộc vẫn áp dụng.

## 2. Đọc đúng cấu trúc một dự án Unity

Giả sử tạo dự án `MiniRunner` bằng Unity Hub, tại thư mục gốc bạn thường gặp cấu trúc tương tự:

```text
MiniRunner/
├── Assets/
│   ├── Scenes/
│   ├── Scripts/
│   └── ...
├── Packages/
│   ├── manifest.json
│   └── packages-lock.json
├── ProjectSettings/
│   └── ProjectVersion.txt
├── UserSettings/
├── Library/
├── Temp/
└── Logs/
```

Một số thư mục chỉ xuất hiện sau khi Editor nhập tài nguyên, biên dịch hoặc chạy build. Trong cửa sổ **Project**, Unity trình bày tài nguyên từ `Assets` và những package có thể duyệt; cách hiển thị này không đồng nghĩa tất cả tệp đang nằm dưới `Assets` trên ổ đĩa.

| Đường dẫn | Chứa gì? | Cách quản lý |
| --- | --- | --- |
| `Assets/` | Scene, prefab, script, texture, model, audio, material và tài nguyên do dự án quản lý | Thường đưa vào quản lý phiên bản, cùng các tệp `.meta` |
| `Packages/` | Khai báo các package được sử dụng, kết quả phân giải phiên bản và package nhúng nếu có | Đưa `manifest.json`, `packages-lock.json` và mã nguồn package nhúng vào quản lý phiên bản |
| `ProjectSettings/` | Thiết lập chung của dự án: Player, Graphics, Physics, Quality, tag/layer, phiên bản Unity… | Đưa vào quản lý phiên bản để các thành viên dùng cùng cấu hình |
| `UserSettings/` | Bố cục, lựa chọn và trạng thái Editor riêng trên máy người dùng | Thường bỏ qua trong Git |
| `Library/` | Asset đã import, cache, assembly, dữ liệu Package Manager… do Unity tạo lại | Không commit; khi cần Unity sẽ tái tạo |
| `Temp/`, `Logs/`, `Obj/` | Dữ liệu tạm, nhật ký hoặc kết quả trung gian | Thường bỏ qua trong Git |
| `Build/` hoặc `Builds/` *(nếu có)* | Sản phẩm build do nhóm chọn vị trí lưu | Quản lý riêng theo quy trình phát hành; thường không commit vào kho mã nguồn |

**Điểm mấu chốt:** Khi cần chuyển dự án cho đồng đội, `Assets`, `Packages` và `ProjectSettings` là ba thư mục trọng tâm. Không nên chép riêng `Assets` rồi kỳ vọng các package và toàn bộ cấu hình của trò chơi sẽ tự khôi phục.

## 3. Tổ chức thư mục Assets theo chức năng

### 3.1. Cấu trúc đề xuất cho một trò chơi nhỏ

Một cách tổ chức dễ mở rộng là gom tài nguyên do nhóm tự tạo dưới một thư mục riêng, ví dụ `_Game`:

```text
Assets/
├── _Game/
│   ├── Scenes/
│   │   ├── Boot.unity
│   │   └── Level01.unity
│   ├── Scripts/
│   │   ├── Characters/
│   │   ├── Gameplay/
│   │   └── UI/
│   ├── Prefabs/
│   │   ├── Player.prefab
│   │   └── Enemies/
│   ├── Art/
│   │   ├── Sprites/
│   │   ├── Models/
│   │   └── Materials/
│   ├── Audio/
│   ├── Animations/
│   └── Settings/
└── ThirdParty/
```

Ví dụ trên là **quy ước của nhóm**, không phải cấu trúc mà Unity bắt buộc. Chọn tên rõ nghĩa và giữ nhất quán. Khi dự án lớn lên, bạn có thể nhóm theo tính năng (ví dụ `_Game/Features/Combat/` chứa script, prefab, VFX liên quan) thay vì tách toàn bộ tài nguyên theo loại. Điều quan trọng là mọi thành viên biết tìm và đặt tệp ở đâu.

Trong ví dụ này:

- `Scenes` lưu màn chơi hoặc scene khởi tạo. Scene được lưu thành tệp `.unity`.
- `Prefabs` lưu GameObject được đóng gói để tái sử dụng; thay đổi prefab gốc có thể ảnh hưởng các instance liên quan.
- `Scripts` lưu mã C# cho hành vi gameplay, xử lý UI hoặc hệ thống khác.
- `Art`, `Audio`, `Animations` lưu tài nguyên phục vụ hình ảnh, âm thanh và chuyển động.
- `Settings` có thể lưu các `ScriptableObject` cấu hình do trò chơi tạo; các thiết lập dự án cấp Editor vẫn nằm trong `ProjectSettings`.
- `ThirdParty` giúp phân biệt tài nguyên nhập trực tiếp vào `Assets` từ bên thứ ba với mã do nhóm tự viết.

### 3.2. Tên thư mục có ý nghĩa đặc biệt

Unity có những thư mục mang ý nghĩa kỹ thuật, không nên tạo theo thói quen nếu chưa cần:

| Thư mục | Đặc điểm |
| --- | --- |
| `Editor` (tại vị trí hợp lệ dưới `Assets`) | Dành cho script/công cụ chỉ chạy trong Unity Editor; mã Editor không thuộc mã runtime của player |
| `Resources` | Cho phép nạp tài nguyên bằng `Resources.Load`; tài nguyên trong Resources được Unity đưa vào build theo cơ chế riêng, nên cần kiểm soát dung lượng |
| `StreamingAssets` | Dành cho dữ liệu cần được chép vào build dưới dạng tệp gốc; cách truy cập phụ thuộc nền tảng |
| `Plugins` | Thường dùng để sắp xếp plugin và thư viện native/managed; kiểm tra Import Settings theo từng nền tảng |

Với một game nhỏ, bạn có thể bắt đầu bằng scene, prefab, script và tài nguyên cơ bản trước. Khi phát sinh nhu cầu nạp tài nguyên linh hoạt, tìm hiểu **Addressables** thay vì đặt mọi tài nguyên vào `Resources`.

### 3.3. Tệp .meta và GUID: nền tảng của tham chiếu

Unity tạo tệp `.meta` cho tài nguyên và cả nhiều thư mục. Tệp này lưu thông tin nhận dạng, đặc biệt là **GUID**, cùng các thông số import phù hợp. Tham chiếu từ scene, prefab hoặc material đến một asset thường dựa trên GUID (và thông tin định danh đối tượng con khi cần), chứ không chỉ dựa vào tên file.

Ví dụ:

```text
Assets/_Game/Prefabs/Player.prefab
Assets/_Game/Prefabs/Player.prefab.meta
Assets/_Game/Art/Sprites/hero.png
Assets/_Game/Art/Sprites/hero.png.meta
```

Khi đổi tên hoặc di chuyển `hero.png` **trong cửa sổ Project của Unity**, Editor sẽ cập nhật vị trí tài nguyên và giữ metadata phù hợp, giúp prefab tiếp tục trỏ đúng sprite. Nếu xóa `hero.png.meta` rồi để Unity tạo lại, GUID có thể thay đổi và prefab/scene có nguy cơ mất tham chiếu.

Nguyên tắc thực hành:

1. Di chuyển hoặc đổi tên tài nguyên bằng cửa sổ **Project** trong Unity khi có thể.
2. Nếu thao tác ngoài Editor, phải di chuyển/đổi tên tệp `.meta` tương ứng cùng asset; kiểm tra lại trong Editor.
3. Commit cả tệp nguồn và `.meta`, bao gồm metadata của thư mục.
4. Không tự sửa GUID để giải quyết lỗi thiếu tham chiếu, trừ khi có quy trình di trú được kiểm soát và đã sao lưu.

## 4. Quản lý Packages bằng Unity Package Manager

### 4.1. Package là gì và khác Assets ra sao?

**Unity Package Manager (UPM)** dùng để đưa thư viện, công cụ, hệ thống hoặc tập asset có cấu trúc package vào dự án, ví dụ Input System, Cinemachine hay các công cụ do nhóm tự phát triển. Package có thể đến từ Unity Registry, registry riêng, Git, tệp cục bộ hoặc thư mục nhúng.

Tài nguyên nằm trong `Assets` thường do dự án trực tiếp sở hữu và chỉnh sửa. Với package cài qua registry, nội dung thường được Unity tải và lưu trong cache (chẳng hạn `Library/PackageCache`); bạn không nên chỉnh sửa trực tiếp cache đó vì thay đổi có thể bị ghi đè. Một **embedded package** là thư mục package thực nằm dưới `Packages/<tên-package>/` và có thể sửa được theo quy trình phát triển package.

Đừng nhầm hai kiểu manifest:

- `Packages/manifest.json`: **project manifest**, cho biết dự án cần các package nào và cách tìm chúng.
- `package.json` ở gốc **một package**: **package manifest**, cho biết tên, phiên bản và thông tin của chính package đó.

### 4.2. Vai trò của manifest.json và packages-lock.json

`Packages/manifest.json` khai báo dependency trực tiếp. Ví dụ rút gọn sau minh họa cấu trúc JSON:

```json
{
  "dependencies": {
    "com.unity.inputsystem": "1.7.0"
  }
}
```

Phiên bản `1.7.0` trong ví dụ chỉ để minh họa cú pháp; với dự án thực, hãy để **Package Manager** chọn phiên bản phù hợp với bản Unity đang dùng và kiểm tra khả năng tương thích trước khi nâng cấp. Manifest thật của một dự án thường có nhiều dependency hơn. Một số dự án còn khai báo `scopedRegistries` để dùng registry riêng.

`Packages/packages-lock.json` lưu **kết quả phân giải dependency**, kể cả các dependency gián tiếp và phiên bản package mà Unity Package Manager đã chọn. Nhờ đó, việc phục hồi môi trường trên máy khác ổn định hơn. Package Manager quản lý tệp lock; thông thường bạn nên commit tệp này cùng manifest, tránh tự chỉnh sửa hoặc xóa chỉ để che lỗi dependency.

Luồng xử lý có thể hình dung như sau:

```mermaid
flowchart TD
    A["Mở dự án Unity"] --> B["Đọc Packages/manifest.json"]
    B --> C["Kiểm tra packages-lock.json và phân giải phụ thuộc"]
    C --> D["Dùng package đã cache hoặc tải từ nguồn cấu hình"]
    D --> E["Import và biên dịch các phần cần thiết"]
    E --> F["Game và công cụ sẵn sàng trong Editor"]
```

### 4.3. Quy trình thêm hoặc cập nhật một package

1. Trong Unity Editor, mở **Window > Package Management > Package Manager** ở các phiên bản Unity mới; một số phiên bản cũ đặt mục này trực tiếp dưới **Window > Package Manager**.
2. Chọn nguồn package phù hợp, chẳng hạn **Unity Registry**, rồi tìm đúng package.
3. Xem mô tả, yêu cầu phiên bản Unity, dependency và thay đổi có thể ảnh hưởng project.
4. Nhấn **Install** hoặc chọn phiên bản cụ thể rồi xác nhận. Để Unity hoàn thành tải, import và biên dịch.
5. Kiểm tra Console, thử tính năng liên quan, sau đó xem những thay đổi ở `Packages/manifest.json` và `Packages/packages-lock.json`.
6. Đưa cả hai tệp thay đổi vào cùng commit khi kết quả hoạt động đúng.

Đối với package nội bộ, việc thêm từ Git hoặc registry riêng cần URL, quyền truy cập và cấu hình xác thực phù hợp. Tránh đặt token, mật khẩu hoặc thông tin đăng nhập trực tiếp vào manifest đã commit.

**Lưu ý:** Nhập gói `.unitypackage` truyền thống từ Asset Store thường chép tài nguyên vào `Assets`. Nó không tự động trở thành một UPM package, nên cách nâng cấp và quản lý cũng khác.

## 5. Cấu hình dự án: Project Settings, Preferences và phiên bản Editor

### 5.1. Project Settings ảnh hưởng chung tới trò chơi

Mở **Edit > Project Settings** để cấu hình những mục áp dụng ở cấp dự án. Một số mục thường dùng:

| Nhóm thiết lập | Ví dụ cần kiểm tra | Ảnh hưởng |
| --- | --- | --- |
| **Player** | Tên sản phẩm, tên công ty, bundle/application identifier, màn hình, hướng xoay, tùy chọn scripting | Danh tính ứng dụng và hành vi của bản build |
| **Graphics / Quality** | Pipeline và mức chất lượng đồ họa | Cách Unity render và chất lượng trên các thiết bị |
| **Physics / Physics 2D** | Gravity, các ma trận layer collision, tham số vật lý | Chuyển động và va chạm |
| **Tags and Layers** | Tên tag, layer, thứ tự layer | Phân loại GameObject, camera culling và các bộ lọc gameplay |
| **Time** | Fixed timestep, giới hạn thời gian mô phỏng | Nhịp cập nhật vật lý và tính ổn định mô phỏng |
| **Input** | Chọn hệ thống input phù hợp, tùy cấu hình và phiên bản | Cách trò chơi nhận thao tác điều khiển |

Những lựa chọn này thường được lưu vào các tệp bên trong `ProjectSettings`, ví dụ `ProjectSettings.asset`, `TagManager.asset` hoặc `TimeManager.asset`. Khi một thành viên thay đổi Project Settings, Git có thể ghi nhận các tệp cấu hình tương ứng.

**Cấu hình build** còn phụ thuộc nền tảng đích. Trước khi build, kiểm tra danh sách scene, nền tảng đang chọn và Player Settings phù hợp. Unity 6 cung cấp **Build Profiles**; ở bản cũ, thao tác tương đương thường nằm trong **Build Settings**.

### 5.2. Preferences và UserSettings không thay thế Project Settings

- **Edit > Preferences** chủ yếu điều chỉnh môi trường làm việc cá nhân, như trình sửa mã mặc định hoặc giao diện Editor.
- `UserSettings` chứa một số trạng thái và tùy chọn cục bộ của người dùng, thông thường không cần chia sẻ cho cả đội.
- `ProjectSettings` định nghĩa hành vi chung của dự án và cần được quản lý phiên bản.

Ví dụ, hai lập trình viên có thể chọn IDE hoặc bố cục cửa sổ khác nhau nhưng vẫn cần dùng cùng tag `Enemy`, cùng gravity và cùng cấu hình player trong `ProjectSettings`.

### 5.3. Đồng bộ phiên bản Unity Editor

`ProjectSettings/ProjectVersion.txt` ghi phiên bản Unity Editor liên quan đến dự án. Khi một thành viên mở dự án bằng phiên bản khác, Unity có thể yêu cầu nâng cấp, import lại asset hoặc thay đổi định dạng dữ liệu. Trước khi nâng cấp cả nhóm nên:

1. Thống nhất phiên bản Editor trong Unity Hub và kiểm tra `ProjectVersion.txt`.
2. Tạo nhánh hoặc điểm phục hồi có thể quay lại.
3. Đọc thông tin tương thích của package, render pipeline và plugin đang sử dụng.
4. Thử mở scene, biên dịch script, chạy Play Mode và tạo build trên nền tảng mục tiêu.
5. Review những tệp `Packages`, `ProjectSettings` và asset nào đã thay đổi sau nâng cấp.

Không nên thay mỗi dòng phiên bản trong `ProjectVersion.txt` để “nâng cấp” dự án; việc chuyển phiên bản phải được Unity Editor thực hiện và kiểm tra đầy đủ.

## 6. Quản lý phiên bản: lưu đúng những gì cần tái tạo

Khi dùng Git, một cấu hình `.gitignore` tối giản ở **thư mục gốc dự án Unity** có thể như sau:

```gitignore
[Ll]ibrary/
[Tt]emp/
[Oo]bj/
[Ll]ogs/
[Uu]ser[Ss]ettings/
[Bb]uild/
[Bb]uilds/
.vs/
.idea/
```

Mẫu này tập trung vào thư mục cache, tạm và kết quả build; tùy công cụ IDE, nền tảng và cách đặt dự án, bạn có thể mở rộng bằng mẫu `.gitignore` dành riêng cho Unity. Không thêm quy tắc bỏ qua toàn bộ `*.meta` hoặc toàn bộ `Packages`.

Tại **thư mục gốc Unity project**, kiểm tra những nội dung quan trọng trước khi commit:

```bash
git status
git add Assets Packages ProjectSettings .gitignore
git status
git commit -m "Set up Unity project assets, packages and settings"
```

Lệnh trên giả định bạn đã khởi tạo kho Git và tạo `.gitignore`. Nếu các lệnh Git được chạy từ thư mục cha của project, hãy chỉnh đường dẫn cho phù hợp.

Khi clone dự án trên máy khác, mở **thư mục gốc** bằng Unity Hub, dùng phiên bản Editor tương thích và để Unity tái tạo `Library`. Việc import ban đầu có thể lâu vì Unity cần nhập lại texture, model, shader và biên dịch mã nguồn. Không xem việc thiếu `Library` trong kho Git là mất dữ liệu.

Với texture, model, audio hoặc tệp nhị phân lớn, nhóm có thể dùng **Git LFS** hay công cụ quản lý phiên bản phù hợp. Dù chọn công cụ nào, vẫn phải giữ asset cùng metadata của nó.

## 7. Thực hành: chuẩn bị dự án MiniRunner để đồng đội mở được

**Bối cảnh:** Nhóm hai người làm game điều khiển nhân vật tránh chướng ngại vật. Người thứ nhất cần tạo cấu trúc rõ ràng và gửi dự án để người thứ hai có thể mở, sửa scene và build.

Thực hiện trên một dự án Unity thử nghiệm:

1. **Tạo dự án:** Trong Unity Hub, tạo dự án `MiniRunner`; ghi nhận chính xác phiên bản Editor được chọn.
2. **Sắp xếp Assets:** Trong cửa sổ Project, tạo `Assets/_Game/Scenes`, `Scripts`, `Prefabs`, `Art` và `Audio`. Tạo scene `Level01.unity` trong `Scenes`.
3. **Tạo prefab:** Tạo một GameObject `Player` (có thể là Capsule hoặc Sprite), thêm Collider nếu phù hợp, kéo đối tượng từ Hierarchy vào `Assets/_Game/Prefabs` để tạo `Player.prefab`. Mở lại prefab để chắc chắn asset được lưu.
4. **Kiểm tra .meta:** Dùng trình quản lý tệp của hệ điều hành xem `Level01.unity.meta` và `Player.prefab.meta`; giữ nguyên các tệp này.
5. **Thử Package Manager:** Mở Package Manager, xem các package đang cài. Nếu bài thử nghiệm cần hệ thống input mới, cài **Input System** phiên bản tương thích và xử lý hướng dẫn cấu hình đi kèm. Ghi nhận thay đổi trong `manifest.json` và `packages-lock.json`.
6. **Thiết lập project:** Đặt Product Name thành `MiniRunner` trong Player Settings; kiểm tra gravity và những tag/layer cần thiết. Thêm `Level01` vào danh sách scene của cấu hình build phù hợp phiên bản Unity.
7. **Chuẩn bị chia sẻ:** Tạo `.gitignore`, commit `Assets`, `Packages`, `ProjectSettings` và thử mở dự án từ một thư mục clone mới bằng đúng phiên bản Unity Editor.

**Tiêu chí hoàn thành:**

- Scene `Level01` mở được; prefab `Player` xuất hiện, các tham chiếu không bị báo missing.
- Các tệp `.meta` được lưu cùng asset và metadata của thư mục; không có thay đổi GUID không chủ đích.
- Package Manager phân giải thành công, Console không có lỗi liên quan package hay biên dịch.
- `ProjectVersion.txt` và các cấu hình chung được chia sẻ; những cache như `Library` không nằm trong commit.
- Người thứ hai có thể import lại dự án, vào Play Mode và kiểm tra luồng build đã cấu hình.

## 8. Sự cố thường gặp và cách tìm nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Prefab mất texture hoặc scene báo **Missing (Mono Script)** | Asset/script được chuyển thiếu `.meta`, xóa GUID cũ, hoặc script biên dịch lỗi | Kiểm tra Console và lịch sử Git; khôi phục tệp asset + `.meta` đúng cặp, sau đó kiểm tra lại tham chiếu |
| Đồng đội mở project nhưng không có API của package | Thiếu dependency trong `manifest.json`, package chưa tải được hoặc dùng phiên bản không tương thích | So sánh manifest/lock, kiểm tra Package Manager, khả năng kết nối và phiên bản Editor |
| Dự án rất nặng khi đẩy lên Git | Đã commit `Library`, `Temp` hay đầu ra build | Kiểm tra `git status` và chính sách ignore; loại cache khỏi danh sách theo dõi bằng quy trình Git an toàn, giữ nguồn trong `Assets` |
| Gameplay khác nhau giữa hai máy | Khác `ProjectSettings`, tag/layer, package hoặc phiên bản Editor | So sánh commit, `ProjectVersion.txt`, thiết lập Player/Physics/Quality và dependency |
| Sửa mã package nhưng đóng/mở Unity bị mất | Sửa trực tiếp trong `Library/PackageCache` | Chuyển sang nguồn package có thể chỉnh sửa (ví dụ embedded package) và quản lý thay đổi theo quy trình của nhóm |
| Build chạy nhưng không thấy màn chơi mong muốn | Scene chưa nằm trong danh sách scene của cấu hình build hoặc thứ tự scene sai | Kiểm tra Build Profiles/Build Settings và scene khởi động |

Nếu một dự án không mở được, hãy đọc thông báo lỗi cụ thể từ **Console** hoặc log trước khi xóa cache. Việc tái tạo `Library` đôi khi khắc phục cache hỏng, nhưng không khôi phục asset, `.meta`, package bị thiếu hay cấu hình nguồn đã mất.

## 9. Nguyên tắc ghi nhớ khi làm dự án Unity

**Assets chứa nội dung trò chơi và metadata tham chiếu; Packages mô tả những phần mở rộng cần tải; ProjectSettings lưu cách dự án vận hành.** Giữ đồng bộ cả ba để dự án có thể được mở lại và phát triển ổn định trên nhiều máy. Thao tác di chuyển bằng Unity Editor, kiểm tra thay đổi package và lưu đúng phiên bản Unity sẽ tiết kiệm nhiều thời gian khắc phục lỗi hơn việc xử lý từng scene hoặc prefab sau khi tham chiếu đã hỏng.

### Tài liệu Unity chính thức để tra cứu thêm

- [Default project directories — Unity 6.3](https://docs.unity.com/en-us/engine/6000.3/manual/get-started/project-configuration/default-directories).
- [Project manifest file — Unity 6.3](https://docs.unity.com/en-us/engine/6000.3/manual/packages-list/managing-packages-manifest/upm-manifest-prj).
- [Lock files — Unity Editor](https://docs.unity.com/en-us/engine/6000.5/manual/packages-list/dependencies-lp/upm-conflicts-auto).
- [Introduction to importing assets — Unity 6.3](https://docs.unity.com/en-us/engine/6000.3/manual/assets-and-media/import-assets/importing-assets).
- [Package Manager window reference — Unity 6.3](https://docs.unity.com/en-us/engine/6000.3/manual/packages-list/upm-ui-window/upm-ui).
