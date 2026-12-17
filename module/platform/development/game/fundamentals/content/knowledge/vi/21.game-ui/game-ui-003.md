# Bố cục thích ứng, điểm neo và vùng an toàn màn hình

> **Trọng tâm bài học:** Tính bố cục thích ứng từ một hợp đồng đơn vị, điểm neo và vùng an toàn có thể kiểm chứng khi cửa sổ, chữ hoặc dữ liệu đổi. **Nguyên tắc cốt lõi:** Giao các vùng trong cùng hệ tọa độ, đo nội dung sau khi chọn bề rộng, rồi chốt một bản bố cục chung cho vẽ, focus và nhận đầu vào; thiếu diện tích thì đổi cấu trúc hoặc trả kết quả không khả thi, không thu nhỏ chữ vô hạn.

## Mục tiêu học tập

Sau khi hoàn thành bài, người học có thể:

- Phân biệt pixel của cửa sổ ứng dụng, đơn vị bố cục, điểm neo chuẩn hóa và khoảng đệm.
- Tính một hình chữ nhật an toàn trong hệ tọa độ của viewport, kể cả viewport có dịch chuyển và có scale.
- Giải thích vì sao neo về cạnh phải khác với đặt một tọa độ tuyệt đối, và vì sao điểm neo không tự giải quyết mọi trường hợp thiếu chỗ.
- Chọn giữa đổi kích thước, đổi số cột, chuyển nút thành hàng dọc và cuộn một chiều, thay vì thu nhỏ mọi thứ vô hạn.
- Giữ đường vẽ, vùng cắt và vùng nhận đầu vào cùng sử dụng một bản bố cục đã chốt.
- Thiết kế kiểm thử số học và kiểm thử trên thiết bị thật mà không nhầm hai loại bằng chứng.

Một nút nằm đúng ở độ phân giải thiết kế chưa chắc nằm đúng trên màn hình của người chơi. Nó có thể bị phần khuyết che mất, ra ngoài cửa sổ khi đổi tỉ lệ, đè lên phụ đề khi tăng cỡ chữ, hoặc được vẽ ở một nơi nhưng nhận nhấn ở nơi khác. Bài này xây dựng một hợp đồng hình học để nhận ra và sửa từng nhóm lỗi ấy.

Ngữ cảnh xuyên suốt là màn hình chọn hạt giống của một trò chơi nhà kính. Không có giả định người học đã dùng một engine cụ thể. Các phép tính và chương trình tự chứa ở dưới dùng để kiểm tra bố cục, không giả làm hệ thống dựng chữ hay trình kiểm thử giao diện thật.

## 1. Bối cảnh và kiến thức cần có

Cần biết tọa độ hình chữ nhật, tỉ lệ, hàm thuần và JavaScript cơ bản. Để chạy ví dụ chỉ cần Node.js hỗ trợ cú pháp hiện đại; không có gói phụ thuộc và không cần tải tài nguyên. Khi áp dụng vào engine, cần hiểu thêm vòng đời layout, cách đo chữ và hệ tọa độ đầu vào của chính engine đó.

Một quyết định không thuộc bài này là góc nhìn của camera thế giới. Khung hình gameplay, vùng hiển thị giao diện và vùng an toàn có thể liên quan nhưng không phải một đối tượng duy nhất.

## 2. Bài toán nhà kính và tiêu chí quan sát

Màn hình gồm tiêu đề, sáu thẻ hạt giống và hai nút Quay lại/Áp dụng. Mọi thẻ có định danh ổn định; số lượng trong kho do trạng thái trò chơi quyết định, không do layout tự thay đổi.

Yêu cầu thiết kế của ví dụ:

1. Nền trang trí có thể phủ toàn cửa sổ; nội dung quan trọng và nút thao tác phải nằm trong vùng đã chọn là an toàn.
2. Tiêu đề và hai nút không cuộn cùng danh sách.
3. Hai cột chỉ xuất hiện khi mỗi cột có đủ bề rộng theo ngưỡng minh họa.
4. Khi chữ lớn hoặc màn hình hẹp, chuyển thành một cột; khi hai nút không thể đứng cạnh nhau, chuyển thành hai hàng.
5. Nội dung dài được cuộn dọc trong phần thân; không tự ý giảm lựa chọn cỡ chữ để vừa màn hình.
6. Một cấu hình quá nhỏ phải có kết quả không khả thi rõ ràng, không được báo thành công với hình chữ nhật âm hoặc nút nằm ngoài màn hình.
7. Sau resize, đầu vào gắn với bản bố cục cũ không được kích hoạt thẻ theo các tọa độ đã lỗi thời.

Các số 16, 12, 44, 132, 280 và 960 trong mô hình là **quy tắc của bài thực hành**, không phải tiêu chuẩn kích thước áp dụng cho mọi nền tảng. Chúng giúp tạo ra kết quả tính được và ca kiểm thử có thể lặp lại. Để chọn kích thước sử dụng thực tế còn phải xem mật độ hiển thị, khoảng cách nhìn, thiết bị nhập và người chơi.

Hai bộ dữ kiện chính:

| Thuộc tính | Cửa sổ ngang | Cửa sổ dọc, chữ lớn |
|---|---:|---:|
| Cửa sổ ứng dụng | 1920 × 1080 px | 390 × 844 px |
| Viewport UI trong cửa sổ | Toàn cửa sổ | Toàn cửa sổ |
| Hình chữ nhật an toàn, gốc trên-trái | x=60, y=30, w=1800, h=1020 px | x=0, y=34, w=390, h=776 px |
| Pixel trên một đơn vị UI | 1,5 | 1 |
| Hệ số chữ trong fixture | 1 | 2 |
| Số thẻ | 6 | 6 |

Đầu ra cần xem không phải chỉ là ảnh đẹp. Người học cần trả lời: vùng an toàn nằm ở đâu trong đơn vị UI; còn bao nhiêu chỗ cho phần thân; có bao nhiêu cột; hai nút đứng ngang hay dọc; nội dung có cần cuộn không; có đi tới được thẻ cuối mà vẫn giữ nút Quay lại hay không?

Trong chương trình, kết quả ngang có thân cao 500 đơn vị UI và không phải cuộn. Kết quả dọc có thân cao 408, nội dung cao 1644, nên khoảng cuộn hợp lệ là từ 0 đến 1236. Việc các con số này đúng chưa chứng minh dấu tiếng Việt được dựng đúng hoặc người chơi chạm nút dễ dàng.

## 3. Gọi tên từng đơn vị trước khi tính

### 3.1. Không có một loại “pixel” duy nhất

Một ứng dụng có thể đồng thời có kích thước vùng client của cửa sổ, kích thước render target, độ phân giải động của cảnh 3D, hệ tọa độ logical của UI và mật độ màn hình. Đừng truyền một con số giữa các lớp chỉ vì các API đều dùng từ “screen”.

Trong bài này dùng ba không gian:

| Không gian | Ký hiệu | Đơn vị | Gốc tọa độ |
|---|---|---|---|
| Cửa sổ ứng dụng | W | px cửa sổ theo hợp đồng adapter | Trên-trái vùng client |
| Viewport UI | V, được mô tả trong W | px cùng loại với W | Vị trí V.x, V.y trong W |
| Bố cục | U | đơn vị UI | Trên-trái của V |

Từ “px cửa sổ” ở đây không cam kết là pixel vật lý của panel. Adapter phải chọn đúng đơn vị mà kích thước cửa sổ, safe rectangle và sự kiện con trỏ có thể quy về. Nếu framework đã cung cấp logical points hoặc CSS pixels, hãy chuyển về một quy ước nhất quán; đừng tự nhân device pixel ratio thêm lần nữa.

Trong một trò chơi web, tọa độ sự kiện và kích thước CSS có thể cùng dùng CSS pixels trong khi bộ đệm canvas dùng số pixel khác. Trong engine native, window size và render buffer cũng có thể khác khi bật độ phân giải động. Đó là lý do phải ghi rõ hợp đồng adapter, không đoán từ ảnh chụp màn hình.

### 3.2. Scale là phép ánh xạ, không phải độ đọc được

Gọi s là số pixel cửa sổ trên một đơn vị UI, s > 0. Nếu vị trí bố cục là (u, v), vị trí trong cửa sổ là:

- xW = V.x + s × u.
- yW = V.y + s × v.

Chiều rộng 100 đơn vị UI thành 150 px khi s=1,5. Không thể từ đó suy ra kích thước nhìn thấy theo milimét hoặc khả năng đọc ở ghế sofa.

Chiều ngược lại dùng cho đầu vào:

- u = (xW − V.x) / s.
- v = (yW − V.y) / s.

Một lỗi phổ biến là dùng xW/s mà bỏ V.x. Lỗi này bị che khuất khi viewport ở (0,0), rồi xuất hiện khi có letterbox, chia màn hình hoặc một vùng chơi lồng trong cửa sổ.

Ví dụ V.x=240, s=1,5. Điểm UI u=100 nằm ở xW=390. Đổi ngược phải ra (390−240)/1,5=100; phép 390/1,5=260 là sai.

### 3.3. Neo, offset, inset và pivot không thay thế nhau

- **Anchor:** vị trí tỉ lệ trên cạnh của hình chữ nhật cha, thường nằm từ 0 đến 1.
- **Offset:** khoảng cách có dấu từ vị trí anchor tới cạnh con, theo đơn vị bố cục đang dùng.
- **Inset:** phần chừa vào bên trong một vùng. OS inset và khoảng đệm thiết kế có nguồn gốc khác nhau.
- **Pivot:** điểm dùng làm mốc cho một số thao tác đặt vị trí, xoay hoặc scale trong hệ thống cụ thể. Nó không tự biến một nút thành phần tử có khả năng reflow.
- **Minimum size:** lượng chỗ nội dung hoặc thao tác cần. Nó có thể xung đột với các cạnh được neo.
- **Clip rectangle:** vùng cho phép vẽ hoặc nhận đầu vào của nội dung cuộn. Nó không được suy ra chỉ từ kích thước texture.

Nên đặt tên chứa đơn vị như safePx, rootUi, scrollUi, textScale thay cho biến margin dùng cho cả bốn loại giá trị.

## 4. Chuyển vùng an toàn về đúng viewport

### 4.1. Giao hai hình chữ nhật trước, đổi đơn vị sau

Giả sử S là vùng an toàn được adapter trả về trong W. V là viewport UI cũng trong W. Vùng có thể dùng trong pixel cửa sổ là:

**I = S ∩ V.**

Sau đó đổi I sang U:

- root.x = (I.x − V.x)/s.
- root.y = (I.y − V.y)/s.
- root.w = I.w/s.
- root.h = I.h/s.

Nếu không có phần giao có diện tích dương, hệ thống không có vùng an toàn hợp lệ cho màn hình này. Không “sửa” bằng cách lấy giá trị tuyệt đối của chiều rộng âm.

Với dữ kiện ngang, I=(60,30,1800,1020), s=1,5, V=(0,0,1920,1080). Suy ra root=(40,20,1200,680). Khoảng đệm thiết kế 16 đơn vị được áp dụng **sau đó**, tạo vùng (56,36,1168,648).

Nền full-bleed vẫn có thể dùng toàn viewport. Thao tác giao hình chữ nhật ở đây dành cho phần UI cần tránh khu vực không sử dụng được, không phải bắt buộc co cả cảnh gameplay vào đúng hình chữ nhật đó.

### 4.2. Không trừ cùng một inset hai lần

Giả sử hệ điều hành hoặc cấu hình engine đã giới hạn viewport UI đúng bằng S. Khi đó I=V và root bắt đầu từ (0,0). Nếu tiếp tục cộng lại lề notch của màn hình vật lý, giao diện sẽ bị đẩy sâu vào trong thêm lần nữa.

Quy tắc “giao trong cùng không gian rồi đổi sang local” có tính chất hữu ích: S ∩ S = S. Việc cộng một inset vào mọi node con thì không có tính chất đó.

Khi điều tra một lề quá dày, hãy in cả window rectangle, viewport rectangle, safe rectangle và kết quả local, thay vì giảm số margin cho đến khi ảnh trông vừa mắt.

### 4.3. Đổi gốc dưới-trái phải đổi cả chiều cao

Một API có thể trả hình chữ nhật an toàn với gốc dưới-trái. Nếu chiều cao cửa sổ là H và hình chữ nhật dưới-trái có yB, h, thì:

**yTop = H − (yB + h).**

Không chỉ dùng H−yB: giá trị ấy là vị trí cạnh trên trong một phép diễn giải không phù hợp, không phải tọa độ trên-trái của hình chữ nhật cao h.

Ví dụ H=1080, yB=30, h=1000 thì yTop=50. Hai cạnh dọc theo quy ước mới là [50,1050]. Khoảng cách dưới vẫn là 30.

Unity mô tả Screen.safeArea theo pixel của cửa sổ ứng dụng và dùng gốc dưới-trái. Vì vậy adapter sang mô hình trên-trái phải thống nhất lại tọa độ. Không nên chép một đoạn đổi gốc mà không tự kiểm tra cả hai cạnh bằng số. [Unity Screen.safeArea](https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/screen/safearea)

### 4.4. Vùng an toàn không phải mọi vùng bị che

Các trường hợp cần chính sách riêng:

- Bàn phím ảo hoặc bảng nhập có thể làm vùng còn nhìn thấy thay đổi; đừng mặc định safe rectangle báo đủ mọi che phủ tạm thời.
- Một cửa sổ overlay của ứng dụng khác không phải lúc nào cũng được phản ánh trong API an toàn.
- Màn hình gập có thể có nhiều segment; hình chữ nhật bao ngoài các segment có thể băng qua bản lề.
- Split-screen có viewport riêng cho từng người chơi; safe rectangle toàn cửa sổ phải được giao với đúng viewport.
- Hệ thống có thể đang trả snapshot cũ trong một phần của quá trình xoay màn hình. Ghép kích thước mới với safe rectangle cũ tạo dữ kiện bất nhất.

Đối với một vùng tránh bổ sung đã được mô tả bằng hình chữ nhật, có thể chọn một available rectangle bảo thủ rồi đưa vào pipeline. Không lấy bounding box của phần trống hình chữ L và coi toàn bộ bounding box là dùng được.

Trên web, các biến safe-area-inset-* biểu diễn khoảng chừa theo cạnh viewport; đặc tả cũng phân biệt trường hợp nhiều viewport segment. Khả năng thực thi phải được kiểm tra trên browser đích, không suy ra chỉ từ việc tên biến có trong tài liệu. [W3C CSS Environment Variables](https://www.w3.org/TR/css-env-1/)

## 5. Tính cạnh bằng điểm neo thay vì ghi nhớ tọa độ

Với cha P, bốn anchor aL, aR, aT, aB và bốn offset oL, oR, oT, oB, mô hình cạnh của bài là:

- trái = P.x + aL × P.w + oL.
- phải = P.x + aR × P.w + oR.
- trên = P.y + aT × P.h + oT.
- dưới = P.y + aB × P.h + oB.

Chiều rộng bằng phải−trái; chiều cao bằng dưới−trên. Các offset cạnh phải/dưới là tọa độ có dấu, không tự hiểu là “độ dày lề dương”.

Ví dụ một nút rộng 160, cao 44, cách phải 16, cách trên 16:

| Giá trị | Thiết lập |
|---|---|
| aL, aR | 1, 1 |
| oL, oR | −176, −16 |
| aT, aB | 0, 0 |
| oT, oB | 16, 60 |

Trong root ngang P=(40,20,1200,680), nút có trái 1064, phải 1224, trên 36, dưới 80. Nó cách cạnh phải của P là 16, bất kể P đã dịch chuyển khỏi gốc màn hình.

Nếu cha rộng thêm 200 thì nút dịch phải thêm 200 nhưng vẫn rộng 160. Đây là quan hệ muốn bảo toàn, không phải một con số x tuyệt đối.

Một panel giãn theo cha với lề 16 ở bốn cạnh dùng anchor (0,1,0,1), offset (16,−16,16,−16). Khi cha tăng rộng, panel tăng rộng. Nếu cha chỉ rộng 20, panel có chiều rộng −12; cấu hình ấy không còn khả thi. Anchor không tạo thêm diện tích.

Các giá trị anchor/offset trong Godot Control cũng gắn cạnh con với phần trăm kích thước cha và khoảng dịch tương ứng. Hãy kiểm tra tên thuộc tính và hệ cha thực tế khi chuyển công thức sang engine. [Godot 4.5: Size and anchors](https://docs.godotengine.org/en/4.5/tutorials/ui/size_and_anchors.html)

### 5.1. Không biến anchor thành công cụ sắp hàng

Neo tiêu đề vào đầu panel là quan hệ đơn giản. Xếp 30 mục có nhãn dài khác nhau bằng 30 nhóm tọa độ tay thì không còn đơn giản. Khi một nhãn xuống ba dòng, mọi phần tử phía dưới phải biết nó cao hơn trước.

Dùng layout container cho chuỗi nội dung và dùng anchor cho quan hệ giữa các vùng lớn. Một phân chia hợp lý:

- Root an toàn và panel ngoài: quan hệ theo cạnh.
- Header, body, footer: ràng buộc chỗ dành riêng và khoảng cách.
- Danh sách hoặc lưới trong body: cơ chế flow/container.
- Trang trí hoặc hiệu ứng scale khi focus: một presentation child bên trong vùng layout ổn định.

Không để container và mã đặt position mỗi frame cùng sở hữu vị trí một control. Nếu cần hiệu ứng nhún nút, dịch/scale phần hình ảnh con; vùng layout và điểm focus có thể giữ ổn định.

### 5.2. Pivot không sửa lỗi đối tượng cha

Khi đổi pivot rồi nút “trông như đúng”, hãy xem phép transform của cha. Có thể phép đặt vị trí đang dùng tâm còn phép nhận nhấn đang dùng cạnh. Cần sửa hợp đồng, không bù bằng một offset bí mật.

Công thức mẫu chỉ áp dụng phép tịnh tiến và scale đều, không có xoay, shear hoặc camera perspective. Với canvas world-space hay transform tổng quát, dùng phép biến đổi thuận/nghịch tương ứng của engine. Đừng lấy công thức chia s đơn giản để thay cho một phép nghịch đảo ma trận cần thiết.

## 6. Chia màn hình thành vùng trước khi bố trí thẻ

Cây khái niệm của màn hình nhà kính:

- Background: phủ viewport.
- SafeRoot: kết quả giao và đổi đơn vị.
  - Panel có bề rộng tối đa.
    - Header cố định theo phần trên.
    - Body có clip rectangle và cuộn dọc.
      - Grid/list thẻ theo thứ tự ngữ nghĩa.
    - Footer giữ hai hành động Quay lại và Áp dụng.

Panel giới hạn bề rộng để trên ultrawide, nhãn và nút không bị kéo xa nhau vô ích. Nó không có nghĩa mọi thiết bị phải letterbox UI theo đúng tỉ lệ 16:9.

Trong trường hợp ngang:

1. Root=(40,20,1200,680).
2. Inset ngoài 16 cho available=(56,36,1168,648).
3. Bề rộng panel=min(960,1168)=960; căn giữa được x=160.
4. Inset trong 16 tạo inside=(176,52,928,616).
5. Header cao 48, footer cao 44; hai khoảng cách 12.
6. Body từ y=112 tới y=612, cao 500.

Ở đây không có tranh chấp về việc “cao 648” của panel đã bao gồm padding hay chưa: mỗi bước dùng một hình chữ nhật mới với tên riêng.

### 6.1. Giữ đường thoát khỏi màn hình

Một footer chứa hành động quan trọng không nên bị đẩy ra ngoài bởi một mô tả dài. Có thể cuộn danh sách, nhưng Quay lại vẫn nằm trong root an toàn.

Đây không phải quy tắc cứng cho mọi ứng dụng. Có form chủ động cuộn cả nội dung và nút cuối. Nếu chọn như vậy, phải bảo đảm bàn phím/tay cầm có đường đi tới nút và focus đưa mục vào vùng nhìn thấy. Điều không được chấp nhận là nút ra ngoài mà không có cách tới.

Mô hình của bài chọn footer cố định để kiểm tra một hợp đồng cụ thể. Không nên đổi sang cuộn cả panel nửa chừng nhưng vẫn dùng công thức body cũ.

### 6.2. Cắt hình và cắt đầu vào phải khớp nhau

Thẻ thứ sáu có thể nằm dưới phần nhìn thấy của body. Nó vẫn tồn tại trong danh sách dữ liệu, nhưng không được nhận nhấn xuyên qua footer.

Hai hình chữ nhật khác nhau:

- Content rectangle: vị trí thẻ trong toàn nội dung cuộn.
- Visible rectangle: content sau dịch theo scroll offset và giao với clip body.

Hit-test dùng phần visible. Việc GPU cắt hình không bảo đảm hệ input tùy chỉnh cũng cắt theo. Tương tự, đặt alpha bằng 0 không tự vô hiệu hóa một vùng nhận nhấn.

Dùng biên nửa mở [trái,phải) và [trên,dưới) giúp hai vùng liền nhau không cùng nhận điểm đúng trên một cạnh. Một khoảng trống vẫn là khoảng trống; đừng mở rộng vùng nhấn của cả hai nút cho đến khi chồng nhau mà không có chính sách ưu tiên.

## 7. Scale để đổi kích thước; reflow để đổi cách sắp xếp

### 7.1. Một hệ số scale không giải quyết thiếu chiều ngang

Nếu chỉ fit một thiết kế 1280×720 vào một cửa sổ dọc bằng hệ số nhỏ nhất, mọi thành phần có thể co lại rất nhỏ trong khi phần trên/dưới còn trống. Nếu dùng hệ số lớn nhất, phần hai bên có thể bị cắt. Cả hai đều là quyết định có thể hữu ích cho nội dung cụ thể, nhưng không thay thế thiết kế UI thích ứng.

Cần tách ba quyết định:

1. Cách chọn đơn vị UI và mức scale tổng.
2. Cỡ chữ người chơi yêu cầu.
3. Cách nội dung sắp xếp trong khoảng trống còn lại.

Trong fixture, s do adapter cung cấp, không được chương trình tự giảm để tránh overflow. TextScale có miền 1–2 để tạo ca đổi cấu trúc; đây là miền hỗ trợ của chương trình mẫu, không phải tuyên bố chặn mọi yêu cầu lớn hơn 2 là thiết kế tốt.

Các chính sách stretch/base-size của engine cần được chốt độc lập rồi kiểm tra tác động lên UI. Không dùng sự thay đổi độ phân giải render cảnh làm đại diện cho tùy chọn tăng cỡ chữ. [Godot 4.5: Multiple resolutions](https://docs.godotengine.org/en/4.5/tutorials/rendering/multiple_resolutions.html)

### 7.2. Ngưỡng phải dựa trên khoảng trống còn dùng được

Mô hình dùng hai cột khi:

**body.w ≥ 2 × (280 × textScale) + 12.**

Đây là bề rộng body **sau** safe area, lề ngoài và padding trong. Nếu xét windowW, hai thiết bị cùng độ rộng nhưng inset khác nhau có thể chọn cùng số cột dù một thiết bị không đủ chỗ.

Bề rộng mỗi cột nếu có C cột:

**cardW = (body.w − (C−1) × gap)/C.**

Với body.w=928, textScale=1: 928≥572, nên C=2 và cardW=458.

Với body.w=326, textScale=2: 326<1132, nên C=1 và cardW=326. Một cột có thể hẹp hơn ngưỡng 280×2; nó là phương án wrap cuối của fixture, không có nghĩa chữ được bảo đảm đọc tốt trong mọi font. Hệ thống thực cần đo lại và có chính sách cho bề rộng tối thiểu không còn đáp ứng.

Hai nút đứng ngang nếu inside.w≥2×(132×textScale)+12. Chữ lớn với inside.w=326 cần 540 để đứng ngang, nên phải xếp dọc. Chiều cao footer thay đổi từ 88 thành 184 trong trường hợp textScale=2; không thể chỉ đổi hướng mà giữ nguyên phần chừa bên dưới.

### 7.3. Đo chữ sau khi biết bề rộng của nó

Chiều cao đoạn văn phụ thuộc font, cỡ chữ, bề rộng wrap, ngôn ngữ, nội dung và cách render. Vì vậy trình tự thường là:

- Chọn cấu trúc dựa trên chỗ có thể dùng và ràng buộc tối thiểu.
- Tính bề rộng nội dung.
- Đo các nhãn theo đúng bề rộng ấy.
- Tính chiều cao hàng và tổng nội dung.
- Cấp clip/scroll và quyết định có cần một vòng layout tiếp theo không.

Không dùng số ký tự JavaScript làm thước đo glyph. Chữ tiếng Việt có dấu, ký tự tổ hợp, font fallback và icon nội dòng khiến giả định “mỗi ký tự rộng như nhau” sai nhanh.

Hàm fixtureMeasure trong ví dụ cố ý trả một bảng số hình học tổng hợp. Nó không ước lượng font. Các chiều cao header/nút cũng là số đo tổng hợp. Khi gắn engine thật phải thay bằng đo thực và kiểm tra lại chrome lẫn thẻ, không chỉ thay hàm đo thẻ.

Container có thể thay vị trí/kích thước con theo nhu cầu nội dung; trong Godot, vị trí các Control con trực tiếp được container sở hữu. Vì vậy nên cấp ràng buộc và minimum-size phù hợp, thay vì liên tục ghi đè tọa độ con. [Godot 4.5: Using Containers](https://docs.godotengine.org/en/4.5/tutorials/ui/gui_containers.html)

### 7.4. Cuộn một chiều là một quyết định có thể kiểm chứng

Mô hình dùng chiều cao mỗi hàng bằng chiều cao lớn nhất của các thẻ trong hàng, rồi cộng gap giữa hàng. Vì vậy hai thẻ cùng hàng không đè lên hàng kế tiếp khi một thẻ có nhiều dòng.

Nếu tổng contentH lớn hơn body.h:

**range = contentH − body.h; offset ∈ [0,range].**

Nếu không vượt thì range=0. Không có gap sau hàng cuối; thêm gap cuối sai có thể tạo một đoạn cuộn trống khó nhận thấy.

Cuộn đến focus không nhất thiết căn mọi thẻ lên đầu. Nếu thẻ đã nằm trọn trong vùng nhìn thấy, giữ offset; nếu vượt cạnh dưới, cuộn vừa đủ. Nếu thẻ cao hơn viewport, căn đầu thẻ và cho phép tiếp tục cuộn để đọc phần còn lại. Không tuyên bố “toàn bộ thẻ luôn nhìn thấy” trong trường hợp bất khả thi ấy.

## 8. Một chu trình bố cục có thể giải thích được

Sơ đồ sau mô tả luồng dữ liệu, không phải đồ thị node bắt buộc của một engine:

```mermaid
flowchart TD
  A["Đổi cửa sổ, safe area, chữ hoặc dữ liệu"] --> B["Thu snapshot cùng hệ tọa độ"]
  B --> C{"Dữ kiện hợp lệ?"}
  C -->|Không| D["Chặn tương tác cũ; chọn phương án lỗi"]
  C -->|Có| E["Giao viewport với vùng an toàn"]
  E --> F{"Còn vùng dùng được?"}
  F -->|Không| D
  F -->|Có| G["Đổi sang đơn vị UI; chọn panel"]
  G --> H["Chọn số cột và cách xếp nút"]
  H --> I["Đo nội dung ở bề rộng đã chọn"]
  I --> J["Tính body, clip và khoảng cuộn"]
  J --> K{"Ràng buộc khả thi?"}
  K -->|Không| D
  K -->|Có| L["Chốt một layout revision"]
  L --> M["Vẽ, focus và hit-test cùng bản"]
```

Đường lỗi là một phần của thiết kế. Nó không nên giữ các vùng nhấn cũ đang hoạt động trong khi nội dung đã dịch sang vị trí mới. Màn hình báo lỗi hoặc yêu cầu đổi kích thước phải có phương thức thoát phù hợp với nền tảng; chương trình dưới chỉ trả trạng thái để adapter xử lý, không vẽ hộ màn hình ấy.

## 9. Ví dụ hoàn chỉnh: bộ lập kế hoạch hình chữ nhật tự chứa

### 9.1. Phạm vi chương trình

Chép toàn bộ khối JavaScript vào một tệp do bạn tự tạo, chẳng hạn responsive-layout.js, rồi chạy bằng Node.js. Không cần trình duyệt.

Chương trình nhận snapshot với cửa sổ, viewport, safe rectangle, scale, textScale, scroll và danh sách ID. Nó tính vùng root, panel, header/body/footer, các nút và thẻ. Nó còn có các hàm ánh xạ tọa độ, hit-test đã cắt và cuộn tới ID.

Giới hạn được đặt công khai:

- Chỉ hỗ trợ hình chữ nhật trục song song, scale đều, gốc trên-trái sau adapter.
- scale từ 0,25 đến 8 và textScale từ 1 đến 2 là miền test của fixture.
- Tối đa 1000 thẻ, ID không rỗng/không trùng; chiều cao thẻ hữu hạn, dương và không vượt 1.000.000 đơn vị.
- Không đo font, không vẽ UI, không nhận sự kiện OS và không tự gắn listener resize.
- Header/nút dùng số đo tổng hợp; fixtureMeasure chỉ dựng dữ kiện số. Cần đo chữ thật để sử dụng trong sản phẩm.
- Helpers visibleCard/scrollToId dùng một plan READY và ID trong cùng danh sách; offset truyền riêng phải là offset hợp lệ hoặc do scrollToId tính.
- Một ô quá cao có thể chỉ hiện một phần tại một thời điểm. “Reachable” nghĩa là có đường cuộn tới nội dung, không đồng nghĩa cả ô vừa trong một khung.
- BLOCKED không chứa hitbox tương tác; adapter quyết định màn hình thay thế.
- Revision là số của layout, không phải phiên bản trạng thái gameplay hay chứng minh giao dịch được phép.

```javascript
"use strict";

// Hệ tọa độ chuẩn của bài: góc trên-trái, x sang phải, y xuống.
// Đây là mô hình hình học, không đo font và không gọi engine.
let checks = 0;
const EPS = 1e-8;
function ok(value, label) {
  checks++;
  if (!value) throw new Error("FAIL: " + label);
}
function near(a, b, label) {
  ok(Math.abs(a - b) <= EPS * Math.max(1, Math.abs(a), Math.abs(b)), label);
}
function throws(fn, label) {
  let didThrow = false;
  try { fn(); } catch (_) { didThrow = true; }
  ok(didThrow, label);
}
function finite(n, name) {
  if (typeof n !== "number" || !Number.isFinite(n)) {
    throw new TypeError(name + " must be finite");
  }
  return n;
}
function rect(r, name) {
  if (!r || typeof r !== "object") throw new TypeError(name + " missing");
  for (const k of ["x", "y", "w", "h"]) finite(r[k], name + "." + k);
  if (r.w < 0 || r.h < 0 ||
      !Number.isFinite(r.x + r.w) || !Number.isFinite(r.y + r.h)) {
    throw new RangeError(name + " invalid edges");
  }
  return { x: r.x, y: r.y, w: r.w, h: r.h };
}
function contains(outer, inner) {
  return inner.x >= outer.x - EPS && inner.y >= outer.y - EPS &&
    inner.x + inner.w <= outer.x + outer.w + EPS &&
    inner.y + inner.h <= outer.y + outer.h + EPS;
}
function intersect(a, b) {
  const x = Math.max(a.x, b.x), y = Math.max(a.y, b.y);
  const right = Math.min(a.x + a.w, b.x + b.w);
  const bottom = Math.min(a.y + a.h, b.y + b.h);
  return right > x && bottom > y
    ? { x, y, w: right - x, h: bottom - y } : null;
}
function inset(r, p) {
  if (p < 0 || !Number.isFinite(p)) throw new RangeError("bad inset");
  return r.w > 2 * p && r.h > 2 * p
    ? { x: r.x + p, y: r.y + p, w: r.w - 2 * p, h: r.h - 2 * p }
    : null;
}
function hit(r, p) {
  return p.x >= r.x && p.x < r.x + r.w &&
    p.y >= r.y && p.y < r.y + r.h;
}
function clamp(n, low, high) { return Math.max(low, Math.min(n, high)); }
function fromBottomLeft(r, windowHeight) {
  const q = rect(r, "bottomLeftRect");
  finite(windowHeight, "windowHeight");
  if (windowHeight <= 0) throw new RangeError("bad windowHeight");
  return { x: q.x, y: windowHeight - (q.y + q.h), w: q.w, h: q.h };
}
function anchored(parent, a, o) {
  const p = rect(parent, "parent");
  for (const k of ["left", "right", "top", "bottom"]) {
    finite(a[k], "anchor." + k);
    if (a[k] < 0 || a[k] > 1) throw new RangeError("anchor outside [0,1]");
  }
  for (const k of ["l", "r", "t", "b"]) finite(o[k], "offset." + k);
  if (a.left > a.right || a.top > a.bottom) throw new RangeError("reversed anchors");
  const x = p.x + a.left * p.w + o.l;
  const y = p.y + a.top * p.h + o.t;
  const right = p.x + a.right * p.w + o.r;
  const bottom = p.y + a.bottom * p.h + o.b;
  if (right <= x || bottom <= y) throw new RangeError("collapsed control");
  return rect({ x, y, w: right - x, h: bottom - y }, "anchored");
}
function validateSnapshot(s) {
  if (!s || !Number.isSafeInteger(s.revision) || s.revision < 0) {
    throw new RangeError("bad revision");
  }
  finite(s.windowW, "windowW"); finite(s.windowH, "windowH");
  if (s.windowW <= 0 || s.windowH <= 0 ||
      s.windowW > 1e7 || s.windowH > 1e7) throw new RangeError("bad window");
  const windowRect = { x: 0, y: 0, w: s.windowW, h: s.windowH };
  const v = rect(s.viewport, "viewport"), safe = rect(s.safe, "safe");
  if (v.w <= 0 || v.h <= 0 || !contains(windowRect, v) ||
      !contains(windowRect, safe)) throw new RangeError("rect outside window");
  finite(s.scale, "scale"); finite(s.textScale, "textScale");
  finite(s.scroll, "scroll");
  if (s.scale < 0.25 || s.scale > 8 || s.textScale < 1 || s.textScale > 2) {
    throw new RangeError("scale outside teaching domain");
  }
  if (!Array.isArray(s.ids) || s.ids.length > 1000 ||
      s.ids.some(id => typeof id !== "string" || id.length === 0) ||
      new Set(s.ids).size !== s.ids.length) throw new RangeError("bad card IDs");
  return { v, safe };
}
function plan(s, measureCard) {
  const { v, safe } = validateSnapshot(s);
  if (typeof measureCard !== "function") throw new TypeError("missing measurement");
  const clippedPx = intersect(v, safe);
  if (!clippedPx) return { status: "BLOCKED", reason: "NO_SAFE_REGION", revision: s.revision };
  const root = {
    x: (clippedPx.x - v.x) / s.scale,
    y: (clippedPx.y - v.y) / s.scale,
    w: clippedPx.w / s.scale, h: clippedPx.h / s.scale
  };
  const available = inset(root, 16);
  if (!available) return { status: "BLOCKED", reason: "NO_MARGIN_ROOM", revision: s.revision };
  const panelW = Math.min(960, available.w);
  const panel = {
    x: available.x + (available.w - panelW) / 2, y: available.y,
    w: panelW, h: available.h
  };
  const inside = inset(panel, 16);
  if (!inside || inside.w < 160) {
    return { status: "BLOCKED", reason: "MIN_WIDTH", revision: s.revision };
  }

  // Số đo tổng hợp cho fixture của bài, KHÔNG phải số đo font thật.
  const headerH = 48 * s.textScale;
  const actionH = 44 * s.textScale;
  const actionMinW = 132 * s.textScale;
  if (inside.w < actionMinW) {
    return { status: "BLOCKED", reason: "ACTION_TOO_NARROW", revision: s.revision };
  }
  const stacked = inside.w < actionMinW * 2 + 12;
  const footerH = stacked ? actionH * 2 + 8 : actionH;
  const header = { x: inside.x, y: inside.y, w: inside.w, h: headerH };
  const footer = {
    x: inside.x, y: inside.y + inside.h - footerH, w: inside.w, h: footerH
  };
  const body = {
    x: inside.x, y: header.y + header.h + 12, w: inside.w,
    h: footer.y - 12 - (header.y + header.h + 12)
  };
  if (body.h < 48) {
    return { status: "BLOCKED", reason: "NO_BODY_ROOM", revision: s.revision };
  }
  const buttons = stacked
    ? [
      { id: "back", x: footer.x, y: footer.y, w: footer.w, h: actionH },
      { id: "apply", x: footer.x, y: footer.y + actionH + 8, w: footer.w, h: actionH }
    ]
    : [
      { id: "back", x: footer.x, y: footer.y, w: (footer.w - 12) / 2, h: actionH },
      { id: "apply", x: footer.x + (footer.w + 12) / 2, y: footer.y,
        w: (footer.w - 12) / 2, h: actionH }
    ];
  const columns = body.w >= 280 * s.textScale * 2 + 12 ? 2 : 1;
  const cardW = (body.w - (columns - 1) * 12) / columns;
  const cards = [];
  let contentH = 0;
  for (let start = 0; start < s.ids.length; start += columns) {
    const row = s.ids.slice(start, start + columns);
    const heights = row.map(id => {
      const h = measureCard(id, cardW, s.textScale);
      finite(h, "card height");
      if (h <= 0 || h > 1e6) throw new RangeError("bad measured height");
      return h;
    });
    const rowH = Math.max(...heights);
    row.forEach((id, col) => cards.push({
      id, x: col * (cardW + 12), y: contentH, w: cardW, h: rowH
    }));
    contentH += rowH;
    if (start + columns < s.ids.length) contentH += 12;
  }
  const range = Math.max(0, contentH - body.h);
  return {
    status: "READY", revision: s.revision, viewport: { ...v }, scale: s.scale,
    root, panel, header, body, footer, buttons, columns, cards,
    contentH, range, offset: clamp(s.scroll, 0, range),
    buttonMode: stacked ? "stack" : "row"
  };
}
function uiToWindow(p, q) {
  return { x: p.viewport.x + q.x * p.scale, y: p.viewport.y + q.y * p.scale };
}
function windowToUi(p, q) {
  return { x: (q.x - p.viewport.x) / p.scale, y: (q.y - p.viewport.y) / p.scale };
}
function visibleCard(p, id, offset = p.offset) {
  const c = p.cards.find(item => item.id === id);
  if (!c) return null;
  return intersect(p.body, {
    x: p.body.x + c.x, y: p.body.y + c.y - offset, w: c.w, h: c.h
  });
}
function scrollToId(p, id, oldOffset = p.offset) {
  const c = p.cards.find(item => item.id === id);
  if (!c) return clamp(oldOffset, 0, p.range);
  let next = clamp(oldOffset, 0, p.range);
  if (c.h > p.body.h || c.y < next) next = c.y;
  else if (c.y + c.h > next + p.body.h) next = c.y + c.h - p.body.h;
  return clamp(next, 0, p.range);
}
function pick(p, windowPoint, eventRevision) {
  if (p.status !== "READY" || eventRevision !== p.revision) return null;
  finite(windowPoint.x, "pointer.x"); finite(windowPoint.y, "pointer.y");
  const q = windowToUi(p, windowPoint);
  if (!hit(p.root, q)) return null;
  for (const b of p.buttons) if (hit(b, q)) return b.id;
  if (!hit(p.body, q)) return null;
  for (const c of p.cards) {
    const shown = visibleCard(p, c.id);
    if (shown && hit(shown, q)) return c.id;
  }
  return null;
}
function fixtureMeasure(id, width, textScale) {
  // Dữ kiện hình học tổng hợp; không phải số đo kiểu chữ.
  const i = Number(id.slice(4));
  return textScale * (64 + i * 8 + (width < 300 * textScale ? 48 : 0));
}
function snapshot(patch = {}) {
  return {
    revision: 1, windowW: 1920, windowH: 1080,
    viewport: { x: 0, y: 0, w: 1920, h: 1080 },
    safe: { x: 60, y: 30, w: 1800, h: 1020 },
    scale: 1.5, textScale: 1, scroll: 0,
    ids: ["item0", "item1", "item2", "item3", "item4", "item5"],
    ...patch
  };
}
const original = snapshot(), before = JSON.stringify(original);
const wide = plan(original, fixtureMeasure);
ok(JSON.stringify(original) === before, "snapshot not mutated");
ok(wide.status === "READY", "wide ready");
near(wide.root.x, 40, "safe x");
near(wide.root.y, 20, "safe y");
near(wide.root.w, 1200, "safe width");
near(wide.root.h, 680, "safe height");
near(wide.panel.x, 160, "centered max-width panel");
near(wide.panel.w, 960, "max-width");
near(wide.body.h, 500, "wide body height");
ok(wide.columns === 2 && wide.buttonMode === "row", "wide topology");
near(wide.contentH, 288, "paired rows use maximum height");
near(wide.range, 0, "wide no scroll");
const portrait = plan(snapshot({
  revision: 2, windowW: 390, windowH: 844,
  viewport: { x: 0, y: 0, w: 390, h: 844 },
  safe: { x: 0, y: 34, w: 390, h: 776 },
  scale: 1, textScale: 2, scroll: 99999
}), fixtureMeasure);
ok(portrait.status === "READY", "large text portrait ready");
ok(portrait.columns === 1 && portrait.buttonMode === "stack", "portrait reflows");
near(portrait.body.h, 408, "portrait body height");
near(portrait.contentH, 1644, "portrait long content");
near(portrait.range, 1236, "portrait scroll range");
near(portrait.offset, 1236, "scroll clamped");
const firstOffset = scrollToId(portrait, "item0");
near(firstOffset, 0, "focus first card");
const lastOffset = scrollToId(portrait, "item5", firstOffset);
near(lastOffset, 1236, "focus last card");
const pLast = { ...portrait, offset: lastOffset };
const lastVisible = visibleCard(pLast, "item5");
ok(lastVisible !== null, "last card reachable");
const sampleUi = { x: lastVisible.x + 1, y: lastVisible.y + 1 };
const sampleWindow = uiToWindow(pLast, sampleUi);
ok(pick(pLast, sampleWindow, 2) === "item5", "visible hit");
ok(pick(pLast, sampleWindow, 1) === null, "stale revision rejected");
ok(pick(pLast, uiToWindow(pLast, { x: 0, y: 0 }), 2) === null, "unsafe point rejected");
ok(pick(pLast, uiToWindow(pLast, {
  x: pLast.body.x, y: pLast.body.y + pLast.body.h
}), 2) === null, "body bottom half-open and gap empty");
const letterbox = plan(snapshot({
  windowW: 2400, viewport: { x: 240, y: 0, w: 1920, h: 1080 },
  safe: { x: 0, y: 0, w: 2400, h: 1080 }
}), fixtureMeasure);
near(letterbox.root.x, 0, "viewport origin subtracted");
near(letterbox.root.w, 1280, "letterbox logical width");
ok(pick(letterbox, { x: 100, y: 100 }, 1) === null, "letterbox bar not UI");
const insetViewport = plan(snapshot({
  viewport: { x: 60, y: 30, w: 1800, h: 1020 }
}), fixtureMeasure);
near(insetViewport.root.x, 0, "no double left inset");
near(insetViewport.root.y, 0, "no double top inset");
const bl = fromBottomLeft({ x: 10, y: 30, w: 300, h: 1000 }, 1080);
near(bl.y, 50, "bottom-left to top-left includes height");
const endBox = anchored(wide.root,
  { left: 1, right: 1, top: 0, bottom: 0 },
  { l: -176, r: -16, t: 16, b: 60 });
near(endBox.x, 1064, "right anchor x");
near(endBox.w, 160, "right anchor width");
const empty = plan(snapshot({ ids: [] }), fixtureMeasure);
near(empty.contentH, 0, "empty list height");
near(empty.range, 0, "empty list range");
const hugeCard = plan(snapshot({ ids: ["item0"] }), () => 2000);
near(scrollToId(hugeCard, "item0", 100), 0, "tall item aligned to start");
ok(hugeCard.range > 0, "tall item body can scroll");
const tiny = plan(snapshot({
  windowW: 320, windowH: 180,
  viewport: { x: 0, y: 0, w: 320, h: 180 },
  safe: { x: 0, y: 0, w: 320, h: 180 }, scale: 1
}), fixtureMeasure);
ok(tiny.status === "BLOCKED" && tiny.reason === "NO_BODY_ROOM", "infeasible not squeezed");
const disjoint = plan(snapshot({
  safe: { x: 0, y: 0, w: 100, h: 1080 },
  viewport: { x: 1000, y: 0, w: 920, h: 1080 }
}), fixtureMeasure);
ok(disjoint.status === "BLOCKED" && disjoint.reason === "NO_SAFE_REGION", "no safe overlap");
throws(() => plan(snapshot({ scale: 0 }), fixtureMeasure), "zero scale");
throws(() => plan(snapshot({ textScale: NaN }), fixtureMeasure), "NaN");
throws(() => plan(snapshot({ ids: ["same", "same"] }), fixtureMeasure), "duplicate IDs");
throws(() => plan(snapshot({ safe: { x: -1, y: 0, w: 1920, h: 1080 } }), fixtureMeasure),
  "mismatched coordinate contract");
throws(() => plan(snapshot(), () => -2), "negative measured height");
throws(() => anchored(wide.root,
  { left: 1, right: 0, top: 0, bottom: 1 }, { l: 0, r: 0, t: 0, b: 0 }),
  "reversed anchors");

let readyCases = 0, blockedCases = 0;
for (let i = 0; i < 600; i++) {
  const w = 320 + (i * 137) % 2240, h = 180 + (i * 83) % 1260;
  const left = (i % 4) * 7, top = (i % 5) * 5;
  const scale = [0.75, 1, 1.5, 2][i % 4];
  const textScale = [1, 1.25, 1.5, 2][i % 4];
  const s = snapshot({
    revision: i + 10, windowW: w, windowH: h,
    viewport: { x: 0, y: 0, w, h },
    safe: { x: left, y: top, w: w - left - 9, h: h - top - 11 },
    scale, textScale, scroll: i % 2 ? -100 : 100000
  });
  const saved = JSON.stringify(s);
  const p = plan(s, fixtureMeasure);
  ok(JSON.stringify(s) === saved, "generated input immutable");
  if (p.status !== "READY") {
    blockedCases++;
    ok(pick(p, { x: 0, y: 0 }, s.revision) === null, "blocked has no interactive hit");
    continue;
  }
  readyCases++;
  for (const part of [p.panel, p.header, p.body, p.footer, ...p.buttons]) {
    ok(contains(p.root, part), "essential region inside safe root");
    ok(part.w > 0 && part.h > 0, "positive essential extent");
  }
  ok(p.offset >= 0 && p.offset <= p.range, "bounded scroll");
  ok(p.header.y + p.header.h <= p.body.y, "header separate");
  ok(p.body.y + p.body.h <= p.footer.y, "footer separate");
  for (const id of s.ids) {
    const offset = scrollToId(p, id);
    const shown = visibleCard(p, id, offset);
    ok(shown !== null && contains(p.body, shown), "card reachable in clipped body");
  }
  const q = { x: p.body.x + p.body.w * 0.37, y: p.body.y + p.body.h * 0.29 };
  const back = windowToUi(p, uiToWindow(p, q));
  near(back.x, q.x, "mapping roundtrip x");
  near(back.y, q.y, "mapping roundtrip y");
}
ok(readyCases > 0 && blockedCases > 0, "both supported and infeasible domains exercised");
console.log(JSON.stringify({
  checks, readyCases, blockedCases,
  wide: { safe: wide.root, columns: wide.columns, bodyH: wide.body.h, range: wide.range },
  portrait: {
    columns: portrait.columns, buttons: portrait.buttonMode,
    bodyH: portrait.body.h, contentH: portrait.contentH, range: portrait.range
  }
}, null, 2));
```

### 9.2. Kết quả kiểm thử và cách đọc

Đầu ra của chương trình như đã viết:

```json
{
  "checks": 11718,
  "readyCases": 476,
  "blockedCases": 124,
  "wide": {
    "safe": {
      "x": 40,
      "y": 20,
      "w": 1200,
      "h": 680
    },
    "columns": 2,
    "bodyH": 500,
    "range": 0
  },
  "portrait": {
    "columns": 1,
    "buttons": "stack",
    "bodyH": 408,
    "contentH": 1644,
    "range": 1236
  }
}
```

Số checks là số lần assertion đi qua, không phải số thiết bị, số người chơi hoặc số khung hình đã dựng. Sáu trăm snapshot tổng hợp được sinh xác định; 476 khả thi theo luật của fixture, 124 trả BLOCKED. Không được diễn giải 124 trường hợp ấy thành “124 lỗi tự động sửa được bằng giảm font”.

Các kiểm thử đáng chú ý:

- Root ngang có x/y khác 0, nên việc quên safe offset bị phát hiện.
- Letterbox có viewport.x=240, nên việc quên trừ gốc viewport bị phát hiện.
- Viewport đã bằng safe rectangle, nên việc áp inset hai lần có thể đối chiếu.
- Trường hợp chữ lớn đổi cả số cột lẫn cách xếp footer.
- Cuộn rất lớn và âm được clamp, không tạo tọa độ ngoài miền.
- Thẻ cuối có thể được đưa vào clip body và nhận nhấn, nhưng điểm nằm ngoài root không nhận nhấn.
- Input có revision cũ bị bỏ qua.
- Nhiều kích thước tổng hợp kiểm tra root chứa chrome, vùng không chồng theo chiều dọc và ánh xạ thuận/nghịch.
- Dữ kiện không hữu hạn, anchor đảo và ID trùng bị từ chối thay vì để lỗi lan sang cây UI.
- Hàm plan không thay đổi snapshot đầu vào.

### 9.3. Vì sao có những lựa chọn này?

**Giao trước khi trừ gốc:** giữ đúng cả trường hợp toàn cửa sổ, viewport có offset và viewport đã nằm trong safe area. Việc trừ một inset cố định không thể biểu diễn mọi trường hợp ấy.

**Không scale xuống khi thất bại:** một màn hình “vừa” nhờ cỡ chữ gần bằng không không đáp ứng mục tiêu. Mô hình trả lý do cụ thể để lớp giao diện có thể chọn thiết kế khác.

**Footer tách body:** đường thoát và hành động chính không mất khi danh sách dài. Đổi lại, phần thân có thể nhỏ hơn; chương trình phải kiểm tra NO_BODY_ROOM thay vì tiếp tục tạo hàng có chiều cao âm.

**Hàng lấy chiều cao lớn nhất:** tránh thẻ cao đè lên hàng sau. Đổi lại có khoảng trống trong thẻ ngắn; một masonry layout là thiết kế khác với thứ tự đọc và cuộn cần được xác định lại.

**Cùng plan cho hit-test và vẽ:** giảm lỗi do một bên đã áp scale/inset mới trong khi bên kia vẫn dùng cũ. Plan là dữ liệu staging; adapter nên coi nó là bất biến sau commit.

**Chỉ nhận vùng thẻ đã cắt:** dữ liệu của thẻ ngoài viewport vẫn tồn tại, nhưng hình và tương tác phải theo cùng phần hiển thị. Cắt chỉ bằng GPU không đủ cho một input handler viết riêng.

**Revision không phải quyền gameplay:** bỏ input cũ giải quyết tọa độ, nhưng trước khi mua/chọn/áp dụng thật vẫn cần kiểm tra dữ liệu game hiện tại. Một nút ở vị trí đúng vẫn có thể đang chỉ vào vật phẩm đã hết.

### 9.4. Cấu hình không khả thi và lỗi dữ kiện là hai nhánh khác nhau

BLOCKED là kết quả miền đầu vào hợp lệ nhưng không đủ diện tích theo quy tắc mẫu. Ví dụ cửa sổ 320×180 có kích thước đúng nhưng không đủ body sau chrome.

Exception là dữ kiện vi phạm hợp đồng: NaN, scale bằng 0, ID trùng hoặc safe rectangle nằm ngoài cửa sổ đã khai báo. Không nên báo cho người chơi rằng cần “màn hình lớn hơn” nếu lỗi thực là adapter ghép hai hệ tọa độ.

Ở tầng sản phẩm, có thể ghi diagnostics gồm revision, locale, font key, viewport, safe, scale, breakpoint và lý do. Không cần ghi toàn bộ văn bản riêng tư người chơi đang nhập để gỡ một lỗi hình học.

## 10. Chuyển mô hình sang engine hoặc web

### 10.1. Thiết lập quyền sở hữu rõ ràng

Một adapter phù hợp cần trả lời sáu câu hỏi:

1. Ai cung cấp kích thước cửa sổ, và đơn vị của nó là gì?
2. Safe rectangle đang tương đối với cửa sổ nào?
3. Root UI đã bị OS/engine inset trước chưa?
4. Cây UI đang do container hay mã tay sở hữu vị trí?
5. Ai đo chữ sau khi biết bề rộng wrap?
6. Input con trỏ hiện ở không gian nào và được đổi ngược bằng bản layout nào?

Không trộn nửa mô hình của bài với nửa phép đặt vị trí của engine. Nếu layout container đã cấp chỗ đúng, thường chỉ cần cấu hình constraints và theo dõi kết quả của nó; không cần chạy bộ plan này để ghi đè từng control.

### 10.2. Một cấu trúc Godot có thể ánh xạ

Có thể tạo một Control nền full-rect, một vùng safe root, panel giới hạn bề rộng, header, ScrollContainer chứa Grid/VBox, và footer. Đây là **gợi ý tổ chức**, không phải scene đã được chạy.

Điểm cần chuyển ngữ nghĩa:

- Safe root cần đúng phép biến đổi từ dữ kiện nền tảng sang viewport/canvas.
- Khoảng cách và minimum size theo cùng một hệ UI.
- Bề rộng grid được chốt trước khi dựa vào nhãn wrap để tính chiều cao.
- Khi container sở hữu vị trí con, đừng tween position của chính con đó như một nguồn layout thứ hai.
- Thay đổi cỡ chữ hoặc locale phải làm invalidated số đo có liên quan; resize không phải sự kiện duy nhất.
- Đổi breakpoint cần cập nhật thứ tự focus theo thứ tự ngữ nghĩa, không nhất thiết theo chỉ số cột cũ.

Các chi tiết API, thời điểm minimum-size cập nhật và tương tác với stretch phải được kiểm tra trên phiên bản dự án. Nguồn tham khảo ở cuối dùng Godot 4.5 để tránh lẫn với thuộc tính của bản cũ.

### 10.3. Trên Unity hoặc một canvas tùy chỉnh

Với RectTransform/canvas, cần kiểm tra cả render mode, camera, scale và không gian tọa độ trước khi quy các cạnh về anchor. Không chia trực tiếp một safe rectangle pixel cho kích thước reference rồi gắn lên một cha đã có offset/scale khác mà không chứng minh phép đổi.

Nếu đã có thành phần safe-area của framework, trước hết kiểm tra vùng nó tạo; không áp thêm cùng một safe rectangle trong mã con. Với nhiều display, camera viewport hoặc UI Toolkit, adapter có thể khác với canvas toàn màn hình.

Công thức yTop=H−(yB+h) là phép đổi hình học theo quy ước của bài, không phải đoạn mã copy của một UI system cụ thể. Một phép đổi đúng trên Screen-space không tự đúng trên world-space.

### 10.4. Trên web

CSS có thể giải quyết flow, wrap, min/max sizing và safe-area padding mà không cần viết lại bằng JavaScript. Một trò chơi canvas vẫn cần thống nhất kích thước CSS, backing store và input coordinates; thay buffer width không nên vô tình làm một nút CSS to gấp đôi.

Nếu dùng env(safe-area-inset-*), quyết định rõ root nào nhận padding và root con có thừa hưởng lề ấy hay không. Khi CSS đã bố trí đúng, JavaScript không nên tự cộng lại notch.

Không coi một tên biến hoặc thuộc tính mới trong bản nháp là bằng chứng browser mục tiêu hỗ trợ. Kiểm tra thực thi, fallback và phiên bản; bài không yêu cầu dùng mọi biến trong đặc tả.

## 11. Đổi bố cục khi trò chơi đang chạy

### 11.1. Thu snapshot, đo và commit

Một chu kỳ thực tế có thể gồm:

- Ghi nhận các nguyên nhân invalidation: viewport, safe area, UI scale, text scale, locale, font tải xong hoặc dữ liệu hiển thị thay đổi.
- Thu các giá trị có cùng revision môi trường.
- Chọn cấu trúc; đo nội dung với bề rộng tương ứng.
- Tính/chờ engine tính hình chữ nhật mới.
- Kiểm tra ràng buộc trước khi kích hoạt hitbox và focus.
- Commit một revision mới để vẽ/nhận đầu vào cùng dùng.
- Bỏ kết quả đo bất đồng bộ nếu revision môi trường đã đổi.

Coalesce nhiều sự kiện trong một frame có thể giảm layout thừa. Nhưng không trì hoãn vô hạn đến khi mọi sự kiện im hẳn; một cửa sổ đang được kéo vẫn cần phản hồi. Hãy xác định nhịp tối đa thích hợp và chặn input nếu hình học đang không còn khớp.

Nếu snapshot mới sai, không tiếp tục nhận click theo snapshot cũ trên một khung hình đã dịch. Một fallback có kiểm soát tốt hơn một cú nhấn vào nhầm hành động.

### 11.2. Bảo toàn focus và vị trí đọc bằng danh tính

Lưu “đang focus item5” bền hơn lưu “ô cột phải hàng ba”. Sau đổi hai cột thành một, item5 vẫn tồn tại nhưng vị trí hàng đổi.

Quy trình:

1. Nhớ ID đang focus và, nếu cần, một anchor đọc trong content.
2. Tính layout mới.
3. Nếu ID còn tồn tại, tìm hình chữ nhật mới và cuộn vừa đủ để nhìn thấy.
4. Nếu ID mất, chọn fallback ngữ nghĩa như mục kế tiếp còn hợp lệ hoặc nút Quay lại.
5. Cập nhật vị trí chỉ báo focus và hit-test cùng plan.

Không luôn giữ nguyên số scroll pixel. Một offset 500 trong danh sách hai cột không chỉ cùng nội dung với offset 500 trong một cột. Khi cần bảo toàn vị trí đọc, nhớ ID thẻ đầu đang thấy cùng khoảng cách tương đối trong thẻ; sau reflow có thể phải clamp lại. Với nội dung được thay đổi đáng kể, nên ưu tiên focus hợp lệ hơn cố giữ một vị trí không còn ý nghĩa.

### 11.3. Cache số đo phải mang đúng khóa

Một khóa cache tối thiểu thường cần nhận diện nội dung, font/fallback set, cỡ chữ, bề rộng wrap, locale và revision dữ liệu ảnh hưởng layout. Chỉ dùng ID vật phẩm không đủ: ID giữ nguyên nhưng tên dài hơn hoặc chữ đã tăng lên.

Không cache kết quả trước khi font cần thiết tải xong rồi giữ mãi kết quả fallback. Đồng thời tránh yêu cầu đo lại mọi nhãn trong mọi frame nếu không có gì liên quan thay đổi.

Bộ test số học không xác nhận cache đúng cho font thật. Cần kiểm tra tại tầng tích hợp bằng các chuỗi thực, đặc biệt dấu tiếng Việt và nội dung dài ở kích thước hẹp.

### 11.4. Pixel snapping là bước cuối, không phải phép cứu bố cục

Tính layout bằng số thực rồi làm tròn ở biên render có thể giảm đường mờ hoặc kẽ hở cho một số tài sản. Tuy nhiên nếu mỗi control tự làm tròn theo cách khác nhau, tổng ba cột có thể không bằng bề rộng cha.

Nếu cần snapping, chọn quy tắc phân phối phần dư nhất quán, dùng cùng kết quả cho hit-test và đừng làm chiều rộng dương thành 0. UI vector/text và pixel-art có thể cần chính sách khác nhau. Không áp scale không đều chỉ để tránh một pixel lẻ.

## 12. Kiểm tra ở ba tầng, đừng gộp bằng chứng

### 12.1. Tầng mô hình

Chạy kiểm thử xác định:

- Đổi gốc và chia scale có nghịch đảo được không?
- Các vùng quan trọng nằm trong root không?
- Vùng body còn dương không?
- Scroll có bị clamp và có đi tới cuối không?
- Footer có bị nội dung che khi hit-test không?
- Input revision cũ có bị từ chối không?
- Dữ kiện lỗi có bị phát hiện trước khi áp lên engine không?

Đây là những điều chương trình mẫu thực sự kiểm tra.

### 12.2. Tầng tích hợp và hình ảnh

Chạy build đích hoặc UI harness thật với:

- Cửa sổ ngang, dọc, ultrawide, nhỏ và đổi kích thước liên tục.
- Vùng khuyết bất đối xứng, viewport có offset và thay đổi orientation.
- UI scale/text scale nhỏ nhất và lớn nhất sản phẩm hỗ trợ.
- Chữ thực “Đã ghi 1 điểm; hạt giống đã được kiểm tra”, tên hạt giống dài và số lượng nhiều chữ số.
- Font mục tiêu, font fallback, ngôn ngữ dài/ngắn hơn và nhãn có icon inline.
- Các lớp popup, phụ đề và thông báo cùng mở.
- Chuột, cảm ứng, bàn phím và tay cầm qua đường focus hoàn chỉnh.

Quan sát có cắt mất dấu, chồng dòng, xuất hiện cuộn hai trục ngoài dự kiến hay nút thoát biến mất không. Ảnh chụp ở một trạng thái không đủ kiểm tra đường điều hướng và thay đổi trong lúc resize.

Xbox hướng dẫn xem xét khả năng tăng cỡ chữ mà không mất nội dung/chức năng, đồng thời giữ cách đọc nội dung ngoài khung bằng giải pháp phù hợp. Đây là nguồn để xây bài kiểm tra chữ thực, không phải giấy chứng nhận cho mô hình số. [Xbox Accessibility Guideline 101](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display)

### 12.3. Tầng người chơi và thiết bị

Kiểm tra cả khoảng cách nhìn, độ phản chiếu, phương thức điều khiển và khả năng tìm đường thoát của người chơi. Đánh giá với người dùng phù hợp khi có thể, không yêu cầu họ tiếp tục nếu không thoải mái.

Một nút có chiều rộng hình học dương vẫn có thể quá nhỏ. Một màn hình nằm trong safe rectangle vẫn có thể khó đọc. Không suy ra khả năng tiếp cận tổng thể chỉ từ việc tất cả assertion PASS.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Cách đối chiếu và sửa |
|---|---|---|
| Chỉ click lệch khi bật letterbox | Input bỏ viewport.x/y | In tọa độ thuận/nghịch; trừ gốc trước khi chia scale |
| Lề notch dày gấp đôi | Root đã được inset rồi con cộng lại | So window/viewport/safe; áp giao vùng một lần |
| Nút phải ra khỏi khung khi cửa sổ rộng hơn | Ghi x tuyệt đối | Dùng quan hệ với cạnh cha hoặc container phù hợp |
| Panel có chiều rộng âm | Anchor/offset thiếu kiểm tra khả thi | Phát hiện trước commit; chọn bố cục khác hoặc fallback |
| Chữ lớn đè footer | Đổi font nhưng không đo/tính lại body | Invalidate số đo; tăng chrome hoặc cho nội dung cuộn |
| Thẻ cuối nhận click xuyên nút | Hit-test dùng content chưa cắt | Giao thẻ với body và ưu tiên cấu trúc input rõ ràng |
| Nút nhún làm các mục bên cạnh nhảy | Hiệu ứng và container cùng sửa transform | Tách visual child khỏi control giữ chỗ |
| Resize liên tục gây chọn nhầm mục | Render và input khác revision | Chốt plan chung; bỏ input/đo cũ |
| Chỉ ngôn ngữ tiếng Việt bị cắt dấu | Font/line-height/fallback không đúng | Kiểm tra chuỗi thật trong font thật, không chỉ số ký tự |
| Cửa sổ nhỏ chỉ còn chữ siêu nhỏ | Auto-shrink dùng để che thiếu diện tích | Tách text scale khỏi fit; reflow/scroll/fallback |
| Scroll cuối có khoảng trắng thừa | Cộng gap sau hàng cuối | Kiểm tra tổng từng hàng và số gap bằng số |
| Tăng text scale không đổi số cột | Breakpoint dùng window width hoặc cache cũ | Dựa trên body hữu dụng và khóa đo mới |
| Focus biến mất sau đổi số cột | Nhớ vị trí ô thay vì ID | Phục hồi bằng ID rồi cuộn tới hình chữ nhật mới |
| Layout giật qua lại gần breakpoint | Hai chính sách đo tự làm thay đổi điều kiện của nhau | Chọn thứ tự đo ổn định; xử lý scrollbar/epsilon hoặc hysteresis có miền rõ |
| Toàn bộ vùng trống dù safe area đúng | Adapter trộn px với UI units | Ghi rõ đơn vị và kiểm tra một điểm chuẩn đã biết |
| Nút nhìn thấy nhưng không tới bằng tay cầm | Chỉ kiểm tra hình chữ nhật | Kiểm tra đồ thị focus, initial focus và fallback khi ẩn mục |

## Bài thực hành

Các bài độc lập. Không lấy kết quả một bài cộng thêm vào bài sau trừ khi đề nói rõ.

### Bài 1 — Đổi vùng an toàn

Cửa sổ 1600×1000 px; viewport UI V=(100,50,1400,900). Safe rectangle S=(40,80,1520,840), cùng gốc trên-trái trong cửa sổ. Scale s=2 px/đơn vị UI.

Tính I, rootUi và vùng sau inset thiết kế 12. Nêu vì sao không chia S.x cho s rồi dùng làm root.x.

**Sản phẩm:** ba hình chữ nhật và công thức đổi gốc.

### Bài 2 — Neo về cạnh phải

Cha P=(30,20,900,500). Nút rộng 180, cao 48, cách phải 20 và cách trên 12. Dùng mô hình cạnh của mục 5.

Tính bốn anchor/bốn offset và hình chữ nhật nút. Sau đó chỉ tăng P.w lên 1100, giữ các giá trị khác. Nút có vị trí/kích thước nào?

**Sản phẩm:** hai hình chữ nhật; giải thích quan hệ nào được giữ.

### Bài 3 — Quyết định số cột và chiều cao nội dung

Một body đã có w=700, h=300 đơn vị UI. TextScale=1,25; dùng ngưỡng cột của chương trình và gap=12. Có bốn thẻ với **chiều cao đo sẵn tại bề rộng cột được chọn** lần lượt 100, 140, 120, 160.

Tính số cột, bề rộng cột, contentH và range. Không dùng fixtureMeasure cho bài này.

**Sản phẩm:** bốn số và cách cộng số gap.

### Bài 4 — Chứng minh vùng bị cắt không nhận nhấn

Một plan có viewport V=(200,100,800,600), s=2. BodyUi=(20,40,300,100), offset=60. Một thẻ trong content có x=0, y=120, w=300, h=80, tương đối với body.

Tính hình chữ nhật thẻ sau scroll và phần giao với body. Hai điểm cửa sổ A=(260,360), B=(260,400) có thuộc phần thẻ nhìn thấy không? Dùng biên nửa mở.

**Sản phẩm:** hai hình chữ nhật, kết quả A/B và phép đổi tọa độ.

### Bài 5 — Cuộn tới ID sau reflow

Một danh sách một cột có body.h=200. Ba thẻ, tọa độ content đã tính:

- seed-a: y=0, h=120.
- seed-b: y=132, h=180.
- seed-c: y=324, h=90.

ContentH=414, range=214. Offset hiện tại=0.

Áp quy tắc scrollToId: cuộn tới seed-b, rồi từ offset đó cuộn tới seed-c, rồi quay tới seed-a. Trả từng offset. Nếu seed-c đã bị xóa trước khi phục hồi focus, cần hành vi nào khác ngoài giữ con số offset cũ?

**Sản phẩm:** ba số và một chính sách fallback bằng ID.

### Bài 6 — Bố cục quá nhỏ và kế hoạch kiểm tra thật

Dùng snapshot của chương trình nhưng thay cửa sổ/viewport/safe thành toàn vùng 320×180, scale=1, textScale=1. Dữ liệu thẻ giữ nguyên.

Tính available, panel, inside, headerH, cách xếp nút/footerH và body.h theo công thức trước khi trả kết quả. Xác định lý do BLOCKED.

Sau đó lập bốn ca kiểm tra tích hợp cho một build thật, mỗi ca ghi thao tác và bằng chứng cần quan sát. Ít nhất một ca phải dùng chữ tiếng Việt có dấu ở cỡ lớn, một ca phải dùng đầu vào không có chuột.

**Sản phẩm:** các số trung gian, mã lý do và bốn ca kiểm tra; không dùng PASS của chương trình để thay kết quả quan sát chưa chạy.

<details>
<summary>Đáp án và gợi ý đối chiếu sáu bài</summary>

**Bài 1.** Giao theo trục x: max(100,40)=100 và min(1500,1560)=1500, nên rộng 1400. Theo y: max(50,80)=80 và min(950,920)=920, nên cao 840. I=(100,80,1400,840). RootUi=((100−100)/2,(80−50)/2,1400/2,840/2)=(0,15,700,420). Sau inset 12: (12,27,676,396). S.x/s=20 không trừ V.x, đồng thời S chưa được cắt với viewport; đó không phải gốc local hợp lệ.

**Bài 2.** aL=aR=1; aT=aB=0. Offset l=−200, r=−20, t=12, b=60. Với P.w=900: nút=(730,32,180,48). Với P.w=1100: nút=(930,32,180,48). Nút dịch phải 200, rộng/cao không đổi và vẫn cách cạnh phải cha 20.

**Bài 3.** Ngưỡng hai cột=2×280×1,25+12=712. Vì 700<712 nên một cột rộng 700. ContentH=100+140+120+160+3×12=556; range=556−300=256. Không ghép hai thẻ một hàng chỉ vì 700 trông “khá rộng”.

**Bài 4.** Thẻ sau scroll có x=20, y=40+120−60=100, w=300, h=80. Body trải từ y=40 tới 140 nên phần nhìn thấy là (20,100,300,40). A quy về UI=((260−200)/2,(360−100)/2)=(30,130), nằm trong phần nhìn thấy. B=(30,150), không nằm trong phần nhìn thấy. Thẻ còn kéo tới y=180 không cho phép nhận B ở ngoài clip. Điểm ở y=140 cũng bị loại theo biên nửa mở.

**Bài 5.** Seed-b có đáy 312, nên offset=312−200=112. Seed-c có đáy 414 vượt vùng [112,312), nên offset=214. Quay lại seed-a: y=0 nhỏ hơn 214, offset=0. Nếu ID bị xóa, chọn mục lân cận còn hợp lệ hoặc control an toàn như Quay lại, cập nhật focus rồi clamp/scroll theo layout mới. Giữ offset trong miền chỉ bảo đảm hình học, không bảo đảm focus có ý nghĩa.

**Bài 6.** Root=(0,0,320,180). Available=(16,16,288,148); panel giống available vì 288<960. Inside=(32,32,256,116). HeaderH=48; mỗi nút cao 44, minW=132. Hai nút cần 276>256 nên stack, footerH=44×2+8=96. Header bắt đầu y=32, body.y=32+48+12=92. Footer.y=32+116−96=52. Body.h=52−12−92=−52; kết quả là BLOCKED/NO_BODY_ROOM, không phải một body âm được đem vẽ.

Bốn ca tích hợp ví dụ:

1. Cửa sổ hẹp, text scale tối đa, tên hạt giống dài có dấu: xem xuống dòng, dấu phía trên/dưới, nút Quay lại và thẻ cuối; ghi ảnh/trace thực của build.
2. Chỉ bàn phím hoặc tay cầm: mở màn hình, đi tới thẻ cuối, đổi cỡ chữ, quay lại; xem focus không mất, tự cuộn đúng và đường thoát còn dùng được.
3. Đổi orientation/viewport có offset trong lúc nhấn: xác nhận không có action phát ra từ hitbox cũ; ghi layout revision và action thực nhận.
4. Thiết bị có vùng khuyết hoặc simulator đã xác nhận: so safe rectangle adapter với vị trí nội dung quan trọng; kiểm tra không bị áp lề hai lần và background vẫn theo thiết kế.

Các ca trên là kế hoạch. Chỉ đánh dấu đã kiểm tra sau khi thực sự chạy môi trường đích.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hình chữ nhật an toàn từ OS chưa chắc đã là hình chữ nhật local của UI?
2. Một viewport đã được giới hạn trong safe area cần xử lý inset thêm như thế nào?
3. Nút neo về phải có thể giữ khoảng cách mép mà vẫn không khả thi trong tình huống nào?
4. Vì sao đổi hai cột thành một cần đo lại nội dung, không chỉ nhân đôi chiều cao tổng?
5. Lý do nào khiến một control không được nhận nhấn dù ID của nó vẫn tồn tại trong danh sách?
6. Tại sao nên giữ ID đang focus thay vì chỉ số hàng/cột khi reflow?
7. Revision layout bảo vệ được điều gì và không thay thế việc kiểm tra nào trong gameplay?
8. Chương trình hình học PASS còn thiếu bằng chứng gì trước khi nói giao diện sử dụng tốt trên thiết bị thật?

Có thể tự đối chiếu bằng cách quay lại các hợp đồng ở mục 3–4, clipping ở mục 6, đo nội dung ở mục 7, revision ở mục 11 và ba tầng kiểm tra ở mục 12. Nếu chỉ trả lời “dùng anchor cho tất cả” hoặc “giảm scale để vừa” thì vẫn đang bỏ qua những trường hợp quan trọng nhất của bài.

<details>
<summary>Đáp án gợi ý tám câu hỏi tự kiểm tra</summary>

1. **Safe rectangle chưa chắc là local UI.** OS/API có thể trả vùng trong cửa sổ ứng dụng, trong khi UI nằm trong viewport có offset và scale riêng. Cần giao S với V trong cùng không gian, trừ gốc V rồi chia s; nếu bỏ một bước thì cả lề lẫn hit-test có thể sai.
2. **Không cộng lại inset của OS.** Khi viewport đã đúng bằng safe rectangle, giao S∩V vẫn là V và root local bắt đầu ở (0,0). Chỉ thêm khoảng đệm thiết kế theo chính sách của UI, không áp notch thêm một lần vào con.
3. **Neo không bảo đảm đủ chỗ.** Nút vẫn giữ lề phải khi cha hẹp đi nhưng có thể vượt cạnh trái, thiếu chiều rộng tối thiểu hoặc che nội dung khác. Cần kiểm tra khả thi, reflow, giới hạn bố cục hoặc chọn fallback, không đổi ý nghĩa offset để che lỗi.
4. **Wrap phụ thuộc bề rộng mới.** Sau đổi số cột, mỗi thẻ có bề rộng khác nên nhãn có số dòng và chiều cao khác. Đo lại từng thẻ rồi tính hàng/gap; nhân đôi tổng cũ bỏ qua cả wrap lẫn chiều cao lớn nhất của từng hàng.
5. **Tồn tại không đồng nghĩa đang tương tác được.** ID còn trong dữ liệu nhưng thẻ có thể nằm ngoài phần giao với body, ngoài safe root, hoặc sự kiện đang mang layout revision cũ. Chỉ hit-test phần hiện hợp lệ trong plan READY hiện tại; trạng thái game vẫn cần được kiểm tra riêng.
6. **ID giữ ý nghĩa qua reflow.** Hàng/cột thay đổi khi số cột hoặc nội dung đổi, còn ID trỏ tới cùng mục. Tìm ID trong plan mới rồi cuộn tới; nếu nó bị xóa thì chọn fallback ngữ nghĩa thay vì giữ vị trí ô cũ.
7. **Revision chống dùng hình học lỗi thời.** Nó giúp từ chối input hoặc kết quả đo cũ sau resize/reflow, để hình vẽ và vùng nhận đầu vào cùng một plan. Nó không chứng minh người chơi còn đủ hạt giống hay được phép áp dụng hành động; gameplay phải xác thực dữ liệu hiện tại tại thời điểm thực hiện.
8. **PASS số học chưa phải PASS sử dụng.** Còn phải chạy build/UI thật để đo font, kiểm tra dấu tiếng Việt, wrap/clip, focus, thiết bị nhập, vùng khuyết và khoảng cách nhìn. Đánh giá với người chơi phù hợp bổ sung bằng chứng về khả năng đọc/thao tác; bài chưa thực hiện các bước ấy và không xác nhận khả năng tiếp cận tổng thể.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ đơn vị và gốc của window, viewport, safe rectangle, scale và sự kiện con trỏ; đối chiếu ít nhất một điểm thuận/nghịch.
- [ ] Kiểm tra viewport có offset và trường hợp viewport đã bằng safe area; không áp cùng một inset hai lần.
- [ ] Khi đổi từ gốc dưới-trái, kiểm tra cả hai cạnh bằng yTop=H−(yB+h), không chỉ lật một giá trị y.
- [ ] Đối chiếu anchor/offset bằng hai kích thước cha; minimum size không được bị che bằng chiều rộng hoặc chiều cao âm.
- [ ] Chọn breakpoint từ bề rộng hữu dụng sau safe area và padding, không từ windowW chưa xử lý.
- [ ] Đo lại nội dung theo bề rộng cột, font, locale và cỡ chữ hiện tại; tách fixture hình học khỏi số đo glyph thật.
- [ ] Xác nhận header, body, footer và các nút có kích thước dương, không chồng nhau và nằm trong root khi plan READY.
- [ ] Kiểm tra danh sách rỗng, thẻ cao hơn body, gap cuối hàng và offset âm/quá lớn; mọi khoảng cuộn được clamp đúng.
- [ ] Chỉ nhận nhấn trong phần giao thẻ–body; từ chối sự kiện mang revision cũ hoặc mọi hitbox khi plan BLOCKED.
- [ ] Sau reflow, phục hồi focus bằng ID còn hợp lệ và cuộn tới nó; nếu ID mất, có fallback và đường thoát bằng bàn phím/tay cầm.
- [ ] Chạy build đích với chuỗi tiếng Việt có dấu, text scale lớn, màn hình hẹp/vùng khuyết và phương thức nhập không có chuột; ghi bằng chứng thực thay vì dùng PASS của mô hình.
- [ ] Tách báo cáo kiểm thử số học đã chạy khỏi render, font, thiết bị và người dùng chưa kiểm tra; không dùng kết quả mẫu làm chứng nhận khả năng tiếp cận.

## Tài liệu tham khảo

Các nguồn dưới đây được mở để đối chiếu khi soạn bài. Dữ kiện nhà kính, bộ lập kế hoạch, số đo tổng hợp và các ngưỡng trong chương trình là mô hình học tập tự xây dựng; các nguồn không xác nhận giao diện mẫu đã được chạy trên thiết bị.

1. [Godot 4.5 — Size and anchors](https://docs.godotengine.org/en/4.5/tutorials/ui/size_and_anchors.html): đối chiếu anchor/offset và quan hệ cạnh Control với cha.
2. [Godot 4.5 — Using Containers](https://docs.godotengine.org/en/4.5/tutorials/ui/gui_containers.html): đối chiếu quyền sở hữu bố trí của container và lựa chọn sizing của con.
3. [Godot 4.5 — Multiple resolutions](https://docs.godotengine.org/en/4.5/tutorials/rendering/multiple_resolutions.html): tham khảo base size, stretch và sự khác nhau giữa cửa sổ/viewport trong cấu hình engine.
4. [Unity 6000.3 — Screen.safeArea](https://docs.unity.com/en-us/engine/6000.3/script-reference/unityengine/screen/safearea): xác nhận đơn vị, cửa sổ tham chiếu và quy ước gốc; khi đổi gốc cần kiểm tra cả cạnh trên lẫn dưới.
5. [W3C — CSS Environment Variables Module Level 1](https://www.w3.org/TR/css-env-1/): tham khảo safe-area insets và viewport segments; đây là tài liệu đang phát triển, không phải bằng chứng mọi browser đã thực thi toàn bộ.
6. [Xbox Accessibility Guideline 101 — Text display](https://docs.xbox.com/build/game-principles/accessibility/xag-deep-dives/xag-101-text-display): tham khảo cỡ chữ, khả năng tăng cỡ và giữ nội dung/chức năng khi thay đổi trình bày. Cần kiểm tra trong build và ngữ cảnh người chơi thực.
