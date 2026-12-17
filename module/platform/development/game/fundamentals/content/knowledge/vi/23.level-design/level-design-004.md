# Bố trí chướng ngại, kẻ địch, vật phẩm và phần thưởng

> **Trọng tâm bài học:** Bố trí vật cản, đối thủ vô hại, vật phẩm và phần thưởng để người chơi có lựa chọn đọc được và tiến trình được kiểm chứng theo luật.
> **Nguyên tắc cốt lõi:** Tách vật bắt buộc khỏi thưởng tùy chọn, rồi kiểm cả khả năng về đích lẫn đường khôi phục từ các trạng thái đạt được; một đường thắng và một ảnh chụp đẹp không thay thế được kiểm tích hợp và quan sát người chơi.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt vật cản vật lý, yếu tố thay đổi hành vi, nhân vật tạo sức ép, vật phẩm tiêu hao và phần thưởng xác nhận thành tích.
- Giải thích được một vị trí đặt vật làm thay đổi quyết định nào, tín hiệu nào phải xuất hiện trước quyết định ấy và người chơi còn lựa chọn gì.
- Đối chiếu kích thước lối đi với mô hình chuyển động; không nhầm đường đi trên đồ thị với khoảng trống thật của collider.
- Tách vật bắt buộc để hoàn thành màn khỏi phần thưởng tùy chọn, đồng thời phát hiện một vật bắt buộc bị đặt sau nhánh có thể bỏ lỡ.
- Kiểm tra bố trí tĩnh và lịch sử dụng lối của đối thủ bằng tìm kiếm trên trạng thái vị trí–pha–vật đã nhận.
- Lập một thử nghiệm chơi có câu hỏi cụ thể, biết điều gì có thể xác nhận bằng mã và điều gì phải nhìn, nghe hoặc quan sát trong bản dựng.

## 1. Bối cảnh và kiến thức đầu vào

Một màn chơi có thể đúng về va chạm mà vẫn sai về trải nghiệm: người chơi thấy một gói hạt hấp dẫn, đi theo nó, rồi phát hiện mình đã bỏ lỡ vật bắt buộc trước một lối đi một chiều. Cũng có thể mọi lối đều đi được nhưng lựa chọn không có ý nghĩa, vì nhánh dài hơn vừa tốn công vừa không mang lại điều người chơi quan tâm.

Bài này xem bố trí như việc xây dựng **những quyết định có thể đọc được**, không phải rải đủ bốn loại đối tượng lên bản đồ. Mỗi vật phải có công việc: đặt câu hỏi, cung cấp thông tin, thay đổi lựa chọn hoặc xác nhận kết quả. Hình ảnh, điều khiển, quy tắc và phần thưởng cùng tham gia vào công việc đó.

Ví dụ xuyên suốt là một trò chơi nhà kính không bạo lực. Robot đi trên các vùng ảo, nhận hạt giống và huy hiệu; một người làm vườn đối thủ vô hại đôi lúc sử dụng chung lối hẹp. “Kẻ địch” trong tên bài được hiểu là vai trò tạo sức ép hoặc cạnh tranh trong luật chơi, không có nghĩa ví dụ phải có chiến đấu. Các phép kiểm tra dưới đây là mô hình số học và đồ thị, không phải kết quả đo người chơi hoặc chứng nhận màn chơi dễ tiếp cận.

Nên biết tọa độ 2D, cập nhật theo bước mô phỏng, đồ thị có hướng, mảng/đối tượng JavaScript và ý nghĩa của một phép kiểm tra tự động. Không cần cài engine để chạy ví dụ. Khi đưa vào dự án thật, vẫn cần hiểu hệ va chạm, camera và quy tắc nhận vật phẩm của dự án đó.

Phạm vi ở đây là bố trí nội dung trong một màn. Bài không triển khai AI tổng quát, tìm đường tối ưu cho nhiều tác nhân, hệ vật lý liên tục, lưu game hoặc trình sinh màn tự động. Những hệ đó có thể cung cấp dữ liệu cho việc bố trí, nhưng không thay thế quyết định thiết kế.

## 2. Bốn loại đối tượng là bốn loại quan hệ với người chơi

### 2.1. Đừng phân loại chỉ theo prefab

Một thùng gỗ có thể là vật trang trí, vật cản, bục đứng hoặc vật tương tác. Chỉ tên prefab không cho biết vai trò trong màn. Hãy ghi rõ hợp đồng hành vi của từng loại.

| Loại theo công việc | Câu hỏi nó đặt ra | Dữ liệu cần biết | Một ví dụ không bạo lực |
|---|---|---|---|
| Vật cản | Đi đâu, lúc nào, bằng cách nào? | Vùng chiếm chỗ, luật đi qua, cách khôi phục | Chậu cây chặn một ô, buộc chọn hành lang khác |
| Đối tượng tạo sức ép | Có nên hành động ngay hay đợi/đổi đường? | Lịch sử dụng không gian, tín hiệu báo trước, quyền ưu tiên | Người làm vườn đẩy xe qua lối phụ theo chu kỳ |
| Vật phẩm phục vụ luật | Có đủ điều kiện hoặc tài nguyên không? | Sở hữu, tiêu hao, giới hạn, khả năng nhận lại | Hạt mở cổng cần mang đến lối ra |
| Phần thưởng | Điều gì trong hành động vừa được ghi nhận? | Điều kiện cấp, giá trị, thời điểm xác nhận | Huy hiệu cho việc khám phá một nhánh phụ |

Một hạt giống có thể đồng thời là vật phẩm và phần thưởng, nhưng hai vai trò phải được mô tả riêng. Nếu nó bắt buộc để mở cổng, việc bỏ qua nó không còn là lựa chọn “không lấy thưởng”. Nếu đó chỉ là huy hiệu sưu tầm, không nên âm thầm dùng nó làm điều kiện kết thúc màn.

Trong tài liệu bố trí, với mỗi đối tượng hãy viết một câu dạng:

> “Đặt đối tượng này ở đây để người chơi cân nhắc ___, dựa trên tín hiệu ___; nếu không chọn nó, người chơi vẫn có thể ___.”

Nếu ba chỗ trống không điền được cụ thể, hãy thử bỏ đối tượng khỏi blockout. Một vật không có công việc vẫn có thể hữu ích về trang trí, nhưng cần được đưa sang lớp trang trí, không dùng để biện minh cho độ khó.

### 2.2. Vị trí phải gắn với trạng thái

Câu “vật ở tọa độ này” còn thiếu nhiều thông tin:

- Nó có từ đầu, xuất hiện sau một sự kiện hay chỉ khi người chơi đã có kỹ năng?
- Nó có thể được nhận nhiều lần không?
- Đường quay lại còn tồn tại sau khi một cửa đổi trạng thái không?
- Hai hình ảnh khác nhau có cùng luật, hay cùng hình ảnh lại có luật khác nhau?
- Đối thủ đang ở pha nào khi người chơi đến?
- Nếu tải lại checkpoint, vật đã nhận và cổng đã mở có khôi phục cùng nhau không?

Vì vậy, một bản bố trí đầy đủ gồm **không gian + điều kiện + lịch thời gian + trạng thái sở hữu**. Bản đồ hình ảnh là một cách nhìn vào bản bố trí, không phải toàn bộ bản bố trí.

### 2.3. Tách lớp để kiểm tra độc lập

Một cấu trúc dễ làm việc có ít nhất bốn lớp logic:

1. **Địa hình và lối đi:** nơi có thể đứng/đi, cạnh một chiều, cửa và vùng chặn.
2. **Tương tác và sở hữu:** vật phẩm, điều kiện nhận, nơi dùng, trạng thái đã nhận.
3. **Sức ép động:** chu kỳ chiếm chỗ, cửa sổ có hiệu lực, điểm chờ và nhánh thay thế.
4. **Tín hiệu và trình bày:** nhãn, hình dạng, hướng dẫn, âm báo tùy chọn, hiệu ứng xác nhận.

Lớp trình bày có thể tắt bớt để xem bố trí, nhưng tín hiệu mang thông tin bắt buộc không được biến mất trong bản dựng thực tế. Ngược lại, trang trí có vẻ “đi được” nhưng không đi được phải được xem xét như một lỗi ngôn ngữ hình ảnh.

Godot hỗ trợ tổ chức bản đồ bằng nhiều `TileMapLayer`; dữ liệu vẽ, va chạm và điều hướng vẫn cần cấu hình đúng cho mục đích riêng. Tách lớp biên tập giúp quản lý, không tự chứng minh những dữ liệu ấy khớp nhau. [Godot: Using TileMaps](https://docs.godotengine.org/en/4.5/tutorials/2d/using_tilemaps.html)

## 3. Đi từ quyết định đến vị trí, không đi từ khoảng trống đến prefab

### 3.1. Một chuỗi quyết định nhỏ

Xét một đoạn nhà kính:

1. Người chơi đi tới ngã rẽ.
2. Thấy cổng đích và bảng yêu cầu “Mang hạt mở cổng”.
3. Thấy đường rộng tiếp tục đến cổng.
4. Thấy nhánh phụ có huy hiệu và nối trở lại trước lối xuống một chiều.
5. Thấy lối hẹp khác có xe đẩy hoạt động theo chu kỳ.
6. Chọn đi thẳng, khám phá hoặc đợi nhịp phù hợp.

Bố trí tốt không ép mọi người chọn giống nhau. Nó làm cho khác biệt giữa các lựa chọn đủ rõ để quyết định có căn cứ. Người chơi tìm đường kết thúc có thể đi rộng; người thích sưu tầm có thể lấy cả hai gói thưởng; người đang học điều khiển không cần bị buộc vào lối hẹp ngay lần đầu.

Tại mỗi điểm quyết định, tách ba loại thông tin:

- **Biết chắc:** mục tiêu hiện tại, vật đang sở hữu, đường vừa đi, luật đã được dạy.
- **Có thể quan sát:** hình dạng lối đi, phần thưởng nhìn thấy, lịch biểu hiện của đối thủ.
- **Chưa biết có chủ ý:** nội dung nhánh khám phá, bí mật tùy chọn, kết quả của một thử nghiệm không gây mất tiến trình bắt buộc.

Không dùng “khám phá” làm lý do để giấu một điều kiện thiết yếu ngay trước lựa chọn không thể đảo ngược. Bí mật tùy chọn có thể mơ hồ; cái giá của việc tiếp tục màn cần đủ rõ.

### 3.2. Ba vùng quanh một tương tác

Thay vì chỉ đặt tâm vật thể, hãy đánh dấu:

- **Vùng nhận biết:** có cơ hội phát hiện đối tượng và hiểu loại thông tin nó mang.
- **Vùng quyết định:** còn đủ không gian/thời gian để chọn hành động khác.
- **Vùng cam kết:** luật đã bắt đầu áp dụng; ví dụ đi xuống lối một chiều hoặc gửi yêu cầu nhận vật.

Ba vùng này không nhất thiết là ba collider. Đây là ba mốc thiết kế cần kiểm tra. Một sprite có thể xuất hiện trên màn hình nhưng bị che bởi HUD, quá nhỏ, cùng màu nền hoặc bị hiệu ứng khác lấn át. Vì vậy, “camera chứa điểm này” không đồng nghĩa “người chơi đã nhận biết luật”.

Một phần thưởng đặt ở cuối nhánh có thể tạo lực hút. Nếu lực hút kéo người chơi qua vùng cam kết trước khi họ đọc được tín hiệu của đối thủ, hãy thay đổi vị trí hoặc cách báo, không chỉ tăng thời gian phản ứng bằng con số.

### 3.3. Một biến mới mỗi lần cần học

Lần đầu giới thiệu xe đẩy dùng chung hành lang, có thể dùng:

- Hành lang đủ rộng để quan sát và chờ.
- Một chu kỳ ngắn, lặp đều.
- Nhãn/hình dạng đường đi không dựa vào màu đơn độc.
- Phần thưởng nhỏ nằm ngoài hành lang để không phân tán sự chú ý.
- Nhánh rộng tiếp tục màn nếu người chơi chưa muốn thử.

Lần sau mới kết hợp lịch xe với đường nhánh, việc mang vật hoặc mức thưởng cao hơn. “Tăng độ khó” không bắt buộc là thêm nhiều đối tượng. Nó có thể là giảm số thông tin hiển nhiên, yêu cầu kết hợp hai luật đã học hoặc tăng độ chính xác nhưng giữ nguyên cách đọc tín hiệu.

Nếu vừa dạy luật, vừa đổi camera, vừa thêm vật phẩm mới và vừa thay âm báo, dữ liệu chơi thất bại sẽ khó giải thích. Không biết người chơi thiếu kỹ năng nào hoặc không nhận ra tín hiệu nào.

## 4. Kiểm tra kích thước, tầm nhìn và khoảng báo trước

### 4.1. Đơn vị phải được ghi vào dữ liệu

Ít nhất phân biệt:

- Ô biên tập: chỉ số nguyên trên lưới.
- Đơn vị thế giới: kích thước collider và tốc độ chuyển động.
- Pixel hoặc đơn vị giao diện: kích thước chữ, biểu tượng, HUD.
- Bước mô phỏng: đơn vị thứ tự cập nhật.
- Giây: thời gian trải nghiệm hoặc thời gian mô phỏng có quy tắc chuyển đổi rõ ràng.

Không so “hành lang rộng 2 ô” với “robot bán kính 0,35” trước khi biết mỗi ô là bao nhiêu đơn vị thế giới. Không lấy số cạnh trên đồ thị làm số giây nếu mỗi cạnh có chiều dài và thời gian khác nhau.

Ở ví dụ chạy được của bài, cạnh đồ thị tốn một bước trừu tượng. Tọa độ của vùng chỉ giúp phác sơ đồ; khoảng cách hai tâm không quyết định thời gian di chuyển. Đây là giới hạn có chủ ý để tách bài toán bố trí logic khỏi mô phỏng động học.

### 4.2. Khoảng trống có tính đến hình dạng người chơi

Với mô hình rất đơn giản: lối thẳng, tường song song, nhân vật là đĩa bán kính `r` và muốn có biên trống `m` ở mỗi bên, yêu cầu sơ bộ là:

```text
bề_rộng_lối >= 2 × r + 2 × m
```

Ví dụ `r = 0,35` và `m = 0,20` thì bề rộng tối thiểu theo mô hình là `1,10` đơn vị. Lối `1,20` đạt điều kiện số học; lối `1,05` không đạt.

Đây không phải định luật cho mọi controller. Góc cua, dạng capsule, độ dốc, bước qua mép, độ phân giải va chạm, animation, camera và tốc độ đều có thể làm trải nghiệm khác. Khoảng trống hợp lệ về hình học cũng có thể quá khó điều khiển. Hãy kiểm tra trong engine bằng kích thước collider thật, không dựa vào khoảng trống giữa hai sprite.

Khi thay trang phục hoặc skin, giữ hợp đồng collider nếu đó là luật của trò chơi. Nếu luật thay đổi theo kích thước, hình ảnh và chỉ dẫn phải nói điều đó. Không để người chơi học nhầm từ một ngoại lệ không được báo.

### 4.3. Khoảng báo trước không phải một con số “phản xạ chuẩn”

Trong một tình huống không đổi hướng đơn giản:

```text
thời_gian_dẫn_sơ_bộ = khoảng_cách_đến_mốc_cam_kết / tốc_độ_tiếp_cận
```

Một tín hiệu cách mốc 6 đơn vị, tốc độ 3 đơn vị/giây cho khoảng dẫn hình học 2 giây. Nó không chứng minh người chơi có 2 giây để hiểu và hành động. Cần xét khi nào tín hiệu thực sự được vẽ, có bị che hay không, có cần đọc chữ, có phải quay camera và có điều chỉnh tốc độ hay không.

Nếu người chơi có thể tăng tốc gấp đôi thì khoảng dẫn hình học chỉ còn 1 giây. Có thể cần dời tín hiệu, giới hạn tốc độ trong một vùng được báo rõ, hoặc cho một điểm dừng an toàn. Không nên âm thầm giảm tốc chỉ để làm một bố trí khó đọc trông có vẻ vượt qua được.

Đừng lấy một ngưỡng nội bộ rồi gọi nó là phù hợp cho mọi người. Dùng nó làm điều kiện kiểm thử ban đầu, sau đó quan sát những nhóm người chơi và phương án điều khiển mà sản phẩm dự định hỗ trợ.

### 4.4. Tính dễ đọc phải giữ ý nghĩa khi bỏ một kênh

Một vật bắt buộc có thể có hình hạt lá, viền riêng và nhãn “Hạt mở cổng”. Huy hiệu tùy chọn có hình sao, nằm trên bảng nhánh phụ và có nhãn khác. Như vậy, thông tin bắt buộc/tùy chọn không chỉ là xanh/vàng.

Nhiều dấu hiệu thị giác vẫn không thay thế được đường truyền phi thị giác cho người không sử dụng được hình ảnh. Khi phạm vi hỗ trợ yêu cầu, cần thiết kế thêm cách nhận biết, định hướng và tương tác bằng kênh phù hợp, không chỉ một tiếng báo không rõ nghĩa. Xbox XAG 103 phân biệt việc bổ sung hình dạng cho màu với việc truyền thông tin qua nhiều giác quan. [Xbox: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues)

Phần kiểm thử số học trong bài không kiểm tra được chất lượng chữ, khả năng nghe, điều hướng phi thị giác hoặc cảm giác dùng thiết bị thật.

## 5. Đối tượng động tạo lựa chọn bằng luật công khai

### 5.1. Xem lịch sử dụng không gian là một phần của bố trí

Vật cản tĩnh trả lời “đi qua được không?”. Đối tượng động còn đặt câu hỏi “ở thời điểm nào?”. Một lối rộng nhưng bị xe đẩy chiếm liên tục có thể khó hơn lối hẹp nhưng có khoảng nghỉ rõ ràng.

Với mỗi khu vực chia sẻ, ghi rõ:

- Chu kỳ hoặc điều kiện kích hoạt.
- Cảnh báo trước khi chiếm chỗ.
- Độ dài cửa sổ có thể đi.
- Người chơi có thể chờ ở đâu.
- Có nhánh khác hoặc cách lùi lại không.
- Ai có quyền ưu tiên khi hai yêu cầu xảy ra cùng bước.
- Luật có tiếp tục khi tạm dừng hay ra khỏi vùng mô phỏng không.

Không cần biến các câu này thành HUD dày đặc. Chúng có thể hiện qua chuyển động, đường kẻ, bảng chỉ dẫn và trạng thái rõ ràng. Tuy nhiên, lời giải thích trong tài liệu phải đủ cụ thể để lập trình và kiểm thử giống nhau.

### 5.2. Đừng đặt phần thưởng trong một cam kết chưa thể đọc

Một lỗi bố trí phổ biến là đặt vật phẩm hút mắt trước đối tượng động chỉ vài pixel. Người chơi tập trung vào nhận vật, animation hoặc thông báo thưởng che lấp thay đổi ngay sau đó.

Có bốn cách sửa khác nhau:

1. Dời phần thưởng về sau khi quyết định đã được thực hiện.
2. Dời tín hiệu báo trước về trước vùng hút chú ý.
3. Tạo khoảng đệm đủ để người chơi dừng và quan sát lại.
4. Giảm yếu tố trình bày không thiết yếu tại thời điểm đó.

Không phải lúc nào cũng nên giảm tốc độ đối thủ. Nếu vấn đề là tín hiệu bị che thì thay tham số khó có thể giữ nguyên lỗi trong một cấu hình camera khác.

### 5.3. Quyền chiếm chỗ phải thống nhất

Trong mô hình rời rạc của bài, tại bước mới:

1. Xác định pha của đối thủ.
2. Tạo các hành động ứng viên của người chơi, gồm đi hoặc đợi.
3. Loại hành động đến vùng đang được đối thủ đặt chỗ.
4. Loại đổi chỗ trực tiếp nếu cả hai đầu của chuyển động đối thủ được biểu diễn.
5. Nhận vật tại vùng đến.
6. Kiểm tra điều kiện cổng.

Mô hình này không mô phỏng đoạn đường giữa hai vùng. Hai đường đi cắt nhau ở giữa cạnh vẫn có thể va chạm trong engine, dù hai tâm cuối bước khác nhau. Vì thế, lịch đặt chỗ theo vùng chỉ là một lớp kiểm tra logic. Không tắt va chạm thật rồi coi mô hình đã đảm bảo an toàn chuyển động.

Đối thủ trong ví dụ đôi lúc ở ngoài miền đang xét, được ký hiệu `null`. Điều đó không phải dịch chuyển nhân vật trong trò chơi. Nó chỉ nói vị trí ấy thuộc một làn riêng mà mô hình không mô tả. Tích hợp thật phải có đường vào/ra và cách hiển thị phù hợp.

## 6. Phần thưởng phải phù hợp với lựa chọn và tài nguyên

### 6.1. Tách ba loại giá trị

Một phần thưởng có thể đem lại:

- **Tiến trình:** mở một tuyến hoặc xác nhận mục tiêu.
- **Công cụ:** cho phép một hành động hoặc bổ sung tài nguyên.
- **Biểu đạt/thành tích:** điểm, huy hiệu, vật sưu tầm hoặc một góc nhìn thú vị.

Không nên so mọi thứ bằng cùng một con số điểm. Một vật mở cổng có giá trị điều kiện, không chỉ “đáng một điểm”. Một bình tưới có thể vô dụng với người đã đủ tài nguyên nhưng có ích với người khác. Một huy hiệu không đổi luật nhưng hấp dẫn người muốn hoàn thành bộ sưu tập.

Để đánh giá một nhánh, ghi riêng: phần thưởng nhận được, công sức thêm, thông tin cần học, khả năng quay lại và tác động khi bỏ qua.

### 6.2. Không đặt tài nguyên cần dùng sau nơi bắt buộc phải dùng nó

Ví dụ lỗi:

- Cổng cần một hạt.
- Một nhánh tùy chọn có hạt duy nhất.
- Đường chính đi xuống vùng không quay lại được.
- Người bỏ qua nhánh vẫn đến trước cổng nhưng không thể kết thúc.

Đi từ đầu vẫn tồn tại một đường thắng, nên phép kiểm “có thể đến đích không?” có thể báo đạt. Nhưng một trạng thái hợp lệ khác lại bị kẹt. Cần phân biệt:

- Có ít nhất một chuỗi hành động kết thúc được.
- Mọi trạng thái có thể đạt tới trong phạm vi luật đang xét còn ít nhất một chuỗi kết thúc.

Hai yêu cầu khác nhau. Không phải thể loại nào cũng đòi điều kiện thứ hai tuyệt đối; một câu đố có thể cho phép thử sai và dùng reset công khai. Nhưng nếu thiết kế tuyên bố không có kẹt tiến trình và không định nghĩa reset, cần kiểm tra điều kiện mạnh hơn.

### 6.3. Đặt vật hồi phục theo nhu cầu có thể đến được

Nếu game có năng lượng tiêu hao, hãy kiểm tra:

- Người chơi có thể đến vật bổ sung với mức tối thiểu hợp lệ không?
- Có cần tiêu tài nguyên để nhận chính tài nguyên đó không?
- Phần bổ sung có bị đối thủ lấy mất trước khi người chơi tới không?
- Nó hồi vô hạn, hồi theo thời gian hay chỉ một lần?
- Người chơi có thể chi hết nguồn lực vào việc không bắt buộc rồi bị khóa không?
- Checkpoint khôi phục vật và nguồn lực theo cùng một hợp đồng không?

Đừng chỉ cộng tổng năng lượng trên toàn màn. Nguồn cung không thể đến được trước điểm cần dùng không giúp mở khóa tiến trình. Tương tự, việc có thể farm vô hạn ở đầu màn có thể phá hỏng ý nghĩa của nhánh thưởng sau đó.

Ví dụ chạy được không có năng lượng tiêu hao; lựa chọn bỏ giới hạn này giúp đồ thị hữu hạn nhỏ và làm rõ lỗi bố trí vật bắt buộc. Không suy rộng kết quả sang một phiên bản có chi phí, vật phẩm bị mất hoặc đối thủ có thể nhận vật.

### 6.4. Tỷ lệ thưởng/công chỉ là công cụ đọc thiết kế

Ở nhà kính mẫu, đường kết thúc ngắn nhất là 4 bước; đường nhận hết vật là 6 bước. Điểm tương ứng là 1 và 6. Nhánh đầy đủ thêm 2 bước và 5 điểm.

Có thể ghi “5 điểm cho 2 bước thêm” để so sánh hai bản bố trí trong cùng mô hình. Không thể từ đó kết luận mọi người sẽ chọn đường dài. Họ có thể quan tâm tốc độ, sự mới lạ, độ chắc chắn, thành tích hoặc đơn giản là không thấy huy hiệu.

Nếu một phương án luôn tốt hơn ở mọi mục tiêu mà thiết kế quan tâm, phương án kia có thể là lựa chọn giả. Nhưng sự khác biệt về sở thích không phải lỗi phải cân bằng thành cùng một giá trị kỳ vọng.


## 7. Ví dụ hoàn chỉnh: hai nhánh thưởng trước và sau ngã rẽ

Sản phẩm đầu-cuối cần bàn giao gồm bản bố trí có ID `greenhouse-placement-v1`, bộ luật vị trí–pha–vật, chương trình kiểm tra tự chứa ở mục 8 và báo cáo cho ba ca gốc, đặt sai hạt và sửa đường quay lại. Chạy `node placement.js` phải tái tạo đúng JSON ở mục 8.3; báo cáo số học được bàn giao cùng các giới hạn tích hợp, không thay cho scene đã chạy thử. Bốn lý do thiết kế tại mục 7.3 và ba loại kết quả ở mục 7.4–7.5 là tiêu chí đọc báo cáo, không chỉ là chú thích cho hình.

### 7.1. Đầu vào cố định

Bản mẫu có bảy vùng logic. Đây không phải bảy ô kề nhau của một tilemap; một cạnh là một lần chuyển vùng, luôn tốn một bước trừu tượng. Tọa độ chỉ giúp bố cục sơ đồ.

| Vùng | Tọa độ phác thảo | Vai trò |
|---|---:|---|
| S | (0, 0) | Điểm bắt đầu, không có vật và không bị đối thủ chiếm |
| A | (2, 0) | Nhận hạt mở cổng bắt buộc; nhìn thấy lựa chọn phía trước |
| F | (4, 0) | Ngã rẽ trước đoạn một chiều |
| O | (2, 2) | Nhánh phụ có huy hiệu, nối lại A và F |
| C | (6, 0) | Lối phụ có gói hạt và một pha bị đối thủ chiếm |
| D | (6, 2) | Vùng hội tụ; đi được sang C nhưng không quay về F trong bản gốc |
| X | (8, 2) | Cổng kết thúc; chỉ nhận vào khi đã có hạt bắt buộc |

Các cạnh hai chiều: S–A, A–F, A–O, O–F, C–D.

Các cạnh một chiều: F→C, F→D, D→X.

Đi xuống F→D hoặc F→C là cam kết không quay lại khu A/O trong bản gốc. Không có rơi vật lý, tổn thương hoặc mất điểm. Đây là quy tắc kết nối vùng trong một trò chơi ảo.

Ba vật được tự động nhận khi đến vùng:

| ID ổn định | Vùng | Điểm | Có bắt buộc để ra X? | Dấu hiệu minh họa |
|---|---|---:|---|---|
| seed | A | 1 | Có | Hình lá + nhãn “Hạt mở cổng” |
| badge | O | 3 | Không | Hình sao + nhãn “Huy hiệu nhánh phụ” |
| packet | C | 2 | Không | Hình lục giác + nhãn “Gói hạt tùy chọn” |

Một vật chỉ tính một lần trong một lượt. Cổng đòi vật `seed`, không đòi tổng điểm. Hai vật tùy chọn cộng lại nhiều điểm hơn hạt nhưng không thay thế hạt.

Đối thủ có chu kỳ bốn pha `0, 1, 2, 3`. Ở pha 1, vùng C được đặt chỗ; các pha khác đối thủ ở làn riêng không được mô tả. Bắt đầu ở pha 0. Mỗi hành động, kể cả đợi, tăng pha một đơn vị theo modulo 4. Hành động xét vùng bị chiếm ở **pha đến**, không phải pha đi.

```mermaid
flowchart LR
  S["S · bắt đầu"] <--> A["A · hạt bắt buộc"]
  A <--> F["F · chọn nhánh"]
  A <--> O["O · huy hiệu tùy chọn"]
  O <--> F
  F --> C["C · gói hạt; tránh pha 1"]
  F --> D["D · hội tụ"]
  C <--> D
  D --> X["X · cổng cần hạt"]
  R["Làn riêng của đối thủ"] -. "lịch chiếm C" .-> C
```

Sơ đồ giúp đọc cấu trúc nhưng không biểu diễn chiều rộng hành lang, hình camera hoặc thời gian di chuyển thật. Hai mũi tên hai chiều không có nghĩa tự động có đủ khoảng tránh nhau trong engine.

### 7.2. Đầu ra cần kiểm tra

Bản gốc phải trả lời được bốn câu:

1. Có thể kết thúc từ S không?
2. Có đường kết thúc sau khi nhận đủ ba vật không?
3. Có trạng thái nào đi tới được nhưng không còn đường kết thúc không?
4. Những kết luận trên còn đúng khi bắt đầu ở pha khác của đối thủ không?

Đường ngắn nhất được kỳ vọng:

```text
S0 → A1 → F2 → D3 → X0
4 bước, sở hữu hạt bắt buộc, 1 điểm.
```

Một đường nhận đủ vật được kỳ vọng:

```text
S0 → A1 → O2 → F3 → C0 → D1 → X2
6 bước, nhận cả ba vật, 6 điểm.
```

Trong ký hiệu `A1`, chữ là vùng và số là pha, không phải số lượng vật. Ở C0, bước tiếp theo đi sang D1; đối thủ chiếm C1 nhưng không chặn D1. Một hành động đợi ở C0 lại bị từ chối vì sẽ giữ người chơi tại C1 đang được đặt chỗ.

Ở F0, đi thẳng sang C1 bị từ chối. Người chơi có thể chọn D1 hoặc đợi ở F1 để cân nhắc. Bản mẫu không tự động đẩy người chơi đi; trình điều khiển engine thật vẫn cần phản hồi rõ cho một yêu cầu không được chấp nhận.

### 7.3. Bốn quyết định thiết kế cần bảo vệ

**Đặt vật bắt buộc ở A trước điểm không quay lại.** Mọi đường từ S đến F đều qua A hoặc O nhưng từ S muốn tới O vẫn qua A; vì vậy không thể bỏ hạt trong mô hình tự động nhận. Nếu game thật đòi bấm nút nhận, điều kiện “đi qua A” không còn đủ và phải thêm trạng thái “đã tương tác” vào kiểm tra.

**Cho huy hiệu O một vòng nối lại.** Người chơi thử nhánh phụ không phải quay lại cùng một hành lang cụt. Vòng này tạo thêm một bước cho đường kết thúc có huy hiệu, thay vì tự động nhân đôi toàn bộ thời gian đi nhánh. Hình học thật vẫn cần cho thấy hướng nối lại, nếu không vòng hữu ích trên đồ thị vẫn gây lạc trong camera.

**Giữ lối F→D không phụ thuộc lịch C.** Phần thưởng C không biến thành điều kiện tiến trình. Người chưa muốn đọc chu kỳ đối thủ vẫn kết thúc được. Nếu cần dạy chu kỳ như kỹ năng bắt buộc, phải thay mục tiêu học và thêm vùng giới thiệu phù hợp, không lén bỏ nhánh rộng.

**Không tiêu điểm ở cổng.** Điểm là phản hồi thành tích; vật mở cổng là điều kiện. Hai đại lượng tách nhau giúp tránh lỗi “chi tiêu thưởng ở nơi khác làm không kết thúc được”. Nếu sản phẩm chủ đích cho phép chi tiêu vật mở cổng, việc khôi phục tài nguyên phải trở thành luật được mô hình hóa.

### 7.4. Một biến thể sai nhưng vẫn có đường thắng

Đổi vị trí của `seed` và `badge`:

- Hạt bắt buộc chuyển sang O.
- Huy hiệu tùy chọn chuyển sang A.
- Các cạnh và lịch đối thủ giữ nguyên.

Người chọn S→A→O→F→D→X vẫn thắng. Tuy nhiên, người chọn S→A→F→D chưa có hạt; từ D chỉ có thể qua lại C hoặc thử cổng X đang khóa. Không có cạnh trở lại O.

Do đó, `startCanFinish=true` không đủ. Mã sẽ tìm được 11 trạng thái đi tới được nhưng không còn cách kết thúc. Con số 11 phụ thuộc đúng lịch pha, các vật và luật của bản mẫu; không phải “11 vị trí bị kẹt”. Cùng vùng D có nhiều pha và tập vật khác nhau.

Một sửa chữa được kiểm tra là thêm cạnh D→F. Khi đó có thể quay lại lấy hạt. Số trạng thái hợp lệ tăng vì có thêm các chuỗi lựa chọn, nhưng số trạng thái kẹt về 0. Sửa khác có thể là đặt hạt lại A hoặc định nghĩa reset công khai. Không thể chỉ thêm một bảng “hãy nhớ lấy hạt” rồi tuyên bố đồ thị đã hết kẹt.

### 7.5. Hai nhánh ngoại lệ khác

- **Vùng D bị chặn:** không có đường kết thúc, vì X chỉ nhận từ D. Bộ kiểm tra kết luận không có đường thắng, thay vì tự bỏ vật cản.
- **Vượt giới hạn tìm kiếm:** trả `INCOMPLETE`. Không đồng nhất “chưa kiểm tra xong” với “không có đường” hoặc “đã đạt”.

Trong công cụ biên tập, ba kết quả “đạt”, “không đạt” và “chưa đủ bằng chứng” phải phân biệt bằng nhãn, không chỉ bằng màu.

## 8. Ví dụ chạy được: kiểm tra đồ thị vị trí–pha–vật

### 8.1. Vì sao trạng thái không chỉ gồm vị trí?

Hai lượt cùng đứng ở D khác nhau nếu một lượt có hạt và lượt kia không. Hai lượt cùng ở F khác nhau nếu pha đến C khác nhau. Một thuật toán chỉ ghi “đã thăm D” sẽ xóa mất sự khác biệt cần kiểm tra.

Trạng thái ở đây là:

```text
(node, phase, mask)
node: vùng logic.
phase: pha đối thủ trong [0, period).
mask: những vật đã nhận, tối đa 8 vật trong ví dụ.
```

Bitmask chỉ là biểu diễn nội bộ của một lần biên dịch. `seed` có bit 1, `badge` có bit 2, `packet` có bit 4 theo thứ tự mảng bản mẫu. Không lưu mask này sang bản nội dung khác nếu thứ tự mảng đã đổi. Dữ liệu lưu lâu dài nên dùng ID ổn định và quy tắc phiên bản/migration được định nghĩa.

Tìm kiếm xuôi duyệt mọi trạng thái đạt được, ghi cạnh ngược. Sau đó tìm kiếm ngược từ các trạng thái kết thúc xác định trạng thái nào còn đường về đích. Hai lượt duyệt đều trên đồ thị hữu hạn đã xây, không cần ước lượng xác suất hành vi.

Tất cả hành động có giá một bước, nên tìm kiếm theo chiều rộng cho số bước ngắn nhất. Nếu cạnh có giá thời gian hoặc tài nguyên khác nhau, số bước này không còn là tối ưu của đại lượng ấy. Cần đổi mô hình/thuật toán, không chỉ đổi nhãn đầu ra.

### 8.2. Cách chạy và phạm vi bảo đảm

Dán toàn bộ khối sau vào một file JavaScript của bài thực hành, rồi chạy bằng Node.js có module `node:assert/strict`, chẳng hạn `node placement.js`. Không có thư viện ngoài, mạng hoặc tài nguyên hình ảnh. Chương trình tự kiểm tra các dữ kiện, chạy ba bản bố trí và in báo cáo.

Mã đọc một bản sao dữ liệu đầu vào. Nó không chỉnh sửa bản đồ gốc, không tự di chuyển vật để làm kết quả đẹp và không nhận diện “hay/dở” của hình ảnh. Lịch đối thủ được giả định đã biết chính xác, không phải ước lượng nhận thức của người chơi.

```javascript
'use strict';
const assert = require('node:assert/strict');
let checks = 0;
function ok(value, message) { checks++; assert.ok(value, message); }
function eq(actual, expected, message) { checks++; assert.deepEqual(actual, expected, message); }
function throws(fn, message) { checks++; assert.throws(fn, undefined, message); }
const copy = x => JSON.parse(JSON.stringify(x));
const pair = (a, b) => [[a,b],[b,a]];
const base = {
  id: 'greenhouse-placement-v1',
  period: 4,
  startPhase: 0,
  start: 'S',
  exit: 'X',
  nodes: [
    {id:'S', x:0, y:0}, {id:'A', x:2, y:0},
    {id:'F', x:4, y:0}, {id:'O', x:2, y:2},
    {id:'C', x:6, y:0}, {id:'D', x:6, y:2},
    {id:'X', x:8, y:2}
  ],
  arcs: [
    ...pair('S','A'), ...pair('A','F'),
    ...pair('A','O'), ...pair('O','F'),
    ['F','C'], ['F','D'], ...pair('C','D'), ['D','X']
  ],
  blocked: [],
  rival: [null, 'C', null, null],
  rewards: [
    {id:'seed', at:'A', points:1, required:true,
     label:'Hạt mở cổng', shape:'leaf'},
    {id:'badge', at:'O', points:3, required:false,
     label:'Huy hiệu nhánh phụ', shape:'star'},
    {id:'packet', at:'C', points:2, required:false,
     label:'Gói hạt tùy chọn', shape:'hexagon'}
  ]
};
function compile(input) {
  const m = copy(input);
  assert.ok(m && typeof m.id === 'string' && m.id.trim());
  assert.ok(Number.isInteger(m.period) && m.period >= 1 && m.period <= 16);
  assert.ok(Number.isInteger(m.startPhase) &&
    m.startPhase >= 0 && m.startPhase < m.period);
  assert.ok(Array.isArray(m.nodes) && m.nodes.length > 0 && m.nodes.length <= 64);
  const ids = new Set();
  for (const n of m.nodes) {
    assert.ok(n && typeof n.id === 'string' && /^[A-Z]+$/.test(n.id));
    assert.ok(!ids.has(n.id), 'duplicate node');
    assert.ok(Number.isInteger(n.x) && Number.isInteger(n.y));
    ids.add(n.id);
  }
  assert.ok(ids.has(m.start) && ids.has(m.exit) && m.start !== m.exit);
  assert.ok(Array.isArray(m.blocked));
  const blocked = new Set(m.blocked);
  assert.equal(blocked.size, m.blocked.length);
  for (const id of blocked) assert.ok(ids.has(id), 'unknown blocker');
  assert.ok(!blocked.has(m.start) && !blocked.has(m.exit));
  assert.ok(Array.isArray(m.arcs));
  const adjacency = new Map(m.nodes.map(n => [n.id, []]));
  const arcSet = new Set();
  for (const a of m.arcs) {
    assert.ok(Array.isArray(a) && a.length === 2 &&
      ids.has(a[0]) && ids.has(a[1]) && a[0] !== a[1], 'invalid arc');
    const k = a.join('>');
    assert.ok(!arcSet.has(k), 'duplicate arc'); arcSet.add(k);
    adjacency.get(a[0]).push(a[1]);
  }
  for (const list of adjacency.values()) list.sort();
  assert.ok(Array.isArray(m.rival) && m.rival.length === m.period);
  for (const id of m.rival)
    assert.ok(id === null || (ids.has(id) && !blocked.has(id) &&
      id !== m.start && id !== m.exit), 'invalid rival slot');
  assert.notEqual(m.rival[m.startPhase], m.start);
  assert.ok(Array.isArray(m.rewards) && m.rewards.length <= 8);
  const rewardIds = new Set(), rewardPlaces = new Set();
  let required = 0;
  const rewards = m.rewards.map((r,i) => {
    assert.ok(r && typeof r.id === 'string' && r.id.trim() && !rewardIds.has(r.id));
    assert.ok(ids.has(r.at) && !blocked.has(r.at) && !rewardPlaces.has(r.at));
    assert.ok(Number.isSafeInteger(r.points) && r.points >= 0 && r.points <= 1000);
    assert.ok(typeof r.required === 'boolean');
    assert.ok(typeof r.label === 'string' && r.label.trim());
    assert.ok(typeof r.shape === 'string' && r.shape.trim());
    rewardIds.add(r.id); rewardPlaces.add(r.at);
    const bit = 1 << i; if (r.required) required |= bit;
    return {...r,bit};
  });
  const at = new Map(rewards.map(r => [r.at,r.bit]));
  const all = (1 << rewards.length) - 1;
  const collect = (mask,node) => mask | (at.get(node) || 0);
  const score = mask => rewards.reduce((s,r) => s + ((mask & r.bit) ? r.points : 0),0);
  return {m, adjacency, blocked, rewards, required, all, collect, score};
}
const stateKey = s => [s.node,s.phase,s.mask].join('|');
function nextStates(c,s) {
  if (s.node === c.m.exit) return [];
  const phase = (s.phase + 1) % c.m.period;
  // Waiting is an explicit one-tick action. Only one rival exists in this model.
  const options = [s.node, ...c.adjacency.get(s.node)];
  const out = [];
  for (const node of options) {
    if (c.blocked.has(node) || c.m.rival[phase] === node) continue;
    const currentRival = c.m.rival[s.phase], nextRival = c.m.rival[phase];
    // Reject direct swaps when both rival endpoints are represented.
    if (node === currentRival && s.node === nextRival) continue;
    const mask = c.collect(s.mask,node);
    if (node === c.m.exit && (mask & c.required) !== c.required) continue;
    out.push({node,phase,mask});
  }
  return out;
}
function analyze(input, maxStates=20000) {
  const c = compile(input);
  assert.ok(Number.isInteger(maxStates) && maxStates >= 1 && maxStates <= 100000);
  const start = {node:c.m.start, phase:c.m.startPhase,
    mask:c.collect(0,c.m.start)};
  const root = stateKey(start);
  const states = new Map([[root,start]]), distance = new Map([[root,0]]);
  const parent = new Map(), reverse = new Map([[root,[]]]), queue = [root];
  let firstGoal = null, firstFull = null, edges = 0;
  for (let head=0; head<queue.length; head++) {
    const key = queue[head], s = states.get(key);
    if (s.node === c.m.exit) {
      if (firstGoal === null) firstGoal = key;
      if (s.mask === c.all && firstFull === null) firstFull = key;
    }
    for (const n of nextStates(c,s)) {
      const nk = stateKey(n);
      if (!states.has(nk)) {
        if (states.size >= maxStates)
          return {status:'INCOMPLETE', examined:head+1, discovered:states.size};
        states.set(nk,n); distance.set(nk,distance.get(key)+1);
        parent.set(nk,key); reverse.set(nk,[]); queue.push(nk);
      }
      reverse.get(nk).push(key); edges++;
    }
  }
  const winning = queue.filter(k => states.get(k).node === c.m.exit);
  const canFinish = new Set(winning), back = [...winning];
  for (let head=0; head<back.length; head++) {
    for (const previous of reverse.get(back[head])) {
      if (!canFinish.has(previous)) { canFinish.add(previous); back.push(previous); }
    }
  }
  function witness(goal) {
    if (goal === null) return null;
    const keys = [];
    for (let k=goal; k!==undefined; k=parent.get(k)) keys.push(k);
    keys.reverse();
    return {steps:distance.get(goal), score:c.score(states.get(goal).mask),
      route:keys.map(k => ({...states.get(k)}))};
  }
  const stranded = queue.filter(k => !canFinish.has(k)).sort();
  return {status:'COMPLETE', id:c.m.id, states:states.size, edges,
    startCanFinish:canFinish.has(root), stranded,
    shortest:witness(firstGoal), full:witness(firstFull)};
}
function summary(r) {
  assert.equal(r.status,'COMPLETE');
  return {states:r.states, stranded:r.stranded.length,
    mainSteps:r.shortest?.steps ?? null, allSteps:r.full?.steps ?? null,
    allScore:r.full?.score ?? null};
}
function safeWidth(width, radius, margin) {
  for (const n of [width,radius,margin]) assert.ok(Number.isFinite(n) && n>=0);
  return width >= 2 * radius + 2 * margin;
}
function previewLead(distance, speed) {
  assert.ok(Number.isFinite(distance) && distance>=0);
  assert.ok(Number.isFinite(speed) && speed>0);
  return distance / speed;
}
const original = JSON.stringify(base);
const good = analyze(base);
eq(good.status,'COMPLETE');
eq(good.startCanFinish,true);
eq(good.stranded.length,0);
eq(good.shortest.steps,4);
eq(good.full.steps,6);
eq(good.full.score,6);
eq(good.shortest.route.map(s=>s.node),['S','A','F','D','X']);
eq(good.full.route.map(s=>s.node),['S','A','O','F','C','D','X']);
eq(JSON.stringify(base),original,'input is immutable');
const missing = copy(base);
missing.rewards[0].at = 'O'; missing.rewards[1].at = 'A';
const bad = analyze(missing);
ok(bad.startCanFinish);
ok(bad.stranded.length > 0);
const repaired = copy(missing); repaired.arcs.push(['D','F']);
const fixed = analyze(repaired);
ok(fixed.startCanFinish); eq(fixed.stranded.length,0);
const closed = copy(base); closed.blocked = ['D'];
eq(analyze(closed).startCanFinish,false);
eq(analyze(base,2).status,'INCOMPLETE');
eq(safeWidth(1.2,0.35,0.2),true);
eq(safeWidth(1.05,0.35,0.2),false);
eq(previewLead(6,3),2);
throws(()=>previewLead(6,0));
throws(()=>safeWidth(-1,0.3,0.1));
const dup = copy(base); dup.rewards[1].id = dup.rewards[0].id;
throws(()=>compile(dup));
const over = copy(base); over.rewards[0].at='D'; over.blocked=['D'];
throws(()=>compile(over));
const malformed = copy(base); malformed.arcs.push(['A','UNKNOWN']);
throws(()=>compile(malformed));
const duplicateArc = copy(base); duplicateArc.arcs.push(['S','A']);
throws(()=>compile(duplicateArc));
const wrongPhase = copy(base); wrongPhase.startPhase=4;
throws(()=>compile(wrongPhase));
for (let phase=0; phase<4; phase++) {
  const variant=copy(base); variant.startPhase=phase;
  const r=analyze(variant);
  ok(r.startCanFinish); eq(r.stranded.length,0);
  ok(r.full !== null); ok(r.full.steps >= r.shortest.steps);
  const compiled=compile(variant);
  for (const route of [r.shortest.route,r.full.route]) {
    for (let i=1;i<route.length;i++) {
      ok(nextStates(compiled,route[i-1]).some(n=>stateKey(n)===stateKey(route[i])));
      ok((route[i].mask | route[i-1].mask) === route[i].mask);
    }
  }
}
const c=compile(base);
eq(nextStates(c,{node:'F',phase:0,mask:1}).some(s=>s.node==='C'),false);
eq(nextStates(c,{node:'F',phase:2,mask:1}).some(s=>s.node==='C'),true);
eq(c.collect(c.collect(0,'A'),'A'),1);
eq(c.score(c.collect(c.collect(0,'A'),'A')),1);
console.log(JSON.stringify({good:summary(good), misplaced:summary(bad),
  repaired:summary(fixed), checks},null,2));
```

### 8.3. Đầu ra dự kiến

```json
{
  "good": {
    "states": 70,
    "stranded": 0,
    "mainSteps": 4,
    "allSteps": 6,
    "allScore": 6
  },
  "misplaced": {
    "states": 62,
    "stranded": 11,
    "mainSteps": 5,
    "allSteps": 6,
    "allScore": 6
  },
  "repaired": {
    "states": 90,
    "stranded": 0,
    "mainSteps": 5,
    "allSteps": 6,
    "allScore": 6
  },
  "checks": 127
}
```

`states` là số bộ ba trạng thái đã khám phá trong miền của mô hình. `stranded` đếm trạng thái không thể đi tới một trạng thái kết thúc, không đếm số người chơi hoặc số lần thử thực tế.

Việc bản sửa có 90 trạng thái thay vì 62 không làm nó kém hơn. Cạnh quay lại mở thêm hành vi hợp lệ. Cần so kết quả với mục tiêu thiết kế, không tối thiểu hóa mọi con số của báo cáo.

`checks` đếm các kiểm tra qua ba hàm `ok/eq/throws` ở cuối chương trình; các ràng buộc `assert` bên trong hàm biên dịch còn kiểm tra schema đầu vào nhưng không cộng vào bộ đếm ấy. Nó không phải số phiên chơi, số bản đồ ngẫu nhiên hoặc số cấu hình phần cứng đã thử.

### 8.4. Đọc mã theo ranh giới trách nhiệm

**Biên dịch dữ liệu.** `compile` kiểm ID, vùng, cạnh, lịch và phần thưởng trước khi tạo cấu trúc tra cứu. Một phần thưởng đặt lên vùng bị chặn bị từ chối vì nó mâu thuẫn với hợp đồng tự động nhận của mô hình. Không im lặng bỏ phần thưởng rồi kiểm một màn khác.

**Quy tắc chuyển trạng thái.** `nextStates` là nơi duy nhất quyết định đi, đợi, nhận vật và qua cổng. Thuật toán phân tích không được có một bộ luật khác với mô phỏng. Khi thêm cửa, công tắc hoặc vật tiêu hao, phải thêm cả trạng thái và quy tắc ở đây.

**Tìm kiếm và bằng chứng.** `analyze` lưu cha để đưa một đường đi cụ thể; đồng thời giữ cạnh ngược để phân tích trạng thái kẹt. Một đường đi có thể chứng minh tồn tại một cách hoàn thành trong mô hình, nhưng không chứng minh mọi người sẽ tìm thấy cách ấy.

**Dừng có giới hạn.** `maxStates` bảo vệ công cụ biên tập trước mô hình lớn hoặc sai. Kết quả `INCOMPLETE` chỉ chứa số đã xem/đã phát hiện, không đưa `stranded=0` giả. Nếu công cụ chưa duyệt xong, không có căn cứ kết luận toàn cục.

### 8.5. Những điều mô hình chưa biết

Bài kiểm tra không biết:

- Collider có chạm mép ở góc cua hay không.
- Robot có thể thực hiện đúng chuyển vùng trong tốc độ/camera hiện tại không.
- Hạt có thực sự được nhận khi đi ngang, hay chỉ khi bấm nút.
- Hình dạng và chữ có đọc được trong bản dựng không.
- Chuyển động xe đẩy giữa hai vùng có cắt đường người chơi không.
- Lịch đối thủ có thay đổi khi frame chậm, pause hoặc chạy nền không.
- Có mạng, mất gói, checkpoint, thiết bị hỗ trợ hoặc save cũ tham gia không.
- Người chơi có hiểu vì sao cổng chưa mở không.

Đừng “giải quyết” các giới hạn đó bằng cách tăng số test của cùng một mô hình. Phải kiểm đúng hệ tương ứng hoặc mở rộng mô hình một cách có kiểm soát.

## 9. Từ bản bố trí kiểm được đến scene trong engine

### 9.1. Một nguồn dữ liệu, nhiều cách nhìn

Trong dự án, có thể dùng dữ liệu biên tập để tạo:

- Lớp bản đồ nhìn thấy.
- Va chạm tĩnh hoặc vùng cảm biến.
- Đồ thị kiểm tra tiến trình.
- Nhãn debug của vật bắt buộc và tùy chọn.
- Lịch pha để tái hiện.
- Bộ test hồi quy cho những bố trí từng gây lỗi.

Không nhất thiết tất cả sinh từ một file duy nhất, nhưng cần biết quan hệ và quy tắc cập nhật giữa chúng. Nếu designer dời hạt trong scene nhưng đồ thị kiểm vẫn dùng tọa độ cũ, báo cáo đạt có thể là bằng chứng cho một bản khác.

Gắn báo cáo với `layoutId`, phiên bản luật và hash dữ liệu chuẩn hóa nếu công cụ có khả năng đó. Mã mẫu chỉ in `id`, không triển khai hash hoặc hệ quản lý phiên bản. Trong quy trình thật, đừng chỉ tin rằng “cùng tên màn” nghĩa là cùng dữ kiện.

### 9.2. Lưới đi được không tự bao gồm mọi luật

Nếu dùng Godot `AStarGrid2D` để kiểm đường tĩnh, cần cấu hình miền lưới, chế độ đi chéo và vùng solid phù hợp. API tìm đường không tự hiểu vật bắt buộc hoặc pha đối thủ; các điều kiện đó thuộc lớp trạng thái của bài toán. [Godot: AStarGrid2D](https://docs.godotengine.org/en/4.5/classes/class_astargrid2d.html)

Một đường tâm ô đi qua được chưa chứng minh nhân vật có kích thước thật đi qua được. Có thể phải mở rộng vùng chặn theo bán kính hoặc dùng dữ liệu điều hướng đã tính clearance. Hãy chọn giải pháp phù hợp controller, không chồng hai phép “bù bán kính” mà không kiểm để rồi vô tình thu hẹp lối gấp đôi.

Cũng không dùng việc tìm được đường khi đi chéo để chấp nhận một màn mà điều khiển chỉ cho đi bốn hướng. Hợp đồng hành động trong kiểm tra phải khớp phương án điều khiển đang hỗ trợ.

### 9.3. Cảm biến nhận vật là yêu cầu, không phải phần thưởng đã cấp

`Area2D` có thể phát hiện vật thể vào/ra vùng; đây là cơ sở cho một trigger nhận vật, không phải tự động hoàn tất giao dịch sở hữu. Cần cấu hình shapes/layers/masks và thời điểm quan sát đúng trong engine. [Godot: Area2D](https://docs.godotengine.org/en/4.5/classes/class_area2d.html)

Một quy trình nhận vật thường cần:

1. Xác nhận người chơi và vật còn thuộc scene hiện tại.
2. Kiểm ID vật chưa được nhận.
3. Kiểm điều kiện hoặc sức chứa nếu có.
4. Cập nhật trạng thái sở hữu.
5. Ghi sự kiện đã nhận với ID ổn định.
6. Trình bày xác nhận dựa trên kết quả đó.
7. Ẩn hoặc thay đổi vật trong scene theo trạng thái mới.

Đừng cộng điểm lần thứ hai chỉ vì hai collider con cùng phát tín hiệu. Đừng để animation biến mất chạy trước rồi giao dịch thất bại mà không có phản hồi. Nếu túi đầy, người chơi cần hiểu rằng vật vẫn ở đó hoặc nhận được kết quả được định nghĩa.

### 9.4. Lịch pha phải thuộc đúng đồng hồ

Nếu luật dùng bước mô phỏng, đừng lấy số frame render làm pha. Một thiết bị vẽ nhiều frame không được làm xe đẩy đổi lịch nhanh hơn. Nếu pause dừng mô phỏng, phải xác định rõ lịch đối thủ dừng hay tiếp tục trong từng chế độ.

Trong mô hình, đổi pha khởi đầu từ 0 sang 1 không đổi địa hình nhưng có thể đổi đường tối ưu. Trong scene thật, sự khác biệt còn có thể đến từ thời điểm người chơi mở cửa, tải checkpoint hoặc đi vào vùng kích hoạt. Tái hiện lỗi phải lưu đủ dữ liệu khởi đầu, không chỉ ảnh chụp bố trí.

### 9.5. Ngẫu nhiên hóa không nên phá hợp đồng bắt buộc

Nếu muốn thêm biến thể, bắt đầu từ thứ không đổi tiến trình: vài chậu trang trí không có va chạm, kiểu cây không mang thông tin hoặc âm sắc tùy chọn. Khi ngẫu nhiên hóa vị trí vật phẩm/đối thủ có ảnh hưởng luật, mỗi cấu hình phải vượt những ràng buộc đã xác định hoặc dùng fallback được kiểm tra.

Godot cung cấp seed và state để tái tạo chuỗi trong bối cảnh RNG của nó; tài liệu cũng cảnh báo thuật toán bên dưới là chi tiết triển khai. Để tái hiện lâu dài, lưu phiên bản bộ sinh/luật và bố trí đã chuẩn hóa khi có thể, không chỉ một seed. [Godot: RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html)

Ví dụ này không ngẫu nhiên hóa bố trí. Các con số 70/62/90 là kết quả của ba đồ thị cố định, không phải thống kê về các màn sinh ngẫu nhiên.

## 10. Thử bố trí bằng một câu hỏi có thể trả lời

### 10.1. Tách bốn lớp bằng chứng

| Lớp | Câu hỏi ví dụ | Phương tiện phù hợp | Không được suy ra |
|---|---|---|---|
| Luật/dữ liệu | Hạt bắt buộc có thể bị bỏ lỡ trước lối một chiều không? | Tìm kiếm trạng thái và test hồi quy | Người chơi hiểu bảng chỉ dẫn |
| Tích hợp | Nhận vật thật có cập nhật trạng thái/cổng đúng một lần không? | Test scene, log đã xác nhận | Cấu hình khác đều đúng |
| Trình bày | Tín hiệu có hiện đúng trước cam kết, không bị HUD che không? | Kiểm bản dựng, camera và cấu hình chữ | Mọi nhóm đều nhận biết được |
| Trải nghiệm | Người chơi có phân biệt được nhánh chính và nhánh thưởng không? | Quan sát nhiệm vụ với sự đồng ý | Một tỷ lệ nhỏ chứng minh phù hợp với mọi người |

Unity mô tả playtesting là quá trình có cấu trúc để thu thông tin về các phần cụ thể của thiết kế, thay vì chỉ hỏi trò chơi có vui không. [Unity Learn: Playtesting](https://learn.unity.com/course/design-and-publish-your-original-game-unity-usc-games-unlocked/unit/playtesting)

### 10.2. Một vòng sửa bố trí nhỏ

Ví dụ giả thuyết: “Người mới bỏ hạt vì hình huy hiệu ở O sáng hơn, nên họ nghĩ A là trang trí.”

Một lần sửa có thể giữ luật và hình học, thay riêng dấu hiệu của hạt:

- Giữ hình lá nhất quán với biểu tượng trên cổng.
- Thêm nhãn ngắn tại vùng nhận biết.
- Giảm hiệu ứng hút chú ý của huy hiệu trong lần giới thiệu.
- Xác nhận nhãn không bị mất ở cỡ chữ lớn.
- Giữ đường dự phòng để không biến một lần bỏ lỡ thành kẹt tiến trình.

Thu dữ liệu về việc hạt có được nhận và lời giải thích của người chơi. Không vội kết luận từ tốc độ kết thúc trung bình: thời gian có thể giảm vì người chơi bỏ qua khám phá, không phải vì họ hiểu tốt hơn.

### 10.3. Dữ liệu nào nên ghi?

Trong một bản dựng thử, có thể ghi sự kiện tối thiểu phục vụ câu hỏi:

- ID màn, phiên bản luật, phương án điều khiển và cấu hình hỗ trợ đang xét.
- Vào vùng nhận biết, vào vùng cam kết và nhận vật đã xác nhận.
- Lựa chọn nhánh, số lần thử cổng khi thiếu vật, số lần quay lại.
- Mở trợ giúp, dùng reset, đổi tùy chọn và tự nguyện dừng bài thử.
- Lỗi tích hợp khiến một lần chơi không đủ điều kiện so sánh.

Ghi “tín hiệu đã được dựng” cũng chưa phải bằng chứng người đã hiểu tín hiệu. Quan sát, câu hỏi sau nhiệm vụ và phản hồi tự nguyện bổ sung các phần đó. Không thu chẩn đoán hoặc dữ liệu cá nhân nhạy cảm nếu không cần cho câu hỏi; không gán một lần dừng thành thất bại kỹ năng.

Bài này không thu dữ liệu người thật. Các thời gian và số bước là dữ kiện thiết kế, không phải một nghiên cứu đã thực hiện.

### 10.4. Đừng dùng thưởng để che một lỗi đọc màn

Tăng điểm ở một nhánh có thể khiến nhiều người cố đi nhánh đó, nhưng không chứng minh nhánh đã rõ hơn hoặc thú vị hơn. Nếu người chơi liên tục vào nhầm lối một chiều, hãy xem thông tin và khả năng khôi phục trước khi tăng giá trị thưởng.

Tương tự, giảm đối thủ có thể làm số lần vướng giảm nhưng không sửa được trường hợp sprite đối thủ bị cây tiền cảnh che. Một thay đổi tốt cần giải thích nó tác động đúng nguyên nhân nào.


## 11. Lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể kiểm tra | Cách sửa và kiểm lại |
|---|---|---|
| Có đường thắng nhưng nhiều lượt kẹt trước cổng | Vật bắt buộc nằm trước nhánh một chiều có thể bỏ qua | Tìm kiếm ngược trên trạng thái; dời vật, thêm đường về hoặc reset được định nghĩa |
| Nhánh “tùy chọn” hóa ra cần để hoàn thành | Định nghĩa vật phẩm và phần thưởng bị trộn | Ghi điều kiện cổng theo ID/vai trò; thử hoàn thành khi bỏ mọi vật tùy chọn |
| Nhân vật bị vướng dù graph báo đi được | Graph dùng điểm, scene dùng collider có kích thước | Kiểm clearance, góc cua và controller thật; cập nhật dữ liệu logic nếu luật đổi |
| Chỉ một pha khởi đầu đi qua được | Lịch đối thủ và vị trí chờ không được kiểm cùng nhau | Thử từng pha/lịch được hỗ trợ; thêm chỗ chờ hoặc nhánh hợp lệ |
| Vật phẩm hấp dẫn dẫn thẳng vào thông tin chưa được dạy | Vùng hút chú ý nằm sau mốc quyết định an toàn | Dời vật/tín hiệu, tách lần dạy hoặc thêm khoảng quan sát |
| Người chơi không biết vật nào bắt buộc | Cùng hình thức trình bày nhưng vai trò khác | Dùng ngôn ngữ hình ảnh và nhãn nhất quán; kiểm không chỉ dựa màu |
| Gói thưởng đã biến mất nhưng điểm không tăng | Trình bày chạy trước giao dịch, hoặc nhận bị từ chối | Chiếu hình ảnh từ trạng thái xác nhận; giữ phản hồi thất bại cụ thể |
| Điểm tăng hai lần khi qua một vật | Nhiều callback collider cộng trực tiếp | Chốt nhận theo ID một lần; test hai tín hiệu cùng vật và tái vào vùng |
| Người chơi luôn chọn cùng một đường | Một phương án bị trội ở mọi mục tiêu quan tâm, hoặc nhánh kia không đọc được | So phần thưởng/công sức và quan sát lý do chọn; không mặc định chỉ cần tăng điểm |
| Nơi hồi phục tồn tại nhưng không cứu được tiến trình | Nguồn cung nằm sau nơi cần chi hoặc đã hết trước checkpoint | Theo dấu tài nguyên theo thứ tự; thử mức đầu vào tối thiểu và trạng thái đã nhận |
| Bản kiểm đạt nhưng bản dựng không đạt | Dữ liệu scene, va chạm và báo cáo không cùng phiên bản | Gắn báo cáo với snapshot/phiên bản; tái kiểm dữ liệu xuất thật |
| Đổi seed không tái hiện được lỗi cũ | Thứ tự gọi RNG, thuật toán hoặc nội dung đã đổi | Lưu bố trí chuẩn hóa và phiên bản bên cạnh seed; giữ fixture hồi quy |
| Công cụ treo rồi được hiểu là “không có đường” | Trộn giới hạn tính toán với kết luận thiết kế | Trả trạng thái chưa hoàn tất riêng; kiểm lại với miền nhỏ hoặc ngân sách thích hợp |
| Sửa hình ảnh làm màn khó đọc hơn | Trang trí che cửa, vật bắt buộc hoặc đường đối thủ | Kiểm cùng camera/HUD/cỡ chữ trên bản dựng; tách lớp thông tin thiết yếu |
| Tăng phần thưởng nhưng độ hiểu luật không cải thiện | Thay động lực chứ không thay tín hiệu | Đặt câu hỏi thử cụ thể về nhận biết/hiểu; sửa nguyên nhân thay vì chỉ giá trị |
| Nhiều test đều qua nhưng người chơi vẫn không hiểu | Test chỉ mô hình quy tắc, không đo trải nghiệm | Kiểm tích hợp/trình bày và quan sát nhiệm vụ có đồng ý; không diễn giải quá bằng chứng |

Bảng là danh sách giả thuyết, không phải chẩn đoán tự động. Ví dụ “chỉ một pha vượt được” có thể đúng chủ đích của một câu đố; lỗi nằm ở chỗ thiết kế tuyên bố mọi pha đều có cách đi nhưng dữ liệu không đáp ứng, hoặc không báo rõ luật cần đợi.

## 12. Bài thực hành

Mỗi bài dưới đây có dữ kiện riêng. Khi dùng `base`, luôn tạo bản sao mới từ đúng bản gốc ở mục 8; không cộng dồn thay đổi của bài trước. Đọc yêu cầu trước khi mở phần tự đối chiếu.

### Bài 1 — Từ kích thước đến mốc quan sát

Một đoạn blockout dùng nhân vật đĩa bán kính `0,35` đơn vị thế giới, biên trống mong muốn `0,20` ở mỗi phía. Hai lối rộng lần lượt `1,20` và `1,05` đơn vị. Tín hiệu xuất hiện cách mốc cam kết `6` đơn vị.

1. Tính bề rộng tối thiểu và phân loại hai lối theo mô hình đơn giản.
2. Tính thời gian dẫn hình học ở tốc độ `3` và `6` đơn vị/giây.
3. Designer chọn mục tiêu thử ban đầu là `2,5` giây ở tốc độ cao nhất `6`. Tín hiệu phải cách mốc ít nhất bao xa nếu vẫn dùng mô hình tiếp cận thẳng?
4. Nêu hai điều phải kiểm trong engine trước khi chấp nhận bố trí.

**Sản phẩm cần nộp:** một bảng số có đơn vị, cùng hai giới hạn của phép tính. Không gọi mục tiêu 2,5 giây là ngưỡng phù hợp với mọi người.

### Bài 2 — Đọc pha đến, không đọc pha hiện tại

Dùng đúng lịch `[null, C, null, null]`, chu kỳ 4 và các cạnh của bản gốc. Người chơi đã có hạt, tức `mask=1`.

1. Ở `F, phase=0`, chỉ xét ba yêu cầu `đợi`, `đi C`, `đi D`. Yêu cầu nào hợp lệ, đến pha nào?
2. Ở `C, phase=0`, yêu cầu đợi tại C có hợp lệ không? Còn đi D?
3. Vì sao hai kết quả này chưa chứng minh đường đi liên tục trong engine không giao nhau?

**Sản phẩm cần nộp:** bảng yêu cầu–pha đến–chấp nhận/từ chối và một giải thích về miền mô hình.

### Bài 3 — Tìm một bố trí có đường thắng nhưng có trạng thái kẹt

Tạo bản sao mới của `base`. Đổi `rewards[0].at` từ A sang O và `rewards[1].at` từ O sang A; không đổi các trường còn lại.

1. Chạy phân tích; báo số trạng thái, số trạng thái kẹt và số bước kết thúc ngắn nhất.
2. Viết một đường lựa chọn dẫn tới kẹt và một đường kết thúc được.
3. Trên một bản sao của biến thể sai này, thêm cạnh `D→F`. Báo lại số trạng thái và số trạng thái kẹt.
4. Giải thích vì sao chỉ có đường S→X hoặc chỉ đổi nhãn cảnh báo chưa đủ xác nhận “không kẹt tiến trình”.

**Sản phẩm cần nộp:** hai báo cáo, hai chuỗi vùng và lập luận gắn với quy tắc cổng.

### Bài 4 — Nhận vật đúng một lần

Dùng biên dịch của `base`. Bắt đầu `mask=1`, tương ứng chỉ đã nhận hạt A. Áp dụng `collect` lần lượt tại A, O, O, C.

1. Ghi mask và tổng điểm sau mỗi lần.
2. Nếu callback O lặp lại, điểm có được cộng lần nữa không?
3. Vì sao cách đánh bit theo thứ tự mảng chưa đủ làm định dạng save bền vững qua các lần chỉnh bố trí?
4. Nêu dữ liệu cần có trong yêu cầu nhận vật của engine để không cấp trùng hoặc cấp cho một scene cũ.

**Sản phẩm cần nộp:** bảng bốn hàng và một hợp đồng ngắn cho giao dịch nhận vật.

### Bài 5 — Phân biệt không đạt, không có phần thưởng đủ bộ và chưa kiểm xong

Ba ca hoàn toàn độc lập, mỗi ca dùng một bản sao mới của `base`:

- **Ca A:** đổi `rival` thành `['C','C','C','C']`.
- **Ca B:** đổi `blocked` thành `['D']`.
- **Ca C:** giữ dữ liệu gốc, gọi `analyze(base,2)`.

Với từng ca, trả lời:

1. Có đủ bằng chứng kết luận người chơi kết thúc được không?
2. Có đường lấy đủ mọi vật không?
3. Đầu ra nào thuộc “chưa đủ bằng chứng”, không phải kết luận không có đường?
4. Nếu Ca A vẫn kết thúc được, vì sao bố trí vẫn không đạt mục tiêu “có thể thu đủ bộ”?

**Sản phẩm cần nộp:** bảng ba ca; dùng `null` hoặc “không có trường kết luận” đúng ý nghĩa của chương trình, không thay bằng số 0 tùy tiện.

### Bài 6 — Thiết kế kiểm thử, không suy rộng từ log

Nhóm đang thử giả thuyết: “Nhãn và hình lá giúp người mới nhận ra hạt mở cổng trước điểm một chiều.” Bốn dòng sau là dữ liệu giả để luyện phân loại; không phải kết quả người thật:

| Lượt | Tín hiệu được vẽ | Qua mốc một chiều | Ghi chú |
|---|---:|---:|---|
| a | 1,0 s | 2,2 s | Nhận hạt 1,5 s, kết thúc được |
| b | 2,1 s | 2,0 s | Hai mốc được cho là dùng cùng đồng hồ; cần điều tra |
| c | 1,0 s | Không có | Người tham gia tự nguyện dừng trước mốc |
| d | 1,0 s | 3,0 s | Nút nhận vật không hoạt động do lỗi tích hợp |

1. Phân loại bốn lượt trước khi tính thời gian dẫn.
2. Lượt nào có khoảng dẫn hợp lệ phục vụ mô tả tình huống chơi hoàn tất không gặp lỗi đã biết? Tính khoảng ấy.
3. Vì sao không được ghi lượt c thành “không hiểu luật”, hoặc dùng lượt a để kết luận người chơi đã đọc nhãn?
4. Viết ba kiểm tra tích hợp/trình bày trước buổi thử lại và hai câu hỏi trung tính sau nhiệm vụ.

**Sản phẩm cần nộp:** phân loại có lý do, một phép tính và kế hoạch thử lại ngắn. Giữ quyền dừng và không đòi người tham gia giải thích thông tin cá nhân.

<details>
<summary>Gợi ý và lời giải tự đối chiếu cho sáu bài tập</summary>

### Đối chiếu Bài 1

Bề rộng yêu cầu là `2×0,35 + 2×0,20 = 1,10` đơn vị. Lối `1,20` đạt, lối `1,05` không đạt theo giả định đĩa/lối thẳng.

Khoảng dẫn hình học là `6/3 = 2` giây và `6/6 = 1` giây. Với mục tiêu thử `2,5` giây và tốc độ `6`, khoảng cách phải ít nhất `2,5×6 = 15` đơn vị.

Cần kiểm collider/controller thật qua góc và mép, đồng thời kiểm tín hiệu có thực sự thấy/đọc được với camera, HUD và cỡ chữ đang xét. Kết quả số học không đo thời gian hiểu, thao tác hoặc độ thoải mái của người chơi.

### Đối chiếu Bài 2

| Trạng thái đầu | Yêu cầu | Pha đến | Kết quả |
|---|---|---:|---|
| F0 | Đợi tại F | 1 | Hợp lệ, đối thủ chỉ chiếm C |
| F0 | Đi C | 1 | Từ chối vì C1 được đặt chỗ |
| F0 | Đi D | 1 | Hợp lệ |
| C0 | Đợi tại C | 1 | Từ chối |
| C0 | Đi D | 1 | Hợp lệ |

Bản mẫu không mô tả đoạn chuyển động hay chiều rộng thực. Việc hai tâm vùng cuối bước không trùng nhau chưa loại trừ đường di chuyển giao nhau giữa bước; cần luật va chạm/quyền đi qua trong scene.

### Đối chiếu Bài 3

Biến thể sai có `62` trạng thái, `11` trạng thái kẹt, đường kết thúc ngắn nhất `5` bước. Một đường thắng là S→A→O→F→D→X. Một chuỗi dẫn đến kẹt là S→A→F→D: có huy hiệu nhưng thiếu hạt; không thể quay về O và không thể vào X.

Thêm D→F cho `90` trạng thái và `0` trạng thái kẹt. Đường kết thúc ngắn nhất vẫn 5 bước trong ca cố định này. Số trạng thái tăng vì người chơi được quay lại với các tập vật/pha khác nhau.

Một witness thắng chỉ chứng minh tồn tại một đường. Một nhãn nhắc nhớ có thể giảm số lượt bỏ hạt nhưng không tạo cạnh quay lại hoặc vật thay thế. Nếu tuyên bố bố trí không kẹt, phải sửa luật hoặc thay đổi chính tuyên bố và định nghĩa reset minh bạch.

### Đối chiếu Bài 4

| Đến vùng | Mask sau nhận | Điểm từ trạng thái |
|---|---:|---:|
| A | 1 | 1 |
| O | 3 | 4 |
| O lần nữa | 3 | 4 |
| C | 7 | 6 |

Phép OR không nhân đôi bit. Đây là hành vi của mô hình một lượt; engine vẫn cần quản lý ID vật, lượt/scene hoặc generation và trạng thái đã nhận trước khi xác nhận giao dịch.

Mask phụ thuộc thứ tự mảng, nên đổi thứ tự mà nạp mask cũ có thể biến “đã nhận hạt” thành “đã nhận huy hiệu”. Save nên có ID ổn định, phiên bản bố trí/luật và quy tắc chuyển đổi được kiểm tra. Một yêu cầu nhận vật có thể cần ID người chơi, ID/generation vật, scene/lượt và phiên bản trạng thái; dữ liệu chính xác tùy mô hình authority của dự án.

### Đối chiếu Bài 5

| Ca | Phân tích hoàn tất? | Có thể kết thúc? | Lấy đủ bộ? | Ghi chú |
|---|---|---|---|---|
| A: C luôn bị chiếm | Có | Có, 4 bước | Không, `full=null` | 48 trạng thái, 0 kẹt; gói C không thể nhận |
| B: D bị chặn | Có | Không | Không | Không có đường đến X theo luật hiện tại |
| C: ngân sách 2 | Không | Chưa kết luận toàn cục | Chưa kết luận | `INCOMPLETE`, examined=1, discovered=2 |

Ca A đạt mục tiêu tiến trình cơ bản nhưng không đạt mục tiêu sưu tầm đầy đủ. Không thể dùng “cổng vẫn đến được” để bỏ qua một vật đã được hứa là có thể nhận. Có thể sửa lịch, dời vật, hoặc chủ đích đổi mục tiêu/nội dung; không nên hiển thị vật vĩnh viễn không đạt tới mà không có lý do rõ ràng.

Ca C không có trường `startCanFinish`, `shortest` hay `stranded` để khẳng định kết quả. Không gọi `summary` cho kết quả này vì hàm yêu cầu phân tích hoàn tất.

### Đối chiếu Bài 6

- **a:** dữ kiện thời gian đúng thứ tự; không có lỗi tích hợp đã biết và hoàn tất. Khoảng dẫn mô tả là `2,2−1,0 = 1,2` giây.
- **b:** tín hiệu xuất hiện sau cam kết theo log. Không tự sửa hoặc lấy trị tuyệt đối; điều tra thứ tự phát tín hiệu/đồng hồ. Nếu log đúng, đây là bằng chứng bố trí trình bày trễ trong lượt ấy.
- **c:** dừng tự nguyện trước mốc, không có khoảng dẫn đến cam kết. Giữ riêng, không gán thành không hiểu hoặc thất bại kỹ năng.
- **d:** có lỗi tích hợp ảnh hưởng nhiệm vụ. Khoảng hình học/log là 2 giây nhưng không dùng lượt này như một thử trải nghiệm sạch để đánh giá giả thuyết nhận biết.

Chỉ a đáp ứng đầy đủ điều kiện mô tả “qua mốc và hoàn tất không gặp lỗi đã biết” trong bốn dòng. Một dòng vẫn không đủ kết luận hiệu quả của nhãn, và log “đã vẽ” không chứng minh người chơi đã đọc/hiểu.

Ba kiểm tra trước thử lại có thể là: nhận vật cập nhật cổng đúng một lần; thời điểm tín hiệu/cam kết dùng cùng miền đồng hồ; nhãn/hình lá không bị che ở camera/cỡ chữ đang xét. Hai câu hỏi trung tính: “Bạn dựa vào thông tin nào khi chọn đi tiếp?” và “Theo bạn, cổng này cần điều kiện gì?”. Không hỏi dẫn dắt “Bạn có thấy nhãn rõ hơn không?” khi muốn biết người chơi tự dùng tín hiệu nào.

</details>

## 13. Câu hỏi tự kiểm tra

1. Một prefab thùng gỗ có đủ để suy ra nó là vật cản không? Cần thêm dữ liệu gì?
2. Vì sao “vật xuất hiện trên màn hình trước 2 giây” chưa chứng minh có 2 giây phản ứng hữu ích?
3. Vật bắt buộc và huy hiệu tùy chọn có thể dùng cùng điều kiện cổng theo tổng điểm không? Khi nào điều đó đổi hợp đồng thiết kế?
4. Vì sao tìm kiếm chỉ theo vị trí có thể bỏ sót lỗi ở D?
5. Bản gốc có 70 trạng thái và bản sửa có 90. Có thể từ đó kết luận bản gốc tốt hơn không?
6. Khi kết quả là `INCOMPLETE`, công cụ nên trình bày gì cho người làm màn?
7. Tại sao mask 1 không nên được lưu lâu dài mà không có danh tính/phiên bản bố trí?
8. Một đợt playtest có tỷ lệ qua màn cao hơn có đủ chứng minh phần thưởng được bố trí rõ hơn không?

<details>
<summary>Giải thích để tự kiểm tra</summary>

1. Không. Cần biết collider/layer, luật tương tác, điều kiện, trạng thái và vai trò trong đoạn chơi. Cùng hình ảnh có thể chỉ là trang trí hoặc là một bục đi được.
2. Tín hiệu có thể bị che, quá nhỏ, chưa được giải thích hoặc chưa thực sự được trình bày khi camera đổi. Hình học và log dựng hình chỉ cung cấp một phần bằng chứng; còn hiểu và thao tác phải được kiểm phù hợp.
3. Có thể chủ đích thiết kế cổng theo tổng điểm, nhưng lúc đó những điểm từ các nhánh trở thành nguồn đáp ứng điều kiện, không còn đơn thuần là thưởng độc lập. Phải kiểm các tổ hợp chi tiêu/nhận/bỏ qua theo luật mới.
4. Cùng D nhưng có/không có hạt và pha khác nhau có khả năng hành động khác nhau. Gộp thành một đỉnh D có thể dùng đường thắng của một trạng thái để che trạng thái thiếu điều kiện.
5. Không. Số trạng thái phụ thuộc lựa chọn được mở. Bản sửa mở đường quay lại và loại 11 trạng thái kẹt trong biến thể sai; đánh giá phải theo mục tiêu và bằng chứng chứ không theo “ít luôn tốt”.
6. Trạng thái chưa hoàn tất, giới hạn đã chạm và dữ liệu tái hiện. Không đưa số 0 kẹt hoặc kết luận không có đường khi chưa duyệt đủ.
7. Thứ tự mảng quyết định bit trong mô hình. Đổi thứ tự hoặc thêm vật có thể đổi nghĩa mask. Dùng ID ổn định và phiên bản/migration hoặc giới hạn rõ mask chỉ trong một lần phân tích.
8. Không. Có thể người chơi bỏ nhánh, tốc độ giảm, bug đã sửa hoặc nhóm tham gia khác. Cần câu hỏi cụ thể, điều kiện so sánh, dữ liệu nhiệm vụ và lý do lựa chọn để tách nguyên nhân.

</details>

## 14. Checklist nghiệm thu

- [ ] Mỗi vật cản/đối thủ/vật phẩm/phần thưởng có vai trò và quyết định người chơi được mô tả.
- [ ] Vật bắt buộc, vật tùy chọn, tài nguyên và điểm thành tích được phân biệt trong dữ liệu lẫn trình bày.
- [ ] Đã kiểm mốc nhận biết–quyết định–cam kết, không chỉ tọa độ tâm prefab.
- [ ] Kích thước lối đi so với collider/controller dùng cùng đơn vị và đúng giả định.
- [ ] Lịch động có tín hiệu, chỗ chờ hoặc phương án thay thế đúng mục tiêu thiết kế.
- [ ] Mọi điều kiện trước đoạn không quay lại có thể được đáp ứng/khôi phục theo luật đã công bố.
- [ ] Nếu tuyên bố không kẹt tiến trình, đã kiểm khả năng kết thúc từ các trạng thái đạt được trong miền mô hình.
- [ ] Vật được cấp đúng một lần, có danh tính và kết quả xác nhận; không để hiệu ứng tự cộng điểm.
- [ ] Kết quả kiểm hoàn tất được phân biệt với ngân sách hết/chưa đủ bằng chứng.
- [ ] Báo cáo gắn với đúng snapshot/phiên bản, không chỉ tên màn hoặc seed.
- [ ] Có kế hoạch kiểm engine, camera, chữ, phương án điều khiển và tín hiệu thay thế phù hợp; không coi test logic là chứng nhận tiếp cận.
- [ ] Mỗi thay đổi sau thử chơi có một giả thuyết, một kết quả cần quan sát và ca hồi quy để giữ lại.

## 15. Tài liệu tham khảo

Các nguồn dưới đây được đối chiếu khi biên soạn. Chúng hỗ trợ điểm tích hợp hoặc phương pháp được nêu, không xác nhận số điểm, đồ thị nhà kính hay các ngưỡng thử do bài tự đặt. Khóa phiên bản engine theo dự án; tài liệu trực tuyến và nền tảng có thể thay đổi.

1. [Godot 4.5: Using TileMaps](https://docs.godotengine.org/en/4.5/tutorials/2d/using_tilemaps.html). Dùng để đối chiếu cách tổ chức lớp và dữ liệu bản đồ; không suy từ lớp vẽ ra tính đúng của va chạm.
2. [Godot 4.5: AStarGrid2D](https://docs.godotengine.org/en/4.5/classes/class_astargrid2d.html). Tham khảo hợp đồng lưới/solid/đường đi; mã bài dùng BFS trên trạng thái mở rộng, không gọi API này.
3. [Godot 4.5: Area2D](https://docs.godotengine.org/en/4.5/classes/class_area2d.html). Tham khảo vùng phát hiện và tín hiệu khi xây trigger; giao dịch nhận vật vẫn thuộc luật dự án.
4. [Godot 4.5: RandomNumberGenerator](https://docs.godotengine.org/en/4.5/classes/class_randomnumbergenerator.html). Tham khảo seed/state và giới hạn dựa vào chi tiết thuật toán; bài không sinh màn ngẫu nhiên.
5. [Xbox Accessibility Guideline 103: Additional cues](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-103-additional-cues). Đối chiếu tín hiệu ngoài màu và đường truyền đa giác quan; cần kiểm bản dựng và phạm vi hỗ trợ cụ thể.
6. [Unity Learn: Playtesting](https://learn.unity.com/course/design-and-publish-your-original-game-unity-usc-games-unlocked/unit/playtesting). Tham khảo cách tiếp cận có cấu trúc cho câu hỏi thiết kế; bài không báo cáo một đợt thử người thật.
