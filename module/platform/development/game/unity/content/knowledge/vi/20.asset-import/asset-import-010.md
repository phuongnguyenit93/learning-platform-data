# Ghi nhận giấy phép và phạm vi sử dụng tài nguyên bên ngoài

## 1. Tại sao import được không đồng nghĩa được phép phát hành?

Trong một dự án Unity, nhóm phát triển có thể tải mô hình nhân vật từ marketplace, dùng texture miễn phí, đưa nhạc từ thư viện âm thanh vào Scene hoặc cài một package C# qua Unity Package Manager. Phần lớn những tài nguyên đó **có thể import và chạy tốt trong Editor**, nhưng khả năng kỹ thuật không chứng minh nhóm có quyền dùng chúng trong game thương mại, trailer, bản demo, kho mã nguồn hoặc gói bán lại.

Giấy phép (**license**) xác định quyền được cấp và các điều kiện đi kèm; **quyền sở hữu file tải về** không đồng nghĩa quyền tác giả hay quyền phân phối. Một asset “free”, “royalty-free” hoặc tải được từ một đường dẫn công khai vẫn cần kiểm tra điều khoản. Đặc biệt, quyền đưa asset **vào game hoàn chỉnh** có thể khác quyền đưa **file gốc** lên GitHub hoặc chuyển asset cho một studio khác.

Bài học thuộc chương **Import tài nguyên** của module `GAME_UNITY`. Mục tiêu là xây quy trình ghi nhận nguồn gốc và phạm vi được cấp phép cho các asset phục vụ Scene, GameObject, Prefab, animation, âm thanh, shader, thư viện C# và bản build trên thiết bị đích.

Sau bài học, bạn có thể:

1. Phân biệt **nguồn gốc**, **giấy phép**, **bằng chứng cấp phép**, **phạm vi sử dụng** và **nghĩa vụ ghi công**.
2. Xác định điều kiện cần kiểm tra với Unity Asset Store, Creative Commons, mã nguồn mở, nhạc/âm thanh, font, model và tài nguyên từ nền tảng tạo nội dung.
3. Lập một **sổ đăng ký tài nguyên bên ngoài** gắn với đường dẫn Unity, phiên bản, giấy phép và sản phẩm sử dụng.
4. Biết lúc nào phải dừng import hoặc phát hành để xin giấy phép bổ sung.
5. Thực hiện kiểm tra trước khi build, đưa game lên cửa hàng, đăng trailer hoặc chia sẻ dự án cho người khác.

**Phạm vi:** bài hướng dẫn quy trình kỹ thuật và quản trị tài nguyên, không thay thế việc đọc văn bản giấy phép cụ thể hay thẩm định pháp lý cho một hợp đồng có rủi ro. Điều khoản của marketplace, package và nhà cung cấp có thể thay đổi theo thời điểm, sản phẩm, tài khoản và phiên bản; luôn đối chiếu **giấy phép áp dụng tại lúc nhận tài nguyên** và điều kiện hiện hành liên quan đến hoạt động dự định.

## 2. Năm câu hỏi phải trả lời cho mỗi tài nguyên

Khi nhận một asset, không nên chỉ lưu URL tải. Tối thiểu cần làm rõ:

| Câu hỏi | Dữ liệu cần ghi | Ví dụ rủi ro nếu bỏ sót |
| --- | --- | --- |
| **Ai cung cấp và ai có quyền cấp phép?** | Tác giả/nhà phát hành, trang nguồn, ID asset và thông tin giao dịch | Một trang đăng lại asset không có quyền phân phối. |
| **Giấy phép nào áp dụng?** | Tên/phiên bản license, EULA hoặc hợp đồng và bằng chứng | Ghi “free” nhưng thực tế chỉ cho sử dụng cá nhân. |
| **Được sử dụng trong phạm vi nào?** | Game thương mại, nền tảng phát hành, trailer, quảng cáo, sửa đổi, dự án nhóm | License cho demo nội bộ nhưng không bao gồm marketing. |
| **Cần thực hiện nghĩa vụ gì?** | Credit, giữ copyright/license notice, chia sẻ mã nguồn/thay đổi nếu có | Build chứa thư viện MIT nhưng bỏ thông báo bản quyền cần giữ. |
| **Quyền này có giới hạn gì?** | Thời hạn, số người dùng/seat, sản phẩm, vùng lãnh thổ, cấm bán lại file gốc | Studio phát cho contractor asset không được phép chuyển giao. |

**Sự khác biệt quan trọng:** một dòng trong Git hoặc `.meta` giúp truy dấu file Unity, nhưng **không chứng minh quyền sử dụng**. Ngược lại, hóa đơn hoặc ảnh chụp EULA chứng minh phần nguồn/cấp phép, nhưng không cho biết asset đó đã đi vào những Scene, Prefab và bản build nào. Hai loại dữ liệu cần được liên kết.

## 3. Phân loại giấy phép thường gặp

### 3.1. Tài nguyên từ Unity Asset Store và marketplace

Với asset mua hoặc tải từ Unity Asset Store, kiểm tra **EULA áp dụng cho asset cụ thể**, các ngoại lệ/điều khoản riêng của publisher và thông tin license của các thành phần bên trong package. Một package có thể gồm model, sound, font, plugin hoặc file mã nguồn mà quyền sử dụng không hoàn toàn giống nhau.

Điểm cần xác minh trước khi đưa asset vào dự án:

- Asset được cung cấp theo **Standard Unity Asset Store EULA** hay điều khoản không chuẩn/điều khoản bổ sung? Có thành phần được ghi chú là restricted hoặc thuộc bên thứ ba không?
- Đối tượng được cấp phép là **cá nhân, pháp nhân hoặc tổ chức nào**? Những thành viên, nhà thầu và studio liên quan có được tiếp cận file nguồn theo điều kiện cấp phép không?
- Có giới hạn về **seat**, loại công cụ (ví dụ editor extension), số dự án hoặc mục đích sử dụng không? Không suy rằng mọi asset Store đều áp dụng cùng một quy tắc.
- Quyền **tích hợp asset trong sản phẩm cuối** có bao gồm phát hành trên các nền tảng đã chọn không? Có cấm bán lại/cấp lại asset như file độc lập, pack tài nguyên, template hoặc công cụ để người khác trích xuất không?
- Package có file `LICENSE`, `Third-Party Notices`, README hoặc tài liệu đi kèm yêu cầu giữ credit hay không?

**Ví dụ:** đội phát triển mua gói mesh environment để dựng level. Việc xuất game có mesh được tích hợp vào trải nghiệm có thể là trường hợp được license cho phép; **đăng nguyên thư mục asset lên repository public hoặc bán riêng các FBX** là hành vi khác, không thể suy ra quyền từ việc đã mua gói. Nếu studio muốn giao source project cho đối tác, cần xác nhận điều khoản về chia sẻ và tư cách người nhận.

Đừng ghi trường `license = "Unity"` cho mọi gói. Hãy lưu tên EULA/phiên bản và **link tới trang asset cụ thể**, đồng thời ghi ngoại lệ nếu có.

### 3.2. Creative Commons với hình, texture, nhạc và biểu tượng

Các giấy phép Creative Commons có nhiều điều kiện khác nhau. Bảng dưới đây chỉ là cách đọc khái quát; quyền thực tế phải đối chiếu bản license và đối tượng tác phẩm:

| Giấy phép | Nội dung chính | Lưu ý đối với game |
| --- | --- | --- |
| **CC0** | Chủ thể áp dụng cơ chế từ bỏ quyền trong phạm vi pháp luật cho phép | Thường thuận tiện khi tái sử dụng; không tự xác nhận quyền nhãn hiệu, hình ảnh cá nhân hoặc quyền của người thứ ba. |
| **CC BY** | Có thể dùng/chỉnh sửa theo điều kiện ghi công, dẫn license và chỉ ra thay đổi phù hợp | Cần một nơi credit truy cập được và thông tin nguồn rõ. |
| **CC BY-SA** | Có yêu cầu tương tự BY và điều kiện **ShareAlike** đối với phần chuyển thể thuộc phạm vi áp dụng | Phải kiểm tra tác phẩm chuyển thể và nghĩa vụ cấp phép phần đó; không đơn giản suy rằng toàn bộ code game tự động chịu cùng license. |
| **CC BY-NC** | Có điều kiện **NonCommercial** | Không mặc định phù hợp game bán tiền, có quảng cáo hoặc hoạt động thương mại; cần được cấp quyền khác nếu vượt phạm vi NC. |
| **CC BY-ND** | Có điều kiện **NoDerivatives** khi chia sẻ tác phẩm chuyển thể | Cắt ghép, chỉnh sửa hay phối nhạc với hình ảnh có thể làm phát sinh vấn đề chuyển thể; cần kiểm tra từng cách dùng. |
| **CC BY-NC-SA / NC-ND** | Kết hợp các điều kiện tương ứng | Cần rà soát cả mục đích thương mại lẫn chỉnh sửa/chia sẻ. |

**Không viết đơn giản “Creative Commons = dùng thoải mái”.** Với CC BY, quy trình credit nên ghi **tác giả, tên tác phẩm (nếu có), nguồn, giấy phép và thay đổi đã thực hiện** theo yêu cầu của phiên bản license, bằng cách phù hợp với phương tiện. Với CC0, dù nghĩa vụ credit có thể không giống CC BY, nhóm vẫn nên ghi nguồn trong sổ tài nguyên để truy vết chất lượng và khiếu nại.

Một ảnh có giấy phép mở vẫn có thể chứa logo, nhân vật có bản quyền khác hoặc hình ảnh người thật cần quyền riêng. Giấy phép từ tác giả ảnh **không tự cấp** mọi quyền liên quan tới những đối tượng xuất hiện trong ảnh.

### 3.3. Mã nguồn mở, shader, package và plugin

Mã C# từ GitHub, DLL, shader, công cụ Editor hoặc package Unity có thể dùng giấy phép phần mềm khác hoàn toàn giấy phép ảnh/nhạc.

| Nhóm | Điều cần kiểm tra trước khi phát hành |
| --- | --- |
| **MIT / BSD** | Thường có nghĩa vụ giữ thông báo bản quyền và văn bản giấy phép khi phân phối các bản sao/phần mềm theo điều khoản. |
| **Apache-2.0** | Kiểm tra việc giữ license, thông báo bản quyền, thông tin thay đổi và file `NOTICE` nếu có; cũng có các điều khoản liên quan bằng sáng chế. |
| **GPL / AGPL** | Có nghĩa vụ copyleft/source và điều kiện phân phối hoặc tương tác mạng tùy giấy phép; đánh giá kỹ tác động tới plugin, engine integration và hình thức phân phối. |
| **LGPL** | Kiểm tra cách liên kết, khả năng thay thế thư viện và các nghĩa vụ về bản sao/phân phối; kết luận phụ thuộc cách đóng gói cụ thể. |
| **License riêng của SDK** | Có thể giới hạn nền tảng, tài khoản, API, telemetry, seat hoặc sản phẩm | Không suy là open source chỉ vì code đọc được. |

Đừng kết luận “GPL chắc chắn cấm game Unity” hoặc “MIT không có nghĩa vụ gì”. Việc đáp ứng copyleft phụ thuộc cách phân phối, liên kết và phần mềm cụ thể; với rủi ro cao, đưa license cùng kiến trúc tích hợp cho người phụ trách pháp lý/kỹ thuật đánh giá trước khi phát hành.

Đối với plugin không được đóng gói vào Player (chỉ dùng trong Editor), câu hỏi quyền **cài đặt, sử dụng bởi nhân viên và chia sẻ source project** vẫn cần kiểm tra; không có trong build không tự động xóa nghĩa vụ license.

### 3.4. Nhạc, âm thanh, font và nội dung dùng trong marketing

Nhạc/âm thanh có thể liên quan đến nhiều lớp quyền khác nhau như **bản ghi âm (master)**, **tác phẩm âm nhạc** và quyền sử dụng trong video/quảng cáo. “Royalty-free” thường nói về một mô hình thu phí, **không có nghĩa miễn mọi điều kiện**.

Cần ghi rõ:

- Có được tích hợp bản nhạc vào **game có bán hàng hoặc quảng cáo** không?
- Có được dùng nhạc đó trong **trailer, livestream, quảng cáo trả phí, video mạng xã hội** không? Quyền trong game không tự đồng nghĩa quyền quảng bá.
- Có giới hạn số dự án, lượt phát, lãnh thổ, thời hạn hoặc nền tảng không?
- Có cần credit, đường dẫn chứng minh quyền dùng để phản hồi **Content ID/claim** hay hạn chế đưa file âm thanh rời vào công cụ khác không?
- Bản thu và bài nhạc do cùng một bên cấp phép hay có nhiều chủ sở hữu quyền?

Với **font**, kiểm tra điều kiện về nhúng font vào game/UI, chỉnh sửa, phân phối file font gốc và các thông báo đi kèm. Ví dụ, font theo **SIL Open Font License (OFL)** có các điều kiện riêng về phân phối, sửa đổi và tên font được bảo lưu; không suy mọi font tải “free for personal use” có thể đưa vào game thương mại.

Với hình ảnh **editorial use only**, model mang nhãn hiệu thật, ảnh người nổi tiếng, logo đội thể thao hoặc vật thể mô phỏng nhân vật có bảo hộ, cần kiểm tra thêm quyền thương mại, nhãn hiệu, hình ảnh và các quyền liên quan. Một license về file ảnh/mesh không luôn giải quyết các quyền đó.

### 3.5. Asset tạo bằng công cụ sinh nội dung

Với tài nguyên do dịch vụ tạo hình/âm thanh/3D bằng AI cung cấp, hãy ghi **tên công cụ/dịch vụ, gói dịch vụ, thời điểm xuất, điều khoản áp dụng, dữ liệu đầu vào liên quan và khả năng chứng minh nguồn gốc**. Quyền sử dụng output có thể khác nhau theo dịch vụ; không mặc định output luôn độc quyền hoặc luôn sạch mọi quyền bên thứ ba. Nếu đầu vào chứa tác phẩm của người khác, đầu ra phỏng theo nhân vật/nhãn hiệu hoặc file được tạo bởi công cụ có hạn chế sử dụng, cần thẩm định riêng.

Không đưa prompt chứa dữ liệu cá nhân, tài liệu nội bộ hay bí mật sản xuất vào sổ công khai. Sổ nội bộ có thể lưu mã tham chiếu đến bằng chứng được bảo vệ, thay vì sao chép toàn bộ thông tin nhạy cảm.

## 4. “Phạm vi được phép” phải khớp với các đầu ra của game

Một tài nguyên có thể xuất hiện ở nhiều nơi: Scene chơi thử, bản build Steam, bản mobile, asset bundle tải thêm, trailer hoặc source code được chia sẻ. Cần rà soát **từng kiểu phân phối thực tế**.

| Đầu ra | Câu hỏi cần trả lời |
| --- | --- |
| **Prototype nội bộ** | Tài nguyên có cho phép dùng để thử nội bộ bởi nhóm hiện tại không? |
| **Bản demo/public playtest** | Đây đã là hành vi công bố/phân phối chưa, có phát sinh yêu cầu credit hoặc giới hạn khác không? |
| **Game thương mại trên PC/mobile/console** | License có bao gồm sản phẩm thương mại và nền tảng phân phối cụ thể không? |
| **AssetBundle/Addressables/DLC** | Tài nguyên đóng gói tách ra có làm tăng khả năng bị sử dụng lại như file độc lập không, điều khoản có hạn chế không? |
| **Trailer/ảnh store page/quảng cáo** | Có quyền dùng hình, nhạc, logo, font trong nội dung quảng bá không? |
| **Livestream, gameplay video, soundtrack** | Phạm vi trình chiếu, phát bản ghi và phân phối soundtrack có được bao gồm không? |
| **Repository public / SDK / mod kit** | Có được phát tán mã nguồn, mesh, texture, clip âm thanh hoặc font dưới dạng có thể tái sử dụng không? |
| **Bàn giao cho publisher/contractor** | Người nhận và pháp nhân có quyền tiếp cận, sao chép, biên dịch hoặc chỉnh sửa asset không? |

**Phân biệt nhúng với bán lại:** một game build có texture trên môi trường không giống một thư mục `Assets/ThirdParty/` được phát cho người khác tái sử dụng. Nhiều license cho phép tích hợp tài nguyên trong sản phẩm cuối nhưng không cho phép tái phân phối file nguồn độc lập. Dù Unity build có thể bị trích xuất kỹ thuật, nhóm vẫn phải thực hiện các biện pháp phân phối phù hợp với điều khoản, không coi việc đóng gói là một quyền tự động.

**Giấy phép có thể đổi theo thời gian:** bản trên website hôm nay chưa chắc là phiên bản áp dụng lúc tải asset ba tháng trước. Lưu bằng chứng cấp phép cùng ngày nhận và cập nhật lại hồ sơ khi nâng phiên bản hoặc dùng tài nguyên trong bối cảnh mới.

## 5. Sổ đăng ký giấy phép: một nguồn dữ liệu truy vết

Không cần hệ thống phức tạp ở giai đoạn đầu, nhưng sổ đăng ký phải **trả lời được một câu hỏi thực tế**: “Asset này nằm ở đâu trong Unity, lấy từ ai, theo điều khoản nào, và chúng ta đã được phép dùng nó trong bản phát hành này chưa?”

### 5.1. Trường thông tin tối thiểu

| Trường | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| `assetId` | Mã quản lý duy nhất, không phụ thuộc tên file | `EXT-SFX-004` |
| `unityPath` | Đường dẫn asset/imported package hoặc GUID của Unity | `Assets/Game/ThirdParty/Audio/UI_Click.wav` |
| `title / creator / provider` | Tên tài nguyên, tác giả và nguồn cấp | `UI Click / Studio Demo / Library X` |
| `sourceUrl / productId` | Trang gốc, product ID hoặc commit/release | Link gốc của tài nguyên |
| `acquiredAt / version` | Thời điểm nhận, bản tải, package version | `2026-11-10 / v1.2` |
| `licenseId / licenseVersion` | License cụ thể | `CC BY 4.0`, `MIT` hoặc tên EULA |
| `evidenceRef` | Link nội bộ đến license snapshot, receipt, hợp đồng, file LICENSE | `licensing/evidence/EXT-SFX-004` |
| `allowedUses` | Phạm vi đã **kiểm tra** | Game PC/mobile thương mại; trailer cần kiểm tra riêng |
| `modifications` | Asset có đổi cắt, phối, màu, mesh hoặc code không | Cắt đầu/cuối và normalize audio |
| `attribution` | Nội dung credit và nơi hiển thị nếu cần | Credit trong Settings → Licenses |
| `owner / reviewStatus` | Ai chịu trách nhiệm và tình trạng kiểm tra | `Audio lead / APPROVED` |
| `usedBy / buildTargets` | Scene/Prefab/bản build sử dụng | `MainMenu.prefab / Windows, Android` |

Với asset tải từ marketplace, nên giữ **thông tin giao dịch** hoặc mã license trong kho bằng chứng có phân quyền, không chép số thẻ thanh toán, thông tin đăng nhập, hóa đơn chứa dữ liệu nhạy cảm vào Prefab hoặc repository public.

### 5.2. Mẫu hồ sơ để điền

Ví dụ YAML dưới đây là **dữ liệu giả định để thực hành, không phải chứng nhận quyền đối với bất kỳ asset thật nào**:

```yaml
assetId: EXT-SFX-004
title: UI_Click_01
unityPath: Assets/Game/ThirdParty/Audio/UI_Click_01.wav
provider: Example Audio Studio (hư cấu)
sourceUrl: https://example.invalid/ui-click
acquiredAt: 2026-11-10
assetVersion: "1.0"
licenseId: CC-BY-4.0
licenseEvidenceRef: INTERNAL-LIC/EXT-SFX-004
allowedUses:
  - Game PC/mobile thương mại (đã kiểm tra)
  - Trailer: PENDING_REVIEW
modifications: "Cắt khoảng lặng; normalize âm lượng"
attributionRequired: true
attributionLocation: "Settings > Credits & Licenses"
reviewOwner: "Audio lead"
reviewStatus: APPROVED_FOR_GAME_ONLY
usedBy:
  - Assets/Game/UI/MainMenu.prefab
```

Trường `reviewStatus` minh họa **duyệt cho bản game**, không có nghĩa “được phép dùng mọi nơi”. Khi muốn đưa cùng âm thanh vào quảng cáo, phải mở lại đánh giá mục `Trailer`, kể cả khi công cụ import hoạt động bình thường.

### 5.3. Lưu bằng chứng mà không làm phình Project

Với mỗi tài nguyên ngoài, lưu ít nhất một tham chiếu có thể kiểm tra tới:

1. Trang nguồn hoặc định danh gói/phiên bản, cùng tên tác giả/publisher.
2. Bản sao hợp lệ hoặc snapshot của **điều khoản tại thời điểm nhận** (tôn trọng điều kiện lưu trữ/chia sẻ của nhà cung cấp).
3. File license/NOTICE đi kèm asset và thông tin credit.
4. Hóa đơn/mã giao dịch hoặc văn bản cho phép riêng, nếu cần.
5. Danh sách sản phẩm, phiên bản build và các thay đổi do nhóm thực hiện.

Bằng chứng có thể nằm trong kho tài liệu nội bộ có phân quyền. Bản build chỉ cần chứa **những notice/credit phải cung cấp** theo license; không cần nhúng hóa đơn và hợp đồng bí mật vào game. Trong Git, giữ `.meta`/GUID khi di chuyển asset để hồ sơ provenance còn gắn đúng với tệp import.

## 6. Cổng kiểm soát trước và sau khi import

Quy trình nên có ba điểm kiểm soát, gắn vào workflow sản xuất thay vì đợi sát ngày phát hành:

```mermaid
flowchart TD
    R[Đề xuất dùng asset ngoài] --> S{Có nguồn và license rõ?}
    S -->|Không| H[HOLD: không tích hợp vào sản phẩm]
    S -->|Có| P{Phạm vi có khớp mục đích?}
    P -->|Không / chưa rõ| L[Xin quyền bổ sung hoặc thay thế]
    P -->|Có| I[Import vào Unity + tạo hồ sơ]
    I --> T[Test Prefab/Scene và lưu thay đổi]
    T --> C{Pre-release audit đạt?}
    C -->|Không| F[Khắc phục notice/quyền/bằng chứng]
    C -->|Có| B[Build + phát hành theo phạm vi đã duyệt]
```

### Gate A — Trước khi tải hoặc thêm vào Unity

- Tìm trang **nguồn chính thức hoặc nơi cấp phép đáng tin cậy**, không dựa chỉ vào trang re-upload.
- Xác minh giấy phép, publisher, người/đơn vị được cấp quyền, yêu cầu ghi công và quyền sửa đổi.
- Kiểm tra mục đích hiện tại: prototype, game bán tiền, trailer, source project cho publisher.
- Nếu không rõ, đánh dấu `HOLD` và dùng placeholder tự tạo thay vì để asset chưa được kiểm tra đi vào nhánh release.

### Gate B — Khi import, tạo Prefab và chỉnh sửa

- Đặt tài nguyên ngoài vào thư mục được quản lý, ví dụ `Assets/Game/ThirdParty/<Provider>/<Asset>/` hoặc một cấu trúc phân loại tương tự.
- Tạo hồ sơ license **cùng lúc import**, không chờ khi đã có hàng chục Scene phụ thuộc.
- Ghi thao tác chỉnh sửa: crop texture, nén/chuyển định dạng âm thanh, đổi màu model, remix nhạc, sửa shader, patch mã nguồn. Với license có điều kiện theo **tác phẩm chuyển thể**, ghi nhận thay đổi đặc biệt quan trọng.
- Gắn hồ sơ với GUID/path hoặc mã package, có người chịu trách nhiệm cập nhật khi reimport/upgrade.
- Đừng xóa file `LICENSE`/`NOTICE` khỏi package chỉ vì Unity runtime không dùng đến.

### Gate C — Trước build, gửi cửa hàng và marketing

- So danh sách asset sử dụng trong Scene, Prefab, Animator, AudioMixer, Addressables, package và plugin với sổ giấy phép; tìm tài nguyên **chưa đăng ký**.
- Xác minh từng dòng `APPROVED` cho **đúng kênh phát hành**; một approval nội bộ không chứng minh quyền làm trailer.
- Tạo nội dung credit/Third-Party Notices theo các license thực tế và kiểm tra **vị trí người dùng có thể xem**.
- Kiểm tra file package, nguồn mở và những thư viện đi kèm build, kể cả dependency gián tiếp nếu được phân phối.
- Xác nhận không vô tình đóng gói asset thô trong mod kit, source archive, downloadable sample hoặc public repository vượt phạm vi.
- Ghi mốc build/version đã được duyệt để khi thay asset có thể biết cần review lại.

## 7. Ví dụ tích hợp sổ giấy phép với Unity Editor

Đối với nhóm muốn theo dõi ngay trong Project, có thể dùng `ScriptableObject` làm hồ sơ cho mỗi asset ngoài. Đây là **công cụ quản lý thủ công**: Unity có thể cảnh báo thiếu dữ liệu, nhưng **không thể tự suy luận hoặc chứng thực quyền pháp lý chỉ từ metadata**.

### 7.1. Hồ sơ `ExternalAssetLicenseRecord.cs`

Đặt trong thư mục runtime phù hợp của dự án (hoặc assembly riêng nếu chỉ dùng nội bộ). ScriptableObject này chỉ chứa thông tin:

```csharp
using UnityEngine;

public enum ExternalAssetReviewStatus
{
    New,
    NeedsReview,
    ApprovedForDefinedScope,
    Blocked
}

[CreateAssetMenu(
    fileName = "ExternalAssetLicense_New",
    menuName = "GAME_UNITY/External Asset License")]
public sealed class ExternalAssetLicenseRecord : ScriptableObject
{
    public string assetId;
    public Object importedAsset;
    public string provider;
    public string sourceUrl;
    public string licenseNameAndVersion;
    public string evidenceReference;
    [TextArea] public string permittedUses;
    [TextArea] public string modifications;
    public bool attributionRequired;
    [TextArea] public string attributionText;
    public ExternalAssetReviewStatus reviewStatus;
}
```

Để áp dụng, tạo `External Asset License` trong Project, gán tham chiếu đến asset đã import và điền dữ liệu từ giấy phép thật. Không ghi giấy phép cụ thể chỉ vì tên file có chữ `free` hoặc `open`.

### 7.2. Audit những hồ sơ thiếu thông tin

Đặt `ExternalAssetLicenseAudit.cs` trong thư mục **Editor-only** hoặc assembly chỉ Include Platforms = Editor. Nếu dự án dùng `.asmdef`, assembly Editor phải tham chiếu assembly chứa `ExternalAssetLicenseRecord`.

```csharp
using UnityEditor;
using UnityEngine;

public static class ExternalAssetLicenseAudit
{
    [MenuItem("Tools/GAME_UNITY/Audit External Licenses")]
    public static void Run()
    {
        string[] guids =
            AssetDatabase.FindAssets("t:ExternalAssetLicenseRecord");

        int incomplete = 0;
        foreach (string guid in guids)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            ExternalAssetLicenseRecord record =
                AssetDatabase.LoadAssetAtPath<ExternalAssetLicenseRecord>(
                    path);

            if (record == null) continue;

            bool missingRequired =
                record.importedAsset == null ||
                string.IsNullOrWhiteSpace(record.assetId) ||
                string.IsNullOrWhiteSpace(record.provider) ||
                string.IsNullOrWhiteSpace(record.sourceUrl) ||
                string.IsNullOrWhiteSpace(record.licenseNameAndVersion) ||
                string.IsNullOrWhiteSpace(record.evidenceReference) ||
                string.IsNullOrWhiteSpace(record.permittedUses) ||
                (record.attributionRequired &&
                    string.IsNullOrWhiteSpace(record.attributionText));

            bool notApproved =
                record.reviewStatus !=
                    ExternalAssetReviewStatus.ApprovedForDefinedScope;

            if (!missingRequired && !notApproved) continue;

            incomplete++;
            Debug.LogWarning(
                "Cần rà soát license record: " + path +
                " | Missing fields: " + missingRequired +
                " | Not approved: " + notApproved,
                record);
        }

        Debug.Log(
            "Hồ sơ tìm thấy: " + guids.Length +
            "; hồ sơ cần xử lý: " + incomplete);
    }
}
```

**Giới hạn cần nói rõ:** công cụ này chỉ rà những **record đã được tạo**, không phát hiện asset ngoài nào chưa có record. Nó cũng không kiểm tra văn bản EULA, ngày hết hạn, tính xác thực publisher, việc một license có cho phép quảng cáo hay không, hoặc notice đã được đưa vào build chưa. Dù báo “0 hồ sơ cần xử lý”, nhóm vẫn phải đối chiếu danh sách tài nguyên thực với sổ và thực hiện review con người.

Trong dự án lớn, có thể thêm pipeline CI kiểm tra manifest license, danh sách dependency/package và điều kiện bản build. Không nên để một flag `ApprovedForDefinedScope` không chứa thông tin phạm vi được xem là phê duyệt vô điều kiện cho mọi lần phát hành sau này.

## 8. Ghi công và giữ notice đúng với cách phân phối

Khi license yêu cầu ghi công, hãy tạo một nơi nhận credit nhất quán, ví dụ **Settings → Credits / Third-Party Licenses** trong game, và một file notices kèm bản phân phối nếu cần. Một số license quy định giữ **toàn bộ văn bản giấy phép**, không thể thay bằng một dòng tên tác giả.

Ví dụ **minh họa** cho một âm thanh CC BY 4.0 từ tác giả hư cấu:

```text
"UI Click 01" — Example Audio Studio (tác giả minh họa).
Nguồn: https://example.invalid/ui-click
Giấy phép: CC BY 4.0
https://creativecommons.org/licenses/by/4.0/
Thay đổi: cắt khoảng lặng và chuẩn hóa âm lượng.
```

Đây chỉ là **mẫu cách trình bày**, không phải credit của asset thật. Với license yêu cầu văn bản NOTICE, lưu ý cách đưa vào sản phẩm/đính kèm bản phân phối theo điều khoản thực tế. Nếu cần credit ở store page, trong video hoặc README, kiểm tra riêng từng đầu ra.

**Không dùng sổ nội bộ làm thay thế credit người dùng:** một bảng chỉ có trong project private không phải thứ người chơi nhận được khi tải build. Ngược lại, credit hiện trong game không phải bằng chứng nhóm đã mua đúng license/seat cho tài nguyên cần trả phí.

## 9. Những lỗi dễ bỏ qua và cách xử lý

| Tình huống | Rủi ro | Cách xử lý |
| --- | --- | --- |
| “Free download” nhưng không thấy license | Không rõ ai cho phép điều gì | HOLD, tìm tác giả/chủ quyền hoặc thay asset. |
| Texture CC BY có credit trong ticket nhưng không có trong build | Không đáp ứng nghĩa vụ ghi công | Đưa credit đúng nội dung và nơi người dùng truy cập được. |
| Gói marketplace được đưa lên repo public | Có thể vi phạm giới hạn phân phối file gốc | Kiểm tra EULA; tách asset hoặc quản lý repo/private quyền truy cập. |
| Nhạc cho game được dùng làm trailer trả phí | Có thể vượt phạm vi quyền đồng bộ/quảng cáo | Xác minh license marketing, xin mở rộng hoặc thay nhạc. |
| Font “personal use only” trong game bán tiền | Có thể không được dùng thương mại | Chọn license thương mại phù hợp hoặc font khác. |
| Shader MIT được phát hành nhưng xóa license/copyright | Có thể thiếu notice bắt buộc | Giữ notice theo điều khoản khi phân phối. |
| Plugin có dependency GPL/AGPL không được ghi nhận | Có thể phát sinh nghĩa vụ copyleft chưa đánh giá | Kiểm kê dependency, hỏi người phụ trách pháp lý/kỹ thuật trước release. |
| File có CC BY-NC được dùng trong bản demo công khai có quảng cáo | Có nguy cơ vượt phạm vi NonCommercial | Không dựa vào việc demo miễn phí; thẩm định mục đích sử dụng. |
| Model có logo/nhân vật nổi tiếng dù file gắn CC0 | Có thể còn quyền thương hiệu/nhân vật riêng | Thẩm định quyền liên quan, không chỉ license mesh. |
| Tác giả thay license trên website | Không rõ bản quyền nào áp dụng lúc nhận | Giữ snapshot, thời điểm và điều khoản của bản đã cấp. |
| Artist chỉnh mesh/âm thanh nhưng hồ sơ ghi “không sửa” | Không phản ánh điều kiện đối với tác phẩm chuyển thể | Ghi thay đổi, kiểm tra lại nghĩa vụ và phạm vi. |
| Build mới thêm DLC nhưng record chỉ duyệt game gốc | Phạm vi sản phẩm/kênh mới chưa được xét | Mở review theo sản phẩm, nền tảng và hình thức phân phối mới. |
| Asset trong Scene đã xóa nhưng bản build vẫn chứa qua reference khác | Dữ liệu thực tế không trùng danh sách thủ công | Kiểm tra dependency, Addressables, AssetBundles và bản build. |

Với trường hợp chưa thể xác định quyền, hành động an toàn là **không đưa asset vào đầu ra công khai** cho đến khi hồ sơ được làm rõ. Nên dùng placeholder, tự sản xuất tài nguyên thay thế hoặc mua quyền rõ ràng thay vì cố giải thích một URL tải xuống là đủ.

## 10. Bài tập tình huống: một game Unity phát hành trên PC và mobile

Nhóm làm game hành động 3D, dự kiến có **bản PC bán tiền, bản mobile có quảng cáo và trailer trên mạng xã hội**. Các tài nguyên được đề xuất:

| Mã | Tài nguyên | Thông tin đầu vào |
| --- | --- | --- |
| A | Model chiến binh mua trên marketplace | Có trang giao dịch và EULA, chưa kiểm tra điều kiện chia sẻ cho contractor. |
| B | Texture đá | Ghi `CC0`, có trang nguồn và tên tác giả. |
| C | Tiếng nút UI | `CC BY 4.0`, tác giả và URL có đủ; đã được chỉnh âm lượng. |
| D | Nhạc nền | Chỉ ghi `CC BY-NC 4.0`; nhóm muốn dùng cho trailer và game bán tiền. |
| E | Font giao diện | Có file `OFL.txt`, nhóm định nhúng vào build và đổi tên font. |
| F | Shader C# / HLSL | Repository có `LICENSE` ghi MIT; code được chỉnh sửa. |
| G | Ảnh poster có người nổi tiếng | Trang nguồn ghi “editorial use only”; nhóm muốn làm quảng cáo. |

### Yêu cầu

1. Với mỗi mã A–G, đánh dấu **có thể tiếp tục sau khi đáp ứng nghĩa vụ**, **cần review thêm** hay **không dùng theo phương án dự kiến hiện tại**. Không suy rằng mọi asset tải được đều đã được duyệt.
2. Lập ít nhất sáu trường hồ sơ cho asset C và nêu một ví dụ credit có ghi thay đổi.
3. Chỉ ra những đầu ra cần kiểm tra riêng: PC, mobile có quảng cáo, trailer, repository dành cho contractor và source archive gửi publisher.
4. Nêu lý do bản build chứa model khác việc gửi nguyên FBX cho đối tác; giải thích vì sao asset E có thể cần điều kiện riêng khi đổi tên hoặc phân phối file font.
5. Thiết kế checklist kiểm tra trước ngày release, gồm một bước đối chiếu danh sách asset thực tế với registry và một bước duyệt người chịu trách nhiệm.

### Gợi ý tự đối chiếu

- **A:** không tự kết luận được quyền chuyển giao cho contractor; đọc EULA và điều kiện cấp phép của bên nhận.
- **B:** CC0 thường thuận lợi cho tái sử dụng, nhưng vẫn giữ nguồn và xem có quyền bên thứ ba/nhãn hiệu nào bị ảnh hưởng không.
- **C:** CC BY cần ghi công theo license áp dụng, dẫn license và mô tả chỉnh sửa; hồ sơ phải liên kết tới file Unity và bản build sử dụng.
- **D:** điều kiện NC không phù hợp để mặc nhiên dùng trong game bán tiền và hoạt động quảng bá thương mại. Chỉ tiếp tục nếu mua/nhận được một quyền khác phù hợp.
- **E:** kiểm tra OFL, điều kiện giữ notice và Reserved Font Name trước khi sửa tên/phân phối font; không chỉ dựa vào chữ “open”.
- **F:** giữ thông báo bản quyền/văn bản MIT theo điều khoản khi phân phối phần mềm chứa mã.
- **G:** không dùng cho quảng cáo theo thông tin “editorial use only” nếu chưa có quyền bổ sung phù hợp; quyền hình ảnh cá nhân có thể cần được xét riêng.

## 11. Checklist trước khi bàn giao sản phẩm

| Câu hỏi | Điều kiện đạt |
| --- | --- |
| Mọi asset ngoài có ID, nguồn và nhà cấp phép rõ không? | Có registry đối chiếu được với file/path/GUID hoặc package. |
| Có bản license/evidence tương ứng thời điểm nhận không? | Có đường dẫn bằng chứng đáng tin cậy và người quản lý. |
| Phạm vi được duyệt có đúng game, nền tảng và marketing không? | Mỗi đầu ra có thể phân biệt quyền và điều kiện. |
| Đã kiểm tra quyền sửa đổi và phân phối file gốc chưa? | Có quyết định về prefab/build, repository, partner, mod kit. |
| Đã giữ các notice/credit bắt buộc chưa? | Người dùng nhận được thông tin theo yêu cầu, license text được giữ khi cần. |
| Dependency phần mềm và plugin đã được kiểm kê chưa? | Có license/version/NOTICE cho cả thành phần được phân phối gián tiếp. |
| Asset mới hoặc bản cập nhật có được review lại không? | Pipeline import/reimport và checklist release có người chịu trách nhiệm. |
| Có trường hợp HOLD/BLOCKED còn lọt vào build không? | Không; mọi ngoại lệ được xử lý trước khi phát hành. |

**Ghi nhớ:** quản lý tài nguyên ngoài không dừng ở việc lưu đường dẫn download. Cần nối được **asset trong Unity → nguồn gốc → giấy phép/bằng chứng → phạm vi được phép → nghĩa vụ khi phân phối → người đã duyệt**. Khi quy trình này được áp dụng từ lúc import và kiểm tra lại trước mỗi bản build, nhóm giảm rủi ro phát hành sai quyền, giữ được khả năng truy vết khi thay asset và chủ động lựa chọn tài nguyên phù hợp với sản phẩm.
