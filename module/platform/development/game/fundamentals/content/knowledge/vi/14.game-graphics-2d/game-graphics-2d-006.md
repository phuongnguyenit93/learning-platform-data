# Ánh sáng, bóng đổ và hiệu ứng trong không gian 2D

> **Trọng tâm bài học:** tổ chức nguồn sáng, vật chắn và hiệu ứng thành một pipeline 2D có thể giải thích, kiểm chứng và điều chỉnh theo ngân sách khung hình. **Nguyên tắc cốt lõi:** tính phần bị che riêng cho từng đèn trước khi cộng ánh sáng, rồi tách emission và giao diện khỏi lượt nhân tối để hình ảnh không làm sai thông tin chơi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt màu gốc, ánh sáng môi trường, ánh sáng trực tiếp, vùng bị che và phần tự phát sáng.
- Chọn giữa bóng giả, bóng hình học, bản đồ bóng và chiếu sáng bằng normal map.
- Tính vùng nhìn thấy từ một nguồn sáng điểm trong cảnh 2D có các đoạn chắn.
- Tổ chức các lượt vẽ để bóng đổ không làm tối giao diện và hiệu ứng không vô tình biến thành nguồn sáng.
- Dùng thời gian theo giây cho hiệu ứng, giới hạn số hạt và đánh giá chi phí trên thiết bị mục tiêu.
- Giữ thông tin chơi quan trọng đọc được ngay cả khi tắt bớt hiệu ứng.

## 1. Bối cảnh và kiến thức nền

Một căn phòng 2D có thể được vẽ bằng vài hình chữ nhật nhưng vẫn cho cảm giác có chiều sâu: ngọn đèn tạo một vùng ấm, thùng gỗ che ánh sáng, bụi sáng chuyển động quanh nguồn phát. Điều làm cảnh thuyết phục không phải số lượng hiệu ứng mà là sự nhất quán giữa nguồn sáng, vật cản, vật liệu và thông tin người chơi cần đọc.

Trong phạm vi **GAME_DEVELOPMENT_FUNDAMENTALS**, ánh sáng phục vụ nguyên mẫu và luật chơi trước khi phục vụ trình diễn. Bài này đi từ mô hình đơn giản đến một nguyên mẫu Canvas chạy độc lập, rồi chỉ ra khi nào nên chuyển việc tính toán sang GPU hoặc hệ thống ánh sáng của engine. Không cần có mô hình 3D, tài nguyên ảnh hay thư viện bên ngoài để làm theo.

Kiến thức nền: tọa độ 2D, vector, vòng lặp cập nhật/vẽ, alpha và thứ tự vẽ. Phần hình học sử dụng tích có hướng của hai vector 2D; công thức được giải thích ngay trong bài.

## 2. Hiểu đúng những gì đang được vẽ

### 2.1. Năm thành phần không nên trộn lẫn

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Màu gốc, thường gọi là albedo | Màu bề mặt trước khi tính chiếu sáng | Sàn xanh xám, gỗ nâu |
| Ánh sáng môi trường | Mức sáng nền mang tính xấp xỉ | Một căn phòng tối vẫn đọc được đường đi |
| Ánh sáng trực tiếp | Đóng góp từ từng đèn | Đuốc, đèn pin, chớp phép thuật |
| Hệ số nhìn thấy nguồn sáng | Xác định ánh sáng trực tiếp có bị chắn không | Bức tường chắn đèn phía bên kia |
| Phát sáng, hay emission | Màu được cộng sau phần chịu ánh sáng | Lõi đèn, màn hình, hạt lửa |

Một sprite được vẽ bằng chế độ cộng sáng trông rất sáng, nhưng **không tự làm sàn xung quanh sáng lên**. Muốn nó chiếu sáng, phải tạo thêm một đèn hoặc thêm đóng góp của nó vào light map. Ngược lại, có thể có đèn không có hình ảnh nguồn phát trong khung hình.

Một mô hình đơn giản cho màu tại điểm \(P\) là:

\[
C(P)=A(P)\odot\left(L_a+\sum_i V_i(P)\,F_i(P)\,L_i\right)+E(P).
\]

Trong đó:

- \(A\): màu gốc RGB; \(\odot\) là phép nhân theo từng kênh.
- \(L_a\): ánh sáng môi trường.
- \(L_i\): màu và cường độ của đèn thứ \(i\).
- \(F_i\): suy giảm theo khoảng cách, góc chiếu và, nếu có, hướng bề mặt.
- \(V_i\): bằng 1 khi không bị chắn, bằng 0 khi bị chắn trong mô hình bóng cứng; bóng mềm có thể dùng giá trị ở giữa.
- \(E\): phần tự phát sáng.

Đây là mô hình dựng hình phục vụ trò chơi, không phải mô phỏng đầy đủ vận chuyển ánh sáng. Ánh sáng môi trường cố định không tự tính phản xạ giữa các bức tường.

**Điểm dễ sai:** không vẽ một mảng đen chung lên tất cả các đèn để biểu diễn bóng của một vật. Vật đó có thể chắn đèn A nhưng không chắn đèn B. Cần quyết định nhìn thấy **riêng cho từng đèn**, sau đó mới cộng đóng góp của chúng.

### 2.2. Màu tuyến tính và kết quả mang tính mỹ thuật

Phép cộng ánh sáng lý tưởng được thực hiện trong không gian màu tuyến tính. Giá trị ảnh sRGB thường được mã hóa phi tuyến để lưu và hiển thị; cộng trực tiếp các giá trị đó không tương đương cộng năng lượng ánh sáng.

Trong engine có quy trình màu được quản lý, cần kiểm tra việc giải mã texture màu, định dạng render target và chuyển đổi ở đầu ra. Normal map là dữ liệu hướng, không phải ảnh màu để tùy tiện áp dụng cùng phép giải mã.

Nguyên mẫu Canvas ở phần sau sử dụng gradient và phép trộn có sẵn để dễ quan sát thuật toán. Nó **không phải bộ dựng hình HDR tuyến tính có kiểm chứng quang học**. Vì vậy, hãy hiểu các tham số cường độ như điều khiển mỹ thuật; không dùng kết quả để suy ra độ rọi vật lý. Khi nhiều đèn cộng vượt miền biểu diễn, vùng sáng có thể bão hòa và mất màu.

### 2.3. Thiết kế khả năng đọc trước

Trong game nhìn từ trên xuống, ánh sáng có thể dẫn mắt tới cửa thoát hoặc làm rõ vật thể có thể tương tác. Trong platformer, bóng dưới chân giúp đọc vị trí tiếp đất. Những mục tiêu này khác nhau và không cần cùng một kỹ thuật.

Một quy tắc thực dụng:

> Khi tắt bloom, hạt và rung màn hình, người chơi vẫn phải phân biệt được nhân vật, địa hình nguy hiểm và phản hồi của hành động.

Không chỉ mã hóa thông tin bằng màu đỏ/xanh hoặc độ sáng chớp. Kết hợp hình dáng, biểu tượng, âm thanh hoặc chuyển động. Nếu bóng tối là một luật chơi như cơ chế ẩn nấp, hãy biểu diễn trạng thái đó rõ ràng thay vì buộc người chơi đoán từ một pixel rất tối.

## 3. Chọn nguồn sáng và cách suy giảm

### 3.1. Những dạng thường dùng

- **Đèn điểm:** phát ra xung quanh một vị trí. Phù hợp đuốc, đèn trần nhìn từ trên xuống, vật phẩm phát sáng.
- **Đèn hướng:** các tia gần song song, thường dùng cho mặt trời hoặc một hướng chiếu thống nhất trên màn chơi.
- **Đèn hình nón:** đèn điểm nhân thêm hệ số góc, phù hợp đèn pin và vùng cảnh báo có hướng.
- **Đèn theo hình vẽ:** texture hoặc polygon xác định phân bố sáng, phù hợp ánh sáng cửa sổ, vệt năng lượng và nghệ thuật cách điệu.
- **Nguồn diện tích:** có kích thước hữu hạn; là một cách giải thích vật lý cho vùng nửa tối. Có thể xấp xỉ bằng nhiều đèn điểm nhưng chi phí tăng theo số mẫu.

Một texture đèn đẹp không giải quyết việc chắn sáng. Texture chỉ trả lời “đèn mạnh bao nhiêu tại đây”; bóng đổ còn phải trả lời “đường từ đèn đến đây có bị chặn không”.

### 3.2. Suy giảm có bán kính hữu hạn

Gọi \(d=\|P-L\|\), \(R\) là bán kính đèn. Với nguyên mẫu, một hàm dễ điều khiển là:

\[
F(d)=\left[\max\left(0,1-\frac{d}{R}\right)\right]^2,\quad R>0.
\]

Đèn bằng 0 từ ngoài bán kính \(R\), không có điểm kỳ dị ở tâm. Nếu \(R=200\) và \(d=100\), hệ số còn \(0{,}25\), không phải \(0{,}5\).

Đây không phải luật nghịch đảo bình phương. Dạng \(1/d^2\) cần xử lý gần nguồn và thường không thuận tiện cho tầm chiếu hữu hạn trong game 2D. Chọn hàm phù hợp phong cách và ghi rõ ý nghĩa tham số; đừng gọi một hàm tùy ý là chính xác vật lý.

Với đèn pin, đặt \(\hat D\) là hướng đèn và \(\hat Q=(P-L)/\|P-L\|\). Tính \(c=\hat D\cdot\hat Q\), sau đó làm chuyển tiếp giữa cosine của góc ngoài và góc trong. Góc trong nhỏ hơn góc ngoài nhưng cosine của nó lớn hơn. Xử lý riêng khi \(P=L\) để tránh chuẩn hóa vector không.

## 4. Bóng đổ: từ giả lập đến vùng nhìn thấy

### 4.1. Bóng giả không phải lựa chọn sai

Một ellipse tối dưới nhân vật là **bóng tiếp xúc cách điệu**. Nó rẻ, ổn định và giúp đọc độ cao khi nhảy. Nó không biết có tường giữa đèn và nhân vật, nên không thể thay cho bóng hình học khi bóng quyết định đường đi hay chỗ ẩn nấp.

Có thể kết hợp:

- Bóng ellipse nhỏ cho cảm giác chạm đất.
- Occluder đơn giản cho vật lớn chắn sáng.
- Chi tiết bóng đã vẽ trong sprite cho phong cách minh họa.

Tránh vẽ sẵn một bóng rất rõ hướng vào sprite rồi thêm đèn động từ hướng ngược lại. Hai hệ thống sẽ kể hai câu chuyện khác nhau về nguồn sáng.

### 4.2. Hình che sáng khác hình va chạm

Hình che sáng, hay **occluder**, là hình học dùng để chắn đèn. Nó không bắt buộc trùng collider hoặc đường viền từng pixel của sprite.

Ví dụ, tán cây có thể để một phần sáng đi qua; collider chỉ bao thân cây, còn occluder có hình bao tán đơn giản. Một lan can cần collider ngăn di chuyển nhưng không nhất thiết chắn sáng như tường đặc. Thiết kế hai dữ liệu riêng giúp không vô tình thay đổi bóng khi chỉnh va chạm.

Với tilemap, ghép các cạnh trong không cần thiết trước khi tính bóng. Hàng trăm ô tường nằm liền nhau không cần hàng trăm cạnh chung ở bên trong. Tuy vậy, không được ghép kín một khe cửa thật hoặc làm mất một lỗ có ý nghĩa chơi.

### 4.3. Hai hướng dựng bóng hình học

**Kéo dài cạnh chắn ra xa đèn:** chọn những cạnh tạo biên bóng, dựng các tứ giác kéo dài theo hướng từ nguồn qua đầu cạnh và hợp chúng thành vùng bị chắn. Cần xử lý mặt hướng về nguồn, vùng chồng nhau và chiều dài đủ phủ mục tiêu.

**Dựng vùng nhìn thấy:** từ đèn, bắn tia đến các góc occluder; mỗi tia dừng ở giao điểm gần nhất. Sắp các điểm trúng theo góc rồi nối thành polygon. Polygon này là mặt nạ cho phần ánh sáng tới được. Nguyên mẫu trong bài dùng hướng thứ hai.

```text
                         phần sau tường không nhận đèn này
                                     ............
     đèn L  --------->   +---------+ ............
        \                |  tường  | ............
         \_______________+---------+.............
          \                                  biên bóng
           \___ vùng trực tiếp nhận ánh sáng
```

Ánh sáng môi trường vẫn có thể tồn tại trong vùng không nhận đèn trực tiếp. Vì vậy, “có bóng” không đồng nghĩa với màu đen tuyệt đối.

### 4.4. Giao tia với đoạn thẳng

Dùng tia \(L+tD\), với \(t\ge0\), và đoạn \(A+uS\), với \(S=B-A\), \(0\le u\le1\). Định nghĩa tích có hướng 2D:

\[
\operatorname{cross}(a,b)=a_xb_y-a_yb_x.
\]

Khi \(\operatorname{cross}(D,S)\ne0\):

\[
t=\frac{\operatorname{cross}(A-L,S)}{\operatorname{cross}(D,S)},\qquad
u=\frac{\operatorname{cross}(A-L,D)}{\operatorname{cross}(D,S)}.
\]

Chấp nhận giao điểm nếu \(t\ge0\) và \(0\le u\le1\). Trong mọi đoạn hợp lệ, lấy \(t\) nhỏ nhất. Với \(D=(\cos\theta,\sin\theta)\), vector đã dài 1 nên \(t\) cũng là khoảng cách dọc theo tia.

Trường hợp song song hoặc gần song song cần ngưỡng sai số. Một hàm tối giản có thể bỏ qua trường hợp đồng thẳng; muốn dùng trong công cụ tổng quát cần bổ sung cách xử lý đó và các đoạn suy biến. Tránh đặt đèn đúng lên cạnh giúp nguyên mẫu ổn định hơn nhưng không thay thế việc xử lý hình học trong sản phẩm thật.

Ngay cả tia đúng hướng một đỉnh cũng có thể cho `u` hơi nhỏ hơn 0 hoặc hơi lớn hơn 1 vì làm tròn. Mã dưới đây chấp nhận dung sai đầu mút `1e-9` cho `u` và khoảng cách âm cực nhỏ, rồi đưa khoảng cách đó về 0; nhờ vậy không bỏ mất giao điểm chỉ vì sai số ở đầu đoạn. Ngưỡng mẫu số, ngưỡng tham số đoạn và ngưỡng khoảng cách không có cùng đơn vị; các giá trị ở đây dành cho quy mô phòng mẫu, cần đánh giá lại khi đổi quy mô thế giới.

### 4.5. Vì sao bắn ba tia quanh một góc?

Chỉ bắn đúng hướng tới góc có thể bỏ mất phần ngay hai bên góc, gây một tam giác sáng xuyên tường. Với mỗi góc có hướng \(\theta\), bắn thêm \(\theta-\varepsilon\) và \(\theta+\varepsilon\). Các tia lệch rất nhỏ phát hiện hai phía của biên che khuất.

Chọn \(\varepsilon\) theo độ chính xác và quy mô tọa độ; đây không phải hằng số thần kỳ áp dụng mọi thế giới. Trong nguyên mẫu cỡ 960 × 600, dùng \(10^{-5}\) radian. Thêm các cạnh biên của màn chơi để mọi tia đều có nơi dừng.

Thuật toán trực tiếp với \(V\) góc và \(S\) đoạn có chi phí giao cắt gần \(O(VS)\) cho một đèn, cộng bước sắp xếp \(O(V\log V)\). Vì \(V\) thường tỉ lệ với \(S\), cách làm đơn giản có thể gần bậc hai theo số cạnh. Nó phù hợp để học hoặc cảnh nhỏ, không phải mặc định tốt cho hàng nghìn đoạn động.

### 4.6. Bóng mềm và những giới hạn cần gọi đúng tên

Nguồn điểm lý tưởng tạo biên bóng cứng. Nguồn có diện tích tạo vùng tối hoàn toàn và vùng nửa tối. Có thể xấp xỉ bằng cách:

1. Lấy nhiều điểm mẫu nằm trên nguồn diện tích.
2. Tính visibility riêng cho từng điểm.
3. Cộng trung bình đóng góp, giữ tổng năng lượng không tăng chỉ vì tăng số mẫu.

Cách này tốn nhiều lần phép tính. Lọc bản đồ bóng là một lựa chọn khác, nhưng bộ lọc không tự biến mọi khoảng cách thành hình học nguồn diện tích chính xác.

**Làm mờ cả light map** nhanh nhưng có thể khiến ánh sáng tràn xuyên tường và làm mất cảm giác tiếp xúc. Đây là thủ thuật mỹ thuật chấp nhận được ở một số cảnh, không phải một bảo đảm về bóng mềm đúng hình học.

## 5. Tổ chức các lượt vẽ

Một pipeline dễ kiểm soát:

```mermaid
flowchart TD
  A["Cập nhật thế giới, đồng hồ và hạt"] --> B["Vẽ màu gốc vào scene"]
  A --> C["Phủ kín light map bằng màu môi trường"]
  C --> D["Chọn một đèn chưa xử lý"]
  D --> E["Dựng vùng nhìn thấy từ đèn đó"]
  E --> F["Clip riêng và cộng gradient đèn"]
  F --> G{"Còn đèn chưa xử lý?"}
  G -->|Có| D
  G -->|Không| H["Nhân scene với light map hoàn chỉnh"]
  B --> H
  H --> I["Cộng emission và hiệu ứng"]
  I --> J["Khôi phục source-over và vẽ UI"]
```

Nhánh lặp chỉ cộng đóng góp của đèn đang xét; không xóa light map trong vòng lặp. Hai nhánh `scene` và `light map` là quan hệ dữ liệu, không đòi hỏi chạy song song bằng nhiều luồng.

### 5.1. Vì sao dùng light map riêng?

Nếu sàn đã bị nhân tối rồi bạn tiếp tục nhân tối nhân vật nhiều lần, kết quả phụ thuộc các thao tác vẽ trước đó. Một light map độc lập giúp xem trực tiếp dữ liệu ánh sáng, cộng nhiều nguồn và tái sử dụng cho toàn bộ nhóm đối tượng cùng chịu sáng.

Trong ví dụ Canvas:

- `source-over` dùng cho lượt vẽ thông thường.
- `lighter` cộng đóng góp màu sáng trong light map; đây là chế độ cộng, không phải chế độ tên `lighten`.
- `multiply` kết hợp ảnh thế giới và light map đã tô kín, không trong suốt.
- `save()`/`restore()` bao quanh clip và chế độ trộn để không rò trạng thái sang lượt vẽ khác.

Các phép trộn và toán tử compositing được mô tả trong [đặc tả Compositing and Blending của W3C](https://www.w3.org/TR/compositing-1/); API Canvas cho phép chọn chúng qua [`globalCompositeOperation`](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/globalCompositeOperation). Công thức RGB đơn giản ở trên chỉ nên dùng trực tiếp khi hiểu alpha của các lớp liên quan; trộn các ảnh trong suốt còn liên quan alpha nguồn/đích và cách biểu diễn màu.

### 5.2. Emission, bloom và hạt là ba việc khác nhau

- **Emission:** phần hình ảnh tự sáng, như lõi đèn. Không tự chiếu sáng vùng khác.
- **Bloom:** lọc phần sáng rồi cộng ánh sáng loang vào ảnh. Có thể khiến vùng sáng có vẻ rực nhưng không tính vật cản thay cho hệ thống bóng.
- **Hạt:** các phần tử có đời sống, vị trí, vận tốc và hình ảnh. Hạt có thể tự sáng, chịu ánh sáng hoặc không, tùy thiết kế.

Một ngọn đuốc thường ghép sprite lửa, hạt tàn lửa, một đèn điểm và âm thanh. Không cần một đèn thật cho mỗi tàn lửa. Chỉ đèn chính thay đổi cường độ nhẹ đã có thể tạo cảm giác sống động với chi phí thấp hơn.

Để hạt không phụ thuộc tốc độ khung hình, cập nhật `position += velocity * dt`, `age += dt`; sinh theo số hạt mỗi giây bằng một bộ tích lũy. Đừng sinh một số hạt cố định mỗi khung hình nếu không muốn màn 144 Hz có mật độ khác màn 30 Hz.

## 6. Sản phẩm mẫu: hai đèn và những bức tường

**Đầu vào:** phòng 960 × 600, ba tường chữ nhật cố định, một đèn vàng có thể dời và một đèn xanh đứng yên; toàn bộ tọa độ, bán kính và cường độ có trong mã. **Đầu ra:** một trang HTML độc lập vẽ cảnh có bóng cứng theo từng đèn, hạt trang trí và UI; các phím S/E/D cho phép cô lập từng lớp để đối chiếu kết quả.

### 6.1. Cách chạy và điều khiển

Tạo một tệp `index.html`, dán toàn bộ mã dưới đây và mở bằng trình duyệt có Canvas 2D. Không tải ảnh, font hoặc gói mạng nào.

- Di chuyển con trỏ trên sân để dời đèn vàng; đèn không được đi vào tường.
- Phím **S** bật/tắt chắn sáng.
- Phím **E** bật/tắt lớp emission và hạt.
- Phím **D** bật/tắt hình học gỡ lỗi.
- Khung hình có kích thước thế giới cố định 960 × 600; CSS chỉ co nó vừa màn hình.

Đây là cảnh nhìn từ trên xuống. Tường được coi là vật đặc chắn sáng toàn bộ hình chữ nhật. Không có mặt đứng, chiều cao hay ánh sáng phản xạ được mô phỏng. Phần mặt tường có thể chỉ nhận ánh sáng môi trường, một lựa chọn chấp nhận được cho minh họa visibility nhưng chưa phải tô sáng từng mặt vật thể.

### 6.2. Mã hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Phòng ánh sáng 2D</title>
<style>
  body { margin: 0; background: #121824; color: #e6edf8;
         font: 16px system-ui; display: grid; place-items: center;
         min-height: 100vh; }
  main { width: min(960px, 96vw); }
  canvas { display: block; width: 100%; height: auto;
           aspect-ratio: 8 / 5; border: 1px solid #60708b; }
  p { line-height: 1.5; }
</style>
</head>
<body>
<main>
  <canvas id="view" width="960" height="600"
          aria-label="Hai nguồn sáng trong căn phòng có ba bức tường"></canvas>
  <p>Di chuyển con trỏ: đèn vàng. S: bóng. E: hiệu ứng. D: gỡ lỗi.</p>
</main>
<script>
"use strict";
const W = 960, H = 600;
const canvas = document.querySelector("#view");
const ctx = canvas.getContext("2d");
function layer() {
  const c = document.createElement("canvas");
  c.width = W; c.height = H;
  return [c, c.getContext("2d")];
}
const [scene, sc] = layer();
const [lightMap, lc] = layer();
const walls = [
  { x: 250, y: 135, w: 100, h: 250 },
  { x: 490, y: 320, w: 150, h: 75 },
  { x: 665, y: 180, w: 95, h: 100 }
];
const lights = [
  { x: 150, y: 245, r: 350, rgb: [255, 190, 95], power: 0.90 },
  { x: 805, y: 120, r: 300, rgb: [95, 170, 255], power: 0.75 }
];
let shadows = true, effects = true, debug = false;
let clock = 0, last = null, spawnCredit = 0;
const particles = [];
function cross(a, b) { return a.x * b.y - a.y * b.x; }
function rectVertices(r) {
  return [
    { x: r.x, y: r.y }, { x: r.x + r.w, y: r.y },
    { x: r.x + r.w, y: r.y + r.h }, { x: r.x, y: r.y + r.h }
  ];
}
const frameRect = { x: 0, y: 0, w: W, h: H };
const corners = [frameRect, ...walls].flatMap(rectVertices);
const segments = [];
for (const r of [frameRect, ...walls]) {
  const v = rectVertices(r);
  for (let i = 0; i < 4; i++) segments.push([v[i], v[(i + 1) % 4]]);
}
function rayHit(origin, direction, a, b) {
  const s = { x: b.x - a.x, y: b.y - a.y };
  const q = { x: a.x - origin.x, y: a.y - origin.y };
  const den = cross(direction, s);
  if (Math.abs(den) < 1e-9) return null;
  const t = cross(q, s) / den;
  const u = cross(q, direction) / den;
  const endpointEpsilon = 1e-9;
  if (t < -endpointEpsilon || u < -endpointEpsilon || u > 1 + endpointEpsilon) return null;
  const distance = Math.max(0, t);
  return { t: distance, x: origin.x + distance * direction.x,
                        y: origin.y + distance * direction.y };
}
function visibility(light) {
  const hits = [], epsilon = 1e-5;
  for (const vertex of corners) {
    const base = Math.atan2(vertex.y - light.y, vertex.x - light.x);
    for (const offset of [-epsilon, 0, epsilon]) {
      const angle = base + offset;
      const d = { x: Math.cos(angle), y: Math.sin(angle) };
      let best = null;
      for (const [a, b] of segments) {
        const hit = rayHit(light, d, a, b);
        if (hit && (!best || hit.t < best.t)) best = hit;
      }
      if (best) hits.push({ x: best.x, y: best.y, angle });
    }
  }
  // Chuẩn hóa góc để có đúng một đường cắt ở biên -pi / pi.
  for (const h of hits) h.angle = Math.atan2(Math.sin(h.angle), Math.cos(h.angle));
  hits.sort((a, b) => a.angle - b.angle);
  return hits;
}
function polygonPath(c, polygon) {
  c.beginPath();
  if (!polygon.length) return;
  c.moveTo(polygon[0].x, polygon[0].y);
  for (let i = 1; i < polygon.length; i++) c.lineTo(polygon[i].x, polygon[i].y);
  c.closePath();
}
function insideWall(x, y, margin = 2) {
  return walls.some(r => x >= r.x - margin && x <= r.x + r.w + margin &&
                         y >= r.y - margin && y <= r.y + r.h + margin);
}
canvas.addEventListener("pointermove", e => {
  const b = canvas.getBoundingClientRect();
  const x = Math.max(8, Math.min(W - 8, (e.clientX - b.left) * W / b.width));
  const y = Math.max(8, Math.min(H - 8, (e.clientY - b.top) * H / b.height));
  if (!insideWall(x, y)) { lights[0].x = x; lights[0].y = y; }
});
window.addEventListener("keydown", e => {
  if (e.repeat) return;
  const key = e.key.toLowerCase();
  if (key === "s") shadows = !shadows;
  if (key === "e") effects = !effects;
  if (key === "d") debug = !debug;
});
function resize() {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.round(W * dpr);
  canvas.height = Math.round(H * dpr);
}
window.addEventListener("resize", resize);
resize();
function update(dt) {
  clock += dt;
  if (!effects) { particles.length = 0; spawnCredit = 0; return; }
  spawnCredit += 22 * dt;
  while (spawnCredit >= 1) {
    spawnCredit -= 1;
    if (particles.length >= 80) continue;
    particles.push({ x: 805 + (Math.random() - 0.5) * 10, y: 120,
      vx: (Math.random() - 0.5) * 18, vy: -18 - Math.random() * 22,
      age: 0, life: 0.7 + Math.random() * 0.6 });
  }
  for (let i = particles.length - 1; i >= 0; i--) {
    const p = particles[i];
    p.age += dt;
    if (p.age >= p.life) { particles.splice(i, 1); continue; }
    p.x += p.vx * dt; p.y += p.vy * dt;
  }
}
function drawScene() {
  sc.fillStyle = "#8f9eab";
  sc.fillRect(0, 0, W, H);
  sc.strokeStyle = "#71818f"; sc.lineWidth = 1;
  sc.beginPath();
  for (let x = 0; x <= W; x += 40) { sc.moveTo(x, 0); sc.lineTo(x, H); }
  for (let y = 0; y <= H; y += 40) { sc.moveTo(0, y); sc.lineTo(W, y); }
  sc.stroke();
  for (const w of walls) {
    sc.fillStyle = "#ac8661"; sc.fillRect(w.x, w.y, w.w, w.h);
    sc.strokeStyle = "#d6b78f"; sc.lineWidth = 3;
    sc.strokeRect(w.x + 2, w.y + 2, w.w - 4, w.h - 4);
  }
  sc.fillStyle = "#d9efe8";
  sc.fillRect(75, 470, 110, 42);
  sc.fillStyle = "#253735"; sc.font = "18px system-ui";
  sc.fillText("LỐI RA", 90, 498);
}
function drawLighting(polygons) {
  lc.globalCompositeOperation = "source-over";
  lc.fillStyle = "rgb(42, 48, 62)"; // Phủ kín bằng môi trường, không clear trong suốt.
  lc.fillRect(0, 0, W, H);
  lights.forEach((light, i) => {
    lc.save();
    if (shadows) { polygonPath(lc, polygons[i]); lc.clip(); }
    lc.globalCompositeOperation = "lighter";
    const flicker = i === 0 ? 0.97 + 0.03 * Math.sin(clock * 7) : 1;
    const energy = light.power * flicker;
    const [r, g, b] = light.rgb;
    const gradient = lc.createRadialGradient(light.x, light.y, 0,
                                             light.x, light.y, light.r);
    // Vài điểm dừng xấp xỉ đường cong (1 - d/r)^2.
    for (const s of [0, 0.25, 0.5, 0.75, 1]) {
      const alpha = energy * (1 - s) ** 2;
      gradient.addColorStop(s, `rgba(${r},${g},${b},${alpha})`);
    }
    lc.fillStyle = gradient;
    lc.fillRect(light.x - light.r, light.y - light.r, light.r * 2, light.r * 2);
    lc.restore();
  });
}
function drawEmission() {
  if (!effects) return;
  ctx.save(); ctx.globalCompositeOperation = "lighter";
  for (const l of lights) {
    ctx.fillStyle = `rgb(${l.rgb.join(",")})`;
    ctx.beginPath(); ctx.arc(l.x, l.y, 5, 0, Math.PI * 2); ctx.fill();
  }
  for (const p of particles) {
    ctx.globalAlpha = 1 - p.age / p.life;
    ctx.fillStyle = "#a5d9ff";
    ctx.fillRect(p.x - 1.5, p.y - 1.5, 3, 3);
  }
  ctx.restore();
}
function render() {
  const polygons = shadows || debug ? lights.map(visibility) : [];
  drawScene(); drawLighting(polygons);
  ctx.setTransform(canvas.width / W, 0, 0, canvas.height / H, 0, 0);
  ctx.globalCompositeOperation = "source-over";
  ctx.globalAlpha = 1;
  ctx.drawImage(scene, 0, 0);
  ctx.globalCompositeOperation = "multiply";
  ctx.drawImage(lightMap, 0, 0);
  ctx.globalCompositeOperation = "source-over";
  drawEmission();
  if (debug) {
    ctx.save(); ctx.strokeStyle = "#65ffac"; ctx.lineWidth = 1;
    for (const p of polygons) { polygonPath(ctx, p); ctx.stroke(); }
    ctx.strokeStyle = "#ff82d0";
    for (const [a, b] of segments) {
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
    }
    ctx.restore();
  }
  // UI vẽ sau khi đã quay về source-over, nên không bị nhân tối.
  ctx.fillStyle = "rgba(7, 12, 22, 0.85)";
  ctx.fillRect(12, 12, 420, 58);
  ctx.fillStyle = "#ffffff"; ctx.font = "16px system-ui";
  ctx.fillText(`Bóng: ${shadows ? "BẬT" : "TẮT"} | FX: ${effects ? "BẬT" : "TẮT"}`, 24, 36);
  ctx.fillText(`Hạt: ${particles.length}/80 | Gỡ lỗi: ${debug ? "BẬT" : "TẮT"}`, 24, 58);
}
function frame(now) {
  const dt = last === null ? 0 : Math.min((now - last) / 1000, 0.05);
  last = now;
  update(dt); render();
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
</script>
</body>
</html>
```

### 6.3. Theo dõi một khung hình

1. Vòng lặp lấy `dt` từ timestamp, đổi mili giây thành giây và chặn bước quá lớn khi quay lại tab. Việc chặn này chủ động bỏ bớt thời gian thực của hiệu ứng; không phù hợp để quyết định kết quả mô phỏng vật lý có thẩm quyền.
2. `update()` sinh hạt bằng lượng tín dụng tích lũy và xóa hạt hết đời sống. Khi tắt FX, mảng hạt được xóa; hai đèn vẫn tồn tại.
3. `visibility()` tìm giao điểm gần nhất trên mỗi hướng. Bốn cạnh ngoài bảo đảm nguồn sáng đang nằm trong phòng luôn gặp biên.
4. `drawLighting()` khởi tạo mức sáng môi trường rồi cộng từng đèn trong clip riêng. Những vùng bị đèn vàng che vẫn có thể nhận đèn xanh.
5. Ảnh thế giới nhân với light map. Lõi nguồn phát và hạt được vẽ sau nên không bị môi trường làm tối.
6. Debug và UI được vẽ cuối, ở chế độ trộn thông thường.

Ở đây, gradient chỉ **xấp xỉ** hàm suy giảm bằng năm điểm dừng; nội suy giữa các điểm không đúng hoàn toàn đường cong bình phương. Đây là đổi chác có chủ ý để giữ ví dụ đơn giản. Nếu cần đúng hàm từng pixel, dùng shader hoặc một texture được tính từ hàm đã chọn.

### 6.4. Ranh giới của nguyên mẫu

- Phát hiện đèn trong tường chỉ kiểm tra vị trí đích của con trỏ, không phải kiểm tra đường đi liên tục. Con trỏ có thể nhảy sang bên kia tường; đây là công cụ dời đèn, không phải bộ điều khiển nhân vật.
- Tất cả vật cản là hình chữ nhật không chồng lên nguồn sáng. Hàm giao tia bỏ qua trường hợp gần song song và không được giới thiệu như thư viện hình học tổng quát.
- Các cạnh và góc được tạo một lần vì tường đứng yên. Nếu tường chuyển động, cần cập nhật cả hình vẽ, `segments` và `corners` từ cùng dữ liệu, không chỉ sửa hình chữ nhật trên màn hình.
- Light map có kích thước 960 × 600, còn canvas hiển thị có thể có backing store lớn hơn theo DPR. Tăng DPR của đầu ra không tự tăng chi tiết bóng trong light map.
- Tàn lửa chỉ xuất hiện quanh đèn xanh ở vùng trống đã chọn; chúng không có va chạm và không kiểm tra che khuất riêng. Khi tái sử dụng ở khắp màn chơi, phải quyết định hạt thuộc lớp nào và có bị tường che hay không.
- `Math.random()` chỉ phục vụ trang trí. Không suy ra một trạng thái chiến đấu hoặc kết quả mạng từ chuỗi hạt này.
- Chưa có bloom, normal map, soft shadow hay phản xạ nhiều lần. Những thành phần này là các phần mở rộng riêng, không phải tính năng đã tồn tại chỉ vì ảnh trông sáng.

### 6.5. Vì sao chọn các quyết định thiết kế này?

1. **Hai canvas phụ cho hai dữ liệu khác nhau:** `scene` giữ màu gốc, `lightMap` giữ môi trường và tổng đèn. Nhờ đó, thay đổi số đèn không làm nhân tối thế giới nhiều lần và có thể kiểm tra riêng từng lớp khi gỡ lỗi.
2. **Visibility riêng thay cho một lớp bóng đen chung:** cùng một điểm có thể bị tường che với đèn vàng nhưng còn nhìn thấy đèn xanh. Clip từng đèn trước phép cộng giữ đúng quan hệ đó, kể cả khi hai bán kính chồng nhau.
3. **Hình học tĩnh được tạo một lần:** tường không chuyển động nên `corners` và `segments` không cần dựng lại mỗi frame. Đổi sang tường động buộc phải cập nhật dữ liệu này, không chỉ vị trí hình vẽ; đây cũng là điều kiện vô hiệu cache.
4. **Tách hiệu ứng khỏi chiếu sáng và giới hạn tài nguyên:** phím E chỉ xóa hạt và lõi emission, không xóa đèn. Tốc độ sinh theo giây cùng trần 80 hạt tránh mật độ phụ thuộc FPS và tăng bộ nhớ không giới hạn.
5. **Từ chối vị trí nguồn không hợp lệ:** nếu con trỏ đích nằm trong tường hoặc trong biên đệm 2 đơn vị, giữ nguyên vị trí hợp lệ trước đó thay vì raycast từ trong vật đặc. Đây là nhánh ngoại lệ có thể kiểm chứng, không phải thuật toán đưa mọi nguồn sáng ra khỏi mọi đa giác.

## 7. Tạo cảm giác nổi bằng normal map

Một sprite phẳng có thể mang thêm **normal map**: mỗi texel mã hóa hướng bề mặt tưởng tượng. Nó giúp đèn làm nổi gờ đá, nếp vải hoặc đường viền kim loại mà không cần tạo lưới 3D chi tiết. Tài liệu [2D lights and shadows của Godot](https://docs.godotengine.org/en/stable/tutorials/2d/2d_lights_and_shadows.html) trình bày đèn, occluder và normal/specular map như các thành phần liên quan nhưng có vai trò khác nhau.

Với một quy ước thường dùng, giải mã RGB từ \([0,1]\) thành hướng:

\[
N=\operatorname{normalize}(2\,\text{sampleRGB}-1).
\]

Cho nguồn sáng một độ cao ảo \(h>0\):

\[
\hat L=\operatorname{normalize}(L_x-P_x,\ L_y-P_y,\ h),\quad
D=\max(0,N\cdot\hat L).
\]

Nhân thêm \(D\) vào đóng góp trực tiếp để có tán xạ khuếch tán đơn giản. Ánh sáng môi trường vẫn được tính riêng. Mô hình giả định bề mặt tại \(z=0\); nếu có độ cao từng điểm, thành phần thứ ba phải dùng chênh lệch độ cao thích hợp.

Những điều phải kiểm tra khi đưa tài nguyên vào engine:

- Chiều trục Y của normal map có khớp quy ước engine không? Sai chiều thường khiến chỗ lồi trông thành lõm.
- Sprite quay hoặc lật có biến đổi hướng normal tương ứng không? Không chỉ UV ảnh màu cần đúng.
- Normal map có được nhập như dữ liệu hướng thay vì áp dụng biến đổi màu ngoài ý muốn không?
- Animation có normal map khớp từng frame không?
- Atlas có khoảng đệm để không lấy mẫu normal của sprite bên cạnh không?

**Normal map không tự tạo bóng đổ lên vật khác.** Nó thay đổi đáp ứng ánh sáng tại bề mặt được vẽ. Một viên đá nhìn nổi vẫn không chắn đèn nếu chưa có occluder hoặc kỹ thuật che khuất khác. Cũng không nên hứa hẹn self-shadowing chỉ từ phép tích vô hướng trên.

## 8. Hiệu ứng phục vụ phản hồi chơi

### 8.1. Thiết kế theo một sự kiện, không theo vòng vẽ

Khi người chơi nhặt vật phẩm, hệ thống gameplay phát một sự kiện có vị trí, loại và cường độ. Phần trình bày có thể tạo:

- Một vòng sáng giãn ra trong 0,25 giây.
- Một số hạt đi lên và mờ dần.
- Một tiếng xác nhận ngắn.
- Một đèn tồn tại ngắn nếu sự kiện thực sự cần chiếu sáng xung quanh.

Không tạo lại hiệu ứng “nhặt vật phẩm” trong mọi lần `render()` còn thấy vật phẩm. Một sự kiện một lần phải được tiêu thụ đúng một lần hoặc có cơ chế chống lặp.

Các con số thời gian ở đây là gợi ý khởi đầu cho nguyên mẫu, không phải chuẩn chung. Chọn thời lượng theo nhịp chơi và kiểm tra với người dùng thật.

### 8.2. Tách nhấp nháy mỹ thuật khỏi trạng thái luật chơi

Một hàm sin dao động nhẹ như trong mã giúp đuốc bớt tĩnh. Nếu độ sáng quyết định người chơi có bị phát hiện, trạng thái có thẩm quyền phải được tính bằng một mô hình rõ ràng và ổn định. Không để shader, cài đặt chất lượng hay FPS của từng máy quyết định việc bị phát hiện.

Trong chơi nhiều người:

- Đồng bộ sự kiện quan trọng và trạng thái nguồn sáng cần cho luật chơi.
- Cho phép từng máy giảm số hạt, độ phân giải bóng hoặc bloom mà không thay đổi kết quả.
- Nếu cần hiệu ứng giống nhau về thời điểm, truyền thời điểm sự kiện và dùng đồng hồ đã thống nhất; không gửi vị trí của từng tàn lửa mỗi frame.
- Nếu bóng tối ảnh hưởng ẩn nấp, dùng kiểm tra che khuất/độ sáng gameplay có thẩm quyền. Mô hình hiển thị có thể làm đẹp hơn nhưng phải truyền đạt được trạng thái ấy.

### 8.3. Độ tương phản, nhấp nháy và cường độ

Ánh sáng toàn màn hình thay đổi đột ngột có thể gây khó chịu và che phản hồi quan trọng. Cung cấp tùy chọn giảm chớp, giảm rung, giảm hạt và giảm bloom khi phù hợp. Đừng biến tùy chọn giảm hiệu ứng thành bất lợi chơi.

Dùng cả độ sáng, kích thước, âm thanh và hình dạng để làm rõ phản hồi thay vì liên tục tăng cường độ đèn. Với game tối, một đường viền ổn định ở mép vực có thể có giá trị hơn một bloom rất mạnh ở ngọn đuốc.

## 9. Hiệu năng: tối ưu đúng phần đang đắt

Có hai nhóm chi phí độc lập:

1. **CPU/hình học:** tìm cạnh, giao tia, sắp xếp, cập nhật occluder và cấp phát bộ nhớ.
2. **GPU hoặc quá trình raster/composite:** phủ nhiều pixel, trộn nhiều lớp trong suốt, render target và lọc hậu kỳ.

Giảm số đèn có thể giảm cả hai. Giảm độ phân giải light map chủ yếu giảm phần pixel, không tự giảm số phép giao tia CPU.

| Biện pháp | Khi có ích | Đổi chác cần kiểm tra |
|---|---|---|
| Chỉ xét đèn giao với khung nhìn | Màn chơi lớn | Đèn ngoài màn vẫn có thể chiếu vào trong |
| Lọc vật cản theo bán kính hoặc ô không gian | Nhiều đoạn tường | Phải giữ đủ đoạn có thể chắn tia trong phạm vi đèn |
| Cache visibility của đèn và vật cản tĩnh | Phòng có nhiều đèn đứng yên | Vô hiệu cache khi vị trí hoặc hình học thay đổi |
| Ghép biên tile liên tiếp | Tilemap dày | Không làm mất khe sáng có ý nghĩa |
| Hạ light map xuống nửa chiều rộng/cao | Thiết bị hạn chế fill rate | Mất chi tiết cạnh, bóng có thể rung khi di chuyển |
| Giới hạn số đèn có bóng | Nhiều hiệu ứng đồng thời | Đèn không bóng có thể xuyên tường nếu chọn sai ngữ cảnh |
| Pool hoặc tái sử dụng mảng | Nhiều hạt, nhiều tia | Không giữ hạt chết hoặc dữ liệu khung trước |
| Tách static/dynamic light map | Phần lớn cảnh đứng yên | Tăng bộ nhớ và phức tạp cập nhật |

Nếu giảm mỗi chiều light map còn một nửa thì số pixel còn một phần tư. Điều đó không bảo đảm toàn bộ thời gian khung hình giảm bốn lần: CPU, lượt vẽ khác và chi phí cố định vẫn còn.

Ví dụ ngân sách: mục tiêu 60 FPS có khoảng 16,7 ms cho cả khung hình. Nếu đo thấy phần ánh sáng mất 7 ms và gameplay/hoạt họa đã mất 11 ms, tổng vượt ngân sách trước cả các phần khác. Hãy đo trên thiết bị mục tiêu, xem cả khung hình nặng và lúc nhiều hiệu ứng cùng xuất hiện, không chỉ trung bình ở một phòng trống. Không áp đặt “tối đa 8 đèn” cho mọi trò chơi khi chưa biết bán kính phủ, loại bóng và phần cứng.

Trong nguyên mẫu, `visibility()` còn tạo nhiều object mỗi frame, cả hai đèn đều được tính lại dù một đèn đứng yên, và nền được vẽ lại hoàn toàn. Những lựa chọn này ưu tiên sự dễ đọc. Hướng mở rộng đầu tiên là cache phần tĩnh, sau đó mới thay thuật toán hoặc chuyển sang GPU khi phép đo cho thấy cần.

## 10. Các tình huống tự kiểm chứng

Các kiểm tra dưới đây giúp người học quan sát mô hình của nguyên mẫu, không thay thế kiểm thử trên các nền tảng phát hành.

| Tình huống | Kết quả mong đợi | Nếu sai, xem trước |
|---|---|---|
| Đặt đèn vàng bên trái tường cao | Mặt sàn bên phải bị mất đóng góp vàng ở vùng bị chắn | Giao điểm gần nhất, clip, thứ tự góc |
| Nhấn S để tắt bóng | Gradient vàng đi xuyên vùng tường chắn | Biến `shadows` và clip có bị rò trạng thái không |
| Đèn xanh vẫn chiếu vào vùng đèn vàng bị chắn | Vùng đó có thể xanh thay vì đen | Có trừ bóng chung sau khi cộng đèn không |
| Nhấn E tắt hiệu ứng | Hạt và lõi sáng biến mất, chiếu sáng nền vẫn còn | Có trộn emission với light map thành một hệ không |
| Đặt con trỏ trong một hình chữ nhật | Đèn vàng giữ vị trí hợp lệ trước đó | Quy đổi tọa độ con trỏ và kiểm tra điểm |
| Di chuyển đèn gần góc tường | Biên bóng đổi liên tục, không có tam giác sáng lớn xuyên tường | Các tia góc lệch, epsilon, sắp xếp |
| Đổi kích thước cửa sổ | Con trỏ vẫn dời đèn đúng vị trí tương đối | CSS size khác backing store và world size |
| Để tab chạy lâu | Hạt không vượt 80, không tích lũy vô hạn | Xóa hạt chết và trần số lượng |
| UI nằm trong vùng tối | Chữ trạng thái vẫn đọc được | Lượt vẽ UI có nằm sau multiply không |

Khi mở debug, đường xanh là vùng nhìn thấy về hình học, không phải đường đồng mức sáng. Polygon có thể kéo tới biên phòng dù bán kính đèn ngắn hơn, bởi gradient đã tự về 0 bên ngoài bán kính. Đừng nhầm sự khác nhau này với lỗi bóng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Toàn cảnh đen hoặc light map không có nền kín | Nền đen nhân mọi kênh về 0; nền trong suốt hoặc alpha còn sót khiến phép ghép không còn giống mô hình light map đục đã chọn | Đặt `source-over`, khôi phục alpha 1 và phủ kín bằng màu môi trường mỗi frame trước khi cộng đèn; xem riêng light map để xác nhận nền là màu dự kiến |
| Đèn sau làm mất đèn trước | Xóa light map trong vòng lặp hoặc dùng phép ghi đè, nên chỉ còn đóng góp cuối | Chỉ phủ môi trường một lần ngoài vòng lặp; dùng `lighter` cho đóng góp từng đèn và `save()`/`restore()` quanh clip |
| Mọi thứ sáng trắng, mất màu đèn | Cộng quá nhiều nguồn vượt miền biểu diễn hữu hạn; tăng bloom không khôi phục được chi tiết đã bão hòa | Giảm `power`, bán kính phủ hoặc số đèn chồng; nếu phong cách cần miền sáng rộng, chuyển sang pipeline HDR có quản lý màu và tone mapping thay vì gọi Canvas hiện tại là HDR |
| Bóng đi về phía đèn hoặc tia chọn mặt sau | Với phương án kéo bóng, hướng đùn cạnh bị đảo; với raycast, dấu tích có hướng hoặc việc chọn giao xa nhất bị sai | Dùng vector từ nguồn qua đầu cạnh để kéo ra xa; với raycast, kiểm tra `t >= 0`, `0 <= u <= 1` và giữ `t` nhỏ nhất bằng ca tia ngang đơn giản |
| Vật vẽ một nơi nhưng bóng một nơi | Sprite, nguồn và occluder dùng các hệ tọa độ/camera/scale khác nhau, nên dữ liệu che khuất không khớp ảnh | Giữ giao tia trong world space, chỉ biến đổi sang màn hình ở bước vẽ; bật D để so cạnh hồng với mép tường sau mỗi lần thay camera hoặc DPR |
| Ảnh màu đúng nhưng gờ trông lõm, nhất là sau khi lật sprite | Trục Y của normal map hoặc biến đổi hướng normal không khớp engine; chỉ lật ảnh màu không sửa hướng chiếu sáng | Giữ sprite đứng yên, dời đèn qua bốn phía, đối chiếu quy ước nhập normal map và biến đổi normal khi quay/lật; không chữa bằng cách đảo ngẫu nhiên màu ảnh gốc |

## Bài thực hành

Mỗi bài dưới đây là một tình huống riêng, không cần dùng kết quả bài trước. Với bài lập trình, nộp mã hoặc giả mã đủ thể hiện dữ liệu, thứ tự cập nhật và điều kiện kiểm chứng; không cần mở rộng toàn bộ engine.

### Bài 1: tính đóng góp một đèn

Xét một kênh màu: màu gốc \(A=0{,}8\), môi trường \(L_a=0{,}1\), cường độ đèn \(L=0{,}6\), khoảng cách \(d=R/2\), không có emission. Dùng hàm suy giảm bình phương ở mục 3. **Đầu ra:** hệ số suy giảm, màu trước bước chuyển đổi hiển thị khi điểm không bị che và khi bị che hoàn toàn, cùng phép tính. Các giá trị được giả định là tuyến tính, không bão hòa.

### Bài 2: xác minh giao tia

Tia có gốc \((2,3)\), hướng \((1,0)\). Đoạn chắn từ \((8,1)\) đến \((8,7)\). **Đầu ra:** tính \(t\), \(u\) và giao điểm bằng công thức. Nếu thêm đoạn từ \((12,0)\) đến \((12,8)\), chỉ rõ đoạn quyết định biên nhìn thấy và vì sao không chọn đoạn còn lại.

### Bài 3: thêm một bức tường động

Một phòng dùng thế giới 960 × 600 và hình chữ nhật ban đầu `{x:665, y:180, w:95, h:100}`. Cho tường này chuyển động ngang chậm theo `x(t) = 665 + 30 * sin(t)`, với `t` tính bằng giây. **Đầu ra:** mô tả luồng cập nhật để hình ảnh, danh sách góc/cạnh chắn sáng và vùng cấm đặt đèn đều dùng cùng trạng thái mới. Nêu quy tắc và kết quả khi nhận thêm nguồn sáng tại `(710, 220)` lúc `t = 0`, tức nằm trong tường; không chỉ cập nhật `fillRect()`.

### Bài 4: nâng cấp hiệu ứng nhưng không đổi luật

Tạo một vòng sáng tại tọa độ world của mỗi sự kiện nhấn chuột, tồn tại 0,4 giây; bán kính tăng từ 12 lên 72, alpha giảm theo bình phương thời gian còn lại. **Đầu ra:** cấu trúc dữ liệu, quy tắc cập nhật/xóa, bán kính và alpha sau 0,2 giây. Giới hạn tối đa 12 vòng; khi đạt trần, chọn bỏ vòng mới hoặc thay vòng cũ và giải thích lựa chọn. Vòng này chỉ là hình ảnh, không thay đổi ánh sáng để ẩn nấp.

### Bài 5: kế hoạch tối ưu

Giả sử có 24 đèn, 20 đèn đứng yên, 4 đèn chuyển động và các tường đều đứng yên. **Đầu ra:** một kế hoạch gồm dữ liệu có thể cache, điều kiện làm từng cache hết hạn, và hai phép thử có kiểm soát để phân biệt nghẽn giao tia với nghẽn fill rate. Xét riêng việc đổi màu/cường độ, đổi vị trí và thay camera; không kết luận tốc độ tăng cụ thể khi chưa đo.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–5</summary>

1. **Bài 1:** \(F=(1-0{,}5)^2=0{,}25\). Điểm không bị che: \(C=0{,}8(0{,}1+0{,}6\times0{,}25)=0{,}2\). Khi bị che, phần trực tiếp bằng 0 nên \(C=0{,}08\), không phải 0, vì bóng của đèn không xóa ánh sáng môi trường đã giả định.
2. **Bài 2:** \(S=(0,6)\), \(A-L=(6,-2)\); mẫu số bằng 6, nên \(t=36/6=6\), \(u=2/6=1/3\), giao điểm \((8,3)\). Đoạn ở \(x=12\) cho \(t=10\), \(u=3/8\), cũng hợp lệ nhưng xa hơn. Chọn đoạn ở \(x=8\) vì ánh sáng đã bị chặn trước khi tới đoạn sau.
3. **Bài 3:** mỗi bước cập nhật, tính `wall.x` từ `t`, giải quyết nguồn nằm trong vật cản, dựng lại góc/cạnh động rồi mới tính visibility và vẽ từ chính `wall` đó. Có thể giữ cạnh tĩnh riêng để không dựng lại toàn phòng. Tại `t = 0`, tường phủ `[665,760] × [180,280]`; `(710,220)` nằm trong tường, nên có thể chọn **tạm tắt đóng góp trực tiếp của nguồn này trước raycast**, giữ hình ảnh cảnh báo nguồn không hợp lệ, và bật lại khi không còn giao nhau. Giữ emission hay không là quyết định trình bày cần nói rõ. Quy tắc thay thế hợp lệ là đẩy nguồn ra hoặc ngăn tường đi vào, nhưng phải dùng một chính sách nhất quán; không giả vờ raycast từ bên trong cho ra bóng của vật đặc đúng.
4. **Bài 4:** mỗi vòng lưu `{x, y, age:0, life:0.4}`. Dùng `age += dt`, \(q=\operatorname{clamp}(age/life,0,1)\), `radius = 12 + 60 * q`, `alpha = (1 - q) ** 2`; xóa khi `age >= life`. Ở 0,2 giây, \(q=0{,}5\), bán kính 42 và alpha 0,25. Có thể bỏ vòng cũ nhất trước khi thêm vòng thứ 13 để giữ phản hồi mới nhất, vẫn không vượt 12 phần tử. Tạo vòng từ sự kiện nhấn, không từ trạng thái đang giữ chuột mỗi frame; vẽ sau lượt nhân sáng, không thêm nó vào dữ liệu kiểm tra ẩn nấp.
5. **Bài 5:** cache visibility của 20 nguồn tĩnh theo vị trí nguồn và phiên bản occluder; bốn nguồn động cần tính lại khi di chuyển. Cache phần light map tĩnh còn phụ thuộc bán kính, màu, cường độ và không gian render target. Nếu chỉ màu/cường độ đổi, có thể giữ polygon nhưng phải cập nhật phần ảnh liên quan. Đổi vị trí làm hết hạn cả hai; thay camera chỉ đổi phép lấy mẫu nếu cache world-space bao phủ đủ, còn cache screen-space thường phải dựng lại hoặc cập nhật phần lộ ra. Phép thử A: giữ độ phân giải và số đèn, so thời gian dựng polygon khi dùng cache với khi tính lại, đồng thời đo phần render riêng. Phép thử B: giữ cùng polygon và đèn, giảm mỗi chiều light map một nửa, so thời gian render để tìm độ nhạy theo số pixel. Cần đo khung hình thực bằng công cụ trình duyệt/engine vì thời gian gọi API không đồng nghĩa toàn bộ công việc raster đã hoàn tất; các thử nghiệm này giúp khoanh vùng, không bảo đảm tăng tốc cố định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `lighter` và `lighten` không thể thay thế tùy ý cho nhau trong light map nhiều đèn?
2. Một hạt được vẽ rất sáng bằng emission có tự làm sàn xung quanh sáng hơn không? Bloom có thay cho phép kiểm tra vật chắn được không?
3. Normal map làm viên đá trông nổi có tự khiến viên đá đổ bóng lên sàn không? Cần dữ liệu nào khác?
4. Nếu một điểm bị tường che với đèn vàng nhưng không bị che với đèn xanh, nó có bắt buộc đen hoàn toàn không? Hãy nêu các đóng góp còn lại.
5. Vì sao không nên gọi `rayHit()` trong nguyên mẫu là thư viện giao cắt tổng quát khi nó trả `null` cho các đường gần song song?
6. Vì sao UI phải nằm ngoài clip từng đèn và được vẽ bằng `source-over` sau lượt nhân light map?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Câu 1:** `lighter` cộng màu của các lớp chồng nhau, còn `lighten` giữ giá trị sáng hơn theo kênh. Ví dụ hai đóng góp đỏ cùng mức thấp có thể cộng thành đỏ mạnh hơn với `lighter`, nhưng `lighten` không cộng tích lũy như vậy; thay toán tử sẽ đổi mô hình kết hợp đèn.
2. **Câu 2:** không tự chiếu sáng. Emission chỉ thêm màu cho chính hình được vẽ; muốn ảnh hưởng sàn phải thêm đèn hoặc đóng góp vào light map. Bloom chỉ làm loang ảnh sáng, không tự biết đường từ nguồn tới điểm có bị tường chặn hay không.
3. **Câu 3:** không. Normal map thay đổi đáp ứng chiếu sáng cục bộ từ hướng bề mặt; bóng lên vật khác cần occluder hoặc một mô hình che khuất riêng. Phép tích vô hướng với normal cũng không tự cung cấp self-shadowing.
4. **Câu 4:** không bắt buộc đen. Chỉ phần trực tiếp của đèn vàng bị nhân hệ số nhìn thấy bằng 0; ánh sáng môi trường và đóng góp xanh hợp lệ vẫn còn, rồi emission của điểm đó nếu có được cộng sau. Vì vậy không thể trừ một mảng bóng đen chung khỏi tổng mọi đèn.
5. **Câu 5:** giá trị `null` đang gộp cả trường hợp không cắt với trường hợp thuật toán cố ý bỏ qua, gồm đồng thẳng và gần song song. Công cụ tổng quát cần quy ước cho đoạn suy biến, tiếp xúc và nguồn trên cạnh theo quy mô tọa độ; né các đầu vào đó trong demo không phải đã giải quyết chúng.
6. **Câu 6:** UI diễn đạt trạng thái cho người chơi, không phải mặt sàn chịu đèn. Nếu còn clip, một phần chữ có thể biến mất; nếu còn `multiply`, chữ có thể tối hoặc đổi màu theo nền. Khôi phục trạng thái và vẽ cuối giúp UI không phụ thuộc vùng nhìn thấy hay độ sáng cảnh.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được màu gốc, môi trường, từng nguồn trực tiếp và emission khi xem riêng các lớp.
- [ ] Light map được phủ kín bằng màu môi trường đúng một lần trước vòng lặp đèn, không còn alpha/trạng thái khung trước.
- [ ] Vùng nhìn thấy được tính và clip riêng cho từng đèn; điểm bị che với một đèn vẫn nhận được đèn khác hợp lệ.
- [ ] Ca tia ngang cho kết quả giao gần nhất đúng; đã kiểm tra hành vi ở góc và công bố giới hạn song song/đồng thẳng.
- [ ] Nguồn sáng trong tường hoặc sát biên bị từ chối hay xử lý theo một quy tắc xác định trước khi raycast.
- [ ] Vật cản chuyển động cập nhật đồng thời ảnh, góc/cạnh, kiểm tra chứa nguồn và phiên bản cache.
- [ ] Sau mỗi clip và phép trộn đã khôi phục trạng thái; UI đọc được trong cả vùng tối và vùng chồng nhiều đèn.
- [ ] Quy đổi con trỏ từ CSS sang world đúng khi đổi kích thước cửa sổ và DPR; không lấy backing store làm kích thước thế giới.
- [ ] Hạt/vòng hiệu ứng dùng `dt` theo giây, được xóa khi hết hạn và không vượt trần tài nguyên đã chọn.
- [ ] Tắt hiệu ứng trang trí không đổi kết quả luật chơi; thông tin quan trọng không chỉ dựa vào màu/chớp sáng.
- [ ] Đã đo riêng chi phí dựng visibility và render trên thiết bị mục tiêu, kể cả lúc nhiều đèn/hạt chồng nhau; không coi giảm pixel là giảm mọi chi phí CPU.
- [ ] Nếu thêm normal map, đã thử hướng Y, quay/lật sprite và frame animation; không tuyên bố có bóng đổ hay HDR khi pipeline chưa hỗ trợ.

## 11. Kết luận

Ánh sáng 2D là sự phối hợp giữa mô hình màu, dữ liệu che khuất, phép trộn và mục tiêu truyền đạt. Một pipeline nhỏ nhưng rõ ràng thường hữu ích hơn nhiều hiệu ứng chồng chéo:

1. Tách màu gốc, ánh sáng và emission.
2. Chắn sáng cho từng đèn trước khi cộng các nguồn.
3. Dùng occluder đơn giản có chủ đích, cùng hệ tọa độ với thế giới.
4. Giữ UI và phản hồi quan trọng đọc được.
5. Đo chi phí hình học và số pixel riêng; hạ chất lượng hình ảnh không được đổi luật chơi.

## Tài liệu tham khảo

- [MDN: `globalCompositeOperation`](https://developer.mozilla.org/en-US/docs/Web/API/CanvasRenderingContext2D/globalCompositeOperation), tra cứu các toán tử trộn Canvas và ví dụ trực quan.
- [W3C: Compositing and Blending Level 1](https://www.w3.org/TR/compositing-1/), nền tảng về blending và compositing khi cần phân biệt màu với alpha.
- [Godot: 2D lights and shadows](https://docs.godotengine.org/en/stable/tutorials/2d/2d_lights_and_shadows.html), đối chiếu khái niệm đèn, vật chắn, lớp/mặt nạ và normal map trong một engine thực tế. Tên thuộc tính có thể khác giữa phiên bản; hãy mở tài liệu khớp phiên bản dự án.
