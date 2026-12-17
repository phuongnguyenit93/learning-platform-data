# Hiệu ứng hậu kỳ và kiểm soát phong cách hình ảnh

> **Trọng tâm bài học:** Xây dựng chuỗi hậu kỳ có hợp đồng màu, thứ tự pass và profile phong cách rõ ràng để biển chỉ dẫn nổi bật mà đường đi, vật tương tác và UI vẫn dễ đọc. **Nguyên tắc cốt lõi:** Mỗi hiệu ứng phải có mục đích chơi cụ thể, đọc đúng miền dữ liệu và được kiểm chứng riêng; ảnh đẹp tại một camera không thay thế kiểm thử chuyển động, comfort và ngân sách trên thiết bị đích.

## Mục tiêu học tập

- Phân biệt hậu kỳ, shading vật liệu và hiệu ứng được tạo từ hình học.
- Mô tả đường đi từ ảnh HDR tuyến tính tới ảnh SDR mã hóa sRGB.
- Giải thích vì sao thứ tự pass, không gian màu và bộ đệm đầu vào quyết định kết quả.
- Chọn bloom, grading, vignette, độ sâu trường ảnh hoặc motion blur theo nhu cầu chơi.
- Xây dựng một pipeline tham chiếu bằng JavaScript, có đầu vào xác định và kiểm thử được.
- Tổ chức profile phong cách, chuyển vùng mượt và kiểm tra tính dễ đọc, sự thoải mái, hiệu năng.

## Bối cảnh và phạm vi sử dụng

Một cảnh 3D có mô hình tốt, ánh sáng hợp lý và vật liệu đúng vẫn có thể trông thiếu thống nhất. Vùng phát sáng có thể quá gắt, bầu trời và nhân vật lệch tông, hoặc cảnh đẹp khi đứng yên nhưng khó đọc khi người chơi di chuyển. Hậu kỳ là một lớp công cụ để điều chỉnh **ảnh đã kết xuất** và thống nhất cách thế giới xuất hiện qua camera. Nó không thay thế thiết kế ánh sáng, bố cục, vật liệu hay khả năng nhận biết luật chơi.

Trong phạm vi phát triển trò chơi, đích đến không phải là bật được nhiều hiệu ứng nhất. Đích đến là một hình ảnh có chủ ý, giúp người chơi nhận ra điều quan trọng, giữ được nét riêng trên nhiều cảnh và chạy trong ngân sách khung hình của nền tảng đích. Bài học dùng một nguyên mẫu khám phá 3D: nhân vật đi qua sân ngoài trời và một phòng có biển chỉ dẫn phát sáng. Biển phải nổi bật nhưng không được làm mất hình dạng cửa, đường đi hoặc chữ giao diện.

**Kiến thức cần có:** RGB, vector pháp tuyến, camera, texture, render target và vòng lặp khung hình ở mức cơ bản. Không cần cài engine để chạy ví dụ số học. Ví dụ không phải một trình kết xuất sản phẩm, không mô phỏng đầy đủ quang học và không chứng minh hiệu năng GPU.

## Hậu kỳ nằm ở đâu trong hệ thống đồ họa?

### Ảnh là đầu vào, không phải toàn bộ thế giới

Một pass hậu kỳ thường đọc một hoặc nhiều texture do giai đoạn kết xuất trước tạo ra rồi ghi sang một texture khác. Pass có thể chạy trên từng pixel, theo các nhóm pixel, hoặc dùng dữ liệu khung hình trước. Vì nó hoạt động trên ảnh, chi phí thường phụ thuộc độ phân giải và số lần lấy mẫu, không chỉ phụ thuộc số polygon.

Theo cách tổ chức được trình bày trong tài liệu three.js, cảnh có thể được vẽ vào render target, rồi đi qua chuỗi `Pass` trong `EffectComposer`; các buffer trung gian được đổi vai đọc và ghi. Đây là một mô hình hữu ích để hình dung hậu kỳ, không phải quy định rằng mọi engine đều có API hoặc lịch thực thi giống nhau. [Three.js: Post Processing](https://threejs.org/manual/pages/post-processing.html).

| Công việc | Dữ liệu chính | Vị trí phù hợp trong nguyên mẫu |
| --- | --- | --- |
| Bề mặt kim loại phản chiếu | Vật liệu, ánh sáng, môi trường | Shading của đối tượng |
| Lá cỏ có hình dạng và chuyển động riêng | Hình học, animation, shader vật liệu | Trước hoặc trong kết xuất cảnh |
| Quầng sáng quanh biển phát sáng | Màu ảnh có vùng sáng mạnh | Bloom hậu kỳ |
| Tông màu ấm của một khu vực | Màu ảnh và profile phong cách | Color grading |
| Viền lựa chọn chỉ quanh một vật | ID, mask, depth hoặc normal | Hậu kỳ có dữ liệu bổ sung, hoặc cách vẽ khác |
| Chữ hướng dẫn phải luôn rõ | Nội dung giao diện | Lớp UI được kiểm soát riêng |

Ảnh màu đơn thuần không cho biết chắc chắn đâu là nhân vật, đâu là vật nhặt được, hoặc mặt nào nằm sau một vật khác. Muốn xử lý theo đối tượng, cần mask/ID được tạo có chủ ý. Muốn dùng khoảng cách, cần depth với định nghĩa rõ ràng. Không nên đoán ý nghĩa gameplay chỉ từ việc pixel có màu đỏ.

### Mô hình pipeline tham khảo

```mermaid
flowchart TD
    A["Hình học, ánh sáng, vật liệu"] --> B["Scene color HDR tuyến tính"]
    B --> C["Exposure cố định hoặc thích nghi"]
    C --> D["Trích vùng sáng"]
    D --> E["Lọc nhòe bloom"]
    C --> F["Cộng bloom vào ảnh cảnh"]
    E --> F
    F --> G["Tone mapping cho đầu ra SDR"]
    G --> H["Grading nghệ thuật của ví dụ"]
    H --> I["Vignette tùy chọn"]
    I --> J["Mã hóa sRGB một lần"]
    J --> K["Ảnh thế giới để hiển thị"]
    K --> L["Ghép UI theo hợp đồng màu riêng"]
```

Đây là **thứ tự được chọn cho ví dụ trong bài**, không phải thứ tự chuẩn cho mọi effect. Một engine có thể grading trước tone mapping, gộp nhiều thao tác vào một shader, hoặc đặt một bộ khử răng cưa ở vị trí khác. Với mỗi pass, phải trả lời được bốn câu: nó đọc dữ liệu gì, dữ liệu ấy đang ở miền nào, nó ghi dữ liệu gì và ai dùng kết quả tiếp theo?

## Hợp đồng màu: nền móng trước khi chỉnh phong cách

### Tuyến tính không có nghĩa là màu nhạt

Số RGB chỉ có ý nghĩa khi biết không gian màu và hàm truyền đi kèm. Trong workflow Linear-sRGB thường dùng cho kết xuất, giá trị tuyến tính tỉ lệ với đại lượng ánh sáng tương ứng. Trong sRGB dùng cho nhiều ảnh màu và đầu ra SDR, các số đã qua một hàm truyền phi tuyến. Không thể coi `0.5` của hai miền là cùng một lượng ánh sáng.

Ví dụ một kênh sRGB bằng `0.5` giải mã ra khoảng `0.214041` tuyến tính. Trộn đen và trắng theo lượng ánh sáng 50% cho `0.5` tuyến tính; mã hóa kết quả sang sRGB được khoảng `0.735357`. Nếu lấy trung bình trực tiếp hai mã sRGB và hiển thị `0.5`, vùng trộn tối hơn kết quả trộn tuyến tính.

Trong three.js, tài liệu phân biệt texture màu, texture dữ liệu như normal/roughness, working space tuyến tính và chuyển đổi đầu ra. Vì vậy, gán đúng vai trò texture quan trọng hơn việc thêm một thao tác “gamma” để chữa bằng mắt. [Three.js: Color Management](https://threejs.org/manual/pages/color-management.html).

Bảng sau là **hợp đồng dữ liệu của ví dụ tự viết**, không phải cấu hình tự động cho mọi engine:

| Tài nguyên | Miền giá trị | Được phép vượt 1? | Cách hiểu |
| --- | --- | --- | --- |
| Scene color | RGB tuyến tính HDR | Có | Năng lượng tương đối từ cảnh |
| Bright buffer | RGB tuyến tính HDR | Có | Phần sáng được giữ cho bloom |
| Blur buffer | RGB tuyến tính HDR | Có | Vùng sáng đã được lọc không gian |
| Sau tone mapping | RGB tuyến tính hướng tới SDR | Ví dụ giữ trong 0–1 trước grading | Đã nén dải sáng |
| Kết quả cuối | RGB mã hóa sRGB | Không, trong ví dụ SDR này | Dùng để hiển thị hoặc lượng tử hóa |
| Mask chọn đối tượng | Dữ liệu, không phải màu hiển thị | Theo định nghĩa mask | Không giải mã sRGB như ảnh màu |

### HDR nội bộ và màn hình HDR là hai chuyện khác

HDR nội bộ nghĩa là buffer giữ được dải giá trị rộng, chẳng hạn biển có kênh đỏ bằng `8`. Điều đó không tự biến ứng dụng thành ứng dụng xuất HDR tới màn hình. Đầu ra HDR còn cần một pipeline hiển thị thích hợp, metadata, hệ màu/hàm truyền và kiểm tra trên thiết bị đích. Bài này chỉ xây dựng **đầu ra SDR sRGB từ đầu vào HDR tương đối**.

Nếu kẹp mọi kênh vào `[0, 1]` ngay sau shading, hai vùng `[2, 2, 2]` và `[8, 8, 8]` đều thành trắng `[1, 1, 1]`. Một bloom đặt phía sau không thể biết vùng nào vốn sáng hơn. Giữ độ chính xác trong buffer trung gian là giữ quyền quyết định cho bước sau.

### Exposure và tone mapping không đồng nghĩa

Với bù phơi sáng `e` đo bằng stop, ví dụ dùng:

\[
C_e = C_{scene}\,2^e.
\]

Tăng một stop nhân đôi giá trị trước tone mapping; giảm một stop chia đôi. Đây là quy ước tham số của bài, không phải lời hứa mọi engine đều biểu diễn exposure theo cùng dấu hoặc đơn vị.

Một toán tử tone mapping đơn giản, áp dụng từng kênh không âm, là:

\[
T(c)=\frac{c}{1+c}.
\]

| Giá trị tuyến tính `c` | `T(c)` |
| ---: | ---: |
| 0 | 0 |
| 0.18 | 0.152542 |
| 1 | 0.5 |
| 4 | 0.8 |
| 8 | 0.888889 |

Nó giữ giá trị hữu hạn trong khoảng dưới 1 và nén vùng sáng dần dần. Tuy nhiên, áp dụng độc lập từng kênh có thể thay đổi quan hệ màu; đây là toán tử giáo dục, không phải bản thay thế tương đương cho toàn bộ một pipeline filmic/ACES có quản lý màu.

Exposure điều chỉnh mức đi vào đường cong. Tone mapping định hình cách dải sáng được nén. Grading thể hiện quyết định nghệ thuật về màu và tương phản. Chúng liên quan nhưng không nên bị gộp thành một nút “làm ảnh đẹp”.

### Chỉ chuyển đổi đầu ra đúng một lần

Một lỗi phổ biến là shader tự mã hóa sRGB, sau đó engine lại mã hóa lần nữa; ảnh có thể sáng bệch. Lỗi ngược lại là gửi giá trị tuyến tính thẳng tới nơi chờ sRGB; ảnh có thể quá tối. Đừng chữa lỗi bằng cách bù exposure rồi làm sai toàn bộ các cảnh khác.

Trong chuỗi WebGL của three.js được tài liệu hóa, `OutputPass` đảm nhiệm tone mapping và chuyển đổi không gian màu theo renderer. Pass đòi đầu vào sRGB, chẳng hạn FXAA trong ví dụ tài liệu, được đặt sau `OutputPass`. Vì thế, “output luôn là pass cuối tuyệt đối” là một quy tắc quá đơn giản; cần xét hợp đồng của pass kế tiếp. [Three.js: OutputPass](https://threejs.org/docs/pages/OutputPass.html).

## Chọn hiệu ứng bằng mục tiêu chơi, không bằng tên preset

### Bloom: gợi độ sáng, không làm đèn chiếu sáng thật

Bloom tạo vùng lan sáng trên ảnh quanh các vùng sáng. Nó giúp biển chỉ dẫn hay tinh thể phát sáng có cảm giác rực hơn phạm vi hiển thị SDR. Bloom đơn thuần **không tính thêm ánh sáng vật lý lên sàn hoặc nhân vật**. Nếu muốn biển làm nền đất sáng lên, cần giải pháp ánh sáng phù hợp ngoài bloom.

Một mô hình đơn giản:

\[
Y=0.2126R+0.7152G+0.0722B,
\]
\[
B_{bright}=C_e\frac{\max(Y-t,0)}{\max(Y,\varepsilon)},
\qquad
C_{combined}=C_e+s\,Blur(B_{bright}).
\]

Ở đây `t` là threshold của **luminance tuyến tính sau exposure**, `s` là cường độ không âm. Hệ số luminance trên gắn với primaries Linear-sRGB/Rec.709 trong phép tính tương đối của bài. Không chép hệ số ấy sang mọi working space mà không kiểm tra.

Việc nhân toàn vector màu với cùng một hệ số ở bước trích sáng giúp giữ tỉ lệ kênh của pixel, khác với cắt ngưỡng riêng từng kênh. Sau đó, phép blur phân phối vùng sáng ra lân cận. Threshold cứng vẫn có thể làm vùng sáng xuất hiện/biến mất đột ngột khi độ sáng dao động; soft knee hoặc bộ lọc thích hợp là hướng cải thiện, không được giả vờ rằng ví dụ đã xử lý xong vấn đề thời gian.

Các tên tham số tương tự nhau chưa chắc có cùng miền. Chẳng hạn tài liệu URP mô tả `Threshold` bloom bằng độ sáng trong gamma space, còn ví dụ này cố ý dùng luminance tuyến tính. URP cũng có lựa chọn chất lượng, lọc và giảm độ phân giải. Hãy chuyển **ý định hình ảnh**, không chép một giá trị threshold giữa hai hệ thống rồi mong kết quả giống nhau. [Unity: Bloom Volume Override reference for URP](https://docs.unity.com/en-us/engine/6000.6/manual/post-processing-and-full-screen-effects/urp/effect-list/bloom).

**Cách chỉnh:** khóa exposure, bật riêng bloom, tìm vùng nào thực sự cần phát sáng, đặt threshold để nền không mù sương, sau đó tăng radius và intensity vừa đủ. Nếu chữ trên biển biến thành một mảng trắng, giảm bloom hoặc chỉnh nội dung/độ sáng biển; đừng làm tối cả cảnh để cứu một đối tượng.

### Color grading: thống nhất, không che lỗi nền

Grading có thể thay đổi saturation, cân bằng kênh, đường cong vùng tối/sáng hoặc dùng LUT. Hãy bắt đầu từ một ảnh trung tính có thể đọc được, rồi thêm một thay đổi có mục tiêu: nền hơi lạnh để biển ấm nổi lên, vùng tối bớt bão hòa để vật tương tác dễ nhận biết.

Với saturation đơn giản:

\[
C_{sat}=Y\mathbf{1}+a(C-Y\mathbf{1}).
\]

`a = 0` cho xám, `a = 1` giữ nguyên. Khi `a > 1`, một số kênh có thể âm hoặc vượt miền hiển thị. Cần có chính sách giới hạn hoặc gamut mapping, không được mặc định mọi phép grading đều giữ màu hợp lệ. Ví dụ giới hạn âm trong grading và kẹp đầu ra SDR; vì vậy một look quá mạnh vẫn có thể mất chi tiết do kẹp.

Nhân RGB với `[1.04, 1, 0.93]` trong bài chỉ là **tint nghệ thuật**. Nó không phải phép chuyển nhiệt độ màu đầy đủ, không đảm bảo bảo toàn luminance và không phải hiệu chuẩn màn hình. Gọi đúng tên giúp người học biết họ đang đánh đổi điều gì.

LUT là bảng ánh xạ đầu vào sang đầu ra theo một hợp đồng màu. LUT không tự biết ảnh đang trước hay sau tone mapping, có log encoding hay không, hay dùng primaries nào. LUT áp sai miền có thể cho kết quả “ấn tượng” nhưng phá màu da, vùng tối và sự nhất quán. Không dùng LUT làm nơi giấu một lỗi giải mã texture.

### Vignette: dẫn mắt nhưng không được che thông tin

Vignette làm giảm độ sáng gần rìa ảnh. Trong trò chơi khám phá chậm, nó có thể giúp hướng sự chú ý. Trong trò chơi phải nhìn vật nhỏ ở mép màn hình, nó có thể làm giảm khả năng chơi. Vị trí nguy hiểm không tự thay đổi để nằm giữa ảnh khi bạn bật vignette.

Công thức nhẹ trong bài là `gain = 1 - v r²`, với `r` là khoảng cách đến tâm đã chuẩn hóa theo kích thước khung hình và `v` trong `[0, 0.8]`. Ở góc giới hạn `r = 1`, `v = 0.2` giữ lại 80% giá trị trước bước này. Đây là quy tắc nghệ thuật dễ kiểm tra, không mô phỏng đầy đủ ống kính.

### Các hiệu ứng dễ lạm dụng

| Hiệu ứng | Có thể phục vụ | Rủi ro phải kiểm tra |
| --- | --- | --- |
| Depth of field | Điểm tập trung trong đoạn giới thiệu hoặc chế độ chụp ảnh | Làm mờ vật có thể tương tác; mép trước/sau sai nếu chỉ blur theo depth một cách ngây thơ |
| Motion blur | Cảm giác chuyển động hoặc phong cách quay phim | Mất chi tiết khi quay camera, vệt sai ở vật bị che khuất, gây khó chịu cho một số người |
| Chromatic aberration | Khoảnh khắc máy quay/ống kính có chủ ý | Viền màu làm chữ và vật nhỏ khó đọc |
| Film grain | Chất liệu ảnh, phá cảm giác quá sạch | Nhiễu vùng tối, khó nén video, nhấp nháy nếu điều khiển không tốt |
| Sharpen | Bù độ mềm vừa phải ở pipeline đã xác định | Halo, tăng nhiễu, không khôi phục được chi tiết đã mất |
| Outline/posterization | Phong cách minh họa, hỗ trợ chọn vật | Viền nhấp nháy, sai ở vật trong suốt hoặc ở độ phân giải thấp |
| Hiệu ứng screen-space theo depth/normal | Nhấn hình khối hoặc phân lớp ảnh | Thiếu dữ liệu ngoài khung hình, thay đổi khi camera di chuyển |

Đối với gameplay liên tục, hãy cung cấp lựa chọn giảm hoặc tắt những hiệu ứng mang tính trang trí gây mờ, rung, nhiễu hoặc lệch màu. Trạng thái quan trọng không nên chỉ được truyền bằng một màu hoặc một hiệu ứng hậu kỳ. Việc tắt motion blur không được làm biến mất tín hiệu báo tương tác.

## Thứ tự, buffer và dữ liệu phụ trợ

### Các phép biến đổi thường không giao hoán

Với hai pass `A` và `B`, nói chung `A(B(C))` khác `B(A(C))`. Một phép nhân màu đơn giản có thể đổi vùng nào vượt threshold bloom. Tone mapping nén vùng sáng nên nếu trích threshold `t = 1.4` sau toán tử `c/(1+c)`, ảnh không âm sẽ không còn kênh nào đạt ngưỡng ấy. Một ảnh bloom “không chạy” có thể chỉ là sai miền đầu vào.

Cũng cần nêu rõ exposure đặt ở đâu. Trong bài, tăng exposure trước bước trích sáng làm nhiều vùng có thể vào bloom hơn. Nếu thiết kế muốn bloom ổn định theo giá trị scene-referred, bạn có thể trích sáng trước exposure hoặc dùng quy ước khác. Không có quyết định nào miễn phí: chúng tạo hành vi nghệ thuật khác nhau khi camera thích nghi sáng.

### Không đọc và ghi đè cùng ảnh một cách tùy tiện

Một blur cần màu của nhiều pixel lân cận từ cùng một đầu vào. Nếu vừa ghi pixel trái vừa dùng nó để tính pixel phải, kết quả sẽ phụ thuộc hướng duyệt. Trên GPU, việc lấy mẫu texture đang được dùng làm đích ghi còn có ràng buộc API; không được coi đó là một blur hợp lệ.

Mô hình an toàn dễ hiểu là ping-pong: `scene -> bright -> blur ngang -> blur dọc -> combine`. Hai pass có thể đổi buffer đọc/ghi sau khi hoàn tất. Không nhất thiết phải giữ tất cả buffer sống cùng lúc nếu thời gian sử dụng không chồng nhau, nhưng việc tái sử dụng phải có lịch rõ ràng.

Godot giải thích screen-reading thông qua bản sao/buffer đệm và chỉ ra rằng thời điểm chụp ảnh màn hình ảnh hưởng dữ liệu shader đọc được. Đừng suy rằng hai hiệu ứng chồng hình luôn đọc kết quả của nhau chỉ vì chúng cùng dùng một screen texture. [Godot: Screen-reading shaders](https://docs.godotengine.org/en/stable/tutorials/shaders/screen-reading_shaders.html).

### Depth không tự là mét và UI không tự được miễn trừ

Depth buffer có thể dùng phép chiếu phi tuyến, reversed-Z hoặc quy ước clip space khác nhau. Muốn blur theo khoảng cách camera hoặc tạo fog theo mét, phải tái dựng theo đúng camera và API. Không lấy `depth = 0.5` rồi kết luận vật nằm ở nửa khoảng cách near–far.

UI có thể được ghép sau ảnh thế giới để tránh bị bloom/mờ, hoặc được tích hợp vào thế giới với chủ ý chịu hiệu ứng. Cả hai đều có thể đúng. Hãy định nghĩa riêng cho HUD, phụ đề, bảng chỉ dẫn 3D và menu. “Ghép sau” vẫn cần xử lý màu/alpha đúng; không có nghĩa là cộng các mã sRGB tùy tiện. Ví dụ CPU không ghép UI và không xử lý alpha để giữ phạm vi rõ ràng.

### Một fragment shader chỉ để minh họa hợp đồng

Đoạn GLSL ES 3.00 dưới đây minh họa **riêng pass cộng bloom HDR**, không phải chương trình WebGL hoàn chỉnh. Nó cần vertex shader, texture đúng miền và render target float thích hợp do ứng dụng chuẩn bị. Đích ghi phải khác hai texture được đọc.

```glsl
#version 300 es
precision highp float;
uniform sampler2D uSceneHDR;
uniform sampler2D uBloomHDR;
uniform float uBloomStrength;
in vec2 vUV;
out vec4 outColor;

void main() {
    vec3 scene = texture(uSceneHDR, vUV).rgb;
    vec3 bloom = texture(uBloomHDR, vUV).rgb;
    outColor = vec4(scene + max(uBloomStrength, 0.0) * bloom, 1.0);
}
```

Pass này cố ý **không** kẹp kết quả vào `[0,1]`, không tone map và không mã hóa sRGB. Những việc ấy thuộc các bước tiếp theo trong hợp đồng đang xét. Nếu thêm một hàm `pow` ở đây chỉ để “nhìn đẹp hơn”, bạn đã âm thầm đổi miền dữ liệu của các pass phía sau.

## Ví dụ hoàn chỉnh: pipeline số học trên ảnh HDR nhỏ

### Điều kiện và cách chạy

Sao chép toàn bộ khối JavaScript sau vào `postfx-reference.cjs`, chạy bằng Node.js có hỗ trợ `node:assert/strict`, ví dụ Node.js 20 trở lên:

```text
node postfx-reference.cjs
```

Không cần tải package, ảnh, font hay mô hình. Chương trình tự tạo một ảnh giống một cảnh nhìn trực giao gồm quả cầu được tô theo pháp tuyến, nền tối và một mảng phát sáng. Nó in hai bản xem trước bằng ký tự, các thống kê và số assertion đã chạy. Ảnh ký tự chỉ phản ánh độ sáng tương đối, **không thể hiện màu tint hoặc chất lượng hiển thị thật**.

**Dữ kiện đầu vào xác định:** ảnh 48×24 do `makeScene()` tạo; nền `[0.025, 0.04, 0.06]`, biển HDR `[8, 3, 0.5]`, quả cầu có bán kính tương đối `0.34`. Hai profile `neutral` và `warm` được khai báo đầy đủ trong code, không phụ thuộc tài sản hoặc trạng thái bên ngoài.

Các giả định được cố ý giữ đơn giản:

- RGB dùng `Float64Array` trên CPU, ba kênh, không alpha, không texture sampling phần cứng.
- Nền, quả cầu và biển tạo ra scene color tuyến tính tương đối, không phải tài sản sRGB cần giải mã.
- Blur là kernel nhị thức 5 tap tách hai chiều, biên clamp-to-edge, cùng độ phân giải đầu vào.
- Bloom dùng threshold cứng sau exposure; không có soft knee, downsample pyramid hay ổn định thời gian.
- Tone mapping từng kênh dùng `c/(1+c)`; tint/saturation và vignette ở sau tone mapping theo lựa chọn giáo dục.
- Đầu ra được mã hóa sRGB đúng một lần và kẹp cho SDR; không xuất HDR màn hình.

```javascript
'use strict';
const assert = require('node:assert/strict');
let checks = 0;
function check(condition, message) {
  checks++;
  assert.ok(condition, message);
}
function near(a, b, eps = 1e-10) {
  check(Math.abs(a - b) <= eps, `${a} != ${b}`);
}
const clamp = (x, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, x));
const luminance = c => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
function inRange(x, lo, hi, name) {
  if (!Number.isFinite(x) || x < lo || x > hi) {
    throw new RangeError(`Invalid ${name}`);
  }
}
function frame(w, h, fill = [0, 0, 0]) {
  if (!Number.isInteger(w) || !Number.isInteger(h) || w < 1 || h < 1) {
    throw new RangeError('Invalid frame size');
  }
  const data = new Float64Array(w * h * 3);
  for (let i = 0; i < data.length; i++) data[i] = fill[i % 3];
  return { w, h, data };
}
function mapFrame(src, fn) {
  const dst = frame(src.w, src.h);
  for (let y = 0; y < src.h; y++) {
    for (let x = 0; x < src.w; x++) {
      const i = (y * src.w + x) * 3;
      const c = fn([src.data[i], src.data[i + 1], src.data[i + 2]], x, y);
      for (let k = 0; k < 3; k++) dst.data[i + k] = c[k];
    }
  }
  return dst;
}
function linearToSrgb(c) {
  c = clamp(c);
  return c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055;
}
function srgbToLinear(c) {
  c = clamp(c);
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}
function expose(src, ev) {
  const gain = 2 ** ev;
  return mapFrame(src, c => c.map(v => v * gain));
}
function extractBright(src, threshold) {
  return mapFrame(src, c => {
    const y = luminance(c);
    const gain = Math.max(y - threshold, 0) / Math.max(y, 1e-8);
    return c.map(v => v * gain);
  });
}
function blurAxis(src, horizontal) {
  const dst = frame(src.w, src.h);
  const weights = [1, 4, 6, 4, 1];
  for (let y = 0; y < src.h; y++) {
    for (let x = 0; x < src.w; x++) {
      for (let k = 0; k < 3; k++) {
        let sum = 0;
        for (let d = -2; d <= 2; d++) {
          const sx = clamp(x + (horizontal ? d : 0), 0, src.w - 1);
          const sy = clamp(y + (horizontal ? 0 : d), 0, src.h - 1);
          sum += src.data[(sy * src.w + sx) * 3 + k] * weights[d + 2];
        }
        dst.data[(y * src.w + x) * 3 + k] = sum / 16;
      }
    }
  }
  return dst;
}
function blur(src) {
  return blurAxis(blurAxis(src, true), false);
}
function combine(src, glow, strength) {
  if (src.w !== glow.w || src.h !== glow.h) throw new Error('Size mismatch');
  const dst = frame(src.w, src.h);
  for (let i = 0; i < src.data.length; i++) {
    dst.data[i] = src.data[i] + strength * glow.data[i];
  }
  return dst;
}
function toneMap(src) {
  return mapFrame(src, c => c.map(v => v / (1 + v)));
}
function gradeAndVignette(src, look) {
  const maxRadius = Math.hypot(src.w / (2 * src.h), 0.5);
  return mapFrame(src, (c, x, y) => {
    const yLum = luminance(c);
    const dx = (x + 0.5 - src.w / 2) / src.h;
    const dy = (y + 0.5 - src.h / 2) / src.h;
    const r = clamp(Math.hypot(dx, dy) / maxRadius);
    const edgeGain = 1 - look.vignette * r * r;
    return c.map((v, k) => {
      const saturated = yLum + look.saturation * (v - yLum);
      return Math.max(0, saturated * look.tint[k]) * edgeGain;
    });
  });
}
function validateLook(p) {
  inRange(p.ev, -8, 8, 'ev');
  inRange(p.threshold, 0, 64, 'threshold');
  inRange(p.bloom, 0, 2, 'bloom');
  inRange(p.saturation, 0, 1.5, 'saturation');
  inRange(p.vignette, 0, 0.8, 'vignette');
  if (!Array.isArray(p.tint) || p.tint.length !== 3) throw new Error('Invalid tint');
  p.tint.forEach(v => inRange(v, 0, 2, 'tint channel'));
}
function pipeline(src, look) {
  validateLook(look);
  for (const v of src.data) {
    if (!Number.isFinite(v) || v < 0) throw new RangeError('Invalid scene color');
  }
  const exposed = expose(src, look.ev);
  const bright = extractBright(exposed, look.threshold);
  const glow = blur(bright);
  const combined = combine(exposed, glow, look.bloom);
  const mapped = toneMap(combined);
  const graded = gradeAndVignette(mapped, look);
  const output = mapFrame(graded, c => c.map(linearToSrgb));
  return { exposed, bright, glow, combined, mapped, graded, output };
}
function blendLook(a, b, t) {
  inRange(t, 0, 1, 'blend t');
  const u = t * t * (3 - 2 * t);
  const mix = (x, y) => x + (y - x) * u;
  return {
    ev: mix(a.ev, b.ev), threshold: mix(a.threshold, b.threshold),
    bloom: mix(a.bloom, b.bloom), saturation: mix(a.saturation, b.saturation),
    vignette: mix(a.vignette, b.vignette),
    tint: a.tint.map((v, k) => mix(v, b.tint[k]))
  };
}
function makeScene(w, h) {
  return mapFrame(frame(w, h), (_, x, y) => {
    const px = (x + 0.5 - w * 0.40) / h;
    const py = (h * 0.52 - y - 0.5) / h;
    const radius = 0.34;
    const radial2 = (px * px + py * py) / (radius * radius);
    let c = [0.025, 0.04, 0.06];
    if (radial2 <= 1) {
      const nx = px / radius;
      const ny = py / radius;
      const nz = Math.sqrt(1 - radial2);
      const lightLength = Math.hypot(-0.5, 0.65, 0.57);
      const d = Math.max(0, (-0.5 * nx + 0.65 * ny + 0.57 * nz) / lightLength);
      c = [0.035 + 0.35 * d, 0.06 + 0.65 * d, 0.08 + 0.95 * d];
    }
    if (x >= w * 0.72 && x < w * 0.84 && y >= h * 0.24 && y < h * 0.56) {
      c = [8, 3, 0.5];
    }
    return c;
  });
}
function ascii(src) {
  const symbols = ' .:-=+*#%@';
  const rows = [];
  for (let y = 0; y < src.h; y++) {
    let row = '';
    for (let x = 0; x < src.w; x++) {
      const i = (y * src.w + x) * 3;
      // Decode output for a simple relative-luminance preview.
      const c = [0, 1, 2].map(k => srgbToLinear(src.data[i + k]));
      row += symbols[Math.round(clamp(luminance(c)) * (symbols.length - 1))];
    }
    rows.push(row);
  }
  return rows.join('\n');
}
function stats(src) {
  let min = Infinity, max = -Infinity, sum = 0;
  for (const v of src.data) { min = Math.min(min, v); max = Math.max(max, v); sum += v; }
  return { min: +min.toFixed(6), max: +max.toFixed(6), mean: +(sum / src.data.length).toFixed(6) };
}

const neutral = { ev: 0, threshold: 1.4, bloom: 0, saturation: 1, vignette: 0, tint: [1, 1, 1] };
const warm = { ev: 0, threshold: 1.4, bloom: 0.22, saturation: 1.08, vignette: 0.2, tint: [1.04, 1, 0.93] };

// Numerical tests: no window, canvas, GPU or external asset is involved.
near(srgbToLinear(0.5), 0.21404114048223255);
near(linearToSrgb(0.5), 0.7353569830524495);
for (let i = 0; i <= 100; i++) {
  const v = i / 100;
  near(srgbToLinear(linearToSrgb(v)), v, 1e-7);
}
const constant = frame(7, 5, [0.2, 0.4, 0.8]);
const blurredConstant = blur(constant);
for (let i = 0; i < constant.data.length; i++) near(blurredConstant.data[i], constant.data[i]);
const onePixel = frame(1, 1, [2, 1, 0.5]);
const blurredOne = blur(onePixel);
for (let k = 0; k < 3; k++) near(blurredOne.data[k], onePixel.data[k]);
const impulse = frame(9, 9);
for (let k = 0; k < 3; k++) impulse.data[(4 * 9 + 4) * 3 + k] = 16;
const spread = blur(impulse);
near(spread.data[(4 * 9 + 4) * 3], 2.25);
near(spread.data[(4 * 9 + 3) * 3], 1.5);
near(spread.data[(3 * 9 + 4) * 3], 1.5);
let redSum = 0;
for (let i = 0; i < spread.data.length; i += 3) redSum += spread.data[i];
near(redSum, 16); // Interior impulse: kernel does not reach the frame boundary.
near(impulse.data[(4 * 9 + 4) * 3], 16); // Input was not overwritten.
const black = pipeline(frame(3, 2), warm);
for (const v of black.output.data) near(v, 0);
const low = extractBright(frame(1, 1, [0.5, 0.5, 0.5]), 1.4);
near(low.data[0], 0);
const brightWhite = extractBright(frame(1, 1, [4, 4, 4]), 1.4);
for (const v of brightWhite.data) near(v, 2.6);
near(expose(frame(1, 1, [1, 1, 1]), 1).data[0], 2);
near(toneMap(frame(1, 1, [4, 4, 4])).data[0], 0.8);
for (const t of [0, 0.25, 0.5, 0.75, 1]) validateLook(blendLook(neutral, warm, t));
near(blendLook(neutral, warm, 0).bloom, neutral.bloom);
near(blendLook(neutral, warm, 1).bloom, warm.bloom);
assert.throws(() => pipeline(frame(1, 1), { ...warm, ev: NaN }), RangeError); checks++;
assert.throws(() => pipeline(frame(1, 1), { ...warm, bloom: -1 }), RangeError); checks++;
assert.throws(() => pipeline(frame(1, 1), { ...warm, tint: [1, 1] })); checks++;
assert.throws(() => pipeline(frame(1, 1, [-1, 0, 0]), warm), RangeError); checks++;

const scene = makeScene(48, 24);
const savedScene = scene.data.slice();
const plain = pipeline(scene, neutral);
const styled = pipeline(scene, warm);
for (let i = 0; i < scene.data.length; i++) {
  near(scene.data[i], savedScene[i]);
  near(plain.combined.data[i], plain.exposed.data[i]);
  check(Number.isFinite(styled.output.data[i]), 'Output must be finite');
  check(styled.output.data[i] >= 0 && styled.output.data[i] <= 1, 'Output outside SDR');
}
check(styled.output !== scene, 'Must use a separate output');
check(styled.glow.data.some(v => v > 0), 'Expected bloom signal');
console.log(`PASS: ${checks} assertions`);
console.log('Neutral, still tone-mapped and sRGB-encoded:\n' + ascii(plain.output));
console.log('Warm look, bloom and vignette:\n' + ascii(styled.output));
console.log('scene HDR:', stats(scene));
console.log('warm output sRGB:', stats(styled.output));
console.log('half blend bloom:', blendLook(neutral, warm, 0.5).bloom);
```

### Đọc chương trình theo dữ liệu

`frame()` cấp buffer mới; `mapFrame()` không sửa nguồn. `expose()`, `extractBright()`, hai pass blur và `combine()` đều chạy trên dữ liệu tuyến tính chưa mã hóa đầu ra. `toneMap()` đưa dải sáng vào miền hẹp hơn. Sau grading/vignette, `linearToSrgb()` thực hiện mã hóa đầu ra.

`blurAxis()` dùng trọng số `[1,4,6,4,1]/16`, tổng bằng 1. Hai lần lọc tạo kernel 2D là tích ngoài của hai kernel 1D. Trọng số tâm là `(6/16)² = 36/256`; xung giá trị 16 ở tâm cho `2.25`. Một pixel sát tâm theo chiều ngang có trọng số `(4/16)(6/16)`, nên bằng `1.5`. Đây là kết quả số học có thể dự đoán trước, không chỉ là kiểm tra “chương trình không văng lỗi”.

Biên dùng clamp-to-edge. Với ảnh hằng, mọi mẫu đọc giống nhau nên ảnh phải được giữ nguyên. Với xung nằm sát biên, tổng năng lượng trên toàn ảnh hữu hạn không nhất thiết giữ như xung ở giữa do quy tắc mở rộng biên. Vì vậy test tổng bằng 16 chỉ áp dụng cho xung nội bộ mà kernel không chạm mép.

`neutral` là **trung tính về hiệu ứng nghệ thuật trong ví dụ**, không có nghĩa bỏ toàn bộ pipeline. Nó vẫn exposure ở 0 stop, tone map và mã hóa sRGB. Khi so A/B, cần biết “off” nghĩa là tắt gì. So ảnh HDR thô với ảnh SDR hoàn chỉnh không phải một phép so bloom công bằng.

### Dấu hiệu kết quả đúng và giới hạn kiểm thử

Các kiểm thử xác nhận phép chuyển đổi màu vòng về, blur ảnh hằng, trường hợp 1×1, xung và lân cận, bloom dưới/trên ngưỡng, exposure, tone mapping, đầu vào không hợp lệ, không sửa scene nguồn và miền đầu ra. Chương trình in `PASS: 14072 assertions`, hai khung ASCII 48×24 và các dòng số sau (làm tròn sáu chữ số thập phân trong `stats()`):

| Đầu ra | Giá trị dự kiến |
| --- | --- |
| `scene HDR` | `min: 0.025, max: 8, mean: 0.254578` |
| `warm output sRGB` | `min: 0.150441, max: 0.959287, mean: 0.286044` |
| `half blend bloom` | `0.11` |

Các thống kê đối chiếu đúng dữ liệu và profile của code; chúng không phải điểm chất lượng thị giác.

Bạn nên thấy tín hiệu biển sáng trong cả hai bản; bản warm có vùng lan sáng quanh biển và rìa tối nhẹ. Không dùng khác biệt của ký tự ASCII để kết luận tint “đẹp” hoặc “đúng”. Muốn kiểm tra hình ảnh, cần một trình xem hoặc một bản triển khai render thật, kiểm tra đúng không gian màu và xem trên màn hình đích.

Test CPU này không chứng minh shader biên dịch trên GPU, không kiểm tra định dạng render target, không đo GPU frame time, không kiểm tra chất lượng TAA/DOF, không xem được các vấn đề của VR hay thiết bị điều khiển. Những việc ấy phải nằm trong bước tích hợp riêng.

### Vì sao chọn thiết kế này và nhánh biên

1. **Giữ HDR đến sau combine:** biển có kênh đỏ bằng 8 còn phân biệt được với bề mặt dưới 1, nên threshold có ý nghĩa trước tone mapping; kẹp sớm sẽ phá thông tin không thể khôi phục.
2. **Buffer nguồn bất biến, blur tách hai chiều:** việc cấp đầu ra riêng loại phụ thuộc hướng duyệt và cho phép so xung với trọng số dự kiến. Kernel 5 tap hai lần chỉ cần 10 mẫu mỗi pixel ở mức thuật toán, nhưng chưa đủ kết luận thời gian GPU.
3. **Khóa exposure và dùng neutral có cùng output transform:** A/B cô lập bloom, tint, saturation, vignette thay vì vô tình so hai hợp đồng hiển thị khác nhau. Thay đổi nhiều hiệu ứng cùng lúc chỉ là demo tổng hợp; muốn tìm nguyên nhân phải bật/tắt từng thành phần.
4. **Profile hữu hạn và có giới hạn:** tham số sai như EV là `NaN`, bloom âm hoặc tint thiếu kênh bị từ chối thay vì lan lỗi tới cả ảnh. Nội suy được tách khỏi pipeline để chủ sở hữu comfort có thể áp lựa chọn người chơi sau cùng.

Nhánh biên 1×1 vẫn chạy nhờ clamp-to-edge: mọi tap đọc cùng pixel nên blur giữ nguyên màu. Ảnh đen với threshold 0 cho bright bằng 0 nhờ mẫu số có epsilon; đây không phải lời hứa về mọi đầu vào tùy ý. API tham chiếu giả định đối tượng frame do `frame()`/`makeScene()` tạo; tích hợp nhận ảnh bên ngoài phải bổ sung kiểm tra kích thước, độ dài buffer và miền màu trước khi gọi, không coi kiểm tra profile là bộ kiểm tra mọi định dạng ảnh.

## Từ reference tới pipeline của engine

### Lập bảng pass trước khi nối node

Trước khi triển khai, ghi một bảng như sau cho dự án cụ thể:

| Pass | Đầu vào | Đầu ra | Miền/độ phân giải | Cần kiểm tra |
| --- | --- | --- | --- | --- |
| Render cảnh | Geometry, material, lighting | Scene color, tùy chọn depth | HDR tuyến tính, kích thước render | Đúng camera, có transparency cần thiết |
| Bright extract | Scene đã exposure hoặc trước exposure theo thiết kế | Bright | HDR tuyến tính, có thể giảm kích thước | Threshold có đúng đơn vị |
| Blur | Bright hoặc mức mip trước | Glow | HDR tuyến tính | Texel size theo nguồn thực, không theo cửa sổ CSS |
| Combine | Scene và glow | HDR kết hợp | Cùng working space | Không đọc đích đang ghi |
| Output transform | HDR kết hợp | Ảnh đầu ra | Theo màn hình/định dạng | Không tone map hay encode lặp |
| UI | Ảnh thế giới, dữ liệu UI | Ảnh cuối | Hợp đồng compositing rõ | Chữ và tín hiệu không bị mất |

Nếu độ phân giải render khác độ phân giải cửa sổ, `1/width` trong shader phải là nghịch đảo kích thước texture đang lấy mẫu. Resize cần cập nhật camera, render target, bộ đệm bloom và các uniform texel size. Chỉ resize canvas mà quên chuỗi hậu kỳ dễ tạo ảnh kéo giãn hoặc radius sai.

### Một trình tự tích hợp có thể kiểm soát

1. Kết xuất cảnh trung tính và xác nhận texture màu/dữ liệu được gán đúng.
2. Lưu một góc camera và trạng thái ánh sáng làm mốc. Tạm khóa auto exposure.
3. Xác nhận output transform chạy đúng một lần, dùng ảnh xám và mảng màu để kiểm tra.
4. Thêm bloom với profile nhẹ. Cho phép xem riêng bright và glow.
5. Thêm grading từng thay đổi nhỏ, mỗi lần ghi lý do và ảnh A/B cùng điều kiện.
6. Tách chính sách UI; thử menu, phụ đề, biển 3D và biểu tượng nhỏ.
7. Thêm chuyển profile theo vị trí/thời gian, sau đó mới thử auto exposure nếu thiết kế cần.
8. Chạy build trên thiết bị đích, đo và chỉnh tier chất lượng.

Với engine có volume, xác định độ ưu tiên, vùng blend, cách cộng dồn hoặc ghi đè tham số. Với pipeline tự viết, tạo một chủ sở hữu duy nhất cho profile cuối cùng. Tránh để script sự kiện, script môi trường và script camera cùng ghi trực tiếp `bloomIntensity` trong một frame; kết quả sẽ phụ thuộc thứ tự chạy.

Trong Unreal, vị trí chèn post-process material trước/sau tone mapping đi kèm dữ liệu và chi phí khác nhau; đây là lý do phải kiểm tra điểm chèn thay vì chỉ sao chép graph. Tên vị trí và khả năng buffer phụ thuộc phiên bản/pipeline của dự án. [Epic Games: Post Process Materials](https://dev.epicgames.com/documentation/unreal-engine/post-process-materials-in-unreal-engine).

## Kiểm soát phong cách như một hệ thống

### Tạo “hợp đồng phong cách” ngắn và kiểm tra được

Một mô tả như “đẹp, điện ảnh, huyền ảo” không đủ để hai người chỉnh cùng hướng. Với nguyên mẫu khám phá, có thể đặt hợp đồng:

| Quyết định | Ý định | Tiêu chí quan sát |
| --- | --- | --- |
| Nền hơi lạnh, biển ấm | Giữ thứ bậc chú ý | Biển nổi bật mà hình dạng cửa còn rõ |
| Bloom chọn lọc vùng sáng cao | Gợi phát sáng | Tường xám không có màn sương sáng |
| Saturation vừa phải | Màu vật tương tác dễ nhận | Không mất khác biệt giữa các vùng màu liên quan |
| Không DOF trong lúc điều khiển | Giữ thông tin không gian | Nhìn được vật nhỏ ở khoảng cách cần thao tác |
| Vignette rất nhẹ, tùy chọn tắt | Tập trung mềm vào tâm | Chi tiết mép ảnh vẫn đọc được |
| UI ổn định | Người chơi hiểu thao tác | Chữ không bị blur, bloom hoặc grade đổi nghĩa |

Các tiêu chí này là yêu cầu của bài toán mẫu. Dự án khác có thể chọn phong cách khác, nhưng vẫn cần tiêu chí có thể kiểm tra khi camera và ánh sáng thay đổi.

### Phân lớp profile

Một cấu trúc dễ quản lý gồm:

- **Base look:** đặc tính chung của toàn trò chơi.
- **Environment look:** biến thiên hợp lý của phòng, ngoài trời, thời tiết hoặc thời điểm.
- **Gameplay overlay:** tín hiệu ngắn hạn được thiết kế có giới hạn và có phương án không dựa riêng vào hậu kỳ.
- **User comfort:** lựa chọn của người chơi, chẳng hạn tắt motion blur/vignette; nên được áp sau để không bị preset môi trường bật lại.
- **Quality tier:** quyết định kỹ thuật như độ phân giải bloom, số mức blur, không âm thầm đổi ngữ nghĩa gameplay.

Hãy quy định rõ tham số nào blend tuyến tính, tham số nào chọn theo ưu tiên và tham số nào thuộc quyền người chơi. Không trộn trực tiếp hai tên tone mapper hay hai chế độ boolean bằng một số thực rồi mong có hành vi xác định.

### Chuyển vùng không làm “bật công tắc hình ảnh”

Ví dụ `blendLook()` dùng `u=t²(3−2t)` cho `t` trong `[0,1]`. Hàm này có độ dốc bằng 0 tại hai đầu, giúp tránh điểm bắt đầu/kết thúc quá gắt khi `t` tăng đều. Tại giữa, `u=0.5`, bloom từ `0` đến `0.22` thành `0.11`.

`t` có thể đến từ thời gian `elapsed/duration` được kẹp hoặc từ khoảng cách trong vùng blend. Hai cách phục vụ hành vi khác nhau. Nếu người chơi quay đầu trong vùng, nội suy theo vị trí thường nên đảo chiều liên tục; nếu là hiệu ứng sự kiện, có thể muốn một đường bao theo thời gian. Đừng khởi động lại một phép blend từ đầu ở mỗi frame vì nó khiến chuyển cảnh phụ thuộc tần suất cập nhật.

EV là đại lượng logarithmic: nội suy từ `0` đến `2` stop ở giữa cho `1` stop, tức gain bằng 2, không phải trung bình hai gain 1 và 4 là 2.5. Đây có thể là lựa chọn hợp ý khi chỉnh theo stop, nhưng phải hiểu lựa chọn ấy.

## Ngân sách hiệu năng và chất lượng

### Ước lượng trước, đo sau

Ảnh 1920×1080 có 2.073.600 pixel. Một color buffer RGBA16F có 8 byte/pixel, nên cần 16.588.800 byte, xấp xỉ 15,82 MiB nếu bỏ qua padding và cách cấp phát riêng của driver. Hai buffer như vậy khoảng 31,64 MiB, chưa tính depth, history, buffer bloom, multisampling hoặc tài nguyên khác.

Giảm **cả chiều rộng và chiều cao** xuống một nửa cho 960×540, số pixel còn một phần tư. Một buffer RGBA16F lúc đó khoảng 3,96 MiB. Ba buffer bloom cỡ này cộng với hai buffer toàn cỡ vừa tính tạo mức cộng số học khoảng 43,51 MiB. Đây là ước lượng cho cấu hình giả định, không phải số VRAM thực tế của một engine.

Một pass toàn màn hình chỉ đọc một RGBA16F và ghi một RGBA16F đã tương ứng `16 × 2.073.600 × 60 ≈ 1,99 GB/s` lưu lượng logic ở 60 fps. Cache, nén, tile memory, cách gộp pass và nhiều yếu tố khác làm lưu lượng phần cứng khác con số này. Ý nghĩa của phép tính là: “shader ít dòng” không đồng nghĩa “miễn phí”.

### Chọn tối ưu theo nguyên nhân

- Giảm độ phân giải các bước blur khi vẫn giữ được quầng sáng mong muốn.
- Dùng blur tách được: kernel 5×5 trực tiếp cần 25 mẫu/pixel; hai chiều 5 tap cần tổng 10 mẫu/pixel, nhưng có thêm pass trung gian. Đây là so số mẫu lý thuyết, không tự suy ra GPU nhanh hơn đúng 2,5 lần.
- Gộp các thao tác đơn giản như tint và vignette khi không làm sai thứ tự hoặc khó kiểm tra.
- Tái sử dụng buffer có vòng đời không chồng nhau; đừng giữ debug texture lớn trong build nếu không cần.
- Bỏ pass khi thật sự tắt và điều đó không phá history hoặc tài nguyên của pipeline. Ví dụ CPU vẫn tính glow khi bloom bằng 0 để dễ đọc và kiểm thử, không phải bản tối ưu.
- Đo độ phân giải thực, kể cả device pixel ratio và dynamic resolution; cùng kích thước cửa sổ không có nghĩa cùng số pixel.
- Kiểm tra chất lượng ở cảnh xấu nhất: nhiều vùng sáng nhỏ, chuyển sáng/tối, camera quay và vật trong suốt.

Nếu ngân sách khung hình là khoảng 16,67 ms cho 60 fps, không được dành toàn bộ cho hậu kỳ. Cần chừa thời gian cho gameplay, animation, geometry, shading, UI và biến động thực tế. Dùng GPU profiler/timestamp thích hợp trên nền tảng đích, so cùng camera và workload. Không dùng thời gian chạy đoạn CPU reference để dự báo GPU mobile.

### Tier chất lượng phải giữ ý định

Tier thấp có thể dùng bloom giảm độ phân giải và bỏ grain/aberration; tier cao có lọc tốt hơn. Cả hai vẫn phải giữ hướng nhìn, tín hiệu tương tác và màu mang ý nghĩa gameplay. Nếu vật chỉ nhận ra nhờ một quầng sáng đắt tiền, hãy bổ sung hình dạng, tương phản cục bộ hoặc UI thích hợp thay vì buộc người chơi dùng tier cao.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Cảnh tối đi khi bật composer | Thiếu output transform hoặc sai working space làm mã đầu ra không khớp cách hiển thị | So bằng patch xám; xem output pass và texture annotations |
| Cảnh sáng bệch | Encode/tone mapping lặp làm đổi độ sáng hoặc nén tương phản lần nữa | Vẽ sơ đồ chuyển đổi, chỉ giữ một chủ sở hữu cho bước đầu ra |
| Bloom không xuất hiện | Trích sáng sau khi nén, threshold sai miền hoặc buffer bị kẹp khiến tín hiệu sáng vượt ngưỡng biến mất | Xem bright buffer, log giá trị HDR trước threshold |
| Cả ảnh phủ sương | Ngưỡng quá thấp hoặc cường độ quá lớn nâng nền, giảm tương phản quanh chữ | Khóa exposure, tăng threshold phù hợp, giảm intensity |
| Bloom thay đổi mạnh khi vào phòng | Exposure và threshold tương tác làm thay đổi tập pixel được trích sáng khi đổi phòng | Chọn rõ miền trước/sau exposure; chỉnh tốc độ thích nghi và profile |
| Blur lệch một hướng | Đọc dữ liệu vừa ghi hoặc texel size sai phá tính đối xứng và làm sai bán kính lọc | Dùng buffer riêng, test xung ở tâm và ảnh không vuông |
| Cạnh ảnh có vệt bất thường | Sampling ngoài miền/vùng copy đọc mẫu không mong muốn, tạo vệt hoặc rác ở mép | Kiểm tra wrap/clamp, kích thước nguồn và vùng copy |
| Chữ UI đổi màu hoặc nhòe | UI đi qua pass không mong muốn làm chữ bị nhòe hoặc đổi nghĩa màu | Kiểm tra thứ tự lớp UI, không chỉ giảm bloom toàn cục |
| Hình nhấp nháy khi camera đi | Threshold cứng, aliasing hoặc tương tác history gây tín hiệu thay đổi đột ngột theo frame | Tắt từng effect, dùng cảnh/đường camera cố định để cô lập |
| Đẹp ở một máy, lệch ở máy khác | Output, màn hình, tier, build hoặc phiên bản khác làm A/B không cùng điều kiện | So cấu hình cùng dữ liệu, kiểm tra trên nhiều thiết bị đích |

Một lần chẩn đoán nên thay **một yếu tố có kiểm soát**. Lưu ảnh scene color, bright, blur và final cùng frame. Nếu lỗi chỉ xuất hiện khi hai pass cùng bật, kiểm tra hợp đồng giữa chúng trước khi điều chỉnh hàng chục slider.

## Bài thực hành

### Bài 1: Chỉ ra dữ liệu đã mất

Một pipeline kẹp scene HDR vào `[0,1]`, sau đó trích bloom với threshold tuyến tính bằng `1.4`. Scene gốc chứa hai pixel xám `[2,2,2]` và `[8,8,8]`.

1. Hai pixel sau kẹp là gì?
2. Bright buffer có gì?
3. Chuyển threshold về `0.8` có khôi phục sự khác biệt độ sáng ban đầu không?
4. Hãy đề xuất sửa pipeline thay vì chỉ đổi threshold.

### Bài 2: Tính đúng miền và thứ tự

Với pixel xám `[4,4,4]`, `ev = -1`, threshold bằng `1.4`, chưa blur, bloom strength bằng `0.25`:

1. Tính pixel sau exposure.
2. Tính bright theo công thức của bài.
3. Giả sử glow tại pixel bằng chính bright ấy, tính combined.
4. Tính tone mapping từng kênh.
5. Giải thích vì sao không dùng trực tiếp con số này như mã sRGB cuối cùng.

### Bài 3: Ngân sách buffer

Một cấu hình giữ hai buffer RGBA16F ở 1280×720 và ba buffer RGBA16F ở 640×360. Bỏ qua depth, padding, history, mip và MSAA. Tính tổng byte và MiB, dùng `1 MiB = 1.048.576 byte`. Nêu hai lý do số đo bộ nhớ thực có thể khác.

### Bài 4: Bổ sung kiểm thử, không chỉnh mắt trước

Dựa trên chương trình:

- Thử ảnh 1×7 và 7×1 với màu hằng `[0.2,0.4,0.8]`; yêu cầu blur giữ từng kênh trong sai số `1e-10`.
- Với ảnh 3×3 màu `[4,4,4]`, `neutral` nhưng bloom lần lượt `0.1` và `0.4`, xuất giá trị **combined HDR** của mỗi cấu hình và xác nhận không kênh nào giảm; các tham số khác giữ nguyên.
- Thử ảnh đen 3×2 và threshold bằng 0; yêu cầu bright/output đều 0 và hữu hạn.
- Kiểm tra `blendLook()` không sửa mảng tint của hai profile nguồn.

Giải thích vì sao phát biểu “tăng bloom luôn làm người chơi nhìn rõ hơn” không được các kiểm thử số học này chứng minh.

### Bài 5: Thiết kế profile cho một đoạn chơi

Nguyên mẫu có hành lang xanh lạnh, phòng làm việc ấm và UI trắng. Người chơi có thể quay đầu ở cửa, dùng máy cấu hình thấp và tắt vignette.

Lập bảng base/environment/user/quality; chỉ rõ bên nào sở hữu bloom, tint, vignette, độ phân giải blur. Thiết kế blend để quay đầu không gây nhảy hình. Nêu cách kiểm tra UI và cách giữ lựa chọn tắt vignette qua cả hai phòng.

### Bài 6: Thí nghiệm A/B có thể lặp lại

Chọn ba trạng thái: đứng yên trước biển, quay camera ngang qua biển và đi từ tối ra sáng. Viết kế hoạch so neutral với warm, gồm camera/ánh sáng cố định, exposure, chất lượng, ảnh trung gian, tiêu chí dễ đọc và phép đo hiệu năng. Không chỉ viết “nhìn xem có đẹp hơn không”.

## Tự đối chiếu sau khi làm

<details>
<summary>Đáp án và định hướng kiểm tra</summary>

### Đáp án bài 1

Hai pixel đều thành `[1,1,1]`. Luminance bằng 1, thấp hơn threshold 1.4, nên bright đều đen. Hạ threshold về 0.8 chỉ cho cùng một bright ở cả hai pixel; sự khác biệt giữa 2 và 8 đã mất. Giữ scene color trong buffer HDR có độ chính xác phù hợp, trích/blur/cộng bloom trong miền đã quy định rồi mới tone map và mã hóa đầu ra SDR.

### Đáp án bài 2

Exposure một stop âm cho `[2,2,2]`. Luminance bằng 2, hệ số trích bằng `(2−1.4)/2 = 0.3`, bright là `[0.6,0.6,0.6]`. Với giả định glow đã nêu, combined là `[2.15,2.15,2.15]`. Sau tone mapping, mỗi kênh bằng `2.15/3.15 ≈ 0.682540`. Giá trị ấy còn tuyến tính trong hợp đồng của bài, nên vẫn phải đi qua grading/vignette nếu bật và mã hóa sRGB trước đầu ra phù hợp. Blur thật phụ thuộc lân cận; không được dùng giả định glow bằng bright cho mọi ảnh.

### Đáp án bài 3

Hai buffer lớn: `2 × 1280 × 720 × 8 = 14.745.600` byte. Ba buffer nhỏ: `3 × 640 × 360 × 8 = 5.529.600` byte. Tổng `20.275.200` byte, bằng `19.3359375 MiB`. Số thực có thể khác do cách cấp phát/padding của GPU, buffer được giữ/tái sử dụng khác nhau, hoặc tài nguyên thực tế gồm depth/history/mip/MSAA mà đề đã loại trừ. Không lấy sai đơn vị MB/MiB làm một lỗi engine.

### Gợi ý bài 4

Dùng `frame(1,7,[0.2,0.4,0.8])` và `frame(7,1,[0.2,0.4,0.8])`, so từng kênh trước/sau blur với epsilon. Với ảnh hằng `[4,4,4]`, bright và glow đều `[2.6,2.6,2.6]`; combined lần lượt là `[4.26,4.26,4.26]` và `[5.04,5.04,5.04]`. So hai `combined.data` trước tone mapping và grading; vì glow không âm và chỉ strength tăng, hiệu `combinedB−combinedA` phải không âm trong sai số phù hợp. Với đen và threshold 0, mẫu số được bảo vệ nên bright vẫn 0. Sao chép `neutral.tint`/`warm.tint`, gọi blend rồi đối chiếu mảng gốc.

Không được suy tính dễ đọc từ tính đơn điệu của một kênh. Bloom có thể nâng nền quanh chữ, giảm tương phản cục bộ và làm hình dạng kém phân biệt dù mọi giá trị đều tăng. Cần kiểm tra hình ảnh và nhiệm vụ chơi.

Có thể nối khối sau vào cuối chương trình mẫu để chạy toàn bộ nhóm kiểm tra của bài 4; các hàm và profile đã có sẵn trong cùng file:

```javascript
const exerciseStart = checks;
for (const [w, h] of [[1, 7], [7, 1]]) {
  const src = frame(w, h, [0.2, 0.4, 0.8]);
  const result = blur(src);
  for (let i = 0; i < src.data.length; i++) near(result.data[i], src.data[i]);
}
const testScene = frame(3, 3, [4, 4, 4]);
const weak = pipeline(testScene, { ...neutral, bloom: 0.1 });
const strong = pipeline(testScene, { ...neutral, bloom: 0.4 });
for (let i = 0; i < weak.combined.data.length; i++) {
  near(weak.combined.data[i], 4.26);
  near(strong.combined.data[i], 5.04);
  check(strong.combined.data[i] >= weak.combined.data[i], 'HDR channel decreased');
}
const blackZero = pipeline(frame(3, 2), { ...neutral, threshold: 0 });
for (const v of [...blackZero.bright.data, ...blackZero.output.data]) {
  check(Number.isFinite(v) && v === 0, 'Black must stay finite zero');
}
const savedNeutralTint = neutral.tint.slice();
const savedWarmTint = warm.tint.slice();
const mixed = blendLook(neutral, warm, 0.4);
mixed.tint[0] = 0;
for (let k = 0; k < 3; k++) {
  near(neutral.tint[k], savedNeutralTint[k]);
  near(warm.tint[k], savedWarmTint[k]);
}
console.log('Exercise 4 PASS:', checks - exerciseStart, 'assertions');
```

### Gợi ý bài 5

Base giữ pipeline/tonemapper ổn định và giới hạn bloom. Environment cung cấp tint/giá trị mục tiêu có phạm vi nhỏ. User comfort quyết định vignette cuối cùng bằng 0 nếu đã tắt, không để volume phòng ghi đè. Quality chọn độ phân giải/lọc blur nhưng không quyết định vật nào quan trọng. Dùng một trọng số liên tục theo vị trí vùng cửa; quay đầu làm trọng số đi ngược chứ không reset chuỗi timer mỗi frame. UI có chính sách compositing được xác nhận bằng chữ nhỏ, nền sáng/tối và cả hai profile.

### Gợi ý bài 6

Mỗi A/B dùng cùng đường camera, tốc độ, cảnh, ánh sáng, độ phân giải, tier và build; chỉ đổi profile được xét. Ban đầu khóa exposure để cô lập look, sau đó chạy riêng ca có exposure thích nghi. Lưu scene HDR, bright, glow và final ở các frame mốc. Tiêu chí gồm nhận được biển/cửa, đọc chữ UI, không mất vật ở rìa, không nhấp nháy hoặc quá mờ khi quay. Đo thời gian GPU với công cụ nền tảng sau giai đoạn ổn định, nhiều lượt và cả cảnh nhiều vùng sáng; ghi điều kiện đo thay vì công bố một số fps không ngữ cảnh.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời bằng lời của mình:

1. Vì sao normal map không được đối xử như một ảnh màu sRGB thông thường?
2. HDR nội bộ khác đầu ra HDR màn hình ở đâu?
3. Tại sao bloom không tự làm sàn được chiếu sáng?
4. Một threshold bloom cần đi kèm những thông tin miền/đơn vị nào?
5. Vì sao `toneMap(expose(C))` không tương đương `expose(toneMap(C))`?
6. Tại sao blur đọc/ghi tại chỗ có thể phụ thuộc hướng duyệt?
7. Neutral trong chương trình còn thực hiện những bước nào?
8. Vì sao LUT, volume hoặc tên preset không đủ xác định phong cách?
9. Điều gì xảy ra với lựa chọn comfort nếu profile phòng có quyền ghi đè vô điều kiện?
10. Những gì chỉ có thể kết luận sau khi tích hợp trên GPU và thiết bị thật?

<details>
<summary>Đáp án gợi ý cho 10 câu hỏi tự kiểm tra</summary>

1. **Normal map lưu hướng, không lưu màu hiển thị.** Giải mã sRGB như ảnh màu làm đổi các thành phần dùng tái dựng vector, nên hướng pháp tuyến và shading có thể sai; gán đúng vai trò texture dữ liệu theo engine.
2. **HDR nội bộ là khả năng chứa giá trị cảnh ngoài 0–1; HDR màn hình là hợp đồng xuất hình riêng.** Buffer float không tự cấu hình primaries, hàm truyền, metadata hoặc thiết bị hiển thị, nên ví dụ vẫn chỉ xuất SDR sRGB.
3. **Bloom chỉ lan tín hiệu trên ảnh đã có.** Nó không tính đường truyền ánh sáng từ biển tới sàn hoặc thay shading của sàn; muốn sàn được chiếu sáng cần giải pháp ánh sáng phù hợp.
4. **Threshold cần nêu working space/hàm truyền, cách đo độ sáng và vị trí so với exposure/tone mapping.** Giá trị `1.4` theo luminance tuyến tính sau exposure ở bài không cùng ý nghĩa với một threshold gamma-space của engine khác.
5. **Tone mapping phi tuyến nên đổi thứ tự cho kết quả khác.** Chẳng hạn kênh `C=1`, EV `+1`: tone map sau exposure cho `2/3`, còn nhân exposure sau tone map cho `2×1/2=1`; không được hoán đổi để tối ưu mà bỏ kiểm chứng.
6. **Pixel sau đọc lại kết quả vừa ghi của pixel trước.** Đầu vào không còn đồng nhất cho toàn pass, nên duyệt trái→phải khác phải→trái; dùng nguồn bất biến và đích riêng cho mỗi pass, đồng thời tuân thủ giới hạn API GPU.
7. **Neutral vẫn exposure 0 stop, trích/blur trong bản tham chiếu, combine với strength 0, tone map và encode sRGB.** Nó tắt thay đổi nghệ thuật, không phải bỏ hợp đồng đầu ra; bản CPU còn tính glow dù strength 0 vì mục tiêu dễ kiểm thử.
8. **Tên preset không mô tả miền màu, phiên bản, ánh sáng đầu vào, thứ tự hoặc mục tiêu gameplay.** LUT cần miền đúng; volume cần ưu tiên/blend rõ; phong cách còn phải được nghiệm thu qua camera, cảnh và chuyển động xác định.
9. **Lựa chọn người chơi có thể bị bật lại khi đổi phòng.** Đó là lỗi quyền sở hữu cấu hình, không phải chỉ một giá trị blend; áp lớp comfort cuối cùng và kiểm tra đi vào/ra cả hai vùng khi vignette đã tắt.
10. **Chỉ tích hợp thực mới xác nhận shader/tài nguyên có được hỗ trợ, hình ảnh khi chuyển động, chất lượng/comfort và chi phí GPU.** CPU reference chỉ chứng minh các phép số học trên đầu vào đã thử; nó không chứng minh hiệu năng hoặc cảm nhận trên thiết bị.

</details>

## Checklist trước khi xuất bản

- [ ] Có sơ đồ pass, miền màu và thời điểm exposure rõ ràng.
- [ ] Scene color HDR không bị kẹp sớm ngoài chủ ý.
- [ ] Output transform có một chủ sở hữu, không chuyển đổi lặp.
- [ ] Có chế độ xem riêng scene/bright/glow/final để chẩn đoán.
- [ ] Bloom giúp thứ bậc chú ý mà không xóa hình dạng và tương phản cần thiết.
- [ ] UI, phụ đề và tín hiệu gameplay còn dùng được với các tùy chọn comfort.
- [ ] Chuyển vùng mượt theo quy tắc xác định, không phụ thuộc thứ tự script.
- [ ] Đã kiểm tra resize, khung hình không vuông, tier thấp và dynamic resolution nếu có.
- [ ] Đo hiệu năng đúng build/nền tảng; không dùng số CPU reference làm bằng chứng GPU.
- [ ] Profile được lưu cùng phiên bản pipeline, lý do lựa chọn và ảnh tham chiếu có điều kiện rõ.

## Kết luận

Kiểm soát phong cách hình ảnh là kiểm soát một chuỗi quyết định: cảnh tạo ra dữ liệu gì, các pass biến đổi dữ liệu ấy ở miền nào, ai sở hữu profile cuối cùng và người chơi có còn đọc được điều cần thiết hay không. Hãy giữ pipeline trung tính đáng tin, thêm ít hiệu ứng có lý do, kiểm thử số học trước những lỗi cấu trúc và dùng quan sát/đo đạc trên thiết bị thật để chốt chất lượng. Một phong cách nhất quán, rõ ràng và bền vững trong chuyển động có giá trị hơn một preset chỉ đẹp ở một ảnh chụp.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu gốc của công cụ, được tra cứu ngày 17-12-2026. API, tên property và thứ tự tích hợp có thể khác theo phiên bản. Khi áp dụng vào dự án, khóa phiên bản và đối chiếu tài liệu tương ứng thay vì trộn hướng dẫn của các renderer khác nhau.

- [Three.js: Post Processing](https://threejs.org/manual/pages/post-processing.html) — mô hình render target, composer và chuỗi pass.
- [Three.js: Color Management](https://threejs.org/manual/pages/color-management.html) — phân biệt miền màu đầu vào, working space và đầu ra.
- [Three.js: OutputPass](https://threejs.org/docs/pages/OutputPass.html) — trách nhiệm tone mapping/chuyển đổi đầu ra và lưu ý về pass cần sRGB.
- [Unity: Bloom Volume Override reference for URP](https://docs.unity.com/en-us/engine/6000.6/manual/post-processing-and-full-screen-effects/urp/effect-list/bloom) — ví dụ định nghĩa tham số bloom và đánh đổi chất lượng/tài nguyên trong một pipeline cụ thể.
- [Godot: Screen-reading shaders](https://docs.godotengine.org/en/stable/tutorials/shaders/screen-reading_shaders.html) — thời điểm sao chép screen texture và các giới hạn khi đọc lại ảnh.
- [Epic Games: Post Process Materials](https://dev.epicgames.com/documentation/unreal-engine/post-process-materials-in-unreal-engine) — dữ liệu và điểm chèn của post-process material.
