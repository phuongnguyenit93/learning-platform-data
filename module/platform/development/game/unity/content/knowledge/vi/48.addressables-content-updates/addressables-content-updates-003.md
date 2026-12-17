# Thay một tài nguyên và kiểm tra các nhóm bị ảnh hưởng bằng Check for Content Update Restrictions trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, một trò chơi Unity dùng scene, GameObject, prefab, C# và `MonoBehaviour`, vật lý, hình ảnh, âm thanh cùng những tài nguyên phải tải và quản lý trên thiết bị đích. Sau khi game đã được phát hành, nhóm có thể chỉ muốn thay một icon, texture, âm thanh hoặc prefab. Vấn đề là **một file thay đổi không đồng nghĩa chỉ một bundle bị ảnh hưởng**, và một bản build Addressables thông thường không tự động cập nhật nội dung cho Player đã cài.

Bài thuộc chương **Cập nhật Addressables**, tập trung đúng nhiệm vụ: **“Thay một tài nguyên và kiểm tra các nhóm bị ảnh hưởng bằng Check for Content Update Restrictions”**. Ta sẽ thay một icon vật phẩm trong project minh họa, dùng dữ liệu trạng thái của **bản phát hành gốc**, chạy công cụ kiểm tra hạn chế cập nhật, đọc các thay đổi nhóm và bundle, sau đó xây dựng kế hoạch kiểm thử bản cập nhật từ xa.

Sau bài, bạn có thể:

1. Phân biệt **Player build**, **Addressables content build**, **remote catalog**, **AssetBundles**, **content-state file** và **runtime cache**.
2. Giải thích thiết lập **Cannot Change Post Release** và **Can Change Post Release** ảnh hưởng thế nào đến cách đóng gói bản cập nhật.
3. Chuẩn bị và lưu đúng `addressables_content_state.bin` của **bản đã phát hành** cho từng build target.
4. Thay một tài nguyên mà vẫn giữ **GUID, address/key và importer settings** phù hợp.
5. Chạy **Check for Content Update Restrictions** với đúng baseline, xác định nhóm/tài nguyên bị chuyển hoặc chịu ảnh hưởng.
6. Phân biệt **changed assets**, **changed dependencies**, **bundle layout changes** và những thay đổi do cấu hình build.
7. Dùng quy trình **Update a Previous Build** thay vì vô tình tạo full content build không tương thích với Player cũ.
8. Đưa bundles lên máy chủ **trước khi công bố catalog mới**, kiểm tra cache, CDN và đường rollback.
9. Viết ví dụ C# kiểm tra cập nhật catalog có điều khiển và tải lại icon qua Addressables.
10. Ước tính chi phí tải xuống, thiết lập ma trận QA và xác định khi nào phải phát hành **Player mới** thay vì chỉ cập nhật nội dung.

**Lưu ý phiên bản:** tên nút/menu, cấu trúc nhóm, vị trí `addressables_content_state.bin`, tùy chọn kiểm tra và chữ ký API thay đổi theo phiên bản Unity Editor, Addressables package và build script. Bài mô tả workflow của **Unity Addressables Content Update** thường gặp trong các phiên bản Addressables 1.x, không cam kết từng nhãn UI hay đoạn C# biên dịch nguyên vẹn ở mọi phiên bản. Hãy đối chiếu package thực tế trước khi áp dụng cho production.

## 1. Vì sao thay một icon phải kiểm tra nhiều nhóm?

Giả sử bản game **1.0.0** đã phát hành một menu với các icon vật phẩm. Bạn phát hiện icon bình hồi máu bị sai màu. File cần thay chỉ là:

```text
Assets/Game/UI/Icons/Potion_Health.png
```

Nhưng icon có thể thuộc một Addressables group chứa nhiều sprites, cùng dùng một TMP font asset hoặc UI material, được đóng thành một hoặc nhiều AssetBundles. Nếu nhóm này đã được đóng gói trong **bản Player cũ**, thay file source trên máy developer **không thể sửa bytes đã cài trong máy người chơi**.

Một bản cập nhật từ xa cần giải được ba câu hỏi khác nhau:

- **Phát hiện:** file nào thay đổi so với nội dung đã phát hành?
- **Đóng gói:** bundle và nhóm nào phải được tạo mới, và nội dung cũ nào cần được giữ nguyên?
- **Phân phối:** Player cũ sẽ đọc catalog mới và tải đúng bundle theo key như thế nào?

**Check for Content Update Restrictions** chủ yếu phục vụ bước **phát hiện và tổ chức lại nội dung theo hạn chế cập nhật**, không phải một nút “xuất bản hotfix lên CDN”. Việc build, tải lên máy chủ và kiểm thử vẫn là các bước riêng.

## 2. Mô hình các lớp dữ liệu trong Addressables

```mermaid
flowchart TD
    A["Unity project: Assets + .meta + Addressables settings"] --> B["Full content build v1"]
    B --> C["Player v1: local content + settings"]
    B --> D["Remote catalog v1 + bundles v1"]
    B --> E["Baseline content-state file"]
    F["Sửa Potion_Health.png"] --> G["Check for Content Update Restrictions"]
    E --> G
    G --> H["Review groups + dependency impact"]
    H --> I["Update a Previous Build"]
    E --> I
    I --> J["New remote bundles + catalog v2"]
    J --> K["Upload bundles first, catalog last"]
    K --> L["Installed Player v1 checks catalog"]
    L --> M["Load sprite via stable Addressables key"]
```

### Các thành phần không thể dùng thay nhau

| Thành phần | Chức năng | Có thay Player executable không? |
| --- | --- | --- |
| **Player build** | Unity runtime, assemblies/native code, local data và cấu hình Addressables tích hợp | **Có** khi bạn phát hành bản ứng dụng mới |
| **Local AssetBundles** | Dữ liệu được phân phối cùng Player hoặc theo packaging cục bộ | Thường **không thể thay tại chỗ** cho Player đã cài |
| **Remote AssetBundles** | Dữ liệu được host và tải theo catalog/URL | Có thể phát hành bundle mới nếu workflow đã thiết kế đúng |
| **Catalog** | Ánh xạ address/key, locations và dependencies tới bundles | Có thể cập nhật từ xa nếu Player được cấu hình hỗ trợ |
| **Catalog hash / metadata** | Giúp client xác định catalog có bản cập nhật theo cấu hình | Không phải bundle hoặc save của người chơi |
| **Content-state file** | Tham chiếu trạng thái của content build đã phát hành để xác định nội dung thay đổi | Không được coi là runtime catalog cho người chơi |
| **Runtime cache** | Lưu bundle đã tải trên máy client tùy provider/platform | Không phải nguồn chân lý của phiên bản mới |

Một bản sửa **code C#, native plugin, Player Settings, scripting backend hoặc scene/local content được đóng trực tiếp vào ứng dụng** không trở thành “remote content update” chỉ vì có sử dụng Addressables ở nơi khác.

## 3. Dự án minh họa và giả định

Ta dùng một project có UI prefab, vật phẩm và biểu tượng:

```text
Assets/Game/
  Scenes/
    00_Bootstrap.unity
    10_MainMenu.unity
    20_Gameplay.unity
  UI/
    Icons/
      Potion_Health.png
      Potion_Mana.png
      Coin.png
    Prefabs/
      InventoryPanel.prefab
    Materials/
      IconUiMaterial.mat
  Characters/
    Hero.prefab
  Config/
    ItemDefinitions.asset
```

Các nhóm Addressables trong ví dụ:

| Nhóm | Nội dung điển hình | Restriction giả định | Build/Load path |
| --- | --- | --- | --- |
| `UI_Stable` | Icon và UI assets đã phát hành, cần giữ bundle cũ | **Cannot Change Post Release** | Remote |
| `UI_Frequent` | Nội dung UI dự định thay thường xuyên | **Can Change Post Release** | Remote |
| `Gameplay_Stable` | Prefabs hoặc configs dùng chung đã ổn định | **Cannot Change Post Release** | Remote |
| `Shared_Art` | Materials/textures phụ thuộc dùng chung | Cần đánh giá theo vòng đời riêng | Remote hoặc local đã được cân nhắc |
| `BuiltIn_Local` | Nội dung bắt buộc có sẵn từ Player | Không dùng đường update từ xa tùy tiện | Local |

Các tên group chỉ là **mẫu đặt tên**, không phải Addressables tự sinh đúng như vậy. Cần kiểm tra **Bundle Mode**, schema, Build Path/Load Path và group restriction của project thật; chỉ nhìn tên group chưa đủ chứng minh nơi dữ liệu được đóng gói.

### Tình huống thay đổi duy nhất

- Bản đã phát hành: icon `Potion_Health.png` có màu đỏ sai theo guideline.
- Bản sửa: thay pixel màu nhưng **giữ chức năng, địa chỉ `ui/potion-health` và GUID**.
- Không sửa `InventoryPanel.prefab`, `ItemDefinitions.asset` hoặc code.
- Không đổi kích thước sprite/slicing nếu không cần.
- Mục tiêu: Player 1.0.0 cũ **tải được icon mới** qua cập nhật catalog mà không phải cài executable mới.
- Ràng buộc: kiểm tra mọi thay đổi phụ thuộc và bundle thật trước khi công bố.

**Đây là giả định có thể thực hiện khi nội dung ban đầu đã đi theo đường remote Addressables tương thích.** Nếu icon vốn bị đóng trực tiếp vào scene trong Player hoặc không có đường cập nhật catalog, cần thay kiến trúc hoặc phát hành Player mới.

## 4. Content Update Restrictions nghĩa là gì?

Trong workflow Addressables dùng thiết lập **Content Update Restriction** trên nhóm, hai lựa chọn truyền thống là:

| Restriction | Ý nghĩa vận hành | Khi sửa asset sau phát hành |
| --- | --- | --- |
| **Cannot Change Post Release** | Giữ nguyên các bundle đã phát hành theo chính sách nhóm; tối ưu để bundle cũ không bị viết lại | Công cụ kiểm tra có thể **tách/chuyển những entry đã thay đổi sang nhóm cập nhật mới**, thường để build remote mới |
| **Can Change Post Release** | Nhóm được phép tạo lại bundles khi content update | Những bundles liên quan có thể được build lại theo layout, kéo theo việc client tải lại các bundle mới |

Điểm cần hiểu: **Cannot Change Post Release không có nghĩa cấm thay nội dung vĩnh viễn.** Nó nói rằng trong một content update tương thích với bản cũ, **không nên thay bytes của bundle đã phát hành** theo kiểu làm mất khả năng tái sử dụng cache. Khi entry bị sửa, workflow có thể đưa entry đó vào nhóm/bundle cập nhật riêng, để những entry không đổi vẫn nằm trong các bundle cũ.

Ngược lại, **Can Change Post Release không đảm bảo chỉ file sửa bị tải xuống**: nếu group Bundle Mode đóng nhiều assets chung một bundle, thay một icon có thể yêu cầu người chơi tải **cả bundle mới**.

### Tránh ba cách hiểu sai

1. **Restriction không tự áp dụng cho mọi asset trong `Assets`.** Nó tác động trong cấu hình Addressables và các group được kiểm tra.
2. **Restriction không thay đổi runtime code.** Nếu script/serialized data mới không tương thích Player 1.0.0, catalog mới không thể sửa được C# đã đóng gói.
3. **Restriction không tự quản lý CDN.** Nếu bundle cũ bị xóa khỏi máy chủ hoặc catalog mới được phát trước khi bundle mới có mặt, client vẫn có thể lỗi.

Với các phiên bản có cách tổ chức schema/đặt tên policy khác, hãy đọc **ý nghĩa tương đương** từ package hiện đang dùng, không suy theo tên một checkbox từ tutorial cũ.

## 5. Baseline content-state là điều kiện tiên quyết

Công cụ cần biết **bản nào đã được người chơi cài**. Một file rất quan trọng là:

```text
addressables_content_state.bin
```

Đây là dữ liệu do quy trình Addressables build tạo/duy trì để mô tả trạng thái nội dung của **lần full build liên quan**, phục vụ kiểm tra content updates. Vị trí mặc định có thể phụ thuộc phiên bản và build target; trong nhiều workflow 1.x nó nằm ở cấu trúc dưới `Assets/AddressableAssetsData/<Platform>/`, nhưng bạn phải **xác định đúng path mà Editor/package đã tạo**.

### Tại sao phải lưu trữ cẩn thận?

Một nội dung đã phát hành ngày D0 cần được so với baseline D0. Nếu bạn làm **New Build** vào ngày D1 rồi ghi đè file content-state gốc, kiểm tra của D2 có thể dùng **sai baseline**, dẫn tới bundle layout không tương thích hoặc che giấu những thay đổi.

Nên lưu trong artifact storage do release/CI quản lý:

```text
release-manifests/
  game-1.0.0/
    Android/
      addressables_content_state.bin
      build-manifest.json
    Windows/
      addressables_content_state.bin
      build-manifest.json
    iOS/
      addressables_content_state.bin
      build-manifest.json
```

Đây là **sơ đồ lưu trữ đề xuất**, không phải đường dẫn mà Addressables bắt buộc tạo. Không đổi tên hay chỉnh sửa **nội dung bytes** của state file. Có thể dùng thư mục/version prefix bên ngoài để phân biệt.

### Mỗi target là một baseline riêng

Android, Windows, iOS có thể dùng texture compression, shader variants, bundle layouts và build paths khác nhau. **Không dùng content-state file của Android để cập nhật Windows** nếu không có workflow chính thức hỗ trợ và xác minh tính tương thích.

Cần lưu cùng nhau:

- Unity Editor version và Addressables package version.
- Target/platform và build profile.
- Player build ID/source revision.
- Content revision/baseline ID.
- File `addressables_content_state.bin` đúng build.
- Catalog hash và bundle manifest đầu ra.
- Profile IDs/build/load paths có ý nghĩa.
- Lịch sử các lần content update/nhóm mới đã tạo.

**File state không phải bí mật mặc định, nhưng là artifact có tính toàn vẹn cao**: mất hoặc dùng nhầm nó là rủi ro phát hành nghiêm trọng.

## 6. Chuẩn bị bản phát hành gốc trước khi sửa icon

Để hiểu đúng công cụ, bài lab cần một lần **full content build** và một baseline đáng tin. Không bắt đầu bằng việc sửa icon trên một project chưa từng có build state.

### Bước 1 — Cấu hình nhóm

Trong **Addressables Groups**:

1. Đảm bảo icon `Potion_Health.png` có một **Addressables entry** với address/key rõ, ví dụ `ui/potion-health`.
2. Đặt nhóm `UI_Stable` có policy **Cannot Change Post Release** theo API/UI phiên bản.
3. Xác định Build Path và Load Path cho nội dung cần cập nhật **từ xa**; không nhầm Local với Remote.
4. Quyết định **Bundle Mode**: pack together, pack separately hoặc theo labels nếu package hỗ trợ; ghi lý do.
5. Kiểm tra các phụ thuộc: sprite texture, UI material, prefab UI, font/sprite atlas.
6. Kiểm tra không có asset được đưa vào cả built-in Player và remote bundle một cách không cần thiết.
7. Nếu có content dùng chung, xác định group/ownership rõ để tránh dependency duplication.

### Bước 2 — Bật remote catalog nếu workflow cần

Trong **Addressables Settings**, cấu hình tạo/tra cứu **remote catalog** tương thích với Player đang xây. Một Player chỉ biết catalog tích hợp mà không có đường kiểm tra/cập nhật catalog từ xa **không thể tự nhiên nhận catalog mới** sau phát hành.

Xác minh:

- Remote catalog build/load path được cấu hình hợp lệ.
- Remote URL/hosting hoạt động theo môi trường beta/staging/production.
- Không hardcode server secret vào Unity Player.
- Catalog/bundle có thể tải qua HTTPS với content type và cache headers phù hợp.
- Khi dùng profile variables, giá trị build và load path ở **đúng profile**.
- Có kế hoạch versioning và quyền công bố content.

### Bước 3 — Build full content, giữ state

Chạy một **New Build/Default Build Script** hoặc workflow full Addressables build đúng package. Tạo Player nếu pipeline phát hành cần, sau đó:

1. Lưu bản sao **content-state của chính release này**.
2. Lưu manifest/catalog/bundle hashes đã build.
3. Đưa remote bundles/catalog lên môi trường QA/host thử nghiệm.
4. Cài Player được build với catalog/config đó.
5. Mở game, tải icon bằng key để chứng minh nó có mặt.
6. Ghi build ID, platform, app version và đường kiểm thử.

Không đánh dấu D0 là “baseline phát hành” chỉ vì nút Build trả thành công; phải có **Player/remote content nhất quán** và bằng chứng chạy được.

## 7. Thay đúng một tài nguyên và bảo toàn danh tính asset

Đây là thao tác nội dung cốt lõi của bài.

### Trước khi sửa

Ghi lại:

```text
Asset path: Assets/Game/UI/Icons/Potion_Health.png
Address:    ui/potion-health
Group:      UI_Stable
Platform:   Android (bài lab lần 1)
Baseline:   game-1.0.0 / content-R1
GUID:       giữ theo .meta gốc
```

`GUID` không được ghi dưới dạng một chuỗi cố định trong tài liệu mẫu vì mỗi dự án có GUID riêng.

### Thao tác

1. Sao lưu bản gốc trong source control/branch; kiểm tra branch đang dùng đúng baseline D0.
2. Thay **nội dung hình ảnh** theo yêu cầu thiết kế; ưu tiên giữ kích thước, Sprite Mode, slicing/pivot và material compatibility nếu chỉ đổi màu.
3. Giữ nguyên file path và **`Potion_Health.png.meta`** khi không có lý do phải đổi importer.
4. Không xóa `.meta` để ép Unity import lại: GUID mới có thể làm mất reference từ prefab/UI.
5. Giữ nguyên Addressables key `ui/potion-health`.
6. Không chỉnh các asset khác hoặc group schema cùng lúc nếu muốn đo tác động của **một** tài nguyên.
7. Chờ Unity reimport và xem icon hiển thị đúng trong Inspector/Prefab Mode.
8. Kiểm tra `git diff`/source-control change list để chứng minh thay đổi có chủ đích.
9. Chụp bằng chứng trước/sau trong môi trường QA, không dùng ảnh như bằng chứng duy nhất cho content update.

### Tại sao không đổi tên cùng lúc?

Nếu vừa thay ảnh vừa đổi address thành `ui/health-potion`, code Player 1.0.0 có thể vẫn gọi `ui/potion-health` và thất bại. Một lần update nên đổi **ít bề mặt nhất có thể**. Nếu bắt buộc đổi key, cần chiến lược alias/compatibility với những Player đã phát hành.

## 8. Chạy Check for Content Update Restrictions

Đây là điểm trọng tâm của bài. Tên lệnh thường xuất hiện trong **Addressables Groups** qua menu **Tools > Check for Content Update Restrictions** hoặc vị trí tương đương tùy package. Không nhầm lệnh này với thao tác **Build > Update a Previous Build**.

### Trình tự thực hiện

1. Mở Unity Editor/Addressables Groups ở đúng **build target** (ví dụ Android).
2. Kiểm tra lại group `UI_Stable` đang dùng restriction **Cannot Change Post Release**.
3. Xác nhận source chỉ sửa icon `Potion_Health.png` và các thay đổi bắt buộc của nó.
4. Chọn lệnh **Check for Content Update Restrictions**.
5. Khi được yêu cầu, **chọn chính xác `addressables_content_state.bin` của bản 1.0.0 Android đã phát hành**, không chọn file state phát sinh từ một New Build vừa chạy.
6. Đọc thông báo/đầu ra kiểm tra; xác định entries nào bị coi là changed và nhóm nào chịu tác động.
7. Nếu tool tạo/move entries sang nhóm cập nhật mới, kiểm tra **group mới, entries, labels, schema, Build/Load paths, Bundling options**.
8. Kiểm tra `UI_Stable` còn các entry không đổi và không bị tái định nghĩa tùy tiện.
9. Xem các nhóm phụ thuộc/được đổi nếu có; đừng mặc định chỉ có một icon mới được đóng gói.
10. Chỉ tiếp tục bước content-update build sau khi **review sự khác biệt** và xác định đúng nguồn thay đổi.

### Kết quả dự kiến đối với ví dụ

Nếu icon nằm trong nhóm **Cannot Change Post Release**, công cụ có thể tạo một **content update group** cho entry đã đổi và để các bundle đã phát hành của những entry còn lại giữ nguyên. **Tên và số nhóm mới do package/build workflow quyết định**, không nên hardcode là `UI_Stable_Update_01` trừ khi đó đúng là tên được tạo trong dự án.

Mô hình quan sát có thể như sau:

```text
Trước Check:
  UI_Stable (Cannot Change Post Release)
    Potion_Health.png        [CHANGED]
    Potion_Mana.png          [UNCHANGED]
    Coin.png                 [UNCHANGED]

Sau Check (mô hình minh họa):
  UI_Stable
    Potion_Mana.png          [UNCHANGED]
    Coin.png                 [UNCHANGED]

  <New Content Update Group>
    Potion_Health.png        [CHANGED]
```

**Đừng coi sơ đồ là output bắt buộc.** Phân tích phụ thuộc, kiểu group, bản Addressables và schema thực có thể khiến việc tách/move khác đi. Có trường hợp công cụ không tìm thấy thay đổi vì baseline sai, vì entry không nằm trong nhóm được kiểm tra, hoặc vì assets/dependencies được xử lý theo đường khác.

### Tool không làm những việc nào?

- **Không tự upload** catalog/bundles lên CDN.
- **Không thay code Player cũ**.
- **Không chứng minh** ảnh mới thực sự render trên Android/Windows/WebGL.
- **Không sửa mọi dependency duplication** hay import settings sai.
- **Không phát hiện mọi lỗi gameplay ngữ nghĩa** do thay prefab/config.
- **Không tự bảo đảm rollback** nếu bản cập nhật mới đã đến client.
- **Không thay thế Build Layout/Analyze/Player QA**.
- **Không thay thế việc lưu baseline content-state** trước các lần build tiếp theo.

## 9. Nhìn vào “nhóm bị ảnh hưởng” theo ba lớp

Cụm “group nào bị ảnh hưởng” có ít nhất **ba nghĩa**; cần ghi riêng để không báo sai kết quả.

| Lớp | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Source/entry** | Addressables entries nào có nội dung/setting khác baseline? | Source diff, tool output và GUID/address |
| **Group/configuration** | Entry nào bị move, group nào đổi schema/policy, group mới nào được tạo? | Groups window trước/sau, VCS diff |
| **Bundle/dependency** | Bundle nào được build mới, bundle nào giữ nguyên, những dependency nào bị kéo vào? | Build Layout Report/Analyze, bundle hashes và catalogs |

### Ví dụ về ảnh hưởng gián tiếp

`InventoryPanel.prefab` tham chiếu tới sprite icon mới. Nếu prefab vẫn giữ nguyên serialized reference tới **cùng GUID**, prefab source có thể không đổi. Tuy nhiên khi công cụ tạo bundle cập nhật mới cho sprite, catalog/bundle dependency có thể thay đổi.

Mô hình:

```mermaid
flowchart LR
    A["InventoryPanel.prefab"] --> B["Potion_Health.png (GUID giữ nguyên)"]
    A --> C["UI Material"]
    B --> D["Sprite/Texture import settings"]
    C --> E["Shared shader"]
    D --> F["AssetBundle mới có thể phát sinh"]
    E --> F
```

Tác động thực phụ thuộc bundle mode, packing, dependency graph và trạng thái build. **Đừng kết luận một asset được tham chiếu thì chắc chắn mọi bundle phụ thuộc của nó đều phải tải lại**: cần xem Build Layout và catalog sau build.

### Phân biệt dependency closure và dữ liệu tải thực tế

- **Dependency closure**: tất cả assets/bundles mà hệ thống cần để resolve một load key.
- **Changed bundles**: bundle có hash/version mới sau content update.
- **Downloaded bundles**: những bundle client thực sự tải trong session đó, phụ thuộc cache, phiên bản catalog, preload và việc người chơi có dùng nội dung hay không.
- **Peak memory**: lượng RAM/VRAM khi tải/giữ nội dung, không bằng dung lượng bundle trên CDN.

Một nhóm bị tác động trong **Build Layout** không nhất thiết làm toàn bộ người chơi tải lại tất cả nội dung ngay khi mở game.

## 10. Kiểm tra nhóm và phụ thuộc trước khi build update

Sau khi chạy Check, làm **review thủ công có kiểm chứng**.

### Checklist kỹ thuật

1. **Entry list:** Icon thay đổi có tồn tại trong nhóm update mới không? Có asset khác bị move bất ngờ không?
2. **GUID:** entry update vẫn trỏ tới cùng asset và không có duplicate GUID không?
3. **Address:** `ui/potion-health` có còn resolve đúng không?
4. **Labels:** Có bị thay đổi label được dùng bởi code/preload/DownloadDependenciesAsync không?
5. **Build path:** bundle update thuộc remote build path đúng environment không?
6. **Load path:** URL đúng HTTPS host/CDN, không phải path local của người phát triển?
7. **Bundle mode:** grouping/packing làm bundle update to không? Có phải tải lại font/material lớn không?
8. **Shared dependencies:** material/atlas/shader có bị đưa trùng vào nhiều bundles không?
9. **Group restrictions:** group cũ vẫn có restriction đúng với baseline? Group mới có policy hợp lý cho các lần update tiếp theo?
10. **Platform:** import texture (ASTC/ETC2 cho Android tùy yêu cầu), sprite mode và atlas packing đúng target?
11. **Content state:** file baseline được chọn là bản thật, có hash/manifest và không bị thay bởi New Build?
12. **Compatibility:** bản Player đã phát hành có biết key, type và serialization mà content mới yêu cầu?

### Những công cụ hỗ trợ

- **Addressables Groups window:** xem entries, groups, labels, schema.
- **Check for Content Update Restrictions:** đối chiếu baseline và tổ chức nội dung theo hạn chế.
- **Analyze tools:** các quy tắc tìm dependencies trùng nếu package cung cấp (ví dụ kiểm tra duplicate bundle dependencies).
- **Build Layout Report:** đối chiếu bundle packing, asset/dependency và kích thước theo phiên bản.
- **VCS diff:** thấy metadata/Group asset nào bị sửa ngoài chủ đích.
- **Player/network logs:** thấy client tải key/bundle nào và có lỗi tải không.

**Analyze rule phát hiện bundle duplication không đồng nghĩa Check for Content Update Restrictions.** Cái thứ nhất tập trung bố trí phụ thuộc, cái thứ hai tập trung chính sách cập nhật so với baseline.

## 11. Build đúng kiểu: Update a Previous Build

Sau khi tool kiểm tra và nhóm update được review, thực hiện **content update build** cho bản đã phát hành, thường qua lệnh **Build > Update a Previous Build** trong Addressables Groups (vị trí/nút tùy phiên bản).

### Trình tự an toàn

1. Chốt changeset và giữ một bản copy riêng của **baseline state**.
2. Bảo đảm Editor đang ở **đúng build target và Addressables profile**.
3. Chọn **Update a Previous Build**, không phải full **New Build** nếu mục tiêu là giữ Player cũ.
4. Khi tool hỏi, chọn `addressables_content_state.bin` gốc của bản 1.0.0 **cùng target**.
5. Đợi content build và kiểm tra lỗi/warnings.
6. Tạo/thu thập danh sách **new bundles**, catalog, catalog hash/metadata và build layout.
7. Kiểm tra old bundles đã phát hành không bị ghi đè trái chính sách, đặc biệt bundle nằm trong các group Cannot Change Post Release.
8. So bundle hashes/addresses với baseline; kiểm tra affected groups/bundles.
9. Test trên một môi trường QA/staging có bộ Player 1.0.0 cũ.
10. Chỉ sau khi QA đạt mới mở rollout tới môi trường/người chơi dự kiến.

### Vì sao không bấm New Build để “cho sạch”?

Full build có thể tái đóng gói các nhóm, đổi bundle names/hashes, tăng download hoặc tạo catalog không tương thích với state của Player đã phát hành. Đặc biệt, **content-state mới không thay thế hợp lệ baseline đã phân phối** chỉ vì nó có timestamp mới.

Một full build vẫn có vai trò khi chuẩn bị **Player release mới** hoặc thay đổi kiến trúc. Phải phân biệt:

- **Update cho Player cũ:** dùng content-update workflow và baseline đúng.
- **Release Player mới:** có thể tạo full content build và baseline mới, rồi quản lý tương thích với các client cũ còn tồn tại.

### Nếu thay đổi logic gameplay trong prefab?

Prefab Addressable có thể đổi serialized data nhưng code `MonoBehaviour` chạy trong Player vẫn là code cũ. Nếu nội dung mới yêu cầu method/component/type mới chỉ có ở build mới, **old Player không thể chạy đúng chỉ bằng cập nhật bundle**. Khi đó:

- Đưa nội dung vào compatible version group riêng theo Player, hoặc
- Phát hành Player mới và có chiến lược buộc/cập nhật app khi cần.

Không dùng content update để né yêu cầu phát hành code, plugin native, quyền truy cập hay backend protocol mới.

## 12. Phân phối: upload bundles trước, catalog sau

Sau một content-update build thành công, người chơi vẫn **chưa nhận được gì** nếu output chưa được triển khai đúng remote host.

### Thứ tự phát hành an toàn

```mermaid
flowchart TD
    A["Build new bundles and catalog in QA"] --> B["Upload every new/changed bundle to immutable URLs"]
    B --> C["Verify HTTPS/status/checksum/dependencies"]
    C --> D["Publish catalog + hash/metadata atomically as possible"]
    D --> E["Player checks catalog and loads updated key"]
    E --> F{"Device QA + monitoring PASS?"}
    F -->|"Không"| G["Hold/rollback catalog per compatibility policy"]
    F -->|"Có"| H["Progressive rollout and retain old bundles"]
```

1. **Upload bundle binaries trước** tới đường remote đúng và kiểm tra HTTP status/checksum.
2. Bảo đảm **những bundle cũ vẫn còn** vì một số Player cũ/cache miss vẫn cần chúng.
3. Sau đó mới công bố **catalog/hash mới** theo phương pháp cập nhật nhất quán của CDN/host.
4. Kiểm tra cache headers của **bundle URLs** và **catalog/hash**, vì cơ chế caching hai loại có thể khác nhau.
5. Giữ dữ liệu nguồn/manifest để có thể tìm lại build nào tạo ra bundles.
6. Thử trên client có cache cũ, client chưa từng mở nội dung và client không có cache.
7. Theo dõi load failures, HTTP 404, invalid keys, out-of-memory và download bytes.
8. Nếu phát hiện lỗi, dừng rollout và dùng kế hoạch rollback/hotfix tương thích đã thử.

**Không overwrite một bundle URL “cũ” bằng bytes mới** nếu tên/URL/cache key của nó được giả định bất biến trong hệ thống. CDN và cache cũ có thể trả các phiên bản khác nhau. Content-addressed/versioned bundle URLs và retention policy là lựa chọn an toàn hơn theo đường Addressables.

### Vấn đề bản thử và production

- Dùng QA host/CDN riêng khi có thể.
- Không cho bản Player beta truy cập production secrets.
- Khi kiểm thử bằng máy người phát triển, tránh nhầm Local Build Path với Remote Load Path của người dùng thật.
- Không đưa raw auth tokens, upload credentials hoặc signing keys vào code Player.
- Có thể cần signed URLs/access control theo sản phẩm, nhưng token phải được cấp đúng phạm vi/vòng đời, không hardcode admin secret.

## 13. C# runtime: kiểm tra catalog mới ở một thời điểm an toàn

Dưới đây là một **mẫu học tập**: ở màn Menu/Update, người dùng bấm nút “Kiểm tra nội dung mới”, game kiểm tra catalog updates và nếu có thì cập nhật các locators. Mã **không tự update giữa gameplay**, và không bắt đầu download tất cả assets.

API thường dùng trong Addressables 1.x:

- `Addressables.CheckForCatalogUpdates(false)` trả handle chứa danh sách catalog có update.
- `Addressables.UpdateCatalogs(catalogIds, false)` cập nhật resource locators cho các catalog đã chọn.
- `Addressables.Release(handle)` giải phóng handle khi đã xử lý xong theo manual-release mode.

**Cần xác nhận chữ ký overload và auto-release semantics theo package version.** Với thực tế, hãy đóng băng asset-loading tại điểm cập nhật, lưu trạng thái và xử lý download dependencies, lỗi mạng, quyền riêng tư và UI retry.

Tạo `AddressablesCatalogUpdateGate.cs`:

```csharp
using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class AddressablesCatalogUpdateGate : MonoBehaviour
{
    [SerializeField] private TMP_Text statusLabel;
    [SerializeField] private bool allowChecksInThisBuild = true;

    private bool _busy;

    // Gắn vào Button.onClick tại màn Menu/Update.
    public void CheckNow()
    {
        if (_busy || !allowChecksInThisBuild)
            return;

        // Không gọi khi scene gameplay vẫn đang
        // giữ hoặc khởi tạo tải Addressables mới.
        StartCoroutine(CheckAndUpdate());
    }

    private IEnumerator CheckAndUpdate()
    {
        _busy = true;
        SetStatus("Đang kiểm tra catalog...");

        // false = tự chịu trách nhiệm Release handle.
        var check = Addressables.CheckForCatalogUpdates(false);
        yield return check;

        if (check.Status != AsyncOperationStatus.Succeeded)
        {
            SetStatus("Không kiểm tra được. Thử lại sau.");
            Addressables.Release(check);
            _busy = false;
            yield break;
        }

        List<string> catalogIds = check.Result;

        if (catalogIds == null || catalogIds.Count == 0)
        {
            SetStatus("Catalog hiện tại không có bản mới.");
            Addressables.Release(check);
            _busy = false;
            yield break;
        }

        SetStatus("Đang cập nhật catalog...");

        // Overload của package đang dùng phải hỗ trợ
        // danh sách catalog IDs + autoReleaseHandle=false.
        var update = Addressables.UpdateCatalogs(
            catalogIds, false);

        yield return update;

        bool succeeded =
            update.Status == AsyncOperationStatus.Succeeded;

        Addressables.Release(update);
        Addressables.Release(check);

        if (succeeded)
        {
            SetStatus(
                "Catalog đã cập nhật. " +
                "Tải lại nội dung tại điểm an toàn.");
        }
        else
        {
            SetStatus(
                "Cập nhật catalog lỗi. " +
                "Giữ nguyên gameplay và báo thử lại.");
        }

        _busy = false;
    }

    private void SetStatus(string value)
    {
        if (statusLabel != null)
            statusLabel.text = value;
    }
}
```

### Cách thử

1. Gắn component trên màn Menu hoặc màn Update của **QA Player đã được build từ baseline 1.0.0**.
2. Gán `statusLabel`, tạo Button gọi `CheckNow()`.
3. Cài và mở Player cũ khi remote catalog v1 đang được host.
4. Kiểm tra trước: không có update hoặc UI xử lý theo cấu hình auto/manual của SDK.
5. Công bố catalog v2 đúng thứ tự sau khi upload bundles.
6. Bấm “Kiểm tra” tại **điểm không có tải asset cạnh tranh**.
7. Theo dõi trạng thái thành công/thất bại; sau đó **tải lại icon theo key** để thấy bản v2.
8. Giả lập mất mạng/HTTP 404: UI không được báo thành công giả.
9. Sau khi cập nhật catalog, tải prefab/UI mới tại điểm an toàn rồi kiểm tra resource handles.
10. Test trên thiết bị thật và cấu hình CDN, không chỉ Play Mode.

### Giới hạn cần nói rõ

- Mẫu này **không xử lý hủy coroutine/cleanup khi GameObject bị destroy giữa operation**, ngoại lệ đồng bộ hay timeout UX. Trong production nên đặt update controller ở service có lifecycle ổn định và quản lý release handles trong mọi nhánh.
- `UpdateCatalogs` cập nhật **locator/catalog**, không đồng nghĩa đã download mọi bundle cần cho gameplay. Có thể dùng `GetDownloadSizeAsync`/`DownloadDependenciesAsync` đúng workflow và handle ownership để hiện dung lượng/tiến trình.
- Cập nhật catalog khi một phần game đang giữ handle/AssetBundle cũ có thể tạo **trạng thái hỗn hợp**. Nên làm ở Menu, giới hạn concurrent loads, release assets thích hợp hoặc yêu cầu restart.
- Không kết luận “đã có icon mới” chỉ từ `AsyncOperationStatus.Succeeded`. Phải **LoadAssetAsync đúng key và xác nhận hình ảnh**.
- Một số config có **automatic catalog update check** khi Addressables init. Để test manual flow, kiểm tra policy trong Addressables Settings/SDK và tránh double-check không chủ đích.
- Không để bản cập nhật remote thay thế dữ liệu save hoặc config security-sensitive mà không có cơ chế tương thích/ủy quyền.

## 14. C# runtime: tải lại một icon sau khi đổi catalog

Để thấy rõ hotfix hoạt động, dùng một key cố định `ui/potion-health`. Đây là ví dụ trên `UnityEngine.UI.Image` và `Addressables.LoadAssetAsync<Sprite>`.

Tạo `AddressablePotionIconView.cs`:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;
using UnityEngine.UI;

public sealed class AddressablePotionIconView : MonoBehaviour
{
    [SerializeField] private Image targetImage;

    [SerializeField]
    private string iconAddress = "ui/potion-health";

    private AsyncOperationHandle<Sprite> _spriteHandle;
    private bool _hasHandle;
    private bool _busy;
    private Coroutine _loadRoutine;

    private void OnEnable()
    {
        LoadIcon();
    }

    // Gọi lại sau khi đã cập nhật catalog,
    // tại điểm nội dung cũ đã được release an toàn.
    public void LoadIcon()
    {
        if (_busy)
            return;

        _loadRoutine = StartCoroutine(LoadRoutine());
    }

    private IEnumerator LoadRoutine()
    {
        _busy = true;

        ReleaseCurrent();

        _spriteHandle =
            Addressables.LoadAssetAsync<Sprite>(iconAddress);

        _hasHandle = true;

        yield return _spriteHandle;

        if (_spriteHandle.Status ==
            AsyncOperationStatus.Succeeded &&
            targetImage != null)
        {
            targetImage.sprite = _spriteHandle.Result;
        }
        else
        {
            Debug.LogWarning(
                "[CONTENT-QA] Icon load failed.",
                this);
        }

        _busy = false;
        _loadRoutine = null;
    }

    private void OnDisable()
    {
        if (_loadRoutine != null)
        {
            StopCoroutine(_loadRoutine);
            _loadRoutine = null;
        }

        _busy = false;
        ReleaseCurrent();
    }

    private void ReleaseCurrent()
    {
        if (targetImage != null)
            targetImage.sprite = null;

        if (_hasHandle)
        {
            if (_spriteHandle.IsValid())
                Addressables.Release(_spriteHandle);

            _hasHandle = false;
        }
    }
}
```

### Cách chứng minh asset mới được dùng

- Dùng hai ảnh có **dấu nhận diện QA rõ ràng**: v1 icon có chấm đỏ nhỏ, v2 có chấm xanh nhỏ.
- Cài **Player v1** và tải icon bằng key.
- Sau khi content update/catalog update hoàn tất, đóng màn UI hoặc release handle cũ và gọi tải lại qua Addressables.
- Kiểm tra icon đổi sang v2 mà **không cài Player mới**.
- Quan sát network/cache: bundle v2 mới chỉ tải khi cần theo policy.
- Quay lại gameplay/menu nhiều lần, bảo đảm không leak handles hoặc tham chiếu Sprite đã bị release.

**Không đổi Sprite asset trong file source rồi bấm Editor Play Mode để tuyên bố content update PASS.** Editor có thể tải từ AssetDatabase thay vì remote catalog/bundle đã phát hành.

### Giới hạn của loader

- Sample dùng address string nên phải giữ stable key và không có tên trùng. Production có thể dùng typed `AssetReferenceSprite` hay reference quản lý nếu package và kiến trúc phù hợp.
- `Image.sprite` phải được xóa trước khi release handle đang giữ Sprite. Không release asset trong khi UI/gameplay vẫn còn dùng nó.
- Nếu cần reload trong khi có request khác, thiết kế state/operation token và safe cancellation; mẫu giới hạn một routine tại thời điểm.
- Một sprite đã thay nhưng atlas/cache cũ đang dùng có thể không phản ánh ngay. Cần kiểm tra **Sprite Atlas packing/variants** và những dependency liên quan.
- Nếu `LoadAssetAsync` fail, cần UI fallback/retry có giới hạn thay vì tiếp tục dùng một sprite đã release.
- Mẫu chỉ dùng để chứng minh load icon; chưa có timeout, download progress, memory budget hay production crash handling.

## 15. Kiểm chứng trên Player cũ và trạng thái cache

Một cập nhật thực sự tốt phải chạy trên **những Player đã phát hành**, không chỉ bản build mới nhất trên máy lập trình viên.

### Ma trận ba trạng thái bắt buộc

| Kịch bản | Trạng thái trước khi update | Điều cần xác minh |
| --- | --- | --- |
| **A — Player cũ, cache v1** | Player v1 đã tải icon v1 và các bundles liên quan | Catalog update và tải lại icon v2, không mất nội dung khác |
| **B — Player cũ, chưa tải icon** | Có Player v1, chưa từng vào UI vật phẩm | Tải trực tiếp nội dung mới đúng catalog |
| **C — Player mới/clean install** | Player build mới có thể dùng baseline riêng | Nội dung và key đúng; không nhầm với workflow cho Player cũ |

Nếu game hỗ trợ offline, thêm:

- **D — Offline trước khi cập nhật:** game dùng nội dung có sẵn theo policy; không tự hứa có icon mới.
- **E — Mất mạng giữa tải bundle:** retry/cancel/error UI, không phá trạng thái gameplay.
- **F — Quay lại online:** catalog/bundle load lại hoặc resume theo provider policy, không tải trùng vô hạn.

### Những bằng chứng nên thu

1. Player build ID, platform, package/Addressables version.
2. Baseline content ID và `addressables_content_state.bin` được dùng.
3. Catalog hash/URL trước–sau.
4. Bundles đã tải, kích thước và response codes.
5. Quan sát icon v1→v2 trên **chính Player v1**.
6. Chạy UI và gameplay phụ thuộc mà không có Missing asset.
7. Peak memory và frame time khi tải bundle trên thiết bị mục tiêu.
8. Kết quả offline/cache warm/cold.
9. Trạng thái save và scene load sau update.
10. Có hay không các bundles cũ vẫn phục vụ được client chưa nâng cấp.

Không ghi access tokens, thông tin người dùng hay dữ liệu nhạy cảm vào log QA chỉ để chứng minh CDN có request.

## 16. Rollback và vận hành nhiều phiên bản

Khi có remote catalog, **cập nhật nội dung là một thay đổi vận hành có rủi ro**. Nếu icon mới bị lỗi alpha, texture import hoặc key mapping, bạn cần biết cách ngừng phân phối bản mới.

### Chiến lược khả thi

- Giữ **catalog và bundles v1** cùng manifest đã phát hành.
- Không xóa bundles v1 ngay sau khi content update.
- Có khả năng tạm dừng công bố catalog v2 cho cohort mới theo hệ thống phân phối.
- Kiểm thử việc **khôi phục catalog tương thích** hoặc phát catalog sửa lỗi (forward fix) trên QA client.
- Ghi catalog version nào đã được client tải, và khả năng client giữ content cache cũ.
- Nếu dữ liệu mới đã thay đổi save schema/backend protocol, rollback đơn thuần **có thể không an toàn**.

### Vì sao rollback catalog không luôn lập tức có hiệu lực?

Một client đã tải catalog v2 có thể giữ locator/cache cho đến phiên hoặc lần check tiếp theo; CDN cache TTL và content dependencies cũng ảnh hưởng. Nếu bạn chỉ đổi file trên server về v1 mà không đổi hash/metadata phù hợp, client có thể không phát hiện bản thay đổi. Phải test **cách rollback thực sự hoạt động** với phiên bản SDK và hosting.

**Không tùy tiện đổi tên/ghi đè bundle đã phát hành.** Hãy dựa trên versioned/content-addressed outputs và kế hoạch retention đã kiểm tra.

### Đừng bỏ quên các Player quá cũ

Một catalog mới có thể phù hợp Player 1.0.0 nhưng không phù hợp Player 0.9.0 nếu serialization, schema hoặc keys khác. Cần biết **các phiên bản còn được hỗ trợ**, hoặc phân tách nội dung theo version/channel; nếu không, một hotfix cho nhóm mới có thể phá nhóm cũ.

## 17. Ước lượng tác động tải xuống của một thay đổi nhỏ

Giả sử một bundle trong nhóm `UI_Stable` của baseline có kích thước **8 MiB**. Sau khi thay một icon, kiểm tra content-update build và Build Layout cho thấy bundle cập nhật chứa icon/dependency cần thiết có kích thước **0,75 MiB**.

Đây là dữ liệu giả định, không phải kích thước Addressables bắt buộc. Giả sử có **10.000 client** đều cần tải nội dung mới, tất cả chưa cache bundle v2, mỗi client chỉ tải đúng bundle cần thiết và bỏ qua HTTP/TLS overhead.

### Nếu chỉ tải bundle cập nhật 0,75 MiB

\[
10\,000\times0{,}75
=7\,500\text{ MiB}
\]

Đổi sang GiB:

\[
7\,500/1\,024\approx7{,}32\text{ GiB}
\]

### Nếu toàn bộ bundle 8 MiB phải được tải lại

\[
10\,000\times8=80\,000\text{ MiB}
\]

\[
80\,000/1\,024=78{,}125\text{ GiB}
\]

### Tỷ lệ dung lượng tiết kiệm trong giả định

\[
Saving=\frac{8-0{,}75}{8}\times100\%
=90{,}625\%
\]

Một bản update có chọn lọc có thể giảm nhiều bytes tải theo giả định. Nhưng **không thể tuyên bố 90,625% tiết kiệm thực tế** nếu chưa đo:

- Cách bundle packing và shared dependencies.
- Dữ liệu nén/bundle sizes thật.
- Những client có cache hoặc không cần icon.
- Số bundle phải tải khi bật Menu/Inventory.
- Catalog/hash, requests, retries, CDN transfer và lưu trữ.
- Các thiết bị có texture compression khác nhau.
- Những lần sửa tiếp theo khiến bundle update có thêm dependencies.

### “Một icon 96 KiB” không nhất thiết là “một update 96 KiB”

Dung lượng file PNG source không phải size của Sprite sau import, texture block-compression, mipmaps, SpriteAtlas hay AssetBundle. Nếu icon thuộc atlas 4 MiB và sửa khiến atlas repack, bundle update có thể lớn hơn nhiều so với PNG source. **Hãy đo từ Build Layout và network thực**, không lấy kích thước file trong Windows Explorer làm kích thước tải tới người chơi.

## 18. Troubleshooting theo từng bước

| Triệu chứng | Khả năng cao | Hướng điều tra |
| --- | --- | --- |
| Công cụ không thấy icon thay đổi | Sai baseline state/target, asset không thuộc nhóm, chưa reimport | Kiểm tra source diff, group và đúng state file |
| Công cụ tạo nhiều nhóm bất ngờ | Nhiều assets/metadata thay đổi hoặc dependency tác động | VCS diff, Analyze/Build Layout |
| Icon không chuyển khỏi nhóm cũ | Policy khác, tool version/workflow, asset không được xác định changed | Kiểm tra restriction và package docs |
| Update build tạo bundle rất lớn | Bundle Mode pack together, shared dependency, SpriteAtlas | Build Layout, group packing strategy |
| Remote URL trỏ về máy developer | Build/Load path hoặc profile sai | Kiểm tra Addressables profile variables |
| Player cũ không thấy catalog mới | Remote catalog không cấu hình, hash/CDN cache stale | Kiểm tra Player config, HTTP, update settings |
| CheckCatalog báo không có update | Catalog/hash không đổi hoặc host chưa công bố | Kiểm tra URL, hash và deployment thứ tự |
| UpdateCatalogs báo thành công nhưng icon cũ | Handle cũ chưa release, key/locator/cache chưa refresh | Tải lại icon sau update tại điểm an toàn |
| Icon mới bị hồng/ô vuông | Shader/TMP sprite/font dependencies không tương thích | Render/import/atlas theo target |
| 404 bundle khi cập nhật | Catalog công bố trước bundle, sai path hoặc cleanup quá sớm | Upload bundles trước, giữ bundles cũ |
| Android đúng, Windows sai | Dùng state/platform import khác hoặc chưa build Windows | Tách baseline/update theo target |
| Chạy Editor đúng, Player sai | Editor Fast Mode dùng AssetDatabase, remote catalog chưa kiểm | Test Player với server thực |
| UI đứng khi download | Tải giữa gameplay, thiếu progress/cancel, assets lớn | Download gate và nonblocking UX |
| RAM tăng sau update nhiều lần | Không release handles, giữ Sprite/bundle cũ | Đo handles/memory và lifecycle |
| Key đổi làm Player cũ lỗi | Rename address không có alias | Giữ stable key hoặc versioned compatibility |
| Bundle mới yêu cầu C# class mới | Serialized prefab không tương thích Player cũ | Phát Player mới/giữ content cũ |
| Rollback không tác dụng | Client cached catalog/hash/locators | Kiểm thử rollback metadata và restart |
| CDN phí tăng đột biến | Repack nhiều bundles hoặc retry loop | So bytes/new hashes/requests, rollback có kiểm soát |
| Dùng nhầm full New Build | Baseline state bị ghi đè, catalog layout khác | Khôi phục state release và update workflow đúng |
| Người chơi mất save sau hotfix | Nội dung mới thay đổi format/state không tương thích | Chặn release, test QA save migration |

**Thứ tự điều tra:** baseline content-state → source asset/GUID → group restriction → Check output → Build Layout → content update build → publish paths/catalog/hash → runtime catalog update → asset handles/cache → device gameplay.

## 19. Ma trận kiểm thử CU-01 đến CU-26

Bài test dùng một **Player v1 thực sự**, remote Addressables baseline v1, file content-state được lưu và một môi trường CDN QA. Không thay máy chủ production khi thử lỗi nhân tạo.

| Mã | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| **CU-01** | Xác minh Player/build target và content baseline | State file thuộc đúng bản và platform đã phát |
| **CU-02** | `UI_Stable` có restriction đúng | Cannot Change Post Release và path remote phù hợp |
| **CU-03** | `UI_Frequent` có restriction đúng | Can Change Post Release, không nhầm policy |
| **CU-04** | Bản full content v1 đã tạo đúng state | State được lưu/không ghi đè |
| **CU-05** | Player v1 tải icon v1 từ key | Tải và render thành công trước update |
| **CU-06** | Chỉ sửa `Potion_Health.png` | VCS diff không có thay đổi ngoài chủ đích |
| **CU-07** | Giữ `.meta`/GUID/address | Prefab và key không mất tham chiếu |
| **CU-08** | Check tool với đúng v1 state | Phát hiện changed entry theo workflow |
| **CU-09** | Tool tạo/chuyển update group | Group và entries hợp lý, được review |
| **CU-10** | Kiểm tra các asset không đổi | Không repack nhóm tĩnh ngoài chủ đích |
| **CU-11** | Analyze/Build Layout sau Check | Hiểu affected bundles và dependencies |
| **CU-12** | Shared dependency/atlas thay đổi | Không duplicate hoặc tăng size không giải thích |
| **CU-13** | Update a Previous Build | Dùng đúng baseline, không thay bằng New Build |
| **CU-14** | Content build có catalog/bundle hợp lệ | Hashes, paths và output xác minh được |
| **CU-15** | Bundles upload trước catalog | Không có 404 khi client nhận catalog v2 |
| **CU-16** | Player v1 cache v1 nhận update | Hiển thị icon v2 trên cùng executable |
| **CU-17** | Player v1 chưa load icon trước đó | Lần đầu tải nhận v2 đúng policy |
| **CU-18** | Player v1 offline trước update | Không giả báo v2; fallback an toàn |
| **CU-19** | Mất mạng giữa bundle download | Có error/retry/cancel, không treo gameplay |
| **CU-20** | Load icon sau catalog update | Release old handle, tải mới, không leak |
| **CU-21** | Windows/Android dùng state riêng | Không cross-target mismatch |
| **CU-22** | Old Player serialization compatibility | Không yêu cầu code mới từ content-only update |
| **CU-23** | Verify CDN cache/catalog hash | Client thấy đúng catalog v2 sau propagation |
| **CU-24** | Rollback/hotfix trên QA CDN | Khôi phục tương thích và không xóa bundle cần |
| **CU-25** | Memory/frame time/network bytes | Không vượt ngân sách trên target device |
| **CU-26** | Nhánh staging/production và build manifests | Không nhầm URL/credential/revision |

**Không chấm CU-13–CU-26 PASS chỉ bằng Editor screenshot hoặc đọc code.** Chúng cần content build, CDN QA, Player cũ và/hoặc thiết bị thực, tương ứng. Khi chưa có môi trường, ghi **BLOCKED / NOT RUN**, không tự đánh PASS.

### Hồ sơ bằng chứng sau bài lab

- Unity Editor/Addressables package versions và target.
- Player build ID, Addressables profile, remote catalog setting.
- `addressables_content_state.bin` baseline ID/hash.
- Icon path/GUID/address và VCS diff trước–sau.
- Group restriction trước Check và groups/entries sau Check.
- Build Layout: affected/new bundles, sizes và dependencies.
- Danh sách bundles/catalog/hash được upload và kiểm tra response.
- Player v1 thực tế hiển thị v1 rồi v2, kèm log không nhạy cảm.
- Cache/online/offline test results và memory/network metrics.
- Rollback result, issue IDs và người phê duyệt.

## 20. Bài tập tổng hợp

### Tình huống thực hành GAME_UNITY

Một game Unity có kho đồ, giao diện dùng icon từ Addressables và game đã phát hành Player `1.0.0`. Nhóm muốn sửa icon bình hồi máu mà không bắt tất cả người chơi tải Player mới.

Dữ kiện:

- Asset: `Assets/Game/UI/Icons/Potion_Health.png`.
- Stable Addressables key: `ui/potion-health`.
- Group ban đầu: `UI_Stable`, **Cannot Change Post Release**, Build/Load path remote.
- Một group khác `UI_Frequent` được đánh dấu **Can Change Post Release**.
- Baseline `addressables_content_state.bin` của Player 1.0.0 **đã lưu riêng cho Android và Windows**.
- Asset chỉ đổi màu/sprite pixels; GUID và address phải giữ nguyên.
- Bundle gốc của `UI_Stable`: **8 MiB**.
- Sau Check và content update build giả định, bundle update cần tải: **0,75 MiB**.
- Có **10.000 clients** cần tải bản update trong phép tính minh họa, chưa cache bundle mới.
- Game dùng remote catalog, CDN QA và có thể cài **Player 1.0.0** thật để kiểm tra.
- Nếu group phụ thuộc vào một SpriteAtlas hoặc material dùng chung, phải kiểm tra impacts, không tự bỏ qua.

### Yêu cầu

1. Vẽ đường từ `Player 1.0.0 + catalog v1 + content-state v1` tới catalog/bundle v2.
2. Vì sao nên giữ `.meta`/GUID và key `ui/potion-health`?
3. Phân biệt công cụ **Check for Content Update Restrictions** với **Update a Previous Build**.
4. Khi nào một asset bị chuyển ra khỏi nhóm **Cannot Change Post Release**?
5. Nếu đổi icon trong nhóm **Can Change Post Release**, vì sao có thể phải tải lại cả bundle?
6. Chọn đúng state file khi cập nhật Android; có dùng state Windows thay thế được không?
7. Kể các mục cần kiểm tra trong Groups window sau khi chạy công cụ.
8. Dùng Build Layout/Analyze để giải thích vì sao một thay đổi nhỏ có thể ảnh hưởng nhiều bundle.
9. Trình bày thứ tự upload để tránh catalog mới trỏ tới bundle chưa tồn tại.
10. Thiết kế ba test cho **Player cũ đã cache, Player cũ chưa load asset và Player cũ offline**.
11. Dùng `AddressablesCatalogUpdateGate` tại màn Menu, sau đó tải lại icon bằng `AddressablePotionIconView`.
12. Tính tổng tải nếu mỗi client cần **0,75 MiB**.
13. Tính tổng tải nếu mỗi client phải tải lại **8 MiB**.
14. Tính tỷ lệ dung lượng giảm theo giả định.
15. Nêu ít nhất ba điều khiến số bytes thực tế khác phép tính.
16. Đề xuất rollback nếu catalog v2 bị lỗi, có xét cache/hashes.
17. Khi nào bắt buộc phát hành **Player mới** thay vì chỉ content update?
18. Chọn 15 trong CU-01–CU-26 và thiết kế bằng chứng trước khi đánh PASS.

## 21. Đáp án tự đối chiếu

**A. Thứ tự đúng của workflow**

```text
Full build v1 + lưu baseline state
  → sửa Potion_Health.png, giữ GUID/address
  → Check for Content Update Restrictions với state v1 Android
  → review groups mới, dependencies và Build Layout
  → Update a Previous Build với đúng state v1 Android
  → upload bundles v2 lên QA CDN
  → kiểm tra availability và checksums
  → công bố catalog/hash v2
  → cài/chạy Player v1 cũ, check catalog, reload icon
  → test cache/offline/rollback trên thiết bị đích
```

**B. Vì sao giữ GUID và key?**

GUID giúp prefab/serialized references vẫn trỏ tới asset cũ về mặt định danh, còn Addressables key là tên mà **Player 1.0.0 đã biết**. Nếu đổi đồng thời, một client có thể load sai hoặc không resolve được key.

**C. Hai loại group restriction**

- **Cannot Change Post Release:** dùng công cụ để tách các changed entries khỏi nhóm đã phát hành khi cần, giữ bundles cũ để tái sử dụng.
- **Can Change Post Release:** có thể rebuild bundles của group; chi phí download phụ thuộc packing, không chỉ kích thước file được sửa.

**D. Vì sao phải kiểm tra dependencies?**

Sprite có thể thuộc SpriteAtlas hoặc dùng shared material/shader. Thay đổi source asset có thể dẫn đến bundle output khác, re-packing hoặc dependency duplication. **Build Layout và network QA** quyết định bundle thật và bytes thực cần tải.

**E. Android và Windows không dùng chung baseline một cách tùy tiện**

Các target có import/compression/bundle layout khác nhau. Phải dùng `addressables_content_state.bin` chính xác cho **target + build đã phát hành**, không dùng file có tên giống nhau ở platform khác.

**F. Dung lượng cập nhật nhỏ**

\[
10\,000\times0{,}75=7\,500\text{ MiB}
\]

\[
7\,500/1\,024\approx7{,}32\text{ GiB}
\]

**G. Nếu tải lại toàn bộ bundle cũ**

\[
10\,000\times8=80\,000\text{ MiB}
\]

\[
80\,000/1\,024=78{,}125\text{ GiB}
\]

**H. Tỷ lệ giảm trong giả định**

\[
(8-0{,}75)/8\times100\%=90{,}625\%
\]

Không được trình bày như tiết kiệm thực tế đã được đo. Cache, shared deps, retries, platform compression, catalog và người dùng không tải icon có thể thay đổi kết quả.

**I. Rollback**

Giữ bundles/catalog v1, hủy hoặc dừng công bố v2, xuất bản metadata/catalog tương thích theo quy trình đã test hoặc phát hotfix forward. Kiểm tra những client đã tải v2 có thể cập nhật/restart/recover, đừng xóa bundles cũ đang được cần.

**J. Khi nào content update không đủ?**

Khi cần thay **C# assemblies, native plugin, Player Settings, scene/asset local đã đóng trong Player**, hoặc content mới yêu cầu kiểu/component/protocol chỉ có ở Player mới. Phải phát hành Player tương thích, hoặc giữ content tương thích với các phiên bản còn hỗ trợ.

## 22. Ghi nhớ

- **Thay một source asset không đồng nghĩa chỉ một bundle thay đổi**. Hãy phân tích cả entries, groups và dependency closure.
- **Content-state baseline của bản đã phát hành là điều kiện sống còn**; không ghi đè bằng New Build và không dùng nhầm platform.
- **Cannot Change Post Release là chính sách giữ bundle đã phát hành ổn định**, không phải “cấm vĩnh viễn thay asset”.
- **Check for Content Update Restrictions** giúp phát hiện changed entries và tổ chức nhóm update; **không tự build/upload/catalog publish**.
- **Review group mới và Build Layout** trước khi chạy **Update a Previous Build** với đúng state.
- **Giữ GUID, address/key, labels và format tương thích** để Player cũ còn load được asset.
- **Upload bundles trước catalog/hash**, giữ bundles cũ và có rollout/rollback plan theo CDN cache.
- **Client phải biết remote catalog và cập nhật locators đúng thời điểm**; check thành công chưa phải asset đã tải xong.
- **Release handles trước khi thay nội dung đang dùng**, đặc biệt khi UI/scene giữ Sprite, prefab hoặc AssetBundle cũ.
- **Test trên Player đã phát hành** với cache cũ, lần tải đầu, offline và mạng chậm; Play Mode không chứng minh remote update.
- **Không dùng content update để thay code hoặc dữ liệu serialization không tương thích** với Player cũ.
- **Đo bundle sizes, network bytes, memory và failure rate thật** trước khi công bố lợi ích tối ưu.

Câu hỏi quyết định của bài **GAME_UNITY** là: **“Sau khi thay một asset, ta đã so với đúng content-state của Player đã phát hành, biết chính xác nhóm và bundle nào chịu tác động, và chứng minh Player cũ tải đúng nội dung mới qua catalog mà không mất các dependencies còn lại chưa?”** Chỉ khi có cả ba bằng chứng ấy, quy trình Check for Content Update Restrictions mới thật sự giúp phát hành cập nhật Addressables an toàn và tiết kiệm.
