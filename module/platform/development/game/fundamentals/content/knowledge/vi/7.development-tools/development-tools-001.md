# Lựa chọn game engine theo mục tiêu và giới hạn dự án

> Chọn engine là chọn một đường làm ra bản game cần kiểm chứng trên đúng thiết bị, với năng lực và thời gian nhóm thực sự có. Nguyên tắc cốt lõi là kiểm tra điều kiện bắt buộc trước, so sánh các đánh đổi sau; điểm tổng cao không bù được việc bản xuất không chạy hoặc một phụ thuộc thiết yếu chưa được xác minh.

## Mục tiêu học tập

- Chuyển ý tưởng game thành yêu cầu có thể kiểm tra đối với công cụ và bản xuất.
- Phân biệt năng lực của engine, cấu hình dự án, plugin và điều kiện của nền tảng.
- Thiết kế một phép thử nhỏ để làm rõ rủi ro trước khi xây phần lớn nội dung.
- Lập hồ sơ quyết định có bằng chứng, giới hạn kết luận và điều kiện xem xét lại.
- Giải thích vì sao cùng một engine có thể phù hợp với dự án này nhưng không phù hợp với dự án khác.

Một nhóm có thể làm cùng luật chơi bằng nhiều engine. Khác biệt quan trọng không chỉ nằm ở số tính năng có sẵn, mà còn ở thời gian lặp lại, khả năng tìm lỗi, cách quản lý tài nguyên, đường đóng gói, kiến thức của người làm và chi phí giữ dự án chạy được. Bài này dùng phát triển game làm bối cảnh: luật, cập nhật, điều khiển, đồ họa, âm thanh và bản chạy phải gặp nhau trong một nguyên mẫu có thể chơi. Không chọn công cụ chỉ vì một video trình diễn đẹp hoặc vì tên sản phẩm xuất hiện nhiều trong tuyển dụng.

Các con số và kết quả đánh giá trong sản phẩm mẫu bên dưới là **dữ liệu giả định để học phương pháp**, không phải benchmark của Godot, Unity hay Unreal. Chương trình minh họa chỉ kiểm tra và xử lý một hồ sơ quyết định; nó không cài, chạy hoặc đo bất kỳ engine nào.

## 1. Bắt đầu từ bản game cần có

### 1.1. Mục tiêu trải nghiệm không phải danh sách công nghệ

“Làm game 3D”, “có multiplayer” hoặc “chạy đa nền tảng” chưa đủ để chọn engine. Cần diễn đạt người chơi làm gì, phải nhìn thấy gì, khi nào một lượt kết thúc và ở đâu họ nhận được bản chạy.

Ví dụ một yêu cầu ban đầu:

> Hai người phối hợp đặt đèn vào ba vị trí để mở đường; mỗi phiên dài khoảng năm phút, chạy ngay từ đường liên kết trên máy tính của người thử.

Từ đó mới hỏi:

- Hai người dùng chung một thiết bị hay kết nối qua mạng?
- Luật có cần độ sâu thật hay chỉ dùng hình ảnh có phối cảnh?
- Có cần đồng bộ trạng thái phòng giữa hai máy không?
- Điều khiển là bàn phím, gamepad, cảm ứng hay kết hợp?
- Mục tiêu hiện tại là kiểm tra phối hợp hay chứng minh chất lượng đồ họa?
- Người thử có được cài ứng dụng không, hay phải dùng trình duyệt?

Nếu hai người dùng chung bàn phím trong một phòng 2D, hạ tầng ghép trận và máy chủ không phải điều kiện bắt buộc. Nếu họ dùng hai thiết bị, cơ chế kết nối, quyền xác nhận trạng thái và xử lý mất kết nối trở thành rủi ro cần thử sớm. Không dùng cùng nhãn “hai người chơi” để coi hai phạm vi ấy tương đương.

### 1.2. Tách ba loại yêu cầu

| Loại | Ý nghĩa | Ví dụ cụ thể | Cách xử lý |
| --- | --- | --- | --- |
| Điều kiện bắt buộc | Thiếu nó thì bản dựng không đáp ứng mốc đã cam kết | Người thử mở được bản Web trong hai trình duyệt đã chỉ định | Kiểm tra đạt/không đạt/chưa biết trước khi chấm điểm |
| Tiêu chí đánh đổi | Nhiều phương án cùng đạt nhưng tốn nguồn lực khác nhau | Thời gian từ sửa thông số tới chạy lại | Chấm theo thang đã định, giữ dữ kiện đi kèm |
| Mong muốn ngoài mốc | Có ích nhưng chưa cần để trả lời câu hỏi hiện tại | Hệ thống vật phẩm hoặc bản xuất console tương lai | Ghi vào phạm vi loại trừ, không để lấn át lựa chọn hiện tại |

Một yêu cầu chỉ là “bắt buộc” khi nhóm chấp nhận rằng nó có thể loại cả phương án mình thích. Nếu sau khi thấy kết quả bất lợi nhóm âm thầm hạ ngưỡng, ma trận không còn phục vụ quyết định ban đầu. Có thể đổi yêu cầu khi học được điều mới, nhưng phải ghi quyết định đổi và đánh giá lại tất cả ứng viên chịu ảnh hưởng.

### 1.3. Ghi cả giới hạn sản xuất

Bản game có thể chạy tốt nhưng quy trình làm ra nó không phù hợp với nhóm. Hồ sơ đầu vào cần có:

- Số người và năng lực theo vai trò: ai viết mã, ai dựng cảnh, ai sửa âm thanh, ai xuất bản thử.
- Máy phát triển thực có, không chỉ máy mạnh nhất của một thành viên.
- Thời gian học và tích hợp còn lại trong mốc, tính bằng giờ-người.
- Định dạng nguồn của hình ảnh, mô hình, animation, âm thanh và font.
- Cách cộng tác: kiểm soát phiên bản, bàn giao cảnh, xử lý xung đột và máy build.
- Các dịch vụ, SDK hoặc plugin bắt buộc phải dùng.
- Ràng buộc sử dụng tài nguyên, giấy phép và các điều kiện phát hành cần người có trách nhiệm kiểm tra.

Không cần học hết mọi công cụ trước khi thử. Cần nhận diện việc chưa biết có thể làm hỏng mốc nào, rồi chọn phép thử nhỏ nhất để giảm bất định đó.

## 2. Một lựa chọn gồm nhiều lớp, không chỉ tên engine

### 2.1. Engine, renderer, ngôn ngữ và nền tảng là các quyết định liên quan

Hồ sơ “chọn Engine A” còn thiếu nhiều thông tin. Tối thiểu cần ghi:

```text
Engine và phiên bản/patch cố định:
Loại bản phân phối và các thành phần đã cài:
Ngôn ngữ và runtime:
Renderer hoặc render pipeline:
Nền tảng xuất, cấu hình build:
Plugin/SDK và phiên bản:
Thiết bị, hệ điều hành, trình duyệt thử:
Cách phân phối bản dựng:
```

Các trường này không thay thế nhau. Chẳng hạn, tài liệu Godot Web được đối chiếu khi soạn bài nêu các yêu cầu WebAssembly, WebGL 2.0 và những ràng buộc riêng của renderer, luồng và ngôn ngữ. Vì vậy không thể lấy một project desktop đang chạy rồi suy ra cấu hình Web chắc chắn chạy tương tự. Cần đọc trang xuất bản của đúng nhánh engine, giữ phiên bản trong hồ sơ và thử bản xuất thật. [Godot: Exporting for the Web](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_web.html)

Tài liệu Unity Web cũng mô tả các giới hạn riêng về API, luồng, mạng và công cụ gỡ lỗi. Một thư viện dùng được ở bản desktop không vì cùng viết bằng C# mà tự động phù hợp bản Web. Điểm cần học ở đây là kiểm tra **đường sử dụng cụ thể**, không phải biến một giới hạn nền tảng thành kết luận chung về toàn bộ engine. [Unity: Technical limitations, nhánh 6000.3](https://docs.unity.com/en-us/engine/6000.3/manual/platform-specific/webgl/intro/technical-overview)

### 2.2. Chạy trong editor và chạy ngoài editor là hai bằng chứng khác nhau

Nút Play cho biết một phần nội dung chạy trong môi trường phát triển. Người thử nhận bản đã đóng gói với cách nạp tài nguyên, quyền truy cập, logging và phụ thuộc có thể khác.

Tài liệu Unreal mô tả các công đoạn build, cook, stage, package rồi triển khai/chạy trên đích. Điều đó nhắc ta rằng “cảnh đã chạy trong editor” chưa phải “nhóm đã có một bản phân phối kiểm tra được”. Bài học này áp dụng rộng hơn một engine cụ thể. [Unreal Engine: Packaging Your Project](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project)

Một phép thử engine có giá trị nên đi hết đường:

1. Tạo hoặc mở project từ nguồn đã lưu.
2. Nạp một phần tài nguyên đại diện.
3. Thực hiện một vòng tương tác có đầu vào và kết quả.
4. Xuất bản dựng theo cấu hình định dùng.
5. Chuyển bản dựng tới môi trường người thử.
6. Chạy, quan sát lỗi và lấy được dấu vết cần thiết.
7. Sửa một tham số rồi tạo lại bản dựng để kiểm tra quy trình có lặp lại được.

### 2.3. Plugin là một phụ thuộc, không phải một lời hứa

Khi một engine thiếu chức năng nhưng có plugin cung cấp, câu hỏi chuyển từ “engine có tính năng này không?” sang “đường tích hợp này có đáng tin trong dự án không?”. Cần kiểm tra:

- Plugin hỗ trợ đúng phiên bản engine, renderer và nền tảng xuất không?
- Có cần thư viện native, dịch vụ ngoài hoặc tài khoản nhà phát hành không?
- Mã nguồn, tài liệu, cách tìm lỗi và đường nâng cấp có phù hợp với nhóm không?
- Nếu tác giả ngừng bảo trì, nhóm có phương án thay thế nào?
- Nội dung tạo ra bằng plugin có chuyển về dữ liệu trung lập được không?
- Điều kiện sử dụng plugin và tài nguyên đi kèm đã được kiểm tra cho cách phát hành dự định chưa?

Không coi biểu tượng nền tảng trong trang giới thiệu là bằng chứng tích hợp. Dùng đúng phiên bản phụ thuộc trong một bản xuất tối thiểu. Nếu chưa thử, giữ trạng thái “chưa biết”, không nâng thành “đạt vì có người khác dùng”.

## 3. Loại trừ bằng điều kiện bắt buộc trước khi chấm điểm

### 3.1. Dùng ba trạng thái rõ ràng

Một cổng kiểm tra cần có ít nhất:

- **PASS:** đã có bằng chứng phù hợp với điều kiện của dự án.
- **FAIL:** đã có bằng chứng không đạt điều kiện đã chốt.
- **UNKNOWN:** chưa đủ dữ kiện để kết luận.

UNKNOWN không phải PASS yếu. Nó có thể trở thành công việc thử tiếp, hoặc khiến ứng viên chưa đủ điều kiện cho mốc này. FAIL không nhất thiết có nghĩa engine không thể làm được; kết quả có thể chỉ nói cấu hình, plugin hoặc thời gian xử lý hiện có không đáp ứng mốc đã cam kết.

Ví dụ:

| Cổng | Điều kiện | Bằng chứng phù hợp | Bằng chứng không đủ |
| --- | --- | --- | --- |
| Bản xuất | Chạy vòng chơi từ đầu tới chơi lại ở đích đã chọn | Bản dựng, log và kết quả các ca thử | Ảnh chụp editor |
| Đầu vào | Hai nhóm điều khiển hoạt động, trả quyền khi mất tiêu điểm | Dấu vết thao tác trong bản xuất | Danh sách hàm Input của engine |
| Quy trình nhóm | Máy của người tích hợp mở và xuất lại được project | Hai lần làm lại từ nguồn đã lưu | Chỉ máy của người tạo chạy được |
| Phụ thuộc | SDK thiết yếu hoạt động trong bản xuất | Ca tích hợp trên đúng đích | Plugin có trong kho tài nguyên |
| Điều kiện sử dụng | Người phụ trách đã xác nhận cách sử dụng dự định | Bản ghi kiểm tra gắn với phiên bản/nguồn điều khoản | “Nghe nói engine miễn phí” |

Cổng cuối là việc xác nhận trách nhiệm và nguồn thông tin, không phải chương trình tự đưa ra kết luận pháp lý. Không chép một mức phí hoặc điều khoản từ bài cũ vào dự toán mà không kiểm tra lại nguồn chính thức.

### 3.2. Hiệu năng phải có bối cảnh

Bảng yêu cầu hệ thống của engine là điểm khởi đầu, không phải bảo đảm cho mọi scene. Tài liệu Godot phân biệt editor với dự án xuất và lưu ý chi phí thay đổi theo phạm vi, renderer, độ phân giải, thiết lập đồ họa cùng các chương trình khác đang chạy. [Godot: System requirements](https://docs.godotengine.org/en/stable/about/system_requirements.html)

Khi viết “đạt 40 FPS”, hãy hỏi:

- Độ phân giải và chất lượng nào?
- Có bao nhiêu đối tượng hoạt động, loại hiệu ứng nào?
- Bản debug, development hay cấu hình dự kiến đưa cho người thử?
- Khởi động lần đầu hay sau khi cache đã nóng?
- Số đo bao gồm giai đoạn nào và trong bao lâu?
- Có giật dài, mất input hoặc âm thanh lỗi dù FPS trung bình đẹp không?

Với một mục tiêu tương đương 40 khung hình/giây, ngân sách thời gian của một khung là `1000 / 40 = 25 ms`. Nhưng p95 frame time không phải “FPS tối thiểu” và không mô tả toàn bộ trải nghiệm. Nó chỉ là một đại lượng được chọn; vẫn cần ghi số lần khựng dài và ca làm người chơi mất thông tin hoặc quyền điều khiển.

Các lần đo nên dùng cùng công việc đại diện và quy trình, không nhất thiết dùng mọi thiết lập có tên giống nhau. Một shader, một mức nén hoặc một chế độ ánh sáng có thể không có nghĩa tương đương giữa hai engine. Ghi rõ sự khác biệt và điều nó làm thay đổi ở nguyên mẫu.

### 3.3. Không bỏ cổng chỉ vì phương án đứng đầu bảng điểm

Giả sử ứng viên B đạt 4,7/5 về workflow nhưng chưa xác minh chức năng lưu theo yêu cầu. Nếu lưu là điều kiện bắt buộc, B chưa đủ điều kiện dù ứng viên A chỉ đạt 3,6/5. Nhóm có thể:

- Dành một khoảng thử nhỏ để giải quyết UNKNOWN.
- Chọn A cho mốc hiện tại và ghi lý do.
- Đổi phạm vi để bỏ yêu cầu lưu, nếu điều đó vẫn đáp ứng câu hỏi nguyên mẫu và được quyết định rõ.

Không thực hiện lựa chọn thứ ba bằng cách tự quên yêu cầu trong bảng tổng hợp.

## 4. Chấm điểm để nhìn đánh đổi, không để tạo sự chắc chắn giả

### 4.1. Thang điểm phải có ý nghĩa trước khi điền số

Một thang 1–5 có thể dùng như sau:

| Điểm | Ý nghĩa trong phạm vi phép thử |
| --- | --- |
| 1 | Có thể làm nhưng cần đường vòng lớn, vượt công sức chấp nhận cho tiêu chí này |
| 2 | Có đường làm được, còn nhiều thao tác thủ công hoặc kiến thức chưa có |
| 3 | Đáp ứng quy trình cơ bản, chi phí lặp lại chấp nhận được |
| 4 | Thuận lợi cho nhóm trong ca đã thử, ít bước ngoài quy trình chính |
| 5 | Rất phù hợp với ca đã thử, có kết quả lặp lại và dễ bàn giao |

Điểm 5 không có nghĩa hoàn hảo hay tốt nhất trên thị trường. Nó chỉ là đánh giá của nhóm đối với tiêu chí đã định trong bối cảnh cụ thể. Nếu không có dữ kiện, dùng trạng thái thiếu bằng chứng chứ không tự điền 3 cho tiện.

### 4.2. Giữ số đo bên cạnh điểm đánh giá

Một tiêu chí “vòng lặp chỉnh sửa” có thể bao gồm thời gian import, biên dịch, chạy lại và tìm đúng lỗi. Đừng chỉ ghi 4 điểm. Giữ cả:

```text
Thao tác: đổi tốc độ nhân vật, chạy lại đúng màn, đối chiếu kết quả.
Điều kiện: project và máy trong hồ sơ thử; chạy ba lần sau lần mở đầu.
Dữ kiện: thời gian từng lần; các bước thủ công; lỗi đã gặp.
Chuyển thành điểm: quy tắc trong rubric, người đánh giá và lý do.
```

“Nhóm biết C#” không chứng minh nhóm đã biết toàn bộ workflow Unity; “đọc được GDScript” không chứng minh người dựng cảnh đã dùng được công cụ. Bài thử bàn giao cần có người thứ hai làm lại một thay đổi nhỏ, không chỉ người thành thạo nhất trình diễn.

### 4.3. Trọng số thể hiện ưu tiên, không phải chân lý

Điểm tổng chuẩn hóa theo phần trăm:

`Điểm tổng = tổng(trọng số × điểm) / 100`

Chỉ áp dụng cho ứng viên đã qua tất cả cổng bắt buộc và có bằng chứng cho từng tiêu chí. Trọng số cộng thành 100. Không trộn điểm 1–5 với mili giây, dung lượng hoặc tiền vào cùng phép cộng.

Nếu A = 3,75 và B = 3,60, đừng kết luận A “tốt hơn 4,17%” trong thực tế. Các mức 1–5 là thang đánh giá có thứ tự; độ chính xác hai chữ số là tiện tính toán, không phải độ chính xác của sự phù hợp. Sự chênh nhỏ cần được nhìn cùng dữ kiện, rủi ro và phân tích độ nhạy.

Một cách kiểm tra độ nhạy:

1. Giữ nguyên điểm, đổi trọng số theo một ưu tiên hợp lý khác.
2. Xem ứng viên đứng đầu có đổi không.
3. Nếu đổi, ghi quyết định phụ thuộc mạnh vào ưu tiên nào.
4. Nếu dữ kiện yếu ở tiêu chí đó, thử thêm trước khi cam kết sâu.

Không chỉnh trọng số nhiều lần cho tới khi phương án yêu thích thắng rồi mới gọi đó là đánh giá khách quan.

## 5. Thiết kế phép thử engine có giới hạn

### 5.1. Chọn lát cắt mang rủi ro thật

Một phép thử chỉ có hình vuông di chuyển có thể quá nhẹ nếu dự án cần import animation, nhiều UI, lưu trạng thái và xuất lên điện thoại. Ngược lại, dựng cả game để chọn engine quá tốn công và làm nhóm ngại đổi vì đã đầu tư quá nhiều.

Lát cắt phù hợp thường có:

- Một tương tác cốt lõi với thắng, thua hoặc hoàn tất rõ.
- Một mẫu tài nguyên thật của dự án, dù chưa phải toàn bộ bộ asset.
- Một ranh giới có nguy cơ: âm thanh, lưu dữ liệu, plugin, mạng hoặc điều khiển.
- Đúng cách đưa bản dựng tới người thử.
- Một sửa đổi và một lần làm lại từ nguồn để đo khả năng lặp lại.

Nếu câu hỏi là “engine có đáp ứng vật lý của ý tưởng không?”, dùng tình huống vật lý đại diện, không mất thời gian dựng menu đẹp. Nếu câu hỏi là “artist có bàn giao scene được không?”, phải thử đúng đường artist nhập và sửa nội dung.

### 5.2. Chốt ngân sách và tiêu chí kết thúc

Trước khi thử, viết:

```text
Giả thuyết: cấu hình A có thể xuất vòng chơi cho nhóm người thử đã chọn.
Ngân sách: tối đa 6 giờ-người cho lần thử ban đầu.
Điều kiện đạt: các ca G1–G4 đạt, lấy được log, người thứ hai làm lại được.
Nếu chưa biết: dành tối đa 2 giờ-người cho đúng vấn đề bị chặn.
Nếu vượt: ghi kết quả chưa đủ điều kiện của mốc này; không âm thầm làm thêm.
```

Kết thúc phép thử không có nghĩa ngừng học engine mãi mãi. Nó bảo vệ thời gian làm nguyên mẫu. Một ứng viên có thể rất phù hợp về dài hạn nhưng cần thời gian nghiên cứu mà mốc hiện tại không có.

### 5.3. Ghi nhận các loại bằng chứng riêng

- **DOC:** nguồn chính thức nói về khả năng hoặc giới hạn.
- **TEST:** nhóm chạy ca thử và giữ bản dựng/log.
- **ESTIMATE:** dự toán cần xác minh bằng thực tế.
- **ASSUMPTION:** giả định dùng để tạm lập kế hoạch.

Một dòng có thể cần cả DOC và TEST. Chẳng hạn tài liệu nói nền tảng được hỗ trợ, còn test chứng minh cấu hình cụ thể đáp ứng nguyên mẫu. Không đánh tráo một test đã đạt trên máy M1 thành kết quả trên toàn bộ các thiết bị mà engine có thể xuất.

## 6. Sản phẩm mẫu: hồ sơ lựa chọn cho “Hai đèn, một cổng”

### 6.1. Đầu bài và phạm vi

Đây là tình huống học tập hoàn toàn giả định. Một nhóm hai người cần nguyên mẫu 2D giải đố hợp tác cùng bàn phím. Hai nhân vật giữ hai công tắc để mở cổng, sau đó cùng đi qua cổng. Mục tiêu là kiểm chứng việc người chơi hiểu sự phối hợp vị trí, không phải chất lượng đồ họa hoặc dịch vụ trực tuyến.

- Một phòng, hai nhân vật, hai công tắc, một cổng.
- Hai trạng thái phiên chính: đang chơi và hoàn tất; thao tác bắt đầu lại tạo phiên mới.
- Một nhóm phím cho mỗi người; không cần máy chủ hoặc tài khoản.
- Không có mua hàng, chat, ghép trận hoặc lưu lâu dài ở mốc này.
- Người thử mở liên kết HTTPS trên máy tính, không cài editor.
- Tổng năng lực mốc: 72 giờ-người. Dành 16 giờ-người cho đánh giá công cụ và bàn giao, còn 56 giờ-người cho phần nguyên mẫu tiếp theo.

Ngân sách đánh giá: 6 giờ-người cho cấu hình A, 6 cho B, 4 cho tổng hợp và thử lại rủi ro. Nếu nhóm muốn thử thêm C thì phải đổi ngân sách hoặc bớt việc, không coi thời gian thử C là miễn phí.

Hai ứng viên chính là cấu hình Godot/GDScript và cấu hình Unity/C#. Nhóm phải điền phiên bản/patch và thành phần xuất thực dùng khi làm phép thử. Các nhãn `A-demo` và `B-demo` trong dữ liệu bên dưới chỉ là **mã bộ hồ sơ giả định**, không phải phiên bản sản phẩm thật.

Ứng viên C là một phương án dự phòng chưa có bản xuất đúng đích. UNKNOWN của C không chứng minh engine đó không hỗ trợ nền tảng; nó nói nhóm chưa có bằng chứng phù hợp cho mốc hiện tại.

### 6.2. Các cổng và công việc đại diện

| Cổng | Quy ước đạt trong bài mẫu |
| --- | --- |
| `export` | Người thử mở bản Web từ host thử, hoàn tất vòng chơi và bắt đầu lại được |
| `input` | Hai người điều khiển độc lập; chuyển tiêu điểm rồi trở lại không để nhân vật kẹt phím |
| `audio` | Tắt âm không làm mất thông tin cổng đã mở; lỗi kích hoạt âm không chặn luật |
| `rebuild` | Người thứ hai từ nguồn đã lưu tạo lại được bản chạy tương đương |
| `usage` | Người phụ trách xác nhận điều kiện sử dụng của engine/phụ thuộc cho phạm vi thử |

Ngưỡng kỹ thuật bổ sung của riêng bài mẫu:

- Dữ liệu truyền khi mở mới không quá **12 MiB** trong điều kiện đo đã ghi.
- Thời gian tới lúc có thể điều khiển không quá **8 giây** trong cùng kịch bản tải lạnh.
- p95 frame time không quá **25 ms** trong đoạn chơi đại diện 60 giây.

Đây không phải ngưỡng phổ quát của game Web. Cần ghi thiết bị, phiên bản trình duyệt, điều kiện mạng, cấu hình build, cách tính thời gian và số lần đo. Một kết quả cache nóng không được điền vào cột tải lạnh. Cảnh kiểm tra có tối đa 180 đối tượng trình bày để đại diện kế hoạch mỹ thuật; nó không phải bài so sánh mọi cách xử lý 180 đối tượng.

### 6.3. Bản ghi kết quả minh họa

Toàn bộ giá trị sau là fixture mô phỏng, **chưa từng được đo trên engine trong bài học**:

| Dữ kiện | A-demo | B-demo | C-demo |
| --- | ---: | ---: | ---: |
| Dung lượng truyền mới | 9 MiB | 11 MiB | Chưa có |
| Tới lúc điều khiển | 5,8 s | 7,1 s | Chưa có |
| p95 frame time | 18 ms | 21 ms | Chưa có |
| Năm cổng bắt buộc | PASS cả năm | PASS cả năm | `export` UNKNOWN; bốn cổng khác PASS |
| Lặp lại chỉnh sửa | 4 | 3 | 5 |
| Năng lực nhóm | 3 | 4 | 5 |
| Workflow tài nguyên | 4 | 4 | 5 |
| Quan sát và tìm lỗi | 4 | 4 | 5 |
| Khả năng chuyển/thoát phụ thuộc | 4 | 3 | 5 |

Bảng không nói A nhẹ hơn B trong mọi tình huống. Nó mô tả kết quả giả định của **hai cấu hình và một nguyên mẫu**. Điểm C cao không giúp C qua cổng thiếu bằng chứng.

Trọng số mốc hiện tại: lặp lại 30, năng lực nhóm 25, workflow 20, quan sát 15, đường thoát 10. Khi đó A = 3,75; B = 3,60. Nếu ưu tiên năng lực nhóm tăng lên 40, lặp lại giảm còn 15 và các trọng số khác giữ nguyên, A = 3,60; B = 3,75. Như vậy lựa chọn nhạy với việc nhóm ưu tiên học công cụ mới hay tận dụng kỹ năng đã có.

### 6.4. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Mốc nguyên mẫu và người thử"] --> B["Yêu cầu bắt buộc và ngân sách"]
    B --> C["Chọn cấu hình ứng viên cụ thể"]
    C --> D["Thử lát cắt và bản xuất"]
    D --> E{"Đủ bằng chứng cho mọi cổng?"}
    E -->|Chưa biết| F["Thử bổ sung trong ngân sách"]
    F --> D
    E -->|Không đạt| G["Ghi lý do chưa đủ điều kiện"]
    E -->|Đạt| H["So sánh điểm và rủi ro còn lại"]
    H --> I["Kiểm tra độ nhạy và bàn giao"]
    I --> J["Chốt có điều kiện cho mốc hiện tại"]
    J --> K["Theo dõi điều kiện cần xem xét lại"]
```

### 6.5. Chương trình kiểm tra hồ sơ hoàn chỉnh

Lưu khối mã thành `engine-decision.mjs` và chạy `node engine-decision.mjs`. Chương trình không cần thư viện ngoài. Nó không gọi engine, không truy cập mạng, không tạo tệp và không xác nhận nội dung bằng chứng; các mã bằng chứng chỉ dùng để bảo đảm hồ sơ không bỏ trống nguồn dữ kiện.

Chương trình giữ ba kết quả riêng: `ELIGIBLE`, `REJECTED` và `PENDING`. Không dùng điểm 0 để trộn một cổng chưa biết với một tiêu chí đánh đổi yếu.

```javascript
import assert from "node:assert/strict";

const gateNames = ["export", "input", "audio", "rebuild", "usage"];
const criterionNames = ["iteration", "team", "workflow", "observability", "exit"];
const states = new Set(["PASS", "FAIL", "UNKNOWN"]);

const limits = Object.freeze({
  transferMiB: 12,
  readySeconds: 8,
  p95FrameMs: 25
});

const weights = Object.freeze({
  iteration: 30,
  team: 25,
  workflow: 20,
  observability: 15,
  exit: 10
});

function exactKeys(object, expected, label) {
  assert.ok(object && typeof object === "object" && !Array.isArray(object), label);
  assert.deepEqual(Object.keys(object).sort(), [...expected].sort(), label);
}

function validateWeights(value) {
  exactKeys(value, criterionNames, "weights keys");
  for (const number of Object.values(value)) {
    assert.ok(Number.isInteger(number) && number >= 0, "invalid weight");
  }
  assert.equal(Object.values(value).reduce((sum, n) => sum + n, 0), 100);
}

function requireId(value, label) {
  assert.ok(typeof value === "string" && value.trim().length > 0, label);
}

function validateCandidate(candidate) {
  requireId(candidate.id, "candidate id");
  requireId(candidate.bundleId, "configuration bundle id");
  exactKeys(candidate.gates, gateNames, "gate keys");
  for (const [name, gate] of Object.entries(candidate.gates)) {
    assert.ok(states.has(gate.state), `invalid gate state: ${name}`);
    if (gate.state !== "UNKNOWN") {
      requireId(gate.evidenceId, `evidence required: ${name}`);
    }
  }
  exactKeys(candidate.metrics, Object.keys(limits), "metric keys");
  for (const [name, value] of Object.entries(candidate.metrics)) {
    assert.ok(value === null || (Number.isFinite(value) && value >= 0), name);
  }
  exactKeys(candidate.scores, criterionNames, "score keys");
  for (const [name, score] of Object.entries(candidate.scores)) {
    assert.ok(Number.isInteger(score.value) && score.value >= 1 && score.value <= 5);
    requireId(score.evidenceId, `score evidence required: ${name}`);
  }
}

function evaluate(candidate, selectedWeights) {
  validateCandidate(candidate);
  validateWeights(selectedWeights);
  const failed = [];
  const unknown = [];

  for (const [name, gate] of Object.entries(candidate.gates)) {
    if (gate.state === "FAIL") failed.push(`gate:${name}`);
    if (gate.state === "UNKNOWN") unknown.push(`gate:${name}`);
  }
  for (const [name, limit] of Object.entries(limits)) {
    const value = candidate.metrics[name];
    if (value === null) unknown.push(`metric:${name}`);
    else if (value > limit) failed.push(`metric:${name}`);
  }

  const status = failed.length > 0 ? "REJECTED"
    : unknown.length > 0 ? "PENDING" : "ELIGIBLE";
  const score = status === "ELIGIBLE"
    ? criterionNames.reduce((sum, key) =>
        sum + selectedWeights[key] * candidate.scores[key].value, 0) / 100
    : null;
  return { id: candidate.id, bundleId: candidate.bundleId, status, failed, unknown, score };
}

function decide(candidates, selectedWeights) {
  assert.ok(Array.isArray(candidates) && candidates.length > 0);
  const ids = candidates.map(candidate => candidate.id);
  assert.equal(new Set(ids).size, ids.length, "duplicate candidate id");
  const results = candidates.map(candidate => evaluate(candidate, selectedWeights));
  const eligible = results.filter(result => result.status === "ELIGIBLE");
  if (eligible.length === 0) return { winner: null, tied: [], results };
  const best = Math.max(...eligible.map(result => result.score));
  const tied = eligible.filter(result => Math.abs(result.score - best) < 1e-9)
    .map(result => result.id).sort();
  return { winner: tied.length === 1 ? tied[0] : null, tied, results };
}

function makeCandidate(id, values, metrics, unknownExport = false) {
  const gates = Object.fromEntries(gateNames.map(name => [name, {
    state: name === "export" && unknownExport ? "UNKNOWN" : "PASS",
    evidenceId: name === "export" && unknownExport ? "" : `SIM-${id}-${name}`
  }]));
  const scores = Object.fromEntries(criterionNames.map((name, index) => [name, {
    value: values[index], evidenceId: `SIM-${id}-rubric-${name}`
  }]));
  return { id, bundleId: `${id}-demo`, gates, metrics, scores };
}

const candidates = [
  makeCandidate("A", [4, 3, 4, 4, 4], {
    transferMiB: 9, readySeconds: 5.8, p95FrameMs: 18
  }),
  makeCandidate("B", [3, 4, 4, 4, 3], {
    transferMiB: 11, readySeconds: 7.1, p95FrameMs: 21
  }),
  makeCandidate("C", [5, 5, 5, 5, 5], {
    transferMiB: null, readySeconds: null, p95FrameMs: null
  }, true)
];

const baseline = decide(candidates, weights);
assert.equal(baseline.winner, "A");
assert.equal(baseline.results.find(result => result.id === "A").score, 3.75);
assert.equal(baseline.results.find(result => result.id === "B").score, 3.6);
assert.equal(baseline.results.find(result => result.id === "C").status, "PENDING");
assert.equal(baseline.results.find(result => result.id === "C").score, null);

const teamFirst = { iteration: 15, team: 40, workflow: 20, observability: 15, exit: 10 };
const sensitivity = decide(candidates, teamFirst);
assert.equal(sensitivity.winner, "B");

const blockedA = structuredClone(candidates[0]);
blockedA.gates.export = { state: "FAIL", evidenceId: "SIM-A-export-failed" };
assert.equal(decide([blockedA, candidates[1]], weights).winner, "B");

const missingEvidence = structuredClone(candidates[0]);
missingEvidence.gates.export.evidenceId = "";
assert.throws(() => evaluate(missingEvidence, weights));

const equalA = structuredClone(candidates[0]);
equalA.id = "A2";
equalA.bundleId = "A2-demo";
assert.equal(decide([candidates[0], equalA], weights).winner, null);
assert.deepEqual(decide([candidates[0], equalA], weights).tied, ["A", "A2"]);
assert.equal(decide([candidates[2]], weights).winner, null);
assert.throws(() => decide([candidates[0], candidates[0]], weights));
assert.throws(() => decide(candidates, { ...weights, iteration: 31 }));

console.log(JSON.stringify({
  kind: "SIMULATION_ONLY",
  baseline,
  sensitivityWinner: sensitivity.winner,
  checks: "PASS"
}, null, 2));
```

Phần đầu ra quan trọng:

```text
kind: SIMULATION_ONLY
baseline.winner: A
A: ELIGIBLE, score 3.75
B: ELIGIBLE, score 3.6
C: PENDING, score null
sensitivityWinner: B
checks: PASS
```

Một hồ sơ sai cấu trúc bị assertion chặn thay vì được đưa vào bảng xếp hạng. Một ứng viên không đạt ngưỡng bị loại khỏi chấm điểm. Nếu hai ứng viên bằng điểm, `winner` là `null` và trường `tied` ghi cả hai; thứ tự khai báo không quyết định người thắng. Nhóm phải dùng lý do phụ đã chốt hoặc thử thêm, không để chương trình chọn thay bằng một thứ tự ngẫu nhiên.

### 6.6. Diễn giải quyết định và xử lý ngoại lệ

Với dữ liệu mô phỏng, **chọn A làm phương án của mốc hiện tại theo bộ trọng số ban đầu**. Đây là cách diễn giải hồ sơ, không phải lời khuyên mặc định “mọi nhóm nên chọn Godot”. Quyết định thật vẫn phải chờ nhóm thực hiện phép thử và điền bằng chứng thật.

Bốn lý do thiết kế quy trình:

1. **Cổng đi trước điểm:** C có điểm mềm cao nhưng chưa có đường xuất đúng đích đã xác minh, nên không lấy tổng điểm để che UNKNOWN.
2. **Bản dựng đi trước cảm giác về editor:** công việc đại diện bao gồm host thử và người thử, tránh việc chọn vì thao tác trong editor trơn tru nhưng không gửi được bản chơi.
3. **Năng lực nhóm là chi phí của mốc:** B được điểm năng lực cao hơn trong fixture. A chỉ đứng đầu khi lợi ích lặp lại và đường thoát được ưu tiên đủ lớn; việc học một công cụ mới không tự miễn công sức.
4. **Độ nhạy được giữ trong kết luận:** đổi ưu tiên hợp lý làm B đứng đầu. Chênh lệch nhỏ không phải giấy phép cam kết nhiều năm mà không đánh giá lại.

Các nhánh xử lý:

- **A thiếu một cổng sau thử lại:** tạm mất tư cách đủ điều kiện, không tiếp tục dùng điểm cũ. Xác minh lại B trước khi chuyển; không giả định dữ kiện của B vẫn còn đúng sau khi đổi yêu cầu.
- **C hoàn thành phép thử muộn:** bổ sung kết quả vào cùng rubric và cùng ngưỡng. Không cần đổi engine ngay chỉ vì C có nhiều tính năng; tính thêm chi phí chuyển và lợi ích đối với mốc còn lại.
- **Không ứng viên nào đạt:** không chọn ứng viên “ít tệ nhất” bằng điểm. Đổi phạm vi, đích hoặc lịch qua một quyết định có trách nhiệm, rồi chạy lại cổng liên quan.
- **Chỉ đạt trên máy phát triển:** giữ UNKNOWN đối với môi trường người thử. Không đóng cổng `export` bằng kết quả khác môi trường đã chốt.
- **Đổi sang hai thiết bị qua mạng:** đó là thay đổi quan trọng. Phép thử mới phải bao gồm kết nối, quyền sở hữu trạng thái, mất kết nối và bản xuất ở cả hai phía. Không dùng quyết định cùng bàn phím làm bằng chứng cho online multiplayer.

### 6.7. Phiếu chốt quyết định có thể bàn giao

```text
Quyết định: dùng cấu hình A cho mốc nguyên mẫu “Hai đèn, một cổng”.
Trạng thái của phiếu trong bài: minh họa; dữ liệu thử là fixture mô phỏng.
Phạm vi: 2D, cùng bàn phím, Web máy tính, một phòng; không có online.
Căn cứ: mọi cổng bắt buộc đạt trong fixture; A đứng đầu theo trọng số đã chốt.
Đánh đổi: cần học thêm workflow/ngôn ngữ; B thuận lợi hơn khi ưu tiên năng lực nhóm.
Chưa chứng minh: điện thoại, gamepad, mạng, cửa hàng và quy mô nội dung lớn hơn.
Điều kiện xem lại: đổi đích, thêm SDK bắt buộc, đổi renderer hoặc không giữ được ngân sách.
Người chịu trách nhiệm: vai trò kỹ thuật và vai trò phát hành của nhóm.
Bằng chứng thật cần điền: phiên bản, bản dựng, hash/nhãn nguồn, log và ca thử.
```

Phiếu thật phải có người chịu trách nhiệm cụ thể thay cho các vai trò mẫu. Không cần ghi mọi thứ vào một spreadsheet lớn; cần liên kết được quyết định, bằng chứng và bản dựng. Nếu một người mới không tái lập được kết quả, hồ sơ chưa hoàn tất việc bàn giao dù điểm đã tính đúng.

## 7. Giữ chi phí chuyển đổi ở mức có thể kiểm soát

Chọn có điều kiện không có nghĩa liên tục đổi engine. Thay công cụ gây chi phí thật: viết lại glue code, nhập lại tài nguyên, kiểm tra vật lý/animation, sửa shader, quy trình build và kiến thức của nhóm. Cần phân biệt hai hành động:

- **Giữ đường thoát:** lưu asset nguồn, dữ liệu luật có cấu trúc, lịch sử quyết định, ca kiểm thử và những định dạng trung lập phù hợp.
- **Xây trừu tượng cho mọi engine:** viết nhiều lớp thích nghi trước khi có nhu cầu, làm chậm nguyên mẫu mà chưa tạo bằng chứng.

Ở mốc đầu, có thể tách luật và dữ liệu khỏi chi tiết trình bày khi điều đó đơn giản hóa kiểm tra. Không cần tự xây một engine chung để tránh phụ thuộc engine. Một vòng chơi nhỏ được kiểm tra rõ thường có giá trị hơn một kiến trúc “chuyển được mọi nơi” nhưng chưa có người chơi thử.

Một điều kiện đổi công cụ tốt:

> Bản xuất trên thiết bị tối thiểu không đáp ứng yêu cầu bắt buộc, nhóm đã tái lập và thử phương án xử lý trong ngân sách, còn phương án B có bằng chứng đạt cùng yêu cầu với chi phí chuyển đã ước lượng.

Một điều kiện yếu:

> Có người vừa đăng video dùng Engine B làm cảnh đẹp hơn cảnh hiện tại.

Giữ phần đã đầu tư trong tính toán nhưng không để chi phí đã mất buộc nhóm tiếp tục một đường không đáp ứng mốc. Quyết định từ hiện tại trở đi phải so sánh chi phí còn lại, rủi ro và lợi ích thực, không giả vờ rằng chuyển engine sẽ thu hồi được mọi công sức cũ.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hệ quả | Cách sửa |
| --- | --- | --- |
| Engine của game nổi tiếng chắc phù hợp dự án nhỏ | Sao chép cả chi phí vận hành và quy trình không cần thiết | Lấy hành động, đích và năng lực của dự án mình làm đầu vào |
| Có hỗ trợ một nền tảng nghĩa là mọi plugin đều hỗ trợ | Phụ thuộc thiết yếu lỗi khi xuất, phát hiện quá muộn | Thử đường tích hợp đúng phiên bản trong bản xuất sớm |
| Editor chạy mượt nghĩa là player chạy mượt | Bỏ qua môi trường trình duyệt, nạp tài nguyên, cấu hình build | Đo bản gửi người thử trên thiết bị và điều kiện đã định |
| UNKNOWN được chấm thành trung bình | Ứng viên chưa xác minh vượt ứng viên có bằng chứng | Giữ UNKNOWN riêng, đặt phép thử và hạn ngân sách |
| Điểm tổng cao bù được cổng FAIL | Chọn phương án không thể giao bản đúng yêu cầu | Loại khỏi chấm điểm tới khi có bằng chứng đạt cổng |
| Mọi chi phí đều là giá mua engine | Không tính học, plugin, build, máy thử và bảo trì | Dự toán cả tiền, công sức, thời gian và các điều kiện sử dụng |
| Một lần xuất thành công là quy trình ổn định | Chỉ máy của tác giả chạy được, thiếu thành phần khi bàn giao | Người thứ hai làm lại từ nguồn, ghi đầy đủ phiên bản/phụ thuộc |
| Phải biết hết engine rồi mới chọn | Mất nhiều tuần học tính năng không liên quan | Thử lát cắt mang rủi ro thật trong ngân sách đã chốt |

## Bài thực hành

### Bài 1. Phân loại yêu cầu trước khi chấm điểm

Một nhóm có 48 giờ-người cho nguyên mẫu game sắp xếp đồ vật 2D. Người thử chỉ dùng máy tính ở phòng học; họ không được cài phần mềm. Nhóm cần gửi liên kết, dùng chuột, tắt âm vẫn hiểu hoàn tất; không cần tài khoản. Một thành viên muốn thêm bản Android và bảng xếp hạng vì “engine làm được”.

Hãy tạo ba danh sách: điều kiện bắt buộc, tiêu chí đánh đổi, ngoài mốc. Đề xuất một lát cắt và một bằng chứng cần giữ cho mỗi điều kiện bắt buộc. Không tự thêm yêu cầu điện thoại vào mốc đã cho.

### Bài 2. Tính điểm nhưng không vượt cổng

Dùng tiêu chí theo thứ tự `iteration, team, workflow, observability, exit`, với trọng số lần lượt `30, 25, 20, 15, 10`. Ba ngưỡng của phép thử này là truyền mới không quá 12 MiB, tải lạnh không quá 8 giây và p95 frame time không quá 25 ms. Mọi số liệu dưới đây là dữ kiện giả định được đo cùng quy trình, không phải benchmark engine.

- D có điểm `[5, 3, 3, 4, 3]`, mọi cổng PASS, các chỉ số kỹ thuật trong ngưỡng.
- E có điểm `[4, 4, 4, 4, 4]`, cổng `rebuild` UNKNOWN và bốn cổng còn lại PASS; các chỉ số kỹ thuật trong ngưỡng.
- F có điểm `[3, 5, 4, 3, 4]`, mọi cổng PASS, truyền mới 10 MiB, p95 frame time 22 ms, nhưng tải lạnh mất 8,4 giây.

Tính điểm của ứng viên đủ điều kiện. Nêu trạng thái và việc cần làm tiếp của E, F. Sau đó giả sử yêu cầu tải lạnh được đổi công khai thành 9 giây vì điều kiện phòng thử thay đổi: phải đánh giá lại những gì và ứng viên nào đứng đầu?

### Bài 3. Thiết kế phép thử cho một phụ thuộc chưa biết

Nhóm dự định dùng plugin gamepad P trong engine đã chọn. P chạy trong editor trên máy người lập trình nhưng chưa thử bản Web. Hai người phải chơi bằng hai gamepad cùng loại; rút một tay cầm phải đưa đúng người về trạng thái chờ, không điều khiển nhầm người còn lại. Có 4 giờ-người để giảm rủi ro.

Viết một phiếu thử gồm câu hỏi, cấu hình phải ghi, bốn ca thử, điều kiện đạt và cách xử lý nếu vẫn UNKNOWN khi hết ngân sách. Không kết luận plugin đạt chỉ vì tài liệu liệt kê Web.

### Bài 4. Xem lại bằng chứng sau khi đổi cấu hình

Một nhóm còn **12 giờ-người** trước buổi thử nguyên mẫu Web trên máy tính. Nhóm đã giữ riêng **3 giờ-người** cho nội dung còn thiếu và **2 giờ-người** dự phòng, không được dùng hai khoản này để hợp thức hóa lựa chọn engine. Các ước lượng trong bài là giả định để lập kế hoạch, chưa phải cam kết việc thử chắc chắn sẽ đạt.

| Phương án | Bằng chứng hiện có | Công việc còn phải làm |
| --- | --- | --- |
| A | Các test đạt thuộc `A-v1/P1`. Nhóm vừa đổi sang `A-v2/P2`, chưa chạy lại đường xuất, input, âm thanh hoặc rebuild. Người phụ trách đã xác nhận điều kiện sử dụng của đúng cấu hình mới. | 1 giờ thích nghi; 3 giờ xuất/chạy lại cổng export, input và audio trên môi trường đích, gồm đo lại ba ngưỡng kỹ thuật; 2 giờ cho người thứ hai rebuild và bàn giao. Tổng 6 giờ. |
| B | Bộ hồ sơ `B-v1` còn đúng phiên bản, môi trường, plugin và yêu cầu của mốc; năm cổng cùng ba ngưỡng kỹ thuật đều đã có bằng chứng đạt. | Chuyển phần game còn lại sang B mất 8 giờ, hồi quy bản đã tích hợp mất 2 giờ. Tổng 10 giờ. |

Hãy nộp: (a) trạng thái bằng chứng của A và B hiện tại; (b) ngân sách thực có cho lựa chọn và số giờ còn dư của từng phương án; (c) kế hoạch có điều kiện nếu thử A; (d) cách xử lý nếu A vẫn chưa xuất được sau 6 giờ. Nêu tối thiểu bốn trường phải có trong bản ghi bằng chứng mới. Không biến ước lượng 6 giờ thành PASS và không coi bộ hồ sơ engine B đã đạt là bằng chứng phần game vừa chuyển đã qua hồi quy.

<details>
<summary>Gợi ý đối chiếu Bài thực hành 1–4</summary>

**Bài 1.** Một đáp án hợp lý:

- Bắt buộc: bản mở bằng liên kết trên máy tính phòng học không cần cài; chuột tương tác đúng; tắt âm vẫn nhận biết hoàn tất; không yêu cầu tài khoản để chơi. Nếu nhóm có ngưỡng tải/hiệu năng cụ thể thì cần chốt trước khi đo, không tự lấy ngưỡng 8 giây của bài mẫu.
- Đánh đổi: công sức dựng tương tác kéo–thả, vòng lặp sửa, khả năng import hình, cách tìm lỗi và người thứ hai làm lại bản xuất.
- Ngoài mốc: Android, bảng xếp hạng, tài khoản và trực tuyến nhiều người.
- Lát cắt: ba đồ vật, ba vùng đặt, báo đúng/sai bằng hình/chữ, hoàn tất khi cả ba đúng và có nút chơi lại. Giữ bản dựng trên host thử, dấu vết các lần đặt và hoàn tất, kết quả tắt âm, môi trường trình duyệt và log lỗi. Mỗi kết quả chỉ chứng minh điều đã thử ở phòng học, không nói mọi trình duyệt đều chạy.

**Bài 2.** D đủ điều kiện, điểm `0,30×5 + 0,25×3 + 0,20×3 + 0,15×4 + 0,10×3 = 3,75`. E là PENDING, không có điểm dùng để xếp hạng; cần người thứ hai làm lại quy trình từ nguồn với cấu hình/phụ thuộc đã ghi. F là REJECTED theo cổng hiệu năng hiện tại vì `8,4 > 8`; điểm mềm không cứu được kết quả đó.

Nếu đổi ngưỡng thành 9 giây, ghi lý do, ngày và phạm vi quyết định. Đánh giá lại tất cả ứng viên theo ngưỡng mới và xác nhận cùng định nghĩa tải lạnh/điều kiện mạng; không thay mỗi ô của F mà bỏ dấu vết. Nếu các dữ kiện còn hợp lệ và những cổng khác vẫn PASS, F đủ điều kiện với điểm `0,30×3 + 0,25×5 + 0,20×4 + 0,15×3 + 0,10×4 = 3,80`, đứng trên D. E vẫn PENDING vì việc đổi ngưỡng không tạo bằng chứng rebuild.

**Bài 3.** Câu hỏi là liệu hai gamepad qua P có ánh xạ và xử lý ngắt kết nối đúng trong bản xuất Web hay không. Ghi engine/patch, P/phiên bản, cách cài, cấu hình input, hệ điều hành/trình duyệt, mẫu gamepad và bản dựng. Bốn ca: hai tay cầm điều khiển độc lập; rút tay cầm người 1 khi đang giữ hướng; cắm lại và xác nhận quyền điều khiển đúng; chuyển tiêu điểm ra/vào rồi chơi tiếp mà không kẹt trạng thái.

Điều kiện đạt phải bao gồm đúng người, không phát lệnh còn treo và tái lập trên môi trường đích. Giữ log thiết bị–người chơi–sự kiện và kết quả từng ca. Chia ngân sách cho tích hợp tối thiểu, xuất/chạy và thử lại đúng lỗi; không dùng hết vào cảnh đẹp. Nếu hết 4 giờ-người vẫn chưa có bằng chứng, giữ UNKNOWN và nêu mối chặn. Nhóm có thể thử cơ chế khác, đổi điều khiển hoặc đổi mốc theo quyết định rõ; chưa được chấm PASS cho P.

**Bài 4.** Bảng đối chiếu phải tách **tư cách theo bằng chứng** khỏi **khả năng đưa game vào buổi thử**:

| Mục | A | B |
| --- | --- | --- |
| Bằng chứng cổng hiện tại | `usage` PASS cho cấu hình mới; `export/input/audio/rebuild` UNKNOWN vì test cũ không xác nhận `A-v2/P2` | Năm cổng PASS cho `B-v1` trong phạm vi đã cho |
| Số đo kỹ thuật hiện tại | Chưa có số đo phù hợp với cấu hình mới, không tái dùng số cũ để đóng cổng | Ba số đo đạt và còn áp dụng cho bộ hồ sơ đã thử |
| Ngân sách dành cho công cụ/chuyển đổi | `12 − 3 − 2 = 7` giờ-người | Cùng một khoản 7 giờ-người, không cấp thêm cho ứng viên khác |
| Công việc ước lượng | 6 giờ, còn `7 − 6 = 1` giờ chưa phân bổ ngoài hai khoản đã giữ | 10 giờ, vượt `10 − 7 = 3` giờ |
| Kết luận hiện tại | PENDING, có một kế hoạch thử nằm trong ngân sách; chưa được gọi đạt | Đủ điều kiện theo hồ sơ engine, nhưng kế hoạch chuyển game hiện tại không vừa mốc |

Nếu chọn thử A, chốt điểm dừng và nội dung nghiệm thu trước: dùng 1 giờ thích nghi, 3 giờ xuất/chạy vòng chơi và đo trên đích, 2 giờ để người thứ hai rebuild rồi đối chiếu bản đã tích hợp. Chỉ khi các cổng và số đo đạt mới chuyển A từ PENDING sang đủ điều kiện. Phần 1 giờ dư không tự động mở rộng thử nghiệm; đó là năng lực còn lại chưa phân bổ, không phải bằng chứng.

Bản ghi mới cần ít nhất: mã `A-v2/P2` cùng phiên bản/patch thực; hash hoặc nhãn nguồn và cấu hình build; thiết bị/hệ điều hành/trình duyệt/host; ID ca thử và kết quả; định nghĩa tải lạnh/cách đo cùng số đo; người thực hiện và người rebuild. Liên kết log và bản dựng với các trường này để lần kiểm tra sau không dùng nhầm bản. Không cần suy rằng mọi cổng đều FAIL khi đổi phiên bản: cổng chưa thử là UNKNOWN, còn `usage` có bằng chứng phù hợp vẫn PASS.

Nếu sau 6 giờ vẫn chưa xuất được, ghi đúng kết quả từng cổng: lỗi không đạt đã tái lập là FAIL; thiếu dữ kiện để kết luận là UNKNOWN. Không lấy test `A-v1/P1` thế chỗ. Với khoản còn lại 1 giờ, B cần 10 giờ nên không thể hứa chuyển xong bằng kế hoạch hiện tại. Nhóm phải đưa ra quyết định rõ về giảm phạm vi, đổi buổi thử hoặc cấp thêm năng lực; nếu muốn xét B ngay từ đầu mà vẫn giữ các khoản khác thì cần giải quyết chênh lệch ít nhất 3 giờ. Sau khi đã tốn 6 giờ thử A, phải dự toán lại từ thời điểm đó, không dùng lại con số thiếu 3 giờ như thể chưa tiêu nguồn lực. Một bản B đã tích hợp vẫn cần hồi quy riêng trước buổi thử.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng tên engine nhưng khác renderer, ngôn ngữ hoặc plugin phải được coi là các cấu hình cần xác minh riêng?
2. Một ứng viên có đủ điểm 1–5 cho mọi tiêu chí nhưng cổng `rebuild` UNKNOWN. Có được gán điểm 0 vào cổng rồi xếp hạng chung không? Vì sao?
3. p95 frame time 20 ms trong một đoạn chơi có đủ để khẳng định mọi khung hình đều dưới 25 ms hoặc game không hề khựng không?
4. Bằng chứng DOC và TEST khác nhau ở điều gì? Một trang tài liệu nói engine hỗ trợ Web thay thế được phần nào và không thay thế được phần nào của phép thử dự án?
5. Nếu chỉ đổi một bộ trọng số hợp lý mà phương án đứng đầu thay đổi, kết luận hữu ích cần ghi gì thay vì tuyên bố công cụ thắng tuyệt đối?
6. Vì sao một hồ sơ quyết định nên lưu điều kiện xem xét lại nhưng không buộc nhóm xây lớp trừu tượng dùng cho mọi engine ngay ở nguyên mẫu?

<details>
<summary>Gợi ý đối chiếu Câu hỏi tự kiểm tra 1–6</summary>

1. Các lớp ấy quyết định đường nạp mã/tài nguyên, API và bản xuất thực sự được dùng. Một test của tổ hợp này chỉ xác nhận tổ hợp đó trong môi trường đã thử; tên thương hiệu không nối lại những phần chưa được kiểm tra. Vì vậy cần ghi bộ cấu hình và xác định cổng bị ảnh hưởng khi thay nó.
2. Không. UNKNOWN nói thiếu bằng chứng bắt buộc, còn điểm thấp mô tả một đánh đổi của phương án đã đủ điều kiện. Gộp hai nghĩa làm ứng viên chưa chứng minh khả năng bàn giao vượt lên nhờ điểm mềm; phải giữ PENDING và đặt phép thử rebuild trước khi xếp hạng.
3. Không. p95 không mô tả giá trị lớn nhất và phần đuôi chậm vẫn có thể chứa các lần khựng dài. Cần giữ định nghĩa lấy mẫu, độ dài phiên và xem thêm dấu vết khựng/mất input; không đổi trực tiếp percentile này thành “FPS tối thiểu”.
4. DOC cung cấp phát biểu và giới hạn của nhà cung cấp theo phiên bản; TEST là kết quả nhóm tái lập với project, cấu hình và đích cụ thể. Tài liệu giúp thiết kế phép thử hoặc loại giả định sai, nhưng không chứng minh plugin, host, nội dung và thiết bị của nhóm đã phối hợp đúng. Muốn đóng cổng dự án phải có bằng chứng phù hợp với cổng ấy.
5. Ghi lựa chọn phụ thuộc vào ưu tiên nào, dữ kiện nào yếu và mức cam kết hiện tại. Nếu năng lực nhóm và tốc độ lặp lại đổi thứ tự ưu tiên làm đổi kết quả, nhóm cần chọn ưu tiên cho mốc và có thể thử thêm chỗ thiếu dữ kiện; phép tính không chứng minh một engine hơn mọi engine khác.
6. Điều kiện xem lại giúp nhóm nhận ra khi giả định cũ không còn đúng. Giữ asset nguồn, dữ liệu luật và ca thử là một đường thoát thực tế; xây trước nhiều adapter chưa cần làm mất thời gian mà không trả lời câu hỏi nguyên mẫu. Chỉ thêm ranh giới trừu tượng khi nó phục vụ kiểm tra, trách nhiệm hoặc nhu cầu chuyển đổi có bằng chứng.

</details>

## Checklist nghiệm thu lựa chọn engine

- [ ] Mô tả được hành động người chơi, đích chạy và câu hỏi mà nguyên mẫu cần trả lời.
- [ ] Tách điều kiện bắt buộc, tiêu chí đánh đổi và tính năng ngoài mốc, không đổi loại sau khi biết điểm mà không ghi quyết định.
- [ ] Ghi engine/patch, ngôn ngữ, renderer, plugin/SDK và cấu hình build thành một bộ hồ sơ có định danh.
- [ ] Mỗi cổng PASS hoặc FAIL có bằng chứng đúng bộ cấu hình và môi trường; dữ kiện còn thiếu được giữ UNKNOWN.
- [ ] Lát cắt đi từ nguồn tới bản xuất, hoàn tất/chơi lại và người thử, không chỉ có màn Play trong editor.
- [ ] Ngưỡng kỹ thuật có đơn vị, điều kiện cache/mạng, khoảng đo và thiết bị; không dùng FPS trung bình che lần khựng dài.
- [ ] Chỉ chấm điểm ứng viên đủ điều kiện, giữ rubric/bằng chứng và xác nhận trọng số cộng thành 100.
- [ ] Kiểm tra hòa điểm và độ nhạy; phiếu chốt nêu rõ giả định, đánh đổi và giới hạn kết luận.
- [ ] Ngân sách gồm học công cụ, tích hợp, xuất/thử, rebuild và chi phí chuyển; phần dự phòng không bị tiêu hai lần.
- [ ] Người thứ hai làm lại được từ nguồn; đổi phiên bản hoặc phụ thuộc có kế hoạch xác minh lại các cổng bị ảnh hưởng.
- [ ] Người chịu trách nhiệm xác nhận điều kiện sử dụng đúng nguồn/phiên bản và ghi điều kiện cần mở lại quyết định.

## Ghi nhớ trước khi cam kết sâu

Chọn engine là quyết định trong một bối cảnh có thể thay đổi. Một hồ sơ đáng tin nói được **vì sao phương án đủ điều kiện cho mốc này**, dữ kiện nào chỉ là giả định, đánh đổi nào được chấp nhận và trường hợp nào buộc nhóm xem xét lại. Nó không cần chứng minh một thương hiệu thắng mọi game khác.

Bản thử tốt đi từ nguồn đến người chơi, mang đúng rủi ro và giữ được kết quả để người khác làm lại. Điểm số giúp nhóm nói chuyện rõ hơn; nó không thay thế trách nhiệm xác nhận yêu cầu, thử bản xuất và nhìn nhận điều chưa biết.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được đối chiếu khi soạn bài. Nhánh `stable` hoặc nội dung nhà cung cấp có thể thay đổi; hồ sơ dự án thật cần lưu phiên bản tài liệu/engine đã dùng và kiểm tra lại trước một quyết định phát hành.

- [Godot Engine — Exporting for the Web](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_web.html): tra các điều kiện và giới hạn xuất trình duyệt để thiết kế phép thử theo cấu hình, thay vì suy từ bản desktop.
- [Godot Engine — System requirements](https://docs.godotengine.org/en/stable/about/system_requirements.html): phân biệt yêu cầu của editor với dự án xuất và phạm vi của các cấu hình phần cứng tham khảo; không xem đây là benchmark của nguyên mẫu.
- [Unity — Technical limitations, nhánh 6000.3](https://docs.unity.com/en-us/engine/6000.3/manual/platform-specific/webgl/intro/technical-overview): tra giới hạn API và môi trường bản Web trước khi chọn thư viện hoặc dựa vào hành vi desktop.
- [Epic Games — Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project): đối chiếu đường build/cook/stage/package và lý do cần thử bản phân phối ngoài editor. Quy trình và nền tảng cụ thể cần tra đúng nhánh dự án.
