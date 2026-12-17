# Quản lý package và phụ thuộc bằng Package Manager

## Mục tiêu bài học

Trong Unity, một dự án game không chỉ gồm scene, GameObject, prefab và các script C# kế thừa `MonoBehaviour`. Dự án còn dùng những thư viện và công cụ như Input System, Cinemachine, Addressables, bộ công cụ render, kiểm thử, tích hợp dịch vụ hoặc SDK cho nền tảng đích. **Unity Package Manager (UPM)** giúp tìm, cài đặt, cập nhật, gỡ và xác định các **package** mà dự án cần.

Sau bài học, bạn có thể:

1. Phân biệt package UPM với asset package nhập vào thư mục `Assets`.
2. Dùng cửa sổ **Package Manager** để cài, cập nhật, gỡ và kiểm tra thông tin package.
3. Hiểu **phụ thuộc trực tiếp**, **phụ thuộc gián tiếp** và cách UPM giải quyết phiên bản.
4. Đọc đúng vai trò của `Packages/manifest.json`, `Packages/packages-lock.json` và `package.json` của một package.
5. Quản lý package từ Unity Registry, Git, thư mục cục bộ hoặc scoped registry với khả năng tái lập trên máy đồng đội và CI.
6. Xử lý có hệ thống các lỗi thường gặp sau khi thêm package hoặc nâng cấp Unity Editor.

Nội dung thuộc chương **Dự án và Editor** trong module **GAME_UNITY**: vận dụng Package Manager để tổ chức và phát hành trò chơi Unity, nơi tính tương thích của package có thể ảnh hưởng đến code, scene, prefab, tài nguyên, âm thanh và hiệu năng trên thiết bị đích.

---

## 1. Package là gì, vì sao phải quản lý phụ thuộc?

**Package** là đơn vị phân phối một chức năng, bộ công cụ hoặc tập tài nguyên có thể được Unity Editor tích hợp vào dự án. Một package UPM có thể chứa C# assemblies, Editor tooling, shader, tài liệu, test, samples hoặc tài nguyên dùng bởi các scene và prefab.

Ví dụ trong dự án game:

| Nhu cầu | Công cụ/package thường gặp | Tác động đến dự án |
| --- | --- | --- |
| Điều khiển bàn phím, tay cầm, cảm ứng | **Input System** | API đọc input, action asset, script điều khiển nhân vật. |
| Camera theo dõi nhân vật hoặc chuyển góc nhìn | **Cinemachine** | Camera rig, cấu hình quay/chuyển cảnh. |
| Tải và phát hành tài nguyên theo nhóm | **Addressables** | Asset reference, quy trình build và tải tài nguyên. |
| Kiểm thử tự động | **Test Framework** | Edit Mode tests, Play Mode tests. |
| Hệ thống giao diện, render hoặc multiplayer | Các package theo nhu cầu và phiên bản Unity | Component, shader, mã giao tiếp hoặc cấu hình build. |

Tên package là **định danh máy đọc được**, chẳng hạn `com.unity.inputsystem`; tên dễ đọc trong giao diện có thể là **Input System**. Khi ghi cấu hình hoặc trao đổi lỗi, dùng đúng định danh package, phiên bản và nguồn phân phối.

### Package UPM và asset package không giống nhau

Unity có hai kiểu phân phối mà Package Manager có thể thao tác:

| Tiêu chí | UPM package | Asset package (`.unitypackage`) |
| --- | --- | --- |
| Cách thêm | **Install** từ registry, Git, local… | **Download** rồi **Import** từ My Assets/Asset Store hoặc nhập tệp. |
| Nơi tích hợp trong project | Thuộc hệ thống `Packages` và các nguồn package; nội dung tải có thể nằm trong cache. | Chép nội dung được chọn vào `Assets`. |
| Quản lý phụ thuộc package | Có, qua package manifest và UPM. | Không có đồ thị phụ thuộc UPM tự động. |
| Đổi phiên bản/gỡ | Thường quản lý bằng Package Manager và project manifest. | Phải kiểm tra các file đã import trong `Assets`; không thể giả định nút **Remove** của UPM sẽ dọn hết. |
| Ví dụ điển hình | Input System, Cinemachine, thư viện C# đóng gói. | Mô hình 3D, texture, âm thanh, prefab tải từ Asset Store. |

**Lưu ý:** một sản phẩm trên Asset Store có thể được phát hành theo định dạng UPM hoặc asset package; cần xem **kiểu phân phối thực tế**. “Mua/tải được trên Asset Store” không tự động có nghĩa là UPM sẽ giải quyết các phụ thuộc của nó.

## 2. Mở Package Manager và đọc giao diện

Trong Unity Editor, vào **Window > Package Management > Package Manager** hoặc **Window > Package Manager**, tùy bản Editor. Cửa sổ này thường có các phần:

- **Navigation/Context**: chuyển giữa **In Project**, **Unity Registry**, **My Assets**, **Built-in** và có thể **My Registries**.
- **Danh sách package**: tìm theo tên, lọc theo nguồn/trạng thái, kiểm tra bản nào đã cài.
- **Details**: xem mô tả, phiên bản, compatibility, release notes/changelog, dependencies, samples và cảnh báo.
- **Install/Update/Remove**: thao tác với package đang chọn.
- **Nút Add (`+`)**: thêm package theo tên, Git URL, đường dẫn cục bộ hoặc tarball khi loại nguồn đó được hỗ trợ.

Tên nút và cách trình bày có thể thay đổi giữa các thế hệ Unity. Hãy nhận diện **chức năng** thay vì chỉ học thuộc vị trí một nút.

### Những nguồn package bạn thường gặp

| Nguồn | Dùng khi nào? | Điều cần kiểm tra |
| --- | --- | --- |
| **Unity Registry** | Cần gói chính thức do Unity phân phối. | Phiên bản được cung cấp cho Editor đang dùng; trạng thái vòng đời, dependencies. |
| **In Project** | Muốn xem những gì project đang sử dụng. | Phiên bản đã giải quyết thực tế, nguồn gốc và khả năng gỡ. |
| **Built-in** | Bật/tắt gói chức năng tích hợp sẵn do bản Editor cung cấp. | Không nhầm với package tùy chọn trên registry. |
| **My Assets** | Tải/import tài sản đã có trên tài khoản Unity. | Định dạng asset package hay UPM, quyền truy cập và tác động đến `Assets`. |
| **Git URL** | Dùng package trong một repository có chứa manifest `package.json`. | Repository đáng tin, đường dẫn package, tag/commit, Git và quyền truy cập. |
| **Local folder / tarball** | Phát triển package nội bộ hoặc thử một gói có sẵn trên máy. | Tính di động của đường dẫn, cách chia sẻ cho đồng đội/CI. |
| **Scoped registry** | Tổ chức phát hành package riêng hoặc dùng registry đối tác. | URL, scopes, xác thực, độ tin cậy nguồn và tương thích với UPM. |

Package không phải là “một phần vĩnh viễn của Unity Editor”. Cùng một Editor, hai project có thể có danh sách package và phiên bản rất khác nhau.

## 3. Cài đặt, cập nhật và gỡ một package

### 3.1. Cài package chính thức

Ví dụ nhóm cần **Input System** để điều khiển nhân vật:

1. Mở dự án đúng Unity Editor mà nhóm đã chốt.
2. Mở **Package Manager**, chuyển sang **Unity Registry**.
3. Tìm **Input System**, mở trang thông tin package.
4. Đọc mô tả, **Version History**, **Dependencies**, hướng dẫn và trạng thái hỗ trợ của bản định cài.
5. Chọn phiên bản tương thích và bấm **Install**. Unity có thể tải thêm package mà Input System phụ thuộc.
6. Đợi Package Manager giải quyết xong; mở **Console** xem có lỗi compile, registry hay dependency.
7. Với Input System, xem yêu cầu **Active Input Handling** trong **Edit > Project Settings > Player**. Unity có thể đề nghị thay đổi thiết lập và khởi động lại Editor để áp dụng. Kiểm tra điều khiển trong Play Mode và trên thiết bị đích.

Kết quả mong đợi: package xuất hiện trong **In Project**; dự án có dependency trực tiếp tương ứng trong `Packages/manifest.json` (nếu cài theo kiểu package registry thông thường); Console không báo lỗi mới do cài đặt.

Đừng tự kết luận rằng game đã điều khiển được trên điện thoại chỉ vì cài Input System thành công. Dự án còn cần action/binding phù hợp và kiểm thử cảm ứng trên thiết bị thật.

### 3.2. Cập nhật package

Khi thấy phiên bản mới, đừng chọn **Update** ngay chỉ vì nó được gắn nhãn “Latest”:

1. Xem version hiện tại và version đề xuất.
2. Đọc **changelog**, migration/upgrade notes và yêu cầu Unity Editor.
3. Kiểm tra các package và plugin khác có phụ thuộc vào API phiên bản cũ không.
4. Tạo commit hoặc bản sao dự án, sau đó cập nhật **một nhóm package có liên hệ rõ ràng**.
5. Chờ Editor import/compile, sửa lỗi API nếu có.
6. Chạy lại Play Mode, các scene quan trọng, kiểm thử build và hiệu năng trên thiết bị đích.

**Semantic Versioning (SemVer)** thường viết theo dạng `MAJOR.MINOR.PATCH`:

- **MAJOR**: có thể có thay đổi API không tương thích.
- **MINOR**: thường bổ sung tính năng có tương thích ngược.
- **PATCH**: thường sửa lỗi.

Đó là **quy ước mô tả ý định phiên bản**, không phải bảo đảm package sẽ an toàn trong mọi project. Luôn đọc ghi chú phát hành, kể cả khi chỉ đổi patch.

### 3.3. Gỡ package

Trong **In Project**, chọn package và dùng **Remove** nếu thao tác này khả dụng. Sau đó kiểm tra:

- Console có báo `The type or namespace name ... could not be found` hoặc lỗi missing script không.
- Scene/prefab có còn component, asset hoặc reference phụ thuộc vào package đã gỡ không.
- Project Settings, asmdef, script và pipeline build có còn tham chiếu tới package đó không.
- Package có còn tồn tại dưới dạng **phụ thuộc gián tiếp** do package khác yêu cầu không.

**Gỡ dependency trực tiếp không nhất thiết gỡ được toàn bộ package khỏi đồ thị**. Nếu package khác vẫn cần nó, UPM có thể tiếp tục cài đặt dưới dạng phụ thuộc gián tiếp. Không xóa thủ công file trong cache để “ép gỡ”.

## 4. Phụ thuộc trực tiếp, gián tiếp và đồ thị phiên bản

Giả sử game dùng hai package có chức năng khác nhau:

~~~mermaid
flowchart TD
    Game["Dự án Unity<br/>Packages/manifest.json"]
    Camera["Package Camera<br/>phụ thuộc trực tiếp"]
    Gameplay["Package Gameplay<br/>phụ thuộc trực tiếp"]
    Core["Package Core<br/>phụ thuộc gián tiếp"]
    Game --> Camera
    Game --> Gameplay
    Camera --> Core
    Gameplay --> Core
~~~

- **Phụ thuộc trực tiếp (direct dependency):** do project khai báo trong `Packages/manifest.json`; ví dụ bạn chủ động cài package Camera.
- **Phụ thuộc gián tiếp (indirect/transitive dependency):** package khác cần để hoạt động; nhà phát triển package khai báo chúng trong `package.json` của chính package đó.
- **Dependency graph:** toàn bộ mối quan hệ giữa project và các package, dùng để chọn một tập phiên bản có thể cùng tồn tại.

UPM tính toán cả phụ thuộc trực tiếp lẫn gián tiếp và chỉ dùng **một phiên bản** cho mỗi định danh package trong đồ thị đã giải quyết. Ví dụ, nếu Camera cần Core phiên bản thấp còn Gameplay cần Core phiên bản cao, UPM phải chọn phiên bản thỏa quy tắc giải quyết phụ thuộc. Nếu không thỏa được, nó báo xung đột. **Phiên bản khai báo trực tiếp không phải lúc nào cũng là phiên bản thực sự được cài**, vì phiên bản gián tiếp khác có thể buộc Unity nâng lựa chọn. Kiểm tra **Package Manager Details** và `packages-lock.json` để biết kết quả thực tế.

### Ví dụ tình huống xung đột

Giả sử (chỉ là dữ kiện minh họa, không phải package có thật):

- Project yêu cầu `com.example.camera@1.0.0` và `com.example.gameplay@2.0.0`.
- Camera yêu cầu `com.example.core@1.1.0`.
- Gameplay yêu cầu `com.example.core@1.3.0`.

Bạn **không nên tự sao chép hai phiên bản Core vào `Packages`**. Hãy xem UPM đã chọn phiên bản Core nào, đọc thông báo giải quyết phụ thuộc và kiểm tra hai package có cùng hỗ trợ phiên bản được chọn không. Nếu không, đánh giá cập nhật/giảm phiên bản Camera hoặc Gameplay, thay package không tương thích hoặc làm việc với tác giả. Việc ép một phiên bản thấp hơn có thể tạo lỗi biên dịch hoặc lỗi khi chơi.

Từ **Unity 6.3 trở lên**, tài liệu Unity còn mô tả tùy chọn `pinnedPackages` trong project manifest để **buộc một dependency trực tiếp dùng phiên bản cụ thể**. Đây là công cụ nâng cao: pin có thể cố định một bản không tương thích với package khác hoặc Editor, vì vậy chỉ dùng sau khi hiểu nguyên nhân xung đột và đã kiểm thử. Không giả định tính năng này tồn tại trong mọi bản Editor cũ.

## 5. Ba file thường bị nhầm lẫn

| File | Ai quản lý? | Mục đích |
| --- | --- | --- |
| `Packages/manifest.json` | Project, do Package Manager cập nhật hoặc người quản trị sửa có kiểm soát. | Khai báo **dependency trực tiếp** và cấu hình nguồn package của project. |
| `Packages/packages-lock.json` | UPM sinh/cập nhật sau khi giải quyết dependency. | Ghi **kết quả** các phiên bản và nguồn package đã được chọn, gồm dependency gián tiếp. |
| `<package-root>/package.json` | Tác giả package. | Định danh, phiên bản, mô tả, package dependencies, yêu cầu Editor... của **một package**. |

### 5.1. `manifest.json`: project yêu cầu những gì?

Ví dụ rút gọn:

~~~json
{
  "dependencies": {
    "com.unity.inputsystem": "1.7.0"
  }
}
~~~

Ý nghĩa: project **yêu cầu** phiên bản `1.7.0` của package `com.unity.inputsystem`. Đây là **ví dụ cú pháp**, không phải phiên bản được khuyên dùng cho mọi Unity Editor; khi thực hành, thay bằng phiên bản được Package Manager đánh dấu tương thích với Editor của bạn. File thật có thể chứa nhiều dependency và trường cấu hình khác.

Khi dùng cửa sổ Package Manager để cài một package chính thức, Unity thường tự cập nhật `manifest.json`. Sửa tay chỉ nên thực hiện khi hiểu cấu trúc JSON, tên package và cơ chế resolution. **Không ghi chú bằng `// comment` trong JSON**, không để dấu phẩy thừa và không tùy tiện xóa các mục không hiểu chức năng.

### 5.2. `packages-lock.json`: Unity thực sự giải quyết ra sao?

Sau khi giải quyết các dependency thành công, Unity ghi trạng thái vào `Packages/packages-lock.json`. File này giúp những lần mở project sau và máy đồng đội tái lập tập package, đồng thời giảm công tính lại dependency.

Phân biệt:

- `manifest.json`: **điều project đề nghị dùng**.
- `packages-lock.json`: **tập package UPM đã chọn để đáp ứng đề nghị đó**.

Lock file không bảo đảm mọi trường hợp đều tuyệt đối bất biến: đổi manifest, thay nội dung manifest của package local/embedded, thay cấu hình resolution hoặc cập nhật Git dependency có thể khiến Unity tính lại. Không sửa trực tiếp `packages-lock.json` để “chữa” xung đột. Hãy giải quyết nguyên nhân trong manifest, package hoặc phiên bản Editor, rồi để UPM tái tạo kết quả.

### 5.3. `package.json`: tác giả package công bố gì?

Một package riêng do nhóm phát triển có thể khai báo như sau:

~~~json
{
  "name": "com.example.gameplay",
  "version": "1.2.3",
  "displayName": "Example Gameplay",
  "unity": "6000.0",
  "description": "Package minh hoa cho gameplay.",
  "dependencies": {
    "com.example.core": "1.1.0"
  }
}
~~~

Đây là một **manifest package minh họa**. Tác giả package dùng `dependencies` để ghi dependency của chính package, còn project dùng `Packages/manifest.json` để khai báo những package project trực tiếp cần. Đừng nhầm hai vị trí vì chúng đều có trường `dependencies`.

Trong các package UPM được tải từ registry hoặc Git, code thường được quản lý như nội dung **package**. Không chỉnh trực tiếp file trong thư mục cache: lần giải quyết/cập nhật sau có thể thay thế chúng. Nếu cần phát triển phiên bản riêng, dùng package local/embedded có kiểm soát hoặc tạo package nội bộ và version hóa.

## 6. Cài package từ Git, local và scoped registry

### 6.1. Package từ Git

Dùng nút **Add > Install package from git URL** (tên mục tùy Editor), cung cấp URL Git tới repository chứa package UPM. Ví dụ mang tính minh họa:

~~~text
https://git.example.com/game/com.example.gameplay.git#v1.2.3
~~~

- `#v1.2.3` chọn một **Git tag** nếu repo có tag đó; bạn cũng có thể chỉ định nhánh hoặc **full commit hash**.
- Nếu package nằm trong thư mục con của repo, dùng cú pháp `?path=/Packages/com.example.gameplay#v1.2.3`: phần `?path=` đứng **trước** phần revision `#...`.
- Muốn kết quả xây dựng đáng tin cậy, nên ưu tiên **commit cụ thể** (hoặc tag bất biến do nhóm quản lý) và kiểm tra commit đã được khóa trong lock file. Nếu dùng tên nhánh, nội dung nhánh có thể đổi theo thời gian.
- Máy phát triển/CI cần có Git khả dụng; nếu repository dùng Git LFS, cần xử lý đầy đủ yêu cầu Git LFS và quyền truy cập.
- Với repository riêng tư, thiết lập xác thực trên máy/CI theo hướng dẫn bảo mật; **không đặt token hoặc mật khẩu trực tiếp vào `manifest.json` được commit lên Git**.

Git URL và scoped registry là nguồn chạy mã của bên thứ ba. Chỉ dùng nguồn đã được xem xét độ tin cậy, giấy phép và khả năng bảo trì.

### 6.2. Package từ thư mục local, tarball hoặc embedded

- **Local folder**: thích hợp khi bạn đang phát triển một package dùng chung giữa nhiều project; package phải có `package.json` hợp lệ. Đường dẫn tuyệt đối gắn với máy cá nhân có thể khiến máy đồng đội không mở được project.
- **Tarball (`.tgz`)**: dùng khi bạn được cung cấp gói UPM đã đóng gói; kiểm tra nguồn và phiên bản.
- **Embedded package**: có mã nguồn của package ngay trong `Packages/<package-name>/` của project. Unity phát hiện package qua `package.json` trong thư mục đó; phù hợp khi cần tự chỉnh sửa package thuộc dự án. Chỉ dùng khi thực sự sở hữu và quản lý biến thể đó.

Với package local/embedded, đội phát triển cần xác định rõ **nguồn sự thật**: package được sửa ở repo nào, ai phát hành version, và cách CI nhận được nội dung giống máy cá nhân.

### 6.3. Scoped registry

**Scoped registry** là máy chủ chứa package theo một namespace; ví dụ nhóm dùng registry riêng cho các package có tên bắt đầu bằng `com.example`. Cấu hình qua **Edit > Project Settings > Package Manager** hoặc phần `scopedRegistries` trong project manifest, tùy Editor.

Ví dụ rút gọn, dùng **địa chỉ giả lập**:

~~~json
{
  "scopedRegistries": [
    {
      "name": "Example Internal",
      "url": "https://registry.example.com",
      "scopes": ["com.example"]
    }
  ],
  "dependencies": {
    "com.example.gameplay": "1.2.3"
  }
}
~~~

Khi tra `com.example.gameplay`, UPM sẽ xét scoped registry phù hợp. Mẫu trên chỉ minh họa cấu trúc, **không có package thật để cài**. Registry phải hỗ trợ giao thức tương thích; thêm URL không đủ để chứng minh server hoạt động. Việc thiết lập registry mới có thể làm thay đổi nơi Unity tìm và tải mã của dự án: yêu cầu cả nhóm rà soát nguồn trước khi chấp nhận.

## 7. Quy trình làm việc nhóm để giữ dependency ổn định

Khi một thành viên thêm package trên máy riêng, mục tiêu là đồng đội và CI có thể mở đúng dự án, biên dịch C#, chạy scene/prefab và build sản phẩm tương đương.

1. **Khóa Unity Editor**: ghi phiên bản Editor đầy đủ và kiểm tra `ProjectSettings/ProjectVersion.txt`.
2. **Ghi nhu cầu package**: tên chính xác, phiên bản, nguồn, tính năng sử dụng, nền tảng cần hỗ trợ và lý do thay đổi.
3. **Thay đổi qua Package Manager**: để UPM giải quyết dependency, ghi lại các lỗi/phát sinh.
4. **Xem thay đổi**: kiểm tra diff của `Packages/manifest.json` và `Packages/packages-lock.json`, lưu ý package được thêm/gỡ gián tiếp và cấu hình registry.
5. **Chạy kiểm chứng**: Console không có lỗi mới, script compile, mở scene, thử prefab, chạy Play Mode, kiểm tra build và thiết bị đích có sử dụng package đó.
6. **Commit cấu hình cần thiết**: đưa `Packages/manifest.json`, `Packages/packages-lock.json` và file project liên quan vào version control cùng thay đổi code/asset. Nếu dùng embedded package, commit cả nguồn cần thiết.
7. **Để CI khôi phục project**: dùng đúng Editor và thông tin xác thực registry/Git riêng của CI, sau đó chạy build/test có thể lặp lại.
8. **Ghi cách quay lại**: commit trước thay đổi package và cách khôi phục dự án nếu lỗi. Khi rollback, khôi phục thống nhất cả manifest, lock file và code/asset được chỉnh cùng đợt.

Ví dụ command **chỉ để xem diff** trong thư mục project dùng Git:

~~~bash
git diff -- Packages/manifest.json Packages/packages-lock.json
~~~

Đừng commit **Library/PackageCache** chỉ để chia sẻ package đã tải: đó là dữ liệu cache để Unity phục hồi từ cấu hình. Tránh đưa credential registry, token Git hay đường dẫn riêng của một máy vào project chung.

### Khi package được cập nhật có ảnh hưởng gì?

Ví dụ đổi Input System có thể buộc sửa mã C#, cấu hình input action và cách xử lý thiết bị; đổi Cinemachine có thể tác động đến camera component trong scene/prefab; đổi package render có thể ảnh hưởng vật liệu/shader và hiệu năng GPU. Vì vậy review dependency cần xem cả hành vi của game, không chỉ so sánh hai dòng trong JSON.

## 8. Chẩn đoán lỗi Package Manager theo triệu chứng

| Triệu chứng | Khả năng thường gặp | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `Package ... not found`, không tìm thấy tên | Sai tên package, nhầm nguồn, phiên bản không còn ở registry hoặc chưa cấu hình scoped registry. | Xem package ID, context Unity Registry/My Registries, link package và phiên bản Editor. |
| `Unable to resolve packages`, lỗi version/dependency | Nhiều package yêu cầu phiên bản không tương thích; manifest sai; package đang ở bản không hỗ trợ Editor. | Đọc lỗi trong Console, so sánh các dependencies, kiểm tra manifest và chọn tập phiên bản phù hợp. |
| `Could not resolve host` hoặc không kết nối registry | Mạng, DNS, proxy/firewall, đăng nhập hoặc registry ngừng hoạt động. | Kiểm tra kết nối, URL registry, Unity account và cấu hình mạng; dùng công cụ chẩn đoán UPM nếu cần. |
| `No 'git' executable was found` | Git chưa cài hoặc không nằm trong PATH của tiến trình Editor/Hub. | Cài Git đúng cách, kiểm tra PATH, khởi động lại Editor/Hub. |
| `Repository not found` hoặc lỗi quyền truy cập Git | Git URL sai, revision/path không tồn tại, repo private chưa xác thực. | Kiểm tra URL, thứ tự `?path=...#revision`, tag/commit và quyền truy cập. |
| Package đã cài nhưng script báo thiếu namespace | Assembly/API đổi, asmdef không tham chiếu đúng, package không active hoặc project có lỗi compile khác. | Kiểm tra phiên bản package, Console, assembly definitions, scripting symbols và ví dụ chính thức của đúng bản. |
| Máy A chạy, máy B không chạy | Khác Editor, lock file chưa commit, đường dẫn local, credential registry hoặc Git khác nhau. | So phiên bản Editor, `manifest.json`, `packages-lock.json`, nguồn package và khả năng truy cập. |
| Gỡ package nhưng thành phần vẫn hiện | Package còn là indirect dependency hoặc có file `Assets` đã import thủ công. | Xem đồ thị phụ thuộc, nguồn package và các file trong `Assets`; xóa tham chiếu có kiểm soát. |

**Quy trình xử lý an toàn:**

1. Ghi lại **thông báo lỗi đầy đủ** trong Package Manager/Console, Editor version, package ID và thao tác vừa làm.
2. Kiểm tra `manifest.json` có JSON hợp lệ, package nguồn đúng và các dependency tương thích.
3. Đọc thông tin trong Package Manager; tra tài liệu của **đúng phiên bản Editor/package**.
4. So sánh với commit trước khi lỗi xuất hiện và thử hoàn tác thay đổi package trên một nhánh/bản sao.
5. Nếu nghi vấn cache hoặc lỗi import, xem hướng dẫn troubleshooting chính thức; **sao lưu trước các thao tác xóa/tái tạo thư mục** và không tự xóa toàn bộ `Packages`, vì có thể làm mất embedded package hoặc cấu hình quan trọng.

Khi package không được truy cập do mạng hoặc xác thực, xóa cache thường **không giải quyết nguyên nhân**. Khi lỗi xuất hiện sau nâng cấp Editor, cần đối chiếu cả yêu cầu Unity version của package.

## 9. Ví dụ thực tế: thêm Input System và Addressables vào game Android 2D

**Bối cảnh giả định:** nhóm ba người làm game chạy trên Android. Game có scene Menu, scene Gameplay, prefab nhân vật, âm thanh nhảy, sprites và scripts C#. Người chơi sử dụng nút cảm ứng; nội dung mở khóa theo màn và cần nạp tài nguyên theo nhóm. Nhóm quyết định thử **Input System** và **Addressables**.

### Thực hiện

1. **Ghi yêu cầu:** Input System phải đọc chạm đúng trên Android; Addressables phải tìm/tải được tài nguyên của màn hiện tại. Chọn đúng Unity Editor được dự án hỗ trợ.
2. **Đánh giá:** trong Unity Registry, mở từng package và ghi version, trạng thái, dependencies và tài liệu. Không suy ra phiên bản phù hợp chỉ từ tên.
3. **Cài riêng từng package:** trước tiên Input System, để UPM hoàn tất và kiểm tra Console; sau đó cài Addressables, tiếp tục kiểm tra dependency graph.
4. **Kiểm thử Input System:** tạo action cho thao tác nhảy, gán vào script điều khiển nhân vật, chạy Play Mode bằng thiết bị đầu vào thích hợp; build và thử chạm trên điện thoại.
5. **Kiểm thử Addressables:** cấu hình một sprite hoặc prefab làm tài nguyên có địa chỉ, tạo nội dung Addressables theo quy trình của package, chạy thử nạp và giải phóng tài nguyên. Ghi lại lỗi load và thời gian tải.
6. **Kiểm tra phiên bản:** so sánh `manifest.json` và `packages-lock.json` trước/sau thay đổi. Nếu UPM thêm phụ thuộc gián tiếp, ghi nhận lý do nhưng không chỉnh lock file bằng tay.
7. **Build trên thiết bị:** chạy cả scene Menu và Gameplay, thử chuyển màn, tương tác, phát âm thanh, nạp tài nguyên và xem memory/Profiler để bảo đảm thao tác package không khiến thiết bị vượt ngân sách.
8. **Bàn giao:** commit hai file package, action assets, cấu hình Addressables và script/prefab thay đổi; đồng đội mở project bằng đúng Editor rồi tự build lại.

### Một phép thử C# nhỏ cho Input System

Sau khi cài và kích hoạt Input System, thêm script sau vào GameObject trong scene kiểm thử:

~~~csharp
using UnityEngine;
using UnityEngine.InputSystem;

public class PackageInputProbe : MonoBehaviour
{
    private void Update()
    {
        // Dùng để xác minh input bàn phím trong Editor,
        // chưa phải kiểm thử điều khiển cảm ứng trên Android.
        if (Keyboard.current != null &&
            Keyboard.current.spaceKey.wasPressedThisFrame)
        {
            Debug.Log("Input System nhận phím Space.");
        }
    }
}
~~~

Nếu Editor biên dịch được và Console in log khi nhấn Space trong Play Mode, đó là **một bằng chứng nhỏ** rằng namespace/API của package đang dùng hoạt động với bàn phím. Để xác minh **game Android**, phải dùng action/binding cảm ứng phù hợp và thử bản build trên thiết bị. Nếu script không biên dịch, xem trước hết package có thực sự được cài và **Active Input Handling** được cấu hình đúng chưa.

### Kết quả kiểm chứng mong đợi

| Nội dung kiểm tra | Tiêu chí đạt |
| --- | --- |
| UPM giải quyết phụ thuộc | Không có lỗi resolve mới trong Package Manager/Console. |
| Input System | Script/action biên dịch, đọc input đúng trên Editor **và** Android theo thiết kế. |
| Addressables | Tài nguyên mục tiêu được build/load đúng, lỗi missing reference hoặc runtime load được xử lý. |
| Scene và prefab | Không xuất hiện missing script, missing component hay tham chiếu hỏng. |
| Máy đồng đội/CI | Dùng đúng Editor, khôi phục được dependency và build thành công. |
| Thiết bị đích | Chạy ổn định trong ngưỡng CPU/GPU/memory và tốc độ tải đã đặt ra. |

Bài học rút ra: Package Manager quản lý **nguồn và quan hệ phụ thuộc**, còn tính đúng đắn của gameplay, scene, asset, âm thanh và hiệu năng phải được xác nhận bằng kiểm thử riêng.

## 10. Bài thực hành tự kiểm tra

**Yêu cầu:** Tạo hoặc dùng một project Unity thử nghiệm có Git. Chọn **một** package chính thức phù hợp với Editor, ví dụ Cinemachine hoặc Input System. Thực hiện cài đặt, xem phiên bản, quan sát thay đổi của hai file `manifest.json`/`packages-lock.json`, xác định dependency trực tiếp và ít nhất một phụ thuộc gián tiếp **nếu đồ thị thực tế có**. Sau đó tạo một scene thử tối thiểu để dùng chức năng package và chạy Play Mode.

Trả lời bốn câu:

1. Định danh package là gì, bản đang dùng là gì, và bạn lấy thông tin đó ở đâu trong Package Manager?
2. Package đến từ nguồn nào? Đâu là direct dependency và đâu là các indirect dependency nếu có?
3. `manifest.json` và `packages-lock.json` khác nhau thế nào; sau khi cài package, các file thay đổi ra sao?
4. Nếu đồng đội không cài được package từ Git/scoped registry, bạn sẽ kiểm tra gì trước khi đụng vào cache hoặc xóa thư mục?

**Tự đối chiếu:** bài làm tốt có ảnh/ghi chép từ Package Manager, tên package và phiên bản **thực**, diff của hai file cấu hình, log hoặc kết quả Play Mode, và lời giải thích phân biệt **declared version** với **resolved version**. Nếu package không tạo indirect dependency, ghi “không có phụ thuộc gián tiếp trong trường hợp này”; đừng bịa dữ kiện để đủ chỉ tiêu.

## 11. Ghi nhớ khi sử dụng Package Manager

- Package Manager quản lý **package trên từng project**; Unity Editor, package và platform build là các lớp phiên bản khác nhau.
- Thêm, nâng cấp hay gỡ package đều có thể tác động đến **script C#, scene, prefab, asset, build và thiết bị đích**.
- `manifest.json` khai báo dependency **trực tiếp**; `packages-lock.json` lưu kết quả resolution; `package.json` là manifest của **một package**.
- Chọn phiên bản dựa trên **compatibility, dependency, trạng thái hỗ trợ và kết quả test**, không chỉ nhãn “Latest”.
- Cập nhật có kiểm soát, version hóa manifest và lock file cùng thay đổi mã nguồn. Nếu dependency đến từ Git/private registry, CI phải được cấp quyền truy cập hợp lệ.
- Kiểm tra Console, Play Mode và bản build thực tế sau mỗi thay đổi ảnh hưởng đến gameplay hoặc tài nguyên.

## Nguồn tham khảo chính thức

1. [Unity Package Manager: Introduction to packages (Unity 6.7)](https://docs.unity.com/en-us/engine/6000.7/manual/packages-list/packages/upm-concepts) — package, registry, manifest và phiên bản.
2. [How Unity works with packages](https://docs.unity.com/en-us/engine/6000.7/manual/packages-list/packages/upm-overview) — cách UPM đọc manifest và lấy package.
3. [Differences between package types](https://docs.unity.com/en-us/engine/6000.7/manual/packages-list/packages/upm-package-types) — UPM và `.unitypackage`.
4. [Package Manager window reference](https://docs.unity.com/en-us/engine/6000.0/manual/packages-list/upm-ui-window/upm-ui) — thao tác và cấu trúc giao diện.
5. [Package dependency and resolution](https://docs.unity.com/en-us/engine/6000.7/manual/packages-list/dependencies-lp/upm-dependencies) — direct/indirect dependency, graph, version override và lock.
6. [Project manifest file](https://docs.unity.com/en-us/engine/6000.3/manual/packages-list/managing-packages-manifest/upm-manifest-prj) — `manifest.json`, cấu hình registry và resolution.
7. [Lock files](https://docs.unity.com/en-us/engine/6000.0/manual/packages-list/dependencies-lp/upm-conflicts-auto) — cơ chế tái lập phiên bản.
8. [Introduction to Git dependencies](https://docs.unity.com/en-us/engine/6000.0/manual/packages-list/upm-git) — Git URL, revision, commit và đường dẫn con.
9. [Use a scoped registry](https://docs.unity.com/en-us/engine/6000.6/manual/packages-list/upm-scoped/use) — khai báo scoped registry và lưu ý bảo mật.
10. [Package Manager troubleshooting](https://docs.unity.com/en-us/engine/6000.7/manual/packages-list/upm-errors) — tìm nguyên nhân lỗi cài đặt, dependency, Git và registry.

> Với các đường dẫn tài liệu có mã phiên bản như `6000.7`, hãy đổi sang trang tài liệu **tương ứng với Editor của dự án** trước khi đưa một khuyến nghị kỹ thuật vào bản build phát hành.
