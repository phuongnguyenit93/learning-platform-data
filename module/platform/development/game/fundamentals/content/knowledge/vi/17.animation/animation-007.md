# Tạo chuyển động phụ bằng tween và đường cong

> **Trọng tâm bài học:** Thiết kế tween và đường cong như các phép lấy mẫu hữu hạn có hợp đồng về thời gian, quyền ghi, thay thế và kết thúc, không chỉ như một lựa chọn easing. **Nguyên tắc cốt lõi:** Mô phỏng giữ nguồn sự thật; lớp trình bày hợp thành chuyển động phụ từ giá trị cơ sở, bảo vệ vòng đời bằng token và giữ thông tin tĩnh khi người chơi tắt hiệu ứng.

## Mục tiêu học tập

1. Viết hợp đồng tween gồm thuộc tính, đơn vị, nguồn thời gian, giá trị đầu/cuối, thời lượng, độ trễ và quy tắc hủy.
2. Tính giá trị tại một thời điểm bằng thời gian chuẩn hóa và phân biệt easing với đường đi, đường cong dữ liệu và bao biên hiệu ứng.
3. Chọn đường cong theo mục đích giao tiếp; giải thích sự khác nhau giữa liên tục vị trí và liên tục vận tốc khi ngắt tween.
4. Tổ chức lớp trình bày có một chủ sở hữu cho mỗi kênh, thay thế tween cũ mà không giật vị trí và không để thông báo cũ tác động đối tượng mới.
5. Áp dụng chính sách giảm chuyển động, tạm dừng, đổi cảnh và dọn tài nguyên mà không làm mất trạng thái nghiệp vụ.
6. Kiểm tra các biên như thời lượng bằng không, khung hình đến muộn, yêu cầu lặp nhanh và thời gian không hợp lệ bằng chương trình độc lập.

## 1. Bối cảnh và kiến thức đầu vào

Một chiếc lá nghiêng nhẹ khi người chơi đặt chậu, một nhãn tên xuất hiện rồi ổn định, hay một nút bấm trở về kích thước bình thường đều có thể làm trò chơi dễ đọc hơn. Chúng không nhất thiết cần một clip hoạt ảnh dài hoặc mô phỏng lò xo. Ta có thể mô tả điểm bắt đầu, đích đến, khoảng thời gian và đường cong tiến triển, rồi lấy mẫu một tween.

Bài học tập trung vào **chuyển động phụ mang tính trình bày**. Ví dụ xuyên suốt là khu vườn 2D: nhân vật đặt chậu hoa, bộ mô phỏng xác nhận việc đặt chậu, còn lớp hình ảnh làm nhãn tên và chiếc lá phản hồi. Tween không quyết định chậu có tồn tại, không đổi hitbox và không cấp vật phẩm. Nếu tắt toàn bộ chuyển động phụ, luật chơi vẫn phải đúng và thông tin xác nhận vẫn phải có.

Cần biết biến, hàm, đối tượng, vòng lặp cập nhật, số thực, vector cơ bản và sự khác nhau giữa mô phỏng với kết xuất. Chưa cần biết rig, cơ bắp, inverse kinematics hay trình biên tập hoạt ảnh của một engine cụ thể. Ví dụ chính dùng JavaScript chạy bằng Node.js, không cài thư viện, không tạo cửa sổ và không chạy GPU.

## 2. Khi nào nên dùng tween, khi nào không nên

### 2.1. Tween là phép lấy mẫu có thời hạn

Một tween hữu hạn trả lời câu hỏi: “Từ giá trị đang hiển thị, trong khoảng thời gian đã chọn, thuộc tính sẽ đi đến giá trị nào?” Nó phù hợp với đích đến biết được khi bắt đầu, chẳng hạn độ mờ nhãn tên từ 0 đến 1 sau khi người chơi chọn một chậu cây.

Đích có thể được chọn động; không cần biết khi biên soạn tài nguyên. Tài liệu [Tween của Godot 4.5](https://docs.godotengine.org/en/4.5/classes/class_tween.html) mô tả công cụ nội suy thuộc tính bằng script, hỗ trợ việc nối tiếp hoặc chạy song song các đoạn. Đây là một cách triển khai của engine, không phải định nghĩa bắt buộc cho mọi thư viện.

Trong bài, ta xây một bộ lấy mẫu nhỏ để nhìn rõ hợp đồng. Không coi nó là bản sao API Godot, Unity hay một thư viện tween thương mại.

| Nhu cầu | Cách thường phù hợp | Vì sao |
|---|---|---|
| Nút chọn nở nhẹ rồi trở về | Tween hữu hạn | Có điểm kết thúc và biên độ nhỏ |
| Nhãn tên chuyển sang vị trí bố cục mới | Tween từ giá trị đang hiển thị | Đích mới xuất hiện lúc chạy |
| Lá lắc một lần khi đặt chậu | Đường cong bao biên hữu hạn | Cần trở về offset bằng 0 |
| Nhân vật đi theo điều khiển, có va chạm | Bộ điều khiển mô phỏng | Cần quyền quyết định vị trí thật |
| Tóc đu đưa theo vận tốc, liên tục đổi kích thích | Mô hình động lực hoặc bộ lọc có trạng thái | Không có một đích và hạn kết thúc cố định |
| Động tác nhiều khớp có nhịp do họa sĩ biên soạn | Clip hoặc hệ thống hoạt ảnh | Cần quan hệ nhiều track và công cụ chỉnh sửa |
| Camera liên tục bám đối tượng | Bộ điều khiển bám theo | Tween lại từ đầu mỗi frame dễ tạo độ trễ không rõ |

“Có thể tween” không đồng nghĩa “nên tween”. Nếu chuyển động là bằng chứng duy nhất của một kết quả quan trọng, tắt chuyển động sẽ làm người chơi mất thông tin. Hãy giữ nhãn chữ, biểu tượng hoặc trạng thái tĩnh thích hợp.

### 2.2. Chuyển động phụ phải phục vụ một tín hiệu

Với mỗi hiệu ứng, viết trước một câu có thể kiểm tra: “Nhãn hoa vừa được đặt xuất hiện để chỉ rõ chậu được chọn.” Câu này tốt hơn “làm cho sinh động”. Nó giúp loại hiệu ứng thừa và chọn biên độ.

Ta không đặt một ngưỡng mili giây hay số pixel thành chuẩn cho mọi trò chơi. Các thông số trong bài chỉ là dữ kiện của ca học tập. Kích thước màn hình, khoảng cách quan sát, ngữ cảnh, công cụ nhập và sở thích giảm chuyển động đều có thể làm lựa chọn khác đi.

Một phép thử hữu ích là quan sát cùng một thao tác trong hai chế độ: có và không có hiệu ứng. Nếu người chơi chỉ hiểu kết quả trong chế độ có chuyển động, cần cải thiện tín hiệu tĩnh trước, không chỉ tăng độ nảy.

## 3. Hợp đồng toán học: thời gian, giá trị và đường cong

### 3.1. Chuẩn hóa thời gian một lần

Với thời điểm bắt đầu yêu cầu là \(t_0\), độ trễ \(L\ge0\), thời lượng \(D>0\), thời điểm lấy mẫu \(t\), đặt:

\[
 t_s=t_0+L,\qquad
 u=\operatorname{clamp}\left(\frac{t-t_s}{D},0,1\right).
\]

\(u\) không có đơn vị. Giây phải chia cho giây; không lấy timestamp mili giây chia thẳng cho thời lượng giây. Trong suốt thời gian trễ, giá trị giữ ở đầu đoạn. Sau thời điểm kết thúc, đặt chính xác về đích thay vì dựa vào việc cộng dồn một số lượng bước “gần đủ”.

Với hai giá trị vô hướng \(a,b\) và hàm easing \(E\):

\[
 v(t)=(1-E(u))a+E(u)b.
\]

Nếu muốn tween đi đúng từ \(a\) đến \(b\), kiểm tra \(E(0)=0\), \(E(1)=1\). Điều kiện này chưa bảo đảm giá trị ở giữa nằm trong đoạn \([a,b]\). Đường cong overshoot có thể đi vượt; đó là lựa chọn thiết kế, không phải lỗi thời gian.

**Biên thời lượng bằng không:** không chia cho 0. Hợp đồng của chương trình trong bài là chờ hết độ trễ, rồi đặt ngay đến đích ở lần lấy mẫu đầu tiên có \(t\ge t_s\). Nếu cả độ trễ lẫn thời lượng đều bằng 0, yêu cầu có kết quả ngay trong lệnh gọi.

**Biên thời gian đi lùi:** bộ quản lý không nhận mẫu cũ hơn đồng hồ hiện tại. Replay hoặc seek cần một đồng hồ/timeline được thiết kế riêng. Không âm thầm dùng `abs(dt)` vì làm như vậy biến lỗi thứ tự thành chuyển động sai nhưng khó nhận ra.

### 3.2. Không cộng một lượng cố định mỗi frame

Cách `x += 2` trong mỗi frame định nghĩa vận tốc bằng pixel/frame. Màn hình chạy nhiều frame hơn sẽ đi nhanh hơn. Cách `x += speed * dt` hữu ích cho tích phân vận tốc, nhưng vẫn cần quy tắc chặn đích và xử lý sai số nếu mục tiêu là đoạn chuyển trong thời lượng cố định.

Đối với tween hữu hạn, lấy mẫu từ mốc đầu và thời gian hiện tại đơn giản hơn. Một mẫu ở 0,5 giây có cùng kết quả dù trước đó được gọi 15, 30 hay 72 lần. Điều đó không chứng minh hoạt ảnh nhìn như nhau ở mọi tần số: số mẫu hiển thị và hiện tượng giật vẫn khác nhau. Nó chỉ bảo đảm hàm thời gian không phụ thuộc số lần gọi.

Trên web, callback của [`requestAnimationFrame`](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame) cung cấp timestamp để xây thời gian hoạt ảnh; không nên suy thời gian chỉ từ số callback. Đây là nguồn thời gian trình bày, không thay thế giao thức cập nhật vật lý hoặc đồng bộ mạng của game.

### 3.3. Bảng mẫu giúp bắt lỗi dễ hơn lời mô tả

Xét nhãn dịch từ 0 đến 24 pixel trong 0,4 giây, không trễ. Với smoothstep \(E(u)=3u^2-2u^3\):

| Thời gian từ đầu, giây | \(u\) | \(E(u)\) | Vị trí, pixel |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0,1 | 0,25 | 0,15625 | 3,75 |
| 0,2 | 0,5 | 0,5 | 12 |
| 0,3 | 0,75 | 0,84375 | 20,25 |
| 0,4 | 1 | 1 | 24 |
| 0,8 | 1 sau chặn | 1 | 24 |

Bảng này là đáp án của một hàm cụ thể, không phải kết quả benchmark. Nếu chương trình trả 12 ở 0,1 giây, hãy kiểm tra đơn vị và thời lượng trước khi sửa đường cong cho “có vẻ đúng”.

## 4. Chọn đường cong bằng đặc tính, không chỉ bằng tên

### 4.1. Những đường cong tự xây dễ giải thích

Ba hàm dưới đây đủ cho ví dụ:

- Tuyến tính: \(E(u)=u\). Tốc độ không đổi bên trong đoạn; khi nối với đứng yên, vận tốc đổi đột ngột ở hai đầu.
- Smoothstep: \(E(u)=3u^2-2u^3\). Đạo hàm tại 0 và 1 bằng 0; vào và ra mềm cho một đoạn riêng lẻ.
- Out cubic: \(E(u)=1-(1-u)^3\). Đi nhanh lúc đầu và hãm về cuối. Phản hồi xuất hiện sớm, nhưng bắt đầu từ đứng yên vẫn có thay đổi vận tốc.

Cả ba đều đơn điệu trên \([0,1]\) và nằm trong \([0,1]\). Vì vậy khi \(a,b\) nằm trong một miền hợp lệ lồi như alpha từ 0 đến 1, nội suy bằng ba hàm này không tự vượt miền. Điều này không đúng cho mọi easing mang tên “back”, “elastic” hoặc “bounce”. Tên cụ thể và công thức khác nhau giữa thư viện; kiểm tra tài liệu và giá trị mẫu.

| Thuộc tính | Lựa chọn khởi đầu để thử | Ràng buộc cần giữ |
|---|---|---|
| Alpha của nhãn | Smoothstep, không overshoot | Giá trị trong 0–1, không chớp lặp |
| Vị trí của nhãn vừa mở | Out cubic hoặc smoothstep | Không che điều khiển và không đổi vùng tương tác ngoài ý muốn |
| Scale trang trí | Tăng nhỏ rồi trở về | Scale dương, pivot rõ, không làm chữ khó đọc |
| Góc nghiêng lá | Bao biên có dấu, trở về 0 | Radian/độ rõ ràng, không tích lũy vào góc gốc |
| Khoảng cách của vật thể có va chạm | Không giao trực tiếp cho tween trình bày | Mô phỏng vẫn là nguồn sự thật |

### 4.2. Easing không phải đường đi không gian

Một đường đi \(P(s)\) mô tả vị trí theo tham số \(s\). Easing \(E(u)\) mô tả tiến độ theo thời gian. Tổ hợp là \(p(t)=P(E(u))\).

Nếu \(P\) là đoạn thẳng giữa hai điểm và easing tuyến tính thì tốc độ theo quãng đường không đổi trong đoạn. Nếu \(P\) là đường cong Bézier không gian, tăng đều tham số không bảo đảm đi đều theo độ dài cung. Muốn vận tốc không gian gần đều cần thêm ánh xạ độ dài cung hoặc giải pháp phù hợp của engine. Đổi tên biến `t` thành `distance` không tạo ra ánh xạ đó.

Với góc quay, lerp hai số độ cũng chưa đủ. Chuyển từ 350° sang 10° có thể quay 340° nếu không chọn cung ngắn; một cặp quaternion cũng cần phép nội suy và quy ước riêng. Ví dụ JavaScript bên dưới chỉ tween số vô hướng, không tự tuyên bố hỗ trợ quay 3D.

### 4.3. Đừng lấy thẳng tung độ Bézier theo thời gian

Một timing function cubic Bézier có hai đường tham số \(x(s),y(s)\). Để tính tiến độ tại \(u\), cần tìm \(s\) sao cho \(x(s)=u\), rồi lấy \(y(s)\). Lấy luôn \(y(u)\) chỉ đúng trong trường hợp đặc biệt của ánh xạ hoành độ, không phải công thức chung.

[CSS Easing Functions Level 1 của W3C](https://www.w3.org/TR/css-easing-1/) định nghĩa dạng timing function này và ràng buộc hoành độ hai điểm điều khiển trong \([0,1]\). Tung độ có thể tạo giá trị ra ngoài khoảng chuẩn. Khi dùng công cụ CSS để trao đổi đường cong với engine, phải đối chiếu ngữ nghĩa và miền, không chỉ sao chép bốn số vào một API khác.

Bài không triển khai bộ giải Bézier. Ba easing đa thức và đường cong đoạn thẳng trong ví dụ đủ để kiểm tra kiến trúc. Với đường cong biên soạn bằng editor, lấy mẫu dày để nhìn giá trị âm, đỉnh vượt miền hoặc góc gãy trước khi dùng cho thuộc tính nhạy cảm.

### 4.4. Đường cong dữ liệu và bao biên hiệu ứng

Không phải đường cong nào cũng là easing. Đường cong chiều cao chiếc lá theo tiến độ có thể bắt đầu và kết thúc ở 0, với một phần dương và một phần âm:

| \(u\) | Giá trị không đơn vị \(C(u)\) | Offset khi biên độ là 6 px |
|---:|---:|---:|
| 0 | 0 | 0 px |
| 0,2 | 1 | 6 px |
| 0,55 | −0,35 | −2,1 px |
| 1 | 0 | 0 px |

Đây là **bao biên có hình dạng**, không phải easing từ đầu đến cuối. Offset là \(A C(u)\), với \(A\) mang đơn vị pixel. Nếu dùng nó làm `lerp(a,b,C(u))`, giá trị cuối lại về \(a\), không đến \(b\).

Nội suy đoạn thẳng giữa các khóa dễ kiểm tra nhưng vận tốc đổi ở mỗi khóa. Đường cong trơn có thể đẹp hơn sau khi nhìn trực tiếp; không nên gọi đường cong đoạn thẳng này là mô phỏng lò xo. Trong Unity, [`AnimationCurve.Evaluate`](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animationcurve/evaluate) nhận một thời điểm trên trục ngang và trả giá trị của đường cong. Người viết vẫn phải quyết định trục đó là giây hay tiến độ chuẩn hóa, rồi kiểm tra đơn vị và miền đầu ra.

## 5. Tách trạng thái mô phỏng khỏi lớp trang trí

### 5.1. Một kênh, một chủ sở hữu

Nếu Animator, tween, bố cục UI và mã di chuyển cùng ghi vào một transform, kết quả có thể phụ thuộc thứ tự cập nhật. Không cần thêm easing mới để giải quyết lỗi tranh quyền ghi.

Thiết kế cho chậu hoa trong bài:

- `simulationPosition`: vị trí thật, do mô phỏng sở hữu.
- `layoutPosition`: vị trí cơ sở của nhãn, do bố cục sở hữu.
- `leafOffsetY`: offset trang trí, chỉ hệ thống hiệu ứng sở hữu.
- `labelAlpha`, `labelOffsetX`, `labelScale`: các kênh trình bày có tên riêng.
- `renderPosition = simulationPosition + decorativeOffset` cho phần hình ảnh thích hợp.

Hitbox đọc `simulationPosition`, không đọc `renderPosition`. Nếu muốn hình ảnh biến dạng hoặc dịch chuyển đủ lớn để ảnh hưởng cách người chơi tương tác, cần thiết kế lại vùng tương tác và kiểm tra khả năng đọc. “Chỉ là đồ họa” không miễn trách nhiệm nếu hình ảnh khiến người chơi bấm nhầm.

Không cộng offset vào transform đã chứa offset của frame trước. Mỗi frame lấy lại giá trị cơ sở rồi hợp thành một lần. Với scale, xác định phép hợp thành là nhân hay ghi đè; ví dụ `renderScale = authoredScale * effectScale`. Scale hiệu ứng trở về 1, không về 0.

### 5.2. Cộng nhiều hiệu ứng cũng cần quy tắc

Hai nguồn cùng làm lá rung không nên âm thầm cộng thành biên độ gấp đôi không giới hạn. Có thể chọn một trong các chính sách:

1. Thay hiệu ứng hiện tại bằng hiệu ứng mới, bắt đầu từ trạng thái hiện có.
2. Giữ hiệu ứng có ưu tiên cao hơn và bỏ hiệu ứng trang trí thấp hơn.
3. Cộng có ngân sách biên độ tổng, rồi giới hạn trước khi kết xuất.
4. Trộn các đóng góp theo trọng số, với điều kiện chuẩn hóa rõ ràng.

Ví dụ chính dùng chính sách **yêu cầu mới thay kênh cũ** đối với tween vô hướng. Với chiếc lá, ta dùng một pulse hữu hạn ở một thời điểm, không xây bộ trộn nhiều pulse. Hệ thống lớn hơn cần chính sách chống lặp sự kiện, giới hạn số hiệu ứng và theo dõi nguồn phát, không chỉ một danh sách tăng mãi.

### 5.3. Sơ đồ vòng đời của một yêu cầu

```mermaid
flowchart TD
    A["Mô phỏng xác nhận thao tác đặt chậu"] --> B["Giữ thông tin tĩnh: tên chậu và trạng thái"]
    B --> C["Yêu cầu hiệu ứng cho kênh trình bày"]
    C --> D{"Dữ liệu và đồng hồ hợp lệ?"}
    D -->|"Không"| E["Báo lỗi, không thay trạng thái hiện tại"]
    D -->|"Có"| F["Lấy mẫu tween cũ tại thời điểm yêu cầu"]
    F --> G{"Giảm chuyển động đang bật?"}
    G -->|"Có"| H["Đặt trạng thái tĩnh đích, bỏ pulse trang trí"]
    G -->|"Không"| I["Thay token cũ, giữ giá trị hiển thị làm đầu đoạn"]
    I --> J["Lấy mẫu theo đồng hồ đã chọn"]
    J --> K{"Hết thời lượng, bị hủy hoặc rời cảnh?"}
    K -->|"Chưa"| J
    K -->|"Rồi"| L["Chốt giá trị theo chính sách và phát kết quả kết thúc"]
    H --> L
    L --> M["Bộ nhận kiểm tra token và vòng đời trước tác dụng phụ"]
```

Sơ đồ không nói rằng mọi hiệu ứng phải có callback. Trong mã chính, các kết quả kết thúc được xếp vào hàng đợi sự kiện; mã bên ngoài chủ động đọc sau khi lấy mẫu. Cách này tránh callback tùy ý sửa danh sách track ngay trong vòng lặp.

## 6. Ngắt, thay thế và hủy là ba câu hỏi riêng

### 6.1. Thay tween không được dùng giá trị đầu cũ

Nhãn đang đi từ 0 đến 24 px. Sau 0,2 giây smoothstep, nó đang ở 12 px. Nếu người chơi chọn chậu khác và đích mới là −8 px, đoạn mới nên bắt đầu ở 12 px tại chính thời điểm yêu cầu, không bắt đầu lại từ 0.

Thực hiện theo thứ tự:

1. Xác thực toàn bộ yêu cầu mới, kể cả thời gian.
2. Lấy mẫu hệ thống cũ đến thời điểm yêu cầu.
3. Đọc giá trị đang hiển thị của kênh.
4. Kết thúc track cũ với lý do `replaced`.
5. Tạo track mới với `from` bằng giá trị vừa đọc.

Nếu yêu cầu mới sai, không được hủy track cũ trước rồi mới phát hiện `duration = NaN`. Tính nguyên tử ở đây nghĩa là lỗi tham số không gây thay đổi nửa chừng. Nó không phải giao dịch đa luồng hoặc cơ chế khóa mạng.

### 6.2. Không giật vị trí chưa có nghĩa không giật vận tốc

Bắt đầu từ giá trị hiện tại bảo đảm liên tục vị trí, thường gọi là \(C^0\). Nếu đoạn cũ đang chuyển động nhanh mà đoạn mới dùng smoothstep với đạo hàm đầu bằng 0, vận tốc sẽ thay đổi đột ngột.

Với tween vô hướng, vận tốc lý tưởng bên trong đoạn là:

\[
 \frac{dv}{dt}=\frac{b-a}{D}E'(u).
\]

Để giữ vận tốc qua lúc đổi đích cần mô hình có điều kiện vận tốc, chẳng hạn đoạn Hermite được thiết kế phù hợp hoặc bộ điều khiển động lực có trạng thái. Không thể vừa thay tùy ý đích, thời lượng, đạo hàm đầu và công thức easing cố định mà mặc nhiên thỏa mọi điều kiện. Với nhãn nhỏ, \(C^0\) có thể đủ; với vật thể lớn, cần xem trực tiếp và cân nhắc mô hình khác.

Không gọi lại `request` cùng đích trong mỗi frame. Việc liên tục đặt lại thời điểm đầu có thể khiến đoạn không bao giờ hoàn tất và thay đổi đặc tính vận tốc. Chỉ yêu cầu lại khi ý định hoặc đích thực sự đổi, hoặc dùng bộ lọc bám theo nếu mục tiêu di động liên tục.

### 6.3. Hủy phải nói rõ giá trị còn lại

| Chế độ hủy của bài | Giá trị kênh sau hủy | Dùng khi |
|---|---|---|
| `hold` | Giữ giá trị đã lấy mẫu tại thời điểm hủy | Đang chuyển giao quyền sở hữu |
| `snap` | Đặt đến đích của track | Trạng thái đích vẫn cần hiện ngay |
| `reset` | Trở về `from` của track đó | Muốn bỏ riêng đoạn này với một mốc rõ |

`reset` không có nghĩa trở về “giá trị ban đầu của prefab” hoặc “vị trí khi vào cảnh”. Nếu cần mốc tác giả, lưu mốc đó riêng. Sau vài lần thay tween, `from` của track mới chính là giá trị trung gian của lần thay gần nhất.

Hủy không phát `completed`. Đổi sang reduced motion cũng có lý do riêng là `reduced`. Khi xóa chủ sở hữu, dùng `disposed`. Bộ nhận không được coi mọi trạng thái kết thúc là thành công của thao tác gameplay.

### 6.4. Token ngăn lệnh hủy cũ chạm track mới

Nếu dùng lại một nhãn UI, một lệnh hủy đang chờ từ lần mở trước có thể đến sau khi nhãn đã phục vụ lựa chọn mới. Chỉ định danh bằng tên kênh là chưa đủ.

Mỗi yêu cầu trong ví dụ nhận `{channel, id}`. Lệnh hủy chỉ có tác dụng nếu `id` vẫn trùng track hiện tại. Đây là cơ chế thế hệ đơn giản trong cùng một bộ quản lý. Khi tái sử dụng toàn bộ entity hoặc thay cảnh, cần thêm kiểm tra vòng đời đối tượng ở hệ thống tích hợp; token số cục bộ không tự giải quyết mọi dạng pooling hoặc bất đồng bộ.

## 7. Đồng hồ, giảm chuyển động và vòng đời

### 7.1. Chọn đồng hồ trước khi chọn đường cong

Hiệu ứng gắn với thế giới có thể dùng thời gian game bị dừng khi pause. Menu pause lại có thể cần thời gian UI vẫn chạy. Hai nhóm không nhất thiết dùng chung một bộ quản lý tween.

Ví dụ nhận **thời gian tuyệt đối tính bằng giây trên đồng hồ trình bày do bên gọi sở hữu**. Nó không tự đọc `Date.now()`, không tự biết time scale và không cắt `dt` lớn. Nếu một frame đến muộn, nó lấy mẫu đúng thời điểm mới và có thể đi thẳng đến cuối. Đây là lựa chọn phù hợp để minh họa đoạn hữu hạn, không phải chính sách mặc định cho mọi hiệu ứng.

Khi ứng dụng trở lại từ nền, chọn rõ:

- Đồng hồ UI đã tiếp tục chạy: nhãn ngắn có thể xuất hiện ở trạng thái cuối.
- Đồng hồ game đã dừng: giữ tiến độ bằng cách không tăng đồng hồ game.
- Muốn bỏ hiệu ứng trang trí quá hạn: hủy có lý do và phục hồi trạng thái tĩnh.

Cắt mỗi `dt` xuống 0,05 giây nhưng vẫn tuyên bố thời lượng là thời gian thực sẽ làm hai hợp đồng mâu thuẫn. Có thể cắt để bảo vệ một mô phỏng, nhưng phải nói đồng hồ tích lũy sau cắt là đồng hồ nào và ảnh hưởng đến các hệ thống khác ra sao.

### 7.2. Giảm chuyển động không chỉ là rút ngắn thời lượng

Thay mọi hiệu ứng bằng cùng một chuyển động nhanh hơn có thể vẫn gây khó chịu hoặc làm tín hiệu khó theo dõi. Với khu vườn này, chính sách là:

- Bỏ dịch chuyển phụ và pulse chiếc lá.
- Giữ nhãn tên, viền chọn và trạng thái xác nhận tĩnh.
- Đối với tween chuyển trạng thái UI đang chạy, đặt đến trạng thái đích một lần.
- Không phát lại hiệu ứng đã bỏ khi người chơi tắt reduced motion sau đó.
- Cho phép đổi tùy chọn ngay trong phiên; không buộc chơi lại màn để có hiệu lực.

Trên web, [`prefers-reduced-motion`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion) cho biết một sở thích của người dùng có thể được dùng làm mặc định. Game vẫn nên có điều khiển phù hợp trong sản phẩm và phản hồi khi tùy chọn thay đổi. Không suy diễn sở thích đó thành chẩn đoán hoặc bảo đảm y tế.

Tài liệu [WAI về Animation from Interactions, WCAG 2.2 SC 2.3.3](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html) giải thích việc cho phép tắt chuyển động tương tác không thiết yếu trên web. Bài vận dụng nguyên tắc quyền kiểm soát chuyển động cho ca thiết kế game, không tuyên bố chương trình này chứng nhận tuân thủ toàn bộ WCAG hay mọi nền tảng.

### 7.3. Xóa đối tượng phải chấm dứt quyền ghi

Một tween giữ tham chiếu đối tượng đã rời cảnh có thể gây lỗi, cập nhật nhầm đối tượng pooled hoặc giữ tài nguyên không cần thiết. Lúc rời cảnh, hủy/dừng bộ quản lý hoặc nhóm track thuộc cảnh đó, bỏ đăng ký listener và chặn kết quả cũ bằng vòng đời.

Trong Godot, phải đọc đúng hợp đồng tạo và gắn Tween với node của phiên bản đang dùng; đừng giữ một tween cũ rồi xem nó như clip có thể phát lại tùy ý. Trong mã tự viết của bài, `dispose` chặn mọi lần lấy mẫu/yêu cầu sau đó. Cả hai cách đều nhằm làm quyền sở hữu rõ ràng; chúng không có API hay hành vi chi tiết giống nhau.

## 8. Ví dụ hoàn chỉnh: nhãn chậu hoa và chiếc lá phản hồi

### 8.1. Đầu vào và đầu ra

Dữ liệu tự xây cho ca học tập:

| Mục | Giá trị và đơn vị |
|---|---|
| Vị trí thật của chậu | `(100, 60)` đơn vị world của mô phỏng, không đổi bởi hiệu ứng |
| Offset nhãn lúc đầu | `offsetX = 0` pixel UI |
| Alpha nhãn lúc đầu | `alpha = 0`, không đơn vị |
| Scale hiệu ứng lúc đầu | `scale = 1`, nhân với scale do họa sĩ đặt |
| Nhãn xuất hiện | Alpha 0 → 1, 0,2 giây, smoothstep |
| Nhãn chuyển bố cục | Offset 0 → 24 px, 0,4 giây, smoothstep |
| Chọn chậu khác | Tại 0,2 giây, đổi đích offset thành −8 px trong 0,2 giây |
| Pulse chiếc lá | 0,5 giây, biên độ 6 px, bốn khóa ở mục 4.4 |
| Giảm chuyển động | Đích tĩnh được giữ; pulse trả 0 |

Đầu ra cần kiểm chứng là các mẫu số, số sự kiện kết thúc và việc vị trí mô phỏng không thay đổi. Không có yêu cầu chụp màn hình hoặc đo GPU trong chương trình này.

Bốn quyết định quan trọng:

1. **Tách nhãn khỏi vị trí chậu:** chọn lại một nhãn không dời collider của chậu hay nhân vật.
2. **Lấy mẫu cũ trước khi đổi đích:** ở 0,2 giây, offset phải là 12 px; đoạn mới bắt đầu ở 12, không nhảy về 0.
3. **Phân biệt bao biên với đích:** pulse chiếc lá trở về offset 0, còn alpha phải giữ 1 sau khi hoàn tất.
4. **Kết thúc có lý do:** `replaced`, `cancelled`, `reduced`, `disposed` không được biến thành một lần cấp thêm vật phẩm hoặc mở khóa thao tác.

Các nhánh ngoại lệ cũng là một phần ca: thời lượng 0 có xử lý riêng; dữ liệu không hữu hạn bị từ chối trước khi ghi; token cũ không hủy track mới; sau dispose mọi quyền cập nhật bị chặn. Những nhánh này giúp phân biệt một demo chỉ đẹp trong đường đi thuận với một hợp đồng có thể tích hợp.

### 8.2. Chương trình độc lập có kiểm thử

Sao chép toàn bộ khối sau vào một file JavaScript rồi chạy bằng Node.js. Trong bài này, các kiểm thử chỉ tính toán số và vòng đời; không kiểm chứng cảm giác chuyển động, tương phản chữ hay khả năng tương tác thực trên màn hình.

```javascript
"use strict";

const clamp01 = x => Math.max(0, Math.min(1, x));
const easing = Object.freeze({
  linear: u => u,
  smooth: u => u * u * (3 - 2 * u),
  outCubic: u => 1 - (1 - u) ** 3
});
const mix = (a, b, w) => (1 - w) * a + w * b;

function finite(x, name) {
  if (!Number.isFinite(x)) throw new TypeError(name + " must be finite");
  return x;
}
function nonnegative(x, name) {
  finite(x, name);
  if (x < 0) throw new RangeError(name + " must be >= 0");
  return x;
}

// A data curve, not necessarily an endpoint-to-endpoint easing.
function makeCurve(keys) {
  if (!Array.isArray(keys) || keys.length < 2) {
    throw new TypeError("at least two keys required");
  }
  const copy = keys.map((pair, i) => {
    if (!Array.isArray(pair) || pair.length !== 2) {
      throw new TypeError("each key must be [time, value]");
    }
    const [t, value] = pair;
    finite(t, "key time");
    finite(value, "key value");
    if (t < 0 || t > 1 || (i > 0 && t <= keys[i - 1][0])) {
      throw new RangeError("key times must strictly increase in [0,1]");
    }
    return Object.freeze([t, value]);
  });
  if (copy[0][0] !== 0 || copy.at(-1)[0] !== 1) {
    throw new RangeError("curve must cover 0 through 1");
  }
  return u => {
    finite(u, "curve input");
    const x = clamp01(u);
    if (x === 0) return copy[0][1];
    for (let i = 1; i < copy.length; ++i) {
      if (x <= copy[i][0]) {
        const [ta, va] = copy[i - 1];
        const [tb, vb] = copy[i];
        return mix(va, vb, (x - ta) / (tb - ta));
      }
    }
    return copy.at(-1)[1];
  };
}

class Tweens {
  constructor(initial) {
    this.values = {};
    for (const [key, value] of Object.entries(initial)) {
      if (!/^[a-zA-Z][a-zA-Z0-9_]*$/.test(key)) {
        throw new TypeError("invalid channel name");
      }
      finite(value, "initial value");
      Object.defineProperty(this.values, key, {
        value, writable: true, enumerable: true, configurable: false
      });
    }
    this.tracks = new Map();
    this.events = [];
    this.time = 0;
    this.nextId = 1;
    this.reduced = false;
    this.disposed = false;
  }

  checkTime(now) {
    if (this.disposed) throw new Error("manager disposed");
    nonnegative(now, "time");
    if (now < this.time) throw new RangeError("time moved backwards");
  }

  emit(track, reason) {
    this.events.push(Object.freeze({
      channel: track.channel, id: track.id, reason
    }));
  }

  tick(now) {
    this.checkTime(now);
    this.time = now;
    for (const [channel, track] of this.tracks) {
      if (now < track.start) continue;
      const u = track.duration === 0
        ? 1 : clamp01((now - track.start) / track.duration);
      if (u === 1) {
        this.values[channel] = track.to; // exact endpoint
        this.tracks.delete(channel);
        this.emit(track, "completed");
      } else {
        this.values[channel] = mix(track.from, track.to, track.ease(u));
      }
    }
    return { ...this.values };
  }

  request(channel, to, options = {}, now = this.time) {
    const { duration = 0.3, delay = 0, ease = "smooth" } = options;
    this.checkTime(now);
    if (!Object.hasOwn(this.values, channel)) {
      throw new RangeError("unknown channel");
    }
    finite(to, "target");
    nonnegative(duration, "duration");
    nonnegative(delay, "delay");
    if (!Object.hasOwn(easing, ease)) throw new RangeError("unknown easing");
    const start = now + delay;
    if (!Number.isFinite(start + duration)) {
      throw new RangeError("timeline endpoint overflow");
    }
    // All validation above: a rejected request does not advance the manager.
    this.tick(now);
    const old = this.tracks.get(channel);
    if (old) {
      this.tracks.delete(channel);
      this.emit(old, "replaced");
    }
    const track = {
      channel, id: this.nextId++, from: this.values[channel], to,
      start, duration, ease: easing[ease]
    };
    if (this.reduced || (duration === 0 && delay === 0)) {
      this.values[channel] = to;
      this.emit(track, this.reduced ? "reduced" : "completed");
    } else {
      this.tracks.set(channel, track);
    }
    return Object.freeze({ channel, id: track.id });
  }

  cancel(handle, now = this.time, mode = "hold") {
    if (!handle || typeof handle.channel !== "string" ||
        !Number.isSafeInteger(handle.id) || handle.id < 1) {
      throw new TypeError("invalid handle");
    }
    if (!["hold", "snap", "reset"].includes(mode)) {
      throw new RangeError("unknown cancel mode");
    }
    this.checkTime(now);
    this.tick(now);
    const track = this.tracks.get(handle.channel);
    if (!track || track.id !== handle.id) return false;
    if (mode === "snap") this.values[track.channel] = track.to;
    if (mode === "reset") this.values[track.channel] = track.from;
    this.tracks.delete(track.channel);
    this.emit(track, "cancelled");
    return true;
  }

  setReduced(flag, now = this.time) {
    if (typeof flag !== "boolean") throw new TypeError("boolean required");
    this.checkTime(now);
    this.tick(now);
    this.reduced = flag;
    if (flag) {
      for (const track of this.tracks.values()) {
        this.values[track.channel] = track.to;
        this.emit(track, "reduced");
      }
      this.tracks.clear();
    }
  }

  drain() {
    return this.events.splice(0);
  }

  dispose(now = this.time) {
    this.checkTime(now);
    this.tick(now);
    for (const track of this.tracks.values()) this.emit(track, "disposed");
    this.tracks.clear();
    this.disposed = true;
  }
}

const leafCurve = makeCurve([[0, 0], [0.2, 1], [0.55, -0.35], [1, 0]]);
function leafOffset(start, now, duration, amplitude, reduced = false) {
  nonnegative(start, "pulse start");
  nonnegative(now, "pulse time");
  nonnegative(duration, "pulse duration");
  nonnegative(amplitude, "amplitude");
  if (amplitude > 12) throw new RangeError("demo amplitude budget is 12 px");
  if (typeof reduced !== "boolean") throw new TypeError("boolean required");
  if (reduced || duration === 0 || now < start || now >= start + duration) return 0;
  return amplitude * leafCurve((now - start) / duration);
}

// Tiny test harness: no browser, engine or GPU.
let checks = 0;
function assert(ok, message) {
  checks++;
  if (!ok) throw new Error(message);
}
function near(actual, expected, message) {
  assert(Math.abs(actual - expected) <= 1e-9, message);
}
function rejects(fn, message) {
  let threw = false;
  try { fn(); } catch { threw = true; }
  assert(threw, message);
}

// Endpoints, range and monotonicity of the three chosen easing functions.
for (const [name, curve] of Object.entries(easing)) {
  near(curve(0), 0, name + " start");
  near(curve(1), 1, name + " end");
  let previous = -Infinity;
  for (let i = 0; i <= 1000; i++) {
    const v = curve(i / 1000);
    assert(v >= 0 && v <= 1, name + " range");
    assert(v + 1e-12 >= previous, name + " monotone");
    previous = v;
  }
}

// Same absolute time, different prior sample counts.
for (const fps of [30, 60, 144]) {
  const manager = new Tweens({ x: 0 });
  manager.request("x", 10, { duration: 1 }, 0);
  for (let i = 0; i <= Math.floor(fps * 0.5); i++) manager.tick(i / fps);
  near(manager.tick(0.5).x, 5, "same value at half time");
  near(manager.tick(1).x, 10, "exact endpoint");
  manager.tick(9);
  assert(manager.drain().length === 1, "completion emitted once");
}

const garden = new Tweens({ offsetX: 0, alpha: 0, scale: 1 });
garden.request("alpha", 1, { duration: 0.2 }, 0);
const oldHandle = garden.request("offsetX", 24, { duration: 0.4 }, 0);
near(garden.tick(0.1).offsetX, 3.75, "quarter-time position");
near(garden.tick(0.2).offsetX, 12, "old tween sampled before replacement");
const newHandle = garden.request("offsetX", -8, { duration: 0.2 }, 0.2);
near(garden.values.offsetX, 12, "replacement preserves value");
near(garden.tick(0.3).offsetX, 2, "halfway to new target");
assert(garden.cancel(oldHandle, 0.3) === false, "old token cannot cancel new track");
near(garden.tick(0.4).offsetX, -8, "replacement target");
near(garden.values.alpha, 1, "alpha remains visible");
assert(garden.cancel(newHandle, 0.4) === false, "already completed is not cancelled");
const gardenEvents = garden.drain();
assert(gardenEvents.filter(e => e.reason === "replaced").length === 1, "one replacement");
assert(gardenEvents.filter(e => e.reason === "completed").length === 2, "two completions");

// Cancel policies and replacement reset origin.
for (const [mode, expected] of [["hold", 5], ["snap", 10], ["reset", 0]]) {
  const m = new Tweens({ x: 0 });
  const h = m.request("x", 10, { duration: 1 }, 0);
  assert(m.cancel(h, 0.5, mode), "active cancellation");
  near(m.tick(2).x, expected, "cancel value: " + mode);
  const events = m.drain();
  assert(events.length === 1 && events[0].reason === "cancelled", "not completed");
}
const reset = new Tweens({ x: 0 });
reset.request("x", 10, { duration: 1 }, 0);
const resetHandle = reset.request("x", 20, { duration: 1 }, 0.5);
reset.cancel(resetHandle, 0.75, "reset");
near(reset.values.x, 5, "reset uses current track from, not prefab origin");

// Delayed instantaneous assignment and late frames.
const delayed = new Tweens({ alpha: 0 });
delayed.request("alpha", 1, { duration: 0, delay: 0.2 }, 0);
near(delayed.tick(0.199).alpha, 0, "delay holds initial value");
near(delayed.tick(0.2).alpha, 1, "zero duration at scheduled time");
delayed.tick(30);
assert(delayed.drain().length === 1, "late samples do not repeat completion");
const instant = new Tweens({ x: 0 });
instant.request("x", 7, { duration: 0 }, 0);
near(instant.values.x, 7, "immediate assignment");

// A rejected request leaves clock, current value and active track intact.
const invalid = new Tweens({ x: 0 });
invalid.request("x", 10, { duration: 1 }, 0);
const before = JSON.stringify([invalid.time, invalid.values, [...invalid.tracks]]);
rejects(() => invalid.request("x", 99, { duration: NaN }, 0.4), "NaN duration");
rejects(() => invalid.request("x", 99, { delay: -1 }, 0.4), "negative delay");
rejects(() => invalid.request("x", Infinity, {}, 0.4), "infinite target");
rejects(() => invalid.request("unknown", 1, {}, 0.4), "unknown channel");
rejects(() => invalid.request("x", 1, { ease: "missing" }, 0.4), "unknown easing");
rejects(() => invalid.request("x", 1, { duration: Number.MAX_VALUE }, Number.MAX_VALUE), "overflow");
assert(before === JSON.stringify([invalid.time, invalid.values, [...invalid.tracks]]), "invalid is atomic");
invalid.tick(0.5);
rejects(() => invalid.tick(0.4), "backwards clock");
rejects(() => invalid.tick(Infinity), "nonfinite clock");

const reduced = new Tweens({ x: 0 });
reduced.request("x", 10, { duration: 1 }, 0);
reduced.setReduced(true, 0.25);
near(reduced.values.x, 10, "reduced motion settles to target");
assert(reduced.drain()[0].reason === "reduced", "separate reduced reason");
reduced.request("x", 3, { duration: 5, delay: 1 }, 0.25);
near(reduced.values.x, 3, "new reduced request is immediate");
reduced.setReduced(false, 0.5);
assert(reduced.tracks.size === 0, "no replay after preference restored");

// Pure decorative sampling never changes the simulation base.
const base = Object.freeze({ x: 100, y: 60 });
near(leafOffset(0, 0.1, 0.5, 6), 6, "positive pulse peak");
near(leafOffset(0, 0.275, 0.5, 6), -2.1, "negative pulse key");
near(leafOffset(0, 0.5, 0.5, 6), 0, "pulse endpoint");
near(leafOffset(0, 0.1, 0.5, 6, true), 0, "reduced pulse removed");
near(leafOffset(1, 0.1, 0.5, 6), 0, "before pulse");
near(leafOffset(0, 0.1, 0, 6), 0, "zero duration pulse");
const rendered = { x: base.x, y: base.y + leafOffset(0, 0.1, 0.5, 6) };
near(rendered.y, 66, "compose once from base");
near(base.y, 60, "simulation untouched");
rejects(() => leafOffset(0, 0.1, 0.5, 13), "amplitude budget");
rejects(() => makeCurve([[0, 0], [0.5, 1], [0.5, 0], [1, 0]]), "duplicate key time");
rejects(() => makeCurve([[0.1, 0], [1, 1]]), "missing zero endpoint");
const originalKeys = [[0, 0], [1, 1]];
const copiedCurve = makeCurve(originalKeys);
originalKeys[1][1] = 100;
near(copiedCurve(0.5), 0.5, "curve owns copied data");

const gone = new Tweens({ x: 0 });
gone.request("x", 1, { duration: 1 }, 0);
gone.dispose(0.2);
assert(gone.drain()[0].reason === "disposed", "dispose terminal reason");
rejects(() => gone.tick(0.3), "no updates after dispose");
rejects(() => gone.request("x", 2, {}, 0.3), "no new tracks after dispose");

console.log(JSON.stringify({
  checks,
  gardenFinal: garden.values,
  terminalReasons: gardenEvents.map(e => e.reason),
  rendered,
  simulation: base
}, null, 2));
```

### 8.3. Đọc kết quả thay vì chỉ nhìn chữ PASS

Phần kết quả cần có `gardenFinal.offsetX = -8`, `alpha = 1`, `scale = 1`. Hai vị trí `rendered.y = 66` và `simulation.y = 60` cố ý khác nhau. Danh sách lý do của ca nhãn là `completed`, `replaced`, `completed`: alpha hoàn tất, tween offset cũ bị thay, tween offset mới hoàn tất. Một lệnh hủy bằng token cũ không sinh thêm sự kiện.

Số `checks` được in từ bộ đếm trong chương trình; nếu thêm kiểm thử, số đó thay đổi. Không dùng số lượng assertion làm thước đo chất lượng duy nhất. Kiểm thử 1.001 mẫu trên mỗi easing kiểm tra miền và tính đơn điệu tại các mẫu đó; chứng minh toán học đạo hàm vẫn là lập luận riêng. Chương trình không đo độ mượt cảm nhận, thời gian GPU hay khả năng tiếp cận của giao diện thật.

### 8.4. Những giới hạn có chủ ý của bộ quản lý

`values`, `tracks` được công khai để người học quan sát; mã sản phẩm nên đóng gói quyền ghi. Ví dụ không hỗ trợ vector, quaternion, chuỗi nhiều đoạn, sự kiện ở giữa timeline, seek ngược, vòng lặp vô hạn hoặc đa luồng. `id` là số tăng dần trong vòng đời manager, không phải định danh bền vững toàn hệ thống; sản phẩm sống rất lâu có thể cần kiểm tra giới hạn số nguyên an toàn hoặc dùng cơ chế định danh khác.

Hàng đợi sự kiện phải được `drain` định kỳ. Nếu không đọc và bỏ kết quả không cần dùng, bộ nhớ hàng đợi vẫn tăng dù số track hoạt động đã về 0. Khi dispose, bên tích hợp đọc/bỏ các kết quả cuối và giải phóng manager. Không giữ manager chỉ vì muốn lưu lịch sử hiệu ứng; nếu cần lịch sử gỡ lỗi, dùng bộ đệm có giới hạn.

Khi gọi `cancel` ở đúng thời điểm track đã hoàn tất, `tick` trước đó đã chốt `completed`; `cancel` trả `false`. Nếu sản phẩm muốn thao tác hủy thắng ngay cả tại mốc kết thúc, phải thay hợp đồng thứ tự và toàn bộ kiểm thử liên quan. Không để thứ tự phụ thuộc tình cờ vào tốc độ máy.

## 9. Nối tiếp, song song và tích hợp vào engine

### 9.1. Thời điểm logic không nên trôi theo khung hình muộn

Giả sử tăng scale từ 1 lên 1,08 trong 0,12 giây rồi về 1 trong 0,18 giây. Tổng thời lượng dự kiến là 0,30 giây. Nếu chờ callback hoàn tất được nhận ở frame 0,15 rồi mới bắt đầu đoạn về, tổng thực tế sẽ là 0,33 giây.

Hai kiểu thiết kế đều có thể có lý do, nhưng phải phân biệt:

- **Timeline theo lịch:** đoạn sau bắt đầu ở 0,12, lấy mẫu dựa trên thời gian lịch. Frame muộn không dời lịch. Một bộ lấy mẫu đoạn ghép thuần theo `elapsed` rất hợp cho pulse trang trí.
- **Chuỗi tác vụ theo hoàn thành quan sát:** đoạn sau bắt đầu khi hệ thống nhận kết quả đoạn trước. Thời gian tổng có thể dài hơn. Phù hợp khi giữa các đoạn cần xử lý ngoài timeline và thời điểm quan sát chính là mốc mong muốn.

Đừng dùng hàng đợi `completed` trong ví dụ để tuyên bố rằng đã xây timeline nhiều đoạn không trôi. Nó chỉ cung cấp vòng đời một track. Với pulse chiếc lá, hàm thuần lấy mẫu cả bao biên nên không bị dời các khóa theo callback.

Chạy song song alpha và offset ở ví dụ không có xung đột vì chúng là hai kênh khác nhau. Chạy song song hai tween đều ghi `offsetX` vẫn phải giải quyết quyền sở hữu. Thêm `parallel` không phải lời giải cho hai chủ ghi.

### 9.2. Checklist ánh xạ khi dùng công cụ có sẵn

Tài liệu engine là nơi tra API; hợp đồng sản phẩm vẫn cần người viết xác định. Trước khi thay bộ quản lý tự xây bằng công cụ có sẵn, lập bảng:

| Câu hỏi | Quyết định cần ghi |
|---|---|
| Đơn vị thời gian | Giây hay mili giây; thời gian game hay UI |
| Giá trị đầu | Chụp khi tạo, khi hết trễ hay khi bắt đầu phát |
| Đổi đích | Tạo tween mới, retarget hay sửa track; có giữ vận tốc không |
| Hủy | Giữ hiện tại, đến đích hay phục hồi; có gọi completion không |
| Quyền ghi | Animator, layout, physics hay tween đang sở hữu thuộc tính |
| Vòng đời | Khi node bị xóa, scene đổi hoặc entity pooled thì điều gì kết thúc |
| Đường cong | Đầu vào/đầu ra chuẩn hóa thế nào; có clamp hay overshoot |
| Reduced motion | Tắt chuyển động phụ mà giữ thông tin và trạng thái cuối |

Với Godot 4.5, đọc cụ thể việc tạo Tween qua scene/node, `kill`, thứ tự các Tweener và cách gắn với vòng đời node trước khi dùng. Với Unity, `AnimationCurve` là công cụ đánh giá đường cong, không tự tạo một scheduler hoặc chính sách hủy. Hai API không thay thế trực tiếp nhau.

Đừng tween thuộc tính layout tự tính lại mỗi frame. Có thể đặt phần hình ảnh vào một node/đối tượng con để layout quản lý phần cha còn hiệu ứng quản lý offset con. Cũng cần kiểm tra pivot: scale quanh góc trên trái tạo cảm giác dịch vị trí dù số `position` không đổi.

### 9.3. Thứ tự cập nhật đề nghị cho ca khu vườn

1. Mô phỏng xử lý thao tác và tạo kết quả đặt chậu đúng một lần.
2. Lớp trình bày đọc kết quả, cập nhật nhãn/viền tĩnh, lọc sự kiện trùng nếu nguồn có thể phát lại.
3. Bố cục tính vị trí cơ sở theo kích thước viewport hiện tại.
4. Bộ hiệu ứng nhận yêu cầu mới, lấy mẫu theo đồng hồ đã chọn.
5. Hợp thành offset/scale một lần vào hình ảnh, không ghi ngược vào mô phỏng.
6. Kết xuất; sau đó đọc/bỏ kết quả kết thúc tại điểm an toàn đã chọn của hệ thống.

Điểm đọc hàng đợi có thể khác theo engine. Điều cần giữ là không để callback cũ tùy ý chen vào giữa bước lặp và làm thay đổi quyền ghi mà không có quy tắc. Nếu kết quả hiệu ứng chỉ dùng để dọn đối tượng trang trí, bảo vệ bằng token và vòng đời; nếu dùng cho gameplay, xem lại tại sao gameplay phải chờ một hiệu ứng có thể bị tắt.

## 10. Lỗi thường gặp và cách sửa

Một biểu đồ giá trị theo thời gian thường chỉ ra lỗi nhanh hơn thay easing ngẫu nhiên. Ghi đủ `channel`, `id`, nguồn yêu cầu, `from`, `to`, `start`, `duration`, đồng hồ và lý do kết thúc. Trong bản phát hành, tránh log mọi frame hoặc lưu vô hạn. Với thử nghiệm nội bộ, dùng bộ đệm vòng hoặc capture ngắn có mục đích.

| Triệu chứng | Nguyên nhân có thể kiểm tra | Cách sửa cụ thể |
|---|---|---|
| Nhãn đi nhanh hơn trên máy tần số cao | Cộng pixel mỗi frame | Lấy mẫu từ timestamp hoặc dùng thời gian đúng đơn vị |
| Nhãn nhảy về đầu khi đổi lựa chọn | Retarget dùng giá trị prefab | Lấy mẫu track cũ tại thời điểm yêu cầu rồi chụp giá trị hiện tại |
| Dừng nhẹ rồi lại tăng tốc mỗi frame | Tạo tween mới liên tục | Chỉ tạo khi ý định đổi hoặc chuyển sang bộ lọc bám theo |
| Alpha âm hoặc lớn hơn 1 | Dùng curve overshoot cho thuộc tính giới hạn | Chọn curve trong miền hoặc giới hạn có chủ đích và kiểm tra hình ảnh |
| Vật thể trôi khỏi collider | Tween ghi transform mô phỏng | Tách child render/offset trình bày, physics giữ nguồn sự thật |
| Vị trí tăng dần dù pulse đã kết thúc | Cộng offset vào kết quả frame trước | Luôn hợp thành từ base sạch của frame hiện tại |
| Hiệu ứng cũ hủy hiệu ứng mới | Chỉ định danh bằng kênh | Kiểm tra token/thế hệ và vòng đời trước hủy/dọn |
| Đổi cảnh vẫn có cập nhật nhãn | Listener hoặc tween còn tham chiếu | Dispose nhóm chủ sở hữu và bỏ listener lúc rời cảnh |
| Đoạn nối bị dài sau frame rớt | Lịch đoạn sau tính từ callback nhận muộn | Lấy mẫu timeline theo mốc lịch nếu đó là hợp đồng cần có |
| Nút không còn dễ bấm khi scale | Hiển thị và hit region lệch hoặc layout tranh ghi | Giữ vùng tương tác ổn định phù hợp, kiểm tra pivot và node con |
| Tắt chuyển động làm mất xác nhận | Thông tin chỉ tồn tại trong pulse | Giữ nhãn/biểu tượng/trạng thái tĩnh độc lập |
| Bộ nhớ tăng dù không còn track | Không drain sự kiện hoặc không dọn listener | Giới hạn lịch sử, đọc/bỏ sự kiện, đo số chủ sở hữu còn sống |

Để kiểm tra hiệu năng, tạo tải đại diện có số lượng đối tượng/hiệu ứng rõ ràng, đo CPU trước và sau, theo dõi cấp phát và số track sống. Không kết luận “tween luôn nhẹ” từ một phép nội suy số. Ghi transform, cập nhật layout, material, batching hoặc upload dữ liệu có thể mới là chi phí đáng kể trong cảnh thật.

Đừng tối ưu bằng cách bỏ mọi kiểm tra biên trước khi đo. Có thể xác thực tài nguyên đường cong một lần khi tải, cache dữ liệu hoặc tái sử dụng cấu trúc có kiểm soát. Pooling chỉ an toàn khi reset token, giá trị cơ sở, listener và trạng thái kết thúc; nó không tự động là cải tiến.

Các phép đo trên máy phát triển không thay thế thử nghiệm bản build trên thiết bị đích. Hệ thống số đúng vẫn có thể tạo chữ bị mờ khi scale, hiệu ứng che nội dung hoặc chuyển động gây khó chịu. Những điều này cần quan sát tự nguyện với quyền tắt hiệu ứng, không cố kích thích triệu chứng để “đo sức chịu”.

## 11. Bài thực hành

Mỗi bài độc lập, dùng một bộ quản lý mới trừ khi đề ghi khác. Đầu ra phải gồm kết quả số hoặc chuỗi sự kiện và một câu giải thích. Không cần engine để giải các bài 1–5. Bài 6 là kế hoạch tích hợp; không tuyên bố có kết quả người dùng thật nếu chưa thực hiện.

### Bài 1 — Phân biệt thời gian chuẩn hóa với giá trị

Một nhãn từ 4 đến 20 px, bắt đầu tại `t0 = 2` giây, trễ 0,2 giây, thời lượng 0,8 giây. Dùng smoothstep của bài. Tính giá trị tại `t = 2,1`, `2,4`, `2,6`, `3,0` giây. Nêu cách xử lý nếu thời lượng đổi thành 0 nhưng vẫn giữ độ trễ.

### Bài 2 — Retarget và token cũ

Kênh `x` bắt đầu ở 0. Tại 0 giây yêu cầu đến 10 trong 1 giây, smoothstep, không trễ. Tại 0,5 giây yêu cầu mới đến 9 trong 0,5 giây, cùng easing. Sau đó gọi hủy bằng token của yêu cầu đầu ở 0,75 giây, chế độ `snap`.

Tính `x` ngay sau thay, tại 0,75 và 1 giây. Lệnh hủy cũ trả gì? Có những lý do kết thúc nào sau khi lấy mẫu tới 1 giây? Không gộp sự kiện của các ví dụ khác vào bài này.

### Bài 3 — Một đường cong không phải easing

Dùng đúng bốn khóa của `leafCurve`, biên độ 8 px, thời lượng 1 giây, bắt đầu tại 3 giây. Tính offset tại 3,1; 3,2; 3,55 và 4 giây. Biên độ 8 nằm trong ngân sách demo 12 px. Nếu dùng `leafCurve` như easing để tween alpha từ 0 đến 1, vì sao kết quả không đáp ứng mục tiêu giữ alpha bằng 1 ở cuối?

### Bài 4 — Hủy với ba hợp đồng

Tạo ba trường hợp độc lập, mỗi trường hợp `scale = 1`, yêu cầu đến 1,2 trong 0,4 giây bằng smoothstep, không trễ. Hủy tại 0,1 giây lần lượt bằng `hold`, `snap`, `reset`. Tính scale sau hủy và sau đó tại 2 giây. Nêu lý do kết thúc và giải thích tại sao `reset` không nên tự động hiểu là “khôi phục mọi thuộc tính của đối tượng”.

### Bài 5 — Trễ, zero duration và thay đổi sở thích

Độc lập với bài khác, bắt đầu `alpha = 0` và reduced motion tắt. Tại 0 giây yêu cầu `alpha → 1`, `duration = 0`, `delay = 0,3`. Lấy mẫu tại 0,2 giây. Bật reduced motion ngay tại 0,2 giây, rồi tắt lại tại 0,25 giây. Lấy mẫu ở 0,3 và 2 giây.

Tính alpha ở từng mốc sau hành động, số track còn lại và lý do kết thúc. Trả lời theo đúng chính sách `setReduced` của bài, không theo một thư viện khác.

### Bài 6 — Thiết kế tích hợp không tranh quyền ghi

Một bảng chọn cây có layout tự tính lại vị trí theo viewport. Animator quản lý ảnh minh họa. Khi người chơi đổi cây rất nhanh, giao diện hiện bị giật và đôi lúc bảng cũ bị đóng sau khi đã mở bảng mới.

Lập sơ đồ quyền sở hữu và một bảng ít nhất sáu ca kiểm tra: đổi viewport trong chuyển động, đổi lựa chọn nhanh, đóng/mở lại cùng object pooled, bật reduced motion giữa đoạn, pause và trở lại từ nền, rời cảnh khi còn track. Mỗi ca có đầu vào, điều kiện mong đợi và dấu hiệu lỗi. Giữ một tín hiệu tĩnh để người chơi biết cây nào được chọn ngay cả khi mọi chuyển động phụ bị tắt.

<details>
<summary>Đối chiếu sau khi tự giải các bài tập</summary>

**Bài 1.** Đầu thật của đoạn là 2,2 giây. Tại 2,1 giây còn trong trễ nên giá trị 4. Tại 2,4 giây, \(u=0,25\), \(E=0,15625\), giá trị \(4+16\times0,15625=6,5\). Tại 2,6 giây, \(u=0,5\), giá trị 12. Tại 3,0 giây đã đến cuối, giá trị 20. Nếu `duration = 0`, giữ 4 trước 2,2 giây và đặt 20 ở lần lấy mẫu có thời gian từ 2,2 giây trở đi; không chia cho 0.

**Bài 2.** Tại 0,5 giây, mẫu cũ là 5. Track mới đi từ 5 đến 9 nên tại 0,75 giây giá trị 7; token cũ không trùng `id`, hủy trả `false` và không snap track mới. Tại 1 giây giá trị 9. Sự kiện là `replaced` cho track đầu và `completed` cho track sau, không có `cancelled`. Việc hủy cũ vẫn cho bộ quản lý tiến tới thời gian 0,75 như hợp đồng, nhưng không thay quyền sở hữu.

**Bài 3.** Ở 3,1 giây, \(u=0,1\), nội suy khóa đầu cho \(C=0,5\), offset 4 px. Ở 3,2 giây, \(u=0,2\), offset 8 px. Ở 3,55 giây, \(u=0,55\), offset −2,8 px. Ở 4 giây đã hết pulse, offset 0. Đường cong có giá trị cuối bằng 0 và một đoạn âm, nên không phải easing phù hợp cho alpha từ 0 đến 1 giữ ở đích; ép nó vào nội suy còn có thể làm alpha âm trong đoạn giữa.

**Bài 4.** Tại 0,1 giây, \(u=0,25\), scale hiện tại \(1+0,2\times0,15625=1,03125\). `hold` giữ 1,03125; `snap` đặt 1,2; `reset` đặt 1. Tại 2 giây cả ba vẫn giữ giá trị sau hủy vì không còn track. Mỗi trường hợp có một `cancelled`, không có `completed`. `reset` của API này chỉ trả kênh đang hủy về `from` của track; nó không biết alpha, vị trí bố cục, clip Animator hoặc giá trị tác giả nào khác.

**Bài 5.** Sau `tick(0.2)`, alpha vẫn là 0 và có một track. Sau `setReduced(true,0.2)`, alpha thành 1 ngay, track được bỏ và phát đúng một `reduced`. Sau tắt reduced motion ở 0,25 giây, alpha vẫn 1, không phát lại track. Ở 0,3 và 2 giây vẫn 1, không có sự kiện `completed` bổ sung. Kết quả không giống việc chỉ rút ngắn thời lượng mà giữ nguyên độ trễ; đó chính là quyết định chính sách đã nêu.

**Bài 6.** Một thiết kế hợp lệ để layout sở hữu transform khung cha, Animator sở hữu các thuộc tính ảnh minh họa đã phân tách, tween chỉ sở hữu offset/scale của một wrapper con. Trạng thái chọn cập nhật nhãn và viền tĩnh ngay. Mỗi lần mở có generation token; kết quả đóng cũ chỉ dọn nếu generation còn trùng. Đổi viewport tính base mới mà không cộng dồn offset; đổi lựa chọn retarget từ mẫu hiện tại; pooling hủy listener/track cũ và reset generation; reduced motion giữ trạng thái đích không tái phát; pause dùng đồng hồ UI hoặc game đã quy định; rời cảnh dispose và không còn ghi. Đây là các điều kiện cần kiểm tra, không phải bằng chứng rằng một giao diện thực đã vượt qua kiểm thử.

Bảng nghiệm thu mẫu cho sáu ca độc lập của bài 6:

| Ca và đầu vào | Điều kiện mong đợi | Dấu hiệu lỗi cần bắt |
|---|---|---|
| Đổi viewport khi offset đang chuyển | Layout tính lại base; wrapper áp offset đúng một lần, kết thúc ở đích bố cục mới | Cộng dồn offset hoặc nhãn nhảy về base cũ |
| Chọn cây A rồi B trước khi tween A hết | Nhãn/viền chọn B đổi ngay; tween B bắt đầu từ mẫu hiện tại | Tên A còn hiện hoặc tween B bắt đầu từ prefab |
| Đóng và mở lại object pooled trước khi kết quả đóng cũ được xử lý | Thế hệ mới chặn kết quả đóng cũ; listener/track cũ không còn quyền ghi | Bảng mới bị đóng bởi token của lần mở trước |
| Bật reduced motion giữa đoạn | Bỏ dịch chuyển phụ, giữ tín hiệu chọn tĩnh và trạng thái đích; không phát lại khi tắt tùy chọn | Mất xác nhận hoặc hiệu ứng cũ phát lại |
| Pause rồi trở lại từ nền | Dùng đúng đồng hồ UI hoặc game đã chọn; mẫu mới tuân thủ chính sách tiếp tục/đóng băng | Trộn timestamp thực với đồng hồ game hoặc đếm số frame |
| Rời cảnh khi còn track | Dispose/bỏ listener, đọc hoặc bỏ kết quả cuối ở điểm an toàn; không còn ghi vào cảnh cũ | Track hoặc callback giữ tham chiếu và cập nhật đối tượng đã rời cảnh |

</details>

## 12. Câu hỏi tự kiểm tra

Không cần thuộc tên hàng chục easing. Hãy tự trả lời được các câu sau bằng hợp đồng đang dùng:

1. Thuộc tính nào do mô phỏng sở hữu và thuộc tính nào chỉ là phần trình bày? Nếu tắt hiệu ứng, thông tin nào vẫn còn?
2. Vì sao giá trị tween ở một thời điểm không nên phụ thuộc số frame đã đi qua? Điều đó có bảo đảm cảm giác nhìn giống nhau ở 30 và 144 Hz không?
3. Một curve có đầu/cuối đúng nhưng đi vượt miền giữa đoạn có dùng an toàn cho alpha không? Cần kiểm tra gì thay vì đoán theo tên?
4. Khi thay đích, tại sao lấy mẫu giá trị hiện tại chỉ bảo đảm liên tục vị trí, chưa bảo đảm liên tục vận tốc?
5. Lệnh hủy và hoàn tất có chung ý nghĩa không? Token cũ phải được xử lý thế nào khi đối tượng được dùng lại?
6. Đồng hồ UI, pause và trở lại từ nền đang có chính sách gì? Có đoạn nào bị dời lịch do callback nhận muộn không?
7. Ai đọc hoặc bỏ hàng đợi kết quả kết thúc, và ai chịu trách nhiệm dispose khi rời cảnh?
8. Chương trình số đã kiểm tra những gì, còn điều gì phải nhìn trên thiết bị thật và với người thử tự nguyện?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Mô phỏng giữ vị trí thật và kết quả thao tác; trình bày giữ offset, alpha và scale phụ.** Tắt pulse không được đổi hitbox, tạo thêm chậu hoặc xóa xác nhận. Tên chậu, viền chọn và trạng thái tĩnh phải còn để thông tin không phụ thuộc vào chuyển động.
2. **Tween lấy mẫu từ mốc đầu và timestamp, không cộng một bước cho mỗi frame.** Cùng thời điểm tuyệt đối sẽ cho cùng giá trị toán học nếu dữ kiện giống nhau. Màn hình có ít mẫu hơn vẫn có thể giật hơn, nên phép kiểm thử số không chứng minh cảm giác nhìn giống nhau ở 30 và 144 Hz.
3. **Hai đầu đúng chưa đủ cho alpha.** Curve có thể âm hoặc vượt 1 ở giữa; cần kiểm tra miền đầu ra, tính đơn điệu nếu yêu cầu và cách nó được hợp thành. Chọn đường cong phù hợp hoặc giới hạn có chủ đích rồi kiểm tra hình ảnh, thay vì suy tính chất từ tên easing.
4. **Chụp giá trị hiện tại chỉ nối được vị trí.** Đạo hàm đầu của đoạn mới có thể khác vận tốc đoạn cũ, nhất là smoothstep khởi đầu với đạo hàm 0. Muốn liên tục vận tốc cần thêm trạng thái vận tốc và mô hình như Hermite hoặc bộ điều khiển thích hợp; retarget thông thường không tự có tính chất ấy.
5. **Hủy và hoàn tất không đồng nghĩa.** Mã phân biệt các lý do như cancelled, completed, replaced và reduced, để dọn tài nguyên mà không nhầm thành kết quả gameplay. Token cũ phải khớp cả kênh/thế hệ hiện tại; khi pooling hoặc đổi cảnh cần thêm vòng đời đối tượng, vì id cục bộ không phải định danh bền vững.
6. **Bên gọi sở hữu đồng hồ; bộ quản lý không tự chọn pause hay thời gian nền.** Với UI có thể tiếp tục đồng hồ để lấy mẫu ở đích khi trở lại; với game pause thì không tăng đồng hồ game. Một chuỗi bắt đầu đoạn sau từ callback nhận muộn sẽ trôi lịch; timeline theo mốc lịch tránh điều đó nếu đó là hợp đồng đã chọn.
7. **Hệ thống tích hợp phải chỉ định bên drain và bên dispose.** Trong ca khu vườn, đọc/bỏ kết quả tại điểm an toàn sau cập nhật trình bày; lúc rời cảnh, chủ sở hữu cảnh dispose, bỏ listener và giải phóng manager. Không drain khiến hàng đợi tăng; chỉ hết track chưa có nghĩa đã hết tài nguyên hoặc mọi quyền ghi.
8. **Chương trình kiểm tra số học, biên thời gian, thay thế, token và vòng đời trong mô hình độc lập.** Nó chưa kiểm tra engine, GPU, độ rõ chữ, vùng tương tác, pivot hay mức thoải mái. Những phần ấy cần kiểm tra bản build trên thiết bị đích và thử tự nguyện có quyền tắt/dừng, không coi assertion PASS là chứng nhận tiếp cận hoặc y tế.

</details>

Trước khi chốt một hiệu ứng, thử theo một đường đi thuận và ít nhất một nhánh bị ngắt. Ghi rõ kết quả quan sát, không dùng “mượt” làm mô tả duy nhất. Tách lỗi số học, lỗi vòng đời, lỗi tích hợp và quyết định thẩm mỹ: chúng cần những cách kiểm tra khác nhau.

## 13. Checklist nghiệm thu

- [ ] Ghi rõ từng kênh, đơn vị, giá trị đầu/cuối, nguồn đồng hồ, độ trễ và thời lượng trước khi chạy hiệu ứng.
- [ ] Kiểm tra easing ở hai đầu và trong miền; alpha/scale tuân thủ miền hợp lệ của thuộc tính thay vì chọn chỉ theo tên.
- [ ] Phân biệt easing đi đến đích với bao biên trở về 0; pulse kết thúc không để lại offset tích lũy.
- [ ] Lấy cùng timestamp sau các lịch lấy mẫu khác nhau và đối chiếu giá trị số; kiểm tra riêng thời lượng 0, trễ và frame đến muộn.
- [ ] Xác nhận mỗi thuộc tính chỉ có một chủ ghi; layout/Animator/mô phỏng không tranh ghi với tween của wrapper trình bày.
- [ ] Thay đích từ mẫu hiện tại, không từ prefab; ghi rõ chỉ cần liên tục vị trí hay còn cần liên tục vận tốc.
- [ ] Thử hold, snap và reset với đáp án số; không xử lý mọi lý do kết thúc như completed của gameplay.
- [ ] Hủy bằng token cũ và thử đóng/mở object pooled; không tác động track hoặc thế hệ mới.
- [ ] Bật reduced motion giữa đoạn: giữ thông tin tĩnh, dừng chuyển động phụ và không tái phát hiệu ứng đã bỏ khi tắt tùy chọn.
- [ ] Đối chiếu pause/trở lại từ nền với đồng hồ đã chọn; chuỗi theo lịch không bị dời mốc vì callback muộn.
- [ ] Chỉ định nơi drain và dispose; rời cảnh không còn track/listener ghi vào đối tượng cũ và lịch sử gỡ lỗi có giới hạn.
- [ ] Kiểm tra hình ảnh, vùng bấm và hiệu năng trên bản build đích; ghi rõ phần chưa thử, không suy thoải mái hay tuân thủ từ kiểm thử số.

## 14. Tài liệu tham khảo

Các liên kết sau được đối chiếu khi soạn bài. Chọn đúng phiên bản engine/API của dự án; những đường dẫn tài liệu trực tuyến có thể được chuyển hướng hoặc cập nhật. Công thức đa thức, ca khu vườn, mã quản lý, ngân sách 12 px và bài tập là mô hình tự xây cho bài học, không phải benchmark hay bản sao pipeline của các nguồn.

1. [Godot 4.5 — Tween](https://docs.godotengine.org/en/4.5/classes/class_tween.html): tra việc tạo, nối tiếp/song song, hủy và vòng đời Tween theo node; không suy hợp đồng hủy của mã tự viết từ API này.
2. [Unity 6000.0 — AnimationCurve.Evaluate](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animationcurve/evaluate): tra phép đánh giá giá trị đường cong tại đầu vào trục thời gian; scheduler và ý nghĩa đơn vị vẫn cần thiết kế riêng.
3. [MDN — Window.requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tham khảo callback và timestamp phục vụ hoạt ảnh trên web; không dùng số callback làm đồng hồ.
4. [W3C — CSS Easing Functions Level 1](https://www.w3.org/TR/css-easing-1/): đối chiếu ngữ nghĩa timing function cubic Bézier và miền các điểm điều khiển; không nhầm với đường đi không gian.
5. [MDN — prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion): tham khảo cách web nhận sở thích giảm chuyển động, kết hợp với điều khiển trong sản phẩm.
6. [W3C WAI — Understanding SC 2.3.3, Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html): đọc lý do cho quyền tắt chuyển động tương tác không thiết yếu trên web; không phải chứng nhận toàn bộ game hoặc tư vấn y tế.
