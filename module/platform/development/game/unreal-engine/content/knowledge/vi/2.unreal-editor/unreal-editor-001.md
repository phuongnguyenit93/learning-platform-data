# Điều hướng viewport và quan sát đối tượng từ nhiều góc nhìn

> **Trọng tâm bài học:** điều hướng Level Editor viewport và chọn nhiều góc nhìn để phân biệt che khuất, chồng hình và sai lệch vị trí của Actor. **Nguyên tắc cốt lõi:** chỉ kết luận sau khi đối chiếu hình chiếu với dữ liệu; điều hướng phải giữ nguyên Transform của đối tượng, không dùng một ảnh đẹp thay cho bằng chứng.

## Mục tiêu học tập

- Di chuyển góc nhìn trong cảnh và quay quanh một đối tượng mà không vô tình đổi Transform của nó.
- Chọn Perspective, Top hoặc góc trực giao bên cạnh theo câu hỏi đang cần trả lời.
- Phân biệt thay đổi góc nhìn, thay đổi cách hiển thị và chỉnh sửa đối tượng.
- Tính khoảng hở theo Z khi các điều kiện về kích thước, pivot và Rotation đã được xác nhận.
- Lập một báo cáo quan sát có số liệu, giải thích được điểm nào đã xác nhận và điểm nào vẫn cần kiểm thử khác.

## 1. Bối cảnh và chuẩn bị

Khi dựng một khu vườn thu thập vật phẩm, một bệ trưng bày có thể trông sát mặt đất từ phía trước nhưng thực tế đang lơ lửng. Một vật phẩm tưởng như biến mất có thể chỉ bị một tấm trang trí che khuất. Đổi vật liệu hoặc kéo đối tượng ngay lúc đó dễ làm hỏng bố cục mà chưa giải quyết đúng vấn đề.

Bài học này rèn cách đưa góc nhìn đến đúng nơi, chọn phép chiếu phù hợp và ghi lại bằng chứng trước khi sửa cảnh. Phạm vi là **Level Editor viewport** của Unreal Engine, chưa lập trình điều khiển nhân vật bằng Blueprint hoặc C++, chưa thiết lập camera gameplay.

Chuẩn bị một dự án Unreal Engine mở được Level Editor, chuột có nút trái, phải, giữa và bàn phím. Dùng một level thực hành riêng để việc đặt các khối mẫu không ảnh hưởng nội dung đang phát triển. Bạn chỉ cần biết chọn Actor trong Outliner và nhận ra mục Transform trong Details.

Các thao tác dưới đây dùng cấu hình chuột, bàn phím mặc định trên Windows. Nếu đã đổi phím, đối chiếu **Editor Preferences → Keyboard Shortcuts**. Nhãn và cách gom nhóm trên toolbar có thể khác giữa các phiên bản; tìm chức năng theo tên thay vì dựa vào vị trí một biểu tượng trong ảnh hướng dẫn. Epic mô tả các nhóm này trong [Viewport Toolbar](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-toolbar).

## 2. Ba thứ cần tách biệt khi nhìn một cảnh

Trước mỗi thao tác, tự hỏi: “Mình đang đổi cách nhìn hay đổi dữ liệu của cảnh?”

| Thành phần | Ví dụ thay đổi | Dấu hiệu nên kiểm tra |
|---|---|---|
| Góc nhìn Editor | Bay đến gần bệ, nhìn từ phía sau | Đối tượng đổi vị trí trên màn hình nhưng Transform của nó không đổi |
| Cách trình bày viewport | Chuyển sang Top hoặc Wireframe | Cùng dữ liệu được biểu diễn theo một cách khác |
| Đối tượng trong level | Đổi Location Z của bệ | Số trong Transform thay đổi, bố cục cảnh thực sự bị sửa |

Một góc nhìn đẹp không phải bằng chứng rằng dữ liệu đã đúng. Ngược lại, ảnh trông khác sau khi đổi góc nhìn chưa có nghĩa đối tượng đã dịch chuyển.

Có một ngoại lệ cần kiểm tra trước bài thực hành: **Pilot Actor** gắn điều hướng viewport với Actor đang được pilot. Khi chỉ muốn khảo sát mà không chỉnh cảnh, thoát pilot trước. Không nhầm lệnh đưa **đối tượng đến camera** với lệnh đóng khung vùng đang chọn. Các chức năng này có tác động khác nhau, được liệt kê trong [Camera Movement của Viewport Toolbar](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-toolbar).

Một cách làm việc an toàn là ghi Transform trước khi quan sát, chỉ dùng điều hướng, rồi so lại Transform sau cùng. Với bài này, “không đổi dữ liệu” là một tiêu chí có thể kiểm chứng chứ không chỉ là cảm giác thao tác nhẹ tay.

## 3. Chọn góc nhìn theo câu hỏi

### 3.1. Perspective: hiểu hình khối trong không gian

Perspective tạo cảm nhận chiều sâu: các vật cùng kích thước có thể trông lớn nhỏ khác nhau khi ở những khoảng cách khác nhau. Nó hữu ích để hiểu tổng thể bố cục, nhận biết mặt trước, mặt sau và tìm nguyên nhân một đối tượng bị che.

Hãy dùng Perspective khi hỏi:

- Người quan sát đứng ở lối vào có nhìn thấy vật phẩm không?
- Một tấm trang trí đang che vật gì?
- Các khối tạo thành một cụm dễ hiểu hay rời rạc?
- Cạnh nào của vật cần được kiểm tra thêm?

Không dùng độ dài nhìn thấy trong một ảnh phối cảnh để kết luận hai bệ bằng nhau về kích thước. Bệ gần camera hơn có thể chiếm nhiều diện tích ảnh hơn dù Scale giống hệt.

### 3.2. Orthographic: bỏ bớt ảnh hưởng của chiều sâu

Góc trực giao biểu diễn các vật cùng kích thước với cùng tỷ lệ, không làm chúng nhỏ dần chỉ vì ở xa hơn. Nó phù hợp để kiểm tra sự thẳng hàng và hình chiếu. Perspective và Orthographic là hai loại viewport chính; từng góc trực giao nhìn dọc một trục của cảnh. Xem [Using Editor Viewports](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-editor-viewports-in-unreal-engine).

| Góc nhìn cần tìm trong menu | Mặt phẳng dùng để đối chiếu | Câu hỏi phù hợp | Thông tin bị chồng theo chiều sâu |
|---|---|---|---|
| Top | X–Y | Hai bệ có nằm trên cùng một hàng không? | Chênh lệch Z |
| Front hoặc Back | Y–Z | Độ cao và độ lệch theo Y ra sao? | Chênh lệch X |
| Left hoặc Right | X–Z | Khoảng cách theo X và độ cao ra sao? | Chênh lệch Y |

Không suy ra dấu dương, âm chỉ từ bên trái hoặc bên phải màn hình. Kiểm tra ký hiệu trục trên viewport. Trong Unreal, X, Y, Z lần lượt có màu đỏ, xanh lá, xanh dương; Z là trục đứng. Cơ sở này được giải thích trong [Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine).

Một hình chiếu luôn bỏ mất một chiều. Hai vật chồng nhau trong Front chưa chắc giao nhau trong không gian. Cách xác nhận là chuyển sang một hình chiếu có thể phân biệt chiều vừa bị mất, sau đó đọc thêm dữ liệu tọa độ nếu cần.

### 3.3. Bố trí một hay nhiều viewport

Trong lúc mới học, chuyển lần lượt giữa Perspective, Top và một góc bên cạnh đã đủ. Khi phải đối chiếu thường xuyên, chọn một bố cục nhiều viewport, chẳng hạn bốn ô: Perspective, Top, Front và Left.

Không cần mở nhiều ô chỉ để trông chuyên nghiệp. Trên màn hình hẹp, một ô lớn giúp nhận biết cạnh tốt hơn; nhiều ô nhỏ lại thuận tiện để đối chiếu các hình chiếu mà không phải nhớ ảnh trước đó. Chọn bố cục theo việc đang làm.

Epic hướng dẫn các chức năng bố cục và phóng lớn ô hiện tại trong [Viewport Layouts and Sizing Settings](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-toolbar).

## 4. Điều hướng có chủ đích

Ký hiệu trong phần này:

- **LMB**: nút chuột trái.
- **RMB**: nút chuột phải.
- **MMB**: nút chuột giữa.
- “Giữ” nghĩa là giữ phím hoặc nút trong suốt thao tác, không chỉ nhấn rồi thả.

### 4.1. Bay qua cảnh trong Perspective

Đưa con trỏ vào viewport và bảo đảm không đang nhập chữ trong ô tìm kiếm hoặc ô số.

| Tổ hợp mặc định | Tác dụng |
|---|---|
| Giữ RMB, kéo chuột | Đổi hướng nhìn |
| Giữ RMB + W / S | Tiến / lùi |
| Giữ RMB + A / D | Sang trái / phải |
| Giữ RMB + E / Q | Lên / xuống theo trục đứng thế giới |
| Giữ MMB, kéo chuột | Dịch góc nhìn ngang, dọc |
| Lăn con lăn | Tiến / lùi từng bước |
| Giữ RMB, lăn con lăn | Tăng / giảm tốc độ di chuyển |

Đây là các thao tác mặc định được mô tả trong [Viewport Controls](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-controls-in-unreal-engine). Ở Orthographic, dùng RMB kéo để pan và con lăn để thay đổi phạm vi quan sát.

Tập di chuyển bằng những nhịp ngắn. Với cảnh nhỏ, bắt đầu chậm; với cảnh rộng, tăng tốc để đi xa rồi giảm tốc khi đến gần chi tiết. Không dùng một mức tốc độ cho mọi kích thước cảnh.

Lưu ý ngữ cảnh của phím W và E: khi không giữ RMB, chúng có thể đổi công cụ biến đổi đối tượng. Do đó, khi định bay mà thấy gizmo đổi kiểu, dừng lại kiểm tra thao tác giữ nút thay vì kéo tiếp lên gizmo.

### 4.2. Đóng khung rồi quay quanh một đối tượng

Khi đã biết đối tượng cần xem, không cần bay mò từ vị trí hiện tại.

| Mục đích | Thao tác |
|---|---|
| Đưa vùng đang chọn vào khung nhìn | Chọn Actor, thả RMB rồi nhấn F |
| Quay quanh điểm quan tâm | Giữ Alt + LMB, kéo chuột |
| Tiến gần hoặc lùi xa điểm quan tâm | Giữ Alt + RMB, kéo chuột |
| Dịch khung nhìn ngang, dọc quanh vùng quan tâm | Giữ Alt + MMB, kéo chuột |

Các thao tác focus, orbit, dolly và track được mô tả trong [Unreal Engine Interface and Navigation](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-interface-and-navigation).

Thứ tự dễ kiểm soát là **chọn → focus → orbit → điều chỉnh khoảng cách**. Nếu chọn nhầm Actor quá lớn, khung nhìn sau focus có thể rộng hơn dự kiến. Kiểm tra tên Actor được chọn trước khi kết luận chức năng focus bị lỗi.

Trong một cụm có nhiều vật, chọn riêng vật nhỏ cần khảo sát thay vì chọn cả mặt sàn. Tâm quan tâm hợp lý giúp bạn giữ được ngữ cảnh khi quay ra phía sau.

### 4.3. Một vòng tập ngắn

Chọn một khối trong level và làm theo thứ tự:

1. Ghi Location, Rotation, Scale của khối.
2. Focus để thấy trọn khối và một phần không gian xung quanh.
3. Orbit sang mặt khác, tìm một cạnh lúc đầu chưa nhìn thấy.
4. Pan để đặt khối lệch sang một bên khung hình.
5. Bay lùi một đoạn rồi tiến lại gần bằng các nhịp ngắn.
6. Thả hết nút chuột, đọc lại Transform.

Nếu số liệu không đổi và bạn giải thích được cạnh mới nhìn thấy, thao tác đã đạt mục tiêu. Nếu Transform đổi, tìm nguyên nhân trước khi tiếp tục bài lớn hơn.

## 5. Phân biệt tiến gần, đổi trường nhìn và đổi phép chiếu

Trong giao tiếp hằng ngày, nhiều người gọi mọi thao tác làm vật lớn lên là “zoom”. Khi chẩn đoán ảnh, cần nói chính xác hơn.

- **Dolly hoặc bay tiến**: vị trí quan sát thay đổi.
- **Đổi field of view, viết tắt FOV**: góc mở của hình ảnh thay đổi.
- **Đổi sang Orthographic**: cách chiếu không gian lên ảnh thay đổi.

Ví dụ suy luận với hai khối có cùng chiều cao: khối A cách điểm quan sát 500 đơn vị, khối B cách 1.000 đơn vị, cả hai gần tâm hình ảnh. Trong mô hình phối cảnh lý tưởng, chiều cao ảnh tỷ lệ với chiều cao vật chia cho khoảng cách. A vì vậy cao trên ảnh xấp xỉ gấp đôi B.

Nếu tiến thẳng 100 đơn vị về phía hai khối, khoảng cách còn 400 và 900; tỷ lệ chiều cao ảnh trở thành 900 / 400 = 2,25. Chỉ đổi FOV tại cùng vị trí sẽ không tạo ra sự thay đổi tỷ lệ này trong mô hình nói trên.

Đây là mô hình hình học để suy luận, không phải công thức dùng đo chính xác một vật bất kỳ qua ảnh chụp Editor. Góc lệch khỏi tâm, hướng của bề mặt và cách bố trí cảnh còn ảnh hưởng kết quả.

Trong bài thực hành, giữ FOV ổn định để việc so sánh dễ hiểu. Nếu thấy hình bị kéo giãn ở rìa ảnh, đưa vùng cần xem về gần giữa khung trước khi kết luận hình học có vấn đề.

## 6. Dùng cách hiển thị để trả lời một câu hỏi cụ thể

Không phải góc nào cũng cần ánh sáng đẹp.

| Chế độ | Dùng khi | Giới hạn cần nhớ |
|---|---|---|
| Lit | Muốn xem bề mặt trong ánh sáng của cảnh | Bóng tối có thể làm khó đọc hình khối |
| Unlit | Muốn bớt ảnh hưởng của ánh sáng khi xem bề mặt | Không thay thế việc đánh giá ánh sáng cuối cùng |
| Wireframe | Muốn xem cạnh hình học trong một vùng | Nhiều cạnh chồng nhau có thể gây rối |

Ý nghĩa các chế độ được trình bày trong [Viewport Modes](https://dev.epicgames.com/documentation/unreal-engine/viewport-modes-in-unreal-engine). Hãy đổi chế độ có mục đích, ghi nhận điều vừa xác minh, rồi trở lại chế độ cần dùng cho bước tiếp theo.

Một bề mặt nhìn thấy trong Wireframe chưa chứng minh rằng nhân vật có thể đứng hoặc đi qua nó. Câu hỏi về va chạm cần thông tin collision và kiểm thử gameplay; bài này chỉ kiểm tra điều có thể quan sát về bố cục và hình học.

**Game View** có thể giúp ảnh bớt các dấu hiệu chỉ dành cho Editor. Tuy nhiên, bật chế độ này không đồng nghĩa đã chạy trò chơi. **Immersive Mode** giúp mở rộng vùng quan sát; nó cũng không phải kiểm thử một bản đóng gói. Các chế độ trình bày này được mô tả trong [Using Editor Viewports](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-editor-viewports-in-unreal-engine).

## 7. Quy trình quan sát trước khi sửa

```mermaid
flowchart TD
    A["Nêu một câu hỏi về cảnh"] --> B["Chọn đúng Actor"]
    B --> C["Ghi Transform ban đầu"]
    C --> D["Focus trong Perspective"]
    D --> E["Orbit để tìm mặt bị che"]
    E --> F["Chọn hình chiếu phù hợp"]
    F --> G["Đối chiếu bằng tọa độ"]
    G --> H{"Đủ bằng chứng chưa?"}
    H -- "Chưa" --> E
    H -- "Đủ" --> I["Ghi kết luận và giới hạn"]
    I --> J["So lại Transform trước và sau"]
```

Điểm quan trọng của quy trình là bắt đầu bằng một câu hỏi có thể trả lời. “Cảnh hơi kỳ” quá rộng. “Đáy bệ B có nằm ở mặt đất Z = 0 không?” đủ cụ thể để chọn góc bên cạnh, đọc độ cao và đưa ra kết luận.

Nếu cần sửa bố cục sau khi quan sát, đó là một bước chỉnh sửa riêng. Đừng trộn ảnh trước khi sửa và ảnh sau khi sửa thành một bộ bằng chứng mà không ghi rõ.

## 8. Sản phẩm mẫu: khảo sát khu trưng bày vật phẩm

### 8.1. Đề bài và phạm vi sản phẩm

Bạn chuẩn bị một khu trưng bày nhỏ cho trò chơi khám phá khu vườn. Hai bệ cần đặt trên cùng mặt đất; mỗi bệ có một khối tượng trưng cho vật phẩm. Một tấm trang trí đứng ở phía lối vào.

Sản phẩm cần nộp là **báo cáo quan sát viewport**, không phải Blueprint, chương trình C++ hoặc level gameplay hoàn chỉnh. Không cần Niagara, animation, SDK nền tảng đích hay asset tải ngoài.

Tình huống có một sai lệch được cài sẵn. Nhiệm vụ là tìm nó bằng quan sát nhiều góc, xác nhận bằng số liệu và giữ nguyên hiện trường sau khi thiết lập xong.

Các dữ kiện dưới đây do bài thực hành tự quy định, không phải dữ liệu lấy từ một dự án đang phát hành.

### 8.2. Dựng cảnh mẫu

Mở một level có ánh sáng cơ bản và lưu một bản thực hành riêng, chẳng hạn `L_ViewportGarden`. Dừng Play hoặc Simulate nếu đang chạy và thoát pilot Actor.

Dùng sáu khối Cube đơn giản. Bảng giả định mỗi Cube gốc có kích thước 100 × 100 × 100 cm, tâm khối nằm ở giữa. Kiểm tra asset đang dùng trước khi nhập Scale; nếu dùng mesh khác kích thước hoặc pivot khác, phải quy đổi lại thay vì chép nguyên Scale.

Với trường hợp này, tất cả khối không có parent, Rotation bằng 0. Location trong bảng là tọa độ thế giới tính bằng cm.

| Tên Actor | Location X, Y, Z | Scale X, Y, Z | Kích thước sau scale |
|---|---|---|---|
| Ground | 0, 0, -10 | 6, 6, 0.2 | 600 × 600 × 20 cm |
| Pedestal_A | -150, 0, 50 | 1, 1, 1 | 100 × 100 × 100 cm |
| Pedestal_B | 150, 0, 60 | 1, 1, 1 | 100 × 100 × 100 cm |
| Token_A | -150, 0, 125 | 0.5, 0.5, 0.5 | 50 × 50 × 50 cm |
| Token_B | 150, 0, 135 | 0.5, 0.5, 0.5 | 50 × 50 × 50 cm |
| EntryPanel | 0, -200, 100 | 4, 0.2, 2 | 400 × 20 × 200 cm |

Thực hiện bằng giao diện:

1. Thêm Cube, đặt tên `Ground`, rồi nhập đủ Location, Rotation và Scale trong Details.
2. Tạo lần lượt năm Cube còn lại và nhập số theo bảng.
3. Đối chiếu tên trong Outliner để tránh nhập nhầm bệ hoặc vật phẩm.
4. Lưu level khi bảng số đã đúng.
5. Ghi lại Transform của cả sáu Actor. Đây là mốc trước khi bắt đầu điều hướng.

Mặt trên của Ground nằm ở Z = 0. Phần hình học của khu thực hành nằm gọn trên sàn. EntryPanel là vật trang trí nhằm tạo tình huống che khuất, không phải tường có yêu cầu va chạm.

### 8.3. Lượt quan sát A: phối cảnh từ lối vào

Đưa góc nhìn về vùng Y âm, nhìn về phía khu trưng bày. Không cần ép camera vào một tọa độ chính xác; cần nhìn được EntryPanel và hiểu rằng hai bệ ở phía sau nó.

Nếu tấm trang trí che bệ, không kéo tấm đi. Chọn `Pedestal_A` trong Outliner, focus rồi orbit để tìm một góc nhìn thấy cả bệ và vật phẩm. Tiếp tục sang phía đối diện để kiểm tra mặt sau.

Ghi hai nhận xét riêng:

- Vật nào bị che ở góc lối vào?
- Sau khi đổi vị trí quan sát, vật đó có xuất hiện đúng trong cụm trưng bày không?

Chụp một ảnh ở góc lối vào và một ảnh đã đi vòng ra bên cạnh. Hai ảnh cho thấy sự khác biệt về khả năng quan sát, chưa phải bằng chứng đo khoảng hở dưới bệ.

### 8.4. Lượt quan sát B: hình chiếu Top

Chuyển sang Top, chọn hai bệ và đưa chúng vào cùng khung.

Theo bảng dữ kiện, tâm hai bệ cùng có Y = 0, cách nhau 300 cm theo X. Hình chiếu Top phải thể hiện bố trí trái, phải của hai cụm, đồng thời cho thấy EntryPanel ở phía Y âm.

Ghi nhận điều Top trả lời được: hai cụm có cùng hàng theo Y. Đồng thời ghi điều Top không trả lời được: đáy mỗi bệ có chạm sàn hay không. Không dùng sự trùng tâm giữa Token và Pedestal trên Top để khẳng định chúng tiếp xúc theo chiều cao.

### 8.5. Lượt quan sát C: góc trực giao bên cạnh

Chuyển sang Left hoặc Right để đối chiếu trên mặt phẳng X–Z. Đặt cả hai bệ trong một khung hình đủ lớn. Nếu ánh sáng làm khó quan sát, thử Unlit; nếu vẫn khó đọc cạnh, đối chiếu thêm Wireframe.

Tìm khoảng hở dưới bệ và ghi tên Actor liên quan. Sau đó dùng số liệu để kiểm tra.

Vì khối không xoay, tâm ở giữa và kích thước đã biết:

```text
Z_đáy = Z_tâm - chiều_cao / 2
Z_đỉnh = Z_tâm + chiều_cao / 2
khoảng_hở = Z_đáy_bệ - Z_đỉnh_sàn
```

Tính cho từng bệ, không gộp hai bệ thành một giá trị trung bình:

| Kiểm tra | Phép tính | Kết quả |
|---|---|---|
| Đỉnh Ground | -10 + 20 / 2 | 0 cm |
| Đáy Pedestal_A | 50 - 100 / 2 | 0 cm |
| Khoảng hở dưới A | 0 - 0 | 0 cm |
| Đáy Pedestal_B | 60 - 100 / 2 | 10 cm |
| Khoảng hở dưới B | 10 - 0 | 10 cm |
| Đỉnh Pedestal_A | 50 + 100 / 2 | 100 cm |
| Đáy Token_A | 125 - 50 / 2 | 100 cm |
| Đỉnh Pedestal_B | 60 + 100 / 2 | 110 cm |
| Đáy Token_B | 135 - 50 / 2 | 110 cm |

Kết luận mong đợi: **Pedestal_B cao hơn mặt sàn 10 cm; Token_B vẫn tiếp xúc hình học với mặt trên của chính bệ B**. Cụm B được nâng cùng nhau, nên nhìn riêng quan hệ giữa vật phẩm và bệ chưa đủ phát hiện vấn đề với mặt đất.

Công thức trên chỉ áp dụng trực tiếp vì bài đã giới hạn khối không xoay, kích thước xác định và pivot ở tâm. Với mesh bất kỳ, Actor có parent hoặc hình học đã xoay, không mặc định Location Z chính là tâm hình học hay áp công thức này một cách máy móc.

### 8.6. Lượt quan sát D: chứng minh giới hạn của một hình chiếu

Chuyển sang Front hoặc Back, tức nhìn dọc trục X. Hai bệ khác nhau theo X nhưng cùng Y sẽ chồng một phần trong hình chiếu này. Mức Z khác nhau khiến hình không nhất thiết trùng hoàn toàn.

Quan sát này không có nghĩa hai bệ đã bị kéo vào nhau. Top đã cho thấy chúng cách nhau theo X. Một nhận xét tốt phải giải thích được vì sao hai ảnh khác nhau mà dữ liệu không đổi.

### 8.7. Báo cáo hoàn chỉnh và điều kiện chấp nhận

Tạo báo cáo theo khung sau, điền bằng kết quả bạn thực sự quan sát. Không ghi “đã kiểm thử gameplay” nếu chỉ sử dụng viewport.

```text
BÁO CÁO QUAN SÁT L_VIEWPORTGARDEN

Mục tiêu:
Xác minh vị trí hai bệ so với mặt đất mà không thay đổi Transform.

Mốc dữ liệu:
Sáu Actor được đối chiếu với bảng thiết lập ban đầu.
Không ở Play/Simulate; không pilot Actor.

Bằng chứng 01 - Perspective từ lối vào:
Tên ảnh:
Điều thấy được:
Điều chưa thể kết luận:

Bằng chứng 02 - Perspective từ bên cạnh:
Tên ảnh:
Đối tượng trước đó bị che:
Nhận xét sau khi đổi góc nhìn:

Bằng chứng 03 - Top:
Tên ảnh:
Quan hệ theo X, Y:
Giới hạn của hình chiếu:

Bằng chứng 04 - Left hoặc Right:
Tên ảnh:
Khoảng hở dưới từng bệ:
Phép tính dùng để đối chiếu:

Quan sát bổ sung - Front hoặc Back:
Vì sao các bệ chồng trong ảnh:
Góc nhìn dùng để phân biệt chúng:

Kết luận:
Actor cần xem xét chỉnh sửa:
Sai lệch định lượng:
Những gì chưa kiểm tra:

Bảo toàn dữ liệu:
Transform của từng Actor trước và sau:
Có thay đổi ngoài ý muốn không:
```

Bài đạt khi đáp ứng các điều kiện sau:

- Có ít nhất bốn ảnh theo bốn vị trí hoặc loại góc nhìn nêu trong báo cáo.
- Mỗi ảnh có nhận xét gắn với một câu hỏi cụ thể, không chỉ có tên tệp.
- Phân biệt che khuất với mất hoặc xóa đối tượng.
- Chỉ rõ B có khoảng hở 10 cm, A có khoảng hở 0 cm.
- Giải thích được tại sao Top không chứng minh được việc chạm sàn.
- Sáu Transform sau quan sát trùng mốc thiết lập.
- Không khẳng định collision, điều khiển người chơi hoặc bản đóng gói đã đạt chỉ từ các ảnh.

Bộ kết quả trên là sản phẩm để người học tự thực hiện và đối chiếu, không phải tuyên bố rằng một phiên Unreal Editor đã được chạy cho bài viết này.

### 8.8. Báo cáo mẫu đã điền từ dữ kiện của bài

Đây là **đầu ra tham chiếu bằng suy luận trên cảnh giả định**, không phải nhật ký chạy Editor hay bộ ảnh đã chụp. Tên ảnh dưới đây là tên đầu ra cần tạo khi tự làm. Nếu quan sát thực tế khác, ghi khác biệt và đối chiếu lại thiết lập; không chép kết luận để làm cho báo cáo có vẻ đạt.

| Mục báo cáo | Nội dung tham chiếu |
|---|---|
| Mục tiêu và mốc | `L_ViewportGarden`; sáu Cube đúng bảng 8.2, không parent, Rotation bằng 0, pivot tại tâm; chưa Play/Simulate và không pilot |
| `01-entry-perspective.png` | Góc nhìn gợi ý ở phía Y âm, gần X = 0, Z = 100, nhìn ngang về +Y: EntryPanel nằm trước hai cụm theo hướng nhìn và có thể che chúng. Không kết luận Actor bị xóa chỉ vì không thấy bệ |
| `02-orbit-perspective.png` | Chọn bệ từ Outliner, focus và vòng sang bên để nhìn vượt tấm trang trí. Đầu ra cần thể hiện cụm bệ và vật phẩm phía sau; ảnh này xác minh sự che khuất, chưa dùng để đo khoảng hở |
| `03-top.png` | Hai tâm bệ tại X = -150 và 150, cùng Y = 0; cách nhau 300 cm theo X. Token và bệ cùng tâm chiếu từng cụm, nhưng ảnh không cung cấp kết luận về tiếp xúc theo Z |
| `04-side.png` | Left hoặc Right biểu diễn X–Z. Đáy A = 0 cm; đáy B = 10 cm; đỉnh Ground = 0 cm. Kết luận cần ghi riêng A chạm mặt đất về hình học, B có khoảng hở 10 cm |
| Front/Back bổ sung | Nhìn dọc X làm hai cụm chồng theo chiều phân tách của chúng. Đổi sang Top để thấy khoảng cách 300 cm, không dịch Actor để làm ảnh Front dễ đọc |
| Quan hệ vật phẩm–bệ | Đáy Token_A = đỉnh A = 100 cm; đáy Token_B = đỉnh B = 110 cm. Hai quan hệ này đúng vẫn không chứng minh B nằm trên đất |
| Quyết định | Ghi nhận `Pedestal_B` cần được xem xét chỉnh ở bước sau. Không hạ riêng B ngay trong lượt lấy bằng chứng, vì sẽ đổi cả quan hệ với Token_B và phá mốc đối chiếu |
| Giới hạn | Chưa xác minh collision, điều khiển nhân vật, camera gameplay, hiệu năng hay bản đóng gói |

Một bản báo cáo hoàn chỉnh còn phải ghi phần bảo toàn dưới đây. Mỗi ô “sau” là **điều kiện cần kiểm tra**, không phải kết quả chạy được tuyên bố sẵn:

| Actor | Location trước → sau yêu cầu | Rotation trước → sau yêu cầu | Scale trước → sau yêu cầu |
|---|---|---|---|
| Ground | (0, 0, -10) → không đổi | (0, 0, 0) → không đổi | (6, 6, 0.2) → không đổi |
| Pedestal_A | (-150, 0, 50) → không đổi | (0, 0, 0) → không đổi | (1, 1, 1) → không đổi |
| Pedestal_B | (150, 0, 60) → không đổi | (0, 0, 0) → không đổi | (1, 1, 1) → không đổi |
| Token_A | (-150, 0, 125) → không đổi | (0, 0, 0) → không đổi | (0.5, 0.5, 0.5) → không đổi |
| Token_B | (150, 0, 135) → không đổi | (0, 0, 0) → không đổi | (0.5, 0.5, 0.5) → không đổi |
| EntryPanel | (0, -200, 100) → không đổi | (0, 0, 0) → không đổi | (4, 0.2, 2) → không đổi |

Gắn ảnh thực tế và số liệu đọc lại vào mẫu 8.7, rồi so với các kết quả số ở trên. Chỉ đánh dấu đạt sau khi cả bằng chứng hình ảnh lẫn bảng bảo toàn đã được người thực hiện đối chiếu.

### 8.9. Vì sao chọn cách khảo sát này và xử lý biên

1. **Chọn Cube với dữ kiện hình học rõ ràng:** phép tính khoảng hở có thể được kiểm tra độc lập với cảm giác nhìn. Đổi sang mesh có pivot lệch mà giữ nguyên công thức sẽ làm mất cơ sở của kết luận.
2. **Ghép Perspective, Top và một góc X–Z:** phối cảnh giải thích che khuất, Top kiểm tra vị trí theo X–Y, góc bên cạnh trả lời câu hỏi về chiều cao. Mỗi ảnh đảm nhiệm một phần bằng chứng thay vì chụp nhiều ảnh gần giống nhau.
3. **Ghi dữ liệu trước và sau:** người đọc biết các ảnh cùng mô tả một trạng thái cảnh. Nếu không có mốc, một ảnh “đã hết lơ lửng” có thể chỉ là kết quả vô tình kéo bệ, không phải phát hiện đúng lỗi.
4. **Tách quan sát khỏi chỉnh sửa và gameplay:** báo cáo có thể hoàn tất mục tiêu hình học mà không nói quá về collision. Việc sửa cụm B hoặc kiểm tra người chơi đi trên bệ là nhiệm vụ tiếp theo, không phải thao tác âm thầm xen giữa bộ ảnh.

**Nhánh biên 1 — dữ kiện hình học không còn đúng:** nếu phát hiện bệ có Rotation khác 0, parent hoặc pivot không ở tâm, dừng dùng công thức `Z_tâm ± chiều_cao/2`. Ghi điều kiện sai, xác minh transform và hình học ở không gian thế giới; với bài nhập môn này, có thể trở lại bản thực hành sáu Cube đúng quy định rồi lấy lại bằng chứng. Không tự đặt kết quả 10 cm cho một mesh không đáp ứng giả định.

**Nhánh biên 2 — Actor đổi Transform giữa lượt:** dừng thu thập ảnh, ghi tên Actor và dữ liệu lệch, kiểm tra pilot hoặc thao tác gizmo. Khôi phục mốc đã lưu sau khi xác định thay đổi, xác nhận sáu Transform, rồi chụp lại bộ ảnh trên một trạng thái nhất quán. Nếu chưa phục hồi được, báo chưa đạt thay vì trộn ảnh hai trạng thái.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Nhấn phím nhưng ô tìm kiếm nhận chữ | Focus bàn phím ở panel khác; chuỗi tìm kiếm bị đổi còn góc nhìn không di chuyển | Kết thúc nhập, đưa tương tác trở lại viewport rồi thử một thao tác ngắn |
| Bay quá xa chỉ sau một nhịp | Tốc độ không phù hợp kích thước cảnh; mất ngữ cảnh và khó trở lại chi tiết | Giảm tốc, chọn đúng mục tiêu trong Outliner, focus lại rồi thử nhịp ngắn |
| Quay quanh một vùng không mong muốn | Chưa focus đúng đối tượng; vòng quan sát bỏ mất vật cần kiểm tra | Chọn lại đúng Actor, thả RMB, focus rồi mới orbit |
| Thấy vật phóng to nhưng khó hiểu chiều sâu | Đang trộn vị trí camera và FOV; không biết yếu tố nào tạo khác biệt | Giữ FOV ổn định, chỉ đổi một yếu tố mỗi lần và ghi nhận nó |
| Hai vật trông dính vào nhau nên kéo chúng ra | Chiều phân tách bị hình chiếu bỏ mất; việc kéo có thể phá bố cục vốn đúng | Đổi sang hình chiếu thấy chiều bị mất, đọc tọa độ rồi mới quyết định sửa |
| Mặt vật bị tối nên sửa vật liệu ngay | Ánh sáng có thể làm khó đọc; sửa vật liệu không xử lý được câu hỏi về khoảng hở | So thêm Unlit để đọc bề mặt, đối chiếu hình học rồi trở lại Lit |
| Nhiều đường cạnh làm rối ảnh | Wireframe đang hiện nhiều hình chồng nhau; khó gán cạnh cho đúng Actor | Thu hẹp vùng quan sát hoặc quay lại chế độ bề mặt, kiểm tra đúng tên Actor |
| Actor thay đổi Transform trong lúc điều hướng | Đang pilot hoặc đã kéo gizmo; các ảnh sau không còn cùng mốc với ảnh trước | Dừng, so dữ liệu đã ghi, thoát pilot nếu có, phục hồi mốc và lấy lại bằng chứng |
| Chỉ còn thấy bên trong khối nên kết luận mesh hỏng | Góc nhìn đã đi quá sát hoặc vào trong hình; kết luận vội dẫn tới sửa asset không cần thiết | Lùi ra hoặc focus lại trước, chỉ điều tra mesh khi hiện tượng còn tồn tại ở góc phù hợp |
| Vật không thấy từ một góc nên nói đã bị xóa | Có thể bị che, ngoài khung hoặc không được hiển thị; báo cáo nhầm sự quan sát thành dữ liệu bị mất | Tìm tên Actor, kiểm tra trạng thái hiển thị và đổi góc trước khi kết luận |

Không sửa hàng loạt cấu hình viewport để chữa một triệu chứng chưa rõ nguyên nhân. Thử một thay đổi, quan sát tác dụng và giữ được đường quay về mốc trước đó.

Nếu thao tác nhầm làm thay đổi cảnh, khôi phục đúng mốc trước khi tiếp tục lấy ảnh. Báo cáo phải phản ánh cùng một phiên bản bố cục, không dùng ảnh của hai trạng thái khác nhau mà không chú thích.

## 10. Bài thực hành

Làm từng bài độc lập. Viết kết luận trước khi xem phần đối chiếu.

### Bài 1. Phân loại thay đổi

Bạn đang quan sát một khối và thực hiện:

1. Orbit sang mặt sau.
2. Chuyển Perspective sang Top.
3. Nhập Location Z từ 50 thành 70.
4. Đổi Lit sang Wireframe.

Xếp từng thao tác vào ba nhóm: góc nhìn, cách trình bày, dữ liệu đối tượng. Sau bước 1, khối chiếm vị trí khác trên ảnh. Có đủ cơ sở nói nó đã chuyển chỗ trong level không?

### Bài 2. Chọn hình chiếu và tính khoảng hở

Có hai Cube cao 100 cm, không xoay, pivot ở tâm:

- A tại (0, 0, 50).
- B tại (0, 180, 80).
- Mặt đất phẳng ở Z = 0.

Chọn một hình chiếu phù hợp để thấy cả sự phân tách theo Y và sự khác biệt độ cao. Tính khoảng hở dưới từng khối. Vì sao một góc nhìn dọc Y không đủ thuận tiện cho câu hỏi này?

### Bài 3. Hai khối lớn nhỏ trên ảnh

Trong mô hình phối cảnh lý tưởng, hai khối cao bằng nhau cách điểm quan sát 600 và 1.200 đơn vị, nằm gần tâm ảnh.

1. Tỷ lệ chiều cao ảnh khối gần so với khối xa là bao nhiêu?
2. Nếu tiến 200 đơn vị theo hướng về cả hai, tỷ lệ mới là bao nhiêu?
3. Trong phép chiếu trực giao, khi cùng hướng bề mặt và cùng kích thước, tỷ lệ lý tưởng là bao nhiêu?
4. Tại sao không được nhìn một ảnh Perspective rồi tự sửa Scale để hai vật trông cao bằng nhau?

### Bài 4. Nhận xét nào có đủ bằng chứng?

Một báo cáo chỉ có ảnh Top và câu: “Vật phẩm nằm chính giữa bệ nên chắc chắn đứng trên mặt bệ, collision đã đúng.”

Chỉ ra hai bước suy luận chưa được chứng minh. Đề xuất thêm bằng chứng để kiểm tra quan hệ hình học theo chiều cao, nhưng không khẳng định kết quả gameplay.

### Bài 5. Bảo toàn hiện trường

Trước khi quan sát, một Actor có Location (100, 50, 40). Sau một vòng bay, bạn thấy Location thành (130, 50, 40), còn hình dáng trên ảnh gần như không đổi.

Bạn có được nộp báo cáo “chỉ thay đổi góc nhìn” không? Cần kiểm tra và xử lý gì trước khi lấy lại bộ ảnh?

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

Orbit thuộc nhóm góc nhìn; chuyển Top và chuyển Wireframe thuộc nhóm cách trình bày; nhập Location Z là sửa dữ liệu đối tượng. Vị trí trên ảnh thay đổi chưa đủ chứng minh vị trí trong level thay đổi. Đối chiếu Transform và bối cảnh thao tác.

### Bài 2

Front hoặc Back biểu diễn mặt phẳng Y–Z, phù hợp để tách hai khối theo Y và nhìn độ cao.

- A: 50 - 100 / 2 = 0 cm, không có khoảng hở.
- B: 80 - 100 / 2 = 30 cm, có khoảng hở 30 cm.

Nhìn dọc Y làm mất chiều phân tách giữa hai tâm, nên dễ bị chồng hình. Top thể hiện tách nhau theo Y nhưng không cho biết chênh lệch độ cao.

### Bài 3

Tỷ lệ ban đầu là 1.200 / 600 = 2. Sau khi tiến, hai khoảng cách còn 400 và 1.000, nên tỷ lệ là 1.000 / 400 = 2,5. Trong mô hình trực giao với các điều kiện đề bài, tỷ lệ là 1.

Chỉnh Scale để bù cảm giác gần, xa sẽ sửa kích thước thực của vật chỉ để phù hợp một ảnh. Muốn so kích thước, dùng dữ liệu hoặc góc trực giao thích hợp.

### Bài 4

Ảnh Top chỉ cho thấy quan hệ chiếu trên mặt phẳng X–Y. Nó chưa chứng minh đáy vật phẩm tiếp xúc đỉnh bệ. Đồng thời, hình học có vẻ tiếp xúc chưa chứng minh cấu hình collision đúng.

Bổ sung hình chiếu thể hiện Z, đọc kích thước và tọa độ trong điều kiện hình học xác định. Ghi rõ collision và trải nghiệm người chơi chưa được kiểm tra trong báo cáo này.

### Bài 5

Không. Dữ liệu đã đổi 30 đơn vị theo X. Kiểm tra có đang pilot Actor hoặc có thao tác biến đổi nhầm không; khôi phục mốc đúng, xác nhận lại Transform và lấy lại bằng chứng của cùng một trạng thái cảnh. Không sửa câu báo cáo để che thay đổi.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao một Actor đổi vị trí trên màn hình sau khi orbit chưa chứng minh Location của nó đã đổi?
2. Một hình chiếu Top có thể và không thể trả lời loại câu hỏi nào về hai vật trong cảnh?
3. Nếu cần phân biệt hai Actor khác nhau theo X và theo Z, vì sao nên chọn Left/Right thay vì Front/Back trong quy ước trục của bài?
4. Vì sao giữ RMB khi dùng W khác với chỉ nhấn W? Khi thấy gizmo đổi kiểu lúc định bay, cần làm gì trước?
5. Game View hoặc Immersive Mode có chứng minh trò chơi đã được chạy và kiểm thử không? Vì sao?
6. Tại sao một báo cáo quan sát đáng tin cần cả mốc Transform lẫn phần ghi rõ những gì chưa kiểm tra?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Orbit đổi vị trí quan sát nên phép chiếu của cùng một điểm có thể đổi trên ảnh. Muốn kết luận dữ liệu cảnh thay đổi, phải đọc lại Transform và kiểm tra ngữ cảnh; riêng vị trí pixel không đủ bằng chứng.
2. Top hỗ trợ kiểm tra quan hệ chiếu theo X–Y, chẳng hạn hai tâm có cùng hàng hay không. Nó bỏ mất thông tin chiều Z, nên không tự chứng minh tiếp xúc hoặc khoảng hở theo chiều cao.
3. Left/Right biểu diễn X–Z, giữ được cả hai chiều cần so; Front/Back nhìn dọc X nên có thể làm mất chiều phân tách ấy. Kiểm tra ký hiệu trục thay vì suy hướng từ mép màn hình.
4. RMB cùng W là ngữ cảnh điều hướng mặc định trong Perspective; W riêng có thể chọn Translate. Thả thao tác, xác nhận focus của viewport và nút đang giữ, rồi mới thử lại để tránh kéo nhầm gizmo.
5. Không. Hai chế độ thay đổi cách trình bày viewport, không thay thế Play, thử gameplay hoặc thử bản đóng gói. Cần ghi đúng loại bằng chứng đã thực hiện.
6. Mốc Transform giúp chứng minh các ảnh thuộc cùng dữ liệu; phần giới hạn ngăn việc suy từ hình học sang collision hoặc gameplay. Thiếu một trong hai sẽ khiến kết luận khó kiểm chứng hoặc vượt quá bằng chứng.

</details>

## 12. Checklist nghiệm thu báo cáo quan sát

- [ ] Ghi đúng level thực hành, hệ điều hành và cấu hình phím đang dùng; đối chiếu nếu khác mặc định.
- [ ] Xác nhận không ở Play/Simulate và đã thoát pilot Actor trước lượt khảo sát.
- [ ] Ghi đủ Location, Rotation và Scale ban đầu của sáu Actor, cùng giả định kích thước Cube và pivot.
- [ ] Mỗi câu hỏi có góc nhìn phù hợp; ảnh được ghi loại phép chiếu và chế độ hiển thị.
- [ ] Có ảnh Perspective ở lối vào và ảnh sau khi đổi góc để phân biệt che khuất với mất đối tượng.
- [ ] Có ảnh Top và một góc X–Z, kèm giải thích chiều bị mất ở mỗi hình chiếu.
- [ ] Ghi riêng khoảng hở của A và B, kèm phép tính và điều kiện áp dụng; không dùng giá trị trung bình.
- [ ] Nếu gặp Rotation, parent hoặc pivot khác giả định, ngừng áp công thức đơn giản và ghi cách xử lý biên.
- [ ] So đủ sáu Transform sau lượt quan sát với mốc trước; nếu có lệch, khôi phục và lấy lại bộ ảnh nhất quán.
- [ ] Tách kết luận hình học khỏi collision, gameplay, hiệu năng và bản đóng gói chưa kiểm tra.
- [ ] Các bài thực hành và câu hỏi tự kiểm đều có câu trả lời của người học trước khi mở phần gợi ý.

## 13. Ghi nhớ

Thói quen cần giữ là: **đặt câu hỏi, chọn góc nhìn, đối chiếu dữ liệu, rồi mới sửa**. Kỹ năng này tiếp tục hữu ích khi bạn dựng màn chơi, quan sát Actor có nhiều Component, kiểm tra bố cục hiệu ứng hoặc chuẩn bị góc camera cho một cảnh trò chơi.

## Tài liệu tham khảo

1. [Epic Games: Viewport Controls](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-controls-in-unreal-engine) · Tra thao tác chuột, bàn phím mặc định.
2. [Epic Games: Unreal Engine Interface and Navigation](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-interface-and-navigation) · Đối chiếu focus, orbit, dolly, track và ngữ cảnh công cụ.
3. [Epic Games: Using Editor Viewports](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-editor-viewports-in-unreal-engine) · Các loại viewport và cách trình bày cảnh.
4. [Epic Games: Viewport Toolbar](https://dev.epicgames.com/documentation/en-us/unreal-engine/viewport-toolbar) · Tìm nhóm camera, pilot và bố cục theo giao diện đang dùng.
5. [Epic Games: Viewport Modes](https://dev.epicgames.com/documentation/unreal-engine/viewport-modes-in-unreal-engine) · Đối chiếu ý nghĩa Lit, Unlit và Wireframe.
6. [Epic Games: Coordinate System and Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/coordinate-system-and-spaces-in-unreal-engine) · Kiểm tra quy ước trục và không gian tọa độ.
