# Phân biệt Content, Config, Source và các thư mục do công cụ sinh

> **Trọng tâm bài học:** Đọc một thư mục dự án Unreal theo vai trò của từng nhóm dữ liệu, chủ sở hữu và điều kiện để tái tạo nó. **Nguyên tắc cốt lõi:** trước khi loại một file khỏi bản bàn giao, phải biết file đó chứa công việc gốc, bằng chứng cần giữ hay sản phẩm có thể dựng lại từ đầu vào nào.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định thư mục gốc của dự án và phân biệt nó với bản cài Engine hoặc thư mục plugin.
2. Giải thích vai trò khác nhau của Content, Config, Source, Intermediate, Binaries, DDC và Saved.
3. Phân loại một thay đổi là nội dung dùng chung, thiết lập dự án, mã nguồn, đầu ra công cụ hay dữ liệu cục bộ cần giữ riêng.
4. Lập danh sách bàn giao cho dự án Blueprint và nhận ra điều kiện bổ sung khi có C++ hoặc plugin.
5. Kiểm tra một bản sao ở vị trí mới mà không dùng việc “máy cũ vẫn mở được” làm bằng chứng đủ.
6. Lập quyết định giữ riêng, bàn giao hoặc chưa xác minh cho autosave, nhật ký, dữ liệu người chơi, đầu vào build và binary không có nguồn để dựng lại.

Bài dùng tài liệu Unreal Engine 5.6 làm mốc thuật ngữ. Phiên bản, nền tảng và cách cài Engine của bạn có thể làm đường dẫn hoặc thư mục thực tế khác đi. Hãy ghi lại những gì đang có; không tự tạo các thư mục thiếu chỉ để cây dự án giống hình minh họa.

## 1. Bắt đầu từ câu hỏi: thứ gì là đầu vào?

Một thư mục dự án đang làm việc thường trộn ba lớp:

- **Dữ liệu cần để tiếp tục phát triển:** thiết kế, asset, thiết lập chung, code và các phụ thuộc được quản lý.
- **Kết quả công cụ đã xử lý:** đầu ra biên dịch, file trung gian, cache giúp lần làm việc sau nhanh hơn.
- **Dữ liệu của phiên hoặc của máy:** log, bố cục cá nhân, autosave, dấu vết lỗi và dữ liệu thử nghiệm.

Đây là cách phân loại phục vụ quyết định của bài, không phải ba thư mục bắt buộc của Unreal. Một thư mục có thể chứa nhiều lớp. Vì vậy, “do phần mềm tạo ra” chưa đủ để kết luận “không cần giữ”.

Hãy tự hỏi bốn câu trước một file:

1. Ai tạo hoặc thay đổi nó?
2. Nó phục vụ chỉnh sửa, chạy, tăng tốc hay điều tra?
3. Nếu thiếu, có thể tạo lại từ đâu và bằng công cụ nào?
4. Bản tạo lại có thay thế được giá trị đang cần giữ không?

Ví dụ, một log có thể được tạo lại bằng lần chạy mới, nhưng lần chạy mới không tái tạo đúng dấu vết của lỗi hôm qua. Tương tự, một autosave mới không thay thế được phần sửa chưa từng lưu vào asset gốc.

Một quy tắc vận hành tốt là ghi **vai trò trước, hành động sau**. Đừng đặt tên nhóm là “rác”; hãy ghi “cache có thể tái tạo, chưa cần bàn giao” hoặc “bằng chứng phiên lỗi, giữ riêng”.

## 2. Đọc cây thư mục từ đúng điểm gốc

### 2.1. Tìm dự án trước, tìm thư mục sau

Trong bài, `<ProjectRoot>` là thư mục chứa file dự án `GalleryProbe.uproject`. `<EngineRoot>` là vị trí bản cài Engine mà dự án dùng. Hai gốc có thể ở những ổ đĩa khác nhau.

Unreal có các tên thư mục xuất hiện ở cả Engine lẫn dự án, như Content và Config. Engine phục vụ nhiều dự án dùng cùng bản cài; thư mục dự án chứa phần của dự án cụ thể. Không tìm được asset trong project Content không có nghĩa asset đó đã mất. Nó có thể thuộc Engine hoặc một plugin. [Directory Structure của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-directory-structure?application_version=5.6) mô tả các gốc này.

Cây rút gọn dưới đây là **sơ đồ học tập**, không phải bộ file để chép nguyên rồi build:

```text
<ProjectRoot>/
├── GalleryProbe.uproject
├── Config/
│   ├── DefaultEngine.ini
│   └── DefaultGame.ini
├── Content/
│   └── Gallery/
│       ├── Maps/
│       │   └── L_GalleryProbe.umap
│       ├── Blueprints/
│       │   └── BP_DisplayStand.uasset
│       ├── Materials/
│       │   └── M_Blue.uasset
│       └── Textures/
│           └── T_Label.uasset
├── Source/                       [nhánh C++ nếu dự án có]
├── Plugins/                      [nếu có plugin đặt trong dự án]
├── Build/                        [nếu dự án có đầu vào build riêng]
├── Binaries/                     [đầu ra biên dịch, tùy cấu hình]
├── Intermediate/                 [file trung gian]
└── Saved/                        [dữ liệu cục bộ, phải phân loại]
```

Không có thư mục DerivedDataCache ngay dưới project vẫn có thể là bình thường. Hãy kiểm tra cấu hình cache thực tế thay vì suy ra rằng cache bị lỗi hoặc chưa từng được tạo.

### 2.2. Bản đồ ngắn để định hướng

| Nhóm | Câu hỏi đầu tiên |
|---|---|
| Content | Asset và map nào là công việc cần tiếp tục chỉnh sửa? |
| Config | Đây là mặc định chung hay ghi đè của một môi trường? |
| Source | Mã và quy tắc build nào giải thích hành vi? |
| Plugins | Phụ thuộc thuộc project hay bản cài Engine? |
| Build | Có tài nguyên hoặc cấu hình đầu vào cho việc dựng không? |
| Binaries | Có đủ nguồn và công cụ để tạo lại đúng bản này không? |
| Intermediate | Công cụ nào đã tạo những file trung gian này? |
| DDC | Cache đang nằm đâu, do ai quản lý, có thể tái tạo từ gì? |
| Saved | File nào là bằng chứng, bản phục hồi hoặc dữ liệu cần giữ riêng? |

Bảng này là danh sách câu hỏi của người kiểm kê. Nó chưa phê duyệt xóa, bỏ qua trong source control hoặc gửi cả thư mục cho người khác.

## 3. Content: công việc trong Editor và quan hệ tham chiếu

### 3.1. Blueprint cũng là nội dung cần bảo vệ

Blueprint, material, texture và map là các loại nội dung bạn có thể gặp khi làm việc trong Editor. Một số asset được tạo trực tiếp trong Unreal; một số được nhập từ công cụ ngoài. [Working with Content](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-content-in-unreal-engine?application_version=5.6) phân biệt các luồng tạo nội dung này.

Trong bài GalleryProbe:

- Map là nơi bố trí phòng trưng bày.
- Blueprint mô tả bệ hiển thị.
- Material tạo màu xanh cho bệ.
- Texture chứa nhãn dùng trong material.

Đó là các dữ kiện của ví dụ. Dù không có dòng C++ tự viết, làm mất Blueprint vẫn có thể làm mất logic của sản phẩm. Đừng xem một dự án Blueprint là “chỉ có hình ảnh”.

Ở Content Browser, đường dẫn package của map minh họa là `/Game/Gallery/Maps/L_GalleryProbe`. Ở đĩa, ví dụ dùng `Content/Gallery/Maps/L_GalleryProbe.umap`. Đây là hai cách nhận diện phục vụ hai công việc khác nhau; đừng dán đường dẫn hệ điều hành vào ô yêu cầu object path rồi kết luận map không tồn tại.

### 3.2. Đừng chỉ đếm tên file nhìn quen

Nếu bệ tham chiếu material và material tham chiếu texture, gửi riêng Blueprint không đáp ứng bài toán chỉnh sửa trọn vẹn. Danh sách bàn giao phải theo quan hệ sử dụng, không chỉ theo những file bạn vừa mở.

Với dự án dùng One File Per Actor, dữ liệu Actor có thể nằm ở các package ngoài file Level chính. Tên file mã hóa khó đọc không làm chúng trở thành file tạm. Cần xem tập thay đổi của Level trong công cụ phù hợp, không chỉ chọn một file `.umap`. [One File Per Actor](https://dev.epicgames.com/documentation/en-us/unreal-engine/one-file-per-actor-in-unreal-engine?application_version=5.6) giải thích cơ chế lưu này.

Đối với Virtual Assets, metadata và dữ liệu lớn có thể không ở cùng một nơi. Một bản sao đủ tên asset nhưng thiếu quyền truy cập payload chưa phải bản làm việc độc lập. DDC dùng để tăng tốc cũng không nên bị coi là nơi lưu bền vững duy nhất của dữ liệu gốc. [Virtual Assets Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-virtual-assets-in-unreal-engine?application_version=5.6) là tài liệu đối chiếu cho nhánh này.

Bài thực hành sau chọn project nhỏ, không bật các cơ chế đó. Nếu dự án thực có dùng, hãy bổ sung chúng vào danh mục phụ thuộc thay vì áp dụng nguyên danh sách tối giản.

### 3.3. File nhập vào không thay thế mọi nguồn sáng tác

Giả sử `T_Label.uasset` được nhập từ một ảnh thiết kế có nhiều lớp. Người nhận có thể dùng texture đã nhập để mở cảnh; điều đó chưa bảo đảm họ chỉnh được lớp chữ gốc.

Vì vậy, bài chọn hai gói khác nhau:

- **Gói tiếp tục làm việc trong Unreal:** asset, thiết lập và phụ thuộc phù hợp.
- **Gói tiếp tục sáng tác:** thêm nguồn ảnh, âm thanh, mô hình hoặc tài liệu cần để tái xuất nội dung.

Vị trí lưu nguồn sáng tác là quy ước của nhóm. Đừng tự chuyển mọi file nguồn vào Content chỉ vì muốn “gọn một chỗ”. Ghi đường dẫn và quyền truy cập trong phiếu bàn giao là đủ cho lượt kiểm kê này.

## 4. Config: ghi rõ tầng và phạm vi

Config sử dụng file `.ini`; cấu hình hiệu lực có thể đến từ nhiều tầng Engine, dự án, nền tảng và người dùng. Với giá trị đơn bị ghi đè trong cùng nhóm cấu hình, tầng nạp sau có thể thắng tầng trước; mảng có quy tắc hợp nhất riêng. [Configuration Files](https://dev.epicgames.com/documentation/en-us/unreal-engine/configuration-files-in-unreal-engine?application_version=5.6) trình bày hệ phân tầng và cú pháp.

Đừng suy ngược từ một ô trong giao diện rằng chỉ có duy nhất một file chứa giá trị đó. Trước khi bàn giao, xác định đây là thiết lập chung có chủ ý hay lựa chọn riêng của máy đang dùng.

Trong ca GalleryProbe, nhóm muốn project mở đúng phòng thử. Ví dụ cấu hình sau minh họa **đích đã thống nhất**, chỉ dùng khi map thực sự tồn tại đúng đường dẫn:

```ini
[/Script/EngineSettings.GameMapsSettings]
EditorStartupMap=/Game/Gallery/Maps/L_GalleryProbe.L_GalleryProbe
GameDefaultMap=/Game/Gallery/Maps/L_GalleryProbe.L_GalleryProbe
```

Đặt hai dòng này vào việc học để phân biệt map mở trong Editor và map mặc định cho game. [UGameMapsSettings](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/EngineSettings/UGameMapsSettings?application_version=5.6) mô tả hai thuộc tính đó. Chúng không xác nhận rằng dự án đã đóng gói, có đủ input hoặc chơi được.

Quy trình kiểm tra của bài:

1. Ghi giá trị hiện tại và file nào đổi khi lưu thay đổi có chủ đích.
2. Xem diff của đúng file cấu hình.
3. Kiểm tra không kèm thay đổi không liên quan.
4. Mở lại bản sao và quan sát giá trị hiệu lực.
5. Nếu khác dự kiến, điều tra tầng ghi đè; chưa chép đè hàng loạt.

**Quy tắc bảo mật của bài:** thiết lập chung không phải nơi công khai mật khẩu, token, khóa ký hay đường dẫn riêng tư không cần thiết. Bản bàn giao có thể mô tả tên biến hoặc nơi cấp quyền, nhưng không nhúng bí mật thật. Trước khi gửi diff hay log ra ngoài nhóm, rà lại nội dung và đối tượng nhận.

Nếu cần bí mật để build, ghi phụ thuộc đó là “được cấp qua kênh riêng đã phê duyệt”, không ghi “không cần” chỉ vì máy tác giả đang có sẵn.

## 5. Source: mã cần đọc khác đầu ra cần chạy

### 5.1. Dự án Blueprint không bắt buộc có code project tự viết

Một project chỉ dùng Blueprint có thể không có thư mục Source của project. Đó không phải bằng chứng bị mất dữ liệu. Hãy kiểm tra loại project và plugin mà nó phụ thuộc.

Khi dự án có code C++, nhánh Source chứa mã và các quy tắc build có liên quan. Cấu trúc module có thể dùng Public cho header cung cấp ra ngoài module và Private cho phần triển khai. `.Build.cs` mô tả module và phụ thuộc; `.Target.cs` mô tả target. [Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules?application_version=5.6) giúp đọc các thành phần này.

Ví dụ minh họa, không phải một module hoàn chỉnh để biên dịch:

```text
Source/
├── GalleryProbe.Target.cs
├── GalleryProbeEditor.Target.cs
└── GalleryProbe/
    ├── GalleryProbe.Build.cs
    ├── Public/
    │   └── DisplayLabelActor.h
    └── Private/
        └── DisplayLabelActor.cpp
```

Ở nhánh C++, câu hỏi bàn giao là: người nhận có đủ **mã, quy tắc, phụ thuộc và bộ công cụ phù hợp** để dựng phần cần dùng không? Có mỗi vài file `.cpp` chưa trả lời được câu hỏi đó.

### 5.2. File solution không phải toàn bộ hệ thống build

UnrealBuildTool dùng mô tả build của Unreal; file solution của IDE phục vụ thao tác lập trình và được sinh từ dự án. Vì thế, có `.sln` không bù được việc thiếu mã hoặc quy tắc module. Ngược lại, thiếu solution có thể là vấn đề cần sinh lại project files, chưa phải mất logic. [UnrealBuildTool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-build-tool-in-unreal-engine?application_version=5.6) giải thích sự độc lập này.

Trong bài:

- `DisplayLabelActor.cpp` là nơi cần xem khi điều tra hành vi do class đó cài đặt.
- `GalleryProbe.Build.cs` là một đầu vào cần kiểm tra khi phụ thuộc module không khớp.
- Solution sinh cho IDE là một tiện ích có thể tạo lại theo quy trình của đúng bản Engine.

Không sửa file sinh tự động chỉ để làm một lỗi biến mất trong phiên hiện tại. Hãy tìm đầu vào tạo ra nó và ghi lại nguyên nhân. Một bản sửa không sống qua lần sinh lại là tín hiệu bạn có thể đã sửa nhầm tầng.

## 6. Intermediate, Binaries và DDC: ba dạng đầu ra khác nhau

### 6.1. Intermediate lưu phần trung gian

Unreal tạo file trung gian trong quá trình xử lý hoặc build. Không dùng Intermediate làm nơi giữ duy nhất code tự viết, ảnh nguồn hay tài liệu công việc. Vai trò của nó nằm trong [Directory Structure](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-directory-structure?application_version=5.6).

Trong lượt kiểm kê này, chỉ ghi:

- Có thư mục hay không.
- Tác vụ nào vừa tạo hoặc thay đổi nó.
- Có file bất thường do người đặt nhầm hay không.
- Ai chịu trách nhiệm khi cần tái tạo.

Bài không yêu cầu xóa Intermediate để chứng minh khả năng tạo lại. Việc đó không giúp phân loại tốt hơn nếu bạn chưa có bản sao và đầu vào build đầy đủ.

### 6.2. Binaries có thể rất quan trọng với người không có nguồn

Binary là kết quả biên dịch, nhưng “đầu ra” không đồng nghĩa “luôn bỏ được”. Người chỉ nhận một plugin nhị phân có thể không có mã nguồn hoặc toolchain để dựng lại nó.

Unreal còn dùng thông tin phiên bản build để tránh nạp module không phù hợp. Không lấy một DLL từ bản cài khác hoặc sửa Build ID để ép vượt lỗi tương thích. Khi phân phối một tập binary, cần giữ tập hợp tương ứng thay vì nhặt từng file riêng lẻ. [Versioning of Binaries](https://dev.epicgames.com/documentation/en-us/unreal-engine/how-to-version-binaries-in-unreal-engine?application_version=5.6) giải thích quan hệ giữa executable, DLL và file `.modules`.

Quyết định của bài là:

- Có nguồn và quy trình build đã xác minh: có thể lập gói nguồn với bước dựng rõ ràng.
- Không có nguồn: ghi binary là phụ thuộc cần phân phối đúng phiên bản và đúng quyền.
- Chưa rõ: giữ nguyên bản gốc, đánh dấu phụ thuộc chưa giải quyết; chưa cắt bớt.

### 6.3. DDC tăng tốc chứ không lưu lịch sử công việc

Derived Data Cache chứa dữ liệu được tính từ asset để dùng nhanh hơn. Cache thiếu có thể làm lần mở hoặc xử lý đầu tiên lâu hơn; cache không thay thế asset gốc. DDC có nhiều backend và không nhất thiết nằm cạnh project. [Derived Data Cache](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-derived-data-cache-in-unreal-engine?application_version=5.6) mô tả cách tìm và tái tạo dữ liệu.

Ở đây, bạn không đổi cấu hình Zen, xóa cache dùng chung hay tải lại toàn bộ cache. Chỉ ghi backend và quyền truy cập nếu đó là điều kiện của bản làm việc.

Nếu máy B chờ xử lý shader lâu hơn máy A, có ít nhất hai giả thuyết cần tách: dữ liệu nguồn thiếu, hoặc nguồn đủ nhưng cache chưa có. Ghi log và trạng thái trước khi kết luận. “Mở chậm” chưa phải bằng chứng “bàn giao thiếu Content”.

## 7. Saved: không được gộp thành một quyết định xóa

Saved có thể chứa log, autosave và cấu hình phát sinh. Hãy phân loại theo file và nhu cầu giữ lại, thay vì áp dụng một quyết định cho toàn bộ thư mục.

Khi điều tra lỗi, crash report có thể cung cấp call stack, bối cảnh ứng dụng và log của thời điểm sự cố. Với Editor, Epic mô tả vị trí report trong `Saved/Crashes`. Đây là bằng chứng của một phiên cụ thể, không phải nguồn gameplay để đưa vào gói phát triển chung. [Crash Reporting](https://dev.epicgames.com/documentation/en-us/unreal-engine/crash-reporting-in-unreal-engine?application_version=5.6) giải thích nội dung đó.

Phiếu phân loại của bài:

| Loại dữ liệu nhìn thấy | Cách xử lý trong lượt bàn giao |
|---|---|
| Log của lỗi chưa điều tra xong | Giữ bản gốc riêng, tạo bản chia sẻ đã rà thông tin nhạy cảm |
| Autosave có thể chứa sửa chưa lưu | Đóng băng bản gốc để kiểm tra phục hồi trên bản sao |
| Thiết lập cá nhân | Ghi rõ không phải mặc định chung; không chép đè máy nhận |
| Dữ liệu chơi thử có giá trị | Giữ bản sao và mô tả phiên bản/ý nghĩa trước khi tái hiện |
| Đầu ra thử nghiệm đã có bản chính | Xác minh chủ sở hữu và thời hạn giữ; chưa xóa trong bài |

“Không đưa vào source control chung” và “không cần giữ” là hai quyết định khác nhau. Bạn có thể giữ report lỗi trong kho bằng chứng được kiểm soát mà không đưa nó vào nhánh asset.

Không tự gây crash để tạo dữ liệu cho bài. Nếu không có report, ghi “không có report trong bộ dữ liệu này”. Nếu log chứa đường dẫn cá nhân hoặc dữ liệu tài khoản, đừng gửi nguyên trạng cho một kênh công khai chỉ để chứng minh bạn đã tìm được nó.

## 8. Plugins và Build: kiểm tra ngoại lệ trước khi tối giản

### 8.1. Plugin có thể nằm ngoài project

Plugin có thể thuộc project hoặc bản cài Engine, có content, code hoặc cả hai. Vì vậy, chỉ chép thư mục Plugins của project không bảo đảm đã bao phủ mọi plugin mà project dùng. [Plugins](https://dev.epicgames.com/documentation/en-us/unreal-engine/plugins-in-unreal-engine?application_version=5.6) mô tả hai phạm vi và cấu trúc plugin.

Lập một hàng cho mỗi phụ thuộc cần thiết:

| Trường | Ví dụ học tập |
|---|---|
| Tên | VendorBadge |
| Chủ sở hữu | Nhà cung cấp giả định của ca |
| Nơi cài | Engine của máy A |
| Cách phân phối | Chỉ binary trong bộ dữ liệu ca |
| Nguồn C++ | Không được cung cấp |
| Điều kiện máy B | Đúng phiên bản tương thích, có quyền nhận/cài |
| Trạng thái | Chưa xác minh, chưa phê duyệt gói độc lập |

Không thay dòng “chưa xác minh” bằng “tắt plugin là xong”. Map hoặc Blueprint có thể phụ thuộc loại dữ liệu của plugin. Tắt nó là một thay đổi sản phẩm cần đánh giá, không phải thao tác dọn thư mục.

### 8.2. Build không đồng nghĩa Binaries

Build có thể chứa đầu vào phục vụ việc dựng theo nền tảng; Binaries là nơi gặp đầu ra biên dịch. Sự giống nhau trong tên không cho phép xem Build là bản sao thừa của Binaries. [Directory Structure](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-directory-structure?application_version=5.6) phân biệt hai vai trò.

Quy trình của bài: thấy file trong Build thì hỏi ai cung cấp nó, tác vụ nào cần nó và có bản nguồn ở đâu. Nếu liên quan ký hoặc phát hành, kiểm tra quyền truy cập và cách cấp bí mật riêng. Không đưa chứng thư hay khóa riêng vào một bản ZIP chia sẻ rộng chỉ vì muốn người nhận build ngay.

## 9. Một quy trình phân loại có điểm dừng

```mermaid
flowchart TD
    A["Chọn đúng project và ghi mốc"] --> B["Lập danh mục file và phụ thuộc"]
    B --> C{"File mang công việc gốc?"}
    C -- Có --> D["Giữ trong gói phát triển phù hợp"]
    C -- Không rõ --> E["Giữ nguyên và hỏi chủ sở hữu"]
    C -- Không --> F{"Cần làm bằng chứng hoặc phục hồi?"}
    F -- Có --> G["Giữ riêng với quyền truy cập phù hợp"]
    F -- Không --> H{"Có đủ đầu vào và cách tái tạo?"}
    H -- Chưa đủ --> E
    H -- Có --> I["Ghi là ứng viên không bàn giao"]
    D --> J["Tạo bản sao thử ở vị trí mới"]
    G --> J
    I --> J
    E --> K["Đánh dấu phụ thuộc chưa giải quyết"]
    J --> L["Kiểm tra asset, config và nhánh build"]
    L --> M{"Bằng chứng đủ theo mục tiêu?"}
    M -- Không --> K
    M -- Có --> N["Chốt danh mục và giới hạn xác nhận"]
```

“Ứng viên không bàn giao” là kết quả phân loại. Bài không thực hiện thao tác xóa file. Người có trách nhiệm với gói giao phải kiểm tra các ứng viên này trước khi áp dụng chính sách loại trừ thực tế.

Quy trình cũng có thể kết thúc bằng một kết quả chưa đạt có ích: đã biết chính xác phụ thuộc nào thiếu, ai có thể cấp và tiêu chí nào đang bị chặn.

## 10. Sản phẩm mẫu: bàn giao GalleryProbe mà không dọn nhầm

### 10.1. Dữ kiện và giới hạn

Nhóm làm một phòng trưng bày nhỏ. Mục tiêu lượt này là để người B tiếp tục chỉnh sửa phòng trên một bản làm việc khác, không phải phát hành trò chơi.

Dữ kiện học tập:

- A dùng Unreal 5.6 với một bản cài đã được nhóm xác định.
- Map đích là `/Game/Gallery/Maps/L_GalleryProbe`.
- Một `BP_DisplayStand` tham chiếu `M_Blue`; material tham chiếu `T_Label`.
- Có ảnh nguồn nhãn nằm trong kho sáng tác riêng.
- A có log của lần thử thất bại và một autosave chưa xác định có chứa sửa mới hay không.
- Nhánh cơ sở chỉ dùng Blueprint và asset có sẵn trong Engine.
- Nhánh mở rộng có code project C++; nhánh này chỉ được nghiệm thu build khi bộ công cụ phù hợp đã sẵn sàng.
- Một đề xuất thứ ba muốn dùng VendorBadge, plugin nhị phân chỉ có trên bản cài Engine của A.

Đây là các nhánh độc lập để tập quyết định. Không cộng plugin VendorBadge vào nhánh cơ sở rồi báo nhánh cơ sở thiếu phụ thuộc. Không xem cây Source minh họa ở trên là toàn bộ code đã được cung cấp.

### 10.1a. Dựng bộ dữ liệu nhỏ nếu chưa có project mẫu

Không dùng project đang làm việc thật để dựng bộ thử. Người học có thể tạo nhánh Blueprint cơ sở theo recipe sau; đây là hướng dẫn để thực hiện, không phải báo cáo tác giả đã chạy thành công.

1. Tạo một project Games → Blank, chọn Blueprint, tên `GalleryProbe`, ở vị trí học tập mới. Ghi đúng bản Engine đang dùng và không tải thêm asset bên ngoài. Xem cách chọn project/template trong [Create your First Project](https://dev.epicgames.com/documentation/en-us/unreal-engine/create-your-first-project-in-unreal-engine?application_version=5.6).
2. Dùng một Level nhỏ không World Partition cho bộ thử này; có thể chọn mẫu Basic phù hợp trong phiên bản đang dùng. Lưu thành `/Game/Gallery/Maps/L_GalleryProbe`. Ghi tên mẫu và trạng thái external actors; nếu cấu trúc thực khác giả định, bổ sung file cần thiết vào danh mục, không tự bỏ.
3. Trong công cụ vẽ ảnh bất kỳ, tạo một PNG 32 × 32 pixel: nền xanh, một ô vuông trắng ở giữa. Giữ file gốc ngoài project trong kho sáng tác của bài. Import bản ảnh vào `/Game/Gallery/Textures`, đặt asset là `T_Label`.
4. Tạo material `M_Blue` trong `/Game/Gallery/Materials`. Thêm Texture Sample tham chiếu `T_Label`, nối RGB tới Base Color; giữ mặc định thông thường cho các đầu vào khác. Apply và Save. [Material Editor Guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-editor-user-guide?application_version=5.6) giải thích luồng tạo, nối và lưu material.
5. Tạo Blueprint class Actor `BP_DisplayStand` trong `/Game/Gallery/Blueprints`. Thêm Static Mesh Component, chọn Cube có sẵn của Engine và gán `M_Blue` vào material slot. Compile, Save; ghi package path của Cube đang chọn để người nhận biết phụ thuộc Engine.
6. Đặt một instance vào map, gán nhãn `Stand_Probe`, Location (0, 0, 50), Rotation (0, 0, 0), Scale (1, 1, 1). Lưu asset và map. Lượt này kiểm tra danh tính và tham chiếu, không nghiệm thu kích thước, collision hoặc gameplay.
7. Đặt Editor Startup Map và Game Default Map tới map thử trong Maps & Modes của Project Settings. Rà phần thay đổi Config; không sửa Engine Config.
8. Mở từng asset để kiểm tra chuỗi map → Blueprint → material → texture, rồi đóng project để tạo mốc. Nếu chưa có log lỗi hoặc autosave cần phục hồi, ghi chúng là tình huống giả định khi giải bảng, không tự gây sự cố để tạo cho đủ.

Sau bước 8, bạn có bộ dữ liệu cụ thể cho nhánh Blueprint. Nhánh C++ và VendorBadge chỉ dùng để tập quyết định phụ thuộc khi chưa có project mở rộng thật; không giả báo đã build hoặc đã cài plugin. Các thư mục mẫu tự sinh thêm được kiểm kê theo vai trò, không bị loại chỉ vì không xuất hiện trong cây rút gọn.

### 10.2. Đầu ra bắt buộc

Lượt phân loại phải tạo được:

1. Danh mục đầu vào phát triển và nơi lưu nguồn sáng tác.
2. Danh mục dữ liệu phiên cần giữ riêng.
3. Danh mục cache/đầu ra công cụ và điều kiện tái tạo.
4. Phiếu môi trường, plugin và giới hạn kiểm tra.
5. Bằng chứng đọc lại bản sao, hoặc mô tả chính xác vì sao chưa thực hiện được.

Các file báo cáo do người học tạo được đặt ngoài project thử để không nhầm chúng với đầu vào Unreal. Bài không yêu cầu một tên folder báo cáo cố định.

### 10.3. Bước A: ghi mốc trước khi làm bản sao

1. Xác nhận `GalleryProbe.uproject` thuộc đúng workspace.
2. Ghi nhánh/revision nếu có source control; nếu chưa có, ghi thời điểm và cách tạo snapshot.
3. Xem có thay đổi chưa lưu hay không. Lưu phần đã được người phụ trách quyết định giữ; phần còn đang phân vân phải được ghi rõ, không tự bỏ.
4. Đóng Editor trước khi tạo snapshot đĩa theo quy trình của nhóm.
5. Để nguyên bản gốc. Mọi thử nghiệm mở lại được thực hiện trên bản sao.

Nguồn kiểm soát phiên bản giúp phân biệt file đã lưu cục bộ với phần đã được chia sẻ cho nhóm. Lưu trong Editor chưa đồng nghĩa đã submit; khi đồng bộ qua công cụ ngoài, cần chú ý file đang mở. [Source Control Inside Unreal Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-source-control-in-the-unreal-editor?application_version=5.6) là tài liệu đối chiếu.

### 10.4. Bước B: điền danh mục trước khi đóng gói

Bảng dưới là **đáp án tham chiếu từ dữ kiện ca**, không phải kết quả quét một máy thật.

| Mục | Nhóm quyết định | Lý do và điều kiện |
|---|---|---|
| GalleryProbe.uproject | Đầu vào dự án | Giữ để nhận diện và mở đúng project |
| Config/DefaultEngine.ini | Thiết lập chung | Giữ thay đổi map đã thống nhất; xem diff |
| Config/DefaultGame.ini nếu hiện có | Thiết lập chung cần rà | Không loại chỉ vì chưa đọc; chỉ gửi phần phù hợp |
| Content/Gallery | Nội dung phát triển | Giữ map và chuỗi asset tham chiếu của ca |
| Ảnh nguồn nhãn | Nguồn sáng tác riêng | Ghi vị trí và quyền truy cập; không nhầm với texture đã nhập |
| Source và quy tắc target/module | Chỉ nhánh C++ | Giữ toàn bộ đầu vào liên quan, không chỉ file đang sửa |
| Build của project nếu có | Đầu vào cần rà | Kiểm kê theo nền tảng; tách bí mật cần cấp riêng |
| Log lỗi của A | Bằng chứng riêng | Giữ nguyên bản; chia sẻ bản đã rà khi cần |
| Autosave chưa rõ nội dung | Bản phục hồi cần giữ | Chưa được loại trước khi đối chiếu trên bản sao |
| Intermediate và cache đã nhận diện | Đầu ra có điều kiện | Không dùng làm nguồn; ghi tác vụ và điều kiện tái tạo |
| Binaries project | Phụ thuộc quyết định theo nhánh | Chọn gói nguồn hay gói binary có chủ đích |
| VendorBadge ở Engine của A | Ngoại lệ nhánh plugin | Chưa có nguồn; phải xác minh phân phối và tương thích |

Nếu không đủ dữ kiện cho một dòng, giữ trạng thái “chưa xác minh”. Một danh mục trung thực có dòng chưa xác minh tốt hơn danh mục toàn dấu đạt nhưng dựa vào suy đoán.

### 10.5. Bước C: tạo bản sao kiểm tra mà không thay bản gốc

Dùng một vị trí mới, tránh trùng tên đường dẫn với project đang mở. Phân biệt:

- **Bản bảo toàn:** đủ dữ liệu để quay về mốc đã ghi, quyền truy cập phù hợp.
- **Bản làm việc thử:** dùng danh mục đã chọn để kiểm tra khả năng tiếp tục phát triển.
- **Gói gửi đi:** chỉ tạo sau khi kết quả kiểm tra và audience đã rõ.

Không thử tiết kiệm dung lượng ngay trên bản bảo toàn. Nếu công cụ sao chép báo thiếu quyền, file đang bị giữ hoặc lỗi đọc, ghi lại đường dẫn và dừng chốt gói. Có thư mục đích không đồng nghĩa đã chép đủ.

Với dữ liệu lớn dùng công cụ kiểm soát phiên bản, kiểm tra người nhận có nhận được nội dung file thật, không chỉ metadata hoặc chỉ mục. Chỉ đánh dấu đạt sau khi công cụ xác nhận và asset được kiểm tra ở ngữ cảnh cần dùng.

### 10.6. Bước D: kiểm tra nhánh Blueprint

Trên bản làm việc thử:

1. Mở đúng `.uproject` bằng bản Engine đã xác định.
2. Xác nhận đường dẫn project đang mở là bản thử, không phải bản gốc.
3. Kiểm tra có thiếu plugin bắt buộc hoặc báo lỗi tải nội dung hay không.
4. Mở map `L_GalleryProbe`.
5. Tìm đúng bệ; mở Blueprint và xem tham chiếu tới material.
6. Từ material, kiểm tra đúng texture nhãn.
7. Đối chiếu map mở mặc định với cấu hình đã thống nhất.
8. Ghi thời gian chờ cache riêng với lỗi thiếu nguồn.
9. Đóng rồi mở lại bản thử, kiểm tra phần đã lưu vẫn đúng.

Những bước này xác nhận phạm vi mở/chỉnh sửa của ca. Chúng chưa chứng minh gameplay đúng, dữ liệu người chơi được nâng cấp an toàn hoặc bản đóng gói đạt chất lượng.

Nếu không có Unreal để thực hiện, chỉ được ghi `NOT RUN` kèm lý do. Việc đọc đúng bảng phân loại không chuyển các bước runtime thành `PASS`.

### 10.7. Bước E: kiểm tra thêm cho nhánh C++

Nhánh này có phần code project thực sự, không chỉ cây ví dụ của bài.

- Ghi bản Engine, platform, compiler/toolchain và target cần dựng.
- Xác nhận có đủ code và quy tắc project/module liên quan.
- Sinh project files bằng quy trình của đúng môi trường khi cần.
- Dựng target đã chọn bằng quy trình đã thống nhất.
- Ghi kết quả build và lỗi đầu tiên có liên quan.
- Chỉ sau build phù hợp mới kiểm tra mở project và nội dung theo nhánh Blueprint.

Nếu máy B chưa có toolchain, kết quả là `BLOCKED: TOOLCHAIN`, không phải “Source sai”. Nếu thiếu code plugin không thể tạo lại binary, kết quả là `BLOCKED: PLUGIN_DISTRIBUTION`, không sửa Build ID để ép nạp.

### 10.8. Phiếu bàn giao đã điền theo mức bằng chứng hiện có

Ví dụ JSON sau là **phiếu quyết định mẫu**, không phải log đã chạy. Các kiểm tra cần Unreal giữ trạng thái chưa chạy.

```json
{
  "project": "GalleryProbe",
  "goal": "continue_editing",
  "branch": "blueprint_base",
  "engine_reference": "Unreal Engine 5.6, exact installation to be recorded",
  "map": "/Game/Gallery/Maps/L_GalleryProbe",
  "required_content": [
    "/Game/Gallery/Maps/L_GalleryProbe",
    "/Game/Gallery/Blueprints/BP_DisplayStand",
    "/Game/Gallery/Materials/M_Blue",
    "/Game/Gallery/Textures/T_Label"
  ],
  "separate_preservation": [
    "original_error_log",
    "unreviewed_autosave",
    "label_art_source_location"
  ],
  "runtime_checks": "NOT RUN",
  "cpp_build": "NOT APPLICABLE TO THIS BRANCH",
  "vendor_plugin_branch": "BLOCKED: DISTRIBUTION NOT VERIFIED",
  "original_workspace_modified": false,
  "validation_plan": [
    {
      "check": "OPEN_COPY",
      "expected": "Mở đúng project bản thử bằng Engine đã xác định; không thiếu plugin bắt buộc",
      "observed": "NOT RUN"
    },
    {
      "check": "REFERENCE_CHAIN",
      "expected": "Stand_Probe dùng BP_DisplayStand; Blueprint dùng M_Blue; material dùng T_Label",
      "observed": "NOT RUN"
    },
    {
      "check": "CONFIG_EFFECTIVE",
      "expected": "Map khởi động Editor và map mặc định game đều trỏ tới L_GalleryProbe",
      "observed": "NOT RUN"
    },
    {
      "check": "REOPEN",
      "expected": "Đóng và mở lại bản thử vẫn đọc được map, asset và cấu hình đã lưu",
      "observed": "NOT RUN"
    }
  ],
  "handoff_decision": "NOT VERIFIED: runtime checks pending"
}
```

Khi người học thực hiện, bổ sung bản cài cụ thể, mốc snapshot, kết quả từng bước và vị trí bằng chứng. Các đường dẫn trong `required_content` là package path để đối chiếu trong Unreal, không phải bốn file duy nhất cần chép: vẫn phải giữ `.uproject`, Config, các phụ thuộc Engine đã ghi và đầu vào theo đúng nhánh. Mỗi hàng `validation_plan` có đích mong đợi riêng; chỉ thay `observed` bằng kết quả thực tế kèm vị trí bằng chứng sau khi chạy phép kiểm đó. Không đổi cả phiếu thành đạt chỉ vì một kiểm tra thành công. Nếu mở được project nhưng `T_Label` thiếu, nhánh Blueprint chưa đạt: quay lại danh mục tham chiếu và bản bảo toàn để bổ sung nguồn hợp lệ, không xóa cache hoặc tắt plugin nhằm che lỗi.

### 10.9. Vì sao chia gói và nhánh như vậy?

1. **Giữ bản bảo toàn riêng:** một thử nghiệm bàn giao thiếu file không làm mất dữ liệu cần quay lại.
2. **Tách bằng chứng phiên khỏi đầu vào chung:** người nhận đúng người có thể điều tra lỗi mà không kéo log cá nhân vào mọi bản checkout.
3. **Tách nhánh Blueprint/C++/plugin:** mỗi nhánh có điều kiện khác nhau; lỗi toolchain không bị đổ cho Content.
4. **Kiểm tra ở đường dẫn mới:** giảm khả năng vô tình dùng tài nguyên hoặc trạng thái cục bộ của bản gốc rồi tưởng gói đã tự đủ.

Đây là thiết kế kiểm tra cho bài. Nó không chứng minh một chiến lược backup phù hợp cho mọi studio hoặc mọi quy mô dự án.

## 11. Tiêu chí nghiệm thu lượt phân loại

| Mã | Điều kiện quan sát được |
|---|---|
| F01 | Xác định đúng ProjectRoot, Engine được dùng và bản gốc/bản thử |
| F02 | Mỗi mục có vai trò, nơi giữ và điều kiện tái tạo hoặc lý do bảo toàn |
| F03 | Chuỗi map → Blueprint → material → texture của ca được kiểm tra hoặc ghi chưa chạy |
| F04 | Config chung được rà diff; không nhầm với lựa chọn cá nhân |
| F05 | Nhánh C++ có mô tả code, build rules, target và toolchain nếu áp dụng |
| F06 | Plugin Engine của A không bị bỏ sót trong nhánh có dùng plugin |
| F07 | Autosave và log chưa giải quyết được giữ riêng; không bị gọi chung là cache |
| F08 | Không có bí mật thật trong bản chia sẻ và danh sách người nhận phù hợp |
| F09 | Bản gốc không bị dọn; bản sao và kết quả đọc lại có mốc |
| F10 | PASS, FAIL, BLOCKED, NOT RUN được dùng đúng theo bằng chứng |

F03 có thể “hoàn thành ghi nhận” bằng trạng thái chưa chạy, nhưng gói làm việc chưa đạt mục tiêu mở/chỉnh sửa khi các bước đó vẫn `NOT RUN`. Phân biệt **hoàn tất báo cáo** và **xác nhận gói dùng được** để không báo quá mức.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Hệ quả có thể thấy | Cách sửa có điểm kiểm chứng |
|---|---|---|
| Chép Content rồi gọi đó là toàn bộ project | Người nhận không có cấu hình hoặc mô tả dự án cần dùng | Lập lại danh mục từ ProjectRoot; mở bản thử và đối chiếu phụ thuộc |
| Project Blueprint không có Source nên tự tạo Source rỗng | Tạo cảm giác đủ cấu trúc nhưng không giải quyết vấn đề nào | Kiểm tra loại project và plugin; ghi không áp dụng nếu đúng |
| Xóa toàn bộ Saved để giảm dung lượng | Mất log cũ hoặc bản phục hồi chưa xem | Giữ nguyên bản; phân loại từng nhu cầu trước khi chọn gói |
| Có DLL nên cho rằng không cần biết bản Engine | Module có thể không nạp đúng | Ghi provenance của tập binary, kiểm tra tương thích và quy trình cung cấp |
| Sửa file sinh rồi không tìm đầu vào | Thay đổi mất khi công cụ sinh lại | Lần theo tác vụ tạo file; sửa nguồn hoặc build rule phù hợp |
| Bỏ Build vì tưởng là tên khác của Binaries | Thiếu đầu vào nền tảng hoặc quy trình dựng | Kiểm kê nội dung, chủ sở hữu và vai trò trước khi loại |
| Không thấy DDC trong project nên báo thiếu thư mục | Chẩn đoán sai một cấu hình cache hợp lệ | Xem backend đang dùng; tách lỗi cache với lỗi asset |
| Copy thiết lập cá nhân sang mọi máy | Máy nhận có hành vi khác dự kiến hoặc mất lựa chọn riêng | Phân biệt mặc định chung với override; thử từng thay đổi có ghi mốc |
| Chỉ lưu cục bộ rồi báo đồng đội đã nhận | Máy khác vẫn thấy phiên bản cũ | Kiểm tra trạng thái submit/sync của công cụ thực tế |
| Gói plugin chỉ có binary nhưng loại Binaries theo mẫu ignore | Không còn đầu vào để dựng, cũng không còn output để nạp | Giữ dependency đúng phiên bản hoặc xin cách phân phối được phê duyệt |
| Thấy cửa sổ project mở rồi báo hoàn tất | Chưa phát hiện texture thiếu, config sai hoặc code chưa build | Dùng F01–F10 và bước kiểm tra theo đúng nhánh |
| Gửi log nguyên bản ra ngoài nhóm | Lộ thông tin không cần thiết | Giữ bản gốc có kiểm soát, rà bản chia sẻ và xác nhận người nhận |

## 13. Bài thực hành

### Bài 1. Phân loại tám mục

Một snapshot có:

1. `Content/Studio/BP_Stand.uasset`.
2. `Config/DefaultInput.ini` với thay đổi input nhóm đã thống nhất.
3. `Source/Studio/Studio.Build.cs`.
4. Một file do công cụ sinh trong `Intermediate`.
5. Log của lỗi chỉ xảy ra một lần.
6. Autosave chưa đối chiếu với bản đã lưu.
7. Plugin chỉ có binary và chưa cung cấp source.
8. Dữ liệu DDC đã xác định backend và có đầy đủ asset nguồn.

Với mỗi mục, ghi vai trò, nơi giữ trong lượt này và một điều kiện cần trước khi loại khỏi gói. Không trả lời chỉ bằng “giữ/xóa”.

### Bài 2. Hai project cùng thiếu Source

Project A chỉ có Blueprint tự tạo và dùng Engine chuẩn. Project B có một plugin code đặt trong Engine của máy tác giả, project Content tham chiếu class của plugin. Cả hai không có Source của project.

Hãy viết kết luận riêng cho A và B. Thông tin nào còn thiếu trước khi quyết định gói của B dùng được trên máy khác?

### Bài 3. Đọc phiếu sai

Một phiếu bàn giao ghi:

```text
Content copied: YES
Source found: NO
Saved removed: YES
Engine plugin dependencies: NOT CHECKED
Project opens on author machine: YES
Handoff result: PASS
```

Chỉ ra ít nhất bốn kết luận chưa có cơ sở hoặc hành động cần xem lại. Viết lại kế hoạch kiểm tra thành sáu bước, bắt đầu từ bảo toàn dữ liệu và kết thúc bằng kết quả có mức bằng chứng rõ.

### Bài 4. Một DLL và một file map

Bạn nhận một file map và DLL của plugin VendorBadge. Không có mô tả project, không biết chính xác bản Engine, không có source plugin và chưa biết quyền nhận bản phân phối.

Bạn có nên tìm cách ép nạp DLL bằng cách đổi thông tin Build ID không? Hãy lập một phiếu phụ thuộc tối thiểu, nêu điều kiện đạt và trạng thái hiện tại. Không đưa DLL lạ vào bản cài Engine đang làm việc.

### Bài 5. Phân biệt lỗi nguồn, cache và môi trường

Máy B có đủ danh mục Content theo snapshot, nhưng lần mở đầu xử lý lâu. Nhánh C++ chưa build được vì compiler chưa sẵn sàng. Một log ở máy A vẫn chưa được phân tích.

Viết ba kết luận độc lập cho ba hiện tượng đó. Mỗi kết luận cần một giả thuyết hợp lý, dữ liệu phải thu và một điều không được khẳng định vội.

## 14. Câu hỏi tự kiểm tra

Trả lời trước khi mở phần gợi ý:

1. Vì sao “file do Unreal tạo” không đồng nghĩa “có thể bỏ mà không mất giá trị”?
2. Một project không có Source có luôn là project thiếu không?
3. Vì sao một file solution không thay thế được mã và build rules?
4. DDC đầy đủ có thay thế được asset gốc và nơi lưu payload bền vững không?
5. Vì sao không nên quyết định đồng loạt cho toàn bộ Saved?
6. Gói mở được ở máy tác giả đã đủ bằng chứng người khác tiếp tục chỉnh sửa được chưa?
7. Build và Binaries cần được hỏi khác nhau ở điểm nào?
8. Khi nào câu trả lời đúng của một bước kiểm tra là NOT RUN hoặc BLOCKED?

<details>
<summary>Đáp án gợi ý Bài thực hành 1–5</summary>

**Bài 1.**

| Mục | Lập luận mẫu |
|---|---|
| Blueprint | Công việc phát triển; giữ cùng phụ thuộc, không thể coi là cache |
| DefaultInput.ini | Thiết lập chung theo dữ kiện; rà diff và giữ phần được thống nhất |
| Build.cs | Đầu vào mô tả module; giữ với Source liên quan |
| File Intermediate | Ứng viên không bàn giao nếu đúng file sinh, không chứa công việc đặt nhầm và có cách tạo lại |
| Log hiếm | Bằng chứng phiên; giữ riêng trước khi điều tra, bản mới không thay thế được sự kiện cũ |
| Autosave | Bản phục hồi tiềm năng; bảo toàn rồi đối chiếu trên bản sao |
| Plugin binary-only | Phụ thuộc chưa thể tự dựng; phải giữ/cấp bản tương thích có quyền phân phối, không loại theo mẫu chung |
| DDC | Cache tăng tốc; có thể chọn không kèm nếu điều kiện tái tạo và quyền truy cập đủ, chưa cần xóa cache thật |

**Bài 2.** A có thể hợp lệ dù không có Source, theo đúng phạm vi đã cho. B có code ngoài project; thiếu Source của project không giúp kết luận plugin đã được cung cấp. Cần tên và phiên bản plugin, nơi cài, bản Engine/platform tương thích, nguồn hoặc binary phân phối đầy đủ, quyền cài và cách xác minh map/Blueprint dùng class đó trên máy nhận. Không tắt plugin như một thao tác dọn.

**Bài 3.** Bốn điểm tối thiểu: copy Content chưa chứng minh gói đủ; thiếu Source phải xét loại dự án; xóa Saved có thể mất bằng chứng/phục hồi; plugin chưa kiểm tra là phụ thuộc bỏ ngỏ; mở trên máy tác giả chưa kiểm tra môi trường nhận. Kế hoạch sáu bước: (1) giữ bản bảo toàn và ghi mốc; (2) kiểm kê ProjectRoot/Engine và dữ liệu phiên; (3) phân loại Content/Config/code/build; (4) lập danh sách plugin và điều kiện môi trường; (5) kiểm tra trên bản sao mới theo đúng nhánh; (6) ghi kết quả từng bước, giới hạn và phần đang bị chặn. Chưa đủ bằng chứng thì rút nhãn PASS.

**Bài 4.** Không ép Build ID. Phiếu cần tên plugin, nhà cung cấp, phiên bản/build hỗ trợ, platform, bộ binary đầy đủ hoặc cách dựng, quyền phân phối, nơi cài được hướng dẫn và project thực dùng nó. Điều kiện đạt là bản cung cấp có provenance, tương thích và vượt kiểm tra của phạm vi bàn giao. Hiện tại là BLOCKED vì thiếu thông tin và phương thức phân phối, chưa phải lỗi đã được chẩn đoán của map.

**Bài 5.** Thứ nhất, mở chậm có thể liên quan cache chưa có; thu log và tiến trình xử lý, chưa kết luận mất Content. Thứ hai, thiếu compiler là vấn đề môi trường của nhánh C++; ghi toolchain cần dùng, chưa kết luận code biên dịch sai. Thứ ba, log cũ là bằng chứng chưa giải quyết; giữ riêng và điều tra theo bối cảnh, chưa xem nó là file thừa chỉ vì project mở được hôm nay. Ba trạng thái không được gộp thành một chữ FAIL hoặc PASS cho mọi việc.

</details>

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–8</summary>

1. Giá trị có thể là bản phục hồi hoặc dấu vết của một sự kiện, không chỉ công thức tái tạo file. Tạo một log mới không phục hồi được log cũ.
2. Không. Cần xét Blueprint, code project và plugin. Cấu trúc hợp lệ phụ thuộc loại dự án thực tế.
3. Solution là cách IDE trình bày project; đầu vào build cần mã và mô tả phụ thuộc/target thích hợp. Có tên file trong IDE không bảo đảm có nội dung nguồn.
4. Không. Cache phục vụ tăng tốc; nguồn và lưu trữ payload bền vững vẫn cần đúng theo cấu hình dự án.
5. Saved là nơi có thể trộn dữ liệu khác vai trò. Quyết định theo nhu cầu giữ, phiên và chủ sở hữu từng nhóm file.
6. Chưa. Máy tác giả có thể đang cung cấp plugin, cache, config cục bộ hoặc tài nguyên ngoài gói. Cần kiểm tra bản sao và điều kiện máy nhận.
7. Với Build, hỏi đầu vào nào phục vụ dựng; với Binaries, hỏi đầu ra nào được tạo từ đâu và có tái tạo/phân phối đúng được không. Không loại cả hai vì tên gần nhau.
8. NOT RUN khi chưa thực hiện phép kiểm. BLOCKED khi đã xác định điều kiện còn thiếu ngăn phép kiểm, như toolchain hoặc plugin. Cả hai cần lý do và không được đổi thành PASS theo suy đoán.

</details>

## 15. Checklist nghiệm thu bản bàn giao

- [ ] Tôi xác nhận đúng project, bản cài Engine và mốc dữ liệu gốc.
- [ ] Tôi ghi rõ mục tiêu là chỉnh sửa tiếp hay nhận một bản chạy, không trộn hai gói.
- [ ] Tôi phân biệt project Content với Engine/plugin Content và kiểm tra các phụ thuộc cần dùng.
- [ ] Tôi biết Blueprint và map là công việc cần bảo vệ dù project không có Source.
- [ ] Tôi rà thay đổi Config chung, không chép đè lựa chọn riêng của máy nhận.
- [ ] Tôi ghi code, build rules, target và toolchain của nhánh C++ nếu có.
- [ ] Tôi phân biệt Build với Binaries, không loại binary-only dependency theo một mẫu chung.
- [ ] Tôi nhận diện cache/intermediate bằng vai trò và điều kiện tái tạo, không theo cảm giác về dung lượng.
- [ ] Tôi giữ riêng autosave, log và dữ liệu thử còn giá trị trước khi thử tối giản.
- [ ] Tôi không để bí mật thật hoặc nội dung riêng tư không cần thiết trong gói chia sẻ.
- [ ] Tôi thử trên bản sao, không dọn bản gốc hoặc cố tình gây crash.
- [ ] Tôi ghi chính xác PASS, FAIL, BLOCKED hoặc NOT RUN và nêu phần chưa được xác nhận.

**Kết luận:** một bản dự án đáng tin không được xác định chỉ bằng số thư mục hay dung lượng ZIP. Nó cần đầu vào có chủ sở hữu, điều kiện tái tạo được mô tả và bằng chứng rằng phạm vi bàn giao thực sự dùng được.

## Tài liệu tham khảo

- [Create your First Project](https://dev.epicgames.com/documentation/en-us/unreal-engine/create-your-first-project-in-unreal-engine?application_version=5.6): chọn template và kiểu project cho bộ thử.
- [Material Editor Guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-material-editor-user-guide?application_version=5.6): tạo, nối và lưu material.
- [UGameMapsSettings](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/EngineSettings/UGameMapsSettings?application_version=5.6): vai trò EditorStartupMap và GameDefaultMap.

- [Directory Structure](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-directory-structure?application_version=5.6): phân biệt các gốc và vai trò thư mục.
- [Working with Content](https://dev.epicgames.com/documentation/en-us/unreal-engine/working-with-content-in-unreal-engine?application_version=5.6): nội dung tạo trong Editor và nhập từ bên ngoài.
- [Configuration Files](https://dev.epicgames.com/documentation/en-us/unreal-engine/configuration-files-in-unreal-engine?application_version=5.6): cú pháp và phân tầng cấu hình.
- [Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules?application_version=5.6): cấu trúc và đầu vào module.
- [UnrealBuildTool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-build-tool-in-unreal-engine?application_version=5.6): vai trò công cụ build so với project files của IDE.
- [Plugins](https://dev.epicgames.com/documentation/en-us/unreal-engine/plugins-in-unreal-engine?application_version=5.6): plugin project/Engine và thành phần của chúng.
- [Versioning of Binaries](https://dev.epicgames.com/documentation/en-us/unreal-engine/how-to-version-binaries-in-unreal-engine?application_version=5.6): Build ID và tập binary tương ứng.
- [Derived Data Cache](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-derived-data-cache-in-unreal-engine?application_version=5.6): dữ liệu dẫn xuất và backend cache.
- [Source Control Inside Unreal Editor](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-source-control-in-the-unreal-editor?application_version=5.6): lưu, chia sẻ và đồng bộ thay đổi.
- [Crash Reporting](https://dev.epicgames.com/documentation/en-us/unreal-engine/crash-reporting-in-unreal-engine?application_version=5.6): thông tin trong báo cáo sự cố.
- [One File Per Actor](https://dev.epicgames.com/documentation/en-us/unreal-engine/one-file-per-actor-in-unreal-engine?application_version=5.6): dữ liệu Actor ngoài package Level.
- [Virtual Assets Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-virtual-assets-in-unreal-engine?application_version=5.6): metadata, payload và yêu cầu lưu trữ của Virtual Assets.
