# Đánh giá package, hệ sinh thái công cụ và khả năng tương thích trong Unity

> **Chương:** Tổng quan Unity  
> **Phạm vi:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject, prefab; viết hành vi bằng C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Unity Package Manager (UPM)**, package, asset, plug-in, bộ công cụ của Unity và các dịch vụ bên thứ ba.
2. Xác định một giải pháp có phù hợp với **phiên bản Unity, nền tảng phát hành, render pipeline, scripting backend và các package hiện hữu** hay không.
3. Đánh giá package theo nhu cầu thực tế, hiệu năng, mức độ bảo trì, giấy phép và chi phí tích hợp thay vì chỉ xem số lượt tải hoặc đánh giá sao.
4. Thực hiện một **proof of concept (PoC)** có thể lặp lại: cài trên bản sao dự án, dựng scene thử nghiệm, build lên thiết bị thật, đo đạc, gỡ và ghi nhận quyết định.
5. Quản lý phụ thuộc và kế hoạch cập nhật để một dự án Unity tiếp tục build được khi nhóm thay đổi máy phát triển hoặc nâng cấp Editor.

## 1. Vì sao cần đánh giá trước khi thêm package?

Một trò chơi Unity thường cần nhiều chức năng ngoài các thành phần có sẵn: hệ thống camera, input, quản lý asset tải theo nhu cầu, giao diện, hiệu ứng, quảng cáo, phân tích hành vi hoặc kết nối mạng. Cài sẵn một package có thể tiết kiệm nhiều ngày lập trình C#, nhưng cũng có thể kéo theo các assembly, shader, tài nguyên, SDK native và package phụ thuộc. Những thành phần này ảnh hưởng trực tiếp tới scene, prefab, cấu hình build, bộ nhớ, hiệu suất và quy trình phát hành.

Ví dụ: một bộ hiệu ứng trông đúng trong **Editor trên Windows** chưa chắc dựng hình đúng trên **Android dùng URP**. Một thư viện C# chạy trong Play Mode chưa chắc hoạt động trên **iOS với IL2CPP**. Một asset được phép dùng trong trò chơi thương mại chưa chắc cho phép phân phối lại mã nguồn hay sử dụng cùng giấy phép cho mọi thành viên nhóm. Vì vậy, câu hỏi đúng không chỉ là “package có tính năng cần không?”, mà còn là “package **có build, chạy, duy trì và phân phối hợp lệ** trên sản phẩm đích không?”.

Một quy trình lựa chọn hữu ích:

```text
Nhu cầu của trò chơi
       ↓
Tìm giải pháp có sẵn và xác định nguồn phân phối
       ↓
Kiểm tra điều kiện bắt buộc: Unity / nền tảng / pipeline / giấy phép
       ↓
So sánh chất lượng, phụ thuộc và tổng chi phí tích hợp
       ↓
Thử trong nhánh hoặc dự án mẫu → build trên thiết bị đích → đo hiệu năng
       ↓
Ghi phiên bản, bằng chứng, người phụ trách và phương án gỡ/nâng cấp
       ↓
Chấp nhận, thử thêm hoặc loại bỏ
```

Nếu một điều kiện bắt buộc không đạt, không nên dùng điểm đánh giá trung bình cao để bỏ qua lỗi đó.

## 2. Hiểu đúng các thành phần của hệ sinh thái Unity

### 2.1. Package, asset và plug-in không đồng nghĩa

| Loại | Vai trò và ví dụ | Cách tích hợp thường gặp | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Package qua UPM** | Cung cấp API hoặc bộ tính năng như **Input System**, **Cinemachine**, **Addressables**, **Test Framework**. | Cài qua cửa sổ **Window > Package Management > Package Manager** (tên vị trí có thể khác giữa các phiên bản Editor). | Phiên bản Unity được hỗ trợ, package phụ thuộc, API, mẫu sử dụng và phạm vi nền tảng. |
| **Asset từ Unity Asset Store** | Model 3D, sprite, âm thanh, animation, shader, template, editor tool hoặc SDK. | Một số asset được nhập vào `Assets/` từ gói `.unitypackage`; một số sản phẩm được cung cấp dưới dạng UPM. | Render pipeline, cấu trúc prefab/material, license, kích thước, chất lượng source và khả năng gỡ sạch. |
| **Managed plug-in** | Thư viện .NET/C# biên dịch sẵn, ví dụ `.dll`. | Đưa vào dự án/package và cấu hình **Plugin Inspector**. | API .NET, tham chiếu assembly, stripping, AOT/IL2CPP, phụ thuộc thư viện khác. |
| **Native plug-in** | Thư viện mã máy cho Android, iOS, Windows, macOS hoặc nền tảng khác. | Chứa các binary tương ứng, ví dụ `.aar`, `.so`, `.a`, `.framework`, `.dll`. | CPU/ABI, hệ điều hành, quyền truy cập, kiến trúc build, ký ứng dụng và lỗi chỉ xuất hiện khi chạy trên thiết bị. |
| **Công cụ Editor** | Công cụ thiết kế level, kiểm tra asset, tạo build, profiler, IDE tích hợp. | Unity Editor, UPM, extension hoặc ứng dụng ngoài Unity. | Tính tương thích với Editor, tốc độ import, CI/build không giao diện, license theo người dùng. |
| **Dịch vụ/SDK** | Analytics, quảng cáo, cloud save, multiplayer hoặc backend. | Package/SDK kết hợp cấu hình dashboard và dịch vụ mạng. | Chi phí vận hành, dữ liệu người dùng, quyền riêng tư, kết nối mạng, phạm vi quốc gia và phụ thuộc nhà cung cấp. |

**UPM là cơ chế quản lý phụ thuộc của dự án**, không phải tên gọi cho mọi tài sản có thể nhập vào Unity. Một gói texture nhập trực tiếp vào `Assets/` không tự động trở thành UPM package; ngược lại, một UPM package có thể chứa cả script, prefab, tài liệu và ví dụ.

### 2.2. Những nguồn cài đặt và giới hạn của chúng

- **Unity Registry:** nguồn package chính thức do Unity cung cấp hoặc phân phối; dễ tra cứu qua Package Manager và thường có tài liệu theo từng nhánh Unity. “Chính thức” vẫn không có nghĩa là mọi phiên bản hợp với mọi dự án.
- **Scoped registry:** kho package của công ty hoặc nhà cung cấp; hỗ trợ quản lý thư viện nội bộ. Cần đánh giá độ tin cậy của registry, khả năng truy cập, xác thực và thời hạn duy trì.
- **Git URL:** phù hợp với thư viện có mã nguồn và quá trình phát triển minh bạch. Nên ghim theo tag/commit cụ thể, kiểm tra cây phụ thuộc, quyền sử dụng và đảm bảo máy build có Git cùng quyền truy cập cần thiết.
- **Local hoặc embedded package:** thích hợp khi phát triển/cải tiến một package riêng. Cần ghi rõ nơi lưu source, quy trình cập nhật và tránh việc sửa trực tiếp thư viện rồi không đưa thay đổi vào version control.
- **Unity Asset Store:** mạnh về artwork, âm thanh, tool và template. Kiểm tra chất lượng demo, hỗ trợ phiên bản, tác giả, giấy phép và cách cập nhật; một `.unitypackage` nhập vào `Assets/` thường cần quản lý file/xung đột khác với UPM package.

Nên ưu tiên giải pháp sẵn có của Unity khi đáp ứng nhu cầu, cân nhắc bên thứ ba khi có giá trị rõ ràng, và chỉ tự xây dựng khi chi phí kiểm soát lâu dài hợp lý hơn việc mua/tích hợp. Đây là nguyên tắc chọn lựa, không phải thứ tự bắt buộc cho mọi dự án.

### 2.3. Công cụ nào giúp ở giai đoạn nào?

| Giai đoạn | Nhóm công cụ phù hợp | Câu hỏi cần trả lời |
| --- | --- | --- |
| Thiết lập môi trường | **Unity Hub**, Editor, các build support module, SDK/NDK/JDK hoặc Xcode theo nền tảng | Có mở và build được **đúng phiên bản Unity** trên máy nhóm và CI không? |
| Tìm, cài và kiểm kê | **Package Manager**, Asset Store, tài liệu package, Git | Nguồn, phiên bản, phụ thuộc và license nằm ở đâu? |
| Lập trình | IDE C#, **Assembly Definition** (`.asmdef`), Console, debugger | Assembly nào dùng API của package, lỗi xuất hiện khi compile ở đâu? |
| Thiết kế nội dung | Scene, GameObject, prefab, Animator, URP/HDRP, Audio Mixer | Asset có giữ đúng material, shader, ánh sáng, animation và hành vi sau khi import không? |
| Thử nghiệm | **Unity Test Framework**, scene kiểm thử, Play Mode, build trên thiết bị | Chức năng có chạy đúng trong Editor **và** player build không? |
| Đo và phát hành | **Profiler**, Memory Profiler, Frame Debugger, Build Report, pipeline CI | Package tốn bao nhiêu frame time, bộ nhớ, dung lượng build và có gây lỗi phát hành không? |

Một phần mềm nằm trong hệ sinh thái Unity nhưng không nhất thiết được quản lý qua UPM. Ví dụ Unity Hub quản lý bản Editor và build module trên máy; `manifest.json` quản lý package của *từng dự án*.

## 3. Ma trận tương thích: kiểm tra gì và kiểm tra như thế nào?

### 3.1. Phiên bản Unity và các package phụ thuộc

Trước khi cài, ghi lại **phiên bản Editor chính xác** đang dùng (ví dụ định dạng `6000.x.yf1` của Unity 6) và nhánh dự kiến phát hành. Tài liệu của package thường công bố một khoảng phiên bản hỗ trợ, nhưng dấu “compatible” trong giao diện chỉ là một chỉ báo ban đầu. Cần xem cả release notes, known issues, các thay đổi API và lịch sử cập nhật.

UPM xử lý hai nhóm phụ thuộc:

- **Trực tiếp (direct dependency):** dự án yêu cầu package trong `Packages/manifest.json`.
- **Gián tiếp (transitive dependency):** package A cần B, B có thể cần C; UPM phân giải cả cây phụ thuộc và lưu kết quả vào `Packages/packages-lock.json` khi bật lock file.

Ví dụ minh họa, **tên package sau đây không phải gói có thật và không dùng để cài đặt**:

```json
{
  "dependencies": {
    "com.example.camera-kit": "1.2.3"
  }
}
```

Trên dự án thật, Package Manager sẽ cập nhật `Packages/manifest.json`; không nên đoán một số phiên bản từ bài hướng dẫn để thay thế phiên bản đã kiểm chứng. Hãy đưa cả `manifest.json` và `packages-lock.json` vào version control để nhóm có thể tái tạo đồ thị phụ thuộc. Các bản package hoặc nhánh Git có thể thay đổi theo thời gian, vì vậy khóa phiên bản/commit và thử build lại trên máy sạch vẫn cần thiết.

**Tình huống xung đột:** A cần phiên bản mới của B nhưng C chỉ hoạt động với API cũ của B. Việc UPM phân giải thành công chưa đảm bảo A và C hoạt động đúng ở runtime. Cần chọn bộ phiên bản được hỗ trợ chung, nâng cấp/migrate một trong hai, hoặc thay thế một package; tránh sửa thủ công cache package để “cho compile được”.

### 3.2. Hệ điều hành, CPU và scripting backend

| Môi trường đích | Ví dụ vấn đề cần phát hiện |
| --- | --- |
| **Windows/macOS/Linux** | Native binary chỉ có cho một hệ điều hành; kiến trúc x64/ARM64 không khớp; file hoặc đường dẫn phân biệt chữ hoa/thường. |
| **Android** | Thiếu thư viện ARM64, xung đột Android Gradle manifest, yêu cầu SDK/NDK không tương thích, quyền hoặc dịch vụ Google không khả dụng. |
| **iOS/iPadOS** | Code hoạt động trong Mono Editor nhưng lỗi trên **IL2CPP/AOT**; thư viện không có bản iOS; cần cấu hình Xcode, frameworks hoặc quyền riêng tư. |
| **WebGL/Web** | Không thể dùng tùy ý native DLL hay API hệ điều hành; giới hạn browser, networking, thread, file system hoặc bộ nhớ thay đổi theo môi trường. |
| **Console/XR** | Cần SDK và tài liệu tương ứng; yêu cầu hiệu năng, chứng nhận, input, rendering và khả năng SDK hỗ trợ nền tảng. |

**Editor chạy được không chứng minh player tương thích.** Với managed plug-in, kiểm tra API .NET/Unity, code stripping và hạn chế reflection khi build IL2CPP. Với native plug-in, đối chiếu đúng ABI và thiết lập nền tảng trong **Plugin Inspector**; lỗi thiếu native library có thể chỉ xuất hiện khi mở game hoặc gọi tính năng trên thiết bị.

Trong code, có thể dùng các định nghĩa biên dịch như `UNITY_ANDROID`, `UNITY_IOS` và `UNITY_EDITOR` để bao phần tích hợp theo nền tảng; khi cần ràng buộc assembly theo phiên bản package, dùng **Version Defines** trong `.asmdef`. Những biện pháp này chỉ kiểm soát code được biên dịch; chúng **không tự biến** một SDK thiếu binary hoặc chưa được hỗ trợ thành tương thích.

### 3.3. Render pipeline, shader và nội dung đồ họa

Các dự án có thể dùng **Built-in Render Pipeline**, **Universal Render Pipeline (URP)** hoặc **High Definition Render Pipeline (HDRP)**. Package hoặc asset chứa material/shader có thể chỉ hỗ trợ một pipeline, hoặc cần bước chuyển đổi. Đối với game di động và Web, URP thường là một lựa chọn cần xem xét; với HDRP, phải xác minh bảng nền tảng hỗ trợ của **đúng phiên bản Unity** thay vì giả định có thể triển khai trên mọi thiết bị.

Khi đánh giá asset đồ họa, kiểm tra:

1. Shader/material có xuất hiện màu hồng, mất ánh sáng, mất transparency hay lỗi render trên cả Editor lẫn thiết bị không?
2. VFX, post-processing, camera stacking, UI và hiệu ứng màn hình có dùng API riêng của pipeline không?
3. Prefab, texture, animation và audio import có làm thay đổi scene hiện hữu, GUID hoặc bộ tài nguyên build không?
4. Asset có tài liệu chuyển pipeline và khả năng rollback nếu quá trình nâng cấp không thành công không?

Chỉ chuyển pipeline vì một asset trông đẹp trong video giới thiệu có thể kéo theo công sửa shader/material của cả dự án.

### 3.4. Input, vật lý, scene và thời gian chạy

Kiểm tra package có tương tác với **Input System mới hoặc hệ thống input cũ**, với 2D/3D physics, thời điểm khởi tạo GameObject và vòng đời `MonoBehaviour` không. Các bộ điều khiển nhân vật, camera hoặc save/load có thể đưa vào các script `Awake`, `Start`, `Update`, `FixedUpdate` và các singleton có side effect khó nhìn thấy. Khi tích hợp:

- Tạo scene nhỏ chỉ gồm các prefab cần thử, có nút reset và log lỗi.
- Kiểm tra thứ tự khởi tạo, scene reload, đổi scene, bật/tắt GameObject và các event được đăng ký/hủy đúng lúc.
- Đảm bảo input, collider, raycast và animation hoạt động với prefab/scene hiện hữu; tránh để hai hệ thống cùng điều khiển một thành phần.
- Với dữ liệu lớn, kiểm tra asset reference, Addressables/AssetBundles, tác động đến thời gian tải và bộ nhớ khi chuyển scene.

### 3.5. Hiệu năng trên **thiết bị đích**, không chỉ trong Editor

Đo với cùng một scene, cùng cấu hình chất lượng và cùng thiết bị trước/sau khi cài package. Phân biệt tác động của **CPU**, **GPU**, **garbage collection**, **RAM**, **thời gian mở màn**, **kích thước tải về** và **kích thước bản build**. Dùng Unity Profiler để xem frame time, Memory Profiler để tìm đối tượng/tài nguyên giữ lâu, Frame Debugger để kiểm tra draw call và shader, rồi đối chiếu Build Report.

Ví dụ, game đặt mục tiêu 60 FPS có ngân sách trung bình khoảng `1000 / 60 ≈ 16,7 ms/frame`; một package khiến frame time p95 vượt ngưỡng trong cảnh đông đối tượng là tín hiệu cần xử lý. Con số đó không phải tiêu chuẩn cố định cho mọi game: phải xét target FPS, máy yếu nhất được hỗ trợ, nhiệt độ, pin và độ biến thiên giữa các lần đo.

## 4. Các tiêu chí đánh giá package trước khi lựa chọn

Nên chia thành **điều kiện bắt buộc** và **tiêu chí tính điểm**.

### 4.1. Các điều kiện bắt buộc (gating criteria)

Một ứng viên chỉ được đưa sang thử nghiệm sâu khi:

- Có quyền sử dụng và phân phối phù hợp với mô hình game, tổ chức và phạm vi thương mại.
- Có đường tích hợp hợp lệ với phiên bản Unity, render pipeline và **mọi nền tảng phát hành bắt buộc**.
- Không có xung đột phụ thuộc không thể giải quyết hoặc yêu cầu API/SDK vượt quá giới hạn dự án.
- Có cách kiểm tra trên build thực và có phương án gỡ hoặc thay thế hợp lý.
- Nếu xử lý dữ liệu người chơi hay quảng cáo, đáp ứng yêu cầu quyền riêng tư, quyền truy cập, cấu hình và chính sách phát hành liên quan.

Thiếu thông tin là trạng thái **cần xác minh**, chưa được coi là “đạt”.

### 4.2. Bảng chấm điểm có trọng số

Có thể chấm sơ bộ mỗi tiêu chí từ `0` (không đáp ứng) đến `5` (rất tốt) để so sánh các ứng viên; **chỉ xét chấp nhận** khi mọi điều kiện bắt buộc đã đạt. Trọng số dưới đây là **một mẫu đề xuất** cho game phát hành trên nhiều thiết bị; nhóm có thể điều chỉnh theo mục tiêu:

| Tiêu chí | Trọng số | Bằng chứng cần xem |
| --- | ---: | --- |
| Mức độ đáp ứng chức năng | 20% | Demo đúng use case, API rõ ràng, giảm số giờ cần tự viết. |
| Tương thích kỹ thuật | 25% | Ma trận Unity/platform/pipeline/backend, build thực, không xung đột phụ thuộc. |
| Hiệu năng và tài nguyên | 15% | Chênh lệch profiler, RAM, thời gian tải, dung lượng build trên máy mục tiêu. |
| Khả năng bảo trì | 15% | Release notes, lịch sửa lỗi, hỗ trợ, migration guide, khả năng sửa source. |
| Bảo mật, quyền riêng tư và license | 15% | Nguồn rõ ràng, quyền phân phối, thành phần bên thứ ba, quyền truy cập và dữ liệu thu thập. |
| Chi phí tích hợp và phụ thuộc nhà cung cấp | 10% | Giờ tích hợp, phí mua/ghế/thuê bao, khả năng thay thế, chất lượng tài liệu. |
| **Tổng** | **100%** | |

**Công thức:** `Điểm / 100 = Σ (trọng số_i × điểm_i / 5) / 100`. Với trọng số tính bằng số phần trăm như `25`, có thể tính trực tiếp `Tổng điểm = Σ (trọng số_i × điểm_i / 5)`.

Ví dụ **giả định**, hai package camera A/B đều đã được rà soát license; B chưa vượt qua yêu cầu tương thích URP trên Android:

| Ứng viên | Chức năng (20) | Tương thích (25) | Hiệu năng (15) | Bảo trì (15) | License (15) | Tích hợp (10) | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A (điểm 4/5, 5/5, 4/5, 4/5, 5/5, 4/5) | 16 | 25 | 12 | 12 | 15 | 8 | **88/100** |
| B (điểm 5/5, 2/5, 3/5, 3/5, 4/5, 5/5) | 20 | 10 | 9 | 9 | 12 | 10 | **70/100** |

Kết luận: ưu tiên thử sâu ứng viên **A**. Ứng viên **B** không được chọn chỉ vì có chức năng tốt hoặc giao diện đẹp; vấn đề URP/Android phải được khắc phục và chứng minh trên build trước khi xét tiếp. Những điểm số là **mô phỏng phương pháp**, không đại diện cho chất lượng của sản phẩm cụ thể trên thị trường.

### 4.3. Đánh giá giấy phép, nguồn và tuổi thọ

Đối với Asset Store, cần xem điều khoản **EULA** áp dụng cho chính asset và loại license: một số loại **Extension** tính theo ghế người dùng; sản phẩm dùng EULA riêng hoặc được đánh dấu **Restricted Asset** có thể có điều kiện khác. Được dùng asset trong game thương mại không đồng nghĩa được công khai file nguồn hoặc gói lại asset để bán. Với SDK, cần xem thêm điều khoản tích hợp runtime, thu thập dữ liệu, phí dịch vụ và các quyền người dùng.

Với package từ Git/scoped registry, hãy kiểm tra tác giả, giấy phép phần mềm và các dependency đi kèm, tags/releases, commit mới nhất có ý nghĩa, issue còn mở, mức độ hoạt động của dự án, tài liệu migration và đường liên hệ hỗ trợ. **Mã nguồn mở không mặc nhiên miễn mọi điều kiện cấp phép**, cũng như package trả phí không mặc nhiên được hỗ trợ lâu dài.

Các dấu hiệu cần xem xét kỹ: phiên bản hỗ trợ được quảng cáo chung chung; tài liệu chỉ chứng minh Editor, không có build target; yêu cầu quyền truy cập không liên quan; cài đặt âm thầm sửa Project Settings hoặc nhiều script/scene; phụ thuộc vào máy tác giả; không có hướng dẫn gỡ/nâng cấp; package bắt buộc phải khóa vào một phiên bản Unity đã hết vòng đời dự kiến của game.

## 5. Quy trình PoC để xác thực trước khi tích hợp

Giả sử nhóm đang làm game 2D/3D nhẹ, dùng C# `MonoBehaviour`, prefab, scene và URP; dự kiến phát hành Android/iOS. Nhóm muốn thêm package quản lý camera hoặc hiệu ứng. Thực hiện một thử nghiệm có kiểm soát:

**Bước 1 — Khóa điều kiện thử.** Ghi bản Unity Editor, phiên bản package hiện có, các nền tảng, render pipeline, scripting backend, thiết bị yếu nhất, mục tiêu FPS, kích thước build tối đa và yêu cầu giấy phép. Nếu game chỉ phát hành một nền tảng, không cần tự đặt thêm nền tảng khác làm điều kiện bắt buộc.

**Bước 2 — Lưu trạng thái ban đầu.** Tạo nhánh Git hoặc bản sao dự án sạch, commit cả `.meta` cùng `Packages/manifest.json`, `Packages/packages-lock.json` và `ProjectSettings/ProjectVersion.txt`. Mở lại project trước khi cài để chắc chắn baseline đã build được. Tránh chỉnh source trong cache UPM vì thay đổi đó không được quản lý ổn định theo dự án.

**Bước 3 — Cài ứng viên và ghi thay đổi.** Sử dụng **Package Manager** hoặc quy trình cài của nhà phát hành, chọn phiên bản đã được kiểm tra. Ghi lại URL nguồn, package ID, phiên bản/commit, phụ thuộc mới, các file `Assets/` hoặc `ProjectSettings/` bị thay đổi. Kiểm tra Console ngay sau khi import và sau một lần mở lại Editor.

**Bước 4 — Tạo scene thử tối thiểu.** Thêm một GameObject chứa script `MonoBehaviour`, prefab/demo nhỏ và tình huống thật như chuyển scene, khởi tạo/làm sạch, chạm màn hình, va chạm, tải asset, phát âm thanh. Không dùng toàn bộ scene game làm môi trường gỡ lỗi đầu tiên.

Có thể gắn script nhỏ sau lên GameObject trong scene để lưu các thông tin môi trường khi chạy:

```csharp
using UnityEngine;

public sealed class CompatibilityProbe : MonoBehaviour
{
    private void Awake()
    {
        Debug.Log(
            $"Unity={Application.unityVersion}; " +
            $"Platform={Application.platform}; " +
            $"Graphics={SystemInfo.graphicsDeviceType}; " +
            $"RAM={SystemInfo.systemMemorySize} MB"
        );
    }
}
```

Script này **chỉ ghi thông tin môi trường**, không xác nhận package tương thích. Bài kiểm thử thực sự phải **gọi chức năng của package**, đối chiếu kết quả mong đợi và kiểm tra log/lỗi ở từng nền tảng.

**Bước 5 — Test trên build thật.** Biên dịch/build lần lượt cho các nền tảng bắt buộc, chạy trên thiết bị hoặc môi trường mục tiêu. Đối với Android/iOS, chú ý IL2CPP nếu cấu hình phát hành sử dụng nó, thiết lập native SDK, cấp quyền và input cảm ứng. Đối với Web, kiểm tra trong trình duyệt mục tiêu. Chỉ chạy Play Mode trong Editor là chưa đủ.

**Bước 6 — Đo chênh lệch.** Lấy nhiều mẫu trước/sau, với scene và điều kiện tương đương. Ghi frame time (tốt nhất có cả p95), RAM, mức GC, thời gian mở/tải scene, dung lượng build và lỗi runtime. Nếu số liệu biến động mạnh, kiểm tra lại nhiệt độ thiết bị và tải nền trước khi kết luận.

**Bước 7 — Thử gỡ và cập nhật.** Xóa package trên nhánh thử, xác nhận scene/prefab và các assembly không còn tham chiếu hỏng. Thử nâng lên phiên bản dự kiến tiếp theo nếu có kế hoạch dài hạn; ghi bước migration và những thay đổi không tự khôi phục được.

**Bước 8 — Chốt quyết định.** Lưu bảng đánh giá và bằng chứng: bản Unity, phiên bản package, nền tảng, thiết bị, pipeline, ngày đo, log build/Profiler, license, người phụ trách, trạng thái `Chấp nhận / Cần khắc phục / Loại bỏ` và lý do. Chỉ đưa package vào nhánh chính khi tiêu chí bắt buộc và ngân sách hiệu năng đạt.

### Bảng ghi kết quả PoC mẫu

| Hạng mục | Baseline không có package | Sau tích hợp | Kết luận |
| --- | --- | --- | --- |
| Mở Editor, Console | Không lỗi | Không lỗi mới | Đạt bước kiểm tra đầu tiên |
| Play Mode, scene demo | Tính năng chưa có | Chạy đúng camera/prefab | Cần build tiếp |
| Android ARM64, bản build phát hành | Build được | Build được, chức năng đúng | Đạt nền tảng Android |
| iOS IL2CPP, bản build phát hành | Build được | Chưa kiểm tra | **Chưa đủ căn cứ chấp nhận** nếu iOS bắt buộc |
| Frame time p95 (số liệu giả định) | 14,2 ms | 15,6 ms | Tăng 1,4 ms; so với ngân sách game |
| Bộ nhớ tăng (số liệu giả định) | Mốc 0 MB | +9 MB | Đánh giá trên thiết bị RAM thấp |
| License, cách nâng/gỡ | Không phát sinh | Có tài liệu, được xác minh | Đạt có điều kiện |

Các số liệu trong bảng là **ví dụ để học cách ghi kết quả**, không phải benchmark thực tế. Nếu iOS là nền tảng bắt buộc, trạng thái cuối vẫn là **cần kiểm tra thêm**, dù Android và Editor đều đã chạy đúng.

## 6. Xử lý những lỗi tích hợp thường gặp

| Hiện tượng | Hướng điều tra trước tiên | Việc nên làm |
| --- | --- | --- |
| Package Manager báo không phân giải được phụ thuộc | Package ID/phiên bản, scoped registry, Git, kết nối, proxy và dependency conflict | Đọc thông báo chi tiết trong Package Manager/Console; đối chiếu `manifest.json`, `packages-lock.json`, release notes và phiên bản Unity. |
| C# biên dịch lỗi sau khi cài | Namespace/API đổi, thiếu `.asmdef` reference, hai package định nghĩa trùng type, Editor-only API bị đưa vào runtime | Kiểm tra assembly, changelog, API và điều kiện biên dịch; không sửa mù trong cache package. |
| Editor chạy nhưng build Android/iOS lỗi | Native library thiếu ABI, Gradle/Xcode settings, IL2CPP/AOT, code stripping hoặc quyền | Xem log build, cấu hình Plugin Inspector, kiểm tra backend và tài liệu SDK theo nền tảng. |
| Mesh/material hồng, VFX mất | Shader thuộc pipeline khác, shader stripping hoặc tính năng không hỗ trợ trên GPU | Xác nhận Built-in/URP/HDRP, kiểm tra material/shader, build graphics API thật. |
| Build thành công nhưng màn hình đen/crash | Native library chỉ lỗi lúc runtime, asset thiếu, script stripping, thứ tự khởi tạo | Lấy log trên thiết bị và chạy scene PoC nhỏ; kiểm tra build settings, asset reference và nguồn crash. |
| FPS hoặc RAM giảm mạnh | Asset/texture quá lớn, allocation mỗi frame, shader variant, service nền, logic `Update` | Dùng Profiler/Memory Profiler, so sánh baseline và loại từng yếu tố để định vị. |
| Gỡ package thì scene/prefab lỗi | Có dependency bị xóa, component mất script, cấu hình project bị đổi | Thực hiện trên nhánh thử, rà soát package consumer và revert theo commit đã ghi. |

Khi lỗi chỉ xảy ra trên một nền tảng, luôn xác minh **lệnh build, cấu hình và log của nền tảng đó**. Không kết luận package hỏng chỉ từ một lỗi network hoặc SDK môi trường; đồng thời cũng không đánh dấu “tương thích” khi lỗi chưa được tái hiện và giải thích.

## 7. Bài thực hành tự đánh giá

**Tình huống giả định:** Một nhóm làm game mobile bằng Unity 6 và URP, dự định xuất bản **Android ARM64 và iOS IL2CPP**. Game có camera theo nhân vật, prefab chuyển scene và mục tiêu 60 FPS trên máy tầm trung. Nhóm có hai giải pháp camera:

- **Giải pháp X:** Hỗ trợ URP, tài liệu nêu Android/iOS, có release notes và sample. PoC Android đạt; iOS **chưa build thử**. Frame time p95 tăng từ 14,2 lên 15,6 ms.
- **Giải pháp Y:** Demo Editor đẹp, nhưng tác giả chỉ cung cấp shader cho Built-in Render Pipeline và chưa nêu hỗ trợ iOS. PoC Android gặp material hồng, frame time p95 là 19,4 ms.

**Yêu cầu:** (1) Liệt kê dữ liệu còn thiếu trước khi duyệt X. (2) Xác định vì sao chưa thể chọn Y. (3) Đề xuất thứ tự thử nghiệm tiếp theo và một điều kiện chấp nhận có thể đo được.

### Gợi ý tự đối chiếu (xem sau khi tự giải)

1. Với X: cần build và chạy **iOS IL2CPP** thật; kiểm tra prefab, chuyển scene, input, memory, license, phụ thuộc và cách nâng/gỡ. Android pass chỉ xác nhận một phần phạm vi. Chênh lệch p95 là **+1,4 ms**, cần xem ngưỡng ngân sách và độ lặp lại của số liệu.
2. Với Y: shader Built-in không tương thích ngay với pipeline URP đang dùng; material hồng là bằng chứng lỗi thực tế. iOS chưa có bằng chứng hỗ trợ và p95 19,4 ms cũng không đạt ngân sách 16,7 ms nếu lấy ngưỡng 60 FPS làm điều kiện. Không chọn Y nếu các rào cản này chưa được giải quyết.
3. Ưu tiên kiểm tra X trên iOS, lặp lại test Android/iOS với cùng scene và thiết bị mục tiêu, ghi log/Profiler, sau đó thử nâng/gỡ trên nhánh. Ví dụ điều kiện chấp nhận: chức năng camera đúng trên cả hai platform, không phát sinh lỗi build/runtime và p95 dưới **16,7 ms** trên danh sách thiết bị đã xác định. Ngưỡng có thể cần chặt hơn để dành ngân sách cho phần game khác.

## 8. Checklist ra quyết định cho một package Unity

Trước khi đề xuất hợp nhất vào dự án chính, hãy tự kiểm tra:

- [ ] Package giải quyết một nhu cầu cụ thể của game và có tiêu chí thành công đo được.
- [ ] Đã ghi nguồn, package ID, phiên bản/commit, nhà phát hành và giấy phép áp dụng.
- [ ] Đã kiểm tra phiên bản Unity, cây phụ thuộc, assembly và khả năng nâng/gỡ.
- [ ] Đã xác nhận render pipeline, shader, scene/prefab và API input/physics liên quan.
- [ ] Đã build và chạy chức năng thực trên **tất cả nền tảng bắt buộc**, không chỉ trong Editor.
- [ ] Đã đo CPU/GPU/RAM/GC/dung lượng trên thiết bị phù hợp và so sánh với baseline.
- [ ] Đã xem điều khoản phân phối, bảo mật, dữ liệu người chơi và chi phí duy trì nếu có.
- [ ] Đã ghi báo cáo PoC, khóa phiên bản phụ thuộc trong version control và có kế hoạch rollback.

**Điểm cần nhớ:** Một package Unity tốt là package giúp hoàn thành chức năng **trong giới hạn kỹ thuật và phát hành đã xác định**, có đủ bằng chứng để nhóm tích hợp, kiểm thử và duy trì về sau. Đánh giá theo toàn bộ vòng đời trò chơi giúp tránh lỗi chỉ xuất hiện khi build hoặc khi người chơi sử dụng trên thiết bị thật.

## Tài liệu tham khảo chính thức

- [Unity Package Manager — Packages and package management](https://docs.unity.com/en-us/engine/6000.0/manual/packages-list): cách cài, quản lý package và các nguồn phụ thuộc.
- [Project manifest file](https://docs.unity.com/en-us/engine/6000.3/manual/packages-list/managing-packages-manifest/upm-manifest-prj): ý nghĩa của `Packages/manifest.json`.
- [Lock files](https://docs.unity.com/en-us/engine/6000.5/manual/packages-list/dependencies-lp/upm-conflicts-auto): cách UPM lưu kết quả phân giải phụ thuộc.
- [Render pipeline feature comparison](https://docs.unity.com/en-us/engine/6000.3/manual/render-pipelines/choose-a-render-pipeline/feature-comparison): đối chiếu platform và tính năng Built-in, URP, HDRP.
- [Integrating third-party code libraries (plug-ins)](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/plug-ins): phân biệt managed/native plug-in và phạm vi hỗ trợ.
- [Conditionally including assemblies](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/script-compilation/assembly-definition-files/includes): dùng `.asmdef`, Define Constraints và Version Defines.
- [Unity Asset Store — EULA FAQ](https://assetstore.unity.com/browse/eula-faq): phạm vi sử dụng, phân phối, loại giấy phép và seat.

> Các bảng hỗ trợ, version package và điều khoản có thể thay đổi theo nhánh Unity hoặc nhà cung cấp. Trước quyết định phát hành, đối chiếu tài liệu **đúng bản Unity và package đang dùng**, rồi xác minh bằng bản build thực tế.
