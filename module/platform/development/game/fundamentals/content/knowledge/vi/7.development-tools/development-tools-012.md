# So sánh vòng lặp sửa hành vi, chạy thử và tạo bản phân phối của ba engine trên cùng nguyên mẫu

> **Trọng tâm bài học:** so sánh vòng lặp làm game bằng đường từ một thay đổi đã xác định tới một bản chơi đúng, không chỉ thời gian bấm nút Play. **Nguyên tắc cốt lõi:** giữ cùng hợp đồng nguyên mẫu, ghi rõ cấu hình công cụ và chỉ tính hoàn tất sau khi thay đổi xuất hiện trong đúng bản chạy đã nghiệm thu.

## Mục tiêu học tập

- Phân rã lượt sửa thành chỉnh nguồn, cập nhật công cụ, khởi chạy và xác minh hành vi.
- Phân biệt thử trong editor, chạy project từ đầu và thử gói phân phối không phụ thuộc editor.
- Thiết kế cùng bộ thay đổi và ca nghiệm thu cho Unity, Unreal Engine và Godot mà không ép chúng dùng cùng kiến trúc nội bộ.
- Ghi riêng kết quả chạy nóng, mở lại và tạo gói theo điều kiện có thể tái lập.
- Chọn quy trình phù hợp với nhóm từ bằng chứng, lỗi và thời gian thay vì tuyên bố một engine luôn nhanh nhất.

## 1. Đơn vị so sánh là thay đổi có thể chơi lại

Một người đổi số điểm trong Inspector, một người sửa Blueprint và một người chỉnh GDScript đều có thể nói “sửa xong trong mười giây”. Ba câu ấy chưa cho biết:

- Đồng hồ bắt đầu trước khi tìm nguồn hay sau khi con trỏ đã ở đúng trường?
- Khoảng chờ compile, import và cập nhật editor có được tính không?
- Phiên thử bắt đầu mới hay còn giữ vật phẩm của lượt trước?
- Thay đổi đã lưu vào nguồn chuẩn hay chỉ còn trong đối tượng runtime?
- Gói gửi cho người khác có thật sự chứa thay đổi đó không?

Trong bài này, **lượt sửa hoàn tất** khi người thực hiện chỉ ra được đầu vào thay đổi, bản chạy đã nhận thay đổi, chuỗi thao tác và kết quả đối chiếu. Một bản build thành công nhưng không khởi chạy được chưa kết thúc lượt phân phối. Một phiên Play nhìn đúng nhưng nguồn chưa lưu cũng chưa tạo được thay đổi có thể tái lập.

### 1.1. Ba vòng có mục đích khác nhau

| Vòng | Câu hỏi | Đầu ra tối thiểu |
| --- | --- | --- |
| Sửa và thử cục bộ | Thay đổi có tạo hành vi mong muốn không? | Phiên thử mới, chuỗi thao tác và kết quả |
| Tái lập từ nguồn | Đóng rồi mở lại có còn đúng không? | Nguồn đã lưu, cấu hình, chạy lại từ đầu |
| Phân phối | Người không có editor có nhận đúng bản chơi không? | Toàn bộ gói chạy, mã phiên bản và phiếu thử |

Vòng đầu tạo phản hồi nhanh; hai vòng sau tìm phụ thuộc bị môi trường đang mở che khuất. Không bắt mọi lần đổi màu phải tạo release, nhưng cũng không dùng nhiều lần Play để thay cho một lần chạy gói độc lập.

### 1.2. Đo riêng bốn loại thay đổi

1. **P — Tham số:** đổi điểm mỗi vật phẩm từ 10 thành 20, không đổi kiểu dữ liệu.
2. **L — Hành vi:** đổi từ nhấn tương tác mới nhặt sang tự nhặt khi bước vào ô; vẫn chỉ cấp một lần.
3. **A — Tài nguyên/trình bày:** thay biểu tượng và thêm thông báo chữ xác nhận, không đổi luật.
4. **S — Cấu trúc:** thêm mã phiên, chặn phản hồi ván cũ sau khi bắt đầu lại.

Một cơ chế cập nhật nóng có thể phù hợp với P hoặc một số sửa L, nhưng cần kiểm tra lại khi S thay đổi cách tạo đối tượng, kiểu hoặc dữ liệu đã lưu. Không dùng thời gian sửa P để dự báo mọi công việc.

## 2. Khóa hợp đồng nguyên mẫu và điều kiện thử

### 2.1. Nguyên mẫu “Bốn bước gửi đèn”

Nguyên mẫu là một hàng năm ô, chỉ số **0..4**. Người chơi bắt đầu ở ô 0; một đèn nằm ở ô 2; trạm đích ở ô 4. Bản đầu có sáu bước hợp lệ. Tên nguyên mẫu gợi đường đi ngắn nhất tới đích, không có nghĩa mọi cấu hình đều chỉ có bốn bước.

Lõi luật dùng chỉ số ô và số nguyên, không dựa vào va chạm vật lý. Nhờ đó mặc định vật lý của từng engine không lặng lẽ trở thành biến thí nghiệm khác.

| Mục | Hợp đồng chung |
| --- | --- |
| Hiển thị | Nhìn từ trên xuống; cùng năm ô; chữ thể hiện điểm, bước và kết quả |
| Điều khiển | Nhấn trái/phải đi một ô; tương tác để nhặt; bắt đầu lại tạo ván mới |
| Bước | Chỉ di chuyển hợp lệ mới tiêu một bước; đi ra ngoài không tiêu bước |
| Nhặt bản đầu | Ở ô 2, nhấn tương tác, đèn còn; cộng 10 điểm |
| Thắng | Đến ô 4 sau khi đã nhặt đèn |
| Thua | Sau một bước hợp lệ, không thắng và không còn bước |
| Ưu tiên | Thắng được xét trước hết bước; tới đích bằng bước cuối vẫn thắng |
| Tính một lần | Mỗi ván chỉ có một lần cấp điểm; tương tác lặp không cấp thêm |
| Sau kết thúc | Lệnh gameplay không đổi kết quả; vẫn cho bắt đầu lại |
| Nguồn sự thật | Lõi luật quyết định; HUD/âm thanh chỉ trình bày kết quả |

Không bắt ba bản dùng cùng trục thế giới: mỗi adapter ánh xạ chỉ số ô sang không gian engine. Chọn cùng bố trí biểu kiến và tác vụ người chơi. Không so raw tọa độ giữa ba engine khi quy ước trục, đơn vị khác nhau.

Nếu một template cung cấp sẵn nhiều thành phần, ghi thời gian giữ, bỏ và tùy biến chúng trong phần thiết lập ban đầu. Không để một nhánh có thêm camera, vật lý hay mạng ngoài yêu cầu rồi gọi đó là cùng nguyên mẫu.

### 2.2. Ma trận thay đổi và nghiệm thu

Thực hiện P trước rồi L. Mỗi lượt bắt đầu từ mốc nguồn của chính engine đã xác nhận.

| Ca | Đầu vào | Kết quả |
| --- | --- | --- |
| B0 | Mở bản đầu | Ô 0, sáu bước, 0 điểm, đèn còn, đang chơi |
| B1 | Bản đầu: phải, phải, tương tác hai lần | Ô 2, bốn bước, 10 điểm; lần hai không cấp thêm |
| P1 | Sau P: cùng chuỗi B1 | 20 điểm, không phải 10 hoặc 40 |
| L1 | Sau L: phải, phải | Tự nhặt tại ô 2; bốn bước, 20 điểm |
| L2 | Sau L1: tương tác ba lần | Điểm vẫn 20; không phát thêm ba thông báo cấp thưởng |
| L3 | Cấu hình biên bốn bước, bắt đầu lại, đi phải bốn lần | Thắng với 0 bước còn lại |
| L4 | Cấu hình biên bốn bước: phải, trái, phải, trái | Thua ở ô 0, 0 điểm |
| L5 | Từ ô 0 đi trái | Gameplay không đổi; có phản hồi từ chối |
| R1 | Kết thúc rồi bắt đầu lại | Ô 0, điểm 0, đèn xuất hiện lại; không còn callback ván cũ tác động |
| D1 | Mở toàn bộ gói ngoài editor | Cùng ca luật của bản sửa; đúng mã phiên bản hiển thị |

L3/L4 là cấu hình biên riêng. Không đổi bản chính sáu bước thành bốn bước ở một engine rồi so với hai bản khác mà không ghi nhận.

### 2.3. Hồ sơ môi trường

Mỗi nhánh ghi:

- Engine/editor và phiên bản vá chính xác; nhánh tài liệu đã dùng.
- OS, CPU, RAM, GPU, ổ đĩa và chế độ nguồn điện.
- Compiler/SDK, backend script, renderer và nền tảng đích có liên quan.
- Template, package/plugin bắt buộc và tập tài nguyên.
- Cấu hình Play/reload, debugger, log và tối ưu hóa đang bật.
- Mốc nguồn trước/sau, scene/map khởi động, preset/profile tạo gói.
- Gói đầu ra, mã nhận diện, vị trí lưu và thời điểm thử.

Các ví dụ thao tác dưới đối chiếu Unity 6.0, Unreal Engine 5.5 và tài liệu Godot 4.x có phiên bản ở cuối bài. Chúng không yêu cầu nâng/hạ dự án đang làm. Trang export Godot được tra ở 4.6; trang scene/CLI ở 4.4. Khi đo thật phải chọn tài liệu khớp executable đang cài, không coi các trang đó là một cấu hình hỗn hợp đã được chạy nghiệm thu.

## 3. Cùng cổng kiểm tra, khác cơ chế editor

```mermaid
flowchart TD
    A["Chốt thay đổi và trạng thái đầu"] --> B["Sửa nguồn hoặc tài nguyên chuẩn"]
    B --> C["Lưu và chờ công cụ cập nhật"]
    C --> D["Khởi tạo phiên thử mới"]
    D --> E["Chạy ca nghiệm thu và giữ bằng chứng"]
    E --> F{"Đúng hành vi và phiên bản?"}
    F -->|"Không"| G["Ghi lỗi và chẩn đoán"]
    G --> B
    F -->|"Có"| H["Chạy lại sau khi đóng mở"]
    H --> I["Tạo gói mục tiêu đã chọn"]
    I --> J["Chạy gói độc lập và đối chiếu"]
    J --> K["Chốt kết quả cùng giới hạn"]
```

Đường quay lại B là chi phí tạo kết quả đúng. Có thể báo riêng lượt thành công cuối, nhưng đồng thời phải báo lượt hỏng và thời gian đã tiêu; không xóa chúng để bảng đẹp hơn.

### 3.1. Unity: nguồn, giá trị serialized và trạng thái Play

Bản C# dùng một nơi điều phối trạng thái ván; input gọi lệnh, HUD đọc kết quả. Điểm thưởng có **một nguồn chuẩn đã chọn**, chẳng hạn cấu hình serialized gắn trong scene. Chỉ đổi giá trị khởi tạo trong khai báo C# chưa chứng minh instance đã serialize đang dùng số mới.

Quy trình cơ sở do bài đề xuất:

1. Thoát Play, chọn đúng nguồn hoặc instance theo phiếu P.
2. Sửa và lưu. Với L, sửa nhánh bước vào ô; không cấp điểm lần nữa từ HUD.
3. Chờ editor xử lý thay đổi và sửa lỗi chặn. Ghi khoảng chờ riêng.
4. Vào Play với cấu hình reload đã lưu; chạy P1/L1–L5 và R1.
5. Dừng rồi tạo phiên mới lần hai để tìm trạng thái hoặc đăng ký còn dư.
6. Lưu nguồn chuẩn, mở lại và kiểm tra thay đổi vẫn hiện diện.

**Reload nhanh là một cấu hình khác.** Unity cho phép đổi cách nạp lại khi vào Play. Tắt domain reload đòi hỏi quản lý việc đặt lại static và đăng ký giữ qua phiên; nó không có nghĩa mọi lần sửa script đều bỏ bước tải lại mã. Không gộp kết quả cấu hình cơ sở và cấu hình nhanh vào cùng median. Đối chiếu [domain reload, Unity 6.0](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/code-reload-serialization/code-reloading-editor/domain-reloading).

Chỉnh đối tượng đang chạy là thử dò cho tới khi quyết định được đưa về nguồn thiết kế và kiểm tra từ phiên mới. Với ca S, có một lần khởi tạo sạch trước khi kết luận mã phiên/callback cũ đúng.

### 3.2. Unreal: tách đường Blueprint và C++

Blueprint và C++ thuộc cùng engine nhưng có đường cập nhật khác nhau. Hồ sơ chính có thể dùng Blueprint cho luật nhỏ; nếu muốn đánh giá C++/Blueprint kết hợp, lập nhánh bổ sung. Không lấy graph sửa nhanh nhất đại diện cho mọi sửa C++.

Quy trình cơ sở Blueprint:

1. Dừng phiên, mở đúng graph, mặc định lớp hoặc dữ liệu đã chỉ định.
2. Đổi P/L, bảo đảm chỉ một đường xác nhận cấp điểm.
3. Compile Blueprint, sửa lỗi rồi lưu asset/map liên quan.
4. Chạy PIE từ điểm bắt đầu thống nhất, không tùy tiện từ camera editor.
5. Ghi từng ca. Dừng và khởi tạo mới trước kiểm tra reset.
6. Mở lại map, xác nhận nguồn rồi mới tạo gói.

PIE phục vụ thử gameplay trong editor; SIE phục vụ mục đích quan sát mô phỏng khác. Một lần SIE không nghiệm thu input không tương đương ca Play của hai engine còn lại. Chọn cùng câu hỏi, không chỉ cùng biểu tượng nút. Tham khảo [Playing and Simulating, Unreal 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/playing-and-simulating-in-unreal-engine?application_version=5.5).

Live Coding hỗ trợ biên dịch/vá C++ khi engine đang chạy trong phạm vi hỗ trợ. Nó không bảo đảm mọi thay đổi kiểu, mặc định hoặc vòng đời đưa instance hiện tại về trạng thái của phiên mới. Tài liệu Epic nêu riêng giá trị đặt trong constructor .cpp không cập nhật instance đang tồn tại. Khi cần, tính cả đường khởi tạo lại và thử lại; patch thành công chưa bằng hành vi đúng. Xem [Live Coding, Unreal 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-live-coding-to-recompile-unreal-engine-applications-at-runtime?application_version=5.5).

### 3.3. Godot: chạy scene con khác chạy project

Bản GDScript có main scene tạo trạng thái, nối input và giao diện; cấu hình là nguồn tham số. Ghi P nằm trong script, resource hay override của node. Sửa nhanh không có ý nghĩa nếu scene thực dùng nguồn khác.

Quy trình cơ sở:

1. Dừng bản chạy; sửa đúng script/resource/scene nguồn.
2. Lưu, sửa lỗi parse, quan sát output/debugger.
3. Chạy project từ main scene cho ca đầu-cuối; gắn nhãn riêng khi chạy scene thành phần.
4. Nhập cùng chuỗi lệnh, đối chiếu HUD và trạng thái.
5. Chạy mới và restart nhiều lần để tìm signal hoặc tài nguyên dùng chung sai ý định.
6. Mở lại project từ nguồn và chạy main scene trước export.

Với phím mặc định Windows, F6 chạy scene hiện tại, F5 chạy project; phím có thể được cấu hình khác. Điều cần lưu là **điểm vào thực tế**. Scene con chạy được chưa chứng minh main scene tạo đúng cấu hình và kết nối. Xem [Nodes and Scenes, Godot 4.4](https://docs.godotengine.org/en/4.4/getting_started/step_by_step/nodes_and_scenes.html).

Cây Remote phản ánh bản đang chạy, không tự chứng minh nguồn đã lưu. Nếu chỉnh runtime để tìm giá trị, đưa quyết định về nguồn rồi chạy lại.

### 3.4. Bảng đọc khác biệt

| Điểm cần quan sát | Unity C# | Unreal Blueprint/C++ | Godot GDScript |
| --- | --- | --- | --- |
| Nguồn sửa | Mã, scene, prefab, dữ liệu serialized | Graph/asset, mặc định lớp, map, C++ | Script, scene, resource, override |
| Cập nhật công cụ | Compile/import/reload theo thay đổi | Compile graph hoặc build/patch C++ | Parse/load/import theo tệp |
| Điểm vào đầu-cuối | Scene/luồng khởi động đã chọn | Map, Game Mode và spawn đã chọn | Main scene đã chọn |
| Rủi ro phiên cũ | Static/instance khác phiên mới | Runtime edit, instance cũ và patch | Chạy nhầm scene, trạng thái chia sẻ |
| Cổng xác nhận | Phiên mới và gói Player | PIE phù hợp và gói đã package | Chạy project và gói export |

Bảng là khung kiểm tra, không khẳng định mọi dự án luôn qua mọi bước hay một bước luôn đắt hơn bước tương ứng.

## 4. Tạo gói là thí nghiệm độc lập

### 4.1. Cùng đích, cùng ý nghĩa cấu hình

Chọn một mục tiêu, chẳng hạn Windows x86-64 trên máy đã ghi. Không so một bản release không debugger với bản Development log dày và bản export debug rồi kết luận về hiệu năng/kích thước cuối.

Tách hai mục đích:

- **Bản thử nhận phản hồi:** cho phép log và chẩn đoán cần thiết.
- **Ứng viên phân phối:** nghiệm thu cấu hình đã chọn, tệp đi kèm và điều kiện hỗ trợ.

Các cấu hình của ba engine không nhất thiết byte-tương đương. Ghi khác biệt, chọn cấu hình phù hợp cùng mục đích. Bài chỉ yêu cầu gói desktop nội bộ, không yêu cầu tải lên cửa hàng, ký hay phát hành công khai.

### 4.2. Điểm cấu hình phải đối chiếu

**Unity:** Build Profiles của Unity 6 xác định đích/cấu hình. Kiểm tra profile hoạt động và scene đi kèm rồi Build hoặc Build and Run. Tên thư mục output không đủ nhận diện đầu vào. Tra [Build Profiles](https://docs.unity.com/en-us/engine/6000.0/manual/building-and-publishing/build-settings/build-profiles) và [cửa sổ Build Profiles](https://docs.unity.com/en-us/engine/6000.0/manual/building-and-publishing/build-settings/build-profiles-reference).

**Unreal:** ghi nền tảng, cấu hình, map mặc định và nội dung. Packaging bao gồm công việc build mã, xử lý nội dung cho đích và gom đầu ra, không chỉ compile graph. Kiểm tra map khởi động trong gói ngay cả khi map mở sẵn chạy PIE đúng. Menu phụ thuộc phiên bản; dùng đường packaging được tài liệu bản đó chỉ dẫn. Tra [Packaging Your Project, Unreal 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.5).

**Godot:** cần preset, export template và công cụ nền tảng tương ứng. Xuất riêng PCK/ZIP dữ liệu không tự tạo gói có executable. Ghi preset, main scene và bộ lọc nội dung. Ví dụ dưới chỉ dùng khi đúng executable, preset/template đã sẵn và thư mục output tồn tại:

```sh
godot --headless --path /path/to/project --export-release "Windows Desktop" /path/to/output/game.exe
```

Thay đường dẫn và kiểm tra mã thoát/log; không thêm cờ thoát để che bước chưa xong. Tra [Exporting projects](https://docs.godotengine.org/en/4.6/tutorials/export/exporting_projects.html) và [CLI Godot 4.4](https://docs.godotengine.org/en/4.4/tutorials/editor/command_line_tutorial.html), rồi đối chiếu bản cài.

### 4.3. Bằng chứng gói đúng

1. Dùng output mới hoặc chính sách loại tệp cũ rõ ràng; không vô tình giao bản build trước.
2. Lưu log, cấu hình và mã nguồn trong biên bản; không đưa khóa ký hay bí mật vào hồ sơ chia sẻ.
3. Ghi hash gói đầy đủ hoặc manifest hash từng tệp. Chỉ hash executable có thể bỏ sót dữ liệu.
4. Sao chép cả gói sang vị trí độc lập, không chạy bằng đường dẫn nguồn.
5. Đóng editor để nghiệm thu điều kiện không phụ thuộc editor.
6. Thử các ca luật và mã phiên bản; thoát tiến trình, mở lại, thử reset.
7. Nếu thử máy/OS khác, ghi thành trường hợp riêng, không trộn với máy phát triển.

Máy không cài editor vẫn có thể sẵn runtime, driver hoặc SDK. “Không cần editor” và “máy sạch theo cấu hình hỗ trợ” là hai cổng khác nhau.

## 5. Đo thời gian có thể dùng để quyết định

### 5.1. Định nghĩa mốc

Với lượt sửa:

- **t0:** bắt đầu phiếu thay đổi, project mở theo trạng thái đã định.
- **t1:** nguồn sửa đã lưu.
- **t2:** cập nhật công cụ đã xong, có thể bắt đầu phiên.
- **t3:** bản chạy sẵn sàng nhận lệnh theo tín hiệu đã chọn.
- **t4:** ca nghiệm thu đã hoàn tất và bằng chứng đã lưu.

```text
chỉnh nguồn       = t1 - t0
chờ cập nhật       = t2 - t1
khởi chạy          = t3 - t2
xác minh           = t4 - t3
tới phản hồi đúng  = t4 - t0
```

Các mốc không giảm và dùng cùng đồng hồ trong lượt. Với lỗi, giữ thời gian đã tiêu, ghi lượt sửa tiếp theo. Có thể báo lượt thành công cuối, nhưng không bỏ tổng nỗ lực trước nó.

Vòng gói có mốc riêng: bắt đầu build → gói sẵn → mở gói → nhận input → nghiệm thu. Không gộp Build and Run một bước với chỉ export xong ở nhánh khác.

### 5.2. Tách nhóm trước thống kê

| Nhóm | Chuẩn bị | Điều được kết luận |
| --- | --- | --- |
| Thiết lập lần đầu | Máy/project theo mô tả; tính tải/cài khi thuộc phạm vi | Chi phí đưa người/máy vào làm |
| Mở lại có cache | Đóng/mở editor, giữ cache đã ghi | Phiên mới trong điều kiện đó |
| Sửa P/L lặp | Project mở, toolchain sẵn, cache ổn định | Vòng thường ngày |
| Build có cache | Giữ cấu hình, chỉ đổi phiếu đã nêu | Tạo gói tăng dần |
| Tạo lại theo công thức sạch | Làm sạch có định nghĩa trên bản thử riêng | Tái lập và chi phí mất cache tương ứng |

“Cold” chưa đủ: phải nói mất cache nào, toolchain đã cài chưa, tài nguyên đã tải đủ chưa. Không xóa cache của project đang dùng chỉ để tạo số đo. Chuẩn bị bản thử riêng, giữ đường phục hồi.

Đổi thứ tự engine giữa các lượt để giảm lợi thế của nhánh luôn thử sau khi người làm đã nhớ tác vụ. Ghi năng lực người thực hiện: kết quả của người thành thạo Blueprint nhưng mới biết GDScript là kết quả về nhóm/cấu hình đó.

### 5.3. Có độ phân tán và lỗi

Báo số lượt, median, min–max, số lỗi, thời gian xử lý lại và giới hạn. Với mẫu ít, liệt kê từng lượt thường trung thực hơn phần trăm chính xác giả. Percentile phải có công thức và dữ liệu đủ tính lại.

Không thay lượt lỗi bằng 0 giây. Không loại shader compile dài rồi vẫn gọi kết quả là “đã tính mở mới”. Có thể lập hai nhóm, nhưng giải thích vì sao tách.

## 6. Sản phẩm mẫu: hồ sơ vòng sửa “Bốn bước gửi đèn”

### 6.1. Đầu ra hoàn chỉnh của bài thực hành

Gói hồ sơ gồm hợp đồng luật, oracle độc lập, record vòng sửa và phiếu nghiệm thu gói. Mã Node sau tự chứa, không dùng package ngoài.

**Giới hạn:** chương trình không gọi hoặc build ba engine. Nó kiểm tra luật và tính dữ liệu demo tự đặt cho loại sửa L, revision v2; nó không tự chứng minh các ô PASS nhập tay là đúng. Với dữ liệu thật, checks cần được hỗ trợ bằng log/phiếu thử của bản chạy tương ứng. Chưa có benchmark engine hoặc gói phân phối thực nghiệm trong bài này. Oracle chỉ mô hình hóa luật đồng bộ; nó không triển khai HUD, âm thanh hay callback cũ. Các phần đó của R1/L2 vẫn cần được thử trên adapter và bản gói của mỗi engine.

Lưu thành **iteration-lab.mjs**, chạy **node iteration-lab.mjs** trong dự án thực hành riêng.

```js
import assert from 'node:assert/strict';

function config(revision = 'v2') {
  if (!['v1', 'p1', 'v2'].includes(revision)) throw new Error('revision');
  return Object.freeze({
    revision,
    score: revision === 'v1' ? 10 : 20,
    autoPickup: revision === 'v2',
  });
}

function start(cfg, limit = 6) {
  if (!Number.isInteger(limit) || limit < 1) throw new Error('limit');
  return { revision: cfg.revision, cell: 0, left: limit,
    score: 0, collected: false, phase: 'playing' };
}

function step(state, command, cfg) {
  if (state.revision !== cfg.revision) throw new Error('mixed revision');
  if (state.phase !== 'playing') return state;
  const next = { ...state };
  if (command === 'PICKUP') {
    if (next.cell !== 2 || next.collected) return state;
    next.collected = true;
    next.score = cfg.score;
  } else if (command === 'LEFT' || command === 'RIGHT') {
    const cell = next.cell + (command === 'RIGHT' ? 1 : -1);
    if (cell < 0 || cell > 4) return state;
    next.cell = cell;
    next.left -= 1;
    if (cfg.autoPickup && cell === 2 && !next.collected) {
      next.collected = true;
      next.score = cfg.score;
    }
    if (cell === 4 && next.collected) next.phase = 'won';
    else if (next.left === 0) next.phase = 'lost';
  } else return state;
  return next;
}

function play(cfg, commands, limit = 6) {
  return commands.reduce((s, cmd) => step(s, cmd, cfg), start(cfg, limit));
}

const v1 = config('v1'), p1 = config('p1'), v2 = config('v2');
const manual = ['RIGHT', 'RIGHT', 'PICKUP', 'PICKUP'];
assert.deepEqual(play(v1, manual), {
  revision: 'v1', cell: 2, left: 4, score: 10,
  collected: true, phase: 'playing',
});
assert.equal(play(p1, manual).score, 20);
assert.equal(play(v2, ['RIGHT', 'RIGHT']).score, 20);
assert.equal(play(v2, ['RIGHT', 'RIGHT', 'PICKUP', 'PICKUP']).score, 20);
assert.equal(play(v2, ['RIGHT', 'RIGHT', 'RIGHT', 'RIGHT'], 4).phase, 'won');
assert.equal(play(v2, ['RIGHT', 'LEFT', 'RIGHT', 'LEFT'], 4).phase, 'lost');
const fresh = start(v2);
assert.equal(step(fresh, 'LEFT', v2), fresh);
const won = play(v2, ['RIGHT', 'RIGHT', 'RIGHT', 'RIGHT'], 4);
assert.equal(step(won, 'LEFT', v2), won);
assert.deepEqual(start(v2), fresh);
assert.throws(() => step(fresh, 'RIGHT', v1), /mixed revision/);
console.log('Oracle: PASS');

// Số liệu tự đặt để học cách đọc record, KHÔNG phải số đo engine.
const rows = [
  { lane: 'Unity-CSharp', id: 'U1', work: 'L', cache: 'warm',
    marks: [0, 36, 45, 49, 64], ok: true },
  { lane: 'Unreal-Blueprint', id: 'E1', work: 'L', cache: 'warm',
    marks: [0, 45, 49, 54, 69], ok: true },
  { lane: 'Godot-GDScript', id: 'G1', work: 'L', cache: 'warm',
    marks: [0, 32, 34, 37, 52], ok: true },
  { lane: 'Godot-GDScript', id: 'G2', work: 'L', cache: 'warm',
    marks: [0, 34, 36, 39, 54], ok: false },
  { lane: 'Unity-CSharp', id: 'U2', work: 'L', cache: 'warm',
    marks: [0, 33, 41, 45, 60], ok: true },
  { lane: 'Unreal-Blueprint', id: 'E2', work: 'L', cache: 'warm',
    marks: [0, 39, 43, 48, 63], ok: true },
  { lane: 'Godot-GDScript', id: 'G3', work: 'L', cache: 'warm',
    marks: [0, 35, 37, 40, 55], ok: true },
];
const required = ['L1', 'L2', 'L3', 'L4', 'L5', 'R1'];
for (const r of rows) {
  r.revision = 'v2';
  r.checks = Object.fromEntries(required.map(k => [k, true]));
  r.evidence = 'demo:' + r.id;
}
rows.find(r => r.id === 'G2').checks.R1 = false;

function median(values) {
  assert(values.length > 0);
  const a = [...values].sort((x, y) => x - y);
  const m = Math.floor(a.length / 2);
  return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
}

function analyze(input) {
  const seen = new Set(), groups = new Map();
  for (const r of input) {
    assert(typeof r.id === 'string' && r.id.length > 0);
    assert(!seen.has(r.id), 'duplicate trial');
    seen.add(r.id);
    assert(typeof r.lane === 'string' && r.lane.length > 0);
    assert.equal(r.work, 'L', 'this demo validates L only');
    assert(['warm', 'reopened', 'clean-defined'].includes(r.cache));
    assert.equal(r.revision, 'v2');
    assert.equal(typeof r.ok, 'boolean');
    assert(typeof r.evidence === 'string' && r.evidence.length > 0);
    assert(Array.isArray(r.marks) && r.marks.length === 5);
    assert(r.marks.every(Number.isFinite));
    assert(r.marks.every((v, i, a) => i === 0 || v >= a[i - 1]));
    for (const k of required) assert.equal(typeof r.checks?.[k], 'boolean');
    assert.equal(r.ok, required.every(k => r.checks[k]),
      'status disagrees with checks');
    const key = [r.lane, r.work, r.cache, r.revision].join('|');
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(r);
  }
  return [...groups].map(([key, trials]) => {
    const total = r => r.marks[4] - r.marks[0];
    const good = trials.filter(r => r.ok);
    return {
      key, attempts: trials.length, failures: trials.length - good.length,
      totalAttemptSeconds: trials.reduce((sum, r) => sum + total(r), 0),
      medianSuccessSeconds: good.length ? median(good.map(total)) : null,
      successfulRange: good.length ? [Math.min(...good.map(total)),
        Math.max(...good.map(total))] : null,
    };
  });
}

const summary = analyze(rows);
assert.equal(summary.find(r => r.key.startsWith('Unity-')).medianSuccessSeconds, 62);
assert.equal(summary.find(r => r.key.startsWith('Unreal-')).medianSuccessSeconds, 66);
const godot = summary.find(r => r.key.startsWith('Godot-'));
assert.equal(godot.medianSuccessSeconds, 53.5);
assert.equal(godot.failures, 1);
assert.equal(godot.totalAttemptSeconds, 161);
assert.throws(() => analyze([rows[0], rows[0]]), /duplicate trial/);
assert.throws(() => analyze([{ ...rows[0], marks: [0, 36, 35, 49, 64] }]));
console.table(summary);
console.log('Demo records: CONSISTENT; real engine runs: NOT MEASURED');
```

### 6.2. Đọc đúng dữ liệu mẫu

| Nhánh | Lượt đạt / tổng | Median lượt đạt | Tổng mọi lượt đã ghi |
| --- | ---: | ---: | ---: |
| Unity-CSharp | 2/2 | 62 giây | 124 giây |
| Unreal-Blueprint | 2/2 | 66 giây | 132 giây |
| Godot-GDScript | 2/3 | 53,5 giây | 161 giây |

Không có kết luận Godot thật nhanh hơn, Unity thật mất 62 giây hay Unreal chậm hơn. Số tự đặt minh họa:

- Median lượt đạt bỏ qua lỗi reset có thể khiến quy trình trông nhanh hơn chi phí tới kết quả đúng.
- Tổng 161 giây của Godot gồm ba lượt, còn hai nhánh kia có hai lượt; tổng này cũng không phải bảng xếp hạng công bằng.

Muốn quyết định, định trước cùng tác vụ, số lượt hoặc ngân sách, cổng kết thúc và cách tính lỗi. Đọc record để tìm chỗ cần chỉnh trước khi mở rộng đo.

### 6.3. Lý do thiết kế hồ sơ

1. **Luật số nguyên, adapter vị trí riêng:** giảm biến nhiễu vật lý/frame rate; không áp đặt đây là kiến trúc game thật.
2. **P và L tách phiếu:** tìm sai ở nguồn tham số hay nhánh hành vi; không đổi cả hai rồi khó chẩn đoán.
3. **R1 là cổng riêng:** phiên đang chạy có thể che trạng thái dư hoặc nguồn chưa lưu.
4. **Ghi nhánh triển khai:** Blueprint và C++ không bị gộp; chuyển GDScript sang C# cũng là cấu hình khác.
5. **Oracle không thay engine:** bảo vệ hợp đồng luật nhưng vẫn phải thử input, HUD, adapter và gói thật.

### 6.4. Ngoại lệ và biên bản gói

Nếu L1 đúng trong editor nhưng gói vẫn yêu cầu tương tác, kiểm tra mốc nguồn, cấu hình build, scene/map và dữ liệu. Không sửa gói trực tiếp để ép đạt. Tạo gói mới có mã nhận diện mới, giữ record thất bại.

Nếu build hỏng vì thiếu SDK, ghi **BLOCKED_TOOLCHAIN**, không điền build bằng 0. Các vòng editor đã làm được vẫn có giá trị, nhưng cổng phân phối chưa đạt.

| Trường | Phải có khi làm thật |
| --- | --- |
| Bộ công cụ | Engine/bản vá/SDK/cấu hình |
| Revision luật | v2 và mã nguồn đối chiếu |
| Điểm vào | Scene/map chính và luồng tới màn chơi |
| Gói | Manifest/hash toàn bộ đầu ra bàn giao |
| Thời gian | Build, mở gói, nghiệm thu theo cùng định nghĩa |
| Ca | D1 và kết quả từng ca gameplay |
| Trạng thái bài minh họa | Chưa chạy gói ba engine; không có PASS thực nghiệm |

## Lỗi thường gặp và cách sửa

| Sai | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ đo từ sửa xong tới bấm Play | Bỏ compile/import và xác minh | Ghi đủ t0..t4, báo pha và tổng |
| Scene con ở một nhánh, project ở nhánh khác | Bỏ khởi tạo/phụ thuộc của một bản | Cùng cổng đầu-cuối, nhãn riêng cho thành phần |
| Gộp sửa graph với sửa C++ | Không biết khác biệt do công cụ, ngôn ngữ hay tác vụ | Tách nhánh triển khai/workload |
| Tin runtime edit đã lưu nguồn | Mở lại/gói trả về hành vi cũ | Xác nhận nguồn, chạy mới và mã phiên bản |
| Tối ưu reload không thử reset | Điểm hoặc listener tăng trùng qua phiên | Hợp đồng reset/teardown, thử nhiều chu kỳ |
| Build thành công là gói đạt | Sai điểm vào, thiếu dữ liệu hoặc output cũ | Manifest và chạy gói độc lập |
| Loại mọi lượt lỗi | Che chi phí sửa lại và rủi ro | Giữ lỗi, báo nỗ lực tới kết quả đúng |
| Từ mẫu nhỏ kết luận mọi game | Bỏ chi phí nội dung, mạng và thiết bị | Kết luận có điều kiện, thử tiếp đúng bất định |

Không cần chờ phép đo hoàn hảo mới làm việc. Cần phân biệt “đã thấy trong editor”, “đã tái lập sau restart” và “đã chạy gói độc lập”.

## Bài thực hành

### Bài 1. Tính pha và nhóm phép đo

Hai lượt của cùng nhánh có mốc giây:

- A, P/warm: [0, 20, 27, 31, 43], mọi ca đạt.
- B, P/reopened: [0, 20, 40, 47, 59], mọi ca đạt.

Tính bốn pha và tổng từng lượt. Có nên tính median chung đại diện P/warm không? Cần giữ trường nào để hiểu chênh lệch?

### Bài 2. Thay đổi chưa tới nguồn

Unity được chỉnh điểm 20 trong Play. Unreal chỉnh một Actor trong PIE nhưng graph nguồn vẫn 10. Godot chỉnh cây Remote nhưng resource nguồn vẫn 10. Cả ba màn hình hiện 20.

Lập các cổng tối thiểu để kiểm tra P đã lưu và có trong gói. Không giả định một nút lưu runtime chung. Nêu cách ghi một lần thất bại.

### Bài 3. So kết quả có lỗi và khác điểm vào

| Nhánh | Ca | Thời gian quan sát | Kết quả |
| --- | --- | ---: | --- |
| Unity-CSharp | Main scene từ nguồn đã lưu | 60 giây | L1–L5/R1 đạt |
| Unreal-Blueprint | PIE, spawn đầu màn | 48 giây | L1–L5 đạt, R1 lỗi |
| Godot-GDScript | Scene thành phần | 35 giây | Chỉ kiểm L1/L2 |

Viết ba kết luận được phép, ba điều chưa kết luận và lượt thử tiếp theo mỗi nhánh. Không đổi nhãn ca thiếu thành PASS.

### Bài 4. Nghiệm thu đúng gói và tính cả lượt thất bại

Nhóm chốt cùng Windows x86-64, cùng máy, cùng engine/bản vá, cùng preset release và nhóm build có cache cho ba lần thử liên tiếp. Nguồn mong đợi là revision luật **v2**: tự nhặt tại ô 2, cộng đúng 20 điểm. Mỗi lần tạo output riêng, được nhận diện bởi manifest M1, M2 hoặc M3; đây là **mã hồ sơ**, không phải giá trị hash. Hồ sơ thật còn lưu hash từng tệp và đường dẫn đã khởi chạy để biết gói nào được thử.

Các mốc trong từng hàng dùng giây theo cùng đồng hồ, tính lại từ 0 khi bắt đầu lần đó: **b0** bắt đầu tạo gói; **b1** gói sẵn; **b2** mở tiến trình; **b3** sẵn sàng nhận input; **b4** kết thúc nghiệm thu. Không có thời gian làm song song hoặc sửa nguồn giữa các khoảng dưới đây; chỉ tính tổng thời gian những lần tạo và thử gói đã ghi, chưa tính chẩn đoán hay sửa lỗi.

| Lần / manifest | Mốc b0..b4 | Quan sát trên chính gói được mở |
| --- | --- | --- |
| K1 / M1 | [0, 40, 44, 46, 56] | Nhãn revision v1; phải, phải chưa tự nhặt; tương tác được 10 điểm |
| K2 / M2 | [0, 42, 46, 48, 65] | Nhãn v2; L1–L5 đạt; sau bắt đầu lại điểm vẫn 20 nên R1 lỗi |
| K3 / M3 | [0, 41, 45, 47, 67] | Nhãn v2; L1–L5/R1 đạt; D1 đạt khi editor đã đóng |

Nộp: (a) bảng bốn pha và tổng từng lần, trạng thái chấp nhận; (b) median thời gian của các lần đạt và tổng mọi lần đã ghi; (c) quyết định gói được bàn giao cùng hai việc cần điều tra ở K1/K2. Một người nói “giao được bản đúng chỉ mất 67 giây”; hãy sửa câu ấy để không bỏ chi phí thất bại. Không đưa record gói này trực tiếp vào hàm `analyze` của sản phẩm mẫu: hàm đó nhận schema vòng sửa L với mốc t0..t4, không phải schema b0..b4 này.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** A có các pha 20, 7, 4, 12; tổng 43 giây. B có 20, 20, 7, 12; tổng 59 giây. Khác nhóm mở/cache nên median chung không đại diện P/warm. Giữ nhánh, phiên bản, loại sửa, trạng thái mở/cache, reload, nguồn, mốc và cổng. Pha cập nhật/khởi chạy khác nhau nhưng chưa chứng minh cache là nguyên nhân duy nhất.

**Bài 2.** Dừng; tìm nguồn quyết định điểm của từng project; đưa lựa chọn 20 về nguồn authoring phù hợp; lưu. Chạy mới từ điểm vào đã chọn, thử P1 và nhặt lặp; đóng/mở nguồn để xác nhận. Tạo gói từ mốc đó, ghi cấu hình/manifest/hash, chạy ngoài editor và thử D1. Phiên chỉ đổi runtime được ghi là dò tham số. Gói vẫn 10 là lỗi thật: giữ nguồn/gói/log, tìm sai đầu vào, tạo gói mới; không sửa record cũ.

**Bài 3.** Được nói Unity đạt bộ ca ở đường chạy ghi nhận, Unreal còn lỗi reset, Godot có bằng chứng L1/L2 của thành phần. Chưa được nói Unreal hoàn tất nhanh hơn Unity, Godot nhanh nhất đầu-cuối, hoặc cả ba có gói đạt. Unity lặp cùng nhóm và kiểm gói; Unreal sửa R1, chạy đầy đủ từ phiên mới và tính cả chi phí lượt lỗi; Godot chạy main scene với L1–L5/R1. Sau đó đo vòng gói cùng đích/cấu hình có ý nghĩa tương đương.

**Bài 4.** Bốn pha lần lượt là tạo gói, từ gói sẵn tới mở tiến trình, từ mở tới nhận input, và nghiệm thu:

| Lần | Tạo gói | Tới mở tiến trình | Tới nhận input | Nghiệm thu | Tổng | Quyết định |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| K1 | 40 | 4 | 2 | 10 | 56 | FAIL: sai revision và luật; không bàn giao |
| K2 | 42 | 4 | 2 | 17 | 65 | FAIL: R1 chưa đạt; không bàn giao |
| K3 | 41 | 4 | 2 | 20 | 67 | PASS theo các cổng đã ghi; chọn M3 |

Median các lần đạt là **67 giây**, với mẫu chỉ **một** lần đạt; tổng ba lần tạo/thử đã ghi là **188 giây**. Câu đúng là: “Lần tạo và nghiệm thu đạt cuối cùng mất 67 giây; ba lần đã ghi tốn 188 giây, chưa gồm thời gian chẩn đoán và sửa nguồn.” Không dùng tổng đó làm ước lượng năng suất dài hạn hoặc so với engine khác chưa có cùng phép thử.

K1 cần đối chiếu mốc nguồn, preset/profile và đường output/manifest thực được mở; dấu hiệu gợi ý gói cũ nhưng chưa đủ kết luận nguyên nhân duy nhất. K2 cần tìm nơi reset trạng thái, nguồn điểm khởi tạo và đăng ký/callback qua phiên; giữ bằng chứng lỗi, không ép điểm HUD về 0 để che luật sai. Chỉ bàn giao toàn bộ gói M3 có manifest/hash khớp chính bản đã được thử; không trộn executable M3 với dữ liệu M1. Nếu các cổng hỗ trợ khác chưa kiểm thì ghi giới hạn đó, không mở rộng PASS tới mọi máy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai thời gian từ bấm Play tới nhìn thấy màn chơi chưa đủ so sánh vòng sửa giữa hai engine?
2. Một lần đổi điểm trong Inspector, PIE hoặc Remote đang chạy cho thấy điều gì, và còn thiếu bằng chứng gì để gọi thay đổi đã lưu?
3. Tắt domain reload hoặc vá C++ thành công có thay thế ca khởi tạo lại/reset không? Vì sao?
4. Một scene thành phần chạy đúng trong Godot nhưng main scene của gói chưa được thử: được kết luận tới đâu?
5. Tại sao hàm phân tích record phải nhóm theo nhánh triển khai, loại sửa, cache và revision, đồng thời giữ lượt lỗi?
6. Nếu build trả mã thành công nhưng không có SDK phù hợp ở lượt sau, nên ghi 0 giây, FAIL gameplay hay một trạng thái khác? Giải thích các cổng còn thiếu.

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Đó mới là một pha với điểm đầu/cuối có thể khác nhau. Cần cùng tác vụ và trạng thái đầu, tính chỉnh nguồn, compile/import, khởi chạy, nghiệm thu hành vi và mọi lượt sửa lại; màn hình hiện lên chưa chắc có bản sửa đúng.
2. Nó cho thấy một trạng thái runtime đang phù hợp cho việc dò thử. Cần xác định nguồn chuẩn, lưu quyết định, mở phiên mới từ nguồn đó rồi xác minh lại; muốn kết luận phân phối còn phải tạo và thử đúng gói độc lập.
3. Không. Cấu hình reload hoặc patch có thể giữ static, đăng ký hay instance từ phiên trước; hành vi trong phiên đang sống không chứng minh khởi tạo sạch và teardown đúng. Giữ R1 và thử phiên mới, kể cả khi đường cập nhật nóng nhanh hơn.
4. Chỉ kết luận các ca đã thử ở scene thành phần đạt với cấu hình đã ghi. Main scene có thể thiếu cấu hình hoặc nối tín hiệu; gói có thể sai điểm vào hoặc dữ liệu. Cần chạy project từ main scene rồi nghiệm thu chính gói ngoài editor mới mở rộng kết luận.
5. Các trường đó xác định công việc và điều kiện đang đo; gộp chúng có thể biến thời gian thiết lập khác nhau thành lợi thế giả. Lượt lỗi là một phần chi phí tạo kết quả đúng. Báo median lượt đạt cùng mẫu số, lỗi và tổng nỗ lực, không dùng một chỉ số thay tất cả.
6. Nếu thiếu SDK ngăn tạo gói, ghi BLOCKED_TOOLCHAIN theo hợp đồng biên bản và giữ log/thời gian đã tiêu; không gán thời gian 0 hay coi luật chơi đã thất bại khi chưa chạy được. Lượt build trước thành công không chứng minh lượt sau hoặc gói hiện tại đạt; cần khôi phục toolchain đã chốt, tạo gói nhận diện mới và kiểm tra D1 cùng ca gameplay.

</details>

## Checklist nghiệm thu phép so sánh vòng lặp

- [ ] Ghi cùng hợp đồng nguyên mẫu và mốc nguồn trước/sau cho từng nhánh.
- [ ] Tách P, L, A và S; không lấy số đo sửa tham số đại diện cho mọi đổi cấu trúc.
- [ ] Ghi engine/bản vá, ngôn ngữ, SDK, renderer, nền tảng đích và cấu hình reload.
- [ ] Đặt điểm vào tương đương; phân biệt scene thành phần, main scene, PIE/SIE và gói độc lập.
- [ ] Lưu đủ các mốc không giảm theo cùng đồng hồ, cùng định nghĩa bắt đầu/kết thúc.
- [ ] Tách lượt mở mới, mở lại và nhóm cache đã mô tả; không xóa cache dự án đang dùng để ép phép đo.
- [ ] Thử cấp điểm đúng một lần, thắng sát hết bước, lệnh không hợp lệ và bắt đầu lại.
- [ ] Kiểm tra thay đổi đã về nguồn chuẩn sau khi dừng runtime và mở lại.
- [ ] Đối chiếu manifest/hash toàn bộ gói với đúng đường đã khởi chạy ngoài editor.
- [ ] Giữ lượt lỗi/bị chặn, báo số lượt và giới hạn; không đổi lỗi thành 0 giây hoặc PASS thiếu ca.
- [ ] Tách kết quả oracle/dữ liệu giả định khỏi bằng chứng engine và thiết bị thật; chỉ kết luận trong phạm vi đã thử.

## Ghi nhớ trước khi chốt quy trình nhóm

Đường sửa nhanh có giá trị khi tạo phản hồi đúng nhiều lần trong ngày. Nó không thay nguồn tái lập hay gói độc lập. Chọn quy trình cơ sở đơn giản, đo các loại thay đổi hay gặp, chỉ bật tối ưu sau khi bảo vệ reset/vòng đời.

Kết luận hữu ích có dạng: “Với nhóm, máy, phiên bản, cấu hình và workload này, đường A giảm phần chờ của P/L; đường gói còn điểm B. Ta dùng A hằng ngày và giữ cổng C trước khi giao thử.” Nó dùng được hơn “engine này compile nhanh nên làm game nhanh”.

## Tài liệu tham khảo

- [Unity 6.0 — Enter Play mode with domain reload disabled](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/code-reload-serialization/code-reloading-editor/domain-reloading): tra trạng thái static, đăng ký và nghĩa của reload khi tối ưu Play.
- [Unity 6.0 — Introduction to build profiles](https://docs.unity.com/en-us/engine/6000.0/manual/building-and-publishing/build-settings/build-profiles): tra cấu hình đích và profile.
- [Unity 6.0 — Build Profiles window reference](https://docs.unity.com/en-us/engine/6000.0/manual/building-and-publishing/build-settings/build-profiles-reference): tra Build, Build and Run và tùy chọn.
- [Unreal Engine 5.5 — Playing and Simulating](https://dev.epicgames.com/documentation/en-us/unreal-engine/playing-and-simulating-in-unreal-engine?application_version=5.5): đối chiếu PIE/SIE, điểm vào và runtime edit.
- [Unreal Engine 5.5 — Live Coding](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-live-coding-to-recompile-unreal-engine-applications-at-runtime?application_version=5.5): tra đường vá C++ và giá trị trên instance đang tồn tại.
- [Unreal Engine 5.5 — Packaging Your Project](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.5): tra build/cook/package, map khởi động và log.
- [Godot 4.4 — Nodes and Scenes](https://docs.godotengine.org/en/4.4/getting_started/step_by_step/nodes_and_scenes.html): tra chạy scene hiện tại và project/main scene.
- [Godot 4.4 — Command line tutorial](https://docs.godotengine.org/en/4.4/tutorials/editor/command_line_tutorial.html): tra tham số path, headless và export bằng executable đã chọn.
- [Godot 4.6 — Exporting projects](https://docs.godotengine.org/en/4.6/tutorials/export/exporting_projects.html): tra preset, template, tập tài nguyên và khác biệt gói dữ liệu với gói chơi được.

