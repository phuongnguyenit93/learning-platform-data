# Lựa chọn phiên bản Editor và kiểm tra trạng thái hỗ trợ tính năng

## Mục tiêu học tập

Sau bài này, bạn có thể chọn một phiên bản **Unity Editor** phù hợp với vòng đời trò chơi, xác minh một tính năng có thực sự được hỗ trợ trong phiên bản đó hay không, và ghi lại bằng chứng để cả nhóm phát triển, kiểm thử và phát hành thống nhất môi trường. Đây là quyết định nền tảng của quy trình làm game bằng Unity: các scene, GameObject, prefab, script C# và `MonoBehaviour`, vật lý, render pipeline, âm thanh, package và bản build đều có thể bị ảnh hưởng khi đổi Editor.

Vấn đề thường gặp là thấy tính năng xuất hiện trong một video giới thiệu Unity rồi mặc định rằng dự án của mình có thể dùng nó để phát hành. Trên thực tế, **“đã được giới thiệu”, “có trong Editor”, “được hỗ trợ” và “chạy tốt trên thiết bị đích” là bốn nhận định khác nhau**. Việc lựa chọn cần dựa trên phiên bản Editor, trạng thái tính năng, phiên bản package, nền tảng build và kết quả thử nghiệm.

> **Mốc tham khảo: ngày 15/12/2026.** Unity đã công bố **Unity 6.7 LTS** vào ngày 09/12/2026, với thời hạn hỗ trợ LTS hai năm theo thông báo phát hành. Tình trạng “mới nhất”, lịch hỗ trợ và tương thích của từng package có thể thay đổi; khi áp dụng bài học, luôn kiểm tra lại nguồn chính thức cho phiên bản đang cân nhắc. Xem [thông báo Unity 6.7 LTS](https://unity.com/blog/unity-6.7-lts-is-now-available) và [chính sách hỗ trợ Unity 6](https://unity.com/releases/unity-6/support).

## 1. Hiểu đúng các tầng phiên bản

Trong một dự án Unity, cần phân biệt ít nhất năm tầng:

| Tầng | Câu hỏi cần trả lời | Cách kiểm tra |
| --- | --- | --- |
| **Unity Editor** | Dự án mở và biên dịch bằng bản Editor chính xác nào? | Unity Hub, màn hình About Unity và `ProjectSettings/ProjectVersion.txt`. |
| **Luồng phát hành Editor** | Bản đó thuộc LTS, Update (Supported) hay alpha/beta? Có còn được bảo trì không? | Trang [Unity 6 release support](https://unity.com/releases/unity-6/support), [Download Archive](https://unity.com/releases/editor/archive) và release notes. |
| **Tính năng/API** | Tính năng là Supported, Experimental, Deprecated hay Obsolete? | Trang tài liệu **đúng phiên bản** của tính năng, Feature lifecycle, Upgrade Guide. |
| **Package/plugin** | Phiên bản package cụ thể có được xác nhận cho Editor đã chọn không? | `Window > Package Manager`, phần Version History, Dependencies, Documentation và Changelog; tài liệu của nhà cung cấp plugin. |
| **Nền tảng triển khai** | Có build support, bộ công cụ và thiết bị đáp ứng yêu cầu không? | Unity Hub > Installs > Manage modules; tài liệu nền tảng; build và kiểm thử trên máy đích. |

**Unity Hub** quản lý các bản Editor và module cài trên máy. **Unity Editor** là môi trường dùng để soạn scene, quản lý GameObject/prefab, viết C#, xem Console/Profiler và build game. **Unity Package Manager (UPM)** quản lý các package mà dự án sử dụng. Cài Editor mới **không tự chứng minh** rằng mọi package, asset hoặc thiết bị đích đều tương thích.

### Cách đọc số phiên bản

- `2022.3.xf1` minh họa dòng Unity 2022.3 LTS; chữ `x` ở đây là ký hiệu thay cho số bản vá.
- `6000.7.xf1` minh họa dòng **Unity 6.7**; Unity 6 dùng dãy số kỹ thuật `6000.x`, còn tên sản phẩm thường hiển thị `Unity 6.x`.
- Hai bản cùng nhánh vẫn có thể khác **bản vá** (patch) và các lỗi đã sửa. Khi trao đổi trong nhóm, ghi **đầy đủ** số phiên bản đang chạy, chẳng hạn bằng cách sao chép từ **Help > About Unity** (đường dẫn menu có thể khác trên macOS).

Số phiên bản mô tả bản phần mềm; nhãn LTS hoặc Update mô tả **chính sách phát hành/hỗ trợ**. Không dùng riêng con số lớn hơn để kết luận bản đó phù hợp hơn.

## 2. Chọn đúng luồng phát hành Editor

Unity 6 phân biệt chủ yếu **LTS** và **Update (Supported)**. Các thuật ngữ “Tech Stream” trong tài liệu Unity cũ không nên tự động coi là tương đương với Update của Unity 6: Unity cho biết các bản Update Unity 6 là phiên bản sẵn sàng cho sản xuất, áp dụng quy trình QA và mức hỗ trợ tương đương LTS trong thời gian còn được hỗ trợ.

| Luồng | Đặc điểm | Khi nào nên cân nhắc? | Điều cần nhớ |
| --- | --- | --- | --- |
| **LTS – Long-Term Support** | Tập trung bảo trì, bản vá lỗi và cập nhật nền tảng quan trọng; thông thường hỗ trợ hai năm, có điều kiện gia hạn đối với một số gói doanh nghiệp. | Game đang vận hành, dự án sắp khóa phạm vi tính năng để phát hành, nhóm cần nền tảng duy trì dài hạn. | LTS **không có nghĩa** mọi package bên ngoài đều được bảo đảm tương thích. |
| **Update – Supported** | Có tính năng, sửa lỗi và hỗ trợ nền tảng mới; được Unity coi là phù hợp production; thời gian hỗ trợ thường đến khi bản Update tiếp theo được công bố. | Dự án mới hoặc giữa giai đoạn phát triển muốn tiếp cận cải tiến mới và chấp nhận kế hoạch cập nhật thường xuyên hơn. | Xác nhận lịch hỗ trợ trước khi cam kết vận hành lâu dài trên đúng bản Update. |
| **Alpha/Beta Editor** | Bản thử nghiệm trước phát hành; API/hành vi còn có thể đổi, có lỗi chưa xử lý. | Dự án thử nghiệm, đánh giá công nghệ, tái hiện lỗi hoặc chuẩn bị nâng cấp trên bản sao. | Không mặc định dùng cho nhánh production; sao lưu dự án trước khi thử. |
| **Phiên bản cũ đang dùng** | Có thể là mốc ổn định được nhóm kiểm chứng nhiều tháng. | Dự án đang phát hành và chưa có lý do kinh doanh/kỹ thuật để nâng cấp ngay. | Kiểm tra hạn hỗ trợ, chính sách SDK/cửa hàng ứng dụng và chi phí bảo trì. |

Một cách ra quyết định thực dụng:

1. **Dự án đã phát hành**: trước tiên xem xét bản đang dùng còn được hỗ trợ và còn đáp ứng yêu cầu store/SDK không; chỉ nâng cấp sau khi đã có kế hoạch kiểm thử hồi quy.
2. **Sắp chốt nội dung và chuẩn bị phát hành**: ưu tiên một bản LTS có thời gian hỗ trợ phù hợp chu kỳ bảo trì, sau khi kiểm chứng các plugin quan trọng.
3. **Dự án mới, cần công nghệ mới**: đưa một bản Update và một bản LTS vào danh sách đánh giá; so sánh năng lực tính năng với chi phí nâng cấp.
4. **Làm bài tập hoặc học theo khóa học**: chọn đúng phiên bản được tài liệu/giảng viên hướng dẫn yêu cầu; nếu không có yêu cầu, chọn một bản ổn định được hỗ trợ để giảm sai khác giao diện và API.
5. **Dùng plugin độc quyền, SDK quảng cáo/analytics hoặc bộ công cụ XR**: lấy danh sách phiên bản Editor mà nhà cung cấp **xác nhận** tương thích làm điều kiện đầu vào, không chọn Editor trước rồi hy vọng plugin chạy được.

Ví dụ, ở mốc cuối năm 2026, **Unity 6.7 LTS** là ứng viên hợp lý cho dự án mới cần vòng đời hỗ trợ dài. Nhưng nhóm đang vận hành một game trên phiên bản đã kiểm chứng không nên chỉ vì 6.7 mới hơn mà nâng cấp ngay trên nhánh phát hành.

## 3. “Hỗ trợ tính năng” phải được kiểm tra ở nhiều mức

### 3.1. Trạng thái của tính năng/API

Theo [Feature lifecycle của Unity](https://docs.unity.com/en-us/engine/6000.7/manual/feature-lifecycle), tài liệu hiện hành phân biệt:

| Trạng thái | Ý nghĩa | Hành động phù hợp |
| --- | --- | --- |
| **Supported** | Tính năng được hỗ trợ, nhận bảo trì và sửa lỗi. | Có thể đưa vào đánh giá sản xuất, tiếp tục xác minh nền tảng/hiệu năng cụ thể. |
| **Experimental** | Tính năng ở giai đoạn thử nghiệm, chưa được Unity hỗ trợ; có thể đổi hoặc bị ngừng. | Dùng trong prototype, cách ly phụ thuộc, dự trù phương án thay thế. |
| **Deprecated** | Không còn được khuyến nghị; mức hỗ trợ còn lại phụ thuộc thông báo deprecation. | Kiểm tra lộ trình chuyển đổi và cảnh báo trong Console/tài liệu. |
| **Obsolete** | Đã bị loại bỏ hoặc thay thế, không còn có sẵn như tính năng đang được tài liệu hóa. | Chuyển sang API hoặc giải pháp được đề xuất trong tài liệu nâng cấp. |

Đừng suy ra “Supported” chỉ từ việc thấy tên tính năng trong menu. Ngược lại, “Deprecated” không đồng nghĩa mọi phiên bản đều dừng chạy ngay: phải xem thông báo áp dụng cho phiên bản nào và phương án thay thế là gì.

### 3.2. Trạng thái của package

Package có vòng đời riêng, không đồng nhất với vòng đời Editor:

| Trạng thái package | Cách hiểu và ảnh hưởng tới dự án |
| --- | --- |
| **Released** | Package được Unity thử nghiệm/xác nhận cho **phiên bản Editor đang xét** và được hỗ trợ trong phạm vi công bố. Đây là lựa chọn nên ưu tiên cho hệ thống quan trọng. |
| **Pre-release** | Đang trên lộ trình phát hành, đã có kiểm thử nhất định nhưng chưa có mức hoàn thiện như Released. Cần đánh giá rủi ro trước khi dùng. |
| **Experimental** | Chưa được Unity hỗ trợ; API và hành vi có thể thay đổi đáng kể. Tránh phụ thuộc cốt lõi trong bản thương mại nếu không có phương án dự phòng. |
| **Deprecated** | Đã bị ngừng phát triển hoặc không còn được hỗ trợ trong ngữ cảnh được ghi chú. Xem hướng thay thế và kế hoạch di trú. |

Trong `Window > Package Manager`, chọn nguồn **Unity Registry** hoặc danh sách package đang cài, xem **Version History**, nhãn trạng thái, **Dependencies**, tài liệu và **Changelog**. Một package hiển thị “Released” trong tài liệu **Unity 6.7** không đủ để khẳng định phiên bản package đó cũng được hỗ trợ trên **Unity 2022.3**. Tham khảo [Released packages cho Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/packages-list/packages-all/pack-safe) và [giao diện chi tiết package](https://docs.unity.com/en-us/engine/6000.0/manual/packages-list/upm-ui-window/upm-ui-details).

**Lưu ý:** Các nhãn “Pre-release”, “Experimental”, “Deprecated” có thể thuộc *package*, còn các trạng thái “Supported”, “Experimental”, “Deprecated”, “Obsolete” ở trên thuộc *tính năng*. Chúng không phải một hệ thống nhãn duy nhất. Ngoài ra, Asset Store/plugin của bên thứ ba có chính sách hỗ trợ do chính nhà cung cấp công bố.

### 3.3. Nền tảng và thiết bị đích

Với game Android, việc package Input System có thể cài trong Editor chỉ xác nhận một phần. Nhóm còn phải kiểm tra:

- Phiên bản Editor có hỗ trợ nền tảng Android và phiên bản Android SDK/NDK/JDK cần dùng không.
- **Android Build Support** cùng các thành phần cần thiết đã được cài cho đúng bản Editor chưa.
- Plugin native, render pipeline, shader, input chạm, âm thanh và quyền truy cập hệ điều hành có hoạt động trên thiết bị thật không.
- Yêu cầu hiện hành của cửa hàng ứng dụng (ví dụ target API) còn đáp ứng được không.

Tương tự, dự án iOS cần kiểm tra iOS Build Support, môi trường macOS/Xcode phục vụ công đoạn build và các plugin iOS; game PC cần kiểm tra hệ điều hành, kiến trúc CPU và backend đồ họa; dự án XR cần xác nhận thiết bị, runtime và plugin XR cụ thể. **Có nút Build** không phải là chứng cứ game chạy đạt yêu cầu trên phần cứng đích.

## 4. Quy trình kiểm tra trước khi chọn Editor

### Bước 1 — Đóng khung yêu cầu dự án

Ghi ngắn gọn năm thông tin:

1. Loại game: 2D hay 3D, offline hay multiplayer, cần URP/HDRP hay Built-in Render Pipeline.
2. Nền tảng: Android, iOS, Windows, macOS, Linux, Web hoặc thiết bị XR cụ thể.
3. Các thành phần bắt buộc: Input System, Addressables, Cinemachine, Netcode, SDK quảng cáo, analytics, plugin mua ngoài, v.v.
4. Thời điểm dự kiến phát hành và khoảng thời gian phải bảo trì.
5. Phiên bản Editor đang dùng (nếu có), giới hạn máy build/CI và chi phí chấp nhận để nâng cấp.

Kết quả bước này là **danh sách yêu cầu kiểm chứng**, không phải tên Editor được chọn theo cảm tính.

### Bước 2 — Tạo danh sách ứng viên

- Mở trang [Unity 6 release support](https://unity.com/releases/unity-6/support) để hiểu nhánh LTS/Update và thời gian hỗ trợ.
- Mở [Unity Download Archive](https://unity.com/releases/editor/archive) để tìm **đúng bản vá cụ thể** và liên kết release notes.
- Nếu đang nâng cấp, đọc thêm **What's New**, **Upgrade Guide** và **Known Issues** của từng ứng viên.
- Bỏ khỏi danh sách những bản không đáp ứng tối thiểu về hệ điều hành máy phát triển, build platform hoặc chính sách bảo trì.

Chỉ nên giữ khoảng 2–3 ứng viên để đánh giá trên cùng một dự án thử. Việc một ứng viên có nhiều tính năng mới không tự động khiến nó thắng.

### Bước 3 — Kiểm tra tài liệu theo **đúng phiên bản**

Trong tài liệu Unity, hãy chọn phiên bản phù hợp với Editor ứng viên; ví dụ có các URL tài liệu mang đoạn `/engine/6000.7/` cho Unity 6.7. Với **mỗi tính năng quan trọng**:

1. Tìm trang hướng dẫn chính thức và xác nhận tính năng có mặt ở bản Editor đang xét.
2. Đọc **feature lifecycle** để biết Supported/Experimental/Deprecated/Obsolete.
3. Nếu tính năng đến từ UPM, mở **package documentation** đúng bản và kiểm tra trạng thái Released/Pre-release/Experimental, phiên bản tối thiểu của Editor, package phụ thuộc.
4. Nếu dùng Asset Store hoặc plugin ngoài, đọc compatibility matrix, release notes và yêu cầu hệ điều hành của nhà cung cấp.
5. Nếu tính năng phụ thuộc phần cứng hoặc platform API, xác nhận bằng bản build thử trên thiết bị.

Ví dụ: **CoreCLR** được nhắc đến trong thông báo Unity 6.7 LTS, nhưng nhà phát triển vẫn phải phân biệt phần nào là tính năng thử nghiệm với khả năng sử dụng thật sự cho từng mục tiêu build. Dòng chữ “có trong bản LTS” **không thay thế** trang trạng thái của chính tính năng.

### Bước 4 — Cài và thử nghiệm trong Unity Hub

1. Mở **Unity Hub > Installs > Install Editor**, chọn ứng viên trong danh sách phát hành chính thức hoặc Archive khi cần bản cũ.
2. Trong lúc cài, chọn module đúng nền tảng; nếu đã cài Editor, vào **Installs > Manage > Manage modules** (tên tùy phiên bản Hub) để bổ sung module.
3. Giữ song song Editor cũ và mới nếu đang đánh giá nâng cấp. Chỉ mở **bản sao dự án** bằng Editor mới.
4. Mở **Window > Package Manager** để xem lỗi dependency, nhãn trạng thái và các package thực sự được cài.
5. Mở Console, chạy Play Mode, build bản thử và ghi lại kết quả trên thiết bị đích.

Hub cho phép quản lý nhiều bản Editor và bộ module tương ứng; xem [hướng dẫn cài Editor](https://docs.unity.com/en-us/hub/add-editor) và [thêm module](https://docs.unity.com/en-us/hub/add-modules).

### Bước 5 — Ra quyết định bằng bằng chứng

Mẫu bảng dưới đây nên được điền từ **dữ liệu thực tế** của nhóm:

| Yêu cầu | Ứng viên A | Ứng viên B | Bằng chứng phải lưu |
| --- | --- | --- | --- |
| Editor còn được hỗ trợ hết kỳ bảo trì | Đạt/Không đạt | Đạt/Không đạt | Trang chính sách hỗ trợ và ngày tra cứu. |
| Package nhập liệu/asset quan trọng được hỗ trợ | Đạt/Chưa rõ | Đạt/Chưa rõ | Package version, documentation, changelog. |
| Build được cho nền tảng đích | Đạt/Không đạt | Đạt/Không đạt | Log build, module và SDK sử dụng. |
| Chạy ổn trên thiết bị đại diện | Đạt/Không đạt | Đạt/Không đạt | Thiết bị, OS, FPS, lỗi phát sinh. |
| Nâng cấp scene, prefab, script an toàn | Đạt/Không đạt | Đạt/Không đạt | Kết quả test và thay đổi cần sửa. |

**Không ghi “Đạt” cho ô chưa kiểm thử**. Nếu thiếu bằng chứng, đánh dấu “Chưa rõ”, nêu người phụ trách và thời điểm kiểm tra. Lựa chọn cuối cùng là phiên bản thỏa yêu cầu bắt buộc với mức rủi ro và chi phí duy trì chấp nhận được.

## 5. Ví dụ thực tế: chọn Editor cho game 2D Android

**Bối cảnh minh họa:** Nhóm bốn người xây dựng game xếp hình 2D Android, dùng scene, prefab, sprite, âm thanh, script `MonoBehaviour`, **Input System** và **Addressables**. Dự án dự kiến phát hành trong 8 tháng, duy trì ít nhất 18 tháng sau đó; có một plugin quảng cáo của bên thứ ba.

Cách xử lý:

1. Đưa một bản **Unity 6.7 LTS có bản vá ổn định** và một bản Update/Editor đã được plugin quảng cáo xác nhận vào danh sách ứng viên. Không chọn phiên bản chỉ vì số cao hơn.
2. Tra chính sách hỗ trợ của từng ứng viên; nếu dự kiến duy trì kéo dài, ưu tiên bản có lịch bảo trì phù hợp.
3. Kiểm tra **Input System** và **Addressables** trong Released packages, kiểm tra phiên bản package và dependencies cho **đúng Editor**, sau đó đọc bảng tương thích của plugin quảng cáo. Việc hai package chính thức được Released không chứng minh plugin quảng cáo được hỗ trợ.
4. Cài Android Build Support cùng các thành phần SDK/NDK/JDK cần thiết, thiết lập build profile/target Android.
5. Tạo bản chơi thử có một scene, một prefab tương tác bằng chạm, tài nguyên tải qua Addressables và một màn hình gọi plugin quảng cáo ở môi trường thử nghiệm.
6. Build, cài lên **ít nhất một thiết bị Android đại diện**, xem Console/Android log và đo thời gian tải, mức dùng bộ nhớ, FPS; so kết quả giữa hai ứng viên.
7. Ghi đủ phiên bản Editor, package, plugin, bộ SDK và kết luận “đạt/chưa đạt”. Chỉ khi các điều kiện quan trọng đều đạt mới chốt ứng viên.

**Kết luận đúng của tình huống không phải “Unity 6.7 LTS luôn tốt nhất”**, mà là: nếu ứng viên LTS đáp ứng được plugin quảng cáo, package và thiết bị trong thử nghiệm, chọn nó để có nền tảng bảo trì dài hạn; nếu plugin quan trọng chưa hỗ trợ, cân nhắc dùng bản đã được nhà cung cấp xác nhận hoặc trì hoãn nâng cấp đến khi được hỗ trợ.

## 6. Ghi phiên bản để nhóm có thể tái lập môi trường

Sau khi chọn Editor, cam kết phiên bản vào quy trình làm việc, không chỉ lưu trong một tin nhắn:

| Vị trí | Nội dung | Vai trò |
| --- | --- | --- |
| `ProjectSettings/ProjectVersion.txt` | Phiên bản Editor đã dùng để lưu dự án. | Giúp Unity Hub nhận diện bản Editor dự án mong đợi. |
| `Packages/manifest.json` | Danh sách package phụ thuộc trực tiếp, phiên bản/nguồn package. | Đầu vào cho UPM khi khôi phục dự án. |
| `Packages/packages-lock.json` | Kết quả phân giải package trực tiếp và gián tiếp. | Giúp lần phân giải sau tái tạo tập package ổn định hơn. |
| Tài liệu build/CI của nhóm | Editor chính xác, module, bộ SDK, backend, nền tảng, thời điểm kiểm chứng. | Giúp build trên máy khác/CI và so sánh lỗi. |

Với dự án dùng Git hoặc hệ quản lý phiên bản khác, lưu các tệp cấu hình cần thiết cùng `Assets` và `Packages`, bao gồm các tệp `.meta` thích hợp. Tránh cam kết thư mục cache sinh tự động chỉ để giải quyết vấn đề phiên bản. Khi đồng đội mở dự án, ưu tiên **đúng Editor đã khóa**; nếu Hub báo thiếu bản, cài bản phù hợp qua Hub hoặc Archive.

UPM có thể tính lại dependency khi đổi `manifest.json` hoặc package tùy chỉnh, nên **khóa package không có nghĩa không bao giờ thay đổi**. Xem [cơ chế dependency và lock file](https://docs.unity.com/en-us/engine/6000.7/manual/packages-list/dependencies-lp/upm-dependencies).

### Kiểm tra nhanh bằng C#

Có thể gắn một script nhỏ vào GameObject trong scene kiểm tra và xem Console khi chạy Play Mode:

~~~csharp
using UnityEngine;

public class UnityVersionProbe : MonoBehaviour
{
    private void Start()
    {
        Debug.Log("Unity version: " + Application.unityVersion);
        Debug.Log("Platform: " + Application.platform);

#if UNITY_6000_0_OR_NEWER
        Debug.Log("Compiled with Unity 6.0 or newer.");
#else
        Debug.Log("Compiled with a pre-Unity-6 editor.");
#endif

#if UNITY_ANDROID
        Debug.Log("Build target includes Android-specific code.");
#endif
    }
}
~~~

- `Application.unityVersion` báo phiên bản Unity chạy ứng dụng; `Application.platform` báo nền tảng đang chạy.
- `UNITY_6000_0_OR_NEWER` là **ký hiệu biên dịch** có sẵn cho nhánh Unity 6.0 trở lên, hữu ích khi một đoạn C# cần API khác theo phiên bản.
- `UNITY_ANDROID` kiểm tra điều kiện **biên dịch cho mục tiêu Android**; nó không chứng minh module đã cài, plugin đã hoạt động hoặc thiết bị thực tế đã được kiểm thử.
- Không lấy log từ Play Mode trên PC làm bằng chứng game chạy đúng trên Android/iOS. Muốn xác minh platform, phải build và chạy ở mục tiêu tương ứng.

Xem [Unity scripting symbol reference](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/script-compilation/conditional-compilation/scripting-symbol-reference).

## 7. Nâng cấp Editor mà vẫn kiểm soát rủi ro

Khi dự án đã có scene, prefab, asset, animation, shader, cấu hình vật lý và hàng trăm script, nâng cấp Editor là một **thay đổi kỹ thuật cần thử nghiệm**:

1. Ghi lại phiên bản Editor, package, plugin, số lượng lỗi Console và kết quả build trước nâng cấp.
2. Tạo commit/tag hoặc bản sao đầy đủ của dự án. Không thử nâng cấp trực tiếp trên bản duy nhất.
3. Đọc **Upgrade Guide**, release notes và known issues của phiên bản đích; kiểm tra các API bị deprecated/obsolete, render pipeline, SDK build và gói của bên thứ ba.
4. Cài bản Editor mới **song song** với bản cũ, mở bản sao dự án; để Unity thực hiện import/conversion nếu cần.
5. Xử lý lỗi Package Manager/Console, rồi chạy kiểm thử Play Mode, scene, prefab, nhập liệu, hiệu ứng và âm thanh.
6. Build ra từng nền tảng đích, so sánh hiệu năng và kích thước bản build với baseline; với thiết bị yếu, xem thêm CPU/GPU/memory bằng Unity Profiler.
7. Chỉ hợp nhất thay đổi cấu hình và cập nhật bản Editor chuẩn của nhóm sau khi vượt qua tiêu chí chấp nhận.

Đối với nâng cấp qua nhiều đời Unity, tài liệu Unity khuyến nghị cân nhắc nâng cấp tuần tự qua các phiên bản lớn, thay vì nhảy nhiều đời ngay một lần. Tham khảo [Upgrade your Unity project (Unity 6.7)](https://docs.unity.com/en-us/engine/6000.7/manual/upgrade-guides/upgrade-project).

**Không xem việc mở được một scene là kết quả nâng cấp thành công**: một dự án có thể không báo lỗi biên dịch nhưng shader đổi kết quả, nhập liệu chệch hành vi, prefab lỗi tham chiếu hoặc bản build di động giảm hiệu năng. Cần kiểm tra đủ nhánh gameplay và thiết bị.

## 8. Các nhầm lẫn phổ biến

| Nhầm lẫn | Cách kiểm chứng đúng |
| --- | --- |
| “Bản Unity mới nhất luôn là bản tốt nhất cho game của tôi.” | So với yêu cầu của dự án, hạn hỗ trợ, plugin và bản build thực tế. |
| “LTS nghĩa là tất cả tính năng đều ổn định.” | LTS là chính sách **Editor**; tính năng Experimental hoặc package riêng vẫn có thể tồn tại. |
| “Tính năng xuất hiện trong bản giới thiệu thì đã Supported.” | Đọc **Feature lifecycle**, release notes và trang tính năng của phiên bản đó. |
| “Package cài được trong Package Manager nghĩa là an toàn cho production.” | Kiểm tra nhãn Released/Pre-release/Experimental, phiên bản tương thích và dependencies. |
| “Chạy trong Editor nghĩa là chạy trên Android/iOS.” | Build và thử trên thiết bị/OS đích, kiểm tra module và SDK. |
| “Tôi có thể mở dự án đã nâng cấp bằng Editor cũ để quay lại.” | Trở về từ **backup hoặc version control**; downgrade có nguy cơ gây mất dữ liệu/không tương thích. |
| “Chỉ cần thống nhất số phiên bản major.” | Khóa **đầy đủ** phiên bản Editor và các package, ghi cả module/SDK cần thiết. |

## 9. Bài thực hành tự kiểm tra

**Đề bài:** Bạn tham gia dự án game 3D di động dùng URP, Input System, một plugin đăng nhập của bên thứ ba và hai thiết bị kiểm thử Android. Dự án dự kiến phát hành sau 6 tháng, bảo trì 12 tháng. Nhóm đang phân vân giữa một bản LTS và một bản Update thuộc Unity 6.

Hãy lập một bảng có **hai cột ứng viên Editor** và các dòng: thời hạn hỗ trợ; URP; Input System; tương thích plugin đăng nhập; Android Build Support/SDK; build thành công; kết quả chạy thực tế trên hai thiết bị; rủi ro nâng cấp. Với từng ô, ghi **Đạt**, **Không đạt** hoặc **Chưa xác minh** và đường dẫn/chứng cứ đã kiểm tra. Sau đó viết 4–6 câu giải thích lựa chọn của bạn. Không cần tải một phiên bản mới chỉ để hoàn thành bài nếu chưa có máy/thiết bị phù hợp; khi đó trình bày rõ các ô chưa được thử nghiệm.

**Gợi ý tự đối chiếu:**

- Bài làm nêu đầy đủ bản **Editor cụ thể** và ngày tra cứu lịch hỗ trợ; không chỉ ghi “Unity 6”.
- Có phân biệt trạng thái **tính năng**, **package** và **plugin bên thứ ba**; không coi một nguồn là bằng chứng thay cho tất cả.
- Có kết quả kiểm thử **trên thiết bị** hoặc ghi rõ chưa kiểm thử.
- Có quyết định có điều kiện, ví dụ: “chọn LTS nếu plugin đăng nhập đã được nhà cung cấp xác nhận và bản build vượt qua kiểm thử; nếu chưa, giữ ứng viên còn lại và mở đầu việc xác minh”.
- Có kế hoạch ghi lại các phiên bản trong kho mã và cách quay lại khi nâng cấp thất bại.

## Tài liệu tham khảo chính thức

1. Unity, [Unity 6 release support](https://unity.com/releases/unity-6/support) — phân biệt LTS và Update, chính sách bảo trì.
2. Unity, [Unity 6.7 LTS is now available, 09/12/2026](https://unity.com/blog/unity-6-7-lts-is-now-available) — mốc phát hành và cam kết LTS tại thời điểm biên soạn.
3. Unity, [Unity Download Archive](https://unity.com/releases/editor/archive) — tra phiên bản Editor cụ thể và release notes.
4. Unity Docs, [Feature lifecycle](https://docs.unity.com/en-us/engine/6000.7/manual/feature-lifecycle) — Supported, Experimental, Deprecated, Obsolete.
5. Unity Docs, [Released packages](https://docs.unity.com/en-us/engine/6000.7/manual/packages-list/packages-all/pack-safe) và [Package Manager details](https://docs.unity.com/en-us/engine/6000.0/manual/packages-list/upm-ui-window/upm-ui-details) — vòng đời và thông tin package.
6. Unity Hub, [Install Editor](https://docs.unity.com/en-us/hub/add-editor) và [Add modules](https://docs.unity.com/en-us/hub/add-modules) — quản lý Editor/build support.
7. Unity Docs, [Package dependency and resolution](https://docs.unity.com/en-us/engine/6000.7/manual/packages-list/dependencies-lp/upm-dependencies) — manifest, dependency, lock file.
8. Unity Docs, [Upgrade your Unity project](https://docs.unity.com/en-us/engine/6000.7/manual/upgrade-guides/upgrade-project) — nâng cấp dự án có kiểm soát.
9. Unity Docs, [Scripting symbol reference](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/script-compilation/conditional-compilation/scripting-symbol-reference) — ký hiệu biên dịch theo phiên bản và nền tảng.
