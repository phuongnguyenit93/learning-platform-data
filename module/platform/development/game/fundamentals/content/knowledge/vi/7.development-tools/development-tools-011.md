# So sánh C# trong Unity, C++ với Blueprint trong Unreal Engine và GDScript hoặc C# trong Godot theo năng lực nhóm

> **Trọng tâm bài học:** so sánh cấu hình ngôn ngữ và engine qua hành vi nguyên mẫu mà chính nhóm có thể sửa, gỡ lỗi, dựng lại và bàn giao. **Nguyên tắc cốt lõi:** điều kiện bắt buộc và bằng chứng cho người dự phòng phải đạt trước khi dùng điểm phù hợp; quen cú pháp hoặc đạt điểm cao không bù được một đường build chưa kiểm chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Tách năng lực ngôn ngữ khỏi năng lực dùng API, vòng đời đối tượng và chuỗi công cụ của engine.
- So sánh bốn cấu hình Unity–C#, Unreal Engine–C++/Blueprint, Godot–GDScript và Godot–C# bằng cùng đầu ra nguyên mẫu.
- Xác định người phụ trách, người dự phòng và bằng chứng cho các công việc quan trọng thay vì lấy số năm kinh nghiệm làm điểm tổng.
- Thiết kế một phép thử ngắn có sửa yêu cầu, gỡ lỗi và tạo bản phân phối, không chỉ chạy một tutorial.
- Lập hồ sơ quyết định có điều kiện loại, chi phí học, độ bất định và điểm phải xem xét lại.

Một ngôn ngữ quen thuộc có thể giúp nhóm bắt đầu nhanh, nhưng một dự án game chỉ tiến được khi nhóm sửa được hành vi, tìm được lỗi, tạo được bản phân phối và bàn giao được phần việc đó. Vì vậy, câu hỏi của bài này không phải là “ngôn ngữ nào mạnh nhất?”, mà là **“cấu hình ngôn ngữ–engine nào giúp nhóm này tạo và duy trì nguyên mẫu cần kiểm chứng?”**.

Các hồ sơ, tên người, thời lượng và điểm số dưới đây là dữ liệu giả định do bài học xây dựng. Chúng không phải khảo sát tuyển dụng, benchmark engine hoặc kết luận về năng suất của cộng đồng. Bài tập trung vào năng lực thực thi của nhóm, không thay cho việc kiểm tra giấy phép, yêu cầu nền tảng hay cấu hình build của một dự án thật.

## 1. Đơn vị so sánh là một cấu hình làm việc

### 1.1. Không đặt tên ngôn ngữ thay cho toàn bộ phương án

“Chọn C#” chưa cho biết nhóm dùng Unity hay Godot, có cần SDK .NET riêng không, cách nối mã với cảnh ra sao hoặc nền tảng xuất nào đã được kiểm chứng. “Chọn Unreal” cũng chưa cho biết phần nào viết bằng C++, phần nào bằng Blueprint và ai chịu trách nhiệm ranh giới giữa hai phần.

Một cấu hình nên được ghi như sau:

```yaml
engine: tên và phiên bản cụ thể đã dùng trong phép thử
editor_edition: bản thường hoặc bản hỗ trợ ngôn ngữ cần thiết
language_split: trách nhiệm nào dùng ngôn ngữ hoặc graph nào
build_target: hệ điều hành, kiến trúc và dạng bản phân phối
external_tools: IDE, compiler, SDK và package đã khóa
team_ownership: người phụ trách và người kiểm tra thay
trial_build: mã nhận diện bản dựng đã mở trên máy đích
known_limits: giới hạn chưa giải quyết hoặc chưa kiểm chứng
```

Đây là mẫu cấu trúc hồ sơ, không phải cú pháp cấu hình của một engine. Khi dùng thật, thay từng giá trị bằng dữ kiện có bằng chứng; không đưa nguyên các dòng mô tả vào pipeline.

### 1.2. Bốn cấu hình có những ranh giới khác nhau

| Cấu hình | Năng lực có thể tận dụng | Năng lực phải kiểm tra thêm | Sai lầm khi suy diễn |
| --- | --- | --- | --- |
| Unity với C# | Cú pháp, kiểu dữ liệu, công cụ kiểm thử và thói quen đọc mã C# | API Unity, thành phần, dữ liệu Inspector, vòng đời, asset và build của đúng dự án | Biết viết ứng dụng .NET nghĩa là đã biết mọi cách đối tượng Unity được tạo, nạp lại và hủy |
| Unreal với C++ và Blueprint | C++ cho phần hệ thống; graph cho hành vi và tham số được mở ra | C++ theo mô hình Unreal, API phản chiếu, quyền sở hữu, thiết kế API cho Blueprint, debug xuyên ranh giới | Một người biết C++ chuẩn có thể ngay lập tức bảo trì một project Unreal lớn |
| Godot với GDScript | Ngôn ngữ tích hợp sát công việc scene/node, chỉnh hành vi trong hệ sinh thái Godot | Kiểu dữ liệu, signal, vòng đời node/resource, export và cách tổ chức mã nhóm | Trông giống Python thì mã Python hoặc thư viện Python chạy nguyên trạng |
| Godot với C# | Kinh nghiệm C# và một phần thư viện/quy tắc thiết kế sẵn có | API Godot C#, bản editor .NET, SDK, xuất bản và vòng đời đối tượng Godot | Cùng C# thì có thể đổi từ Unity bằng cách sửa tên namespace |

Unity hỗ trợ lập trình gameplay bằng C#; khả năng dùng API và thư viện .NET đi cùng môi trường mà phiên bản Unity cung cấp. Mã C# thông thường và mã kế thừa kiểu của Unity có vai trò khác nhau trong dự án. Xem [Unity: Introduction to programming](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/get-started/intro-to).

Với Unreal, Epic mô tả Blueprint và C++ là hai lựa chọn có thể phối hợp. Một cách tổ chức là xây lớp nền hoặc API bằng C++, rồi dùng Blueprint cho phần hành vi được cho phép thay đổi. Đó là một phương án kiến trúc cần thiết kế và bảo trì, không phải cam kết rằng tỷ lệ pha trộn cố định sẽ phù hợp mọi nhóm. Xem [Epic: Blueprint vs. C++](https://dev.epicgames.com/documentation/en-us/unreal-engine/coding-in-unreal-engine-blueprint-vs-cplusplus).

Godot hỗ trợ GDScript và C#; GDScript là ngôn ngữ riêng, không phải Python. C# cần bản editor .NET và công cụ build phù hợp. Kiểm tra phần giới hạn xuất bản trong tài liệu trước khi chốt phương án: tại thời điểm đối chiếu, tài liệu Godot 4 vẫn nêu dự án C# chưa xuất được Web. Đây là điều kiện cần xác minh lại trên đúng phiên bản, không phải kết luận cho mọi tương lai. Xem [Godot: Scripting languages](https://docs.godotengine.org/en/stable/getting_started/step_by_step/scripting_languages.html) và [Godot: C# basics](https://docs.godotengine.org/en/stable/tutorials/scripting/c_sharp/c_sharp_basics.html).

### 1.3. Hiệu năng không thể thay thế bằng bảng xếp hạng ngôn ngữ

Trong nguyên mẫu nhặt một vật phẩm, thời gian công việc có thể chủ yếu nằm ở dựng cảnh, hiểu hệ tọa độ hoặc tìm lỗi input. Với hệ thống xử lý dữ liệu lớn mỗi nhịp, chi phí thực thi phần mã tự viết lại có thể quan trọng. Hai tình huống ấy không dùng cùng một phép đo.

Khi nói “phương án A nhanh hơn”, luôn hỏi:

- Nhanh hơn ở thời gian sửa–chạy thử, hay thời gian mỗi frame?
- Đã dùng cùng số đối tượng, tài nguyên và thiết bị chưa?
- Nút thắt nằm trong phần mã của nhóm, API engine hay GPU?
- Phương án tối ưu còn có người sửa và kiểm tra thay không?

Không đổi toàn bộ ngôn ngữ chỉ vì một hàm chậm nếu chưa có phép đo xác định hàm đó là nguyên nhân. Cũng không bỏ qua một giới hạn thực thi đã đo chỉ vì nhóm thích ngôn ngữ hiện tại.

## 2. Đánh giá năng lực bằng việc có thể làm lại

### 2.1. Sử dụng thang bằng chứng, không dùng danh hiệu

Có thể dùng thang nhỏ sau cho **từng công việc trong từng cấu hình**:

| Mức | Bằng chứng tối thiểu trong phép thử | Chưa được suy ra |
| --- | --- | --- |
| 0 | Chưa có bằng chứng hoặc chưa thực hiện | Không đồng nghĩa người đó không thể học |
| 1 | Làm được khi có hướng dẫn sát hoặc làm lại nguyên tutorial | Chưa đủ làm người dự phòng độc lập |
| 2 | Tự sửa được một yêu cầu tương tự, giải thích được cách kiểm tra | Chưa chắc thiết kế được hệ thống lớn |
| 3 | Tự xử lý ca mới, tìm lỗi và bàn giao để người khác lặp lại được | Không miễn kiểm tra nền tảng mới hoặc bản nâng cấp |

Mức 0 là cách ghi an toàn khi chưa biết. Không gán mức 2 vì người đó nói từng học một khóa, rồi coi điều kiện người dự phòng đã đạt.

Cùng một thành viên có thể đạt mức 3 ở C# thuần, mức 2 khi sửa logic Unity và mức 1 khi tạo bản Godot .NET. Không có mâu thuẫn: ba phép đánh giá đo ba đường công việc khác nhau.

### 2.2. Năm đường công việc nên quan sát

1. **Luật chơi:** thay đổi dữ liệu và điều kiện, bảo vệ trạng thái, viết ca kiểm tra.
2. **Tích hợp editor:** nối mã với scene hoặc mẫu đối tượng, tham số và tài nguyên.
3. **Gỡ lỗi:** tái hiện lỗi, dừng đúng điểm, đọc trạng thái và xác minh bản sửa.
4. **Tạo bản phân phối:** dựng lại từ nguồn đã chốt và chạy ngoài editor trên máy đích.
5. **Chỉnh nội dung:** designer thay một giá trị trong phạm vi được phép rồi tự kiểm tra.

Một người có thể giữ nhiều đường công việc. Tuy nhiên, nếu cả tạo bản phân phối và gỡ lỗi đều chỉ có một người làm được, nhóm có rủi ro phụ thuộc lớn dù tổng số người rất đông.

Năng lực “chỉnh nội dung” không bắt buộc đồng nghĩa “viết logic”. Designer có thể sửa tham số đã xuất ra Inspector hoặc tài nguyên dữ liệu. Điều quan trọng là phạm vi quyền sửa và cách kiểm tra phải rõ; không ép mọi người học tất cả ngôn ngữ chỉ để đổi tốc độ di chuyển.

### 2.3. Tách thời gian có người hướng dẫn khỏi thời gian độc lập

Ví dụ một buổi thử gồm:

- 25 phút người có kinh nghiệm trình bày cấu trúc.
- 35 phút người thứ hai sửa yêu cầu mới.
- 15 phút người thứ hai giải thích và chạy hồi quy.

Không ghi “người thứ hai hoàn thành độc lập trong 75 phút”. Cần ghi phần hỗ trợ, đầu ra mới và ca kiểm tra. Nếu người hướng dẫn đã sửa cấu hình build giúp, năng lực build của người học vẫn chưa có bằng chứng độc lập.

Đo theo người–giờ khi tính công sức. Hai người cùng xử lý một lỗi trong 40 phút dùng khoảng 80 người–phút, nhưng thời gian lịch là 40 phút. Không cộng người–giờ rồi coi đó là độ dài đường găng của dự án.

### 2.4. Kiểm tra người dự phòng bằng một bàn giao thật

Người phụ trách tắt màn hình hướng dẫn. Người nhận lấy đúng mã nguồn và hồ sơ môi trường, sau đó:

- Tạo lại bản dựng hoặc ghi rõ lỗi đầu tiên.
- Sửa một điều kiện nhỏ chưa thấy trước.
- Giải thích nơi dữ liệu nguồn được xác nhận.
- Chạy lại các ca cũ.
- Bàn giao bằng ghi chú mà người thứ ba đọc được.

Nếu chỉ người viết ban đầu biết trình tự bấm hoặc giá trị bí mật, bài thử bàn giao chưa đạt. “Có hai người trong phòng” không phải là hai người có thể thay nhau chịu trách nhiệm.

## 3. Đọc đúng ưu điểm và chi phí của từng đường làm việc

### 3.1. Unity–C#: chuyển được tư duy, không chuyển nguyên runtime

Một nhóm quen C# có thể tận dụng kỹ năng đọc lỗi kiểu dữ liệu, thiết kế hàm, viết kiểm thử và điều hướng mã. Nhưng cần kiểm tra riêng việc gắn thành phần vào scene, tham chiếu được tuần tự hóa, đăng ký/hủy đăng ký sự kiện và khác biệt giữa chạy trong editor với bản phân phối.

Đặt một bài kiểm tra ngắn: designer đổi giá trị thưởng, lập trình viên sửa luật từ “mỗi callback cộng điểm” thành “mỗi vật phẩm chỉ cấp điểm một lần”, rồi người dự phòng tạo lại bản chạy. Nhóm phải giải thích được nơi giữ trạng thái đã nhận; không coi việc vật phẩm biến mất là bằng chứng duy nhất rằng logic không chạy hai lần.

Khi đưa thư viện C# sẵn có vào, phân loại:

- **Có khả năng dùng lại:** thuật toán và dữ liệu không phụ thuộc engine, sau khi kiểm tra profile .NET tương thích.
- **Phải có adapter:** đọc input, thời gian, tài nguyên, âm thanh và hiển thị.
- **Phải đánh giá lại:** thư viện dựa vào khả năng hệ điều hành, cách nạp mã hoặc môi trường chỉ có trong công cụ phát triển.

Cùng ngôn ngữ chỉ làm giảm một phần chi phí chuyển đổi; không chứng minh toàn bộ ứng dụng cũ chạy được trong bản game đích.

### 3.2. Unreal–C++/Blueprint: năng lực nằm cả ở ranh giới

Một cách chia trách nhiệm phù hợp để thử:

| Phần | Chủ sở hữu dự kiến | Hợp đồng bàn giao |
| --- | --- | --- |
| Xác nhận nhặt, chống cấp điểm trùng, trạng thái ván | Người phụ trách C++ | Một đầu vào rõ, kết quả và lý do từ chối rõ |
| Tham số của loại vật phẩm | Designer trong phạm vi được mở | Chỉ thay cấu hình hợp lệ, không tự sửa quy tắc cấp thưởng |
| Phản hồi hình ảnh và âm thanh | Blueprint sau kết quả được xác nhận | Phát phản hồi, không cộng điểm lần thứ hai |
| Kiểm thử và bản phân phối | Người phụ trách cùng người dự phòng | Có trace của ca lặp, chơi lại và thay cấu hình |

Đây là lựa chọn cho bài thử, không phải quy định mọi dự án Unreal phải dùng C++ cho luật. Cấu hình Blueprint thuần vẫn có thể đáp ứng một nguyên mẫu. Nếu chọn hỗn hợp, phải tính cả công thiết kế và sửa API giữa hai bên.

Ví dụ API chỉ trả `true/false` có thể chưa đủ cho designer phân biệt “đã nhặt”, “đã hết ván” và “ID không tồn tại”. Có thể bàn giao một mã kết quả cùng dữ liệu cần hiển thị, rồi kiểm tra tên/kiểu/thứ tự sự kiện qua hai lớp.

Blueprint không loại bỏ nhu cầu về trạng thái, tính đúng đắn, dữ liệu và vòng đời. C++ cũng không tự giải quyết chất lượng graph hoặc cách cấp quyền chỉnh tham số. Epic khuyến nghị xem xét profiling khi các phép toán nặng lặp mỗi tick là vấn đề; không lấy số lượng node graph làm benchmark. Xem [Epic: Blueprint Best Practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine).

### 3.3. Godot–GDScript: dễ tiếp cận không đồng nghĩa không cần cấu trúc

Nhóm mới cần học đúng API node, signal, scene và resource. Một bài thử tốt yêu cầu sửa hành vi ở một node, theo dõi kết nối và giải thích một tham chiếu còn tồn tại trong mã nhưng đối tượng engine đã được giải phóng.

GDScript có thể khai báo kiểu cho biến, tham số và giá trị trả về. Type hints giúp người đọc và công cụ phát hiện thêm lỗi, nhưng không tự chứng minh giá trị đã đúng luật nghiệp vụ. Chẳng hạn một `int` vẫn có thể là số điểm âm nếu đầu vào không được kiểm tra. Xem [Godot 4.5: Static typing in GDScript](https://docs.godotengine.org/en/4.5/tutorials/scripting/gdscript/static_typing.html).

Trong bài thử nhóm, có thể yêu cầu kiểu rõ ở ranh giới công khai và dữ liệu cấu hình. Đây là chính sách của bài tập để giảm nhầm khi bàn giao, không phải quy tắc ngôn ngữ bắt buộc mọi dòng đều phải viết kiểu.

### 3.4. Godot–C#: tận dụng kinh nghiệm nhưng phải nghiệm thu toolchain

Nhóm quen C# cần làm một đường đầy đủ: lấy nguồn, build, chạy bằng đúng Godot .NET, sửa một lỗi rồi tạo bản phân phối. Không chỉ xác nhận IDE tô màu và tự hoàn thành được tên phương thức.

Nếu đã có thư viện luật thuần C#, hãy thử đưa **một chức năng nhỏ có test** vào trước. Đừng mang nguyên lớp phụ thuộc Unity rồi coi lỗi thiếu API là bằng chứng C# trong Godot không dùng được.

Trường hợp dự án pha GDScript/C# cần thêm hợp đồng kiểu dữ liệu và tên gọi ở ranh giới. Tài liệu Godot mô tả cách các node viết bằng hai ngôn ngữ tương tác; điều đó không làm chi phí giao tiếp và kiểm thử biến mất. Xem [Godot 4.5: Cross-language scripting](https://docs.godotengine.org/en/4.5/tutorials/scripting/cross_language_scripting.html).

Với một nhóm ba người và nguyên mẫu nhỏ, dùng hai ngôn ngữ chỉ để ai cũng dùng ngôn ngữ thích nhất có thể tăng công điều phối. Chỉ pha khi có lợi ích rõ và có người duy trì cả hai phía. Tách ngôn ngữ theo quyền sở hữu hoặc ranh giới ổn định, tránh việc mỗi bước của cùng một phép chuyển trạng thái phải nhảy qua nhiều lớp không cần thiết.

## 4. Một phép thử chung để so sánh năng lực nhóm

### 4.1. Giữ nguyên đầu ra, cho phép khác cách hiện thực

Bài thử giả định tên **“Ba gói về trạm”**:

- Một nhân vật di chuyển trong phòng nhỏ.
- Ba gói có ID ổn định: P1, P2, P3.
- Nhận gói chưa nhận cộng đúng 10 điểm một lần.
- Một callback lặp cho cùng ID không cộng thêm điểm.
- Đủ ba gói chuyển ván sang `completed`.
- Sau khi hoàn tất, lệnh nhặt không đổi kết quả.
- Bắt đầu lại tạo trạng thái mới: không gói đã nhận, 0 điểm.
- Designer được đổi mức thưởng thành 15 cho ván mới; ván đang chơi giữ cấu hình đã chốt.
- Người nhận bản phân phối có thể chơi và chơi lại mà không cần editor.

Không ép bốn engine dùng cùng mô hình vật lý hoặc cùng số tệp. So sánh đầu ra hành vi và dấu vết sửa đổi, không so đoạn mã theo từng dòng.

Mỗi cấu hình dùng cùng tài nguyên hình học đơn giản, độ phân giải mục tiêu và thiết bị thử. Không chấm chất lượng ngôn ngữ bằng việc một bên dùng asset hoàn thiện còn bên kia dùng hình vuông.

### 4.2. Giao một ca sửa lỗi công bằng

Sau vòng đầu, đưa vào một biến thể có lỗi: **“P2 được báo chạm hai lần ở cùng lần cập nhật và điểm đang tăng hai lần.”** Hợp đồng cấp một lần không đổi; điều mới là người nhận phải tìm và sửa lỗi chưa được hướng dẫn.

Người được giao phải nêu được:

1. Nơi nhận yêu cầu.
2. Nơi kiểm tra ID và trạng thái ván.
3. Nơi thay trạng thái.
4. Nơi phát phản hồi.
5. Ca kiểm tra bắt được lỗi cộng hai lần.

Nếu đáp án là “tắt vật phẩm ngay nên chắc không lặp”, hãy thử gọi thẳng logic hai lần. Một cơ chế hiển thị hoặc collider không nên là lời giải duy nhất cho hợp đồng cấp điểm.

### 4.3. Dùng cùng ma trận chấp nhận

| Ca | Thao tác | Kết quả bắt buộc |
| --- | --- | --- |
| T1 | Ván mới, nhận P1 | Điểm 10, tập đã nhận chỉ có P1 |
| T2 | Nhận P1 lần nữa | Điểm vẫn 10, không có thông báo cấp điểm mới |
| T3 | Nhận ID `PX` | Từ chối, không đổi tập hoặc điểm |
| T4 | Từ đầu nhận P1, P2, P3 | Điểm 30, `completed` |
| T5 | Sau T4 gửi tiếp P2 | Vẫn 30 và `completed` |
| T6 | Sau T4 bắt đầu lại | Điểm 0, tập rỗng, `playing` |
| T7 | Đổi cấu hình thành 15 giữa một ván đã bắt đầu | Ván cũ giữ giá trị đã chốt; ván mới dùng 15 |
| T8 | Người dự phòng lấy nguồn, dựng và chạy ngoài editor | Chạy lại T1–T7 và ghi cấu hình công cụ thực tế |

T8 không được thay bằng ảnh chụp nút Play. Nếu chưa có bản xuất chạy, ghi `unknown`, không ghi `pass` vì engine “vốn có nút Export”.

### 4.4. Đo đúng những gì bài thử có thể trả lời

Lưu bốn khoảng riêng:

- Từ nhận yêu cầu tới bản sửa đầu tiên chạy được.
- Thời gian tìm nguyên nhân lỗi được cài trong bài.
- Thời gian hồi quy và bàn giao.
- Thời gian tạo/chạy bản phân phối trên máy đích.

Kèm số lần cần hỗ trợ, bước hỗ trợ và lỗi chưa giải quyết. Một lần thử không đủ suy ra năng suất vài năm; nó chỉ cho bằng chứng cụ thể để chọn cách bắt đầu và kế hoạch bù khoảng trống.

```mermaid
flowchart TD
    A["Chốt hành vi và thiết bị thử"] --> B["Lập hồ sơ bốn cấu hình"]
    B --> C["Phân công người thực hiện và người nhận"]
    C --> D["Sửa luật và chạy cùng ma trận"]
    D --> E["Gỡ lỗi và tạo bản phân phối"]
    E --> F["Ghi bằng chứng cùng mức hỗ trợ"]
    F --> G{"Đạt điều kiện bắt buộc?"}
    G -->|Không hoặc chưa biết| H["Ghi khoảng trống và phép thử tiếp"]
    G -->|Có| I["Đối chiếu công sức và mức phù hợp"]
    I --> J["Chốt phương án có điều kiện xem xét lại"]
```

## 5. Sản phẩm mẫu: hồ sơ lựa chọn của nhóm “Ba gói”

### 5.1. Bối cảnh và giới hạn quyết định

Nhóm giả định gồm Lan, Minh và Hà. Lan có kinh nghiệm C# và đã tự dựng một số nguyên mẫu; Minh quen kiểm thử logic và đang học tích hợp engine; Hà phụ trách thiết kế cùng tài nguyên đơn giản. Nhóm cần nguyên mẫu desktop một người chơi, không có mạng, không có plugin native riêng và không có yêu cầu Web ở mốc này.

**Năng lực còn lại là 52 người–giờ cho lát công việc tiếp theo**, không phải 52 giờ lịch. Nhóm đã thực hiện bài thử ngắn với bốn cấu hình. Bộ số liệu phía dưới là dữ liệu dạy học mô phỏng kết quả ấy; không phải số đo thật từ Unity, Unreal hoặc Godot.

Các điều kiện cứng của quyết định:

- Bản xuất desktop được mở trên máy đích.
- Bộ công cụ của cấu hình đã được dựng lại.
- Tập phụ thuộc của bài thử đã được chốt.
- Có ít nhất hai người đạt mức 2 cho luật, debug và build.
- Có ít nhất một người đạt mức 2 cho tích hợp editor và chỉnh tham số nội dung.
- Tổng công sức dự kiến không vượt 52 người–giờ.

Điểm phù hợp chỉ được dùng **sau** những điều kiện này. Một cấu hình có điểm chỉnh nội dung rất cao không được bù cho việc không ai tạo được bản phân phối.

### 5.2. Cách đọc dữ liệu và công sức

Mỗi cấu hình có năm mức kỹ năng cho mỗi người, theo thứ tự:

```text
rule, editor, debug, build, tune
```

`rule` là sửa luật; `tune` là thay tham số trong phạm vi cho phép, không tự sửa toàn bộ hệ thống. Mức 2 hoặc 3 được tính là có thể làm độc lập ở phạm vi bài thử.

Công sức chia bốn phần không chồng lặp:

| Phần | Ý nghĩa trong hồ sơ |
| --- | --- |
| `work` | Hiện thực lát hành vi mới sau bài thử |
| `learn` | Học và chuyển giao còn thiếu để đạt kế hoạch đã chọn |
| `verify` | Hồi quy, tạo bản phân phối và xác nhận trên máy đích |
| `reserve` | Dự phòng tích hợp có lý do, không phải tính năng mới |

Không lấy thời gian học đã tiêu trong bài thử cộng lại nếu 52 người–giờ là năng lực còn lại **sau** bài thử. Ngược lại, việc học chưa làm phải nằm trong `learn` và có người nhận; không coi nó là miễn phí.

Điểm phù hợp 0–4 gồm bốn tiêu chí theo trọng số: sửa hành vi 35%, gỡ lỗi 25%, designer chỉnh nội dung 20%, đọc và bảo trì 20%. Điểm là đánh giá của nhóm từ đầu ra cụ thể; không phải điểm tính bằng số năm kinh nghiệm.

### 5.3. Chương trình đối chiếu hoàn chỉnh

Lưu đoạn sau thành `team-choice.cjs` và chạy bằng `node team-choice.cjs` trong một thư mục thực hành riêng. Không cần package bên ngoài hoặc engine. Chương trình **đánh giá hồ sơ**, không build game và không chứng minh thông tin về khả năng engine.

```javascript
'use strict';
const assert = require('node:assert/strict');

const TASKS = ['rule', 'editor', 'debug', 'build', 'tune'];
const CRITICAL = new Set(['rule', 'debug', 'build']);
const WEIGHTS = [35, 25, 20, 20];
const GATES = ['desktop', 'toolchain', 'dependencies'];
const EFFORT = ['work', 'learn', 'verify', 'reserve'];
const PERSON_IDS = ['Lan', 'Minh', 'Ha'];

function ensure(condition, message) {
  if (!condition) throw new Error(message);
}

function member(id, levels) {
  ensure(levels.length === TASKS.length, 'wrong level count');
  return {
    id,
    skills: Object.fromEntries(TASKS.map((task, i) => [task, levels[i]]))
  };
}

function profile(id, levels, effort, scores, gateChanges = {}) {
  // Fixture mô phỏng đã có kết quả lab; không dùng mặc định pass cho nhập liệu thật.
  return {
    id,
    evidence: 'LAB-BAG3-R1: simulated teaching data',
    gates: {desktop: 'pass', toolchain: 'pass',
      dependencies: 'pass', ...gateChanges},
    members: PERSON_IDS.map((person, i) => member(person, levels[i])),
    effort: Object.fromEntries(EFFORT.map((part, i) => [part, effort[i]])),
    scores
  };
}

const profiles = [
  profile('Unity-CSharp',
    [[3, 2, 2, 2, 2], [2, 2, 2, 2, 1], [1, 1, 0, 0, 2]],
    [24, 6, 8, 6], [3, 3, 3, 3]),
  profile('Unreal-Cpp-Blueprint',
    [[2, 2, 1, 1, 2], [1, 1, 1, 1, 0], [1, 2, 0, 0, 3]],
    [24, 18, 14, 8], [2, 1, 4, 2], {toolchain: 'unknown'}),
  profile('Godot-GDScript',
    [[2, 2, 2, 2, 2], [2, 2, 2, 2, 1], [1, 1, 0, 0, 2]],
    [24, 8, 8, 6], [4, 3, 4, 3]),
  profile('Godot-CSharp',
    [[3, 2, 2, 2, 2], [2, 1, 2, 1, 0], [1, 1, 0, 0, 1]],
    [24, 10, 10, 6], [3, 2, 2, 3])
];

function evaluate(p, budget) {
  ensure(Number.isFinite(budget) && budget >= 0, 'invalid budget');
  ensure(p && typeof p.id === 'string' && p.id.trim(), 'invalid id');
  ensure(typeof p.evidence === 'string' && p.evidence.trim(),
    'missing evidence reference');
  ensure(Array.isArray(p.members) && p.members.length > 0,
    'missing members');
  ensure(new Set(p.members.map(m => m.id)).size === p.members.length,
    'duplicate member');
  for (const m of p.members) {
    ensure(typeof m.id === 'string' && m.id.trim(), 'invalid member id');
    ensure(m.skills && typeof m.skills === 'object', 'missing skills');
    for (const task of TASKS) {
      const level = m.skills[task];
      ensure(Number.isInteger(level) && level >= 0 && level <= 3,
        `invalid skill ${m.id}/${task}`);
    }
  }
  ensure(p.gates && typeof p.gates === 'object', 'missing gates');
  for (const gate of GATES) {
    ensure(['pass', 'fail', 'unknown'].includes(p.gates[gate]),
      `invalid gate ${gate}`);
  }
  ensure(p.effort && typeof p.effort === 'object', 'missing effort');
  for (const part of EFFORT) {
    ensure(Number.isFinite(p.effort[part]) && p.effort[part] >= 0,
      `invalid effort ${part}`);
  }
  ensure(Array.isArray(p.scores) && p.scores.length === WEIGHTS.length,
    'invalid score count');
  ensure(p.scores.every(s => Number.isFinite(s) && s >= 0 && s <= 4),
    'invalid score value');

  const issues = [];
  for (const gate of GATES) {
    if (p.gates[gate] !== 'pass') {
      issues.push(`gate:${gate}=${p.gates[gate]}`);
    }
  }
  const coverage = {};
  for (const task of TASKS) {
    coverage[task] = p.members.filter(m => m.skills[task] >= 2)
      .map(m => m.id);
    const required = CRITICAL.has(task) ? 2 : 1;
    if (coverage[task].length < required) {
      issues.push(`coverage:${task}=${coverage[task].length}/${required}`);
    }
  }
  const hours = EFFORT.reduce((sum, part) => sum + p.effort[part], 0);
  if (hours > budget) issues.push(`hours:${hours}>${budget}`);
  const score = p.scores.reduce((sum, s, i) => sum + s * WEIGHTS[i], 0)
    / WEIGHTS.reduce((sum, w) => sum + w, 0);
  return {id: p.id, eligible: issues.length === 0,
    issues, coverage, hours, score};
}

function compare(items, budget) {
  ensure(Array.isArray(items) && items.length > 0, 'missing profiles');
  const results = items.map(p => evaluate(p, budget));
  ensure(new Set(results.map(r => r.id)).size === results.length,
    'duplicate profile');
  const ranking = results.filter(r => r.eligible)
    .sort((a, b) => b.score - a.score || a.id.localeCompare(b.id));
  const leaders = ranking.length === 0 ? [] : ranking
    .filter(r => Math.abs(r.score - ranking[0].score) < 1e-9)
    .map(r => r.id);
  return {results, ranking, leaders};
}

function clone(value) { return JSON.parse(JSON.stringify(value)); }

const normal = compare(profiles, 52);
assert.deepEqual(normal.leaders, ['Godot-GDScript']);
assert.deepEqual(normal.ranking.map(r => r.id),
  ['Godot-GDScript', 'Unity-CSharp']);
assert.equal(normal.results[0].hours, 44);
assert.equal(normal.results[2].hours, 46);
assert.equal(normal.results[1].eligible, false);
assert.equal(normal.results[3].eligible, false);
assert.deepEqual(compare(profiles, 44).leaders, ['Unity-CSharp']);
assert.equal(compare(profiles, 43).ranking.length, 0);

const unknown = clone(profiles[0]);
unknown.gates.desktop = 'unknown';
assert.equal(evaluate(unknown, 52).eligible, false);
const noBackup = clone(profiles[0]);
noBackup.members[1].skills.build = 1;
assert(evaluate(noBackup, 52).issues.includes('coverage:build=1/2'));
const duplicate = clone(profiles[0]);
duplicate.members[1].id = duplicate.members[0].id;
assert.throws(() => evaluate(duplicate, 52), /duplicate member/);
const badScore = clone(profiles[0]);
badScore.scores[0] = 5;
assert.throws(() => evaluate(badScore, 52), /invalid score value/);
const missingGate = clone(profiles[0]);
delete missingGate.gates.desktop;
assert.throws(() => evaluate(missingGate, 52), /invalid gate desktop/);
assert.throws(() => evaluate(profiles[0], Infinity), /invalid budget/);
const tie = clone(profiles[0]);
tie.id = 'Unity-CSharp-OtherLab';
assert.equal(compare([profiles[0], tie], 52).leaders.length, 2);

for (const r of normal.results) {
  console.log(`${r.id}: eligible=${r.eligible}; hours=${r.hours}; ` +
    `score=${r.score.toFixed(2)}; issues=${r.issues.join('|') || 'none'}`);
}
console.log('Leaders at 52 hours: ' + normal.leaders.join(', '));
console.log('Leaders at 44 hours: ' + compare(profiles, 44).leaders.join(', '));
console.log('SELF_TEST=PASS');
```

Đầu ra chính:

```text
Unity-CSharp: eligible=true; hours=44; score=3.00; issues=none
Unreal-Cpp-Blueprint: eligible=false; hours=64; score=2.15; issues=gate:toolchain=unknown|coverage:rule=1/2|coverage:debug=0/2|coverage:build=0/2|hours:64>52
Godot-GDScript: eligible=true; hours=46; score=3.55; issues=none
Godot-CSharp: eligible=false; hours=50; score=2.55; issues=coverage:build=1/2
Leaders at 52 hours: Godot-GDScript
Leaders at 44 hours: Unity-CSharp
SELF_TEST=PASS
```

### 5.4. Quyết định đọc từ hồ sơ, không đọc từ tên sản phẩm

Với ngân sách 52 người–giờ của bài, hai cấu hình đủ điều kiện là Unity–C# và Godot–GDScript. Godot–GDScript có điểm phù hợp cao hơn trong số liệu giả định nên là phương án được nhóm ưu tiên cho **lát nguyên mẫu desktop hiện tại**.

Cần phân tích ít nhất bốn điều:

1. **Cổng đi trước điểm:** Unreal bị chặn bởi toolchain chưa xác nhận, thiếu người độc lập ở các đường quan trọng và công sức vượt ngân sách. Không thể sửa điều đó bằng tăng điểm designer.
2. **Biết C# chưa đủ phủ build:** Godot–C# vẫn có hai người đọc/sửa luật, nhưng chỉ một người có bằng chứng tự tạo bản phân phối. Điểm ngôn ngữ không xóa khoảng trống ấy.
3. **Năng lực người dự phòng có giá trị:** Lan không phải đầu mối duy nhất cho build ở Unity–C# và Godot–GDScript trong dữ liệu. Quyết định có thể đứng vững hơn khi Lan vắng mặt.
4. **Giới hạn thay đổi có thể đổi phương án:** nếu năng lực còn lại giảm xuống 44 người–giờ và các ước lượng giữ nguyên, chỉ Unity–C# còn đủ công sức. Đó không phải engine nào “đột nhiên mạnh hơn”; ràng buộc của quyết định đã đổi.

Hai nhánh cần xử lý riêng:

- **Không có cấu hình hợp lệ:** trả danh sách điều kiện thiếu, thu hẹp phạm vi hoặc tổ chức phép thử giải quyết khoảng trống. Không chọn “ít lỗi nhất” rồi ghi thành đạt.
- **Có nhiều cấu hình đồng điểm:** chương trình trả nhiều tên. Nhóm phải đọc bằng chứng, độ bất định và chi phí đổi sau này; không lấy thứ tự chữ cái làm quyết định kỹ thuật.

Một giới hạn khác của chương trình là nó chỉ cộng công sức. Nó không biết lịch nghỉ, phụ thuộc công việc hoặc hai người có thật sự rảnh cùng lúc. Trước khi cam kết một ngày giao, nhóm vẫn phải xếp lịch cho từng người và đường găng.

### 5.5. Biên bản kết luận mẫu

```text
Quyết định: ưu tiên Godot-GDScript cho lát desktop một người chơi.
Phạm vi: Ba gói về trạm, không mạng, không yêu cầu Web ở mốc này.
Căn cứ: đạt ba cổng; hai người phủ luật/debug/build; 46/52 người-giờ.
Phương án thứ hai: Unity-CSharp, 44 người-giờ, điểm phù hợp 3.00.
Chưa kết luận: hiệu năng cảnh lớn, multiplayer, mobile hoặc chi phí nhiều năm.
Việc tiếp theo: lập lịch người thực hiện, giữ cùng ma trận T1-T8 khi thêm hành vi.
Xem xét lại nếu: target đổi; cổng mới chưa đạt; người dự phòng rời nhóm;
hoặc dự báo phần còn lại vượt năng lực đã dành cho mốc.
```

Đây là sản phẩm ra quyết định hoàn chỉnh cho một bài học về năng lực nhóm. Nó không thay thế bản game nguyên mẫu, biên bản benchmark hoặc cuộc thử với người chơi thật.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả thường gặp | Cách sửa có thể kiểm tra |
| --- | --- | --- |
| Lấy tổng năm kinh nghiệm C# để cho mọi cấu hình C# điểm tối đa | Không ai kiểm tra export, API và vòng đời của engine mới | Yêu cầu một sửa đổi độc lập và một bản dựng ngoài editor cho từng cấu hình |
| Coi Blueprint là “không cần lập trình” | Graph không có hợp đồng dữ liệu, người nhận không lần được luồng | Giao ca trùng ID và yêu cầu chỉ nơi xác nhận trạng thái, thay vì chỉ đếm node |
| Kết luận GDScript là Python | Chọn thư viện hoặc mô hình runtime không dùng trực tiếp được | Kiểm tra tài liệu Godot, viết một thử nghiệm tích hợp nhỏ trước khi đưa vào kế hoạch |
| So thời gian làm tutorial quen ở A với tính năng mới ở B | Điểm phản ánh độ quen đề nhiều hơn khả năng làm việc | Cho cùng hành vi, cùng thay đổi mới và ghi lượng trợ giúp |
| Trộn kỹ năng, năng lực lịch và điểm engine thành một con số | Hai người không rảnh cùng lúc vẫn bị coi là đủ để bàn giao | Giữ riêng cổng bằng chứng, mức kỹ năng, công sức và lịch thực hiện |
| Mặc định có người dự phòng vì nhiều người biết cú pháp | Khi người phụ trách vắng, cả nhóm không tạo được bản phân phối | Cho người nhận tự dựng và sửa một ca mới từ nguồn đã chốt |
| Pha nhiều ngôn ngữ chỉ để làm mọi thành viên hài lòng | Tăng ranh giới debug và phụ thuộc vào một người nối hai phía | Chỉ pha ở ranh giới có lợi ích, kiểu dữ liệu và chủ sở hữu rõ |

Không dùng bảng này để cấm một công cụ. Nó chỉ ra các dạng bằng chứng cần có để tránh suy diễn quá mức từ một ưu điểm có thật.

## Bài thực hành

### Bài 1. Chọn đúng bằng chứng còn thiếu

Một nhóm có ba người từng viết C#. Với Godot–C#, hai người tự sửa được luật và tìm lỗi trong editor. Chỉ một người đã tạo được bản desktop; người còn lại chỉ mở bản dựng do người đầu gửi. Kế hoạch yêu cầu hai người có thể thay nhau tạo bản phân phối.

Hãy nêu điều kiện còn thiếu, một phép thử bàn giao không quá một buổi và dữ kiện phải lưu. Không được giải quyết bằng cách tự tăng điểm số của thành viên thứ hai.

### Bài 2. Đọc độ nhạy của hồ sơ

Dùng dữ liệu trong chương trình, giữ nguyên mức kỹ năng và điểm. Công sức Godot–GDScript cần thêm 7 người–giờ xác minh trên một máy đích bổ sung; Unity–C# không thay đổi. Ngân sách còn lại vẫn 52.

Tính tổng mới của hai cấu hình. Nêu phương án hợp lệ, lý do không dùng riêng điểm 3,55 để chọn và một cách thu thập thông tin trước khi cam kết thu hẹp phạm vi.

### Bài 3. Thiết kế ranh giới C++/Blueprint

Trong một nguyên mẫu Unreal, người thiết kế đang có graph gồm ba bước: nhận overlap, cộng 10 điểm, phát âm thanh. Một lập trình viên bổ sung lớp C++ chống nhặt trùng, nhưng graph cũ vẫn cộng điểm. Kết quả một gói có thể cho 20 điểm.

Hãy đề xuất hợp đồng đầu vào/kết quả, phân công nơi cập nhật điểm và nơi chỉ trình bày. Viết trace cho hai yêu cầu nhặt cùng ID và một ca ván đã hoàn tất. Nêu hai phép kiểm tra bàn giao cho người phụ trách Blueprint. Không cần tạo project Unreal.

### Bài 4. Ra quyết định khi người phụ trách vắng mặt

Nhóm chuẩn bị bàn giao cùng lát desktop “Ba gói về trạm”, giữ đủ T1–T8. Lan không còn tham gia mốc này. Chỉ hai người Minh và Hà có thể thực hiện công việc còn lại. Sau khi bỏ Lan khỏi hồ sơ, mức kỹ năng **đã có bằng chứng** theo thứ tự `rule, editor, debug, build, tune` là:

| Cấu hình giả định | Minh | Hà | Desktop / toolchain / dependencies | Công sức `work + learn + verify + reserve` | Điểm phù hợp |
| --- | --- | --- | --- | --- | --- |
| A | 2, 2, 2, 1, 1 | 1, 1, 1, 2, 2 | pass / pass / pass | 18 + 6 + 8 + 6 | 3,80 |
| B | 2, 2, 2, 2, 1 | 2, 1, 2, 2, 2 | pass / unknown / pass | 20 + 8 + 8 + 6 | 3,00 |

Chính sách vẫn đòi hai người đạt mức 2 cho mỗi đường luật/debug/build và một người đạt mức 2 cho editor/tune. Ngân sách còn lại là **42 người–giờ**. Cổng toolchain của B đang `unknown` vì cần dựng lại trên máy đích sẽ dùng ở mốc này; không có kết quả phép thử đó. Một phép thử và hồi quy T1–T8 được dự toán **thêm 3 người–giờ vào `verify`**. Nhóm có thể bỏ một hạng mục trang trí tùy chọn ngoài T1–T8, giảm **4 người–giờ từ `work`**; 3 giờ kiểm tra bổ sung đã gồm hồi quy sau việc bỏ hạng mục này.

Nộp bảng với: tổng giờ, số người phủ từng đường quan trọng, tình trạng điều kiện cứng và quyết định hiện tại của A/B. Sau đó tính ngân sách của B nếu chỉ thêm phép thử, rồi nếu vừa thêm phép thử vừa bỏ hạng mục trang trí. Viết quyết định có điều kiện và ba bằng chứng cần lưu để bàn giao. Không tự nâng mức kỹ năng, không giả sử phép thử chắc chắn đạt và không bỏ T8 để vừa ngân sách.

<details>
<summary>Gợi ý đối chiếu Bài thực hành 1–4</summary>

**Bài 1.** Thiếu người thứ hai đạt mức độc lập ở đường build của đúng cấu hình. Người nhận lấy nguồn và hồ sơ môi trường, tự dựng trên máy đã thống nhất, sửa giá trị thưởng của ván mới rồi tạo lại bản chạy. Người đầu không thao tác hộ. Lưu phiên bản Godot .NET/SDK, lệnh hoặc bước build, mã nguồn/bản dựng, lỗi và hỗ trợ đã cần, cùng kết quả T1–T8 phù hợp phạm vi. Mở được file thực thi của người khác chưa kiểm chứng khả năng tái tạo nó.

**Bài 2.** Unity–C# vẫn 44 người–giờ. Godot–GDScript từ 46 lên 53, vượt 52 đúng 1 người–giờ, nên không còn hợp lệ với dữ liệu không đổi. Điểm 3,55 chỉ có ý nghĩa giữa các cấu hình đã qua cổng. Nhóm có thể thực hiện một phép thử giới hạn để làm rõ phần 7 giờ, hoặc thương lượng bỏ một đầu ra không thiết yếu có chi phí xác nhận được. Không tự giảm 7 xuống 6 cho vừa ngân sách và không bỏ kiểm tra bắt buộc của máy đích.

**Bài 3.** Ví dụ yêu cầu là `TryCollect(itemId, sessionId)`. Lõi có thẩm quyền kiểm tra phiên, trạng thái ván và tập đã nhận; nếu chấp nhận thì thêm ID và tăng điểm trong cùng phép chuyển. Kết quả chứa `accepted`, `reason`, `scoreAfter`, `sessionId` và thông tin phát phản hồi cần thiết. Blueprint không tự cộng điểm, chỉ hiển thị điểm đã xác nhận và phản ứng với lần chấp nhận.

| Yêu cầu | Trước | Kết quả | Sau |
| --- | --- | --- | --- |
| P1, phiên hiện tại | Chưa nhận P1, điểm 0 | Chấp nhận, có sự kiện nhận | Có P1, điểm 10 |
| P1 lần hai | Có P1, điểm 10 | Từ chối `already_collected` | Không đổi, điểm 10 |
| P2 sau khi hoàn tất ván | `completed` | Từ chối `session_completed` | Không đổi điểm/kết quả |

Kiểm tra bàn giao một: gọi hai lần với P1 và quan sát không có lần cấp điểm hay âm thanh thành công thứ hai. Kiểm tra hai: reset, gửi kết quả cũ hoặc thử sau hoàn tất và xác nhận graph không làm thay đổi trạng thái mới. Tên lý do có thể khác theo dự án nhưng phải được định nghĩa nhất quán ở hai phía.


**Bài 4.** Phải tính lại người phủ trách nhiệm sau khi Lan vắng, không giữ mức kỹ năng của người đã rời mốc.

| Cấu hình | Tổng giờ hiện tại | Phủ rule / debug / build ở mức ≥ 2 | Editor / tune | Kết luận hiện tại |
| --- | --- | --- | --- | --- |
| A | 38 | 1 / 1 / 1 | Có người phụ trách độc lập cho cả hai | Không hợp lệ: ba đường quan trọng đều thiếu người dự phòng, dù ba cổng kỹ thuật đã pass |
| B | 42 | 2 / 2 / 2 | Minh phủ editor, Hà phủ tune | Chưa hợp lệ: toolchain vẫn unknown; chưa thể đưa vào danh sách lựa chọn |

Với A, Minh tự sửa luật và debug, Hà tự build, nhưng không ai thay được người kia ở các trách nhiệm tương ứng theo chứng cứ hiện có. Điểm 3,80 không giải quyết lỗ hổng này. B đủ phủ năng lực, nhưng số giờ dự toán không phải kết quả dựng thực tế.

Với B, chỉ thêm phép thử làm tổng thành `20 + 8 + 11 + 6 = 45`, vượt 42 đúng 3 người–giờ. Nếu bỏ hạng mục trang trí đã xác định, tổng thành `16 + 8 + 11 + 6 = 41`, còn 1 người–giờ chưa phân bổ ngoài khoản dự phòng 6 giờ đã tính. Đây là **phương án dự kiến có thể vừa ngân sách**, không phải bằng chứng cổng đã pass. Không cộng thêm lần nữa công hồi quy vốn nằm trong 3 giờ bổ sung.

Một quyết định hợp lệ: “Ưu tiên kiểm chứng B với phạm vi bỏ hạng mục trang trí; chỉ cam kết sau khi toolchain được dựng lại trên máy đích, T1–T8 đạt và dự báo phần còn lại vẫn không quá 42 người–giờ. Nếu phép thử fail hoặc vẫn chưa rõ, giữ trạng thái chưa có phương án hợp lệ, ghi lỗi và xem xét lại phạm vi/lịch.” Không chuyển sang A chỉ vì A đang có điểm cao hơn.

Ba gói bằng chứng cần lưu:

1. Hồ sơ mã nguồn và cấu hình engine/editor, SDK, phụ thuộc cùng máy đích; log dựng và mã bản phân phối tương ứng, để cổng toolchain có thể đối chiếu.
2. Trace T1–T8 của đúng bản đã dựng, ghi ai làm độc lập và trợ giúp nào đã cần; xác nhận người nhận tái tạo được bản chạy, không chỉ nhận executable.
3. Biên bản bỏ hạng mục trang trí, phạm vi không đổi của T1–T8, dự toán 41 người–giờ cùng số thực tế của phép thử và điều kiện xem xét lại. Nếu target hoặc công cụ thay đổi sau đó, kiểm tra lại tính áp dụng của bằng chứng trước khi giữ nhãn pass.

</details>

## Câu hỏi tự kiểm tra

Trước khi chốt một cấu hình, thử tự trả lời:

1. Vì sao C# trong Unity và C# trong Godot không phải cùng một bằng chứng năng lực?
2. Vì sao hai người có thể đọc graph vẫn chưa chắc đủ để bảo trì cấu hình C++/Blueprint?
3. Nếu một gate là `unknown`, điều gì phải xảy ra trước khi biến nó thành `pass`?
4. Tại sao 46 người–giờ không cho phép hứa ngày giao sau 46 giờ?
5. Nếu hai cấu hình đủ điều kiện có điểm bằng nhau, tên đứng trước trong bảng sắp xếp đã là người thắng chưa? Vì sao?
6. Vì sao thêm một ngôn ngữ giúp viết nhanh một tính năng vẫn có thể làm tăng tổng công sức bảo trì của nhóm?

<details>
<summary>Gợi ý đối chiếu Câu hỏi tự kiểm tra 1–6</summary>

1. Cú pháp chỉ là một lớp. API, đối tượng engine, công cụ build và bản xuất là các đường thực thi khác; cần bằng chứng cho đúng cấu hình.
2. Ranh giới có thể cần sửa API C++, gỡ lỗi qua hai lớp và tạo lại bản phân phối. Hai người đọc được phần hiển thị chưa chứng minh các trách nhiệm ấy có người thay.
3. Phải có phép kiểm tra đạt trên đầu ra và điều kiện đã đặt, kèm dấu vết. Không đổi trạng thái bằng niềm tin hoặc thông tin rằng nhà cung cấp có tính năng tương ứng.
4. Công sức là tổng thời gian của người tham gia, còn thời gian lịch phụ thuộc khả năng rảnh và thứ tự phụ thuộc. Có công việc không thể chia song song hoặc phải chờ một người cụ thể.
5. Chưa. Chương trình trả nhiều tên trong `leaders`; thứ tự chữ cái chỉ giúp bảng ổn định. Nhóm còn phải đọc độ bất định, bằng chứng và chi phí chuyển đổi, hoặc xác định phép thử phân biệt phù hợp trước khi chốt một cấu hình.
6. Nhóm có thể phải duy trì hợp đồng kiểu dữ liệu, API, debug, build và người dự phòng ở cả hai phía. Lợi ích cục bộ của một tính năng cần được đối chiếu với công phối hợp và hồi quy dài hơn; chỉ pha khi có ranh giới và lợi ích đủ rõ.

</details>

## Checklist nghiệm thu lựa chọn ngôn ngữ theo nhóm

- [ ] Ghi từng phương án bằng engine, phiên bản, ngôn ngữ/graph, target và bộ công cụ cụ thể, không chỉ tên ngôn ngữ.
- [ ] Mỗi mức kỹ năng được nối với công việc và bằng chứng của đúng cấu hình; phần có trợ giúp được ghi riêng.
- [ ] Người phụ trách và người dự phòng đã tự thực hiện các đường luật, debug và build theo ngưỡng yêu cầu.
- [ ] Dùng cùng hành vi T1–T8 và điều kiện thiết bị khi đối chiếu; ghi mọi sai khác làm hạn chế phép so sánh.
- [ ] Cổng desktop, toolchain và phụ thuộc có kết quả truy được tới đúng mã nguồn/bản dựng; unknown không bị đổi thành pass theo suy đoán.
- [ ] Quy định một nơi xác nhận điểm/trạng thái và một hợp đồng kết quả khi chia C++/Blueprint hoặc pha GDScript/C#.
- [ ] Tách công sức còn lại thành work, learn, verify, reserve; không đếm lặp thời gian thử đã tiêu hoặc bỏ kiểm tra bắt buộc.
- [ ] Chỉ xếp hạng các phương án qua điều kiện cứng; giữ rõ nhánh không có phương án và nhiều phương án đồng điểm.
- [ ] Thử lại khi giảm ngân sách, đổi target hoặc mất người phụ trách; kiểm tra lại hiệu lực của bằng chứng liên quan.
- [ ] Ghi riêng công sức người–giờ và lịch khả dụng/phụ thuộc trước khi cam kết thời điểm giao.
- [ ] Biên bản kết luận nêu phạm vi đã kiểm chứng, điều chưa biết, người nhận phần việc tiếp theo và điều kiện xét lại; không gọi dữ liệu mô phỏng là benchmark engine.

## Ghi nhớ

Một lựa chọn tốt không làm mọi khoảng trống biến mất. Nó chỉ làm rõ **nhóm sẽ dùng thế mạnh nào, đang thiếu bằng chứng gì, ai bù khoảng trống đó và điều kiện nào buộc phải xem xét lại**. Giữ bản mô tả hành vi, ma trận chấp nhận và hồ sơ người dự phòng giúp nhóm đổi quyết định có căn cứ khi dự án lớn hơn.

## Tài liệu tham khảo

- [Unity — Introduction to programming in Unity, tài liệu 6000.0](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/get-started/intro-to): đối chiếu C#, môi trường .NET và khác biệt giữa mã thông thường với các kiểu tích hợp vào Unity.
- [Epic Games — Coding in Unreal Engine: Blueprint vs. C++](https://dev.epicgames.com/documentation/en-us/unreal-engine/coding-in-unreal-engine-blueprint-vs-cplusplus): đối chiếu vai trò và cách phối hợp hai phía, cùng bối cảnh cần đo hiệu năng thay vì kết luận theo tên ngôn ngữ.
- [Epic Games — Blueprint Best Practices](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-best-practices-in-unreal-engine): đọc thêm về phạm vi tái sử dụng, chức năng hướng sự kiện và cân nhắc công việc nặng mỗi tick.
- [Godot Engine — Scripting languages](https://docs.godotengine.org/en/stable/getting_started/step_by_step/scripting_languages.html): đối chiếu các ngôn ngữ hỗ trợ và giới hạn nền tảng. Nhánh `stable` có thể đổi; quyết định thật cần ghi phiên bản đã kiểm tra.
- [Godot Engine — C# basics](https://docs.godotengine.org/en/stable/tutorials/scripting/c_sharp/c_sharp_basics.html): kiểm tra yêu cầu editor .NET, SDK, editor ngoài và giới hạn xuất bản của phiên bản được chọn.
- [Godot Engine 4.5 — Static typing in GDScript](https://docs.godotengine.org/en/4.5/tutorials/scripting/gdscript/static_typing.html): tra type hints và cách giúp ranh giới mã rõ hơn; không thay thế validation của luật gameplay.
- [Godot Engine 4.5 — Cross-language scripting](https://docs.godotengine.org/en/4.5/tutorials/scripting/cross_language_scripting.html): tra tương tác node GDScript/C# và những điểm cần đặc tả khi một dự án dùng hai ngôn ngữ.
