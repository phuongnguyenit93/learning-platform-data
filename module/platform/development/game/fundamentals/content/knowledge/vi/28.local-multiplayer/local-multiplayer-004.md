# Thiết kế camera dùng chung và màn hình chia

> **Trọng tâm bài học:** Thiết kế camera dùng chung và màn hình chia từ nhu cầu đóng khung, viewport của từng slot và bối cảnh phép chiếu mà người chơi đã nhìn thấy. **Nguyên tắc cốt lõi:** Một thế giới chỉ có một mô phỏng có thẩm quyền; camera và HUD là các view chỉ đọc, nên mọi thay đổi bố cục phải giữ đúng danh tính input và báo rõ khi không thể thỏa hợp đồng trình bày.

## Mục tiêu học tập

Sau bài này, bạn cần có thể:

- Phân biệt người chơi, nhân vật, camera, viewport và thế giới đang mô phỏng.
- Chọn camera dùng chung, chia cố định hoặc chia động theo hoạt động và ràng buộc của trò chơi.
- Tính kích thước khung trực giao cần thiết từ hộp bao nhân vật, tỉ lệ viewport và vùng đệm.
- Dùng ngưỡng vào/ra khác nhau cùng thời gian ổn định để tránh đổi chế độ liên tục.
- Giữ ánh xạ P1/P2, giao diện và sự kiện con trỏ đúng khi chia màn, đổi kích thước hoặc đổi camera.
- Xử lý rõ trường hợp không thể đồng thời giữ vùng an toàn, giới hạn thế giới và kích thước nhân vật.
- Tách kết quả kiểm thử số học khỏi việc cần kiểm tra trong engine và với người chơi thật.


Hai người điều khiển hai nhân vật không có nghĩa là cần hai bản thế giới. Trong một trò chơi làm vườn cục bộ, P1 có thể kiểm tra luống cây bên trái trong khi P2 mang hạt giống sang kho bên phải. Cả hai cùng tác động lên một trạng thái mô phỏng, nhưng có thể cần hai cách nhìn khác nhau vào trạng thái đó.

Camera dùng chung giúp hai người thấy nhau và đọc cùng một tình huống. Màn hình chia cho mỗi người không gian quan sát riêng nhưng làm nhỏ từng vùng ảnh, tăng yêu cầu tổ chức giao diện và có thể tăng chi phí dựng hình. Camera động chuyển giữa hai cách không tự động kết hợp được mọi ưu điểm: nó thêm một hệ trạng thái có thể đổi khung đột ngột, đổi tọa độ con trỏ và làm người chơi mất phương hướng.

Bài này xây dựng một bộ điều phối số học cho camera trực giao 2D. Nó chọn chế độ nhìn, tính vùng ảnh, tìm khung chứa nhân vật và định tuyến một ý định trỏ vào đúng vùng. Ví dụ không dựng ảnh và không điều khiển tay cầm thật. Những phép thử chứng minh các bất biến trong mô hình, không chứng minh người chơi đọc được màn hình, không đánh giá cảm giác chuyển camera và không xác nhận khả năng tiếp cận của bản build.

## 1. Bối cảnh và hợp đồng trước khi cài đặt

Kiến thức đầu vào là phép biến đổi tọa độ 2D, vòng lặp cập nhật, định danh người chơi cục bộ và khái niệm camera trực giao. Không cần một engine cụ thể để chạy mã Node.js trong bài.

### 1.1. Năm khái niệm thường bị gộp nhầm

| Khái niệm | Ý nghĩa trong ví dụ | Không được mặc nhiên suy ra |
|---|---|---|
| Người chơi P1/P2 | Slot logic ổn định trong phiên cục bộ | Không phải số thứ tự phần tử trong một mảng tạm |
| Nhân vật | Đối tượng có vị trí và bán kính trong thế giới | Mất kết nối tay cầm không nhất thiết làm nhân vật biến mất |
| Camera | Tư thế và phép chiếu dùng để tạo một góc nhìn | Không sở hữu luật tính điểm hay quyền điều khiển nhân vật |
| Viewport | Hình chữ nhật hiển thị một góc nhìn | Không tự chứng minh chuột bên trong thuộc đúng người chơi |
| Thế giới | Trạng thái mô phỏng có thẩm quyền của màn chơi | Không được sao chép thành hai mô phỏng độc lập chỉ để chia màn |

Một camera có thể nhìn cả P1 và P2. Hai camera có thể nhìn cùng một thế giới. Một slot có thể tạm không nhận input nhưng vẫn cần xuất hiện để bạn cùng chơi biết nó đang ở đâu. Nếu trò chơi chọn chính sách khác, hãy mô tả chính sách đó trước khi tính hộp bao.

### 1.2. Những câu hỏi phải chốt với thiết kế

1. Người chơi có được tự do đi xa nhau hay không?
2. Có hành động nào cần cả hai nhìn cùng một tín hiệu không?
3. Mỗi vùng nhỏ nhất cần đủ diện tích cho thông tin nào?
4. Có giữ slot P2 ở bên phải sau khi tay cầm ngắt kết nối không?
5. Khi không thể đóng khung cả hai, trò chơi chia màn, dừng để chọn phương án hay áp dụng một luật di chuyển đã công bố?
6. Người chơi có thể chọn kiểu chia cố định để tránh camera tự chuyển không?
7. Những gì đang ngoài khung được báo bằng cách nào ngoài một chấm màu?
8. Điểm bắt đầu và điểm quay lại có được kiểm tra khả năng đóng khung không?

Đây là câu hỏi về trải nghiệm và quyền điều khiển. Phép tính camera chỉ có thể thực hiện hợp đồng đã chọn, không quyết định thay những câu hỏi này.

## 2. Chọn cách nhìn theo việc người chơi cần làm

### 2.1. Camera dùng chung

Camera dùng chung phù hợp khi hai người thường phối hợp quanh một khu vực, quan sát chung một cơ chế hoặc cần thấy hành động của nhau. Ưu điểm là một khung lớn, ít giao diện lặp và không cần người chơi liên tục xác định nửa nào là của mình.

Nhược điểm xuất hiện khi một người kéo khung đi. Nếu camera luôn bám trung bình vị trí, người đứng yên vẫn có thể thấy cả thế giới trượt đi. Nếu camera chỉ bám P1, P2 trở thành người chơi có thông tin phụ thuộc. Nếu tăng vùng nhìn không giới hạn để chứa cả hai, nhân vật và chữ gắn với thế giới nhỏ dần đến mức khó dùng.

Vì vậy, “giữ cả hai trong ảnh” chưa đủ. Cần thêm một giới hạn kích thước thế giới nhìn thấy, mức đệm quanh đối tượng và ngưỡng diện tích thông tin tối thiểu. Một khung rất rộng nhưng không còn đọc được bảng tưới cây vẫn là thất bại của thiết kế.

### 2.2. Chia cố định

Ở chế độ chia cố định, mỗi slot có một viewport ổn định. P1 luôn nhìn bên trái và P2 luôn bên phải, hoặc P1 ở trên và P2 ở dưới. Mỗi camera bám nhân vật được gán, không phải nhân vật tình cờ gần tâm viewport hơn.

Ưu điểm quan trọng là khả năng dự đoán. Người chơi có thể nhìn về một vùng cố định của màn hình. Trò chơi không phải chờ hai người vượt qua một ngưỡng khoảng cách để cấp góc nhìn riêng.

Đổi lại, một viewport hẹp làm giảm bề ngang thế giới nhìn thấy nếu giữ nguyên chiều cao trực giao. Không thể lấy tham số camera toàn màn hình rồi chép sang mỗi nửa mà bỏ qua tỉ lệ mới. HUD, bảng gợi ý và nhãn P1/P2 cũng phải được bố trí lại.

### 2.3. Chia động

Chia động hữu ích khi trò chơi luân phiên giữa phối hợp gần và hoạt động độc lập. Một bộ điều phối có thể giữ khung chung khi hai người gần nhau, chia khi khung chung trở nên quá rộng và chỉ gộp sau khi hai người đủ gần trong một thời gian ổn định.

Chi phí thiết kế không chỉ là một điều kiện khoảng cách. Bạn phải xác định:

- Đo khoảng cách trong đơn vị thế giới hay đo nhu cầu đóng khung theo viewport?
- Thay đổi hướng chia có cùng lúc với chuyển chế độ không?
- Con trỏ đang giữ một vật sẽ được hủy, giữ capture hay chuyển theo vùng nào?
- Một người đang đọc bảng thông tin có được giữ bố cục ổn định không?
- Trạng thái đang chuyển có được coi là một khung đã xuất hiện không?
- Có lựa chọn chia cố định thay cho chuyển động tự động không?

Trong ví dụ, hướng chia là một tùy chọn rõ ràng, không xoay theo hướng nối hai nhân vật. Chế độ chuyển được biểu diễn như một lần cắt giữa hai plan; mã không giả vờ đã thực hiện một hiệu ứng kéo vách ngăn mượt.

### 2.4. Bảng quyết định ban đầu

| Tình huống | Lựa chọn khởi đầu hợp lý | Điều cần xác minh thêm |
|---|---|---|
| Hai người cùng chăm một luống nhỏ | Khung chung | Không để một người che toàn bộ việc của người kia |
| Hai người tự do đi sang hai khu | Chia cố định | Mỗi nửa đủ lớn và có chỉ dẫn định hướng |
| Màn luân phiên việc chung và riêng | Thử chia động | Tần suất chuyển, mất phương hướng và thao tác đang diễn ra |
| Cửa sổ rất nhỏ | Không giả vờ mọi chế độ đều dùng được | Đưa ra bố cục khác, thông báo rõ hoặc giới hạn kích thước có chủ đích |
| Người chơi muốn ít thay đổi khung | Cho chọn chế độ ổn định | Không chỉ đổi một hệ số damping rồi tuyên bố đã giải quyết |
| Ba hoặc bốn người | Thiết kế lưới và camera riêng | Ví dụ hai người trong bài không tự tổng quát thành mọi bố cục |

Không có quy tắc “chia màn luôn công bằng hơn”. Một khung riêng có thể cung cấp nhiều thông tin hơn nhưng cũng có thể làm vật thể quá nhỏ hoặc buộc người chơi đọc chữ ở vị trí khó nhìn. Cần đánh giá đúng hoạt động, thiết bị và khoảng cách nhìn của bản build mục tiêu.

## 3. Phép chiếu trực giao: phải tính theo từng viewport

Ví dụ dùng hệ tọa độ thế giới 2D với x tăng sang phải, y tăng xuống dưới. Đơn vị thế giới là đơn vị thiết kế tùy ý, không phải pixel. Hình chữ nhật đầu ra dùng pixel logic trong cửa sổ và có gốc trên trái.

Gọi:

- Viewport là V = (vx, vy, w, h).
- Tâm camera là C = (cx, cy).
- H là **nửa chiều cao** thế giới mà camera nhìn thấy.
- a = w/h là tỉ lệ của chính viewport đang dựng.
- Nửa chiều rộng thế giới nhìn thấy là aH.

Bỏ qua xoay camera, điểm thế giới (x, y) đi vào điểm cửa sổ:

    sx = vx + w × (1/2 + (x − cx)/(2aH))
    sy = vy + h × (1/2 + (y − cy)/(2H))

Phép nghịch đảo là:

    x = cx + (sx − vx − w/2) × (2aH/w)
    y = cy + (sy − vy − h/2) × (2H/h)

Do a = w/h, số đơn vị thế giới trên một pixel logic bằng nhau ở cả hai trục: 2H/h. Nếu hai trục cho tỉ lệ khác nhau mà bạn không cố ý kéo dãn ảnh, hãy kiểm tra lại việc dùng kích thước viewport, render texture và container.

### 3.1. Không lấy tỉ lệ cửa sổ cho camera của một nửa

Cửa sổ nội dung 1280×720 có a = 16/9. Chia trái/phải với vách ngăn 8 pixel cho hai vùng rộng 636 pixel, cao 720 pixel. Mỗi camera lúc này có a = 636/720, không còn 16/9.

Giữ H = 110:

- Toàn khung nhìn rộng khoảng 391,11 đơn vị thế giới.
- Mỗi nửa trái/phải nhìn rộng khoảng 194,33 đơn vị.
- Chiều cao thế giới vẫn là 220 đơn vị.
- Nhân vật không bị ép mỏng nếu phép chiếu dùng đúng tỉ lệ mới.

Nếu bạn vẫn dùng a = 16/9 rồi kéo texture vào một nửa, ảnh bị biến dạng hoặc tọa độ input không còn khớp ảnh, tùy cách adapter thực hiện.

### 3.2. Viewport hiển thị không phải độ phân giải nội bộ

Một viewport được hiển thị trong vùng 636×720 có thể dựng nội bộ ở độ phân giải thấp hơn. Kích thước hiển thị vẫn quyết định nơi người chơi nhìn và chạm. Độ phân giải nội bộ quyết định số mẫu ảnh được dựng.

Con trỏ đi từ tọa độ thiết bị sang tọa độ logic, rồi sang viewport hiển thị. Không chia tọa độ con trỏ thêm một lần theo hệ số giảm độ phân giải nếu engine đã làm phép đổi đó. Nếu tự dùng render texture và container, hãy mô tả đầy đủ chuỗi biến đổi.

Trong Godot, tài liệu Viewports và SubViewportContainer giải thích các bề mặt dựng riêng, việc chuyển input và cách stretch/giảm độ phân giải. Những cơ chế đó là điểm tích hợp, không thay thế bảng quyền sở hữu slot của trò chơi. [Godot 4.5: Using Viewports](https://docs.godotengine.org/en/4.5/tutorials/rendering/viewports.html), [SubViewportContainer](https://docs.godotengine.org/en/4.5/classes/class_subviewportcontainer.html).

### 3.3. Quy ước biên nửa mở

Ví dụ coi vùng viewport là:

    vx ≤ sx < vx + w
    vy ≤ sy < vy + h

Một điểm ở đúng mép phải không thuộc viewport đó. Với hai vùng có vách ngăn, điểm trong vách ngăn không thuộc người chơi nào. Cách này tránh việc một cú chạm ở đường biên cùng lúc kích hoạt hai vùng.

Quy ước này là cho hit-test vùng đầu vào. Khi kiểm tra hình chiếu của một hộp bao liên tục, mã dùng sai số số thực nhỏ và cho phép điểm ở biên an toàn. Hai bài toán có mục đích khác nhau; không nên đổi ngẫu nhiên dấu nhỏ hơn thành nhỏ hơn hoặc bằng trong cả hai.

## 4. Từ hộp bao người chơi đến một khung có thể dùng được

### 4.1. Bao cả kích thước nhân vật, không chỉ bao tâm

Mỗi nhân vật có tâm (x, y) và bán kính r. Lấy các cực trị x−r, x+r, y−r, y+r của tất cả nhân vật cần xuất hiện. Hộp bao nhóm có chiều rộng Bx và chiều cao By.

Bán kính ở đây là miền cần giữ trong ảnh, không bắt buộc bằng collider vật lý. Một nhân vật có biểu tượng tương tác nhô ra phía trên có thể cần một miền trình bày riêng. Nếu dùng vùng bao lớn hơn, phải tính lại ngưỡng đóng khung; đừng giữ một r cũ chỉ vì code trước đó đã có.

### 4.2. Vùng đệm quanh ảnh

Gọi m là phần lề trên mỗi cạnh theo tỉ lệ chiều viewport. Trong bài m = 0,10. Phần dùng để chứa hộp bao là u = 1−2m = 0,80 ở mỗi trục.

Nửa chiều cao tối thiểu cần có:

    Hcần = max(
      Hnhỏ_nhất,
      By/(2u),
      Bx/(2au)
    )

H nhỏ hơn làm khung phóng gần hơn. H lớn hơn làm khung rộng hơn. Vì vậy đặt H tối đa là đặt một giới hạn không cho nhân vật bị thu nhỏ quá nhiều, không phải giới hạn zoom-in.

Với hai nhân vật r = 12 cách nhau 650 đơn vị theo ngang, cùng y:

    Bx = 650 + 24 = 674
    Hcần = 674 / (2 × 16/9 × 0,80)
          = 236,953125

Giá trị này nhỏ hơn H tối đa 260 nên về kích thước khung chung vẫn có thể chứa nhóm, nếu giới hạn thế giới cũng cho phép.

### 4.3. Tâm không được chỉ là trung bình vị trí

Trung bình vị trí là một gợi ý bố cục, không phải kiểm tra tính hợp lệ. Giả sử nhóm đã có hộp [xmin, xmax]. Để giữ nhóm trong vùng an toàn của một camera có H:

    xmax − auH ≤ cx ≤ xmin + auH

Đồng thời, để toàn khung nằm trong thế giới [L, R]:

    L + aH ≤ cx ≤ R − aH

Lấy giao hai khoảng. Làm tương tự với y. Nếu giao rỗng, không có tâm camera thỏa tất cả điều kiện ở H đó.

Mã dùng hai loại thông báo:

- GROUP_TOO_LARGE: H cần vượt giới hạn kích thước hoặc thế giới quá nhỏ cho khung.
- SAFE_MARGIN_VS_WORLD: kích thước cơ bản có thể đủ nhưng lề an toàn và biên thế giới mâu thuẫn.

Hai lỗi này gợi hai loại sửa khác nhau. Lỗi đầu có thể giải bằng chia màn hoặc điều chỉnh bố cục trò chơi. Lỗi sau thường liên quan đến điểm bắt đầu sát biên, thiếu nền ngoài màn hoặc hợp đồng lề quá chặt.

### 4.4. Thế giới nhỏ hơn khung

Nếu chiều rộng thế giới nhỏ hơn 2aH hoặc chiều cao nhỏ hơn 2H, không tồn tại tâm để giữ toàn khung trong thế giới. Không thể sửa bằng clamp đơn thuần vì cận dưới lúc đó lớn hơn cận trên.

Các chính sách thực tế gồm:

1. Cho thấy nền trung tính ngoài rìa màn chơi.
2. Letterbox hoặc giảm vùng nội dung.
3. Dùng một camera thiết kế riêng cho phòng nhỏ.
4. Thay giới hạn H tối thiểu nếu kích thước nhân vật vẫn dùng được.
5. Từ chối plan và đưa ra một trạng thái trình bày an toàn có chủ đích.

Ví dụ chọn cách 5. Nó trả BLOCKED và không xuất danh sách camera hợp lệ. Caller cần quyết định có tạm giữ tương tác, hiển thị bố cục thay thế hay dùng nền ngoài màn đã được thiết kế. BLOCKED không tự cấp quyền dịch chuyển người chơi hoặc thay đổi luật màn.

## 5. Chuyển chế độ bằng nhu cầu đóng khung và trạng thái ổn định

### 5.1. Không chỉ đo khoảng cách giữa hai tâm

Hai người cách nhau 300 đơn vị theo dọc có thể cần H lớn hơn hai người cách nhau 300 đơn vị theo ngang trong một cửa sổ rộng. Khi thay tỉ lệ màn hình, cùng một khoảng cách ngang cũng có thể trở nên khó chứa hơn.

Dùng Hcần của khung chung giúp điều kiện xét cả hai trục, bán kính và tỉ lệ viewport. Nó vẫn không biết vật cản có che nhân vật hay chữ có khó đọc; đó là kiểm tra khác.

### 5.2. Hysteresis có hai thành phần

Ví dụ dùng:

- Từ khung chung sang chia: Hcần ≥ 220 trong 3 tick liên tiếp.
- Từ chia sang chung: Hcần ≤ 160 và khung chung hợp lệ trong 5 tick liên tiếp.
- Nếu khung chung không thể hợp lệ, chia ngay để không chờ hết bộ đếm trong một khung đã hỏng.
- Một điều kiện không còn đúng sẽ đặt lại bộ đếm tương ứng.

So sánh ngưỡng trong mã có sai số số thực 10⁻⁹ đơn vị H để một phép tính ở đúng 160 không bị đọc thành 160,00000000000003. Sai số này không thay thế khoảng hysteresis của thiết kế.

Khoảng 160–220 là vùng giữ chế độ. Bộ đếm 3/5 tick là khoảng ổn định. Cần cả hai nếu vị trí và cấu hình thường dao động gần biên.

Với vòng mô phỏng 60 tick/giây, 3 tick và 5 tick tương ứng các khoảng rất ngắn trong mô hình. Chúng là dữ kiện minh họa có thể kiểm thử, không phải khuyến nghị phổ quát cho cảm giác camera. Bản build cần chọn ngưỡng và thời gian từ hoạt động, tốc độ nhân vật và phản hồi của người chơi.

### 5.3. Tick, pause và cập nhật lặp

Bộ đếm chỉ tiến khi nhận một tick mô phỏng mới. Một khung render lặp trong lúc pause không được tăng bộ đếm. Sau khi quay lại cửa sổ, không nạp toàn bộ thời gian đã ẩn thành hàng chục lần cập nhật camera.

Mã yêu cầu tick tiếp theo đúng bằng tick trước cộng một. Gọi lại cùng tick bị từ chối. Đây là một hợp đồng đơn giản để minh họa; một engine dùng render-delta có thể dùng thời gian ổn định tích lũy thay thế, nhưng phải quy định rõ pause, giới hạn delta và reset sau gián đoạn.

### 5.4. Ưu tiên lựa chọn rõ ràng hơn điều chỉnh ngầm

Tùy chọn shared và split ghi đè chuyển tự động. Nếu người chơi cố định khung chung mà hai người đi quá xa, mã trả BLOCKED thay vì âm thầm bỏ qua lựa chọn. Game cần giải thích vì sao hoặc đưa ra một luật đi lại đã thỏa thuận.

Tùy chọn reduced của mô hình dùng chia cố định khi preference là auto, giữ tâm cũ tối đa trong miền an toàn và không thêm easing. Nó không tạo một hiệu ứng chuyển động đã được kiểm nghiệm. Khi người chơi đã chọn shared rõ ràng, mã không đổi lựa chọn đó thành split; bất khả thi vẫn phải được xử lý minh bạch.

## 6. Hướng chia, nhãn người chơi và quyền sở hữu bố cục

### 6.1. Trái/phải và trên/dưới không tương đương

Chia trái/phải giữ chiều cao nhưng làm mỗi vùng hẹp. Chia trên/dưới giữ chiều rộng nhưng làm chiều cao thấp. Hai kiểu ưu tiên những thông tin không gian khác nhau.

Với vách ngăn g = 8:

    Trái/phải:
      w1 = floor((W − g)/2)
      w2 = W − w1 − g

    Trên/dưới:
      h1 = floor((H − g)/2)
      h2 = H − h1 − g

Cách tính phần còn lại cho vùng thứ hai tránh mất một cột pixel khi kích thước lẻ. Không dùng hai lần floor(W/2) rồi quên vách ngăn.

Trong bài, vertical nghĩa là đường chia dọc, hai vùng trái/phải. horizontal nghĩa là đường chia ngang, hai vùng trên/dưới. Viết rõ quy ước trong code review vì nhiều nhóm dùng tên “chia ngang” để nói đến việc đặt hai vùng theo hàng ngang.

### 6.2. Không tự hoán đổi P1/P2 theo vị trí thế giới

Nếu P1 đi sang phải P2, P1 vẫn giữ viewport của P1. Hoán đổi nửa màn để “khớp vị trí” có thể làm người chơi vô thức nhìn sang khung sai.

Một đường chia động theo hướng nối hai người có thể là lựa chọn nghệ thuật riêng, nhưng cần thiết kế ánh xạ liên tục, hiệu ứng và input capture. Mô hình trong bài không thực hiện nó. Nó sắp roster theo định danh, không theo thứ tự callback hoặc tọa độ x.

### 6.3. Bố cục toàn màn hình và bố cục riêng

Có ba lớp nên tách:

- World layer: cây, kho, nhân vật và biển báo trong thế giới chung.
- Player HUD: tài nguyên riêng, nhãn P1/P2, gợi ý hành động của slot đó.
- Global overlay: màn tạm dừng chung, thông báo đổi cấu hình hoặc sự cố bố cục.

Nhãn P1/P2 cần dùng chữ, biểu tượng hoặc mẫu phân biệt, không chỉ màu. Một menu toàn màn hình không nên để cả hai bản HUD tiếp tục xử lý cùng sự kiện xác nhận ở bên dưới.

Nếu một người mở bảng riêng, xác định nó có chiếm input của người kia không. Camera dùng chung không có nghĩa mọi UI đều dùng chung quyền điều khiển.

### 6.4. Resize là thay đổi ngữ cảnh

Đổi kích thước có thể làm viewport nhỏ hơn giới hạn, thay tỉ lệ khung và làm tọa độ con trỏ cũ sai. Một plan sau resize phải có revision mới.

Trong mô hình:

1. Xác thực hình chữ nhật mới trước.
2. Tăng layout revision.
3. Xóa lịch sử damping và bộ đếm chuyển.
4. Vô hiệu plan cũ cho việc định tuyến con trỏ.
5. Tick tiếp theo tính plan đầy đủ theo hình chữ nhật mới.

Không tăng hoặc giảm điểm trong bước resize. Đây là thay đổi trình bày, không phải một sự kiện gameplay.

## 7. Dead zone, damping và quy tắc không hi sinh khả năng nhìn

Dead zone là một vùng mà mục tiêu có thể di chuyển mà camera chưa phải dịch theo. Nó giúp camera không phản ứng với từng bước nhỏ. Trong ví dụ, hộp bao của nhóm nằm trong vùng giữa với nửa kích thước bằng 0,20 lần nửa khung thì có thể giữ tâm cũ.

Damping là cách tiến dần từ tâm cũ đến tâm đề xuất. Với half-life T và bước dt:

    alpha = 1 − 2^(−dt/T)
    Cthử = Ccũ + alpha × (Cđích − Ccũ)

Công thức này mô tả suy giảm theo thời gian cho một đích cố định. Khi đích thay đổi hoặc có phép chiếu an toàn, không được tuyên bố toàn bộ hệ luôn độc lập cách chia bước.

Thứ tự trong bộ đóng khung:

1. Tính H cần từ snapshot nhân vật.
2. Kiểm tra giới hạn kích thước và thế giới.
3. Tìm miền tâm hợp lệ.
4. Đề xuất tâm từ dead zone/damping hoặc giữ tâm cũ.
5. Chiếu tâm đề xuất vào miền hợp lệ.

Nếu damping khiến người chơi sắp ra khỏi vùng an toàn, bước 5 thắng. Điều đó có thể tạo chuyển động nhanh hơn mong muốn. Giải pháp không phải che lỗi bằng hệ số smoothing lớn hơn; có thể cần thông báo trước, chia sớm hơn hoặc thay bố cục màn chơi.

Mã không làm mượt H theo thời gian. Nó dùng ngay H cần thiết cho snapshot. Nếu triển khai zoom mượt, phải giữ được điều kiện chứa nhóm trong toàn bộ quãng chuyển. Nội suy H từ nhỏ đến lớn trong khi nhóm đã ở quá xa có thể làm người chơi mất khỏi ảnh dù hai đầu plan đều hợp lệ.

Khi teleport, đổi phòng hoặc đổi roster, không nối easing từ một vị trí xa của màn trước. Hãy dùng một chính sách cắt/chuyển cảnh rõ ràng, vô hiệu input đang giữ theo hợp đồng UI và tính lại khung.

## 8. Input phải đi qua đúng khung đã được nhìn thấy

### 8.1. Chuỗi chuyển đổi có danh tính

Một sự kiện trỏ nên mang ít nhất:

    slot, scene, layoutRevision, poseRevision, screenPoint

Slot xác định người chơi. Scene chống dùng sự kiện của màn cũ. Layout revision chống vùng chia cũ. Pose revision chống phép chiếu camera đã thay đổi.

Bộ định tuyến kiểm tra các trường đó, tìm viewport chứa điểm và xác nhận viewport cho phép slot đó. Sau đó mới đổi điểm màn hình sang tọa độ thế giới. Kết quả là **ý định**, không phải một giao dịch gameplay đã được phê duyệt. Bộ tương tác vẫn phải kiểm tra khoảng cách, đối tượng còn tồn tại và điều kiện hành động.

### 8.2. Shared viewport không làm mất slot

Trong chế độ chung, viewport all có owners = [P1, P2]. Cùng một điểm màn hình có thể được P1 hoặc P2 chọn, nhưng ý định đi ra vẫn giữ slot ban đầu. Không thay slot bằng “người gần điểm đó nhất” nếu trò chơi không có luật như vậy.

Trong chế độ chia, điểm trong vùng P2 từ một sự kiện gắn P1 bị từ chối. Điều đó không khẳng định một hệ điều hành có thể biết ai đang dùng chung con chuột. Nếu thiết kế cho phép một con trỏ dùng chung, phải có chính sách chọn người thao tác rõ ràng; không giả định nó tự có hai danh tính.

### 8.3. Thời điểm chụp pose quan trọng

Ví dụ chỉ giữ plan mới nhất và từ chối sự kiện cũ. Điều này đơn giản và an toàn cho mô hình, nhưng không phải cơ chế hoàn chỉnh cho mọi engine.

Một sự kiện chuột có thể được lấy khi người chơi đang nhìn ảnh của khung render trước, trong khi vòng mô phỏng đã tính camera mới. Adapter thực tế có hai lựa chọn phổ biến:

- Định tuyến ngay bằng snapshot camera đã thực sự được trình bày, rồi gửi ý định thế giới có danh tính sang mô phỏng để kiểm tra lại.
- Giữ một số snapshot render có giới hạn và chỉ chấp nhận sự kiện đúng snapshot được cho phép.

Không gắn poseRevision mới tại lúc lấy sự kiện ra khỏi hàng đợi rồi coi nó là sự kiện mới. Revision phải phản ánh bối cảnh lúc sự kiện được tiếp nhận theo hợp đồng của adapter.

Đối với kéo-thả, có thể giữ pointer capture trên một viewport; khi layout đổi phải hủy hoặc tái thiết lập capture rõ ràng. Mã mẫu không cài kéo-thả. Nó không chứng minh việc hủy một lần click đơn giản đủ cho tất cả cử chỉ.

### 8.4. Input di chuyển và input camera

Nếu trò chơi dùng chuyển động tương đối camera trong 3D, đổi camera còn đổi nghĩa hướng tiến. Không tái diễn giải một vector đang giữ bằng camera mới mà không có chủ đích. Có thể khóa khung tham chiếu trong một hành động, yêu cầu trung hòa input hoặc dùng hướng thế giới cho hoạt động thích hợp.

Ví dụ 2D không xoay camera, nên không cài phép chuyển hướng tương đối camera. Giới hạn này giúp ta kiểm tra viewport và quyền sở hữu trước khi thêm bài toán hướng.

## 9. Ví dụ hoàn chỉnh: hai người chăm nhà kính

### 9.1. Dữ kiện và sản phẩm cần tạo

Thế giới có hình chữ nhật (0, 0, 2000, 1200). Vùng nội dung cửa sổ là (20, 30, 1280, 720), tức có offset so với gốc cửa sổ. Hai nhân vật có bán kính 12, cùng ở quanh y = 600.

Bộ điều phối phải:

- Bắt đầu bằng khung chung.
- Giữ khung chung trong hai tick đầu có Hcần ≥ 220.
- Chia ở tick thứ ba liên tiếp có nhu cầu đó.
- Giữ chia qua bốn tick đủ gần rồi gộp ở tick thứ năm.
- Tạo hai viewport trái/phải rộng 636, cách nhau vách ngăn 8.
- Không định tuyến con trỏ từ slot sai hoặc pose/layout cũ.
- Trả BLOCKED khi một lựa chọn bắt buộc không thể đóng khung, không tự thay đổi gameplay.
- Cho kết quả giống nhau khi đầu vào roster đổi thứ tự nhưng định danh không đổi.

Sản phẩm là một plan có mode, status, revision và các view chứa viewport, owners, pose. Thực thi plan đó trong engine là nhiệm vụ của adapter, không có trong ví dụ.

### 9.2. Vì sao chọn thiết kế này?

**Thứ nhất, đo H cần thay vì chỉ đo khoảng cách.** Nó gắn điều kiện chuyển vào cùng phép chiếu đang dùng. Bán kính hoặc tỉ lệ viewport thay đổi sẽ được phản ánh.

**Thứ hai, giữ một thế giới và nhiều view.** Camera không ghi dữ liệu điểm, vị trí thật hay trạng thái luống cây. Hai view không được làm vòng mô phỏng chạy hai lần.

**Thứ ba, từ chối plan bất khả thi.** Việc cho ra một tâm bị clamp không tự có nghĩa là nhóm đã nằm trong ảnh. Các trường hợp không thể giữ lề/giới hạn có mã lỗi cụ thể.

**Thứ tư, viewport thuộc slot ổn định.** Roster được sắp theo ID; callback input hoặc thứ tự duyệt scene không được quyết định ai ở nửa nào.

**Thứ năm, revision nằm trong ý định con trỏ.** Đổi layout không được làm click cũ âm thầm tác động lên một ô cây khác.

**Thứ sáu, giao diện giảm chuyển động có chính sách cụ thể.** Auto kết hợp reduced dùng chia ổn định; nó không chỉ giảm một con số rồi tuyên bố đã phù hợp cho mọi người.

### 9.3. Mã chạy bằng Node.js

Lưu khối dưới thành một tệp JavaScript trên máy học tập của bạn và chạy bằng Node.js có mô-đun chuẩn node:assert/strict. Không cần thư viện bên ngoài. Mã chỉ dùng dữ liệu trong bộ nhớ, không đọc thiết bị hay tạo cửa sổ.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(v, why) { assert.ok(v, why); checks++; }
function eq(a, b) { assert.deepEqual(a, b); checks++; }
function near(a,b) { ok(Math.abs(a-b) < 1e-7, a+" != "+b); }
const finite = Number.isFinite;
const clamp = (v,lo,hi) => Math.max(lo,Math.min(hi,v));
const copy = v => JSON.parse(JSON.stringify(v));
function rect(r) {
  if (!r || !["x","y","w","h"].every(k => finite(r[k])) ||
      r.w<=0 || r.h<=0 || r.w>1e6 || r.h>1e6 ||
      Math.abs(r.x)>1e6 || Math.abs(r.y)>1e6) throw Error("RECT");
  return {...r};
}
function playersOf(xs) {
  if (!Array.isArray(xs) || xs.length<1 || xs.length>2) throw Error("ROSTER");
  const ids = new Set();
  return xs.map(p => {
    if (!p || !["P1","P2"].includes(p.id) || ids.has(p.id) ||
        ![p.x,p.y,p.r].every(finite) || p.r<=0 || p.r>1000 ||
        Math.abs(p.x)>1e6 || Math.abs(p.y)>1e6) throw Error("PLAYER");
    ids.add(p.id); return {...p};
  }).sort((a,b)=>a.id.localeCompare(b.id,"en"));
}
function box(ps) {
  return {
    minX:Math.min(...ps.map(p=>p.x-p.r)),
    maxX:Math.max(...ps.map(p=>p.x+p.r)),
    minY:Math.min(...ps.map(p=>p.y-p.r)),
    maxY:Math.max(...ps.map(p=>p.y+p.r))
  };
}
function contains(r,x,y) {
  return x>=r.x && x<r.x+r.w && y>=r.y && y<r.y+r.h;
}
function panes(root, mode, axis) {
  rect(root);
  if (mode==="shared") return [{id:"all",...root}];
  const g=8;
  let a,b;
  if(axis==="vertical"){
    const w=Math.floor((root.w-g)/2);
    a={id:"P1",x:root.x,y:root.y,w,h:root.h};
    b={id:"P2",x:root.x+w+g,y:root.y,
       w:root.w-w-g,h:root.h};
  }else if(axis==="horizontal"){
    const h=Math.floor((root.h-g)/2);
    a={id:"P1",x:root.x,y:root.y,w:root.w,h};
    b={id:"P2",x:root.x,y:root.y+h+g,
       w:root.w,h:root.h-h-g};
  }else throw Error("AXIS");
  return [a,b];
}
const C = Object.freeze({
  minH:110, maxH:260, margin:0.10, dead:0.20,
  splitAt:220, mergeAt:160, enterTicks:3, mergeTicks:5,
  halfLife:0.15, dt:1/60, minPaneW:240, minPaneH:180
});
function needH(ps,vp){
  const b=box(ps),u=1-2*C.margin,a=vp.w/vp.h;
  return Math.max(C.minH,(b.maxY-b.minY)/(2*u),
    (b.maxX-b.minX)/(2*a*u));
}
function frame(ps,vp,world,old,reduced){
  const b=box(ps),a=vp.w/vp.h,u=1-2*C.margin;
  if(vp.w<C.minPaneW || vp.h<C.minPaneH)
    return {ok:false,why:"PANE_TOO_SMALL"};
  const h=needH(ps,vp);
  const cap=Math.min(C.maxH,world.h/2,world.w/(2*a));
  if(h>cap+1e-9) return {ok:false,why:"GROUP_TOO_LARGE"};
  const sx=h*a*u,sy=h*u;
  const loX=Math.max(world.x+h*a,b.maxX-sx);
  const hiX=Math.min(world.x+world.w-h*a,b.minX+sx);
  const loY=Math.max(world.y+h,b.maxY-sy);
  const hiY=Math.min(world.y+world.h-h,b.minY+sy);
  if(loX>hiX+1e-9 || loY>hiY+1e-9)
    return {ok:false,why:"SAFE_MARGIN_VS_WORLD"};
  let x=(b.minX+b.maxX)/2,y=(b.minY+b.maxY)/2;
  if(old){
    const insideDead = b.minX>=old.x-h*a*C.dead &&
      b.maxX<=old.x+h*a*C.dead &&
      b.minY>=old.y-h*C.dead && b.maxY<=old.y+h*C.dead;
    if(insideDead || reduced){x=old.x;y=old.y;}
    else{
      const alpha=1-Math.pow(2,-C.dt/C.halfLife);
      x=old.x+(x-old.x)*alpha; y=old.y+(y-old.y)*alpha;
    }
  }
  // Safety projection outranks damping and the dead zone.
  x=clamp(x,loX,hiX); y=clamp(y,loY,hiY);
  return {ok:true,x,y,h,a};
}
function toScreen(p,v){
  return {x:v.x+(0.5+(p.x-v.pose.x)/(2*v.pose.h*v.pose.a))*v.w,
          y:v.y+(0.5+(p.y-v.pose.y)/(2*v.pose.h))*v.h};
}
function toWorld(p,v){
  return {x:v.pose.x+((p.x-v.x)/v.w-0.5)*2*v.pose.h*v.pose.a,
          y:v.pose.y+((p.y-v.y)/v.h-0.5)*2*v.pose.h};
}
class Director{
  constructor(root,world){
    this.root=rect(root);this.world=rect(world);
    this.tick=-1;this.mode="shared";this.wide=0;this.close=0;
    this.layout=0;this.poseRevision=0;this.scene="garden-1";
    this.roster="";this.axis="vertical";this.preference="auto";
    this.previous=new Map();this.last=null;
  }
  step(tick,xs,preference="auto",axis="vertical",reduced=false){
    if(!Number.isSafeInteger(tick)||tick!==this.tick+1) throw Error("TICK");
    if(!["auto","shared","split"].includes(preference)) throw Error("PREF");
    if(!["vertical","horizontal"].includes(axis)||typeof reduced!=="boolean")
      throw Error("OPTIONS");
    const ps=playersOf(xs), roster=ps.map(p=>p.id).join(",");
    const group=frame(ps,{...this.root,id:"all"},this.world,null,true);
    let mode=this.mode,wide=this.wide,close=this.close;
    const context=roster!==this.roster||axis!==this.axis||
      preference!==this.preference;
    if(context){wide=0;close=0;}
    if(ps.length===1){mode="shared";wide=close=0;}
    else if(preference!=="auto"){mode=preference;wide=close=0;}
    else if(reduced){mode="split";wide=close=0;}
    else if(mode==="shared"){
      close=0;
      if(!group.ok){mode="split";wide=0;}
      else{
        wide=needH(ps,this.root)>=C.splitAt-1e-9?wide+1:0;
        if(wide>=C.enterTicks){mode="split";wide=0;}
      }
    }else{
      wide=0;
      close=group.ok && needH(ps,this.root)<=C.mergeAt+1e-9?close+1:0;
      if(close>=C.mergeTicks){mode="shared";close=0;}
    }
    const changed=context||mode!==this.mode;
    const viewRects=panes(this.root,mode,axis);
    const views=[];let issue=null;
    for(const vp of viewRects){
      const targets=mode==="shared"?ps:ps.filter(p=>p.id===vp.id);
      if(targets.length===0) continue;
      const old=changed?null:this.previous.get(vp.id);
      const pose=frame(targets,vp,this.world,old,reduced);
      if(!pose.ok){issue=pose.why;break;}
      views.push({...vp,owners:targets.map(p=>p.id),pose});
    }
    const plan={scene:this.scene,tick,layout:this.layout+(changed?1:0),
      poseRevision:this.poseRevision+1,mode,
      status:issue?"BLOCKED":"READY",issue,views:issue?[]:views};
    // All validation and staging precede this publication point.
    this.tick=tick;this.mode=mode;this.wide=wide;this.close=close;
    this.layout=plan.layout;this.poseRevision=plan.poseRevision;
    this.axis=axis;this.preference=preference;this.roster=roster;
    this.previous=new Map(plan.views.map(v=>[v.id,v.pose]));
    this.last=plan;return copy(plan);
  }
  resize(r){
    const next=rect(r);
    this.root=next;this.layout++;this.wide=this.close=0;
    this.previous.clear();this.last=null;
  }
  stamp(slot,x,y){
    if(!this.last||this.last.status!=="READY"||
       ![x,y].every(finite)) return null;
    return {scene:this.scene,layout:this.layout,
      poseRevision:this.poseRevision,slot,x,y};
  }
  route(e){
    const p=this.last;
    if(!e||!p||p.status!=="READY"||e.scene!==this.scene||
       e.layout!==this.layout||e.poseRevision!==this.poseRevision||
       ![e.x,e.y].every(finite)) return null;
    const v=p.views.find(v=>contains(v,e.x,e.y));
    if(!v || !v.owners.includes(e.slot)) return null;
    return {slot:e.slot,view:v.id,world:toWorld(e,v)};
  }
}
const world={x:0,y:0,w:2000,h:1200};
const root={x:20,y:30,w:1280,h:720};
const pair=(distance=80,y=600)=>[
  {id:"P1",x:1000-distance/2,y,r:12},
  {id:"P2",x:1000+distance/2,y,r:12}
];
function verify(plan,ps){
  if(plan.status!=="READY"){eq(plan.views,[]);return;}
  const b=C.margin, eps=1e-7;
  for(const v of plan.views){
    ok(v.pose.h>=C.minH-eps&&v.pose.h<=C.maxH+eps);
    const extX=v.pose.h*v.pose.a,extY=v.pose.h;
    ok(v.pose.x-extX>=world.x-eps&&
       v.pose.x+extX<=world.x+world.w+eps);
    ok(v.pose.y-extY>=world.y-eps&&
       v.pose.y+extY<=world.y+world.h+eps);
    for(const p of ps.filter(p=>v.owners.includes(p.id))){
      for(const dx of [-p.r,p.r])for(const dy of [-p.r,p.r]){
        const s=toScreen({x:p.x+dx,y:p.y+dy},v);
        ok(s.x>=v.x+b*v.w-eps&&s.x<=v.x+(1-b)*v.w+eps);
        ok(s.y>=v.y+b*v.h-eps&&s.y<=v.y+(1-b)*v.h+eps);
      }
    }
  }
}
const d=new Director(root,world);
let p=d.step(0,pair());eq(p.mode,"shared");verify(p,pair());
const far=pair(650);
for(let t=1;t<=2;t++){p=d.step(t,far);eq(p.mode,"shared");verify(p,far);}
p=d.step(3,far);eq(p.mode,"split");verify(p,far);
const splitSummary=p.views.map(v=>({id:v.id,x:v.x,w:v.w,h:v.h}));
for(let t=4;t<=7;t++){p=d.step(t,pair());eq(p.mode,"split");}
p=d.step(8,pair());eq(p.mode,"shared");verify(p,pair());
eq(splitSummary,[{id:"P1",x:20,w:636,h:720},
                 {id:"P2",x:664,w:636,h:720}]);
const center={x:1000,y:600};
let s=toScreen(center,p.views[0]);
near(s.x,660);near(s.y,390);
const e=d.stamp("P2",s.x,s.y);
near(d.route(e).world.x,1000);near(d.route(e).world.y,600);
d.step(9,pair());eq(d.route(e),null);
const before=JSON.stringify(d.last);
assert.throws(()=>d.step(10,[{id:"P1",x:NaN,y:600,r:12}]));checks++;
eq(JSON.stringify(d.last),before);eq(d.tick,9);
const forced=new Director(root,world);
p=forced.step(0,pair(900),"shared");eq(p.status,"BLOCKED");
eq(p.issue,"GROUP_TOO_LARGE");eq(p.views,[]);
const emergency=new Director(root,world);
p=emergency.step(0,pair(900));eq(p.mode,"split");verify(p,pair(900));
const v=p.views[1],c=toScreen(pair(900)[1],v);
ok(emergency.route(emergency.stamp("P2",c.x,c.y)));
eq(emergency.route(emergency.stamp("P1",c.x,c.y)),null);
eq(emergency.route(emergency.stamp("P1",660,390)),null); // gutter
const stale=emergency.stamp("P2",c.x,c.y);
emergency.resize({x:0,y:0,w:800,h:600});
eq(emergency.route(stale),null);
p=emergency.step(1,pair(900),"split","horizontal",true);verify(p,pair(900));
eq(p.views.map(v=>[v.id,v.y,v.h]),[["P1",0,296],["P2",304,296]]);
const tiny=new Director({x:0,y:0,w:400,h:200},world);
p=tiny.step(0,pair(900),"split");eq(p.status,"BLOCKED");
eq(p.issue,"PANE_TOO_SMALL");
const edge=new Director(root,world);
p=edge.step(0,[{id:"P1",x:12,y:600,r:12}]);
eq(p.status,"BLOCKED");eq(p.issue,"SAFE_MARGIN_VS_WORLD");
const stable=new Director(root,world);
const modes=[];
for(let t=0;t<80;t++){
  const ps=pair(t%2===0?620:580);
  p=stable.step(t,ps);modes.push(p.mode);verify(p,ps);
}
ok(modes.every(m=>m==="shared"));
const reduce=new Director(root,world);
p=reduce.step(0,pair(),"auto","vertical",true);
eq(p.mode,"split");
for(let t=1;t<=20;t++){p=reduce.step(t,pair(80+t),"auto","vertical",true);
 eq(p.mode,"split");verify(p,pair(80+t));}
const pause=new Director(root,world);
pause.step(0,pair(650)); const frozen=JSON.stringify(pause.last);
assert.throws(()=>pause.step(0,pair(650)));checks++;
eq(JSON.stringify(pause.last),frozen);eq(pause.wide,1);
p=pause.step(1,pair(650));eq(p.mode,"shared");eq(pause.wide,2);
const single=new Director(root,world);
p=single.step(0,[pair()[1]],"split");eq(p.mode,"shared");
eq(p.views[0].owners,["P2"]);
const replayA=new Director(root,world),replayB=new Director(root,world);
for(let t=0;t<240;t++){
  const dist=80+700*(0.5+0.5*Math.sin(t/17));
  const ps=pair(dist,600+80*Math.sin(t/29));
  const a=replayA.step(t,ps),b=replayB.step(t,[...ps].reverse());
  eq(a,b);verify(a,ps);
  if(a.status==="READY"){
    for(const view of a.views){
      const who=ps.find(p=>p.id===view.owners[0]);
      const screen=toScreen(who,view),back=toWorld(screen,view);
      near(back.x,who.x);near(back.y,who.y);
      eq(replayA.route(replayA.stamp(who.id,screen.x,screen.y)).slot,who.id);
    }
  }
}
console.log(JSON.stringify({
  checks,splitSummary,
  transitions:"shared@0..2, split@3..7, shared@8",
  centerScreen:{x:s.x,y:s.y},
  forcedShared:"BLOCKED: GROUP_TOO_LARGE",
  stalePointer:"rejected",
  replayTicks:240
},null,2));

```

### 9.4. Đầu ra mong đợi và cách đọc

Với mã nguyên vẹn, đầu ra là:

```json
{
  "checks": 8336,
  "splitSummary": [
    {"id":"P1","x":20,"w":636,"h":720},
    {"id":"P2","x":664,"w":636,"h":720}
  ],
  "transitions":"shared@0..2, split@3..7, shared@8",
  "centerScreen":{"x":660,"y":390},
  "forcedShared":"BLOCKED: GROUP_TOO_LARGE",
  "stalePointer":"rejected",
  "replayTicks":240
}
```

Các assertion tự động có ba vai trò khác nhau:

1. **Kiểm tra ca cụ thể:** chẳng hạn kích thước hai vùng, thứ tự chuyển chế độ và tâm chiếu của thế giới.
2. **Kiểm tra bất biến:** mọi góc hộp nhân vật được gán phải nằm trong lề an toàn của view READY; toàn khung nằm trong thế giới.
3. **Kiểm tra biến đổi đầu vào:** đổi thứ tự roster không đổi kết quả, dùng lại con trỏ cũ bị từ chối, dữ kiện không hợp lệ không ghi đè plan trước.

Số 8.336 là số lời kiểm tra trong chương trình minh họa, không phải số cảnh người chơi đã trải nghiệm. Hai chương trình cùng vượt qua một bộ assertion vẫn có thể tạo cảm giác camera khác nhau khi nối vào renderer.

Dãy 240 tick dùng một chuyển động xác định, không phải thử nghiệm ngẫu nhiên đại diện cho mọi màn. Nó có ích để bắt hồi quy về thứ tự roster, safe frame và phép chiếu nghịch, nhưng không chứng minh không có lỗi trong mọi số thực hoặc mọi tích hợp.

### 9.5. Các nhánh biên được minh họa

- **Hai người tách quá xa:** chế độ auto chia ngay nếu khung chung không hợp lệ.
- **Buộc khung chung:** trả BLOCKED nếu H cần vượt giới hạn. Không âm thầm thu nhỏ mọi thứ vượt mức đã công bố.
- **Viewport quá nhỏ:** trả PANE_TOO_SMALL. Việc có thể tạo một texture nhỏ không đồng nghĩa nội dung còn dùng được.
- **Nhân vật sát rìa thế giới:** trả SAFE_MARGIN_VS_WORLD nếu không thể đồng thời giữ lề và không cho thấy ngoài màn.
- **Một slot còn lại:** dùng toàn vùng shared nhưng owners vẫn là ID thật, kể cả chỉ còn P2.
- **Pause:** không gọi tick mới. Gọi lại tick cũ không làm tiến bộ đếm.
- **Resize:** plan cũ bị vô hiệu cho input ngay, không đợi đến khi có một click sai.
- **Chế độ giảm chuyển động:** khi auto, dùng chia cố định; không liên tục gộp/chia chỉ vì người chơi tiến lại gần.
- **Dữ kiện NaN hoặc ID trùng:** bị từ chối trước điểm công bố plan.
- **Đổi thứ tự callback của roster:** không đổi mapping P1/P2.

Miền số được giới hạn để tránh phép toán trên giá trị cực lớn không có ý nghĩa đối với ví dụ. Đây không phải biện pháp xác thực dữ liệu từ một dịch vụ bên ngoài. Các đối tượng Director là lớp học tập có trường công khai; code ứng dụng cần đóng gói quyền ghi trạng thái nếu nhiều hệ có thể thay đổi chúng.

### 9.6. Những điều mã cố ý chưa làm

Mô hình không xử lý nhiều hơn hai slot, thế giới xoay, phép chiếu phối cảnh, vật thể che khuất, màn chơi nhiều tầng, chuyển hướng đường chia hay hai góc nhìn dùng tỉ lệ khác nhau vì art direction. Nó cũng không có pointer capture, nguồn input thiết bị, UI focus, audio listener, renderer hoặc phân bổ tài nguyên GPU.

Hình tròn bán kính r được kiểm bằng hộp bao trục thẳng. Điều này bảo thủ cho hình tròn trong camera không xoay nhưng không mô tả mọi animation hay phụ kiện. Nếu sprite có nhãn cao hơn r, hãy đổi miền cần giữ trong ảnh thay vì coi assertion là bằng chứng nhãn vẫn hiện.

Tư thế camera được công bố trước khi renderer xác nhận áp dụng. Trong ứng dụng thật, cần phân biệt plan mong muốn, plan adapter đã áp dụng và pose người chơi thực sự nhìn thấy. Thất bại của renderer hoặc layout chưa sẵn sàng phải có một nhánh sự cố, không đổi thành READY chỉ vì hàm số học trả thành công.

## 10. Nối vào engine mà không làm nhân đôi quyền sở hữu

### 10.1. Một pipeline có thể kiểm tra

Một pipeline thực tế nên có các điểm kiểm tra rõ ràng:

1. Mô phỏng hoàn tất một tick và xuất snapshot vị trí, slot, màn, miền bao.
2. Director tính plan từ snapshot đó, không sửa snapshot.
3. Adapter chuẩn bị viewport/camera/HUD theo plan, chưa cho input dùng mapping nửa cũ.
4. Khi các vùng và phép chiếu đã áp dụng, renderer/UI công bố revision trình bày.
5. Input dùng đúng phép biến đổi của ảnh đã trình bày hoặc bị từ chối nếu quá cũ.
6. Ý định thế giới quay lại bộ tương tác, nơi luật gameplay được kiểm tra lại.
7. Nếu bước 3 hoặc 4 thất bại, dùng nhánh sự cố đã định, không tiếp tục với một mapping nửa cũ nửa mới.

Một renderer nhiều frame in flight hoặc một UI xây dựng bất đồng bộ cần ticket/epoch riêng cho lần áp dụng. Callback của lần chia trước không được làm sống lại camera đã bị hủy sau khi người chơi chọn chia cố định kiểu khác.

```mermaid
flowchart TD
  A["Snapshot một thế giới đã xác nhận"] --> B["Kiểm tra roster và đơn vị"]
  B --> C["Tính nhu cầu khung chung"]
  C --> D["Chính sách fixed hoặc hysteresis"]
  D --> E["Tạo viewport theo slot ổn định"]
  E --> F["Giải miền camera hợp lệ"]
  F --> G{"Tất cả view hợp lệ?"}
  G -- "Không" --> H["Sự cố bố cục: không nhận điểm trỏ cũ"]
  G -- "Có" --> I["Adapter áp dụng camera và HUD"]
  I --> J["Công bố revision đã trình bày"]
  J --> K["Input: slot và snapshot phép chiếu"]
  K --> L["Ý định thế giới, gameplay kiểm tra lại"]
  H --> M["Chính sách phục hồi rõ ràng"]
```

Sơ đồ mô tả trách nhiệm, không tuyên bố mã Node.js đã có toàn bộ các bước adapter. Trong mã, bước áp dụng/render được rút gọn; bài yêu cầu bạn nhận ra khoảng trống đó khi tích hợp.

### 10.2. Godot: nhiều view, cùng world

Một cách tổ chức là giữ logic thế giới một nơi và cho các SubViewport dùng world tương ứng. Mỗi view có camera của nó, cùng một cấu hình nội dung chung nhưng có thể có HUD riêng. Cần kiểm tra chính xác World2D/World3D, layer và cấu trúc scene của phiên bản engine đang dùng.

Godot Camera2D đăng ký với viewport gần nhất; một viewport chỉ có một camera hiện hành. Tài liệu cũng phân biệt vị trí node camera với tâm màn hình thực sau smoothing/limits. Vì vậy adapter không được lấy tùy ý global_position làm phép chiếu đã áp dụng. [Godot 4.5: Camera2D](https://docs.godotengine.org/en/4.5/classes/class_camera2d.html).

Quy trình tích hợp có thể gồm:

- Gắn từng camera vào đúng view, không để hai camera giành trạng thái hiện hành của cùng viewport.
- Bảo đảm các góc nhìn thực sự nhìn cùng world nếu thiết kế là một mô phỏng chung.
- Cài viewport/container đúng kích thước trước khi tính aspect và chiếu input.
- Đặt UI riêng trong hệ tọa độ phù hợp, không vô tình cho nhãn thế giới thành HUD cố định hoặc ngược lại.
- Vô hiệu input tự động chuyển tiếp nếu đã có một bộ định tuyến độc quyền, hoặc tích hợp nó vào cùng hợp đồng để tránh xử lý hai lần.
- Đọc lại tâm và phép biến đổi thực nếu engine còn thêm smoothing, drag hoặc offset.

Đừng vừa đặt canvas transform thủ công vừa để Camera2D tự tính transform đó mà không biết hệ nào có quyền cuối cùng. Hai người ghi cùng một giá trị camera là nguồn gây rung khó chẩn đoán.

### 10.3. Unity: camera theo player, không dùng input toàn cục nhầm chỗ

Input System PlayerInput cung cấp liên kết camera của một người chơi cho bố cục chia màn; PlayerInputManager có thể quản lý vùng chia cho các player. Điều đó hỗ trợ thiết lập, không tự cài chính sách giữ slot của bài này hoặc bộ hysteresis riêng. Khi dùng tính năng tự chia và một Director tùy chỉnh, chỉ chọn một bên làm chủ viewport. [Unity Input System 1.14: PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/PlayerInput.html), [PlayerInputManager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/PlayerInputManager.html).

Các việc cần chốt:

- Camera gắn P1 không được nhận vector camera từ action map của P2.
- UI riêng phải được gắn đúng ngữ cảnh input và camera của player.
- Chỉ một hệ gán rect sau cùng; callback join không được âm thầm ghi đè rect của Director mỗi frame.
- Nếu dùng Cinemachine hoặc hệ camera khác, xác định nó tính pose còn Director chỉ tính viewport, hay hệ nào có quyền cuối.
- Xác minh renderer/pipeline hỗ trợ cách ghép camera được chọn; không suy ra từ một ví dụ Camera đơn.
- Kiểm tra input action instance đúng player, không lấy một bản singleton chung rồi coi đó là input riêng.

Unity Camera.rect dùng tọa độ chuẩn hóa với gốc dưới trái. Bài dùng pixel logic gốc trên trái, nên phải đổi cả vị trí lẫn kích thước:

    normalizedX = viewportX / outputWidth
    normalizedY = 1 − (viewportY + viewportHeight)/outputHeight
    normalizedW = viewportWidth / outputWidth
    normalizedH = viewportHeight / outputHeight

Nếu vùng nội dung có offset hoặc cửa sổ có letterbox, trừ đúng offset trước và chuẩn hóa theo đúng miền mà API yêu cầu. Không dùng outputHeight−viewportY mà quên viewportHeight. [Unity 6000.0: Camera.rect](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/camera/rect).

### 10.4. Audio listener không tự nhân đôi theo camera

Hai người ở hai vùng khác nhau có thể cần chính sách nghe riêng hoặc một mix dùng chung. Không mặc định thêm một listener cho mỗi camera rồi để engine tự giải thích. Audio trong nhiều góc nhìn có thể khác với hình ảnh: tiếng sự kiện chung, chỉ dẫn riêng và mức âm lượng cần được thiết kế theo trò chơi.

Bài này không lựa chọn hay kiểm thử một backend âm thanh. Điểm cần nhớ là tạo camera thứ hai không tự trao quyền tạo lại toàn bộ hệ thống nghe, mô phỏng hoặc giao dịch thế giới.

## 11. Khi khung không đủ tốt: sửa hợp đồng, không che triệu chứng

### 11.1. Điểm bắt đầu và điểm quay lại

Một spawn point có thể hợp lệ về collider nhưng không hợp lệ cho camera. Với một camera trực giao có lề, nhân vật cần cách mép thế giới một khoảng để vẫn có không gian phía ngoài trong ảnh.

Trong bài, nhân vật một mình ở x = 12, r = 12 chạm sát mép trái thế giới. Với H = 110 và aspect 16/9, tâm camera phải cách mép trái ít nhất khoảng 195,56 đơn vị để không thấy ngoài thế giới. Nhưng để mép trái của nhân vật nằm trong lề 10%, tâm phải không quá khoảng 156,44. Hai khoảng không giao nhau.

Các sửa có ý nghĩa khác nhau:

- Dời spawn vào trong một vùng đã kiểm tra.
- Cho phép nền ngoài thế giới, không cho phép gameplay đi ra ngoài.
- Dùng cảnh giới thiệu/phòng nhỏ với camera riêng.
- Bỏ hoặc giảm lề ở đúng cạnh đó theo một quy tắc được công bố.
- Đổi H hoặc bố cục sau khi xác minh ảnh và thông tin vẫn dùng được.

Không sửa bằng cách gán cx = 12 rồi kết luận camera “đã theo nhân vật”. Khi đó một phần khung đã ra ngoài thế giới và điều kiện cũ không còn được thỏa.

### 11.2. Mất kết nối không phải leave mặc định

Camera nên lấy danh sách nhân vật cần trình bày từ trạng thái phiên, không trực tiếp từ danh sách tay cầm đang kết nối. Nếu P2 tạm mất tay cầm nhưng slot được giữ, việc bỏ P2 khỏi hộp bao rồi gộp màn có thể làm người chơi khó tìm lại mình.

Ngược lại, nếu P2 rời phiên có xác nhận, việc tiếp tục đóng khung một nhân vật đã được loại bỏ cũng sai. Bài toán thuộc vòng đời slot. Director chỉ nên nhận quyết định có danh tính từ hệ phiên.

Khi roster thay đổi thật, reset bộ đếm chuyển, vô hiệu input có mapping cũ và chọn chính sách camera ngay theo roster mới. Không dùng một khoảng trễ nhiều giây chỉ để che sự không chắc chắn về ai còn trong phiên.

### 11.3. Không tước quyền di chuyển để sửa camera ngầm

Một số trò chơi chủ đích có dây nối, vùng hợp tác hoặc cổng yêu cầu cả nhóm. Đó là luật gameplay và cần tín hiệu trước, xử lý va chạm rõ ràng, cách phục hồi và lựa chọn phù hợp với màn.

Director không được bí mật clamp vị trí nhân vật vì camera không chứa nổi. Nếu kiểm thử chỉ nhìn thấy mọi nhân vật luôn trong ảnh nhưng người chơi bị kéo ngược vô cớ, bạn đã chuyển lỗi từ trình bày sang điều khiển.

### 11.4. Một thế giới nhưng nhiều thông tin riêng

Chia màn không bảo đảm giữ bí mật. Hai người ngồi cạnh nhau có thể nhìn vùng của nhau. Nếu chế độ đối kháng cần thông tin ẩn, hãy cân nhắc lại loại trò chơi hoặc chấp nhận tính chất cục bộ. Không mô tả riêng viewport như một hàng rào bảo mật.

Tương tự, vùng nhìn riêng không buộc mọi sự kiện đều riêng. Kết quả chung, tạm dừng toàn phiên hoặc thay đổi cấu hình có thể cần một lớp thông tin chung. Quan trọng là người chơi hiểu phạm vi, không phải chia mọi thứ máy móc thành hai bản.

## 12. Hiệu năng, chuyển động và bằng chứng cần thu trong bản build

### 12.1. Hai camera không tương đương gấp đôi số pixel

Với cửa sổ 1280×720:

    Toàn vùng: 1280 × 720 = 921.600 pixel
    Hai nửa: 2 × 636 × 720 = 915.840 pixel
    Vách ngăn: 8 × 720 = 5.760 pixel

Tổng diện tích hai nửa gần bằng toàn màn, không bằng hai lần. Tuy nhiên, CPU culling, chuẩn bị lệnh vẽ, hiệu ứng riêng từng camera, ánh sáng/bóng, texture trung gian và UI có thể lặp công việc. Hai camera nhìn các khu khác nhau cũng có thể làm tổng tập đối tượng cần vẽ tăng.

Vì vậy không thể suy ra frame time chỉ từ tổng diện tích. Cũng không thể dùng số phép tính Node.js để tuyên bố chi phí GPU của split-screen.

Nếu giảm mỗi chiều render nội bộ xuống 75%, số pixel của hai nửa là:

    915.840 × 0,75² = 515.160 pixel

Đây là số học độ phân giải, không phải dự báo mức tăng tốc. Chữ, đường viền và chi tiết cần được kiểm tra ở đầu ra thực. Giảm render scale của thế giới không nhất thiết phải giảm độ nét HUD nếu pipeline tách được chúng, nhưng cấu hình cụ thể phụ thuộc engine.

### 12.2. Chọn đúng phép so sánh

Một thử nghiệm trong engine nên cố định:

- Cùng build, máy và cấu hình đồ họa.
- Cùng world snapshot, số NPC và hoạt động mô phỏng.
- Cùng độ phân giải đầu ra và cùng chính sách render scale.
- Cùng thời gian làm nóng và cùng tuyến camera có thể lặp.
- Kịch bản gần nhau, tách xa và thay đổi chế độ được phân biệt.
- Dữ liệu CPU/GPU/frame pacing được ghi theo công cụ thực, không trộn với số mẫu giả.

Theo dõi cả các đỉnh khi tạo/hủy camera, render texture hoặc HUD. Có thể pool tài nguyên hoặc chuẩn bị trước, nhưng không đổi thành “luôn có hai camera chạy mọi hiệu ứng” mà không đo chi phí.

### 12.3. Kiểm tra giảm chuyển động theo hành vi, không theo nhãn

Một tùy chọn ghi “giảm chuyển động” nhưng vẫn liên tục thay tỉ lệ ảnh có thể không đạt mục tiêu của người dùng. Hãy cho phép chọn bố cục ổn định, tắt rung phụ và kiểm soát kiểu chuyển nếu phù hợp.

Mô hình không xuất rung hay flash. Nó chỉ chọn plan. Khi đánh giá thực tế, không cố tình tăng hiệu ứng đến mức gây khó chịu để “tìm giới hạn”. Cho người tham gia quyền dừng, thay tùy chọn và bỏ qua một kịch bản. Dữ kiện thoải mái hoặc không thoải mái là phản hồi của ca kiểm tra cụ thể, không phải một chẩn đoán.

Một chế độ cố định cũng không tự giải quyết chuyển động do nhân vật chạy hoặc game có nhiều hiệu ứng. Cần xem toàn bộ nội dung đang dựng và giữ ranh giới giữa tùy chọn thiết kế, thử nghiệm với người dùng và chứng nhận.

### 12.4. Ma trận bản build tối thiểu

| Chiều kiểm tra | Ca cụ thể | Bằng chứng cần nhìn hoặc đo |
|---|---|---|
| Bố cục | Toàn màn, trái/phải, trên/dưới | Tỉ lệ nhân vật đúng, không kéo dãn |
| Kích thước | Hẹp, thấp, đổi kích thước khi đang thao tác | HUD không chồng, cảnh báo nhỏ rõ ràng |
| Vị trí | Gần nhau, xa nhau, sát biên, phòng nhỏ | Không bỏ mất người chơi hoặc sai hướng |
| Vòng đời | P2 mất tay cầm, reconnect, leave thật | Slot và góc nhìn theo đúng chính sách |
| Input | Click ở mép, trong vách ngăn, sau resize | Không tác động nhầm view/đối tượng |
| Chuyển chế độ | Dao động quanh ngưỡng | Không nhấp qua lại không chủ đích |
| Giảm chuyển động | Bố cục cố định và không rung phụ | Lựa chọn được áp dụng và giữ qua tải lại phù hợp |
| Hiệu năng | Cùng snapshot một và hai góc nhìn | Frame time CPU/GPU thực, gồm lúc chuyển |
| Thông tin | Màu xám, tắt âm, chữ phóng lớn | Người chơi vẫn nhận biết vùng và hành động cần thiết trong phạm vi đã thử |
| Thử nghiệm thực | Nhiệm vụ có tiêu chí, tham gia tự nguyện | Quan sát có ngữ cảnh, không suy rộng thành bảo đảm phổ quát |

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Sửa theo hợp đồng |
|---|---|---|
| Hai nhân vật đều hiện nhưng nhỏ đến khó thấy | H tối đa không tồn tại hoặc quá lớn | Đặt ngân sách kích thước, chia sớm hơn hoặc đổi hoạt động |
| P1/P2 đổi nửa khi đi ngang qua nhau | Mapping theo tọa độ hoặc thứ tự mảng | Gắn viewport vào slot ID ổn định |
| Ảnh bị ép mỏng sau khi chia | Dùng aspect toàn cửa sổ | Tính aspect của từng viewport; không kéo texture sai tỉ lệ |
| Click bên phải tác động cây bên trái | Quên trừ offset viewport | Chuẩn hóa trong đúng rect rồi dùng camera của rect đó |
| Đường biên tác động hai view | Hai hit-test cùng nhận mép phải | Dùng khoảng nửa mở và vách ngăn không có owner |
| Chia/gộp liên tục | Một ngưỡng duy nhất hoặc không reset counter | Ngưỡng vào/ra khác nhau và dwell liên tiếp |
| Pause làm tự gộp màn | Tăng counter theo render frame | Bộ đếm thuộc clock đã định; không catch-up sau pause |
| Nhân vật sát mép mất lề dù clamp | Giao miền tâm an toàn và world rỗng | Chọn rõ nền ngoài màn, spawn khác hoặc ngoại lệ lề |
| Camera rung dù công thức smoothing đúng | Hai hệ cùng ghi transform | Chọn một owner cuối, đọc lại transform thực |
| Layout mới nhưng click cũ vẫn chạy | Đóng dấu revision lúc dequeue | Chụp bối cảnh lúc nhận input, reject hoặc dùng snapshot được phép |
| P2 ngắt tay cầm làm P1 bị đổi khung | Camera dùng danh sách thiết bị trực tiếp | Dùng roster phiên đã xác nhận và chính sách giữ slot |
| Hai góc nhìn làm cây lớn nhanh gấp đôi | Logic mô phỏng nằm trong script camera/view | Chỉ tick world một lần, view chỉ đọc snapshot |
| Chia cố định vẫn tự chuyển | Auto manager và custom Director cùng hoạt động | Một bên sở hữu viewport; kiểm tra thứ tự callback |
| Hệ thống báo READY nhưng UI còn kích thước cũ | Gộp plan mong muốn với applied plan | Có acknowledgement/revision trình bày rõ |
| Tắt hiệu ứng không làm bớt khó theo dõi | Chỉ giảm easing, vẫn đổi layout/zoom liên tục | Cung cấp bố cục ổn định và thử với nhiệm vụ thực |
| GPU chậm dù tổng pixel gần bằng nhau | Công việc theo camera bị lặp | Đo đúng pass/tài nguyên, không suy từ diện tích |
| Không tìm thấy lỗi trong test số nhưng người chơi lạc | Hộp bao không mô tả nhận biết và chú ý | Quan sát bản build, sửa tín hiệu và mục tiêu; không chỉ sửa toán |

Trong mỗi báo cáo lỗi, ghi scene, tick, roster, layout revision, pose revision, kích thước hiển thị, kích thước render nội bộ và lựa chọn camera. Một ảnh chụp không có các thông tin này thường không đủ phân biệt lỗi tọa độ, lỗi slot hay lỗi nội dung.

## Bài thực hành

Mỗi bài có dữ kiện riêng. Không mang bộ đếm hoặc vị trí cuối bài trước sang bài sau trừ khi đề yêu cầu. Trình bày phép tính, kết quả và giới hạn kết luận; đừng chỉ nêu một con số.

### Bài 1 — Chia trên/dưới và đổi gốc tọa độ

Vùng nội dung có x = 16, y = 24, rộng 960, cao 640 pixel logic. Vách ngăn 8 pixel. P1 ở trên, P2 ở dưới.

1. Tính rect của hai viewport.
2. Điểm (496, 506) thuộc vùng nào?
3. Điểm có x = 976, y = 506 có thuộc vùng P2 theo quy tắc nửa mở không?
4. Đổi vùng P2 thành rect chuẩn hóa gốc dưới trái của **toàn output 1000×700**, không phải chuẩn hóa riêng theo vùng nội dung.

### Bài 2 — Nhu cầu khung chung và nhánh khẩn cấp

Dùng root 1280×720, lề m = 0,10, H nhỏ nhất 110, H lớn nhất 260. Hai nhân vật cùng y = 600, bán kính 12, đối xứng quanh x = 1000. Thế giới vẫn đủ lớn như ví dụ.

1. Tính H cần khi khoảng cách hai tâm là 400.
2. Tính H cần khi khoảng cách hai tâm là 900.
3. Nếu đang ở shared, auto xử lý hai ca khác nhau thế nào?
4. Vì sao không thể kết luận ca thứ hai có cảm giác khó chịu hay không chỉ từ phép tính?

### Bài 3 — Bộ đếm liên tiếp, không phải tổng số lần

Bắt đầu shared, wide = 2. Khung chung vẫn hợp lệ ở mọi hàng. Theo thứ tự, H cần của các tick mới là:

    219, 220, 221, 220

1. Sau từng tick, ghi mode và wide.
2. Khi vừa sang split, cho năm tick liên tiếp có H cần = 160. Khi nào gộp?
3. Nếu chỉ nhận bốn tick gần rồi pause trong 120 render frame, có gộp không?
4. Nếu tick gần thứ năm có H cần = 161 thay vì 160, bộ đếm close còn bao nhiêu?

### Bài 4 — Đổi điểm và giữ đúng người

Một plan READY đang chia trái/phải như ví dụ. View P2 là (664, 30, 636, 720), camera có cx = 1300, cy = 600, H = 110, aspect = 636/720.

1. Điểm màn hình (1090, 462) tương ứng điểm thế giới nào?
2. Sự kiện gắn slot P1 ở chính điểm đó có được route không?
3. Điểm (660, 390) có thuộc viewport nào không?
4. Sự kiện có scene/layout đúng nhưng poseRevision cũ bị xử lý thế nào trong mã?
5. Một adapter giữ snapshot render có thể chọn cách khác không, và còn phải kiểm tra gì?

### Bài 5 — Spawn hợp lệ cho mô phỏng nhưng không cho khung

Một nhân vật ở (12, 600), r = 12. Thế giới bắt đầu ở x = 0, root 1280×720, H = 110, m = 0,10.

1. Tính cận dưới của cx từ điều kiện không thấy ngoài thế giới.
2. Tính cận trên của cx từ điều kiện mép trái nhân vật nằm trong lề.
3. Có giao hợp lệ không?
4. Nêu hai sửa có chủ đích. Vì sao không được tự thay vị trí nhân vật trong Director?
5. Nếu giữ H và margin, tâm nhân vật phải cách mép trái ít nhất bao nhiêu để riêng ràng buộc trái có thể thỏa? Không coi điều đó là bằng chứng các cạnh khác cũng thỏa.

### Bài 6 — Ngân sách ảnh không phải dự báo frame time

Output 1280×720, chia trái/phải với vách ngăn 8. Không có letterbox.

1. Tính tổng số pixel hiển thị của hai viewport và vách ngăn.
2. Nếu giảm cả hai chiều render nội bộ xuống 75%, tổng số pixel dựng của hai view là bao nhiêu?
3. Tại sao không thể kết luận nhanh hơn theo đúng tỉ lệ đó?
4. Đề xuất một so sánh trong engine giữ nguyên world snapshot và ít nhất bốn điều kiện khác.
5. Nêu một kiểm tra chữ/HUD cần thực hiện sau khi đổi render scale.

<details>
<summary>Đáp án và lập luận để tự đối chiếu</summary>

**Bài 1.** Mỗi vùng cao (640−8)/2 = 316. P1 = (16, 24, 960, 316); P2 = (16, 348, 960, 316). Điểm (496, 506) là tâm P2. x = 976 đúng bằng cạnh phải 16+960 nên bị loại. Rect chuẩn hóa P2 theo output 1000×700 là x = 0,016; y = 1−(348+316)/700 = 36/700 ≈ 0,05142857; w = 0,96; h = 316/700 ≈ 0,45142857. Không dùng 640 làm mẫu số ở bước API này.

**Bài 2.** Bx lần lượt 424 và 924. H cần = max(110, 24/1,6, Bx/(2×16/9×0,8)). Kết quả 149,0625 và 324,84375. Ca 400 có khung chung hợp lệ và không tăng wide vì dưới 220; nếu đang split thì có thể tích lũy close vì không vượt 160. Ca 900 vượt H tối đa nên auto chia ngay, không chờ ba tick. Mô hình chưa dựng ảnh, chưa có tốc độ zoom/chuyển và chưa quan sát người chơi, nên không có bằng chứng về cảm giác.

**Bài 3.** H = 219 đặt wide về 0, vẫn shared. H = 220 cho wide 1; 221 cho wide 2; 220 cho chuyển split và wide về 0. Sau đó năm tick H = 160 cho close 1, 2, 3, 4 rồi gộp shared, close về 0. Pause không tạo tick mới nên bốn tick cộng 120 render frame vẫn split, close 4. Nếu tick thứ năm là 161, điều kiện merge không đúng nên close về 0; không giữ “còn thiếu một tick”.

**Bài 4.** Tâm viewport P2 là (982, 390), độ lệch (108, 72). Mỗi pixel tương ứng 220/720 = 11/36 đơn vị. Điểm thế giới = (1300+33, 600+22) = (1333, 622). Slot P1 bị từ chối vì không thuộc owners của view P2. x = 660 nằm trong vách ngăn [656, 664), nên không route. Mã từ chối pose cũ. Adapter khác có thể dùng snapshot render đã chụp đúng lúc tiếp nhận input với lịch sử có giới hạn; phải kiểm tra scene/layout/slot, thời hạn, pointer capture và cuối cùng gameplay xác thực ý định thế giới. Không gắn revision mới giả cho một sự kiện cũ.

**Bài 5.** Nửa chiều rộng aH = (16/9)×110 = 195,5555556. Để không thấy ngoài trái: cx ≥ 195,5555556. Mép trái nhân vật là 0, nửa vùng an toàn ngang = 0,8×195,5555556 = 156,4444444, nên cx ≤ 156,4444444. Không có giao. Có thể dời spawn khi thiết kế màn, hoặc cho renderer thấy nền ngoài thế giới theo một hợp đồng mới; cũng có thể có ngoại lệ lề rõ ràng. Director không có quyền thay vị trí gameplay ngầm. Riêng ràng buộc trái yêu cầu x−r ≥ 2m×aH, nên x ≥ 12+39,1111111 = 51,1111111. Đây chỉ là điều kiện một cạnh trong mô hình ở H đã cho.

**Bài 6.** Hai viewport có 915.840 pixel, vách ngăn 5.760, tổng 921.600. Giảm mỗi chiều xuống 0,75 cho 915.840×0,5625 = 515.160 pixel nội bộ. CPU, culling, pass theo camera, băng thông và tài nguyên trung gian không nhất thiết tỉ lệ theo pixel. So sánh có thể giữ cùng build, máy, snapshot, đầu ra, tùy chọn đồ họa, tuyến camera, thời gian làm nóng và quy trình thu frame time, rồi thay đúng mode/scale cần khảo sát. Kiểm tra chữ tiếng Việt, viền mảnh, HUD riêng/global ở kích thước hiển thị thật; nếu HUD dựng riêng, xác minh nó thực sự không bị giảm mẫu cùng world.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai camera nhìn cùng world không được tick world hai lần?
2. H cần bằng 250 có đủ để kết luận khung chung hợp lệ không?
3. Hai ngưỡng 160/220 giải quyết vấn đề nào khác với bộ đếm 3/5 tick?
4. Vì sao một viewport hợp lệ không tự xác nhận con chuột thuộc P1 hay P2?
5. Khi đổi layout, có được giữ tọa độ click nhưng thay layout revision bằng revision hiện tại không?
6. Vì sao giảm hệ số easing chưa chắc là một tùy chọn giảm chuyển động có ích?
7. Một plan BLOCKED có trao quyền kéo nhân vật lại gần bạn cùng chơi không?
8. Điều gì còn thiếu sau khi toàn bộ kiểm thử Node.js vượt qua?

<details>
<summary>Gợi ý trả lời</summary>

1. World có thẩm quyền riêng; camera chỉ là phép chiếu. Tick theo số view làm tăng tốc mô phỏng, nhân đôi giao dịch và sai tài nguyên.
2. Chưa. Phải xét cap do world, giao miền tâm an toàn, diện tích viewport, miền bao thật và cuối cùng các yếu tố quan sát ngoài toán.
3. Khoảng ngưỡng giữ chế độ ở một dải trạng thái; dwell loại dao động ngắn theo thời gian. Một bộ không thay hoàn toàn bộ kia.
4. Tọa độ cho biết vùng ảnh; danh tính người thao tác phải đến từ input routing hoặc một chính sách con trỏ dùng chung rõ ràng.
5. Không. Nó tạo một bối cảnh giả và có thể biến cùng pixel thành một điểm thế giới khác. Dùng snapshot được phép hoặc từ chối.
6. Camera vẫn có thể zoom, gộp/chia hoặc đổi vị trí bất ngờ. Cần xem chính sách hành vi và lựa chọn ổn định, không chỉ tham số.
7. Không. Cần một luật gameplay được công bố và sở hữu bởi hệ gameplay; Director chỉ báo không thỏa hợp đồng trình bày.
8. Tích hợp engine, phép biến đổi thực, callback input, camera/HUD đã áp dụng, hiệu năng, nội dung thật, thiết bị và quan sát người chơi trong phạm vi thử nghiệm.

</details>

## Checklist nghiệm thu

- [ ] Có đúng một mô phỏng thế giới, không tick theo số camera.
- [ ] P1/P2 được gắn vào view bằng slot ID ổn định.
- [ ] Mỗi viewport tính aspect và UI từ kích thước thực của nó.
- [ ] Có lề, giới hạn H và chính sách rõ khi không thể đóng khung.
- [ ] Điểm bắt đầu, hồi phục và phòng nhỏ có ca kiểm tra camera.
- [ ] Auto dùng ngưỡng vào/ra khác nhau và một clock được định nghĩa.
- [ ] Pause, resize, đổi scene/roster không tạo catch-up hoặc click sai.
- [ ] Chỉ một hệ sở hữu viewport và một hệ sở hữu pose cuối cùng.
- [ ] Input giữ slot và snapshot phép chiếu, không chỉ điểm pixel.
- [ ] Bố cục cố định/giảm chuyển động có thể được chọn và giữ đúng.
- [ ] Kiểm thử số, engine, hiệu năng và người dùng được báo tách biệt.
- [ ] Không gọi kết quả này là chứng nhận khả năng tiếp cận.

## Tài liệu tham khảo

Các liên kết sau là tài liệu chính thức đã được đối chiếu khi biên soạn. Ví dụ nhà kính, ngưỡng 160/220, bộ đếm 3/5 tick, công thức điều phối, mã và bài tập là phần tự xây dựng của bài, không phải demo sao chép hay kết quả đo của các engine. Khóa phiên bản dự án khi triển khai; hành vi package và đường dẫn trực tuyến có thể thay đổi.

1. [Godot 4.5 — Camera2D](https://docs.godotengine.org/en/4.5/classes/class_camera2d.html): điểm tích hợp camera, viewport, drag/smoothing và khác biệt giữa node position với tâm màn hình thực.
2. [Godot 4.5 — Using Viewports](https://docs.godotengine.org/en/4.5/tutorials/rendering/viewports.html): các bề mặt dựng riêng và luồng input theo viewport.
3. [Godot 4.5 — SubViewportContainer](https://docs.godotengine.org/en/4.5/classes/class_subviewportcontainer.html): stretch, kích thước và việc giảm độ phân giải nội bộ mà không đổi diện tích hiển thị.
4. [Godot 4.5 — Multiple resolutions](https://docs.godotengine.org/en/4.5/tutorials/rendering/multiple_resolutions.html): cấu hình độ phân giải thiết kế, scale và xử lý nhiều tỉ lệ; không coi một độ phân giải cố định là toàn bộ chính sách UI.
5. [Unity Input System 1.14 — PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/PlayerInput.html): input theo player, camera liên kết và trách nhiệm action map riêng.
6. [Unity Input System 1.14 — PlayerInputManager](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/PlayerInputManager.html): quản lý player và bố cục split-screen có sẵn; cần tránh xung đột với Director tùy chỉnh.
7. [Unity 6000.0 — Camera.rect](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/camera/rect): rect chuẩn hóa gốc dưới trái; đối chiếu chính xác khi chuyển từ tọa độ cửa sổ gốc trên trái.
