# Thiết kế tầm nhìn, khoảng trống và khả năng đọc không gian

> **Trọng tâm bài học:** Thiết kế cơ hội nhận biết biển chỉ dẫn trong màn chơi từ phép chiếu camera, che khuất, khoảng trống quanh thông tin và thời điểm quyết định. **Nguyên tắc cốt lõi:** Một phép kiểm tra hình học đạt chỉ xác nhận mô hình và dữ liệu đã khai báo, không chứng minh người chơi đã phát hiện, đọc hoặc hiểu thông tin.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách bốn câu hỏi: thông tin có nằm trong ảnh, có bị che, có đủ cơ hội để nhận biết và có dẫn đến quyết định đúng hay không.
- Viết hợp đồng tọa độ, camera, vật cản và thời gian trước khi đặt một biển trong màn chơi.
- Dùng kích thước chiếu lên màn hình để giải thích vì sao một biển “to trong thế giới” vẫn khó tìm.
- Thiết kế khoảng trống có chủ đích quanh thông tin quan trọng thay vì chỉ làm cả phòng thưa đồ.
- Kiểm tra một bố cục nhà kính bằng mô hình số, đọc đúng giới hạn của kết quả và chuyển lỗi thành một thay đổi bố cục nhỏ.
- Lập kế hoạch kiểm tra lại trên camera, kích thước hiển thị, ngôn ngữ và lựa chọn hỗ trợ khác nhau.

Một căn phòng trong trò chơi có thể rất đẹp nhưng vẫn làm người chơi đi vòng ba lần để tìm biển “Kho hạt giống”. Ngược lại, một phòng chỉ gồm các khối xám có thể truyền đạt rõ: lối nào đang mở, biển nào thuộc lối đó, lúc nào cần quyết định và có thể quay lại đâu nếu chưa hiểu.

Bài này dùng một **nhà kính hoàn toàn hư cấu trong trò chơi**. Robot nhỏ đi giữa các bàn trồng cây để tìm biển chỉ dẫn. “Tầm nhìn” ở đây là quan hệ giữa camera ảo, vật thể ảo và thông tin hiển thị, không phải hướng dẫn quan sát, truy tìm hay bố trí ngoài đời.

Nguyên tắc xuyên suốt: **vật thể lọt vào ảnh chưa đồng nghĩa người chơi đã phát hiện, đọc và hiểu nó**. Ta có thể kiểm tra một phần của hình học và thứ tự hiển thị bằng mã. Muốn kết luận về khả năng đọc thực tế, vẫn phải xem bản dựng và quan sát người chơi làm một nhiệm vụ cụ thể.

## 1. Bối cảnh và điều kiện chuẩn bị

Kiến thức đầu vào: vector và tích vô hướng ở mức cơ bản; phân biệt world space với screen space; hiểu camera phối cảnh; có thể chạy JavaScript bằng Node.js. Không cần engine để chạy ví dụ. Phần tích hợp engine là hướng dẫn thực hiện tiếp, không phải bằng chứng đã chạy Godot hoặc một bản dựng trò chơi.

Ba sản phẩm nên giữ sau một lượt làm bài là:

1. Một bản đồ các điểm người chơi phải quyết định và thông tin cần tại từng điểm.
2. Một bảng camera–biển–vật cản có đơn vị rõ ràng.
3. Một biên bản nêu điều gì đã kiểm tra bằng số, điều gì còn phải xem hoặc thử với người chơi.

## 2. Đừng gom mọi vấn đề vào chữ “thấy”

### 2.1. Bốn tầng khác nhau

| Tầng | Câu hỏi cần trả lời | Ví dụ trong nhà kính | Điều chưa được chứng minh |
| --- | --- | --- | --- |
| Hình học camera | Bảng biển có nằm trong vùng ảnh hữu ích không? | Cả bảng nằm trong viewport, không bị cắt bởi biên gần/xa | Camera thực sự đã vẽ đúng font, vật liệu và chữ |
| Che khuất | Có vật hoặc lớp giao diện phủ phần cần xem không? | Chậu lớn không nằm trước biển; bảng nhiệm vụ không phủ biển | Người chơi chú ý tới biển |
| Cơ hội nhận biết | Thông tin có đủ lớn, ổn định, phân biệt được và xuất hiện đúng lúc không? | Biển nổi bật trong nền yên, hiện trước ngã rẽ | Người chơi đã hiểu biểu tượng và câu chữ |
| Hiểu và hành động | Người chơi có chọn đúng lối vì thông tin đó không? | Chọn kho hạt giống mà không phải thử cả hai cửa | Mọi nhóm người chơi và mọi thiết bị đều sử dụng được |

Một hàm trả về `true` ở tầng đầu không được đổi tên thành `player_understands`. Cách đặt tên như `panel_in_camera`, `clear_samples`, `model_opportunity` giúp giữ mức khẳng định tương xứng bằng chứng.

Ví dụ sai: chạy chín đoạn kiểm tra từ camera đến biển, thấy không gặp khối cản rồi ghi “biển dễ đọc”. Chín đoạn đó không mô phỏng dấu tiếng Việt, bóng chữ, bloom, kích thước màn hình thật, tình trạng nhấp nháy hoặc người chơi đang nhìn sang một việc khác.

Ví dụ đúng: “Ở snapshot này, cả chín mẫu hình học không gặp khối cản được khai báo; kích thước bao chiếu vượt ngưỡng thiết kế của mô hình. Chưa kiểm tra chữ hay nhận biết thực tế.”

### 2.2. Camera và nhân vật không cùng một mắt

Trong góc nhìn người thứ ba, robot có thể đứng sát biển nhưng camera lại nằm sau một giàn cây. Trong camera cố định, robot bước thêm một mét có thể đưa biển ra khỏi khung. Trong góc nhìn từ trên xuống, mặt trước của bảng đứng thẳng có thể gần như không có diện tích chiếu.

Vì vậy, đừng dùng riêng khoảng cách robot–biển để quyết định biển đã được truyền đạt. Cần có ít nhất:

- Vị trí, hướng và phép chiếu của camera đang dùng.
- Phần thông tin bắt buộc trên biển, không chỉ tâm của toàn vật thể.
- Các lớp có thể che ở cả world space và screen space.
- Thời điểm biển cần hữu ích so với quyết định kế tiếp.
- Phương án khác khi người chơi không sử dụng được tín hiệu hình ảnh đó.

Không mặc định một mũi tên đặt trong thế giới là phương án hỗ trợ đầy đủ. Nó vẫn là thông tin thị giác. Với yêu cầu tiếp cận không dùng thị giác, cần một đường truyền ý nghĩa tương ứng, chẳng hạn mục tiêu có thể đọc bằng giọng và hướng dẫn di chuyển phù hợp; một tiếng “ting” chung chung không tự truyền đạt được tên lối đi.

## 3. Khóa hợp đồng trước khi sửa bố cục

Một bảng nhỏ giúp tránh tranh luận bằng ảnh chụp từ hai cấu hình khác nhau.

| Dữ liệu | Hợp đồng trong ví dụ | Khi tích hợp thật phải xác nhận |
| --- | --- | --- |
| Tọa độ thế giới | Mét; trục +X sang phải, +Y lên trên, camera mẫu nhìn +Z | Quy ước trục và transform của engine |
| Cơ sở camera | Ba vector đơn vị trực giao: right, up, forward | Camera hiện hành và transform cuối cùng của frame |
| Viewport | Pixel, gốc trên trái; có thể lệch khỏi gốc cửa sổ | Stretch, letterbox, split-screen, DPI và render scale |
| Safe rectangle | Hình chữ nhật pixel nằm trong viewport | Vùng an toàn thật cộng phần UI dành chỗ |
| Bảng biển | Mặt phẳng có tâm, hai trục mặt, pháp tuyến mặt trước, rộng/cao tính bằng mét | Mesh, glyph, backface, vật liệu và nội dung dịch |
| Khối che | AABB 3D kín, khai báo có chặn nhìn hay không | Collision mask không tự bằng độ che của vật liệu |
| Lớp che UI | Hình chữ nhật pixel trong cùng hệ viewport | Clip, opacity, panel động và thứ tự vẽ |
| Đồ trang trí | Các hộp bao screen space do người thiết kế khai báo | Không thay thế đo ảnh hay độ phức tạp cảm nhận |
| Revision | Camera và cảnh có số phiên bản | Snapshot phải cùng frame hoặc cùng hợp đồng ổn định |
| Thời gian | Mili giây, khoảng nửa mở [start, end) | Clock nguồn, render acknowledgement và thay đổi giữa frame |

**Safe rectangle không phải một phép thu nhỏ ảnh ngầm.** Nó là miền chấp nhận cho thông tin bắt buộc. Ví dụ viewport 1280×720 có vùng hữu ích `[24,24,1232,672]`: biển có thể vẫn được render ngoài vùng đó, nhưng mô hình không công nhận cơ hội xem đầy đủ.

Không tái sử dụng screen rectangle của camera cũ sau khi xoay, zoom, thay tỷ lệ khung hình hoặc mở menu. Có thể lưu kết quả cùng `sceneRev` và `cameraRev`; khi lệch phiên bản, trả `unknown`, không trả thành công theo dữ liệu cũ.

`unknown` không đồng nghĩa người chơi chắc chắn không thấy. Nó nghĩa là **hệ thống hiện không có bằng chứng hợp lệ để kết luận**. Hai câu đó khác nhau và dẫn đến cách sửa khác nhau: lỗi hình học cần chỉnh bố cục; lỗi bằng chứng cần lấy lại snapshot.

## 4. Bắt đầu từ quyết định, không bắt đầu từ vật trang trí

### 4.1. Viết câu hỏi của người chơi

Ở ngã rẽ nhà kính, nhiệm vụ có thể là “Mang túi hạt tới kho”. Câu hỏi cần được giải đáp trước ngã rẽ là “Lối nào dẫn tới kho?”. Người chơi chưa cần biết toàn bộ sơ đồ tưới nước, tên mọi loài cây hoặc lịch sử của công trình.

Có thể phân loại thông tin theo thời điểm dùng:

| Loại | Thời điểm cần | Cách thể hiện phù hợp |
| --- | --- | --- |
| Định hướng xa | Trước khi chọn một khu | Một hình khối lớn, riêng biệt, còn nhận ra khi chữ nhỏ |
| Xác nhận nhánh | Tại ngã rẽ hoặc ngay trước đó | Tên khu + biểu tượng thống nhất + mối liên hệ rõ với lối |
| Xác nhận đã đến | Sau khi qua cửa | Biển tên hoặc trạng thái hiện hành tại nơi đến |
| Hướng dẫn thao tác | Khi có thể tương tác | Gợi ý gắn với vật cụ thể, không quảng bá như điểm đến |
| Trang trí và kể chuyện | Khi người chơi tự nguyện dừng xem | Nội dung thứ cấp không tranh sự ưu tiên với biển định hướng |

Lỗi phổ biến là mọi biển đều dùng cùng cỡ, cùng ánh sáng và cùng chuyển động. Sự nhất quán về ngôn ngữ tốt, nhưng sự đồng hạng hoàn toàn khiến thông tin chính không còn dễ chọn.

### 4.2. Dấu hiệu phải thuộc về một không gian cụ thể

Một tấm biển đặt chính giữa hai cửa có thể dễ nhìn nhưng khó gán nghĩa. Hãy hỏi:

- Chữ và mũi tên chỉ về đúng nhánh hay chỉ đơn giản nằm gần nhánh?
- Khi nhìn từ chiều quay lại, quan hệ đó có còn đúng?
- Khi camera lệch sang một bên, biển có trông như thuộc cửa khác?
- Biển xác nhận sau cửa có cùng biểu tượng và từ ngữ không?
- Nếu nhánh bị khóa trong trạng thái hiện tại, biển có nói điều kiện thay vì tạo một lời hứa sai?

Đây là **tính nhất quán ngữ nghĩa của bố cục**, không phải bài toán chỉ về độ sáng. Tăng emission không sửa được mũi tên gắn nhầm cửa.

### 4.3. Khoảng trống dùng để phân cấp

Khoảng trống trong bài không có nghĩa là căn phòng phải trống. Nó là phần nền, đường viền hoặc vùng chuyển tiếp giúp tách thông tin chính khỏi các chi tiết cạnh tranh.

Ba kiểu thường có ích:

1. **Khoảng trống quanh vật:** tránh để lá, ống dẫn và vật thể khác cắt vào dáng bao của biển.
2. **Khoảng trống trên ảnh:** kiểm tra camera thực tế vì hai vật cách nhau xa trong world space vẫn có thể chồng hình.
3. **Khoảng trống về thời gian:** không phát một thông báo lớn đúng lúc biển cần được đọc.

Một phòng nhiều chi tiết vẫn có thể rõ nếu các chi tiết được nhóm theo cụm và để một vùng nền yên cho điểm cần chú ý. Một hành lang trống vẫn có thể khó đọc nếu cửa, bảng và tường dùng cùng hình dạng, giá trị sáng tối và tỷ lệ.

## 5. Từ mét sang pixel: kiểm tra đúng phép chiếu

### 5.1. Một mô hình phối cảnh có chủ ý đơn giản

Gọi:

- \(P\): điểm trên biển.
- \(C\): vị trí camera.
- \(\mathbf r,\mathbf u,\mathbf f\): ba vector camera phải, lên, trước.
- \(z=(P-C)\cdot\mathbf f\): độ sâu theo hướng nhìn.
- \(x_c=(P-C)\cdot\mathbf r\), \(y_c=(P-C)\cdot\mathbf u\).
- \(H\): chiều cao viewport theo pixel.
- \(F_y\): góc nhìn dọc, tính bằng radian.
- \(f_{px}=H/(2\tan(F_y/2))\): tiêu cự theo pixel.

Với camera đối xứng không lệch tâm trong mô hình:

\[
x_s=v_x+\frac{W}{2}+f_{px}\frac{x_c}{z},\qquad
y_s=v_y+\frac{H}{2}-f_{px}\frac{y_c}{z}.
\]

\((v_x,v_y)\) là gốc viewport. Dấu trừ của \(y_s\) đến từ screen space hướng xuống, trong khi trục lên của camera hướng lên.

Điểm nằm ngoài khoảng gần–xa của camera không được phép chia như một điểm nhìn thấy. Không dùng một tọa độ pixel thu được khi \(z<0\) để vẽ nhãn “trước mặt”.

Nếu biển cao \(h\), song song với mặt ảnh và cùng độ sâu, chiều cao chiếu xấp xỉ:

\[
h_{px}=f_{px}\frac{h}{z}.
\]

Ở viewport cao 720 px, góc nhìn dọc 60°, bảng cao 1 m tại độ sâu 8 m có:

\[
f_{px}\approx623.538,\qquad h_{px}\approx77.942.
\]

Chuyển bảng ra 20 m mà không đổi gì khác cho chiều cao khoảng 31.177 px. Tăng chiều rộng của toàn khung biển không làm nét chữ cao hơn nếu phần chữ vẫn giữ nguyên.

Các giá trị **48 px**, **18 px vùng đệm** và **0.65 phần trống** dùng bên dưới là tham số của một bài thử hình học tự đặt. Chúng **không phải ngưỡng khả năng đọc cho con người, không phải kích thước chữ theo XAG và không phải tiêu chuẩn cho mọi nền tảng**. Đặc biệt, 48 px là chiều cao của cả bảng bao, không phải chiều cao thân chữ.

### 5.2. Không đổi nhầm FOV ngang và dọc

Nếu khóa góc dọc mà đổi tỷ lệ viewport, phần thế giới lọt thêm ở hai bên khác với trường hợp khóa góc ngang. Với cấu hình mẫu, công thức dùng \(F_y\) rõ ràng. Khi tích hợp engine, hãy dùng ma trận chiếu cuối cùng thay vì suy theo một nhãn “FOV” chưa biết khóa trục nào. Tài liệu [Godot Camera3D](https://docs.godotengine.org/en/4.5/classes/class_camera3d.html) mô tả quan hệ giữa projection, `fov`, `keep_aspect`, viewport và các biên clipping.

Một biển vừa lọt ảnh 16:9 chưa chắc vẫn lọt ảnh hẹp hơn. Điều cần giữ là hợp đồng thông tin, không phải một tập tọa độ pixel chụp ở một máy.

### 5.3. Kiểm tra vùng mang thông tin, không chỉ tâm

Tâm bảng ở trong ảnh nhưng chữ cuối dòng bị cắt vẫn là lỗi. Bốn góc bảng ở trong ảnh chưa chứng minh dấu tiếng Việt trong font thật không tràn khỏi nền. Mô hình dùng hộp bao của các mẫu mặt phẳng để bắt lỗi thô; bản dựng cần đo phần chữ thật và khoảng thở quanh nó.

Với biển nghiêng:

- Tính các góc từ hai trục của mặt biển trong world space.
- Chiếu từng góc, không lấy `world width × một hệ số` duy nhất.
- Phân biệt quay mặt sau với mặt trước bị nghiêng.
- Không tự động coi bật `double_sided` là cách sửa ngữ nghĩa: người chơi có thể thấy mặt sau nhưng mũi tên hoặc chữ cần được thiết kế phù hợp.

Một bảng có pháp tuyến gần vuông góc với hướng về camera có thể tạo một dải chiếu rất mỏng. Hàm mẫu yêu cầu cos góc mặt trước ít nhất 0.5 để loại cấu hình quá xiên trong **mô hình**; nhận biết chữ trên bề mặt nghiêng vẫn cần kiểm tra thực tế.

## 6. Che khuất trong thế giới và che khuất trên màn hình

### 6.1. Ba loại “vật cản” không nên nhập làm một

| Loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Vật cản di chuyển | Robot có đi qua được không? | Một collider thấp |
| Vật che ảnh | Pixel của thông tin có bị phủ không? | Tán cây không có collider nhưng chắn chữ |
| Lớp giao diện | UI có phủ vùng cần nhìn không? | Cửa sổ nhiệm vụ, phụ đề, bàn phím ảo |

Một tấm kính có collider có thể không che biển. Một khối lá chỉ trang trí có thể không chặn robot nhưng lại che gần hết biển. Một vật liệu trong suốt có thể gây khúc xạ hoặc mờ đến mức khó đọc dù mô hình khai báo “không opaque”.

Trong mã ví dụ, `opaque:false` chỉ có nghĩa **khối proxy đó không chặn phép kiểm tra**. Nó không mô phỏng độ truyền sáng, alpha clipping hay vật liệu của renderer.

### 6.2. Đoạn camera–mẫu và quy ước tiếp xúc

Mỗi điểm mẫu trên mặt bảng tạo một đoạn hữu hạn từ camera tới điểm đó. Khối nằm sau điểm cuối không được coi là che bảng. Camera nằm trong một khối opaque là tình huống không hợp lệ cho cơ hội nhìn, ngay cả khi điểm cuối ở ngoài.

Thuật toán slab bên dưới cắt khoảng tham số \([0,1]\) theo ba trục của hộp. Nếu ba khoảng không có giao chung, đoạn không gặp hộp. Trong mô hình, **chạm biên cũng tính là bị che** để tránh việc một mẫu đúng trên mép khối được công nhận quá dễ.

Đó là quy ước kiểm thử bảo thủ, không phải khẳng định về mọi rasterizer. Sai số số thực, độ dày hình học, mặt một phía và lỗ trên lá đều cần xử lý đúng engine nếu đưa vào sản phẩm.

### 6.3. Một tia giữa bảng là quá ít; chín tia vẫn chưa phải ảnh

Bài dùng lưới 3×3 trên bảng: bốn góc, bốn trung điểm cạnh và tâm. Chín mẫu giúp phát hiện một giá cây che cột giữa. Tuy nhiên một dải lá mảnh có thể nằm giữa các mẫu mà vẫn phủ một nét chữ quan trọng.

Kết quả “9/9 mẫu thoáng” chỉ là **witness hình học rời rạc**. Muốn bảo đảm cả vùng chữ không bị che, có thể cần mẫu dày hơn, kiểm tra thể tích/bề mặt hoặc phân tích ảnh render phù hợp. Không có thao tác tăng số mẫu hữu hạn nào tự chứng minh người chơi đã đọc.

Một lựa chọn thực dụng ở blockout là dành một vùng nền không có đồ che và kiểm tra các vị trí camera đại diện. Sau đó, khi thêm cây cối và hoạt ảnh, chạy lại trường hợp đã ghi, chứ không cho rằng hình khối xám đã bảo chứng cho bản art cuối.

### 6.4. Đừng lấy render culling làm luật hiển thị thông tin

[Godot occlusion culling](https://docs.godotengine.org/en/4.5/tutorials/3d/occlusion_culling.html) là cơ chế bỏ bớt hình học bị che để giảm việc render; cách thử hộp bao phục vụ hiệu năng không phải phép đo người chơi nhận biết. Không xây quyết định “đã giới thiệu biển” chỉ từ việc một mesh có được gửi vẽ hay không.

Một mesh có thể được vẽ nhưng chữ bị HUD phủ. Một mesh có thể không được culling dù bảng chỉ lộ một mảnh. Phân biệt công cụ tối ưu renderer với bằng chứng truyền đạt thông tin giúp tránh một phụ thuộc sai tầng.

## 7. Khoảng trống cần được đo quanh điều cần đọc

### 7.1. Một số đo nhỏ và giới hạn rõ ràng

Mô hình tạo một vành đệm quanh hộp bao bảng trên màn hình. Vùng lõi là hộp bảng; vùng ngoài là hộp đã nới rộng rồi cắt theo viewport. Vành là phần ngoài trừ lõi.

Gọi \(A_h\) là diện tích vành, \(A_d\) là hợp các proxy trang trí trong vành:

\[
E=1-\frac{A_d}{A_h}.
\]

\(E=1\) nghĩa là không proxy trang trí nào phủ vành đã khai báo. \(E=0\) nghĩa là toàn vành bị các proxy phủ. Nếu không còn diện tích vành hợp lệ, kết quả là thiếu bằng chứng, không tự cho \(E=1\).

**Không cộng diện tích từng hộp một cách độc lập.** Hai hộp chồng nhau phải dùng diện tích hợp, nếu không một vật bị ghi hai lần sẽ làm bố cục “bận gấp đôi”. Ví dụ mã dùng phân lát theo trục X và gộp các khoảng Y.

Với lõi \([10,10,20,20]\), đệm 10 px, viewport \([0,0,40,40]\), vành có diện tích \(1600-400=1200\) px². Một dải trang trí \([0,0,10,40]\) phủ 400 px² của vành, nên \(E=2/3\). Ghi dải đó hai lần không đổi kết quả.

### 7.2. Số đo không hiểu ảnh

Một nền chỉ có một họa tiết răng cưa rất tương phản có thể khó đọc hơn nhiều khối mờ. Hai vùng có cùng \(E\) có thể khác nhau về đường viền, chuyển động, độ sáng, nghĩa và độ quen thuộc.

Vì vậy số đo chỉ hữu ích để:

- So sánh một thay đổi bố cục trong cùng bộ proxy.
- Bắt lỗi một nhóm trang trí vô tình lấn vào vùng đã dành cho biển.
- Tạo regression test khi thay camera hoặc đổi art.
- Ghi rõ khu vực nào cần xem bằng mắt trong bản dựng.

Nó không đo entropy ảnh, không mô phỏng thị giác và không phải điểm accessibility. Thay vì tối ưu toàn màn để đạt một tỷ lệ trống duy nhất, hãy giữ các vùng ưu tiên cho từng nhiệm vụ.

### 7.3. Làm rõ bằng cấu trúc trước hiệu ứng

Một thứ tự sửa tiết kiệm:

1. Đưa biển tới chỗ liên hệ rõ với nhánh.
2. Bỏ vật cắt dáng biển hoặc đặt nền yên.
3. Chỉnh tỷ lệ, cao độ và hướng mặt biển.
4. Chỉnh camera hoặc điểm người chơi đứng để quyết định.
5. Thêm nét nhận diện nhất quán: biểu tượng, hình khối, nhãn.
6. Chỉ sau đó mới cân nhắc outline, ánh sáng hoặc một phản hồi phụ phù hợp.

Không phải lúc nào cũng dùng đủ sáu bước. Mục đích là tránh giải quyết mọi lỗi bằng ánh sáng nhấp nháy hoặc một marker luôn xuyên tường. Marker có thể là một lựa chọn hỗ trợ tốt, nhưng nó phải truyền đạt đúng trạng thái và không làm nhầm quan hệ không gian.

## 8. Khoảng trống về thời gian và bằng chứng cơ hội xem

### 8.1. Một frame đẹp không đủ cho cả đoạn đường

Biển có thể rõ trong một frame rồi bị thân cây phủ ngay khi camera theo robot. Hoặc cửa sổ thông báo hiện đúng lúc robot bước tới ngã rẽ. Một ảnh editor chọn tay không cho biết tình huống đó.

Trước một điểm quyết định, hãy định nghĩa:

- Cửa sổ thời gian mà thông tin còn có ích.
- Các trạng thái camera hợp lệ.
- Thời gian liên tục tối thiểu mà **mô hình thiết kế** muốn dành cho cơ hội xem.
- Cách xử lý khoảng không có dữ liệu hoặc dữ liệu phiên bản cũ.
- Lối hồi phục nếu người chơi bỏ qua thông tin.

Bài dùng 600 ms liên tục như một yêu cầu thử của case, không gọi đây là thời gian đọc chuẩn. Một biển gồm một biểu tượng quen thuộc và một bảng hướng dẫn nhiều dòng cần cách kiểm tra khác nhau. Ngay cả 600 ms ảnh tốt cũng không chứng minh người chơi đang chú ý.

### 8.2. Cộng thời gian bằng hợp khoảng, không cộng bản tin

Nếu hai hệ thống cùng báo đoạn 1000–1700 ms là thoáng, không được cộng thành 1400 ms. Nếu có một khoảng `unknown` nằm giữa hai đoạn, không được nối chúng thành một cơ hội liên tục.

Hàm `auditSpans` làm ba việc:

1. Cắt mọi khoảng theo thời hạn quyết định.
2. Chỉ công nhận đoạn mà có bằng chứng `model_pass` cùng revision, không bị bằng chứng mâu thuẫn phủ lên.
3. Tính tổng thời gian tốt và đoạn tốt liên tục dài nhất riêng biệt.

Ví dụ:

| Khoảng, ms | Trạng thái |
| --- | --- |
| [0,400) | Mô hình không đạt |
| [400,900) | Mô hình đạt |
| [900,1000) | Không biết |
| [1000,1700) | Mô hình đạt |
| [1000,1700) | Bản ghi trùng của cùng bằng chứng |

Hạn quyết định là 1600 ms. Đoạn cuối chỉ được tính tới 1600. Tổng tốt là \(500+600=1100\) ms; đoạn liên tục dài nhất là 600 ms. Đòi 601 ms sẽ không đạt, không làm tròn để che lỗi biên.

### 8.3. Điều kiện mạnh của interval witness

Một bản ghi \([a,b)\) trong chương trình khẳng định cấu hình mô hình ổn định **suốt khoảng đó**, không chỉ tại hai đầu. Không được lấy hai frame cách nhau nửa giây rồi tự suy rằng không có vật nào đi ngang ở giữa.

Trong engine, có thể giảm yêu cầu xuống các khoảng nhỏ được xác nhận theo frame, hoặc dùng một cơ chế theo dõi biến đổi bảo thủ. Nếu bỏ frame, mất callback, mở menu hoặc thay camera, ghi phần chưa biết. Dữ liệu thiếu không tự biến thành lỗi người chơi.

Khi chỉ có mẫu tại các thời điểm riêng, báo “số snapshot đạt” thay vì gọi nó là “thời gian phơi lộ liên tục”. Chọn tên báo cáo đúng dữ liệu quan trọng hơn việc tạo một con số lớn.

## 9. Ví dụ hoàn chỉnh: sửa biển kho hạt giống mà không mở to cả căn phòng

### 9.1. Dữ kiện và đầu ra cần có

Robot đi tới một ngã rẽ ảo. Biển “Kho hạt giống” xác nhận một cửa. Camera mẫu đứng tại \((0,1.6,0)\), nhìn +Z, viewport 1280×720, góc dọc 60°, gần 0.1 m, xa 30 m. Vùng hữu ích cách mỗi mép 24 px.

Biển là bảng phẳng rộng 2 m, cao 1 m, tâm \((0,1.6,8)\), ngang theo +X, lên theo +Y, mặt trước hướng −Z. Trong snapshot ban đầu không có lớp che UI hoặc trang trí khai báo. Mọi revision khớp.

Bộ thử cần xuất:

- Trạng thái `model_pass/model_fail/unknown` và nguyên nhân.
- Số mẫu mặt bảng không bị che trong chín mẫu.
- Chiều cao hộp chiếu theo pixel.
- Tỷ lệ bị HUD phủ và tỷ lệ vành trống.
- Tổng và đoạn liên tục dài nhất của cơ hội mô hình trước hạn quyết định.

Đây là đầu ra dành cho người thiết kế, không phải một HUD bắt người chơi đọc số đo kỹ thuật.

**Sản phẩm đầu-cuối:** Chương trình tự chứa ở mục 10 nhận đúng cấu hình này, thêm từng thay đổi độc lập rồi xuất báo cáo JSON và tự kiểm tra. Bộ nghiệm thu của case phải giữ được cả baseline đạt lẫn các trường hợp không đạt/không biết: biển gốc 9/9 mẫu và cao khoảng 77.942 px; thêm giá cây còn 6/9; đưa riêng biển ra 20 m còn khoảng 31.177 px; dữ liệu camera cũ trả `unknown`; cửa sổ cơ hội mẫu cho tổng 1100 ms nhưng đoạn liên tục dài nhất chỉ 600 ms. Đầu ra chạy được được in đầy đủ ngay dưới mã, còn bốn lý do thiết kế và các đánh đổi nằm ở mục 9.4. Không gộp các thay đổi độc lập để tạo một kết quả có vẻ tốt hơn.

### 9.2. Lỗi giá cây che giữa

Thêm một khối proxy opaque với min \((-0.2,1.4,3)\), max \((0.2,1.8,3.5)\). Ở độ sâu 3 m, các đoạn tới cột giữa của bảng vẫn có X=0; Y của ba mẫu nằm trong khoảng khối. Ba mẫu cột giữa bị chặn, còn sáu mẫu ở hai bên không bị chặn.

Kết quả đúng của case là 6/9 mẫu thoáng và `blocked_samples`, dù cả hộp bảng vẫn ở trong ảnh. Có thể sửa bằng:

- Đổi vị trí giá cây trang trí.
- Đặt biển vào mảng nền khác của cùng nhánh.
- Điều chỉnh điểm dừng/điểm camera ở khu quyết định.
- Thay bố cục cụm cây khi vẫn giữ chức năng không gian của phòng.

Không có đáp án duy nhất; cần giữ liên hệ đúng giữa biển và nhánh. Cách “sửa” đẩy biển vào cửa bên cạnh có thể làm số đo tốt hơn nhưng thông tin sai hơn.

### 9.3. Lỗi giải quyết nhầm bằng khoảng cách

Nếu chuyển biển tới 20 m, nó còn khoảng 31.177 px cao và không đạt ngưỡng panel 48 px của bộ thử. Vùng ảnh trống hơn không tự bù cho bảng quá nhỏ.

Hai thay đổi độc lập có thể cho cùng chiều cao bao: tăng bảng hoặc đưa bảng lại gần. Chúng không nhất thiết cho cùng trải nghiệm: tỷ lệ chữ, hướng mặt, quan hệ với cửa, khoảng trống và góc camera vẫn phải xem lại.

### 9.4. Bốn lựa chọn thiết kế và đánh đổi

| Lựa chọn | Lợi ích mong muốn | Cái giá hoặc trường hợp cần kiểm tra |
| --- | --- | --- |
| Để một vùng nền yên quanh biển | Bớt cạnh tranh thị giác mà không bỏ hết trang trí | Vẫn có thể quá nhỏ hoặc dùng từ khó hiểu |
| Đặt biển trước điểm rẽ | Có cơ hội chuẩn bị quyết định | Người chơi có thể đi qua khi đang nhìn việc khác; cần xác nhận sau rẽ |
| Giữ biểu tượng kho nhất quán | Liên kết tín hiệu từ xa, tại cửa và trong mục tiêu | Biểu tượng mới vẫn cần tên/giới thiệu; không chỉ mã màu |
| Cung cấp mục tiêu hoặc gợi ý bổ sung | Có đường hồi phục khi biển không sử dụng được | Phải giữ thông tin đúng, điều khiển được và không tự tiết lộ nhánh tùy chọn trái thiết kế |

Tách **sửa bố cục** với **thêm hỗ trợ** giúp làm cả hai tốt hơn. Không dùng một tùy chọn hỗ trợ để bỏ qua lỗi biển gắn nhầm cửa. Cũng không ép mọi người sử dụng cùng một tín hiệu chỉ vì blockout đã đạt hình học.

### 9.5. Luồng kiểm tra

```mermaid
flowchart TD
    A["Chọn quyết định cần hỗ trợ"] --> B["Lấy snapshot camera và cảnh cùng revision"]
    B --> C{"Dữ liệu hợp lệ?"}
    C -- "Không" --> U["Ghi unknown và lấy lại dữ liệu"]
    C -- "Có" --> D["Kiểm tra ảnh chiếu và mặt biển"]
    D --> E["Kiểm tra mẫu bị che và lớp HUD"]
    E --> F["Kiểm tra vùng nền và cơ hội theo thời gian"]
    F --> G{"Mô hình đạt?"}
    G -- "Không" --> H["Sửa một giả thuyết bố cục và chạy lại"]
    H --> B
    G -- "Có" --> I["Xem build thật và kiểm tra nhiệm vụ"]
    I --> J["Ghi phát hiện, hiểu và lối hồi phục riêng"]
```

Sơ đồ mô tả quy trình, không phải một bộ pipeline đo thị giác đã có sẵn trong engine.

## 10. Chạy mô hình số độc lập

Lưu đoạn dưới thành `greenhouse-readability.cjs` trên máy học tập của bạn rồi chạy `node greenhouse-readability.cjs`. Không cần cài package. Mã không mở cửa sổ, không vẽ ảnh, không phát âm thanh và không thu dữ liệu người chơi.

Hàm hình học nội bộ nhận dữ liệu đã đi qua các kiểm tra của `evaluate`; các hàm kiểm thử trực tiếp dùng fixture hợp lệ. Tham số `policy` là cấu hình tin cậy của ví dụ, không phải một schema nhận JSON tùy ý từ bên ngoài. Nếu biến mô hình thành công cụ thật, cần kiểm tra riêng cả cấu hình, độ lớn dữ liệu và ngân sách tính toán.

`unionArea` cắt theo tọa độ các cạnh nên phù hợp bộ proxy nhỏ dùng để học. Đây không phải thuật toán GPU, không phải benchmark xử lý hàng triệu hộp và không phải một bộ kiểm tra toàn bộ màn chơi 3D.

```javascript
"use strict";
let checks = 0;
function ok(x, label = "assert") {
  checks++;
  if (!x) throw new Error(label);
}
function near(a, b, label) {
  ok(Number.isFinite(a) && Math.abs(a - b) <= 1e-7, label);
}
function reject(fn, label) {
  let thrown = false;
  try { fn(); } catch { thrown = true; }
  ok(thrown, label);
}
const V = (x, y, z) => [x, y, z];
const add = (a, b) => a.map((x, i) => x + b[i]);
const sub = (a, b) => a.map((x, i) => x - b[i]);
const mul = (a, s) => a.map(x => x * s);
const dot = (a, b) => a.reduce((sum, x, i) => sum + x * b[i], 0);
const len = a => Math.hypot(...a);
function num(x) {
  if (!Number.isFinite(x) || Math.abs(x) > 1e6) throw Error("number");
}
function vector(v) {
  if (!Array.isArray(v) || v.length !== 3) throw Error("vector");
  v.forEach(num);
}
function unit(v) {
  vector(v);
  if (Math.abs(len(v) - 1) > 1e-8) throw Error("unit");
}
function revision(x) {
  if (!Number.isSafeInteger(x) || x < 0) throw Error("revision");
}
function rect(x) {
  if (!Array.isArray(x) || x.length !== 4) throw Error("rect");
  x.forEach(num);
  if (x[2] <= 0 || x[3] <= 0) throw Error("rect_size");
}
function area(r) { return r ? r[2] * r[3] : 0; }
function intersection(a, b) {
  const x0 = Math.max(a[0], b[0]), y0 = Math.max(a[1], b[1]);
  const x1 = Math.min(a[0] + a[2], b[0] + b[2]);
  const y1 = Math.min(a[1] + a[3], b[1] + b[3]);
  return x1 > x0 && y1 > y0 ? [x0, y0, x1-x0, y1-y0] : null;
}
function contains(a, b) {
  return b[0] >= a[0] && b[1] >= a[1] &&
    b[0]+b[2] <= a[0]+a[2] && b[1]+b[3] <= a[1]+a[3];
}
// Exact union for the supplied axis-aligned screen rectangles, not an image metric.
function unionArea(rects) {
  rects.forEach(rect);
  const xs = [...new Set(rects.flatMap(r => [r[0], r[0]+r[2]]))]
    .sort((a,b) => a-b);
  let sum = 0;
  for (let i=0; i+1<xs.length; i++) {
    const left=xs[i], right=xs[i+1];
    const ys=rects.filter(r => r[0]<right && r[0]+r[2]>left)
      .map(r => [r[1],r[1]+r[3]]).sort((a,b)=>a[0]-b[0]);
    let covered=0, lo=0, hi=0, started=false;
    for (const y of ys) {
      if (!started) { [lo,hi]=y; started=true; }
      else if (y[0] <= hi) hi=Math.max(hi,y[1]);
      else { covered+=hi-lo; [lo,hi]=y; }
    }
    if (started) covered+=hi-lo;
    sum+=(right-left)*covered;
  }
  return sum;
}
function clippedUnion(rects, clip) {
  return unionArea(rects.map(r=>intersection(r,clip)).filter(Boolean));
}
function camera(c) {
  vector(c.pos); unit(c.right); unit(c.up); unit(c.forward);
  if (Math.abs(dot(c.right,c.up))>1e-8 ||
      Math.abs(dot(c.right,c.forward))>1e-8 ||
      Math.abs(dot(c.up,c.forward))>1e-8) throw Error("basis");
  rect(c.viewport); rect(c.safe); revision(c.rev);
  num(c.fovY); num(c.near); num(c.far);
  if (c.fovY<10 || c.fovY>140 || c.near<=0 ||
      c.far<=c.near || !contains(c.viewport,c.safe)) throw Error("camera");
}
function project(c, p) {
  const q=sub(p,c.pos), z=dot(q,c.forward);
  if (z<c.near || z>c.far) return null;
  const f=c.viewport[3]/(2*Math.tan(c.fovY*Math.PI/360));
  return [
    c.viewport[0]+c.viewport[2]/2+f*dot(q,c.right)/z,
    c.viewport[1]+c.viewport[3]/2-f*dot(q,c.up)/z,
    z
  ];
}
function sign(s) {
  vector(s.center); unit(s.u); unit(s.v); unit(s.normal);
  if (Math.abs(dot(s.u,s.v))>1e-8 ||
      Math.abs(dot(s.u,s.normal))>1e-8 ||
      Math.abs(dot(s.v,s.normal))>1e-8) throw Error("sign_basis");
  num(s.width); num(s.height); revision(s.sceneRev);
  if(s.width<=0 || s.height<=0) throw Error("sign_size");
}
function samples(s) {
  const points=[];
  for(const y of [-0.5,0,0.5]) for(const x of [-0.5,0,0.5]) {
    points.push(add(s.center,add(mul(s.u,x*s.width),mul(s.v,y*s.height))));
  }
  return points;
}
function box(b) {
  vector(b.min); vector(b.max);
  if(b.min.some((x,i)=>x>=b.max[i])) throw Error("box");
  if(typeof b.opaque!=="boolean") throw Error("opacity");
}
// Closed segment versus closed AABB. Touching counts as blocked in this model.
function segmentBlocked(a, b, obstacle) {
  let enter=0, leave=1;
  const d=sub(b,a);
  for(let i=0;i<3;i++) {
    if(d[i]===0) {
      if(a[i]<obstacle.min[i] || a[i]>obstacle.max[i]) return false;
    } else {
      let t0=(obstacle.min[i]-a[i])/d[i];
      let t1=(obstacle.max[i]-a[i])/d[i];
      if(t0>t1) [t0,t1]=[t1,t0];
      enter=Math.max(enter,t0); leave=Math.min(leave,t1);
      if(enter>leave) return false;
    }
  }
  return true;
}
function emptyHalo(core, margin, decorations, viewport) {
  rect(core); rect(viewport); num(margin);
  decorations.forEach(rect);
  if(margin<=0) throw Error("margin");
  const outer=intersection([
    core[0]-margin,core[1]-margin,core[2]+2*margin,core[3]+2*margin
  ],viewport);
  const inner=intersection(core,viewport);
  const haloArea=area(outer)-area(inner);
  if(!outer || haloArea<=1e-8) return null;
  const occupied=clippedUnion(decorations,outer)-
    (inner?clippedUnion(decorations,inner):0);
  return Math.max(0,Math.min(1,1-occupied/haloArea));
}
const policy=Object.freeze({heightPx:48,clearSamples:9,
  minFacing:0.5,maxHudFraction:0,haloMarginPx:18,minEmptyHalo:0.65});
function evaluate(c,s,w,p=policy) {
  camera(c); sign(s);
  revision(w.sceneRev); revision(w.cameraRev);
  for(const key of ["blockers","hud","decor"]) {
    if(!Array.isArray(w[key])) throw Error("world_list");
  }
  w.blockers.forEach(box); w.hud.forEach(rect); w.decor.forEach(rect);
  // Policy is fixed and trusted for this standalone teaching model.
  if(w.sceneRev!==s.sceneRev || w.cameraRev!==c.rev)
    return {status:"unknown",reasons:["stale_snapshot"]};
  const toEye=sub(c.pos,s.center), distance=len(toEye);
  if(distance===0) return {status:"model_fail",reasons:["eye_on_sign"]};
  const facing=dot(s.normal,mul(toEye,1/distance));
  const worldSamples=samples(s), screen=worldSamples.map(v=>project(c,v));
  if(screen.some(x=>x===null))
    return {status:"model_fail",reasons:["depth_clip"]};
  const xs=screen.map(x=>x[0]), ys=screen.map(x=>x[1]);
  const bounds=[Math.min(...xs),Math.min(...ys),
    Math.max(...xs)-Math.min(...xs),Math.max(...ys)-Math.min(...ys)];
  if(area(bounds)<=1e-8)
    return {status:"model_fail",reasons:["degenerate_projection"]};
  const clear=worldSamples.filter(v =>
    !w.blockers.some(b=>b.opaque&&segmentBlocked(c.pos,v,b))).length;
  const hudFraction=clippedUnion(w.hud,bounds)/area(bounds);
  const halo=emptyHalo(bounds,p.haloMarginPx,w.decor,c.viewport);
  const reasons=[];
  if(!contains(c.safe,bounds)) reasons.push("outside_safe");
  if(facing<p.minFacing) reasons.push("back_or_oblique");
  if(bounds[3]<p.heightPx) reasons.push("small_panel");
  if(clear<p.clearSamples) reasons.push("blocked_samples");
  if(hudFraction>p.maxHudFraction) reasons.push("hud_overlap");
  if(halo===null || halo<p.minEmptyHalo) reasons.push("busy_halo");
  return {status:reasons.length?"model_fail":"model_pass",reasons,
    clear,total:worldSamples.length,heightPx:bounds[3],hudFraction,
    emptyHalo:halo,bounds};
}
// A span asserts a stable model state throughout [start,end), not just at its endpoints.
// Overlapping contradictory or stale evidence is treated conservatively.
function auditSpans(spans,deadline,requiredMs,sceneRev,cameraRev) {
  num(deadline);num(requiredMs);revision(sceneRev);revision(cameraRev);
  if(deadline<=0||requiredMs<=0||!Array.isArray(spans)) throw Error("time");
  for(const s of spans) {
    num(s.start);num(s.end);revision(s.sceneRev);revision(s.cameraRev);
    if(s.start<0 || s.end<=s.start ||
       !["model_pass","model_fail","unknown"].includes(s.status))
      throw Error("span");
  }
  const xs=[...new Set([0,deadline,...spans.flatMap(s=>
    [Math.min(s.start,deadline),Math.min(s.end,deadline)])])]
    .sort((a,b)=>a-b);
  let total=0,run=0,maxRun=0;
  for(let i=0;i+1<xs.length;i++) {
    const a=xs[i],b=xs[i+1];
    const cover=spans.filter(s=>s.start<b && s.end>a);
    const good=cover.length>0 && cover.every(s=>
      s.status==="model_pass" && s.sceneRev===sceneRev && s.cameraRev===cameraRev);
    if(good) { total+=b-a;run+=b-a;maxRun=Math.max(maxRun,run); }
    else run=0;
  }
  return {goodTotalMs:total,maxContinuousMs:maxRun,
    opportunity:maxRun>=requiredMs};
}
const cam={pos:V(0,1.6,0),right:V(1,0,0),up:V(0,1,0),
  forward:V(0,0,1),viewport:[0,0,1280,720],safe:[24,24,1232,672],
  fovY:60,near:0.1,far:30,rev:3};
const panel={center:V(0,1.6,8),u:V(1,0,0),v:V(0,1,0),
  normal:V(0,0,-1),width:2,height:1,sceneRev:7};
const world={sceneRev:7,cameraRev:3,blockers:[],hud:[],decor:[]};
const copy=x=>JSON.parse(JSON.stringify(x));
const base=evaluate(cam,panel,world);
ok(base.status==="model_pass","baseline");
near(base.heightPx,720/(2*Math.tan(Math.PI/6))/8,"height");
near(base.emptyHalo,1,"empty baseline");
ok(base.clear===9 && base.hudFraction===0,"baseline samples");
const shelf={min:V(-0.2,1.4,3),max:V(0.2,1.8,3.5),opaque:true};
const blocked=evaluate(cam,panel,{...world,blockers:[shelf]});
ok(blocked.clear===6 && blocked.reasons.includes("blocked_samples"),"shelf");
const transparent=evaluate(cam,panel,{...world,blockers:[{...shelf,opaque:false}]});
ok(transparent.clear===9,"nonblocking proxy");
const distant=evaluate(cam,{...panel,center:V(0,1.6,20)},world);
ok(distant.reasons.includes("small_panel"),"distant panel");
near(distant.heightPx,base.heightPx*8/20,"distance scaling");
const halfHud=[base.bounds[0],base.bounds[1],base.bounds[2]/2,base.bounds[3]];
near(evaluate(cam,panel,{...world,hud:[halfHud,halfHud]}).hudFraction,0.5,"hud union");
near(emptyHalo([10,10,20,20],10,[[0,0,10,40],[0,0,10,40]],[0,0,40,40]),2/3,"halo union");
near(emptyHalo([10,10,20,20],10,[[0,0,10,40],[0,0,40,10]],[0,0,40,40]),5/12,"overlap corner");
ok(evaluate(cam,panel,{...world,cameraRev:4}).status==="unknown","camera stale");
ok(evaluate(cam,{...panel,sceneRev:8},world).status==="unknown","scene stale");
ok(evaluate(cam,{...panel,center:V(0,1.6,-8)},world).reasons[0]==="depth_clip","behind");
ok(evaluate(cam,{...panel,normal:V(0,0,1)},world).reasons.includes("back_or_oblique"),"back");
ok(evaluate(cam,{...panel,center:V(20,1.6,8)},world).reasons.includes("outside_safe"),"outside");
ok(segmentBlocked(V(0,0,0),V(0,0,10),{min:V(0,-1,4),max:V(1,1,5)}),"touch");
ok(!segmentBlocked(V(0,0,0),V(0,0,3),{min:V(-1,-1,4),max:V(1,1,5)}),"beyond endpoint");
ok(segmentBlocked(V(0,0,4.5),V(0,0,3),{min:V(-1,-1,4),max:V(1,1,5)}),"inside");
reject(()=>evaluate({...cam,fovY:0},panel,world),"fov");
reject(()=>evaluate({...cam,up:V(1,0,0)},panel,world),"basis");
reject(()=>evaluate(cam,{...panel,width:0},world),"width");
reject(()=>evaluate(cam,panel,{...world,hud:[[0,0,0,20]]}),"invalid hud");
reject(()=>evaluate(cam,panel,{...world,blockers:[{...shelf,opaque:"yes"}]}),"opacity");
const span=(start,end,status="model_pass",sceneRev=7,cameraRev=3)=>
  ({start,end,status,sceneRev,cameraRev});
const fixture=[span(0,400,"model_fail"),span(400,900),
  span(900,1000,"unknown"),span(1000,1700),span(1000,1700)];
const exposure=auditSpans(fixture,1600,600,7,3);
ok(exposure.goodTotalMs===1100 && exposure.maxContinuousMs===600 &&
  exposure.opportunity,"span fixture");
ok(!auditSpans(fixture,1600,601,7,3).opportunity,"not rounded");
ok(auditSpans([span(0,400),span(400,800)],800,800,7,3).opportunity,"touching spans");
ok(auditSpans([span(0,400),span(401,801)],801,800,7,3).maxContinuousMs===400,"gap");
ok(!auditSpans([span(0,800,"model_pass",8)],800,600,7,3).opportunity,"stale span");
ok(auditSpans([span(0,800),span(300,500,"unknown")],800,600,7,3).goodTotalMs===600,"conflict");
ok(!auditSpans([span(0,800),span(300,500,"unknown")],800,600,7,3).opportunity,"split");
reject(()=>auditSpans([span(2,1)],1000,600,7,3),"bad span");
for(let i=0;i<240;i++) {
  const shift=V((i%13)-6,(i%7)-3,(i%11)-5);
  const c={...cam,pos:add(cam.pos,shift)};
  const s={...panel,center:add(panel.center,shift)};
  const w={...world,blockers:[{
    ...shelf,min:add(shelf.min,shift),max:add(shelf.max,shift)}]};
  const a=evaluate(c,s,world),b=evaluate(c,s,w);
  near(a.heightPx,base.heightPx,"translation");
  ok(a.status==="model_pass" && b.clear===6,"translation visibility");
  const ox=i%17,oy=i%19;
  const offset={...cam,viewport:[ox,oy,1280,720],safe:[ox+24,oy+24,1232,672]};
  const o=evaluate(offset,panel,world);
  near(o.bounds[0],base.bounds[0]+ox,"viewport x");
  near(o.bounds[1],base.bounds[1]+oy,"viewport y");
  near(o.heightPx,base.heightPx,"viewport height");
  const r=[[0,0,20,20],[10,5,20,20],[10,5,20,20]];
  near(unionArea(r),650,"union value");
  near(unionArea([...r].reverse()),unionArea(r),"union ordering");
  const dup=Array.from({length:1+i%9},()=>span(100,900));
  const e=auditSpans(dup,1000,800,7,3);
  ok(e.goodTotalMs===800&&e.maxContinuousMs===800,"duplicate spans");
}
console.log(JSON.stringify({
  baseline:{status:base.status,clear:base.clear,heightPx:+base.heightPx.toFixed(3)},
  shelf:{status:blocked.status,clear:blocked.clear},
  distant:{status:distant.status,heightPx:+distant.heightPx.toFixed(3)},
  exposure,checks
},null,2));
```

Kết quả của đúng chương trình trên:

```json
{
  "baseline": {
    "status": "model_pass",
    "clear": 9,
    "heightPx": 77.942
  },
  "shelf": {
    "status": "model_fail",
    "clear": 6
  },
  "distant": {
    "status": "model_fail",
    "heightPx": 31.177
  },
  "exposure": {
    "goodTotalMs": 1100,
    "maxContinuousMs": 600,
    "opportunity": true
  },
  "checks": 1952
}
```

### 10.1. Vì sao các kiểm tra có ý nghĩa

Bộ thử không chỉ chụp một đầu ra đẹp:

- **Tịnh tiến cả camera, biển và vật cản:** kết quả hình học tương đối phải giữ nguyên. Điều này bắt nhiều lỗi dùng world position như local position.
- **Dời gốc viewport:** hộp chiếu phải dời đúng số pixel, không đổi kích thước. Đây là lỗi dễ gặp khi công cụ chỉ được thử ở viewport gốc \((0,0)\).
- **Đảo thứ tự hộp và lặp hộp:** diện tích hợp không phụ thuộc thứ tự hoặc bản ghi trùng.
- **Lặp khoảng thời gian:** không tạo thêm thời gian cơ hội.
- **Khoảng thiếu 1 ms:** phải cắt tính liên tục thay vì nối qua dữ liệu chưa biết.
- **Revision không khớp:** không được tái dùng một thành công từ camera/cảnh cũ.
- **Vật nằm sau biển:** không được chặn đoạn hữu hạn.
- **Camera ở trong khối:** không được công nhận vì thuật toán bỏ mất điểm bắt đầu.

Số lượng assertions cho biết có những trường hợp cụ thể đã chạy, không cho biết tỷ lệ bao phủ mọi không gian 3D. Các vòng lặp là dữ liệu xác định để tái hiện lỗi, không phải khảo sát ngẫu nhiên độc lập về hành vi con người.

### 10.2. Những gì cố ý chưa mô hình hóa

Chương trình không xử lý:

- Mesh tùy ý, vật liệu có lỗ, truyền sáng, phản xạ hoặc khúc xạ.
- Lens distortion, phép chiếu lệch tâm, camera stereo hay các hậu kỳ thay đổi ảnh.
- Chữ thật, font fallback, dấu tiếng Việt, shaping, chống răng cưa hay kích thước thân chữ.
- Các chi tiết chuyển động không được khai báo trong interval witness.
- Nhận biết hình dáng, sự chú ý, hiểu ngôn ngữ hoặc lựa chọn nhánh.
- Khả năng tiếp cận của toàn trò chơi hoặc mọi kết hợp nhu cầu sử dụng.

AABB và các hộp screen space là **proxy**. Một hộp quá lớn có thể báo che dù mesh thực có lỗ; một hộp quá nhỏ có thể bỏ qua lá vượt ra. Cần ghi phiên bản proxy, chính sách và cấu hình camera cùng kết quả để so sánh được.

Cũng không nên thử “chứng minh” độ rõ bằng việc điều chỉnh các ngưỡng đến khi mọi case xanh. Ngưỡng là giả thuyết thiết kế được chọn trước; điều chỉnh phải có lý do và chạy lại các case âm tính để biết còn bắt được lỗi hay không.

## 11. Đưa cách nghĩ này vào engine mà không giả định API là bằng chứng

### 11.1. Lấy camera cuối, không lấy camera tác giả thuận tay

Tạo một danh sách cấu hình hỗ trợ: ví dụ camera gần/xa được người chơi chọn, tỷ lệ hình hẹp/rộng và trạng thái nhân vật có thể làm camera thay đổi. Mỗi cấu hình cần ảnh hoặc replay ở cùng điểm quyết định.

Trong runtime, dữ liệu dùng cho kiểm tra phải theo camera và viewport thực đang phục vụ người chơi. Một scene có hai camera editor không có nghĩa cả hai cùng xuất ảnh. Nếu có camera offset, spring arm hoặc một bước hiệu chỉnh cuối frame, đừng lấy transform trước bước đó rồi gắn nhãn kết quả là ảnh cuối.

Trong Godot, có thể đối chiếu phép chiếu và trạng thái hiện hành với các phương thức của [Camera3D](https://docs.godotengine.org/en/4.5/classes/class_camera3d.html). Ví dụ trong bài dùng +Z về trước là quy ước riêng; không chép thẳng vector đó vào một camera engine có quy ước khác.

### 11.2. Tách mask kiểm tra che khỏi mask di chuyển

Lập một lớp dữ liệu “có thể che thông tin”, có chủ đích bao gồm hoặc loại những thành phần như lá, bảng kính, thân robot và vật thể động. Không mặc định mọi collider di chuyển đều phải che; cũng không mặc định vật không có collider là không che.

Khi dùng physics query của Godot, tài liệu [ray-casting](https://docs.godotengine.org/en/4.5/tutorials/physics/ray-casting.html) nêu cách làm việc trong physics space, chọn mask và loại trừ đối tượng không nên tự chặn. Đây là bước tích hợp cần kiểm tra theo phiên bản và thời điểm query; mã JavaScript độc lập không xác nhận physics space của một dự án cụ thể.

Nếu cần kiểm tra camera nhìn biển mà thân robot không nằm trong bài toán, ghi rõ quy tắc loại trừ. Nếu chính thân robot có thể phủ chữ trên ảnh, đừng loại nó ra chỉ để phép kiểm tra đạt. Chọn proxy theo câu hỏi, không theo sự tiện lợi của một mask có sẵn.

### 11.3. Biển world-space hay nhãn screen-space

Có hai lựa chọn cơ bản:

| Cách thể hiện | Điểm mạnh | Kiểm tra bắt buộc |
| --- | --- | --- |
| Chữ trên bảng trong thế giới | Gắn trực tiếp với không gian và vật thể | Góc mặt, che, kích thước thực, phản chiếu, ngôn ngữ và camera |
| Nhãn UI neo theo vật | Dễ kiểm soát cỡ chữ và nền | Sau camera, ngoài viewport, chồng nhãn, clip, che thông tin khác và quan hệ với vật |
| Kết hợp có điều kiện | Có thể hỗ trợ khi bảng khó dùng | Quy tắc chuyển đổi, ưu tiên, tùy chọn và ý nghĩa không thay đổi |

[Godot Label3D](https://docs.godotengine.org/en/4.5/classes/class_label3d.html) có các tùy chọn về quay mặt camera, giữ cỡ hiển thị và depth test. Bật một thuộc tính có thể giải quyết một vấn đề kỹ thuật nhưng tạo vấn đề thiết kế khác: nhãn luôn ở trên cùng có thể khiến người chơi tưởng bảng nằm ở phòng đang đứng dù thực ra ở phòng phía sau.

Không có quy tắc rằng mọi biển luôn phải bị che hoặc luôn phải xuyên vật. Chọn theo mục đích trò chơi và tùy chọn hỗ trợ, rồi biểu đạt đúng ngữ cảnh: một biểu tượng “mục tiêu ở khu khác” khác với chữ như đang gắn trên cửa trước mặt.

### 11.4. Nhận diện không thể dựa vào màu hoặc chữ nhỏ duy nhất

Một điểm đến có thể dùng cùng lúc tên ngắn, biểu tượng dễ phân biệt và kiểu khung nhất quán. Màu hỗ trợ sự nhóm, không phải đường truyền duy nhất của nghĩa. Nếu thông tin quan trọng phải dùng được khi không nhìn thấy, cần một kênh không thị giác truyền đủ nghĩa. Hai hình thức thị giác không thay thế yêu cầu đó. [Xbox XAG 103](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues) là nguồn hướng dẫn để đối chiếu thiết kế đa tín hiệu.

Khi đánh giá chữ thật, cần kiểm tra font, cỡ đo trên ảnh và khả năng tăng cỡ trên nền tảng đích. Chiều cao bảng trong mã không bằng chiều cao thân chữ theo hướng dẫn [Xbox XAG 101](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display). Các lựa chọn hỗ trợ phải được thử trong build; việc bài này có nhắc tới chúng không xác nhận chúng đã hoạt động.

### 11.5. Đừng biến công cụ debug thành bố cục cuối

Một overlay kỹ thuật có thể hiện:

- Hộp bao của thông tin.
- Tên camera và revision.
- Chín đoạn mẫu, phần bị che và mã lý do.
- Vành proxy, vùng HUD giao nhau.
- Các khoảng được tính và khoảng chưa biết trước điểm quyết định.

Overlay đó dành cho tác giả và người kiểm thử. Người chơi chỉ cần thông tin hữu ích cho quyết định. Nếu sản phẩm có chế độ gợi ý, hãy thiết kế nó như một tính năng được kiểm soát, không vô tình xuất toàn bộ dữ liệu nội bộ của màn chơi.

Một lỗi số nên được ghi thành fixture nhỏ. Một lỗi do font thật nên giữ ảnh và cấu hình. Một lỗi hiểu nhầm cần ghi nhiệm vụ, lời người chơi mô tả và bối cảnh, không chỉ một mã `model_fail`.

## 12. Một vòng cải tiến có thể kiểm chứng

### 12.1. Điểm lấy mẫu cần đại diện cho lựa chọn thật

Không chỉ kiểm tra robot đứng đúng giữa lối nhìn thẳng vào biển. Ghi các trạng thái hợp lệ mà trò chơi cho phép:

- Bước vào từ mép trái hoặc phải của cửa.
- Camera gần/xa, góc cao/thấp trong phạm vi tùy chọn.
- Robot đang mang một chậu cây làm thay đổi silhouette.
- Một bảng nhiệm vụ hoặc phụ đề đang sử dụng vùng ảnh.
- Dấu hiệu đã thay đổi do trạng thái cửa, chưa hoàn thành hoặc đã đến nơi.
- Quay lại từ nhánh phụ và nhìn biển từ chiều khác.

Một tập snapshot là bộ regression, không tự bao trùm liên tục mọi camera. Nếu không đủ mẫu, ưu tiên những nơi lỗi có hệ quả lớn hoặc khó tự hồi phục.

### 12.2. Giả thuyết sửa cần nhỏ và có kết quả mong đợi

Thay vì “màn này rối”, viết:

> Tại snapshot `fork-entry`, giá cây che ba mẫu giữa của biển. Dời riêng giá cây khỏi vùng trước biển; giữ camera, bảng và các vật khác. Kỳ vọng mẫu thoáng từ 6 lên 9, kích thước không đổi và biển vẫn liên hệ với đúng cửa.

Sau khi sửa:

1. Chạy lại snapshot lỗi và một snapshot vốn đạt.
2. Xem ảnh thật để tìm tác dụng phụ.
3. Kiểm tra quay lại từ nhánh phụ.
4. Kiểm tra phiên bản chữ dài hơn và tùy chọn camera.
5. Giữ phiên bản cũ hoặc diff đủ nhỏ để có thể quay lại nếu giả thuyết sai.

Nếu đổi vị trí biển, camera, font, màu và ánh sáng cùng lúc, khó biết thành phần nào giúp người chơi. Thay đổi gộp đôi khi cần thiết, nhưng phải gọi đúng là một gói thay đổi, không rút kết luận riêng cho từng yếu tố.

### 12.3. Thử nhiệm vụ, không hỏi một câu dẫn dắt

Nhiệm vụ trung lập: “Hãy đưa túi hạt tới kho.” Không nói trước “Bạn có nhìn thấy biển màu xanh ở bên trái không?”. Câu hỏi sau lượt thử có thể là “Bạn dựa vào điều gì để chọn lối đó?”.

Tách các dữ liệu:

| Quan sát | Có thể gợi ý điều gì | Chưa đủ để kết luận |
| --- | --- | --- |
| Đi ngang biển mà không đổi hướng | Có thể thiếu chú ý hoặc biển không liên quan nhiệm vụ | Chắc chắn chữ quá nhỏ |
| Dừng trước biển lâu | Có thể đang đọc, ngập ngừng hoặc nhìn việc khác | Thời gian đó đều là thời gian đọc |
| Chọn đúng lối nhưng nói “đoán thôi” | Hoàn thành không chứng minh truyền đạt thành công | Biển đã rõ |
| Nhìn biển rồi chọn nhánh khác có chủ ý | Có thể đang khám phá | Người chơi không hiểu |
| Không dùng được một tín hiệu | Cần xem đường thay thế và hoàn cảnh sử dụng | Lỗi của người chơi hoặc chứng minh không thể hỗ trợ |

Cho người tham gia quyền dừng và không yêu cầu họ tiếp tục khi không thoải mái. Không thu chẩn đoán sức khỏe để thay cho nhu cầu sử dụng. Bài này không tuyển người, không thu dữ liệu cá nhân và không báo kết quả thử thực tế.

### 12.4. Báo kết quả theo phạm vi

Một báo cáo tốt có thể ghi:

- “Mô hình không còn lỗi tại 12 snapshot đã liệt kê.”
- “Trên build A, font B, độ phân giải C, chữ không bị cắt ở hai cỡ đã thử.”
- “Trong các lượt nhiệm vụ đã đồng ý ghi nhận, có X/Y lượt tìm đúng kho mà không cần gợi ý; các trường hợp khác được mô tả riêng.”
- “Chưa thử trên thiết bị D và chưa kiểm tra đường hướng dẫn không dùng thị giác.”

Không đổi những câu đó thành “màn chơi luôn dễ hiểu” hoặc “đạt chuẩn accessibility”. Những cách khẳng định rộng đòi bằng chứng tương ứng và phạm vi đánh giá riêng.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể | Việc sửa hoặc phép kiểm tra cụ thể |
| --- | --- | --- |
| Tâm bảng ở trong ảnh nhưng cuối chữ mất | Chỉ kiểm tra tâm hoặc hộp bảng không bao hết glyph | Kiểm tra các góc vùng mang thông tin và ảnh chữ thật |
| Editor thấy rõ, lúc chơi bảng nhỏ | Camera preview, FOV hoặc tỷ lệ khác | Ghi camera hiện hành, viewport và phép chiếu cuối |
| Robot sát bảng nhưng vẫn không đọc được | Dùng khoảng cách robot thay camera | Đo từ camera và xem hướng mặt bảng |
| Bảng không chặn đường nhưng che chữ phía sau | Nhập chung collision và occlusion | Tách lớp che thông tin; thêm proxy đúng câu hỏi |
| Lưới mẫu đều thoáng mà một nét chữ bị lá che | Mẫu rời rạc bỏ qua chi tiết | Giữ vùng nền hoặc kiểm tra ảnh/bề mặt chi tiết hơn |
| Chữ rõ khi đứng yên, biến mất khi di chuyển | Chỉ thử một frame tĩnh | Ghi khoảng theo camera hợp lệ và vật động |
| Số đo khoảng trống âm hoặc quá thấp | Cộng diện tích chồng hoặc lặp proxy | Tính hợp và cắt theo cùng viewport |
| Biển sáng nhất nhưng người chơi đi nhầm cửa | Gán nghĩa không gian mơ hồ | Đặt nhãn/mũi tên gắn rõ một nhánh; thêm xác nhận sau rẽ |
| Tăng cỡ chữ làm bảng tràn mép | Khung cố định, nội dung dịch dài | Reflow, nền thích ứng và kiểm tra font thật |
| Đã thấy mesh được render nên đánh dấu hướng dẫn xong | Dùng trạng thái renderer như bằng chứng hiểu | Tách kiểm tra hình học, cơ hội và hành vi nhiệm vụ |
| Báo có 1200 ms liên tục từ hai đoạn rời nhau | Cộng tổng và bỏ mất khoảng unknown | Gộp hợp, giữ khoảng ngắt và báo max run riêng |
| Chạy lại vẫn báo đạt sau khi đổi camera | Cache thiếu revision | Hủy bằng chứng cũ và lấy snapshot mới |
| Chỉ thêm màu để phân biệt hai nhánh | Một kênh mang toàn bộ nghĩa | Thêm tên/biểu tượng; đường không thị giác theo yêu cầu |
| Marker xuyên tường chỉ sai phòng | Hỗ trợ không biểu đạt độ sâu/ngữ cảnh | Tách nhãn tại vật với chỉ báo mục tiêu ở khu khác |
| Sau tối ưu culling, báo “đã xem biển” đổi thất thường | Phụ thuộc sai vào renderer | Dùng hợp đồng thông tin độc lập, không trigger từ culling |

Bảng chỉ nêu giả thuyết. Trước khi sửa, xác nhận nguyên nhân bằng một case tái hiện nhỏ; đừng áp một giải pháp như tăng độ sáng cho mọi hàng.

## 14. Bài thực hành

Các bài độc lập trừ khi đề nói dùng lại chương trình. Mỗi bài bắt đầu từ fixture gốc, không cộng dồn những sửa đổi của bài trước. Phần đáp án ở dưới để tự đối chiếu sau khi làm.

### Bài 1 — Giới hạn kích thước trong mô hình

Giữ camera mẫu: viewport 1280×720, góc dọc 60°, bảng song song mặt ảnh, cao 1 m. Bỏ mọi khối che, HUD và proxy trang trí. Chỉ xét điều kiện chiều cao bảng ít nhất 48 px; các điều kiện khác của ví dụ giữ nguyên.

1. Tính độ sâu lớn nhất theo công thức để vừa đạt 48 px.
2. Bảng ở 13 m có đạt riêng điều kiện này không?
3. Nếu chỉ tăng chiều cao viewport lên 1080 px, vẫn khóa góc dọc và vẫn dùng ngưỡng 48 px của bài, độ sâu giới hạn mới là bao nhiêu?
4. Vì sao không dùng kết quả đó làm kết luận chữ đạt khả năng tiếp cận?

Đầu ra: công thức, ba số làm tròn ít nhất ba chữ số thập phân và một đoạn giải thích giới hạn.

### Bài 2 — Phân biệt hộp che với hộp nằm sau biển

Dùng đúng camera và bảng gốc ở 8 m, chín mẫu và yêu cầu 9/9. Thử ba trường hợp **riêng biệt**:

- A: hộp opaque min \((-0.2,1.4,3)\), max \((0.2,1.8,3.5)\).
- B: cùng kích thước X/Y như A nhưng min Z=9 và max Z=9.5.
- C: hộp opaque min \((-0.2,1.4,-0.1)\), max \((0.2,1.8,0.1)\); camera nằm trong nó.

Ghi số mẫu thoáng và nguyên nhân. Sau đó đổi riêng A thành `opaque:false`: kết quả của mô hình thay đổi thế nào và tại sao chưa chứng minh kính thật đọc tốt?

### Bài 3 — Vành trống và hộp bị ghi hai lần

Không dùng dữ kiện camera. Cho hộp lõi \([10,10,20,20]\), đệm 10 px, viewport \([0,0,40,40]\).

- D1 là dải \([0,0,10,40]\).
- D2 là dải \([0,0,40,10]\).

Tính diện tích vành, diện tích bị phủ trong vành và phần trống cho hai cấu hình:

1. `[D1,D1]`.
2. `[D1,D2]`.

So sánh với ngưỡng mô hình 0.65. Nêu một ví dụ ảnh thực có thể khó đọc dù tỷ lệ phần trống cao.

### Bài 4 — HUD, vùng hữu ích và cache

Bắt đầu từ `base.bounds` của chương trình. Tạo một hình chữ nhật HUD bằng nửa chiều rộng bên trái của chính hộp đó, cùng chiều cao. Gửi hai bản sao của cùng hình chữ nhật vào `world.hud`.

1. Tỷ lệ bị HUD phủ là bao nhiêu?
2. Nếu camera và world cùng revision cũ vẫn khớp, mô hình báo lỗi nào?
3. Trong một trường hợp khác không có HUD, đổi `camera.rev` từ 3 lên 4 nhưng giữ `world.cameraRev=3`. Có được tái dùng hộp cũ như bằng chứng đạt không?
4. Trong một trường hợp khác không HUD, giữ revision đúng nhưng đổi riêng `safe` thành `[600,24,656,672]`. Camera gốc vẫn như cũ. Bảng còn đạt vùng hữu ích không?

Không tự di chuyển bảng theo safe rectangle. Đầu ra cần phân biệt `model_fail` với `unknown`.

### Bài 5 — Khoảng có ích trước hạn quyết định

Dùng đúng năm spans trong `fixture`; tất cả revision khớp, yêu cầu liên tục là 600 ms.

1. Với deadline 1600 ms, tính tổng tốt, max run và kết quả.
2. Với deadline 1599 ms, kết quả thay đổi thế nào?
3. Quay về deadline 1600 ms, thêm một span `unknown` [1200,1300). Mô hình xử lý bằng chứng mâu thuẫn ra sao? Tính lại tổng và max run.
4. Có thể tạo những spans đó chỉ từ hai ảnh chụp ở đầu và cuối không? Nêu điều kiện còn thiếu.

### Bài 6 — Bản sửa có thể bảo vệ bằng lập luận

Bạn nhận một blockout nhà kính với các dữ kiện:

- Quyết định là chọn cửa kho hạt giống, có đường quay lại từ cả hai nhánh.
- Bảng cao 1 m ở độ sâu 20 m trong camera gốc.
- Lá trang trí động có thể đi qua vùng chữ.
- Nhánh phụ là khu khám phá tự nguyện, không được giả làm đường bắt buộc.
- Trò chơi hỗ trợ chữ tiếng Việt dài hơn và một chế độ gợi ý có thể bật/tắt.
- Không có dữ liệu người chơi thật.

Thiết kế **hai phương án sửa khác nhau**, mỗi phương án gồm vị trí/tỷ lệ hoặc nền/camera, cách gán nghĩa cho cửa, cách xử lý lá, thông tin xác nhận sau rẽ và phương án hồi phục.

Chọn một phương án để triển khai trước. Liệt kê:

- Hai regression test số với kỳ vọng rõ.
- Hai phép kiểm tra build thật.
- Một nhiệm vụ chơi thử không dẫn dắt.
- Những kết luận bạn chưa được phép ghi.

Không cần viết engine hoặc khảo sát người thật để hoàn thành bài này; sản phẩm là một kế hoạch có thể thực thi và tự kiểm tra.

<details>
<summary>Tự đối chiếu bài tập</summary>

**Bài 1.**

\(z_{\max}=f_{px}h/48\). Với \(f_{px}\approx623.538291\), giới hạn là khoảng **12.990 m**. Ở 13 m, chiều cao khoảng **47.964 px**, thấp hơn 48, nên không đạt riêng điều kiện chiều cao. Với viewport cao 1080 px, \(f_{px}\approx935.307436\), giới hạn khoảng **19.486 m**.

Đây là kích thước panel trong pixel của một phép chiếu, không phải kích thước thân chữ được đo từ font thật, khả năng hiểu ngôn ngữ hoặc nhận biết trên thiết bị. Chỉ đổi độ phân giải không chứng minh kích thước cảm nhận hay trải nghiệm tiếp cận được giữ nguyên.

**Bài 2.**

A: **6/9** mẫu thoáng; ba mẫu cột giữa gặp hộp. B: **9/9** vì hộp nằm sau mọi điểm cuối của bảng ở Z=8. C: **0/9** vì cả chín đoạn bắt đầu trong hộp kín.

A với `opaque:false` cho **9/9** trong mô hình. Flag này bỏ proxy khỏi phép thử, không thực hiện truyền sáng, độ mờ, phản xạ hay đọc chữ qua kính. Nếu bảng đi sau một bề mặt kính thật, cần xem render và kiểm tra chữ ở các cấu hình hỗ trợ.

**Bài 3.**

Vành có **1200 px²**. Với [D1,D1], diện tích hợp trong vành là **400 px²**, phần trống **2/3 ≈ 0.667**; đạt ngưỡng 0.65 của bài. Với [D1,D2], hai dải có hợp 700 px² sau khi trừ phần góc trùng, không lấn lõi nên diện tích bị phủ trong vành là **700 px²**; phần trống **5/12 ≈ 0.417**, không đạt.

Ví dụ phản chứng: một họa tiết nền tương phản mạnh ngay sau nét chữ, hoặc một chi tiết chuyển động nhỏ nhưng nổi bật, có thể làm việc đọc khó dù phần lớn vành proxy vẫn trống. Số đo không hiểu những yếu tố đó.

**Bài 4.**

Hai bản sao cùng HUD vẫn chỉ phủ **0.5**, không phải 1.0. Với revision đúng, có `hud_overlap`, trạng thái `model_fail`. Nếu camera revision đổi mà snapshot world chưa đổi, trả `unknown/stale_snapshot`; không tái dùng một thành công cũ.

Safe rectangle mới vẫn nằm trong viewport, nhưng biên trái bảng khoảng **562.058 px**, nhỏ hơn safe-left 600 px. Do đó có `outside_safe`, trạng thái `model_fail`. Việc rút safe rectangle không tự di chuyển hoặc phóng lại ảnh.

**Bài 5.**

Deadline 1600: tổng **1100 ms**, max run **600 ms**, đạt yêu cầu cơ hội của mô hình. Deadline 1599: tổng **1099 ms**, max run **599 ms**, không đạt.

Thêm unknown [1200,1300) chia đoạn cuối thành [1000,1200) và [1300,1600). Tổng tốt còn \(500+200+300=\mathbf{1000}\) ms, max run là **500 ms**, không đạt. Một bằng chứng mâu thuẫn không bị xóa chỉ vì có hai bản pass trùng nhau.

Không được suy ổn định cả khoảng chỉ từ hai đầu. Cần chứng minh cấu hình không đổi trong khoảng hoặc thu mẫu/interval theo một cơ chế bảo thủ. Với dữ liệu chỉ là snapshot, đổi tên báo cáo và giữ phần giữa là chưa biết.

**Bài 6.**

Một phương án hợp lý là đưa bảng lại khu quyết định khoảng 8 m, đặt trên nền yên gắn rõ một cửa, dời lá khỏi vùng chữ và giữ một bảng xác nhận sau cửa. Một phương án khác là giữ biển xa như dấu mốc khu vực, thêm nhãn ngắn dễ đọc gần chỗ rẽ và một hướng dẫn mục tiêu tùy chọn; biển xa không phải nguồn duy nhất cho quyết định tại chỗ.

Chọn phương án đầu nếu muốn thử giả thuyết bố cục nhỏ trước. Kỳ vọng số: bảng tại 8 m đạt khoảng 77.942 px chiều cao panel trong camera gốc; hộp che đã bỏ phải đưa số mẫu từ 6 lên 9 trong fixture tương ứng. Thử lại viewport hẹp hoặc HUD che để bảo đảm còn bắt được case âm, không chỉ case đạt.

Trong build: kiểm tra dấu tiếng Việt và cỡ chữ lớn; chạy camera/hoạt ảnh lá thật từ hai hướng đi. Nhiệm vụ trung lập: “Đưa túi hạt đến kho, bạn có thể khám phá nếu muốn.” Quan sát lựa chọn và hỏi điều gì giúp định hướng sau lượt, không chỉ điểm biển trước.

Chưa được kết luận tỷ lệ người hiểu, thời gian đọc, khả năng tiếp cận toàn bộ, độ phủ mọi camera hoặc hiệu năng thực. Chấp nhận những phương án khác nếu chúng giữ quan hệ không gian đúng, có đường hồi phục và dự kiến bằng chứng rõ ràng.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao việc một điểm ở trong frustum không chứng minh cả bảng dễ đọc?
2. Khi nào khoảng cách robot–biển đánh lừa người thiết kế?
3. Vì sao chia một tấm bảng thành chín điểm không tạo bảo đảm về mọi pixel chữ?
4. Một phòng rất trống vẫn khó đọc theo những cách nào?
5. Vì sao không dùng cùng một mask cho di chuyển, che ảnh và UI?
6. Số đo tổng thời gian tốt và max run trả lời hai câu hỏi khác nhau ra sao?
7. Cần làm gì khi camera hoặc cảnh đổi revision?
8. Dùng hình dạng cộng màu có đáp ứng một yêu cầu không dùng thị giác không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Điểm không đại diện diện tích, clipping chữ, vật liệu, HUD hay sự hiểu. Frustum chỉ là một phần của điều kiện hình học.
2. Camera người thứ ba/cố định có vị trí và góc khác robot. Robot gần bảng nhưng camera có thể bị che, quay sai hoặc khiến mặt bảng quá xiên.
3. Chi tiết che có thể nằm giữa các mẫu; ảnh render và dấu chữ không được mô hình hóa. Chín điểm là một witness hữu hạn.
4. Bảng nhỏ, hướng mặt sai, nhãn mơ hồ, hình dạng giống nhau, thông tin đến muộn hoặc không có tương phản ngữ nghĩa đều gây khó dù ít đồ.
5. Collider trả lời việc chạm/đi qua, proxy che trả lời hình học nhìn, UI nằm trong screen space. Chúng có thể liên quan nhưng không tương đương.
6. Tổng đo lượng thời gian được công nhận; max run đo cơ hội không bị ngắt. Cộng hai đoạn 300 ms cách nhau một khoảng không biết không thành một đoạn 600 ms.
7. Hủy hoặc đánh dấu không biết bằng chứng không còn khớp, lấy lại snapshot và chạy lại. Đừng thay số revision cho dữ liệu cũ để ép khớp.
8. Không. Cả hai vẫn thuộc thị giác. Cần kênh không thị giác truyền đủ thông tin theo yêu cầu sử dụng, đồng thời kiểm tra lựa chọn hỗ trợ trong build.

</details>

## 16. Checklist nghiệm thu

- [ ] Mỗi điểm quyết định quan trọng có một câu hỏi người chơi cần được trả lời.
- [ ] Biển chính, nhánh phụ và xác nhận đã đến có cấp thông tin khác nhau nhưng dùng từ/nghĩa nhất quán.
- [ ] Tọa độ camera, viewport, bảng, vùng hữu ích và thời gian có đơn vị ghi rõ.
- [ ] Cấu hình camera dùng để đánh giá là cấu hình thật được hỗ trợ, không chỉ góc editor đẹp.
- [ ] Có kiểm tra cả vùng mang thông tin, không chỉ tâm bảng.
- [ ] Lớp che world-space, che UI và vật cản di chuyển không bị nhập chung tùy tiện.
- [ ] Khoảng trống được xem quanh điểm cần đọc và không được diễn giải như một điểm đo thị giác toàn diện.
- [ ] Có case âm để biết công cụ còn phát hiện clipping, che khuất, HUD hoặc dữ liệu cũ.
- [ ] Thời gian được tính theo hợp khoảng, có unknown và không cộng trùng.
- [ ] Người chơi có thể quay lại/xác nhận hoặc dùng phương án hỗ trợ khi bỏ qua tín hiệu ban đầu.
- [ ] Chữ thật, camera động, vật trang trí và bản dịch được đặt vào danh sách kiểm tra build.
- [ ] Báo cáo ghi riêng kiểm tra số, kiểm tra render và quan sát người chơi; chưa có bằng chứng thì ghi chưa thử.

## 17. Tài liệu tham khảo

Các nguồn sau được mở kiểm tra khi biên soạn. Chúng hỗ trợ API hoặc nguyên tắc được dẫn, không xác nhận các tham số 48 px, 18 px, 0.65, 600 ms hoặc mọi kết luận của case nhà kính. Các công thức, proxy, bộ thử và bài tập là ví dụ tự chứa của bài.

1. [Godot 4.5 — Camera3D](https://docs.godotengine.org/en/4.5/classes/class_camera3d.html): phép chiếu, viewport, FOV, clipping và các phương thức camera; đối chiếu phiên bản dự án.
2. [Godot 4.5 — Ray-casting](https://docs.godotengine.org/en/4.5/tutorials/physics/ray-casting.html): query physics space, mask và ngoại lệ; không phải phép đo đọc chữ.
3. [Godot 4.5 — Occlusion culling](https://docs.godotengine.org/en/4.5/tutorials/3d/occlusion_culling.html): mục đích tối ưu render và cách hiểu occluder/occludee.
4. [Godot 4.5 — Label3D](https://docs.godotengine.org/en/4.5/classes/class_label3d.html): chữ trong không gian 3D, billboard, fixed size và depth test.
5. [Xbox XAG 103 — Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues): đối chiếu đường truyền nghĩa bổ sung ngoài một kênh duy nhất.
6. [Xbox XAG 101 — Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display): đối chiếu cách đo chữ và tùy chọn; không thay thế kiểm tra font thật trong bản dựng.
